#!/usr/bin/env node
/**
 * game_b_client_runtime.mjs
 *
 * Game Track B — Unified Browser-Native ESM Client Runtime & Bridges (Zero External Deps).
 * Provides:
 *   1) WebAudioSpatialPriorityEngine: Browser Web Audio HRTF PannerNode + AudioPriorityBus
 *      voice stealing, -4.5 dB critical ducking, listener sync, and pause/resume stale suppression.
 *   2) WorldOverlayDomCoordinator: Priority-ordered world-space healthbar/indicator de-occlusion
 *      and arena menu-coverage guard with layout-thrash-free CSS transform updates.
 *   3) PoseCacheDirtyTracker: 3P locomotion pose cache dirty-checker incorporating moving + damped
 *      strideBlend (fixes FPS-LIke R507 mid-stride freeze when stopping without yaw/pitch change).
 *   4) Unified ESM barrel re-exports from game_b_core_client_kit.mjs & game_b_threejs_adapter.mjs.
 *
 * Browser-safe ESM: node:url is imported lazily only inside the Node CLI --selftest guard.
 */

import {
  AudioPriorityBus,
  resolveWorldOverlayClarity,
  auditArenaMenuOcclusion,
} from "./game_b_core_client_kit.mjs";

export * from "./game_b_core_client_kit.mjs";
export * from "./game_b_threejs_adapter.mjs";

function dbToLinearGain(db) {
  return Math.pow(10, Number(db || 0) / 20);
}

/**
 * Browser Web Audio HRTF + AudioPriorityBus bridge.
 * Accepts a real browser AudioContext (or injectable mock for deterministic Node testing).
 */
export class WebAudioSpatialPriorityEngine {
  constructor({ audioContext = null, maxVoices = 16, staleThresholdMs = 250 } = {}) {
    this.ctx = audioContext;
    this.bus = new AudioPriorityBus(maxVoices);
    this.staleThresholdMs = staleThresholdMs;
    this.paused = false;
    this.pausedAtMs = 0;
    this.voiceNodes = new Map();
    this.listenerState = { pos: [0, 0, 0], forward: [0, 0, -1], up: [0, 1, 0] };
  }

  setPaused(paused, nowMs = Date.now()) {
    this.paused = Boolean(paused);
    if (this.paused) {
      this.pausedAtMs = nowMs;
      if (this.ctx && typeof this.ctx.suspend === "function") {
        this.ctx.suspend();
      }
    } else if (this.ctx && typeof this.ctx.resume === "function") {
      this.ctx.resume();
    }
  }

  updateListener({ pos = [0, 0, 0], forward = [0, 0, -1], up = [0, 1, 0] } = {}) {
    this.listenerState = { pos, forward, up };
    const listener = this.ctx?.listener;
    if (!listener) return;
    if (listener.positionX) {
      listener.positionX.value = pos[0];
      listener.positionY.value = pos[1];
      listener.positionZ.value = pos[2];
    }
    if (listener.forwardX) {
      listener.forwardX.value = forward[0];
      listener.forwardY.value = forward[1];
      listener.forwardZ.value = forward[2];
    }
    if (listener.upX) {
      listener.upX.value = up[0];
      listener.upY.value = up[1];
      listener.upZ.value = up[2];
    }
  }

  triggerSpatialEvent({
    id,
    category = "ambient",
    priority = 10,
    position = [0, 0, 0],
    baseGain = 1.0,
    eventTimeMs = Date.now(),
    nowMs = Date.now(),
  }) {
    if (this.paused) {
      return { admitted: false, reason: "engine_paused", evicted: null };
    }
    if (nowMs - eventTimeMs > this.staleThresholdMs) {
      return { admitted: false, reason: "stale_event_suppressed", evicted: null };
    }

    const res = this.bus.trigger({ id, category, priority, startedAtMs: nowMs });
    if (!res.admitted) {
      return { admitted: false, reason: "voice_priority_rejected", evicted: null };
    }

    if (res.evicted && this.voiceNodes.has(res.evicted.id)) {
      const oldNode = this.voiceNodes.get(res.evicted.id);
      if (typeof oldNode.disconnect === "function") oldNode.disconnect();
      this.voiceNodes.delete(res.evicted.id);
    }

    const activeVoice = this.bus.active.find((v) => v.id === id);
    const effectiveGain = Number((baseGain * dbToLinearGain(activeVoice?.duckDb ?? 0)).toFixed(4));

    let panner = null;
    let gainNode = null;
    if (this.ctx && typeof this.ctx.createPanner === "function" && typeof this.ctx.createGain === "function") {
      panner = this.ctx.createPanner();
      panner.panningModel = "HRTF";
      panner.distanceModel = "inverse";
      panner.refDistance = 1.5;
      panner.maxDistance = 85;
      if (panner.positionX) {
        panner.positionX.value = position[0];
        panner.positionY.value = position[1];
        panner.positionZ.value = position[2];
      }
      gainNode = this.ctx.createGain();
      gainNode.gain.value = effectiveGain;
      panner.connect(gainNode);
      if (this.ctx.destination) gainNode.connect(this.ctx.destination);
      this.voiceNodes.set(id, {
        panner,
        gainNode,
        baseGain,
        disconnect: () => {
          if (typeof panner.disconnect === "function") panner.disconnect();
          if (typeof gainNode.disconnect === "function") gainNode.disconnect();
        },
      });
    } else {
      this.voiceNodes.set(id, { baseGain, gainNode: { gain: { value: effectiveGain } }, position });
    }

    // Re-sync ducking gains across all currently active voices
    for (const v of this.bus.active) {
      const node = this.voiceNodes.get(v.id);
      if (node?.gainNode?.gain) {
        node.gainNode.gain.value = Number((node.baseGain * dbToLinearGain(v.duckDb)).toFixed(4));
      }
    }

    return {
      admitted: true,
      evicted: res.evicted,
      effectiveGain,
      duckDb: activeVoice?.duckDb ?? 0,
      activeCount: this.bus.active.length,
    };
  }
}

/**
 * Priority-ordered world-space healthbar / indicator DOM coordinator + arena menu-occlusion guard.
 * Uses GPU-friendly translate3d transforms without reading layout properties mid-frame.
 */
export class WorldOverlayDomCoordinator {
  constructor(viewport = { width: 1280, height: 720 }) {
    this.viewport = { width: viewport.width, height: viewport.height };
  }

  setViewport(width, height) {
    this.viewport = { width, height };
  }

  updateOverlays(items, menuBoxes = []) {
    const layout = resolveWorldOverlayClarity(items, this.viewport);
    const menuAudit = auditArenaMenuOcclusion(menuBoxes, this.viewport);

    for (const item of layout.items) {
      const el = item.element;
      if (!el || !el.style) continue;
      if (item.hiddenByClutter) {
        el.style.display = "none";
      } else {
        el.style.display = "";
        el.style.transform = `translate3d(${Math.round(item.x)}px, ${Math.round(item.y)}px, 0)`;
        el.style.zIndex = String(100 + Math.round(item.priority || 0));
      }
    }

    return {
      ok: layout.remainingOverlaps === 0 && menuAudit.ok,
      resolvedOverlaps: layout.resolvedOverlaps,
      remainingOverlaps: layout.remainingOverlaps,
      menuAudit,
      items: layout.items,
    };
  }
}

/**
 * 3P Locomotion Pose Cache Dirty-Checker (absorbs FPS-LIke R507 empirical fix).
 * Prevents permanent mid-stride freeze when an actor stops moving without changing yaw/pitch
 * by tracking `moving`, damped `strideBlend`, `yaw`, `pitch`, and `actionState`.
 */
export class PoseCacheDirtyTracker {
  constructor({ epsAngle = 1e-4, epsBlend = 1e-3, dampingRate = 12.0 } = {}) {
    this.epsAngle = epsAngle;
    this.epsBlend = epsBlend;
    this.dampingRate = dampingRate;
    this.strideBlend = 0;
    this.last = null;
  }

  step({ moving = false, yaw = 0, pitch = 0, actionState = "idle", dtSec = 0.016 } = {}) {
    const targetBlend = moving ? 1.0 : 0.0;
    const alpha = 1 - Math.exp(-this.dampingRate * Math.max(0.001, dtSec));
    const nextBlend = this.strideBlend + (targetBlend - this.strideBlend) * alpha;
    this.strideBlend = Math.abs(targetBlend - nextBlend) < this.epsBlend ? targetBlend : nextBlend;

    const dirty =
      !this.last ||
      this.last.moving !== Boolean(moving) ||
      this.last.actionState !== actionState ||
      Math.abs(this.last.yaw - yaw) > this.epsAngle ||
      Math.abs(this.last.pitch - pitch) > this.epsAngle ||
      Math.abs(this.last.strideBlend - this.strideBlend) > this.epsBlend;

    if (dirty) {
      this.last = {
        moving: Boolean(moving),
        yaw,
        pitch,
        actionState,
        strideBlend: this.strideBlend,
      };
    }

    return {
      shouldUpdatePose: dirty,
      strideBlend: Number(this.strideBlend.toFixed(4)),
    };
  }
}

