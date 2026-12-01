"""Bearer-token authentication and role checks."""
from __future__ import annotations

import hmac
from dataclasses import dataclass

from fastapi import HTTPException, Request

# "ecran" = shared kiosk screen (iMac): same rights as a child, no mails/documents.
RANK = {"ecran": 0, "enfant": 0, "adulte": 1, "admin": 2}
LIMITED_ROLES = ("enfant", "ecran")


@dataclass(frozen=True)
class Principal:
    name: str
    role: str

    @property
    def is_child(self) -> bool:
        return self.role in LIMITED_ROLES


def authenticate(request: Request) -> Principal:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "Authentification requise : jeton manquant.",
                            headers={"WWW-Authenticate": "Bearer"})
    token = token.strip()
    users = request.app.state.ctx.settings.users
    found = None
    for known, ident in users.items():  # constant-time comparison on every candidate
        if hmac.compare_digest(known.encode(), token.encode()):
            found = ident
    if not found:
        raise HTTPException(401, "Jeton invalide.", headers={"WWW-Authenticate": "Bearer"})
    return Principal(*found)


def require(min_role: str):
    """FastAPI dependency factory: user must have at least `min_role`."""
    def dep(request: Request) -> Principal:
        user = authenticate(request)
        if RANK[user.role] < RANK[min_role]:
            raise HTTPException(403, "Accès refusé : vos droits ne permettent pas cette action.")
        return user
    return dep
