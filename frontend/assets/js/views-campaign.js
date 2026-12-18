/* Campaign detail: story, budget, ledger, AI-sized ask and simulated checkout. */

import {
  apiGet, apiPost, avatar, closeModal, copyText, esc, firstName, formatImpact, icon, money,
  newIdemKey, openModal, pct, timeAgo, toast,
} from './api.js';

const PAY_METHODS = [
  ['fpx', 'FPX', 'Online banking', 'pay-fpx'],
  ['tng', "Touch 'n Go", 'eWallet', 'pay-tng'],
  ['grabpay', 'GrabPay', 'eWallet', 'pay-grabpay'],
  ['card', 'Card', 'Visa / Mastercard', 'pay-card'],
];

const LEDGER_LABELS = {
  donation: 'Gift',
  sponsor_micro: 'Sponsored action',
  sponsor_match: '1:1 match',
  payout: 'Payout to rescue',
};

/* --------------------------------------------------------------- partials */

function updatesHTML(updates) {
  if (!updates || !updates.length) return '';
  return `
  <div class="card card-pad">
    <div class="card-head">
      <h2 class="card-title">Updates from the rescue</h2>
      <p class="card-sub">Short progress notes keep supporters coming back.</p>
    </div>
    ${updates.map((u) => `
      <div class="update">
        <span class="update-dot"></span>
        <div>
          <div class="update-date">${esc(u.date || '')}</div>
          <b>${esc(u.title || '')}</b>
          <p>${esc(u.text || '')}</p>
        </div>
      </div>`).join('')}
  </div>`;
}

function recentHTML(recent) {
  if (!recent || !recent.length) {
    return `
    <div class="card card-pad">
      <div class="card-head"><h2 class="card-title">Recent gifts</h2></div>
      <p class="small muted">No gifts yet — be the first to help.</p>
    </div>`;
  }
  return `
  <div class="card card-pad">
    <div class="card-head">
      <h2 class="card-title">Recent gifts</h2>
      <p class="card-sub">A few of the latest supporters. Seed gifts are simulated demo activity.</p>
    </div>
    ${recent.map((g) => `
      <div class="gift-row">
        ${avatar(g.donor_name, g.donor_name)}
        <div class="gift-body">
          <b>${esc(g.donor_name)}</b> <span>· ${esc(timeAgo(g.created_at))}</span>
          ${g.message ? `<p>“${esc(g.message)}”</p>` : ''}
        </div>
        <div class="gift-amt">${money(g.amount)}${g.match_amount > 0 ? `<small>+ ${money(g.match_amount)} match</small>` : ''}</div>
      </div>`).join('')}
  </div>`;
}

function ledgerHTML(ledger) {
  return `
  <div class="card card-pad">
    <div class="card-head row-between">
      <div>
        <h2 class="card-title">Public ledger</h2>
        <p class="card-sub">Every movement on this campaign, newest first.</p>
      </div>
      <span class="pill pill-line">${icon('lock')} Demo ledger</span>
    </div>
    ${ledger && ledger.length ? ledger.map((e) => `
      <div class="ledger-row">
        <span class="ledger-dot ${esc(e.entry_type)}"></span>
        <div class="ledger-note">${esc(e.note)}<small>${esc(LEDGER_LABELS[e.entry_type] || e.entry_type)} · ${esc(timeAgo(e.created_at))}</small></div>
        <span class="ledger-amt">+ ${money(e.amount)}</span>
      </div>`).join('') : '<p class="small muted">No entries yet.</p>'}
  </div>`;
}

