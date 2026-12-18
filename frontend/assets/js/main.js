/* PawPulse app shell: header, supporter switcher, hash router, footer. */

import {
  apiGet, avatar, debounce, esc, firstName, icon, loadDonorId, closeModal, saveDonorId, toast,
} from './api.js';
import { renderDiscover } from './views-discover.js';
import { renderCampaign } from './views-campaign.js';
import { renderSquad } from './views-squad.js';
import { renderStudio } from './views-studio.js';
import { renderAutopilot } from './views-autopilot.js';
import { renderLab } from './views-lab.js';
import { renderModels } from './views-models.js';

const state = {
  donorId: loadDonorId(),
  donors: [],
  donor: null,
};

const NAV_ITEMS = [
  ['discover', 'Discover', '#/discover'],
  ['squad', 'PawSquad', '#/squad'],
  ['studio', 'Rescue Studio', '#/studio'],
  ['autopilot', 'Autopilot', '#/autopilot'],
  ['lab', 'AI Lab & Costs', '#/lab'],
  ['models', 'Models', '#/models'],
];

const app = document.getElementById('app');

let navToken = 0;
let cleaners = [];
let donorMenuOpen = false;

app.innerHTML = `
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="#/discover" aria-label="PawPulse home">
        <span class="brand-mark">${icon('paw')}</span>
        <span class="brand-text">
          <span class="brand-name">PawPulse</span>
          <span class="brand-sub">for PetFinder.my</span>
        </span>
      </a>
      <nav class="nav" aria-label="Primary">
        ${NAV_ITEMS.map(([key, label, href]) => `<a href="${href}" data-nav="${key}">${label}</a>`).join('')}
      </nav>
      <div class="header-right">
        <span class="demo-pill" title="Demo environment: data is synthetic and checkout is simulated."><i></i> Demo · simulated payments</span>
        <div class="donor-wrap">
          <button class="donor-btn" id="donor-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-label="Switch supporter profile"></button>
          <div id="donor-menu-slot"></div>
        </div>
      </div>
    </div>
  </header>
  <main id="view" class="view" tabindex="-1">
    <div class="loading"><span class="spinner"></span> Waking up PawPulse…</div>
  </main>
  <footer class="site-footer">
    <div class="wrap">
      <div class="footer-grid">
        <div>
          <a class="footer-brand" href="#/discover"><span class="brand-mark">${icon('paw')}</span><b>PawPulse</b></a>
          <p class="footer-about">An AI fundraising co-pilot for PetFinder.my, shelters and individual rescuers. Built for the Kaggle “PetFinder.my — AI Fur Good” hackathon.</p>
          <p class="footer-note" style="margin-top:10px">Original synthetic demo data. No PetFinder.my site, app or listing data was scraped or queried. Payments are simulated.</p>
        </div>
        <div class="footer-col">
          <h4>Product</h4>
          <a href="#/discover">Discover pets</a>
          <a href="#/squad">PawSquad missions</a>
          <a href="#/studio">Rescue Studio</a>
          <a href="#/autopilot">Campaign Autopilot</a>
        </div>
        <div class="footer-col">
          <h4>Evidence</h4>
          <a href="#/lab">AI Lab &amp; costs</a>
          <a href="#/models">Models &amp; validation</a>
          <a href="/docs" target="_blank" rel="noopener">API docs (OpenAPI)</a>
        </div>
        <div class="footer-col">
          <h4>How money moves</h4>
          <p class="footer-note">100% of every gift and match goes to the rescue. Optional 0 / 5 / 10% tips keep PawPulse free. Sponsors fund match pools and micro-gifts for verified actions.</p>
        </div>
      </div>
      <div class="footer-bottom">
        <span>PawPulse · demo build · simulated payments · no paid AI API calls</span>
        <span>Photos via Unsplash · Typeset in Fraunces &amp; Plus Jakarta Sans</span>
      </div>
    </div>
  </footer>
`;

/* ------------------------------------------------------------ donor chip */

