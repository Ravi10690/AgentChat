"""
Agent Chatbot — Chainlit Frontend
==================================
A Claude Code-like agent chatbot with:
  - File read/write/edit/delete tools
  - Web search
  - MCP connector support (auto-generates skill.md)
  - Tool approval UI (approve / deny / grant session permission)
  - Persistent conversation memory via LangGraph checkpointing
"""

import json
import os
import uuid
from pathlib import Path
from typing import Optional

import chainlit as cl
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.messages import AIMessage
from langgraph.types import Command

from agent.graph import build_graph, mcp_manager, rebuild_graph
from agent.tokens import count_tokens, token_stats, compact_messages
from agent.logger import get_logger
log = get_logger("app")

# ---------------------------------------------------------------------------
# Token / context limits (configurable via .env)
# ---------------------------------------------------------------------------
CONTEXT_TOKEN_LIMIT = int(os.getenv("CONTEXT_TOKEN_LIMIT", "128000"))
AUTO_COMPACT_THRESHOLD = float(os.getenv("AUTO_COMPACT_THRESHOLD", "80"))  # percent

load_dotenv()

# ---------------------------------------------------------------------------
# LLM factory — supports Anthropic and OpenAI
# ---------------------------------------------------------------------------

def create_llm():
    """Create LLM from available API keys in .env."""
    if os.getenv("ANTHROPIC_API_KEY"):
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            max_tokens=8096,
            streaming=True,
        )
    elif os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY"),
            streaming=True,
        )
    else:
        raise ValueError(
            "No LLM API key found.\n"
            "Set ANTHROPIC_API_KEY or OPENAI_API_KEY in your .env file."
        )


# Global singletons (rebuilt when MCP connectors change)
_llm = None
_graph = None
_checkpointer = None


def get_graph():
    global _llm, _graph, _checkpointer
    if _llm is None:
        _llm = create_llm()
    if _graph is None:
        _graph, _checkpointer = build_graph(_llm)
    return _graph


def invalidate_graph():
    """Force graph rebuild on next request (e.g. after MCP connector added)."""
    global _graph, _checkpointer
    _graph = None
    _checkpointer = None


# ---------------------------------------------------------------------------
# Chat lifecycle
# ---------------------------------------------------------------------------

@cl.on_chat_start
async def on_chat_start():
    """Set up a fresh chat session."""
    thread_id = str(uuid.uuid4())
    cl.user_session.set("thread_id", thread_id)
    cl.user_session.set("session_permissions", [])
    cl.user_session.set("pending_interrupt", None)

    log.info("═══ New session started  thread_id=%s", thread_id)

    # Note: We intentionally do NOT register commands via set_commands() here.
    # Chainlit's command palette intercepts Enter and requires a second keypress
    # to execute. Instead, commands are handled directly in on_message() for
    # single-Enter execution. Commands are listed in /help and the welcome message.

    try:
        get_graph()
        provider = "Anthropic Claude" if os.getenv("ANTHROPIC_API_KEY") else "OpenAI GPT"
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


# ---------------------------------------------------------------------------
# Main message handler
# ---------------------------------------------------------------------------

@cl.on_message
async def on_message(message: cl.Message):
    """Route incoming messages to commands or the agent."""
    # Chainlit 2.x sends slash commands via message.command (e.g. "help")
    # with optional args in message.content. Older-style typed "/help" also works.
    cmd_name = getattr(message, "command", None)
    content = message.content.strip()

    try:
        if cmd_name:
            # Reconstruct a full "/command [args]" string for the existing handlers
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


# ---------------------------------------------------------------------------
# Slash command router
# ---------------------------------------------------------------------------

async def handle_slash_command(command: str):
    """Dispatch /commands."""
    cmd = command.lower().split()[0]

    if cmd == "/mcp":
        await show_mcp_panel()
    elif cmd == "/clear":
        new_id = str(uuid.uuid4())
        cl.user_session.set("thread_id", new_id)
        cl.user_session.set("session_permissions", [])
        await cl.Message(
            content=f"🔄 Conversation cleared. New session: `{new_id[:8]}...`",
            author="System",
        ).send()
    elif cmd == "/permissions":
        perms = cl.user_session.get("session_permissions", [])
        if perms:
            plist = "\n".join(f"  - `{p}`" for p in perms)
            await cl.Message(
                content=f"🔐 **Session Permissions** (auto-approved):\n{plist}",
                author="System",
            ).send()
        else:
            await cl.Message(
                content="🔐 No session permissions set. Approve a tool with 'Grant Session Permission' to add one.",
                author="System",
            ).send()
    elif cmd == "/revoke":
        cl.user_session.set("session_permissions", [])
        await cl.Message(content="🔐 All session permissions revoked.", author="System").send()
    elif cmd == "/tools":
        await show_tools_list()
    elif cmd == "/compact":
        await handle_compact()
    elif cmd == "/tokens":
        await handle_tokens()
    elif cmd == "/help":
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
    else:
        await cl.Message(
            content=f"❓ Unknown command: `{command}`. Type `/help` for help.",
            author="System",
        ).send()


