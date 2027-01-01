# README generator

## Trigger
ALWAYS use this skill when any of the following are true:
- User asks to generate, create, write, or update a README for a Python project
- User says "add README", "write docs", "document this project"
- A new Python project is being initialized and no README exists yet

## Steps
1. Read `pyproject.toml` — if missing, stop and tell user: "No pyproject.toml found. Cannot generate README without project metadata."
2. Read `src/`, entry points, `env.template` (if exists)
3. Detect project type:
   - **Library** — has `[tool.hatch.publish]` or `[project.urls]` with PyPI config → install via `uv add <lib-name>`
   - **App/Template** — clone-based, no PyPI publish config → install via `git clone + uv sync`
4. Generate README using the template in [template.md](assets/template.md):
   - Output **only the install block matching the detected type** — never both
   - Replace every TOKEN (e.g. `PROJECT_NAME`, `LIB_NAME`) with real values from code
   - Omit PyPI badges if project is not published to PyPI
   - Omit Configuration section if no env vars found
   - Omit Usage Examples section if no runnable entry points or public API exists

## Rules
- Every token in the template MUST be replaced — output must contain zero tokens like `PROJECT_NAME`
- Usage examples must be real and runnable — read source files first, never fabricate
- Features must reflect actual functionality — no fluff, no invented capabilities
- Tone: professional, concise, emoji-prefixed sections
- If a section cannot be filled from actual code → omit it entirely, never use filler text
