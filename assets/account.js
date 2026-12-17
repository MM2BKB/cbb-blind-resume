/* Full Court accounts: optional sign-in that saves picks to the cloud, plus an anonymous page-view counter.
   Without an account nothing changes: picks stay in this browser. Talks to Supabase over plain fetch calls. */
(function () {
  'use strict';
  var URL_ = 'https://crkerbyjcvjgkhgcujgu.supabase.co';
  /* public "anon" key: it is meant to sit in web pages; row-level rules in the database decide what it can touch */
  var ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNya2VyYnlqY3ZqZ2toZ2N1amd1Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyODg5MjAsImV4cCI6MjExMjg2NDkyMH0.d2bf4GRv4yN9RbY4xZ94CwB2A4gcdqDRi8RdSygpg20';
  /* the picks and lists that follow a person from device to device */
  var KEYS = ['fullcourt-pickhist-v1', 'cbb-blind-resume-torvik-v3', 'cbb-blind-resume-t25-v1', 'fullcourt-blind-top40-v1',
    'cbb-blind-resume-games-v1', 'cbb-blind-resume-extra-v1', 'fullcourt-picks-v1', 'fullcourt-myteam-v1'];
  var SES = 'fc-acct-session', META = 'fc-acct-meta', DIRTY = 'fc-acct-dirty', VID = 'fc-vid';

  var ls = window.localStorage, store = null;
  try { ls.getItem('x'); store = ls; } catch (e) { return; }
  var rawSet = Storage.prototype.setItem, rawRemove = Storage.prototype.removeItem;
  var applying = false, session = null, pushTimer = null, busy = false;

  function jget(k) { try { return JSON.parse(store.getItem(k) || 'null'); } catch (e) { return null; } }
  function put(k, v) { rawSet.call(store, k, typeof v === 'string' ? v : JSON.stringify(v)); }
  function drop(k) { rawRemove.call(store, k); }
  function hasLocal() { return KEYS.some(function (k) { return store.getItem(k) !== null; }); }
  function bundle() { var o = {}; KEYS.forEach(function (k) { var v = store.getItem(k); if (v !== null) o[k] = v; }); return o; }

  /* ---------- low-level calls ---------- */
  function api(path, opts, token) {
    opts = opts || {};
    var h = { apikey: ANON, Authorization: 'Bearer ' + (token || ANON), 'Content-Type': 'application/json' };
    if (opts.headers) for (var k in opts.headers) h[k] = opts.headers[k];
    return fetch(URL_ + path, { method: opts.method || 'GET', headers: h, body: opts.body, keepalive: !!opts.keepalive })
      .then(function (r) { return r.text().then(function (t) { var j = null; try { j = t ? JSON.parse(t) : null; } catch (e) {} return { ok: r.ok, status: r.status, json: j }; }); });
  }
  function saveSession(j) {
    session = { access: j.access_token, refresh: j.refresh_token, exp: Date.now() + (j.expires_in || 3600) * 1000, uid: j.user.id, email: j.user.email };
    put(SES, session);
  }
  function token() {
    if (!session) return Promise.resolve(null);
    if (session.exp - Date.now() > 60000) return Promise.resolve(session.access);
    return api('/auth/v1/token?grant_type=refresh_token', { method: 'POST', body: JSON.stringify({ refresh_token: session.refresh }) })
      .then(function (r) { if (r.ok && r.json && r.json.access_token) { saveSession(r.json); return session.access; } if (r.status >= 400 && r.status < 500) signOutLocal(); return null; })
      .catch(function () { return null; });
  }
  function signOutLocal() { session = null; drop(SES); drop(META); drop(DIRTY); paint(); }

  /* ---------- syncing picks ---------- */
  function markDirty() {
    if (!session || applying) return;
    put(DIRTY, '1');
    clearTimeout(pushTimer);
    pushTimer = setTimeout(function () { sync(); }, 1500);
  }
  Storage.prototype.setItem = function (k, v) { rawSet.call(this, k, v); if (this === store && KEYS.indexOf(k) >= 0) markDirty(); };
  Storage.prototype.removeItem = function (k) { rawRemove.call(this, k); if (this === store && KEYS.indexOf(k) >= 0) markDirty(); };

  function getRow(t) {
    return api('/rest/v1/user_state?select=data,updated_at', {}, t).then(function (r) {
      if (!r.ok) throw new Error('read failed');
      return r.json && r.json.length ? r.json[0] : null;
    });
  }
  function push(t, expectedAt, keepalive) {
    var data = { v: 1, keys: bundle() };
    var p = expectedAt
      ? api('/rest/v1/user_state?user_id=eq.' + session.uid + '&updated_at=eq.' + encodeURIComponent(expectedAt), { method: 'PATCH', body: JSON.stringify({ data: data }), headers: { Prefer: 'return=representation' }, keepalive: keepalive }, t)
      : api('/rest/v1/user_state', { method: 'POST', body: JSON.stringify({ data: data }), headers: { Prefer: 'return=representation' }, keepalive: keepalive }, t);
    return p.then(function (r) {
      if (r.ok && r.json && r.json.length) { put(META, { uid: session.uid, at: r.json[0].updated_at }); drop(DIRTY); return true; }
      return false;
    });
  }
  function applyCloud(row) {
    applying = true;
    var keys = (row.data && row.data.keys) || {};
    KEYS.forEach(function (k) { if (typeof keys[k] === 'string') put(k, keys[k]); else drop(k); });
    put(META, { uid: session.uid, at: row.updated_at }); drop(DIRTY);
    location.reload();
  }
  function sync(again) {
    if (!session || busy) return Promise.resolve();
    busy = true; setStatus('Syncing…');
    return token().then(function (t) {
      if (!t) throw new Error('no token');
      return getRow(t).then(function (row) {
        var meta = jget(META), mine = !!(meta && meta.uid === session.uid), dirty = store.getItem(DIRTY) === '1';
        if (!row) { return (hasLocal() ? push(t, null) : Promise.resolve(true)).then(function () { setStatus('Saved'); }); }
        if (mine && meta.at === row.updated_at) { return (dirty ? push(t, row.updated_at).then(function (ok) { if (!ok && !again) { busy = false; return sync(true); } }) : Promise.resolve()).then(function () { setStatus('Saved'); }); }
        var cloudHas = row.data && row.data.keys && Object.keys(row.data.keys).length > 0;
        if (!cloudHas) { return (hasLocal() ? push(t, row.updated_at) : Promise.resolve()).then(function () { setStatus('Saved'); }); }
        if (!hasLocal() || (mine && !dirty)) { applyCloud(row); return; }
        setStatus('Choose which picks to keep'); choose(row, t);
      });
    }).catch(function () { setStatus('Could not reach your account. Picks are still saved on this device.'); })
      .then(function () { busy = false; });
  }
  window.addEventListener('pagehide', function () {
    if (session && store.getItem(DIRTY) === '1' && session.exp - Date.now() > 5000) {
      var m = jget(META); var body = JSON.stringify({ data: { v: 1, keys: bundle() } });
      if (m && m.at && body.length < 60000) api('/rest/v1/user_state?user_id=eq.' + session.uid + '&updated_at=eq.' + encodeURIComponent(m.at), { method: 'PATCH', body: body, keepalive: true }, session.access).catch(function () {});
    }
  });

  /* ---------- page views (anonymous: a random id kept in this browser, the page name, the time) ---------- */
  function logView() {
    try {
      if (navigator.doNotTrack === '1' || /^(localhost|127\.|file)/.test(location.hostname) || location.protocol === 'file:') return;
      var page = (location.pathname.split('/').pop() || 'index').replace(/\.html$/, '') || 'index';
      if (sessionStorage.getItem('fc-v-' + page)) return;
      sessionStorage.setItem('fc-v-' + page, '1');
      var id = store.getItem(VID);
      if (!id) { id = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now()); put(VID, id); }
      api('/rest/v1/events', { method: 'POST', body: JSON.stringify({ visitor: id, kind: 'view', page: page.slice(0, 60) }), headers: { Prefer: 'return=minimal' } }).catch(function () {});
    } catch (e) {}
  }

  /* ---------- interface ---------- */
  var css = '.fca-btn{margin-left:auto;background:transparent;color:#F4F1EA;border:1.5px solid #6B6B6B;border-radius:8px;min-height:40px;padding:8px 14px;font:600 14px Inter,system-ui,sans-serif;cursor:pointer;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
    '.fca-btn:hover{border-color:#F4F1EA}.fca-btn:focus-visible{outline:3px solid #F26A1B;outline-offset:2px}' +
    '.fca-btn.on{border-color:#F26A1B}@media(max-width:640px){.fc-logo{order:0;flex:1 1 auto}.fca-btn{order:1;margin-left:0}.fc-nav{order:2;flex:1 1 100%}}' +
    'dialog.fca{border:1px solid #333;border-radius:14px;background:#1C1C1C;color:#F4F1EA;padding:0;width:min(420px,calc(100vw - 24px));font:15px/1.45 Inter,system-ui,sans-serif}' +
    'dialog.fca::backdrop{background:rgba(0,0,0,.65)}.fca-in{padding:22px 22px 20px}' +
    '.fca h2{margin:0 0 4px;font:800 26px "Barlow Condensed","Arial Narrow",sans-serif;text-transform:uppercase;letter-spacing:.01em}' +
    '.fca p{margin:6px 0;color:#CFCBC2}.fca .sm{font-size:13px;color:#A8A399}' +
    '.fca label{display:block;margin:12px 0 4px;font-weight:600;font-size:14px}' +
    '.fca input{width:100%;min-height:44px;box-sizing:border-box;border:1.5px solid #4A4A4A;border-radius:8px;background:#121212;color:#F4F1EA;padding:10px 12px;font:16px Inter,system-ui,sans-serif}' +
    '.fca input:focus{outline:3px solid #F26A1B;outline-offset:1px;border-color:#F26A1B}' +
    '.fca .row{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}' +
    '.fca button.b{min-height:44px;border-radius:10px;padding:10px 18px;font:700 15px Inter,system-ui,sans-serif;border:1.5px solid #6B6B6B;background:transparent;color:#F4F1EA;cursor:pointer}' +
    '.fca button.b.p{background:#F26A1B;border-color:#F26A1B;color:#121212}.fca button.b:hover{filter:brightness(1.1)}' +
    '.fca button.b:focus-visible{outline:3px solid #F26A1B;outline-offset:2px}.fca button.b:disabled{opacity:.6;cursor:default}' +
    '.fca .tabs{display:flex;gap:6px;margin:12px 0 2px}.fca .tabs button{flex:1;min-height:42px;border-radius:8px;border:1.5px solid #4A4A4A;background:transparent;color:#F4F1EA;font:600 14px Inter,system-ui,sans-serif;cursor:pointer}' +
    '.fca .tabs button[aria-selected=true]{background:#F4F1EA;color:#121212;border-color:#F4F1EA}' +
    '.fca .err{color:#FF8F4D;min-height:20px;margin:10px 0 0;font-weight:600;font-size:14px}.fca .ok{color:#8FD694}' +
    '.fca .x{position:absolute;top:10px;right:10px;background:none;border:0;color:#BDBDBD;font-size:24px;line-height:1;width:44px;height:44px;cursor:pointer}';
  var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);

  var btn, dlg, statusText = '', mode = 'in';
  function el(tag, attrs, kids) {
    var e = document.createElement(tag);
    for (var k in (attrs || {})) { if (k === 'text') e.textContent = attrs[k]; else if (k === 'class') e.className = attrs[k]; else e.setAttribute(k, attrs[k]); }
    (kids || []).forEach(function (c) { if (c) e.appendChild(c); });
    return e;
  }
  function paint() {
    if (!btn) return;
    btn.textContent = session ? session.email : 'Sign in';
    btn.classList.toggle('on', !!session);
    btn.setAttribute('aria-label', session ? 'Account: ' + session.email : 'Sign in or create an account to save your picks');
    if (session) { checkAdmin(); }
  }
  function setStatus(s) { statusText = s; var n = document.getElementById('fca-status'); if (n) n.textContent = s; }

  function openDialog() {
    if (!dlg) { dlg = el('dialog', { class: 'fca', 'aria-label': 'Account' }); document.body.appendChild(dlg); dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); }); }
    render(); if (!dlg.open) dlg.showModal();
    var f = dlg.querySelector('input'); if (f) f.focus();
  }
  function close() { if (dlg && dlg.open) dlg.close(); }
  function shell(children) {
    var x = el('button', { class: 'x', type: 'button', 'aria-label': 'Close', text: '×' }); x.onclick = close;
    return el('div', { class: 'fca-in', style: 'position:relative' }, [x].concat(children));
  }
  function render() {
    dlg.textContent = '';
    if (session) {
      var out = el('button', { class: 'b', type: 'button', text: 'Sign out' });
      out.onclick = function () { signOutLocal(); close(); };
      var now = el('button', { class: 'b p', type: 'button', text: 'Sync now' });
      now.onclick = function () { sync(); };
      var del = el('button', { class: 'b', type: 'button', text: 'Delete my saved picks' });
      del.onclick = function () {
        if (!confirm('Delete the picks saved in your account? Picks on this device stay.')) return;
        token().then(function (t) { return api('/rest/v1/user_state?user_id=eq.' + session.uid, { method: 'DELETE' }, t); })
          .then(function (r) { if (r.ok) { drop(META); setStatus('Deleted from your account'); } else setStatus('Could not delete. Try again.'); });
      };
      dlg.appendChild(shell([el('h2', { text: 'Your account' }), el('p', { text: session.email }),
        el('p', { class: 'sm', id: 'fca-status', text: statusText || 'Your picks save to this account automatically.' }),
        el('p', { class: 'sm', text: 'Your email and saved picks are all that is stored. Nothing is sold or shared.' }),
        el('div', { class: 'row' }, [now, out, del])]));
      return;
    }
    var email = el('input', { id: 'fca-email', type: 'email', autocomplete: 'email', inputmode: 'email', required: '', maxlength: '254' });
    var pw = el('input', { id: 'fca-pw', type: 'password', autocomplete: mode === 'up' ? 'new-password' : 'current-password', required: '', minlength: '8', maxlength: '72' });
    var err = el('p', { class: 'err', role: 'alert', id: 'fca-err' });
    var go = el('button', { class: 'b p', type: 'submit', text: mode === 'up' ? 'Create account' : 'Sign in' });
    var tIn = el('button', { type: 'button', role: 'tab', 'aria-selected': String(mode === 'in'), text: 'Sign in' });
    var tUp = el('button', { type: 'button', role: 'tab', 'aria-selected': String(mode === 'up'), text: 'Create account' });
    tIn.onclick = function () { mode = 'in'; render(); }; tUp.onclick = function () { mode = 'up'; render(); };
    var form = el('form', { novalidate: '' }, [el('label', { for: 'fca-email', text: 'Email' }), email, el('label', { for: 'fca-pw', text: mode === 'up' ? 'Password (8 or more characters)' : 'Password' }), pw, err, el('div', { class: 'row' }, [go])]);
    form.onsubmit = function (e) {
      e.preventDefault(); err.textContent = ''; err.className = 'err';
      var em = email.value.trim().toLowerCase(), p = pw.value;
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) { err.textContent = 'Enter a valid email.'; return; }
      if (p.length < 8) { err.textContent = 'Use a password with at least 8 characters.'; return; }
      go.disabled = true; go.textContent = 'One moment…';
      var first = mode === 'up'
        ? api('/functions/v1/signup', { method: 'POST', body: JSON.stringify({ email: em, password: p }) }).then(function (r) { if (!r.ok) throw new Error((r.json && r.json.error) || 'Could not create the account.'); })
        : Promise.resolve();
      first.then(function () { return api('/auth/v1/token?grant_type=password', { method: 'POST', body: JSON.stringify({ email: em, password: p }) }); })
        .then(function (r) {
          if (!r.ok || !r.json || !r.json.access_token) throw new Error('Wrong email or password.');
          saveSession(r.json); paint(); close(); sync();
        })
        .catch(function (x) { err.textContent = x && x.message ? x.message : 'Something went wrong. Try again.'; go.disabled = false; go.textContent = mode === 'up' ? 'Create account' : 'Sign in'; });
    };
    dlg.appendChild(shell([el('h2', { text: 'Save your picks' }),
      el('p', { text: 'Optional. An account saves your picks and lists so they follow you to any device. Without one, they stay in this browser, as before.' }),
      el('div', { class: 'tabs', role: 'tablist' }, [tIn, tUp]), form,
      el('p', { class: 'sm', text: 'We store your email and your saved picks, nothing else. No ads, nothing sold or shared. There is no password reset yet, so keep your password somewhere safe.' })]));
  }

  function choose(row, t) {
    if (!dlg) { dlg = el('dialog', { class: 'fca', 'aria-label': 'Account' }); document.body.appendChild(dlg); }
    dlg.textContent = '';
    var a = el('button', { class: 'b p', type: 'button', text: 'Use my account’s picks' });
    var b = el('button', { class: 'b', type: 'button', text: 'Keep this device’s picks' });
    a.onclick = function () { applyCloud(row); };
    b.onclick = function () { b.disabled = true; push(t, row.updated_at).then(function (ok) { setStatus(ok ? 'Saved' : 'Could not save. Try again.'); close(); }); };
    dlg.appendChild(shell([el('h2', { text: 'Two sets of picks' }),
      el('p', { text: 'Your account already has saved picks, and this device has its own. Which should win?' }),
      el('p', { class: 'sm', text: 'The one you do not choose is replaced. If you are unsure, pick your account’s; this device’s picks can be saved again afterward.' }),
      el('div', { class: 'row' }, [a, b])]));
    if (!dlg.open) dlg.showModal();
  }

  function checkAdmin() {
    if (!session || document.getElementById('fca-stats')) return;
    var cached = sessionStorage.getItem('fc-admin-' + session.uid);
    function show() { var nav = document.querySelector('.fc-nav'); if (!nav || document.getElementById('fca-stats')) return;
      var a = el('a', { id: 'fca-stats', href: 'stats.html', text: 'Stats' }); if (/stats\.html$/.test(location.pathname)) a.setAttribute('aria-current', 'page'); nav.appendChild(a); }
    if (cached === '1') { show(); return; }
    if (cached === '0') return;
    token().then(function (t) { if (!t) return; return api('/rest/v1/rpc/is_admin', { method: 'POST', body: '{}' }, t); })
      .then(function (r) { if (!r) return; var yes = r.ok && r.json === true; sessionStorage.setItem('fc-admin-' + session.uid, yes ? '1' : '0'); if (yes) show(); }).catch(function () {});
  }

  /* used by the Stats page */
  window.FCAccount = { token: token, api: api, user: function () { return session; }, open: openDialog, ready: null };

  function init() {
    session = jget(SES);
    var holder = document.querySelector('.fc-top-in');
    btn = el('button', { class: 'fca-btn', type: 'button' });
    btn.onclick = openDialog;
    if (holder) { var ss = document.getElementById('fc-ss'); holder.insertBefore(btn, ss ? ss.nextSibling : null); } else { btn.style.cssText = 'position:fixed;top:8px;right:8px;z-index:50;background:#121212'; document.body.appendChild(btn); }
    paint();
    if (session) sync();
    logView();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
