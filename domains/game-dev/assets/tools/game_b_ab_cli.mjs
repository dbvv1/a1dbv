#!/usr/bin/env node
/**
 * game_b_ab_cli.mjs
 *
 * Zero-config isolated-desktop A/B recording CLI for MOBA-Like, FPS-LIke, and Star-Rush-Reborn.
 * Given baseline/candidate entry URLs and a genre scenario ID (moba_default | fps_default | racing_default),
 * runs identical real inputs on preserved baseline vs candidate builds, writes worst-frame / 3C diagnostics,
 * and exports a label-stripped shuffled double-blind packet (Sample A / Sample B).
 *
 * Offline self-test (all 3 genres in dry-run mode):
 *   node domains/game-dev/assets/tools/game_b_ab_cli.mjs --selftest
 *
 * Real isolated-desktop Playwright run (invoke inside run_workflow(lockGroup="gpu")):
 *   node domains/game-dev/assets/tools/game_b_ab_cli.mjs \
 *     --scenario moba_default \
 *     --baseline-url http://127.0.0.1:4173/ --baseline-id moba-prev \
 *     --candidate-url http://127.0.0.1:4174/ --candidate-id moba-cand \
 *     --playwright-module <path-to-playwright/index.mjs> \
 *     --out-dir <external-artifacts-dir>
 */

import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import {
  DEFAULT_INPUT_SCRIPTS,
  buildRacingInputScript,
  createPlaywrightIsolatedDriver,
  runIsolatedABRecording,
} from "./game_b_isolated_ab_recorder.mjs";

import { SCENARIO_CONTRACTS, auditMotionFrameRmse } from "./game_b_playable_ab_harness.mjs";
import {
  composeQuadMotionStripPng,
  computePngPairwiseRmse,
  computePngSkyInteriorBandPct,
} from "./game_b_dual_scene_webgl2_runner.mjs";

export const HORIZON_VISIBLE_SCENARIOS = new Set(["fps_default", "fps_3p_observer", "racing_default"]);

export function auditSkyDebandingSeries(pngBuffers, { scenarioId } = {}) {
  if (!HORIZON_VISIBLE_SCENARIOS.has(scenarioId)) {
    return { applicable: false, reason: "top_down_no_sky_dome", frameCount: 0 };
  }
  if (!Array.isArray(pngBuffers) || pngBuffers.length === 0) {
    return { applicable: true, frameCount: 0, meanPct: null, maxPct: null, frames: [] };
  }
  const frames = pngBuffers.map((buf) => computePngSkyInteriorBandPct(buf));
  const pcts = frames.map((f) => f.skyInteriorBandPct);
  const meanPct = Number((pcts.reduce((a, b) => a + b, 0) / pcts.length).toFixed(4));
  const maxPct = Number(Math.max(...pcts).toFixed(4));
  return {
    applicable: true,
    frameCount: frames.length,
    meanPct,
    maxPct,
    frames: pcts,
  };
}

const CAMERA_BY_SCENARIO = Object.freeze(
  Object.fromEntries(Object.entries(SCENARIO_CONTRACTS).map(([k, v]) => [k, v.requiredCameraMode])),
);

export const STATIC_MIME_TYPES = Object.freeze({
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json",
  ".ktx2": "image/ktx2",
  ".hdr": "application/octet-stream",
  ".wasm": "application/wasm",
  ".mp3": "audio/mpeg",
  ".ogg": "audio/ogg",
  ".wav": "audio/wav",
});

export function resolveStaticDistPath(rootDir, urlPathname) {
  const absRoot = path.resolve(rootDir);
  let decoded;
  try {
    decoded = decodeURIComponent(urlPathname || "/");
  } catch {
    return null;
  }
  const rel = decoded === "/" ? "index.html" : decoded.replace(/^\/+/, "");
  const candidate = path.resolve(absRoot, rel);
  if (candidate !== absRoot && !candidate.startsWith(absRoot + path.sep)) {
    return null;
  }
  return candidate;
}

export const WEB_DIST_SUBDIR_CANDIDATES = Object.freeze([
  "web-dist",
  "dist",
  "dist-web",
  "web/dist",
  "client/dist",
  "",
]);

/**
 * Resolves a read-only web static build root containing index.html.
 * Supports passing either the direct build folder (e.g. web-dist/ or dist/)
 * or a repository root (auto-detecting web-dist/ before dist/).
 */
export function resolveWebDistRoot(inputDir, existsFn = fs.existsSync) {
  if (!inputDir) return null;
  const absBase = path.resolve(inputDir);
  for (const sub of WEB_DIST_SUBDIR_CANDIDATES) {
    const candidateRoot = sub ? path.join(absBase, sub) : absBase;
    if (existsFn(path.join(candidateRoot, "index.html"))) {
      return candidateRoot;
    }
  }
  return existsFn(absBase) ? absBase : null;
}

const SOFTWARE_RENDERER_RE = /swiftshader|microsoft basic render driver|warp|llvmpipe|softpipe|mesa offscreen/i;

/**
 * Classifies WebGL UNMASKED_RENDERER_WEBGL to catch silent headless fallback to WARP/SwiftShader
 * (MOBA-Like R515 45ms bottleneck root-cause guard).
 */
export function validateWebGlRendererHealth(rendererString) {
  const raw = String(rendererString || "").trim();
  if (!raw) {
    return { ok: false, isHardware: false, isSoftwareOrWarp: false, warning: "missing_webgl_renderer_info", renderer: "" };
  }
  const isSoftwareOrWarp = SOFTWARE_RENDERER_RE.test(raw);
  return {
    ok: !isSoftwareOrWarp,
    isHardware: !isSoftwareOrWarp,
    isSoftwareOrWarp,
    warning: isSoftwareOrWarp ? `software_or_warp_renderer_detected:${raw}` : "",
    renderer: raw,
  };
}

/**
 * Generates a non-invasive read-only detached git worktree command plan to build the preserved
 * previous baseline without committing or mutating the active working tree (FPS-LIke R513 paradigm;
 * uses cmd.exe /c on Windows to avoid Node 22 EINVAL when spawning .cmd binaries directly).
 */
export function preparePreservedBaselineWorktreePlan({
  repoDir,
  baseRef = "HEAD",
  worktreeDir,
  buildCmd = "npm run build",
  platform = process.platform,
}) {
  if (!repoDir || !worktreeDir) {
    throw new Error("repoDir and worktreeDir are required");
  }
  const isWin = platform === "win32";
  const pathMod = isWin ? path.win32 : path.posix;
  const absRepo = pathMod.resolve(repoDir);
  const absWt = pathMod.resolve(worktreeDir);
  const srcNodeModules = pathMod.join(absRepo, "node_modules");
  const dstNodeModules = pathMod.join(absWt, "node_modules");
  const steps = [
    {
      phase: "add_worktree",
      cmd: "git",
      args: ["-C", absRepo, "worktree", "add", "--detach", absWt, baseRef],
    },
    isWin
      ? {
          phase: "link_node_modules",
          cmd: "cmd.exe",
          args: ["/c", "mklink", "/J", dstNodeModules, srcNodeModules],
        }
      : {
          phase: "link_node_modules",
          cmd: "ln",
          args: ["-s", srcNodeModules, dstNodeModules],
        },
    isWin
      ? {
          phase: "build_baseline",
          cmd: "cmd.exe",
          args: ["/c", buildCmd],
          cwd: absWt,
        }
      : {
          phase: "build_baseline",
          cmd: "sh",
          args: ["-c", buildCmd],
          cwd: absWt,
        },
  ];
  const cleanup = {
    phase: "remove_worktree",
    cmd: "git",
    args: ["-C", absRepo, "worktree", "remove", "--force", absWt],
  };
  return {
    ok: true,
    platform,
    nonInvasive: true,
    baseRef,
    worktreeDir: absWt,
    steps,
    cleanup,
  };
}

