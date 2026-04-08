"""
Chainlit chat lifecycle handlers.

Responsible only for session setup and teardown — nothing else.
The welcome message, thread_id allocation, and MCP server loading
all live here so the message-handling layer stays clean.
"""

import os
import uuid

import chainlit as cl
from chainlit.types import ThreadDict

from agent.graph import mcp_manager
from agent.logger import get_logger
from .config import SLASH_COMMANDS
from .graph_manager import get_graph

log = get_logger("session")


@cl.on_chat_start
async def on_chat_start() -> None:
    """Initialise a fresh chat session."""
    thread_id = str(uuid.uuid4())
    cl.user_session.set("thread_id", thread_id)
    cl.user_session.set("session_permissions", [])
    cl.user_session.set("pending_interrupt", None)

    log.info("═══ New session started  thread_id=%s", thread_id)

    await cl.context.emitter.set_commands(SLASH_COMMANDS)

    try:
        await mcp_manager.load_saved_servers()
        get_graph()
        provider = _detect_provider()
        log.info("LLM provider: %s", provider)
    except Exception as e:
        await cl.Message(
            content=f"⚠️ **Setup Error**\n\n```\n{e}\n```\n\nCheck your `.env` file.",
            author="System",
        ).send()
        return

    await cl.Message(
        content=(
            f"# 🤖 Agent Chatbot\n\n"
            f"**Provider:** {provider}  |  **Memory:** Enabled  |  **Session:** `{thread_id[:8]}...`\n\n"
            "**Capabilities:**\n"
            "- 📄 File operations — read, write, edit, delete files\n"
            "- 🔍 Web search — find current information\n"
            "- 🔌 MCP connectors — GitHub, Slack, databases, and more\n\n"
            "⚠️ **I'll ask your permission before running any tool.**  \n"
            "You can approve once, or grant permission for the whole session.\n\n"
            "---\n"
            "**Commands:** `/help` `/tools` `/tokens` `/compact` `/mcp` `/permissions` `/revoke` `/clear`"
        ),
        author="Agent",
    ).send()


@cl.on_chat_resume
async def on_chat_resume(thread: ThreadDict) -> None:
    """
    Called on WebSocket reconnect instead of on_chat_start.

    Session metadata (thread_id, session_permissions) is restored
    automatically by Chainlit from the stored thread metadata.
    """
    thread_id = cl.user_session.get("thread_id")
    log.info("═══ Session resumed  thread_id=%s", thread_id)
    await cl.context.emitter.set_commands(SLASH_COMMANDS)
    try:
        await mcp_manager.load_saved_servers()
        get_graph()
    except Exception as e:
        await cl.Message(
            content=f"⚠️ **Setup Error on resume**\n\n```\n{e}\n```",
            author="System",
        ).send()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _detect_provider() -> str:
    """Return a human-readable name for the active LLM provider."""
    if os.getenv("ANTHROPIC_API_KEY"):
        return "Anthropic Claude"
    if os.getenv("OLLAMA_API_KEY"):
        return "Ollama"
    return "OpenAI GPT"
