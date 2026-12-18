"""Pydantic request schemas: strict inputs are the first line of abuse defence."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ml.features import ACTION_TYPES, CHANNELS, CITIES, CONDITIONS, THEMES

Species = Literal["cat", "dog"]
Condition = Literal["healthy", "injured", "critically_ill", "special_needs", "senior"]
Theme = Literal["medical", "food", "rescue", "shelter"]
Channel = Literal["whatsapp", "email", "in_app"]
ActionType = Literal["share", "vote", "invite", "fundraiser"]
PaymentMethod = Literal["fpx", "tng", "grabpay", "card"]


class CostItem(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    amount: float = Field(gt=0, le=20000)


class CampaignPlanRequest(BaseModel):
    pet_name: str = Field(min_length=1, max_length=40)
    species: Species = "cat"
    breed: str = Field(default="Mixed Breed", max_length=50)
    age_months: int = Field(default=12, ge=1, le=360)
    gender: Literal["Male", "Female", "Unknown"] = "Unknown"
    city: str = "Kuala Lumpur"
    condition: Condition = "special_needs"
    urgency: int | None = Field(default=None, ge=1, le=5)
    theme: Theme | None = None
    goal_amount: float = Field(ge=50, le=10000)
    story_notes: str = Field(default="", max_length=1200)
    photo_url: str | None = Field(default=None, max_length=300)
    photo_quality: float | None = Field(default=None, ge=35, le=98)
    has_video: bool = False
    rescue_name: str = Field(default="Paws & Hearts Rescue", min_length=2, max_length=60)
    shelter_verified: bool = True
    shelter_followers: int = Field(default=2400, ge=0, le=500000)
    match_present: bool = False
    days_left: int = Field(default=10, ge=3, le=30)
    cost_items: list[CostItem] | None = Field(default=None, max_length=8)

    @field_validator("city")
    @classmethod
    def city_supported(cls, v: str) -> str:
        if v not in CITIES:
            raise ValueError(f"city must be one of: {', '.join(CITIES)}")
        return v

    @field_validator("pet_name", "rescue_name")
    @classmethod
    def strip_text(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("must not be blank")
        return v

    @field_validator("photo_url")
    @classmethod
    def safe_photo_url(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if v.startswith("/assets/") or v.startswith("/uploads/"):
            return v
        raise ValueError("photo_url must be an uploaded image or bundled asset path")


class CampaignCreateRequest(CampaignPlanRequest):
    headline: str | None = Field(default=None, max_length=140)
    story: str | None = Field(default=None, max_length=2400)
    caption: str | None = Field(default=None, max_length=600)


class DonationRequest(BaseModel):
    donor_id: str = Field(default="aisyah", min_length=1, max_length=40)
    amount: float = Field(ge=1, le=5000)
    tip_pct: float = Field(default=0, ge=0, le=15)
    payment_method: PaymentMethod = "fpx"
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=80)
    message: str = Field(default="", max_length=140)

    @field_validator("tip_pct")
    @classmethod
    def tip_supported(cls, v: float) -> float:
        if round(v) not in (0, 5, 10):
            raise ValueError("tip_pct must be 0, 5 or 10")
        return float(round(v))

    @field_validator("message")
    @classmethod
    def clean_message(cls, v: str) -> str:
        return " ".join(v.split())[:140]


class EngagementRequest(BaseModel):
    donor_id: str = Field(min_length=1, max_length=40)
    campaign_id: str = Field(min_length=1, max_length=80)
    action_type: ActionType = "share"
    text: str = Field(default="", max_length=300)


class SwarmRequest(BaseModel):
    campaign_id: str = Field(min_length=1, max_length=80)


class AskPolicyRequest(BaseModel):
    donor_id: str = Field(min_length=1, max_length=40)
    campaign_id: str = Field(min_length=1, max_length=80)
    channel: Channel | None = None
    progress_pct: float | None = Field(default=None, ge=0, le=1.5)


class BotCheckRequest(BaseModel):
    account_age_days: float = Field(default=120, ge=0, le=10000)
    events_last_hour: float = Field(default=1, ge=0, le=500)
    unique_devices_24h: float = Field(default=1, ge=1, le=50)
    ip_accounts_24h: float = Field(default=1, ge=1, le=500)
    click_rate_per_min: float = Field(default=0.5, ge=0, le=500)
    text_similarity: float = Field(default=0.25, ge=0, le=1)
    profile_completeness: float = Field(default=0.8, ge=0, le=1)
    has_avatar: bool = True
    follower_count: float = Field(default=180, ge=0, le=1_000_000)
    share_to_click_sec: float = Field(default=24, ge=0, le=1_000_000)
    prior_flags: float = Field(default=0, ge=0, le=100)
    hour_of_day: float = Field(default=20, ge=0, le=23)
    action_type: ActionType = "share"
