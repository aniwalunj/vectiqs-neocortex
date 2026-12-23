#!/usr/bin/env python3
"""PostToolUse hook: tracks edits, vectiqs_store_memory calls, and tool failures."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402


def _is_store_memory_call(tool_name: str, args: dict) -> bool:
    if tool_name.endswith("vectiqs_store_memory"):
        return True
    if tool_name == "call_mcp_tool":
        mcp_tool = str(args.get("ToolName") or "")
        return mcp_tool.endswith("vectiqs_store_memory")
    return False


def main() -> None:
    try:
        payload = _common.read_stdin_json()
        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            _common.emit_json({})
            return

        data_dir = _common.get_plugin_data_dir()
        workspace_id = _common.get_workspace_id(payload)
        conv_id = str(payload.get("conversationId") or workspace_id)
        tool_name = str(tool_call.get("name") or "")
        args = tool_call.get("args") if isinstance(tool_call.get("args"), dict) else {}
        error_text = str(payload.get("error") or "").strip()

        state = _common.load_conv_state(data_dir, conv_id)
        dirty = False

        if _is_store_memory_call(tool_name, args) and not error_text:
            state["memoryStored"] = True
            state["editCount"] = 0
            state["editedFiles"] = []
            state["stopNudged"] = False
            state["lastNudgedEditCount"] = 0
            dirty = True
        elif tool_name in ("edit_file", "write_file") and not error_text:
            state["memoryStored"] = False
            state["editCount"] = int(state.get("editCount") or 0) + 1
            file_path = str(args.get("Path") or args.get("TargetFile") or "").strip()
            if file_path:
                base = Path(file_path).name
                files = list(state.get("editedFiles") or [])
                if base and base not in files:
                    files.append(base)
                    state["editedFiles"] = files[-20:]
            dirty = True

        if error_text:
            sig = hashlib.sha256(f"{tool_name}:{error_text[:120]}".encode("utf-8")).hexdigest()[:10]
            state["pendingErrorNudge"] = {
                "tool": tool_name,
                "signature": sig,
                "errorPreview": error_text[:160],
            }
            dirty = True

        if dirty:
            _common.save_conv_state(data_dir, conv_id, state)

        _common.emit_json({})
    except Exception as exc:
        _common.debug_log(f"post_tool_observe failed open: {exc}")
        _common.emit_json({})


if __name__ == "__main__":
    main()
