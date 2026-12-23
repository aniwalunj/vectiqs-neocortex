"""Shared pure-stdlib helpers for VectIQs Neocortex hooks and Settings MCP App."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VALID_GUARD_MODES = ("ask", "deny", "turbo")
DEFAULT_CONFIG: Dict[str, Any] = {
    "guardMode": "ask",
    "stopEditThreshold": 3,
    "reminderTurnInterval": 10,
    "extraPathPatterns": [],
    "extraCommandPatterns": [],
}

CORE_LAYERS = [
    "decision",
    "code",
    "timeline",
    "documentation",
    "conversation_stream",
]

_PATH_RULE_RE = re.compile(
    r"\b(?:never|do\s+not|don't|must\s+not)\s+(?:edit|modify|touch|change|write(?:\s+to)?|delete)\s+"
    r"(?:files?\s+(?:in|inside|under|within)\s+)?[`'\"]?"
    r"(/(?:[A-Za-z0-9_.*-]+/)*[A-Za-z0-9_.*-]*|[A-Za-z0-9_.*-]+(?:/[A-Za-z0-9_.*-]*)*|\.[A-Za-z0-9_.-]+)"
    r"[`'\"]?",
    re.IGNORECASE,
)

_CMD_RULE_RE = re.compile(
    r"\b(?:never|do\s+not|don't|must\s+not|forbid)\s+(?:run|execute)\s+[`'\"]([^`'\"]{3,80})[`'\"]",
    re.IGNORECASE,
)

_SAFE_PATH_STOPWORDS = {
    "the",
    "a",
    "an",
    "any",
    "this",
    "that",
    "it",
    "them",
    "code",
    "files",
    "file",
    "direct",
    "directly",
}


def debug_log(message: str) -> None:
    """Emit diagnostics strictly to stderr when NEOCORTEX_DEBUG=1."""
    if os.environ.get("NEOCORTEX_DEBUG") == "1":
        sys.stderr.write(f"[vectiqs-neocortex] {message}\n")
        sys.stderr.flush()


def read_stdin_json() -> Dict[str, Any]:
    """Read and parse JSON payload from stdin, returning {} on malformed input."""
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        debug_log(f"read_stdin_json failed: {exc}")
        return {}


def emit_json(payload: Dict[str, Any]) -> None:
    """Write strict JSON response to stdout."""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def get_plugin_data_dir(explicit_dir: Optional[str] = None) -> Path:
    """Resolve persistent plugin data dir with safe local fallback."""
    candidates = [
        explicit_dir,
        os.environ.get("PLUGIN_DATA"),
        os.environ.get("NEOCORTEX_DATA_DIR"),
    ]
    base: Optional[Path] = None
    for cand in candidates:
        if cand and str(cand).strip() and not str(cand).startswith("${"):
            base = Path(str(cand)).expanduser()
            break
    if base is None:
        base = Path.home() / ".cache" / "vectiqs-neocortex"
    try:
        (base / "cache").mkdir(parents=True, exist_ok=True)
        (base / "state").mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        debug_log(f"Unable to create data dir {base}: {exc}")
    return base


def stable_slug(raw: str) -> str:
    """Return a filesystem-safe deterministic identifier."""
    text = (raw or "default").strip()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", text).strip("_")[:32] or "default"
    return f"{safe}_{digest}"


def get_workspace_id(payload: Dict[str, Any]) -> str:
    """Derive shared workspace conversation_id from workspacePaths[0] basename or cwd."""
    ws_paths = payload.get("workspacePaths")
    target = ""
    if isinstance(ws_paths, list) and ws_paths:
        first = str(ws_paths[0] or "").strip()
        if first:
            target = first
    if not target:
        target = str(payload.get("cwd") or "").strip()
    if not target:
        return "default"
    if target.startswith("file://"):
        parsed = urllib.parse.urlparse(target)
        target = urllib.parse.unquote(parsed.path or target[len("file://") :])
    name = Path(target.rstrip("/\\")).name
    return name or "default"


def get_engine_url() -> str:
    """Resolve VectIQs engine base URL (honors VECTIQS_API_URL, VECTIQS_PORT, PORT)."""
    api_url = (os.environ.get("VECTIQS_API_URL") or "").strip()
    if api_url:
        cleaned = api_url.rstrip("/")
        if cleaned.endswith("/api/v1"):
            cleaned = cleaned[: -len("/api/v1")]
        return cleaned
    port_raw = os.environ.get("VECTIQS_PORT") or os.environ.get("PORT") or "8765"
    try:
        port = int(port_raw)
        if not (1 <= port <= 65535):
            port = 8765
    except ValueError:
        port = 8765
    host = (os.environ.get("VECTIQS_HOST") or "127.0.0.1").strip() or "127.0.0.1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    return f"http://{host}:{port}"


def get_auth_headers() -> Dict[str, str]:
    """Build HTTP headers with optional Bearer token."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    token = (
        os.environ.get("VECTIQS_API_KEY")
        or os.environ.get("API_KEY")
        or os.environ.get("ADMIN_TOKEN")
        or os.environ.get("VECTIQS_ADMIN_TOKEN")
    )
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"
    return headers


