/* VibeRef — web interface (plain JavaScript, no dependency). Strings: i18n.js */
'use strict';

// ------------------------------------------------------------------ helpers

const $ = (sel, root = document) => root.querySelector(sel);

/** Build a DOM element: el('div', {class: 'x', onclick: fn}, 'text', child, [children]) */
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2), v);
    else if (k === 'class') node.className = v;
    else if (k === 'value') node.value = v;
    else if (k === 'checked') node.checked = !!v;
    else if (v === true) node.setAttribute(k, '');
    else node.setAttribute(k, v);
  }
  append(node, children);
  return node;
}

/** Append children (nested arrays flattened, null/false skipped, strings as text). */
function append(node, c) {
  if (c === null || c === undefined || c === false) return;
  if (Array.isArray(c)) c.forEach((x) => append(node, x));
  else node.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
}

/** Replace the content of a node. */
function fill(node, ...children) {
  node.replaceChildren();
  append(node, children);
  return node;
}

function mount(...nodes) {
  $('#view').classList.remove('view-wide');
  fill($('#view'), nodes);
  window.scrollTo(0, 0);
}

function toast(message, kind = 'ok') {
  const box = el('div', { class: 'toast toast-' + kind }, message);
  $('#toasts').appendChild(box);
  setTimeout(() => box.classList.add('toast-hide'), kind === 'error' ? 6000 : 3000);
  setTimeout(() => box.remove(), kind === 'error' ? 6600 : 3600);
}

function fmtSize(bytes) {
  if (bytes == null) return '';
  if (bytes < 1024) return t('size_b', { n: bytes });
  if (bytes < 1024 * 1024) return t('size_kb', { n: (bytes / 1024).toFixed(0) });
  return t('size_mb', { n: (bytes / 1024 / 1024).toFixed(1) });
}

function parseTagInput(text) {
  const out = [];
  (text || '').split(',').forEach((part) => {
    const tag = part.trim().replace(/\s+/g, ' ').toLowerCase();
    if (tag && !out.includes(tag)) out.push(tag);
  });
  return out;
}

function tagHue(name) {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
}

function tagChip(name, opts = {}) {
  return el('span', { class: 'tag' + (opts.active ? ' tag-active' : '') + (opts.onclick ? ' tag-click' : ''),
    style: `--h:${tagHue(name)}`, title: opts.title || null, onclick: opts.onclick || null },
  name, opts.count !== undefined ? el('span', { class: 'tag-count' }, opts.count) : null,
  opts.onremove ? el('button', { type: 'button', class: 'tag-x', title: t('remove_label'), 'aria-label': t('remove_label') + ' ' + name,
    onclick: (e) => { e.stopPropagation(); opts.onremove(); } }, '×') : null);
}

const PLUS_ICON = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>';
const MINUS_ICON = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M5 12h14"/></svg>';

/** One tag typed by the user, normalized like the server does (null if invalid). */
function normalizeTag(text) {
  const tag = (text || '').trim().replace(/\s+/g, ' ').toLowerCase();
  return tag && tag.length <= 50 && !tag.includes(',') ? tag : null;
}

/**
 * Tag drop-down, framed like the language / theme menus, listing the tags with their colours.
 * opts: { label, icon: 'plus' | 'minus', options: () => [tag names], allowNew: bool, onPick: (name) => void }
 */
function tagPicker(opts) {
  const search = el('input', { type: 'text', class: 'tag-picker-search', autocomplete: 'off',
    placeholder: t(opts.allowNew ? 'tag_filter_or_new' : 'tag_filter'), 'aria-label': opts.label });
  const list = el('div', { class: 'tag-picker-list', role: 'listbox' });
  const icon = el('span', { class: 'pref-icon', 'aria-hidden': 'true' });
  icon.innerHTML = opts.icon === 'minus' ? MINUS_ICON : PLUS_ICON; // static icons
  const chevron = el('span', { class: 'pref-chevron', 'aria-hidden': 'true' });
  chevron.innerHTML = CHEVRON_ICON; // static icon
  const details = el('details', { class: 'dropdown tag-picker' },
    el('summary', { class: 'pref' }, icon, el('span', { class: 'pref-label' }, opts.label), chevron),
    el('div', { class: 'dropdown-menu tag-picker-menu' }, search, list));

  function pick(name) {
    opts.onPick(name);
    search.value = '';
    details.open = false;
  }

  function candidates() {
    const q = (search.value || '').trim().replace(/\s+/g, ' ').toLowerCase();
    const names = opts.options().filter((n) => !q || n.includes(q));
    const created = opts.allowNew ? normalizeTag(search.value) : null;
    return { names, created: created && !opts.options().includes(created) && !names.includes(created) ? created : null };
  }

  function render() {
    const { names, created } = candidates();
    fill(list,
      names.map((n) => el('button', { type: 'button', class: 'tag-picker-item', role: 'option', onclick: () => pick(n) }, tagChip(n))),
      created ? el('button', { type: 'button', class: 'tag-picker-item tag-picker-new', onclick: () => pick(created) },
        el('span', { class: 'muted small' }, t('tag_create')), tagChip(created)) : null,
      !names.length && !created ? el('div', { class: 'muted small tag-picker-empty' }, t(opts.allowNew ? 'tag_none_type' : 'tag_none')) : null);
  }

  search.addEventListener('input', render);
  search.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const { names, created } = candidates();
      if (created) pick(created);
      else if (names.length) pick(names[0]);
    } else if (e.key === 'Escape') {
      e.stopPropagation(); // close the menu, not the dialog around it
      details.open = false;
    }
  });
  // open / close by hand so the search field gets the focus at once (no typed character is lost)
  details.querySelector('summary').addEventListener('click', (e) => {
    e.preventDefault();
    const open = !details.open;
    document.querySelectorAll('details.dropdown[open]').forEach((d) => { if (d !== details) d.open = false; });
    details.open = open;
    if (open) { render(); search.focus(); }
  });
  return details;
}

/** Several tags chosen with a tagPicker, shown as removable chips. .values() gives the list. */
function tagSelection(opts) {
  const chosen = [];
  const chips = el('div', { class: 'tags-line tag-selection' });
  const render = () => fill(chips, chosen.length ? chosen.map((n) => tagChip(n, { onremove: () => { chosen.splice(chosen.indexOf(n), 1); render(); } }))
    : el('span', { class: 'muted small' }, t('tag_none_chosen')));
  const picker = tagPicker(Object.assign({}, opts, {
    options: () => opts.options().filter((n) => !chosen.includes(n)),
    onPick: (n) => { if (!chosen.includes(n)) chosen.push(n); render(); },
  }));
  render();
  return { node: el('div', { class: 'tag-field' }, picker, chips), values: () => chosen.slice() };
}

function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = el('a', { href: url, download: filename });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Page URL of a reference: #/ref/<BibTeX key> */
function refHref(citekey) {
  return '#/ref/' + encodeURIComponent(citekey);
}

/** Address of the PDF of a reference: /pdf/<BibTeX key>.pdf */
function pdfHref(citekey, download) {
  return '/pdf/' + encodeURIComponent(citekey) + '.pdf' + (download ? '?download=1' : '');
}

/** Same rule as the server (storage.safe_filename): key -> file name without odd characters */
function safeFilename(citekey) {
  return citekey.replace(/[^\p{L}\p{N}_.+-]/gu, '_').replace(/^[._]+|[._]+$/g, '') || 'ref';
}

/** PDF upload with progress. Resolves with the server answer, rejects with an Error (translated message). */
function uploadPdfFile(refId, file, onProgress) {
  return new Promise((resolve, reject) => {
    const fd = new FormData();
    fd.append('file', file);
    const xhr = new XMLHttpRequest(); // XMLHttpRequest rather than fetch, for the progress events
    xhr.open('PUT', `/api/refs/${refId}/pdf`);
    xhr.setRequestHeader('X-Requested-With', 'viberef');
    xhr.setRequestHeader('X-Lang', LANG);
    xhr.upload.onprogress = (e) => { if (e.lengthComputable && onProgress) onProgress((100 * e.loaded) / e.total); };
    xhr.onload = () => {
      if (xhr.status === 200) return resolve(JSON.parse(xhr.responseText));
      let msg = t('upload_failed');
      try { msg = JSON.parse(xhr.responseText).detail || msg; } catch (e) { /* not json */ }
      reject(new Error(msg));
    };
    xhr.onerror = () => reject(new Error(t('upload_failed')));
    xhr.send(fd);
  });
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast(t('copied'));
  } catch (e) {
    toast(t('copy_failed'), 'error');
  }
}

function debounce(fn, ms) {
  let timer;
  return (...a) => { clearTimeout(timer); timer = setTimeout(() => fn(...a), ms); };
}

// ------------------------------------------------------------ theme, language

const THEMES = ['auto', 'light', 'dark'];
const THEME_ICON = {
  auto: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg>',
  light: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  dark: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>',
};
const CHEVRON_ICON = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
const LANG_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>';

function currentTheme() {
  const th = document.documentElement.dataset.theme;
  return th === 'light' || th === 'dark' ? th : 'auto';
}

function setTheme(mode) {
  if (mode === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = mode;
  try {
    if (mode === 'auto') localStorage.removeItem('viberef-theme');
    else localStorage.setItem('viberef-theme', mode);
  } catch (e) { /* no storage */ }
  document.querySelectorAll('.theme-select').forEach((sel) => {
    sel.value = mode;
    sel.previousSibling.innerHTML = THEME_ICON[mode]; // static icon
  });
}

/** Drop-down list with an icon in front: [icon | select] */
function prefSelect(cls, iconHtml, title, options, value, onchange) {
  const icon = el('span', { class: 'pref-icon', 'aria-hidden': 'true' });
  icon.innerHTML = iconHtml; // static icons
  const sel = el('select', { class: 'pref-select ' + cls, title, 'aria-label': title, onchange: () => onchange(sel.value) },
    options.map(([v, label]) => el('option', { value: v }, label)));
  sel.value = value;
  const chevron = el('span', { class: 'pref-chevron', 'aria-hidden': 'true' });
  chevron.innerHTML = CHEVRON_ICON; // static icon
  return el('label', { class: 'pref' }, icon, sel, chevron);
}

function themeSelect() {
  const mode = currentTheme();
  return prefSelect('theme-select', THEME_ICON[mode], t('theme_label') + ' — Auto' + t('theme_system'),
    THEMES.map((m) => [m, t('theme_' + m)]), mode, setTheme);
}

/** choice: a language code, or 'auto' to follow the system (English if VibeRef does not have it) */
function setLang(choice) {
  try {
    if (choice === 'auto') localStorage.removeItem('viberef-lang');
    else localStorage.setItem('viberef-lang', choice);
  } catch (e) { /* no storage */ }
  LANG = detectLang();
  document.documentElement.lang = LANG;
  applyStaticTexts();
  if (state.me) route(); else showLogin(loginMode);
}

function langSelect() {
  return prefSelect('lang-select', LANG_ICON, t('lang_label') + ' — Auto' + t('theme_system'),
    [['auto', t('lang_auto')]].concat(Object.keys(I18N).map((code) => [code, I18N[code]._name])), langChoice(), setLang);
}

/** Texts of index.html (top bar) */
function applyStaticTexts() {
  document.querySelector('[data-nav="list"]').textContent = t('nav_refs');
  document.querySelector('[data-nav="add"]').textContent = t('nav_add');
  document.querySelector('[data-nav="admin"]').textContent = t('nav_admin');
  document.querySelector('[data-nav="manage"]').textContent = t('nav_manage');
  $('#logout').textContent = t('logout');
  $('#menu-account').textContent = t('my_account');
  renderPrefs();
}

/** Top bar, right: [news bell] [language] [theme] */
function renderPrefs() {
  fill($('#prefs-slot'), state.me ? newsBell() : null, langSelect(), themeSelect());
  if (state.me) renderNewsBadge();
}

// ---------------------------------------------------------------------- API

class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

async function api(method, path, body, opts = {}) {
  const init = { method, credentials: 'same-origin', headers: { 'X-Requested-With': 'viberef', 'X-Lang': LANG } };
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  const res = await fetch(path, init);
  if (res.status === 401 && !opts.noRedirect) {
    state.me = null;
    showLogin();
    throw new ApiError(401, t('session_expired'));
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') msg = data.detail;
      else if (Array.isArray(data.detail)) msg = data.detail.map((d) => d.msg).join(' ; ');
    } catch (e) { /* not json */ }
    throw new ApiError(res.status, msg);
  }
  if (opts.blob) return res.blob();
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

function fail(e) {
  if (e && e.status === 401) return;
  toast(e && e.message ? e.message : String(e), 'error');
}

// -------------------------------------------------------------------- state

const state = {
  me: null,
  config: null,
  refs: null,        // cached list
  filter: { q: '', tags: [], mode: 'any', untagged: false, pdfOnly: false, noPdf: false, readOnly: false, unreadOnly: false, sort: 'added', dir: -1, page: 0 },
  selected: new Set(),
};

const PAGE_SIZES = [10, 25, 50, 100, 200];
const LINK_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>';

/** Columns of the list ("title" is always shown). */
const COLUMNS = ['read', 'pdf', 'link', 'year', 'authors', 'title', 'tags', 'key', 'owner', 'added'];

function loadPref(key, fallback) {
  try { const v = JSON.parse(localStorage.getItem(key)); return v === null ? fallback : v; } catch (e) { return fallback; }
}

function savePref(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* ignore */ }
}

