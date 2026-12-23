# VectIQs v1.0.0 Layer Schemas & Fast-Path Reference

Grounded verbatim in `vectiqs/mcp/tools.py`, `vectiqs/memory/layers/registry.py`, `vectiqs/config/settings.py`, and the layer Pydantic schemas.

## Default Engine Token & Item Budgets

| Layer | Edition Availability | Token Budget | Item Budget |
| :--- | :--- | :--- | :--- |
| Global ceiling | All | `35,000` | — |
| Semantic chunk pool | All | `11,200` | — |
| `documentation` | All | `7,000` | `3` |
| `timeline` | All | `5,600` | `15` |
| `decision` | All | `4,200` | `5` |
| `code` | All | *(shared semantic pool)* | `3` |
| `conversation_stream` | All | `3,500` (`recent_history`) | `10` |
| `version_registry` | **Code & Bundle** | `2,100` | `10` |
| `directive` | **Omni & Bundle** | `2,800` | `10` |
| `entity` | **Omni & Bundle** | `4,200` | `10` |

---

## Fast-Path Field Matrix (`MemoryRegistry.store_structured_direct`)

`vectiqs_store_memory` merges top-level `layer`, `title`, `summary`, `tags`, and `entities` into `metadata`. Pass **all other fields explicitly inside `metadata`**.

### 1. `decision` (`DecisionMemory`)
- **Fast-path trigger:** `layer: "decision"` + non-empty `title`.
- **`metadata` fields:** `normalized_decision` (falls back to `summary` or `content`), `rationale`, `parent_entity`.
- **Schema notes:** `status` defaults to `"active"` (`"active" | "superseded" | "deprecated"`). `confidence` forced to `1.0`.

```json
{
  "conversation_id": "my-app",
  "layer": "decision",
  "title": "Store auth tokens in HttpOnly cookies",
  "summary": "Use HttpOnly Secure SameSite=Lax cookies instead of localStorage for session tokens.",
  "content": "Decision: Store auth tokens exclusively in HttpOnly cookies. Rationale: Mitigates XSS token exfiltration. Supersedes earlier localStorage prototype.",
  "tags": ["auth", "security", "cookies"],
  "metadata": {
    "normalized_decision": "Store session tokens in HttpOnly Secure SameSite=Lax cookies; never in localStorage.",
    "rationale": "Prevents XSS JavaScript from reading bearer/session tokens.",
    "parent_entity": "auth"
  }
}
```

### 2. `code` (`CodeMemory`)
- **Fast-path trigger:** `layer: "code"` + non-empty `title`.
- **`metadata` fields:** `normalized_code`, `rationale`, `language`, `framework`, `file_path`, `module_path`, `scope` (`"project_specific"` | `"generic"`), `parent_entity`.
- **Best for:** Verified bug-fix patterns, reusable contracts, canonical helper signatures.

```json
{
  "conversation_id": "my-app",
  "layer": "code",
  "title": "Atomic JSON write helper",
  "summary": "Write to .tmp file and atomically swap via os.replace to prevent partial reads.",
  "content": "def atomic_write_json(path, data): write UTF-8 JSON to sibling .tmp then os.replace(tmp, path).",
  "tags": ["python", "io", "bug_fix"],
  "metadata": {
    "language": "python",
    "file_path": "scripts/_common.py",
    "module_path": "atomic_write_json",
    "scope": "project_specific",
    "rationale": "Eliminates truncated JSON reads under concurrent hook invocations."
  }
}
```

### 3. `timeline` (`TimelineMemory`)
- **Fast-path trigger:** `layer: "timeline"` + non-empty `title`.
- **`metadata` fields:** `event_type` (`"milestone" | "architecture_change" | "feature_addition" | "bug_fix" | "release" | "migration" | "decision_change"`), `timestamp` (ISO 8601 date or datetime; defaults to now), `importance` (`"high" | "medium" | "low"`), `parent_entity`.

```json
{
  "conversation_id": "my-app",
  "layer": "timeline",
  "title": "Completed OAuth callback race fix",
  "summary": "Fixed duplicate token exchange on concurrent /callback requests and verified with integration tests.",
  "content": "Root cause: missing single-flight lock on auth code exchange. Fix: idempotency key in Redis with 60s TTL. Tests: pytest tests/test_auth.py green.",
  "tags": ["oauth", "bug_fix", "auth"],
  "metadata": {
    "event_type": "bug_fix",
    "importance": "high",
    "parent_entity": "auth"
  }
}
```

