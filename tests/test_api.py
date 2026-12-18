"""PawPulse API test-suite.

Run from the repository root:

    pytest -q

The suite boots the real FastAPI app against a throw-away SQLite database and
temp uploads folder (set through the same environment variables the app reads
in production), so it never touches `data/pawpulse.db`.
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="pawpulse-tests-"))
os.environ["PAWPULSE_DB"] = str(_TMP / "test.db")
os.environ["PAWPULSE_UPLOADS_DIR"] = str(_TMP / "uploads")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from backend import main as app_main  # noqa: E402
from backend.seed_data import ACTION_REWARDS, SPONSORS_BY_ACTION, SPONSOR_NAME, seed_database  # noqa: E402

ASKS = {10.0, 25.0, 35.0, 50.0, 100.0}
SPONSOR_TOTAL = 5000.0
SPONSOR_START = 2200.0


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def client():
    with TestClient(app_main.app) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh_state(client):
    """Wipe every table and re-seed the demo data before each test."""
    with app_main.db() as conn:
        for table in ("donations", "engagements", "ledger", "campaigns", "donors", "meta"):
            conn.execute(f"DELETE FROM {table}")
    with app_main.db() as conn:
        seed_database(conn)
    app_main._rate_hits.clear()
    yield
    app_main._rate_hits.clear()


def _png_bytes(w: int, h: int, color=(200, 120, 80)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (w, h), color)
    # add a little texture so sharpness/contrast heuristics see something
    px = img.load()
    for x in range(0, w, 7):
        for y in range(0, h, 5):
            px[x, y] = (30 + (x * 3) % 200, 60 + (y * 5) % 170, 220 - (x + y) % 140)
    img.save(buf, "PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Health, donors
# ---------------------------------------------------------------------------
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "PawPulse"
    assert body["models_loaded"] is True
    assert body["campaigns"] == 8
    assert isinstance(body["trained_at"], str) and body["trained_at"]


def test_donors(client):
    r = client.get("/api/donors")
    assert r.status_code == 200
    donors = r.json()["donors"]
    assert len(donors) == 10
    first = donors[0]
    assert first["id"] == "aisyah"
    assert first["name"] == "Aisyah Rahman"
    assert first["initials"] == "AR"
    assert first["species_label"] == "Cat person"
    assert first["age_label"]
    assert {d["id"] for d in donors} >= {"aisyah", "daniel", "priya", "unclelim"}


# ---------------------------------------------------------------------------
# Campaign discovery
# ---------------------------------------------------------------------------
def test_campaigns_default_order_is_urgency(client):
    r = client.get("/api/campaigns")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 8
    assert body["donor"] is None
    items = body["campaigns"]
    keys = [(-c["urgency"], c["days_left"]) for c in items]
    assert keys == sorted(keys)
    assert all("rec" not in c for c in items)


def test_campaigns_recommended_for_donor(client):
    r = client.get("/api/campaigns", params={"donor_id": "aisyah", "sort": "recommended"})
    assert r.status_code == 200
    body = r.json()
    assert body["donor"] == {"id": "aisyah", "name": "Aisyah Rahman", "label": body["donor"]["label"], "initials": "AR"}
    items = body["campaigns"]
    assert len(items) == 8
    fits = [c["rec"]["fit_score"] for c in items]
    assert fits == sorted(fits, reverse=True)
    for c in items:
        rec = c["rec"]
        assert rec["best_ask"] in ASKS
        assert len(rec["asks"]) == 5
        assert 0 < rec["p_donate"] < 1
        assert rec["expected_value"] > 0
        assert rec["channel"] in ("whatsapp", "email", "in_app")
        assert rec["reason"]
        assert rec["impact_text"]
    # Aisyah is a cat lover in Selangor: her top pick should be a cat campaign.
    assert items[0]["species"] == "cat"
    assert items[0]["pet_name"] == "Taro"


def test_campaigns_other_sorts_and_filters(client):
    dogs = client.get("/api/campaigns", params={"species": "dog"}).json()["campaigns"]
    assert len(dogs) == 3
    assert {c["species"] for c in dogs} == {"dog"}

    search = client.get("/api/campaigns", params={"q": "LUNA"}).json()
    assert search["count"] == 1
    assert search["campaigns"][0]["id"] == "luna"

    by_city = client.get("/api/campaigns", params={"q": "penang"}).json()
    assert by_city["count"] >= 1
    assert all("penang" in (c["city"] + c["story"] + c["rescue_name"] + c["pet_name"] + c["breed"]).lower() for c in by_city["campaigns"])

    none = client.get("/api/campaigns", params={"q": "zzzz-no-such-pet"}).json()
    assert none["count"] == 0 and none["campaigns"] == []

    urgent = client.get("/api/campaigns", params={"sort": "urgent"}).json()["campaigns"]
    assert [c["urgency"] for c in urgent] == sorted([c["urgency"] for c in urgent], reverse=True)

    progress = client.get("/api/campaigns", params={"sort": "progress"}).json()["campaigns"]
    pcts = [c["progress_pct"] for c in progress]
    assert pcts == sorted(pcts, reverse=True)

    newest = client.get("/api/campaigns", params={"sort": "newest"}).json()["campaigns"]
    dates = [c["created_at"] for c in newest]
    assert dates == sorted(dates, reverse=True)

    # unknown species filter is ignored rather than crashing
    assert client.get("/api/campaigns", params={"species": "bird"}).json()["count"] == 8


def test_campaign_detail_with_donor(client):
    r = client.get("/api/campaigns/nala", params={"donor_id": "aisyah"})
    assert r.status_code == 200
    c = r.json()
    # Regression guard: the DB column is `rescue_verified`; it must be mapped to
    # `shelter_verified` before the fundability model scores the campaign.
    assert c["shelter_verified"] == 1
    assert c["fundability_pct"] == pytest.approx(77.9, abs=0.2)
    rec = c["rec"]
    assert rec["best_ask"] == 50.0
    assert rec["p_donate_pct"] == pytest.approx(27.0, abs=0.6)
    assert "matched 1:1" in rec["reason"]
    assert c["match_pool_remaining"] == SPONSOR_START
    assert c["goal_amount"] == 1850.0 and c["remaining"] == pytest.approx(1850.0 - c["raised_amount"], abs=0.01)
    assert isinstance(c["recent_donations"], list) and c["recent_donations"]
    assert isinstance(c["ledger_preview"], list) and c["ledger_preview"]
    assert c["cost_sum"] > 0 and c["cost_sum"] == pytest.approx(sum(i["amount"] for i in c["cost_items"]), abs=0.01)
    assert c["fully_funded"] is False


def test_campaign_detail_without_donor_and_404(client):
    r = client.get("/api/campaigns/luna")
    assert r.status_code == 200
    c = r.json()
    assert "rec" not in c
    assert c["shelter_verified"] in (0, 1)

    r = client.get("/api/campaigns/does-not-exist")
    assert r.status_code == 404
    assert r.json()["detail"] == "Campaign not found."


# ---------------------------------------------------------------------------
# Campaign creation (Campaign Autopilot -> publish)
# ---------------------------------------------------------------------------
ZIGGY = {
    "pet_name": "Ziggy",
    "species": "dog",
    "breed": "Mixed Breed",
    "age_months": 10,
    "gender": "Male",
    "city": "Kuala Lumpur",
    "condition": "injured",
    "goal_amount": 650,
    "days_left": 9,
    "story_notes": "Ziggy was found behind a wet market with a badly injured front leg and needs surgery within the week.",
    "rescue_name": "Island Paws Rescue",
    "shelter_verified": True,
    "shelter_followers": 1800,
    "match_present": True,
    "photo_url": "/assets/pets/luna.jpg",
    "photo_quality": 71.9,
    "has_video": False,
}


def test_create_campaign_matches_preview_score_and_blocks_duplicates(client):
    r = client.post("/api/campaigns", json=ZIGGY)
    assert r.status_code == 201, r.text
    body = r.json()
    camp = body["campaign"]
    plan = body["plan"]
    assert camp["id"].startswith("ziggy-")
    assert camp["pet_name"] == "Ziggy"
    assert camp["shelter_verified"] == 1
    assert camp["raised_amount"] == 0 and camp["is_seed"] == 0
    assert camp["rescue_verified"] == 1
    assert body["share_url"] == f"/#/pet/{camp['id']}"
    assert 160 <= len(plan["copy"]["story"]) <= 480
    assert plan["copy"]["headline"] and plan["copy"]["caption"]
    assert "Ziggy" in plan["copy"]["story"]

    detail = client.get(f"/api/campaigns/{camp['id']}").json()
    # The published page must show the same fundability the preview promised.
    assert detail["fundability_pct"] == pytest.approx(plan["assessment"]["fundability_pct"], abs=0.11)
    assert detail["fundability_pct"] >= 60.0

    dupe = client.post("/api/campaigns", json=ZIGGY)
    assert dupe.status_code == 409
    assert "already launched" in dupe.json()["detail"]

    # Changing the goal creates a distinct campaign
    other = dict(ZIGGY, goal_amount=900)
    r2 = client.post("/api/campaigns", json=other)
    assert r2.status_code == 201
    assert r2.json()["campaign"]["id"] != camp["id"]


def test_create_campaign_accepts_custom_copy(client):
    payload = dict(ZIGGY, pet_name="Bella", headline="Bella needs one operation", story="Bella is a gentle girl who needs surgery this week. Every ringgit goes straight to the vet.", caption="Help Bella heal.")
    r = client.post("/api/campaigns", json=payload)
    assert r.status_code == 201
    camp = r.json()["campaign"]
    assert camp["headline"] == "Bella needs one operation"
    assert camp["story"].startswith("Bella is a gentle girl")
    assert camp["updates"] and camp["updates"][0]["title"] == "Campaign launched"


@pytest.mark.parametrize(
    "patch, needle",
    [
        ({"city": "Atlantis"}, "city"),
        ({"photo_url": "https://evil.example/x.jpg"}, "photo_url"),
        ({"goal_amount": 10}, "goal_amount"),
        ({"goal_amount": 20000}, "goal_amount"),
        ({"pet_name": "   "}, "pet_name"),
        ({"days_left": 1}, "days_left"),
        ({"photo_quality": 10}, "photo_quality"),
        ({"rescue_name": "X"}, "rescue_name"),
        ({"shelter_followers": 9999999}, "shelter_followers"),
    ],
)
def test_create_campaign_validation(client, patch, needle):
    r = client.post("/api/campaigns", json=dict(ZIGGY, **patch))
    assert r.status_code == 422, r.text
    body = r.json()
    assert isinstance(body["detail"], str)
    assert needle in body["detail"]
    assert isinstance(body["errors"], list)


# ---------------------------------------------------------------------------
# AI endpoints
# ---------------------------------------------------------------------------
def test_ask_policy(client):
    r = client.post("/api/ai/ask-policy", json={"donor_id": "aisyah", "campaign_id": "nala"})
    assert r.status_code == 200
    s = r.json()
    assert s["best_ask"] in ASKS
    assert len(s["asks"]) == 5
    assert s["best_expected_value"] == pytest.approx(max(a["expected_value"] for a in s["asks"]), abs=1e-6)
    assert s["donor_name"] == "Aisyah Rahman" and s["pet_name"] == "Nala"
    assert "matched 1:1" in s["reason"]
    assert s["impact_text"]

    with_channel = client.post("/api/ai/ask-policy", json={"donor_id": "unclelim", "campaign_id": "nala", "channel": "email"}).json()
    assert with_channel["channel"] == "email"
    assert with_channel["best_ask"] in ASKS

    progress = client.post("/api/ai/ask-policy", json={"donor_id": "aisyah", "campaign_id": "nala", "progress_pct": 0.95}).json()
    assert progress["best_ask"] in ASKS

    assert client.post("/api/ai/ask-policy", json={"donor_id": "ghost", "campaign_id": "nala"}).status_code == 404
    assert client.post("/api/ai/ask-policy", json={"donor_id": "aisyah", "campaign_id": "ghost"}).status_code == 404
    assert client.post("/api/ai/ask-policy", json={"donor_id": "aisyah", "campaign_id": "nala", "channel": "sms"}).status_code == 422


def test_bot_check_genuine_and_bot(client):
    genuine = client.post("/api/ai/bot-check", json={}).json()
    assert genuine["verified"] is True
    assert genuine["threshold"] == pytest.approx(0.1, abs=1e-6)
    assert genuine["risk_score"] < 0.1 and genuine["decision"] == "verified"
    assert genuine["signals"]

    bot = client.post(
        "/api/ai/bot-check",
        json={
            "account_age_days": 4, "events_last_hour": 9, "unique_devices_24h": 3, "ip_accounts_24h": 6,
            "click_rate_per_min": 5.8, "text_similarity": 0.86, "profile_completeness": 0.34,
            "has_avatar": False, "follower_count": 120, "share_to_click_sec": 1.1, "prior_flags": 2,
            "hour_of_day": 3, "action_type": "share",
        },
    ).json()
    assert bot["verified"] is False and bot["decision"] == "blocked"
    assert bot["risk_score"] >= 0.1
    labels = {s["label"] for s in bot["signals"]}
    assert {"Bursty cadence", "Shared network", "Copy-paste wording"} <= labels

    assert client.post("/api/ai/bot-check", json={"text_similarity": 2}).status_code == 422


def test_campaign_plan_endpoint(client):
    r = client.post("/api/ai/campaign-plan", json={"pet_name": "Pip", "goal_amount": 650})
    assert r.status_code == 200
    plan = r.json()
    assert set(plan) == {"draft", "copy", "impact", "assessment"}
    a = plan["assessment"]
    assert 0 < a["fundability"] < 1
    assert a["band"] in ("strong", "likely", "stretch", "rethink")
    assert a["band_label"]
    assert 1 <= len(a["advice"]) <= 3
    for item in a["advice"]:
        assert set(item) >= {"action", "title", "detail", "impact_pp", "icon"}
        assert item["action"] in ("match", "photo", "verify", "story", "video", "share")
    assert a["coach_message"]
    assert plan["impact"]["example_text"]

    bigger = client.post("/api/ai/campaign-plan", json={"pet_name": "Pip", "goal_amount": 1500}).json()["assessment"]
    assert bigger["fundability"] <= a["fundability"] + 0.01

    unverified = client.post("/api/ai/campaign-plan", json={"pet_name": "Pip", "goal_amount": 650, "shelter_verified": False}).json()["assessment"]
    assert unverified["fundability"] < a["fundability"]
    assert any(item["action"] == "verify" for item in unverified["advice"])

    fund = client.post("/api/ai/fundability", json={"pet_name": "Pip", "goal_amount": 650})
    assert fund.status_code == 200
    assert set(fund.json()) == {"assessment", "copy", "impact"}

    bad = client.post("/api/ai/campaign-plan", json={"pet_name": "", "goal_amount": 650})
    assert bad.status_code == 422


# ---------------------------------------------------------------------------
# Donations: matching, tips, idempotency, limits
# ---------------------------------------------------------------------------
def test_donate_with_match_tip_and_replay(client):
    before = client.get("/api/campaigns/nala").json()
    payload = {
        "donor_id": "aisyah", "amount": 40, "tip_pct": 5, "payment_method": "tng",
        "idempotency_key": "idem-test-0001", "message": "  Get well soon,   Nala! ",
    }
    r = client.post("/api/campaigns/nala/donate", json=payload)
    assert r.status_code == 200, r.text
    rc = r.json()
    assert rc["duplicate"] is False
    assert rc["receipt_no"].startswith("PP-")
    assert rc["amount"] == 40.0 and rc["tip_amount"] == 2.0 and rc["total_charged"] == 42.0
    assert rc["match_amount"] == 40.0 and rc["matched_by"] == SPONSOR_NAME and rc["amount_to_rescue"] == 80.0
    assert rc["payment_method"] == "tng" and rc["payment_method_label"] == "Touch 'n Go eWallet"
    assert rc["payment_status"] == "simulated_paid"
    assert rc["donor_name"] == "Aisyah Rahman" and rc["pet_name"] == "Nala"
    assert rc["campaign_raised"] == pytest.approx(before["raised_amount"] + 80.0, abs=0.01)
    assert rc["campaign_remaining"] == pytest.approx(before["remaining"] - 80.0, abs=0.01)
    assert rc["impact"]["personal_text"] and rc["impact"]["total_text"]
    assert "5.3 days" in rc["impact"]["total_text"]
    assert "RM 2.00 platform tip" in rc["tip_note"]
    assert "100% of your gift" in rc["payout_note"]
    assert rc["message"] == "Get well soon, Nala!"
    assert "5.3 days of pain-free recovery" in rc["share_text"]

    # Replaying the same idempotency key must not double-charge or double-count.
    replay = client.post("/api/campaigns/nala/donate", json=payload).json()
    assert replay["duplicate"] is True
    assert replay["receipt_no"] == rc["receipt_no"]
    assert replay["campaign_raised"] == rc["campaign_raised"]

    after = client.get("/api/campaigns/nala").json()
    assert after["raised_amount"] == pytest.approx(before["raised_amount"] + 80.0, abs=0.01)
    assert after["match_pool_remaining"] == pytest.approx(SPONSOR_START - 40.0, abs=0.01)
    assert after["recent_donations"][0]["donor_name"] == "Aisyah Rahman"
    assert after["recent_donations"][0]["message"] == "Get well soon, Nala!"
    assert after["ledger_preview"][0]["entry_type"] == "sponsor_match"
    assert after["ledger_preview"][0]["amount"] == 40.0
    assert after["ledger_preview"][1]["entry_type"] == "donation"

    # A fresh key is a new donation.
    second = client.post("/api/campaigns/nala/donate", json=dict(payload, idempotency_key="idem-test-0002", tip_pct=10)).json()
    assert second["duplicate"] is False and second["receipt_no"] != rc["receipt_no"]
    assert second["tip_amount"] == 4.0 and second["total_charged"] == 44.0


def test_donate_without_match_and_gap_truncation(client):
    # Campaign with no match partner -> no sponsor top-up.
    plain = client.post("/api/campaigns", json=dict(ZIGGY, pet_name="Milo", match_present=False, goal_amount=300)).json()["campaign"]
    r = client.post(f"/api/campaigns/{plain['id']}/donate", json={"donor_id": "daniel", "amount": 30, "idempotency_key": "idem-plain-01"}).json()
    assert r["match_amount"] == 0.0 and r["matched_by"] is None
    assert r["amount_to_rescue"] == 30.0 and r["total_charged"] == 30.0
    assert r["campaign_raised"] == pytest.approx(30.0, abs=0.01)
    assert "No platform tip added" in r["tip_note"]

    # Matched campaign: the match never exceeds the remaining gap.
    matched = client.post("/api/campaigns", json=dict(ZIGGY, pet_name="Bella", match_present=True, goal_amount=50)).json()["campaign"]
    r2 = client.post(f"/api/campaigns/{matched['id']}/donate", json={"donor_id": "priya", "amount": 60, "idempotency_key": "idem-gap-0001"}).json()
    assert r2["match_amount"] == 50.0  # capped by the RM 50 gap, not by the RM 60 gift
    assert r2["amount_to_rescue"] == 110.0
    assert r2["campaign_raised"] == pytest.approx(110.0, abs=0.01)
    assert r2["campaign_remaining"] == 0.0
    assert r2["fully_funded"] is True
    assert r2["impact"]["total_text"]

    # Campaign is now fully funded; a further gift adds no match.
    r3 = client.post(f"/api/campaigns/{matched['id']}/donate", json={"donor_id": "priya", "amount": 20, "idempotency_key": "idem-gap-0002"}).json()
    assert r3["match_amount"] == 0.0 and r3["fully_funded"] is True


def test_donate_pool_exhaustion(client):
    with app_main.db() as conn:
        app_main.set_meta(conn, "match_pool_remaining", "10")
    r1 = client.post("/api/campaigns/nala/donate", json={"donor_id": "aisyah", "amount": 35, "idempotency_key": "idem-pool-0001"}).json()
    assert r1["match_amount"] == 10.0 and r1["amount_to_rescue"] == 45.0
    r2 = client.post("/api/campaigns/nala/donate", json={"donor_id": "aisyah", "amount": 25, "idempotency_key": "idem-pool-0002"}).json()
    assert r2["match_amount"] == 0.0 and r2["matched_by"] is None and r2["amount_to_rescue"] == 25.0
    detail = client.get("/api/campaigns/nala").json()
    assert detail["match_pool_remaining"] == 0.0
    assert detail["raised_amount"] == pytest.approx(1342.0 + 35 + 10 + 25, abs=0.01)


def test_donate_guest_and_boundaries(client):
    guest_before = client.get("/api/campaigns/nala").json()["raised_amount"]
    g = client.post("/api/campaigns/nala/donate", json={"donor_id": "guest", "amount": 1, "idempotency_key": "idem-guest-001"}).json()
    assert g["donor_name"] == "Guest Supporter"
    assert g["amount"] == 1.0 and g["tip_amount"] == 0.0 and g["total_charged"] == 1.0 and g["match_amount"] == 1.0
    assert g["campaign_raised"] == pytest.approx(guest_before + 2.0, abs=0.01)

    big = client.post("/api/campaigns/nala/donate", json={"donor_id": "unclelim", "amount": 5000, "idempotency_key": "idem-max-00001"}).json()
    assert big["amount"] == 5000.0 and big["total_charged"] == 5000.0
    assert big["match_amount"] <= SPONSOR_START - 1.0

    for bad, needle in [
        ({"donor_id": "aisyah", "amount": 0.5, "idempotency_key": "idem-bad-00001"}, "amount"),
        ({"donor_id": "aisyah", "amount": 5001, "idempotency_key": "idem-bad-00002"}, "amount"),
        ({"donor_id": "aisyah", "amount": 25, "tip_pct": 7, "idempotency_key": "idem-bad-00003"}, "tip_pct"),
        ({"donor_id": "aisyah", "amount": 25, "payment_method": "cash", "idempotency_key": "idem-bad-00004"}, "payment_method"),
        ({"donor_id": "aisyah", "amount": 25, "idempotency_key": "short"}, "idempotency_key"),
    ]:
        rb = client.post("/api/campaigns/nala/donate", json=bad)
        assert rb.status_code == 422, bad
        assert needle in rb.json()["detail"]

    assert client.post("/api/campaigns/ghost/donate", json={"donor_id": "aisyah", "amount": 25}).status_code == 404
    assert client.post("/api/campaigns/nala/donate", json={"donor_id": "ghost", "amount": 25}).status_code == 404


def test_donate_concurrent_idempotency(client):
    before = client.get("/api/campaigns/nala").json()["raised_amount"]
    payload = {"donor_id": "aisyah", "amount": 40, "idempotency_key": "idem-concurrent-1"}

    def fire(_):
        return client.post("/api/campaigns/nala/donate", json=payload)

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(fire, range(4)))
    assert all(r.status_code == 200 for r in responses)
    receipts = [r.json() for r in responses]
    assert len({x["receipt_no"] for x in receipts}) == 1
    assert sum(1 for x in receipts if x["duplicate"] is False) == 1
    after = client.get("/api/campaigns/nala").json()["raised_amount"]
    assert after == pytest.approx(before + 80.0, abs=0.01)


def test_donate_rate_limit(client):
    for i in range(30):
        r = client.post("/api/campaigns/nala/donate", json={"donor_id": "aisyah", "amount": 1, "idempotency_key": f"idem-rl-{i:04d}"})
        assert r.status_code == 200, (i, r.text)
    blocked = client.post("/api/campaigns/nala/donate", json={"donor_id": "aisyah", "amount": 1, "idempotency_key": "idem-rl-final"})
    assert blocked.status_code == 429
    assert "Too many requests" in blocked.json()["detail"]
    assert int(blocked.headers["Retry-After"]) >= 1


# ---------------------------------------------------------------------------
# PawSquad community engagement + Trust Shield
# ---------------------------------------------------------------------------
def test_engagement_verified_and_daily_dedup(client):
    before = client.get("/api/campaigns/taro").json()["raised_amount"]
    r = client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": "taro", "action_type": "share"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["verified"] is True
    assert e["threshold"] == pytest.approx(0.1, abs=1e-6)
    assert e["risk_score"] < 0.1
    assert e["sponsor_amount"] == ACTION_REWARDS["share"]
    assert e["sponsor_name"] == SPONSORS_BY_ACTION["share"]
    assert e["message"].startswith("Verified!")
    assert e["campaign"]["raised_amount"] == pytest.approx(before + 0.5, abs=0.01)
    assert e["pet_name"] == "Taro" and e["donor_name"] == "Aisyah Rahman"
    assert e["signals"]

    dup = client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": "taro", "action_type": "share"})
    assert dup.status_code == 409
    assert "already counted" in dup.json()["detail"]

    other_action = client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": "taro", "action_type": "invite"}).json()
    assert other_action["verified"] is True and other_action["sponsor_amount"] == ACTION_REWARDS["invite"]
    assert other_action["sponsor_name"] == SPONSORS_BY_ACTION["invite"]

    assert client.post("/api/engagement", json={"donor_id": "ghost", "campaign_id": "taro"}).status_code == 404
    assert client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": "ghost"}).status_code == 404
    assert client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": "taro", "action_type": "spam"}).status_code == 422


def test_simulate_swarm(client):
    before = client.get("/api/campaigns/nala").json()["raised_amount"]
    r = client.post("/api/engagement/simulate-swarm", json={"campaign_id": "nala"})
    assert r.status_code == 200, r.text
    body = r.json()
    events = body["events"]
    assert len(events) == 10
    bots = [e for e in events if e["injected_pattern"] == "bot"]
    real = [e for e in events if e["injected_pattern"] == "genuine"]
    assert len(bots) == 6 and len(real) == 4
    assert all(e["verified"] is False for e in bots)
    assert all(e["verified"] is True for e in real)
    s = body["summary"]
    assert s["total"] == 10 and s["blocked"] == 6 and s["verified"] == 4
    assert s["bot_patterns_stopped"] == 6 and s["genuine_supporters_passed"] == 4
    assert s["protected_rm"] == pytest.approx(sum(ACTION_REWARDS[e["action_type"]] for e in bots), abs=0.001)
    assert s["protected_rm"] == pytest.approx(2.90, abs=0.001)
    assert s["released_rm"] == pytest.approx(2.20, abs=0.001)
    assert body["campaign"]["raised_amount"] == pytest.approx(before + 2.20, abs=0.01)
    assert client.post("/api/engagement/simulate-swarm", json={"campaign_id": "ghost"}).status_code == 404


def test_pawsquad_overview(client):
    r = client.get("/api/pawsquad/overview", params={"donor_id": "aisyah"})
    assert r.status_code == 200
    body = r.json()
    assert body["donor"]["id"] == "aisyah" and body["donor"]["initials"] == "AR"
    assert len(body["missions"]) == 3
    for m in body["missions"]:
        assert m["fully_funded"] is False
        assert set(m["rewards"]) == {"share", "vote", "invite", "fundraiser"}
        assert set(m["done_today"]) == {"share", "vote", "invite", "fundraiser"}
        assert all(v is False for v in m["done_today"].values())
        assert m["rec"]["best_ask"] in ASKS
    fits = [m["rec"]["fit_score"] for m in body["missions"]]
    assert fits == sorted(fits, reverse=True)
    assert [a["key"] for a in body["actions"]] == ["share", "vote", "invite"]
    stats = body["stats"]
    assert stats["shield_blocked_pct"] == pytest.approx(97.58, abs=0.01)
    assert stats["verified_actions"] >= 0
    assert stats["blocked_events"] >= 0

    # After a verified action, the mission is flagged as done for today.
    client.post("/api/engagement", json={"donor_id": "aisyah", "campaign_id": body["missions"][0]["id"], "action_type": "share"})
    body2 = client.get("/api/pawsquad/overview", params={"donor_id": "aisyah"}).json()
    m0 = next(m for m in body2["missions"] if m["id"] == body["missions"][0]["id"])
    assert m0["done_today"]["share"] is True and m0["done_today"]["vote"] is False
    assert body2["stats"]["verified_actions"] == stats["verified_actions"] + 1

    assert client.get("/api/pawsquad/overview", params={"donor_id": "ghost"}).status_code == 404


# ---------------------------------------------------------------------------
# Rescue Studio
# ---------------------------------------------------------------------------
def test_studio_overview(client):
    r = client.get("/api/studio/overview")
    assert r.status_code == 200
    body = r.json()
    kpis = body["kpis"]
    assert set(kpis) >= {
        "total_raised_rm", "open_need_rm", "forecast_14d_rm", "active_campaigns", "funded_campaigns",
        "avg_donation_rm", "donations_count", "verified_actions", "blocked_events", "checked_events",
        "sponsor_contributed_rm", "match_pool_remaining_rm", "match_pool_total_rm", "tips_contributed_rm",
    }
    assert kpis["active_campaigns"] == 8 and kpis["funded_campaigns"] == 0
    assert kpis["match_pool_total_rm"] == SPONSOR_TOTAL
    assert kpis["match_pool_remaining_rm"] <= SPONSOR_START
    assert 0 < kpis["forecast_14d_rm"] <= kpis["open_need_rm"]
    assert kpis["total_raised_rm"] == pytest.approx(sum(c["raised_amount"] for c in client.get("/api/campaigns").json()["campaigns"]), abs=0.05)

    triage = body["triage"]
    assert len(triage) == 8
    priorities = [t["priority"] for t in triage]
    assert priorities == sorted(priorities, reverse=True)
    for t in triage:
        assert t["recommended_action"] in ("Boost now", "Final push", "Split goal / rework", "Nurture", "Thank & close")
        assert t["advice"] and t["coach_message"] and t["reason"]
        assert 0 <= t["fundability_pct"] <= 100
    nala = next(t for t in triage if t["id"] == "nala")
    assert nala["fundability_pct"] == pytest.approx(77.9, abs=0.2)
    # Nala's rescue is verified, so "verify" must not be suggested (regression guard).
    assert all(a["action"] != "verify" for t in triage for a in t["advice"] if t["id"] == "nala")

    insights = body["donor_insights"]
    assert len(insights) == 10
    evs = [i["expected_value"] for i in insights]
    assert evs == sorted(evs, reverse=True)
    for i in insights:
        assert i["best_ask"] in ASKS
        assert i["top_campaign"]["id"]

    assert 1 <= len(body["activity"]) <= 9
    shield = body["shield"]
    assert shield["threshold"] == pytest.approx(0.1, abs=1e-6)
    assert shield["bots_blocked_pct"] == pytest.approx(97.58, abs=0.01)
    assert shield["cost_saved_pct"] == pytest.approx(95.51, abs=0.01)
    assert shield["cost_per_10k_rm"] < shield["no_filter_cost_per_10k_rm"]


# ---------------------------------------------------------------------------
# Models, transparency and unit economics
# ---------------------------------------------------------------------------
def test_models_endpoint(client):
    r = client.get("/api/models")
    assert r.status_code == 200
    m = r.json()
    assert {"generated_at", "sizes", "data", "donor_model", "fundability_model", "bot_model", "economics", "charts"} <= set(m)
    assert len(m["charts"]) == 8
    for key, url in m["charts"].items():
        assert url.startswith("/assets/charts/") and url.endswith(".png")
        img = client.get(url)
        assert img.status_code == 200, key
        assert img.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert m["sizes"]["total_models_kb"] == pytest.approx(1112.9, abs=0.2)
    assert m["donor_model"]["propensity"]["auc"] > 0.78
    assert m["fundability_model"]["auc"] > 0.69
    assert m["bot_model"]["auc"] > 0.98
    assert m["bot_model"]["operating_threshold"] == pytest.approx(0.1, abs=1e-6)

    econ = m["economics"]
    assert econ["inputs"]["active_users"] == 1000
    assert econ["inputs"]["hosting_usd_per_month"] == 5.0
    assert econ["demo_caps"]["paid_api_calls"] == 0
    assert econ["demo_caps"]["max_demo_donation_rm"] == 5000
    assert econ["demo_caps"]["max_photo_upload_mb"] == 5
    assert econ["sizes_kb"]["total_models_kb"] == pytest.approx(1112.9, abs=0.2)
    assert set(econ["model_latency_ms"]) == {"donor_ask_policy_batch_of_5", "fundability_single", "shield_single"}


# ---------------------------------------------------------------------------
# Photo uploads
# ---------------------------------------------------------------------------
def test_upload_photo_success(client):
    data = _png_bytes(1400, 1000)
    r = client.post("/api/uploads/photo", files={"file": ("cat.png", data, "image/png")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["photo_url"].startswith("/uploads/") and body["photo_url"].endswith(".jpg")
    assert 35 <= body["photo_quality"] <= 98
    assert body["size_kb"] > 0

    served = client.get(body["photo_url"])
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/jpeg"
    saved = Path(os.environ["PAWPULSE_UPLOADS_DIR"]) / body["photo_url"].split("/")[-1]
    assert saved.is_file()
    with Image.open(saved) as im:
        assert im.size == (1200, 900)


def test_upload_photo_rejections(client):
    no_file = client.post("/api/uploads/photo")
    assert no_file.status_code == 422

    empty = client.post("/api/uploads/photo", files={"file": ("empty.jpg", b"", "image/jpeg")})
    assert empty.status_code == 400 and empty.json()["detail"] == "No image received."

    junk = client.post("/api/uploads/photo", files={"file": ("note.jpg", b"this is not an image", "image/jpeg")})
    assert junk.status_code == 415

    gif = io.BytesIO()
    Image.new("RGB", (200, 200), (10, 120, 200)).save(gif, "GIF")
    gif_res = client.post("/api/uploads/photo", files={"file": ("anim.gif", gif.getvalue(), "image/gif")})
    assert gif_res.status_code == 415 and "JPG, PNG or WebP" in gif_res.json()["detail"]

    small = client.post("/api/uploads/photo", files={"file": ("tiny.png", _png_bytes(100, 80), "image/png")})
    assert small.status_code == 422 and "too small" in small.json()["detail"]

    huge = client.post("/api/uploads/photo", files={"file": ("huge.jpg", b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 64), "image/jpeg")})
    assert huge.status_code == 413 and "larger than 5 MB" in huge.json()["detail"]


# ---------------------------------------------------------------------------
# Frontend delivery, SPA fallback, error handling
# ---------------------------------------------------------------------------
def test_spa_and_static_assets(client):
    root = client.get("/")
    assert root.status_code == 200
    assert root.headers["content-type"].startswith("text/html")
    assert "PawPulse" in root.text and '<script type="module" src="/app.js">' in root.text

    deep = client.get("/pet/nala")
    assert deep.status_code == 200 and deep.headers["content-type"].startswith("text/html")
    assert "PawPulse" in deep.text

    for path, ctype in [("/styles.css", "text/css"), ("/app.js", "javascript"), ("/assets/js/main.js", "javascript"), ("/assets/favicon.svg", "svg")]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert ctype in r.headers["content-type"], (path, r.headers["content-type"])

    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
    assert missing_api.json() == {"detail": "Not found"}

    missing_asset = client.get("/assets/definitely-missing.js")
    assert missing_asset.status_code == 404

    traversal = client.get("/assets/%2e%2e%2fbackend%2fconfig.py")
    assert traversal.status_code == 404
    assert "MAX_PHOTO_BYTES" not in traversal.text

    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200


def test_gzip_on_large_responses(client):
    r = client.get("/api/models", headers={"accept-encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers.get("content-encoding") == "gzip"
