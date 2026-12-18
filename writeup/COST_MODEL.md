# PawPulse AI — cost model (per 1,000 active users per month)

> The in-app **AI Lab & Costs** panel (`GET /api/models` → `economics`) computes these numbers live from `ml/artifacts/metrics.json`, so the document and the product cannot drift apart. The assumptions mirror `backend/main.py::_economics`.

## 1. Headline

| Metric | Value |
|---|---:|
| Monthly running cost (hosting + inference) | **RM 22.01** |
| Expected funds raised per month | **RM 6,768.20** |
| Cost as a share of funds raised | **0.33 %** |
| Paid LLM / third-party API cost | **RM 0.00** |
| Total model artefacts | **1,112.9 KB** (donor 429.1 · fundability 126.1 · shield 557.7) |
| Model time per supporter session | **87.6 ms** (4 fundability + 4 ask-optimizer + 2 shield calls) |

In one line: *it costs about RM 0.33 to run every RM 100 a shelter raises.*

## 2. Cost side (measured + stated infrastructure assumptions)

| Line | Derivation | RM / month |
|---|---|---:|
| Hosting | 1 small VPS or free-tier container: `$5.00 × 4.4 MYR/USD` | 22.00 |
| Model inference | see below | 0.01 |
| Paid LLM / API calls | none by design (template copywriter + Pillow Photo Check heuristic) | 0.00 |
| **Total** | | **22.01** |

**Inference derivation (measured latencies from `metrics.json`):**

- Donor Response & Ask Optimizer: 9.67 ms to score a full 5-rung ask ladder → 4 calls per session = 38.68 ms
- Campaign Fundability Predictor: 3.34 ms per scoring → 4 calls per session = 13.36 ms
- Engagement Trust Shield: 17.78 ms per event → 2 calls per session = 35.56 ms
- **87.6 ms of CPU per session** × 2 sessions per user × 1,000 users = 175.2 CPU-seconds = **0.0487 CPU-hours**
- `0.0487 CPU-hours × $0.04 / CPU-hour × 4.4 = RM 0.0086` → rounds to **RM 0.01**

What is **not** included: payment-gateway fees (~1.5–2.8 % for FPX, e-wallets and cards in Malaysia). These are a pass-through cost deducted by the gateway in production, not a hosting or inference cost, and they are excluded from the ratio. In this demo checkout is simulated, so no gateway fee applies at all.

## 3. Funds side (stated behavioural assumptions, not measured)

| Line | Assumption | RM / month |
|---|---|---:|
| Gifts | 14 % of 1,000 active users donate once per month, average RM 42 | 5,880.00 |
| Optional tips | 30 % of donors opt in at 5 % of the gift | 88.20 |
| Sponsor micro-gifts | RM 0.80 per active user (verified PawSquad actions + match pool) | 800.00 |
| **Expected funds raised** | | **6,768.20** |

Who pays: **supporters** (gifts + optional tips), **sponsors** (1:1 match pool + micro-gifts for verified community actions). Rescues pay **RM 0**. 100 % of each gift plus its sponsor match is allocated to the rescue; only the optional tip is kept by the platform to cover hosting and inference.

## 4. Scaling: cost grows with hosting, barely with usage

Inference is linear and tiny (RM 0.0086 per 1,000 users per month); hosting steps up with traffic. Using the same 14 % / RM 42 / RM 0.80 assumptions:

| Active users | Hosting tier | Hosting RM | Inference RM | Total RM / month | Funds raised RM / month | Cost share |
|---:|---|---:|---:|---:|---:|---:|
| 1,000 | $5 VPS | 22.00 | 0.01 | **22.01** | 6,768.20 | **0.33 %** |
| 5,000 | $5 VPS | 22.00 | 0.04 | 22.04 | 33,841.00 | 0.07 % |
| 10,000 | $10 VPS | 44.00 | 0.09 | 44.09 | 67,682.00 | 0.07 % |
| 50,000 | $25 VPS | 110.00 | 0.43 | 110.43 | 338,410.00 | 0.03 % |
| 100,000 | $40 VPS | 176.00 | 0.86 | 176.86 | 676,820.00 | 0.03 % |

The ratio falls as usage grows because the cost base is one container, not per-token billing.

## 5. Sensitivity (1,000 active users)

| Scenario | Funds raised | Cost | Cost share |
|---|---:|---:|---:|
| Base case | RM 6,768.20 | RM 22.01 | 0.33 % |
| Conversion halves (7 %) | RM 3,784.10 | RM 22.01 | 0.58 % |
| Average gift drops to RM 28 | RM 4,778.80 | RM 22.01 | 0.46 % |
| No sponsor micro-gifts | RM 5,968.20 | RM 22.01 | 0.37 % |
| No tips | RM 6,680.00 | RM 22.01 | 0.33 % |
| Sessions double (4 per user) | RM 6,768.20 | RM 22.02 | 0.33 % |
| **Add a paid LLM for copy ($12/month)** | RM 6,768.20 | RM 74.81 | **1.11 %** |

The last row is the reason PawPulse uses a template copywriter instead of an LLM: a modest $12/month copy bill would triple the running cost and multiply the cost share by 3.4×, with no measurable fundraising benefit — the receipt, ask and coaching copy need to be accurate and cheap, not fluent.

## 6. Guardrails that keep the public demo affordable

| Guardrail | Value | Where |
|---|---|---|
| Paid LLM or API calls | 0 | whole product |
| Donation requests per IP | 30 / minute (sliding window, `429` + `Retry-After`) | `POST /api/campaigns/{id}/donate` |
| Campaign launches per IP | 12 / hour | `POST /api/campaigns` |
| Donation bounds | RM 1 – RM 5,000 | schema + endpoint |
| Photo upload | ≤ 5 MB, JPG/PNG/WebP only, re-encoded to 1200 × 900 JPEG | `POST /api/uploads/photo` |
| AI tool calls | 90 / minute per IP (plan, ask-policy), 120 / minute (bot-check) | `/api/ai/*` |
| Community actions | 60 / minute per IP; one verified action per mission per day | `POST /api/engagement` |
| Swarm simulation | 20 / minute per IP | `POST /api/engagement/simulate-swarm` |
| Match pool | RM 5,000 total, RM 2,200 seeded remaining, hard-capped per gift | `donations` + `meta` |

## 7. How to change the numbers

Edit `_economics()` in `backend/main.py` (hosting USD, FX rate, CPU-hour price, conversion %, average gift, tip opt-in %, sponsor RM/user). `GET /api/models` and the **AI Lab & Costs** screen recompute immediately; the Writeup and this document quote the same formulas. Model latencies and artefact sizes come from `ml/artifacts/metrics.json` — re-run `python -m ml.train_models` to refresh them.
