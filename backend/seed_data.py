"""Seed content for the PawPulse demo.

All pets, rescues, donors and transactions in this file are fictional and
created for the hackathon demo. Photos are stock images credited in
ASSETS_CREDITS.md. No live PetFinder.my listing data is used.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

CAMPAIGNS: list[dict[str, Any]] = [
    {
        "id": "nala",
        "pet_name": "Nala",
        "species": "cat",
        "breed": "Domestic Shorthair",
        "age_months": 16,
        "gender": "Female",
        "city": "Kuala Lumpur",
        "condition": "injured",
        "urgency": 5,
        "theme": "medical",
        "headline": "Nala was hit by a car. One surgery can make her walk again.",
        "story": (
            "Nala was found curled behind a mamak stall in Cheras, dragging her back legs and too frightened to eat. "
            "A kind feeder called our hotline at 11pm. X-rays showed a fractured pelvis — painful, but fixable.\n\n"
            "She is only about a year old. Despite everything, she purrs the moment you say her name and headbutts "
            "the vet's hand during checks. Surgery is booked for Friday. After that she needs four weeks of pain "
            "relief, gentle rehab and good food while her bones knit back together.\n\n"
            "Your gift covers a specific part of her care — the surgery, the X-rays, the medicine — so nothing is "
            "left vague. Every ringgit is paid directly to Paws & Hearts Rescue KL and matched 1:1 while the "
            "Kopi Cendol match pool lasts."
        ),
        "photo_url": "/assets/pets/nala.jpg",
        "rescue_name": "Paws & Hearts Rescue KL",
        "rescue_verified": 1,
        "shelter_followers": 4200,
        "goal_amount": 1850.0,
        "raised_amount": 1342.0,
        "days_left": 5,
        "match_active": 1,
        "photo_quality": 88.0,
        "has_video": 0,
        "unit_singular": "day of pain-free recovery",
        "unit_plural": "days of pain-free recovery",
        "unit_price": 15.0,
        "cost_items": [
            {"label": "Pelvic surgery", "amount": 950.0},
            {"label": "X-ray & bloodwork", "amount": 180.0},
            {"label": "Pain relief & antibiotics", "amount": 240.0},
            {"label": "Recovery food", "amount": 160.0},
            {"label": "3 rehab follow-ups", "amount": 210.0},
            {"label": "Comfy bedding & litter", "amount": 110.0},
        ],
        "updates": [
            {"date": "2 days ago", "title": "Surgery slot confirmed for Friday", "text": "Dr. Farah reviewed Nala's X-rays today. Her pelvis can be pinned, and she has no internal bleeding. She is eating well and stealing chin rubs."},
            {"date": "5 days ago", "title": "Safe and warm at the clinic", "text": "Nala was rescued from Cheras and is now on pain relief. Thank you to the feeder who waited with her until our team arrived."},
        ],
    },
    {
        "id": "mochi",
        "pet_name": "Mochi",
        "species": "dog",
        "breed": "French Bulldog",
        "age_months": 5,
        "gender": "Male",
        "city": "Selangor",
        "condition": "special_needs",
        "urgency": 4,
        "theme": "medical",
        "headline": "Mochi is five months old and already needs a second chance.",
        "story": (
            "Mochi was surrendered by a backyard breeder who could no longer sell him. He arrived itchy, underweight "
            "and terrified of hands — but within a day he was following his foster mum everywhere, one sock at a time.\n\n"
            "He has mange and a mild skin infection. The good news: with eight weeks of medicated food, treatment and "
            "two vaccination rounds, Mochi will be a healthy, adoptable puppy. He already sits for chicken.\n\n"
            "His care plan is small enough that a few hundred kind people can finish it this week. Your RM 25 is "
            "matched and turns into three days of medicated meals and care."
        ),
        "photo_url": "/assets/pets/mochi.jpg",
        "rescue_name": "Second Chance Shelter Shah Alam",
        "rescue_verified": 1,
        "shelter_followers": 1850,
        "goal_amount": 680.0,
        "raised_amount": 503.0,
        "days_left": 8,
        "match_active": 1,
        "photo_quality": 92.0,
        "has_video": 0,
        "unit_singular": "day of medicated meals & care",
        "unit_plural": "days of medicated meals & care",
        "unit_price": 8.0,
        "cost_items": [
            {"label": "8 weeks of puppy food", "amount": 224.0},
            {"label": "Mange treatment & meds", "amount": 186.0},
            {"label": "2 vaccination rounds", "amount": 150.0},
            {"label": "Deworming", "amount": 40.0},
            {"label": "Warm bedding", "amount": 80.0},
        ],
        "updates": [
            {"date": "Yesterday", "title": "First zoomies!", "text": "Mochi discovered the garden today. His skin is already less inflamed after five days of treatment."},
        ],
    },
    {
        "id": "luna",
        "pet_name": "Luna & her kittens",
        "species": "cat",
        "breed": "Domestic Shorthair",
        "age_months": 24,
        "gender": "Female",
        "city": "Penang",
        "condition": "healthy",
        "urgency": 4,
        "theme": "shelter",
        "headline": "Luna raised four kittens under a wet market stall. Help them start over.",
        "story": (
            "Luna kept her four kittens safe in a drain beside a busy wet market in Bayan Lepas. Every night she "
            "moved them to higher ground when the tide came in. A stallholder finally called Island Paws Rescue.\n\n"
            "All five are now healthy and eating well. Before they can be adopted, Luna and her kittens need spay/neuter "
            "surgeries, vaccinations, deworming, and a few weeks of good food while they wait for families.\n\n"
            "This is an unglamorous, high-impact gift: sterilisation prevents another litter of street kittens, and "
            "your donation helps five lives leave the street behind for good."
        ),
        "photo_url": "/assets/pets/luna.jpg",
        "rescue_name": "Island Paws Rescue Penang",
        "rescue_verified": 1,
        "shelter_followers": 2620,
        "goal_amount": 1200.0,
        "raised_amount": 870.0,
        "days_left": 12,
        "match_active": 0,
        "photo_quality": 86.0,
        "has_video": 0,
        "unit_singular": "vaccine or meal for the little family",
        "unit_plural": "vaccines or meals for the little family",
        "unit_price": 40.0,
        "cost_items": [
            {"label": "Spay for Luna", "amount": 180.0},
            {"label": "Neuter 4 kittens", "amount": 320.0},
            {"label": "Food for 5 cats", "amount": 300.0},
            {"label": "Litter & bedding", "amount": 120.0},
            {"label": "Deworming & vaccines", "amount": 280.0},
        ],
        "updates": [
            {"date": "3 days ago", "title": "Kittens are weaning", "text": "The four kittens are eating soft food and have started climbing the pen. Luna is enjoying a well-earned nap."},
        ],
    },
    {
        "id": "biscuit",
        "pet_name": "Biscuit",
        "species": "dog",
        "breed": "Golden Retriever",
        "age_months": 108,
        "gender": "Male",
        "city": "Johor",
        "condition": "senior",
        "urgency": 5,
        "theme": "medical",
        "headline": "Biscuit is nine. His eyes hurt, but his tail still wags.",
        "story": (
            "Biscuit's family moved overseas and could not take him. He came to JB Strays United with sore, infected "
            "eyes from entropion — his eyelids curl inward and rub against his corneas — and badly infected teeth.\n\n"
            "He is a gentle, 28kg lap dog who leans his whole body into every hug. Surgery will fix his eyelids, and a "
            "dental clean-up will clear the infection that makes eating painful. A senior blood panel makes sure his "
            "kidneys and heart are strong enough for anaesthesia.\n\n"
            "Biscuit has already given nine years of loyalty. Your gift gives him comfortable, pain-free senior years."
        ),
        "photo_url": "/assets/pets/biscuit.jpg",
        "rescue_name": "JB Strays United",
        "rescue_verified": 1,
        "shelter_followers": 5120,
        "goal_amount": 1500.0,
        "raised_amount": 520.0,
        "days_left": 9,
        "match_active": 0,
        "photo_quality": 84.0,
        "has_video": 0,
        "unit_singular": "day of senior comfort & care",
        "unit_plural": "days of senior comfort & care",
        "unit_price": 12.0,
        "cost_items": [
            {"label": "Entropion eye surgery", "amount": 780.0},
            {"label": "Dental scaling & extractions", "amount": 360.0},
            {"label": "Senior blood panel", "amount": 160.0},
            {"label": "Post-op medication", "amount": 120.0},
            {"label": "Soft food", "amount": 80.0},
        ],
        "updates": [
            {"date": "4 days ago", "title": "Blood panel booked", "text": "Biscuit charmed the vet team. His pre-anaesthetic blood panel is scheduled for Monday."},
        ],
    },
    {
        "id": "taro",
        "pet_name": "Taro",
        "species": "cat",
        "breed": "Domestic Longhair",
        "age_months": 36,
        "gender": "Male",
        "city": "Perak",
        "condition": "critically_ill",
        "urgency": 5,
        "theme": "medical",
        "headline": "Taro's bladder was blocked. He has hours, not days.",
        "story": (
            "Taro's owner noticed him crying in the litter box and rushed him to our partner clinic in Ipoh. His "
            "urethra was completely blocked — a life-threatening emergency that can take a male cat in under 48 hours.\n\n"
            "He is now catheterised and responding well, but needs three days of hospital care, an ultrasound, and a "
            "prescription urinary diet for life. His owner is a single mother who loves him deeply but could not "
            "cover the emergency bill.\n\n"
            "Taro is 95% of the way there. The last RM 130 gets him home."
        ),
        "photo_url": "/assets/pets/taro.jpg",
        "rescue_name": "Ipoh Cat Guardians",
        "rescue_verified": 1,
        "shelter_followers": 3240,
        "goal_amount": 1100.0,
        "raised_amount": 980.0,
        "days_left": 2,
        "match_active": 1,
        "photo_quality": 90.0,
        "has_video": 0,
        "unit_singular": "day of hospital care",
        "unit_plural": "days of hospital care",
        "unit_price": 35.0,
        "cost_items": [
            {"label": "Emergency catheter & 3-day stay", "amount": 520.0},
            {"label": "Urine tests & ultrasound", "amount": 230.0},
            {"label": "Prescription urinary diet", "amount": 220.0},
            {"label": "Medication", "amount": 130.0},
        ],
        "updates": [
            {"date": "Today", "title": "Taro is passing urine on his own", "text": "The catheter came out this morning and Taro is eating. The vet wants one more night of fluids before discharge."},
            {"date": "2 days ago", "title": "Emergency admission", "text": "Taro was admitted at 2am with a blocked bladder. His potassium levels are stabilising."},
        ],
    },
    {
        "id": "pumpkin",
        "pet_name": "Pumpkin",
        "species": "dog",
        "breed": "Mixed Breed",
        "age_months": 24,
        "gender": "Female",
        "city": "Sabah",
        "condition": "critically_ill",
        "urgency": 4,
        "theme": "medical",
        "headline": "Pumpkin was left at a construction site with tick fever.",
        "story": (
            "Pumpkin was found sleeping under a rusty excavator in Kota Kinabalu, too weak to stand. Blood tests "
            "confirmed tick fever — a parasite that destroys red blood cells and can be fatal without prompt treatment.\n\n"
            "She is now on doxycycline, IV fluids and good food at our partner vet. Her tail gave a tiny wag this "
            "morning, which the vet team took as a very good sign. After recovery, she will also be spayed before "
            "she looks for a family.\n\n"
            "Your donation funds her blood tests, medicines, hospital stay and meals — and turns a construction site "
            "into a distant memory."
        ),
        "photo_url": "/assets/pets/pumpkin.jpg",
        "rescue_name": "Rimba Paws Sanctuary",
        "rescue_verified": 1,
        "shelter_followers": 2080,
        "goal_amount": 890.0,
        "raised_amount": 245.0,
        "days_left": 15,
        "match_active": 0,
        "photo_quality": 79.0,
        "has_video": 0,
        "unit_singular": "day of recovery meals & care",
        "unit_plural": "days of recovery meals & care",
        "unit_price": 10.0,
        "cost_items": [
            {"label": "Blood tests", "amount": 180.0},
            {"label": "Doxycycline & medicines", "amount": 210.0},
            {"label": "IV fluids & vet stay", "amount": 260.0},
            {"label": "Recovery food", "amount": 150.0},
            {"label": "Spay", "amount": 90.0},
        ],
        "updates": [
            {"date": "Yesterday", "title": "First tail wag", "text": "Pumpkin stood up on her own for the first time today. Her appetite is back."},
        ],
    },
    {
        "id": "onyx",
        "pet_name": "Onyx",
        "species": "cat",
        "breed": "Domestic Shorthair",
        "age_months": 2,
        "gender": "Male",
        "city": "Sarawak",
        "condition": "special_needs",
        "urgency": 4,
        "theme": "rescue",
        "headline": "Someone heard a tiny cry from a drain. Meet Onyx.",
        "story": (
            "Onyx was found alone in a storm drain in Kuching during heavy rain, soaked and shivering. He was only "
            "about six weeks old — far too young to be away from his mother.\n\n"
            "He is now warm, drinking kitten formula every three hours, and learning that hands mean gentle scratches. "
            "He needs formula and soft food, a vet check, deworming, flea treatment and his first vaccination.\n\n"
            "This is a small goal with a big ending: a healthy kitten who will grow up safe indoors."
        ),
        "photo_url": "/assets/pets/onyx.jpg",
        "rescue_name": "Kuching Kitten Rescue",
        "rescue_verified": 1,
        "shelter_followers": 920,
        "goal_amount": 420.0,
        "raised_amount": 160.0,
        "days_left": 6,
        "match_active": 1,
        "photo_quality": 74.0,
        "has_video": 0,
        "unit_singular": "day of kitten formula & warmth",
        "unit_plural": "days of kitten formula & warmth",
        "unit_price": 6.0,
        "cost_items": [
            {"label": "Kitten milk replacer & food", "amount": 110.0},
            {"label": "Vet consult & fluids", "amount": 130.0},
            {"label": "Deworming & flea treatment", "amount": 60.0},
            {"label": "First vaccination", "amount": 80.0},
            {"label": "Warm bed & litter", "amount": 40.0},
        ],
        "updates": [
            {"date": "2 days ago", "title": "Onyx has opinions", "text": "He now yells whenever his bottle is late. Weight is up from 380g to 520g."},
        ],
    },
    {
        "id": "coco",
        "pet_name": "Coco",
        "species": "cat",
        "breed": "Domestic Shorthair",
        "age_months": 132,
        "gender": "Female",
        "city": "Melaka",
        "condition": "senior",
        "urgency": 2,
        "theme": "medical",
        "headline": "Coco's family moved abroad. At 11, she needs a soft landing.",
        "story": (
            "Coco arrived at our foster home with a small suitcase of her favourite blanket. Her family emigrated and "
            "could not take her. She is 11 years old, a little thin, and needs dental work plus daily thyroid medicine.\n\n"
            "She is the calmest cat in the house: she greets every visitor at the door and sleeps through vacuum "
            "cleaners. With her teeth treated and her thyroid managed, she has many quiet years of lap-warming left.\n\n"
            "Your gift covers her dental clean-up, medication, senior food and follow-up blood tests."
        ),
        "photo_url": "/assets/pets/coco.jpg",
        "rescue_name": "Melaka Cat Cottage",
        "rescue_verified": 1,
        "shelter_followers": 1540,
        "goal_amount": 760.0,
        "raised_amount": 410.0,
        "days_left": 18,
        "match_active": 0,
        "photo_quality": 83.0,
        "has_video": 0,
        "unit_singular": "day of thyroid medicine & senior food",
        "unit_plural": "days of thyroid medicine & senior food",
        "unit_price": 5.0,
        "cost_items": [
            {"label": "Dental cleaning & 2 extractions", "amount": 420.0},
            {"label": "Thyroid panel & medication", "amount": 180.0},
            {"label": "Senior canned food", "amount": 100.0},
            {"label": "Follow-up review", "amount": 60.0},
        ],
        "updates": [
            {"date": "6 days ago", "title": "Settling into foster care", "text": "Coco has claimed the sunny spot on the sofa and started eating all her breakfast."},
        ],
    },
]

DONORS: list[dict[str, Any]] = [
    {
        "id": "aisyah", "name": "Aisyah Rahman", "label": "Cat lover · Selangor",
        "city": "Selangor", "species_pref": "cat", "affinity_cat": 0.94, "affinity_dog": 0.16,
        "capacity_rm": 55.0, "avg_gift_rm": 25.0, "donations_12m": 6, "days_since_last_gift": 38.0,
        "email_engagement": 0.82, "whatsapp_opt_in": 1, "preferred_channel": "whatsapp", "is_recurring": 0,
        "theme_pref": "medical", "age_group": "25-34",
    },
    {
        "id": "daniel", "name": "Daniel Tan", "label": "Dog lover · Kuala Lumpur",
        "city": "Kuala Lumpur", "species_pref": "dog", "affinity_cat": 0.14, "affinity_dog": 0.95,
        "capacity_rm": 190.0, "avg_gift_rm": 60.0, "donations_12m": 9, "days_since_last_gift": 21.0,
        "email_engagement": 0.70, "whatsapp_opt_in": 1, "preferred_channel": "whatsapp", "is_recurring": 1,
        "theme_pref": "medical", "age_group": "35-44",
    },
    {
        "id": "priya", "name": "Priya Nair", "label": "Animal lover · Penang",
        "city": "Penang", "species_pref": "both", "affinity_cat": 0.72, "affinity_dog": 0.70,
        "capacity_rm": 140.0, "avg_gift_rm": 40.0, "donations_12m": 7, "days_since_last_gift": 54.0,
        "email_engagement": 0.75, "whatsapp_opt_in": 1, "preferred_channel": "email", "is_recurring": 0,
        "theme_pref": "rescue", "age_group": "25-34",
    },
    {
        "id": "unclelim", "name": "Uncle Lim", "label": "Major donor · Johor",
        "city": "Johor", "species_pref": "dog", "affinity_cat": 0.20, "affinity_dog": 0.90,
        "capacity_rm": 360.0, "avg_gift_rm": 120.0, "donations_12m": 12, "days_since_last_gift": 15.0,
        "email_engagement": 0.55, "whatsapp_opt_in": 0, "preferred_channel": "email", "is_recurring": 1,
        "theme_pref": "medical", "age_group": "55+",
    },
    {
        "id": "sofia", "name": "Sofia Imani", "label": "Student · Kuala Lumpur",
        "city": "Kuala Lumpur", "species_pref": "cat", "affinity_cat": 0.85, "affinity_dog": 0.35,
        "capacity_rm": 18.0, "avg_gift_rm": 10.0, "donations_12m": 3, "days_since_last_gift": 80.0,
        "email_engagement": 0.65, "whatsapp_opt_in": 1, "preferred_channel": "whatsapp", "is_recurring": 0,
        "theme_pref": "shelter", "age_group": "18-24",
    },
    {
        "id": "meiling", "name": "Mei Ling", "label": "Cat lover · Perak",
        "city": "Perak", "species_pref": "cat", "affinity_cat": 0.93, "affinity_dog": 0.12,
        "capacity_rm": 70.0, "avg_gift_rm": 28.0, "donations_12m": 5, "days_since_last_gift": 44.0,
        "email_engagement": 0.70, "whatsapp_opt_in": 1, "preferred_channel": "whatsapp", "is_recurring": 0,
        "theme_pref": "medical", "age_group": "35-44",
    },
    {
        "id": "arjun", "name": "Arjun Das", "label": "Dog lover · Sabah",
        "city": "Sabah", "species_pref": "dog", "affinity_cat": 0.18, "affinity_dog": 0.88,
        "capacity_rm": 95.0, "avg_gift_rm": 35.0, "donations_12m": 4, "days_since_last_gift": 63.0,
        "email_engagement": 0.60, "whatsapp_opt_in": 1, "preferred_channel": "in_app", "is_recurring": 0,
        "theme_pref": "rescue", "age_group": "25-34",
    },
    {
        "id": "hannah", "name": "Hannah Lee", "label": "Cat lover · Penang",
        "city": "Penang", "species_pref": "cat", "affinity_cat": 0.90, "affinity_dog": 0.20,
        "capacity_rm": 45.0, "avg_gift_rm": 20.0, "donations_12m": 5, "days_since_last_gift": 29.0,
        "email_engagement": 0.80, "whatsapp_opt_in": 1, "preferred_channel": "email", "is_recurring": 0,
        "theme_pref": "food", "age_group": "25-34",
    },
    {
        "id": "farid", "name": "Farid Osman", "label": "Dog lover · Selangor",
        "city": "Selangor", "species_pref": "dog", "affinity_cat": 0.25, "affinity_dog": 0.85,
        "capacity_rm": 110.0, "avg_gift_rm": 45.0, "donations_12m": 6, "days_since_last_gift": 36.0,
        "email_engagement": 0.62, "whatsapp_opt_in": 1, "preferred_channel": "whatsapp", "is_recurring": 0,
        "theme_pref": "medical", "age_group": "35-44",
    },
    {
        "id": "grace", "name": "Grace Wong", "label": "Major donor · Kuala Lumpur",
        "city": "Kuala Lumpur", "species_pref": "both", "affinity_cat": 0.78, "affinity_dog": 0.80,
        "capacity_rm": 280.0, "avg_gift_rm": 100.0, "donations_12m": 10, "days_since_last_gift": 26.0,
        "email_engagement": 0.78, "whatsapp_opt_in": 1, "preferred_channel": "email", "is_recurring": 1,
        "theme_pref": "shelter", "age_group": "45-54",
    },
]

SPONSOR_NAME = "Kopi Cendol Co."
SPONSORS_BY_ACTION = {
    "share": "Kopi Cendol Co.",
    "vote": "Kopi Cendol Co.",
    "invite": "Happy Paws Fund",
    "fundraiser": "Bookmark & Bone",
}
ACTION_REWARDS = {"share": 0.50, "vote": 0.20, "invite": 1.00, "fundraiser": 2.50}

SEED_DONATIONS = [
    {"campaign_id": "taro", "donor_id": "meiling", "donor_name": "Mei Ling", "amount": 35.0, "method": "tng", "hours_ago": 1.5, "message": "Get home soon, Taro!"},
    {"campaign_id": "nala", "donor_id": "aisyah", "donor_name": "Aisyah Rahman", "amount": 25.0, "method": "fpx", "hours_ago": 3.0, "message": "Sending love from Cheras."},
    {"campaign_id": "biscuit", "donor_id": "unclelim", "donor_name": "Uncle Lim", "amount": 100.0, "method": "fpx", "hours_ago": 5.0, "message": "Good boy, Biscuit."},
    {"campaign_id": "onyx", "donor_id": "sofia", "donor_name": "Sofia Imani", "amount": 10.0, "method": "grabpay", "hours_ago": 7.0, "message": "Tiny baby!"},
    {"campaign_id": "mochi", "donor_id": "farid", "donor_name": "Farid Osman", "amount": 50.0, "method": "fpx", "hours_ago": 9.0, "message": "Those ears!"},
    {"campaign_id": "pumpkin", "donor_id": "arjun", "donor_name": "Arjun Das", "amount": 35.0, "method": "tng", "hours_ago": 12.0, "message": "From one Sabahan to another."},
]

SEED_ENGAGEMENTS = [
    {"campaign_id": "nala", "donor_id": "priya", "donor_name": "Priya Nair", "action_type": "share", "sponsor_name": "Kopi Cendol Co.", "sponsor_amount": 0.50, "risk_score": 0.012, "verified": 1, "hours_ago": 2.2},
    {"campaign_id": "taro", "donor_id": "hannah", "donor_name": "Hannah Lee", "action_type": "share", "sponsor_name": "Kopi Cendol Co.", "sponsor_amount": 0.50, "risk_score": 0.021, "verified": 1, "hours_ago": 4.1},
    {"campaign_id": "luna", "donor_id": "grace", "donor_name": "Grace Wong", "action_type": "invite", "sponsor_name": "Happy Paws Fund", "sponsor_amount": 1.00, "risk_score": 0.008, "verified": 1, "hours_ago": 6.4},
]


def seed_database(conn) -> None:
    """Populate a fresh database with demo campaigns, donors and activity."""
    existing = conn.execute("SELECT COUNT(*) AS n FROM campaigns").fetchone()["n"]
    if existing:
        return
    now = datetime.now(timezone.utc)

    for c in CAMPAIGNS:
        conn.execute(
            """
            INSERT INTO campaigns (
                id, pet_name, species, breed, age_months, gender, city, condition, urgency, theme,
                headline, story, photo_url, rescue_name, rescue_verified, shelter_followers,
                goal_amount, raised_amount, base_raised, days_left, match_active, photo_quality,
                has_video, unit_singular, unit_plural, unit_price, cost_items, updates, is_seed, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                c["id"], c["pet_name"], c["species"], c["breed"], c["age_months"], c["gender"], c["city"],
                c["condition"], c["urgency"], c["theme"], c["headline"], c["story"], c["photo_url"],
                c["rescue_name"], c["rescue_verified"], c["shelter_followers"], c["goal_amount"],
                c["raised_amount"], c["raised_amount"], c["days_left"], c["match_active"],
                c["photo_quality"], c["has_video"], c["unit_singular"], c["unit_plural"], c["unit_price"],
                _json(c["cost_items"]), _json(c["updates"]), (now - timedelta(days=6)).isoformat(),
            ),
        )

    for idx, d in enumerate(DONORS):
        conn.execute(
            """
            INSERT INTO donors (
                id, name, label, city, species_pref, affinity_cat, affinity_dog, capacity_rm, avg_gift_rm,
                donations_12m, days_since_last_gift, email_engagement, whatsapp_opt_in, preferred_channel,
                is_recurring, theme_pref, age_group, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                d["id"], d["name"], d["label"], d["city"], d["species_pref"], d["affinity_cat"], d["affinity_dog"],
                d["capacity_rm"], d["avg_gift_rm"], d["donations_12m"], d["days_since_last_gift"],
                d["email_engagement"], d["whatsapp_opt_in"], d["preferred_channel"], d["is_recurring"],
                d["theme_pref"], d["age_group"], idx,
            ),
        )

    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('match_pool_total', '5000')")
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('match_pool_remaining', '2200')")
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', '3')")

    # Seed social proof (marked is_seed=1; already reflected in each campaign's opening raised amount).
    for i, item in enumerate(SEED_DONATIONS):
        ts = (now - timedelta(hours=item["hours_ago"])).isoformat()
        receipt = f"PP-SEED-{i + 1:03d}"
        conn.execute(
            """
            INSERT INTO donations (receipt_no, campaign_id, donor_id, donor_name, amount, tip_amount, total_charged,
                match_amount, method, source, status, idempotency_key, message, impact_json, is_seed, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?, 0, ?, 'donor', 'simulated_paid', ?, ?, '{}', 1, ?)
            """,
            (receipt, item["campaign_id"], item["donor_id"], item["donor_name"], item["amount"],
             item["amount"], item["method"], f"seed-{receipt}", item["message"], ts),
        )
        conn.execute(
            "INSERT INTO ledger (campaign_id, entry_type, amount, note, ref, is_seed, created_at) VALUES (?, 'donation', ?, ?, ?, 1, ?)",
            (item["campaign_id"], item["amount"], f"{item['donor_name']} · opening demo ledger", receipt, ts),
        )

    for i, item in enumerate(SEED_ENGAGEMENTS):
        ts = (now - timedelta(hours=item["hours_ago"])).isoformat()
        conn.execute(
            """
            INSERT INTO engagements (donor_id, donor_name, campaign_id, action_type, sponsor_name, sponsor_amount,
                risk_score, verified, signals, features, is_seed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, '[]', '{}', 1, ?)
            """,
            (item["donor_id"], item["donor_name"], item["campaign_id"], item["action_type"], item["sponsor_name"],
             item["sponsor_amount"], item["risk_score"], item["verified"], ts),
        )
        conn.execute(
            "INSERT INTO ledger (campaign_id, entry_type, amount, note, ref, is_seed, created_at) VALUES (?, 'sponsor_micro', ?, ?, ?, 1, ?)",
            (item["campaign_id"], item["sponsor_amount"], f"Verified {item['action_type']} · {item['sponsor_name']}",
             f"seed-eng-{i + 1}", ts),
        )


def _json(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False)
