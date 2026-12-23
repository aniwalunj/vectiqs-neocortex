/**
 * VectIQs Neocortex Settings — Official Antigravity UI Sidecar Backend.
 * Uses only Node.js built-ins + Antigravity's preinstalled `sidecar_sdk`.
 * Reads/writes strictly Neocortex's plugin_data config/cache (never touches VectIQs engine code).
 */

import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, unlinkSync, writeFileSync } from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SidecarApp, Response } from 'sidecar_sdk';

const __dirname = dirname(fileURLToPath(import.meta.url));
const VALID_GUARD_MODES = ['ask', 'deny', 'turbo'];

function readPluginVersion() {
  try {
    const manifest = JSON.parse(readFileSync(join(__dirname, '..', '..', 'plugin.json'), 'utf-8'));
    return typeof manifest?.version === 'string' && manifest.version.trim() ? manifest.version.trim() : '0.3.0';
  } catch {
    return '0.3.0';
  }
}

const PLUGIN_VERSION = readPluginVersion();
const CORE_LAYERS = ['decision', 'code', 'timeline', 'documentation', 'conversation_stream'];
const DEFAULT_CONFIG = {
  guardMode: 'ask',
  stopEditThreshold: 3,
  reminderTurnInterval: 10,
  extraPathPatterns: [],
  extraCommandPatterns: [],
};

function resolveDataDir() {
  const explicit = [
    process.env.PLUGIN_DATA,
    process.env.NEOCORTEX_DATA_DIR,
  ];
  for (const cand of explicit) {
    if (cand && cand.trim() && !cand.startsWith('${')) {
      return cand.trim();
    }
  }
  const appData = process.env.ANTIGRAVITY_SIDECAR_APP_DATA_DIR;
  if (appData && appData.trim()) {
    return join(appData.trim(), 'plugin_data', 'vectiqs-neocortex');
  }
  const standardDir = join(homedir(), '.gemini', 'antigravity', 'plugin_data', 'vectiqs-neocortex');
  if (existsSync(dirname(standardDir))) {
    return standardDir;
  }
  return join(homedir(), '.cache', 'vectiqs-neocortex');
}

function ensureDirs(dataDir) {
  for (const sub of [dataDir, join(dataDir, 'cache'), join(dataDir, 'state')]) {
    try {
      mkdirSync(sub, { recursive: true });
    } catch {
      // Fail open if dir creation is restricted
    }
  }
}

function readJsonFile(filePath, fallback = {}) {
  try {
    if (!existsSync(filePath)) return { ...fallback };
    const parsed = JSON.parse(readFileSync(filePath, 'utf-8'));
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : { ...fallback };
  } catch {
    return { ...fallback };
  }
}

function atomicWriteJson(filePath, obj) {
  ensureDirs(dirname(filePath));
  const tmpPath = `${filePath}.${process.pid}.tmp`;
  try {
    writeFileSync(tmpPath, JSON.stringify(obj, null, 2) + '\n', 'utf-8');
    renameSync(tmpPath, filePath);
  } catch (err) {
    try {
      if (existsSync(tmpPath)) unlinkSync(tmpPath);
    } catch {
      // ignore cleanup errors
    }
    throw err;
  }
}

function normalizeConfig(raw) {
  const cfg = { ...DEFAULT_CONFIG };
  const mode = String(raw?.guardMode || 'ask').trim().toLowerCase();
  cfg.guardMode = VALID_GUARD_MODES.includes(mode) ? mode : 'ask';

  if (typeof raw?.stopEditThreshold !== 'boolean') {
    const t = Number.parseInt(raw?.stopEditThreshold ?? 3, 10);
    cfg.stopEditThreshold = Number.isFinite(t) ? Math.max(1, Math.min(50, t)) : 3;
  }
  if (typeof raw?.reminderTurnInterval !== 'boolean') {
    const r = Number.parseInt(raw?.reminderTurnInterval ?? 10, 10);
    cfg.reminderTurnInterval = Number.isFinite(r) ? Math.max(1, Math.min(100, r)) : 10;
  }
  for (const key of ['extraPathPatterns', 'extraCommandPatterns']) {
    cfg[key] = Array.isArray(raw?.[key])
      ? raw[key].filter((x) => typeof x === 'string' && x.trim()).map((x) => x.trim()).slice(0, 50)
      : [];
  }
  return cfg;
}

function loadConfig(dataDir) {
  return normalizeConfig(readJsonFile(join(dataDir, 'config.json'), DEFAULT_CONFIG));
}

