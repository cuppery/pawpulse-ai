/* Rescue Studio: KPIs, AI priority queue, donor insights, activity, shield snapshot. */

import {
  apiGet, avatar, esc, icon, money, timeAgo,
} from './api.js';

const ACTION_CLASS = {
  'Boost now': 'act-boost',
  'Final push': 'act-final',
  'Split goal / rework': 'act-rework',
  'Nurture': 'act-nurture',
  'Thank & close': 'act-close',
};

const CHANNEL_LABEL = { whatsapp: 'WhatsApp', email: 'Email', in_app: 'In-app' };

function kpiCard(label, value, sub, iconName, tone = '') {
  return `
    <div class="stat-card">
      <div class="stat-top"><span class="stat-label">${label}</span><span class="stat-ic ${tone}">${icon(iconName)}</span></div>
      <div class="stat-value">${value}</div>
      <div class="stat-sub">${sub}</div>
    </div>`;
}

function adviceChips(advice, milestone) {
  const chips = (advice || []).map((a) => {
    const lift = Number(a.impact_pp) > 0 ? `<em>+${Number(a.impact_pp).toFixed(1)}pp</em>` : '';
    return `<span class="advice-chip ${Number(a.impact_pp) > 0 ? '' : 'plain'}">${icon(a.icon || 'sparkles')} ${esc(a.title)} ${lift}</span>`;
  });
  if (milestone) {
    chips.push(`<span class="advice-chip plain">${icon('target')} Milestone goal ${money(milestone.goal)} · ${Math.round(milestone.probability * 100)}% likely</span>`);
  }
  return chips.length ? `<div class="triage-advice">${chips.join('')}</div>` : '';
}

function triageHTML(t, index) {
  const progress = Math.min(100, Math.round((t.progress_pct || 0) * 100));
  const actClass = ACTION_CLASS[t.recommended_action] || 'act-nurture';
  return `
  <div class="triage-item">
    <div class="triage-rank">${index + 1}</div>
    <img class="triage-thumb" loading="lazy" src="${esc(t.photo_url)}" alt="" onerror="this.onerror=null;this.src='/assets/pet-placeholder.svg'">
    <div class="triage-body">
      <div class="triage-top">
        <div class="triage-name">
          <b>${esc(t.pet_name)}</b>
          <span>${esc(t.urgency_label)} urgency · ${t.days_left} days left${t.match_active ? ' · 1:1 match' : ''}</span>
        </div>
        <div class="triage-actions">
          <span class="act-pill ${actClass}">${esc(t.recommended_action)}</span>
          <span class="prio-num">Priority ${t.priority}</span>
        </div>
      </div>
      <div class="triage-prog">
        <div class="progress ${t.fully_funded ? '' : t.urgency >= 4 ? 'coral' : ''}"><i style="width:${progress}%"></i></div>
        <b>${progress}%</b>
        <span>${t.fully_funded ? 'Goal reached' : `${money(t.remaining)} to go`}</span>
        <span style="margin-left:auto" class="pill ${t.fundability_pct >= 55 ? 'pill-green' : t.fundability_pct >= 35 ? 'pill-amber' : 'pill-coral'}">${Math.round(t.fundability_pct)}% fundable</span>
      </div>
      <div class="triage-coach"><b>AI coach:</b> ${esc(t.coach_message)}</div>
      ${adviceChips(t.advice, t.milestone)}
      <div style="margin-top:10px">
        <a class="link small" href="#/pet/${encodeURIComponent(t.id)}">Open ${esc(t.pet_name)}’s campaign ${icon('arrow-right')}</a>
      </div>
    </div>
  </div>`;
}

function insightRow(d, index) {
  return `
  <div class="insight-row ${index >= 6 ? 'extra' : ''}">
    ${avatar(d.name, d.donor_id)}
    <div class="insight-main">
      <b>${esc(d.name)}</b>
      <span>${esc(d.label)} · via ${esc(CHANNEL_LABEL[d.channel] || d.channel)}</span>
      <span class="insight-target">${icon('paw')} ${esc(d.top_campaign.pet_name)}</span>
    </div>
    <div class="insight-ask">
      <b>${money(d.best_ask)}</b>
      <span>${Number(d.p_donate_pct).toFixed(0)}% likely · EV ${money(d.expected_value)}</span>
    </div>
  </div>`;
}

