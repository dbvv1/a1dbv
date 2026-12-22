#!/usr/bin/env node
/**
 * game_b_playable_ab_harness.mjs
 *
 * Reusable zero-dependency ESM verification harness for Game Track B:
 * 1) Representative playable scenario contracts for MOBA, FPS, and Racing default entries.
 * 2) Same-input, same-camera, same-scale A/B recording parity validator (preserving previous default build).
 * 3) Worst-frame, signed 3C interaction error, and explicit uncovered-boundary extractor + plateau guard.
 * 4) Deterministic shuffled double-blind packet builder (stripping build/branch/before-after leaks)
 *    and reviewer attention-check / unblinding verifier.
 *
 * Run offline self-test:
 *   node domains/game-dev/assets/tools/game_b_playable_ab_harness.mjs --selftest
 */

import crypto from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const SCENARIO_CONTRACTS = Object.freeze({
  moba_default: Object.freeze({
    id: "moba_default",
    genre: "moba",
    requiredCameraMode: "top_down_default",
    forbiddenCameraModes: Object.freeze(["diorama_turntable", "spawn_idle_only"]),
    requiredPhases: Object.freeze(["laning", "multi_unit_skirmish", "death", "respawn_return"]),
    maxCombatDrawCalls: 150,
    minFps: 60,
    preservedStrengths: Object.freeze(["silhouette_readability", "telegraph_hitbox_alignment", "menu_non_occlusion"]),
  }),
  fps_default: Object.freeze({
    id: "fps_default",
    genre: "fps",
    requiredCameraMode: "playable_1p_3p_default",
    forbiddenCameraModes: Object.freeze(["diorama_turntable", "static_level_eye_only"]),
    requiredPhases: Object.freeze([
      "locomotion",
      "stop_turn",
      "pitch_up_down",
      "camera_toggle",
      "fire_reload_interrupt_recover",
    ]),
    maxCombatDrawCalls: 150,
    minFps: 60,
    preservedStrengths: Object.freeze(["signed_pitch_aim", "no_chest_clipping", "hand_weapon_contact"]),
  }),
  fps_3p_observer: Object.freeze({
    id: "fps_3p_observer",
    genre: "fps",
    requiredCameraMode: "external_3p_observer",
    forbiddenCameraModes: Object.freeze(["diorama_turntable", "static_level_eye_only", "frozen_camera_single_frame"]),
    requiredPhases: Object.freeze([
      "locomotion",
      "stop_turn",
      "pitch_up",
      "pitch_down",
      "fire_recoil",
      "reload_recover",
    ]),
    maxCombatDrawCalls: 150,
    minFps: 60,
    preservedStrengths: Object.freeze(["signed_pitch_aim", "clean_stop_pose", "hand_weapon_contact"]),
  }),
  racing_default: Object.freeze({
    id: "racing_default",
    genre: "racing",
    requiredCameraMode: "chase_default",
    forbiddenCameraModes: Object.freeze(["overhead_full_island", "diorama_turntable"]),
    requiredPhases: Object.freeze(["tap_left_right", "chained_corners", "recenter", "spinout_recovery"]),
    maxCombatDrawCalls: 150,
    minFps: 60,
    preservedStrengths: Object.freeze(["signed_steering_response", "speed_cues", "shoulder_terrain_continuity"]),
  }),
});

/**
 * Validates that a baseline (preserved previous default build) and candidate recording
 * are strictly comparable: same default playable entry, same camera mode, same 16:9 >=1280x720
 * viewport scale, same real input script, isolated desktop, and distinct build identifiers.
 */
export function validateABRecordingParity(baseline, candidate) {
  const errors = [];
  if (!baseline || !candidate) {
    return { ok: false, errors: ["missing_baseline_or_candidate"] };
  }

  const contract = SCENARIO_CONTRACTS[baseline.scenarioId];
  if (!contract) {
    errors.push(`unknown_scenario:${String(baseline.scenarioId)}`);
  }
  if (baseline.scenarioId !== candidate.scenarioId) {
    errors.push(`scenario_mismatch:${baseline.scenarioId}!=${candidate.scenarioId}`);
  }
  if (!baseline.buildId || !candidate.buildId) {
    errors.push("missing_build_id");
  } else if (baseline.buildId === candidate.buildId) {
    errors.push(`identical_build_id:${baseline.buildId}`);
  }
  if (!baseline.entryPath || baseline.entryPath !== candidate.entryPath) {
    errors.push(`entry_path_mismatch:${baseline.entryPath}!=${candidate.entryPath}`);
  }
  if (/diorama|showcase|turntable/i.test(String(baseline.entryPath || ""))) {
    errors.push(`non_playable_entry:${baseline.entryPath}`);
  }
  if (baseline.cameraMode !== candidate.cameraMode) {
    errors.push(`camera_mode_mismatch:${baseline.cameraMode}!=${candidate.cameraMode}`);
  }
  if (contract) {
    if (candidate.cameraMode !== contract.requiredCameraMode) {
      errors.push(`camera_not_default:${candidate.cameraMode}!=${contract.requiredCameraMode}`);
    }
    if (contract.forbiddenCameraModes.includes(candidate.cameraMode)) {
      errors.push(`forbidden_camera_mode:${candidate.cameraMode}`);
    }
  }
  if (!baseline.viewport || !candidate.viewport) {
    errors.push("missing_viewport");
  } else {
    const { width: bw, height: bh } = baseline.viewport;
    const { width: cw, height: ch } = candidate.viewport;
    if (bw !== cw || bh !== ch) {
      errors.push(`viewport_scale_mismatch:${bw}x${bh}!=${cw}x${ch}`);
    }
    if (cw < 1280 || ch < 720) {
      errors.push(`viewport_below_720p:${cw}x${ch}`);
    }
    const aspect = cw / Math.max(1, ch);
    if (Math.abs(aspect - 16 / 9) > 0.02) {
      errors.push(`viewport_not_16_9:${aspect.toFixed(3)}`);
    }
  }
  if (!baseline.inputSequenceHash || baseline.inputSequenceHash !== candidate.inputSequenceHash) {
    errors.push("input_sequence_mismatch");
  }
  if (!baseline.isolatedDesktop || !candidate.isolatedDesktop) {
    errors.push("isolated_desktop_required");
  }
  if (!baseline.evidencePath || !candidate.evidencePath) {
    errors.push("missing_evidence_path");
  }

  return { ok: errors.length === 0, errors };
}

/**
 * Extracts worst frame, interaction errors, uncovered phases/items, and regression/plateau flags.
 */
export function extractPlayableDiagnostics(run, opts = {}) {
  const contract = SCENARIO_CONTRACTS[run?.scenarioId];
  const frames = Array.isArray(run?.frames) ? run.frames : [];
  const interactionErrors = Array.isArray(run?.interactionErrors) ? [...run.interactionErrors] : [];
  const coveredPhases = new Set(Array.isArray(run?.coveredPhases) ? run.coveredPhases : []);
  const uncoveredItems = Array.isArray(run?.uncoveredItems) ? [...run.uncoveredItems] : [];

  let worstFrame = null;
  for (const frame of frames) {
    if (!worstFrame || Number(frame.frameMs || 0) > Number(worstFrame.frameMs || 0)) {
      worstFrame = frame;
    }
    if (frame.signedResponseOk === false) {
      interactionErrors.push(`frame_${frame.index}_signed_3c_mismatch:${frame.defect || "unknown"}`);
    }
    if (frame.hudOccluded === true) {
      interactionErrors.push(`frame_${frame.index}_hud_or_menu_occlusion`);
    }
    if (frame.clippingOrBoneFight === true) {
      interactionErrors.push(`frame_${frame.index}_clipping_or_bone_fight`);
    }
  }

  if (contract) {
    for (const phase of contract.requiredPhases) {
      if (!coveredPhases.has(phase)) {
        uncoveredItems.push(`missing_phase:${phase}`);
      }
    }
  }
  if (frames.length === 0) {
    uncoveredItems.push("no_recorded_frames");
  }

  const baselineErrors = Number(opts.baselineInteractionErrorCount ?? 0);
  const preservedRegressions = Array.isArray(run?.preservedStrengthRegressions)
    ? run.preservedStrengthRegressions
    : [];
  const regressed = interactionErrors.length > baselineErrors || preservedRegressions.length > 0;
  const consecutiveNoGainRounds = Number(opts.consecutiveNoGainRounds ?? 0);

  return {
    scenarioId: run?.scenarioId ?? "unknown",
    buildId: run?.buildId ?? "unknown",
    frameCount: frames.length,
    worstFrame: worstFrame
      ? {
          index: worstFrame.index,
          frameMs: worstFrame.frameMs,
          drawCalls: worstFrame.drawCalls ?? null,
          note: worstFrame.note ?? "",
        }
      : null,
    interactionErrors,
    uncoveredItems,
    regressed,
    holdAndRetry: regressed || interactionErrors.length > 0,
    reauditAssetAndInteractionDesign: consecutiveNoGainRounds >= 2,
  };
}

function deterministicFlip(seed) {
  const digest = crypto.createHash("sha256").update(String(seed)).digest();
  return (digest[0] & 1) === 1;
}

function sanitizeLabel(text, forbiddenTokens) {
  let out = String(text || "");
  for (const tok of forbiddenTokens) {
    if (!tok) continue;
    const escaped = String(tok).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    out = out.replace(new RegExp(escaped, "gi"), "[REDACTED]");
  }
  return out;
}

/**
 * Builds a deterministic shuffled A/B blind-comparison packet.
 * Reviewer sees only Sample A vs Sample B (original images & motion clips), with build IDs,
 * branch names, and before/after labels stripped. Unblinding map is returned separately.
 */
export function createShuffledBlindPacket(baseline, candidate, seed) {
  const parity = validateABRecordingParity(baseline, candidate);
  if (!parity.ok) {
    throw new Error(`Cannot build blind packet: parity failed (${parity.errors.join(", ")})`);
  }

  const flip = deterministicFlip(`${seed}|${baseline.buildId}|${candidate.buildId}`);
  const sampleA = flip ? candidate : baseline;
  const sampleB = flip ? baseline : candidate;

  const forbiddenTokens = [
    baseline.buildId,
    candidate.buildId,
    "baseline",
    "candidate",
    "before",
    "after",
    "autopilot/gemini",
    "origin/main",
  ];

  const packetId = crypto
    .createHash("sha256")
    .update(`${seed}|${sampleA.buildId}|${sampleB.buildId}`)
    .digest("hex")
    .slice(0, 12);

  return {
    packetId,
    reviewerPayload: {
      scenarioId: baseline.scenarioId,
      cameraMode: baseline.cameraMode,
      viewport: baseline.viewport,
      instructions:
        "Inspect original-resolution frames and continuous motion clips for Sample A and Sample B. " +
        "Report concrete visible/motion differences referencing BOTH Sample A and Sample B before choosing winner (A, B, or TIE).",
      samples: {
        A: {
          label: "Sample A",
          frames: sampleA.mediaRefs.map((r) => sanitizeLabel(r, forbiddenTokens)),
          motionClip: sanitizeLabel(sampleA.motionClipRef || "", forbiddenTokens),
        },
        B: {
          label: "Sample B",
          frames: sampleB.mediaRefs.map((r) => sanitizeLabel(r, forbiddenTokens)),
          motionClip: sanitizeLabel(sampleB.motionClipRef || "", forbiddenTokens),
        },
      },
    },
    sealedKey: {
      packetId,
      A: flip ? "candidate" : "baseline",
      B: flip ? "baseline" : "candidate",
      flipped: flip,
    },
  };
}

/**
 * Verifies that an independent reviewer actually inspected BOTH Sample A and Sample B
 * and cited concrete differences, then unblinds the verdict.
 */
export function verifyBlindReviewAttestation(packet, reviewResponse) {
  const errors = [];
  if (!packet?.sealedKey || !reviewResponse) {
    return { ok: false, errors: ["missing_packet_or_review"] };
  }

  const winner = String(reviewResponse.winner || "").toUpperCase();
  if (!["A", "B", "TIE"].includes(winner)) {
    errors.push(`invalid_winner:${winner}`);
  }
  const obsA = String(reviewResponse.sampleAObservation || "").trim();
  const obsB = String(reviewResponse.sampleBObservation || "").trim();
  const diffSummary = String(reviewResponse.concreteDiff || "").trim();

  if (obsA.length < 12) errors.push("missing_sample_a_observation");
  if (obsB.length < 12) errors.push("missing_sample_b_observation");
  if (diffSummary.length < 16) errors.push("missing_concrete_ab_diff");
  if (obsA && obsB && obsA.toLowerCase() === obsB.toLowerCase()) {
    errors.push("identical_ab_observations_suspected_rubber_stamp");
  }
  if (reviewResponse.sawOriginalMedia !== true || reviewResponse.sawContinuousMotion !== true) {
    errors.push("reviewer_did_not_confirm_original_media_and_motion");
  }

  if (errors.length > 0) {
    return { ok: false, errors, unblindedWinner: null };
  }

  const unblindedWinner = winner === "TIE" ? "tie" : packet.sealedKey[winner];
  return {
    ok: true,
    errors: [],
    packetId: packet.sealedKey.packetId,
    rawWinner: winner,
    unblindedWinner,
    candidateWon: unblindedWinner === "candidate",
  };
}

