"""Shared feature engineering for PawPulse models.

Both the offline training pipeline (ml/train_models.py) and the live
FastAPI inference service import these definitions, so the feature schema
used in the notebook is exactly the schema used in production.
"""
from __future__ import annotations

from typing import Any, Mapping

import numpy as np
import pandas as pd

ASKS = [10.0, 25.0, 35.0, 50.0, 100.0]
DEFAULT_ASK = 35.0
ASK_BEHAVIOUR_PROB = 0.2  # uniform random encouragement in logged data

CITIES = [
    "Kuala Lumpur",
    "Selangor",
    "Penang",
    "Johor",
    "Perak",
    "Sabah",
    "Sarawak",
    "Melaka",
    "Negeri Sembilan",
    "Pahang",
]

AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55+"]
AGE_MIDPOINTS = {"18-24": 21.0, "25-34": 29.5, "35-44": 39.5, "45-54": 49.5, "55+": 61.0}

SPECIES_PREFS = ["cat", "dog", "both"]
CHANNELS = ["whatsapp", "email", "in_app"]
THEMES = ["medical", "food", "rescue", "shelter"]
SPECIES = ["cat", "dog"]
CONDITIONS = ["healthy", "injured", "critically_ill", "special_needs", "senior"]
ACTION_TYPES = ["share", "vote", "invite", "fundraiser"]

# ---------------------------------------------------------------------------
# Donor response / optimal-ask model
# Target: P(donate | donor, campaign, ask, channel) and E[gift | donate]
# ---------------------------------------------------------------------------
DONOR_NUMERIC = [
    "ask",
    "affinity_cat",
    "affinity_dog",
    "capacity_rm",
    "avg_gift_rm",
    "donations_12m",
    "days_since_last_gift",
    "email_engagement",
    "whatsapp_opt_in",
    "is_recurring",
    "donor_age_mid",
    "log_capacity",
    "cap_norm",
    "log_ask_ratio",
    "ask_x_capnorm",
    "log_goal",
    "log_followers",
    "species_match",
    "city_match",
    "theme_match",
    "camp_urgency",
    "camp_goal_amount",
    "camp_match",
    "camp_photo_quality",
    "camp_has_video",
    "camp_story_length",
    "camp_days_left",
    "camp_verified",
    "camp_followers",
    "progress_pct",
]
DONOR_CATEGORICAL = [
    "donor_species_pref",
    "donor_age_group",
    "donor_channel_pref",
    "donor_theme_pref",
    "donor_city",
    "camp_species",
    "camp_condition",
    "camp_theme",
    "camp_city",
    "channel",
]
DONOR_COLUMNS = DONOR_NUMERIC + DONOR_CATEGORICAL

# ---------------------------------------------------------------------------
# Campaign fundability model
# Target: P(campaign reaches its goal within 14 days)
# ---------------------------------------------------------------------------
FUND_NUMERIC = [
    "urgency",
    "goal_amount",
    "photo_quality",
    "has_video",
    "story_length",
    "shelter_followers",
    "pet_age_months",
    "shelter_verified",
    "match_present",
    "log_goal",
    "log_followers",
    "story_fit",
]
FUND_CATEGORICAL = ["species", "condition", "theme", "city"]
FUND_COLUMNS = FUND_NUMERIC + FUND_CATEGORICAL

# ---------------------------------------------------------------------------
# Community engagement bot / abuse shield
# Target: P(event is automated / abusive | behavioural features)
# ---------------------------------------------------------------------------
BOT_NUMERIC = [
    "account_age_days",
    "events_last_hour",
    "unique_devices_24h",
    "ip_accounts_24h",
    "click_rate_per_min",
    "text_similarity",
    "profile_completeness",
    "has_avatar",
    "follower_count",
    "share_to_click_sec",
    "prior_flags",
    "hour_of_day",
]
BOT_CATEGORICAL = ["action_type"]
BOT_COLUMNS = BOT_NUMERIC + BOT_CATEGORICAL


def _truthy(value: Any) -> int:
    return 1 if bool(value) else 0


