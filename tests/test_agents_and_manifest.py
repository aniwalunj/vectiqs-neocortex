"""Static, manifest, skill, rule, agent, zero-IP, and secret-hygiene QA tests."""

from __future__ import annotations

import io
import json
import re
import struct
import subprocess
import tarfile
import unittest
from pathlib import Path
from typing import Any, Dict, Tuple

ROOT = Path(__file__).resolve().parent.parent

ALLOWED_PLUGIN_FIELDS = {
    "name",
    "description",
    "logo",
    "suggestedPrompts",
    "displayName",
    "version",
    "author",
    "homepage",
    "repository",
    "disabled",
}

ALLOWED_HOOK_EVENTS = {
    "SessionStart",
    "PreInvocation",
    "PreToolUse",
    "PostToolUse",
    "Stop",
}

EXPECTED_SKILLS = {
    "neocortex-memory-ops",
    "neocortex-version-sync",
    "neocortex-spec-and-adr-audit",
    "neocortex-onboarding",
}

EXPECTED_AGENTS = {
    "architecture-auditor",
    "memory-librarian",
    "regression-detective",
}

FORBIDDEN_WRITE_TOOLS = {"edit_file", "write_file", "replace_file_content", "write_to_file"}

SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
]

# Detect Python imports of VectIQs engine internals (comments/prose excluded by anchoring line start)
VECTIQS_IMPORT_RE = re.compile(r"^\s*(?:from\s+vectiqs(?:\.|\s+import)|import\s+vectiqs\b)", re.MULTILINE)


