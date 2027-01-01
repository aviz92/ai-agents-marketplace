# Scope Control
- Apply rules **only** to pipeline configuration you add or modify.
- Do NOT restructure existing pipelines unless explicitly asked.

# Pipeline Design
- Optimize for fast feedback — run quick checks first (linting, type checking), expensive operations last (tests, builds).
- Run independent jobs in parallel.
- Cache dependencies and build artifacts aggressively.
- Every pipeline stage must be reproducible — same inputs must produce same outputs.

# Stages Order
- Follow this order: `lint → type-check → test → build → deploy`
- Never skip stages — use `allow_failure` only for non-blocking checks.
- Separate deployment stages by environment: `deploy:staging` before `deploy:production`.
- Production deployments require manual approval.

# Job Configuration
- Define explicit job dependencies — never rely on implicit execution order.
  - GitHub Actions: use `needs:` to declare dependencies between jobs.
  - GitLab CI: use `needs:` or `dependencies:` explicitly.
- Always set timeouts on jobs — never let a job run indefinitely.
- Use retry logic only for known transient failures (network, external services):
  - GitHub Actions: set `retry.max-attempts: 2` at the step level.
  - GitLab CI: set `retry.max: 2` scoped to `runner_system_failure`.

# Caching
- Cache key must include the lock file hash and OS — invalidate when either changes.
  - GitHub Actions: use `actions/cache@v4` with key based on `hashFiles('uv.lock')` and `runner.os`.
  - GitLab CI: use `cache.key.files` pointing to `uv.lock`.
- Cache path for uv-managed projects: `~/.cache/uv`.
- Never cache build artifacts between unrelated branches.

# Testing in CI
- Run `uv run pytest` — never raw `pytest`.
- Always collect test results as artifacts for reporting — run with `--better-report` (`pytest-plugins`) and upload `results_output/`; pass CI flags (`--pr-number` / `--mr-number`, `--pipeline-number`, `--commit`).
- Run unit tests and integration tests in separate jobs.
- Fail the pipeline immediately on test failure — do not continue to build or deploy.

# Secrets & Configuration
- Never hardcode secrets — use CI/CD secret variables exclusively.
- Name secrets in `UPPER_SNAKE_CASE`.
- Scope secrets to the minimum required environment — staging secrets must never be reused in production.

# Deployment
- Use environment-specific configurations — never reuse staging config in production.
- Always run smoke tests after deployment before marking a pipeline as successful.
- On failure: roll back automatically, notify the team, and preserve logs.
