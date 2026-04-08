"""
Agent state definition for LangGraph.
"""

from typing import Annotated, Any
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict):
    """
    The state of the agent graph.

    Fields:
        messages: Conversation history (automatically merged by add_messages reducer)
        pending_tool_calls: Tool calls waiting for user approval
        session_permissions: Set of tool names the user has pre-approved for this session
    """
    messages: Annotated[list, add_messages]
    pending_tool_calls: list[dict]
    session_permissions: list[str]  # tool names approved for this session
