"""Shopping search links (no scraping, links only)."""
from __future__ import annotations

from urllib.parse import quote_plus


def shopping_links(item: str) -> list[dict]:
    q = quote_plus(item)
    return [
        {"label": "Google Shopping", "url": f"https://www.google.com/search?tbm=shop&q={q}"},
        {"label": "Drive (recherche)", "url": f"https://www.google.com/search?q=drive+courses+{q}"},
        {"label": "Carrefour", "url": f"https://www.carrefour.fr/s?q={q}"},
        {"label": "E.Leclerc", "url": f"https://www.e.leclerc/recherche?q={q}"},
    ]
