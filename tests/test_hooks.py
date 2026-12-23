"""Pure-stdlib automated test suite for VectIQs Neocortex hooks & Settings MCP App."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def run_hook(
    script_name: str,
    payload: Any,
    data_dir: Path,
    extra_env: Optional[Dict[str, str]] = None,
) -> tuple[subprocess.CompletedProcess, float]:
    env = dict(os.environ)
    env["PLUGIN_DATA"] = str(data_dir)
    env.pop("NEOCORTEX_GUARD_MODE", None)
    env.pop("VECTIQS_API_URL", None)
    if extra_env:
        env.update(extra_env)

    raw_in = payload if isinstance(payload, str) else json.dumps(payload)
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script_name)],
        input=raw_in,
        text=True,
        capture_output=True,
        env=env,
        timeout=5,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return proc, elapsed_ms


class MockVectIQsHandler(BaseHTTPRequestHandler):
    config_payload: Dict[str, Any] = {}
    extract_status: int = 200
    extract_payload: Dict[str, Any] = {}
    extract_delay: float = 0.0

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, obj: Dict[str, Any]) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "ok", "api_version": "v1", "engine_status": "running"})
        elif self.path == "/api/v1/config":
            self._send_json(200, self.config_payload)
        else:
            self._send_json(404, {"detail": "not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or "0")
        if length:
            _ = self.rfile.read(length)
        if self.path == "/v1/memory/extract":
            if self.extract_delay:
                time.sleep(self.extract_delay)
            self._send_json(self.extract_status, self.extract_payload)
        else:
            self._send_json(404, {"detail": "not found"})


class NeocortexHooksTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        self.base_payload = {
            "conversationId": "conv-test-1",
            "workspacePaths": ["/tmp/demo-repo"],
            "cwd": "/tmp/demo-repo",
            "modelName": "test-model",
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _start_mock(
        self,
        config_payload: Dict[str, Any],
        extract_payload: Optional[Dict[str, Any]] = None,
        extract_status: int = 200,
    ) -> tuple[ThreadingHTTPServer, str]:
        class Handler(MockVectIQsHandler):
            pass

        Handler.config_payload = config_payload
        Handler.extract_status = extract_status
        Handler.extract_payload = extract_payload or {
            "specialized_memories": {
                "directive": (
                    "- (INSTRUCTION): Never edit files in `vendor/` directly.\n"
                    "- (INSTRUCTION): Never run `git push --force` on main.\n"
                ),
                "decision": "- Use HttpOnly cookies for auth tokens.\n",
            }
        }
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f"http://127.0.0.1:{port}"

    def test_session_start_offline_graceful(self) -> None:
        proc, ms = run_hook(
            "session_start.py",
            self.base_payload,
            self.data_dir,
            {"VECTIQS_API_URL": "http://127.0.0.1:1"},
        )
        self.assertEqual(proc.returncode, 0)
        self.assertLess(ms, 1000)
        out = json.loads(proc.stdout)
        self.assertEqual(set(out.keys()), {"injectSteps"})
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("offline", msg.lower())
        self.assertIn("demo-repo", msg)

    def test_session_start_edition_detection_and_cache(self) -> None:
        cases = [
            ("VectIQs Code", {"version_registry_memory_enabled": True}, "directive, entity"),
            (
                "VectIQs Omni",
                {"directive_memory_enabled": True, "entity_memory_enabled": True},
                "version_registry",
            ),
            (
                "Full Suite Bundle",
                {
                    "version_registry_memory_enabled": True,
                    "directive_memory_enabled": True,
                    "entity_memory_enabled": True,
                },
                "Active pillars: [1, 2, 3, 4, 5, 6, 7]",
            ),
        ]
        for expected_edition, cfg, expected_fragment in cases:
            with self.subTest(edition=expected_edition):
                server, url = self._start_mock(cfg)
                try:
                    proc, _ = run_hook(
                        "session_start.py",
                        self.base_payload,
                        self.data_dir,
                        {"VECTIQS_API_URL": url},
                    )
                    self.assertEqual(proc.returncode, 0)
                    out = json.loads(proc.stdout)
                    banner = out["injectSteps"][0]["systemMessage"]["systemMessage"]
                    self.assertIn(expected_edition, banner)
                    self.assertIn(expected_fragment, banner)
                finally:
                    server.shutdown()
                    server.server_close()

    def test_session_start_401_preserves_prior_cache(self) -> None:
        server_ok, url_ok = self._start_mock({"directive_memory_enabled": True})
        try:
            proc1, _ = run_hook(
                "session_start.py",
                self.base_payload,
                self.data_dir,
                {"VECTIQS_API_URL": url_ok},
            )
            self.assertEqual(proc1.returncode, 0)
        finally:
            server_ok.shutdown()
            server_ok.server_close()

        server_401, url_401 = self._start_mock(
            {"directive_memory_enabled": True}, extract_status=401
        )
        try:
            proc2, _ = run_hook(
                "session_start.py",
                self.base_payload,
                self.data_dir,
                {"VECTIQS_API_URL": url_401},
            )
            self.assertEqual(proc2.returncode, 0)
            banner = json.loads(proc2.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("Cached guard rules: 2", banner)
        finally:
            server_401.shutdown()
            server_401.server_close()

    def test_pre_tool_guard_ask_deny_turbo_and_latency(self) -> None:
        server, url = self._start_mock({"directive_memory_enabled": True})
        try:
            run_hook(
                "session_start.py",
                self.base_payload,
                self.data_dir,
                {"VECTIQS_API_URL": url},
            )
        finally:
            server.shutdown()
            server.server_close()

        edit_vendor = {
            **self.base_payload,
            "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/demo-repo/vendor/lib.py"}},
        }
        run_force = {
            **self.base_payload,
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin main"}},
        }
        benign_edit = {
            **self.base_payload,
            "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/demo-repo/src/app.py"}},
        }

        # Default mode: ask (emits force_ask to prompt even under Antigravity Turbo preset)
        proc, ms = run_hook("pre_tool_guard.py", edit_vendor, self.data_dir)
        self.assertEqual(proc.returncode, 0)
        self.assertLess(ms, 200)
        out = json.loads(proc.stdout)
        self.assertEqual(out["decision"], "force_ask")
        self.assertIn("vendor/", out["reason"])

        # Command match in deny mode via env
        proc_deny, _ = run_hook(
            "pre_tool_guard.py",
            run_force,
            self.data_dir,
            {"NEOCORTEX_GUARD_MODE": "deny"},
        )
        self.assertEqual(json.loads(proc_deny.stdout)["decision"], "deny")

        # Turbo mode proceeds straight through without asking or denying
        (self.data_dir / "config.json").write_text(
            json.dumps({"guardMode": "turbo"}), encoding="utf-8"
        )
        proc_turbo, _ = run_hook("pre_tool_guard.py", edit_vendor, self.data_dir)
        self.assertEqual(json.loads(proc_turbo.stdout), {"decision": "allow"})

        # Invalid mode falls back safely to ask (emits force_ask)
        (self.data_dir / "config.json").write_text(
            json.dumps({"guardMode": "nonsense"}), encoding="utf-8"
        )
        proc_invalid, _ = run_hook("pre_tool_guard.py", edit_vendor, self.data_dir)
        self.assertEqual(json.loads(proc_invalid.stdout)["decision"], "force_ask")

        # Benign edit allowed
        proc_ok, _ = run_hook("pre_tool_guard.py", benign_edit, self.data_dir)
        self.assertEqual(json.loads(proc_ok.stdout), {"decision": "allow"})

        # Custom pattern via config.json
        (self.data_dir / "config.json").write_text(
            json.dumps({"guardMode": "deny", "extraPathPatterns": ["frozen_schema/"]}),
            encoding="utf-8",
        )
        proc_custom, _ = run_hook(
            "pre_tool_guard.py",
            {
                **self.base_payload,
                "toolCall": {"name": "write_file", "args": {"Path": "/tmp/demo-repo/frozen_schema/a.sql"}},
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_custom.stdout)["decision"], "deny")

    def test_post_tool_pre_invocation_and_stop_loop_safety(self) -> None:
        server, url = self._start_mock({"directive_memory_enabled": True})
        try:
            run_hook(
                "session_start.py",
                self.base_payload,
                self.data_dir,
                {"VECTIQS_API_URL": url},
            )
        finally:
            server.shutdown()
            server.server_close()

        # Simulate 3 edits via PostToolUse (must return strictly {})
        for idx in range(3):
            proc, _ = run_hook(
                "post_tool_observe.py",
                {
                    **self.base_payload,
                    "toolCall": {
                        "name": "edit_file",
                        "args": {"Path": f"/tmp/demo-repo/src/f{idx}.py"},
                    },
                },
                self.data_dir,
            )
            self.assertEqual(json.loads(proc.stdout), {})

        # Simulate tool failure -> PreInvocation nudges once (strict schema keys)
        proc_err, _ = run_hook(
            "post_tool_observe.py",
            {
                **self.base_payload,
                "toolCall": {"name": "run_command", "args": {"CommandLine": "pytest"}},
                "error": "exit status 1",
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_err.stdout), {})

        proc_inv1, _ = run_hook(
            "pre_invocation.py", {**self.base_payload, "invocationNum": 0}, self.data_dir
        )
        out_inv1 = json.loads(proc_inv1.stdout)
        self.assertEqual(set(out_inv1.keys()), {"injectSteps", "terminationBehavior"})
        self.assertEqual(out_inv1["terminationBehavior"], "")
        self.assertGreaterEqual(len(out_inv1["injectSteps"]), 1)

        # Follow-up invocationNum=1 must not repeat reminders
        proc_inv2, _ = run_hook(
            "pre_invocation.py", {**self.base_payload, "invocationNum": 1}, self.data_dir
        )
        out_inv2 = json.loads(proc_inv2.stdout)
        self.assertEqual(out_inv2["injectSteps"], [])

        # Stop while continuationActive=true must stop (no loop)
        proc_stop_loop, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": True,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop_loop.stdout)["decision"], "stop")

        # Stop with error reason must stop
        proc_stop_err, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "ERROR",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop_err.stdout)["decision"], "stop")

        # Legitimate normal stop after 3 edits -> single continue nudge
        proc_stop1, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        out_stop1 = json.loads(proc_stop1.stdout)
        self.assertEqual(out_stop1["decision"], "continue")
        self.assertIn("3 edits", out_stop1["reason"])

        # Immediate second Stop must allow stop (debounced)
        proc_stop2, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop2.stdout)["decision"], "stop")

        # 9 more edits (12 total, delta=9 < 10) must NOT re-nudge yet
        for idx in range(3, 12):
            run_hook(
                "post_tool_observe.py",
                {
                    **self.base_payload,
                    "toolCall": {"name": "edit_file", "args": {"Path": f"/tmp/demo-repo/src/f{idx}.py"}},
                },
                self.data_dir,
            )
        proc_stop_quiet, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop_quiet.stdout)["decision"], "stop")

        # 10th extra edit (13 total, delta=10) re-nudges once cleanly
        run_hook(
            "post_tool_observe.py",
            {
                **self.base_payload,
                "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/demo-repo/src/f12.py"}},
            },
            self.data_dir,
        )
        proc_stop_renudge, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        out_renudge = json.loads(proc_stop_renudge.stdout)
        self.assertEqual(out_renudge["decision"], "continue")
        self.assertIn("13 edits", out_renudge["reason"])

        # Recording vectiqs_store_memory via call_mcp_tool clears checkpoint requirement
        run_hook(
            "post_tool_observe.py",
            {
                **self.base_payload,
                "toolCall": {
                    "name": "call_mcp_tool",
                    "args": {"ServerName": "vectiqs", "ToolName": "vectiqs_store_memory"},
                },
            },
            self.data_dir,
        )
        proc_stop3, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop3.stdout)["decision"], "stop")

    def test_malformed_stdin_and_corrupt_cache_fail_open(self) -> None:
        (self.data_dir / "cache").mkdir(parents=True, exist_ok=True)
        (self.data_dir / "config.json").write_text("{broken json", encoding="utf-8")

        expectations = {
            "session_start.py": lambda d: "injectSteps" in d,
            "pre_invocation.py": lambda d: set(d.keys()) == {"injectSteps", "terminationBehavior"},
            "pre_tool_guard.py": lambda d: d.get("decision") == "allow",
            "post_tool_observe.py": lambda d: d == {},
            "stop_check.py": lambda d: d.get("decision") == "stop",
        }
        for script, check in expectations.items():
            with self.subTest(script=script):
                proc, _ = run_hook(
                    script,
                    "{not valid json",
                    self.data_dir,
                    {"VECTIQS_API_URL": "http://127.0.0.1:1"},
                )
                self.assertEqual(proc.returncode, 0)
                parsed = json.loads(proc.stdout)
                self.assertTrue(check(parsed), f"{script} returned unexpected {parsed}")

    def test_settings_mcp_app_server_roundtrip(self) -> None:
        msgs: List[Dict[str, Any]] = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "resources/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "ui://neocortex-settings/app.html"}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/list", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "neocortex_app_save_config",
                    "arguments": {
                        "guardMode": "turbo",
                        "stopEditThreshold": 7,
                        "extraPathPatterns": ["vendor/"],
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "neocortex_open_settings", "arguments": {}},
            },
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "neocortex_app_clear_cache", "arguments": {}},
            },
        ]
        env = dict(os.environ)
        env["VECTIQS_API_URL"] = "http://127.0.0.1:1"
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "settings_app_server.py"),
                f"--data_dir={self.data_dir}",
            ],
            input="\n".join(json.dumps(m) for m in msgs) + "\n",
            text=True,
            capture_output=True,
            env=env,
            timeout=8,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        responses = {
            r["id"]: r for r in (json.loads(line) for line in proc.stdout.splitlines() if line.strip())
        }
        self.assertEqual(responses[1]["result"]["capabilities"]["resources"]["listChanged"], False)
        self.assertEqual(responses[2]["result"]["resources"][0]["mimeType"], "text/html;profile=mcp-app")
        self.assertIn("VectIQs Neocortex Settings", responses[3]["result"]["contents"][0]["text"])

        tools = {t["name"]: t for t in responses[4]["result"]["tools"]}
        self.assertEqual(
            tools["neocortex_open_settings"]["_meta"]["ui"]["resourceUri"],
            "ui://neocortex-settings/app.html",
        )
        self.assertEqual(
            tools["neocortex_app_save_config"]["_meta"]["ui"]["visibility"], ["app"]
        )

        saved_sc = responses[5]["result"]["structuredContent"]
        self.assertEqual(saved_sc["config"]["guardMode"], "turbo")
        self.assertEqual(saved_sc["config"]["stopEditThreshold"], 7)
        self.assertEqual(saved_sc["config"]["extraPathPatterns"], ["vendor/"])

        open_sc = responses[6]["result"]["structuredContent"]
        self.assertEqual(open_sc["effectiveGuardMode"], "turbo")
        self.assertIn("cleared", responses[7]["result"]["content"][0]["text"].lower())

        # Invalid guardMode returns explicit isError=True
        proc_bad = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "settings_app_server.py"),
                f"--data_dir={self.data_dir}",
            ],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "tools/call",
                    "params": {
                        "name": "neocortex_app_save_config",
                        "arguments": {"guardMode": "bogus"},
                    },
                }
            )
            + "\n",
            text=True,
            capture_output=True,
            env=env,
            timeout=5,
            check=False,
        )
        bad_res = json.loads(proc_bad.stdout)["result"]
        self.assertTrue(bad_res["isError"])
        self.assertIn("Invalid guardMode", bad_res["content"][0]["text"])

    def test_regression_edge_cases(self) -> None:
        sys.path.insert(0, str(SCRIPTS))
        import _common  # noqa: E402

        # 1. `inside`, absolute paths, header skipping, and `use` excluded from cmd rules
        rules = _common.compile_guard_rules(
            {
                "directive": (
                    "--- ACTIVE USER DIRECTIVES & PREFERENCES ---\n"
                    "- (INSTRUCTION): Never edit files inside vendor/ directly.\n"
                    "- (INSTRUCTION): Do not modify `/etc/hosts` manually.\n"
                    "- (INSTRUCTION): Never use `localStorage` for auth tokens.\n"
                    "- (INSTRUCTION): Never run `rm -rf /` in scripts.\n"
                )
            }
        )
        patterns = {(r["kind"], r["pattern"]) for r in rules}
        self.assertIn(("path", "vendor/"), patterns)
        self.assertIn(("path", "/etc/hosts"), patterns)
        self.assertIn(("command", "rm -rf /"), patterns)
        self.assertNotIn(("command", "localStorage"), patterns)

        # 2. Glob matching + `.env.example` safe exclusion + segment boundary + Windows slashes
        self.assertTrue(_common.match_pattern("/app/migrations/001.sql", "migrations/*.sql", kind="path"))
        self.assertTrue(_common.match_pattern("C:\\repo\\vendor\\lib.py", "vendor/", kind="path"))
        self.assertFalse(_common.match_pattern("/repo/myvendor/lib.py", "vendor/", kind="path"))
        self.assertTrue(_common.match_pattern("/app/.env", ".env", kind="path"))
        self.assertTrue(_common.match_pattern("/app/.env.local", ".env", kind="path"))
        self.assertFalse(_common.match_pattern("/app/.env.example", ".env", kind="path"))

        # 2b. file:// URL-decoded workspace basename + IPv6/port bounds
        self.assertEqual(
            _common.get_workspace_id({"workspacePaths": ["file:///Users/me/VectIQs%20Neocortex"]}),
            "VectIQs Neocortex",
        )
        old_host, old_port = os.environ.get("VECTIQS_HOST"), os.environ.get("VECTIQS_PORT")
        try:
            os.environ["VECTIQS_HOST"] = "::1"
            os.environ["VECTIQS_PORT"] = "99999"
            self.assertEqual(_common.get_engine_url(), "http://[::1]:8765")
        finally:
            if old_host is None:
                os.environ.pop("VECTIQS_HOST", None)
            else:
                os.environ["VECTIQS_HOST"] = old_host
            if old_port is None:
                os.environ.pop("VECTIQS_PORT", None)
            else:
                os.environ["VECTIQS_PORT"] = old_port

        # 3. Boolean rejected for int config fields & non-strings dropped from pattern lists
        cfg = _common.normalize_config(
            {
                "stopEditThreshold": True,
                "reminderTurnInterval": False,
                "extraPathPatterns": ["vendor/", None, 123, "  "],
            }
        )
        self.assertEqual(cfg["stopEditThreshold"], 3)
        self.assertEqual(cfg["reminderTurnInterval"], 10)
        self.assertEqual(cfg["extraPathPatterns"], ["vendor/"])

        # 4. Subsequent edit batch after vectiqs_store_memory re-arms Stop nudge
        server, url = self._start_mock({"directive_memory_enabled": True})
        try:
            run_hook(
                "session_start.py",
                self.base_payload,
                self.data_dir,
                {"VECTIQS_API_URL": url},
            )
        finally:
            server.shutdown()
            server.server_close()

        run_hook(
            "post_tool_observe.py",
            {
                **self.base_payload,
                "toolCall": {
                    "name": "call_mcp_tool",
                    "args": {
                        "ServerName": "vectiqs-neocortex",
                        "ToolName": "vectiqs-neocortex_vectiqs_store_memory",
                    },
                },
            },
            self.data_dir,
        )
        for idx in range(3):
            run_hook(
                "post_tool_observe.py",
                {
                    **self.base_payload,
                    "toolCall": {
                        "name": "edit_file",
                        "args": {"Path": f"/tmp/demo-repo/src/batch2_{idx}.py"},
                    },
                },
                self.data_dir,
            )
        proc_stop, _ = run_hook(
            "stop_check.py",
            {
                **self.base_payload,
                "continuationActive": False,
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
            },
            self.data_dir,
        )
        self.assertEqual(json.loads(proc_stop.stdout)["decision"], "continue")

        # 5. Settings app rejects malformed types cleanly instead of wiping saved lists
        proc_bad_types = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "settings_app_server.py"),
                f"--data_dir={self.data_dir}",
            ],
            input=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 100,
                    "method": "tools/call",
                    "params": {
                        "name": "neocortex_app_save_config",
                        "arguments": {"extraPathPatterns": "vendor/"},
                    },
                }
            )
            + "\n"
            + json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 101,
                    "method": "tools/call",
                    "params": {
                        "name": "neocortex_app_save_config",
                        "arguments": {"stopEditThreshold": True},
                    },
                }
            )
            + "\n",
            text=True,
            capture_output=True,
            env={"PATH": os.environ.get("PATH", ""), "VECTIQS_API_URL": "http://127.0.0.1:1"},
            timeout=5,
            check=False,
        )
        res_lines = [json.loads(l) for l in proc_bad_types.stdout.splitlines() if l.strip()]
        self.assertTrue(res_lines[0]["result"]["isError"])
        self.assertTrue(res_lines[1]["result"]["isError"])

        # 6. Turn 1 immediately after SessionStart must NOT emit redundant rule reminder
        proc_t1, _ = run_hook(
            "pre_invocation.py", {**self.base_payload, "invocationNum": 0}, self.data_dir
        )
        self.assertEqual(json.loads(proc_t1.stdout)["injectSteps"], [])


if __name__ == "__main__":
    unittest.main()
