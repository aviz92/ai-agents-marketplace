"""Tests for the built wheel — what users get from `uvx`, not what the source tree does.

Deselected by default because they build and install the package; run `pytest -m package`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from marketplace.installer import (
    command_targets,
    install_to_target,
    rule_targets,
    subagent_targets,
    targets,
)
from marketplace.kind_catalog.loader import load_catalog
from marketplace.kind_catalog.models import CatalogItem
from marketplace.manifest import save_manifest

pytestmark = pytest.mark.package

_PACKAGE_DIR = "import marketplace; print(marketplace.__path__[0])"
_LIST_CATALOG = """
import json
from marketplace.kind_catalog.loader import load_catalog
print(json.dumps([[item.kind, item.id, item.version] for item in load_catalog()]))
"""

_Run = Callable[..., str]


def _checked(command: list[str], cwd: Path) -> str:
    """Run a command and return its stdout, failing the test with its output on an error.

    PYTHONPATH is dropped: with it, the installed CLI could silently import the source tree.
    """
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)
    if result.returncode:
        pytest.fail(f"{command} exited {result.returncode}:\n{result.stdout}\n{result.stderr}")
    return result.stdout


def _read_tree(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.fixture(scope="module", name="run_installed")
def _run_installed(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> _Run:
    """Build the wheel, install it into a clean environment, and return a runner for its bin/."""
    if (uv := shutil.which("uv")) is None:
        pytest.fail("uv is required to build and install the package")
    work = tmp_path_factory.mktemp("package")
    _checked([uv, "build", "--wheel", "--out-dir", str(work / "dist")], request.config.rootpath)
    (wheel,) = (work / "dist").glob("*.whl")
    _checked([uv, "venv", str(work / "venv")], work)
    python = work / "venv" / "bin" / "python"
    _checked([uv, "pip", "install", "--python", str(python), str(wheel)], work)

    def _run(name: str, *args: str, cwd: Path = work) -> str:
        return _checked([str(python.parent / name), *args], cwd)

    package_dir = Path(_run("python", "-c", _PACKAGE_DIR).strip()).resolve()
    assert package_dir.is_relative_to(
        work.resolve()
    ), f"Testing the wrong package: {package_dir} is not the installed wheel"
    return _run


def _whole_catalog_per_target() -> dict[str, list[CatalogItem]]:
    """Every artifact for every target that supports its kind (external plugins excluded)."""
    catalog = load_catalog()
    per_target: dict[str, list[CatalogItem]] = {}
    for registry, kinds in (
        (targets(), {"skill", "plugin"}),
        (rule_targets(), {"rule"}),
        (command_targets(), {"command"}),
        (subagent_targets(), {"subagent"}),
    ):
        for target_id in registry:
            per_target.setdefault(target_id, []).extend(i for i in catalog if i.kind in kinds)
    return per_target


class TestInstalledPackage:
    def test_installed_package_ships_the_whole_catalog(self, run_installed: _Run) -> None:
        shipped = json.loads(run_installed("python", "-c", _LIST_CATALOG))
        authored = [[item.kind, item.id, item.version] for item in load_catalog()]
        assert authored, "The source catalog is empty — this test would check nothing"
        assert shipped == authored, "The wheel does not ship the same catalog as the repo"

    def test_installed_cli_writes_the_same_files_as_the_source(
        self, run_installed: _Run, tmp_path: Path
    ) -> None:
        """Sync every artifact to every target from the wheel, then compare byte for byte."""
        from_source, from_wheel = tmp_path / "source", tmp_path / "wheel"
        from_wheel.mkdir()
        per_target = _whole_catalog_per_target()
        for target_id, items in per_target.items():
            install_to_target(target_id, items, from_source)

        manifest = save_manifest(from_wheel, per_target)
        run_installed("agents-marketplace", "sync", "--all", cwd=from_wheel)
        manifest.unlink()

        expected, actual = _read_tree(from_source), _read_tree(from_wheel)
        assert expected, "Nothing was installed from source — this test would check nothing"
        assert actual.keys() == expected.keys(), "The wheel installs a different set of files"
        different = [path for path, content in expected.items() if actual[path] != content]
        assert not different, f"Files differ from a source install: {different}"

    def test_installed_cli_validate_passes(self, run_installed: _Run) -> None:
        output = run_installed("agents-marketplace", "validate")
        assert "All artifacts valid" in output, f"Unexpected output: {output}"
