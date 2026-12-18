/* Campaign Autopilot: live draft scoring, counterfactual coaching, copy preview, publish. */

import {
  apiPost, apiUpload, clamp, copyText, esc, icon, money, toast,
} from './api.js';

const DEFAULTS = {
  pet_name: 'Pip',
  species: 'cat',
  breed: 'Tabby',
  age_months: 8,
  gender: 'Female',
  city: 'Penang',
  condition: 'injured',
  goal_amount: 650,
  story_notes: '',
  rescue_name: 'Island Paws Rescue',
  shelter_verified: true,
  shelter_followers: 1800,
  match_present: false,
  days_left: 10,
  photo_url: '/assets/pets/luna.jpg',
  photo_quality: 71.9,
  has_video: false,
};

const CITIES = ['Kuala Lumpur', 'Selangor', 'Penang', 'Johor', 'Perak', 'Sabah', 'Sarawak', 'Melaka', 'Negeri Sembilan', 'Pahang'];

const CONDITIONS = [
  ['injured', 'Injured or in pain'],
  ['critically_ill', 'Critically ill — emergency'],
  ['special_needs', 'Special needs'],
  ['senior', 'Senior pet'],
  ['healthy', 'Healthy — preventive care'],
];

/* Photo Check scores computed by the same heuristic the API uses (backend/copywriter.score_photo_bytes). */
const SAMPLES = [
  { url: '/assets/pets/luna.jpg', q: 71.9, label: 'Kitten reaching up' },
  { url: '/assets/pets/nala.jpg', q: 77.2, label: 'Black and white cat' },
  { url: '/assets/pets/taro.jpg', q: 79.3, label: 'Fluffy orange cat' },
  { url: '/assets/pets/coco.jpg', q: 88.4, label: 'Sunlit tabby' },
  { url: '/assets/pets/onyx.jpg', q: 70.6, label: 'Tiny kitten close-up' },
  { url: '/assets/pets/mochi.jpg', q: 72.1, label: 'Frenchie in a jumper' },
  { url: '/assets/pets/biscuit.jpg', q: 75.8, label: 'Golden with a flower' },
  { url: '/assets/pets/pumpkin.jpg', q: 80.6, label: 'Beagle on a walk' },
  { url: '/assets/pets/happy.jpg', q: 81.1, label: 'Shepherd at the beach' },
];

const APPLY_FIELD = { match: 'match_present', verify: 'shelter_verified', video: 'has_video' };
const RING_C = 2 * Math.PI * 50;

/* ------------------------------------------------------------- form HTML */

function toggleHTML(id, checked, label, hint = '') {
  return `
    <label class="toggle">
      <input type="checkbox" id="${id}" ${checked ? 'checked' : ''}>
      <span class="toggle-track"></span>
      <span>${label}${hint ? ` <span class="muted" style="font-weight:500">— ${hint}</span>` : ''}</span>
    </label>`;
}