# ---------------------------------------------------------------------------
# Agent runner — streams tokens + handles interrupts
# ---------------------------------------------------------------------------

async def run_agent(
    user_input: str,
    thread_id: str,
    resume_command: Optional[Command] = None,
):
    """
    Stream the agent's response and handle tool-approval interrupts.

    If resume_command is given, we are resuming a paused graph rather than
    starting a new turn.
    """
    graph = get_graph()
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 50,
    }

    # Build graph input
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

    # Auto-compact if context is getting too large (skip on resume)
    if resume_command is None:
        await _auto_compact_if_needed(thread_id)

    # Streaming message bubble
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

            # Stream LLM tokens
            if kind == "on_chat_model_stream":
                chunk = data.get("chunk")
                if chunk and hasattr(chunk, "content"):
                    token = chunk.content
                    if isinstance(token, str) and token:
                        await msg.stream_token(token)
                    elif isinstance(token, list):
                        for block in token:
                            if isinstance(block, dict) and block.get("type") == "text":
                                await msg.stream_token(block.get("text", ""))

            # Tool started
            elif kind == "on_tool_start":
                tool_input = data.get("input", {})
                log.info("⏳ Tool START: %s  input=%s", name, tool_input)
                step = cl.Step(name=f"⏳ {name}", type="tool", show_input=True, parent_id=msg.id)
                step.input = json.dumps(tool_input, indent=2, default=str)
                await step.send()
                current_step = step
                current_step_tool_name = name

            # Tool finished
            elif kind == "on_tool_end":
                if current_step:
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
                    current_step = None
                    current_step_tool_name = None

            # Interrupt detected via event (some LangGraph versions)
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
            await cl.Message(
                content=f"❌ **Error:** {exc}",
                author="System",
            ).send()
            await msg.update()
            return

    # Always check graph state after stream ends — interrupt() often just
    # stops the stream silently without firing any event or exception.
    if not interrupt_shown:
        try:
            state = await graph.aget_state(config)
            if state.next:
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

    log.info("── run_agent complete  thread=%s", thread_id[:8])
    await msg.update()


async def _handle_interrupts(interrupts, thread_id: str, streaming_msg: cl.Message):
    """Process one or more interrupt objects."""
    if not interrupts:
        return

    # Normalise to a list
    if not isinstance(interrupts, (list, tuple)):
        interrupts = [interrupts]

    await streaming_msg.update()

    for item in interrupts:
        # Support both dict and Interrupt objects
        value = item.value if hasattr(item, "value") else item
        if isinstance(value, dict) and value.get("type") == "tool_approval":
            await show_tool_approval(value, thread_id)


# ---------------------------------------------------------------------------
# Tool approval UI
# ---------------------------------------------------------------------------

async def show_tool_approval(interrupt_data: dict, thread_id: str):
    """Render Approve / Deny / Grant-Session buttons for a tool call."""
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
# Action callbacks — button clicks
# ---------------------------------------------------------------------------

@cl.action_callback("approve_tool")
async def on_approve(action: cl.Action):
    await _resume_after_decision(action.payload)


@cl.action_callback("approve_session_tool")
async def on_approve_session(action: cl.Action):
    await _resume_after_decision(action.payload)


@cl.action_callback("deny_tool")
async def on_deny(action: cl.Action):
    await _resume_after_decision(action.payload)


async def _resume_after_decision(payload: dict):
    """Resume the graph after the user's approval decision."""
    thread_id = payload.get("thread_id") or cl.user_session.get("thread_id")
    tool_name = payload.get("tool_name", "")
    action = payload.get("action", "deny")
    grant_session = payload.get("grant_session", False)
    log.info("◀ User decision: %s  tool=%s  grant_session=%s", action, tool_name, grant_session)

    # Update session permissions
    if action == "approve" and grant_session:
        perms: list = cl.user_session.get("session_permissions", [])
        if tool_name not in perms:
            cl.user_session.set("session_permissions", perms + [tool_name])
        await cl.Message(
            content=f"🔐 **Session permission granted** for `{tool_name}` — it will auto-approve from now on.",
            author="System",
        ).send()

    # Feedback
    if action == "deny":
        await cl.Message(content=f"❌ Denied: `{tool_name}`", author="System").send()
    else:
        await cl.Message(content=f"✅ Approved: `{tool_name}`", author="System").send()

    # Resume the paused graph
    resume_cmd = Command(resume={"action": action, "grant_session": grant_session})
    await run_agent("", thread_id=thread_id, resume_command=resume_cmd)


