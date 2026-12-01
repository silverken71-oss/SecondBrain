// Écrans administratifs : Factures et Planning pro.
import * as api from './api.js';
import { h, toast, card, empty, dateFr } from './ui.js';
import { money } from './decisions.js';

const field = (label, input) => h('label', { class: 'field' }, h('span', null, label), input);
const isAdult = () => !['enfant', 'ecran'].includes(api.state.me?.role);
const left = (n) => (n < 0 ? `retard ${-n} j` : n === 0 ? 'aujourd’hui' : n === 1 ? 'demain' : `dans ${n} j`);
const REC = { monthly: 'chaque mois', yearly: 'chaque année' };

export async function factures(el, rerender) {
  const bills = (await api.get('/bills?days=60')).filter((b) => !b.paid);
  const adult = isAdult();
  if (adult) {
    const f = { label: h('input', { type: 'text', id: 'bl', placeholder: 'Ex. : Électricité', required: true }), amount: h('input', { type: 'number', id: 'ba', step: '0.01', inputMode: 'decimal', min: '0' }),
      due: h('input', { type: 'date', id: 'bd', required: true }), rec: h('select', { id: 'br' }, h('option', { value: '' }, 'Une seule fois'), h('option', { value: 'monthly' }, 'Chaque mois'), h('option', { value: 'yearly' }, 'Chaque année')) };
    el.append(h('form', { class: 'addform', onsubmit: async (e) => {
      e.preventDefault(); if (!f.label.value.trim() || !f.due.value) return;
      try {
        const r = await api.post('/bills', { label: f.label.value.trim(), amount: f.amount.value === '' ? null : Number(f.amount.value), due: f.due.value, recurrence: f.rec.value || null });
        toast(r.queued ? 'Enregistré hors ligne.' : 'Facture ajoutée.'); rerender();
      } catch (er) { if (er instanceof api.AuthError) throw er; toast('Impossible d’ajouter la facture.'); }
    } }, field('Libellé', f.label), h('div', { class: 'two' }, field('Montant (€)', f.amount), field('À payer avant le', f.due)), field('Répétition', f.rec), h('button', { class: 'btn', type: 'submit' }, 'Ajouter')));
  }
  el.append(bills.length ? h('ul', { class: 'list' }, bills.map((b) => {
    const dl = b.days_left ?? 0;
    return h('li', { class: 'row-item bill' },
      h('span', { class: 'grow' }, h('strong', null, b.label), h('small', { class: 'muted block' }, [dateFr(b.due), REC[b.recurrence]].filter(Boolean).join(' · '))),
      h('span', { class: 'amt' }, money(b.amount) || '—'),
      h('span', { class: 'due' + (dl < 0 ? ' late' : '') }, left(dl)),
      adult ? h('button', { type: 'button', class: 'btn small', onclick: async (e) => {
        e.currentTarget.disabled = true;
        try { const r = await api.post(`/bills/${b.id}/paid`, {}); toast(r.queued ? 'Gardé. Envoi au retour du réseau.' : 'Facture payée.'); rerender(); }
        catch (er) { if (er instanceof api.AuthError) throw er; e.target.disabled = false; toast('Impossible de noter le paiement.'); }
      } }, 'Payée') : null);
  })) : empty('Aucune facture à payer.'));
}

const DAYS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche'];
const KIND = { depose: 'Dépose impossible', recupere: 'Récupération impossible' };

