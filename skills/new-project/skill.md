# New Project Scaffold

## Steps
1. **Clarify type** if not obvious: library (PyPI) / app / template / service
2. **Create structure** below
3. **Copy base configs** from `dev-template-repository` (`.config/`, `.pre-commit-config.yaml`, `Taskfile.yml`)
4. **Generate README** — invoke the `readme` skill after scaffolding
5. **Run** `uv run pre-commit run --all-files` — must pass clean

## Standard Structure
```
project/
├── .config/
│   ├── black.toml
│   ├── ruff.toml
│   ├── pylintrc
│   └── pylintrc_tests
├── .github/
│   └── workflows/
├── src/
│   └── package_name/
│       ├── __init__.py       # with __all__
│       ├── models/           # Pydantic models
│       ├── services/         # Business logic
│       └── utils/
├── tests/
│   ├── conftest.py
│   └── test_*.py
├── scripts/
├── .pre-commit-config.yaml
├── pyproject.toml
├── pytest.ini
├── Taskfile.yml
├── env.template
├── .env                      # gitignored
└── README.md
```

## pyproject.toml Baseline
```toml
[project]
name = "<name>"
version = "0.1.0"
requires-python = ">=3.12"

[tool.black]
config = ".config/black.toml"

[tool.ruff]
config = ".config/ruff.toml"
```

## Rules
- All tool configs in `.config/` — never inline
- `__all__` in every `__init__.py`
- `env.template` committed, `.env` gitignored
- Pre-commit hooks active from day one
- Reference: https://github.com/aviz92/dev-template-repository