const prefs = {
  hiddenColumns: new Set(loadPref('viberef-hidden-columns', [])),
  pageSize: PAGE_SIZES.includes(loadPref('viberef-page-size', 50)) ? loadPref('viberef-page-size', 50) : 50,
};

function colVisible(id) {
  return id === 'title' || !prefs.hiddenColumns.has(id);
}

// close the drop-down menus (<details class="dropdown">) when clicking elsewhere
document.addEventListener('click', (e) => {
  document.querySelectorAll('details.dropdown[open]').forEach((d) => { if (!d.contains(e.target)) d.open = false; });
});
let loginMode = 'login';

// ------------------------------------------------------------------- router

function route() {
  if (!state.me) return;
  const hash = location.hash.replace(/^#/, '') || '/';
  const parts = hash.split('/').filter(Boolean);
  document.querySelectorAll('[data-nav]').forEach((a) => a.classList.remove('active'));
  const nav = (name) => {
    const a = document.querySelector(`[data-nav="${name}"]`);
    if (a) a.classList.add('active');
    // pages of the account menu: highlight the account name
    $('#user-menu > summary').classList.toggle('active', name === 'account' || name === 'manage');
  };
  if (parts[0] === 'ref' && parts[1]) {
    nav('list');
    // everything after #/ref/ is the (URL-encoded) BibTeX key
    let key = hash.slice('/ref/'.length);
    try { key = decodeURIComponent(key); } catch (e) { /* keep as is */ }
    return viewRef(key);
  }
  if (parts[0] === 'add') { nav('add'); return viewAdd(); }
  if (parts[0] === 'admin' && state.me.role === 'admin') { nav('admin'); return viewAdmin(parts[1] || 'access'); }
  if (parts[0] === 'account') { nav('account'); return viewAccount(); }
  if (parts[0] === 'manage') { nav('manage'); return viewManage(); }
  nav('list');
  return viewList();
}

window.addEventListener('hashchange', () => {
  document.querySelectorAll('details.dropdown[open]').forEach((d) => { d.open = false; });
  route();
  refreshNews();
});
// "Auto" language: follow a change of the system / browser language
window.addEventListener('languagechange', () => { if (langChoice() === 'auto') setLang('auto'); });

async function start() {
  try {
    state.config = await api('GET', '/api/config', undefined, { noRedirect: true });
  } catch (e) {
    state.config = { allow_registration: false, doi_lookup: true, max_pdf_mb: 250, min_password: 8 };
  }
  LANG = detectLang();
  document.documentElement.lang = LANG;
  applyStaticTexts();
  try {
    state.me = await api('GET', '/api/me', undefined, { noRedirect: true });
    showApp();
  } catch (e) {
    showLogin();
  }
}

function showApp() {
  $('#topbar').hidden = false;
  $('#nav-admin').hidden = state.me.role !== 'admin';
  $('#nav-manage').hidden = !(state.me.managed_tags || []).length;
  renderPrefs();
  startNews();
  $('#nav-user').textContent = state.me.full_name || state.me.username;
  route();
}

$('#logout').addEventListener('click', async () => {
  $('#user-menu').open = false;
  try { await api('POST', '/api/logout'); } catch (e) { /* ignore */ }
  state.me = null;
  state.refs = null;
  state.selected.clear();
  stopNews();
  showLogin();
});

// -------------------------------------------------------------------- login

function showLogin(mode = 'login') {
  loginMode = mode;
  $('#topbar').hidden = true;
  const err = el('p', { class: 'form-error', hidden: true });
  const user = el('input', { name: 'username', autocomplete: 'username', required: true });
  const pass = el('input', { name: 'password', type: 'password', required: true,
    autocomplete: mode === 'login' ? 'current-password' : 'new-password' });
  const fullName = el('input', { name: 'full_name', autocomplete: 'name' });
  const email = el('input', { name: 'email', type: 'email', autocomplete: 'email' });
  const submit = el('button', { class: 'btn btn-primary btn-block', type: 'submit' },
    mode === 'login' ? t('sign_in') : t('create_my_account'));

  const logo = el('span', { class: 'login-logo' });
  logo.innerHTML = $('.brand svg').outerHTML; // logo statique de index.html

  const form = el('form', { class: 'login-card', onsubmit: async (e) => {
    e.preventDefault();
    err.hidden = true;
    submit.disabled = true;
    try {
      if (mode === 'login') {
        await api('POST', '/api/login', { username: user.value, password: pass.value }, { noRedirect: true });
      } else {
        await api('POST', '/api/register', { username: user.value, password: pass.value, full_name: fullName.value, email: email.value }, { noRedirect: true });
      }
      state.me = await api('GET', '/api/me');
      if (!location.hash || location.hash === '#/login') location.hash = '#/';
      showApp();
    } catch (ex) {
      err.textContent = ex.message;
      err.hidden = false;
    } finally {
      submit.disabled = false;
    }
  } },
  el('div', { class: 'login-brand' }, logo, el('h1', {}, 'VibeRef')),
  el('p', { class: 'muted login-sub' }, mode === 'login' ? t('tagline') : t('new_account')),
  el('label', {}, t('username'), user),
  mode === 'register' ? el('label', {}, t('full_name_opt'), fullName) : null,
  mode === 'register' ? el('label', {}, t('email_opt'), email) : null,
  el('label', {}, t('password'), pass),
  mode === 'register' ? el('p', { class: 'hint' }, t('register_hint', { n: state.config.min_password })) : null,
  err, submit,
  state.config.allow_registration
    ? el('p', { class: 'login-switch' }, mode === 'login'
      ? el('a', { href: '#', onclick: (e) => { e.preventDefault(); showLogin('register'); } }, t('create_account'))
      : el('a', { href: '#', onclick: (e) => { e.preventDefault(); showLogin('login'); } }, t('have_account')))
    : null);
  mount(el('div', { class: 'login-prefs' }, langSelect(), themeSelect()), el('div', { class: 'login-wrap' }, form));
  setTimeout(() => user.focus(), 50);
}

// --------------------------------------------------------------- list view

async function loadRefs(force) {
  if (!state.refs || force) state.refs = await api('GET', '/api/refs');
  return state.refs;
}

function filteredRefs() {
  const f = state.filter;
  const q = f.q.trim().toLowerCase();
  const words = q ? q.split(/\s+/) : [];
  let list = state.refs.filter((r) => {
    if (f.pdfOnly && !r.has_pdf) return false;
    if (f.noPdf && r.has_pdf) return false;
    if (f.unreadOnly && r.read) return false;
    if (f.readOnly && !r.read) return false;
    if (f.untagged) { if (r.tags.length) return false; }
    else if (f.tags.length) {
      if (f.mode === 'all' ? !f.tags.every((x) => r.tags.includes(x)) : !f.tags.some((x) => r.tags.includes(x))) return false;
    }
    if (words.length) {
      const hay = [r.title, r.authors, r.year, r.venue, r.citekey, r.doi, r.owner || '', r.tags.join(' ')].join(' ').toLowerCase();
      if (!words.every((w) => hay.includes(w))) return false;
    }
    return true;
  });
  const keyFn = {
    added: (r) => r.created_at + String(r.id).padStart(9, '0'), year: (r) => r.year || '', title: (r) => r.title.toLowerCase(),
    authors: (r) => r.authors.toLowerCase(), key: (r) => r.citekey.toLowerCase(), owner: (r) => (r.owner || '').toLowerCase(),
    read: (r) => (r.read ? 1 : 0),
  }[f.sort];
  list = list.slice().sort((a, b) => (keyFn(a) < keyFn(b) ? -1 : keyFn(a) > keyFn(b) ? 1 : 0) * f.dir);
  return list;
}

async function setRead(ids, read) {
  if (ids.length === 1) await api('PUT', `/api/refs/${ids[0]}/read`, { read });
  else await api('POST', '/api/refs/bulk-read', { ids, read });
  (state.refs || []).forEach((r) => { if (ids.includes(r.id)) r.read = read; });
}

async function viewList() {
  mount(el('p', { class: 'muted pad' }, t('loading')));
  try { await loadRefs(); } catch (e) { return fail(e); }

  const f = state.filter;
  const search = el('input', { type: 'search', class: 'search', placeholder: t('search_ph'), value: f.q,
    oninput: debounce(() => { f.q = search.value; f.page = 0; render(); }, 150) });
  const tagBar = el('aside', { class: 'tag-side' });
  const tagFilter = el('input', { type: 'search', class: 'search small-search tag-side-search', placeholder: t('filter_tags'),
    oninput: () => renderTagBar() });
  const toolbar = el('div', { class: 'list-toolbar' });
  const selectionBar = el('div', { class: 'selection-bar', hidden: true });
  const tableWrap = el('div', { class: 'table-wrap' });
  const pager = el('div', { class: 'pager' });

  function allTags() {
    const counts = {};
    state.refs.forEach((r) => r.tags.forEach((x) => { counts[x] = (counts[x] || 0) + 1; }));
    return Object.keys(counts).sort().map((x) => ({ name: x, count: counts[x] }));
  }

  function toggleTag(name) {
    f.untagged = false;
    f.tags = f.tags.includes(name) ? f.tags.filter((x) => x !== name) : f.tags.concat([name]);
    f.page = 0;
    render();
  }

  /** Left column: one line per tag (filter), then the other filters */
  function renderTagBar() {
    const tags = allTags();
    f.tags = f.tags.filter((x) => tags.some((y) => y.name === x));
    const untaggedCount = state.refs.filter((r) => !r.tags.length).length;
    const q = tagFilter.value.trim().toLowerCase();
    const shown = q ? tags.filter((x) => x.name.includes(q)) : tags;
    const row = (label, count, active, onclick, hue, extraClass = '') => el('button', {
      type: 'button', class: 'side-tag' + (active ? ' active' : '') + extraClass, title: label, onclick,
      style: hue === undefined ? null : `--h:${hue}` },
    hue === undefined ? null : el('span', { class: 'side-dot' }), el('span', { class: 'side-name' }, label), el('span', { class: 'side-count' }, count));
    const nothing = !f.tags.length && !f.untagged;
    fill(tagBar,
      el('div', { class: 'side-head' }, el('span', { class: 'tagbar-label' }, t('tags')),
        nothing ? null : el('button', { type: 'button', class: 'link small', onclick: () => { f.tags = []; f.untagged = false; f.page = 0; render(); } }, t('clear'))),
      tags.length > 12 ? tagFilter : null,
      el('div', { class: 'side-list' },
        row(t('all_refs'), state.refs.length, nothing, () => { f.tags = []; f.untagged = false; f.page = 0; render(); }, undefined, ' side-all'),
        shown.map((x) => row(x.name, x.count, f.tags.includes(x.name), () => toggleTag(x.name), tagHue(x.name))),
        !tags.length ? el('p', { class: 'muted small' }, t('no_tags_yet')) : null,
        untaggedCount ? row(t('untagged'), untaggedCount, f.untagged,
          () => { f.untagged = !f.untagged; if (f.untagged) f.tags = []; f.page = 0; render(); }, undefined, ' side-untagged') : null),
      f.tags.length > 1 ? el('div', { class: 'side-mode' }, el('span', { class: 'seg' },
        el('button', { type: 'button', class: f.mode === 'any' ? 'active' : '', onclick: () => { f.mode = 'any'; render(); } }, t('match_any')),
        el('button', { type: 'button', class: f.mode === 'all' ? 'active' : '', onclick: () => { f.mode = 'all'; render(); } }, t('match_all')))) : null,
      el('div', { class: 'side-head side-head-2' }, el('span', { class: 'tagbar-label' }, t('filters'))),
      el('div', { class: 'side-filters' },
        checkbox(t('with_pdf'), 'pdfOnly', 'noPdf'), checkbox(t('without_pdf'), 'noPdf', 'pdfOnly'),
        el('div', { class: 'side-sep' }),
        checkbox(t('read_only'), 'readOnly', 'unreadOnly'), checkbox(t('unread_only'), 'unreadOnly', 'readOnly')));
  }

  async function exportIds(ids, btn) {
    if (btn) btn.disabled = true;
    try {
      const blob = await api('POST', '/api/export', { ids }, { blob: true });
      const suffix = f.tags.length ? '-' + f.tags.join('-').replace(/[^\p{L}\p{N}-]+/gu, '_') : '';
      download(blob, `viberef${suffix}.bib`);
    } catch (e) { fail(e); }
    if (btn) btn.disabled = false;
  }

  /** opposite: the filter that cannot be on at the same time (with / without PDF, read / unread) */
  function checkbox(label, key, opposite) {
    return el('label', { class: 'check-inline' }, el('input', { type: 'checkbox', checked: f[key],
      onchange: (e) => { f[key] = e.target.checked; if (f[key] && opposite) f[opposite] = false; f.page = 0; render(); } }), label);
  }

  function renderToolbar(list) {
    const visibleIds = new Set(list.map((r) => r.id));
    const sel = [...state.selected].filter((id) => visibleIds.has(id));
    const all = list.map((r) => r.id);
    const exportAll = el('button', { type: 'button', class: 'btn btn-primary', disabled: !all.length,
      title: t('export_all_title'), onclick: () => exportIds(all, exportAll) }, t('export_bib_n', { n: all.length }));
    fill(toolbar,
      el('div', { class: 'count' }, t('refs_count', { shown: list.length, n: state.refs.length })),
      el('div', { class: 'spacer' }),
      columnsMenu(),
      el('button', { type: 'button', class: 'btn', disabled: !all.length, onclick: () => bulkTagDialog(all) }, t('tag_display', { n: all.length })),
      el('button', { type: 'button', class: 'btn', title: t('link_btn_title'), onclick: () => exportLinkDialog(f.untagged ? [] : f.tags, f.mode) }, t('link_btn')),
      exportAll);

    if (!sel.length) { selectionBar.hidden = true; fill(selectionBar); return; }
    const chosen = list.filter((r) => sel.includes(r.id));
    const deletable = chosen.filter((r) => r.access === 'owner');
    const exportSel = el('button', { type: 'button', class: 'btn btn-sm', onclick: () => exportIds(sel, exportSel) }, t('export_bib'));
    const markBtn = (read) => el('button', { type: 'button', class: 'btn btn-sm', onclick: async () => {
      try {
        await setRead(sel, read);
        toast(t(read ? 'n_marked_read' : 'n_marked_unread', { n: sel.length }));
        render();
      } catch (e) { fail(e); }
    } }, t(read ? 'mark_read' : 'mark_unread'));
    selectionBar.hidden = false;
    fill(selectionBar,
      el('strong', {}, t('checked_n', { n: sel.length })),
      el('button', { type: 'button', class: 'btn btn-sm', onclick: () => bulkTagDialog(sel) }, t('tag_untag')),
      markBtn(true), markBtn(false),
      exportSel,
      el('button', { type: 'button', class: 'btn btn-sm btn-danger-ghost', disabled: !deletable.length,
        title: deletable.length ? null : t('delete_only_own'), onclick: () => bulkDeleteDialog(chosen) },
      deletable.length !== sel.length ? t('delete_n_ellipsis', { n: deletable.length }) : t('delete_ellipsis')),
      el('div', { class: 'spacer' }),
      el('button', { type: 'button', class: 'link', onclick: () => { state.selected.clear(); render(); } }, t('uncheck_all')));
  }

  function sortHeader(label, key, cls) {
    const active = f.sort === key;
    return el('th', { class: (cls || '') + ' sortable' + (active ? ' sorted' : ''),
      onclick: () => { if (f.sort === key) f.dir = -f.dir; else { f.sort = key; f.dir = key === 'added' || key === 'year' ? -1 : 1; } render(); } },
    label, active ? (f.dir > 0 ? ' ▲' : ' ▼') : '');
  }

  function columnsMenu() {
    return el('details', { class: 'dropdown' },
      el('summary', { class: 'btn' }, t('columns'), ' ▾'),
      el('div', { class: 'dropdown-menu' },
        COLUMNS.map((id) => el('label', { class: 'check-inline' },
          el('input', { type: 'checkbox', checked: colVisible(id), disabled: id === 'title', onchange: (e) => {
            if (e.target.checked) prefs.hiddenColumns.delete(id); else prefs.hiddenColumns.add(id);
            savePref('viberef-hidden-columns', [...prefs.hiddenColumns]);
            renderTable(filteredRefs());
          } }),
          t('col_' + id)))));
  }

  /** th + td de chaque colonne */
  const COLS = {
    read: {
      th: () => sortHeader(t('col_read'), 'read', 'c-read'),
      td: (r) => el('td', { class: 'c-read' }, el('input', { type: 'checkbox', class: 'read-box', checked: r.read, title: t('read_toggle'),
        'aria-label': t('read_toggle'),
        onchange: async (e) => {
          try { await setRead([r.id], e.target.checked); render(); } catch (ex) { e.target.checked = !e.target.checked; fail(ex); }
        } })),
    },
    pdf: {
      th: () => el('th', { class: 'c-pdf' }, t('col_pdf')),
      td: (r) => el('td', { class: 'c-pdf' }, r.has_pdf ? el('a', { href: pdfHref(r.citekey), target: '_blank', rel: 'noopener', class: 'pdf-badge', title: t('open_pdf') }, 'PDF') : ''),
    },
    link: {
      th: () => el('th', { class: 'c-link' }, t('col_link')),
      td: (r) => {
        if (!r.link) return el('td', { class: 'c-link' });
        const a = el('a', { href: r.link, target: '_blank', rel: 'noopener noreferrer', class: 'link-badge', title: r.link });
        a.innerHTML = LINK_ICON; // static icon
        a.appendChild(el('span', {}, r.link_kind === 'doi' ? 'DOI' : 'URL'));
        return el('td', { class: 'c-link' }, a);
      },
    },
    year: { th: () => sortHeader(t('col_year'), 'year', 'c-year'), td: (r) => el('td', { class: 'c-year' }, r.year) },
    authors: { th: () => sortHeader(t('col_authors'), 'authors', 'c-authors'), td: (r) => el('td', { class: 'c-authors' }, r.authors) },
    title: {
      th: () => sortHeader(t('col_title'), 'title', 'c-title'),
      td: (r) => el('td', { class: 'c-title' }, el('a', { href: refHref(r.citekey), class: 'title-link' }, r.title || t('untitled')),
        r.venue ? el('div', { class: 'venue' }, r.venue) : null),
    },
    tags: {
      th: () => el('th', { class: 'c-tags' }, t('col_tags')),
      td: (r) => el('td', { class: 'c-tags' }, r.tags.map((x) => tagChip(x, { active: f.tags.includes(x), onclick: () => toggleTag(x), title: t('filter_on_tag') }))),
    },
    key: { th: () => sortHeader(t('col_key'), 'key', 'c-key'), td: (r) => el('td', { class: 'c-key' }, r.citekey) },
    owner: { th: () => sortHeader(t('col_owner'), 'owner', 'c-owner'), td: (r) => el('td', { class: 'c-owner' }, r.owner || t('none_dash')) },
    added: { th: () => sortHeader(t('col_added'), 'added', 'c-added'), td: (r) => el('td', { class: 'c-added' }, (r.created_at || '').slice(0, 10)) },
  };

  function renderTable(list) {
    const size = prefs.pageSize;
    const pages = Math.max(1, Math.ceil(list.length / size));
    if (f.page >= pages) f.page = pages - 1;
    const slice = list.slice(f.page * size, (f.page + 1) * size);
    if (!state.refs.length) {
      fill(tableWrap, el('div', { class: 'empty' },
        el('p', {}, t('empty_title')), el('p', { class: 'muted' }, t('empty_hint')),
        el('a', { class: 'btn btn-primary', href: '#/add' }, t('add_refs'))));
      fill(pager);
      return;
    }
    const cols = COLUMNS.filter(colVisible);
    // the header box checks / unchecks every reference displayed (all pages)
    const nSel = list.filter((r) => state.selected.has(r.id)).length;
    const headBox = el('input', { type: 'checkbox', checked: list.length > 0 && nSel === list.length, title: t('check_displayed'),
      'aria-label': t('check_displayed'),
      onchange: (e) => { list.forEach((r) => (e.target.checked ? state.selected.add(r.id) : state.selected.delete(r.id))); render(); } });
    headBox.indeterminate = nSel > 0 && nSel < list.length;
    fill(tableWrap, el('table', { class: 'refs' },
      el('thead', {}, el('tr', {}, el('th', { class: 'c-check' }, headBox), cols.map((c) => COLS[c].th()))),
      el('tbody', {}, slice.length ? slice.map((r) => el('tr', { class: (state.selected.has(r.id) ? 'checked' : '') + (r.read ? ' is-read' : ''),
        onclick: (e) => { if (e.target.closest('input,button,a,.tag,label')) return; location.hash = refHref(r.citekey); } },
      el('td', { class: 'c-check' }, el('input', { type: 'checkbox', checked: state.selected.has(r.id),
        onchange: (e) => { if (e.target.checked) state.selected.add(r.id); else state.selected.delete(r.id); render(); } })),
      cols.map((c) => COLS[c].td(r)),
      )) : el('tr', {}, el('td', { colspan: cols.length + 1, class: 'muted center' }, t('no_match'))))));

    const sizeSelect = el('select', { class: 'page-size', 'aria-label': t('per_page'), onchange: () => {
      prefs.pageSize = parseInt(sizeSelect.value, 10);
      savePref('viberef-page-size', prefs.pageSize);
      f.page = 0;
      render();
    } }, PAGE_SIZES.map((n) => el('option', { value: n }, n)));
    sizeSelect.value = String(size);
    fill(pager,
      el('label', { class: 'per-page' }, t('per_page'), sizeSelect),
      pages > 1 ? [
        el('button', { type: 'button', class: 'btn btn-sm', disabled: f.page === 0, onclick: () => { f.page--; render(); } }, t('prev')),
        el('span', {}, t('page_n', { p: f.page + 1, n: pages })),
        el('button', { type: 'button', class: 'btn btn-sm', disabled: f.page >= pages - 1, onclick: () => { f.page++; render(); } }, t('next')),
      ] : null);
  }

  function render() {
    const list = filteredRefs();
    renderTagBar();
    renderToolbar(list);
    renderTable(list);
  }

  mount(el('div', { class: 'list-layout' },
    tagBar,
    sideSplitter(tagBar),
    el('div', { class: 'list-main' },
      el('div', { class: 'list-head' },
        search,
        el('a', { class: 'btn', href: '#/add' }, t('add_btn')),
        el('button', { type: 'button', class: 'btn btn-ghost', title: t('reload'), 'aria-label': t('reload'),
          onclick: async () => { try { await loadRefs(true); render(); } catch (e) { fail(e); } } }, '↻')),
      toolbar, selectionBar, tableWrap, pager)));
  $('#view').classList.add('view-wide');
  render();
  if (!f.q) search.focus();
}

/** Bar between the tag column and the table: drag to resize (remembered), double-click = width of the longest tag. */
const SIDE_MIN = 140;
const SIDE_MAX = 520;

function sideSplitter(side) {
  const saved = parseInt(localStorage.getItem('viberef-side-width') || '', 10);
  if (saved) side.style.width = Math.min(SIDE_MAX, Math.max(SIDE_MIN, saved)) + 'px';
  const bar = el('div', { class: 'side-splitter', role: 'separator', 'aria-orientation': 'vertical', tabindex: 0,
    title: t('splitter_title'), 'aria-label': t('splitter_title') });
  const setWidth = (w) => {
    w = Math.round(Math.min(SIDE_MAX, Math.max(SIDE_MIN, w)));
    side.style.width = w + 'px';
    try { localStorage.setItem('viberef-side-width', String(w)); } catch (e) { /* ignore */ }
  };
  bar.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    bar.setPointerCapture(e.pointerId);
    const startX = e.clientX;
    const startW = side.getBoundingClientRect().width;
    document.body.classList.add('resizing');
    const move = (ev) => setWidth(startW + ev.clientX - startX);
    const up = () => {
      bar.removeEventListener('pointermove', move);
      bar.removeEventListener('pointerup', up);
      bar.removeEventListener('pointercancel', up);
      document.body.classList.remove('resizing');
    };
    bar.addEventListener('pointermove', move);
    bar.addEventListener('pointerup', up);
    bar.addEventListener('pointercancel', up);
  });
  bar.addEventListener('dblclick', () => {
    side.style.width = '';
    try { localStorage.removeItem('viberef-side-width'); } catch (e) { /* ignore */ }
  });
  bar.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    e.preventDefault();
    setWidth(side.getBoundingClientRect().width + (e.key === 'ArrowRight' ? 20 : -20));
  });
  return bar;
}

