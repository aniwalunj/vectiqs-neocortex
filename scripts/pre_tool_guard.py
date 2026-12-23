#!/usr/bin/env python3
"""PreToolUse hook: fast cache-only guard supporting ask (default), deny, and turbo."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402


def _collect_rules(cache: Dict, cfg: Dict) -> List[Dict[str, str]]:
    raw_rules = cache.get("guardRules")
    rules: List[Dict[str, str]] = (
        [r for r in raw_rules if isinstance(r, dict)]
        if isinstance(raw_rules, list)
        else []
    )
    for pat in cfg.get("extraPathPatterns") or []:
        rules.append(
            {
                "layer": "config",
                "kind": "path",
                "pattern": pat,
                "source": f"Custom protected path pattern: {pat}",
            }
        )
    for pat in cfg.get("extraCommandPatterns") or []:
        rules.append(
            {
                "layer": "config",
                "kind": "command",
                "pattern": pat,
                "source": f"Custom blocked command pattern: {pat}",
            }
        )
    return rules


def main() -> None:
    try:
        payload = _common.read_stdin_json()
        data_dir = _common.get_plugin_data_dir()
        guard_mode = _common.get_guard_mode(data_dir)

        # Turbo mode proceeds straight through without asking or denying.
        if guard_mode == "turbo":
            _common.emit_json({"decision": "allow"})
            return

        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            _common.emit_json({"decision": "allow"})
            return

        tool_name = str(tool_call.get("name") or "")
        args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}

        workspace_id = _common.get_workspace_id(payload)
        cache = _common.load_workspace_cache(data_dir, workspace_id)
        cfg = _common.load_config(data_dir)
        rules = _collect_rules(cache, cfg)

        if not rules:
            _common.emit_json({"decision": "allow"})
            return

        target_kind = ""
        target_value = ""
        if tool_name == "run_command":
            target_kind = "command"
            target_value = str(args.get("CommandLine") or "")
        elif tool_name in ("edit_file", "write_file"):
            target_kind = "path"
            target_value = str(args.get("Path") or args.get("TargetFile") or "")
        else:
            _common.emit_json({"decision": "allow"})
            return

        for rule in rules:
            if rule.get("kind") != target_kind:
                continue
            pattern = str(rule.get("pattern") or "")
            if _common.match_pattern(target_value, pattern, kind=target_kind):
                layer = rule.get("layer", "directive")
                source = rule.get("source", pattern)
                # Use force_ask so Neocortex's Ask mode still prompts even when
                # Antigravity's global permissionPreset is Turbo / Always Allow.
                decision = "force_ask" if guard_mode == "ask" else guard_mode
                _common.emit_json(
                    {
                        "decision": decision,
                        "reason": (
                            f"VectIQs Neocortex [{layer}]: matched protected {target_kind} "
                            f"'{pattern}'. Rule: {source}"
                        ),
                    }
                )
                return

        _common.emit_json({"decision": "allow"})
    except Exception as exc:
        _common.debug_log(f"pre_tool_guard failed open: {exc}")
        _common.emit_json({"decision": "allow"})


if __name__ == "__main__":
    main()
