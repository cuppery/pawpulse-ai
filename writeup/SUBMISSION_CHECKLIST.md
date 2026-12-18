# Submission checklist — PetFinder.my · AI Fur Good

Timeline from the competition page: **starts 15 Dec 2026 · submissions close 28 Feb 2027 · results 30 Apr 2027** (re-check the exact closing time and time zone on the Kaggle competition page before you submit). Tracks: Main Track ($20k / $10k / $5k) plus **Budget Deployment**, **Community Engagement** and **Premium Feature** awards ($5k each).

Everything in the table below is either **ready in this repo** or marked as **you must do** (needs your accounts).

---

## A. Required submission items

| # | Requirement | Status | Where / what to do |
|---|---|---|---|
| 1 | **Writeup ≤ 1,500 words** covering who pays, how money reaches rescues, which payment/sponsor hooks are simulated, how the notebook validates the models, monthly hosting + inference cost per 1,000 active users vs expected fundraising | ✅ Draft ready (1,401 words; 1,495 whitespace tokens incl. Markdown) | [`WRITEUP.md`](WRITEUP.md) — fill the `[ADD …]` links in the first two lines, paste into the Kaggle **Writeup** box, re-check the word counter there |
| 2 | **Public Kaggle Notebook**, end-to-end runnable | ✅ Built & executed locally, zero errors, outputs embedded | [`../notebooks/pawpulse_kaggle.ipynb`](../notebooks/pawpulse_kaggle.ipynb). **You must:** upload to Kaggle, run *Run all* once on Kaggle (attach the repo as a dataset at `/kaggle/input/pawpulse-ai`, or enable internet and set `REPO_URL` in cell 1), set visibility **Public**, paste the URL into Writeup + README |
| 3 | **Publicly accessible live system link**, online throughout judging | ⏳ **You must deploy** | One-port HTTP app reading `$PORT` and binding `0.0.0.0`: `./run.sh` (or `Procfile` / `start.bat`). Any container/PaaS with a persistent disk works — SQLite + `data/uploads/` are the only state. After deploying: open `/api/health` (expect `{"status":"ok", … "campaigns":8}`), run the 60-second tour, paste the URL into Writeup + README |
| 4 | **Cover image** + screenshots | ✅ 14 screenshots + cover ready | [`screenshots/`](screenshots) · cover: [`cover.png`](cover.png) (1280 × 720, final) — upload in the Writeup **Cover image** slot |
| 5 | **Demo video ≤ 3:00** on YouTube (public or unlisted) | ⏳ **You must record** | Follow [`VIDEO_SCRIPT.md`](VIDEO_SCRIPT.md) (target 2:52). Title + description + links are in the script; add captions; keep it reachable during judging |
| 6 | **GitHub repository** (public) | ✅ Ready to push | Push this folder (`LICENSE` MIT included). Recommended: set the repo description to the one-liner, add topics `petfinder`, `fastapi`, `scikit-learn`, `hackathon` |
| 7 | **Kaggle team / profile** and track selection | ⏳ **You must do** | Submit the Writeup to the competition, attach the Notebook + video + live link, choose Main Track |

---

## B. Compliance (hard rules)

- [x] **No scraping or querying of PetFinder.my** site, app, listings or production endpoints — nothing was fetched; all data is synthetic (`ml/simulate.py`, seed 42). Statement appears in Writeup, README, Models page, Notebook and footer.
- [x] **Purely digital fundraising** — no physical goods, no supply drives.
- [x] **Simulated hooks are labelled** — payment gateway ("Demo · simulated payments"), sponsor match pool and micro-gifts, optional tips: stated in Writeup §"Who pays", receipt footer, checkout note, README, footer.
- [x] **Writeup answers all five required questions** — who pays; how money reaches the rescuer; what is simulated; notebook validation; cost (RM 22.01) vs expected fundraising (RM 6,768.20 = 0.33 %) per 1,000 active users.
- [x] **No real personal data** — fictional donors, rescues and campaigns; placeholder sponsors; photos are stock (see [`../ASSETS_CREDITS.md`](../ASSETS_CREDITS.md)).
- [ ] **You must fill** the photographer/URL credits in `ASSETS_CREDITS.md` §1 if you want explicit attribution (not required by the Unsplash License).

