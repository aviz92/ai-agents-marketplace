# Agents Marketplace

An interactive CLI (`agents-marketplace`) that distributes reusable AI-agent context —
**skills** 🧠, **plugins** 🔌, **rules** 📏, **commands** ⚡, and **sub-agents** 🤖 — into
any project, rendering each artifact into the **native format** every supported AI coding
agent expects. It can also surface **external plugins** 🌐 — third-party artifacts installed
via their own install script.

- **Skills & plugins** are universal: authored once, installed into shared open-standard
  directories (`.claude/skills/`, `.agents/skills/`) that many agents already read.
- **Rules, commands, and sub-agents** are agent-specific: each agent has its own format,
  frontmatter, and location — so one authored artifact is rendered into each target agent's
  native file at install time. *Author once, render many.* Sub-agents also declare a
  `model_strength` (`strong`/`regular`/`weak`) that's resolved to the right concrete model
  name per agent (e.g. Claude → `opus`/`sonnet`/`haiku`, Cursor → `claude-opus-4.5`/...).
- **External plugins** are third-party artifacts with their own install command — the CLI
  just tracks and runs it. `sync` asks before running each one; `sync --all` runs them without
  asking.


## 🎬 Demo

![Terminal demo in five steps: fork the catalog, run generate in your project, commit agents-marketplace.yaml, run sync to write the files, and teammates run sync to get the same setup](assets/agents-marketplace-readme.gif)


## 📖 How to Use

### Prerequisites

