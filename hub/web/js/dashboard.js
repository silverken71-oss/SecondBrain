// Tableau de bord « post-it » : vue d'ensemble de ce qu'il y a à faire, une couleur par personne.
import * as api from './api.js';
import { h, toast, timeFr, dateFr } from './ui.js';

const DAY = 86400000;
const KRAFT = '#EADBC0'; // post-it « toute la famille »
const midnight = (s) => new Date(new Date(s).toDateString());
const inDays = (s) => Math.round((midnight(s) - midnight(new Date())) / DAY);
const whenLabel = (n) => (n < 0 ? `retard ${-n} j` : n === 0 ? 'aujourd’hui' : n === 1 ? 'demain' : `dans ${n} j`);
const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export async function dashboard(el, rerender) {
  const d = await api.get('/dashboard');
  const family = d.family || [];
  const who = (name) => family.find((f) => norm(f.name) === norm(name));
  const colorOf = (name) => who(name)?.color || KRAFT;
  el.classList.add('board');
  const tilt = (i) => ['-2deg', '1.5deg', '-0.8deg', '2.2deg', '-1.6deg', '0.6deg'][i % 6];

  // Aimant (pastille) d'une personne
  const magnet = (name) => {
    const m = who(name);
    return m ? h('span', { class: 'magnet', title: m.name, 'data-c': m.color }, m.initial || m.name[0]) : null;
  };

  // Post-it : premier clic = « Fait ? », second clic = terminé
  let seq = 0;
  function postit(t, kind = '') {
    const n = seq++;
    const due = t.due ? inDays(t.due) : null;
    const note = h('button', { type: 'button', class: 'postit ' + kind + (due != null && due < 0 ? ' late' : ''), 'data-c': colorOf(t.who), 'data-tilt': tilt(n), 'aria-label': `${t.title}${t.who ? ', pour ' + t.who : ''}. Cliquer deux fois pour terminer.` },
      kind === 'rappel' ? h('span', { class: 'bell', 'aria-hidden': 'true' }, '🔔') : null,
      h('span', { class: 'ptitle' }, t.title),
      h('span', { class: 'pfoot' },
        h('span', { class: 'pdue' }, due == null ? '' : (kind === 'rappel' && String(t.due).includes('T') ? whenLabel(due) + ' ' + timeFr(t.due) : whenLabel(due))),
        magnet(t.who)),
      h('span', { class: 'pconfirm', 'aria-hidden': 'true' }, '✓ Fait ?'));
    note.addEventListener('click', async () => {
      if (!note.classList.contains('arm')) { note.classList.add('arm'); setTimeout(() => note.classList.remove('arm'), 4000); return; }
      note.classList.add('gone');
      try {
        const r = await api.post(`/tasks/${encodeURIComponent(t.id)}/done`, {});
        toast(r?.queued ? 'Gardé. Envoi au retour du réseau.' : (t.who ? `Bravo ${t.who} !` : 'Bravo, c’est fait !'));
        setTimeout(rerender, 350);
      } catch { note.classList.remove('gone', 'arm'); toast('Impossible de terminer cette tâche.'); }
    });
    return note;
  }
  const zone = (title, notes, emptyMsg, cls = '') => h('section', { class: 'zone ' + cls, 'aria-label': title },
    h('h2', { class: 'chalk' }, title), notes.length ? h('div', { class: 'notes' }, ...notes) : h('p', { class: 'chalk-empty' }, emptyMsg));

  // En-tête : date, aimants de la famille
  const legend = family.length ? h('ul', { class: 'legend', 'aria-label': 'Couleurs de la famille' },
    ...family.map((f) => h('li', null, h('span', { class: 'magnet', 'data-c': f.color }, f.initial || f.name[0]), f.name)),
    h('li', null, h('span', { class: 'magnet', 'data-c': KRAFT }, '★'), 'Tous')) : null;

  // La semaine : 7 pages de calendrier
  const start = midnight(new Date());
  const week = h('ol', { class: 'week', 'aria-label': 'Agenda des 7 prochains jours' });
  for (let i = 0; i < 7; i++) {
    const day = new Date(start.getTime() + i * DAY);
    const evs = (d.events || []).filter((e) => midnight(e.start).getTime() === day.getTime());
    week.append(h('li', { class: 'page' + (i === 0 ? ' today' : '') },
      h('div', { class: 'phead' }, h('span', { class: 'pday' }, i === 0 ? 'Aujourd’hui' : i === 1 ? 'Demain' : day.toLocaleDateString('fr-FR', { weekday: 'long' })), h('span', { class: 'pnum' }, String(day.getDate()))),
      evs.length ? h('ul', { class: 'evs' }, ...evs.slice(0, 4).map((e) => h('li', { class: 'ev', 'data-c': colorOf(e.who) },
        h('span', { class: 'etime' }, String(e.start).includes('T') ? timeFr(e.start) : '—'), h('span', { class: 'etitle' }, e.title))),
        evs.length > 4 ? h('li', { class: 'more' }, `+ ${evs.length - 4}`) : null) : h('p', { class: 'free' }, 'libre')));
  }

  // À faire
  const t = d.tasks || {};
  const nowNotes = [...(t.late || []).map((x) => postit(x)), ...(t.today || []).map((x) => postit(x)),
    ...(d.reminders || []).filter((r) => inDays(r.due) <= 1).map((x) => postit(x, 'rappel'))];
  const weekNotes = [...(t.week || []).map((x) => postit(x)), ...(d.reminders || []).filter((r) => inDays(r.due) > 1).map((x) => postit(x, 'rappel'))];
  const laterNotes = (t.no_date || []).slice(0, 4).map((x) => postit(x, 'small'));

  // Colonne de droite : bloc-notes des courses + fiches
  const shopping = h('a', { class: 'notepad', href: '#/courses', 'aria-label': 'Liste de courses' },
    h('h2', null, 'Courses ', h('span', { class: 'tally' }, String((d.shopping || []).length))),
    (d.shopping || []).length ? h('ul', null, ...d.shopping.slice(0, 8).map((s) => h('li', null, s)), d.shopping.length > 8 ? h('li', { class: 'more' }, `… et ${d.shopping.length - 8} autres`) : null)
      : h('p', null, 'Rien à acheter.'));
  const card = (cls, title, rows) => rows.length ? h('section', { class: 'index ' + cls }, h('h2', null, title), h('ul', null, ...rows)) : null;
  const house = card('house', '🏠 Maison', (d.maintenance || []).map((m) => h('li', { class: (m.days_left ?? inDays(m.next_due)) < 0 ? 'late' : '' }, h('span', null, m.title), h('em', null, whenLabel(m.days_left ?? inDays(m.next_due))))));
  const papers = card('papers', '📎 Papiers à renouveler', (d.renewals || []).map((r) => h('li', null, h('span', null, r.title), h('em', null, dateFr(r.expires)))));
  const trips = card('trip', '✈️ Prochain départ', (d.trips || []).map((v) => h('li', null, h('span', null, v.title), h('em', null, whenLabel(inDays(v.start))))));
  const mail = d.mails_actionable ? h('p', { class: 'envelope' }, h('strong', null, String(d.mails_actionable)), ' mail(s) attendent une réponse — à traiter sur le téléphone') : null;

  // Sur l'iMac, la légende va dans l'en-tête (gain de place)
  const top = document.querySelector('.kiosk header.top');
  top?.querySelector('.legend')?.remove();
  if (top && legend) top.insertBefore(legend, top.querySelector('.clock'));
  el.append(
    ...(top ? [] : [h('header', { class: 'bhead' }, legend)]),
    ...(d.warnings?.length ? [h('p', { class: 'chalk-warn' }, 'Certaines données sont indisponibles.')] : []),
    week,
    h('div', { class: 'bmain' },
      zone('À faire maintenant', nowNotes, 'Rien d’urgent. Profitez !', 'z-now'),
      h('div', { class: 'zstack' }, zone('Cette semaine', weekNotes, 'Semaine tranquille.', 'z-week'),
        laterNotes.length ? zone('Quand on a le temps', laterNotes, '', 'z-later') : null),
      h('aside', { class: 'side' }, shopping, house, papers, trips, mail)));

  // Couleurs : appliquées en JS (la CSP interdit les attributs style=)
  [el, legend].filter(Boolean).forEach((root) => root.querySelectorAll('[data-c]').forEach((n) => n.style.setProperty('--pc', n.dataset.c)));
  el.querySelectorAll('[data-tilt]').forEach((n) => n.style.setProperty('--tilt', n.dataset.tilt));
}
