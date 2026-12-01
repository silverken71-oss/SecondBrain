export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'text') el.textContent = v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) el.append(c.nodeType ? c : document.createTextNode(c));
  return el;
}
let tt;
export function toast(msg) {
  const t = document.getElementById('toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(tt); tt = setTimeout(() => t.classList.remove('show'), 4000);
  document.getElementById('result').textContent = msg;
}
const fmtD = new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' });
const fmtT = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' });
export function dateFr(s) { if (!s) return ''; const d = new Date(s); return isNaN(d) ? String(s) : fmtD.format(d); }
export function timeFr(s) { const d = new Date(s); return isNaN(d) ? '' : fmtT.format(d); }
export function dateTimeFr(s) { if (!s) return ''; const hasT = String(s).includes('T'); return dateFr(s) + (hasT ? ' ' + timeFr(s) : ''); }
export const isLate = (s) => s && new Date(s) < new Date(new Date().toDateString());
export const empty = (t) => h('p', { class: 'empty' }, t);
export function card(domain, title, count, ...body) {
  return h('section', { class: 'card', 'data-d': domain }, h('h2', null, title, count != null ? h('span', { class: 'count' }, String(count)) : null), ...body);
}
export function sheet(intent, text, okLabel = 'Valider') {
  return new Promise((resolve) => {
    const s = document.getElementById('sheet'), bg = document.getElementById('sheet-bg');
    const ok = document.getElementById('sheet-ok'), no = document.getElementById('sheet-cancel');
    document.getElementById('sheet-intent').textContent = intent; document.getElementById('sheet-text').textContent = text;
    ok.textContent = okLabel; const prev = document.activeElement;
    s.hidden = bg.hidden = false; ok.focus();
    const done = (v) => { s.hidden = bg.hidden = true; ok.onclick = no.onclick = bg.onclick = null; s.onkeydown = null; prev?.focus?.(); resolve(v); };
    ok.onclick = () => done(true); no.onclick = bg.onclick = () => done(false);
    s.onkeydown = (e) => { if (e.key === 'Escape') done(false); if (e.key === 'Tab') { const f = [no, ok]; const i = f.indexOf(document.activeElement); e.preventDefault(); f[(i + (e.shiftKey ? -1 : 1) + 2) % 2].focus(); } };
  });
}
