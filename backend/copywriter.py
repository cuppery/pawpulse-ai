"""Zero-cost campaign copy composer, impact planner and photo-quality heuristic.

No paid LLM calls are used anywhere in the request path. Copy is assembled from
structured templates that reflect the pet's condition, costs and rescue, and
tailored with a short note from the rescuer when provided.
"""
from __future__ import annotations

import math
from io import BytesIO
from typing import Any, Mapping

from PIL import Image, ImageFilter, ImageOps, ImageStat

from backend.ml_service import get_registry

CONDITION_URGENCY = {
    "critically_ill": 5,
    "injured": 4,
    "special_needs": 4,
    "senior": 3,
    "healthy": 2,
}
CONDITION_THEME = {
    "critically_ill": "medical",
    "injured": "medical",
    "senior": "medical",
    "special_needs": "rescue",
    "healthy": "food",
}
CONDITION_LABEL = {
    "critically_ill": "Critical medical",
    "injured": "Injured",
    "special_needs": "Special needs",
    "senior": "Senior",
    "healthy": "Healthy / preventive",
}

COST_TEMPLATES: dict[str, list[tuple[str, float]]] = {
    "critically_ill": [("Emergency vet care", 0.55), ("Hospital stay & fluids", 0.20), ("Medicines", 0.15), ("Recovery food", 0.10)],
    "injured": [("Surgery or treatment", 0.55), ("X-rays & tests", 0.15), ("Medicines", 0.15), ("Recovery food & rehab", 0.15)],
    "special_needs": [("Vet care", 0.40), ("Special food", 0.25), ("Supplies & bedding", 0.20), ("Follow-up visits", 0.15)],
    "senior": [("Vet care & dental", 0.50), ("Medicines", 0.20), ("Senior food", 0.20), ("Comfort supplies", 0.10)],
    "healthy": [("Food", 0.45), ("Vaccination & deworming", 0.25), ("Spay or neuter", 0.20), ("Bedding & litter", 0.10)],
}

HEADLINES = {
    "injured": "{name}: one surgery away from running again.",
    "critically_ill": "{name}: this emergency won't wait for payday.",
    "special_needs": "{name}: a little extra care goes a long way.",
    "senior": "{name}: a soft landing for a loyal heart.",
    "healthy": "{name}: ready for a family, starting with a full bowl.",
}

CONTEXT = {
    "injured": "Right now {name} is in pain and needs treatment before the injury becomes a lifelong disability.",
    "critically_ill": "This is a time-sensitive medical emergency, and the next few days matter enormously for {name}.",
    "special_needs": "With the right care and a little patience, {name} can live a full and comfortable life.",
    "senior": "Older pets deserve comfort, dignity and pain-free days in their twilight years.",
    "healthy": "There is no emergency here — just a healthy animal who needs a fair start before adoption.",
}


def default_cost_items(condition: str, goal_amount: float) -> list[dict[str, Any]]:
    template = COST_TEMPLATES.get(condition, COST_TEMPLATES["special_needs"])
    goal = max(float(goal_amount), 10.0)
    items: list[dict[str, Any]] = []
    allocated = 0.0
    for label, pct in template[:-1]:
        amount = round(goal * pct / 5.0) * 5.0
        amount = max(5.0, amount)
        items.append({"label": label, "amount": float(amount)})
        allocated += amount
    last = round(goal - allocated, 2)
    if last < 1:
        # Tiny goal: split evenly.
        per = round(goal / len(template), 2)
        items = [{"label": label, "amount": per} for label, _ in template]
        items[-1]["amount"] = round(goal - per * (len(template) - 1), 2)
    else:
        items.append({"label": template[-1][0], "amount": float(last)})
    return items


def default_impact_unit(condition: str, goal_amount: float) -> tuple[str, str, float]:
    goal = float(goal_amount)
    if condition in ("critically_ill", "injured", "senior"):
        price = float(max(8, min(35, round(goal / 50.0))))
        return "day of treatment & care", "days of treatment & care", price
    price = float(max(5, min(20, round(goal / 70.0))))
    return "day of food & care", "days of food & care", price


