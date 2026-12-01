#!/usr/bin/env python3
"""Serveur de test : sert hub/web et simule l'API du contrat 3.4. Usage: mock_server.py [port]"""
import json, sys, re, pathlib, datetime as dt
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = pathlib.Path(__file__).resolve().parent.parent
TODAY = dt.date.today()
d = lambda n: (TODAY + dt.timedelta(days=n)).isoformat()
S = {
    "tasks": [{"id": 1, "title": "Nettoyer la gouttière", "due": d(-1), "done": False, "list": "Tâches"},
              {"id": 2, "title": "Appeler le garage", "due": d(2), "done": False, "list": "Tâches"}],
    "shopping": [{"id": 1, "title": "Lait", "done": False, "links": [{"label": "Carrefour", "url": "https://www.carrefour.fr/s?q=lait"}, {"label": "Leclerc", "url": "https://www.e.leclerc/recherche?q=lait"}]},
                 {"id": 2, "title": "Œufs", "done": True, "links": []}],
    "maint": [{"id": 1, "item_id": 1, "title": "Détartrer la chaudière", "every_days": 365, "last_done": d(-300), "next_due": d(-2)}],
    "trips": [{"id": 1, "title": "Vacances en Bretagne", "start": d(30), "end": d(37), "destination": "Quiberon", "bookings": [], "checklist": []}],
}
def events(): return [{"id": "e1", "title": "Dentiste", "start": d(0) + "T14:30:00", "end": d(0) + "T15:00:00", "calendar": "Famille", "location": "Cabinet Dupont"},
                      {"id": "e2", "title": "Réunion parents", "start": d(2) + "T18:00:00", "end": d(2) + "T19:00:00", "calendar": "École", "location": ""}]
MAILS = [{"id": "m1", "account": "perso", "from": "garage@example.org", "subject": "Devis révision", "date": d(-1), "snippet": "Voici le devis demandé…", "needs_reply": True}]
DOCS = [{"id": 1, "title": "Passeport Léa", "tags": ["identité"], "created": d(-900), "url": "/docs/1", "sensitive": True, "expires": d(20)},
        {"id": 2, "title": "Facture chaudière", "tags": ["maison"], "created": d(-100), "url": "/docs/2", "sensitive": False}]
ITEMS = [{"id": 1, "name": "Chaudière", "room": "Cave", "brand": "Saunier", "purchase_date": d(-800), "warranty_end": d(100), "notes": ""}]
def today(): return {"date": d(0), "events": events()[:1], "tasks_due": S["tasks"][:1], "reminders": [{"title": "Payer la taxe foncière", "due": d(5)}],
    "shopping_count": sum(not i["done"] for i in S["shopping"]), "mails_actionable": 1, "expiring_docs": DOCS[:1], "maintenance_due": S["maint"], "warnings": []}
def sync(): return {"today": today(), "tasks": S["tasks"], "shopping": S["shopping"], "calendar": events(), "mails": MAILS, "documents": DOCS,
    "expiring_docs": DOCS[:1], "house_items": ITEMS, "house_maintenance": S["maint"], "trips": S["trips"], "me": ME}
ME = {"name": "Test", "role": "adulte"}
def dec(i, cat, frm, subj, summ, prop, sens=False): return {"id": i, "account": "gmail", "owner": "Test", "from": frm, "subject": subj, "date": d(0) + "T09:12:00+01:00", "category": cat, "summary": summ, "proposal": prop, "sensitive": sens, "provider": "mock", "status": "pending"}
DEC = [dec(1, "repondre", "Mme Martin <martin@example.fr>", "Réunion de jeudi", "Demande de confirmation pour la réunion de jeudi.", {"draft": "Bonjour,\n\nJe confirme ma présence jeudi.\n\nCordialement"}),
       dec(2, "facture", "EDF <noreply@edf.example>", "Votre facture d'électricité", "Facture de 84,20 € à régler.", {"label": "Électricité", "amount": 84.2, "due": d(3), "attachment": "facture.pdf"}),
       dec(3, "rdv", "Cabinet Dupont <rdv@dupont.example>", "Rendez-vous dentiste", "Rendez-vous proposé jeudi 14h30.", {"title": "Dentiste", "start": d(3) + "T14:30:00", "end": d(3) + "T15:00:00", "location": "Cabinet Dupont"}, True),
       dec(4, "tache", "École <ecole@example.fr>", "Autorisation de sortie", "À signer avant vendredi.", {"title": "Signer l'autorisation de sortie", "due": d(4), "who": "Test"}),
       dec(5, "papier", "CAF <caf@example.fr>", "Attestation", "Attestation reçue en pièce jointe.", {"attachment": "attestation.pdf", "tags": ["à vérifier", "caf"]}),
       dec(6, "info", "Mairie <mairie@example.fr>", "Collecte des déchets", "Horaires de collecte modifiés.", {}),
       dec(7, "pub", "Boutique <promo@shop.example>", "-30 % ce week-end", "Promotion.", {"unsubscribe": "https://shop.example/unsub"})]
