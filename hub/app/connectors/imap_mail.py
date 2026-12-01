"""IMAP mailbox connector (SSL). Reads mails and saves drafts; NEVER sends anything."""
from __future__ import annotations

import base64
import imaplib
import logging
import re
import smtplib
import ssl
import time
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr, parsedate_to_datetime
from typing import Callable

from ..timeutil import to_iso
from .base import ConnectorError
from .mailparse import ASKS, NOREPLY, parse_incoming

log = logging.getLogger("secondbrain.imap")

_NOREPLY = NOREPLY
_ASKS = ASKS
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


LABEL_PREFIX = "SecondBrain"
LABELS = {"repondre": "À répondre", "tache": "Tâche", "facture": "Facture", "rdv": "Rendez-vous",
          "papier": "Papier", "info": "Info", "pub": "Pub"}
KEYWORDS = {k: f"{LABEL_PREFIX}_{k}" for k in LABELS}  # ASCII IMAP keywords (non-Gmail servers)
FIRST_BATCH = 30  # first run (or UIDVALIDITY change): only the latest messages


def imap_utf7(text: str) -> str:
    """Modified UTF-7 (RFC 3501 section 5.1.3) for non-ASCII mailbox / Gmail label names."""
    out, buf = [], ""

    def flush():
        nonlocal buf
        if buf:
            b64 = base64.b64encode(buf.encode("utf-16-be")).decode().rstrip("=").replace("/", ",")
            out.append("&" + b64 + "-")
            buf = ""

    for ch in text:
        if 0x20 <= ord(ch) <= 0x7E:
            flush()
            out.append("&-" if ch == "&" else ch)
        else:
            buf += ch
    flush()
    return "".join(out)


def detect_kind(cfg: dict) -> str:
    kind = str(cfg.get("kind", "")).lower()
    if kind in ("gmail", "outlook", "imap"):
        return kind
    host = str(cfg.get("host", "")).lower()
    return "gmail" if "gmail" in host else "outlook" if any(
        h in host for h in ("outlook", "office365", "hotmail")) else "imap"


def _default_smtp_host(imap_host: str) -> str:
    return re.sub(r"^imap", "smtp", imap_host) if imap_host.startswith("imap") else \
        imap_host.replace("outlook.office365.com", "smtp.office365.com")


def _default_smtp(host: str, port: int):
    if port == 465:
        return smtplib.SMTP_SSL(host, port, timeout=30, context=ssl.create_default_context())
    return smtplib.SMTP(host, port, timeout=30)


