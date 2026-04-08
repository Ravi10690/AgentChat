"""
Graph singleton manager.

Owns the single LLM and compiled LangGraph instances for the process.
Provides get_llm(), get_graph(), and invalidate_graph() so callers never
touch module-level globals directly (Dependency Inversion Principle).
"""

from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from agent.graph import build_graph
from agent.logger import get_logger
from .llm_factory import create_llm

log = get_logger("graph_manager")

# ---------------------------------------------------------------------------
# Module-level singletons — rebuilt when MCP connectors change
# ---------------------------------------------------------------------------

_llm: BaseChatModel | None = None
_graph: CompiledStateGraph | None = None
_checkpointer = None


def get_llm() -> BaseChatModel:
    """Return the cached LLM, creating it on first call."""
    global _llm
    if _llm is None:
        _llm = create_llm()
        log.info("LLM initialised: %s", type(_llm).__name__)
    return _llm


def get_graph() -> CompiledStateGraph:
    """Return the cached compiled graph, creating it (and the LLM) on first call."""
    global _graph, _checkpointer
    if _graph is None:
        _graph, _checkpointer = build_graph(get_llm())
        log.info("Graph compiled")
    return _graph


def invalidate_graph() -> None:
    """Discard the cached graph so it is rebuilt on the next request.

    Called after MCP connectors are added or removed so the new tool set
    is picked up without restarting the process.
    """
    global _graph, _checkpointer
    _graph = None
    _checkpointer = None
    log.info("Graph invalidated — will rebuild on next request")
