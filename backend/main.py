"""PawPulse FastAPI application: API + static single-page frontend."""
from __future__ import annotations

import functools
import hashlib
import json
import logging
import re
import secrets
import sqlite3
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from backend import config
from backend.copywriter import (
    CONDITION_LABEL,
    build_plan,
    format_impact,
    normalize_draft,
    prepare_photo,
    score_photo_bytes,
)
from backend.db import close_keeper, db, get_meta, init_db, keep_alive, set_meta
from backend.ml_service import get_registry
from backend.schemas import (
    AskPolicyRequest,
    BotCheckRequest,
    CampaignCreateRequest,
    CampaignPlanRequest,
    DonationRequest,
    EngagementRequest,
    SwarmRequest,
)
from backend.seed_data import ACTION_REWARDS, SPONSOR_NAME, SPONSORS_BY_ACTION, seed_database

logger = logging.getLogger("pawpulse")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

URGENCY_LABELS = {5: "Critical", 4: "Urgent", 3: "Needed", 2: "Ongoing", 1: "Low"}
SPECIES_LABELS = {"cat": "cat", "dog": "dog"}
PAYMENT_LABELS = {"fpx": "FPX Online Banking", "tng": "Touch 'n Go eWallet", "grabpay": "GrabPay", "card": "Card"}
DONOR_AGE_LABELS = {"18-24": "18–24", "25-34": "25–34", "35-44": "35–44", "45-54": "45–54", "55+": "55+"}

# ---------------------------------------------------------------------------
# In-process sliding-window rate limiter (per client IP, per scope)
# ---------------------------------------------------------------------------
_rate_lock = threading.Lock()
_rate_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def check_rate(request: Request, scope: str, limit: int, window_seconds: int) -> None:
    client = request.client.host if request.client else "unknown"
    key = (scope, client)
    now = time.monotonic()
    with _rate_lock:
        q = _rate_hits[key]
        while q and q[0] < now - window_seconds:
            q.popleft()
        if len(q) >= limit:
            retry = max(1, int(window_seconds - (now - q[0])) + 1)
            raise HTTPException(
                status_code=429,
                detail=f"Too many requests. Please wait {retry}s and try again — demo mode is rate-limited to keep costs capped.",
                headers={"Retry-After": str(retry)},
            )
        q.append(now)
        if len(_rate_hits) > 5000:  # opportunistic cleanup
            stale = [k for k, dq in _rate_hits.items() if not dq or dq[-1] < now - 3600]
            for k in stale[:1000]:
                _rate_hits.pop(k, None)


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------
def _age_label(months: int) -> str:
    months = max(1, int(months))
    if months < 12:
        return f"{months} mth{'s' if months != 1 else ''}"
    years, rem = divmod(months, 12)
    if rem == 0:
        return f"{years} yr{'s' if years != 1 else ''}"
    return f"{years} yr{'' if years == 1 else 's'} {rem} mth{'s' if rem != 1 else ''}"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _campaign_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    c = dict(row)
    c["cost_items"] = json.loads(c.get("cost_items") or "[]")
    c["updates"] = json.loads(c.get("updates") or "[]")
    goal = float(c.get("goal_amount") or 1.0)
    raised = float(c.get("raised_amount") or 0.0)
    c["remaining"] = round(max(0.0, goal - raised), 2)
    c["progress_pct"] = round(min(1.0, raised / goal), 4)
    c["progress_raw_pct"] = round(raised / goal * 100, 1)
    c["fully_funded"] = raised >= goal
    c["age_label"] = _age_label(int(c.get("age_months") or 12))
    c["urgency_label"] = URGENCY_LABELS.get(int(c.get("urgency") or 3), "Needed")
    c["condition_label"] = CONDITION_LABEL.get(str(c.get("condition")), str(c.get("condition")))
    c["story_length"] = len(c.get("story") or "")
    c["species_label"] = "Cat" if c.get("species") == "cat" else "Dog"
    c["match_active"] = int(c.get("match_active") or 0)
    c["shelter_verified"] = int(c.get("shelter_verified") if c.get("shelter_verified") is not None else (c.get("rescue_verified") or 0))
    c["has_video"] = int(c.get("has_video") or 0)
    return c


def _donor_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d["species_label"] = {"cat": "Cat person", "dog": "Dog person", "both": "Animal lover"}.get(d.get("species_pref"), "Animal lover")
    return d


