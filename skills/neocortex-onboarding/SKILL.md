---
name: neocortex-onboarding
description: >-
  Bootstraps a workspace with VectIQs Neocortex by checking engine health and
  BYOL edition, confirming the workspace conversation_id, inspecting existing
  memory density, guiding secret-free baseline seeding, and optionally guiding
  vectiqs watch startup. Use on first-time setup, when opening a new repository,
  or when diagnosing an offline VectIQs engine.
---

# Neocortex Workspace Onboarding

Prepares a repository to use all VectIQs Neocortex pillars cleanly and safely.

## 1. Probe Engine Health & BYOL Readiness

1. Rely on the `SessionStart` banner (authoritative `/api/v1/config` flags from the running engine) when present, and call `vectiqs_status` for model/index diagnostics. If `vectiqs_status` disagrees on edition, trust the running engine's flags and note the CLI-vs-engine mismatch once.
2. **If offline:** Present one calm action list and stop memory operations for now:
   - Start the local engine: `python run.py` (or check `VECTIQS_PORT`, default `8765`).
   - Need a license? Free Startup Grant (≤ \$1M USD annual revenue), 14-day evaluation trial, or Commercial / Air-Gapped license at **https://vectiqs.com**.
   - Optionally open [Neocortex Settings](sidecar://vectiqs-neocortex/neocortex-settings/) (right-hand side pane `+` menu → **Neocortex Settings**) or check `~/.gemini/antigravity/plugin_data/vectiqs-neocortex/config.json` (`NEOCORTEX_GUARD_MODE`) to confirm guard mode (`ask` / `deny` / `turbo`).
3. **If online:** Note the active edition and report which pillars are enabled:
   - **VectIQs Code:** 5 pillars (skips `directive`, `entity`).
   - **VectIQs Omni:** 6 pillars (skips `version_registry`).
   - **Full Suite Bundle:** All 7 pillars across all 8 layers.

## 2. Confirm Workspace Namespace & Existing Density

1. Confirm `conversation_id` equals the repository root folder basename.
2. Call `vectiqs_get_context` (query: `"project architecture overview rules specs"`) and `vectiqs_get_timeline` (`limit: 10`) to see what institutional memory already exists.

## 3. Guided Baseline Seeding (Ask Before Bulk Writes)

Summarize what is missing and ask the user before bulk-writing baseline records. **Never store secrets, keys, tokens, or `.env` values.**

- **Code & Bundle:** Run `neocortex-version-sync` on core manifests/lockfiles (`package.json`, `pyproject.toml`, `requirements.txt`, `Cargo.toml`, `go.mod`).
- **Omni & Bundle:** Record key external services/providers/environments/limits into `entity` (no credentials) and standing team rules into `directive`.
- **All editions:** Capture 2–5 core architecture choices (`decision`), primary API/schema contracts (`documentation`), and one `timeline` entry (`event_type: "milestone"`, title: `"Neocortex workspace onboarded"`).

## 4. Optional `vectiqs watch` Companion (*Code & Bundle only*)

Neocortex does **not** replace disk diff tracking. For continuous file-diff ingestion on **Code** or **Bundle** editions, share the exact command for the user to run in a separate terminal:

```bash
vectiqs watch "<absolute-workspace-path>" --conversation-id "<workspace-basename>"
```

## 5. Verify & Summarize

1. Call `vectiqs_get_context` once to verify seeded records are retrievable.
2. Output a concise onboarding summary:
   - Engine status, edition, and `conversation_id`
   - Active pillars vs. edition-skipped pillars
   - Count of baseline records seeded by layer (fast-path confirmed)
   - Current hook guard mode (`ask` / `deny` / `turbo`)