function bulkTagDialog(ids) {
  const known = [...new Set(state.refs.flatMap((r) => r.tags))].sort();
  const onSelection = [...new Set(state.refs.filter((r) => ids.includes(r.id)).flatMap((r) => r.tags))].sort();
  let toRemove = null;
  const toAdd = tagSelection({ label: t('tag_add_menu'), icon: 'plus', allowNew: true,
    options: () => known.filter((n) => !toRemove.values().includes(n)) });
  toRemove = tagSelection({ label: t('tag_remove_menu'), icon: 'minus',
    options: () => onSelection.filter((n) => !toAdd.values().includes(n)) });
  modal(t('tags_of_n', { n: ids.length }), [
    el('div', { class: 'field' }, el('div', { class: 'field-label' }, t('add_label')), toAdd.node),
    el('div', { class: 'field' }, el('div', { class: 'field-label' }, t('remove_label')), toRemove.node),
    el('p', { class: 'hint' }, t('bulk_tags_hint')),
  ], t('apply'), async () => {
    const r = await api('POST', '/api/refs/bulk-tags', { ids, add: toAdd.values(), remove: toRemove.values() });
    toast(t('n_changed', { n: r.changed }) + (r.refused ? t('n_refused', { n: r.refused }) : ''));
    await loadRefs(true);
    route();
  });
}

