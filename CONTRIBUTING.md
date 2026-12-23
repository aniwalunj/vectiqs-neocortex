# Contributing to VectIQs Neocortex

Thank you for helping improve **VectIQs Neocortex**!

## Prerequisites

- **Python 3.10+** (pure stdlib — zero `pip` dependencies required)
- **Node.js 20+** (for syntax-checking `sidecars/neocortex-settings/`)
- **Google Antigravity** (optional, for live manual verification)

## Hard Rules for Contributions

1. **Keep the plugin zero-IP:** Never import or copy VectIQs Engine source code, extraction logic, or database schemas into this repository.
2. **Keep runtime dependencies at zero:** Hook scripts must use Python 3 stdlib only; the sidecar must use only Node built-ins and Antigravity's preinstalled `sidecar_sdk`.
3. **Never commit secrets or raw design files:** Do not commit `.env`, tokens, credentials, or `.pxd` source assets (`Logos & Assets/` is gitignored).
4. **Preserve strict manifest fields:** Only use documented top-level keys in `plugin.json` (unknown keys are silently dropped by Antigravity).
5. **Respect subagent safety:** Do not grant file-editing tools (`edit_file` / `write_file`) or invalid `call_mcp_tool` frontmatter entries to read-only specialist agents.

## Local Verification

Run the full automated suite before opening a PR:

```bash
python3 -m unittest discover -s tests -v
node --check sidecars/neocortex-settings/main.mjs
node -e "const fs=require('fs'),h=fs.readFileSync('sidecars/neocortex-settings/index.html','utf8'),m=h.match(/<script>([\s\S]*?)<\/script>/); if(!m) process.exit(1); new Function(m[1]); console.log('INDEX_HTML_JS_OK');"
python3 -m json.tool plugin.json > /dev/null
python3 -m json.tool mcp_config.json > /dev/null
python3 -m json.tool hooks.json > /dev/null
python3 -m json.tool sidecars/neocortex-settings/sidecar.json > /dev/null
```

## Submitting Changes

1. Fork or branch from `main`.
2. Make focused changes with matching test updates in `tests/`.
3. Verify CI passes (`.github/workflows/qa.yml`).
4. Note that contributions submitted to this repository are licensed under **Apache-2.0** (see [LICENSE](./LICENSE)).
