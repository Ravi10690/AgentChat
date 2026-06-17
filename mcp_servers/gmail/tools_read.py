"""Read-only Gmail tools (Always-allow tier): threads, single message, labels, drafts."""

import asyncio

from .client import api_get, extract_body, header_map, iter_attachments

_META = ["Subject", "From", "Date"]


async def _thread_summary(thread_id: str) -> str:
    """One-line-ish summary of a thread from its most recent message headers."""
    t = await api_get(f"/threads/{thread_id}", {"format": "metadata", "metadataHeaders": _META})
    msgs = t.get("messages", [])
    last = msgs[-1] if msgs else {}
    h = header_map(last)
    return (
        f"Thread: {thread_id}  ({len(msgs)} msg)\n"
        f"From: {h.get('From', 'unknown')}\n"
        f"Subject: {h.get('Subject', '(no subject)')}\n"
        f"Date: {h.get('Date', '')}"
    )


def register(mcp) -> None:
    @mcp.tool()
    async def search_threads(query: str = "in:inbox", max_results: int = 10) -> str:
        """
        Search Gmail conversations and return matching threads.

        Args:
            query:       Gmail search syntax (e.g. 'in:inbox', 'from:alice@x.com',
                         'is:unread', 'subject:invoice after:2024/01/01'). Default 'in:inbox'.
            max_results: Maximum threads to return (1–50). Default 10.
        """
        max_results = max(1, min(50, max_results))
        data = await api_get("/threads", {"q": query, "maxResults": max_results})
        threads = data.get("threads", [])
        if not threads:
            return f"No threads matched: {query!r}"
        summaries = await asyncio.gather(*[_thread_summary(t["id"]) for t in threads])
        return "\n\n---\n\n".join(summaries)

    @mcp.tool()
    async def get_thread(thread_id: str) -> str:
        """
        Get every message in a conversation thread, oldest first.

        Args:
            thread_id: The Gmail thread ID (shown by search_threads / get_email).
        """
        thread = await api_get(f"/threads/{thread_id}", {"format": "full"})
        msgs = thread.get("messages", [])
        if not msgs:
            return f"No messages in thread {thread_id}."
        blocks = []
        for m in msgs:
            h = header_map(m)
            blocks.append(
                f"Message: {m.get('id')}\n"
                f"From: {h.get('From', 'unknown')}\n"
                f"Date: {h.get('Date', '')}\n"
                f"Subject: {h.get('Subject', '(no subject)')}\n\n"
                f"{extract_body(m.get('payload', {}))}"
            )
        return "\n\n══════════\n\n".join(blocks)

    @mcp.tool()
    async def get_email(message_id: str) -> str:
        """
        Get the full content of a single message, including attachment names.

        Args:
            message_id: The Gmail message ID (shown inside get_thread output).
        """
        msg = await api_get(f"/messages/{message_id}", {"format": "full"})
        h = header_map(msg)
        body = extract_body(msg.get("payload", {}))
        atts = [f"{name} ({mime}, {size}B) id={aid}"
                for name, aid, mime, size in iter_attachments(msg.get("payload", {}))]
        att_block = ("\n\nAttachments:\n" + "\n".join(atts)) if atts else ""
        return (
            f"From: {h.get('From', 'unknown')}\n"
            f"To: {h.get('To', '')}\n"
            f"CC: {h.get('Cc', '')}\n"
            f"Subject: {h.get('Subject', '(no subject)')}\n"
            f"Date: {h.get('Date', '')}\n"
            f"Thread: {msg.get('threadId', '')}\n"
            f"\n{body or '(no plain-text body)'}{att_block}"
        )

    @mcp.tool()
    async def list_labels() -> str:
        """List all Gmail labels (system labels like INBOX, SENT plus custom labels)."""
        labels = (await api_get("/labels")).get("labels", [])
        system = sorted(l["name"] for l in labels if l.get("type") == "system")
        user = sorted(l["name"] for l in labels if l.get("type") == "user")
        out = ["**System labels:** " + ", ".join(system)]
        if user:
            out.append("**Custom labels:** " + ", ".join(user))
        return "\n".join(out)

    @mcp.tool()
    async def list_drafts(max_results: int = 10) -> str:
        """
        List saved drafts with their recipient and subject.

        Args:
            max_results: Maximum drafts to return (1–50). Default 10.
        """
        max_results = max(1, min(50, max_results))
        data = await api_get("/drafts", {"maxResults": max_results})
        drafts = data.get("drafts", [])
        if not drafts:
            return "No drafts."
        lines = []
        for d in drafts:
            meta = await api_get(f"/drafts/{d['id']}", {"format": "metadata"})
            h = header_map(meta.get("message", {}))
            lines.append(f"Draft ID: {d['id']}\nTo: {h.get('To', '')}\nSubject: {h.get('Subject', '(no subject)')}")
        return "\n\n---\n\n".join(lines)