BILLS = [{"id": 1, "label": "Électricité", "amount": 84.2, "due": d(3), "recurrence": "monthly", "paid": False, "source": "mail", "days_left": 3},
         {"id": 2, "label": "Assurance habitation", "amount": 412.0, "due": d(-2), "recurrence": "yearly", "paid": False, "source": "manuel", "days_left": -2}]
PATTERN = {"Test": [{"weekday": 0, "start": "08:00", "end": "19:00", "label": "Consultations"}]}
CONFLICTS = [{"date": d(2), "member": "Test", "kind": "depose", "detail": "Dépose Léa 08:00 · consultations 08:00-19:00"}]
SENT = []
FAMILY = [{"name": "Test", "color": "#F2A65A", "initial": "T"}, {"name": "Julie", "color": "#7FB7E6", "initial": "J"}]
STOCKS = [{"id": 1, "name": "Couches taille 5", "category": "Bébé", "level": "bas", "auto_add": True},
          {"id": 2, "name": "Lait de croissance", "category": "Bébé", "level": "ok", "auto_add": True},
          {"id": 3, "name": "Doliprane enfant", "category": "Pharmacie", "level": "ok", "auto_add": True}]
WEATHER = {"now": {"temp": 4, "code": 61, "label": "Pluie faible", "icon_key": "pluie"}, "today": {"min": 2, "max": 7, "rain_max": 70},
           "tomorrow": {"min": 1, "max": 6, "rain_max": 20}, "advice": ["Parapluie (pluie vers 16 h)"], "hourly_next": [{"hour": 11, "temp": 5, "rain": 30}]}
MENU = {"today": {"d": "Gratin de courgettes", "s": "Soupe de potiron"}, "tomorrow": {"d": "Poulet rôti", "s": None}, "link": "https://tp.example"}
def stocks_low(): return [{**x, "in_shopping": False} for x in STOCKS if x["level"] != "ok"]
def dashboard(): return {"weather": WEATHER, "menu": MENU, "stocks_low": stocks_low(), "date": d(0), "family": FAMILY, "events": events(), "tasks": {"late": S["tasks"][:1], "today": [], "week": S["tasks"][1:], "no_date": []}, "reminders": [], "chores": [], "routines": [], "messages": [],
    "shopping": [i["title"] for i in S["shopping"] if not i["done"]], "maintenance": S["maint"], "renewals": DOCS[:1], "trips": S["trips"], "load": [], "warnings": [],
    "mails_actionable": 1, "decisions_count": len(DEC), "bills": [b for b in BILLS if not b["paid"]], "conflicts": CONFLICTS}