function formHTML() {
  return `
  <div class="card form-card">
    <div class="row-between">
      <div>
        <h2 class="card-title">Tell us about the pet</h2>
        <p class="card-sub">Every field feeds the live preview on the right — no “Generate” button to press.</p>
      </div>
      <button class="btn btn-plain btn-sm" type="button" id="reset-btn">${icon('refresh')} Sample draft</button>
    </div>

    <div>
      <div class="form-section-title"><span class="fs-num">1</span> The pet</div>
      <div class="field-row">
        <div class="field">
          <label for="f-pet_name">Pet name</label>
          <input class="input" id="f-pet_name" type="text" maxlength="40" autocomplete="off" placeholder="e.g. Pip">
        </div>
        <div class="field">
          <label for="f-species">Species</label>
          <select class="select-input" id="f-species">
            <option value="cat">Cat</option>
            <option value="dog">Dog</option>
          </select>
        </div>
      </div>
      <div class="field-row field-row-3">
        <div class="field">
          <label for="f-breed">Breed</label>
          <input class="input" id="f-breed" type="text" maxlength="50" autocomplete="off">
        </div>
        <div class="field">
          <label for="f-age_months">Age <small>months</small></label>
          <input class="input" id="f-age_months" type="number" min="1" max="360" step="1" inputmode="numeric">
        </div>
        <div class="field">
          <label for="f-gender">Gender</label>
          <select class="select-input" id="f-gender">
            <option value="Female">Female</option>
            <option value="Male">Male</option>
            <option value="Unknown">Unknown</option>
          </select>
        </div>
      </div>
      <div class="field-row">
        <div class="field">
          <label for="f-city">Where the rescue is</label>
          <select class="select-input" id="f-city">${CITIES.map((c) => `<option value="${c}">${c}</option>`).join('')}</select>
        </div>
        <div class="field">
          <label for="f-condition">Main need <small>sets urgency &amp; theme</small></label>
          <select class="select-input" id="f-condition">${CONDITIONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select>
        </div>
      </div>
    </div>

    <div>
      <div class="form-section-title"><span class="fs-num">2</span> The need</div>
      <div class="field">
        <label for="f-goal_amount">Funding goal <small>RM 50 – 10,000</small></label>
        <div class="goal-row">
          <span class="prefix">RM</span>
          <input class="input" id="f-goal_amount" type="number" min="50" max="10000" step="10" inputmode="numeric">
        </div>
        <div class="goal-chips">
          ${[300, 500, 650, 1000, 1500].map((g) => `<button type="button" class="goal-chip" data-goal="${g}">RM ${g.toLocaleString('en-MY')}</button>`).join('')}
        </div>
      </div>
      <div class="field" style="margin-top:12px">
        <label for="f-days_left">Days to reach the goal <output class="range-val" id="days-val" for="f-days_left"></output></label>
        <input id="f-days_left" type="range" min="3" max="30" step="1">
      </div>
      <div class="field" style="margin-top:12px">
        <label for="f-story_notes">Notes from the rescuer <small id="notes-count">0 / 1200 · optional</small></label>
        <textarea class="textarea" id="f-story_notes" maxlength="1200" placeholder="One or two honest sentences in your own words — what happened, and what the pet is like today."></textarea>
      </div>
      <div style="margin-top:12px">
        ${toggleHTML('f-match_present', DEFAULTS.match_present, 'I have a 1:1 match partner', 'a sponsor doubles every gift')}
      </div>
    </div>

    <div>
      <div class="form-section-title"><span class="fs-num">3</span> The rescue</div>
      <div class="field">
        <label for="f-rescue_name">Rescue or shelter name</label>
        <input class="input" id="f-rescue_name" type="text" maxlength="60" autocomplete="off">
      </div>
      <div class="field-row">
        <div class="field">
          <label for="f-shelter_followers">Followers <small>public reach</small></label>
          <input class="input" id="f-shelter_followers" type="number" min="0" max="500000" step="50" inputmode="numeric">
        </div>
        <div class="field" style="justify-content:flex-end;padding-bottom:8px">
          ${toggleHTML('f-shelter_verified', DEFAULTS.shelter_verified, 'Verified rescue')}
        </div>
      </div>
    </div>

    <div>
      <div class="form-section-title"><span class="fs-num">4</span> Photo &amp; video</div>
      <div class="photo-grid" id="photo-grid" role="group" aria-label="Choose a cover photo">
        ${SAMPLES.map((s) => `
          <button type="button" class="photo-opt" data-photo-url="${s.url}" data-photo-q="${s.q}" title="${esc(s.label)}" aria-label="${esc(s.label)}">
            <img src="${s.url}" alt="" loading="lazy">
            <span class="photo-score">${Math.round(s.q)}</span>
          </button>`).join('')}
        <button type="button" class="photo-opt none" data-photo-url="" data-photo-q="45" title="No photo yet">
          <span><span>${icon('camera')}No photo yet</span></span>
        </button>
      </div>
      <div class="photo-actions">
        <input type="file" id="photo-file" accept="image/jpeg,image/png,image/webp" class="sr-only">
        <button class="btn btn-ghost btn-sm" type="button" id="upload-btn">${icon('upload')} Upload your own photo</button>
        <div class="row" id="upload-preview"></div>
      </div>
      <div class="photo-check" id="photo-check"></div>
      <p class="photo-note">Photo Check reads sharpness, exposure, contrast and colour saturation — a transparent heuristic, not a trained model. Bundled demo photos show their pre-computed score.</p>
      <div style="margin-top:8px">
        ${toggleHTML('f-has_video', DEFAULTS.has_video, 'I can add a 15-second clip', 'short video of the pet moving and eating')}
      </div>
    </div>
  </div>`;
}

