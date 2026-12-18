# PawPulse AI — every paw has a pulse. Every gift has a purpose.

**PetFinder.my · AI Fur Good hackathon entry.** A working, low-cost digital fundraising system for PetFinder.my, shelters and individual rescuers: three small machine-learning models turn everyday pet-lover moments into steady funding for food, rescue and vet care.

- **Live app:** https://pawpulse-ai-production.up.railway.app
- **Kaggle Notebook:** https://www.kaggle.com/code/cuppercat/pawpulse-ai-ai-fur-good · local copy: [`notebooks/pawpulse_kaggle.ipynb`](notebooks/pawpulse_kaggle.ipynb)
- **Writeup (≤ 1,500 words):** [`writeup/WRITEUP.md`](writeup/WRITEUP.md)
- **Demo video (≤ 3 min):** https://youtu.be/heycQaXLGkE · script: [`writeup/VIDEO_SCRIPT.md`](writeup/VIDEO_SCRIPT.md)

| | |
|---|---|
| Models | 3 scikit-learn pipelines, **1.1 MB total**, **< 25 ms** per call, **0** LLM/API calls |
| Retrain | `python -m ml.simulate && python -m ml.train_models` — **≈ 33 s on a CPU** |
| Running cost | **RM 22.01 / month** at 1,000 active users vs **RM 6,768.20** expected funds (**0.33 %**) |
| Tests | **36** API tests (`pytest -q`), plus an end-to-end browser check of every screen |
| Stack | FastAPI · SQLite (WAL) · vanilla ES-module JS (no build step) · scikit-learn · Pillow |

---

## What it does

PawPulse AI is one single-page app with three audiences in mind:

| Audience | Screen | What they get |
|---|---|---|
| Supporters | **Discover** (`#/discover`) | Personalised order and "AI pick" ask per donor, filter/search, match badges, impact previews |
| Supporters | **Pet page** (`#/pet/:id`) | Story, cost breakdown, 1:1 match banner, checkout with the optimiser's default ask, optional tip, simulated FPX / TnG / GrabPay / card, instant impact receipt and public ledger |
| Supporters | **PawSquad** (`#/squad`) | Two-minute missions (share / vote / invite) that unlock sponsor micro-gifts; every action scored by the Trust Shield; live "bot raid" simulation |
| Rescuers | **Rescue Studio** (`#/studio`) | Priority triage queue with fundability, coach message and advice chips; next-best-ask list per supporter; live activity feed; shield snapshot |
| Rescuers | **Campaign Autopilot** (`#/autopilot`) | Photo + goal → template copy (160–480 chars), heuristic Photo Check, live fundability score, one-change advice with *Apply*, milestone-goal coach, publish in one click |
| Everyone | **AI Lab & Costs** (`#/lab`) | Interactive Ask Optimizer, Trust Shield playground, and the unit economics at 1,000 active users |
| Everyone | **Models** (`#/models`) | Every metric, baseline, calibration/PR/ROC/importance chart, subgroup errors, limitations, reproduction commands |

Screenshots live in [`writeup/screenshots/`](writeup/screenshots) — a few highlights:

| Home hero | 1:1 match receipt | Trust Shield bot raid |
|---|---|---|
| ![Home](writeup/screenshots/01-home-hero.png) | ![Receipt](writeup/screenshots/05-receipt-match.png) | ![Swarm](writeup/screenshots/07-pawsquad-swarm.png) |

| Campaign Autopilot | Unit economics |
|---|---|
| ![Autopilot](writeup/screenshots/09-autopilot.png) | ![Economics](writeup/screenshots/11-lab-economics.png) |

---

## The three models (all doing real work)

