"""Tests for marketplace.cli.sync — agent picker, external plugins, and exit codes."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from InquirerPy.base.control import Choice
from rich.console import Console

from marketplace.cli.sync import flow, prompts
from marketplace.cli.sync.render import print_external_results
from marketplace.consts import display
from marketplace.installer import ExternalInstallResult
from marketplace.kind_catalog.models import CatalogItem
from marketplace.manifest import MANIFEST_NAME

_Sync = Callable[..., tuple[object, str]]
_Rows = Callable[[dict[str, list[CatalogItem]]], list[str]]

_ENTER = "\r"
_SPACE = " "
_INVERT = "\x12"  # Ctrl-R: toggles every row
_CTRL_C = "\x03"

_SKILL_FILE = ".claude/skills/sample-skill/SKILL.md"
_RULE_FILE = ".cursor/rules/sample-rule.mdc"
_TWO_AGENTS = "claude:\n  skills: [sample-skill]\ncursor:\n  rules: [sample-rule]\n"
_EXTERNAL_ONLY = "external-plugins: [sample-external]\n"


@pytest.fixture(autouse=True)
def _sample_catalog(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    names = ("sample_skill", "sample_rule", "sample_external_plugin")
    catalog = [request.getfixturevalue(name) for name in names]
    monkeypatch.setattr(flow, "load_catalog", lambda: catalog)


@pytest.fixture(name="sync")
def _sync(project_dir: Path, console: Console, press: Callable[..., None]) -> _Sync:
    """Write a manifest, answer the prompts, run the flow; return (exit code, printed text)."""

    def _run(manifest: str, *answers: str, install_all: bool = False) -> tuple[object, str]:
        project_dir.mkdir(parents=True)
        (project_dir / MANIFEST_NAME).write_text(manifest, encoding="utf-8")
        press(*answers)
        code: object = 0
        try:
            flow.run_sync(console, project_dir, install_all=install_all)
        except SystemExit as error:
            code = error.code
        return code, console.export_text()

    return _run


def _stderr(capsys: pytest.CaptureFixture[str]) -> str:
    """Return stderr with Rich's line wrapping removed."""
    return " ".join(capsys.readouterr().err.split())


class TestSyncAgentSelection:
    @pytest.mark.parametrize(
        ("keys", "expected"),
        [(_ENTER, {_SKILL_FILE, _RULE_FILE}), (_SPACE + _ENTER, {_RULE_FILE})],
        ids=["keep_all", "deselect_first"],
    )
    def test_run_sync_installs_only_selected_agents(
        self, project_dir: Path, sync: _Sync, keys: str, expected: set[str]
    ) -> None:
        code, _ = sync(_TWO_AGENTS, keys)
        installed = {path for path in (_SKILL_FILE, _RULE_FILE) if (project_dir / path).is_file()}
        assert code == 0, f"Wrong exit code: {code}"
        assert installed == expected, f"Wrong files installed: {installed}"

    @pytest.mark.parametrize(
        ("keys", "message"),
        [(_CTRL_C, "Cancelled."), (_INVERT + _ENTER, "No agents selected")],
        ids=["cancelled", "nothing_selected"],
    )
    def test_run_sync_without_selection_exits_zero_and_writes_nothing(
        self, project_dir: Path, sync: _Sync, keys: str, message: str
    ) -> None:
        code, printed = sync(_TWO_AGENTS, keys)
        assert code == 0, f"Wrong exit code: {code}"
        assert message in printed, f"Missing message: {printed!r}"
        written = [path.name for path in project_dir.iterdir()]
        assert written == [MANIFEST_NAME], f"Nothing must be installed, got {written}"


class TestSyncExternalPlugins:
    @pytest.mark.parametrize(
        ("keys", "expected"),
        [("y", ["sample-installer --yes"]), ("n", []), (_CTRL_C, [])],
        ids=["confirmed", "declined", "cancelled"],
    )
    def test_run_sync_external_plugin_runs_only_when_confirmed(
        self, sync: _Sync, shell: SimpleNamespace, keys: str, expected: list[str]
    ) -> None:
        code, _ = sync(_EXTERNAL_ONLY, keys)
        assert shell.commands == expected, f"Wrong commands run: {shell.commands}"
        assert code == 0, f"Wrong exit code: {code}"

    def test_run_sync_install_all_runs_external_plugin_without_asking(
        self, project_dir: Path, sync: _Sync, shell: SimpleNamespace
    ) -> None:
        """Pins today's behavior: --all skips the confirmation prompt."""
        sync(_TWO_AGENTS + _EXTERNAL_ONLY, install_all=True)
        assert shell.commands == ["sample-installer --yes"], f"Wrong commands: {shell.commands}"
        assert (project_dir / _SKILL_FILE).is_file(), "Regular artifacts must install as well"

    def test_run_sync_external_plugin_failure_exits_one(
        self, sync: _Sync, shell: SimpleNamespace
    ) -> None:
        shell.returncode = 3
        code, printed = sync(_EXTERNAL_ONLY, install_all=True)
        assert code == 1, f"Wrong exit code: {code}"
        assert "✗ Sample External" in printed, f"Failure not shown: {printed}"


