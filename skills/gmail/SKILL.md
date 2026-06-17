# Skill: Gmail MCP Connector

> Auto-generated on 2026-06-17 17:50:38

## Overview

This skill provides access to the **gmail** MCP server, which exposes 18 tool(s) to the agent.

The agent should use these tools when the user's request involves gmail-related actions.

## Server Configuration

- **Server name:** `gmail`
- **Command:** `uv run python -m mcp_servers.gmail`
- **Transport:** `stdio`
- **Tools available:** 18

## When to Use This Skill

Use tools from this connector when the user asks about or wants to interact with **gmail**.

Key use cases:
- Any task that requires reading from or writing to gmail
- When the user mentions "gmail" explicitly
- When the user's intent matches the functionality of the tools below

## Available Tools

### `search_threads`
**Full tool name:** `gmail_search_threads`

**Description:** 
Search Gmail conversations and return matching threads.

Args:
    query:       Gmail search syntax (e.g. 'in:inbox', 'from:alice@x.com',
                 'is:unread', 'subject:invoice after:2024/01/01'). Default 'in:inbox'.
    max_results: Maximum threads to return (1–50). Default 10.


**Parameters:**
  - No parameters

### `get_thread`
**Full tool name:** `gmail_get_thread`

**Description:** 
Get every message in a conversation thread, oldest first.

Args:
    thread_id: The Gmail thread ID (shown by search_threads / get_email).


**Parameters:**
  - No parameters

### `get_email`
**Full tool name:** `gmail_get_email`

**Description:** 
Get the full content of a single message, including attachment names.

Args:
    message_id: The Gmail message ID (shown inside get_thread output).


**Parameters:**
  - No parameters

### `list_labels`
**Full tool name:** `gmail_list_labels`

**Description:** List all Gmail labels (system labels like INBOX, SENT plus custom labels).

**Parameters:**
  - No parameters

### `list_drafts`
**Full tool name:** `gmail_list_drafts`

**Description:** 
List saved drafts with their recipient and subject.

Args:
    max_results: Maximum drafts to return (1–50). Default 10.


**Parameters:**
  - No parameters

### `send_email`
**Full tool name:** `gmail_send_email`

**Description:** 
Send an email from the authenticated account.

Args:
    to:      Recipient address(es), comma-separated.
    subject: Subject line.
    body:    Body text.
    cc:      CC address(es), comma-separated (optional).
    bcc:     BCC address(es), comma-separated (optional).
    html:    Send body as HTML instead of plain text. Default False.


**Parameters:**
  - No parameters

### `reply_to_email`
**Full tool name:** `gmail_reply_to_email`

**Description:** 
Reply to a message, staying in the same thread.

Args:
    message_id: The message being replied to.
    body:       Reply body text.
    reply_all:  Also CC the original recipients. Default False.
    html:       Send body as HTML. Default False.


**Parameters:**
  - No parameters

### `mark_read`
**Full tool name:** `gmail_mark_read`

**Description:** Mark a message as read.

**Parameters:**
  - No parameters

### `mark_unread`
**Full tool name:** `gmail_mark_unread`

**Description:** Mark a message as unread.

**Parameters:**
  - No parameters

### `archive`
**Full tool name:** `gmail_archive`

**Description:** Archive a message (remove it from the inbox).

**Parameters:**
  - No parameters

### `star`
**Full tool name:** `gmail_star`

**Description:** 
Star or unstar a message.

Args:
    message_id: The Gmail message ID.
    starred:    True to star, False to unstar. Default True.


**Parameters:**
  - No parameters

### `set_label`
**Full tool name:** `gmail_set_label`

**Description:** 
Add or remove a custom label on a message (creates the label if needed).

Args:
    message_id: The Gmail message ID.
    label:      Label name (e.g. 'Receipts').
    add:        True to add the label, False to remove it. Default True.


**Parameters:**
  - No parameters

### `trash_email`
**Full tool name:** `gmail_trash_email`

**Description:** 
Move a message to Trash (recoverable for 30 days). This is how messages are deleted.

Args:
    message_id: The Gmail message ID.


**Parameters:**
  - No parameters

### `create_draft`
**Full tool name:** `gmail_create_draft`

**Description:** 
Create a draft email (saved, not sent until send_draft is called).

Args:
    to:      Recipient address(es), comma-separated.
    subject: Subject line.
    body:    Body text.
    cc:      CC address(es), comma-separated (optional).
    bcc:     BCC address(es), comma-separated (optional).
    html:    Save body as HTML. Default False.


**Parameters:**
  - No parameters

### `send_draft`
**Full tool name:** `gmail_send_draft`

**Description:** 
Send an existing draft.

Args:
    draft_id: The draft ID (from list_drafts / create_draft).


**Parameters:**
  - No parameters

### `delete_draft`
**Full tool name:** `gmail_delete_draft`

**Description:** 
Permanently delete a draft.

Args:
    draft_id: The draft ID (from list_drafts).


**Parameters:**
  - No parameters

### `create_label`
**Full tool name:** `gmail_create_label`

**Description:** 
Create a new custom label.

Args:
    name: Label name (e.g. 'Receipts', or 'Work/Projects' for nesting).


**Parameters:**
  - No parameters

### `delete_label`
**Full tool name:** `gmail_delete_label`

**Description:** 
Delete a custom label (does not delete the messages it was on).

Args:
    name: The label name to delete.


**Parameters:**
  - No parameters


## Usage Notes

- All tool names are prefixed with `gmail_` to avoid conflicts
- Tools require the MCP server to be running
- If a tool call fails, check that the server is properly configured
- Tool parameters marked as **required** must always be provided

## Error Handling

If tools from this connector fail:
1. Check that the server command is accessible in PATH
2. Verify any required API keys or credentials are set in environment variables
3. The server can be reconnected via the MCP connector panel in the sidebar

## Configuration Reference

```json
{
  "command": "uv",
  "args": [
    "run",
    "python",
    "-m",
    "mcp_servers.gmail"
  ],
  "transport": "stdio"
}
```
