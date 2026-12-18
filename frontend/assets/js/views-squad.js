/* PawSquad: sponsored micro-missions with the Trust Shield and a live bot-raid demo. */

import {
  apiGet, apiPost, avatar, esc, icon, money, toast,
} from './api.js';

const ACTION_SHORT = { share: 'Share story', vote: 'Vote', invite: 'Invite', fundraiser: 'Fundraiser' };

function actionIcon(name) {
  if (name === 'share') return 'share';
  if (name === 'vote') return 'heart';
  if (name === 'invite') return 'users';
  return 'megaphone';
}

/* ------------------------------------------------------------- fragments */

function statsHTML(stats) {
  return `
    <div class="stat-card">
      <div class="stat-top"><span class="stat-label">Verified actions</span><span class="stat-ic">${icon('check')}</span></div>
      <div class="stat-value" id="stat-verified">${Number(stats.verified_actions).toLocaleString('en-MY')}</div>
      <div class="stat-sub">Counted by the Trust Shield across the demo</div>
    </div>
    <div class="stat-card">
      <div class="stat-top"><span class="stat-label">Sponsor micro-gifts</span><span class="stat-ic amber">${icon('coins')}</span></div>
      <div class="stat-value" id="stat-sponsored">${money(stats.sponsor_contributed_rm, { cents: true })}</div>
      <div class="stat-sub">Paid to rescues for verified community actions</div>
    </div>
    <div class="stat-card">
      <div class="stat-top"><span class="stat-label">Blocked by the shield</span><span class="stat-ic coral">${icon('shield')}</span></div>
      <div class="stat-value" id="stat-blocked">${Number(stats.blocked_events).toLocaleString('en-MY')}</div>
      <div class="stat-sub">Suspected bot or abusive events that released no funds</div>
    </div>
    <div class="stat-card">
      <div class="stat-top"><span class="stat-label">Bots stopped</span><span class="stat-ic">${icon('trend-up')}</span></div>
      <div class="stat-value">${Number(stats.shield_blocked_pct).toFixed(1)}<small>%</small></div>
      <div class="stat-sub">At the operating threshold, with only 0.88% of genuine supporters blocked</div>
    </div>`;
}

function missionHTML(m, actions) {
  const progress = Math.min(100, Math.round((m.progress_pct || 0) * 100));
  return `
  <article class="mission card" data-id="${esc(m.id)}">
    <div class="mission-media">
      <img loading="lazy" src="${esc(m.photo_url)}" alt="${esc(m.pet_name)}" onerror="this.onerror=null;this.src='/assets/pet-placeholder.svg'">
      <div class="badges">
        <span class="pill pill-ink">${esc(m.condition_label)}</span>
        <span class="pill pill-glass">${icon('clock')} ${m.days_left} days left</span>
      </div>
    </div>
    <div class="mission-body">
      <div class="mission-title">
        <h3>${esc(m.pet_name)}</h3>
        <span>${esc(m.city)} · ${esc(m.rescue_name)}</span>
      </div>
      <div class="mission-prog">
        <div class="progress coral"><i class="mission-bar" style="width:${progress}%"></i></div>
        <span class="mission-pct">${progress}%</span>
        <span class="mission-remain" style="font-weight:600;color:var(--muted)">${money(m.remaining)} to go</span>
      </div>
      <p class="mission-meta">${esc(m.age_label)} · ${esc(m.gender)} · ${esc(m.species_label)} — ${money(m.raised_amount)} raised of ${money(m.goal_amount)}</p>
      ${m.rec ? `<div class="mission-why"><b>Why this mission for you:</b> ${esc(m.rec.reason)}</div>` : ''}
      <div class="mission-actions">
        ${actions.map((a) => {
          const done = Boolean(m.done_today && m.done_today[a.key]);
          return `<button type="button" class="act-btn ${done ? 'done' : ''}" data-action="${esc(a.key)}" data-campaign="${esc(m.id)}" ${done ? 'disabled' : ''}>
            <span class="act-ic">${icon(done ? 'check' : actionIcon(a.key))}</span>
            <span class="act-text"><b>${esc(a.label)}</b><span>Sponsored by ${esc(m.sponsors?.[a.key] || a.sponsor)}</span></span>
            <span class="act-reward">${done ? 'Counted' : `+${money(a.reward, { cents: true })}`}</span>
          </button>`;
        }).join('')}
      </div>
      <div data-result="${esc(m.id)}"></div>
    </div>
  </article>`;
}

