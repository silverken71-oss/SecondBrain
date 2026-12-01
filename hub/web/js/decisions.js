// Écran « Décisions » : les mails triés qui demandent un geste humain, une action par carte.
import * as api from './api.js';
import { h, toast, sheet, dateFr, empty } from './ui.js';

const ORDER = ['repondre', 'facture', 'rdv', 'tache', 'papier', 'info', 'pub'];
export const CAT = { repondre: 'À répondre', facture: 'Facture', rdv: 'Rendez-vous', tache: 'Tâche', papier: 'Papier', info: 'Info', pub: 'Pub' };
const field = (label, input) => h('label', { class: 'field' }, h('span', null, label), input);
const eur = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });
export const money = (n) => (n == null || n === '' ? '' : eur.format(Number(n)));
const CACHE = 'sb_decisions';
const online = () => navigator.onLine && !api.state.offline;
const recipient = (from) => String(from || '').replace(/\s*<[^>]*>\s*$/, '').trim() || String(from || '');

async function loadFamily() {
  try { const f = await api.get('/family'); return (f || []).map((x) => (typeof x === 'string' ? x : x.name)).filter(Boolean); } catch { return []; }
}

export async function decisions(el, rerender) {
  let items;
  try { items = await api.get('/decisions?status=pending'); localStorage.setItem(CACHE, JSON.stringify(items)); }
  catch (e) {
    if (e instanceof api.AuthError || e.status) throw e;
    items = JSON.parse(localStorage.getItem(CACHE) || 'null'); if (!items) throw e;
  }
  const [family, stats] = await Promise.all([items.some((d) => d.category === 'tache') ? loadFamily() : [], api.get('/stats/mail?days=7').catch(() => null)]);
  let left = items.length;
  const count = h('h2', { class: 'dcount', 'aria-live': 'polite' });
  const groups = h('div', { class: 'dgroups' });
  const emptyMsg = empty('Boîte traitée. Rien à décider.');
  const upd = () => { count.textContent = left === 1 ? '1 décision' : left + ' décisions'; emptyMsg.hidden = left > 0; };
  const refresh = h('button', { type: 'button', class: 'btn small ghost', onclick: async () => {
    refresh.disabled = true;
    try { await api.post('/decisions/refresh', {}, { queue: false }); toast('Boîtes mises à jour.'); rerender(); }
    catch (e) { if (e instanceof api.AuthError) throw e; refresh.disabled = false; toast(online() ? 'Impossible d’actualiser.' : 'Actualisation possible seulement en ligne.'); }
  } }, 'Actualiser');
  el.append(h('div', { class: 'dhead' }, count, refresh), emptyMsg, groups);

  // Fait disparaître la carte une fois l'action faite
  const finish = (card, msg) => {
    toast(msg); left--; upd(); card.classList.add('gone');
    setTimeout(() => { const g = card.parentElement; card.remove(); if (g && !g.querySelector('.dcard')) g.closest('section')?.remove(); }, 320);
  };
  // Action simple : accept / ignore (file d'attente hors ligne)
  const act = (card, d, kind, body, okMsg, btns) => async () => {
    btns.forEach((b) => { b.disabled = true; });
    try {
      const r = await api.post(`/decisions/${d.id}/${kind}`, body ?? {});
      finish(card, r?.queued ? 'Gardé. Envoi au retour du réseau.' : okMsg);
    } catch (e) {
      if (e instanceof api.AuthError) throw e;
      btns.forEach((b) => { b.disabled = false; }); toast('Action impossible. Réessayez.');
    }
  };

  const build = (d) => {
    const p = d.proposal || {};
    const inputs = {};
    const inp = (key, label, type = 'text', val = '') => { inputs[key] = h('input', { type, value: val ?? '', 'aria-label': label }); return field(label, inputs[key]); };
    const btns = [];
    const B = (label, fn, cls = 'btn small') => { const b = h('button', { type: 'button', class: cls, onclick: fn }, label); btns.push(b); return b; };
    const card = h('article', { class: 'dcard', 'data-cat': d.category, 'aria-label': d.subject });
    const ignore = () => B('Ignorer', act(card, d, 'ignore', {}, 'Ignoré.', btns), 'btn small ghost');
    let body = [], actions = [];
    const val = (k) => inputs[k].value.trim();
    const accept = (okMsg, edits) => act(card, d, 'accept', { edits: edits() }, okMsg, btns);

    if (d.category === 'repondre') {
      const ta = h('textarea', { rows: 6, 'aria-label': 'Brouillon de réponse' }, p.draft || '');
      const instr = h('input', { type: 'text', placeholder: 'Ex. : plus court, plus formel', 'aria-label': 'Instructions' });
      const redo = h('form', { class: 'dredo', hidden: true, onsubmit: async (e) => {
        e.preventDefault(); btns.forEach((b) => { b.disabled = true; });
        try { const r = await api.post(`/decisions/${d.id}/regenerate`, { instructions: instr.value.trim() }, { queue: false }); ta.value = r.proposal?.draft || r.draft || ta.value; redo.hidden = true; instr.value = ''; toast('Nouveau brouillon prêt.'); }
        catch (er) { if (er instanceof api.AuthError) throw er; toast(online() ? 'Impossible de refaire le brouillon.' : 'Possible seulement en ligne.'); }
        btns.forEach((b) => { b.disabled = false; });
      } }, field('Instructions', instr), h('button', { class: 'btn small', type: 'submit' }, 'Refaire maintenant'));
      body = [ta, redo];
      actions = [
        B('Valider et envoyer', async () => {
          if (!online()) return toast('Envoi possible seulement en ligne');
          const text = ta.value.trim(); if (!text) return toast('Le message est vide.');
          if (/\[(à|a) compl(é|e)ter\]/i.test(text)) { ta.focus(); return toast('Complétez les « [à compléter] » avant d’envoyer.'); }
          const first = text.split('\n').filter(Boolean).slice(0, 3).join('\n');
          if (!(await sheet(`Envoyer ce mail à ${recipient(d.from)} ?`, first, 'Envoyer'))) return toast('Annulé.');
          btns.forEach((b) => { b.disabled = true; });
          try { await api.post(`/decisions/${d.id}/send`, { body: text, confirm: true }, { queue: false }); finish(card, 'Mail envoyé.'); }
          catch (e) {
            if (e instanceof api.AuthError) throw e;
            btns.forEach((b) => { b.disabled = false; });
            toast(e.status === 403 ? 'Seul le propriétaire de la boîte peut envoyer.' : online() ? 'Envoi impossible. Rien n’est parti.' : 'Envoi possible seulement en ligne');
          }
        }),
        B('Brouillon', accept('Enregistré dans les brouillons.', () => ({ draft: ta.value.trim() })), 'btn small ghost'),
        B('Refaire', () => { redo.hidden = !redo.hidden; if (!redo.hidden) instr.focus(); }, 'btn small ghost'),
        ignore()];
    } else if (d.category === 'facture') {
      body = [inp('label', 'Libellé', 'text', p.label), h('div', { class: 'two' }, inp('amount', 'Montant (€)', 'number', p.amount), inp('due', 'À payer avant le', 'date', p.due))];
      inputs.amount.step = '0.01'; inputs.amount.inputMode = 'decimal';
      if (p.amount != null) body.push(h('p', { class: 'muted' }, money(p.amount)));
      actions = [B('Ajouter aux factures', accept('Facture ajoutée.', () => ({ label: val('label'), amount: val('amount') === '' ? null : Number(val('amount')), due: val('due') || null }))), ignore()];
    } else if (d.category === 'rdv') {
      const dt = (s) => (s ? String(s).slice(0, 16) : '');
      body = [inp('title', 'Titre', 'text', p.title), h('div', { class: 'two' }, inp('start', 'Début', 'datetime-local', dt(p.start)), inp('end', 'Fin', 'datetime-local', dt(p.end))), inp('location', 'Lieu', 'text', p.location)];
      const iso = (v) => (v ? v + ':00' : null);
      actions = [B('Ajouter à l’agenda', accept('Ajouté à l’agenda.', () => ({ title: val('title'), start: iso(val('start')), end: iso(val('end')), location: val('location') || null }))), ignore()];
    } else if (d.category === 'tache') {
      const sel = h('select', { 'aria-label': 'Pour qui' }, h('option', { value: '' }, 'Toute la famille'), family.map((n) => h('option', { value: n, selected: n === p.who }, n)));
      body = [inp('title', 'Tâche', 'text', p.title), h('div', { class: 'two' }, inp('due', 'Pour le', 'date', p.due), field('Pour qui', sel))];
      actions = [B('Créer la tâche', accept('Tâche créée.', () => ({ title: val('title'), due: val('due') || null, who: sel.value || null }))), ignore()];
    } else if (d.category === 'papier') {
      body = [h('p', null, 'Classé dans Paperless (à vérifier)'), p.attachment ? h('p', { class: 'muted' }, '📎 ' + p.attachment) : null, (p.tags || []).length ? h('div', { class: 'chips' }, p.tags.map((t) => h('span', { class: 'tag' }, t))) : null];
      actions = [B('OK', accept('C’est noté.', () => ({}))), h('a', { class: 'btn small ghost', href: '#/documents' }, 'Voir les documents')];
    } else if (d.category === 'pub') {
      actions = [p.unsubscribe ? h('a', { class: 'btn small', href: p.unsubscribe, target: '_blank', rel: 'noopener noreferrer' }, 'Se désabonner') : null, ignore()];
    } else {
      actions = [B('Lu', accept('Marqué comme lu.', () => ({})))];
    }
    card.append(
      h('div', { class: 'dmeta' }, h('span', { class: 'cchip' }, CAT[d.category] || d.category),
        d.sensitive ? h('span', { class: 'badge', title: 'Sensible — IA locale seulement' }, '🔒 IA locale') : null,
        h('span', { class: 'due' }, dateFr(d.date))),
      h('p', { class: 'dfrom' }, d.from), h('h3', { class: 'dsubj' }, d.subject || '(sans objet)'),
      d.summary ? h('p', { class: 'dsum' }, d.summary) : null, ...body, h('div', { class: 'dact' }, ...actions));
    return card;
  };

  ORDER.forEach((c) => {
    const rows = items.filter((d) => d.category === c);
    if (rows.length) groups.append(h('section', { class: 'dgroup', 'data-cat': c, 'aria-label': CAT[c] }, h('h3', { class: 'dgh' }, CAT[c], h('span', { class: 'count' }, String(rows.length))), ...rows.map(build)));
  });
  upd();
  if (stats) el.append(h('p', { class: 'dstat' }, `Cette semaine : ${stats.auto_sorted} mails triés pour vous · ~${stats.est_minutes_saved} min gagnées`));
}
