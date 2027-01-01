"""Tests for marketplace.catalog — loading authored artifacts from disk."""

from pathlib import Path
from typing import Any

import pytest

from marketplace.kind_catalog.loader import load_catalog
from marketplace.kind_catalog.models import (
    KIND_CLASSES,
    CatalogItem,
    Command,
    ExternalPlugin,
    Plugin,
    Rule,
    Skill,
    Subagent,
)
from marketplace.kind_catalog.registry import all_kinds, get_kind


def _write_item(root: Path, kind_dir: str, item_id: str, metadata: str, body_file: str) -> None:
    item_dir = root / kind_dir / item_id
    item_dir.mkdir(parents=True)
    (item_dir / "metadata.yaml").write_text(metadata, encoding="utf-8")
    (item_dir / body_file).write_text("# Body\n", encoding="utf-8")


class TestLoadCatalog:
    def test_load_catalog_real_repo_returns_items_sorted_by_kind_and_name(self) -> None:
        items = load_catalog()
        assert items, "Expected the repo's own catalog to contain artifacts"
        keys = [(item.kind, item.name.lower()) for item in items]
        assert keys == sorted(keys), f"Catalog not sorted by (kind, name): {keys}"

    def test_load_catalog_full_metadata_populates_all_fields(self, fake_root: Path) -> None:
        _write_item(
            fake_root,
            "rules",
            "my-rule",
            "name: My Rule\ndescription: desc\ntags: [a, b]\nauthor: avi\n"
            'version: 2.1.0\norigin: my-org/my-repo\nglobs: ["**/*.py"]\nalwaysApply: true\n',
            "rule.md",
        )
        items = load_catalog()
        assert len(items) == 1, f"Expected exactly one item, got {len(items)}"
        item = items[0]
        assert isinstance(item, Rule), f"Expected a Rule, got {type(item).__name__}"
        assert item.id == "my-rule", f"Wrong id: {item.id}"
        assert item.name == "My Rule", f"Wrong name: {item.name}"
        assert item.kind == "rule", f"Wrong kind: {item.kind}"
        assert item.tags == ["a", "b"], f"Wrong tags: {item.tags}"
        assert item.author == "avi", f"Wrong author: {item.author}"
        assert item.version == "2.1.0", f"Wrong version: {item.version}"
        assert item.origin == "my-org/my-repo", f"Wrong origin: {item.origin}"
        assert item.globs == ["**/*.py"], f"Wrong globs: {item.globs}"
        assert item.always_apply is True, "alwaysApply should map to always_apply=True"
        assert item.content.startswith("# Body"), f"Wrong content: {item.content!r}"

    def test_load_catalog_missing_body_file_skips_item(self, fake_root: Path) -> None:
        item_dir = fake_root / "skills" / "broken"
        item_dir.mkdir(parents=True)
        (item_dir / "metadata.yaml").write_text("name: Broken\n", encoding="utf-8")
        assert load_catalog() == [], "Item without a body file must be skipped"

    def test_load_catalog_malformed_yaml_skips_item_silently(self, fake_root: Path) -> None:
        _write_item(fake_root, "skills", "bad-yaml", "name: [unclosed\n", "skill.md")
        _write_item(fake_root, "skills", "good", "name: Good\nversion: 1.0.0\n", "skill.md")
        items = load_catalog()
        assert [item.id for item in items] == ["good"], "Malformed item must be skipped silently"

    def test_load_catalog_empty_root_returns_empty_list(self, fake_root: Path) -> None:
        assert load_catalog() == [], "Empty marketplace root must yield an empty catalog"

    def test_load_catalog_minimal_metadata_applies_defaults(self, fake_root: Path) -> None:
        _write_item(fake_root, "plugins", "min", "name: Min\n", "plugin.md")
        item = load_catalog()[0]
        assert isinstance(item, Plugin), f"Expected a Plugin, got {type(item).__name__}"
        assert item.version == "1.0.0", f"Default version wrong: {item.version}"
        assert item.author == "unknown", f"Default author wrong: {item.author}"
        assert item.origin == "", f"Default origin wrong: {item.origin!r}"

    def test_load_catalog_minimal_rule_applies_rule_field_defaults(self, fake_root: Path) -> None:
        _write_item(fake_root, "rules", "min", "name: Min\n", "rule.md")
        item = load_catalog()[0]
        assert isinstance(item, Rule), f"Expected a Rule, got {type(item).__name__}"
        assert item.globs == [], f"Default globs wrong: {item.globs}"
        assert item.always_apply is False, "Default always_apply must be False"

    def test_load_catalog_minimal_command_applies_defaults(self, fake_root: Path) -> None:
        _write_item(fake_root, "commands", "min", "name: Min\n", "command.md")
        item = load_catalog()[0]
        assert isinstance(item, Command), f"Expected a Command, got {type(item).__name__}"
        assert item.version == "1.0.0", f"Default version wrong: {item.version}"
        assert item.author == "unknown", f"Default author wrong: {item.author}"

    def test_load_catalog_minimal_subagent_applies_regular_strength_default(
        self, fake_root: Path
    ) -> None:
        _write_item(fake_root, "subagents", "min", "name: Min\n", "subagent.md")
        item = load_catalog()[0]
        assert isinstance(item, Subagent), f"Expected a Subagent, got {type(item).__name__}"
        assert (
            item.model_strength == "regular"
        ), f"Default model_strength wrong: {item.model_strength}"

    def test_load_catalog_subagent_reads_model_strength_from_metadata(
        self, fake_root: Path
    ) -> None:
        _write_item(
            fake_root,
            "subagents",
            "weak-one",
            "name: Weak One\nmodel_strength: weak\n",
            "subagent.md",
        )
        item = load_catalog()[0]
        assert isinstance(item, Subagent), f"Expected a Subagent, got {type(item).__name__}"
        assert item.model_strength == "weak", f"model_strength not read: {item.model_strength}"

    def test_load_catalog_subagent_reads_tools_from_metadata(self, fake_root: Path) -> None:
        _write_item(
            fake_root, "subagents", "tooled", "name: Tooled\ntools: Read, Grep\n", "subagent.md"
        )
        item = load_catalog()[0]
        assert isinstance(item, Subagent), f"Expected a Subagent, got {type(item).__name__}"
        assert item.tools == "Read, Grep", f"Wrong tools: {item.tools!r}"

    def test_load_catalog_subagent_invalid_model_strength_skips_item_silently(
        self, fake_root: Path
    ) -> None:
        _write_item(
            fake_root, "subagents", "bad", "name: Bad\nmodel_strength: nope\n", "subagent.md"
        )
        assert load_catalog() == [], "Invalid model_strength must cause the item to be skipped"

    def test_load_catalog_external_plugin_reads_source_and_install(self, fake_root: Path) -> None:
        item_dir = fake_root / "external-plugins" / "ext"
        item_dir.mkdir(parents=True)
        (item_dir / "metadata.yaml").write_text(
            "source: https://example.com\ninstall: run me\n", encoding="utf-8"
        )
        item = load_catalog()[0]
        assert isinstance(item, ExternalPlugin), f"Wrong type: {type(item).__name__}"
        assert (item.source, item.install) == (
            "https://example.com",
            "run me",
        ), f"Wrong fields: {item}"

    def test_load_catalog_skips_stray_files_and_dirs_without_metadata(
        self, fake_root: Path
    ) -> None:
        _write_item(fake_root, "skills", "good", "name: Good\n", "skill.md")
        (fake_root / "skills" / "README.md").write_text("stray\n", encoding="utf-8")
        (fake_root / "skills" / "draft").mkdir()
        ids = [item.id for item in load_catalog()]
        assert ids == ["good"], f"Only the complete item must load, got {ids}"

    def test_load_catalog_non_mapping_metadata_skips_only_that_item(self, fake_root: Path) -> None:
        _write_item(fake_root, "skills", "good", "name: Good\n", "skill.md")
        _write_item(fake_root, "skills", "bad", "- a\n- b\n", "skill.md")
        ids = [item.id for item in load_catalog()]
        assert ids == ["good"], f"Only the broken item must be skipped, got {ids}"