def make_donor_features(
    donor: Mapping[str, Any],
    campaign: Mapping[str, Any],
    ask: float,
    channel: str | None = None,
    progress_pct: float | None = None,
) -> dict[str, Any]:
    """Build one raw feature row for the donor response model."""
    channel = channel or donor.get("preferred_channel", "in_app")
    if progress_pct is None:
        raised = float(campaign.get("raised_amount", 0.0) or 0.0)
        goal = float(campaign.get("goal_amount", 1.0) or 1.0)
        progress_pct = max(0.0, min(1.5, raised / max(goal, 1.0)))
    pref = donor.get("species_pref", "both")
    species = campaign.get("species", "cat")
    species_match = 1.0 if pref == "both" or pref == species else 0.0
    city_match = 1.0 if donor.get("city") == campaign.get("city") else 0.0
    theme_match = 1.0 if donor.get("theme_pref") == campaign.get("theme") else 0.0
    capacity = float(donor.get("capacity_rm", 50.0))
    cap_norm = float(np.clip(np.log1p(capacity) / np.log1p(400.0), 0.0, 1.0))
    log_ask_ratio = float(np.log(max(float(ask), 1.0) / DEFAULT_ASK))
    goal_amount = float(campaign.get("goal_amount", 500.0))
    followers = float(campaign.get("shelter_followers", 1500))
    return {
        "ask": float(ask),
        "affinity_cat": float(donor.get("affinity_cat", 0.5)),
        "affinity_dog": float(donor.get("affinity_dog", 0.5)),
        "capacity_rm": float(donor.get("capacity_rm", 50.0)),
        "avg_gift_rm": float(donor.get("avg_gift_rm", 25.0)),
        "donations_12m": float(donor.get("donations_12m", 0.0)),
        "days_since_last_gift": float(donor.get("days_since_last_gift", 120.0)),
        "email_engagement": float(donor.get("email_engagement", 0.5)),
        "whatsapp_opt_in": _truthy(donor.get("whatsapp_opt_in", False)),
        "is_recurring": _truthy(donor.get("is_recurring", False)),
        "donor_age_mid": AGE_MIDPOINTS.get(str(donor.get("age_group", "25-34")), 30.0),
        "log_capacity": float(np.log1p(capacity)),
        "cap_norm": cap_norm,
        "log_ask_ratio": log_ask_ratio,
        "ask_x_capnorm": log_ask_ratio * cap_norm,
        "log_goal": float(np.log(goal_amount / 650.0)),
        "log_followers": float(np.log(followers / 1800.0)),
        "species_match": species_match,
        "city_match": city_match,
        "theme_match": theme_match,
        "camp_urgency": float(campaign.get("urgency", 3)),
        "camp_goal_amount": goal_amount,
        "camp_match": _truthy(campaign.get("match_active", campaign.get("match_present", 0))),
        "camp_photo_quality": float(campaign.get("photo_quality", 70)),
        "camp_has_video": _truthy(campaign.get("has_video", False)),
        "camp_story_length": float(campaign.get("story_length", 220)),
        "camp_days_left": float(campaign.get("days_left", 10)),
        "camp_verified": _truthy(campaign.get("shelter_verified", campaign.get("verified", True))),
        "camp_followers": followers,
        "progress_pct": float(progress_pct),
        "donor_species_pref": str(pref),
        "donor_age_group": str(donor.get("age_group", "25-34")),
        "donor_channel_pref": str(donor.get("preferred_channel", "in_app")),
        "donor_theme_pref": str(donor.get("theme_pref", "medical")),
        "donor_city": str(donor.get("city", "Kuala Lumpur")),
        "camp_species": str(species),
        "camp_condition": str(campaign.get("condition", "healthy")),
        "camp_theme": str(campaign.get("theme", "rescue")),
        "camp_city": str(campaign.get("city", "Kuala Lumpur")),
        "channel": str(channel),
    }


def donor_frame(rows: list[Mapping[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=DONOR_COLUMNS)


def with_ask(frame: pd.DataFrame, ask: float) -> pd.DataFrame:
    """Return a copy of a donor feature frame with the ask intervention applied,
    updating every derived ask feature consistently."""
    out = frame.copy()
    ask = float(ask)
    out["ask"] = ask
    out["log_ask_ratio"] = float(np.log(ask / DEFAULT_ASK))
    out["ask_x_capnorm"] = out["log_ask_ratio"] * out["cap_norm"]
    return out


def make_fund_features(draft: Mapping[str, Any]) -> dict[str, Any]:
    """Build one raw feature row for the campaign fundability model."""
    goal_amount = float(draft.get("goal_amount", 600.0))
    followers = float(draft.get("shelter_followers", 1500))
    story_length = float(draft.get("story_length", len(str(draft.get("story", "")))))
    return {
        "urgency": float(draft.get("urgency", 3)),
        "goal_amount": goal_amount,
        "photo_quality": float(draft.get("photo_quality", 70)),
        "has_video": _truthy(draft.get("has_video", False)),
        "story_length": story_length,
        "shelter_followers": followers,
        "pet_age_months": float(draft.get("age_months", draft.get("pet_age_months", 24))),
        "shelter_verified": _truthy(draft.get("shelter_verified", draft.get("verified", True))),
        "match_present": _truthy(draft.get("match_present", False)),
        "log_goal": float(np.log(goal_amount / 650.0)),
        "log_followers": float(np.log(followers / 1800.0)),
        "story_fit": 1.0 if 160 <= story_length <= 480 else 0.0,
        "species": str(draft.get("species", "cat")),
        "condition": str(draft.get("condition", "healthy")),
        "theme": str(draft.get("theme", "rescue")),
        "city": str(draft.get("city", "Kuala Lumpur")),
    }


def fund_frame(rows: list[Mapping[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=FUND_COLUMNS)


def make_bot_features(event: Mapping[str, Any]) -> dict[str, Any]:
    """Build one raw feature row for the engagement risk model."""
    return {
        "account_age_days": float(event.get("account_age_days", 30)),
        "events_last_hour": float(event.get("events_last_hour", 1)),
        "unique_devices_24h": float(event.get("unique_devices_24h", 1)),
        "ip_accounts_24h": float(event.get("ip_accounts_24h", 1)),
        "click_rate_per_min": float(event.get("click_rate_per_min", 0.5)),
        "text_similarity": float(event.get("text_similarity", 0.25)),
        "profile_completeness": float(event.get("profile_completeness", 0.75)),
        "has_avatar": _truthy(event.get("has_avatar", True)),
        "follower_count": float(event.get("follower_count", 120)),
        "share_to_click_sec": float(event.get("share_to_click_sec", 22)),
        "prior_flags": float(event.get("prior_flags", 0)),
        "hour_of_day": float(event.get("hour_of_day", 20)),
        "action_type": str(event.get("action_type", "share")),
    }


def bot_frame(rows: list[Mapping[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=BOT_COLUMNS)