export async function createReadOnlyDistServer(distDir) {
  const absRoot = resolveWebDistRoot(distDir);
  if (!absRoot || !fs.existsSync(absRoot)) {
    throw new Error(`distDir does not exist: ${path.resolve(distDir)}`);
  }
  const server = http.createServer((req, res) => {
    const u = new URL(req.url || "/", "http://127.0.0.1");
    let target = resolveStaticDistPath(absRoot, u.pathname);
    if (!target) {
      res.writeHead(403);
      res.end("forbidden");
      return;
    }
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) {
      target = path.join(target, "index.html");
    }
    if (!fs.existsSync(target)) {
      const clientRoot = path.join(absRoot, "client");
      const clientTarget = fs.existsSync(clientRoot) ? resolveStaticDistPath(clientRoot, u.pathname) : null;
      if (clientTarget && fs.existsSync(clientTarget) && !fs.statSync(clientTarget).isDirectory()) {
        target = clientTarget;
      }
    }
    if (!fs.existsSync(target)) {
      const spaFallback = path.join(absRoot, "index.html");
      if (!path.extname(u.pathname) && fs.existsSync(spaFallback)) {
        target = spaFallback;
      } else {
        res.writeHead(404);
        res.end("not found");
        return;
      }
    }
    const ext = path.extname(target).toLowerCase();
    res.writeHead(200, { "Content-Type": STATIC_MIME_TYPES[ext] || "application/octet-stream" });
    fs.createReadStream(target).pipe(res);
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const addr = server.address();
  return {
    server,
    baseUrl: `http://127.0.0.1:${addr.port}`,
    close: () =>
      new Promise((resolve) => {
        server.close(() => resolve());
        if (typeof server.closeAllConnections === "function") {
          server.closeAllConnections();
        }
      }),
  };
}

function createDryRunDriver(outDir) {
  return {
    async launchIsolated(_cfg, buildSpec) {
      return { buildSpec, frames: [] };
    },
    async openEntry() {},
    async dispatchInput() {},
    async captureFrame(session, step, frameIndex) {
      return path.join(outDir, `${session.buildSpec.buildId}_${String(frameIndex).padStart(3, "0")}_${step.id}.png`);
    },
    async readTelemetry(session, step) {
      return {
        frameMs: session.buildSpec.buildId.includes("cand") ? 11.4 : 15.8,
        drawCalls: session.buildSpec.buildId.includes("cand") ? 88 : 132,
        signedResponseOk: true,
        hudOccluded: false,
        clippingOrBoneFight: false,
        defect: "",
        note: `${session.buildSpec.buildId}:${step.id}`,
      };
    },
    async close(session) {
      return { motionClipRef: `${session.buildSpec.buildId}_motion.webm` };
    },
  };
}

function splitUrl(fullUrl) {
  const u = new URL(fullUrl);
  return {
    baseUrl: `${u.protocol}//${u.host}`,
    entryPath: `${u.pathname || "/"}${u.search || ""}`,
  };
}

export function normalizeEntryQuery(queryString) {
  const raw = String(queryString || "").trim();
  if (!raw) return "";
  return raw.startsWith("?") ? raw : `?${raw}`;
}

export function parseDiagnosticsSummary(diagText) {
  const raw = String(diagText || "").trim();
  if (!raw) {
    return { format: "empty", drawCalls: null, fps: null, backend: null, ready: null, state: null, advancedTicks: null };
  }
  const braceIdx = raw.indexOf("{");
  if (braceIdx >= 0) {
    const jsonSlice = raw.slice(braceIdx);
    try {
      const obj = JSON.parse(jsonSlice);
      const rawDraws = obj.drawCalls ?? obj.draws ?? obj.render?.drawCalls ?? obj.perf?.drawCalls;
      const drawCalls = Number.isFinite(Number(rawDraws)) ? Number(rawDraws) : null;
      const fps = Number.isFinite(Number(obj.fps)) ? Number(obj.fps) : null;
      const rawAdv = obj.acceptance?.advancedTicks ?? obj.advancedTicks;
      const advancedTicks = Number.isFinite(Number(rawAdv)) ? Number(rawAdv) : null;
      return {
        format: "json",
        drawCalls,
        fps,
        backend: typeof obj.backend === "string" ? obj.backend : null,
        ready: typeof obj.ready === "boolean" ? obj.ready : null,
        state: typeof obj.state === "string" ? obj.state : null,
        advancedTicks,
      };
    } catch {
      // fall through to regex parser (handles truncated JSON snippets cleanly)
    }
  }
  const drawMatch = raw.match(/\bdraw(?:Calls|s)?[ \t]*(?:[:=]|[ \t])[ \t]*(\d+)/i);
  const fpsMatch = raw.match(/\bfps[ \t]*[:=]?[ \t]*(\d+(?:\.\d+)?)/i) || raw.match(/(\d+(?:\.\d+)?)[ \t]+fps\b/i);
  const stateMatch = raw.match(/\bState[ \t]+([a-zA-Z0-9_-]+)/);
  const advMatch = raw.match(/"advancedTicks"\s*:\s*(\d+)/);
  const backendMatch = raw.match(/"backend"\s*:\s*"([^"]+)"/);
  const readyMatch = raw.match(/"ready"\s*:\s*(true|false)/);
  const fpsVal = fpsMatch ? Number(fpsMatch[1]) : null;
  return {
    format: braceIdx >= 0 ? "json_partial" : "text",
    drawCalls: drawMatch ? Number(drawMatch[1]) : null,
    fps: Number.isFinite(fpsVal) ? fpsVal : null,
    backend: backendMatch ? backendMatch[1] : null,
    ready: readyMatch ? readyMatch[1] === "true" : null,
    state: stateMatch ? stateMatch[1] : null,
    advancedTicks: advMatch ? Number(advMatch[1]) : null,
  };
}

/**
 * Post-capture consistency & anti-false-positive auditor for AB reports (Batch-14 guard).
 * Catches stuck-ready states, cross-arm visual motion collapse (animated idle menus),
 * software renderers, console errors, and baseline-vs-candidate state divergence.
 */
export function auditCapturedABReport(
  report,
  { minCrossArmMotionRatio = 0.15, minActiveBaselineRmse = 8.0 } = {},
) {
  if (!report || typeof report !== "object") {
    return { ok: false, blockers: ["missing_report_object"], diagnostics: null };
  }
  const blockers = [];
  const waitStatus = report.samplingGuards?.readyTextWaitStatus;
  if (report.samplingGuards?.waitReadyText && waitStatus) {
    if (waitStatus.baseline?.matched === false) blockers.push("ready_state_mismatch:baseline");
    if (waitStatus.candidate?.matched === false) blockers.push("ready_state_mismatch:candidate");
  }
  const rh = report.rendererHealth;
  if (rh?.baseline && rh.baseline.ok === false) blockers.push("software_renderer:baseline");
  if (rh?.candidate && rh.candidate.ok === false) blockers.push("software_renderer:candidate");
  const ce = report.consoleErrors;
  if (ce && Number(ce.candidateCount || 0) > 0) blockers.push(`console_errors:candidate:${ce.candidateCount}`);

  const mBase = report.motionRmseAudit?.baseline;
  const mCand = report.motionRmseAudit?.candidate;
  if (mBase && mBase.ok === false) blockers.push("motion_frozen:baseline");
  if (mCand && mCand.ok === false) blockers.push("motion_frozen:candidate");
  let crossArmMotionRatio = null;
  if (mBase && mCand && Number.isFinite(mBase.meanRmse) && Number.isFinite(mCand.meanRmse)) {
    if (mBase.meanRmse >= minActiveBaselineRmse) {
      crossArmMotionRatio = Number((mCand.meanRmse / mBase.meanRmse).toFixed(4));
      if (crossArmMotionRatio < minCrossArmMotionRatio) {
        blockers.push(`motion_collapse_vs_baseline:${crossArmMotionRatio}`);
      }
    } else if (mCand.meanRmse >= minActiveBaselineRmse) {
      crossArmMotionRatio = Number((mBase.meanRmse / mCand.meanRmse).toFixed(4));
      if (crossArmMotionRatio < minCrossArmMotionRatio) {
        blockers.push(`baseline_motion_collapse:${crossArmMotionRatio}`);
      }
    }
  }

  const baseDiag = parseDiagnosticsSummary(report.baselineDiagnostics?.worstFrame?.note || "");
  const candDiag = parseDiagnosticsSummary(report.candidateDiagnostics?.worstFrame?.note || "");
  if (baseDiag.state && candDiag.state && baseDiag.state !== candDiag.state) {
    blockers.push(`diagnostic_state_mismatch:${baseDiag.state}_vs_${candDiag.state}`);
  }

  return {
    ok: blockers.length === 0,
    blockers,
    crossArmMotionRatio,
    diagnostics: { baseline: baseDiag, candidate: candDiag },
  };
}

