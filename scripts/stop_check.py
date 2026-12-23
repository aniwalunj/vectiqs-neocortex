#!/usr/bin/env python3
"""Stop hook: loop-safe flight-recorder reminder after significant un-checkpointed edits."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402


def main() -> None:
    try:
        payload = _common.read_stdin_json()

        # Hard anti-loop and non-normal termination guards.
        if payload.get("continuationActive") is True:
            _common.emit_json({"decision": "stop"})
            return
        if payload.get("terminationReason") != "NO_TOOL_CALL":
            _common.emit_json({"decision": "stop"})
            return
        if payload.get("fullyIdle") is not True:
            _common.emit_json({"decision": "stop"})
            return

        data_dir = _common.get_plugin_data_dir()
        workspace_id = _common.get_workspace_id(payload)
        conv_id = str(payload.get("conversationId") or workspace_id)

        cache = _common.load_workspace_cache(data_dir, workspace_id)
        if not cache.get("online"):
            _common.emit_json({"decision": "stop"})
            return

        cfg = _common.load_config(data_dir)
        threshold = int(cfg.get("stopEditThreshold") or 3)
        state = _common.load_conv_state(data_dir, conv_id)

        edit_count = int(state.get("editCount") or 0)
        memory_stored = bool(state.get("memoryStored"))
        raw_last_nudged = state.get("lastNudgedEditCount")
        if raw_last_nudged is None:
            last_nudged = edit_count if state.get("stopNudged") else 0
        else:
            last_nudged = max(0, int(raw_last_nudged or 0))
            if last_nudged == 0 and state.get("stopNudged") and edit_count >= threshold:
                last_nudged = edit_count

        renudge_every = max(threshold, 10)
        delta = edit_count - last_nudged
        should_nudge = (
            not memory_stored
            and (
                (last_nudged == 0 and edit_count >= threshold)
                or (last_nudged > 0 and delta >= renudge_every)
            )
        )

        if should_nudge:
            state["stopNudged"] = True
            state["lastNudgedEditCount"] = edit_count
            _common.save_conv_state(data_dir, conv_id, state)
            files_preview = ", ".join(state.get("editedFiles") or [])
            files_note = f" ({files_preview})" if files_preview else ""
            _common.emit_json(
                {
                    "decision": "continue",
                    "reason": (
                        f"VectIQs Neocortex Flight Recorder: You made {edit_count} edits"
                        f"{files_note} in workspace '{workspace_id}' without storing a memory. "
                        "If this work produced a verified milestone, ADR, bug fix, or spec change, "
                        "call `vectiqs_store_memory` once with structured fast-path fields; "
                        "if the edits were trivial, simply conclude."
                    ),
                }
            )
            return

        _common.emit_json({"decision": "stop"})
    except Exception as exc:
        _common.debug_log(f"stop_check failed open: {exc}")
        _common.emit_json({"decision": "stop"})


if __name__ == "__main__":
    main()
