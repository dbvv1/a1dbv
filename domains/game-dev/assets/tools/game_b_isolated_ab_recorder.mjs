#!/usr/bin/env node
/**
 * game_b_isolated_ab_recorder.mjs
 *
 * Reusable zero-dependency ESM isolated-desktop A/B recorder adapter for Game Track B:
 * 1) Representative default-entry real-input scripts for MOBA, FPS, and Racing.
 * 2) Strict isolated-desktop browser launch guard (headless, ephemeral profile, 16:9 >=1280x720,
 *    never touching user pointer, active desktop windows, or personal browser profiles).
 * 3) Pluggable Playwright-compatible driver factory + dual-build same-input/same-camera/same-scale
 *    recording loop wired directly into game_b_playable_ab_harness.mjs (parity -> diagnostics ->
 *    label-stripped shuffled double-blind packet + promotion/plateau gate).
 *
 * Run offline self-test:
 *   node domains/game-dev/assets/tools/game_b_isolated_ab_recorder.mjs --selftest
 */

import crypto from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  SCENARIO_CONTRACTS,
  validateABRecordingParity,
  extractPlayableDiagnostics,
  createShuffledBlindPacket,
  verifyBlindReviewAttestation,
} from "./game_b_playable_ab_harness.mjs";

export const DEFAULT_INPUT_SCRIPTS = Object.freeze({
  moba_default: Object.freeze([
    Object.freeze({ id: "moba_01_lane_move", phase: "laning", action: "mouse_right_click", x: 0.62, y: 0.46, holdMs: 120, capture: true }),
    Object.freeze({ id: "moba_02_lane_poke", phase: "laning", action: "key_tap", key: "KeyQ", holdMs: 80, capture: true }),
    Object.freeze({ id: "moba_03_skirmish_engage", phase: "multi_unit_skirmish", action: "key_combo", keys: ["KeyW", "KeyE"], holdMs: 180, capture: true }),
    Object.freeze({ id: "moba_04_skirmish_ult", phase: "multi_unit_skirmish", action: "key_tap", key: "KeyR", holdMs: 100, capture: true }),
    Object.freeze({ id: "moba_05_death_state", phase: "death", action: "wait_sim", durationMs: 450, capture: true }),
    Object.freeze({ id: "moba_06_respawn_return", phase: "respawn_return", action: "mouse_right_click", x: 0.54, y: 0.5, holdMs: 160, capture: true }),
  ]),
  fps_default: Object.freeze([
    Object.freeze({ id: "fps_01_locomotion", phase: "locomotion", action: "key_hold", key: "KeyW", holdMs: 400, capture: true }),
    Object.freeze({ id: "fps_02_stop_turn", phase: "stop_turn", action: "mouse_delta", dx: 140, dy: 0, holdMs: 120, capture: true }),
    Object.freeze({ id: "fps_03_pitch_up", phase: "pitch_up_down", action: "mouse_delta", dx: 0, dy: -90, expectedPitchSign: 1, holdMs: 100, capture: true }),
    Object.freeze({ id: "fps_04_pitch_down", phase: "pitch_up_down", action: "mouse_delta", dx: 0, dy: 110, expectedPitchSign: -1, holdMs: 100, capture: true }),
    Object.freeze({ id: "fps_05_camera_toggle", phase: "camera_toggle", action: "key_tap", key: "KeyV", holdMs: 80, capture: true }),
    Object.freeze({ id: "fps_06_fire_reload_interrupt", phase: "fire_reload_interrupt_recover", action: "key_sequence", sequence: ["MouseLeft", "KeyR", "ShiftLeft", "MouseLeft"], holdMs: 260, capture: true }),
  ]),
  fps_3p_observer: Object.freeze([
    Object.freeze({ id: "obs_01_locomotion", phase: "locomotion", action: "key_hold", key: "KeyW", holdMs: 400, capture: true }),
    Object.freeze({ id: "obs_02_stop_turn", phase: "stop_turn", action: "mouse_delta", dx: 140, dy: 0, holdMs: 120, capture: true }),
    Object.freeze({ id: "obs_03_pitch_up", phase: "pitch_up", action: "mouse_delta", dx: 0, dy: -90, expectedPitchSign: 1, holdMs: 100, capture: true }),
    Object.freeze({ id: "obs_04_pitch_down", phase: "pitch_down", action: "mouse_delta", dx: 0, dy: 110, expectedPitchSign: -1, holdMs: 100, capture: true }),
    Object.freeze({ id: "obs_05_fire_recoil", phase: "fire_recoil", action: "key_sequence", sequence: ["MouseLeft", "MouseLeft"], holdMs: 160, capture: true }),
    Object.freeze({ id: "obs_06_reload_recover", phase: "reload_recover", action: "key_sequence", sequence: ["KeyR"], holdMs: 260, capture: true }),
  ]),
  racing_default: Object.freeze([
    Object.freeze({ id: "race_01_tap_left", phase: "tap_left_right", action: "key_hold", key: "KeyA", holdMs: 110, expectedSteerSign: -1, capture: true }),
    Object.freeze({ id: "race_02_tap_right", phase: "tap_left_right", action: "key_hold", key: "KeyD", holdMs: 110, expectedSteerSign: 1, capture: true }),
    Object.freeze({ id: "race_03_chained_corners", phase: "chained_corners", action: "key_sequence", sequence: ["KeyW+KeyA", "KeyW+KeyD"], holdMs: 420, capture: true }),
    Object.freeze({ id: "race_04_recenter", phase: "recenter", action: "key_hold", key: "KeyW", holdMs: 280, capture: true }),
    Object.freeze({ id: "race_05_spinout_recovery", phase: "spinout_recovery", action: "key_sequence", sequence: ["Space+KeyA", "KeyW+KeyD"], holdMs: 360, capture: true }),
  ]),
});

