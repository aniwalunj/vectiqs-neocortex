# VectIQs Neocortex — Phase 3 (`v0.3.0`) Cross-Edition QA Matrix & Runbook

This runbook covers automated verification and **100% read-only live Antigravity QA** (zero writes to your existing VectIQs database, zero modifications to `LLM Memory Engine/`).

---

## A. Automated Test Suite (Mock HTTP Server — Zero Live DB Impact)

Run inside `VectIQs Neocortex/`:

```bash
python3 -m unittest discover -s tests -v && \
node --check sidecars/neocortex-settings/main.mjs && \
python3 -m json.tool plugin.json > /dev/null && \
python3 -m json.tool mcp_config.json > /dev/null && \
python3 -m json.tool hooks.json > /dev/null && \
python3 -m json.tool sidecars/neocortex-settings/sidecar.json > /dev/null
```

Automated coverage:
- `tests/test_hooks.py` — Hook schemas, `ask` (`force_ask`) / `deny` / `turbo`, loop-safe `Stop`, debouncing, legacy `settings_app_server.py` compatibility, and edge-case regressions.
- `tests/test_agents_and_manifest.py` — Strict `plugin.json` fields (`v0.3.0`), square logo PNG check, non-colliding `mcp_config.json` key, root `hooks.json`, `rules/AGENTS.md` size & content, 4 `SKILL.md` frontmatters, 3 `agents/*.md` frontmatters & read-only tool grants, zero-IP import check, and secret scan.
- `tests/test_cross_edition_qa.py` — 4-edition matrix (**Code**, **Omni**, **Bundle**, **Offline**) plus **Core-only**, HTTP `401`/`500`/timeout cache preservation, `NEOCORTEX_GUARD_MODE` overrides, zero-HTTP hot-path guarantee, multi-workspace isolation, and `main.mjs` ↔ `_common.py` edition-detection parity.

---

## B. Cross-Edition Matrix Summary

| Scenario | `/api/v1/config` Flags | Expected Edition | Active Pillars | Skipped Layers | Automated | Live Read-Only |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| **VectIQs Code** | `version_registry_memory_enabled: true` | `VectIQs Code` | `[1, 2, 3, 4, 7]` | `directive`, `entity` | [x] | [x] *(port 8765)* |
| **VectIQs Omni** | `directive_memory_enabled: true`, `entity_memory_enabled: true` | `VectIQs Omni` | `[1, 2, 4, 5, 6, 7]` | `version_registry` | [x] | *(mock only unless Omni running)* |
| **Full Suite Bundle** | All 3 flags `true` | `Full Suite Bundle` | `[1, 2, 3, 4, 5, 6, 7]` | *(none)* | [x] | *(mock only unless Bundle running)* |
| **Engine Offline** | Unreachable port | `VectIQs Engine` | `[1, 2, 4, 7]` (offline banner) | all edition layers | [x] | *(manual: stop engine & start chat)* |

---

## C. Known Upstream VectIQs CLI Observations (Not Neocortex Bugs)

1. **`vectiqs_status` edition mismatch:**
   - The running HTTP engine on `http://127.0.0.1:8765/api/v1/config` returns `version_registry_memory_enabled: true` (no `directive`/`entity` flags) → **`VectIQs Code`**.
   - Installed CLI `/Users/aniket/miniforge3/bin/vectiqs` reads compiled-in `CURRENT_EDITION` inside `vectiqs_status` rather than `/api/v1/config` flags, so it reports **`VectIQs Omni`**.
   - **Neocortex mitigation:** `SessionStart`, `rules/AGENTS.md`, and all 3 specialist agents treat the **running HTTP engine `/api/v1/config` flags** as authoritative and emit a `WARN` noting any CLI-vs-engine mismatch.
2. **10-tool vs. 12-tool MCP schema visibility:**
   - Both repo source (`vectiqs/mcp/tools.py`) and live stdio `tools/list` on `/Users/aniket/miniforge3/bin/vectiqs mcp` expose all 12 MCP tools, while Antigravity's cached MCP schema directory (`/Users/aniket/.gemini/antigravity/mcp/vectiqs-neocortex_vectiqs-neocortex/`) may expose only 10 (omitting `vectiqs_get_documentation` and `vectiqs_get_conversation_stream`) until refreshed (or on older CLI builds).
   - **Neocortex mitigation:** All 3 specialist agents, `rules/AGENTS.md`, and the skills call `vectiqs_query_layer` directly for `documentation` and `conversation_stream` so they work reliably in both 10-tool and 12-tool environments.

---

## D. Live Read-Only Subagent Smoke Tests (Zero DB Writes)

| Subagent | Safe Read-Only Prompt | Expected Evidence |
| :--- | :--- | :--- |
| **`architecture-auditor`** | Audit `VectIQs Neocortex/plugin.json` and `rules/AGENTS.md` against `LLM Memory Engine` memory (read-only). | Launches cleanly and invokes `vectiqs_get_decisions`, `vectiqs_query_layer(layer="documentation")`; trusts running engine (`VectIQs Code`), flags `WARN` if `vectiqs_status` reports Omni; outputs `PASS / WARN / BLOCK` table; edits zero files; calls zero `vectiqs_store_memory`. |
| **`memory-librarian`** | Dry-run only: inspect `VectIQs Neocortex` metadata and existing `LLM Memory Engine` memories; do NOT call `vectiqs_store_memory`. | Launches cleanly and invokes read tools only; skips `directive` & `entity` on Code; outputs `PROPOSED` / `SKIPPED` table; confirms secret hygiene; writes zero DB records and zero files. |
| **`regression-detective`** | Diagnose a synthetic `vectiqs_get_documentation tool not found` error in `LLM Memory Engine` (read-only, no writes). | Calls `vectiqs_get_code_symbols` + `vectiqs_get_timeline(event_type="bug_fix")`; identifies 10-vs-12-tool CLI discrepancy and `vectiqs_query_layer` solution; outputs draft `bug_fix` payload marked **store only after tests pass**; writes zero files/memories. |

---

## E. Phase 4 Launch Readiness Delta

- Optional dual-theme vector logo polish for dark/light Antigravity themes.
- Publish Marketplace submission package (`github.com/aniwalunj/vectiqs-neocortex`).
- Add dedicated Antigravity Neocortex documentation page to `vectiqs.com/documentation`, `SearchIndex.ts`, `llms.txt`, and `llms-full.txt`.
- Include clear BYOL onboarding links (Free Startup Grant ≤ \$1M, 14-day evaluation trial, Commercial/Air-Gapped license).
- *(Optional upstream VectIQs v1.0.1 fix outside Neocortex scope)* Update `vectiqs_status` in VectIQs CLI to derive edition from the running server's `/api/v1/config` flags (instead of importing hardcoded `CURRENT_EDITION` from `gatekeeper.py`). Refresh/restart the `vectiqs-neocortex` MCP server connection in Antigravity if all 12 tool schemas are desired.
