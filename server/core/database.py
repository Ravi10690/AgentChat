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


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(_CREATE_CONVERSATIONS)
        await db.execute(_CREATE_CONNECTOR_TOKENS)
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