function chipName(donor) {
  if (!donor) return '';
  // "Uncle Lim" is how he is known; everyone else goes by first name in the compact chip.
  return donor.name.startsWith('Uncle') ? donor.name : firstName(donor.name);
}

function renderDonorChip() {
  const btn = document.getElementById('donor-btn');
  if (!btn || !state.donor) return;
  const d = state.donor;
  btn.innerHTML = `
    ${avatar(d.name, d.id)}
    <span class="donor-btn-text"><b>${esc(chipName(d))}</b><span>${esc(d.label)}</span></span>
    ${icon('chevron-down')}
  `;
}

function renderDonorMenu() {
  const slot = document.getElementById('donor-menu-slot');
  if (!slot) return;
  if (!donorMenuOpen) {
    slot.innerHTML = '';
    return;
  }
  slot.innerHTML = `
    <div class="donor-menu" role="menu" aria-label="Choose a supporter profile">
      <div class="donor-menu-head">
        <b>Preview as a supporter</b>
        <span>Campaign order, recommended asks and PawSquad missions are personalised live for this profile.</span>
      </div>
      ${state.donors.map((d) => `
        <button type="button" class="donor-opt ${d.id === state.donorId ? 'selected' : ''}" role="menuitem" data-donor="${esc(d.id)}">
          ${avatar(d.name, d.id)}
          <span class="donor-opt-text"><b>${esc(d.name)}</b><span>${esc(d.label)} · ${esc(d.city)}</span></span>
          ${d.id === state.donorId ? icon('check') : ''}
        </button>`).join('')}
    </div>`;
}

function toggleDonorMenu(force) {
  donorMenuOpen = typeof force === 'boolean' ? force : !donorMenuOpen;
  const btn = document.getElementById('donor-btn');
  if (btn) btn.setAttribute('aria-expanded', String(donorMenuOpen));
  renderDonorMenu();
}

function closeDonorMenu() {
  if (donorMenuOpen) toggleDonorMenu(false);
}

function bindShell() {
  document.getElementById('donor-btn')?.addEventListener('click', (ev) => {
    ev.stopPropagation();
    toggleDonorMenu();
  });
  document.getElementById('donor-menu-slot')?.addEventListener('click', (ev) => {
    const opt = ev.target.closest('[data-donor]');
    if (opt) setDonor(opt.dataset.donor);
  });
  document.addEventListener('click', (ev) => {
    if (donorMenuOpen && !ev.target.closest('.donor-wrap')) closeDonorMenu();
  });
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && donorMenuOpen) closeDonorMenu();
  });
  // The skip link targets "#view"; intercept it so hash routing is not disturbed.
  document.addEventListener('click', (ev) => {
    const skip = ev.target.closest('.skip-link');
    if (!skip) return;
    ev.preventDefault();
    const view = document.getElementById('view');
    if (view) {
      view.focus({ preventScroll: true });
      view.scrollIntoView({ block: 'start' });
    }
  });
}

function setDonor(id) {
  if (!state.donors.some((d) => d.id === id)) return;
  if (id === state.donorId) {
    closeDonorMenu();
    return;
  }
  state.donorId = id;
  state.donor = state.donors.find((d) => d.id === id) || null;
  saveDonorId(id);
  renderDonorChip();
  closeDonorMenu();
  closeModal();
  renderRoute().then(() => {
    if (state.donor) toast(`Browsing as ${chipName(state.donor)} — asks and missions updated.`, 'info', 3200);
  });
}

/* ----------------------------------------------------------------- router */

function parseRoute() {
  const raw = (location.hash || '#/discover').replace(/^#\/?/, '');
  const [pathPart, queryPart] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean).map((s) => {
    try { return decodeURIComponent(s); } catch (err) { return s; }
  });
  return { segs, params: new URLSearchParams(queryPart || '') };
}

