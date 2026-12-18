/* AI Lab & Costs: ask optimizer, Trust Shield playground, unit economics. */

import {
  apiGet, apiPost, esc, icon, money, toast,
} from './api.js';

const CHANNEL_LABEL = { whatsapp: 'WhatsApp', email: 'Email', in_app: 'In-app' };
const ACTION_LABEL = { share: 'Share story', vote: 'Vote', invite: 'Invite a friend', fundraiser: 'Fundraiser' };
const RING_C = 2 * Math.PI * 50;

const SHIELD_FIELDS = [
  { key: 'account_age_days', label: 'Account age', min: 0, max: 1000, step: 1, fmt: (v) => `${v} days` },
  { key: 'events_last_hour', label: 'Actions in the last hour', min: 0, max: 20, step: 1, fmt: (v) => `${v}` },
  { key: 'ip_accounts_24h', label: 'Accounts on the same IP today', min: 1, max: 20, step: 1, fmt: (v) => `${v}` },
  { key: 'text_similarity', label: 'Wording similarity to known spam', min: 0, max: 1, step: 0.01, fmt: (v) => `${Math.round(v * 100)}%` },
  { key: 'share_to_click_sec', label: 'Seconds from opening to acting', min: 0, max: 60, step: 0.5, fmt: (v) => `${v}s` },
  { key: 'profile_completeness', label: 'Profile completeness', min: 0, max: 1, step: 0.01, fmt: (v) => `${Math.round(v * 100)}%` },
  { key: 'click_rate_per_min', label: 'Link clicks per minute', min: 0, max: 20, step: 0.1, fmt: (v) => `${Number(v).toFixed(1)}` },
  { key: 'prior_flags', label: 'Prior community flags', min: 0, max: 5, step: 1, fmt: (v) => `${v}` },
];

const SHIELD_DEFAULTS = {
  account_age_days: 240,
  events_last_hour: 1,
  ip_accounts_24h: 1,
  text_similarity: 0.28,
  share_to_click_sec: 22,
  profile_completeness: 0.86,
  click_rate_per_min: 0.6,
  prior_flags: 0,
  has_avatar: true,
  action_type: 'share',
};

const SHIELD_BOT = {
  account_age_days: 4,
  events_last_hour: 9,
  ip_accounts_24h: 6,
  text_similarity: 0.86,
  share_to_click_sec: 1.1,
  profile_completeness: 0.34,
  click_rate_per_min: 5.8,
  prior_flags: 2,
  has_avatar: false,
  action_type: 'share',
};

/* ---------------------------------------------------------- ask section */

function askResultHTML(res, policy) {
  const maxEv = Math.max(...res.asks.map((a) => a.expected_value), 0.01);
  const bars = res.asks.map((a) => {
    const best = Math.abs(a.ask - res.best_ask) < 0.005;
    const width = Math.max(3, (a.expected_value / maxEv) * 100);
    return `
      <div class="bar-row ${best ? 'best' : ''}">
        <span class="bar-label">${money(a.ask)}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${width.toFixed(1)}%"></div></div>
        <span class="bar-val">${money(a.expected_value, { cents: true })}
          <small>${(a.p_donate * 100).toFixed(1)}% · gift ${money(a.avg_gift)}</small></span>
      </div>`;
  }).join('');
  const rows = res.asks.map((a) => {
    const best = Math.abs(a.ask - res.best_ask) < 0.005;
    return `
      <tr class="${best ? 'best' : ''}">
        <td>${money(a.ask)}${best ? ' · AI pick' : ''}</td>
        <td class="num">${(a.p_donate * 100).toFixed(1)}%</td>
        <td class="num">${money(a.avg_gift, { cents: true })}</td>
        <td class="num">${money(a.expected_value, { cents: true })}</td>
        <td class="num">${money(a.expected_value * 1000)}</td>
      </tr>`;
  }).join('');
  return `
    <div class="result-headline">Best ask: <em>${money(res.best_ask)}</em> for ${esc(res.donor_name)} → ${esc(res.pet_name)}</div>
    <p class="result-sub">${esc(res.reason)} Channel: <b>${esc(CHANNEL_LABEL[res.channel] || res.channel)}</b>. At this ask: ${(res.best_p_donate * 100).toFixed(1)}% chance to give, average gift ${money(res.best_avg_gift, { cents: true })}, expected value ${money(res.best_expected_value, { cents: true })} per ask.</p>
    <div class="bars">${bars}</div>
    <div class="table-scroll">
      <table class="table">
        <thead><tr><th>Ask</th><th class="num">Chance to give</th><th class="num">Avg gift if they give</th><th class="num">Expected value</th><th class="num">Expected per 1,000 asks</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="callout info" style="margin-top:14px">
      ${icon('flask')}
      <div>On 1,699 held-out donors this policy earned <b>${money(policy.model_revenue_per_1000)}</b> per 1,000 asks versus <b>${money(policy.default_revenue_per_1000)}</b> from a flat RM 35 request — a <b>+${policy.lift_vs_default_pct}%</b> lift, and +${policy.lift_vs_best_fixed_pct}% over the best fixed ask (${money(policy.best_fixed_ask)}).</div>
    </div>`;
}

