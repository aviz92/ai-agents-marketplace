"""Tests for templates/ — every rendered file must parse and carry the authored values."""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from marketplace.cli import get_status_and_versions
from marketplace.installer import (
    command_targets,
    install_to_target,
    rule_targets,
    subagent_targets,
    targets,
)
from marketplace.kind_catalog.loader import load_catalog
from marketplace.kind_catalog.models import CatalogItem, Command, Plugin, Rule, Skill, Subagent

_ORIGIN = "https://example.com/org/repo"
_BODY = "# Title\n\nUse `{{ braces }}` and {% tags %} as is — עברית 🤖\n"
_FIELDS: dict[str, Any] = {
    "id": "demo",
    "name": "Demo Item",
    "description": "Demo: it's # not a comment",
    "version": "1.2.3",
    "origin": _ORIGIN,
    "content": _BODY,
}
_ITEMS: dict[str, CatalogItem] = {
    "skill": Skill(**_FIELDS),
    "plugin": Plugin(**_FIELDS),
    "rule": Rule(**_FIELDS, globs=["**/*.py", "tests/**"]),
    "command": Command(**_FIELDS),
    "subagent": Subagent(**_FIELDS, model_strength="weak", tools="Read, Grep"),
}
_REGISTRIES: dict[str, Callable[[], dict[str, Any]]] = {
    "skill": targets,
    "plugin": targets,
    "rule": rule_targets,
    "command": command_targets,
    "subagent": subagent_targets,
}


@dataclass(frozen=True)
class Expected:
    """Where one kind lands for one target, and its complete metadata."""

    path: str
    metadata: dict[str, Any]


_COMMON = {"description": _FIELDS["description"], "version": "1.2.3", "origin": _ORIGIN}
_NAMED = {"name": "demo", **_COMMON}
_EXPECTED: dict[tuple[str, str], Expected] = {
    ("skill", "claude"): Expected(".claude/skills/demo/SKILL.md", _NAMED),
    ("skill", "agents"): Expected(".agents/skills/demo/SKILL.md", _NAMED),
    ("plugin", "claude"): Expected(".claude/skills/demo/PLUGIN.md", _NAMED),
    ("plugin", "agents"): Expected(".agents/skills/demo/PLUGIN.md", _NAMED),
    ("rule", "claude"): Expected(
        ".claude/rules/demo.md",
        {**_COMMON, "paths": ["**/*.py", "tests/**"]},
    ),
    ("rule", "cursor"): Expected(
        ".cursor/rules/demo.mdc",
        {**_COMMON, "globs": "**/*.py, tests/**", "alwaysApply": False},
    ),
    ("rule", "copilot"): Expected(
        ".github/instructions/demo.instructions.md",
        {"applyTo": "**/*.py,tests/**", "version": "1.2.3", "origin": _ORIGIN},
    ),
    ("rule", "codex"): Expected(".codex/rules/demo.md", _COMMON),
    ("rule", "gemini"): Expected(".gemini/rules/demo.md", _COMMON),
    ("command", "claude"): Expected(".claude/commands/demo.md", _COMMON),
    ("command", "cursor"): Expected(".cursor/commands/demo.md", _COMMON),
    ("command", "gemini"): Expected(
        ".gemini/commands/demo.toml", {"description": _FIELDS["description"]}
    ),
    ("command", "copilot"): Expected(
        ".github/prompts/demo.prompt.md", {**_COMMON, "agent": "agent"}
    ),
    ("subagent", "claude"): Expected(
        ".claude/agents/demo.md",
        {**_NAMED, "model": "haiku", "tools": "Read, Grep"},
    ),
    ("subagent", "cursor"): Expected(
        ".cursor/agents/demo.md", {**_NAMED, "model": "claude-haiku-4.5"}
    ),
    # Gemini CLI rejects a sub-agent that has any field outside its schema, such as `version`.
    ("subagent", "gemini"): Expected(
        ".gemini/agents/demo.md",
        {"name": "demo", "description": _FIELDS["description"], "model": "flash-lite"},
    ),
    ("subagent", "copilot"): Expected(
        ".github/agents/demo.agent.md", {**_NAMED, "model": "o4-mini"}
    ),
    ("subagent", "codex"): Expected(
        ".codex/agents/demo.toml",
        {
            "name": "demo",
            "description": _FIELDS["description"],
            "model": "gpt-5.1-codex-mini",
        },
    ),
}
_PAIRS = sorted(_EXPECTED)