function previewSkeleton() {
  return `
    <div class="card card-pad" style="display:flex;flex-direction:column;gap:14px">
      <div class="skeleton" style="height:122px;width:100%"></div>
      <div class="skeleton" style="height:16px;width:60%"></div>
      <div class="skeleton" style="height:16px;width:85%"></div>
      <div class="skeleton" style="height:54px;width:100%"></div>
      <div class="skeleton" style="height:120px;width:100%"></div>
    </div>`;
}

/* ------------------------------------------------------------ plan HTML */

function planHTML(plan) {
  const a = plan.assessment;
  const copy = plan.copy;
  const impact = plan.impact;
  const draft = plan.draft;
  const pctVal = Math.max(0, Math.min(100, Number(a.fundability_pct) || 0));
  const dash = (RING_C * pctVal) / 100;
  const inRange = copy.story_length >= 160 && copy.story_length <= 480;
  const tone = a.band;

  const adviceRows = (a.advice || []).map((adv) => {
    const field = APPLY_FIELD[adv.action];
    const canApply = field && !currentState[field];
    const lift = Number(adv.impact_pp) > 0 ? `+${Number(adv.impact_pp).toFixed(1)}pp` : 'steady';
    return `
      <div class="advice">
        <div class="advice-ic">${icon(adv.icon || 'sparkles')}</div>
        <div class="advice-body"><b>${esc(adv.title)}</b><span>${esc(adv.detail)}</span></div>
        <div class="advice-right">
          <span class="pp ${Number(adv.impact_pp) > 0 ? '' : 'zero'}">${lift}</span>
          ${canApply ? `<button type="button" class="advice-apply" data-apply="${field}">Apply</button>` : ''}
        </div>
      </div>`;
  }).join('');

  const milestone = a.milestone
    ? `<div class="milestone">
        ${icon('target')}
        <p><b>Goal coach:</b> ${esc(a.milestone.message)}</p>
        <button class="btn btn-ghost btn-sm" type="button" data-use-goal="${a.milestone.goal}">Use ${money(a.milestone.goal)} goal</button>
      </div>`
    : '';

  return `
    <div class="card fund-card">
      <div class="fund-ring tone-${esc(tone)}" role="img" aria-label="Predicted fundability ${pctVal}%">
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle class="ring-bg" cx="60" cy="60" r="50"></circle>
          <circle class="ring-fg" cx="60" cy="60" r="50" stroke-dasharray="${dash.toFixed(1)} ${RING_C.toFixed(1)}"></circle>
        </svg>
        <div class="fund-ring-num"><div><b>${Math.round(pctVal)}%</b><small>fundable</small></div></div>
      </div>
      <div class="fund-info">
        <div class="fund-label">Campaign Fundability prediction</div>
        <div class="row"><span class="pill band-${esc(tone)}">${esc(a.band_label)}</span><span class="pill pill-line">${esc(draft.pet_name)} · ${money(draft.goal_amount)}</span></div>
        <p class="fund-coach">${esc(a.coach_message)}</p>
        <p class="fund-model-note">Chance of reaching the goal within 14 days. Logistic model, AUC 0.70 on held-out campaigns — used for coaching and ranking, not as a verdict.</p>
      </div>
      ${milestone}
    </div>

    <div class="card card-pad advice-card">
      <div class="card-head">
        <h2 class="card-title">How to raise your odds</h2>
        <p class="card-sub">Counterfactual advice from the fundability model: each number is the predicted lift if you fix that one thing and keep the rest unchanged.</p>
      </div>
      <div class="advice-list">${adviceRows}</div>
    </div>

    <div class="card card-pad">
      <div class="card-head row-between">
        <div>
          <h2 class="card-title">Your appeal, written for mobile</h2>
          <p class="card-sub">Assembled by PawPulse’s template copywriter — no LLM, no per-word cost.</p>
        </div>
        <span class="char-meter ${inRange ? 'ok' : 'warn'}">${icon(inRange ? 'check' : 'info')} ${copy.story_length} chars · ${inRange ? 'in the 160–480 sweet spot' : 'aim for 160–480'}</span>
      </div>
      <h3 class="copy-headline">${esc(copy.headline)}</h3>
      <p class="copy-story">${esc(copy.story)}</p>
      <div class="copy-caption">
        <div class="copy-caption-head">
          <b>Share caption · WhatsApp / Facebook</b>
          <button type="button" class="btn btn-ghost btn-sm" data-copy-caption>${icon('copy')} Copy</button>
        </div>
        <p>${esc(copy.caption)}</p>
      </div>
    </div>

    <div class="card card-pad">
      <div class="card-head">
        <h2 class="card-title">Where the money goes</h2>
        <p class="card-sub">Auto-budgeted from the condition and goal. Change the goal and it re-balances.</p>
      </div>
      <div class="cost-list">
        ${(draft.cost_items || []).map((i) => `<div class="cost-row"><span>${esc(i.label)}</span><span class="dots"></span><b>${money(i.amount)}</b></div>`).join('')}
        <div class="cost-row total"><span>Total goal</span><span class="dots"></span><b>${money(draft.goal_amount)}</b></div>
      </div>
      <div class="impact-inline">${icon('coins')} RM ${impact.unit_price} = 1 ${esc(impact.unit_singular)} · RM ${impact.example_ask} = ${esc(impact.example_text)}</div>
    </div>

    <div class="card card-pad">
      <div class="publish-bar">
        <button class="btn btn-primary btn-lg" type="button" id="publish-btn">${icon('sparkles')} Publish ${esc(draft.pet_name)}’s campaign</button>
        <div class="publish-note">Goes live on this demo immediately with its own page and public ledger. No review queue, no real money.</div>
      </div>
    </div>`;
}

