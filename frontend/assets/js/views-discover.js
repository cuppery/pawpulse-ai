/* Discover: hero, personalised campaign grid, how-it-works, trust band. */

import {
  apiGet, avatar, debounce, esc, firstName, formatImpact, icon, money, pct, timeAgo,
} from './api.js';

const filters = { species: '', sort: 'recommended', q: '' };
let loadSeq = 0;

/* ------------------------------------------------------------------- hero */

function heroHTML() {
  return `
  <section class="hero">
    <div class="wrap hero-grid">
      <div class="hero-copy">
        <span class="eyebrow-pill">${icon('sparkles')} AI fundraising co-pilot for PetFinder.my</span>
        <h1>Every paw has a pulse. Every gift has a <em>purpose.</em></h1>
        <p class="hero-lead">PawPulse turns everyday pet-lover moments into steady funding for food, rescue and vet care. It sizes the right ask for every donor, coaches rescuers before they launch, and stops bots from draining sponsor funds — without a single paid AI call.</p>
        <div class="hero-ctas">
          <button class="btn btn-primary btn-lg" type="button" data-scroll="pets">${icon('heart')} Meet the pets</button>
          <a class="btn btn-ghost btn-lg" href="#/autopilot">${icon('sparkles')} Launch with Autopilot</a>
        </div>
        <div class="hero-facts">
          <div class="hero-fact"><b>1.1 MB</b><span>all three models, combined</span></div>
          <div class="hero-fact"><b>~10 ms</b><span>to score an ask ladder</span></div>
          <div class="hero-fact"><b>RM 0</b><span>paid LLM or API cost per request</span></div>
        </div>
      </div>
      <div class="hero-visual" aria-hidden="true">
        <div class="hv-card hv-main">
          <img src="/assets/pets/nala.jpg" alt="" onerror="this.onerror=null;this.src='/assets/pet-placeholder.svg'">
          <div class="hv-main-body">
            <div class="hv-main-top">
              <div><b>Nala</b><small>Injured · Kuala Lumpur · 5 days left</small></div>
              <span class="pill pill-coral">${icon('sparkles')} 1:1 match</span>
            </div>
            <div class="hv-prog-row"><div class="progress"><i style="width:72.5%"></i></div><span>73%</span></div>
            <div class="hv-ask">
              <span class="ai-tag">AI pick</span>
              <span class="imp">3.3 days of care</span>
              <b>RM 50</b>
            </div>
          </div>
        </div>
        <div class="hv-float hv-top">
          <svg viewBox="0 0 48 48" width="48" height="48" aria-hidden="true">
            <circle cx="24" cy="24" r="19" fill="none" stroke="#ECE5D7" stroke-width="6"></circle>
            <circle cx="24" cy="24" r="19" fill="none" stroke="#1F4D3F" stroke-width="6" stroke-linecap="round"
              stroke-dasharray="93 119.4" transform="rotate(-90 24 24)"></circle>
          </svg>
          <div>
            <span class="hv-float-label">Fundability</span>
            <b>78%</b>
            <small>Strong — likely to fund</small>
          </div>
        </div>
        <div class="hv-float hv-bottom">
          <div class="sh-head">
            <b>${icon('shield')} Trust Shield</b>
            <span class="pill pill-green" style="padding:2px 7px;font-size:.62rem">live</span>
          </div>
          <div class="sh-row"><span style="width:auto">Bot raid</span><div class="bar"><i style="width:99.2%"></i></div><span>blocked</span></div>
          <div class="sh-row ok"><span style="width:auto">Genuine</span><div class="bar"><i style="width:14%"></i></div><span>passed</span></div>
        </div>
      </div>
    </div>
  </section>`;
}

/* -------------------------------------------------------------- sections */

