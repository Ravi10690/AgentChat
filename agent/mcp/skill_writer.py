"""
Skill writer: auto-generates skill.md files for MCP connectors.
These skill files document what each connector can do, giving the agent
contextual knowledge about when and how to use the connector's tools.
"""

from pathlib import Path
from datetime import datetime


class SkillWriter:
    """Generates structured skill.md documentation for MCP connectors."""

    def __init__(self, skills_dir: Path):
        self.skills_dir = Path(skills_dir)
        self.skills_dir.mkdir(parents=True, exist_ok=True)

    def generate_skill(
        self,
        server_name: str,
        config: dict,
        tools: list,
    ) -> Path:
        """
        Generate a SKILL.md file for the given MCP server.

        Args:
            server_name: Name of the MCP server (e.g. "github")
            config: The server configuration dict
            tools: List of LangChain tools loaded from the server

        Returns:
            Path to the generated skill file
        """
        skill_dir = self.skills_dir / server_name
        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_path = skill_dir / "SKILL.md"

        content = self._build_skill_content(server_name, config, tools)
        skill_path.write_text(content, encoding="utf-8")
        return skill_path

    def _build_skill_content(
        self,
        server_name: str,
        config: dict,
        tools: list,
    ) -> str:
        """Build the markdown content for a skill file."""

        command_line = config.get("command", "")
        args = config.get("args", [])
        if args:
            command_line += " " + " ".join(str(a) for a in args)

        tool_sections = []
        for tool in tools:
            # Strip server prefix from display name
            display_name = tool.name.replace(f"{server_name}_", "", 1)

            # Get tool schema
            schema = {}
            if hasattr(tool, "args_schema") and tool.args_schema:
                try:
                    schema = tool.args_schema.schema()
                except Exception:
                    schema = {}

            params = schema.get("properties", {})
            required = schema.get("required", [])

            param_lines = []
            for param_name, param_info in params.items():
                req = "required" if param_name in required else "optional"
                ptype = param_info.get("type", "any")
                desc = param_info.get("description", "")
                param_lines.append(f"  - `{param_name}` ({ptype}, {req}): {desc}")

            params_block = "\n".join(param_lines) if param_lines else "  - No parameters"

            tool_sections.append(
                f"### `{display_name}`\n"
                f"**Full tool name:** `{tool.name}`\n\n"
                f"**Description:** {tool.description or 'No description provided.'}\n\n"
                f"**Parameters:**\n{params_block}\n"
            )

        tools_content = "\n".join(tool_sections) if tool_sections else "_No tools discovered (server may need to be running)._"

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return f"""# Skill: {server_name.title()} MCP Connector

> Auto-generated on {now}

## Overview

This skill provides access to the **{server_name}** MCP server, which exposes {len(tools)} tool(s) to the agent.

The agent should use these tools when the user's request involves {server_name}-related actions.

## Server Configuration

- **Server name:** `{server_name}`
- **Command:** `{command_line}`
- **Transport:** `{config.get("transport", "stdio")}`
- **Tools available:** {len(tools)}

## When to Use This Skill

Use tools from this connector when the user asks about or wants to interact with **{server_name}**.

Key use cases:
- Any task that requires reading from or writing to {server_name}
- When the user mentions "{server_name}" explicitly
- When the user's intent matches the functionality of the tools below

## Available Tools

{tools_content}

## Usage Notes

- All tool names are prefixed with `{server_name}_` to avoid conflicts
- Tools require the MCP server to be running
- If a tool call fails, check that the server is properly configured
- Tool parameters marked as **required** must always be provided

## Error Handling

If tools from this connector fail:
1. Check that the server command is accessible in PATH
2. Verify any required API keys or credentials are set in environment variables
3. The server can be reconnected via the MCP connector panel in the sidebar

## Configuration Reference

```json
{_json_dump(config)}
```
"""

    # helper


def _json_dump(config: dict) -> str:
    import json
    # Strip secret-bearing keys: env (npm token vars) and headers
    # (Authorization: Bearer ... for OAuth/custom connectors). These must
    # never be written to SKILL.md, which is injected into the system prompt.
    safe = {k: v for k, v in config.items() if k not in ("env", "headers")}
    return json.dumps(safe, indent=2)
