from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = ROOT / "marketplace" / "plugins" / "arazzo-exec-agent-kit"
SKILLS_ROOT = PLUGIN_ROOT / "skills"


def _skill_text(skill_name: str) -> str:
    return (SKILLS_ROOT / skill_name / "SKILL.md").read_text(encoding="utf-8")


def test_claude_plugin_metadata_points_to_arazzo_exec_skills() -> None:
    plugin = json.loads(
        (PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert plugin["name"] == "arazzo-exec-agent-kit"
    assert plugin["version"] == "0.3.1"
    assert "skills" not in plugin

    for skill_name in {"install-arazzo-exec", "using-arazzo-exec", "arazzo-exec-extensions"}:
        assert (SKILLS_ROOT / skill_name / "SKILL.md").exists()


def test_codex_plugin_metadata_uses_plugin_local_skills_directory() -> None:
    plugin = json.loads(
        (PLUGIN_ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert plugin["name"] == "arazzo-exec-agent-kit"
    assert plugin["version"] == "0.3.1"
    assert plugin["skills"] == "./skills/"
    assert "brainstorm" not in plugin["description"].lower()


def test_only_arazzo_exec_agent_skills_are_present() -> None:
    skill_dirs = {path.name for path in SKILLS_ROOT.iterdir() if path.is_dir()}
    assert skill_dirs == {"install-arazzo-exec", "using-arazzo-exec", "arazzo-exec-extensions"}

    combined = "\n".join(
        (path / "SKILL.md").read_text(encoding="utf-8")
        for path in SKILLS_ROOT.iterdir()
        if path.is_dir()
    )
    assert "arazzo-exec validate" in combined
    assert "arazzo-exec run" in combined
    assert "x-ae-operationResolver" in combined
    assert "x-ae-executor" in combined
    assert "devspec" not in combined.lower()


def test_install_skill_prefers_uvx_verification() -> None:
    text = _skill_text("install-arazzo-exec")
    assert "uvx --version" in text
    assert "uvx --python 3.12 --from \"arazzo-exec[all]\" arazzo-exec doctor" in text
    assert "uvx --python 3.12 --from \"arazzo-exec[all]\" arazzo-exec extensions" in text
    assert "uv add" not in text
    assert "pip install" not in text


def test_using_skill_has_progressive_reference_guides() -> None:
    using_root = SKILLS_ROOT / "using-arazzo-exec"
    expected_references = {
        "asyncapi.md",
        "built-in-extensions.md",
        "cli.md",
        "db.md",
        "openapi.md",
        "runtime-security-events.md",
        "temporal.md",
    }
    actual_references = {path.name for path in (using_root / "references").iterdir()}
    assert actual_references == expected_references

    skill = (using_root / "SKILL.md").read_text(encoding="utf-8")
    for reference in expected_references:
        assert f"references/{reference}" in skill

    combined = "\n".join(
        (using_root / "references" / reference).read_text(encoding="utf-8")
        for reference in sorted(expected_references)
    )
    for required in [
        "OpenAPI",
        "AsyncAPI",
        "x-ae-temporal",
        "x-ae-db",
        "x-ae-db-assert",
        "x-ae-job",
        "x-ae-runtime",
        "x-ae-auth",
        "x-ae-kafka",
        "x-ae-successCriteria",
        "x-ae-outputs",
        "Schemathesis",
        "Testcontainers",
        "events-jsonl",
    ]:
        assert required in combined


def test_codex_marketplace_points_to_plugin_root() -> None:
    marketplace = json.loads(
        (ROOT / ".agents" / "plugins" / "marketplace.json").read_text(
            encoding="utf-8"
        )
    )
    [entry] = marketplace["plugins"]
    assert marketplace["name"] == "arazzo-exec"
    assert entry["name"] == "arazzo-exec-agent-kit"
    assert entry["source"] == {
        "source": "local",
        "path": "./marketplace/plugins/arazzo-exec-agent-kit",
    }
    assert entry["policy"]["installation"] == "AVAILABLE"
    assert entry["policy"]["authentication"] == "ON_INSTALL"


def test_claude_marketplace_points_to_plugin_root() -> None:
    marketplace = json.loads(
        (ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )
    [entry] = marketplace["plugins"]
    assert marketplace["name"] == "arazzo-exec"
    assert entry["name"] == "arazzo-exec-agent-kit"
    assert entry["source"] == "./marketplace/plugins/arazzo-exec-agent-kit"
    assert ".." not in entry["source"]
    assert "version" not in entry


def test_examples_have_readmes_and_run_scripts() -> None:
    examples = {path.name for path in (ROOT / "examples").iterdir() if path.is_dir()}
    assert examples == {"openapi-dry-run", "asyncapi-inmemory", "custom-extension", "operation-resolver"}
    for name in examples:
        directory = ROOT / "examples" / name
        assert (directory / "README.md").exists()
        assert (directory / "run.sh").exists()
