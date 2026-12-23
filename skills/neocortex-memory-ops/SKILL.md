---
name: neocortex-memory-ops
description: >-
  Guides edition-safe reads, structured fast-path writes, layer selection,
  conflict superseding, and secret scrubbing across all 8 VectIQs memory layers.
  Use when storing finalized decisions, code patterns, milestones, specs,
  directives, entities, or locked versions, when querying a specific layer, or
  when troubleshooting fast-path vs. background extraction responses.
---

# Neocortex Memory Operations

Follow this playbook to keep VectIQs reads sharp and writes fast, structured, and conflict-free. For full Pydantic field tables, enums, token budgets, and copy-paste payloads, read [layer-schemas.md](./references/layer-schemas.md).

## 1. Check Edition & Select the Right Layer

Confirm the active edition from the `SessionStart` banner (authoritative — derived from the running engine's `/api/v1/config` flags; trust it over `vectiqs_status` if they disagree) or call `vectiqs_status` when no banner is present, before querying edition-specific layers:

| Artifact / Need | Target Layer | Read Tool | Edition Support |
| :--- | :--- | :--- | :--- |
| ADR, stack choice, tradeoff, rationale | `decision` | `vectiqs_get_decisions` | All editions |
| Reusable signature, fix pattern, convention | `code` | `vectiqs_get_code_symbols` | All editions |
| Milestone, `bug_fix`, release, migration, blocker | `timeline` | `vectiqs_get_timeline` | All editions |
| API spec, payload schema, policy, runbook | `documentation` | `vectiqs_query_layer` (`layer: "documentation"`) | All editions |
| Raw episodic dialogue history (read-mostly) | `conversation_stream` | `vectiqs_query_layer` (`layer: "conversation_stream"`) | All editions |
| Pinned runtime, package, DB, SDK version | `version_registry` | `vectiqs_version_matrix` | **Code & Bundle only** |
| Standing rule, constraint, user preference | `directive` | `vectiqs_directives` | **Omni & Bundle only** |
| Real-world org, service, account, person, limit | `entity` | `vectiqs_entity_graph` | **Omni & Bundle only** |

- **Never** map file-to-file AST call graphs onto `entity`.
- On **VectIQs Code**, skip `directive` and `entity` queries silently.
- On **VectIQs Omni**, skip `version_registry` queries silently.
- If the engine is offline, report once calmly and stop calling memory tools for the current turn.

## 2. Use Structured Fast-Path Writes (`metadata` Rule)

`vectiqs_store_memory` forwards only **five** top-level fields (`layer`, `title`, `summary`, `tags`, `entities`) into `metadata`. Every **layer-specific** field **must** be passed inside the `metadata` dict:

- `decision`, `code`, `timeline`, `documentation`: Require non-empty `title` (3–6 words).
- `directive`: Require `metadata.directive_text` (or `title`/`summary`). Set `metadata.rule_type` (`"instruction"` | `"preference"`) and `metadata.domain_scope`.
- `entity`: Require `metadata.name` (or `metadata.entity_name`/`title`). Set `metadata.entity_type`, `aliases`, `relationship`, `attributes`, `metrics`.
- `version_registry`: Require **both** `metadata.entity_name` **and** `metadata.version`. Set `metadata.environment`, `metadata.category`, and optional `metadata.previous_version` / `metadata.rationale`.
- `conversation_stream`: Never hits the fast-path; do not manually write routine turns here.

### Quick Example (`version_registry`)

```json
{
  "conversation_id": "my-app",
  "layer": "version_registry",
  "title": "Pin FastAPI 0.115.0",
  "summary": "Backend API pins FastAPI 0.115.0 across all environments.",
  "content": "Pinned dependency fastapi==0.115.0 in pyproject.toml.",
  "tags": ["fastapi", "backend", "python"],
  "metadata": {
    "entity_name": "fastapi",
    "version": "0.115.0",
    "previous_version": "0.111.0",
    "environment": "all",
    "category": "framework",
    "rationale": "Verified compatibility with Pydantic v2."
  }
}
```

## 3. Handle Superseding & Conflicts Cleanly

1. Before writing a changed ADR, spec, directive, or version, query the existing active record first.
2. Only `status: "active"` records govern current work; `superseded` and `deprecated` records remain historical context.
3. For `version_registry`, storing a newer version with the same canonical `entity_name` marks the old record `superseded` and fills `superseded_by` / `previous_version` automatically.
4. For `decision`, `documentation`, and `directive`, explicitly state what prior choice/spec/rule is replaced in `summary` and `content` (and pass matching `title`/`tags` so retrieval surfaces the latest record cleanly).

## 4. Scrub Secrets Before Writing

Before every `vectiqs_store_memory` call, verify `content`, `summary`, and `metadata` contain **zero**:
- API keys, Bearer tokens, JWTs, webhook secrets
- Passwords, SSH/TLS private keys, cookies
- Full database URLs containing embedded credentials
- Raw `.env` contents

Replace sensitive values with neutral placeholders such as `<configured in .env>`.

## 5. Validate the Write Response

- For all 7 structured layers, confirm the tool response includes:
  `using structured fast-path for layer '<layer>'`
- If it instead says `VectIQs background extractor is now processing it`, you omitted a required fast-path key (most commonly `title` or `metadata.entity_name` + `metadata.version`). Note the missing key and use the complete shape on future writes.
