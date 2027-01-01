# No Debug Code

Do not leave debug artifacts in source files.

**Forbidden in production code:**
- `print(...)` statements (use structured logging instead)
- `breakpoint()` calls
- `import pdb` / `pdb.set_trace()`
- `import ipdb` / `ipdb.set_trace()`
- `import pudb` / `pudb.set_trace()`
- `assert` statements used for runtime validation (use explicit `if`/`raise`)
- Commented-out code blocks (delete them; git history preserves old code)
- Temporary debug flags, counters, or `# TODO: remove` instrumentation

**Required:**
- Before finishing any change, scan the diff for the artifacts above.
- If you spot any of these while working in a file, remove them or replace with the
  appropriate `logging` call before completing the task.
- If diagnostic output must stay, log it at `debug` level with context (what, where,
  relevant values).
- If a debug helper is useful long-term, promote it to a named, tested utility.