| Model | Task | Headline result (held-out data) | Where the product uses it |
|---|---|---|---|
| **Donor Response & Ask Optimizer** | P(donate) and E[gift] for each RM 10/25/35/50/100 ask, plus channel | AUC 0.791; **+25.8 % expected revenue** per 1,000 asks vs flat RM 35 (RM 5,186 vs RM 4,123), +21.3 % vs best fixed ask, 99.5 % of oracle revenue; IPS/SNIPS RM 5,305 [4,601–6,167]; ECE 0.0077 | Discover order & "AI pick" ask, checkout default, Studio next-best ask |
| **Campaign Fundability Predictor** | P(goal reached within 14 days) + counterfactual advice + milestone coach | AUC **0.705** vs 0.680 HGB baseline; ECE 0.041; 7-subgroup error table (unverified rescues n = 80 over-predicted +8.2 pp, disclosed) | Autopilot live score, advice chips, milestone goal; Studio triage priority |
| **Engagement Trust Shield** | P(event is automated/abusive), cost-optimal threshold | AUC 0.990, PR-AUC 0.976, ECE 0.0025, threshold **0.10** (FP RM 1.25 / FN RM 3.00 sweep): **97.58 %** of bots blocked, **0.88 %** of genuine supporters blocked, **95.5 %** expected loss saved | PawSquad action verification, swarm demo, Studio shield snapshot |

Full numbers, calibration tables, permutation importance and charts are in the **Models** screen and in [`ml/artifacts/metrics.json`](ml/artifacts/metrics.json); they are reproduced from scratch in [`notebooks/pawpulse_kaggle.ipynb`](notebooks/pawpulse_kaggle.ipynb).