def _load_campaign(conn: sqlite3.Connection, campaign_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
    return _campaign_dict(row) if row else None


def _load_donor(conn: sqlite3.Connection, donor_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM donors WHERE id = ?", (donor_id,)).fetchone()
    return _donor_dict(row) if row else None


def _campaign_features(c: dict[str, Any]) -> dict[str, Any]:
    """Map a stored campaign to the feature inputs expected by the models."""
    return {
        "id": c["id"],
        "species": c["species"],
        "condition": c["condition"],
        "theme": c["theme"],
        "urgency": c["urgency"],
        "goal_amount": c["goal_amount"],
        "raised_amount": c["raised_amount"],
        "photo_quality": c["photo_quality"],
        "has_video": c["has_video"],
        "story_length": c["story_length"],
        "story": c["story"],
        "days_left": c["days_left"],
        "match_active": c["match_active"],
        "match_present": c["match_active"],
        "shelter_verified": c["shelter_verified"],
        "shelter_followers": c["shelter_followers"],
        "age_months": c["age_months"],
        "city": c["city"],
    }


def _match_reason(donor: dict[str, Any], campaign: dict[str, Any], best_ask: float) -> str:
    pref = donor["species_pref"]
    species = campaign["species"]
    species_word = "cats" if species == "cat" else "dogs"
    city = campaign["city"]
    aligned = pref == "both" or pref == species
    urgent = int(campaign.get("urgency") or 3) >= 4
    if aligned:
        if donor["city"] == city:
            lead = f"You support {species_word} in {city}"
        elif urgent:
            lead = f"You support {species_word}, and this urgent case is in {city}"
        else:
            lead = f"You support {species_word}, and this one is in {city}"
    else:
        lead = f"A {'high-urgency ' if urgent else ''}{species} case in {city} that fits your giving style"
    if campaign.get("match_active"):
        return f"{lead}. Your RM {best_ask:,.0f} is matched 1:1 today."
    return f"{lead}. RM {best_ask:,.0f} is your best-fit ask."


def _recommend(reg: Any, donor: dict[str, Any], campaign: dict[str, Any]) -> dict[str, Any]:
    features = _campaign_features(campaign)
    score = reg.score_asks(donor, features)
    pref = donor["species_pref"]
    aligned = 1.0 if pref == "both" or pref == campaign["species"] else 0.0
    p = score["best_p_donate"]
    ev = score["best_expected_value"]
    fit = 0.55 * min(1.0, p / 0.55) + 0.30 * min(1.0, ev / 18.0) + 0.15 * aligned
    reason = _match_reason(donor, campaign, score["best_ask"])
    return {
        "best_ask": score["best_ask"],
        "p_donate": p,
        "p_donate_pct": round(p * 100, 1),
        "avg_gift": score["best_avg_gift"],
        "expected_value": ev,
        "channel": score["channel"],
        "asks": score["asks"],
        "reason": reason,
        "fit_score": round(fit, 4),
        "impact_text": format_impact(
            score["best_ask"], campaign["unit_price"], campaign["unit_singular"], campaign["unit_plural"]
        ),
    }


def _public_campaign(campaign: dict[str, Any], rec: dict[str, Any] | None = None) -> dict[str, Any]:
    out = {k: v for k, v in campaign.items() if k not in ("base_raised",)}
    if rec is not None:
        out["rec"] = rec
    return out


def _impact(amount: float, campaign: dict[str, Any]) -> str:
    return format_impact(
        amount, float(campaign["unit_price"]), campaign["unit_singular"], campaign["unit_plural"]
    )


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    keep_alive()
    try:
        with db() as conn:
            seed_database(conn)
        get_registry()
        logger.info("PawPulse ready. DB=%s", config.get_db_path())
        yield
    finally:
        close_keeper()


def _retry_transient_sqlite(fn):
    """Retry a write endpoint when SQLite reports a transient lock/IO race.

    WAL keeps readers non-blocking, but under a burst of simultaneous writes on
    Windows SQLite can briefly answer ``database is locked`` or ``attempt to
    write a readonly database``. Every write endpoint re-checks idempotency and
    daily limits inside its own transaction, so retrying the whole call is safe.
    """

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        delay = 0.04
        for attempt in range(6):
            try:
                return fn(*args, **kwargs)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                transient = any(tag in msg for tag in ("locked", "busy", "readonly"))
                if attempt == 5 or not transient:
                    raise
                time.sleep(delay * (attempt + 1))

    return wrapper


app = FastAPI(
    title="PawPulse API",
    version="1.0.0",
    description="AI fundraising co-pilot for PetFinder.my, shelters and individual rescuers.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=800)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(p) for p in first.get("loc", []) if p not in ("body", "query", "path"))
    msg = first.get("msg", "Invalid input")
    detail = f"{loc}: {msg}" if loc else msg
    return JSONResponse(status_code=422, content={"detail": detail, "errors": json.loads(json.dumps(exc.errors(), default=str))})


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    headers = getattr(exc, "headers", None) or {}
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=headers)


def _frontend_dir():
    return config.get_frontend_dir()


app.mount("/assets", StaticFiles(directory=str(_frontend_dir() / "assets")), name="assets")
app.mount("/uploads", StaticFiles(directory=str(config.get_uploads_dir())), name="uploads")


# ---------------------------------------------------------------------------
# Health, metadata, donors
# ---------------------------------------------------------------------------
@app.get("/api/health", tags=["system"])
def health() -> dict[str, Any]:
    reg = get_registry()
    with db() as conn:
        n = conn.execute("SELECT COUNT(*) AS n FROM campaigns").fetchone()["n"]
    return {"status": "ok", "service": "PawPulse", "models_loaded": True, "campaigns": n, "trained_at": reg.metrics.get("generated_at")}


@app.get("/api/donors", tags=["donors"])
def list_donors() -> dict[str, Any]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM donors ORDER BY sort_order ASC").fetchall()
    donors = []
    for row in rows:
        d = _donor_dict(row)
        d["initials"] = "".join(part[0] for part in d["name"].split()[:2]).upper()
        d["age_label"] = DONOR_AGE_LABELS.get(d["age_group"], d["age_group"])
        donors.append(d)
    return {"donors": donors}


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------
@app.get("/api/campaigns", tags=["campaigns"])
def list_campaigns(
    donor_id: str | None = None,
    species: str | None = None,
    sort: str = "recommended",
    q: str | None = None,
) -> dict[str, Any]:
    reg = get_registry()
    with db() as conn:
        rows = conn.execute("SELECT * FROM campaigns").fetchall()
        donor = _load_donor(conn, donor_id) if donor_id else None
    campaigns = [_campaign_dict(r) for r in rows]
    if species in ("cat", "dog"):
        campaigns = [c for c in campaigns if c["species"] == species]
    if q:
        needle = q.strip().lower()
        campaigns = [
            c for c in campaigns
            if needle in c["pet_name"].lower()
            or needle in c["breed"].lower()
            or needle in c["rescue_name"].lower()
            or needle in c["city"].lower()
            or needle in c["story"].lower()
        ]
    items = []
    for c in campaigns:
        rec = _recommend(reg, donor, c) if donor else None
        items.append(_public_campaign(c, rec))
    if sort == "urgent":
        items.sort(key=lambda c: (-c["urgency"], c["days_left"], -c["progress_pct"]))
    elif sort == "progress":
        items.sort(key=lambda c: -c["progress_pct"])
    elif sort == "newest":
        items.sort(key=lambda c: c["created_at"], reverse=True)
    elif donor and sort == "recommended":
        items.sort(key=lambda c: (-(c.get("rec") or {}).get("fit_score", 0), -c["urgency"]))
    else:
        items.sort(key=lambda c: (-c["urgency"], c["days_left"]))
    return {
        "campaigns": items,
        "count": len(items),
        "donor": ({
            "id": donor["id"], "name": donor["name"], "label": donor["label"], "initials": "".join(p[0] for p in donor["name"].split()[:2]).upper()
        } if donor else None),
    }


@app.get("/api/campaigns/{campaign_id}", tags=["campaigns"])
def get_campaign(campaign_id: str, donor_id: str | None = None) -> dict[str, Any]:
    reg = get_registry()
    with db() as conn:
        campaign = _load_campaign(conn, campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        donor = _load_donor(conn, donor_id) if donor_id else None
        recent = conn.execute(
            "SELECT donor_name, amount, match_amount, message, created_at FROM donations WHERE campaign_id=? AND source='donor' ORDER BY id DESC LIMIT 5",
            (campaign_id,),
        ).fetchall()
        ledger = conn.execute(
            "SELECT entry_type, amount, note, created_at FROM ledger WHERE campaign_id=? ORDER BY id DESC LIMIT 6",
            (campaign_id,),
        ).fetchall()
        pool_remaining = float(get_meta(conn, "match_pool_remaining", "0") or 0)
    rec = _recommend(reg, donor, campaign) if donor else None
    features = _campaign_features(campaign)
    p_fund = reg.fundability_score(features)
    out = _public_campaign(campaign, rec)
    out["recent_donations"] = [dict(r) for r in recent]
    out["ledger_preview"] = [dict(r) for r in ledger]
    out["fundability_pct"] = round(p_fund * 100, 1)
    out["match_pool_remaining"] = round(pool_remaining, 2)
    out["cost_sum"] = round(sum(float(i["amount"]) for i in campaign["cost_items"]), 2)
    return out


@app.post("/api/campaigns", status_code=201, tags=["campaigns"])
@_retry_transient_sqlite
def create_campaign(payload: CampaignCreateRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "campaign_create", 12, 3600)
    plan = build_plan(payload.model_dump())
    d = plan["draft"]
    with db() as conn:
        # Idempotency-ish protection: block an identical active campaign from the same rescue + pet name.
        dupe = conn.execute(
            "SELECT id FROM campaigns WHERE lower(pet_name)=lower(?) AND lower(rescue_name)=lower(?) AND goal_amount=? AND is_seed=0",
            (d["pet_name"], d["rescue_name"], float(d["goal_amount"])),
        ).fetchone()
        if dupe:
            raise HTTPException(status_code=409, detail="You already launched this exact campaign. Edit the goal or pet name to create a new one.")
        base_slug = re.sub(r"[^a-z0-9]+", "-", d["pet_name"].lower()).strip("-")[:22] or "pet"
        cid = f"{base_slug}-{secrets.token_hex(3)}"
        while conn.execute("SELECT 1 FROM campaigns WHERE id=?", (cid,)).fetchone():
            cid = f"{base_slug}-{secrets.token_hex(3)}"
        photo_url = d.get("photo_url") or "/assets/pet-placeholder.svg"
        headline = (payload.headline or d["headline"]).strip() or d["headline"]
        story = (payload.story or d["story"]).strip() or d["story"]
        updates = [{"date": "Just now", "title": "Campaign launched", "text": f"{d['rescue_name']} launched this campaign with PawPulse Campaign Autopilot."}]
        conn.execute(
            """
            INSERT INTO campaigns (
                id, pet_name, species, breed, age_months, gender, city, condition, urgency, theme,
                headline, story, photo_url, rescue_name, rescue_verified, shelter_followers,
                goal_amount, raised_amount, base_raised, days_left, match_active, photo_quality,
                has_video, unit_singular, unit_plural, unit_price, cost_items, updates, is_seed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                cid, d["pet_name"], d["species"], d["breed"], d["age_months"], d["gender"], d["city"],
                d["condition"], d["urgency"], d["theme"], headline, story, photo_url, d["rescue_name"],
                d["shelter_verified"], d["shelter_followers"], float(d["goal_amount"]), d["days_left"],
                d["match_present"], d["photo_quality"], d["has_video"], d["unit_singular"], d["unit_plural"],
                d["unit_price"], json.dumps(d["cost_items"]), json.dumps(updates), _utc_now(),
            ),
        )
        campaign = _load_campaign(conn, cid)
    return {
        "campaign": _public_campaign(campaign),
        "plan": plan,
        "share_url": f"/#/pet/{cid}",
    }


# ---------------------------------------------------------------------------
# Donations
# ---------------------------------------------------------------------------
def _receipt(conn: sqlite3.Connection, row: sqlite3.Row, duplicate: bool = False) -> dict[str, Any]:
    campaign = _load_campaign(conn, row["campaign_id"])
    impact = json.loads(row["impact_json"] or "{}")
    if not impact and campaign:
        impact = {
            "personal_text": _impact(row["amount"], campaign),
            "total_text": _impact(row["amount"] + row["match_amount"], campaign),
            "units": None,
        }
    status = row["status"]
    return {
        "receipt_no": row["receipt_no"],
        "duplicate": duplicate,
        "campaign_id": row["campaign_id"],
        "pet_name": campaign["pet_name"] if campaign else "",
        "photo_url": campaign["photo_url"] if campaign else "",
        "rescue_name": campaign["rescue_name"] if campaign else "",
        "donor_name": row["donor_name"],
        "amount": row["amount"],
        "tip_amount": row["tip_amount"],
        "total_charged": row["total_charged"],
        "match_amount": row["match_amount"],
        "matched_by": SPONSOR_NAME if row["match_amount"] > 0 else None,
        "amount_to_rescue": round(row["amount"] + row["match_amount"], 2),
        "payment_method": row["method"],
        "payment_method_label": PAYMENT_LABELS.get(row["method"], row["method"]),
        "payment_status": status,
        "impact": impact,
        "campaign_raised": campaign["raised_amount"] if campaign else 0,
        "campaign_goal": campaign["goal_amount"] if campaign else 0,
        "campaign_remaining": campaign["remaining"] if campaign else 0,
        "campaign_progress_pct": campaign["progress_pct"] if campaign else 0,
        "fully_funded": campaign["fully_funded"] if campaign else False,
        "message": row["message"],
        "created_at": row["created_at"],
        "payout_note": f"Simulated payment approved. 100% of your gift (RM {row['amount'] + row['match_amount']:,.2f}) is allocated to {campaign['rescue_name'] if campaign else 'the rescue'} and shown in the public ledger.",
        "share_text": (
            f"I just helped {campaign['pet_name'] if campaign else 'a rescue pet'}: RM {row['amount']:.0f} became "
            f"{impact.get('total_text', '')} thanks to matching. {format_impact(max(campaign['remaining'], 0), campaign['unit_price'], campaign['unit_singular'], campaign['unit_plural']) if campaign else ''} still needed."
            if campaign else ""
        ),
    }


@app.post("/api/campaigns/{campaign_id}/donate", tags=["donations"])
@_retry_transient_sqlite
def donate(campaign_id: str, payload: DonationRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "donate", 30, 60)
    reg = get_registry()  # ensures models are warm before opening the write lock
    amount = round(float(payload.amount), 2)
    if amount < config.MIN_DONATION_RM or amount > config.MAX_DONATION_RM:
        raise HTTPException(status_code=422, detail=f"Donation must be between RM {config.MIN_DONATION_RM:,.0f} and RM {config.MAX_DONATION_RM:,.0f}.")
    tip = round(amount * payload.tip_pct / 100.0, 2)
    total_charged = round(amount + tip, 2)
    idem = payload.idempotency_key or f"auto-{uuid.uuid4().hex}"
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT * FROM donations WHERE idempotency_key=?", (idem,)).fetchone()
        if existing:
            conn.rollback()
            return _receipt(conn, existing, duplicate=True)
        campaign = _load_campaign(conn, campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        donor = _load_donor(conn, payload.donor_id)
        donor_name = donor["name"] if donor else ("Guest Supporter" if payload.donor_id == "guest" else None)
        if donor_name is None:
            raise HTTPException(status_code=404, detail="Donor profile not found.")
        pool_remaining = float(get_meta(conn, "match_pool_remaining", "0") or 0)
        gap_before = max(0.0, float(campaign["goal_amount"]) - float(campaign["raised_amount"]))
        match = 0.0
        if campaign["match_active"] and pool_remaining > 0 and gap_before > 0:
            match = round(min(amount, pool_remaining, gap_before), 2)
        ts = _utc_now()
        receipt_no = f"PP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        impact = {
            "personal_text": _impact(amount, campaign),
            "total_text": _impact(amount + match, campaign),
            "units_after_match": round((amount + match) / float(campaign["unit_price"]), 2),
            "unit_price": campaign["unit_price"],
        }
        cur = conn.execute(
            """
            INSERT INTO donations (receipt_no, campaign_id, donor_id, donor_name, amount, tip_amount, total_charged,
                match_amount, method, source, status, idempotency_key, message, impact_json, is_seed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'donor', 'simulated_paid', ?, ?, ?, 0, ?)
            """,
            (receipt_no, campaign_id, payload.donor_id, donor_name, amount, tip, total_charged, match,
             payload.payment_method, idem, payload.message, json.dumps(impact), ts),
        )
        new_raised = round(float(campaign["raised_amount"]) + amount + match, 2)
        conn.execute("UPDATE campaigns SET raised_amount=? WHERE id=?", (new_raised, campaign_id))
        conn.execute(
            "INSERT INTO ledger (campaign_id, entry_type, amount, note, ref, is_seed, created_at) VALUES (?, 'donation', ?, ?, ?, 0, ?)",
            (campaign_id, amount, f"{donor_name} donated via {PAYMENT_LABELS.get(payload.payment_method, payload.payment_method)}", receipt_no, ts),
        )
        if match > 0:
            conn.execute(
                "INSERT INTO ledger (campaign_id, entry_type, amount, note, ref, is_seed, created_at) VALUES (?, 'sponsor_match', ?, ?, ?, 0, ?)",
                (campaign_id, match, f"1:1 match from {SPONSOR_NAME}", receipt_no, ts),
            )
            set_meta(conn, "match_pool_remaining", str(round(pool_remaining - match, 2)))
        row = conn.execute("SELECT * FROM donations WHERE id=?", (cur.lastrowid,)).fetchone()
        receipt = _receipt(conn, row)
        receipt["tip_note"] = (
            f"Optional RM {tip:,.2f} platform tip included — thank you for keeping PawPulse free for rescues."
            if tip > 0 else "No platform tip added. PawPulse is free for rescues thanks to optional tips and sponsors."
        )
        return receipt


# ---------------------------------------------------------------------------
# Campaign Autopilot / AI playground
# ---------------------------------------------------------------------------
@app.post("/api/ai/campaign-plan", tags=["ai"])
def campaign_plan(payload: CampaignPlanRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "plan", 90, 60)
    return build_plan(payload.model_dump())


@app.post("/api/ai/ask-policy", tags=["ai"])
def ask_policy(payload: AskPolicyRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "ask_policy", 90, 60)
    reg = get_registry()
    with db() as conn:
        donor = _load_donor(conn, payload.donor_id)
        campaign = _load_campaign(conn, payload.campaign_id)
    if not donor:
        raise HTTPException(status_code=404, detail="Donor not found.")
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    features = _campaign_features(campaign)
    score = reg.score_asks(
        donor, features, channel=payload.channel or None,
        progress_pct=payload.progress_pct if payload.progress_pct is not None else None,
    )
    out = dict(score)
    out["donor_name"] = donor["name"]
    out["pet_name"] = campaign["pet_name"]
    out["reason"] = _match_reason(donor, campaign, score["best_ask"])
    out["impact_text"] = _impact(score["best_ask"], campaign)
    return out


@app.post("/api/ai/fundability", tags=["ai"])
def ai_fundability(payload: CampaignPlanRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "plan", 90, 60)
    plan = build_plan(payload.model_dump())
    return {
        "assessment": plan["assessment"],
        "copy": plan["copy"],
        "impact": plan["impact"],
    }


@app.post("/api/ai/bot-check", tags=["ai"])
def ai_bot_check(payload: BotCheckRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "bot_check", 120, 60)
    reg = get_registry()
    result = reg.score_event(payload.model_dump())
    return result


# ---------------------------------------------------------------------------
# Community engagement (PawSquad)
# ---------------------------------------------------------------------------
def _genuine_event(donor: dict[str, Any], action_type: str) -> dict[str, Any]:
    h = int(hashlib.sha256(f"{donor['id']}:{action_type}".encode("utf-8")).hexdigest(), 16)
    hour = datetime.now().hour if 6 <= datetime.now().hour <= 23 else 20
    return {
        "account_age_days": 95 + (h % 720),
        "events_last_hour": 1,
        "unique_devices_24h": 1,
        "ip_accounts_24h": 1,
        "click_rate_per_min": round(0.35 + ((h // 13) % 40) / 100.0, 2),
        "text_similarity": round(0.26 + ((h // 19) % 14) / 100.0, 3),
        "profile_completeness": round(0.80 + ((h // 23) % 16) / 100.0, 3),
        "has_avatar": 1,
        "follower_count": 40 + ((h // 7) % 380),
        "share_to_click_sec": 14 + ((h // 17) % 34),
        "prior_flags": 0,
        "hour_of_day": float(hour),
        "action_type": action_type,
    }


def _record_engagement(
    conn: sqlite3.Connection,
    *,
    donor_id: str,
    donor_name: str,
    campaign_id: str,
    action_type: str,
    score: dict[str, Any],
    features: dict[str, Any],
    sponsor_name: str | None = None,
    sponsor_amount: float | None = None,
    is_seed: int = 0,
) -> dict[str, Any]:
    verified = bool(score["verified"])
    amount = float(sponsor_amount if sponsor_amount is not None else (ACTION_REWARDS[action_type] if verified else 0.0))
    sponsor = sponsor_name or SPONSORS_BY_ACTION.get(action_type, SPONSOR_NAME)
    ts = _utc_now()
    cur = conn.execute(
        """
        INSERT INTO engagements (donor_id, donor_name, campaign_id, action_type, sponsor_name, sponsor_amount,
            risk_score, verified, signals, features, is_seed, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (donor_id, donor_name, campaign_id, action_type, sponsor, amount if verified else 0.0, score["risk_score"],
         1 if verified else 0, json.dumps(score["signals"]), json.dumps(features), is_seed, ts),
    )
    if verified and amount > 0:
        campaign = _load_campaign(conn, campaign_id)
        if campaign:
            new_raised = round(float(campaign["raised_amount"]) + amount, 2)
            conn.execute("UPDATE campaigns SET raised_amount=? WHERE id=?", (new_raised, campaign_id))
            conn.execute(
                "INSERT INTO ledger (campaign_id, entry_type, amount, note, ref, is_seed, created_at) VALUES (?, 'sponsor_micro', ?, ?, ?, ?, ?)",
                (campaign_id, amount, f"Verified {action_type} · {sponsor}", f"eng-{cur.lastrowid}", is_seed, ts),
            )
    return {"engagement_id": cur.lastrowid, "sponsor_name": sponsor, "sponsor_amount": amount if verified else 0.0}


@app.post("/api/engagement", tags=["community"])
@_retry_transient_sqlite
def engage(payload: EngagementRequest, request: Request) -> dict[str, Any]:
    check_rate(request, "engagement", 60, 60)
    reg = get_registry()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        donor = _load_donor(conn, payload.donor_id)
        campaign = _load_campaign(conn, payload.campaign_id)
        if not donor:
            raise HTTPException(status_code=404, detail="Supporter profile not found.")
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        dup = conn.execute(
            "SELECT id FROM engagements WHERE donor_id=? AND campaign_id=? AND action_type=? AND verified=1 AND is_seed=0 AND substr(created_at,1,10)=?",
            (payload.donor_id, payload.campaign_id, payload.action_type, today),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail=f"Today's verified {payload.action_type} for {campaign['pet_name']} is already counted. Try another action or campaign — one verified action per mission per day keeps the sponsor pool fair.")
        features = _genuine_event(donor, payload.action_type)
        score = reg.score_event(features)
        recorded = _record_engagement(
            conn, donor_id=donor["id"], donor_name=donor["name"], campaign_id=campaign["id"],
            action_type=payload.action_type, score=score, features=features,
        )
        updated = _load_campaign(conn, campaign["id"])
    return {
        "verified": bool(score["verified"]),
        "risk_score": score["risk_score"],
        "risk_pct": score["risk_pct"],
        "threshold": score["threshold"],
        "signals": score["signals"],
        "action_type": payload.action_type,
        "sponsor_name": recorded["sponsor_name"],
        "sponsor_amount": recorded["sponsor_amount"],
        "donor_name": donor["name"],
        "campaign_id": campaign["id"],
        "pet_name": campaign["pet_name"],
        "campaign": _public_campaign(updated),
        "message": (
            f"Verified! {recorded['sponsor_name']} added RM {recorded['sponsor_amount']:.2f} to {campaign['pet_name']}'s campaign."
            if score["verified"] else "This action looked automated, so no sponsor funds were released."
        ),
    }


def _bot_pattern(index: int, action_type: str) -> dict[str, Any]:
    base_age = [3, 6, 11, 2, 18, 8, 5, 14][index % 8]
    return {
        "account_age_days": float(base_age),
        "events_last_hour": float(7 + (index * 2) % 9),
        "unique_devices_24h": float(2 + index % 3),
        "ip_accounts_24h": float(5 + (index * 3) % 7),
        "click_rate_per_min": round(4.5 + (index * 1.7) % 6, 2),
        "text_similarity": round(0.80 + (index * 0.027) % 0.16, 3),
        "profile_completeness": round(0.28 + (index * 0.05) % 0.28, 3),
        "has_avatar": 0,
        "follower_count": float(2 + index * 3),
        "share_to_click_sec": round(0.6 + (index * 0.4) % 2.4, 1),
        "prior_flags": float(1 + index % 3),
        "hour_of_day": float([2, 3, 4, 1, 3, 2][index % 6]),
        "action_type": action_type,
    }


@app.post("/api/engagement/simulate-swarm", tags=["community"])
@_retry_transient_sqlite
def simulate_swarm(payload: SwarmRequest, request: Request) -> dict[str, Any]:
    """Lab demo: inject a mixed burst of synthetic bot-pattern and genuine events
    and let the Trust Shield decide in real time. Genuine verified events really
    credit the sponsor micro-donation in the demo ledger."""
    check_rate(request, "swarm", 20, 60)
    reg = get_registry()
    actions = ["share", "share", "vote", "share", "vote", "invite"]
    results: list[dict[str, Any]] = []
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        campaign = _load_campaign(conn, payload.campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        donors = [_donor_dict(r) for r in conn.execute("SELECT * FROM donors ORDER BY sort_order ASC LIMIT 4").fetchall()]

        # 6 synthetic bot patterns
        for i in range(6):
            action = actions[i % len(actions)]
            features = _bot_pattern(i, action)
            score = reg.score_event(features)
            reward = ACTION_REWARDS[action]
            _record_engagement(
                conn, donor_id=f"bot-pattern-{i + 1}", donor_name=f"Bot pattern #{i + 1}",
                campaign_id=campaign["id"], action_type=action, score=score, features=features,
                sponsor_amount=reward,
            )
            results.append({
                "label": f"Bot pattern #{i + 1}", "injected_pattern": "bot", "action_type": action,
                "risk_pct": score["risk_pct"], "verified": bool(score["verified"]),
                "decision": score["decision"], "signals": score["signals"],
                "sponsor_amount": reward if score["verified"] else 0.0,
                "protected_value": 0.0 if score["verified"] else reward,
            })
        # 4 genuine supporter events (always inserted for the simulation demo)
        for i, donor in enumerate(donors):
            action = ["share", "vote", "share", "invite"][i % 4]
            features = _genuine_event(donor, f"{action}-sim-{secrets.token_hex(2)}")
            score = reg.score_event(features)
            reward = ACTION_REWARDS[action]
            recorded = _record_engagement(
                conn, donor_id=donor["id"], donor_name=donor["name"], campaign_id=campaign["id"],
                action_type=action, score=score, features=features, sponsor_amount=reward,
            )
            results.append({
                "label": donor["name"], "injected_pattern": "genuine", "action_type": action,
                "risk_pct": score["risk_pct"], "verified": bool(score["verified"]),
                "decision": score["decision"], "signals": score["signals"],
                "sponsor_amount": recorded["sponsor_amount"],
                "protected_value": 0.0,
            })
        updated = _load_campaign(conn, payload.campaign_id)
    shielded = sum(1 for r in results if r["injected_pattern"] == "bot" and not r["verified"])
    blocked = sum(1 for r in results if not r["verified"])
    genuine_ok = sum(1 for r in results if r["injected_pattern"] == "genuine" and r["verified"])
    protected = round(sum(r["protected_value"] for r in results), 2)
    released = round(sum(r["sponsor_amount"] for r in results if r["injected_pattern"] == "genuine" and r["verified"]), 2)
    return {
        "campaign_id": payload.campaign_id,
        "pet_name": campaign["pet_name"],
        "events": results,
        "summary": {
            "total": len(results),
            "blocked": blocked,
            "verified": sum(1 for r in results if r["verified"]),
            "bot_patterns_stopped": shielded,
            "genuine_supporters_passed": genuine_ok,
            "protected_rm": protected,
            "released_rm": released,
        },
        "campaign": _public_campaign(updated),
    }


# ---------------------------------------------------------------------------
# PawSquad community missions
# ---------------------------------------------------------------------------
@app.get("/api/pawsquad/overview", tags=["community"])
def pawsquad_overview(donor_id: str = "aisyah") -> dict[str, Any]:
    reg = get_registry()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with db() as conn:
        donor = _load_donor(conn, donor_id)
        if not donor:
            raise HTTPException(status_code=404, detail="Supporter profile not found.")
        campaigns = [_campaign_dict(r) for r in conn.execute("SELECT * FROM campaigns").fetchall()]
        done_rows = conn.execute(
            "SELECT campaign_id, action_type FROM engagements WHERE donor_id=? AND verified=1 AND substr(created_at,1,10)=?",
            (donor_id, today),
        ).fetchall()
        done = {(r["campaign_id"], r["action_type"]) for r in done_rows}
        stats_row = conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(verified),0) AS verified FROM engagements"
        ).fetchone()
        sponsor_total = conn.execute("SELECT COALESCE(SUM(amount),0) AS s FROM ledger WHERE entry_type='sponsor_micro'").fetchone()["s"]
    active = [c for c in campaigns if not c["fully_funded"] and c["remaining"] > 0]
    scored = []
    for c in active:
        rec = _recommend(reg, donor, c)
        scored.append((rec["fit_score"], c, rec))
    scored.sort(key=lambda t: -t[0])
    missions = []
    for _, c, rec in scored[:3]:
        mission = _public_campaign(c, rec)
        mission["rewards"] = {k: ACTION_REWARDS[k] for k in ACTION_REWARDS}
        mission["sponsors"] = {k: SPONSORS_BY_ACTION[k] for k in SPONSORS_BY_ACTION}
        mission["done_today"] = {k: (c["id"], k) in done for k in ACTION_REWARDS}
        missions.append(mission)
    action_meta = [
        {"key": "share", "label": "Share the story", "reward": ACTION_REWARDS["share"], "sponsor": SPONSORS_BY_ACTION["share"], "icon": "share", "hint": "Copy the appeal and send it to a friend or group."},
        {"key": "vote", "label": "Vote this week's bravest smile", "reward": ACTION_REWARDS["vote"], "sponsor": SPONSORS_BY_ACTION["vote"], "icon": "heart", "hint": "One verified vote per campaign each day."},
        {"key": "invite", "label": "Invite a friend to give", "reward": ACTION_REWARDS["invite"], "sponsor": SPONSORS_BY_ACTION["invite"], "icon": "users", "hint": "Share your invite link with someone who loves pets."},
    ]
    blocked = int(stats_row["total"]) - int(stats_row["verified"])
    return {
        "donor": {**donor, "initials": "".join(p[0] for p in donor["name"].split()[:2]).upper()},
        "missions": missions,
        "actions": action_meta,
        "stats": {
            "verified_actions": int(stats_row["verified"]),
            "blocked_events": blocked,
            "sponsor_contributed_rm": round(float(sponsor_total), 2),
            "shield_blocked_pct": reg.metrics["bot_model"]["at_operating_threshold"]["bots_blocked_pct"],
        },
    }


# ---------------------------------------------------------------------------
# Rescue Studio overview
# ---------------------------------------------------------------------------
@app.get("/api/studio/overview", tags=["studio"])
def studio_overview() -> dict[str, Any]:
    reg = get_registry()
    metrics = reg.metrics
    with db() as conn:
        campaigns = [_campaign_dict(r) for r in conn.execute("SELECT * FROM campaigns").fetchall()]
        donors = [_donor_dict(r) for r in conn.execute("SELECT * FROM donors ORDER BY sort_order ASC").fetchall()]
        pool_remaining = float(get_meta(conn, "match_pool_remaining", "0") or 0)
        pool_total = float(get_meta(conn, "match_pool_total", "5000") or 5000)

        triage = []
        for c in campaigns:
            p = reg.fundability_score(_campaign_features(c))
            urgency_norm = (int(c["urgency"]) - 1) / 4.0
            gap_ratio = c["remaining"] / max(c["goal_amount"], 1.0)
            days_pressure = max(0.0, min(1.0, 1.0 - c["days_left"] / 14.0))
            priority = 100 * (
                0.32 * urgency_norm
                + 0.28 * gap_ratio
                + 0.22 * p
                + 0.10 * (1.0 if c["match_active"] else 0.0)
                + 0.08 * days_pressure
            )
            if c["fully_funded"]:
                action = "Thank & close"
            elif c["days_left"] <= 3 and c["remaining"] > 0:
                action = "Final push"
            elif p < 0.45:
                action = "Split goal / rework"
            elif priority >= 58:
                action = "Boost now"
            else:
                action = "Nurture"
            reason_bits = [f"{c['urgency_label']} urgency", f"{round(c['progress_pct'] * 100)}% funded", f"{c['days_left']} days left", f"{round(p * 100)}% fundable"]
            assessment = reg.fundability_assessment(_campaign_features(c))
            triage.append({
                "id": c["id"], "pet_name": c["pet_name"], "species": c["species"], "photo_url": c["photo_url"],
                "urgency": c["urgency"], "urgency_label": c["urgency_label"], "progress_pct": c["progress_pct"],
                "remaining": c["remaining"], "goal_amount": c["goal_amount"], "days_left": c["days_left"],
                "fundability_pct": round(p * 100, 1), "priority": round(priority, 1),
                "recommended_action": action, "reason": " · ".join(reason_bits),
                "match_active": c["match_active"], "fully_funded": c["fully_funded"],
                "advice": assessment["advice"], "milestone": assessment["milestone"],
                "coach_message": assessment["coach_message"],
            })
        triage.sort(key=lambda x: -x["priority"])

        active = [c for c in campaigns if not c["fully_funded"]]
        open_need = sum(c["remaining"] for c in active)
        forecast = sum(c["remaining"] * next((t["fundability_pct"] / 100.0 for t in triage if t["id"] == c["id"]), 0.0) for c in active)
        total_raised = sum(c["raised_amount"] for c in campaigns)

        # Donor insights: next-best ask per donor across active campaigns.
        insights = []
        for donor in donors:
            best = None
            for c in active:
                rec = _recommend(reg, donor, c)
                if best is None or rec["fit_score"] > best["_fit"]:
                    best = {"_fit": rec["fit_score"], "campaign": c, "rec": rec}
            if best:
                insights.append({
                    "donor_id": donor["id"], "name": donor["name"], "label": donor["label"],
                    "species_pref": donor["species_pref"], "city": donor["city"],
                    "channel": best["rec"]["channel"], "initials": "".join(p[0] for p in donor["name"].split()[:2]).upper(),
                    "top_campaign": {
                        "id": best["campaign"]["id"], "pet_name": best["campaign"]["pet_name"],
                        "photo_url": best["campaign"]["photo_url"],
                    },
                    "best_ask": best["rec"]["best_ask"], "p_donate_pct": best["rec"]["p_donate_pct"],
                    "expected_value": best["rec"]["expected_value"], "reason": best["rec"]["reason"],
                })
        insights.sort(key=lambda x: -x["expected_value"])

        # Recent activity feed: donations + engagements merged by time.
        don_rows = conn.execute("SELECT * FROM donations ORDER BY created_at DESC LIMIT 12").fetchall()
        eng_rows = conn.execute("SELECT * FROM engagements ORDER BY created_at DESC LIMIT 16").fetchall()
        pet_by_id = {c["id"]: c["pet_name"] for c in campaigns}
        feed = []
        for r in don_rows:
            feed.append({
                "type": "donation", "created_at": r["created_at"], "who": r["donor_name"],
                "amount": r["amount"] + r["match_amount"], "campaign_id": r["campaign_id"],
                "pet_name": pet_by_id.get(r["campaign_id"], ""), "note": r["message"] or "Donation",
                "verified": True, "is_seed": r["is_seed"],
            })
        for r in eng_rows:
            verified = bool(r["verified"])
            feed.append({
                "type": "engagement" if verified else "blocked", "created_at": r["created_at"], "who": r["donor_name"],
                "amount": r["sponsor_amount"] if verified else 0.0, "campaign_id": r["campaign_id"],
                "pet_name": pet_by_id.get(r["campaign_id"], ""),
                "note": (f"Verified {r['action_type']} · {r['sponsor_name']}" if verified else f"{r['action_type']} blocked at {round(r['risk_score'] * 100)}% risk"),
                "verified": verified, "is_seed": r["is_seed"],
            })
        feed.sort(key=lambda x: x["created_at"], reverse=True)

        don_stats = conn.execute("SELECT COUNT(*) AS n, COALESCE(AVG(amount), 0) AS avg_amount, COALESCE(SUM(tip_amount), 0) AS tips FROM donations WHERE source='donor'").fetchone()
        eng_stats = conn.execute("SELECT COUNT(*) AS total, COALESCE(SUM(verified), 0) AS verified FROM engagements").fetchone()
        sponsor_total = conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM ledger WHERE entry_type='sponsor_micro'").fetchone()["s"]

    at_op = metrics["bot_model"]["at_operating_threshold"]
    kpis = {
        "total_raised_rm": round(total_raised, 2),
        "open_need_rm": round(open_need, 2),
        "forecast_14d_rm": round(forecast, 2),
        "active_campaigns": len(active),
        "funded_campaigns": len(campaigns) - len(active),
        "avg_donation_rm": round(float(don_stats["avg_amount"]), 2),
        "donations_count": int(don_stats["n"]),
        "verified_actions": int(eng_stats["verified"]),
        "blocked_events": int(eng_stats["total"] - eng_stats["verified"]),
        "checked_events": int(eng_stats["total"]),
        "sponsor_contributed_rm": round(float(sponsor_total), 2),
        "match_pool_remaining_rm": round(pool_remaining, 2),
        "match_pool_total_rm": round(pool_total, 2),
        "tips_contributed_rm": round(float(don_stats["tips"]), 2),
    }
    shield = {
        "threshold": round(reg.bot_threshold, 2),
        "bot_prevalence_pct": round(metrics["bot_model"]["bot_prevalence"] * 100, 1),
        "bots_blocked_pct": at_op["bots_blocked_pct"],
        "genuine_blocked_pct": at_op["genuine_blocked_pct"],
        "precision_pct": round(at_op["precision"] * 100, 1),
        "cost_saved_pct": at_op["cost_saved_pct"],
        "cost_per_10k_rm": at_op["shield_cost_per_10k_rm"],
        "no_filter_cost_per_10k_rm": at_op["no_filter_cost_per_10k_rm"],
    }
    return {
        "generated_at": _utc_now(),
        "kpis": kpis,
        "triage": triage,
        "donor_insights": insights,
        "activity": feed[:9],
        "shield": shield,
    }


# ---------------------------------------------------------------------------
# Model transparency & unit economics
# ---------------------------------------------------------------------------
def _economics() -> dict[str, Any]:
    reg = get_registry()
    m = reg.metrics
    donor_ms = float(m["donor_model"]["latency_ms"])
    fund_ms = float(m["fundability_model"]["latency_ms"])
    bot_ms = float(m["bot_model"]["latency_ms"])
    return {
        "inputs": {
            "hosting_usd_per_month": 5.0,
            "usd_to_myr": 4.4,
            "cpu_hour_usd": 0.04,
            "active_users": 1000,
            "sessions_per_user": 2,
            "campaigns_scored_per_session": 4,
            "shield_events_per_session": 2,
            "monthly_donor_conversion_pct": 14.0,
            "avg_gift_rm": 42.0,
            "tip_opt_in_pct": 30.0,
            "tip_pct": 5.0,
            "sponsor_micro_per_user_rm": 0.80,
            "gateway_fee_pct_note": "Payment processing is a pass-through cost in production (~1.5–2.8% for FPX/e-wallets/cards), NOT included in hosting + inference cost. In this demo checkout is simulated.",
        },
        "model_latency_ms": {"donor_ask_policy_batch_of_5": donor_ms, "fundability_single": fund_ms, "shield_single": bot_ms},
        "sizes_kb": m.get("sizes", {}),
        "demo_caps": {
            "rate_limit_donate_per_min": 30,
            "rate_limit_campaign_create_per_hour": 12,
            "max_demo_donation_rm": 5000,
            "max_photo_upload_mb": 5,
            "paid_api_calls": 0,
        },
    }


@app.get("/api/models", tags=["models"])
def models() -> dict[str, Any]:
    reg = get_registry()
    summary = reg.model_summary()
    summary["economics"] = _economics()
    summary["charts"] = {
        "donor_calibration": "/assets/charts/donor_calibration.png",
        "donor_policy_lift": "/assets/charts/donor_policy_lift.png",
        "donor_importance": "/assets/charts/donor_importance.png",
        "fund_calibration": "/assets/charts/fund_calibration.png",
        "fund_importance": "/assets/charts/fund_importance.png",
        "bot_curves": "/assets/charts/bot_curves.png",
        "bot_calibration": "/assets/charts/bot_calibration.png",
        "bot_importance": "/assets/charts/bot_importance.png",
    }
    return summary


# ---------------------------------------------------------------------------
# Photo upload (validated, random filename, resized)
# ---------------------------------------------------------------------------
@app.post("/api/uploads/photo", tags=["uploads"])
async def upload_photo(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    check_rate(request, "upload", 20, 300)
    raw = await file.read(config.MAX_PHOTO_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="No image received.")
    if len(raw) > config.MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Image is larger than 5 MB. Please upload a smaller photo.")
    try:
        with Image.open(__import__("io").BytesIO(raw)) as probe:
            if probe.format not in ("JPEG", "PNG", "WEBP"):
                raise HTTPException(status_code=415, detail="Please upload a JPG, PNG or WebP photo.")
            width, height = probe.size
            if width < 160 or height < 120:
                raise HTTPException(status_code=422, detail="Photo is too small. Use an image at least 160×120 pixels.")
            if width * height > 30_000_000:
                raise HTTPException(status_code=413, detail="Photo dimensions are too large (max 30 megapixels).")
        quality = score_photo_bytes(raw)
        image = prepare_photo(raw)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=415, detail="We could not read that image. Please upload a valid JPG, PNG or WebP.")
    uploads_dir = config.get_uploads_dir()
    name = f"{uuid.uuid4().hex}.jpg"
    image.save(uploads_dir / name, "JPEG", quality=84, optimize=True, progressive=True)
    return {"photo_url": f"/uploads/{name}", "photo_quality": quality, "size_kb": round((uploads_dir / name).stat().st_size / 1024, 1)}


# ---------------------------------------------------------------------------
# Frontend entry + SPA fallback
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(_frontend_dir() / "index.html")


_STATIC_SUFFIXES = {".js", ".css", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".ico", ".json", ".txt", ".webmanifest", ".map"}


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str) -> FileResponse:
    if full_path.startswith(("api/", "assets/", "uploads/", "docs", "openapi.json", "redoc")):
        raise HTTPException(status_code=404, detail="Not found")
    root = _frontend_dir().resolve()
    candidate = (root / full_path).resolve()
    if (
        full_path
        and root in candidate.parents
        and candidate.is_file()
        and candidate.suffix.lower() in _STATIC_SUFFIXES
    ):
        return FileResponse(candidate)
    return FileResponse(root / "index.html")
