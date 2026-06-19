"""
SSE streaming chat endpoint.

Flow:
  POST /api/conversations/{id}/message  → SSE stream (new user message)
  POST /api/conversations/{id}/resume   → SSE stream (resume after tool approval)

SSE event types sent to the frontend:
  token          {"content": "..."}
  tool_start     {"call_id": "...", "name": "...", "input": {...}}
  tool_end       {"call_id": "...", "name": "...", "output": "...", "is_error": bool}
  tool_approval  {"tool_name": "...", "tool_args": {...}, "tool_id": "..."}
  system         {"content": "..."}
  done           {"status": "complete" | "awaiting_approval"}
  error          {"message": "..."}
"""

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, ToolMessage, RemoveMessage
from langgraph.types import Command

from agent.logger import get_logger
from agent.utils.tokens import count_tokens, compact_messages, token_stats
from ..core.database import get_conversation, touch_conversation, update_conversation_title
from ..core.graph_manager import get_graph, get_llm
from ..core.models import (
    SendMessageRequest, ResumeRequest, RegenerateRequest, EditMessageRequest,
)

log = get_logger("server.chat")
router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def _prepare_turn(graph, config: dict, conv_id: str, provider: str, model: str) -> list[str]:
    """
    Single aget_state call that does both:
      - reads session_permissions
      - auto-compacts if over threshold
    Returns session_permissions list.
    """
    import os
    try:
        state = await graph.aget_state(config)
        if not state or not state.values:
            return []

        permissions = state.values.get("session_permissions", [])

        limit     = int(os.getenv("CONTEXT_TOKEN_LIMIT", "128000"))
        threshold = int(os.getenv("AUTO_COMPACT_THRESHOLD", "80"))
        messages  = state.values.get("messages", [])
        used      = count_tokens(messages)
        if used >= (limit * threshold // 100):
            log.info("Auto-compacting conv=%s  tokens=%d", conv_id[:8], used)
            compacted = await compact_messages(messages, get_llm(provider, model))
            await graph.aupdate_state(config, {"messages": compacted})

        return permissions
    except Exception as exc:
        log.warning("_prepare_turn failed: %s", exc)
        return []


async def _stream_graph(graph_input, config: dict, provider: str, model: str):
    """
    Core SSE generator: runs astream_events and yields formatted SSE strings.
    Detects tool approvals (interrupt) and emits a tool_approval event before ending.
    """
    graph = get_graph(provider, model)
    interrupt_found = False

    try:
        async for event in graph.astream_events(graph_input, config=config, version="v2"):
            kind = event["event"]
            name = event.get("name", "")
            data = event.get("data", {})
            run_id = event.get("run_id", "")

            if kind == "on_chat_model_stream":
                chunk = data.get("chunk")
                if not chunk or not hasattr(chunk, "content"):
                    continue
                token = chunk.content
                if isinstance(token, str) and token:
                    yield _sse("token", {"content": token})
                elif isinstance(token, list):
                    for block in token:
                        if isinstance(block, dict) and block.get("type") == "text":
                            text = block.get("text", "")
                            if text:
                                yield _sse("token", {"content": text})

            elif kind == "on_tool_start":
                tool_input = data.get("input", {})
                log.info("⏳ tool_start  name=%s  run=%s", name, run_id[:8])
                yield _sse("tool_start", {"call_id": run_id, "name": name, "input": tool_input})

            elif kind == "on_tool_end":
                output = data.get("output", "")
                if isinstance(output, ToolMessage):
                    output = output.content
                output_str = str(output)
                is_error = output_str.startswith("❌")
                log.info("%s tool_end  name=%s  len=%d", "❌" if is_error else "✅", name, len(output_str))
                yield _sse("tool_end", {
                    "call_id": run_id, "name": name,
                    "output": output_str[:3000], "is_error": is_error,
                })

            elif kind == "on_graph_interrupt":
                interrupts = data.get("value") or data.get("interrupts", [])
                if not isinstance(interrupts, (list, tuple)):
                    interrupts = [interrupts]
                for item in interrupts:
                    value = item.value if hasattr(item, "value") else item
                    if isinstance(value, dict) and value.get("type") == "tool_approval":
                        interrupt_found = True
                        log.info("⏸ tool_approval interrupt  tool=%s", value.get("tool_name"))
                        yield _sse("tool_approval", {
                            "tool_name": value["tool_name"],
                            "tool_args": value.get("tool_args", {}),
                            "tool_id":   value.get("tool_id", ""),
                        })

    except Exception as exc:
        err_str = str(exc)
        exc_type = type(exc).__name__
        if "interrupt" in err_str.lower() or "GraphInterrupt" in exc_type or "NodeInterrupt" in exc_type:
            log.info("⏸ Interrupt surfaced as exception — checking state for approval details")
        else:
            log.error("Stream error: %s", exc, exc_info=True)
            yield _sse("error", {"message": str(exc)})

    # In LangGraph 1.x, interrupt() ends astream_events normally without emitting
    # an event or raising an exception.  Always check state.interrupts after the
    # loop so we never miss a pending tool-approval interrupt.
    if not interrupt_found:
        try:
            state = await get_graph(provider, model).aget_state(config)
            for item in (state.interrupts if state else []) or []:
                value = item.value if hasattr(item, "value") else item
                if isinstance(value, dict) and value.get("type") == "tool_approval":
                    interrupt_found = True
                    log.info("⏸ tool_approval found in state  tool=%s", value.get("tool_name"))
                    yield _sse("tool_approval", {
                        "tool_name": value["tool_name"],
                        "tool_args": value.get("tool_args", {}),
                        "tool_id":   value.get("tool_id", ""),
                    })
        except Exception as state_exc:
            log.warning("Could not check state for interrupts: %s", state_exc)

    yield _sse("done", {"status": "awaiting_approval" if interrupt_found else "complete"})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/conversations/{conv_id}/message")
async def send_message(conv_id: str, req: SendMessageRequest):
    """Start a new turn: user sends a message → SSE stream of agent response."""
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    graph  = get_graph(req.provider, req.model)
    config = {"configurable": {"thread_id": conv_id}, "recursion_limit": 50}

    if conv["title"] == "New Chat" and req.message.strip():
        await update_conversation_title(conv_id, req.message.strip()[:60])

    await touch_conversation(conv_id)
    session_permissions = await _prepare_turn(graph, config, conv_id, req.provider, req.model)
    graph_input = {
        "messages": [HumanMessage(content=req.message)],
        "pending_tool_calls": [],
        "session_permissions": session_permissions,
    }

    return StreamingResponse(
        _stream_graph(graph_input, config, req.provider, req.model),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _truncate_after_last_human(graph, config: dict, *, drop_human: bool) -> int | None:
    """Remove the trailing turn from checkpoint state.

    Finds the last HumanMessage and removes everything after it (the assistant
    turn that followed). When *drop_human* is True the HumanMessage itself is
    removed too (used by edit, which re-sends a replacement).

    Returns the index of the last HumanMessage, or None if there are no
    human messages to act on.
    """
    state = await graph.aget_state(config)
    messages = state.values.get("messages", []) if state and state.values else []
    last_h = None
    for i, m in enumerate(messages):
        if isinstance(m, HumanMessage):
            last_h = i
    if last_h is None:
        return None
    start = last_h if drop_human else last_h + 1
    to_remove = [m for m in messages[start:] if getattr(m, "id", None)]
    if to_remove:
        await graph.aupdate_state(
            config, {"messages": [RemoveMessage(id=m.id) for m in to_remove]}
        )
    return last_h


@router.post("/conversations/{conv_id}/regenerate")
async def regenerate(conv_id: str, req: RegenerateRequest):
    """Discard the last assistant turn and re-generate from the last user message."""
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    graph  = get_graph(req.provider, req.model)
    config = {"configurable": {"thread_id": conv_id}, "recursion_limit": 50}

    if await _truncate_after_last_human(graph, config, drop_human=False) is None:
        raise HTTPException(status_code=400, detail="Nothing to regenerate")

    await touch_conversation(conv_id)
    session_permissions = await _prepare_turn(graph, config, conv_id, req.provider, req.model)
    graph_input = {"messages": [], "session_permissions": session_permissions}

    return StreamingResponse(
        _stream_graph(graph_input, config, req.provider, req.model),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/conversations/{conv_id}/edit")
async def edit_last_message(conv_id: str, req: EditMessageRequest):
    """Replace the last user message with new text and re-generate."""
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")

    graph  = get_graph(req.provider, req.model)
    config = {"configurable": {"thread_id": conv_id}, "recursion_limit": 50}

    if await _truncate_after_last_human(graph, config, drop_human=True) is None:
        raise HTTPException(status_code=400, detail="No message to edit")

    await touch_conversation(conv_id)
    session_permissions = await _prepare_turn(graph, config, conv_id, req.provider, req.model)
    graph_input = {
        "messages": [HumanMessage(content=req.message)],
        "pending_tool_calls": [],
        "session_permissions": session_permissions,
    }

    return StreamingResponse(
        _stream_graph(graph_input, config, req.provider, req.model),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/conversations/{conv_id}/resume")
async def resume_after_approval(conv_id: str, req: ResumeRequest):
    """Resume graph after tool approval/denial → new SSE stream."""
    conv = await get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    config     = {"configurable": {"thread_id": conv_id}, "recursion_limit": 50}
    resume_cmd = Command(resume={
        "action": req.action,
        "grant_session": req.grant_session,
        "approve_all_batch": req.approve_all_batch,
    })

    log.info("◀ Resume  conv=%s  model=%s/%s  action=%s", conv_id[:8], req.provider, req.model, req.action)

    return StreamingResponse(
        _stream_graph(resume_cmd, config, req.provider, req.model),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
