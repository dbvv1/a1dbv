#!/usr/bin/env node
/**
 * Game Track B — Core Reusable Web 3D Client Module Kit (ESM, Zero External Deps)
 *
 * Reusable runtime primitives distilled from commercial clarity & 3C benchmarks
 * (Riot Clarity in League, VALORANT Map Environments, GDC Motion Matching,
 * Forza Horizon 5) and Batch-14 failure teardowns for MOBA-Like, FPS-LIke,
 * and Star-Rush-Reborn:
 *   1. Eye-level background value/saturation restraint & IGN sky anti-banding dither.
 *   2. Coprime 3-tap anti-tiling & C1 smoothstep road-shoulder-to-terrain blending.
 *   3. Hierarchy-ordered world overlay de-occlusion & arena menu-coverage guard.
 *   4. Signed 3C AimOffset / steering sign invariants & non-conflicting ActionInterrupt FSM.
 *   5. Spatial audio priority / ducking bus & dual-scene playable adoption auditor.
 */

// Browser-safe ESM: node:url is imported lazily only inside the Node CLI entry guard.

// ---------------------------------------------------------------------------
// 1. Pillar 2 & 4: Eye-Level Readability & Sky Anti-Banding Dither
// ---------------------------------------------------------------------------

/**
 * Interleaved Gradient Noise (Jimenez 2014) 8-bit sky dithering snippet.
 * Inject right before final output color in WebGL2 / GLSL sky dome shaders
 * to eliminate visible 8-bit sky gradient color banding.
 */
export const SKY_BANDING_DITHER_GLSL = `
float ignDither(vec2 fragCoord) {
  vec3 magic = vec3(0.06711056, 0.00583715, 52.9829189);
  return fract(magic.z * fract(dot(fragCoord, magic.xy)));
}
vec3 applySkyAntiBandingDither(vec3 srgbColor, vec2 fragCoord, float strength) {
  float n = (ignDither(fragCoord) - 0.5) * (strength / 255.0);
  return clamp(srgbColor + vec3(n), 0.0, 1.0);
}
vec3 applySkyAntiBandingDither(vec3 srgbColor, vec2 fragCoord) {
  return applySkyAntiBandingDither(srgbColor, fragCoord, 1.0);
}
`.trim();

/**
 * Clamp eye-level background material albedo luminance & saturation so
 * foreground characters/silhouettes separate cleanly (VALORANT Map Clarity).
 * Works on any Three.js MeshStandardMaterial / MeshPhysicalMaterial-like object.
 */
export function applyEyeLevelClarityMaterial(material, opts = {}) {
  const minLum = opts.minLuminance ?? 0.16;
  const maxLum = opts.maxLuminance ?? 0.62;
  const maxSat = opts.maxSaturation ?? 0.38;
  const envCap = opts.maxEnvMapIntensity ?? 0.35;

  const result = { adjustedColor: false, adjustedEnv: false, beforeLum: null, afterLum: null };
  if (!material || typeof material !== "object") return result;

  if (material.color && typeof material.color.r === "number") {
    let { r, g, b } = material.color;
    const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    result.beforeLum = Number(lum.toFixed(4));

    const maxC = Math.max(r, g, b);
    const minC = Math.min(r, g, b);
    const sat = maxC > 1e-6 ? (maxC - minC) / maxC : 0;
    if (sat > maxSat && maxC > 1e-6) {
      const keep = maxSat / sat;
      r = lum + (r - lum) * keep;
      g = lum + (g - lum) * keep;
      b = lum + (b - lum) * keep;
      result.adjustedColor = true;
    }

    const curLum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    const clampedLum = Math.min(maxLum, Math.max(minLum, curLum));
    if (Math.abs(clampedLum - curLum) > 1e-5) {
      if (curLum > 1e-6) {
        const scale = clampedLum / curLum;
        r = Math.min(1, Math.max(0, r * scale));
        g = Math.min(1, Math.max(0, g * scale));
        b = Math.min(1, Math.max(0, b * scale));
      } else {
        r = g = b = clampedLum;
      }
      result.adjustedColor = true;
    }

    material.color.r = r;
    material.color.g = g;
    material.color.b = b;
    result.afterLum = Number((0.2126 * r + 0.7152 * g + 0.0722 * b).toFixed(4));
  }

  if (typeof material.envMapIntensity === "number" && material.envMapIntensity > envCap) {
    material.envMapIntensity = envCap;
    result.adjustedEnv = true;
  }

  return result;
}

// ---------------------------------------------------------------------------
// 2. Pillar 4: Coprime Anti-Tiling & C1 Road-Shoulder-to-Terrain Blending
// ---------------------------------------------------------------------------

/**
 * Coprime scale & rotation tap presets to suppress visible grid repetition on
 * long lanes (MOBA-Like) and coastal highways (Star-Rush-Reborn).
 */
export const COPRIME_ANTI_TILE_TAPS = Object.freeze([
  Object.freeze({ scaleMeters: 10.7, angleDeg: 0, weight: 0.45 }),
  Object.freeze({ scaleMeters: 15.3, angleDeg: 37, weight: 0.35 }),
  Object.freeze({ scaleMeters: 21.9, angleDeg: -51, weight: 0.20 }),
]);

function smoothstep01(t) {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
}

/**
 * Compute C1-continuous blend weights across road -> shoulder -> terrain.
 * Eliminates abrupt polygon/material step boundaries at coastal road edges.
 */
export function computeShoulderTerrainBlend(lateralOffsetMeters, cfg = {}) {
  const roadHalf = cfg.roadHalfWidth ?? 5.5;
  const shoulderW = cfg.shoulderWidth ?? 2.0;
  const blendW = cfg.transitionWidth ?? 3.5;
  const d = Math.abs(lateralOffsetMeters);

  if (d <= roadHalf) {
    return { road: 1, shoulder: 0, terrain: 0, sum: 1 };
  }
  const sEnd = roadHalf + shoulderW;
  const tEnd = sEnd + blendW;

  const roadToShoulder = smoothstep01((d - roadHalf) / Math.max(1e-4, shoulderW));
  const shoulderToTerrain = smoothstep01((d - sEnd) / Math.max(1e-4, blendW));

  const road = 1 - roadToShoulder;
  const terrain = shoulderToTerrain;
  const shoulder = Math.max(0, 1 - road - terrain);
  const sum = road + shoulder + terrain;

  return {
    road: Number((road / sum).toFixed(6)),
    shoulder: Number((shoulder / sum).toFixed(6)),
    terrain: Number((terrain / sum).toFixed(6)),
    sum: 1,
    zone: d <= sEnd ? "shoulder" : d < tEnd ? "transition" : "terrain",
  };
}

// ---------------------------------------------------------------------------
// 3. Pillar 2 & 6: World Overlay Clarity Hierarchy & Menu Occlusion Guard
// ---------------------------------------------------------------------------

export const CLARITY_PRIORITY = Object.freeze({
  ultimate_or_cc: 100,
  champion_hp: 80,
  objective: 60,
  skill_indicator: 55,
  minion_hp: 30,
  ambient_label: 10,
});

function boxesOverlap(a, b, pad = 2) {
  return !(
    a.x + a.w + pad <= b.x ||
    b.x + b.w + pad <= a.x ||
    a.y + a.h + pad <= b.y ||
    b.y + b.h + pad <= a.y
  );
}

/**
 * Deterministic screen-space overlay de-occluder following Riot's Clarity
 * hierarchy: high-priority threats/champion HP hold anchor positions while
 * lower-priority bars lift vertically or yield cleanly without piling up.
 */
export function resolveWorldOverlayClarity(items, viewport = { width: 1280, height: 720 }) {
  const sorted = items
    .map((item, index) => ({
      ...item,
      _origIndex: index,
      priority: item.priority ?? CLARITY_PRIORITY[item.kind] ?? 20,
      x: item.x,
      y: item.y,
      w: item.w,
      h: item.h,
      shiftedY: 0,
      hiddenByClutter: false,
    }))
    .sort((a, b) => b.priority - a.priority || a._origIndex - b._origIndex);

  const placed = [];
  let resolvedOverlaps = 0;

  for (const cur of sorted) {
    let attempts = 0;
    while (attempts < 8 && placed.some((p) => boxesOverlap(cur, p, 2))) {
      cur.y -= cur.h + 4;
      cur.shiftedY -= cur.h + 4;
      attempts += 1;
      resolvedOverlaps += 1;
    }
    if (cur.y < 4 || cur.y + cur.h > viewport.height - 4) {
      if (cur.priority <= CLARITY_PRIORITY.minion_hp) {
        cur.hiddenByClutter = true;
      } else {
        cur.y = Math.min(viewport.height - cur.h - 4, Math.max(4, cur.y));
      }
    }
    if (!cur.hiddenByClutter) {
      placed.push(cur);
    }
  }

  let remainingOverlaps = 0;
  for (let i = 0; i < placed.length; i += 1) {
    for (let j = i + 1; j < placed.length; j += 1) {
      if (boxesOverlap(placed[i], placed[j], 0)) {
        remainingOverlaps += 1;
      }
    }
  }

  return {
    items: sorted.sort((a, b) => a._origIndex - b._origIndex),
    resolvedOverlaps,
    remainingOverlaps,
  };
}

/**
 * Verify that active HUD/menu overlays do not cover the central combat/driving
 * focal region (prevents MOBA menu-over-arena occlusion).
 */
export function auditArenaMenuOcclusion(menuBoxes, viewport = { width: 1280, height: 720 }) {
  const centerZone = {
    x: viewport.width * 0.2,
    y: viewport.height * 0.15,
    w: viewport.width * 0.6,
    h: viewport.height * 0.65,
  };
  const centerArea = centerZone.w * centerZone.h;
  let occludedArea = 0;
  const offenders = [];

  for (const box of menuBoxes) {
    if (box.visible === false) continue;
    const ox = Math.max(0, Math.min(centerZone.x + centerZone.w, box.x + box.w) - Math.max(centerZone.x, box.x));
    const oy = Math.max(0, Math.min(centerZone.y + centerZone.h, box.y + box.h) - Math.max(centerZone.y, box.y));
    const area = ox * oy;
    if (area > 0) {
      occludedArea += area;
      offenders.push({ id: box.id ?? "unnamed", occludedPx2: Math.round(area) });
    }
  }

  const ratio = centerArea > 0 ? occludedArea / centerArea : 0;
  return {
    ok: ratio <= 0.05,
    centerOcclusionRatio: Number(ratio.toFixed(4)),
    offenders,
  };
}

// ---------------------------------------------------------------------------
// 4. Pillar 3: Signed 3C Invariants & Action Interrupt/Recovery FSM
// ---------------------------------------------------------------------------

/**
 * Verify world-space pitch AimOffset sign: looking up (+pitchRad) MUST raise
 * the resulting world muzzle/look Y component relative to level pitch.
 * Directly catches Batch-14's Math.PI-rotated 3P inverted-pitch regression.
 */
export function verifySignedAimOffset({ pitchRad, levelDir, pitchedDir, minDeltaY = 0.05 }) {
  if (Math.abs(pitchRad) < 1e-4) {
    return { ok: true, reason: "neutral_pitch", deltaY: 0 };
  }
  const dy = pitchedDir[1] - levelDir[1];
  const expectedSign = Math.sign(pitchRad);
  const actualSign = Math.sign(dy);
  const ok = actualSign === expectedSign && Math.abs(dy) >= minDeltaY;
  return {
    ok,
    reason: ok
      ? "signed_pitch_match"
      : actualSign !== expectedSign
        ? "INVERTED_PITCH_SIGN"
        : "INSUFFICIENT_PITCH_RESPONSE",
    expectedSign,
    actualSign,
    deltaY: Number(dy.toFixed(5)),
  };
}