function bulkDeleteDialog(refs) {
  const deletable = refs.filter((r) => r.access === 'owner');
  const refused = refs.length - deletable.length;
  const withPdf = deletable.filter((r) => r.has_pdf).length;
  modal(t('delete_n_q', { n: deletable.length }), [
    el('p', {}, withPdf ? t('delete_final_pdf', { n: withPdf }) : t('delete_final')),
    el('ul', {}, deletable.slice(0, 30).map((r) => el('li', {}, el('code', {}, r.citekey), ' — ', r.title || t('untitled'))),
      deletable.length > 30 ? el('li', { class: 'muted' }, t('and_n_more', { n: deletable.length - 30 })) : null),
    refused ? el('p', { class: 'hint' }, t('delete_refused_hint', { n: refused })) : null,
  ], t('delete_forever'), async () => {
    const r = await api('POST', '/api/refs/bulk-delete', { ids: deletable.map((x) => x.id) });
    r.ids.forEach((id) => state.selected.delete(id));
    toast(t('n_deleted', { n: r.deleted }) + (r.refused ? t('n_refused', { n: r.refused }) : ''));
    await loadRefs(true);
    route();
  }, 'btn-danger');
}

function modal(title, body, okLabel, onOk, okClass) {
  const err = el('p', { class: 'form-error', hidden: true });
  const ok = el('button', { type: 'submit', class: 'btn ' + (okClass || 'btn-primary') }, okLabel);
  const close = () => overlay.remove();
  const overlay = el('div', { class: 'modal-overlay', onclick: (e) => { if (e.target === overlay) close(); } },
    el('form', { class: 'modal', role: 'dialog', 'aria-modal': 'true', onsubmit: async (e) => {
      e.preventDefault();
      ok.disabled = true;
      err.hidden = true;
      try { await onOk(); close(); } catch (ex) { err.textContent = ex.message; err.hidden = false; }
      ok.disabled = false;
    } },
    el('h2', {}, title), body, err,
    el('div', { class: 'modal-actions' }, el('button', { type: 'button', class: 'btn btn-ghost', onclick: close }, t('cancel')), ok)));
  overlay.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  document.body.appendChild(overlay);
  return overlay;
}

// ---------------------------------------------------------------- ref view

/** PDF in a window over the page (like a photo viewer): Esc, the × or a click outside closes it. */
function pdfLightbox(ref) {
  const close = () => {
    document.removeEventListener('keydown', onKey);
    document.body.classList.remove('no-scroll');
    box.remove();
  };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  const box = el('div', { class: 'lightbox', onclick: (e) => { if (e.target === box) close(); } },
    el('div', { class: 'lightbox-panel', role: 'dialog', 'aria-label': t('pdf_preview_title') },
      el('div', { class: 'lightbox-bar' },
        el('span', { class: 'lightbox-title' }, ref.title || ref.citekey),
        el('a', { class: 'btn btn-sm', href: pdfHref(ref.citekey), target: '_blank', rel: 'noopener' }, t('open_new_tab')),
        el('a', { class: 'btn btn-sm', href: pdfHref(ref.citekey, true) }, t('download')),
        el('button', { type: 'button', class: 'lightbox-close', title: t('close'), 'aria-label': t('close'), onclick: close }, '×')),
      el('iframe', { class: 'lightbox-frame', src: pdfHref(ref.citekey), title: t('pdf_preview_title') })));
  document.addEventListener('keydown', onKey);
  document.body.classList.add('no-scroll');
  document.body.append(box);
  window.addEventListener('hashchange', close, { once: true });
}

async function viewRef(citekey) {
  mount(el('p', { class: 'muted pad' }, t('loading')));
  let ref;
  try { ref = await api('GET', '/api/refs/by-key/' + encodeURIComponent(citekey)); } catch (e) {
    if (e.status === 404) return mount(el('div', { class: 'empty' }, el('p', {}, t('ref_not_found')), el('a', { href: '#/' }, t('back_list'))));
    return fail(e);
  }
  let knownTags = [];
  api('GET', '/api/tags').then((list) => { knownTags = list.map((x) => x.name); renderTags(); }).catch(() => {});

  const tagsBox = el('div', { class: 'card' });
  const pdfBox = el('div', { class: 'card' });
  const bibBox = el('div', { class: 'card' });
  const talkBox = discussionCard(ref);
  const head = el('div', { class: 'ref-head' });

  function updateCache() {
    if (!state.refs) return;
    const i = state.refs.findIndex((r) => r.id === ref.id);
    if (i >= 0) Object.assign(state.refs[i], { tags: ref.tags, has_pdf: ref.has_pdf, title: ref.title, authors: ref.authors,
      year: ref.year, venue: ref.venue, citekey: ref.citekey, doi: ref.doi, read: ref.read });
  }

  async function saveTags(tags) {
    try {
      const r = await api('PUT', `/api/refs/${ref.id}/tags`, { tags });
      ref.tags = r.tags;
      updateCache();
      renderTags();
    } catch (e) { fail(e); }
  }

  function renderTags() {
    fill(tagsBox,
      el('h3', {}, t('tags')),
      el('div', { class: 'tags-line' }, ref.tags.length ? ref.tags.map((x) => tagChip(x, ref.can_edit ? { onremove: () => saveTags(ref.tags.filter((y) => y !== x)) } : {}))
        : el('span', { class: 'muted' }, ref.can_edit ? t('no_tag_own') : t('no_tag'))),
      ref.can_edit ? [
        el('div', { class: 'tag-actions' },
          tagPicker({ label: t('tag_add_menu'), icon: 'plus', allowNew: true,
            options: () => knownTags.filter((x) => !ref.tags.includes(x)),
            onPick: (n) => saveTags(ref.tags.concat([n])) }),
          ref.tags.length ? tagPicker({ label: t('tag_remove_menu'), icon: 'minus',
            options: () => ref.tags.slice(),
            onPick: (n) => saveTags(ref.tags.filter((x) => x !== n)) }) : null),
        el('p', { class: 'hint' }, t('tag_share_hint')),
      ] : null);
  }

  function renderPdf() {
    const file = el('input', { type: 'file', accept: '.pdf,application/pdf', hidden: true, onchange: () => upload(file.files[0]) });
    const progress = el('progress', { max: 100, value: 0, hidden: true });

    async function upload(fileObj) {
      if (!fileObj) return;
      if (fileObj.size > state.config.max_pdf_mb * 1024 * 1024) return toast(t('pdf_too_big', { n: state.config.max_pdf_mb }), 'error');
      if (ref.has_pdf && !confirm(t('replace_pdf_q', { name: fileObj.name }))) return;
      try {
        const r = await uploadPdfFile(ref.id, fileObj, (pct) => { progress.hidden = false; progress.value = pct; });
        Object.assign(ref, { has_pdf: true, pdf_size: r.pdf_size, pdf_name: r.pdf_name });
        updateCache();
        toast(t('pdf_saved'));
        renderPdf();
      } catch (e) {
        toast(e.message, 'error');
      }
      progress.hidden = true;
    }

    const drop = el('div', { class: 'dropzone', onclick: () => file.click(),
      ondragover: (e) => { e.preventDefault(); drop.classList.add('over'); },
      ondragleave: () => drop.classList.remove('over'),
      ondrop: (e) => { e.preventDefault(); drop.classList.remove('over'); upload(e.dataTransfer.files[0]); } },
    ref.has_pdf ? t('drop_replace') : t('drop_new'));

    fill(pdfBox,
      el('h3', {}, t('pdf')),
      ref.has_pdf ? el('div', { class: 'pdf-actions' },
        el('a', { class: 'btn btn-primary', href: pdfHref(ref.citekey), target: '_blank', rel: 'noopener' }, t('open')),
        el('button', { type: 'button', class: 'btn', onclick: () => pdfLightbox(ref) }, t('preview')),
        el('a', { class: 'btn', href: pdfHref(ref.citekey, true) }, t('download')),
        ref.can_edit ? el('button', { type: 'button', class: 'btn btn-danger-ghost', onclick: async () => {
          if (!confirm(t('delete_pdf_q'))) return;
          try {
            await api('DELETE', `/api/refs/${ref.id}/pdf`);
            Object.assign(ref, { has_pdf: false, pdf_size: null, pdf_name: null });
            updateCache();
            renderPdf();
            toast(t('pdf_deleted'));
          } catch (e) { fail(e); }
        } }, t('delete')) : null,
        el('span', { class: 'muted small' }, [ref.pdf_name, fmtSize(ref.pdf_size)].filter(Boolean).join(' · ')))
        : el('p', { class: 'muted' }, t('no_pdf')),
      ref.can_edit ? [drop, file, progress] : null);
  }

  function renderBib(editing) {
    if (!editing) {
      fill(bibBox,
        el('div', { class: 'card-head' }, el('h3', {}, t('bibtex')),
          el('div', {}, el('button', { type: 'button', class: 'btn btn-sm', onclick: () => copyText(ref.bibtex) }, t('copy')),
            ref.can_edit ? el('button', { type: 'button', class: 'btn btn-sm', onclick: () => renderBib(true) }, t('edit')) : null)),
        el('pre', { class: 'bibtex' }, ref.bibtex));
      return;
    }
    const area = el('textarea', { class: 'bibtex-edit', spellcheck: 'false', rows: Math.max(10, ref.bibtex.split('\n').length + 2) });
    area.value = ref.bibtex;
    fill(bibBox,
      el('div', { class: 'card-head' }, el('h3', {}, t('edit_bibtex'))),
      area,
      el('div', { class: 'form-actions' },
        el('button', { type: 'button', class: 'btn btn-ghost', onclick: () => renderBib(false) }, t('cancel')),
        el('button', { type: 'button', class: 'btn btn-primary', onclick: async () => {
          try {
            Object.assign(ref, await api('PUT', `/api/refs/${ref.id}/bibtex`, { bibtex: area.value }));
            // the key may have changed: keep the address bar in line (without reloading the page)
            if (location.hash !== refHref(ref.citekey)) history.replaceState(null, '', refHref(ref.citekey));
            updateCache();
            toast(t('ref_saved'));
            renderHead();
            renderBib(false);
          } catch (e) { fail(e); }
        } }, t('save'))));
    area.focus();
  }

  function renderHead() {
    const doiUrl = ref.doi ? 'https://doi.org/' + ref.doi : null;
    const url = ref.fields.url;
    fill(head,
      el('a', { href: '#/', class: 'back' }, t('back_refs')),
      el('div', { class: 'ref-title-row' },
        el('h1', {}, ref.title || t('untitled')),
        el('label', { class: 'read-toggle', title: t('read_personal') },
          el('input', { type: 'checkbox', checked: ref.read, onchange: async (e) => {
            try { await setRead([ref.id], e.target.checked); ref.read = e.target.checked; } catch (ex) { e.target.checked = !e.target.checked; fail(ex); }
          } }), t('read_label'))),
      el('p', { class: 'ref-authors' }, ref.authors || ''),
      el('p', { class: 'ref-meta' }, [ref.venue, ref.year].filter(Boolean).join(' · '),
        doiUrl ? [' · ', el('a', { href: doiUrl, target: '_blank', rel: 'noopener' }, 'doi:' + ref.doi)] : null,
        url && /^https?:\/\//i.test(url) ? [' · ', el('a', { href: url, target: '_blank', rel: 'noopener' }, t('link'))] : null),
      el('p', { class: 'ref-key' },
        el('code', {}, ref.citekey), ' ',
        el('button', { type: 'button', class: 'btn btn-sm btn-ghost', onclick: () => copyText(ref.citekey) }, t('copy_key')),
        el('span', { class: 'muted small' }, t('added_by_on', { type: ref.type, owner: ref.owner || '—', date: (ref.created_at || '').slice(0, 10) }),
          t('access_' + ref.access))),
      ref.fields.abstract ? el('details', { class: 'abstract' }, el('summary', {}, t('abstract')), el('p', {}, ref.fields.abstract)) : null);
  }

  renderHead();
  renderTags();
  renderPdf();
  renderBib(false);

  mount(head, el('div', { class: 'ref-grid' }, tagsBox, pdfBox), el('div', { class: 'ref-grid ref-grid-bib' }, bibBox, talkBox),
    ref.can_delete ? el('div', { class: 'danger-zone' },
      el('button', { type: 'button', class: 'btn btn-danger-ghost', onclick: async () => {
        if (!confirm(t('delete_ref_q', { key: ref.citekey }))) return;
        try {
          await api('DELETE', `/api/refs/${ref.id}`);
          if (state.refs) state.refs = state.refs.filter((r) => r.id !== ref.id);
          state.selected.delete(ref.id);
          toast(t('ref_deleted'));
          location.hash = '#/';
        } catch (e) { fail(e); }
      } }, t('delete_ref'))) : null);
}

// ---------------------------------------------------------------- add view

function viewAdd() {
  const result = el('div', { class: 'import-result' });
  let known = [];
  api('GET', '/api/tags').then((list) => { known = list.map((x) => x.name); }).catch(() => {});

  function showResult(r) {
    state.refs = null;
    const parts = [];
    if (r.created.length) {
      parts.push(el('p', { class: 'ok' }, t('n_added', { n: r.created.length })));
      parts.push(el('ul', {}, r.created.slice(0, 50).map((c) => el('li', {}, el('a', { href: refHref(c.citekey) }, c.citekey),
        c.renamed ? el('span', { class: 'muted' }, t('key_taken', { key: c.original_key })) : null))));
    }
    if (r.skipped.length) {
      parts.push(el('p', { class: 'warn' }, t('n_dup', { n: r.skipped.length })));
      parts.push(el('ul', {}, r.skipped.slice(0, 50).map((s) => el('li', {}, s.key + ' — ' + s.reason + ' ', s.citekey ? el('a', { href: refHref(s.citekey) }, t('see')) : null))));
    }
    if (r.errors.length) {
      parts.push(el('p', { class: 'err' }, t('n_rejected', { n: r.errors.length })));
      parts.push(el('ul', {}, r.errors.slice(0, 50).map((s) => el('li', {}, s.key + ' — ' + s.reason))));
    }
    if (!parts.length) parts.push(el('p', { class: 'muted' }, t('nothing_import')));
    fill(result, el('div', { class: 'card' }, el('h3', {}, t('result')), parts));
    result.scrollIntoView({ behavior: 'smooth' });
  }

  const tagsField = () => {
    const sel = tagSelection({ label: t('tag_add_menu'), icon: 'plus', allowNew: true, options: () => known });
    sel.node = el('div', { class: 'field' }, el('div', { class: 'field-label' }, t('tags_apply')), sel.node);
    return sel;
  };
  const fileTags = tagsField();
  const pasteTags = tagsField();
  const doiTags = tagsField();
  const dupField = (id) => el('label', { class: 'check-inline' }, el('input', { type: 'checkbox', id, checked: true }), t('skip_dup'));
  const submitting = async (form, fn) => {
    const btn = form.querySelector('button[type=submit]');
    const label = btn.textContent;
    btn.disabled = true;
    try { await fn(btn); } catch (ex) { fail(ex); }
    btn.disabled = false;
    btn.textContent = label;
  };

  const fileInput = el('input', { type: 'file', accept: '.bib,.bibtex,.txt', required: true });
  const fileForm = el('form', { class: 'card add-card', onsubmit: (e) => {
    e.preventDefault();
    if (!fileInput.files[0]) return;
    submitting(fileForm, async () => {
      const fd = new FormData();
      fd.append('file', fileInput.files[0]);
      fd.append('tags', fileTags.values().join(','));
      fd.append('skip_duplicates', $('#dup-file').checked ? 'true' : 'false');
      showResult(await api('POST', '/api/refs/import', fd));
      fileForm.reset();
    });
  } },
  el('h3', {}, t('import_bib')), el('p', { class: 'muted small' }, t('import_bib_hint')),
  fileInput, fileTags.node, dupField('dup-file'),
  el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('import'))));

  const area = el('textarea', { rows: 7, spellcheck: 'false', class: 'mono', placeholder: t('paste_ph') });
  const pasteForm = el('form', { class: 'card add-card', onsubmit: (e) => {
    e.preventDefault();
    submitting(pasteForm, async () => {
      showResult(await api('POST', '/api/refs/import-text', { bibtex: area.value, tags: pasteTags.values(), skip_duplicates: $('#dup-paste').checked }));
      area.value = '';
    });
  } },
  el('h3', {}, t('paste_bib')), area, pasteTags.node, dupField('dup-paste'),
  el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('add'))));

  const doi = el('input', { placeholder: t('id_ph'), required: true });
  const doiForm = el('form', { class: 'card add-card', onsubmit: (e) => {
    e.preventDefault();
    submitting(doiForm, async (btn) => {
      btn.textContent = t('searching');
      showResult(await api('POST', '/api/refs/identifier', { id: doi.value, tags: doiTags.values() }));
      doi.value = '';
    });
  } },
  el('h3', {}, t('by_id')), el('p', { class: 'muted small' }, t('id_hint')),
  doi,
  el('p', { class: 'hint id-examples' }, t('id_examples')),
  doiTags.node,
  el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('add'))));

  mount(el('h1', { class: 'page-title' }, t('add_title')),
    // 2 x 2 grid: .bib file | identifier (DOI, arXiv, PMID, ISBN), PDFs | pasted BibTeX (cards of a row have the same height)
    el('div', { class: 'add-grid' }, fileForm, state.config.doi_lookup ? doiForm : null, pdfBatchCard(), pasteForm),
    result);
}

