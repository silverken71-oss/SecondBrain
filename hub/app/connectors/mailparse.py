"""Pure parsing of incoming mails: headers, text (quotes/signature stripped), attachments metadata.

Nothing here touches the network. The text is capped for the AI and is NEVER stored."""
from __future__ import annotations

import html
import re
from email import message_from_bytes, policy
from email.utils import parseaddr, parsedate_to_datetime

from ..timeutil import to_iso

NOREPLY = re.compile(r"(no[-_.]?reply|donotreply|do-not-reply|newsletter|notification|mailer-daemon)", re.I)
ASKS = re.compile(
    r"(\?|merci de (?:me )?(?:confirmer|r[ée]pondre|indiquer)|pouvez-vous|pourriez-vous|peux-tu|"
    r"pourrais-tu|please (?:reply|confirm)|rsvp|urgent|afin de confirmer|dans l'attente de votre)",
    re.I,
)
MAX_AI_CHARS = 8000
MAX_PDF_BYTES = 10_000_000

_QUOTE_LINE = re.compile(
    r"^\s*(le .{5,150}a [ée]crit\s*:?|on .{5,150}wrote\s*:?|-{2,}\s*(original message|message d'origine|"
    r"message transf[ée]r[ée]|forwarded message).*|_{8,}|envoy[ée] de mon .*|sent from my .*|"
    r"obtenir outlook pour .*)\s*$", re.I)
_HEADER_BLOCK = re.compile(r"^\s*(de|from)\s*:", re.I)
_HEADER_NEXT = re.compile(r"^\s*(envoy[ée]|sent|date|objet|subject|[àa]|to)\s*:", re.I)


def strip_quoted(text: str, cap: int = MAX_AI_CHARS) -> str:
    """Drop quoted replies (> lines, 'Le ... a écrit :', 'De : / Envoyé :' blocks) and signatures."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    for i, line in enumerate(lines):
        if _QUOTE_LINE.match(line) or line.rstrip() in ("--", "-- "):
            break
        if _HEADER_BLOCK.match(line) and i + 1 < len(lines) and _HEADER_NEXT.match(lines[i + 1]):
            break
        if line.lstrip().startswith(">"):
            continue
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()[:cap]


def _html_to_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style).*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", markup)
    return html.unescape(re.sub(r"<[^>]+>", " ", markup))


def body_text(msg) -> str:
    try:
        part = msg.get_body(preferencelist=("plain",))
        if part is not None:
            return part.get_content()
        part = msg.get_body(preferencelist=("html",))
        if part is not None:
            return _html_to_text(part.get_content())
        if not msg.is_multipart():
            return msg.get_content()
    except Exception:  # truncated or malformed MIME
        pass
    return ""


def unsubscribe_url(header: str | None) -> str | None:
    for url in re.findall(r"<\s*(https?://[^>\s]+)\s*>", header or "", re.I):
        return url
    m = re.search(r"https?://[^\s,<>]+", header or "")
    return m.group(0) if m else None


def parse_incoming(raw: bytes, uid: int) -> dict:
    """Mail dict used by the classifier. `data` keeps PDF bytes in memory only (upload to Paperless)."""
    msg = message_from_bytes(raw, policy=policy.default)
    try:
        date = to_iso(parsedate_to_datetime(str(msg.get("Date"))))
    except Exception:
        date = None
    attachments: list[dict] = []
    data: dict[str, bytes] = {}
    ics: str | None = None
    for part in msg.walk():
        if part.is_multipart():
            continue
        ctype = part.get_content_type()
        name = part.get_filename()
        if ctype == "text/calendar" or (name or "").lower().endswith(".ics"):
            try:
                if ics is None:
                    ics = part.get_content() if ctype.startswith("text/") else \
                        (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
            except Exception:
                pass
        if not name and part.get_content_disposition() != "attachment":
            continue
        payload = part.get_payload(decode=True) or b""
        name = name or "piece-jointe"
        attachments.append({"filename": name, "content_type": ctype, "size": len(payload)})
        if (ctype == "application/pdf" or name.lower().endswith(".pdf")) and len(payload) <= MAX_PDF_BYTES:
            data[name] = payload
    sender = parseaddr(str(msg.get("From", "")))[1]
    text = strip_quoted(body_text(msg))
    list_unsub = str(msg.get("List-Unsubscribe", "") or "")
    return {
        "uid": int(uid), "from": str(msg.get("From", "")), "subject": str(msg.get("Subject", "") or "(sans objet)"),
        "date": date, "message_id": str(msg.get("Message-ID", "")), "references": str(msg.get("References", "")),
        "reply_to": str(msg.get("Reply-To", "") or msg.get("From", "")),
        "text": text, "attachments": attachments, "data": data, "ics": ics,
        "unsubscribe": unsubscribe_url(list_unsub),
        "bulk": bool(list_unsub or msg.get("List-Id")
                     or str(msg.get("Precedence", "")).lower() in {"bulk", "list", "junk"}),
        "noreply": bool(NOREPLY.search(sender)),
        "asks": bool(ASKS.search(str(msg.get("Subject", "")) + " " + text)),
    }