/**
 * Builds a deterministic racing_default input script.
 * When sustainedThrottleMs and cornerHoldMs are 0 (default), returns DEFAULT_INPUT_SCRIPTS.racing_default verbatim.
 * When sustainedThrottleMs > 0 (e.g. 2400ms), prepends a sustained full-throttle launch step and scales
 * chained-corner / recenter hold durations so racing A/B captures cover high-speed dynamics (curbs, slip, recenter)
 * rather than launch-only frames.
 */
export function buildRacingInputScript({ sustainedThrottleMs = 0, cornerHoldMs = 0 } = {}) {
  const throttle = Number(sustainedThrottleMs ?? 0);
  const corner = Number(cornerHoldMs ?? 0);
  if (!Number.isFinite(throttle) || throttle < 0 || throttle > 15000) {
    throw new Error(`Invalid sustainedThrottleMs (${sustainedThrottleMs}): expected 0..15000`);
  }
  if (!Number.isFinite(corner) || corner < 0 || corner > 10000) {
    throw new Error(`Invalid cornerHoldMs (${cornerHoldMs}): expected 0..10000`);
  }
  if (throttle === 0 && corner === 0) {
    return DEFAULT_INPUT_SCRIPTS.racing_default;
  }
  const base = DEFAULT_INPUT_SCRIPTS.racing_default;
  const effCornerMs = corner > 0 ? Math.round(corner) : Math.max(420, Math.min(2000, Math.round(throttle * 0.45)));
  const effRecenterMs = throttle > 0 ? Math.max(280, Math.min(2000, Math.round(throttle * 0.5))) : 280;
  const steps = [];
  if (throttle > 0) {
    steps.push(
      Object.freeze({
        id: "race_00_sustained_launch",
        phase: "recenter",
        action: "key_hold",
        key: "KeyW",
        holdMs: Math.round(throttle),
        capture: true,
      }),
    );
  }
  for (const step of base) {
    if (step.id === "race_03_chained_corners") {
      steps.push(Object.freeze({ ...step, holdMs: effCornerMs }));
    } else if (step.id === "race_04_recenter") {
      steps.push(Object.freeze({ ...step, holdMs: effRecenterMs }));
    } else {
      steps.push(step);
    }
  }
  return Object.freeze(steps);
}

function canonicalizeValue(val) {
  if (Array.isArray(val)) {
    return val.map(canonicalizeValue);
  }
  if (val && typeof val === "object") {
    const sorted = {};
    for (const key of Object.keys(val).sort()) {
      sorted[key] = canonicalizeValue(val[key]);
    }
    return sorted;
  }
  return val;
}

/**
 * Computes a deterministic SHA-256 hash of a real-input script regardless of object key order.
 */
export function computeInputScriptHash(script) {
  if (!Array.isArray(script) || script.length === 0) {
    throw new Error("inputScript must be a non-empty array");
  }
  const canonical = JSON.stringify(canonicalizeValue(script));
  return crypto.createHash("sha256").update(canonical).digest("hex");
}

/**
 * Enforces strict isolated-desktop browser launch rules so A/B recording never touches
 * the user's active desktop, mouse pointer, windows, or personal browser profiles.
 */
export function assertIsolatedBrowserLaunchConfig(launchOpts = {}) {
  const errors = [];
  if (launchOpts.headless !== true) {
    errors.push("headless_must_be_true_for_isolated_desktop");
  }
  if (launchOpts.touchUserDesktop !== false) {
    errors.push("touchUserDesktop_must_be_explicitly_false");
  }
  if (launchOpts.userDataDir) {
    const dirStr = String(launchOpts.userDataDir);
    if (launchOpts.ephemeralProfile !== true) {
      errors.push("persistent_user_data_dir_forbidden");
    }
    if (/AppData|User Data|Default|Library\/Application Support\/Google\/Chrome/i.test(dirStr)) {
      errors.push("personal_browser_profile_path_forbidden");
    }
  }

  const vp = launchOpts.viewport;
  if (!vp || typeof vp.width !== "number" || typeof vp.height !== "number") {
    errors.push("missing_viewport_dimensions");
  } else {
    if (vp.width < 1280 || vp.height < 720) {
      errors.push(`viewport_below_720p:${vp.width}x${vp.height}`);
    }
    const aspect = vp.width / Math.max(1, vp.height);
    if (Math.abs(aspect - 16 / 9) > 0.02) {
      errors.push(`viewport_not_16_9:${aspect.toFixed(3)}`);
    }
  }

  const dpr = launchOpts.deviceScaleFactor ?? 1;
  if (dpr !== 1) {
    errors.push(`deviceScaleFactor_must_be_1:${dpr}`);
  }

  const normalizedConfig = {
    headless: true,
    touchUserDesktop: false,
    ephemeralProfile: true,
    viewport: vp ? { width: vp.width, height: vp.height } : null,
    deviceScaleFactor: 1,
    args: Array.isArray(launchOpts.args)
      ? [...launchOpts.args]
      : [
          "--mute-audio",
          "--disable-background-timer-throttling",
          "--disable-renderer-backgrounding",
        ],
  };

  return { ok: errors.length === 0, errors, normalizedConfig };
}

