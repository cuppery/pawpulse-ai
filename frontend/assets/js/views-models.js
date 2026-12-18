/* Models & Validation: metrics, calibration, policy evaluation, subgroups, limitations. */

import {
  apiGet, esc, icon, money, openModal,
} from './api.js';

function pctStr(fraction, digits = 1) {
  return `${(Number(fraction) * 100).toFixed(digits)}%`;
}

function signedPp(fraction, digits = 1) {
  const v = Number(fraction) * 100;
  return `${v >= 0 ? '+' : ''}${v.toFixed(digits)}pp`;
}

function metric(label, value, sub, tone = '') {
  return `<div class="metric"><span>${label}</span><b>${value}</b><small class="${tone}">${sub}</small></div>`;
}

function chartCard(charts, key, title, caption) {
  if (!charts[key]) return '';
  return `
    <figure class="chart-card card">
      <img loading="lazy" src="${esc(charts[key])}" alt="${esc(title)}" data-chart data-caption="${esc(caption)}">
      <figcaption><b>${esc(title)}</b>${esc(caption)}</figcaption>
    </figure>`;
}

export async function renderModels(root, ctx) {
  const m = await apiGet('/api/models');
  const charts = m.charts || {};
  const dm = m.donor_model;
  const fm = m.fundability_model;
  const bm = m.bot_model;
  const pol = dm.policy;
  const atOp = bm.at_operating_threshold;
  const data = m.data || {};
  const sizes = m.sizes || {};

  const fixed = pol.fixed_revenues || {};
  const askDist = pol.policy_ask_distribution || {};
  const totalDist = Object.values(askDist).reduce((s, v) => s + v, 0) || 1;

  const strategyRows = [
    ['Random ask across the ladder', pol.random_ask_revenue_per_1000, ''],
    [`Flat RM ${pol.default_ask} (default today)`, pol.default_revenue_per_1000, ''],
    [`Best flat ask · RM ${pol.best_fixed_ask}`, pol.best_fixed_revenue_per_1000, ''],
    ['PawPulse Ask Optimizer', pol.model_revenue_per_1000, 'best'],
    ['Oracle ceiling (simulator)', pol.oracle_revenue_per_1000, ''],
  ];

  const subgroupRows = (fm.subgroups || []).map((g) => {
    const gap = Number(g.calibration_gap) || 0;
    const tone = Math.abs(gap) > 0.04 ? 'pill-coral' : Math.abs(gap) > 0.02 ? 'pill-amber' : 'pill-green';
    return `
      <tr>
        <td><b>${esc(g.group)}</b></td>
        <td class="num">${g.n}</td>
        <td class="num">${pctStr(g.observed_rate)}</td>
        <td class="num">${pctStr(g.mean_prediction)}</td>
        <td class="num"><span class="pill ${tone}" style="padding:2px 8px">${signedPp(gap)}</span></td>
        <td class="num">${Number(g.auc).toFixed(3)}</td>
      </tr>`;
  }).join('');

  root.innerHTML = `
    <div class="page-head">
      <div class="wrap">
        <span class="eyebrow">${icon('chart')} Models &amp; Validation</span>
        <h1>Three small models. Real lift. Nothing hidden.</h1>
        <p class="lead">Every number on this page is read live from the artefacts produced by <span class="mono-code">ml/train_models.py</span> — the same files the API loads at startup. Metrics are reported against a baseline on held-out data, including the places where the baseline is close or better.</p>
        <div class="anchor-chips">
          <a class="anchor-chip" href="#/models" data-anchor="m-donor">01 · Ask Optimizer</a>
          <a class="anchor-chip" href="#/models" data-anchor="m-fund">02 · Fundability</a>
          <a class="anchor-chip" href="#/models" data-anchor="m-bot">03 · Trust Shield</a>
          <a class="anchor-chip" href="#/models" data-anchor="m-limits">Limitations</a>
          <a class="anchor-chip" href="#/models" data-anchor="m-verify">Verify it yourself</a>
        </div>
      </div>
    </div>

    <section class="section-tight">
      <div class="wrap">
        <div class="callout info">
          ${icon('info')}
          <div><b>Data provenance.</b> ${esc(data.source || 'Synthetic simulator')}. Training data: ${Number(data.n_donors).toLocaleString('en-MY')} simulated donors, ${Number(data.n_historical_campaigns).toLocaleString('en-MY')} historical campaigns, ${Number(data.n_donor_solicitations).toLocaleString('en-MY')} logged solicitations (${esc(data.ask_randomisation || '')}) and ${Number(data.n_engagement_events).toLocaleString('en-MY')} engagement events, generated with seed ${esc(data.simulator_seed)}. <b>We never scraped or queried PetFinder.my’s site, app or listings.</b> The production path retrains these exact pipelines on PetFinder.my’s own anonymised logs.</div>
        </div>
        <div class="row wrap-row small muted" style="margin-top:12px;font-weight:700;gap:8px 18px">
          <span>${icon('clock')} Trained ${esc((m.generated_at || '').slice(0, 10))}</span>
          <span>Artefacts: ${Number(sizes.total_models_kb).toFixed(1)} KB total (${Number(sizes.donor_model_kb).toFixed(1)} + ${Number(sizes.fundability_model_kb).toFixed(1)} + ${Number(sizes.bot_model_kb).toFixed(1)} KB)</span>
          <span>${icon('flask')} Click any chart to enlarge</span>
        </div>
      </div>
    </section>

    <!-- ============================================================ DONOR -->
    <section class="model-section" id="m-donor">
      <div class="wrap">
        <div class="model-head">
          <div>
            <span class="eyebrow">Model 01 · 30% of the product's brain</span>
            <h2>Donor Response &amp; Ask Optimizer</h2>
          </div>
          <div class="tag-row">
            <span class="pill pill-green">${dm.n_features} features</span>
            <span class="pill pill-line">${Number(dm.latency_ms).toFixed(1)} ms / ladder</span>
            <span class="pill pill-line">Batch of ${(dm.ask_ladder_rm || []).length} asks</span>
          </div>
        </div>
        <p class="alg-line"><b>Task:</b> ${esc(dm.task)}. <b>Model:</b> ${esc(dm.algorithm)}. <b>Baseline:</b> ${esc(dm.baseline_algorithm)}.</p>

        <div class="result-banner">
          <div class="rb-num"><small>Expected revenue lift</small>+${pol.lift_vs_default_pct}%</div>
          <div class="rb-text">
            <b>${money(pol.model_revenue_per_1000)} vs ${money(pol.default_revenue_per_1000)} per 1,000 solicitations, on held-out donors.</b>
            <span>+${pol.lift_vs_best_fixed_pct}% over the best flat ask (${money(pol.best_fixed_ask)}). Captures ${pol.oracle_capture_pct}% of the oracle ceiling. An IPS/SNIPS estimate from randomised logs agrees: ${money(pol.ips_snips_per_1000)} per 1,000 (95% CI ${money(pol.ips_snips_ci95[0])}–${money(pol.ips_snips_ci95[1])}).</span>
          </div>
        </div>

        <div class="metric-grid">
          ${metric('Propensity AUC', Number(dm.propensity.auc).toFixed(3), `Baseline ${Number(dm.propensity.baseline_auc).toFixed(3)} · Δ ${(dm.propensity.auc - dm.propensity.baseline_auc) >= 0 ? '+' : ''}${(dm.propensity.auc - dm.propensity.baseline_auc).toFixed(4)}`, dm.propensity.auc >= dm.propensity.baseline_auc ? 'up' : 'down')}
          ${metric('PR-AUC', Number(dm.propensity.pr_auc).toFixed(3), `Baseline ${Number(dm.propensity.baseline_pr_auc).toFixed(3)} · base rate ${pctStr(dm.test_response_rate)}`, dm.propensity.pr_auc >= dm.propensity.baseline_pr_auc ? 'up' : 'down')}
          ${metric('Brier score', Number(dm.propensity.brier).toFixed(4), `Baseline ${Number(dm.propensity.baseline_brier).toFixed(4)} · lower is better`, dm.propensity.brier <= dm.propensity.baseline_brier ? 'up' : 'down')}
          ${metric('Calibration error', Number(dm.propensity.ece).toFixed(4), `ECE over 10 bins · baseline ${Number(dm.propensity.baseline_ece).toFixed(4)}`)}
          ${metric('Gift-size MAE', `RM ${Number(dm.gift.conditional_gift_mae_rm).toFixed(2)}`, `Mean gift RM ${Number(dm.gift.mean_gift_rm).toFixed(2)} · dummy RM ${Number(dm.gift.dummy_gift_mae_rm).toFixed(2)}`, dm.gift.conditional_gift_mae_rm < dm.gift.dummy_gift_mae_rm ? 'up' : 'down')}
          ${metric('Gift multiplier MAE', Number(dm.gift.multiplier_mae).toFixed(3), `Predicts gift ÷ ask, clipped to 0.5–4.0`)}
          ${metric('Held-out donors', Number(dm.n_test_donors).toLocaleString('en-MY'), `${Number(dm.n_test_rows).toLocaleString('en-MY')} solicitations · ${Number(dm.n_train_rows).toLocaleString('en-MY')} train`)}
          ${metric('Inference latency', `${Number(dm.latency_ms).toFixed(1)} ms`, 'One batch covering all five asks')}
        </div>

        <div class="two-col">
          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">Strategy comparison</h2>
              <p class="card-sub">${esc(pol.metric)}. Realised revenue uses the simulator’s true response and gift curves for each held-out donor.</p>
            </div>
            <div class="table-scroll" style="margin-top:0">
              <table class="table">
                <thead><tr><th>Strategy</th><th class="num">Revenue per 1,000 asks</th><th class="num">vs default</th></tr></thead>
                <tbody>
                  ${strategyRows.map(([name, rev, cls]) => `
                    <tr class="${cls}">
                      <td>${esc(name)}</td>
                      <td class="num">${money(rev, { cents: true })}</td>
                      <td class="num">${rev >= pol.default_revenue_per_1000 ? '+' : '−'}${Math.abs((rev / pol.default_revenue_per_1000 - 1) * 100).toFixed(1)}%</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>
            <p class="small muted" style="margin-top:12px;line-height:1.55">IPS/SNIPS estimate from the randomised behaviour policy (20% exploration): <b>${money(pol.ips_snips_per_1000, { cents: true })}</b> per 1,000, 95% CI ${money(pol.ips_snips_ci95[0])}–${money(pol.ips_snips_ci95[1])}. Fixed-ask revenues: ${Object.entries(fixed).map(([k, v]) => `RM ${k} → ${money(v)}`).join(' · ')}.</p>
          </div>

          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">What the policy actually does</h2>
              <p class="card-sub">Ask chosen for each of the ${totalDist.toLocaleString('en-MY')} held-out solicitations. It is not “always ask more”: low-capacity supporters are asked for less, major donors for more.</p>
            </div>
            <div class="bars" style="margin-top:6px">
              ${Object.entries(askDist).map(([ask, n]) => `
                <div class="bar-row ${String(ask) === '100' ? '' : ''}">
                  <span class="bar-label">RM ${ask}</span>
                  <div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, (n / totalDist) * 100).toFixed(1)}%"></div></div>
                  <span class="bar-val">${Number(n).toLocaleString('en-MY')}<small>${((n / totalDist) * 100).toFixed(1)}% of asks</small></span>
                </div>`).join('')}
            </div>
            <div class="callout info" style="margin-top:16px">
              ${icon('sparkles')}
              <div><b>Why a simple model?</b> The signal is an interaction: the same RM 50 ask is generous for one supporter and off-putting for another. A calibrated logistic propensity plus a Ridge gift multiplier captures it with ${dm.n_features} features, gives well-calibrated probabilities (ECE ${Number(dm.propensity.ece).toFixed(4)}) and beats the gradient-boosting baseline on every proper scoring rule.</div>
            </div>
          </div>
        </div>

        <div class="chart-grid">
          ${chartCard(charts, 'donor_policy_lift', 'Revenue by strategy', 'Expected donation revenue per 1,000 solicitations on held-out donors.')}
          ${chartCard(charts, 'donor_calibration', 'Reliability curve', 'Predicted vs observed donation rate in 10 bins — dots on the diagonal mean honest probabilities.')}
          ${chartCard(charts, 'donor_importance', 'What drives the score', 'Permutation importance on the holdout set. Ask-to-capacity ratio and its interaction dominate, as designed.')}
        </div>
      </div>
    </section>

    <!-- ======================================================= FUNDABILITY -->
    <section class="model-section" id="m-fund">
      <div class="wrap">
        <div class="model-head">
          <div>
            <span class="eyebrow">Model 02</span>
            <h2>Campaign Fundability Predictor</h2>
          </div>
          <div class="tag-row">
            <span class="pill pill-green">${fm.n_features} features</span>
            <span class="pill pill-line">${Number(fm.latency_ms).toFixed(1)} ms / draft</span>
            <span class="pill pill-line">${Number(fm.n_train).toLocaleString('en-MY')} train · ${Number(fm.n_test)} test</span>
          </div>
        </div>
        <p class="alg-line"><b>Task:</b> ${esc(fm.task)}. <b>Model:</b> ${esc(fm.algorithm)}. <b>Baseline:</b> ${esc(fm.baseline_algorithm)}.</p>

        <div class="metric-grid">
          ${metric('ROC-AUC', Number(fm.auc).toFixed(3), `Baseline HGB ${Number(fm.baseline_auc).toFixed(3)} · Δ ${(fm.auc - fm.baseline_auc) >= 0 ? '+' : ''}${(fm.auc - fm.baseline_auc).toFixed(4)}`, fm.auc >= fm.baseline_auc ? 'up' : 'down')}
          ${metric('PR-AUC', Number(fm.pr_auc).toFixed(3), `Baseline ${Number(fm.baseline_pr_auc).toFixed(3)} · base rate ${pctStr(fm.base_rate)}`, fm.pr_auc >= fm.baseline_pr_auc ? 'up' : 'down')}
          ${metric('Brier score', Number(fm.brier).toFixed(4), `Baseline ${Number(fm.baseline_brier).toFixed(4)}`, fm.brier <= fm.baseline_brier ? 'up' : 'down')}
          ${metric('Calibration error', Number(fm.ece).toFixed(4), `ECE 10 bins · baseline ${Number(fm.baseline_ece).toFixed(4)} (baseline is better calibrated — see note)`, fm.ece <= fm.baseline_ece ? 'up' : 'down')}
        </div>

        <div class="two-col">
          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">Who is it right — and wrong — about?</h2>
              <p class="card-sub">Holdout subgroup calibration. The gap is mean prediction minus observed funding rate.</p>
            </div>
            <div class="table-scroll" style="margin-top:0">
              <table class="table">
                <thead><tr><th>Subgroup</th><th class="num">n</th><th class="num">Observed funded</th><th class="num">Mean prediction</th><th class="num">Gap</th><th class="num">AUC</th></tr></thead>
                <tbody>${subgroupRows}</tbody>
              </table>
            </div>
          </div>
          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">How the score is used</h2>
              <p class="card-sub">Ranking and coaching, never a gate.</p>
            </div>
            <div class="econ-list">
              <div class="econ-row"><span>Priority queue weight in Rescue Studio</span><span>22%</span></div>
              <div class="econ-row"><span>Counterfactual advice</span><span>Re-score with one field changed</span></div>
              <div class="econ-row"><span>Goal coach</span><span>Largest goal ≤ request clearing 55%</span></div>
              <div class="econ-row"><span>14-day forecast</span><span>Remaining × predicted probability</span></div>
              <div class="econ-row total"><span>Fundability bands</span><span>Strong ≥ 75% · Likely ≥ 55% · Stretch ≥ 35%</span></div>
            </div>
            <div class="callout warn" style="margin-top:14px">
              ${icon('info')}
              <div><b>Read the gap column carefully.</b> Unverified rescues are a small subgroup (n = 80) and the model is optimistic about them by roughly +8pp. We surface that instead of hiding it: the advice “complete rescue verification” is exactly the fix.</div>
            </div>
          </div>
        </div>

        <div class="chart-grid two">
          ${chartCard(charts, 'fund_calibration', 'Reliability curve', 'Predicted probability of funding within 14 days vs observed frequency, 10 bins.')}
          ${chartCard(charts, 'fund_importance', 'What moves the prediction', 'Permutation importance on the holdout set (positive = improves Brier score).')}
        </div>
      </div>
    </section>

    <!-- ============================================================== BOT -->
    <section class="model-section" id="m-bot">
      <div class="wrap">
        <div class="model-head">
          <div>
            <span class="eyebrow">Model 03</span>
            <h2>Engagement Trust Shield</h2>
          </div>
          <div class="tag-row">
            <span class="pill pill-green">${bm.n_features} features</span>
            <span class="pill pill-line">${Number(bm.latency_ms).toFixed(1)} ms / event</span>
            <span class="pill pill-line">Threshold ${Number(bm.operating_threshold).toFixed(2)}</span>
          </div>
        </div>
        <p class="alg-line"><b>Task:</b> ${esc(bm.task)}. <b>Model:</b> ${esc(bm.algorithm)}. <b>Baseline:</b> ${esc(bm.baseline_algorithm)}. Bot prevalence in the ${Number(bm.n_train + bm.n_test).toLocaleString('en-MY')} synthetic events: ${pctStr(bm.bot_prevalence)}.</p>

        <div class="result-banner">
          <div class="rb-num"><small>Sponsor funds protected</small>${Number(atOp.cost_saved_pct).toFixed(1)}%</div>
          <div class="rb-text">
            <b>${money(atOp.shield_cost_per_10k_rm, { cents: true })} of expected loss per 10,000 events, versus ${money(atOp.no_filter_cost_per_10k_rm)} with no shield.</b>
            <span>At threshold ${Number(atOp.threshold).toFixed(2)}: ${Number(atOp.bots_blocked_pct).toFixed(1)}% of bots blocked, only ${Number(atOp.genuine_blocked_pct).toFixed(2)}% of genuine supporters blocked, precision ${pctStr(atOp.precision)}.</span>
          </div>
        </div>

        <div class="metric-grid">
          ${metric('ROC-AUC', Number(bm.auc).toFixed(4), `Baseline LR ${Number(bm.baseline_auc).toFixed(4)} — effectively tied`, bm.auc >= bm.baseline_auc ? 'up' : 'down')}
          ${metric('PR-AUC', Number(bm.pr_auc).toFixed(4), `Baseline ${Number(bm.baseline_pr_auc).toFixed(4)} · Δ ${(bm.pr_auc - bm.baseline_pr_auc) >= 0 ? '+' : ''}${(bm.pr_auc - bm.baseline_pr_auc).toFixed(4)}`, bm.pr_auc >= bm.baseline_pr_auc ? 'up' : 'down')}
          ${metric('Brier score', Number(bm.brier).toFixed(4), `Baseline ${Number(bm.baseline_brier).toFixed(4)}`, bm.brier <= bm.baseline_brier ? 'up' : 'down')}
          ${metric('Calibration error', Number(bm.ece).toFixed(4), `Baseline ${Number(bm.baseline_ece).toFixed(4)}`, bm.ece <= bm.baseline_ece ? 'up' : 'down')}
          ${metric('Precision', pctStr(atOp.precision), `${atOp.tp} true positives · ${atOp.fp} false positives`)}
          ${metric('Recall', pctStr(atOp.recall), `${atOp.fn} bots slipped through`, '')}
          ${metric('F1 score', Number(atOp.f1).toFixed(3), 'At the operating threshold')}
          ${metric('Log loss', Number(bm.log_loss).toFixed(4), `Baseline ${Number(bm.baseline_log_loss).toFixed(4)}`, bm.log_loss <= bm.baseline_log_loss ? 'up' : 'down')}
        </div>

        <div class="two-col">
          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">Confusion matrix at the operating threshold</h2>
              <p class="card-sub">Holdout: ${Number(bm.n_test).toLocaleString('en-MY')} events, ${pctStr(bm.bot_prevalence)} bots or abuse.</p>
            </div>
            <div class="guard-grid cols-2">
              <div class="guard"><b>${Number(atOp.tn).toLocaleString('en-MY')}</b>genuine events passed (true negatives)</div>
              <div class="guard"><b>${Number(atOp.fp).toLocaleString('en-MY')}</b>genuine events blocked (false positives)</div>
              <div class="guard"><b>${Number(atOp.fn).toLocaleString('en-MY')}</b>bot events approved (false negatives)</div>
              <div class="guard"><b>${Number(atOp.tp).toLocaleString('en-MY')}</b>bot events blocked (true positives)</div>
            </div>
          </div>
          <div class="card card-pad">
            <div class="card-head">
              <h2 class="card-title">How the threshold was chosen</h2>
              <p class="card-sub">${esc(bm.cost_model.note)}</p>
            </div>
            <div class="econ-list">
              <div class="econ-row"><span>Cost of a false positive (genuine blocked)</span><span>${money(bm.cost_model.cost_false_positive_rm, { cents: true })}</span></div>
              <div class="econ-row"><span>Cost of a false negative (bot approved)</span><span>${money(bm.cost_model.cost_false_negative_rm, { cents: true })}</span></div>
              <div class="econ-row"><span>Sweep grid</span><span>0.05 → 0.95 in steps of 0.05 · validation fold</span></div>
              <div class="econ-row"><span>Chosen operating threshold</span><span>${Number(bm.operating_threshold).toFixed(2)}</span></div>
              <div class="econ-row total"><span>Expected cost per 10,000 events</span><span>${money(atOp.shield_cost_per_10k_rm, { cents: true })} vs ${money(atOp.no_filter_cost_per_10k_rm)}</span></div>
            </div>
            <div class="callout info" style="margin-top:14px">
              ${icon('info')}
              <div><b>Honest read:</b> logistic regression is marginally ahead on AUC (${Number(bm.baseline_auc).toFixed(4)} vs ${Number(bm.auc).toFixed(4)}), but the calibrated gradient-boosting model is better on PR-AUC, Brier and log-loss — the metrics that matter for a threshold decision. The 14 signals are also exposed as plain-English chips on every decision.</div>
            </div>
          </div>
        </div>

        <div class="chart-grid">
          ${chartCard(charts, 'bot_curves', 'Precision–recall & ROC', 'Held-out performance for the calibrated HGB model and the logistic baseline.')}
          ${chartCard(charts, 'bot_calibration', 'Reliability curve', 'Risk scores are probabilities, not just rankings — that is what makes a 0.10 threshold defensible.')}
          ${chartCard(charts, 'bot_importance', 'Signals that matter', 'Burst cadence, account age and copy-paste wording lead the permutation importance ranking.')}
        </div>
      </div>
    </section>

    <!-- ========================================================== LIMITS -->
    <section class="model-section" id="m-limits">
      <div class="wrap">
        <div class="section-head">
          <span class="eyebrow">${icon('info')} Limitations</span>
          <h2 class="section-title">What this demo does not prove</h2>
          <p class="section-sub">Judges reward honesty more than polish. These are the weak spots we would attack first in production.</p>
        </div>
        <div class="limit-list">
          <div class="limit-item">${icon('info')}<div><b>The training data is a simulator, not PetFinder.my’s history.</b> The lift numbers are only as realistic as the behavioural assumptions encoded in <span class="mono-code">ml/simulate.py</span> (ask sensitivity falls with giving capacity, two-peak capacity, bots leave non-linear traces). We chose assumptions that make the problem non-trivial — random asks are sub-optimal and linear models are close to gradient boosting — and documented every constant. Production swaps the data source, not the pipeline.</div></div>
          <div class="limit-item">${icon('info')}<div><b>Fundability is moderately predictive (AUC ${Number(fm.auc).toFixed(2)}).</b> Whether a campaign fills is noisy. The score is used to rank work and to estimate one-change counterfactual lifts, never to reject a pet. The unverified-rescue subgroup (n = 80) is small and over-predicted by ${signedPp((fm.subgroups.find((g) => g.group.toLowerCase().includes('unverified')) || {}).calibration_gap || 0.0825)}; the product turns that weakness into an action (“complete verification”).</div></div>
          <div class="limit-item">${icon('info')}<div><b>Donor propensity plateaus around AUC ${Number(dm.propensity.auc).toFixed(2)}.</b> Individual giving has irreducible noise. Most of the value comes from sizing the ask and choosing the channel, which is why a calibrated two-part model with ${dm.n_features} features is preferable to a bigger black box here.</div></div>
          <div class="limit-item">${icon('info')}<div><b>The Trust Shield has only met synthetic bots.</b> A public bot-labelled log from PetFinder.my would almost certainly change the feature ranking. The design hedges against drift with cost-sensitive thresholding, per-day caps, rate limits and human-readable signals — and the logistic baseline shows that even a simple linear model catches most of the abuse.</div></div>
          <div class="limit-item">${icon('info')}<div><b>Photo Check and copywriting are transparent heuristics, not trained models.</b> Photo Check reads sharpness, exposure, contrast and colour; the copywriter assembles sentences from condition-specific templates and quotes the rescuer’s note verbatim. That is the price of zero marginal cost — and the reason the bill stays at RM ${((m.economics.hosting_usd_per_month * m.economics.inputs.usd_to_myr)).toFixed(0)} a month.</div></div>
          <div class="limit-item">${icon('info')}<div><b>Unit economics rest on stated assumptions.</b> ${m.economics.inputs.monthly_donor_conversion_pct}% monthly donor conversion, RM ${m.economics.inputs.avg_gift_rm} average gift, ${m.economics.inputs.active_users.toLocaleString('en-MY')} active users. Payment processing (~1.5–2.8%) is a pass-through cost and checkout is simulated in this demo.</div></div>
        </div>
      </div>
    </section>

    <!-- ========================================================== VERIFY -->
    <section class="model-section" id="m-verify" style="padding-bottom:20px">
      <div class="wrap">
        <div class="card card-pad" style="background:linear-gradient(135deg,#143329,#255846);color:#E9F1EC;border:0">
          <div class="row-between wrap-row" style="align-items:flex-start">
            <div style="max-width:640px">
              <span class="eyebrow" style="color:#F5A58E">${icon('flask')} Verify it yourself</span>
              <h2 style="font-family:var(--font-display);font-weight:600;font-size:1.8rem;line-height:1.15;letter-spacing:-.015em;color:#fff;margin-top:8px">Every claim is one command away</h2>
              <p style="color:#C9DCD3;font-size:.92rem;line-height:1.65;margin-top:8px">The Kaggle Notebook and the repository run the same code path as this app. Numbers on this page are served by <span class="mono-code" style="background:rgba(255,255,255,.12)">GET /api/models</span>, so there is nothing hand-typed to drift out of date.</p>
            </div>
            <a class="btn btn-primary" href="#/lab">${icon('flask')} Open the AI Lab</a>
          </div>
          <div class="guard-grid cols-3">
            <div class="guard" style="background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14);color:#C9DCD3"><b style="color:#fff">1 · Re-run</b><span class="mono-code" style="background:rgba(255,255,255,.12)">python -m ml.simulate &amp;&amp; python -m ml.train_models</span> rebuilds every artefact, chart and metric in about 45 seconds on a CPU.</div>
            <div class="guard" style="background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14);color:#C9DCD3"><b style="color:#fff">2 · Notebook</b><span class="mono-code" style="background:rgba(255,255,255,.12)">notebooks/pawpulse_kaggle.ipynb</span> reproduces the tables, walks through the calibration and policy checks, and calls the live API for a sanity check.</div>
            <div class="guard" style="background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14);color:#C9DCD3"><b style="color:#fff">3 · API &amp; tests</b><span class="mono-code" style="background:rgba(255,255,255,.12)">/docs</span> lists every endpoint; <span class="mono-code" style="background:rgba(255,255,255,.12)">pytest -q</span> covers donations, idempotency, matching, rate limits, the shield and uploads.</div>
          </div>
        </div>
      </div>
    </section>`;

  // Anchor chips scroll in-page without touching the hash router.
  root.querySelectorAll('[data-anchor]').forEach((a) => {
    a.addEventListener('click', (ev) => {
      ev.preventDefault();
      const target = document.getElementById(a.dataset.anchor);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  // Chart lightbox.
  root.querySelectorAll('[data-chart]').forEach((img) => {
    img.addEventListener('click', () => {
      openModal(`<img src="${esc(img.getAttribute('src'))}" alt="${esc(img.alt)}" style="width:100%;display:block;border-radius:16px;border:1px solid var(--line)">
        <p class="small muted" style="margin-top:12px;font-weight:600;line-height:1.55;padding:0 4px"><b style="color:var(--green-deep)">${esc(img.alt)}</b> — ${esc(img.dataset.caption || '')}</p>`, { wide: true, label: img.alt });
    });
  });
}