/**
 * Compares pre-screenshot and post-screenshot lightweight state snapshots
 * (MOBA-Like R540 captureBracketedShot pattern) to catch 200-400ms async
 * screenshot vs 30Hz/60Hz simulation drift such as mid-shot player death.
 */
export function evaluateBracketedScreenshotState(beforeSnap, afterSnap) {
  if (!beforeSnap || !afterSnap || typeof beforeSnap !== "object" || typeof afterSnap !== "object") {
    return { applicable: false, consistent: true, driftReasons: [] };
  }
  const toAlive = (s) => {
    if (typeof s.dead === "boolean") return !s.dead;
    if (typeof s.alive === "boolean") return s.alive;
    if (Number.isFinite(Number(s.hp))) return Number(s.hp) > 0;
    return null;
  };
  const driftReasons = [];
  const beforeAlive = toAlive(beforeSnap);
  const afterAlive = toAlive(afterSnap);
  if (beforeAlive !== null && afterAlive !== null && beforeAlive !== afterAlive) {
    driftReasons.push(beforeAlive ? "alive_to_dead_mid_shot" : "dead_to_alive_mid_shot");
  }
  if (beforeSnap.state && afterSnap.state && String(beforeSnap.state) !== String(afterSnap.state)) {
    driftReasons.push(`state_changed_mid_shot:${beforeSnap.state}->${afterSnap.state}`);
  }
  if (typeof beforeSnap.ready === "boolean" && typeof afterSnap.ready === "boolean" && beforeSnap.ready !== afterSnap.ready) {
    driftReasons.push(`ready_changed_mid_shot:${beforeSnap.ready}->${afterSnap.ready}`);
  }
  return {
    applicable: beforeAlive !== null || Boolean(beforeSnap.state && afterSnap.state) || typeof beforeSnap.ready === "boolean",
    consistent: driftReasons.length === 0,
    driftReasons,
  };
}

export function buildCandidateExtendedScanPlan({
  scenarioId = "fps_3p_observer",
  ticks = 0,
  durationMs = 0,
  sampleIntervalMs = 500,
  tickRateHz = 60,
} = {}) {
  const safeTicks = Math.max(0, Math.floor(Number(ticks) || 0));
  const safeDurationMs = Math.max(
    0,
    Math.floor(Number(durationMs) || (safeTicks > 0 ? Math.round((safeTicks / Math.max(1, tickRateHz)) * 1000) : 0)),
  );
  const safeIntervalMs = Math.max(100, Math.min(5000, Math.floor(Number(sampleIntervalMs) || 500)));
  const enabled = safeDurationMs > 0;
  const sampleCount = enabled ? Math.max(1, Math.min(40, Math.ceil(safeDurationMs / safeIntervalMs))) : 0;
  return {
    enabled,
    candidateOnly: true,
    preservesAbStateHashParity: true,
    scenarioId,
    ticks: safeTicks,
    durationMs: safeDurationMs,
    sampleIntervalMs: safeIntervalMs,
    sampleCount,
  };
}