function saveConfig(dataDir, updates) {
  const current = loadConfig(dataDir);
  const merged = { ...current, ...updates };
  const normalized = normalizeConfig(merged);
  atomicWriteJson(join(dataDir, 'config.json'), normalized);
  return normalized;
}

function getEngineUrl() {
  const apiUrl = (process.env.VECTIQS_API_URL || '').trim();
  if (apiUrl) {
    let cleaned = apiUrl.replace(/\/+$/, '');
    if (cleaned.endsWith('/api/v1')) cleaned = cleaned.slice(0, -'/api/v1'.length);
    return cleaned;
  }
  const portRaw = process.env.VECTIQS_PORT || process.env.PORT || '8765';
  let port = Number.parseInt(portRaw, 10);
  if (!Number.isFinite(port) || port < 1 || port > 65535) port = 8765;
  let host = (process.env.VECTIQS_HOST || '127.0.0.1').trim() || '127.0.0.1';
  if (host.includes(':') && !host.startsWith('[')) host = `[${host}]`;
  return `http://${host}:${port}`;
}

function getAuthHeaders() {
  const headers = { Accept: 'application/json' };
  const token =
    process.env.VECTIQS_API_KEY ||
    process.env.API_KEY ||
    process.env.ADMIN_TOKEN ||
    process.env.VECTIQS_ADMIN_TOKEN;
  if (token) headers.Authorization = `Bearer ${token.trim()}`;
  return headers;
}

function httpGetJson(urlStr, timeoutMs = 400) {
  return new Promise((resolve) => {
    let parsed;
    try {
      parsed = new URL(urlStr);
    } catch {
      resolve({ status: null, data: null });
      return;
    }
    const mod = parsed.protocol === 'https:' ? https : http;
    const req = mod.request(
      parsed,
      { method: 'GET', headers: getAuthHeaders(), timeout: timeoutMs },
      (res) => {
        let body = '';
        res.setEncoding('utf-8');
        res.on('data', (chunk) => { body += chunk; });
        res.on('end', () => {
          try {
            const data = body.trim() ? JSON.parse(body) : {};
            resolve({ status: res.statusCode || 200, data: data && typeof data === 'object' ? data : {} });
          } catch {
            resolve({ status: res.statusCode || 200, data: null });
          }
        });
      }
    );
    req.on('timeout', () => { req.destroy(); resolve({ status: null, data: null }); });
    req.on('error', () => resolve({ status: null, data: null }));
    req.end();
  });
}

function detectEditionFromConfig(cfg) {
  if (!cfg || typeof cfg !== 'object') {
    return {
      edition: 'VectIQs Engine',
      editionId: 'unknown',
      activeLayers: [...CORE_LAYERS],
      skippedLayers: ['version_registry', 'directive', 'entity'],
      activePillars: [1, 2, 4, 7],
    };
  }
  const hasVr = 'version_registry_memory_enabled' in cfg && Boolean(cfg.version_registry_memory_enabled);
  const hasDir = 'directive_memory_enabled' in cfg && Boolean(cfg.directive_memory_enabled);
  const hasEnt = 'entity_memory_enabled' in cfg && Boolean(cfg.entity_memory_enabled);

  const activeLayers = [...CORE_LAYERS];
  const skippedLayers = [];
  const activePillars = [1, 2, 4, 7];

  if (hasVr) { activeLayers.push('version_registry'); activePillars.push(3); }
  else skippedLayers.push('version_registry');

  if (hasDir) { activeLayers.push('directive'); activePillars.push(5); }
  else skippedLayers.push('directive');

  if (hasEnt) { activeLayers.push('entity'); activePillars.push(6); }
  else skippedLayers.push('entity');

  activePillars.sort((a, b) => a - b);

  let edition = 'VectIQs Engine';
  let editionId = 'core';
  if (hasVr && hasDir && hasEnt) { edition = 'Full Suite Bundle'; editionId = 'bundle'; }
  else if (hasVr && !(hasDir || hasEnt)) { edition = 'VectIQs Code'; editionId = 'code'; }
  else if ((hasDir || hasEnt) && !hasVr) { edition = 'VectIQs Omni'; editionId = 'omni'; }

  return { edition, editionId, activeLayers, skippedLayers, activePillars };
}

async function probeEngine() {
  const baseUrl = getEngineUrl();
  const health = await httpGetJson(`${baseUrl}/health`, 400);
  if (health.status !== 200) {
    return { online: false, baseUrl, checkedAt: Date.now() / 1000, ...detectEditionFromConfig(null) };
  }
  const cfgRes = await httpGetJson(`${baseUrl}/api/v1/config`, 400);
  const info = detectEditionFromConfig(cfgRes.status === 200 ? cfgRes.data : null);
  return { online: true, baseUrl, checkedAt: Date.now() / 1000, ...info };
}

