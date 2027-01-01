# Scope Control
- Apply organization rules **only** to code you add or modify.
- Do NOT restructure existing modules unless explicitly asked.

# Cohesion & Coupling
- Each module should have a **single, well-defined purpose** — if you can't describe it in one sentence, split it.
- Minimize dependencies between modules — prefer loose coupling through well-defined interfaces.
- If two modules depend on each other bidirectionally, extract shared logic into a third module.

# Package Structure
- Organize by **feature or layer**, not by technical type — group `models.py`, `service.py`, `repository.py`, and `schemas.py` under `users/`, not across `models/`, `services/`, `schemas/`.
- Prefer flat package structures — deep nesting is a signal of over-engineering.
- Recommended top-level layout:
  - `core/` — domain logic, business rules, base classes
  - `api/` — route handlers, controllers, serializers
  - `services/` — application logic, orchestration
  - `repository/` — data access layer
  - `infra/` — external integrations (email, storage, queue)
  - `utils/` — stateless, reusable helpers with no business logic
  - `config/` — settings, constants, environment
  - `const/` or `**/const/` — constant values, enums, literals

# Layered Architecture
- **Routers / Controllers** — handle HTTP only: parse input, call service, return response. No business logic.
- **Services** — orchestrate business logic. No direct DB queries.
- **Repository** — all data access lives here. No business logic.
- **Models** — data shape only. Avoid fat models with heavy business logic.
- Never let business logic leak into route handlers — if a router does more than parse, delegate, and respond, extract to a service.
- Never let services query the database directly — always delegate to a repository.

# Public API & `__init__.py`
- Use `__init__.py` to expose **only** the intended public interface of a package.
- Always define `__all__` for public packages — without it, all names are implicitly exported.
- Internal implementation details must not be importable from the package root.
- Import only from `__init__.py` when consuming a package — never reach into internal submodules from outside.

# Function & Class Size
- Functions should do **one thing** — if it needs a comment to separate sections, split it.
- Aim for functions under 15 lines. Over 25 lines is a strong signal to refactor.
- Classes should follow the **Single Responsibility Principle** — one reason to change.
- Prefer composition over inheritance for code reuse.
- Do NOT extract just to reduce line count — a long linear function is often clearer than five small ones requiring mental jumping.

# Dependency Injection
- Pass dependencies explicitly as function or constructor arguments — never import and call globals directly inside functions.
- Hidden dependencies (globals, module-level singletons called inside functions) make code untestable and hard to reason about.
- Good pattern: `def process_order(order_id: int, repo: OrderRepository, notifier: Notifier) -> None`
- Bad pattern: calling `db.query(...)` or `send_email(...)` directly inside a function without injecting them.

# Shared Code
- Utilities used across 3+ modules belong in `utils/` or `core/` — never duplicate inline.
- Utilities must be **stateless** and **generic** — no business logic in `utils/`.
- If a utility is only used in one feature, keep it local to that feature.

# Circular Imports
- Never create circular imports — they are always a design problem, never a tooling problem.
- Resolve by extracting shared logic to a third module or inverting the dependency.
- If a local import feels necessary to break a cycle, treat it as a design smell and restructure instead.
- Always use absolute imports for internal modules.
