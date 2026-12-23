# VectIQs Neocortex — Active Multi-Layer Memory Rules

These rules are active while the **VectIQs Neocortex** plugin is enabled. They turn passive VectIQs MCP tools into mandatory engineering memory discipline for both main agents and all spawned subagents.

> **Scope note (MCP mode vs. Proxy mode):** In Antigravity, VectIQs cannot intercept or strip the active conversation transcript. Token and time savings come from **cross-session and cross-subagent recall**. Continue using Antigravity's `/compact` for in-thread compaction.

## 1. Startup, Workspace Scoping & Edition Awareness

- **Workspace `conversation_id`:** Default `conversation_id` strictly to the active workspace folder basename (matching the `SessionStart` banner, if shown). **Do not** query `default` or sibling workspace `conversation_id`s unless the user explicitly asks to search other projects/scopes. Use an isolated thread ID only when the user explicitly requests a sandboxed/private session.
- **Edition detection & precedence:** Rely on the `SessionStart` status banner (derived directly from the running HTTP engine's `/api/v1/config` flags) as the **authoritative edition**. If `vectiqs_status` disagrees with the `SessionStart` banner (because older `vectiqs` CLI builds read local compiled-in `CURRENT_EDITION` instead of `/api/v1/config`), **trust the running HTTP engine** and note the mismatch once concisely. If no banner is present, call `vectiqs_status` once at the start of a non-trivial task. Gate queries strictly by active edition:
  - **VectIQs Code:** Active layers = `decision`, `code`, `timeline`, `documentation`, `conversation_stream`, `version_registry`. **Skip** `directive` and `entity` queries.
  - **VectIQs Omni:** Active layers = `decision`, `code`, `timeline`, `documentation`, `conversation_stream`, `directive`, `entity`. **Skip** `version_registry` queries.
  - **Full Suite Bundle:** All **8** layers and all **7** pillars are active.
- **Offline fallback:** If the engine is offline (default `http://127.0.0.1:8765`), mention it **once** concisely (*start with `python run.py`, or obtain a Startup Grant / 14-day evaluation / Commercial license at https://vectiqs.com*), skip further memory calls for the offline turn, and continue coding normally without failing noisily.

## 2. The 7 Mandatory Pillars

Query the relevant layer **before** planning, editing, integrating, or guessing:

1. **Living ADR Guard (`decision`):** Before architectural or multi-file changes, call `vectiqs_get_decisions`. Enforce **`active`** decisions only; treat `superseded` / `deprecated` records as historical context. When a new architectural choice is confirmed, store it as `decision` and note any prior decision it supersedes.
2. **Swarm Flight Recorder (`timeline`):** Treat the workspace `conversation_id` timeline as a shared blackboard. Before starting delegated work, query `vectiqs_get_timeline`. Upon completing a verified milestone, bug fix, migration, or hitting a real blocker, log one concise `timeline` entry.
3. **Version Lock Sentinel (`version_registry` — *Code & Bundle only*):** Before writing imports, framework code, migrations, or dependency changes, call `vectiqs_version_matrix`. Sync manifest/lockfile changes using the `neocortex-version-sync` skill.
4. **Bug & Regression Recall (`code` + `timeline`):** On repeated test failures, build errors, or runtime exceptions, call `vectiqs_get_code_symbols` and `vectiqs_get_timeline` (`event_type: "bug_fix"`) before brute-forcing fixes. After verifying a non-trivial fix, store the root cause and minimal working pattern.
5. **Inviolable Directive Shield (`directive` — *Omni & Bundle only*):** At task start and before destructive commands, sensitive edits, or subagent delegation, call `vectiqs_directives`. Persist explicit user rules, constraints, and preferences immediately in-thread.
6. **Third-Party Service & Infrastructure Registry (`entity` — *Omni & Bundle only*):** Before integrating external SDKs, webhooks, billing, auth, storage, or cloud infrastructure, call `vectiqs_entity_graph` to check approved providers, accounts, environments, and limits. **Treat `entity` strictly as real-world entities/services/organizations/accounts—never as a code AST call-graph.**
7. **Spec & API Contract Sync Guard (`documentation`):** Before creating or changing API endpoints, request/response payloads, database schemas, policies, or formal specs, call `vectiqs_query_layer` with `layer: "documentation"` (works on both 10-tool and 12-tool `vectiqs mcp` builds; `vectiqs_get_documentation` is an optional alias on 12-tool builds). Persist finalized or updated specs so docs and code stay synchronized.

## 3. Subagent Delegation Protocol

Whenever spawning a subagent for non-trivial work, include in its briefing:
- The workspace `conversation_id` and active VectIQs edition (or offline status).
- Any standing `directive` constraints and relevant active `decision` ADRs (if Omni/Bundle or applicable).
- Instruction to call `vectiqs_get_timeline` before starting and log **one** verified milestone, fix, or blocker to `timeline` upon completion (never mid-edit spam) — **unless** the subagent is strictly read-only (such as `architecture-auditor` or `regression-detective`, which return proposals/draft payloads to the parent instead of writing).

## 4. Write Hygiene (Structured Fast-Path)

- Call `vectiqs_store_memory` **once** per verified milestone, finalized decision/spec/directive, or right before the final reply—**never mid-edit** and never for trivial acknowledgments.
- Always pass `conversation_id`, `layer`, `title`, `summary`, and `tags` to hit VectIQs's structured fast-path without unnecessary background extraction LLM calls.
- **Important schema rule:** `vectiqs_store_memory` only promotes `layer`, `title`, `summary`, `tags`, and `entities` to `metadata` automatically. Pass all **layer-specific** fields inside `metadata` (for example, `metadata.entity_name` + `metadata.version` for `version_registry`, `metadata.directive_text` / `rule_type` / `domain_scope` for `directive`, `metadata.name` / `entity_type` / `attributes` / `metrics` for `entity`). Consult `neocortex-memory-ops` for the exact schemas.

## 5. Secret Hygiene (Hard Rule)

**Never** store API keys, Bearer tokens, passwords, private keys, session cookies, connection strings with credentials, or `.env` values in any VectIQs layer—especially `entity` or `documentation`. Store only service names, environments, allowed SDKs, rate limits, and ownership metadata.

## 6. On-Demand Skills & Settings

Load the matching skill when needed instead of guessing procedures:
- **`neocortex-memory-ops`** — exact fast-path schemas for all 8 layers, superseding, and edition fallbacks.
- **`neocortex-version-sync`** — parsing manifests/lockfiles into `version_registry` (*Code & Bundle*).
- **`neocortex-spec-and-adr-audit`** — pre-edit/pre-merge `PASS / WARN / BLOCK` audit matrix.
- **`neocortex-onboarding`** — first-time workspace setup, engine diagnostics, and optional `vectiqs watch`.
- For `documentation` and `conversation_stream`, prefer `vectiqs_query_layer` with `layer: "documentation"` or `"conversation_stream"` directly (works across both 10-tool and 12-tool `vectiqs mcp` builds).
- Hook settings (`guardMode`: `ask` / `deny` / `turbo`, `stopEditThreshold`, `reminderTurnInterval`, custom patterns) can be edited in the **Neocortex Settings** sidecar panel (surface `[Neocortex Settings](sidecar://vectiqs-neocortex/neocortex-settings/)` when relevant, or open from the right-hand side pane `+` menu) or directly in `$PLUGIN_DATA/config.json` (`NEOCORTEX_GUARD_MODE` overrides).

## 7. Specialist Subagents

Delegate targeted workflows to the bundled read-only specialists (always pass the workspace `conversation_id`, authoritative edition from `SessionStart`, and relevant active constraints):

| Subagent | When to Delegate | Write Policy |
| :--- | :--- | :--- |
| **`architecture-auditor`** | Auditing a proposed plan, PR, or `git diff` against active ADRs, directives, API specs, locked versions, service registries, and secret hygiene | Strictly read-only (no file edits, no memory writes); returns `PASS / WARN / BLOCK` matrix |
| **`memory-librarian`** | Workspace onboarding, manifest/lockfile `version_registry` syncs, deduplicating stale records, or preparing clean handoff digests | No file edits; structured fast-path `vectiqs_store_memory` only (asks before > 5 writes) |
| **`regression-detective`** | Repeated failing tests, build errors, or runtime exceptions before brute-forcing fixes | No file edits; checks `code` + `timeline` (`bug_fix`) first and returns a draft `bug_fix` payload for storage **after** verification |
