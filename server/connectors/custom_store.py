"""CRUD for user-added custom OAuth MCP connectors."""

import time
from typing import Optional

import aiosqlite

from ..core import database as _db
from ..core.crypto import encrypt, decrypt

_COLUMNS = (
    "name", "label", "description", "mcp_url", "transport",
    "auth_url", "token_url", "client_id", "client_secret", "scopes",
)


def _decrypt_row(d: dict) -> dict:
    if "client_secret" in d:
        d["client_secret"] = decrypt(d["client_secret"])
    return d


async def save_custom_connector(defn: dict) -> None:
    """Upsert a custom connector definition (created_at set on first insert)."""
    defn = {**defn, "client_secret": encrypt(defn.get("client_secret", ""))}
    values = [defn[c] for c in _COLUMNS] + [time.time()]
    placeholders = ", ".join("?" for _ in range(len(_COLUMNS) + 1))
    updates = ", ".join(f"{c} = excluded.{c}" for c in _COLUMNS if c != "name")
    async with aiosqlite.connect(_db.DB_PATH) as db:
        await db.execute(
            f"INSERT INTO custom_connectors ({', '.join(_COLUMNS)}, created_at) "
            f"VALUES ({placeholders}) "
            f"ON CONFLICT(name) DO UPDATE SET {updates}",
            values,
        )
        await db.commit()


async def get_custom_connector(name: str) -> Optional[dict]:
    async with aiosqlite.connect(_db.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM custom_connectors WHERE name=?", (name,)
        ) as cur:
            row = await cur.fetchone()
    return _decrypt_row(dict(row)) if row else None


async def list_custom_connectors() -> list[dict]:
    async with aiosqlite.connect(_db.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM custom_connectors ORDER BY created_at"
        ) as cur:
            rows = await cur.fetchall()
    return [_decrypt_row(dict(r)) for r in rows]


async def delete_custom_connector(name: str) -> bool:
    async with aiosqlite.connect(_db.DB_PATH) as db:
        cur = await db.execute(
            "DELETE FROM custom_connectors WHERE name=?", (name,)
        )
        await db.commit()
        return cur.rowcount > 0
