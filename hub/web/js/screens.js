import * as api from './api.js';
import { h, toast, card, empty, dateFr, dateTimeFr, timeFr, isLate, sheet } from './ui.js';

const li = (...k) => h('li', { class: 'row-item' }, ...k);
const list = (items, f, msg) => (items && items.length ? h('ul', { class: 'list' }, items.map(f)) : empty(msg));
const btn = (label, fn, cls = 'btn small') => h('button', { type: 'button', class: cls, onclick: fn }, label);
const field = (label, input) => h('label', { class: 'field' }, h('span', null, label), input);

export const SCREENS = {
  async today(el) {
    const t = await api.get('/today');
    const w = t.warnings?.length ? h('p', { class: 'warn' }, 'Certaines données sont indisponibles.') : null;
    el.append(h('p', { class: 'date' }, dateFr(t.date || new Date())), ...(w ? [w] : []),
      card('calendar', 'Agenda du jour', (t.events || []).length, list(t.events, (e) => li(h('span', { class: 'time' }, timeFr(e.start)), h('span', { class: 'grow' }, e.title)), 'Rien de prévu.')),
      card('tasks', 'Tâches dues', (t.tasks_due || []).length, list(t.tasks_due, (x) => li(h('span', { class: 'grow' }, x.title), h('span', { class: 'due' + (isLate(x.due) ? ' late' : '') }, dateFr(x.due))), 'Aucune tâche due.')),
      card('today', 'Rappels', (t.reminders || []).length, list(t.reminders, (x) => li(h('span', { class: 'grow' }, x.title || x), h('span', { class: 'due' }, dateTimeFr(x.due))), 'Aucun rappel.')),
      h('a', { class: 'card link', 'data-d': 'shopping', href: '#/courses' }, h('h2', null, 'Courses', h('span', { class: 'count' }, String(t.shopping_count ?? 0))), h('p', { class: 'muted' }, 'articles à acheter')));
    if (!['enfant', 'ecran'].includes(api.state.me?.role)) {
      el.append(
        h('a', { class: 'card link', 'data-d': 'mail', href: '#/mails' }, h('h2', null, 'Mails à traiter', h('span', { class: 'count' }, String(t.mails_actionable ?? 0))), h('p', { class: 'muted' }, 'réponses à préparer')),
        card('docs', 'Documents qui expirent', (t.expiring_docs || []).length, list(t.expiring_docs, (d) => li(h('span', { class: 'grow' }, d.title), h('span', { class: 'due' }, dateFr(d.expires))), 'Rien à renouveler.')),
        card('house', 'Entretiens maison', (t.maintenance_due || []).length, list(t.maintenance_due, (m) => li(h('span', { class: 'grow' }, m.title), h('span', { class: 'due' + (isLate(m.next_due) ? ' late' : '') }, dateFr(m.next_due))), 'Rien à faire.')));
    }
  },

  async courses(el, rerender) {
    const items = await api.get('/shopping');
    const inp = h('input', { type: 'text', id: 'new-item', placeholder: 'Ex. : du pain', enterkeyhint: 'done' });
    const add = async (e) => {
      e.preventDefault(); const v = inp.value.trim(); if (!v) return;
      const r = await api.post('/shopping', { items: [v] }); toast(r.queued ? 'Enregistré hors ligne.' : v + ' ajouté.'); rerender();
    };
    el.append(h('form', { class: 'addform', onsubmit: add }, field('Ajouter un article', inp), h('button', { class: 'btn', type: 'submit' }, 'Ajouter')));
    const open = items.filter((i) => !i.done), done = items.filter((i) => i.done);
    const row = (i) => {
      const id = 'sh' + i.id;
      const links = (i.links || []).map((l) => typeof l === 'string' ? { label: new URL(l, location.href).hostname.replace('www.', ''), url: l } : l);
      return h('li', { class: 'row-item col' }, h('div', { class: 'line' },
        h('input', { type: 'checkbox', id, checked: i.done, onchange: async () => { await api.post(`/shopping/${i.id}/done`, {}); rerender(); } }),
        h('label', { for: id, class: 'grow' + (i.done ? ' done' : '') }, i.title)),
        links.length ? h('div', { class: 'chips' }, links.map((l) => h('a', { class: 'chip', href: l.url, target: '_blank', rel: 'noopener noreferrer' }, l.label || l.name || 'Chercher'))) : null);
    };
    el.append(open.length ? h('ul', { class: 'list' }, open.map(row)) : empty('La liste est vide.'));
    if (done.length) el.append(h('h2', { class: 'sub' }, 'Déjà pris'), h('ul', { class: 'list' }, done.map(row)));
  },

  async taches(el, rerender) {
    const tasks = await api.get('/tasks');
    const t = h('input', { type: 'text', id: 'nt', placeholder: 'Ex. : nettoyer la gouttière' });
    const d = h('input', { type: 'date', id: 'nd' });
    el.append(h('form', { class: 'addform', onsubmit: async (e) => {
      e.preventDefault(); if (!t.value.trim()) return;
      const r = await api.post('/tasks', { title: t.value.trim(), ...(d.value ? { due: d.value } : {}) });
      toast(r.queued ? 'Enregistré hors ligne.' : 'Tâche ajoutée.'); rerender();
    } }, field('Nouvelle tâche', t), field('Pour le (facultatif)', d), h('button', { class: 'btn', type: 'submit' }, 'Ajouter')));
    const row = (x) => h('li', { class: 'row-item' },
      h('input', { type: 'checkbox', id: 't' + x.id, checked: x.done, onchange: async () => { await api.post(`/tasks/${x.id}/done`, {}); rerender(); } }),
      h('label', { for: 't' + x.id, class: 'grow' + (x.done ? ' done' : '') }, x.title),
      h('span', { class: 'due' + (!x.done && isLate(x.due) ? ' late' : '') }, dateFr(x.due)));
    const todo = tasks.filter((x) => !x.done);
    el.append(todo.length ? h('ul', { class: 'list' }, todo.map(row)) : empty('Aucune tâche. Bravo !'));
    const dn = tasks.filter((x) => x.done);
    if (dn.length) el.append(h('h2', { class: 'sub' }, 'Terminées'), h('ul', { class: 'list' }, dn.map(row)));
  },

  async agenda(el) {
    const ev = await api.get('/calendar?days=7');
    if (!ev.length) return el.append(empty('Rien de prévu cette semaine.'));
    const byDay = {};
    ev.forEach((e) => (byDay[String(e.start).slice(0, 10)] ||= []).push(e));
    Object.keys(byDay).sort().forEach((k) => el.append(card('calendar', dateFr(k), null, h('ul', { class: 'list' }, byDay[k].map((e) =>
      li(h('span', { class: 'time' }, String(e.start).includes('T') ? timeFr(e.start) : 'Jour'), h('span', { class: 'grow' }, e.title, e.location ? h('small', { class: 'muted block' }, e.location) : null)))))));
  },

  async mails(el) {
    const mails = await api.get('/mails');
    if (!mails.length) return el.append(empty('Aucun mail à traiter.'));
    mails.forEach((m) => {
      const out = h('div', { class: 'draft', hidden: true, 'aria-live': 'polite' });
      const b = btn('Préparer une réponse', async () => {
        b.disabled = true; b.textContent = 'Préparation…';
        try {
          const r = await api.post(`/mails/${encodeURIComponent(m.account)}/${encodeURIComponent(m.id)}/draft`, {}, { queue: false });
          out.hidden = false; out.replaceChildren(h('pre', null, r.draft), h('p', { class: 'ok' }, 'Enregistré dans vos brouillons. Rien n’est envoyé.'));
          b.textContent = 'Refaire la réponse';
        } catch (e) { if (e instanceof api.AuthError) throw e; toast('Impossible de préparer la réponse.'); b.textContent = 'Préparer une réponse'; }
        b.disabled = false;
      });
      el.append(card('mail', m.subject || '(sans objet)', null, h('p', { class: 'muted' }, `${m.from} · ${dateFr(m.date)}`), h('p', null, m.snippet), b, out));
    });
  },

  async documents(el, rerender) {
    const q = new URLSearchParams(location.hash.split('?')[1] || '').get('q') || '';
    const inp = h('input', { type: 'search', id: 'dq', value: q, placeholder: 'Rechercher un document' });
    el.append(h('form', { class: 'addform', role: 'search', onsubmit: (e) => { e.preventDefault(); location.hash = '#/documents' + (inp.value ? '?q=' + encodeURIComponent(inp.value) : ''); } },
      field('Rechercher', inp), h('button', { class: 'btn', type: 'submit' }, 'Chercher')));
    const row = (d) => h('li', { class: 'row-item col' }, h('div', { class: 'line' },
      h('a', { class: 'grow', href: d.url || '#', target: '_blank', rel: 'noopener noreferrer' }, d.title),
      d.sensitive ? h('span', { class: 'badge', title: 'Sensible — IA locale seulement' }, '🔒 Sensible') : null,
      d.expires ? h('span', { class: 'due' }, dateFr(d.expires)) : null),
      (d.tags || []).length ? h('div', { class: 'chips' }, d.tags.map((t) => h('span', { class: 'tag' }, t))) : null);
    if (q) { const r = await api.get('/documents?q=' + encodeURIComponent(q)); el.append(h('h2', { class: 'sub' }, 'Résultats'), list(r, row, 'Aucun document trouvé.')); return; }
    const exp = await api.get('/documents/expiring?days=60');
    el.append(h('h2', { class: 'sub' }, 'Bientôt périmés'), list(exp, row, 'Rien à renouveler.'));
    const all = await api.get('/documents?q='); el.append(h('h2', { class: 'sub' }, 'Tous les documents'), list(all, row, 'Aucun document.'));
  },

  async maison(el, rerender) {
    const [items, maint] = await Promise.all([api.get('/house/items'), api.get('/house/maintenance')]);
    el.append(h('h2', { class: 'sub' }, 'Entretiens'), list(maint, (m) => h('li', { class: 'row-item' },
      h('span', { class: 'grow' }, m.title, h('small', { class: 'muted block' }, `Tous les ${m.every_days} jours`)),
      h('span', { class: 'due' + (isLate(m.next_due) ? ' late' : '') }, dateFr(m.next_due)),
      btn('Fait', async () => { const r = await api.post(`/house/maintenance/${m.id}/done`, {}, { queue: false }).catch(() => null); toast(r ? 'Entretien noté.' : 'Échec, réessayez.'); rerender(); })), 'Aucun entretien.'),
      h('h2', { class: 'sub' }, 'Équipements'),
      list(items, (i) => h('li', { class: 'row-item col' }, h('strong', null, i.name), h('small', { class: 'muted' }, [i.room, i.brand, i.warranty_end ? 'garantie ' + dateFr(i.warranty_end) : ''].filter(Boolean).join(' · '))), 'Aucun équipement.'));
  },

  async voyages(el, rerender) {
    const trips = await api.get('/trips');
    if (!trips.length) return el.append(empty('Aucun voyage prévu.'));
    trips.forEach((t) => {
      const cl = t.checklist || [];
      el.append(card('travel', t.title, null, h('p', { class: 'muted' }, `${t.destination || ''} · ${dateFr(t.start)} → ${dateFr(t.end)}`),
        cl.length ? h('ul', { class: 'list' }, cl.map((c) => li(h('span', { class: 'grow' }, typeof c === 'string' ? c : c.title || c.label || c.text))))
          : btn('Générer la check-list', async () => { await api.post(`/trips/${t.id}/checklist`, {}, { queue: false }); rerender(); })));
    });
  },

  async stocks(el, rerender) {
    const items = await api.get('/stocks');
    const adult = !['enfant', 'ecran'].includes(api.state.me?.role);
    const CATS = ['Bébé', 'Pharmacie', 'Ménager', 'Épicerie'];
    const LEVELS = [['ok', 'OK'], ['bas', 'Bas'], ['vide', 'Vide']];
    const setLevel = async (it, level) => {
      if (it.level === level) return;
      try {
        const r = await api.post(`/stocks/${it.id}/level`, { level });
        toast(r.queued ? 'Enregistré hors ligne.' : r.added_to_shopping ? `${it.name} : ajouté aux courses.` : `${it.name} : ${level === 'ok' ? 'OK' : level}.`);
        rerender();
      } catch (e) { if (e instanceof api.AuthError) throw e; toast('Impossible de changer le niveau.'); }
    };
    const row = (it) => h('li', { class: 'stk', 'data-level': it.level },
      h('div', { class: 'stk-head' }, h('strong', { class: 'grow' }, it.name),
        adult ? h('button', { type: 'button', class: 'stk-del', 'aria-label': `Retirer ${it.name} des stocks`, onclick: async () => {
          if (!(await sheet('Retirer des stocks', `Retirer « ${it.name} » de la liste des stocks ?`, 'Retirer'))) return;
          try { await api.del(`/stocks/${it.id}`); toast('Retiré.'); rerender(); } catch { toast('Impossible de retirer.'); }
        } }, '✕') : null),
      h('div', { class: 'stk-lv', role: 'group', 'aria-label': `Niveau de ${it.name}` },
        LEVELS.map(([k, l]) => h('button', { type: 'button', class: 'lvl', 'data-k': k, 'aria-pressed': String(it.level === k), onclick: () => setLevel(it, k) }, l))));
    if (adult) {
      const name = h('input', { type: 'text', id: 'stk-name', placeholder: 'Ex. : Compotes', maxlength: 80, enterkeyhint: 'done' });
      const cat = h('select', { id: 'stk-cat' }, CATS.map((c) => h('option', { value: c }, c)));
      el.append(h('form', { class: 'addform', onsubmit: async (e) => {
        e.preventDefault(); const v = name.value.trim(); if (!v) return;
        try { await api.post('/stocks', { name: v, category: cat.value }, { queue: false }); toast(v + ' ajouté aux stocks.'); rerender(); }
        catch (er) { if (er instanceof api.AuthError) throw er; toast(er.status === 409 ? 'Déjà dans les stocks.' : 'Impossible d’ajouter.'); }
      } }, field('Nouvel article', name), field('Catégorie', cat), h('button', { class: 'btn', type: 'submit' }, 'Ajouter aux stocks')));
    }
    if (!items.length) return el.append(empty('Aucun article suivi.'));
    CATS.forEach((c) => {
      const rows = items.filter((i) => i.category === c);
      if (rows.length) el.append(h('h2', { class: 'sub' }, c), h('ul', { class: 'list stk-list' }, rows.map(row)));
    });
  },

  async reglages(el, rerender) {
    const pend = await api.pendingCount();
    const snap = api.state.stamp;
    const tok = h('input', { type: 'password', id: 'tok', value: api.getToken(), autocomplete: 'off' });
    el.append(h('p', { id: 'authmsg', class: 'warn', hidden: !sessionStorage.getItem('sb_auth_msg') }, 'Jeton refusé. Entrez-le à nouveau.'),
      card('docs', 'Connexion', null,
        h('p', { class: 'muted' }, `Serveur : ${location.origin}`), h('p', null, api.state.me ? `Connecté : ${api.state.me.name} (${api.state.me.role})` : 'Non connecté.'),
        h('form', { class: 'addform', onsubmit: (e) => { e.preventDefault(); api.setToken(tok.value); sessionStorage.removeItem('sb_auth_msg'); location.hash = '#/aujourdhui'; location.reload(); } },
          field('Jeton d’accès', tok), h('button', { class: 'btn', type: 'submit' }, 'Enregistrer')),
        btn('Se déconnecter', () => { api.logout(); location.hash = '#/reglages'; location.reload(); }, 'btn ghost')),
      card('today', 'Mode hors ligne', null,
        h('p', null, snap ? 'Dernières données : ' + dateTimeFr(new Date(snap).toISOString()) : 'Aucune donnée en cache pour l’instant.'),
        h('p', null, `Actions en attente : ${pend}`),
        btn('Mettre à jour le cache', async () => { await api.saveSnapshot(); toast('Cache mis à jour.'); rerender(); }, 'btn ghost')));
    sessionStorage.removeItem('sb_auth_msg');
  },
};

export const TITLES = { today: 'Aujourd’hui', courses: 'Courses', taches: 'Tâches', agenda: 'Agenda', mails: 'Mails', documents: 'Documents', maison: 'Maison', voyages: 'Voyages', stocks: 'Stocks', decisions: 'Décisions', factures: 'Factures', pro: 'Planning pro', reglages: 'Réglages', plus: 'Plus', tableau: 'Tableau de bord' };