const INDICATOR_OWNERSHIP_PRESETS = Object.freeze({
  player: Object.freeze({
    colorHex: 0xfbbf24,
    css: "#fbbf24",
    opacity: 0.86,
    pulseScale: 1.0,
    chevronColorHex: 0xffe57f,
    chevronOpacity: 0.9,
    castWindupColorHex: 0xffe57f,
    controlRingOpacity: 0.68,
    priority: "critical",
  }),
  enemy: Object.freeze({
    colorHex: 0xf43f5e,
    css: "#f43f5e",
    opacity: 0.84,
    pulseScale: 1.0,
    chevronColorHex: 0xfb7185,
    chevronOpacity: 0.88,
    castWindupColorHex: 0xf43f5e,
    controlRingOpacity: 0.68,
    priority: "critical",
  }),
  ally_bot: Object.freeze({
    colorHex: 0x3b8ca6,
    css: "#3b8ca6",
    opacity: 0.5,
    pulseScale: 0.55,
    chevronColorHex: 0x68b4cc,
    chevronOpacity: 0.48,
    castWindupColorHex: 0x7ab8cc,
    controlRingOpacity: 0.34,
    priority: "subdued",
  }),
  neutral: Object.freeze({
    colorHex: 0xfbbf24,
    css: "#fbbf24",
    opacity: 0.72,
    pulseScale: 0.8,
    chevronColorHex: 0xfcd34d,
    chevronOpacity: 0.7,
    castWindupColorHex: 0xfcd34d,
    controlRingOpacity: 0.5,
    priority: "neutral",
  }),
});

/**
 * Ground Team-Color Ring & Forward-Facing Arrow Config (absorbs MOBA-Like R509 & R692 clarity fix).
 * Keeps ground indicators flush against terrain under 3D units and below floating HP bars
 * (`renderOrder: 40`) by pairing `depthTest: true` + `polygonOffset(-2, -2)` + `renderOrder: 3`.
 * Optional `ownership` (`"player" | "ally_bot" | "enemy" | "neutral"`) enforces +0 DC 3-channel
 * foreground subordination (ground ring/chevron, cast-windup hue split, and control-ring opacity).
 */
export function createGroundTeamIndicatorConfig({
  team = "ally",
  ownership = undefined,
  radius = 0.9,
  headingRad = 0,
  yOffset = 0.02,
} = {}) {
  const palette = {
    ally: { colorHex: 0x38bdf8, css: "#38bdf8", opacity: 0.78 },
    enemy: { colorHex: 0xf43f5e, css: "#f43f5e", opacity: 0.84 },
    neutral: { colorHex: 0xfbbf24, css: "#fbbf24", opacity: 0.72 },
  };
  let ownershipPreset = null;
  let normalizedOwnership = null;
  if (ownership !== undefined) {
    normalizedOwnership = typeof ownership === "string" ? ownership.trim().toLowerCase() : "";
    ownershipPreset = INDICATOR_OWNERSHIP_PRESETS[normalizedOwnership] ?? null;
    if (!ownershipPreset) {
      return { ok: false, error: "invalid_indicator_ownership", ownership, extraDrawCalls: 0 };
    }
  }
  const swatch = ownershipPreset ?? palette[team] ?? palette.neutral;
  const safeRadius = Math.max(0.25, Number(radius) || 0.9);
  const config = {
    ok: true,
    team,
    ringInnerRadius: Number((safeRadius * 0.82).toFixed(3)),
    ringOuterRadius: Number(safeRadius.toFixed(3)),
    arrowLength: Number((safeRadius * 0.42).toFixed(3)),
    headingRad: Number(headingRad) || 0,
    yOffset: Number(yOffset) || 0.02,
    material: {
      color: swatch.colorHex,
      cssColor: swatch.css,
      transparent: true,
      opacity: swatch.opacity,
      depthTest: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    },
    renderOrder: 3,
    extraDrawCalls: 0,
  };
  if (ownershipPreset) {
    config.ownership = normalizedOwnership;
    config.priority = ownershipPreset.priority;
    config.pulseScale = ownershipPreset.pulseScale;
    config.chevronColorHex = ownershipPreset.chevronColorHex;
    config.chevronOpacity = ownershipPreset.chevronOpacity;
    config.castWindupColorHex = ownershipPreset.castWindupColorHex;
    config.controlRingOpacity = ownershipPreset.controlRingOpacity;
  }
  return config;
}

/**
 * Non-Blocking Death Desaturation & Respawn Countdown Coordinator (absorbs MOBA-Like R509 fix).
 * Toggles `data-player-dead="true"` on the root element for CSS canvas desaturation
 * (`html[data-player-dead="true"] #stage canvas`) without blocking center-screen visibility,
 * and cleanly resets state upon fountain respawn / return to lane.
 */
export class DeathRespawnOverlayCoordinator {
  constructor({ rootElement = null, bannerElement = null } = {}) {
    this.rootElement = rootElement;
    this.bannerElement = bannerElement;
    this.dead = false;
    this.remainingSec = 0;
  }

  _syncDom() {
    if (this.rootElement) {
      if (this.rootElement.dataset) {
        if (this.dead) {
          this.rootElement.dataset.playerDead = "true";
        } else {
          delete this.rootElement.dataset.playerDead;
        }
      }
      if (typeof this.rootElement.setAttribute === "function" && typeof this.rootElement.removeAttribute === "function") {
        if (this.dead) {
          this.rootElement.setAttribute("data-player-dead", "true");
        } else {
          this.rootElement.removeAttribute("data-player-dead");
        }
      }
    }
    if (this.bannerElement) {
      if (this.bannerElement.style) {
        this.bannerElement.style.display = this.dead ? "flex" : "none";
        this.bannerElement.style.pointerEvents = "none";
      }
      this.bannerElement.textContent = this.dead
        ? `RESPAWNING IN ${Math.ceil(this.remainingSec)}s`
        : "";
    }
  }

  enterDeath(respawnSec = 5.0) {
    this.dead = true;
    this.remainingSec = Math.max(0.1, Number(respawnSec) || 5.0);
    this._syncDom();
    return { dead: this.dead, remainingSec: Number(this.remainingSec.toFixed(2)), blockingModal: false };
  }

  tick(dtSec = 0.016) {
    if (!this.dead) {
      return { dead: false, remainingSec: 0, respawned: false };
    }
    this.remainingSec = Math.max(0, this.remainingSec - Math.max(0, Number(dtSec) || 0));
    const respawned = this.remainingSec <= 0;
    if (respawned) {
      this.dead = false;
    }
    this._syncDom();
    return { dead: this.dead, remainingSec: Number(this.remainingSec.toFixed(2)), respawned };
  }

  forceRespawn() {
    this.dead = false;
    this.remainingSec = 0;
    this._syncDom();
    return { dead: false, remainingSec: 0, respawned: true };
  }
}

/**
 * Riot Clarity Threat-Tier VFX Profile (absorbs MOBA-Like R510 empirical hierarchy).
 * Separates low-noise minion projectiles from medium hero skills and high-danger tower/ultimate
 * telegraphs, while keeping forward-sharp / rear-dark single-frame directionality.
 */
export function createThreatTierVfxProfile({ sourceKind = "hero", isUltimate = false } = {}) {
  const tiers = {
    minion: { opacity: 0.54, scale: 0.68, priority: 1, headSharpness: 0.62, tailFade: 0.25 },
    hero: { opacity: 0.88, scale: 0.92, priority: 2, headSharpness: 0.86, tailFade: 0.18 },
    tower: { opacity: 1.0, scale: 1.32, priority: 3, headSharpness: 0.96, tailFade: 0.14 },
  };
  const base = tiers[sourceKind] ?? tiers.hero;
  return {
    sourceKind,
    isUltimate: Boolean(isUltimate),
    opacity: isUltimate ? 0.96 : base.opacity,
    scale: isUltimate ? Math.max(base.scale, 1.15) : base.scale,
    priority: isUltimate ? 4 : base.priority,
    headSharpness: base.headSharpness,
    tailFade: base.tailFade,
    telegraphMaterial: isUltimate
      ? {
          accentColor: "#f59e0b",
          dangerColor: "#ef4444",
          transparent: true,
          depthTest: true,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2,
          polygonOffsetUnits: -2,
          renderOrder: 4,
        }
      : null,
  };
}

/**
 * Render-vs-Sim Hitbox Radius Parity Gate (absorbs MOBA-Like R510 <= 2% accuracy bar).
 * Prevents misleading VFX rings or projectiles whose visual radius diverges from authoritative
 * simulation collision radius.
 */
export function auditHitboxVisualParity({ visualRadius, simRadius, maxRelativeError = 0.02 } = {}) {
  const v = Number(visualRadius);
  const s = Number(simRadius);
  if (!Number.isFinite(v) || !Number.isFinite(s) || v <= 0 || s <= 0) {
    return { ok: false, relativeError: 1, reason: "invalid_non_positive_radius" };
  }
  const relativeError = Math.abs(v - s) / s;
  return {
    ok: relativeError <= maxRelativeError,
    relativeError: Number(relativeError.toFixed(5)),
    maxRelativeError,
    reason: relativeError <= maxRelativeError ? "ok" : "visual_sim_radius_mismatch",
  };
}

/**
 * EXPS3 Holographic Sight Parallax Offset (absorbs FPS-LIke R509 modelViewMatrix projection).
 * Projects local view offset with bounded clamp so ADS parallax stays calibrated without
 * clipping the reticle out of the optic window during hip-fire transitions.
 */
export function computeHoloSightParallaxOffset({
  viewLocalX = 0,
  viewLocalY = 0,
  parallaxGain = 0.42,
  clampLimit = 0.45,
} = {}) {
  const limit = Math.max(0.05, Math.abs(Number(clampLimit) || 0.45));
  const gain = Number(parallaxGain) || 0.42;
  const rawX = Number(viewLocalX || 0) * gain;
  const rawY = Number(viewLocalY || 0) * gain;
  const clampedX = Math.max(-limit, Math.min(limit, rawX));
  const clampedY = Math.max(-limit, Math.min(limit, rawY));
  return {
    offsetU: Number(clampedX.toFixed(4)),
    offsetV: Number(clampedY.toFixed(4)),
    wasClamped: clampedX !== rawX || clampedY !== rawY,
  };
}

