import pytest
import pytest_asyncio

import server.core.database as db_module
from server.core.database import init_db


@pytest_asyncio.fixture
async def tmp_db(tmp_path):
    """Patch DB_PATH to a temp file and initialize tables."""
    db_file = str(tmp_path / "test.db")
    original = db_module.DB_PATH
    db_module.DB_PATH = db_file
    await init_db()
    yield db_file
    db_module.DB_PATH = original
