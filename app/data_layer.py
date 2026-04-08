"""
Minimal in-memory Chainlit data layer.

Enables @cl.on_chat_resume so WebSocket reconnects do not re-fire
on_chat_start and repeat the welcome message.  Stores thread metadata
only — no message persistence beyond what LangGraph's checkpointer holds.
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional

import chainlit as cl
from chainlit.data.base import BaseDataLayer
from chainlit.types import Feedback, PageInfo, PaginatedResponse, ThreadDict, ThreadFilter


class InMemoryDataLayer(BaseDataLayer):
    """Thread-metadata store backed by a plain dict."""

    def __init__(self) -> None:
        self._threads: Dict[str, ThreadDict] = {}

    # ------------------------------------------------------------------
    # Required interface stubs (no-ops for features we don't need)
    # ------------------------------------------------------------------

    async def get_user(self, identifier: str): return None
    async def create_user(self, user): return None
    async def delete_feedback(self, feedback_id: str) -> bool: return True
    async def upsert_feedback(self, feedback: Feedback) -> str: return ""
    async def create_element(self, element): pass
    async def get_element(self, thread_id: str, element_id: str): return None
    async def delete_element(self, element_id: str, thread_id: Optional[str] = None): pass
    async def create_step(self, step_dict): pass
    async def update_step(self, step_dict): pass
    async def delete_step(self, step_id: str): pass
    async def get_thread_author(self, thread_id: str) -> str: return ""
    async def delete_thread(self, thread_id: str): self._threads.pop(thread_id, None)
    async def build_debug_url(self) -> str: return ""
    async def close(self) -> None: pass
    async def get_favorite_steps(self, user_id: str) -> List: return []

    async def list_threads(
        self,
        pagination: "Pagination",
        filters: "ThreadFilter",
    ) -> "PaginatedResponse[ThreadDict]":
        return PaginatedResponse(
            pageInfo=PageInfo(hasNextPage=False, startCursor=None, endCursor=None),
            data=list(self._threads.values()),
        )

    async def get_thread(self, thread_id: str) -> Optional[ThreadDict]:
        return self._threads.get(thread_id)

    async def update_thread(
        self,
        thread_id: str,
        name: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
    ) -> None:
        if thread_id not in self._threads:
            self._threads[thread_id] = {
                "id": thread_id,
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "name": name,
                "userId": user_id,
                "userIdentifier": None,
                "tags": tags or [],
                "metadata": metadata or {},
                "steps": [],
                "elements": [],
            }
        else:
            t = self._threads[thread_id]
            if name is not None:
                t["name"] = name
            if user_id is not None:
                t["userId"] = user_id
            if metadata is not None:
                t["metadata"] = metadata
            if tags is not None:
                t["tags"] = tags


@cl.data_layer
def get_data_layer() -> InMemoryDataLayer:
    """Register the in-memory data layer with Chainlit."""
    return InMemoryDataLayer()