def parse_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """Pure-stdlib YAML frontmatter parser for simple scalars, folded blocks, and lists."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("Unterminated YAML frontmatter")
    raw = text[4:end]
    body = text[end + 5 :]

    data: Dict[str, Any] = {}
    lines = raw.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if ":" not in line:
            raise ValueError(f"Malformed frontmatter line: {line!r}")
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()

        if val in (">-", "|", ">", "|-"):
            block_lines = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block_lines.append(lines[i].strip())
                i += 1
            data[key] = " ".join(l for l in block_lines if l).strip()
            continue

        if val == "":
            items = []
            i += 1
            while i < len(lines) and lines[i].lstrip().startswith("- "):
                items.append(lines[i].lstrip()[2:].strip().strip("\"'"))
                i += 1
            data[key] = items
            continue

        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [x.strip().strip("\"'") for x in inner.split(",") if x.strip()] if inner else []
        elif val.lower() == "true":
            data[key] = True
        elif val.lower() == "false":
            data[key] = False
        else:
            data[key] = val.strip("\"'")
        i += 1

    return data, body


def read_png_dimensions(path: Path) -> Tuple[int, int]:
    """Read PNG IHDR width/height using pure stdlib."""
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a valid PNG")
    width, height = struct.unpack(">II", raw[16:24])
    return width, height


class NeocortexManifestAndAgentsTest(unittest.TestCase):
    def test_plugin_json_strict_schema_and_logo(self) -> None:
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        unknown = set(manifest.keys()) - ALLOWED_PLUGIN_FIELDS
        self.assertEqual(unknown, set(), f"Unknown top-level plugin.json keys: {unknown}")
        self.assertEqual(manifest["name"], "vectiqs-neocortex")
        self.assertEqual(manifest["version"], "1.0.1")
        author = manifest.get("author")
        self.assertEqual(author, {"name": "Aniket Walunj", "url": "https://vectiqs.com"})

        prompts = manifest.get("suggestedPrompts")
        self.assertIsInstance(prompts, list)
        self.assertEqual(len(prompts), 3)
        self.assertTrue(all(isinstance(p, str) and p.strip() for p in prompts))

        logo_rel = manifest.get("logo", "")
        self.assertFalse(logo_rel.startswith("/") or logo_rel.startswith("http"))
        logo_path = ROOT / logo_rel
        self.assertTrue(logo_path.is_file(), f"Missing logo: {logo_path}")
        if logo_path.suffix.lower() == ".png":
            w, h = read_png_dimensions(logo_path)
            self.assertEqual(w, h, "Logo PNG should be square")
            self.assertGreaterEqual(w, 128, "Logo PNG should be >= 128x128")
        elif logo_path.suffix.lower() == ".svg":
            import xml.etree.ElementTree as ET
            svg_text = logo_path.read_text(encoding="utf-8")
            elem = ET.fromstring(svg_text)
            self.assertTrue(elem.tag.endswith("svg"))
            w = int(float(elem.attrib["width"]))
            h = int(float(elem.attrib["height"]))
            self.assertEqual(w, h, "Logo SVG should be square")
            self.assertGreaterEqual(w, 128, "Logo SVG should be >= 128x128")
            vb = [float(x) for x in elem.attrib["viewBox"].split()]
            self.assertEqual(len(vb), 4)
            self.assertEqual(vb[2], vb[3], "Logo SVG viewBox should be square")
            self.assertIn("prefers-color-scheme: dark", svg_text)
            self.assertIn("#000000", svg_text)
            self.assertIn("#FFFFFF", svg_text)
            for variant, expected_fill in (("logo-dark.svg", "#000000"), ("logo-light.svg", "#FFFFFF")):
                vp = ROOT / "assets" / variant
                self.assertTrue(vp.is_file(), f"Missing variant {variant}")
                vtxt = vp.read_text(encoding="utf-8")
                ET.fromstring(vtxt)
                self.assertIn(expected_fill, vtxt)

    def test_mcp_config_non_colliding_server_key(self) -> None:
        cfg = json.loads((ROOT / "mcp_config.json").read_text(encoding="utf-8"))
        servers = cfg.get("mcpServers", {})
        self.assertIn("mem", servers)
        self.assertNotIn("vectiqs", servers)
        # Ensure namespaced tool names stay <= 64 chars (agy plugin validate --strict rule)
        prefix = f"mcp_vectiqs-neocortex_mem_"
        longest_tool = "vectiqs_get_conversation_stream"
        self.assertLessEqual(len(prefix + longest_tool), 64)
        srv = servers["mem"]
        self.assertEqual(srv["command"], "vectiqs")
        self.assertEqual(srv["args"], ["mcp"])

    def test_hooks_json_at_plugin_root_and_scripts_exist(self) -> None:
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists(), "hooks.json must sit at plugin root")
        hooks_cfg = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))
        plugin_hooks = hooks_cfg.get("vectiqs-neocortex", {})
        self.assertTrue(set(plugin_hooks.keys()).issubset(ALLOWED_HOOK_EVENTS))
        self.assertEqual(set(plugin_hooks.keys()), ALLOWED_HOOK_EVENTS)

        for event, entries in plugin_hooks.items():
            for entry in entries:
                if "hooks" in entry:
                    sub_hooks = entry["hooks"]
                else:
                    sub_hooks = [entry]
                for hook in sub_hooks:
                    self.assertEqual(hook.get("type"), "command")
                    self.assertIn("timeout", hook)
                    cmd = str(hook.get("command") or "")
                    parts = cmd.split()
                    script_rel = parts[-1]
                    self.assertTrue((ROOT / script_rel).is_file(), f"{event} references missing {script_rel}")

    def test_rules_agents_md_constraints_and_content(self) -> None:
        rules_path = ROOT / "rules" / "AGENTS.md"
        raw = rules_path.read_text(encoding="utf-8")
        self.assertFalse(raw.startswith("---\n"), "Plugin rules/AGENTS.md must have no frontmatter")
        self.assertLessEqual(len(raw.encode("utf-8")), 24 * 1024, "rules/AGENTS.md must be <= 24 KB")

        for term in (
            "Living ADR Guard",
            "Swarm Flight Recorder",
            "Version Lock Sentinel",
            "Bug & Regression Recall",
            "Inviolable Directive Shield",
            "Third-Party Service & Infrastructure Registry",
            "Spec & API Contract Sync Guard",
            "neocortex-memory-ops",
            "neocortex-version-sync",
            "neocortex-spec-and-adr-audit",
            "neocortex-onboarding",
            "architecture-auditor",
            "memory-librarian",
            "regression-detective",
            "vectiqs_query_layer",
            "authoritative edition",
            "Never** store API keys",
        ):
            self.assertIn(term, raw, f"rules/AGENTS.md missing expected contract text: {term}")

    def test_skills_frontmatter_matches_directory(self) -> None:
        found = set()
        for skill_md in (ROOT / "skills").glob("*/SKILL.md"):
            folder = skill_md.parent.name
            found.add(folder)
            fm, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            self.assertEqual(fm.get("name"), folder)
            self.assertTrue(str(fm.get("description") or "").strip())
            self.assertTrue(body.strip())
        self.assertEqual(found, EXPECTED_SKILLS)

    def test_specialist_agents_frontmatter_permissions_and_invariants(self) -> None:
        agent_files = sorted((ROOT / "agents").glob("*.md"))
        found = {p.stem for p in agent_files}
        self.assertEqual(found, EXPECTED_AGENTS)

        for path in agent_files:
            with self.subTest(agent=path.stem):
                fm, body = parse_frontmatter(path.read_text(encoding="utf-8"))
                self.assertEqual(fm.get("name"), path.stem)
                self.assertTrue(str(fm.get("description") or "").strip())
                self.assertIs(fm.get("subagent"), True)
                self.assertIs(fm.get("mainAgent"), False)

                tools = fm.get("tools")
                self.assertIsInstance(tools, list)
                self.assertIn("read_file", tools)
                self.assertIn("run_command", tools)
                self.assertNotIn("call_mcp_tool", tools, "call_mcp_tool is not a valid subagent registry component")
                self.assertEqual(set(tools) & FORBIDDEN_WRITE_TOOLS, set())

                body_low = body.lower()
                # Shared mandatory invariants across all 3 specialist subagents
                self.assertIn("conversation_id", body)
                self.assertIn("vectiqs_query_layer", body)
                self.assertIn("documentation", body)
                self.assertIn("sessionstart", body_low)
                self.assertIn("vectiqs_status", body)
                self.assertIn("authoritative edition", body_low)
                self.assertIn("offline", body_low)
                self.assertIn("api key", body_low)
                self.assertIn(".env", body_low)
                self.assertIn("warn", body_low)

        # Agent-specific invariants
        auditor_body = (ROOT / "agents" / "architecture-auditor.md").read_text(encoding="utf-8")
        self.assertIn("Never call `vectiqs_store_memory`", auditor_body)
        self.assertIn("PASS", auditor_body)
        self.assertIn("WARN", auditor_body)
        self.assertIn("BLOCK", auditor_body)
        self.assertIn("never** as a file-to-file AST call-graph", auditor_body)

        librarian_body = (ROOT / "agents" / "memory-librarian.md").read_text(encoding="utf-8")
        self.assertIn("using structured fast-path for layer", librarian_body)
        self.assertIn("entity_name", librarian_body)
        self.assertIn("directive_text", librarian_body)
        self.assertIn("more than 5 writes", librarian_body)
        self.assertIn("never** AST file call-graphs", librarian_body)

        detective_body = (ROOT / "agents" / "regression-detective.md").read_text(encoding="utf-8")
        self.assertIn("vectiqs_get_code_symbols", detective_body)
        self.assertIn("bug_fix", detective_body)
        self.assertIn("store only after tests pass", detective_body.lower())

        # Ensure agents use the live namespaced MCP server key and never stale un-namespaced text
        for path in agent_files:
            body = path.read_text(encoding="utf-8")
            self.assertNotIn("from server `vectiqs-neocortex`", body, path.name)
            self.assertNotIn("on server `vectiqs-neocortex`", body, path.name)

    def test_no_stale_version_or_12_tool_only_skill_calls(self) -> None:
        # Sidecar backend reads plugin.json dynamically instead of hardcoding 0.2.0
        main_mjs = (ROOT / "sidecars" / "neocortex-settings" / "main.mjs").read_text(encoding="utf-8")
        self.assertNotIn("version: '0.2.0'", main_mjs)
        self.assertIn("readPluginVersion()", main_mjs)

        # Skills must use vectiqs_query_layer as primary call for documentation & conversation_stream
        mem_ops = (ROOT / "skills" / "neocortex-memory-ops" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("`vectiqs_get_documentation`", mem_ops)
        self.assertNotIn("`vectiqs_get_conversation_stream`", mem_ops)
        layer_ref = (ROOT / "skills" / "neocortex-memory-ops" / "references" / "layer-schemas.md").read_text(encoding="utf-8")
        self.assertNotIn("Query via `vectiqs_get_conversation_stream`", layer_ref)
        audit_skill = (ROOT / "skills" / "neocortex-spec-and-adr-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("vectiqs_query_layer", audit_skill)

    def test_release_trust_files_and_ci_workflow(self) -> None:
        required_files = [
            "LICENSE",
            "NOTICE",
            "CHANGELOG.md",
            "SECURITY.md",
            "CONTRIBUTING.md",
            ".github/workflows/qa.yml",
            "docs/marketplace-submission.md",
            "docs/phase-4-plan.md",
        ]
        for rel in required_files:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing release file: {rel}")
            self.assertGreater(path.stat().st_size, 50, f"Release file unexpectedly tiny: {rel}")

        lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", lic)
        self.assertIn("Version 2.0", lic)
        self.assertIn("Aniket Walunj", lic)
        self.assertNotIn("BYOL SCOPE NOTICE", lic, "Keep LICENSE pure Apache-2.0 for GitHub SPDX detection; put BYOL notice in NOTICE")

        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("BYOL SCOPE NOTICE", notice)
        self.assertIn("Aniket Walunj", notice)

        ci = (ROOT / ".github" / "workflows" / "qa.yml").read_text(encoding="utf-8")
        self.assertIn("unittest discover -s tests -v", ci)
        self.assertIn("main.mjs", ci)

    def test_git_archive_excludes_dev_junk(self) -> None:
        if not (ROOT / ".git").exists():
            self.skipTest("not a git checkout")
        proc = subprocess.run(
            ["git", "-C", str(ROOT), "archive", "--format=tar", "HEAD"],
            capture_output=True,
            check=True,
        )
        with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tf:
            names = tf.getnames()
        for name in names:
            parts = Path(name).parts
            self.assertNotIn("Logos & Assets", parts, f"Raw design asset leaked: {name}")
            self.assertNotIn("__pycache__", parts, f"Bytecode leaked: {name}")
            self.assertFalse(name.endswith(".DS_Store"), f".DS_Store leaked: {name}")
            base = Path(name).name
            self.assertFalse(base == ".env" or (base.startswith(".env.") and base != ".env.example"), f"Env file leaked: {name}")

    def test_zero_ip_imports_and_no_secrets_in_plugin_repo(self) -> None:
        skip_dirs = {".git", "__pycache__", "Logos & Assets"}
        for path in ROOT.rglob("*"):
            if not path.is_file():
                continue
            if any(part in skip_dirs for part in path.relative_to(ROOT).parts):
                continue
            if path.suffix.lower() in {".png", ".svg", ".webp", ".pxd", ".jpg", ".jpeg", ".pyc"}:
                continue
            # Do not flag this test file's own regex definitions
            if path.resolve() == Path(__file__).resolve():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(text), f"Potential secret pattern in {path}")
            if path.suffix.lower() == ".py":
                self.assertIsNone(VECTIQS_IMPORT_RE.search(text), f"Zero-IP violation: VectIQs import in {path}")


if __name__ == "__main__":
    unittest.main()