/**
 * Audits recorded frame telemetry for silent software-renderer fallback (e.g. SwiftShader/llvmpipe)
 * and rAF input-hold starvation (`frameMs >= holdMs`), preventing slow software-rendered smoke runs
 * from being misclassified as product gameplay failures (absorbed from FPS-LIke R584/R585).
 */
export function auditRendererAndInputHoldHealth(frames, opts = {}) {
  const list = Array.isArray(frames) ? frames : [];
  const requireHardwareGpu = opts.requireHardwareGpu === true;
  const maxFrameToHoldRatio =
    Number.isFinite(Number(opts.maxFrameToHoldRatio)) && Number(opts.maxFrameToHoldRatio) > 0
      ? Number(opts.maxFrameToHoldRatio)
      : 1.0;
  const softwarePattern = /swiftshader|llvmpipe|lavapipe|software|basic render driver|warp/i;

  const softwareRenderers = new Set();
  const starvedSteps = [];
  const errors = [];
  const warnings = [];
  let isSoftwareRenderer = false;

  for (const frame of list) {
    if (!frame || typeof frame !== "object") continue;
    const rendererStr = frame.gpuRenderer ? String(frame.gpuRenderer) : "";
    const cls = frame.rendererClass ? String(frame.rendererClass).toLowerCase() : "";
    const frameIsSoftware = cls === "software" || (rendererStr.length > 0 && softwarePattern.test(rendererStr));
    if (frameIsSoftware) {
      isSoftwareRenderer = true;
      softwareRenderers.add(rendererStr || "software");
    }
    const holdMs = Number(frame.holdMs ?? 0);
    const frameMs = Number(frame.frameMs ?? 0);
    if (Number.isFinite(holdMs) && holdMs > 0 && Number.isFinite(frameMs) && frameMs >= holdMs * maxFrameToHoldRatio) {
      const entry = {
        stepId: frame.stepId || `frame_${frame.index ?? 0}`,
        phase: frame.phase || "unknown",
        holdMs,
        frameMs,
        isSoftwareRenderer: frameIsSoftware,
      };
      starvedSteps.push(entry);
      const tag = `${entry.stepId}(${Math.round(frameMs)}ms>=${Math.round(holdMs)}ms)`;
      if (frameIsSoftware) {
        errors.push(`input_hold_starved_by_software_raf:${tag}`);
      } else {
        warnings.push(`input_hold_starved_by_slow_raf:${tag}`);
      }
    }
  }

  if (isSoftwareRenderer && requireHardwareGpu) {
    errors.unshift(`software_renderer_fallback:${[...softwareRenderers].join("|")}`);
  }

  return {
    ok: errors.length === 0,
    isSoftwareRenderer,
    softwareRenderers: [...softwareRenderers],
    starvedSteps,
    errors,
    warnings,
  };
}

/**
 * Adapts a Playwright chromium launcher (e.g. `import { chromium } from 'playwright'`)
 * into the isolated-desktop recorder driver interface.
 */