class TestSyncErrors:
    @pytest.mark.parametrize(
        ("manifest", "message"),
        [
            ("claude:\n  skills: [nope]\n", "not in catalog: skill:nope"),
            ("external-plugins: [nope]\n", "not in catalog: external-plugin:nope"),
            ("claude:\n  skills: []\n", "selected nothing to install"),
            ("{}\n", "selected nothing to install"),
            ("vim:\n  skills: [a]\n", "Unknown target 'vim'"),
        ],
        ids=["unknown_skill", "unknown_external", "empty_target", "empty_manifest", "bad_target"],
    )
    def test_run_sync_unusable_manifest_exits_one_and_explains(
        self, sync: _Sync, capsys: pytest.CaptureFixture[str], manifest: str, message: str
    ) -> None:
        code, _ = sync(manifest, install_all=True)
        stderr = _stderr(capsys)
        assert code == 1, f"Wrong exit code: {code}"
        assert message in stderr, f"Expected {message!r} in {stderr!r}"

    def test_run_sync_one_unknown_item_still_installs_the_rest(
        self, project_dir: Path, sync: _Sync
    ) -> None:
        code, _ = sync("claude:\n  skills: [sample-skill, nope]\n", install_all=True)
        assert code == 1, f"Wrong exit code: {code}"
        assert (project_dir / _SKILL_FILE).is_file(), "The known skill must still install"

    def test_run_sync_missing_manifest_names_the_file(
        self, project_dir: Path, console: Console, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            flow.run_sync(console, project_dir, filename="team.yaml")
        assert exit_info.value.code == 1, f"Wrong exit code: {exit_info.value.code}"
        stderr = _stderr(capsys)
        assert "No team.yaml found" in stderr, f"File not named: {stderr!r}"

    @pytest.mark.parametrize(
        ("manifest", "message"),
        [
            ("claude:\n  skills: [a\nrules: b\n", "YAML syntax error, line 3: expected ',' or ']'"),
            ("claude: \x00\n", "YAML syntax error, unacceptable character #x0000"),
        ],
        ids=["unclosed_list", "control_character"],
    )
    def test_run_sync_manifest_with_yaml_syntax_error_explains_it(
        self, sync: _Sync, capsys: pytest.CaptureFixture[str], manifest: str, message: str
    ) -> None:
        code, _ = sync(manifest, install_all=True)
        stderr = _stderr(capsys)
        assert code == 1, f"Wrong exit code: {code}"
        assert message in stderr, f"Expected {message!r} in {stderr!r}"


class TestPromptSyncAgentsRows:
    @pytest.fixture(name="rows")
    def _rows_fixture(self, monkeypatch: pytest.MonkeyPatch) -> _Rows:
        """Return the text of every row the picker would show."""

        def _rows(per_target: dict[str, list[CatalogItem]]) -> list[str]:
            captured: dict[str, Any] = {}

            def _checkbox(**kwargs: Any) -> SimpleNamespace:
                captured.update(kwargs)
                return SimpleNamespace(execute=lambda: [])

            monkeypatch.setattr(prompts.inquirer, "checkbox", _checkbox)
            prompts.prompt_sync_agents(per_target)
            return [
                str(choice.name if isinstance(choice, Choice) else choice)
                for choice in captured["choices"]
            ]

        return _rows

    def test_rows_are_grouped_by_primary_kind_with_counts(
        self,
        rows: _Rows,
        sample_skill: CatalogItem,
        sample_rule: CatalogItem,
        sample_command: CatalogItem,
    ) -> None:
        shown = rows(
            {
                "cursor": [sample_rule, sample_rule],
                "gemini": [sample_command],
                "claude": [sample_skill, sample_rule],
                "copilot": [],
            }
        )
        text = [" ".join(row.split()) for row in shown if row.strip()]
        assert [row.strip("─ ") for row in text[::2]] == [
            "Skills",
            "Rules",
            "Commands",
        ], f"Wrong sections: {text}"
        assert text[1] == "Claude Code 1 skill → Claude Code", f"Wrong skill row: {text[1]}"
        assert text[3] == "Cursor 2 rules → Cursor", f"Wrong rule row: {text[3]}"
        assert text[5] == "Gemini CLI 1 command → Gemini CLI", f"Wrong command row: {text[5]}"

    def test_rows_skill_targets_gain_plugin_column_when_one_has_plugins(
        self,
        rows: _Rows,
        sample_skill: CatalogItem,
        sample_plugin: CatalogItem,
    ) -> None:
        shown = rows({"claude": [sample_skill, sample_plugin], "agents": [sample_skill]})
        claude, agents = (row for row in shown if "→" in row)
        assert "1 skill" in claude and "1 plugin" in claude, f"Missing count: {claude}"
        assert "1 skill" in agents and display.EMPTY_VALUE in agents, f"Missing dash: {agents}"

    def test_rows_narrow_terminal_truncates_coverage(
        self,
        rows: _Rows,
        monkeypatch: pytest.MonkeyPatch,
        sample_skill: CatalogItem,
    ) -> None:
        monkeypatch.setattr(prompts.shutil, "get_terminal_size", lambda: os.terminal_size((40, 20)))
        (row,) = (row for row in rows({"agents": [sample_skill]}) if "→" in row)
        coverage = row.split("→")[1].strip()
        assert coverage.endswith("…"), f"Coverage not truncated: {coverage}"
        assert len(coverage) == 20, f"Coverage must fit the minimum width: {coverage!r}"

    def test_rows_unknown_target_falls_back_to_its_id(
        self,
        rows: _Rows,
        sample_skill: CatalogItem,
    ) -> None:
        (row,) = (row for row in rows({"vim": [sample_skill]}) if "→" in row)
        assert " ".join(row.split()) == "vim 1 skill →", f"Wrong row: {row!r}"


class TestPrintExternalResults:
    def test_print_external_results_marks_each_outcome(self, console: Console) -> None:
        results = [
            ExternalInstallResult(plugin_id="a", name="Good", command="run a", success=True),
            ExternalInstallResult(plugin_id="b", name="Bad", command="run b", success=False),
        ]
        print_external_results(console, results)
        printed = console.export_text()
        assert "✓ Good  run a" in printed, f"Success row missing: {printed}"
        assert "✗ Bad  run b" in printed, f"Failure row missing: {printed}"