/**
 * Browser-Native Blender 4.5 +Y Bone Quaternion Conjugation (Zero Node Deps).
 * Computes q_local = inv(parentModelBindQ) * deltaCharQ * parentModelBindQ * restLocalQ
 * so procedural aim/recoil/pitch never flips limbs on 180-deg Blender rest bones.
 */
function qNorm(q) {
  const l = Math.hypot(q[0], q[1], q[2], q[3]);
  return l < 1e-12 ? [0, 0, 0, 1] : [q[0] / l, q[1] / l, q[2] / l, q[3] / l];
}
function qConj(q) {
  return [-q[0], -q[1], -q[2], q[3]];
}
function qMul(a, b) {
  return [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
  ];
}
function qFromAxisAngle(axis, rad) {
  const l = Math.hypot(axis[0], axis[1], axis[2]);
  if (l < 1e-12) return [0, 0, 0, 1];
  const h = rad * 0.5;
  const s = Math.sin(h) / l;
  return qNorm([axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(h)]);
}
export function computeConjugatedBoneLocalQuat({
  parentModelBindQ = [0, 0, 0, 1],
  restLocalQ = [0, 0, 0, 1],
  axis = [1, 0, 0],
  angleRad = 0,
} = {}) {
  const p = qNorm(parentModelBindQ);
  const r = qNorm(restLocalQ);
  const deltaCharQ = qFromAxisAngle(axis, Number(angleRad || 0));
  return qNorm(qMul(qMul(qMul(qConj(p), deltaCharQ), p), r));
}

/**
 * Zero-GC 3-Layer Adaptive Combat Music Bus (absorbs MOBA-Like R529 spatial-3d-v1 duckBus).
 * Drives 3 pre-allocated D-Dorian intensity layers (ambient / skirmish / climax) with:
 * - Hard combined gain ceiling <= 0.36 (prevents mix clipping under heavy SFX)
 * - Automatic -4.5 dB ultimate/stinger ducking (~0.5957x)
 * - Feature-detection on audioContext.createOscillator so mock/headless unit tests never throw
 */
const D_DORIAN_LAYER_HZ = Object.freeze([146.83, 220.0, 293.66]);
const ULT_DUCK_GAIN = Math.pow(10, -4.5 / 20);

export class AdaptiveCombatMusicBus {
  constructor({ audioContext = null, maxCombinedGain = 0.36, ultDuckDb = -4.5 } = {}) {
    this.ctx = audioContext;
    this.maxCombinedGain = Math.min(0.36, Math.max(0.05, Number(maxCombinedGain) || 0.36));
    this.ultDuckGain = Math.pow(10, Math.min(0, Number(ultDuckDb ?? -4.5)) / 20);
    this.supported = Boolean(this.ctx && typeof this.ctx.createOscillator === "function" && typeof this.ctx.createGain === "function");
    this.intensity = 0;
    this.ultDucked = false;
    this.started = false;
    this.masterGain = null;
    this.layerGains = [0, 0, 0];
    this.layerNodes = [];
    this._stateOut = { supported: this.supported, started: false, intensity: 0, ultDucked: false, combinedGain: 0, masterGain: 1 };
  }

  start() {
    if (!this.supported) {
      this._stateOut.supported = false;
      this._stateOut.started = false;
      return this._stateOut;
    }
    if (!this.started) {
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = this.ultDucked ? this.ultDuckGain : 1.0;
      if (this.ctx.destination) this.masterGain.connect(this.ctx.destination);
      for (let i = 0; i < D_DORIAN_LAYER_HZ.length; i += 1) {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        if (osc.frequency && typeof osc.frequency === "object") osc.frequency.value = D_DORIAN_LAYER_HZ[i];
        gain.gain.value = 0;
        osc.connect(gain);
        gain.connect(this.masterGain);
        if (typeof osc.start === "function") osc.start();
        this.layerNodes.push({ osc, gain });
      }
      this.started = true;
      this.setIntensity(this.intensity);
    }
    return this._syncState();
  }

  setIntensity(level = 0) {
    const t = Math.max(0, Math.min(1, Number(level) || 0));
    this.intensity = t;
    const raw0 = 0.14 + 0.04 * (1 - t);
    const raw1 = Math.max(0, Math.min(1, (t - 0.2) / 0.5)) * 0.14;
    const raw2 = Math.max(0, Math.min(1, (t - 0.55) / 0.45)) * 0.14;
    const rawSum = raw0 + raw1 + raw2;
    const scale = rawSum > this.maxCombinedGain ? this.maxCombinedGain / rawSum : 1.0;
    this.layerGains[0] = raw0 * scale;
    this.layerGains[1] = raw1 * scale;
    this.layerGains[2] = raw2 * scale;
    if (this.started) {
      for (let i = 0; i < this.layerNodes.length; i += 1) {
        this.layerNodes[i].gain.gain.value = this.layerGains[i];
      }
    }
    return this._syncState();
  }

  setUltDucking(active = false) {
    this.ultDucked = Boolean(active);
    if (this.masterGain) {
      this.masterGain.gain.value = this.ultDucked ? this.ultDuckGain : 1.0;
    }
    return this._syncState();
  }

  _syncState() {
    const sum = this.layerGains[0] + this.layerGains[1] + this.layerGains[2];
    const duckMult = this.ultDucked ? this.ultDuckGain : 1.0;
    this._stateOut.supported = this.supported;
    this._stateOut.started = this.started;
    this._stateOut.intensity = Number(this.intensity.toFixed(3));
    this._stateOut.ultDucked = this.ultDucked;
    this._stateOut.combinedGain = Number((sum * duckMult).toFixed(4));
    this._stateOut.masterGain = Number(duckMult.toFixed(4));
    return this._stateOut;
  }
}

/**
 * Pure-CPU / browser-native OfflineAudioContext PCM + 3D HRTF + ducking gate.
 * Absorbs Star-Rush-Reborn R511 (1.58s zero-GPU-lock 44.1 kHz stereo PCM audit):
 * verifies 0 NaN/Inf, zero clipping (peakAbs <= maxPeakAbs), non-silent signal,
 * stereo separation, HRTF panner count, and >=3.5 dB priority ducking attenuation.
 */
export function auditOfflineAudioPcmBuffer({
  leftChannel,
  rightChannel,
  sampleRate = 44100,
  baselineRms = null,
  duckedRms = null,
  maxPeakAbs = 0.98,
  minRms = 1e-4,
  minDuckDb = -3.5,
  hrtfPannerCount = 0,
  minHrtfPanners = 0,
  requireStereoSeparation = false,
} = {}) {
  const issues = [];
  if (!leftChannel || !rightChannel || typeof leftChannel.length !== "number" || leftChannel.length === 0) {
    return { ok: false, issues: ["empty_pcm_channels"], sampleCount: 0, sampleRate };
  }
  const n = Math.min(leftChannel.length, rightChannel.length);
  let nanOrInfCount = 0;
  let peakAbs = 0;
  let sumSqL = 0;
  let sumSqR = 0;
  let sumDiffSq = 0;
  for (let i = 0; i < n; i += 1) {
    const l = leftChannel[i];
    const r = rightChannel[i];
    if (!Number.isFinite(l) || !Number.isFinite(r)) {
      nanOrInfCount += 1;
      continue;
    }
    const al = Math.abs(l);
    const ar = Math.abs(r);
    if (al > peakAbs) peakAbs = al;
    if (ar > peakAbs) peakAbs = ar;
    sumSqL += l * l;
    sumSqR += r * r;
    const d = l - r;
    sumDiffSq += d * d;
  }
  const rmsL = Math.sqrt(sumSqL / n);
  const rmsR = Math.sqrt(sumSqR / n);
  const rmsCombined = Math.sqrt((sumSqL + sumSqR) / (2 * n));
  const stereoDiffRms = Math.sqrt(sumDiffSq / n);
  if (nanOrInfCount > 0) issues.push(`nan_or_inf_samples:${nanOrInfCount}`);
  if (peakAbs > maxPeakAbs) issues.push(`clipping_peak_exceeded:${peakAbs.toFixed(4)}>${maxPeakAbs}`);
  if (rmsCombined < minRms) issues.push(`silent_pcm_buffer:${rmsCombined.toExponential(2)}<${minRms}`);
  if (requireStereoSeparation && stereoDiffRms < minRms * 0.25) {
    issues.push(`mono_collapsed_stereo:${stereoDiffRms.toExponential(2)}`);
  }
  if (hrtfPannerCount < minHrtfPanners) {
    issues.push(`insufficient_hrtf_panners:${hrtfPannerCount}<${minHrtfPanners}`);
  }
  let duckDb = null;
  if (typeof baselineRms === "number" && typeof duckedRms === "number" && baselineRms > 0) {
    duckDb = Number((20 * Math.log10(Math.max(1e-9, duckedRms) / baselineRms)).toFixed(2));
    if (duckDb > minDuckDb) {
      issues.push(`insufficient_ducking_attenuation:${duckDb}dB>${minDuckDb}dB`);
    }
  }
  return {
    ok: issues.length === 0,
    sampleCount: n,
    sampleRate,
    nanOrInfCount,
    peakAbs: Number(peakAbs.toFixed(5)),
    rmsL: Number(rmsL.toFixed(5)),
    rmsR: Number(rmsR.toFixed(5)),
    rmsCombined: Number(rmsCombined.toFixed(5)),
    stereoDiffRms: Number(stereoDiffRms.toFixed(5)),
    hrtfPannerCount,
    duckDb,
    issues,
  };
}

