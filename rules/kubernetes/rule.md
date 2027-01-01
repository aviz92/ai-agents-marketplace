# Scope Control
- Apply rules **only** to Kubernetes manifests you add or modify.
- Do NOT restructure existing manifests unless explicitly asked.

# Resources
- Always define resource requests and limits for every container — never leave them unbounded.
- Set requests conservatively (what the app needs at idle) and limits defensively (what it must never exceed).
- Never use `limits.cpu` without `requests.cpu` — the scheduler needs both.

# Probes
- Always define `livenessProbe` and `readinessProbe` for every Deployment.
- Liveness probe: use `/health/live` — determines if the container should be restarted.
- Readiness probe: use `/health/ready` — determines if the container should receive traffic.
- Never use the same endpoint for both probes — liveness and readiness have different semantics.

# Secrets
- Store secrets in Kubernetes Secrets or `python-vault` — never in ConfigMaps.
- Never hardcode secret values in manifests — reference them via `secretKeyRef`.
- Never commit raw Kubernetes Secrets to version control — use sealed secrets or external secret operators.

# Isolation & Namespaces
- Use namespaces to isolate environments — staging and production must never share a namespace.
- Apply NetworkPolicies to restrict pod-to-pod communication to what's explicitly required.
- Use RBAC — grant minimum necessary permissions per ServiceAccount.

# Deployments
- Always set `replicas` explicitly — never rely on the default.
- Define `PodDisruptionBudget` for production workloads to ensure availability during node maintenance.
- Use `RollingUpdate` strategy with `maxUnavailable: 0` for zero-downtime deployments.
- Always set `revisionHistoryLimit` — keep 3 revisions for rollback capability.

# Images
- Never use `imagePullPolicy: Always` with a mutable tag like `latest` in production.
- Pin images to a specific digest or immutable tag in production manifests.
- Use `imagePullSecrets` for private registries — never bake credentials into the image.

# Configuration
- Use ConfigMaps for non-sensitive environment-specific configuration.
- Never put environment-specific values (URLs, feature flags) directly in Deployment manifests — reference ConfigMaps.
