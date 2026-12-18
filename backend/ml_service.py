"""Live inference service shared by the API layer and tests."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

import joblib
import numpy as np

from ml.features import (
    ASKS,
    bot_frame,
    donor_frame,
    fund_frame,
    make_bot_features,
    make_donor_features,
    make_fund_features,
)

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"
DONOR_ASKS = [float(a) for a in ASKS]


class ModelRegistry:
    def __init__(self) -> None:
        self.donor_artifact = joblib.load(ARTIFACTS_DIR / "donor_model.joblib")
        self.fund_artifact = joblib.load(ARTIFACTS_DIR / "fundability_model.joblib")
        self.bot_artifact = joblib.load(ARTIFACTS_DIR / "bot_model.joblib")
        self.metrics: dict[str, Any] = json.loads(
            (ARTIFACTS_DIR / "metrics.json").read_text(encoding="utf-8")
        )
        self.donor_clf = self.donor_artifact["classifier"]
        self.donor_gift = self.donor_artifact["gift_regressor"]
        self.fund_model = self.fund_artifact["model"]
        self.bot_model = self.bot_artifact["model"]
        self.bot_threshold = float(self.bot_artifact["threshold"])

    # ------------------------------------------------------------------ donor
    def donor_channel(self, donor: Mapping[str, Any]) -> str:
        ch = str(donor.get("preferred_channel", "in_app"))
        if ch == "whatsapp" and not bool(donor.get("whatsapp_opt_in", 0)):
            return "email"
        return ch

    def score_asks(
        self,
        donor: Mapping[str, Any],
        campaign: Mapping[str, Any],
        channel: str | None = None,
        progress_pct: float | None = None,
        asks: list[float] | None = None,
    ) -> dict[str, Any]:
        """Score the ask ladder for one donor x campaign pair in a single batch."""
        asks = [float(a) for a in (asks or DONOR_ASKS)]
        channel = channel or self.donor_channel(donor)
        if progress_pct is None:
            goal = float(campaign.get("goal_amount", 1.0) or 1.0)
            raised = float(campaign.get("raised_amount", 0.0) or 0.0)
            progress_pct = max(0.0, min(1.5, raised / max(goal, 1.0)))
        rows = [make_donor_features(donor, campaign, ask, channel, progress_pct) for ask in asks]
        X = donor_frame(rows)
        probs = self.donor_clf.predict_proba(X)[:, 1]
        mult = np.clip(self.donor_gift.predict(X), 0.5, 4.0)
        gift = np.array(asks) * mult
        ev = probs * gift
        ladder = [
            {
                "ask": float(ask),
                "p_donate": round(float(p), 4),
                "avg_gift": round(float(g), 2),
                "expected_value": round(float(e), 2),
            }
            for ask, p, g, e in zip(asks, probs, gift, ev)
        ]
        best_i = int(np.argmax(ev))
        return {
            "donor_id": donor.get("id"),
            "campaign_id": campaign.get("id"),
            "channel": channel,
            "progress_pct": round(float(progress_pct), 3),
            "asks": ladder,
            "best_ask": float(asks[best_i]),
            "best_p_donate": round(float(probs[best_i]), 4),
            "best_avg_gift": round(float(gift[best_i]), 2),
            "best_expected_value": round(float(ev[best_i]), 2),
        }

    # ------------------------------------------------------------ fundability
    def fundability_score(self, draft: Mapping[str, Any]) -> float:
        X = fund_frame([make_fund_features(draft)])
        return float(self.fund_model.predict_proba(X)[0, 1])

    def fundability_assessment(self, draft: Mapping[str, Any]) -> dict[str, Any]:
        base = self.fundability_score(draft)
        if base >= 0.75:
            band, band_label = "strong", "Strong"
        elif base >= 0.55:
            band, band_label = "likely", "Likely to fund"
        elif base >= 0.35:
            band, band_label = "stretch", "Stretch goal"
        else:
            band, band_label = "rethink", "Needs a rethink"

        story_length = int(draft.get("story_length") or len(str(draft.get("story", ""))) or 0)
        work = dict(draft)
        work["story_length"] = story_length
        candidates: list[dict[str, Any]] = []

        def add(action: str, title: str, detail: str, alt: Mapping[str, Any], icon: str) -> None:
            delta = self.fundability_score(alt) - base
            if delta > 0.008:
                candidates.append(
                    {
                        "action": action,
                        "title": title,
                        "detail": detail,
                        "impact_pp": round(delta * 100, 1),
                        "icon": icon,
                    }
                )

        if not bool(work.get("match_present")):
            alt = dict(work); alt["match_present"] = 1
            add("match", "Add a 1:1 match partner", "Matched campaigns feel like a double gift — and edge closer to their goal.", alt, "sparkles")
        pq = float(work.get("photo_quality", 66))
        if pq < 80:
            alt = dict(work); alt["photo_quality"] = min(95.0, pq + 20.0)
            add("photo", "Upgrade your cover photo", "A brighter, close-up face shot is the single cheapest conversion lift.", alt, "camera")
        if not bool(work.get("shelter_verified", 1)):
            alt = dict(work); alt["shelter_verified"] = 1
            add("verify", "Complete rescue verification", "Verified rescues raise more because donors can see exactly who receives the funds.", alt, "shield")
        if story_length and (story_length < 160 or story_length > 480):
            alt = dict(work); alt["story_length"] = 260
            add("story", "Tighten the story to 160–480 characters", "Short, specific stories with one clear need perform best on mobile.", alt, "edit")
        if not bool(work.get("has_video")):
            alt = dict(work); alt["has_video"] = 1
            add("video", "Add a 15-second clip", "A short clip of the pet moving and eating builds trust faster than another paragraph.", alt, "video")

        candidates.sort(key=lambda item: item["impact_pp"], reverse=True)
        advice = candidates[:3]
        if not advice:
            advice = [
                {
                    "action": "share",
                    "title": "Share at 8–10pm tonight",
                    "detail": "Your setup is solid. Post an update and ask three supporters to share it — momentum is the best predictor of a finish.",
                    "impact_pp": 0.0,
                    "icon": "heart",
                }
            ]

        # Goal coach: largest goal (<= requested) that clears 55% predicted success.
        goal = float(work.get("goal_amount", 500.0))
        milestone: dict[str, Any] | None = None
        if base < 0.55:
            factor = 1.0
            while factor >= 0.5:
                candidate_goal = max(50.0, round(goal * factor / 10.0) * 10.0)
                alt = dict(work); alt["goal_amount"] = candidate_goal
                prob = self.fundability_score(alt)
                if prob >= 0.55:
                    if candidate_goal < goal * 0.96:
                        milestone = {
                            "goal": candidate_goal,
                            "probability": round(prob, 4),
                            "coverage_pct": round(candidate_goal / goal * 100),
                            "message": f"Launch a RM {candidate_goal:,.0f} milestone first — it covers {candidate_goal / goal * 100:.0f}% of the need and is predicted to be {prob * 100:.0f}% likely to fund. Unlock phase two once it fills.",
                        }
                    break
                factor -= 0.025

        return {
            "fundability": round(base, 4),
            "fundability_pct": round(base * 100, 1),
            "band": band,
            "band_label": band_label,
            "advice": advice,
            "milestone": milestone,
            "coach_message": (
                milestone["message"] if milestone
                else (f"Predicted {base * 100:.0f}% likely to reach RM {goal:,.0f} within 14 days."
                      if base >= 0.55 else "This goal is a stretch. Try a smaller milestone, a match partner or a stronger photo.")
            ),
        }

    # ---------------------------------------------------------------- shield
    def score_event(self, event: Mapping[str, Any]) -> dict[str, Any]:
        X = bot_frame([make_bot_features(event)])
        risk = float(self.bot_model.predict_proba(X)[0, 1])
        verified = bool(risk < self.bot_threshold)
        signals = _event_signals(event, verified)
        return {
            "risk_score": round(risk, 4),
            "risk_pct": round(risk * 100, 1),
            "threshold": round(self.bot_threshold, 3),
            "verified": verified,
            "decision": "verified" if verified else "blocked",
            "signals": signals,
        }

    def model_summary(self) -> dict[str, Any]:
        return {
            "generated_at": self.metrics.get("generated_at"),
            "sizes": self.metrics.get("sizes", {}),
            "data": self.metrics.get("data", {}),
            "donor_model": {k: v for k, v in self.metrics["donor_model"].items() if k != "top_features"},
            "fundability_model": {k: v for k, v in self.metrics["fundability_model"].items() if k != "top_features"},
            "bot_model": {k: v for k, v in self.metrics["bot_model"].items() if k != "top_features"},
        }


def _event_signals(event: Mapping[str, Any], verified: bool) -> list[dict[str, str]]:
    suspicious: list[dict[str, str]] = []
    positive: list[dict[str, str]] = []
    events = float(event.get("events_last_hour", 0))
    ip_accounts = float(event.get("ip_accounts_24h", 1))
    text_sim = float(event.get("text_similarity", 0))
    age = float(event.get("account_age_days", 0))
    share_click = float(event.get("share_to_click_sec", 0))
    completeness = float(event.get("profile_completeness", 0))
    flags = float(event.get("prior_flags", 0))
    if events >= 4:
        suspicious.append({"label": "Bursty cadence", "detail": f"{events:.0f} actions in the last hour", "tone": "warn"})
    else:
        positive.append({"label": "Natural cadence", "detail": f"{events:.0f} action(s) in the last hour", "tone": "ok"})
    if ip_accounts >= 3:
        suspicious.append({"label": "Shared network", "detail": f"{ip_accounts:.0f} accounts active on one IP today", "tone": "warn"})
    else:
        positive.append({"label": "Unique device & network", "detail": "No shared-IP cluster detected", "tone": "ok"})
    if text_sim >= 0.65:
        suspicious.append({"label": "Copy-paste wording", "detail": f"{text_sim * 100:.0f}% similar to known spam templates", "tone": "warn"})
    else:
        positive.append({"label": "Original wording", "detail": f"Only {text_sim * 100:.0f}% similar to trending spam text", "tone": "ok"})
    if age < 14:
        suspicious.append({"label": "Brand-new account", "detail": f"Created {age:.0f} day(s) ago", "tone": "warn"})
    else:
        positive.append({"label": "Aged account", "detail": f"{age:.0f} days of history", "tone": "ok"})
    if share_click < 4:
        suspicious.append({"label": "Superhuman timing", "detail": f"Clicked {share_click:.1f}s after opening", "tone": "warn"})
    else:
        positive.append({"label": "Human click timing", "detail": f"{share_click:.0f}s between opening and acting", "tone": "ok"})
    if completeness < 0.55 or not bool(event.get("has_avatar", 1)):
        suspicious.append({"label": "Sparse profile", "detail": f"{completeness * 100:.0f}% complete · no avatar", "tone": "warn"})
    if flags >= 1:
        suspicious.append({"label": "Prior community flags", "detail": f"{flags:.0f} earlier report(s)", "tone": "warn"})

    if verified:
        # Lead with reassuring signals; show one caution if present.
        picked = positive[:2] + suspicious[:1]
    else:
        picked = suspicious[:3] if suspicious else positive[:1]
    return picked


@lru_cache(maxsize=1)
def get_registry() -> ModelRegistry:
    return ModelRegistry()
