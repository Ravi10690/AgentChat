"""Static catalog of all available connectors.

To add a new connector, append one dict to CATALOG. No other code changes needed.
"""

from typing import TypedDict, NotRequired


class ConnectorDef(TypedDict):
    name: str           # unique slug, e.g. "gmail"
    label: str          # display name, e.g. "Gmail"
    description: str
    type: str           # "oauth" | "npm" | "remote"
    provider: str       # "google" | "" (npm/remote connectors leave this empty)
    scopes: list[str]   # OAuth scopes (empty for npm/remote)
    mcp_package: str    # npm package name to run via npx (empty when python_module is set)
    python_module: str  # Python module to run via `uv run python -m` (overrides mcp_package)
    env_keys: list[str] # env vars required — first two are client_id/client_secret for OAuth
    default_args: list[str]  # extra CLI args passed to the MCP server
    url: NotRequired[str]    # SSE endpoint for remote connectors


CATALOG: list[ConnectorDef] = [
    {
        "name": "gmail",
        "label": "Gmail",
        "description": "Read, send, organize, and delete Gmail messages, drafts, and labels",
        "type": "oauth",
        "provider": "google",
        "scopes": [
            "https://mail.google.com/",
        ],
        "mcp_package": "",
        "python_module": "mcp_servers.gmail",
        "env_keys": ["GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET"],
        "default_args": [],
    },
    {
        "name": "google-calendar",
        "label": "Google Calendar",
        "description": "Read and create calendar events",
        "type": "oauth",
        "provider": "google",
        "scopes": [
            "https://www.googleapis.com/auth/calendar",
        ],
        "mcp_package": "@gptscript-ai/mcp-server-google-calendar",
        "python_module": "",
        "env_keys": ["GOOGLE_CALENDAR_CLIENT_ID", "GOOGLE_CALENDAR_CLIENT_SECRET"],
        "default_args": [],
    },
    {
        "name": "github",
        "label": "GitHub",
        "description": "Access repos, PRs, and issues",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-github",
        "python_module": "",
        "env_keys": ["GITHUB_TOKEN"],
        "default_args": [],
    },
    {
        "name": "brave-search",
        "label": "Brave Search",
        "description": "Web search via Brave Search API",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-brave-search",
        "python_module": "",
        "env_keys": ["BRAVE_API_KEY"],
        "default_args": [],
    },
    {
        "name": "filesystem",
        "label": "Filesystem",
        "description": "Read/write local files",
        "type": "npm",
        "provider": "",
        "scopes": [],
        "mcp_package": "@modelcontextprotocol/server-filesystem",
        "python_module": "",
        "env_keys": [],
        "default_args": ["~/Documents"],
    },
]

CATALOG_BY_NAME: dict[str, ConnectorDef] = {c["name"]: c for c in CATALOG}
