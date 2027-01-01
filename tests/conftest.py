"""Global fixtures shared across all marketplace test modules."""

import io
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from prompt_toolkit.application import Application, create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from rich.console import Console

import marketplace.installer as _installer
from marketplace.kind_catalog import loader as catalog
from marketplace.kind_catalog.models import Command, ExternalPlugin, Plugin, Rule, Skill, Subagent

_SUBPROCESS = "marketplace.installer.install.subprocess"


@pytest.fixture(autouse=True)
def _forbid_real_external_installs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any test that would run a third-party install command on this machine."""

    def _refuse(command: str, **_: object) -> None:
        pytest.fail(f"Test tried to run a real install command: {command}")

    monkeypatch.setattr(_SUBPROCESS, SimpleNamespace(run=_refuse))


@pytest.fixture
def shell(_forbid_real_external_installs: None, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Record external install commands in `commands` instead of running them.

    Set `returncode` or `error` to simulate a failing install.
    """
    recorder = SimpleNamespace(returncode=0, error=None, commands=[])

    def _run(command: str, **_: object) -> SimpleNamespace:
        recorder.commands.append(command)
        if recorder.error:
            raise recorder.error
        return SimpleNamespace(returncode=recorder.returncode)

    monkeypatch.setattr(_SUBPROCESS, SimpleNamespace(run=_run))
    return recorder


@pytest.fixture
def console() -> Console:
    """A wide, colorless console that records what it prints; read it with `export_text()`."""
    return Console(file=io.StringIO(), record=True, force_terminal=False, width=200)


@pytest.fixture
def press(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., None]]:
    """Answer the real InquirerPy prompts with keystrokes: press(<prompt 1>, <prompt 2>, ...).

    Every prompt reads its own closed pipe, so a missing or incomplete answer fails
    right away instead of waiting forever for a key.
    """
    answers: list[str] = []
    real_run = Application.run

    def _run(app: Application[Any], *args: Any, **kwargs: Any) -> Any:
        if not answers:
            pytest.fail("A prompt was shown that the test did not answer")
        with create_pipe_input() as pipe:
            pipe.send_text(answers.pop(0))
            pipe.close()
            app.input = pipe
            return real_run(app, *args, **kwargs)

    monkeypatch.setattr(Application, "run", _run)
    with create_app_session(output=DummyOutput()):
        yield lambda *keys: answers.extend(keys)
    assert not answers, f"Prompts that never appeared: {answers}"


@pytest.fixture(autouse=True)
def _reset_template_env() -> None:
    """Clear the Jinja2 Environment cache before each test.

    Prevents a stale Environment (pointing at a previous marketplace root)
    from leaking into subsequent tests that monkeypatch get_marketplace_root.
    """
    _installer.clear_template_env_cache()


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    """An empty project directory to install artifacts into."""
    return tmp_path / "project"


@pytest.fixture
def fake_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fake marketplace root that load_catalog() resolves to."""
    monkeypatch.setattr(catalog, "get_marketplace_root", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def sample_skill() -> Skill:
    return Skill(
        id="sample-skill",
        name="Sample Skill",
        description="A skill used in tests",
        version="1.0.0",
        content="# Sample skill body\n",
    )


@pytest.fixture
def sample_plugin() -> Plugin:
    return Plugin(
        id="sample-plugin",
        name="Sample Plugin",
        description="A plugin used in tests",
        version="1.0.0",
        content="# Sample plugin body\n",
    )


@pytest.fixture
def sample_rule() -> Rule:
    return Rule(
        id="sample-rule",
        name="Sample Rule",
        description="A rule used in tests",
        version="1.0.0",
        globs=["src/**/*.py"],
        always_apply=True,
        content="# Sample rule body\n",
    )


@pytest.fixture
def sample_command() -> Command:
    return Command(
        id="sample-command",
        name="Sample Command",
        description="A command used in tests",
        version="1.0.0",
        content="# Sample command body\n",
    )


@pytest.fixture
def sample_subagent() -> Subagent:
    return Subagent(
        id="sample-subagent",
        name="Sample Subagent",
        description="A subagent used in tests",
        version="1.0.0",
        content="# Sample subagent body\n",
        model_strength="weak",
    )


@pytest.fixture
def sample_external_plugin() -> ExternalPlugin:
    return ExternalPlugin(
        id="sample-external",
        name="Sample External",
        description="An external plugin used in tests",
        version="1.0.0",
        source="https://example.com/sample",
        install="sample-installer --yes",
    )