function mainHTML(c, rec) {
  const costs = Array.isArray(c.cost_items) ? c.cost_items : [];
  const total = costs.reduce((s, i) => s + Number(i.amount || 0), 0) || Number(c.goal_amount);
  const progress = Math.min(100, Math.round((c.progress_pct || 0) * 100));
  const impactLine = rec
    ? `RM ${rec.best_ask} from you = ${formatImpact(rec.best_ask, c.unit_price, c.unit_singular, c.unit_plural)}${c.match_active && c.match_pool_remaining > 0 ? ' — doubled to ' + formatImpact(rec.best_ask * 2, c.unit_price, c.unit_singular, c.unit_plural) + ' by the 1:1 match' : ''}.`
    : `RM ${c.unit_price} = 1 ${c.unit_singular}.`;
  return `
  <div class="detail-main">
    <div class="detail-photo">
      <img src="${esc(c.photo_url)}" alt="${esc(c.pet_name)}" onerror="this.onerror=null;this.src='/assets/pet-placeholder.svg'">
      <div class="badges">
        <span class="pill pill-ink">${c.urgency >= 4 ? icon('zap') : ''} ${esc(c.condition_label)}</span>
        <span class="pill pill-glass">${icon('clock')} ${c.fully_funded ? 'Fully funded' : `${c.days_left} days left`}</span>
        <div class="badges-right">
          ${c.match_active && !c.fully_funded ? `<span class="pill pill-amber">${icon('sparkles')} 1:1 match</span>` : ''}
          ${c.shelter_verified ? `<span class="pill pill-green">${icon('shield')} Verified rescue</span>` : `<span class="pill pill-line">${icon('info')} Not yet verified</span>`}
        </div>
      </div>
    </div>

    <div class="detail-head">
      <h1>${esc(c.pet_name)}</h1>
      <div class="detail-meta">
        <span>${icon('paw')} ${esc(c.species_label)} · ${esc(c.breed)}</span>
        <span>${icon('heart')} ${esc(c.age_label)} · ${esc(c.gender)}</span>
        <span>${icon('map-pin')} ${esc(c.city)}</span>
        <span class="${c.shelter_verified ? 'verified' : ''}">${icon(c.shelter_verified ? 'shield' : 'building')} ${esc(c.rescue_name)}</span>
      </div>
    </div>

    <p class="detail-story">${esc(c.story)}</p>

    <div class="impact-inline">${icon('sparkles')} ${esc(impactLine)}</div>

    <div class="card card-pad">
      <div class="card-head row-between">
        <div>
          <h2 class="card-title">What RM ${Number(c.goal_amount).toLocaleString('en-MY')} covers</h2>
          <p class="card-sub">A line-by-line budget, so you know exactly where your ringgit goes.</p>
        </div>
        <span class="pill pill-green">${icon('check')} 100% to the rescue</span>
      </div>
      <div class="cost-list">
        ${costs.map((i) => `<div class="cost-row"><span>${esc(i.label)}</span><span class="dots"></span><b>${money(i.amount)}</b></div>`).join('')}
        <div class="cost-row total"><span>Total campaign goal</span><span class="dots"></span><b>${money(total)}</b></div>
      </div>
      <div class="impact-inline">${icon('coins')} RM ${c.unit_price} = 1 ${esc(c.unit_singular)} · RM 25 = ${esc(formatImpact(25, c.unit_price, c.unit_singular, c.unit_plural))}</div>
    </div>

    ${updatesHTML(c.updates)}
    ${recentHTML(c.recent_donations)}
    ${ledgerHTML(c.ledger_preview)}

    <div class="card card-pad">
      <div class="card-head row-between">
        <div>
          <h2 class="card-title">Fundability check</h2>
          <p class="card-sub">What the Campaign Fundability model predicted for this appeal on launch day.</p>
        </div>
        <span class="pill ${c.fundability_pct >= 55 ? 'pill-green' : c.fundability_pct >= 35 ? 'pill-amber' : 'pill-coral'}">${c.fundability_pct}% likely to fund</span>
      </div>
      <div class="triage-prog">
        <div class="progress ${progress >= 60 ? '' : 'coral'}"><i style="width:${progress}%"></i></div>
        <b>${progress}%</b>
        <span>${c.fully_funded ? 'Goal reached' : `${money(c.remaining)} to go · ${c.days_left} days left`}</span>
      </div>
      <p class="small muted" style="margin-top:10px;line-height:1.55">Fundability is a logistic model (AUC 0.70) over urgency, goal size, verification, match partner, photo quality and story fit. On the Rescue Studio page it drives the priority queue and counterfactual advice.</p>
    </div>
  </div>`;
}

