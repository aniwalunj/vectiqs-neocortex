# VectIQs Neocortex (`v0.2.0`)

**VectIQs Neocortex** is the official, free-to-install **Google Antigravity plugin** that turns a passive VectIQs MCP connection into an **active, edition-aware, 7-pillar engineering memory system**—complete with deterministic lifecycle hooks and an interactive **Settings MCP App** panel.

> **Bring Your Own License (BYOL) · Zero IP:** This plugin contains **zero** VectIQs engine source code, extraction logic, or database schemas. It connects to your running self-hosted VectIQs Engine v1.0.0 (`http://127.0.0.1:8765`).
> Need a license? Get a **Free Startup Grant** (≤ \$1M USD annual revenue), **14-day evaluation trial**, or **Commercial / Air-Gapped license** at **https://vectiqs.com**.

---

## What's Included (`v0.2.0` — Phases 1 + 2 + Settings Panel)

| Component | File(s) | Purpose |
| :--- | :--- | :--- |
| Manifest | `plugin.json` | Strict Antigravity metadata + `assets/logo.png` (281×281 padded transparent PNG) |
| MCP Bridge | `mcp_config.json` | Connects `vectiqs mcp` (`vectiqs-neocortex` — 12 VectIQs tools) |
| Mandatory Rules | `rules/AGENTS.md` | Always-on 7-pillar contract, edition gating, write & secret hygiene |
| Skills (4) | `skills/*/SKILL.md` | `neocortex-memory-ops` (+ schema ref), `neocortex-version-sync`, `neocortex-spec-and-adr-audit`, `neocortex-onboarding` |
| Lifecycle Hooks | `hooks.json` + `scripts/*.py` | `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop` (pure Python 3 stdlib, zero pip deps) |
| Settings UI Sidecar | `sidecars/neocortex-settings/` | Native Antigravity UI sidecar (`sidecar://vectiqs-neocortex/neocortex-settings/`) — controls guard mode (`ask`/`deny`/`turbo`), thresholds, custom patterns & cache with zero MCP tool clutter |
| Tests | `tests/test_hooks.py` | Pure stdlib `unittest` suite with mock VectIQs HTTP server & latency assertions |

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
`assets/logo.png` is generated from `Logos & Assets/Small Logo_Dark.png` (centered on a 281×281 transparent square with ~10% margin so Antigravity doesn't crop it). To replace it later (for example, with a dual-theme or white-stroke variant for dark UI themes), swap `assets/logo.png` (or `assets/logo.svg`) and update `"logo"` in `plugin.json`.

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

## Hook Design & Fail-Open Guarantee

- **Zero external dependencies:** All scripts use pure Python 3 stdlib (including the Settings MCP App UI, which speaks SEP-1865 JSON-RPC directly with zero `node_modules`).
- **Fail-open resilience:** Offline engine, timeouts, 401s, or malformed JSON never crash or hang Antigravity.
- **Fast hot paths:** Only `SessionStart` (and manual refresh in Settings) touches HTTP (`0.3s` `/health` + `0.3s` `/api/v1/config` + best-effort `1.2s` `/v1/memory/extract`). `PreInvocation`, `PreToolUse`, `PostToolUse`, and `Stop` are strictly cache-only.
- **Loop-safe `Stop` hook:** Checks `continuationActive`, `terminationReason == "NO_TOOL_CALL"`, `fullyIdle`, `editCount >= stopEditThreshold`, `not memoryStored`, and `not stopNudged`.

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Roadmap

- **Phase 2 (`v0.2.0`) — Complete:** Deterministic hooks, caching, `ask`/`deny`/`turbo` modes, and companion Settings MCP App panel.
- **Phase 3 (`v0.3.0`):** Specialist `agents/` (`architecture-auditor.md`, `memory-librarian.md`, `regression-detective.md`) + full cross-edition live QA matrix.
- **Phase 4 (`v1.0.0`):** Dual-theme logo polish (optional), Marketplace submission, and `vectiqs.com` docs integration.
