from __future__ import annotations

import re

TEMPLATES_DIR_NAME = "templates"
SKILL_TEMPLATE = "skill.md.j2"
SKILL_OUTPUT_FILE = "SKILL.md"
PLUGIN_TEMPLATE = "plugin.md.j2"
PLUGIN_OUTPUT_FILE = "PLUGIN.md"
CLAUDE_MD_FALLBACK = "Refer to ../AGENTS.md\n"

RULES_DIR_FMT = ".{agent}/rules"
RULE_FILENAME_FMT = "{{id}}.{extension}"
RULE_TEMPLATE_FMT = "rule.{agent}.{extension}.j2"
RULE_REFERENCE_NOTE_FMT = "Project rules live in `{rules_dir}/` — read and follow every file there."

COMMANDS_DIR_FMT = ".{agent}/commands"
COMMAND_FILENAME_FMT = "{{id}}.{extension}"
COMMAND_TEMPLATE_FMT = "command.{agent}.{extension}.j2"

SUBAGENTS_DIR_FMT = ".{agent}/agents"
SUBAGENT_FILENAME_FMT = "{{id}}.{extension}"
COPILOT_SUBAGENT_FILENAME_FMT = "{id}.agent.md"
SUBAGENT_TEMPLATE_FMT = "subagent.{agent}.{extension}.j2"

# Formats that reject or do not document a `version` field carry it in a comment instead.
VERSION_RE = re.compile(r"^(?:# )?version:\s*(\S+)", re.MULTILINE)