class ImapMailBox:
    def __init__(self, name: str, host: str, user: str, password: str | None = None,
                 oauth_token: str | None = None, port: int = 993, drafts_folder: str = "Drafts",
                 imap_factory: Callable[..., imaplib.IMAP4] = imaplib.IMAP4_SSL,
                 owner: str | None = None, kind: str = "imap", smtp_host: str | None = None,
                 smtp_port: int = 587, sent_folder: str = "Sent", smtp_factory: Callable | None = None):
        self.name = name
        self.owner, self.kind = owner, kind
        self._smtp_host = smtp_host or _default_smtp_host(host)
        self._smtp_port, self._sent = int(smtp_port), sent_folder
        self._smtp_factory = smtp_factory or _default_smtp
        self._host, self._port, self._user = host, port, user
        self._password, self._token = password, oauth_token
        self._drafts = drafts_folder
        self._factory = imap_factory

    @classmethod
    def from_config(cls, cfg: dict, **kw) -> "ImapMailBox":
        return cls(name=cfg["name"], host=cfg["host"], port=int(cfg.get("port", 993)), user=cfg["user"],
                   password=cfg.get("password"), oauth_token=cfg.get("oauth_token"),
                   drafts_folder=cfg.get("drafts_folder", "Drafts"), owner=cfg.get("owner"),
                   kind=detect_kind(cfg), smtp_host=cfg.get("smtp_host"),
                   smtp_port=int(cfg.get("smtp_port", 587)), sent_folder=cfg.get("sent_folder", "Sent"), **kw)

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
        return self.save_reply_draft(self.get(mail_id), body)

    # -- ingestion (read-only: BODY.PEEK keeps mails unread) ---------------------------
    def fetch_new(self, uidvalidity: int | None, last_uid: int | None) -> tuple[int | None, int, list[dict]]:
        """(uidvalidity, new last_uid, new messages). Reset (latest FIRST_BATCH) when UIDVALIDITY changed."""
        imap = self._connect()
        try:
            imap.select("INBOX", readonly=True)
            raw_uv = (imap.response("UIDVALIDITY")[1] or [None])[0]
            uv = int(raw_uv) if raw_uv else None
            reset = last_uid is None or uv != uidvalidity
            if reset:
                typ, data = imap.uid("SEARCH", None, "ALL")
            else:
                typ, data = imap.uid("SEARCH", None, "UID", f"{last_uid + 1}:*")
            uids = sorted(int(u) for u in (data[0] or b"").split()) if typ == "OK" and data else []
            if not reset:
                uids = [u for u in uids if u > (last_uid or 0)]
            else:
                uids = uids[-FIRST_BATCH:]
            out = []
            for uid in uids:
                try:
                    _meta, raw = self._fetch_raw(imap, str(uid), "(BODY.PEEK[])")
                    out.append(parse_incoming(raw, uid))
                except ConnectorError:
                    continue
            newest = max([u for u in uids] + [0 if reset else (last_uid or 0)])
            return uv, newest, out
        except imaplib.IMAP4.error as exc:
            raise ConnectorError(f"La boîte mail « {self.name} » a renvoyé une erreur.") from exc
        finally:
            self._close(imap)

    def apply_labels(self, items: list[tuple[int, str]]) -> int:
        """Label (never move, never delete): Gmail X-GM-LABELS, else IMAP keywords when the server
        accepts custom flags (PERMANENTFLAGS has \\*), else nothing. Returns the number labelled."""
        if not items:
            return 0
        imap = None
        done = 0
        try:
            imap = self._connect()
            imap.select("INBOX")
            if self.kind != "gmail":
                perm = b" ".join(d for d in (imap.response("PERMANENTFLAGS")[1] or []) if d)
                if b"\\*" not in perm:
                    return 0
            for uid, cat in items:
                if cat not in LABELS:
                    continue
                if self.kind == "gmail":
                    label = imap_utf7(f"{LABEL_PREFIX}/{LABELS[cat]}")
                    typ, _ = imap.uid("STORE", str(uid), "+X-GM-LABELS", f'("{label}")')
                else:
                    typ, _ = imap.uid("STORE", str(uid), "+FLAGS", f"({KEYWORDS[cat]})")
                done += typ == "OK"
        except (imaplib.IMAP4.error, ConnectorError, OSError) as exc:
            log.warning("IMAP %s: étiquetage ignoré (%s)", self.name, type(exc).__name__)
        finally:
            if imap is not None:
                self._close(imap)
        return done

    def save_reply_draft(self, orig: dict, body: str) -> str:
        draft = self.build_draft(orig, body)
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

    # -- sending (only called after an explicit confirmation by the owner) -------------
    def send_reply(self, orig: dict, body: str) -> dict:
        """SMTP send (STARTTLS 587 / SSL 465, XOAUTH2 when an oauth token is set), then copy to Sent
        by IMAP APPEND unless the server (Gmail) already does it."""
        msg = self.build_draft(orig, body)
        try:
            smtp = self._smtp_factory(self._smtp_host, self._smtp_port)
            try:
                if self._smtp_port != 465:
                    smtp.ehlo()
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                if self._token:
                    token = xoauth2_string(self._user, self._token).decode()
                    smtp.auth("XOAUTH2", lambda challenge=None: token, initial_response_ok=True)
                else:
                    smtp.login(self._user, self._password or "")
                smtp.send_message(msg)
            finally:
                try:
                    smtp.quit()
                except Exception:
                    pass
        except (smtplib.SMTPException, OSError) as exc:
            log.warning("SMTP %s: %s", self.name, type(exc).__name__)
            raise ConnectorError(f"L'envoi par la boîte « {self.name} » a échoué.") from exc
        copied = False
        if self.kind != "gmail":
            try:
                imap = self._connect()
                try:
                    folder = f'"{self._sent}"' if " " in self._sent else self._sent
                    typ, _ = imap.append(folder, r"(\Seen)", imaplib.Time2Internaldate(time.time()),
                                         msg.as_bytes())
                    copied = typ == "OK"
                finally:
                    self._close(imap)
            except (imaplib.IMAP4.error, ConnectorError) as exc:
                log.warning("IMAP %s: copie dans Envoyés impossible (%s)", self.name, type(exc).__name__)
        return {"message_id": str(msg["Message-ID"]), "sent_copy": copied}
