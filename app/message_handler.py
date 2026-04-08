"""
Chainlit message handler and slash-command router.

on_message() is the single entry point for all incoming user messages.
It routes slash commands to their dedicated handlers and forwards
regular text to the agent runner.

handle_slash_command() is intentionally kept here (not split further)
because all inline commands (/help, /clear, /permissions, /revoke) are
trivial one-liners that don't justify their own modules.
"""

import uuid

import chainlit as cl

from agent.logger import get_logger
from .agent_runner import run_agent
from .context_manager import handle_compact, handle_tokens
from .mcp_ui import handle_mcp_add, handle_mcp_remove, show_mcp_panel
from .tools_ui import show_tools_list

log = get_logger("message_handler")


@cl.on_message
async def on_message(message: cl.Message) -> None:
    """Route incoming messages to slash commands or the agent."""
    # Chainlit 2.x sends slash commands via message.command (e.g. "help")
    # with optional args in message.content. Typed "/help" also works.
    cmd_name = getattr(message, "command", None)
    content = message.content.strip()

    try:
        if cmd_name:
            full_command = f"/{cmd_name}" + (f" {content}" if content else "")
            log.info("◀ Slash command (command field): %s", full_command)
            if cmd_name.startswith("mcp-add"):
                await handle_mcp_add(full_command)
            elif cmd_name.startswith("mcp-remove"):
                await handle_mcp_remove(full_command)
            else:
                await handle_slash_command(full_command)
        elif content.startswith("/mcp-add "):
            log.info("◀ Slash command (content): %s", content)
            await handle_mcp_add(content)
        elif content.startswith("/mcp-remove "):
            log.info("◀ Slash command (content): %s", content)
            await handle_mcp_remove(content)
        elif content.startswith("/"):
            log.info("◀ Slash command (content): %s", content)
            await handle_slash_command(content)
        else:
            thread_id = cl.user_session.get("thread_id")
            log.info("◀ User message  thread=%s  len=%d", thread_id[:8], len(content))
            await run_agent(content, thread_id)
    except Exception as exc:
        log.error("on_message error: %s", exc, exc_info=True)
        await cl.Message(content=f"❌ **Error:** {exc}", author="System").send()


async def handle_slash_command(command: str) -> None:
    """Dispatch /commands to their handlers."""
    cmd = command.lower().split()[0]

    if cmd == "/help":
        await _show_help()
    elif cmd == "/mcp":
        await show_mcp_panel()
    elif cmd == "/tools":
        await show_tools_list()
    elif cmd == "/tokens":
        await handle_tokens()
    elif cmd == "/compact":
        await handle_compact()
    elif cmd == "/clear":
        await _handle_clear()
    elif cmd == "/permissions":
        await _handle_permissions()
    elif cmd == "/revoke":
        await _handle_revoke()
    else:
        await cl.Message(
            content=f"❓ Unknown command: `{command}`. Type `/help` for help.",
            author="System",
        ).send()


# ---------------------------------------------------------------------------
# Inline command implementations (too small to deserve their own modules)
# ---------------------------------------------------------------------------

async def _show_help() -> None:
    await cl.Message(
        content=(
            "## Commands\n\n"
            "- `/help` — Show this help\n"
            "- `/tools` — List all available tools\n"
            "- `/tokens` — Show token usage (count & percentage)\n"
            "- `/compact` — Summarise & shorten conversation context\n"
            "- `/mcp` — Manage MCP connectors\n"
            "- `/mcp-add <name> <cmd> [args]` — Connect an MCP server\n"
            "- `/mcp-remove <name>` — Disconnect an MCP server\n"
            "- `/permissions` — Show session-granted permissions\n"
            "- `/revoke` — Revoke all session permissions\n"
            "- `/clear` — Start a new conversation"
        ),
        author="System",
    ).send()


async def _handle_clear() -> None:
    new_id = str(uuid.uuid4())
    cl.user_session.set("thread_id", new_id)
    cl.user_session.set("session_permissions", [])
    await cl.Message(
        content=f"🔄 Conversation cleared. New session: `{new_id[:8]}...`",
        author="System",
    ).send()


async def _handle_permissions() -> None:
    perms = cl.user_session.get("session_permissions", [])
    if perms:
        plist = "\n".join(f"  - `{p}`" for p in perms)
        await cl.Message(
            content=f"🔐 **Session Permissions** (auto-approved):\n{plist}",
            author="System",
        ).send()
    else:
        await cl.Message(
            content=(
                "🔐 No session permissions set. "
                "Approve a tool with 'Grant Session Permission' to add one."
            ),
            author="System",
        ).send()


async def _handle_revoke() -> None:
    cl.user_session.set("session_permissions", [])
    await cl.Message(
        content="🔐 All session permissions revoked.",
        author="System",
    ).send()
