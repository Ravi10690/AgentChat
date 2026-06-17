"""MCP connector management endpoints."""

from fastapi import APIRouter, HTTPException

from agent.core.graph import mcp_manager
from agent.logger import get_logger
from ..core.graph_manager import invalidate_graph
from ..core.models import MCPAddRequest

log = get_logger("server.mcp_api")
router = APIRouter()


@router.get("/mcp/servers")
async def list_mcp_servers():
    return mcp_manager.list_servers()


@router.post("/mcp/servers")
async def add_mcp_server(req: MCPAddRequest):
    if req.url:
        config: dict = {"url": req.url, "headers": req.headers, "transport": req.transport}
    else:
        config = {"command": req.command, "args": req.args, "env": req.env, "transport": "stdio"}
    try:
        result = await mcp_manager.connect_server(req.name, config)
        invalidate_graph()
        return result
    except Exception as exc:
        log.warning("MCP connect failed for %s: %s", req.name, exc)
        return {"name": req.name, "tools_loaded": 0, "tool_names": [], "warning": str(exc)}


@router.delete("/mcp/servers/{name}")
async def remove_mcp_server(name: str):
    ok = mcp_manager.disconnect_server(name)
    if not ok:
        raise HTTPException(status_code=404, detail=f"No connector named '{name}'")
    invalidate_graph()
    return {"ok": True}
