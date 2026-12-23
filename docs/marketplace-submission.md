# VectIQs Neocortex — Antigravity Marketplace Submission Dossier (`v1.0.1`)

Ready-to-paste metadata, disclosures, and review checklist for publishing **VectIQs Neocortex** to the Google Antigravity Plugin Marketplace.

---

## 1. Listing Metadata

| Field | Value |
| :--- | :--- |
| **`name`** | `vectiqs-neocortex` |
| **`displayName`** | `VectIQs Neocortex` |
| **`version`** | `1.0.1` |
| **`author`** | `Aniket Walunj` (`https://vectiqs.com`) |
| **`license`** | `Apache-2.0` *(plugin wrapper only; VectIQs Engine is BYOL)* |
| **`homepage`** | `https://vectiqs.com` |
| **`documentation`** | `https://vectiqs.com/documentation#integration-antigravity-neocortex` |
| **`repository`** | `https://github.com/aniwalunj/vectiqs-neocortex` |
| **`category`** | `Developer Tools` |
| **`tags`** | `google-antigravity`, `antigravity-plugin`, `mcp`, `ai-memory`, `vectiqs`, `developer-tools` |
| **Pricing** | **Free** (Bring Your Own License — BYOL) |

### Short Tagline
> Active multi-layer engineering memory cockpit for VectIQs: enforces ADRs, locked versions, specs, directives, service registries, bug recall, and a shared subagent timeline.

### Long Description
VectIQs Neocortex turns a passive VectIQs MCP server connection into an active, edition-aware, 7-pillar engineering memory system inside Google Antigravity—for both main agents and spawned subagents.

- **7 Engineering Pillars:** Living ADR Guard (`decision`), Swarm Flight Recorder (`timeline`), Version Lock Sentinel (`version_registry`), Bug & Regression Recall (`code` + `timeline`), Inviolable Directive Shield (`directive`), Third-Party Service & Infrastructure Registry (`entity`), and Spec & API Contract Sync Guard (`documentation`).
- **Edition-Aware:** Automatically detects **VectIQs Code**, **VectIQs Omni**, or **Full Suite Bundle** from the running engine's `/api/v1/config` flags and skips unavailable layers silently.
- **Deterministic Lifecycle Hooks:** `SessionStart`, `PreInvocation`, `PreToolUse` (`ask` / `deny` / `turbo`), `PostToolUse`, and loop-safe `Stop`—all pure Python 3 stdlib, zero pip dependencies, fail-open if offline.
- **3 Read-Only Specialist Subagents:** `architecture-auditor`, `memory-librarian`, and `regression-detective`.
- **Native UI Sidecar:** **Neocortex Settings** panel (`sidecar://vectiqs-neocortex/neocortex-settings/`) for live guard mode, thresholds, custom patterns, and cache controls.
- **BYOL · Zero IP:** Contains zero VectIQs Engine source code. Connect to your self-hosted VectIQs Engine (`http://127.0.0.1:8765`). Get a **Free Startup Grant** (≤ \$1M USD annual revenue), **14-day evaluation trial**, or **Commercial / Air-Gapped license** at **https://vectiqs.com**.

### Suggested Prompts (3)
1. `Audit our planned changes against active VectIQs ADRs, directives, and API specs`
2. `Check locked dependency versions and past bug fixes before fixing this error`
3. `Summarize recent swarm timeline milestones and third-party services for this repo`

---

## 2. Privacy, Telemetry & Permissions Disclosure

- **Telemetry:** **None** (zero analytics, zero tracking, zero external SaaS calls).
- **Network destinations:** User's configured local/self-hosted VectIQs Engine URL only (default `http://127.0.0.1:8765`; loopback bypasses `HTTP(S)_PROXY`).
- **Local storage:** `$PLUGIN_DATA` (`config.json`, workspace rule `cache/`, per-conversation `state/`).
- **MCP Bridge:** Spawns `vectiqs mcp` over stdio (`mem` → namespaced `vectiqs-neocortex_mem`, keeping all 12 tool names safely under Antigravity's 64-character limit).
- **Hooks:** Root `hooks.json` running local pure-stdlib Python scripts; fails open silently if offline or misconfigured.
- **Subagents:** Subagent-only (`subagent: true`, `mainAgent: false`) with read-only disk grants (`read_file`, `run_command`). Zero `edit_file` / `write_file`.
- **Sidecar UI:** Node built-ins + Antigravity's preinstalled `sidecar_sdk` (`SIDECAR_UI_ENTRYPOINT_AUX_PANE`).

---

## 3. Recommended Marketplace Screenshots

1. `SessionStart` banner showing edition detection, active pillars, and guard mode.
2. **Neocortex Settings** sidecar panel (guard mode selector, thresholds, custom patterns, workspace cache).
3. `architecture-auditor` returning a cited `PASS / WARN / BLOCK` matrix.
4. `PreToolUse` `force_ask` prompt citing a matched protected path or command rule.

---

## 4. Pre-Submission Checklist

- [x] `plugin.json` contains only documented top-level keys (`version: "1.0.1"`, `author: Aniket Walunj`).
- [x] `hooks.json` sits at plugin root and emits camelCase protojson.
- [x] `LICENSE` (`Apache-2.0` + BYOL notice), `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md` present.
- [x] GitHub Actions CI (`.github/workflows/qa.yml`) passing across Python `3.10` / `3.12` + Node `20`.
- [x] `git archive` verified clean (no `.env`, `.DS_Store`, `Logos & Assets/`, or `__pycache__`).
- [x] `vectiqs.com/documentation#integration-antigravity-neocortex`, `SearchIndex.ts`, `llms.txt`, and `llms-full.txt` updated.
- [x] Annotated `v1.0.1` tag and GitHub Release published on `aniwalunj/vectiqs-neocortex`.
- [x] Dual-theme vector logo (`assets/logo.svg`) + static `logo-dark.svg` / `logo-light.svg` variants bundled.
- [ ] Submit repository URL via Google Antigravity Plugin Marketplace portal.
