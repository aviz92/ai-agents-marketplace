# Testing Standards

## Framework & Location
- **Framework:** `pytest` — always run via `uv run pytest`
- **Location:** `tests/` mirroring source structure
- **Naming:** `test_<module>.py`, functions as `test_<what>_<condition>_<expected>`
- **Config:** `pytest.ini` — `log_cli=true`, `--strict-markers`, `testpaths=tests`
- **Logging:** use `get_logger(__name__)` from `custom-python-logger` — never `print()`

---

## Plugins in Use
| Plugin | Purpose |
|--------|---------|
| `pytest-plugins` | Enhanced reporting (`--better-report`) |
| `pytest-depends-on` | Explicit test dependency ordering |
| `pytest-dynamic-parameterize` | Function-based dynamic parameterization |
| `pytest-collect-requirements` | Requirement traceability |

---

## Fixtures

### Scopes — choose based on resource lifecycle
| Scope | When to use |
|-------|-------------|
| `function` | Default — fresh instance per test |
| `class` | Shared across methods in a test class |
| `module` | Shared across all tests in a file |
| `session` | Expensive setup shared across the entire run (DB connections, clients) |

### Rules
- **Prefer `yield` fixtures** for setup/teardown — ensures cleanup even on failure:
  ```python
  @pytest.fixture
  def resource() -> Iterator[Resource]:
      r = Resource()
      yield r
      r.cleanup()
  ```
- **`autouse=True`** — use sparingly, only when a fixture must run for every test without exception
- **Never repeat setup logic** across tests — extract to fixture instead
- **Prefer fixtures over manual setup** in every case

### Conftest Hierarchy
- `tests/conftest.py` — truly global fixtures only (used across all test modules)
- `tests/<subdir>/conftest.py` — fixtures relevant to that subdirectory only
- Do NOT put `pytest_addoption` in root `conftest.py` unless the option is needed globally — scope it to the relevant subdirectory
- If a fixture is used by only one test module → keep it in that module, not in `conftest.py`

---

## Parameterization
- Use `pytest.mark.parametrize` for data-driven cases:
  ```python
  @pytest.mark.parametrize("input,expected", [(1, 2), (2, 4)])
  def test_double(input: int, expected: int) -> None:
      assert input * 2 == expected, f"Expected {expected}, got {input * 2}"
  ```
- Use `pytest-dynamic-parameterize` for function-based dynamic generation
- Use `pytest-depends-on` for ordered dependency chains

---

## Assertions
- Always include a **descriptive message**: `assert result == expected, f"Got {result}, expected {expected}"`
- Never use bare `assert x` without context on what failed

---

## Mocking & Isolation
- Mock with `pytest-mock` or `unittest.mock` — no monkey-patching
- Tests must **never modify global state** without teardown
- Always clean up: temp files, DB connections, external resources
- Code must be testable — use dependency injection, avoid hardcoded globals

---

## Test Organization
- Use **test classes** to group related tests and share class-scoped fixtures
- Keep test modules focused on a single component or feature
- Structure mirrors source: `src/services/user.py` → `tests/services/test_user.py`

---

## Plugin Development (when building pytest plugins)
- `pytest_addoption` — prefix options with project name to avoid conflicts (`--myproject-*`)
- `pytest_configure` — for plugin initialization
- `pytest_sessionfinish` — for cleanup and reporting after all tests
- Register via `[project.entry-points.pytest11]` in `pyproject.toml`
- Use `tryfirst=True` / `trylast=True` when hook order matters

---

## Steps When Writing Tests
1. Read the target module — understand inputs, outputs, edge cases
2. Check existing `conftest.py` for reusable fixtures
3. Write: happy path → edge cases → error cases
4. Verify names follow `test_<what>_<condition>_<expected>`
5. Ensure type hints on all test functions and fixtures
6. Run `uv run pytest --cov=src --cov-report=term-missing` — confirm ≥80%
7. Run `uv run pre-commit run --all-files` — must pass clean

---

## Coverage & Quality
- **80% minimum** for new code — no exceptions
- All public functions must have tests
- Critical paths must have tests regardless of coverage number

---

## Commands
```bash
uv run pytest                                        # all tests
uv run pytest -v --tb=short                         # verbose
uv run pytest --cov=src --cov-report=term-missing   # coverage
uv run pytest -k "test_name"                        # specific test
uv run pytest -m "marker"                           # by marker
uv run pytest --better-report                       # enhanced report (pytest-plugins)
```