function resultHTML(res) {
  const ok = Boolean(res.verified);
  const thresholdPct = Math.round(Number(res.threshold) * 100);
  return `
    <div class="shield-result ${ok ? 'ok' : 'block'}">
      <div class="shield-result-head">
        <b>${ok ? 'Verified by Trust Shield' : 'Blocked by Trust Shield'}</b>
        <span class="risk-pill">risk ${Number(res.risk_pct).toFixed(1)}% · blocked at ≥ ${thresholdPct}%</span>
      </div>
      <p>${esc(res.message)}</p>
      <div class="signal-chips">
        ${(res.signals || []).map((s) => `<span class="sig ${s.tone === 'warn' ? 'warn' : 'ok'}">${esc(s.label)} · ${esc(s.detail)}</span>`).join('')}
      </div>
    </div>`;
}

function swarmIdle() {
  return `<div class="swarm-empty">Press <b>Simulate a mixed burst</b> to send 6 bot patterns and 4 genuine supporters through the live model.</div>`;
}

function swarmHTML(res) {
  const s = res.summary;
  const rows = res.events.map((e, i) => {
    const passed = Boolean(e.verified);
    const isBot = e.injected_pattern === 'bot';
    return `
      <div class="swarm-event ${passed ? 'passed' : 'blocked'}" style="--d:${i}">
        <span class="swarm-ic">${icon(isBot ? 'zap' : 'paw')}</span>
        <div class="swarm-who">
          <b>${esc(e.label)}</b>
          <span>${esc(ACTION_SHORT[e.action_type] || e.action_type)} · ${isBot ? 'injected bot pattern' : 'genuine supporter'}</span>
        </div>
        <div class="swarm-risk">
          <div class="bar"><i style="width:${Math.max(4, Math.min(100, Number(e.risk_pct)))}%"></i></div>
          <span>${Number(e.risk_pct).toFixed(1)}% risk</span>
        </div>
        <span class="swarm-decision pill ${passed ? 'pill-green' : 'pill-coral'}">${passed ? `Verified +${money(e.sponsor_amount, { cents: true })}` : 'Blocked'}</span>
      </div>`;
  }).join('');
  return `
    <div class="swarm-summary">
      <div class="mini-stat coral"><span>Bot patterns stopped</span><b>${s.bot_patterns_stopped} / 6</b></div>
      <div class="mini-stat green"><span>Genuine supporters passed</span><b>${s.genuine_supporters_passed} / 4</b></div>
      <div class="mini-stat coral"><span>Sponsor funds protected</span><b>${money(s.protected_rm, { cents: true })}</b></div>
      <div class="mini-stat green"><span>Micro-gifts released to ${esc(res.pet_name)}</span><b>${money(s.released_rm, { cents: true })}</b></div>
    </div>
    <div class="swarm-grid">${rows}</div>
    <p class="small muted" style="margin-top:14px;line-height:1.55">${s.blocked} of ${s.total} events were blocked before any sponsor money moved. The 4 genuine events were re-scored with fresh timing noise so the demo is repeatable; verified micro-gifts are written to ${esc(res.pet_name)}’s ledger and raise the campaign total above.</p>`;
}

function fairnessHTML() {
  const items = [
    ['shield', 'Verified-only payouts', 'Every share, vote or invite is scored by the Trust Shield before a sponsor micro-gift is released. Blocked actions earn nothing and never touch the ledger.'],
    ['clock', 'One counted action per mission per day', 'A server-side per-day cap keeps the sponsor pool fair and stops refresh loops. Idempotency keys and sliding-window rate limits back it up.'],
    ['target', 'Tuned to the cost of mistakes', 'The operating threshold minimises ringgit: a false positive costs RM 1.25 (lost match + friction), a false negative costs RM 3.00 (a bot draining the pool).'],
  ];
  return items.map(([ic, title, text]) => `
    <div class="fair-item">
      <div class="fi-ic">${icon(ic)}</div>
      <h3>${title}</h3>
      <p>${text}</p>
    </div>`).join('');
}

/* ------------------------------------------------------------------ view */