/* ------------------------------------------------------------------ view */

let currentState = { ...DEFAULTS };

export async function renderAutopilot(root, ctx) {
  currentState = { ...DEFAULTS };
  const state = currentState;
  let lastPlan = null;
  let planSeq = 0;
  let publishing = false;

  root.innerHTML = `
    <div class="page-head">
      <div class="wrap">
        <div class="head-row">
          <div>
            <span class="eyebrow">${icon('sparkles')} Campaign Autopilot</span>
            <h1>From a photo and a goal to a launch-ready appeal.</h1>
            <p class="lead">Answer a few questions and watch the right-hand side update live: predicted fundability, the fixes that move it most, a goal coach, a photo check and copy sized for mobile.</p>
          </div>
          <div class="row wrap-row">
            <a class="btn btn-ghost" href="#/studio">${icon('home')} Rescue Studio</a>
            <a class="btn btn-ghost" href="#/models">${icon('chart')} How the score works</a>
          </div>
        </div>
      </div>
    </div>

    <section class="section-tight">
      <div class="wrap">
        <div class="auto-grid">
          ${formHTML()}
          <div class="preview-col" id="preview-col">
            <div class="row-between" style="padding:0 6px">
              <span class="eyebrow">${icon('zap')} Live preview</span>
              <span class="preview-status" id="preview-status"></span>
            </div>
            <div class="preview-col" id="plan-preview" aria-live="polite">${previewSkeleton()}</div>
          </div>
        </div>
      </div>
    </section>`;

  const form = root.querySelector('.form-card');
  const preview = root.querySelector('#plan-preview');
  const statusEl = root.querySelector('#preview-status');
  const fileInput = root.querySelector('#photo-file');
  const uploadBtn = root.querySelector('#upload-btn');
  const uploadPreview = root.querySelector('#upload-preview');

  /* ------------------------------------------------------------ syncing */

  function syncGoalUI() {
    const input = root.querySelector('#f-goal_amount');
    if (input && document.activeElement !== input) input.value = state.goal_amount;
    root.querySelectorAll('[data-goal]').forEach((b) => {
      b.classList.toggle('selected', Number(b.dataset.goal) === Number(state.goal_amount));
    });
  }

  function updateNotesCounter() {
    const el = root.querySelector('#notes-count');
    if (el) el.textContent = `${String(state.story_notes || '').length} / 1200 · optional`;
  }

  function updateRangeLabels() {
    const el = root.querySelector('#days-val');
    if (el) el.textContent = `${state.days_left} days`;
  }

  function updatePhotoCheck() {
    const el = root.querySelector('#photo-check');
    if (!el) return;
    const pq = Number(state.photo_quality || 0);
    const cls = pq >= 78 ? 'ok' : pq < 65 ? 'low' : '';
    const verdict = pq >= 78
      ? 'great — bright, sharp and full of personality.'
      : pq >= 65
        ? 'decent. A brighter, closer face shot could add a few points.'
        : 'weak. Try a brighter, closer photo of the face.';
    el.className = `photo-check ${cls}`;
    el.innerHTML = `<b>${Math.round(pq)}</b><span><b style="font-family:var(--font-body);font-size:.76rem">Photo Check</b> · ${verdict}</span>`;
  }

  function syncForm() {
    const setVal = (id, val) => {
      const el = root.querySelector(`#${id}`);
      if (el) el.value = val;
    };
    setVal('f-pet_name', state.pet_name);
    setVal('f-species', state.species);
    setVal('f-breed', state.breed);
    setVal('f-age_months', state.age_months);
    setVal('f-gender', state.gender);
    setVal('f-city', state.city);
    setVal('f-condition', state.condition);
    setVal('f-goal_amount', state.goal_amount);
    setVal('f-story_notes', state.story_notes);
    setVal('f-rescue_name', state.rescue_name);
    setVal('f-shelter_followers', state.shelter_followers);
    setVal('f-days_left', state.days_left);
    const verified = root.querySelector('#f-shelter_verified');
    if (verified) verified.checked = Boolean(state.shelter_verified);
    const match = root.querySelector('#f-match_present');
    if (match) match.checked = Boolean(state.match_present);
    const video = root.querySelector('#f-has_video');
    if (video) video.checked = Boolean(state.has_video);
    root.querySelectorAll('.photo-opt').forEach((b) => {
      const url = b.dataset.photoUrl || null;
      b.classList.toggle('selected', url === (state.photo_url || null));
    });
    if (!String(state.photo_url || '').startsWith('/uploads/')) {
      uploadPreview.innerHTML = '';
    }
    syncGoalUI();
    updateNotesCounter();
    updateRangeLabels();
    updatePhotoCheck();
  }

  function readField(el) {
    switch (el.id) {
      case 'f-pet_name': state.pet_name = el.value; return true;
      case 'f-species': state.species = el.value; return true;
      case 'f-breed': state.breed = el.value; return true;
      case 'f-age_months': state.age_months = el.value === '' ? 0 : Number(el.value); return true;
      case 'f-gender': state.gender = el.value; return true;
      case 'f-city': state.city = el.value; return true;
      case 'f-condition': state.condition = el.value; return true;
      case 'f-goal_amount': state.goal_amount = el.value === '' ? 0 : Number(el.value); syncGoalUI(); return true;
      case 'f-story_notes': state.story_notes = el.value; updateNotesCounter(); return true;
      case 'f-rescue_name': state.rescue_name = el.value; return true;
      case 'f-shelter_followers': state.shelter_followers = el.value === '' ? 0 : Number(el.value); return true;
      case 'f-shelter_verified': state.shelter_verified = el.checked; return true;
      case 'f-match_present': state.match_present = el.checked; return true;
      case 'f-has_video': state.has_video = el.checked; return true;
      case 'f-days_left': state.days_left = Number(el.value) || 10; updateRangeLabels(); return true;
      default: return false;
    }
  }

  function payload() {
    const name = String(state.pet_name || '').trim() || 'This pet';
    const rescueRaw = String(state.rescue_name || '').trim();
    const rescue = rescueRaw.length >= 2 ? rescueRaw : 'Paws & Hearts Rescue';
    const notes = String(state.story_notes || '').slice(0, 1200);
    return {
      pet_name: name.slice(0, 40),
      species: state.species === 'dog' ? 'dog' : 'cat',
      breed: (String(state.breed || '').trim() || 'Mixed Breed').slice(0, 50),
      age_months: clamp(Math.round(Number(state.age_months) || 12), 1, 360),
      gender: ['Female', 'Male', 'Unknown'].includes(state.gender) ? state.gender : 'Unknown',
      city: CITIES.includes(state.city) ? state.city : 'Kuala Lumpur',
      condition: CONDITIONS.some(([v]) => v === state.condition) ? state.condition : 'special_needs',
      goal_amount: clamp(Number(state.goal_amount) || 500, 50, 10000),
      story_notes: notes,
      photo_url: state.photo_url || null,
      photo_quality: clamp(Number(state.photo_quality) || 60, 35, 98),
      has_video: Boolean(state.has_video),
      rescue_name: rescue.slice(0, 60),
      shelter_verified: Boolean(state.shelter_verified),
      shelter_followers: clamp(Math.round(Number(state.shelter_followers) || 0), 0, 500000),
      match_present: Boolean(state.match_present),
      days_left: clamp(Math.round(Number(state.days_left) || 10), 3, 30),
    };
  }

  /* ---------------------------------------------------------- plan calls */

  function setStatus(loading) {
    if (!statusEl) return;
    statusEl.innerHTML = loading
      ? `<span class="spinner"></span> Scoring draft…`
      : `${icon('check')} Up to date`;
  }

  async function runPlan() {
    const seq = ++planSeq;
    preview.classList.add('is-loading');
    setStatus(true);
    try {
      const plan = await apiPost('/api/ai/campaign-plan', payload());
      if (seq !== planSeq || !ctx.isCurrent()) return;
      lastPlan = plan;
      preview.innerHTML = planHTML(plan);
    } catch (err) {
      if (seq !== planSeq || !ctx.isCurrent()) return;
      preview.innerHTML = `
        <div class="card card-pad">
          <div class="callout warn">${icon('info')}<div><b>We could not score this draft.</b> ${esc(err.message || 'Check the form and try again.')}</div></div>
        </div>`;
    } finally {
      if (seq === planSeq && ctx.isCurrent()) {
        preview.classList.remove('is-loading');
        setStatus(false);
      }
    }
  }

  const schedulePlan = ctx.debounce(runPlan, 380);

  /* ------------------------------------------------------------- events */

  form.addEventListener('input', (ev) => {
    if (ev.target === fileInput) return;
    if (readField(ev.target)) schedulePlan();
  });
  form.addEventListener('change', (ev) => {
    if (ev.target === fileInput) return;
    if (readField(ev.target)) schedulePlan();
  });

  form.addEventListener('click', (ev) => {
    const goalChip = ev.target.closest('[data-goal]');
    if (goalChip) {
      state.goal_amount = Number(goalChip.dataset.goal);
      root.querySelector('#f-goal_amount').value = state.goal_amount;
      syncGoalUI();
      runPlan();
      return;
    }
    const photo = ev.target.closest('.photo-opt');
    if (photo) {
      state.photo_url = photo.dataset.photoUrl || null;
      state.photo_quality = Number(photo.dataset.photoQ) || 45;
      root.querySelectorAll('.photo-opt').forEach((b) => b.classList.toggle('selected', b === photo));
      if (state.photo_url && state.photo_url.startsWith('/uploads/')) {
        uploadPreview.innerHTML = `<img src="${esc(state.photo_url)}" alt="" style="width:46px;height:36px;object-fit:cover;border-radius:9px;border:1px solid var(--line)"><span class="small muted" style="font-weight:600">Your upload · ${Math.round(state.photo_quality)}/100</span>`;
      } else {
        uploadPreview.innerHTML = '';
      }
      updatePhotoCheck();
      runPlan();
    }
  });

  root.querySelector('#reset-btn')?.addEventListener('click', () => {
    Object.assign(state, DEFAULTS);
    uploadPreview.innerHTML = '';
    fileInput.value = '';
    syncForm();
    runPlan();
    toast('Sample draft restored.', 'info', 2400);
  });

  uploadBtn?.addEventListener('click', () => fileInput.click());
  fileInput?.addEventListener('change', async () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      toast('That photo is larger than 5 MB. Please choose a smaller one.', 'err');
      fileInput.value = '';
      return;
    }
    uploadBtn.disabled = true;
    uploadBtn.classList.add('is-busy');
    uploadBtn.innerHTML = `<span class="spinner"></span> Checking photo…`;
    try {
      const res = await apiUpload('/api/uploads/photo', file);
      if (!ctx.isCurrent()) return;
      state.photo_url = res.photo_url;
      state.photo_quality = res.photo_quality;
      root.querySelectorAll('.photo-opt').forEach((b) => b.classList.remove('selected'));
      uploadPreview.innerHTML = `<img src="${esc(res.photo_url)}" alt="" style="width:46px;height:36px;object-fit:cover;border-radius:9px;border:1px solid var(--line)"><span class="small muted" style="font-weight:600">Your upload · ${res.photo_quality}/100 · ${res.size_kb} KB</span>`;
      updatePhotoCheck();
      runPlan();
      toast(`Photo uploaded and resized to 1200×900 — Photo Check scored it ${res.photo_quality}/100.`, 'ok');
    } catch (err) {
      if (ctx.isCurrent()) toast(err.message || 'That photo could not be uploaded.', 'err', 5400);
    } finally {
      if (ctx.isCurrent()) {
        uploadBtn.disabled = false;
        uploadBtn.classList.remove('is-busy');
        uploadBtn.innerHTML = `${icon('upload')} Upload your own photo`;
        fileInput.value = '';
      }
    }
  });

  preview.addEventListener('click', async (ev) => {
    const useGoal = ev.target.closest('[data-use-goal]');
    if (useGoal) {
      state.goal_amount = Number(useGoal.dataset.useGoal);
      const input = root.querySelector('#f-goal_amount');
      if (input) input.value = state.goal_amount;
      syncGoalUI();
      runPlan();
      toast(`Goal set to ${money(state.goal_amount)} — re-scoring.`, 'info', 2600);
      return;
    }
    const applyBtn = ev.target.closest('[data-apply]');
    if (applyBtn) {
      const field = applyBtn.dataset.apply;
      if (field && field in state) {
        state[field] = true;
        syncForm();
        runPlan();
        toast('Applied — re-scoring with that fix in place.', 'ok', 2600);
      }
      return;
    }
    const copyBtn = ev.target.closest('[data-copy-caption]');
    if (copyBtn) {
      if (!lastPlan) return;
      const ok = await copyText(lastPlan.copy.caption);
      toast(ok ? 'Caption copied — ready for WhatsApp or Facebook.' : 'Could not copy automatically. Select the caption text instead.', ok ? 'ok' : 'info');
      return;
    }
    if (ev.target.closest('#publish-btn')) publish();
  });

  async function publish() {
    if (publishing || !lastPlan) return;
    const btn = root.querySelector('#publish-btn');
    publishing = true;
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = `<span class="spinner light"></span> Publishing…`;
    }
    try {
      const body = { ...payload(), headline: lastPlan.copy.headline, story: lastPlan.copy.story, caption: lastPlan.copy.caption };
      const res = await apiPost('/api/campaigns', body);
      toast(`${res.campaign.pet_name}’s campaign is live! Share it with your supporters.`, 'ok', 4600);
      ctx.navigate(`#/pet/${res.campaign.id}`);
    } catch (err) {
      publishing = false;
      if (ctx.isCurrent() && btn) {
        btn.disabled = false;
        btn.innerHTML = `${icon('sparkles')} Publish ${esc((lastPlan && lastPlan.draft.pet_name) || 'pet')}’s campaign`;
      }
      toast(err.message || 'Publishing failed. Please try again.', 'err', 5600);
    }
  }

  syncForm();
  await runPlan();
}
