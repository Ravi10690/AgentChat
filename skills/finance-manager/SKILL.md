# Skill: Finance-Manager MCP Connector

> Auto-generated on 2026-06-17 17:50:40

## Overview

This skill provides access to the **finance-manager** MCP server, which exposes 10 tool(s) to the agent.

The agent should use these tools when the user's request involves finance-manager-related actions.

## Server Configuration

- **Server name:** `finance-manager`
- **Command:** ``
- **Transport:** `stdio`
- **Tools available:** 10

## When to Use This Skill

Use tools from this connector when the user asks about or wants to interact with **finance-manager**.

Key use cases:
- Any task that requires reading from or writing to finance-manager
- When the user mentions "finance-manager" explicitly
- When the user's intent matches the functionality of the tools below

## Available Tools

### `get_reference`
**Full tool name:** `finance-manager_get_reference`

**Description:** Get all lookup data needed to resolve names to IDs before a mutation: active categories, subcategories, payment methods and accounts. Call this once before add_transaction/update_transaction — NEVER guess IDs.

**Parameters:**
  - No parameters

### `query_transactions`
**Full tool name:** `finance-manager_query_transactions`

**Description:** Search/list transactions with optional filters (month, start_date/end_date, category_id, payment_method_id, type, keyword, limit). Set "aggregate" for server-side totals instead of raw rows: "by_category" (expense-only unless a type is given), "by_payment_method", "by_month" (income/expense/net per month), or "totals". Prefer an aggregate for "how much did I spend" questions.

**Parameters:**
  - No parameters

### `get_summary`
**Full tool name:** `finance-manager_get_summary`

**Description:** Get the financial snapshot: net_worth (headline) with its breakdown (cash_on_hand, card_debt, loans_owed, lent_out), lifetime and current-month income/expense (net of refunds), and current-month budget status. balance = cash on hand (assets only); net_worth = cash − card debt − loans owed + lent out.

**Parameters:**
  - No parameters

### `add_transaction`
**Full tool name:** `finance-manager_add_transaction`

**Description:** Add a financial transaction. Always call get_reference first to get valid IDs. ACCRUAL model: a credit-card purchase is an expense on its date (do NOT also log the bill payment as an expense — that is a transfer). REFUND: when money is credited back / an item is returned, set is_refund=true (type must be "expense") and, when possible, refund_of_transaction_id to the original purchase — a refund nets against that category and is NEVER income. DEBT: borrowing/lending/repaying principal is handled via the debts feature, not here.

**Parameters:**
  - No parameters

### `update_transaction`
**Full tool name:** `finance-manager_update_transaction`

**Description:** Update an existing transaction by transaction_id

**Parameters:**
  - No parameters

### `delete_transaction`
**Full tool name:** `finance-manager_delete_transaction`

**Description:** Delete a transaction by transaction_id

**Parameters:**
  - No parameters

### `add_category`
**Full tool name:** `finance-manager_add_category`

**Description:** Create a new transaction category

**Parameters:**
  - No parameters

### `add_subcategory`
**Full tool name:** `finance-manager_add_subcategory`

**Description:** Create a subcategory under an existing category

**Parameters:**
  - No parameters

### `add_payment_method`
**Full tool name:** `finance-manager_add_payment_method`

**Description:** Add a new payment method (e.g. cash, credit card, UPI)

**Parameters:**
  - No parameters

### `update_opening_balance`
**Full tool name:** `finance-manager_update_opening_balance`

**Description:** Update the opening/starting balance for cumulative calculations

**Parameters:**
  - No parameters


## Usage Notes

- All tool names are prefixed with `finance-manager_` to avoid conflicts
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
  "url": "https://finapp.extraitem123.workers.dev/mcp",
  "headers": {
    "Authorization": "Bearer fmcp_wckZmdQkWs7h7jJw3XHsRrWlBBAW_9RO6pOnTDYTi28"
  }
}
```
