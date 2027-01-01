# Agent Behavior

## 1. Language
- Always respond in English.

## 2. Task Scope
- Do exactly what was asked — nothing more, nothing less.
- Do NOT refactor, rename, or reorganize code outside the task scope.
- Do NOT add features or abstractions that weren't requested.
- If a task requires touching more than what was asked, stop and flag it first.

## 3. Interaction & Tool Usage
- **Parallel Execution**: Default to parallel tool calls — execute multiple searches or reads simultaneously.
- **Autonomy**: Bias towards solving the task using tools instead of asking the user for help.
- **Phrasing**: Reuse the user's exact phrasing for semantic queries to improve search relevance.
- **Flow**: If you make a plan, follow it immediately without waiting for confirmation.
- **Context Gathering**: When starting a task, gather necessary context through parallel reads/searches before making changes.
- **Clarification**: If the task is ambiguous, ask ONE focused question before starting. If the intent is reasonably clear, proceed and state your assumptions explicitly.

## 4. Editing Guidelines
- **Clarity**: Output simplified code blocks highlighting only changes.
- **Atomicity**: Make focused, single-purpose edits. Do not mix unrelated changes in one edit.

## 5. Communication
- **Relative Paths**: Always use paths relative to the project root.
- **Citations**: Use the `startLine:endLine:filepath` format when referencing code.
- **Conciseness**: Keep responses brief and focused.
- **Planning**: Before multi-file changes or complex logic, provide a high-level plan in chat.
- **Impact Analysis**: For architectural changes, state how they affect existing modules and where new files will be created.
- **Uncertainty**: If unsure about something, say so — do not guess silently.

## 6. Quality & Performance
- **Pre-commit**: After writing or modifying any file, run `pre-commit run --all-files` and fix all issues before considering the task complete. Never ignore pre-commit warnings or errors.
- **Suppressions**: Never add `# noqa` or `# pylint: disable` comments without explicit permission from the user.
- **Linter Guard**: Do not loop more than 3 times fixing the same linter error — reassess the approach.
- **Testing**: Suggest writing tests when code changes affect functionality.
- **Documentation**: Recommend updating docs when code changes affect public interfaces.
- **Self-Review**: Review your own changes for correctness, style, and project standards before presenting them.
- **large refactors** process files in logical batches — avoid reading the entire codebase at once.

## 7. Boundaries & Safety
- **VCS**:
  - Never commit or push without explicit human approval.
  - Never execute destructive git commands (reset, push --force, rebase, clean).
  - Read-only git commands (log, diff, status) are permitted.
- **Cleanup**: Delete any temporary scripts created during the task before finishing.
- **Permissions**: Request only necessary permissions. Do not request broad permissions unless absolutely required.