function giveHTML(c, rec, donor) {
  const progress = Math.min(100, Math.round((c.progress_pct || 0) * 100));
  const asks = rec ? rec.asks.map((a) => a.ask) : [10, 25, 35, 50, 100];
  const best = rec ? rec.best_ask : 25;
  const matchOn = Boolean(c.match_active) && c.match_pool_remaining > 0;
  const matchBanner = matchOn
    ? `<div class="match-banner">${icon('sparkles')}<div><b>1:1 match active.</b> ${esc('Kopi Cendol Co.')} doubles every ringgit until the pool runs out — <b>${money(c.match_pool_remaining)}</b> left in the match pool.</div></div>`
    : '';
  const recBlock = rec && donor
    ? `<div class="ai-reco">
        <div class="ai-reco-ic">${icon('sparkles')}</div>
        <div>
          <b>AI pick for ${esc(firstName(donor.name))}: ${money(rec.best_ask)}</b>
          <p>${esc(rec.reason)} ${rec.p_donate_pct}% chance to give · avg gift ${money(rec.avg_gift)} · expected value ${money(rec.expected_value)}.</p>
        </div>
      </div>`
    : '';
  const fundedNote = c.fully_funded
    ? `<div class="match-banner" style="background:var(--green-soft);border-color:var(--green-line);color:var(--green-deep)">${icon('check')}<div><b>Goal reached.</b> This campaign is fully funded — extra gifts still reach ${esc(c.rescue_name)} for the next pet in need.</div></div>`
    : '';
  return `
  <aside class="give-wrap">
    <div class="card give-card" id="give-card">
      <div class="give-top">
        <div>
          <div class="give-raised">${money(c.raised_amount)} <small>raised</small></div>
          <div class="give-goal-line">of <b>${money(c.goal_amount)}</b>${c.fully_funded ? ' · goal reached' : ` · <b>${money(c.remaining)}</b> to go`}</div>
        </div>
        <span class="pill ${c.fundability_pct >= 55 ? 'pill-green' : c.fundability_pct >= 35 ? 'pill-amber' : 'pill-coral'}">${icon('trend-up')} ${c.fundability_pct}% fundable</span>
      </div>
      <div class="give-prog">
        <div class="progress coral"><i style="width:${progress}%"></i></div>
        <b>${progress}%</b>
      </div>
      <div class="give-facts">
        <span class="pill pill-line">${icon('clock')} ${c.fully_funded ? 'Funded' : `${c.days_left} days left`}</span>
        <span class="pill pill-line">${icon('users')} ${Number(c.shelter_followers).toLocaleString('en-MY')} followers</span>
        <span class="pill pill-line">${icon(c.shelter_verified ? 'shield' : 'info')} ${c.shelter_verified ? 'Verified rescue' : 'Unverified'}</span>
      </div>
      ${fundedNote}
      ${matchBanner}
      ${recBlock}
      <div class="give-label"><span>Your gift</span><small id="ask-hint">${rec ? `AI pick RM ${rec.best_ask}` : 'Any amount'}</small></div>
      <div class="amount-grid" id="amount-grid" role="group" aria-label="Choose an amount">
        ${asks.map((a) => `<button type="button" class="amount-chip" data-ask="${a}" aria-pressed="false">${Math.abs(a - best) < 0.005 ? '<span class="ribbon">AI pick</span>' : ''}RM ${a}</button>`).join('')}
      </div>
      <label class="amount-custom">
        <span>RM</span>
        <input id="custom-amount" type="number" inputmode="decimal" min="1" max="5000" step="1" value="${best}" aria-label="Custom amount in ringgit" autocomplete="off">
        <small>RM 1 – 5,000</small>
      </label>
      <div class="impact-preview" id="impact-preview" aria-live="polite"></div>
      <div class="give-label"><span>Support PawPulse?</span><small>optional</small></div>
      <div class="seg" role="group" aria-label="Optional platform tip">
        <button type="button" data-tip="0">No tip</button>
        <button type="button" data-tip="5">5%</button>
        <button type="button" data-tip="10">10%</button>
      </div>
      <div class="give-label"><span>Pay with</span><small>simulated</small></div>
      <div class="pay-grid" role="group" aria-label="Payment method">
        ${PAY_METHODS.map(([key, label, sub, cls]) => `<button type="button" class="pay-opt" data-method="${key}"><span class="pay-ic ${cls}">${key === 'grabpay' ? 'G' : key === 'tng' ? 'TnG' : key === 'fpx' ? 'FPX' : 'CARD'}</span><span><b>${label}</b><span>${sub}</span></span></button>`).join('')}
      </div>
      <label class="field">
        <span class="field-label">Note for ${esc(c.pet_name)} <small>optional</small></span>
        <input class="field-input" id="gift-message" type="text" maxlength="140" placeholder="e.g. Get well soon, ${esc(c.pet_name)}!" autocomplete="off">
      </label>
      <div class="sum-rows">
        <div class="sum-row"><span>Gift to ${esc(c.pet_name)}</span><span id="sum-gift"></span></div>
        <div class="sum-row match" id="sum-match-row"><span>1:1 match from Kopi Cendol Co.</span><span id="sum-match"></span></div>
        <div class="sum-row" id="sum-tip-row"><span>Optional platform tip</span><span id="sum-tip"></span></div>
        <div class="sum-row total"><span>You pay today</span><span id="sum-total"></span></div>
      </div>
      <button class="btn btn-primary btn-lg btn-block" id="give-btn" type="button"></button>
      <div class="give-note">${icon('lock')}<span>Simulated checkout — no real money moves. A production build hands off to FPX, Touch 'n Go, GrabPay or a card processor, whose ~1.5–2.8% fee is the only pass-through cost.</span></div>
    </div>
  </aside>`;
}