export function createOfflineAudioGateConfig({
  durationSec = 3.0,
  sampleRate = 44100,
  channels = 2,
  minHrtfPanners = 1,
  minDuckDb = -3.5,
  maxPeakAbs = 0.98,
} = {}) {
  return Object.freeze({
    durationSec,
    sampleRate,
    channels,
    totalFrames: Math.round(durationSec * sampleRate),
    minHrtfPanners,
    minDuckDb,
    maxPeakAbs,
    requiresGpuLock: false,
  });
}

/**
 * Zero-allocation, 0-DC 1P critically-damped crouch & GLB-gated viewmodel kinematics controller
 * (absorbed from FPS-LIke R551 S1-Arch-25):
 * - Replaces 1-frame 60cm crouch snap (1.62<->1.02m) with ~110ms exponential damping
 *   (snapping cleanly on observerMode, roundReset, or simSeconds === 0).
 * - Gates figure-8 walk bob, idle breathing, and tactical crouch tuck/cant on glbReady=true
 *   (and fades them out during reload/sprint) so CPU-vs-Three unit parity tests stay bit-exact.
 */
export class FirstPersonKinematicsController {
  constructor({
    standEyeHeightM = 1.62,
    crouchEyeHeightM = 1.02,
    crouchTimeConstantSec = 0.036,
    bobAmpX = 0.008,
    bobAmpY = 0.006,
    bobFreqHz = 2.0,
    breathAmpY = 0.0022,
    breathFreqHz = 0.32,
    crouchTuckY = -0.022,
    crouchCantRollRad = 0.045,
  } = {}) {
    this.standEyeHeightM = Number(standEyeHeightM);
    this.crouchEyeHeightM = Number(crouchEyeHeightM);
    this.crouchTimeConstantSec = Math.max(0.005, Number(crouchTimeConstantSec) || 0.036);
    this.bobAmpX = Number(bobAmpX);
    this.bobAmpY = Number(bobAmpY);
    this.bobFreqHz = Number(bobFreqHz);
    this.breathAmpY = Number(breathAmpY);
    this.breathFreqHz = Number(breathFreqHz);
    this.crouchTuckY = Number(crouchTuckY);
    this.crouchCantRollRad = Number(crouchCantRollRad);
    this.eyeHeightM = this.standEyeHeightM;
    this.crouchBlend = 0;
    this._initialized = false;
    this._out = {
      ok: true,
      eyeHeightM: this.standEyeHeightM,
      crouchBlend: 0,
      snapped: false,
      kinematicsActive: false,
      vmOffsetX: 0,
      vmOffsetY: 0,
      vmRollRad: 0,
      issues: [],
    };
  }

  step({
    crouched = false,
    dtSec = 0.016,
    simSeconds = 0,
    moveSpeedNorm = 0,
    reloading = false,
    sprinting = false,
    glbReady = false,
    observerMode = false,
    roundReset = false,
  } = {}) {
    const dt = Number(dtSec);
    const t = Number(simSeconds);
    const spd = Number(moveSpeedNorm);
    const issues = [];
    if (!Number.isFinite(dt) || dt < 0 || dt > 1.0) issues.push("invalid_dt_sec");
    if (!Number.isFinite(t) || t < 0) issues.push("invalid_sim_seconds");
    if (!Number.isFinite(spd) || spd < 0) issues.push("invalid_move_speed_norm");
    if (issues.length > 0) {
      return { ok: false, eyeHeightM: this.eyeHeightM, crouchBlend: this.crouchBlend, snapped: false, kinematicsActive: false, vmOffsetX: 0, vmOffsetY: 0, vmRollRad: 0, issues };
    }

    const targetCrouch = crouched ? 1.0 : 0.0;
    const targetEye = crouched ? this.crouchEyeHeightM : this.standEyeHeightM;
    const shouldSnap = Boolean(observerMode || roundReset || t === 0 || !this._initialized);
    if (shouldSnap) {
      this.eyeHeightM = targetEye;
      this.crouchBlend = targetCrouch;
      this._initialized = true;
    } else {
      const alpha = 1.0 - Math.exp(-dt / this.crouchTimeConstantSec);
      this.eyeHeightM += (targetEye - this.eyeHeightM) * alpha;
      this.crouchBlend += (targetCrouch - this.crouchBlend) * alpha;
    }

    const clampedSpd = Math.min(1.0, spd);
    const kinFade = Boolean(glbReady) && !observerMode && !reloading && !sprinting ? 1.0 : 0.0;
    let vmOffsetX = 0;
    let vmOffsetY = 0;
    let vmRollRad = 0;
    if (kinFade > 0) {
      const bobPhase = t * Math.PI * 2.0 * this.bobFreqHz;
      const walkX = Math.sin(bobPhase) * this.bobAmpX * clampedSpd;
      const walkY = Math.sin(bobPhase * 2.0) * this.bobAmpY * clampedSpd;
      const breathY = Math.sin(t * Math.PI * 2.0 * this.breathFreqHz) * this.breathAmpY * (1.0 - clampedSpd);
      const tuckY = this.crouchBlend * this.crouchTuckY;
      vmOffsetX = walkX * kinFade;
      vmOffsetY = (walkY + breathY + tuckY) * kinFade;
      vmRollRad = this.crouchBlend * this.crouchCantRollRad * kinFade;
    }

    this._out.ok = true;
    this._out.eyeHeightM = Number(this.eyeHeightM.toFixed(5));
    this._out.crouchBlend = Number(this.crouchBlend.toFixed(5));
    this._out.snapped = shouldSnap;
    this._out.kinematicsActive = kinFade > 0;
    this._out.vmOffsetX = Number(vmOffsetX.toFixed(6));
    this._out.vmOffsetY = Number(vmOffsetY.toFixed(6));
    this._out.vmRollRad = Number(vmRollRad.toFixed(6));
    this._out.issues.length = 0;
    return this._out;
  }
}

const DEFAULT_PRIORITY_EVENT_TYPES = Object.freeze([
  "castStarted",
  "castResolved",
  "castCancelled",
  "heroDamaged",
]);

/**
 * Bounded readonly per-step combat/telemetry event ring buffer (MOBA-Like R583–R587).
 * Prevents Playwright/render-frame polling from dropping single-tick events while preserving
 * strict read-only presentation boundaries (frozen records, O(1) overwrite, zero sim mutation).
 * Supports three isolated ring lanes:
 * - "all": general bounded ring for every step event
 * - "priority": spell/damage lane immune to basicAttack floods (R584)
 * - "focusActor": player-dedicated actor-filtered lane immune to 9-AI 5v5 cast/damage floods (R586/R587)
 * - "merged": seq-deduplicated chronological union of priority + focusActor lanes
 */
export class ReadonlyStepEventRingBuffer {
  constructor({
    capacity = 256,
    priorityCapacity = 128,
    priorityTypes = DEFAULT_PRIORITY_EVENT_TYPES,
    focusActorId = null,
    focusActorCapacity = 128,
  } = {}) {
    const cap = Number(capacity);
    if (!Number.isInteger(cap) || cap < 1 || cap > 4096) {
      throw new Error(`ReadonlyStepEventRingBuffer: capacity must be integer in [1, 4096], got ${capacity}`);
    }
    const prioCap = Number(priorityCapacity);
    if (!Number.isInteger(prioCap) || prioCap < 0 || prioCap > 4096) {
      throw new Error(`ReadonlyStepEventRingBuffer: priorityCapacity must be integer in [0, 4096], got ${priorityCapacity}`);
    }
    if (!Array.isArray(priorityTypes)) {
      throw new Error("ReadonlyStepEventRingBuffer: priorityTypes must be an array");
    }
    const focusCap = Number(focusActorCapacity);
    if (!Number.isInteger(focusCap) || focusCap < 0 || focusCap > 4096) {
      throw new Error(`ReadonlyStepEventRingBuffer: focusActorCapacity must be integer in [0, 4096], got ${focusActorCapacity}`);
    }
    if (focusActorId !== null && focusActorId !== undefined && typeof focusActorId !== "string" && typeof focusActorId !== "number") {
      throw new Error("ReadonlyStepEventRingBuffer: focusActorId must be string, number, or null");
    }
    const normalizedFocusId = focusActorId === null || focusActorId === undefined ? null : String(focusActorId).trim() || null;

    this._capacity = cap;
    this._slots = new Array(cap);
    this._head = 0;
    this._size = 0;
    this._latestSeq = 0;
    this._droppedTotal = 0;

    this._priorityCapacity = prioCap;
    this._priorityTypes = new Set(priorityTypes.map((t) => String(t).trim()).filter(Boolean));
    this._prioritySlots = prioCap > 0 ? new Array(prioCap) : [];
    this._priorityHead = 0;
    this._prioritySize = 0;
    this._priorityDroppedTotal = 0;

    this._focusActorId = normalizedFocusId;
    this._focusActorCapacity = normalizedFocusId !== null ? focusCap : 0;
    this._focusActorSlots = this._focusActorCapacity > 0 ? new Array(this._focusActorCapacity) : [];
    this._focusActorHead = 0;
    this._focusActorSize = 0;
    this._focusActorDroppedTotal = 0;
  }

