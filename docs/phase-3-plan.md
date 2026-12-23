# VectIQs Neocortex — Phase 3 (`v0.3.0`) Plan Mirror

This workspace mirror records the approved Phase 3 plan for **VectIQs Neocortex**.

## Locked-In Scope & Boundaries

- **Strict zero-modification boundary:** Zero changes to `LLM Memory Engine/` (`vectiqs/`, `vectiqs-code/`, `vectiqs-omni/`) or `/Users/aniket/miniforge3/bin/vectiqs`.
- **Zero live DB writes during QA:** Live checks against `127.0.0.1:8765` are strictly read-only. All mutation and cross-edition scenarios run against an isolated mock HTTP server in `tests/test_cross_edition_qa.py`.
- **Legacy files preserved:** `scripts/settings_app_server.py` and `ui/settings.html` remain untouched for backwards test compatibility.
- **Subagent-only visibility:** All 3 custom agents declare `subagent: true`, `mainAgent: false`, and `tools: [read_file, run_command]` (zero `edit_file` / `write_file`; do not list `call_mcp_tool` — Antigravity injects MCP access via `mcp_servers`).
- **10/12-tool robustness:** Agents call `vectiqs_query_layer` directly for `documentation` and `conversation_stream` so they work reliably on both 10-tool and 12-tool `vectiqs mcp` builds.
- **Edition-truth precedence:** Trust the `SessionStart` banner (running HTTP engine `/api/v1/config` flags) over `vectiqs_status` (upstream VectIQs CLI reads local `CURRENT_EDITION`); emit a `WARN` whenever they disagree.

## Deliverables

1. **Specialist Subagents (`agents/`):** `architecture-auditor.md`, `memory-librarian.md`, `regression-detective.md`.
2. **Manifest, Rules & Docs:** `plugin.json` (`0.3.0`), `rules/AGENTS.md` (precedence + `vectiqs_query_layer` + Section 7 delegation table), `README.md` (sidecar cleanup, 10–12 tools, v0.3.0 roadmap).
3. **Automated QA Suites (`tests/`):** `test_agents_and_manifest.py` and `test_cross_edition_qa.py`.
4. **Live Read-Only QA Runbook:** `docs/phase-3-qa-matrix.md`.
