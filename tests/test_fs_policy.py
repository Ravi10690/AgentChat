"""Tests for the file-tool workspace sandbox (agent/tools/fs_policy.py)."""

from pathlib import Path

import pytest

from agent.tools.fs_policy import resolve_within, allowed_roots, PathNotAllowedError


def test_default_root_is_cwd(monkeypatch):
    monkeypatch.delenv("AGENT_WORKSPACE_ROOTS", raising=False)
    assert allowed_roots() == [Path.cwd().resolve()]


def test_allows_paths_inside_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_WORKSPACE_ROOTS", str(tmp_path))
    resolved = resolve_within(str(tmp_path / "sub" / "a.txt"))
    assert str(resolved).startswith(str(tmp_path.resolve()))


def test_blocks_paths_outside_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_WORKSPACE_ROOTS", str(tmp_path))
    with pytest.raises(PathNotAllowedError):
        resolve_within("/etc/passwd")


def test_blocks_dotdot_traversal(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setenv("AGENT_WORKSPACE_ROOTS", str(ws))
    with pytest.raises(PathNotAllowedError):
        resolve_within(str(ws / ".." / "secret.txt"))


def test_multiple_roots(tmp_path, monkeypatch):
    import os
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    monkeypatch.setenv("AGENT_WORKSPACE_ROOTS", os.pathsep.join([str(a), str(b)]))
    assert resolve_within(str(b / "x.txt"))  # second root allowed


def test_file_tool_reports_sandbox_error(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_WORKSPACE_ROOTS", str(tmp_path))
    from agent.tools.file_tools import read_file
    out = read_file.invoke({"path": "/etc/passwd"})
    assert "outside the allowed workspace" in out
