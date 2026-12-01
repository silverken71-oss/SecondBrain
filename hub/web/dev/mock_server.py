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
        R = {"/api/me": lambda: ME, "/api/today": today, "/api/sync": sync, "/api/calendar": events, "/api/mails": lambda: MAILS,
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
    def end_headers(s):
        s.send_header("Content-Security-Policy", "default-src 'self'"); s.send_header("Cache-Control", "no-cache"); super().end_headers()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}"); ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