/**
 * Cross-frame RMSE anti-freeze / live-motion guard (FPS-LIke R511 S1-Arch-4):
 * Rejects empty sequences or static/frozen camera captures where consecutive frame RMSE
 * falls below minMotionRmse across playable action segments.
 */
export function auditMotionFrameRmse({
  framePairRmse = [],
  minMotionRmse = 0.04,
  maxStaticConsecutivePairs = 0,
} = {}) {
  const violations = [];
  if (!Array.isArray(framePairRmse) || framePairRmse.length === 0) {
    return {
      ok: false,
      minRmse: 0,
      meanRmse: 0,
      staticPairCount: 0,
      maxConsecutiveStatic: 0,
      violations: ["MISSING_FRAME_PAIR_RMSE"],
    };
  }
  let staticPairCount = 0;
  let consecutive = 0;
  let maxConsecutiveStatic = 0;
  let sum = 0;
  let minRmse = Infinity;
  for (let i = 0; i < framePairRmse.length; i += 1) {
    const val = Number(framePairRmse[i]);
    if (!Number.isFinite(val) || val < 0) {
      violations.push(`INVALID_RMSE_AT_PAIR_${i}`);
      continue;
    }
    sum += val;
    if (val < minRmse) minRmse = val;
    if (val < minMotionRmse) {
      staticPairCount += 1;
      consecutive += 1;
      if (consecutive > maxConsecutiveStatic) maxConsecutiveStatic = consecutive;
    } else {
      consecutive = 0;
    }
  }
  if (maxConsecutiveStatic > maxStaticConsecutivePairs) {
    violations.push(`FROZEN_OR_STATIC_MOTION_PAIRS(${maxConsecutiveStatic}>${maxStaticConsecutivePairs},min=${minRmse.toFixed(4)})`);
  }
  const meanRmse = Number((sum / framePairRmse.length).toFixed(4));
  return {
    ok: violations.length === 0,
    minRmse: Number((Number.isFinite(minRmse) ? minRmse : 0).toFixed(4)),
    meanRmse,
    staticPairCount,
    maxConsecutiveStatic,
    violations,
  };
}

/**
 * High-frequency min-HP burst damage auditor (codifying MOBA-Like R614 10ms sampling):
 * Prevents passive HP regeneration from masking real skill hits that coarse endpoint-only
 * polling misses, while flagging missing, non-monotonic, or overly coarse sample traces.
 */
export function auditBurstMinHpTrace(samples, opts = {}) {
  const minDamageDelta = Number(opts.minDamageDelta ?? 5);
  const maxSampleIntervalMs = Number(opts.maxSampleIntervalMs ?? 25);
  const minSampleCount = Number(opts.minSampleCount ?? 3);
  const violations = [];

  if (!Array.isArray(samples) || samples.length === 0) {
    return {
      ok: false,
      sampleCount: 0,
      baselineHp: null,
      minHp: null,
      endHp: null,
      peakDamageDelta: 0,
      endDamageDelta: 0,
      regenRecoveredHp: 0,
      regenMaskedEndpointHit: false,
      maxGapMs: 0,
      violations: ["MISSING_HP_SAMPLES"],
    };
  }

  let prevTMs = -Infinity;
  let maxGapMs = 0;
  let minHp = Infinity;
  let firstValidHp = null;
  let lastValidHp = null;
  let validCount = 0;

  for (let i = 0; i < samples.length; i += 1) {
    const entry = samples[i];
    const tMs = Number(entry?.tMs);
    const hp = Number(entry?.hp);
    if (!Number.isFinite(tMs) || !Number.isFinite(hp) || hp < 0 || tMs < prevTMs) {
      violations.push(`INVALID_HP_SAMPLE_AT_${i}`);
      continue;
    }
    if (validCount > 0) {
      const gap = tMs - prevTMs;
      if (gap > maxGapMs) maxGapMs = gap;
    } else {
      firstValidHp = hp;
    }
    prevTMs = tMs;
    lastValidHp = hp;
    if (hp < minHp) minHp = hp;
    validCount += 1;
  }

  if (validCount < minSampleCount) {
    violations.push(`INSUFFICIENT_HP_SAMPLES(${validCount}<${minSampleCount})`);
  }
  if (validCount >= 2 && maxGapMs > maxSampleIntervalMs) {
    violations.push(`COARSE_SAMPLE_INTERVAL(${Number(maxGapMs.toFixed(2))}ms>${maxSampleIntervalMs}ms)`);
  }

  const baselineHp = Number.isFinite(Number(opts.baselineHp))
    ? Number(opts.baselineHp)
    : firstValidHp;
  const peakDamageDelta =
    baselineHp !== null && Number.isFinite(minHp)
      ? Number((baselineHp - minHp).toFixed(4))
      : 0;
  const endDamageDelta =
    baselineHp !== null && lastValidHp !== null
      ? Number((baselineHp - lastValidHp).toFixed(4))
      : 0;
  const regenRecoveredHp =
    lastValidHp !== null && Number.isFinite(minHp)
      ? Number(Math.max(0, lastValidHp - minHp).toFixed(4))
      : 0;
  const regenMaskedEndpointHit =
    peakDamageDelta >= minDamageDelta && endDamageDelta < minDamageDelta;

  if (validCount > 0 && peakDamageDelta < minDamageDelta) {
    violations.push(`NO_BURST_DAMAGE_DETECTED(peakDelta=${peakDamageDelta}<${minDamageDelta})`);
  }

  return {
    ok: violations.length === 0,
    sampleCount: validCount,
    baselineHp,
    minHp: Number.isFinite(minHp) ? minHp : null,
    endHp: lastValidHp,
    peakDamageDelta,
    endDamageDelta,
    regenRecoveredHp,
    regenMaskedEndpointHit,
    maxGapMs: Number(maxGapMs.toFixed(2)),
    violations,
  };
}

/**
 * First-frame async GLB settle auditor (codifying FPS-LIke R599 root-cause discovery):
 * Rejects A/B captures taken before async GLB swaps finish (which fall back to procedural
 * placeholders with inflated draw calls, e.g. 40 vs 18, causing false p5 luminance swings).
 */
export function auditAsyncGlbSettleBeforeCapture(captureTelemetry, opts = {}) {
  const requireGlbReady = opts.requireGlbReady !== false;
  const minSettledFrames = Number(opts.minSettledFrames ?? 2);
  const expectedDrawCallMax = Number.isFinite(Number(opts.expectedDrawCallMax))
    ? Number(opts.expectedDrawCallMax)
    : null;
  const violations = [];

  if (!captureTelemetry || typeof captureTelemetry !== "object") {
    return {
      ok: false,
      glbReady: false,
      pendingGlbLoads: null,
      proceduralFallbackActive: null,
      firstFrameDrawCalls: null,
      settledFramesAfterSwap: 0,
      violations: ["MISSING_CAPTURE_TELEMETRY"],
    };
  }

  const glbReady = captureTelemetry.glbReady === true;
  const pendingGlbLoads = Number(captureTelemetry.pendingGlbLoads ?? 0);
  const proceduralFallbackActive = Boolean(captureTelemetry.proceduralFallbackActive);
  const firstFrameDrawCalls = Number.isFinite(Number(captureTelemetry.firstFrameDrawCalls))
    ? Number(captureTelemetry.firstFrameDrawCalls)
    : null;
  const settledFramesAfterSwap = Number.isFinite(Number(captureTelemetry.settledFramesAfterSwap))
    ? Number(captureTelemetry.settledFramesAfterSwap)
    : 0;

  if (requireGlbReady && !glbReady) {
    violations.push("ASYNC_GLB_NOT_SETTLED");
  }
  if (!Number.isFinite(pendingGlbLoads) || pendingGlbLoads > 0) {
    violations.push(`PENDING_ASYNC_GLB_LOADS(${pendingGlbLoads})`);
  }
  if (proceduralFallbackActive) {
    violations.push("PROCEDURAL_FALLBACK_ACTIVE_AT_CAPTURE");
  }
  if (expectedDrawCallMax !== null && firstFrameDrawCalls !== null && firstFrameDrawCalls > expectedDrawCallMax) {
    violations.push(`FIRST_FRAME_DRAW_CALL_FALLBACK_SPIKE(${firstFrameDrawCalls}>${expectedDrawCallMax})`);
  }
  if (settledFramesAfterSwap < minSettledFrames) {
    violations.push(`INSUFFICIENT_POST_SWAP_SETTLE_FRAMES(${settledFramesAfterSwap}<${minSettledFrames})`);
  }

  return {
    ok: violations.length === 0,
    glbReady,
    pendingGlbLoads: Number.isFinite(pendingGlbLoads) ? pendingGlbLoads : null,
    proceduralFallbackActive,
    firstFrameDrawCalls,
    settledFramesAfterSwap,
    violations,
  };
}

/**
 * Multi-agent player-attributed combat impact auditor (codifying MOBA-Like R620 audit):
 * Prevents team-aggregate HP drops caused by AI teammates from masking a whiffed player cast
 * (e.g. player stopped out-of-range at 19.73m with heroDamagedByPlayerCount = 0).
 */
export function auditPlayerAttributedCombatImpact(combatTelemetry, opts = {}) {
  const minPlayerHits = Number(opts.minPlayerHits ?? 1);
  const requirePlayerCast = opts.requirePlayerCast !== false;
  const maxEngageDistanceM = Number.isFinite(Number(opts.maxEngageDistanceM))
    ? Number(opts.maxEngageDistanceM)
    : null;
  const violations = [];

  if (!combatTelemetry || typeof combatTelemetry !== "object") {
    return {
      ok: false,
      playerCastCount: 0,
      heroDamagedByPlayerCount: 0,
      teamEnemyHpDrop: 0,
      maskedByAiTeamDamage: false,
      engageDistanceM: null,
      violations: ["MISSING_COMBAT_TELEMETRY"],
    };
  }

  const playerCastCount = Number(combatTelemetry.playerCastCount ?? 0);
  const heroDamagedByPlayerCount = Number(combatTelemetry.heroDamagedByPlayerCount ?? 0);
  const teamEnemyHpDrop = Number(combatTelemetry.teamEnemyHpDrop ?? 0);
  const engageDistanceM = Number.isFinite(Number(combatTelemetry.engageDistanceM))
    ? Number(combatTelemetry.engageDistanceM)
    : null;

  if (requirePlayerCast && (!Number.isFinite(playerCastCount) || playerCastCount < 1)) {
    violations.push("NO_PLAYER_CAST_RECORDED");
  }
  const maskedByAiTeamDamage =
    Number.isFinite(teamEnemyHpDrop) &&
    teamEnemyHpDrop > 0 &&
    (!Number.isFinite(heroDamagedByPlayerCount) || heroDamagedByPlayerCount < minPlayerHits);
  if (maskedByAiTeamDamage) {
    violations.push(
      `TEAM_HP_DROP_MASKED_PLAYER_WHIFF(teamDrop=${teamEnemyHpDrop},playerHits=${heroDamagedByPlayerCount})`
    );
  }
  if (!Number.isFinite(heroDamagedByPlayerCount) || heroDamagedByPlayerCount < minPlayerHits) {
    violations.push(`PLAYER_ATTRIBUTED_HITS_BELOW_MIN(${heroDamagedByPlayerCount}<${minPlayerHits})`);
  }
  if (maxEngageDistanceM !== null && engageDistanceM !== null && engageDistanceM > maxEngageDistanceM) {
    violations.push(`ENGAGE_DISTANCE_OUT_OF_RANGE(${engageDistanceM}m>${maxEngageDistanceM}m)`);
  }

  return {
    ok: violations.length === 0,
    playerCastCount: Number.isFinite(playerCastCount) ? playerCastCount : 0,
    heroDamagedByPlayerCount: Number.isFinite(heroDamagedByPlayerCount) ? heroDamagedByPlayerCount : 0,
    teamEnemyHpDrop: Number.isFinite(teamEnemyHpDrop) ? teamEnemyHpDrop : 0,
    maskedByAiTeamDamage,
    engageDistanceM,
    violations,
  };
}

/**
 * Survival disengage-before-PNG-I/O ordering auditor (codifying MOBA-Like R618-R619 discovery):
 * Ensures low-HP survival/kite guards execute BEFORE blocking screenshot I/O so live ticks
 * cannot kill the controlled hero during PNG encoding.
 */
