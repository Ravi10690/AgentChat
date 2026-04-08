"""
Agent execution layer.

run_agent() streams the LangGraph response to the Chainlit UI and detects
interrupt() pauses so the tool-approval UI can take over.

_handle_interrupts() normalises interrupt data and delegates to the
tool_approval module — imported lazily to avoid a circular dependency
(tool_approval → run_agent → tool_approval).
"""

import json
from typing import Optional

import chainlit as cl
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.types import Command

from agent.logger import get_logger
from .graph_manager import get_graph
from .context_manager import _auto_compact_if_needed

log = get_logger("agent_runner")


async def run_agent(
    user_input: str,
    thread_id: str,
    resume_command: Optional[Command] = None,
) -> None:
    """
    Stream the agent's response and handle tool-approval interrupts.

    Args:
        user_input: The user's message text (ignored when resuming).
        thread_id: LangGraph thread identifier for the current session.
        resume_command: When set, resumes a paused graph instead of starting
                        a new turn.
    """
    graph = get_graph()
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 50,
    }

    if resume_command is not None:
        graph_input = resume_command
    else:
        session_permissions = cl.user_session.get("session_permissions", [])
        graph_input = {
            "messages": [HumanMessage(content=user_input)],
            "pending_tool_calls": [],
            "session_permissions": session_permissions,
        }

    log.info("── run_agent  thread=%s  resume=%s", thread_id[:8], resume_command is not None)

    if resume_command is None:
        await _auto_compact_if_needed(thread_id)

    msg = cl.Message(content="", author="Agent")
    await msg.send()

    current_step: Optional[cl.Step] = None
    current_step_tool_name: Optional[str] = None
    interrupt_shown = False

    try:
        async for event in graph.astream_events(graph_input, config=config, version="v2"):
            kind = event["event"]
            name = event.get("name", "")
            data = event.get("data", {})

            if kind == "on_chat_model_stream":
                await _stream_llm_token(msg, data)

            elif kind == "on_tool_start":
                current_step, current_step_tool_name = await _on_tool_start(
                    name, data, msg
                )

            elif kind == "on_tool_end":
                current_step, current_step_tool_name = await _on_tool_end(
                    name, data, current_step, current_step_tool_name
                )

            elif kind == "on_graph_interrupt":
                log.info("⏸ Graph interrupt event received")
                interrupts = data.get("value") or data.get("interrupts", [])
                await _handle_interrupts(interrupts, thread_id, msg)
                interrupt_shown = True

    except Exception as exc:
        err = str(exc)
        if "interrupt" in err.lower() or "GraphInterrupt" in type(exc).__name__:
            log.info("⏸ Interrupt surfaced as exception")
        else:
            log.error("Agent error  thread=%s: %s", thread_id[:8], exc, exc_info=True)
            await cl.Message(content=f"❌ **Error:** {exc}", author="System").send()
            await msg.update()
            return

    # LangGraph's interrupt() often stops the stream silently without emitting
    # an event or raising — always check the graph state after the stream ends.
    if not interrupt_shown:
        await _check_state_for_interrupts(graph, config, thread_id, msg)

    log.info("── run_agent complete  thread=%s", thread_id[:8])
    await msg.update()


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

async def _stream_llm_token(msg: cl.Message, data: dict) -> None:
    chunk = data.get("chunk")
    if not chunk or not hasattr(chunk, "content"):
        return
    token = chunk.content
    if isinstance(token, str) and token:
        await msg.stream_token(token)
    elif isinstance(token, list):
        for block in token:
            if isinstance(block, dict) and block.get("type") == "text":
                await msg.stream_token(block.get("text", ""))


async def _on_tool_start(
    name: str,
    data: dict,
    parent_msg: cl.Message,
) -> tuple[cl.Step, str]:
    tool_input = data.get("input", {})
    log.info("⏳ Tool START: %s  input=%s", name, tool_input)
    step = cl.Step(name=f"⏳ {name}", type="tool", show_input=True, parent_id=parent_msg.id)
    step.input = json.dumps(tool_input, indent=2, default=str)
    await step.send()
    return step, name


async def _on_tool_end(
    name: str,
    data: dict,
    current_step: Optional[cl.Step],
    current_step_tool_name: Optional[str],
) -> tuple[None, None]:
    if not current_step:
        return None, None
    output = data.get("output", "")
    if isinstance(output, ToolMessage):
        output = output.content
    output_str = str(output)
    is_error = output_str.startswith("❌")
    status_emoji = "❌" if is_error else "✅"
    log.info("%s Tool END:   %s  output_len=%d", status_emoji, name, len(output_str))
    log.debug("  Tool output: %s", output_str[:500])
    current_step.name = f"{status_emoji} {current_step_tool_name}"
    current_step.output = output_str[:3000]
    await current_step.update()
    return None, None


async def _handle_interrupts(
    interrupts,
    thread_id: str,
    streaming_msg: cl.Message,
) -> None:
    """Normalise and dispatch interrupt objects to the approval UI."""
    if not interrupts:
        return
    # Lazy import breaks the circular dependency with tool_approval
    from .tool_approval import show_tool_approval

    if not isinstance(interrupts, (list, tuple)):
        interrupts = [interrupts]

    await streaming_msg.update()

    for item in interrupts:
        value = item.value if hasattr(item, "value") else item
        if isinstance(value, dict) and value.get("type") == "tool_approval":
            await show_tool_approval(value, thread_id)


async def _check_state_for_interrupts(
    graph,
    config: dict,
    thread_id: str,
    msg: cl.Message,
) -> None:
    try:
        state = await graph.aget_state(config)
        if not state.next:
            return
        log.info("⏸ Graph paused — next nodes: %s", list(state.next))
        all_interrupts = []
        for task in (state.tasks or []):
            if hasattr(task, "interrupts") and task.interrupts:
                all_interrupts.extend(task.interrupts)
        if all_interrupts:
            await _handle_interrupts(all_interrupts, thread_id, msg)
        else:
            log.warning("Graph paused but no interrupt data found in tasks")
    except Exception as inner:
        log.warning("Could not read graph state: %s", inner)