export function createPlaywrightIsolatedDriver(playwrightChromium, opts = {}) {
  if (!playwrightChromium || typeof playwrightChromium.launch !== "function") {
    throw new Error("playwrightChromium.launch is required");
  }
  const telemetryFn =
    opts.telemetryExpression ||
    (() => (typeof window !== "undefined" && typeof window.__GAME_B_TELEMETRY__ === "function"
      ? window.__GAME_B_TELEMETRY__()
      : {}));

  return {
    async launchIsolated(normalizedConfig, buildSpec) {
      const browser = await playwrightChromium.launch({
        headless: true,
        args: normalizedConfig.args,
      });
      const context = await browser.newContext({
        viewport: normalizedConfig.viewport,
        deviceScaleFactor: 1,
        recordVideo: opts.recordVideoDir ? { dir: opts.recordVideoDir, size: normalizedConfig.viewport } : undefined,
      });
      const page = await context.newPage();
      return { browser, context, page, buildSpec };
    },
    async openEntry(session, buildSpec) {
      const targetUrl = `${String(buildSpec.baseUrl || "").replace(/\/$/, "")}${buildSpec.entryPath}`;
      await session.page.goto(targetUrl, { waitUntil: "domcontentloaded" });
      if (typeof opts.waitReady === "function") {
        await opts.waitReady(session.page, buildSpec);
      }
    },
    async dispatchInput(session, step) {
      const { page } = session;
      if (step.action === "key_tap" && step.key) {
        await page.keyboard.press(step.key, { delay: step.holdMs || 50 });
      } else if (step.action === "key_hold" && step.key) {
        await page.keyboard.down(step.key);
        await page.waitForTimeout(step.holdMs || 120);
        await page.keyboard.up(step.key);
      } else if (step.action === "key_combo" && Array.isArray(step.keys) && step.keys.length > 0) {
        const keys = step.keys.map((k) => String(k || "").trim()).filter(Boolean);
        for (const k of keys) {
          await page.keyboard.down(k);
        }
        await page.waitForTimeout(step.holdMs || 120);
        for (let i = keys.length - 1; i >= 0; i -= 1) {
          await page.keyboard.up(keys[i]);
        }
      } else if (step.action === "key_sequence" && Array.isArray(step.sequence) && step.sequence.length > 0) {
        const perStepMs = Math.max(40, Math.floor((step.holdMs || 200) / step.sequence.length));
        const vp = page.viewportSize() || { width: 1280, height: 720 };
        for (const token of step.sequence) {
          const raw = String(token || "").trim();
          if (!raw) continue;
          if (raw === "MouseLeft" || raw === "MouseRight") {
            await page.mouse.click(vp.width * 0.5, vp.height * 0.5, {
              button: raw === "MouseRight" ? "right" : "left",
            });
            await page.waitForTimeout(perStepMs);
          } else if (raw.includes("+")) {
            const parts = raw
              .split("+")
              .map((p) => p.trim())
              .filter(Boolean);
            for (const p of parts) {
              await page.keyboard.down(p);
            }
            await page.waitForTimeout(perStepMs);
            for (let i = parts.length - 1; i >= 0; i -= 1) {
              await page.keyboard.up(parts[i]);
            }
          } else {
            await page.keyboard.press(raw, { delay: Math.min(perStepMs, 80) });
            await page.waitForTimeout(Math.max(20, perStepMs - 20));
          }
        }
      } else if (step.action === "mouse_right_click") {
        const vp = page.viewportSize() || { width: 1280, height: 720 };
        await page.mouse.click(vp.width * (step.x ?? 0.5), vp.height * (step.y ?? 0.5), { button: "right" });
      } else if (step.action === "mouse_delta") {
        const vp = page.viewportSize() || { width: 1280, height: 720 };
        await page.mouse.move(vp.width * 0.5, vp.height * 0.5);
        await page.mouse.move(vp.width * 0.5 + (step.dx || 0), vp.height * 0.5 + (step.dy || 0), { steps: 6 });
      } else {
        await page.waitForTimeout(step.durationMs || step.holdMs || 100);
      }
    },
    async captureFrame(session, step, frameIndex) {
      const outDir = opts.screenshotDir || "artifacts/ab-captures";
      const fileRef = `${outDir}/${session.buildSpec.buildId}_${String(frameIndex).padStart(3, "0")}_${step.id}.png`;
      if (typeof session.page.screenshot === "function" && opts.writeScreenshots === true) {
        await session.page.screenshot({ path: fileRef, fullPage: false });
      }
      return fileRef;
    },
    async readTelemetry(session, step) {
      const raw = await session.page.evaluate(telemetryFn);
      return {
        frameMs: Number(raw?.frameMs ?? 16.6),
        drawCalls: raw?.drawCalls ?? null,
        gpuRenderer: raw?.gpuRenderer ?? null,
        rendererClass: raw?.rendererClass ?? null,
        signedResponseOk: raw?.signedResponseOk !== false,
        hudOccluded: raw?.hudOccluded === true,
        clippingOrBoneFight: raw?.clippingOrBoneFight === true,
        defect: raw?.defect ?? "",
        note: raw?.note ?? step.id,
      };
    },
    async close(session) {
      let motionClipRef = `${session.buildSpec.buildId}_motion.webm`;
      if (session.page?.video && typeof session.page.video === "function") {
        const vid = session.page.video();
        if (vid && typeof vid.path === "function") {
          motionClipRef = await vid.path();
        }
      }
      await session.context.close();
      await session.browser.close();
      return { motionClipRef };
    },
  };
}

/**
 * Executes identical default-entry real input steps against preserved `baseline` and `candidate`
 * builds in an isolated desktop browser, validates A/B parity, extracts worst-frame & 3C diagnostics,
 * and emits a label-stripped shuffled double-blind packet + promotion gate decision.
 */