/**
 * Several PDFs at once: each file goes to the reference whose BibTeX key is the file name
 * (Dupont2020.pdf -> Dupont2020; case ignored; the server's file-name form of the key is accepted too).
 */
function pdfBatchCard() {
  const maxBytes = () => state.config.max_pdf_mb * 1024 * 1024;
  let rows = [];          // { file, ref, status, detail, pct }
  let busy = false;
  const table = el('div', { class: 'pdf-batch-table' });
  const summary = el('div', { class: 'pdf-batch-actions' });
  const replace = el('input', { type: 'checkbox', onchange: () => { rows.forEach(classify); render(); } });
  const input = el('input', { type: 'file', accept: '.pdf,application/pdf', multiple: true, hidden: true,
    onchange: () => { addFiles(input.files); input.value = ''; } });
  const drop = el('div', { class: 'dropzone', onclick: () => input.click(),
    ondragover: (e) => { e.preventDefault(); drop.classList.add('over'); },
    ondragleave: () => drop.classList.remove('over'),
    ondrop: (e) => { e.preventDefault(); drop.classList.remove('over'); addFiles(e.dataTransfer.files); } },
  t('pdf_bulk_drop'));

  function findRef(fileName) {
    const stem = fileName.replace(/\.pdf$/i, '').trim().toLowerCase();
    return state.refs.find((r) => r.citekey.toLowerCase() === stem)
      || state.refs.find((r) => safeFilename(r.citekey).toLowerCase() === stem) || null;
  }

  /** status of a row before sending: ready / replace, or the reason it is skipped */
  function classify(row) {
    if (['done', 'error', 'sending'].includes(row.status)) return;
    const others = rows.filter((x) => x !== row && x.ref && row.ref && x.ref.id === row.ref.id);
    if (!row.ref) row.status = 'nomatch';
    else if (!/\.pdf$/i.test(row.file.name)) row.status = 'notpdf';
    else if (row.ref.access === 'read') row.status = 'readonly';
    else if (row.file.size > maxBytes()) row.status = 'toobig';
    else if (others.length && rows.indexOf(others[0]) < rows.indexOf(row)) row.status = 'dup';
    else if (row.ref.has_pdf && !replace.checked) row.status = 'exists';
    else row.status = row.ref.has_pdf ? 'replace' : 'ready';
  }

  async function addFiles(fileList) {
    const files = Array.from(fileList); // copy now: the input's FileList is emptied right after
    try { await loadRefs(); } catch (e) { return fail(e); }
    for (const file of files) {
      if (rows.some((r) => r.file.name === file.name && r.file.size === file.size)) continue;
      rows.push({ file, ref: findRef(file.name), status: '', detail: '', pct: 0 });
    }
    rows.forEach(classify);
    render();
  }

  const toSend = () => rows.filter((r) => r.status === 'ready' || r.status === 'replace');

  async function send() {
    busy = true;
    for (const row of toSend()) {
      row.status = 'sending';
      row.pct = 0;
      render();
      try {
        const res = await uploadPdfFile(row.ref.id, row.file, (pct) => { row.pct = Math.round(pct); render(); });
        row.status = 'done';
        Object.assign(row.ref, { has_pdf: true, pdf_size: res.pdf_size }); // keeps the list cache up to date
      } catch (e) {
        row.status = 'error';
        row.detail = e.message;
      }
      render();
    }
    busy = false;
    const ok = rows.filter((r) => r.status === 'done').length;
    const err = rows.filter((r) => r.status === 'error').length;
    toast(t('pdf_bulk_result', { ok, err }), err ? 'error' : 'ok');
    render();
  }

  function statusCell(row) {
    const text = {
      ready: t('pdf_st_ready'), replace: t('pdf_st_replace'), nomatch: t('pdf_st_nomatch'), notpdf: t('pdf_st_notpdf'),
      readonly: t('pdf_st_readonly'), toobig: t('pdf_st_toobig', { n: state.config.max_pdf_mb }), dup: t('pdf_st_dup'),
      exists: t('pdf_st_exists'), sending: t('pdf_st_sending', { p: row.pct }), done: t('pdf_st_done'), error: row.detail,
    }[row.status];
    const kind = { ready: 'ok', replace: 'warn', done: 'ok', sending: 'info', error: 'err' }[row.status] || 'skip';
    return el('td', { class: 'pdf-st pdf-st-' + kind }, text);
  }

  function render() {
    if (!rows.length) { fill(table); fill(summary); return; }
    fill(table, el('div', { class: 'table-wrap' }, el('table', {},
      el('thead', {}, el('tr', {}, el('th', {}, t('col_file')), el('th', { class: 'num' }, t('col_size')),
        el('th', {}, t('col_reference')), el('th', {}, t('col_status')), el('th', {}))),
      el('tbody', {}, rows.map((row) => el('tr', {},
        el('td', { class: 'mono small' }, row.file.name),
        el('td', { class: 'num small' }, fmtSize(row.file.size)),
        el('td', {}, row.ref ? [el('a', { href: refHref(row.ref.citekey) }, row.ref.citekey), ' ',
          el('span', { class: 'muted small' }, row.ref.title || '')] : el('span', { class: 'muted' }, '—')),
        statusCell(row),
        el('td', {}, busy || row.status === 'sending' ? null : el('button', { type: 'button', class: 'tag-x', title: t('remove_label'),
          onclick: () => { rows.splice(rows.indexOf(row), 1); rows.forEach(classify); render(); } }, '×'))))))));
    const n = toSend().length;
    fill(summary,
      el('label', { class: 'check-inline' }, replace, t('pdf_bulk_replace')),
      el('div', { class: 'spacer' }),
      el('button', { type: 'button', class: 'btn btn-ghost', disabled: busy, onclick: () => { rows = []; render(); } }, t('pdf_bulk_clear')),
      el('button', { type: 'button', class: 'btn btn-primary', disabled: busy || !n, onclick: send }, t('pdf_bulk_go', { n })));
  }

  return el('div', { class: 'card add-card pdf-batch-card' },
    el('h3', {}, t('pdf_bulk_title')),
    el('p', { class: 'muted small' }, t('pdf_bulk_hint')),
    drop, input, table, summary);
}

// ------------------------------------------------------------ account view