/**
 * Verify real keyboard steering sign: right input (+1) must produce expected
 * heading yaw sign in the game's coordinate convention (catches reversed D-key).
 */
export function verifySteeringSign({ steerInput, yawDeltaRad, rightYawSign = -1, minYawRad = 0.01 }) {
  if (Math.abs(steerInput) < 1e-4) {
    return { ok: true, reason: "neutral_steer", yawDeltaRad };
  }
  const expectedSign = Math.sign(steerInput) * Math.sign(rightYawSign);
  const actualSign = Math.sign(yawDeltaRad);
  const ok = actualSign === expectedSign && Math.abs(yawDeltaRad) >= minYawRad;
  return {
    ok,
    reason: ok
      ? "signed_steer_match"
      : actualSign !== expectedSign
        ? "REVERSED_STEERING_SIGN"
        : "DEAD_STEERING_RESPONSE",
    expectedSign,
    actualSign,
    yawDeltaRad: Number(yawDeltaRad.toFixed(5)),
  };
}

/**
 * Non-conflicting 1P/3P action interrupt & recovery state machine.
 * Guarantees exclusive upper-body weapon ownership so Fire/Reload never fight
 * Idle/Walk clips at equal weight on the same weapon bones (Batch-14 root cause).
 */
export class ActionInterruptStateMachine {
  constructor() {
    this.state = "idle";
    this.elapsedSec = 0;
    this.history = ["idle"];
  }

  transition(nextState, opts = {}) {
    const allowed = {
      idle: ["move", "ads", "fire", "reload", "hit_react"],
      move: ["idle", "ads", "fire", "reload", "hit_react"],
      ads: ["idle", "move", "fire", "reload", "hit_react"],
      fire: ["idle", "move", "ads", "reload", "hit_react"],
      reload: ["idle", "move", "ads", "fire", "hit_react"],
      hit_react: ["idle", "move", "ads"],
    };
    if (!allowed[this.state]?.includes(nextState)) {
      return { ok: false, state: this.state, reason: `invalid_transition:${this.state}->${nextState}` };
    }
    if (this.state === "reload" && nextState === "fire" && !opts.allowCancelReload) {
      return { ok: false, state: this.state, reason: "reload_blocks_fire_unless_cancel" };
    }
    this.state = nextState;
    this.elapsedSec = 0;
    this.history.push(nextState);
    return { ok: true, state: this.state, weights: this.getLayerWeights() };
  }

  getLayerWeights() {
    // Exclusive weapon-bone ownership: sum of upper-body weapon weights === 1.0
    if (this.state === "reload") return { locomotion: 0.0, fire: 0.0, reload: 1.0, recoilSpring: 0.0 };
    if (this.state === "fire") return { locomotion: 0.0, fire: 1.0, reload: 0.0, recoilSpring: 1.0 };
    if (this.state === "ads") return { locomotion: 0.25, fire: 0.0, reload: 0.0, recoilSpring: 0.75 };
    return { locomotion: 1.0, fire: 0.0, reload: 0.0, recoilSpring: 0.0 };
  }
}

// ---------------------------------------------------------------------------
// 5. Pillar 5 & 7: Spatial Audio Priority Bus & Dual-Scene Adoption Gate
// ---------------------------------------------------------------------------

export class AudioPriorityBus {
  constructor(maxVoices = 16) {
    this.maxVoices = maxVoices;
    this.active = [];
  }

  trigger(event) {
    const voice = {
      id: event.id,
      category: event.category ?? "ambient",
      priority: event.priority ?? 10,
      startedAtMs: event.startedAtMs ?? 0,
      duckDb: 0,
    };
    if (this.active.length >= this.maxVoices) {
      this.active.sort((a, b) => a.priority - b.priority || a.startedAtMs - b.startedAtMs);
      if (this.active[0].priority > voice.priority) {
        return { admitted: false, evicted: null };
      }
      const evicted = this.active.shift();
      this.active.push(voice);
      this._applyDucking();
      return { admitted: true, evicted };
    }
    this.active.push(voice);
    this._applyDucking();
    return { admitted: true, evicted: null };
  }

  _applyDucking() {
    const hasCritical = this.active.some((v) => v.category === "ultimate" || v.priority >= 90);
    for (const v of this.active) {
      v.duckDb = hasCritical && v.priority < 50 ? -4.5 : 0;
    }
  }
}

/**
 * Dec-12 Dual-Scene Game Adoption Auditor.
 * Enforces that a method/module is only marked adopted after:
 *   1) Same-input, same-camera before/after verification on Scene 1 (default game camera)
 *   2) Boundary re-verification on Scene 2 (second distinct scene/game)
 *   3) Explicit worst-frame & 3C error checks (rejects single-diorama / RMSE-only claims).
 */
export function auditDualScenePlayableAdoption(sceneA, sceneB) {
  const violations = [];
  const checkOne = (label, s) => {
    if (!s || typeof s !== "object") {
      violations.push(`${label}:MISSING_REPORT`);
      return;
    }
    if (!s.entryUrl || !s.baselineBuildId || !s.candidateBuildId) {
      violations.push(`${label}:MISSING_REPRODUCIBLE_BUILD_IDS`);
    }
    if (s.sameInputAndCamera !== true) {
      violations.push(`${label}:NOT_SAME_INPUT_AND_CAMERA`);
    }
    if (!Array.isArray(s.realInputs) || s.realInputs.length === 0) {
      violations.push(`${label}:MISSING_REAL_PLAYABLE_INPUTS`);
    }
    if (!s.worstFramePath || !s.evidenceDir) {
      violations.push(`${label}:MISSING_WORST_FRAME_OR_EVIDENCE`);
    }
    if ((s.signed3cErrors ?? 0) > 0) {
      violations.push(`${label}:SIGNED_3C_ERRORS(${s.signed3cErrors})`);
    }
    if (s.shuffledBlindConfirmed !== true) {
      violations.push(`${label}:MISSING_SHUFFLED_BLIND_CONFIRMATION`);
    }
    if (s.singleDioramaOrPhotometryOnly === true) {
      violations.push(`${label}:DIORAMA_OR_PHOTOMETRY_DOES_NOT_PROVE_ADOPTION`);
    }
    if (typeof s.worstCombatDrawCalls === "number" && s.worstCombatDrawCalls > 150) {
      violations.push(`${label}:WORST_COMBAT_DRAW_CALLS_EXCEEDED(${s.worstCombatDrawCalls}>150)`);
    }
  };

  checkOne("scene1_default_camera", sceneA);
  checkOne("scene2_boundary_recheck", sceneB);
  if (sceneA && sceneB && sceneA.sceneId && sceneB.sceneId && sceneA.sceneId === sceneB.sceneId) {
    violations.push("DUAL_SCENE_REQUIRED:scene1_and_scene2_must_differ");
  }

  return { ok: violations.length === 0, violations };
}

// ---------------------------------------------------------------------------
// 5b. Pillar 6: Default Playable Camera Helpers (Over-Shoulder & Chase)
// ---------------------------------------------------------------------------

/**
 * Spring-arm collision pull-in for 3P / over-shoulder cameras.
 * Prevents wall penetration while enforcing chestClearance so the camera never
 * pulls inside the player's own torso mesh (Batch 14 chest-clipping defect).
 */
export function resolveOverShoulderCameraClip({
  pivot = [0, 1.5, 0],
  desiredOffset = [0.45, 0.25, 2.8],
  wallHitFraction = 1.0,
  minDistance = 0.65,
  chestClearance = 0.42,
} = {}) {
  const [ox, oy, oz] = desiredOffset;
  const fullDist = Math.hypot(ox, oy, oz) || 1;
  const clampedFrac = Math.max(0, Math.min(1, Number(wallHitFraction)));
  const rawDist = fullDist * clampedFrac;
  const effectiveMin = Math.max(minDistance, chestClearance);
  const finalDist = Math.max(effectiveMin, rawDist);
  const scale = finalDist / fullDist;
  return {
    position: [
      Number((pivot[0] + ox * scale).toFixed(4)),
      Number((pivot[1] + oy * scale).toFixed(4)),
      Number((pivot[2] + oz * scale).toFixed(4)),
    ],
    distance: Number(finalDist.toFixed(4)),
    pulledIn: clampedFrac < 0.999,
    chestSafe: finalDist >= chestClearance - 1e-6,
  };
}

/**
 * Speed-responsive chase camera dynamics (FOV boost + damped lateral swing + roll).
 * Designed for default behind-car racing cameras (Forza Horizon 5 style speed cues).
 */
export function computeChaseCameraDynamics({
  speedKmh = 0,
  maxSpeedKmh = 260,
  steerInput = 0,
  baseFov = 58,
  maxFovBoost = 16,
  dt = 1 / 60,
  prevState = { fov: 58, lateralOffset: 0, rollDeg: 0 },
} = {}) {
  const safeDt = Math.max(0.001, Math.min(0.1, Number(dt) || 1 / 60));
  const speedNorm = Math.max(0, Math.min(1, Number(speedKmh) / Math.max(1, Number(maxSpeedKmh))));
  const smoothCurve = speedNorm * speedNorm * (3 - 2 * speedNorm);
  const targetFov = baseFov + maxFovBoost * smoothCurve;
  const steerClamped = Math.max(-1, Math.min(1, Number(steerInput) || 0));
  const targetLateral = -steerClamped * 0.55 * (0.25 + 0.75 * speedNorm);
  const targetRollDeg = steerClamped * 2.4 * speedNorm;
  const alpha = 1 - Math.exp(-8.0 * safeDt);
  return {
    fov: Number((prevState.fov + (targetFov - prevState.fov) * alpha).toFixed(3)),
    lateralOffset: Number((prevState.lateralOffset + (targetLateral - prevState.lateralOffset) * alpha).toFixed(4)),
    rollDeg: Number((prevState.rollDeg + (targetRollDeg - prevState.rollDeg) * alpha).toFixed(3)),
    speedNorm: Number(speedNorm.toFixed(4)),
  };
}

// ---------------------------------------------------------------------------
// 5c. Pillar 7: Worst-Case Combat Performance & Instancing Guard
// ---------------------------------------------------------------------------

/**
 * Rejects static spawn-idle performance claims and enforces worst-case combat
 * budgets (<=150 draw calls, >=60 FPS, <=16.7ms p95, visible entities > 0).
 */
