"""
MCP connector management UI.

Handles the /mcp, /mcp-add, and /mcp-remove slash commands.
All MCP state is owned by the mcp_manager singleton from agent.graph;
this module only owns the Chainlit presentation layer for it.
"""

import chainlit as cl

from agent.graph import mcp_manager
from agent.logger import get_logger
from .graph_manager import invalidate_graph

log = get_logger("mcp_ui")


async def show_mcp_panel() -> None:
    """Display connected MCP servers and usage instructions."""
    servers = mcp_manager.list_servers()

    if servers:
        rows = []
        for s in servers:
            names = ", ".join(f"`{t}`" for t in s["tool_names"]) or "_none_"
            rows.append(
                f"**{s['name']}** — `{s['command']} {' '.join(s['args'])}`\n"
                f"  {s['tool_count']} tool(s): {names}"
            )
        connected_block = "\n\n".join(rows)
    else:
        connected_block = "_No connectors yet._"

    await cl.Message(
        content=(
            f"## 🔌 MCP Connectors\n\n"
            f"### Connected\n{connected_block}\n\n"
            f"### Add a connector\n"
            f"```\n/mcp-add <name> <command> [args...]\n```\n\n"
            f"**Popular connectors:**\n"
            f"```\n"
            f"# GitHub\n"
            f"/mcp-add github npx @modelcontextprotocol/server-github\n\n"
            f"# Filesystem\n"
            f"/mcp-add files npx @modelcontextprotocol/server-filesystem ~/Documents\n\n"
            f"# SQLite\n"
            f"/mcp-add db uvx mcp-server-sqlite --db-path ~/mydb.sqlite\n\n"
            f"# Brave Search\n"
            f"/mcp-add brave npx @modelcontextprotocol/server-brave-search\n"
            f"```\n\n"
            f"A `skills/<name>/SKILL.md` file is auto-generated for each connector.\n\n"
            f"**Remove:** `/mcp-remove <name>`"
        ),
        author="System",
    ).send()


async def handle_mcp_add(command: str) -> None:
    """
    Handle /mcp-add <name> <cmd> [args...]

    Connects a new MCP server, rebuilds the graph, and reports the result.
    """
    parts = command.split()
    if len(parts) < 3:
        await cl.Message(
            content=(
                "❌ Usage: `/mcp-add <name> <command> [args...]`\n\n"
                "Example:\n`/mcp-add github npx @modelcontextprotocol/server-github`"
            ),
            author="System",
        ).send()
        return

    name, cmd, args = parts[1], parts[2], parts[3:]
    config = {"command": cmd, "args": args, "env": {}, "transport": "stdio"}

    await cl.Message(
        content=f"🔌 Connecting **{name}**... (`{cmd} {' '.join(args)}`)",
        author="System",
    ).send()

    try:
        result = await mcp_manager.connect_server(name, config)
        invalidate_graph()
        tool_list = (
            "\n".join(f"  - `{t}`" for t in result["tool_names"])
            or "  - _none discovered_"
        )
        await cl.Message(
            content=(
                f"✅ **{name}** connected! {result['tools_loaded']} tool(s) loaded.\n\n"
                f"{tool_list}\n\n"
                f"📝 Skill docs: `skills/{name}/SKILL.md`"
            ),
            author="System",
        ).send()
    except Exception as e:
        await cl.Message(
            content=(
                f"⚠️ **{name}** config saved but server couldn't be reached:\n`{e}`\n\n"
                "The connector will activate once the MCP server is running. "
                "A skill.md has been written with the configuration."
            ),
            author="System",
        ).send()


async def handle_mcp_remove(command: str) -> None:
    """Handle /mcp-remove <name>"""
    parts = command.split()
    if len(parts) < 2:
        await cl.Message(
            content="❌ Usage: `/mcp-remove <name>`",
            author="System",
        ).send()
        return

    name = parts[1]
    if mcp_manager.disconnect_server(name):
        invalidate_graph()
        await cl.Message(content=f"🔌 **{name}** disconnected.", author="System").send()
    else:
        await cl.Message(
            content=f"❌ No connector named `{name}`.",
            author="System",
        ).send()
