"""
FastAPI application entry point.

Mounts all routers and serves the React frontend's static build from /frontend/dist.
Run with:  uvicorn server.main:app --reload --port 8000
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agent.core.graph import mcp_manager
from agent.logger import get_logger
from .core.database import init_db, DB_PATH
from .core.graph_manager import get_graph, set_checkpointer
from .api.chat import router as chat_router
from .api.conversations import router as conv_router
from .api.mcp import router as mcp_router
from .api.tools import router as tools_router
from .api.connectors import router as connectors_router
from .api.models import router as models_router

log = get_logger("server.main")

FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting agent chatbot server…")
    await init_db()
    async with AsyncSqliteSaver.from_conn_string(DB_PATH) as checkpointer:
        set_checkpointer(checkpointer)
        await mcp_manager.load_saved_servers()
        from .api.custom_connectors import reconnect_custom_connectors
        await reconnect_custom_connectors()
        get_graph()  # warm up
        log.info("Server ready")
        yield
    log.info("Server shutting down")


app = FastAPI(title="Agent Chatbot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(chat_router, prefix="/api")
app.include_router(conv_router, prefix="/api")
app.include_router(mcp_router, prefix="/api")
app.include_router(tools_router, prefix="/api")
app.include_router(connectors_router, prefix="/api")
app.include_router(models_router, prefix="/api")


# Serve React frontend (only if built)
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        index = FRONTEND_DIST / "index.html"
        return FileResponse(index)
else:
    @app.get("/")
    async def root():
        return {"status": "ok", "note": "Run 'cd frontend && npm run build' to serve the UI"}
