"""Tools listing endpoint."""

from fastapi import APIRouter

from agent.tools.file_tools import FILE_TOOLS
from agent.tools.web_search import WEB_TOOLS
from agent.core.graph import mcp_manager

router = APIRouter()


@router.get("/tools")
async def list_tools():
    tools = []
    for t in FILE_TOOLS + WEB_TOOLS:
        tools.append({
            "name": t.name,
            "description": getattr(t, "description", ""),
            "source": "builtin",
        })
    for t in mcp_manager.get_tools():
        tools.append({
            "name": t.name,
            "description": getattr(t, "description", ""),
            "source": "mcp",
        })
    return tools
