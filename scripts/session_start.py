#!/usr/bin/env python3
"""SessionStart hook: fast health/edition probe, workspace binding, and rule cache refresh."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402


def _make_banner(text: str) -> dict:
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": text,
                }
            }
        ]
    }


def main() -> None:
    try:
        payload = _common.read_stdin_json()
        data_dir = _common.get_plugin_data_dir()
        workspace_id = _common.get_workspace_id(payload)
        conv_id = str(payload.get("conversationId") or workspace_id)
        guard_mode = _common.get_guard_mode(data_dir)

        status = _common.probe_engine_status(timeout=0.3)
        prev_cache = _common.load_workspace_cache(data_dir, workspace_id)
        prev_rules = prev_cache.get("guardRules")
        safe_prev_rules = [r for r in prev_rules if isinstance(r, dict)] if isinstance(prev_rules, list) else []

        # Reset per-conversation tracking state cleanly at session start.
        _common.save_conv_state(
            data_dir,
            conv_id,
            {
                "conversationId": conv_id,
                "editCount": 0,
                "editedFiles": [],
                "memoryStored": False,
                "stopNudged": False,
                "lastNudgedEditCount": 0,
                "pendingErrorNudge": None,
                "nudgedErrorSignatures": [],
                "turnCount": 0,
                "lastRuleReminderTurn": 1,
            },
        )

        if not status["online"]:
            cache_obj = {
                **prev_cache,
                "workspaceId": workspace_id,
                "online": False,
                "baseUrl": status["baseUrl"],
                "checkedAt": status["checkedAt"],
                "guardRules": safe_prev_rules,
            }
            _common.save_workspace_cache(data_dir, workspace_id, cache_obj)
            msg = (
                f"VectIQs Neocortex: Engine offline at {status['baseUrl']} "
                f"(workspace: {workspace_id}, guard: {guard_mode}). "
                "Start with `python run.py` or obtain a free Startup Grant / 14-day trial "
                "at https://vectiqs.com — normal coding continues uninterrupted."
            )
            _common.emit_json(_make_banner(msg))
            return

        # Best-effort cache refresh for deterministic PreToolUse guard rules.
        guard_rules = list(safe_prev_rules)
        cache_refreshed = False
        extract_status, extract_data = _common.http_post_json(
            f"{status['baseUrl']}/v1/memory/extract",
            {
                "conversation_id": workspace_id,
                "query": "active directives constraints forbidden rules architecture decisions",
                "include_history": False,
                "limit": 10,
            },
            timeout=1.2,
        )
        if extract_status == 200 and isinstance(extract_data, dict):
            spec_mems = extract_data.get("specialized_memories")
            guard_rules = _common.compile_guard_rules(spec_mems)
            cache_refreshed = True

        cache_obj = {
            "workspaceId": workspace_id,
            "online": True,
            "baseUrl": status["baseUrl"],
            "edition": status["edition"],
            "editionId": status["editionId"],
            "activeLayers": status["activeLayers"],
            "skippedLayers": status["skippedLayers"],
            "activePillars": status["activePillars"],
            "guardRules": guard_rules,
            "cacheRefreshed": cache_refreshed,
            "checkedAt": time.time(),
        }
        _common.save_workspace_cache(data_dir, workspace_id, cache_obj)

        skipped_text = (
            f" | Skip: {', '.join(status['skippedLayers'])}"
            if status["skippedLayers"]
            else ""
        )
        pillar_nums = ", ".join(str(p) for p in status["activePillars"])
        msg = (
            f"VectIQs Neocortex: Online ({status['edition']}) at {status['baseUrl']} | "
            f"conversation_id: {workspace_id} | guard: {guard_mode}\n"
            f"Active pillars: [{pillar_nums}]{skipped_text} | "
            f"Cached guard rules: {len(guard_rules)}"
        )
        _common.emit_json(_make_banner(msg))
    except Exception as exc:
        _common.debug_log(f"session_start failed open: {exc}")
        _common.emit_json({"injectSteps": []})


if __name__ == "__main__":
    main()