function resolveRoute() {
  const { segs } = parseRoute();
  const [first, second] = segs;
  if (!first || first === 'discover') return { nav: 'discover', render: renderDiscover };
  if (first === 'pet' && second) {
    return { nav: 'discover', render: (root, ctx) => renderCampaign(root, ctx, second) };
  }
  if (first === 'squad') return { nav: 'squad', render: renderSquad };
  if (first === 'studio') return { nav: 'studio', render: renderStudio };
  if (first === 'autopilot') return { nav: 'autopilot', render: renderAutopilot };
  if (first === 'lab') return { nav: 'lab', render: renderLab };
  if (first === 'models') return { nav: 'models', render: renderModels };
  return { nav: '', render: renderNotFound };
}

function setActiveNav(key) {
  document.querySelectorAll('[data-nav]').forEach((a) => {
    const active = a.dataset.nav === key;
    a.classList.toggle('active', active);
    if (active) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
}

function runCleaners() {
  const list = cleaners;
  cleaners = [];
  list.forEach((fn) => {
    try { fn(); } catch (err) { /* keep cleaning */ }
  });
}

function makeCtx(token) {
  return {
    get donorId() { return state.donorId; },
    get donor() { return state.donor; },
    get donors() { return state.donors; },
    setDonor,
    navigate(hash) {
      if (location.hash === hash) renderRoute();
      else location.hash = hash;
    },
    isCurrent() { return token === navToken; },
    onLeave(fn) { cleaners.push(fn); },
    debounce(fn, ms) {
      const d = debounce(fn, ms);
      cleaners.push(() => d.cancel());
      return d;
    },
    openDonorMenu() { toggleDonorMenu(true); },
  };
}

function errorPanelHTML(err) {
  const notFound = err && err.status === 404;
  return `
    <div class="wrap">
      <div class="card error-panel" style="margin-top:44px">
        <h2>${notFound ? 'We could not find that page' : 'Something went sideways'}</h2>
        <p>${esc(notFound ? 'The link may be out of date, or this campaign no longer exists.' : (err && err.message) || 'Please try again in a moment.')}</p>
        <div class="row wrap-row" style="justify-content:center">
          <button class="btn btn-ghost" data-retry type="button">${icon('refresh')} Try again</button>
          <a class="btn btn-primary" href="#/discover">Browse pets</a>
        </div>
      </div>
    </div>`;
}

async function renderNotFound(root) {
  root.innerHTML = `
    <div class="wrap">
      <div class="card error-panel" style="margin-top:44px">
        <h2>This trail went cold</h2>
        <p>The page you were looking for is not part of PawPulse. Try one of these instead.</p>
        <div class="row wrap-row" style="justify-content:center">
          <a class="btn btn-primary" href="#/discover">Discover pets</a>
          <a class="btn btn-ghost" href="#/studio">Rescue Studio</a>
          <a class="btn btn-ghost" href="#/models">Models &amp; validation</a>
        </div>
      </div>
    </div>`;
}

async function renderRoute() {
  const token = ++navToken;
  runCleaners();
  closeDonorMenu();
  const viewEl = document.getElementById('view');
  const resolved = resolveRoute();
  setActiveNav(resolved.nav);
  const ctx = makeCtx(token);
  try {
    await resolved.render(viewEl, ctx);
  } catch (err) {
    if (token !== navToken) return;
    viewEl.innerHTML = errorPanelHTML(err);
    viewEl.querySelector('[data-retry]')?.addEventListener('click', () => renderRoute());
  }
  if (token === navToken) {
    window.scrollTo(0, 0);
  }
}

async function boot() {
  bindShell();
  try {
    const data = await apiGet('/api/donors');
    state.donors = data.donors || [];
  } catch (err) {
    toast(err.message || 'Could not reach the PawPulse API.', 'err', 6000);
  }
  if (!state.donors.some((d) => d.id === state.donorId)) {
    state.donorId = (state.donors[0] && state.donors[0].id) || 'aisyah';
  }
  state.donor = state.donors.find((d) => d.id === state.donorId) || null;
  renderDonorChip();
  window.addEventListener('hashchange', renderRoute);
  await renderRoute();
}

boot();