export async function runUnifiedGameBAB({
  scenario,
  baselineUrl = null,
  candidateUrl = null,
  baselineDistDir = null,
  candidateDistDir = null,
  distDir = null,
  entryQuery = "",
  baselineId = "baseline-v0",
  candidateId = "candidate-v1",
  outDir,
  playwrightModulePath = null,
  seed = "game-b-cli-seed",
  autoStartSelector = null,
  waitReadyText = "",
  waitReadyTimeoutMs = 15000,
  settleMs = 900,
  keyReleaseBeforeScreenshot = true,
  preReloadHpGuard = true,
  candidateExtendedTicks = 0,
  candidateExtendedMs = 0,
  candidateExtendedSampleMs = 500,
  racingThrottleMs = 0,
  racingCornerMs = 0,
  dryRun = false,
}) {
  if (!CAMERA_BY_SCENARIO[scenario]) {
    throw new Error(`Unsupported --scenario "${scenario}". Use: ${Object.keys(CAMERA_BY_SCENARIO).join(", ")}`);
  }
  const normalizedQuery = normalizeEntryQuery(entryQuery);
  const resolvedBaseDist = baselineDistDir || distDir || null;
  const resolvedCandDist = candidateDistDir || distDir || null;
  const hostedServers = [];
  const capturedConsoleErrors = { baseline: [], candidate: [] };
  const capturedGpuRenderers = { baseline: "", candidate: "" };
  const readyTextWaitStatus = { baseline: null, candidate: null };
  const bracketedShotAudit = {
    baseline: { totalShots: 0, inconsistentShots: 0, driftSamples: [] },
    candidate: { totalShots: 0, inconsistentShots: 0, driftSamples: [] },
  };
  const candidateExtendedPlan = buildCandidateExtendedScanPlan({
    scenarioId: scenario,
    ticks: candidateExtendedTicks,
    durationMs: candidateExtendedMs,
    sampleIntervalMs: candidateExtendedSampleMs,
  });
  let candidateExtendedScan = candidateExtendedPlan.enabled
    ? { ...candidateExtendedPlan, samples: [] }
    : null;
  try {
    let effBaseUrl = baselineUrl;
    let effCandUrl = candidateUrl;
    if (!effBaseUrl && resolvedBaseDist) {
      const srv = await createReadOnlyDistServer(resolvedBaseDist);
      hostedServers.push(srv);
      effBaseUrl = `${srv.baseUrl}/${normalizedQuery}`;
    }
    if (!effCandUrl && resolvedCandDist) {
      const srv = await createReadOnlyDistServer(resolvedCandDist);
      hostedServers.push(srv);
      effCandUrl = `${srv.baseUrl}/${normalizedQuery}`;
    }
    if (!effBaseUrl || !effCandUrl || !outDir) {
      throw new Error("(--baseline-url/--baseline-dist-dir), (--candidate-url/--candidate-dist-dir), and --out-dir are required");
    }

    const baseParts = splitUrl(effBaseUrl);
    const candParts = splitUrl(effCandUrl);
    if (baseParts.entryPath !== candParts.entryPath) {
      throw new Error(`Entry path mismatch: baseline=${baseParts.entryPath} vs candidate=${candParts.entryPath}`);
    }

    let driver;
    if (dryRun) {
      driver = createDryRunDriver(outDir);
    } else {
      if (!playwrightModulePath) {
        throw new Error("--playwright-module is required unless --dry-run is set");
      }
      fs.mkdirSync(outDir, { recursive: true });
      const videoDir = path.join(outDir, "videos");
      fs.mkdirSync(videoDir, { recursive: true });
      const pw = await import(pathToFileURL(path.resolve(playwrightModulePath)).href);
      const chromium = pw.chromium || pw.default?.chromium;
      const baseDriver = createPlaywrightIsolatedDriver(chromium, {
        screenshotDir: outDir,
        recordVideoDir: videoDir,
        writeScreenshots: true,
        telemetryExpression: () => {
          const custom =
            typeof window !== "undefined" && typeof window.__GAME_B_TELEMETRY__ === "function"
              ? window.__GAME_B_TELEMETRY__()
              : null;
          if (custom && typeof custom === "object" && Number.isFinite(custom.frameMs)) {
            return {
              ...custom,
              gpuRenderer: window.__GAME_B_GPU_RENDERER__ || custom.gpuRenderer || null,
            };
          }
          const raf = window.__GAME_B_RAF__ || { deltas: [] };
          const sorted = [...(raf.deltas || [])].filter((n) => Number.isFinite(n) && n > 0.5 && n < 500).sort((a, b) => a - b);
          const medianMs = sorted.length > 0 ? sorted[sorted.length >> 1] : 16.6;
          let diagText = "";
          try {
            const el = document.querySelector("#diagnostics, [data-diagnostics]");
            if (el) diagText = String(el.textContent || "").trim().slice(0, 2048);
          } catch {}
          let parsedDrawCalls = null;
          let parsedFps = null;
          const braceIdx = diagText.indexOf("{");
          if (braceIdx >= 0) {
            try {
              const obj = JSON.parse(diagText.slice(braceIdx));
              const rawDraws = obj.drawCalls ?? obj.draws ?? obj.render?.drawCalls ?? obj.perf?.drawCalls;
              if (Number.isFinite(Number(rawDraws))) parsedDrawCalls = Number(rawDraws);
              if (Number.isFinite(Number(obj.fps))) parsedFps = Number(obj.fps);
            } catch {}
          }
          if (parsedDrawCalls === null) {
            const drawMatch = diagText.match(/\bdraw(?:Calls|s)?[ \t]*(?:[:=]|[ \t])[ \t]*(\d+)/i);
            if (drawMatch) parsedDrawCalls = Number(drawMatch[1]);
          }
          if (parsedFps === null) {
            const fpsMatch = diagText.match(/\bfps[ \t]*[:=]?[ \t]*(\d+(?:\.\d+)?)/i) || diagText.match(/(\d+(?:\.\d+)?)[ \t]+fps\b/i);
            const fpsVal = fpsMatch ? Number(fpsMatch[1]) : null;
            if (Number.isFinite(fpsVal)) parsedFps = fpsVal;
          }
          const parsedFrameMs =
            sorted.length > 0
              ? Number(medianMs.toFixed(2))
              : parsedFps && parsedFps > 0
                ? Number((1000 / parsedFps).toFixed(2))
                : 16.6;
          return {
            frameMs: parsedFrameMs,
            drawCalls: parsedDrawCalls,
            signedResponseOk: true,
            hudOccluded: false,
            clippingOrBoneFight: false,
            gpuRenderer: window.__GAME_B_GPU_RENDERER__ || null,
            defect: "",
            note: (diagText ? diagText.slice(0, 180) : "") || `rafSamples=${sorted.length} gpu=${window.__GAME_B_GPU_RENDERER__ || "unknown"}`,
          };
        },
        waitReady: async (page, buildSpec) => {
          page.__gameBErrors = page.__gameBErrors || [];
          page.on("pageerror", (err) => page.__gameBErrors.push(String(err?.message || err)));
          page.on("console", (msg) => {
            if (msg.type() === "error") page.__gameBErrors.push(msg.text());
          });
          await page.waitForSelector("canvas", { timeout: 10000 }).catch(() => {});
          await page
            .waitForFunction(() => {
              const boot = document.querySelector("#boot");
              return !boot || boot.hasAttribute("hidden") || getComputedStyle(boot).display === "none";
            }, null, { timeout: 12000 })
            .catch(() => {});
          await page.evaluate(() => {
            if (!window.__GAME_B_RAF__) {
              const st = { last: performance.now(), deltas: [] };
              window.__GAME_B_RAF__ = st;
              const loop = (now) => {
                const dt = now - st.last;
                st.last = now;
                if (dt > 0 && dt < 500) {
                  st.deltas.push(dt);
                  if (st.deltas.length > 60) st.deltas.shift();
                }
                requestAnimationFrame(loop);
              };
              requestAnimationFrame(loop);
            }
            if (!window.__GAME_B_GPU_RENDERER__) {
              try {
                const probe = document.createElement("canvas");
                probe.width = 1;
                probe.height = 1;
                const gl = probe.getContext("webgl2") || probe.getContext("webgl");
                if (gl) {
                  const ext = gl.getExtension("WEBGL_debug_renderer_info");
                  window.__GAME_B_GPU_RENDERER__ = ext
                    ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || gl.getParameter(gl.RENDERER))
                    : String(gl.getParameter(gl.RENDERER));
                }
              } catch {}
            }
          }).catch(() => {});
          if (autoStartSelector) {
            const clickTimeout = Math.max(8000, Number(waitReadyTimeoutMs) || 15000);
            await page
              .waitForFunction(
                () => {
                  const ld = document.querySelector("#loading");
                  if (!ld) return true;
                  const cs = getComputedStyle(ld);
                  return ld.hidden || ld.classList.contains("done") || cs.display === "none" || cs.opacity === "0" || cs.pointerEvents === "none";
                },
                { timeout: clickTimeout },
              )
              .catch(() => {});
            await page.locator(autoStartSelector).first().waitFor({ state: "visible", timeout: clickTimeout }).catch(() => {});
            await page.locator(autoStartSelector).first().click({ timeout: clickTimeout }).catch(() => {});
          }
          if (waitReadyText) {
            const side = buildSpec?.buildId === baselineId ? "baseline" : "candidate";
            const readyTimeout = Math.max(1000, Number(waitReadyTimeoutMs) || 15000);
            let matched = await page
              .waitForFunction(
                (needle) => {
                  const el = document.querySelector("#diagnostics, [data-diagnostics]");
                  const txt = el ? String(el.textContent || "") : "";
                  return txt.includes(needle);
                },
                waitReadyText,
                { timeout: Math.min(readyTimeout, 5000) },
              )
              .then(() => true)
              .catch(() => false);
            if (!matched && autoStartSelector) {
              const stillVisible = await page.locator(autoStartSelector).first().isVisible().catch(() => false);
              if (stillVisible) {
                await page.locator(autoStartSelector).first().click({ timeout: 4000 }).catch(() => {});
              }
              matched = await page
                .waitForFunction(
                  (needle) => {
                    const el = document.querySelector("#diagnostics, [data-diagnostics]");
                    const txt = el ? String(el.textContent || "") : "";
                    return txt.includes(needle);
                  },
                  waitReadyText,
                  { timeout: Math.max(2000, readyTimeout - 5000) },
                )
                .then(() => true)
                .catch(() => false);
            }
            readyTextWaitStatus[side] = { expected: waitReadyText, matched };
          }
          await page.waitForTimeout(Math.max(200, Number(settleMs) || 900));
        },
      });
      const readBracketedState = async (page) => {
        if (!page) return null;
        return page
          .evaluate(() => {
            const deadAttr = document.documentElement?.getAttribute("data-player-dead") || document.body?.getAttribute("data-player-dead");
            const dead = deadAttr === "true" ? true : deadAttr === "false" ? false : null;
            const st = window.__GAME_B_STATE__?.() || window.fpsClient?.state?.() || null;
            const hp = st && Number.isFinite(Number(st.hp)) ? Number(st.hp) : null;
            const el = document.querySelector("#diagnostics, [data-diagnostics]");
            const diagText = el ? String(el.textContent || "").trim().slice(0, 512) : "";
            return { dead, hp, diagText };
          })
          .then((snap) => {
            if (!snap) return null;
            const parsed = parseDiagnosticsSummary(snap.diagText || "");
            return { dead: snap.dead, hp: snap.hp, state: parsed.state, ready: parsed.ready };
          })
          .catch(() => null);
      };
      driver = {
        ...baseDriver,
        async captureFrame(session, step, frameIndex) {
          if (keyReleaseBeforeScreenshot && session?.page?.keyboard) {
            for (const key of ["KeyW", "KeyA", "KeyS", "KeyD"]) {
              try { await session.page.keyboard.up(key); } catch {}
            }
          }
          const side = session?.buildSpec?.buildId === baselineId ? "baseline" : "candidate";
          const beforeSnap = await readBracketedState(session?.page);
          const frame = await baseDriver.captureFrame(session, step, frameIndex);
          const afterSnap = await readBracketedState(session?.page);
          const bracket = evaluateBracketedScreenshotState(beforeSnap, afterSnap);
          const bucket = bracketedShotAudit[side];
          bucket.totalShots += 1;
          if (!bracket.consistent) {
            bucket.inconsistentShots += 1;
            if (bucket.driftSamples.length < 5) {
              bucket.driftSamples.push({ frameIndex, stepId: step?.id || null, driftReasons: bracket.driftReasons });
            }
          }
          return frame;
        },
        async dispatchInput(session, step) {
          if (preReloadHpGuard && step?.id?.includes("reload") && session?.page) {
            await session.page.evaluate(() => {
              const st = window.__GAME_B_STATE__?.() || window.fpsClient?.state?.();
              if (st && typeof st.hp === "number" && st.hp <= 0 && typeof window.__GAME_B_RESTART_ROUND__ === "function") {
                window.__GAME_B_RESTART_ROUND__();
              }
            }).catch(() => {});
          }
          return baseDriver.dispatchInput(session, step);
        },
        async readTelemetry(session, step) {
          const tel = await baseDriver.readTelemetry(session, step);
          const side = session?.buildSpec?.buildId === baselineId ? "baseline" : "candidate";
          if (tel?.gpuRenderer && !capturedGpuRenderers[side]) {
            capturedGpuRenderers[side] = String(tel.gpuRenderer);
          }
          return tel;
        },
        async close(session) {
          const side = session?.buildSpec?.buildId === baselineId ? "baseline" : "candidate";
          if (side === "candidate" && candidateExtendedPlan.enabled && session?.page) {
            const samples = [];
            for (let s = 0; s < candidateExtendedPlan.sampleCount; s++) {
              await session.page.waitForTimeout(candidateExtendedPlan.sampleIntervalMs).catch(() => {});
              const snap = await session.page
                .evaluate(() => {
                  const el = document.querySelector("#diagnostics, [data-diagnostics]");
                  const txt = el ? String(el.textContent || "").trim().slice(0, 512) : "";
                  const custom =
                    typeof window.__GAME_B_TELEMETRY__ === "function" ? window.__GAME_B_TELEMETRY__() : null;
                  return { tMs: Math.round(performance.now()), diag: txt, custom };
                })
                .catch(() => null);
              if (snap) samples.push(snap);
            }
            candidateExtendedScan = {
              ...candidateExtendedPlan,
              samplesCaptured: samples.length,
              samples,
            };
          }
          if (Array.isArray(session?.page?.__gameBErrors)) {
            capturedConsoleErrors[side].push(...session.page.__gameBErrors);
          }
          return baseDriver.close(session);
        },
      };
    }

    const launchOpts = {
      headless: true,
      touchUserDesktop: false,
      viewport: { width: 1280, height: 720 },
      deviceScaleFactor: 1,
      args: [
        "--mute-audio",
        "--use-gl=angle",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--disable-background-timer-throttling",
      ],
    };

    const resolvedInputScript =
      scenario === "racing_default" && (racingThrottleMs !== 0 || racingCornerMs !== 0)
        ? buildRacingInputScript({
            sustainedThrottleMs: racingThrottleMs,
            cornerHoldMs: racingCornerMs,
          })
        : DEFAULT_INPUT_SCRIPTS[scenario];

    const result = await runIsolatedABRecording({
      scenarioId: scenario,
      baseline: {
        buildId: baselineId,
        baseUrl: baseParts.baseUrl,
        entryPath: baseParts.entryPath,
        cameraMode: CAMERA_BY_SCENARIO[scenario],
        evidencePath: outDir,
      },
      candidate: {
        buildId: candidateId,
        baseUrl: candParts.baseUrl,
        entryPath: candParts.entryPath,
        cameraMode: CAMERA_BY_SCENARIO[scenario],
        evidencePath: outDir,
      },
      inputScript: resolvedInputScript,
      launchOpts,
      driver,
      seed,
    });

    const samplingGuards = {
      keyReleaseBeforeScreenshot: Boolean(keyReleaseBeforeScreenshot),
      preReloadHpGuard: Boolean(preReloadHpGuard),
      hostedReadOnlyDist: hostedServers.length > 0,
      entryQuery: normalizedQuery,
      waitReadyText: waitReadyText || null,
      readyTextWaitStatus: waitReadyText ? readyTextWaitStatus : null,
      racingThrottleMs: Number(racingThrottleMs) || 0,
      racingCornerMs: Number(racingCornerMs) || 0,
      universalRafAndGpuProbe: true,
    };

    const rendererHealth = dryRun
      ? null
      : {
          baseline: validateWebGlRendererHealth(capturedGpuRenderers.baseline),
          candidate: validateWebGlRendererHealth(capturedGpuRenderers.candidate),
        };
    const consoleErrors = dryRun
      ? null
      : {
          baselineCount: capturedConsoleErrors.baseline.length,
          candidateCount: capturedConsoleErrors.candidate.length,
          baselineSample: capturedConsoleErrors.baseline.slice(0, 5),
          candidateSample: capturedConsoleErrors.candidate.slice(0, 5),
        };

    let motionRmseAudit = null;
    let skyDebandingAudit = null;
    let motionStrips = null;
    if (!dryRun) {
      const pickFour = (arr) => {
        if (arr.length < 4) return null;
        return [arr[0], arr[1], arr[Math.floor(arr.length / 2)], arr[arr.length - 1]];
      };
      const computeSeriesRmse = (prefix) => {
        const files = fs
          .readdirSync(outDir)
          .filter((f) => f.startsWith(`${prefix}_`) && f.endsWith(".png"))
          .sort()
          .map((f) => path.join(outDir, f));
        const buffers = files.map((f) => fs.readFileSync(f));
        const pairwiseRmse = [];
        for (let i = 1; i < buffers.length; i++) {
          pairwiseRmse.push(computePngPairwiseRmse(buffers[i - 1], buffers[i]));
        }
        return {
          files,
          buffers,
          audit: auditMotionFrameRmse({ framePairRmse: pairwiseRmse, minMotionRmse: 0.5 }),
        };
      };
      const baseSeries = computeSeriesRmse(baselineId);
      const candSeries = computeSeriesRmse(candidateId);
      motionRmseAudit = {
        baseline: baseSeries.audit,
        candidate: candSeries.audit,
      };
      const baseSky = auditSkyDebandingSeries(baseSeries.buffers, { scenarioId: scenario });
      const candSky = auditSkyDebandingSeries(candSeries.buffers, { scenarioId: scenario });
      skyDebandingAudit = baseSky.applicable
        ? {
            applicable: true,
            baseline: baseSky,
            candidate: candSky,
            meanDeltaPct:
              baseSky.meanPct !== null && candSky.meanPct !== null
                ? Number((candSky.meanPct - baseSky.meanPct).toFixed(4))
                : null,
            maxDeltaPct:
              baseSky.maxPct !== null && candSky.maxPct !== null
                ? Number((candSky.maxPct - baseSky.maxPct).toFixed(4))
                : null,
          }
        : { applicable: false, reason: baseSky.reason };
      const base4 = pickFour(baseSeries.files);
      const cand4 = pickFour(candSeries.files);
      if (base4 && cand4) {
        const blindDir = path.join(outDir, "blind_review");
        fs.mkdirSync(blindDir, { recursive: true });
        const baseStrip = composeQuadMotionStripPng(base4.map((f) => fs.readFileSync(f)));
        const candStrip = composeQuadMotionStripPng(cand4.map((f) => fs.readFileSync(f)));
        const sealed = result.blindPacket.sealedKey;
        const aPath = path.join(blindDir, `${scenario}_motion_sample_A.png`);
        const bPath = path.join(blindDir, `${scenario}_motion_sample_B.png`);
        fs.writeFileSync(aPath, sealed.A === "candidate" ? candStrip : baseStrip);
        fs.writeFileSync(bPath, sealed.B === "candidate" ? candStrip : baseStrip);
        motionStrips = { sampleA: aPath, sampleB: bPath, flipped: sealed.flipped };
      }
      const consistencyAudit = auditCapturedABReport({
        ...result,
        samplingGuards,
        rendererHealth,
        consoleErrors,
        motionRmseAudit,
      });
      const mergedBlockers = Array.from(
        new Set([...(result.gateDecision?.blockers || []), ...consistencyAudit.blockers]),
      );
      const mergedGateDecision = {
        ...result.gateDecision,
        canPromote: Boolean(result.gateDecision?.canPromote) && consistencyAudit.ok,
        blockers: mergedBlockers,
      };
      const effectiveOk = Boolean(result.ok) && consistencyAudit.ok;
      fs.writeFileSync(
        path.join(outDir, `${scenario}_ab_report.json`),
        JSON.stringify(
          {
            ...result,
            ok: effectiveOk,
            gateDecision: mergedGateDecision,
            samplingGuards,
            rendererHealth,
            consoleErrors,
            motionRmseAudit,
            bracketedShotAudit,
            consistencyAudit,
            skyDebandingAudit,
            candidateExtendedScan,
            motionStrips,
          },
          null,
          2,
        ),
        "utf8",
      );
      return {
        ok: effectiveOk,
        scenario,
        dryRun,
        samplingGuards,
        rendererHealth,
        consoleErrors,
        parityOk: result.parity.ok,
        baselineErrors: result.baselineDiagnostics.interactionErrors.length,
        candidateErrors: result.candidateDiagnostics.interactionErrors.length,
        candidateWorstFrame: result.candidateDiagnostics.worstFrame,
        motionRmseAudit,
        bracketedShotAudit,
        consistencyAudit,
        skyDebandingAudit,
        candidateExtendedScan,
        motionStrips,
        blindPacketId: result.blindPacket.packetId,
        flipped: result.blindPacket.sealedKey.flipped,
      };
    }

    return {
      ok: result.ok,
      scenario,
      dryRun,
      samplingGuards,
      rendererHealth,
      consoleErrors,
      parityOk: result.parity.ok,
      baselineErrors: result.baselineDiagnostics.interactionErrors.length,
      candidateErrors: result.candidateDiagnostics.interactionErrors.length,
      candidateWorstFrame: result.candidateDiagnostics.worstFrame,
      motionRmseAudit,
      skyDebandingAudit,
      candidateExtendedScan,
      motionStrips,
      blindPacketId: result.blindPacket.packetId,
      flipped: result.blindPacket.sealedKey.flipped,
    };
  } finally {
    for (const srv of hostedServers) {
      await srv.close();
    }
  }
}