async function buildState(dataDir) {
  ensureDirs(dataDir);
  const cfg = loadConfig(dataDir);
  const envOverrideRaw = (process.env.NEOCORTEX_GUARD_MODE || '').trim().toLowerCase();
  const envOverride = VALID_GUARD_MODES.includes(envOverrideRaw) ? envOverrideRaw : null;
  const effectiveGuardMode = envOverride || cfg.guardMode;
  const engine = await probeEngine();

  const workspaces = [];
  const cacheDir = join(dataDir, 'cache');
  if (existsSync(cacheDir)) {
    for (const file of readdirSync(cacheDir).sort()) {
      if (!file.endsWith('.json')) continue;
      const entry = readJsonFile(join(cacheDir, file), {});
      workspaces.push({
        workspaceId: entry.workspaceId || file.replace(/\.json$/, ''),
        online: Boolean(entry.online),
        edition: entry.edition || 'Unknown',
        ruleCount: Array.isArray(entry.guardRules) ? entry.guardRules.length : 0,
        checkedAt: entry.checkedAt || null,
      });
    }
  }

  let sessionStateFiles = 0;
  const stateDir = join(dataDir, 'state');
  if (existsSync(stateDir)) {
    sessionStateFiles = readdirSync(stateDir).filter((f) => f.endsWith('.json')).length;
  }

  return {
    config: cfg,
    effectiveGuardMode,
    guardModeEnvOverride: envOverride,
    engine,
    cache: { dataDir, workspaces, sessionStateFiles },
    version: PLUGIN_VERSION,
  };
}

function clearLocalCache(dataDir) {
  let removed = 0;
  for (const sub of ['cache', 'state']) {
    const dir = join(dataDir, sub);
    if (!existsSync(dir)) continue;
    for (const file of readdirSync(dir)) {
      if (!file.endsWith('.json')) continue;
      try {
        unlinkSync(join(dir, file));
        removed += 1;
      } catch {
        // ignore
      }
    }
  }
  return removed;
}

const DATA_DIR = resolveDataDir();
const app = new SidecarApp();

app.page('/', () => readFileSync(join(__dirname, 'index.html'), 'utf-8'));

app.api('/api/state', async () => {
  return await buildState(DATA_DIR);
}, 'GET');

app.api('/api/save', async (data) => {
  const body = data && typeof data === 'object' && !Array.isArray(data) ? data : {};
  const allowedKeys = [
    'guardMode',
    'stopEditThreshold',
    'reminderTurnInterval',
    'extraPathPatterns',
    'extraCommandPatterns',
  ];
  const updates = {};
  for (const key of allowedKeys) {
    if (Object.prototype.hasOwnProperty.call(body, key)) updates[key] = body[key];
  }
  if ('guardMode' in updates) {
    const mode = String(updates.guardMode || '').trim().toLowerCase();
    if (!VALID_GUARD_MODES.includes(mode)) {
      return new Response(
        JSON.stringify({ error: `Invalid guardMode '${updates.guardMode}'. Expected ask, deny, or turbo.` }),
        { status: 400, contentType: 'application/json' }
      );
    }
  }
  for (const intKey of ['stopEditThreshold', 'reminderTurnInterval']) {
    if (intKey in updates) {
      const val = updates[intKey];
      if (typeof val === 'boolean' || typeof val !== 'number' || !Number.isInteger(val)) {
        return new Response(
          JSON.stringify({ error: `Invalid ${intKey}: expected an integer.` }),
          { status: 400, contentType: 'application/json' }
        );
      }
    }
  }
  for (const listKey of ['extraPathPatterns', 'extraCommandPatterns']) {
    if (listKey in updates) {
      const val = updates[listKey];
      if (!Array.isArray(val) || !val.every((x) => typeof x === 'string')) {
        return new Response(
          JSON.stringify({ error: `Invalid ${listKey}: expected an array of strings.` }),
          { status: 400, contentType: 'application/json' }
        );
      }
    }
  }
  const saved = saveConfig(DATA_DIR, updates);
  const state = await buildState(DATA_DIR);
  state.config = saved;
  return state;
}, 'POST');

app.api('/api/clear-cache', async () => {
  const removed = clearLocalCache(DATA_DIR);
  const state = await buildState(DATA_DIR);
  state.lastAction = `Cleared ${removed} cached file(s).`;
  return state;
}, 'POST');

app.run();
