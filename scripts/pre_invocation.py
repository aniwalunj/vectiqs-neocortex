#!/usr/bin/env python3
"""PreInvocation hook: cache-only debounced reminders (strict PreInvocationHookResult)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402


def _result(messages: list[str]) -> dict:
    return {
        "injectSteps": [
            {"systemMessage": {"systemMessage": m}} for m in messages if m
        ],
        "terminationBehavior": "",
    }


def main() -> None:
    try:
        payload = _common.read_stdin_json()
        data_dir = _common.get_plugin_data_dir()
        workspace_id = _common.get_workspace_id(payload)
        conv_id = str(payload.get("conversationId") or workspace_id)
        invocation_num = payload.get("invocationNum", 0)
        try:
            invocation_num = int(invocation_num)
        except (TypeError, ValueError):
            invocation_num = 0

        cache = _common.load_workspace_cache(data_dir, workspace_id)
        if not cache.get("online"):
            _common.emit_json(_result([]))
            return

        cfg = _common.load_config(data_dir)
        state = _common.load_conv_state(data_dir, conv_id)
        messages: list[str] = []
        dirty = False

        # 1. Debounced Bug & Regression Recall nudge after a recorded tool failure.
        pending = state.get("pendingErrorNudge")
        if isinstance(pending, dict) and pending.get("signature"):
            sig = str(pending["signature"])
            nudged = list(state.get("nudgedErrorSignatures") or [])
            if sig not in nudged:
                nudged.append(sig)
                state["nudgedErrorSignatures"] = nudged[-20:]
                tool_name = str(pending.get("tool") or "tool")
                messages.append(
                    f"VectIQs Neocortex: '{tool_name}' failed. If this error recurs, check "
                    "`vectiqs_get_code_symbols` and `vectiqs_get_timeline` "
                    f"(event_type='bug_fix', conversation_id='{workspace_id}') before brute-forcing fixes."
                )
            state["pendingErrorNudge"] = None
            dirty = True

        # 2. Sparse turn-start reminder of cached critical rules (never spam every model call).
        if invocation_num == 0:
            turn_count = int(state.get("turnCount") or 0) + 1
            state["turnCount"] = turn_count
            last_rem = int(state.get("lastRuleReminderTurn") or -100)
            interval = int(cfg.get("reminderTurnInterval") or 10)
            rule_count = len(cache.get("guardRules") or [])
            if rule_count > 0 and (turn_count - last_rem) >= interval:
                guard_mode = _common.get_guard_mode(data_dir)
                messages.append(
                    f"VectIQs Neocortex reminder ({cache.get('edition', 'Engine')}): "
                    f"{rule_count} cached rule(s) active for '{workspace_id}' "
                    f"(guard mode: {guard_mode})."
                )
                state["lastRuleReminderTurn"] = turn_count
            dirty = True

        if dirty:
            _common.save_conv_state(data_dir, conv_id, state)

        _common.emit_json(_result(messages))
    except Exception as exc:
        _common.debug_log(f"pre_invocation failed open: {exc}")
        _common.emit_json(_result([]))


if __name__ == "__main__":
    main()