  _matchesFocusActor(event, record) {
    if (this._focusActorId === null || this._focusActorCapacity <= 0) return false;
    const f = this._focusActorId;
    return (
      (record.sourceHeroId !== null && String(record.sourceHeroId) === f) ||
      (record.targetId !== null && String(record.targetId) === f) ||
      (event.heroId !== undefined && event.heroId !== null && String(event.heroId) === f) ||
      (event.actorId !== undefined && event.actorId !== null && String(event.actorId) === f) ||
      (event.sourceId !== undefined && event.sourceId !== null && String(event.sourceId) === f)
    );
  }

  push(event) {
    if (!event || typeof event !== "object") {
      return { ok: false, issues: ["invalid_event_object"] };
    }
    const type = typeof event.type === "string" ? event.type.trim() : "";
    if (!type) {
      return { ok: false, issues: ["missing_event_type"] };
    }
    const tick = event.tick === undefined ? null : Number(event.tick);
    if (tick !== null && !Number.isFinite(tick)) {
      return { ok: false, issues: ["invalid_event_tick"] };
    }
    this._latestSeq += 1;
    const record = Object.freeze({
      seq: this._latestSeq,
      tick,
      type,
      sourceHeroId: event.sourceHeroId ?? event.sourceId ?? event.heroId ?? null,
      castId: event.castId ?? null,
      targetId: event.targetId ?? null,
      payload: event.payload && typeof event.payload === "object"
        ? Object.freeze({ ...event.payload })
        : (event.payload ?? null),
    });
    const writeIdx = (this._head + this._size) % this._capacity;
    if (this._size < this._capacity) {
      this._slots[writeIdx] = record;
      this._size += 1;
    } else {
      this._slots[this._head] = record;
      this._head = (this._head + 1) % this._capacity;
      this._droppedTotal += 1;
    }
    if (this._priorityCapacity > 0 && this._priorityTypes.has(type)) {
      const pIdx = (this._priorityHead + this._prioritySize) % this._priorityCapacity;
      if (this._prioritySize < this._priorityCapacity) {
        this._prioritySlots[pIdx] = record;
        this._prioritySize += 1;
      } else {
        this._prioritySlots[this._priorityHead] = record;
        this._priorityHead = (this._priorityHead + 1) % this._priorityCapacity;
        this._priorityDroppedTotal += 1;
      }
    }
    if (this._matchesFocusActor(event, record)) {
      const fIdx = (this._focusActorHead + this._focusActorSize) % this._focusActorCapacity;
      if (this._focusActorSize < this._focusActorCapacity) {
        this._focusActorSlots[fIdx] = record;
        this._focusActorSize += 1;
      } else {
        this._focusActorSlots[this._focusActorHead] = record;
        this._focusActorHead = (this._focusActorHead + 1) % this._focusActorCapacity;
        this._focusActorDroppedTotal += 1;
      }
    }
    return {
      ok: true,
      seq: record.seq,
      droppedTotal: this._droppedTotal,
      priorityDroppedTotal: this._priorityDroppedTotal,
      focusActorDroppedTotal: this._focusActorDroppedTotal,
      issues: [],
    };
  }

  pushMany(events, defaultTick = undefined) {
    if (!Array.isArray(events)) {
      return { ok: false, pushed: 0, latestSeq: this._latestSeq, droppedTotal: this._droppedTotal, issues: ["events_not_array"] };
    }
    let pushed = 0;
    const issues = [];
    for (let i = 0; i < events.length; i += 1) {
      const ev = events[i];
      const item = ev && typeof ev === "object" && ev.tick === undefined && defaultTick !== undefined
        ? { ...ev, tick: defaultTick }
        : ev;
      const res = this.push(item);
      if (res.ok) pushed += 1;
      else issues.push(`index_${i}:${res.issues.join(",")}`);
    }
    return { ok: issues.length === 0, pushed, latestSeq: this._latestSeq, droppedTotal: this._droppedTotal, issues };
  }

  _collectRing(slots, head, size, cap, cursor, typeSet) {
    const out = [];
    for (let i = 0; i < size; i += 1) {
      const rec = slots[(head + i) % cap];
      if (rec.seq <= cursor) continue;
      if (typeSet && !typeSet.has(rec.type)) continue;
      out.push(rec);
    }
    return out;
  }

  readSince(afterSeq = 0, { types = null, limit = null, lane = "all" } = {}) {
    const cursor = Number(afterSeq);
    if (!Number.isFinite(cursor) || cursor < 0) {
      return { ok: false, events: Object.freeze([]), latestSeq: this._latestSeq, droppedCount: 0, overflowed: false, issues: ["invalid_after_seq"] };
    }
    if (lane !== "all" && lane !== "priority" && lane !== "focusActor" && lane !== "merged") {
      return { ok: false, events: Object.freeze([]), latestSeq: this._latestSeq, droppedCount: 0, overflowed: false, issues: ["invalid_lane"] };
    }
    const typeSet = Array.isArray(types) && types.length > 0 ? new Set(types) : null;
    if (lane === "merged") {
      const prioItems = this._collectRing(this._prioritySlots, this._priorityHead, this._prioritySize, this._priorityCapacity, cursor, typeSet);
      const focusItems = this._collectRing(this._focusActorSlots, this._focusActorHead, this._focusActorSize, this._focusActorCapacity, cursor, typeSet);
      const bySeq = new Map();
      for (const rec of prioItems) bySeq.set(rec.seq, rec);
      for (const rec of focusItems) bySeq.set(rec.seq, rec);
      const merged = Array.from(bySeq.values()).sort((a, b) => a.seq - b.seq);
      const maxItems = limit == null ? merged.length : Math.max(0, Math.floor(Number(limit) || 0));
      const droppedCount = this._focusActorDroppedTotal;
      return {
        ok: true,
        lane,
        events: Object.freeze(merged.slice(0, maxItems)),
        latestSeq: this._latestSeq,
        droppedCount,
        overflowed: droppedCount > 0,
        issues: [],
      };
    }
    const isPriority = lane === "priority";
    const isFocus = lane === "focusActor";
    const slots = isFocus ? this._focusActorSlots : (isPriority ? this._prioritySlots : this._slots);
    const head = isFocus ? this._focusActorHead : (isPriority ? this._priorityHead : this._head);
    const size = isFocus ? this._focusActorSize : (isPriority ? this._prioritySize : this._size);
    const cap = isFocus ? this._focusActorCapacity : (isPriority ? this._priorityCapacity : this._capacity);
    const oldestAvailableSeq = size > 0 ? slots[head].seq : this._latestSeq + 1;
    const droppedCount = isFocus
      ? (this._focusActorDroppedTotal > 0 && size > 0 && cursor + 1 < oldestAvailableSeq ? this._focusActorDroppedTotal : 0)
      : isPriority
        ? (this._priorityDroppedTotal > 0 && size > 0 && cursor + 1 < oldestAvailableSeq ? this._priorityDroppedTotal : 0)
        : (size > 0 && cursor + 1 < oldestAvailableSeq ? oldestAvailableSeq - (cursor + 1) : 0);
    const maxItems = limit == null ? size : Math.max(0, Math.floor(Number(limit) || 0));
    const out = this._collectRing(slots, head, size, cap, cursor, typeSet).slice(0, maxItems);
    return {
      ok: true,
      lane,
      events: Object.freeze(out),
      latestSeq: this._latestSeq,
      droppedCount,
      overflowed: droppedCount > 0,
      issues: [],
    };
  }

  snapshot(limit = this._size, { lane = "all" } = {}) {
    if (lane === "merged") {
      const merged = this.readSince(0, { lane: "merged" }).events;
      const maxItems = Math.max(0, Math.min(merged.length, Math.floor(Number(limit) || 0)));
      return Object.freeze(merged.slice(merged.length - maxItems));
    }
    const isFocus = lane === "focusActor";
    const isPriority = lane === "priority";
    const slots = isFocus ? this._focusActorSlots : (isPriority ? this._prioritySlots : this._slots);
    const head = isFocus ? this._focusActorHead : (isPriority ? this._priorityHead : this._head);
    const size = isFocus ? this._focusActorSize : (isPriority ? this._prioritySize : this._size);
    const cap = isFocus ? this._focusActorCapacity : (isPriority ? this._priorityCapacity : this._capacity);
    const maxItems = Math.max(0, Math.min(size, Math.floor(Number(limit) || 0)));
    const startOffset = size - maxItems;
    const out = [];
    for (let i = startOffset; i < size; i += 1) {
      out.push(slots[(head + i) % cap]);
    }
    return Object.freeze(out);
  }

