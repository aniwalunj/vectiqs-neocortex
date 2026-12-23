"""Automated cross-edition QA matrix (Code, Omni, Bundle, Offline + degraded states)."""

from __future__ import annotations

import json
import os
import shutil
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
sys.path.insert(0, str(SCRIPTS))
import _common  # noqa: E402


def run_hook(
    script_name: str,
    payload: Dict[str, Any],
    data_dir: Path,
    extra_env: Optional[Dict[str, str]] = None,
) -> tuple[subprocess.CompletedProcess, float]:
    env = dict(os.environ)
    env["PLUGIN_DATA"] = str(data_dir)
    env.pop("NEOCORTEX_GUARD_MODE", None)
    env.pop("VECTIQS_API_URL", None)
    if extra_env:
        env.update(extra_env)

    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script_name)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        timeout=6,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return proc, elapsed_ms


class MatrixMockServer:
    """Thread-safe configurable mock VectIQs HTTP server with request counting."""

    def __init__(
        self,
        config_payload: Dict[str, Any],
        extract_payload: Optional[Dict[str, Any]] = None,
        extract_status: int = 200,
        extract_delay: float = 0.0,
    ) -> None:
        self.config_payload = config_payload
        self.extract_payload = extract_payload or {}
        self.extract_status = extract_status
        self.extract_delay = extract_delay
        self.requests: List[str] = []
        self._lock = threading.Lock()

        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _record(self) -> None:
                with parent._lock:
                    parent.requests.append(f"{self.command} {self.path}")

            def _send(self, code: int, body: Dict[str, Any]) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                self._record()
                if self.path == "/health":
                    self._send(200, {"status": "ok", "api_version": "v1", "engine_status": "running"})
                elif self.path == "/api/v1/config":
                    self._send(200, parent.config_payload)
                else:
                    self._send(404, {"detail": "not found"})

            def do_POST(self) -> None:
                self._record()
                length = int(self.headers.get("Content-Length") or "0")
                if length:
                    _ = self.rfile.read(length)
                if self.path == "/v1/memory/extract":
                    if parent.extract_delay > 0:
                        time.sleep(parent.extract_delay)
                    self._send(parent.extract_status, parent.extract_payload)
                else:
                    self._send(404, {"detail": "not found"})

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "MatrixMockServer":
        self._thread.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self._server.shutdown()
        self._server.server_close()

    def request_count(self) -> int:
        with self._lock:
            return len(self.requests)


def query_settings_status(data_dir: Path, api_url: str) -> Dict[str, Any]:
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "neocortex_open_settings", "arguments": {}}},
    ]
    env = dict(os.environ)
    env["VECTIQS_API_URL"] = api_url
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "settings_app_server.py"), f"--data_dir={data_dir}"],
        input="\n".join(json.dumps(m) for m in msgs) + "\n",
        text=True,
        capture_output=True,
        env=env,
        timeout=6,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    res = {r["id"]: r for r in (json.loads(line) for line in proc.stdout.splitlines() if line.strip())}
    return res[2]["result"]["structuredContent"]


class CrossEditionQAMatrixTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        self.payload = {
            "conversationId": "conv-qa-1",
            "workspacePaths": ["/tmp/qa-repo"],
            "cwd": "/tmp/qa-repo",
            "modelName": "qa-model",
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_matrix_code_omni_bundle_and_core_editions(self) -> None:
        matrix = [
            (
                "code",
                "VectIQs Code",
                {"version_registry_memory_enabled": True},
                [1, 2, 3, 4, 7],
                ["directive", "entity"],
                {"decision": "- Never modify `migrations/applied/` directly.\n"},
                {"toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/migrations/applied/001.sql"}}},
            ),
            (
                "omni",
                "VectIQs Omni",
                {"directive_memory_enabled": True, "entity_memory_enabled": True},
                [1, 2, 4, 5, 6, 7],
                ["version_registry"],
                {
                    "directive": (
                        "- (INSTRUCTION): Never edit files inside `vendor/` directly.\n"
                        "- (INSTRUCTION): Do not modify `.env` files.\n"
                    )
                },
                {"toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/vendor/sdk.py"}}},
            ),
            (
                "bundle",
                "Full Suite Bundle",
                {
                    "version_registry_memory_enabled": True,
                    "directive_memory_enabled": True,
                    "entity_memory_enabled": True,
                },
                [1, 2, 3, 4, 5, 6, 7],
                [],
                {
                    "directive": "- (INSTRUCTION): Never run `rm -rf /tmp/prod` in scripts.\n",
                    "decision": "- Never touch `frozen/` files.\n",
                },
                {"toolCall": {"name": "run_command", "args": {"CommandLine": "rm -rf /tmp/prod"}}},
            ),
            (
                "core",
                "VectIQs Engine",
                {},
                [1, 2, 4, 7],
                ["version_registry", "directive", "entity"],
                {},
                None,
            ),
        ]

        for edition_id, edition_name, cfg, expected_pillars, expected_skipped, spec_mems, trigger_call in matrix:
            with self.subTest(edition=edition_id):
                sub_dir = self.data_dir / edition_id
                sub_dir.mkdir(parents=True, exist_ok=True)
                with MatrixMockServer(cfg, {"specialized_memories": spec_mems}) as srv:
                    proc, _ = run_hook(
                        "session_start.py",
                        self.payload,
                        sub_dir,
                        {"VECTIQS_API_URL": srv.url},
                    )
                    self.assertEqual(proc.returncode, 0)
                    banner = json.loads(proc.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
                    self.assertIn(edition_name, banner)
                    self.assertIn(f"Active pillars: {expected_pillars}", banner)
                    if not expected_skipped:
                        self.assertNotIn("Skip:", banner)
                    else:
                        self.assertIn(", ".join(expected_skipped), banner)

                    cache = _common.load_workspace_cache(sub_dir, "qa-repo")
                    self.assertEqual(cache["editionId"], edition_id)
                    self.assertEqual(cache["activePillars"], expected_pillars)
                    self.assertEqual(cache["skippedLayers"], expected_skipped)
                    if edition_id == "bundle":
                        self.assertEqual(len(cache["activeLayers"]), 8)

                    # Settings server reports matching edition
                    settings = query_settings_status(sub_dir, srv.url)
                    self.assertEqual(settings["engine"]["editionId"], edition_id)
                    self.assertEqual(settings["engine"]["activePillars"], expected_pillars)

                    # Hot-path hooks make ZERO HTTP calls
                    before = srv.request_count()
                    if trigger_call is not None:
                        guard_payload = {**self.payload, **trigger_call}
                        p_ask, _ = run_hook("pre_tool_guard.py", guard_payload, sub_dir)
                        self.assertEqual(json.loads(p_ask.stdout)["decision"], "force_ask")
                        p_deny, _ = run_hook("pre_tool_guard.py", guard_payload, sub_dir, {"NEOCORTEX_GUARD_MODE": "deny"})
                        self.assertEqual(json.loads(p_deny.stdout)["decision"], "deny")
                        p_turbo, _ = run_hook("pre_tool_guard.py", guard_payload, sub_dir, {"NEOCORTEX_GUARD_MODE": "turbo"})
                        self.assertEqual(json.loads(p_turbo.stdout)["decision"], "allow")

                    if edition_id == "omni":
                        env_real = {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/.env"}}}
                        env_ex = {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/.env.example"}}}
                        self.assertEqual(json.loads(run_hook("pre_tool_guard.py", env_real, sub_dir)[0].stdout)["decision"], "force_ask")
                        self.assertEqual(json.loads(run_hook("pre_tool_guard.py", env_ex, sub_dir)[0].stdout)["decision"], "allow")

                    p_inv, _ = run_hook("pre_invocation.py", {**self.payload, "invocationNum": 0}, sub_dir)
                    self.assertEqual(p_inv.returncode, 0)
                    p_post, _ = run_hook(
                        "post_tool_observe.py",
                        {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/a.py"}}},
                        sub_dir,
                    )
                    self.assertEqual(json.loads(p_post.stdout), {})
                    p_stop, _ = run_hook(
                        "stop_check.py",
                        {**self.payload, "continuationActive": False, "terminationReason": "NO_TOOL_CALL", "fullyIdle": True},
                        sub_dir,
                    )
                    self.assertEqual(json.loads(p_stop.stdout)["decision"], "stop")

                    self.assertEqual(srv.request_count(), before, "Cached hot-path hooks must issue 0 HTTP calls")

    def test_matrix_offline_all_hooks_fail_open(self) -> None:
        env = {"VECTIQS_API_URL": "http://127.0.0.1:1"}
        p_start, ms = run_hook("session_start.py", self.payload, self.data_dir, env)
        self.assertEqual(p_start.returncode, 0)
        self.assertLess(ms, 1000)
        msg = json.loads(p_start.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("offline", msg.lower())
        self.assertIn("python run.py", msg)
        self.assertIn("https://vectiqs.com", msg)

        p_inv, _ = run_hook("pre_invocation.py", {**self.payload, "invocationNum": 0}, self.data_dir, env)
        self.assertEqual(json.loads(p_inv.stdout), {"injectSteps": [], "terminationBehavior": ""})

        p_guard, _ = run_hook(
            "pre_tool_guard.py",
            {**self.payload, "toolCall": {"name": "run_command", "args": {"CommandLine": "echo ok"}}},
            self.data_dir,
            env,
        )
        self.assertEqual(json.loads(p_guard.stdout), {"decision": "allow"})

        p_post, _ = run_hook(
            "post_tool_observe.py",
            {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/x.py"}}},
            self.data_dir,
            env,
        )
        self.assertEqual(json.loads(p_post.stdout), {})

        p_stop, _ = run_hook(
            "stop_check.py",
            {**self.payload, "continuationActive": False, "terminationReason": "NO_TOOL_CALL", "fullyIdle": True},
            self.data_dir,
            env,
        )
        self.assertEqual(json.loads(p_stop.stdout), {"decision": "stop"})

    def test_degraded_401_500_and_timeout_preserve_cache(self) -> None:
        mems = {"specialized_memories": {"directive": "- (INSTRUCTION): Never edit `vendor/` directly.\n"}}
        with MatrixMockServer({"directive_memory_enabled": True}, mems) as ok_srv:
            run_hook("session_start.py", self.payload, self.data_dir, {"VECTIQS_API_URL": ok_srv.url})

        for label, status, delay in [("http_401", 401, 0.0), ("http_500", 500, 0.0), ("timeout", 200, 1.8)]:
            with self.subTest(degraded=label):
                with MatrixMockServer({"directive_memory_enabled": True}, {}, extract_status=status, extract_delay=delay) as bad_srv:
                    proc, ms = run_hook("session_start.py", self.payload, self.data_dir, {"VECTIQS_API_URL": bad_srv.url})
                    self.assertEqual(proc.returncode, 0)
                    self.assertLess(ms, 3000)
                    banner = json.loads(proc.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
                    self.assertIn("Cached guard rules: 1", banner)

    def test_guard_mode_env_override_and_invalid_fallback(self) -> None:
        mems = {"specialized_memories": {"directive": "- (INSTRUCTION): Never edit `vendor/` directly.\n"}}
        with MatrixMockServer({"directive_memory_enabled": True}, mems) as srv:
            run_hook("session_start.py", self.payload, self.data_dir, {"VECTIQS_API_URL": srv.url})

        (self.data_dir / "config.json").write_text(json.dumps({"guardMode": "turbo"}), encoding="utf-8")
        vendor_edit = {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/vendor/a.py"}}}

        # Valid env overrides config.json
        p1, _ = run_hook("pre_tool_guard.py", vendor_edit, self.data_dir, {"NEOCORTEX_GUARD_MODE": "deny"})
        self.assertEqual(json.loads(p1.stdout)["decision"], "deny")

        # Invalid env falls back to config.json (turbo -> allow)
        p2, _ = run_hook("pre_tool_guard.py", vendor_edit, self.data_dir, {"NEOCORTEX_GUARD_MODE": "invalid_mode"})
        self.assertEqual(json.loads(p2.stdout)["decision"], "allow")

    def test_multi_workspace_cache_isolation(self) -> None:
        payload_a = {**self.payload, "conversationId": "conv-a", "workspacePaths": ["/tmp/repo-a"], "cwd": "/tmp/repo-a"}
        payload_b = {**self.payload, "conversationId": "conv-b", "workspacePaths": ["/tmp/repo-b"], "cwd": "/tmp/repo-b"}

        with MatrixMockServer(
            {"directive_memory_enabled": True},
            {"specialized_memories": {"directive": "- (INSTRUCTION): Never edit `secret_a/` directly.\n"}},
        ) as srv_a:
            run_hook("session_start.py", payload_a, self.data_dir, {"VECTIQS_API_URL": srv_a.url})

        with MatrixMockServer({"version_registry_memory_enabled": True}, {"specialized_memories": {}}) as srv_b:
            run_hook("session_start.py", payload_b, self.data_dir, {"VECTIQS_API_URL": srv_b.url})

        edit_secret_a_in_a = {**payload_a, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/repo-a/secret_a/x.py"}}}
        edit_secret_a_in_b = {**payload_b, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/repo-b/secret_a/x.py"}}}

        self.assertEqual(json.loads(run_hook("pre_tool_guard.py", edit_secret_a_in_a, self.data_dir)[0].stdout)["decision"], "force_ask")
        self.assertEqual(json.loads(run_hook("pre_tool_guard.py", edit_secret_a_in_b, self.data_dir)[0].stdout)["decision"], "allow")

    def test_sidecar_json_and_main_mjs_edition_parity(self) -> None:
        sidecar_cfg = json.loads((ROOT / "sidecars" / "neocortex-settings" / "sidecar.json").read_text(encoding="utf-8"))
        self.assertEqual(sidecar_cfg["command"], "node")
        self.assertEqual(sidecar_cfg["has_web_ui"], True)
        self.assertEqual(sidecar_cfg["ui_config"]["views"][0]["entrypoint"], "SIDECAR_UI_ENTRYPOINT_AUX_PANE")

        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node not installed")

        main_mjs = ROOT / "sidecars" / "neocortex-settings" / "main.mjs"
        chk = subprocess.run([node_bin, "--check", str(main_mjs)], capture_output=True, text=True, check=False)
        self.assertEqual(chk.returncode, 0, msg=chk.stderr)

        # Extract detectEditionFromConfig from main.mjs and verify parity with _common.py
        src = main_mjs.read_text(encoding="utf-8")
        start = src.index("function detectEditionFromConfig(cfg)")
        end = src.index("async function probeEngine()")
        snippet = src[start:end]
        js_driver = (
            "const CORE_LAYERS = ['decision','code','timeline','documentation','conversation_stream'];\n"
            + snippet
            + "\nconst cases = JSON.parse(process.argv[1]);\n"
            + "console.log(JSON.stringify(cases.map(c => detectEditionFromConfig(c))));\n"
        )
        cases = [
            None,
            {},
            {"version_registry_memory_enabled": True},
            {"directive_memory_enabled": True},
            {"entity_memory_enabled": True},
            {"directive_memory_enabled": True, "entity_memory_enabled": True},
            {
                "version_registry_memory_enabled": True,
                "directive_memory_enabled": True,
                "entity_memory_enabled": True,
            },
        ]
        res = subprocess.run(
            [node_bin, "-e", js_driver, json.dumps(cases)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        js_outputs = json.loads(res.stdout)
        py_outputs = [_common.detect_edition_from_config(c) for c in cases]
        self.assertEqual(js_outputs, py_outputs)

    def test_corrupted_guard_rules_type_fails_open(self) -> None:
        # Simulate corrupted cache where guardRules is a dict or string instead of list
        for bad_val in ({"a": 1}, "corrupted", 123, [None, "bad", {"kind": "path", "pattern": "vendor/"}]):
            with self.subTest(bad_val=bad_val):
                _common.save_workspace_cache(
                    self.data_dir,
                    "qa-repo",
                    {"workspaceId": "qa-repo", "online": True, "guardRules": bad_val},
                )
                p_guard, _ = run_hook(
                    "pre_tool_guard.py",
                    {**self.payload, "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/qa-repo/src/app.py"}}},
                    self.data_dir,
                )
                self.assertEqual(p_guard.returncode, 0)
                self.assertEqual(json.loads(p_guard.stdout), {"decision": "allow"})

                p_start, _ = run_hook(
                    "session_start.py",
                    self.payload,
                    self.data_dir,
                    {"VECTIQS_API_URL": "http://127.0.0.1:1"},
                )
                self.assertEqual(p_start.returncode, 0)
                cached = _common.load_workspace_cache(self.data_dir, "qa-repo")
                self.assertIsInstance(cached["guardRules"], list)

    def test_glob_boundaries_list_rules_and_pattern_dedup(self) -> None:
        # Segment-boundary glob matching prevents false positives like /app/notsecrets/key.json
        self.assertTrue(_common.match_pattern("/app/secrets/key.json", "secrets/*", kind="path"))
        self.assertTrue(_common.match_pattern("/app/secrets/sub/key.json", "secrets/*", kind="path"))
        self.assertTrue(_common.match_pattern("secrets/key.json", "secrets/*", kind="path"))
        self.assertFalse(_common.match_pattern("/app/notsecrets/key.json", "secrets/*", kind="path"))
        self.assertTrue(_common.match_pattern("/app/migrations/001.sql", "migrations/*.sql", kind="path"))
        self.assertFalse(_common.match_pattern("/app/notmigrations/001.sql", "migrations/*.sql", kind="path"))
        self.assertTrue(_common.match_pattern("/app/config/.env", "*.env", kind="path"))

        # List-shaped specialized_memories produce clean per-line source strings (not JSON array dumps)
        rules = _common.compile_guard_rules(
            {"directive": ["Never edit vendor/ directly.", "Never run `git reset --hard`"]}
        )
        self.assertEqual(len(rules), 2)
        self.assertFalse(rules[0]["source"].startswith("["))

        # Config deduplicates repeated patterns while preserving order
        cfg = _common.normalize_config({"extraPathPatterns": ["vendor/", "secrets/*", "vendor/", "  "]})
        self.assertEqual(cfg["extraPathPatterns"], ["vendor/", "secrets/*"])


if __name__ == "__main__":
    unittest.main()
