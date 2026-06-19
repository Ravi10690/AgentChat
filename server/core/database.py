"""
SQLite database for conversation metadata.

This file manages the conversations table (id, title, timestamps).
LangGraph message history is persisted separately by AsyncSqliteSaver
in the same chatbot.db file (tables: checkpoints, writes).
"""

import time
import uuid
import aiosqlite

DB_PATH = "chatbot.db"

_CREATE_CONVERSATIONS = """
CREATE TABLE IF NOT EXISTS conversations (
    id      TEXT PRIMARY KEY,
    title   TEXT NOT NULL DEFAULT 'New Chat',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
)
"""

_CREATE_CONNECTOR_TOKENS = """
CREATE TABLE IF NOT EXISTS connector_tokens (
    name          TEXT PRIMARY KEY,
    provider      TEXT,
    access_token  TEXT NOT NULL,
    refresh_token TEXT NOT NULL,
    expires_at    INTEGER NOT NULL,
    scopes        TEXT,
    needs_reauth  INTEGER NOT NULL DEFAULT 0
)
"""

_CREATE_CUSTOM_CONNECTORS = """
CREATE TABLE IF NOT EXISTS custom_connectors (
    name          TEXT PRIMARY KEY,
    label         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    mcp_url       TEXT NOT NULL,
    transport     TEXT NOT NULL DEFAULT 'http',
    auth_url      TEXT NOT NULL,
    token_url     TEXT NOT NULL,
    client_id     TEXT NOT NULL,
    client_secret TEXT NOT NULL DEFAULT '',
    scopes        TEXT NOT NULL DEFAULT '',
    created_at    REAL NOT NULL
)
"""


_CREATE_OAUTH_STATES = """
CREATE TABLE IF NOT EXISTS oauth_states (
    state          TEXT PRIMARY KEY,
    connector_name TEXT NOT NULL,
    code_verifier  TEXT NOT NULL DEFAULT '',
    created_at     REAL NOT NULL
)
"""


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(_CREATE_CONVERSATIONS)
        await db.execute(_CREATE_CONNECTOR_TOKENS)
        await db.execute(_CREATE_CUSTOM_CONNECTORS)
        await db.execute(_CREATE_OAUTH_STATES)
        # Migrate pre-existing DBs that lack the needs_reauth column
        try:
            await db.execute(
                "ALTER TABLE connector_tokens ADD COLUMN needs_reauth INTEGER NOT NULL DEFAULT 0"
            )
        except Exception:
            pass  # column already exists
        await db.commit()


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

async def create_conversation(title: str = "New Chat") -> dict:
    now = time.time()
    conv_id = str(uuid.uuid4())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?,?,?,?)",
            (conv_id, title, now, now),
        )
        await db.commit()
    return {"id": conv_id, "title": title, "created_at": now, "updated_at": now}


async def list_conversations() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM conversations ORDER BY updated_at DESC"
        ) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_conversation(conv_id: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM conversations WHERE id=?", (conv_id,)
        ) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def update_conversation_title(conv_id: str, title: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE conversations SET title=?, updated_at=? WHERE id=?",
            (title, time.time(), conv_id),
        )
        await db.commit()


async def touch_conversation(conv_id: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?",
            (time.time(), conv_id),
        )
        await db.commit()


async def delete_conversation(conv_id: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
        await db.commit()


# ---------------------------------------------------------------------------
# OAuth CSRF state (anti-CSRF `state` + PKCE verifier, single-use, TTL'd)
# ---------------------------------------------------------------------------

async def save_oauth_state(state: str, connector_name: str, code_verifier: str = "") -> None:
    """Store a pending OAuth `state` with its PKCE verifier and target connector."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO oauth_states "
            "(state, connector_name, code_verifier, created_at) VALUES (?,?,?,?)",
            (state, connector_name, code_verifier, time.time()),
        )
        await db.commit()


async def pop_oauth_state(state: str, max_age: float = 600.0) -> dict | None:
    """Consume an OAuth `state` (single-use). Returns the row, or None if the
    state is unknown or older than *max_age* seconds."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM oauth_states WHERE state=?", (state,)
        ) as cur:
            row = await cur.fetchone()
        if row is not None:
            await db.execute("DELETE FROM oauth_states WHERE state=?", (state,))
            await db.commit()
    if not row:
        return None
    d = dict(row)
    if time.time() - d["created_at"] > max_age:
        return None
    return d
