/* Shared browser helpers: fetch wrapper, formatting, icons, toast, modal. */

export class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

function detailMessage(payload, fallback) {
  if (!payload) return fallback;
  if (typeof payload.detail === 'string') return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail.length) {
    const first = payload.detail[0];
    // Pydantic errors: loc is an array of path segments; strip the leading "body".
    const loc = Array.isArray(first.loc) ? first.loc.filter((p) => p !== 'body').join('.') : '';
    return loc ? `${loc}: ${first.msg}` : String(first.msg || fallback);
  }
  return fallback;
}

async function request(path, options) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (err) {
    throw new ApiError('Network hiccup — please check your connection and try again.', 0, null);
  }
  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const payload = isJson ? await res.json().catch(() => null) : null;
  if (!res.ok) {
    throw new ApiError(detailMessage(payload, `Request failed (${res.status})`), res.status, payload);
  }
  return payload;
}

export function apiGet(path, { signal } = {}) {
  return request(path, { method: 'GET', headers: { Accept: 'application/json' }, signal });
}

export function apiPost(path, body) {
  return request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body ?? {}),
  });
}

export function apiUpload(path, file) {
  const fd = new FormData();
  fd.append('file', file);
  return request(path, { method: 'POST', body: fd, headers: { Accept: 'application/json' } });
}

/* ------------------------------------------------------------------ text */

export function esc(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function icon(name, cls = '') {
  return `<svg class="icon ${cls}" aria-hidden="true" focusable="false"><use href="#i-${name}"></use></svg>`;
}

export function money(value, { cents = false } = {}) {
  const num = Number(value) || 0;
  const needsCents = cents || Math.abs(num - Math.round(num)) > 0.004;
  const digits = needsCents ? 2 : 0;
  return `RM ${num.toLocaleString('en-MY', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export function compact(n) {
  const num = Number(n) || 0;
  if (Math.abs(num) >= 1_000_000) return `${(num / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (Math.abs(num) >= 10_000) return `${(num / 1000).toFixed(0)}k`;
  return num.toLocaleString('en-MY');
}

export function pct(fraction, digits = 0) {
  return `${(Number(fraction) * 100).toFixed(digits)}%`;
}

export function initialsOf(name) {
  return String(name || '?')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase();
}

export function avatarClass(seed) {
  const str = String(seed || '');
  let h = 0;
  for (let i = 0; i < str.length; i += 1) h = (h * 31 + str.charCodeAt(i)) % 9973;
  return `av-${h % 5}`;
}

export function avatar(name, seed, cls = '') {
  return `<span class="avatar ${avatarClass(seed || name)} ${cls}" aria-hidden="true">${esc(initialsOf(name))}</span>`;
}

export function timeAgo(iso) {
  if (!iso) return '';
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return '';
  const secs = Math.max(0, (Date.now() - then.getTime()) / 1000);
  if (secs < 60) return 'just now';
  if (secs < 3600) return `${Math.floor(secs / 60)}m ago`;
  if (secs < 86400) return `${Math.floor(secs / 3600)}h ago`;
  if (secs < 86400 * 7) return `${Math.floor(secs / 86400)}d ago`;
  return then.toLocaleDateString('en-MY', { day: 'numeric', month: 'short' });
}

/** Mirrors backend copywriter.format_impact exactly. */
export function formatImpact(amount, unitPrice, singular, plural) {
  const units = Number(amount) / Math.max(Number(unitPrice), 1e-6);
  let label;
  let unitText;
  if (Math.abs(units - 1) < 0.06) {
    label = singular;
    unitText = '1';
  } else if (units >= 10) {
    label = plural;
    unitText = units.toLocaleString('en-MY', { maximumFractionDigits: 0 });
  } else {
    label = plural;
    unitText = units.toFixed(1).replace(/\.0$/, '');
  }
  return `${unitText} ${label}`;
}

/** "Aisyah Rahman" -> "Aisyah" */
export function firstName(name) {
  return String(name || '').trim().split(/\s+/)[0] || 'friend';
}

export function newIdemKey() {
  if (window.crypto?.randomUUID) return `pp-${window.crypto.randomUUID()}`;
  return `pp-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

export function debounce(fn, ms = 250) {
  let t;
  const wrapped = (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
  wrapped.cancel = () => clearTimeout(t);
  return wrapped;
}

export function clamp(n, lo, hi) {
  return Math.max(lo, Math.min(hi, n));
}

/* ------------------------------------------------------------- clipboard */

export async function copyText(text) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch (err) { /* fall through to legacy path */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch (err) {
    return false;
  }
}

/* ----------------------------------------------------------------- toast */

export function toast(message, type = 'ok', ms = 4200) {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  const ic = type === 'err' ? 'info' : type === 'info' ? 'info' : 'check';
  el.innerHTML = `${icon(ic)}<div>${esc(message)}</div>`;
  root.appendChild(el);
  const remove = () => {
    el.classList.add('out');
    setTimeout(() => el.remove(), 240);
  };
  const timer = setTimeout(remove, ms);
  el.addEventListener('click', () => {
    clearTimeout(timer);
    remove();
  });
}

/* ----------------------------------------------------------------- modal */

let modalCleanup = null;

export function closeModal() {
  const root = document.getElementById('modal-root');
  if (!root) return;
  const backdrop = root.firstElementChild;
  if (!backdrop) return;
  if (modalCleanup) {
    modalCleanup();
    modalCleanup = null;
  }
  backdrop.remove();
  document.body.style.overflow = '';
}

export function openModal(html, { wide = false, label = 'Dialog', onClose = null } = {}) {
  closeModal();
  const root = document.getElementById('modal-root');
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `<div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true" aria-label="${esc(label)}">
      <button class="modal-x" type="button" aria-label="Close dialog">${icon('x')}</button>
      ${html}
    </div>`;
  root.appendChild(backdrop);
  document.body.style.overflow = 'hidden';

  const previousFocus = document.activeElement;
  const onKey = (ev) => {
    if (ev.key === 'Escape') {
      ev.preventDefault();
      closeModal();
    }
  };
  const onBackdrop = (ev) => {
    if (ev.target === backdrop) closeModal();
  };
  const onClick = (ev) => {
    if (ev.target.closest('.modal-x') || ev.target.closest('[data-modal-close]')) {
      ev.preventDefault();
      closeModal();
    }
  };
  document.addEventListener('keydown', onKey);
  backdrop.addEventListener('mousedown', onBackdrop);
  backdrop.addEventListener('click', onClick);
  modalCleanup = () => {
    document.removeEventListener('keydown', onKey);
    backdrop.removeEventListener('mousedown', onBackdrop);
    backdrop.removeEventListener('click', onClick);
    if (previousFocus && typeof previousFocus.focus === 'function') {
      try { previousFocus.focus({ preventScroll: true }); } catch (err) { /* ignore */ }
    }
    if (typeof onClose === 'function') onClose();
  };
  const focusTarget = backdrop.querySelector('[data-autofocus]') || backdrop.querySelector('.modal-x');
  if (focusTarget) setTimeout(() => focusTarget.focus({ preventScroll: true }), 30);
  return backdrop.querySelector('.modal');
}

/* ------------------------------------------------------------ local state */

export function loadDonorId() {
  try {
    return window.localStorage.getItem('pawpulse.donor') || 'aisyah';
  } catch (err) {
    return 'aisyah';
  }
}

export function saveDonorId(id) {
  try {
    window.localStorage.setItem('pawpulse.donor', id);
  } catch (err) { /* storage unavailable: ignore */ }
}