function howHTML() {
  const steps = [
    ['sparkles', 'Autopilot writes the appeal', 'A pet, a goal and a photo become a mobile-ready story, a cost plan and a fundability score — built from templates, with zero LLM calls.'],
    ['target', 'Ask Optimizer sizes each gift', 'A two-part model scores RM 10–100 for every donor and campaign, lifting expected revenue 25.8% over a flat RM 35 ask.'],
    ['shield', 'PawSquad turns moments into ringgit', 'Shares, votes and invites unlock sponsored micro-gifts. The Trust Shield blocks 97.6% of bots while 99.1% of genuine supporters pass.'],
    ['coins', 'Every ringgit is traced', 'Gifts, 1:1 sponsor matches and micro-gifts land in a public ledger. 100% of each gift is allocated to the rescue.'],
  ];
  return `
  <section class="section" style="padding-top:12px">
    <div class="wrap">
      <div class="section-head">
        <span class="eyebrow">${icon('zap')} How PawPulse works</span>
        <h2 class="section-title">Four small models doing the heavy lifting</h2>
        <p class="section-sub">No giant language model, no per-request bill. Three compact scikit-learn pipelines and a transparent copywriter run in milliseconds on a RM 22-a-month server.</p>
      </div>
      <div class="steps">
        ${steps.map(([ic, title, text], i) => `
          <article class="step">
            <span class="step-num">${i + 1}</span>
            <div class="step-ic">${icon(ic)}</div>
            <h3>${title}</h3>
            <p>${text}</p>
          </article>`).join('')}
      </div>
    </div>
  </section>`;
}

function trustHTML() {
  return `
  <section class="trust-band">
    <span class="eyebrow" style="color:#F5A58E">${icon('lock')} Who pays for what</span>
    <h2>Free for rescuers. Transparent for donors. Funded by sponsors and optional tips.</h2>
    <div class="trust-items">
      <div class="trust-item">
        <div class="ti-ic">${icon('heart')}</div>
        <h3>Supporters give — 100% reaches the rescue</h3>
        <p>Your gift, plus any 1:1 sponsor match, is allocated to the rescue and recorded in the campaign ledger. PawPulse never takes a cut of donations.</p>
      </div>
      <div class="trust-item">
        <div class="ti-ic">${icon('sparkles')}</div>
        <h3>Sponsors double gifts &amp; fund micro-missions</h3>
        <p>Local brands fund match pools and pay 20 sen to RM 2.50 for each verified share, vote or invite — real money to the rescue, not points.</p>
      </div>
      <div class="trust-item">
        <div class="ti-ic">${icon('coins')}</div>
        <h3>Optional tips keep the lights on</h3>
        <p>Donors can add 0%, 5% or 10% at checkout. That is the only revenue PawPulse needs to cover hosting, inference and payment fees.</p>
      </div>
    </div>
    <div class="trust-flow">
      <span class="node">Supporter gives RM 25</span>${icon('arrow-right')}
      <span class="node">Sponsor matches RM 25</span>${icon('arrow-right')}
      <span class="node">RM 50 allocated to rescue</span>${icon('arrow-right')}
      <span class="node">Public ledger + receipt</span>
    </div>
  </section>`;
}

function ctaHTML() {
  return `
  <section class="cta-band">
    <div>
      <h2>Got a pet in need? Launch a rescue appeal in under a minute.</h2>
      <p>Campaign Autopilot drafts the story, checks the photo, prices the impact and tells you how to raise your odds before you publish.</p>
    </div>
    <a class="btn btn-primary btn-lg" href="#/autopilot">${icon('sparkles')} Open Campaign Autopilot</a>
  </section>`;
}

/* ------------------------------------------------------------- pet cards */