**Not models, and labelled as such in the UI:** the campaign copywriter (deterministic templates that quote the rescuer's notes) and Photo Check (a Pillow sharpness / exposure / contrast / colour heuristic). Both are deliberate choices that keep paid API cost at RM 0.

---

## Architecture

```
Browser  ·  vanilla ES modules, hash router, SVG icon sprite, no bundler
   │  fetch(JSON)                         frontend/index.html · app.js · styles.css
   │                                       frontend/assets/js/{api,main,views-*}.js
   ▼
FastAPI app  ·  backend/main.py
   ├── backend/schemas.py       Pydantic request models + strict validation
   ├── backend/db.py            SQLite (WAL, busy_timeout, keeper connection, BEGIN IMMEDIATE)
   │                            tables: campaigns · donors · donations · engagements · ledger · meta
   ├── backend/ml_service.py    ModelRegistry: loads ml/artifacts/*.joblib once at boot
   │       ├── donor_model.joblib         429.1 KB   two-part propensity + gift multiplier
   │       ├── fundability_model.joblib   126.1 KB   L2 logistic + counterfactual coach
   │       └── bot_model.joblib           557.7 KB   isotonic-calibrated HistGradientBoosting
   ├── backend/copywriter.py    template copywriter, impact formatting, Photo Check heuristic
   └── backend/seed_data.py     8 demo rescues, 10 supporter profiles, ledger seed, sponsor constants

Offline pipeline   ml/simulate.py  →  ml/train_models.py  →  ml/artifacts/*  +  frontend/assets/charts/*.png
```

Design choices worth knowing:

- **One short-lived SQLite connection per request** plus one idle *keeper* connection for the process lifetime (prevents the WAL-delete race on Windows), `BEGIN IMMEDIATE` for every write, and a small retry for transient `locked / busy / readonly` errors on write endpoints.
- **Idempotent donations:** `idempotency_key` is unique; a replay returns the original receipt with `duplicate: true`. Verified with four *concurrent* identical requests.
- **In-process sliding-window rate limits** per IP and scope, returning `429` with `Retry-After`.
- **Zero external services:** no Redis, no paid API, no third-party AI processor, no build step.

---

## Run it locally

Requires **Python 3.10+** (developed on 3.13). Commands are shown for bash; on Windows use `start.bat` or the same `python -m uvicorn …` line in PowerShell/cmd.

```bash
pip install -r requirements.txt

# start the app (creates data/pawpulse.db and seeds demo data on first boot)
./run.sh                      # or: PORT=8000 python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
# open http://127.0.0.1:8000   ·  interactive API docs at /docs
```

Environment variables (all optional):

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | Port used by `run.sh` / `Procfile` |
| `PAWPULSE_DB` | `data/pawpulse.db` | SQLite file path |
| `PAWPULSE_DATA_DIR` | `data` | Parent folder for the DB and uploads |
| `PAWPULSE_UPLOADS_DIR` | `data/uploads` | Where resized campaign photos are stored |
| `PAWPULSE_FRONTEND_DIR` | `frontend` | Static front-end root |

### Retrain the models and refresh every number

```bash
python -m ml.simulate          # writes the documented synthetic tables (not persisted; train re-simulates)
python -m ml.train_models      # ≈ 33 s on a CPU: fits 3 models, writes ml/artifacts/* and 8 charts
```

`GET /api/models`, the **Models** page and the **AI Lab & Costs** panel read `ml/artifacts/metrics.json` at boot, so retraining updates the whole product.

### Tests

```bash
pytest -q                      # 36 API tests against a throw-away SQLite DB + temp uploads dir
```

Coverage includes: health/donors, discover sorting/filtering/search, campaign detail (including the `rescue_verified → shelter_verified` regression guard), campaign creation + duplicate block + 422 validation matrix, ask-policy, bot-check, campaign-plan, donations (match, tip, gap truncation, pool exhaustion, guest, RM 1 / RM 5,000 bounds, idempotent replay, concurrent idempotency, 429 rate limit), engagement (verified, daily 409, 404s), simulate-swarm maths, PawSquad overview `done_today`, Studio triage/insights/shield, `/api/models` + charts, photo upload success + 400/413/415/422 rejections, SPA fallback, path-traversal guard and gzip.

### Notebook

[`notebooks/pawpulse_kaggle.ipynb`](notebooks/pawpulse_kaggle.ipynb) is self-contained and executes end to end (already executed with outputs saved):

- On Kaggle: enable internet (cell 1 clones the public repo if `REPO_URL` is set) or attach this repo as a dataset at `/kaggle/input/pawpulse-ai`.
- Locally: open from the repo root and *Run all*, or `jupyter nbconvert --to notebook --execute notebooks/pawpulse_kaggle.ipynb`.
- Optional: start the app first and set `PAWPULSE_URL` (default `http://127.0.0.1:8000`) for the live API sanity-check cell; it skips cleanly when nothing is listening.

---

## Who pays, and how money reaches rescues

1. **Supporters** give at checkout (four simulated rails) at the optimiser's ask, with an optional 0 / 5 / 10 % platform tip.
2. **Sponsors** fund a 1:1 match pool (RM 5,000 demo pool, RM 2,200 seeded remaining) and micro-gifts for verified PawSquad actions (RM 0.20 vote, RM 0.50 share, RM 1.00 invite, RM 2.50 fundraiser).
3. **Rescues receive 100 %** of each gift plus its match; the gift, the match and the micro-gift each write a ledger row. The platform keeps only optional tips.
4. **Simulated in this demo and labelled in the UI:** the payment gateway, the sponsor pool and tips. No real money moves.

See [`writeup/COST_MODEL.md`](writeup/COST_MODEL.md) for the full cost model, scaling table and sensitivity analysis.

| At 1,000 active users / month | RM |
|---|---:|
| Hosting (small VPS, $5 × 4.4) | 22.00 |
| Inference (0.049 CPU-hours × $0.04; 87.6 ms per session) | 0.01 |
| Paid LLM / API calls | 0.00 |
| **Total running cost** | **22.01** |
| Expected funds raised (14 % × RM 42 gifts + tips + RM 0.80 sponsor/user) | 6,768.20 |
| **Cost as share of funds raised** | **0.33 %** |

Payment-gateway fees (~1.5–2.8 %) are a pass-through cost in production and are excluded; checkout is simulated here.

---

## Compliance, privacy and abuse controls

- **No scraping or querying of PetFinder.my.** No page, app, listing or production endpoint of PetFinder.my is fetched, scraped or queried by this repository, the notebook or the deployed demo. Training data comes from the documented behavioural simulator in `ml/simulate.py` (seed 42). The production path swaps the data source for anonymised interaction logs and re-runs the same pipeline.
- **No personal data in models.** Features are aggregates and pseudonymous ids; message text is never a feature (only a numeric similarity score on engagement events). Photo uploads are validated, re-encoded to JPEG at 1200 × 900 and metadata is stripped.
- **No third-party AI processor.** Zero LLM/API calls; nothing leaves the container.
- **Abuse controls:** per-IP rate limits, strict Pydantic schemas, idempotency keys, daily per-mission caps, donation bounds RM 1–RM 5,000, 5 MB / 160 × 120 px minimum upload checks, explainable shield decisions that gate optional micro-gifts only — never a donation.

---

## API reference (see `/docs` for the live schema)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Service + model status |
| GET | `/api/donors` | Demo supporter profiles |
| GET | `/api/campaigns?donor_id=&species=&sort=&q=` | Campaigns with per-donor recommendations (`sort=recommended|urgent|progress|newest`) |
| GET | `/api/campaigns/{id}?donor_id=` | Detail, recommendation, fundability, ledger preview, pool remaining |
| POST | `/api/campaigns` | Publish a campaign from Autopilot (409 on exact duplicate, 422 validation) |
| POST | `/api/campaigns/{id}/donate` | Simulated donation with match + tip, idempotent via `idempotency_key` |
| POST | `/api/ai/campaign-plan` | Autopilot plan: draft, copy, impact, fundability assessment |
| POST | `/api/ai/fundability` | Assessment only |
| POST | `/api/ai/ask-policy` | Ask ladder, best ask, EV, channel, reason |
| POST | `/api/ai/bot-check` | Trust Shield risk score + signals |
| POST | `/api/engagement` | Verify and record a PawSquad action (409 if already counted today) |
| POST | `/api/engagement/simulate-swarm` | Mixed burst of 6 bot patterns + 4 genuine supporters |
| GET | `/api/pawsquad/overview?donor_id=` | Missions, action metadata, stats |
| GET | `/api/studio/overview` | KPIs, triage queue, donor insights, activity, shield snapshot |
| GET | `/api/models` | Metrics, calibration, subgroups, charts index, unit economics |
| POST | `/api/uploads/photo` | Validated, resized photo upload → `/uploads/<id>.jpg` |
| GET | `/`, `/{spa-path}` | Single-page app + static files |

---

## Repository layout

```
backend/               FastAPI app, schemas, SQLite helpers, model registry, copywriter, seed data
ml/                    simulate.py (documented simulator) · features.py · train_models.py
ml/artifacts/          donor / fundability / bot .joblib, metrics.json, importance CSVs
frontend/              index.html, app.js, styles.css, assets/js/* (views), assets/pets/*, assets/charts/*
notebooks/             pawpulse_kaggle.ipynb (executed, self-contained)
tests/                 test_api.py (36 tests)
writeup/               WRITEUP.md (≤ 1,500 words) · COST_MODEL.md · VIDEO_SCRIPT.md · SUBMISSION_CHECKLIST.md · cover.png · screenshots/
data/                  runtime only: pawpulse.db + uploads/ (created at boot, git-ignored)
raw_images/            original stock photos before resizing (see ASSETS_CREDITS.md)
run.sh · start.bat · Procfile · requirements.txt
```

---

## Honest limitations

- The training data is a **documented simulator, not PetFinder.my's history**; lift figures are only as realistic as its assumptions.
- Fundability is **moderately predictive (AUC 0.70)** and is used to rank and coach, never to reject a campaign; the HGB baseline is better calibrated, and the unverified-rescue subgroup (n = 80) is over-predicted by about +8 pp.
- Donor propensity ties the boosted baseline on AUC — the value is in **ask selection** and channel choice. The shield has only met **synthetic bots**; the linear baseline ties on AUC and the calibrated HGB wins on PR-AUC/Brier/log-loss.
- Photo Check and the copywriter are heuristics, not trained models. Unit economics rest on stated, editable assumptions. Demo payments, sponsor pool and tips are simulated.

## Credits and license

Code: MIT. Pet photos: royalty-free stock images — see [`ASSETS_CREDITS.md`](ASSETS_CREDITS.md). All copy, demo rescues and supporter personas are fictional; amounts are in Malaysian ringgit (RM).