class H(SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(s, *a): pass
    def send_json(s, o, code=200):
        b = json.dumps(o).encode(); s.send_response(code); s.send_header("Content-Type", "application/json"); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
    def api(s, method):
        p = s.path.split("?")[0]; q = s.path.partition("?")[2]
        if p == "/api/health": return s.send_json({"status": "ok", "demo": True, "version": "mock"})
        if s.headers.get("Authorization") != "Bearer demo": return s.send_json({"detail": "unauthorized"}, 401)
        n = int(s.headers.get("Content-Length") or 0); body = json.loads(s.rfile.read(n) or b"{}") if n else {}
        R = {"/api/dashboard": dashboard, "/api/childcare": lambda: [{"date": d(2), "child": "Léa", "drop_by": "Test", "pick_by": "Julie", "place": "Crèche", "exception": False}],
             "/api/family": lambda: FAMILY, "/api/decisions": lambda: [x for x in DEC if x["status"] == "pending"], "/api/bills": lambda: [b for b in BILLS if not b["paid"]],
             "/api/pro/pattern": lambda: PATTERN, "/api/conflicts": lambda: CONFLICTS,
             "/api/pro/exceptions": lambda: [{"member": "Paul", "date": "2026-12-08", "start": "08:00", "end": "20:00", "label": "Garde", "off": False}],
             "/api/stats/mail": lambda: {"received": 140, "auto_sorted": 131, "decisions": 22, "done": 18, "sent": 9, "ignored": 4, "by_category": {"pub": 61, "info": 40}, "est_minutes_saved": 95},
             "/api/me": lambda: ME, "/api/stocks": lambda: STOCKS, "/api/today": today, "/api/sync": sync, "/api/calendar": events, "/api/mails": lambda: MAILS,
             "/api/documents/expiring": lambda: DOCS[:1], "/api/house/items": lambda: ITEMS, "/api/house/maintenance": lambda: S["maint"]}
        if method == "GET":
            if p in R: return s.send_json(R[p]())
            if p == "/api/tasks": return s.send_json(S["tasks"])
            if p == "/api/shopping": return s.send_json(S["shopping"])
            if p == "/api/documents":
                t = re.search(r"q=([^&]*)", q); t = (t.group(1) if t else "").lower()
                return s.send_json([x for x in DOCS if t in x["title"].lower()])
            if p == "/api/trips": return s.send_json(S["trips"])
        else:
            m = re.fullmatch(r"/api/decisions/(\d+)/(accept|send|regenerate|ignore)", p)
            if m:
                x = next((y for y in DEC if y["id"] == int(m[1])), None)
                if not x: return s.send_json({"detail": "not found"}, 404)
                if m[2] == "send":
                    if body.get("confirm") is not True: return s.send_json({"detail": "confirm required"}, 400)
                    SENT.append(body)
                if m[2] == "regenerate": x["proposal"] = {"draft": "Bonjour,\n\n(Version refaite : " + body.get("instructions", "") + ")\n\nCordialement"}; return s.send_json(x)
                if m[2] != "regenerate": x["status"] = {"accept": "done", "send": "sent", "ignore": "ignored"}[m[2]]
                return s.send_json({**x, "result": {"ok": True}})
            if p == "/api/decisions/refresh": return s.send_json({"new": 0})
            if p == "/api/bills": b = {"id": len(BILLS) + 1, "label": body.get("label"), "amount": body.get("amount"), "due": body.get("due"), "recurrence": body.get("recurrence"), "paid": False, "source": "manuel", "days_left": 5}; BILLS.append(b); return s.send_json(b)
            m = re.fullmatch(r"/api/bills/(\d+)/paid", p)
            if m:
                for b in BILLS:
                    if b["id"] == int(m[1]): b["paid"] = True
                return s.send_json({"ok": True})
            if p == "/api/pro/exception": return s.send_json(body)
            if p == "/api/stocks":
                x = {"id": len(STOCKS) + 1, "name": body.get("name"), "category": body.get("category"), "level": "ok", "auto_add": True}; STOCKS.append(x); return s.send_json(x)
            m = re.fullmatch(r"/api/stocks/(\d+)/level", p)
            if m:
                x = next((y for y in STOCKS if y["id"] == int(m[1])), None)
                if not x: return s.send_json({"detail": "not found"}, 404)
                x["level"] = body.get("level"); add = x["level"] != "ok" and x["name"] not in [i["title"] for i in S["shopping"]]
                if add: S["shopping"].append({"id": len(S["shopping"]) + 1, "title": x["name"], "done": False, "links": []})
                return s.send_json({**x, "added_to_shopping": add})
            if p == "/api/tasks": t = {"id": len(S["tasks"]) + 1, "title": body.get("title", ""), "due": body.get("due"), "done": False, "list": "Tâches"}; S["tasks"].append(t); return s.send_json(t)
            m = re.fullmatch(r"/api/(tasks|shopping)/(\d+)/done", p)
            if m:
                for x in S[m[1]]:
                    if x["id"] == int(m[2]): x["done"] = not x["done"] if m[1] == "shopping" else True
                return s.send_json(S[m[1]])
            if p == "/api/shopping":
                for t in body.get("items", []): S["shopping"].append({"id": len(S["shopping"]) + 1, "title": t, "done": False, "links": []})
                return s.send_json(S["shopping"])
            if re.fullmatch(r"/api/mails/[^/]+/[^/]+/draft", p): return s.send_json({"draft": "Bonjour,\n\nMerci pour le devis, je valide.\n\nCordialement", "provider": "mock", "saved": True})
            m = re.fullmatch(r"/api/house/maintenance/(\d+)/done", p)
            if m: S["maint"][0]["next_due"] = d(365); return s.send_json(S["maint"][0])
            m = re.fullmatch(r"/api/trips/(\d+)/checklist", p)
            if m: S["trips"][0]["checklist"] = ["Passeports", "Carte vitale", "Couper l'eau", "Valises"]; return s.send_json(S["trips"][0])
            if p == "/api/commands":
                txt = body.get("text", ""); low = txt.lower()
                if "courses" in low:
                    item = re.sub(r"^ajoute\s+(du|de la|des|de)?\s*|\s+aux courses.*$", "", low).strip()
                    if not body.get("dry_run", True) or True: S["shopping"].append({"id": len(S["shopping"]) + 1, "title": item, "done": False, "links": []})
                    return s.send_json({"intent": "courses.ajouter", "params": {"items": [item]}, "preview": f"Ajouter « {item} » aux courses", "executed": True, "result": {}})
                if "rappelle" in low or "tâche" in low:
                    run = not body.get("dry_run", True)
                    return s.send_json({"intent": "rappel.creer", "params": {}, "preview": "Créer un rappel : " + txt, "executed": run})
                return s.send_json({"intent": "inconnu", "params": {}, "preview": "Je n'ai pas compris.", "executed": False})
        s.send_json({"detail": "not found"}, 404)
    def do_GET(s): s.api("GET") if s.path.startswith("/api/") else super().do_GET()
    def do_POST(s): s.api("POST")
    def do_PUT(s):
        if s.path.split("?")[0] == "/api/pro/pattern":
            n = int(s.headers.get("Content-Length") or 0); PATTERN.clear(); PATTERN.update(json.loads(s.rfile.read(n) or b"{}")); return s.send_json(PATTERN)
        s.send_json({"detail": "not found"}, 404)
    def do_DELETE(s): s.send_json({"ok": True})
    def end_headers(s):
        s.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"); s.send_header("Cache-Control", "no-cache"); super().end_headers()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}"); ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