  /**
   * Transient combat event window observer (absorbs MOBA-Like R588 proj=false boundary).
   * Confirms fast-resolving projectiles/casts from the immutable event ring over a seq/tick
   * window instead of relying on point-in-time screenshot state polls that miss short-lived entities.
   */
  observeTransientWindow({
    afterSeq = 0,
    lane = "focusActor",
    types = [],
    sourceHeroId = null,
    castId = null,
    minTick = null,
    maxTick = null,
  } = {}) {
    const issues = [];
    if (!Array.isArray(types) || types.length === 0) {
      issues.push("missing_types");
    }
    const minT = minTick == null ? null : Number(minTick);
    const maxT = maxTick == null ? null : Number(maxTick);
    if (minT !== null && !Number.isFinite(minT)) issues.push("invalid_min_tick");
    if (maxT !== null && !Number.isFinite(maxT)) issues.push("invalid_max_tick");
    if (minT !== null && maxT !== null && minT > maxT) issues.push("inverted_tick_window");
    if (issues.length > 0) {
      return {
        ok: false,
        observed: false,
        count: 0,
        matchedEvents: Object.freeze([]),
        firstTick: null,
        lastTick: null,
        castIds: Object.freeze([]),
        latestSeq: this._latestSeq,
        overflowed: false,
        issues,
      };
    }
    const base = this.readSince(afterSeq, { types, lane });
    if (!base.ok) {
      return {
        ok: false,
        observed: false,
        count: 0,
        matchedEvents: Object.freeze([]),
        firstTick: null,
        lastTick: null,
        castIds: Object.freeze([]),
        latestSeq: this._latestSeq,
        overflowed: false,
        issues: base.issues,
      };
    }
    const wantSource = sourceHeroId == null ? null : String(sourceHeroId).trim();
    const wantCastId = castId == null ? null : castId;
    const matched = [];
    const castIdSet = new Set();
    let firstTick = null;
    let lastTick = null;
    for (const rec of base.events) {
      if (wantSource && rec.sourceHeroId !== wantSource) continue;
      if (wantCastId !== null && rec.castId !== wantCastId) continue;
      if (minT !== null && (rec.tick === null || rec.tick < minT)) continue;
      if (maxT !== null && (rec.tick === null || rec.tick > maxT)) continue;
      matched.push(rec);
      if (rec.castId !== null && rec.castId !== undefined) castIdSet.add(rec.castId);
      if (rec.tick !== null) {
        if (firstTick === null || rec.tick < firstTick) firstTick = rec.tick;
        if (lastTick === null || rec.tick > lastTick) lastTick = rec.tick;
      }
    }
    return {
      ok: true,
      observed: matched.length > 0,
      count: matched.length,
      matchedEvents: Object.freeze(matched),
      firstTick,
      lastTick,
      castIds: Object.freeze(Array.from(castIdSet)),
      latestSeq: base.latestSeq,
      overflowed: base.overflowed,
      issues: [],
    };
  }

  getStats() {
    return Object.freeze({
      capacity: this._capacity,
      size: this._size,
      latestSeq: this._latestSeq,
      droppedTotal: this._droppedTotal,
      priorityCapacity: this._priorityCapacity,
      prioritySize: this._prioritySize,
      priorityDroppedTotal: this._priorityDroppedTotal,
      focusActorId: this._focusActorId,
      focusActorCapacity: this._focusActorCapacity,
      focusActorSize: this._focusActorSize,
      focusActorDroppedTotal: this._focusActorDroppedTotal,
    });
  }

  clear() {
    this._slots.fill(undefined);
    this._head = 0;
    this._size = 0;
    this._prioritySlots.fill(undefined);
    this._priorityHead = 0;
    this._prioritySize = 0;
    this._focusActorSlots.fill(undefined);
    this._focusActorHead = 0;
    this._focusActorSize = 0;
  }
}

function assert(cond, msg) {
  if (!cond) throw new Error(`RUNTIME_TEST_FAIL: ${msg}`);
}