/* -------------------------------------------------------- shield section */

function shieldFieldsHTML(state) {
  return SHIELD_FIELDS.map((f) => `
    <div class="slider-row">
      <div class="sr-head">
        <label for="sh-${f.key}">${f.label}</label>
        <output id="sho-${f.key}" for="sh-${f.key}">${f.fmt(state[f.key])}</output>
      </div>
      <input type="range" id="sh-${f.key}" data-shield="${f.key}" min="${f.min}" max="${f.max}" step="${f.step}" value="${state[f.key]}">
    </div>`).join('');
}

function shieldResultHTML(res) {
  const risk = Number(res.risk_pct) || 0;
  const thrPct = Math.round(Number(res.threshold) * 100);
  const verified = Boolean(res.verified);
  const dash = (RING_C * Math.min(100, risk)) / 100;
  const color = verified ? '#1F4D3F' : '#EE6A4B';
  const signals = (res.signals || []).map((s) => `
    <div class="sig-item ${s.tone === 'warn' ? 'warn' : ''}">
      <span class="dot"></span>
      <div><b>${esc(s.label)}</b><span>${esc(s.detail)}</span></div>
    </div>`).join('');
  return `
    <div class="dial-wrap">
      <div class="dial" role="img" aria-label="Bot risk ${risk.toFixed(1)}%">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle class="ring-bg" cx="60" cy="60" r="50"></circle>
          <circle class="ring-fg" cx="60" cy="60" r="50" stroke="${color}" stroke-dasharray="${dash.toFixed(1)} ${RING_C.toFixed(1)}"></circle>
        </svg>
        <div class="dial-num"><div><b>${risk.toFixed(1)}%</b><small>bot risk</small></div></div>
      </div>
      <div class="verdict-box">
        <span class="pill ${verified ? 'pill-green' : 'pill-coral'}">${icon(verified ? 'check' : 'shield')} ${verified ? 'Verified — sponsor micro-gift released' : 'Blocked — no sponsor funds released'}</span>
        <div class="verdict-title">${verified ? 'This looks like a genuine supporter.' : 'This looks automated or abusive.'}</div>
        <p>Model probability ${risk.toFixed(1)}% against a cost-optimal threshold of ${thrPct}% (blocked at or above). FP costs RM 1.25, FN costs RM 3.00.</p>
      </div>
    </div>
    <div class="sig-list">${signals}</div>`;
}

/* ------------------------------------------------------------ economics */

