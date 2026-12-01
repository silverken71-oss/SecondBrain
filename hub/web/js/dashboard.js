// Tableau de bord « post-it » : vue d'ensemble de ce qu'il y a à faire, une couleur par personne.
import * as api from './api.js';
import { h, toast, timeFr, dateFr } from './ui.js';

const DAY = 86400000;
const KRAFT = '#EADBC0'; // post-it « toute la famille »
const midnight = (s) => new Date(new Date(s).toDateString());
const inDays = (s) => Math.round((midnight(s) - midnight(new Date())) / DAY);
const whenLabel = (n) => (n < 0 ? `retard ${-n} j` : n === 0 ? 'aujourd’hui' : n === 1 ? 'demain' : `dans ${n} j`);
const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

// Icônes météo : SVG dessinés ici (aucune ressource externe, aucun style en ligne)
const SVGNS = 'http://www.w3.org/2000/svg';
const svg = (tag, attrs = {}, ...kids) => {
  const n = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  n.append(...kids);
  return n;
};
const CLOUD = 'M14 34a8 8 0 0 1-.6-16 10 10 0 0 1 19.4-1.5A8.5 8.5 0 0 1 34 34z';
export function weatherIcon(key) {
  const cloud = (fill, dy = -4) => svg('path', { d: CLOUD, fill, transform: `translate(0 ${dy})` });
  const line = (d, stroke, w = 3) => svg('path', { d, stroke, 'stroke-width': w, 'stroke-linecap': 'round', fill: 'none' });
  const parts = {
    soleil: () => [svg('circle', { cx: 24, cy: 24, r: 9, fill: '#FFC83D' }),
      line('M24 5v6M24 37v6M5 24h6M37 24h6M10.6 10.6l4.2 4.2M33.2 33.2l4.2 4.2M10.6 37.4l4.2-4.2M33.2 14.8l4.2-4.2', '#FFC83D')],
    nuage: () => [cloud('#E6ECEF', 2)],
    pluie: () => [cloud('#C9D3D8'), line('M16 38l-2 6M25 38l-2 6M34 38l-2 6', '#6EC1FF')],
    neige: () => [cloud('#D5DEE2'), ...[[16, 40], [25, 43], [34, 40]].map(([x, y]) => svg('circle', { cx: x, cy: y, r: 2.6, fill: '#FFFFFF' }))],
    orage: () => [cloud('#A9B4BA'), svg('path', { d: 'M26 28l-8 11h6l-3 8 11-13h-6z', fill: '#FFC83D' })],
    brouillard: () => [cloud('#D5DEE2', -6), line('M10 33h28M14 39h24M10 45h20', '#B8C4CA')],
  };
  return svg('svg', { class: 'wxi', viewBox: '0 0 48 48', width: 46, height: 46, role: 'img', 'aria-hidden': 'true', focusable: 'false' }, ...(parts[key] || parts.nuage)());
}