export function auditWorstCaseCombatPerformance({
  cameraPos = [0, 12, 12],
  combatCentroid = [0, 0, 0],
  maxCentroidDistance = 35,
  drawCalls = 0,
  fps = 60,
  p95FrameMs = 16.0,
  visibleCombatEntities = 0,
  instancedPropRatio = 1.0,
} = {}) {
  const violations = [];
  const dist = Math.hypot(
    (cameraPos[0] ?? 0) - (combatCentroid[0] ?? 0),
    (cameraPos[2] ?? 0) - (combatCentroid[2] ?? 0),
  );
  if (dist > maxCentroidDistance) {
    violations.push(`CAMERA_TOO_FAR_FROM_COMBAT(${dist.toFixed(1)}m>${maxCentroidDistance}m)`);
  }
  if ((visibleCombatEntities ?? 0) <= 0) {
    violations.push("ZERO_VISIBLE_COMBAT_ENTITIES");
  }
  if ((drawCalls ?? 0) > 150) {
    violations.push(`DRAW_CALLS_OVER_BUDGET(${drawCalls}>150)`);
  }
  if ((fps ?? 0) < 60) {
    violations.push(`FPS_BELOW_60(${fps})`);
  }
  if ((p95FrameMs ?? 999) > 16.7) {
    violations.push(`P95_FRAME_MS_OVER_60HZ(${p95FrameMs}>16.7)`);
  }
  if ((instancedPropRatio ?? 0) < 0.7) {
    violations.push(`LOW_INSTANCING_RATIO(${instancedPropRatio}<0.7)`);
  }
  return { ok: violations.length === 0, centroidDistance: Number(dist.toFixed(2)), violations };
}

/**
 * Pillar 3 / Racing 3C: Speed-sensitive keyboard steering with rate-limited ramp and clean recenter.
 * Inspired by LibreCorsa's speed-sensitive digital steering + Star-Rush-Reborn short-tap anti-snap guard:
 * attenuates max authority at high speed, prevents single-frame full-lock on brief taps, and preserves sign.
 */
export function computeSpeedSensitiveKeyboardSteer({
  rawSteerInput = 0,
  speedMps = 0,
  maxSpeedMps = 72,
  currentSteerAngle = 0,
  dtSec = 1 / 60,
  maxSteerRad = 0.52,
  steerRateRadPerSec = 2.6,
  recenterRateRadPerSec = 4.2,
  speedAttenuationK = 1.85,
} = {}) {
  const clampedInput = Math.max(-1, Math.min(1, Number(rawSteerInput) || 0));
  const speedRatio = Math.max(0, Math.min(1.5, (Number(speedMps) || 0) / Math.max(1, maxSpeedMps)));
  const effectiveMaxRad = maxSteerRad / (1 + speedAttenuationK * speedRatio * speedRatio);
  const targetAngle = clampedInput * effectiveMaxRad;
  const isRecentering = Math.abs(clampedInput) < 1e-4;
  const rate = isRecentering ? recenterRateRadPerSec : steerRateRadPerSec;
  const maxStep = Math.max(0, rate * Math.max(0, Number(dtSec) || 0));
  const diff = targetAngle - currentSteerAngle;
  const step = Math.abs(diff) <= maxStep ? diff : Math.sign(diff) * maxStep;
  const nextSteerAngle = currentSteerAngle + step;

  return {
    nextSteerAngle: Number(nextSteerAngle.toFixed(6)),
    effectiveMaxRad: Number(effectiveMaxRad.toFixed(6)),
    targetAngle: Number(targetAngle.toFixed(6)),
    isRecentering,
    signPreserved: isRecentering ? true : Math.sign(step) === Math.sign(targetAngle - currentSteerAngle),
  };
}

/**
 * Pillar 2 / Stylized Readability: Audits hand-painted / stylized hero & minion PBR metalness and Fresnel rim.
 * Prevents glTF metalnessFactor=1.0 * ORM from blacking out hero diffuse armor (MOBA-Like b590289)
 * and prevents low-power/high-strength Fresnel from blowing out small-curvature horde units into solid neon blobs.
 */
export function auditStylizedMetalnessAndRimBudget({
  role = "hero",
  metalness = 0.15,
  rimPower = 2.75,
  rimStrength = 0.85,
} = {}) {
  const violations = [];
  if (role === "hero") {
    if (metalness > 0.25) {
      violations.push(`HERO_STYLIZED_METALNESS_TOO_HIGH(${metalness}>0.25_kills_diffuse)`);
    }
    if (rimPower < 2.2) {
      violations.push(`HERO_RIM_TOO_BROAD(pow=${rimPower}<2.2)`);
    }
    if (rimStrength > 1.35) {
      violations.push(`HERO_RIM_OVEREXPOSED(${rimStrength}>1.35)`);
    }
  } else {
    if (metalness > 0.3) {
      violations.push(`UNIT_METALNESS_TOO_HIGH(${metalness}>0.30)`);
    }
    if (rimPower < 2.4) {
      violations.push(`UNIT_RIM_TOO_BROAD(pow=${rimPower}<2.4)`);
    }
    if (rimStrength > 0.55) {
      violations.push(`UNIT_RIM_NEON_BLOB_RISK(${rimStrength}>0.55)`);
    }
  }
  return { ok: violations.length === 0, role, violations };
}

/**
 * Pillar 2 & 7 / Multi-Archetype Anti-Repetition & Instancing Budget Guard (Star-Rush-Reborn R502):
 * Ensures procedural/Blender environment sets expand distinct silhouette archetypes (>=4 buildings,
 * >=3 foliage) while preserving 100% MikkTSpace TANGENT VEC4 coverage and bounding added draw calls
 * via InstancedMesh material reuse + per-instance setColorAt variation.
 */
export function auditArchetypeInstancingBudget({
  buildingArchetypes = 0,
  minBuildingArchetypes = 4,
  foliageArchetypes = 0,
  minFoliageArchetypes = 3,
  totalPrimitives = 0,
  tangentPrimitives = 0,
  instancingMaterialReuse = true,
  perInstanceColorVariation = true,
  addedDrawCalls = 0,
  maxAddedDrawCalls = 60,
} = {}) {
  const violations = [];
  if ((buildingArchetypes ?? 0) < minBuildingArchetypes) {
    violations.push(`INSUFFICIENT_BUILDING_ARCHETYPES(${buildingArchetypes}<${minBuildingArchetypes})`);
  }
  if ((foliageArchetypes ?? 0) < minFoliageArchetypes) {
    violations.push(`INSUFFICIENT_FOLIAGE_ARCHETYPES(${foliageArchetypes}<${minFoliageArchetypes})`);
  }
  const safeTotal = Math.max(0, Number(totalPrimitives) || 0);
  const safeTangents = Math.max(0, Number(tangentPrimitives) || 0);
  const tangentCoveragePct = safeTotal > 0 ? Number(((safeTangents / safeTotal) * 100).toFixed(2)) : 0;
  if (safeTotal === 0 || safeTangents < safeTotal) {
    violations.push(`INCOMPLETE_MIKKTSPACE_TANGENTS(${safeTangents}/${safeTotal})`);
  }
  if (instancingMaterialReuse !== true) {
    violations.push("MISSING_INSTANCED_MATERIAL_REUSE");
  }
  if (perInstanceColorVariation !== true) {
    violations.push("MISSING_PER_INSTANCE_COLOR_VARIATION");
  }
  if ((addedDrawCalls ?? 0) > maxAddedDrawCalls) {
    violations.push(`ARCHETYPE_DRAW_CALL_OVERHEAD_EXCEEDED(${addedDrawCalls}>${maxAddedDrawCalls})`);
  }
  return { ok: violations.length === 0, tangentCoveragePct, violations };
}

/**
 * Pillar 3 / Racing 3C: High-Speed Loss-of-Grip Recovery Envelope Auditor (Star-Rush-Reborn R509).
 * Prevents low-speed (e.g. 75 km/h, 1.9 deg slip) checks from masquerading as high-speed loss-of-grip
 * recovery proof: requires peak speed >= minPeakSpeedKmh (105 km/h), real slip excursion >= minPeakSlipDeg,
 * no spinout (> maxSpinoutDeg), and settled end slip <= maxSettledSlipDeg within maxRecoverySec.
 */
export function auditHighSpeedRecoveryEnvelope(
  samples = [],
  {
    minPeakSpeedKmh = 105,
    minPeakSlipDeg = 8.0,
    maxSpinoutDeg = 55.0,
    maxSettledSlipDeg = 3.5,
    maxRecoverySec = 2.5,
  } = {},
) {
  const violations = [];
  if (!Array.isArray(samples) || samples.length < 2) {
    return {
      ok: false,
      peakSpeedKmh: 0,
      peakSlipDeg: 0,
      settledSlipDeg: 0,
      recoveryDurationSec: null,
      violations: ["INSUFFICIENT_RECOVERY_SAMPLES"],
    };
  }
  let peakSpeedKmh = 0;
  let peakSlipDeg = 0;
  let peakSlipTimeSec = Number(samples[0].tSec ?? 0);
  for (const s of samples) {
    const spd = Math.abs(Number(s.speedKmh ?? 0));
    const slip = Math.abs(Number(s.slipDeg ?? 0));
    if (spd > peakSpeedKmh) peakSpeedKmh = spd;
    if (slip > peakSlipDeg) {
      peakSlipDeg = slip;
      peakSlipTimeSec = Number(s.tSec ?? 0);
    }
  }
  const last = samples[samples.length - 1];
  const settledSlipDeg = Math.abs(Number(last.slipDeg ?? 0));
  let recoveryDurationSec = null;
  for (const s of samples) {
    const t = Number(s.tSec ?? 0);
    if (t >= peakSlipTimeSec && Math.abs(Number(s.slipDeg ?? 0)) <= maxSettledSlipDeg) {
      recoveryDurationSec = Number((t - peakSlipTimeSec).toFixed(3));
      break;
    }
  }
  if (peakSpeedKmh < minPeakSpeedKmh) {
    violations.push(`PEAK_SPEED_BELOW_HIGH_SPEED_ENVELOPE(${peakSpeedKmh.toFixed(1)}<${minPeakSpeedKmh}km/h)`);
  }
  if (peakSlipDeg < minPeakSlipDeg) {
    violations.push(`INSUFFICIENT_SLIP_EXCURSION(${peakSlipDeg.toFixed(1)}<${minPeakSlipDeg}deg)`);
  }
  if (peakSlipDeg > maxSpinoutDeg) {
    violations.push(`UNCONTROLLED_SPINOUT(${peakSlipDeg.toFixed(1)}>${maxSpinoutDeg}deg)`);
  }
  if (settledSlipDeg > maxSettledSlipDeg) {
    violations.push(`FAILED_TO_DAMP_SLIP(${settledSlipDeg.toFixed(2)}>${maxSettledSlipDeg}deg)`);
  }
  if (recoveryDurationSec === null || recoveryDurationSec > maxRecoverySec) {
    violations.push(`RECOVERY_TOO_SLOW(${recoveryDurationSec ?? "never"}>${maxRecoverySec}s)`);
  }
  return {
    ok: violations.length === 0,
    peakSpeedKmh: Number(peakSpeedKmh.toFixed(2)),
    peakSlipDeg: Number(peakSlipDeg.toFixed(2)),
    settledSlipDeg: Number(settledSlipDeg.toFixed(2)),
    recoveryDurationSec,
    violations,
  };
}

/**
 * Pillar 7 / Shadow Pass Budget Guard for Low/Distant Instanced Props (Star-Rush-Reborn R508:
 * disabling castShadow on shrubs/guardrails/rocks/signs/harbor boats cut -833K tris and boosted
 * RTX 5070 1080p FPS from 240.71 to 296.39, +23.1%, while preserving hero/building/car shadows).
 */
const DEFAULT_CULLABLE_SHADOW_CATEGORIES = new Set(["shrub", "guardrail", "rock", "sign", "distant_boat", "small_prop"]);

