"""
Conversation CRUD endpoints + message history retrieval.

Messages are read directly from the LangGraph checkpointer state
so there is no separate messages table — single source of truth.
"""

import json

from fastapi import APIRouter, HTTPException
from langchain_core.messages import (
    AIMessage, HumanMessage, SystemMessage, ToolMessage
)

from agent.logger import get_logger
from ..core.database import (
    create_conversation, delete_conversation, get_conversation,
    list_conversations, update_conversation_title,
)
from ..core.graph_manager import get_graph
from ..core.models import CreateConversationRequest, RenameChatRequest

log = get_logger("server.conversations")
router = APIRouter()


# ---------------------------------------------------------------------------
# Message serialisation  (LangGraph → frontend JSON)
# ---------------------------------------------------------------------------

def _content_str(msg) -> str:
    if isinstance(msg.content, str):
        return msg.content
    if isinstance(msg.content, list):
        return " ".join(
            b.get("text", "") if isinstance(b, dict) else str(b)
            for b in msg.content
        )
    return str(msg.content)


def serialize_messages(messages: list) -> list[dict]:
    """
    Convert a flat LangGraph message list into the frontend's message format.

    Groups AIMessage + its ToolMessages into one assistant message with multiple
    parts so the UI can render tool-call steps inline.

    Part types:
      {"type": "text", "content": "..."}
      {"type": "tool_call", "name": "...", "input": {...},
       "output": "...", "is_error": bool, "status": "done"|"pending"}
    """
    result: list[dict] = []
    i = 0
    while i < len(messages):
        msg = messages[i]

        if isinstance(msg, SystemMessage):
            i += 1
            continue

        if isinstance(msg, HumanMessage):
            result.append({
                "id": getattr(msg, "id", str(i)),
                "role": "user",
                "parts": [{"type": "text", "content": _content_str(msg)}],
            })
            i += 1
            continue

        if isinstance(msg, AIMessage):
            parts: list[dict] = []
            text = _content_str(msg)
            if text:
                parts.append({"type": "text", "content": text})

            # Collect following ToolMessages keyed by tool_call_id
            tool_results: dict[str, ToolMessage] = {}
            j = i + 1
            while j < len(messages) and isinstance(messages[j], ToolMessage):
                tm = messages[j]
                tool_results[tm.tool_call_id] = tm
                j += 1

            for tc in (msg.tool_calls or []):
                tm = tool_results.get(tc["id"])
                output = _content_str(tm) if tm else None
                parts.append({
                    "type": "tool_call",
                    "name": tc["name"],
                    "input": tc.get("args", {}),
                    "output": output,
                    "is_error": output.startswith("❌") if output else False,
                    "status": "done" if tm else "pending",
                })

            result.append({
                "id": getattr(msg, "id", str(i)),
                "role": "assistant",
                "parts": parts,
            })
            i = j  # skip absorbed ToolMessages
            continue

        i += 1

    return result


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/conversations")
async def get_conversations():
    return await list_conversations()


@router.post("/conversations")
async def new_conversation(req: CreateConversationRequest = None):
    title = req.title if req else "New Chat"
    conv = await create_conversation(title)
    return conv


@router.get("/conversations/{conv_id}")
async def get_conv(conv_id: str):
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    return conv


@router.patch("/conversations/{conv_id}/title")
async def rename_conversation(conv_id: str, req: RenameChatRequest):
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    await update_conversation_title(conv_id, req.title.strip()[:100])
    return {"ok": True}


@router.delete("/conversations/{conv_id}")
async def remove_conversation(conv_id: str):
    await delete_conversation(conv_id)
    return {"ok": True}


@router.get("/conversations/{conv_id}/messages")
async def get_messages(conv_id: str):
    """Return the full message history for a conversation from LangGraph state."""
    graph = get_graph()
    config = {"configurable": {"thread_id": conv_id}}
    try:
        state = await graph.aget_state(config)
    except Exception as exc:
        log.warning("Could not read state for conv=%s: %s", conv_id, exc)
        return []
    if not state or not state.values:
        return []
    messages = state.values.get("messages", [])
    return serialize_messages(messages)


@router.get("/conversations/{conv_id}/permissions")
async def get_permissions(conv_id: str):
    """Return session-level tool permissions for this conversation."""
    graph = get_graph()
    config = {"configurable": {"thread_id": conv_id}}
    try:
        state = await graph.aget_state(config)
        perms = state.values.get("session_permissions", []) if state and state.values else []
    except Exception:
        perms = []
    return {"permissions": perms}


@router.delete("/conversations/{conv_id}/permissions/{tool_name}")
async def revoke_permission(conv_id: str, tool_name: str):
    """Revoke a session-level tool permission."""
    graph = get_graph()
    config = {"configurable": {"thread_id": conv_id}}
    try:
        state = await graph.aget_state(config)
        perms = list(state.values.get("session_permissions", [])) if state and state.values else []
        perms = [p for p in perms if p != tool_name]
        await graph.aupdate_state(config, {"session_permissions": perms})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return {"ok": True}


@router.get("/conversations/{conv_id}/tokens")
async def get_token_stats(conv_id: str):
    """Return token usage stats for the conversation."""
    import os
    from agent.utils.tokens import token_stats, count_message_tokens
    graph = get_graph()
    config = {"configurable": {"thread_id": conv_id}}
    try:
        state = await graph.aget_state(config)
        messages = state.values.get("messages", []) if state and state.values else []
    except Exception:
        messages = []

    limit = int(os.getenv("CONTEXT_TOKEN_LIMIT", "128000"))
    stats = token_stats(messages, limit)

    by_role: dict[str, int] = {}
    for msg in messages:
        role = (
            "user" if isinstance(msg, HumanMessage) else
            "assistant" if isinstance(msg, AIMessage) else
            "tool" if isinstance(msg, ToolMessage) else
            "system"
        )
        by_role[role] = by_role.get(role, 0) + count_message_tokens(msg)

    return {
        "total": stats["used"],
        "limit": stats["limit"],
        "usage_pct": stats["percentage"],
        "by_role": by_role,
        "input_tokens": stats["llm_input_tokens"],
        "output_tokens": stats["llm_output_tokens"],
    }


@router.post("/conversations/{conv_id}/compact")
async def compact_conversation(conv_id: str):
    """Manually compact the conversation context."""
    from agent.utils.tokens import compact_messages
    from ..core.graph_manager import get_llm
    graph = get_graph()
    config = {"configurable": {"thread_id": conv_id}}
    try:
        state = await graph.aget_state(config)
        messages = state.values.get("messages", []) if state and state.values else []
        compacted = await compact_messages(messages, get_llm())
        await graph.aupdate_state(config, {"messages": compacted})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return {"ok": True, "message_count": len(compacted)}
