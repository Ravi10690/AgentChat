"""
Token counting and context compaction utilities.

Provides:
  - count_tokens(messages) → int
  - compact_messages(messages, llm) → list  (summarise + keep recent)
"""

import tiktoken
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    BaseMessage,
)
from langchain_core.language_models import BaseChatModel

from .logger import get_logger

log = get_logger("tokens")

# cl100k_base works for GPT-4o and is a reasonable approximation for Claude
_ENC = tiktoken.get_encoding("cl100k_base")

COMPACT_SUMMARY_PROMPT = """\
You are a context compactor. Summarise the conversation so far into a concise \
but complete reference that preserves:
- Key facts, decisions, and conclusions
- File paths, code snippets, and commands that were discussed or used
- Tool calls that were made and their outcomes
- Any pending tasks or open questions

Write in bullet points. Be thorough but concise — this summary replaces the \
full conversation history, so nothing critical should be lost.

Conversation to summarise:
{conversation}"""


def _msg_text(msg: BaseMessage) -> str:
    """Extract the text content of any message type."""
    if isinstance(msg.content, str):
        return msg.content
    if isinstance(msg.content, list):
        return " ".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in msg.content
        )
    return str(msg.content)


def _msg_label(msg: BaseMessage) -> str:
    """Short label for a message type."""
    if isinstance(msg, HumanMessage):
        return "User"
    if isinstance(msg, AIMessage):
        return "Assistant"
    if isinstance(msg, ToolMessage):
        return f"Tool({msg.name})"
    if isinstance(msg, SystemMessage):
        return "System"
    return type(msg).__name__


def count_message_tokens(msg: BaseMessage) -> int:
    """Count tokens in a single message (content + tool_call overhead)."""
    text = _msg_text(msg)
    n = len(_ENC.encode(text))
    # Add overhead for tool calls in AIMessage
    if isinstance(msg, AIMessage) and msg.tool_calls:
        for tc in msg.tool_calls:
            n += len(_ENC.encode(str(tc.get("args", {}))))
            n += len(_ENC.encode(tc.get("name", "")))
    return n


def count_tokens(messages: list[BaseMessage]) -> int:
    """Count total tokens across all messages."""
    return sum(count_message_tokens(m) for m in messages)


def token_stats(messages: list[BaseMessage], limit: int) -> dict:
    """Return token usage stats."""
    used = count_tokens(messages)
    pct = (used / limit * 100) if limit > 0 else 0
    return {
        "used": used,
        "limit": limit,
        "percentage": round(pct, 1),
        "remaining": max(limit - used, 0),
        "message_count": len(messages),
    }


async def compact_messages(
    messages: list[BaseMessage],
    llm: BaseChatModel,
    keep_recent: int = 4,
) -> list[BaseMessage]:
    """
    Summarise older messages and keep the most recent ones intact.

    Returns a new message list: [SystemMessage(summary), ...recent messages]
    """
    if len(messages) <= keep_recent + 1:
        log.info("Too few messages (%d) to compact", len(messages))
        return messages

    # Split: everything except the last `keep_recent` messages gets summarised
    to_summarise = messages[:-keep_recent]
    to_keep = messages[-keep_recent:]

    # Build conversation text for the LLM
    convo_lines = []
    for msg in to_summarise:
        label = _msg_label(msg)
        text = _msg_text(msg)
        if text.strip():
            convo_lines.append(f"**{label}:** {text[:2000]}")

    conversation_text = "\n\n".join(convo_lines)
    before_tokens = count_tokens(messages)

    log.info(
        "Compacting: summarising %d messages (%d tokens), keeping %d recent",
        len(to_summarise),
        count_tokens(to_summarise),
        len(to_keep),
    )

    # Ask LLM to summarise
    prompt = COMPACT_SUMMARY_PROMPT.format(conversation=conversation_text)
    summary_response = await llm.ainvoke([HumanMessage(content=prompt)])
    summary_text = _msg_text(summary_response)

    # Build new message list
    summary_msg = SystemMessage(
        content=(
            "## Compacted Conversation Summary\n\n"
            "The earlier part of this conversation was summarised to save context. "
            "The summary below captures all key information:\n\n"
            f"{summary_text}"
        )
    )

    new_messages = [summary_msg] + list(to_keep)
    after_tokens = count_tokens(new_messages)

    log.info(
        "Compaction complete: %d → %d tokens (saved %d, %.0f%% reduction)",
        before_tokens,
        after_tokens,
        before_tokens - after_tokens,
        (1 - after_tokens / before_tokens) * 100 if before_tokens else 0,
    )

    return new_messages
