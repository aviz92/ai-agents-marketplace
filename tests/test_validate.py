"""Tests for marketplace.kind_catalog.validate — surfacing what the loader silently skips."""

import io
from pathlib import Path

import pytest
from rich.console import Console

import marketplace.cli.validate as cli_validate
from marketplace.kind_catalog.validate import validate_catalog
from marketplace.utils import get_marketplace_root

_COMPLETE_METADATA = (
    "name: X\ndescription: d\nauthor: a\nversion: 1.0.0\norigin: https://example.com/org/repo\n"
)


def _write_item(root: Path, kind_dir: str, item_id: str, metadata: str, body_file: str) -> None:
    item_dir = root / kind_dir / item_id
    item_dir.mkdir(parents=True)
    (item_dir / "metadata.yaml").write_text(metadata, encoding="utf-8")
    (item_dir / body_file).write_text("# Body\n", encoding="utf-8")


class TestValidateCatalog:
    def test_validate_catalog_real_repo_has_no_errors(self) -> None:
        issues = validate_catalog(get_marketplace_root())
        errors = [issue for issue in issues if issue.severity == "error"]
        assert errors == [], f"Repo's own catalog must be error-free: {errors}"

    def test_validate_catalog_real_repo_has_no_missing_origin_warnings(self) -> None:
        issues = validate_catalog(get_marketplace_root())
        origin_warnings = [issue for issue in issues if "origin" in issue.message]
        assert origin_warnings == [], f"Every authored artifact must set origin: {origin_warnings}"

    def test_validate_catalog_valid_item_produces_no_issues(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "rules",
            "my-rule",
            "name: My Rule\ndescription: desc\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n"
            'globs: ["**/*.py"]\nalwaysApply: false\n',
            "rule.md",
        )
        assert not validate_catalog(tmp_path), "Fully specified item must have no issues"

    def test_validate_catalog_missing_metadata_file_reports_error(self, tmp_path: Path) -> None:
        item_dir = tmp_path / "skills" / "no-metadata"
        item_dir.mkdir(parents=True)
        (item_dir / "skill.md").write_text("# Body\n", encoding="utf-8")
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "error", f"Wrong severity: {issues[0]}"
        assert "metadata.yaml" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_missing_body_file_reports_error(self, tmp_path: Path) -> None:
        item_dir = tmp_path / "skills" / "no-body"
        item_dir.mkdir(parents=True)
        (item_dir / "metadata.yaml").write_text("name: X\ndescription: d\n", encoding="utf-8")
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "error", f"Wrong severity: {issues[0]}"
        assert "skill.md" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_malformed_yaml_reports_error(self, tmp_path: Path) -> None:
        _write_item(tmp_path, "skills", "bad-yaml", "name: [unclosed\n", "skill.md")
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "error", f"Wrong severity: {issues[0]}"
        assert "invalid metadata.yaml" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_invalid_model_strength_reports_error(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path, "subagents", "bad", "name: Bad\nmodel_strength: nope\n", "subagent.md"
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "error", f"Wrong severity: {issues[0]}"
        assert "model_strength" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_external_plugin_missing_source_reports_error(
        self, tmp_path: Path
    ) -> None:
        item_dir = tmp_path / "external-plugins" / "no-source"
        item_dir.mkdir(parents=True)
        (item_dir / "metadata.yaml").write_text(
            "name: X\ndescription: d\ninstall: 'curl foo'\n", encoding="utf-8"
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "error", f"Wrong severity: {issues[0]}"

    def test_validate_catalog_missing_description_reports_warning_only(
        self, tmp_path: Path
    ) -> None:
        _write_item(
            tmp_path,
            "skills",
            "no-desc",
            "name: X\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "description" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_missing_name_reports_warning_only(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "no-name",
            "description: d\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "name" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_missing_author_reports_warning_only(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "no-author",
            "name: X\ndescription: d\nversion: 1.0.0\norigin: https://github.com/org/repo\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "author" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_missing_version_reports_warning_only(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "no-version",
            "name: X\ndescription: d\nauthor: avi\norigin: https://github.com/org/repo\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "version" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_missing_origin_reports_warning_only(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "no-origin",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "origin" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_slug_origin_reports_warning_only(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "slug-origin",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\norigin: org/repo\n",
            "skill.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "full repo URL" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_external_plugin_missing_origin_produces_no_issue(
        self, tmp_path: Path
    ) -> None:
        item_dir = tmp_path / "external-plugins" / "no-origin"
        item_dir.mkdir(parents=True)
        (item_dir / "metadata.yaml").write_text(
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\n"
            "source: some/repo\ninstall: 'curl foo'\n",
            encoding="utf-8",
        )
        assert not validate_catalog(
            tmp_path
        ), "External plugins must not be checked for origin — they already have 'source'"

    def test_validate_catalog_rule_no_globs_no_always_apply_reports_warning(
        self, tmp_path: Path
    ) -> None:
        _write_item(
            tmp_path,
            "rules",
            "dead-rule",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n",
            "rule.md",
        )
        issues = validate_catalog(tmp_path)
        assert len(issues) == 1, f"Expected exactly one issue, got {issues}"
        assert issues[0].severity == "warning", f"Wrong severity: {issues[0]}"
        assert "globs" in issues[0].message, f"Wrong message: {issues[0].message}"

    def test_validate_catalog_rule_always_apply_without_globs_produces_no_issues(
        self, tmp_path: Path
    ) -> None:
        _write_item(
            tmp_path,
            "rules",
            "always-rule",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n"
            "alwaysApply: true\n",
            "rule.md",
        )
        assert not validate_catalog(tmp_path), "alwaysApply=true rule needs no globs"

    def test_validate_catalog_rule_globs_without_always_apply_produces_no_issues(
        self, tmp_path: Path
    ) -> None:
        _write_item(
            tmp_path,
            "rules",
            "glob-rule",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n"
            'globs: ["**/*.py"]\n',
            "rule.md",
        )
        assert not validate_catalog(tmp_path), "Rule with globs needs no alwaysApply"

    def test_validate_catalog_non_rule_kind_ignores_globs_check(self, tmp_path: Path) -> None:
        _write_item(
            tmp_path,
            "skills",
            "min",
            "name: X\ndescription: d\nauthor: avi\nversion: 1.0.0\norigin: https://github.com/org/repo\n",
            "skill.md",
        )
        assert not validate_catalog(tmp_path), "Skills must not be checked for globs/alwaysApply"


class TestValidateCatalogUnusableFiles:
    def test_validate_catalog_non_mapping_metadata_reports_error(self, tmp_path: Path) -> None:
        _write_item(tmp_path, "skills", "listy", "- a\n- b\n", "skill.md")
        issues = validate_catalog(tmp_path)
        assert [(i.severity, i.message) for i in issues] == [
            ("error", "metadata.yaml must be a mapping")
        ], f"Wrong issues: {issues}"

    def test_validate_catalog_unreadable_body_reports_error(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _write_item(tmp_path, "skills", "locked", "name: X\n", "skill.md")
        real_read_text = Path.read_text

        def _read_text(path: Path, encoding: str | None = None) -> str:
            if path.name == "skill.md":
                raise PermissionError("denied")
            return real_read_text(path, encoding=encoding)

        monkeypatch.setattr(Path, "read_text", _read_text)
        issues = validate_catalog(tmp_path)
        assert [(i.severity, i.message) for i in issues] == [
            ("error", "cannot read skill.md: denied")
        ], f"Wrong issues: {issues}"


class TestValidateCatalogIgnoredContent:
    """Content the CLI would silently drop must be reported."""

    @pytest.mark.parametrize("with_kind_dirs", [False, True], ids=["no_dirs", "empty_kind_dirs"])
    def test_validate_catalog_without_artifacts_reports_error(
        self, tmp_path: Path, with_kind_dirs: bool
    ) -> None:
        if with_kind_dirs:
            (tmp_path / "skills").mkdir()
            (tmp_path / "skills" / ".gitkeep").touch()
        issues = validate_catalog(tmp_path)
        assert [(i.severity, i.message) for i in issues] == [
            ("error", "no artifacts found")
        ], f"Wrong issues: {issues}"

    @pytest.mark.parametrize(
        ("kind_dir", "extra", "unknown"),
        [
            ("subagents", "model: opus\ntools: Read\n", ["model"]),
            ("skills", "tools: Read\nglobs: [a]\n", ["tools", "globs"]),
            ("rules", "globs: [a]\nalwaysaply: true\n", ["alwaysaply"]),
            ("commands", "", []),
        ],
        ids=["subagent_model", "skill_foreign_fields", "rule_typo", "only_known_fields"],
    )
    def test_validate_catalog_unknown_fields_report_warnings(
        self, tmp_path: Path, kind_dir: str, extra: str, unknown: list[str]
    ) -> None:
        _write_item(tmp_path, kind_dir, "x", _COMPLETE_METADATA + extra, f"{kind_dir[:-1]}.md")
        issues = validate_catalog(tmp_path)
        assert [(i.severity, i.message) for i in issues] == [
            ("warning", f"unknown field '{field}' — it is ignored") for field in unknown
        ], f"Wrong issues: {issues}"

    @pytest.mark.parametrize(
        ("body", "flagged"),
        [
            ("---\nname: x\ntools: Read\n---\n\n# Body\n", True),
            ("\n---\nname: x\n---\n# Body\n", True),
            ("---\n\n# Starts with a divider\n", False),
            ("# Body\n\n---\nname: shown in an example\n---\n", False),
        ],
        ids=["frontmatter", "after_blank_line", "divider", "later_in_body"],
    )
    def test_validate_catalog_body_frontmatter_reports_warning(
        self, tmp_path: Path, body: str, flagged: bool
    ) -> None:
        _write_item(tmp_path, "subagents", "x", _COMPLETE_METADATA, "subagent.md")
        (tmp_path / "subagents/x/subagent.md").write_text(body, encoding="utf-8")
        issues = validate_catalog(tmp_path)
        found = [i.severity for i in issues if "its own frontmatter" in i.message]
        assert found == (["warning"] if flagged else []), f"Wrong issues: {issues}"
        assert len(issues) == len(found), f"Unexpected extra issues: {issues}"


class TestRunValidate:
    def test_run_validate_clean_catalog_returns_zero(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _write_item(tmp_path, "skills", "x", _COMPLETE_METADATA, "skill.md")
        monkeypatch.setattr(cli_validate, "get_marketplace_root", lambda: tmp_path)
        assert cli_validate.run_validate(Console(quiet=True)) == 0, "Clean catalog must exit 0"

    def test_run_validate_empty_catalog_returns_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(cli_validate, "get_marketplace_root", lambda: tmp_path)
        assert cli_validate.run_validate(Console(quiet=True)) == 1, "Empty catalog must exit 1"

    def test_run_validate_warning_only_returns_zero(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _write_item(tmp_path, "skills", "no-desc", "name: X\n", "skill.md")
        monkeypatch.setattr(cli_validate, "get_marketplace_root", lambda: tmp_path)
        assert cli_validate.run_validate(Console(quiet=True)) == 0, "Warnings alone must exit 0"

    def test_run_validate_error_returns_one(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        item_dir = tmp_path / "skills" / "no-metadata"
        item_dir.mkdir(parents=True)
        (item_dir / "skill.md").write_text("# Body\n", encoding="utf-8")
        monkeypatch.setattr(cli_validate, "get_marketplace_root", lambda: tmp_path)
        assert cli_validate.run_validate(Console(quiet=True)) == 1, "Any error must exit 1"

    def test_run_validate_prints_each_issue_and_a_summary(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "skills" / "broken").mkdir(parents=True)
        _write_item(
            tmp_path,
            "rules",
            "no-desc",
            "name: X\nauthor: a\nversion: 1.0.0\norigin: https://x/y\nalwaysApply: true\n",
            "rule.md",
        )
        monkeypatch.setattr(cli_validate, "get_marketplace_root", lambda: tmp_path)
        output = io.StringIO()
        cli_validate.run_validate(Console(file=output, force_terminal=False, width=500))
        printed = output.getvalue()
        for expected in (
            "ERROR skill/broken: missing metadata.yaml",
            "WARNING rule/no-desc: missing or empty 'description'",
            "1 error(s), 1 warning(s).",
        ):
            assert expected in printed, f"Expected {expected!r} in:\n{printed}"