export function auditSmallPropShadowBudget(
  props = [],
  { maxShadowCastingLowProps = 0, apply = false } = {},
) {
  const offending = [];
  let disabledCount = 0;
  let estimatedSavedTriangles = 0;
  for (const p of props) {
    if (!p || typeof p !== "object") continue;
    const cat = String(p.category || "").toLowerCase();
    const isCullable = DEFAULT_CULLABLE_SHADOW_CATEGORIES.has(cat) || p.lowSilhouette === true;
    if (isCullable && p.castShadow === true) {
      offending.push(p.name || cat || "unnamed_prop");
      estimatedSavedTriangles += Math.max(0, Number(p.triangles ?? 0)) * Math.max(1, Number(p.instanceCount ?? 1));
      if (apply) {
        p.castShadow = false;
        disabledCount += 1;
      }
    }
  }
  const ok = apply ? true : offending.length <= maxShadowCastingLowProps;
  return {
    ok,
    offendingCount: offending.length,
    offending,
    disabledCount,
    estimatedSavedTriangles,
  };
}

/**
 * Pillar 2 / Multi-Tier World Overlay De-Overlap Guard (MOBA-Like R623):
 * When UI priority tiers expand (e.g. 3 tiers -> 4 tiers: player=4, enemyHero=3),
 * keeping a hardcoded anchor threshold (priorityRank >= 3) silently disables
 * de-overlapping for all sub-tier enemy heroes in 5v5. Audits both anchor-rank
 * parameterization and residual same-tier overlap.
 */
export function auditMultiTierOverlayDeoverlap(
  overlays = [],
  { anchorPriorityRank = null, minSeparationPx = 18 } = {},
) {
  const violations = [];
  if (!Array.isArray(overlays) || overlays.length === 0) {
    return {
      ok: false,
      maxPriorityRank: null,
      effectiveAnchorRank: anchorPriorityRank,
      overlappingSameTierPairs: 0,
      violations: ["MISSING_OVERLAYS"],
    };
  }
  const ranks = overlays.map((o) => Number(o?.priorityRank)).filter((r) => Number.isFinite(r));
  if (ranks.length !== overlays.length) {
    return {
      ok: false,
      maxPriorityRank: null,
      effectiveAnchorRank: anchorPriorityRank,
      overlappingSameTierPairs: 0,
      violations: ["INVALID_PRIORITY_RANK"],
    };
  }
  const maxPriorityRank = Math.max(...ranks);
  const effectiveAnchorRank = Number.isFinite(Number(anchorPriorityRank))
    ? Number(anchorPriorityRank)
    : maxPriorityRank;

  const subTierFrozenCount = overlays.filter(
    (o) => Number(o.priorityRank) < maxPriorityRank && Number(o.priorityRank) >= effectiveAnchorRank,
  ).length;
  if (subTierFrozenCount > 1) {
    violations.push(
      `ANCHOR_RANK_DISABLES_SUBTIER_DEOVERLAP(anchor=${effectiveAnchorRank}<maxRank=${maxPriorityRank},frozen=${subTierFrozenCount})`,
    );
  }

  let overlappingSameTierPairs = 0;
  for (let i = 0; i < overlays.length; i += 1) {
    for (let j = i + 1; j < overlays.length; j += 1) {
      const a = overlays[i];
      const b = overlays[j];
      if (Number(a.priorityRank) !== Number(b.priorityRank)) continue;
      const dist = Math.hypot((Number(a.x) || 0) - (Number(b.x) || 0), (Number(a.y) || 0) - (Number(b.y) || 0));
      if (dist < minSeparationPx) {
        overlappingSameTierPairs += 1;
      }
    }
  }
  if (overlappingSameTierPairs > 0) {
    violations.push(`SAME_TIER_CLUMPING_UNRESOLVED(pairs=${overlappingSameTierPairs},minSep=${minSeparationPx}px)`);
  }

  return {
    ok: violations.length === 0,
    maxPriorityRank,
    effectiveAnchorRank,
    subTierFrozenCount,
    overlappingSameTierPairs,
    violations,
  };
}

/**
 * Pillar 2 / 5v5 Cluster Health-Bar Horizontal Tie-Breaker & Cast-Windup Bezel Enclosure Guard
 * (codifying MOBA-Like R642, +0 DC, 102 FPS / p95 13.1ms):
 * 1) Cast-windup bar must stay enclosed inside the hero bezel (`bezelTop >= windupY + windupBackH * 0.5`).
 * 2) When vertical de-overlap lift saturates `maxVerticalLiftM` (default 4.2m) in dense 5v5 clusters,
 *    bounded camera-right horizontal offset (`|horizontalOffsetM| <= maxHorizontalOffsetM`, default 1.15m)
 *    must separate saturated neighbors without drifting off-actor.
 */
export function auditClusterHealthBarTieBreaker(
  bars = [],
  { maxVerticalLiftM = 4.2, maxHorizontalOffsetM = 1.15, minHorizontalSeparationM = 0.35 } = {},
) {
  const violations = [];
  if (!Array.isArray(bars) || bars.length === 0) {
    return {
      ok: false,
      totalBars: 0,
      saturatedCount: 0,
      bezelClippedCount: 0,
      horizontalOverflowCount: 0,
      violations: ["MISSING_HEALTH_BARS"],
    };
  }

  let saturatedCount = 0;
  let bezelClippedCount = 0;
  let horizontalOverflowCount = 0;
  const saturated = [];

  for (let i = 0; i < bars.length; i += 1) {
    const b = bars[i] || {};
    const id = String(b.id ?? `bar_${i}`);
    const verticalLiftM = Number(b.verticalLiftM ?? 0);
    const horizontalOffsetM = Number(b.horizontalOffsetM ?? 0);
    if (!Number.isFinite(verticalLiftM) || !Number.isFinite(horizontalOffsetM)) {
      violations.push(`INVALID_BAR_OFFSETS(${id})`);
      continue;
    }
    if (Math.abs(horizontalOffsetM) > maxHorizontalOffsetM + 1e-6) {
      horizontalOverflowCount += 1;
      violations.push(`HORIZONTAL_TIEBREAKER_OVERFLOW(${id},offset=${horizontalOffsetM.toFixed(2)}>${maxHorizontalOffsetM})`);
    }
    if (b.hasCastWindup) {
      const windupY = Number(b.windupY);
      const windupBackH = Number(b.windupBackH);
      const bezelTop = Number(b.bezelTop);
      if (!Number.isFinite(windupY) || !Number.isFinite(windupBackH) || !Number.isFinite(bezelTop)) {
        violations.push(`INVALID_WINDUP_BEZEL_METRICS(${id})`);
      } else {
        const requiredTop = windupY + windupBackH * 0.5;
        if (bezelTop < requiredTop - 1e-4) {
          bezelClippedCount += 1;
          violations.push(`CAST_WINDUP_BEZEL_CLIPPED(${id},bezelTop=${bezelTop.toFixed(3)}<${requiredTop.toFixed(3)})`);
        }
      }
    }
    if (verticalLiftM >= maxVerticalLiftM - 1e-4) {
      saturatedCount += 1;
      saturated.push({ id, horizontalOffsetM });
    }
  }

  for (let i = 0; i < saturated.length; i += 1) {
    for (let j = i + 1; j < saturated.length; j += 1) {
      const sep = Math.abs(saturated[i].horizontalOffsetM - saturated[j].horizontalOffsetM);
      if (sep < minHorizontalSeparationM - 1e-6) {
        violations.push(
          `SATURATED_CLUSTER_UNSEPARATED(${saturated[i].id},${saturated[j].id},sep=${sep.toFixed(2)}<${minHorizontalSeparationM})`,
        );
      }
    }
  }

  return {
    ok: violations.length === 0,
    totalBars: bars.length,
    saturatedCount,
    bezelClippedCount,
    horizontalOverflowCount,
    violations,
  };
}

/**
 * 3-Pass Iterative Horizontal Healthbar Fan-Out, Active Cast-Windup Clearance &
 * Impacted-Target De-Overlap Priority
 * - Codified from MOBA-Like R649: single-pass lateral tie-breakers can push bar C
 *   onto bar B in 5v5 clumps; adding +0.14 world vertical stackThicknessWorld during
 *   active cast windup and running 3 iterative horizontal fan-out passes within
 *   maxShiftNdc = maxShiftWorld * ndcPerWorldX eliminates 7-hero pileup overlap at +0 DC.
 * - Absorbs MOBA-Like R677: recently damaged non-player heroes (`ghostRatio > hpRatio + 0.004`)
 *   receive a +0.25 de-overlap priority boost (`Player > Active Cast > Impacted Target > Default`)
 *   and an ivory impact frame (`0xfff3d6`) at +0 DC so hit targets stay unoccluded on impact frames.
 */