function petCard(c, index) {
  const rec = c.rec;
  const progress = Math.round((c.progress_pct || 0) * 100);
  const condition = c.condition_label || c.condition;
  const urgent = c.urgency >= 4;
  const story = (c.story || '').replace(/\s+/g, ' ').trim();
  const snippet = story.length > 132 ? `${story.slice(0, 132).replace(/\s+\S*$/, '')}…` : story;
  const ask = rec ? rec.best_ask : 25;
  return `
  <a class="pet-card card" href="#/pet/${encodeURIComponent(c.id)}" style="animation:pop .4s var(--ease) both;animation-delay:${Math.min(index, 8) * 40}ms">
    <div class="pet-media">
      <img loading="lazy" src="${esc(c.photo_url)}" alt="${esc(c.pet_name)}" onerror="this.onerror=null;this.src='/assets/pet-placeholder.svg'">
      <div class="pet-media-top">
        <span class="pill pill-ink">${urgent ? icon('zap') : ''} ${esc(condition)}</span>
        <span class="pill pill-glass">${icon('clock')} ${c.fully_funded ? 'Funded' : `${c.days_left}d left`}</span>
      </div>
      <div class="pet-media-bottom">
        ${c.match_active && !c.fully_funded ? `<span class="pill pill-amber">${icon('sparkles')} 1:1 match active</span>` : ''}
        ${c.fully_funded ? `<span class="pill pill-green">${icon('check')} Fully funded</span>` : ''}
      </div>
    </div>
    <div class="pet-body">
      <div class="pet-title-row">
        <h3>${esc(c.pet_name)}</h3>
        <span class="pet-age">${esc(c.age_label)} · ${esc(c.gender)}</span>
      </div>
      <p class="pet-meta">${icon('map-pin')} ${esc(c.city)} · ${esc(c.rescue_name)} ${c.shelter_verified ? `<span class="verified" title="Verified rescue">${icon('shield')}</span>` : ''}</p>
      <p class="pet-story">${esc(snippet)}</p>
      <div class="pet-prog-row">
        <div class="progress ${c.fully_funded ? '' : urgent ? 'coral' : ''}"><i style="width:${Math.min(progress, 100)}%"></i></div>
        <b>${progress}%</b>
      </div>
      <div class="pet-raised"><b>${money(c.raised_amount)}</b> raised of ${money(c.goal_amount)}${c.fully_funded ? '' : ` · ${money(c.remaining)} to go`}</div>
      ${rec ? `
      <div class="pet-ai">
        <span class="ai-tag">${icon('sparkles')} AI pick for you</span>
        <div class="pet-ai-ask">
          <b>${money(ask)}</b>
          <span>${pct(rec.p_donate)} likely · EV ${money(rec.expected_value)}</span>
        </div>
        <span class="go">${icon('arrow-right')}</span>
      </div>` : ''}
    </div>
  </a>`;
}

function skeletons(n) {
  return Array.from({ length: n }, () => `
    <div class="card" style="overflow:hidden">
      <div class="skeleton" style="aspect-ratio:16/10.4;border-radius:0"></div>
      <div style="padding:18px;display:flex;flex-direction:column;gap:10px">
        <div class="skeleton" style="height:22px;width:45%"></div>
        <div class="skeleton" style="height:13px;width:70%"></div>
        <div class="skeleton" style="height:13px;width:100%"></div>
        <div class="skeleton" style="height:10px;width:100%"></div>
        <div class="skeleton" style="height:46px;width:100%"></div>
      </div>
    </div>`).join('');
}

function emptyHTML() {
  return `<div class="empty" style="grid-column:1/-1"><b>No pets match those filters</b>Try a different species, clear the search, or <button class="link" type="button" data-clear-filters style="background:none;border:0;cursor:pointer;padding:0;font:inherit">show every campaign</button>.</div>`;
}

function renderDonorBar(el, ctx, donor) {
  if (!el) return;
  const d = ctx.donor;
  if (!d) {
    el.innerHTML = '';
    return;
  }
  el.innerHTML = `
  <div class="donor-bar">
    <div class="donor-bar-left">
      ${avatar(d.name, d.id, 'lg')}
      <div class="donor-bar-text">
        <b>Recommended for ${esc(d.name)}</b>
        <span>${esc(d.label)} · ${esc(d.city)} — order and every “AI pick” amount are computed live for this profile by the Donor Response model.</span>
      </div>
    </div>
    <button class="btn btn-ghost btn-sm" type="button" data-switch-donor>${icon('users')} Switch supporter</button>
  </div>`;
  el.querySelector('[data-switch-donor]')?.addEventListener('click', () => ctx.openDonorMenu());
}

/* ------------------------------------------------------------------ view */

