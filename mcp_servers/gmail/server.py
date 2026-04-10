"""Gmail MCP server — exposes Gmail tools via MCP stdio protocol using FastMCP."""

import asyncio
import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx
from mcp.server.fastmcp import FastMCP

from .auth import get_access_token

GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"

mcp = FastMCP("gmail", instructions="Read, search, and send Gmail emails")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _headers() -> dict:
    return {"Authorization": f"Bearer {get_access_token()}"}


def _extract_body(payload: dict) -> str:
    """Recursively extract plain-text body from a Gmail message payload."""
    mime = payload.get("mimeType", "")
    if mime == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        result = _extract_body(part)
        if result:
            return result
    return ""


def _header_map(msg: dict) -> dict:
    return {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def list_emails(max_results: int = 10, label_ids: str = "INBOX") -> str:
    """
    List emails from a Gmail label. Returns subject, sender, date, and message ID for each.

    Args:
        max_results: Number of emails to return (1–50). Default 10.
        label_ids:   Gmail label to read (e.g. INBOX, SENT, STARRED, UNREAD). Default INBOX.
    """
    max_results = max(1, min(50, max_results))
    headers = _headers()

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GMAIL_API}/messages",
            headers=headers,
            params={"maxResults": max_results, "labelIds": label_ids},
        )
        resp.raise_for_status()
        message_stubs = resp.json().get("messages", [])

    if not message_stubs:
        return f"No emails in {label_ids}."

    async def fetch_meta(msg_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(
                f"{GMAIL_API}/messages/{msg_id}",
                headers=_headers(),
                params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]},
            )
            r.raise_for_status()
            return r.json()

    metas = await asyncio.gather(*[fetch_meta(m["id"]) for m in message_stubs])

    lines = []
    for stub, meta in zip(message_stubs, metas):
        h = _header_map(meta)
        lines.append(
            f"ID: {stub['id']}\n"
            f"From: {h.get('From', 'unknown')}\n"
            f"Subject: {h.get('Subject', '(no subject)')}\n"
            f"Date: {h.get('Date', '')}"
        )

    return "\n\n---\n\n".join(lines)


@mcp.tool()
async def get_email(message_id: str) -> str:
    """
    Get the full content of a Gmail message.

    Args:
        message_id: The Gmail message ID (from list_emails or search_emails).
    """
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GMAIL_API}/messages/{message_id}",
            headers=_headers(),
            params={"format": "full"},
        )
        resp.raise_for_status()
        msg = resp.json()

    h = _header_map(msg)
    body = _extract_body(msg.get("payload", {}))

    return (
        f"From: {h.get('From', 'unknown')}\n"
        f"To: {h.get('To', '')}\n"
        f"CC: {h.get('Cc', '')}\n"
        f"Subject: {h.get('Subject', '(no subject)')}\n"
        f"Date: {h.get('Date', '')}\n"
        f"\n{body or '(no plain-text body)'}"
    )


@mcp.tool()
async def search_emails(query: str, max_results: int = 10) -> str:
    """
    Search Gmail using Gmail's search syntax.

    Args:
        query:       Gmail search string (e.g. 'from:alice@example.com', 'subject:invoice', 'is:unread after:2024/01/01').
        max_results: Maximum results to return (1–50). Default 10.
    """
    max_results = max(1, min(50, max_results))
    headers = _headers()

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GMAIL_API}/messages",
            headers=headers,
            params={"q": query, "maxResults": max_results},
        )
        resp.raise_for_status()
        stubs = resp.json().get("messages", [])

    if not stubs:
        return f"No emails matched: {query!r}"

    async def fetch_meta(msg_id: str) -> dict:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(
                f"{GMAIL_API}/messages/{msg_id}",
                headers=_headers(),
                params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]},
            )
            r.raise_for_status()
            return r.json()

    metas = await asyncio.gather(*[fetch_meta(m["id"]) for m in stubs])

    lines = []
    for stub, meta in zip(stubs, metas):
        h = _header_map(meta)
        lines.append(
            f"ID: {stub['id']}\n"
            f"From: {h.get('From', 'unknown')}\n"
            f"Subject: {h.get('Subject', '(no subject)')}\n"
            f"Date: {h.get('Date', '')}"
        )

    return "\n\n---\n\n".join(lines)


@mcp.tool()
async def send_email(to: str, subject: str, body: str, cc: str = "") -> str:
    """
    Send an email from the authenticated Gmail account.

    Args:
        to:      Recipient address(es), comma-separated (e.g. 'alice@example.com').
        subject: Email subject line.
        body:    Plain-text email body.
        cc:      CC address(es), comma-separated (optional).
    """
    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    if cc:
        msg["Cc"] = cc
    msg.attach(MIMEText(body, "plain"))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{GMAIL_API}/messages/send",
            headers={**_headers(), "Content-Type": "application/json"},
            json={"raw": raw},
        )
        resp.raise_for_status()
        sent = resp.json()

    return f"Sent. Message ID: {sent.get('id', 'unknown')}"


@mcp.tool()
async def list_labels() -> str:
    """List all Gmail labels (system labels like INBOX, SENT plus any custom labels)."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{GMAIL_API}/labels", headers=_headers())
        resp.raise_for_status()
        labels = resp.json().get("labels", [])

    system = sorted(
        [l["name"] for l in labels if l.get("type") == "system"]
    )
    user = sorted(
        [l["name"] for l in labels if l.get("type") == "user"]
    )

    out = ["**System labels:** " + ", ".join(system)]
    if user:
        out.append("**Custom labels:** " + ", ".join(user))

    return "\n".join(out)
