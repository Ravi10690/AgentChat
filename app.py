"""
Agent Chatbot — Chainlit entry point.

This file is intentionally thin.  All behaviour lives in the app/ package,
split by responsibility (see app/ for details).  Importing each sub-module
here triggers the Chainlit decorator registrations (@cl.on_chat_start,
@cl.on_message, @cl.action_callback, @cl.data_layer) that Chainlit
discovers when it runs this file.

Run with:
    chainlit run app.py
"""

# Foundation — must be first so env vars are loaded before anything else
from app import config  # noqa: F401 — loads .env via dotenv

# Data layer — registers @cl.data_layer
from app.data_layer import get_data_layer  # noqa: F401

# Chat lifecycle — registers @cl.on_chat_start and @cl.on_chat_resume
from app.session import on_chat_start, on_chat_resume  # noqa: F401

# Message routing — registers @cl.on_message
from app.message_handler import on_message  # noqa: F401

# Tool approval — registers three @cl.action_callback handlers
from app.tool_approval import on_approve, on_approve_session, on_deny  # noqa: F401
