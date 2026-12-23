---
name: neocortex-version-sync
description: >-
  Extracts exact pinned dependency, runtime, and tool versions from project
  manifests and lockfiles and records or supersedes them in VectIQs's
  version_registry layer. Use during workspace onboarding, after adding or
  upgrading packages, or before writing framework-specific code and migrations
  on VectIQs Code or Bundle editions.
---

# Neocortex Version Sync

Prevents deprecated-API hallucinations by keeping `version_registry` synchronized with exact versions pinned on disk.

## 1. Edition Precondition

1. Confirm the active edition via the `SessionStart` banner (authoritative `/api/v1/config` flags; trust it over `vectiqs_status` if they disagree) or `vectiqs_status` when no banner is present.
2. If running **VectIQs Omni** (no `version_registry` layer), **skip this workflow gracefully** and notify the user once.
3. If offline, stop calmly without throwing errors.

## 2. Inspect Manifests & Runtime Markers

Check only files present in the workspace root (or relevant monorepo packages):
- **Python:** `pyproject.toml`, `requirements.txt`, `uv.lock`, `poetry.lock`, `.python-version`
- **JavaScript / TypeScript:** `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `.nvmrc`, `.node-version`
- **Rust:** `Cargo.toml`, `Cargo.lock`, `rust-toolchain.toml`
- **Go:** `go.mod`, `go.sum`
- **Infra / DB:** `docker-compose.yml` image tags (e.g., `postgres:16`, `pgvector/pgvector:pg16`, `redis:7`)

**Signal-over-noise rule:** Sync **core** runtimes, frameworks, ORMs, DB drivers, auth/billing SDKs, and breaking-change-prone packages (typically 8–25 records). Do **not** flood VectIQs with hundreds of transitive dev dependencies.

## 3. Check Existing Active Versions

Call `vectiqs_version_matrix` with the key package names (and workspace `conversation_id`) to detect:
- Already matching active versions → **skip** (avoid redundant writes).
- Changed versions → note the existing version as `previous_version` so VectIQs records clean upgrade lineage and sets `superseded_by`.

## 4. Store Using Fast-Path (Both Required Keys in `metadata`)

For each new or upgraded version, call `vectiqs_store_memory` with **both** `metadata.entity_name` and `metadata.version`:

```json
{
  "conversation_id": "<workspace-basename>",
  "layer": "version_registry",
  "title": "Pin <entity_name> <version>",
  "summary": "Pinned <entity_name> at <version> (<environment>) from <source-file>.",
  "content": "Manifest <source-file> pins <entity_name> to <version>.",
  "tags": ["version", "<category>", "<entity_name>"],
  "metadata": {
    "entity_name": "<canonical-name>",
    "version": "<exact-version>",
    "previous_version": "<old-version-or-omit>",
    "environment": "all",
    "category": "framework",
    "rationale": "Synced from <source-file>."
  }
}
```

Valid `category` values: `language`, `library`, `framework`, `database`, `tool`, `plugin`, `runtime`, `os`.
Valid `environment` values: `all`, `development`, `production`, `test`, `staging`.

## 5. Verify Readback

1. Confirm each write returned `using structured fast-path for layer 'version_registry'`.
2. Re-query `vectiqs_version_matrix` for 2–3 core packages (e.g., runtime + primary framework) to verify the newly pinned versions appear as `active`.
3. Present a concise summary table of added, upgraded (superseded), and skipped versions.
