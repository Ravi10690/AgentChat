"""
Graph singleton manager for the FastAPI server.

Graphs are cached per model string ("provider/model-name").
All graphs share a single AsyncSqliteSaver so conversation state is
persisted to disk and survives server restarts.

Call set_checkpointer() once during app startup (before get_graph()).
"""

from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from agent.core.graph import build_graph
from agent.logger import get_logger
from server.core.llm_factory import create_llm, DEFAULT_PROVIDER, DEFAULT_MODEL

log = get_logger("server.graph_manager")

# Set once at startup via set_checkpointer(); shared across all model graphs
_shared_checkpointer = None

# Cached per (provider, model) pair
_llms:   dict[tuple[str, str], BaseChatModel]       = {}
_graphs: dict[tuple[str, str], CompiledStateGraph]  = {}


def set_checkpointer(checkpointer) -> None:
    """Inject the persistent checkpointer. Must be called before get_graph()."""
    global _shared_checkpointer
    _shared_checkpointer = checkpointer
    log.info("Checkpointer set: %s", type(checkpointer).__name__)


def get_llm(provider: str = DEFAULT_PROVIDER, model: str = DEFAULT_MODEL) -> BaseChatModel:
    key = (provider, model)
    if key not in _llms:
        _llms[key] = create_llm(provider, model)
        log.info("LLM initialised: %s/%s → %s", provider, model, type(_llms[key]).__name__)
    return _llms[key]


def get_graph(provider: str = DEFAULT_PROVIDER, model: str = DEFAULT_MODEL) -> CompiledStateGraph:
    key = (provider, model)
    if key not in _graphs:
        _graphs[key], _ = build_graph(get_llm(provider, model), checkpointer=_shared_checkpointer)
        log.info("Graph compiled for: %s/%s", provider, model)
    return _graphs[key]


def invalidate_graph() -> None:
    """Discard all cached graphs — called after MCP servers change."""
    global _graphs
    _graphs.clear()
    log.info("All graphs invalidated — will rebuild on next request")
