"""Tests that SKILL.md generation never leaks connector secrets.

SKILL.md is injected into the agent system prompt, so OAuth bearer tokens
(headers) and npm token env vars must be stripped from the config dump.
"""

from pathlib import Path

from agent.mcp.skill_writer import SkillWriter, _json_dump


def test_json_dump_strips_headers_and_env():
    cfg = {
        "url": "https://svc.example/mcp",
        "transport": "http",
        "headers": {"Authorization": "Bearer SUPER_SECRET"},
        "env": {"GITHUB_TOKEN": "ghp_secret"},
    }
    out = _json_dump(cfg)
    assert "SUPER_SECRET" not in out
    assert "ghp_secret" not in out
    assert "https://svc.example/mcp" in out  # non-secret fields preserved


def test_generated_skill_has_no_bearer_token(tmp_path):
    class FakeTool:
        name = "svc_do_thing"
        description = "Does a thing."
        args_schema = None

    sw = SkillWriter(tmp_path)
    path = sw.generate_skill(
        "svc",
        {"url": "https://svc.example/mcp", "transport": "http",
         "headers": {"Authorization": "Bearer SUPER_SECRET"}},
        [FakeTool()],
    )
    content = Path(path).read_text()
    assert "SUPER_SECRET" not in content
    assert "do_thing" in content  # tool documented (prefix stripped)