export async function renderSquad(root, ctx) {
  const [ov, campData] = await Promise.all([
    apiGet(`/api/pawsquad/overview?donor_id=${encodeURIComponent(ctx.donorId)}`),
    apiGet('/api/campaigns'),
  ]);
  const campaigns = campData.campaigns || [];
  const donor = ov.donor;
  const actionLabels = Object.fromEntries((ov.actions || []).map((a) => [a.key, a.label]));
  const swimmer = campaigns.find((c) => c.id === 'pumpkin' && !c.fully_funded)
    || campaigns.find((c) => !c.fully_funded)
    || campaigns[0];

  root.innerHTML = `
    <div class="page-head">
      <div class="wrap">
        <div class="head-row">
          <div style="flex:1 1 560px;min-width:0">
            <span class="eyebrow">${icon('users')} PawSquad</span>
            <h1>Two minutes of support. Real ringgit for pets.</h1>
            <p class="lead">Share a story, vote for this week’s bravest smile or invite a friend — sponsors pay a micro-gift for every verified action. The Trust Shield makes sure bots never drain the pool.</p>
          </div>
          <div class="card" style="padding:12px 14px;display:flex;align-items:center;gap:10px;width:340px;max-width:100%;flex-shrink:0">
            ${avatar(donor.name, donor.id, 'lg')}
            <div style="min-width:0">
              <b style="display:block;font-size:.9rem;color:var(--green-deep)">Playing as ${esc(donor.name)}</b>
              <span class="small muted" style="font-weight:600">${esc(donor.label)} · ${esc(donor.city)}</span>
            </div>
            <button class="btn btn-ghost btn-sm" type="button" data-switch-donor>${icon('refresh')} Switch</button>
          </div>
        </div>
      </div>
    </div>

    <section class="section-tight">
      <div class="wrap">
        <div class="stats-grid" id="squad-stats">${statsHTML(ov.stats)}</div>

        <div class="section-head" style="margin-top:38px">
          <span class="eyebrow">${icon('zap')} Today’s missions</span>
          <h2 class="section-title">Small actions, sponsored by local brands</h2>
          <p class="section-sub">Missions are the three open campaigns that fit you best. Each verified action releases a fixed micro-gift from the sponsor named on the button — capped at one per mission per day.</p>
        </div>
        <div class="mission-grid" id="mission-grid">
          ${ov.missions.map((m) => missionHTML(m, ov.actions)).join('')}
        </div>
        ${ov.missions.length === 0 ? `<div class="empty"><b>All campaigns are fully funded</b>Check back soon — new pets arrive every week.</div>` : ''}
      </div>
    </section>

    <section class="section" style="padding-top:12px">
      <div class="wrap">
        <div class="swarm-panel card" id="swarm-panel">
          <div class="row-between wrap-row">
            <div style="max-width:760px">
              <span class="eyebrow">${icon('flask')} Live demo</span>
              <h2 class="card-title" style="font-size:1.6rem;margin-top:6px">Watch the Trust Shield clear a bot raid in real time</h2>
              <p class="card-sub" style="font-size:.92rem">Six synthetic bot patterns — burst cadence, shared networks, copy-paste wording, brand-new accounts, superhuman timing and prior flags — arrive alongside four genuine supporters. The shield scores each event in milliseconds. Genuine micro-gifts really land in the campaign ledger.</p>
            </div>
          </div>
          <div class="swarm-controls">
            <label class="sr-only" for="swarm-campaign">Choose a campaign for the simulation</label>
            <select class="select" id="swarm-campaign">
              ${campaigns.map((c) => `<option value="${esc(c.id)}" ${swimmer && c.id === swimmer.id ? 'selected' : ''}>${esc(c.pet_name)} · ${esc(c.city)} · ${money(c.remaining)} to go</option>`).join('')}
            </select>
            <button class="btn btn-green" id="swarm-btn" type="button">${icon('shield')} Simulate a mixed burst</button>
            <span class="small muted" id="swarm-hint">10 events · scored one by one · about 24 ms per event</span>
          </div>
          <div id="swarm-output" aria-live="polite">${swarmIdle()}</div>
        </div>

        <div class="section-head" style="margin-top:40px">
          <span class="eyebrow">${icon('lock')} Keeping the sponsor pool fair</span>
          <h2 class="section-title">Generous by design. Hard to game by default.</h2>
        </div>
        <div class="fairness">${fairnessHTML()}</div>
      </div>
    </section>`;

  root.querySelector('[data-switch-donor]')?.addEventListener('click', () => ctx.openDonorMenu());

  /* ------------------------------------------------------- stats refresh */

  async function refreshStats() {
    try {
      const fresh = await apiGet(`/api/pawsquad/overview?donor_id=${encodeURIComponent(ctx.donorId)}`);
      if (!ctx.isCurrent()) return;
      const v = root.querySelector('#stat-verified');
      const s = root.querySelector('#stat-sponsored');
      const b = root.querySelector('#stat-blocked');
      if (v) v.textContent = Number(fresh.stats.verified_actions).toLocaleString('en-MY');
      if (s) s.textContent = money(fresh.stats.sponsor_contributed_rm, { cents: true });
      if (b) b.textContent = Number(fresh.stats.blocked_events).toLocaleString('en-MY');
    } catch (err) { /* stats are non-critical */ }
  }

  function updateMission(campaignId, updated) {
    if (!updated) return;
    const el = root.querySelector(`.mission[data-id="${CSS.escape(campaignId)}"]`);
    if (!el) return;
    const progress = Math.min(100, Math.round((updated.progress_pct || 0) * 100));
    const bar = el.querySelector('.mission-bar');
    const pctEl = el.querySelector('.mission-pct');
    const remainEl = el.querySelector('.mission-remain');
    if (bar) bar.style.width = `${progress}%`;
    if (pctEl) pctEl.textContent = `${progress}%`;
    if (remainEl) remainEl.textContent = updated.fully_funded ? 'Fully funded' : `${money(updated.remaining)} to go`;
    const meta = el.querySelector('.mission-meta');
    if (meta) meta.textContent = `${updated.age_label} · ${updated.gender} · ${updated.species_label} — ${money(updated.raised_amount)} raised of ${money(updated.goal_amount)}`;
  }

  /* -------------------------------------------------------------- actions */

  root.querySelector('#mission-grid')?.addEventListener('click', async (ev) => {
    const btn = ev.target.closest('.act-btn');
    if (!btn || btn.disabled) return;
    const campaignId = btn.dataset.campaign;
    const action = btn.dataset.action;
    const resultEl = root.querySelector(`[data-result="${CSS.escape(campaignId)}"]`);
    const label = actionLabels[action] || ACTION_SHORT[action] || action;
    const original = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span><span class="act-text"><b>Checking with Trust Shield…</b><span>Scoring cadence, network and wording</span></span>`;
    try {
      const res = await apiPost('/api/engagement', {
        donor_id: ctx.donorId, campaign_id: campaignId, action_type: action,
      });
      if (!ctx.isCurrent()) return;
      btn.classList.add('done');
      btn.innerHTML = `<span class="act-ic">${icon(res.verified ? 'check' : 'shield')}</span>
        <span class="act-text"><b>${esc(label)}</b><span>${res.verified ? 'Verified · counted today' : 'Blocked · not counted'}</span></span>
        <span class="act-reward">${res.verified ? 'Counted' : 'Blocked'}</span>`;
      if (resultEl) resultEl.innerHTML = resultHTML(res);
      if (res.verified) {
        updateMission(campaignId, res.campaign);
        refreshStats();
        toast(res.message, 'ok');
      } else {
        toast(res.message, 'info');
      }
    } catch (err) {
      if (!ctx.isCurrent()) return;
      if (err.status === 409) {
        btn.classList.add('done');
        btn.innerHTML = `<span class="act-ic">${icon('check')}</span>
          <span class="act-text"><b>${esc(label)}</b><span>Already verified today</span></span>
          <span class="act-reward">Counted</span>`;
        if (resultEl) {
          resultEl.innerHTML = `<div class="shield-result"><div class="shield-result-head"><b>Already counted today</b></div><p>${esc(err.message)}</p></div>`;
        }
        toast(err.message, 'info', 5600);
      } else {
        btn.disabled = false;
        btn.innerHTML = original;
        toast(err.message || 'The action could not be recorded.', 'err');
      }
    }
  });

  /* ---------------------------------------------------------- swarm demo */

  const swarmBtn = root.querySelector('#swarm-btn');
  const swarmOut = root.querySelector('#swarm-output');
  swarmBtn?.addEventListener('click', async () => {
    const select = root.querySelector('#swarm-campaign');
    swarmBtn.disabled = true;
    swarmBtn.innerHTML = `<span class="spinner light"></span> Scoring 10 events…`;
    swarmOut.innerHTML = `<div class="swarm-empty">The Trust Shield is reading cadence, network, wording and timing signals…</div>`;
    try {
      const res = await apiPost('/api/engagement/simulate-swarm', { campaign_id: select.value });
      if (!ctx.isCurrent()) return;
      swarmOut.innerHTML = swarmHTML(res);
      refreshStats();
      toast(`Shield stopped ${res.summary.bot_patterns_stopped} bot patterns and protected ${money(res.summary.protected_rm, { cents: true })} of sponsor funds.`, 'ok', 5000);
    } catch (err) {
      if (!ctx.isCurrent()) return;
      swarmOut.innerHTML = `<div class="swarm-empty">${esc(err.message || 'The simulation failed. Please try again.')}</div>`;
      toast(err.message || 'The simulation failed.', 'err');
    } finally {
      if (ctx.isCurrent()) {
        swarmBtn.disabled = false;
        swarmBtn.innerHTML = `${icon('shield')} Simulate a mixed burst`;
      }
    }
  });
}