export async function dashboard(el, rerender) {
  const [d, care7] = await Promise.all([api.get('/dashboard'), api.get('/childcare?days=7').catch(() => [])]);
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
  function postit(t, kind = '', doneUrl = null) {
    const n = seq++;
    const due = t.due ? inDays(t.due) : null;
    const note = h('button', { type: 'button', class: 'postit ' + kind + (due != null && due < 0 ? ' late' : ''), 'data-c': colorOf(t.who), 'data-tilt': tilt(n), 'aria-label': `${t.title}${t.who ? ', pour ' + t.who : ''}. Cliquer deux fois pour terminer.` },
      kind === 'rappel' ? h('span', { class: 'bell', 'aria-hidden': 'true' }, '🔔') : kind === 'corvee' ? h('span', { class: 'bell', title: 'Corvée en rotation', 'aria-hidden': 'true' }, '↻') : null,
      h('span', { class: 'ptitle' }, t.title),
      h('span', { class: 'pfoot' },
        h('span', { class: 'pdue' }, due == null ? '' : (kind === 'rappel' && String(t.due).includes('T') ? whenLabel(due) + ' ' + timeFr(t.due) : whenLabel(due))),
        magnet(t.who)),
      h('span', { class: 'pconfirm', 'aria-hidden': 'true' }, '✓ Fait ?'));
    note.addEventListener('click', async () => {
      if (!note.classList.contains('arm')) { note.classList.add('arm'); setTimeout(() => note.classList.remove('arm'), 4000); return; }
      note.classList.add('gone');
      try {
        const r = await api.post(doneUrl || `/tasks/${encodeURIComponent(t.id)}/done`, {});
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
  // Charge de la semaine (adultes) : barres proportionnelles, sans jugement
  const load = d.load || []; const maxL = Math.max(1, ...load.map((l) => l.total || 0));
  const loadEl = load.length ? h('div', { class: 'load', title: 'Charge des 7 prochains jours : tâches + corvées + trajets crèche' },
    h('span', { class: 'ltitle' }, 'Cette semaine'),
    ...load.map((l) => h('span', { class: 'lrow' }, h('span', { class: 'lname' }, l.name),
      h('span', { class: 'lbar' }, h('span', { class: 'lfill', 'data-c': l.color, 'data-w': String(Math.round(100 * (l.total || 0) / maxL)) })), h('em', null, String(l.total || 0))))) : null;

  // La semaine : 7 pages de calendrier
  const start = midnight(new Date());
  const week = h('ol', { class: 'week', 'aria-label': 'Agenda des 7 prochains jours' });
  for (let i = 0; i < 7; i++) {
    const day = new Date(start.getTime() + i * DAY);
    const evs = (d.events || []).filter((e) => midnight(e.start).getTime() === day.getTime());
    const care = (care7 || []).filter((c) => midnight(c.date).getTime() === day.getTime());
    const conf = (d.conflicts || []).filter((c) => midnight(c.date).getTime() === day.getTime());
    week.append(h('li', { class: 'page' + (i === 0 ? ' today' : '') },
      h('div', { class: 'phead' }, h('span', { class: 'pday' }, i === 0 ? 'Aujourd’hui' : i === 1 ? 'Demain' : day.toLocaleDateString('fr-FR', { weekday: 'long' })), h('span', { class: 'pnum' }, String(day.getDate()))),
      care.length ? h('ul', { class: 'care' }, ...care.map((c) => h('li', { class: c.exception ? 'exc' : '', title: `${c.child} · ${c.place || ''}${c.note ? ' · ' + c.note : ''}` },
        h('span', { class: 'cwho' }, 'dépose', magnet(c.drop_by) || h('span', { class: 'magnet q' }, '?')),
        h('span', { class: 'cwho' }, 'récupère', magnet(c.pick_by) || h('span', { class: 'magnet q' }, '?'))))) : null,
      conf.length ? h('p', { class: 'conf', role: 'note', title: conf.map((c) => c.detail).join(' | '), 'aria-label': 'Conflit : ' + conf.map((c) => c.detail).join(' ; ') }, '⚠ ' + conf.map((c) => (c.kind === 'recupere' ? 'récup.' : 'dépose') + ' ' + (c.member || '')).join(', ')) : null,
      evs.length ? h('ul', { class: 'evs' }, ...evs.slice(0, 4).map((e) => h('li', { class: 'ev', 'data-c': colorOf(e.who) },
        h('span', { class: 'etime' }, String(e.start).includes('T') ? timeFr(e.start) : '—'), h('span', { class: 'etitle' }, e.title))),
        evs.length > 3 ? h('li', { class: 'more' }, `+ ${evs.length - 3}`) : null) : h('p', { class: 'free' }, 'libre')));
  }

  // À faire
  const t = d.tasks || {};
  const nowNotes = [...(t.late || []).map((x) => postit(x)), ...(t.today || []).map((x) => postit(x)),
    ...(d.reminders || []).filter((r) => inDays(r.due) <= 1).map((x) => postit(x, 'rappel'))];
  const weekNotes = [...(t.week || []).map((x) => postit(x)), ...(d.reminders || []).filter((r) => inDays(r.due) > 1).map((x) => postit(x, 'rappel'))];
  const chores = (d.chores || []);
  const choreNote = (c) => postit({ ...c, due: c.next_due }, 'corvee', `/chores/${encodeURIComponent(c.id)}/done`);
  nowNotes.push(...chores.filter((c) => c.days_left <= 0).map(choreNote));
  weekNotes.unshift(...chores.filter((c) => c.days_left > 0).map(choreNote));
  const laterList = (t.no_date || []).slice(0, 4);
  // Trop de post-it : on garde les plus urgents, le reste est résumé
  const cap = (arr, n0) => { const n = document.body.classList.contains('kiosk') ? Math.min(n0, 6) : n0; return capN(arr, n); };
  const capN = (arr, n) => (arr.length > n ? [...arr.slice(0, n), h('a', { class: 'overflow', href: '#/taches' }, `+ ${arr.length - n} autre${arr.length - n > 1 ? "s" : ""}`)] : arr);

  // Coin des enfants : routine en images + étoiles
  const ICON = { dents: '🪥', habits: '👕', chaussures: '👟', petitdej: '🥣', toilettes: '🚽', mains: '🧼', cartable: '🎒', doudou: '🧸', bain: '🛁', pyjama: '🌙', histoire: '📖', lit: '🛏️', ranger: '🧺', manteau: '🧥' };
  const hour = new Date().getHours();
  const kids = (d.routines || []).map((k) => {
    // Le matin : routine « Matin » ; à partir de 15 h : « Soir »
    const r = k.routines.find((x) => /soir/i.test(x.name) === (hour >= 15)) || k.routines[0];
    if (!r) return null;
    const steps = r.steps.map((st) => {
      const b = h('button', { type: 'button', class: 'step' + (st.done ? ' done' : ''), 'aria-pressed': String(!!st.done), 'aria-label': st.label },
        h('span', { class: 'sico', 'aria-hidden': 'true' }, ICON[st.icon] || '⭐'), h('span', { class: 'slab' }, st.label));
      b.addEventListener('click', async () => {
        b.classList.toggle('done');
        try { await api.post(`/routines/${encodeURIComponent(r.id)}/steps/${encodeURIComponent(st.id)}/toggle`, {}); rerender(); }
        catch { b.classList.toggle('done'); toast('Impossible pour le moment.'); }
      });
      return b;
    });
    const g = k.goal;
    return h('section', { class: 'kid', 'data-c': k.color, 'aria-label': `Routine ${r.name} de ${k.child}` },
      h('h2', null, h('span', { class: 'kname' }, `${r.name} de ${k.child}`), h('span', { class: 'stars', title: 'Étoiles de la semaine' }, '★ ' + (k.stars_week || 0))),
      h('div', { class: 'steps' + (r.all_done ? ' all' : '') }, ...steps),
      r.all_done ? h('p', { class: 'bravo' }, 'Bravo ! Une étoile de plus ⭐') : null,
      g ? h('div', { class: 'goal' }, h('span', null, `${g.reached ? '🎉 Gagné : ' : 'Objectif : '}${g.label}`),
        h('span', { class: 'gbar' }, h('span', { class: 'gfill', 'data-w': String(Math.min(100, Math.round(100 * (g.progress || 0) / (g.target || 1)))) })),
        h('em', null, `${g.progress || 0}/${g.target}`)) : null);
  }).filter(Boolean);
  const notes = (d.messages || []).map((m) => h('figure', { class: 'mot', 'data-c': m.color },
    h('blockquote', null, m.text), h('figcaption', null, '— ' + (m.author || ''))));

  // Météo + tenue (en-tête) : icône, température, min/max, premier conseil
  const w = d.weather;
  const deg = (n) => (n == null ? '–' : `${n}°`);
  const weatherEl = w ? h('div', { class: 'wx', role: 'group', 'aria-label': `Météo : ${w.now.label}, ${deg(w.now.temp)}. ${(w.advice || []).join('. ')}`, title: [w.now.label, ...(w.advice || [])].join(' · ') },
    weatherIcon(w.now.icon_key),
    h('div', { class: 'wxt' },
      h('div', { class: 'wxl' }, h('span', { class: 'wxtemp' }, deg(w.now.temp)),
        h('span', { class: 'wxrange', title: 'Minimum / maximum du jour' }, `${deg(w.today.min)} / ${deg(w.today.max)}`)),
      h('div', { class: 'wxadv' }, (w.advice || [])[0] || w.now.label))) : null;

  // Colonne de droite : bloc-notes des courses + fiches
  const kiosk = document.body.classList.contains('kiosk');
  const low = d.stocks_low || [];
  const maxShop = kiosk ? (low.length ? 4 : 5) : 8; const maxLow = kiosk ? 2 : 3; // l'écran 1920×1080 ne défile jamais : listes plafonnées
    const lowLine = low.length ? h('p', { class: 'stocks-low', title: 'Stocks bas. « + » : déjà dans la liste de courses.' },
    h('span', { class: 'sl-title' }, 'Stocks bas'),
    ...low.slice(0, maxLow).map((x) => h('span', { class: 'slchip' + (x.in_shopping ? ' in' : '') + (x.level === 'vide' ? ' vide' : ''), 'aria-label': `${x.name}, ${x.level}${x.in_shopping ? ', déjà dans la liste' : ''}` }, x.in_shopping ? '+ ' : '', x.name)),
    low.length > maxLow ? h('span', { class: 'sl-more' }, `+ ${low.length - maxLow}`) : null) : null;
  const shopping = h('a', { class: 'notepad', href: '#/courses', 'aria-label': 'Liste de courses' },
    h('h2', null, 'Courses ', h('span', { class: 'tally' }, String((d.shopping || []).length))),
    (d.shopping || []).length ? h('ul', null, ...d.shopping.slice(0, maxShop).map((s) => h('li', null, s)), d.shopping.length > maxShop ? h('li', { class: 'more' }, `… et ${d.shopping.length - maxShop} autres`) : null)
      : h('p', null, 'Rien à acheter.'),
    lowLine);
  // Menu (Table & Panier) : titres seulement
  const mn = d.menu;
  const meal = (t) => (t ? h('span', { class: 'mt' }, t) : h('span', { class: 'mt none' }, 'pas encore prévu'));
  const menuCard = mn ? h('section', { class: 'index menu', 'aria-label': 'Menu' }, h('h2', null, '🍽️ Menu'),
    h('ul', null,
      h('li', null, h('em', null, 'Ce midi'), meal(mn.today?.d)),
      h('li', null, h('em', null, 'Ce soir'), meal(mn.today?.s)),
      h('li', null, h('em', null, 'Demain midi'), meal(mn.tomorrow?.d))),
    mn.link ? h('a', { class: 'mlink', href: mn.link, target: '_blank', rel: 'noopener noreferrer' }, 'Ouvrir Table & Panier ↗') : null) : null;
  const card = (cls, title, rows) => rows.length ? h('section', { class: 'index ' + cls }, h('h2', null, title), h('ul', null, ...rows)) : null;
  // À surveiller : maison/voiture + papiers, une seule fiche compacte
  const watch = card('house', '👀 À surveiller', [
    ...(d.maintenance || []).map((m) => h('li', { class: (m.days_left ?? inDays(m.next_due)) < 0 ? 'late' : '' }, h('span', null, '🏠 ' + m.title), h('em', null, whenLabel(m.days_left ?? inDays(m.next_due))))),
    ...(d.renewals || []).map((r) => h('li', null, h('span', null, '📎 ' + r.title), h('em', null, 'expire ' + dateFr(r.expires))))].slice(0, kiosk ? 3 : 5));
  const trips = card('trip', '✈️ Prochain départ', (d.trips || []).map((v) => h('li', null, h('span', null, v.title), h('em', null, whenLabel(inDays(v.start))))));
  const eur = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR', maximumFractionDigits: 2 });
  const bills = card('bills', '🧾 Factures', (d.bills || []).slice(0, kiosk ? 3 : 4).map((b) => h('li', { class: (b.days_left ?? inDays(b.due)) < 0 ? 'late' : '' },
    h('span', null, b.label, b.amount != null ? h('small', null, ' ' + eur.format(b.amount)) : null), h('em', null, whenLabel(b.days_left ?? inDays(b.due))))));
  const mail = d.decisions_count != null ? (d.decisions_count ? h('p', { class: 'envelope' }, h('strong', null, String(d.decisions_count)), ' décision(s) mail à prendre — sur le téléphone') : null)
    : d.mails_actionable ? h('p', { class: 'envelope' }, h('strong', null, String(d.mails_actionable)), ' mail(s) attendent une réponse — à traiter sur le téléphone') : null;

  // Sur l'iMac, la légende va dans l'en-tête (gain de place)
  const top = document.querySelector('.kiosk header.top');
  top?.querySelector('.legend')?.remove();
  top?.querySelector('.load')?.remove();
  top?.querySelector('.wx')?.remove();
  if (top && legend) top.insertBefore(legend, top.querySelector('.clock'));
  if (top && loadEl) top.insertBefore(loadEl, legend || top.querySelector('.clock'));
  if (top && weatherEl) top.insertBefore(weatherEl, loadEl || legend || top.querySelector('.clock'));
  el.append(
    ...(top ? [] : [h('header', { class: 'bhead' }, weatherEl, loadEl, legend)]),
    ...(d.warnings?.length ? [h('p', { class: 'chalk-warn' }, 'Certaines données sont indisponibles.')] : []),
    week,
    h('div', { class: 'bmain' },
      h('div', { class: 'zstack' }, zone('À faire maintenant', cap(nowNotes, 9), 'Rien d’urgent. Profitez !', 'z-now'), menuCard),
      h('div', { class: 'zstack' }, zone('Cette semaine', cap(weekNotes, 9), 'Semaine tranquille.', 'z-week'),
        laterList.length ? h('section', { class: 'zone z-later', 'aria-label': 'Quand on a le temps' }, h('h2', { class: 'chalk' }, 'Quand on a le temps'),
          h('ul', { class: 'chalk-list' }, ...laterList.map((x) => h('li', null, x.title, x.who ? magnet(x.who) : null)))) : null),
      h('div', { class: 'zkids' }, ...kids, notes.length ? h('section', { class: 'mots', 'aria-label': 'Mots entre parents' }, ...notes) : null, trips),
      h('aside', { class: 'side' }, shopping, bills, watch, mail)));

  // Couleurs : appliquées en JS (la CSP interdit les attributs style=)
  [el, legend, loadEl, weatherEl].filter(Boolean).forEach((root) => {
    root.querySelectorAll('[data-c]').forEach((n) => n.style.setProperty('--pc', n.dataset.c));
    root.querySelectorAll('[data-w]').forEach((n) => n.style.setProperty('--w', n.dataset.w + '%'));
  });
  el.querySelectorAll('[data-tilt]').forEach((n) => n.style.setProperty('--tilt', n.dataset.tilt));
}
