"""Tests for marketplace.manifest and the non-interactive sync flow."""

import io
from dataclasses import replace
from pathlib import Path

import pytest
from rich.console import Console

from marketplace.cli import run_sync
from marketplace.kind_catalog.models import CatalogItem, ExternalPlugin
from marketplace.manifest import (
    MANIFEST_HEADER,
    MANIFEST_NAME,
    ManifestError,
    load_manifest,
    manifest_path,
    resolve_flat,
    resolve_per_agent,
    save_manifest,
)


def _write_manifest(project_dir: Path, content: str) -> None:
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / MANIFEST_NAME).write_text(content, encoding="utf-8")


def _quiet_console() -> Console:
    return Console(file=io.StringIO(), force_terminal=False)


class TestManifestPath:
    def test_manifest_path_default_filename_uses_manifest_name(self, project_dir: Path) -> None:
        assert (
            manifest_path(project_dir) == project_dir / MANIFEST_NAME
        ), f"Default manifest_path must use {MANIFEST_NAME}"

    def test_manifest_path_custom_filename_uses_given_name(self, project_dir: Path) -> None:
        assert (
            manifest_path(project_dir, "custom.yaml") == project_dir / "custom.yaml"
        ), "manifest_path must honor a custom filename"

    @pytest.mark.parametrize(
        "filename",
        ["../custom.yaml", "../../etc/passwd", "/etc/passwd", "sub/dir.yaml", "..", "."],
        ids=[
            "parent_traversal",
            "deep_traversal",
            "absolute_path",
            "subdirectory",
            "dotdot_alone",
            "dot_alone",
        ],
    )
    def test_manifest_path_path_like_filename_raises_manifest_error(
        self, project_dir: Path, filename: str
    ) -> None:
        with pytest.raises(ManifestError, match="plain filename"):
            manifest_path(project_dir, filename)


