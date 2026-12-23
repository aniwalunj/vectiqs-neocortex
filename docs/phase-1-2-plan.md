# VectIQs Neocortex — Phase 1 + Phase 2 + Settings MCP App (`v0.2.0`) Plan

This workspace mirror records the approved implementation plan for VectIQs Neocortex.

## Locked-In Scope & Boundaries

- **Strict zero-modification boundary:** Do not modify any files inside `LLM Memory Engine/` (`vectiqs/`, `vectiqs-code/`, `vectiqs-omni/`).
- **Flat plugin root:** `plugin.json`, `mcp_config.json`, and `hooks.json` live directly in `VectIQs Neocortex/`.
- **MCP server keys:**
  - `vectiqs-neocortex` → spawns `vectiqs mcp` (12 official VectIQs memory tools).
  - `neocortex-settings` → spawns `python3 ${PLUGIN_ROOT}/scripts/settings_app_server.py --data_dir=${PLUGIN_DATA}` (companion MCP App Settings UI panel).
- **Old standalone `"vectiqs"` shortcut:** Kept untouched in `~/.gemini/config/mcp_config.json` during build/review; remove at cutover when registering/symlinking Neocortex (zero downtime, zero duplicates).
- **Logo asset:** Added `assets/logo.png` (`281×281` square transparent RGBA PNG padded from `Logos & Assets/Small Logo_Dark.png`; optional dual-theme variant later).
- **Registration:** Kept unregistered until user reviews files and resolves any bugs.
- **3 `PreToolUse` Guard Modes:** `"ask"` *(default)*, `"deny"` *(strict hard block)*, and `"turbo"` *(proceeds immediately with `{"decision": "allow"}` — skips Neocortex prompt/block only)*.
- **Git repo:** Initialized with `.gitignore`; `"repository": "https://github.com/aniwalunj/vectiqs-neocortex"`.
- **Storage:** Hooks and Settings App store runtime config, cache, and state strictly in `$PLUGIN_DATA`, falling back safely to `~/.cache/vectiqs-neocortex` (or `NEOCORTEX_DATA_DIR`) when unset.

## Included Components

1. **Phase 1 (`v0.1.0` — Cockpit):** `plugin.json`, `mcp_config.json`, `README.md`, `rules/AGENTS.md`, and 4 skills (`neocortex-memory-ops` + `references/layer-schemas.md`, `neocortex-version-sync`, `neocortex-spec-and-adr-audit`, `neocortex-onboarding`).
2. **Phase 2 (`v0.2.0` — Deterministic Hooks & Caching):** Root-level `hooks.json` + pure-stdlib scripts (`_common.py`, `session_start.py`, `pre_invocation.py`, `pre_tool_guard.py`, `post_tool_observe.py`, `stop_check.py`).
3. **Option B (Companion MCP App Settings Panel):** `scripts/settings_app_server.py` + self-contained `ui/settings.html` (`ui://neocortex-settings/app.html`) with `aux_pane` & `global` entrypoints for live control over `guardMode` (`ask`/`deny`/`turbo`), `stopEditThreshold`, custom path/command patterns, engine status, edition/active pillars, and cache clearing.
4. **Automated Tests:** `tests/test_hooks.py` covering strict protojson schemas, offline/Code/Omni/Bundle mocks, `ask`/`deny`/`turbo`, debouncing, loop prevention, Settings MCP App tools/resources, fail-open handling, and `< 100ms` latency targets.