export function resolveMultiPassHealthBarFanOut(
  bars = [],
  {
    maxY = 0.88,
    ndcPerWorldX = 0.08,
    ndcPerWorldY = 0.08,
    baseStackThicknessWorld = 0.42,
    castWindupExtraWorld = 0.14,
    minHorizSepNdc = 0.055,
    maxShiftWorld = 1.65,
    passes = 3,
    impactedTargetPriorityBoost = 0.25,
    impactGhostDeltaThreshold = 0.004,
    impactFrameColorHex = 0xfff3d6,
    heroScreenHeightPx = null,
    structureScreenHeightPx = null,
    minHeroToStructureRatio = 0.25,
  } = {},
) {
  const violations = [];
  if (!Array.isArray(bars) || bars.length === 0) {
    return {
      ok: false,
      passesApplied: 0,
      saturatedCount: 0,
      windupClearanceAppliedCount: 0,
      impactedTargetCount: 0,
      remainingOverlapPairs: 0,
      maxAbsShiftNdc: 0,
      resolved: [],
      violations: ["MISSING_HEALTH_BARS"],
    };
  }

  const maxShiftNdc = Math.max(0, Number(maxShiftWorld) * Number(ndcPerWorldX));
  const passCount = Math.max(0, Math.floor(Number(passes)));
  const impactBoost = Number.isFinite(Number(impactedTargetPriorityBoost)) ? Math.max(0, Number(impactedTargetPriorityBoost)) : 0.25;
  const ghostDeltaThr = Number.isFinite(Number(impactGhostDeltaThreshold)) ? Math.max(0, Number(impactGhostDeltaThreshold)) : 0.004;
  const items = [];
  for (let i = 0; i < bars.length; i += 1) {
    const b = bars[i];
    const id = String(b?.id ?? `bar_${i}`);
    const ndcX = Number(b?.ndcX);
    const ndcY = Number(b?.ndcY);
    if (!Number.isFinite(ndcX) || !Number.isFinite(ndcY)) {
      violations.push(`INVALID_HEALTH_BAR_COORDS(${id})`);
      continue;
    }
    const hasHp = b?.hpRatio !== undefined && b?.hpRatio !== null;
    const hasGhost = b?.ghostRatio !== undefined && b?.ghostRatio !== null;
    const hpRatio = hasHp ? Number(b.hpRatio) : null;
    const ghostRatio = hasGhost ? Number(b.ghostRatio) : null;
    if (
      (hasHp && (!Number.isFinite(hpRatio) || hpRatio < 0 || hpRatio > 1)) ||
      (hasGhost && (!Number.isFinite(ghostRatio) || ghostRatio < 0 || ghostRatio > 1))
    ) {
      violations.push(`INVALID_HEALTH_BAR_RATIO(${id})`);
      continue;
    }
    const rawKind = b?.barKind === undefined || b?.barKind === null ? "hero" : String(b.barKind);
    if (rawKind !== "hero" && rawKind !== "structure") {
      violations.push(`INVALID_HEALTH_BAR_KIND(${id}:${rawKind})`);
      continue;
    }
    const isPlayer = b?.isPlayer === true;
    const isImpactedTarget =
      !isPlayer &&
      (b?.isImpactedTarget === true || (hasHp && hasGhost && ghostRatio > hpRatio + ghostDeltaThr));
    const hasCastWindup = b?.hasCastWindup === true;
    const baseThick = Number.isFinite(Number(b?.baseThicknessWorld))
      ? Number(b.baseThicknessWorld)
      : baseStackThicknessWorld;
    const stackThicknessWorld = baseThick + (hasCastWindup ? castWindupExtraWorld : 0);
    const basePriorityRank = Number(b?.priorityRank ?? 0);
    items.push({
      id,
      barKind: rawKind,
      priorityRank: basePriorityRank + (isImpactedTarget ? impactBoost : 0),
      isImpactedTarget,
      impactFrameColorHex: isImpactedTarget ? impactFrameColorHex : null,
      origNdcX: ndcX,
      ndcX,
      origNdcY: ndcY,
      ndcY: Math.min(maxY, ndcY),
      hasCastWindup,
      stackThicknessWorld,
      stackThicknessNdc: stackThicknessWorld * ndcPerWorldY,
      saturated: ndcY >= maxY - 1e-6,
    });
  }

  if (violations.length > 0) {
    return {
      ok: false,
      passesApplied: 0,
      saturatedCount: 0,
      windupClearanceAppliedCount: 0,
      impactedTargetCount: 0,
      remainingOverlapPairs: 0,
      maxAbsShiftNdc: 0,
      resolved: [],
      violations,
    };
  }

  // Higher priority anchors first; deterministic tie-break by origNdcX then id
  items.sort((a, b) => b.priorityRank - a.priorityRank || a.origNdcX - b.origNdcX || a.id.localeCompare(b.id));

  // Pass 0: vertical stacking with +0.14 active cast-windup clearance up to maxY
  for (let i = 0; i < items.length; i += 1) {
    const cur = items[i];
    for (let j = 0; j < i; j += 1) {
      const prev = items[j];
      const dx = Math.abs(cur.ndcX - prev.ndcX);
      const reqY = Math.max(cur.stackThicknessNdc, prev.stackThicknessNdc);
      if (dx < minHorizSepNdc - 1e-6 && Math.abs(cur.ndcY - prev.ndcY) < reqY - 1e-6) {
        const lifted = prev.ndcY + reqY;
        if (lifted >= maxY - 1e-6) {
          cur.ndcY = maxY;
          cur.saturated = true;
        } else {
          cur.ndcY = lifted;
        }
      }
    }
  }

  // Iterative multi-pass horizontal fan-out for bars that remain vertically overlapping.
  // Keeping monotonic origNdcX left-to-right ordering and alternating directional sweeps
  // prevents bar C from crossing bar B and prevents equal-priority pairs from pushing back
  // into already-separated anchors (MOBA-Like R649).
  const order = items.slice().sort((a, b) => a.origNdcX - b.origNdcX || a.id.localeCompare(b.id));
  const clampX = (it, val) => Math.max(it.origNdcX - maxShiftNdc, Math.min(it.origNdcX + maxShiftNdc, val));
  for (let pass = 0; pass < passCount; pass += 1) {
    const forward = pass % 2 === 0;
    const start = forward ? 0 : order.length - 2;
    const end = forward ? order.length - 1 : -1;
    const step = forward ? 1 : -1;
    for (let k = start; k !== end; k += step) {
      const left = order[k];
      const right = order[k + 1];
      const reqY = Math.max(left.stackThicknessNdc, right.stackThicknessNdc);
      if (Math.abs(left.ndcY - right.ndcY) >= reqY - 1e-6) continue;
      const gap = right.ndcX - left.ndcX;
      if (gap >= minHorizSepNdc - 1e-6) continue;

      const needed = minHorizSepNdc - gap;
      const preferPushRight =
        left.priorityRank > right.priorityRank
          ? true
          : right.priorityRank > left.priorityRank
            ? false
            : forward;
      if (preferPushRight) {
        const nextR = clampX(right, right.ndcX + needed);
        const rem = needed - (nextR - right.ndcX);
        right.ndcX = nextR;
        if (rem > 1e-6) left.ndcX = clampX(left, left.ndcX - rem);
      } else {
        const nextL = clampX(left, left.ndcX - needed);
        const rem = needed - (left.ndcX - nextL);
        left.ndcX = nextL;
        if (rem > 1e-6) right.ndcX = clampX(right, right.ndcX + rem);
      }
    }
  }

  let remainingOverlapPairs = 0;
  let heroOverlapPairs = 0;
  let heroStructureOverlapPairs = 0;
  let maxAbsShiftNdc = 0;
  let saturatedCount = 0;
  let windupClearanceAppliedCount = 0;
  let impactedTargetCount = 0;

  for (const it of items) {
    if (it.saturated) saturatedCount += 1;
    if (it.hasCastWindup) windupClearanceAppliedCount += 1;
    if (it.isImpactedTarget) impactedTargetCount += 1;
    const shift = Math.abs(it.ndcX - it.origNdcX);
    if (shift > maxAbsShiftNdc) maxAbsShiftNdc = shift;
  }

  for (let i = 0; i < items.length; i += 1) {
    for (let j = i + 1; j < items.length; j += 1) {
      const a = items[i];
      const b = items[j];
      const reqY = Math.max(a.stackThicknessNdc, b.stackThicknessNdc);
      const dy = Math.abs(a.ndcY - b.ndcY);
      const dx = Math.abs(a.ndcX - b.ndcX);
      if (dy < reqY - 1e-5 && dx < minHorizSepNdc - 1e-5) {
        remainingOverlapPairs += 1;
        if (a.barKind === "hero" && b.barKind === "hero") {
          heroOverlapPairs += 1;
        } else if (a.barKind !== b.barKind) {
          heroStructureOverlapPairs += 1;
        }
        violations.push(`HEALTHBAR_OVERLAP_REMAINING(${a.id},${b.id},dx=${dx.toFixed(4)}<${minHorizSepNdc})`);
      }
    }
  }

  let heroToStructureScreenHeightRatio = null;
  let structureDominatesHeroRisk = false;
  const hasHeroPx = heroScreenHeightPx !== null && heroScreenHeightPx !== undefined;
  const hasStructPx = structureScreenHeightPx !== null && structureScreenHeightPx !== undefined;
  if (hasHeroPx || hasStructPx) {
    const hPx = Number(heroScreenHeightPx);
    const sPx = Number(structureScreenHeightPx);
    const minRatio = Number(minHeroToStructureRatio);
    if (!Number.isFinite(hPx) || hPx <= 0 || !Number.isFinite(sPx) || sPx <= 0 || !Number.isFinite(minRatio) || minRatio <= 0) {
      violations.push("INVALID_SCREEN_HEIGHT_RATIO_INPUT");
    } else {
      heroToStructureScreenHeightRatio = Number((hPx / sPx).toFixed(4));
      if (heroToStructureScreenHeightRatio < minRatio - 1e-6) {
        structureDominatesHeroRisk = true;
        violations.push(`STRUCTURE_DOMINATES_HERO_SCALE(${heroToStructureScreenHeightRatio}<${minRatio})`);
      }
    }
  }

  return {
    ok: violations.length === 0,
    passesApplied: passCount,
    saturatedCount,
    windupClearanceAppliedCount,
    impactedTargetCount,
    remainingOverlapPairs,
    screenSpaceOverlapCount: remainingOverlapPairs,
    heroOverlapPairs,
    heroStructureOverlapPairs,
    heroToStructureScreenHeightRatio,
    structureDominatesHeroRisk,
    maxAbsShiftNdc: Number(maxAbsShiftNdc.toFixed(4)),
    resolved: items.map((it) => ({
      id: it.id,
      ndcX: Number(it.ndcX.toFixed(4)),
      ndcY: Number(it.ndcY.toFixed(4)),
      effectivePriorityRank: Number(it.priorityRank.toFixed(3)),
      isImpactedTarget: it.isImpactedTarget,
      impactFrameColorHex: it.impactFrameColorHex,
      stackThicknessWorld: Number(it.stackThicknessWorld.toFixed(3)),
      saturated: it.saturated,
    })),
    violations,
  };
}

/**
 * Pillar 2 / 5v5 Duplicate-Hero Scoreboard Disambiguation Guard (MOBA-Like R633 closing R567):
 * When multiple squad members share the same hero archetype or bot role (e.g., 5v5 with
 * multiple Veyra allies or Red Bots), the scoreboard must assign unique per-team display
 * labels (e.g. "Veyra [YOU]" vs "Veyra (Bot #2)", "Red Bot #1" vs "Red Bot #2") and
 * report independent finite level/hp stats rather than colliding labels.
 */
export function auditSquadScoreboardDisambiguation(
  entries = [],
  { requireIndependentStats = true } = {},
) {
  const violations = [];
  if (!Array.isArray(entries) || entries.length === 0) {
    return {
      ok: false,
      totalEntries: 0,
      duplicateDisplayNames: [],
      invalidStatIds: [],
      violations: ["MISSING_SCOREBOARD_ENTRIES"],
    };
  }
  const seenByTeam = new Map();
  const duplicateDisplayNames = [];
  const invalidStatIds = [];

  for (let idx = 0; idx < entries.length; idx += 1) {
    const e = entries[idx];
    const team = String(e?.team ?? "default").trim().toLowerCase();
    const displayName = String(e?.displayName ?? "").trim();
    const id = String(e?.id ?? `row_${idx}`);
    if (!displayName) {
      violations.push(`EMPTY_SCOREBOARD_DISPLAY_NAME(${id})`);
      continue;
    }
    const key = `${team}::${displayName.toLowerCase()}`;
    if (seenByTeam.has(key)) {
      duplicateDisplayNames.push(`${team}:${displayName}`);
    } else {
      seenByTeam.set(key, id);
    }
    if (requireIndependentStats) {
      const lv = Number(e?.level);
      const hp = Number(e?.hp);
      if (!Number.isFinite(lv) || lv < 1 || !Number.isFinite(hp) || hp < 0) {
        invalidStatIds.push(id);
      }
    }
  }
  if (duplicateDisplayNames.length > 0) {
    violations.push(`DUPLICATE_SCOREBOARD_DISPLAY_NAME(${duplicateDisplayNames.join(",")})`);
  }
  if (invalidStatIds.length > 0) {
    violations.push(`INVALID_SCOREBOARD_STATS(${invalidStatIds.join(",")})`);
  }
  return {
    ok: violations.length === 0,
    totalEntries: entries.length,
    duplicateDisplayNames,
    invalidStatIds,
    violations,
  };
}

/**
 * Audit multi-unit spatial audio voice-stealing priority and AoE deadline
 * fallback (codified from MOBA-Like R644: under maxVoices=16, non-critical
 * AI/minion hits at rank 6 stole player skill casts at rank 5 and AoE bursts
 * pushed player cues past maxAhead/maxPending; promoting player skill casts
 * to rank 8, ult to 9, kill/structure to 10 + immediate at=now fallback
 * dropped 5v5 stolenVoices 2->0 at +0 DC).
 */