export function auditDisengageBeforeCapture(captureTimeline, opts = {}) {
  const lowHpThreshold = Number(opts.lowHpThreshold ?? 480);
  const minRetreatDistanceM = Number(opts.minRetreatDistanceM ?? 0);
  const requireUnconditionalPostBurstDisengage = opts.requireUnconditionalPostBurstDisengage === true;
  const violations = [];

  if (!captureTimeline || typeof captureTimeline !== "object") {
    return {
      ok: false,
      lowHpRisk: false,
      disengageBeforePng: false,
      unconditionalDisengageBypassed: false,
      playerAliveAfterCapture: false,
      retreatDistanceM: null,
      violations: ["MISSING_CAPTURE_TIMELINE"],
    };
  }

  const toFiniteOrNull = (v) => (v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v)) ? Number(v) : null);
  const playerHpAtDanger = toFiniteOrNull(captureTimeline.playerHpAtDanger);
  const disengageTriggeredAtMs = toFiniteOrNull(captureTimeline.disengageTriggeredAtMs);
  const pngCaptureStartedAtMs = toFiniteOrNull(captureTimeline.pngCaptureStartedAtMs);
  const playerAliveAfterCapture = captureTimeline.playerAliveAfterCapture === true;
  const retreatDistanceM = toFiniteOrNull(captureTimeline.retreatDistanceM);

  const lowHpRisk = playerHpAtDanger !== null && playerHpAtDanger <= lowHpThreshold;
  const disengageBeforePng =
    disengageTriggeredAtMs !== null &&
    pngCaptureStartedAtMs !== null &&
    disengageTriggeredAtMs < pngCaptureStartedAtMs;
  const unconditionalDisengageBypassed =
    requireUnconditionalPostBurstDisengage &&
    !lowHpRisk &&
    (disengageTriggeredAtMs === null || (pngCaptureStartedAtMs !== null && disengageTriggeredAtMs >= pngCaptureStartedAtMs));

  if (!playerAliveAfterCapture) {
    violations.push("PLAYER_DIED_DURING_CAPTURE_WINDOW");
  }
  if (lowHpRisk) {
    if (disengageTriggeredAtMs === null) {
      violations.push("LOW_HP_DISENGAGE_NOT_TRIGGERED");
    } else if (pngCaptureStartedAtMs !== null && disengageTriggeredAtMs >= pngCaptureStartedAtMs) {
      violations.push(
        `PNG_IO_BLOCKED_BEFORE_DISENGAGE(${disengageTriggeredAtMs}ms>=${pngCaptureStartedAtMs}ms)`
      );
    }
  }
  if (unconditionalDisengageBypassed) {
    violations.push(
      `UNCONDITIONAL_POST_BURST_DISENGAGE_BYPASSED(hp=${playerHpAtDanger === null ? "null" : playerHpAtDanger},disengageMs=${disengageTriggeredAtMs === null ? "null" : disengageTriggeredAtMs})`
    );
  }
  if (minRetreatDistanceM > 0 && (retreatDistanceM === null || retreatDistanceM < minRetreatDistanceM)) {
    violations.push(
      `INSUFFICIENT_RETREAT_DISTANCE(${retreatDistanceM === null ? "null" : retreatDistanceM}m<${minRetreatDistanceM}m)`
    );
  }

  return {
    ok: violations.length === 0,
    lowHpRisk,
    disengageBeforePng,
    unconditionalDisengageBypassed,
    playerAliveAfterCapture,
    retreatDistanceM,
    violations,
  };
}

/**
 * Targeted-skill input sequence auditor (codifying MOBA-Like R630 root cause):
 * Prevents test harnesses from pressing Escape immediately after a targeted mobility/skill
 * hotkey (e.g. w -> Escape -> right), which cancels the dash instead of confirming with left-click.
 */
export function auditTargetedSkillInputSequence(inputEvents, opts = {}) {
  const targetedHotkeys = new Set(
    (Array.isArray(opts.targetedHotkeys) ? opts.targetedHotkeys : ["w", "KeyW"]).map((k) => String(k).toLowerCase())
  );
  const cancelKeys = new Set(
    (Array.isArray(opts.cancelKeys) ? opts.cancelKeys : ["escape", "esc"]).map((k) => String(k).toLowerCase())
  );
  const confirmActions = new Set(
    (Array.isArray(opts.confirmActions) ? opts.confirmActions : ["left_click", "mouse_left", "click_left"]).map((k) =>
      String(k).toLowerCase()
    )
  );
  const violations = [];

  if (!Array.isArray(inputEvents) || inputEvents.length === 0) {
    return {
      ok: false,
      targetedCastsAttempted: 0,
      confirmedCount: 0,
      cancelledByEscapeCount: 0,
      violations: ["MISSING_INPUT_SEQUENCE"],
    };
  }

  let targetedCastsAttempted = 0;
  let confirmedCount = 0;
  let cancelledByEscapeCount = 0;
  let pendingHotkey = null;

  for (let i = 0; i < inputEvents.length; i += 1) {
    const raw = inputEvents[i];
    const token = String(typeof raw === "string" ? raw : raw?.action ?? raw?.key ?? "").toLowerCase();
    if (!token) continue;
    if (pendingHotkey !== null) {
      if (confirmActions.has(token)) {
        confirmedCount += 1;
        pendingHotkey = null;
        continue;
      }
      if (cancelKeys.has(token)) {
        cancelledByEscapeCount += 1;
        violations.push(`TARGETED_SKILL_CANCELLED_BY_ESCAPE(hotkey=${pendingHotkey},index=${i})`);
        pendingHotkey = null;
        continue;
      }
    }
    if (targetedHotkeys.has(token)) {
      targetedCastsAttempted += 1;
      pendingHotkey = token;
    }
  }

  return {
    ok: violations.length === 0,
    targetedCastsAttempted,
    confirmedCount,
    cancelledByEscapeCount,
    violations,
  };
}

/**
 * Third-person locomotion & pose telemetry auditor (codifying FPS-LIke R606 View.actorPoseTelemetry):
 * Validates sculpted GLB adoption ratio, real stride/upper-yaw-lag/pivot/decel movement ranges,
 * and optional bot crouch coverage so pixel-only passes cannot hide zero-crouch AI blindspots.
 */
export function auditThirdPersonLocomotionTelemetry(samples, opts = {}) {
  const minSamples = Number(opts.minSamples ?? 1);
  const minSculptedGlbRatio = Number(opts.minSculptedGlbRatio ?? 0.95);
  const minPeakStrideBlend = Number(opts.minPeakStrideBlend ?? 0.25);
  const minPeakUpperYawLagRad = Number(opts.minPeakUpperYawLagRad ?? 0.05);
  const minPeakPivotStep = Number(opts.minPeakPivotStep ?? 0.05);
  const minPeakDecel = Number(opts.minPeakDecel ?? 0.1);
  const requireBotCrouchCoverage = opts.requireBotCrouchCoverage === true;
  const minBotCrouchBlend = Number(opts.minBotCrouchBlend ?? 0.15);
  const violations = [];

  if (!Array.isArray(samples) || samples.length < minSamples) {
    return {
      ok: false,
      sampleCount: Array.isArray(samples) ? samples.length : 0,
      sculptedGlbRatio: 0,
      maxStrideBlend: 0,
      maxAbsUpperYawLagRad: 0,
      maxPivotStep: 0,
      maxDecel: 0,
      botCrouchSamples: 0,
      maxBotCrouchBlend: 0,
      playerCrouchSamples: 0,
      maxPlayerCrouchBlend: 0,
      violations: ["MISSING_3P_POSE_TELEMETRY"],
    };
  }

  let sculptedGlbCount = 0;
  let maxStrideBlend = 0;
  let maxAbsUpperYawLagRad = 0;
  let maxPivotStep = 0;
  let maxDecel = 0;
  let botCrouchSamples = 0;
  let maxBotCrouchBlend = 0;
  let playerCrouchSamples = 0;
  let maxPlayerCrouchBlend = 0;

  for (const s of samples) {
    if (!s || typeof s !== "object") continue;
    if (s.isSculptedGlb !== false) sculptedGlbCount += 1;
    const stride = Math.max(0, Number(s.strideBlend ?? 0) || 0);
    const yawLag = Math.abs(Number(s.upperYawLagRad ?? 0) || 0);
    const pivot = Math.max(0, Number(s.pivotStep ?? 0) || 0);
    const decel = Math.max(0, Number(s.decel ?? 0) || 0);
    const crouch = Math.max(0, Number(s.crouchBlend ?? 0) || 0);
    if (stride > maxStrideBlend) maxStrideBlend = stride;
    if (yawLag > maxAbsUpperYawLagRad) maxAbsUpperYawLagRad = yawLag;
    if (pivot > maxPivotStep) maxPivotStep = pivot;
    if (decel > maxDecel) maxDecel = decel;
    const isPlayer = s.isPlayer === true || String(s.role || "").toLowerCase() === "player";
    if (isPlayer) {
      if (crouch > 0.01) playerCrouchSamples += 1;
      if (crouch > maxPlayerCrouchBlend) maxPlayerCrouchBlend = crouch;
    } else {
      if (crouch > 0.01) botCrouchSamples += 1;
      if (crouch > maxBotCrouchBlend) maxBotCrouchBlend = crouch;
    }
  }

  const sampleCount = samples.length;
  const sculptedGlbRatio = Number((sculptedGlbCount / sampleCount).toFixed(4));
  if (sculptedGlbRatio < minSculptedGlbRatio) {
    violations.push(`SCULPTED_GLB_RATIO_BELOW_MIN(${sculptedGlbRatio}<${minSculptedGlbRatio})`);
  }
  if (maxStrideBlend < minPeakStrideBlend) {
    violations.push(`FROZEN_STRIDE_BLEND(${maxStrideBlend.toFixed(3)}<${minPeakStrideBlend})`);
  }
  if (maxAbsUpperYawLagRad < minPeakUpperYawLagRad) {
    violations.push(`ZERO_UPPER_YAW_LAG(${maxAbsUpperYawLagRad.toFixed(3)}<${minPeakUpperYawLagRad})`);
  }
  if (maxPivotStep < minPeakPivotStep) {
    violations.push(`ZERO_PIVOT_STEP(${maxPivotStep.toFixed(3)}<${minPeakPivotStep})`);
  }
  if (maxDecel < minPeakDecel) {
    violations.push(`ZERO_DECEL_RESPONSE(${maxDecel.toFixed(3)}<${minPeakDecel})`);
  }
  if (requireBotCrouchCoverage && (botCrouchSamples === 0 || maxBotCrouchBlend < minBotCrouchBlend)) {
    violations.push(`BOT_CROUCH_COVERAGE_ZERO(samples=${botCrouchSamples},maxBlend=${maxBotCrouchBlend.toFixed(3)})`);
  }

  return {
    ok: violations.length === 0,
    sampleCount,
    sculptedGlbRatio,
    maxStrideBlend: Number(maxStrideBlend.toFixed(4)),
    maxAbsUpperYawLagRad: Number(maxAbsUpperYawLagRad.toFixed(4)),
    maxPivotStep: Number(maxPivotStep.toFixed(4)),
    maxDecel: Number(maxDecel.toFixed(4)),
    botCrouchSamples,
    maxBotCrouchBlend: Number(maxBotCrouchBlend.toFixed(4)),
    playerCrouchSamples,
    maxPlayerCrouchBlend: Number(maxPlayerCrouchBlend.toFixed(4)),
    violations,
  };
}

/**
 * Audits event-locked cast/action burst capture spans (MOBA-Like R624):
 * blocking page.screenshot() PNG I/O between burst frames stretches ticks across
 * seconds (e.g. [757, 921, 1086], +5.5s/+11.0s), completely missing a real
 * telegraph -> release -> impact window (e.g. ticks 760..795).
 */
export function auditEventLockedBurstCaptureSpan(burstFrames, opts = {}) {
  const maxTickSpan = Number(opts.maxTickSpan ?? 45);
  const eventStartTick = Number.isFinite(Number(opts.eventStartTick)) ? Number(opts.eventStartTick) : null;
  const eventEndTick = Number.isFinite(Number(opts.eventEndTick)) ? Number(opts.eventEndTick) : null;
  const minFramesInWindow = Number(opts.minFramesInWindow ?? 2);
  const violations = [];

  if (!Array.isArray(burstFrames) || burstFrames.length < 2) {
    return {
      ok: false,
      tickSpan: null,
      framesInEventWindow: 0,
      violations: ["MISSING_BURST_CAPTURE_FRAMES"],
    };
  }

  const ticks = [];
  for (let i = 0; i < burstFrames.length; i += 1) {
    const raw = burstFrames[i];
    const t = typeof raw === "number" ? raw : Number(raw?.tick);
    if (!Number.isFinite(t)) {
      violations.push(`INVALID_BURST_TICK_AT_${i}`);
      continue;
    }
    if (ticks.length > 0 && t < ticks[ticks.length - 1]) {
      violations.push(`NON_MONOTONIC_BURST_TICK_AT_${i}(${t}<${ticks[ticks.length - 1]})`);
    }
    ticks.push(t);
  }

  if (ticks.length < 2) {
    return { ok: false, tickSpan: null, framesInEventWindow: 0, violations };
  }

  const tickSpan = ticks[ticks.length - 1] - ticks[0];
  if (tickSpan > maxTickSpan) {
    violations.push(`BURST_CAPTURE_TICK_SPAN_EXCEEDED(${tickSpan}>${maxTickSpan})`);
  }

  let framesInEventWindow = ticks.length;
  if (eventStartTick !== null && eventEndTick !== null) {
    framesInEventWindow = ticks.filter((t) => t >= eventStartTick && t <= eventEndTick).length;
    if (framesInEventWindow < minFramesInWindow) {
      violations.push(
        `BURST_MISSED_EVENT_WINDOW(${framesInEventWindow}<${minFramesInWindow} in [${eventStartTick},${eventEndTick}])`
      );
    }
  }

  return {
    ok: violations.length === 0,
    firstTick: ticks[0],
    lastTick: ticks[ticks.length - 1],
    tickSpan,
    framesInEventWindow,
    violations,
  };
}

