"""Tests for marketplace.consts.models — model-strength resolution per agent."""

import pytest

from marketplace.consts.models import (
    AGENT_MODEL_STRENGTHS,
    ModelStrength,
    ModelStrengthError,
    resolve_model,
)
from marketplace.installer import subagent_targets


class TestResolveModel:
    @pytest.mark.parametrize(
        ("agent_id", "strength", "expected"),
        [
            ("claude", ModelStrength.STRONG, "opus"),
            ("claude", ModelStrength.REGULAR, "sonnet"),
            ("claude", ModelStrength.WEAK, "haiku"),
            ("cursor", ModelStrength.STRONG, "claude-opus-4.5"),
            ("copilot", ModelStrength.REGULAR, "gpt-4.1"),
            ("gemini", ModelStrength.WEAK, "gemini-3-flash-lite"),
            ("codex", ModelStrength.STRONG, "gpt-5.1-codex-max"),
        ],
        ids=[
            "claude-strong",
            "claude-regular",
            "claude-weak",
            "cursor-strong",
            "copilot-regular",
            "gemini-weak",
            "codex-strong",
        ],
    )
    def test_resolve_model_returns_expected_model_id(
        self, agent_id: str, strength: ModelStrength, expected: str
    ) -> None:
        assert (
            resolve_model(agent_id, strength) == expected
        ), f"{agent_id}/{strength}: expected {expected}"

    def test_resolve_model_unknown_agent_raises_model_strength_error(self) -> None:
        with pytest.raises(ModelStrengthError, match="No model-strength mapping"):
            resolve_model("vim", ModelStrength.STRONG)

    def test_resolve_model_unmapped_strength_raises_model_strength_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(AGENT_MODEL_STRENGTHS, "claude", {ModelStrength.WEAK: "haiku"})
        with pytest.raises(ModelStrengthError, match="has no model mapped for strength"):
            resolve_model("claude", ModelStrength.STRONG)

    @pytest.mark.parametrize("strength", list(ModelStrength))
    def test_resolve_model_every_subagent_target_maps_every_strength(
        self, strength: ModelStrength
    ) -> None:
        for agent_id in subagent_targets():
            assert resolve_model(agent_id, strength), f"{agent_id}/{strength}: no model"
