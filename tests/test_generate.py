"""Tests for marketplace.cli.generate — manifest filename normalization and validation."""

import io
import os
from collections.abc import Callable
from pathlib import Path

import pytest
from rich.console import Console

from marketplace.cli import run_sync
from marketplace.cli.generate import flow, prompts, render
from marketplace.consts import display
from marketplace.consts.manifest import MANIFEST_NAME
from marketplace.installer import install_skills_to_target
from marketplace.kind_catalog.models import CatalogItem, ExternalPlugin
from marketplace.manifest import load_manifest

_ENTER = "\r"
_SPACE = " "
_SELECT_ALL = "\x01"  # Ctrl-A
_INVERT = "\x12"  # Ctrl-R: toggles every row
_CTRL_C = "\x03"


class _FakeTextPrompt:
    def __init__(self, answer: str) -> None:
        self._answer = answer

    def execute(self) -> str:
        return self._answer


def _stub_answer(monkeypatch: pytest.MonkeyPatch, answer: str) -> None:
    monkeypatch.setattr(prompts.inquirer, "text", lambda **_: _FakeTextPrompt(answer))


class TestPromptManifestFilename:
    @pytest.mark.parametrize("answer", ["", "   "], ids=["empty", "whitespace_only"])
    def test_prompt_manifest_filename_blank_answer_returns_default(
        self, monkeypatch: pytest.MonkeyPatch, answer: str
    ) -> None:
        _stub_answer(monkeypatch, answer)
        assert (
            prompts.prompt_manifest_filename() == MANIFEST_NAME
        ), f"Blank answer must fall back to {MANIFEST_NAME}"

    def test_prompt_manifest_filename_no_extension_appends_yaml(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _stub_answer(monkeypatch, "custom")
        assert (
            prompts.prompt_manifest_filename() == "custom.yaml"
        ), "Filename without an extension must get .yaml appended"

    @pytest.mark.parametrize(
        "answer", ["custom.yaml", "custom.yml"], ids=["yaml_extension", "yml_extension"]
    )
    def test_prompt_manifest_filename_existing_extension_left_unchanged(
        self, monkeypatch: pytest.MonkeyPatch, answer: str
    ) -> None:
        _stub_answer(monkeypatch, answer)
        assert (
            prompts.prompt_manifest_filename() == answer
        ), f"Filename already ending in .yaml/.yml must not be altered, got different from {answer}"

    def test_prompt_manifest_filename_strips_surrounding_whitespace(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _stub_answer(monkeypatch, "  custom.yaml  ")
        assert (
            prompts.prompt_manifest_filename() == "custom.yaml"
        ), "Surrounding whitespace must be stripped before use"


class TestRunGeneratePathTraversal:
    def test_run_generate_path_traversal_filename_reports_error_without_writing(
        self, monkeypatch: pytest.MonkeyPatch, sample_skill: CatalogItem, project_dir: Path
    ) -> None:
        project_dir.mkdir(parents=True)
        monkeypatch.setattr(flow, "load_catalog", lambda: [sample_skill])
        monkeypatch.setattr(
            flow.prompts, "prompt_items", lambda catalog, project_dir: [sample_skill]
        )
        monkeypatch.setattr(
            flow.prompts,
            "prompt_all_targets",
            lambda console, selected, detected: (["claude"], [], [], []),
        )
        monkeypatch.setattr(flow.prompts, "prompt_manifest_filename", lambda: "../escaped.yaml")

        output = io.StringIO()
        console = Console(file=output, force_terminal=False)
        flow.run_generate(console, project_dir)

        assert (
            "Invalid" in output.getvalue()
        ), f"Expected an invalid-filename message, got: {output.getvalue()!r}"
        assert not (
            project_dir.parent / "escaped.yaml"
        ).exists(), "Nothing must be written outside project_dir"


class TestPromptItems:
    @pytest.mark.parametrize(
        ("keys", "expected"),
        [
            (_ENTER, []),
            (_SPACE + _ENTER, ["sample-skill"]),
            (_SELECT_ALL + _ENTER, ["sample-skill", "sample-rule"]),
        ],
        ids=["none", "first", "all"],
    )
    def test_prompt_items_returns_selected_catalog_items(
        self,
        request: pytest.FixtureRequest,
        press: Callable[..., None],
        keys: str,
        expected: list[str],
    ) -> None:
        press(keys)
        catalog = [request.getfixturevalue(name) for name in ("sample_rule", "sample_skill")]
        selected = prompts.prompt_items(catalog, request.getfixturevalue("project_dir"))
        assert {item.id for item in selected} == set(expected), f"Wrong selection: {selected}"


class TestPromptAllTargets:
    @pytest.fixture(name="preselected")
    def _preselected(
        self, request: pytest.FixtureRequest, press: Callable[..., None], console: Console
    ) -> Callable[[str, set[str]], list[str]]:
        """Accept the prompt as shown and return the targets that were already ticked."""

        def _accept(fixture_name: str, detected: set[str]) -> list[str]:
            press(_ENTER)
            item = request.getfixturevalue(fixture_name)
            answers = prompts.prompt_all_targets(console, [item], detected)
            return [target for answer in answers for target in answer]

        return _accept

    @pytest.mark.parametrize(
        ("fixture_name", "detected", "expected"),
        [
            ("sample_skill", set(), ["claude", "agents"]),
            ("sample_skill", {"claude"}, ["claude"]),
            ("sample_skill", {"cursor"}, ["agents"]),
            ("sample_skill", {"claude", "cursor"}, ["claude", "agents"]),
            ("sample_rule", set(), ["cursor", "copilot", "claude", "codex", "gemini"]),
            ("sample_rule", {"cursor", "codex"}, ["cursor", "codex"]),
            ("sample_command", {"codex"}, ["claude", "cursor", "gemini", "copilot"]),
            ("sample_command", {"gemini"}, ["gemini"]),
            ("sample_subagent", {"codex"}, ["codex"]),
        ],
    )
    def test_prompt_all_targets_preselects_detected_agents(
        self,
        preselected: Callable[[str, set[str]], list[str]],
        fixture_name: str,
        detected: set[str],
        expected: list[str],
    ) -> None:
        """Nothing relevant detected preselects every target; otherwise only the detected ones."""
        chosen = preselected(fixture_name, detected)
        assert sorted(chosen) == sorted(expected), f"Wrong preselection: {chosen}"

    @pytest.mark.parametrize(
        ("fixture_name", "message"),
        [
            ("sample_skill", "No skill/plugin target selected"),
            ("sample_plugin", "No skill/plugin target selected"),
            ("sample_rule", "No rule target selected"),
            ("sample_command", "No command target selected"),
            ("sample_subagent", "No sub-agent target selected"),
        ],
    )
    def test_prompt_all_targets_nothing_chosen_warns_about_that_kind(
        self,
        request: pytest.FixtureRequest,
        press: Callable[..., None],
        fixture_name: str,
        message: str,
    ) -> None:
        press(_INVERT + _ENTER)
        console = request.getfixturevalue("console")
        answers = prompts.prompt_all_targets(
            console, [request.getfixturevalue(fixture_name)], set()
        )
        assert answers == ([], [], [], []), f"Expected no targets, got {answers}"
        printed = console.export_text()
        assert message in printed, f"Missing warning: {printed!r}"


class TestRunGenerate:
    @pytest.fixture(name="generate")
    def _generate(
        self,
        request: pytest.FixtureRequest,
        monkeypatch: pytest.MonkeyPatch,
        project_dir: Path,
        press: Callable[..., None],
    ) -> Callable[..., str]:
        """Run the flow over the given sample items, answering its prompts; return the output."""
        project_dir.mkdir(parents=True)

        def _run(fixture_names: list[str], *answers: str) -> str:
            items = [request.getfixturevalue(name) for name in fixture_names]
            monkeypatch.setattr(flow, "load_catalog", lambda: items)
            press(*answers)
            console = request.getfixturevalue("console")
            flow.run_generate(console, project_dir)
            return console.export_text()

        return _run

    def test_run_generate_manifest_can_be_synced(
        self, monkeypatch: pytest.MonkeyPatch, project_dir: Path, generate: Callable[..., str]
    ) -> None:
        """Pick everything, accept the detected targets, name the file, then sync the result."""
        (project_dir / ".claude").mkdir()
        samples = ["sample_skill", "sample_rule", "sample_command", "sample_subagent"]
        generate(samples, _SELECT_ALL + _ENTER, *[_ENTER] * 4, "team" + _ENTER)
        manifest = load_manifest(project_dir, "team.yaml")
        assert manifest is not None, "team.yaml was not written"
        assert manifest.per_agent == {
            "claude": {
                "skills": ["sample-skill"],
                "rules": ["sample-rule"],
                "commands": ["sample-command"],
                "subagents": ["sample-subagent"],
            }
        }, f"Wrong manifest: {manifest.per_agent}"

        monkeypatch.setattr("marketplace.cli.sync.flow.load_catalog", flow.load_catalog)
        run_sync(Console(quiet=True), project_dir, install_all=True, filename="team.yaml")
        for path in (
            "skills/sample-skill/SKILL.md",
            "rules/sample-rule.md",
            "commands/sample-command.md",
            "agents/sample-subagent.md",
        ):
            assert (project_dir / ".claude" / path).is_file(), f"{path} not installed"

    def test_run_generate_empty_catalog_reports_and_stops(
        self, generate: Callable[..., str]
    ) -> None:
        printed = generate([])
        assert "No artifacts found" in printed, f"Got: {printed!r}"

    @pytest.mark.parametrize(
        ("answers", "message"),
        [
            ([_ENTER], "Nothing selected"),
            ([_SPACE + _ENTER, _INVERT + _ENTER], "No targets selected"),
            ([_CTRL_C], "Cancelled."),
            ([_SPACE + _ENTER, _CTRL_C], "Cancelled."),
            ([_SPACE + _ENTER, _ENTER, _CTRL_C], "Cancelled."),
        ],
        ids=["no_items", "no_targets", "cancel_items", "cancel_targets", "cancel_filename"],
    )
    def test_run_generate_stopped_early_writes_no_manifest(
        self, project_dir: Path, generate: Callable[..., str], answers: list[str], message: str
    ) -> None:
        printed = generate(["sample_skill"], *answers)
        assert message in printed, f"Missing {message!r}: {printed!r}"
        assert not list(project_dir.iterdir()), "A stopped flow must write nothing"

    @pytest.mark.parametrize(
        ("samples", "answers"),
        [
            (["sample_external_plugin"], [_SPACE + _ENTER, _ENTER]),
            (
                ["sample_skill", "sample_external_plugin"],
                [_SELECT_ALL + _ENTER, _INVERT + _ENTER, _ENTER],
            ),
        ],
        ids=["external_only_skips_target_prompts", "kept_when_no_target_is_chosen"],
    )
    def test_run_generate_external_plugin_is_saved_without_targets(
        self,
        project_dir: Path,
        generate: Callable[..., str],
        samples: list[str],
        answers: list[str],
    ) -> None:
        generate(samples, *answers)
        manifest = load_manifest(project_dir)
        assert manifest is not None, f"{MANIFEST_NAME} was not written"
        assert manifest.flat == {"external-plugins": ["sample-external"]}, f"Got {manifest.flat}"
        assert not manifest.per_agent, f"No agent was chosen, got {manifest.per_agent}"


class TestRender:
    @pytest.mark.parametrize(
        ("columns", "expected"),
        [
            (10, display.DESCRIPTION_MIN_WIDTH),
            (display.FIXED_ROW_COLUMNS + 50, 50),
            (1000, display.DESCRIPTION_MAX_WIDTH),
        ],
        ids=["narrow", "fits", "wide"],
    )
    def test_description_width_follows_terminal_within_limits(
        self, monkeypatch: pytest.MonkeyPatch, columns: int, expected: int
    ) -> None:
        monkeypatch.setattr(
            render.shutil, "get_terminal_size", lambda: os.terminal_size((columns, 20))
        )
        width = render.description_width()
        assert width == expected, f"{columns} columns: expected {expected}, got {width}"

    def test_item_row_clips_long_values_so_columns_stay_aligned(
        self, project_dir: Path, sample_skill: CatalogItem
    ) -> None:
        sample_skill.name = "N" * 60
        sample_skill.description = "D" * 60
        row = render.item_row(sample_skill, project_dir, 20)
        header = render.picker_header()
        assert [i for i, char in enumerate(row) if char == "│"] == [
            i for i, char in enumerate(header) if char == "│"
        ], f"Columns misaligned:\n{header}\n{row}"
        assert row.endswith("D" * 19 + display.ELLIPSIS), f"Description not clipped: {row}"

    def test_print_summary_shows_action_per_item_and_target_dirs(
        self,
        project_dir: Path,
        console: Console,
        sample_skill: CatalogItem,
        sample_external_plugin: ExternalPlugin,
    ) -> None:
        install_skills_to_target("claude", [sample_skill], project_dir)
        sample_skill.version = "2.0.0"
        render.print_summary(
            console,
            [sample_skill, sample_external_plugin],
            project_dir,
            ["claude"],
            [".cursor/rules"],
        )
        printed = console.export_text()
        rows = {
            line.split("│")[1].strip(): line
            for line in printed.splitlines()
            if line.count("│") == 5
        }
        assert display.ACTION_UPDATE in rows["Sample Skill"], f"Wrong action: {rows}"
        assert display.ACTION_INSTALL in rows["Sample External"], f"Wrong action: {rows}"
        for directory in (".claude/skills", ".cursor/rules"):
            assert directory in printed, f"{directory} not listed"

    def test_print_summary_without_targets_omits_directories_panel(
        self, project_dir: Path, console: Console, sample_external_plugin: ExternalPlugin
    ) -> None:
        render.print_summary(console, [sample_external_plugin], project_dir, [], [])
        assert display.TITLE_TARGET_DIRS not in console.export_text(), "Empty panel was printed"