/**
 * Sim-state-gated burst sequence auditor (codifying MOBA-Like R634->R636 root cause):
 * Rejects fixed wall-clock waitForTimeout() sleeps between combat casts, un-gated casts,
 * blocking PNG captures triggered while still inside an enemy hazard before retreat, and
 * lethal HP drops during verification sequences.
 */
export function auditSimStateGatedBurstSequence(steps, opts = {}) {
  const maxWallClockSleepMs = Number(opts.maxWallClockSleepMs ?? 80);
  const requireSimStateGateAfterCast = opts.requireSimStateGateAfterCast !== false;
  const requireRetreatBeforeHazardPng = opts.requireRetreatBeforeHazardPng !== false;
  const violations = [];

  if (!Array.isArray(steps) || steps.length === 0) {
    return {
      ok: false,
      stepCount: 0,
      wallClockSleepCount: 0,
      minPlayerHp: null,
      retreatBeforeHazardPngOk: false,
      violations: ["MISSING_BURST_SEQUENCE_STEPS"],
    };
  }

  let wallClockSleepCount = 0;
  let minPlayerHp = Infinity;
  let pendingCastSkill = null;
  let pendingCastIndex = -1;
  let retreatedSinceHazard = false;
  let retreatBeforeHazardPngOk = true;

  for (let i = 0; i < steps.length; i += 1) {
    const s = steps[i];
    if (!s || typeof s !== "object") continue;
    const type = String(s.type || "").toLowerCase();
    const hp = Number(s.playerHp);
    if (Number.isFinite(hp) && hp < minPlayerHp) minPlayerHp = hp;
    const inHazard = s.inEnemyHazard === true;

    if (type === "cast") {
      if (requireSimStateGateAfterCast && pendingCastSkill !== null) {
        violations.push(`CAST_MISSING_SIM_STATE_GATE(skill=${pendingCastSkill},index=${pendingCastIndex})`);
      }
      pendingCastSkill = String(s.skill || "unknown");
      pendingCastIndex = i;
      if (inHazard) retreatedSinceHazard = false;
      continue;
    }

    if (type === "wait_sim_state") {
      if (s.stateGate) {
        pendingCastSkill = null;
        pendingCastIndex = -1;
      }
      continue;
    }

    if (type === "wait_wall_clock") {
      const ms = Number(s.durationMs ?? 0);
      wallClockSleepCount += 1;
      if (ms > maxWallClockSleepMs || inHazard || pendingCastSkill !== null) {
        violations.push(`WALL_CLOCK_SLEEP_IN_COMBAT(ms=${ms},index=${i})`);
      }
      continue;
    }

    if (type === "retreat") {
      retreatedSinceHazard = true;
      continue;
    }

    if (type === "png_capture") {
      if (requireSimStateGateAfterCast && pendingCastSkill !== null) {
        violations.push(`CAST_MISSING_SIM_STATE_GATE(skill=${pendingCastSkill},index=${pendingCastIndex})`);
        pendingCastSkill = null;
      }
      if (requireRetreatBeforeHazardPng && inHazard && !retreatedSinceHazard) {
        retreatBeforeHazardPngOk = false;
        violations.push(`BLOCKING_PNG_CAPTURE_BEFORE_RETREAT(index=${i})`);
      }
    }
  }

  if (requireSimStateGateAfterCast && pendingCastSkill !== null) {
    violations.push(`CAST_MISSING_SIM_STATE_GATE(skill=${pendingCastSkill},index=${pendingCastIndex})`);
  }

  const resolvedMinHp = Number.isFinite(minPlayerHp) ? minPlayerHp : null;
  if (resolvedMinHp !== null && resolvedMinHp <= 0) {
    violations.push("PLAYER_DIED_DURING_BURST_SEQUENCE");
  }

  return {
    ok: violations.length === 0,
    stepCount: steps.length,
    wallClockSleepCount,
    minPlayerHp: resolvedMinHp,
    retreatBeforeHazardPngOk,
    violations,
  };
}

/**
 * Cross-lane 3P silhouette separation auditor (codifying FPS-LIke R610 screen-space bbox IoU & seamMeanGrad):
 * Ensures overlapping actors (IoU >= overlapIoUThreshold) retain legible silhouette rim/seam contrast
 * (same-faction >= minSameFactionSeamGrad, cross-faction >= minCrossFactionSeamGrad) rather than merging into a blob.
 */
export function auditCrossLaneSilhouetteSeparation(pairs, opts = {}) {
  const overlapIoUThreshold = Number(opts.overlapIoUThreshold ?? 0.15);
  const minSameFactionSeamGrad = Number(opts.minSameFactionSeamGrad ?? 12.0);
  const minCrossFactionSeamGrad = Number(opts.minCrossFactionSeamGrad ?? 18.0);
  const violations = [];

  if (!Array.isArray(pairs) || pairs.length === 0) {
    return {
      ok: false,
      pairCount: 0,
      overlappingPairCount: 0,
      minOverlapSeamGrad: null,
      violations: ["MISSING_SILHOUETTE_PAIRS"],
    };
  }

  let overlappingPairCount = 0;
  let minOverlapSeamGrad = Infinity;

  for (let i = 0; i < pairs.length; i += 1) {
    const p = pairs[i];
    if (!p || typeof p !== "object") continue;
    const iou = Number(p.iou ?? 0);
    const seamGrad = Number(p.seamMeanGrad);
    const sameFaction = p.sameFaction === true;
    if (!Number.isFinite(iou) || !Number.isFinite(seamGrad)) {
      violations.push(`INVALID_SILHOUETTE_PAIR_METRICS(index=${i})`);
      continue;
    }
    if (iou >= overlapIoUThreshold) {
      overlappingPairCount += 1;
      if (seamGrad < minOverlapSeamGrad) minOverlapSeamGrad = seamGrad;
      const threshold = sameFaction ? minSameFactionSeamGrad : minCrossFactionSeamGrad;
      if (seamGrad < threshold) {
        const label = p.pairId || `pair_${i}`;
        violations.push(
          `SILHOUETTE_SEAM_MUDDY(${label},sameFaction=${sameFaction},iou=${iou.toFixed(3)},seamGrad=${seamGrad.toFixed(2)}<${threshold})`
        );
      }
    }
  }

  return {
    ok: violations.length === 0,
    pairCount: pairs.length,
    overlappingPairCount,
    minOverlapSeamGrad: Number.isFinite(minOverlapSeamGrad) ? Number(minOverlapSeamGrad.toFixed(2)) : null,
    violations,
  };
}

/**
 * Codifies the MOBA-Like R638-R640 1v1 post-CC pre-retreat offensive cast guard:
 * prevents scripted combat harnesses from triggering an early retreat (e.g. W dash-out)
 * while HP is still above criticalHpFloor (default 150) before firing at least
 * minOffensiveCastsBeforeRetreat (default 1) offensive skill(s) (e.g. E/Q).
 *
 * @param {Array<{ tMs?: number, kind?: string, skill?: string, hp?: number, ccActive?: boolean }>} events
 * @param {{
 *   criticalHpFloor?: number,
 *   minOffensiveCastsBeforeRetreat?: number,
 *   offensiveSkills?: string[],
 *   retreatSkills?: string[],
 * }} [opts]
 */
export function auditOffensiveCastBeforeEarlyRetreat(events, opts = {}) {
  const criticalHpFloor = Number(opts.criticalHpFloor ?? 150);
  const minOffensiveCastsBeforeRetreat = Math.max(1, Number(opts.minOffensiveCastsBeforeRetreat ?? 1));
  const offensiveSet = new Set(
    (Array.isArray(opts.offensiveSkills) ? opts.offensiveSkills : ["E", "Q", "R"]).map((s) =>
      String(s).toUpperCase()
    )
  );
  const retreatSet = new Set(
    (Array.isArray(opts.retreatSkills) ? opts.retreatSkills : ["W", "RETREAT"]).map((s) =>
      String(s).toUpperCase()
    )
  );
  const violations = [];

  if (!Array.isArray(events) || events.length === 0) {
    return {
      ok: false,
      offensiveCastCount: 0,
      retreatCount: 0,
      earlyRetreatCount: 0,
      firstRetreatHp: null,
      criticalHpFloor,
      violations: ["MISSING_COMBAT_SEQUENCE_EVENTS"],
    };
  }

  let offensiveCastCount = 0;
  let retreatCount = 0;
  let earlyRetreatCount = 0;
  let firstRetreatHp = null;

  for (let i = 0; i < events.length; i += 1) {
    const ev = events[i];
    if (!ev || typeof ev !== "object") continue;
    const kind = String(ev.kind ?? "").toLowerCase();
    const skill = String(ev.skill ?? "").toUpperCase();
    const hp = ev.hp === undefined || ev.hp === null ? NaN : Number(ev.hp);

    const isOffensive = kind === "offensive_cast" || (kind === "cast" && offensiveSet.has(skill));
    const isRetreat = kind === "retreat" || (kind === "cast" && retreatSet.has(skill));

    if (isOffensive) {
      offensiveCastCount += 1;
    } else if (isRetreat) {
      retreatCount += 1;
      if (firstRetreatHp === null && Number.isFinite(hp)) firstRetreatHp = hp;
      if (offensiveCastCount < minOffensiveCastsBeforeRetreat) {
        if (!Number.isFinite(hp)) {
          violations.push(`RETREAT_MISSING_HP_TELEMETRY(index=${i})`);
        } else if (hp > criticalHpFloor) {
          earlyRetreatCount += 1;
          violations.push(
            `PREMATURE_RETREAT_BEFORE_OFFENSIVE_CAST(index=${i},skill=${skill || "RETREAT"},hp=${hp}>${criticalHpFloor},offensiveCasts=${offensiveCastCount}<${minOffensiveCastsBeforeRetreat})`
          );
        }
      }
    }
  }

  return {
    ok: violations.length === 0,
    offensiveCastCount,
    retreatCount,
    earlyRetreatCount,
    firstRetreatHp,
    criticalHpFloor,
    violations,
  };
}

/**
 * Audit cumulative combat-audio semantic coverage across bounded ring buffers
 * and interrupted-cast telegraph re-arming (codified from MOBA-Like R645:
 * a 64-entry decision ring buffer evicts early-match skill-e/skill-r semantics,
 * requiring a cumulative scheduledSemanticsAll set; interrupted offensive casts
 * must re-arm castBurst telegraph so impactLocked=true holds on both 1v1 and 5v5).
 *
 * @param {{
 *   ringBufferCapacity?: number,
 *   totalDecisionsRecorded?: number,
 *   ringBufferSemantics?: string[],
 *   scheduledSemanticsAll?: string[],
 *   interruptedCasts?: number,
 *   telegraphRearmedCount?: number,
 *   impactLocked?: boolean,
 * } | null} telemetry
 * @param {{
 *   requiredSemantics?: string[],
 *   requireImpactLocked?: boolean,
 * }} [opts]
 */
export function auditCumulativeSemanticsAndCastRearm(telemetry, opts = {}) {
  const requiredSemantics = Array.isArray(opts.requiredSemantics) && opts.requiredSemantics.length > 0
    ? opts.requiredSemantics.map((s) => String(s))
    : ["skill-q", "skill-w", "skill-e", "skill-r", "stone", "water"];
  const requireImpactLocked = opts.requireImpactLocked !== false;
  const violations = [];

  if (!telemetry || typeof telemetry !== "object") {
    return {
      ok: false,
      ringEvictionOccurred: false,
      missingFromRingOnly: requiredSemantics.slice(),
      missingFromCumulative: requiredSemantics.slice(),
      interruptedCasts: 0,
      telegraphRearmedCount: 0,
      impactLocked: false,
      violations: ["MISSING_SEMANTIC_AND_CAST_REARM_TELEMETRY"],
    };
  }

  const ringCapacity = Number(telemetry.ringBufferCapacity ?? 64);
  const totalDecisions = Number(telemetry.totalDecisionsRecorded ?? 0);
  const ringEvictionOccurred =
    Number.isFinite(ringCapacity) && ringCapacity > 0 && Number.isFinite(totalDecisions) && totalDecisions > ringCapacity;

  const ringSet = new Set(Array.isArray(telemetry.ringBufferSemantics) ? telemetry.ringBufferSemantics.map(String) : []);
  const hasCumulative = Array.isArray(telemetry.scheduledSemanticsAll);
  const cumSet = new Set(hasCumulative ? telemetry.scheduledSemanticsAll.map(String) : []);

  const missingFromRingOnly = requiredSemantics.filter((s) => !ringSet.has(s));
  const missingFromCumulative = requiredSemantics.filter((s) => !cumSet.has(s));

  if (!hasCumulative) {
    violations.push("MISSING_CUMULATIVE_SEMANTICS_SET");
  } else if (missingFromCumulative.length > 0) {
    violations.push(`CUMULATIVE_SEMANTICS_MISSING(${missingFromCumulative.join(",")})`);
  }

  const interruptedCasts = Math.max(0, Number(telemetry.interruptedCasts ?? 0));
  const telegraphRearmedCount = Math.max(0, Number(telemetry.telegraphRearmedCount ?? 0));
  const impactLocked = telemetry.impactLocked === true;

  if (interruptedCasts > 0 && telegraphRearmedCount < interruptedCasts) {
    violations.push(`INTERRUPTED_CAST_NOT_REARMED(rearmed=${telegraphRearmedCount}<interrupted=${interruptedCasts})`);
  }
  if (requireImpactLocked && !impactLocked) {
    violations.push("CAST_BURST_IMPACT_NOT_LOCKED");
  }

  return {
    ok: violations.length === 0,
    ringEvictionOccurred,
    missingFromRingOnly,
    missingFromCumulative,
    interruptedCasts,
    telegraphRearmedCount,
    impactLocked,
    violations,
  };
}

