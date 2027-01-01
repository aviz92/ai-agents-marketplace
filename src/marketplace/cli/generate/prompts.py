"""Prompts for the interactive generate flow — pick items, pick targets, confirm."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from InquirerPy import inquirer
from InquirerPy.base.control import Choice
from InquirerPy.separator import Separator
from rich.console import Console

from marketplace.cli.generate.render import description_width, item_row, picker_header
from marketplace.consts import display
from marketplace.consts.agents import AGENT_CLAUDE, TARGET_AGENTS
from marketplace.consts.kinds import (
    COMMAND_TARGET_GROUPS,
    RULE_TARGET_GROUPS,
    SKILLS_TARGET_GROUPS,
    SUBAGENT_TARGET_GROUPS,
)
from marketplace.consts.manifest import MANIFEST_NAME
from marketplace.installer import command_targets, rule_targets, subagent_targets, targets
from marketplace.installer.models import CommandTargetInfo, RuleTargetInfo, SubagentTargetInfo
from marketplace.kind_catalog.models import CatalogItem
from marketplace.kind_catalog.registry import all_kinds


def build_item_choices(catalog: list[CatalogItem], project_dir: Path) -> list[Choice | Separator]:
    """Build picker rows with catalog *indexes* as values.

    InquirerPy runs `dataclasses.asdict()` on every Choice, which deep-converts
    dataclass values into plain dicts — so values must never be CatalogItem itself.
    """
    desc_width = description_width()
    choices: list[Choice | Separator] = [Separator(f"  {picker_header()}")]
    indexed_catalog = list(enumerate(catalog))
    for cfg in all_kinds():
        if not (
            kind_indexed := [(i, item) for i, item in indexed_catalog if item.kind == cfg.kind_name]
        ):
            continue
        section = f"{cfg.icon} {cfg.display_name}"
        choices.append(Separator(display.SECTION_SEPARATOR_FMT.format(section=section)))
        choices.extend(
            Choice(value=index, name=item_row(item, project_dir, desc_width))
            for index, item in kind_indexed
        )
    return choices


def prompt_items(catalog: list[CatalogItem], project_dir: Path) -> list[CatalogItem]:
    selected_indexes = inquirer.checkbox(
        message=display.PROMPT_SELECT_ITEMS,
        choices=build_item_choices(catalog, project_dir),
        cycle=True,
        transformer=lambda result: display.SELECTED_COUNT_FMT.format(count=len(result)),
    ).execute()
    return [catalog[index] for index in selected_indexes]


def _target_choice_name(target_id: str) -> str:
    target = targets()[target_id]
    return display.TARGET_CHOICE_FMT.format(label=target.label, covers=", ".join(target.covers))


def _prompt_targets(detected: set[str]) -> list[str]:
    agents_detected = bool(detected - {AGENT_CLAUDE})
    choices = [
        Choice(
            value=AGENT_CLAUDE,
            name=_target_choice_name(AGENT_CLAUDE),
            enabled=AGENT_CLAUDE in detected or not detected,
        ),
        Choice(
            value=TARGET_AGENTS,
            name=_target_choice_name(TARGET_AGENTS),
            enabled=agents_detected or not detected,
        ),
    ]
    return inquirer.checkbox(
        message=display.PROMPT_SKILL_TARGETS, choices=choices, cycle=True
    ).execute()


def _prompt_agent_targets(
    target_map: Mapping[str, RuleTargetInfo | CommandTargetInfo | SubagentTargetInfo],
    message: str,
    detected: set[str],
) -> list[str]:
    any_detected = bool(detected & set(target_map))
    choices = [
        Choice(
            value=target_id,
            name=display.TARGET_CHOICE_FMT.format(
                label=target.label, covers=", ".join(target.covers)
            ),
            enabled=target_id in detected or not any_detected,
        )
        for target_id, target in target_map.items()
    ]
    return inquirer.checkbox(message=message, choices=choices, cycle=True).execute()


def _prompt_rule_targets(detected: set[str]) -> list[str]:
    return _prompt_agent_targets(rule_targets(), display.PROMPT_RULE_TARGETS, detected)


def _prompt_command_targets(detected: set[str]) -> list[str]:
    return _prompt_agent_targets(command_targets(), display.PROMPT_COMMAND_TARGETS, detected)


def _prompt_subagent_targets(detected: set[str]) -> list[str]:
    return _prompt_agent_targets(subagent_targets(), display.PROMPT_SUBAGENT_TARGETS, detected)


def prompt_all_targets(
    console: Console, selected: list[CatalogItem], detected: set[str]
) -> tuple[list[str], list[str], list[str], list[str]]:
    has_skills = any(item.config.kind_category in SKILLS_TARGET_GROUPS for item in selected)
    has_rules = any(item.config.kind_category in RULE_TARGET_GROUPS for item in selected)
    has_commands = any(item.config.kind_category in COMMAND_TARGET_GROUPS for item in selected)
    has_subagents = any(item.config.kind_category in SUBAGENT_TARGET_GROUPS for item in selected)
    skill_targets = _prompt_targets(detected) if has_skills else []
    rule_target_ids = _prompt_rule_targets(detected) if has_rules else []
    command_target_ids = _prompt_command_targets(detected) if has_commands else []
    subagent_target_ids = _prompt_subagent_targets(detected) if has_subagents else []
    if has_skills and not skill_targets:
        console.print(display.MSG_NO_SKILL_TARGETS)
    if has_rules and not rule_target_ids:
        console.print(display.MSG_NO_RULE_TARGETS)
    if has_commands and not command_target_ids:
        console.print(display.MSG_NO_COMMAND_TARGETS)
    if has_subagents and not subagent_target_ids:
        console.print(display.MSG_NO_SUBAGENT_TARGETS)
    return skill_targets, rule_target_ids, command_target_ids, subagent_target_ids


def prompt_manifest_filename() -> str:
    if not (filename := inquirer.text(message=display.PROMPT_MANIFEST_FILENAME).execute().strip()):
        return MANIFEST_NAME
    return filename if filename.endswith((".yaml", ".yml")) else f"{filename}.yaml"
