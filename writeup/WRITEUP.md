# PawPulse AI — every paw has a pulse. Every gift has a purpose.

**PetFinder.my · AI Fur Good hackathon** · Team: PawPulse Team (team name to be confirmed)
Links: [Live app — URL] · [Kaggle Notebook — URL] · [GitHub — URL] · [Demo video ≤ 3 min — URL]

## The problem

PetFinder.my, shelters and individual rescuers spend their days caring for dogs and cats, not running supply drives. A lonely "Donate Now" button rarely sparks that impulse, and pricey AI tools cost more to run than they raise. PawPulse AI closes that gap: three small machine-learning models turn everyday pet-lover moments into steady funding for food, rescue and vet care, at a running cost a shelter can afford.

## What PawPulse AI is

A single-page web app (FastAPI + SQLite, vanilla JS, no build step) for three audiences:

- **Supporters:** a personalised Discover feed with an "AI pick" ask on every card, a checkout with a 1:1 sponsor match and instant impact receipt, and **PawSquad** — two-minute share / vote / invite missions that unlock sponsor micro-gifts.
- **Rescuers:** **Campaign Autopilot** turns a photo and a goal into a launch-ready appeal with a live fundability score, one-change advice with *Apply* buttons, a milestone-goal coach and a heuristic Photo Check. **Rescue Studio** is the Monday-morning triage queue and next-best-ask list per supporter.
- **Proof-seekers:** **AI Lab & Costs** lets anyone query all three models and see the unit economics; **Models** documents every metric, baseline, subgroup error and limitation.

Under the hood: three scikit-learn models, **1.1 MB total**, **under 25 ms per request**, **zero LLM or paid API calls**, retrained from scratch in about **33 seconds on a CPU**.

## Who pays, and how money reaches rescuers

1. **Supporters give** through checkout at the optimiser's best ask, with four simulated rails (FPX, Touch 'n Go, GrabPay, card) and an optional **0 / 5 / 10 % tip** that keeps PawPulse free for rescues.
2. **Sponsors amplify.** Local businesses fund a **1:1 match pool** (RM 5,000 in the demo) and **micro-gifts for verified community actions** (RM 0.20 vote, RM 0.50 share, RM 1.00 invite, RM 2.50 fundraiser), capped by the pool and the remaining gap so no campaign is over-funded.
3. **Money reaches the rescue.** Every gift writes a receipt and public ledger rows (`donation`, `sponsor_match`, `sponsor_micro`). **100 % of gift plus match is allocated to the rescue**; PawPulse keeps only optional tips. In production, gateway fees (about 1.5–2.8 % for FPX, e-wallets and cards) are deducted by the gateway as a pass-through, not by PawPulse.
4. **What is simulated (labelled everywhere):** the payment gateway ("Demo · simulated payments"), the sponsor pool and micro-gift budget, and tips. No real money moves here.

## Where the models do real work

| Model | Output | Decisions it drives |
|---|---|---|
| **Donor Response & Ask Optimizer** | P(donate) and expected value for each RM 10/25/35/50/100 ask, plus channel | Discover order and "AI pick" ask; checkout default; Rescue Studio next-best ask |
| **Campaign Fundability Predictor** | P(goal reached in 14 days), counterfactual advice, milestone goal | Autopilot live score and advice; Rescue Studio triage priority |
| **Engagement Trust Shield** | P(event is automated or abusive), calibrated | Blocks sponsor micro-gifts on risky actions; live bot-raid demo |

Each model drives a decision the product cannot make without it: no flat ask, no launch triage or coaching, no safe sponsor micro-gifts.