/**
 * Audit victim-tier voice-stealing telemetry under saturated multi-actor combat
 * (codified from MOBA-Like R648: aggregate stolenVoices alone hides whether critical
 * player skill cues were evicted; splitting into stolenCriticalVoices /
 * stolenNonCriticalVoices / stolenSemantics proves stolenCriticalVoices === 0
 * holds under live 5v5 load).
 *
 * @param {{
 *   stolenVoices?: number,
 *   stolenCriticalVoices?: number,
 *   stolenNonCriticalVoices?: number,
 *   stolenSemantics?: string[],
 * } | null} telemetry
 * @param {{
 *   maxCriticalStolen?: number,
 *   criticalSemantics?: string[],
 * }} [opts]
 */
export function auditVoiceStealingTierTelemetry(telemetry, opts = {}) {
  const maxCriticalStolen = Math.max(0, Number(opts.maxCriticalStolen ?? 0));
  const criticalSet = new Set(
    (Array.isArray(opts.criticalSemantics) && opts.criticalSemantics.length > 0
      ? opts.criticalSemantics
      : ["skill-q", "skill-w", "skill-e", "skill-r", "player-hit", "cast-burst"]
    ).map((s) => String(s).toLowerCase())
  );
  const violations = [];

  if (!telemetry || typeof telemetry !== "object") {
    return {
      ok: false,
      stolenVoices: null,
      stolenCriticalVoices: null,
      stolenNonCriticalVoices: null,
      evictedCriticalSemantics: [],
      violations: ["MISSING_VOICE_STEALING_TIER_TELEMETRY"],
    };
  }

  const hasSplit =
    telemetry.stolenCriticalVoices !== undefined &&
    telemetry.stolenCriticalVoices !== null &&
    telemetry.stolenNonCriticalVoices !== undefined &&
    telemetry.stolenNonCriticalVoices !== null &&
    Number.isFinite(Number(telemetry.stolenCriticalVoices)) &&
    Number.isFinite(Number(telemetry.stolenNonCriticalVoices));

  if (!hasSplit) {
    return {
      ok: false,
      stolenVoices: Number.isFinite(Number(telemetry.stolenVoices)) ? Number(telemetry.stolenVoices) : null,
      stolenCriticalVoices: null,
      stolenNonCriticalVoices: null,
      evictedCriticalSemantics: [],
      violations: ["MISSING_VICTIM_TIER_SPLIT"],
    };
  }

  const stolenCriticalVoices = Number(telemetry.stolenCriticalVoices);
  const stolenNonCriticalVoices = Number(telemetry.stolenNonCriticalVoices);
  const stolenVoices =
    telemetry.stolenVoices === undefined || telemetry.stolenVoices === null
      ? stolenCriticalVoices + stolenNonCriticalVoices
      : Number(telemetry.stolenVoices);

  if (stolenCriticalVoices < 0 || stolenNonCriticalVoices < 0) {
    violations.push("NEGATIVE_STOLEN_VOICE_COUNT");
  }
  if (stolenCriticalVoices > maxCriticalStolen) {
    violations.push(`CRITICAL_VOICES_STOLEN(${stolenCriticalVoices}>${maxCriticalStolen})`);
  }
  if (Number.isFinite(stolenVoices) && stolenCriticalVoices + stolenNonCriticalVoices !== stolenVoices) {
    violations.push(
      `STOLEN_VOICE_TIER_SUM_MISMATCH(${stolenCriticalVoices}+${stolenNonCriticalVoices}!=${stolenVoices})`
    );
  }

  const stolenSemantics = Array.isArray(telemetry.stolenSemantics)
    ? telemetry.stolenSemantics.map((s) => String(s))
    : [];
  const evictedCriticalSemantics = stolenSemantics.filter((s) => criticalSet.has(s.toLowerCase()));
  if (evictedCriticalSemantics.length > 0) {
    violations.push(`CRITICAL_SEMANTIC_EVICTED(${evictedCriticalSemantics.join(",")})`);
  }

  return {
    ok: violations.length === 0,
    stolenVoices,
    stolenCriticalVoices,
    stolenNonCriticalVoices,
    evictedCriticalSemantics,
    violations,
  };
}

/**
 * Audit in-page rAF cast-resolution polling before combo follow-up inputs and
 * non-aborting multi-scenario GPU workflow capture (codified from MOBA-Like R654->R656:
 * a fixed 140ms wait < veyra.e 150ms castTime cancelled castId=16 before resolution,
 * causing playerHit=false and 164t fallback; polling in-page rAF until
 * castSlot !== primarySlot && (cooldown > 0 || hasOwnedZone) within [minWaitMs, capWaitMs]
 * restored dual 5/5 PASS, and stopOnError=false prevents an earlier scenario fail from
 * dropping downstream telemetry).
 *
 * @param {{
 *   primarySlot?: string,
 *   castTimeMs?: number,
 *   waitMode?: 'raf_poll' | 'fixed_timeout',
 *   fixedWaitMs?: number,
 *   resolvedWaitMs?: number,
 *   castSlotAtFollowup?: string | null,
 *   cooldownAfterPrimary?: number,
 *   hasOwnedZone?: boolean,
 *   castInterrupted?: boolean,
 *   multiScenarioStopOnError?: boolean,
 * } | null} telemetry
 * @param {{
 *   minPollMs?: number,
 *   maxPollCapMs?: number,
 *   requireMultiScenarioContinue?: boolean,
 * }} [opts]
 */
export function auditCastResolutionBeforeComboFollowup(telemetry, opts = {}) {
  const minPollMs = Math.max(0, Number(opts.minPollMs ?? 60));
  const maxPollCapMs = Math.max(minPollMs, Number(opts.maxPollCapMs ?? 420));
  const requireContinue = opts.requireMultiScenarioContinue !== false;
  const violations = [];

  if (!telemetry || typeof telemetry !== "object") {
    return {
      ok: false,
      waitMode: null,
      castResolvedBeforeFollowup: false,
      violations: ["MISSING_CAST_RESOLUTION_TELEMETRY"],
    };
  }

  const primarySlot = String(telemetry.primarySlot ?? "E").toUpperCase();
  const castTimeMs = Number(telemetry.castTimeMs ?? 150);
  const waitMode = String(telemetry.waitMode ?? "");
  const castSlotAtFollowup =
    telemetry.castSlotAtFollowup === null || telemetry.castSlotAtFollowup === undefined
      ? null
      : String(telemetry.castSlotAtFollowup).toUpperCase();
  const cooldownAfterPrimary = Number(telemetry.cooldownAfterPrimary ?? 0);
  const hasOwnedZone = telemetry.hasOwnedZone === true;
  const castInterrupted = telemetry.castInterrupted === true;

  if (waitMode !== "raf_poll") {
    violations.push(`NON_RAF_COMBO_WAIT_MODE(${waitMode || "unset"})`);
    const fixedWaitMs = Number(telemetry.fixedWaitMs ?? 0);
    if (Number.isFinite(castTimeMs) && Number.isFinite(fixedWaitMs) && fixedWaitMs < castTimeMs) {
      violations.push(`FIXED_WAIT_SHORTER_THAN_CAST_TIME(${fixedWaitMs}ms<${castTimeMs}ms)`);
    }
  } else {
    const resolvedWaitMs = Number(telemetry.resolvedWaitMs);
    if (!Number.isFinite(resolvedWaitMs) || resolvedWaitMs < minPollMs || resolvedWaitMs > maxPollCapMs) {
      violations.push(`RAF_POLL_WAIT_OUT_OF_BOUNDS(${resolvedWaitMs}ms not in [${minPollMs},${maxPollCapMs}])`);
    }
  }

  const slotCleared = castSlotAtFollowup !== primarySlot;
  const effectCommitted = (Number.isFinite(cooldownAfterPrimary) && cooldownAfterPrimary > 0) || hasOwnedZone;
  const castResolvedBeforeFollowup = slotCleared && effectCommitted && !castInterrupted;

  if (castInterrupted) {
    violations.push(`PRIMARY_CAST_INTERRUPTED_BY_FOLLOWUP(${primarySlot})`);
  }
  if (!slotCleared) {
    violations.push(`CAST_SLOT_STILL_ACTIVE_AT_FOLLOWUP(${primarySlot})`);
  }
  if (!effectCommitted) {
    violations.push(`PRIMARY_CAST_NOT_RESOLVED_NO_CD_OR_ZONE(${primarySlot})`);
  }
  if (requireContinue && telemetry.multiScenarioStopOnError === true) {
    violations.push("MULTI_SCENARIO_GPU_WORKFLOW_STOP_ON_ERROR_TRUE");
  }

  return {
    ok: violations.length === 0,
    waitMode: waitMode || null,
    castResolvedBeforeFollowup,
    violations,
  };
}

/**
 * Guard against silent fast-round audit-coverage shrink (codifying FPS-LIke R625 slow-architect:
 * fast rounds silently shrank from 6-shot/96-cell + gpu_smoke + dynamic_3c_audit to 3-shot/48-cell
 * and logged crouch3pProbe=null due to nested report JSON).
 *
 * @param {{
 *   shotCount?: number,
 *   gridCellCount?: number,
 *   executedChecks?: string[],
 *   probes?: Record<string, any>,
 * }} currentReport
 * @param {{
 *   minShots?: number,
 *   minGridCells?: number,
 *   requiredChecks?: string[],
 *   requiredNonNullProbes?: string[],
 * }} baselineManifest
 */
export function auditCoverageRegressionGuard(currentReport, baselineManifest) {
  const violations = [];
  if (!currentReport || typeof currentReport !== "object") {
    return { ok: false, violations: ["MISSING_CURRENT_AUDIT_REPORT"] };
  }
  if (!baselineManifest || typeof baselineManifest !== "object") {
    return { ok: false, violations: ["MISSING_BASELINE_COVERAGE_MANIFEST"] };
  }

  const minShots = Math.max(0, Number(baselineManifest.minShots ?? 0));
  const curShots = Number(currentReport.shotCount);
  if (minShots > 0 && (!Number.isFinite(curShots) || curShots < minShots)) {
    violations.push(`AUDIT_SHOT_COVERAGE_SHRUNK:${Number.isFinite(curShots) ? curShots : "missing"}<${minShots}`);
  }

  const minGridCells = Math.max(0, Number(baselineManifest.minGridCells ?? 0));
  const curGridCells = Number(currentReport.gridCellCount);
  if (minGridCells > 0 && (!Number.isFinite(curGridCells) || curGridCells < minGridCells)) {
    violations.push(
      `AUDIT_GRID_CELL_COVERAGE_SHRUNK:${Number.isFinite(curGridCells) ? curGridCells : "missing"}<${minGridCells}`
    );
  }

  const executed = new Set(
    Array.isArray(currentReport.executedChecks) ? currentReport.executedChecks.map((c) => String(c)) : []
  );
  const reqChecks = Array.isArray(baselineManifest.requiredChecks) ? baselineManifest.requiredChecks : [];
  for (const chk of reqChecks) {
    const key = String(chk);
    if (!executed.has(key)) {
      violations.push(`AUDIT_REQUIRED_CHECK_DROPPED:${key}`);
    }
  }

  const probes = currentReport.probes && typeof currentReport.probes === "object" ? currentReport.probes : {};
  const reqProbes = Array.isArray(baselineManifest.requiredNonNullProbes)
    ? baselineManifest.requiredNonNullProbes
    : [];
  for (const probeKey of reqProbes) {
    const k = String(probeKey);
    if (probes[k] === null || probes[k] === undefined) {
      violations.push(`AUDIT_REQUIRED_PROBE_NULL:${k}`);
    }
  }

  return {
    ok: violations.length === 0,
    shotCount: Number.isFinite(curShots) ? curShots : null,
    gridCellCount: Number.isFinite(curGridCells) ? curGridCells : null,
    violations,
  };
}

/**
 * R738 (absorbs MOBA-Like R665 --look silent-fallback fix):
 * Rejects unknown/aliased CLI preset values (e.g. `--look clarity` instead of `clarity-v2`)
 * and flags runtime silent fallback when `observedRuntimeValue !== requestedValue`.
 */
export function auditCliPresetAllowlistGuard(requestedFlags, presetSchemas) {
  const violations = [];
  if (!requestedFlags || typeof requestedFlags !== "object") {
    violations.push("MISSING_REQUESTED_FLAGS");
  }
  if (!presetSchemas || typeof presetSchemas !== "object" || Object.keys(presetSchemas).length === 0) {
    violations.push("MISSING_PRESET_SCHEMAS");
  }
  if (violations.length > 0) {
    return { ok: false, checkedFlags: 0, violations };
  }
  let checkedFlags = 0;
  for (const [flagName, schema] of Object.entries(presetSchemas)) {
    checkedFlags += 1;
    const allowed = Array.isArray(schema?.allowed) ? schema.allowed.map(String) : [];
    const required = Boolean(schema?.required);
    const rawVal = requestedFlags[flagName];
    const hasVal = rawVal !== undefined && rawVal !== null && String(rawVal).trim() !== "";
    if (!hasVal) {
      if (required) violations.push(`PRESET_FLAG_MISSING:${flagName}`);
      continue;
    }
    const valStr = String(rawVal).trim();
    if (allowed.length > 0 && !allowed.includes(valStr)) {
      violations.push(`PRESET_FLAG_INVALID_VALUE:${flagName}:${valStr}`);
    }
    if (schema?.observedRuntimeValue !== undefined && schema.observedRuntimeValue !== null) {
      const obsStr = String(schema.observedRuntimeValue).trim();
      if (obsStr !== valStr) {
        violations.push(`PRESET_SILENT_FALLBACK_DETECTED:${flagName}:requested=${valStr}:observed=${obsStr}`);
      }
    }
  }
  return { ok: violations.length === 0, checkedFlags, violations };
}