class _RecordingMetadata(dict[str, Any]):
    """Remembers every field that is looked up."""

    def __init__(self, values: dict[str, Any]) -> None:
        super().__init__(values)
        self.read: set[str] = set()

    def get(self, key: str, default: Any = None) -> Any:
        self.read.add(key)
        return super().get(key, default)


class TestMetadataFields:
    @pytest.mark.parametrize("cls", KIND_CLASSES.values())
    def test_metadata_fields_match_what_from_metadata_reads(self, cls: type[CatalogItem]) -> None:
        """Guards `validate`: a field that is read but undeclared would be reported as unknown."""
        metadata = _RecordingMetadata({"source": "https://example.com", "install": "run"})
        cls.from_metadata("x", metadata, "", Path())
        assert metadata.read == cls.metadata_fields, (
            f"{cls.__name__}: declared and read fields differ: "
            f"{metadata.read ^ cls.metadata_fields}"
        )


class TestKindRegistry:
    def test_get_kind_returns_config_for_every_registered_kind(self) -> None:
        for cfg in all_kinds():
            assert get_kind(cfg.kind_name) is cfg, f"{cfg.kind_name}: wrong config"

    def test_get_kind_unknown_kind_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="Unknown artifact kind: 'nope'"):
            get_kind("nope")


class TestCatalogItemLabel:
    @pytest.mark.parametrize(
        ("cls", "icon"),
        [(Skill, "🧠"), (Plugin, "🔌"), (Rule, "📏"), (Command, "⚡"), (Subagent, "🤖")],
    )
    def test_label_per_kind_uses_matching_icon(self, cls: type[CatalogItem], icon: str) -> None:
        item = cls(id="x", name="X", description="")
        assert item.label == f"{icon} X", f"Wrong label for {cls.kind}: {item.label}"
