# VectIQs Neocortex — Phase 4 (`v1.0.0` Marketplace Launch) Plan Mirror

This workspace mirror records the approved Phase 4 plan for **VectIQs Neocortex**.

## Locked-In Scope & Decisions

- **Author:** `Aniket Walunj` (`https://vectiqs.com`) in `plugin.json`.
- **Plugin License:** **Apache-2.0** (zero-IP plugin wrapper only, trademark non-grant in Section 6, explicit BYOL scope notice for VectIQs Engine).
- **Logo Updates:** Replaced `assets/logo.png` with centered square dual-theme vector `assets/logo.svg` (`prefers-color-scheme` `#000000` / `#FFFFFF`) plus static `assets/logo-dark.svg` and `assets/logo-light.svg` variants from `Small Logo.svg`.
- **GitHub Auth:** Switched permanently to `aniwalunj` (`gh auth switch --user aniwalunj`).
- **Two Explicit Exemptions to Zero-Touch Rule:**
  1. `LLM Memory Engine/Website/vectiqs/` — direct updates to `Documentation.tsx`, `SearchIndex.ts`, `public/llms.txt`, and `public/llms-full.txt`.
  2. `_tool_vectiqs_status` in `vectiqs/mcp/tools.py`, `vectiqs-code/vectiqs/mcp/tools.py`, and `vectiqs-omni/vectiqs/mcp/tools.py` — derive edition from running `/api/v1/config` flags instead of hardcoded `CURRENT_EDITION`.
- **Release Actions:** Push `main`, verify CI, set GitHub repo topics, create annotated `v1.0.0` tag, and publish GitHub Release `v1.0.0`.
- **Live DB Safety:** Zero test writes to Postgres during automated checks; ask before storing a real `v1.0.0` milestone entry.