export async function runIsolatedABRecording({
  scenarioId,
  baseline,
  candidate,
  inputScript,
  launchOpts,
  driver,
  seed = "game-b-ab-seed",
  consecutiveNoGainRounds = 0,
}) {
  const contract = SCENARIO_CONTRACTS[scenarioId];
  if (!contract) {
    throw new Error(`Unknown scenarioId: ${String(scenarioId)}`);
  }
  if (!driver || typeof driver.launchIsolated !== "function") {
    throw new Error("A valid isolated browser driver is required");
  }

  const launchCheck = assertIsolatedBrowserLaunchConfig(launchOpts);
  if (!launchCheck.ok) {
    throw new Error(`Isolated launch guard rejected config: ${launchCheck.errors.join(", ")}`);
  }

  const script = inputScript || DEFAULT_INPUT_SCRIPTS[scenarioId];
  const inputSequenceHash = computeInputScriptHash(script);

  async function recordSingleBuild(buildSpec) {
    const session = await driver.launchIsolated(launchCheck.normalizedConfig, buildSpec);
    const frames = [];
    const mediaRefs = [];
    const coveredPhases = new Set();

    try {
      await driver.openEntry(session, buildSpec);
      for (let i = 0; i < script.length; i += 1) {
        const step = script[i];
        await driver.dispatchInput(session, step);
        const telemetry = await driver.readTelemetry(session, step, i);
        const mediaRef = step.capture === false ? null : await driver.captureFrame(session, step, i);
        if (mediaRef) {
          mediaRefs.push(mediaRef);
        }
        if (step.phase && telemetry?.phaseReached !== false) {
          coveredPhases.add(step.phase);
        }
        frames.push({
          index: i,
          stepId: step.id,
          phase: step.phase,
          holdMs: Number(step.holdMs ?? step.durationMs ?? 0),
          frameMs: Number(telemetry?.frameMs ?? 16.6),
          drawCalls: telemetry?.drawCalls ?? null,
          gpuRenderer: telemetry?.gpuRenderer ?? null,
          rendererClass: telemetry?.rendererClass ?? null,
          signedResponseOk: telemetry?.signedResponseOk !== false,
          hudOccluded: telemetry?.hudOccluded === true,
          clippingOrBoneFight: telemetry?.clippingOrBoneFight === true,
          defect: telemetry?.defect ?? "",
          note: telemetry?.note ?? step.id,
        });
      }
    } finally {
      const closed = (await driver.close(session)) || {};
      buildSpec._motionClipRef = closed.motionClipRef || `${buildSpec.buildId}_clip.webm`;
    }

    return {
      scenarioId,
      buildId: buildSpec.buildId,
      entryPath: buildSpec.entryPath,
      cameraMode: buildSpec.cameraMode,
      viewport: launchCheck.normalizedConfig.viewport,
      inputSequenceHash,
      isolatedDesktop: true,
      evidencePath: buildSpec.evidencePath || `ab-evidence/${scenarioId}/${buildSpec.buildId}`,
      mediaRefs,
      motionClipRef: buildSpec._motionClipRef,
      frames,
      coveredPhases: [...coveredPhases],
      preservedStrengthRegressions: buildSpec.preservedStrengthRegressions || [],
    };
  }

  const baselineRecord = await recordSingleBuild({ ...baseline });
  const candidateRecord = await recordSingleBuild({ ...candidate });

  const parity = validateABRecordingParity(baselineRecord, candidateRecord);
  const baselineDiagnostics = extractPlayableDiagnostics(baselineRecord);
  const candidateDiagnostics = extractPlayableDiagnostics(candidateRecord, {
    baselineInteractionErrorCount: baselineDiagnostics.interactionErrors.length,
    consecutiveNoGainRounds,
  });
  const rendererAuditOpts = { requireHardwareGpu: launchOpts?.requireHardwareGpu === true };
  const baselineRendererHealth = auditRendererAndInputHoldHealth(baselineRecord.frames, rendererAuditOpts);
  const candidateRendererHealth = auditRendererAndInputHoldHealth(candidateRecord.frames, rendererAuditOpts);
  const infraInvalid = !baselineRendererHealth.ok || !candidateRendererHealth.ok;

  const blindPacket = parity.ok
    ? createShuffledBlindPacket(baselineRecord, candidateRecord, seed)
    : null;

  const blockers = [];
  if (!parity.ok) blockers.push(...parity.errors.map((e) => `parity:${e}`));
  if (!baselineRendererHealth.ok) blockers.push(...baselineRendererHealth.errors.map((e) => `baseline_infra:${e}`));
  if (!candidateRendererHealth.ok) blockers.push(...candidateRendererHealth.errors);
  if (candidateDiagnostics.interactionErrors.length > 0) {
    blockers.push(...candidateDiagnostics.interactionErrors);
  }
  if (candidateDiagnostics.uncoveredItems.length > 0) {
    blockers.push(...candidateDiagnostics.uncoveredItems);
  }
  if (candidateDiagnostics.regressed) {
    blockers.push("candidate_regressed_vs_baseline");
  }

  return {
    ok: parity.ok,
    scenarioId,
    inputSequenceHash,
    parity,
    baselineMedia: {
      mediaRefs: baselineRecord.mediaRefs,
      motionClipRef: baselineRecord.motionClipRef,
    },
    candidateMedia: {
      mediaRefs: candidateRecord.mediaRefs,
      motionClipRef: candidateRecord.motionClipRef,
    },
    baselineDiagnostics,
    candidateDiagnostics,
    baselineRendererHealth,
    candidateRendererHealth,
    baselineFinalFrame: baselineRecord.frames.length > 0 ? baselineRecord.frames[baselineRecord.frames.length - 1] : null,
    candidateFinalFrame: candidateRecord.frames.length > 0 ? candidateRecord.frames[candidateRecord.frames.length - 1] : null,
    blindPacket,
    gateDecision: {
      canPromote: blockers.length === 0,
      holdAndRetry: candidateDiagnostics.holdAndRetry || blockers.length > 0,
      infraInvalid,
      reauditAssetAndInteractionDesign: candidateDiagnostics.reauditAssetAndInteractionDesign,
      blockers,
    },
  };
}