export async function runSelfTest() {
  const genres = ["moba_default", "fps_default", "fps_3p_observer", "racing_default"];
  const results = [];
  for (const scenario of genres) {
    const res = await runUnifiedGameBAB({
      scenario,
      baselineUrl: `http://127.0.0.1:4173/${scenario}`,
      candidateUrl: `http://127.0.0.1:4174/${scenario}`,
      baselineId: `${scenario}-base`,
      candidateId: `${scenario}-cand`,
      outDir: "artifacts/dry-run-ab",
      dryRun: true,
    });
    if (!res.ok || !res.parityOk || res.candidateErrors !== 0 || !res.samplingGuards.keyReleaseBeforeScreenshot) {
      throw new Error(`CLI_SELFTEST_FAIL on ${scenario}`);
    }
    results.push({ scenario, packetId: res.blindPacketId, worstFrameMs: res.candidateWorstFrame.frameMs });
  }
  const safePath = resolveStaticDistPath("/tmp/dist", "/assets/hero.glb");
  const blockedPath = resolveStaticDistPath("/tmp/dist", "/../../etc/passwd");
  if (!safePath || blockedPath !== null || STATIC_MIME_TYPES[".glb"] !== "model/gltf-binary") {
    throw new Error("CLI_SELFTEST_FAIL: static dist path guard failed");
  }
  const fakeExists = (p) => p.endsWith(path.join("web-dist", "index.html"));
  const resolvedWebDist = resolveWebDistRoot("/tmp/fake-repo", fakeExists);
  if (!resolvedWebDist || !resolvedWebDist.endsWith("web-dist")) {
    throw new Error("CLI_SELFTEST_FAIL: resolveWebDistRoot failed to prefer web-dist/index.html");
  }
  const rmseCheck = auditMotionFrameRmse({ framePairRmse: [9.94, 14.2, 19.68], minMotionRmse: 1.0 });
  const frozenCheck = auditMotionFrameRmse({ framePairRmse: [0, 0, 0], minMotionRmse: 1.0 });
  if (!rmseCheck.ok || frozenCheck.ok) {
    throw new Error("CLI_SELFTEST_FAIL: auditMotionFrameRmse anti-freeze check failed");
  }
  const hwGpu = validateWebGlRendererHealth("ANGLE (NVIDIA, NVIDIA GeForce RTX 5070 Direct3D11 vs_5_0 ps_5_0)");
  const swGpu = validateWebGlRendererHealth("ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))");
  if (!hwGpu.ok || swGpu.ok || !swGpu.isSoftwareOrWarp) {
    throw new Error("CLI_SELFTEST_FAIL: validateWebGlRendererHealth failed");
  }
  const winPlan = preparePreservedBaselineWorktreePlan({
    repoDir: "C:\\workspace\\demo-game",
    worktreeDir: "C:\\workspace\\.wt-base",
    platform: "win32",
  });
  const posixPlan = preparePreservedBaselineWorktreePlan({
    repoDir: "/tmp/demo-game",
    worktreeDir: "/tmp/.wt-base",
    platform: "linux",
  });
  if (
    winPlan.steps[1].cmd !== "cmd.exe" ||
    winPlan.steps[2].cmd !== "cmd.exe" ||
    posixPlan.steps[1].cmd !== "ln" ||
    !winPlan.nonInvasive
  ) {
    throw new Error("CLI_SELFTEST_FAIL: preparePreservedBaselineWorktreePlan failed");
  }
  if (
    normalizeEntryQuery("tod=sunset&lighting=rebalanced") !== "?tod=sunset&lighting=rebalanced" ||
    normalizeEntryQuery("?a=1") !== "?a=1" ||
    normalizeEntryQuery("") !== ""
  ) {
    throw new Error("CLI_SELFTEST_FAIL: normalizeEntryQuery failed");
  }
  const diagJson = parseDiagnosticsSummary('{"ready":true,"backend":"three-webgl2","drawCalls":48,"fps":60}');
  const diagPrefixed = parseDiagnosticsSummary('Runtime diagnostics{"ready":true,"backend":"three-webgl2","render":{"drawCalls":70},"acceptance":{"advancedTicks":12}}');
  const diagTxt = parseDiagnosticsSummary("FPS 60 | Draw 198 | State running");
  const diagEmpty = parseDiagnosticsSummary("");
  if (
    diagJson.format !== "json" ||
    diagJson.drawCalls !== 48 ||
    diagJson.backend !== "three-webgl2" ||
    diagPrefixed.format !== "json" ||
    diagPrefixed.drawCalls !== 70 ||
    diagPrefixed.advancedTicks !== 12 ||
    diagTxt.drawCalls !== 198 ||
    diagTxt.fps !== 60 ||
    diagTxt.state !== "running" ||
    diagEmpty.format !== "empty"
  ) {
    throw new Error("CLI_SELFTEST_FAIL: parseDiagnosticsSummary failed");
  }
  const mobaSky = auditSkyDebandingSeries([], { scenarioId: "moba_default" });
  const fpsSkyEmpty = auditSkyDebandingSeries([], { scenarioId: "fps_default" });
  if (mobaSky.applicable !== false || fpsSkyEmpty.applicable !== true) {
    throw new Error("CLI_SELFTEST_FAIL: auditSkyDebandingSeries horizon applicability check failed");
  }
  const extOff = buildCandidateExtendedScanPlan({ ticks: 0 });
  const ext595 = buildCandidateExtendedScanPlan({ scenarioId: "fps_3p_observer", ticks: 595, sampleIntervalMs: 500 });
  if (
    extOff.enabled !== false ||
    ext595.enabled !== true ||
    ext595.candidateOnly !== true ||
    ext595.preservesAbStateHashParity !== true ||
    ext595.durationMs < 9500 ||
    ext595.sampleCount < 10
  ) {
    throw new Error("CLI_SELFTEST_FAIL: buildCandidateExtendedScanPlan check failed");
  }
  // AGENTS.md:55 regression — normal, known-failure (stuck ready + motion collapse), and missing-input cases
  const auditNormal = auditCapturedABReport({
    samplingGuards: { waitReadyText: "State running", readyTextWaitStatus: { baseline: { matched: true }, candidate: { matched: true } } },
    rendererHealth: { baseline: { ok: true }, candidate: { ok: true } },
    consoleErrors: { baselineCount: 0, candidateCount: 0 },
    motionRmseAudit: { baseline: { ok: true, meanRmse: 59.45 }, candidate: { ok: true, meanRmse: 57.97 } },
    baselineDiagnostics: { worstFrame: { note: "Draw 298 | State running" } },
    candidateDiagnostics: { worstFrame: { note: "Draw 198 | State running" } },
  });
  const auditStuckFail = auditCapturedABReport({
    samplingGuards: { waitReadyText: "State running", readyTextWaitStatus: { baseline: { matched: true }, candidate: { matched: false } } },
    rendererHealth: { baseline: { ok: true }, candidate: { ok: true } },
    consoleErrors: { baselineCount: 0, candidateCount: 0 },
    motionRmseAudit: { baseline: { ok: true, meanRmse: 61.051 }, candidate: { ok: true, meanRmse: 1.263 } },
    baselineDiagnostics: { worstFrame: { note: "Draw 299 | State running" } },
    candidateDiagnostics: { worstFrame: { note: "Draw 169 | State ready" } },
  });
  const auditMissing = auditCapturedABReport(null);
  const parsedMultiLine = parseDiagnosticsSummary("REBORN / Three.js WebGL 2\nFPS 60 | frame p95 16.7 ms\nDraw 198 | triangles 3110000\nState running");
  if (
    !auditNormal.ok ||
    auditStuckFail.ok ||
    !auditStuckFail.blockers.includes("ready_state_mismatch:candidate") ||
    !auditStuckFail.blockers.some((b) => b.startsWith("motion_collapse_vs_baseline:")) ||
    !auditStuckFail.blockers.includes("diagnostic_state_mismatch:running_vs_ready") ||
    auditMissing.ok ||
    !auditMissing.blockers.includes("missing_report_object") ||
    parsedMultiLine.fps !== 60 ||
    parsedMultiLine.drawCalls !== 198 ||
    parsedMultiLine.state !== "running"
  ) {
    throw new Error("CLI_SELFTEST_FAIL: auditCapturedABReport normal/failure/missing regression failed");
  }
  const bracketOk = evaluateBracketedScreenshotState(
    { dead: false, hp: 120, state: "running", ready: true },
    { dead: false, hp: 90, state: "running", ready: true },
  );
  const bracketMidShotDeath = evaluateBracketedScreenshotState(
    { dead: false, hp: 10, state: "running", ready: true },
    { dead: true, hp: 0, state: "dead", ready: true },
  );
  const bracketMissing = evaluateBracketedScreenshotState(null, { dead: false });
  if (
    !bracketOk.consistent ||
    !bracketOk.applicable ||
    bracketMidShotDeath.consistent ||
    !bracketMidShotDeath.driftReasons.includes("alive_to_dead_mid_shot") ||
    !bracketMidShotDeath.driftReasons.includes("state_changed_mid_shot:running->dead") ||
    bracketMissing.applicable !== false ||
    !bracketMissing.consistent
  ) {
    throw new Error("CLI_SELFTEST_FAIL: evaluateBracketedScreenshotState regression failed");
  }
  const sustainedRace = await runUnifiedGameBAB({
    scenario: "racing_default",
    baselineUrl: "http://127.0.0.1:4173/racing_default",
    candidateUrl: "http://127.0.0.1:4174/racing_default",
    baselineId: "race-sustained-base",
    candidateId: "race-sustained-cand",
    outDir: "artifacts/dry-run-ab",
    racingThrottleMs: 2400,
    racingCornerMs: 900,
    dryRun: true,
  });
  if (
    !sustainedRace.ok ||
    !sustainedRace.parityOk ||
    sustainedRace.samplingGuards.racingThrottleMs !== 2400 ||
    sustainedRace.samplingGuards.racingCornerMs !== 900
  ) {
    throw new Error("CLI_SELFTEST_FAIL: racingThrottleMs sustained dry-run regression failed");
  }
  let invalidRaceThrew = false;
  try {
    await runUnifiedGameBAB({
      scenario: "racing_default",
      baselineUrl: "http://127.0.0.1:4173/racing_default",
      candidateUrl: "http://127.0.0.1:4174/racing_default",
      outDir: "artifacts/dry-run-ab",
      racingThrottleMs: -100,
      dryRun: true,
    });
  } catch {
    invalidRaceThrew = true;
  }
  if (!invalidRaceThrew) {
    throw new Error("CLI_SELFTEST_FAIL: negative racingThrottleMs must be rejected");
  }
  const parsedMixed = parseAbCliArgs([
    "--scenario=moba_default",
    "--baseline-url",
    "http://127.0.0.1:4173/",
    "--candidate-url=http://127.0.0.1:4174/",
    "--out-dir=artifacts/ab-mixed",
    "--dry-run",
  ]);
  if (
    parsedMixed.values["--scenario"] !== "moba_default" ||
    parsedMixed.values["--baseline-url"] !== "http://127.0.0.1:4173/" ||
    parsedMixed.values["--candidate-url"] !== "http://127.0.0.1:4174/" ||
    parsedMixed.values["--out-dir"] !== "artifacts/ab-mixed" ||
    parsedMixed.flags["--dry-run"] !== true
  ) {
    throw new Error("CLI_SELFTEST_FAIL: parseAbCliArgs mixed --flag=value and --flag value failed");
  }
  let unknownFlagThrew = false;
  try {
    parseAbCliArgs(["--mode=5v5", "--scenario=moba_default"]);
  } catch (err) {
    unknownFlagThrew = /unknown_cli_flag:--mode/.test(String(err?.message || err));
  }
  if (!unknownFlagThrew) {
    throw new Error("CLI_SELFTEST_FAIL: unknown --mode=5v5 flag must throw instead of silent fallback");
  }
  let missingValEqThrew = false;
  let missingValDanglingThrew = false;
  try {
    parseAbCliArgs(["--scenario="]);
  } catch (err) {
    missingValEqThrew = /missing_cli_flag_value:--scenario/.test(String(err?.message || err));
  }
  try {
    parseAbCliArgs(["--scenario", "--dry-run"]);
  } catch (err) {
    missingValDanglingThrew = /missing_cli_flag_value:--scenario/.test(String(err?.message || err));
  }
  if (!missingValEqThrew || !missingValDanglingThrew) {
    throw new Error("CLI_SELFTEST_FAIL: empty or dangling CLI flag value must throw");
  }
  return { ok: true, passed: results.length + 17, results };
}

