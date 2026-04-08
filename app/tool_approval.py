"""
Tool-approval UI and Chainlit action callbacks.

show_tool_approval() renders the approve/deny buttons.
The three @cl.action_callback handlers receive the user's click and
resume the paused LangGraph graph via run_agent() — imported lazily
to avoid a circular dependency (agent_runner → tool_approval → agent_runner).
"""

import json

import chainlit as cl
from langgraph.types import Command

from agent.logger import get_logger

log = get_logger("tool_approval")


async def show_tool_approval(interrupt_data: dict, thread_id: str) -> None:
    """
    Render Approve / Approve+Remember / Deny action buttons for a tool call.

    Args:
        interrupt_data: Dict from the interrupt() payload containing
                        tool_name, tool_args, and tool_id.
        thread_id: Current session thread (forwarded to action payload so
                   callbacks know which graph to resume).
    """
    tool_name = interrupt_data.get("tool_name", "unknown_tool")
    tool_args = interrupt_data.get("tool_args", {})
    tool_id = interrupt_data.get("tool_id", "")

    args_json = json.dumps(tool_args, indent=2, default=str)
    payload_base = {
        "thread_id": thread_id,
        "tool_name": tool_name,
        "tool_id": tool_id,
    }

    await cl.Message(
        content=(
            f"### ⏸️ Tool Approval Required\n\n"
            f"**Tool:** `{tool_name}`\n\n"
            f"**Arguments:**\n```json\n{args_json}\n```"
        ),
        author="Agent",
        actions=[
            cl.Action(
                name="approve_tool",
                label="✅ Approve",
                payload={**payload_base, "action": "approve", "grant_session": False},
                description="Run this tool once",
            ),
            cl.Action(
                name="approve_session_tool",
                label="🔐 Approve + Remember for Session",
                payload={**payload_base, "action": "approve", "grant_session": True},
                description="Approve and auto-approve this tool for the rest of the session",
            ),
            cl.Action(
                name="deny_tool",
                label="❌ Deny",
                payload={**payload_base, "action": "deny", "grant_session": False},
                description="Block this tool call",
            ),
        ],
    ).send()


# ---------------------------------------------------------------------------
# Action callbacks — triggered by button clicks in the UI
# ---------------------------------------------------------------------------

@cl.action_callback("approve_tool")
async def on_approve(action: cl.Action) -> None:
    await _resume_after_decision(action.payload)


@cl.action_callback("approve_session_tool")
async def on_approve_session(action: cl.Action) -> None:
    await _resume_after_decision(action.payload)


@cl.action_callback("deny_tool")
async def on_deny(action: cl.Action) -> None:
    await _resume_after_decision(action.payload)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

async def _resume_after_decision(payload: dict) -> None:
    """
    Apply the user's approval decision and resume the paused graph.

    Lazy-imports run_agent to avoid a circular import with agent_runner.
    """
    # Lazy import to break the circular dependency
    from .agent_runner import run_agent

    thread_id = payload.get("thread_id") or cl.user_session.get("thread_id")
    tool_name = payload.get("tool_name", "")
    action = payload.get("action", "deny")
    grant_session = payload.get("grant_session", False)

    log.info(
        "◀ User decision: %s  tool=%s  grant_session=%s",
        action, tool_name, grant_session,
    )

    if action == "approve" and grant_session:
        perms: list = cl.user_session.get("session_permissions", [])
        if tool_name not in perms:
            cl.user_session.set("session_permissions", perms + [tool_name])
        await cl.Message(
            content=f"🔐 **Session permission granted** for `{tool_name}` — it will auto-approve from now on.",
            author="System",
        ).send()

    if action == "deny":
        await cl.Message(content=f"❌ Denied: `{tool_name}`", author="System").send()
    else:
        await cl.Message(content=f"✅ Approved: `{tool_name}`", author="System").send()

    resume_cmd = Command(resume={"action": action, "grant_session": grant_session})
    await run_agent("", thread_id=thread_id, resume_command=resume_cmd)
