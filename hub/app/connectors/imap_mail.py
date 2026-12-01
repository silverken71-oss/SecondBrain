"""IMAP mailbox connector (SSL). Reads mails and saves drafts; NEVER sends anything."""
from __future__ import annotations

import imaplib
import logging
import re
import time
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr, parsedate_to_datetime
from typing import Callable

from ..timeutil import to_iso
from .base import ConnectorError

log = logging.getLogger("secondbrain.imap")

_NOREPLY = re.compile(r"(no[-_.]?reply|donotreply|do-not-reply|newsletter|notification|mailer-daemon)", re.I)
_ASKS = re.compile(
    r"(\?|merci de (?:me )?(?:confirmer|r[ée]pondre|indiquer)|pouvez-vous|pourriez-vous|peux-tu|"
    r"pourrais-tu|please (?:reply|confirm)|rsvp|urgent|afin de confirmer|dans l'attente de votre)",
    re.I,
)
PEEK_BYTES = 4000


def xoauth2_string(user: str, token: str) -> bytes:
    """SASL XOAUTH2 initial response."""
    return f"user={user}\x01auth=Bearer {token}\x01\x01".encode()


def needs_reply_heuristic(msg, text: str, flagged: bool) -> bool:
    """A mail needs a reply when a human seems to ask something, or when it is flagged."""
    sender = parseaddr(str(msg.get("From", "")))[1]
    if msg.get("List-Unsubscribe") or str(msg.get("Auto-Submitted", "no")).lower() != "no" \
            or str(msg.get("Precedence", "")).lower() in {"bulk", "list", "junk"}:
        return False
    if _NOREPLY.search(sender):
        return False
    if flagged:
        return True
    return bool(_ASKS.search(str(msg.get("Subject", "")) + " " + text))


def _text_of(msg) -> str:
    try:
        part = msg.get_body(preferencelist=("plain",))
        if part is not None:
            return part.get_content()
        if not msg.is_multipart():
            return msg.get_content()
    except Exception:  # truncated or malformed MIME
        pass
    return ""


def _collapse(s: str, n: int) -> str:
    return re.sub(r"\s+", " ", s).strip()[:n]


