"""Documented synthetic data simulator for PawPulse.

No live PetFinder.my data is scraped or queried. All training data is
generated from the transparent behavioural processes below and is intended
to demonstrate sound modelling methodology; the production path is to
retrain the same pipelines on PetFinder.my's anonymised logs.

Three coupled processes are simulated:
1. Donor response to randomised ask amounts (logged-bandit style).
2. Campaign fundraising success within a 14-day window.
3. Community engagement events, some automated / abusive.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ml.features import (
    ACTION_TYPES,
    AGE_GROUPS,
    ASKS,
    CHANNELS,
    CITIES,
    CONDITIONS,
    DEFAULT_ASK,
    DONOR_COLUMNS,
    FUND_COLUMNS,
    SPECIES_PREFS,
    THEMES,
)

CITY_PROBS = [0.22, 0.24, 0.12, 0.11, 0.08, 0.07, 0.05, 0.05, 0.04, 0.02]
AGE_PROBS = [0.16, 0.30, 0.25, 0.18, 0.11]
THEME_PROBS = [0.34, 0.24, 0.24, 0.18]
CONDITION_PROBS = [0.34, 0.25, 0.11, 0.12, 0.18]
ACTION_PROBS = [0.52, 0.26, 0.14, 0.08]
ASK_SENSITIVITY_BASE = 2.95
ASK_SENSITIVITY_CAP = 2.35


def sigmoid(x: Any) -> Any:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def _cap_norm(capacity_rm: float) -> float:
    return float(np.clip(np.log1p(capacity_rm) / np.log1p(400.0), 0.0, 1.0))


# ---------------------------------------------------------------------------
# 1. Donors
# ---------------------------------------------------------------------------
def generate_donors(n: int = 8000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    species_pref = rng.choice(SPECIES_PREFS, size=n, p=[0.40, 0.38, 0.22])
    affinity_cat = np.where(
        species_pref == "cat", 0.92, np.where(species_pref == "both", 0.70, 0.15)
    ) + rng.normal(0, 0.08, n)
    affinity_dog = np.where(
        species_pref == "dog", 0.92, np.where(species_pref == "both", 0.70, 0.15)
    ) + rng.normal(0, 0.08, n)
    affinity_cat = np.clip(affinity_cat, 0, 1)
    affinity_dog = np.clip(affinity_dog, 0, 1)

    city = rng.choice(CITIES, size=n, p=CITY_PROBS)
    age_group = rng.choice(AGE_GROUPS, size=n, p=AGE_PROBS)
    # Bimodal giving capacity: a broad base of micro-donors plus a smaller
    # segment of major donors, so the optimal ask differs sharply by segment.
    is_major = rng.random(n) < 0.38
    capacity = np.where(
        is_major,
        rng.lognormal(mean=np.log(170), sigma=0.40, size=n),
        rng.lognormal(mean=np.log(28), sigma=0.35, size=n),
    )
    capacity = np.clip(capacity, 8, 400).round(0)
    avg_gift = np.clip(capacity * 0.22 + rng.normal(0, 6, n), 5, 200).round(0)
    donations_12m = np.clip(rng.poisson(0.7 + capacity / 45.0), 0, 30)
    days_since = np.clip(rng.gamma(2.0, 70.0, n), 3, 420).round(0)
    email_engagement = np.clip(rng.beta(2.2, 2.2, n), 0.02, 0.99)
    middle_age = np.isin(age_group, ["25-34", "35-44", "45-54"])
    whatsapp_opt_in = rng.random(n) < np.where(middle_age, 0.70, 0.50)
    # Channel preference is constrained by WhatsApp opt-in.
    channel_pref = np.where(
        whatsapp_opt_in,
        rng.choice(CHANNELS, size=n, p=[0.64, 0.23, 0.13]),
        rng.choice(["email", "in_app"], size=n, p=[0.62, 0.38]),
    )
    is_recurring = (rng.random(n) < (0.16 + 0.16 * (capacity > 90))).astype(int)
    theme_pref = rng.choice(THEMES, size=n, p=THEME_PROBS)

    donors = pd.DataFrame(
        {
            "donor_id": [f"DN{i:05d}" for i in range(n)],
            "species_pref": species_pref,
            "affinity_cat": affinity_cat.round(3),
            "affinity_dog": affinity_dog.round(3),
            "capacity_rm": capacity,
            "avg_gift_rm": avg_gift,
            "donations_12m": donations_12m,
            "days_since_last_gift": days_since,
            "email_engagement": email_engagement.round(3),
            "whatsapp_opt_in": whatsapp_opt_in.astype(int),
            "preferred_channel": channel_pref,
            "is_recurring": is_recurring,
            "theme_pref": theme_pref,
            "age_group": age_group,
            "city": city,
        }
    )
    return donors


# ---------------------------------------------------------------------------
# 2. Campaigns and fundability process
# ---------------------------------------------------------------------------
def generate_campaigns(n: int = 2500, seed: int = 43) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    species = rng.choice(["cat", "dog"], size=n, p=[0.55, 0.45])
    condition = rng.choice(CONDITIONS, size=n, p=CONDITION_PROBS)
    theme_raw = rng.choice(THEMES, size=n, p=THEME_PROBS)
    medical = np.isin(condition, ["injured", "critically_ill"])
    theme = np.where(medical & (rng.random(n) < 0.82), "medical", theme_raw)
    urgency_base = np.select(
        [condition == "critically_ill", condition == "injured", condition == "special_needs",
         condition == "senior", condition == "healthy"],
        [4.75, 3.85, 3.15, 2.75, 2.10],
        default=3.0,
    )
    urgency = np.clip(np.round(urgency_base + rng.normal(0, 0.65, n)), 1, 5).astype(int)
    goal = np.clip(np.round(rng.lognormal(np.log(750), 0.55, n) / 10) * 10, 150, 3500)
    photo_quality = np.clip(np.round(rng.normal(72, 12, n)), 35, 98)
    has_video = (rng.random(n) < 0.25).astype(int)
    story_length = np.clip(np.round(rng.normal(265, 90, n)), 70, 620).astype(int)
    shelter_verified = (rng.random(n) < 0.85).astype(int)
    followers = np.clip(np.round(rng.lognormal(np.log(1800), 1.0, n)), 80, 30000)
    match_present = (rng.random(n) < 0.30).astype(int)
    city = rng.choice(CITIES, size=n, p=CITY_PROBS)
    age_months = np.clip(np.round(rng.lognormal(np.log(24), 0.8, n)), 2, 144).astype(int)
    age_months = np.where(
        condition == "senior", np.clip(age_months + 72, 84, 180), age_months
    )
    days_left = rng.integers(4, 22, n)
    progress_pct = np.round(rng.uniform(0, 0.85, n), 3)

    story_bonus = np.where((story_length >= 160) & (story_length <= 480), 0.10, -0.06)
    urgency_adj = urgency - 3.1
    logit = (
        -0.42
        - 0.95 * np.log(goal / 650.0)
        + 0.27 * urgency_adj
        + 0.013 * (photo_quality - 72)
        + 0.50 * match_present
        + (0.46 * shelter_verified - 0.62 * (1 - shelter_verified))
        + 0.17 * has_video
        + 0.24 * np.log(followers / 1800.0)
        + 0.26 * (theme == "medical")
        + 0.10 * (species == "cat")
        + story_bonus
        + 0.10 * (age_months <= 12)
        - 0.08 * (age_months >= 96)
        + 0.10 * (condition == "critically_ill")
    )
    noise = rng.normal(0, 0.62, n)
    funded_14d = (rng.random(n) < sigmoid(logit + noise)).astype(int)

    campaigns = pd.DataFrame(
        {
            "campaign_id": [f"HC{i:05d}" for i in range(n)],
            "species": species,
            "condition": condition,
            "theme": theme,
            "urgency": urgency,
            "goal_amount": goal.astype(float),
            "photo_quality": photo_quality.astype(float),
            "has_video": has_video,
            "story_length": story_length.astype(float),
            "shelter_verified": shelter_verified,
            "shelter_followers": followers.astype(float),
            "match_present": match_present,
            "city": city,
            "age_months": age_months.astype(float),
            "days_left": days_left.astype(float),
            "progress_pct": progress_pct.astype(float),
            "funded_14d": funded_14d,
        }
    )
    return campaigns


# ---------------------------------------------------------------------------
# 3. Donor response process
# ---------------------------------------------------------------------------
def donor_true_logit(
    donor: dict[str, Any] | pd.Series,
    campaign: dict[str, Any] | pd.Series,
    ask: float,
    channel: str,
    progress_pct: float,
) -> float:
    """Noiseless log-odds of a donation; also used as the policy oracle."""
    cap_n = _cap_norm(float(donor["capacity_rm"]))
    pref = str(donor["species_pref"])
    species = str(campaign["species"])
    species_match = 1.0 if pref == "both" or pref == species else 0.0
    affinity = float(donor["affinity_cat"] if species == "cat" else donor["affinity_dog"])
    city_match = 1.0 if str(donor["city"]) == str(campaign["city"]) else 0.0
    theme_match = 1.0 if str(donor["theme_pref"]) == str(campaign["theme"]) else 0.0
    channel_match = 1.0 if str(donor["preferred_channel"]) == str(channel) else 0.0
    ask_sensitivity = ASK_SENSITIVITY_BASE - ASK_SENSITIVITY_CAP * cap_n
    conditions = str(campaign["condition"])
    logit = (
        -3.38
        + 0.55 * (cap_n - 0.36)
        + 0.35 * (min(float(donor["donations_12m"]), 12.0) / 12.0 - 0.25)
        + 0.50 * (float(donor["email_engagement"]) - 0.5)
        - 0.0015 * max(0.0, float(donor["days_since_last_gift"]) - 60.0)
        + 1.45 * (affinity - 0.45)
        + 0.38 * theme_match
        + 0.30 * city_match
        + 0.20 * (float(campaign["urgency"]) - 3.1)
        + 0.42 * float(campaign["match_present"])
        + 0.012 * (float(campaign["photo_quality"]) - 72.0)
        + 0.14 * float(campaign["has_video"])
        + (0.15 * float(campaign["shelter_verified"]) - 0.70 * (1 - float(campaign["shelter_verified"])))
        - 0.32 * np.log(float(campaign["goal_amount"]) / 650.0)
        + (0.10 if 160 <= float(campaign["story_length"]) <= 480 else -0.06)
        + 0.35 * float(progress_pct)
        + 0.32 * channel_match - 0.10 * (1 - channel_match)
        - ask_sensitivity * np.log(float(ask) / DEFAULT_ASK)
        + 0.08 * (conditions == "critically_ill")
    )
    return float(logit)


def donor_true_prob(
    donor: dict[str, Any] | pd.Series,
    campaign: dict[str, Any] | pd.Series,
    ask: float,
    channel: str | None = None,
    progress_pct: float | None = None,
) -> float:
    channel = channel or str(donor["preferred_channel"])
    if progress_pct is None:
        progress_pct = float(campaign.get("progress_pct", 0.3))
    return float(sigmoid(donor_true_logit(donor, campaign, ask, channel, progress_pct)))


def donor_true_gift_mean(
    donor: dict[str, Any] | pd.Series,
    campaign: dict[str, Any] | pd.Series,
    ask: float,
) -> float:
    cap_n = _cap_norm(float(donor["capacity_rm"]))
    # Mean of the lognormal multiplier used in sampling.
    return float(ask * (1.016 + 0.28 * cap_n + 0.04 * float(campaign["match_present"])))


def donor_true_ev(
    donor: dict[str, Any] | pd.Series,
    campaign: dict[str, Any] | pd.Series,
    ask: float,
    channel: str | None = None,
    progress_pct: float | None = None,
) -> float:
    p = donor_true_prob(donor, campaign, ask, channel, progress_pct)
    return p * donor_true_gift_mean(donor, campaign, ask)


def _build_interaction_rows(
    donors: pd.DataFrame, campaigns: pd.DataFrame, rng: np.random.Generator
) -> pd.DataFrame:
    """One row per solicitation with a uniformly randomised ask amount."""
    n_donors = len(donors)
    n_sol = 5
    donor_idx = np.repeat(np.arange(n_donors), n_sol)
    campaign_idx = rng.integers(0, len(campaigns), size=n_donors * n_sol)
    ask_idx = rng.integers(0, len(ASKS), size=n_donors * n_sol)  # uniform -> behaviour prob 0.2
    campaigns_rep = campaigns.iloc[campaign_idx].reset_index(drop=True)
    donors_rep = donors.iloc[donor_idx].reset_index(drop=True)
    asks = np.array(ASKS)[ask_idx]
    progress = np.round(rng.uniform(0, 0.85, size=n_donors * n_sol), 3)

    # Channel is sampled around the donor's preference (WhatsApp only if opted in).
    channels = np.empty(n_donors * n_sol, dtype=object)
    for i in range(n_donors * n_sol):
        pref = donors_rep.at[i, "preferred_channel"]
        if pref == "whatsapp":
            channels[i] = rng.choice(CHANNELS, p=[0.78, 0.12, 0.10])
        elif pref == "email":
            channels[i] = rng.choice(CHANNELS, p=[0.18, 0.66, 0.16])
        else:
            channels[i] = rng.choice(CHANNELS, p=[0.20, 0.22, 0.58])

    logits = np.zeros(n_donors * n_sol)
    for i in range(n_donors * n_sol):
        logits[i] = donor_true_logit(
            donors_rep.iloc[i], campaigns_rep.iloc[i], asks[i], channels[i], progress[i]
        )
    probs = sigmoid(logits + rng.normal(0, 0.55, size=n_donors * n_sol))
    response = (rng.random(n_donors * n_sol) < probs).astype(int)

    cap_n = np.array([_cap_norm(x) for x in donors_rep["capacity_rm"]])
    mean_factor = 1.016 + 0.28 * cap_n + 0.04 * campaigns_rep["match_present"].to_numpy()
    gifts = np.zeros(n_donors * n_sol)
    positive = response == 1
    if positive.any():
        sigma = 0.18
        mu = np.log(mean_factor[positive]) - 0.5 * sigma**2
        mult = np.exp(rng.normal(mu, sigma))
        mult = np.clip(mult, 0.5, 4.0)
        gifts[positive] = np.round(asks[positive] * mult, 2)

    rows = pd.DataFrame(
        {
            "donor_id": donors_rep["donor_id"].to_numpy(),
            "campaign_id": campaigns_rep["campaign_id"].to_numpy(),
            "ask": asks,
            "channel": channels,
            "progress_pct": progress,
            "responded": response,
            "gift_amount": gifts,
            "behaviour_prob": 1.0 / len(ASKS),
        }
    )
    # Feature matrix for training.
    from ml.features import make_donor_features

    feature_rows = []
    for i in range(n_donors * n_sol):
        feature_rows.append(
            make_donor_features(
                donors_rep.iloc[i], campaigns_rep.iloc[i], asks[i], channels[i], progress[i]
            )
        )
    features = pd.DataFrame(feature_rows, columns=DONOR_COLUMNS).drop(
        columns=["ask", "channel", "progress_pct"]
    )
    return pd.concat([rows.reset_index(drop=True), features.reset_index(drop=True)], axis=1)


def generate_donor_interactions(
    donors: pd.DataFrame, campaigns: pd.DataFrame, seed: int = 44
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return _build_interaction_rows(donors, campaigns, rng)


# ---------------------------------------------------------------------------
# 4. Engagement / bot process
# ---------------------------------------------------------------------------
def generate_engagement_events(n: int = 30000, seed: int = 45) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    suspicious = rng.random(n) < 0.155  # feature-mixture component, NOT the label

    age = np.where(
        suspicious,
        np.clip(rng.gamma(2.0, 14.0, n), 0, 600),
        np.clip(rng.gamma(4.0, 90.0, n) + 5, 1, 4000),
    ).round(0)
    events = np.where(
        suspicious, 3 + rng.poisson(9, n), rng.poisson(1.0, n)
    ).astype(float)
    devices = np.where(
        suspicious, 1 + rng.poisson(1.8, n), 1 + rng.binomial(1, 0.12, n)
    ).astype(float)
    ip_accounts = np.where(
        suspicious, 2 + rng.poisson(5, n), 1 + rng.poisson(0.25, n)
    ).astype(float)
    click_rate = np.where(
        suspicious,
        np.clip(rng.lognormal(np.log(5.5), 0.55, n), 0.3, 28),
        np.clip(rng.lognormal(np.log(0.45), 0.55, n), 0.02, 6),
    )
    text_sim = np.where(
        suspicious, rng.beta(7.0, 2.0, n), rng.beta(2.4, 5.2, n)
    ).round(3)
    completeness = np.where(
        suspicious, rng.beta(2.2, 2.0, n), rng.beta(6.0, 2.0, n)
    ).round(3)
    has_avatar = (rng.random(n) < np.where(suspicious, 0.36, 0.86)).astype(int)
    followers = np.where(
        suspicious, rng.poisson(14, n), np.clip(rng.lognormal(np.log(150), 0.95, n), 0, 8000)
    ).astype(float)
    share_click = np.where(
        suspicious,
        np.clip(rng.lognormal(np.log(2.2), 0.8, n), 0, 600),
        np.clip(rng.lognormal(np.log(28.0), 1.1, n), 0.5, 20000),
    ).round(1)
    prior_flags = np.where(suspicious, rng.poisson(0.75, n), rng.poisson(0.04, n)).astype(float)
    hour = rng.integers(0, 24, n).astype(float)
    action_type = rng.choice(ACTION_TYPES, size=n, p=ACTION_PROBS)

    logit = (
        -6.55
        + 0.58 * np.log1p(events)
        + 0.16 * ip_accounts
        + 0.30 * click_rate
        + 1.55 * text_sim
        + 1.35 * (1 - completeness)
        - 0.0022 * age
        + 0.55 * (1 - has_avatar)
        - 0.0010 * followers
        + 0.28 * prior_flags
        + 0.15 * devices
        - 0.2 * (hour >= 1) * (hour <= 5)
        # Nonlinear abuse signatures: burst automation, coordinated spam rings,
        # fresh-account bursts and high-similarity click farms.
        + 1.55 * ((events >= 4) & (share_click < 4.0))
        + 1.45 * ((ip_accounts >= 4) & (text_sim > 0.65))
        + 1.25 * ((events >= 5) & (age < 45))
        + 0.85 * ((text_sim > 0.72) & (click_rate > 3))
        - 0.9 * ((age > 180) & (completeness > 0.75) & (prior_flags == 0))
        - 0.35 * ((events == 0) & (share_click > 20))
    )
    label = (rng.random(n) < sigmoid(logit + rng.normal(0, 0.35, n))).astype(int)

    return pd.DataFrame(
        {
            "event_id": [f"EV{i:06d}" for i in range(n)],
            "account_age_days": age,
            "events_last_hour": events,
            "unique_devices_24h": devices,
            "ip_accounts_24h": ip_accounts,
            "click_rate_per_min": click_rate.round(2),
            "text_similarity": text_sim,
            "profile_completeness": completeness,
            "has_avatar": has_avatar,
            "follower_count": followers,
            "share_to_click_sec": share_click,
            "prior_flags": prior_flags,
            "hour_of_day": hour,
            "action_type": action_type,
            "is_bot": label,
        }
    )


def build_training_tables(
    seed: int = 42, n_donors: int = 8000, n_campaigns: int = 2500, n_events: int = 30000
) -> dict[str, pd.DataFrame]:
    donors = generate_donors(n_donors, seed=seed)
    campaigns = generate_campaigns(n_campaigns, seed=seed + 1)
    interactions = generate_donor_interactions(donors, campaigns, seed=seed + 2)
    events = generate_engagement_events(n_events, seed=seed + 3)
    return {
        "donors": donors,
        "campaigns": campaigns,
        "interactions": interactions,
        "events": events,
    }


if __name__ == "__main__":
    tables = build_training_tables()
    for name, df in tables.items():
        print(f"{name:14s} shape={df.shape}")
    inter = tables["interactions"]
    print("donation response rate:", round(float(inter["responded"].mean()), 4))
    print("mean gift (responders):", round(float(inter.loc[inter.responded == 1, "gift_amount"].mean()), 2))
    print("campaign funded rate:", round(float(tables["campaigns"]["funded_14d"].mean()), 4))
    print("bot rate:", round(float(tables["events"]["is_bot"].mean()), 4))