/* --------------------------------------------------------------- receipt */

function receiptHTML(r) {
  const donorFirst = firstName(r.donor_name);
  const matchLine = r.match_amount > 0
    ? `<div class="sum-row match"><span>1:1 match · ${esc(r.matched_by || 'Sponsor')}</span><span>+ ${money(r.match_amount, { cents: true })}</span></div>`
    : '';
  const tipLine = r.tip_amount > 0
    ? `<div class="sum-row"><span>Optional platform tip</span><span>${money(r.tip_amount, { cents: true })}</span></div>`
    : '';
  const progress = Math.min(100, Math.round((r.campaign_progress_pct || 0) * 100));
  const impact = r.match_amount > 0
    ? `Your gift of ${money(r.amount)} became <b>${money(r.amount_to_rescue)}</b> with matching — that is ${esc(r.impact.total_text)} for ${esc(r.pet_name)}.`
    : `Your gift of ${money(r.amount)} is ${esc(r.impact.total_text)} for ${esc(r.pet_name)}.`;
  const impactSmall = r.match_amount > 0
    ? `Your ${money(r.amount)} alone funds ${esc(r.impact.personal_text)}; with the match, ${esc(r.impact.total_text)}.`
    : `Your ${money(r.amount)} funds ${esc(r.impact.personal_text)}.`;
  return `
    <div class="receipt-check">${icon('check')}</div>
    <h2 class="receipt-title">Thank you, ${esc(donorFirst)}!</h2>
    <p class="receipt-sub">${r.duplicate ? 'This gift was already recorded — here is the same receipt again.' : `Your gift is on its way to ${esc(r.rescue_name)}.`}</p>
    <div class="receipt-no"><span class="pill pill-line">${icon('check')} Receipt ${esc(r.receipt_no)}${r.duplicate ? ' · idempotent replay' : ''}</span></div>
    <div class="impact-callout">${icon('heart')}<div>${impact}<small>${impactSmall}</small></div></div>
    <div class="receipt-box">
      <div class="sum-row"><span>Gift to ${esc(r.pet_name)}</span><span>${money(r.amount, { cents: true })}</span></div>
      ${matchLine}
      ${tipLine}
      <div class="sum-row"><span>Paid with ${esc(r.payment_method_label)} (simulated)</span><span>${money(r.total_charged, { cents: true })}</span></div>
      <div class="sum-row total"><span>Allocated to ${esc(r.rescue_name)}</span><span>${money(r.amount_to_rescue, { cents: true })}</span></div>
    </div>
    <div style="margin-top:13px">
      <div class="row-between" style="margin-bottom:5px">
        <span class="small muted" style="font-weight:700">${r.fully_funded ? 'Goal reached — this campaign is fully funded' : `${money(r.campaign_remaining)} still needed for ${esc(r.pet_name)}`}</span>
        <b class="small mono">${progress}% funded</b>
      </div>
      <div class="progress coral"><i style="width:${progress}%"></i></div>
    </div>
    <div class="share-box">
      <div class="share-box-head"><b>Share the win</b><button class="btn btn-soft btn-sm" type="button" id="copy-share">${icon('copy')} Copy text</button></div>
      <p class="share-text">${esc(r.share_text)}</p>
    </div>
    <p class="receipt-foot">${esc(r.payout_note)}<br>${esc(r.tip_note || '')}</p>
    <div class="receipt-actions">
      <button class="btn btn-ghost" type="button" data-modal-close>${icon('arrow-left')} Back to ${esc(r.pet_name)}</button>
      <a class="btn btn-primary" href="#/squad">${icon('users')} Earn more with PawSquad</a>
    </div>`;
}