function feedRow(a) {
  const ic = a.type === 'donation' ? 'heart' : a.type === 'engagement' ? 'check' : 'shield';
  const amount = Number(a.amount) > 0
    ? `<span class="feed-amt">+ ${money(a.amount, { cents: Number(a.amount) % 1 !== 0 })}</span>`
    : `<span class="feed-amt zero">—</span>`;
  return `
  <div class="feed-row">
    <span class="feed-dot ${esc(a.type)}">${icon(ic)}</span>
    <div class="feed-body">
      <b>${esc(a.who)}</b> <span>${esc(a.note)} · ${esc(a.pet_name)}</span>
      <small>${esc(timeAgo(a.created_at))}${a.is_seed ? ' · seed demo record' : ''}</small>
    </div>
    ${amount}
  </div>`;
}

function meterRow(label, pctValue, display) {
  const width = Math.max(0, Math.min(100, Number(pctValue)));
  return `
    <div class="meter-row">
      <span>${label}</span>
      <div class="progress sm"><i style="width:${width}%"></i></div>
      <span>${display}</span>
    </div>`;
}

export async function renderStudio(root, ctx) {
  const data = await apiGet('/api/studio/overview');
  const k = data.kpis;
  const sh = data.shield;
  const totalCampaigns = k.active_campaigns + k.funded_campaigns;

  root.innerHTML = `
    <div class="page-head">
      <div class="wrap">
        <div class="head-row">
          <div>
            <span class="eyebrow">${icon('home')} Rescue Studio</span>
            <h1>Your Monday-morning co-pilot.</h1>
            <p class="lead">What to boost, who to ask, how much to request and what to fix — ranked from live campaign data and three small models. No dashboards to configure, no analyst required.</p>
          </div>
          <div class="row wrap-row">
            <button class="btn btn-ghost" type="button" data-refresh>${icon('refresh')} Refresh</button>
            <a class="btn btn-primary" href="#/autopilot">${icon('sparkles')} Launch with Autopilot</a>
          </div>
        </div>
      </div>
    </div>

    <section class="section-tight">
      <div class="wrap">
        <div class="kpi-grid">
          ${kpiCard('Total raised', money(k.total_raised_rm), `${k.donations_count} gifts · avg ${money(k.avg_donation_rm)}`, 'heart', 'coral')}
          ${kpiCard('Open need', money(k.open_need_rm), `${k.active_campaigns} active campaign${k.active_campaigns === 1 ? '' : 's'}`, 'target')}
          ${kpiCard('14-day forecast', money(k.forecast_14d_rm), 'Fundability-weighted expected inflow', 'trend-up')}
          ${kpiCard('Match pool left', money(k.match_pool_remaining_rm), `of ${money(k.match_pool_total_rm)} pledged by sponsors`, 'sparkles', 'amber')}
          ${kpiCard('Verified actions', Number(k.verified_actions).toLocaleString('en-MY'), `${k.blocked_events} blocked of ${k.checked_events} events checked`, 'shield')}
          ${kpiCard('Sponsor micro-gifts', money(k.sponsor_contributed_rm, { cents: true }), 'Released for verified shares, votes and invites', 'coins', 'amber')}
          ${kpiCard('Optional tips', money(k.tips_contributed_rm, { cents: true }), 'Keeps PawPulse free for rescues', 'wallet', 'coral')}
          ${kpiCard('Fully funded', `${k.funded_campaigns}<small> / ${totalCampaigns}</small>`, 'Campaigns that reached their goal', 'check')}
        </div>

        <div class="studio-grid">
          <div class="card card-pad">
            <div class="card-head row-between">
              <div>
                <h2 class="card-title">Today’s priority queue</h2>
                <p class="card-sub">Every open campaign, re-ranked on each load. Each row carries the next best action and the counterfactual advice behind it.</p>
              </div>
              <span class="pill pill-line">${icon('zap')} ${data.triage.length} campaigns</span>
            </div>
            <div class="triage-list">
              ${data.triage.map((t, i) => triageHTML(t, i)).join('')}
            </div>
            <p class="small muted" style="margin-top:14px;line-height:1.55">Priority = 32% urgency + 28% remaining gap + 22% fundability + 10% match partner + 8% time pressure. Actions: <b>Boost now</b>, <b>Final push</b> (3 days or fewer), <b>Split goal / rework</b> (fundability under 45%), <b>Nurture</b>, <b>Thank &amp; close</b>.</p>
          </div>

          <div class="stack">
            <div class="card card-pad">
              <div class="card-head">
                <h2 class="card-title">Next best ask per supporter</h2>
                <p class="card-sub">Who to message, for which pet, through which channel and how much to ask — scored for expected value.</p>
              </div>
              ${data.donor_insights.map((d, i) => insightRow(d, i)).join('')}
              ${data.donor_insights.length > 6 ? `<button class="btn btn-ghost btn-sm btn-block" type="button" data-toggle-insights style="margin-top:12px">${icon('chevron-down')} Show all ${data.donor_insights.length} supporters</button>` : ''}
            </div>

            <div class="card card-pad">
              <div class="card-head">
                <h2 class="card-title">Live activity</h2>
                <p class="card-sub">Newest gifts, verified actions and blocked events across all campaigns.</p>
              </div>
              ${data.activity.length ? data.activity.map(feedRow).join('') : '<p class="small muted">Nothing yet — give a gift or run a PawSquad action to see it here.</p>'}
            </div>

            <div class="card card-pad">
              <div class="card-head row-between">
                <div>
                  <h2 class="card-title">Trust Shield snapshot</h2>
                  <p class="card-sub">Operating threshold ${Number(sh.threshold).toFixed(2)} · ${sh.bot_prevalence_pct}% of synthetic events are bots/abuse.</p>
                </div>
                <span class="pill pill-green">${icon('shield')} Live</span>
              </div>
              ${meterRow('Bots blocked', sh.bots_blocked_pct, `${Number(sh.bots_blocked_pct).toFixed(1)}%`)}
              ${meterRow('Genuine passed', 100 - sh.genuine_blocked_pct, `${(100 - sh.genuine_blocked_pct).toFixed(1)}%`)}
              ${meterRow('Precision', sh.precision_pct, `${Number(sh.precision_pct).toFixed(1)}%`)}
              ${meterRow('Cost saved vs no filter', sh.cost_saved_pct, `${Number(sh.cost_saved_pct).toFixed(1)}%`)}
              <div class="callout info" style="margin-top:14px">
                ${icon('coins')}
                <div>Filtering costs <b>${money(sh.cost_per_10k_rm, { cents: true })}</b> per 10,000 events versus <b>${money(sh.no_filter_cost_per_10k_rm)}</b> with no shield at all.</div>
              </div>
              <a class="link small" style="display:inline-block;margin-top:12px" href="#/models">See how the threshold was chosen ${icon('arrow-right')}</a>
            </div>
          </div>
        </div>
      </div>
    </section>`;

  root.querySelector('[data-refresh]')?.addEventListener('click', () => ctx.navigate(location.hash || '#/studio'));

  const toggle = root.querySelector('[data-toggle-insights]');
  if (toggle) {
    toggle.addEventListener('click', () => {
      const extras = Array.from(root.querySelectorAll('.insight-row.extra'));
      const showAll = extras.some((el) => !el.classList.contains('show'));
      extras.forEach((el) => el.classList.toggle('show', showAll));
      toggle.innerHTML = showAll
        ? `${icon('chevron-down')} Show fewer supporters`
        : `${icon('chevron-down')} Show all ${data.donor_insights.length} supporters`;
    });
  }
}
