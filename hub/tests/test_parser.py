from datetime import datetime

import pytest

from app.commands.parser import extract_when, normalize, parse_command
from app.timeutil import TZ

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=TZ)  # Tuesday 1 December 2026


def p(text, now=NOW):
    return parse_command(text, now)


@pytest.mark.parametrize("text,items", [
    ("Ajoute du lait et des œufs aux courses", ["Lait", "Œufs"]),
    ("ajoute du pain à la liste de courses", ["Pain"]),
    ("Ajoute des pommes, du beurre et du fromage au courses", ["Pommes", "Beurre", "Fromage"]),
    ("Mets de la lessive dans la liste de courses", ["Lessive"]),
    ("Peux-tu ajouter des pâtes et du riz aux courses", ["Pâtes", "Riz"]),
    ("Rajoute l'huile d'olive à la liste des courses", ["Huile d'olive"]),
    ("courses : lait, café, sucre", ["Lait", "Café", "Sucre"]),
    ("Acheter du pain et des yaourts", ["Pain", "Yaourts"]),
    ("AJOUTE DES POMMES DE TERRE AUX COURSES", ["POMMES DE TERRE"]),
])
def test_courses(text, items):
    r = p(text)
    assert r.intent == "courses.ajouter"
    assert r.params["items"] == items


def test_rappel_absolute_date():
    r = p("Rappelle-moi de payer la taxe foncière le 15 octobre")
    assert r.intent == "rappel.creer"
    assert r.params["title"] == "Payer la taxe foncière"
    assert r.params["due"] == "2027-10-15"  # already past this year -> next year


def test_rappel_demain_9h():
    r = p("Rappelle-moi demain à 9h d'appeler le garage")
    assert r.intent == "rappel.creer"
    assert r.params["title"] == "Appeler le garage"
    assert r.params["due"].startswith("2026-12-02T09:00:00")


@pytest.mark.parametrize("text,due_prefix,title", [
    ("Rappelle-moi aujourd'hui à 15h30 de sortir le pain", "2026-12-01T15:30", "Sortir le pain"),
    ("Rappelle-moi après-demain de relever le courrier", "2026-12-03", "Relever le courrier"),
    ("Rappelle-moi apres demain d'écrire à Paul", "2026-12-03", "Écrire à Paul"),
    ("Rappelle-moi dans 3 jours de vacciner le chat", "2026-12-04", "Vacciner le chat"),
    ("Rappelle-moi dans 2 semaines de changer les piles", "2026-12-15", "Changer les piles"),
    ("Rappelle-moi dans une semaine de rappeler Marie", "2026-12-08", "Rappeler Marie"),
    ("Rappelle-moi lundi à 9h30 d'appeler le médecin", "2026-12-07T09:30", "Appeler le médecin"),
    ("Rappelle-moi mardi de payer la cantine", "2026-12-08", "Payer la cantine"),  # same weekday -> +7
    ("Rappelle-moi le 15/12 de payer l'assurance", "2026-12-15", "Payer l'assurance"),
    ("Rappelle-moi le 1er février d'appeler la banque", "2027-02-01", "Appeler la banque"),
    ("Rappelle-moi le 3 mars 2028 de renouveler le passeport", "2028-03-03", "Renouveler le passeport"),
    ("Rappelle-moi le 20 décembre à 18h de réserver", "2026-12-20T18:00", "Réserver"),
    ("Rappelle-moi à 9h d'envoyer le dossier", "2026-12-02T09:00", "Envoyer le dossier"),  # 9h < 10h -> tomorrow
    ("Rappelle-moi à 17h d'envoyer le dossier", "2026-12-01T17:00", "Envoyer le dossier"),
    ("Rappelle-moi samedi prochain d'acheter un cadeau", "2026-12-05", "Acheter un cadeau"),
    ("Rappelle-moi à midi demain de déjeuner", "2026-12-02T12:00", "Déjeuner"),
    ("Rappelle-moi demain à 9:15 de téléphoner", "2026-12-02T09:15", "Téléphoner"),
])
def test_rappel_dates(text, due_prefix, title):
    r = p(text)
    assert r.intent == "rappel.creer", r
    assert r.params["due"].startswith(due_prefix)
    assert r.params["title"] == title


def test_rappel_without_date():
    r = p("Rappelle-moi d'appeler le plombier")
    assert r.intent == "rappel.creer" and r.params["due"] is None


def test_tache_prefix():
    r = p("Tâche : nettoyer la gouttière")
    assert r.intent == "tache.creer" and r.params["title"] == "Nettoyer la gouttière"


def test_tache_il_faut_with_date():
    r = p("Il faut réparer le portail avant vendredi")
    assert r.intent == "tache.creer"
    assert r.params["title"] == "Réparer le portail"
    assert r.params["due"] == "2026-12-04"


def test_tache_ajoute_une_tache():
    r = p("Ajoute une tâche: ranger le garage")
    assert r.intent == "tache.creer" and r.params["title"] == "Ranger le garage"


def test_note_sensitive_code():
    r = p("Note : code portail 1234")
    assert r.intent == "note.creer"
    assert r.params["text"] == "code portail 1234"
    assert r.params["sensitive"] is True


def test_note_normal():
    r = p("Note : idée cadeau pour mamie, un livre")
    assert r.intent == "note.creer" and r.params["sensitive"] is False


def test_note_sensitive_iban():
    r = p("Note : FR76 3000 6000 0112 3456 7890 189")
    assert r.params["sensitive"] is True


@pytest.mark.parametrize("text", ["", "   ", "Bonjour", "Quelle heure est-il ?", "Ajoute"])
def test_unknown(text):
    r = p(text)
    assert r.intent == "inconnu" and r.params == {}


def test_normalize_keeps_length():
    s = "Œufs à l’été Ça"
    assert len(normalize(s)) == len(s)
    assert normalize(s) == "oufs a l'ete ca"


def test_invalid_date_ignored():
    r = p("Rappelle-moi le 31 février de payer")
    assert r.intent == "rappel.creer" and r.params["due"] is None


def test_extract_when_removes_phrase():
    d, t, rest = extract_when("appeler le garage demain à 9h", NOW)
    assert str(d) == "2026-12-02" and t.hour == 9 and rest == "appeler le garage"


def test_default_now_works():
    assert parse_command("Ajoute du lait aux courses").intent == "courses.ajouter"
