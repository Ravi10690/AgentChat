"""
Tools listing UI — /tools command.

Displays all tools available to the agent, grouped by category.
"""

import chainlit as cl

from agent.graph import mcp_manager
from agent.tools.file_tools import FILE_TOOLS
from agent.tools.web_search import WEB_TOOLS


async def show_tools_list() -> None:
    """Print all tools the agent can use, grouped by category."""
    sections = {
        "📄 File Tools": FILE_TOOLS,
        "🔍 Web Tools": WEB_TOOLS,
        "🔌 MCP Tools": mcp_manager.get_tools(),
    }

    lines = ["## 🔧 Available Tools\n"]
    for section_title, tools in sections.items():
        if tools:
            lines.append(f"### {section_title}")
            for t in tools:
                desc = (t.description or "")[:80].replace("\n", " ")
                lines.append(f"- **`{t.name}`** — {desc}")
            lines.append("")

    await cl.Message(content="\n".join(lines), author="System").send()