def atomic_write_json(path: Path, data: Dict[str, Any]) -> bool:
    """Atomically write JSON to disk via sibling temp file + os.replace."""
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
        return True
    except Exception as exc:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        debug_log(f"atomic_write_json({path}) failed: {exc}")
        return False


def read_json_file(path: Path, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Safely load a JSON object file, returning default on error."""
    fallback = dict(default) if default is not None else {}
    try:
        if not path.is_file():
            return fallback
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else fallback
    except Exception as exc:
        debug_log(f"read_json_file({path}) failed: {exc}")
        return fallback


def normalize_config(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize Neocortex plugin config values."""
    cfg = dict(DEFAULT_CONFIG)
    mode = str(raw.get("guardMode") or "ask").strip().lower()
    cfg["guardMode"] = mode if mode in VALID_GUARD_MODES else "ask"

    raw_threshold = raw.get("stopEditThreshold", 3)
    if isinstance(raw_threshold, bool):
        cfg["stopEditThreshold"] = 3
    else:
        try:
            cfg["stopEditThreshold"] = max(1, min(50, int(raw_threshold)))
        except (TypeError, ValueError):
            cfg["stopEditThreshold"] = 3

    raw_interval = raw.get("reminderTurnInterval", 10)
    if isinstance(raw_interval, bool):
        cfg["reminderTurnInterval"] = 10
    else:
        try:
            cfg["reminderTurnInterval"] = max(1, min(100, int(raw_interval)))
        except (TypeError, ValueError):
            cfg["reminderTurnInterval"] = 10

    for key in ("extraPathPatterns", "extraCommandPatterns"):
        val = raw.get(key)
        if isinstance(val, list):
            deduped: List[str] = []
            seen_items = set()
            for item in val:
                if not isinstance(item, str):
                    continue
                cleaned = item.strip()
                if cleaned and cleaned not in seen_items:
                    seen_items.add(cleaned)
                    deduped.append(cleaned)
            cfg[key] = deduped[:50]
        else:
            cfg[key] = []
    return cfg


def load_config(data_dir: Path) -> Dict[str, Any]:
    """Load persisted Neocortex config from $PLUGIN_DATA/config.json."""
    return normalize_config(read_json_file(data_dir / "config.json", DEFAULT_CONFIG))


def save_config(data_dir: Path, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Validate, merge, and atomically save Neocortex config."""
    current = load_config(data_dir)
    merged = {**current, **updates}
    normalized = normalize_config(merged)
    atomic_write_json(data_dir / "config.json", normalized)
    return normalized


def get_guard_mode(data_dir: Path) -> str:
    """Resolve active PreToolUse guard mode: ask (default), deny, or turbo."""
    env_mode = (os.environ.get("NEOCORTEX_GUARD_MODE") or "").strip().lower()
    if env_mode in VALID_GUARD_MODES:
        return env_mode
    return load_config(data_dir)["guardMode"]


def cache_path(data_dir: Path, workspace_id: str) -> Path:
    return data_dir / "cache" / f"{stable_slug(workspace_id)}.json"


def state_path(data_dir: Path, conversation_id: str) -> Path:
    return data_dir / "state" / f"{stable_slug(conversation_id)}.json"


def load_workspace_cache(data_dir: Path, workspace_id: str) -> Dict[str, Any]:
    return read_json_file(cache_path(data_dir, workspace_id), {})


def save_workspace_cache(data_dir: Path, workspace_id: str, cache_obj: Dict[str, Any]) -> None:
    atomic_write_json(cache_path(data_dir, workspace_id), cache_obj)


def load_conv_state(data_dir: Path, conversation_id: str) -> Dict[str, Any]:
    default_state = {
        "conversationId": conversation_id,
        "editCount": 0,
        "editedFiles": [],
        "memoryStored": False,
        "stopNudged": False,
        "lastNudgedEditCount": 0,
        "pendingErrorNudge": None,
        "nudgedErrorSignatures": [],
        "turnCount": 0,
        "lastRuleReminderTurn": 1,
    }
    state = read_json_file(state_path(data_dir, conversation_id), default_state)
    for k, v in default_state.items():
        state.setdefault(k, v)
    return state


def save_conv_state(data_dir: Path, conversation_id: str, state: Dict[str, Any]) -> None:
    atomic_write_json(state_path(data_dir, conversation_id), state)


def _urlopen(req: urllib.request.Request, timeout: float):
    """Bypass HTTP(S)_PROXY for loopback targets so local engines work behind proxies."""
    host = (urllib.parse.urlparse(req.full_url).hostname or "").lower()
    if host in ("127.0.0.1", "localhost", "::1"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def http_get_json(url: str, timeout: float = 0.3) -> Tuple[Optional[int], Optional[Dict[str, Any]]]:
    """Perform a fast, timeout-bounded HTTP GET returning (status_code, json_dict)."""
    req = urllib.request.Request(url, headers=get_auth_headers(), method="GET")
    try:
        with _urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(body) if body.strip() else {}
            return status, data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except Exception as exc:
        debug_log(f"http_get_json({url}) failed: {exc}")
        return None, None


def http_post_json(
    url: str, payload: Dict[str, Any], timeout: float = 1.2
) -> Tuple[Optional[int], Optional[Dict[str, Any]]]:
    """Perform a fast, timeout-bounded HTTP POST returning (status_code, json_dict)."""
    encoded = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=encoded, headers=get_auth_headers(), method="POST")
    try:
        with _urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(body) if body.strip() else {}
            return status, data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except Exception as exc:
        debug_log(f"http_post_json({url}) failed: {exc}")
        return None, None


def detect_edition_from_config(cfg: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Detect VectIQs edition purely from /api/v1/config boolean flags (zero-IP)."""
    if not isinstance(cfg, dict):
        return {
            "edition": "VectIQs Engine",
            "editionId": "unknown",
            "activeLayers": list(CORE_LAYERS),
            "skippedLayers": ["version_registry", "directive", "entity"],
            "activePillars": [1, 2, 4, 7],
        }

    has_vr = "version_registry_memory_enabled" in cfg and bool(cfg.get("version_registry_memory_enabled"))
    has_dir = "directive_memory_enabled" in cfg and bool(cfg.get("directive_memory_enabled"))
    has_ent = "entity_memory_enabled" in cfg and bool(cfg.get("entity_memory_enabled"))

    active_layers = list(CORE_LAYERS)
    skipped_layers: List[str] = []
    active_pillars = [1, 2, 4, 7]

    if has_vr:
        active_layers.append("version_registry")
        active_pillars.append(3)
    else:
        skipped_layers.append("version_registry")

    if has_dir:
        active_layers.append("directive")
        active_pillars.append(5)
    else:
        skipped_layers.append("directive")

    if has_ent:
        active_layers.append("entity")
        active_pillars.append(6)
    else:
        skipped_layers.append("entity")

    active_pillars.sort()

    if has_vr and has_dir and has_ent:
        edition, edition_id = "Full Suite Bundle", "bundle"
    elif has_vr and not (has_dir or has_ent):
        edition, edition_id = "VectIQs Code", "code"
    elif (has_dir or has_ent) and not has_vr:
        edition, edition_id = "VectIQs Omni", "omni"
    else:
        edition, edition_id = "VectIQs Engine", "core"

    return {
        "edition": edition,
        "editionId": edition_id,
        "activeLayers": active_layers,
        "skippedLayers": skipped_layers,
        "activePillars": active_pillars,
    }


def compile_guard_rules(spec_memories: Optional[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Conservatively compile deterministic guard rules from directive/decision text."""
    if not isinstance(spec_memories, dict):
        return []

    rules: List[Dict[str, str]] = []
    seen = set()

    for layer in ("directive", "decision"):
        raw_block = spec_memories.get(layer)
        if not raw_block:
            continue
        if isinstance(raw_block, str):
            text_block = raw_block
        elif isinstance(raw_block, list):
            text_block = "\n".join(str(item) for item in raw_block)
        else:
            text_block = json.dumps(raw_block)
        for line in text_block.splitlines():
            clean = line.strip(" -*•\t")
            if len(clean) < 10 or clean.startswith("---"):
                continue

            for match in _PATH_RULE_RE.finditer(clean):
                token = match.group(1).strip().rstrip(".,;:")
                low = token.lower()
                if not token or low in _SAFE_PATH_STOPWORDS:
                    continue
                if "/" not in token and not token.startswith(".") and "*" not in token:
                    continue
                key = ("path", low)
                if key not in seen:
                    seen.add(key)
                    rules.append(
                        {
                            "layer": layer,
                            "kind": "path",
                            "pattern": token,
                            "source": clean[:120],
                        }
                    )

            for match in _CMD_RULE_RE.finditer(clean):
                cmd_pat = match.group(1).strip()
                low = cmd_pat.lower()
                key = ("command", low)
                if cmd_pat and key not in seen:
                    seen.add(key)
                    rules.append(
                        {
                            "layer": layer,
                            "kind": "command",
                            "pattern": cmd_pat,
                            "source": clean[:120],
                        }
                    )

    return rules[:40]


def probe_engine_status(timeout: float = 0.3) -> Dict[str, Any]:
    """Probe VectIQs /health and /api/v1/config with zero VectIQs Python imports."""
    base_url = get_engine_url()
    health_status, health_data = http_get_json(f"{base_url}/health", timeout=timeout)
    if health_status != 200:
        return {
            "online": False,
            "baseUrl": base_url,
            "checkedAt": time.time(),
            **detect_edition_from_config(None),
        }

    cfg_status, cfg_data = http_get_json(f"{base_url}/api/v1/config", timeout=timeout)
    edition_info = detect_edition_from_config(cfg_data if cfg_status == 200 else None)
    return {
        "online": True,
        "baseUrl": base_url,
        "apiVersion": (health_data or {}).get("api_version", "v1"),
        "checkedAt": time.time(),
        **edition_info,
    }


_SAFE_ENV_TEMPLATES = (".env.example", ".env.sample", ".env.template", ".env.dist")


def match_pattern(target: str, pattern: str, kind: str = "") -> bool:
    """Match a guard pattern safely as literal, glob (*, ?), or regex."""
    if not target or not pattern:
        return False

    norm_target = target.replace("\\", "/") if kind == "path" else target
    norm_pattern = pattern.replace("\\", "/") if kind == "path" else pattern
    t_low = norm_target.lower()
    p_low = norm_pattern.lower()

    # Avoid false positives on safe template files when guarding `.env`.
    if kind == "path" and p_low in (".env", "/.env"):
        base = Path(norm_target).name.lower()
        if base in _SAFE_ENV_TEMPLATES:
            return False
        return base == ".env" or base.startswith(".env.")

    has_regex_meta = any(ch in norm_pattern for ch in "^$[]()+\\|")
    has_glob_meta = any(ch in norm_pattern for ch in "*?")

    # Segment-boundary match for plain relative dir patterns like 'vendor/' (avoids 'myvendor/').
    if kind == "path" and not (has_regex_meta or has_glob_meta):
        if p_low.endswith("/") and not p_low.startswith("/"):
            return t_low.startswith(p_low) or f"/{p_low}" in t_low
        if p_low in t_low:
            return True
        return False

    # Literal substring check first for commands and absolute/file patterns.
    if p_low in t_low:
        return True

    # Support glob patterns like '*.env' or 'migrations/*.sql' with segment boundaries.
    if has_glob_meta and not has_regex_meta:
        base = Path(norm_target).name.lower()
        if kind == "path":
            if "/" not in p_low:
                return fnmatch.fnmatch(base, p_low)
            if p_low.startswith("/") or p_low.startswith("*"):
                return fnmatch.fnmatch(t_low, p_low)
            return fnmatch.fnmatch(t_low, p_low) or fnmatch.fnmatch(t_low, f"*/{p_low}")
        return fnmatch.fnmatch(t_low, p_low) or fnmatch.fnmatch(base, p_low) or fnmatch.fnmatch(t_low, f"*{p_low}*")

    if has_regex_meta or has_glob_meta:
        try:
            return re.search(norm_pattern, norm_target, re.IGNORECASE) is not None
        except re.error:
            return False
    return False
