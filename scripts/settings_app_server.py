#!/usr/bin/env python3
"""
VectIQs Neocortex Settings MCP App Server (Pure Python 3 Stdlib).
Exposes a ui:// settings panel (side pane + sidebar) to inspect engine status
and configure guard mode (ask | deny | turbo), thresholds, custom patterns, and cache.
Zero VectIQs engine source code is imported or modified.
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common  # noqa: E402

APP_URI = "ui://neocortex-settings/app.html"
SERVER_VERSION = "0.2.0"

MCP_RESOURCES: List[Dict[str, Any]] = [
    {
        "uri": APP_URI,
        "name": "VectIQs Neocortex Settings",
        "description": "Interactive settings panel for VectIQs Neocortex guard mode, hooks, and cached status.",
        "mimeType": "text/html;profile=mcp-app",
        "_meta": {
            "ui": {
                "prefersBorder": False,
            }
        },
    }
]

MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "neocortex_open_settings",
        "title": "Neocortex Settings",
        "description": (
            "Opens the interactive VectIQs Neocortex Settings panel to inspect live engine "
            "status, active edition/pillars, and configure PreToolUse guard mode (ask / deny / turbo), "
            "Stop edit threshold, custom patterns, and local cache."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
        "_meta": {
            "ui": {
                "resourceUri": APP_URI,
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "Neocortex Settings"},
                    {"type": "global", "title": "Neocortex Settings"},
                ]
            },
        },
    },
    {
        "name": "neocortex_app_get_state",
        "description": "App-only: returns current Neocortex config, live engine status, and cache summary.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
        "_meta": {
            "ui": {
                "visibility": ["app"],
            }
        },
    },
    {
        "name": "neocortex_app_save_config",
        "description": "App-only: validates and saves Neocortex config to $PLUGIN_DATA/config.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "guardMode": {
                    "type": "string",
                    "enum": list(_common.VALID_GUARD_MODES),
                },
                "stopEditThreshold": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50,
                },
                "reminderTurnInterval": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 100,
                },
                "extraPathPatterns": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "extraCommandPatterns": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
        "_meta": {
            "ui": {
                "visibility": ["app"],
            }
        },
    },
    {
        "name": "neocortex_app_clear_cache",
        "description": "App-only: clears cached workspace guard rules and conversation state files.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
        "_meta": {
            "ui": {
                "visibility": ["app"],
            }
        },
    },
]


class NeocortexSettingsAppServer:
    """Minimal stdio JSON-RPC 2.0 MCP server with SEP-1865 MCP App UI resource."""

    def __init__(self, data_dir: Optional[str] = None, html_path: Optional[str] = None):
        self.data_dir = _common.get_plugin_data_dir(data_dir)
        self.html_path = self._resolve_html_path(html_path)
        self.running = False

    def _resolve_html_path(self, explicit_html: Optional[str]) -> Path:
        env_html = os.environ.get("NEOCORTEX_SETTINGS_HTML")
        if explicit_html and str(explicit_html).strip():
            return Path(explicit_html).expanduser()
        if env_html and env_html.strip():
            return Path(env_html).expanduser()
        return Path(__file__).resolve().parent.parent / "ui" / "settings.html"

    def _read_app_html(self) -> str:
        if self.html_path.is_file():
            return self.html_path.read_text(encoding="utf-8")
        return (
            "<!doctype html><html><body style='font-family:system-ui;padding:16px'>"
            "<h3>VectIQs Neocortex Settings</h3>"
            f"<p>Missing UI asset at <code>{html_lib.escape(str(self.html_path))}</code>.</p>"
            "</body></html>"
        )

    def _build_state(self) -> Dict[str, Any]:
        cfg = _common.load_config(self.data_dir)
        env_override = (os.environ.get("NEOCORTEX_GUARD_MODE") or "").strip().lower()
        effective_mode = (
            env_override if env_override in _common.VALID_GUARD_MODES else cfg["guardMode"]
        )
        engine = _common.probe_engine_status(timeout=0.4)

        workspaces: List[Dict[str, Any]] = []
        cache_dir = self.data_dir / "cache"
        if cache_dir.is_dir():
            for fp in sorted(cache_dir.glob("*.json")):
                entry = _common.read_json_file(fp, {})
                workspaces.append(
                    {
                        "workspaceId": entry.get("workspaceId") or fp.stem,
                        "online": bool(entry.get("online")),
                        "edition": entry.get("edition") or "Unknown",
                        "ruleCount": len(entry.get("guardRules") or []),
                        "checkedAt": entry.get("checkedAt"),
                    }
                )

        state_count = 0
        state_dir = self.data_dir / "state"
        if state_dir.is_dir():
            state_count = sum(1 for _ in state_dir.glob("*.json"))

        return {
            "config": cfg,
            "effectiveGuardMode": effective_mode,
            "guardModeEnvOverride": (
                env_override if env_override in _common.VALID_GUARD_MODES else None
            ),
            "engine": engine,
            "cache": {
                "dataDir": str(self.data_dir),
                "workspaces": workspaces,
                "sessionStateFiles": state_count,
            },
            "version": SERVER_VERSION,
        }

    def _clear_cache(self) -> int:
        removed = 0
        for sub in ("cache", "state"):
            folder = self.data_dir / sub
            if not folder.is_dir():
                continue
            for fp in folder.glob("*.json"):
                try:
                    fp.unlink()
                    removed += 1
                except OSError as exc:
                    _common.debug_log(f"Failed to unlink {fp}: {exc}")
        return removed

    def _send(self, obj: Dict[str, Any]) -> None:
        try:
            sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        except (BrokenPipeError, IOError) as exc:
            _common.debug_log(f"Stdout closed by client: {exc}")
            self.running = False

    def _send_error(self, req_id: Any, code: int, message: str) -> None:
        self._send(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": code, "message": message},
            }
        )

    def _handle_tool_call(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name == "neocortex_open_settings":
            state = self._build_state()
            eng = state["engine"]
            eng_label = (
                f"Online ({eng['edition']})"
                if eng.get("online")
                else f"Offline ({eng.get('baseUrl')})"
            )
            summary = (
                f"VectIQs Neocortex Settings opened. Engine: {eng_label} | "
                f"Guard mode: {state['effectiveGuardMode']} | "
                f"Stop edit threshold: {state['config']['stopEditThreshold']} | "
                f"Cached workspaces: {len(state['cache']['workspaces'])}."
            )
            return {
                "content": [{"type": "text", "text": summary}],
                "structuredContent": state,
                "isError": False,
            }

        if tool_name == "neocortex_app_get_state":
            state = self._build_state()
            return {
                "content": [{"type": "text", "text": "Loaded Neocortex settings state."}],
                "structuredContent": state,
                "isError": False,
            }

        if tool_name == "neocortex_app_save_config":
            allowed_keys = {
                "guardMode",
                "stopEditThreshold",
                "reminderTurnInterval",
                "extraPathPatterns",
                "extraCommandPatterns",
            }
            updates = {k: v for k, v in args.items() if k in allowed_keys}
            if "guardMode" in updates:
                req_mode = str(updates["guardMode"] or "").strip().lower()
                if req_mode not in _common.VALID_GUARD_MODES:
                    return {
                        "content": [
                            {
                                "type": "text",
                                "text": (
                                    f"Invalid guardMode '{updates['guardMode']}'. "
                                    f"Expected one of: {', '.join(_common.VALID_GUARD_MODES)}."
                                ),
                            }
                        ],
                        "isError": True,
                    }
            for int_key in ("stopEditThreshold", "reminderTurnInterval"):
                if int_key in updates:
                    val = updates[int_key]
                    if isinstance(val, bool) or not isinstance(val, int):
                        return {
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"Invalid {int_key}: expected an integer.",
                                }
                            ],
                            "isError": True,
                        }
            for list_key in ("extraPathPatterns", "extraCommandPatterns"):
                if list_key in updates:
                    val = updates[list_key]
                    if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                        return {
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"Invalid {list_key}: expected an array of strings.",
                                }
                            ],
                            "isError": True,
                        }
            saved = _common.save_config(self.data_dir, updates)
            state = self._build_state()
            state["config"] = saved
            return {
                "content": [
                    {
                        "type": "text",
                        "text": f"Saved Neocortex config (guardMode={saved['guardMode']}).",
                    }
                ],
                "structuredContent": state,
                "isError": False,
            }

        if tool_name == "neocortex_app_clear_cache":
            removed = self._clear_cache()
            state = self._build_state()
            state["lastAction"] = f"Cleared {removed} cached file(s)."
            return {
                "content": [{"type": "text", "text": state["lastAction"]}],
                "structuredContent": state,
                "isError": False,
            }

        return {
            "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}],
            "isError": True,
        }

    def handle_message(self, msg: Dict[str, Any]) -> None:
        if not isinstance(msg, dict):
            self._send_error(None, -32600, "Invalid Request: expected JSON object")
            return

        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

        # Notifications carry no id.
        if req_id is None:
            return

        if method == "initialize":
            self._send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "tools": {"listChanged": False},
                            "resources": {"listChanged": False},
                        },
                        "serverInfo": {
                            "name": "neocortex-settings",
                            "version": SERVER_VERSION,
                        },
                    },
                }
            )
        elif method == "ping":
            self._send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            self._send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}})
        elif method == "resources/list":
            self._send(
                {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}
            )
        elif method == "resources/read":
            uri = params.get("uri")
            if uri != APP_URI:
                self._send_error(req_id, -32002, f"Resource not found: {uri}")
                return
            html = self._read_app_html()
            self._send(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {
                                "uri": APP_URI,
                                "mimeType": "text/html;profile=mcp-app",
                                "text": html,
                                "_meta": {
                                    "ui": {
                                        "prefersBorder": False,
                                    }
                                },
                            }
                        ]
                    },
                }
            )
        elif method == "tools/call":
            tool_name = params.get("name")
            if not tool_name:
                self._send_error(req_id, -32602, "Invalid params: missing 'name'")
                return
            args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
            result = self._handle_tool_call(str(tool_name), args)
            self._send({"jsonrpc": "2.0", "id": req_id, "result": result})
        else:
            self._send_error(req_id, -32601, f"Method not found: {method}")

    def run_stdio(self) -> None:
        self.running = True
        try:
            while self.running:
                try:
                    line = sys.stdin.readline()
                except UnicodeDecodeError as exc:
                    _common.debug_log(f"Stdin decode error: {exc}")
                    self._send_error(None, -32700, f"Parse error: {exc}")
                    continue
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError as exc:
                    self._send_error(None, -32700, f"Parse error: {exc}")
                    continue
                try:
                    self.handle_message(msg)
                except Exception as exc:
                    _common.debug_log(f"Unhandled error: {exc}")
                    self._send_error(msg.get("id"), -32603, f"Internal error: {exc}")
        finally:
            self.running = False


def main() -> None:
    parser = argparse.ArgumentParser(description="VectIQs Neocortex Settings MCP App Server")
    parser.add_argument("--data_dir", default=None, help="Persistent PLUGIN_DATA directory")
    parser.add_argument("--html", default=None, help="Override path to settings.html")
    args = parser.parse_args()
    server = NeocortexSettingsAppServer(data_dir=args.data_dir, html_path=args.html)
    server.run_stdio()


if __name__ == "__main__":
    main()
