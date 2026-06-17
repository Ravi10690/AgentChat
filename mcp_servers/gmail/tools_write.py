"""Write/edit Gmail tools (Ask tier): send/reply, state changes, labels, trash.

State changes (read/unread, star, archive) are implemented as system-label
operations under the hood, but exposed as plain verbs so weaker models don't
have to know Gmail's label conventions.
"""

from .client import (
    api_get,
    api_post,
    build_raw,
    header_map,
    resolve_label_ids,
)


async def _modify(message_id: str, add: list[str] | None = None, remove: list[str] | None = None) -> None:
    add_ids = await resolve_label_ids(add, create=True) if add else []
    rm_ids = await resolve_label_ids(remove) if remove else []
    await api_post(f"/messages/{message_id}/modify", {"addLabelIds": add_ids, "removeLabelIds": rm_ids})


def register(mcp) -> None:
    @mcp.tool()
    async def send_email(to: str, subject: str, body: str, cc: str = "", bcc: str = "", html: bool = False) -> str:
        """
        Send an email from the authenticated account.

        Args:
            to:      Recipient address(es), comma-separated.
            subject: Subject line.
            body:    Body text.
            cc:      CC address(es), comma-separated (optional).
            bcc:     BCC address(es), comma-separated (optional).
            html:    Send body as HTML instead of plain text. Default False.
        """
        raw = build_raw(to, subject, body, cc, bcc, html)
        sent = await api_post("/messages/send", {"raw": raw})
        return f"Sent. Message ID: {sent.get('id', 'unknown')}"

    @mcp.tool()
    async def reply_to_email(message_id: str, body: str, reply_all: bool = False, html: bool = False) -> str:
        """
        Reply to a message, staying in the same thread.

        Args:
            message_id: The message being replied to.
            body:       Reply body text.
            reply_all:  Also CC the original recipients. Default False.
            html:       Send body as HTML. Default False.
        """
        orig = await api_get(f"/messages/{message_id}", {"format": "metadata",
                             "metadataHeaders": ["Subject", "From", "Cc", "Message-ID", "References"]})
        h = header_map(orig)
        subject = h.get("Subject", "")
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"
        msg_id_hdr = h.get("Message-ID", "")
        refs = (h.get("References", "") + " " + msg_id_hdr).strip()
        raw = build_raw(
            h.get("From", ""), subject, body,
            cc=h.get("Cc", "") if reply_all else "", html=html,
            extra_headers={"In-Reply-To": msg_id_hdr, "References": refs},
        )
        sent = await api_post("/messages/send", {"raw": raw, "threadId": orig.get("threadId")})
        return f"Reply sent. Message ID: {sent.get('id', 'unknown')}"

    @mcp.tool()
    async def mark_read(message_id: str) -> str:
        """Mark a message as read."""
        await _modify(message_id, remove=["UNREAD"])
        return f"Message {message_id} marked read."

    @mcp.tool()
    async def mark_unread(message_id: str) -> str:
        """Mark a message as unread."""
        await _modify(message_id, add=["UNREAD"])
        return f"Message {message_id} marked unread."

    @mcp.tool()
    async def archive(message_id: str) -> str:
        """Archive a message (remove it from the inbox)."""
        await _modify(message_id, remove=["INBOX"])
        return f"Message {message_id} archived."

    @mcp.tool()
    async def star(message_id: str, starred: bool = True) -> str:
        """
        Star or unstar a message.

        Args:
            message_id: The Gmail message ID.
            starred:    True to star, False to unstar. Default True.
        """
        if starred:
            await _modify(message_id, add=["STARRED"])
            return f"Message {message_id} starred."
        await _modify(message_id, remove=["STARRED"])
        return f"Message {message_id} unstarred."

    @mcp.tool()
    async def set_label(message_id: str, label: str, add: bool = True) -> str:
        """
        Add or remove a custom label on a message (creates the label if needed).

        Args:
            message_id: The Gmail message ID.
            label:      Label name (e.g. 'Receipts').
            add:        True to add the label, False to remove it. Default True.
        """
        if add:
            await _modify(message_id, add=[label])
            return f"Added label {label!r} to {message_id}."
        await _modify(message_id, remove=[label])
        return f"Removed label {label!r} from {message_id}."

    @mcp.tool()
    async def trash_email(message_id: str) -> str:
        """
        Move a message to Trash (recoverable for 30 days). This is how messages are deleted.

        Args:
            message_id: The Gmail message ID.
        """
        await api_post(f"/messages/{message_id}/trash")
        return f"Message {message_id} moved to Trash."
