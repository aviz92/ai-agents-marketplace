"""Tests for marketplace.utils — locating the authored content tree."""

from pathlib import Path

import pytest

from marketplace import utils


@pytest.fixture(name="package_dir")
def _package_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pretend the package lives under tmp_path instead of this repo."""
    package = tmp_path / "repo" / "src" / "marketplace"
    package.mkdir(parents=True)
    monkeypatch.setattr(utils, "__file__", str(package / "utils.py"))
    return package.resolve()


class TestGetMarketplaceRoot:
    @pytest.mark.parametrize("content_dir", ["skills", "plugins"])
    def test_get_marketplace_root_source_repo_finds_parent_with_content(
        self, package_dir: Path, content_dir: str
    ) -> None:
        repo = package_dir.parents[1]
        (repo / content_dir).mkdir()
        root = utils.get_marketplace_root()
        assert root == repo, f"Expected {repo}, got {root}"

    def test_get_marketplace_root_installed_wheel_prefers_content_inside_package(
        self, package_dir: Path
    ) -> None:
        (package_dir / "skills").mkdir()
        (package_dir.parents[1] / "skills").mkdir()
        root = utils.get_marketplace_root()
        assert root == package_dir, f"Expected {package_dir}, got {root}"

    def test_get_marketplace_root_no_content_falls_back_to_package_dir(
        self, package_dir: Path
    ) -> None:
        root = utils.get_marketplace_root()
        assert root == package_dir, f"Expected {package_dir}, got {root}"