def format_impact(amount: float, unit_price: float, singular: str, plural: str) -> str:
    units = float(amount) / max(float(unit_price), 1e-6)
    if abs(units - 1.0) < 0.06:
        label = singular
        unit_text = "1"
    elif units >= 10:
        label = plural
        unit_text = f"{units:,.0f}"
    else:
        label = plural
        unit_text = f"{units:.1f}".rstrip("0").rstrip(".")
    return f"{unit_text} {label}"


def _age_phrase(age_months: int) -> str:
    if age_months < 12:
        return f"{age_months}-month-old"
    years = age_months // 12
    rem = age_months % 12
    if rem == 0:
        return f"{years}-year-old"
    return f"{years}-year-old"


def _shorten(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if "." in cut[limit // 2 :]:
        cut = cut[: cut.rfind(".") + 1]
    else:
        cut = cut.rsplit(" ", 1)[0] + "…"
    return cut


def compose_copy(draft: Mapping[str, Any]) -> dict[str, Any]:
    name = str(draft.get("pet_name", "This pet")).strip() or "This pet"
    condition = str(draft.get("condition", "special_needs"))
    city = str(draft.get("city", "Kuala Lumpur"))
    rescue = str(draft.get("rescue_name", "the rescue team")).strip() or "the rescue team"
    goal = float(draft.get("goal_amount", 500.0))
    items = draft.get("cost_items") or default_cost_items(condition, goal)
    notes = _shorten(str(draft.get("story_notes", "") or "").strip(), 160).rstrip("…").strip()
    unit_sing = str(draft.get("unit_singular") or default_impact_unit(condition, goal)[0])
    unit_plur = str(draft.get("unit_plural") or default_impact_unit(condition, goal)[1])
    unit_price = float(draft.get("unit_price") or default_impact_unit(condition, goal)[2])

    headline = HEADLINES.get(condition, HEADLINES["special_needs"]).format(name=name)
    cost_phrase = ", ".join(item["label"].lower() for item in items[:3])
    context = CONTEXT.get(condition, CONTEXT["special_needs"]).format(name=name)
    impact_25 = format_impact(25.0, unit_price, unit_sing, unit_plur)
    p2_full = (
        f"Your gift goes directly to {rescue} for {cost_phrase} and the rest of the care plan. "
        f"RM 25 is about {impact_25}. Every ringgit is receipted and tracked in the campaign ledger."
    )
    p2_short = f"Your gift goes straight to {rescue} for {cost_phrase}. RM 25 is about {impact_25}. Every ringgit is receipted and tracked."
    if notes:
        story = f"{context} Rescuer's note: “{notes}”\n\n{p2_short}"
        if len(story) > 478:
            story = f"{context}\n\n{p2_full}"
    else:
        story = f"{context}\n\n{p2_full}"
    if len(story) > 480:
        story = _shorten(story, 478)

    example_ask = 25.0
    example_impact = format_impact(example_ask, unit_price, unit_sing, unit_plur)
    caption = (
        f"{headline}\n\n{name} is at {rescue} in {city}. RM {example_ask:.0f} = {example_impact}. "
        "100% goes to the rescue, with a receipt and updates you can follow. 🐾"
    )
    return {
        "headline": headline,
        "story": story,
        "story_length": len(story),
        "caption": caption,
        "rescue_name": rescue,
        "city": city,
        "example_impact": example_impact,
        "cost_items": items,
        "unit_singular": unit_sing,
        "unit_plural": unit_plur,
        "unit_price": unit_price,
    }


def normalize_draft(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Fill inferred fields on a draft before scoring / publishing."""
    d = dict(payload)
    condition = str(d.get("condition", "special_needs"))
    goal = float(d.get("goal_amount", 500.0))
    d["condition"] = condition
    d["urgency"] = int(d.get("urgency") or CONDITION_URGENCY.get(condition, 3))
    d["urgency"] = max(1, min(5, d["urgency"]))
    d["theme"] = str(d.get("theme") or CONDITION_THEME.get(condition, "rescue"))
    d["pet_name"] = str(d.get("pet_name", "This pet")).strip()[:40]
    d["city"] = str(d.get("city", "Kuala Lumpur"))
    d["species"] = str(d.get("species", "cat"))
    if d.get("cost_items"):
        items = []
        for item in d["cost_items"]:
            items.append({"label": str(item.get("label", "Care"))[:60], "amount": round(float(item.get("amount", 0)), 2)})
        d["cost_items"] = items
    else:
        d["cost_items"] = default_cost_items(condition, goal)
    unit = default_impact_unit(condition, goal)
    d.setdefault("unit_singular", unit[0])
    d.setdefault("unit_plural", unit[1])
    d.setdefault("unit_price", unit[2])
    d["photo_quality"] = float(d.get("photo_quality") if d.get("photo_quality") is not None else 66.0)
    d["has_video"] = 1 if d.get("has_video") else 0
    d["shelter_verified"] = 1 if d.get("shelter_verified", True) else 0
    d["match_present"] = 1 if d.get("match_present") else 0
    d["shelter_followers"] = int(d.get("shelter_followers") or 1500)
    d["age_months"] = int(d.get("age_months") or 12)
    d["gender"] = str(d.get("gender") or "Unknown")
    d["breed"] = str(d.get("breed") or "Mixed Breed")[:50]
    d["rescue_name"] = str(d.get("rescue_name") or "Paws & Hearts Rescue")[:60]
    d["days_left"] = max(3, min(30, int(d.get("days_left") or 10)))
    d["story_notes"] = str(d.get("story_notes") or "")[:1200]
    copied = compose_copy(d)
    d["headline"] = str(d.get("headline") or copied["headline"])[:140]
    d["story"] = str(d.get("story") or copied["story"])
    d["caption"] = copied["caption"]
    d["story_length"] = len(d["story"])
    return d


def build_plan(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Full Campaign Autopilot response: copy + fundability + advice."""
    d = normalize_draft(payload)
    reg = get_registry()
    assessment = reg.fundability_assessment(d)
    recommended_ask = 25.0
    impact_example = format_impact(
        recommended_ask, float(d["unit_price"]), d["unit_singular"], d["unit_plural"]
    )
    return {
        "draft": d,
        "copy": {
            "headline": d["headline"],
            "story": d["story"],
            "story_length": len(d["story"]),
            "caption": d["caption"],
        },
        "impact": {
            "unit_singular": d["unit_singular"],
            "unit_plural": d["unit_plural"],
            "unit_price": d["unit_price"],
            "example_ask": recommended_ask,
            "example_text": impact_example,
        },
        "assessment": assessment,
    }


def score_photo_bytes(data: bytes) -> float:
    """Lightweight Photo Check heuristic (sharpness, exposure, contrast, colour).

    This is a transparent image-quality heuristic, not a trained model; the UI
    labels it as such. It gives rescuers fast feedback without any API cost.
    """
    try:
        im = Image.open(BytesIO(data)).convert("RGB")
        im.thumbnail((512, 512))
        gray = ImageOps.grayscale(im)
        edges = gray.filter(ImageFilter.FIND_EDGES)
        sharpness = ImageStat.Stat(edges).stddev[0]
        brightness = ImageStat.Stat(gray).mean[0] / 255.0
        contrast = ImageStat.Stat(gray).stddev[0] / 128.0
        rgb_std = ImageStat.Stat(im).stddev
        colorfulness = sum(rgb_std) / 3.0 / 70.0
    except Exception:
        return 60.0
    sharp_score = min(1.0, math.log1p(sharpness) / math.log1p(70.0))
    bright_score = math.exp(-((brightness - 0.56) / 0.24) ** 2)
    contrast_score = min(1.0, contrast)
    color_score = min(1.0, colorfulness)
    score = 42 + 22 * sharp_score + 14 * bright_score + 10 * contrast_score + 8 * color_score
    return float(round(max(35.0, min(95.0, score)), 1))


def prepare_photo(data: bytes) -> Image.Image:
    im = Image.open(BytesIO(data)).convert("RGB")
    return ImageOps.fit(im, (1200, 900), method=Image.Resampling.LANCZOS, centering=(0.5, 0.42))