export const AB_CLI_VALUE_FLAGS = new Set([
  "--audit-report",
  "--scenario",
  "--baseline-url",
  "--candidate-url",
  "--baseline-dist-dir",
  "--candidate-dist-dir",
  "--dist-dir",
  "--entry-query",
  "--baseline-id",
  "--candidate-id",
  "--out-dir",
  "--playwright-module",
  "--seed",
  "--auto-start-selector",
  "--wait-ready-text",
  "--wait-ready-timeout-ms",
  "--settle-ms",
  "--candidate-extended-ticks",
  "--candidate-extended-ms",
  "--candidate-extended-sample-ms",
  "--racing-throttle-ms",
  "--racing-corner-ms",
]);

export const AB_CLI_BOOL_FLAGS = new Set([
  "--help",
  "-h",
  "--selftest",
  "--no-key-release-before-screenshot",
  "--no-pre-reload-hp-guard",
  "--dry-run",
]);

/**
 * Strict CLI argument parser supporting both `--flag value` and `--flag=value`.
 * Rejects unknown flags, empty/missing values, and unexpected values on boolean flags
 * to prevent silent fallback to default modes (e.g. MOBA-Like R610 `--mode=5v5` trap).
 */
export function parseAbCliArgs(argv) {
  const args = Array.isArray(argv) ? argv : [];
  const values = Object.create(null);
  const flags = Object.create(null);
  for (let i = 0; i < args.length; i += 1) {
    const raw = String(args[i] ?? "");
    if (!raw.startsWith("-")) {
      throw new Error(`unexpected_positional_arg:${raw}`);
    }
    const eqIdx = raw.indexOf("=");
    const flag = eqIdx >= 0 ? raw.slice(0, eqIdx) : raw;
    const inlineVal = eqIdx >= 0 ? raw.slice(eqIdx + 1) : null;
    if (AB_CLI_BOOL_FLAGS.has(flag)) {
      if (eqIdx >= 0) {
        throw new Error(`unexpected_cli_flag_value:${flag}`);
      }
      flags[flag] = true;
      continue;
    }
    if (AB_CLI_VALUE_FLAGS.has(flag)) {
      if (eqIdx >= 0) {
        if (inlineVal.length === 0) {
          throw new Error(`missing_cli_flag_value:${flag}`);
        }
        values[flag] = inlineVal;
      } else {
        const next = i + 1 < args.length ? String(args[i + 1]) : "";
        if (!next || next.startsWith("--")) {
          throw new Error(`missing_cli_flag_value:${flag}`);
        }
        values[flag] = next;
        i += 1;
      }
      continue;
    }
    throw new Error(`unknown_cli_flag:${flag}`);
  }
  return { values, flags };
}