class TestLoadManifest:
    def test_load_manifest_missing_file_returns_none(self, project_dir: Path) -> None:
        assert load_manifest(project_dir) is None, "Missing manifest must return None"

    def test_load_manifest_custom_filename_reads_named_file(self, project_dir: Path) -> None:
        project_dir.mkdir(parents=True)
        (project_dir / "custom.yaml").write_text("claude:\n  skills: [a]\n", encoding="utf-8")
        manifest = load_manifest(project_dir, "custom.yaml")
        assert manifest is not None
        assert manifest.per_agent == {
            "claude": {"skills": ["a"]}
        }, f"Wrong per_agent from custom filename: {manifest.per_agent}"

    def test_load_manifest_custom_filename_missing_returns_none(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "claude:\n  skills: [a]\n")
        assert (
            load_manifest(project_dir, "custom.yaml") is None
        ), "A default-named manifest must not satisfy a custom filename lookup"

    def test_load_manifest_parses_per_agent_entries(self, project_dir: Path) -> None:
        _write_manifest(
            project_dir,
            "claude:\n  skills: [a, b]\n  rules: [c]\nagents:\n  skills: [a]\n",
        )
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert manifest.per_agent == {
            "claude": {"skills": ["a", "b"], "rules": ["c"]},
            "agents": {"skills": ["a"]},
        }, f"Wrong per_agent: {manifest.per_agent}"

    def test_load_manifest_all_keyword_raises_manifest_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "gemini:\n  rules: all\n")
        with pytest.raises(ManifestError, match="list of strings"):
            load_manifest(project_dir)

    def test_load_manifest_unknown_target_raises_manifest_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "vim:\n  rules: [x]\n")
        with pytest.raises(ManifestError, match="Unknown target"):
            load_manifest(project_dir)

    def test_load_manifest_skill_on_rule_only_target_raises_manifest_error(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "cursor:\n  skills: [x]\n")
        with pytest.raises(ManifestError, match="does not support skills"):
            load_manifest(project_dir)

    def test_load_manifest_rule_on_skill_only_target_raises_manifest_error(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "agents:\n  rules: [x]\n")
        with pytest.raises(ManifestError, match="does not support rules"):
            load_manifest(project_dir)

    def test_load_manifest_parses_subagents_per_target(self, project_dir: Path) -> None:
        _write_manifest(
            project_dir,
            "claude:\n  subagents: [planner]\ncodex:\n  subagents: [planner]\n",
        )
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert manifest.per_agent == {
            "claude": {"subagents": ["planner"]},
            "codex": {"subagents": ["planner"]},
        }, f"Wrong per_agent: {manifest.per_agent}"

    def test_load_manifest_subagent_on_skill_only_target_raises_manifest_error(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "agents:\n  subagents: [x]\n")
        with pytest.raises(ManifestError, match="does not support subagents"):
            load_manifest(project_dir)

    def test_load_manifest_non_list_kind_raises_manifest_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "claude:\n  skills: 42\n")
        with pytest.raises(ManifestError, match="list of strings"):
            load_manifest(project_dir)

    def test_load_manifest_non_mapping_raises_manifest_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "- just\n- a\n- list\n")
        with pytest.raises(ManifestError, match="YAML mapping"):
            load_manifest(project_dir)

    def test_load_manifest_non_mapping_agent_entry_raises_manifest_error(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "claude: [skills]\n")
        with pytest.raises(ManifestError, match="must be a mapping"):
            load_manifest(project_dir)

    def test_load_manifest_missing_forked_from_defaults_to_none(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "claude:\n  skills: [a]\n")
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert manifest.forked_from is None, f"Expected None, got {manifest.forked_from!r}"

    def test_load_manifest_parses_forked_from(self, project_dir: Path) -> None:
        _write_manifest(
            project_dir,
            "forked_from: team-a/ai-agents-marketplace\nclaude:\n  skills: [a]\n",
        )
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert (
            manifest.forked_from == "team-a/ai-agents-marketplace"
        ), f"Wrong forked_from: {manifest.forked_from}"
        assert manifest.per_agent == {
            "claude": {"skills": ["a"]}
        }, f"forked_from must not leak into per_agent: {manifest.per_agent}"

    def test_load_manifest_empty_forked_from_raises_manifest_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "forked_from: ''\nclaude:\n  skills: [a]\n")
        with pytest.raises(ManifestError, match="forked_from"):
            load_manifest(project_dir)

    @pytest.mark.parametrize(
        ("target_id", "kind", "message"),
        [
            ("agents", "commands", "does not support commands"),
            ("codex", "commands", "does not support commands"),
            ("gemini", "skills", "does not support skills/plugins"),
        ],
    )
    def test_load_manifest_unsupported_kind_for_target_raises_manifest_error(
        self, project_dir: Path, target_id: str, kind: str, message: str
    ) -> None:
        _write_manifest(project_dir, f"{target_id}:\n  {kind}: [a]\n")
        with pytest.raises(ManifestError, match=message):
            load_manifest(project_dir)


class TestResolvePerAgent:
    def test_resolve_per_agent_matches_items_per_target(
        self, sample_skill: CatalogItem, sample_rule: CatalogItem, project_dir: Path
    ) -> None:
        _write_manifest(
            project_dir,
            "claude:\n  skills: [sample-skill]\n  rules: [sample-rule]\n"
            "cursor:\n  rules: [sample-rule]\n",
        )
        manifest = load_manifest(project_dir)
        assert manifest is not None
        per_target, missing = resolve_per_agent(manifest, [sample_skill, sample_rule])
        assert not missing, f"Unexpected missing: {missing}"
        assert [item.id for item in per_target["claude"]] == [
            "sample-skill",
            "sample-rule",
        ], f"claude items wrong: {[i.id for i in per_target['claude']]}"
        assert [item.id for item in per_target["cursor"]] == [
            "sample-rule"
        ], f"cursor items wrong: {[i.id for i in per_target['cursor']]}"

    def test_resolve_per_agent_missing_id_reported(
        self, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "claude:\n  skills: [sample-skill, ghost]\n")
        manifest = load_manifest(project_dir)
        assert manifest is not None
        per_target, missing = resolve_per_agent(manifest, [sample_skill])
        assert missing == ["skill:ghost"], f"Wrong missing refs: {missing}"
        assert [item.id for item in per_target["claude"]] == [
            "sample-skill"
        ], f"Known item must still be resolved: {[i.id for i in per_target['claude']]}"

    def test_resolve_per_agent_target_not_in_manifest_not_in_result(
        self, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "claude:\n  skills: [sample-skill]\n")
        manifest = load_manifest(project_dir)
        assert manifest is not None
        per_target, _ = resolve_per_agent(manifest, [sample_skill])
        assert "cursor" not in per_target, "cursor not in manifest must not appear in result"