export function auditSpatialAudioVoiceStealPriority(policy, telemetry = null, opts = {}) {
  const minMaxVoices = Number.isFinite(opts.minMaxVoices) ? opts.minMaxVoices : 8;
  const maxAllowedStolenCritical = Number.isFinite(opts.maxAllowedStolenCritical)
    ? opts.maxAllowedStolenCritical
    : 0;
  const violations = [];

  if (!policy || typeof policy !== "object") {
    return {
      ok: false,
      violations: ["MISSING_AUDIO_STEAL_POLICY"],
    };
  }

  const maxVoices = Number(policy.maxVoices);
  const aiHitRank = Number(policy.aiHitRank);
  const playerSkillRank = Number(policy.playerSkillRank);
  const playerUltRank = Number(policy.playerUltRank);
  const killOrStructureRank = Number(policy.killOrStructureRank);
  const allowImmediateAoeFallback = Boolean(policy.allowImmediateAoeFallback);

  if (!Number.isFinite(maxVoices) || maxVoices < minMaxVoices) {
    violations.push(`INSUFFICIENT_MAX_VOICES(${maxVoices}<${minMaxVoices})`);
  }
  if (!Number.isFinite(aiHitRank) || !Number.isFinite(playerSkillRank)) {
    violations.push("MISSING_STEAL_RANKS");
  } else if (playerSkillRank <= aiHitRank) {
    violations.push(`PLAYER_SKILL_RANK_BELOW_OR_EQUAL_AI_HIT(${playerSkillRank}<=${aiHitRank})`);
  }
  if (Number.isFinite(playerUltRank) && Number.isFinite(playerSkillRank) && playerUltRank < playerSkillRank) {
    violations.push(`PLAYER_ULT_RANK_BELOW_SKILL(${playerUltRank}<${playerSkillRank})`);
  }
  if (
    Number.isFinite(killOrStructureRank) &&
    Number.isFinite(playerUltRank) &&
    killOrStructureRank < playerUltRank
  ) {
    violations.push(`KILL_RANK_BELOW_ULT(${killOrStructureRank}<${playerUltRank})`);
  }
  if (!allowImmediateAoeFallback) {
    violations.push("MISSING_AOE_IMMEDIATE_FALLBACK");
  }

  let stolenCriticalVoices = 0;
  let droppedPlayerSkillCues = 0;
  if (telemetry && typeof telemetry === "object") {
    stolenCriticalVoices = Number(telemetry.stolenCriticalVoices ?? telemetry.stolenVoices ?? 0);
    droppedPlayerSkillCues = Number(telemetry.droppedPlayerSkillCues ?? 0);
    if (!Number.isFinite(stolenCriticalVoices) || stolenCriticalVoices > maxAllowedStolenCritical) {
      violations.push(
        `CRITICAL_PLAYER_VOICE_STOLEN(${stolenCriticalVoices}>${maxAllowedStolenCritical})`,
      );
    }
    if (!Number.isFinite(droppedPlayerSkillCues) || droppedPlayerSkillCues > 0) {
      violations.push(`PLAYER_SKILL_CUE_DROPPED(${droppedPlayerSkillCues})`);
    }
  }

  return {
    ok: violations.length === 0,
    maxVoices,
    rankMarginOverAiHit:
      Number.isFinite(playerSkillRank) && Number.isFinite(aiHitRank)
        ? playerSkillRank - aiHitRank
        : null,
    allowImmediateAoeFallback,
    stolenCriticalVoices,
    droppedPlayerSkillCues,
    violations,
  };
}

// ---------------------------------------------------------------------------
// 6. Built-in Self-Test (--selftest)
// ---------------------------------------------------------------------------

function assert(cond, msg) {
  if (!cond) throw new Error(`SELFTEST_FAIL: ${msg}`);
}

