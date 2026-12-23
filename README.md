# VectIQs Neocortex (`v1.0.2`)

**VectIQs Neocortex** is the official, free-to-install **Google Antigravity plugin** that turns a passive VectIQs MCP connection into an **active, edition-aware, 7-pillar engineering memory system**—complete with deterministic lifecycle hooks, 3 read-only specialist subagents, and a native **Neocortex Settings** sidecar panel.

> **Bring Your Own License (BYOL) · Zero IP · Apache-2.0 Wrapper:** This plugin contains **zero** VectIQs engine source code, extraction logic, or database schemas. It connects to your running self-hosted VectIQs Engine (`http://127.0.0.1:8765`).
> Need a license? Get a **Free Startup Grant** (≤ \$1M USD annual revenue), **14-day free evaluation trial**, or **Commercial / Air-Gapped license** at **https://vectiqs.com**.
> Docs: **https://vectiqs.com/documentation#integration-antigravity-neocortex** · License: [Apache-2.0](./LICENSE) · [Changelog](./CHANGELOG.md) · [Security](./SECURITY.md) · [Contributing](./CONTRIBUTING.md)

---

## What's Included (`v1.0.2` — Marketplace Release)

| Component | File(s) | Purpose |
| :--- | :--- | :--- |
| Manifest | `plugin.json` | Strict Antigravity metadata + dual-theme vector `assets/logo.svg` (256×256 padded square, auto-switches `#000000` / `#FFFFFF` via `prefers-color-scheme`; standalone `logo-dark.svg` & `logo-light.svg` also included) |
| MCP Bridge | `mcp_config.json` | Connects `vectiqs mcp` (`vectiqs-neocortex_mem` — all 12 VectIQs tools safely under the 64-character MCP name limit; rules/skills/agents also use `vectiqs_query_layer` directly for `documentation` & `conversation_stream`) |
| Mandatory Rules | `rules/AGENTS.md` | Always-on 7-pillar contract, edition-truth precedence, write & secret hygiene, specialist delegation table |
| Skills (4) | `skills/*/SKILL.md` | `neocortex-memory-ops` (+ schema ref), `neocortex-version-sync`, `neocortex-spec-and-adr-audit`, `neocortex-onboarding` |
| Specialist Subagents (3) | `agents/*.md` | `architecture-auditor`, `memory-librarian`, `regression-detective` (subagent-only, zero workspace file edits, 10/12-tool safe) |
| Lifecycle Hooks | `hooks.json` + `scripts/*.py` | `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop` (pure Python 3 stdlib, zero pip deps) |
| Settings UI Sidecar | `sidecars/neocortex-settings/` | Native Antigravity UI sidecar (`sidecar://vectiqs-neocortex/neocortex-settings/`) — controls guard mode (`ask`/`deny`/`turbo`), thresholds, custom patterns & cache with zero MCP tool clutter |
| QA & Tests | `tests/*.py`, `docs/phase-3-qa-matrix.md` | Pure stdlib `unittest` suites covering hooks, manifest/agent validation, and 4-edition + degraded cross-edition QA matrix |

---

## Prerequisites

- **Google Antigravity**
- **Python 3.10+** (`python3` on PATH — on Windows, update `python3` to `python` in `hooks.json` and `mcp_config.json` if needed)
- **`vectiqs` CLI** on PATH (for `vectiqs mcp`)
- **Running VectIQs Engine v1.0.0** (optional — plugin fails open gracefully if offline)

---

## Local Installation & Cutover (Manual — After Review)

1. **Avoid duplicate VectIQs tools:** Remove any standalone `"vectiqs"` entry from `~/.gemini/config/mcp_config.json` **at the same time** you enable Neocortex.
   > Moving the server into the plugin ties its lifecycle to Neocortex's toggle: turning Neocortex off turns the plugin's MCP tools, rules, skills, and hooks off together.
2. **Symlink the plugin directory into Antigravity:**
   ```bash
   ln -s "$(pwd)" \
     ~/.gemini/config/plugins/vectiqs-neocortex
   ```
