#!/usr/bin/env node
/**
 * game_b_threejs_adapter.mjs
 *
 * Reusable Three.js r186+ runtime adapter for Game Track B.
 * Bridges game_b_core_client_kit.mjs onto real Three.js materials, shaders, and cameras:
 *   1) patchSkyMaterialAntiBanding(material) — IGN 8-bit anti-banding dither injection + cache key.
 *   2) patchTerrainCoprimeAntiTile(material, opts) — 3-tap coprime rotation anti-tiling onBeforeCompile.
 *   3) applyEyeLevelClarityToThreeMaterial(material, opts) — VALORANT eye-level luminance/sat clamp.
 *   4) applyOverShoulderCameraToThree(camera, pivot, desiredOffset, opts) — spring-arm + chest clearance.
 *   5) applyChaseCameraToThree(camera, carPos, carForward, opts) — speed FOV + lateral lag + roll.
 *
 * Offline self-test (zero external deps):
 *   node domains/game-dev/assets/tools/game_b_threejs_adapter.mjs --selftest
 *
 * Real Three.js r186+ integration test (pass path to installed three.module.js):
 *   node domains/game-dev/assets/tools/game_b_threejs_adapter.mjs --three-test --three-module <path>
 */

// Browser-safe ESM: node:path and node:url are imported lazily only inside Node CLI / integration tests.
import {
  SKY_BANDING_DITHER_GLSL,
  COPRIME_ANTI_TILE_TAPS,
  applyEyeLevelClarityMaterial,
  resolveOverShoulderCameraClip,
  computeChaseCameraDynamics,
} from "./game_b_core_client_kit.mjs";

const SKY_DITHER_MARKER = "/* GAME_B_SKY_IGN_DITHER */";
const COPRIME_MARKER = "/* GAME_B_COPRIME_3TAP */";
const EMBER_DISSOLVE_MARKER = "/* GAME_B_ZERO_DC_EMBER_DISSOLVE */";

export const COPRIME_ANTI_TILE_GLSL = `
${COPRIME_MARKER}
vec3 computeCoprimeStochasticWeights(vec2 worldXZ, float macroFreq) {
  vec2 p = worldXZ * macroFreq;
  float n0 = sin(p.x * 1.13 + cos(p.y * 0.89) * 1.45) * cos(p.y * 1.07 - sin(p.x * 0.73) * 1.35);
  float n1 = sin(p.x * 0.79 - p.y * 1.23 + 1.92) * cos(p.y * 0.83 + p.x * 1.19 - 0.87);
  float n2 = cos(p.x * 1.31 + p.y * 0.67 - 1.14) * sin(p.y * 1.29 - p.x * 0.91 + 2.31);
  vec3 rawW = pow(clamp(vec3(n0, n1, n2) * 0.5 + 0.52, vec3(0.05), vec3(1.0)), vec3(3.4));
  return rawW / max(rawW.x + rawW.y + rawW.z, 1e-4);
}
vec4 sampleCoprimeAntiTileScaled(sampler2D tex, vec2 worldXZ, float baseScaleM) {
  float c1 = 0.79863551, s1 = 0.60181502;  // +37 deg
  float c2 = 0.62932039, s2 = -0.77714596; // -51 deg
  vec2 uv0 = worldXZ / baseScaleM;
  vec2 uv1 = mat2(c1, -s1, s1, c1) * (worldXZ / (baseScaleM * 1.4299065)) + vec2(0.37, 0.71);
  vec2 uv2 = mat2(c2, -s2, s2, c2) * (worldXZ / (baseScaleM * 2.0467290)) + vec2(0.61, 0.23);
  vec3 w = computeCoprimeStochasticWeights(worldXZ, 0.62 / max(baseScaleM, 0.05));
  vec4 t0 = texture2D(tex, uv0);
  vec4 t1 = texture2D(tex, uv1);
  vec4 t2 = texture2D(tex, uv2);
  vec4 meanEst = (t0 + t1 + t2) * 0.3333333;
  vec4 blended = t0 * w.x + t1 * w.y + t2 * w.z;
  float varGain = clamp(1.0 / sqrt(max(dot(w, w), 0.34)), 1.0, 1.48);
  return clamp(meanEst + (blended - meanEst) * varGain, vec4(0.0), vec4(1.0));
}
vec4 sampleCoprimeAntiTile(sampler2D tex, vec2 worldXZ) {
  return sampleCoprimeAntiTileScaled(tex, worldXZ, 10.7);
}
vec3 sampleCoprimeNormalAntiTile(sampler2D normTex, vec2 worldXZ, float baseScaleM) {
  float c1 = 0.79863551, s1 = 0.60181502;
  float c2 = 0.62932039, s2 = -0.77714596;
  vec2 uv0 = worldXZ / baseScaleM;
  vec2 uv1 = mat2(c1, -s1, s1, c1) * (worldXZ / (baseScaleM * 1.4299065)) + vec2(0.37, 0.71);
  vec2 uv2 = mat2(c2, -s2, s2, c2) * (worldXZ / (baseScaleM * 2.0467290)) + vec2(0.61, 0.23);
  vec3 w = computeCoprimeStochasticWeights(worldXZ, 0.62 / max(baseScaleM, 0.05));
  vec2 n0 = texture2D(normTex, uv0).xy * 2.0 - 1.0;
  vec2 n1 = mat2(c1, s1, -s1, c1) * (texture2D(normTex, uv1).xy * 2.0 - 1.0);
  vec2 n2 = mat2(c2, s2, -s2, c2) * (texture2D(normTex, uv2).xy * 2.0 - 1.0);
  float varGain = clamp(1.0 / sqrt(max(dot(w, w), 0.34)), 1.0, 1.45);
  vec2 nXY = (n0 * w.x + n1 * w.y + n2 * w.z) * varGain;
  return normalize(vec3(nXY.x, nXY.y, 1.0));
}
`;

function appendCacheKey(material, suffix) {
  const prev = typeof material.customProgramCacheKey === "function"
    ? material.customProgramCacheKey.bind(material)
    : () => "";
  material.customProgramCacheKey = () => `${prev()}|${suffix}`;
}

/**
 * Injects IGN 8-bit sky anti-banding dithering into a Three.js ShaderMaterial
 * or standard material via onBeforeCompile. Idempotent and cache-key isolated.
 */
export function patchSkyMaterialAntiBanding(material) {
  if (!material) throw new Error("patchSkyMaterialAntiBanding: material is required");
  if (material.userData?.gameBSkyDitherPatched) {
    return { patched: false, alreadyPatched: true };
  }
  material.userData = material.userData || {};

  if (typeof material.fragmentShader === "string" && material.fragmentShader.length > 0) {
    if (!material.fragmentShader.includes(SKY_DITHER_MARKER)) {
      const injected = `${SKY_DITHER_MARKER}\n${SKY_BANDING_DITHER_GLSL}\n`;
      let fs = `${injected}${material.fragmentShader}`;
      if (fs.includes("#include <dithering_fragment>")) {
        fs = fs.replace(
          "#include <dithering_fragment>",
          "gl_FragColor.rgb = applySkyAntiBandingDither(gl_FragColor.rgb, gl_FragCoord.xy, 1.0);\n#include <dithering_fragment>",
        );
      } else {
        fs = fs.replace(
          /}\s*$/,
          "  gl_FragColor.rgb = applySkyAntiBandingDither(gl_FragColor.rgb, gl_FragCoord.xy, 1.0);\n}",
        );
      }
      material.fragmentShader = fs;
      material.needsUpdate = true;
    }
  } else {
    const prevCompile = material.onBeforeCompile;
    material.onBeforeCompile = (shader, renderer) => {
      if (typeof prevCompile === "function") prevCompile(shader, renderer);
      if (!shader.fragmentShader.includes(SKY_DITHER_MARKER)) {
        shader.fragmentShader = `${SKY_DITHER_MARKER}\n${SKY_BANDING_DITHER_GLSL}\n` + shader.fragmentShader;
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <dithering_fragment>",
          "gl_FragColor.rgb = applySkyAntiBandingDither(gl_FragColor.rgb, gl_FragCoord.xy, 1.0);\n#include <dithering_fragment>",
        );
      }
    };
    appendCacheKey(material, "game_b_sky_ign_dither_v1");
    material.needsUpdate = true;
  }

  material.userData.gameBSkyDitherPatched = true;
  return { patched: true, alreadyPatched: false };
}

/**
 * Injects world-space 3-tap coprime rotation anti-tiling into a Three.js MeshStandardMaterial
 * via onBeforeCompile (preserving PBR lighting & normal/roughness pipeline).
 */
export function patchTerrainCoprimeAntiTile(material, opts = {}) {
  if (!material) throw new Error("patchTerrainCoprimeAntiTile: material is required");
  const baseScaleM = opts?.baseScaleM === undefined ? 10.7 : Number(opts.baseScaleM);
  if (!Number.isFinite(baseScaleM) || baseScaleM <= 0.05) {
    throw new Error("patchTerrainCoprimeAntiTile: baseScaleM must be a finite number > 0.05");
  }
  const patchNormals = Boolean(opts?.patchNormals);
  if (material.userData?.gameBCoprimePatched) {
    return { patched: false, alreadyPatched: true, taps: COPRIME_ANTI_TILE_TAPS, baseScaleM };
  }
  material.userData = material.userData || {};
  const scaleLit = baseScaleM.toFixed(4);

  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === "function") prevCompile(shader, renderer);
    if (!shader.vertexShader.includes("varying vec3 vGameBWorldPos;")) {
      shader.vertexShader = shader.vertexShader.replace(
        "#include <common>",
        "#include <common>\nvarying vec3 vGameBWorldPos;",
      );
      shader.vertexShader = shader.vertexShader.replace(
        "#include <worldpos_vertex>",
        "#include <worldpos_vertex>\nvGameBWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;",
      );
    }
    if (!shader.fragmentShader.includes(COPRIME_MARKER)) {
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <common>",
        `#include <common>\nvarying vec3 vGameBWorldPos;\n${COPRIME_ANTI_TILE_GLSL}`,
      );
      const mapCall = Math.abs(baseScaleM - 10.7) < 1e-4
        ? "sampleCoprimeAntiTile(map, vGameBWorldPos.xz)"
        : `sampleCoprimeAntiTileScaled(map, vGameBWorldPos.xz, ${scaleLit})`;
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <map_fragment>",
        `#ifdef USE_MAP\n  vec4 sampledDiffuseColor = ${mapCall};\n  diffuseColor *= sampledDiffuseColor;\n#endif`,
      );
      if (patchNormals && shader.fragmentShader.includes("#include <normal_fragment_maps>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <normal_fragment_maps>",
          `#ifdef USE_NORMALMAP\n  vec3 stN = sampleCoprimeNormalAntiTile(normalMap, vGameBWorldPos.xz, ${scaleLit});\n  stN.xy *= normalScale;\n  vec3 stWorldN = normalize(vec3(stN.x, 1.0, stN.y));\n  normal = normalize((viewMatrix * vec4(stWorldN, 0.0)).xyz);\n#endif`,
        );
      }
    }
  };
  appendCacheKey(material, `game_b_coprime_3tap_v1_${scaleLit}_${patchNormals ? "n1" : "n0"}`);
  material.needsUpdate = true;
  material.userData.gameBCoprimePatched = true;
  return { patched: true, alreadyPatched: false, taps: COPRIME_ANTI_TILE_TAPS, baseScaleM, patchNormals };
}

const RIOT_CLARITY_TIER_BUDGETS = Object.freeze({
  hero: Object.freeze({
    minRoughness: 0.32,
    maxEmissiveIntensity: 1.5,
    maxEnvMapIntensity: 1.0,
    maxRimStrength: 1.0,
    clampAlbedo: false,
  }),
  minion: Object.freeze({
    minRoughness: 0.8,
    maxEmissiveIntensity: 0.12,
    maxEnvMapIntensity: 0.55,
    maxRimStrength: 0.2,
    maxLuminance: 0.58,
    maxSaturation: 0.36,
    clampAlbedo: true,
  }),
  structure: Object.freeze({
    minRoughness: 0.78,
    maxEmissiveIntensity: 0.1,
    maxEnvMapIntensity: 0.6,
    maxRimStrength: 0.15,
    maxLuminance: 0.55,
    maxSaturation: 0.34,
    clampAlbedo: true,
  }),
  terrain: Object.freeze({
    minRoughness: 0.85,
    maxEmissiveIntensity: 0.05,
    maxEnvMapIntensity: 0.35,
    maxRimStrength: 0.0,
    maxLuminance: 0.52,
    maxSaturation: 0.32,
    clampAlbedo: true,
  }),
});

const RIOT_VFX_OWNERSHIP_BUDGETS = Object.freeze({
  enemy_threat: Object.freeze({ opacityScale: 1.0, maxOpacity: 1.0, maxEmissiveIntensity: 2.0, castChargeScale: 1.0, priority: "critical" }),
  player_cast: Object.freeze({ opacityScale: 1.0, maxOpacity: 1.0, maxEmissiveIntensity: 2.0, castChargeScale: 1.0, priority: "critical" }),
  tower_shot: Object.freeze({ opacityScale: 1.0, maxOpacity: 1.0, maxEmissiveIntensity: 1.8, castChargeScale: 1.0, priority: "critical" }),
  ally_bot_aoe: Object.freeze({ opacityScale: 0.48, maxOpacity: 0.36, maxEmissiveIntensity: 0.45, castChargeScale: 0.48, priority: "subdued" }),
  ally_bot_auto: Object.freeze({ opacityScale: 0.55, maxOpacity: 0.42, maxEmissiveIntensity: 0.5, castChargeScale: 0.48, priority: "subdued" }),
  ally_bot_skillshot: Object.freeze({ opacityScale: 0.45, maxOpacity: 0.34, maxEmissiveIntensity: 0.4, castChargeScale: 0.48, priority: "subdued" }),
  ally_bot_impact: Object.freeze({ opacityScale: 0.42, maxOpacity: 0.3, maxEmissiveIntensity: 0.35, castChargeScale: 0.48, priority: "subdued" }),
  ally_bot_shield_ward: Object.freeze({ opacityScale: 0.5116, maxOpacity: 0.44, maxEmissiveIntensity: 0.48, castChargeScale: 0.48, priority: "subdued" }),
  minion_projectile: Object.freeze({ opacityScale: 0.63, maxOpacity: 0.34, maxEmissiveIntensity: 0.35, castChargeScale: 0.35, priority: "subdued" }),
});

/**
 * Applies VALORANT-style eye-level clarity clamping directly to a real Three.js material.
 * Optionally enforces +0 DC 4-tier Riot Clarity PBR value/emissive/rim subordination
 * (`tier: "hero" | "minion" | "structure" | "terrain"`, absorbs MOBA-Like R688)
 * or +0 DC read-only VFX ownership tiering
 * (`vfxOwnership: "enemy_threat" | "player_cast" | "tower_shot" | "ally_bot_aoe" | "ally_bot_auto" | "ally_bot_skillshot" | "ally_bot_impact" | "ally_bot_shield_ward" | "minion_projectile"`,
 * absorbs MOBA-Like R689, R691 & R693).
 */
export function applyEyeLevelClarityToThreeMaterial(material, opts = {}) {
  if (opts && opts.vfxOwnership !== undefined) {
    if (!material || typeof material !== "object") {
      return { ok: false, error: "missing_material", extraDrawCalls: 0 };
    }
    const ownership = typeof opts.vfxOwnership === "string" ? opts.vfxOwnership.trim().toLowerCase() : "";
    const vfxBudget = RIOT_VFX_OWNERSHIP_BUDGETS[ownership];
    if (!vfxBudget) {
      return { ok: false, error: "invalid_vfx_ownership", vfxOwnership: opts.vfxOwnership, extraDrawCalls: 0 };
    }
    const opacityScale = Number(opts.opacityScale ?? vfxBudget.opacityScale);
    const maxOpacity = Number(opts.maxOpacity ?? vfxBudget.maxOpacity);
    const maxEmissiveIntensity = Number(opts.maxEmissiveIntensity ?? vfxBudget.maxEmissiveIntensity);
    if (
      !Number.isFinite(opacityScale) ||
      opacityScale < 0 ||
      opacityScale > 1 ||
      !Number.isFinite(maxOpacity) ||
      maxOpacity < 0 ||
      maxOpacity > 1 ||
      !Number.isFinite(maxEmissiveIntensity) ||
      maxEmissiveIntensity < 0
    ) {
      return { ok: false, error: "invalid_vfx_ownership_budget", vfxOwnership: ownership, extraDrawCalls: 0 };
    }
    let adjustedOpacity = false;
    if (typeof material.opacity === "number") {
      const nextOpacity = Math.min(material.opacity * opacityScale, maxOpacity);
      if (nextOpacity < material.opacity - 1e-6) {
        material.opacity = Number(nextOpacity.toFixed(4));
        adjustedOpacity = true;
      }
    }
    let adjustedEmissive = false;
    if (typeof material.emissiveIntensity === "number" && material.emissiveIntensity > maxEmissiveIntensity) {
      material.emissiveIntensity = maxEmissiveIntensity;
      adjustedEmissive = true;
    }
    return {
      ok: true,
      vfxOwnership: ownership,
      priority: vfxBudget.priority,
      extraDrawCalls: 0,
      adjustedOpacity,
      adjustedEmissive,
      appliedVfxBudget: { opacityScale, maxOpacity, maxEmissiveIntensity, castChargeScale: vfxBudget.castChargeScale },
    };
  }
  if (opts && opts.tier !== undefined) {
    if (!material || typeof material !== "object") {
      return { ok: false, error: "missing_material", extraDrawCalls: 0 };
    }
    const tier = typeof opts.tier === "string" ? opts.tier.trim().toLowerCase() : "";
    const preset = RIOT_CLARITY_TIER_BUDGETS[tier];
    if (!preset) {
      return { ok: false, error: "invalid_clarity_tier", tier: opts.tier, extraDrawCalls: 0 };
    }
    const minRoughness = Number(opts.minRoughness ?? preset.minRoughness);
    const maxEmissiveIntensity = Number(opts.maxEmissiveIntensity ?? preset.maxEmissiveIntensity);
    const maxEnvMapIntensity = Number(opts.maxEnvMapIntensity ?? preset.maxEnvMapIntensity);
    const maxRimStrength = Number(opts.maxRimStrength ?? preset.maxRimStrength);
    if (
      !Number.isFinite(minRoughness) ||
      minRoughness < 0 ||
      minRoughness > 1 ||
      !Number.isFinite(maxEmissiveIntensity) ||
      maxEmissiveIntensity < 0 ||
      !Number.isFinite(maxEnvMapIntensity) ||
      maxEnvMapIntensity < 0 ||
      !Number.isFinite(maxRimStrength) ||
      maxRimStrength < 0
    ) {
      return { ok: false, error: "invalid_clarity_tier_budget", tier, extraDrawCalls: 0 };
    }

    const shouldClampAlbedo = opts.clampAlbedo ?? preset.clampAlbedo;
    const baseResult = shouldClampAlbedo
      ? applyEyeLevelClarityMaterial(material, {
          ...opts,
          maxEnvMapIntensity,
          maxLuminance: opts.maxLuminance ?? preset.maxLuminance,
          maxSaturation: opts.maxSaturation ?? preset.maxSaturation,
        })
      : {
          adjustedColor: false,
          adjustedEnv:
            typeof material.envMapIntensity === "number" && material.envMapIntensity > maxEnvMapIntensity
              ? ((material.envMapIntensity = maxEnvMapIntensity), true)
              : false,
        };

    let adjustedRoughness = false;
    if (typeof material.roughness === "number" && material.roughness < minRoughness) {
      material.roughness = minRoughness;
      adjustedRoughness = true;
    }
    let adjustedEmissive = false;
    if (typeof material.emissiveIntensity === "number" && material.emissiveIntensity > maxEmissiveIntensity) {
      material.emissiveIntensity = maxEmissiveIntensity;
      adjustedEmissive = true;
    }
    let adjustedRim = false;
    const rimU = material.userData?.gameBRimUniforms?.uOpRimStrength;
    if (rimU && typeof rimU.value === "number" && rimU.value > maxRimStrength) {
      rimU.value = maxRimStrength;
      adjustedRim = true;
    }
    if (baseResult.adjustedColor || baseResult.adjustedEnv) {
      material.needsUpdate = true;
    }
    return {
      ...baseResult,
      ok: true,
      tier,
      extraDrawCalls: 0,
      adjustedRoughness,
      adjustedEmissive,
      adjustedRim,
      appliedBudget: {
        minRoughness,
        maxEmissiveIntensity,
        maxEnvMapIntensity,
        maxRimStrength,
      },
    };
  }

  const result = applyEyeLevelClarityMaterial(material, opts);
  if (result.adjustedColor || result.adjustedEnv) {
    material.needsUpdate = true;
  }
  return result;
}

/**
 * Updates a real Three.js PerspectiveCamera using resolveOverShoulderCameraClip.
 */
export function applyOverShoulderCameraToThree(camera, pivot, desiredOffset, opts = {}) {
  const pArr = Array.isArray(pivot) ? pivot : [pivot.x, pivot.y, pivot.z];
  const oArr = Array.isArray(desiredOffset) ? desiredOffset : [desiredOffset.x, desiredOffset.y, desiredOffset.z];
  const res = resolveOverShoulderCameraClip({
    pivot: pArr,
    desiredOffset: oArr,
    ...opts,
  });
  camera.position.set(res.position[0], res.position[1], res.position[2]);
  if (typeof camera.lookAt === "function") {
    camera.lookAt(pArr[0], pArr[1], pArr[2]);
  }
  return res;
}

/**
 * Updates a real Three.js PerspectiveCamera using computeChaseCameraDynamics.
 */
export function applyChaseCameraToThree(camera, carPos, carForward, opts = {}) {
  const dyn = computeChaseCameraDynamics(opts);
  const p = Array.isArray(carPos) ? carPos : [carPos.x, carPos.y, carPos.z];
  const f = Array.isArray(carForward) ? carForward : [carForward.x, carForward.y, carForward.z];
  const fLen = Math.hypot(f[0], f[1], f[2]) || 1;
  const fx = f[0] / fLen;
  const fz = f[2] / fLen;
  // Right vector in Y-up RH space: forward x up = (-fz, 0, fx)
  const rx = -fz;
  const rz = fx;
  const dist = Number(opts.followDistance ?? 5.4);
  const height = Number(opts.followHeight ?? 1.85);

  camera.position.set(
    p[0] - fx * dist + rx * dyn.lateralOffset,
    p[1] + height,
    p[2] - fz * dist + rz * dyn.lateralOffset,
  );
  if (typeof camera.lookAt === "function") {
    camera.lookAt(p[0] + fx * 6.0, p[1] + 0.9, p[2] + fz * 6.0);
  }
  if (Math.abs((camera.fov ?? 58) - dyn.fov) > 1e-4) {
    camera.fov = dyn.fov;
    if (typeof camera.updateProjectionMatrix === "function") {
      camera.updateProjectionMatrix();
    }
  }
  return dyn;
}

/**
 * 5. Half-Resolution World SSAO & Alpha-Tested Foliage Exclusion (MOBA-Like R512)
 *    EffectComposer.setSize() resets SSAOPass back to full resolution; explicitly
 *    resizing AO to 0.5x cuts fill-rate by 75% and tagging alphaTest foliage with
 *    userData.skipWorldAo prevents MeshNormalMaterial solid-quad AO artifacts.
 */
export function applyHalfResWorldAoBudget({
  width,
  height,
  dpr = 1,
  scale = 0.5,
  aoPass = null,
  foliageObjects = [],
} = {}) {
  const halfWidth = Math.max(1, Math.floor(Number(width || 0) * Number(dpr || 1) * scale));
  const halfHeight = Math.max(1, Math.floor(Number(height || 0) * Number(dpr || 1) * scale));
  if (aoPass && typeof aoPass.setSize === "function") {
    aoPass.setSize(halfWidth, halfHeight);
  }
  let skippedFoliageCount = 0;
  for (const obj of foliageObjects) {
    if (!obj) continue;
    const mats = Array.isArray(obj.material) ? obj.material : obj.material ? [obj.material] : [];
    const hasAlphaTest = mats.some((m) => Number(m?.alphaTest || 0) > 0);
    if (hasAlphaTest) {
      obj.userData = obj.userData || {};
      obj.userData.skipWorldAo = true;
      skippedFoliageCount += 1;
    }
  }
  return {
    halfWidth,
    halfHeight,
    fillRateReductionPct: Number(((1 - scale * scale) * 100).toFixed(1)),
    skippedFoliageCount,
  };
}

/**
 * 6. Analytic Wall-SDF Soft Volumetric Smoke Patch (FPS-LIke R512)
 *    Reconstructs 3D billboard world position via viewMatrix basis vectors in the
 *    vertex shader and evaluates analytic sdBox3 distance against static wall/cover
 *    AABBs in the fragment shader: zero depth prepass, zero extra draw calls, and
 *    100% deterministic soft wall-contact fade without hard clipping seams.
 */
export function patchSoftSmokeWallSdf(
  material,
  {
    boxes = [{ center: [0, 1.5, -4], halfExtents: [6, 1.5, 0.3] }],
    fadeMin = 0.02,
    fadeMax = 0.36,
  } = {},
) {
  if (!material || typeof material !== "object") {
    throw new Error("patchSoftSmokeWallSdf requires a Three.js material");
  }
  const safeBoxes = (Array.isArray(boxes) && boxes.length > 0
    ? boxes
    : [{ center: [0, 1.5, -4], halfExtents: [6, 1.5, 0.3] }]).slice(0, 16);
  const fMin = Number(fadeMin).toFixed(4);
  const fMax = Number(Math.max(Number(fadeMax), Number(fadeMin) + 0.001)).toFixed(4);
  const boxLines = safeBoxes
    .map((b) => {
      const c = b.center || [0, 0, 0];
      const h = b.halfExtents || [1, 1, 1];
      return `  d = min(d, gameBSdBox3(p - vec3(${Number(c[0]).toFixed(3)}, ${Number(c[1]).toFixed(3)}, ${Number(c[2]).toFixed(3)}), vec3(${Number(h[0]).toFixed(3)}, ${Number(h[1]).toFixed(3)}, ${Number(h[2]).toFixed(3)})));`;
    })
    .join("\n");

  const prevCompile = typeof material.onBeforeCompile === "function" ? material.onBeforeCompile : null;
  const prevCacheKey = typeof material.customProgramCacheKey === "function" ? material.customProgramCacheKey : null;
  const cacheTag = `game_b_wall_sdf_smoke_v1_${safeBoxes.length}_${fMin}_${fMax}`;

  material.customProgramCacheKey = () => {
    const base = prevCacheKey ? String(prevCacheKey.call(material)) : "";
    return base ? `${base}|${cacheTag}` : cacheTag;
  };

  material.onBeforeCompile = (shader, renderer) => {
    if (prevCompile) prevCompile.call(material, shader, renderer);
    if (!shader.vertexShader.includes("vGameBSmokeWorldPos")) {
      shader.vertexShader = shader.vertexShader
        .replace(
          "#include <common>",
          "#include <common>\nvarying vec3 vGameBSmokeWorldPos;\n",
        )
        .replace(
          "#include <project_vertex>",
          `vec3 gameBCamRight = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
vec3 gameBCamUp = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
vec3 gameBOriginWorld = (modelMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
vGameBSmokeWorldPos = gameBOriginWorld + gameBCamRight * position.x + gameBCamUp * position.y;
#include <project_vertex>`,
        );
    }
    if (!shader.fragmentShader.includes("gameBWallSdf")) {
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <common>",
          `#include <common>
varying vec3 vGameBSmokeWorldPos;
float gameBSdBox3(vec3 p, vec3 b) {
  vec3 q = abs(p) - b;
  return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0);
}
float gameBWallSdf(vec3 p) {
  float d = 1e5;
${boxLines}
  return d;
}
`,
        )
        .replace(
          "#include <alphamap_fragment>",
          `#include <alphamap_fragment>
diffuseColor.a *= smoothstep(${fMin}, ${fMax}, gameBWallSdf(vGameBSmokeWorldPos));`,
        );
    }
  };

  material.needsUpdate = true;
  return { patched: true, boxCount: safeBoxes.length, cacheTag };
}

/**
 * Eliminates redundant 2D post-processing ping-pong MSAA resolves while preserving 3D geometry MSAA
 * on EffectComposer.renderTarget1 (MOBA-Like R515 zero-quality-loss optimization).
 */
export function applyComposerPostProcessBudget(composer, { primarySamples = 4 } = {}) {
  if (!composer || typeof composer !== "object") {
    throw new Error("composer object is required");
  }
  const rt1 = composer.renderTarget1;
  const rt2 = composer.renderTarget2;
  const before = {
    rt1Samples: rt1?.samples ?? null,
    rt2Samples: rt2?.samples ?? null,
  };
  if (rt1 && "samples" in rt1) {
    rt1.samples = Math.max(0, Math.floor(primarySamples));
  }
  if (rt2 && "samples" in rt2) {
    rt2.samples = 0;
  }
  return {
    ok: true,
    before,
    after: {
      rt1Samples: rt1?.samples ?? null,
      rt2Samples: rt2?.samples ?? null,
    },
    eliminatedPingPongMsaa: Boolean(rt2 && rt2.samples === 0),
  };
}

/**
 * Creates a lightweight depth-only override material for cue/shadow prepasses instead of
 * running full PBR fragment shaders with colorWrite=false (MOBA-Like R515).
 */
export function createDepthPrepassOverrideMaterial(THREE) {
  if (!THREE || typeof THREE.MeshDepthMaterial !== "function") {
    throw new Error("THREE.MeshDepthMaterial constructor is required");
  }
  return new THREE.MeshDepthMaterial({
    colorWrite: false,
    depthWrite: true,
  });
}

/**
 * 9. 5-Tap Equirectangular Sky Debanding + Continuous Analytic Rayleigh/Cirrus Blend
 *    (FPS-LIke R518/R519: 50x skyBandStepPct reduction 4.81% -> 0.094% on 8-bit-sourced HDRs
 *    where 1/255 IGN dithering alone cannot erase baked contour quantization bands).
 */
export const SKY_EQUIRECT_DEBAND_5TAP_GLSL = /* glsl */ `
vec3 sampleEquirectDeband5Tap(sampler2D skyTex, vec2 uv, float radiusU, float radiusV) {
  vec3 c0 = texture2D(skyTex, uv).rgb;
  vec3 c1 = texture2D(skyTex, vec2(fract(uv.x + radiusU), clamp(uv.y + radiusV, 0.002, 0.998))).rgb;
  vec3 c2 = texture2D(skyTex, vec2(fract(uv.x - radiusU), clamp(uv.y + radiusV, 0.002, 0.998))).rgb;
  vec3 c3 = texture2D(skyTex, vec2(fract(uv.x + radiusU), clamp(uv.y - radiusV, 0.002, 0.998))).rgb;
  vec3 c4 = texture2D(skyTex, vec2(fract(uv.x - radiusU), clamp(uv.y - radiusV, 0.002, 0.998))).rgb;
  return c0 * 0.40 + (c1 + c2 + c3 + c4) * 0.15;
}
vec3 blendAnalyticRayleighSky(vec3 texColor, float elev, float blendWeight, vec3 horizonCol, vec3 zenithCol) {
  float t = pow(clamp(elev, 0.0, 1.0), 0.58);
  vec3 rayleigh = mix(horizonCol, zenithCol, t);
  return mix(texColor, rayleigh, clamp(blendWeight, 0.0, 0.85));
}
`;

export const SKY_EQUIRECT_DEBAND_9TAP_GLSL = /* glsl */ `
vec3 sampleEquirectDeband9Tap(sampler2D skyTex, vec2 uv, float radiusU, float radiusV) {
  vec3 c0 = texture2D(skyTex, uv).rgb;
  vec3 ax = texture2D(skyTex, vec2(fract(uv.x + radiusU), uv.y)).rgb
          + texture2D(skyTex, vec2(fract(uv.x - radiusU), uv.y)).rgb
          + texture2D(skyTex, vec2(uv.x, clamp(uv.y + radiusV, 0.002, 0.998))).rgb
          + texture2D(skyTex, vec2(uv.x, clamp(uv.y - radiusV, 0.002, 0.998))).rgb;
  vec3 dg = texture2D(skyTex, vec2(fract(uv.x + radiusU), clamp(uv.y + radiusV, 0.002, 0.998))).rgb
          + texture2D(skyTex, vec2(fract(uv.x - radiusU), clamp(uv.y + radiusV, 0.002, 0.998))).rgb
          + texture2D(skyTex, vec2(fract(uv.x + radiusU), clamp(uv.y - radiusV, 0.002, 0.998))).rgb
          + texture2D(skyTex, vec2(fract(uv.x - radiusU), clamp(uv.y - radiusV, 0.002, 0.998))).rgb;
  return c0 * 0.24 + ax * 0.11 + dg * 0.08;
}
`;

/**
 * Post-grade hue-preserving sky peak soft rolloff (absorbs Star-Rush-Reborn R575/R576, +0 DC).
 * Must run AFTER golden-hour / chroma grading and BEFORE 8-bit IGN dithering to stop sun-disc
 * clipping (04 skyClip248 18.4% -> 0.088%) while preserving RGB hue ratios.
 */
export const HUE_PRESERVING_PEAK_ROLLOFF_GLSL = /* glsl */ `
vec3 applyHuePreservingPeakRolloff(vec3 col, float shoulder, float slope, float linearCap) {
  float peak = max(col.r, max(col.g, col.b));
  if (peak <= 1e-5) return col;
  float rolled = peak / (1.0 + max(peak - shoulder, 0.0) * slope);
  rolled = min(rolled, linearCap);
  return col * (rolled / peak);
}
`;

export function applyHuePreservingPeakRolloff(
  rgb,
  { shoulder = 0.68, slope = 0.95, linearCap = 0.90 } = {},
) {
  const issues = [];
  if (!Array.isArray(rgb) || rgb.length !== 3 || rgb.some((v) => !Number.isFinite(Number(v)) || Number(v) < 0)) {
    issues.push("invalid_rgb_triplet");
  }
  const sh = Number(shoulder);
  const sl = Number(slope);
  const cap = Number(linearCap);
  if (!Number.isFinite(sh) || sh <= 0) issues.push("invalid_shoulder");
  if (!Number.isFinite(sl) || sl < 0) issues.push("invalid_slope");
  if (!Number.isFinite(cap) || cap <= 0 || cap > 1.2) issues.push("invalid_linear_cap");
  if (Number.isFinite(sh) && Number.isFinite(cap) && sh > cap) issues.push("shoulder_exceeds_linear_cap");
  if (issues.length > 0) {
    return { ok: false, rgb: null, peakBefore: null, peakAfter: null, compressed: false, extraDrawCalls: 0, issues };
  }
  const r = Number(rgb[0]);
  const g = Number(rgb[1]);
  const b = Number(rgb[2]);
  const peak = Math.max(r, g, b);
  if (peak <= 1e-5) {
    return { ok: true, rgb: [r, g, b], peakBefore: peak, peakAfter: peak, compressed: false, extraDrawCalls: 0, issues: [] };
  }
  const rolled = Math.min(peak / (1.0 + Math.max(peak - sh, 0.0) * sl), cap);
  const scale = rolled / peak;
  const out = [r * scale, g * scale, b * scale];
  return {
    ok: true,
    rgb: out,
    peakBefore: peak,
    peakAfter: rolled,
    compressed: rolled < peak - 1e-6,
    extraDrawCalls: 0,
    issues: [],
  };
}

export function patchSkyEquirectDebanding(
  material,
  {
    taps = 5,
    radiusU = 0.0018,
    radiusV = 0.0024,
    rayleighBlend = 0.22,
    horizonColor = [0.76, 0.83, 0.91],
    zenithColor = [0.22, 0.44, 0.78],
    peakRolloff = null,
  } = {},
) {
  if (!material || typeof material !== "object") {
    throw new Error("patchSkyEquirectDebanding requires a Three.js material");
  }
  const tapCount = Number(taps) === 9 ? 9 : 5;
  const usePeakRolloff = peakRolloff === true || (peakRolloff && typeof peakRolloff === "object" && peakRolloff.enabled !== false);
  let prShoulder = 0.68;
  let prSlope = 0.95;
  let prCap = 0.90;
  if (usePeakRolloff) {
    prShoulder = Number(peakRolloff?.shoulder ?? 0.68);
    prSlope = Number(peakRolloff?.slope ?? 0.95);
    prCap = Number(peakRolloff?.linearCap ?? 0.90);
    if (
      !Number.isFinite(prShoulder) || prShoulder <= 0 ||
      !Number.isFinite(prSlope) || prSlope < 0 ||
      !Number.isFinite(prCap) || prCap <= 0 || prCap > 1.2 ||
      prShoulder > prCap
    ) {
      throw new Error("patchSkyEquirectDebanding: invalid peakRolloff parameters");
    }
  }
  material.userData = material.userData || {};
  if (material.userData.gameBSkyEquirectDebandPatched) {
    return {
      patched: false,
      alreadyPatched: true,
      taps: tapCount,
      radiusU,
      radiusV,
      rayleighBlend,
      peakRolloffApplied: Boolean(material.userData.gameBSkyPeakRolloffApplied),
      peakRolloffParams: material.userData.gameBSkyPeakRolloffParams || null,
    };
  }
  const rU = Math.max(0.0002, Number(radiusU)).toFixed(5);
  const rV = Math.max(0.0002, Number(radiusV)).toFixed(5);
  const rB = Math.min(0.85, Math.max(0.0, Number(rayleighBlend))).toFixed(3);
  const hCol = horizonColor.map((v) => Number(v).toFixed(3)).join(", ");
  const zCol = zenithColor.map((v) => Number(v).toFixed(3)).join(", ");
  const tapGlsl = tapCount === 9 ? `${SKY_EQUIRECT_DEBAND_5TAP_GLSL}\n${SKY_EQUIRECT_DEBAND_9TAP_GLSL}` : SKY_EQUIRECT_DEBAND_5TAP_GLSL;
  const rolloffGlsl = usePeakRolloff ? `${HUE_PRESERVING_PEAK_ROLLOFF_GLSL}\n` : "";
  const rolloffCall = usePeakRolloff
    ? `gl_FragColor.rgb = applyHuePreservingPeakRolloff(gl_FragColor.rgb, ${prShoulder.toFixed(4)}, ${prSlope.toFixed(4)}, ${prCap.toFixed(4)});`
    : "";
  const helperBlock = `${tapGlsl}\n${rolloffGlsl}const float GAME_B_DEBAND_RU = ${rU};\nconst float GAME_B_DEBAND_RV = ${rV};\nconst float GAME_B_RAYLEIGH_BLEND = ${rB};\nconst vec3 GAME_B_HORIZON_COL = vec3(${hCol});\nconst vec3 GAME_B_ZENITH_COL = vec3(${zCol});\n`;

  if (typeof material.fragmentShader === "string") {
    if (!material.fragmentShader.includes("sampleEquirectDeband5Tap")) {
      material.fragmentShader = `${helperBlock}\n${material.fragmentShader}`;
    }
    if (usePeakRolloff && !material.fragmentShader.includes("applyHuePreservingPeakRolloff(gl_FragColor.rgb")) {
      if (material.fragmentShader.includes("#include <dithering_fragment>")) {
        material.fragmentShader = material.fragmentShader.replace(
          "#include <dithering_fragment>",
          `${rolloffCall}\n#include <dithering_fragment>`,
        );
      } else {
        material.fragmentShader = material.fragmentShader.replace(/}\s*$/, `  ${rolloffCall}\n}`);
      }
    }
    patchSkyMaterialAntiBanding(material);
  } else {
    const prevCompile = typeof material.onBeforeCompile === "function" ? material.onBeforeCompile : null;
    material.onBeforeCompile = (shader, renderer) => {
      if (prevCompile) prevCompile.call(material, shader, renderer);
      if (!shader.fragmentShader.includes("sampleEquirectDeband5Tap")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <common>",
          `#include <common>\n${helperBlock}`,
        );
      }
      if (usePeakRolloff && !shader.fragmentShader.includes("applyHuePreservingPeakRolloff(gl_FragColor.rgb")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <dithering_fragment>",
          `${rolloffCall}\n#include <dithering_fragment>`,
        );
      }
    };
    const prKey = usePeakRolloff ? `_pr${prShoulder.toFixed(2)}_${prCap.toFixed(2)}` : "";
    appendCacheKey(material, `game_b_sky_deband${tapCount}_v1_${rU}_${rV}_${rB}${prKey}`);
  }
  material.needsUpdate = true;
  material.userData.gameBSkyEquirectDebandPatched = true;
  material.userData.gameBSkyPeakRolloffApplied = usePeakRolloff;
  material.userData.gameBSkyPeakRolloffParams = usePeakRolloff
    ? { shoulder: prShoulder, slope: prSlope, linearCap: prCap }
    : null;
  return {
    patched: true,
    alreadyPatched: false,
    taps: tapCount,
    radiusU: Number(rU),
    radiusV: Number(rV),
    rayleighBlend: Number(rB),
    peakRolloffApplied: usePeakRolloff,
    peakRolloffParams: material.userData.gameBSkyPeakRolloffParams,
  };
}

/**
 * 10. High-Threshold Emissive-Only Bloom & Soft Shoulder Highlight Rolloff Guard
 *     (FPS-LIke R518/R519 & MOBA-Like R520: keeps bloom threshold >= 2.5 so sunlit walls/water
 *     never bloom into whitewash, while rolling off sunlit highlights smoothly below clip).
 */
export const SOFT_SHOULDER_ROLLOFF_GLSL = /* glsl */ `
vec3 applySoftShoulderRolloff(vec3 col, float knee, float ceiling) {
  float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
  if (lum <= knee) return col;
  float excess = lum - knee;
  float headroom = max(0.05, ceiling - knee);
  float rolled = knee + headroom * (excess / (excess + headroom));
  return col * (rolled / max(lum, 1e-5));
}
`;

export function auditBloomAndHighlightRolloff(
  bloomPass,
  {
    minThreshold = 2.5,
    recommendedThreshold = 2.55,
    maxStrength = 0.65,
    shoulderKnee = 0.82,
    shoulderCeiling = 1.15,
    apply = false,
  } = {},
) {
  if (!bloomPass || typeof bloomPass !== "object") {
    throw new Error("auditBloomAndHighlightRolloff requires a bloomPass object");
  }
  const beforeThreshold = Number(bloomPass.threshold ?? 0);
  const beforeStrength = Number(bloomPass.strength ?? 0);
  const issues = [];
  if (beforeThreshold < minThreshold) {
    issues.push(`bloom_threshold_too_low:${beforeThreshold}<${minThreshold}`);
  }
  if (beforeStrength > maxStrength) {
    issues.push(`bloom_strength_too_high:${beforeStrength}>${maxStrength}`);
  }
  let adjusted = false;
  if (apply && issues.length > 0) {
    if (beforeThreshold < minThreshold) {
      bloomPass.threshold = Math.max(minThreshold, recommendedThreshold);
      adjusted = true;
    }
    if (beforeStrength > maxStrength) {
      bloomPass.strength = maxStrength;
      adjusted = true;
    }
  }
  return {
    ok: apply ? true : issues.length === 0,
    adjusted,
    issues,
    before: { threshold: beforeThreshold, strength: beforeStrength },
    after: {
      threshold: Number(bloomPass.threshold ?? beforeThreshold),
      strength: Number(bloomPass.strength ?? beforeStrength),
    },
    shoulderGlsl: SOFT_SHOULDER_ROLLOFF_GLSL,
    shoulderParams: { knee: shoulderKnee, ceiling: shoulderCeiling },
  };
}

/**
 * 11. Static Material Batching + Tangent Handedness & Shared Vehicle Instancing Budget
 *     (Star-Rush-Reborn R510 verified: merges low-count static architecture/props by
 *     (material, castShadow) while flipping TANGENT.w on negative-determinant mirrors,
 *     preserving aLocalPos for height-based base AO & vertexColors for per-instance tint,
 *     keeping high-count foliage as InstancedMesh, and restricting vehicle castShadow to
 *     silhouette materials — cutting DrawCalls 531-550 -> 160-269 at 276-481 FPS).
 */
export function computeTransformedTangentHandedness(matrixElements, tangentW = 1) {
  if (!Array.isArray(matrixElements) && !(ArrayBuffer.isView(matrixElements))) {
    throw new Error("computeTransformedTangentHandedness requires a 16-element column-major matrix");
  }
  if (matrixElements.length < 16) {
    throw new Error("matrixElements must have at least 16 entries");
  }
  const m = matrixElements;
  // Upper-left 3x3 determinant of Three.js column-major Matrix4
  const a00 = m[0], a10 = m[1], a20 = m[2];
  const a01 = m[4], a11 = m[5], a21 = m[6];
  const a02 = m[8], a12 = m[9], a22 = m[10];
  const det3 =
    a00 * (a11 * a22 - a12 * a21) -
    a01 * (a10 * a22 - a12 * a20) +
    a02 * (a10 * a21 - a11 * a20);
  const sign = tangentW < 0 ? -1 : 1;
  return {
    det3: Number(det3.toFixed(6)),
    mirrored: det3 < 0,
    handednessW: det3 < 0 ? -sign : sign,
  };
}

export function auditStaticMaterialBatchingPlan({
  meshes = [],
  maxBatchedDrawCalls = 280,
  silhouetteShadowMaterials = ["Paint", "CarbonAero", "CanopyGlass", "TireRubber"],
} = {}) {
  const staticBuckets = new Map();
  let foliageKeptInstanced = 0;
  let vehicleShadowViolations = 0;
  let missingLocalPosCount = 0;
  let missingVertexColorsCount = 0;
  const silhouetteSet = new Set(silhouetteShadowMaterials);

  for (const item of meshes) {
    if (!item || typeof item !== "object") continue;
    const name = String(item.name || "");
    const isFoliage = item.isFoliage === true || /^(Tree|Shrub)_/i.test(name);
    if (isFoliage) {
      foliageKeptInstanced += 1;
      continue;
    }
    if (item.isVehiclePart) {
      const matName = String(item.materialKey || "");
      if (item.castShadow && !silhouetteSet.has(matName)) {
        vehicleShadowViolations += 1;
      }
      continue;
    }
    const key = `${String(item.materialKey || "default")}|shadow:${item.castShadow ? 1 : 0}`;
    staticBuckets.set(key, (staticBuckets.get(key) || 0) + 1);
    if (item.usesBaseContactAo && item.hasALocalPos !== true) {
      missingLocalPosCount += 1;
    }
    if (item.hasPerInstanceTint && item.hasVertexColors !== true) {
      missingVertexColorsCount += 1;
    }
  }

  const staticBefore = Array.from(staticBuckets.values()).reduce((a, b) => a + b, 0);
  const staticAfter = staticBuckets.size;
  const beforeDrawCalls = meshes.length;
  const vehiclePoolDraws = meshes.some((m) => m && m.isVehiclePart)
    ? new Set(meshes.filter((m) => m && m.isVehiclePart).map((m) => String(m.materialKey || "veh"))).size
    : 0;
  const afterDrawCalls = staticAfter + foliageKeptInstanced + vehiclePoolDraws;
  const reductionPct = beforeDrawCalls > 0
    ? Number((((beforeDrawCalls - afterDrawCalls) / beforeDrawCalls) * 100).toFixed(1))
    : 0;

  const issues = [];
  if (afterDrawCalls > maxBatchedDrawCalls) {
    issues.push(`batched_draw_calls_exceed_budget:${afterDrawCalls}>${maxBatchedDrawCalls}`);
  }
  if (missingLocalPosCount > 0) {
    issues.push(`static_batch_missing_aLocalPos_for_base_ao:${missingLocalPosCount}`);
  }
  if (missingVertexColorsCount > 0) {
    issues.push(`static_batch_missing_vertexColors_for_tint:${missingVertexColorsCount}`);
  }
  if (vehicleShadowViolations > 0) {
    issues.push(`non_silhouette_vehicle_part_casts_shadow:${vehicleShadowViolations}`);
  }

  return {
    ok: issues.length === 0,
    beforeDrawCalls,
    afterDrawCalls,
    staticBefore,
    staticAfter,
    foliageKeptInstanced,
    vehiclePoolDraws,
    reductionPct,
    issues,
  };
}

/**
 * 12. Off-Lane Instanced Atmospheric VFX & Shadowless Accent Light Budget
 *     (MOBA-Like R530 S1-P4B: flickering brazier flames + <=0.20 twilight mist strictly at |z|>11.8m
 *     + <=2 shadowless warm-gold PointLights -> only +1 net drawCall, glFinish 0.0ms).
 */
export function auditOffLaneAmbientVfxBudget({
  placements = [],
  mistMaxOpacity = 0.2,
  accentLights = [],
  extraDrawCalls = 1,
  minLaneClearance = 11.5,
  maxMistOpacity = 0.22,
  maxAccentLights = 2,
  maxExtraDrawCalls = 2,
} = {}) {
  const issues = [];
  let intrudingCount = 0;
  for (const p of placements) {
    const absZ = Math.abs(Number(p?.z ?? p?.laneOffset ?? 0));
    if (absZ < minLaneClearance) intrudingCount += 1;
  }
  if (intrudingCount > 0) {
    issues.push(`off_lane_vfx_intrudes_combat_corridor:${intrudingCount}`);
  }
  if (Number(mistMaxOpacity) > maxMistOpacity) {
    issues.push(`mist_opacity_exceeds_clarity_cap:${mistMaxOpacity}>${maxMistOpacity}`);
  }
  if (accentLights.length > maxAccentLights) {
    issues.push(`accent_point_lights_exceed_budget:${accentLights.length}>${maxAccentLights}`);
  }
  const shadowCastingLights = accentLights.filter((l) => Boolean(l && l.castShadow)).length;
  if (shadowCastingLights > 0) {
    issues.push(`accent_point_lights_must_be_shadowless:${shadowCastingLights}`);
  }
  if (Number(extraDrawCalls) > maxExtraDrawCalls) {
    issues.push(`off_lane_vfx_extra_draws_exceed_budget:${extraDrawCalls}>${maxExtraDrawCalls}`);
  }
  return {
    ok: issues.length === 0,
    placementCount: placements.length,
    intrudingCount,
    accentLightCount: accentLights.length,
    shadowCastingLights,
    extraDrawCalls: Number(extraDrawCalls),
    issues,
  };
}

/**
 * 13. Pure-GPU fwidth() Analytical Skillshot Trail & Fresnel Dark-Rim/Hot-Core Material
 *     (MOBA-Like R532 S1-P4C: removes CPU DataTexture lancet masks, cuts drawCalls by -3 -> 84,
 *     0 extra draw calls on hero AA / turret shots, crisp directional readability at any zoom).
 */
export function createAnalyticalSkillTrailMaterial(
  THREE,
  { coreColor = 0xfff2cc, rimColor = 0x1a0b24, opacity = 0.92, scrollSpeed = 2.4 } = {},
) {
  if (!THREE || typeof THREE.ShaderMaterial !== "function") {
    throw new Error("createAnalyticalSkillTrailMaterial requires THREE with ShaderMaterial");
  }
  const toColor = (hex) => (typeof THREE.Color === "function" ? new THREE.Color(hex) : hex);
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide ?? 2,
    uniforms: {
      uTime: { value: 0 },
      uCoreColor: { value: toColor(coreColor) },
      uRimColor: { value: toColor(rimColor) },
      uOpacity: { value: Number(opacity) },
      uScrollSpeed: { value: Number(scrollSpeed) },
    },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      void main() {
        vUv = uv;
        vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
        vNormalView = normalize(normalMatrix * normal);
        vViewDir = normalize(-mvPos.xyz);
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform vec3 uCoreColor;
      uniform vec3 uRimColor;
      uniform float uOpacity;
      uniform float uScrollSpeed;
      varying vec2 vUv;
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      void main() {
        float taper = mix(0.12, 0.48, clamp(vUv.x, 0.0, 1.0));
        float dist = abs(vUv.y - 0.5) - taper;
        float aa = max(fwidth(dist), 0.004);
        float lancetMask = 1.0 - smoothstep(-aa, aa, dist);
        float headHot = smoothstep(0.15, 0.95, vUv.x);
        float pulse = 0.88 + 0.12 * sin((vUv.x * 14.0 - uTime * uScrollSpeed) * 3.14159);
        float fresnel = pow(1.0 - abs(dot(normalize(vNormalView), normalize(vViewDir))), 2.2);
        vec3 col = mix(uCoreColor * pulse, uRimColor, clamp(fresnel * 0.72 + (1.0 - headHot) * 0.35, 0.0, 1.0));
        float alpha = lancetMask * smoothstep(0.0, 0.18, vUv.x) * uOpacity;
        if (alpha < 0.01) discard;
        gl_FragColor = vec4(col, alpha);
      }
    `,
  });
}

/**
 * 14. Forward-Biased Texel-Snapped Directional Shadow Frustum
 *     (Cross-repo verified: Star-Rush-Reborn R516 [-56,56]x[-46,46] +34m forward bias -> +2.16x density
 *     & +17.0% FPS 338.47->395.95 by culling behind-camera casters; MOBA-Like R538 44x36m -> +2.1x density
 *     at 0 extra DC; FPS-LIke S1-Arch-18 36x36m -> ~1.93x density).
 */
export function configureTexelSnappedShadowFrustum(
  light,
  {
    halfWidth = 56,
    halfHeight = 46,
    mapSize = 2048,
    forwardBias = 34,
    near = 1,
    far = 220,
    sunOffset = [60, 110, 45],
    maxTexelSizeWorld = 0.08,
    baselineHalfWidth = null,
    baselineHalfHeight = null,
  } = {},
) {
  const issues = [];
  if (!light || !light.shadow || !light.shadow.camera) {
    return {
      ok: false,
      halfWidth: null,
      halfHeight: null,
      mapSize: null,
      forwardBias: Number(forwardBias) || 0,
      texelSizeX: null,
      texelSizeY: null,
      texelSizeWorld: null,
      densityGain: null,
      sunOffset,
      issues: ["missing_directional_light_shadow"],
    };
  }
  const hw = Number(halfWidth);
  const hh = Number(halfHeight);
  const ms = Number(mapSize);
  if (!Number.isFinite(hw) || hw <= 0 || !Number.isFinite(hh) || hh <= 0) {
    issues.push("invalid_shadow_frustum_extents");
  }
  if (!Number.isFinite(ms) || ms < 256) {
    issues.push("invalid_shadow_map_size");
  }
  if (issues.length > 0) {
    return {
      ok: false,
      halfWidth: hw,
      halfHeight: hh,
      mapSize: ms,
      forwardBias: Number(forwardBias) || 0,
      texelSizeX: null,
      texelSizeY: null,
      texelSizeWorld: null,
      densityGain: null,
      sunOffset,
      issues,
    };
  }
  const cam = light.shadow.camera;
  cam.left = -hw;
  cam.right = hw;
  cam.top = hh;
  cam.bottom = -hh;
  cam.near = Number(near);
  cam.far = Number(far);
  if (light.shadow.mapSize && typeof light.shadow.mapSize.set === "function") {
    light.shadow.mapSize.set(ms, ms);
  } else if (light.shadow.mapSize) {
    light.shadow.mapSize.width = ms;
    light.shadow.mapSize.height = ms;
  }
  if (typeof cam.updateProjectionMatrix === "function") {
    cam.updateProjectionMatrix();
  }
  const texelSizeX = Number(((hw * 2) / ms).toFixed(6));
  const texelSizeY = Number(((hh * 2) / ms).toFixed(6));
  const texelSizeWorld = Number(Math.max(texelSizeX, texelSizeY).toFixed(6));
  if (texelSizeWorld > Number(maxTexelSizeWorld)) {
    issues.push(`shadow_texel_too_coarse:${texelSizeWorld}>${maxTexelSizeWorld}`);
  }
  const bHw = Number(baselineHalfWidth);
  const bHh = Number(baselineHalfHeight);
  const densityGain =
    Number.isFinite(bHw) && bHw > 0 && Number.isFinite(bHh) && bHh > 0
      ? Number(((bHw * bHh) / (hw * hh)).toFixed(2))
      : null;
  return {
    ok: issues.length === 0,
    halfWidth: hw,
    halfHeight: hh,
    mapSize: ms,
    forwardBias: Number(forwardBias) || 0,
    texelSizeX,
    texelSizeY,
    texelSizeWorld,
    densityGain,
    sunOffset,
    issues,
  };
}

export function updateTexelSnappedShadowTarget(
  light,
  {
    focusX = 0,
    focusY = 0,
    focusZ = 0,
    forwardX = 0,
    forwardZ = -1,
    forwardBias = 34,
    texelSizeWorld = 0.0546875,
    sunOffset = [60, 110, 45],
    snapToTexel = true,
  } = {},
) {
  if (!light || !light.position || !light.target || !light.target.position) {
    return { ok: false, issues: ["missing_directional_light_target"] };
  }
  const ts = Number(texelSizeWorld);
  if (!Number.isFinite(ts) || ts <= 0) {
    return { ok: false, issues: ["invalid_texel_size_world"] };
  }
  const fLen = Math.hypot(Number(forwardX) || 0, Number(forwardZ) || 0) || 1;
  const nx = (Number(forwardX) || 0) / fLen;
  const nz = (Number(forwardZ) || 0) / fLen;
  const bias = Number(forwardBias) || 0;
  const rawX = Number(focusX) + nx * bias;
  const rawY = Number(focusY);
  const rawZ = Number(focusZ) + nz * bias;
  const tx = snapToTexel ? Math.round(rawX / ts) * ts : rawX;
  const tz = snapToTexel ? Math.round(rawZ / ts) * ts : rawZ;
  light.target.position.set(tx, rawY, tz);
  light.position.set(tx + Number(sunOffset[0] || 0), rawY + Number(sunOffset[1] || 0), tz + Number(sunOffset[2] || 0));
  if (typeof light.target.updateMatrixWorld === "function") {
    light.target.updateMatrixWorld();
  }
  const gridResidualX = Math.abs(tx / ts - Math.round(tx / ts));
  const gridResidualZ = Math.abs(tz / ts - Math.round(tz / ts));
  return {
    ok: true,
    snapped: Boolean(snapToTexel),
    target: [Number(tx.toFixed(6)), Number(rawY.toFixed(6)), Number(tz.toFixed(6))],
    subTexelGridError: Number(Math.max(gridResidualX, gridResidualZ).toFixed(6)),
    issues: [],
  };
}

const SILHOUETTE_RIM_MARKER = "/* GAME_B_SILHOUETTE_FRESNEL_RIM */";

/**
 * Injects a 0-draw-call Fresnel silhouette rim via MeshStandardMaterial.onBeforeCompile
 * (FPS-LIke R534 + MOBA 5v5 hero cluster readability). Separates overlapping 3P/top-down
 * character silhouettes using world-up normal masking:
 *   pow(1.0 - abs(dot(N, V)), rimPower) * smoothstep(yMin, yMax, worldNy)
 */
export function patchSilhouetteFresnelRim(
  material,
  {
    rimColor = [0.76, 0.86, 1.0],
    intensity = 0.42,
    rimPower = 3.0,
    yMin = -0.25,
    yMax = 0.55,
    cacheTag = "default",
    useUniformRimColor = false,
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object") {
    return { ok: false, patched: false, alreadyPatched: false, issues: ["missing_material"] };
  }
  const colorArr = Array.isArray(rimColor) && rimColor.length === 3 ? rimColor.map(Number) : null;
  if (!colorArr || colorArr.some((c) => !Number.isFinite(c) || c < 0 || c > 2)) {
    issues.push("invalid_rim_color");
  }
  const inten = Number(intensity);
  if (!Number.isFinite(inten) || inten <= 0 || inten > 1.5) {
    issues.push("invalid_rim_intensity");
  }
  const pwr = Number(rimPower);
  if (!Number.isFinite(pwr) || pwr < 1.0 || pwr > 8.0) {
    issues.push("invalid_rim_power");
  }
  const nyMin = Number(yMin);
  const nyMax = Number(yMax);
  if (!Number.isFinite(nyMin) || !Number.isFinite(nyMax) || nyMin >= nyMax) {
    issues.push("invalid_normal_y_window");
  }
  if (issues.length > 0) {
    return { ok: false, patched: false, alreadyPatched: false, issues };
  }

  material.userData = material.userData || {};
  if (material.userData.gameBSilhouetteRimPatched) {
    const prevColor = Array.isArray(material.userData.gameBSilhouetteRimColor)
      ? material.userData.gameBSilhouetteRimColor
      : null;
    const colorDiffers =
      prevColor &&
      (Math.abs(prevColor[0] - colorArr[0]) > 1e-3 ||
        Math.abs(prevColor[1] - colorArr[1]) > 1e-3 ||
        Math.abs(prevColor[2] - colorArr[2]) > 1e-3);
    if (colorDiffers && !material.userData.gameBSilhouetteRimUniform) {
      return {
        ok: false,
        patched: false,
        alreadyPatched: true,
        rimColor: prevColor,
        requestedRimColor: colorArr,
        cacheKeySuffix: material.userData.gameBSilhouetteRimKey || `game_b_silhouette_rim_v1_${cacheTag}`,
        issues: ["shared_material_rim_color_collision"],
      };
    }
    if (material.userData.gameBSilhouetteRimUniform) {
      const uVal = material.userData.gameBSilhouetteRimUniform.value;
      if (uVal && typeof uVal.set === "function") uVal.set(colorArr[0], colorArr[1], colorArr[2]);
      else material.userData.gameBSilhouetteRimUniform.value = { x: colorArr[0], y: colorArr[1], z: colorArr[2] };
      material.userData.gameBSilhouetteRimColor = colorArr.slice();
    }
    return {
      ok: true,
      patched: false,
      alreadyPatched: true,
      rimColor: colorArr,
      intensity: inten,
      rimPower: pwr,
      yMin: nyMin,
      yMax: nyMax,
      useUniformRimColor: Boolean(material.userData.gameBSilhouetteRimUniform),
      rimUniform: material.userData.gameBSilhouetteRimUniform || null,
      cacheKeySuffix: material.userData.gameBSilhouetteRimKey || `game_b_silhouette_rim_v1_${cacheTag}`,
      issues: [],
    };
  }

  const rStr = colorArr[0].toFixed(4);
  const gStr = colorArr[1].toFixed(4);
  const bStr = colorArr[2].toFixed(4);
  const intenStr = inten.toFixed(4);
  const pwrStr = pwr.toFixed(4);
  const yMinStr = nyMin.toFixed(4);
  const yMaxStr = nyMax.toFixed(4);
  const safeTag = String(cacheTag).replace(/[^a-zA-Z0-9_-]/g, "") || "default";
  const cacheKeySuffix = useUniformRimColor
    ? `game_b_silhouette_rim_uniform_v1_${safeTag}`
    : `game_b_silhouette_rim_v1_${safeTag}`;
  const rimUniform = useUniformRimColor ? { value: { x: colorArr[0], y: colorArr[1], z: colorArr[2] } } : null;

  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = function (shader, renderer) {
    if (typeof prevCompile === "function") prevCompile.call(this, shader, renderer);
    const activeUniform = this?.userData?.gameBSilhouetteRimUniform || rimUniform;
    if (activeUniform) {
      shader.uniforms = shader.uniforms || {};
      shader.uniforms.uGameBRimColor = activeUniform;
    }
    if (!shader.vertexShader.includes("varying float vGameBRimWorldNy;")) {
      shader.vertexShader = shader.vertexShader.replace(
        "#include <common>",
        "#include <common>\nvarying float vGameBRimWorldNy;",
      );
      if (shader.vertexShader.includes("#include <defaultnormal_vertex>")) {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <defaultnormal_vertex>",
          "#include <defaultnormal_vertex>\nvGameBRimWorldNy = normalize(inverseTransformDirection(transformedNormal, viewMatrix)).y;",
        );
      } else {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <beginnormal_vertex>",
          "#include <beginnormal_vertex>\nvGameBRimWorldNy = normalize(mat3(modelMatrix) * objectNormal).y;",
        );
      }
    }
    if (!shader.fragmentShader.includes(SILHOUETTE_RIM_MARKER)) {
      const uniformDecl = rimUniform ? "\nuniform vec3 uGameBRimColor;" : "";
      const colorExpr = rimUniform ? "uGameBRimColor" : `vec3(${rStr}, ${gStr}, ${bStr})`;
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <common>",
        `#include <common>\n${SILHOUETTE_RIM_MARKER}\nvarying float vGameBRimWorldNy;${uniformDecl}`,
      );
      const rimSnippet = [
        "{",
        "  vec3 gbRimN = normalize(normal);",
        "  vec3 gbRimV = normalize(vViewPosition);",
        `  float gbRimF = pow(clamp(1.0 - abs(dot(gbRimN, gbRimV)), 0.0, 1.0), ${pwrStr});`,
        `  float gbRimUp = smoothstep(${yMinStr}, ${yMaxStr}, vGameBRimWorldNy);`,
        `  gl_FragColor.rgb += ${colorExpr} * (gbRimF * gbRimUp * ${intenStr});`,
        "}",
        "#include <dithering_fragment>",
      ].join("\n");
      if (shader.fragmentShader.includes("#include <dithering_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace("#include <dithering_fragment>", rimSnippet);
      } else {
        shader.fragmentShader = shader.fragmentShader.replace(/}\s*$/, `${rimSnippet}\n}`);
      }
    }
  };
  appendCacheKey(material, cacheKeySuffix);
  material.needsUpdate = true;
  material.userData.gameBSilhouetteRimPatched = true;
  material.userData.gameBSilhouetteRimKey = cacheKeySuffix;
  material.userData.gameBSilhouetteRimColor = colorArr.slice();
  if (rimUniform) material.userData.gameBSilhouetteRimUniform = rimUniform;

  return {
    ok: true,
    patched: true,
    alreadyPatched: false,
    rimColor: colorArr,
    intensity: inten,
    rimPower: pwr,
    yMin: nyMin,
    yMax: nyMax,
    useUniformRimColor: Boolean(rimUniform),
    rimUniform,
    cacheKeySuffix,
    issues: [],
  };
}

/**
 * R742 / R758 (absorbs FPS-LIke R633 SwiftShader recompile storm & MOBA-Like R676
 * Material.clone() JSON.parse(JSON.stringify(userData)) THREE.Color prototype stripping):
 * Clones an already-patched `useUniformRimColor: true` template material with an
 * independent per-clone `uGameBRimColor` uniform (and optional per-clone `rimStrength`)
 * while preserving the exact shared `onBeforeCompile` + `customProgramCacheKey` and
 * leaving `clone.needsUpdate = false` (+0 DC, 0 extra shader programs).
 * Accepts `[r, g, b]`, `{ r, g, b }` / `THREE.Color`, or 24-bit integer hex (`0xffe69c`).
 * When given a `THREE.Color` or `opts.ColorCtor`, allocates a fresh `Color` instance
 * so `Material.clone()`'s JSON deep-copy never strips `THREE.Color` prototypes.
 */
export function cloneUniformRimMaterial(templateMaterial, rimColor, opts = {}) {
  if (!templateMaterial || typeof templateMaterial !== "object" || typeof templateMaterial.clone !== "function") {
    return { ok: false, material: null, issues: ["invalid_template_material"] };
  }
  if (!templateMaterial.userData?.gameBSilhouetteRimPatched || !templateMaterial.userData?.gameBSilhouetteRimUniform) {
    return { ok: false, material: null, issues: ["template_missing_uniform_rim_patch"] };
  }
  let colorArr = null;
  let detectedColorCtor = typeof opts?.ColorCtor === "function" ? opts.ColorCtor : null;
  if (Array.isArray(rimColor) && rimColor.length === 3) {
    colorArr = rimColor.map(Number);
  } else if (typeof rimColor === "number" && Number.isInteger(rimColor) && rimColor >= 0 && rimColor <= 0xffffff) {
    colorArr = [((rimColor >> 16) & 0xff) / 255, ((rimColor >> 8) & 0xff) / 255, (rimColor & 0xff) / 255];
  } else if (rimColor && typeof rimColor === "object" && "r" in rimColor && "g" in rimColor && "b" in rimColor) {
    colorArr = [Number(rimColor.r), Number(rimColor.g), Number(rimColor.b)];
    if (!detectedColorCtor && rimColor.isColor === true && typeof rimColor.constructor === "function") {
      detectedColorCtor = rimColor.constructor;
    }
  }
  if (!colorArr || colorArr.some((c) => !Number.isFinite(c) || c < 0 || c > 2)) {
    return { ok: false, material: null, issues: ["invalid_rim_color"] };
  }
  let rimStrength = null;
  if (opts && opts.rimStrength !== undefined) {
    const s = Number(opts.rimStrength);
    if (!Number.isFinite(s) || s <= 0 || s > 4) {
      return { ok: false, material: null, issues: ["invalid_rim_strength"] };
    }
    rimStrength = s;
  }
  const cloned = templateMaterial.clone();
  const initialVersion = Number.isFinite(cloned.version) ? cloned.version : 0;
  cloned.userData = { ...(cloned.userData || {}) };
  let uniformColorVal = { x: colorArr[0], y: colorArr[1], z: colorArr[2] };
  let rehydratedColorPrototype = false;
  if (detectedColorCtor) {
    const freshColor = new detectedColorCtor();
    if (typeof freshColor.setRGB === "function") {
      freshColor.setRGB(colorArr[0], colorArr[1], colorArr[2]);
    } else {
      freshColor.r = colorArr[0];
      freshColor.g = colorArr[1];
      freshColor.b = colorArr[2];
    }
    uniformColorVal = freshColor;
    rehydratedColorPrototype = true;
  }
  const clonedUniform = { value: uniformColorVal };
  cloned.userData.gameBSilhouetteRimPatched = true;
  cloned.userData.gameBSilhouetteRimKey = templateMaterial.userData.gameBSilhouetteRimKey;
  cloned.userData.gameBSilhouetteRimColor = colorArr.slice();
  cloned.userData.gameBSilhouetteRimUniform = clonedUniform;
  let rimStrengthUniform = null;
  if (rimStrength !== null) {
    rimStrengthUniform = { value: rimStrength };
    cloned.userData.gameBSilhouetteRimStrengthUniform = rimStrengthUniform;
  }
  cloned.onBeforeCompile = templateMaterial.onBeforeCompile;
  cloned.customProgramCacheKey = templateMaterial.customProgramCacheKey;
  const finalVersion = Number.isFinite(cloned.version) ? cloned.version : 0;
  return {
    ok: true,
    material: cloned,
    rimColor: colorArr,
    rimUniform: clonedUniform,
    rimStrength,
    rimStrengthUniform,
    rehydratedColorPrototype,
    needsUpdateTriggered: finalVersion > initialVersion || cloned.needsUpdate === true,
    cacheKeySuffix: cloned.userData.gameBSilhouetteRimKey,
    issues: [],
  };
}

/**
 * R742 (absorbs Star-Rush-Reborn R634 live auto-quality low-tier dark15=19.89% crush):
 * Enforces minimum ambient/hemisphere lighting floors whenever auto-quality degrades
 * to `low` tier or disables real-time shadows so shaded panels never crush into dark15>=10%.
 */
export function computeLowTierLightingFloor({
  tier = "high",
  ambientIntensity = 0.2,
  hemiIntensity = 0.4,
  shadowEnabled = true,
  minLowAmbient = 0.38,
  minLowHemi = 0.55,
} = {}) {
  const normTier = String(tier || "").trim().toLowerCase();
  const validTiers = new Set(["high", "medium", "low"]);
  const amb = Number(ambientIntensity);
  const hemi = Number(hemiIntensity);
  const ambFloor = Number(minLowAmbient);
  const hemiFloor = Number(minLowHemi);
  const issues = [];
  if (!validTiers.has(normTier)) issues.push("invalid_quality_tier");
  if (!Number.isFinite(amb) || amb < 0 || amb > 5) issues.push("invalid_ambient_intensity");
  if (!Number.isFinite(hemi) || hemi < 0 || hemi > 5) issues.push("invalid_hemi_intensity");
  if (!Number.isFinite(ambFloor) || ambFloor < 0 || !Number.isFinite(hemiFloor) || hemiFloor < 0) {
    issues.push("invalid_floor_bounds");
  }
  if (issues.length > 0) {
    return { ok: false, boosted: false, issues };
  }
  const needsFloor = normTier === "low" || shadowEnabled === false;
  const effectiveAmbient = needsFloor ? Math.max(amb, ambFloor) : amb;
  const effectiveHemi = needsFloor ? Math.max(hemi, hemiFloor) : hemi;
  return {
    ok: true,
    tier: normTier,
    shadowEnabled: Boolean(shadowEnabled),
    boosted: effectiveAmbient > amb || effectiveHemi > hemi,
    ambientIntensity: Number(effectiveAmbient.toFixed(3)),
    hemiIntensity: Number(effectiveHemi.toFixed(3)),
    issues: [],
  };
}

function hashActorIdToUnit(actorId) {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < actorId.length; i++) {
    h ^= actorId.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return (h >>> 0) / 4294967296;
}

/**
 * Deterministic actorId stride phase-desync & world-velocity forward/strafe locomotion helper
 * (FPS-LIke R534: breaks synchronized robot march on overlapping 3P operators with 0 sim hash drift).
 */
export function computePhaseDesyncedLocomotion(
  actorId,
  worldVel,
  facingForward,
  { timeSec = 0, strideFreqHz = 2.15, maxSpeed = 6.0, idleSpeedThreshold = 0.15 } = {},
) {
  const issues = [];
  if (typeof actorId !== "string" || actorId.trim().length === 0) {
    issues.push("missing_actor_id");
  }
  const vx = Number(worldVel?.x ?? (Array.isArray(worldVel) ? worldVel[0] : NaN));
  const vz = Number(worldVel?.z ?? (Array.isArray(worldVel) ? worldVel[2] : NaN));
  if (!Number.isFinite(vx) || !Number.isFinite(vz)) {
    issues.push("invalid_world_velocity");
  }
  const fx = Number(facingForward?.x ?? (Array.isArray(facingForward) ? facingForward[0] : NaN));
  const fz = Number(facingForward?.z ?? (Array.isArray(facingForward) ? facingForward[2] : NaN));
  const fLen = Math.hypot(fx, fz);
  if (!Number.isFinite(fx) || !Number.isFinite(fz) || fLen < 1e-5) {
    issues.push("invalid_facing_forward");
  }
  const maxSpd = Number(maxSpeed);
  if (!Number.isFinite(maxSpd) || maxSpd <= 0) {
    issues.push("invalid_max_speed");
  }
  if (issues.length > 0) {
    return { ok: false, issues };
  }

  const nfx = fx / fLen;
  const nfz = fz / fLen;
  // Right-handed Y-up: right = forward x up = (-nfz, 0, nfx)
  const rrx = -nfz;
  const rrz = nfx;

  const planarSpeed = Math.hypot(vx, vz);
  const fwdSpeed = vx * nfx + vz * nfz;
  const strafeSpeed = vx * rrx + vz * rrz;
  const phaseOffsetRad = hashActorIdToUnit(actorId.trim()) * Math.PI * 2;
  const strideBlend = planarSpeed <= idleSpeedThreshold ? 0 : Math.min(1, planarSpeed / maxSpd);
  const stance = strideBlend === 0 ? "athletic_combat_idle" : Math.abs(strafeSpeed) > Math.abs(fwdSpeed) ? "strafe_move" : "forward_move";
  const gaitPhaseRad = (Number(timeSec) * Number(strideFreqHz) * Math.PI * 2 + phaseOffsetRad) % (Math.PI * 2);

  return {
    ok: true,
    actorId: actorId.trim(),
    phaseOffsetRad: Number(phaseOffsetRad.toFixed(6)),
    gaitPhaseRad: Number((gaitPhaseRad < 0 ? gaitPhaseRad + Math.PI * 2 : gaitPhaseRad).toFixed(6)),
    planarSpeed: Number(planarSpeed.toFixed(4)),
    fwdSpeed: Number(fwdSpeed.toFixed(4)),
    strafeSpeed: Number(strafeSpeed.toFixed(4)),
    fwdRatio: Number((planarSpeed > 1e-5 ? fwdSpeed / planarSpeed : 0).toFixed(4)),
    strafeRatio: Number((planarSpeed > 1e-5 ? strafeSpeed / planarSpeed : 0).toFixed(4)),
    stance,
    strideBlend: Number(strideBlend.toFixed(4)),
    issues: [],
  };
}

/**
 * Zero-draw-call, zero-extra-light 1P viewmodel muzzle-flash warm bounce illumination
 * (FPS-LIke R537: 0xff9a3c, emissiveIntensity = flash * 0.42, strictly restored at rest).
 */
export function applyZeroDcMuzzleFlashBounce(
  materials,
  flashIntensity,
  {
    colorHex = 0xff9a3c,
    maxGain = 0.42,
    restEpsilon = 1e-4,
    anodizedSidearmPreset = false,
    anodizedNamePattern = /(?:^|[_-])(p9|rx24|sidearm|receiver|slide|anodized|metal)(?:[_-]|$)/i,
    anodizedEnvMapIntensity = 5.45,
    sandstoneBounceGain = 0.08,
    chamferFresnelStrength = 0.14,
  } = {},
) {
  const issues = [];
  const matList = Array.isArray(materials) ? materials.filter((m) => m && typeof m === "object") : [];
  if (matList.length === 0) {
    issues.push("missing_materials");
  }
  const rawFlash = Number(flashIntensity);
  if (!Number.isFinite(rawFlash)) {
    issues.push("invalid_flash_intensity");
  }
  const gain = Number(maxGain);
  if (!Number.isFinite(gain) || gain <= 0 || gain > 1.2) {
    issues.push("invalid_bounce_gain");
  }
  const envTarget = Number(anodizedEnvMapIntensity);
  const floorBounce = Number(sandstoneBounceGain);
  const chamferFresnel = Number(chamferFresnelStrength);
  if (
    anodizedSidearmPreset &&
    (!Number.isFinite(envTarget) ||
      envTarget <= 0 ||
      envTarget > 8 ||
      !Number.isFinite(floorBounce) ||
      floorBounce < 0 ||
      floorBounce > 0.4 ||
      !Number.isFinite(chamferFresnel) ||
      chamferFresnel < 0 ||
      chamferFresnel > 0.5)
  ) {
    issues.push("invalid_anodized_viewmodel_opts");
  }
  if (issues.length > 0) {
    return {
      ok: false,
      updatedCount: 0,
      anodizedCalibratedCount: 0,
      active: false,
      appliedIntensity: 0,
      extraDrawCalls: 0,
      extraLights: 0,
      issues,
    };
  }

  const flash = Math.max(0, Math.min(1, rawFlash));
  const active = flash > restEpsilon;
  const appliedIntensity = active ? Number((flash * gain).toFixed(4)) : 0;
  let anodizedCalibratedCount = 0;

  for (const mat of matList) {
    mat.userData = mat.userData || {};
    if (!mat.userData.gameBBaseEmissive) {
      mat.userData.gameBBaseEmissive = {
        emissiveHex: typeof mat.emissive?.getHex === "function" ? mat.emissive.getHex() : 0x000000,
        emissiveIntensity: Number.isFinite(Number(mat.emissiveIntensity)) ? Number(mat.emissiveIntensity) : 0,
      };
    }
    if (anodizedSidearmPreset) {
      const matName = String(mat.name || "");
      const isAnodized =
        mat.userData.isMetalOrAnodized === true ||
        (anodizedNamePattern instanceof RegExp && anodizedNamePattern.test(matName));
      if (isAnodized) {
        const curEnv = Number.isFinite(Number(mat.envMapIntensity)) ? Number(mat.envMapIntensity) : 0;
        if (curEnv < envTarget) {
          mat.envMapIntensity = envTarget;
        }
        mat.userData.fpViewmodelBounceV2 = {
          applied: true,
          anodizedEnvMapIntensity: mat.envMapIntensity,
          sandstoneBounceGain: floorBounce,
          chamferFresnelStrength: chamferFresnel,
        };
        anodizedCalibratedCount += 1;
      }
    }
    if (active) {
      if (typeof mat.emissive?.setHex === "function") {
        mat.emissive.setHex(colorHex);
      }
      mat.emissiveIntensity = appliedIntensity;
    } else {
      const base = mat.userData.gameBBaseEmissive;
      if (typeof mat.emissive?.setHex === "function") {
        mat.emissive.setHex(base.emissiveHex);
      }
      // Three.js MeshStandardMaterial defaults to emissive=0x000000 with emissiveIntensity=1;
      // force 0 at rest for non-emissive base materials while preserving genuine emissive sights.
      mat.emissiveIntensity = base.emissiveHex === 0x000000 ? 0 : base.emissiveIntensity;
    }
  }

  return {
    ok: true,
    updatedCount: matList.length,
    anodizedCalibratedCount,
    active,
    appliedIntensity,
    colorHex,
    extraDrawCalls: 0,
    extraLights: 0,
    issues: [],
  };
}

/**
 * Zero-draw-call physical pearl clearcoat iridescence configuration for hero vehicles
 * (Star-Rush-Reborn R520: MeshPhysicalMaterial iridescence=0.24 within non-oil-slick bounds).
 */
export function configurePhysicalClearcoatIridescence(
  material,
  {
    clearcoat = 1.0,
    clearcoatRoughness = 0.08,
    iridescence = 0.24,
    iridescenceIOR = 1.3,
    iridescenceThicknessRange = [180, 420],
    maxIridescence = 0.5,
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object") {
    return { ok: false, extraDrawCalls: 0, issues: ["missing_material"] };
  }
  const isPhysical = Boolean(material.isMeshPhysicalMaterial) || typeof material.iridescence === "number";
  if (!isPhysical) {
    issues.push("requires_mesh_physical_material");
  }
  const cc = Number(clearcoat);
  if (!Number.isFinite(cc) || cc < 0 || cc > 1) {
    issues.push("invalid_clearcoat");
  }
  const ccr = Number(clearcoatRoughness);
  if (!Number.isFinite(ccr) || ccr < 0.02 || ccr > 0.5) {
    issues.push("invalid_clearcoat_roughness");
  }
  const irid = Number(iridescence);
  if (!Number.isFinite(irid) || irid <= 0 || irid > Number(maxIridescence)) {
    issues.push("iridescence_out_of_budget");
  }
  const ior = Number(iridescenceIOR);
  if (!Number.isFinite(ior) || ior < 1.0 || ior > 2.33) {
    issues.push("invalid_iridescence_ior");
  }
  const rangeOk =
    Array.isArray(iridescenceThicknessRange) &&
    iridescenceThicknessRange.length === 2 &&
    Number.isFinite(Number(iridescenceThicknessRange[0])) &&
    Number.isFinite(Number(iridescenceThicknessRange[1])) &&
    Number(iridescenceThicknessRange[0]) >= 50 &&
    Number(iridescenceThicknessRange[0]) < Number(iridescenceThicknessRange[1]) &&
    Number(iridescenceThicknessRange[1]) <= 1200;
  if (!rangeOk) {
    issues.push("invalid_iridescence_thickness_range");
  }
  if (issues.length > 0) {
    return { ok: false, extraDrawCalls: 0, issues };
  }

  const thickRange = [Number(iridescenceThicknessRange[0]), Number(iridescenceThicknessRange[1])];
  material.clearcoat = cc;
  material.clearcoatRoughness = ccr;
  material.iridescence = irid;
  material.iridescenceIOR = ior;
  material.iridescenceThicknessRange = thickRange;
  material.needsUpdate = true;

  return {
    ok: true,
    extraDrawCalls: 0,
    clearcoat: cc,
    clearcoatRoughness: ccr,
    iridescence: irid,
    iridescenceIOR: ior,
    iridescenceThicknessRange: thickRange,
    issues: [],
  };
}

/**
 * Zero-DrawCall object-space arcane/ember dissolve onBeforeCompile patch
 * (absorbed from MOBA-Like R552: 0 extra DrawCalls, compatible with SkinnedMesh,
 * vertexColors=true Cycles COLOR_0 AO, and chained patchSilhouetteFresnelRim).
 */
export function patchZeroDcEmberDissolve(
  material,
  {
    initialProgress = 0.0,
    edgeColor = [1.45, 0.58, 0.16],
    edgeWidth = 0.11,
    noiseScale = 4.2,
    cacheTag = "default",
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object") {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, issues: ["missing_material"] };
  }
  const prog = Number(initialProgress);
  if (!Number.isFinite(prog) || prog < 0 || prog > 1) {
    issues.push("invalid_dissolve_progress");
  }
  const colorArr = Array.isArray(edgeColor) && edgeColor.length === 3 ? edgeColor.map(Number) : null;
  if (!colorArr || colorArr.some((c) => !Number.isFinite(c) || c < 0 || c > 4)) {
    issues.push("invalid_edge_color");
  }
  const width = Number(edgeWidth);
  if (!Number.isFinite(width) || width < 0.02 || width > 0.35) {
    issues.push("invalid_edge_width");
  }
  const scale = Number(noiseScale);
  if (!Number.isFinite(scale) || scale < 0.5 || scale > 30) {
    issues.push("invalid_noise_scale");
  }
  if (issues.length > 0) {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, issues };
  }

  material.userData = material.userData || {};
  if (material.userData.gameBEmberDissolvePatched && material.userData.gameBEmberDissolveHandle) {
    return {
      ...material.userData.gameBEmberDissolveHandle,
      patched: false,
      alreadyPatched: true,
    };
  }

  const uAaaDissolve = { value: prog };
  const uAaaDissolveEdgeColor = { value: { x: colorArr[0], y: colorArr[1], z: colorArr[2] } };
  const uAaaDissolveEdgeWidth = { value: width };
  const uAaaDissolveScale = { value: scale };
  const cacheKeySuffix = `game_b_ember_dissolve_v1_${String(cacheTag).replace(/[^a-zA-Z0-9_-]/g, "") || "default"}`;

  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === "function") prevCompile(shader, renderer);
    shader.uniforms = shader.uniforms || {};
    shader.uniforms.uAaaDissolve = uAaaDissolve;
    shader.uniforms.uAaaDissolveEdgeColor = uAaaDissolveEdgeColor;
    shader.uniforms.uAaaDissolveEdgeWidth = uAaaDissolveEdgeWidth;
    shader.uniforms.uAaaDissolveScale = uAaaDissolveScale;

    if (!shader.vertexShader.includes("varying vec3 vAaaDissolvePos;")) {
      shader.vertexShader = shader.vertexShader.replace(
        "#include <common>",
        "#include <common>\nvarying vec3 vAaaDissolvePos;",
      );
      if (shader.vertexShader.includes("#include <begin_vertex>")) {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <begin_vertex>",
          "#include <begin_vertex>\nvAaaDissolvePos = position;",
        );
      } else {
        shader.vertexShader = shader.vertexShader.replace(
          /}\s*$/,
          "vAaaDissolvePos = position;\n}",
        );
      }
    }

    if (!shader.fragmentShader.includes(EMBER_DISSOLVE_MARKER)) {
      const fragHeader = [
        "#include <common>",
        EMBER_DISSOLVE_MARKER,
        "uniform float uAaaDissolve;",
        "uniform vec3 uAaaDissolveEdgeColor;",
        "uniform float uAaaDissolveEdgeWidth;",
        "uniform float uAaaDissolveScale;",
        "varying vec3 vAaaDissolvePos;",
        "float aaaDissolveNoise(vec3 p) {",
        "  vec3 s1 = sin(p * 1.7 + vec3(0.3, 1.1, 2.3));",
        "  vec3 s2 = cos(p.yzx * 3.1 + vec3(1.9, 0.7, 0.4));",
        "  return fract(dot(s1 * s2, vec3(12.9898, 78.233, 37.719)) * 0.5 + 0.5);",
        "}",
      ].join("\n");
      shader.fragmentShader = shader.fragmentShader.replace("#include <common>", fragHeader);

      const dissolveSnippet = [
        "if (uAaaDissolve > 0.001) {",
        "  float gbDissolveN = aaaDissolveNoise(vAaaDissolvePos * uAaaDissolveScale);",
        "  if (gbDissolveN < uAaaDissolve) discard;",
        "  float gbDissolveEdge = 1.0 - smoothstep(0.0, uAaaDissolveEdgeWidth, gbDissolveN - uAaaDissolve);",
        "  float gbDissolveFade = 1.0 - smoothstep(0.92, 1.0, uAaaDissolve);",
        "  gl_FragColor.rgb += uAaaDissolveEdgeColor * (gbDissolveEdge * gbDissolveFade);",
        "}",
      ].join("\n");

      if (shader.fragmentShader.includes("#include <tonemapping_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <tonemapping_fragment>",
          `${dissolveSnippet}\n#include <tonemapping_fragment>`,
        );
      } else if (shader.fragmentShader.includes("#include <dithering_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <dithering_fragment>",
          `${dissolveSnippet}\n#include <dithering_fragment>`,
        );
      } else {
        shader.fragmentShader = shader.fragmentShader.replace(/}\s*$/, `${dissolveSnippet}\n}`);
      }
    }
  };

  appendCacheKey(material, cacheKeySuffix);
  material.needsUpdate = true;
  const setProgress = (nextVal) => {
    const v = Number(nextVal);
    if (!Number.isFinite(v)) return false;
    uAaaDissolve.value = Math.min(1, Math.max(0, v));
    return true;
  };
  const handle = {
    ok: true,
    patched: true,
    alreadyPatched: false,
    extraDrawCalls: 0,
    uniforms: { uAaaDissolve, uAaaDissolveEdgeColor, uAaaDissolveEdgeWidth, uAaaDissolveScale },
    setProgress,
    cacheKeySuffix,
    issues: [],
  };
  material.userData.gameBEmberDissolvePatched = true;
  material.userData.gameBEmberDissolveHandle = handle;
  return handle;
}

const CONTACT_AO_STANCE_PRESETS = Object.freeze({
  standing: Object.freeze({ scaleX: 0.78, scaleZ: 0.66, forwardShift: 0.0 }),
  crouching: Object.freeze({ scaleX: 0.90, scaleZ: 0.80, forwardShift: 0.0 }),
  prone: Object.freeze({ scaleX: 0.92, scaleZ: 1.28, forwardShift: 0.34 }),
});

/**
 * Single-draw-call InstancedMesh ground contact AO shadow pool for 3P characters / heroes / props
 * (FPS-LIke R543: MAX=16, Gaussian+smoothstep ShaderMaterial, alpha<=0.54, depthWrite:false,
 * polygonOffset:-1, castShadow/receiveShadow:false, 0 per-frame heap allocations, stance/prone shift).
 */
export function createInstancedGroundContactAoPool(
  THREE,
  {
    maxInstances = 16,
    maxAlpha = 0.54,
    yOffset = 0.014,
    colorHex = 0x16120e,
    maxBlueToRedRatio = null,
    polygonOffsetFactor = -1,
    polygonOffsetUnits = -1,
  } = {},
) {
  const issues = [];
  const requiredCtors = ["PlaneGeometry", "ShaderMaterial", "InstancedMesh", "Matrix4", "Vector3", "Quaternion", "Euler"];
  if (!THREE || typeof THREE !== "object") {
    issues.push("missing_three_namespace");
  } else {
    for (const key of requiredCtors) {
      if (typeof THREE[key] !== "function") {
        issues.push(`missing_three_${key}`);
      }
    }
  }
  const cap = Number(maxInstances);
  if (!Number.isInteger(cap) || cap < 1 || cap > 256) {
    issues.push("invalid_max_instances");
  }
  const alpha = Number(maxAlpha);
  if (!Number.isFinite(alpha) || alpha <= 0 || alpha > 0.75) {
    issues.push("invalid_max_alpha");
  }
  const yOff = Number(yOffset);
  if (!Number.isFinite(yOff) || yOff < 0 || yOff > 0.1) {
    issues.push("invalid_y_offset");
  }
  if (issues.length > 0) {
    return { ok: false, extraDrawCalls: 0, issues };
  }

  const clampedAlpha = Math.min(0.54, alpha);
  const geometry = new THREE.PlaneGeometry(1, 1);
  if (typeof geometry.rotateX === "function") {
    geometry.rotateX(-Math.PI * 0.5);
  }

  const r = ((colorHex >> 16) & 255) / 255;
  const g = ((colorHex >> 8) & 255) / 255;
  const b = (colorHex & 255) / 255;
  const shadowBlueToRedRatio = Number((b / Math.max(r, 1 / 255)).toFixed(4));
  if (maxBlueToRedRatio !== null && maxBlueToRedRatio !== undefined) {
    const brCap = Number(maxBlueToRedRatio);
    if (!Number.isFinite(brCap) || brCap <= 0) {
      return { ok: false, extraDrawCalls: 0, shadowBlueToRedRatio, issues: ["invalid_max_blue_to_red_ratio"] };
    }
    if (shadowBlueToRedRatio > brCap) {
      return { ok: false, extraDrawCalls: 0, shadowBlueToRedRatio, issues: ["cold_contact_ao_tint"] };
    }
  }

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor,
    polygonOffsetUnits,
    uniforms: {
      uMaxAlpha: { value: clampedAlpha },
      uShadowColor: { value: [r, g, b] },
    },
    vertexShader: [
      "varying vec2 vContactUv;",
      "void main() {",
      "  vContactUv = uv * 2.0 - 1.0;",
      "  #ifdef USE_INSTANCING",
      "    vec4 mvPos = modelViewMatrix * instanceMatrix * vec4(position, 1.0);",
      "  #else",
      "    vec4 mvPos = modelViewMatrix * vec4(position, 1.0);",
      "  #endif",
      "  gl_Position = projectionMatrix * mvPos;",
      "}",
    ].join("\n"),
    fragmentShader: [
      "// GAME_B_INSTANCED_CONTACT_AO_V1",
      "uniform float uMaxAlpha;",
      "uniform vec3 uShadowColor;",
      "varying vec2 vContactUv;",
      "void main() {",
      "  float r2 = dot(vContactUv, vContactUv);",
      "  if (r2 >= 1.0) discard;",
      "  float gauss = exp(-3.2 * r2);",
      "  float edge = 1.0 - smoothstep(0.55, 1.0, sqrt(r2));",
      "  float alpha = clamp(gauss * edge * uMaxAlpha, 0.0, uMaxAlpha);",
      "  if (alpha < 0.004) discard;",
      "  gl_FragColor = vec4(uShadowColor, alpha);",
      "}",
    ].join("\n"),
  });

  const mesh = new THREE.InstancedMesh(geometry, material, cap);
  mesh.count = 0;
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  mesh.frustumCulled = false;
  mesh.userData = mesh.userData || {};
  mesh.userData.noShadow = true;

  // Scratch objects pre-allocated once: 0 heap allocations per frame
  const scratchMat = new THREE.Matrix4();
  const scratchPos = new THREE.Vector3();
  const scratchScale = new THREE.Vector3();
  const scratchQuat = new THREE.Quaternion();
  const scratchEuler = new THREE.Euler(0, 0, 0, "YXZ");

  function updateInstances(entries) {
    if (!Array.isArray(entries)) {
      return { ok: false, activeCount: 0, extraDrawCalls: 1, issues: ["entries_must_be_array"] };
    }
    let idx = 0;
    for (let i = 0; i < entries.length && idx < cap; i++) {
      const e = entries[i];
      if (!e || typeof e !== "object" || e.visible === false) continue;
      const x = Number(e.x ?? 0);
      const y = Number(e.y ?? 0);
      const z = Number(e.z ?? 0);
      const yaw = Number(e.yawRad ?? 0);
      if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z) || !Number.isFinite(yaw)) continue;

      const preset = CONTACT_AO_STANCE_PRESETS[e.stance] || CONTACT_AO_STANCE_PRESETS.standing;
      const sx = Number.isFinite(Number(e.scaleX)) ? Number(e.scaleX) : preset.scaleX;
      const sz = Number.isFinite(Number(e.scaleZ)) ? Number(e.scaleZ) : preset.scaleZ;
      const shift = Number.isFinite(Number(e.forwardShift)) ? Number(e.forwardShift) : preset.forwardShift;

      const wx = x + Math.sin(yaw) * shift;
      const wz = z + Math.cos(yaw) * shift;
      scratchPos.set(wx, y + yOff, wz);
      scratchEuler.set(0, yaw, 0, "YXZ");
      scratchQuat.setFromEuler(scratchEuler);
      scratchScale.set(sx, 1, sz);
      scratchMat.compose(scratchPos, scratchQuat, scratchScale);
      mesh.setMatrixAt(idx, scratchMat);
      idx++;
    }
    mesh.count = idx;
    if (mesh.instanceMatrix) {
      mesh.instanceMatrix.needsUpdate = true;
    }
    return { ok: true, activeCount: idx, extraDrawCalls: 1, issues: [] };
  }

  return {
    ok: true,
    mesh,
    material,
    geometry,
    maxInstances: cap,
    maxAlpha: clampedAlpha,
    shadowBlueToRedRatio,
    extraDrawCalls: 1,
    presets: CONTACT_AO_STANCE_PRESETS,
    updateInstances,
    issues: [],
  };
}

const FRESNEL_HIT_FLASH_MARKER = "/* GAME_B_ZERO_DC_FRESNEL_HIT_FLASH */";

/**
 * Injects a 0-draw-call GPU Fresnel hit-flash impulse via MeshStandardMaterial.onBeforeCompile
 * (MOBA-Like R555: heroDamaged/basicAttackHit -> uAaaHitImpulse with 95ms decay, +0 DC).
 * Chains cleanly with vertexColors=true, patchSilhouetteFresnelRim, and patchZeroDcEmberDissolve.
 */
export function patchZeroDcFresnelHitFlash(
  material,
  {
    flashColor = [1.0, 0.92, 0.78],
    rimPower = 2.4,
    coreMix = 0.35,
    decayMs = 95,
    initialImpulse = 0.0,
    castChargeColor = [0.68, 0.94, 1.0],
    castCrownBias = 0.55,
    initialCastCharge = 0.0,
    cacheTag = "default",
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object") {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, issues: ["missing_material"] };
  }
  const colorArr = Array.isArray(flashColor) && flashColor.length === 3 ? flashColor.map(Number) : null;
  if (!colorArr || colorArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) {
    issues.push("invalid_flash_color");
  }
  const castColorArr = Array.isArray(castChargeColor) && castChargeColor.length === 3 ? castChargeColor.map(Number) : null;
  if (!castColorArr || castColorArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) {
    issues.push("invalid_cast_charge_color");
  }
  const crownBias = Number(castCrownBias);
  if (!Number.isFinite(crownBias) || crownBias < 0 || crownBias > 1) {
    issues.push("invalid_cast_crown_bias");
  }
  const initCast = Number(initialCastCharge);
  if (!Number.isFinite(initCast) || initCast < 0 || initCast > 1) {
    issues.push("invalid_initial_cast_charge");
  }
  const pwr = Number(rimPower);
  if (!Number.isFinite(pwr) || pwr < 1.0 || pwr > 8.0) {
    issues.push("invalid_rim_power");
  }
  const cmix = Number(coreMix);
  if (!Number.isFinite(cmix) || cmix < 0 || cmix > 1) {
    issues.push("invalid_core_mix");
  }
  const dMs = Number(decayMs);
  if (!Number.isFinite(dMs) || dMs < 20 || dMs > 1000) {
    issues.push("invalid_decay_ms");
  }
  const initImp = Number(initialImpulse);
  if (!Number.isFinite(initImp) || initImp < 0 || initImp > 1) {
    issues.push("invalid_initial_impulse");
  }
  if (issues.length > 0) {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, issues };
  }

  material.userData = material.userData || {};
  if (material.userData.gameBHitFlashPatched && material.userData.gameBHitFlashHandle) {
    return {
      ...material.userData.gameBHitFlashHandle,
      patched: false,
      alreadyPatched: true,
    };
  }

  const uAaaHitImpulse = { value: initImp };
  const uAaaHitFlashColor = { value: { x: colorArr[0], y: colorArr[1], z: colorArr[2] } };
  const uAaaHitRimPower = { value: pwr };
  const uAaaHitCoreMix = { value: cmix };
  const uClarityCastCharge = { value: initCast };
  const uClarityCastColor = { value: { x: castColorArr[0], y: castColorArr[1], z: castColorArr[2] } };
  const uClarityCastCrownBias = { value: crownBias };
  const cacheKeySuffix = `game_b_hit_flash_v1_${String(cacheTag).replace(/[^a-zA-Z0-9_-]/g, "") || "default"}`;

  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === "function") prevCompile(shader, renderer);
    shader.uniforms = shader.uniforms || {};
    shader.uniforms.uAaaHitImpulse = uAaaHitImpulse;
    shader.uniforms.uAaaHitFlashColor = uAaaHitFlashColor;
    shader.uniforms.uAaaHitRimPower = uAaaHitRimPower;
    shader.uniforms.uAaaHitCoreMix = uAaaHitCoreMix;
    shader.uniforms.uClarityCastCharge = uClarityCastCharge;
    shader.uniforms.uClarityCastColor = uClarityCastColor;
    shader.uniforms.uClarityCastCrownBias = uClarityCastCrownBias;

    if (!shader.fragmentShader.includes(FRESNEL_HIT_FLASH_MARKER)) {
      const fragHeader = [
        "#include <common>",
        FRESNEL_HIT_FLASH_MARKER,
        "uniform float uAaaHitImpulse;",
        "uniform vec3 uAaaHitFlashColor;",
        "uniform float uAaaHitRimPower;",
        "uniform float uAaaHitCoreMix;",
        "uniform float uClarityCastCharge;",
        "uniform vec3 uClarityCastColor;",
        "uniform float uClarityCastCrownBias;",
      ].join("\n");
      shader.fragmentShader = shader.fragmentShader.replace("#include <common>", fragHeader);

      const flashSnippet = [
        "if (uAaaHitImpulse > 0.001) {",
        "  vec3 gbHitN = normalize(normal);",
        "  vec3 gbHitV = normalize(vViewPosition);",
        "  float gbHitFresnel = pow(1.0 - clamp(abs(dot(gbHitN, gbHitV)), 0.0, 1.0), uAaaHitRimPower);",
        "  gl_FragColor.rgb += uAaaHitFlashColor * (uAaaHitImpulse * mix(uAaaHitCoreMix, 1.0, gbHitFresnel));",
        "}",
        "if (uClarityCastCharge > 0.001) {",
        "  vec3 gbCastN = normalize(normal);",
        "  vec3 gbCastV = normalize(vViewPosition);",
        "  float gbCastFresnel = pow(1.0 - clamp(abs(dot(gbCastN, gbCastV)), 0.0, 1.0), max(1.2, uAaaHitRimPower * 0.85));",
        "  float gbCrownWeight = mix(1.0, smoothstep(-0.15, 0.85, gbCastN.y), uClarityCastCrownBias);",
        "  gl_FragColor.rgb += uClarityCastColor * (uClarityCastCharge * gbCrownWeight * mix(0.22, 1.0, gbCastFresnel));",
        "}",
      ].join("\n");

      if (shader.fragmentShader.includes("#include <tonemapping_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <tonemapping_fragment>",
          `${flashSnippet}\n#include <tonemapping_fragment>`,
        );
      } else if (shader.fragmentShader.includes("#include <dithering_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <dithering_fragment>",
          `${flashSnippet}\n#include <dithering_fragment>`,
        );
      } else {
        shader.fragmentShader = shader.fragmentShader.replace(/}\s*$/, `${flashSnippet}\n}`);
      }
    }
  };

  appendCacheKey(material, cacheKeySuffix);
  material.needsUpdate = true;

  const decaySec = dMs / 1000;
  const trigger = (strength = 1.0) => {
    const s = Number(strength);
    if (!Number.isFinite(s) || s < 0) return false;
    uAaaHitImpulse.value = Math.min(1, Math.max(uAaaHitImpulse.value, s));
    return true;
  };
  const setCastCharge = (strength = 0.0) => {
    const s = Number(strength);
    if (!Number.isFinite(s) || s < 0 || s > 1) return false;
    uClarityCastCharge.value = s;
    return true;
  };
  const update = (dtSec) => {
    const dt = Number(dtSec);
    if (!Number.isFinite(dt) || dt < 0) return false;
    if (uAaaHitImpulse.value > 0) {
      uAaaHitImpulse.value = Math.max(0, uAaaHitImpulse.value - dt / decaySec);
    }
    return true;
  };

  const handle = {
    ok: true,
    patched: true,
    alreadyPatched: false,
    extraDrawCalls: 0,
    decayMs: dMs,
    uniforms: {
      uAaaHitImpulse,
      uAaaHitFlashColor,
      uAaaHitRimPower,
      uAaaHitCoreMix,
      uClarityCastCharge,
      uClarityCastColor,
      uClarityCastCrownBias,
    },
    trigger,
    setCastCharge,
    update,
    cacheKeySuffix,
    issues: [],
  };
  material.userData.gameBHitFlashPatched = true;
  material.userData.gameBHitFlashHandle = handle;
  return handle;
}

/**
 * 1-DC Additive Volumetric Fresnel Beacon / Lighthouse Beam ShaderMaterial
 * (Star-Rush-Reborn R526 rotating lighthouse sweep & MOBA-Like R555/R557 Shrine/Skybeam vertical pillar).
 * Zero per-frame heap allocations, depthWrite=false, castShadow/receiveShadow=false.
 */
export function createVolumetricFresnelBeacon(
  THREE,
  {
    mode = "lighthouse_sweep",
    radius = 2.4,
    length = 38.0,
    colorHex = 0xffe2a8,
    intensity = 0.68,
    fresnelPower = 2.2,
    sweepSpeedRad = 0.55,
    radialSegments = 20,
    postTonemapSrgbSafe = false,
  } = {},
) {
  const issues = [];
  if (!THREE || typeof THREE !== "object") {
    issues.push("missing_three_namespace");
  } else {
    for (const key of ["CylinderGeometry", "ShaderMaterial", "Mesh"]) {
      if (typeof THREE[key] !== "function") {
        issues.push(`missing_three_${key}`);
      }
    }
  }
  if (mode !== "lighthouse_sweep" && mode !== "vertical_pillar") {
    issues.push("invalid_beacon_mode");
  }
  const rad = Number(radius);
  if (!Number.isFinite(rad) || rad <= 0 || rad > 60) {
    issues.push("invalid_radius");
  }
  const len = Number(length);
  if (!Number.isFinite(len) || len <= 0 || len > 400) {
    issues.push("invalid_length");
  }
  const inten = Number(intensity);
  if (!Number.isFinite(inten) || inten <= 0 || inten > 4.0) {
    issues.push("invalid_intensity");
  }
  const fPow = Number(fresnelPower);
  if (!Number.isFinite(fPow) || fPow < 1.0 || fPow > 8.0) {
    issues.push("invalid_fresnel_power");
  }
  const segs = Number(radialSegments);
  if (!Number.isInteger(segs) || segs < 8 || segs > 64) {
    issues.push("invalid_radial_segments");
  }
  const speed = Number(sweepSpeedRad);
  if (!Number.isFinite(speed)) {
    issues.push("invalid_sweep_speed");
  }
  if (typeof postTonemapSrgbSafe !== "boolean") {
    issues.push("invalid_post_tonemap_srgb_safe");
  }
  if (issues.length > 0) {
    return { ok: false, extraDrawCalls: 0, issues };
  }

  const topRadius = mode === "lighthouse_sweep" ? Math.max(0.12, rad * 0.08) : rad * 0.72;
  const geometry = new THREE.CylinderGeometry(topRadius, rad, len, segs, 1, true);
  if (mode === "lighthouse_sweep") {
    if (typeof geometry.translate === "function") geometry.translate(0, -len * 0.5, 0);
    if (typeof geometry.rotateX === "function") geometry.rotateX(Math.PI * 0.5);
  } else if (typeof geometry.translate === "function") {
    geometry.translate(0, len * 0.5, 0);
  }

  const r = ((colorHex >> 16) & 255) / 255;
  const g = ((colorHex >> 8) & 255) / 255;
  const b = (colorHex & 255) / 255;
  const effectiveIntensity = postTonemapSrgbSafe ? Math.min(inten, 1.0) : inten;

  const uniforms = {
    uTime: { value: 0 },
    uColor: { value: [r, g, b] },
    uIntensity: { value: effectiveIntensity },
    uFresnelPower: { value: fPow },
    uIsSweep: { value: mode === "lighthouse_sweep" ? 1.0 : 0.0 },
    uPostTonemapSrgbSafe: { value: postTonemapSrgbSafe ? 1.0 : 0.0 },
  };

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: postTonemapSrgbSafe ? (THREE.NormalBlending ?? 1) : (THREE.AdditiveBlending ?? 2),
    side: THREE.DoubleSide ?? 2,
    uniforms,
    vertexShader: [
      "varying vec2 vBeaconUv;",
      "varying vec3 vBeaconViewNormal;",
      "varying vec3 vBeaconViewPos;",
      "void main() {",
      "  vBeaconUv = uv;",
      "  vec4 mvPos = modelViewMatrix * vec4(position, 1.0);",
      "  vBeaconViewPos = -mvPos.xyz;",
      "  vBeaconViewNormal = normalize(normalMatrix * normal);",
      "  gl_Position = projectionMatrix * mvPos;",
      "}",
    ].join("\n"),
    fragmentShader: [
      "// GAME_B_VOLUMETRIC_FRESNEL_BEACON_V1",
      "uniform float uTime;",
      "uniform vec3 uColor;",
      "uniform float uIntensity;",
      "uniform float uFresnelPower;",
      "uniform float uIsSweep;",
      "uniform float uPostTonemapSrgbSafe;",
      "varying vec2 vBeaconUv;",
      "varying vec3 vBeaconViewNormal;",
      "varying vec3 vBeaconViewPos;",
      "void main() {",
      "  float ndv = abs(dot(normalize(vBeaconViewNormal), normalize(vBeaconViewPos)));",
      "  float softCore = pow(clamp(ndv, 0.0, 1.0), uFresnelPower);",
      "  float axial = uIsSweep > 0.5",
      "    ? smoothstep(0.0, 0.14, vBeaconUv.y) * pow(clamp(vBeaconUv.y, 0.0, 1.0), 1.35)",
      "    : smoothstep(0.0, 0.15, vBeaconUv.y) * (1.0 - smoothstep(0.55, 1.0, vBeaconUv.y));",
      "  float shimmer = 0.92 + 0.08 * sin(uTime * 2.4 + vBeaconUv.y * 8.0);",
      "  float alpha = clamp(softCore * axial * uIntensity * shimmer, 0.0, 1.0);",
      "  if (alpha < 0.004) discard;",
      "  if (uPostTonemapSrgbSafe > 0.5) {",
      "    gl_FragColor = vec4(clamp(uColor * min(uIntensity, 1.0), 0.0, 1.0), alpha);",
      "  } else {",
      "    gl_FragColor = vec4(uColor * alpha, alpha);",
      "  }",
      "}",
    ].join("\n"),
  });

  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  mesh.userData = mesh.userData || {};
  mesh.userData.noShadow = true;
  mesh.userData.beaconMode = mode;
  mesh.userData.postTonemapSrgbSafe = postTonemapSrgbSafe;

  const update = (dtSec) => {
    const dt = Number(dtSec);
    if (!Number.isFinite(dt) || dt < 0) return false;
    uniforms.uTime.value += dt;
    if (mode === "lighthouse_sweep" && mesh.rotation) {
      mesh.rotation.y += speed * dt;
    }
    return true;
  };

  return {
    ok: true,
    mode,
    postTonemapSrgbSafe,
    mesh,
    material,
    geometry,
    uniforms,
    extraDrawCalls: 1,
    update,
    issues: [],
  };
}

const TACTICAL_RING_MODES = Object.freeze(["beacon_perimeter", "sonar_pulse", "faction_bezel"]);

/**
 * Deterministic simSeconds-driven fwidth() anti-aliased ground tactical ring ShaderMaterial
 * (FPS-LIke R546 beacon/sonar rings + MOBA-Like R558/R560 dark-bezel fwidth faction/player rings).
 * Zero textures, zero per-frame allocations, polygonOffset(-2,-2), depthWrite=false, +1 DC (or +0 DC when replacing flat MeshBasicMaterial).
 */
export function createDeterministicTacticalRingMaterial(
  THREE,
  {
    mode = "beacon_perimeter",
    radius = 1.35,
    ringWidth = 0.08,
    segments = 8,
    primaryColorHex = 0x38d8ff,
    bezelColorHex = 0x10141c,
    hdrGain = 1.65,
    yOffset = 0.02,
    postTonemapSrgbSafe = false,
  } = {},
) {
  const issues = [];
  if (!THREE || typeof THREE !== "object") {
    issues.push("missing_three_namespace");
  } else {
    for (const key of ["PlaneGeometry", "ShaderMaterial", "Mesh"]) {
      if (typeof THREE[key] !== "function") {
        issues.push(`missing_three_${key}`);
      }
    }
  }
  if (!TACTICAL_RING_MODES.includes(mode)) {
    issues.push("invalid_ring_mode");
  }
  const rad = Number(radius);
  if (!Number.isFinite(rad) || rad <= 0 || rad > 60) {
    issues.push("invalid_radius");
  }
  const width = Number(ringWidth);
  if (!Number.isFinite(width) || width <= 0.005 || width > 0.45) {
    issues.push("invalid_ring_width");
  }
  const segs = Number(segments);
  if (!Number.isInteger(segs) || segs < 2 || segs > 32) {
    issues.push("invalid_segments");
  }
  const gain = Number(hdrGain);
  if (!Number.isFinite(gain) || gain <= 0 || gain > 6.0) {
    issues.push("invalid_hdr_gain");
  }
  const yOff = Number(yOffset);
  if (!Number.isFinite(yOff) || yOff < 0 || yOff > 0.5) {
    issues.push("invalid_y_offset");
  }
  if (typeof postTonemapSrgbSafe !== "boolean") {
    issues.push("invalid_post_tonemap_srgb_safe");
  }
  if (issues.length > 0) {
    return { ok: false, extraDrawCalls: 0, issues };
  }

  const geometry = new THREE.PlaneGeometry(rad * 2, rad * 2);
  if (typeof geometry.rotateX === "function") {
    geometry.rotateX(-Math.PI * 0.5);
  }

  const pr = ((primaryColorHex >> 16) & 255) / 255;
  const pg = ((primaryColorHex >> 8) & 255) / 255;
  const pb = (primaryColorHex & 255) / 255;
  const br = ((bezelColorHex >> 16) & 255) / 255;
  const bg = ((bezelColorHex >> 8) & 255) / 255;
  const bb = (bezelColorHex & 255) / 255;

  const modeCode = mode === "beacon_perimeter" ? 0.0 : mode === "sonar_pulse" ? 1.0 : 2.0;
  const effectiveGain = postTonemapSrgbSafe ? Math.min(gain, 1.0) : gain;
  const uniforms = {
    uSimSeconds: { value: 0.0 },
    uPrimaryColor: { value: [pr, pg, pb] },
    uBezelColor: { value: [br, bg, bb] },
    uRingWidth: { value: width },
    uSegments: { value: segs },
    uHdrGain: { value: effectiveGain },
    uMode: { value: modeCode },
    uPostTonemapSrgbSafe: { value: postTonemapSrgbSafe ? 1.0 : 0.0 },
  };

  const isAdditive = !postTonemapSrgbSafe && mode !== "faction_bezel";
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
    blending: isAdditive ? (THREE.AdditiveBlending ?? 2) : (THREE.NormalBlending ?? 1),
    side: THREE.DoubleSide ?? 2,
    uniforms,
    vertexShader: [
      "varying vec2 vRingUv;",
      "void main() {",
      "  vRingUv = uv * 2.0 - 1.0;",
      "  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);",
      "}",
    ].join("\n"),
    fragmentShader: [
      "// GAME_B_DETERMINISTIC_FWIDTH_TACTICAL_RING_V1",
      "uniform float uSimSeconds;",
      "uniform vec3 uPrimaryColor;",
      "uniform vec3 uBezelColor;",
      "uniform float uRingWidth;",
      "uniform float uSegments;",
      "uniform float uHdrGain;",
      "uniform float uMode;",
      "uniform float uPostTonemapSrgbSafe;",
      "varying vec2 vRingUv;",
      "void main() {",
      "  float r = length(vRingUv);",
      "  if (r > 1.0) discard;",
      "  float aa = max(fwidth(r), 0.004);",
      "  float angle = atan(vRingUv.y, vRingUv.x);",
      "  float outerR = 0.94;",
      "  float innerR = max(0.1, outerR - uRingWidth);",
      "  float ringMask = smoothstep(innerR - aa, innerR + aa, r) * (1.0 - smoothstep(outerR - aa, outerR + aa, r));",
      "  if (uMode < 0.5) {",
      "    float seg = sin((angle + uSimSeconds * 0.7) * uSegments);",
      "    float dash = smoothstep(-0.15, 0.25, seg);",
      "    float pulse = 0.82 + 0.18 * sin(uSimSeconds * 3.14159);",
      "    float alpha = clamp(ringMask * mix(0.28, 1.0, dash) * pulse, 0.0, 1.0);",
      "    if (alpha < 0.005) discard;",
      "    if (uPostTonemapSrgbSafe > 0.5) {",
      "      gl_FragColor = vec4(clamp(uPrimaryColor * min(uHdrGain, 1.0), 0.0, 1.0), alpha);",
      "    } else {",
      "      gl_FragColor = vec4(uPrimaryColor * uHdrGain * alpha, alpha);",
      "    }",
      "  } else if (uMode < 1.5) {",
      "    float waveR = fract(uSimSeconds * 0.45) * 0.92 + 0.06;",
      "    float lead = 1.0 - smoothstep(waveR - aa, waveR + aa, r);",
      "    float trail = smoothstep(max(0.0, waveR - uRingWidth * 2.4), waveR, r);",
      "    float alpha = clamp(lead * trail * (1.0 - waveR * 0.65), 0.0, 1.0);",
      "    if (alpha < 0.005) discard;",
      "    if (uPostTonemapSrgbSafe > 0.5) {",
      "      gl_FragColor = vec4(clamp(uPrimaryColor * min(uHdrGain, 1.0), 0.0, 1.0), alpha);",
      "    } else {",
      "      gl_FragColor = vec4(uPrimaryColor * uHdrGain * alpha, alpha);",
      "    }",
      "  } else {",
      "    float bezelOuter = outerR + uRingWidth * 0.45;",
      "    float bezelInner = max(0.05, innerR - uRingWidth * 0.45);",
      "    float bezelMask = smoothstep(bezelInner - aa, bezelInner + aa, r) * (1.0 - smoothstep(bezelOuter - aa, bezelOuter + aa, r));",
      "    float ticks = smoothstep(0.88, 0.96, abs(cos(angle * 2.0)));",
      "    float pulse = 0.88 + 0.12 * sin(uSimSeconds * 2.6);",
      "    vec3 col = mix(uBezelColor, uPrimaryColor * (uHdrGain * pulse), clamp(ringMask + ticks * bezelMask * 0.55, 0.0, 1.0));",
      "    if (uPostTonemapSrgbSafe > 0.5) col = clamp(col, 0.0, 1.0);",
      "    float alpha = clamp(max(bezelMask * 0.85, ringMask), 0.0, 0.95);",
      "    if (alpha < 0.005) discard;",
      "    gl_FragColor = vec4(col, alpha);",
      "  }",
      "}",
    ].join("\n"),
  });

  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  if (mesh.position && typeof mesh.position.set === "function") {
    mesh.position.set(0, yOff, 0);
  }
  mesh.userData = mesh.userData || {};
  mesh.userData.noShadow = true;
  mesh.userData.tacticalRingMode = mode;
  mesh.userData.postTonemapSrgbSafe = postTonemapSrgbSafe;

  const setSimSeconds = (simSec) => {
    const s = Number(simSec);
    if (!Number.isFinite(s) || s < 0) return false;
    uniforms.uSimSeconds.value = s;
    return true;
  };

  return {
    ok: true,
    mode,
    postTonemapSrgbSafe,
    mesh,
    material,
    geometry,
    uniforms,
    extraDrawCalls: 1,
    setSimSeconds,
    issues: [],
  };
}

const TERRAIN_AERIAL_WET_SHORE_MARKER = "// GAME_B_TERRAIN_AERIAL_WET_SHORE_V1";

/**
 * Injects a 0-draw-call, 0-texture coastal/open-world terrain PBR upgrade into MeshStandardMaterial
 * via onBeforeCompile (Star-Rush-Reborn R528 s1-unified-peninsula-splat-v4):
 * 1) Per-biome roughness in #include <roughnessmap_fragment> (wet-shore specular 0.14 vs cliff/dry);
 * 2) View-space stratified cliff & micro-crag normal perturbation in #include <normal_fragment_maps>
 *    using vertex-passed viewMatrix basis (100% WebGL2/SwiftShader-safe, zero dFdx/dFdy blockiness);
 * 3) Pre-ACES directional Mie + Rayleigh aerial perspective applied to linear HDR outgoingLight
 *    immediately before #include <opaque_fragment>.
 */
export function patchZeroDcTerrainAerialAndWetShore(
  material,
  {
    wetShoreMaxY = 1.2,
    wetRoughness = 0.14,
    dryRoughness = 0.86,
    strataStrength = 0.22,
    strataFrequency = 2.6,
    sunDirection = [0.76, 0.42, 0.49],
    mieColor = [1.0, 0.78, 0.52],
    rayleighColor = [0.42, 0.62, 0.88],
    aerialDensity = 0.0042,
    aerialMaxFactor = 0.55,
    wetSandTint = [0.76, 0.62, 0.44],
    wetSandStrength = 0.28,
    shallowSssColor = [0.24, 0.72, 0.66],
    shallowSssStrength = 0.22,
    shoreWaveAmp = 0.14,
    shoreWaveSpeed = 0.85,
    shoreAlphaFeather = [0.003, 0.064],
    cliffBounceStrength = 0.0,
    cliffBounceLumaRange = [0.01, 0.085],
    cliffBounceColor = [0.11, 0.072, 0.045],
    envMapIntensity = 0.95,
    applyEnvMapIntensity = true,
    cacheTag = "coastal",
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object") {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, extraTextures: 0, issues: ["missing_material"] };
  }
  const wetY = Number(wetShoreMaxY);
  if (!Number.isFinite(wetY) || wetY < -20 || wetY > 50) issues.push("invalid_wet_shore_max_y");
  const wetR = Number(wetRoughness);
  if (!Number.isFinite(wetR) || wetR < 0.04 || wetR > 0.5) issues.push("invalid_wet_roughness");
  const dryR = Number(dryRoughness);
  if (!Number.isFinite(dryR) || dryR < 0.4 || dryR > 1.0) issues.push("invalid_dry_roughness");
  const stStr = Number(strataStrength);
  if (!Number.isFinite(stStr) || stStr < 0 || stStr > 0.8) issues.push("invalid_strata_strength");
  const stFreq = Number(strataFrequency);
  if (!Number.isFinite(stFreq) || stFreq < 0.2 || stFreq > 20) issues.push("invalid_strata_frequency");

  const sunArr = Array.isArray(sunDirection) && sunDirection.length === 3 ? sunDirection.map(Number) : null;
  const sunLen = sunArr && sunArr.every(Number.isFinite) ? Math.hypot(sunArr[0], sunArr[1], sunArr[2]) : 0;
  if (!sunArr || sunLen < 1e-5) issues.push("invalid_sun_direction");

  const mieArr = Array.isArray(mieColor) && mieColor.length === 3 ? mieColor.map(Number) : null;
  if (!mieArr || mieArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_mie_color");
  const rayArr = Array.isArray(rayleighColor) && rayleighColor.length === 3 ? rayleighColor.map(Number) : null;
  if (!rayArr || rayArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_rayleigh_color");

  const aerDen = Number(aerialDensity);
  if (!Number.isFinite(aerDen) || aerDen < 0 || aerDen > 0.05) issues.push("invalid_aerial_density");
  const aerMax = Number(aerialMaxFactor);
  if (!Number.isFinite(aerMax) || aerMax < 0 || aerMax > 0.95) issues.push("invalid_aerial_max_factor");

  const wetSandArr = Array.isArray(wetSandTint) && wetSandTint.length === 3 ? wetSandTint.map(Number) : null;
  if (!wetSandArr || wetSandArr.some((c) => !Number.isFinite(c) || c < 0 || c > 2)) issues.push("invalid_wet_sand_tint");
  const wetSandStr = Number(wetSandStrength);
  if (!Number.isFinite(wetSandStr) || wetSandStr < 0 || wetSandStr > 1) issues.push("invalid_wet_sand_strength");

  const sssArr = Array.isArray(shallowSssColor) && shallowSssColor.length === 3 ? shallowSssColor.map(Number) : null;
  if (!sssArr || sssArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_shallow_sss_color");
  const sssStr = Number(shallowSssStrength);
  if (!Number.isFinite(sssStr) || sssStr < 0 || sssStr > 1) issues.push("invalid_shallow_sss_strength");

  const waveAmp = Number(shoreWaveAmp);
  if (!Number.isFinite(waveAmp) || waveAmp < 0 || waveAmp > 1.5) issues.push("invalid_shore_wave_amp");
  const waveSpd = Number(shoreWaveSpeed);
  if (!Number.isFinite(waveSpd) || waveSpd < 0 || waveSpd > 10) issues.push("invalid_shore_wave_speed");

  const featherArr = Array.isArray(shoreAlphaFeather) && shoreAlphaFeather.length === 2 ? shoreAlphaFeather.map(Number) : null;
  if (
    !featherArr ||
    featherArr.some((c) => !Number.isFinite(c)) ||
    featherArr[0] < 0 ||
    featherArr[1] > 0.5 ||
    featherArr[0] >= featherArr[1]
  ) {
    issues.push("invalid_shore_alpha_feather");
  }

  const cliffBounceStr = Number(cliffBounceStrength);
  if (!Number.isFinite(cliffBounceStr) || cliffBounceStr < 0 || cliffBounceStr > 1.0) {
    issues.push("invalid_cliff_bounce_strength");
  }
  const cliffBounceLumaArr =
    Array.isArray(cliffBounceLumaRange) && cliffBounceLumaRange.length === 2 ? cliffBounceLumaRange.map(Number) : null;
  if (
    !cliffBounceLumaArr ||
    cliffBounceLumaArr.some((c) => !Number.isFinite(c)) ||
    cliffBounceLumaArr[0] < 0 ||
    cliffBounceLumaArr[0] >= cliffBounceLumaArr[1]
  ) {
    issues.push("invalid_cliff_bounce_luma_range");
  } else if (cliffBounceLumaArr[1] > 0.25) {
    issues.push("cliff_bounce_luma_ceiling_exceeded");
  }
  const cliffBounceColArr =
    Array.isArray(cliffBounceColor) && cliffBounceColor.length === 3 ? cliffBounceColor.map(Number) : null;
  if (!cliffBounceColArr || cliffBounceColArr.some((c) => !Number.isFinite(c) || c < 0 || c > 1.0)) {
    issues.push("invalid_cliff_bounce_color");
  }

  const envInt = Number(envMapIntensity);
  if (applyEnvMapIntensity && (!Number.isFinite(envInt) || envInt < 0.1 || envInt > 2.0)) {
    issues.push("invalid_env_map_intensity");
  }
  if (issues.length > 0) {
    return { ok: false, patched: false, alreadyPatched: false, extraDrawCalls: 0, extraTextures: 0, issues };
  }

  material.userData = material.userData || {};
  if (material.userData.gameBTerrainAerialPatched && material.userData.gameBTerrainAerialHandle) {
    return {
      ...material.userData.gameBTerrainAerialHandle,
      patched: false,
      alreadyPatched: true,
    };
  }

  if (applyEnvMapIntensity) {
    material.envMapIntensity = envInt;
  }

  const sunNorm = [sunArr[0] / sunLen, sunArr[1] / sunLen, sunArr[2] / sunLen];
  const uniforms = {
    uGbWetShoreMaxY: { value: wetY },
    uGbWetRoughness: { value: wetR },
    uGbDryRoughness: { value: dryR },
    uGbStrataStrength: { value: stStr },
    uGbStrataFreq: { value: stFreq },
    uGbSunDir: { value: { x: sunNorm[0], y: sunNorm[1], z: sunNorm[2] } },
    uGbMieColor: { value: { x: mieArr[0], y: mieArr[1], z: mieArr[2] } },
    uGbRayleighColor: { value: { x: rayArr[0], y: rayArr[1], z: rayArr[2] } },
    uGbAerialDensity: { value: aerDen },
    uGbAerialMax: { value: aerMax },
    uGbWetSandTint: { value: { x: wetSandArr[0], y: wetSandArr[1], z: wetSandArr[2] } },
    uGbWetSandStrength: { value: wetSandStr },
    uGbShallowSssColor: { value: { x: sssArr[0], y: sssArr[1], z: sssArr[2] } },
    uGbShallowSssStrength: { value: sssStr },
    uGbShoreWaveAmp: { value: waveAmp },
    uGbShoreWaveSpeed: { value: waveSpd },
    uGbShoreFeatherMin: { value: featherArr[0] },
    uGbShoreFeatherMax: { value: featherArr[1] },
    uGbShoreTime: { value: 0.0 },
    uGbCliffBounceStrength: { value: cliffBounceStr },
    uGbCliffBounceLumaLow: { value: cliffBounceLumaArr[0] },
    uGbCliffBounceLumaHigh: { value: cliffBounceLumaArr[1] },
    uGbCliffBounceColor: { value: { x: cliffBounceColArr[0], y: cliffBounceColArr[1], z: cliffBounceColArr[2] } },
  };
  const cacheKeySuffix = `game_b_terrain_aerial_v1_${String(cacheTag).replace(/[^a-zA-Z0-9_-]/g, "") || "coastal"}`;

  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (typeof prevCompile === "function") prevCompile(shader, renderer);
    shader.uniforms = shader.uniforms || {};
    Object.assign(shader.uniforms, uniforms);

    if (!shader.vertexShader.includes(TERRAIN_AERIAL_WET_SHORE_MARKER)) {
      const vertHeader = [
        "#include <common>",
        TERRAIN_AERIAL_WET_SHORE_MARKER,
        "varying vec3 vGbTerrainWorldPos;",
        "varying vec3 vGbTerrainWorldNormal;",
        "varying vec3 vGbTerrainViewUp;",
        "varying vec3 vGbTerrainViewRight;",
      ].join("\n");
      shader.vertexShader = shader.vertexShader.replace("#include <common>", vertHeader);

      const vertBody = [
        "vec4 gbTerrWp = modelMatrix * vec4(transformed, 1.0);",
        "vGbTerrainWorldPos = gbTerrWp.xyz;",
        "vGbTerrainWorldNormal = normalize(mat3(modelMatrix) * objectNormal);",
        "vGbTerrainViewUp = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);",
        "vGbTerrainViewRight = normalize((viewMatrix * vec4(1.0, 0.0, 0.0, 0.0)).xyz);",
      ].join("\n");
      if (shader.vertexShader.includes("#include <worldpos_vertex>")) {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <worldpos_vertex>",
          `#include <worldpos_vertex>\n${vertBody}`,
        );
      } else if (shader.vertexShader.includes("#include <project_vertex>")) {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <project_vertex>",
          `#include <project_vertex>\n${vertBody}`,
        );
      }
    }

    if (!shader.fragmentShader.includes(TERRAIN_AERIAL_WET_SHORE_MARKER)) {
      const fragHeader = [
        "#include <common>",
        TERRAIN_AERIAL_WET_SHORE_MARKER,
        "uniform float uGbWetShoreMaxY;",
        "uniform float uGbWetRoughness;",
        "uniform float uGbDryRoughness;",
        "uniform float uGbStrataStrength;",
        "uniform float uGbStrataFreq;",
        "uniform vec3 uGbSunDir;",
        "uniform vec3 uGbMieColor;",
        "uniform vec3 uGbRayleighColor;",
        "uniform float uGbAerialDensity;",
        "uniform float uGbAerialMax;",
        "uniform vec3 uGbWetSandTint;",
        "uniform float uGbWetSandStrength;",
        "uniform vec3 uGbShallowSssColor;",
        "uniform float uGbShallowSssStrength;",
        "uniform float uGbShoreWaveAmp;",
        "uniform float uGbShoreWaveSpeed;",
        "uniform float uGbShoreFeatherMin;",
        "uniform float uGbShoreFeatherMax;",
        "uniform float uGbShoreTime;",
        "uniform float uGbCliffBounceStrength;",
        "uniform float uGbCliffBounceLumaLow;",
        "uniform float uGbCliffBounceLumaHigh;",
        "uniform vec3 uGbCliffBounceColor;",
        "varying vec3 vGbTerrainWorldPos;",
        "varying vec3 vGbTerrainWorldNormal;",
        "varying vec3 vGbTerrainViewUp;",
        "varying vec3 vGbTerrainViewRight;",
      ].join("\n");
      shader.fragmentShader = shader.fragmentShader.replace("#include <common>", fragHeader);

      const roughnessSnippet = [
        "{",
        "  float gbSlope = 1.0 - clamp(vGbTerrainWorldNormal.y, 0.0, 1.0);",
        "  float gbWaveOff = sin(vGbTerrainWorldPos.x * 0.45 + vGbTerrainWorldPos.z * 0.35 + uGbShoreTime * uGbShoreWaveSpeed) * uGbShoreWaveAmp;",
        "  float gbShoreDepth = clamp(uGbWetShoreMaxY + gbWaveOff - vGbTerrainWorldPos.y, 0.0, 1.0);",
        "  float gbShoreFeather = smoothstep(uGbShoreFeatherMin, uGbShoreFeatherMax, gbShoreDepth);",
        "  float gbWetMask = (1.0 - smoothstep(uGbWetShoreMaxY - 0.65, uGbWetShoreMaxY + gbWaveOff, vGbTerrainWorldPos.y)) * (1.0 - smoothstep(0.18, 0.45, gbSlope)) * gbShoreFeather;",
        "  float gbCliffMask = smoothstep(0.28, 0.62, gbSlope);",
        "  diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * uGbWetSandTint, gbWetMask * uGbWetSandStrength);",
        "  float gbBiomeRough = mix(uGbDryRoughness, 0.78, gbCliffMask);",
        "  gbBiomeRough = mix(gbBiomeRough, uGbWetRoughness, gbWetMask);",
        "  roughnessFactor = clamp(gbBiomeRough, 0.04, 1.0);",
        "}",
      ].join("\n");
      if (shader.fragmentShader.includes("#include <roughnessmap_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <roughnessmap_fragment>",
          `#include <roughnessmap_fragment>\n${roughnessSnippet}`,
        );
      }

      const normalSnippet = [
        "{",
        "  float gbCliffW = smoothstep(0.26, 0.62, 1.0 - clamp(vGbTerrainWorldNormal.y, 0.0, 1.0));",
        "  if (uGbStrataStrength > 0.001 && gbCliffW > 0.001) {",
        "    float gbBand = sin(vGbTerrainWorldPos.y * uGbStrataFreq + sin(vGbTerrainWorldPos.x * 0.37 + vGbTerrainWorldPos.z * 0.29) * 1.4);",
        "    float gbCrag = sin(vGbTerrainWorldPos.x * (uGbStrataFreq * 0.73) - vGbTerrainWorldPos.z * (uGbStrataFreq * 0.61));",
        "    normal = normalize(normal + vGbTerrainViewUp * (gbBand * uGbStrataStrength * gbCliffW) + vGbTerrainViewRight * (gbCrag * uGbStrataStrength * 0.45 * gbCliffW));",
        "  }",
        "}",
      ].join("\n");
      if (shader.fragmentShader.includes("#include <normal_fragment_maps>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <normal_fragment_maps>",
          `#include <normal_fragment_maps>\n${normalSnippet}`,
        );
      }

      const aerialSnippet = [
        "{",
        "  vec3 gbCamToFrag = vGbTerrainWorldPos - cameraPosition;",
        "  float gbDist = length(gbCamToFrag);",
        "  vec3 gbRayDir = gbCamToFrag / max(gbDist, 0.0001);",
        "  float gbSunCos = max(dot(gbRayDir, normalize(uGbSunDir)), 0.0);",
        "  float gbWaveSssOff = sin(vGbTerrainWorldPos.x * 0.45 + vGbTerrainWorldPos.z * 0.35 + uGbShoreTime * uGbShoreWaveSpeed) * uGbShoreWaveAmp;",
        "  float gbShallowMask = (1.0 - smoothstep(uGbWetShoreMaxY - 0.85, uGbWetShoreMaxY + gbWaveSssOff, vGbTerrainWorldPos.y)) * (1.0 - smoothstep(0.18, 0.45, 1.0 - clamp(vGbTerrainWorldNormal.y, 0.0, 1.0)));",
        "  float gbShallowSss = gbShallowMask * pow(gbSunCos, 4.0) * uGbShallowSssStrength;",
        "  outgoingLight += mix(uGbShallowSssColor, uGbMieColor, 0.35) * gbShallowSss;",
        "  float gbMie = pow(gbSunCos, 6.0);",
        "  float gbHaze = clamp(1.0 - exp(-gbDist * uGbAerialDensity), 0.0, uGbAerialMax);",
        "  vec3 gbAerialCol = mix(uGbRayleighColor, uGbMieColor, clamp(gbMie * 0.85, 0.0, 1.0));",
        "  if (uGbCliffBounceStrength > 0.001) {",
        "    float gbCliffSlopeW = smoothstep(0.24, 0.58, 1.0 - clamp(vGbTerrainWorldNormal.y, 0.0, 1.0));",
        "    float gbLuma = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));",
        "    float gbShadowGate = 1.0 - smoothstep(uGbCliffBounceLumaLow, uGbCliffBounceLumaHigh, gbLuma);",
        "    outgoingLight += uGbCliffBounceColor * (gbCliffSlopeW * gbShadowGate * uGbCliffBounceStrength);",
        "  }",
        "  outgoingLight = mix(outgoingLight, gbAerialCol, gbHaze);",
        "}",
      ].join("\n");
      if (shader.fragmentShader.includes("#include <opaque_fragment>")) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <opaque_fragment>",
          `${aerialSnippet}\n#include <opaque_fragment>`,
        );
      }
    }
  };

  const prevKeyFn = typeof material.customProgramCacheKey === "function" ? material.customProgramCacheKey.bind(material) : null;
  material.customProgramCacheKey = () => `${prevKeyFn ? prevKeyFn() : "default"}|${cacheKeySuffix}`;
  material.needsUpdate = true;

  const setSunDirection = (dir) => {
    const arr = Array.isArray(dir) && dir.length === 3 ? dir.map(Number) : null;
    const len = arr && arr.every(Number.isFinite) ? Math.hypot(arr[0], arr[1], arr[2]) : 0;
    if (!arr || len < 1e-5) return false;
    uniforms.uGbSunDir.value = { x: arr[0] / len, y: arr[1] / len, z: arr[2] / len };
    return true;
  };
  const setAerialDensity = (d) => {
    const v = Number(d);
    if (!Number.isFinite(v) || v < 0 || v > 0.05) return false;
    uniforms.uGbAerialDensity.value = v;
    return true;
  };
  const setTime = (t) => {
    const v = Number(t);
    if (!Number.isFinite(v) || v < 0) return false;
    uniforms.uGbShoreTime.value = v;
    return true;
  };
  const setCliffBounceStrength = (s) => {
    const v = Number(s);
    if (!Number.isFinite(v) || v < 0 || v > 1.0) return false;
    uniforms.uGbCliffBounceStrength.value = v;
    return true;
  };

  const handle = {
    ok: true,
    patched: true,
    alreadyPatched: false,
    extraDrawCalls: 0,
    extraTextures: 0,
    uniforms,
    setSunDirection,
    setAerialDensity,
    setTime,
    setCliffBounceStrength,
    issues: [],
  };
  material.userData.gameBTerrainAerialPatched = true;
  material.userData.gameBTerrainAerialHandle = handle;
  return handle;
}

const UNIFIED_PRE_ACES_AERIAL_MARKER = "// GAME_B_UNIFIED_PRE_ACES_AERIAL_V1";

/**
 * Injects a shared 0-draw-call, 0-texture pre-ACES linear-HDR Mie+Rayleigh aerial perspective
 * across multiple MeshStandardMaterials (terrain, roads, architecture, roofs, foliage, sea stacks, landmarks)
 * via onBeforeCompile (Star-Rush-Reborn R529 unified marine mist & R531 aaa-asphalt-v7 start-distance
 * aerial blend + distance-faded grazing-angle sunset aggregate micro-glint).
 */
export function patchZeroDcUnifiedPreAcesAerial(
  materials,
  {
    sunDirection = [0.76, 0.42, 0.49],
    mieColor = [1.0, 0.78, 0.52],
    rayleighColor = [0.42, 0.62, 0.88],
    aerialDensity = 0.0042,
    aerialMaxFactor = 0.55,
    aerialStartDist = 0.0,
    seaLevel = 0.0,
    heightFalloff = 0.025,
    microGlintStrength = 0.0,
    microGlintRange = [18.0, 95.0],
    microGlintScale = 14.0,
    microGlintColor = [1.0, 0.72, 0.38],
    cacheTag = "unified",
  } = {},
) {
  const issues = [];
  const rawList = Array.isArray(materials) ? materials : materials ? [materials] : [];
  const matList = rawList.filter((m) => m && typeof m === "object");
  if (matList.length === 0) {
    return {
      ok: false,
      patchedCount: 0,
      alreadyPatchedCount: 0,
      extraDrawCalls: 0,
      extraTextures: 0,
      issues: ["missing_materials"],
    };
  }
  const sunArr = Array.isArray(sunDirection) && sunDirection.length === 3 ? sunDirection.map(Number) : null;
  const sunLen = sunArr && sunArr.every(Number.isFinite) ? Math.hypot(sunArr[0], sunArr[1], sunArr[2]) : 0;
  if (!sunArr || sunLen < 1e-5) issues.push("invalid_sun_direction");

  const mieArr = Array.isArray(mieColor) && mieColor.length === 3 ? mieColor.map(Number) : null;
  if (!mieArr || mieArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_mie_color");

  const rayArr = Array.isArray(rayleighColor) && rayleighColor.length === 3 ? rayleighColor.map(Number) : null;
  if (!rayArr || rayArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_rayleigh_color");

  const aerDen = Number(aerialDensity);
  if (!Number.isFinite(aerDen) || aerDen < 0 || aerDen > 0.05) issues.push("invalid_aerial_density");

  const aerMax = Number(aerialMaxFactor);
  if (!Number.isFinite(aerMax) || aerMax < 0 || aerMax > 0.95) issues.push("invalid_aerial_max_factor");

  const startDist = Number(aerialStartDist);
  if (!Number.isFinite(startDist) || startDist < 0 || startDist > 600) issues.push("invalid_aerial_start_dist");

  const seaY = Number(seaLevel);
  if (!Number.isFinite(seaY) || seaY < -100 || seaY > 200) issues.push("invalid_sea_level");

  const hFall = Number(heightFalloff);
  if (!Number.isFinite(hFall) || hFall < 0 || hFall > 0.5) issues.push("invalid_height_falloff");

  const glintStr = Number(microGlintStrength);
  if (!Number.isFinite(glintStr) || glintStr < 0 || glintStr > 1.5) issues.push("invalid_micro_glint_strength");

  const glintRangeArr = Array.isArray(microGlintRange) && microGlintRange.length === 2 ? microGlintRange.map(Number) : null;
  if (
    !glintRangeArr ||
    glintRangeArr.some((v) => !Number.isFinite(v) || v < 0 || v > 800) ||
    glintRangeArr[1] <= glintRangeArr[0] + 1
  ) {
    issues.push("invalid_micro_glint_range");
  }

  const glintScale = Number(microGlintScale);
  if (!Number.isFinite(glintScale) || glintScale < 1 || glintScale > 120) issues.push("invalid_micro_glint_scale");

  const glintColArr = Array.isArray(microGlintColor) && microGlintColor.length === 3 ? microGlintColor.map(Number) : null;
  if (!glintColArr || glintColArr.some((c) => !Number.isFinite(c) || c < 0 || c > 3)) issues.push("invalid_micro_glint_color");

  if (issues.length > 0) {
    return {
      ok: false,
      patchedCount: 0,
      alreadyPatchedCount: 0,
      extraDrawCalls: 0,
      extraTextures: 0,
      issues,
    };
  }

  const sunNorm = [sunArr[0] / sunLen, sunArr[1] / sunLen, sunArr[2] / sunLen];
  const uniforms = {
    uGbUniSunDir: { value: { x: sunNorm[0], y: sunNorm[1], z: sunNorm[2] } },
    uGbUniMieColor: { value: { x: mieArr[0], y: mieArr[1], z: mieArr[2] } },
    uGbUniRayleighColor: { value: { x: rayArr[0], y: rayArr[1], z: rayArr[2] } },
    uGbUniAerialDensity: { value: aerDen },
    uGbUniAerialMax: { value: aerMax },
    uGbUniAerialStartDist: { value: startDist },
    uGbUniSeaLevel: { value: seaY },
    uGbUniHeightFalloff: { value: hFall },
    uGbUniMicroGlintStrength: { value: glintStr },
    uGbUniGlintNear: { value: glintRangeArr[0] },
    uGbUniGlintFar: { value: glintRangeArr[1] },
    uGbUniGlintScale: { value: glintScale },
    uGbUniGlintColor: { value: { x: glintColArr[0], y: glintColArr[1], z: glintColArr[2] } },
  };
  const cacheKeySuffix = `game_b_unified_aerial_v1_${String(cacheTag).replace(/[^a-zA-Z0-9_-]/g, "") || "unified"}`;

  let patchedCount = 0;
  let alreadyPatchedCount = 0;
  const seen = new Set();

  for (const material of matList) {
    if (seen.has(material)) continue;
    seen.add(material);
    material.userData = material.userData || {};
    if (material.userData.gameBUnifiedAerialPatched) {
      alreadyPatchedCount += 1;
      continue;
    }

    const prevCompile = material.onBeforeCompile;
    material.onBeforeCompile = (shader, renderer) => {
      if (typeof prevCompile === "function") prevCompile(shader, renderer);
      shader.uniforms = shader.uniforms || {};
      Object.assign(shader.uniforms, uniforms);

      if (!shader.vertexShader.includes(UNIFIED_PRE_ACES_AERIAL_MARKER)) {
        shader.vertexShader = shader.vertexShader.replace(
          "#include <common>",
          `#include <common>\n${UNIFIED_PRE_ACES_AERIAL_MARKER}\nvarying vec3 vGbUniAerialWorldPos;`,
        );
        const vertBody = [
          "{",
          "  vec4 gbUniWp = vec4(transformed, 1.0);",
          "  #ifdef USE_INSTANCING",
          "    gbUniWp = instanceMatrix * gbUniWp;",
          "  #endif",
          "  vGbUniAerialWorldPos = (modelMatrix * gbUniWp).xyz;",
          "}",
        ].join("\n");
        if (shader.vertexShader.includes("#include <worldpos_vertex>")) {
          shader.vertexShader = shader.vertexShader.replace(
            "#include <worldpos_vertex>",
            `#include <worldpos_vertex>\n${vertBody}`,
          );
        } else if (shader.vertexShader.includes("#include <project_vertex>")) {
          shader.vertexShader = shader.vertexShader.replace(
            "#include <project_vertex>",
            `#include <project_vertex>\n${vertBody}`,
          );
        }
      }

      if (!shader.fragmentShader.includes(UNIFIED_PRE_ACES_AERIAL_MARKER)) {
        const fragHeader = [
          "#include <common>",
          UNIFIED_PRE_ACES_AERIAL_MARKER,
          "uniform vec3 uGbUniSunDir;",
          "uniform vec3 uGbUniMieColor;",
          "uniform vec3 uGbUniRayleighColor;",
          "uniform float uGbUniAerialDensity;",
          "uniform float uGbUniAerialMax;",
          "uniform float uGbUniAerialStartDist;",
          "uniform float uGbUniSeaLevel;",
          "uniform float uGbUniHeightFalloff;",
          "uniform float uGbUniMicroGlintStrength;",
          "uniform float uGbUniGlintNear;",
          "uniform float uGbUniGlintFar;",
          "uniform float uGbUniGlintScale;",
          "uniform vec3 uGbUniGlintColor;",
          "varying vec3 vGbUniAerialWorldPos;",
        ].join("\n");
        shader.fragmentShader = shader.fragmentShader.replace("#include <common>", fragHeader);

        const aerialSnippet = [
          "{",
          "  vec3 gbUniVec = vGbUniAerialWorldPos - cameraPosition;",
          "  float gbUniDist = length(gbUniVec);",
          "  vec3 gbUniDir = gbUniVec / max(gbUniDist, 0.0001);",
          "  float gbUniSunCos = max(dot(gbUniDir, normalize(uGbUniSunDir)), 0.0);",
          "  if (uGbUniMicroGlintStrength > 0.0001) {",
          "    float gbGlintIn = smoothstep(uGbUniGlintNear, uGbUniGlintNear + 12.0, gbUniDist);",
          "    float gbGlintOut = 1.0 - smoothstep(max(uGbUniGlintNear + 1.0, uGbUniGlintFar - 20.0), uGbUniGlintFar, gbUniDist);",
          "    float gbGrazing = pow(clamp(1.0 - abs(gbUniDir.y), 0.0, 1.0), 3.0);",
          "    vec2 gbCell = floor(vGbUniAerialWorldPos.xz * uGbUniGlintScale);",
          "    float gbSpark = fract(sin(dot(gbCell, vec2(127.1, 311.7))) * 43758.5453);",
          "    float gbGlintMask = smoothstep(0.92, 0.995, gbSpark) * pow(gbUniSunCos, 4.0);",
          "    outgoingLight += uGbUniGlintColor * (gbGlintMask * gbGrazing * gbGlintIn * gbGlintOut * uGbUniMicroGlintStrength);",
          "  }",
          "  float gbUniEffDist = max(0.0, gbUniDist - uGbUniAerialStartDist);",
          "  float gbUniMie = pow(gbUniSunCos, 6.0);",
          "  float gbUniAlt = max(0.0, vGbUniAerialWorldPos.y - uGbUniSeaLevel);",
          "  float gbUniMist = exp(-gbUniAlt * uGbUniHeightFalloff);",
          "  float gbUniHaze = clamp((1.0 - exp(-gbUniEffDist * uGbUniAerialDensity)) * (0.45 + 0.55 * gbUniMist), 0.0, uGbUniAerialMax);",
          "  vec3 gbUniCol = mix(uGbUniRayleighColor, uGbUniMieColor, clamp(gbUniMie * 0.85, 0.0, 1.0));",
          "  outgoingLight = mix(outgoingLight, gbUniCol, gbUniHaze);",
          "}",
        ].join("\n");
        if (shader.fragmentShader.includes("#include <opaque_fragment>")) {
          shader.fragmentShader = shader.fragmentShader.replace(
            "#include <opaque_fragment>",
            `${aerialSnippet}\n#include <opaque_fragment>`,
          );
        }
      }
    };

    const prevKeyFn = typeof material.customProgramCacheKey === "function" ? material.customProgramCacheKey.bind(material) : null;
    material.customProgramCacheKey = () => `${prevKeyFn ? prevKeyFn() : "default"}|${cacheKeySuffix}`;
    material.needsUpdate = true;
    material.userData.gameBUnifiedAerialPatched = true;
    patchedCount += 1;
  }

  const setSunDirection = (dir) => {
    const arr = Array.isArray(dir) && dir.length === 3 ? dir.map(Number) : null;
    const len = arr && arr.every(Number.isFinite) ? Math.hypot(arr[0], arr[1], arr[2]) : 0;
    if (!arr || len < 1e-5) return false;
    uniforms.uGbUniSunDir.value = { x: arr[0] / len, y: arr[1] / len, z: arr[2] / len };
    return true;
  };
  const setAerialDensity = (d) => {
    const v = Number(d);
    if (!Number.isFinite(v) || v < 0 || v > 0.05) return false;
    uniforms.uGbUniAerialDensity.value = v;
    return true;
  };
  const setSeaLevel = (y) => {
    const v = Number(y);
    if (!Number.isFinite(v) || v < -100 || v > 200) return false;
    uniforms.uGbUniSeaLevel.value = v;
    return true;
  };

  return {
    ok: true,
    patchedCount,
    alreadyPatchedCount,
    extraDrawCalls: 0,
    extraTextures: 0,
    uniforms,
    setSunDirection,
    setAerialDensity,
    setSeaLevel,
    issues: [],
  };
}

const FUSED_COMBAT_POSTFX_MARKER = "// GAME_B_FUSED_COMBAT_POSTFX_V1";

/**
 * Fuses 0-pass, 0-draw-call, 0-texture 1P combat feedback (damage edge flash, low-HP heartbeat
 * peripheral desaturation/vignette, and lower-right warm muzzle-flash bounce) directly into an
 * existing grade ShaderMaterial or ShaderPass (FPS-LIke R549).
 * Preserves center 36% crosshair clarity and guarantees bit-identical resting & observer frames
 * via early-out uniform guard (uGbObserverBypass < 0.5 && anyFX > 0.001).
 */
export function patchZeroDcFusedCombatPostFx(
  gradePassOrMaterial,
  {
    centerSafeRadius = 0.36,
    damageColor = [0.85, 0.08, 0.06],
    muzzleColor = [1.0, 0.62, 0.24],
    maxLowHpDesat = 0.45,
    maxVignetteDarken = 0.35,
  } = {},
) {
  const issues = [];
  const target =
    gradePassOrMaterial && typeof gradePassOrMaterial === "object"
      ? gradePassOrMaterial.material && typeof gradePassOrMaterial.material === "object"
        ? gradePassOrMaterial.material
        : gradePassOrMaterial
      : null;

  if (!target || typeof target.fragmentShader !== "string") {
    return {
      ok: false,
      patched: false,
      alreadyPatched: false,
      extraPasses: 0,
      extraDrawCalls: 0,
      extraTextures: 0,
      issues: ["missing_grade_shader_material"],
    };
  }
  const safeR = Number(centerSafeRadius);
  if (!Number.isFinite(safeR) || safeR < 0.18 || safeR > 0.6) issues.push("invalid_center_safe_radius");

  const dmgArr = Array.isArray(damageColor) && damageColor.length === 3 ? damageColor.map(Number) : null;
  if (!dmgArr || dmgArr.some((c) => !Number.isFinite(c) || c < 0 || c > 2)) issues.push("invalid_damage_color");

  const muzArr = Array.isArray(muzzleColor) && muzzleColor.length === 3 ? muzzleColor.map(Number) : null;
  if (!muzArr || muzArr.some((c) => !Number.isFinite(c) || c < 0 || c > 2)) issues.push("invalid_muzzle_color");

  const desat = Number(maxLowHpDesat);
  if (!Number.isFinite(desat) || desat < 0 || desat > 0.9) issues.push("invalid_low_hp_desat");

  const vig = Number(maxVignetteDarken);
  if (!Number.isFinite(vig) || vig < 0 || vig > 0.8) issues.push("invalid_vignette_darken");

  if (issues.length > 0) {
    return {
      ok: false,
      patched: false,
      alreadyPatched: false,
      extraPasses: 0,
      extraDrawCalls: 0,
      extraTextures: 0,
      issues,
    };
  }

  target.userData = target.userData || {};
  if (target.userData.gameBFusedCombatPostFxPatched && target.userData.gameBFusedCombatPostFxHandle) {
    return {
      ...target.userData.gameBFusedCombatPostFxHandle,
      patched: false,
      alreadyPatched: true,
    };
  }

  target.uniforms = target.uniforms || {};
  const uniforms = {
    uGbDamageFlash: { value: 0.0 },
    uGbLowHp: { value: 0.0 },
    uGbMuzzleFlash: { value: 0.0 },
    uGbObserverBypass: { value: 0.0 },
    uGbCombatTime: { value: 0.0 },
    uGbCenterSafeRadius: { value: safeR },
    uGbDamageColor: { value: { x: dmgArr[0], y: dmgArr[1], z: dmgArr[2] } },
    uGbMuzzleColor: { value: { x: muzArr[0], y: muzArr[1], z: muzArr[2] } },
    uGbMaxLowHpDesat: { value: desat },
    uGbMaxVignetteDarken: { value: vig },
    uGbViewportInv: { value: { x: 1 / 1280, y: 1 / 720 } },
  };
  Object.assign(target.uniforms, uniforms);

  if (!target.fragmentShader.includes(FUSED_COMBAT_POSTFX_MARKER)) {
    const hasVUv = /\bvUv\b/.test(target.fragmentShader);
    const uvExpr = hasVUv ? "vUv" : "clamp(gl_FragCoord.xy * uGbViewportInv, 0.0, 1.0)";
    const header = [
      FUSED_COMBAT_POSTFX_MARKER,
      "uniform float uGbDamageFlash;",
      "uniform float uGbLowHp;",
      "uniform float uGbMuzzleFlash;",
      "uniform float uGbObserverBypass;",
      "uniform float uGbCombatTime;",
      "uniform float uGbCenterSafeRadius;",
      "uniform vec3 uGbDamageColor;",
      "uniform vec3 uGbMuzzleColor;",
      "uniform float uGbMaxLowHpDesat;",
      "uniform float uGbMaxVignetteDarken;",
      "uniform vec2 uGbViewportInv;",
      "vec3 applyGbFusedCombatPostFx(vec3 col, vec2 uv) {",
      "  if (uGbObserverBypass < 0.5 && (uGbDamageFlash > 0.001 || uGbLowHp > 0.001 || uGbMuzzleFlash > 0.001)) {",
      "    float gbDist = length(uv - vec2(0.5));",
      "    float gbEdge = smoothstep(uGbCenterSafeRadius, 0.72, gbDist);",
      "    if (uGbLowHp > 0.001) {",
      "      float gbPulse = 0.75 + 0.25 * sin(uGbCombatTime * 6.2831853 * 1.35);",
      "      float gbLuma = dot(col, vec3(0.2126, 0.7152, 0.0722));",
      "      float gbDesatAmt = clamp(uGbLowHp * uGbMaxLowHpDesat * gbEdge, 0.0, 0.9);",
      "      col = mix(col, vec3(gbLuma), gbDesatAmt);",
      "      col *= (1.0 - clamp(uGbLowHp * uGbMaxVignetteDarken * gbEdge * gbPulse, 0.0, 0.8));",
      "    }",
      "    if (uGbDamageFlash > 0.001) {",
      "      col = mix(col, uGbDamageColor, clamp(uGbDamageFlash * 0.55 * gbEdge, 0.0, 0.65));",
      "    }",
      "    if (uGbMuzzleFlash > 0.001) {",
      "      float gbLrDist = length(uv - vec2(0.76, 0.24));",
      "      float gbLrMask = (1.0 - smoothstep(0.05, 0.55, gbLrDist)) * gbEdge;",
      "      col += uGbMuzzleColor * (uGbMuzzleFlash * 0.26 * gbLrMask);",
      "    }",
      "  }",
      "  return col;",
      "}",
    ].join("\n");

    const callLine = `gl_FragColor.rgb = applyGbFusedCombatPostFx(gl_FragColor.rgb, ${uvExpr});`;
    const mainRe = /void\s+main\s*\(\s*\)/;
    if (mainRe.test(target.fragmentShader)) {
      target.fragmentShader = target.fragmentShader.replace(mainRe, (m) => `${header}\n${m}`);
    } else {
      target.fragmentShader = `${header}\n${target.fragmentShader}`;
    }

    if (target.fragmentShader.includes("#include <dithering_fragment>")) {
      target.fragmentShader = target.fragmentShader.replace(
        "#include <dithering_fragment>",
        `${callLine}\n#include <dithering_fragment>`,
      );
    } else {
      target.fragmentShader = target.fragmentShader.replace(/}\s*$/, `${callLine}\n}`);
    }
    target.needsUpdate = true;
  }

  const clamp01 = (v) => Math.max(0, Math.min(1, Number(v) || 0));
  const setCombatState = ({
    damageFlash = 0,
    lowHp = 0,
    muzzleFlash = 0,
    observerBypass = false,
    simSeconds = 0,
  } = {}) => {
    const nums = [damageFlash, lowHp, muzzleFlash, simSeconds].map(Number);
    if (nums.some((n) => !Number.isFinite(n))) {
      return { ok: false, active: false, bypassed: Boolean(observerBypass), issues: ["invalid_combat_fx_state"] };
    }
    const bypassed = Boolean(observerBypass);
    uniforms.uGbObserverBypass.value = bypassed ? 1.0 : 0.0;
    uniforms.uGbDamageFlash.value = bypassed ? 0.0 : clamp01(damageFlash);
    uniforms.uGbLowHp.value = bypassed ? 0.0 : clamp01(lowHp);
    uniforms.uGbMuzzleFlash.value = bypassed ? 0.0 : clamp01(muzzleFlash);
    uniforms.uGbCombatTime.value = Math.max(0, Number(simSeconds));
    const active =
      !bypassed &&
      (uniforms.uGbDamageFlash.value > 0.001 ||
        uniforms.uGbLowHp.value > 0.001 ||
        uniforms.uGbMuzzleFlash.value > 0.001);
    return { ok: true, active, bypassed, issues: [] };
  };

  const resetToRest = () => setCombatState({ damageFlash: 0, lowHp: 0, muzzleFlash: 0, observerBypass: false, simSeconds: 0 });

  const handle = {
    ok: true,
    patched: true,
    alreadyPatched: false,
    extraPasses: 0,
    extraDrawCalls: 0,
    extraTextures: 0,
    centerSafeRadius: safeR,
    uniforms,
    setCombatState,
    resetToRest,
    issues: [],
  };
  target.userData.gameBFusedCombatPostFxPatched = true;
  target.userData.gameBFusedCombatPostFxHandle = handle;
  return handle;
}

/**
 * +0 DC frame-scoped emissive surge for skill windup/commit/hit-impulse clarity
 * (absorbs MOBA-Like R596: cached MeshStandardMaterial list boosted during a render
 * callback and restored unconditionally inside try/finally with zero draw-call overhead).
 */
export function withScopedEmissiveSurge(
  materials,
  { boost = 0, tintHex = null, maxIntensity = 2.0, requireEmissive = true } = {},
  fn,
) {
  if (typeof fn !== "function") {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount: 0,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["missing_render_callback"],
    };
  }
  const matList = Array.isArray(materials) ? materials.filter((m) => m && typeof m === "object") : [];
  if (matList.length === 0) {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount: 0,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["missing_materials"],
    };
  }
  const b = Number(boost);
  const cap = Number(maxIntensity);
  if (!Number.isFinite(b) || b < 0) {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount: 0,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["invalid_emissive_boost"],
    };
  }
  if (!Number.isFinite(cap) || cap <= 0) {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount: 0,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["invalid_max_intensity"],
    };
  }
  const hasTint = tintHex !== null && tintHex !== undefined;
  const tintNum = hasTint ? Number(tintHex) : 0;
  if (hasTint && (!Number.isInteger(tintNum) || tintNum < 0 || tintNum > 0xffffff)) {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount: 0,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["invalid_tint_hex"],
    };
  }

  const snapshots = [];
  let skippedCount = 0;
  for (const mat of matList) {
    const hasIntensityField = typeof mat.emissiveIntensity === "number" && Number.isFinite(mat.emissiveIntensity);
    const hasEmissiveObj = mat.emissive && typeof mat.emissive === "object" &&
      typeof mat.emissive.r === "number" && typeof mat.emissive.g === "number" && typeof mat.emissive.b === "number";
    if (requireEmissive && !hasIntensityField && !hasEmissiveObj) {
      skippedCount += 1;
      continue;
    }
    snapshots.push({
      mat,
      hadIntensity: Object.prototype.hasOwnProperty.call(mat, "emissiveIntensity"),
      origIntensity: hasIntensityField ? mat.emissiveIntensity : undefined,
      origColor: hasEmissiveObj ? { r: mat.emissive.r, g: mat.emissive.g, b: mat.emissive.b } : null,
    });
  }

  if (snapshots.length === 0) {
    return {
      ok: false,
      appliedCount: 0,
      skippedCount,
      restoredCount: 0,
      peakIntensity: 0,
      extraDrawCalls: 0,
      issues: ["no_emissive_materials"],
    };
  }

  let peakIntensity = 0;
  for (const snap of snapshots) {
    const base = typeof snap.origIntensity === "number" ? snap.origIntensity : 0;
    const next = Math.min(cap, base + b);
    snap.mat.emissiveIntensity = next;
    if (next > peakIntensity) peakIntensity = next;
    if (hasTint && b > 0 && snap.origColor) {
      if (typeof snap.mat.emissive.setHex === "function") {
        snap.mat.emissive.setHex(tintNum);
      } else {
        snap.mat.emissive.r = ((tintNum >> 16) & 0xff) / 255;
        snap.mat.emissive.g = ((tintNum >> 8) & 0xff) / 255;
        snap.mat.emissive.b = (tintNum & 0xff) / 255;
      }
    }
  }

  let result;
  let restoredCount = 0;
  try {
    result = fn();
  } finally {
    for (const snap of snapshots) {
      if (snap.hadIntensity || typeof snap.origIntensity === "number") {
        snap.mat.emissiveIntensity = snap.origIntensity;
      } else {
        delete snap.mat.emissiveIntensity;
      }
      if (snap.origColor && snap.mat.emissive) {
        if (typeof snap.mat.emissive.setRGB === "function") {
          snap.mat.emissive.setRGB(snap.origColor.r, snap.origColor.g, snap.origColor.b);
        } else {
          snap.mat.emissive.r = snap.origColor.r;
          snap.mat.emissive.g = snap.origColor.g;
          snap.mat.emissive.b = snap.origColor.b;
        }
      }
      restoredCount += 1;
    }
  }

  return {
    ok: true,
    appliedCount: snapshots.length,
    skippedCount,
    restoredCount,
    peakIntensity: Number(peakIntensity.toFixed(6)),
    extraDrawCalls: 0,
    result,
    issues: [],
  };
}

/**
 * Live Three.js Raycaster pixel-to-mesh diagnostic helper (absorbs FPS-LIke R582):
 * Given a screen pixel coordinate flagged by --probe-png (e.g. cold cell or sparkle hotspot),
 * casts a real THREE.Raycaster from camera into scene and returns the ordered hit stack
 * separating transparent overlays from the underlying opaque mesh instead of guessing.
 */
export function inspectScreenPixelWithRaycaster(
  THREE,
  camera,
  scene,
  { pixelX, pixelY, viewportWidth, viewportHeight, maxHits = 4, recursive = true } = {},
) {
  const issues = [];
  if (!THREE || typeof THREE.Raycaster !== "function" || typeof THREE.Vector2 !== "function") {
    issues.push("missing_three_raycaster");
  }
  if (!camera || typeof camera !== "object") issues.push("missing_camera");
  if (!scene || typeof scene !== "object") issues.push("missing_scene");
  const w = Number(viewportWidth);
  const h = Number(viewportHeight);
  const px = Number(pixelX);
  const py = Number(pixelY);
  const limit = Number(maxHits);
  if (!Number.isFinite(w) || w <= 0 || !Number.isFinite(h) || h <= 0) {
    issues.push("invalid_viewport");
  }
  if (!Number.isFinite(px) || !Number.isFinite(py) || px < 0 || py < 0 || px >= w || py >= h) {
    issues.push("pixel_out_of_bounds");
  }
  if (!Number.isInteger(limit) || limit <= 0) {
    issues.push("invalid_max_hits");
  }
  if (issues.length > 0) {
    return { ok: false, ndc: null, hitCount: 0, hits: [], firstOpaqueHit: null, issues };
  }

  const ndcX = ((px + 0.5) / w) * 2 - 1;
  const ndcY = -(((py + 0.5) / h) * 2 - 1);
  if (typeof camera.updateMatrixWorld === "function") camera.updateMatrixWorld(true);
  if (typeof scene.updateMatrixWorld === "function") scene.updateMatrixWorld(true);
  const raycaster = new THREE.Raycaster();
  const ndcVec = new THREE.Vector2(ndcX, ndcY);
  raycaster.setFromCamera(ndcVec, camera);
  const rawHits = typeof raycaster.intersectObject === "function"
    ? raycaster.intersectObject(scene, Boolean(recursive))
    : [];
  const hits = [];
  let firstOpaqueHit = null;
  for (const hItem of Array.isArray(rawHits) ? rawHits.slice(0, limit) : []) {
    const obj = hItem?.object || {};
    const rawMat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
    const mat = rawMat && typeof rawMat === "object" ? rawMat : {};
    const colorHex = typeof mat.color?.getHex === "function" ? mat.color.getHex() : null;
    const emissiveHex = typeof mat.emissive?.getHex === "function" ? mat.emissive.getHex() : null;
    const entry = {
      meshName: String(obj.name || obj.type || "unnamed"),
      distance: Number((hItem?.distance ?? 0).toFixed(4)),
      point: hItem?.point
        ? [
            Number((hItem.point.x ?? 0).toFixed(4)),
            Number((hItem.point.y ?? 0).toFixed(4)),
            Number((hItem.point.z ?? 0).toFixed(4)),
          ]
        : null,
      materialType: String(mat.type || "unknown"),
      colorHex,
      emissiveHex,
      transparent: Boolean(mat.transparent),
      opacity: typeof mat.opacity === "number" ? Number(mat.opacity.toFixed(3)) : 1,
      vertexColors: Boolean(mat.vertexColors),
      aoMapIntensity: typeof mat.aoMapIntensity === "number" ? Number(mat.aoMapIntensity.toFixed(3)) : null,
    };
    hits.push(entry);
    if (!firstOpaqueHit && !entry.transparent && entry.opacity >= 0.999) {
      firstOpaqueHit = entry;
    }
  }
  return {
    ok: true,
    ndc: [Number(ndcX.toFixed(6)), Number(ndcY.toFixed(6))],
    hitCount: hits.length,
    hits,
    firstOpaqueHit,
    issues: [],
  };
}

/**
 * PBR surface-binding audit (absorbs FPS-LIke R583 silent legacy-atlas fallback root cause):
 * Traverses a Three.js scene/group or mesh list and verifies opaque MeshStandardMaterial /
 * MeshPhysicalMaterial surfaces are genuinely bound to PBR textures rather than silently
 * left on a low-resolution legacy atlas (e.g. 128x128 wallAtlas) or missing normal/roughness maps.
 */
export function auditPbrSurfaceBindings(
  rootOrMeshes,
  {
    minAlbedoPx = 256,
    requireNormalMap = false,
    requireRoughnessMap = false,
    forbiddenMapNames = ["wallAtlas", "legacyAtlas"],
    namePattern = null,
    skipTransparent = true,
  } = {},
) {
  if (!rootOrMeshes) {
    return {
      ok: false,
      auditedMeshes: 0,
      auditedMaterials: 0,
      boundPbrCount: 0,
      unboundCount: 0,
      findings: [],
      issues: ["missing_root_or_meshes"],
    };
  }
  const minPx = Number.isFinite(minAlbedoPx) && minAlbedoPx > 0 ? minAlbedoPx : 256;
  const forbidden = Array.isArray(forbiddenMapNames)
    ? forbiddenMapNames.map((n) => String(n || "").toLowerCase()).filter(Boolean)
    : [];
  const meshes = [];
  if (Array.isArray(rootOrMeshes)) {
    for (const item of rootOrMeshes) {
      if (item && (item.isMesh || item.material)) meshes.push(item);
    }
  } else if (typeof rootOrMeshes.traverse === "function") {
    rootOrMeshes.traverse((obj) => {
      if (obj && (obj.isMesh || obj.material)) meshes.push(obj);
    });
  } else if (rootOrMeshes.isMesh || rootOrMeshes.material) {
    meshes.push(rootOrMeshes);
  } else {
    return {
      ok: false,
      auditedMeshes: 0,
      auditedMaterials: 0,
      boundPbrCount: 0,
      unboundCount: 0,
      findings: [],
      issues: ["invalid_root_or_meshes"],
    };
  }

  let auditedMeshes = 0;
  let auditedMaterials = 0;
  let boundPbrCount = 0;
  let unboundCount = 0;
  const findings = [];

  for (const mesh of meshes) {
    const meshName = String(mesh.name || mesh.type || "Mesh");
    if (namePattern instanceof RegExp && !namePattern.test(meshName)) continue;
    const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    let meshHasPbr = false;
    for (const mat of mats) {
      if (!mat) continue;
      const matType = String(mat.type || "");
      const isPbrMat = Boolean(
        mat.isMeshStandardMaterial ||
          mat.isMeshPhysicalMaterial ||
          matType === "MeshStandardMaterial" ||
          matType === "MeshPhysicalMaterial",
      );
      if (!isPbrMat) continue;
      if (skipTransparent && (mat.transparent || (typeof mat.opacity === "number" && mat.opacity < 0.999))) {
        continue;
      }
      meshHasPbr = true;
      auditedMaterials += 1;
      const matName = String(mat.name || matType || "Material");
      const map = mat.map || null;
      const mapName = map ? String(map.name || "") : "";
      const img = map?.image || map?.source?.data || null;
      const width = Number(img?.width ?? 0);
      const height = Number(img?.height ?? 0);
      const matReasons = [];
      if (!map) {
        matReasons.push("missing_albedo_map");
      } else {
        if (forbidden.length > 0 && mapName) {
          const lower = mapName.toLowerCase();
          if (forbidden.some((f) => lower.includes(f))) {
            matReasons.push("forbidden_legacy_map_name");
          }
        }
        if (width > 0 && height > 0 && (width < minPx || height < minPx)) {
          matReasons.push("albedo_below_min_px");
        }
      }
      if (requireNormalMap && !mat.normalMap) matReasons.push("missing_normal_map");
      if (requireRoughnessMap && !mat.roughnessMap) matReasons.push("missing_roughness_map");
      if (matReasons.length > 0) {
        unboundCount += 1;
        findings.push({ meshName, materialName: matName, reasons: matReasons, mapName, width, height });
      } else {
        boundPbrCount += 1;
      }
    }
    if (meshHasPbr) auditedMeshes += 1;
  }

  return {
    ok: findings.length === 0 && auditedMaterials > 0,
    auditedMeshes,
    auditedMaterials,
    boundPbrCount,
    unboundCount,
    findings,
    issues: auditedMaterials === 0 ? ["no_pbr_materials_matched"] : [],
  };
}

function assert(cond, msg) {
  if (!cond) throw new Error(`ADAPTER_TEST_FAIL: ${msg}`);
}

export function runSelfTest() {
  // 1. ShaderMaterial sky dither injection + idempotency
  const skyMat = {
    fragmentShader: "void main(){ gl_FragColor = vec4(0.2, 0.4, 0.8, 1.0); #include <dithering_fragment> }",
    needsUpdate: false,
  };
  const r1 = patchSkyMaterialAntiBanding(skyMat);
  const r2 = patchSkyMaterialAntiBanding(skyMat);
  assert(r1.patched && r2.alreadyPatched, "sky dither must be idempotent");
  assert(skyMat.fragmentShader.includes("applySkyAntiBandingDither"), "dither call missing");

  // 2. Terrain coprime onBeforeCompile + cache key
  const terrainMat = { needsUpdate: false };
  patchTerrainCoprimeAntiTile(terrainMat);
  const fakeShader = {
    vertexShader: "#include <common>\nvoid main(){ #include <worldpos_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <map_fragment> }",
  };
  terrainMat.onBeforeCompile(fakeShader, null);
  assert(fakeShader.vertexShader.includes("vGameBWorldPos"), "vertex world pos missing");
  assert(fakeShader.fragmentShader.includes("sampleCoprimeAntiTile"), "fragment coprime tap missing");
  assert(fakeShader.fragmentShader.includes("computeCoprimeStochasticWeights"), "stochastic 3-tap weights missing");
  assert(terrainMat.customProgramCacheKey().includes("game_b_coprime_3tap_v1"), "cache key missing");
  let coprimeBadScaleCaught = false;
  let coprimeMissingMatCaught = false;
  try {
    patchTerrainCoprimeAntiTile({ needsUpdate: false }, { baseScaleM: -1.5 });
  } catch {
    coprimeBadScaleCaught = true;
  }
  try {
    patchTerrainCoprimeAntiTile(null);
  } catch {
    coprimeMissingMatCaught = true;
  }
  assert(coprimeBadScaleCaught && coprimeMissingMatCaught, "patchTerrainCoprimeAntiTile must reject missing material & invalid baseScaleM");
  const normTerrainMat = { needsUpdate: false };
  patchTerrainCoprimeAntiTile(normTerrainMat, { baseScaleM: 3.2, patchNormals: true });
  const fakeNormShader = {
    vertexShader: "#include <common>\nvoid main(){ #include <worldpos_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <map_fragment>\n#include <normal_fragment_maps> }",
  };
  normTerrainMat.onBeforeCompile(fakeNormShader, null);
  assert(fakeNormShader.fragmentShader.includes("sampleCoprimeNormalAntiTile(normalMap, vGameBWorldPos.xz, 3.2000)"), "stochastic 3-tap normal anti-tiling missing");

  // 3. Eye-level clarity + camera adapters on duck-typed Three objects
  const wallMat = { color: { r: 0.03, g: 0.02, b: 0.05 }, envMapIntensity: 1.5, needsUpdate: false };
  const cRes = applyEyeLevelClarityToThreeMaterial(wallMat);
  assert(cRes.adjustedColor && wallMat.needsUpdate, "wall material must update");

  let lookedAt = null;
  let projUpdated = false;
  const fakeCam = {
    fov: 58,
    position: {
      x: 0,
      y: 0,
      z: 0,
      set(x, y, z) {
        this.x = x;
        this.y = y;
        this.z = z;
      },
    },
    lookAt(x, y, z) {
      lookedAt = [x, y, z];
    },
    updateProjectionMatrix() {
      projUpdated = true;
    },
  };
  const osRes = applyOverShoulderCameraToThree(fakeCam, [0, 1.5, 0], [0.4, 0.2, 2.5], { wallHitFraction: 0.1 });
  assert(osRes.chestSafe && lookedAt !== null, "over-shoulder adapter failed");

  const chRes = applyChaseCameraToThree(fakeCam, [0, 0, 0], [0, 0, -1], { speedKmh: 210, steerInput: 0.8, dt: 0.05 });
  assert(chRes.fov > 58 && projUpdated, "chase camera adapter must update projection matrix");

  let aoDims = null;
  const fakeFoliage = { material: { alphaTest: 0.45 }, userData: {} };
  const aoRes = applyHalfResWorldAoBudget({
    width: 1600,
    height: 900,
    dpr: 1,
    aoPass: { setSize(w, h) { aoDims = [w, h]; } },
    foliageObjects: [fakeFoliage],
  });
  assert(
    aoDims && aoDims[0] === 800 && aoDims[1] === 450 && aoRes.fillRateReductionPct === 75 && fakeFoliage.userData.skipWorldAo === true,
    "half-res world AO budget failed",
  );

  // 7. Analytic wall-SDF soft volumetric smoke patch (FPS-LIke R512)
  const smokeMat = { needsUpdate: false };
  const sRes = patchSoftSmokeWallSdf(smokeMat, {
    boxes: [{ center: [0, 1.5, -5], halfExtents: [4, 1.5, 0.25] }],
    fadeMin: 0.02,
    fadeMax: 0.36,
  });
  const smokeShader = {
    vertexShader: "#include <common>\nvoid main(){ #include <project_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <alphamap_fragment> }",
  };
  smokeMat.onBeforeCompile(smokeShader, null);
  assert(
    sRes.patched &&
      smokeShader.vertexShader.includes("vGameBSmokeWorldPos") &&
      smokeShader.fragmentShader.includes("gameBWallSdf") &&
      smokeMat.customProgramCacheKey().includes("game_b_wall_sdf_smoke_v1"),
    "analytic wall-SDF smoke patch failed",
  );

  // 8. EffectComposer ping-pong MSAA elimination & depth-prepass override (MOBA-Like R515)
  const fakeComposer = { renderTarget1: { samples: 4 }, renderTarget2: { samples: 4 } };
  const compRes = applyComposerPostProcessBudget(fakeComposer, { primarySamples: 4 });
  const depthMat = createDepthPrepassOverrideMaterial({
    MeshDepthMaterial: class FakeDepth {
      constructor(opts) {
        Object.assign(this, opts);
      }
    },
  });
  assert(
    compRes.eliminatedPingPongMsaa &&
      fakeComposer.renderTarget1.samples === 4 &&
      fakeComposer.renderTarget2.samples === 0 &&
      depthMat.colorWrite === false &&
      depthMat.depthWrite === true,
    "composer post-process budget or depth prepass failed",
  );

  // 9. 5-tap equirectangular sky debanding + Rayleigh blend (FPS-LIke R518/R519)
  const skyDebandMat = {
    fragmentShader: "void main(){ gl_FragColor = vec4(0.3, 0.5, 0.85, 1.0); #include <dithering_fragment> }",
    needsUpdate: false,
  };
  const d1 = patchSkyEquirectDebanding(skyDebandMat, { radiusU: 0.002, radiusV: 0.0025, rayleighBlend: 0.25 });
  const d2 = patchSkyEquirectDebanding(skyDebandMat);
  assert(
    d1.patched &&
      d2.alreadyPatched &&
      skyDebandMat.fragmentShader.includes("sampleEquirectDeband5Tap") &&
      skyDebandMat.fragmentShader.includes("blendAnalyticRayleighSky") &&
      skyDebandMat.fragmentShader.includes("applySkyAntiBandingDither"),
    "sky equirect 5-tap debanding patch failed",
  );

  // 10. High-threshold emissive-only bloom & soft shoulder rolloff guard (FPS-LIke R518/R519)
  const badBloom = { threshold: 1.18, strength: 0.85 };
  const bAudit = auditBloomAndHighlightRolloff(badBloom, { apply: false });
  assert(!bAudit.ok && bAudit.issues.length === 2, "low-threshold bloom must be flagged");
  const bFixed = auditBloomAndHighlightRolloff(badBloom, { apply: true });
  assert(
    bFixed.ok &&
      bFixed.adjusted &&
      badBloom.threshold >= 2.55 &&
      badBloom.strength <= 0.65 &&
      bFixed.shoulderGlsl.includes("applySoftShoulderRolloff"),
    "bloom auto-clamp or shoulder rolloff GLSL failed",
  );

  // 11. Static material batching, tangent handedness flip & vehicle shadow budget (Star-Rush R510)
  const mirrorMat = [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const identMat = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const tMir = computeTransformedTangentHandedness(mirrorMat, 1);
  const tId = computeTransformedTangentHandedness(identMat, 1);
  assert(tMir.mirrored && tMir.handednessW === -1 && !tId.mirrored && tId.handednessW === 1, "tangent handedness flip failed");

  const batchPass = auditStaticMaterialBatchingPlan({
    meshes: [
      { name: "House_A", materialKey: "Stucco", castShadow: true, usesBaseContactAo: true, hasALocalPos: true, hasPerInstanceTint: true, hasVertexColors: true },
      { name: "House_B", materialKey: "Stucco", castShadow: true, usesBaseContactAo: true, hasALocalPos: true, hasPerInstanceTint: true, hasVertexColors: true },
      { name: "Tree_Pine", materialKey: "Foliage", castShadow: true },
      { name: "Car_Paint", isVehiclePart: true, materialKey: "Paint", castShadow: true },
      { name: "Car_Headlamp", isVehiclePart: true, materialKey: "HeadlampPool", castShadow: false },
    ],
  });
  assert(batchPass.ok && batchPass.beforeDrawCalls === 5 && batchPass.afterDrawCalls === 4 && batchPass.foliageKeptInstanced === 1, "static batching pass failed");

  const batchFail = auditStaticMaterialBatchingPlan({
    meshes: [
      { name: "House_Bad", materialKey: "Stucco", castShadow: true, usesBaseContactAo: true, hasALocalPos: false },
      { name: "Car_AoBad", isVehiclePart: true, materialKey: "ContactAO", castShadow: true },
    ],
  });
  assert(!batchFail.ok && batchFail.issues.length === 2, "static batching violations must be flagged");

  // 12. 9-tap oblique sky debanding (FPS R521/R524/R525) & off-lane ambient VFX budget (MOBA R530)
  const sky9Mat = {
    fragmentShader: "void main(){ gl_FragColor = vec4(0.3, 0.5, 0.85, 1.0); #include <dithering_fragment> }",
    needsUpdate: false,
  };
  const d9 = patchSkyEquirectDebanding(sky9Mat, { taps: 9, radiusU: 0.002, radiusV: 0.0025 });
  assert(d9.patched && d9.taps === 9 && sky9Mat.fragmentShader.includes("sampleEquirectDeband9Tap"), "9-tap oblique sky debanding failed");

  const vfxOk = auditOffLaneAmbientVfxBudget({
    placements: [{ z: 12.2 }, { z: -12.4 }],
    mistMaxOpacity: 0.2,
    accentLights: [{ castShadow: false }, { castShadow: false }],
    extraDrawCalls: 1,
  });
  const vfxBad = auditOffLaneAmbientVfxBudget({
    placements: [{ z: 4.5 }],
    mistMaxOpacity: 0.45,
    accentLights: [{ castShadow: true }],
    extraDrawCalls: 4,
  });
  assert(vfxOk.ok && !vfxBad.ok && vfxBad.issues.length === 4, "off-lane ambient VFX budget audit failed");

  // 13. Pure-GPU fwidth() analytical skillshot trail material (MOBA-Like R532 S1-P4C)
  const fakeThree = {
    DoubleSide: 2,
    Color: class FakeColor { constructor(hex) { this.hex = hex; } },
    ShaderMaterial: class FakeShader { constructor(opts) { Object.assign(this, opts); } },
  };
  const trailMat = createAnalyticalSkillTrailMaterial(fakeThree, { coreColor: 0xffdd88, rimColor: 0x160a22 });
  assert(
    trailMat.transparent === true &&
      trailMat.depthWrite === false &&
      trailMat.fragmentShader.includes("fwidth(") &&
      trailMat.uniforms.uTime.value === 0 &&
      trailMat.uniforms.uCoreColor.value.hex === 0xffdd88,
    "pure-GPU fwidth skill trail material failed",
  );

  // 14. Forward-biased texel-snapped shadow frustum (normal / fail / second boundary / missing input)
  const makeStubLight = () => {
    const vec = () => ({
      x: 0, y: 0, z: 0,
      set(x, y, z) { this.x = x; this.y = y; this.z = z; },
    });
    return {
      position: vec(),
      target: { position: vec(), updateMatrixWorld() {} },
      shadow: {
        mapSize: { width: 512, height: 512, set(w, h) { this.width = w; this.height = h; } },
        camera: { left: 0, right: 0, top: 0, bottom: 0, near: 0, far: 0, updateProjectionMatrix() {} },
      },
    };
  };
  const srrLight = makeStubLight();
  const srrCfg = configureTexelSnappedShadowFrustum(srrLight, {
    halfWidth: 56, halfHeight: 46, mapSize: 2048, forwardBias: 34, baselineHalfWidth: 82, baselineHalfHeight: 68,
  });
  const srrSnap = updateTexelSnappedShadowTarget(srrLight, {
    focusX: 12.345, focusY: 0, focusZ: -45.678, forwardX: 0, forwardZ: -1, forwardBias: 34, texelSizeWorld: srrCfg.texelSizeWorld, snapToTexel: true,
  });
  const srrUnsnapped = updateTexelSnappedShadowTarget(srrLight, {
    focusX: 12.345, focusY: 0, focusZ: -45.678, forwardX: 0, forwardZ: -1, forwardBias: 34, texelSizeWorld: srrCfg.texelSizeWorld, snapToTexel: false,
  });
  const badCoarse = configureTexelSnappedShadowFrustum(makeStubLight(), { halfWidth: 120, halfHeight: 120, mapSize: 2048 });
  const mobaCfg = configureTexelSnappedShadowFrustum(makeStubLight(), {
    halfWidth: 22, halfHeight: 18, mapSize: 2048, forwardBias: 0, baselineHalfWidth: 32, baselineHalfHeight: 26,
  });
  const missingLight = configureTexelSnappedShadowFrustum(null);
  assert(
    srrCfg.ok && srrCfg.densityGain === 2.16 && srrSnap.ok && srrSnap.subTexelGridError < 1e-4 &&
      srrUnsnapped.subTexelGridError > 0.1 &&
      !badCoarse.ok && badCoarse.issues.some((i) => i.startsWith("shadow_texel_too_coarse:")) &&
      mobaCfg.ok && mobaCfg.densityGain === 2.1 && mobaCfg.forwardBias === 0 &&
      !missingLight.ok && missingLight.issues.includes("missing_directional_light_shadow"),
    "forward-biased texel-snapped shadow frustum regression failed",
  );

  // 15. 0-DC 3P Fresnel silhouette rim + deterministic phase-desync locomotion (normal / fail / second boundary / missing)
  const opMat = { needsUpdate: false };
  const rimFps1 = patchSilhouetteFresnelRim(opMat, { rimColor: [0.76, 0.86, 1.0], intensity: 0.42, rimPower: 3.0, yMin: -0.25, yMax: 0.55, cacheTag: "fps_3p" });
  const rimFps2 = patchSilhouetteFresnelRim(opMat, { cacheTag: "fps_3p" });
  const rimShader = {
    vertexShader: "#include <common>\nvoid main(){ #include <beginnormal_vertex>\n#include <skinnormal_vertex>\n#include <defaultnormal_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <dithering_fragment> }",
  };
  opMat.onBeforeCompile(rimShader, null);
  const rimFallbackShader = {
    vertexShader: "#include <common>\nvoid main(){ #include <beginnormal_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <dithering_fragment> }",
  };
  opMat.onBeforeCompile(rimFallbackShader, null);
  const rimMobaMat = { needsUpdate: false };
  const rimMoba = patchSilhouetteFresnelRim(rimMobaMat, { rimColor: [0.22, 0.92, 0.88], intensity: 0.55, rimPower: 2.6, yMin: -0.1, yMax: 0.7, cacheTag: "moba_teal" });
  const rimBadWindow = patchSilhouetteFresnelRim({ needsUpdate: false }, { yMin: 0.6, yMax: 0.2, intensity: -0.1 });
  const rimMissing = patchSilhouetteFresnelRim(null);

  const locoA = computePhaseDesyncedLocomotion("op_alpha", [0, 0, -4.8], [0, 0, -1], { timeSec: 1.25 });
  const locoB = computePhaseDesyncedLocomotion("op_bravo", [0, 0, -4.8], [0, 0, -1], { timeSec: 1.25 });
  const locoStrafe = computePhaseDesyncedLocomotion("op_alpha", [4.2, 0, -0.5], [0, 0, -1], { timeSec: 1.25 });
  const locoIdle = computePhaseDesyncedLocomotion("op_alpha", [0.02, 0, 0.01], [0, 0, -1], { timeSec: 1.25 });
  const locoMoba = computePhaseDesyncedLocomotion("hero_veyra_teal", [3.0, 0, -3.0], [0.7071, 0, -0.7071], { timeSec: 2.0, maxSpeed: 5.0 });
  const locoMissing = computePhaseDesyncedLocomotion("", [NaN, 0, 0], [0, 0, 0]);
  assert(
    rimFps1.ok && rimFps1.patched && rimFps2.alreadyPatched &&
      rimShader.vertexShader.includes("inverseTransformDirection(transformedNormal, viewMatrix)") &&
      rimShader.vertexShader.indexOf("inverseTransformDirection(transformedNormal, viewMatrix)") > rimShader.vertexShader.indexOf("#include <defaultnormal_vertex>") &&
      rimFallbackShader.vertexShader.includes("normalize(mat3(modelMatrix) * objectNormal).y") &&
      rimShader.fragmentShader.includes("smoothstep(-0.2500, 0.5500, vGameBRimWorldNy)") &&
      opMat.customProgramCacheKey().includes("game_b_silhouette_rim_v1_fps_3p") &&
      rimMoba.ok && rimMoba.patched &&
      !rimBadWindow.ok && rimBadWindow.issues.includes("invalid_rim_intensity") && rimBadWindow.issues.includes("invalid_normal_y_window") &&
      !rimMissing.ok && rimMissing.issues.includes("missing_material") &&
      locoA.ok && locoB.ok && Math.abs(locoA.phaseOffsetRad - locoB.phaseOffsetRad) > 0.05 &&
      locoStrafe.ok && locoStrafe.stance === "strafe_move" && locoStrafe.strafeSpeed > 4.0 &&
      locoIdle.ok && locoIdle.stance === "athletic_combat_idle" && locoIdle.strideBlend === 0 &&
      locoMoba.ok && locoMoba.stance === "forward_move" && locoMoba.fwdRatio > 0.99 &&
      !locoMissing.ok && locoMissing.issues.includes("missing_actor_id") && locoMissing.issues.includes("invalid_world_velocity") && locoMissing.issues.includes("invalid_facing_forward"),
    "0-DC Fresnel silhouette rim & phase-desync locomotion regression failed",
  );

  // 16. 0-DC 1P muzzle-flash warm bounce illumination (FPS-LIke R537: normal / rest-restore / invalid / missing)
  let stubEmissiveHex = 0x000000;
  const vmMat = {
    emissive: { getHex: () => stubEmissiveHex, setHex: (h) => { stubEmissiveHex = h; } },
    emissiveIntensity: 0,
  };
  const flashOn = applyZeroDcMuzzleFlashBounce([vmMat], 1.0);
  const flashOff = applyZeroDcMuzzleFlashBounce([vmMat], 0.0);
  const flashBadGain = applyZeroDcMuzzleFlashBounce([vmMat], 0.5, { maxGain: 2.5 });
  const flashMissing = applyZeroDcMuzzleFlashBounce([], 0.8);
  assert(
    flashOn.ok && flashOn.active && flashOn.appliedIntensity === 0.42 && flashOn.extraDrawCalls === 0 && flashOn.extraLights === 0 &&
      flashOff.ok && !flashOff.active && vmMat.emissiveIntensity === 0 && stubEmissiveHex === 0x000000 &&
      !flashBadGain.ok && flashBadGain.issues.includes("invalid_bounce_gain") &&
      !flashMissing.ok && flashMissing.issues.includes("missing_materials"),
    "0-DC 1P muzzle-flash warm bounce regression failed",
  );

  // 17. 0-DC physical clearcoat iridescence (Star-Rush-Reborn R520: normal / non-physical / overshoot / missing)
  const carPaintStub = { isMeshPhysicalMaterial: true, clearcoat: 0, clearcoatRoughness: 0.2, iridescence: 0, iridescenceIOR: 1.3, iridescenceThicknessRange: [100, 400], needsUpdate: false };
  const iridOk = configurePhysicalClearcoatIridescence(carPaintStub, { iridescence: 0.24 });
  const iridNonPhys = configurePhysicalClearcoatIridescence({ isMeshStandardMaterial: true });
  const iridOvershoot = configurePhysicalClearcoatIridescence(carPaintStub, { iridescence: 0.85 });
  const iridMissing = configurePhysicalClearcoatIridescence(null);
  assert(
    iridOk.ok && iridOk.extraDrawCalls === 0 && carPaintStub.iridescence === 0.24 && carPaintStub.clearcoat === 1.0 && carPaintStub.needsUpdate === true &&
      !iridNonPhys.ok && iridNonPhys.issues.includes("requires_mesh_physical_material") &&
      !iridOvershoot.ok && iridOvershoot.issues.includes("iridescence_out_of_budget") &&
      !iridMissing.ok && iridMissing.issues.includes("missing_material"),
    "0-DC physical clearcoat iridescence regression failed",
  );

  // 18. 0-DC ember death dissolve (MOBA-Like R552: normal + chained rim / idempotent / invalid / missing)
  const dissolveMat = { userData: {}, needsUpdate: false };
  const chainedRim = patchSilhouetteFresnelRim(dissolveMat, { cacheTag: "dissolve_chain" });
  const dissolveOk = patchZeroDcEmberDissolve(dissolveMat, { initialProgress: 0.25, cacheTag: "moba_hero" });
  const dissolveAgain = patchZeroDcEmberDissolve(dissolveMat, { initialProgress: 0.9 });
  const dissolveShader = {
    uniforms: {},
    vertexShader: "#include <common>\n#include <beginnormal_vertex>\n#include <defaultnormal_vertex>\n#include <begin_vertex>\nvoid main() {}",
    fragmentShader: "#include <common>\nvoid main() {\n#include <tonemapping_fragment>\n#include <dithering_fragment>\n}",
  };
  dissolveMat.onBeforeCompile(dissolveShader);
  const progUpdated = dissolveOk.setProgress(0.65);
  const progNaNRejected = dissolveOk.setProgress(Number.NaN);
  const dissolveBadProg = patchZeroDcEmberDissolve({}, { initialProgress: 1.5 });
  const dissolveBadWidth = patchZeroDcEmberDissolve({}, { edgeWidth: 0.9 });
  const dissolveMissing = patchZeroDcEmberDissolve(null);
  assert(
    chainedRim.ok && dissolveOk.ok && dissolveOk.patched && dissolveOk.extraDrawCalls === 0 &&
      dissolveAgain.ok && dissolveAgain.alreadyPatched &&
      progUpdated && !progNaNRejected && dissolveShader.uniforms.uAaaDissolve.value === 0.65 &&
      dissolveShader.vertexShader.includes("vAaaDissolvePos = position;") &&
      dissolveShader.vertexShader.includes("vGameBRimWorldNy") &&
      dissolveShader.fragmentShader.includes(EMBER_DISSOLVE_MARKER) &&
      dissolveShader.fragmentShader.includes("GAME_B_SILHOUETTE_FRESNEL_RIM") &&
      dissolveMat.customProgramCacheKey().includes("game_b_ember_dissolve_v1_moba_hero") &&
      !dissolveBadProg.ok && dissolveBadProg.issues.includes("invalid_dissolve_progress") &&
      !dissolveBadWidth.ok && dissolveBadWidth.issues.includes("invalid_edge_width") &&
      !dissolveMissing.ok && dissolveMissing.issues.includes("missing_material"),
    "0-DC ember dissolve regression failed",
  );

  // 19. +1 DC InstancedMesh ground contact AO pool (FPS-LIke R543: normal stances + invalid/missing guards)
  class MockVec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
  }
  class MockEuler {
    constructor(x = 0, y = 0, z = 0, o = "XYZ") { this.x = x; this.y = y; this.z = z; this.order = o; }
    set(x, y, z, o = "XYZ") { this.x = x; this.y = y; this.z = z; this.order = o; return this; }
  }
  class MockQuat {
    setFromEuler(e) { this.yaw = e.y; return this; }
  }
  class MockMat4 {
    compose(p, q, s) { this.pos = { ...p }; this.yaw = q.yaw; this.scale = { ...s }; return this; }
  }
  const mockThree = {
    PlaneGeometry: class { rotateX(a) { this.rotX = a; } },
    ShaderMaterial: class { constructor(opts) { Object.assign(this, opts); } },
    InstancedMesh: class {
      constructor(g, m, c) { this.geometry = g; this.material = m; this.capacity = c; this.count = 0; this.matrices = []; this.instanceMatrix = { needsUpdate: false }; }
      setMatrixAt(i, mat) { this.matrices[i] = { pos: { ...mat.pos }, scale: { ...mat.scale }, yaw: mat.yaw }; }
    },
    Matrix4: MockMat4,
    Vector3: MockVec3,
    Quaternion: MockQuat,
    Euler: MockEuler,
  };
  const aoPool = createInstancedGroundContactAoPool(mockThree, { maxInstances: 16, maxAlpha: 0.65 });
  const aoUpd = aoPool.updateInstances([
    { x: 1, y: 0, z: 2, yawRad: 0, stance: "standing" },
    { x: 3, y: 0, z: 4, yawRad: 0, stance: "crouching" },
    { x: 5, y: 0, z: 6, yawRad: 0, stance: "prone" },
    { x: 9, y: 0, z: 9, visible: false },
  ]);
  const aoBadEntries = aoPool.updateInstances("not-array");
  const aoBadAlpha = createInstancedGroundContactAoPool(mockThree, { maxAlpha: 0.95 });
  const aoBadCap = createInstancedGroundContactAoPool(mockThree, { maxInstances: 0 });
  const aoColdTintRejected = createInstancedGroundContactAoPool(mockThree, { colorHex: 0x05070a, maxBlueToRedRatio: 1.15 });
  const aoMissingThree = createInstancedGroundContactAoPool(null);
  assert(
    aoPool.ok && aoPool.extraDrawCalls === 1 && aoPool.maxAlpha === 0.54 &&
      aoPool.shadowBlueToRedRatio <= 1.0 &&
      aoPool.material.depthWrite === false && aoPool.material.polygonOffsetFactor === -1 &&
      aoPool.mesh.userData.noShadow === true && aoPool.mesh.castShadow === false &&
      aoUpd.ok && aoUpd.activeCount === 3 && aoPool.mesh.count === 3 &&
      Math.abs(aoPool.mesh.matrices[2].pos.z - 6.34) < 1e-4 &&
      Math.abs(aoPool.mesh.matrices[2].scale.z - 1.28) < 1e-4 &&
      !aoBadEntries.ok && !aoBadAlpha.ok && aoBadAlpha.issues.includes("invalid_max_alpha") &&
      !aoBadCap.ok && aoBadCap.issues.includes("invalid_max_instances") &&
      !aoColdTintRejected.ok && aoColdTintRejected.issues.includes("cold_contact_ao_tint") &&
      !aoMissingThree.ok && aoMissingThree.issues.includes("missing_three_namespace"),
    "+1 DC InstancedMesh ground contact AO pool regression failed",
  );

  // 20. 0-DC GPU Fresnel hit-flash (MOBA-Like R555: chained with rim + dissolve + 95ms decay + invalid/missing guards)
  const hitFlashRes = patchZeroDcFresnelHitFlash(dissolveMat, { decayMs: 95, cacheTag: "moba_hero" });
  const hitFlashAgain = patchZeroDcFresnelHitFlash(dissolveMat, { decayMs: 95, cacheTag: "moba_hero" });
  const hitShader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){ #include <begin_vertex>\n#include <defaultnormal_vertex>\n}",
    fragmentShader: "#include <common>\nvoid main(){ #include <tonemapping_fragment> }",
  };
  dissolveMat.onBeforeCompile(hitShader, null);
  const trigOk = hitFlashRes.trigger(1.0);
  const halfStep = hitFlashRes.update(0.0475);
  const midVal = hitShader.uniforms.uAaaHitImpulse.value;
  const fullStep = hitFlashRes.update(0.1);
  const hitBadDecay = patchZeroDcFresnelHitFlash({}, { decayMs: 5 });
  const hitMissing = patchZeroDcFresnelHitFlash(null);
  assert(
    hitFlashRes.ok && hitFlashRes.patched && hitFlashRes.extraDrawCalls === 0 &&
      hitFlashAgain.ok && hitFlashAgain.alreadyPatched &&
      trigOk && halfStep && midVal > 0.45 && midVal < 0.55 &&
      fullStep && hitShader.uniforms.uAaaHitImpulse.value === 0 &&
      hitShader.fragmentShader.includes(FRESNEL_HIT_FLASH_MARKER) &&
      hitShader.fragmentShader.includes(EMBER_DISSOLVE_MARKER) &&
      hitShader.fragmentShader.includes("GAME_B_SILHOUETTE_FRESNEL_RIM") &&
      dissolveMat.customProgramCacheKey().includes("game_b_hit_flash_v1_moba_hero") &&
      !hitBadDecay.ok && hitBadDecay.issues.includes("invalid_decay_ms") &&
      !hitMissing.ok && hitMissing.issues.includes("missing_material"),
    "0-DC GPU Fresnel hit-flash regression failed",
  );

  // 21. 1-DC Volumetric Fresnel beacon (Star-Rush-Reborn R526 lighthouse sweep + MOBA R555/R557 vertical pillar)
  const mockBeaconThree = {
    AdditiveBlending: 2,
    DoubleSide: 2,
    CylinderGeometry: class {
      constructor(rt, rb, h, segs, hs, openEnded) {
        this.rt = rt; this.rb = rb; this.h = h; this.segs = segs; this.openEnded = openEnded;
      }
      translate(x, y, z) { this.tx = [x, y, z]; }
      rotateX(a) { this.rx = a; }
    },
    ShaderMaterial: class { constructor(opts) { Object.assign(this, opts); } },
    Mesh: class {
      constructor(g, m) { this.geometry = g; this.material = m; this.rotation = { x: 0, y: 0, z: 0 }; }
    },
  };
  const lighthouse = createVolumetricFresnelBeacon(mockBeaconThree, { mode: "lighthouse_sweep", sweepSpeedRad: 0.5 });
  const pillar = createVolumetricFresnelBeacon(mockBeaconThree, { mode: "vertical_pillar", radius: 1.5, length: 24 });
  const lhUpd = lighthouse.update(2.0);
  const badBeaconMode = createVolumetricFresnelBeacon(mockBeaconThree, { mode: "invalid_mode" });
  const missingBeaconThree = createVolumetricFresnelBeacon(null);
  assert(
    lighthouse.ok && lighthouse.extraDrawCalls === 1 && lighthouse.mesh.userData.noShadow === true &&
      lighthouse.material.depthWrite === false && lighthouse.material.blending === 2 &&
      lhUpd && Math.abs(lighthouse.mesh.rotation.y - 1.0) < 1e-6 && lighthouse.uniforms.uTime.value === 2.0 &&
      pillar.ok && pillar.uniforms.uIsSweep.value === 0.0 && pillar.geometry.openEnded === true &&
      !badBeaconMode.ok && badBeaconMode.issues.includes("invalid_beacon_mode") &&
      !missingBeaconThree.ok && missingBeaconThree.issues.includes("missing_three_namespace"),
    "1-DC volumetric Fresnel beacon regression failed",
  );

  // 22. Deterministic simSeconds fwidth() tactical ring shader (FPS R546 + MOBA R558/R560)
  const mockRingThree = {
    AdditiveBlending: 2,
    NormalBlending: 1,
    DoubleSide: 2,
    PlaneGeometry: class {
      constructor(w, h) { this.w = w; this.h = h; }
      rotateX(a) { this.rx = a; }
    },
    ShaderMaterial: class { constructor(opts) { Object.assign(this, opts); } },
    Mesh: class {
      constructor(g, m) { this.geometry = g; this.material = m; this.position = { x: 0, y: 0, z: 0, set(x, y, z) { this.x = x; this.y = y; this.z = z; } }; }
    },
  };
  const beaconRing = createDeterministicTacticalRingMaterial(mockRingThree, { mode: "beacon_perimeter", radius: 1.4 });
  const sonarRing = createDeterministicTacticalRingMaterial(mockRingThree, { mode: "sonar_pulse", radius: 2.0 });
  const bezelRing = createDeterministicTacticalRingMaterial(mockRingThree, { mode: "faction_bezel", radius: 1.2 });
  const simOk = beaconRing.setSimSeconds(3.25);
  const simBad = beaconRing.setSimSeconds(-1);
  const badRingMode = createDeterministicTacticalRingMaterial(mockRingThree, { mode: "bad_mode" });
  const missingRingThree = createDeterministicTacticalRingMaterial(null);
  assert(
    beaconRing.ok && beaconRing.extraDrawCalls === 1 && beaconRing.material.blending === 2 &&
      beaconRing.material.polygonOffsetFactor === -2 && beaconRing.material.depthWrite === false &&
      beaconRing.material.fragmentShader.includes("GAME_B_DETERMINISTIC_FWIDTH_TACTICAL_RING_V1") &&
      beaconRing.material.fragmentShader.includes("fwidth(") &&
      simOk && beaconRing.uniforms.uSimSeconds.value === 3.25 && !simBad &&
      sonarRing.ok && sonarRing.uniforms.uMode.value === 1.0 &&
      bezelRing.ok && bezelRing.uniforms.uMode.value === 2.0 && bezelRing.material.blending === 1 &&
      !badRingMode.ok && badRingMode.issues.includes("invalid_ring_mode") &&
      !missingRingThree.ok && missingRingThree.issues.includes("missing_three_namespace"),
    "Deterministic fwidth tactical ring shader regression failed",
  );

  // 23. 0-DC terrain PBR (per-biome wet-shore roughness + view-space cliff strata + pre-ACES Mie/Rayleigh)
  const mockTerrainMat = { userData: {}, envMapIntensity: 0.5, needsUpdate: false };
  const terrOk = patchZeroDcTerrainAerialAndWetShore(mockTerrainMat, {
    wetShoreMaxY: 1.4,
    wetRoughness: 0.14,
    dryRoughness: 0.88,
    strataStrength: 0.24,
    aerialDensity: 0.0045,
  });
  const terrIdem = patchZeroDcTerrainAerialAndWetShore(mockTerrainMat);
  const mockTerrShader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){\n#include <worldpos_vertex>\n}",
    fragmentShader:
      "#include <common>\nvoid main(){\n#include <roughnessmap_fragment>\n#include <normal_fragment_maps>\n#include <opaque_fragment>\n#include <tonemapping_fragment>\n}",
  };
  mockTerrainMat.onBeforeCompile(mockTerrShader, null);
  const badTerrMat = patchZeroDcTerrainAerialAndWetShore(null);
  const badTerrParams = patchZeroDcTerrainAerialAndWetShore({ userData: {} }, {
    wetRoughness: 0.9,
    sunDirection: [0, 0, 0],
    aerialDensity: 0.2,
  });
  assert(
    terrOk.ok && terrOk.patched && terrOk.extraDrawCalls === 0 && terrOk.extraTextures === 0 &&
      terrIdem.ok && terrIdem.alreadyPatched && !terrIdem.patched &&
      Math.abs(mockTerrainMat.envMapIntensity - 0.95) < 1e-6 &&
      mockTerrShader.vertexShader.includes("vGbTerrainViewUp") &&
      mockTerrShader.vertexShader.includes("vGbTerrainViewRight") &&
      !mockTerrShader.fragmentShader.includes("dFdx") &&
      !mockTerrShader.fragmentShader.includes("dFdy") &&
      mockTerrShader.fragmentShader.includes("uGbWetRoughness") &&
      mockTerrShader.fragmentShader.includes("uGbStrataStrength") &&
      mockTerrShader.fragmentShader.indexOf("outgoingLight = mix(outgoingLight, gbAerialCol, gbHaze)") <
        mockTerrShader.fragmentShader.indexOf("#include <opaque_fragment>") &&
      terrOk.setSunDirection([1, 1, 0]) && !terrOk.setSunDirection([0, 0, 0]) &&
      terrOk.setAerialDensity(0.006) && !terrOk.setAerialDensity(-0.1) &&
      !badTerrMat.ok && badTerrMat.issues.includes("missing_material") &&
      !badTerrParams.ok && badTerrParams.issues.includes("invalid_wet_roughness") &&
      badTerrParams.issues.includes("invalid_sun_direction") &&
      badTerrParams.issues.includes("invalid_aerial_density"),
    "0-DC terrain wet-shore/strata/pre-ACES aerial regression failed",
  );

  // 24. 0-DC unified pre-ACES aerial perspective across architecture/foliage/landmarks (SRR R529)
  const uniMatA = { userData: {}, needsUpdate: false };
  const uniMatB = { userData: {}, needsUpdate: false };
  const uniOk = patchZeroDcUnifiedPreAcesAerial([uniMatA, uniMatB], { seaLevel: 1.5, aerialDensity: 0.0044, cacheTag: "coast" });
  const uniIdem = patchZeroDcUnifiedPreAcesAerial([uniMatA, uniMatB]);
  const uniShader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){\n#include <worldpos_vertex>\n}",
    fragmentShader: "#include <common>\nvoid main(){\n#include <opaque_fragment>\n#include <tonemapping_fragment>\n}",
  };
  uniMatA.onBeforeCompile(uniShader, null);
  const uniMissing = patchZeroDcUnifiedPreAcesAerial([]);
  const uniInvalid = patchZeroDcUnifiedPreAcesAerial([{}], { sunDirection: [0, 0, 0], seaLevel: 500, heightFalloff: -1 });
  assert(
    uniOk.ok && uniOk.patchedCount === 2 && uniOk.alreadyPatchedCount === 0 &&
      uniOk.extraDrawCalls === 0 && uniOk.extraTextures === 0 &&
      uniIdem.ok && uniIdem.patchedCount === 0 && uniIdem.alreadyPatchedCount === 2 &&
      uniShader.vertexShader.includes("USE_INSTANCING") &&
      uniShader.vertexShader.includes("vGbUniAerialWorldPos") &&
      uniShader.fragmentShader.includes("uGbUniSeaLevel") &&
      uniShader.fragmentShader.indexOf("outgoingLight = mix(outgoingLight, gbUniCol, gbUniHaze);") <
        uniShader.fragmentShader.indexOf("#include <opaque_fragment>") &&
      uniOk.setSeaLevel(2.5) && uniOk.uniforms.uGbUniSeaLevel.value === 2.5 && !uniOk.setSeaLevel(999) &&
      uniOk.setSunDirection([0, 1, 0]) && !uniOk.setSunDirection([0, 0, 0]) &&
      !uniMissing.ok && uniMissing.issues.includes("missing_materials") &&
      !uniInvalid.ok && uniInvalid.issues.includes("invalid_sun_direction") &&
      uniInvalid.issues.includes("invalid_sea_level") && uniInvalid.issues.includes("invalid_height_falloff"),
    "0-DC unified pre-ACES aerial perspective regression failed",
  );

  // 25. 0-DC/0-pass fused 1P combat post-FX with center 36% crosshair protection & idle/observer bypass (FPS R549)
  const mockGradeMat = {
    uniforms: { tDiffuse: { value: null } },
    fragmentShader: "varying vec2 vUv;\nvoid main(){ gl_FragColor = vec4(0.5, 0.5, 0.5, 1.0); #include <dithering_fragment> }",
    needsUpdate: false,
  };
  const cfxOk = patchZeroDcFusedCombatPostFx(mockGradeMat, { centerSafeRadius: 0.36 });
  const cfxIdem = patchZeroDcFusedCombatPostFx(mockGradeMat);
  const cfxActive = cfxOk.setCombatState({ damageFlash: 0.8, lowHp: 0.6, muzzleFlash: 0.5, observerBypass: false, simSeconds: 1.2 });
  const cfxObs = cfxOk.setCombatState({ damageFlash: 0.8, lowHp: 0.6, muzzleFlash: 0.5, observerBypass: true, simSeconds: 1.5 });
  const cfxRest = cfxOk.resetToRest();
  const cfxBadState = cfxOk.setCombatState({ damageFlash: NaN });
  const cfxMissing = patchZeroDcFusedCombatPostFx(null);
  const cfxInvalid = patchZeroDcFusedCombatPostFx({ fragmentShader: "void main(){}" }, { centerSafeRadius: 0.05, maxLowHpDesat: 2.0 });
  assert(
    cfxOk.ok && cfxOk.patched && cfxOk.extraPasses === 0 && cfxOk.extraDrawCalls === 0 && cfxOk.extraTextures === 0 &&
      cfxIdem.ok && cfxIdem.alreadyPatched && !cfxIdem.patched &&
      mockGradeMat.fragmentShader.includes(FUSED_COMBAT_POSTFX_MARKER) &&
      mockGradeMat.fragmentShader.includes("uGbObserverBypass < 0.5") &&
      mockGradeMat.fragmentShader.includes("uGbCenterSafeRadius") &&
      cfxActive.ok && cfxActive.active && !cfxActive.bypassed &&
      cfxObs.ok && !cfxObs.active && cfxObs.bypassed &&
      cfxOk.uniforms.uGbDamageFlash.value === 0 && cfxOk.uniforms.uGbLowHp.value === 0 && cfxOk.uniforms.uGbMuzzleFlash.value === 0 &&
      cfxRest.ok && !cfxRest.active && !cfxRest.bypassed &&
      !cfxBadState.ok && cfxBadState.issues.includes("invalid_combat_fx_state") &&
      !cfxMissing.ok && cfxMissing.issues.includes("missing_grade_shader_material") &&
      !cfxInvalid.ok && cfxInvalid.issues.includes("invalid_center_safe_radius") &&
      cfxInvalid.issues.includes("invalid_low_hp_desat"),
    "0-DC fused 1P combat post-FX regression failed",
  );

  // 26. 0-DC asphalt start-distance aerial + sunset aggregate micro-glint (SRR R531 aaa-asphalt-v7)
  const asphaltMat = { userData: {}, needsUpdate: false };
  const aspOk = patchZeroDcUnifiedPreAcesAerial([asphaltMat], {
    aerialStartDist: 85.0,
    microGlintStrength: 0.28,
    microGlintRange: [18.0, 95.0],
    microGlintScale: 16.0,
    cacheTag: "asphalt_v7",
  });
  const aspShader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){\n#include <worldpos_vertex>\n}",
    fragmentShader: "#include <common>\nvoid main(){\n#include <opaque_fragment>\n#include <tonemapping_fragment>\n}",
  };
  asphaltMat.onBeforeCompile(aspShader, null);
  const aspBad = patchZeroDcUnifiedPreAcesAerial([{}], {
    aerialStartDist: -5,
    microGlintStrength: 2.0,
    microGlintRange: [95, 18],
    microGlintScale: 0.2,
  });
  assert(
    aspOk.ok && aspOk.patchedCount === 1 && aspOk.extraDrawCalls === 0 && aspOk.extraTextures === 0 &&
      aspOk.uniforms.uGbUniAerialStartDist.value === 85 &&
      aspOk.uniforms.uGbUniMicroGlintStrength.value === 0.28 &&
      aspOk.uniforms.uGbUniGlintNear.value === 18 &&
      aspOk.uniforms.uGbUniGlintFar.value === 95 &&
      aspShader.fragmentShader.includes("uGbUniAerialStartDist") &&
      aspShader.fragmentShader.includes("uGbUniMicroGlintStrength") &&
      aspShader.fragmentShader.indexOf("outgoingLight += uGbUniGlintColor") <
        aspShader.fragmentShader.indexOf("outgoingLight = mix(outgoingLight, gbUniCol, gbUniHaze);") &&
      !aspBad.ok &&
      aspBad.issues.includes("invalid_aerial_start_dist") &&
      aspBad.issues.includes("invalid_micro_glint_strength") &&
      aspBad.issues.includes("invalid_micro_glint_range") &&
      aspBad.issues.includes("invalid_micro_glint_scale"),
    "0-DC asphalt start-distance aerial + sunset aggregate micro-glint regression failed",
  );

  // 27. Post-OutputPass 8-bit sRGB-safe NormalBlending guard for volumetric Fresnel beacon (FPS R567)
  const srgbStubThree = {
    NormalBlending: 1,
    AdditiveBlending: 2,
    DoubleSide: 2,
    CylinderGeometry: class { translate() {} rotateX() {} },
    PlaneGeometry: class { rotateX() {} },
    ShaderMaterial: class { constructor(cfg) { Object.assign(this, cfg); } },
    Mesh: class { constructor(g, m) { this.geometry = g; this.material = m; this.rotation = { y: 0 }; this.position = { set() {} }; } },
  };
  const beaconSrgb = createVolumetricFresnelBeacon(srgbStubThree, {
    mode: "vertical_pillar",
    intensity: 2.4,
    postTonemapSrgbSafe: true,
  });
  const beaconBadFlag = createVolumetricFresnelBeacon(srgbStubThree, {
    postTonemapSrgbSafe: "yes",
  });
  assert(
    beaconSrgb.ok && beaconSrgb.postTonemapSrgbSafe === true &&
      beaconSrgb.material.blending === srgbStubThree.NormalBlending &&
      beaconSrgb.uniforms.uIntensity.value === 1.0 &&
      beaconSrgb.uniforms.uPostTonemapSrgbSafe.value === 1.0 &&
      beaconSrgb.material.fragmentShader.includes("uPostTonemapSrgbSafe") &&
      !beaconBadFlag.ok && beaconBadFlag.issues.includes("invalid_post_tonemap_srgb_safe"),
    "post-tonemap sRGB-safe volumetric Fresnel beacon regression failed",
  );

  // 28. Post-OutputPass 8-bit sRGB-safe NormalBlending guard for tactical rings (FPS R567)
  const ringHdr = createDeterministicTacticalRingMaterial(srgbStubThree, {
    mode: "sonar_pulse",
    hdrGain: 2.2,
  });
  const ringSrgb = createDeterministicTacticalRingMaterial(srgbStubThree, {
    mode: "sonar_pulse",
    hdrGain: 2.2,
    postTonemapSrgbSafe: true,
  });
  const ringBadFlag = createDeterministicTacticalRingMaterial(srgbStubThree, {
    mode: "beacon_perimeter",
    postTonemapSrgbSafe: 1,
  });
  assert(
    ringHdr.ok && ringHdr.material.blending === srgbStubThree.AdditiveBlending &&
      ringHdr.uniforms.uHdrGain.value === 2.2 &&
      ringSrgb.ok && ringSrgb.postTonemapSrgbSafe === true &&
      ringSrgb.material.blending === srgbStubThree.NormalBlending &&
      ringSrgb.uniforms.uHdrGain.value === 1.0 &&
      ringSrgb.uniforms.uPostTonemapSrgbSafe.value === 1.0 &&
      ringSrgb.material.fragmentShader.includes("uPostTonemapSrgbSafe") &&
      !ringBadFlag.ok && ringBadFlag.issues.includes("invalid_post_tonemap_srgb_safe"),
    "post-tonemap sRGB-safe tactical ring regression failed",
  );

  // 29. Wet-surface / backlit puddle roughness floor guard (Star-Rush-Reborn R555: roadClip 2.29%->0.09%)
  const wetOk = auditWetSurfaceRoughnessFloor([
    { name: "Asphalt_WetSafe", roughness: 0.22, clearcoat: 0.4, clearcoatRoughness: 0.18 },
  ]);
  const wetMirrorMat = { name: "Asphalt_MirrorGlare", roughness: 0.05, clearcoat: 0.65, clearcoatRoughness: 0.025 };
  const wetFail = auditWetSurfaceRoughnessFloor([wetMirrorMat]);
  const wetClamped = auditWetSurfaceRoughnessFloor([wetMirrorMat], { apply: true });
  const wetEmpty = auditWetSurfaceRoughnessFloor([]);
  const wetBadFloor = auditWetSurfaceRoughnessFloor([wetMirrorMat], { minRoughness: -0.1 });
  assert(
    wetOk.ok && wetOk.violations.length === 0 && wetOk.clampedCount === 0 &&
      !wetFail.ok && wetFail.violations.includes("roughness_below_wet_floor") &&
      wetFail.violations.includes("clearcoat_roughness_below_wet_floor") &&
      wetClamped.ok && wetClamped.clampedCount === 1 &&
      wetMirrorMat.roughness === 0.16 && wetMirrorMat.clearcoatRoughness === 0.15 &&
      !wetEmpty.ok && wetEmpty.issues.includes("missing_materials") &&
      !wetBadFloor.ok && wetBadFloor.issues.includes("invalid_roughness_floor"),
    "auditWetSurfaceRoughnessFloor normal/glare/clamp/invalid regression failed",
  );

  // 30. Ground normal-grain budget guard (FPS-LIke R577: floor.normalScale 0.92 -> <=0.62 calm tactical readability)
  const calmFloorMat = { name: "Courtyard_CalmStone", normalScale: { x: 0.48, y: 0.48 } };
  const noisyFloorMat = { name: "Courtyard_NoisyStone", normalScale: { x: 0.92, y: 0.92 } };
  const gNormOk = auditGroundNormalGrainBudget([calmFloorMat]);
  const gNormFail = auditGroundNormalGrainBudget([noisyFloorMat]);
  const gNormClamp = auditGroundNormalGrainBudget([noisyFloorMat], { maxNormalScale: 0.55, apply: true });
  const gNormEmpty = auditGroundNormalGrainBudget([]);
  const gNormBadCap = auditGroundNormalGrainBudget([calmFloorMat], { maxNormalScale: 0 });
  assert(
    gNormOk.ok && gNormOk.violations.length === 0 && gNormOk.clampedCount === 0 &&
      !gNormFail.ok && gNormFail.violations.includes("normal_scale_exceeds_grain_budget") &&
      gNormClamp.ok && gNormClamp.clampedCount === 1 && gNormClamp.extraDrawCalls === 0 &&
      Math.abs(noisyFloorMat.normalScale.x - 0.55) < 1e-6 &&
      Math.abs(noisyFloorMat.normalScale.y - 0.55) < 1e-6 &&
      !gNormEmpty.ok && gNormEmpty.issues.includes("missing_materials") &&
      !gNormBadCap.ok && gNormBadCap.issues.includes("invalid_normal_scale_cap"),
    "auditGroundNormalGrainBudget normal/noisy/clamp/invalid regression failed",
  );

  // 31. Optional aoMapIntensity grain/shadow-crush budget (FPS-LIke R578: floor.normalScale 0.92->0.42 & aoMapIntensity 0.36->0.26)
  const harshFloorAoMat = { name: "Courtyard_HarshAoStone", normalScale: { x: 0.92, y: 0.92 }, aoMapIntensity: 0.36 };
  const gAoFail = auditGroundNormalGrainBudget([harshFloorAoMat], { maxNormalScale: 0.42, maxAoMapIntensity: 0.26 });
  const gAoClamp = auditGroundNormalGrainBudget([harshFloorAoMat], { maxNormalScale: 0.42, maxAoMapIntensity: 0.26, apply: true });
  const gAoBadCap = auditGroundNormalGrainBudget([harshFloorAoMat], { maxAoMapIntensity: -0.1 });
  assert(
    !gAoFail.ok &&
      gAoFail.violations.includes("normal_scale_exceeds_grain_budget") &&
      gAoFail.violations.includes("ao_map_intensity_exceeds_grain_budget") &&
      gAoClamp.ok && gAoClamp.clampedCount === 1 && gAoClamp.extraDrawCalls === 0 &&
      Math.abs(harshFloorAoMat.normalScale.x - 0.42) < 1e-6 &&
      Math.abs(harshFloorAoMat.aoMapIntensity - 0.26) < 1e-6 &&
      !gAoBadCap.ok && gAoBadCap.issues.includes("invalid_ao_map_intensity_cap"),
    "auditGroundNormalGrainBudget aoMapIntensity regression failed",
  );

  // 32. +0 DC frame-scoped emissive surge with try/finally exact restore (absorbs MOBA-Like R596)
  const surgeMatA = { name: "HeroArmor", emissiveIntensity: 0.2, emissive: { r: 0.1, g: 0.2, b: 0.3 } };
  const surgeMatB = { name: "HeroWeapon", emissiveIntensity: 1.0, emissive: { r: 0.4, g: 0.5, b: 0.6 } };
  const plainMat = { name: "PlainMat" };
  let insideA = 0;
  let insideB = 0;
  let insideTintR = 0;
  const surgeOk = withScopedEmissiveSurge(
    [surgeMatA, surgeMatB, plainMat],
    { boost: 0.85, tintHex: 0xffc864, maxIntensity: 1.5 },
    () => {
      insideA = surgeMatA.emissiveIntensity;
      insideB = surgeMatB.emissiveIntensity;
      insideTintR = surgeMatA.emissive.r;
      return "rendered";
    },
  );
  let threwCaught = false;
  try {
    withScopedEmissiveSurge([surgeMatA], { boost: 0.9, tintHex: 0xffe080, maxIntensity: 1.8 }, () => {
      throw new Error("SIMULATED_RENDER_FAILURE");
    });
  } catch (e) {
    threwCaught = String(e?.message || "").includes("SIMULATED_RENDER_FAILURE");
  }
  const surgeNoFn = withScopedEmissiveSurge([surgeMatA], { boost: 0.5 }, null);
  const surgeNoMats = withScopedEmissiveSurge([], { boost: 0.5 }, () => {});
  const surgeNegBoost = withScopedEmissiveSurge([surgeMatA], { boost: -0.2 }, () => {});
  const surgePlainOnly = withScopedEmissiveSurge([plainMat], { boost: 0.4 }, () => {});
  assert(
    surgeOk.ok && surgeOk.appliedCount === 2 && surgeOk.skippedCount === 1 &&
      surgeOk.restoredCount === 2 && surgeOk.extraDrawCalls === 0 && surgeOk.result === "rendered" &&
      Math.abs(insideA - 1.05) < 1e-6 && Math.abs(insideB - 1.5) < 1e-6 &&
      Math.abs(insideTintR - 1.0) < 1e-6 &&
      Math.abs(surgeMatA.emissiveIntensity - 0.2) < 1e-6 &&
      Math.abs(surgeMatB.emissiveIntensity - 1.0) < 1e-6 &&
      Math.abs(surgeMatA.emissive.r - 0.1) < 1e-6 &&
      Math.abs(surgeMatA.emissive.g - 0.2) < 1e-6 &&
      Math.abs(surgeMatA.emissive.b - 0.3) < 1e-6 &&
      threwCaught &&
      !surgeNoFn.ok && surgeNoFn.issues.includes("missing_render_callback") &&
      !surgeNoMats.ok && surgeNoMats.issues.includes("missing_materials") &&
      !surgeNegBoost.ok && surgeNegBoost.issues.includes("invalid_emissive_boost") &&
      !surgePlainOnly.ok && surgePlainOnly.issues.includes("no_emissive_materials"),
    "withScopedEmissiveSurge normal/exception/invalid regression failed",
  );

  // 33. Live pixel-to-mesh Raycaster diagnostic helper (absorbs FPS-LIke R582)
  const mockRayThree = {
    Vector2: class {
      constructor(x, y) { this.x = x; this.y = y; }
    },
    Raycaster: class {
      setFromCamera(ndc, cam) { this.ndc = ndc; this.cam = cam; }
      intersectObject(scn) { return scn.mockHits || []; }
    },
  };
  const mockSceneHits = {
    mockHits: [
      {
        distance: 4.2,
        point: { x: -4.6, y: 0.12, z: -8.0 },
        object: {
          name: "WallFootGrimeOverlay",
          material: { type: "MeshStandardMaterial", transparent: true, opacity: 0.35, color: { getHex: () => 0x8a8275 } },
        },
      },
      {
        distance: 4.25,
        point: { x: -4.62, y: 0.12, z: -8.01 },
        object: {
          name: "CourtyardDividerWall",
          material: { type: "MeshStandardMaterial", transparent: false, opacity: 1.0, vertexColors: true, aoMapIntensity: 0.26, color: { getHex: () => 0x223344 }, emissive: { getHex: () => 0x000000 } },
        },
      },
    ],
  };
  const rayOk = inspectScreenPixelWithRaycaster(mockRayThree, {}, mockSceneHits, {
    pixelX: 1100,
    pixelY: 600,
    viewportWidth: 1280,
    viewportHeight: 720,
  });
  const rayOob = inspectScreenPixelWithRaycaster(mockRayThree, {}, mockSceneHits, {
    pixelX: 1300,
    pixelY: 600,
    viewportWidth: 1280,
    viewportHeight: 720,
  });
  const rayMissing = inspectScreenPixelWithRaycaster(null, null, null, {
    pixelX: 100,
    pixelY: 100,
    viewportWidth: 1280,
    viewportHeight: 720,
  });
  assert(
    rayOk.ok && rayOk.hitCount === 2 &&
      rayOk.hits[0].meshName === "WallFootGrimeOverlay" && rayOk.hits[0].transparent === true &&
      rayOk.firstOpaqueHit?.meshName === "CourtyardDividerWall" &&
      rayOk.firstOpaqueHit?.colorHex === 0x223344 &&
      rayOk.firstOpaqueHit?.vertexColors === true &&
      !rayOob.ok && rayOob.issues.includes("pixel_out_of_bounds") &&
      !rayMissing.ok && rayMissing.issues.includes("missing_three_raycaster") &&
      rayMissing.issues.includes("missing_camera") && rayMissing.issues.includes("missing_scene"),
    "inspectScreenPixelWithRaycaster normal/oob/missing regression failed",
  );

  // 34. auditPbrSurfaceBindings (FPS-LIke R583 silent legacy-atlas fallback guard)
  const pbrGoodWall = {
    isMesh: true,
    name: "CourtyardWall_North",
    material: {
      isMeshStandardMaterial: true,
      name: "ConcretePBR",
      map: { name: "concrete_albedo_1k", image: { width: 1024, height: 1024 } },
      normalMap: { name: "concrete_normal_1k" },
      roughnessMap: { name: "concrete_orm_1k" },
    },
  };
  const pbrBadLegacyWall = {
    isMesh: true,
    name: "CourtyardWall_East",
    material: {
      isMeshStandardMaterial: true,
      name: "LegacyWallMat",
      map: { name: "wallAtlas", image: { width: 128, height: 128 } },
      normalMap: null,
    },
  };
  const pbrGoodRes = auditPbrSurfaceBindings([pbrGoodWall], { minAlbedoPx: 256, requireNormalMap: true, requireRoughnessMap: true });
  const pbrBadRes = auditPbrSurfaceBindings([pbrGoodWall, pbrBadLegacyWall], { minAlbedoPx: 256, requireNormalMap: true });
  const pbrMissingRes = auditPbrSurfaceBindings(null);
  assert(
    pbrGoodRes.ok && pbrGoodRes.boundPbrCount === 1 && pbrGoodRes.unboundCount === 0 &&
      !pbrBadRes.ok && pbrBadRes.boundPbrCount === 1 && pbrBadRes.unboundCount === 1 &&
      pbrBadRes.findings[0].meshName === "CourtyardWall_East" &&
      pbrBadRes.findings[0].reasons.includes("forbidden_legacy_map_name") &&
      pbrBadRes.findings[0].reasons.includes("albedo_below_min_px") &&
      pbrBadRes.findings[0].reasons.includes("missing_normal_map") &&
      !pbrMissingRes.ok && pbrMissingRes.issues.includes("missing_root_or_meshes"),
    "auditPbrSurfaceBindings normal/legacy-fallback/missing regression failed",
  );

  // 35. Post-grade hue-preserving sky peak soft rolloff (Star-Rush-Reborn R576, +0 DC)
  const prHot = applyHuePreservingPeakRolloff([1.15, 0.92, 0.69], { shoulder: 0.68, slope: 0.95, linearCap: 0.90 });
  const prMid = applyHuePreservingPeakRolloff([0.42, 0.35, 0.28], { shoulder: 0.68, slope: 0.95, linearCap: 0.90 });
  const prBadRgb = applyHuePreservingPeakRolloff([-0.1, 0.5, 0.5]);
  const prBadRange = applyHuePreservingPeakRolloff([0.8, 0.7, 0.6], { shoulder: 0.95, linearCap: 0.90 });
  const prSkyMat = {
    fragmentShader: "void main(){\n  gl_FragColor = vec4(1.1, 0.9, 0.7, 1.0);\n  #include <dithering_fragment>\n}",
    userData: {},
  };
  const prPatchRes = patchSkyEquirectDebanding(prSkyMat, {
    taps: 9,
    peakRolloff: { enabled: true, shoulder: 0.68, slope: 0.95, linearCap: 0.90 },
  });
  const prDisabledMat = {
    fragmentShader: "void main(){\n  gl_FragColor = vec4(0.5, 0.5, 0.5, 1.0);\n  #include <dithering_fragment>\n}",
    userData: {},
  };
  const prDisabledRes = patchSkyEquirectDebanding(prDisabledMat, { peakRolloff: { enabled: false } });
  let prThrewInvalid = false;
  try {
    patchSkyEquirectDebanding({ fragmentShader: "void main(){}", userData: {} }, { peakRolloff: { shoulder: 1.5, linearCap: 0.9 } });
  } catch (e) {
    prThrewInvalid = String(e?.message || "").includes("invalid peakRolloff");
  }
  const idxRolloff = prSkyMat.fragmentShader.indexOf("applyHuePreservingPeakRolloff(gl_FragColor.rgb");
  const idxDither = prSkyMat.fragmentShader.indexOf("applySkyAntiBandingDither(gl_FragColor.rgb");
  assert(
    prHot.ok && prHot.compressed && prHot.peakAfter <= 0.90 + 1e-9 && prHot.extraDrawCalls === 0 &&
      Math.abs((prHot.rgb[1] / prHot.rgb[0]) - (0.92 / 1.15)) < 1e-6 &&
      Math.abs((prHot.rgb[2] / prHot.rgb[0]) - (0.69 / 1.15)) < 1e-6 &&
      prMid.ok && !prMid.compressed &&
      !prBadRgb.ok && prBadRgb.issues.includes("invalid_rgb_triplet") &&
      !prBadRange.ok && prBadRange.issues.includes("shoulder_exceeds_linear_cap") &&
      prPatchRes.patched && prPatchRes.peakRolloffApplied === true &&
      idxRolloff > 0 && idxDither > idxRolloff &&
      prDisabledRes.patched && prDisabledRes.peakRolloffApplied === false &&
      prThrewInvalid,
    "applyHuePreservingPeakRolloff & patchSkyEquirectDebanding peakRolloff regression failed",
  );

  // 36. Sunlit outward-shadow exterior skyline placement audit (+0 DC, FPS-LIke R587)
  const skyBounds = { minX: -10, maxX: 10, minZ: -9, maxZ: 9 };
  const skySun = [14, 22, 10];
  const skyRoles = ["courtyard_plaster", "terracotta_roof"];
  const skyPass = auditSunlitOutwardSkylinePlacement(
    [
      { name: "North_BellGable", position: [-4, 4.2, -10.2], height: 2.2, pbrRole: "courtyard_plaster", castShadow: true },
      { name: "West_TerracottaGable", position: [-11.2, 4.2, -2], height: 2.0, pbrRole: "terracotta_roof", castShadow: true },
    ],
    { sunDirection: skySun, playBounds: skyBounds, minParapetY: 3.8, allowedPbrRoles: skyRoles },
  );
  const skyFailBacklit = auditSunlitOutwardSkylinePlacement(
    [
      { name: "South_BacklitGable", position: [3, 4.2, 10.2], height: 2.4, pbrRole: "courtyard_plaster", castShadow: true },
      { name: "Low_UnbatchedProp", position: [-11.5, 2.0, -3], height: 1.5, pbrRole: "novel_marble", castShadow: true },
    ],
    { sunDirection: skySun, playBounds: skyBounds, minParapetY: 3.8, allowedPbrRoles: skyRoles },
  );
  const skyBadInput = auditSunlitOutwardSkylinePlacement([], {
    sunDirection: [1, 0, 0],
    playBounds: { minX: 10, maxX: -10, minZ: 0, maxZ: 5 },
  });
  const skySecondBoundary = auditSunlitOutwardSkylinePlacement(
    [
      { name: "South_NoShadowTrim", position: [3, 4.2, 10.2], height: 1.2, pbrRole: "courtyard_plaster", castShadow: false },
      { name: "North_ExactBoundaryTangent", position: [10.0, 4.0, -9.0], height: 0.0, pbrRole: "terracotta_roof", castShadow: true },
    ],
    { sunDirection: skySun, playBounds: skyBounds, minParapetY: 4.0, allowedPbrRoles: skyRoles },
  );
  assert(
    skyPass.ok && skyPass.outwardSafeCount === 2 && skyPass.extraDrawCalls === 0 && skyPass.findings.length === 0 &&
      !skyFailBacklit.ok && skyFailBacklit.extraDrawCalls === 1 &&
      skyFailBacklit.findings.some((f) => f.name === "South_BacklitGable" && f.reasons.includes("shadow_intrudes_play_bounds")) &&
      skyFailBacklit.findings.some((f) => f.name === "Low_UnbatchedProp" && f.reasons.includes("unbatched_pbr_role") && f.reasons.includes("below_min_parapet_y")) &&
      !skyBadInput.ok &&
      skyBadInput.issues.includes("missing_instances") &&
      skyBadInput.issues.includes("invalid_sun_direction") &&
      skyBadInput.issues.includes("invalid_play_bounds") &&
      skySecondBoundary.ok && skySecondBoundary.outwardSafeCount === 2 && skySecondBoundary.extraDrawCalls === 0,
    "auditSunlitOutwardSkylinePlacement regression failed",
  );

  // 37. Luminance-preserving architectural material tint calibration (FPS-LIke R596->R598)
  const makeMockMat = (hex) => {
    let cur = hex;
    return {
      color: {
        getHex: () => cur,
        setHex: (h) => { cur = h; },
      },
    };
  };
  const shutterOkMat = makeMockMat(0xa09e8e);
  const tintPass = calibrateLuminancePreservingMaterialTint(shutterOkMat, 0x84b8c4, {
    minSrgbLuma: 160,
    minBaselineRatio: 0.88,
  });
  const shutterDarkMat = makeMockMat(0xa09e8e);
  const tintAuditFail = calibrateLuminancePreservingMaterialTint(shutterDarkMat, 0x6296a2, {
    minSrgbLuma: 160,
    minBaselineRatio: 0.88,
    autoLift: false,
  });
  const tintAutoLift = calibrateLuminancePreservingMaterialTint(shutterDarkMat, 0x6296a2, {
    minSrgbLuma: 160,
    minBaselineRatio: 0.88,
    autoLift: true,
  });
  const tintBadMat = calibrateLuminancePreservingMaterialTint(null, 0x84b8c4);
  const tintBadHex = calibrateLuminancePreservingMaterialTint(shutterOkMat, "not-a-hex");
  const liftedR = (tintAutoLift.appliedHex >> 16) & 0xff;
  const liftedG = (tintAutoLift.appliedHex >> 8) & 0xff;
  const liftedB = tintAutoLift.appliedHex & 0xff;
  assert(
    tintPass.ok && !tintPass.lifted && tintPass.extraDrawCalls === 0 && shutterOkMat.color.getHex() === 0x84b8c4 &&
      !tintAuditFail.ok && tintAuditFail.issues.includes("tint_luminance_drop_risks_shadow_floor") &&
      shutterDarkMat.color.getHex() === tintAutoLift.appliedHex &&
      tintAutoLift.ok && tintAutoLift.lifted && tintAutoLift.appliedLuma >= 160 &&
      liftedB > liftedG && liftedG > liftedR &&
      !tintBadMat.ok && tintBadMat.issues.includes("invalid_material") &&
      !tintBadHex.ok && tintBadHex.issues.includes("invalid_target_hex"),
    "calibrateLuminancePreservingMaterialTint regression failed",
  );

  // 38. auditSpatialBucketConsolidation (absorbs Star-Rush-Reborn R574/R603/R606)
  const consolidatedPass = auditSpatialBucketConsolidation(
    [
      { name: "smallProp", role: "smallProp", cellSizeM: 240, castShadow: false },
      { name: "archShadow", role: "arch", cellSizeM: 240, castShadow: true },
      { name: "Mat_StoneWall", role: "architecture", cellSizeM: 360, castShadow: false },
      { name: "detail", role: "detail", cellSizeM: 280, castShadow: false },
      { name: "Shrub_Coastal_A", role: "foliage", cellSizeM: 280, castShadow: false },
    ],
    { peakShotDrawCalls: 271, maxPeakDrawCalls: 280 },
  );
  const fragmentedFail = auditSpatialBucketConsolidation(
    [
      { name: "smallProp", role: "smallProp", cellSizeM: 160, castShadow: false },
      { name: "archShadow", role: "arch", cellSizeM: 160, castShadow: true },
      { name: "Mat_StoneWall", role: "architecture", cellSizeM: 180, castShadow: false },
    ],
    { peakShotDrawCalls: 325, maxPeakDrawCalls: 280 },
  );
  const missingBuckets = auditSpatialBucketConsolidation([]);
  const nullBuckets = auditSpatialBucketConsolidation(null);
  assert(
    consolidatedPass.ok &&
      consolidatedPass.extraDrawCalls === 0 &&
      consolidatedPass.bucketCount === 5 &&
      consolidatedPass.overFragmentedBuckets.length === 0 &&
      consolidatedPass.issues.length === 0 &&
      !fragmentedFail.ok &&
      fragmentedFail.overFragmentedBuckets.length === 3 &&
      fragmentedFail.issues.includes("OVERFRAGMENTED_SMALL_PROP_BUCKET") &&
      fragmentedFail.issues.includes("OVERFRAGMENTED_SHADOW_ARCH_BUCKET") &&
      fragmentedFail.issues.includes("OVERFRAGMENTED_NON_SHADOW_BUCKET") &&
      fragmentedFail.issues.includes("PEAK_SHOT_DRAW_CALL_OVERRUN") &&
      !missingBuckets.ok &&
      missingBuckets.issues.includes("MISSING_SPATIAL_BUCKETS") &&
      !nullBuckets.ok &&
      nullBuckets.issues.includes("MISSING_SPATIAL_BUCKETS"),
    "auditSpatialBucketConsolidation regression failed",
  );

  // 39. isolateClonedRigMaterials (absorbs MOBA-Like R638 5v5 duplicate-hero shared material bleed)
  const sharedTex = { id: "albedo_tex_1" };
  const makeSharedMat = () => {
    const m = {
      isMeshStandardMaterial: true,
      map: sharedTex,
      emissiveIntensity: 0.1,
      color: {
        hex: 0xc0c0c0,
        getHex() {
          return this.hex;
        },
        setHex(v) {
          this.hex = v & 0xffffff;
        },
        multiplyScalar(s) {
          const r = Math.min(255, Math.round(((this.hex >> 16) & 0xff) * s));
          const g = Math.min(255, Math.round(((this.hex >> 8) & 0xff) * s));
          const b = Math.min(255, Math.round((this.hex & 0xff) * s));
          this.hex = (r << 16) | (g << 8) | b;
        },
      },
      clone() {
        const c = makeSharedMat();
        c.map = this.map;
        c.emissiveIntensity = this.emissiveIntensity;
        c.color.setHex(this.color.getHex());
        return c;
      },
    };
    return m;
  };
  const sharedHeroMat = makeSharedMat();
  const makeMockRig = (mat) => {
    const mesh = { isMesh: true, material: mat };
    return {
      mesh,
      traverse(fn) {
        fn(mesh);
      },
    };
  };
  const heroA = makeMockRig(sharedHeroMat);
  const heroB = makeMockRig(sharedHeroMat);
  const isoA = isolateClonedRigMaterials(heroA);
  const isoB = isolateClonedRigMaterials(heroB, { tintHex: 0xa8c8e8, tintBlend: 0.25 });
  heroA.mesh.material.emissiveIntensity = 1.6;
  const isoMissing = isolateClonedRigMaterials(null);
  const isoNoClone = isolateClonedRigMaterials({
    traverse(fn) {
      fn({ isMesh: true, material: { isMeshStandardMaterial: true } });
    },
  });
  assert(
    isoA.ok &&
      isoA.isolatedCount === 1 &&
      isoA.extraDrawCalls === 0 &&
      isoA.texturesShared === true &&
      isoB.ok &&
      isoB.isolatedCount === 1 &&
      heroA.mesh.material !== heroB.mesh.material &&
      heroA.mesh.material.map === heroB.mesh.material.map &&
      heroB.mesh.material.emissiveIntensity === 0.1 &&
      heroB.mesh.material.color.getHex() !== heroA.mesh.material.color.getHex() &&
      !isoMissing.ok &&
      isoMissing.issues.includes("MISSING_RIG_ROOT") &&
      !isoNoClone.ok &&
      isoNoClone.issues.includes("MATERIAL_NOT_CLONEABLE"),
    "isolateClonedRigMaterials regression failed",
  );

  // 40. isolateClonedRigMaterials preserves onBeforeCompile/customProgramCacheKey & enforces meshFilter (MOBA-Like R641)
  const rimHookFn = function (shader) {
    shader.tag = "rim";
  };
  const rimKeyFn = () => "hero-rim-v2";
  const shaderMat = makeSharedMat();
  shaderMat.onBeforeCompile = rimHookFn;
  shaderMat.customProgramCacheKey = rimKeyFn;
  const heroMeshNode = { isMesh: true, name: "hero-vanguard", material: shaderMat };
  const minionMeshNode = { isMesh: true, name: "minion-wave-1", material: shaderMat };
  const mixedRoot = {
    traverse(fn) {
      fn(heroMeshNode);
      fn(minionMeshNode);
    },
  };
  const filteredIso = isolateClonedRigMaterials(mixedRoot, {
    meshFilter: (node) => typeof node.name === "string" && node.name.startsWith("hero-"),
  });
  assert(
    filteredIso.ok &&
      filteredIso.isolatedCount === 1 &&
      filteredIso.preservedShaderHookCount === 1 &&
      filteredIso.preservedCacheKeyCount === 1 &&
      filteredIso.skippedByFilterCount === 1 &&
      heroMeshNode.material !== shaderMat &&
      heroMeshNode.material.onBeforeCompile === rimHookFn &&
      heroMeshNode.material.customProgramCacheKey === rimKeyFn &&
      minionMeshNode.material === shaderMat,
    "isolateClonedRigMaterials shader hook preservation & meshFilter guard failed",
  );

  // 41. auditBacklitClearcoatAndAsphaltBounce (codifies Star-Rush-Reborn R610 +0 DC backlit clearcoat & bounce floor >= 0.56)
  const goodClearcoatRoad = auditBacklitClearcoatAndAsphaltBounce({
    clearcoat: 1.0,
    clearcoatFresnelGain: 0.24,
    shadowRoomClamped: true,
    asphaltNormalScale: 0.62,
    asphaltWarmBounceFloor: 0.58,
  });
  const badTroughRoad = auditBacklitClearcoatAndAsphaltBounce({
    clearcoat: 1.0,
    clearcoatFresnelGain: 0.24,
    shadowRoomClamped: false,
    asphaltNormalScale: 0.62,
    asphaltWarmBounceFloor: 0.42,
  });
  const missingClearcoatCfg = auditBacklitClearcoatAndAsphaltBounce(null);
  assert(
    goodClearcoatRoad.ok &&
      goodClearcoatRoad.extraDrawCalls === 0 &&
      !badTroughRoad.ok &&
      badTroughRoad.issues.includes("ASPHALT_WARM_BOUNCE_TOO_DARK") &&
      badTroughRoad.issues.includes("CLEARCOAT_FRESNEL_UNCLAMPED") &&
      !missingClearcoatCfg.ok &&
      missingClearcoatCfg.issues.includes("MISSING_CLEARCOAT_ASPHALT_CONFIG"),
    "auditBacklitClearcoatAndAsphaltBounce regression failed",
  );

  // 42. Exact XZ AABB strip-bucket culling vs bounding-sphere inflation (absorbs Star-Rush-Reborn R614; AGENTS.md:55)
  const nearMesh = { visible: false };
  const farStripMesh = { visible: true };
  const stripCullRes = cullStripBucketsByXzAabb(
    [
      { name: "near_guardrail", aabb: { min: { x: -20, z: -40 }, max: { x: 20, z: 80 } }, maxDistM: 165, mesh: nearMesh },
      { name: "far_coastal_strip", aabb: { min: { x: 180, z: -200 }, max: { x: 210, z: 200 } }, maxDistM: 165, mesh: farStripMesh },
    ],
    { x: 0, z: 0 },
    { applyVisibility: true },
  );
  const badStripMissing = cullStripBucketsByXzAabb([], { x: 0, z: 0 });
  const badStripCam = cullStripBucketsByXzAabb([{ name: "b", aabb: { min: { x: 0, z: 0 }, max: { x: 1, z: 1 } } }], null);
  const badStripAabb = cullStripBucketsByXzAabb([{ name: "bad_box", aabb: null }], { x: 0, z: 0 });
  assert(
    stripCullRes.ok &&
      stripCullRes.extraDrawCalls === 0 &&
      stripCullRes.visibleCount === 1 &&
      stripCullRes.culledCount === 1 &&
      stripCullRes.sphereOverRetainedCount === 1 &&
      nearMesh.visible === true &&
      farStripMesh.visible === false &&
      !badStripMissing.ok &&
      badStripMissing.issues.includes("MISSING_STRIP_BUCKETS") &&
      !badStripCam.ok &&
      badStripCam.issues.includes("INVALID_CAMERA_POSITION") &&
      !badStripAabb.ok &&
      badStripAabb.issues.includes("INVALID_BUCKET_AABB(bad_box)"),
    "cullStripBucketsByXzAabb regression failed",
  );

  // 43. Exact ZXY inverse contact-shadow grounding under YXZ hero pitch/roll/lift (absorbs MOBA-Like R646; AGENTS.md:55)
  const mockDisc = { position: { x: 0, y: 0, z: 0 }, rotation: { order: "XYZ", x: 0, y: 0, z: 0 } };
  const invShadowOk = computeInverseZxyContactShadowTransform(
    { pitchRad: 0.35, rollRad: -0.28, heroY: 0.42, groundY: 0.016 },
    { applyToObject: mockDisc },
  );
  const invShadowMissing = computeInverseZxyContactShadowTransform(null);
  const invShadowNaN = computeInverseZxyContactShadowTransform({ pitchRad: NaN, rollRad: 0.1, heroY: 0.2, groundY: 0.016 });
  assert(
    invShadowOk.ok &&
      invShadowOk.extraDrawCalls === 0 &&
      mockDisc.rotation.order === "ZXY" &&
      Math.abs(mockDisc.rotation.x - (-0.35 - Math.PI / 2)) < 1e-9 &&
      Math.abs(mockDisc.rotation.z - 0.28) < 1e-9 &&
      !invShadowMissing.ok &&
      invShadowMissing.issues.includes("MISSING_HERO_POSE") &&
      !invShadowNaN.ok &&
      invShadowNaN.issues.includes("INVALID_PITCH_RAD"),
    "computeInverseZxyContactShadowTransform regression failed",
  );

  // 44. Energy-conserving white-base glTF squad color calibration (absorbs FPS-LIke R618; AGENTS.md:55)
  const validSquadPairs = calibrateEnergyConservingSquadColorPairs(
    { r: 1, g: 1, b: 1 },
    [
      { slotId: "blue_2", multRgb: [0.76, 0.84, 0.94] },
      { slotId: "blue_5", multRgb: [0.92, 0.88, 0.78] },
    ],
  );
  const clampedCollapse = calibrateEnergyConservingSquadColorPairs(
    { r: 1, g: 1, b: 1 },
    [
      { slotId: "blue_2", multRgb: [1.08, 1.12, 1.16] },
      { slotId: "blue_5", multRgb: [1.14, 1.10, 1.05] },
    ],
  );
  const normalizedPairs = calibrateEnergyConservingSquadColorPairs(
    { r: 1, g: 1, b: 1 },
    [
      { slotId: "blue_2", multRgb: [0.92, 1.04, 1.16] },
      { slotId: "blue_5", multRgb: [1.16, 1.04, 0.90] },
    ],
    { autoNormalizeEnergyConserving: true },
  );
  const missingSquadBase = calibrateEnergyConservingSquadColorPairs(null, []);
  assert(
    validSquadPairs.ok &&
      validSquadPairs.extraDrawCalls === 0 &&
      !clampedCollapse.ok &&
      clampedCollapse.clampCollapsedSlotIds.length === 2 &&
      clampedCollapse.issues.some((v) => v.startsWith("WHITE_BASE_CLAMP_COLLAPSE")) &&
      clampedCollapse.issues.some((v) => v.startsWith("SQUAD_SLOT_COLOR_COLLAPSED")) &&
      normalizedPairs.ok &&
      normalizedPairs.collapsedPairs.length === 0 &&
      !missingSquadBase.ok &&
      missingSquadBase.issues.includes("INVALID_BASE_RGB"),
    "calibrateEnergyConservingSquadColorPairs regression failed",
  );

  // 45. Hero overhead clearance & floor-locked CC ring anchors (MOBA-Like R658; AGENTS.md:55 normal/fail/missing)
  const veyraLevitateOk = computeHeroAttachmentAnchors({
    visualHeightM: 4.25,
    groundY: 0,
    rootWorldY: 0.48,
    observedOverheadY: 5.25,
    observedGroundRingY: 0.05,
  });
  const kaelCrouchOk = computeHeroAttachmentAnchors({
    visualHeightM: 3.95,
    groundY: 0,
    rootWorldY: -0.22,
    observedOverheadY: 4.47,
    observedGroundRingY: 0.05,
  });
  const legacyClipAndFloatFail = computeHeroAttachmentAnchors({
    visualHeightM: 4.25,
    groundY: 0,
    rootWorldY: 0.48,
    observedOverheadY: 3.25,
    observedGroundRingY: 0.53,
  });
  const missingHeroAnchors = computeHeroAttachmentAnchors(null);
  const invalidHeroHeight = computeHeroAttachmentAnchors({ visualHeightM: 0 });
  assert(
    veyraLevitateOk.ok &&
      veyraLevitateOk.extraDrawCalls === 0 &&
      Math.abs(veyraLevitateOk.overheadWorldY - 5.25) < 1e-4 &&
      Math.abs(veyraLevitateOk.groundRingWorldY - 0.05) < 1e-4 &&
      kaelCrouchOk.ok &&
      Math.abs(kaelCrouchOk.overheadWorldY - 4.47) < 1e-4 &&
      Math.abs(kaelCrouchOk.groundRingWorldY - 0.05) < 1e-4 &&
      !legacyClipAndFloatFail.ok &&
      legacyClipAndFloatFail.issues.some((v) => v.startsWith("OVERHEAD_MARKER_CLIPS_HERO_SILHOUETTE")) &&
      legacyClipAndFloatFail.issues.some((v) => v.startsWith("GROUND_CC_RING_DETACHED_FROM_FLOOR")) &&
      !missingHeroAnchors.ok &&
      missingHeroAnchors.issues.includes("MISSING_HERO_METRICS") &&
      !invalidHeroHeight.ok &&
      invalidHeroHeight.issues.includes("INVALID_VISUAL_HEIGHT_M"),
    "computeHeroAttachmentAnchors regression failed",
  );

  // 46. Backlit coastal/background landmark albedo floor & terrain alphaTest guard (Star-Rush-Reborn R622-R624, +0 DC)
  const backlitSunlit = auditBacklitLandmarkAlbedoBudget([
    { name: "Torii_Vermilion", colorHex: 0xc84830 },
    { name: "Pavilion_Plaster", colorHex: 0xe8e0d0 },
    { name: "Roof_Terracotta", colorHex: 0xb86042 },
  ]);
  const backlitDarkObj = { name: "Dark_RoofTile", color: { r: 0.15, g: 0.18, b: 0.22 } };
  const backlitFail = auditBacklitLandmarkAlbedoBudget([
    backlitDarkObj,
    { name: "Draped_PineCard", colorHex: 0x5c7450, alphaTest: 0.5, isTerrainDraped: true },
  ]);
  const backlitLifted = auditBacklitLandmarkAlbedoBudget([backlitDarkObj], { autoLiftToFloor: true });
  const backlitMissing = auditBacklitLandmarkAlbedoBudget([]);
  assert(
    backlitSunlit.ok &&
      backlitSunlit.extraDrawCalls === 0 &&
      backlitSunlit.auditedCount === 3 &&
      !backlitFail.ok &&
      backlitFail.darkMaterials.length === 1 &&
      backlitFail.alphaTestTerrainMaterials.length === 1 &&
      backlitFail.issues.some((x) => x.startsWith("BACKLIT_LANDMARK_ALBEDO_TOO_DARK")) &&
      backlitFail.issues.some((x) => x.startsWith("ALPHA_TEST_ON_BACKLIT_TERRAIN")) &&
      backlitLifted.ok &&
      backlitLifted.extraDrawCalls === 0 &&
      backlitLifted.liftedCount === 1 &&
      0.2126 * backlitDarkObj.color.r + 0.7152 * backlitDarkObj.color.g + 0.0722 * backlitDarkObj.color.b >= 0.24 - 1e-4 &&
      !backlitMissing.ok &&
      backlitMissing.issues.includes("MISSING_LANDMARK_MATERIALS"),
    "auditBacklitLandmarkAlbedoBudget regression failed",
  );

  // 47. R739 (absorbs FPS-LIke R631): shared-material rim collision rejection + per-faction uniform uGameBRimColor with shared shader program cacheKey (+0 DC)
  const sharedRimMat = { needsUpdate: false, userData: {} };
  const friendlyBaked = patchSilhouetteFresnelRim(sharedRimMat, { rimColor: [0.22, 0.88, 0.96], cacheTag: "fps_op" });
  const enemyCollide = patchSilhouetteFresnelRim(sharedRimMat, { rimColor: [0.98, 0.42, 0.22], cacheTag: "fps_op" });
  const friendlyUniMat = { needsUpdate: false, userData: {} };
  const enemyUniMat = { needsUpdate: false, userData: {} };
  const friendlyUni = patchSilhouetteFresnelRim(friendlyUniMat, { rimColor: [0.22, 0.88, 0.96], cacheTag: "fps_op_shared", useUniformRimColor: true });
  const enemyUni = patchSilhouetteFresnelRim(enemyUniMat, { rimColor: [0.98, 0.42, 0.22], cacheTag: "fps_op_shared", useUniformRimColor: true });
  const uniShaderF = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  const uniShaderE = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  friendlyUniMat.onBeforeCompile(uniShaderF, null);
  enemyUniMat.onBeforeCompile(uniShaderE, null);
  assert(
    friendlyBaked.ok &&
      !enemyCollide.ok &&
      enemyCollide.issues.includes("shared_material_rim_color_collision") &&
      friendlyUni.ok &&
      enemyUni.ok &&
      friendlyUniMat.customProgramCacheKey() === enemyUniMat.customProgramCacheKey() &&
      uniShaderF.fragmentShader.includes("uniform vec3 uGameBRimColor;") &&
      uniShaderF.uniforms.uGameBRimColor.value.x < 0.3 &&
      uniShaderE.uniforms.uGameBRimColor.value.x > 0.9,
    "R739 shared-material rim collision & per-faction uniform regression failed",
  );

  // 48. R742 (absorbs FPS-LIke R633 SwiftShader needsUpdate=true shader-recompile storm): cloneUniformRimMaterial normal / unpatched / missing regression
  const tplRimStub = {
    needsUpdate: false,
    userData: {},
    clone() {
      return { needsUpdate: false, userData: { ...this.userData }, clone: this.clone };
    },
  };
  patchSilhouetteFresnelRim(tplRimStub, { rimColor: [0.22, 0.88, 0.96], cacheTag: "r742_tpl", useUniformRimColor: true });
  tplRimStub.needsUpdate = false;
  const clonedRimRes = cloneUniformRimMaterial(tplRimStub, [0.98, 0.42, 0.22]);
  const badCloneUnpatched = cloneUniformRimMaterial({ userData: {}, clone: () => ({}) }, [0.98, 0.42, 0.22]);
  const badCloneMissing = cloneUniformRimMaterial(null, [0.98, 0.42, 0.22]);
  const sTpl = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  const sCln = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  tplRimStub.onBeforeCompile.call(tplRimStub, sTpl, null);
  clonedRimRes.material.onBeforeCompile.call(clonedRimRes.material, sCln, null);
  assert(
    clonedRimRes.ok &&
      clonedRimRes.needsUpdateTriggered === false &&
      clonedRimRes.material.needsUpdate === false &&
      clonedRimRes.material.customProgramCacheKey() === tplRimStub.customProgramCacheKey() &&
      sTpl.uniforms.uGameBRimColor.value.x < 0.3 &&
      sCln.uniforms.uGameBRimColor.value.x > 0.9 &&
      !badCloneUnpatched.ok &&
      badCloneUnpatched.issues.includes("template_missing_uniform_rim_patch") &&
      !badCloneMissing.ok &&
      badCloneMissing.issues.includes("invalid_template_material"),
    "R742 cloneUniformRimMaterial zero-recompile regression failed",
  );

  // 49. R742 (absorbs Star-Rush-Reborn R634 auto-quality low-tier dark15=19.89% crush): computeLowTierLightingFloor normal / low-boost / invalid regression
  const ltHigh = computeLowTierLightingFloor({ tier: "high", ambientIntensity: 0.22, hemiIntensity: 0.44, shadowEnabled: true });
  const ltLow = computeLowTierLightingFloor({ tier: "low", ambientIntensity: 0.22, hemiIntensity: 0.44, shadowEnabled: false });
  const ltInvalid = computeLowTierLightingFloor({ tier: "ultra", ambientIntensity: -1 });
  assert(
    ltHigh.ok &&
      ltHigh.boosted === false &&
      ltHigh.ambientIntensity === 0.22 &&
      ltLow.ok &&
      ltLow.boosted === true &&
      ltLow.ambientIntensity >= 0.38 &&
      ltLow.hemiIntensity >= 0.55 &&
      !ltInvalid.ok &&
      ltInvalid.issues.includes("invalid_quality_tier"),
    "R742 computeLowTierLightingFloor regression failed",
  );

  // 50. R748 resolveSoftwareGlSafeRenderProfile (FPS-LIke R635: HW unchanged vs SwiftShader 512 BasicShadowMap + composer bypass + invalid input)
  const swHwProf = resolveSoftwareGlSafeRenderProfile({
    rendererString: "ANGLE (NVIDIA, NVIDIA GeForce RTX 5070 Direct3D11 vs_5_0 ps_5_0)",
    hwShadowMapSize: 2048,
  });
  const swSoftProf = resolveSoftwareGlSafeRenderProfile({
    rendererString: "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))",
    hwShadowMapSize: 2048,
  });
  const swAuditWarn = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: true,
    hwShadowMapSize: 2048,
    currentConfig: { enablePostComposer: true, shadowMapSize: 2048 },
  });
  const swBadProf = resolveSoftwareGlSafeRenderProfile({ hwShadowMapSize: -64 });
  const swNullProf = resolveSoftwareGlSafeRenderProfile(null);
  assert(
    swHwProf.ok &&
      swHwProf.isSoftwareGl === false &&
      swHwProf.hardwarePathUnchanged === true &&
      swHwProf.shadowMapSize === 2048 &&
      swHwProf.shadowMapType === "PCFSoftShadowMap" &&
      swHwProf.enablePostComposer === true &&
      swHwProf.enableIblEnvironment === true &&
      swSoftProf.ok &&
      swSoftProf.isSoftwareGl === true &&
      swSoftProf.hardwarePathUnchanged === false &&
      swSoftProf.shadowMapSize === 512 &&
      swSoftProf.shadowMapType === "BasicShadowMap" &&
      swSoftProf.enablePostComposer === false &&
      swSoftProf.enableIblEnvironment === false &&
      !swAuditWarn.ok &&
      swAuditWarn.warnings.includes("software_gl_composer_bottleneck") &&
      swAuditWarn.warnings.includes("software_gl_highres_shadow_bottleneck") &&
      !swBadProf.ok &&
      swBadProf.error === "invalid_software_gl_profile_input" &&
      !swNullProf.ok &&
      swNullProf.error === "invalid_software_gl_profile_input",
    "R748 resolveSoftwareGlSafeRenderProfile regression failed",
  );

  // 51. R753 resolveSoftwareGlSafeRenderProfile pixelRatio<=0.5, shadow bypass & late compileAsync spike guard (FPS-LIke R637)
  const r753Hw = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: false,
    hwPixelRatio: 1.5,
    swDisableShadowMap: true,
  });
  const r753Sw = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: true,
    hwPixelRatio: 1.5,
    swDisableShadowMap: true,
    currentConfig: { pixelRatio: 1.0, useCompileAsyncAfterStart: true },
  });
  const r753BadDpr = resolveSoftwareGlSafeRenderProfile({ hwPixelRatio: 0 });
  assert(
    r753Hw.ok &&
      r753Hw.pixelRatio === 1.5 &&
      r753Hw.shadowMapEnabled === true &&
      r753Hw.skipLateCompileAsync === false &&
      !r753Sw.ok &&
      r753Sw.pixelRatio === 0.5 &&
      r753Sw.shadowMapEnabled === false &&
      r753Sw.skipLateCompileAsync === true &&
      r753Sw.warnings.includes("software_gl_full_dpr_bottleneck") &&
      r753Sw.warnings.includes("software_gl_late_compile_spike_risk") &&
      !r753BadDpr.ok &&
      r753BadDpr.error === "invalid_software_gl_profile_input",
    "R753 resolveSoftwareGlSafeRenderProfile dpr/compileAsync regression failed",
  );

  // 52. R754 patchZeroDcTerrainAerialAndWetShore golden-hour animated shoreline feather, warm wet-sand shelf & backlit shallow SSS (Star-Rush-Reborn R640, +0 DC)
  const r754Mat = { userData: {}, envMapIntensity: 0.7, needsUpdate: false };
  const r754Ok = patchZeroDcTerrainAerialAndWetShore(r754Mat, {
    wetShoreMaxY: 1.35,
    wetSandTint: [0.78, 0.64, 0.46],
    wetSandStrength: 0.32,
    shallowSssColor: [0.22, 0.74, 0.68],
    shallowSssStrength: 0.25,
    shoreWaveAmp: 0.16,
    shoreWaveSpeed: 0.9,
    shoreAlphaFeather: [0.003, 0.064],
  });
  const r754Shader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){\n#include <worldpos_vertex>\n}",
    fragmentShader:
      "#include <common>\nvoid main(){\n#include <roughnessmap_fragment>\n#include <normal_fragment_maps>\n#include <opaque_fragment>\n#include <tonemapping_fragment>\n}",
  };
  r754Mat.onBeforeCompile(r754Shader, null);
  const r754Bad = patchZeroDcTerrainAerialAndWetShore(
    { userData: {} },
    {
      wetSandTint: [-0.2, 0.5, 0.5],
      shallowSssStrength: 1.5,
      shoreAlphaFeather: [0.08, 0.02],
      shoreWaveAmp: 3.0,
    },
  );
  assert(
    r754Ok.ok &&
      r754Ok.patched &&
      r754Ok.extraDrawCalls === 0 &&
      r754Ok.extraTextures === 0 &&
      r754Ok.setTime(2.4) === true &&
      r754Ok.uniforms.uGbShoreTime.value === 2.4 &&
      r754Ok.setTime(-0.5) === false &&
      r754Ok.setTime(Number.NaN) === false &&
      r754Shader.fragmentShader.includes("uGbWetSandTint") &&
      r754Shader.fragmentShader.includes("uGbShallowSssColor") &&
      r754Shader.fragmentShader.includes("uGbShoreFeatherMin") &&
      r754Shader.fragmentShader.includes("uGbShoreFeatherMax") &&
      r754Shader.fragmentShader.includes("gbShallowSss") &&
      r754Shader.fragmentShader.indexOf("outgoingLight += mix(uGbShallowSssColor, uGbMieColor, 0.35) * gbShallowSss;") <
        r754Shader.fragmentShader.indexOf("#include <opaque_fragment>") &&
      !r754Bad.ok &&
      r754Bad.issues.includes("invalid_wet_sand_tint") &&
      r754Bad.issues.includes("invalid_shallow_sss_strength") &&
      r754Bad.issues.includes("invalid_shore_alpha_feather") &&
      r754Bad.issues.includes("invalid_shore_wave_amp"),
    "R754 patchZeroDcTerrainAerialAndWetShore shoreline SSS/wet-sand regression failed",
  );

  // 53. R756 resolveSoftwareGlSafeRenderProfile high-poly skinned GLB swapchain backpressure guard (FPS-LIke R638)
  const r756Hw = resolveSoftwareGlSafeRenderProfile({ isSoftwareGl: false });
  const r756Sw = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: true,
    currentConfig: { skinnedGlbTris: 200000, loadSkinnedGlbOnSoftwareGl: true },
  });
  const r756Bad = resolveSoftwareGlSafeRenderProfile({ swSkinnedGlbTriBudget: 0 });
  assert(
    r756Hw.ok &&
      r756Hw.skipHighPolySkinnedGlbUpgrade === false &&
      r756Hw.hardwarePathUnchanged === true &&
      !r756Sw.ok &&
      r756Sw.skipHighPolySkinnedGlbUpgrade === true &&
      r756Sw.warnings.includes("software_gl_skinned_glb_swapchain_risk") &&
      !r756Bad.ok &&
      r756Bad.error === "invalid_software_gl_profile_input",
    "R756 resolveSoftwareGlSafeRenderProfile skinned GLB swapchain guard regression failed",
  );

  // 54. R758 cloneUniformRimMaterial per-instance Color prototype rehydration & rimStrength guard (MOBA-Like R676)
  class MockColor {
    constructor(r = 0, g = 0, b = 0) {
      this.isColor = true;
      this.r = r;
      this.g = g;
      this.b = b;
    }
    setRGB(r, g, b) {
      this.r = r;
      this.g = g;
      this.b = b;
      return this;
    }
  }
  const r758Tpl = {
    version: 1,
    needsUpdate: false,
    userData: {},
    clone() {
      // Simulate Three.js Material.clone() JSON.parse(JSON.stringify(userData)) prototype stripping
      return {
        version: 1,
        needsUpdate: false,
        userData: JSON.parse(JSON.stringify(this.userData)),
      };
    },
  };
  patchSilhouetteFresnelRim(r758Tpl, { useUniformRimColor: true, rimColor: [1.0, 0.9, 0.6], rimIntensity: 1.5 });
  const r758Player = cloneUniformRimMaterial(r758Tpl, 0xffe69c, { rimStrength: 2.05, ColorCtor: MockColor });
  const r758Ally = cloneUniformRimMaterial(r758Tpl, new MockColor(0.37, 0.78, 0.91), { rimStrength: 1.28 });
  const r758BadStrength = cloneUniformRimMaterial(r758Tpl, 0xffe69c, { rimStrength: 0 });
  const r758BadHex = cloneUniformRimMaterial(r758Tpl, -1);
  assert(
    r758Player.ok &&
      r758Player.rehydratedColorPrototype === true &&
      r758Player.rimUniform.value instanceof MockColor &&
      r758Player.rimStrength === 2.05 &&
      r758Player.rimStrengthUniform?.value === 2.05 &&
      r758Player.needsUpdateTriggered === false &&
      r758Ally.ok &&
      r758Ally.rehydratedColorPrototype === true &&
      r758Ally.rimUniform.value instanceof MockColor &&
      r758Ally.rimUniform.value !== r758Player.rimUniform.value &&
      r758Ally.rimStrength === 1.28 &&
      !r758BadStrength.ok &&
      r758BadStrength.issues.includes("invalid_rim_strength") &&
      !r758BadHex.ok &&
      r758BadHex.issues.includes("invalid_rim_color"),
    "R758 cloneUniformRimMaterial Color prototype rehydration & rimStrength regression failed",
  );

  // 55. R761 auditSpatialBucketConsolidation over-coarse splitThresholdTris frustum-culling guard (absorbs Star-Rush-Reborn R642/R643 A/B/A proof)
  const r761SplitOk = auditSpatialBucketConsolidation(
    [
      { name: "archShadow", role: "arch", cellSizeM: 220, castShadow: true, splitThresholdTris: 20000 },
      { name: "Mat_StoneWall", role: "architecture", cellSizeM: 260, castShadow: false, splitThresholdTris: 45000 },
    ],
    { peakShotDrawCalls: 262, maxPeakDrawCalls: 280 },
  );
  const r761SplitOverCoarse = auditSpatialBucketConsolidation(
    [
      { name: "archShadow", role: "arch", cellSizeM: 220, castShadow: true, splitThresholdTris: 28000 },
      { name: "Mat_StoneWall", role: "architecture", cellSizeM: 260, castShadow: false, splitThresholdTris: 65000 },
    ],
    { peakShotDrawCalls: 295, maxPeakDrawCalls: 280 },
  );
  const r761SplitInvalid = auditSpatialBucketConsolidation([
    { name: "archShadow", role: "arch", cellSizeM: 220, castShadow: true, splitThresholdTris: -100 },
  ]);
  assert(
    r761SplitOk.ok &&
      r761SplitOk.overCoarseSplitBuckets.length === 0 &&
      !r761SplitOverCoarse.ok &&
      r761SplitOverCoarse.overCoarseSplitBuckets.length === 2 &&
      r761SplitOverCoarse.issues.includes("OVERCOARSE_SPLIT_THRESHOLD_FRUSTUM_LOSS") &&
      r761SplitOverCoarse.issues.includes("PEAK_SHOT_DRAW_CALL_OVERRUN") &&
      !r761SplitInvalid.ok &&
      r761SplitInvalid.issues.includes("INVALID_SPATIAL_BUCKET_ENTRY"),
    "R761 auditSpatialBucketConsolidation over-coarse splitThresholdTris regression failed",
  );

  // 56. R764 auditProceduralFabricAtlasGuard periodic sin*cos/sin*sin fabric grate moire & normal gain guard (absorbs FPS-LIke R641)
  const r764Ok = auditProceduralFabricAtlasGuard([
    { name: "iff_collar_drape", patternExpr: "fbm(lx*0.6, ly*0.6) + fineNoise(lx*8.0, ly*8.0)*0.08", normalBakeGain: 1.35, envMapIntensity: 0.78 },
    { name: "carrier_cordura", patternExpr: "organicWeave(lx, ly)", normalBakeGain: 1.32, envMapIntensity: 0.96 },
  ]);
  const r764FailMat = {
    name: "iff_shemagh_grate",
    patternExpr: "sin(lx*1.4)*sin(ly*1.4) + 0.5*sin(lx*1.6)*cos(ly*1.6)",
    normalBakeGain: 1.85,
    envMapIntensity: 0.62,
  };
  const r764Fail = auditProceduralFabricAtlasGuard([r764FailMat]);
  const r764ClampMat = { name: "carrier_clamp", patternExpr: "organicWeave(lx, ly)", normalBakeGain: 1.85, envMapIntensity: 0.62 };
  const r764Clamped = auditProceduralFabricAtlasGuard([r764ClampMat], { apply: true });
  const r764AfterClamp = auditProceduralFabricAtlasGuard([r764ClampMat]);
  const r764Missing = auditProceduralFabricAtlasGuard([]);
  const r764Invalid = auditProceduralFabricAtlasGuard([{ name: "bad_fabric", normalBakeGain: -0.5, envMapIntensity: Number.NaN }]);
  assert(
    r764Ok.ok &&
      r764Ok.flaggedMaterials.length === 0 &&
      r764Ok.extraDrawCalls === 0 &&
      !r764Fail.ok &&
      r764Fail.issues.includes("PERIODIC_FABRIC_GRATE_MOIRE_RISK") &&
      r764Fail.issues.includes("EXCESSIVE_FABRIC_NORMAL_GAIN") &&
      r764Fail.issues.includes("LOW_FABRIC_ENV_INTENSITY") &&
      !r764Clamped.ok &&
      r764Clamped.clampedCount === 2 &&
      r764ClampMat.normalBakeGain === 1.35 &&
      r764ClampMat.envMapIntensity === 0.75 &&
      r764AfterClamp.ok &&
      !r764Missing.ok &&
      r764Missing.issues.includes("MISSING_FABRIC_MATERIALS") &&
      !r764Invalid.ok &&
      r764Invalid.issues.includes("INVALID_FABRIC_ATLAS_ENTRY"),
    "R764 auditProceduralFabricAtlasGuard regression failed",
  );

  // 57. R765 auditArchitecturalGroundingDatums wall-base kick-shoe, eye-level datum & cover height guard (absorbs FPS-LIke R642)
  const r765Ok = auditArchitecturalGroundingDatums(
    [
      { name: "Arch_CornerPilaster", role: "pilaster", kickShoeY: 0.035, datumBandY: 1.18 },
      { name: "Arch_CourtyardPergolaArch", role: "arch", hasHaunchBrace: true },
      { name: "Arch_SiteCoverMonolith", role: "cover", hasCurbCollar: true, topY: 0.87 },
    ],
    { kitGlbKb: 1268.05, maxKitGlbKb: 1536 },
  );
  const r765Fail = auditArchitecturalGroundingDatums(
    [
      { name: "FlatPilaster", role: "pilaster", kickShoeY: 0.4, datumBandY: 2.1 },
      { name: "UnbracedArch", role: "arch", hasHaunchBrace: false },
      { name: "TallCover", role: "cover", hasCurbCollar: false, topY: 1.35 },
    ],
    { kitGlbKb: 1850, maxKitGlbKb: 1536 },
  );
  const r765Missing = auditArchitecturalGroundingDatums([]);
  const r765Invalid = auditArchitecturalGroundingDatums([{ name: "UnknownRole", role: "roof" }]);
  assert(
    r765Ok.ok &&
      r765Ok.groundedCount === 3 &&
      r765Ok.extraDrawCalls === 0 &&
      !r765Fail.ok &&
      r765Fail.issues.includes("MISSING_OR_HIGH_WALL_BASE_KICK_SHOE") &&
      r765Fail.issues.includes("MISSING_OR_MISALIGNED_EYE_LEVEL_DATUM") &&
      r765Fail.issues.includes("MISSING_ARCH_HAUNCH_BRACE") &&
      r765Fail.issues.includes("MISSING_COVER_CURB_COLLAR") &&
      r765Fail.issues.includes("COVER_SIGHTLINE_HEIGHT_OVERRUN") &&
      r765Fail.issues.includes("ARCH_KIT_GLB_BUDGET_OVERRUN") &&
      !r765Missing.ok &&
      r765Missing.issues.includes("MISSING_ARCH_MODULES") &&
      !r765Invalid.ok &&
      r765Invalid.issues.includes("INVALID_ARCH_MODULE_ENTRY"),
    "R765 auditArchitecturalGroundingDatums regression failed",
  );

  // 58. R778 patchZeroDcTerrainAerialAndWetShore linear-luma shadow-gated warm cliff bounce (absorbs Star-Rush-Reborn R650, +0 DC)
  const r778Mat = { needsUpdate: false, userData: {} };
  const r778Ok = patchZeroDcTerrainAerialAndWetShore(r778Mat, {
    wetRoughness: 0.24,
    cliffBounceStrength: 0.35,
    cliffBounceLumaRange: [0.01, 0.085],
    cliffBounceColor: [0.11, 0.072, 0.045],
    cacheTag: "r778_cliff_bounce",
  });
  const r778Shader = {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){ #include <worldpos_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <roughnessmap_fragment>\n#include <normal_fragment_maps>\n#include <opaque_fragment> }",
  };
  r778Mat.onBeforeCompile(r778Shader, null);
  const r778CeilingFail = patchZeroDcTerrainAerialAndWetShore(
    { needsUpdate: false, userData: {} },
    { cliffBounceStrength: 0.35, cliffBounceLumaRange: [0.01, 0.45] },
  );
  const r778InvalidFail = patchZeroDcTerrainAerialAndWetShore(
    { needsUpdate: false, userData: {} },
    { cliffBounceStrength: 1.5, cliffBounceLumaRange: [0.09, 0.01], cliffBounceColor: [-0.1, 0.1, 0.1] },
  );
  assert(
    r778Ok.ok &&
      r778Ok.extraDrawCalls === 0 &&
      r778Ok.uniforms.uGbCliffBounceStrength.value === 0.35 &&
      r778Ok.uniforms.uGbCliffBounceLumaLow.value === 0.01 &&
      r778Ok.uniforms.uGbCliffBounceLumaHigh.value === 0.085 &&
      r778Shader.fragmentShader.includes("uGbCliffBounceStrength") &&
      r778Shader.fragmentShader.includes("1.0 - smoothstep(uGbCliffBounceLumaLow, uGbCliffBounceLumaHigh, gbLuma)") &&
      r778Ok.setCliffBounceStrength(0.5) === true &&
      r778Ok.uniforms.uGbCliffBounceStrength.value === 0.5 &&
      r778Ok.setCliffBounceStrength(1.2) === false &&
      !r778CeilingFail.ok &&
      r778CeilingFail.issues.includes("cliff_bounce_luma_ceiling_exceeded") &&
      !r778InvalidFail.ok &&
      r778InvalidFail.issues.includes("invalid_cliff_bounce_strength") &&
      r778InvalidFail.issues.includes("invalid_cliff_bounce_luma_range") &&
      r778InvalidFail.issues.includes("invalid_cliff_bounce_color"),
    "R778 patchZeroDcTerrainAerialAndWetShore shadow-gated cliff bounce regression failed",
  );

  // 59. R782 patchZeroDcFresnelHitFlash +0 DC caster-charge crown vs impacted-target hit flash separation (absorbs MOBA-Like R687)
  const r782Mat = { needsUpdate: false, userData: {} };
  const r782Ok = patchZeroDcFresnelHitFlash(r782Mat, {
    flashColor: [1.2, 0.32, 0.16],
    castChargeColor: [0.68, 0.94, 1.0],
    castCrownBias: 0.65,
    initialCastCharge: 0.4,
    cacheTag: "r782_cast_vs_hit",
  });
  const r782Shader = {
    uniforms: {},
    fragmentShader: "#include <common>\nvoid main(){ #include <tonemapping_fragment> }",
  };
  r782Mat.onBeforeCompile(r782Shader, null);
  r782Ok.trigger(0.9);
  r782Ok.update(0.05);
  const r782Bad = patchZeroDcFresnelHitFlash(
    { needsUpdate: false, userData: {} },
    { castChargeColor: [-0.2, 1.0, 1.0], castCrownBias: 1.5, initialCastCharge: -0.1 },
  );
  assert(
    r782Ok.ok &&
      r782Ok.extraDrawCalls === 0 &&
      r782Ok.uniforms.uClarityCastCharge.value === 0.4 &&
      r782Ok.uniforms.uClarityCastCrownBias.value === 0.65 &&
      r782Ok.uniforms.uAaaHitImpulse.value < 0.9 &&
      r782Ok.setCastCharge(0.85) === true &&
      r782Ok.uniforms.uClarityCastCharge.value === 0.85 &&
      r782Ok.setCastCharge(1.5) === false &&
      r782Shader.fragmentShader.includes("uClarityCastCharge") &&
      r782Shader.fragmentShader.includes("smoothstep(-0.15, 0.85, gbCastN.y)") &&
      !r782Bad.ok &&
      r782Bad.issues.includes("invalid_cast_charge_color") &&
      r782Bad.issues.includes("invalid_cast_crown_bias") &&
      r782Bad.issues.includes("invalid_initial_cast_charge"),
    "R782 patchZeroDcFresnelHitFlash cast-charge vs hit-flash separation regression failed",
  );

  // 60. R784 resolveSoftwareGlSafeRenderProfile static archKit + HDRI PMREM + fragment FBM gating (absorbs FPS-LIke R650-R651)
  const r784Hw = resolveSoftwareGlSafeRenderProfile({
    rendererString: "ANGLE (NVIDIA, NVIDIA GeForce RTX 5070 Direct3D11)",
    currentConfig: {
      loadStaticArchKitOnSoftwareGl: true,
      staticArchKitKb: 1286,
      enableHdriPmremBake: true,
      enableProceduralFbmFragment: true,
    },
  });
  const r784SwWarn = resolveSoftwareGlSafeRenderProfile({
    rendererString: "Google SwiftShader",
    currentConfig: {
      staticArchKitKb: 1286,
      enableHdriPmremBake: true,
      enableProceduralFbmFragment: true,
    },
  });
  const r784SwClean = resolveSoftwareGlSafeRenderProfile({
    rendererString: "Google SwiftShader",
    currentConfig: {
      loadStaticArchKitOnSoftwareGl: false,
      staticArchKitKb: 0,
      enableHdriPmremBake: false,
      enableProceduralFbmFragment: false,
    },
  });
  const r784Invalid = resolveSoftwareGlSafeRenderProfile({ swStaticArchKitMaxKb: 0 });
  assert(
    r784Hw.ok &&
      r784Hw.hardwarePathUnchanged === true &&
      r784Hw.skipStaticHighPolyArchKit === false &&
      r784Hw.skipHdriPmremBake === false &&
      r784Hw.skipProceduralFbmFragment === false &&
      !r784SwWarn.ok &&
      r784SwWarn.skipStaticHighPolyArchKit === true &&
      r784SwWarn.skipHdriPmremBake === true &&
      r784SwWarn.skipProceduralFbmFragment === true &&
      r784SwWarn.warnings.includes("software_gl_static_arch_kit_bottleneck") &&
      r784SwWarn.warnings.includes("software_gl_hdri_pmrem_bake_bottleneck") &&
      r784SwWarn.warnings.includes("software_gl_fragment_fbm_fillrate_bottleneck") &&
      r784SwClean.ok &&
      !r784Invalid.ok &&
      r784Invalid.error === "invalid_software_gl_profile_input",
    "R784 resolveSoftwareGlSafeRenderProfile archKit/HDRI/FBM gating regression failed",
  );

  // 61. R785 applyEyeLevelClarityToThreeMaterial +0 DC 4-tier Riot Clarity PBR subordination (absorbs MOBA-Like R688)
  const r785MinionMat = {
    color: { r: 0.72, g: 0.72, b: 0.72 },
    roughness: 0.45,
    emissiveIntensity: 0.55,
    envMapIntensity: 0.9,
    userData: { gameBRimUniforms: { uOpRimStrength: { value: 0.65 } } },
    needsUpdate: false,
  };
  const r785MinionRes = applyEyeLevelClarityToThreeMaterial(r785MinionMat, { tier: "minion" });
  const r785StructMat = {
    color: { r: 0.68, g: 0.66, b: 0.64 },
    roughness: 0.5,
    emissiveIntensity: 0.42,
    envMapIntensity: 0.85,
    userData: {},
    needsUpdate: false,
  };
  const r785StructRes = applyEyeLevelClarityToThreeMaterial(r785StructMat, { tier: "structure" });
  const r785HeroMat = {
    color: { r: 0.82, g: 0.25, b: 0.2 },
    roughness: 0.46,
    emissiveIntensity: 0.9,
    envMapIntensity: 0.85,
    userData: {},
    needsUpdate: false,
  };
  const r785HeroRes = applyEyeLevelClarityToThreeMaterial(r785HeroMat, { tier: "hero" });
  const r785BadTier = applyEyeLevelClarityToThreeMaterial(r785HeroMat, { tier: "boss_unknown" });
  const r785Missing = applyEyeLevelClarityToThreeMaterial(null, { tier: "minion" });
  assert(
    r785MinionRes.ok &&
      r785MinionRes.extraDrawCalls === 0 &&
      r785MinionRes.adjustedRoughness === true &&
      r785MinionRes.adjustedEmissive === true &&
      r785MinionRes.adjustedRim === true &&
      r785MinionMat.roughness >= 0.8 &&
      r785MinionMat.emissiveIntensity <= 0.12 &&
      r785MinionMat.userData.gameBRimUniforms.uOpRimStrength.value <= 0.2 &&
      r785StructRes.ok &&
      r785StructMat.roughness >= 0.78 &&
      r785StructMat.emissiveIntensity <= 0.1 &&
      r785StructMat.envMapIntensity <= 0.6 &&
      r785HeroRes.ok &&
      r785HeroRes.adjustedColor === false &&
      r785HeroRes.adjustedEmissive === false &&
      r785HeroMat.emissiveIntensity === 0.9 &&
      !r785BadTier.ok &&
      r785BadTier.error === "invalid_clarity_tier" &&
      !r785Missing.ok &&
      r785Missing.error === "missing_material",
    "R785 applyEyeLevelClarityToThreeMaterial 4-tier Riot Clarity subordination regression failed",
  );

  // 62. R786 applyEyeLevelClarityToThreeMaterial +0 DC read-only VFX ownership tiering (absorbs MOBA-Like R689)
  const r786MinionShot = { opacity: 0.54, emissiveIntensity: 0.75 };
  const r786AllyAoe = { opacity: 0.7, emissiveIntensity: 0.9 };
  const r786EnemyThreat = { opacity: 0.85, emissiveIntensity: 1.2 };
  const r786MinRes = applyEyeLevelClarityToThreeMaterial(r786MinionShot, { vfxOwnership: "minion_projectile" });
  const r786AllyRes = applyEyeLevelClarityToThreeMaterial(r786AllyAoe, { vfxOwnership: "ally_bot_aoe" });
  const r786EnemyRes = applyEyeLevelClarityToThreeMaterial(r786EnemyThreat, { vfxOwnership: "enemy_threat" });
  const r786BadOwn = applyEyeLevelClarityToThreeMaterial(r786EnemyThreat, { vfxOwnership: "neutral_unknown" });
  const r786MissingOwn = applyEyeLevelClarityToThreeMaterial(null, { vfxOwnership: "minion_projectile" });
  assert(
    r786MinRes.ok &&
      r786MinRes.extraDrawCalls === 0 &&
      r786MinRes.priority === "subdued" &&
      r786MinRes.adjustedOpacity === true &&
      r786MinionShot.opacity <= 0.3402 &&
      r786MinionShot.emissiveIntensity <= 0.35 &&
      r786AllyRes.ok &&
      r786AllyRes.priority === "subdued" &&
      r786AllyAoe.opacity <= 0.36 &&
      r786EnemyRes.ok &&
      r786EnemyRes.priority === "critical" &&
      r786EnemyRes.adjustedOpacity === false &&
      r786EnemyThreat.opacity === 0.85 &&
      !r786BadOwn.ok &&
      r786BadOwn.error === "invalid_vfx_ownership" &&
      !r786MissingOwn.ok &&
      r786MissingOwn.error === "missing_material",
    "R786 applyEyeLevelClarityToThreeMaterial VFX ownership tiering regression failed",
  );

  // 63. R790 applyEyeLevelClarityToThreeMaterial +0 DC ally-bot Q skillshot & background impact ring/streak subordination (absorbs MOBA-Like R691)
  const r790AllySkillshot = { opacity: 0.82, emissiveIntensity: 1.05 };
  const r790AllyImpact = { opacity: 0.78, emissiveIntensity: 0.95 };
  const r790PlayerCast = { opacity: 0.92, emissiveIntensity: 1.4 };
  const r790SkillRes = applyEyeLevelClarityToThreeMaterial(r790AllySkillshot, { vfxOwnership: "ally_bot_skillshot" });
  const r790ImpactRes = applyEyeLevelClarityToThreeMaterial(r790AllyImpact, { vfxOwnership: "ally_bot_impact" });
  const r790PlayerRes = applyEyeLevelClarityToThreeMaterial(r790PlayerCast, { vfxOwnership: "player_cast" });
  const r790BadScale = applyEyeLevelClarityToThreeMaterial(
    { opacity: 0.5 },
    { vfxOwnership: "ally_bot_skillshot", opacityScale: 1.4 },
  );
  const r790NegEmissive = applyEyeLevelClarityToThreeMaterial(
    { opacity: 0.5 },
    { vfxOwnership: "ally_bot_impact", maxEmissiveIntensity: -0.2 },
  );
  assert(
    r790SkillRes.ok &&
      r790SkillRes.extraDrawCalls === 0 &&
      r790SkillRes.priority === "subdued" &&
      r790SkillRes.adjustedOpacity === true &&
      r790SkillRes.adjustedEmissive === true &&
      r790AllySkillshot.opacity <= 0.34 &&
      r790AllySkillshot.emissiveIntensity <= 0.4 &&
      r790ImpactRes.ok &&
      r790ImpactRes.extraDrawCalls === 0 &&
      r790ImpactRes.priority === "subdued" &&
      r790AllyImpact.opacity <= 0.3 &&
      r790AllyImpact.emissiveIntensity <= 0.35 &&
      r790PlayerRes.ok &&
      r790PlayerRes.priority === "critical" &&
      r790PlayerRes.adjustedOpacity === false &&
      r790PlayerRes.adjustedEmissive === false &&
      r790PlayerCast.opacity === 0.92 &&
      !r790BadScale.ok &&
      r790BadScale.error === "invalid_vfx_ownership_budget" &&
      !r790NegEmissive.ok &&
      r790NegEmissive.error === "invalid_vfx_ownership_budget",
    "R790 applyEyeLevelClarityToThreeMaterial ally-bot skillshot/impact subordination regression failed",
  );

  // 64. R794 auditBacklitLandmarkAlbedoBudget +0 DC backlit dusk env & warm emissive floor guard (absorbs Star-Rush-Reborn R656)
  const r794ChevronMat = {
    name: "TurnSign_Chevron_Backlit",
    colorHex: 0x30455d,
    envMapIntensity: 0.38,
    emissiveIntensity: 0.0,
    emissiveHex: 0x000000,
    emissive: {
      setHex(hex) {
        r794ChevronMat.emissiveHex = hex;
      },
    },
  };
  const r794Fail = auditBacklitLandmarkAlbedoBudget([r794ChevronMat], {
    enforceBacklitDuskFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  const r794Lifted = auditBacklitLandmarkAlbedoBudget([r794ChevronMat], {
    enforceBacklitDuskFloor: true,
    autoLiftToFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  const r794Post = auditBacklitLandmarkAlbedoBudget([r794ChevronMat], {
    enforceBacklitDuskFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  assert(
    !r794Fail.ok &&
      r794Fail.extraDrawCalls === 0 &&
      r794Fail.lowDuskFloorMaterials.includes("TurnSign_Chevron_Backlit") &&
      r794Fail.issues.some((x) => x.startsWith("BACKLIT_ENV_INTENSITY_TOO_LOW")) &&
      r794Fail.issues.some((x) => x.startsWith("BACKLIT_DUSK_EMISSIVE_FLOOR_TOO_LOW")) &&
      r794Lifted.ok &&
      r794Lifted.duskFloorLiftedCount === 2 &&
      r794ChevronMat.envMapIntensity >= 0.75 &&
      r794ChevronMat.emissiveIntensity >= 0.16 &&
      r794ChevronMat.emissiveHex === 0x1e1915 &&
      r794Post.ok &&
      r794Post.lowDuskFloorMaterials.length === 0,
    "R794 auditBacklitLandmarkAlbedoBudget backlit dusk floor guard regression failed",
  );

  // 65. R796 applyEyeLevelClarityToThreeMaterial +0 DC ally-bot shield-ward opacity & 0.48x castChargeScale subordination (absorbs MOBA-Like R693)
  const r796ShieldWard = { opacity: 0.86, emissiveIntensity: 0.9 };
  const r796PlayerWard = { opacity: 0.86, emissiveIntensity: 1.1 };
  const r796WardRes = applyEyeLevelClarityToThreeMaterial(r796ShieldWard, { vfxOwnership: "ally_bot_shield_ward" });
  const r796PlayerWardRes = applyEyeLevelClarityToThreeMaterial(r796PlayerWard, { vfxOwnership: "player_cast" });
  assert(
    r796WardRes.ok &&
      r796WardRes.extraDrawCalls === 0 &&
      r796WardRes.priority === "subdued" &&
      r796WardRes.adjustedOpacity === true &&
      r796ShieldWard.opacity <= 0.4401 &&
      r796ShieldWard.emissiveIntensity <= 0.48 &&
      r796WardRes.appliedVfxBudget.castChargeScale === 0.48 &&
      r796PlayerWardRes.ok &&
      r796PlayerWardRes.priority === "critical" &&
      r796PlayerWardRes.appliedVfxBudget.castChargeScale === 1.0 &&
      r796PlayerWard.opacity === 0.86,
    "R796 applyEyeLevelClarityToThreeMaterial ally-bot shield-ward & castChargeScale subordination regression failed",
  );

  // 66. R797 auditProceduralFabricAtlasGuard close-up collar/throat cordura grating guard (absorbs FPS-LIke R657, +0 DC)
  const r797CollarGood = { name: "Operator_Collar_Yoke_BDU", normalScale: 0.18, envMapIntensity: 0.78 };
  const r797CollarBad = { name: "Operator_Collar_Yoke_Gear", normalScale: 0.56, envMapIntensity: 0.78 };
  const r797GearOk = { name: "Operator_Carrier_Plate", normalScale: 0.56, envMapIntensity: 0.85 };
  const r797Pass = auditProceduralFabricAtlasGuard([r797CollarGood, r797GearOk], { enforceCollarCloseUpBudget: true });
  const r797Fail = auditProceduralFabricAtlasGuard([r797CollarBad], { enforceCollarCloseUpBudget: true });
  const r797ClampMat = { name: "Operator_Throat_Gaiter", normalScale: 0.56, envMapIntensity: 0.78 };
  const r797Clamped = auditProceduralFabricAtlasGuard([r797ClampMat], {
    enforceCollarCloseUpBudget: true,
    apply: true,
  });
  const r797After = auditProceduralFabricAtlasGuard([r797ClampMat], { enforceCollarCloseUpBudget: true });
  const r797InvalidOpt = auditProceduralFabricAtlasGuard([r797CollarGood], {
    enforceCollarCloseUpBudget: true,
    collarCloseUpMaxNormalScale: -0.1,
  });
  assert(
    r797Pass.ok &&
      r797Pass.extraDrawCalls === 0 &&
      !r797Fail.ok &&
      r797Fail.issues.includes("COLLAR_CLOSEUP_CORDURA_GRATING_RISK") &&
      r797Clamped.collarClampedCount === 1 &&
      Math.abs(r797ClampMat.normalScale - 0.18) < 1e-6 &&
      r797After.ok &&
      !r797InvalidOpt.ok &&
      r797InvalidOpt.issues.includes("INVALID_FABRIC_ATLAS_OPTS"),
    "R797 auditProceduralFabricAtlasGuard close-up collar cordura grating regression failed",
  );

  // 67. R800 auditArchitecturalGroundingDatums 360-degree balcony & roofline gable enclosure (absorbs FPS-LIke R658, +0 DC)
  const r800Pass = auditArchitecturalGroundingDatums(
    [
      { name: "Arch_MediterraneanBalconyLoggia", role: "balcony", baseY: 2.52, hasCorbelOrRailing: true, directions: ["E", "S"] },
      { name: "Arch_RooflineGable_NW", role: "roofline_gable", baseY: 3.85, directions: ["N", "W"] },
      { name: "Arch_CourtyardPilaster", role: "pilaster", kickShoeY: 0.08, datumBandY: 1.2 },
    ],
    { require360Enclosure: true, kitGlbKb: 1367.54 },
  );
  const r800Fail = auditArchitecturalGroundingDatums(
    [
      { name: "Arch_LowBalcony", role: "balcony", baseY: 1.85, hasCorbelOrRailing: false, directions: ["N", "W"] },
    ],
    { require360Enclosure: true, kitGlbKb: 1367.54 },
  );
  const r800InvalidOpt = auditArchitecturalGroundingDatums(
    [{ name: "Arch_Balcony", role: "balcony", baseY: 2.52, hasCorbelOrRailing: true }],
    { minBalconyY: 1.2 },
  );
  assert(
    r800Pass.ok &&
      r800Pass.extraDrawCalls === 0 &&
      r800Pass.groundedCount === 3 &&
      r800Pass.missingDirections.length === 0 &&
      !r800Fail.ok &&
      r800Fail.issues.includes("BALCONY_BELOW_SIGHTLINE_CLEARANCE") &&
      r800Fail.issues.includes("MISSING_BALCONY_CORBEL_OR_RAILING") &&
      r800Fail.issues.includes("INCOMPLETE_360_ROOFLINE_ENCLOSURE") &&
      r800Fail.missingDirections.includes("E") &&
      r800Fail.missingDirections.includes("S") &&
      !r800InvalidOpt.ok &&
      r800InvalidOpt.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R800 auditArchitecturalGroundingDatums 360-degree balcony/roofline enclosure regression failed",
  );

  // 68. R801 applyZeroDcMuzzleFlashBounce P9_/RX-24 anodized viewmodel Fresnel rim & warm sandstone floor bounce (absorbs FPS-LIke R660, +0 DC)
  const r801P9 = { name: "P9_Slide_Metal", envMapIntensity: 1.2, emissiveIntensity: 0 };
  const r801Rx24 = { name: "RX24_Receiver_Anodized", envMapIntensity: 1.5, emissiveIntensity: 0 };
  const r801Grip = { name: "Polymer_Grip", envMapIntensity: 0.9, emissiveIntensity: 0 };
  const r801Pass = applyZeroDcMuzzleFlashBounce([r801P9, r801Rx24, r801Grip], 0.5, {
    anodizedSidearmPreset: true,
  });
  const r801Rest = applyZeroDcMuzzleFlashBounce([r801P9, r801Rx24, r801Grip], 0, {
    anodizedSidearmPreset: true,
  });
  const r801Invalid = applyZeroDcMuzzleFlashBounce([r801P9], 0.5, {
    anodizedSidearmPreset: true,
    anodizedEnvMapIntensity: -1,
  });
  assert(
    r801Pass.ok &&
      r801Pass.extraDrawCalls === 0 &&
      r801Pass.extraLights === 0 &&
      r801Pass.anodizedCalibratedCount === 2 &&
      Math.abs(r801P9.envMapIntensity - 5.45) < 1e-6 &&
      Math.abs(r801Rx24.envMapIntensity - 5.45) < 1e-6 &&
      Math.abs(r801Grip.envMapIntensity - 0.9) < 1e-6 &&
      r801P9.userData?.fpViewmodelBounceV2?.applied === true &&
      !r801Grip.userData?.fpViewmodelBounceV2 &&
      r801Rest.ok &&
      r801P9.emissiveIntensity === 0 &&
      !r801Invalid.ok &&
      r801Invalid.issues.includes("invalid_anodized_viewmodel_opts"),
    "R801 applyZeroDcMuzzleFlashBounce P9_/RX-24 anodized viewmodel preset regression failed",
  );

  // 69. R802 auditArchitecturalGroundingDatums street-corridor curb furniture / bollard dark-crush guard (absorbs Star-Rush-Reborn R662, +0 DC)
  const r802Pass = auditArchitecturalGroundingDatums([
    { name: "Town_Sidewalk_Bollard", role: "bollard", albedoLuma: 0.34, hasWarmFootLampOrLimestone: true },
    { name: "Town_BusStop_Bench_A", role: "curb_furniture", albedoLuma: 0.28, hasWarmFootLampOrLimestone: false },
  ]);
  const r802Fail = auditArchitecturalGroundingDatums([
    { name: "Dark_Iron_Bollard", role: "bollard", albedoLuma: 0.09, hasWarmFootLampOrLimestone: false },
  ]);
  const r802Invalid = auditArchitecturalGroundingDatums(
    [{ name: "Town_Sidewalk_Bollard", role: "bollard", albedoLuma: 0.34 }],
    { minCurbFurnitureLuma: 1.5 },
  );
  assert(
    r802Pass.ok &&
      r802Pass.extraDrawCalls === 0 &&
      r802Pass.groundedCount === 2 &&
      !r802Fail.ok &&
      r802Fail.issues.includes("DARK_METAL_CURB_FURNITURE_CRUSH_RISK") &&
      !r802Invalid.ok &&
      r802Invalid.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R802 auditArchitecturalGroundingDatums curb furniture dark-crush guard regression failed",
  );

  // 70. R808 auditArchitecturalGroundingDatums lantern_plinth/bracket_trim SwiftShader prop-stamp & dark metallic bracket guard (absorbs FPS-LIke R662/R663, +0 DC)
  const r808LanternPass = auditArchitecturalGroundingDatums([
    {
      name: "Arch_CourtyardLanternPlinth",
      role: "lantern_plinth",
      placementCount: 4,
      metalness: 0.35,
      albedoLuma: 0.52,
    },
  ]);
  const r808LanternFail = auditArchitecturalGroundingDatums([
    {
      name: "Arch_CourtyardLanternPlinth_8xDarkIron",
      role: "lantern_plinth",
      placementCount: 8,
      metalness: 0.72,
      albedoLuma: 0.33,
    },
  ]);
  const r808InvalidPropOpts = auditArchitecturalGroundingDatums(
    [{ name: "Arch_CourtyardLanternPlinth", role: "lantern_plinth", placementCount: 4, metalness: 0.3, albedoLuma: 0.5 }],
    { maxDecorativePropPlacements: 0 },
  );
  assert(
    r808LanternPass.ok &&
      r808LanternPass.extraDrawCalls === 0 &&
      r808LanternPass.groundedCount === 1 &&
      !r808LanternFail.ok &&
      r808LanternFail.issues.includes("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK") &&
      r808LanternFail.issues.includes("DARK_METALLIC_BRACKET_CRUSH_RISK") &&
      !r808InvalidPropOpts.ok &&
      r808InvalidPropOpts.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R808 auditArchitecturalGroundingDatums lantern_plinth SwiftShader hitch & dark metallic bracket regression failed",
  );

  // 71. R810 auditArchitecturalGroundingDatums high-instance architectural module material-slot bloat guard (absorbs Star-Rush-Reborn R664 Coastal_Seawall_8m 5->4 prims = -1 DC)
  const r810SeawallPass = auditArchitecturalGroundingDatums([
    {
      name: "Coastal_Seawall_8m",
      role: "curb_furniture",
      albedoLuma: 0.44,
      hasWarmFootLampOrLimestone: true,
      instanceCount: 54,
      materialSlotCount: 4,
    },
  ]);
  const r810SeawallFail = auditArchitecturalGroundingDatums([
    {
      name: "Coastal_Seawall_8m_DarkSlot5",
      role: "curb_furniture",
      albedoLuma: 0.44,
      hasWarmFootLampOrLimestone: true,
      instanceCount: 54,
      materialSlotCount: 5,
    },
  ]);
  const r810InvalidSlotOpts = auditArchitecturalGroundingDatums(
    [{ name: "Coastal_Seawall_8m", role: "curb_furniture", albedoLuma: 0.44, instanceCount: 54, materialSlotCount: 4 }],
    { maxHighInstanceMaterialSlots: 0 },
  );
  assert(
    r810SeawallPass.ok &&
      r810SeawallPass.extraDrawCalls === 0 &&
      !r810SeawallFail.ok &&
      r810SeawallFail.issues.includes("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT") &&
      !r810InvalidSlotOpts.ok &&
      r810InvalidSlotOpts.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R810 auditArchitecturalGroundingDatums high-instance material-slot bloat guard regression failed",
  );

  // 72. R812 auditArchitecturalGroundingDatums instanced architectural triangle-budget guard (absorbs MOBA-Like R701/R702 10x 25.7k-tri colonnade p95 regression + FPS-LIke R664 4-pier lantern fix)
  const r812InstancedTriPass = auditArchitecturalGroundingDatums([
    {
      name: "Gothic_Colonnade_Arch_Streamlined",
      role: "arch",
      hasHaunchBrace: true,
      instanceCount: 10,
      materialSlotCount: 1,
      trianglesPerInstance: 11000,
    },
    {
      name: "Arch_CourtyardLanternPlinth_R664",
      role: "lantern_plinth",
      placementCount: 4,
      metalness: 0.35,
      albedoLuma: 0.52,
      trianglesPerInstance: 1800,
    },
  ]);
  const r812InstancedTriFail = auditArchitecturalGroundingDatums([
    {
      name: "Gothic_Colonnade_Arch_R701_25k",
      role: "arch",
      hasHaunchBrace: true,
      instanceCount: 10,
      materialSlotCount: 1,
      trianglesPerInstance: 25712,
    },
  ]);
  const r812InvalidTriEntry = auditArchitecturalGroundingDatums([
    { name: "BadTriArch", role: "arch", hasHaunchBrace: true, instanceCount: 10, trianglesPerInstance: -100 },
  ]);
  const r812InvalidTriOpts = auditArchitecturalGroundingDatums(
    [{ name: "Gothic_Colonnade_Arch", role: "arch", hasHaunchBrace: true, instanceCount: 10, trianglesPerInstance: 11000 }],
    { maxInstancedTotalTriangles: 0 },
  );
  assert(
    r812InstancedTriPass.ok &&
      r812InstancedTriPass.extraDrawCalls === 0 &&
      !r812InstancedTriFail.ok &&
      r812InstancedTriFail.issues.includes("INSTANCED_ARCH_TRIANGLE_BUDGET_EXCEEDED") &&
      !r812InvalidTriEntry.ok &&
      r812InvalidTriEntry.issues.includes("INVALID_ARCH_MODULE_ENTRY") &&
      !r812InvalidTriOpts.ok &&
      r812InvalidTriOpts.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R812 auditArchitecturalGroundingDatums instanced triangle budget guard regression failed",
  );

  // 73. R816 gorget close-up collar normalScale guard (FPS-LIke R665) & roofCenterOffsetErrorM guard (Star-Rush-Reborn R667 Villa_Terrace_C 2.1m overhang)
  const r816GorgetBad = { name: "Enemy_Front_Gorget_Gear", normalScale: 0.56, envMapIntensity: 0.78 };
  const r816GorgetFail = auditProceduralFabricAtlasGuard([r816GorgetBad], { enforceCollarCloseUpBudget: true });
  const r816GorgetClamped = auditProceduralFabricAtlasGuard([r816GorgetBad], {
    enforceCollarCloseUpBudget: true,
    apply: true,
  });
  const r816GorgetAfter = auditProceduralFabricAtlasGuard([r816GorgetBad], { enforceCollarCloseUpBudget: true });
  const r816RoofPass = auditArchitecturalGroundingDatums([
    { name: "Villa_Terrace_C_Roof_Aligned", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: 0.04 },
  ]);
  const r816RoofFail = auditArchitecturalGroundingDatums([
    { name: "Villa_Terrace_C_Roof_Overhang", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: 2.1 },
  ]);
  const r816RoofInvalidEntry = auditArchitecturalGroundingDatums([
    { name: "Villa_Terrace_C_Roof_Neg", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: -0.5 },
  ]);
  const r816RoofInvalidOpt = auditArchitecturalGroundingDatums(
    [{ name: "Villa_Terrace_C_Roof_Aligned", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: 0.0 }],
    { maxRoofCenterOffsetErrorM: 0 },
  );
  assert(
    !r816GorgetFail.ok &&
      r816GorgetFail.issues.includes("COLLAR_CLOSEUP_CORDURA_GRATING_RISK") &&
      r816GorgetClamped.collarClampedCount === 1 &&
      r816GorgetAfter.ok &&
      r816GorgetAfter.extraDrawCalls === 0 &&
      r816RoofPass.ok &&
      r816RoofPass.extraDrawCalls === 0 &&
      !r816RoofFail.ok &&
      r816RoofFail.issues.includes("ROOF_CENTER_OFFSET_MISALIGNMENT") &&
      !r816RoofInvalidEntry.ok &&
      r816RoofInvalidEntry.issues.includes("INVALID_ARCH_MODULE_ENTRY") &&
      !r816RoofInvalidOpt.ok &&
      r816RoofInvalidOpt.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R816 gorget collar normalScale & roofCenterOffsetErrorM guard regression failed",
  );

  // 74. R818 auditArchitecturalGroundingDatums wall_bench / sightline_relief guard (FPS-LIke R666, +0 DC)
  const r818WallBenchPass = auditArchitecturalGroundingDatums([
    {
      name: "Arch_CourtyardWallBench",
      role: "wall_bench",
      wallReliefDepthM: 0.24,
      hasDarkTrim: false,
      placementCount: 4,
      materialSlotCount: 3,
    },
  ]);
  const r818WallBenchFail = auditArchitecturalGroundingDatums([
    {
      name: "Arch_DeepDarkWallBench",
      role: "sightline_relief",
      wallReliefDepthM: 0.45,
      hasDarkTrim: true,
      placementCount: 8,
      materialSlotCount: 5,
    },
  ]);
  const r818WallBenchInvalidEntry = auditArchitecturalGroundingDatums([
    { name: "Arch_BadRelief", role: "wall_bench", wallReliefDepthM: -0.1 },
  ]);
  const r818WallBenchInvalidOpt = auditArchitecturalGroundingDatums(
    [{ name: "Arch_CourtyardWallBench", role: "wall_bench", wallReliefDepthM: 0.24 }],
    { maxWallReliefDepthM: 0 },
  );
  assert(
    r818WallBenchPass.ok &&
      r818WallBenchPass.extraDrawCalls === 0 &&
      r818WallBenchPass.groundedCount === 1 &&
      !r818WallBenchFail.ok &&
      r818WallBenchFail.issues.includes("WALL_RELIEF_CORRIDOR_INTRUSION") &&
      r818WallBenchFail.issues.includes("DARK_TRIM_ON_FOCAL_BENCH_RISK") &&
      r818WallBenchFail.issues.includes("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK") &&
      r818WallBenchFail.issues.includes("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT") &&
      !r818WallBenchInvalidEntry.ok &&
      r818WallBenchInvalidEntry.issues.includes("INVALID_ARCH_MODULE_ENTRY") &&
      !r818WallBenchInvalidOpt.ok &&
      r818WallBenchInvalidOpt.issues.includes("INVALID_GROUNDING_DATUM_OPTS"),
    "R818 wall_bench / sightline_relief guard regression failed",
  );

  return { ok: true, passed: 74 };
}

/**
 * Wet-surface / backlit puddle roughness floor guard (absorbs Star-Rush-Reborn R555).
 * Prevents mirror-like puddle roughness (<0.16) / clearcoatRoughness (<0.15) from blowing out
 * backlit ACES highlights (roadClip 2.29%->0.09%, clipHi 3.47%->0.03%) at +0 DC.
 */
export function auditWetSurfaceRoughnessFloor(
  materials,
  { minRoughness = 0.16, minClearcoatRoughness = 0.15, apply = false } = {},
) {
  const issues = [];
  const matList = Array.isArray(materials) ? materials.filter((m) => m && typeof m === "object") : [];
  if (matList.length === 0) issues.push("missing_materials");
  const rFloor = Number(minRoughness);
  const ccFloor = Number(minClearcoatRoughness);
  if (!Number.isFinite(rFloor) || rFloor <= 0 || rFloor > 1) issues.push("invalid_roughness_floor");
  if (!Number.isFinite(ccFloor) || ccFloor <= 0 || ccFloor > 1) issues.push("invalid_clearcoat_roughness_floor");
  if (issues.length > 0) {
    return { ok: false, checkedCount: 0, clampedCount: 0, extraDrawCalls: 0, violations: [], issues };
  }

  const violations = [];
  let clampedCount = 0;
  for (const mat of matList) {
    let touched = false;
    if (typeof mat.roughness === "number" && Number.isFinite(mat.roughness) && mat.roughness < rFloor) {
      if (apply) {
        mat.roughness = rFloor;
        touched = true;
      } else {
        violations.push("roughness_below_wet_floor");
      }
    }
    const hasClearcoat = typeof mat.clearcoat === "number" && mat.clearcoat > 0;
    if (
      hasClearcoat &&
      typeof mat.clearcoatRoughness === "number" &&
      Number.isFinite(mat.clearcoatRoughness) &&
      mat.clearcoatRoughness < ccFloor
    ) {
      if (apply) {
        mat.clearcoatRoughness = ccFloor;
        touched = true;
      } else {
        violations.push("clearcoat_roughness_below_wet_floor");
      }
    }
    if (touched) clampedCount += 1;
  }

  return {
    ok: violations.length === 0,
    checkedCount: matList.length,
    clampedCount,
    extraDrawCalls: 0,
    minRoughness: rFloor,
    minClearcoatRoughness: ccFloor,
    violations,
    issues: [],
  };
}

/**
 * Ground normal-grain & AO-contrast budget guard (absorbs FPS-LIke R577/R578 pixel audit).
 * Prevents aggressive floor normalScale (>=0.85) and harsh aoMapIntensity (e.g. 0.36->0.26)
 * from generating high-frequency ground grain (groundGrad 18.74-22.58) that competes with
 * foreground character silhouettes, at +0 DC.
 */
export function auditGroundNormalGrainBudget(
  materials,
  { maxNormalScale = 0.62, maxAoMapIntensity = null, apply = false } = {},
) {
  const issues = [];
  const matList = Array.isArray(materials) ? materials.filter((m) => m && typeof m === "object") : [];
  if (matList.length === 0) issues.push("missing_materials");
  const cap = Number(maxNormalScale);
  if (!Number.isFinite(cap) || cap <= 0 || cap > 2.0) issues.push("invalid_normal_scale_cap");
  const hasAoCap = maxAoMapIntensity !== null && maxAoMapIntensity !== undefined;
  const aoCap = hasAoCap ? Number(maxAoMapIntensity) : null;
  if (hasAoCap && (!Number.isFinite(aoCap) || aoCap < 0 || aoCap > 2.0)) {
    issues.push("invalid_ao_map_intensity_cap");
  }
  if (issues.length > 0) {
    return { ok: false, checkedCount: 0, clampedCount: 0, extraDrawCalls: 0, violations: [], issues };
  }

  const violations = [];
  let clampedCount = 0;
  for (const mat of matList) {
    const ns = mat.normalScale;
    let touched = false;
    if (ns && typeof ns === "object" && typeof ns.x === "number" && typeof ns.y === "number") {
      if (Math.abs(ns.x) > cap || Math.abs(ns.y) > cap) {
        if (apply) {
          if (Math.abs(ns.x) > cap) ns.x = Math.sign(ns.x || 1) * cap;
          if (Math.abs(ns.y) > cap) ns.y = Math.sign(ns.y || 1) * cap;
          touched = true;
        } else {
          violations.push("normal_scale_exceeds_grain_budget");
        }
      }
    } else if (typeof ns === "number" && Number.isFinite(ns) && Math.abs(ns) > cap) {
      if (apply) {
        mat.normalScale = Math.sign(ns || 1) * cap;
        touched = true;
      } else {
        violations.push("normal_scale_exceeds_grain_budget");
      }
    }
    if (hasAoCap && typeof mat.aoMapIntensity === "number" && Number.isFinite(mat.aoMapIntensity) && mat.aoMapIntensity > aoCap) {
      if (apply) {
        mat.aoMapIntensity = aoCap;
        touched = true;
      } else {
        violations.push("ao_map_intensity_exceeds_grain_budget");
      }
    }
    if (touched) clampedCount += 1;
  }

  return {
    ok: violations.length === 0,
    checkedCount: matList.length,
    clampedCount,
    extraDrawCalls: 0,
    maxNormalScale: cap,
    maxAoMapIntensity: aoCap,
    violations,
    issues: [],
  };
}

function segmentIntersectsAabb2D(x0, z0, x1, z1, minX, maxX, minZ, maxZ, eps = 1e-6) {
  const iMinX = minX + eps;
  const iMaxX = maxX - eps;
  const iMinZ = minZ + eps;
  const iMaxZ = maxZ - eps;
  if (iMinX >= iMaxX || iMinZ >= iMaxZ) return false;
  let tMin = 0;
  let tMax = 1;
  const dx = x1 - x0;
  const dz = z1 - z0;
  for (const [p, d, lo, hi] of [
    [x0, dx, iMinX, iMaxX],
    [z0, dz, iMinZ, iMaxZ],
  ]) {
    if (Math.abs(d) < 1e-9) {
      if (p <= lo || p >= hi) return false;
    } else {
      let t1 = (lo - p) / d;
      let t2 = (hi - p) / d;
      if (t1 > t2) [t1, t2] = [t2, t1];
      tMin = Math.max(tMin, t1);
      tMax = Math.min(tMax, t2);
      if (tMin > tMax) return false;
    }
  }
  return tMax >= tMin;
}

/**
 * Sunlit outward-shadow exterior skyline placement guard (absorbs FPS-LIke R587).
 * Verifies exterior upper-parapet skyline modules sit above minParapetY, cast shadows
 * strictly outside playable courtyard bounds, and reuse existing PBR material roles (+0 DC).
 */
export function auditSunlitOutwardSkylinePlacement(
  instances,
  {
    sunDirection = [14, 22, 10],
    playBounds = null,
    minParapetY = 3.5,
    allowedPbrRoles = null,
  } = {},
) {
  const issues = [];
  const list = Array.isArray(instances) ? instances.filter((it) => it && typeof it === "object") : [];
  if (list.length === 0) issues.push("missing_instances");
  const sunArr = Array.isArray(sunDirection)
    ? sunDirection.map(Number)
    : sunDirection && typeof sunDirection === "object"
      ? [Number(sunDirection.x), Number(sunDirection.y), Number(sunDirection.z)]
      : [NaN, NaN, NaN];
  const sunLen = Math.hypot(sunArr[0], sunArr[1], sunArr[2]);
  if (
    sunArr.length !== 3 ||
    sunArr.some((v) => !Number.isFinite(v)) ||
    sunLen <= 1e-6 ||
    sunArr[1] <= 1e-4
  ) {
    issues.push("invalid_sun_direction");
  }
  const pb = playBounds && typeof playBounds === "object" ? playBounds : null;
  const minX = Number(pb?.minX);
  const maxX = Number(pb?.maxX);
  const minZ = Number(pb?.minZ);
  const maxZ = Number(pb?.maxZ);
  if (
    !pb ||
    !Number.isFinite(minX) || !Number.isFinite(maxX) ||
    !Number.isFinite(minZ) || !Number.isFinite(maxZ) ||
    minX >= maxX || minZ >= maxZ
  ) {
    issues.push("invalid_play_bounds");
  }
  const parapetFloor = Number(minParapetY);
  if (!Number.isFinite(parapetFloor) || parapetFloor < 0) issues.push("invalid_min_parapet_y");
  if (issues.length > 0) {
    return {
      ok: false,
      auditedCount: 0,
      outwardSafeCount: 0,
      extraDrawCalls: 0,
      findings: [],
      issues,
    };
  }

  const sx = sunArr[0] / sunLen;
  const sy = sunArr[1] / sunLen;
  const sz = sunArr[2] / sunLen;
  const allowedSet = Array.isArray(allowedPbrRoles) && allowedPbrRoles.length > 0
    ? new Set(allowedPbrRoles.map((r) => String(r)))
    : null;
  const novelRoles = new Set();
  const findings = [];
  let outwardSafeCount = 0;

  for (let i = 0; i < list.length; i += 1) {
    const inst = list[i];
    const name = String(inst.name || `skyline_${i}`);
    const pos = inst.position;
    const px = Array.isArray(pos) ? Number(pos[0]) : Number(pos?.x);
    const py = Array.isArray(pos) ? Number(pos[1]) : Number(pos?.y);
    const pz = Array.isArray(pos) ? Number(pos[2]) : Number(pos?.z);
    const hRaw = inst.height ?? inst.userData?.height ?? 0;
    const height = Number(hRaw);
    const castShadow = inst.castShadow !== false;
    const pbrRole = inst.pbrRole ?? inst.userData?.pbrRole ?? null;
    const reasons = [];

    if (!Number.isFinite(px) || !Number.isFinite(py) || !Number.isFinite(pz)) {
      reasons.push("invalid_position");
    } else {
      if (py < parapetFloor - 1e-6) reasons.push("below_min_parapet_y");
      const topY = Math.max(0, py + (Number.isFinite(height) && height > 0 ? height : 0));
      if (castShadow && topY > 1e-4) {
        const t = topY / sy;
        const endX = px - sx * t;
        const endZ = pz - sz * t;
        if (segmentIntersectsAabb2D(px, pz, endX, endZ, minX, maxX, minZ, maxZ)) {
          reasons.push("shadow_intrudes_play_bounds");
        }
      }
    }
    if (allowedSet) {
      const roleKey = pbrRole ? String(pbrRole) : "";
      if (!roleKey || !allowedSet.has(roleKey)) {
        reasons.push("unbatched_pbr_role");
        novelRoles.add(roleKey || `__missing_${i}`);
      }
    }
    if (reasons.length === 0) {
      outwardSafeCount += 1;
    } else {
      findings.push({ name, reasons });
    }
  }

  return {
    ok: findings.length === 0,
    auditedCount: list.length,
    outwardSafeCount,
    extraDrawCalls: novelRoles.size,
    findings,
    issues: [],
  };
}

function parseHexColor24(hex) {
  if (typeof hex === "number" && Number.isInteger(hex) && hex >= 0 && hex <= 0xffffff) {
    return hex;
  }
  if (typeof hex === "string") {
    const cleaned = hex.trim().replace(/^#/, "").replace(/^0x/i, "");
    if (/^[0-9a-fA-F]{6}$/.test(cleaned)) {
      return Number.parseInt(cleaned, 16);
    }
  }
  return null;
}

function srgbRec709Luma(hex24) {
  const r = (hex24 >> 16) & 0xff;
  const g = (hex24 >> 8) & 0xff;
  const b = hex24 & 0xff;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/**
 * Luminance-preserving architectural material tint guard (absorbs FPS-LIke R596->R598).
 * Prevents darker saturated color tints (e.g. 0x6296a2 shutter / 0xf2baa0 brick) from
 * pulling shaded scene p5 shadow floor down while preserving hue/chromatic separation (+0 DC).
 */
export function calibrateLuminancePreservingMaterialTint(
  material,
  targetHex,
  {
    baselineHex = null,
    minSrgbLuma = 160,
    minBaselineRatio = 0.88,
    autoLift = true,
  } = {},
) {
  const issues = [];
  if (!material || typeof material !== "object" || !material.color || typeof material.color.setHex !== "function") {
    issues.push("invalid_material");
  }
  const targetNum = parseHexColor24(targetHex);
  if (targetNum === null) {
    issues.push("invalid_target_hex");
  }
  const floorLuma = Number(minSrgbLuma);
  const ratio = Number(minBaselineRatio);
  if (!Number.isFinite(floorLuma) || floorLuma < 0 || floorLuma > 255) {
    issues.push("invalid_min_srgb_luma");
  }
  if (!Number.isFinite(ratio) || ratio < 0 || ratio > 1.5) {
    issues.push("invalid_min_baseline_ratio");
  }
  if (issues.length > 0) {
    return {
      ok: false,
      lifted: false,
      extraDrawCalls: 0,
      baselineLuma: null,
      rawTargetLuma: null,
      appliedLuma: null,
      appliedHex: null,
      issues,
    };
  }

  const baseNum = baselineHex !== null
    ? parseHexColor24(baselineHex)
    : typeof material.color.getHex === "function"
      ? parseHexColor24(material.color.getHex())
      : 0xffffff;
  const effectiveBase = baseNum !== null ? baseNum : 0xffffff;
  const baselineLuma = srgbRec709Luma(effectiveBase);
  const rawTargetLuma = srgbRec709Luma(targetNum);
  const requiredLuma = Math.min(245, Math.max(floorLuma, baselineLuma * ratio));

  if (rawTargetLuma >= requiredLuma - 1e-6) {
    material.color.setHex(targetNum);
    return {
      ok: true,
      lifted: false,
      extraDrawCalls: 0,
      baselineLuma: Number(baselineLuma.toFixed(2)),
      rawTargetLuma: Number(rawTargetLuma.toFixed(2)),
      appliedLuma: Number(rawTargetLuma.toFixed(2)),
      appliedHex: targetNum,
      issues: [],
    };
  }

  if (!autoLift) {
    return {
      ok: false,
      lifted: false,
      extraDrawCalls: 0,
      baselineLuma: Number(baselineLuma.toFixed(2)),
      rawTargetLuma: Number(rawTargetLuma.toFixed(2)),
      appliedLuma: Number(rawTargetLuma.toFixed(2)),
      appliedHex: targetNum,
      issues: ["tint_luminance_drop_risks_shadow_floor"],
    };
  }

  // Lift channels toward requiredLuma while preserving channel ordering / hue
  const r0 = (targetNum >> 16) & 0xff;
  const g0 = (targetNum >> 8) & 0xff;
  const b0 = targetNum & 0xff;
  const delta = requiredLuma - rawTargetLuma;
  const step = Math.ceil(delta);
  const r1 = Math.min(255, r0 + step);
  const g1 = Math.min(255, g0 + step);
  const b1 = Math.min(255, b0 + step);
  const appliedHex = (r1 << 16) | (g1 << 8) | b1;
  const appliedLuma = srgbRec709Luma(appliedHex);
  material.color.setHex(appliedHex);

  return {
    ok: true,
    lifted: true,
    extraDrawCalls: 0,
    baselineLuma: Number(baselineLuma.toFixed(2)),
    rawTargetLuma: Number(rawTargetLuma.toFixed(2)),
    appliedLuma: Number(appliedLuma.toFixed(2)),
    appliedHex,
    issues: [],
  };
}

/**
 * Spatial bucket consolidation & peak draw-call audit (absorbs Star-Rush-Reborn R574/R603/R606/R642/R643).
 * Detects both:
 * 1) Over-fragmented spatial merge cells (non-shadow walls, small props/details/foliage,
 *    shadow arches) that inflate peak per-shot draw calls without visual benefit; and
 * 2) Over-coarse split thresholds (`splitThresholdTris > 20k shadow / 45k non-shadow`) that
 *    leave wide-footprint buckets unsplit and destroy frustum culling (SRR R642/R643 A/B/A proof:
 *    reverting 28k/65k -> 20k/45k immediately cut Shot04 295->262 DC (-33) & Shot05 239->205 DC (-34)).
 */
export function auditSpatialBucketConsolidation(buckets, opts = {}) {
  const minNonShadowCellM = Number.isFinite(opts.minNonShadowCellM) ? opts.minNonShadowCellM : 220;
  const minSmallPropCellM = Number.isFinite(opts.minSmallPropCellM) ? opts.minSmallPropCellM : 220;
  const minShadowArchCellM = Number.isFinite(opts.minShadowArchCellM) ? opts.minShadowArchCellM : 200;
  const maxPeakDrawCalls = Number.isFinite(opts.maxPeakDrawCalls) ? opts.maxPeakDrawCalls : 280;
  const peakShotDrawCalls = Number.isFinite(opts.peakShotDrawCalls) ? opts.peakShotDrawCalls : null;
  const maxShadowSplitThresholdTris = Number.isFinite(opts.maxShadowSplitThresholdTris)
    ? opts.maxShadowSplitThresholdTris
    : 20000;
  const maxNonShadowSplitThresholdTris = Number.isFinite(opts.maxNonShadowSplitThresholdTris)
    ? opts.maxNonShadowSplitThresholdTris
    : 45000;

  if (!Array.isArray(buckets) || buckets.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      bucketCount: 0,
      overFragmentedBuckets: [],
      overCoarseSplitBuckets: [],
      peakShotDrawCalls,
      maxPeakDrawCalls,
      issues: ["MISSING_SPATIAL_BUCKETS"],
    };
  }

  const issues = [];
  const overFragmentedBuckets = [];
  const overCoarseSplitBuckets = [];
  const addIssue = (code) => {
    if (!issues.includes(code)) issues.push(code);
  };

  for (const bucket of buckets) {
    if (!bucket || typeof bucket !== "object" || !Number.isFinite(bucket.cellSizeM) || bucket.cellSizeM <= 0) {
      addIssue("INVALID_SPATIAL_BUCKET_ENTRY");
      continue;
    }
    const name = String(bucket.name || "unnamed_bucket");
    const role = String(bucket.role || "generic");
    const cellSizeM = Number(bucket.cellSizeM);
    const castShadow = bucket.castShadow !== false;

    if (bucket.splitThresholdTris !== undefined && bucket.splitThresholdTris !== null) {
      const splitThresholdTris = Number(bucket.splitThresholdTris);
      if (!Number.isFinite(splitThresholdTris) || splitThresholdTris <= 0) {
        addIssue("INVALID_SPATIAL_BUCKET_ENTRY");
        continue;
      }
      const maxAllowedSplit = castShadow ? maxShadowSplitThresholdTris : maxNonShadowSplitThresholdTris;
      if (splitThresholdTris > maxAllowedSplit) {
        overCoarseSplitBuckets.push({
          name,
          role,
          castShadow,
          splitThresholdTris,
          maxAllowedSplitThresholdTris: maxAllowedSplit,
          reason: "OVERCOARSE_SPLIT_THRESHOLD_FRUSTUM_LOSS",
        });
        addIssue("OVERCOARSE_SPLIT_THRESHOLD_FRUSTUM_LOSS");
      }
    }

    if (role === "smallProp" || role === "detail" || role === "foliage") {
      if (cellSizeM < minSmallPropCellM) {
        overFragmentedBuckets.push({
          name,
          role,
          cellSizeM,
          minRequiredCellM: minSmallPropCellM,
          reason: "OVERFRAGMENTED_SMALL_PROP_BUCKET",
        });
        addIssue("OVERFRAGMENTED_SMALL_PROP_BUCKET");
      }
    } else if (role === "arch" && castShadow) {
      if (cellSizeM < minShadowArchCellM) {
        overFragmentedBuckets.push({
          name,
          role,
          cellSizeM,
          minRequiredCellM: minShadowArchCellM,
          reason: "OVERFRAGMENTED_SHADOW_ARCH_BUCKET",
        });
        addIssue("OVERFRAGMENTED_SHADOW_ARCH_BUCKET");
      }
    } else if (!castShadow && cellSizeM < minNonShadowCellM) {
      overFragmentedBuckets.push({
        name,
        role,
        cellSizeM,
        minRequiredCellM: minNonShadowCellM,
        reason: "OVERFRAGMENTED_NON_SHADOW_BUCKET",
      });
      addIssue("OVERFRAGMENTED_NON_SHADOW_BUCKET");
    }
  }

  if (peakShotDrawCalls !== null && peakShotDrawCalls > maxPeakDrawCalls) {
    addIssue("PEAK_SHOT_DRAW_CALL_OVERRUN");
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    bucketCount: buckets.length,
    overFragmentedBuckets,
    overCoarseSplitBuckets,
    peakShotDrawCalls,
    maxPeakDrawCalls,
    issues,
  };
}

const PERIODIC_FABRIC_GRATE_REGEX = /\b(?:sin|cos)\s*\([^)]*\)\s*\*\s*(?:sin|cos)\s*\([^)]*\)/i;

/**
 * Procedural fabric / cloth atlas moire & normal-gain guard (absorbs FPS-LIke R641).
 * Flags periodic orthogonal trig patterns (e.g. `sin(lx*1.4)*sin(ly*1.4)` or `sin(lx*1.6)*cos(ly*1.6)`)
 * that create coarse-grate close-up fabric moire on collars/shemaghs/plate-carriers, excessive normal
 * bake gain (>1.4, recommending <=1.35 with low-frequency organic drape + fine noise), and crushed
 * fabric envMapIntensity (<0.75, recommending >=0.78) at +0 DC.
 */
export function auditProceduralFabricAtlasGuard(materials, opts = {}) {
  const maxNormalBakeGain = opts.maxNormalBakeGain === undefined ? 1.4 : Number(opts.maxNormalBakeGain);
  const recommendedNormalGain = opts.recommendedNormalGain === undefined ? 1.35 : Number(opts.recommendedNormalGain);
  const minFabricEnvIntensity = opts.minFabricEnvIntensity === undefined ? 0.75 : Number(opts.minFabricEnvIntensity);
  const detectPeriodicGrate = opts.detectPeriodicGrate !== false;
  const enforceCollarCloseUpBudget = opts.enforceCollarCloseUpBudget === true;
  const collarCloseUpMaxNormalScale =
    opts.collarCloseUpMaxNormalScale === undefined ? 0.22 : Number(opts.collarCloseUpMaxNormalScale);
  const recommendedCollarNormalScale =
    opts.recommendedCollarNormalScale === undefined ? 0.18 : Number(opts.recommendedCollarNormalScale);
  const collarZoneRegex =
    opts.collarZonePattern instanceof RegExp
      ? opts.collarZonePattern
      : /collar|neck|throat|gaiter|clavicle|shemagh|gorget/i;
  const apply = opts.apply === true;
  const issues = [];
  const addIssue = (code) => {
    if (!issues.includes(code)) issues.push(code);
  };

  if (
    !Number.isFinite(maxNormalBakeGain) ||
    maxNormalBakeGain <= 0 ||
    !Number.isFinite(recommendedNormalGain) ||
    recommendedNormalGain <= 0 ||
    recommendedNormalGain > maxNormalBakeGain ||
    !Number.isFinite(minFabricEnvIntensity) ||
    minFabricEnvIntensity < 0 ||
    minFabricEnvIntensity > 4 ||
    !Number.isFinite(collarCloseUpMaxNormalScale) ||
    collarCloseUpMaxNormalScale <= 0 ||
    !Number.isFinite(recommendedCollarNormalScale) ||
    recommendedCollarNormalScale <= 0 ||
    recommendedCollarNormalScale > collarCloseUpMaxNormalScale
  ) {
    return {
      ok: false,
      extraDrawCalls: 0,
      auditedCount: 0,
      clampedCount: 0,
      collarClampedCount: 0,
      flaggedMaterials: [],
      issues: ["INVALID_FABRIC_ATLAS_OPTS"],
    };
  }

  if (!Array.isArray(materials) || materials.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      auditedCount: 0,
      clampedCount: 0,
      collarClampedCount: 0,
      flaggedMaterials: [],
      issues: ["MISSING_FABRIC_MATERIALS"],
    };
  }

  const flaggedMaterials = [];
  let clampedCount = 0;
  let collarClampedCount = 0;

  for (let i = 0; i < materials.length; i += 1) {
    const m = materials[i];
    if (!m || typeof m !== "object") {
      addIssue("INVALID_FABRIC_ATLAS_ENTRY");
      flaggedMaterials.push({ name: `material_${i}`, reasons: ["INVALID_FABRIC_ATLAS_ENTRY"] });
      continue;
    }
    const name = String(m.name || m.role || `material_${i}`);
    const reasons = [];

    const expr = String(m.patternExpr ?? m.shaderSource ?? m.userData?.patternExpr ?? "");
    if (detectPeriodicGrate && expr && PERIODIC_FABRIC_GRATE_REGEX.test(expr)) {
      reasons.push("PERIODIC_FABRIC_GRATE_MOIRE_RISK");
      addIssue("PERIODIC_FABRIC_GRATE_MOIRE_RISK");
    }

    let gain = null;
    if (m.normalBakeGain !== undefined && m.normalBakeGain !== null) {
      gain = Number(m.normalBakeGain);
    } else if (typeof m.normalScale === "number") {
      gain = m.normalScale;
    } else if (m.normalScale && typeof m.normalScale === "object") {
      const nx = Number(m.normalScale.x);
      const ny = Number(m.normalScale.y);
      if (!Number.isFinite(nx) || !Number.isFinite(ny) || nx < 0 || ny < 0) {
        reasons.push("INVALID_FABRIC_ATLAS_ENTRY");
        addIssue("INVALID_FABRIC_ATLAS_ENTRY");
      } else {
        gain = Math.max(nx, ny);
      }
    }

    if (gain !== null) {
      if (!Number.isFinite(gain) || gain < 0) {
        reasons.push("INVALID_FABRIC_ATLAS_ENTRY");
        addIssue("INVALID_FABRIC_ATLAS_ENTRY");
      } else if (gain > maxNormalBakeGain + 1e-9) {
        reasons.push("EXCESSIVE_FABRIC_NORMAL_GAIN");
        addIssue("EXCESSIVE_FABRIC_NORMAL_GAIN");
        if (apply) {
          if (m.normalScale && typeof m.normalScale.set === "function") {
            m.normalScale.set(
              Math.min(Number(m.normalScale.x), recommendedNormalGain),
              Math.min(Number(m.normalScale.y), recommendedNormalGain),
            );
            clampedCount += 1;
          } else if (m.normalScale && typeof m.normalScale === "object") {
            m.normalScale.x = Math.min(Number(m.normalScale.x), recommendedNormalGain);
            m.normalScale.y = Math.min(Number(m.normalScale.y), recommendedNormalGain);
            clampedCount += 1;
          } else if (typeof m.normalBakeGain === "number") {
            m.normalBakeGain = recommendedNormalGain;
            clampedCount += 1;
          }
        }
      }
    }

    if (enforceCollarCloseUpBudget && gain !== null && Number.isFinite(gain) && gain >= 0) {
      const zoneLabel = String(m.zone || m.role || m.userData?.zone || name);
      const isCollarZone = m.isCloseUpCollarZone === true || m.userData?.isCloseUpCollarZone === true || collarZoneRegex.test(zoneLabel);
      if (isCollarZone && gain > collarCloseUpMaxNormalScale + 1e-9) {
        reasons.push("COLLAR_CLOSEUP_CORDURA_GRATING_RISK");
        addIssue("COLLAR_CLOSEUP_CORDURA_GRATING_RISK");
        if (apply) {
          if (m.normalScale && typeof m.normalScale.set === "function") {
            m.normalScale.set(
              Math.min(Number(m.normalScale.x), recommendedCollarNormalScale),
              Math.min(Number(m.normalScale.y), recommendedCollarNormalScale),
            );
            clampedCount += 1;
            collarClampedCount += 1;
          } else if (m.normalScale && typeof m.normalScale === "object") {
            m.normalScale.x = Math.min(Number(m.normalScale.x), recommendedCollarNormalScale);
            m.normalScale.y = Math.min(Number(m.normalScale.y), recommendedCollarNormalScale);
            clampedCount += 1;
            collarClampedCount += 1;
          } else if (typeof m.normalScale === "number") {
            m.normalScale = Math.min(m.normalScale, recommendedCollarNormalScale);
            clampedCount += 1;
            collarClampedCount += 1;
          } else if (typeof m.normalBakeGain === "number") {
            m.normalBakeGain = Math.min(m.normalBakeGain, recommendedCollarNormalScale);
            clampedCount += 1;
            collarClampedCount += 1;
          }
        }
      }
    }

    if (m.envMapIntensity !== undefined && m.envMapIntensity !== null) {
      const envInt = Number(m.envMapIntensity);
      if (!Number.isFinite(envInt) || envInt < 0) {
        reasons.push("INVALID_FABRIC_ATLAS_ENTRY");
        addIssue("INVALID_FABRIC_ATLAS_ENTRY");
      } else if (envInt < minFabricEnvIntensity - 1e-9) {
        reasons.push("LOW_FABRIC_ENV_INTENSITY");
        addIssue("LOW_FABRIC_ENV_INTENSITY");
        if (apply) {
          m.envMapIntensity = minFabricEnvIntensity;
          clampedCount += 1;
        }
      }
    }

    if (reasons.length > 0) {
      flaggedMaterials.push({ name, reasons, normalBakeGain: gain, envMapIntensity: m.envMapIntensity ?? null });
    }
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    auditedCount: materials.length,
    clampedCount,
    collarClampedCount,
    flaggedMaterials,
    issues,
  };
}

/**
 * Architectural grounding & eye-level datum audit for modular courtyard/corridor kits
 * (absorbs FPS-LIke R642 adoption of demo-pale-signal/src/station.js: +19.9 kB, +0 DC).
 * Checks that vertical pilasters/walls include a low wall-base kick-shoe (y <= 0.12m) and
 * an eye-level datum band (0.95m..1.45m), cover monoliths keep sightline-safe height (<=0.95m)
 * with a curb collar, and total kit GLB stays within budget (<= 1.5 MiB default).
 */
export function auditArchitecturalGroundingDatums(modules, opts = {}) {
  const maxKickShoeY = opts.maxKickShoeY === undefined ? 0.12 : Number(opts.maxKickShoeY);
  const datumBandMinY = opts.datumBandMinY === undefined ? 0.95 : Number(opts.datumBandMinY);
  const datumBandMaxY = opts.datumBandMaxY === undefined ? 1.45 : Number(opts.datumBandMaxY);
  const maxCoverHeightM = opts.maxCoverHeightM === undefined ? 0.95 : Number(opts.maxCoverHeightM);
  const maxKitGlbKb = opts.maxKitGlbKb === undefined ? 1536 : Number(opts.maxKitGlbKb);
  const kitGlbKb = opts.kitGlbKb === undefined || opts.kitGlbKb === null ? null : Number(opts.kitGlbKb);
  const minBalconyY = opts.minBalconyY === undefined ? 2.45 : Number(opts.minBalconyY);
  const maxBalconyY = opts.maxBalconyY === undefined ? 4.5 : Number(opts.maxBalconyY);
  const minCurbFurnitureLuma = opts.minCurbFurnitureLuma === undefined ? 0.22 : Number(opts.minCurbFurnitureLuma);
  const maxDecorativePropPlacements =
    opts.maxDecorativePropPlacements === undefined ? 6 : Number(opts.maxDecorativePropPlacements);
  const maxBracketMetalness = opts.maxBracketMetalness === undefined ? 0.6 : Number(opts.maxBracketMetalness);
  const minDarkBracketLuma = opts.minDarkBracketLuma === undefined ? 0.38 : Number(opts.minDarkBracketLuma);
  const highInstanceThreshold = opts.highInstanceThreshold === undefined ? 24 : Number(opts.highInstanceThreshold);
  const maxHighInstanceMaterialSlots =
    opts.maxHighInstanceMaterialSlots === undefined ? 4 : Number(opts.maxHighInstanceMaterialSlots);
  const maxInstancedTotalTriangles =
    opts.maxInstancedTotalTriangles === undefined ? 180000 : Number(opts.maxInstancedTotalTriangles);
  const maxRoofCenterOffsetErrorM =
    opts.maxRoofCenterOffsetErrorM === undefined ? 0.25 : Number(opts.maxRoofCenterOffsetErrorM);
  const maxWallReliefDepthM =
    opts.maxWallReliefDepthM === undefined ? 0.28 : Number(opts.maxWallReliefDepthM);
  const require360Enclosure = opts.require360Enclosure === true;
  const requiredDirections =
    Array.isArray(opts.requiredDirections) && opts.requiredDirections.length > 0
      ? opts.requiredDirections.map((d) => String(d).trim().toUpperCase()).filter(Boolean)
      : ["N", "S", "E", "W"];
  const issues = [];
  const addIssue = (code) => {
    if (!issues.includes(code)) issues.push(code);
  };

  if (
    !Number.isFinite(maxKickShoeY) ||
    maxKickShoeY <= 0 ||
    !Number.isFinite(datumBandMinY) ||
    !Number.isFinite(datumBandMaxY) ||
    datumBandMinY <= maxKickShoeY ||
    datumBandMaxY <= datumBandMinY ||
    !Number.isFinite(maxCoverHeightM) ||
    maxCoverHeightM <= 0 ||
    !Number.isFinite(maxKitGlbKb) ||
    maxKitGlbKb <= 0 ||
    (kitGlbKb !== null && (!Number.isFinite(kitGlbKb) || kitGlbKb < 0)) ||
    !Number.isFinite(minBalconyY) ||
    minBalconyY <= datumBandMaxY ||
    !Number.isFinite(maxBalconyY) ||
    maxBalconyY <= minBalconyY ||
    !Number.isFinite(minCurbFurnitureLuma) ||
    minCurbFurnitureLuma <= 0 ||
    minCurbFurnitureLuma > 1 ||
    !Number.isInteger(maxDecorativePropPlacements) ||
    maxDecorativePropPlacements <= 0 ||
    !Number.isFinite(maxBracketMetalness) ||
    maxBracketMetalness <= 0 ||
    maxBracketMetalness > 1 ||
    !Number.isFinite(minDarkBracketLuma) ||
    minDarkBracketLuma <= 0 ||
    minDarkBracketLuma > 1 ||
    !Number.isInteger(highInstanceThreshold) ||
    highInstanceThreshold <= 0 ||
    !Number.isInteger(maxHighInstanceMaterialSlots) ||
    maxHighInstanceMaterialSlots <= 0 ||
    !Number.isInteger(maxInstancedTotalTriangles) ||
    maxInstancedTotalTriangles <= 0 ||
    !Number.isFinite(maxRoofCenterOffsetErrorM) ||
    maxRoofCenterOffsetErrorM <= 0 ||
    !Number.isFinite(maxWallReliefDepthM) ||
    maxWallReliefDepthM <= 0
  ) {
    return {
      ok: false,
      extraDrawCalls: 0,
      auditedCount: 0,
      groundedCount: 0,
      coveredDirections: [],
      missingDirections: [],
      findings: [],
      issues: ["INVALID_GROUNDING_DATUM_OPTS"],
    };
  }

  if (!Array.isArray(modules) || modules.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      auditedCount: 0,
      groundedCount: 0,
      coveredDirections: [],
      missingDirections: [],
      findings: [],
      issues: ["MISSING_ARCH_MODULES"],
    };
  }

  const findings = [];
  const coveredDirectionsSet = new Set();
  let groundedCount = 0;

  for (let i = 0; i < modules.length; i += 1) {
    const mod = modules[i];
    if (!mod || typeof mod !== "object") {
      addIssue("INVALID_ARCH_MODULE_ENTRY");
      findings.push({ name: `module_${i}`, reasons: ["INVALID_ARCH_MODULE_ENTRY"] });
      continue;
    }
    const name = String(mod.name || `module_${i}`);
    const role = String(mod.role || "pilaster").toLowerCase();
    const reasons = [];

    if (typeof mod.direction === "string" && mod.direction.trim()) {
      coveredDirectionsSet.add(mod.direction.trim().toUpperCase());
    }
    if (Array.isArray(mod.directions)) {
      for (const dir of mod.directions) {
        if (typeof dir === "string" && dir.trim()) {
          coveredDirectionsSet.add(dir.trim().toUpperCase());
        }
      }
    }

    if (role === "pilaster" || role === "wall") {
      const kickY = mod.kickShoeY === undefined || mod.kickShoeY === null ? null : Number(mod.kickShoeY);
      const datumY = mod.datumBandY === undefined || mod.datumBandY === null ? null : Number(mod.datumBandY);
      if (kickY === null || !Number.isFinite(kickY) || kickY < 0 || kickY > maxKickShoeY + 1e-9) {
        reasons.push("MISSING_OR_HIGH_WALL_BASE_KICK_SHOE");
        addIssue("MISSING_OR_HIGH_WALL_BASE_KICK_SHOE");
      }
      if (datumY === null || !Number.isFinite(datumY) || datumY < datumBandMinY - 1e-9 || datumY > datumBandMaxY + 1e-9) {
        reasons.push("MISSING_OR_MISALIGNED_EYE_LEVEL_DATUM");
        addIssue("MISSING_OR_MISALIGNED_EYE_LEVEL_DATUM");
      }
    } else if (role === "cover" || role === "monolith") {
      const hasCurb = mod.hasCurbCollar === true;
      const topY = mod.topY === undefined || mod.topY === null ? null : Number(mod.topY);
      if (!hasCurb) {
        reasons.push("MISSING_COVER_CURB_COLLAR");
        addIssue("MISSING_COVER_CURB_COLLAR");
      }
      if (topY === null || !Number.isFinite(topY) || topY <= 0) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else if (topY > maxCoverHeightM + 1e-9) {
        reasons.push("COVER_SIGHTLINE_HEIGHT_OVERRUN");
        addIssue("COVER_SIGHTLINE_HEIGHT_OVERRUN");
      }
    } else if (role === "arch" || role === "pergola") {
      if (mod.hasHaunchBrace !== true) {
        reasons.push("MISSING_ARCH_HAUNCH_BRACE");
        addIssue("MISSING_ARCH_HAUNCH_BRACE");
      }
    } else if (role === "balcony" || role === "roofline_gable") {
      const rawBaseY = mod.baseY !== undefined ? mod.baseY : mod.y;
      const baseY = rawBaseY === undefined || rawBaseY === null ? null : Number(rawBaseY);
      if (baseY === null || !Number.isFinite(baseY) || baseY < minBalconyY - 1e-9 || baseY > maxBalconyY + 1e-9) {
        reasons.push("BALCONY_BELOW_SIGHTLINE_CLEARANCE");
        addIssue("BALCONY_BELOW_SIGHTLINE_CLEARANCE");
      }
      if (role === "balcony" && mod.hasCorbelOrRailing !== true) {
        reasons.push("MISSING_BALCONY_CORBEL_OR_RAILING");
        addIssue("MISSING_BALCONY_CORBEL_OR_RAILING");
      }
      if (mod.roofCenterOffsetErrorM !== undefined && mod.roofCenterOffsetErrorM !== null) {
        const roofOffsetErr = Number(mod.roofCenterOffsetErrorM);
        if (!Number.isFinite(roofOffsetErr) || roofOffsetErr < 0) {
          reasons.push("INVALID_ARCH_MODULE_ENTRY");
          addIssue("INVALID_ARCH_MODULE_ENTRY");
        } else if (roofOffsetErr > maxRoofCenterOffsetErrorM + 1e-9) {
          reasons.push("ROOF_CENTER_OFFSET_MISALIGNMENT");
          addIssue("ROOF_CENTER_OFFSET_MISALIGNMENT");
        }
      }
    } else if (role === "curb_furniture" || role === "bollard") {
      const albedoLuma = mod.albedoLuma === undefined || mod.albedoLuma === null ? null : Number(mod.albedoLuma);
      if (albedoLuma === null || !Number.isFinite(albedoLuma) || albedoLuma < 0 || albedoLuma > 1) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else if (albedoLuma < minCurbFurnitureLuma - 1e-9 && mod.hasWarmFootLampOrLimestone !== true) {
        reasons.push("DARK_METAL_CURB_FURNITURE_CRUSH_RISK");
        addIssue("DARK_METAL_CURB_FURNITURE_CRUSH_RISK");
      }
    } else if (role === "lantern_plinth" || role === "bracket_trim") {
      const placementCount =
        mod.placementCount === undefined || mod.placementCount === null ? 1 : Number(mod.placementCount);
      const metalness = mod.metalness === undefined || mod.metalness === null ? 0 : Number(mod.metalness);
      const albedoLuma = mod.albedoLuma === undefined || mod.albedoLuma === null ? 0.5 : Number(mod.albedoLuma);
      if (
        !Number.isInteger(placementCount) ||
        placementCount <= 0 ||
        !Number.isFinite(metalness) ||
        metalness < 0 ||
        metalness > 1 ||
        !Number.isFinite(albedoLuma) ||
        albedoLuma < 0 ||
        albedoLuma > 1
      ) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else {
        if (placementCount > maxDecorativePropPlacements) {
          reasons.push("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK");
          addIssue("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK");
        }
        if (metalness >= maxBracketMetalness - 1e-9 && albedoLuma <= minDarkBracketLuma + 1e-9) {
          reasons.push("DARK_METALLIC_BRACKET_CRUSH_RISK");
          addIssue("DARK_METALLIC_BRACKET_CRUSH_RISK");
        }
      }
    } else if (role === "wall_bench" || role === "sightline_relief") {
      // Absorbs FPS-LIke R666: focal sightline wall bench / relief must stay shallow (<=0.28m)
      // to protect corridor clearance, avoid dark ArchTrim brackets, and stay within lean placement/material caps (+0 DC).
      const wallReliefDepthM =
        mod.wallReliefDepthM === undefined || mod.wallReliefDepthM === null ? null : Number(mod.wallReliefDepthM);
      const placementCount =
        mod.placementCount === undefined || mod.placementCount === null ? 1 : Number(mod.placementCount);
      const slotCount =
        mod.materialSlotCount === undefined || mod.materialSlotCount === null ? 3 : Number(mod.materialSlotCount);
      if (
        wallReliefDepthM === null ||
        !Number.isFinite(wallReliefDepthM) ||
        wallReliefDepthM <= 0 ||
        !Number.isInteger(placementCount) ||
        placementCount <= 0 ||
        !Number.isInteger(slotCount) ||
        slotCount <= 0
      ) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else {
        if (wallReliefDepthM > maxWallReliefDepthM + 1e-9) {
          reasons.push("WALL_RELIEF_CORRIDOR_INTRUSION");
          addIssue("WALL_RELIEF_CORRIDOR_INTRUSION");
        }
        if (mod.hasDarkTrim === true) {
          reasons.push("DARK_TRIM_ON_FOCAL_BENCH_RISK");
          addIssue("DARK_TRIM_ON_FOCAL_BENCH_RISK");
        }
        if (placementCount > maxDecorativePropPlacements) {
          reasons.push("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK");
          addIssue("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK");
        }
        if (slotCount > maxHighInstanceMaterialSlots) {
          reasons.push("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT");
          addIssue("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT");
        }
      }
    } else {
      reasons.push("INVALID_ARCH_MODULE_ENTRY");
      addIssue("INVALID_ARCH_MODULE_ENTRY");
    }

    if (mod.instanceCount !== undefined && mod.instanceCount !== null && mod.materialSlotCount !== undefined && mod.materialSlotCount !== null) {
      const instCount = Number(mod.instanceCount);
      const slotCount = Number(mod.materialSlotCount);
      if (!Number.isInteger(instCount) || instCount <= 0 || !Number.isInteger(slotCount) || slotCount <= 0) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else if (instCount >= highInstanceThreshold && slotCount > maxHighInstanceMaterialSlots) {
        reasons.push("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT");
        addIssue("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT");
      }
    }

    if (mod.trianglesPerInstance !== undefined && mod.trianglesPerInstance !== null) {
      const trisPerInst = Number(mod.trianglesPerInstance);
      const rawInstCount =
        mod.instanceCount !== undefined && mod.instanceCount !== null
          ? Number(mod.instanceCount)
          : mod.placementCount !== undefined && mod.placementCount !== null
            ? Number(mod.placementCount)
            : 1;
      if (!Number.isInteger(trisPerInst) || trisPerInst <= 0 || !Number.isInteger(rawInstCount) || rawInstCount <= 0) {
        reasons.push("INVALID_ARCH_MODULE_ENTRY");
        addIssue("INVALID_ARCH_MODULE_ENTRY");
      } else if (trisPerInst * rawInstCount > maxInstancedTotalTriangles) {
        reasons.push("INSTANCED_ARCH_TRIANGLE_BUDGET_EXCEEDED");
        addIssue("INSTANCED_ARCH_TRIANGLE_BUDGET_EXCEEDED");
      }
    }

    if (reasons.length === 0) {
      groundedCount += 1;
    } else {
      findings.push({ name, role, reasons });
    }
  }

  const missingDirections = require360Enclosure
    ? requiredDirections.filter((dir) => !coveredDirectionsSet.has(dir))
    : [];
  if (missingDirections.length > 0) {
    addIssue("INCOMPLETE_360_ROOFLINE_ENCLOSURE");
  }

  if (kitGlbKb !== null && kitGlbKb > maxKitGlbKb + 1e-9) {
    addIssue("ARCH_KIT_GLB_BUDGET_OVERRUN");
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    auditedCount: modules.length,
    groundedCount,
    kitGlbKb,
    maxKitGlbKb,
    coveredDirections: Array.from(coveredDirectionsSet),
    missingDirections,
    findings,
    issues,
  };
}

/**
 * Compute exact shortest 2D XZ distance from a camera/observer point to a
 * world-space AABB (compatible with THREE.Box3 { min: {x,z}, max: {x,z} }).
 * Returns 0 when the point lies inside the XZ footprint of the box.
 */
export function computeExactXzAabbDistance(bounds, point) {
  if (
    !bounds ||
    !bounds.min ||
    !bounds.max ||
    !point ||
    !Number.isFinite(bounds.min.x) ||
    !Number.isFinite(bounds.min.z) ||
    !Number.isFinite(bounds.max.x) ||
    !Number.isFinite(bounds.max.z) ||
    !Number.isFinite(point.x) ||
    !Number.isFinite(point.z)
  ) {
    return NaN;
  }
  const minX = Math.min(bounds.min.x, bounds.max.x);
  const maxX = Math.max(bounds.min.x, bounds.max.x);
  const minZ = Math.min(bounds.min.z, bounds.max.z);
  const maxZ = Math.max(bounds.min.z, bounds.max.z);
  const dx = point.x < minX ? minX - point.x : point.x > maxX ? point.x - maxX : 0;
  const dz = point.z < minZ ? minZ - point.z : point.z > maxZ ? point.z - maxZ : 0;
  return Math.hypot(dx, dz);
}

/**
 * Cull elongated corridor/roadside/coastal strip buckets using exact XZ AABB
 * distance instead of bounding-sphere (maxDist + radius) inflation
 * (absorbs Star-Rush-Reborn R614: Shot 04 300 -> 269 DC, -358k tris, +0 DC).
 *
 * @param {Array<{ name?: string, aabb?: { min: {x:number,z:number}, max: {x:number,z:number} }, maxDistM?: number, mesh?: { visible: boolean } }>} buckets
 * @param {{ x: number, z: number }} cameraPos
 * @param {{ defaultMaxDistM?: number, applyVisibility?: boolean }} [opts]
 */
export function cullStripBucketsByXzAabb(buckets, cameraPos, opts = {}) {
  const defaultMaxDistM = Number.isFinite(opts.defaultMaxDistM) ? opts.defaultMaxDistM : 165;
  const applyVisibility = opts.applyVisibility === true;
  const issues = [];

  if (!Array.isArray(buckets) || buckets.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      visibleCount: 0,
      culledCount: 0,
      sphereOverRetainedCount: 0,
      decisions: [],
      issues: ["MISSING_STRIP_BUCKETS"],
    };
  }
  if (!cameraPos || !Number.isFinite(cameraPos.x) || !Number.isFinite(cameraPos.z)) {
    return {
      ok: false,
      extraDrawCalls: 0,
      visibleCount: 0,
      culledCount: 0,
      sphereOverRetainedCount: 0,
      decisions: [],
      issues: ["INVALID_CAMERA_POSITION"],
    };
  }

  let visibleCount = 0;
  let culledCount = 0;
  let sphereOverRetainedCount = 0;
  const decisions = [];

  for (let i = 0; i < buckets.length; i += 1) {
    const b = buckets[i];
    const name = String(b?.name ?? `bucket_${i}`);
    const maxDistM = Number.isFinite(b?.maxDistM) ? b.maxDistM : defaultMaxDistM;
    const distXzM = computeExactXzAabbDistance(b?.aabb, cameraPos);
    if (!Number.isFinite(distXzM)) {
      issues.push(`INVALID_BUCKET_AABB(${name})`);
      continue;
    }

    const visible = distXzM <= maxDistM;
    if (visible) visibleCount += 1;
    else culledCount += 1;

    // Compare against naive bounding-sphere (centerDist <= maxDistM + radius)
    const cx = 0.5 * (b.aabb.min.x + b.aabb.max.x);
    const cz = 0.5 * (b.aabb.min.z + b.aabb.max.z);
    const hx = 0.5 * Math.abs(b.aabb.max.x - b.aabb.min.x);
    const hz = 0.5 * Math.abs(b.aabb.max.z - b.aabb.min.z);
    const sphereRadius = Math.hypot(hx, hz);
    const centerDist = Math.hypot(cameraPos.x - cx, cameraPos.z - cz);
    const sphereWouldKeep = centerDist <= maxDistM + sphereRadius;
    if (!visible && sphereWouldKeep) sphereOverRetainedCount += 1;

    if (applyVisibility && b?.mesh && typeof b.mesh === "object") {
      b.mesh.visible = visible;
    }
    decisions.push({ name, distXzM: Number(distXzM.toFixed(3)), maxDistM, visible, sphereWouldKeep });
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    visibleCount,
    culledCount,
    sphereOverRetainedCount,
    decisions,
    issues,
  };
}

/**
 * Compute exact inverse 'ZXY' rotation and local offset so a child contact-shadow
 * disc (lying in local XY with +Z normal) stays strictly flat at world y=groundY
 * with world normal (0,1,0) even when the parent hero root uses 'YXZ' pitch/roll/lift
 * during cast anticipation, lunge, or stagger (absorbs MOBA-Like R646, +0 DC).
 *
 * @param {{ pitchRad?: number, rollRad?: number, heroY?: number, groundY?: number } | null} heroPose
 * @param {{ applyToObject?: { position: { set?: Function, x: number, y: number, z: number }, rotation: { order: string, set?: Function, x: number, y: number, z: number } } }} [opts]
 */
export function computeInverseZxyContactShadowTransform(heroPose, opts = {}) {
  if (!heroPose || typeof heroPose !== "object") {
    return {
      ok: false,
      extraDrawCalls: 0,
      eulerOrder: "ZXY",
      rotation: null,
      localPosition: null,
      issues: ["MISSING_HERO_POSE"],
    };
  }
  const pitchRad = Number(heroPose.pitchRad ?? 0);
  const rollRad = Number(heroPose.rollRad ?? 0);
  const heroY = Number(heroPose.heroY ?? 0);
  const groundY = Number(heroPose.groundY ?? 0.016);
  const issues = [];
  if (!Number.isFinite(pitchRad)) issues.push("INVALID_PITCH_RAD");
  if (!Number.isFinite(rollRad)) issues.push("INVALID_ROLL_RAD");
  if (!Number.isFinite(heroY)) issues.push("INVALID_HERO_Y");
  if (!Number.isFinite(groundY)) issues.push("INVALID_GROUND_Y");
  if (issues.length > 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      eulerOrder: "ZXY",
      rotation: null,
      localPosition: null,
      issues,
    };
  }

  const dy = groundY - heroY;
  const cp = Math.cos(pitchRad);
  const sp = Math.sin(pitchRad);
  const cr = Math.cos(rollRad);
  const sr = Math.sin(rollRad);

  const rotation = {
    order: "ZXY",
    x: -pitchRad - Math.PI / 2,
    y: 0,
    z: -rollRad,
  };
  const localPosition = {
    x: dy * cp * sr,
    y: dy * cp * cr,
    z: -dy * sp,
  };

  const target = opts?.applyToObject;
  if (target && typeof target === "object") {
    if (target.rotation && typeof target.rotation === "object") {
      target.rotation.order = "ZXY";
      if (typeof target.rotation.set === "function") {
        target.rotation.set(rotation.x, rotation.y, rotation.z, "ZXY");
      } else {
        target.rotation.x = rotation.x;
        target.rotation.y = rotation.y;
        target.rotation.z = rotation.z;
      }
    }
    if (target.position && typeof target.position === "object") {
      if (typeof target.position.set === "function") {
        target.position.set(localPosition.x, localPosition.y, localPosition.z);
      } else {
        target.position.x = localPosition.x;
        target.position.y = localPosition.y;
        target.position.z = localPosition.z;
      }
    }
  }

  return {
    ok: true,
    extraDrawCalls: 0,
    eulerOrder: "ZXY",
    rotation,
    localPosition,
    issues: [],
  };
}

/**
 * Prevent white-base glTF MeshStandardMaterial.color clamp-collapse where
 * Math.min(1, 1.0 * >1.0) silently maps distinct squad slots back to (1,1,1)
 * (absorbs FPS-LIke R618, +0 DC). Validates or normalizes slot multipliers to
 * energy-conserving <=1.0 RGB pairs with guaranteed inter-slot separation.
 *
 * @param {{ r: number, g: number, b: number } | null} baseRgb
 * @param {Array<{ slotId?: string, multRgb?: [number, number, number], material?: { color?: { setRGB?: Function, r: number, g: number, b: number } } }>} slotSpecs
 * @param {{ minSlotSeparation?: number, autoNormalizeEnergyConserving?: boolean }} [opts]
 */
export function calibrateEnergyConservingSquadColorPairs(baseRgb, slotSpecs, opts = {}) {
  const minSlotSeparation = Number.isFinite(opts.minSlotSeparation) ? opts.minSlotSeparation : 0.04;
  const autoNormalize = opts.autoNormalizeEnergyConserving === true;
  const issues = [];

  if (
    !baseRgb ||
    typeof baseRgb !== "object" ||
    !Number.isFinite(baseRgb.r) ||
    !Number.isFinite(baseRgb.g) ||
    !Number.isFinite(baseRgb.b)
  ) {
    return {
      ok: false,
      extraDrawCalls: 0,
      clampCollapsedSlotIds: [],
      collapsedPairs: [],
      calibratedSlots: [],
      issues: ["INVALID_BASE_RGB"],
    };
  }
  if (!Array.isArray(slotSpecs) || slotSpecs.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      clampCollapsedSlotIds: [],
      collapsedPairs: [],
      calibratedSlots: [],
      issues: ["MISSING_SLOT_SPECS"],
    };
  }

  // Snapshot base RGB up front so mutating spec.material.color in place
  // cannot corrupt subsequent slots if baseRgb aliases slotSpecs[0].material.color.
  const baseR = baseRgb.r;
  const baseG = baseRgb.g;
  const baseB = baseRgb.b;
  const clampCollapsedSlotIds = [];
  const calibratedSlots = [];

  for (let i = 0; i < slotSpecs.length; i += 1) {
    const spec = slotSpecs[i];
    const slotId = String(spec?.slotId ?? `slot_${i}`);
    const m = spec?.multRgb;
    if (!Array.isArray(m) || m.length < 3 || !m.every((v) => Number.isFinite(v) && v >= 0)) {
      issues.push(`INVALID_SLOT_MULT(${slotId})`);
      continue;
    }
    const rawR = baseR * m[0];
    const rawG = baseG * m[1];
    const rawB = baseB * m[2];
    const peak = Math.max(rawR, rawG, rawB);
    const exceededUnit = peak > 1.0 + 1e-6;
    if (exceededUnit) {
      clampCollapsedSlotIds.push(slotId);
      if (!autoNormalize) {
        issues.push(`WHITE_BASE_CLAMP_COLLAPSE(${slotId},peak=${peak.toFixed(3)})`);
      }
    }

    let r;
    let g;
    let b;
    if (autoNormalize && exceededUnit) {
      r = rawR / peak;
      g = rawG / peak;
      b = rawB / peak;
    } else {
      r = Math.min(1, rawR);
      g = Math.min(1, rawG);
      b = Math.min(1, rawB);
    }

    if (spec?.material?.color && typeof spec.material.color === "object") {
      if (typeof spec.material.color.setRGB === "function") {
        spec.material.color.setRGB(r, g, b);
      } else {
        spec.material.color.r = r;
        spec.material.color.g = g;
        spec.material.color.b = b;
      }
    }
    calibratedSlots.push({ slotId, rgb: [Number(r.toFixed(4)), Number(g.toFixed(4)), Number(b.toFixed(4))], exceededUnit });
  }

  const collapsedPairs = [];
  for (let i = 0; i < calibratedSlots.length; i += 1) {
    for (let j = i + 1; j < calibratedSlots.length; j += 1) {
      const a = calibratedSlots[i];
      const b = calibratedSlots[j];
      const maxDelta = Math.max(
        Math.abs(a.rgb[0] - b.rgb[0]),
        Math.abs(a.rgb[1] - b.rgb[1]),
        Math.abs(a.rgb[2] - b.rgb[2]),
      );
      if (maxDelta < minSlotSeparation) {
        collapsedPairs.push({ a: a.slotId, b: b.slotId, maxDelta: Number(maxDelta.toFixed(4)) });
        issues.push(`SQUAD_SLOT_COLOR_COLLAPSED(${a.slotId},${b.slotId},delta=${maxDelta.toFixed(4)})`);
      }
    }
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    clampCollapsedSlotIds,
    collapsedPairs,
    calibratedSlots,
    issues,
  };
}

/**
 * Compute & optionally apply world-space Y anchors for hero overhead status markers (e.g. stun)
 * and floor-locked CC rings (e.g. slow/frost) at +0 DC (absorbs MOBA-Like R658).
 * Prevents hardcoded overhead Y (e.g. 3.25m) from clipping inside scaled clarity-v2 hero silhouettes
 * (Veyra 4.25m / Kael 3.95m) and prevents ground rings from floating (+0.53m) during cast levitate
 * or sinking (-0.17m) during crouch.
 *
 * @param {{
 *   visualHeightM: number,
 *   rootWorldY?: number,
 *   groundY?: number,
 *   observedOverheadY?: number,
 *   observedGroundRingY?: number,
 * }} heroMetrics
 * @param {{
 *   overheadClearanceM?: number,
 *   minClearanceM?: number,
 *   floorOffsetM?: number,
 *   maxGroundDriftM?: number,
 *   overheadObject?: { position?: { y: number } },
 *   groundRingObject?: { position?: { y: number } },
 * }} [opts]
 */
export function computeHeroAttachmentAnchors(heroMetrics, opts = {}) {
  const issues = [];
  if (!heroMetrics || typeof heroMetrics !== "object") {
    return {
      ok: false,
      extraDrawCalls: 0,
      overheadWorldY: null,
      groundRingWorldY: null,
      issues: ["MISSING_HERO_METRICS"],
    };
  }
  const visualHeightM = Number(heroMetrics.visualHeightM);
  if (!Number.isFinite(visualHeightM) || visualHeightM <= 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      overheadWorldY: null,
      groundRingWorldY: null,
      issues: ["INVALID_VISUAL_HEIGHT_M"],
    };
  }
  const groundY = Number.isFinite(heroMetrics.groundY) ? Number(heroMetrics.groundY) : 0;
  const rootWorldY = Number.isFinite(heroMetrics.rootWorldY) ? Number(heroMetrics.rootWorldY) : groundY;
  const overheadClearanceM = Number.isFinite(opts.overheadClearanceM) ? Math.max(0.05, Number(opts.overheadClearanceM)) : 0.52;
  const minClearanceM = Number.isFinite(opts.minClearanceM) ? Math.max(0.01, Number(opts.minClearanceM)) : 0.25;
  const floorOffsetM = Number.isFinite(opts.floorOffsetM) ? Number(opts.floorOffsetM) : 0.05;
  const maxGroundDriftM = Number.isFinite(opts.maxGroundDriftM) ? Math.max(0.001, Number(opts.maxGroundDriftM)) : 0.03;

  const overheadWorldY = Number((Math.max(groundY, rootWorldY) + visualHeightM + overheadClearanceM).toFixed(4));
  const groundRingWorldY = Number((groundY + floorOffsetM).toFixed(4));

  if (opts.overheadObject && opts.overheadObject.position) {
    opts.overheadObject.position.y = overheadWorldY;
  }
  if (opts.groundRingObject && opts.groundRingObject.position) {
    opts.groundRingObject.position.y = groundRingWorldY;
  }

  if (Number.isFinite(heroMetrics.observedOverheadY)) {
    const obsTop = Number(heroMetrics.observedOverheadY);
    const minReqTop = Math.max(groundY, rootWorldY) + visualHeightM + minClearanceM;
    if (obsTop < minReqTop - 1e-6) {
      issues.push(`OVERHEAD_MARKER_CLIPS_HERO_SILHOUETTE:${obsTop.toFixed(3)}<${minReqTop.toFixed(3)}`);
    }
  }
  if (Number.isFinite(heroMetrics.observedGroundRingY)) {
    const obsRing = Number(heroMetrics.observedGroundRingY);
    const drift = Math.abs(obsRing - groundRingWorldY);
    if (drift > maxGroundDriftM + 1e-6) {
      issues.push(`GROUND_CC_RING_DETACHED_FROM_FLOOR:drift=${drift.toFixed(3)}m`);
    }
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    overheadWorldY,
    groundRingWorldY,
    verticalRootOffsetM: Number((rootWorldY - groundY).toFixed(4)),
    issues,
  };
}

/**
 * Audit (and optionally auto-lift) backlit background/coastal landmark material albedos
 * at +0 DC (absorbs Star-Rush-Reborn R622-R624: dark low-albedo roof tiles or alphaTest
 * foliage cards draped on flat-UV sea stacks trigger backlit dark15 crush spikes, whereas
 * high-luminance sunlit architectural landmarks lift horizon gradient with 0 dark15 crush).
 *
 * @param {Array<{
 *   name?: string,
 *   color?: { r?: number, g?: number, b?: number, getHex?: () => number, setHex?: (h: number) => void },
 *   colorHex?: number | string,
 *   alphaTest?: number,
 *   isTerrainDraped?: boolean,
 * }>} materials
 * @param {{
 *   minSrgbLuma?: number,
 *   autoLiftToFloor?: boolean,
 *   disallowAlphaTestOnTerrain?: boolean,
 * }} [opts]
 */
export function auditBacklitLandmarkAlbedoBudget(materials, opts = {}) {
  const minSrgbLuma = Number.isFinite(opts.minSrgbLuma) ? Math.max(0.05, Math.min(0.95, Number(opts.minSrgbLuma))) : 0.24;
  const autoLiftToFloor = opts.autoLiftToFloor === true;
  const disallowAlphaTestOnTerrain = opts.disallowAlphaTestOnTerrain !== false;
  const enforceBacklitDuskFloor = opts.enforceBacklitDuskFloor === true;
  const minBacklitEnvIntensity = Number.isFinite(opts.minBacklitEnvIntensity)
    ? Math.max(0, Number(opts.minBacklitEnvIntensity))
    : 0.75;
  const minDuskEmissiveIntensity = Number.isFinite(opts.minDuskEmissiveIntensity)
    ? Math.max(0, Number(opts.minDuskEmissiveIntensity))
    : 0.16;
  const duskEmissiveHex = Number.isFinite(opts.duskEmissiveHex) ? Number(opts.duskEmissiveHex) : 0x1e1915;

  if (!Array.isArray(materials) || materials.length === 0) {
    return {
      ok: false,
      extraDrawCalls: 0,
      auditedCount: 0,
      darkMaterials: [],
      alphaTestTerrainMaterials: [],
      lowDuskFloorMaterials: [],
      liftedCount: 0,
      duskFloorLiftedCount: 0,
      minSrgbLuma,
      issues: ["MISSING_LANDMARK_MATERIALS"],
    };
  }

  const issues = [];
  const darkMaterials = [];
  const alphaTestTerrainMaterials = [];
  const lowDuskFloorMaterials = [];
  let auditedCount = 0;
  let liftedCount = 0;
  let duskFloorLiftedCount = 0;

  for (let i = 0; i < materials.length; i += 1) {
    const mat = materials[i];
    if (!mat || typeof mat !== "object") {
      issues.push(`INVALID_LANDMARK_MATERIAL_ENTRY(${i})`);
      continue;
    }
    auditedCount += 1;
    const name = String(mat.name || `landmark_mat_${i}`);

    if (disallowAlphaTestOnTerrain && mat.isTerrainDraped === true && Number(mat.alphaTest) > 0) {
      alphaTestTerrainMaterials.push(name);
      issues.push(`ALPHA_TEST_ON_BACKLIT_TERRAIN(${name},alphaTest=${Number(mat.alphaTest).toFixed(2)})`);
    }

    let luma = null;
    let hex24 = null;
    if (mat.color && typeof mat.color.getHex === "function") {
      hex24 = parseHexColor24(mat.color.getHex());
      if (hex24 !== null) luma = srgbRec709Luma(hex24) / 255;
    } else if (mat.colorHex !== undefined && mat.colorHex !== null) {
      hex24 = parseHexColor24(mat.colorHex);
      if (hex24 !== null) luma = srgbRec709Luma(hex24) / 255;
    } else if (
      mat.color &&
      Number.isFinite(mat.color.r) &&
      Number.isFinite(mat.color.g) &&
      Number.isFinite(mat.color.b)
    ) {
      const maxCh = Math.max(mat.color.r, mat.color.g, mat.color.b);
      const scale = maxCh > 1.001 ? 1 / 255 : 1;
      luma = (0.2126 * mat.color.r + 0.7152 * mat.color.g + 0.0722 * mat.color.b) * scale;
    }

    if (luma === null) {
      issues.push(`MISSING_LANDMARK_MATERIAL_COLOR(${name})`);
      continue;
    }

    if (luma < minSrgbLuma - 1e-6) {
      if (autoLiftToFloor && mat.color && typeof mat.color.setHex === "function" && hex24 !== null) {
        const step = Math.ceil((minSrgbLuma - luma) * 255);
        const r1 = Math.min(255, ((hex24 >> 16) & 0xff) + step);
        const g1 = Math.min(255, ((hex24 >> 8) & 0xff) + step);
        const b1 = Math.min(255, (hex24 & 0xff) + step);
        mat.color.setHex((r1 << 16) | (g1 << 8) | b1);
        liftedCount += 1;
      } else if (
        autoLiftToFloor &&
        mat.color &&
        Number.isFinite(mat.color.r) &&
        Number.isFinite(mat.color.g) &&
        Number.isFinite(mat.color.b)
      ) {
        const delta = minSrgbLuma - luma;
        mat.color.r = Math.min(1, mat.color.r + delta);
        mat.color.g = Math.min(1, mat.color.g + delta);
        mat.color.b = Math.min(1, mat.color.b + delta);
        liftedCount += 1;
      } else {
        darkMaterials.push({ name, srgbLuma: Number(luma.toFixed(4)) });
        issues.push(`BACKLIT_LANDMARK_ALBEDO_TOO_DARK(${name},luma=${luma.toFixed(3)}<${minSrgbLuma.toFixed(3)})`);
      }
    }

    if (enforceBacklitDuskFloor) {
      let duskViolation = false;
      if (Number.isFinite(mat.envMapIntensity) && mat.envMapIntensity < minBacklitEnvIntensity - 1e-6) {
        if (autoLiftToFloor) {
          mat.envMapIntensity = minBacklitEnvIntensity;
          duskFloorLiftedCount += 1;
        } else {
          duskViolation = true;
          issues.push(`BACKLIT_ENV_INTENSITY_TOO_LOW(${name},env=${mat.envMapIntensity.toFixed(2)}<${minBacklitEnvIntensity.toFixed(2)})`);
        }
      }
      if (typeof mat.emissiveIntensity === "number" && mat.emissiveIntensity < minDuskEmissiveIntensity - 1e-6) {
        if (autoLiftToFloor) {
          mat.emissiveIntensity = minDuskEmissiveIntensity;
          if (mat.emissive && typeof mat.emissive.setHex === "function") {
            mat.emissive.setHex(duskEmissiveHex);
          }
          duskFloorLiftedCount += 1;
        } else {
          duskViolation = true;
          issues.push(`BACKLIT_DUSK_EMISSIVE_FLOOR_TOO_LOW(${name},emissive=${mat.emissiveIntensity.toFixed(2)}<${minDuskEmissiveIntensity.toFixed(2)})`);
        }
      }
      if (duskViolation) {
        lowDuskFloorMaterials.push(name);
      }
    }
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    auditedCount,
    darkMaterials,
    alphaTestTerrainMaterials,
    lowDuskFloorMaterials,
    liftedCount,
    duskFloorLiftedCount,
    minSrgbLuma,
    issues,
  };
}

/**
 * Per-instance material isolation for cloned skinned rigs (absorbs MOBA-Like R638).
 * SkeletonUtils.clone() shares MeshStandardMaterial references across duplicate character
 * instances, causing cross-hero cast/hit emissive bleed and restore leaks. Clones materials
 * per instance while keeping GPU texture references shared (+0 DC, optional subtle tint).
 */
export function isolateClonedRigMaterials(root, opts = {}) {
  if (!root || typeof root.traverse !== "function") {
    return {
      ok: false,
      extraDrawCalls: 0,
      isolatedCount: 0,
      preservedShaderHookCount: 0,
      preservedCacheKeyCount: 0,
      skippedByFilterCount: 0,
      texturesShared: true,
      issues: ["MISSING_RIG_ROOT"],
    };
  }
  const tintHex = Number.isInteger(opts.tintHex) ? opts.tintHex & 0xffffff : null;
  const tintBlend = Number.isFinite(opts.tintBlend) ? Math.max(0, Math.min(1, opts.tintBlend)) : 0;
  const meshFilter = typeof opts.meshFilter === "function" ? opts.meshFilter : null;
  const issues = [];
  const clonedMap = new Map();
  let isolatedCount = 0;
  let preservedShaderHookCount = 0;
  let preservedCacheKeyCount = 0;
  let skippedByFilterCount = 0;

  const cloneOne = (mat) => {
    if (!mat || typeof mat !== "object") return mat;
    if (clonedMap.has(mat)) return clonedMap.get(mat);
    if (typeof mat.clone !== "function") {
      if (!issues.includes("MATERIAL_NOT_CLONEABLE")) issues.push("MATERIAL_NOT_CLONEABLE");
      return mat;
    }
    const copy = mat.clone();
    // MOBA-Like R641 fix: Three.js Material.clone() silently drops own onBeforeCompile & customProgramCacheKey.
    if (
      typeof mat.onBeforeCompile === "function" &&
      (Object.prototype.hasOwnProperty.call(mat, "onBeforeCompile") ||
        mat.onBeforeCompile !== copy.onBeforeCompile)
    ) {
      copy.onBeforeCompile = mat.onBeforeCompile;
      preservedShaderHookCount += 1;
    }
    if (
      typeof mat.customProgramCacheKey === "function" &&
      (Object.prototype.hasOwnProperty.call(mat, "customProgramCacheKey") ||
        mat.customProgramCacheKey !== copy.customProgramCacheKey)
    ) {
      copy.customProgramCacheKey = mat.customProgramCacheKey;
      preservedCacheKeyCount += 1;
    }
    if (
      tintHex !== null &&
      tintBlend > 0 &&
      copy.color &&
      typeof copy.color.getHex === "function" &&
      typeof copy.color.setHex === "function"
    ) {
      const base = copy.color.getHex();
      const r0 = (base >> 16) & 0xff;
      const g0 = (base >> 8) & 0xff;
      const b0 = base & 0xff;
      const rt = (tintHex >> 16) & 0xff;
      const gt = (tintHex >> 8) & 0xff;
      const bt = tintHex & 0xff;
      const r1 = Math.round(r0 + (rt - r0) * tintBlend);
      const g1 = Math.round(g0 + (gt - g0) * tintBlend);
      const b1 = Math.round(b0 + (bt - b0) * tintBlend);
      copy.color.setHex((r1 << 16) | (g1 << 8) | b1);
    }
    clonedMap.set(mat, copy);
    isolatedCount += 1;
    return copy;
  };

  root.traverse((node) => {
    if (!node || !node.isMesh || !node.material) return;
    if (meshFilter && !meshFilter(node)) {
      skippedByFilterCount += 1;
      return;
    }
    if (Array.isArray(node.material)) {
      node.material = node.material.map(cloneOne);
    } else {
      node.material = cloneOne(node.material);
    }
  });

  if (isolatedCount === 0 && skippedByFilterCount === 0 && issues.length === 0) {
    issues.push("NO_MESH_MATERIALS_FOUND");
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    isolatedCount,
    preservedShaderHookCount,
    preservedCacheKeyCount,
    skippedByFilterCount,
    texturesShared: true,
    issues,
  };
}

/**
 * Codifies Star-Rush-Reborn R610 (+0 DC backlit clearcoat grazing Fresnel & shadowed asphalt bounce guard):
 * - Validates clearcoat grazing Fresnel is shadow-room-clamped (prevents backlit specular collapse without blowing out highlights).
 * - Validates asphalt normalScale stays within [minNormalScale, maxNormalScale] (default 0.45..0.75) for road micro-relief.
 * - Enforces asphaltWarmBounceFloor >= minAsphaltWarmBounceFloor (default 0.56), catching the R610 pitfall where dropping
 *   aWarmBounce trough from 0.58 to 0.42 pushed 1/80 cell (Shot 04 r3c3) to dark15=11.7%.
 */
export function auditBacklitClearcoatAndAsphaltBounce(cfg, opts = {}) {
  const minAsphaltWarmBounceFloor = Number(opts.minAsphaltWarmBounceFloor ?? 0.56);
  const minNormalScale = Number(opts.minNormalScale ?? 0.45);
  const maxNormalScale = Number(opts.maxNormalScale ?? 0.75);
  const maxClearcoatFresnelGain = Number(opts.maxClearcoatFresnelGain ?? 0.45);
  const issues = [];

  if (!cfg || typeof cfg !== "object") {
    return {
      ok: false,
      extraDrawCalls: 0,
      asphaltWarmBounceFloor: null,
      asphaltNormalScale: null,
      clearcoatFresnelGain: null,
      issues: ["MISSING_CLEARCOAT_ASPHALT_CONFIG"],
    };
  }

  const paintMat = cfg.paintMaterial && typeof cfg.paintMaterial === "object" ? cfg.paintMaterial : null;
  const roadMat = cfg.asphaltMaterial && typeof cfg.asphaltMaterial === "object" ? cfg.asphaltMaterial : null;

  const clearcoat = Number(cfg.clearcoat ?? paintMat?.clearcoat ?? 0);
  const clearcoatFresnelGain = Number(cfg.clearcoatFresnelGain ?? 0);
  const shadowRoomClamped = cfg.shadowRoomClamped === true;
  const asphaltNormalScale = Number(
    cfg.asphaltNormalScale ??
      (roadMat?.normalScale && typeof roadMat.normalScale.x === "number" ? roadMat.normalScale.x : NaN),
  );
  const asphaltWarmBounceFloor = Number(cfg.asphaltWarmBounceFloor);

  if (!Number.isFinite(clearcoat) || clearcoat < 0.5) {
    issues.push("INSUFFICIENT_CLEARCOAT_LAYER");
  }
  if (!Number.isFinite(clearcoatFresnelGain) || clearcoatFresnelGain <= 0 || clearcoatFresnelGain > maxClearcoatFresnelGain) {
    issues.push("INVALID_CLEARCOAT_FRESNEL_GAIN");
  }
  if (!shadowRoomClamped) {
    issues.push("CLEARCOAT_FRESNEL_UNCLAMPED");
  }
  if (!Number.isFinite(asphaltNormalScale) || asphaltNormalScale < minNormalScale || asphaltNormalScale > maxNormalScale) {
    issues.push("ASPHALT_NORMAL_SCALE_OUT_OF_RANGE");
  }
  if (!Number.isFinite(asphaltWarmBounceFloor) || asphaltWarmBounceFloor < minAsphaltWarmBounceFloor) {
    issues.push("ASPHALT_WARM_BOUNCE_TOO_DARK");
  }

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    asphaltWarmBounceFloor: Number.isFinite(asphaltWarmBounceFloor) ? asphaltWarmBounceFloor : null,
    asphaltNormalScale: Number.isFinite(asphaltNormalScale) ? asphaltNormalScale : null,
    clearcoatFresnelGain: Number.isFinite(clearcoatFresnelGain) ? clearcoatFresnelGain : null,
    issues,
  };
}

const SOFTWARE_GL_RENDERER_RE = /(swiftshader|llvmpipe|mesa offscreen|microsoft basic render|software rasterizer)/i;

/**
 * Resolve a non-destructive software-WebGL (SwiftShader/llvmpipe) render profile while keeping
 * the hardware GPU path completely untouched (absorbs FPS-LIke R635/R637 & Star-Rush-Reborn R635).
 * Under software WebGL: clamps shadow map to <=512 BasicShadowMap (or disables shadows when
 * swDisableShadowMap=true), halves pixelRatio to <=0.5, disables EffectComposer post-processing
 * & PMREM IBL (crushed FPS-LIke R637 SwiftShader median 850ms -> 33.5ms, -96.1%), and recommends
 * skipLateCompileAsync=true to prevent a single ~1500ms late GLB compileAsync spike after start
 * from starving 230ms input-hold smoke tests.
 */
export function resolveSoftwareGlSafeRenderProfile(opts = {}) {
  if (!opts || typeof opts !== "object" || Array.isArray(opts)) {
    return {
      ok: false,
      error: "invalid_software_gl_profile_input",
      issues: ["invalid_software_gl_profile_input"],
      warnings: [],
    };
  }
  const hwShadowMapSize = opts.hwShadowMapSize === undefined ? 2048 : Number(opts.hwShadowMapSize);
  const swShadowMapMax = opts.swShadowMapMax === undefined ? 512 : Number(opts.swShadowMapMax);
  const hwPixelRatio = opts.hwPixelRatio === undefined ? 1 : Number(opts.hwPixelRatio);
  const swPixelRatioMax = opts.swPixelRatioMax === undefined ? 0.5 : Number(opts.swPixelRatioMax);
  const swSkinnedGlbTriBudget = opts.swSkinnedGlbTriBudget === undefined ? 60000 : Number(opts.swSkinnedGlbTriBudget);
  const swStaticArchKitMaxKb = opts.swStaticArchKitMaxKb === undefined ? 512 : Number(opts.swStaticArchKitMaxKb);
  if (
    !Number.isFinite(hwShadowMapSize) ||
    hwShadowMapSize <= 0 ||
    !Number.isFinite(swShadowMapMax) ||
    swShadowMapMax <= 0 ||
    !Number.isFinite(hwPixelRatio) ||
    hwPixelRatio <= 0 ||
    !Number.isFinite(swPixelRatioMax) ||
    swPixelRatioMax <= 0 ||
    !Number.isFinite(swSkinnedGlbTriBudget) ||
    swSkinnedGlbTriBudget <= 0 ||
    !Number.isFinite(swStaticArchKitMaxKb) ||
    swStaticArchKitMaxKb <= 0
  ) {
    return {
      ok: false,
      error: "invalid_software_gl_profile_input",
      issues: ["invalid_shadow_map_or_pixel_ratio"],
      warnings: [],
    };
  }

  const rendererString = typeof opts.rendererString === "string" ? opts.rendererString : "";
  const isSoftwareGl =
    typeof opts.isSoftwareGl === "boolean"
      ? opts.isSoftwareGl
      : SOFTWARE_GL_RENDERER_RE.test(rendererString);

  const shadowMapEnabled = isSoftwareGl ? opts.swDisableShadowMap !== true : opts.hwEnableShadowMap !== false;
  const shadowMapSize = isSoftwareGl ? Math.min(hwShadowMapSize, swShadowMapMax) : hwShadowMapSize;
  const shadowMapType = isSoftwareGl ? "BasicShadowMap" : (opts.hwShadowMapType || "PCFSoftShadowMap");
  const pixelRatio = isSoftwareGl ? Math.min(hwPixelRatio, swPixelRatioMax) : hwPixelRatio;
  const enablePostComposer = isSoftwareGl ? false : opts.hwEnablePostComposer !== false;
  const enableIblEnvironment = isSoftwareGl ? false : opts.hwEnableIblEnvironment !== false;
  const skipLateCompileAsync = isSoftwareGl ? true : false;
  const skipHighPolySkinnedGlbUpgrade = isSoftwareGl ? true : false;
  // Absorbs FPS-LIke R650-R651: even when skinned GLBs are gated or <=150k, static high-poly arch kits
  // (e.g. 1.29 MiB courtyard_arch_kit.glb), 2048x1024 HDRI PMREM baking, and per-pixel FBM fragment shaders
  // still push multi-round SwiftShader to 211->364ms/frame and 180s timeout. Gate on softwareGl only (0 HW impact).
  const skipStaticHighPolyArchKit = isSoftwareGl ? true : false;
  const skipHdriPmremBake = isSoftwareGl ? true : false;
  const skipProceduralFbmFragment = isSoftwareGl ? true : false;

  const warnings = [];
  const cur = opts.currentConfig && typeof opts.currentConfig === "object" ? opts.currentConfig : null;
  if (isSoftwareGl && cur) {
    if (cur.enablePostComposer === true) {
      warnings.push("software_gl_composer_bottleneck");
    }
    if (Number.isFinite(Number(cur.shadowMapSize)) && Number(cur.shadowMapSize) > swShadowMapMax) {
      warnings.push("software_gl_highres_shadow_bottleneck");
    }
    if (Number.isFinite(Number(cur.pixelRatio)) && Number(cur.pixelRatio) > swPixelRatioMax) {
      warnings.push("software_gl_full_dpr_bottleneck");
    }
    if (cur.useCompileAsyncAfterStart === true) {
      warnings.push("software_gl_late_compile_spike_risk");
    }
    if (
      cur.loadSkinnedGlbOnSoftwareGl === true ||
      (Number.isFinite(Number(cur.skinnedGlbTris)) && Number(cur.skinnedGlbTris) > swSkinnedGlbTriBudget)
    ) {
      warnings.push("software_gl_skinned_glb_swapchain_risk");
    }
    if (
      cur.loadStaticArchKitOnSoftwareGl === true ||
      (Number.isFinite(Number(cur.staticArchKitKb)) && Number(cur.staticArchKitKb) > swStaticArchKitMaxKb)
    ) {
      warnings.push("software_gl_static_arch_kit_bottleneck");
    }
    if (cur.enableHdriPmremBake === true) {
      warnings.push("software_gl_hdri_pmrem_bake_bottleneck");
    }
    if (cur.enableProceduralFbmFragment === true) {
      warnings.push("software_gl_fragment_fbm_fillrate_bottleneck");
    }
  }

  if (opts.directionalLight) {
    if (isSoftwareGl && !shadowMapEnabled) {
      opts.directionalLight.castShadow = false;
    }
    if (opts.directionalLight.shadow && opts.directionalLight.shadow.mapSize) {
      if (typeof opts.directionalLight.shadow.mapSize.set === "function") {
        opts.directionalLight.shadow.mapSize.set(shadowMapSize, shadowMapSize);
      } else {
        opts.directionalLight.shadow.mapSize.width = shadowMapSize;
        opts.directionalLight.shadow.mapSize.height = shadowMapSize;
      }
    }
  }

  return {
    ok: warnings.length === 0,
    isSoftwareGl,
    hardwarePathUnchanged: !isSoftwareGl,
    shadowMapEnabled,
    shadowMapSize,
    shadowMapType,
    pixelRatio,
    enablePostComposer,
    enableIblEnvironment,
    skipLateCompileAsync,
    skipHighPolySkinnedGlbUpgrade,
    skipStaticHighPolyArchKit,
    skipHdriPmremBake,
    skipProceduralFbmFragment,
    swSkinnedGlbTriBudget,
    swStaticArchKitMaxKb,
    bypassReason: isSoftwareGl ? "software_gl_fast_path" : null,
    warnings,
    issues: warnings,
  };
}

export async function runThreeIntegrationTest(threeModulePath) {
  const [{ default: path }, { pathToFileURL }] = await Promise.all([
    import("node:path"),
    import("node:url"),
  ]);
  const modUrl = threeModulePath.startsWith("file://")
    ? threeModulePath
    : pathToFileURL(path.resolve(threeModulePath)).href;
  const THREE = await import(modUrl);

  // 1. Real THREE.ShaderMaterial sky anti-banding
  const sky = new THREE.ShaderMaterial({
    fragmentShader: "void main(){ gl_FragColor = vec4(0.18, 0.35, 0.72, 1.0); #include <dithering_fragment> }",
  });
  patchSkyMaterialAntiBanding(sky);
  assert(sky.fragmentShader.includes("applySkyAntiBandingDither"), "THREE.ShaderMaterial dither injection failed");

  // 2. Real THREE.MeshStandardMaterial coprime 3-tap + eye-level clarity
  const wall = new THREE.MeshStandardMaterial({ color: new THREE.Color(0.02, 0.03, 0.06), envMapIntensity: 1.4 });
  const clarity = applyEyeLevelClarityToThreeMaterial(wall);
  assert(clarity.afterLum >= 0.159 && wall.envMapIntensity <= 0.45, "THREE.MeshStandardMaterial clarity clamp failed");
  patchTerrainCoprimeAntiTile(wall);
  const shaderStub = {
    vertexShader: "#include <common>\nvoid main(){ #include <worldpos_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <map_fragment> }",
  };
  wall.onBeforeCompile(shaderStub, null);
  assert(
    shaderStub.fragmentShader.includes("sampleCoprimeAntiTile") &&
      wall.customProgramCacheKey().includes("game_b_coprime_3tap_v1"),
    "THREE.MeshStandardMaterial coprime onBeforeCompile failed",
  );

  // 3. Real THREE.PerspectiveCamera over-shoulder & chase dynamics
  const cam = new THREE.PerspectiveCamera(58, 16 / 9, 0.1, 1000);
  const os = applyOverShoulderCameraToThree(
    cam,
    new THREE.Vector3(0, 1.5, 0),
    new THREE.Vector3(0.45, 0.25, 2.8),
    { wallHitFraction: 0.05, minDistance: 0.65, chestClearance: 0.42 },
  );
  assert(os.chestSafe && cam.position.distanceTo(new THREE.Vector3(0, 1.5, 0)) >= 0.649, "THREE camera chest guard failed");

  const ch = applyChaseCameraToThree(
    cam,
    new THREE.Vector3(0, 0, 0),
    new THREE.Vector3(0, 0, -1),
    { speedKmh: 240, maxSpeedKmh: 260, steerInput: 1.0, dt: 0.05 },
  );
  assert(cam.fov === ch.fov && cam.fov > 58, "THREE.PerspectiveCamera chase FOV update failed");

  // 4. Real THREE.Mesh alphaTest foliage skipWorldAo + half-res SSAO resize
  const foliage = new THREE.Mesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshStandardMaterial({ alphaTest: 0.45 }),
  );
  let aoSize = null;
  const aoBudget = applyHalfResWorldAoBudget({
    width: 1280,
    height: 720,
    dpr: 1,
    aoPass: { setSize(w, h) { aoSize = [w, h]; } },
    foliageObjects: [foliage],
  });
  assert(
    aoSize && aoSize[0] === 640 && aoSize[1] === 360 && foliage.userData.skipWorldAo === true && aoBudget.skippedFoliageCount === 1,
    "THREE half-res world AO foliage skip failed",
  );

  // 5. Real THREE.MeshBasicMaterial analytic wall-SDF soft smoke patch
  const smoke = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false });
  patchSoftSmokeWallSdf(smoke, {
    boxes: [
      { center: [0, 1.5, -4], halfExtents: [6, 1.5, 0.3] },
      { center: [4, 1.0, 0], halfExtents: [0.3, 1.0, 4] },
    ],
  });
  const smokeStub = {
    vertexShader: "#include <common>\nvoid main(){ #include <project_vertex> }",
    fragmentShader: "#include <common>\nvoid main(){ #include <alphamap_fragment> }",
  };
  smoke.onBeforeCompile(smokeStub, null);
  assert(
    smokeStub.vertexShader.includes("vGameBSmokeWorldPos") &&
      smokeStub.fragmentShader.includes("gameBSdBox3") &&
      smoke.customProgramCacheKey().includes("game_b_wall_sdf_smoke_v1_2"),
    "THREE analytic wall-SDF smoke integration failed",
  );

  // 6. Real THREE.WebGLRenderTarget composer MSAA budget & THREE.MeshDepthMaterial prepass
  const rt1 = new THREE.WebGLRenderTarget(1280, 720, { samples: 4 });
  const rt2 = new THREE.WebGLRenderTarget(1280, 720, { samples: 4 });
  const cBudget = applyComposerPostProcessBudget({ renderTarget1: rt1, renderTarget2: rt2 }, { primarySamples: 4 });
  const prepassMat = createDepthPrepassOverrideMaterial(THREE);
  assert(
    cBudget.eliminatedPingPongMsaa &&
      rt1.samples === 4 &&
      rt2.samples === 0 &&
      prepassMat instanceof THREE.MeshDepthMaterial &&
      prepassMat.colorWrite === false &&
      prepassMat.depthWrite === true,
    "THREE composer post-process budget / MeshDepthMaterial integration failed",
  );

  // 7. Real THREE.ShaderMaterial 5-tap equirect debanding + Rayleigh blend
  const skyEquirect = new THREE.ShaderMaterial({
    fragmentShader: "void main(){ gl_FragColor = vec4(0.25, 0.45, 0.82, 1.0); #include <dithering_fragment> }",
  });
  const eqRes = patchSkyEquirectDebanding(skyEquirect, { rayleighBlend: 0.24 });
  assert(
    eqRes.patched &&
      skyEquirect.fragmentShader.includes("sampleEquirectDeband5Tap") &&
      skyEquirect.fragmentShader.includes("blendAnalyticRayleighSky") &&
      skyEquirect.fragmentShader.includes("applySkyAntiBandingDither"),
    "THREE.ShaderMaterial 5-tap equirect debanding failed",
  );

  // 8. Bloom threshold >=2.5 emissive-only audit & soft shoulder rolloff
  const bloomStub = { threshold: 1.18, strength: 0.9 };
  const bloomRes = auditBloomAndHighlightRolloff(bloomStub, { apply: true });
  assert(
    bloomRes.ok &&
      bloomRes.adjusted &&
      bloomStub.threshold === 2.55 &&
      bloomStub.strength === 0.65 &&
      bloomRes.shoulderGlsl.includes("applySoftShoulderRolloff"),
    "THREE bloom threshold/strength guard failed",
  );

  // 9. Real THREE.Matrix4 mirrored tangent handedness & static material batching audit (Star-Rush R510)
  const mMir = new THREE.Matrix4().makeScale(-1, 1, 1);
  const mRot = new THREE.Matrix4().makeRotationY(Math.PI / 3);
  const hMir = computeTransformedTangentHandedness(mMir.elements, 1);
  const hRot = computeTransformedTangentHandedness(mRot.elements, 1);
  assert(hMir.mirrored && hMir.handednessW === -1 && !hRot.mirrored && hRot.handednessW === 1, "THREE.Matrix4 tangent handedness failed");

  // 10. Real THREE.ShaderMaterial 9-tap oblique sky debanding & THREE.PointLight shadowless off-lane VFX budget
  const sky9 = new THREE.ShaderMaterial({
    fragmentShader: "void main(){ gl_FragColor = vec4(0.25, 0.45, 0.82, 1.0); #include <dithering_fragment> }",
  });
  const eq9 = patchSkyEquirectDebanding(sky9, { taps: 9, rayleighBlend: 0.24 });
  const pt1 = new THREE.PointLight(0xffb84d, 1.8, 14);
  pt1.castShadow = false;
  const vfxThree = auditOffLaneAmbientVfxBudget({
    placements: [{ z: 12.2 }, { z: -12.2 }],
    mistMaxOpacity: 0.2,
    accentLights: [pt1],
    extraDrawCalls: 1,
  });
  assert(eq9.patched && eq9.taps === 9 && sky9.fragmentShader.includes("sampleEquirectDeband9Tap") && vfxThree.ok, "THREE 9-tap sky or off-lane VFX budget failed");

  // 11. Real THREE.ShaderMaterial pure-GPU fwidth() analytical skill trail (MOBA-Like R532 S1-P4C)
  const realTrail = createAnalyticalSkillTrailMaterial(THREE, { coreColor: 0xfff0b8, rimColor: 0x180922 });
  assert(
    realTrail instanceof THREE.ShaderMaterial &&
      realTrail.transparent === true &&
      realTrail.depthWrite === false &&
      realTrail.fragmentShader.includes("fwidth(") &&
      realTrail.uniforms.uCoreColor.value instanceof THREE.Color,
    "THREE pure-GPU fwidth skill trail integration failed",
  );

  // 12. Real THREE.DirectionalLight forward-biased texel-snapped shadow frustum (SRR R516 + MOBA R538)
  const realDirLight = new THREE.DirectionalLight(0xfff4e0, 2.6);
  const realSrr = configureTexelSnappedShadowFrustum(realDirLight, {
    halfWidth: 56, halfHeight: 46, mapSize: 2048, forwardBias: 34, baselineHalfWidth: 82, baselineHalfHeight: 68,
  });
  const realSnap = updateTexelSnappedShadowTarget(realDirLight, {
    focusX: 18.77, focusY: 0, focusZ: -91.33, forwardX: 0, forwardZ: -1, forwardBias: 34, texelSizeWorld: realSrr.texelSizeWorld, snapToTexel: true,
  });
  const realMoba = configureTexelSnappedShadowFrustum(new THREE.DirectionalLight(0xffffff, 2.0), {
    halfWidth: 22, halfHeight: 18, mapSize: 2048, forwardBias: 0, baselineHalfWidth: 32, baselineHalfHeight: 26,
  });
  const realCoarseFail = configureTexelSnappedShadowFrustum(new THREE.DirectionalLight(0xffffff, 2.0), {
    halfWidth: 120, halfHeight: 120, mapSize: 2048,
  });
  assert(
    realSrr.ok && realSrr.densityGain === 2.16 && realDirLight.shadow.mapSize.width === 2048 &&
      realDirLight.shadow.camera.left === -56 && realSnap.ok && realSnap.subTexelGridError < 1e-4 &&
      realMoba.ok && realMoba.densityGain === 2.1 && !realCoarseFail.ok,
    "THREE.DirectionalLight texel-snapped shadow frustum integration failed",
  );

  // 13. Real THREE.MeshStandardMaterial 0-DC Fresnel silhouette rim (against real ShaderLib.standard post-skinning/instancing) + phase-desync locomotion
  const realOpMat = new THREE.MeshStandardMaterial({ color: 0x3a424d, roughness: 0.72, metalness: 0.14 });
  const realRim = patchSilhouetteFresnelRim(realOpMat, { rimColor: [0.76, 0.86, 1.0], intensity: 0.42, rimPower: 3.0, yMin: -0.25, yMax: 0.55, cacheTag: "fps_3p" });
  const realRimStub = {
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  realOpMat.onBeforeCompile(realRimStub, null);
  const rimAssignIdx = realRimStub.vertexShader.indexOf("inverseTransformDirection(transformedNormal, viewMatrix)");
  const skinNormIdx = realRimStub.vertexShader.indexOf("#include <skinnormal_vertex>");
  const defaultNormIdx = realRimStub.vertexShader.indexOf("#include <defaultnormal_vertex>");
  const realLoco1 = computePhaseDesyncedLocomotion("op_1", new THREE.Vector3(0, 0, -5), new THREE.Vector3(0, 0, -1), { timeSec: 0.5 });
  const realLoco2 = computePhaseDesyncedLocomotion("op_2", new THREE.Vector3(0, 0, -5), new THREE.Vector3(0, 0, -1), { timeSec: 0.5 });
  assert(
    realRim.ok && realRim.patched &&
      skinNormIdx > 0 && defaultNormIdx > skinNormIdx && rimAssignIdx > defaultNormIdx &&
      realRimStub.fragmentShader.includes("GAME_B_SILHOUETTE_FRESNEL_RIM") &&
      realOpMat.customProgramCacheKey().includes("game_b_silhouette_rim_v1_fps_3p") &&
      realLoco1.ok && realLoco2.ok && realLoco1.phaseOffsetRad !== realLoco2.phaseOffsetRad,
    "THREE.MeshStandardMaterial 0-DC Fresnel silhouette rim integration failed",
  );

  // 14. Real THREE.MeshStandardMaterial 0-DC 1P muzzle-flash warm bounce (FPS-LIke R537)
  const rx24Mat = new THREE.MeshStandardMaterial({ color: 0x22262b, roughness: 0.45, metalness: 0.65 });
  const tritiumMat = new THREE.MeshStandardMaterial({ color: 0x1b1e22, emissive: 0x00ff66, emissiveIntensity: 0.8 });
  const bounceFire = applyZeroDcMuzzleFlashBounce([rx24Mat, tritiumMat], 1.0);
  const fireHex = rx24Mat.emissive.getHex();
  const fireInt = rx24Mat.emissiveIntensity;
  const bounceRest = applyZeroDcMuzzleFlashBounce([rx24Mat, tritiumMat], 0.0);
  assert(
    bounceFire.ok && bounceFire.updatedCount === 2 && fireHex === 0xff9a3c && Math.abs(fireInt - 0.42) < 1e-4 &&
      bounceRest.ok && rx24Mat.emissive.getHex() === 0x000000 && rx24Mat.emissiveIntensity === 0 &&
      tritiumMat.emissive.getHex() === 0x00ff66 && Math.abs(tritiumMat.emissiveIntensity - 0.8) < 1e-4,
    "THREE.MeshStandardMaterial 0-DC muzzle-flash bounce integration failed",
  );

  // 15. Real THREE.MeshPhysicalMaterial 0-DC clearcoat iridescence (Star-Rush-Reborn R520)
  const carPaint = new THREE.MeshPhysicalMaterial({ color: 0xc4202b, roughness: 0.18, metalness: 0.6 });
  const paintRes = configurePhysicalClearcoatIridescence(carPaint, { iridescence: 0.24 });
  const stdReject = configurePhysicalClearcoatIridescence(rx24Mat, { iridescence: 0.24 });
  assert(
    paintRes.ok && carPaint.clearcoat === 1.0 && carPaint.clearcoatRoughness === 0.08 &&
      carPaint.iridescence === 0.24 && carPaint.iridescenceIOR === 1.3 &&
      !stdReject.ok && stdReject.issues.includes("requires_mesh_physical_material"),
    "THREE.MeshPhysicalMaterial 0-DC clearcoat iridescence integration failed",
  );

  // 16. Real THREE.MeshStandardMaterial chained SkinnedMesh vertexColors + Fresnel rim + 0-DC ember dissolve
  const heroMat = new THREE.MeshStandardMaterial({ color: 0x3a4a5e, roughness: 0.55, metalness: 0.16, vertexColors: true });
  const heroRim = patchSilhouetteFresnelRim(heroMat, { cacheTag: "hero_chain" });
  const heroDissolve = patchZeroDcEmberDissolve(heroMat, { initialProgress: 0.32, cacheTag: "hero_chain" });
  const heroShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  heroMat.onBeforeCompile(heroShader);
  heroDissolve.setProgress(0.48);
  const dissolveToneIdx = heroShader.fragmentShader.indexOf("#include <tonemapping_fragment>");
  const dissolveDiscardIdx = heroShader.fragmentShader.indexOf("if (gbDissolveN < uAaaDissolve) discard;");
  assert(
    heroRim.ok && heroDissolve.ok && heroDissolve.extraDrawCalls === 0 &&
      heroShader.uniforms.uAaaDissolve.value === 0.48 &&
      heroShader.vertexShader.includes("vAaaDissolvePos = position;") &&
      heroShader.vertexShader.includes("inverseTransformDirection(transformedNormal, viewMatrix)") &&
      dissolveDiscardIdx > 0 && dissolveToneIdx > dissolveDiscardIdx &&
      heroShader.fragmentShader.includes("GAME_B_SILHOUETTE_FRESNEL_RIM") &&
      heroMat.customProgramCacheKey().includes("game_b_silhouette_rim_v1_hero_chain") &&
      heroMat.customProgramCacheKey().includes("game_b_ember_dissolve_v1_hero_chain"),
    "THREE.MeshStandardMaterial chained rim + 0-DC ember dissolve integration failed",
  );

  // 17. Real THREE.InstancedMesh + ShaderMaterial ground contact AO pool (FPS-LIke R543)
  const realAoPool = createInstancedGroundContactAoPool(THREE, { maxInstances: 16, maxAlpha: 0.54, maxBlueToRedRatio: 1.15 });
  const realAoColdRejected = createInstancedGroundContactAoPool(THREE, { colorHex: 0x05070a, maxBlueToRedRatio: 1.15 });
  const realAoUpd = realAoPool.updateInstances([
    { x: 0, y: 0, z: 0, yawRad: 0, stance: "standing" },
    { x: 2, y: 0, z: -3, yawRad: Math.PI * 0.5, stance: "prone" },
  ]);
  const matOut = new THREE.Matrix4();
  const posOut = new THREE.Vector3();
  const qOut = new THREE.Quaternion();
  const sclOut = new THREE.Vector3();
  realAoPool.mesh.getMatrixAt(1, matOut);
  matOut.decompose(posOut, qOut, sclOut);
  assert(
    realAoPool.ok && realAoPool.extraDrawCalls === 1 && realAoPool.shadowBlueToRedRatio <= 1.0 &&
      !realAoColdRejected.ok && realAoColdRejected.issues.includes("cold_contact_ao_tint") &&
      realAoPool.mesh.isInstancedMesh === true && realAoPool.mesh.count === 2 &&
      realAoPool.mesh.castShadow === false && realAoPool.mesh.receiveShadow === false &&
      realAoPool.material.depthWrite === false && realAoPool.material.polygonOffsetFactor === -1 &&
      realAoPool.material.fragmentShader.includes("GAME_B_INSTANCED_CONTACT_AO_V1") &&
      realAoUpd.ok && Math.abs(posOut.x - 2.34) < 1e-3 && Math.abs(sclOut.z - 1.28) < 1e-3,
    "THREE.InstancedMesh ground contact AO pool integration failed",
  );

  // 18. Real THREE.MeshStandardMaterial 4-way chain: vertexColors + Fresnel rim + 0-DC ember dissolve + 0-DC Fresnel hit-flash
  const heroHit = patchZeroDcFresnelHitFlash(heroMat, { decayMs: 95, cacheTag: "hero_chain" });
  const heroShader4 = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  heroMat.onBeforeCompile(heroShader4);
  heroHit.trigger(0.85);
  heroHit.update(0.095);
  assert(
    heroHit.ok && heroHit.extraDrawCalls === 0 &&
      heroShader4.uniforms.uAaaHitImpulse.value === 0 &&
      heroShader4.fragmentShader.includes(FRESNEL_HIT_FLASH_MARKER) &&
      heroShader4.fragmentShader.includes(EMBER_DISSOLVE_MARKER) &&
      heroShader4.fragmentShader.includes("GAME_B_SILHOUETTE_FRESNEL_RIM") &&
      heroMat.customProgramCacheKey().includes("game_b_hit_flash_v1_hero_chain"),
    "THREE.MeshStandardMaterial 4-way chained rim + dissolve + hit-flash integration failed",
  );

  // 19. Real THREE.CylinderGeometry + ShaderMaterial volumetric Fresnel beacon (lighthouse sweep + vertical pillar)
  const realLighthouse = createVolumetricFresnelBeacon(THREE, { mode: "lighthouse_sweep", radius: 2.4, length: 38 });
  const realPillar = createVolumetricFresnelBeacon(THREE, { mode: "vertical_pillar", radius: 1.8, length: 28 });
  realLighthouse.update(1.0);
  assert(
    realLighthouse.ok && realLighthouse.extraDrawCalls === 1 &&
      realLighthouse.mesh.isMesh === true && realLighthouse.mesh.castShadow === false &&
      realLighthouse.material.blending === THREE.AdditiveBlending &&
      realLighthouse.material.side === THREE.DoubleSide &&
      realLighthouse.material.depthWrite === false &&
      Math.abs(realLighthouse.mesh.rotation.y - 0.55) < 1e-6 &&
      realPillar.ok && realPillar.material.fragmentShader.includes("GAME_B_VOLUMETRIC_FRESNEL_BEACON_V1"),
    "THREE volumetric Fresnel beacon integration failed",
  );

  // 20. Real THREE.PlaneGeometry + ShaderMaterial deterministic fwidth() tactical ring (FPS R546 + MOBA R558/R560)
  const realBeaconRing = createDeterministicTacticalRingMaterial(THREE, { mode: "beacon_perimeter", radius: 1.5 });
  const realBezelRing = createDeterministicTacticalRingMaterial(THREE, { mode: "faction_bezel", radius: 1.2 });
  realBeaconRing.setSimSeconds(2.5);
  assert(
    realBeaconRing.ok && realBeaconRing.extraDrawCalls === 1 &&
      realBeaconRing.mesh.isMesh === true && realBeaconRing.mesh.castShadow === false &&
      realBeaconRing.material.blending === THREE.AdditiveBlending &&
      realBeaconRing.material.polygonOffsetFactor === -2 &&
      realBeaconRing.material.depthWrite === false &&
      realBeaconRing.material.fragmentShader.includes("fwidth(") &&
      realBeaconRing.uniforms.uSimSeconds.value === 2.5 &&
      realBezelRing.ok && realBezelRing.material.blending === THREE.NormalBlending,
    "THREE deterministic fwidth tactical ring integration failed",
  );

  // 21. Real THREE.MeshStandardMaterial + ShaderLib.standard 0-DC terrain PBR (SRR R528)
  const realTerrainMat = new THREE.MeshStandardMaterial({ color: 0x6b7054, roughness: 0.88, metalness: 0.02 });
  const realTerrPatch = patchZeroDcTerrainAerialAndWetShore(realTerrainMat, { cacheTag: "three_std" });
  const realTerrShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  realTerrainMat.onBeforeCompile(realTerrShader, null);
  assert(
    realTerrPatch.ok && realTerrPatch.patched && realTerrPatch.extraDrawCalls === 0 &&
      realTerrainMat.customProgramCacheKey().includes("game_b_terrain_aerial_v1_three_std") &&
      realTerrShader.vertexShader.includes("GAME_B_TERRAIN_AERIAL_WET_SHORE_V1") &&
      realTerrShader.vertexShader.includes("vGbTerrainViewUp") &&
      realTerrShader.fragmentShader.includes("GAME_B_TERRAIN_AERIAL_WET_SHORE_V1") &&
      !realTerrShader.fragmentShader.includes("dFdx") &&
      realTerrShader.fragmentShader.includes("roughnessFactor = clamp(gbBiomeRough, 0.04, 1.0);") &&
      realTerrShader.fragmentShader.indexOf("outgoingLight = mix(outgoingLight, gbAerialCol, gbHaze);") <
        realTerrShader.fragmentShader.indexOf("#include <opaque_fragment>"),
    "THREE ShaderLib.standard 0-DC terrain aerial & wet-shore integration failed",
  );

  // 22. Real THREE.MeshStandardMaterial[] 0-DC unified pre-ACES aerial perspective (SRR R529)
  const villaMat = new THREE.MeshStandardMaterial({ color: 0xe6dccb, roughness: 0.78 });
  const pineMat = new THREE.MeshStandardMaterial({ color: 0x2f4b32, roughness: 0.85 });
  const realUni = patchZeroDcUnifiedPreAcesAerial([villaMat, pineMat], { seaLevel: 0.5, cacheTag: "three_uni" });
  const realUniShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  villaMat.onBeforeCompile(realUniShader, null);
  assert(
    realUni.ok && realUni.patchedCount === 2 && realUni.extraDrawCalls === 0 &&
      villaMat.customProgramCacheKey().includes("game_b_unified_aerial_v1_three_uni") &&
      pineMat.customProgramCacheKey().includes("game_b_unified_aerial_v1_three_uni") &&
      realUniShader.vertexShader.includes("vGbUniAerialWorldPos") &&
      realUniShader.fragmentShader.indexOf("outgoingLight = mix(outgoingLight, gbUniCol, gbUniHaze);") <
        realUniShader.fragmentShader.indexOf("#include <opaque_fragment>"),
    "THREE ShaderLib.standard 0-DC unified pre-ACES aerial perspective integration failed",
  );

  // 23. Real THREE.ShaderMaterial 0-pass/0-DC fused 1P combat post-FX (FPS R549)
  const realGradeMat = new THREE.ShaderMaterial({
    uniforms: { tDiffuse: { value: null } },
    vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position, 1.0); }",
    fragmentShader: "varying vec2 vUv; void main(){ gl_FragColor = vec4(0.4, 0.4, 0.4, 1.0); #include <dithering_fragment> }",
  });
  const realCfx = patchZeroDcFusedCombatPostFx(realGradeMat, { centerSafeRadius: 0.36 });
  const realCfxObs = realCfx.setCombatState({ damageFlash: 0.9, lowHp: 0.7, muzzleFlash: 0.6, observerBypass: true, simSeconds: 2.0 });
  assert(
    realCfx.ok && realCfx.patched && realCfx.extraPasses === 0 && realCfx.extraDrawCalls === 0 &&
      realGradeMat.fragmentShader.includes(FUSED_COMBAT_POSTFX_MARKER) &&
      realGradeMat.uniforms.uGbObserverBypass.value === 1.0 &&
      realGradeMat.uniforms.uGbDamageFlash.value === 0.0 &&
      realCfxObs.ok && realCfxObs.bypassed && !realCfxObs.active,
    "THREE ShaderMaterial 0-DC fused 1P combat post-FX integration failed",
  );

  // 24. Real THREE.MeshStandardMaterial 0-DC asphalt start-distance aerial + sunset micro-glint (SRR R531)
  const realAspMat = new THREE.MeshStandardMaterial({ color: 0x2a2d32, roughness: 0.72 });
  const realAsp = patchZeroDcUnifiedPreAcesAerial([realAspMat], {
    aerialStartDist: 85.0,
    microGlintStrength: 0.28,
    microGlintRange: [18.0, 95.0],
    cacheTag: "three_asphalt_v7",
  });
  const realAspShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  realAspMat.onBeforeCompile(realAspShader, null);
  assert(
    realAsp.ok && realAsp.patchedCount === 1 && realAsp.extraDrawCalls === 0 &&
      realAspMat.customProgramCacheKey().includes("game_b_unified_aerial_v1_three_asphalt_v7") &&
      realAspShader.fragmentShader.includes("uGbUniAerialStartDist") &&
      realAspShader.fragmentShader.includes("uGbUniMicroGlintStrength") &&
      realAspShader.fragmentShader.indexOf("outgoingLight += uGbUniGlintColor") <
        realAspShader.fragmentShader.indexOf("#include <opaque_fragment>"),
    "THREE ShaderLib.standard 0-DC asphalt micro-glint + start-distance aerial integration failed",
  );

  // 25-26. Real THREE.ShaderMaterial post-OutputPass 8-bit sRGB-safe NormalBlending guard (FPS R567)
  const realBeaconSrgb = createVolumetricFresnelBeacon(THREE, {
    mode: "vertical_pillar",
    intensity: 2.8,
    postTonemapSrgbSafe: true,
  });
  const realRingSrgb = createDeterministicTacticalRingMaterial(THREE, {
    mode: "sonar_pulse",
    hdrGain: 2.4,
    postTonemapSrgbSafe: true,
  });
  assert(
    realBeaconSrgb.ok && realBeaconSrgb.material.blending === THREE.NormalBlending &&
      realBeaconSrgb.uniforms.uIntensity.value === 1.0 &&
      realBeaconSrgb.uniforms.uPostTonemapSrgbSafe.value === 1.0 &&
      realRingSrgb.ok && realRingSrgb.material.blending === THREE.NormalBlending &&
      realRingSrgb.uniforms.uHdrGain.value === 1.0 &&
      realRingSrgb.uniforms.uPostTonemapSrgbSafe.value === 1.0,
    "THREE ShaderMaterial post-OutputPass sRGB-safe NormalBlending integration failed",
  );

  // 27. Real THREE.MeshPhysicalMaterial backlit wet-puddle roughness floor guard (SRR R555)
  const realWetRoad = new THREE.MeshPhysicalMaterial({
    color: 0x26292e,
    roughness: 0.05,
    clearcoat: 0.6,
    clearcoatRoughness: 0.025,
  });
  const realWetAudit = auditWetSurfaceRoughnessFloor([realWetRoad]);
  const realWetFix = auditWetSurfaceRoughnessFloor([realWetRoad], { apply: true });
  assert(
    !realWetAudit.ok && realWetAudit.violations.length === 2 &&
      realWetFix.ok && realWetFix.clampedCount === 1 && realWetFix.extraDrawCalls === 0 &&
      Math.abs(realWetRoad.roughness - 0.16) < 1e-6 &&
      Math.abs(realWetRoad.clearcoatRoughness - 0.15) < 1e-6,
    "THREE.MeshPhysicalMaterial wet-surface roughness floor integration failed",
  );

  // 28. Real THREE.MeshStandardMaterial ground normal-grain budget guard (FPS-LIke R577)
  const realCourtyardFloor = new THREE.MeshStandardMaterial({
    color: 0x7c7468,
    roughness: 0.88,
    normalScale: new THREE.Vector2(0.92, 0.92),
  });
  const realFloorNormAudit = auditGroundNormalGrainBudget([realCourtyardFloor]);
  const realFloorNormFix = auditGroundNormalGrainBudget([realCourtyardFloor], { maxNormalScale: 0.55, apply: true });
  assert(
    !realFloorNormAudit.ok && realFloorNormAudit.violations.includes("normal_scale_exceeds_grain_budget") &&
      realFloorNormFix.ok && realFloorNormFix.clampedCount === 1 && realFloorNormFix.extraDrawCalls === 0 &&
      Math.abs(realCourtyardFloor.normalScale.x - 0.55) < 1e-6 &&
      Math.abs(realCourtyardFloor.normalScale.y - 0.55) < 1e-6,
    "THREE.MeshStandardMaterial ground normal-grain budget integration failed",
  );

  // 29. Real THREE.MeshStandardMaterial ground normalScale + aoMapIntensity dual clamp (FPS-LIke R578)
  const realCourtyardAoFloor = new THREE.MeshStandardMaterial({
    color: 0x7c7468,
    roughness: 0.88,
    normalScale: new THREE.Vector2(0.92, 0.92),
    aoMapIntensity: 0.36,
  });
  const realFloorAoFix = auditGroundNormalGrainBudget([realCourtyardAoFloor], {
    maxNormalScale: 0.42,
    maxAoMapIntensity: 0.26,
    apply: true,
  });
  assert(
    realFloorAoFix.ok && realFloorAoFix.clampedCount === 1 && realFloorAoFix.extraDrawCalls === 0 &&
      Math.abs(realCourtyardAoFloor.normalScale.x - 0.42) < 1e-6 &&
      Math.abs(realCourtyardAoFloor.aoMapIntensity - 0.26) < 1e-6,
    "THREE.MeshStandardMaterial ground normalScale+aoMapIntensity integration failed",
  );

  // 30. Real THREE.MeshStandardMaterial +0 DC frame-scoped emissive surge & exception restore (MOBA-Like R596)
  const realHeroMat = new THREE.MeshStandardMaterial({
    color: 0x3a4a68,
    emissive: new THREE.Color(0x223344),
    emissiveIntensity: 0.25,
  });
  let realInsideIntensity = 0;
  let realInsideHex = 0;
  const realSurge = withScopedEmissiveSurge(
    [realHeroMat],
    { boost: 0.9, tintHex: 0xffcc66, maxIntensity: 1.4 },
    () => {
      realInsideIntensity = realHeroMat.emissiveIntensity;
      realInsideHex = realHeroMat.emissive.getHex();
      return 1;
    },
  );
  let realThrew = false;
  try {
    withScopedEmissiveSurge([realHeroMat], { boost: 1.0, tintHex: 0xffffff, maxIntensity: 1.5 }, () => {
      throw new Error("THREE_SURGE_BOOM");
    });
  } catch (e) {
    realThrew = String(e?.message || "").includes("THREE_SURGE_BOOM");
  }
  assert(
    realSurge.ok && realSurge.extraDrawCalls === 0 && realSurge.restoredCount === 1 &&
      Math.abs(realInsideIntensity - 1.15) < 1e-6 && realInsideHex === 0xffcc66 &&
      Math.abs(realHeroMat.emissiveIntensity - 0.25) < 1e-6 &&
      realHeroMat.emissive.getHex() === 0x223344 &&
      realThrew,
    "THREE.MeshStandardMaterial withScopedEmissiveSurge integration failed",
  );

  // 31. Real THREE.Raycaster pixel-to-mesh hit stack separating overlay vs opaque wall (FPS-LIke R582)
  const rayScene = new THREE.Scene();
  const rayCam = new THREE.PerspectiveCamera(60, 1280 / 720, 0.1, 100);
  rayCam.position.set(0, 1.6, 5);
  rayCam.lookAt(0, 1.6, 0);
  const overlayMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(4, 4),
    new THREE.MeshStandardMaterial({ color: 0x8a8275, transparent: true, opacity: 0.28 }),
  );
  overlayMesh.name = "WallGrimeOverlay";
  overlayMesh.position.set(0, 1.6, 0.2);
  const opaqueWallMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(4, 4),
    new THREE.MeshStandardMaterial({ color: 0x091f32, emissive: new THREE.Color(0x16120c), vertexColors: true }),
  );
  opaqueWallMesh.name = "OpaqueDividerWall";
  opaqueWallMesh.position.set(0, 1.6, 0);
  rayScene.add(overlayMesh, opaqueWallMesh);
  const realRayRes = inspectScreenPixelWithRaycaster(THREE, rayCam, rayScene, {
    pixelX: 640,
    pixelY: 360,
    viewportWidth: 1280,
    viewportHeight: 720,
  });
  assert(
    realRayRes.ok && realRayRes.hitCount === 2 &&
      realRayRes.hits[0].meshName === "WallGrimeOverlay" && realRayRes.hits[0].transparent === true &&
      realRayRes.firstOpaqueHit?.meshName === "OpaqueDividerWall" &&
      realRayRes.firstOpaqueHit?.colorHex === 0x091f32 &&
      realRayRes.firstOpaqueHit?.emissiveHex === 0x16120c &&
      realRayRes.firstOpaqueHit?.vertexColors === true,
    "THREE.Raycaster inspectScreenPixelWithRaycaster integration failed",
  );

  // 33. Real THREE.DataTexture + THREE.MeshStandardMaterial auditPbrSurfaceBindings integration
  const pbrGroup = new THREE.Group();
  const hiTex = new THREE.DataTexture(new Uint8Array(256 * 256 * 4), 256, 256);
  hiTex.name = "courtyard_concrete_albedo";
  const hiNorm = new THREE.DataTexture(new Uint8Array(256 * 256 * 4), 256, 256);
  hiNorm.name = "courtyard_concrete_normal";
  const loTex = new THREE.DataTexture(new Uint8Array(128 * 128 * 4), 128, 128);
  loTex.name = "wallAtlas";
  const realGoodMesh = new THREE.Mesh(
    new THREE.BoxGeometry(1, 1, 1),
    new THREE.MeshStandardMaterial({ name: "PbrConcrete", map: hiTex, normalMap: hiNorm }),
  );
  realGoodMesh.name = "Wall_PbrBound";
  const realLegacyMesh = new THREE.Mesh(
    new THREE.BoxGeometry(1, 1, 1),
    new THREE.MeshStandardMaterial({ name: "LegacyWall", map: loTex }),
  );
  realLegacyMesh.name = "Wall_LegacyFallback";
  pbrGroup.add(realGoodMesh, realLegacyMesh);
  const realPbrAudit = auditPbrSurfaceBindings(pbrGroup, { minAlbedoPx: 256, requireNormalMap: true });
  assert(
    !realPbrAudit.ok &&
      realPbrAudit.auditedMeshes === 2 &&
      realPbrAudit.boundPbrCount === 1 &&
      realPbrAudit.unboundCount === 1 &&
      realPbrAudit.findings[0].meshName === "Wall_LegacyFallback" &&
      realPbrAudit.findings[0].reasons.includes("forbidden_legacy_map_name") &&
      realPbrAudit.findings[0].reasons.includes("albedo_below_min_px") &&
      realPbrAudit.findings[0].reasons.includes("missing_normal_map"),
    "THREE.MeshStandardMaterial auditPbrSurfaceBindings integration failed",
  );

  // 34. Real THREE.ShaderMaterial post-grade hue-preserving sky peak soft rolloff (Star-Rush-Reborn R576)
  const realSkyPeakMat = new THREE.ShaderMaterial({
    fragmentShader: "void main(){\n  gl_FragColor = vec4(1.15, 0.92, 0.69, 1.0);\n  #include <dithering_fragment>\n}",
  });
  const realSkyPeakRes = patchSkyEquirectDebanding(realSkyPeakMat, {
    taps: 9,
    peakRolloff: { enabled: true, shoulder: 0.68, slope: 0.95, linearCap: 0.90 },
  });
  const realRolloffIdx = realSkyPeakMat.fragmentShader.indexOf("applyHuePreservingPeakRolloff(gl_FragColor.rgb");
  const realDitherIdx = realSkyPeakMat.fragmentShader.indexOf("applySkyAntiBandingDither(gl_FragColor.rgb");
  assert(
    realSkyPeakRes.patched && realSkyPeakRes.peakRolloffApplied === true &&
      realSkyPeakRes.peakRolloffParams?.linearCap === 0.90 &&
      realRolloffIdx > 0 && realDitherIdx > realRolloffIdx,
    "THREE.ShaderMaterial patchSkyEquirectDebanding peakRolloff integration failed",
  );

  // 35. Real THREE.Mesh + THREE.Vector3 auditSunlitOutwardSkylinePlacement integration (FPS-LIke R587)
  const gableN = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.2, 0.5), new THREE.MeshStandardMaterial());
  gableN.name = "Arch_MediterraneanBellGable";
  gableN.position.set(-4, 4.2, -10.5);
  gableN.castShadow = true;
  gableN.userData = { pbrRole: "courtyard_plaster", height: 2.2 };
  const gableBadS = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.2, 0.5), new THREE.MeshStandardMaterial());
  gableBadS.name = "Arch_BacklitIntruder";
  gableBadS.position.set(4, 4.2, 10.5);
  gableBadS.castShadow = true;
  gableBadS.userData = { pbrRole: "courtyard_plaster", height: 2.2 };
  const realSkyOk = auditSunlitOutwardSkylinePlacement([gableN], {
    sunDirection: new THREE.Vector3(14, 22, 10),
    playBounds: { minX: -10, maxX: 10, minZ: -9, maxZ: 9 },
    minParapetY: 4.0,
    allowedPbrRoles: ["courtyard_plaster", "terracotta_roof"],
  });
  const realSkyFail = auditSunlitOutwardSkylinePlacement([gableN, gableBadS], {
    sunDirection: new THREE.Vector3(14, 22, 10),
    playBounds: { minX: -10, maxX: 10, minZ: -9, maxZ: 9 },
    minParapetY: 4.0,
    allowedPbrRoles: ["courtyard_plaster", "terracotta_roof"],
  });
  assert(
    realSkyOk.ok && realSkyOk.outwardSafeCount === 1 && realSkyOk.extraDrawCalls === 0 &&
      !realSkyFail.ok && realSkyFail.findings.length === 1 &&
      realSkyFail.findings[0].name === "Arch_BacklitIntruder" &&
      realSkyFail.findings[0].reasons.includes("shadow_intrudes_play_bounds"),
    "THREE.Mesh auditSunlitOutwardSkylinePlacement integration failed",
  );

  // 36. Real THREE.MeshStandardMaterial luminance-preserving tint calibration (FPS-LIke R596->R598)
  const realShutterMat = new THREE.MeshStandardMaterial({ color: 0xa09e8e, roughness: 0.72, metalness: 0.22 });
  const realTintAudit = calibrateLuminancePreservingMaterialTint(realShutterMat, 0x6296a2, {
    minSrgbLuma: 160,
    minBaselineRatio: 0.88,
    autoLift: false,
  });
  const realTintLifted = calibrateLuminancePreservingMaterialTint(realShutterMat, 0x6296a2, {
    minSrgbLuma: 160,
    minBaselineRatio: 0.88,
    autoLift: true,
  });
  assert(
    !realTintAudit.ok && realTintAudit.issues.includes("tint_luminance_drop_risks_shadow_floor") &&
      realTintLifted.ok && realTintLifted.lifted && realTintLifted.extraDrawCalls === 0 &&
      realTintLifted.appliedLuma >= 160 &&
      realShutterMat.color.getHex() === realTintLifted.appliedHex,
    "THREE.MeshStandardMaterial calibrateLuminancePreservingMaterialTint integration failed",
  );

  // 37. Real THREE.MeshStandardMaterial per-instance material isolation with shared DataTexture (MOBA-Like R638)
  const sharedAlbedoTex = new THREE.DataTexture(new Uint8Array([200, 190, 180, 255]), 1, 1);
  const sharedMat = new THREE.MeshStandardMaterial({
    color: 0xc0c0c0,
    map: sharedAlbedoTex,
    emissive: new THREE.Color(0x334455),
    emissiveIntensity: 0.15,
  });
  const sharedGeo = new THREE.BoxGeometry(0.5, 1.8, 0.5);
  const heroGroupA = new THREE.Group();
  const heroMeshA = new THREE.Mesh(sharedGeo, sharedMat);
  heroGroupA.add(heroMeshA);
  const heroGroupB = new THREE.Group();
  const heroMeshB = new THREE.Mesh(sharedGeo, sharedMat);
  heroGroupB.add(heroMeshB);
  const realIsoA = isolateClonedRigMaterials(heroGroupA);
  const realIsoB = isolateClonedRigMaterials(heroGroupB, { tintHex: 0xa8c8e8, tintBlend: 0.25 });
  heroMeshA.material.emissiveIntensity = 1.8;
  assert(
    realIsoA.ok && realIsoA.isolatedCount === 1 && realIsoA.extraDrawCalls === 0 &&
      realIsoB.ok && realIsoB.isolatedCount === 1 &&
      heroMeshA.material !== heroMeshB.material &&
      heroMeshA.material.map === sharedAlbedoTex &&
      heroMeshB.material.map === sharedAlbedoTex &&
      Math.abs(heroMeshB.material.emissiveIntensity - 0.15) < 1e-6 &&
      heroMeshB.material.color.getHex() !== heroMeshA.material.color.getHex(),
    "THREE.MeshStandardMaterial isolateClonedRigMaterials integration failed",
  );

  // 38. Real THREE.InstancedMesh spatial bucket consolidation audit (Star-Rush-Reborn R606)
  const realBucketMesh = new THREE.InstancedMesh(sharedGeo, sharedMat, 4);
  realBucketMesh.castShadow = false;
  const realBucketOk = auditSpatialBucketConsolidation(
    [{ name: "Mat_StoneWall", role: "architecture", cellSizeM: 360, castShadow: realBucketMesh.castShadow }],
    { peakShotDrawCalls: 271, maxPeakDrawCalls: 280 },
  );
  const realBucketFail = auditSpatialBucketConsolidation(
    [{ name: "Mat_StoneWall", role: "architecture", cellSizeM: 160, castShadow: realBucketMesh.castShadow }],
    { peakShotDrawCalls: 325, maxPeakDrawCalls: 280 },
  );
  assert(
    realBucketOk.ok && realBucketOk.extraDrawCalls === 0 &&
      !realBucketFail.ok &&
      realBucketFail.issues.includes("OVERFRAGMENTED_NON_SHADOW_BUCKET") &&
      realBucketFail.issues.includes("PEAK_SHOT_DRAW_CALL_OVERRUN"),
    "THREE.InstancedMesh auditSpatialBucketConsolidation integration failed",
  );

  // 39. Real THREE.MeshStandardMaterial.clone() strips onBeforeCompile/customProgramCacheKey; isolateClonedRigMaterials restores both & respects meshFilter (MOBA-Like R641)
  const realCustomCompile = function (shader) {
    shader.userTag = this.userData?.rimTag ?? "default";
  };
  const realCustomCacheKey = () => "hero-rim-r641-v1";
  const rimSharedMat = new THREE.MeshStandardMaterial({ color: 0xb8b0a4, map: sharedAlbedoTex });
  rimSharedMat.onBeforeCompile = realCustomCompile;
  rimSharedMat.customProgramCacheKey = realCustomCacheKey;
  const rawStrippedClone = rimSharedMat.clone();
  assert(
    rawStrippedClone.onBeforeCompile !== realCustomCompile &&
      rawStrippedClone.customProgramCacheKey() !== "hero-rim-r641-v1",
    "Expected raw THREE.MeshStandardMaterial.clone() to drop onBeforeCompile & customProgramCacheKey",
  );
  const mixedThreeRoot = new THREE.Group();
  const realHeroMesh = new THREE.Mesh(sharedGeo, rimSharedMat);
  realHeroMesh.name = "hero-warden";
  const realMinionMesh = new THREE.Mesh(sharedGeo, rimSharedMat);
  realMinionMesh.name = "minion-caster-01";
  mixedThreeRoot.add(realHeroMesh, realMinionMesh);
  const realFilteredIso = isolateClonedRigMaterials(mixedThreeRoot, {
    meshFilter: (n) => typeof n.name === "string" && n.name.startsWith("hero-"),
  });
  assert(
    realFilteredIso.ok &&
      realFilteredIso.isolatedCount === 1 &&
      realFilteredIso.preservedShaderHookCount === 1 &&
      realFilteredIso.preservedCacheKeyCount === 1 &&
      realFilteredIso.skippedByFilterCount === 1 &&
      realHeroMesh.material !== rimSharedMat &&
      realHeroMesh.material.onBeforeCompile === realCustomCompile &&
      realHeroMesh.material.customProgramCacheKey() === "hero-rim-r641-v1" &&
      realHeroMesh.material.map === sharedAlbedoTex &&
      realMinionMesh.material === rimSharedMat,
    "THREE.MeshStandardMaterial isolateClonedRigMaterials shader-hook preservation & meshFilter failed",
  );

  // 40. Real THREE.MeshPhysicalMaterial + THREE.MeshStandardMaterial backlit clearcoat & asphalt bounce guard (Star-Rush-Reborn R610)
  const realPaintMat = new THREE.MeshPhysicalMaterial({ clearcoat: 1.0, clearcoatRoughness: 0.08 });
  const realAsphaltMat = new THREE.MeshStandardMaterial({ normalScale: new THREE.Vector2(0.62, 0.62) });
  const realR610Ok = auditBacklitClearcoatAndAsphaltBounce({
    paintMaterial: realPaintMat,
    asphaltMaterial: realAsphaltMat,
    clearcoatFresnelGain: 0.24,
    shadowRoomClamped: true,
    asphaltWarmBounceFloor: 0.58,
  });
  const realR610Fail = auditBacklitClearcoatAndAsphaltBounce({
    paintMaterial: realPaintMat,
    asphaltMaterial: realAsphaltMat,
    clearcoatFresnelGain: 0.24,
    shadowRoomClamped: true,
    asphaltWarmBounceFloor: 0.42,
  });
  assert(
    realR610Ok.ok &&
      realR610Ok.extraDrawCalls === 0 &&
      Math.abs(realR610Ok.asphaltNormalScale - 0.62) < 1e-6 &&
      !realR610Fail.ok &&
      realR610Fail.issues.includes("ASPHALT_WARM_BOUNCE_TOO_DARK"),
    "THREE.MeshPhysicalMaterial auditBacklitClearcoatAndAsphaltBounce integration failed",
  );

  // 41. Real THREE.Box3 + THREE.Vector3 + THREE.Mesh XZ AABB strip-bucket culling (Star-Rush-Reborn R614)
  const nearThreeMesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  const farThreeMesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial());
  nearThreeMesh.visible = false;
  farThreeMesh.visible = true;
  const nearBox3 = new THREE.Box3(new THREE.Vector3(-12, 0, -20), new THREE.Vector3(12, 8, 90));
  const farStripBox3 = new THREE.Box3(new THREE.Vector3(180, 0, -220), new THREE.Vector3(210, 12, 220));
  const camVec3 = new THREE.Vector3(0, 2.5, 0);
  const realStripCull = cullStripBucketsByXzAabb(
    [
      { name: "near_road_strip", aabb: nearBox3, maxDistM: 165, mesh: nearThreeMesh },
      { name: "far_coast_strip", aabb: farStripBox3, maxDistM: 165, mesh: farThreeMesh },
    ],
    camVec3,
    { applyVisibility: true },
  );
  assert(
    realStripCull.ok &&
      realStripCull.extraDrawCalls === 0 &&
      realStripCull.visibleCount === 1 &&
      realStripCull.culledCount === 1 &&
      realStripCull.sphereOverRetainedCount === 1 &&
      nearThreeMesh.visible === true &&
      farThreeMesh.visible === false &&
      Math.abs(computeExactXzAabbDistance(farStripBox3, camVec3) - 180) < 1e-6,
    "THREE.Box3 cullStripBucketsByXzAabb integration failed",
  );

  // 42. Real THREE.Group ('YXZ') + child contact-shadow disc ('ZXY') world-matrix flatness verification (MOBA-Like R646)
  const heroRoot = new THREE.Group();
  heroRoot.rotation.order = "YXZ";
  heroRoot.rotation.set(0.35, 1.12, -0.28, "YXZ");
  heroRoot.position.set(4.2, 0.42, -3.1);
  const shadowDisc = new THREE.Mesh(new THREE.CircleGeometry(0.6, 16), new THREE.MeshBasicMaterial());
  heroRoot.add(shadowDisc);
  const realInvShadow = computeInverseZxyContactShadowTransform(
    { pitchRad: 0.35, rollRad: -0.28, heroY: 0.42, groundY: 0.016 },
    { applyToObject: shadowDisc },
  );
  heroRoot.updateMatrixWorld(true);
  const discWorldPos = new THREE.Vector3();
  shadowDisc.getWorldPosition(discWorldPos);
  const discWorldNormal = new THREE.Vector3(0, 0, 1).transformDirection(shadowDisc.matrixWorld);
  assert(
    realInvShadow.ok &&
      realInvShadow.extraDrawCalls === 0 &&
      Math.abs(discWorldPos.x - 4.2) < 1e-6 &&
      Math.abs(discWorldPos.y - 0.016) < 1e-6 &&
      Math.abs(discWorldPos.z - -3.1) < 1e-6 &&
      Math.abs(discWorldNormal.x) < 1e-6 &&
      Math.abs(discWorldNormal.y - 1.0) < 1e-6 &&
      Math.abs(discWorldNormal.z) < 1e-6,
    `THREE.Group/Mesh exact ZXY inverse contact-shadow grounding failed: pos=${JSON.stringify(discWorldPos)} n=${JSON.stringify(discWorldNormal)}`,
  );

  // 43. Real THREE.MeshStandardMaterial white-base energy-conserving squad color calibration (FPS-LIke R618)
  const squadMatA = new THREE.MeshStandardMaterial({ color: 0xffffff });
  const squadMatB = new THREE.MeshStandardMaterial({ color: 0xffffff });
  const realSquadCal = calibrateEnergyConservingSquadColorPairs(
    squadMatA.color,
    [
      { slotId: "slot_a", multRgb: [0.88, 1.02, 1.16], material: squadMatA },
      { slotId: "slot_b", multRgb: [1.16, 1.00, 0.84], material: squadMatB },
    ],
    { autoNormalizeEnergyConserving: true },
  );
  assert(
    realSquadCal.ok &&
      realSquadCal.extraDrawCalls === 0 &&
      squadMatA.color.b <= 1.0 + 1e-6 &&
      squadMatB.color.r <= 1.0 + 1e-6 &&
      Math.abs(squadMatA.color.r - squadMatB.color.r) > 0.15,
    "THREE.MeshStandardMaterial calibrateEnergyConservingSquadColorPairs integration failed",
  );

  // 44. Real THREE.Object3D computeHeroAttachmentAnchors integration (levitate + crouch floor-lock, +0 DC)
  const stunSpriteObj = new THREE.Object3D();
  const slowRingObj = new THREE.Object3D();
  const realLevitateRes = computeHeroAttachmentAnchors(
    { visualHeightM: 4.25, groundY: 0, rootWorldY: 0.48 },
    { overheadObject: stunSpriteObj, groundRingObject: slowRingObj },
  );
  const levitateOverheadY = stunSpriteObj.position.y;
  const levitateRingY = slowRingObj.position.y;
  const realCrouchRes = computeHeroAttachmentAnchors(
    { visualHeightM: 3.95, groundY: 0, rootWorldY: -0.22 },
    { overheadObject: stunSpriteObj, groundRingObject: slowRingObj },
  );
  assert(
    realLevitateRes.ok &&
      realCrouchRes.ok &&
      Math.abs(levitateOverheadY - 5.25) < 1e-4 &&
      Math.abs(levitateRingY - 0.05) < 1e-4 &&
      Math.abs(stunSpriteObj.position.y - 4.47) < 1e-4 &&
      Math.abs(slowRingObj.position.y - 0.05) < 1e-4,
    "THREE.Object3D computeHeroAttachmentAnchors integration failed",
  );

  // 45. Real THREE.MeshStandardMaterial backlit coastal landmark albedo floor & auto-lift (Star-Rush-Reborn R622-R624, +0 DC)
  const toriiMat = new THREE.MeshStandardMaterial({ color: 0xc84830 });
  toriiMat.name = "SeaStack_Torii_Vermilion";
  const pavilionMat = new THREE.MeshStandardMaterial({ color: 0xe8e0d0 });
  pavilionMat.name = "SeaStack_Pavilion_Plaster";
  const darkRoofMat = new THREE.MeshStandardMaterial({ color: 0x262d38 });
  darkRoofMat.name = "SeaStack_DarkRoofTile";
  const realLandmarkOk = auditBacklitLandmarkAlbedoBudget([toriiMat, pavilionMat]);
  const realLandmarkFail = auditBacklitLandmarkAlbedoBudget([darkRoofMat], { autoLiftToFloor: false });
  const realLandmarkLift = auditBacklitLandmarkAlbedoBudget([darkRoofMat], { autoLiftToFloor: true });
  assert(
    realLandmarkOk.ok &&
      realLandmarkOk.extraDrawCalls === 0 &&
      !realLandmarkFail.ok &&
      realLandmarkFail.darkMaterials.length === 1 &&
      realLandmarkLift.ok &&
      realLandmarkLift.liftedCount === 1 &&
      srgbRec709Luma(darkRoofMat.color.getHex()) / 255 >= 0.24 - 1e-4,
    "THREE.MeshStandardMaterial auditBacklitLandmarkAlbedoBudget integration failed",
  );

  // 46. R739 real THREE.MeshStandardMaterial per-faction uniform rim with shared shader cacheKey & shared-material collision guard (FPS-LIke R631, +0 DC)
  const opTplMat = new THREE.MeshStandardMaterial({ color: 0x6b7480 });
  const opEnemyClone = opTplMat.clone();
  const realFriendlyRim = patchSilhouetteFresnelRim(opTplMat, { rimColor: [0.22, 0.88, 0.96], cacheTag: "op_faction", useUniformRimColor: true });
  const realEnemyRim = patchSilhouetteFresnelRim(opEnemyClone, { rimColor: [0.98, 0.42, 0.22], cacheTag: "op_faction", useUniformRimColor: true });
  const unclonedBaked = new THREE.MeshStandardMaterial({ color: 0x6b7480 });
  patchSilhouetteFresnelRim(unclonedBaked, { rimColor: [0.22, 0.88, 0.96], cacheTag: "op_baked" });
  const unclonedCollision = patchSilhouetteFresnelRim(unclonedBaked, { rimColor: [0.98, 0.42, 0.22], cacheTag: "op_baked" });
  assert(
    realFriendlyRim.ok &&
      realEnemyRim.ok &&
      opTplMat.customProgramCacheKey() === opEnemyClone.customProgramCacheKey() &&
      realFriendlyRim.rimUniform.value.x < 0.3 &&
      realEnemyRim.rimUniform.value.x > 0.9 &&
      !unclonedCollision.ok &&
      unclonedCollision.issues.includes("shared_material_rim_color_collision"),
    "THREE.MeshStandardMaterial per-faction uniform rim integration failed",
  );

  // 47. R742 real THREE.MeshStandardMaterial cloneUniformRimMaterial zero-needsUpdate per-faction uniform binding (FPS-LIke R633)
  const r742Tpl = new THREE.MeshStandardMaterial({ color: 0x6b7480 });
  patchSilhouetteFresnelRim(r742Tpl, { rimColor: [0.22, 0.88, 0.96], cacheTag: "r742_three_tpl", useUniformRimColor: true });
  r742Tpl.needsUpdate = false;
  const r742Clone = cloneUniformRimMaterial(r742Tpl, [0.98, 0.42, 0.22]);
  const r742ShaderTpl = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  const r742ShaderCln = { uniforms: {}, vertexShader: "#include <common>\n#include <defaultnormal_vertex>\nvoid main(){}", fragmentShader: "#include <common>\nvoid main(){#include <dithering_fragment>}" };
  r742Tpl.onBeforeCompile.call(r742Tpl, r742ShaderTpl, null);
  r742Clone.material.onBeforeCompile.call(r742Clone.material, r742ShaderCln, null);
  assert(
    r742Clone.ok &&
      r742Clone.needsUpdateTriggered === false &&
      r742Clone.material.version === 0 &&
      r742Clone.material.customProgramCacheKey() === r742Tpl.customProgramCacheKey() &&
      r742ShaderTpl.uniforms.uGameBRimColor !== r742ShaderCln.uniforms.uGameBRimColor &&
      r742ShaderTpl.uniforms.uGameBRimColor.value.x < 0.3 &&
      r742ShaderCln.uniforms.uGameBRimColor.value.x > 0.9,
    "THREE.MeshStandardMaterial cloneUniformRimMaterial zero-needsUpdate integration failed",
  );

  // 48. R748 real THREE.DirectionalLight resolveSoftwareGlSafeRenderProfile (FPS-LIke R635: SwiftShader 512 BasicShadowMap vs RTX 5070 2048 PCF)
  const r748HwLight = new THREE.DirectionalLight(0xffffff, 2.0);
  const r748SwLight = new THREE.DirectionalLight(0xffffff, 2.0);
  const r748HwRes = resolveSoftwareGlSafeRenderProfile({
    rendererString: "ANGLE (NVIDIA, NVIDIA GeForce RTX 5070 Direct3D11)",
    hwShadowMapSize: 2048,
    directionalLight: r748HwLight,
  });
  const r748SwRes = resolveSoftwareGlSafeRenderProfile({
    rendererString: "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device))",
    hwShadowMapSize: 2048,
    directionalLight: r748SwLight,
  });
  assert(
    r748HwRes.ok &&
      r748HwLight.shadow.mapSize.width === 2048 &&
      THREE[r748HwRes.shadowMapType] === THREE.PCFSoftShadowMap &&
      r748SwRes.ok &&
      r748SwLight.shadow.mapSize.width === 512 &&
      THREE[r748SwRes.shadowMapType] === THREE.BasicShadowMap &&
      r748SwRes.enablePostComposer === false,
    "THREE.DirectionalLight resolveSoftwareGlSafeRenderProfile integration failed",
  );

  // 49. R753 real THREE.DirectionalLight swDisableShadowMap + pixelRatio<=0.5 + skipLateCompileAsync (FPS-LIke R637)
  const r753HwSun = new THREE.DirectionalLight(0xffffff, 2.0);
  r753HwSun.castShadow = true;
  const r753SwSun = new THREE.DirectionalLight(0xffffff, 2.0);
  r753SwSun.castShadow = true;
  const r753HwThree = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: false,
    hwPixelRatio: 1.0,
    swDisableShadowMap: true,
    directionalLight: r753HwSun,
  });
  const r753SwThree = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: true,
    hwPixelRatio: 1.0,
    swDisableShadowMap: true,
    directionalLight: r753SwSun,
  });
  assert(
    r753HwThree.ok &&
      r753HwSun.castShadow === true &&
      r753HwThree.pixelRatio === 1.0 &&
      r753HwThree.skipLateCompileAsync === false &&
      r753SwThree.ok &&
      r753SwSun.castShadow === false &&
      r753SwThree.pixelRatio === 0.5 &&
      r753SwThree.skipLateCompileAsync === true,
    "THREE.DirectionalLight R753 swDisableShadowMap & pixelRatio integration failed",
  );

  // 50. Real THREE.MeshStandardMaterial + ShaderLib.standard R754 golden-hour shoreline feather, warm wet-sand shelf & backlit shallow SSS (Star-Rush-Reborn R640, +0 DC)
  const r754ThreeMat = new THREE.MeshStandardMaterial({ color: 0x7a7662, roughness: 0.86, metalness: 0.02 });
  const r754ThreePatch = patchZeroDcTerrainAerialAndWetShore(r754ThreeMat, {
    shoreAlphaFeather: [0.003, 0.064],
    wetSandTint: [0.76, 0.62, 0.44],
    shallowSssColor: [0.24, 0.72, 0.66],
    cacheTag: "r754_shore_sss",
  });
  const r754ThreeShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  r754ThreeMat.onBeforeCompile(r754ThreeShader, null);
  assert(
    r754ThreePatch.ok &&
      r754ThreePatch.patched &&
      r754ThreePatch.extraDrawCalls === 0 &&
      r754ThreePatch.setTime(1.75) === true &&
      r754ThreePatch.uniforms.uGbShoreTime.value === 1.75 &&
      r754ThreeMat.customProgramCacheKey().includes("game_b_terrain_aerial_v1_r754_shore_sss") &&
      r754ThreeShader.fragmentShader.includes("uGbWetSandTint") &&
      r754ThreeShader.fragmentShader.includes("uGbShallowSssColor") &&
      r754ThreeShader.fragmentShader.includes("gbShoreFeather") &&
      r754ThreeShader.fragmentShader.indexOf("outgoingLight += mix(uGbShallowSssColor, uGbMieColor, 0.35) * gbShallowSss;") <
        r754ThreeShader.fragmentShader.indexOf("#include <opaque_fragment>"),
    "THREE ShaderLib.standard R754 shoreline SSS & warm wet-sand integration failed",
  );

  // 51. Real THREE.DirectionalLight R756 softwareGl skinned-GLB bypass guard (FPS-LIke R638, HW path 100% untouched)
  const r756HwSun = new THREE.DirectionalLight(0xffe0b0, 4.2);
  r756HwSun.castShadow = true;
  const r756SwSun = new THREE.DirectionalLight(0xffe0b0, 4.2);
  r756SwSun.castShadow = true;
  const r756HwThree = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: false,
    directionalLight: r756HwSun,
  });
  const r756SwThree = resolveSoftwareGlSafeRenderProfile({
    isSoftwareGl: true,
    swDisableShadowMap: true,
    directionalLight: r756SwSun,
    currentConfig: { skinnedGlbTris: 210000 },
  });
  assert(
    r756HwThree.ok &&
      r756HwThree.skipHighPolySkinnedGlbUpgrade === false &&
      r756HwSun.castShadow === true &&
      !r756SwThree.ok &&
      r756SwThree.skipHighPolySkinnedGlbUpgrade === true &&
      r756SwThree.warnings.includes("software_gl_skinned_glb_swapchain_risk") &&
      r756SwSun.castShadow === false,
    "THREE.DirectionalLight R756 skinned-GLB softwareGl guard integration failed",
  );

  // 52. Real THREE.MeshStandardMaterial + THREE.Color R758 cloneUniformRimMaterial prototype rehydration (MOBA-Like R676, +0 DC)
  const r758ThreeTpl = new THREE.MeshStandardMaterial({ color: 0x556070, roughness: 0.72, metalness: 0.14 });
  patchSilhouetteFresnelRim(r758ThreeTpl, { useUniformRimColor: true, rimColor: [1.0, 0.9, 0.6], rimIntensity: 1.4 });
  r758ThreeTpl.userData.rawColorCheck = new THREE.Color(0xffe69c);
  const r758RawClone = r758ThreeTpl.clone();
  const r758ThreePlayer = cloneUniformRimMaterial(r758ThreeTpl, 0xffe69c, {
    rimStrength: 2.05,
    ColorCtor: THREE.Color,
  });
  const r758ThreeAlly = cloneUniformRimMaterial(r758ThreeTpl, new THREE.Color(0x5ec6e8), {
    rimStrength: 1.28,
  });
  assert(
    !(r758RawClone.userData.rawColorCheck instanceof THREE.Color) &&
      r758ThreePlayer.ok &&
      r758ThreePlayer.rehydratedColorPrototype === true &&
      r758ThreePlayer.rimUniform.value instanceof THREE.Color &&
      r758ThreePlayer.rimStrengthUniform?.value === 2.05 &&
      r758ThreePlayer.needsUpdateTriggered === false &&
      r758ThreePlayer.material.customProgramCacheKey() === r758ThreeTpl.customProgramCacheKey() &&
      r758ThreeAlly.ok &&
      r758ThreeAlly.rehydratedColorPrototype === true &&
      r758ThreeAlly.rimUniform.value instanceof THREE.Color &&
      r758ThreeAlly.rimUniform.value !== r758ThreePlayer.rimUniform.value &&
      r758ThreeAlly.material.customProgramCacheKey() === r758ThreeTpl.customProgramCacheKey(),
    "THREE.MeshStandardMaterial R758 cloneUniformRimMaterial Color prototype rehydration failed",
  );

  // 53. R761 real THREE.InstancedMesh over-coarse splitThresholdTris frustum-culling guard (Star-Rush-Reborn R642/R643)
  const r761ShadowMesh = new THREE.InstancedMesh(sharedGeo, sharedMat, 8);
  r761ShadowMesh.castShadow = true;
  const r761NonShadowMesh = new THREE.InstancedMesh(sharedGeo, sharedMat, 8);
  r761NonShadowMesh.castShadow = false;
  const r761ThreeOk = auditSpatialBucketConsolidation(
    [
      { name: "Coast_Arch", role: "arch", cellSizeM: 220, castShadow: r761ShadowMesh.castShadow, splitThresholdTris: 20000 },
      { name: "Coast_Wall", role: "architecture", cellSizeM: 260, castShadow: r761NonShadowMesh.castShadow, splitThresholdTris: 45000 },
    ],
    { peakShotDrawCalls: 262, maxPeakDrawCalls: 280 },
  );
  const r761ThreeFail = auditSpatialBucketConsolidation(
    [
      { name: "Coast_Arch", role: "arch", cellSizeM: 220, castShadow: r761ShadowMesh.castShadow, splitThresholdTris: 28000 },
      { name: "Coast_Wall", role: "architecture", cellSizeM: 260, castShadow: r761NonShadowMesh.castShadow, splitThresholdTris: 65000 },
    ],
    { peakShotDrawCalls: 295, maxPeakDrawCalls: 280 },
  );
  assert(
    r761ThreeOk.ok &&
      r761ThreeOk.overCoarseSplitBuckets.length === 0 &&
      !r761ThreeFail.ok &&
      r761ThreeFail.overCoarseSplitBuckets.length === 2 &&
      r761ThreeFail.issues.includes("OVERCOARSE_SPLIT_THRESHOLD_FRUSTUM_LOSS"),
    "THREE.InstancedMesh R761 over-coarse splitThresholdTris integration failed",
  );

  // 54. R764 real THREE.MeshStandardMaterial auditProceduralFabricAtlasGuard periodic grate & normalScale/envMapIntensity clamp (FPS-LIke R641, +0 DC)
  const r764BadThreeMat = new THREE.MeshStandardMaterial({
    name: "Operator_Shemagh_Collar",
    normalScale: new THREE.Vector2(1.85, 1.85),
    envMapIntensity: 0.62,
  });
  r764BadThreeMat.userData.patternExpr = "sin(lx*1.4)*sin(ly*1.4)";
  const r764ThreeFail = auditProceduralFabricAtlasGuard([r764BadThreeMat]);
  const r764ClampThreeMat = new THREE.MeshStandardMaterial({
    name: "Operator_Carrier_Cordura",
    normalScale: new THREE.Vector2(1.85, 1.85),
    envMapIntensity: 0.62,
  });
  r764ClampThreeMat.userData.patternExpr = "lowFreqDrape(lx, ly) + fineNoise(lx*8, ly*8)";
  const r764ThreeClamped = auditProceduralFabricAtlasGuard([r764ClampThreeMat], {
    apply: true,
    minFabricEnvIntensity: 0.78,
  });
  const r764ThreePass = auditProceduralFabricAtlasGuard([r764ClampThreeMat], {
    minFabricEnvIntensity: 0.78,
  });
  assert(
    !r764ThreeFail.ok &&
      r764ThreeFail.issues.includes("PERIODIC_FABRIC_GRATE_MOIRE_RISK") &&
      r764ThreeFail.issues.includes("EXCESSIVE_FABRIC_NORMAL_GAIN") &&
      r764ThreeFail.issues.includes("LOW_FABRIC_ENV_INTENSITY") &&
      !r764ThreeClamped.ok &&
      r764ThreeClamped.clampedCount === 2 &&
      r764ThreeClamped.extraDrawCalls === 0 &&
      Math.abs(r764ClampThreeMat.normalScale.x - 1.35) < 1e-6 &&
      Math.abs(r764ClampThreeMat.normalScale.y - 1.35) < 1e-6 &&
      Math.abs(r764ClampThreeMat.envMapIntensity - 0.78) < 1e-6 &&
      r764ThreePass.ok,
    "THREE.MeshStandardMaterial R764 auditProceduralFabricAtlasGuard integration failed",
  );

  // 55. R765 real THREE.Box3 geometry-bounds auditArchitecturalGroundingDatums (FPS-LIke R642, +0 DC)
  const r765CoverGeo = new THREE.BoxGeometry(1.4, 0.87, 0.6);
  r765CoverGeo.translate(0, 0.435, 0);
  r765CoverGeo.computeBoundingBox();
  const r765CoverTopY = r765CoverGeo.boundingBox.max.y;
  const r765ThreeOk = auditArchitecturalGroundingDatums(
    [
      { name: "Arch_CornerPilaster", role: "pilaster", kickShoeY: 0.035, datumBandY: 1.18 },
      { name: "Arch_CourtyardPergolaArch", role: "arch", hasHaunchBrace: true },
      { name: "Arch_SiteCoverMonolith", role: "cover", hasCurbCollar: true, topY: r765CoverTopY },
    ],
    { kitGlbKb: 1268.05, maxKitGlbKb: 1536 },
  );
  const r765ThreeFail = auditArchitecturalGroundingDatums(
    [{ name: "Arch_SiteCoverMonolith", role: "cover", hasCurbCollar: false, topY: r765CoverTopY + 0.5 }],
    { kitGlbKb: 1268.05, maxKitGlbKb: 1536 },
  );
  r765CoverGeo.dispose();
  assert(
    r765ThreeOk.ok &&
      r765ThreeOk.groundedCount === 3 &&
      r765ThreeOk.extraDrawCalls === 0 &&
      !r765ThreeFail.ok &&
      r765ThreeFail.issues.includes("MISSING_COVER_CURB_COLLAR") &&
      r765ThreeFail.issues.includes("COVER_SIGHTLINE_HEIGHT_OVERRUN"),
    "THREE.Box3 R765 auditArchitecturalGroundingDatums integration failed",
  );

  // 56. R778 real THREE.MeshStandardMaterial shadow-gated warm cliff bounce in patchZeroDcTerrainAerialAndWetShore (Star-Rush-Reborn R650, +0 DC)
  const r778ThreeMat = new THREE.MeshStandardMaterial({ color: 0x6a635a, roughness: 0.85, metalness: 0.05 });
  const r778ThreePatch = patchZeroDcTerrainAerialAndWetShore(r778ThreeMat, {
    wetRoughness: 0.24,
    cliffBounceStrength: 0.38,
    cliffBounceLumaRange: [0.01, 0.085],
    cliffBounceColor: [0.11, 0.072, 0.045],
    cacheTag: "three_r778_cliff_bounce",
  });
  const r778ThreeShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  r778ThreeMat.onBeforeCompile(r778ThreeShader, null);
  const r778ThreeBad = patchZeroDcTerrainAerialAndWetShore(new THREE.MeshStandardMaterial(), {
    cliffBounceStrength: 0.38,
    cliffBounceLumaRange: [0.01, 0.35],
  });
  r778ThreeMat.dispose();
  assert(
    r778ThreePatch.ok &&
      r778ThreePatch.extraDrawCalls === 0 &&
      r778ThreeShader.uniforms.uGbCliffBounceStrength.value === 0.38 &&
      r778ThreeShader.uniforms.uGbCliffBounceLumaLow.value === 0.01 &&
      r778ThreeShader.uniforms.uGbCliffBounceLumaHigh.value === 0.085 &&
      r778ThreeShader.fragmentShader.includes("uGbCliffBounceColor") &&
      r778ThreeShader.fragmentShader.includes("1.0 - smoothstep(uGbCliffBounceLumaLow, uGbCliffBounceLumaHigh, gbLuma)") &&
      r778ThreeMat.customProgramCacheKey().includes("three_r778_cliff_bounce") &&
      !r778ThreeBad.ok &&
      r778ThreeBad.issues.includes("cliff_bounce_luma_ceiling_exceeded"),
    "THREE.MeshStandardMaterial R778 shadow-gated cliff bounce integration failed",
  );

  // 57. R782 real THREE.MeshStandardMaterial caster-charge crown vs impacted hit-flash separation (MOBA-Like R687, +0 DC)
  const r782ThreeMat = new THREE.MeshStandardMaterial({ color: 0x4c5870, roughness: 0.55, metalness: 0.16 });
  const r782ThreePatch = patchZeroDcFresnelHitFlash(r782ThreeMat, {
    flashColor: [1.15, 0.34, 0.18],
    castChargeColor: [0.68, 0.94, 1.0],
    castCrownBias: 0.6,
    initialCastCharge: 0.5,
    cacheTag: "three_r782_cast_vs_hit",
  });
  const r782ThreeShader = {
    uniforms: {},
    vertexShader: THREE.ShaderLib.standard.vertexShader,
    fragmentShader: THREE.ShaderLib.standard.fragmentShader,
  };
  r782ThreeMat.onBeforeCompile(r782ThreeShader, null);
  r782ThreeMat.dispose();
  assert(
    r782ThreePatch.ok &&
      r782ThreePatch.extraDrawCalls === 0 &&
      r782ThreeShader.uniforms.uClarityCastCharge.value === 0.5 &&
      r782ThreeShader.uniforms.uClarityCastCrownBias.value === 0.6 &&
      r782ThreeShader.fragmentShader.includes("uClarityCastCharge") &&
      r782ThreeShader.fragmentShader.includes("uAaaHitImpulse") &&
      r782ThreeMat.customProgramCacheKey().includes("three_r782_cast_vs_hit"),
    "THREE.MeshStandardMaterial R782 cast-charge vs hit-flash separation integration failed",
  );

  // 58. R784 real THREE.DirectionalLight + resolveSoftwareGlSafeRenderProfile static archKit/HDRI/FBM guard (FPS-LIke R651)
  const r784Light = new THREE.DirectionalLight(0xfff2dc, 2.8);
  r784Light.castShadow = true;
  r784Light.shadow.mapSize.set(2048, 2048);
  const r784ThreeSw = resolveSoftwareGlSafeRenderProfile({
    rendererString: "Google SwiftShader",
    swDisableShadowMap: true,
    directionalLight: r784Light,
    currentConfig: {
      loadStaticArchKitOnSoftwareGl: true,
      enableHdriPmremBake: true,
      enableProceduralFbmFragment: true,
    },
  });
  assert(
    !r784ThreeSw.ok &&
      r784Light.castShadow === false &&
      r784Light.shadow.mapSize.width === 512 &&
      r784ThreeSw.skipStaticHighPolyArchKit === true &&
      r784ThreeSw.skipHdriPmremBake === true &&
      r784ThreeSw.skipProceduralFbmFragment === true &&
      r784ThreeSw.warnings.includes("software_gl_static_arch_kit_bottleneck") &&
      r784ThreeSw.warnings.includes("software_gl_hdri_pmrem_bake_bottleneck") &&
      r784ThreeSw.warnings.includes("software_gl_fragment_fbm_fillrate_bottleneck"),
    "THREE.DirectionalLight R784 softwareGl archKit/HDRI/FBM integration failed",
  );

  // 59. R785 real THREE.MeshStandardMaterial 4-tier Riot Clarity PBR subordination (MOBA-Like R688, +0 DC)
  const r785ThreeMinion = new THREE.MeshStandardMaterial({
    color: 0xb8b8c0,
    roughness: 0.42,
    emissive: 0x3366ff,
    emissiveIntensity: 0.6,
    envMapIntensity: 0.95,
  });
  const r785ThreeStruct = new THREE.MeshStandardMaterial({
    color: 0xa8a49c,
    roughness: 0.52,
    emissive: 0xffaa44,
    emissiveIntensity: 0.45,
    envMapIntensity: 0.92,
  });
  const r785ThreeMinRes = applyEyeLevelClarityToThreeMaterial(r785ThreeMinion, { tier: "minion" });
  const r785ThreeStrRes = applyEyeLevelClarityToThreeMaterial(r785ThreeStruct, { tier: "structure" });
  r785ThreeMinion.dispose();
  r785ThreeStruct.dispose();
  assert(
    r785ThreeMinRes.ok &&
      r785ThreeMinRes.extraDrawCalls === 0 &&
      r785ThreeMinion.roughness >= 0.8 &&
      r785ThreeMinion.emissiveIntensity <= 0.12 &&
      r785ThreeMinion.envMapIntensity <= 0.55 &&
      r785ThreeStrRes.ok &&
      r785ThreeStruct.roughness >= 0.78 &&
      r785ThreeStruct.emissiveIntensity <= 0.1 &&
      r785ThreeStruct.envMapIntensity <= 0.6,
    "THREE.MeshStandardMaterial R785 4-tier Riot Clarity subordination integration failed",
  );

  // 60. R786 real THREE.MeshBasicMaterial / MeshStandardMaterial VFX ownership tiering (MOBA-Like R689, +0 DC)
  const r786ThreeMinion = new THREE.MeshBasicMaterial({ color: 0x66aaff, transparent: true, opacity: 0.54 });
  const r786ThreeEnemy = new THREE.MeshStandardMaterial({
    color: 0xff2e63,
    transparent: true,
    opacity: 0.88,
    emissive: 0xff2e63,
    emissiveIntensity: 1.25,
  });
  const r786ThreeMinRes = applyEyeLevelClarityToThreeMaterial(r786ThreeMinion, { vfxOwnership: "minion_projectile" });
  const r786ThreeEnemyRes = applyEyeLevelClarityToThreeMaterial(r786ThreeEnemy, { vfxOwnership: "enemy_threat" });
  r786ThreeMinion.dispose();
  r786ThreeEnemy.dispose();
  assert(
    r786ThreeMinRes.ok &&
      r786ThreeMinRes.extraDrawCalls === 0 &&
      r786ThreeMinRes.priority === "subdued" &&
      r786ThreeMinion.opacity <= 0.3402 &&
      r786ThreeEnemyRes.ok &&
      r786ThreeEnemyRes.priority === "critical" &&
      r786ThreeEnemyRes.adjustedOpacity === false &&
      Math.abs(r786ThreeEnemy.opacity - 0.88) < 1e-6,
    "THREE.Material R786 VFX ownership tiering integration failed",
  );

  // 61. R790 real THREE.MeshStandardMaterial / MeshBasicMaterial ally-bot skillshot & impact subordination (MOBA-Like R691, +0 DC)
  const r790ThreeSkillshot = new THREE.MeshStandardMaterial({
    color: 0x60a5fa,
    transparent: true,
    opacity: 0.82,
    emissive: 0x38bdf8,
    emissiveIntensity: 1.05,
  });
  const r790ThreeImpact = new THREE.MeshBasicMaterial({ color: 0x93c5fd, transparent: true, opacity: 0.78 });
  const r790ThreePlayer = new THREE.MeshStandardMaterial({
    color: 0xf59e0b,
    transparent: true,
    opacity: 0.92,
    emissive: 0xfbbf24,
    emissiveIntensity: 1.4,
  });
  const r790ThreeSkillRes = applyEyeLevelClarityToThreeMaterial(r790ThreeSkillshot, {
    vfxOwnership: "ally_bot_skillshot",
  });
  const r790ThreeImpactRes = applyEyeLevelClarityToThreeMaterial(r790ThreeImpact, {
    vfxOwnership: "ally_bot_impact",
  });
  const r790ThreePlayerRes = applyEyeLevelClarityToThreeMaterial(r790ThreePlayer, {
    vfxOwnership: "player_cast",
  });
  r790ThreeSkillshot.dispose();
  r790ThreeImpact.dispose();
  r790ThreePlayer.dispose();
  assert(
    r790ThreeSkillRes.ok &&
      r790ThreeSkillRes.extraDrawCalls === 0 &&
      r790ThreeSkillRes.priority === "subdued" &&
      r790ThreeSkillshot.opacity <= 0.34 &&
      r790ThreeSkillshot.emissiveIntensity <= 0.4 &&
      r790ThreeImpactRes.ok &&
      r790ThreeImpactRes.extraDrawCalls === 0 &&
      r790ThreeImpactRes.priority === "subdued" &&
      r790ThreeImpact.opacity <= 0.3 &&
      r790ThreePlayerRes.ok &&
      r790ThreePlayerRes.priority === "critical" &&
      r790ThreePlayerRes.adjustedOpacity === false &&
      Math.abs(r790ThreePlayer.opacity - 0.92) < 1e-6,
    "THREE.Material R790 ally-bot skillshot/impact subordination integration failed",
  );

  // 62. R794 real THREE.MeshStandardMaterial backlit dusk env & warm emissive floor guard (Star-Rush-Reborn R656, +0 DC)
  const r794ThreeChevron = new THREE.MeshStandardMaterial({
    name: "TurnSign_Chevron_Backlit",
    color: 0x30455d,
    envMapIntensity: 0.38,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
  });
  const r794ThreeFail = auditBacklitLandmarkAlbedoBudget([r794ThreeChevron], {
    enforceBacklitDuskFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  const r794ThreeLifted = auditBacklitLandmarkAlbedoBudget([r794ThreeChevron], {
    enforceBacklitDuskFloor: true,
    autoLiftToFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  const r794ThreePost = auditBacklitLandmarkAlbedoBudget([r794ThreeChevron], {
    enforceBacklitDuskFloor: true,
    minBacklitEnvIntensity: 0.75,
    minDuskEmissiveIntensity: 0.16,
  });
  const r794EmissiveHex = r794ThreeChevron.emissive.getHex();
  r794ThreeChevron.dispose();
  assert(
    !r794ThreeFail.ok &&
      r794ThreeLifted.ok &&
      r794ThreeLifted.extraDrawCalls === 0 &&
      r794ThreeLifted.duskFloorLiftedCount === 2 &&
      r794ThreeChevron.envMapIntensity >= 0.75 &&
      r794ThreeChevron.emissiveIntensity >= 0.16 &&
      r794EmissiveHex === 0x1e1915 &&
      r794ThreePost.ok,
    "THREE.MeshStandardMaterial R794 backlit dusk floor guard integration failed",
  );

  // 63. R796 real THREE.MeshStandardMaterial ally-bot shield-ward & castChargeScale subordination (MOBA-Like R693, +0 DC)
  const r796ThreeWard = new THREE.MeshStandardMaterial({
    color: 0x5eaec8,
    transparent: true,
    opacity: 0.86,
    emissive: 0x104c62,
    emissiveIntensity: 0.9,
  });
  const r796ThreeWardRes = applyEyeLevelClarityToThreeMaterial(r796ThreeWard, { vfxOwnership: "ally_bot_shield_ward" });
  r796ThreeWard.dispose();
  assert(
    r796ThreeWardRes.ok &&
      r796ThreeWardRes.extraDrawCalls === 0 &&
      r796ThreeWardRes.priority === "subdued" &&
      r796ThreeWard.opacity <= 0.4401 &&
      r796ThreeWard.emissiveIntensity <= 0.48 &&
      r796ThreeWardRes.appliedVfxBudget.castChargeScale === 0.48,
    "THREE.MeshStandardMaterial R796 ally-bot shield-ward subordination integration failed",
  );

  // 64. R797 real THREE.MeshStandardMaterial close-up collar/throat normalScale grating clamp (FPS-LIke R657, +0 DC)
  const r797ThreeCollar = new THREE.MeshStandardMaterial({
    name: "Operator_Clavicle_Collar_Yoke",
    normalScale: new THREE.Vector2(0.56, 0.56),
    envMapIntensity: 0.78,
  });
  const r797ThreeFail = auditProceduralFabricAtlasGuard([r797ThreeCollar], {
    enforceCollarCloseUpBudget: true,
  });
  const r797ThreeClamp = auditProceduralFabricAtlasGuard([r797ThreeCollar], {
    enforceCollarCloseUpBudget: true,
    apply: true,
  });
  const r797ThreeAfter = auditProceduralFabricAtlasGuard([r797ThreeCollar], {
    enforceCollarCloseUpBudget: true,
  });
  r797ThreeCollar.dispose();
  assert(
    !r797ThreeFail.ok &&
      r797ThreeFail.issues.includes("COLLAR_CLOSEUP_CORDURA_GRATING_RISK") &&
      r797ThreeClamp.extraDrawCalls === 0 &&
      r797ThreeClamp.collarClampedCount === 1 &&
      Math.abs(r797ThreeCollar.normalScale.x - 0.18) < 1e-6 &&
      Math.abs(r797ThreeCollar.normalScale.y - 0.18) < 1e-6 &&
      r797ThreeAfter.ok,
    "THREE.MeshStandardMaterial R797 close-up collar normalScale guard integration failed",
  );

  // 65. R800 real THREE.Group balcony & roofline gable 360-degree enclosure audit (FPS-LIke R658, +0 DC)
  const r800Geo = new THREE.BoxGeometry(1, 1, 1);
  const r800Mat = new THREE.MeshStandardMaterial({ name: "Courtyard_Limestone" });
  const r800Balcony = new THREE.Mesh(r800Geo, r800Mat);
  r800Balcony.name = "Arch_MediterraneanBalconyLoggia";
  r800Balcony.position.set(0, 2.52, 0);
  r800Balcony.userData = { role: "balcony", hasCorbelOrRailing: true, directions: ["E", "S"] };
  const r800Gable = new THREE.Mesh(r800Geo, r800Mat);
  r800Gable.name = "Arch_RooflineGable_NW";
  r800Gable.position.set(0, 3.9, 0);
  r800Gable.userData = { role: "roofline_gable", directions: ["N", "W"] };
  const r800Group = new THREE.Group();
  r800Group.add(r800Balcony, r800Gable);
  const r800ThreePass = auditArchitecturalGroundingDatums(
    r800Group.children.map((child) => ({
      name: child.name,
      role: child.userData.role,
      baseY: child.position.y,
      hasCorbelOrRailing: child.userData.hasCorbelOrRailing,
      directions: child.userData.directions,
    })),
    { require360Enclosure: true, kitGlbKb: 1367.54 },
  );
  const r800ThreeFail = auditArchitecturalGroundingDatums(
    [
      {
        name: r800Balcony.name,
        role: r800Balcony.userData.role,
        baseY: r800Balcony.position.y,
        hasCorbelOrRailing: false,
        directions: ["E"],
      },
    ],
    { require360Enclosure: true },
  );
  r800Geo.dispose();
  r800Mat.dispose();
  assert(
    r800ThreePass.ok &&
      r800ThreePass.extraDrawCalls === 0 &&
      r800ThreePass.groundedCount === 2 &&
      !r800ThreeFail.ok &&
      r800ThreeFail.issues.includes("MISSING_BALCONY_CORBEL_OR_RAILING") &&
      r800ThreeFail.issues.includes("INCOMPLETE_360_ROOFLINE_ENCLOSURE"),
    "THREE.Group R800 360-degree balcony/roofline enclosure integration failed",
  );

  // 66. R801 real THREE.MeshStandardMaterial P9_/RX-24 anodized sidearm viewmodel bounce-v2 calibration (FPS-LIke R660, +0 DC)
  const r801ThreeP9 = new THREE.MeshStandardMaterial({ name: "P9_Sidearm_Slide", envMapIntensity: 1.0 });
  const r801ThreeGrip = new THREE.MeshStandardMaterial({ name: "Polymer_Grip", envMapIntensity: 0.85 });
  const r801ThreeRes = applyZeroDcMuzzleFlashBounce([r801ThreeP9, r801ThreeGrip], 0.6, {
    anodizedSidearmPreset: true,
  });
  const r801ThreeRest = applyZeroDcMuzzleFlashBounce([r801ThreeP9, r801ThreeGrip], 0, {
    anodizedSidearmPreset: true,
  });
  r801ThreeP9.dispose();
  r801ThreeGrip.dispose();
  assert(
    r801ThreeRes.ok &&
      r801ThreeRes.extraDrawCalls === 0 &&
      r801ThreeRes.anodizedCalibratedCount === 1 &&
      Math.abs(r801ThreeP9.envMapIntensity - 5.45) < 1e-6 &&
      Math.abs(r801ThreeGrip.envMapIntensity - 0.85) < 1e-6 &&
      r801ThreeP9.userData?.fpViewmodelBounceV2?.applied === true &&
      r801ThreeRest.ok &&
      r801ThreeP9.emissiveIntensity === 0,
    "THREE.MeshStandardMaterial R801 P9_ anodized viewmodel preset integration failed",
  );

  // 67. R802 real THREE.MeshStandardMaterial curb furniture limestone/bollard dark-crush audit (Star-Rush-Reborn R662, +0 DC)
  const r802LimestoneMat = new THREE.MeshStandardMaterial({ name: "Town_Sidewalk_Bollard", color: 0x9c927d });
  const r802DarkIronMat = new THREE.MeshStandardMaterial({ name: "Dark_Iron_Bollard", color: 0x1a1c20 });
  const lumaOf = (c) => 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  const r802ThreePass = auditArchitecturalGroundingDatums([
    { name: r802LimestoneMat.name, role: "bollard", albedoLuma: lumaOf(r802LimestoneMat.color), hasWarmFootLampOrLimestone: true },
  ]);
  const r802ThreeFail = auditArchitecturalGroundingDatums([
    { name: r802DarkIronMat.name, role: "bollard", albedoLuma: lumaOf(r802DarkIronMat.color), hasWarmFootLampOrLimestone: false },
  ]);
  r802LimestoneMat.dispose();
  r802DarkIronMat.dispose();
  assert(
    r802ThreePass.ok &&
      r802ThreePass.extraDrawCalls === 0 &&
      !r802ThreeFail.ok &&
      r802ThreeFail.issues.includes("DARK_METAL_CURB_FURNITURE_CRUSH_RISK"),
    "THREE.MeshStandardMaterial R802 curb furniture dark-crush audit integration failed",
  );

  // 68. R808 real THREE.MeshStandardMaterial lantern_plinth dark metallic bracket & SwiftShader prop-stamp guard (FPS-LIke R662/R663, +0 DC)
  const r808StoneBrassMat = new THREE.MeshStandardMaterial({
    name: "Arch_CourtyardLanternPlinth_Brass",
    color: 0xc2a978,
    metalness: 0.35,
  });
  const r808DarkIronBracketMat = new THREE.MeshStandardMaterial({
    name: "ArchTrim_DarkIronBracket",
    color: 0x4f545c,
    metalness: 0.72,
  });
  const r808ThreePass = auditArchitecturalGroundingDatums([
    {
      name: r808StoneBrassMat.name,
      role: "lantern_plinth",
      placementCount: 4,
      metalness: r808StoneBrassMat.metalness,
      albedoLuma: lumaOf(r808StoneBrassMat.color),
    },
  ]);
  const r808ThreeFail = auditArchitecturalGroundingDatums([
    {
      name: r808DarkIronBracketMat.name,
      role: "lantern_plinth",
      placementCount: 8,
      metalness: r808DarkIronBracketMat.metalness,
      albedoLuma: lumaOf(r808DarkIronBracketMat.color),
    },
  ]);
  r808StoneBrassMat.dispose();
  r808DarkIronBracketMat.dispose();
  assert(
    r808ThreePass.ok &&
      r808ThreePass.extraDrawCalls === 0 &&
      !r808ThreeFail.ok &&
      r808ThreeFail.issues.includes("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK") &&
      r808ThreeFail.issues.includes("DARK_METALLIC_BRACKET_CRUSH_RISK"),
    "THREE.MeshStandardMaterial R808 lantern_plinth dark metallic bracket & SwiftShader hitch guard integration failed",
  );

  // 69. R810 real THREE.MeshStandardMaterial high-instance architectural module material-slot bloat guard (Star-Rush-Reborn R664, -1 DC)
  const r810LimestoneSeawall = new THREE.MeshStandardMaterial({ name: "Coastal_Seawall_8m", color: 0xb4aa94 });
  const r810ThreePass = auditArchitecturalGroundingDatums([
    {
      name: r810LimestoneSeawall.name,
      role: "curb_furniture",
      albedoLuma: lumaOf(r810LimestoneSeawall.color),
      hasWarmFootLampOrLimestone: true,
      instanceCount: 54,
      materialSlotCount: 4,
    },
  ]);
  const r810ThreeFail = auditArchitecturalGroundingDatums([
    {
      name: r810LimestoneSeawall.name,
      role: "curb_furniture",
      albedoLuma: lumaOf(r810LimestoneSeawall.color),
      hasWarmFootLampOrLimestone: true,
      instanceCount: 54,
      materialSlotCount: 5,
    },
  ]);
  r810LimestoneSeawall.dispose();
  assert(
    r810ThreePass.ok &&
      r810ThreePass.extraDrawCalls === 0 &&
      !r810ThreeFail.ok &&
      r810ThreeFail.issues.includes("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT"),
    "THREE.MeshStandardMaterial R810 high-instance material-slot bloat guard integration failed",
  );

  // 70. R812 real THREE.MeshStandardMaterial instanced architectural triangle-budget guard (MOBA-Like R701/R702 10x colonnade + FPS-LIke R664 4-pier stone/brass lantern)
  const r812ColonnadeMat = new THREE.MeshStandardMaterial({ name: "Gothic_Colonnade_Arch", color: 0xa69d8c });
  const r812LanternMat = new THREE.MeshStandardMaterial({
    name: "Arch_CourtyardLanternPlinth",
    color: 0xc8b27c,
    metalness: 0.35,
  });
  const r812ThreePass = auditArchitecturalGroundingDatums([
    {
      name: r812ColonnadeMat.name,
      role: "arch",
      hasHaunchBrace: true,
      instanceCount: 10,
      materialSlotCount: 1,
      trianglesPerInstance: 11000,
    },
    {
      name: r812LanternMat.name,
      role: "lantern_plinth",
      placementCount: 4,
      metalness: r812LanternMat.metalness,
      albedoLuma: lumaOf(r812LanternMat.color),
      trianglesPerInstance: 1800,
    },
  ]);
  const r812ThreeFail = auditArchitecturalGroundingDatums([
    {
      name: r812ColonnadeMat.name,
      role: "arch",
      hasHaunchBrace: true,
      instanceCount: 10,
      materialSlotCount: 1,
      trianglesPerInstance: 25712,
    },
  ]);
  r812ColonnadeMat.dispose();
  r812LanternMat.dispose();
  assert(
    r812ThreePass.ok &&
      r812ThreePass.extraDrawCalls === 0 &&
      !r812ThreeFail.ok &&
      r812ThreeFail.issues.includes("INSTANCED_ARCH_TRIANGLE_BUDGET_EXCEEDED"),
    "THREE.MeshStandardMaterial R812 instanced architectural triangle-budget guard integration failed",
  );

  // 71. R816 real THREE.MeshStandardMaterial gorget close-up collar normalScale (FPS-LIke R665) & roofCenterOffsetErrorM (Star-Rush-Reborn R667)
  const r816GorgetMat = new THREE.MeshStandardMaterial({
    name: "Enemy_Front_Gorget",
    normalScale: new THREE.Vector2(0.56, 0.56),
    envMapIntensity: 0.78,
  });
  const r816ThreeGorgetFail = auditProceduralFabricAtlasGuard([r816GorgetMat], { enforceCollarCloseUpBudget: true });
  const r816ThreeGorgetClamp = auditProceduralFabricAtlasGuard([r816GorgetMat], {
    enforceCollarCloseUpBudget: true,
    apply: true,
  });
  const r816ThreeGorgetAfter = auditProceduralFabricAtlasGuard([r816GorgetMat], { enforceCollarCloseUpBudget: true });
  r816GorgetMat.dispose();
  const r816ThreeRoofFail = auditArchitecturalGroundingDatums([
    { name: "Villa_Terrace_C_Roof", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: 2.1 },
  ]);
  const r816ThreeRoofPass = auditArchitecturalGroundingDatums([
    { name: "Villa_Terrace_C_Roof", role: "roofline_gable", baseY: 3.6, roofCenterOffsetErrorM: 0.0 },
  ]);
  assert(
    !r816ThreeGorgetFail.ok &&
      r816ThreeGorgetFail.issues.includes("COLLAR_CLOSEUP_CORDURA_GRATING_RISK") &&
      r816ThreeGorgetClamp.collarClampedCount === 1 &&
      r816ThreeGorgetAfter.ok &&
      !r816ThreeRoofFail.ok &&
      r816ThreeRoofFail.issues.includes("ROOF_CENTER_OFFSET_MISALIGNMENT") &&
      r816ThreeRoofPass.ok &&
      r816ThreeRoofPass.extraDrawCalls === 0,
    "THREE.MeshStandardMaterial R816 gorget collar & roof center offset guard integration failed",
  );

  // 72. R818 real THREE.MeshStandardMaterial wall_bench / sightline_relief guard (FPS-LIke R666, +0 DC)
  const r818TravertineMat = new THREE.MeshStandardMaterial({ name: "Arch_CourtyardWallBench_Travertine", color: 0xd4c3a3 });
  const r818DarkTrimMat = new THREE.MeshStandardMaterial({ name: "ArchTrim_DarkIron", color: 0x2a2d33, metalness: 0.72 });
  const r818ThreePass = auditArchitecturalGroundingDatums([
    {
      name: r818TravertineMat.name,
      role: "wall_bench",
      wallReliefDepthM: 0.24,
      hasDarkTrim: false,
      placementCount: 4,
      materialSlotCount: 3,
    },
  ]);
  const r818ThreeFail = auditArchitecturalGroundingDatums([
    {
      name: r818DarkTrimMat.name,
      role: "sightline_relief",
      wallReliefDepthM: 0.42,
      hasDarkTrim: true,
      placementCount: 8,
      materialSlotCount: 5,
    },
  ]);
  r818TravertineMat.dispose();
  r818DarkTrimMat.dispose();
  assert(
    r818ThreePass.ok &&
      r818ThreePass.extraDrawCalls === 0 &&
      !r818ThreeFail.ok &&
      r818ThreeFail.issues.includes("WALL_RELIEF_CORRIDOR_INTRUSION") &&
      r818ThreeFail.issues.includes("DARK_TRIM_ON_FOCAL_BENCH_RISK") &&
      r818ThreeFail.issues.includes("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK") &&
      r818ThreeFail.issues.includes("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT"),
    "THREE.MeshStandardMaterial R818 wall_bench / sightline_relief guard integration failed",
  );

  return { ok: true, threeRevision: THREE.REVISION, passed: 72 };
}

if (typeof process !== "undefined" && process.argv?.[1]) {
  const [{ default: path }, { fileURLToPath }] = await Promise.all([
    import("node:path"),
    import("node:url"),
  ]);
  const isMain = path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
  if (isMain) {
    if (process.argv.includes("--three-test")) {
      const eqArg = process.argv.find((a) => typeof a === "string" && a.startsWith("--three-module="));
      const idx = process.argv.indexOf("--three-module");
      const modPath = eqArg ? eqArg.slice("--three-module=".length) : idx >= 0 ? process.argv[idx + 1] : "";
      if (!modPath) {
        console.error("Missing --three-module <path-to-three.module.js>");
        process.exit(2);
      }
      const res = await runThreeIntegrationTest(modPath);
      console.log(JSON.stringify(res));
    } else if (process.argv.includes("--selftest")) {
      const res = runSelfTest();
      console.log(JSON.stringify(res));
    } else {
      console.log("Usage: node game_b_threejs_adapter.mjs --selftest | --three-test --three-module <path>");
    }
  }
}
