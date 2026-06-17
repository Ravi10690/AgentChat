"""Shared Gmail REST helpers — thin async httpx wrapper used by every tool module.

Centralizes auth headers, the base URL, MIME construction, payload parsing and
label name↔id resolution so the individual tool modules stay small.
"""

import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

from .auth import get_access_token

GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"
_TIMEOUT = 15


def _headers(json_body: bool = False) -> dict:
    h = {"Authorization": f"Bearer {get_access_token()}"}
    if json_body:
        h["Content-Type"] = "application/json"
    return h


# ── HTTP verbs ──────────────────────────────────────────────────────────────

async def api_get(path: str, params: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.get(f"{GMAIL_API}{path}", headers=_headers(), params=params)
        r.raise_for_status()
        return r.json()


async def api_post(path: str, json: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.post(f"{GMAIL_API}{path}", headers=_headers(json_body=True), json=json or {})
        r.raise_for_status()
        return r.json() if r.content else {}


async def api_delete(path: str) -> None:
    async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
        r = await c.delete(f"{GMAIL_API}{path}", headers=_headers())
        r.raise_for_status()


# ── Payload parsing ─────────────────────────────────────────────────────────

def header_map(msg: dict) -> dict:
    return {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}


def extract_body(payload: dict) -> str:
    """Recursively extract the plain-text body from a Gmail message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        if body := extract_body(part):
            return body
    return ""


def iter_attachments(payload: dict):
    """Yield (filename, attachment_id, mime_type, size) for every attachment part."""
    for part in payload.get("parts", []):
        body = part.get("body", {})
        if part.get("filename") and body.get("attachmentId"):
            yield part["filename"], body["attachmentId"], part.get("mimeType", ""), body.get("size", 0)
        yield from iter_attachments(part)


# ── MIME construction ───────────────────────────────────────────────────────

def build_raw(
    to: str,
    subject: str,
    body: str,
    cc: str = "",
    bcc: str = "",
    html: bool = False,
    extra_headers: dict | None = None,
) -> str:
    """Build a base64url-encoded RFC-2822 message for the Gmail send/draft API."""
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = cc
    if bcc:
        msg["Bcc"] = bcc
    for k, v in (extra_headers or {}).items():
        if v:
            msg[k] = v
    msg.attach(MIMEText(body, "html" if html else "plain"))
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


# ── Label resolution ──────────────────────────────────────────────────────────

async def _all_labels() -> list[dict]:
    return (await api_get("/labels")).get("labels", [])


async def resolve_label_ids(names: list[str], create: bool = False) -> list[str]:
    """Map human label names (or raw IDs) to Gmail label IDs.

    System label IDs (INBOX, UNREAD, STARRED, …) are accepted as-is. If `create`
    is True, unknown user labels are created on the fly.
    """
    labels = await _all_labels()
    by_name = {l["name"].lower(): l["id"] for l in labels}
    by_id = {l["id"] for l in labels}

    ids: list[str] = []
    for name in names:
        if name in by_id:                      # already an ID (e.g. "INBOX")
            ids.append(name)
        elif name.lower() in by_name:
            ids.append(by_name[name.lower()])
        elif create:
            created = await api_post("/labels", {"name": name})
            ids.append(created["id"])
        else:
            raise ValueError(f"Label not found: {name!r}. Use list_labels to see valid names.")
    return ids
