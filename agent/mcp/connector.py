"""
MCP (Model Context Protocol) Connector Manager.

Handles dynamic loading of MCP servers as LangChain tools,
and auto-generates skill.md documentation for each connector.
"""

import json
import os
import asyncio
from pathlib import Path
from typing import Any, Optional
from datetime import datetime

from .skill_writer import SkillWriter


class MCPConnectorManager:
    """
    Manages MCP server connections and exposes them as LangChain tools.

    When a new MCP server is connected, it:
    1. Loads the server's tools via MCP protocol
    2. Wraps them as LangChain-compatible tools
    3. Auto-generates a skill.md documenting what the connector can do
    4. Makes tools available to the agent
    """

    CONFIG_FILE = Path(__file__).parent.parent.parent / "mcp_config.json"
    SKILLS_DIR = Path(__file__).parent.parent.parent / "skills"

    def __init__(self):
        self.connected_servers: dict[str, dict] = {}
        self.tools: list = []
        self.skill_writer = SkillWriter(self.SKILLS_DIR)
        self._load_config()
        self._startup_done = False

    async def load_saved_servers(self):
        """Connect to all servers defined in mcp_config.json on startup."""
        if self._startup_done:
            return
        self._startup_done = True

        if not self.connected_servers:
            return

        servers_to_load = dict(self.connected_servers)
        for name, cfg in servers_to_load.items():
            if cfg.get("oauth") == "custom":
                continue  # server reconnects these with a freshly-refreshed token
            if cfg.get("url"):
                config = {
                    "url": cfg["url"],
                    "headers": cfg.get("headers", {}),
                }
            else:
                config = {
                    "command": cfg.get("command", ""),
                    "args": cfg.get("args", []),
                    "env": cfg.get("env", {}),
                    "transport": cfg.get("transport", "stdio"),
                }
                if not config["command"]:
                    continue
            try:
                result = await self.connect_server(name, config)
                print(f"✅ MCP '{name}' loaded: {result['tools_loaded']} tool(s)")
            except Exception as e:
                print(f"⚠️  MCP '{name}' failed to load: {e}")

    def _load_config(self):
        """Load saved MCP server configurations."""
        if self.CONFIG_FILE.exists():
            try:
                with open(self.CONFIG_FILE) as f:
                    data = json.load(f)
                # Support both flat format and { "mcpServers": { ... } } wrapper
                if "mcpServers" in data:
                    data = data["mcpServers"]
                self.connected_servers = data
            except Exception:
                self.connected_servers = {}

    def _save_config(self):
        """Persist MCP server configurations to disk."""
        with open(self.CONFIG_FILE, "w") as f:
            json.dump(self.connected_servers, f, indent=2)

    def get_all_configs(self) -> dict:
        """Return all saved MCP server configurations."""
        return self.connected_servers.copy()

    async def connect_server(self, name: str, config: dict, persist_config: dict | None = None) -> dict:
        """
        Connect to an MCP server and load its tools.

        Args:
            name: Unique name for this connector (e.g. "github", "slack")
            config: MCP server config with keys:
                    - command: str (e.g. "npx" or "uvx")
                    - args: list[str]
                    - env: dict (optional environment variables)

        Returns:
            Dict with: tools_loaded (int), skill_path (str), tool_names (list)
        """
        try:
            # Try to use langchain-mcp-adapters if available
            loaded_tools = await self._load_mcp_tools(name, config)
        except ImportError:
            loaded_tools = []
            print(f"⚠️  langchain-mcp-adapters not installed. MCP tools for '{name}' won't be active.")
            print("     Install with: pip install langchain-mcp-adapters")

        # Save the config — persist sanitized config if provided (e.g. token-free for custom OAuth)
        stored = dict(persist_config if persist_config is not None else config)
        self.connected_servers[name] = {
            **stored,
            "connected_at": datetime.now().isoformat(),
            "tool_count": len(loaded_tools),
            "tool_names": [t.name for t in loaded_tools],
        }
        self._save_config()

        # Add tools to pool
        self.tools = [t for t in self.tools if not t.name.startswith(f"{name}_")]
        self.tools.extend(loaded_tools)

        # Generate skill.md
        skill_path = self.skill_writer.generate_skill(
            server_name=name,
            config=config,
            tools=loaded_tools,
        )

        return {
            "tools_loaded": len(loaded_tools),
            "tool_names": [t.name for t in loaded_tools],
            "skill_path": str(skill_path),
        }

    async def _load_mcp_tools(self, name: str, config: dict) -> list:
        """Load tools from an MCP server using langchain-mcp-adapters >= 0.1.0."""
        from langchain_mcp_adapters.client import MultiServerMCPClient

        if config.get("url"):
            server_config = {
                name: {
                    "url": config["url"],
                    "transport": config.get("transport", "http"),  # "http" = Streamable HTTP (modern); "sse" = legacy
                    "headers": config.get("headers", {}),
                }
            }
        else:
            env = {**os.environ, **config.get("env", {})}
            env.pop("PS1", None)
            server_config = {
                name: {
                    "command": config["command"],
                    "args": config.get("args", []),
                    "env": env,
                    "transport": config.get("transport", "stdio"),
                }
            }

        client = MultiServerMCPClient(server_config)
        tools = await client.get_tools()
        for tool in tools:
            tool.name = f"{name}_{tool.name}"
        return tools

    def disconnect_server(self, name: str) -> bool:
        """Disconnect an MCP server and remove its tools."""
        if name not in self.connected_servers:
            return False

        # Remove tools from this server
        self.tools = [t for t in self.tools if not t.name.startswith(f"{name}_")]

        # Remove from config
        del self.connected_servers[name]
        self._save_config()
        return True

    def get_tools(self) -> list:
        """Return all currently loaded MCP tools."""
        return self.tools.copy()

    def list_servers(self) -> list[dict]:
        """Return info about all connected servers."""
        return [
            {
                "name": name,
                "command": cfg.get("command", ""),
                "args": cfg.get("args", []),
                "url": cfg.get("url", ""),
                "tool_count": cfg.get("tool_count", 0),
                "tool_names": cfg.get("tool_names", []),
                "connected_at": cfg.get("connected_at", ""),
            }
            for name, cfg in self.connected_servers.items()
        ]

    def get_skill_content(self, server_name: str) -> Optional[str]:
        """Read and return the skill.md content for a connected server."""
        skill_path = self.SKILLS_DIR / server_name / "SKILL.md"
        if skill_path.exists():
            return skill_path.read_text()
        return None

    def get_all_skills_context(self) -> str:
        """
        Returns a combined context string of all skill.md files.
        Used to inject connector capabilities into the agent's system prompt.
        """
        context_parts = []
        for name in self.connected_servers:
            content = self.get_skill_content(name)
            if content:
                context_parts.append(f"## MCP Connector: {name}\n{content}")

        if not context_parts:
            return ""

        return "# Available MCP Connector Skills\n\n" + "\n\n---\n\n".join(context_parts)
