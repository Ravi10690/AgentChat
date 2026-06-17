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

from ..logger import get_logger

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
    """Count total tokens across all messages (includes SystemMessage)."""
    return sum(count_message_tokens(m) for m in messages)


def extract_llm_usage(messages: list[BaseMessage]) -> dict:
    """
    Sum actual token usage reported by the LLM from AIMessage.response_metadata.

    Supports Anthropic (input_tokens/output_tokens) and OpenAI (prompt_tokens/completion_tokens).
    Returns dict with input_tokens, output_tokens, total_tokens.
    """
    input_tokens = 0
    output_tokens = 0

    for msg in messages:
        if not isinstance(msg, AIMessage):
            continue
        meta = getattr(msg, "response_metadata", {}) or {}

        # Anthropic format
        usage = meta.get("usage", {})
        if usage:
            input_tokens += usage.get("input_tokens", 0)
            output_tokens += usage.get("output_tokens", 0)
            continue

        # OpenAI format
        token_usage = meta.get("token_usage", {})
        if token_usage:
            input_tokens += token_usage.get("prompt_tokens", 0)
            output_tokens += token_usage.get("completion_tokens", 0)

    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
    }


def token_stats(messages: list[BaseMessage], limit: int) -> dict:
    """Return token usage stats — tiktoken estimate + actual LLM counts."""
    # Tiktoken estimate (includes system messages)
    tiktoken_used = count_tokens(messages)
    pct = (tiktoken_used / limit * 100) if limit > 0 else 0

    # Actual counts from LLM response metadata
    llm_usage = extract_llm_usage(messages)

    return {
        # Tiktoken-based estimate
        "used": tiktoken_used,
        "limit": limit,
        "percentage": round(pct, 1),
        "remaining": max(limit - tiktoken_used, 0),
        "message_count": len(messages),
        # Actual LLM reported counts
        "llm_input_tokens": llm_usage["input_tokens"],
        "llm_output_tokens": llm_usage["output_tokens"],
        "llm_total_tokens": llm_usage["total_tokens"],
    }


async def compact_messages(
    messages: list[BaseMessage],
    llm: BaseChatModel,
    keep_recent: int = 1,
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