# ---------------------------------------------------------------------------
# Token usage & context compaction
# ---------------------------------------------------------------------------

async def _get_current_messages(thread_id: str) -> list:
    """Read messages from the graph checkpoint for the given thread."""
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    state = await graph.aget_state(config)
    return list(state.values.get("messages", []))


def _format_bar(pct: float, width: int = 20) -> str:
    """Render a text progress bar."""
    filled = int(width * pct / 100)
    bar = "█" * filled + "░" * (width - filled)
    return f"[{bar}]"


async def handle_tokens():
    """Show token usage for the current conversation."""
    thread_id = cl.user_session.get("thread_id")
    messages = await _get_current_messages(thread_id)
    stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)

    bar = _format_bar(stats["percentage"])

    await cl.Message(
        content=(
            f"## 📊 Token Usage\n\n"
            f"```\n"
            f"{bar}  {stats['percentage']}%\n"
            f"```\n\n"
            f"| Metric | Value |\n"
            f"|--------|-------|\n"
            f"| **Used** | {stats['used']:,} tokens |\n"
            f"| **Limit** | {stats['limit']:,} tokens |\n"
            f"| **Remaining** | {stats['remaining']:,} tokens |\n"
            f"| **Messages** | {stats['message_count']} |\n\n"
            f"Auto-compact triggers at **{AUTO_COMPACT_THRESHOLD}%** "
            f"({int(CONTEXT_TOKEN_LIMIT * AUTO_COMPACT_THRESHOLD / 100):,} tokens).\n\n"
            f"_Set `CONTEXT_TOKEN_LIMIT` and `AUTO_COMPACT_THRESHOLD` in `.env` to adjust._"
        ),
        author="System",
    ).send()


async def handle_compact():
    """Manually compact the conversation context."""
    thread_id = cl.user_session.get("thread_id")
    messages = await _get_current_messages(thread_id)

    if len(messages) <= 5:
        await cl.Message(
            content="ℹ️ Conversation is too short to compact.",
            author="System",
        ).send()
        return

    before_stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)

    status = await cl.Message(
        content=f"📦 Compacting context ({before_stats['used']:,} tokens, {before_stats['message_count']} messages)...",
        author="System",
    ).send()

    llm = _llm
    if llm is None:
        llm = create_llm()

    new_messages = await compact_messages(messages, llm, keep_recent=4)
    after_stats = token_stats(new_messages, CONTEXT_TOKEN_LIMIT)

    # Write compacted messages back into the graph state
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(
        config,
        {"messages": new_messages},
    )

    saved = before_stats["used"] - after_stats["used"]
    bar = _format_bar(after_stats["percentage"])

    await cl.Message(
        content=(
            f"## 📦 Context Compacted\n\n"
            f"```\n"
            f"{bar}  {after_stats['percentage']}%\n"
            f"```\n\n"
            f"| | Before | After |\n"
            f"|---|--------|-------|\n"
            f"| **Tokens** | {before_stats['used']:,} | {after_stats['used']:,} |\n"
            f"| **Messages** | {before_stats['message_count']} | {after_stats['message_count']} |\n"
            f"| **Saved** | {saved:,} tokens | "
            f"{round((1 - after_stats['used']/before_stats['used'])*100) if before_stats['used'] else 0}% reduction |"
        ),
        author="System",
    ).send()


async def _auto_compact_if_needed(thread_id: str) -> bool:
    """Check token usage and auto-compact if above threshold. Returns True if compacted."""
    messages = await _get_current_messages(thread_id)
    stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)

    if stats["percentage"] < AUTO_COMPACT_THRESHOLD:
        return False

    log.info(
        "⚡ Auto-compact triggered: %.1f%% ≥ %.0f%% threshold (%d tokens)",
        stats["percentage"], AUTO_COMPACT_THRESHOLD, stats["used"],
    )

    await cl.Message(
        content=(
            f"⚡ **Auto-compacting** — context is at {stats['percentage']}% "
            f"({stats['used']:,}/{stats['limit']:,} tokens)"
        ),
        author="System",
    ).send()

    llm = _llm
    if llm is None:
        llm = create_llm()

    new_messages = await compact_messages(messages, llm, keep_recent=6)
    after_stats = token_stats(new_messages, CONTEXT_TOKEN_LIMIT)

    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(config, {"messages": new_messages})

    saved = stats["used"] - after_stats["used"]
    await cl.Message(
        content=(
            f"📦 Auto-compact done — saved {saved:,} tokens "
            f"({after_stats['used']:,} used, {after_stats['percentage']}%)"
        ),
        author="System",
    ).send()

    return True