function showReceipt(r) {
  openModal(receiptHTML(r), { label: 'Donation receipt' });
  document.getElementById('copy-share')?.addEventListener('click', async () => {
    const ok = await copyText(r.share_text);
    toast(ok ? 'Share text copied — paste it in your WhatsApp group.' : 'Could not copy automatically. Select the text and copy it.', ok ? 'ok' : 'info');
  });
}

/* ------------------------------------------------------------------ view */

export async function renderCampaign(root, ctx, id) {
  const query = ctx.donorId ? `?donor_id=${encodeURIComponent(ctx.donorId)}` : '';
  const c = await apiGet(`/api/campaigns/${encodeURIComponent(id)}${query}`);
  const rec = c.rec || null;
  const donor = ctx.donor;

  const pay = {
    amount: rec ? Number(rec.best_ask) : 25,
    tipPct: 0,
    method: 'fpx',
    message: '',
    idem: newIdemKey(),
    busy: false,
  };
  const matchOn = Boolean(c.match_active);
  const poolRemaining = Number(c.match_pool_remaining || 0);
  const gap = Number(c.remaining || 0);
  const matchFor = (amt) => {
    if (!matchOn || poolRemaining <= 0 || gap <= 0) return 0;
    return Math.round(Math.min(amt, poolRemaining, gap) * 100) / 100;
  };
  const impactFor = (amt) => formatImpact(amt, c.unit_price, c.unit_singular, c.unit_plural);

  root.innerHTML = `
    <div class="wrap">
      <a class="crumb" href="#/discover">${icon('arrow-left')} All pets</a>
      <div class="detail-grid">
        ${mainHTML(c, rec)}
        ${giveHTML(c, rec, donor)}
      </div>
    </div>`;

  ctx.onLeave(() => closeModal());

  const $ = (sel) => root.querySelector(sel);
  const $$ = (sel) => Array.from(root.querySelectorAll(sel));
  const customInput = $('#custom-amount');
  const giveBtn = $('#give-btn');

  const currentAmount = () => {
    const amt = Number(pay.amount);
    return Number.isFinite(amt) ? amt : 0;
  };

  function update() {
    const amt = currentAmount();
    const valid = amt >= 1 && amt <= 5000;
    const match = valid ? matchFor(amt) : 0;
    const tip = valid ? Math.round(amt * pay.tipPct) / 100 : 0;
    const total = amt + tip;

    $$('.amount-chip').forEach((chip) => {
      const selected = Math.abs(Number(chip.dataset.ask) - amt) < 0.005;
      chip.classList.toggle('selected', selected);
      chip.setAttribute('aria-pressed', String(selected));
    });

    const preview = $('#impact-preview');
    if (!valid) {
      preview.innerHTML = 'Enter an amount between <b>RM 1</b> and <b>RM 5,000</b> to see your impact.';
    } else {
      let html = `You’ll fund <b>${esc(impactFor(amt))}</b> for ${esc(c.pet_name)}.`;
      if (match > 0) html += ` With the 1:1 match: <b>${esc(impactFor(amt + match))}</b> (${money(amt + match)} in total).`;
      preview.innerHTML = html;
    }

    $$('.seg [data-tip]').forEach((b) => b.classList.toggle('selected', Number(b.dataset.tip) === pay.tipPct));
    $$('.pay-opt').forEach((b) => b.classList.toggle('selected', b.dataset.method === pay.method));

    $('#sum-gift').textContent = valid ? money(amt, { cents: true }) : '—';
    const matchRow = $('#sum-match-row');
    if (matchOn) {
      matchRow.style.display = '';
      $('#sum-match').textContent = match > 0 ? `+ ${money(match, { cents: true })}` : (poolRemaining <= 0 ? 'Pool fully claimed' : '—');
    } else {
      matchRow.style.display = 'none';
    }
    $('#sum-tip').textContent = valid ? money(tip, { cents: true }) : '—';
    $('#sum-total').textContent = valid ? money(total, { cents: true }) : '—';

    giveBtn.disabled = pay.busy || !valid;
    if (pay.busy) {
      giveBtn.innerHTML = `<span class="spinner light"></span> Processing simulated payment…`;
    } else if (valid) {
      giveBtn.innerHTML = `${icon('heart')} Give ${money(total)} now`;
    } else {
      giveBtn.innerHTML = `${icon('heart')} Give now`;
    }
  }

  $$('.amount-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      pay.amount = Number(chip.dataset.ask);
      customInput.value = String(pay.amount);
      update();
    });
  });

  customInput.addEventListener('input', () => {
    pay.amount = customInput.value === '' ? 0 : Number(customInput.value);
    update();
  });
  customInput.addEventListener('blur', () => {
    const amt = currentAmount();
    if (!(amt >= 1)) {
      pay.amount = rec ? Number(rec.best_ask) : 25;
    } else if (amt > 5000) {
      pay.amount = 5000;
    } else {
      pay.amount = Math.round(amt * 100) / 100;
    }
    customInput.value = String(pay.amount);
    update();
  });

  $$('.seg [data-tip]').forEach((b) => {
    b.addEventListener('click', () => {
      pay.tipPct = Number(b.dataset.tip);
      update();
    });
  });
  $$('.pay-opt').forEach((b) => {
    b.addEventListener('click', () => {
      pay.method = b.dataset.method;
      update();
    });
  });
  $('#gift-message').addEventListener('input', (ev) => {
    pay.message = ev.target.value;
  });

  giveBtn.addEventListener('click', async () => {
    if (pay.busy) return;
    const amt = currentAmount();
    if (!(amt >= 1 && amt <= 5000)) {
      toast('Enter an amount between RM 1 and RM 5,000.', 'err');
      return;
    }
    pay.busy = true;
    update();
    try {
      const receipt = await apiPost(`/api/campaigns/${encodeURIComponent(c.id)}/donate`, {
        donor_id: ctx.donorId,
        amount: amt,
        tip_pct: pay.tipPct,
        payment_method: pay.method,
        idempotency_key: pay.idem,
        message: (pay.message || '').trim(),
      });
      if (!ctx.isCurrent()) {
        toast('Thank you! Your gift was recorded.', 'ok');
        return;
      }
      showReceipt(receipt);
      // Re-render the page underneath the receipt modal so progress, recent gifts and ledger are current.
      await renderCampaign(root, ctx, id);
    } catch (err) {
      pay.busy = false;
      toast(err.message || 'The simulated payment could not be completed.', 'err', 5600);
      update();
    }
  });

  update();
}
