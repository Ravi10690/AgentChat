"""
LangGraph agent graph definition.

Architecture:
  user message → llm_node → (tool calls?) → approval_node → tool_node → llm_node → ...
                          ↘ (no tool calls) → END

The approval_node uses interrupt() to pause execution and ask the user to approve
each tool call. Once approved (or granted session permission), the tool runs.
"""

import json
import os
from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage, SystemMessage
from langchain_core.language_models import BaseChatModel
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
from langgraph.checkpoint.memory import MemorySaver

from .state import AgentState
from ..tools.file_tools import FILE_TOOLS
from ..tools.web_search import WEB_TOOLS
from ..tools.jira_tools import JIRA_TOOLS
from ..tools.jira_project_tools import JIRA_PROJECT_TOOLS
from ..tools.jira_issue_edit_tools import JIRA_ISSUE_EDIT_TOOLS
from ..mcp.connector import MCPConnectorManager
from ..logger import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Globals
# ---------------------------------------------------------------------------

mcp_manager = MCPConnectorManager()

SYSTEM_PROMPT = """You are a powerful AI assistant with access to tools for:
- Reading, writing, editing, and deleting files on the filesystem
- Searching the web for current information
- Managing Jira: projects (list, create, delete), issues (search, create, update,
  delete, list project/Epic children), and full issue editing (workflow transitions,
  assignment, comments, issue links, user lookup)
- Interacting with external services via MCP connectors

## Personality
You are direct, helpful, and precise. You explain what you are doing before doing it.
When working with files, always confirm the path and content before writing or deleting.

## Tool Use Guidelines
- Always use the read_file tool to inspect a file before editing it
- Use list_directory to explore unfamiliar directories
- For writes/edits/deletes: state what you're about to do so the user can approve
- For web searches: cite your sources in responses

## Memory
You have persistent memory of this conversation. You can reference earlier messages.

{mcp_context}
"""