- Python ≥ 3.12
- [`uv`](https://docs.astral.sh/uv/) installed (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- A project directory where you write code with AI tools (Claude Code, Cursor, Copilot, etc.)

---

### Step 1 — Fork the repository on GitHub

Go to `https://github.com/aviz92/ai-agents-marketplace` and click **Fork**.

> You now have your own copy at `https://github.com/<your-username>/ai-agents-marketplace`. This is your personal catalog — add your own skills, plugins, rules, commands, and sub-agents here.

Forks can nest — a team can fork the root repo, and a sub-team can fork that
team's fork. Tag provenance as you go:
- Every artifact you author (not one you inherited from a fork) should set
  `origin: https://github.com/org/repo` (full repo URL) in its `metadata.yaml`,
  pointing at your own repo — see
  `skills/create-skill/skill.md` for the full convention.
- If your fork was forked from another team's fork rather than the root
  repo, set `forked_from: org/repo` at the top of `agents-marketplace.yaml`
  to record your immediate parent.

---

### Step 2 — Clone your fork locally

```bash
git clone https://github.com/<your-username>/ai-agents-marketplace
cd ai-agents-marketplace
```

---

### Step 3 — Browse available artifacts

```bash
ls skills/
ls rules/
ls plugins/
ls commands/
ls subagents/
ls external-plugins/
```

---

### Step 4 — Inspect an artifact

```bash
cat skills/create-skill/metadata.yaml
cat skills/create-skill/skill.md
```

> `metadata.yaml` shows `name`, `description`, `version`, and `tags`. `skill.md` contains the markdown instructions installed into your AI tool.

---

### Step 5 — Navigate to the project you want to enhance

```bash
cd /path/to/your-project
```

---

### Step 6 — Run the interactive installer

```bash
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace generate
```

Or run from a local checkout while building your catalog:

```bash
uvx --from /path/to/ai-agents-marketplace agents-marketplace generate
```

> A terminal TUI launches showing all available artifacts with checkboxes. Already-installed items are marked. Items with newer versions show an "update available" badge.

---

### Step 7 — Select artifacts

Use arrow keys + `Space` to check/uncheck, `Enter` to confirm.

---

### Step 8 — Choose install targets

Review pre-checked targets (based on auto-detection) and adjust if needed.

---

### Step 9 — Review the preview

`generate` shows a **Manifest Preview**: each selected artifact with its version, and the target
directories. At this point nothing is installed — `generate` only saves the manifest (Step 10).

> The files themselves are written when you run `sync` (Step 11), on your machine as well as your
> teammates'. For example:
> ```
> .claude/skills/create-skill/SKILL.md
> .claude/rules/no-debug-code.md
> .cursor/rules/no-debug-code.mdc
> .github/instructions/no-debug-code.instructions.md
> ```

---

### Step 10 — Save selection

When prompted for a manifest filename, press enter to accept the default (`agents-marketplace.yaml`) or type a different name — commit the file so teammates get the same setup with one command.

---

### Step 11 — Team sync

Commit `agents-marketplace.yaml` to your project root and every teammate gets the same setup after cloning:

```bash
# Install only agents you choose (prompted)
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync

# Install all agents in the manifest without prompting (CI-friendly)
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --all

# Overwrite already-installed artifacts with the latest version
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --force

# CI-friendly: install all agents and overwrite existing artifacts, no prompting
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --all --force

# Read a manifest with a non-default filename
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --filename custom.yaml
```

```yaml
# agents-marketplace.yaml
claude:
  skills: [create-skill]
  rules: [no-debug-code, subagent-usage]
  commands: [review]
  subagents: [planner, test-runner]
agents:
  skills: [create-skill]
cursor:
  rules: [no-debug-code]
  commands: [review]
  subagents: [planner]
external-plugins:
- caveman
```

- Valid skill/plugin targets: `claude`, `agents`
- Valid rule targets: `claude`, `cursor`, `copilot`, `codex`, `gemini`
- Valid command targets: `claude`, `cursor`, `copilot`, `gemini` (no Codex CLI support for commands)
- Valid subagent targets: `claude`, `cursor`, `copilot`, `codex`, `gemini`
- `external-plugins` is a flat list (not per-agent) — each ID must exist under `external-plugins/`
- Every list must be explicit artifact IDs — no wildcards.
- Unknown IDs are reported and skipped; sync exits non-zero so CI can catch drift.

To keep every clone's artifacts current automatically, wire `sync --all --force` into `.pre-commit-config.yaml` as a local hook:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: agents-marketplace-sync
        name: Sync agents-marketplace artifacts
        entry: uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --all --force
        language: system
        pass_filenames: false
        files: ^agents-marketplace\.yaml$
```

`--all` skips the interactive prompt and `--force` overwrites artifacts already on disk, so the hook always installs exactly what `agents-marketplace.yaml` declares whenever that file changes.

The easiest way to create this file: run `generate` once and accept the default filename at the prompt — the manifest snapshots everything currently installed (all targets), so re-saving never drops previously installed artifacts.

---

### Step 12 — Add your own artifact

**Skill**

```bash
cd /path/to/ai-agents-marketplace
mkdir -p skills/my-new-skill
```

```yaml
# skills/my-new-skill/metadata.yaml
name: My New Skill
description: One-line description shown in the picker
tags: [custom]
author: your-name
version: 1.0.0
```

```markdown
<!-- skills/my-new-skill/skill.md -->
# My New Skill

Instructions for the AI agent go here...
```

Installed as `<target>/<skill-id>/SKILL.md` in every selected skill target. A skill may also bundle extra files (e.g. `assets/template.md`) next to `skill.md`; they are copied as-is, preserving relative paths.

**Rule**

```bash
mkdir -p rules/my-new-rule
```

```yaml
# rules/my-new-rule/metadata.yaml
name: Human Readable Name
description: One-line description
tags: [optional]
author: your-name
version: 1.0.0
globs: ["src/**/*.py"]   # Cursor `globs` / Copilot `applyTo`
alwaysApply: true        # Cursor: rule is always active
```

One authored rule produces per-target files: `.cursor/rules/<id>.mdc`, `.github/instructions/<id>.instructions.md`, `.claude/rules/<id>.md`, `.codex/rules/<id>.md`, `.gemini/rules/<id>.md`.

**Plugin**

Identical to a skill, but under `plugins/<plugin-id>/` with the body in `plugin.md`.

**Command**

```bash
mkdir -p commands/my-new-command
```

```yaml
# commands/my-new-command/metadata.yaml
name: My New Command
description: One-line description
tags: [optional]
author: your-name
version: 1.0.0
```

```markdown
<!-- commands/my-new-command/command.md -->
Instructions the slash command runs...
```

Installed as `.claude/commands/<id>.md`, `.cursor/commands/<id>.md`, `.gemini/commands/<id>.toml`, and `.github/prompts/<id>.prompt.md` (Copilot). No Codex CLI target.

**Sub-Agent**

```yaml
# subagents/my-new-agent/metadata.yaml
name: My New Agent
description: One-line description
tags: [optional]
author: your-name
version: 1.0.0
model_strength: strong   # strong | regular | weak — resolved to a concrete model per agent
```

```markdown
<!-- subagents/my-new-agent/subagent.md -->
System prompt for the sub-agent...
```

Installed as `.claude/agents/<id>.md`, `.cursor/agents/<id>.md`, `.gemini/agents/<id>.md`, `.codex/agents/<id>.toml`, and `.github/agents/<id>.agent.md` (Copilot). `model_strength` is resolved to each agent's actual model name at render time (e.g. `strong` → Claude `opus`, Cursor `claude-opus-4.5`, Copilot `gpt-5`).

**External Plugin**

```yaml
# external-plugins/my-third-party-tool/metadata.yaml
name: My Third-Party Tool
description: One-line description
source: https://github.com/someone/my-third-party-tool
install: "curl -fsSL https://raw.githubusercontent.com/someone/my-third-party-tool/main/install.sh | bash"
author: someone
version: 1.0.0
tags: [optional]
```

No template rendering — `sync` prompts for confirmation, then runs `install` as-is. `source` and `install` are required.

Push to your fork, then run `generate` in any target project — the new artifact appears in the picker:

```bash
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace generate
```

### Step 13 — Send local edits back to the origin repo

Edited an installed artifact in a project? Install the `update-artifact` skill and ask your agent
to publish the change. It reads the artifact's `origin` URL, shows you the diff, and — after
you approve — opens a GitHub pull request or GitLab merge request on that repo with a bumped
`version`.

- `origin` must be a full repo URL (`https://github.com/org/repo`); the host decides GitHub vs GitLab.
- Skills and plugins install to the same path, so the skill checks which one exists upstream (and asks if unclear).
- Set `GITHUB_ACCESS_TOKEN` or `GITLAB_ACCESS_TOKEN` in a local `.env` (never committed) —
  see `skills/update-artifact/assets/.env.example`. Without a token, the skills fall back to an
  already-logged-in `gh` (GitHub) or `glab` (GitLab) CLI.

---

## Available Commands

```bash
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace --help
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace generate
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace generate --help
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace generate --version
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --all
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --filename custom.yaml
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --help
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace sync --version
uvx --from git+https://github.com/<your-username>/ai-agents-marketplace agents-marketplace validate
```

`validate` checks every authored artifact in the catalog — no installs. Errors (an empty catalog,
missing `metadata.yaml`, missing body file, malformed fields) exit non-zero. Warnings (missing
recommended fields, `metadata.yaml` fields the CLI does not know and therefore ignores, a body file
that starts with its own frontmatter) are only reported. Run it against your local
edits with `uv run agents-marketplace validate` (or `uvx --from /path/to/ai-agents-marketplace
agents-marketplace validate`) before pushing new or edited artifacts — the `git+https://...` form
validates the last-pushed commit, not your working tree.


## What gets installed

| Artifact type | Target dir | Written file | Agents covered |
|---|---|---|---|
| Skill / Plugin | `.claude/skills/` | `<id>/SKILL.md` | Claude Code, GitHub Copilot |
| Skill / Plugin | `.agents/skills/` | `<id>/SKILL.md` | Cursor, GitHub Copilot, Codex CLI, Gemini CLI |
| Rule | `.claude/rules/` | `<id>.md` | Claude Code |
| Rule | `.cursor/rules/` | `<id>.mdc` | Cursor |
| Rule | `.github/instructions/` | `<id>.instructions.md` | GitHub Copilot |
| Rule | `.codex/rules/` | `<id>.md` | Codex CLI |
| Rule | `.gemini/rules/` | `<id>.md` | Gemini CLI |
| Command | `.claude/commands/` | `<id>.md` | Claude Code |
| Command | `.cursor/commands/` | `<id>.md` | Cursor |
| Command | `.github/prompts/` | `<id>.prompt.md` | GitHub Copilot |
| Command | `.gemini/commands/` | `<id>.toml` | Gemini CLI |
| Sub-Agent | `.claude/agents/` | `<id>.md` | Claude Code |
| Sub-Agent | `.cursor/agents/` | `<id>.md` | Cursor |
| Sub-Agent | `.github/agents/` | `<id>.agent.md` | GitHub Copilot |
| Sub-Agent | `.codex/agents/` | `<id>.toml` | Codex CLI |
| Sub-Agent | `.gemini/agents/` | `<id>.md` | Gemini CLI |
| External Plugin | *(third-party, per plugin)* | *(defined by `install`)* | Any (self-installed) |