def _parse(path: Path) -> tuple[dict[str, Any], str]:
    """Split a rendered file into (metadata, body), failing if it is not valid YAML/TOML."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        data = tomllib.loads(text)
        return data, data.pop("prompt" if "prompt" in data else "developer_instructions")
    opening, frontmatter, body = text.split("---\n", 2)
    assert opening == "", f"{path}: must start with frontmatter, got {opening!r}"
    if path.suffix != ".mdc":
        return yaml.safe_load(frontmatter), body
    # Cursor documents globs as bare comma-separated text, which is not YAML when it starts with *.
    lines = frontmatter.splitlines()
    rest = "\n".join(line for line in lines if not line.startswith("globs:"))
    metadata = yaml.safe_load(rest)
    for line in lines:
        if line.startswith("globs:"):
            metadata["globs"] = line.removeprefix("globs: ")
    return metadata, body


def _render(project_dir: Path, kind: str, target_id: str, item: CatalogItem) -> Path:
    install_to_target(target_id, [item], project_dir)
    path = project_dir / _EXPECTED[(kind, target_id)].path
    assert path.is_file(), f"{kind}/{target_id}: nothing written at {path}"
    return path


class TestRenderedOutput:
    def test_expected_table_covers_every_registered_target(self) -> None:
        registered = {
            (kind, target_id) for kind, registry in _REGISTRIES.items() for target_id in registry()
        }
        assert registered == set(
            _EXPECTED
        ), f"Targets without a rendering test: {registered ^ set(_EXPECTED)}"

    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_rendered_file_metadata_matches_authored_values(
        self, project_dir: Path, kind: str, target_id: str
    ) -> None:
        metadata, _ = _parse(_render(project_dir, kind, target_id, _ITEMS[kind]))
        expected = _EXPECTED[(kind, target_id)].metadata
        assert metadata == expected, f"{kind}/{target_id}: wrong metadata {metadata}"

    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_rendered_file_body_is_unchanged(
        self, project_dir: Path, kind: str, target_id: str
    ) -> None:
        _, body = _parse(_render(project_dir, kind, target_id, _ITEMS[kind]))
        assert body.strip() == _BODY.strip(), f"{kind}/{target_id}: body altered: {body!r}"

    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_rendered_file_without_origin_omits_it(
        self, project_dir: Path, kind: str, target_id: str
    ) -> None:
        path = _render(project_dir, kind, target_id, replace(_ITEMS[kind], origin=""))
        metadata, _ = _parse(path)
        assert "origin" not in metadata, f"{kind}/{target_id}: empty origin rendered"
        assert "origin:" not in path.read_text(
            encoding="utf-8"
        ), f"{kind}/{target_id}: stray origin"

    @pytest.mark.parametrize(
        "description",
        [
            'Use when asked to "review" code',
            "Windows path C:\\new\\table",
            "First line\nsecond line: # not a comment",
            "Avi's עברית 🤖",
        ],
        ids=["quotes", "backslashes", "multiline", "unicode"],
    )
    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_rendered_file_special_characters_in_description_survive(
        self, project_dir: Path, kind: str, target_id: str, description: str
    ) -> None:
        item = replace(_ITEMS[kind], description=description)
        metadata, _ = _parse(_render(project_dir, kind, target_id, item))
        expected = {**_EXPECTED[(kind, target_id)].metadata}
        if "description" in expected:
            expected["description"] = description
        assert metadata == expected, f"{kind}/{target_id}: wrong metadata {metadata}"


class TestInstalledVersionDetection:
    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_installed_version_is_detected_in_every_format(
        self, project_dir: Path, kind: str, target_id: str
    ) -> None:
        """Without this, `generate` would show an installed artifact as not installed."""
        _render(project_dir, kind, target_id, _ITEMS[kind])
        _, versions = get_status_and_versions(_ITEMS[kind], project_dir)
        assert versions == {"1.2.3"}, f"{kind}/{target_id}: detected {versions}"


class TestRealCatalogRendering:
    @pytest.mark.parametrize(("kind", "target_id"), _PAIRS)
    def test_every_catalog_item_renders_to_a_valid_file(
        self, project_dir: Path, kind: str, target_id: str
    ) -> None:
        items = [item for item in load_catalog() if item.kind == kind]
        assert items, f"No {kind} in the real catalog — this test would check nothing"
        install_to_target(target_id, items, project_dir)
        for item in items:
            path = project_dir / _EXPECTED[(kind, target_id)].path.replace("demo", item.id)
            metadata, body = _parse(path)
            assert body.strip() == item.content.strip(), f"{path}: body differs from source"
            assert (
                metadata.get("description", item.description) == item.description
            ), f"{path}: wrong description {metadata.get('description')!r}"