export function runSelfTest() {
  // 1. Eye-level clarity clamp + sky dither GLSL
  const darkWall = { color: { r: 0.04, g: 0.02, b: 0.08 }, envMapIntensity: 1.2 };
  const clarityRes = applyEyeLevelClarityMaterial(darkWall);
  assert(clarityRes.adjustedColor && clarityRes.adjustedEnv, "eye-level clarity should lift dark wall & cap envMap");
  assert(clarityRes.afterLum >= 0.159 && clarityRes.afterLum <= 0.621, `unexpected lum ${clarityRes.afterLum}`);
  assert(SKY_BANDING_DITHER_GLSL.includes("applySkyAntiBandingDither"), "sky dither GLSL missing");

  // 2. Shoulder-to-terrain C1 continuity
  const bRoad = computeShoulderTerrainBlend(4.0);
  const bMid = computeShoulderTerrainBlend(6.5);
  const bTrans = computeShoulderTerrainBlend(9.0);
  const bFar = computeShoulderTerrainBlend(14.0);
  assert(bRoad.road === 1 && bFar.terrain === 1, "road/terrain endpoints must be exact");
  assert(bMid.shoulder > 0 && bTrans.terrain > 0 && bTrans.terrain < 1, "shoulder transition must be smooth");

  // 3. World overlay clarity hierarchy & menu occlusion
  const ov = resolveWorldOverlayClarity([
    { id: "minion1", kind: "minion_hp", x: 500, y: 300, w: 60, h: 10 },
    { id: "champ1", kind: "champion_hp", x: 505, y: 300, w: 80, h: 14 },
    { id: "ult1", kind: "ultimate_or_cc", x: 505, y: 300, w: 80, h: 16 },
  ]);
  assert(ov.remainingOverlaps === 0 && ov.resolvedOverlaps >= 2, "overlay clarity must eliminate overlaps");
  const menuBad = auditArenaMenuOcclusion([{ id: "shop", x: 300, y: 120, w: 500, h: 400, visible: true }]);
  const menuGood = auditArenaMenuOcclusion([{ id: "shop", x: 10, y: 10, w: 120, h: 40, visible: true }]);
  assert(!menuBad.ok && menuGood.ok, "menu occlusion guard must catch center coverage");

  // 4. Signed 3C AimOffset (Batch 14 positive & negative) & Steering
  const aimBad = verifySignedAimOffset({ pitchRad: 0.35, levelDir: [0, 0, -1], pitchedDir: [0, -0.34, -0.94] });
  const aimGood = verifySignedAimOffset({ pitchRad: 0.35, levelDir: [0, 0, -1], pitchedDir: [0, 0.34, -0.94] });
  assert(!aimBad.ok && aimBad.reason === "INVERTED_PITCH_SIGN", "must catch Batch 14 inverted pitch");
  assert(aimGood.ok, "positive pitch up must pass");

  const steerBad = verifySteeringSign({ steerInput: 1, yawDeltaRad: 0.25, rightYawSign: -1 });
  const steerGood = verifySteeringSign({ steerInput: 1, yawDeltaRad: -0.25, rightYawSign: -1 });
  assert(!steerBad.ok && steerBad.reason === "REVERSED_STEERING_SIGN", "must catch reversed steering");
  assert(steerGood.ok, "matching steering sign must pass");

  // 5. ActionInterruptStateMachine exclusive weapon weights
  const fsm = new ActionInterruptStateMachine();
  assert(fsm.transition("reload").ok, "idle->reload ok");
  assert(!fsm.transition("fire").ok, "reload blocks fire without cancel");
  assert(fsm.transition("fire", { allowCancelReload: true }).ok, "cancel reload->fire ok");
  const w = fsm.getLayerWeights();
  assert(w.locomotion === 0 && w.fire === 1 && w.reload === 0, "fire must own weapon bones exclusively");

  // 6. Audio priority bus ducking & eviction
  const bus = new AudioPriorityBus(2);
  bus.trigger({ id: "wind", category: "ambient", priority: 10, startedAtMs: 0 });
  bus.trigger({ id: "step", category: "foley", priority: 40, startedAtMs: 10 });
  const ultRes = bus.trigger({ id: "ult", category: "ultimate", priority: 95, startedAtMs: 20 });
  assert(ultRes.admitted && ultRes.evicted?.id === "wind", "ultimate must evict lowest-priority ambient");
  assert(bus.active.find((v) => v.id === "step")?.duckDb === -4.5, "ultimate must duck mid-priority foley");

  // 7. Dual-scene playable adoption auditor
  const validScene = (sceneId) => ({
    sceneId,
    entryUrl: "http://localhost:4173/",
    baselineBuildId: "main@prev",
    candidateBuildId: "cand@new",
    sameInputAndCamera: true,
    realInputs: ["KeyW", "MouseMove+Y", "KeyR"],
    worstFramePath: "artifacts/worst.png",
    evidenceDir: "artifacts/pair",
    signed3cErrors: 0,
    shuffledBlindConfirmed: true,
    singleDioramaOrPhotometryOnly: false,
    worstCombatDrawCalls: 96,
  });
  assert(auditDualScenePlayableAdoption(validScene("fps-courtyard"), validScene("moba-midlane")).ok, "dual scene pass");
  assert(!auditDualScenePlayableAdoption(validScene("same"), validScene("same")).ok, "same scene must fail");
  const dioramaFail = auditDualScenePlayableAdoption(
    { ...validScene("diorama"), singleDioramaOrPhotometryOnly: true },
    validScene("moba-midlane"),
  );
  assert(!dioramaFail.ok, "single diorama/photometry claim must fail adoption gate");

  // 8. Over-shoulder camera spring-arm & chest clearance
  const camPulled = resolveOverShoulderCameraClip({ wallHitFraction: 0.05, minDistance: 0.65, chestClearance: 0.42 });
  assert(camPulled.pulledIn && camPulled.chestSafe && camPulled.distance >= 0.65, "camera must not clip chest");

  // 9. Chase camera speed-responsive FOV & lateral lag
  const chaseFast = computeChaseCameraDynamics({ speedKmh: 220, maxSpeedKmh: 260, steerInput: 1, dt: 0.05 });
  assert(chaseFast.fov > 58 && chaseFast.lateralOffset < 0 && chaseFast.rollDeg > 0, "chase dynamics must respond");

  // 10. Worst-case combat perf guard catches spawn-idle & >150 drawCalls
  const perfBad = auditWorstCaseCombatPerformance({
    cameraPos: [80, 12, 80],
    combatCentroid: [0, 0, 0],
    drawCalls: 161,
    fps: 50.3,
    p95FrameMs: 19.9,
    visibleCombatEntities: 0,
    instancedPropRatio: 0.4,
  });
  assert(!perfBad.ok && perfBad.violations.length >= 5, "perf guard must catch spawn-idle & over-budget combat");
  const perfGood = auditWorstCaseCombatPerformance({
    cameraPos: [0, 12, 10],
    combatCentroid: [0, 0, 0],
    drawCalls: 132,
    fps: 92,
    p95FrameMs: 12.1,
    visibleCombatEntities: 14,
    instancedPropRatio: 0.88,
  });
  assert(perfGood.ok, "valid worst-case combat perf must pass");

  // 11. Speed-sensitive keyboard steering (high-speed attenuation + short-tap anti-snap + recenter)
  const slowTap = computeSpeedSensitiveKeyboardSteer({ rawSteerInput: 1, speedMps: 10, maxSpeedMps: 72, dtSec: 0.05 });
  const fastTap = computeSpeedSensitiveKeyboardSteer({ rawSteerInput: 1, speedMps: 65, maxSpeedMps: 72, dtSec: 0.05 });
  assert(
    fastTap.effectiveMaxRad < slowTap.effectiveMaxRad && slowTap.nextSteerAngle > 0 && slowTap.nextSteerAngle < slowTap.effectiveMaxRad,
    "keyboard steer must attenuate at high speed and rate-limit short taps",
  );
  const recentered = computeSpeedSensitiveKeyboardSteer({
    rawSteerInput: 0,
    speedMps: 40,
    currentSteerAngle: 0.12,
    dtSec: 0.05,
  });
  assert(recentered.isRecentering && recentered.nextSteerAngle === 0, "releasing key must recenter cleanly");

  // 12. Stylized hero/minion metalness & Fresnel rim budget guard
  const heroDark = auditStylizedMetalnessAndRimBudget({ role: "hero", metalness: 0.85, rimPower: 2.75, rimStrength: 1.0 });
  const minionBlob = auditStylizedMetalnessAndRimBudget({ role: "minion", metalness: 0.15, rimPower: 1.5, rimStrength: 1.3 });
  const heroGood = auditStylizedMetalnessAndRimBudget({ role: "hero", metalness: 0.15, rimPower: 2.75, rimStrength: 1.15 });
  assert(!heroDark.ok && !minionBlob.ok && heroGood.ok, "stylized metalness & rim budget must catch dark armor and neon blobs");

  // 13. Multi-archetype instancing & MikkTSpace tangent budget guard (Star-Rush-Reborn R502)
  const archBad = auditArchetypeInstancingBudget({
    buildingArchetypes: 2,
    foliageArchetypes: 1,
    totalPrimitives: 91,
    tangentPrimitives: 70,
    instancingMaterialReuse: false,
    perInstanceColorVariation: false,
    addedDrawCalls: 110,
  });
  assert(!archBad.ok && archBad.violations.length >= 5, "archetype budget must catch low variety, missing tangents, and draw spikes");
  const archGood = auditArchetypeInstancingBudget({
    buildingArchetypes: 6,
    foliageArchetypes: 4,
    totalPrimitives: 91,
    tangentPrimitives: 91,
    instancingMaterialReuse: true,
    perInstanceColorVariation: true,
    addedDrawCalls: 37,
  });
  assert(archGood.ok && archGood.tangentCoveragePct === 100, "Star-Rush R502 6-building/4-tree instancing profile must pass");

  // 14. High-speed (>=105 km/h) loss-of-grip recovery envelope guard (Star-Rush-Reborn R509)
  const lowSpeedFake = auditHighSpeedRecoveryEnvelope([
    { tSec: 0, speedKmh: 75, slipDeg: 1.9 },
    { tSec: 0.8, speedKmh: 72, slipDeg: 0.4 },
  ]);
  assert(!lowSpeedFake.ok && lowSpeedFake.violations.length >= 2, "75 km/h 1.9 deg must fail high-speed recovery gate");
  const highSpeedGood = auditHighSpeedRecoveryEnvelope([
    { tSec: 0.0, speedKmh: 118, slipDeg: 2.0 },
    { tSec: 0.4, speedKmh: 114, slipDeg: 16.5 },
    { tSec: 1.1, speedKmh: 109, slipDeg: 6.2 },
    { tSec: 1.7, speedKmh: 108, slipDeg: 1.8 },
  ]);
  assert(
    highSpeedGood.ok && highSpeedGood.peakSpeedKmh === 118 && highSpeedGood.recoveryDurationSec === 1.3,
    "valid >=105 km/h loss-of-grip recovery must pass",
  );

  // 15. Low/distant instanced prop castShadow budget guard (Star-Rush-Reborn R508)
  const sceneProps = [
    { name: "coastal_villa", category: "building", castShadow: true, triangles: 8000, instanceCount: 12 },
    { name: "road_shrub", category: "shrub", castShadow: true, triangles: 600, instanceCount: 400 },
    { name: "steel_guardrail", category: "guardrail", castShadow: true, triangles: 400, instanceCount: 534 },
  ];
  const shadowAudit = auditSmallPropShadowBudget(sceneProps, { apply: false });
  assert(!shadowAudit.ok && shadowAudit.offendingCount === 2 && shadowAudit.estimatedSavedTriangles === 453600, "small prop shadow waste must be flagged");
  const shadowFixed = auditSmallPropShadowBudget(sceneProps, { apply: true });
  assert(
    shadowFixed.ok && shadowFixed.disabledCount === 2 && sceneProps[0].castShadow === true && sceneProps[1].castShadow === false,
    "small prop shadow cull must preserve building shadows",
  );

  // 16. Multi-tier world overlay de-overlap anchor guard (MOBA-Like R623 clarity-v2 5-enemy clumping bug)
  const clumpedEnemies = [
    { id: "player", priorityRank: 4, x: 400, y: 300 },
    { id: "enemy_1", priorityRank: 3, x: 600, y: 300 },
    { id: "enemy_2", priorityRank: 3, x: 604, y: 302 },
    { id: "enemy_3", priorityRank: 3, x: 608, y: 301 },
  ];
  const hardcodedAnchorBug = auditMultiTierOverlayDeoverlap(clumpedEnemies, {
    anchorPriorityRank: 3,
    minSeparationPx: 18,
  });
  assert(
    !hardcodedAnchorBug.ok &&
      hardcodedAnchorBug.violations.some((v) => v.startsWith("ANCHOR_RANK_DISABLES_SUBTIER_DEOVERLAP")) &&
      hardcodedAnchorBug.violations.some((v) => v.startsWith("SAME_TIER_CLUMPING_UNRESOLVED")),
    `hardcoded anchorPriorityRank=3 must flag 4-tier sub-tier clumping, got ${JSON.stringify(hardcodedAnchorBug)}`,
  );
  const separatedEnemies = [
    { id: "player", priorityRank: 4, x: 400, y: 300 },
    { id: "enemy_1", priorityRank: 3, x: 600, y: 276 },
    { id: "enemy_2", priorityRank: 3, x: 600, y: 300 },
    { id: "enemy_3", priorityRank: 3, x: 600, y: 324 },
  ];
  const fixedAnchor = auditMultiTierOverlayDeoverlap(separatedEnemies, {
    anchorPriorityRank: 4,
    minSeparationPx: 18,
  });
  assert(
    fixedAnchor.ok && fixedAnchor.overlappingSameTierPairs === 0 && fixedAnchor.subTierFrozenCount === 0,
    `parameterized anchorPriorityRank=4 with separated bars must pass, got ${JSON.stringify(fixedAnchor)}`,
  );
  const emptyOverlays = auditMultiTierOverlayDeoverlap([]);
  assert(!emptyOverlays.ok && emptyOverlays.violations.includes("MISSING_OVERLAYS"), "empty overlays must fail");

  // 17. 5v5 duplicate-hero scoreboard disambiguation guard (MOBA-Like R633 closing R567; AGENTS.md:55)
  const collidingScoreboard = auditSquadScoreboardDisambiguation([
    { id: "p1", team: "blue", displayName: "Veyra", level: 5, hp: 657 },
    { id: "b1", team: "blue", displayName: "Veyra", level: 4, hp: 520 },
    { id: "e1", team: "red", displayName: "Red Bot", level: 4, hp: 410 },
    { id: "e2", team: "red", displayName: "Red Bot", level: 4, hp: 390 },
  ]);
  assert(
    !collidingScoreboard.ok &&
      collidingScoreboard.duplicateDisplayNames.length === 2 &&
      collidingScoreboard.violations.some((v) => v.startsWith("DUPLICATE_SCOREBOARD_DISPLAY_NAME")),
    `undisambiguated 5v5 scoreboard must fail, got ${JSON.stringify(collidingScoreboard)}`,
  );
  const disambiguatedScoreboard = auditSquadScoreboardDisambiguation([
    { id: "p1", team: "blue", displayName: "Veyra [YOU]", level: 5, hp: 657 },
    { id: "b1", team: "blue", displayName: "Veyra (Bot #2)", level: 4, hp: 520 },
    { id: "e1", team: "red", displayName: "Red Bot #1", level: 4, hp: 410 },
    { id: "e2", team: "red", displayName: "Red Bot #2", level: 4, hp: 390 },
  ]);
  assert(
    disambiguatedScoreboard.ok && disambiguatedScoreboard.duplicateDisplayNames.length === 0,
    `disambiguated 5v5 scoreboard must pass, got ${JSON.stringify(disambiguatedScoreboard)}`,
  );
  const missingScoreboard = auditSquadScoreboardDisambiguation([]);
  assert(
    !missingScoreboard.ok && missingScoreboard.violations.includes("MISSING_SCOREBOARD_ENTRIES"),
    "empty scoreboard entries must fail",
  );
  const badStatScoreboard = auditSquadScoreboardDisambiguation([
    { id: "p1", team: "blue", displayName: "Veyra [YOU]", level: 0, hp: -10 },
  ]);
  assert(
    !badStatScoreboard.ok && badStatScoreboard.violations.some((v) => v.startsWith("INVALID_SCOREBOARD_STATS")),
    "invalid level/hp scoreboard entry must fail",
  );

  // 18. 5v5 cluster health-bar horizontal tie-breaker & cast-windup bezel enclosure (MOBA-Like R642)
  const cleanClusterBars = auditClusterHealthBarTieBreaker([
    { id: "hero_a", verticalLiftM: 4.2, horizontalOffsetM: -0.55, hasCastWindup: true, windupY: 0.42, windupBackH: 0.16, bezelTop: 0.50 },
    { id: "hero_b", verticalLiftM: 4.2, horizontalOffsetM: 0.55, hasCastWindup: false },
  ]);
  assert(
    cleanClusterBars.ok && cleanClusterBars.saturatedCount === 2 && cleanClusterBars.bezelClippedCount === 0,
    `clean 5v5 cluster bars must pass, got ${JSON.stringify(cleanClusterBars)}`,
  );
  const brokenClusterBars = auditClusterHealthBarTieBreaker([
    { id: "hero_a", verticalLiftM: 4.2, horizontalOffsetM: 0.0, hasCastWindup: true, windupY: 0.42, windupBackH: 0.16, bezelTop: 0.46 },
    { id: "hero_b", verticalLiftM: 4.2, horizontalOffsetM: 0.1, hasCastWindup: false },
    { id: "hero_c", verticalLiftM: 2.0, horizontalOffsetM: 1.6, hasCastWindup: false },
  ]);
  assert(
    !brokenClusterBars.ok &&
      brokenClusterBars.bezelClippedCount === 1 &&
      brokenClusterBars.horizontalOverflowCount === 1 &&
      brokenClusterBars.violations.some((v) => v.startsWith("CAST_WINDUP_BEZEL_CLIPPED")) &&
      brokenClusterBars.violations.some((v) => v.startsWith("HORIZONTAL_TIEBREAKER_OVERFLOW")) &&
      brokenClusterBars.violations.some((v) => v.startsWith("SATURATED_CLUSTER_UNSEPARATED")),
    `broken 5v5 cluster bars must fail, got ${JSON.stringify(brokenClusterBars)}`,
  );
  const missingClusterBars = auditClusterHealthBarTieBreaker([]);
  assert(
    !missingClusterBars.ok && missingClusterBars.violations.includes("MISSING_HEALTH_BARS"),
    "empty health bars must fail",
  );

  // 19. Multi-unit spatial audio steal-rank & AoE deadline fallback guard (MOBA-Like R644; AGENTS.md:55)
  const cleanAudioSteal = auditSpatialAudioVoiceStealPriority(
    {
      maxVoices: 16,
      aiHitRank: 6,
      playerSkillRank: 8,
      playerUltRank: 9,
      killOrStructureRank: 10,
      allowImmediateAoeFallback: true,
    },
    { stolenCriticalVoices: 0, droppedPlayerSkillCues: 0 },
  );
  assert(
    cleanAudioSteal.ok && cleanAudioSteal.rankMarginOverAiHit === 2,
    `protected player skill steal-rank must pass, got ${JSON.stringify(cleanAudioSteal)}`,
  );
  const brokenAudioSteal = auditSpatialAudioVoiceStealPriority(
    {
      maxVoices: 16,
      aiHitRank: 6,
      playerSkillRank: 5,
      playerUltRank: 7,
      killOrStructureRank: 10,
      allowImmediateAoeFallback: false,
    },
    { stolenCriticalVoices: 2, droppedPlayerSkillCues: 1 },
  );
  assert(
    !brokenAudioSteal.ok &&
      brokenAudioSteal.violations.some((v) => v.startsWith("PLAYER_SKILL_RANK_BELOW_OR_EQUAL_AI_HIT")) &&
      brokenAudioSteal.violations.includes("MISSING_AOE_IMMEDIATE_FALLBACK") &&
      brokenAudioSteal.violations.some((v) => v.startsWith("CRITICAL_PLAYER_VOICE_STOLEN")) &&
      brokenAudioSteal.violations.some((v) => v.startsWith("PLAYER_SKILL_CUE_DROPPED")),
    `unprotected spatial audio steal policy must fail, got ${JSON.stringify(brokenAudioSteal)}`,
  );
  const missingAudioSteal = auditSpatialAudioVoiceStealPriority(null);
  assert(
    !missingAudioSteal.ok && missingAudioSteal.violations.includes("MISSING_AUDIO_STEAL_POLICY"),
    "missing audio steal policy must fail",
  );

  // 20. 3-pass horizontal healthbar fan-out + active cast-windup clearance (MOBA-Like R649; AGENTS.md:55)
  const pileup7 = [
    { id: "hero_1", ndcX: 0.0, ndcY: 0.88, priorityRank: 4, hasCastWindup: true },
    { id: "hero_2", ndcX: 0.01, ndcY: 0.88, priorityRank: 3, hasCastWindup: false },
    { id: "hero_3", ndcX: -0.01, ndcY: 0.88, priorityRank: 3, hasCastWindup: true },
    { id: "hero_4", ndcX: 0.02, ndcY: 0.88, priorityRank: 3, hasCastWindup: false },
    { id: "hero_5", ndcX: -0.02, ndcY: 0.88, priorityRank: 2, hasCastWindup: false },
    { id: "hero_6", ndcX: 0.03, ndcY: 0.88, priorityRank: 2, hasCastWindup: false },
    { id: "hero_7", ndcX: -0.03, ndcY: 0.88, priorityRank: 2, hasCastWindup: false },
  ];
  const threePassRes = resolveMultiPassHealthBarFanOut(pileup7, {
    maxY: 0.88,
    ndcPerWorldX: 0.08,
    minHorizSepNdc: 0.04,
    maxShiftWorld: 2.2,
    passes: 3,
  });
  assert(
    threePassRes.ok &&
      threePassRes.remainingOverlapPairs === 0 &&
      threePassRes.windupClearanceAppliedCount === 2 &&
      threePassRes.resolved.find((r) => r.id === "hero_1").stackThicknessWorld === 0.56,
    `3-pass fan-out must separate 7-hero pileup with +0.14 windup clearance, got ${JSON.stringify(threePassRes)}`,
  );
  const singlePassFail = resolveMultiPassHealthBarFanOut(pileup7, {
    maxY: 0.88,
    ndcPerWorldX: 0.08,
    minHorizSepNdc: 0.04,
    maxShiftWorld: 2.2,
    passes: 1,
  });
  assert(
    !singlePassFail.ok &&
      singlePassFail.remainingOverlapPairs > 0 &&
      singlePassFail.violations.some((v) => v.startsWith("HEALTHBAR_OVERLAP_REMAINING")),
    `1-pass fan-out must expose residual pileup overlap, got ${JSON.stringify(singlePassFail)}`,
  );
  const missingFanOut = resolveMultiPassHealthBarFanOut([]);
  assert(
    !missingFanOut.ok && missingFanOut.violations.includes("MISSING_HEALTH_BARS"),
    "empty fan-out input must fail",
  );
  const invalidFanOut = resolveMultiPassHealthBarFanOut([{ id: "bad", ndcX: NaN, ndcY: 0.5 }]);
  assert(
    !invalidFanOut.ok && invalidFanOut.violations.some((v) => v.startsWith("INVALID_HEALTH_BAR_COORDS")),
    "NaN healthbar coords must fail",
  );

  // 21. R762 impacted-target ivory health frame + +0.25 de-overlap priority boost (MOBA-Like R677; AGENTS.md:55)
  const impactClump = [
    { id: "enemy_idle", ndcX: 0.0, ndcY: 0.88, priorityRank: 3, hpRatio: 0.8, ghostRatio: 0.802 },
    { id: "enemy_hit", ndcX: 0.01, ndcY: 0.88, priorityRank: 3, hpRatio: 0.62, ghostRatio: 0.78 },
    { id: "player_self", ndcX: 0.2, ndcY: 0.88, priorityRank: 4, isPlayer: true, hpRatio: 0.7, ghostRatio: 0.9 },
  ];
  const impactRes = resolveMultiPassHealthBarFanOut(impactClump, {
    maxY: 0.88,
    ndcPerWorldX: 0.08,
    minHorizSepNdc: 0.055,
    maxShiftWorld: 1.65,
    passes: 3,
  });
  const hitBar = impactRes.resolved.find((r) => r.id === "enemy_hit");
  const idleBar = impactRes.resolved.find((r) => r.id === "enemy_idle");
  const playerBar = impactRes.resolved.find((r) => r.id === "player_self");
  const badRatioRes = resolveMultiPassHealthBarFanOut([
    { id: "bad_ratio", ndcX: 0.0, ndcY: 0.5, hpRatio: 1.25, ghostRatio: 0.8 },
  ]);
  assert(
    impactRes.ok &&
      impactRes.impactedTargetCount === 1 &&
      hitBar.isImpactedTarget === true &&
      hitBar.impactFrameColorHex === 0xfff3d6 &&
      hitBar.effectivePriorityRank === 3.25 &&
      Math.abs(hitBar.ndcX - 0.01) < 1e-4 &&
      Math.abs(idleBar.ndcX - 0.0) > 0.03 &&
      idleBar.isImpactedTarget === false &&
      idleBar.impactFrameColorHex === null &&
      playerBar.isImpactedTarget === false &&
      !badRatioRes.ok &&
      badRatioRes.violations.some((v) => v.startsWith("INVALID_HEALTH_BAR_RATIO")),
    `R762 impacted-target de-overlap priority failed: ${JSON.stringify({ impactRes, badRatioRes })}`,
  );

  // 22. R770 MOBA-Like R682 screen-space overlap count + hero-to-structure screen height ratio guard (AGENTS.md:55)
  const scaleOk = resolveMultiPassHealthBarFanOut(impactClump, {
    maxY: 0.88,
    ndcPerWorldX: 0.08,
    minHorizSepNdc: 0.055,
    maxShiftWorld: 1.65,
    passes: 3,
    heroScreenHeightPx: 92,
    structureScreenHeightPx: 280,
    minHeroToStructureRatio: 0.25,
  });
  const scaleDwarfed = resolveMultiPassHealthBarFanOut(impactClump, {
    maxY: 0.88,
    ndcPerWorldX: 0.08,
    minHorizSepNdc: 0.055,
    maxShiftWorld: 1.65,
    passes: 3,
    heroScreenHeightPx: 48,
    structureScreenHeightPx: 320,
    minHeroToStructureRatio: 0.25,
  });
  const scaleInvalid = resolveMultiPassHealthBarFanOut(impactClump, {
    heroScreenHeightPx: -10,
    structureScreenHeightPx: 280,
  });
  assert(
    scaleOk.ok === true &&
      scaleOk.screenSpaceOverlapCount === 0 &&
      scaleOk.heroToStructureScreenHeightRatio === 0.3286 &&
      scaleOk.structureDominatesHeroRisk === false &&
      scaleDwarfed.ok === false &&
      scaleDwarfed.structureDominatesHeroRisk === true &&
      scaleDwarfed.violations.some((v) => v.startsWith("STRUCTURE_DOMINATES_HERO_SCALE")) &&
      scaleInvalid.ok === false &&
      scaleInvalid.violations.includes("INVALID_SCREEN_HEIGHT_RATIO_INPUT"),
    `R770 hero-to-structure ratio guard failed: ${JSON.stringify({ scaleOk, scaleDwarfed, scaleInvalid })}`,
  );

  // 23. R773 MOBA-Like R683 hero vs structure overlap split & low-barracks band separation (AGENTS.md:55)
  const bandClean = resolveMultiPassHealthBarFanOut(
    [
      { id: "hero_veyra", barKind: "hero", ndcX: 0.0, ndcY: 0.72, priorityRank: 4 },
      { id: "hero_kael", barKind: "hero", ndcX: 0.02, ndcY: 0.72, priorityRank: 3 },
      { id: "barracks_low", barKind: "structure", ndcX: 0.01, ndcY: 0.56, priorityRank: 1 },
    ],
    { maxY: 0.88, ndcPerWorldX: 0.08, minHorizSepNdc: 0.055, maxShiftWorld: 1.65, passes: 3 },
  );
  const bandCollide = resolveMultiPassHealthBarFanOut(
    [
      { id: "hero_veyra", barKind: "hero", ndcX: 0.0, ndcY: 0.88, priorityRank: 4 },
      { id: "barracks_high", barKind: "structure", ndcX: 0.005, ndcY: 0.88, priorityRank: 1 },
    ],
    { maxY: 0.88, ndcPerWorldX: 0.08, minHorizSepNdc: 0.055, maxShiftWorld: 0.05, passes: 1 },
  );
  const badKind = resolveMultiPassHealthBarFanOut([{ id: "weird", barKind: "projectile", ndcX: 0, ndcY: 0.5 }]);
  assert(
    bandClean.ok === true &&
      bandClean.heroOverlapPairs === 0 &&
      bandClean.heroStructureOverlapPairs === 0 &&
      bandCollide.ok === false &&
      bandCollide.heroOverlapPairs === 0 &&
      bandCollide.heroStructureOverlapPairs === 1 &&
      badKind.ok === false &&
      badKind.violations.some((v) => v.startsWith("INVALID_HEALTH_BAR_KIND")),
    `R773 hero/structure overlap split failed: ${JSON.stringify({ bandClean, bandCollide, badKind })}`,
  );

  return { ok: true, passed: 23 };
}

if (typeof process !== "undefined" && process.argv?.[1]) {
  const { pathToFileURL } = await import("node:url");
  if (import.meta.url === pathToFileURL(process.argv[1]).href) {
    if (process.argv.includes("--selftest")) {
      const res = runSelfTest();
      console.log(JSON.stringify(res));
    } else {
      console.log("Usage: node game_b_core_client_kit.mjs --selftest");
    }
  }
}