export async function pro(el, rerender) {
  const me = api.state.me?.name || '';
  const [pattern, conflicts] = await Promise.all([api.get('/pro/pattern'), api.get('/conflicts?days=14').catch(() => [])]);
  const rows = (pattern[me] || []).map((r) => ({ ...r }));
  const box = h('div', { class: 'proweek' });
  const tin = (type, val, label, on) => h('input', { type, value: val ?? '', 'aria-label': label, oninput: (e) => on(e.target.value) });
  const draw = () => box.replaceChildren(...DAYS.map((name, wd) => h('section', { class: 'proday', 'aria-label': name },
    h('h3', null, name),
    ...rows.map((r, i) => (r.weekday !== wd ? null : h('div', { class: 'prorow' },
      tin('time', r.start, `${name} début`, (v) => { r.start = v; }), tin('time', r.end, `${name} fin`, (v) => { r.end = v; }),
      tin('text', r.label, `${name} libellé`, (v) => { r.label = v; }),
      h('button', { type: 'button', class: 'btn small ghost', 'aria-label': `Retirer la plage du ${name.toLowerCase()}`, onclick: () => { rows.splice(i, 1); draw(); } }, '✕')))),
    h('button', { type: 'button', class: 'btn small ghost', onclick: () => { rows.push({ weekday: wd, start: '08:00', end: '18:00', label: '' }); draw(); } }, '+ Plage'))));
  draw();
  el.append(card('calendar', `Semaine type de ${me}`, null, box,
    h('button', { type: 'button', class: 'btn', onclick: async () => {
      try { await api.put('/pro/pattern', { ...pattern, [me]: rows.filter((r) => r.start && r.end) }); toast('Planning enregistré.'); rerender(); }
      catch (e) { if (e instanceof api.AuthError) throw e; toast(api.state.offline ? 'Enregistrement possible seulement en ligne.' : 'Impossible d’enregistrer.'); }
    } }, 'Enregistrer la semaine')));

  // Exceptions : lues sur le serveur (visibles depuis tous les appareils)
  let exc = await api.get(`/pro/exceptions?member=${encodeURIComponent(me)}&days=120`).catch(() => []);
  const save = () => {};
  const f = { date: h('input', { type: 'date', id: 'xd', required: true }), label: h('select', { id: 'xl' }, ['Garde', 'Congé', 'Réunion'].map((o) => h('option', { value: o }, o))),
    start: h('input', { type: 'time', id: 'xs' }), end: h('input', { type: 'time', id: 'xe' }), off: h('input', { type: 'checkbox', id: 'xo' }) };
  const list = h('ul', { class: 'list' });
  const drawExc = () => list.replaceChildren(...(exc.length ? exc.map((x) => h('li', { class: 'row-item' },
    h('span', { class: 'grow' }, `${dateFr(x.date)} · ${x.label}`, h('small', { class: 'muted block' }, x.off ? 'Absent toute la journée' : `${x.start || '—'} → ${x.end || '—'}`)),
    h('button', { type: 'button', class: 'btn small ghost', onclick: async () => {
      try { await api.del(`/pro/exception?member=${encodeURIComponent(me)}&date=${x.date}`); exc = exc.filter((y) => y !== x); save(); drawExc(); toast('Exception retirée.'); rerender(); }
      catch (e) { if (e instanceof api.AuthError) throw e; toast('Impossible de retirer.'); }
    } }, 'Retirer'))) : [empty('Aucune exception.')]));
  drawExc();
  el.append(card('calendar', 'Exceptions', null, h('form', { class: 'addform', onsubmit: async (e) => {
    e.preventDefault(); if (!f.date.value) return;
    const x = { member: me, date: f.date.value, start: f.off.checked ? null : f.start.value || null, end: f.off.checked ? null : f.end.value || null, label: f.label.value, off: f.off.checked };
    try { await api.post('/pro/exception', x, { queue: false }); exc = [...exc.filter((y) => y.date !== x.date), x].sort((a, b) => a.date.localeCompare(b.date)); save(); drawExc(); toast('Exception ajoutée.'); rerender(); }
    catch (er) { if (er instanceof api.AuthError) throw er; toast('Impossible d’ajouter.'); }
  } }, field('Date', f.date), field('Type', f.label), h('div', { class: 'two' }, field('De', f.start), field('À', f.end)),
  h('label', { class: 'check' }, f.off, h('span', null, 'Absent toute la journée')), h('button', { class: 'btn', type: 'submit' }, 'Ajouter')), list));

  el.append(card('house', 'Conflits avec la crèche', conflicts.length || null, conflicts.length
    ? h('ul', { class: 'list' }, conflicts.map((c) => h('li', { class: 'row-item col' }, h('strong', { class: 'late-t' }, `${dateFr(c.date)} · ${c.member} : ${KIND[c.kind] || c.kind}`), h('small', { class: 'muted' }, c.detail))))
    : empty('Aucun conflit dans les 14 prochains jours.')));
}