class ImapMailBox:
    def __init__(self, name: str, host: str, user: str, password: str | None = None,
                 oauth_token: str | None = None, port: int = 993, drafts_folder: str = "Drafts",
                 imap_factory: Callable[..., imaplib.IMAP4] = imaplib.IMAP4_SSL):
        self.name = name
        self._host, self._port, self._user = host, port, user
        self._password, self._token = password, oauth_token
        self._drafts = drafts_folder
        self._factory = imap_factory

    @classmethod
    def from_config(cls, cfg: dict, **kw) -> "ImapMailBox":
        return cls(name=cfg["name"], host=cfg["host"], port=int(cfg.get("port", 993)), user=cfg["user"],
                   password=cfg.get("password"), oauth_token=cfg.get("oauth_token"),
                   drafts_folder=cfg.get("drafts_folder", "Drafts"), **kw)

    def _connect(self):
        try:
            imap = self._factory(self._host, self._port)
            if self._token:
                imap.authenticate("XOAUTH2", lambda _challenge: xoauth2_string(self._user, self._token))
            else:
                imap.login(self._user, self._password or "")
            return imap
        except (imaplib.IMAP4.error, OSError) as exc:
            log.warning("IMAP %s: %s", self.name, type(exc).__name__)
            raise ConnectorError(f"La boîte mail « {self.name} » est injoignable.") from exc

    @staticmethod
    def _close(imap) -> None:
        try:
            imap.logout()
        except Exception:
            pass

    @staticmethod
    def _fetch_raw(imap, uid, what: str) -> tuple[bytes, bytes]:
        typ, data = imap.uid("FETCH", uid, what)
        if typ != "OK":
            raise ConnectorError("Message introuvable.")
        for item in data:
            if isinstance(item, tuple):
                return item[0], item[1]
        raise ConnectorError("Message introuvable.")

    def _summary(self, uid: str, meta: bytes, raw: bytes) -> dict:
        msg = message_from_bytes(raw, policy=policy.default)
        flagged = b"\\Flagged" in meta
        text = _text_of(msg)
        try:
            date = to_iso(parsedate_to_datetime(str(msg.get("Date"))))
        except Exception:
            date = None
        return {"id": uid, "account": self.name, "from": str(msg.get("From", "")),
                "subject": str(msg.get("Subject", "(sans objet)")), "date": date,
                "snippet": _collapse(text, 140),
                "needs_reply": needs_reply_heuristic(msg, text, flagged)}

    def list_actionable(self, n: int = 20) -> list[dict]:
        imap = self._connect()
        try:
            imap.select("INBOX", readonly=True)
            typ, data = imap.uid("SEARCH", None, "OR", "UNSEEN", "FLAGGED")
            if typ != "OK" or not data or not data[0]:
                return []
            uids = [u.decode() for u in data[0].split()][-n:][::-1]
            out = []
            for uid in uids:
                try:
                    meta, raw = self._fetch_raw(imap, uid, f"(FLAGS BODY.PEEK[]<0.{PEEK_BYTES}>)")
                    out.append(self._summary(uid, meta, raw))
                except ConnectorError:
                    continue
            return out
        except imaplib.IMAP4.error as exc:
            raise ConnectorError(f"La boîte mail « {self.name} » a renvoyé une erreur.") from exc
        finally:
            self._close(imap)

    def get(self, mail_id: str) -> dict:
        imap = self._connect()
        try:
            imap.select("INBOX", readonly=True)
            meta, raw = self._fetch_raw(imap, mail_id, "(FLAGS BODY.PEEK[])")
            msg = message_from_bytes(raw, policy=policy.default)
            d = self._summary(mail_id, meta, raw)
            d.update(body=_text_of(msg)[:8000], message_id=str(msg.get("Message-ID", "")),
                     references=str(msg.get("References", "")),
                     reply_to=str(msg.get("Reply-To", "") or msg.get("From", "")))
            return d
        except imaplib.IMAP4.error as exc:
            raise ConnectorError(f"La boîte mail « {self.name} » a renvoyé une erreur.") from exc
        finally:
            self._close(imap)

    def build_draft(self, orig: dict, body: str) -> EmailMessage:
        """Reply draft with threading headers. Pure function, no I/O."""
        m = EmailMessage()
        m["From"] = self._user
        m["To"] = orig.get("reply_to") or orig.get("from", "")
        subj = orig.get("subject", "")
        m["Subject"] = subj if subj.lower().startswith("re:") else f"Re: {subj}"
        if orig.get("message_id"):
            m["In-Reply-To"] = orig["message_id"]
            m["References"] = (orig.get("references", "") + " " + orig["message_id"]).strip()
        m["Date"] = formatdate(localtime=True)
        m["Message-ID"] = make_msgid()
        m.set_content(body)
        return m

    def save_draft(self, mail_id: str, body: str) -> str:
        """IMAP APPEND to the drafts folder with the \\Draft flag. Nothing is ever sent."""
        draft = self.build_draft(self.get(mail_id), body)
        imap = self._connect()
        try:
            folder = self._drafts
            if " " in folder and not folder.startswith('"'):
                folder = f'"{folder}"'
            typ, _ = imap.append(folder, r"(\Draft)", imaplib.Time2Internaldate(time.time()),
                                 draft.as_bytes())
            if typ != "OK":
                raise ConnectorError("Impossible d'enregistrer le brouillon dans la boîte mail.")
            return str(draft["Message-ID"])
        except imaplib.IMAP4.error as exc:
            raise ConnectorError("Impossible d'enregistrer le brouillon dans la boîte mail.") from exc
        finally:
            self._close(imap)