# ---------------------------------------------------------------------------
# MCP connector UI
# ---------------------------------------------------------------------------

async def show_mcp_panel():
    """Display MCP connector status and instructions."""
    servers = mcp_manager.list_servers()

    if servers:
        rows = []
        for s in servers:
            names = ", ".join(f"`{t}`" for t in s["tool_names"]) or "_none_"
            rows.append(
                f"**{s['name']}** — `{s['command']} {' '.join(s['args'])}`\n"
                f"  {s['tool_count']} tool(s): {names}"
            )
        connected_block = "\n\n".join(rows)
    else:
        connected_block = "_No connectors yet._"

    await cl.Message(
        content=(
            f"## 🔌 MCP Connectors\n\n"
            f"### Connected\n{connected_block}\n\n"
            f"### Add a connector\n"
            f"```\n"
            f"/mcp-add <name> <command> [args...]\n"
            f"```\n\n"
            f"**Popular connectors:**\n"
            f"```\n"
            f"# GitHub\n"
            f"/mcp-add github npx @modelcontextprotocol/server-github\n\n"
            f"# Filesystem\n"
            f"/mcp-add files npx @modelcontextprotocol/server-filesystem ~/Documents\n\n"
            f"# SQLite\n"
            f"/mcp-add db uvx mcp-server-sqlite --db-path ~/mydb.sqlite\n\n"
            f"# Brave Search\n"
            f"/mcp-add brave npx @modelcontextprotocol/server-brave-search\n"
            f"```\n\n"
            f"A `skills/<name>/SKILL.md` file is auto-generated for each connector.\n\n"
            f"**Remove:** `/mcp-remove <name>`"
        ),
        author="System",
    ).send()


async def handle_mcp_add(command: str):
    """Handle /mcp-add <name> <cmd> [args...]"""
    parts = command.split()
    if len(parts) < 3:
        await cl.Message(
            content="❌ Usage: `/mcp-add <name> <command> [args...]`\n\nExample:\n`/mcp-add github npx @modelcontextprotocol/server-github`",
            author="System",
        ).send()
        return

    name, cmd, args = parts[1], parts[2], parts[3:]
    config = {"command": cmd, "args": args, "env": {}, "transport": "stdio"}

    status_msg = await cl.Message(
        content=f"🔌 Connecting **{name}**... (`{cmd} {' '.join(args)}`)",
        author="System",
    ).send()

    try:
        result = await mcp_manager.connect_server(name, config)
        invalidate_graph()

        tool_list = "\n".join(f"  - `{t}`" for t in result["tool_names"]) or "  - _none discovered_"
        await cl.Message(
            content=(
                f"✅ **{name}** connected! {result['tools_loaded']} tool(s) loaded.\n\n"
                f"{tool_list}\n\n"
                f"📝 Skill docs: `skills/{name}/SKILL.md`"
            ),
            author="System",
        ).send()
    except Exception as e:
        await cl.Message(
            content=(
                f"⚠️ **{name}** config saved but server couldn't be reached:\n`{e}`\n\n"
                f"The connector will activate once the MCP server is running. "
                f"A skill.md has been written with the configuration."
            ),
            author="System",
        ).send()


async def handle_mcp_remove(command: str):
    """Handle /mcp-remove <name>"""
    parts = command.split()
    if len(parts) < 2:
        await cl.Message(content="❌ Usage: `/mcp-remove <name>`", author="System").send()
        return

    name = parts[1]
    if mcp_manager.disconnect_server(name):
        invalidate_graph()
        await cl.Message(content=f"🔌 **{name}** disconnected.", author="System").send()
    else:
        await cl.Message(content=f"❌ No connector named `{name}`.", author="System").send()


# ---------------------------------------------------------------------------
# Tools list
# ---------------------------------------------------------------------------

async def show_tools_list():
    """Print all tools the agent can use."""
    from agent.tools.file_tools import FILE_TOOLS
    from agent.tools.web_search import WEB_TOOLS

    all_tools = FILE_TOOLS + WEB_TOOLS + mcp_manager.get_tools()
    sections = {
        "📄 File Tools": FILE_TOOLS,
        "🔍 Web Tools": WEB_TOOLS,
        "🔌 MCP Tools": mcp_manager.get_tools(),
    }

    lines = ["## 🔧 Available Tools\n"]
    for section_title, tools in sections.items():
        if tools:
            lines.append(f"### {section_title}")
            for t in tools:
                desc = (t.description or "")[:80].replace("\n", " ")
                lines.append(f"- **`{t.name}`** — {desc}")
            lines.append("")

    await cl.Message(content="\n".join(lines), author="System").send()