async function viewAccount() {
  let me;
  try { me = await api('GET', '/api/me'); } catch (e) { return fail(e); }
  const cur = el('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const nw = el('input', { type: 'password', required: true, autocomplete: 'new-password', minlength: state.config.min_password });
  const nw2 = el('input', { type: 'password', required: true, autocomplete: 'new-password' });
  const form = el('form', { class: 'card', onsubmit: async (e) => {
    e.preventDefault();
    if (nw.value !== nw2.value) return toast(t('passwords_differ'), 'error');
    try {
      await api('PUT', '/api/me/password', { current: cur.value, new: nw.value });
      form.reset();
      toast(t('password_changed_self'));
    } catch (ex) { fail(ex); }
  } },
  el('h3', {}, t('change_password')),
  el('label', {}, t('current_password'), cur),
  el('label', {}, t('new_password_n', { n: state.config.min_password }), nw),
  el('label', {}, t('confirm'), nw2),
  el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('change'))));

  mount(el('h1', { class: 'page-title' }, t('account_title')),
    el('div', { class: 'account-grid' }, el('div', { class: 'card' },
      el('h3', {}, me.full_name || me.username),
      el('p', {}, el('span', { class: 'muted' }, t('username_label')), me.username),
      me.email ? el('p', {}, el('span', { class: 'muted' }, t('email_label')), me.email) : null,
      el('p', {}, el('span', { class: 'muted' }, t('role_label')), me.role === 'admin' ? t('role_admin_all') : t('role_user')),
      me.role !== 'admin' ? [
        el('h4', {}, t('my_tags')),
        me.grants.length ? el('div', { class: 'tags-line' }, me.grants.map((g) => tagChip(g.tag, { title: g.level === 'write' ? t('level_write_title') : t('level_read_title') })))
          : el('p', { class: 'muted' }, t('my_tags_none')),
        el('p', { class: 'hint' }, t('my_tags_hint')),
        me.groups.length ? [el('h4', {}, t('my_groups')), el('div', {}, me.groups.map((g) => el('span', { class: 'group-chip' }, '👥 ' + g)))] : null,
        me.managed_tags.length ? [el('h4', {}, t('my_managed')),
          el('div', { class: 'tags-line' }, me.managed_tags.map((x) => tagChip(x))),
          el('p', {}, el('a', { href: '#/manage' }, t('manage_link')))] : null,
      ] : null),
    form),
    exportLinksCard());
  state.me = Object.assign(state.me, { groups: me.groups, managed_tags: me.managed_tags });
  $('#nav-manage').hidden = !me.managed_tags.length;
}

// ----------------------------------------------------------- collaboration

/** Server dates are UTC "YYYY-MM-DD HH:MM:SS" */
function parseUtc(s) {
  return s ? new Date(s.replace(' ', 'T') + 'Z') : null;
}

function timeAgo(s) {
  const d = parseUtc(s);
  if (!d) return '';
  const sec = Math.round((d - Date.now()) / 1000);
  const rtf = new Intl.RelativeTimeFormat(LANG, { numeric: 'auto' });
  const steps = [[60, 'second'], [3600, 'minute'], [86400, 'hour'], [86400 * 7, 'day']];
  if (Math.abs(sec) < 45) return t('just_now');
  for (let i = 1; i < steps.length; i++) {
    if (Math.abs(sec) < steps[i][0]) return rtf.format(Math.round(sec / steps[i - 1][0]), steps[i][1]);
  }
  return d.toLocaleDateString(LANG);
}

function fullDate(s) {
  const d = parseUtc(s);
  return d ? d.toLocaleString(LANG) : '';
}

/** Discussion of a reference: shared comments and personal notes, one colour per person (like the tags). */
function discussionCard(ref) {
  const box = el('div', { class: 'card talk' });
  const list = el('div', { class: 'talk-list' });
  let comments = null;

  const area = el('textarea', { class: 'talk-input', rows: 3, placeholder: t('comment_ph'), maxlength: 5000 });
  const priv = el('input', { type: 'checkbox' });
  const send = el('button', { type: 'submit', class: 'btn btn-primary btn-sm' }, t('comment_send'));
  const form = el('form', { class: 'talk-form', onsubmit: async (e) => {
    e.preventDefault();
    if (!area.value.trim()) return;
    send.disabled = true;
    try {
      comments.push(await api('POST', `/api/refs/${ref.id}/comments`, { body: area.value, private: priv.checked }));
      area.value = '';
      renderList(true);
    } catch (ex) { fail(ex); }
    send.disabled = false;
    area.focus();
  } },
  area,
  el('div', { class: 'talk-form-row' },
    el('label', { class: 'check-inline small', title: t('note_private_title') }, priv, t('note_private')),
    el('span', { class: 'muted small' }, t('ctrl_enter')), send));
  // Enter sends, Shift+Enter starts a new line (not while composing accents/IME)
  area.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } });
  priv.addEventListener('change', () => { area.placeholder = t(priv.checked ? 'note_ph' : 'comment_ph'); form.classList.toggle('talk-form-private', priv.checked); });

  function message(c) {
    const who = c.author || '?';
    const body = el('div', { class: 'msg-body' }, c.body);
    const actions = el('span', { class: 'msg-actions' },
      c.can_edit ? el('button', { type: 'button', class: 'link small', onclick: () => editMessage(c, body, actions) }, t('edit')) : null,
      c.can_delete ? el('button', { type: 'button', class: 'link small danger', onclick: async () => {
        if (!confirm(t(c.private ? 'note_delete_q' : 'comment_delete_q'))) return;
        try {
          await api('DELETE', `/api/comments/${c.id}`);
          comments = comments.filter((x) => x.id !== c.id);
          renderList();
        } catch (e) { fail(e); }
      } }, t('delete')) : null);
    return el('div', { class: 'msg' + (c.mine ? ' msg-mine' : '') + (c.private ? ' msg-private' : ''), style: `--h:${tagHue(who)}` },
      el('div', { class: 'msg-head' },
        el('span', { class: 'msg-author' }, c.author ? c.author_name : t('deleted_user')),
        c.private ? el('span', { class: 'msg-badge', title: t('note_private_title') }, '🔒 ' + t('note_badge')) : null,
        el('span', { class: 'msg-time', title: fullDate(c.created_at) }, timeAgo(c.created_at),
          c.updated_at && c.updated_at !== c.created_at ? ' · ' + t('edited_mark') : ''),
        actions),
      body);
  }

  function editMessage(c, body, actions) {
    const ta = el('textarea', { class: 'talk-input', rows: Math.max(3, c.body.split('\n').length + 1), maxlength: 5000 });
    ta.value = c.body;
    actions.hidden = true;
    fill(body, ta, el('div', { class: 'form-actions' },
      el('button', { type: 'button', class: 'btn btn-ghost btn-sm', onclick: () => renderList() }, t('cancel')),
      el('button', { type: 'button', class: 'btn btn-primary btn-sm', onclick: async () => {
        try {
          Object.assign(c, await api('PUT', `/api/comments/${c.id}`, { body: ta.value }));
          renderList();
        } catch (e) { fail(e); }
      } }, t('save'))));
    ta.focus();
  }

  function renderList(scroll) {
    const shared = comments.filter((c) => !c.private).length;
    fill(head, el('h3', {}, t('discussion')),
      el('span', { class: 'muted small' }, t('discussion_count', { n: shared, notes: comments.length - shared })));
    fill(list, comments.length ? comments.map(message) : el('p', { class: 'muted small talk-empty' }, t('discussion_empty')));
    if (scroll) list.scrollTop = list.scrollHeight;
  }

  const head = el('div', { class: 'card-head' }, el('h3', {}, t('discussion')));
  fill(box, head, list, form, el('p', { class: 'hint' }, t('discussion_hint')));
  fill(list, el('p', { class: 'muted small' }, t('loading')));
  api('GET', `/api/refs/${ref.id}/comments`).then((c) => { comments = c; renderList(true); }).catch(fail);
  return box;
}

// -------------------------------------------------------------------- news

const BELL_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>';
const news = { data: null, timer: null, node: null, badge: null, menu: null };

function newsBell() {
  if (news.node) {
    news.node.querySelector('summary').title = t('news_title');
    return news.node;
  }
  const icon = el('span', { class: 'pref-icon', 'aria-hidden': 'true' });
  icon.innerHTML = BELL_ICON; // static icon
  news.badge = el('span', { class: 'bell-badge', hidden: true });
  news.menu = el('div', { class: 'dropdown-menu news-menu' });
  news.node = el('details', { class: 'dropdown news' },
    el('summary', { class: 'pref bell', title: t('news_title'), 'aria-label': t('news_title') }, icon, news.badge),
    news.menu);
  news.node.addEventListener('toggle', async () => {
    if (!news.node.open) return;
    await refreshNews();
    renderNewsMenu();
    if (news.data && news.data.unseen) {
      try { await api('POST', '/api/news/seen'); } catch (e) { /* ignore */ }
      news.data.unseen = 0;
      renderNewsBadge();
    }
  });
  return news.node;
}

function renderNewsBadge() {
  if (!news.badge) return;
  const n = news.data ? news.data.unseen : 0;
  news.badge.hidden = !n;
  news.badge.textContent = n > 99 ? '99+' : String(n);
  news.node.classList.toggle('has-news', !!n);
}

function newsText(item) {
  const who = item.actor ? item.actor_name : t('deleted_user');
  return t('news_' + item.kind, { who });
}

function renderNewsMenu() {
  const items = news.data ? news.data.items : [];
  fill(news.menu,
    el('div', { class: 'news-head' }, el('strong', {}, t('news_title')), el('span', { class: 'muted small' }, t('news_scope'))),
    items.length ? el('div', { class: 'news-list' }, items.map((it) => el('a', {
      class: 'news-item' + (it.unseen ? ' unseen' : ''), href: refHref(it.citekey), onclick: () => { news.node.open = false; } },
    el('div', { class: 'news-line' }, el('span', { class: 'news-who', style: `--h:${tagHue(it.actor || '?')}` }, newsText(it)),
      el('span', { class: 'muted small', title: fullDate(it.created_at) }, timeAgo(it.created_at))),
    el('div', { class: 'news-ref' }, it.title || it.citekey),
    it.detail ? el('div', { class: 'news-detail' }, it.kind === 'comment' ? t('quoted', { text: it.detail }) : it.detail) : null)))
      : el('p', { class: 'muted small news-empty' }, t('news_empty')),
    items.length ? el('div', { class: 'news-foot' }, el('button', { type: 'button', class: 'news-clear', onclick: async () => {
      if (!confirm(t('news_clear_q'))) return;
      try {
        await api('POST', '/api/news/clear');
        news.data = { unseen: 0, items: [] };
        renderNewsBadge();
        renderNewsMenu();
      } catch (e) { fail(e); }
    } }, t('news_clear'))) : null);
}

async function refreshNews() {
  if (!state.me) return;
  try { news.data = await api('GET', '/api/news', undefined, { noRedirect: true }); } catch (e) { return; }
  renderNewsBadge();
  if (news.node && news.node.open) renderNewsMenu();
}

function startNews() {
  stopNews();
  refreshNews();
  news.timer = setInterval(() => { if (!document.hidden) refreshNews(); }, 60000);
}

function stopNews() {
  clearInterval(news.timer);
  news.timer = null;
  news.data = null;
  renderNewsBadge();
}

document.addEventListener('visibilitychange', () => { if (!document.hidden && news.timer) refreshNews(); });

// ------------------------------------------------------------ export links

const LINK_DAYS = [1, 7, 30, 90, 365, 0]; // 0 = permanent

function durationSelect(value = 30) {
  const sel = el('select', {}, LINK_DAYS.map((d) => el('option', { value: d }, d ? t('days_n', { n: d }) : t('permanent'))));
  sel.value = String(value);
  return sel;
}

function absoluteUrl(path) {
  return location.origin + path;
}

function showLinkCreated(link) {
  const input = el('input', { value: absoluteUrl(link.url), readonly: true, class: 'mono', onfocus: (e) => e.target.select() });
  modal(t('link_created'), [input, el('p', { class: 'hint' }, t('link_created_hint'))], t('copy'), async () => copyText(input.value));
  setTimeout(() => input.select(), 50);
}

async function createLink(body) {
  const link = await api('POST', '/api/export-links', body);
  showLinkCreated(link);
  return link;
}

/** From the list: a link with the tags of the current filter */
function exportLinkDialog(tags, match) {
  const name = el('input', { value: tags.join('-'), placeholder: t('link_name_ph'), maxlength: 80 });
  const days = durationSelect(30);
  modal(t('link_new'), [
    el('p', {}, tags.length ? [t('link_for_tags', { mode: tags.length > 1 ? t(match === 'all' ? 'match_all' : 'match_any') : '' }), ' ', tags.map((x) => tagChip(x))]
      : t('link_all_refs')),
    el('label', {}, t('link_name'), name),
    el('label', {}, t('link_validity'), days),
    el('p', { class: 'hint' }, t('link_hint')),
  ], t('create'), async () => {
    const d = parseInt(days.value, 10);
    await createLink({ name: name.value, tags, match, days: d || null });
  });
  setTimeout(() => name.focus(), 50);
}

