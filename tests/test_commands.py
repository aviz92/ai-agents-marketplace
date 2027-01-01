"""Tests for marketplace.cli.commands — argument wiring and exit codes of every command."""

import importlib.metadata
import runpy
import sys
from pathlib import Path

import pytest
from rich.console import Console

from marketplace.cli import commands
from marketplace.consts.manifest import MANIFEST_NAME


def _stub_run_sync(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    captured: dict[str, object] = {}

    def _fake_run_sync(
        console: object, project_dir: object, install_all: bool, force: bool, filename: str
    ) -> None:
        captured.update(install_all=install_all, force=force, filename=filename)

    monkeypatch.setattr(commands, "run_sync", _fake_run_sync)
    return captured


class TestSyncCliFilenameWiring:
    def test_sync_cli_without_filename_flag_uses_manifest_name_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured = _stub_run_sync(monkeypatch)
        monkeypatch.setattr(sys, "argv", ["agents-marketplace", "sync"])
        commands.main()
        assert (
            captured["filename"] == MANIFEST_NAME
        ), f"Wrong default filename: {captured['filename']}"

    def test_sync_cli_with_filename_flag_forwards_custom_value(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured = _stub_run_sync(monkeypatch)
        monkeypatch.setattr(
            sys, "argv", ["agents-marketplace", "sync", "--filename", "custom.yaml"]
        )
        commands.main()
        assert (
            captured["filename"] == "custom.yaml"
        ), f"Custom filename not forwarded: {captured['filename']}"

    def test_sync_cli_filename_flag_combined_with_all_and_force(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured = _stub_run_sync(monkeypatch)
        monkeypatch.setattr(
            sys,
            "argv",
            ["agents-marketplace", "sync", "--all", "--force", "--filename", "custom.yaml"],
        )
        commands.main()
        assert captured == {
            "install_all": True,
            "force": True,
            "filename": "custom.yaml",
        }, f"Flags not all forwarded correctly: {captured}"


class TestGenerateCommand:
    def test_generate_cli_runs_in_current_directory(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        calls: list[Path] = []
        monkeypatch.setattr(
            commands, "run_generate", lambda console, project_dir: calls.append(project_dir)
        )
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(sys, "argv", ["agents-marketplace", "generate"])
        commands.main()
        assert calls == [tmp_path], f"Wrong project dir: {calls}"


class TestValidateCommand:
    def test_validate_cli_clean_catalog_does_not_exit(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[Console] = []

        def _clean(console: Console) -> int:
            calls.append(console)
            return 0

        monkeypatch.setattr(commands, "run_validate", _clean)
        monkeypatch.setattr(sys, "argv", ["agents-marketplace", "validate"])
        commands.main()
        assert len(calls) == 1, f"run_validate must run once, ran {len(calls)} times"

    def test_validate_cli_errors_exit_with_the_same_code(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(commands, "run_validate", lambda console: 1)
        monkeypatch.setattr(sys, "argv", ["agents-marketplace", "validate"])
        with pytest.raises(SystemExit) as exit_info:
            commands.main()
        assert exit_info.value.code == 1, f"Wrong exit code: {exit_info.value.code}"


class TestVerbosity:
    @pytest.mark.parametrize("command", ["generate", "sync", "validate"])
    @pytest.mark.parametrize(("verbosity", "quiet"), [("0", True), ("1", False)])
    def test_cli_verbosity_zero_silences_the_console(
        self, monkeypatch: pytest.MonkeyPatch, command: str, verbosity: str, quiet: bool
    ) -> None:
        consoles: list[Console] = []
        monkeypatch.setattr(
            commands, f"run_{command}", lambda console, *_: consoles.append(console)
        )
        monkeypatch.setattr(sys, "argv", ["agents-marketplace", command, "--verbosity", verbosity])
        commands.main()
        assert [console.quiet for console in consoles] == [quiet], f"{command}: wrong quiet flag"


class TestVersion:
    def test_version_falls_back_to_dev_when_package_is_not_installed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _not_installed(name: str) -> str:
            raise importlib.metadata.PackageNotFoundError(name)

        monkeypatch.setattr(importlib.metadata, "version", _not_installed)
        module = runpy.run_path(commands.__file__)
        assert module["_VERSION"] == "dev", f"Wrong fallback version: {module['_VERSION']}"