export function runSelfTest() {
  // 1. WebAudioSpatialPriorityEngine HRTF + ducking + stale suppression
  const mockCtx = {
    listener: {
      positionX: { value: 0 }, positionY: { value: 0 }, positionZ: { value: 0 },
      forwardX: { value: 0 }, forwardY: { value: 0 }, forwardZ: { value: -1 },
      upX: { value: 0 }, upY: { value: 1 }, upZ: { value: 0 },
    },
    destination: {},
    createPanner: () => ({
      panningModel: "", distanceModel: "", refDistance: 1, maxDistance: 100,
      positionX: { value: 0 }, positionY: { value: 0 }, positionZ: { value: 0 },
      connect() {}, disconnect() {},
    }),
    createGain: () => ({ gain: { value: 1 }, connect() {}, disconnect() {} }),
    suspend() {}, resume() {},
  };
  const audio = new WebAudioSpatialPriorityEngine({ audioContext: mockCtx, maxVoices: 2 });
  audio.updateListener({ pos: [1, 2, 3], forward: [0, 0, -1] });
  assert(mockCtx.listener.positionX.value === 1, "listener sync failed");

  const amb = audio.triggerSpatialEvent({ id: "wind", category: "ambient", priority: 10, nowMs: 1000, eventTimeMs: 1000 });
  const ult = audio.triggerSpatialEvent({ id: "ult_boom", category: "ultimate", priority: 100, position: [5, 0, -4], nowMs: 1010, eventTimeMs: 1010 });
  const stale = audio.triggerSpatialEvent({ id: "old_hit", category: "combat", priority: 60, nowMs: 2000, eventTimeMs: 1200 });
  assert(amb.admitted && ult.admitted, "valid spatial events must be admitted");
  assert(audio.voiceNodes.get("wind").gainNode.gain.value < 0.65, "ambient voice must be ducked -4.5 dB during ultimate");
  assert(!stale.admitted && stale.reason === "stale_event_suppressed", "stale post-pause event must be suppressed");

  // 2. WorldOverlayDomCoordinator de-occlusion & CSS transform application
  const domA = { style: {} };
  const domB = { style: {} };
  const coord = new WorldOverlayDomCoordinator({ width: 1280, height: 720 });
  const ov = coord.updateOverlays(
    [
      { id: "champ_hp", kind: "champion_hp", x: 500, y: 300, w: 96, h: 16, element: domA },
      { id: "minion_hp", kind: "minion_hp", x: 505, y: 302, w: 60, h: 12, element: domB },
    ],
    [{ id: "hud_top", visible: true, x: 0, y: 0, w: 1280, h: 48 }],
  );
  assert(ov.ok && ov.resolvedOverlaps >= 1 && domA.style.transform.includes("translate3d(500px, 300px, 0)"), "DOM overlay coordinator failed");
  assert(Number(domA.style.zIndex) > Number(domB.style.zIndex), "champion HP zIndex must exceed minion HP");

  // 3. PoseCacheDirtyTracker prevents mid-stride stop freeze
  const tracker = new PoseCacheDirtyTracker();
  const s1 = tracker.step({ moving: true, yaw: 0.5, pitch: 0.0, dtSec: 0.1 });
  const s2 = tracker.step({ moving: false, yaw: 0.5, pitch: 0.0, dtSec: 0.05 });
  assert(s1.shouldUpdatePose && s2.shouldUpdatePose && s2.strideBlend < s1.strideBlend, "stopping without yaw/pitch change must still mark pose dirty until strideBlend settles");
  let settled = s2;
  for (let i = 0; i < 30; i += 1) {
    settled = tracker.step({ moving: false, yaw: 0.5, pitch: 0.0, dtSec: 0.05 });
  }
  assert(settled.strideBlend === 0 && !settled.shouldUpdatePose, "pose cache should become clean once strideBlend fully settles at 0");

  // 4. createGroundTeamIndicatorConfig enforces depthTest + polygonOffset(-2,-2) + renderOrder 3
  const enemyRing = createGroundTeamIndicatorConfig({ team: "enemy", radius: 1.1, headingRad: 1.57 });
  assert(
    enemyRing.renderOrder === 3 &&
      enemyRing.material.depthTest === true &&
      enemyRing.material.depthWrite === false &&
      enemyRing.material.polygonOffset === true &&
      enemyRing.material.polygonOffsetFactor === -2 &&
      enemyRing.material.polygonOffsetUnits === -2 &&
      enemyRing.ringOuterRadius === 1.1 &&
      enemyRing.ringInnerRadius < enemyRing.ringOuterRadius,
    "ground team indicator config must preserve Three.js non-occluding depth/polygonOffset settings",
  );

  // 5. DeathRespawnOverlayCoordinator toggles non-blocking data-player-dead and resets cleanly
  const mockRoot = { dataset: {}, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, removeAttribute(k) { delete this.attrs[k]; } };
  const mockBanner = { style: {}, textContent: "" };
  const deathCoord = new DeathRespawnOverlayCoordinator({ rootElement: mockRoot, bannerElement: mockBanner });
  const entered = deathCoord.enterDeath(2.0);
  assert(
    entered.dead &&
      !entered.blockingModal &&
      mockRoot.dataset.playerDead === "true" &&
      mockRoot.attrs["data-player-dead"] === "true" &&
      mockBanner.style.pointerEvents === "none" &&
      mockBanner.textContent.includes("2s"),
    "death coordinator must enable non-blocking desaturation attribute and countdown banner",
  );
  const mid = deathCoord.tick(0.8);
  assert(mid.dead && !mid.respawned && mockBanner.textContent.includes("2s"), "mid-death tick should keep dead state");
  const done = deathCoord.tick(1.5);
  assert(
    !done.dead &&
      done.respawned &&
      mockRoot.dataset.playerDead === undefined &&
      mockRoot.attrs["data-player-dead"] === undefined &&
      mockBanner.style.display === "none",
    "respawn must clear data-player-dead and hide countdown banner",
  );

  // 6. createThreatTierVfxProfile enforces minion < hero < tower < ultimate clarity hierarchy
  const minionVfx = createThreatTierVfxProfile({ sourceKind: "minion" });
  const heroVfx = createThreatTierVfxProfile({ sourceKind: "hero" });
  const towerVfx = createThreatTierVfxProfile({ sourceKind: "tower" });
  const ultVfx = createThreatTierVfxProfile({ sourceKind: "hero", isUltimate: true });
  assert(
    minionVfx.opacity < heroVfx.opacity &&
      heroVfx.opacity < towerVfx.opacity &&
      minionVfx.scale < heroVfx.scale &&
      heroVfx.scale < towerVfx.scale &&
      ultVfx.telegraphMaterial?.polygonOffsetFactor === -2 &&
      ultVfx.telegraphMaterial?.depthTest === true,
    "threat-tier VFX profile must preserve minion < hero < tower hierarchy and ultimate polygonOffset",
  );

  // 7. auditHitboxVisualParity enforces <= 2% render-vs-sim radius tolerance
  const parityOk = auditHitboxVisualParity({ visualRadius: 3.04, simRadius: 3.0 });
  const parityBad = auditHitboxVisualParity({ visualRadius: 3.25, simRadius: 3.0 });
  assert(parityOk.ok && !parityBad.ok && parityBad.reason === "visual_sim_radius_mismatch", "hitbox visual parity must enforce <=2% tolerance");

  // 8. computeHoloSightParallaxOffset calibrates ADS parallax and clamps hip-fire extremes
  const adsHolo = computeHoloSightParallaxOffset({ viewLocalX: 0.5, viewLocalY: -0.25 });
  const hipHolo = computeHoloSightParallaxOffset({ viewLocalX: 2.0, viewLocalY: -2.0 });
  assert(
    !adsHolo.wasClamped &&
      adsHolo.offsetU === 0.21 &&
      adsHolo.offsetV === -0.105 &&
      hipHolo.wasClamped &&
      hipHolo.offsetU === 0.45 &&
      hipHolo.offsetV === -0.45,
    "holo sight parallax must scale linearly in ADS and clamp cleanly at +-0.45",
  );

  // 9. computeConjugatedBoneLocalQuat preserves signed character-space pitch on 180-deg parent bind
  const parent180Y = [0, 1, 0, 0];
  const conjQ = computeConjugatedBoneLocalQuat({
    parentModelBindQ: parent180Y,
    restLocalQ: [0, 0, 0, 1],
    axis: [1, 0, 0],
    angleRad: 0.35,
  });
  // Transform local vector back through parent180Y * conjQ and verify +X pitch lifts -Z toward +Y
  const modelQ = qMul(parent180Y, conjQ);
  const vChar = qMul(qMul(modelQ, [0, 0, 1, 0]), qConj(modelQ));
  assert(vChar[1] > 0.3, "conjugated bone pitch must lift forward vector upward on 180-deg parent bind");

  // 10. AdaptiveCombatMusicBus enforces <=0.36 headroom, -4.5dB ult ducking, and mock-safe feature detection
  const noOscBus = new AdaptiveCombatMusicBus({ audioContext: mockCtx });
  const noOscRes = noOscBus.start();
  assert(!noOscRes.supported && !noOscRes.started, "music bus must degrade safely when createOscillator is absent");
  const fullAudioCtx = {
    ...mockCtx,
    createOscillator: () => ({ frequency: { value: 0 }, connect() {}, start() {}, stop() {} }),
  };
  const musicBus = new AdaptiveCombatMusicBus({ audioContext: fullAudioCtx });
  musicBus.start();
  const climax = musicBus.setIntensity(1.0);
  const climaxGain = climax.combinedGain;
  assert(climax.started && climaxGain <= 0.36 && climaxGain > 0.3, "climax music headroom must stay capped <=0.36");
  const ducked = musicBus.setUltDucking(true);
  assert(ducked.ultDucked && ducked.masterGain <= ULT_DUCK_GAIN + 0.002 && ducked.combinedGain < climaxGain * 0.65, "ult ducking must apply -4.5dB attenuation");
  const restored = musicBus.setUltDucking(false);
  assert(!restored.ultDucked && restored.masterGain === 1, "clearing ult ducking must restore master gain to 1.0");

  // 11. auditOfflineAudioPcmBuffer (zero-GPU-lock OfflineAudioContext 44.1kHz stereo + HRTF + -4.5dB ducking)
  const cfg = createOfflineAudioGateConfig({ durationSec: 3.0, sampleRate: 44100, minHrtfPanners: 4 });
  assert(cfg.totalFrames === 132300 && cfg.requiresGpuLock === false, "offline audio gate config must be 132300 frames and zero-GPU-lock");
  const goodL = new Float32Array(256);
  const goodR = new Float32Array(256);
  for (let i = 0; i < 256; i += 1) {
    goodL[i] = 0.12 * Math.sin(i * 0.25);
    goodR[i] = 0.08 * Math.cos(i * 0.25);
  }
  const pcmOk = auditOfflineAudioPcmBuffer({
    leftChannel: goodL,
    rightChannel: goodR,
    sampleRate: 44100,
    baselineRms: 0.10,
    duckedRms: 0.0595,
    hrtfPannerCount: 4,
    minHrtfPanners: 4,
    requireStereoSeparation: true,
  });
  assert(pcmOk.ok && pcmOk.nanOrInfCount === 0 && pcmOk.duckDb <= -4.4 && pcmOk.peakAbs <= 0.13, "valid stereo HRTF+ducking PCM must pass");
  const badL = new Float32Array(goodL);
  badL[10] = Number.NaN;
  const pcmNan = auditOfflineAudioPcmBuffer({ leftChannel: badL, rightChannel: goodR });
  const pcmWeakDuck = auditOfflineAudioPcmBuffer({
    leftChannel: goodL,
    rightChannel: goodR,
    baselineRms: 0.10,
    duckedRms: 0.095,
    hrtfPannerCount: 1,
    minHrtfPanners: 4,
  });
  assert(!pcmNan.ok && !pcmWeakDuck.ok && pcmWeakDuck.issues.length >= 2, "NaN, weak ducking, and missing HRTF panners must fail offline PCM audit");

  // 12. FirstPersonKinematicsController (~110ms damped crouch + GLB-gated figure-8 bob/tuck/cant, FPS R551)
  const fpKin = new FirstPersonKinematicsController();
  const k0 = fpKin.step({ crouched: false, dtSec: 0.016, simSeconds: 0, glbReady: false });
  assert(k0.ok && k0.snapped && k0.eyeHeightM === 1.62 && k0.vmOffsetX === 0 && k0.vmOffsetY === 0, "t=0 must snap eye height to 1.62m");
  const kMid = fpKin.step({ crouched: true, dtSec: 0.016, simSeconds: 0.016, moveSpeedNorm: 0.8, glbReady: false });
  assert(
    kMid.ok && !kMid.snapped && kMid.eyeHeightM < 1.62 && kMid.eyeHeightM > 1.02 &&
      !kMid.kinematicsActive && kMid.vmOffsetX === 0 && kMid.vmOffsetY === 0 && kMid.vmRollRad === 0,
    "crouch must damp smoothly (no 1-frame snap) and keep vm offsets 0 when glbReady=false",
  );
  let kSettled = kMid;
  for (let i = 1; i <= 7; i += 1) {
    kSettled = fpKin.step({ crouched: true, dtSec: 0.016, simSeconds: 0.016 * (i + 1), moveSpeedNorm: 0.9, glbReady: true });
  }
  assert(
    kSettled.ok && kSettled.eyeHeightM <= 1.055 && kSettled.kinematicsActive &&
      kSettled.vmRollRad > 0.03 && kSettled.vmOffsetY < 0,
    "after ~110ms crouch must settle within 5% of 1.02m and apply GLB-gated tuck/cant",
  );
  const kReload = fpKin.step({ crouched: true, dtSec: 0.016, simSeconds: 0.2, moveSpeedNorm: 0.9, reloading: true, glbReady: true });
  assert(kReload.ok && !kReload.kinematicsActive && kReload.vmOffsetX === 0 && kReload.vmRollRad === 0, "reloading must fade out viewmodel kinematics");
  const kObs = fpKin.step({ crouched: false, dtSec: 0.016, simSeconds: 0.25, observerMode: true, glbReady: true });
  assert(kObs.ok && kObs.snapped && kObs.eyeHeightM === 1.62 && !kObs.kinematicsActive, "observer mode must snap cleanly and disable 1P kinematics");
  const kBad = fpKin.step({ dtSec: -0.1, simSeconds: Number.NaN });
  assert(!kBad.ok && kBad.issues.includes("invalid_dt_sec") && kBad.issues.includes("invalid_sim_seconds"), "invalid dtSec/simSeconds must fail");

  // 13. ReadonlyStepEventRingBuffer normal per-step ingestion, cursor read & type filter (MOBA R583/R584)
  const ring = new ReadonlyStepEventRingBuffer({ capacity: 4 });
  const pBatch = ring.pushMany([
    { type: "castStarted", sourceHeroId: "veyra", castId: "q_1", payload: { rangeM: 8.0 } },
    { type: "castResolved", sourceHeroId: "veyra", castId: "q_1", targetId: "enemy_mid" },
    { type: "heroDamaged", sourceHeroId: "veyra", castId: "q_1", targetId: "enemy_mid", payload: { dmg: 84 } },
  ], 420);
  const rAll = ring.readSince(0);
  const rDmg = ring.readSince(0, { types: ["heroDamaged"] });
  assert(
    pBatch.ok && pBatch.pushed === 3 && pBatch.latestSeq === 3 &&
      rAll.ok && rAll.events.length === 3 && !rAll.overflowed && rAll.droppedCount === 0 &&
      Object.isFrozen(rAll.events) && Object.isFrozen(rAll.events[0]) &&
      rAll.events[0].tick === 420 && rDmg.events.length === 1 && rDmg.events[0].castId === "q_1",
    "ReadonlyStepEventRingBuffer normal per-step readSince/filter failed",
  );

  // 14. ReadonlyStepEventRingBuffer overflow tracking + invalid capacity/event rejection
  ring.push({ type: "castStarted", tick: 421, sourceHeroId: "enemy_1", castId: "e_2" });
  ring.push({ type: "heroDamaged", tick: 422, sourceHeroId: "enemy_1", castId: "e_2", targetId: "veyra" });
  ring.push({ type: "heroDamaged", tick: 423, sourceHeroId: "enemy_2", castId: "r_3", targetId: "veyra" });
  const rOverflow = ring.readSince(1);
  const rSnap = ring.snapshot(2);
  const badPush = ring.push({ type: "" });
  const badRead = ring.readSince(-1);
  let badCapThrew = false;
  try { new ReadonlyStepEventRingBuffer({ capacity: 0 }); } catch { badCapThrew = true; }
  assert(
    rOverflow.ok && rOverflow.overflowed && rOverflow.droppedCount === 1 &&
      rOverflow.events.length === 4 && rOverflow.events[0].seq === 3 &&
      rSnap.length === 2 && rSnap[1].seq === 6 &&
      !badPush.ok && badPush.issues.includes("missing_event_type") &&
      !badRead.ok && badRead.issues.includes("invalid_after_seq") && badCapThrew,
    "ReadonlyStepEventRingBuffer overflow/invalid input regression failed",
  );

  // 15. Dual-lane priority isolation: basicAttack flood must not evict castStarted/heroDamaged (MOBA R584)
  const dualRing = new ReadonlyStepEventRingBuffer({ capacity: 8, priorityCapacity: 8 });
  dualRing.push({ type: "castStarted", tick: 808, sourceHeroId: "veyra", castId: 21 });
  dualRing.push({ type: "castResolved", tick: 812, sourceHeroId: "veyra", castId: 21 });
  dualRing.push({ type: "heroDamaged", tick: 827, sourceHeroId: "veyra", castId: 21, targetId: "enemy_10" });
  for (let i = 0; i < 40; i += 1) {
    dualRing.push({ type: "basicAttack", tick: 828 + i, sourceHeroId: `minion_${i % 6}` });
  }
  const mainAfterFlood = dualRing.readSince(0, { types: ["castStarted"] });
  const prioAfterFlood = dualRing.readSince(0, { lane: "priority" });
  const badLane = dualRing.readSince(0, { lane: "unknown" });
  assert(
    mainAfterFlood.ok && mainAfterFlood.overflowed && mainAfterFlood.events.length === 0 &&
      prioAfterFlood.ok && !prioAfterFlood.overflowed && prioAfterFlood.droppedCount === 0 &&
      prioAfterFlood.events.length === 3 && prioAfterFlood.events[0].castId === 21 &&
      !badLane.ok && badLane.issues.includes("invalid_lane"),
    "Dual-lane priority isolation against basicAttack flood failed",
  );

  // 16. Player-dedicated focusActor lane + seq-deduplicated merged lane against 9-AI 5v5 cast/damage flood (MOBA R586/R587)
  const focusRing = new ReadonlyStepEventRingBuffer({
    capacity: 8,
    priorityCapacity: 8,
    focusActorId: "veyra_player",
    focusActorCapacity: 16,
  });
  focusRing.push({ type: "castStarted", tick: 900, sourceHeroId: "veyra_player", castId: 77 });
  focusRing.push({ type: "castResolved", tick: 904, sourceHeroId: "veyra_player", castId: 77 });
  focusRing.push({ type: "heroDamaged", tick: 910, sourceHeroId: "veyra_player", castId: 77, targetId: "enemy_kael" });
  for (let i = 0; i < 60; i += 1) {
    focusRing.push({ type: "castStarted", tick: 911 + i, sourceHeroId: `ai_hero_${i % 9}`, castId: 200 + i });
    focusRing.push({ type: "heroDamaged", tick: 911 + i, sourceHeroId: `ai_hero_${i % 9}`, targetId: `ai_hero_${(i + 1) % 9}` });
  }
  const prioEvicted = focusRing.readSince(0, { lane: "priority" });
  const focusPreserved = focusRing.readSince(0, { lane: "focusActor" });
  const mergedChrono = focusRing.readSince(0, { lane: "merged" });
  const unconfiguredFocus = new ReadonlyStepEventRingBuffer({ capacity: 4 }).readSince(0, { lane: "focusActor" });
  let badFocusCapThrew = false;
  try { new ReadonlyStepEventRingBuffer({ focusActorId: "veyra_player", focusActorCapacity: -1 }); } catch { badFocusCapThrew = true; }
  assert(
    prioEvicted.ok && prioEvicted.overflowed && !prioEvicted.events.some((e) => e.castId === 77) &&
      focusPreserved.ok && !focusPreserved.overflowed && focusPreserved.droppedCount === 0 &&
      focusPreserved.events.length === 3 && focusPreserved.events[0].castId === 77 &&
      mergedChrono.ok && mergedChrono.events.length === 11 &&
      mergedChrono.events[0].seq === 1 && mergedChrono.events[mergedChrono.events.length - 1].seq === 123 &&
      unconfiguredFocus.ok && unconfiguredFocus.events.length === 0 && badFocusCapThrew,
    "Player-dedicated focusActor lane & merged dedup regression failed",
  );

  // 17. observeTransientWindow: confirm fast-resolving projectile under 9-AI flood + out-of-window & invalid input checks (MOBA R588)
  const projRing = new ReadonlyStepEventRingBuffer({
    capacity: 8,
    priorityCapacity: 8,
    focusActorId: "veyra_player",
    focusActorCapacity: 16,
  });
  projRing.push({ type: "projectileSpawned", tick: 774, sourceHeroId: "veyra_player", castId: "q_774" });
  projRing.push({ type: "castResolved", tick: 776, sourceHeroId: "veyra_player", castId: "q_774", targetId: "enemy_mid" });
  for (let i = 0; i < 30; i += 1) {
    projRing.push({ type: "basicAttack", tick: 777 + i, sourceHeroId: `ai_hero_${i % 9}` });
  }
  const winHit = projRing.observeTransientWindow({
    afterSeq: 0,
    lane: "focusActor",
    types: ["projectileSpawned", "castResolved"],
    sourceHeroId: "veyra_player",
    minTick: 770,
    maxTick: 780,
  });
  const winMiss = projRing.observeTransientWindow({
    afterSeq: 0,
    lane: "focusActor",
    types: ["projectileSpawned"],
    minTick: 780,
    maxTick: 800,
  });
  const winEmptyTypes = projRing.observeTransientWindow({ types: [] });
  const winInverted = projRing.observeTransientWindow({ types: ["projectileSpawned"], minTick: 800, maxTick: 770 });
  const winBadLane = projRing.observeTransientWindow({ types: ["projectileSpawned"], lane: "bogus" });
  assert(
    winHit.ok && winHit.observed && winHit.count === 2 &&
      winHit.firstTick === 774 && winHit.lastTick === 776 && winHit.castIds.includes("q_774") &&
      winMiss.ok && !winMiss.observed && winMiss.count === 0 &&
      !winEmptyTypes.ok && winEmptyTypes.issues.includes("missing_types") &&
      !winInverted.ok && winInverted.issues.includes("inverted_tick_window") &&
      !winBadLane.ok && winBadLane.issues.includes("invalid_lane"),
    "observeTransientWindow normal/miss/invalid regression failed",
  );

  // 18. R793 createGroundTeamIndicatorConfig +0 DC 3-channel ally-bot foreground subordination (absorbs MOBA-Like R692)
  const r793Player = createGroundTeamIndicatorConfig({ team: "ally", ownership: "player", radius: 1.0 });
  const r793AllyBot = createGroundTeamIndicatorConfig({ team: "ally", ownership: "ally_bot", radius: 1.0 });
  const r793Enemy = createGroundTeamIndicatorConfig({ team: "enemy", ownership: "enemy", radius: 1.0 });
  const r793Legacy = createGroundTeamIndicatorConfig({ team: "ally", radius: 1.0 });
  const r793BadOwn = createGroundTeamIndicatorConfig({ team: "ally", ownership: "spectator_bad" });
  assert(
    r793Player.ok &&
      r793Player.extraDrawCalls === 0 &&
      r793Player.priority === "critical" &&
      r793Player.pulseScale === 1.0 &&
      r793Player.controlRingOpacity === 0.68 &&
      r793AllyBot.ok &&
      r793AllyBot.extraDrawCalls === 0 &&
      r793AllyBot.priority === "subdued" &&
      r793AllyBot.material.color === 0x3b8ca6 &&
      r793AllyBot.material.opacity <= 0.5 &&
      r793AllyBot.pulseScale <= 0.55 &&
      r793AllyBot.chevronOpacity <= 0.48 &&
      r793AllyBot.controlRingOpacity <= 0.34 &&
      r793AllyBot.castWindupColorHex === 0x7ab8cc &&
      r793AllyBot.castWindupColorHex !== r793Player.castWindupColorHex &&
      r793Enemy.ok &&
      r793Enemy.priority === "critical" &&
      r793Enemy.controlRingOpacity === 0.68 &&
      r793Legacy.ok &&
      r793Legacy.material.color === 0x38bdf8 &&
      !r793BadOwn.ok &&
      r793BadOwn.error === "invalid_indicator_ownership",
    "R793 createGroundTeamIndicatorConfig 3-channel ally-bot subordination regression failed",
  );

  return { ok: true, passed: 18 };
}

if (typeof process !== "undefined" && process.argv?.[1]) {
  const { pathToFileURL } = await import("node:url");
  if (import.meta.url === pathToFileURL(process.argv[1]).href) {
    if (process.argv.includes("--selftest")) {
      console.log(JSON.stringify(runSelfTest()));
    } else {
      console.log("Usage: node game_b_client_runtime.mjs --selftest");
    }
  }
}
