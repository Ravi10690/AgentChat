"""
Token counting UI and context compaction.

Provides:
  - _get_current_messages()   — reads graph checkpoint for this thread
  - handle_tokens()           — /tokens command: shows usage stats
  - handle_compact()          — /compact command: manually compacts context
  - _auto_compact_if_needed() — called before each agent turn

All heavy lifting (tiktoken counting, LLM summarisation) is done by the
agent.tokens module; this module only owns the UI presentation layer.
"""

import chainlit as cl
from langchain_core.messages import SystemMessage as LCSystemMessage

from agent.graph import mcp_manager, SYSTEM_PROMPT
from agent.logger import get_logger
from agent.tokens import count_message_tokens, token_stats, compact_messages
from .config import CONTEXT_TOKEN_LIMIT, AUTO_COMPACT_THRESHOLD
from .graph_manager import get_graph, get_llm

log = get_logger("context_manager")


# ---------------------------------------------------------------------------
# Graph state access
# ---------------------------------------------------------------------------

async def _get_current_messages(thread_id: str) -> list:
    """Read messages from the LangGraph checkpoint for this thread."""
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    state = await graph.aget_state(config)
    return list(state.values.get("messages", []))


# ---------------------------------------------------------------------------
# /tokens command
# ---------------------------------------------------------------------------

async def handle_tokens() -> None:
    """Display token usage statistics for the current conversation."""
    thread_id = cl.user_session.get("thread_id")
    messages = await _get_current_messages(thread_id)

    mcp_context = mcp_manager.get_all_skills_context()
    system_content = SYSTEM_PROMPT.format(
        mcp_context=f"\n{mcp_context}" if mcp_context else ""
    )
    system_msg = LCSystemMessage(content=system_content)
    system_tokens = count_message_tokens(system_msg)

    stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)
    total_with_system = stats["used"] + system_tokens
    total_pct = (
        round(total_with_system / CONTEXT_TOKEN_LIMIT * 100, 1)
        if CONTEXT_TOKEN_LIMIT > 0
        else 0
    )
    bar = _format_bar(total_pct)

    llm_section = _build_llm_section(stats)

    await cl.Message(
        content=(
            f"## 📊 Token Usage\n\n"
            f"```\n{bar}  {total_pct}%\n```\n\n"
            f"### 📐 Tiktoken Estimate _(cl100k_base)_\n\n"
            f"| Metric | Tokens | % of Limit |\n"
            f"|--------|--------|------------|\n"
            f"| **System message** | {system_tokens:,} | {round(system_tokens / CONTEXT_TOKEN_LIMIT * 100, 1)}% |\n"
            f"| **Conversation** | {stats['used']:,} | {stats['percentage']}% |\n"
            f"| **Total** | {total_with_system:,} | {total_pct}% |\n"
            f"| **Remaining** | {max(CONTEXT_TOKEN_LIMIT - total_with_system, 0):,} | — |\n"
            f"| **Messages** | {stats['message_count']} msgs | — |"
            f"{llm_section}\n"
            f"Auto-compact triggers at **{AUTO_COMPACT_THRESHOLD}%** "
            f"({int(CONTEXT_TOKEN_LIMIT * AUTO_COMPACT_THRESHOLD / 100):,} tokens).\n\n"
            f"_Set `CONTEXT_TOKEN_LIMIT` and `AUTO_COMPACT_THRESHOLD` in `.env` to adjust._"
        ),
        author="System",
    ).send()


# ---------------------------------------------------------------------------
# /compact command
# ---------------------------------------------------------------------------

async def handle_compact() -> None:
    """Manually compact the conversation context via LLM summarisation."""
    thread_id = cl.user_session.get("thread_id")
    messages = await _get_current_messages(thread_id)

    if len(messages) <= 5:
        await cl.Message(
            content="ℹ️ Conversation is too short to compact.",
            author="System",
        ).send()
        return

    before_stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)
    await cl.Message(
        content=(
            f"📦 Compacting context "
            f"({before_stats['used']:,} tokens, {before_stats['message_count']} messages)..."
        ),
        author="System",
    ).send()

    new_messages = await compact_messages(messages, get_llm(), keep_recent=1)
    after_stats = token_stats(new_messages, CONTEXT_TOKEN_LIMIT)

    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(config, {"messages": new_messages})

    saved = before_stats["used"] - after_stats["used"]
    bar = _format_bar(after_stats["percentage"])
    reduction = (
        round((1 - after_stats["used"] / before_stats["used"]) * 100)
        if before_stats["used"]
        else 0
    )

    await cl.Message(
        content=(
            f"## 📦 Context Compacted\n\n"
            f"```\n{bar}  {after_stats['percentage']}%\n```\n\n"
            f"| | Before | After |\n"
            f"|---|--------|-------|\n"
            f"| **Tokens** | {before_stats['used']:,} | {after_stats['used']:,} |\n"
            f"| **Messages** | {before_stats['message_count']} | {after_stats['message_count']} |\n"
            f"| **Saved** | {saved:,} tokens | {reduction}% reduction |"
        ),
        author="System",
    ).send()


# ---------------------------------------------------------------------------
# Auto-compact (called before each agent turn)
# ---------------------------------------------------------------------------

async def _auto_compact_if_needed(thread_id: str) -> bool:
    """Auto-compact if token usage exceeds AUTO_COMPACT_THRESHOLD. Returns True if compacted."""
    messages = await _get_current_messages(thread_id)
    stats = token_stats(messages, CONTEXT_TOKEN_LIMIT)

    if stats["percentage"] < AUTO_COMPACT_THRESHOLD:
        return False

    log.info(
        "⚡ Auto-compact triggered: %.1f%% ≥ %.0f%% threshold (%d tokens)",
        stats["percentage"],
        AUTO_COMPACT_THRESHOLD,
        stats["used"],
    )

    await cl.Message(
        content=(
            f"⚡ **Auto-compacting** — context is at {stats['percentage']}% "
            f"({stats['used']:,}/{stats['limit']:,} tokens)"
        ),
        author="System",
    ).send()

    new_messages = await compact_messages(messages, get_llm(), keep_recent=6)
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
# Private formatting helpers
# ---------------------------------------------------------------------------

def _format_bar(pct: float, width: int = 20) -> str:
    filled = int(width * pct / 100)
    return "[" + "█" * filled + "░" * (width - filled) + "]"


def _build_llm_section(stats: dict) -> str:
    if stats["llm_total_tokens"] <= 0:
        return "\n_No LLM token metadata available yet — send a message first._\n"

    llm_pct_in = round(stats["llm_input_tokens"] / CONTEXT_TOKEN_LIMIT * 100, 1)
    llm_pct_out = round(stats["llm_output_tokens"] / CONTEXT_TOKEN_LIMIT * 100, 1)
    llm_pct_total = round(stats["llm_total_tokens"] / CONTEXT_TOKEN_LIMIT * 100, 1)

    return (
        f"\n### 🤖 Actual LLM Token Counts\n"
        f"_(summed from API response metadata across all turns)_\n\n"
        f"| Type | Tokens | % of Limit |\n"
        f"|------|--------|------------|\n"
        f"| **Input (prompt)** | {stats['llm_input_tokens']:,} | {llm_pct_in}% |\n"
        f"| **Output (completion)** | {stats['llm_output_tokens']:,} | {llm_pct_out}% |\n"
        f"| **Total** | {stats['llm_total_tokens']:,} | {llm_pct_total}% |\n"
    )