### 4. `documentation` (`DocumentationMemory`)
- **Fast-path trigger:** `layer: "documentation"` + non-empty `title` + non-empty `content`.
- **`metadata` fields:** `category` (`"architecture" | "api" | "setup" | "configuration" | "design" | "best_practices" | "specification"`), `doc_type` (`"guide" | "reference" | "tutorial" | "specification" | "FAQ" | "markdown"`), `content` (optional override), `parent_entity`.
- **Dedup note:** Store computes SHA-256 `content_hash` automatically; identical bodies are deduplicated cleanly.

```json
{
  "conversation_id": "my-app",
  "layer": "documentation",
  "title": "POST /v1/orders Payload Contract",
  "summary": "Defines required request and 201 response fields for order creation.",
  "content": "POST /v1/orders requires {customer_id: string, items: [{sku, qty}]}. Returns 201 {order_id, status: 'pending', total_cents: int}. Errors: 400 validation, 409 duplicate idempotency_key.",
  "tags": ["api", "orders", "contract"],
  "metadata": {
    "category": "api",
    "doc_type": "specification",
    "parent_entity": "orders"
  }
}
```

### 5. `directive` (`DirectiveMemory` — *Omni & Bundle only*)
- **Fast-path trigger:** `layer: "directive"` + any of `metadata.directive_text`, `title`, or `summary`.
- **`metadata` fields:** `directive_text` (normalized standalone rule sentence), `rule_type` (`"instruction" | "preference"`), `domain_scope` (default `"general"`).
- **Dedup note:** Store deduplicates case-insensitively on normalized `directive_text`.

```json
{
  "conversation_id": "my-app",
  "layer": "directive",
  "title": "Never edit vendor directory",
  "summary": "Never modify files inside vendor/ directly; apply fixes via upstream or patch scripts.",
  "content": "Standing rule: Never edit vendor/ files directly.",
  "tags": ["policy", "vendor", "constraint"],
  "metadata": {
    "rule_type": "instruction",
    "directive_text": "Never edit files inside vendor/ directly; update upstream dependencies or patch scripts instead.",
    "domain_scope": "codebase"
  }
}
```

### 6. `entity` (`EntityMemory` — *Omni & Bundle only*)
- **Fast-path trigger:** `layer: "entity"` + any of `metadata.name`, `metadata.entity_name`, or `title`.
- **`metadata` fields:** `name`, `entity_type` (`"person" | "organization" | "asset" | "account" | "project" | "general"`), `aliases` (list or comma string), `relationship`, `attributes` (dict), `metrics` (dict).
- **Strict secret rule:** Never put keys, tokens, or credentials in `attributes` or `metrics`.

```json
{
  "conversation_id": "my-app",
  "layer": "entity",
  "title": "Stripe Billing Service",
  "summary": "Primary payment processor for subscriptions; secrets stored in vault/.env only.",
  "content": "Stripe handles recurring billing and webhooks. Staging uses test mode; production webhook endpoint is /webhooks/stripe.",
  "tags": ["stripe", "billing", "external-service"],
  "metadata": {
    "name": "Stripe",
    "entity_type": "organization",
    "relationship": "payment processor",
    "aliases": ["stripe-billing"],
    "attributes": {
      "environment": "staging + production",
      "sdk": "stripe>=10.0",
      "webhook_route": "/webhooks/stripe",
      "secrets_location": "Vault / .env (never in memory)"
    },
    "metrics": {
      "webhook_timeout_seconds": 5
    }
  }
}
```

### 7. `version_registry` (`VersionRegistryMemory` — *Code & Bundle only*)
- **Fast-path trigger:** `layer: "version_registry"` + **BOTH** `metadata.entity_name` **AND** `metadata.version` (mandatory!).
- **`metadata` fields:** `entity_name`, `version`, `previous_version`, `environment` (`"all" | "development" | "production" | "test" | "staging"`), `category` (`"language" | "library" | "framework" | "database" | "tool" | "plugin" | "runtime" | "os"`), `rationale`.
- **Supersede note:** Store canonicalizes `entity_name` and automatically marks older active entries for that name as `superseded` with `superseded_by` pointing to the new `registry_id`.

### 8. `conversation_stream`
- Episodic raw dialogue turns; **never** uses `store_structured_direct`. Query via `vectiqs_query_layer` (`layer: "conversation_stream"`) when inspecting past dialogue context (works on both 10-tool and 12-tool CLI builds).
