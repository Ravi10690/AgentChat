"""Label management tools: create, delete. (list_labels lives in tools_read.)"""

from .client import api_delete, api_post, resolve_label_ids


def register(mcp) -> None:
    @mcp.tool()
    async def create_label(name: str) -> str:
        """
        Create a new custom label.

        Args:
            name: Label name (e.g. 'Receipts', or 'Work/Projects' for nesting).
        """
        label = await api_post("/labels", {"name": name})
        return f"Created label {name!r} (id={label.get('id')})."

    @mcp.tool()
    async def delete_label(name: str) -> str:
        """
        Delete a custom label (does not delete the messages it was on).

        Args:
            name: The label name to delete.
        """
        label_id = (await resolve_label_ids([name]))[0]
        await api_delete(f"/labels/{label_id}")
        return f"Deleted label {name!r}."
