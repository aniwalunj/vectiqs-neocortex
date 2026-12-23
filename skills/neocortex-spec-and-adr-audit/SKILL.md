---
name: neocortex-spec-and-adr-audit
description: >-
  Audits a proposed plan, PR, or git diff against active VectIQs Architecture
  Decision Records (decision), API contracts and specs (documentation), standing
  directives (directive), service registry constraints (entity), pinned versions
  (version_registry), and secret hygiene. Use before implementing architectural
  changes, merging diffs, altering API/DB contracts, or touching third-party
  integrations.
---

# Neocortex Spec & ADR Audit

Produces an evidence-backed compliance matrix before high-impact code changes ship.

## 1. Establish Audit Scope & Edition

1. Identify the target scope: a proposed plan, a specific list of changed files, or `git diff --stat` / `git diff`.
2. Check the active edition via the `SessionStart` banner (authoritative — derived from the running engine's `/api/v1/config` flags; if `vectiqs_status` disagrees, trust the banner and log a `WARN`) or `vectiqs_status` when no banner is present, and confirm the workspace `conversation_id`.
3. If the engine is offline, state that memory-backed audit checks are unavailable and perform only static secret/drift checks.

## 2. Query Relevant Active Layers

Issue targeted queries matching the domains touched by the change (skip unavailable layers gracefully):

- **Pillar 1 — ADRs (all editions):** `vectiqs_get_decisions` with the affected component/topic.
- **Pillar 7 — Specs & API Contracts (all editions):** `vectiqs_query_layer` with `layer: "documentation"` for affected routes, payloads, schemas, or policies (works on both 10-tool and 12-tool CLI builds; `vectiqs_get_documentation` is an optional alias on 12-tool builds).
- **Pillar 5 — Directives (*Omni & Bundle only*):** `vectiqs_directives` for standing rules, forbidden paths, and coding constraints.
- **Pillar 6 — Service Registry (*Omni & Bundle only*):** `vectiqs_entity_graph` for external SDKs, cloud providers, accounts, environments, and limits.
- **Pillar 3 — Locked Versions (*Code & Bundle only*):** `vectiqs_version_matrix` for imported frameworks, SDKs, or runtime features.

> Enforce **`status: "active"`** entries only. Ignore `superseded` / `deprecated` records except as historical context.

## 3. Run Secret & Drift Checks

Verify the proposed plan or diff introduces zero:
- Hardcoded API keys, Bearer tokens, passwords, private keys, or `.env` values
- Breaking API contract changes undocumented in `documentation`
- Deprecated framework syntax contradicting `version_registry`
- Unapproved third-party SDKs or wrong environments contradicting `entity`
- Violations of standing negative constraints in `directive` or `decision`

## 4. Output the Audit Matrix

Return a crisp, scannable table citing exact memory titles or IDs:

| Pillar / Layer | Memory Title / ID | Status | Finding & Required Action |
| :--- | :--- | :--- | :--- |
| `decision` | *e.g. HttpOnly cookie auth* | `PASS` \| `WARN` \| `BLOCK` | Specific alignment note or remediation |

- **`BLOCK`:** Clear violation of an active ADR, directive, API contract, or secret-hygiene rule. Stop and propose either a code fix or an explicit ADR/spec update.
- **`WARN`:** Ambiguous drift, missing spec/version record, or stale metadata worth syncing.
- **`PASS`:** Verified aligned with active memory.

## 5. Optional Post-Audit Sync

Only after the user confirms an intentional change to an ADR, spec, directive, or pinned version, record the update via `neocortex-memory-ops` (structured fast-path, superseding the old record cleanly).
