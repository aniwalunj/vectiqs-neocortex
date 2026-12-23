# Changelog

All notable changes to **VectIQs Neocortex** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.0.2] - 2026-12-23

### Fixed
- Upgraded `Stop` flight-recorder hook (`scripts/stop_check.py`, `_common.py`, `session_start.py`, `post_tool_observe.py`) from one-shot `stopNudged` to `lastNudgedEditCount`: fires at `stopEditThreshold` (default `3`) and re-nudges cleanly every `max(threshold, 10)` additional edits if no `vectiqs_store_memory` call has occurred (resetting on save and staying loop-safe).

## [1.0.1] - 2026-12-23

### Fixed
- Shortened MCP server key in `mcp_config.json` from `vectiqs-neocortex` to `mem` (`mcp_vectiqs-neocortex_mem_`, 26 chars) so all 12 VectIQs tools stay safely under Antigravity's 64-character limit (`agy plugin validate --strict` passes with zero warnings).
- Replaced `assets/logo.png` with centered square dual-theme vector `assets/logo.svg` (`prefers-color-scheme` `#000000` / `#FFFFFF`) plus standalone `logo-dark.svg` and `logo-light.svg` variants.
- Replaced `LICENSE` with verbatim canonical Apache-2.0 text and moved the BYOL scope notice into `NOTICE` for clean SPDX `Apache-2.0` detection on GitHub.

## [1.0.0] - 2026-12-23

### Added
- **Marketplace Launch Package:** Added `LICENSE` (Apache-2.0 for the zero-IP plugin wrapper with explicit BYOL scope notice for VectIQs Engine), `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, and `docs/marketplace-submission.md`.
- **GitHub Actions CI (`.github/workflows/qa.yml`):** Automated test matrix across Python `3.10` / `3.12` and Node `20` covering unit tests, JS syntax checks, JSON validation, and clean `git archive` bundle verification.
- **Manifest `author` field:** Added documented `"author": {"name": "Aniket Walunj", "url": "https://vectiqs.com"}` to `plugin.json`.
- **Release hygiene tests:** Added checks for governance/CI files and read-only `git archive` leak prevention (`.env`, `.DS_Store`, `Logos & Assets/`, `__pycache__`).
- **Website & Docs integration:** Published VectIQs Neocortex documentation on `vectiqs.com/documentation#integration-antigravity-neocortex`, `SearchIndex.ts`, `llms.txt`, and `llms-full.txt`.
- **Companion VectIQs CLI fix:** Updated `_tool_vectiqs_status` in `vectiqs`, `vectiqs-code`, and `vectiqs-omni` (`vectiqs/mcp/tools.py`) to detect the active edition from the running HTTP engine's `/api/v1/config` flags instead of hardcoded `CURRENT_EDITION`.

### Changed
- Promoted `plugin.json` and `README.md` to GA (`1.0.0`) with BYOL onboarding CTAs and expanded Troubleshooting guidance.

## [0.3.0] - 2026-12-23 (`685cbc2`, `23805e0`, `b8569e3`)

### Added
- **3 specialist custom subagents** (subagent-only, read-only workspace tools): `architecture-auditor`, `memory-librarian`, and `regression-detective`.
- **Cross-edition & contract QA suite:** `tests/test_agents_and_manifest.py` and `tests/test_cross_edition_qa.py` covering **VectIQs Code**, **VectIQs Omni**, **Full Suite Bundle**, **Core**, **Offline**, degraded HTTP `401`/`500`/timeout states, zero-HTTP hot paths, multi-workspace isolation, and `main.mjs` ↔ `_common.py` parity.
- **Live QA runbook:** Added `docs/phase-3-qa-matrix.md`.

### Fixed
- Removed invalid `call_mcp_tool` frontmatter grant from all 3 `agents/*.md` files (Antigravity injects MCP access via `mcp_servers`).
- Updated `rules/AGENTS.md` §3 to exclude read-only specialists from mandatory `timeline` writes.
- Hardened `match_pattern` glob segment boundaries (eliminated `/app/notsecrets/key.json` false positive for `secrets/*`).
- Handled list-shaped `specialized_memories` cleanly in `compile_guard_rules`, deduplicated custom config patterns, and sanitized corrupted non-list `guardRules` caches in `session_start.py` and `pre_tool_guard.py`.
- Updated `sidecars/neocortex-settings/main.mjs` to read `plugin.json` dynamically (fixed stale `0.2.0`), guard malformed `POST /api/save` bodies, preserve unsaved pattern edits on Refresh, and show an accurate warning toast when `NEOCORTEX_GUARD_MODE` overrides `config.json`.
- Standardized all skills, rules, and subagents to call `vectiqs_query_layer` directly for `documentation` and `conversation_stream` (10/12-tool safe) and trust running `/api/v1/config` flags over `vectiqs_status`.

## [0.2.0] - 2026-12-23 (`bc84e20`, `d1ac1b9`)

### Added
- Deterministic lifecycle hooks at plugin root (`hooks.json`) with pure-stdlib Python scripts (`session_start.py`, `pre_invocation.py`, `pre_tool_guard.py`, `post_tool_observe.py`, `stop_check.py`).
- 3 `PreToolUse` guard modes (`ask` emitting `force_ask`, `deny`, `turbo`) with strict single-workspace `conversation_id` scoping.
- Native Antigravity UI sidecar (`sidecars/neocortex-settings/`) for configuring guard mode, hook thresholds, custom protected patterns, and local cache.
- Pure-stdlib test suite (`tests/test_hooks.py`).

## [0.1.0] - 2026-12-23 (`bc84e20`)

### Added
- Zero-IP plugin cockpit: `plugin.json`, non-colliding `mcp_config.json` (`vectiqs-neocortex`), always-on `rules/AGENTS.md` covering all 7 pillars and edition gating, and 4 progressive skills (`neocortex-memory-ops` + `references/layer-schemas.md`, `neocortex-version-sync`, `neocortex-spec-and-adr-audit`, `neocortex-onboarding`).