export async function runSelfTest() {
  const assert = (cond, msg) => {
    if (!cond) throw new Error(`SELFTEST_FAIL: ${msg}`);
  };

  // 1) Valid isolated launch config passes
  const goodLaunch = {
    headless: true,
    touchUserDesktop: false,
    viewport: { width: 1280, height: 720 },
    deviceScaleFactor: 1,
  };
  const goodCheck = assertIsolatedBrowserLaunchConfig(goodLaunch);
  assert(goodCheck.ok === true, "valid isolated launch config must pass");

  // 2) Non-isolated / user-profile / bad-viewport configs rejected
  const badCheck = assertIsolatedBrowserLaunchConfig({
    headless: false,
    touchUserDesktop: true,
    userDataDir: "AppData/Local/Google/Chrome/User Data",
    viewport: { width: 1024, height: 768 },
    deviceScaleFactor: 2,
  });
  assert(badCheck.ok === false, "non-isolated launch config must fail");
  assert(badCheck.errors.includes("headless_must_be_true_for_isolated_desktop"), "must reject headed");
  assert(badCheck.errors.includes("touchUserDesktop_must_be_explicitly_false"), "must reject desktop touch");
  assert(badCheck.errors.includes("personal_browser_profile_path_forbidden"), "must reject personal Chrome profile");
  assert(badCheck.errors.includes("viewport_below_720p:1024x768"), "must reject <720p");

  // 3) Deterministic input script hashing
  const h1 = computeInputScriptHash([{ b: 2, a: 1 }]);
  const h2 = computeInputScriptHash([{ a: 1, b: 2 }]);
  const h3 = computeInputScriptHash([{ a: 1, b: 3 }]);
  assert(h1 === h2 && h1 !== h3, "input script hash must be canonical and sensitive to edits");

  // 4) All 3 default scripts cover 100% of required contract phases
  for (const [id, contract] of Object.entries(SCENARIO_CONTRACTS)) {
    const script = DEFAULT_INPUT_SCRIPTS[id];
    assert(Array.isArray(script) && script.length > 0, `missing default script for ${id}`);
    const phases = new Set(script.map((s) => s.phase));
    for (const reqPhase of contract.requiredPhases) {
      assert(phases.has(reqPhase), `${id} script missing required phase ${reqPhase}`);
    }
  }

  // 5) End-to-end mock Playwright dual-build recording -> parity -> diagnostics -> shuffled blind packet
  function makeMockDriver(telemetryByBuild) {
    return {
      async launchIsolated(_cfg, buildSpec) {
        return { buildId: buildSpec.buildId, stepsRun: [] };
      },
      async openEntry(session, buildSpec) {
        session.entry = buildSpec.entryPath;
      },
      async dispatchInput(session, step) {
        session.stepsRun.push(step.id);
      },
      async captureFrame(session, step, idx) {
        return `captures/${session.buildId}_frame_${idx}_${step.id}.png`;
      },
      async readTelemetry(session, step) {
        const fn = telemetryByBuild[session.buildId];
        return fn ? fn(step) : { frameMs: 14.2, drawCalls: 118, signedResponseOk: true };
      },
      async close(session) {
        return { motionClipRef: `captures/${session.buildId}_motion.webm` };
      },
    };
  }

  const fpsResult = await runIsolatedABRecording({
    scenarioId: "fps_default",
    baseline: {
      buildId: "fps-baseline-51455d8",
      entryPath: "/index.html",
      cameraMode: "playable_1p_3p_default",
    },
    candidate: {
      buildId: "fps-candidate-722ebef",
      entryPath: "/index.html",
      cameraMode: "playable_1p_3p_default",
    },
    launchOpts: goodLaunch,
    seed: "round-462-fps-seed",
    driver: makeMockDriver({
      "fps-baseline-51455d8": (step) => ({
        frameMs: step.id === "fps_03_pitch_up" ? 19.5 : 15.1,
        drawCalls: 138,
        signedResponseOk: step.id !== "fps_03_pitch_up",
        defect: step.id === "fps_03_pitch_up" ? "3p_pitch_inverted" : "",
      }),
      "fps-candidate-722ebef": () => ({
        frameMs: 13.8,
        drawCalls: 121,
        signedResponseOk: true,
        hudOccluded: false,
        clippingOrBoneFight: false,
      }),
    }),
  });

  assert(fpsResult.ok === true && fpsResult.parity.ok === true, "dual-build parity must pass");
  assert(fpsResult.baselineDiagnostics.interactionErrors.length === 1, "baseline must flag pitch sign defect");
  assert(fpsResult.candidateDiagnostics.interactionErrors.length === 0, "candidate must have 0 interaction errors");
  assert(fpsResult.gateDecision.canPromote === true, "clean candidate with 0 blockers must pass pre-blind gate");
  assert(
    fpsResult.candidateFinalFrame?.stepId === "fps_06_fire_reload_interrupt" &&
      fpsResult.baselineFinalFrame?.stepId === "fps_06_fire_reload_interrupt",
    "final frame summaries must preserve last input step telemetry"
  );

  const payloadJson = JSON.stringify(fpsResult.blindPacket.reviewerPayload);
  assert(!payloadJson.includes("fps-baseline-51455d8") && !payloadJson.includes("fps-candidate-722ebef"), "blind payload must strip build IDs");

  const candSlot = fpsResult.blindPacket.sealedKey.A === "candidate" ? "A" : "B";
  const goodReview = verifyBlindReviewAttestation(fpsResult.blindPacket, {
    winner: candSlot,
    sawOriginalMedia: true,
    sawContinuousMotion: true,
    sampleAObservation: "Sample A holds steady upward pitch and clean reload recovery without chest clip.",
    sampleBObservation: "Sample B shows inverted 3P pitch response during the upward aim sweep.",
    concreteDiff: "Sample A fixes the upward pitch direction and reduces frame time from 19.5ms to 13.8ms.",
  });
  assert(goodReview.ok === true && goodReview.candidateWon === true, "valid blind review must unblind candidate win");

  const rubberStamp = verifyBlindReviewAttestation(fpsResult.blindPacket, {
    winner: candSlot,
    sawOriginalMedia: false,
    sawContinuousMotion: true,
    sampleAObservation: "Looks good overall.",
    sampleBObservation: "Looks good overall.",
    concreteDiff: "Better.",
  });
  assert(rubberStamp.ok === false, "rubber-stamp review must be rejected");

  // 6) Candidate regression triggers holdAndRetry=true and canPromote=false
  const regressedResult = await runIsolatedABRecording({
    scenarioId: "racing_default",
    baseline: { buildId: "race-base-1", entryPath: "/road/", cameraMode: "chase_default" },
    candidate: { buildId: "race-cand-2", entryPath: "/road/", cameraMode: "chase_default" },
    launchOpts: goodLaunch,
    driver: makeMockDriver({
      "race-base-1": () => ({ frameMs: 12.0, drawCalls: 95, signedResponseOk: true }),
      "race-cand-2": (step) => ({
        frameMs: 18.4,
        drawCalls: 112,
        signedResponseOk: true,
        clippingOrBoneFight: step.phase === "spinout_recovery",
        phaseReached: step.phase !== "recenter",
      }),
    }),
  });
  assert(regressedResult.gateDecision.holdAndRetry === true, "candidate regression must hold");
  assert(regressedResult.gateDecision.canPromote === false, "regressed candidate cannot promote");
  assert(
    regressedResult.candidateDiagnostics.uncoveredItems.includes("missing_phase:recenter"),
    "unreached phase must be explicitly listed as uncovered"
  );

  // 7) 2 consecutive no-gain rounds triggers reauditAssetAndInteractionDesign
  const plateauResult = await runIsolatedABRecording({
    scenarioId: "moba_default",
    baseline: { buildId: "moba-base-1", entryPath: "/index.html", cameraMode: "top_down_default" },
    candidate: { buildId: "moba-cand-2", entryPath: "/index.html", cameraMode: "top_down_default" },
    launchOpts: goodLaunch,
    consecutiveNoGainRounds: 2,
    driver: makeMockDriver({}),
  });
  assert(
    plateauResult.gateDecision.reauditAssetAndInteractionDesign === true,
    "2 no-gain rounds must trigger asset/interaction design re-audit"
  );

  // 8) AGENTS.md:55 regression — buildRacingInputScript normal, failure, and missing-input cases
  const racingDefaultMissing = buildRacingInputScript();
  assert(
    racingDefaultMissing === DEFAULT_INPUT_SCRIPTS.racing_default && racingDefaultMissing.length === 5,
    "omitted args must return DEFAULT_INPUT_SCRIPTS.racing_default verbatim"
  );
  const racingSustained = buildRacingInputScript({ sustainedThrottleMs: 2400, cornerHoldMs: 900 });
  assert(
    racingSustained.length === 6 &&
      racingSustained[0].id === "race_00_sustained_launch" &&
      racingSustained[0].holdMs === 2400 &&
      racingSustained.find((s) => s.id === "race_03_chained_corners")?.holdMs === 900 &&
      racingSustained.find((s) => s.id === "race_04_recenter")?.holdMs === 1200,
    "sustained racing script must prepend full-throttle launch and scale corner/recenter holds"
  );
  let invalidThrottleThrew = false;
  try {
    buildRacingInputScript({ sustainedThrottleMs: -50 });
  } catch {
    invalidThrottleThrew = true;
  }
  assert(invalidThrottleThrew === true, "negative sustainedThrottleMs must throw");

  // 9) AGENTS.md:55 regression — createPlaywrightIsolatedDriver.dispatchInput handles key_sequence, key_combo & empty fallback
  const dispatched = [];
  const mockPage = {
    viewportSize: () => ({ width: 1280, height: 720 }),
    keyboard: {
      press: async (k) => dispatched.push(`press:${k}`),
      down: async (k) => dispatched.push(`down:${k}`),
      up: async (k) => dispatched.push(`up:${k}`),
    },
    mouse: {
      click: async (_x, _y, opt) => dispatched.push(`click:${opt?.button || "left"}`),
      move: async () => dispatched.push("move"),
    },
    waitForTimeout: async (ms) => dispatched.push(`wait:${ms}`),
  };
  const pwDriver = createPlaywrightIsolatedDriver({ launch: async () => ({}) }, {});
  await pwDriver.dispatchInput(
    { page: mockPage },
    { id: "seq_test", action: "key_sequence", sequence: ["MouseLeft", "KeyR", "ShiftLeft", "KeyW+KeyA"], holdMs: 240 }
  );
  assert(
    dispatched.includes("click:left") &&
      dispatched.includes("press:KeyR") &&
      dispatched.includes("press:ShiftLeft") &&
      dispatched.indexOf("down:KeyW") >= 0 &&
      dispatched.indexOf("down:KeyA") > dispatched.indexOf("down:KeyW") &&
      dispatched.indexOf("up:KeyA") > dispatched.indexOf("down:KeyA") &&
      dispatched.indexOf("up:KeyW") > dispatched.indexOf("up:KeyA"),
    "key_sequence must dispatch mouse clicks, key presses, and chord down/up in reverse order"
  );
  dispatched.length = 0;
  await pwDriver.dispatchInput({ page: mockPage }, { id: "combo_test", action: "key_combo", keys: ["KeyW", "KeyE"], holdMs: 120 });
  assert(
    dispatched[0] === "down:KeyW" && dispatched[1] === "down:KeyE" && dispatched[3] === "up:KeyE" && dispatched[4] === "up:KeyW",
    "key_combo must hold all keys and release in reverse order"
  );
  dispatched.length = 0;
  await pwDriver.dispatchInput({ page: mockPage }, { id: "empty_seq", action: "key_sequence", sequence: [], holdMs: 90 });
  await pwDriver.dispatchInput({ page: mockPage }, { id: "empty_combo", action: "key_combo", keys: [], holdMs: 80 });
  assert(
    dispatched.length === 2 && dispatched[0] === "wait:90" && dispatched[1] === "wait:80",
    "empty/missing key_sequence or key_combo must fall back cleanly to waitForTimeout without throwing"
  );

  // 10) AGENTS.md:55 regression — auditRendererAndInputHoldHealth normal, SwiftShader rAF-starved failure, and missing-input cases
  const hwHealth = auditRendererAndInputHoldHealth(
    [{ stepId: "fps_01_locomotion", phase: "locomotion", holdMs: 230, frameMs: 14.5, gpuRenderer: "ANGLE (NVIDIA GeForce RTX 5070)" }],
    { requireHardwareGpu: true }
  );
  assert(
    hwHealth.ok === true && hwHealth.isSoftwareRenderer === false && hwHealth.starvedSteps.length === 0,
    "hardware GPU run with fast frameMs must pass renderer health audit"
  );
  const swStarvedHealth = auditRendererAndInputHoldHealth(
    [
      {
        stepId: "fps_backstep_s",
        phase: "locomotion",
        holdMs: 230,
        frameMs: 1180,
        gpuRenderer: "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device))",
        rendererClass: "software",
      },
    ],
    { requireHardwareGpu: true }
  );
  assert(
    swStarvedHealth.ok === false &&
      swStarvedHealth.isSoftwareRenderer === true &&
      swStarvedHealth.starvedSteps.length === 1 &&
      swStarvedHealth.errors.some((e) => e.startsWith("software_renderer_fallback:")) &&
      swStarvedHealth.errors.some((e) => e.startsWith("input_hold_starved_by_software_raf:fps_backstep_s")),
    "SwiftShader rAF starvation must flag both software_renderer_fallback and input_hold_starved_by_software_raf"
  );
  const swStarvedRun = await runIsolatedABRecording({
    scenarioId: "fps_default",
    baseline: { buildId: "fps-hw-base", entryPath: "/index.html", cameraMode: "playable_1p_3p_default" },
    candidate: { buildId: "fps-sw-cand", entryPath: "/index.html", cameraMode: "playable_1p_3p_default" },
    launchOpts: { ...goodLaunch, requireHardwareGpu: true },
    driver: makeMockDriver({
      "fps-hw-base": () => ({ frameMs: 14.0, drawCalls: 110, gpuRenderer: "NVIDIA GeForce RTX 5070", signedResponseOk: true }),
      "fps-sw-cand": () => ({
        frameMs: 1240,
        drawCalls: 110,
        gpuRenderer: "Google SwiftShader",
        rendererClass: "software",
        signedResponseOk: true,
      }),
    }),
  });
  assert(
    swStarvedRun.gateDecision.canPromote === false &&
      swStarvedRun.gateDecision.infraInvalid === true &&
      swStarvedRun.candidateRendererHealth.isSoftwareRenderer === true &&
      swStarvedRun.gateDecision.blockers.some((b) => b.startsWith("input_hold_starved_by_software_raf:")),
    "runIsolatedABRecording must mark SwiftShader rAF-starved runs as infraInvalid and block promotion"
  );
  const missingHealth = auditRendererAndInputHoldHealth();
  assert(
    missingHealth.ok === true && missingHealth.starvedSteps.length === 0 && missingHealth.errors.length === 0,
    "missing/empty frames must return clean default health without throwing"
  );

  return {
    ok: true,
    passed: 10,
    checksPassed: 10,
    genresCovered: Object.keys(DEFAULT_INPUT_SCRIPTS),
    fpsBlindPacketId: fpsResult.blindPacket.packetId,
  };
}

const isMain =
  typeof process !== "undefined" &&
  process.argv[1] &&
  path.resolve(fileURLToPath(import.meta.url)) === path.resolve(process.argv[1]);

if (isMain && process.argv.includes("--selftest")) {
  runSelfTest()
    .then((summary) => {
      console.log(JSON.stringify(summary, null, 2));
      process.exit(0);
    })
    .catch((err) => {
      console.error(err);
      process.exit(1);
    });
}