const isMain =
  typeof process !== "undefined" &&
  process.argv[1] &&
  path.resolve(fileURLToPath(import.meta.url)) === path.resolve(process.argv[1]);

if (isMain) {
  let parsed;
  try {
    parsed = parseAbCliArgs(process.argv.slice(2));
  } catch (e) {
    console.error(JSON.stringify({ ok: false, error: e.message || String(e) }));
    process.exit(2);
  }
  const getArg = (flag) => (flag in parsed.values ? parsed.values[flag] : null);
  const hasFlag = (flag) => Boolean(parsed.flags[flag]);

  if (hasFlag("--help") || hasFlag("-h")) {
    console.log(
      [
        "Usage: node game_b_ab_cli.mjs [options] (supports --flag value and --flag=value)",
        "Modes:",
        "  --selftest                    Run 21 pure-Node offline regression checks",
        "  --audit-report <file.json>    Audit an existing captured A/B report JSON",
        "Key Options:",
        "  --scenario <id>               moba_default | fps_default | racing_default",
        "  --baseline-url <url>          Preserved baseline HTTP URL",
        "  --candidate-url <url>         Candidate HTTP URL",
        "  --out-dir <dir>               Output directory for PNGs, reports & blind packet",
        "  --playwright-module <path>    Path to playwright/index.mjs",
        "  --dry-run                     Run deterministic dry-run without browser",
      ].join("\n"),
    );
    process.exit(0);
  } else if (hasFlag("--selftest")) {
    runSelfTest()
      .then((r) => console.log(JSON.stringify(r)))
      .catch((e) => {
        console.error(e);
        process.exit(1);
      });
  } else if (getArg("--audit-report") !== null) {
    const reportPath = getArg("--audit-report");
    if (!reportPath || !fs.existsSync(reportPath)) {
      console.error(JSON.stringify({ ok: false, blockers: ["missing_report_file"] }));
      process.exit(1);
    }
    const rawReport = JSON.parse(fs.readFileSync(reportPath, "utf8"));
    const audit = auditCapturedABReport(rawReport);
    console.log(JSON.stringify(audit, null, 2));
    process.exit(audit.ok ? 0 : 1);
  } else {
    runUnifiedGameBAB({
      scenario: getArg("--scenario"),
      baselineUrl: getArg("--baseline-url"),
      candidateUrl: getArg("--candidate-url"),
      baselineDistDir: getArg("--baseline-dist-dir"),
      candidateDistDir: getArg("--candidate-dist-dir"),
      distDir: getArg("--dist-dir"),
      entryQuery: getArg("--entry-query") || "",
      baselineId: getArg("--baseline-id") || "baseline-v0",
      candidateId: getArg("--candidate-id") || "candidate-v1",
      outDir: getArg("--out-dir"),
      playwrightModulePath: getArg("--playwright-module"),
      seed: getArg("--seed") || "game-b-cli-seed",
      autoStartSelector: getArg("--auto-start-selector"),
      waitReadyText: getArg("--wait-ready-text") || "",
      waitReadyTimeoutMs: getArg("--wait-ready-timeout-ms") ? Number(getArg("--wait-ready-timeout-ms")) : 15000,
      settleMs: getArg("--settle-ms") ? Number(getArg("--settle-ms")) : 900,
      keyReleaseBeforeScreenshot: !hasFlag("--no-key-release-before-screenshot"),
      preReloadHpGuard: !hasFlag("--no-pre-reload-hp-guard"),
      candidateExtendedTicks: getArg("--candidate-extended-ticks") ? Number(getArg("--candidate-extended-ticks")) : 0,
      candidateExtendedMs: getArg("--candidate-extended-ms") ? Number(getArg("--candidate-extended-ms")) : 0,
      candidateExtendedSampleMs: getArg("--candidate-extended-sample-ms") ? Number(getArg("--candidate-extended-sample-ms")) : 500,
      racingThrottleMs: getArg("--racing-throttle-ms") ? Number(getArg("--racing-throttle-ms")) : 0,
      racingCornerMs: getArg("--racing-corner-ms") ? Number(getArg("--racing-corner-ms")) : 0,
      dryRun: hasFlag("--dry-run"),
    })
      .then((r) => {
        console.log(JSON.stringify(r, null, 2));
        process.exit(r.ok ? 0 : 1);
      })
      .catch((e) => {
        console.error(e.message || e);
        process.exit(1);
      });
  }
}
