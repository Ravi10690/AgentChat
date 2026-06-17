"""Gmail MCP server — assembles the FastMCP instance and registers every tool.

Tool implementations live in the tools_* modules; each exposes register(mcp).
Auth and shared HTTP live in auth.py / client.py.
"""

from mcp.server.fastmcp import FastMCP

from . import tools_drafts, tools_labels, tools_read, tools_write

mcp = FastMCP(
    "gmail",
    instructions="Read, search, send, organize, and delete Gmail messages, drafts, and labels.",
)

tools_read.register(mcp)
tools_write.register(mcp)
tools_drafts.register(mcp)
tools_labels.register(mcp)