function economicsHTML(models) {
  const eco = models.economics;
  const inp = eco.inputs;
  const lat = eco.model_latency_ms;
  const sessions = inp.active_users * inp.sessions_per_user;
  const msPerSession = inp.campaigns_scored_per_session * lat.donor_ask_policy_batch_of_5
    + inp.campaigns_scored_per_session * lat.fundability_single
    + inp.shield_events_per_session * lat.shield_single;
  const cpuHours = (sessions * msPerSession) / 3_600_000;
  const hostingRm = inp.hosting_usd_per_month * inp.usd_to_myr;
  const computeUsd = cpuHours * inp.cpu_hour_usd;
  const computeRm = computeUsd * inp.usd_to_myr;
  const totalRm = hostingRm + computeRm;
  const donorsN = (inp.active_users * inp.monthly_donor_conversion_pct) / 100;
  const gifts = donorsN * inp.avg_gift_rm;
  const tips = gifts * (inp.tip_opt_in_pct / 100) * (inp.tip_pct / 100);
  const sponsor = inp.active_users * inp.sponsor_micro_per_user_rm;
  const raised = gifts + tips + sponsor;
  const share = (totalRm / raised) * 100;
  const caps = eco.demo_caps;
  const sizes = eco.sizes_kb;

  return `
    <div class="econ-tiles">
      <div class="econ-tile hi">
        <span>Monthly running cost</span>
        <b>${money(totalRm, { cents: true })}</b>
        <small>For 1,000 active users · hosting + inference · about ${money(share, { cents: true })} per RM 100 raised</small>
      </div>
      <div class="econ-tile">
        <span>Expected funds raised / month</span>
        <b>${money(raised)}</b>
        <small>Gifts, optional tips and sponsor micro-gifts across the same 1,000 users</small>
      </div>
      <div class="econ-tile">
        <span>Cost as share of funds raised</span>
        <b>${share.toFixed(2)}%</b>
        <small>${Math.round(1 / (share / 100))}× return on every ringgit of running cost</small>
      </div>
      <div class="econ-tile">
        <span>Total model size</span>
        <b>${Number(sizes.total_models_kb).toFixed(1)} KB</b>
        <small>Three pickled scikit-learn pipelines loaded once into memory</small>
      </div>
    </div>

    <div class="econ-grid">
      <div class="card card-pad">
        <div class="card-head"><h2 class="card-title">Cost side · per month</h2><p class="card-sub">${inp.active_users.toLocaleString('en-MY')} users × ${inp.sessions_per_user} sessions × ${(msPerSession).toFixed(1)} ms of model time</p></div>
        <div class="econ-list">
          <div class="econ-row"><span>Hosting — 1 small VPS or free-tier container ($${inp.hosting_usd_per_month.toFixed(2)} × ${inp.usd_to_myr})</span><span>${money(hostingRm, { cents: true })}</span></div>
          <div class="econ-row"><span>Model inference — ${cpuHours.toFixed(3)} CPU-hours × $${inp.cpu_hour_usd.toFixed(2)}/h (${sessions.toLocaleString('en-MY')} sessions × ${msPerSession.toFixed(1)} ms)</span><span>${money(computeRm, { cents: true })}</span></div>
          <div class="econ-row"><span>Paid LLM or third-party AI API calls</span><span>${money(0, { cents: true })}</span></div>
          <div class="econ-row"><span>Payment gateway fees (~1.5–2.8%)</span><span>pass-through, excluded</span></div>
          <div class="econ-row total"><span>Total hosting + inference</span><span>${money(totalRm, { cents: true })}</span></div>
        </div>
      </div>

      <div class="card card-pad">
        <div class="card-head"><h2 class="card-title">Funds raised · per month</h2><p class="card-sub">Conservative assumptions, clearly labelled in the cost model.</p></div>
        <div class="econ-list">
          <div class="econ-row"><span>Gifts — ${donorsN.toFixed(0)} donors (${inp.monthly_donor_conversion_pct}% of users) × ${money(inp.avg_gift_rm)}</span><span>${money(gifts, { cents: true })}</span></div>
          <div class="econ-row"><span>Optional tips — ${inp.tip_opt_in_pct}% opt in × ${inp.tip_pct}% of gifts</span><span>${money(tips, { cents: true })}</span></div>
          <div class="econ-row"><span>Sponsor micro-gifts — ${inp.active_users.toLocaleString('en-MY')} × ${money(inp.sponsor_micro_per_user_rm, { cents: true })}</span><span>${money(sponsor, { cents: true })}</span></div>
          <div class="econ-row total"><span>Expected funds raised</span><span>${money(raised, { cents: true })}</span></div>
        </div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top:20px">
      <div class="card-head row-between">
        <div>
          <h2 class="card-title">The ratio that matters</h2>
          <p class="card-sub">A RM 22 bill against thousands in rescue funding. Bars are drawn to scale.</p>
        </div>
        <span class="pill pill-green">${icon('trend-up')} ${share.toFixed(2)}% cost ratio</span>
      </div>
      <div class="compare-bars">
        <div class="cmp-row"><span>Monthly running cost</span><div class="cmp-track"><div class="cmp-fill cost" style="width:${Math.max(0.6, share).toFixed(2)}%"></div></div><b>${money(totalRm, { cents: true })}</b></div>
        <div class="cmp-row"><span>Expected funds raised</span><div class="cmp-track"><div class="cmp-fill" style="width:100%"></div></div><b>${money(raised)}</b></div>
      </div>
      <div class="callout info" style="margin-top:16px">
        ${icon('info')}
        <div><b>What is not included:</b> ${esc(inp.gateway_fee_pct_note)} Paid LLM or API costs are zero by design: copy is template-composed and every score comes from the three bundled scikit-learn models.</div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top:20px">
      <div class="card-head"><h2 class="card-title">Demo guardrails · rate limits &amp; caps</h2><p class="card-sub">A public demo must not be able to run up a bill or be flooded.</p></div>
      <div class="guard-grid">
        <div class="guard"><b>${caps.paid_api_calls}</b>paid LLM or API calls in the whole product</div>
        <div class="guard"><b>${caps.rate_limit_donate_per_min}/min</b>donation requests per IP (sliding window)</div>
        <div class="guard"><b>${caps.rate_limit_campaign_create_per_hour}/hr</b>campaign launches per IP</div>
        <div class="guard"><b>${money(caps.max_demo_donation_rm)}</b>maximum simulated gift per checkout</div>
        <div class="guard"><b>${caps.max_photo_upload_mb} MB</b>maximum photo upload; re-encoded to 1200×900</div>
        <div class="guard"><b>1 / day</b>counted sponsor action per mission, enforced server-side</div>
      </div>
    </div>`;
}