3. **Open [VectIQs Neocortex](customization://vectiqs-neocortex)** in Antigravity Customizations to toggle the entire plugin On/Off.
4. **Open Neocortex Settings (right-hand side pane):**
   - Open any conversation, click the **`+`** button in the **right-hand auxiliary side pane**, and select **Neocortex Settings** *(note: sidecars live in the right-hand side pane, not the left sidebar)*.
   - Or click the pill link in chat: [Neocortex Settings](sidecar://vectiqs-neocortex/neocortex-settings/).
   - Headless/manual fallback: edit `~/.gemini/antigravity/plugin_data/vectiqs-neocortex/config.json` directly or set `NEOCORTEX_GUARD_MODE`.

### Updating the Logo
`assets/logo.svg` is a centered, square, pure-vector SVG (`256×256`, `viewBox="0 0 220 220"`, ~10% margin) that switches automatically between `#000000` (light themes) and `#FFFFFF` (dark themes) via `@media (prefers-color-scheme: dark)`. Standalone static variants are also bundled at `assets/logo-dark.svg` (for light backgrounds) and `assets/logo-light.svg` (for dark backgrounds).

---

## Configuration

### 1. Guard Modes (`PreToolUse`)

Configure via `$PLUGIN_DATA/config.json` (`~/.gemini/antigravity/plugin_data/vectiqs-neocortex/config.json`) or the `NEOCORTEX_GUARD_MODE` env var (env var overrides `config.json`):

| Mode | Behavior |
| :--- | :--- |
| **`ask`** *(default)* | Prompts for confirmation when an edit or command matches a cached critical rule or custom pattern. |
| **`deny`** | Hard-blocks conflicting edits or commands immediately. |
| **`turbo`** | Proceeds straight through (`{"decision": "allow"}`) without Neocortex prompts or blocks. *(Cannot override Antigravity's built-in sandbox or OS permissions.)* |

Example `$PLUGIN_DATA/config.json` *(falls back to `~/.cache/vectiqs-neocortex/config.json` when `PLUGIN_DATA` is unset)*:

```json
{
  "guardMode": "ask",
  "stopEditThreshold": 3,
  "reminderTurnInterval": 10,
  "extraPathPatterns": ["vendor/", "migrations/applied/"],
  "extraCommandPatterns": ["git push --force", "DROP TABLE"]
}
```

### 2. Engine Connection & Auth

- **`vectiqs mcp` (v1.0.0):** Reads `VECTIQS_PORT` / `PORT` (default `8765`). It does **not** currently read `VECTIQS_API_URL` or `VECTIQS_HOST`; for a remote engine, pass `args: ["mcp", "--host", "<host>", "--port", "<port>"]` in `mcp_config.json`.
- **Lifecycle Hooks & Settings App:** Honor `VECTIQS_API_URL`, `VECTIQS_HOST`, and `VECTIQS_PORT` / `PORT` (default `http://127.0.0.1:8765`).
- **Bearer Tokens:** Both MCP and hooks read `VECTIQS_API_KEY`, `API_KEY`, `ADMIN_TOKEN`, or `VECTIQS_ADMIN_TOKEN`.

---

## Edition Matrix & The 7 Pillars

| Edition | Active Pillars | Skipped Layers |
| :--- | :--- | :--- |
| **VectIQs Code** | Living ADR Guard (1), Swarm Flight Recorder (2), Version Lock Sentinel (3), Bug & Regression Recall (4), Spec & API Contract Sync Guard (7) | `directive`, `entity` |
| **VectIQs Omni** | Pillars 1, 2, 4, Inviolable Directive Shield (5), Third-Party Service & Infra Registry (6), Pillar 7 | `version_registry` |
| **Full Suite Bundle** | **All 7 pillars** across all 8 layers | None |

> **Important Correction:** The `entity` layer models **real-world entities, services, organizations, accounts, and limits**—it is **not** a code AST/call-graph index.

---

## MCP Mode vs. Proxy Mode

In Antigravity MCP mode, VectIQs **cannot** intercept or strip the active conversation transcript (only VectIQs Proxy Mode `/v1/chat/completions` does that). Savings come from **cross-session and cross-subagent recall**; continue using Antigravity's native `/compact` for in-thread compaction.

## Optional `vectiqs watch` Companion (*Code & Bundle*)

Neocortex does not replace disk diff watching. Run `vectiqs watch` in a separate terminal if desired:

```bash
vectiqs watch "/path/to/your/repo" --conversation-id "your-repo"
```

---

## Specialist Subagents (`v0.3.0`)

All 3 agents ship as subagent-only (`subagent: true`, `mainAgent: false`) with read-only workspace permissions (`read_file`, `run_command`; no `edit_file` / `write_file`). MCP server access is injected automatically by Antigravity (`mcp_servers` prompt section; do **not** put `call_mcp_tool` in `tools:` because it is not a subagent registry component).

| Agent | Role |
| :--- | :--- |
| `architecture-auditor` | Read-only compliance reviewer returning a cited `PASS / WARN / BLOCK` matrix across ADRs, directives, API specs, locked versions, service registries, and secret hygiene. |
| `memory-librarian` | Curates, deduplicates, seeds baseline manifests/specs/service registries, and writes fast-path checkpoints (asks before > 5 writes; scrubs secrets). |
| `regression-detective` | Cross-references stack traces against `code` symbols and `timeline` (`bug_fix`) before proposing a minimal fix and draft post-verification `bug_fix` payload. |

> **CLI vs. Engine Compatibility Notes:**
> - **10–12 MCP tools:** Previously, the server key `vectiqs-neocortex` created a 40-char prefix (`mcp_vectiqs-neocortex_vectiqs-neocortex_`), exceeding the 64-char limit for `vectiqs_get_documentation` (65 chars) and `vectiqs_get_conversation_stream` (71 chars). Shortening the server key to `mem` (`mcp_vectiqs-neocortex_mem_`, 26 chars) loads all 12 tools cleanly; all rules, skills, and subagents also call `vectiqs_query_layer` directly as extra protection.
> - **Edition-truth precedence:** `vectiqs_status` in VectIQs CLI v1.0.0 reads the local CLI package's `CURRENT_EDITION` rather than `/api/v1/config`. Neocortex treats the `SessionStart` banner (from the running HTTP engine's `/api/v1/config` flags) as authoritative and logs a `WARN` if they disagree.

## Hook Design & Fail-Open Guarantee

- **Zero external dependencies:** All hook scripts use pure Python 3 stdlib; the **Neocortex Settings** panel runs as a native Antigravity UI sidecar (`sidecars/neocortex-settings/`) using Node built-ins and Antigravity's preinstalled `sidecar_sdk`. *(Legacy `scripts/settings_app_server.py` and `ui/settings.html` remain untouched solely for backwards test compatibility.)*
- **Fail-open resilience:** Offline engine, timeouts, 401s, or malformed JSON never crash or hang Antigravity.
- **Fast hot paths:** Only `SessionStart` (and manual refresh in Settings) touches HTTP (`0.3s` `/health` + `0.3s` `/api/v1/config` + best-effort `1.2s` `/v1/memory/extract`). `PreInvocation`, `PreToolUse`, `PostToolUse`, and `Stop` are strictly cache-only.
- **Loop-safe `Stop` hook:** Checks `continuationActive`, `terminationReason == "NO_TOOL_CALL"`, `fullyIdle`, `editCount >= stopEditThreshold`, `not memoryStored`, and `not stopNudged`.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
node --check sidecars/neocortex-settings/main.mjs
node -e "const fs=require('fs'),h=fs.readFileSync('sidecars/neocortex-settings/index.html','utf8'),m=h.match(/<script>([\s\S]*?)<\/script>/); if(!m) process.exit(1); new Function(m[1]); console.log('INDEX_HTML_JS_OK');"
```

---

## Troubleshooting

- **Engine offline (`127.0.0.1:8765`):** Hooks fail open silently and inject one calm notice. Start your engine with `python run.py` or grab a Free Startup Grant / 14-day trial at **https://vectiqs.com**.
- **Duplicate VectIQs MCP tools:** Remove any standalone `"vectiqs"` entry from `~/.gemini/config/mcp_config.json` when enabling Neocortex so tools don't appear twice.
- **10 vs. 12 MCP tools visible:** If Antigravity's cached MCP schema folder shows 10 tools instead of 12, refresh/restart the `vectiqs-neocortex` MCP server. All Neocortex rules, skills, and agents call `vectiqs_query_layer` directly for `documentation` and `conversation_stream`, so both environments work identically.
- **`vectiqs_status` edition mismatch on older CLI builds:** Earlier VectIQs v1.0.0 builds read local `CURRENT_EDITION`; Neocortex trusts the running engine's `/api/v1/config` flags (`SessionStart` banner) first. Update your VectIQs engine/CLI (`_tool_vectiqs_status` now reads `/api/v1/config` directly).
- **Windows:** Replace `python3` with `python` in `hooks.json` if `python3` isn't on `PATH`.

---

## Release History & Status

- **`v1.0.2` (Current — GA):** `Stop` hook re-nudges every `max(threshold, 10)` additional un-checkpointed edits via `lastNudgedEditCount` instead of firing only once per session.
- **`v1.0.1`:** Dual-theme vector SVG logo (`assets/logo.svg` + `logo-dark.svg`/`logo-light.svg`), `mem` MCP server key (`agy plugin validate --strict` passing with 0 warnings across all 12 tools), and canonical Apache-2.0 `LICENSE` + `NOTICE` split.
- **`v1.0.0`:** Marketplace launch package (`CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md`, GitHub Actions CI, `docs/marketplace-submission.md`), `author: Aniket Walunj`, `vectiqs.com/documentation` integration, and companion `vectiqs_status` `/api/v1/config` fix.
- **`v0.3.0`:** Specialist subagents (`architecture-auditor`, `memory-librarian`, `regression-detective`), cross-edition QA matrix, glob/cache hardening, and live read-only QA runbook.
- **`v0.2.0`:** Deterministic lifecycle hooks, caching, `ask`/`deny`/`turbo` modes, and native UI sidecar (`sidecars/neocortex-settings/`).
- **`v0.1.0`:** Zero-IP plugin cockpit (`plugin.json`, `mcp_config.json`, `rules/AGENTS.md`, 4 skills).

See [CHANGELOG.md](./CHANGELOG.md) for full details and [docs/marketplace-submission.md](./docs/marketplace-submission.md) for listing metadata.