**Donor Response & Ask Optimizer.** A structured two-part model: an L2 logistic propensity model (40 features including ask relative to the donor's average gift, ask × capacity, ask × affinity) plus a Ridge gift-multiplier regressor, so every candidate ask gets an honest expected value. On 8,000 held-out asks from 1,600 unseen donors it earns **RM 5,186 per 1,000 asks versus RM 4,123 for the current flat RM 35 ask (+25.8 %)**, and RM 4,276 for the best fixed ask (+21.3 %), capturing **99.5 % of the oracle**. An IPS/SNIPS cross-check agrees (RM 5,305, 95 % CI RM 4,601–6,167). AUC 0.791 matches the gradient-boosting baseline (0.790) with better Brier and log loss.

**Campaign Fundability Predictor.** Strongly regularised logistic regression (16 features) scoring campaigns on the Autopilot page: holdout **AUC 0.705** versus 0.680 for a calibrated HistGradientBoosting baseline. Its job is coaching: each lever is flipped one at a time (1:1 match, photo, verification, story length, short video) and only gains above +0.8 pp are shown. Below 55 % it finds the largest smaller goal that clears 55 %.

**Engagement Trust Shield.** An isotonic-calibrated HistGradientBoosting classifier over 13 behavioural signals (burst cadence, shared networks, copy-paste text, account age, click timing, profile completeness, prior flags). The threshold comes from cost, not habit: a false positive costs RM 1.25, a false negative RM 3.00; swept on a validation fold it lands at **0.10**. There it blocks **97.58 % of bots** while blocking only **0.88 % of genuine supporters**, cutting expected loss from RM 4,540 to **RM 203.75 per 10,000 events (95.5 % saved)**. AUC 0.990, PR-AUC 0.976, ECE 0.0025. Every decision shows plain-English signals.

## How the Notebook validates the models

The public Kaggle Notebook is the audit trail. It regenerates the data, **re-runs the full simulation and training pipeline in about a minute**, then reads `ml/artifacts/metrics.json` — the file the app serves at `/api/models`, so nothing is hand-typed. It covers donor-grouped splits; every model against a stated baseline with calibration bins and permutation importance; policy lift from the simulator's true probabilities plus the IPS/SNIPS check; subgroup errors including the weak spot (unverified rescues, n = 80, over-predicted by **+8.2 pp**); the shield's confusion matrix, threshold sweep and holdout cost curve; economics recomputed from measured latencies; and a live API check that skips cleanly offline. The repository adds **36 API tests** (`pytest -q`) covering matching, pool exhaustion, gap truncation, tips, validation, idempotency (including four concurrent gifts), daily limits, rate limits, uploads and routing.

## Operating cost, margin and scale

At **1,000 active users** (two sessions each):

| Cost side, per month | RM | Funds side, per month | RM |
|---|---:|---|---:|
| Hosting (one small VPS, $5 × 4.4) | 22.00 | Gifts (14 % × 1,000 × RM 42) | 5,880.00 |
| Inference (0.049 CPU-hours × $0.04; 87.6 ms per session) | 0.01 | Optional tips (30 % opt in × 5 %) | 88.20 |
| Paid LLM or API calls | 0.00 | Sponsor micro-gifts (RM 0.80 per user) | 800.00 |
| **Total running cost** | **22.01** | **Expected funds raised** | **6,768.20** |

**Cost is 0.33 % of funds raised** — about RM 0.33 to run every RM 100 raised. Inference scales linearly, so at ten times the users the ratio stays under 0.5 %. Demo guardrails: 0 paid API calls, 30 donations per minute per IP, 12 launches per hour, RM 5,000 donation cap, 5 MB photo cap, strict validation.

## Privacy, safety and compliance

- **No scraping, no queries.** We never fetched, scraped or queried PetFinder.my's site, app, listings or production endpoints. All training data comes from the documented simulator in `ml/simulate.py` (seed 42); production swaps the data source for anonymised interaction logs and re-runs the same pipeline.
- **Privacy by design.** Features are aggregates and pseudonymous ids — no names, emails or raw message text. Uploads are re-encoded to JPEG at 1200 × 900 without metadata. SQLite lives on the same box; no third-party AI processor exists because there is no LLM.
- **Abuse-resistant by default.** Per-IP sliding-window limits, strict schemas, idempotency keys, one verified action per mission per day, and an explainable shield that gates sponsor micro-gifts only — never a donation.

## Prize fit

- **Budget Deployment Award:** RM 22.01 per month, 1.1 MB of models, under 25 ms per call, zero paid APIs, 33-second CPU retrain.
- **Community Engagement Award:** PawSquad turns sharing and voting into sponsor-funded micro-gifts; the Trust Shield keeps that pool fair and the live swarm demo proves it in seconds.
- **Premium Feature Award:** optional tips at checkout (0 / 5 / 10 %) fund free premium-grade tools — Campaign Autopilot, Photo Check, milestone coach — while rescues pay nothing.

## Limitations we will say out loud

Training data is a simulator, not PetFinder.my's history. Fundability is moderately predictive (AUC 0.70) and only ranks and coaches, never rejects; the HGB baseline is better calibrated. Donor propensity ties the boosted baseline on AUC — the value is ask selection. The shield has only met synthetic bots. Photo Check and the copywriter are transparent heuristics. Economics rest on editable assumptions (14 % conversion, RM 42 gift, RM 0.80 sponsor micro-gifts per user; gateway fees excluded).

## Try it in 60 seconds

Switch the supporter chip to *Uncle Lim* and watch Discover re-rank; give RM 50 on Nala's page and see the 1:1 match on the receipt; run PawSquad's *Simulate a mixed burst* (6 bots blocked, 4 genuine supporters funded); apply the suggested match in Autopilot; check RM 22.01 against RM 6,768.20 in AI Lab & Costs.
