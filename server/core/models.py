"""Pydantic request / response models for the FastAPI server."""

from pydantic import BaseModel


class SendMessageRequest(BaseModel):
    message: str
    provider: str = "ollama"
    model: str = "minimax-m3:cloud"


class ResumeRequest(BaseModel):
    action: str               # "approve" | "deny"
    grant_session: bool = False
    approve_all_batch: bool = False   # approve all tool calls in this batch (no session grant)
    provider: str = "ollama"
    model: str = "minimax-m3:cloud"


class RegenerateRequest(BaseModel):
    provider: str = "ollama"
    model: str = "minimax-m3:cloud"


class EditMessageRequest(BaseModel):
    message: str
    provider: str = "ollama"
    model: str = "minimax-m3:cloud"


class CreateConversationRequest(BaseModel):
    title: str = "New Chat"


class RenameChatRequest(BaseModel):
    title: str


class MCPAddRequest(BaseModel):
    name: str
    command: str = ""
    args: list[str] = []
    env: dict[str, str] = {}
    url: str = ""
    headers: dict[str, str] = {}
    transport: str = "http"


class RemoteConnectRequest(BaseModel):
    token: str = ""


class AddCustomConnectorRequest(BaseModel):
    label: str
    mcp_url: str
    description: str = ""
    transport: str = "http"
    # Manual OAuth fields — used only when auto-discovery fails / is skipped:
    auth_url: str = ""
    token_url: str = ""
    client_id: str = ""
    client_secret: str = ""
    scopes: str = ""


class CatalogModel(BaseModel):
    id: str        # raw model name (may contain slashes/colons)
    label: str


class CatalogProvider(BaseModel):
    id: str
    label: str
    color: str = "#888888"
    models: list[CatalogModel] = []


class SaveCatalogRequest(BaseModel):
    providers: list[CatalogProvider]