export async function renderDiscover(root, ctx) {
  root.innerHTML = `
    ${heroHTML()}
    <section class="section" id="pets">
      <div class="wrap">
        <div class="section-head">
          <span class="eyebrow">${icon('paw')} Meet the pets</span>
          <h2 class="section-title">Pets who need a little help this week</h2>
          <p class="section-sub">Every campaign shows exactly what the funds cover. The amounts we suggest are sized for you by the Donor Response model — never a flat default.</p>
        </div>
        <div id="donor-bar"></div>
        <div class="toolbar" role="search">
          <div class="chips" role="group" aria-label="Filter by species">
            ${[['', 'All pets'], ['cat', 'Cats'], ['dog', 'Dogs']].map(([v, l]) => `<button type="button" class="chip ${filters.species === v ? 'selected' : ''}" data-species="${v}">${l}</button>`).join('')}
          </div>
          <label class="search">${icon('search')}<span class="sr-only">Search campaigns</span><input id="pet-search" type="search" placeholder="Search name, rescue or city…" value="${esc(filters.q)}" autocomplete="off"></label>
          <select class="select" id="pet-sort" aria-label="Sort campaigns">
            ${[['recommended', 'Best match for you'], ['urgent', 'Most urgent'], ['progress', 'Closest to goal'], ['newest', 'Newest']]
              .map(([v, l]) => `<option value="${v}" ${filters.sort === v ? 'selected' : ''}>${l}</option>`).join('')}
          </select>
          <span class="toolbar-meta" id="result-count"></span>
        </div>
        <div id="pet-grid" class="pet-grid" aria-live="polite">${skeletons(6)}</div>
      </div>
    </section>
    ${howHTML()}
    <section class="section" style="padding-top:0"><div class="wrap">${trustHTML()}</div></section>
    <section class="section" style="padding-top:0"><div class="wrap">${ctaHTML()}</div></section>
  `;

  const grid = root.querySelector('#pet-grid');
  const donorBar = root.querySelector('#donor-bar');
  const countEl = root.querySelector('#result-count');

  async function loadGrid() {
    const seq = ++loadSeq;
    grid.style.opacity = '0.55';
    try {
      const params = new URLSearchParams({ donor_id: ctx.donorId, sort: filters.sort });
      if (filters.species) params.set('species', filters.species);
      if (filters.q) params.set('q', filters.q);
      const data = await apiGet(`/api/campaigns?${params.toString()}`);
      if (seq !== loadSeq || !ctx.isCurrent()) return;
      renderDonorBar(donorBar, ctx, data.donor);
      countEl.textContent = `${data.count} campaign${data.count === 1 ? '' : 's'}`;
      if (data.campaigns.length) {
        grid.innerHTML = data.campaigns.map((c, i) => petCard(c, i)).join('');
      } else {
        grid.innerHTML = emptyHTML();
        grid.querySelector('[data-clear-filters]')?.addEventListener('click', () => {
          filters.species = '';
          filters.q = '';
          filters.sort = 'recommended';
          root.querySelectorAll('[data-species]').forEach((b) => b.classList.toggle('selected', b.dataset.species === ''));
          root.querySelector('#pet-sort').value = 'recommended';
          root.querySelector('#pet-search').value = '';
          loadGrid();
        });
      }
    } catch (err) {
      if (seq !== loadSeq || !ctx.isCurrent()) return;
      grid.innerHTML = `<div class="empty" style="grid-column:1/-1"><b>We couldn't load the campaigns</b>${esc(err.message)}</div>`;
    } finally {
      if (seq === loadSeq) grid.style.opacity = '';
    }
  }

  root.querySelectorAll('[data-species]').forEach((btn) => {
    btn.addEventListener('click', () => {
      filters.species = btn.dataset.species;
      root.querySelectorAll('[data-species]').forEach((b) => b.classList.toggle('selected', b === btn));
      loadGrid();
    });
  });

  const sortEl = root.querySelector('#pet-sort');
  sortEl.addEventListener('change', () => {
    filters.sort = sortEl.value;
    loadGrid();
  });

  const searchEl = root.querySelector('#pet-search');
  const onSearch = debounce(() => {
    filters.q = searchEl.value.trim();
    loadGrid();
  }, 260);
  ctx.onLeave(() => onSearch.cancel());
  searchEl.addEventListener('input', onSearch);

  root.querySelectorAll('[data-scroll]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.scroll);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  await loadGrid();
}
