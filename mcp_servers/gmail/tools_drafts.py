"""Draft tools: create, send, delete."""

from .client import api_delete, api_post, build_raw


def register(mcp) -> None:
    @mcp.tool()
    async def create_draft(to: str, subject: str, body: str, cc: str = "", bcc: str = "", html: bool = False) -> str:
        """
        Create a draft email (saved, not sent until send_draft is called).

        Args:
            to:      Recipient address(es), comma-separated.
            subject: Subject line.
            body:    Body text.
            cc:      CC address(es), comma-separated (optional).
            bcc:     BCC address(es), comma-separated (optional).
            html:    Save body as HTML. Default False.
        """
        raw = build_raw(to, subject, body, cc, bcc, html)
        draft = await api_post("/drafts", {"message": {"raw": raw}})
        return f"Draft created. Draft ID: {draft.get('id', 'unknown')}"

    @mcp.tool()
    async def send_draft(draft_id: str) -> str:
        """
        Send an existing draft.

        Args:
            draft_id: The draft ID (from list_drafts / create_draft).
        """
        sent = await api_post("/drafts/send", {"id": draft_id})
        return f"Draft sent. Message ID: {sent.get('id', 'unknown')}"

    @mcp.tool()
    async def delete_draft(draft_id: str) -> str:
        """
        Permanently delete a draft.

        Args:
            draft_id: The draft ID (from list_drafts).
        """
        await api_delete(f"/drafts/{draft_id}")
        return f"Draft {draft_id} deleted."
