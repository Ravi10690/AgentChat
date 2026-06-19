"""Workspace sandbox policy for the agent's file tools.

Every filesystem tool resolves its path through ``resolve_within()``, which
confines reads/writes/deletes to an allowlist of workspace roots. This is
defense-in-depth *beyond* the per-tool approval gate: even an approved (or
session-permitted) tool call cannot touch files outside the configured
workspace, so a single careless "Approve + Remember" can't expose the whole
host filesystem.

Configure via ``AGENT_WORKSPACE_ROOTS`` — an ``os.pathsep``-separated list of
absolute paths. When unset, the workspace defaults to the current working
directory (the project root in normal use).
"""

import os
from pathlib import Path


class PathNotAllowedError(Exception):
    """Raised when a path resolves outside the allowed workspace roots."""


def allowed_roots() -> list[Path]:
    """Return the configured workspace roots (resolved, absolute)."""
    raw = os.getenv("AGENT_WORKSPACE_ROOTS", "").strip()
    if raw:
        roots = [
            Path(p).expanduser().resolve()
            for p in raw.split(os.pathsep)
            if p.strip()
        ]
        if roots:
            return roots
    return [Path.cwd().resolve()]


def resolve_within(path: str) -> Path:
    """Resolve *path* and ensure it lies within an allowed workspace root.

    ``resolve()`` normalises symlinks and ``..`` segments before the
    containment check, so traversal escapes are blocked.

    Raises:
        PathNotAllowedError: if the resolved path is outside every root.
    """
    p = Path(path).expanduser().resolve()
    roots = allowed_roots()
    for root in roots:
        if p == root or root in p.parents:
            return p
    allowed = ", ".join(str(r) for r in roots)
    raise PathNotAllowedError(
        f"Path '{path}' is outside the allowed workspace. "
        f"Allowed roots: {allowed}. Set AGENT_WORKSPACE_ROOTS to widen access."
    )