/* ------------------------------------------------------------------ view */

export async function renderLab(root, ctx) {
  const [models, donorData, campData] = await Promise.all([
    apiGet('/api/models'),
    apiGet('/api/donors'),
    apiGet('/api/campaigns'),
  ]);
  const donors = donorData.donors || [];
  const campaigns = campData.campaigns || [];
  const policy = models.donor_model.policy;
  const shieldState = { ...SHIELD_DEFAULTS };

  const defaultDonor = donors.some((d) => d.id === ctx.donorId) ? ctx.donorId : (donors[0] && donors[0].id) || 'aisyah';
  const defaultCampaign = (campaigns.find((c) => c.id === 'nala') || campaigns[0] || {}).id || '';

  root.innerHTML = `
    <div class="page-head">
      <div class="wrap">
        <span class="eyebrow">${icon('flask')} AI Lab &amp; Costs</span>
        <h1>Try the models. Check the maths.</h1>
        <p class="lead">Three live tools that call the same endpoints the product uses, plus the unit economics behind the “free for rescues” promise. Nothing here is a screenshot — every number is computed on request.</p>
      </div>
    </div>

    <section class="section-tight">
      <div class="wrap stack" style="gap:26px">

        <div class="card card-pad" id="ask-panel">
          <div class="card-head">
            <span class="eyebrow">Tool 01</span>
            <h2 class="card-title" style="font-size:1.55rem;margin-top:4px">Ask Optimizer</h2>
            <p class="card-sub">Pick a supporter and a campaign. The two-part model scores every rung of the ask ladder and returns the expected value of each — the same lookup that powers “AI pick” on every campaign card.</p>
          </div>
          <div class="lab-grid">
            <div class="card" style="padding:18px;background:var(--cream);border-radius:20px;box-shadow:none">
              <div class="lab-controls">
                <div class="field">
                  <label for="ask-donor">Supporter</label>
                  <select class="select-input" id="ask-donor">
                    ${donors.map((d) => `<option value="${esc(d.id)}" ${d.id === defaultDonor ? 'selected' : ''}>${esc(d.name)} — ${esc(d.label)}</option>`).join('')}
                  </select>
                </div>
                <div class="field">
                  <label for="ask-campaign">Campaign</label>
                  <select class="select-input" id="ask-campaign">
                    ${campaigns.map((c) => `<option value="${esc(c.id)}" ${c.id === defaultCampaign ? 'selected' : ''}>${esc(c.pet_name)} — ${esc(c.condition_label)} · ${money(c.goal_amount)} goal</option>`).join('')}
                  </select>
                </div>
                <div class="field">
                  <label for="ask-channel">Channel</label>
                  <select class="select-input" id="ask-channel">
                    <option value="">Auto — match the supporter’s preference</option>
                    <option value="whatsapp">WhatsApp</option>
                    <option value="email">Email</option>
                    <option value="in_app">In-app</option>
                  </select>
                </div>
                <p class="small muted" style="line-height:1.55;font-weight:600">Supporter profiles are synthetic demo records. In production the same features come from PetFinder.my’s anonymised donor and campaign logs.</p>
              </div>
            </div>
            <div class="lab-results" id="ask-result" aria-live="polite">
              <div class="loading"><span class="spinner"></span> Scoring the ask ladder…</div>
            </div>
          </div>
        </div>

        <div class="card card-pad" id="shield-panel">
          <div class="card-head">
            <span class="eyebrow">Tool 02</span>
            <h2 class="card-title" style="font-size:1.55rem;margin-top:4px">Trust Shield playground</h2>
            <p class="card-sub">Move the sliders to describe one community engagement event. The calibrated gradient-boosting model returns a bot-risk score, a verdict and the signals behind it.</p>
          </div>
          <div class="lab-grid">
            <div class="card" style="padding:18px;background:var(--cream);border-radius:20px;box-shadow:none">
              <div class="preset-row" style="margin-bottom:14px">
                <button type="button" class="btn btn-ghost btn-sm" data-preset="genuine">${icon('paw')} Load a genuine supporter</button>
                <button type="button" class="btn btn-ghost btn-sm" data-preset="bot">${icon('zap')} Load a bot pattern</button>
              </div>
              <div class="slider-list" id="shield-fields">${shieldFieldsHTML(shieldState)}</div>
              <div class="field-row" style="margin-top:14px">
                <div class="field">
                  <label for="sh-action_type">Action</label>
                  <select class="select-input" id="sh-action_type">
                    ${Object.entries(ACTION_LABEL).map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
                  </select>
                </div>
                <div class="field" style="justify-content:flex-end;padding-bottom:6px">
                  <label class="toggle">
                    <input type="checkbox" id="sh-has_avatar" checked>
                    <span class="toggle-track"></span><span>Has a profile photo</span>
                  </label>
                </div>
              </div>
            </div>
            <div class="lab-results">
              <div id="shield-result" aria-live="polite">
                <div class="loading"><span class="spinner"></span> Asking the Trust Shield…</div>
              </div>
              <div class="card card-pad" style="margin-top:16px;background:var(--cream);box-shadow:none">
                <h3 class="card-title" style="font-size:1.05rem">Rules of thumb the model has learned</h3>
                <div class="econ-list" style="margin-top:8px">
                  <div class="econ-row"><span>Natural cadence</span><span>1 action / hour · 1 device · 1 account per IP</span></div>
                  <div class="econ-row"><span>Copy-paste wording</span><span>above ~65% similarity is a red flag</span></div>
                  <div class="econ-row"><span>Burst + new account</span><span>5+ actions in an hour on an account under 45 days old</span></div>
                  <div class="econ-row"><span>Shared network</span><span>3+ accounts on one IP with near-identical text</span></div>
                  <div class="econ-row total"><span>Decision rule</span><span>blocked when risk ≥ 10%</span></div>
                </div>
                <p class="small muted" style="margin-top:10px;line-height:1.55">Scores are produced live by the calibrated model; the bars are not rules hard-coded in the UI. The threshold of ${Math.round(Number(models.bot_model.operating_threshold) * 100)}% comes from a cost sweep on a validation fold (FP RM 1.25 vs FN RM 3.00).</p>
              </div>
            </div>
          </div>
        </div>

        <div class="card card-pad" id="econ-panel">
          <div class="card-head">
            <span class="eyebrow">Tool 03</span>
            <h2 class="card-title" style="font-size:1.55rem;margin-top:4px">Unit economics at 1,000 active users</h2>
            <p class="card-sub">Live from the cost model the API exposes at <span class="mono-code">/api/models</span>, using measured model latency and artefact sizes.</p>
          </div>
          ${economicsHTML(models)}
        </div>

        <div>
          <div class="section-head">
            <span class="eyebrow">${icon('coins')} Who pays, what is simulated</span>
            <h2 class="section-title">No hidden line items</h2>
          </div>
          <div class="revenue-tiles">
            <div class="rev-tile">
              <div class="ti-ic">${icon('heart')}</div>
              <h3>Supporters — gifts, 100% to the rescue</h3>
              <p>A donor pays the gift amount plus an optional tip. The gift and any 1:1 match are allocated to the rescue and written to the public ledger; PawPulse takes no commission.</p>
              <small>Production: FPX, Touch 'n Go, GrabPay or card. Demo: simulated checkout.</small>
            </div>
            <div class="rev-tile">
              <div class="ti-ic">${icon('sparkles')}</div>
              <h3>Sponsors — match pools &amp; micro-gifts</h3>
              <p>Local brands pledge a match pool (RM 5,000 seeded in the demo, RM 0.50–RM 2.50 per verified action). Sponsors pay for visibility with animal lovers; rescues receive the money.</p>
              <small>Demo: pool and rewards are simulated and labelled in the UI.</small>
            </div>
            <div class="rev-tile">
              <div class="ti-ic">${icon('wallet')}</div>
              <h3>Donors, optionally — platform tips</h3>
              <p>At checkout a donor can add 0%, 5% or 10% to keep PawPulse free for rescues. At 30% opt-in and 5% average, tips alone cover hosting many times over.</p>
              <small>Production: receipted as a separate platform fee, never taken from the gift.</small>
            </div>
          </div>
        </div>

      </div>
    </section>`;

  /* ------------------------------------------------------ ask optimizer */

  const askDonor = root.querySelector('#ask-donor');
  const askCampaign = root.querySelector('#ask-campaign');
  const askChannel = root.querySelector('#ask-channel');
  const askResult = root.querySelector('#ask-result');
  let askSeq = 0;

  async function runAsk() {
    const seq = ++askSeq;
    askResult.innerHTML = `<div class="loading"><span class="spinner"></span> Scoring the ask ladder…</div>`;
    try {
      const res = await apiPost('/api/ai/ask-policy', {
        donor_id: askDonor.value,
        campaign_id: askCampaign.value,
        channel: askChannel.value || null,
      });
      if (seq !== askSeq || !ctx.isCurrent()) return;
      askResult.innerHTML = askResultHTML(res, policy);
    } catch (err) {
      if (seq !== askSeq || !ctx.isCurrent()) return;
      askResult.innerHTML = `<div class="callout warn">${icon('info')}<div><b>Could not score that pair.</b> ${esc(err.message || '')}</div></div>`;
    }
  }
  [askDonor, askCampaign, askChannel].forEach((el) => el.addEventListener('change', runAsk));

  /* ----------------------------------------------------- shield playground */

  const shieldResult = root.querySelector('#shield-result');
  let shieldSeq = 0;

  function shieldPayload() {
    return {
      account_age_days: Number(shieldState.account_age_days),
      events_last_hour: Number(shieldState.events_last_hour),
      unique_devices_24h: 1,
      ip_accounts_24h: Number(shieldState.ip_accounts_24h),
      click_rate_per_min: Number(shieldState.click_rate_per_min),
      text_similarity: Number(shieldState.text_similarity),
      profile_completeness: Number(shieldState.profile_completeness),
      has_avatar: Boolean(shieldState.has_avatar),
      follower_count: 120,
      share_to_click_sec: Number(shieldState.share_to_click_sec),
      prior_flags: Number(shieldState.prior_flags),
      hour_of_day: 20,
      action_type: shieldState.action_type,
    };
  }

  async function runShield() {
    const seq = ++shieldSeq;
    try {
      const res = await apiPost('/api/ai/bot-check', shieldPayload());
      if (seq !== shieldSeq || !ctx.isCurrent()) return;
      shieldResult.innerHTML = shieldResultHTML(res);
    } catch (err) {
      if (seq !== shieldSeq || !ctx.isCurrent()) return;
      shieldResult.innerHTML = `<div class="callout warn">${icon('info')}<div><b>The shield did not answer.</b> ${esc(err.message || '')}</div></div>`;
    }
  }
  const runShieldSoon = ctx.debounce(runShield, 170);

  function syncShieldInputs() {
    SHIELD_FIELDS.forEach((f) => {
      const input = root.querySelector(`#sh-${f.key}`);
      const out = root.querySelector(`#sho-${f.key}`);
      if (input) input.value = shieldState[f.key];
      if (out) out.textContent = f.fmt(shieldState[f.key]);
    });
    const avatar = root.querySelector('#sh-has_avatar');
    if (avatar) avatar.checked = Boolean(shieldState.has_avatar);
    const action = root.querySelector('#sh-action_type');
    if (action) action.value = shieldState.action_type;
  }

  root.querySelector('#shield-fields')?.addEventListener('input', (ev) => {
    const key = ev.target.dataset && ev.target.dataset.shield;
    if (!key) return;
    shieldState[key] = Number(ev.target.value);
    const field = SHIELD_FIELDS.find((f) => f.key === key);
    const out = root.querySelector(`#sho-${key}`);
    if (field && out) out.textContent = field.fmt(shieldState[key]);
    runShieldSoon();
  });

  root.querySelector('#sh-action_type')?.addEventListener('change', (ev) => {
    shieldState.action_type = ev.target.value;
    runShieldSoon();
  });
  root.querySelector('#sh-has_avatar')?.addEventListener('change', (ev) => {
    shieldState.has_avatar = ev.target.checked;
    runShieldSoon();
  });
  root.querySelectorAll('[data-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      Object.assign(shieldState, btn.dataset.preset === 'bot' ? SHIELD_BOT : SHIELD_DEFAULTS);
      syncShieldInputs();
      runShield();
      toast(btn.dataset.preset === 'bot' ? 'Loaded a synthetic bot pattern.' : 'Loaded a genuine supporter pattern.', 'info', 2400);
    });
  });

  /* ------------------------------------------------------------- initial */

  await Promise.all([runAsk(), runShield()]);
}
