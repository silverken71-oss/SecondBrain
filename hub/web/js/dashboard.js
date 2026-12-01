// Tableau de bord : vue d'ensemble de tout ce qu'il y a à faire (écran de l'iMac, grands écrans).
import * as api from './api.js';
import { h, toast, timeFr, dateFr, empty } from './ui.js';

const DAY = 86400000;
const dayKey = (s) => new Date(s).toDateString();
function dayLabel(s) {
  const d = new Date(new Date(s).toDateString()); const t = new Date(new Date().toDateString());
  const n = Math.round((d - t) / DAY);
  if (n === 0) return 'Aujourd’hui';
  if (n === 1) return 'Demain';
  return d.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'short' });
}
const inDays = (s) => Math.round((new Date(new Date(s).toDateString()) - new Date(new Date().toDateString())) / DAY);
const whenLabel = (n) => (n < 0 ? `en retard de ${-n} j` : n === 0 ? 'aujourd’hui' : n === 1 ? 'demain' : `dans ${n} j`);

const panel = (domain, title, count, ...body) =>
  h('section', { class: 'dpanel', 'data-d': domain, 'aria-label': title },
    h('h2', null, title, count != null ? h('span', { class: 'count' }, String(count)) : null), ...body);
const sub = (title, cls = '') => h('h3', { class: 'dsub ' + cls }, title);

function taskRow(t, rerender, late = false) {
  const box = h('input', { type: 'checkbox', 'aria-label': 'Terminer : ' + t.title });
  box.addEventListener('change', async () => {
    try { const r = await api.post(`/tasks/${encodeURIComponent(t.id)}/done`, {}); toast(r?.queued ? 'Gardé. Envoi au retour du réseau.' : 'Bravo, c’est fait !'); rerender(); }
    catch { box.checked = false; toast('Impossible de terminer cette tâche.'); }
  });
  return h('li', { class: 'drow' + (late ? ' late' : '') }, h('label', { class: 'grow check' }, box, h('span', null, t.title)),
    t.due ? h('span', { class: 'due' }, late ? whenLabel(inDays(t.due)) : (String(t.due).includes('T') ? dateFr(t.due) + ' ' + timeFr(t.due) : dateFr(t.due))) : null);
}

export async function dashboard(el, rerender) {
  const d = await api.get('/dashboard');
  el.classList.add('dash');

  // Colonne 1 : agenda de la semaine, groupé par jour
  const days = new Map();
  for (const e of d.events || []) { const k = dayKey(e.start); if (!days.has(k)) days.set(k, []); days.get(k).push(e); }
  const agenda = days.size
    ? [...days.values()].map((evs) => h('div', { class: 'dday' }, sub(dayLabel(evs[0].start)),
      h('ul', { class: 'list' }, evs.map((e) => h('li', { class: 'drow' }, h('span', { class: 'time' }, String(e.start).includes('T') ? timeFr(e.start) : 'Journée'),
        h('span', { class: 'grow' }, e.title, e.location ? h('small', { class: 'muted' }, ' · ' + e.location) : null))))))
    : [empty('Rien de prévu cette semaine.')];

  // Colonne 2 : à faire
  const t = d.tasks || {};
  const todo = [];
  if (t.late?.length) todo.push(sub('En retard', 'danger'), h('ul', { class: 'list' }, t.late.map((x) => taskRow(x, rerender, true))));
  todo.push(sub('Aujourd’hui'), t.today?.length ? h('ul', { class: 'list' }, t.today.map((x) => taskRow(x, rerender))) : empty('Rien pour aujourd’hui.'));
  if (t.week?.length) todo.push(sub('Cette semaine'), h('ul', { class: 'list' }, t.week.map((x) => taskRow(x, rerender))));
  if (d.reminders?.length) todo.push(sub('Rappels'), h('ul', { class: 'list' }, d.reminders.map((x) => taskRow(x, rerender, inDays(x.due) < 0))));
  if (t.no_date?.length) todo.push(sub('Quand j’ai le temps'), h('ul', { class: 'list' }, t.no_date.map((x) => taskRow(x, rerender))));
  const nTodo = (t.late?.length || 0) + (t.today?.length || 0) + (t.week?.length || 0);

  // Colonne 3 : maison, courses, papiers, voyages
  const side = [];
  side.push(panel('shopping', 'Courses', (d.shopping || []).length,
    (d.shopping || []).length ? h('ul', { class: 'chips' }, d.shopping.map((s) => h('li', null, s))) : empty('Liste vide.')));
  side.push(panel('house', 'Maison', (d.maintenance || []).length,
    (d.maintenance || []).length ? h('ul', { class: 'list' }, d.maintenance.map((m) => h('li', { class: 'drow' + (m.days_left < 0 ? ' late' : '') },
      h('span', { class: 'grow' }, m.title), h('span', { class: 'due' }, whenLabel(m.days_left ?? inDays(m.next_due)))))) : empty('Aucun entretien à prévoir.')));
  if (d.renewals?.length) side.push(panel('docs', 'Papiers à renouveler', d.renewals.length,
    h('ul', { class: 'list' }, d.renewals.map((r) => h('li', { class: 'drow' }, h('span', { class: 'grow' }, r.title), h('span', { class: 'due' }, 'expire ' + dateFr(r.expires)))))));
  if (d.trips?.length) side.push(panel('travel', 'Voyages', d.trips.length,
    h('ul', { class: 'list' }, d.trips.map((v) => h('li', { class: 'drow' }, h('span', { class: 'grow' }, v.title), h('span', { class: 'due' }, whenLabel(inDays(v.start))))))));
  if (d.mails_actionable) side.push(h('p', { class: 'dnote', 'data-d': 'mail' }, `✉️ ${d.mails_actionable} mail(s) attendent une réponse. À traiter sur votre téléphone.`));

  el.append(
    ...(d.warnings?.length ? [h('p', { class: 'warn dwide' }, 'Certaines données sont indisponibles.')] : []),
    h('div', { class: 'dcols' },
      panel('calendar', 'Agenda · 7 jours', (d.events || []).length, ...agenda),
      panel('tasks', 'À faire', nTodo, ...todo),
      h('div', { class: 'dside' }, ...side)));
}