class TestResolveFlat:
    def test_resolve_flat_returns_known_items_and_reports_missing(
        self, project_dir: Path, sample_skill: CatalogItem, sample_external_plugin: ExternalPlugin
    ) -> None:
        _write_manifest(project_dir, "external-plugins: [sample-external, sample-skill, ghost]\n")
        manifest = load_manifest(project_dir)
        assert manifest is not None
        items, missing = resolve_flat(manifest, [sample_skill, sample_external_plugin])
        assert items == [sample_external_plugin], f"Wrong items: {items}"
        assert missing == [
            "external-plugin:sample-skill",
            "external-plugin:ghost",
        ], f"Wrong missing refs: {missing}"


class TestSaveManifest:
    def test_save_manifest_external_items_roundtrip_sorted(
        self, project_dir: Path, sample_skill: CatalogItem, sample_external_plugin: ExternalPlugin
    ) -> None:
        project_dir.mkdir()
        other = replace(sample_external_plugin, id="another-external")
        save_manifest(
            project_dir,
            {"claude": [sample_skill]},
            external_items=[sample_external_plugin, other],
        )
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert manifest.flat == {
            "external-plugins": ["another-external", "sample-external"]
        }, f"Wrong external plugins: {manifest.flat}"
        assert manifest.per_agent == {
            "claude": {"skills": ["sample-skill"]}
        }, f"Wrong targets: {manifest.per_agent}"

    def test_save_manifest_roundtrips_through_load(
        self, sample_skill: CatalogItem, sample_rule: CatalogItem, project_dir: Path
    ) -> None:
        project_dir.mkdir(parents=True)
        per_target = {
            "claude": [sample_skill, sample_rule],
            "cursor": [sample_rule],
        }
        save_manifest(project_dir, per_target)
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert manifest.per_agent == {
            "claude": {"skills": ["sample-skill"], "rules": ["sample-rule"]},
            "cursor": {"rules": ["sample-rule"]},
        }, f"Wrong per_agent after roundtrip: {manifest.per_agent}"

    def test_save_manifest_starts_with_sync_command_header(
        self, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        project_dir.mkdir(parents=True)
        path = save_manifest(project_dir, {"agents": [sample_skill]})
        text = path.read_text(encoding="utf-8")
        assert text.startswith(MANIFEST_HEADER), f"Header missing:\n{text[:200]}"
        assert "agents-marketplace sync" in text, "Header must show the sync command"

    def test_save_manifest_omits_empty_targets(self, project_dir: Path) -> None:
        project_dir.mkdir(parents=True)
        save_manifest(project_dir, {"claude": [], "agents": []})
        manifest = load_manifest(project_dir)
        assert manifest is not None
        assert "claude" not in manifest.per_agent, "Empty claude target must be omitted"
        assert "agents" not in manifest.per_agent, "Empty agents target must be omitted"

    def test_save_manifest_custom_filename_writes_named_file(
        self, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        project_dir.mkdir(parents=True)
        path = save_manifest(project_dir, {"agents": [sample_skill]}, filename="custom.yaml")
        assert path == project_dir / "custom.yaml", f"Wrote to wrong path: {path}"
        assert not (
            project_dir / MANIFEST_NAME
        ).exists(), "Default-named manifest must not be created alongside a custom filename"

    def test_save_manifest_path_traversal_filename_raises_manifest_error(
        self, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        project_dir.mkdir(parents=True)
        with pytest.raises(ManifestError, match="plain filename"):
            save_manifest(project_dir, {"agents": [sample_skill]}, filename="../escaped.yaml")
        assert not (
            project_dir.parent / "escaped.yaml"
        ).exists(), "Nothing must be written outside project_dir"


class TestRunSync:
    def test_run_sync_installs_per_target_as_declared(self, project_dir: Path) -> None:
        _write_manifest(
            project_dir,
            "claude:\n  skills: [create-skill]\n  rules: [no-debug-code]\n"
            "cursor:\n  rules: [no-debug-code]\n",
        )
        run_sync(_quiet_console(), project_dir, install_all=True)
        assert (project_dir / ".claude/skills/create-skill/SKILL.md").is_file()
        assert (project_dir / ".claude/rules/no-debug-code.md").is_file()
        assert (project_dir / ".cursor/rules/no-debug-code.mdc").is_file()
        assert not (project_dir / ".agents").exists(), "agents not in manifest must not be written"

    def test_run_sync_agents_target_installs_to_agents_dir(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "agents:\n  skills: [create-skill]\n")
        run_sync(_quiet_console(), project_dir, install_all=True)
        assert (project_dir / ".agents/skills/create-skill/SKILL.md").is_file()
        assert not (project_dir / ".claude").exists(), "claude not in manifest must not be written"

    def test_run_sync_missing_manifest_exits_with_error(self, project_dir: Path) -> None:
        with pytest.raises(SystemExit, match="1"):
            run_sync(_quiet_console(), project_dir, install_all=True)

    def test_run_sync_unknown_id_installs_rest_but_exits_nonzero(self, project_dir: Path) -> None:
        _write_manifest(
            project_dir,
            "agents:\n  skills: [ghost-skill, create-skill]\n",
        )
        with pytest.raises(SystemExit, match="1"):
            run_sync(_quiet_console(), project_dir, install_all=True)
        assert (
            project_dir / ".agents/skills/create-skill/SKILL.md"
        ).is_file(), "known items must still install when others are missing"

    def test_run_sync_invalid_manifest_exits_with_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "claude:\n  skills: 42\n")
        with pytest.raises(SystemExit, match="1"):
            run_sync(_quiet_console(), project_dir, install_all=True)

    def test_run_sync_install_all_without_force_skips_existing_file(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "agents:\n  skills: [create-skill]\n")
        run_sync(_quiet_console(), project_dir, install_all=True)
        skill_file = project_dir / ".agents/skills/create-skill/SKILL.md"
        skill_file.write_text("custom content\n", encoding="utf-8")

        run_sync(_quiet_console(), project_dir, install_all=True, force=False)

        assert skill_file.read_text() == "custom content\n", "File overwritten despite force=False"

    def test_run_sync_install_all_with_force_overwrites_existing_file(
        self, project_dir: Path
    ) -> None:
        _write_manifest(project_dir, "agents:\n  skills: [create-skill]\n")
        run_sync(_quiet_console(), project_dir, install_all=True)
        skill_file = project_dir / ".agents/skills/create-skill/SKILL.md"
        skill_file.write_text("custom content\n", encoding="utf-8")

        run_sync(_quiet_console(), project_dir, install_all=True, force=True)

        assert (
            "custom content" not in skill_file.read_text()
        ), "File not overwritten with install_all=True, force=True"

    def test_run_sync_custom_filename_installs_from_named_file(self, project_dir: Path) -> None:
        project_dir.mkdir(parents=True)
        (project_dir / "custom.yaml").write_text(
            "agents:\n  skills: [create-skill]\n", encoding="utf-8"
        )
        run_sync(_quiet_console(), project_dir, install_all=True, filename="custom.yaml")
        assert (
            project_dir / ".agents/skills/create-skill/SKILL.md"
        ).is_file(), "Custom-named manifest must drive the install"

    def test_run_sync_custom_filename_missing_exits_with_error(self, project_dir: Path) -> None:
        _write_manifest(project_dir, "agents:\n  skills: [create-skill]\n")
        with pytest.raises(SystemExit, match="1"):
            run_sync(_quiet_console(), project_dir, install_all=True, filename="custom.yaml")