function exportLinksCard() {
  const card = el('div', { class: 'card' });
  const tableWrap = el('div', {});
  const name = el('input', { placeholder: t('link_name_ph'), maxlength: 80 });
  let known = [];
  const tagSel = tagSelection({ label: t('tags'), icon: 'plus', options: () => known });
  const match = el('select', {}, el('option', { value: 'any' }, t('match_any')), el('option', { value: 'all' }, t('match_all')));
  const days = durationSelect(30);
  api('GET', '/api/tags').then((l) => { known = l.map((x) => x.name); }).catch(() => {});

  async function load() {
    let links;
    try { links = await api('GET', '/api/export-links'); } catch (e) { return fail(e); }
    fill(tableWrap, links.length ? el('div', { class: 'table-wrap' }, el('table', { class: 'users' },
      el('thead', {}, el('tr', {}, [t('link_name'), t('tags'), t('link_validity'), t('link_last_used'), ''].map((h) => el('th', {}, h)))),
      el('tbody', {}, links.map((l) => el('tr', { class: l.expired ? 'inactive' : '' },
        el('td', {}, l.name || el('span', { class: 'muted' }, t('none_dash'))),
        el('td', {}, l.tags.length ? [l.tags.map((x) => tagChip(x)), l.tags.length > 1 ? el('span', { class: 'muted small' }, t(l.match === 'all' ? 'match_all' : 'match_any')) : null]
          : el('span', { class: 'muted' }, t('link_all_short'))),
        el('td', { class: 'nowrap' }, l.expired ? el('span', { class: 'danger' }, t('link_expired'))
          : l.expires_at ? el('span', { title: fullDate(l.expires_at) }, t('until_date', { date: parseUtc(l.expires_at).toLocaleDateString(LANG) }))
            : t('permanent')),
        el('td', { class: 'nowrap muted small' }, l.last_used_at ? el('span', { title: fullDate(l.last_used_at) }, timeAgo(l.last_used_at)) : t('never')),
        el('td', { class: 'nowrap' },
          l.expired ? null : el('button', { type: 'button', class: 'btn btn-xs', onclick: () => copyText(absoluteUrl(l.url)) }, t('copy_link')),
          el('button', { type: 'button', class: 'btn btn-xs btn-danger-ghost', onclick: async () => {
            if (!confirm(t('link_delete_q'))) return;
            try { await api('DELETE', `/api/export-links/${l.id}`); load(); } catch (e) { fail(e); }
          } }, t('revoke')))))))) : el('p', { class: 'muted' }, t('links_none')));
  }

  fill(card,
    el('h3', {}, t('links_title')),
    el('p', { class: 'hint' }, t('link_hint')),
    tableWrap,
    el('form', { class: 'link-form', onsubmit: async (e) => {
      e.preventDefault();
      try {
        const d = parseInt(days.value, 10);
        await createLink({ name: name.value, tags: tagSel.values(), match: match.value, days: d || null });
        name.value = '';
        load();
      } catch (ex) { fail(ex); }
    } },
    el('h4', {}, t('link_new')),
    el('div', { class: 'link-form-row' },
      el('label', {}, t('link_name'), name),
      el('label', {}, t('link_validity'), days),
      el('label', {}, t('link_match'), match)),
    tagSel.node,
    el('p', { class: 'hint' }, t('link_no_tag_hint')),
    el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('create')))));
  load();
  return card;
}

// ---------------------------------------------------------- tag managers

function personLabel(u) {
  return u.full_name ? `${u.full_name} (${u.username})` : u.username;
}

function levelSelect(value, onchange, withNone = true) {
  const sel = el('select', { class: 'lvl-select', onchange: () => onchange(sel.value) },
    el('option', { value: 'read' }, t('lvl_read_opt')), el('option', { value: 'write' }, t('lvl_write_opt')),
    withNone ? el('option', { value: 'none' }, t('remove_access')) : null);
  sel.value = value;
  return sel;
}

async function viewManage() {
  mount(el('p', { class: 'muted pad' }, t('loading')));
  let data;
  try { data = await api('GET', '/api/manage/tags'); } catch (e) { return fail(e); }
  const dir = data.directory;
  const reload = () => viewManage();

  const setAccess = async (tag, who, level) => {
    try {
      await api('PUT', `/api/manage/tags/${tag.id}/access`, Object.assign({ level }, who));
      toast(t('access_updated'));
      state.refs = null;
      reload();
    } catch (e) { fail(e); reload(); }
  };

  function tagCard(tag) {
    const userIds = new Set(tag.users.map((u) => u.id));
    const groupIds = new Set(tag.groups.map((g) => g.id));
    const who = el('select', {},
      el('option', { value: '' }, t('choose_dots')),
      dir.groups.some((g) => !groupIds.has(g.id)) ? el('optgroup', { label: t('groups') },
        dir.groups.filter((g) => !groupIds.has(g.id)).map((g) => el('option', { value: 'g' + g.id }, '👥 ' + g.name))) : null,
      el('optgroup', { label: t('accounts') },
        dir.users.filter((u) => !userIds.has(u.id) && u.id !== state.me.id).map((u) => el('option', { value: 'u' + u.id }, personLabel(u)))));
    const lvl = levelSelect('read', () => {}, false);
    const rows = [
      ...tag.groups.map((g) => el('tr', {}, el('td', {}, el('span', { class: 'group-chip' }, '👥 ' + g.name)),
        el('td', {}, levelSelect(g.level, (v) => setAccess(tag, { group_id: g.id }, v))))),
      ...tag.users.map((u) => el('tr', {}, el('td', {}, personLabel(u)),
        el('td', {}, levelSelect(u.level, (v) => setAccess(tag, { user_id: u.id }, v))))),
    ];
    return el('div', { class: 'card' },
      el('div', { class: 'card-head' }, el('h3', {}, tagChip(tag.name)), el('span', { class: 'muted small' }, t('n_refs', { n: tag.refs }))),
      el('p', { class: 'muted small' }, t('managers_label'), tag.managers.map(personLabel).join(', ')),
      rows.length ? el('div', { class: 'table-wrap' }, el('table', { class: 'users' },
        el('thead', {}, el('tr', {}, el('th', {}, t('who')), el('th', {}, t('access')))), el('tbody', {}, rows)))
        : el('p', { class: 'muted' }, t('manage_nobody')),
      el('form', { class: 'inline-form', onsubmit: (e) => {
        e.preventDefault();
        if (!who.value) return;
        const id = parseInt(who.value.slice(1), 10);
        setAccess(tag, who.value[0] === 'g' ? { group_id: id } : { user_id: id }, lvl.value);
      } }, who, lvl, el('button', { type: 'submit', class: 'btn' }, t('give_access'))));
  }

  mount(el('h1', { class: 'page-title' }, t('manage_title')),
    el('p', { class: 'hint' }, t('manage_hint')),
    data.tags.length ? data.tags.map(tagCard) : el('p', { class: 'muted' }, t('manage_none')));
}

// ------------------------------------------------------------ admin groups

function memberChecklist(users, chosen) {
  const boxes = users.map((u) => ({ u, box: el('input', { type: 'checkbox', checked: chosen.includes(u.id) }) }));
  const filter = el('input', { type: 'search', placeholder: t('filter_accounts'), class: 'search small-search' });
  const list = el('div', { class: 'checklist checklist-tall' },
    boxes.map((b) => el('label', { class: 'check-inline', 'data-q': (b.u.username + ' ' + (b.u.full_name || '')).toLowerCase() }, b.box, personLabel(b.u))));
  filter.addEventListener('input', () => {
    const q = filter.value.trim().toLowerCase();
    list.querySelectorAll('label').forEach((l) => { l.hidden = q && !l.dataset.q.includes(q); });
  });
  return { node: [filter, list], values: () => boxes.filter((b) => b.box.checked).map((b) => b.u.id) };
}

function adminGroups(groups, users, reload) {
  const byId = Object.fromEntries(users.map((u) => [u.id, u]));
  const name = el('input', { required: true, placeholder: t('group_name_ph'), maxlength: 60 });
  const create = el('form', { class: 'inline-form', onsubmit: async (e) => {
    e.preventDefault();
    try { await api('POST', '/api/admin/groups', { name: name.value }); toast(t('group_created')); reload(); } catch (ex) { fail(ex); }
  } }, name, el('button', { type: 'submit', class: 'btn btn-primary' }, t('create_group')));

  const rows = groups.map((g) => el('tr', {},
    el('td', {}, el('span', { class: 'group-chip' }, '👥 ' + g.name)),
    el('td', {}, g.members.length ? g.members.map((id) => byId[id] ? el('span', { class: 'person-chip', style: `--h:${tagHue(byId[id].username)}`, title: byId[id].full_name || '' }, byId[id].username) : null)
      : el('span', { class: 'muted' }, t('none_word'))),
    el('td', {}, Object.keys(g.grants).length ? Object.entries(g.grants).map(([tag, l]) => tagChip(tag + (l === 'write' ? ' ✎' : ''), { title: l === 'write' ? t('level_write_title') : t('level_read_title') }))
      : el('span', { class: 'muted' }, t('none_word'))),
    el('td', { class: 'nowrap' },
      el('button', { type: 'button', class: 'btn btn-xs', onclick: () => {
        const cl = memberChecklist(users.filter((u) => u.role !== 'admin'), g.members);
        modal(t('group_members_of', { name: g.name }), cl.node, t('save'), async () => {
          await api('PUT', `/api/admin/groups/${g.id}`, { members: cl.values() });
          toast(t('group_saved'));
          reload();
        });
      } }, t('members_btn')),
      el('button', { type: 'button', class: 'btn btn-xs', onclick: () => {
        const n = el('input', { value: g.name, required: true, maxlength: 60 });
        modal(t('rename_group_q', { name: g.name }), el('label', {}, t('new_name'), n), t('rename'), async () => {
          await api('PUT', `/api/admin/groups/${g.id}`, { name: n.value });
          reload();
        });
        setTimeout(() => n.select(), 50);
      } }, t('rename')),
      el('button', { type: 'button', class: 'btn btn-xs btn-danger-ghost', onclick: async () => {
        if (!confirm(t('delete_group_q', { name: g.name }))) return;
        try { await api('DELETE', `/api/admin/groups/${g.id}`); toast(t('group_deleted')); reload(); } catch (e) { fail(e); }
      } }, t('delete')))));

  return el('div', { class: 'card' },
    el('h3', {}, t('groups_n', { n: groups.length })),
    el('p', { class: 'hint' }, t('groups_hint')),
    groups.length ? el('div', { class: 'table-wrap' }, el('table', { class: 'users' },
      el('thead', {}, el('tr', {}, [t('col_group'), t('col_members'), t('col_access'), ''].map((h) => el('th', {}, h)))),
      el('tbody', {}, rows))) : el('p', { class: 'muted' }, t('groups_none')),
    create);
}

// -------------------------------------------------------------- admin view

async function viewAdmin(tab) {
  mount(el('p', { class: 'muted pad' }, t('loading')));
  let users, tagData, groups;
  try {
    [users, tagData, groups] = await Promise.all([api('GET', '/api/admin/users'), api('GET', '/api/admin/tags'), api('GET', '/api/admin/groups')]);
  } catch (e) { return fail(e); }
  const reload = () => viewAdmin(tab);
  const tabs = el('div', { class: 'tabs' },
    [['access', t('tab_access')], ['users', t('tab_users')], ['groups', t('tab_groups')], ['tags', t('tab_tags')]].map(([k, label]) =>
      el('a', { href: '#/admin/' + k, class: tab === k ? 'active' : '' }, label)));
  const members = users.filter((u) => u.role !== 'admin');
  let content;
  if (tab === 'users') content = adminUsers(users, reload);
  else if (tab === 'groups') content = adminGroups(groups, users, reload);
  else if (tab === 'tags') content = adminTags(tagData, users, reload);
  else content = adminAccess(members, groups, tagData, reload);
  mount(el('h1', { class: 'page-title' }, t('admin_title')), tabs, content);
}

const LEVELS = ['none', 'read', 'write'];