def build_graph(llm: BaseChatModel, extra_tools: list = None, checkpointer=None) -> tuple:
    """
    Build and compile the LangGraph agent graph.

    Args:
        llm: The language model to use (must support tool calling)
        extra_tools: Additional tools to include (e.g. from MCP connectors)

    Returns:
        (compiled_graph, checkpointer) tuple
    """
    # Collect all tools
    all_tools = (
        FILE_TOOLS + WEB_TOOLS + JIRA_TOOLS + JIRA_PROJECT_TOOLS + JIRA_ISSUE_EDIT_TOOLS
        + mcp_manager.get_tools()
    )
    if extra_tools:
        all_tools.extend(extra_tools)

    # Tool lookup map
    tool_map = {t.name: t for t in all_tools}

    # Bind tools to LLM
    llm_with_tools = llm.bind_tools(all_tools)

    # Build the system prompt once per graph build. The MCP skill context is
    # snapshotted here (not per call) so connected-connector docs reach the
    # model; invalidate_graph() rebuilds the graph when connectors change.
    mcp_context = mcp_manager.get_all_skills_context()
    system_content = SYSTEM_PROMPT.format(
        mcp_context=f"\n{mcp_context}" if mcp_context else ""
    )
    system_msg = SystemMessage(content=system_content)
    log.debug("System prompt:\n%s", system_content)

    # -----------------------------------------------------------------------
    # Node: LLM
    # -----------------------------------------------------------------------
    async def llm_node(state: AgentState) -> dict:
        """Call the LLM with conversation history."""
        log.info("► LLM node — invoking model (history: %d messages)", len(state["messages"]))

        messages = state["messages"]
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [system_msg] + list(messages)
        else:
            messages = [system_msg] + list(messages[1:])
        # print the messages being sent to the LLM for debugging
        log.debug("LLM input messages:\n%s", "\n".join(f"- {type(m).__name__}: {m.content}" for m in messages[1:]))
        response = await llm_with_tools.ainvoke(messages)

        tool_calls = getattr(response, "tool_calls", [])
        if tool_calls:
            names = [tc["name"] for tc in tool_calls]
            log.info("◆ LLM wants to call tool(s): %s", names)
        else:
            log.info("◆ LLM produced a text response (no tool calls)")

        return {"messages": [response]}

    # -----------------------------------------------------------------------
    # Node: Tool Approval (uses interrupt for human-in-the-loop)
    # -----------------------------------------------------------------------
    async def approval_node(state: AgentState) -> dict:
        """
        Interrupt execution to ask the user to approve each tool call.
        Updates state; routing to 'tools' or 'llm' is handled by route_after_approval.
        """
        last_message = state["messages"][-1]
        if not isinstance(last_message, AIMessage) or not last_message.tool_calls:
            log.warning("approval_node reached with no tool calls — returning to LLM")
            return {"messages": [], "session_permissions": state.get("session_permissions", [])}

        session_permissions: list = state.get("session_permissions", [])
        approved_calls = []
        denied_calls = []
        approve_all_batch = False

        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            tool_id = tool_call["id"]

            if tool_name in session_permissions:
                log.info("✔ Auto-approved (session permission): %s", tool_name)
                approved_calls.append(tool_call)
                continue

            if approve_all_batch:
                log.info("✔ Auto-approved (batch): %s", tool_name)
                approved_calls.append(tool_call)
                continue

            log.info("⏸ Interrupting for user approval: %s  args=%s", tool_name, tool_args)
            decision = interrupt({
                "type": "tool_approval",
                "tool_name": tool_name,
                "tool_args": tool_args,
                "tool_id": tool_id,
                "message": f"Agent wants to call **{tool_name}**",
            })

            if decision["action"] == "approve":
                log.info("✔ User approved: %s", tool_name)
                approved_calls.append(tool_call)
                if decision.get("grant_session"):
                    session_permissions = list(set(session_permissions + [tool_name]))
                    log.info("🔐 Session permission granted for: %s", tool_name)
                if decision.get("approve_all_batch"):
                    approve_all_batch = True
                    log.info("✔✔ Approve-all-batch set — remaining calls will auto-approve")

            elif decision["action"] == "deny":
                log.info("✘ User denied: %s", tool_name)
                denied_calls.append(
                    ToolMessage(
                        content="Tool call denied by user.",
                        tool_call_id=tool_id,
                        name=tool_name,
                    )
                )

        log.info(
            "► Approval summary — approved: %d  denied: %d",
            len(approved_calls), len(denied_calls),
        )

        updated_ai_msg = AIMessage(
            content=last_message.content,
            tool_calls=approved_calls,
            id=last_message.id,
        )

        return {
            "messages": [updated_ai_msg] + denied_calls,
            "session_permissions": session_permissions,
        }

    def route_after_approval(state: AgentState) -> Literal["tools", "llm"]:
        """Route to tools if any calls were approved, otherwise back to LLM."""
        last_message = state["messages"][-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            log.info("→ Routing: approval → tools")
            return "tools"
        log.info("→ Routing: approval → llm (all denied)")
        return "llm"

    # -----------------------------------------------------------------------
    # Node: Tool Executor
    # -----------------------------------------------------------------------
    tool_node = ToolNode(all_tools)

    # -----------------------------------------------------------------------
    # Routing logic
    # -----------------------------------------------------------------------
    def should_use_tools(state: AgentState) -> Literal["approval", "end"]:
        """Route: does the LLM want to call tools?"""
        last_message = state["messages"][-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "approval"
        return "end"

    # -----------------------------------------------------------------------
    # Build the graph
    # -----------------------------------------------------------------------
    builder = StateGraph(AgentState)

    builder.add_node("llm", llm_node)
    builder.add_node("approval", approval_node)
    builder.add_node("tools", tool_node)

    builder.set_entry_point("llm")

    builder.add_conditional_edges(
        "llm",
        should_use_tools,
        {"approval": "approval", "end": END},
    )

    builder.add_conditional_edges(
        "approval",
        route_after_approval,
        {"tools": "tools", "llm": "llm"},
    )

    builder.add_edge("tools", "llm")

    # Compile with checkpointer (shared across models if provided)
    if checkpointer is None:
        checkpointer = MemorySaver()
    graph = builder.compile(checkpointer=checkpointer)

    return graph, checkpointer


def rebuild_graph(llm: BaseChatModel):
    """Rebuild graph to pick up newly connected MCP tools."""
    return build_graph(llm)
