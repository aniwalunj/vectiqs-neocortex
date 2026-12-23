# Security Policy

## Scope & Architecture

**VectIQs Neocortex** is a **free-to-install, zero-IP** plugin wrapper for Google Antigravity.

- **No VectIQs engine code bundled:** This repository contains only Markdown rules/skills/agents, JSON manifests, lightweight pure-stdlib Python hook scripts, a native UI sidecar (`sidecars/neocortex-settings/`), docs, and tests.
- **Zero telemetry & zero cloud dependency:** Hooks and the Settings sidecar communicate **only** with your configured local/self-hosted VectIQs Engine URL (default: `http://127.0.0.1:8765`, bypassing `HTTP(S)_PROXY` for loopback hosts).
- **Local runtime storage only:** Config, cache, and per-conversation state live strictly in `$PLUGIN_DATA` (fallback: `~/.cache/vectiqs-neocortex`).

## Secret-Hygiene Guarantees

- Rules, skills, and all 3 specialist subagents explicitly forbid storing API keys, Bearer tokens, JWTs, webhook secrets, passwords, SSH/TLS private keys, session cookies, credentialed database URLs, or raw `.env` contents in any VectIQs memory layer.
- Automated tests (`tests/test_agents_and_manifest.py`) scan the repository for common credential patterns and forbidden VectIQs engine imports.
- Loopback `.env` guards safely ignore template files (`.env.example`, `.env.sample`, `.env.template`, `.env.dist`).

## Permission Boundaries

- **Specialist subagents are read-only on disk:** `architecture-auditor`, `memory-librarian`, and `regression-detective` grant only `read_file` and `run_command` (no `edit_file` or `write_file`).
- **`PreToolUse` `turbo` mode** skips only Neocortex's own prompt/block; it **cannot** bypass Google Antigravity's built-in sandbox or OS permissions.
- **Fail-open hooks:** Network errors, timeouts, `401`s, or malformed JSON never crash or hang the IDE.

## Reporting a Vulnerability

Please report security issues privately before public disclosure:

- Open a **GitHub Security Advisory** on `https://github.com/aniwalunj/vectiqs-neocortex/security/advisories`, **or**
- Contact the VectIQs team via **https://vectiqs.com**.

Include reproduction steps, affected plugin version, OS, and VectIQs edition. Never include real API keys, tokens, or private database dumps in reports.