export function runSelfTest() {
  const assert = (cond, msg) => {
    if (!cond) throw new Error(`SELFTEST_FAIL: ${msg}`);
  };

  const baseFps = {
    scenarioId: "fps_default",
    buildId: "fps-51455d8",
    entryPath: "/index.html",
    cameraMode: "playable_1p_3p_default",
    viewport: { width: 1280, height: 720 },
    inputSequenceHash: "sha256:abc123",
    isolatedDesktop: true,
    evidencePath: "artifacts/fps-ab/base",
    mediaRefs: ["shot_01.png", "shot_02.png"],
    motionClipRef: "clip_01.webm",
  };
  const candFps = {
    ...baseFps,
    buildId: "fps-df8eb92",
    evidencePath: "artifacts/fps-ab/cand",
  };

  // 1. Valid parity passes
  const p1 = validateABRecordingParity(baseFps, candFps);
  assert(p1.ok === true, `expected valid FPS parity, got ${p1.errors.join(",")}`);

  // 2. Racing overhead camera rejected
  const p2 = validateABRecordingParity(
    { ...baseFps, scenarioId: "racing_default", cameraMode: "chase_default" },
    { ...candFps, scenarioId: "racing_default", cameraMode: "overhead_full_island" }
  );
  assert(p2.ok === false && p2.errors.some((e) => e.includes("camera_mode_mismatch")), "must reject overhead racing");

  // 3. Same buildId & non-isolated desktop rejected
  const p3 = validateABRecordingParity(
    { ...baseFps, isolatedDesktop: false },
    { ...baseFps, isolatedDesktop: false }
  );
  assert(
    p3.ok === false &&
      p3.errors.some((e) => e.includes("identical_build_id")) &&
      p3.errors.includes("isolated_desktop_required"),
    "must reject self-comparison and non-isolated desktop"
  );

  // 4. Diorama entry rejected
  const p4 = validateABRecordingParity(
    { ...baseFps, entryPath: "/diorama-showcase.html" },
    { ...candFps, entryPath: "/diorama-showcase.html" }
  );
  assert(p4.ok === false && p4.errors.some((e) => e.includes("non_playable_entry")), "must reject diorama entry");

  // 5. Worst-frame, Batch-14 signed pitch regression, uncovered phase & 2-round plateau guard
  const diag = extractPlayableDiagnostics(
    {
      scenarioId: "fps_default",
      buildId: "fps-bad-b14",
      coveredPhases: ["locomotion", "pitch_up_down"],
      frames: [
        { index: 0, frameMs: 14.2, drawCalls: 42, signedResponseOk: true },
        { index: 12, frameMs: 38.7, drawCalls: 118, signedResponseOk: false, defect: "inverted_3p_pitch" },
      ],
      preservedStrengthRegressions: ["1p_chest_mesh_clipping"],
    },
    { baselineInteractionErrorCount: 0, consecutiveNoGainRounds: 2 }
  );
  assert(diag.worstFrame?.index === 12 && diag.worstFrame?.frameMs === 38.7, "worst frame mismatch");
  assert(diag.holdAndRetry === true && diag.regressed === true, "regression must trigger holdAndRetry");
  assert(diag.reauditAssetAndInteractionDesign === true, "2-round plateau must trigger reaudit");
  assert(diag.uncoveredItems.includes("missing_phase:fire_reload_interrupt_recover"), "missing phase not flagged");

  // 6. Shuffled blind packet strips leaky labels & rejects rubber-stamp review
  const pkt = createShuffledBlindPacket(baseFps, candFps, "round-458-seed");
  const serialized = JSON.stringify(pkt.reviewerPayload);
  assert(!serialized.includes("fps-51455d8") && !serialized.includes("fps-df8eb92"), "build IDs leaked to reviewer");

  const badReview = verifyBlindReviewAttestation(pkt, {
    winner: "A",
    sampleAObservation: "looks good",
    sampleBObservation: "looks good",
    concreteDiff: "A better",
    sawOriginalMedia: true,
    sawContinuousMotion: false,
  });
  assert(badReview.ok === false, "rubber-stamp review must be rejected");

  // 7. Valid review unblinds accurately
  const candSlot = pkt.sealedKey.A === "candidate" ? "A" : "B";
  const goodReview = verifyBlindReviewAttestation(pkt, {
    winner: candSlot,
    sampleAObservation: "Sample A shows clear operator silhouette against muted mid-value courtyard wall.",
    sampleBObservation: "Sample B shows visible sky gradient banding and slight pitch lag during aim-up.",
    concreteDiff: "The winning sample eliminates sky banding and preserves smooth upper-body pitch response.",
    sawOriginalMedia: true,
    sawContinuousMotion: true,
  });
  assert(goodReview.ok === true && goodReview.candidateWon === true, "valid blind review must unblind to candidate");

  // 8. FPS 3P external observer 6-segment contract + cross-frame RMSE anti-freeze guard (FPS-LIke R511)
  const obsParity = validateABRecordingParity(
    { ...baseFps, scenarioId: "fps_3p_observer", cameraMode: "external_3p_observer" },
    { ...candFps, scenarioId: "fps_3p_observer", cameraMode: "external_3p_observer" }
  );
  assert(obsParity.ok === true, `expected valid fps_3p_observer parity, got ${obsParity.errors.join(",")}`);
  const frozenMotion = auditMotionFrameRmse({ framePairRmse: [0.002, 0.001, 0.05], minMotionRmse: 0.04 });
  const liveMotion = auditMotionFrameRmse({ framePairRmse: [0.08, 0.14, 0.11, 0.09, 0.12], minMotionRmse: 0.04 });
  assert(!frozenMotion.ok && liveMotion.ok && liveMotion.minRmse === 0.08, "frame RMSE guard must reject frozen frames and pass live 6-segment motion");

  // 9. High-frequency min-HP burst damage auditor (MOBA-Like R614 10ms regen-masked hit + coarse/missing rejection)
  const regenMaskedBurst = auditBurstMinHpTrace(
    [
      { tMs: 0, hp: 720 },
      { tMs: 10, hp: 720 },
      { tMs: 20, hp: 680 },
      { tMs: 30, hp: 696 },
      { tMs: 40, hp: 718 },
    ],
    { minDamageDelta: 10, maxSampleIntervalMs: 25 }
  );
  assert(
    regenMaskedBurst.ok === true &&
      regenMaskedBurst.minHp === 680 &&
      regenMaskedBurst.peakDamageDelta === 40 &&
      regenMaskedBurst.endDamageDelta === 2 &&
      regenMaskedBurst.regenMaskedEndpointHit === true &&
      regenMaskedBurst.maxGapMs === 10,
    `expected 10ms burst trace to catch regen-masked hit, got ${JSON.stringify(regenMaskedBurst)}`
  );
  const coarsePollingMiss = auditBurstMinHpTrace(
    [
      { tMs: 0, hp: 720 },
      { tMs: 250, hp: 719 },
      { tMs: 500, hp: 720 },
    ],
    { minDamageDelta: 10, maxSampleIntervalMs: 25 }
  );
  assert(
    coarsePollingMiss.ok === false &&
      coarsePollingMiss.violations.some((v) => v.startsWith("COARSE_SAMPLE_INTERVAL")) &&
      coarsePollingMiss.violations.some((v) => v.startsWith("NO_BURST_DAMAGE_DETECTED")),
    `expected coarse polling miss to fail both interval and damage gates, got ${JSON.stringify(coarsePollingMiss)}`
  );
  const missingBurst = auditBurstMinHpTrace([]);
  const badMonotonicBurst = auditBurstMinHpTrace([
    { tMs: 10, hp: 720 },
    { tMs: 5, hp: 680 },
    { tMs: 20, hp: NaN },
  ]);
  assert(
    missingBurst.ok === false &&
      missingBurst.violations.includes("MISSING_HP_SAMPLES") &&
      badMonotonicBurst.ok === false &&
      badMonotonicBurst.violations.includes("INVALID_HP_SAMPLE_AT_1") &&
      badMonotonicBurst.violations.includes("INVALID_HP_SAMPLE_AT_2"),
    "burst HP auditor must reject empty, non-monotonic, and NaN traces"
  );

  // 10. First-frame async GLB settle auditor (FPS-LIke R599: catches draws 40 vs 18 fallback race)
  const settledCapture = auditAsyncGlbSettleBeforeCapture(
    {
      glbReady: true,
      pendingGlbLoads: 0,
      proceduralFallbackActive: false,
      firstFrameDrawCalls: 18,
      settledFramesAfterSwap: 3,
    },
    { expectedDrawCallMax: 24, minSettledFrames: 2 }
  );
  assert(
    settledCapture.ok === true && settledCapture.violations.length === 0 && settledCapture.firstFrameDrawCalls === 18,
    `expected settled GLB capture to pass, got ${JSON.stringify(settledCapture)}`
  );
  const raceFallbackCapture = auditAsyncGlbSettleBeforeCapture(
    {
      glbReady: false,
      pendingGlbLoads: 1,
      proceduralFallbackActive: true,
      firstFrameDrawCalls: 40,
      settledFramesAfterSwap: 0,
    },
    { expectedDrawCallMax: 24, minSettledFrames: 2 }
  );
  assert(
    raceFallbackCapture.ok === false &&
      raceFallbackCapture.violations.includes("ASYNC_GLB_NOT_SETTLED") &&
      raceFallbackCapture.violations.includes("PROCEDURAL_FALLBACK_ACTIVE_AT_CAPTURE") &&
      raceFallbackCapture.violations.some((v) => v.startsWith("PENDING_ASYNC_GLB_LOADS")) &&
      raceFallbackCapture.violations.some((v) => v.startsWith("FIRST_FRAME_DRAW_CALL_FALLBACK_SPIKE")) &&
      raceFallbackCapture.violations.some((v) => v.startsWith("INSUFFICIENT_POST_SWAP_SETTLE_FRAMES")),
    `expected race fallback capture to flag all 5 violations, got ${JSON.stringify(raceFallbackCapture)}`
  );
  const missingCapture = auditAsyncGlbSettleBeforeCapture(null);
  assert(
    missingCapture.ok === false && missingCapture.violations.includes("MISSING_CAPTURE_TELEMETRY"),
    "async GLB settle auditor must reject missing telemetry"
  );

  // 11. Player-attributed combat impact auditor (MOBA-Like R620: rejects AI team-HP false positive)
  const validPlayerHit = auditPlayerAttributedCombatImpact(
    { playerCastCount: 2, heroDamagedByPlayerCount: 2, teamEnemyHpDrop: 340, engageDistanceM: 7.8 },
    { minPlayerHits: 1, maxEngageDistanceM: 9.2 }
  );
  assert(
    validPlayerHit.ok === true && validPlayerHit.maskedByAiTeamDamage === false,
    `expected player-attributed combat impact to pass, got ${JSON.stringify(validPlayerHit)}`
  );
  const whiffMaskedByTeam = auditPlayerAttributedCombatImpact(
    { playerCastCount: 1, heroDamagedByPlayerCount: 0, teamEnemyHpDrop: 310, engageDistanceM: 19.73 },
    { minPlayerHits: 1, maxEngageDistanceM: 9.2 }
  );
  assert(
    whiffMaskedByTeam.ok === false &&
      whiffMaskedByTeam.maskedByAiTeamDamage === true &&
      whiffMaskedByTeam.violations.some((v) => v.startsWith("TEAM_HP_DROP_MASKED_PLAYER_WHIFF")) &&
      whiffMaskedByTeam.violations.some((v) => v.startsWith("PLAYER_ATTRIBUTED_HITS_BELOW_MIN")) &&
      whiffMaskedByTeam.violations.some((v) => v.startsWith("ENGAGE_DISTANCE_OUT_OF_RANGE")),
    `expected whiffed player cast masked by team damage to fail, got ${JSON.stringify(whiffMaskedByTeam)}`
  );
  const missingCombat = auditPlayerAttributedCombatImpact(null);
  assert(
    missingCombat.ok === false && missingCombat.violations.includes("MISSING_COMBAT_TELEMETRY"),
    "player-attributed combat auditor must reject missing telemetry"
  );

  // 12. Survival disengage-before-PNG-I/O auditor (MOBA-Like R618-R619 capture race)
  const safeDisengage = auditDisengageBeforeCapture(
    {
      playerHpAtDanger: 380,
      disengageTriggeredAtMs: 1200,
      pngCaptureStartedAtMs: 1450,
      playerAliveAfterCapture: true,
      retreatDistanceM: 8.4,
    },
    { lowHpThreshold: 480, minRetreatDistanceM: 5.0 }
  );
  assert(
    safeDisengage.ok === true && safeDisengage.disengageBeforePng === true,
    `expected disengage-before-PNG to pass, got ${JSON.stringify(safeDisengage)}`
  );
  const diedDuringPngIo = auditDisengageBeforeCapture(
    {
      playerHpAtDanger: 350,
      disengageTriggeredAtMs: 1900,
      pngCaptureStartedAtMs: 1450,
      playerAliveAfterCapture: false,
      retreatDistanceM: 0,
    },
    { lowHpThreshold: 480, minRetreatDistanceM: 5.0 }
  );
  assert(
    diedDuringPngIo.ok === false &&
      diedDuringPngIo.violations.includes("PLAYER_DIED_DURING_CAPTURE_WINDOW") &&
      diedDuringPngIo.violations.some((v) => v.startsWith("PNG_IO_BLOCKED_BEFORE_DISENGAGE")) &&
      diedDuringPngIo.violations.some((v) => v.startsWith("INSUFFICIENT_RETREAT_DISTANCE")),
    `expected blocked PNG I/O before disengage to fail, got ${JSON.stringify(diedDuringPngIo)}`
  );
  const missingTimeline = auditDisengageBeforeCapture(null);
  assert(
    missingTimeline.ok === false && missingTimeline.violations.includes("MISSING_CAPTURE_TIMELINE"),
    "disengage-before-capture auditor must reject missing timeline"
  );

  // 13. Event-locked cast-burst capture span auditor (MOBA-Like R624 PNG-I/O skew guard)
  const lockedBurst = auditEventLockedBurstCaptureSpan(
    [{ label: "07a", tick: 760 }, { label: "07b", tick: 774 }, { label: "07c", tick: 792 }],
    { maxTickSpan: 45, eventStartTick: 760, eventEndTick: 795, minFramesInWindow: 2 }
  );
  assert(
    lockedBurst.ok === true && lockedBurst.tickSpan === 32 && lockedBurst.framesInEventWindow === 3,
    `expected event-locked burst to pass, got ${JSON.stringify(lockedBurst)}`
  );
  const ioStretchedBurst = auditEventLockedBurstCaptureSpan(
    [{ label: "07a", tick: 757 }, { label: "07b", tick: 921 }, { label: "07c", tick: 1086 }],
    { maxTickSpan: 45, eventStartTick: 760, eventEndTick: 795, minFramesInWindow: 2 }
  );
  assert(
    ioStretchedBurst.ok === false &&
      ioStretchedBurst.tickSpan === 329 &&
      ioStretchedBurst.framesInEventWindow === 0 &&
      ioStretchedBurst.violations.some((v) => v.startsWith("BURST_CAPTURE_TICK_SPAN_EXCEEDED")) &&
      ioStretchedBurst.violations.some((v) => v.startsWith("BURST_MISSED_EVENT_WINDOW")),
    `expected PNG-I/O stretched burst to fail, got ${JSON.stringify(ioStretchedBurst)}`
  );
  const missingBurstFrames = auditEventLockedBurstCaptureSpan([]);
  assert(
    missingBurstFrames.ok === false && missingBurstFrames.violations.includes("MISSING_BURST_CAPTURE_FRAMES"),
    "event-locked burst auditor must reject missing frames"
  );

  // 14. Unconditional post-burst disengage guard (codifying MOBA-Like R629 early-HP bypass root cause)
  const bypassedHighHp = auditDisengageBeforeCapture(
    {
      playerHpAtDanger: 640,
      disengageTriggeredAtMs: null,
      pngCaptureStartedAtMs: 1450,
      playerAliveAfterCapture: false,
      retreatDistanceM: 0,
    },
    { lowHpThreshold: 580, minRetreatDistanceM: 5.0, requireUnconditionalPostBurstDisengage: true }
  );
  assert(
    bypassedHighHp.ok === false &&
      bypassedHighHp.lowHpRisk === false &&
      bypassedHighHp.unconditionalDisengageBypassed === true &&
      bypassedHighHp.violations.some((v) => v.startsWith("UNCONDITIONAL_POST_BURST_DISENGAGE_BYPASSED")),
    `expected early-HP disengage bypass to fail, got ${JSON.stringify(bypassedHighHp)}`
  );
  const unconditionalSafe = auditDisengageBeforeCapture(
    {
      playerHpAtDanger: 640,
      disengageTriggeredAtMs: 1200,
      pngCaptureStartedAtMs: 1450,
      playerAliveAfterCapture: true,
      retreatDistanceM: 8.8,
    },
    { lowHpThreshold: 580, minRetreatDistanceM: 5.0, requireUnconditionalPostBurstDisengage: true }
  );
  assert(
    unconditionalSafe.ok === true && unconditionalSafe.unconditionalDisengageBypassed === false,
    `expected unconditional post-burst disengage to pass, got ${JSON.stringify(unconditionalSafe)}`
  );

  // 15. Targeted-skill Escape-cancel guard (codifying MOBA-Like R630 w->Escape dash cancel root cause)
  const confirmedDash = auditTargetedSkillInputSequence(["w", "left_click", "right_click"]);
  assert(
    confirmedDash.ok === true && confirmedDash.targetedCastsAttempted === 1 && confirmedDash.confirmedCount === 1 && confirmedDash.cancelledByEscapeCount === 0,
    `expected confirmed targeted dash to pass, got ${JSON.stringify(confirmedDash)}`
  );
  const cancelledDash = auditTargetedSkillInputSequence(["w", "Escape", "right_click"]);
  assert(
    cancelledDash.ok === false &&
      cancelledDash.cancelledByEscapeCount === 1 &&
      cancelledDash.violations.some((v) => v.startsWith("TARGETED_SKILL_CANCELLED_BY_ESCAPE")),
    `expected w->Escape cancel to fail, got ${JSON.stringify(cancelledDash)}`
  );
  const missingInputs = auditTargetedSkillInputSequence([]);
  assert(
    missingInputs.ok === false && missingInputs.violations.includes("MISSING_INPUT_SEQUENCE"),
    "targeted-skill input auditor must reject empty input sequence"
  );

  // 16. 3P locomotion & pose telemetry auditor (codifying FPS-LIke R606 actorPoseTelemetry & zero-bot-crouch catch)
  const valid3pPose = auditThirdPersonLocomotionTelemetry(
    [
      { role: "bot", isSculptedGlb: true, strideBlend: 0.8227, upperYawLagRad: 0.4925, pivotStep: 0.1, decel: 0.8179, crouchBlend: 0.65 },
      { role: "player", isSculptedGlb: true, strideBlend: 0.5, upperYawLagRad: 0.18, pivotStep: 0.08, decel: 0.4, crouchBlend: 1.0 },
    ],
    { requireBotCrouchCoverage: true }
  );
  assert(
    valid3pPose.ok === true && valid3pPose.sculptedGlbRatio === 1 && valid3pPose.botCrouchSamples === 1,
    `expected valid 3P locomotion telemetry to pass, got ${JSON.stringify(valid3pPose)}`
  );
  const zeroBotCrouch = auditThirdPersonLocomotionTelemetry(
    [
      { role: "bot", isSculptedGlb: true, strideBlend: 0.8227, upperYawLagRad: 0.4925, pivotStep: 0.1, decel: 0.8179, crouchBlend: 0 },
      { role: "player", isSculptedGlb: true, strideBlend: 0.6, upperYawLagRad: 0.2, pivotStep: 0.15, decel: 0.5, crouchBlend: 1.0 },
    ],
    { requireBotCrouchCoverage: true }
  );
  assert(
    zeroBotCrouch.ok === false &&
      zeroBotCrouch.botCrouchSamples === 0 &&
      zeroBotCrouch.playerCrouchSamples === 1 &&
      zeroBotCrouch.violations.some((v) => v.startsWith("BOT_CROUCH_COVERAGE_ZERO")),
    `expected zero bot crouch coverage to fail when required, got ${JSON.stringify(zeroBotCrouch)}`
  );
  const frozenFallback = auditThirdPersonLocomotionTelemetry([
    { role: "bot", isSculptedGlb: false, strideBlend: 0, upperYawLagRad: 0, pivotStep: 0, decel: 0, crouchBlend: 0 },
  ]);
  assert(
    frozenFallback.ok === false &&
      frozenFallback.violations.some((v) => v.startsWith("SCULPTED_GLB_RATIO_BELOW_MIN")) &&
      frozenFallback.violations.some((v) => v.startsWith("FROZEN_STRIDE_BLEND")) &&
      frozenFallback.violations.some((v) => v.startsWith("ZERO_PIVOT_STEP")),
    `expected frozen non-GLB fallback to fail, got ${JSON.stringify(frozenFallback)}`
  );
  const missing3pPose = auditThirdPersonLocomotionTelemetry([]);
  assert(
    missing3pPose.ok === false && missing3pPose.violations.includes("MISSING_3P_POSE_TELEMETRY"),
    "3P locomotion telemetry auditor must reject empty samples"
  );

  // 17. Sim-state-gated burst sequence auditor (codifying MOBA-Like R634->R636 wall-clock waitForTimeout & pre-retreat PNG flake root cause)
  const validSimGated = auditSimStateGatedBurstSequence([
    { type: "advance", simTick: 100, playerHp: 720, inEnemyHazard: false },
    { type: "cast", skill: "W", simTick: 112, playerHp: 640, inEnemyHazard: true },
    { type: "wait_sim_state", stateGate: "castStarted:W", simTick: 115, playerHp: 580, inEnemyHazard: true },
    { type: "retreat", simTick: 118, playerHp: 390, inEnemyHazard: false },
    { type: "png_capture", simTick: 122, playerHp: 189, inEnemyHazard: false },
  ]);
  assert(
    validSimGated.ok === true &&
      validSimGated.wallClockSleepCount === 0 &&
      validSimGated.minPlayerHp === 189 &&
      validSimGated.retreatBeforeHazardPngOk === true,
    `expected sim-state-gated burst with pre-PNG retreat to pass, got ${JSON.stringify(validSimGated)}`
  );
  const r634FlakyWallClock = auditSimStateGatedBurstSequence([
    { type: "advance", simTick: 100, playerHp: 720, inEnemyHazard: true },
    { type: "cast", skill: "W", simTick: 112, playerHp: 520, inEnemyHazard: true },
    { type: "wait_wall_clock", durationMs: 240, simTick: 126, playerHp: 210, inEnemyHazard: true },
    { type: "png_capture", simTick: 140, playerHp: 0, inEnemyHazard: true },
  ]);
  assert(
    r634FlakyWallClock.ok === false &&
      r634FlakyWallClock.violations.some((v) => v.startsWith("WALL_CLOCK_SLEEP_IN_COMBAT")) &&
      r634FlakyWallClock.violations.some((v) => v.startsWith("CAST_MISSING_SIM_STATE_GATE")) &&
      r634FlakyWallClock.violations.some((v) => v.startsWith("BLOCKING_PNG_CAPTURE_BEFORE_RETREAT")) &&
      r634FlakyWallClock.violations.includes("PLAYER_DIED_DURING_BURST_SEQUENCE"),
    `expected R634-style wall-clock + pre-retreat PNG sequence to fail, got ${JSON.stringify(r634FlakyWallClock)}`
  );
  const missingBurstSeq = auditSimStateGatedBurstSequence([]);
  assert(
    missingBurstSeq.ok === false && missingBurstSeq.violations.includes("MISSING_BURST_SEQUENCE_STEPS"),
    "sim-state-gated burst sequence auditor must reject empty steps"
  );

  // 18. Cross-lane 3P silhouette separation auditor (codifying FPS-LIke R610 IoU & seamMeanGrad gate)
  const cleanSil = auditCrossLaneSilhouetteSeparation([
    { pairId: "amber4_amber1", sameFaction: true, iou: 0.3922, seamMeanGrad: 16.23 },
    { pairId: "amber_blue", sameFaction: false, iou: 0.24, seamMeanGrad: 27.13 },
  ]);
  assert(
    cleanSil.ok === true && cleanSil.overlappingPairCount === 2 && cleanSil.minOverlapSeamGrad === 16.23,
    `expected legible overlapping silhouettes to pass, got ${JSON.stringify(cleanSil)}`
  );
  const muddySil = auditCrossLaneSilhouetteSeparation([
    { pairId: "amber4_amber1", sameFaction: true, iou: 0.42, seamMeanGrad: 7.4 },
    { pairId: "amber_blue", sameFaction: false, iou: 0.31, seamMeanGrad: 13.2 },
  ]);
  assert(
    muddySil.ok === false &&
      muddySil.violations.length === 2 &&
      muddySil.violations.every((v) => v.startsWith("SILHOUETTE_SEAM_MUDDY")),
    `expected muddy overlapping silhouettes to fail, got ${JSON.stringify(muddySil)}`
  );
  const missingSil = auditCrossLaneSilhouetteSeparation([]);
  assert(
    missingSil.ok === false && missingSil.violations.includes("MISSING_SILHOUETTE_PAIRS"),
    "silhouette separation auditor must reject empty pairs"
  );

  // 19. Post-CC pre-retreat offensive cast guard (codifying MOBA-Like R638-R640 1v1 fix)
  const goodDuel = auditOffensiveCastBeforeEarlyRetreat([
    { tMs: 200, kind: "cc_end", hp: 260 },
    { tMs: 260, kind: "cast", skill: "E", hp: 245 },
    { tMs: 520, kind: "cast", skill: "W", hp: 195 },
  ]);
  assert(
    goodDuel.ok === true &&
      goodDuel.offensiveCastCount === 1 &&
      goodDuel.retreatCount === 1 &&
      goodDuel.earlyRetreatCount === 0,
    `expected offensive cast before retreat to pass, got ${JSON.stringify(goodDuel)}`
  );
  const emergencyRetreat = auditOffensiveCastBeforeEarlyRetreat([
    { tMs: 300, kind: "cast", skill: "W", hp: 135 },
  ]);
  assert(
    emergencyRetreat.ok === true && emergencyRetreat.earlyRetreatCount === 0,
    `expected critical-HP emergency retreat to pass, got ${JSON.stringify(emergencyRetreat)}`
  );
  const earlyRetreat = auditOffensiveCastBeforeEarlyRetreat([
    { tMs: 200, kind: "cc_end", hp: 260 },
    { tMs: 240, kind: "cast", skill: "W", hp: 255 },
  ]);
  assert(
    earlyRetreat.ok === false &&
      earlyRetreat.earlyRetreatCount === 1 &&
      earlyRetreat.violations.some((v) => v.startsWith("PREMATURE_RETREAT_BEFORE_OFFENSIVE_CAST")),
    `expected early retreat above HP floor with 0 offensive casts to fail, got ${JSON.stringify(earlyRetreat)}`
  );
  const missingDuel = auditOffensiveCastBeforeEarlyRetreat([]);
  assert(
    missingDuel.ok === false && missingDuel.violations.includes("MISSING_COMBAT_SEQUENCE_EVENTS"),
    "offensive-cast-before-retreat auditor must reject empty events"
  );

  // 20. Cumulative audio semantics across ring-buffer eviction + interrupted-cast telegraph re-arm (MOBA-Like R645; AGENTS.md:55)
  const validRearm = auditCumulativeSemanticsAndCastRearm({
    ringBufferCapacity: 64,
    totalDecisionsRecorded: 112,
    ringBufferSemantics: ["skill-q", "skill-w", "stone", "water"],
    scheduledSemanticsAll: ["skill-q", "skill-w", "skill-e", "skill-r", "stone", "water"],
    interruptedCasts: 1,
    telegraphRearmedCount: 1,
    impactLocked: true,
  });
  assert(
    validRearm.ok === true &&
      validRearm.ringEvictionOccurred === true &&
      validRearm.missingFromRingOnly.length === 2 &&
      validRearm.missingFromCumulative.length === 0 &&
      validRearm.impactLocked === true,
    `expected cumulative semantics + re-armed interrupted cast to pass, got ${JSON.stringify(validRearm)}`
  );
  const droppedAndUnarmed = auditCumulativeSemanticsAndCastRearm({
    ringBufferCapacity: 64,
    totalDecisionsRecorded: 96,
    ringBufferSemantics: ["skill-q", "stone"],
    scheduledSemanticsAll: ["skill-q", "skill-w", "stone", "water"],
    interruptedCasts: 2,
    telegraphRearmedCount: 0,
    impactLocked: false,
  });
  assert(
    droppedAndUnarmed.ok === false &&
      droppedAndUnarmed.violations.some((v) => v.startsWith("CUMULATIVE_SEMANTICS_MISSING")) &&
      droppedAndUnarmed.violations.some((v) => v.startsWith("INTERRUPTED_CAST_NOT_REARMED")) &&
      droppedAndUnarmed.violations.includes("CAST_BURST_IMPACT_NOT_LOCKED"),
    `expected evicted semantics + unarmed interrupted cast to fail all 3 gates, got ${JSON.stringify(droppedAndUnarmed)}`
  );
  const missingSem = auditCumulativeSemanticsAndCastRearm(null);
  assert(
    missingSem.ok === false && missingSem.violations.includes("MISSING_SEMANTIC_AND_CAST_REARM_TELEMETRY"),
    "cumulative semantics & cast re-arm auditor must reject null telemetry"
  );

  // 21. Victim-tier voice-stealing telemetry auditor (MOBA-Like R648; AGENTS.md:55)
  const cleanSteal = auditVoiceStealingTierTelemetry({
    stolenVoices: 2,
    stolenCriticalVoices: 0,
    stolenNonCriticalVoices: 2,
    stolenSemantics: ["default", "footstep-stone"],
  });
  assert(
    cleanSteal.ok === true &&
      cleanSteal.stolenCriticalVoices === 0 &&
      cleanSteal.stolenNonCriticalVoices === 2 &&
      cleanSteal.evictedCriticalSemantics.length === 0,
    `expected non-critical-only voice stealing to pass, got ${JSON.stringify(cleanSteal)}`
  );
  const badSteal = auditVoiceStealingTierTelemetry({
    stolenVoices: 4,
    stolenCriticalVoices: 1,
    stolenNonCriticalVoices: 2,
    stolenSemantics: ["footstep-stone", "skill-r"],
  });
  assert(
    badSteal.ok === false &&
      badSteal.violations.some((v) => v.startsWith("CRITICAL_VOICES_STOLEN")) &&
      badSteal.violations.some((v) => v.startsWith("STOLEN_VOICE_TIER_SUM_MISMATCH")) &&
      badSteal.violations.some((v) => v.startsWith("CRITICAL_SEMANTIC_EVICTED")),
    `expected critical voice steal + sum mismatch + critical semantic eviction to fail, got ${JSON.stringify(badSteal)}`
  );
  const unsplitSteal = auditVoiceStealingTierTelemetry({ stolenVoices: 2 });
  assert(
    unsplitSteal.ok === false && unsplitSteal.violations.includes("MISSING_VICTIM_TIER_SPLIT"),
    "voice-stealing tier auditor must reject aggregate-only legacy telemetry"
  );
  const missingSteal = auditVoiceStealingTierTelemetry(null);
  assert(
    missingSteal.ok === false && missingSteal.violations.includes("MISSING_VOICE_STEALING_TIER_TELEMETRY"),
    "voice-stealing tier auditor must reject null telemetry"
  );

  // 22. In-page rAF cast-resolution polling before combo follow-up + stopOnError=false (MOBA-Like R654->R656; AGENTS.md:55)
  const cleanComboPoll = auditCastResolutionBeforeComboFollowup({
    primarySlot: "E",
    castTimeMs: 150,
    waitMode: "raf_poll",
    resolvedWaitMs: 168,
    castSlotAtFollowup: null,
    cooldownAfterPrimary: 7.8,
    hasOwnedZone: true,
    castInterrupted: false,
    multiScenarioStopOnError: false,
  });
  assert(
    cleanComboPoll.ok === true && cleanComboPoll.castResolvedBeforeFollowup === true,
    `expected rAF cast-resolution poll before Q/W follow-up to pass, got ${JSON.stringify(cleanComboPoll)}`
  );
  const interruptedFixedWait = auditCastResolutionBeforeComboFollowup({
    primarySlot: "E",
    castTimeMs: 150,
    waitMode: "fixed_timeout",
    fixedWaitMs: 140,
    castSlotAtFollowup: "E",
    cooldownAfterPrimary: 0,
    hasOwnedZone: false,
    castInterrupted: true,
    multiScenarioStopOnError: true,
  });
  assert(
    interruptedFixedWait.ok === false &&
      interruptedFixedWait.castResolvedBeforeFollowup === false &&
      interruptedFixedWait.violations.some((v) => v.startsWith("NON_RAF_COMBO_WAIT_MODE")) &&
      interruptedFixedWait.violations.some((v) => v.startsWith("FIXED_WAIT_SHORTER_THAN_CAST_TIME")) &&
      interruptedFixedWait.violations.some((v) => v.startsWith("PRIMARY_CAST_INTERRUPTED_BY_FOLLOWUP")) &&
      interruptedFixedWait.violations.some((v) => v.startsWith("CAST_SLOT_STILL_ACTIVE_AT_FOLLOWUP")) &&
      interruptedFixedWait.violations.some((v) => v.startsWith("PRIMARY_CAST_NOT_RESOLVED_NO_CD_OR_ZONE")) &&
      interruptedFixedWait.violations.includes("MULTI_SCENARIO_GPU_WORKFLOW_STOP_ON_ERROR_TRUE"),
    `expected 140ms fixed wait < 150ms castTime interruption to fail all 6 gates, got ${JSON.stringify(interruptedFixedWait)}`
  );
  const missingComboPoll = auditCastResolutionBeforeComboFollowup(null);
  assert(
    missingComboPoll.ok === false && missingComboPoll.violations.includes("MISSING_CAST_RESOLUTION_TELEMETRY"),
    "cast-resolution combo auditor must reject null telemetry"
  );

  // 23. Audit-coverage shrink guard (FPS-LIke R625 slow-architect; AGENTS.md:55 normal/fail/missing)
  const fullCoverageManifest = {
    minShots: 6,
    minGridCells: 96,
    requiredChecks: ["gpu_smoke", "dynamic_3c_audit", "pixel_4x4_audit"],
    requiredNonNullProbes: ["crouch3pProbe"],
  };
  const fullCoverageOk = auditCoverageRegressionGuard(
    {
      shotCount: 6,
      gridCellCount: 96,
      executedChecks: ["gpu_smoke", "dynamic_3c_audit", "pixel_4x4_audit"],
      probes: { crouch3pProbe: { ok: true, samples: 54 } },
    },
    fullCoverageManifest
  );
  assert(
    fullCoverageOk.ok === true && fullCoverageOk.violations.length === 0,
    `expected full 6-shot/96-cell coverage to pass, got ${JSON.stringify(fullCoverageOk)}`
  );
  const shrunkCoverageFail = auditCoverageRegressionGuard(
    {
      shotCount: 3,
      gridCellCount: 48,
      executedChecks: ["pixel_4x4_audit"],
      probes: { crouch3pProbe: null },
    },
    fullCoverageManifest
  );
  assert(
    shrunkCoverageFail.ok === false &&
      shrunkCoverageFail.violations.includes("AUDIT_SHOT_COVERAGE_SHRUNK:3<6") &&
      shrunkCoverageFail.violations.includes("AUDIT_GRID_CELL_COVERAGE_SHRUNK:48<96") &&
      shrunkCoverageFail.violations.includes("AUDIT_REQUIRED_CHECK_DROPPED:gpu_smoke") &&
      shrunkCoverageFail.violations.includes("AUDIT_REQUIRED_CHECK_DROPPED:dynamic_3c_audit") &&
      shrunkCoverageFail.violations.includes("AUDIT_REQUIRED_PROBE_NULL:crouch3pProbe"),
    `expected shrunk 3-shot/48-cell + null probe report to fail all 5 gates, got ${JSON.stringify(shrunkCoverageFail)}`
  );
  const missingCoverageReport = auditCoverageRegressionGuard(null, fullCoverageManifest);
  const missingCoverageManifest = auditCoverageRegressionGuard({ shotCount: 6 }, null);
  assert(
    missingCoverageReport.ok === false &&
      missingCoverageReport.violations.includes("MISSING_CURRENT_AUDIT_REPORT") &&
      missingCoverageManifest.ok === false &&
      missingCoverageManifest.violations.includes("MISSING_BASELINE_COVERAGE_MANIFEST"),
    "audit-coverage shrink guard must reject null report or null baseline manifest"
  );

  // 24. R738 (absorbs MOBA-Like R665): CLI preset allowlist & silent-fallback guard (normal / invalid alias + fallback / missing)
  const presetOk = auditCliPresetAllowlistGuard(
    { look: "clarity-v2", quality: "high" },
    {
      look: { allowed: ["baseline", "clarity-v2"], required: true, observedRuntimeValue: "clarity-v2" },
      quality: { allowed: ["baseline", "high"], required: false, observedRuntimeValue: "high" },
    }
  );
  assert(presetOk.ok === true && presetOk.checkedFlags === 2, `expected valid preset allowlist to pass, got ${JSON.stringify(presetOk)}`);
  const presetFail = auditCliPresetAllowlistGuard(
    { look: "clarity" },
    {
      look: { allowed: ["baseline", "clarity-v2"], required: true, observedRuntimeValue: "baseline" },
      quality: { allowed: ["baseline", "high"], required: true },
    }
  );
  assert(
    presetFail.ok === false &&
      presetFail.violations.includes("PRESET_FLAG_INVALID_VALUE:look:clarity") &&
      presetFail.violations.includes("PRESET_SILENT_FALLBACK_DETECTED:look:requested=clarity:observed=baseline") &&
      presetFail.violations.includes("PRESET_FLAG_MISSING:quality"),
    `expected invalid alias + silent fallback + missing required flag to fail, got ${JSON.stringify(presetFail)}`
  );
  const presetMissing = auditCliPresetAllowlistGuard(null, null);
  assert(
    presetMissing.ok === false &&
      presetMissing.violations.includes("MISSING_REQUESTED_FLAGS") &&
      presetMissing.violations.includes("MISSING_PRESET_SCHEMAS"),
    "preset allowlist guard must reject null inputs"
  );

  return { ok: true, passed: 24 };
}

const isMain =
  process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain && process.argv.includes("--selftest")) {
  const res = runSelfTest();
  console.log(JSON.stringify(res));
}
