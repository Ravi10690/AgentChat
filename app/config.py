"""
Application-wide constants and configuration.

All tuneable values come from environment variables so nothing is hardcoded.
"""

import os

from chainlit.types import CommandDict
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Token / context limits
# ---------------------------------------------------------------------------

CONTEXT_TOKEN_LIMIT: int = int(os.getenv("CONTEXT_TOKEN_LIMIT", "128000"))
AUTO_COMPACT_THRESHOLD: float = float(os.getenv("AUTO_COMPACT_THRESHOLD", "80"))  # percent

# ---------------------------------------------------------------------------
# Slash commands shown in the Chainlit command palette
# ---------------------------------------------------------------------------

SLASH_COMMANDS: list[CommandDict] = [
    {"id": "help",        "description": "Show all available commands",              "icon": "circle-help"},
    {"id": "tools",       "description": "List all agent tools",                     "icon": "wrench"},
    {"id": "tokens",      "description": "Show token usage (count & percentage)",    "icon": "bar-chart-2"},
    {"id": "compact",     "description": "Summarise & shorten conversation context", "icon": "archive"},
    {"id": "mcp",         "description": "Manage MCP connectors",                    "icon": "plug"},
    {"id": "permissions", "description": "Show session-granted permissions",         "icon": "shield"},
    {"id": "revoke",      "description": "Revoke all session permissions",           "icon": "shield-off"},
    {"id": "clear",       "description": "Start a new conversation",                 "icon": "rotate-ccw"},
]
