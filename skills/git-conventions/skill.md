# Apply git conventions

The project's own conventions (`AGENTS.md`, `CONTRIBUTING.md`, commit linters) override this
skill when they differ.

## Types

Commits and branches share one list of types:

| Type | Use for |
|---|---|
| `feat` | New feature |
| `fix` | Bug fix |
| `refactor` | Code change with no behavior change |
| `test` | Adding or updating tests |
| `docs` | Documentation only |
| `ci` | CI/CD changes |
| `chore` | Tooling, dependencies, config |

## Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org): `<type>: <description>`.

```
feat: add retry logic to the REST client
fix: handle empty API response
refactor: extract validation into a separate module
```

## Branch names

Use `<type>/<short-description>` in kebab-case, with the type of the branch's main change.

```
feat/rest-client-retry
fix/empty-api-response
docs/setup-guide
```

Do not rename existing branches to match.

## Before every commit

If the project has a `.pre-commit-config.yaml`, run its hooks:

```bash
pre-commit run --all-files          # prefix with `uv run` in uv projects
```

Every configured hook must pass. Fix failures instead of skipping hooks with `--no-verify`.

## Pull requests

- Title in the same format as a commit message.
- Body explains what changed and why.
- Use the repository's existing merge strategy.
- Leave no `TODO` / `FIXME` in the submitted code.

## Common commands

```bash
git switch -c feat/<short-description>
git add -p                          # stage hunks, not whole files
git commit -m "feat: <description>"
git push -u origin feat/<short-description>
```

Commit or push only when the user asked for it.