function adminAccess(members, groups, tagData, reload) {
  const filter = el('input', { type: 'search', placeholder: t('filter_tags'), class: 'search small-search' });
  const tableWrap = el('div', { class: 'table-wrap' });
  const tags = tagData.tags;

  /** who: a user, or a group (isGroup) */
  function cell(who, tag, isGroup) {
    const map = isGroup ? tag.group_grants : tag.grants;
    let level = map[String(who.id)] || 'none';
    const btn = el('button', { type: 'button', class: 'lvl lvl-' + level, title: t('lvl_cell_title', { user: isGroup ? who.name : who.username, tag: tag.name }) }, t('lvl_' + level));
    btn.addEventListener('click', async () => {
      const next = LEVELS[(LEVELS.indexOf(level) + 1) % LEVELS.length];
      btn.disabled = true;
      try {
        await api('PUT', '/api/admin/grants', Object.assign({ tag: tag.name, level: next }, isGroup ? { group_id: who.id } : { user_id: who.id }));
        level = next;
        if (next === 'none') delete map[String(who.id)]; else map[String(who.id)] = next;
        btn.className = 'lvl lvl-' + level;
        btn.textContent = t('lvl_' + level);
      } catch (e) { fail(e); }
      btn.disabled = false;
    });
    return el('td', { class: 'c-lvl' }, btn);
  }

  function rowAll(tag, level) {
    return el('button', { type: 'button', class: 'btn btn-xs btn-ghost', title: t('set_all', { lvl: t('lvl_' + level) }), onclick: async () => {
      if (!members.length) return;
      try {
        await api('POST', '/api/admin/grants/bulk', { user_ids: members.map((u) => u.id), tags: [tag.name], level });
        reload();
      } catch (e) { fail(e); }
    } }, level === 'none' ? t('all_none') : level === 'read' ? t('all_read') : t('all_write'));
  }

  function render() {
    const q = filter.value.trim().toLowerCase();
    const shown = tags.filter((x) => !q || x.name.includes(q));
    if (!members.length && !groups.length) return fill(tableWrap, el('p', { class: 'muted pad-sm' }, t('no_members')));
    if (!tags.length) return fill(tableWrap, el('p', { class: 'muted pad-sm' }, t('no_admin_tags')));
    return fill(tableWrap, el('table', { class: 'matrix' },
      el('thead', {}, el('tr', {}, el('th', {}, t('col_tag')), el('th', { class: 'num' }, t('col_refs')),
        groups.map((g) => el('th', { class: 'c-lvl c-group', title: t('group_n_members', { n: g.members.length }) }, '👥 ' + g.name)),
        members.map((u) => el('th', { class: 'c-lvl', title: u.full_name || u.username }, u.username, !u.active ? el('div', { class: 'muted small' }, t('disabled')) : null)),
        el('th', {}, t('col_for_all')))),
      el('tbody', {}, shown.map((x) => el('tr', {},
        el('td', {}, tagChip(x.name)), el('td', { class: 'num' }, x.refs),
        groups.map((g) => cell(g, x, true)),
        members.map((u) => cell(u, x)),
        el('td', { class: 'nowrap' }, rowAll(x, 'read'), rowAll(x, 'write'), rowAll(x, 'none')))))));
  }
  filter.addEventListener('input', render);

  const tagChecks = tags.map((x) => ({ x, box: el('input', { type: 'checkbox' }) }));
  const userChecks = members.map((u) => ({ u, box: el('input', { type: 'checkbox' }) }));
  const groupChecks = groups.map((g) => ({ g, box: el('input', { type: 'checkbox' }) }));
  const extraTags = el('input', { placeholder: t('bulk_tags_ph') });
  const level = el('select', {}, el('option', { value: 'read' }, t('lvl_read_opt')), el('option', { value: 'write' }, t('lvl_write_opt')), el('option', { value: 'none' }, t('lvl_none_opt')));
  const bulk = el('form', { class: 'card', onsubmit: async (e) => {
    e.preventDefault();
    const tagNames = tagChecks.filter((c) => c.box.checked).map((c) => c.x.name).concat(parseTagInput(extraTags.value));
    const ids = userChecks.filter((c) => c.box.checked).map((c) => c.u.id);
    const gids = groupChecks.filter((c) => c.box.checked).map((c) => c.g.id);
    if (!tagNames.length || !(ids.length || gids.length)) return toast(t('choose_tag_user'), 'error');
    try {
      await api('POST', '/api/admin/grants/bulk', { user_ids: ids, group_ids: gids, tags: tagNames, level: level.value });
      toast(t('access_updated'));
      reload();
    } catch (ex) { fail(ex); }
  } },
  el('h3', {}, t('bulk_title')),
  el('div', { class: 'bulk-grid' },
    el('div', {}, el('h4', {}, t('tags')), el('div', { class: 'checklist' }, tagChecks.length ? tagChecks.map((c) => el('label', { class: 'check-inline' }, c.box, c.x.name)) : el('span', { class: 'muted' }, t('none_word'))), extraTags),
    el('div', {}, el('h4', {}, t('accounts_groups')), el('div', { class: 'checklist' },
      groupChecks.map((c) => el('label', { class: 'check-inline' }, c.box, '👥 ' + c.g.name)), userChecks.length ? userChecks.map((c) => el('label', { class: 'check-inline' }, c.box, c.u.username + (c.u.full_name ? ` (${c.u.full_name})` : ''))) : el('span', { class: 'muted' }, t('none_word')))),
    el('div', {}, el('h4', {}, t('access')), level, el('div', { class: 'form-actions' }, el('button', { type: 'submit', class: 'btn btn-primary' }, t('apply'))))));

  const newTag = el('input', { placeholder: t('new_tag') });
  render();
  return [
    el('div', { class: 'card' },
      el('div', { class: 'card-head' }, el('h3', {}, t('who_sees_what')), filter),
      el('p', { class: 'hint' }, t('access_hint')),
      tableWrap,
      el('form', { class: 'inline-form', onsubmit: async (e) => {
        e.preventDefault();
        try { await api('POST', '/api/admin/tags', { name: newTag.value }); reload(); } catch (ex) { fail(ex); }
      } }, newTag, el('button', { type: 'submit', class: 'btn' }, t('create_tag')))),
    bulk,
  ];
}

function adminUsers(users, reload) {
  const f = {
    username: el('input', { required: true, placeholder: t('username_ph'), pattern: '[A-Za-z0-9][A-Za-z0-9._-]{1,31}' }),
    password: el('input', { required: true, type: 'text', placeholder: t('password_ph'), minlength: state.config.min_password, autocomplete: 'off' }),
    full_name: el('input', { placeholder: t('full_name_ph') }),
    email: el('input', { type: 'email', placeholder: t('email_ph') }),
    role: el('select', {}, el('option', { value: 'user' }, t('role_user_opt')), el('option', { value: 'admin' }, t('role_admin_opt'))),
  };
  const gen = el('button', { type: 'button', class: 'btn btn-sm btn-ghost', onclick: () => {
    const chars = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    const a = new Uint32Array(14);
    crypto.getRandomValues(a);
    f.password.value = Array.from(a, (x) => chars[x % chars.length]).join('');
  } }, t('generate'));
  const create = el('form', { class: 'card', onsubmit: async (e) => {
    e.preventDefault();
    try {
      await api('POST', '/api/admin/users', { username: f.username.value, password: f.password.value, full_name: f.full_name.value, email: f.email.value, role: f.role.value });
      toast(t('account_created', { name: f.username.value }));
      reload();
    } catch (ex) { fail(ex); }
  } },
  el('h3', {}, t('new_account_title')),
  el('div', { class: 'new-user' }, f.username, el('div', { class: 'with-btn' }, f.password, gen), f.full_name, f.email, f.role,
    el('button', { type: 'submit', class: 'btn btn-primary' }, t('create'))),
  el('p', { class: 'hint' }, t('after_create_hint')));

  const update = async (u, changes, msg) => {
    try { await api('PUT', `/api/admin/users/${u.id}`, changes); toast(msg); reload(); } catch (e) { fail(e); reload(); }
  };

  const table = el('table', { class: 'users' },
    el('thead', {}, el('tr', {}, [t('col_username'), t('col_name'), t('col_email'), t('col_role'), t('col_active'), t('col_owned'), t('col_access'), ''].map((h) => el('th', {}, h)))),
    el('tbody', {}, users.map((u) => {
      const self = u.id === state.me.id;
      const role = el('select', { disabled: self, onchange: () => update(u, { role: role.value }, t('role_changed')) },
        el('option', { value: 'user' }, t('role_user_opt')), el('option', { value: 'admin' }, t('role_admin_opt')));
      role.value = u.role;
      const grants = Object.entries(u.grants);
      return el('tr', { class: u.active ? '' : 'inactive' },
        el('td', {}, el('strong', {}, u.username), self ? el('span', { class: 'muted small' }, t('you')) : null),
        el('td', {}, u.full_name), el('td', {}, u.email), el('td', {}, role),
        el('td', {}, el('input', { type: 'checkbox', checked: u.active, disabled: self, onchange: (e) => update(u, { active: e.target.checked }, e.target.checked ? t('account_enabled') : t('account_disabled')) })),
        el('td', { class: 'num' }, u.owned_refs),
        el('td', {}, u.role === 'admin' ? el('span', { class: 'muted' }, t('everything')) : grants.length
          ? grants.map(([tag, l]) => tagChip(tag + (l === 'write' ? ' ✎' : ''), { title: l === 'write' ? t('level_write_title') : t('level_read_title') }))
          : el('span', { class: 'muted' }, t('own_refs_only')),
        u.groups.length ? el('div', {}, u.groups.map((g) => el('span', { class: 'group-chip small' }, '👥 ' + g))) : null),
        el('td', { class: 'nowrap' },
          el('button', { type: 'button', class: 'btn btn-xs', onclick: () => {
            const p = el('input', { type: 'text', required: true, minlength: state.config.min_password, autocomplete: 'off' });
            modal(t('new_password_for', { name: u.username }), [el('label', {}, t('password_n_min', { n: state.config.min_password }), p),
              el('p', { class: 'hint' }, t('sessions_logged_out'))], t('save'), async () => {
              await api('PUT', `/api/admin/users/${u.id}`, { password: p.value });
              toast(t('password_changed'));
            });
            setTimeout(() => p.focus(), 50);
          } }, t('password_btn')),
          self ? null : el('button', { type: 'button', class: 'btn btn-xs btn-danger-ghost', onclick: async () => {
            if (!confirm(t('delete_account_q', { name: u.username }))) return;
            try { await api('DELETE', `/api/admin/users/${u.id}`); toast(t('account_deleted')); reload(); } catch (e) { fail(e); }
          } }, t('delete'))));
    })));
  return [create, el('div', { class: 'card' }, el('h3', {}, t('accounts_n', { n: users.length })), el('div', { class: 'table-wrap' }, table))];
}

function adminTags(tagData, users, reload) {
  const byId = Object.fromEntries(users.map((u) => [u.id, u]));
  const candidates = users.filter((u) => u.role !== 'admin');
  const rows = tagData.tags.map((x) => el('tr', {},
    el('td', {}, tagChip(x.name)),
    el('td', { class: 'num' }, x.refs),
    el('td', { class: 'num' }, Object.keys(x.grants).length + Object.keys(x.group_grants).length),
    el('td', {}, x.managers.length ? x.managers.map((id) => byId[id] ? el('span', { class: 'person-chip', style: `--h:${tagHue(byId[id].username)}`, title: byId[id].full_name || '' }, byId[id].username) : null)
      : el('span', { class: 'muted' }, t('none_dash'))),
    el('td', { class: 'nowrap' },
      el('button', { type: 'button', class: 'btn btn-xs', onclick: () => {
        const cl = memberChecklist(candidates, x.managers);
        modal(t('managers_of', { name: x.name }), [el('p', { class: 'hint' }, t('managers_hint')), cl.node], t('save'), async () => {
          await api('PUT', `/api/admin/tags/${x.id}/managers`, { user_ids: cl.values() });
          toast(t('managers_saved'));
          reload();
        });
      } }, t('managers_btn')),
      el('button', { type: 'button', class: 'btn btn-xs', onclick: () => {
        const name = el('input', { value: x.name, required: true });
        modal(t('rename_tag_q', { name: x.name }), [el('label', {}, t('new_name'), name),
          el('p', { class: 'hint' }, t('rename_merge_hint'))], t('rename'), async () => {
          const r = await api('PUT', `/api/admin/tags/${x.id}`, { name: name.value });
          toast(r.merged ? t('tags_merged') : t('tag_renamed'));
          state.refs = null;
          reload();
        });
        setTimeout(() => name.select(), 50);
      } }, t('rename_merge')),
      el('button', { type: 'button', class: 'btn btn-xs btn-danger-ghost', onclick: async () => {
        if (!confirm(t('delete_tag_q', { name: x.name, n: x.refs }))) return;
        try { await api('DELETE', `/api/admin/tags/${x.id}`); state.refs = null; toast(t('tag_deleted')); reload(); } catch (e) { fail(e); }
      } }, t('delete')))));
  return el('div', { class: 'card' },
    el('h3', {}, t('tags_n', { n: tagData.tags.length })),
    el('p', { class: 'muted' }, t('tags_stats', { total: tagData.total_refs, untagged: tagData.untagged_refs })),
    tagData.tags.length ? el('div', { class: 'table-wrap' }, el('table', { class: 'users' },
      el('thead', {}, el('tr', {}, el('th', {}, t('col_tag')), el('th', { class: 'num' }, t('col_references')), el('th', { class: 'num' }, t('col_accounts_access')), el('th', {}, t('col_managers')), el('th', {}, ''))),
      el('tbody', {}, rows))) : el('p', { class: 'muted' }, t('no_tag_admin')));
}

// -------------------------------------------------------------------- go

start();