---

## C. Pre-submission QA (run before submitting and after deploying)

```bash
# 1. Unit / API tests — expect: 36 passed
pytest -q

# 2. Pipeline reproducibility — expect: metrics identical (AUC 0.7914 / 0.7049 / 0.9899, lift +25.8 %, cost saved 95.51 %)
python -m ml.simulate && python -m ml.train_models

# 3. Boot the deployed-style server locally and check health
PORT=8000 ./run.sh
curl -s http://127.0.0.1:8000/api/health
```

Manual 60-second tour on the live URL (also the video shot list):

1. **Discover** — switch the supporter chip to *Uncle Lim*: order and asks change (Mochi first, RM 100); switch back to *Aisyah Rahman*.
2. **Nala** — give RM 50, tip 5 % → button reads "Give RM 52.50 now" → receipt shows "RM 50 became RM 100", rows Gift / 1:1 match / Tip / Paid / Allocated; ledger shows the match row.
3. **PawSquad** — click *Share the story* → "Verified! Kopi Cendol Co. added RM 0.50" (risk 0.3 %); click *Simulate a mixed burst* → 6/6 bots blocked, 4/4 genuine passed, RM 2.90 protected, RM 2.20 released; the mission button now reads "Counted" and stays done after a page reload.
4. **Rescue Studio** — triage list sorted by priority; Nala ≈ 77.9 % fundable, "Boost now", no bogus "verification" advice; 10 donor rows under next-best ask; live activity updates.
5. **Campaign Autopilot** — default Pip ≈ 65 % "Likely to fund"; *Apply* the 1:1 match advice → ring jumps (≈ 74 %); goal 1500 → milestone card appears; *Publish campaign* → lands on the new campaign page showing the same fundability percentage.
6. **AI Lab & Costs** — Ask Optimizer: Aisyah → Nala best ask RM 50; Shield preset *Bot-like* → 99 % blocked, *Genuine* → 0.3 % risk; unit economics tiles: **RM 22.01 · RM 6,768.20 · 0.33 % · 1112.9 KB**.
7. **Models** — 5 sections, 20 metric cards, 8 charts load, "Verify it yourself" commands; anchor chips scroll to sections.
8. **Mobile (≤ 390 px)** — no horizontal scroll on any of the 7 screens; nav scrolls sideways.
9. **Docs** — `/docs` renders; `/api/does-not-exist` returns JSON 404.

If you redeploy with a fresh database, the demo resets to seed state (8 campaigns, RM 2,200 match pool remaining) — run the tour *before* recording the video.

---

## D. Asset inventory

| File | Purpose |
|---|---|
| `WRITEUP.md` | Kaggle Writeup body (≤ 1,500 words) |
| `COST_MODEL.md` | Cost derivation, scaling table, sensitivity, guardrails |
| `VIDEO_SCRIPT.md` | Timed 2:52 shot list and voice-over |
| `SUBMISSION_CHECKLIST.md` | This file |
| `screenshots/01-home-hero.png` … `14-models-limitations.png` | 14 curated 1440-px-wide screenshots (hero, discover grid, how-it-works, pet page, match receipt, PawSquad, bot-raid swarm, Rescue Studio, Autopilot, Ask Optimizer, unit economics, Models overview, Trust Shield section, limitations) |
| `cover.png` | 1280 × 720 cover image |
| `../notebooks/pawpulse_kaggle.ipynb` | Executed notebook (audit trail) |
| `../README.md`, `../ASSETS_CREDITS.md`, `../tests/test_api.py` | Repo docs, credits, tests |

---

## E. Links to fill in (4 places)

1. `WRITEUP.md` — first two lines: live app, notebook, GitHub, video, team name.
2. `README.md` — top block: live app, notebook, video.
3. `notebooks/pawpulse_kaggle.ipynb` — cell 1 `REPO_URL` (optional if you attach the repo as a Kaggle dataset instead).
4. Kaggle competition submission form — Writeup page, cover image, video URL, notebook, live app URL.
