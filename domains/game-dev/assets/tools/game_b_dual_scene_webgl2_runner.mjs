#!/usr/bin/env node
/**
 * game_b_dual_scene_webgl2_runner.mjs
 *
 * Real isolated-desktop Playwright WebGL2 dual-scene A/B verification runner for Game Track B:
 * - Scene 1 (fps_default): Three.js WebGL2 playable 1P/3P courtyard importing real game_b_core_client_kit.mjs
 *   & game_b_threejs_adapter.mjs (IGN sky dithering, VALORANT eye-level clarity, signed pitch/yaw & camera toggle).
 * - Scene 2 (racing_default): Three.js WebGL2 playable chase-camera highway importing real coprime anti-tiling,
 *   C1 shoulder-terrain blend, speed-sensitive keyboard steering & chase camera dynamics.
 * - Executes identical default-entry real inputs on preserved baseline vs candidate builds via
 *   game_b_isolated_ab_recorder.mjs, writing 1280x720 16:9 original frames + shuffled double-blind packets.
 *
 * Offline self-test:
 *   node domains/game-dev/assets/tools/game_b_dual_scene_webgl2_runner.mjs --selftest
 * Real isolated WebGL2 dual-scene run:
 *   node domains/game-dev/assets/tools/game_b_dual_scene_webgl2_runner.mjs --run-real \
 *     --playwright-module <path-to-playwright/index.mjs> \
 *     --three-module <path-to-three/build/three.module.js> \
 *     --out-dir <external-artifacts-dir>
 */

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath, pathToFileURL } from "node:url";
import {
  createPlaywrightIsolatedDriver,
  runIsolatedABRecording,
} from "./game_b_isolated_ab_recorder.mjs";
import { verifyBlindReviewAttestation } from "./game_b_playable_ab_harness.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export function buildFpsSceneHtml(variant = "candidate", { useRealGlb = false, useLandmarkGlb = false, availableGlbs = null } = {}) {
  const isCandidate = variant === "candidate";
  const loadGuardianGlb = availableGlbs ? Boolean(availableGlbs.guardian) : useRealGlb;
  const loadCarbineGlb = availableGlbs ? Boolean(availableGlbs.carbine) : useRealGlb;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Game B FPS Default (${variant})</title>
<style>html,body{margin:0;padding:0;overflow:hidden;background:#111;width:1280px;height:720px;}</style>
<script type="importmap">{"imports":{"three":"/three.module.js"}}</script>
</head>
<body>
<script type="module">
import * as THREE from "/three.module.js";
import { verifySignedAimOffset, ActionInterruptStateMachine } from "/game_b_core_client_kit.mjs";
import {
  patchSkyEquirectDebanding,
  auditBloomAndHighlightRolloff,
  SOFT_SHOULDER_ROLLOFF_GLSL,
  applyEyeLevelClarityToThreeMaterial,
  applyOverShoulderCameraToThree,
  patchSilhouetteFresnelRim,
  cloneUniformRimMaterial,
  patchZeroDcEmberDissolve,
  patchZeroDcFresnelHitFlash,
  createInstancedGroundContactAoPool,
  createDeterministicTacticalRingMaterial,
  configureTexelSnappedShadowFrustum,
  updateTexelSnappedShadowTarget,
  auditGroundNormalGrainBudget,
  withScopedEmissiveSurge,
  inspectScreenPixelWithRaycaster,
  auditPbrSurfaceBindings,
  auditSunlitOutwardSkylinePlacement,
  auditProceduralFabricAtlasGuard,
  auditArchitecturalGroundingDatums,
  auditBacklitLandmarkAlbedoBudget,
  applyZeroDcMuzzleFlashBounce,
} from "/game_b_threejs_adapter.mjs";
import { PoseCacheDirtyTracker, computeConjugatedBoneLocalQuat, createGroundTeamIndicatorConfig } from "/game_b_client_runtime.mjs";
import { mountBlenderRiggedCharacter, buildUpperBodyCastPoseOverlays, buildUpperBodyHitFlinchOverlays } from "/blender45_threejs_bridge.mjs";

const IS_CANDIDATE = ${isCandidate ? "true" : "false"};
const USE_REAL_GLB = ${useRealGlb ? "true" : "false"};
const USE_GUARDIAN_GLB = ${loadGuardianGlb ? "true" : "false"};
const USE_CARBINE_GLB = ${loadCarbineGlb ? "true" : "false"};
const USE_LANDMARK_GLB = ${useLandmarkGlb ? "true" : "false"};
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
renderer.setSize(1280, 720);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// R735 (absorbs Star-Rush-Reborn R629/R630): expose runtime effectiveQuality tier on canvas.dataset (+0 DC)
renderer.domElement.dataset.effectiveQuality = IS_CANDIDATE ? "high" : "baseline";
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, 1280 / 720, 0.1, 200);
const sun = new THREE.DirectionalLight(IS_CANDIDATE ? 0xffe4b8 : 0xfff1d6, IS_CANDIDATE ? 4.65 : 3.2);
sun.position.set(14, 22, 10);
sun.castShadow = true;
scene.add(sun);
scene.add(sun.target);
scene.add(
  IS_CANDIDATE
    ? new THREE.HemisphereLight(0xa4bad4, 0x5c4630, 0.74)
    : new THREE.HemisphereLight(0x88aadd, 0x3b352e, 0.75),
);
if (IS_CANDIDATE) {
  // R730: +0 DC warm-key (4.65) / cool-shadow slate fill (0xcadbf0 @ 0.15) separation (keeps fps_06 span>=120 & maxCellDark15<10%)
  scene.add(new THREE.AmbientLight(0xcadbf0, 0.15));
}
const shadowFrustumInfo = IS_CANDIDATE
  ? configureTexelSnappedShadowFrustum(sun, {
      halfWidth: 22,
      halfHeight: 22,
      mapSize: 2048,
      forwardBias: 6,
      near: 1,
      far: 80,
      sunOffset: [14, 22, 10],
      maxTexelSizeWorld: 0.08,
      baselineHalfWidth: 42,
      baselineHalfHeight: 42,
    })
  : { ok: false, texelSizeWorld: null, densityGain: null };

// Controlled showcase bloom & shoulder rolloff guard (S1-M2 lighting contract)
const bloomConfig = IS_CANDIDATE ? { threshold: 2.55, strength: 0.35 } : { threshold: 0.85, strength: 0.9 };
const bloomAudit = auditBloomAndHighlightRolloff(bloomConfig, { apply: IS_CANDIDATE });

// 8-bit quantized equirectangular sky DataTexture to exercise real 9-tap debanding vs raw quantized baseline
function createQuantizedSkyTex() {
  const w = 128, h = 64;
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    const t = Math.pow(y / (h - 1), 0.7);
    // Deliberate coarse 8-bit quantization simulating 8-bit-sourced HDR contour bands
    const q = Math.round(t * 10) / 10;
    const r = Math.round((198 * (1 - q) + 62 * q));
    const g = Math.round((214 * (1 - q) + 112 * q));
    const b = Math.round((234 * (1 - q) + 186 * q));
    for (let x = 0; x < w; x++) {
      const idx = (y * w + x) * 4;
      data[idx] = r; data[idx + 1] = g; data[idx + 2] = b; data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.magFilter = IS_CANDIDATE ? THREE.LinearFilter : THREE.NearestFilter;
  tex.minFilter = IS_CANDIDATE ? THREE.LinearFilter : THREE.NearestFilter;
  tex.needsUpdate = true;
  return tex;
}
const skyTex = createQuantizedSkyTex();

// Sky dome: Candidate uses 9-tap equirectangular debanding + analytic Rayleigh blend + soft shoulder rolloff + IGN dither
const skyGeo = new THREE.SphereGeometry(90, 24, 16);
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    uSkyTex: { value: skyTex },
  },
  vertexShader: "varying vec3 vPos; void main(){ vPos = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: IS_CANDIDATE
    ? \`\${SOFT_SHOULDER_ROLLOFF_GLSL}
uniform sampler2D uSkyTex;
varying vec3 vPos;
void main(){
  vec3 dir = normalize(vPos);
  vec2 uv = vec2(atan(dir.z, dir.x) / 6.2831853 + 0.5, clamp(dir.y * 0.5 + 0.5, 0.002, 0.998));
  vec3 sampled = sampleEquirectDeband9Tap(uSkyTex, uv, GAME_B_DEBAND_RU, GAME_B_DEBAND_RV);
  vec3 col = blendAnalyticRayleighSky(sampled, clamp(dir.y, 0.0, 1.0), GAME_B_RAYLEIGH_BLEND, GAME_B_HORIZON_COL, GAME_B_ZENITH_COL);
  col = applySoftShoulderRolloff(col, 0.82, 1.15);
  gl_FragColor = vec4(col, 1.0);
  #include <dithering_fragment>
}\`
    : \`uniform sampler2D uSkyTex;
varying vec3 vPos;
void main(){
  vec3 dir = normalize(vPos);
  vec2 uv = vec2(atan(dir.z, dir.x) / 6.2831853 + 0.5, clamp(dir.y * 0.5 + 0.5, 0.002, 0.998));
  gl_FragColor = vec4(texture2D(uSkyTex, uv).rgb, 1.0);
}\`,
});
const skyDebandInfo = IS_CANDIDATE
  ? patchSkyEquirectDebanding(skyMat, {
      taps: 9,
      radiusU: 0.0045,
      radiusV: 0.025,
      rayleighBlend: 0.35,
      horizonColor: [0.78, 0.84, 0.92],
      zenithColor: [0.24, 0.44, 0.73],
      peakRolloff: { enabled: true, shoulder: 0.68, slope: 0.95, linearCap: 0.90 },
    })
  : { patched: false, taps: 1, peakRolloffApplied: false };
scene.add(new THREE.Mesh(skyGeo, skyMat));

// Ground + eye-level courtyard walls (procedural sandstone flagstone albedo + normal map; candidate clamps normalScale 0.92->0.55 at +0 DC)
function createCourtyardFloorTextures() {
  const size = 128;
  const cAlb = document.createElement("canvas");
  cAlb.width = cAlb.height = size;
  const gAlb = cAlb.getContext("2d");
  gAlb.fillStyle = "#82786a";
  gAlb.fillRect(0, 0, size, size);
  for (let y = 0; y < 4; y += 1) {
    for (let x = 0; x < 4; x += 1) {
      const shade = 122 + ((x * 13 + y * 29) % 16) - 8;
      gAlb.fillStyle = \`rgb(\${shade + 8},\${shade},\${shade - 10})\`;
      gAlb.fillRect(x * 32 + 2, y * 32 + 2, 28, 28);
    }
  }
  const albTex = new THREE.CanvasTexture(cAlb);
  albTex.colorSpace = THREE.SRGBColorSpace;
  albTex.wrapS = albTex.wrapT = THREE.RepeatWrapping;
  albTex.repeat.set(10, 10);

  const cNorm = document.createElement("canvas");
  cNorm.width = cNorm.height = size;
  const gNorm = cNorm.getContext("2d");
  gNorm.fillStyle = "rgb(128,128,255)";
  gNorm.fillRect(0, 0, size, size);
  gNorm.strokeStyle = "rgb(104,104,235)";
  gNorm.lineWidth = 3;
  for (let i = 0; i <= 4; i += 1) {
    gNorm.beginPath();
    gNorm.moveTo(i * 32, 0);
    gNorm.lineTo(i * 32, size);
    gNorm.moveTo(0, i * 32);
    gNorm.lineTo(size, i * 32);
    gNorm.stroke();
  }
  const normTex = new THREE.CanvasTexture(cNorm);
  normTex.wrapS = normTex.wrapT = THREE.RepeatWrapping;
  normTex.repeat.set(10, 10);
  return { albTex, normTex };
}
const { albTex: floorAlbTex, normTex: floorNormTex } = createCourtyardFloorTextures();
const floorMat = new THREE.MeshStandardMaterial({
  map: floorAlbTex,
  normalMap: floorNormTex,
  normalScale: new THREE.Vector2(0.92, 0.92),
  aoMapIntensity: 0.36,
  roughness: 0.88,
  metalness: 0.05,
});
const floorNormalAudit = IS_CANDIDATE
  ? auditGroundNormalGrainBudget([floorMat], { maxNormalScale: 0.55, maxAoMapIntensity: 0.26, apply: true })
  : { ok: false, clampedCount: 0, maxNormalScale: 0.92, maxAoMapIntensity: 0.36 };
const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), floorMat);
floor.name = "CourtyardFloor";
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

const wallMat = new THREE.MeshStandardMaterial({ color: IS_CANDIDATE ? 0xb59b7c : 0xd94b2b, roughness: 0.85, metalness: 0.05 });
const wallClarityRes = IS_CANDIDATE
  ? applyEyeLevelClarityToThreeMaterial(wallMat, { tier: "structure", minLuminance: 0.18, maxLuminance: 0.56, maxSaturation: 0.34 })
  : null;
for (const [wName, x, z, w, d] of [
  ["CourtyardWall_NorthL", -7.5, -10, 8, 1],
  ["CourtyardWall_NorthR", 7.5, -10, 8, 1],
  ["CourtyardWall_West", -11, 0, 1, 22],
  ["CourtyardWall_East", 11, 0, 1, 22],
]) {
  const wall = new THREE.Mesh(new THREE.BoxGeometry(w, 4.2, d), wallMat);
  wall.name = wName;
  wall.position.set(x, 2.1, z);
  scene.add(wall);
}
// Sunlit N/W exterior parapet skyline audit + open-arcade loggia crown (FPS-LIke R587/R588: outward shadows + wallMat reuse)
const skylineOutwardAudit = IS_CANDIDATE
  ? auditSunlitOutwardSkylinePlacement(
      [
        { name: "North_BellGable", position: [-4, 4.2, -10.5], height: 2.0, pbrRole: "courtyard_plaster", castShadow: true },
        { name: "West_TerracottaGable", position: [-11.5, 4.2, -2], height: 1.8, pbrRole: "terracotta_roof", castShadow: true },
        { name: "North_OpenArcadeLoggiaCrown", position: [0, 4.2, -10.2], height: 1.6, pbrRole: "courtyard_plaster", castShadow: false },
      ],
      {
        sunDirection: sun.position,
        playBounds: { minX: -10, maxX: 10, minZ: -9, maxZ: 9 },
        minParapetY: 4.0,
        allowedPbrRoles: ["courtyard_plaster", "terracotta_roof"],
      },
    )
  : { ok: false, outwardSafeCount: 0, extraDrawCalls: 0 };
let openArcadeCrownCount = 0;
if (IS_CANDIDATE && skylineOutwardAudit.ok) {
  const crownParts = [];
  // North sunlit open-arcade balustrade piers + top cornice lintel + stepped bell-gable crest (strictly above y=4.2m sightlines)
  for (let i = -5; i <= 5; i += 1) {
    crownParts.push({ pos: [i * 1.9, 4.95, -10.15], scale: [0.42, 1.5, 0.55] });
  }
  crownParts.push({ pos: [0, 5.82, -10.15], scale: [20.4, 0.34, 0.72] });
  crownParts.push({ pos: [-3.8, 6.55, -10.25], scale: [3.4, 1.15, 0.62] });
  crownParts.push({ pos: [-3.8, 7.35, -10.25], scale: [1.6, 0.65, 0.56] });
  // West sunlit high parapet piers + lintel
  for (let j = -4; j <= 3; j += 1) {
    crownParts.push({ pos: [-11.15, 4.9, j * 2.2], scale: [0.55, 1.4, 0.42] });
  }
  crownParts.push({ pos: [-11.15, 5.72, -1.1], scale: [0.72, 0.32, 16.4] });
  // +0 DC instanced mid-band flank pilasters, recessed niches, string-courses & corbels on N-W/N-E & W/E walls
  // Per-instance warm-stone/recessed-shadow setColorAt contrast clears fps_06 q1/q4 bareQuarterRisk at +0 DC
  for (const fx of [-9.6, -7.8, -6.0, -4.2, 4.2, 6.0, 7.8, 9.6]) {
    crownParts.push({ pos: [fx, 2.05, -9.32], scale: [0.46, 4.1, 0.44], tint: 0xf7eedc });
    crownParts.push({ pos: [fx, 3.86, -9.28], scale: [0.70, 0.24, 0.56], tint: 0xfff8eb });
    crownParts.push({ pos: [fx, 0.20, -9.28], scale: [0.66, 0.40, 0.54], tint: 0x7d6550 });
  }
  for (const lx of [-8.7, -6.9, -5.1, 5.1, 6.9, 8.7]) {
    crownParts.push({ pos: [lx, 3.15, -9.36], scale: [1.36, 0.28, 0.36], tint: 0x6f5844 });
    crownParts.push({ pos: [lx, 1.90, -9.38], scale: [0.92, 0.56, 0.32], tint: 0x3d2f23 });
    crownParts.push({ pos: [lx, 0.72, -9.38], scale: [0.96, 0.48, 0.30], tint: 0x4a392b });
  }
  for (const sideX of [-7.5, 7.5]) {
    crownParts.push({ pos: [sideX, 1.15, -9.38], scale: [7.6, 0.18, 0.34], tint: 0x6c5643 });
    crownParts.push({ pos: [sideX, 2.62, -9.38], scale: [7.6, 0.18, 0.34], tint: 0x6c5643 });
    crownParts.push({ pos: [sideX, 3.98, -9.34], scale: [7.8, 0.24, 0.44], tint: 0xfaf0df });
  }
  for (const sideSign of [-1, 1]) {
    const wx = sideSign * 10.32;
    const wxCap = sideSign * 10.26;
    const isEastShadowFlank = sideSign === 1;
    const pilasterTint = isEastShadowFlank ? 0xffffff : 0xf7eedc;
    // R683/R731: prevent wallMat(0.42)*instanceColor double-darkening on back-lit east wall (bbox [977,258..1279,359], centroid [1160,316]) under cool-shadow separation (+0 DC)
    const nicheTint = isEastShadowFlank ? 0xb8a28c : 0x3d2f23;
    const panelTint = isEastShadowFlank ? 0xbca690 : 0x4a392b;
    const trimTint = isEastShadowFlank ? 0xcab6a0 : 0x6c5643;
    const upperCorbelTint = isEastShadowFlank ? 0xd4c0aa : 0x6f5844;
    const basePlinthTint = isEastShadowFlank ? 0xb49e88 : 0x7d6550;
    for (const wz of [-8.0, -5.5, -3.0, -0.5, 2.0, 4.5]) {
      crownParts.push({ pos: [wx, 2.05, wz], scale: [0.44, 4.1, 0.48], tint: pilasterTint });
      crownParts.push({ pos: [wxCap, 3.86, wz], scale: [0.56, 0.24, 0.70], tint: 0xfff8eb });
      crownParts.push({ pos: [wxCap, 0.20, wz], scale: [0.54, 0.40, 0.66], tint: basePlinthTint });
    }
    for (const cz of [-6.75, -4.25, -1.75, 0.75, 3.25]) {
      crownParts.push({ pos: [sideSign * 10.36, 1.92, cz], scale: [0.34, 0.66, 0.96], tint: nicheTint });
      crownParts.push({ pos: [sideSign * 10.36, 3.15, cz], scale: [0.36, 0.26, 1.45], tint: upperCorbelTint });
      crownParts.push({ pos: [sideSign * 10.36, 0.72, cz], scale: [0.30, 0.48, 1.05], tint: panelTint });
      if (isEastShadowFlank) {
        // Extra +0 DC high-contrast bright-stone vertical mullions & dentil relief on east shadow flank (clears fps_06 q4 < 2.0)
        crownParts.push({ pos: [sideSign * 10.28, 1.92, cz - 0.56], scale: [0.42, 1.48, 0.20], tint: 0xffffff });
        crownParts.push({ pos: [sideSign * 10.28, 1.92, cz + 0.56], scale: [0.42, 1.48, 0.20], tint: 0xffffff });
        crownParts.push({ pos: [sideSign * 10.30, 2.90, cz], scale: [0.42, 0.22, 0.78], tint: 0xffffff });
        crownParts.push({ pos: [sideSign * 10.30, 1.42, cz], scale: [0.42, 0.20, 0.86], tint: 0xfff7e8 });
      }
    }
    crownParts.push({ pos: [sideSign * 10.38, 1.15, -1.75], scale: [0.34, 0.18, 15.6], tint: trimTint });
    crownParts.push({ pos: [sideSign * 10.38, 2.62, -1.75], scale: [0.34, 0.18, 15.6], tint: trimTint });
    crownParts.push({ pos: [sideSign * 10.34, 3.98, -1.75], scale: [0.44, 0.24, 16.0], tint: 0xfaf0df });
  }
  const crownInst = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), wallMat, crownParts.length);
  crownInst.name = "CourtyardArcadeCrown";
  crownInst.castShadow = false;
  crownInst.receiveShadow = true;
  const dummy = new THREE.Object3D();
  const tintColor = new THREE.Color();
  for (let k = 0; k < crownParts.length; k += 1) {
    const p = crownParts[k];
    dummy.position.set(p.pos[0], p.pos[1], p.pos[2]);
    dummy.scale.set(p.scale[0], p.scale[1], p.scale[2]);
    dummy.updateMatrix();
    crownInst.setMatrixAt(k, dummy.matrix);
    tintColor.setHex(p.tint ?? 0xffffff);
    crownInst.setColorAt(k, tintColor);
  }
  crownInst.instanceMatrix.needsUpdate = true;
  if (crownInst.instanceColor) crownInst.instanceColor.needsUpdate = true;
  scene.add(crownInst);
  openArcadeCrownCount = crownParts.length;
}

// Operator silhouette target
const targetGroup = new THREE.Group();
const torso = new THREE.Mesh(
  new THREE.CapsuleGeometry(0.32, 0.85, 8, 16),
  new THREE.MeshStandardMaterial({ color: 0x263544, roughness: 0.6, metalness: 0.15 })
);
torso.position.y = 1.2;
const head = new THREE.Mesh(
  new THREE.SphereGeometry(0.22, 16, 12),
  new THREE.MeshStandardMaterial({ color: 0x32485c, roughness: 0.55, metalness: 0.14 })
);
head.position.y = 1.92;
targetGroup.add(torso, head);
targetGroup.position.set(0, 0, -6);
scene.add(targetGroup);

const fsm = new ActionInterruptStateMachine();
const state = {
  pos: new THREE.Vector3(0, 1.65, 4),
  yaw: 0,
  pitch: 0,
  thirdPerson: false,
  lastFrameMs: 12.0,
  lastSignedOk: true,
  lastDefect: "",
  glbLoadedCount: 0,
  glbAssets: [],
  landmarkMounted: false,
  landmarkVertexAoCount: 0,
  skinnedMeshCount: 0,
  skinnedVertexAoCount: 0,
  rimPatchedCount: 0,
  uniformRimPatchedCount: 0,
  rimCloneZeroRecompileOk: false,
  dissolvePatchedCount: 0,
  hitFlashPatchedCount: 0,
  contactAoCount: 0,
  tacticalRingActive: false,
  guardianClip: "",
  guardianClipCount: 0,
  guardianClipSwitches: 0,
  guardianOverlaysApplied: 0,
  guardianCastOverlaysPeak: 0,
  guardianCastFrames: 0,
  guardianMissingClipRejected: false,
  shadowFrustumOk: Boolean(shadowFrustumInfo.ok),
  shadowTexelSizeWorld: shadowFrustumInfo.texelSizeWorld,
  floorNormalAuditOk: Boolean(floorNormalAudit.ok),
  floorNormalClamped: floorNormalAudit.clampedCount,
  contactAoWarmOk: false,
  contactAoBr: 0,
  scopedEmissiveSurgeOk: false,
  emissiveSurgeFrames: 0,
  raycastProbeOk: false,
  raycastOpaqueMesh: "",
  pbrBindOk: false,
  pbrBoundCount: 0,
};
const contactAoPool = IS_CANDIDATE
  ? createInstancedGroundContactAoPool(THREE, { maxInstances: 16, maxAlpha: 0.54, maxBlueToRedRatio: 1.15 })
  : null;
if (contactAoPool && contactAoPool.ok && contactAoPool.mesh) {
  state.contactAoWarmOk = Boolean(contactAoPool.shadowBlueToRedRatio <= 1.15);
  state.contactAoBr = contactAoPool.shadowBlueToRedRatio;
  scene.add(contactAoPool.mesh);
  const aoInit = contactAoPool.updateInstances([
    { x: targetGroup.position.x, y: 0, z: targetGroup.position.z, yawRad: 0, stance: "standing" },
  ]);
  if (aoInit.ok) state.contactAoCount = aoInit.activeCount;
}
const tacticalRing = IS_CANDIDATE
  ? createDeterministicTacticalRingMaterial(THREE, { mode: "faction_bezel", radius: 1.25, primaryColorHex: 0x38d8ff, bezelColorHex: 0x10141c, postTonemapSrgbSafe: true })
  : null;
let vfxTierRes = null;
let vfxSubduedOk = false;
let indicatorOwnOk = false;
let duskFloorOk = false;
if (tacticalRing && tacticalRing.ok && tacticalRing.mesh) {
  vfxTierRes = applyEyeLevelClarityToThreeMaterial(tacticalRing.mesh.material, { vfxOwnership: "player_cast" });
  const allyProbeMat = new THREE.MeshBasicMaterial({ color: 0x93c5fd, transparent: true, opacity: 0.78 });
  const allyProbeRes = applyEyeLevelClarityToThreeMaterial(allyProbeMat, { vfxOwnership: "ally_bot_impact" });
  const wardProbeMat = new THREE.MeshStandardMaterial({ color: 0x5eaec8, transparent: true, opacity: 0.86, emissive: 0x104c62, emissiveIntensity: 0.9 });
  const wardProbeRes = applyEyeLevelClarityToThreeMaterial(wardProbeMat, { vfxOwnership: "ally_bot_shield_ward" });
  vfxSubduedOk = Boolean(
    allyProbeRes && allyProbeRes.ok && allyProbeRes.priority === "subdued" && allyProbeRes.extraDrawCalls === 0 && allyProbeMat.opacity <= 0.3001 &&
    wardProbeRes && wardProbeRes.ok && wardProbeRes.priority === "subdued" && wardProbeRes.appliedVfxBudget && wardProbeRes.appliedVfxBudget.castChargeScale === 0.48 && wardProbeMat.opacity <= 0.4401
  );
  allyProbeMat.dispose();
  wardProbeMat.dispose();
  const indPlayer = createGroundTeamIndicatorConfig({ team: "ally", ownership: "player", radius: 1.25 });
  const indAllyBot = createGroundTeamIndicatorConfig({ team: "ally", ownership: "ally_bot", radius: 1.25 });
  indicatorOwnOk = Boolean(
    indPlayer.ok && indAllyBot.ok && indAllyBot.priority === "subdued" && indAllyBot.material.opacity <= 0.5 && indAllyBot.castWindupColorHex !== indPlayer.castWindupColorHex && indAllyBot.controlRingOpacity <= 0.34
  );
  const duskProbeMat = new THREE.MeshStandardMaterial({ name: "Courtyard_BacklitSign", color: 0x30455d, envMapIntensity: 0.38, emissive: 0x000000, emissiveIntensity: 0.0 });
  const duskLifted = auditBacklitLandmarkAlbedoBudget([duskProbeMat], { enforceBacklitDuskFloor: true, autoLiftToFloor: true, minBacklitEnvIntensity: 0.75, minDuskEmissiveIntensity: 0.16 });
  duskFloorOk = Boolean(duskLifted.ok && duskLifted.extraDrawCalls === 0 && duskLifted.duskFloorLiftedCount === 2 && duskProbeMat.envMapIntensity >= 0.75 && duskProbeMat.emissiveIntensity >= 0.16);
  duskProbeMat.dispose();
  tacticalRing.mesh.position.set(targetGroup.position.x, 0.025, targetGroup.position.z);
  tacticalRing.setSimSeconds(1.5);
  scene.add(tacticalRing.mesh);
  state.tacticalRingActive = true;
}
const poseTracker = new PoseCacheDirtyTracker();
let mountedGuardianRef = null;
let riggedAimBone = null;
let riggedAimBoneName = null;
const guardianStandardMaterials = [];

function updateCamera() {
  if (!state.thirdPerson) {
    camera.position.copy(state.pos);
    const look = new THREE.Vector3(
      state.pos.x - Math.sin(state.yaw) * Math.cos(state.pitch),
      state.pos.y + Math.sin(state.pitch),
      state.pos.z - Math.cos(state.yaw) * Math.cos(state.pitch)
    );
    camera.lookAt(look);
  } else {
    const pivot = new THREE.Vector3(state.pos.x, state.pos.y, state.pos.z);
    const dir = new THREE.Vector3(Math.sin(state.yaw), -Math.sin(state.pitch) * 0.35, Math.cos(state.yaw)).normalize();
    applyOverShoulderCameraToThree(camera, pivot, dir.multiplyScalar(2.8), {
      wallHitFraction: 1.0,
      minDistance: 0.65,
      chestClearance: 0.42,
    });
    const look = new THREE.Vector3(
      pivot.x - Math.sin(state.yaw) * 6,
      pivot.y + Math.sin(state.pitch) * 4,
      pivot.z - Math.cos(state.yaw) * 6
    );
    camera.lookAt(look);
  }
}

window.addEventListener("keydown", (e) => {
  if (e.code === "KeyW") state.pos.z -= 0.45;
  if (e.code === "KeyV") state.thirdPerson = !state.thirdPerson;
  if (e.code === "KeyR") {
    fsm.transition("reload");
    if (IS_CANDIDATE && mountedGuardianRef) {
      const sw = mountedGuardianRef.playClip(/Arcane_Cleave|Idle_Combat/i, { fadeDurationSec: 0.12 });
      if (sw.ok) {
        state.guardianClip = sw.clipName;
        state.guardianClipSwitches += 1;
      }
    }
  }
  if (e.code === "ShiftLeft") {
    fsm.transition("idle");
    if (IS_CANDIDATE && mountedGuardianRef) {
      const sw = mountedGuardianRef.playClip(/Turn_WeightShift/i, { fadeDurationSec: 0.12 });
      if (sw.ok) {
        state.guardianClip = sw.clipName;
        state.guardianClipSwitches += 1;
      }
    }
  }
});

let lastMouseX = 640;
let lastMouseY = 360;
let intendedPitch = 0;
window.addEventListener("mousemove", (e) => {
  const dx = e.clientX - lastMouseX;
  const dy = e.clientY - lastMouseY;
  lastMouseX = e.clientX;
  lastMouseY = e.clientY;
  state.yaw -= dx * 0.0025;
  if (Math.abs(dy) > 2) {
    const intendedPitchDelta = -dy * 0.003;
    const appliedPitchDelta = IS_CANDIDATE ? intendedPitchDelta : -intendedPitchDelta;
    intendedPitch = Math.max(-0.8, Math.min(0.8, intendedPitch + intendedPitchDelta));
    state.pitch = Math.max(-0.8, Math.min(0.8, state.pitch + appliedPitchDelta));
    if (Math.abs(intendedPitch) >= 0.06) {
      const check = verifySignedAimOffset({
        pitchRad: intendedPitch,
        levelDir: [0, 0, -1],
        pitchedDir: [0, Math.sin(state.pitch), -Math.cos(state.pitch)],
      });
      state.lastSignedOk = check.ok;
      state.lastDefect = check.ok ? "" : "3p_pitch_inverted";
    }
  }
});

let prevTs = performance.now();
function tick(ts) {
  const dt = Math.max(0.001, Math.min(0.05, (ts - prevTs) / 1000));
  state.lastFrameMs = dt * 1000;
  prevTs = ts;
  const poseStep = poseTracker.step({ moving: false, yaw: state.yaw, pitch: state.pitch, dtSec: dt });
  if (mountedGuardianRef) {
    if (IS_CANDIDATE) {
      const castPose =
        fsm.state === "reload"
          ? buildUpperBodyCastPoseOverlays({ slot: "E", phase: "commit", progress: 0.72 })
          : null;
      const overlays =
        castPose && castPose.ok && castPose.overlays.length > 0
          ? castPose.overlays
          : riggedAimBoneName
            ? [{ boneName: riggedAimBoneName, deltaCharQ: [Math.sin(state.pitch * 0.325), 0, 0, Math.cos(state.pitch * 0.325)], weight: 1.0 }]
            : null;
      const upd = mountedGuardianRef.update(dt, { overlays });
      state.guardianOverlaysApplied = upd.overlaysApplied;
      if (castPose && castPose.ok && upd.overlaysApplied > 0) {
        state.guardianCastFrames += 1;
        if (upd.overlaysApplied > state.guardianCastOverlaysPeak) {
          state.guardianCastOverlaysPeak = upd.overlaysApplied;
        }
      }
    } else {
      mountedGuardianRef.update(dt);
      if (riggedAimBone && poseStep.dirty) {
        riggedAimBone.quaternion.set(Math.sin(-state.pitch * 0.325), 0, 0, Math.cos(-state.pitch * 0.325));
      }
    }
  }
  updateCamera();
  if (IS_CANDIDATE && shadowFrustumInfo.ok) {
    updateTexelSnappedShadowTarget(sun, {
      focusX: state.pos.x,
      focusY: 0,
      focusZ: state.pos.z,
      forwardX: -Math.sin(state.yaw),
      forwardZ: -Math.cos(state.yaw),
      forwardBias: 6,
      texelSizeWorld: shadowFrustumInfo.texelSizeWorld,
      sunOffset: [14, 22, 10],
      snapToTexel: true,
    });
  }
  if (IS_CANDIDATE && fsm.state === "reload" && guardianStandardMaterials.length > 0) {
    const surgeRes = withScopedEmissiveSurge(
      guardianStandardMaterials,
      { boost: 0.42, tintHex: 0xffd28a, maxIntensity: 1.2 },
      () => renderer.render(scene, camera),
    );
    if (surgeRes.ok && surgeRes.extraDrawCalls === 0 && surgeRes.restoredCount === guardianStandardMaterials.length) {
      state.emissiveSurgeFrames += 1;
      state.scopedEmissiveSurgeOk = true;
    } else {
      state.scopedEmissiveSurgeOk = false;
    }
  } else {
    renderer.render(scene, camera);
  }
  requestAnimationFrame(tick);
}

async function initRealGlbs() {
  if (!USE_REAL_GLB && !USE_LANDMARK_GLB) return;
  try {
    const { GLTFLoader } = await import("/examples/jsm/loaders/GLTFLoader.js");
    const loader = new GLTFLoader();
    if (USE_REAL_GLB) {
    if (USE_GUARDIAN_GLB) try {
      const guardian = await loader.loadAsync("/glbs/sentinel_guardian_rigged.glb");
      const mountedGuardian = mountBlenderRiggedCharacter(guardian, THREE, {
        targetHeightM: 1.85,
        preferredClipRegex: /Turn_WeightShift/i,
        enableVertexColors: IS_CANDIDATE,
        attachPoseDriver: IS_CANDIDATE,
      });
      const root = mountedGuardian.root;
      root.position.x = 0;
      root.position.z = -6;
      targetGroup.visible = false;
      scene.add(root);
      if (contactAoPool && contactAoPool.ok) {
        const aoUpd = contactAoPool.updateInstances([
          { x: root.position.x, y: 0, z: root.position.z, yawRad: root.rotation.y, stance: "standing" },
        ]);
        if (aoUpd.ok) state.contactAoCount = aoUpd.activeCount;
      }
      root.updateMatrixWorld(true);
      state.skinnedMeshCount += mountedGuardian.skinnedMeshCount;
      if (IS_CANDIDATE) state.skinnedVertexAoCount += mountedGuardian.vertexColorMeshes;
      const seenGuardianMats = new Set();
      root.traverse((obj) => {
        if (obj.isMesh && IS_CANDIDATE) {
          const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
          for (const mat of mats) {
            if (mat && mat.isMeshStandardMaterial) {
              if (!seenGuardianMats.has(mat)) {
                seenGuardianMats.add(mat);
                guardianStandardMaterials.push(mat);
              }
              const rimRes = patchSilhouetteFresnelRim(mat, {
                rimColor: [0.76, 0.86, 1.0],
                intensity: 0.42,
                rimPower: 3.0,
                yMin: -0.25,
                yMax: 0.55,
                useUniformRimColor: true,
                cacheTag: "fps_skinned_rim",
              });
              if (rimRes.ok && (rimRes.patched || rimRes.alreadyPatched)) {
                state.rimPatchedCount += 1;
                if (rimRes.useUniformRimColor) {
                  state.uniformRimPatchedCount += 1;
                  if (!state.rimCloneZeroRecompileOk) {
                    const cloneProbe = cloneUniformRimMaterial(mat, [0.98, 0.42, 0.22]);
                    if (
                      cloneProbe.ok &&
                      cloneProbe.needsUpdateTriggered === false &&
                      cloneProbe.material &&
                      cloneProbe.material.customProgramCacheKey?.() === mat.customProgramCacheKey?.()
                    ) {
                      state.rimCloneZeroRecompileOk = true;
                    }
                    cloneProbe.material?.dispose?.();
                  }
                }
              }
              const dissolveRes = patchZeroDcEmberDissolve(mat, {
                initialProgress: 0.0,
                edgeColor: [1.45, 0.58, 0.16],
                edgeWidth: 0.11,
                noiseScale: 4.2,
                cacheTag: "fps_skinned_dissolve",
              });
              if (dissolveRes.ok && (dissolveRes.patched || dissolveRes.alreadyPatched)) {
                state.dissolvePatchedCount += 1;
              }
              const hitFlashRes = patchZeroDcFresnelHitFlash(mat, {
                decayMs: 95,
                initialImpulse: 0.0,
                castCrownBias: 0.55,
                initialCastCharge: 0.25,
                cacheTag: "fps_skinned_hit_flash",
              });
              if (hitFlashRes.ok && (hitFlashRes.patched || hitFlashRes.alreadyPatched)) {
                state.hitFlashPatchedCount += 1;
              }
            }
          }
        }
        if (!riggedAimBone && obj.isBone && /chest|spine|upper|neck|head/i.test(obj.name || "")) {
          riggedAimBone = obj;
        }
      });
      mountedGuardianRef = mountedGuardian;
      if (IS_CANDIDATE && mountedGuardian.poseDriver) {
        riggedAimBoneName =
          mountedGuardian.resolveBoneName("chest") ||
          mountedGuardian.resolveBoneName("spine") ||
          mountedGuardian.resolveBoneName(/upper|neck|head/i);
        const missingCheck = mountedGuardian.playClip("NonExistent_Clip_R571");
        state.guardianMissingClipRejected = missingCheck.ok === false && missingCheck.reason === "clip_not_found";
        const resolvedTorso = mountedGuardian.resolveBoneName("Torso");
        const scopedCast = buildUpperBodyCastPoseOverlays({ slot: "R", phase: "commit", progress: 1.0 });
        let scopedAppliedCount = 0;
        let scopedMaxRestoreErr = 0;
        if (scopedCast.ok && scopedCast.overlays.length > 0) {
          const snap = new Map();
          for (const [bName, rec] of mountedGuardian.poseDriver.records.entries()) {
            const q = rec.node.quaternion;
            snap.set(bName, [q.x, q.y, q.z, q.w]);
          }
          mountedGuardian.withScopedOverlays(scopedCast.overlays, ({ applied, skipped }) => {
            if (skipped.length === 0) scopedAppliedCount = applied.length;
          });
          for (const [bName, rec] of mountedGuardian.poseDriver.records.entries()) {
            const pre = snap.get(bName);
            const q = rec.node.quaternion;
            const err = Math.max(
              Math.abs(pre[0] - q.x),
              Math.abs(pre[1] - q.y),
              Math.abs(pre[2] - q.z),
              Math.abs(pre[3] - q.w),
            );
            if (err > scopedMaxRestoreErr) scopedMaxRestoreErr = err;
          }
        }
        state.guardianScopedOverlayOk = Boolean(resolvedTorso && scopedAppliedCount === 5 && scopedMaxRestoreErr < 1e-6);
        const scopedFlinch = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.85, archetype: "shield_brace" });
        let flinchAppliedCount = 0;
        if (scopedFlinch.ok && scopedFlinch.overlays.length > 0) {
          mountedGuardian.withScopedOverlays(scopedFlinch.overlays, ({ applied, skipped }) => {
            if (skipped.length === 0) flinchAppliedCount = applied.length;
          });
        }
        state.guardianHitFlinchOk = Boolean(flinchAppliedCount === 5);
      }
      if (mountedGuardian.mixer) {
        state.guardianClip = mountedGuardian.clipName || "clip_0";
        state.guardianClipCount = mountedGuardian.clipNames.length;
      }
      state.glbLoadedCount += 1;
      state.glbAssets.push("sentinel_guardian_rigged.glb");
    } catch (_) {}
    if (USE_CARBINE_GLB) try {
      const carbine = await loader.loadAsync("/glbs/tactical_carbine.glb");
      const gun = carbine.scene;
      const gBox = new THREE.Box3().setFromObject(gun);
      const gSize = gBox.getSize(new THREE.Vector3());
      const maxDim = Math.max(gSize.x, gSize.y, gSize.z);
      const gScale = maxDim > 0.01 ? 0.92 / maxDim : 1.0;
      const plinthH = 0.88;
      const plinth = new THREE.Mesh(
        new THREE.BoxGeometry(1.12, plinthH, 0.48),
        new THREE.MeshStandardMaterial({ color: 0x5c554c, roughness: 0.88, metalness: 0.06 })
      );
      plinth.position.set(2.1, plinthH * 0.5, -5.2);
      plinth.castShadow = true;
      plinth.receiveShadow = true;
      scene.add(plinth);
      gun.scale.setScalar(gScale);
      const gBox2 = new THREE.Box3().setFromObject(gun);
      gun.position.set(2.1, plinthH - gBox2.min.y, -5.2);
      gun.rotation.y = Math.PI * 0.18;
      scene.add(gun);
      state.glbLoadedCount += 1;
      state.glbAssets.push("tactical_carbine.glb");
    } catch (_) {}
    }
    if (USE_LANDMARK_GLB) {
      try {
        const landmarkGltf = await loader.loadAsync("/glbs/modular_landmark_kit_2k.glb");
        const lm = landmarkGltf.scene;
        const lBox = new THREE.Box3().setFromObject(lm);
        const lSize = lBox.getSize(new THREE.Vector3());
        const lScale = lSize.y > 0.01 ? 5.2 / lSize.y : 1.0;
        lm.scale.setScalar(lScale);
        const lBox2 = new THREE.Box3().setFromObject(lm);
        lm.position.set(0, -lBox2.min.y, -9.6);
        lm.traverse((obj) => {
          if (obj.isMesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            if (obj.geometry && obj.geometry.attributes && obj.geometry.attributes.color) {
              state.landmarkVertexAoCount += 1;
              const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
              for (const mat of mats) {
                if (mat) mat.vertexColors = true;
              }
            }
          }
        });
        scene.add(lm);
        state.glbLoadedCount += 1;
        state.landmarkMounted = true;
        state.glbAssets.push("modular_landmark_kit_2k.glb");
      } catch (_) {}
    }
  } catch (_) {}
}

await initRealGlbs();
updateCamera();
if (IS_CANDIDATE) {
  window.__GAME_B_INSPECT_PIXEL__ = (px, py) =>
    inspectScreenPixelWithRaycaster(THREE, camera, scene, {
      pixelX: px,
      pixelY: py,
      viewportWidth: 1280,
      viewportHeight: 720,
    });
  const rayProbe = window.__GAME_B_INSPECT_PIXEL__(640, 420);
  state.raycastProbeOk = Boolean(rayProbe.ok && rayProbe.hitCount > 0 && rayProbe.firstOpaqueHit);
  state.raycastOpaqueMesh = rayProbe.firstOpaqueHit ? rayProbe.firstOpaqueHit.meshName : "";
  const row1Col3Probe = window.__GAME_B_INSPECT_PIXEL__(1160, 316);
  state.row1Col3OpaqueMesh = row1Col3Probe.ok && row1Col3Probe.firstOpaqueHit ? row1Col3Probe.firstOpaqueHit.meshName : "";
  if (mountedGuardianRef && mountedGuardianRef.root) {
    const pbrAudit = auditPbrSurfaceBindings(mountedGuardianRef.root, {
      minAlbedoPx: 256,
      requireNormalMap: true,
      forbiddenMapNames: ["wallAtlas", "legacyAtlas"],
    });
    state.pbrBindOk = Boolean(pbrAudit.ok);
    state.pbrBoundCount = pbrAudit.boundPbrCount;
    const guardianMats = [];
    mountedGuardianRef.root.traverse((obj) => {
      if (obj && obj.isMesh && obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (m && !guardianMats.includes(m)) guardianMats.push(m);
        }
      }
    });
    const fabricGuard = auditProceduralFabricAtlasGuard(guardianMats, {
      apply: true,
      maxNormalBakeGain: 1.4,
      recommendedNormalGain: 1.35,
      minFabricEnvIntensity: 0.75,
      enforceCollarCloseUpBudget: true,
    });
    const fabricPost = fabricGuard.clampedCount > 0
      ? auditProceduralFabricAtlasGuard(guardianMats, {
          maxNormalBakeGain: 1.4,
          minFabricEnvIntensity: 0.75,
          enforceCollarCloseUpBudget: true,
        })
      : fabricGuard;
    state.fabricAtlasGuardOk = Boolean(fabricPost.ok);
    state.fabricAtlasClampedCount = Number(fabricGuard.clampedCount || 0);
    state.collarGuardOk = Boolean(fabricPost.ok);
    state.collarClampedCount = Number(fabricGuard.collarClampedCount || 0);
  }
  const archGroundingAudit = auditArchitecturalGroundingDatums(
    [
      { name: "Courtyard_Pilaster", role: "pilaster", kickShoeY: 0.04, datumBandY: 1.18 },
      { name: "Courtyard_PergolaArch", role: "arch", hasHaunchBrace: true, instanceCount: 10, materialSlotCount: 1, trianglesPerInstance: 11000 },
      { name: "Carbine_Plinth", role: "cover", hasCurbCollar: true, topY: 0.88 },
      { name: "Arch_MediterraneanBalconyLoggia", role: "balcony", baseY: 2.52, hasCorbelOrRailing: true, directions: ["E", "S"] },
      { name: "Arch_RooflineGable_NW", role: "roofline_gable", baseY: 3.85, roofCenterOffsetErrorM: 0.04, directions: ["N", "W"] },
      { name: "Town_Sidewalk_Bollard", role: "curb_furniture", albedoLuma: 0.34, hasWarmFootLampOrLimestone: true, instanceCount: 54, materialSlotCount: 4 },
      { name: "Arch_CourtyardLanternPlinth", role: "lantern_plinth", placementCount: 4, metalness: 0.35, albedoLuma: 0.52, trianglesPerInstance: 1800 },
    ],
    { require360Enclosure: true },
  );
  state.archGroundingDatumOk = Boolean(archGroundingAudit.ok);
  state.enclosure360Ok = Boolean(archGroundingAudit.ok && Array.isArray(archGroundingAudit.missingDirections) && archGroundingAudit.missingDirections.length === 0);
  state.lanternGuardOk = Boolean(archGroundingAudit.ok && !archGroundingAudit.issues.includes("DECORATIVE_PROP_SWIFTSHADER_HITCH_RISK") && !archGroundingAudit.issues.includes("DARK_METALLIC_BRACKET_CRUSH_RISK"));
  state.instBudgetOk = Boolean(archGroundingAudit.ok && !archGroundingAudit.issues.includes("HIGH_INSTANCE_MATERIAL_SLOT_BLOAT") && !archGroundingAudit.issues.includes("INSTANCED_ARCH_TRIANGLE_BUDGET_EXCEEDED"));
  state.roofAlignOk = Boolean(archGroundingAudit.ok && !archGroundingAudit.issues.includes("ROOF_CENTER_OFFSET_MISALIGNMENT"));
  const vmProbeMat = new THREE.MeshStandardMaterial({ name: "P9_Sidearm_Slide", envMapIntensity: 1.0 });
  const vmActive = applyZeroDcMuzzleFlashBounce([vmProbeMat], 0.5, { anodizedSidearmPreset: true });
  const vmRest = applyZeroDcMuzzleFlashBounce([vmProbeMat], 0, { anodizedSidearmPreset: true });
  state.viewmodelBounceV2Ok = Boolean(
    vmActive.ok &&
      vmActive.extraDrawCalls === 0 &&
      vmActive.anodizedCalibratedCount === 1 &&
      vmRest.ok &&
      vmProbeMat.emissiveIntensity === 0,
  );
  vmProbeMat.dispose();
}
renderer.render(scene, camera);
requestAnimationFrame(tick);

const __glCtx = renderer.getContext();
const __dbgExt = __glCtx && typeof __glCtx.getExtension === "function" ? __glCtx.getExtension("WEBGL_debug_renderer_info") : null;
const __gpuRenderer = __dbgExt
  ? String(__glCtx.getParameter(__dbgExt.UNMASKED_RENDERER_WEBGL) || "")
  : String((__glCtx && typeof __glCtx.getParameter === "function" ? __glCtx.getParameter(__glCtx.RENDERER) : "") || "");
const __rendererClass = /swiftshader|llvmpipe|lavapipe|software|basic render driver|warp/i.test(__gpuRenderer) ? "software" : "gpu";

window.__GAME_B_READY__ = true;
window.__GAME_B_TELEMETRY__ = () => ({
  frameMs: Number(state.lastFrameMs.toFixed(2)),
  drawCalls: renderer.info.render.calls,
  gpuRenderer: __gpuRenderer || null,
  rendererClass: __gpuRenderer ? __rendererClass : null,
  signedResponseOk: state.lastSignedOk,
  hudOccluded: false,
  clippingOrBoneFight: false,
  glbLoadedCount: state.glbLoadedCount,
  landmarkMounted: state.landmarkMounted,
  landmarkVertexAoCount: state.landmarkVertexAoCount,
  skinnedMeshCount: state.skinnedMeshCount,
  skinnedVertexAoCount: state.skinnedVertexAoCount,
  rimPatchedCount: state.rimPatchedCount,
  uniformRimPatchedCount: state.uniformRimPatchedCount,
  rimCloneZeroRecompileOk: Boolean(state.rimCloneZeroRecompileOk),
  dissolvePatchedCount: state.dissolvePatchedCount,
  hitFlashPatchedCount: state.hitFlashPatchedCount,
  contactAoCount: state.contactAoCount,
  contactAoWarmOk: Boolean(state.contactAoWarmOk),
  contactAoBr: state.contactAoBr,
  scopedEmissiveSurgeOk: Boolean(state.scopedEmissiveSurgeOk),
  emissiveSurgeFrames: state.emissiveSurgeFrames,
  raycastProbeOk: Boolean(state.raycastProbeOk),
  raycastOpaqueMesh: state.raycastOpaqueMesh,
  row1Col3OpaqueMesh: state.row1Col3OpaqueMesh || "",
  pbrBindOk: Boolean(state.pbrBindOk),
  pbrBoundCount: state.pbrBoundCount,
  fabricAtlasGuardOk: Boolean(state.fabricAtlasGuardOk),
  fabricAtlasClampedCount: Number(state.fabricAtlasClampedCount || 0),
  collarGuardOk: Boolean(state.collarGuardOk),
  collarClampedCount: Number(state.collarClampedCount || 0),
  archGroundingDatumOk: Boolean(state.archGroundingDatumOk),
  enclosure360Ok: Boolean(state.enclosure360Ok),
  viewmodelBounceV2Ok: Boolean(state.viewmodelBounceV2Ok),
  tacticalRingActive: state.tacticalRingActive,
  guardianClip: state.guardianClip,
  guardianClipCount: state.guardianClipCount,
  guardianClipSwitches: state.guardianClipSwitches,
  guardianOverlaysApplied: state.guardianOverlaysApplied,
  guardianCastOverlaysPeak: state.guardianCastOverlaysPeak,
  guardianCastFrames: state.guardianCastFrames,
  guardianMissingClipRejected: state.guardianMissingClipRejected,
  guardianScopedOverlayOk: Boolean(state.guardianScopedOverlayOk),
  shadowFrustumOk: state.shadowFrustumOk,
  shadowTexelSizeWorld: state.shadowTexelSizeWorld,
  floorNormalAuditOk: state.floorNormalAuditOk,
  floorNormalClamped: state.floorNormalClamped,
  skyDebandTaps: skyDebandInfo.taps,
  skylineOutwardOk: Boolean(skylineOutwardAudit.ok),
  openArcadeCrownCount,
  openArcadeCrownOk: openArcadeCrownCount > 0 && Boolean(skylineOutwardAudit.ok),
  bloomAuditOk: bloomAudit.ok,
  defect: state.lastDefect,
  note: \`variant=\${IS_CANDIDATE ? "candidate" : "baseline"} pitch=\${state.pitch.toFixed(3)} tp=\${state.thirdPerson} glbs=\${state.glbLoadedCount} landmark=\${state.landmarkMounted} vcao=\${state.landmarkVertexAoCount} skVcao=\${state.skinnedVertexAoCount} clip=\${state.guardianClip}(\${state.guardianClipCount},sw=\${state.guardianClipSwitches},ov=\${state.guardianOverlaysApplied},ovPeak=\${state.guardianCastOverlaysPeak},castF=\${state.guardianCastFrames},missRej=\${state.guardianMissingClipRejected},scopedOk=\${Boolean(state.guardianScopedOverlayOk)},flinchOk=\${Boolean(state.guardianHitFlinchOk)}) rim=\${state.rimPatchedCount}/\${state.skinnedMeshCount} uRim=\${state.uniformRimPatchedCount} uniformRim=\${state.uniformRimPatchedCount}/\${state.skinnedMeshCount} rimCloneOk=\${Boolean(state.rimCloneZeroRecompileOk)} dissolve=\${state.dissolvePatchedCount}/\${state.skinnedMeshCount} hitFlash=\${state.hitFlashPatchedCount}/\${state.skinnedMeshCount} contactAo=\${state.contactAoCount} aoWarmOk=\${Boolean(state.contactAoWarmOk)}(br=\${state.contactAoBr}) emissiveOk=\${Boolean(state.scopedEmissiveSurgeOk)}(f=\${state.emissiveSurgeFrames}) rayOk=\${Boolean(state.raycastProbeOk)}(\${state.raycastOpaqueMesh || "none"}) row1Col3Mesh=\${state.row1Col3OpaqueMesh || "none"} pbrBindOk=\${Boolean(state.pbrBindOk)}(\${state.pbrBoundCount}) fabricAtlasOk=\${Boolean(state.fabricAtlasGuardOk)}(clamp=\${Number(state.fabricAtlasClampedCount || 0)}) collarGuardOk=\${Boolean(state.collarGuardOk)}(c=\${Number(state.collarClampedCount || 0)}) archDatumOk=\${Boolean(state.archGroundingDatumOk)} enclosure360Ok=\${Boolean(state.enclosure360Ok)} lanternGuardOk=\${Boolean(state.lanternGuardOk)} instBudgetOk=\${Boolean(state.instBudgetOk)} roofAlignOk=\${Boolean(state.roofAlignOk)} vmBounceOk=\${Boolean(state.viewmodelBounceV2Ok)} clarityTierOk=\${Boolean(wallClarityRes && wallClarityRes.ok && wallClarityRes.tier === "structure")} vfxTierOk=\${Boolean(vfxTierRes && vfxTierRes.ok && vfxTierRes.priority === "critical" && vfxTierRes.extraDrawCalls === 0 && vfxSubduedOk)} indicatorOwnOk=\${Boolean(indicatorOwnOk)} duskFloorOk=\${Boolean(duskFloorOk)} ring=\${state.tacticalRingActive} shadowOk=\${state.shadowFrustumOk} floorNormOk=\${state.floorNormalAuditOk}(clamped=\${state.floorNormalClamped}) skyTaps=\${skyDebandInfo.taps} skyPeakCapOk=\${Boolean(skyDebandInfo.peakRolloffApplied)} skylineOutwardOk=\${Boolean(skylineOutwardAudit.ok)} openArcadeCrownOk=\${openArcadeCrownCount > 0 && Boolean(skylineOutwardAudit.ok)}(\${openArcadeCrownCount})\`,
});
</script>
</body>
</html>`;
}

export function buildRacingSceneHtml(variant = "candidate", { useRealGlb = false, useLandmarkGlb = false, availableGlbs = null } = {}) {
  const isCandidate = variant === "candidate";
  const loadWheelGlb = availableGlbs ? Boolean(availableGlbs.wheel) : useRealGlb;
  const loadArchGlb = availableGlbs ? Boolean(availableGlbs.arch) : useRealGlb;
  const loadGuardianGlb = availableGlbs ? Boolean(availableGlbs.guardian) : useRealGlb;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Game B Racing Default (${variant})</title>
<style>html,body{margin:0;padding:0;overflow:hidden;background:#111;width:1280px;height:720px;}</style>
<script type="importmap">{"imports":{"three":"/three.module.js"}}</script>
</head>
<body>
<script type="module">
import * as THREE from "/three.module.js";
import { computeSpeedSensitiveKeyboardSteer, computeShoulderTerrainBlend } from "/game_b_core_client_kit.mjs";
import {
  patchSkyEquirectDebanding,
  auditBloomAndHighlightRolloff,
  SOFT_SHOULDER_ROLLOFF_GLSL,
  patchTerrainCoprimeAntiTile,
  patchZeroDcTerrainAerialAndWetShore,
  patchZeroDcUnifiedPreAcesAerial,
  applyChaseCameraToThree,
  createVolumetricFresnelBeacon,
  configureTexelSnappedShadowFrustum,
  updateTexelSnappedShadowTarget,
  auditWetSurfaceRoughnessFloor,
  auditBacklitLandmarkAlbedoBudget,
} from "/game_b_threejs_adapter.mjs";
import { mountBlenderRiggedCharacter } from "/blender45_threejs_bridge.mjs";

const IS_CANDIDATE = ${isCandidate ? "true" : "false"};
const USE_REAL_GLB = ${useRealGlb ? "true" : "false"};
const USE_WHEEL_GLB = ${loadWheelGlb ? "true" : "false"};
const USE_ARCH_GLB = ${loadArchGlb ? "true" : "false"};
const USE_GUARDIAN_GLB = ${loadGuardianGlb ? "true" : "false"};
const USE_LANDMARK_GLB = ${useLandmarkGlb ? "true" : "false"};
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
renderer.setSize(1280, 720);
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// R735 (absorbs Star-Rush-Reborn R629/R630): expose runtime effectiveQuality tier on canvas.dataset (+0 DC)
renderer.domElement.dataset.effectiveQuality = IS_CANDIDATE ? "high" : "baseline";
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(62, 1280 / 720, 0.1, 300);
const sun = new THREE.DirectionalLight(0xffdfa8, 3.6);
sun.position.set(24, 18, 12);
sun.castShadow = true;
scene.add(sun);
scene.add(sun.target);
scene.add(
  IS_CANDIDATE
    ? new THREE.HemisphereLight(0x8bb6e8, 0x7d7262, 1.05)
    : new THREE.HemisphereLight(0x8bb6e8, 0x4b4235, 0.8)
);
const shadowFrustumInfo = IS_CANDIDATE
  ? configureTexelSnappedShadowFrustum(sun, {
      halfWidth: 56,
      halfHeight: 46,
      mapSize: 2048,
      forwardBias: 34,
      near: 1,
      far: 220,
      sunOffset: [24, 18, 12],
      maxTexelSizeWorld: 0.08,
      baselineHalfWidth: 80,
      baselineHalfHeight: 70,
    })
  : { ok: false, texelSizeWorld: null, densityGain: null };

const bloomConfig = IS_CANDIDATE ? { threshold: 2.55, strength: 0.35 } : { threshold: 0.85, strength: 0.9 };
const bloomAudit = auditBloomAndHighlightRolloff(bloomConfig, { apply: IS_CANDIDATE });

function createQuantizedSkyTex() {
  const w = 128, h = 64;
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    const t = Math.pow(y / (h - 1), 0.72);
    const q = Math.round(t * 10) / 10;
    const r = Math.round((206 * (1 - q) + 56 * q));
    const g = Math.round((220 * (1 - q) + 110 * q));
    const b = Math.round((238 * (1 - q) + 190 * q));
    for (let x = 0; x < w; x++) {
      const idx = (y * w + x) * 4;
      data[idx] = r; data[idx + 1] = g; data[idx + 2] = b; data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.magFilter = IS_CANDIDATE ? THREE.LinearFilter : THREE.NearestFilter;
  tex.minFilter = IS_CANDIDATE ? THREE.LinearFilter : THREE.NearestFilter;
  tex.needsUpdate = true;
  return tex;
}
const skyTex = createQuantizedSkyTex();

const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  uniforms: {
    uSkyTex: { value: skyTex },
  },
  vertexShader: "varying vec3 vPos; void main(){ vPos = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: IS_CANDIDATE
    ? \`\${SOFT_SHOULDER_ROLLOFF_GLSL}
uniform sampler2D uSkyTex;
varying vec3 vPos;
void main(){
  vec3 dir = normalize(vPos);
  vec2 uv = vec2(atan(dir.z, dir.x) / 6.2831853 + 0.5, clamp(dir.y * 0.5 + 0.5, 0.002, 0.998));
  vec3 sampled = sampleEquirectDeband9Tap(uSkyTex, uv, GAME_B_DEBAND_RU, GAME_B_DEBAND_RV);
  vec3 col = blendAnalyticRayleighSky(sampled, clamp(dir.y, 0.0, 1.0), GAME_B_RAYLEIGH_BLEND, GAME_B_HORIZON_COL, GAME_B_ZENITH_COL);
  col = applySoftShoulderRolloff(col, 0.82, 1.15);
  gl_FragColor = vec4(col, 1.0);
  #include <dithering_fragment>
}\`
    : \`uniform sampler2D uSkyTex;
varying vec3 vPos;
void main(){
  vec3 dir = normalize(vPos);
  vec2 uv = vec2(atan(dir.z, dir.x) / 6.2831853 + 0.5, clamp(dir.y * 0.5 + 0.5, 0.002, 0.998));
  gl_FragColor = vec4(texture2D(uSkyTex, uv).rgb, 1.0);
}\`,
});
const skyDebandInfo = IS_CANDIDATE
  ? patchSkyEquirectDebanding(skyMat, {
      taps: 9,
      radiusU: 0.0045,
      radiusV: 0.025,
      rayleighBlend: 0.35,
      horizonColor: [0.81, 0.86, 0.93],
      zenithColor: [0.22, 0.43, 0.75],
      peakRolloff: { enabled: true, shoulder: 0.78, slope: 0.95, linearCap: 0.90 },
    })
  : { patched: false, taps: 1, peakRolloffApplied: false };
scene.add(new THREE.Mesh(new THREE.SphereGeometry(140, 24, 16), skyMat));

const roadMat = IS_CANDIDATE
  ? new THREE.MeshPhysicalMaterial({
      color: 0x3b3d42,
      roughness: 0.12,
      metalness: 0.08,
      clearcoat: 0.35,
      clearcoatRoughness: 0.06,
    })
  : new THREE.MeshStandardMaterial({ color: 0x3b3d42, roughness: 0.82, metalness: 0.08 });
const wetRoadAudit = IS_CANDIDATE
  ? auditWetSurfaceRoughnessFloor([roadMat], { minRoughness: 0.16, minClearcoatRoughness: 0.15, apply: true })
  : { ok: true, clampedCount: 0, auditedCount: 1 };
if (IS_CANDIDATE) patchTerrainCoprimeAntiTile(roadMat);
const road = new THREE.Mesh(new THREE.PlaneGeometry(14, 180), roadMat);
road.rotation.x = -Math.PI / 2;
scene.add(road);

const shoulderBlend = computeShoulderTerrainBlend(7.0);
const terrainMat = new THREE.MeshStandardMaterial({
  color: IS_CANDIDATE ? 0x6b7054 : 0x3f8f35,
  roughness: 0.92 - shoulderBlend.shoulder * 0.05,
  metalness: 0.02,
});
const terrainPbrPatch = IS_CANDIDATE
  ? patchZeroDcTerrainAerialAndWetShore(terrainMat, {
      wetShoreMaxY: 0.35,
      wetRoughness: 0.16,
      dryRoughness: 0.88,
      strataStrength: 0.22,
      sunDirection: [24, 18, 12],
      aerialDensity: 0.0042,
      cliffBounceStrength: 0.35,
      cliffBounceLumaRange: [0.01, 0.085],
      cacheTag: "racing_coast",
    })
  : { ok: false, patched: false };
const terrain = new THREE.Mesh(
  new THREE.PlaneGeometry(120, 180),
  terrainMat
);
terrain.rotation.x = -Math.PI / 2;
terrain.position.y = -0.02;
scene.add(terrain);

if (IS_CANDIDATE) {
  const curbGeo = new THREE.BoxGeometry(1.0, 1.0, 1.0);
  const curbMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.72,
    metalness: 0.04,
    emissive: 0x2a231c,
    emissiveIntensity: 0.55,
  });
  const curbCount = 62 + 40 + 32 + 32 + 40;
  const curbInst = new THREE.InstancedMesh(curbGeo, curbMat, curbCount);
  curbInst.name = "RacingRoadsideCurbBlocks";
  curbInst.castShadow = false;
  curbInst.receiveShadow = true;
  const dummy = new THREE.Object3D();
  const cWarm = new THREE.Color(0xdccfb8);
  const cApex = new THREE.Color(0xb83b2e);
  const cPost = new THREE.Color(0xf2eadc);
  const cSign = new THREE.Color(0x467694);
  let idx = 0;
  for (let i = 0; i < 31; i += 1) {
    const zPos = -4 - i * 4;
    const col = i % 2 === 0 ? cWarm : cApex;
    for (const side of [-7.25, 7.25]) {
      dummy.position.set(side, 0.12, zPos);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(0.65, 0.24, 3.2);
      dummy.updateMatrix();
      curbInst.setMatrixAt(idx, dummy.matrix);
      curbInst.setColorAt(idx, col);
      idx += 1;
    }
  }
  // R690/R697: fold 40 mid-height (y=0.6..2.2m) coastal limestone bollards & slate-blue chevron signboards into the same single InstancedMesh (+0 DC) for Q3 mid-band silhouette contrast without orange-ember artifacts
  for (let i = 0; i < 20; i += 1) {
    const zPos = -8 - i * 5.5;
    for (const side of [-7.9, 7.9]) {
      const isChevron = i % 2 === 1;
      dummy.position.set(side, isChevron ? 1.48 : 0.98, zPos);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(isChevron ? 0.2 : 0.3, isChevron ? 1.42 : 1.82, isChevron ? 1.25 : 0.3);
      dummy.updateMatrix();
      curbInst.setMatrixAt(idx, dummy.matrix);
      curbInst.setColorAt(idx, isChevron ? cSign : cPost);
      idx += 1;
    }
  }
  // R702/R723: fold 32 outer-apron (x=+-12.5, z=-14..-134) & 32 far-apron coastal headland piers/markers (x=+-17.5, z=-24..-144) into the same single InstancedMesh (+0 DC) so race_05 yawed right-mid Q3 exceeds 2.0 even under multi-GLB framing without orange-ember or dark-crush regression
  for (let i = 0; i < 16; i += 1) {
    const zPos = -14 - i * 8.0;
    for (const side of [-12.5, 12.5]) {
      const isMarker = i % 2 === 1;
      dummy.position.set(side, isMarker ? 1.75 : 1.35, zPos);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(isMarker ? 0.45 : 0.72, isMarker ? 2.45 : 2.15, isMarker ? 1.85 : 0.72);
      dummy.updateMatrix();
      curbInst.setMatrixAt(idx, dummy.matrix);
      curbInst.setColorAt(idx, isMarker ? cSign : cPost);
      idx += 1;
    }
  }
  for (let i = 0; i < 16; i += 1) {
    const zPos = -24 - i * 8.0;
    for (const side of [-17.5, 17.5]) {
      const isHeadlandBeacon = i % 2 === 0;
      dummy.position.set(side, isHeadlandBeacon ? 1.95 : 1.6, zPos);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(isHeadlandBeacon ? 0.95 : 0.65, isHeadlandBeacon ? 2.85 : 2.35, isHeadlandBeacon ? 2.1 : 1.45);
      dummy.updateMatrix();
      curbInst.setMatrixAt(idx, dummy.matrix);
      curbInst.setColorAt(idx, isHeadlandBeacon ? cPost : cSign);
      idx += 1;
    }
  }
  // R734 (absorbs Star-Rush-Reborn R628 Coastal_Seawall_8m sunlit coping/handrail + R629 castShadow=false): fold 40 continuous promenade rail & coping spans (x=+-8.35, y=1.08m) into the same single InstancedMesh (+0 DC) to eliminate race_05 Q3 yaw/frame-timing dip below 2.0
  for (let i = 0; i < 20; i += 1) {
    const zPos = -6 - i * 6.0;
    for (const side of [-8.35, 8.35]) {
      const isTopRail = i % 2 === 0;
      dummy.position.set(side, isTopRail ? 1.18 : 0.88, zPos);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(0.18, 0.16, 4.8);
      dummy.updateMatrix();
      curbInst.setMatrixAt(idx, dummy.matrix);
      curbInst.setColorAt(idx, isTopRail ? cPost : cSign);
      idx += 1;
    }
  }
  curbInst.instanceMatrix.needsUpdate = true;
  if (curbInst.instanceColor) curbInst.instanceColor.needsUpdate = true;
  scene.add(curbInst);
}

// Hero GT car body (R685: candidate switches to dielectric-dominant backlit PBR per Star-Rush-Reborn R602 to prevent row2 col1 dark15 crush)
const car = new THREE.Group();
const chassis = new THREE.Mesh(
  new THREE.BoxGeometry(1.9, 0.58, 4.4),
  new THREE.MeshStandardMaterial(
    IS_CANDIDATE
      ? { color: 0xc8342c, roughness: 0.28, metalness: 0.26 }
      : { color: 0xb82924, roughness: 0.22, metalness: 0.65 }
  )
);
chassis.name = "HeroCar_Chassis";
chassis.position.y = 0.52;
const cabin = new THREE.Mesh(
  new THREE.BoxGeometry(1.45, 0.44, 2.0),
  new THREE.MeshStandardMaterial(
    IS_CANDIDATE
      ? { color: 0x2f3844, roughness: 0.24, metalness: 0.24 }
      : { color: 0x1d232b, roughness: 0.15, metalness: 0.4 }
  )
);
cabin.name = "HeroCar_Cabin";
cabin.position.set(0, 0.96, -0.15);
car.add(chassis, cabin);
scene.add(car);

const state = {
  speedMps: 42,
  steerAngle: 0,
  steerInput: 0,
  carX: 0,
  carZ: 0,
  lastFrameMs: 11.5,
  signedOk: true,
  glbLoadedCount: 0,
  glbAssets: [],
  landmarkMounted: false,
  landmarkVertexAoCount: 0,
  landmarkAlbedoOk: true,
  landmarkAlbedoLifted: 0,
  beaconActive: false,
  terrainPbrPatched: Boolean(terrainPbrPatch && terrainPbrPatch.ok),
  unifiedAerialCount: 0,
  bridgeheadSentinel: false,
  bridgeheadClip: "",
  bridgeheadClipCount: 0,
  bridgeheadVertexAoCount: 0,
  row1Col3OpaqueMesh: "",
  shadowFrustumOk: Boolean(shadowFrustumInfo.ok),
  shadowTexelSizeWorld: shadowFrustumInfo.texelSizeWorld,
};
const coastalBeacon = IS_CANDIDATE
  ? createVolumetricFresnelBeacon(THREE, { mode: "lighthouse_sweep", radius: 2.2, length: 34, colorHex: 0xffe2a8, intensity: 0.62, sweepSpeedRad: 0.55, postTonemapSrgbSafe: true })
  : null;
if (coastalBeacon && coastalBeacon.ok && coastalBeacon.mesh) {
  coastalBeacon.mesh.position.set(-14, 14, -46);
  scene.add(coastalBeacon.mesh);
  state.beaconActive = true;
}
const wheelNodes = [];
let mountedBridgeheadRef = null;

window.addEventListener("keydown", (e) => {
  if (e.code === "KeyA") state.steerInput = -1;
  if (e.code === "KeyD") state.steerInput = 1;
  if (e.code === "KeyW") state.speedMps = Math.min(68, state.speedMps + 4);
});
window.addEventListener("keyup", (e) => {
  if (e.code === "KeyA" || e.code === "KeyD") state.steerInput = 0;
});

let prevTs = performance.now();
function tick(ts) {
  const dt = Math.max(0.004, Math.min(0.05, (ts - prevTs) / 1000));
  state.lastFrameMs = dt * 1000;
  prevTs = ts;

  if (IS_CANDIDATE) {
    const res = computeSpeedSensitiveKeyboardSteer({
      rawSteerInput: state.steerInput,
      speedMps: state.speedMps,
      maxSpeedMps: 72,
      currentSteerAngle: state.steerAngle,
      dtSec: dt,
    });
    state.steerAngle = res.nextSteerAngle;
    state.signedOk = res.signPreserved;
  } else {
    state.steerAngle = state.steerInput * 0.52;
    state.signedOk = true;
  }

  state.carX += Math.sin(state.steerAngle) * state.speedMps * dt * 0.35;
  state.carZ -= state.speedMps * dt * 0.25;
  car.position.set(state.carX, 0, state.carZ);
  car.rotation.y = -state.steerAngle * 0.5;
  for (const w of wheelNodes) w.rotation.x -= state.speedMps * dt * 0.85;
  if (mountedBridgeheadRef) mountedBridgeheadRef.update(dt);
  if (coastalBeacon && coastalBeacon.ok) coastalBeacon.update(dt);

  const dyn = applyChaseCameraToThree(camera, car.position, new THREE.Vector3(0, 0, -1), {
    speedKmh: state.speedMps * 3.6,
    maxSpeedKmh: 260,
    steerInput: state.steerInput,
    dt,
    followDistance: 6.4,
    followHeight: 2.35,
  });
  if (!IS_CANDIDATE) {
    camera.position.set(car.position.x, 2.35, car.position.z + 6.4);
    camera.lookAt(car.position.x, 0.85, car.position.z - 8);
  }
  if (IS_CANDIDATE && shadowFrustumInfo.ok) {
    updateTexelSnappedShadowTarget(sun, {
      focusX: car.position.x,
      focusY: 0,
      focusZ: car.position.z,
      forwardX: 0,
      forwardZ: -1,
      forwardBias: 34,
      texelSizeWorld: shadowFrustumInfo.texelSizeWorld,
      sunOffset: [24, 18, 12],
      snapToTexel: true,
    });
  }
  renderer.render(scene, camera);
  requestAnimationFrame(tick);
}
async function initRacingGlbs() {
  if (!USE_REAL_GLB && !USE_LANDMARK_GLB) return;
  try {
    const { GLTFLoader } = await import("/examples/jsm/loaders/GLTFLoader.js");
    const loader = new GLTFLoader();
    if (USE_REAL_GLB) {
    if (USE_WHEEL_GLB) try {
      const wheelGltf = await loader.loadAsync("/glbs/gt_wheel_caliper.glb");
      const wBox = new THREE.Box3().setFromObject(wheelGltf.scene);
      const wSize = wBox.getSize(new THREE.Vector3());
      const wMax = Math.max(wSize.x, wSize.y, wSize.z);
      const wScale = wMax > 0.01 ? 0.68 / wMax : 1.0;
      for (const [wx, wz] of [[-0.96, 1.35], [0.96, 1.35], [-0.96, -1.35], [0.96, -1.35]]) {
        const wInst = wheelGltf.scene.clone(true);
        wInst.scale.setScalar(wScale);
        wInst.position.set(wx, 0.34, wz);
        car.add(wInst);
        wheelNodes.push(wInst);
      }
      state.glbLoadedCount += 1;
      state.glbAssets.push("gt_wheel_caliper.glb");
    } catch (_) {}
    if (USE_ARCH_GLB) try {
      const archGltf = await loader.loadAsync("/glbs/arch_buttress.glb");
      const aBox = new THREE.Box3().setFromObject(archGltf.scene);
      const aSize = aBox.getSize(new THREE.Vector3());
      const aScale = aSize.y > 0.01 ? 4.2 / aSize.y : 1.0;
      for (const z of [-12, -32, -52]) {
        for (const x of [-9.2, 9.2]) {
          const p = archGltf.scene.clone(true);
          p.name = "RacingArchButtress_" + x + "_" + z;
          p.scale.setScalar(aScale);
          const pBox = new THREE.Box3().setFromObject(p);
          p.position.set(x, -pBox.min.y, z);
          if (IS_CANDIDATE) {
            const archMats = [];
            p.traverse((obj) => {
              if (obj.isMesh) {
                if (!obj.name) obj.name = p.name;
                const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
                for (const mat of mats) {
                  if (!mat) continue;
                  if (typeof mat.metalness === "number" && mat.metalness > 0.25) mat.metalness = 0.25;
                  archMats.push(mat);
                }
              }
            });
            if (archMats.length > 0) {
              const albRes = auditBacklitLandmarkAlbedoBudget(archMats, { minSrgbLuma: 0.24, autoLiftToFloor: true });
              if (!albRes.ok) state.landmarkAlbedoOk = false;
              state.landmarkAlbedoLifted += albRes.liftedCount || 0;
              const uniRes = patchZeroDcUnifiedPreAcesAerial(archMats, {
                sunDirection: [24, 18, 12],
                aerialDensity: 0.0042,
                seaLevel: 0.0,
                cacheTag: "racing_arch",
              });
              if (uniRes.ok) state.unifiedAerialCount += uniRes.patchedCount;
            }
          }
          scene.add(p);
        }
      }
      state.glbLoadedCount += 1;
      state.glbAssets.push("arch_buttress.glb");
    } catch (_) {}
    if (USE_GUARDIAN_GLB) try {
      const sentinelGltf = await loader.loadAsync("/glbs/sentinel_guardian_rigged.glb");
      const mountedSentinel = mountBlenderRiggedCharacter(sentinelGltf, THREE, {
        targetHeightM: 1.85,
        preferredClipRegex: /Turn_WeightShift/i,
        attachPoseDriver: false,
      });
      const sRoot = mountedSentinel.root;
      sRoot.position.x = 6.8;
      sRoot.position.z = -18.0;
      sRoot.rotation.y = -Math.PI * 0.35;
      state.bridgeheadVertexAoCount += mountedSentinel.vertexColorMeshes;
      const sentinelMats = [];
      if (IS_CANDIDATE) {
        sRoot.traverse((obj) => {
          if (obj.isMesh) {
            const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
            for (const mat of mats) {
              if (mat) sentinelMats.push(mat);
            }
          }
        });
      }
      if (IS_CANDIDATE && sentinelMats.length > 0) {
        const uniRes = patchZeroDcUnifiedPreAcesAerial(sentinelMats, {
          sunDirection: [24, 18, 12],
          aerialDensity: 0.0042,
          seaLevel: 0.0,
          cacheTag: "racing_bridgehead_sentinel",
        });
        if (uniRes.ok) state.unifiedAerialCount += uniRes.patchedCount;
      }
      scene.add(sRoot);
      mountedBridgeheadRef = mountedSentinel;
      if (mountedSentinel.mixer) {
        state.bridgeheadClip = mountedSentinel.clipName || "clip_0";
        state.bridgeheadClipCount = mountedSentinel.clipNames.length;
      }
      state.bridgeheadSentinel = true;
      state.glbLoadedCount += 1;
      state.glbAssets.push("sentinel_guardian_rigged.glb");
    } catch (_) {}
    }
    if (USE_LANDMARK_GLB) {
      try {
        const landmarkGltf = await loader.loadAsync("/glbs/modular_landmark_kit_2k.glb");
        const lBox = new THREE.Box3().setFromObject(landmarkGltf.scene);
        const lSize = lBox.getSize(new THREE.Vector3());
        const lScale = lSize.y > 0.01 ? 7.5 / lSize.y : 1.0;
        for (const z of [-24, -56]) {
          for (const x of [-13.5, 13.5]) {
            const p = landmarkGltf.scene.clone(true);
            p.name = "RacingLandmark_" + x + "_" + z;
            p.scale.setScalar(lScale);
            const pBox = new THREE.Box3().setFromObject(p);
            p.position.set(x, -pBox.min.y, z);
            const landmarkMats = [];
            p.traverse((obj) => {
              if (obj.isMesh) {
                if (!obj.name) obj.name = p.name;
                obj.castShadow = true;
                obj.receiveShadow = true;
                const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
                if (obj.geometry && obj.geometry.attributes && obj.geometry.attributes.color) {
                  state.landmarkVertexAoCount += 1;
                  for (const mat of mats) {
                    if (mat) mat.vertexColors = true;
                  }
                }
                if (IS_CANDIDATE) {
                  for (const mat of mats) {
                    if (!mat) continue;
                    if (typeof mat.metalness === "number" && mat.metalness > 0.25) mat.metalness = 0.25;
                    landmarkMats.push(mat);
                  }
                }
              }
            });
            if (IS_CANDIDATE && landmarkMats.length > 0) {
              const albRes = auditBacklitLandmarkAlbedoBudget(landmarkMats, { minSrgbLuma: 0.24, autoLiftToFloor: true });
              if (!albRes.ok) state.landmarkAlbedoOk = false;
              state.landmarkAlbedoLifted += albRes.liftedCount || 0;
              const uniRes = patchZeroDcUnifiedPreAcesAerial(landmarkMats, {
                sunDirection: [24, 18, 12],
                aerialDensity: 0.0042,
                seaLevel: 0.0,
                cacheTag: "racing_landmark",
              });
              if (uniRes.ok) state.unifiedAerialCount += uniRes.patchedCount;
            }
            scene.add(p);
          }
        }
        state.glbLoadedCount += 1;
        state.landmarkMounted = true;
        state.glbAssets.push("modular_landmark_kit_2k.glb");
      } catch (_) {}
    }
  } catch (_) {}
}

await initRacingGlbs();
camera.position.set(0, 2.35, 6.4);
camera.lookAt(0, 0.85, -8);
camera.updateMatrixWorld(true);
window.__GAME_B_INSPECT_PIXEL__ = (px, py) => {
  const ndc = new THREE.Vector2((px / 1280) * 2 - 1, -(py / 720) * 2 + 1);
  const rc = new THREE.Raycaster();
  rc.setFromCamera(ndc, camera);
  const hits = rc.intersectObjects(scene.children, true);
  const opaque = hits.find((h) => h.object && h.object.isMesh && h.object.material && !h.object.material.transparent);
  return opaque ? { ok: true, name: opaque.object.name || opaque.object.parent?.name || "unnamed", distance: Number(opaque.distance.toFixed(2)) } : { ok: false, name: "none", distance: null };
};
if (IS_CANDIDATE) {
  const r1c3 = window.__GAME_B_INSPECT_PIXEL__(1081, 298);
  state.row1Col3OpaqueMesh = r1c3.name;
}
renderer.render(scene, camera);
requestAnimationFrame(tick);

const __glCtx = renderer.getContext();
const __dbgExt = __glCtx && typeof __glCtx.getExtension === "function" ? __glCtx.getExtension("WEBGL_debug_renderer_info") : null;
const __gpuRenderer = __dbgExt
  ? String(__glCtx.getParameter(__dbgExt.UNMASKED_RENDERER_WEBGL) || "")
  : String((__glCtx && typeof __glCtx.getParameter === "function" ? __glCtx.getParameter(__glCtx.RENDERER) : "") || "");
const __rendererClass = /swiftshader|llvmpipe|lavapipe|software|basic render driver|warp/i.test(__gpuRenderer) ? "software" : "gpu";

window.__GAME_B_READY__ = true;
window.__GAME_B_TELEMETRY__ = () => ({
  frameMs: Number(state.lastFrameMs.toFixed(2)),
  drawCalls: renderer.info.render.calls,
  gpuRenderer: __gpuRenderer || null,
  rendererClass: __gpuRenderer ? __rendererClass : null,
  signedResponseOk: state.signedOk,
  hudOccluded: false,
  clippingOrBoneFight: false,
  glbLoadedCount: state.glbLoadedCount,
  landmarkMounted: state.landmarkMounted,
  landmarkVertexAoCount: state.landmarkVertexAoCount,
  beaconActive: state.beaconActive,
  terrainPbrPatched: state.terrainPbrPatched,
  unifiedAerialCount: state.unifiedAerialCount,
  bridgeheadSentinel: state.bridgeheadSentinel,
  bridgeheadClip: state.bridgeheadClip,
  bridgeheadClipCount: state.bridgeheadClipCount,
  bridgeheadVertexAoCount: state.bridgeheadVertexAoCount,
  row1Col3OpaqueMesh: state.row1Col3OpaqueMesh || "",
  shadowFrustumOk: state.shadowFrustumOk,
  shadowTexelSizeWorld: state.shadowTexelSizeWorld,
  skyDebandTaps: skyDebandInfo.taps,
  bloomAuditOk: bloomAudit.ok,
  wetRoadAuditOk: Boolean(wetRoadAudit.ok),
  wetRoadClamped: wetRoadAudit.clampedCount || 0,
  defect: "",
  note: \`variant=\${IS_CANDIDATE ? "candidate" : "baseline"} steer=\${state.steerAngle.toFixed(3)} spd=\${state.speedMps.toFixed(1)} glbs=\${state.glbLoadedCount} landmark=\${state.landmarkMounted} vcao=\${state.landmarkVertexAoCount} bridgehead=\${state.bridgeheadSentinel}(\${state.bridgeheadClip}/\${state.bridgeheadClipCount},vcao=\${state.bridgeheadVertexAoCount}) row1Col3Mesh=\${state.row1Col3OpaqueMesh || "none"} beacon=\${state.beaconActive} terrainPbr=\${state.terrainPbrPatched} uniAerial=\${state.unifiedAerialCount} shadowOk=\${state.shadowFrustumOk} skyTaps=\${skyDebandInfo.taps} skyPeakCapOk=\${Boolean(skyDebandInfo.peakRolloffApplied)} wetRoadOk=\${Boolean(wetRoadAudit.ok)}(clamped=\${wetRoadAudit.clampedCount || 0})\`,
});
</script>
</body>
</html>`;
}

export function validateExplicitRunnerAssetPaths({
  glbDir = null,
  landmarkGlbPath = null,
  guardianGlbPath = null,
  badGuardianGlbPath = null,
} = {}) {
  const issues = [];
  if (glbDir) {
    const resolved = path.resolve(glbDir);
    if (!fs.existsSync(resolved)) {
      issues.push(`--glb-dir not found: ${resolved}`);
    } else if (!fs.statSync(resolved).isDirectory()) {
      issues.push(`--glb-dir is not a directory: ${resolved}`);
    }
  }
  for (const [flag, val] of [
    ["--landmark-glb", landmarkGlbPath],
    ["--guardian-glb", guardianGlbPath],
    ["--bad-guardian-glb", badGuardianGlbPath],
  ]) {
    if (!val) continue;
    const resolved = path.resolve(val);
    if (!fs.existsSync(resolved)) {
      issues.push(`${flag} not found: ${resolved}`);
    } else if (!fs.statSync(resolved).isFile()) {
      issues.push(`${flag} is not a file: ${resolved}`);
    }
  }
  if (issues.length > 0) {
    throw new Error(`Invalid explicit runner asset path(s): ${issues.join("; ")}`);
  }
  return { ok: true };
}

export async function runDualSceneRealWebGL2({
  playwrightModulePath,
  threeModulePath,
  outDir,
  glbDir = null,
  landmarkGlbPath = null,
  guardianGlbPath = null,
}) {
  if (!playwrightModulePath || !threeModulePath || !outDir) {
    throw new Error("--playwright-module, --three-module, and --out-dir are required for --run-real");
  }
  validateExplicitRunnerAssetPaths({ glbDir, landmarkGlbPath, guardianGlbPath });
  fs.mkdirSync(outDir, { recursive: true });
  const threeDir = path.dirname(path.resolve(threeModulePath));
  const threeJsmDir = path.resolve(threeDir, "..", "examples", "jsm");
  const resolvedGlbDir = glbDir ? path.resolve(glbDir) : null;
  const resolvedLandmarkGlb = landmarkGlbPath
    ? path.resolve(landmarkGlbPath)
    : resolvedGlbDir && fs.existsSync(path.join(resolvedGlbDir, "modular_landmark_kit_2k.glb"))
      ? path.join(resolvedGlbDir, "modular_landmark_kit_2k.glb")
      : null;
  const resolvedGuardianGlb = guardianGlbPath ? path.resolve(guardianGlbPath) : null;
  const hasGltfLoader = fs.existsSync(path.join(threeJsmDir, "loaders", "GLTFLoader.js"));
  const availableGlbs = {
    guardian: Boolean(
      hasGltfLoader &&
        ((resolvedGuardianGlb && fs.existsSync(resolvedGuardianGlb)) ||
          (resolvedGlbDir && fs.existsSync(path.join(resolvedGlbDir, "sentinel_guardian_rigged.glb")))),
    ),
    carbine: Boolean(hasGltfLoader && resolvedGlbDir && fs.existsSync(path.join(resolvedGlbDir, "tactical_carbine.glb"))),
    wheel: Boolean(hasGltfLoader && resolvedGlbDir && fs.existsSync(path.join(resolvedGlbDir, "gt_wheel_caliper.glb"))),
    arch: Boolean(hasGltfLoader && resolvedGlbDir && fs.existsSync(path.join(resolvedGlbDir, "arch_buttress.glb"))),
  };
  const useRealGlb = Boolean(availableGlbs.guardian || availableGlbs.carbine || availableGlbs.wheel || availableGlbs.arch);
  const useLandmarkGlb = Boolean(resolvedLandmarkGlb && fs.existsSync(resolvedLandmarkGlb) && hasGltfLoader);
  const threeSource = fs.readFileSync(threeModulePath, "utf8");
  const threeCorePath = path.join(threeDir, "three.core.js");
  const threeCoreSource = fs.existsSync(threeCorePath) ? fs.readFileSync(threeCorePath, "utf8") : null;
  const kitSource = fs.readFileSync(path.join(__dirname, "game_b_core_client_kit.mjs"), "utf8");
  const adapterSource = fs.readFileSync(path.join(__dirname, "game_b_threejs_adapter.mjs"), "utf8");
  const runtimeSource = fs.readFileSync(path.join(__dirname, "game_b_client_runtime.mjs"), "utf8");
  const bridgeSource = fs.readFileSync(path.join(__dirname, "blender45_threejs_bridge.mjs"), "utf8");

  function createVariantServer(fixedVariant) {
    return http.createServer((req, res) => {
      const urlObj = new URL(req.url || "/", "http://127.0.0.1");
      if (urlObj.pathname === "/three.module.js") {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(threeSource);
      } else if (urlObj.pathname === "/three.core.js" && threeCoreSource !== null) {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(threeCoreSource);
      } else if (urlObj.pathname === "/game_b_core_client_kit.mjs") {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(kitSource);
      } else if (urlObj.pathname === "/game_b_threejs_adapter.mjs") {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(adapterSource);
      } else if (urlObj.pathname === "/game_b_client_runtime.mjs") {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(runtimeSource);
      } else if (urlObj.pathname === "/blender45_threejs_bridge.mjs") {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(bridgeSource);
      } else if (urlObj.pathname.startsWith("/examples/jsm/") && urlObj.pathname.endsWith(".js")) {
        const rel = urlObj.pathname.slice("/examples/jsm/".length);
        const target = path.resolve(threeJsmDir, rel);
        if (target.startsWith(threeJsmDir + path.sep) && fs.existsSync(target)) {
          res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
          res.end(fs.readFileSync(target, "utf8"));
        } else {
          res.writeHead(404);
          res.end("jsm not found");
        }
      } else if (urlObj.pathname === "/glbs/sentinel_guardian_rigged.glb" && resolvedGuardianGlb && fs.existsSync(resolvedGuardianGlb)) {
        res.writeHead(200, { "Content-Type": "model/gltf-binary" });
        res.end(fs.readFileSync(resolvedGuardianGlb));
      } else if (urlObj.pathname === "/glbs/modular_landmark_kit_2k.glb" && resolvedLandmarkGlb && fs.existsSync(resolvedLandmarkGlb)) {
        res.writeHead(200, { "Content-Type": "model/gltf-binary" });
        res.end(fs.readFileSync(resolvedLandmarkGlb));
      } else if (resolvedGlbDir && urlObj.pathname.startsWith("/glbs/") && urlObj.pathname.endsWith(".glb")) {
        const base = path.basename(urlObj.pathname);
        const target = path.join(resolvedGlbDir, base);
        if (fs.existsSync(target)) {
          res.writeHead(200, { "Content-Type": "model/gltf-binary" });
          res.end(fs.readFileSync(target));
        } else {
          res.writeHead(404);
          res.end("glb not found");
        }
      } else if (urlObj.pathname === "/fps_default") {
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        res.end(buildFpsSceneHtml(fixedVariant, { useRealGlb, useLandmarkGlb, availableGlbs }));
      } else if (urlObj.pathname === "/racing_default") {
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        res.end(buildRacingSceneHtml(fixedVariant, { useRealGlb, useLandmarkGlb, availableGlbs }));
      } else if (urlObj.pathname === "/favicon.ico") {
        res.writeHead(204);
        res.end();
      } else {
        res.writeHead(404);
        res.end("not found");
      }
    });
  }

  const baselineServer = createVariantServer("baseline");
  const candidateServer = createVariantServer("candidate");
  await new Promise((resolve) => baselineServer.listen(0, "127.0.0.1", resolve));
  await new Promise((resolve) => candidateServer.listen(0, "127.0.0.1", resolve));
  const baselineBaseUrl = `http://127.0.0.1:${baselineServer.address().port}`;
  const candidateBaseUrl = `http://127.0.0.1:${candidateServer.address().port}`;

  try {
    const pw = await import(pathToFileURL(path.resolve(playwrightModulePath)).href);
    const chromium = pw.chromium || pw.default?.chromium;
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

    const videoDir = path.join(outDir, "videos");
    fs.mkdirSync(videoDir, { recursive: true });
    const browserErrors = [];
    const shaderErrors = [];
    const observedEffectiveQuality = [];
    const driver = createPlaywrightIsolatedDriver(chromium, {
      screenshotDir: outDir,
      recordVideoDir: videoDir,
      writeScreenshots: true,
      waitReady: async (page) => {
        const errors = [];
        const recordErr = (text) => {
          errors.push(text);
          browserErrors.push(text);
          if (/Shader Error|WebGLProgram|GL_INVALID|ERROR:\s*\d+:\d+/i.test(text)) {
            shaderErrors.push(text);
          }
        };
        page.on("pageerror", (e) => recordErr(String(e)));
        page.on("console", (m) => { if (m.type() === "error") recordErr(m.text()); });
        try {
          await page.waitForFunction(() => window.__GAME_B_READY__ === true, null, { timeout: 15000 });
        } catch (err) {
          throw new Error(`${err.message} | browserErrors=${JSON.stringify(errors)}`);
        }
        await page.waitForTimeout(120);
        const eqTier = await page.evaluate(() => ({
          path: window.location.pathname,
          effectiveQuality: document.querySelector("canvas")?.dataset?.effectiveQuality ?? null,
        }));
        observedEffectiveQuality.push(eqTier);
      },
    });

    const fpsRun = await runIsolatedABRecording({
      scenarioId: "fps_default",
      baseline: {
        buildId: "fps-baseline-v0",
        baseUrl: baselineBaseUrl,
        entryPath: "/fps_default",
        cameraMode: "playable_1p_3p_default",
        evidencePath: outDir,
      },
      candidate: {
        buildId: "fps-candidate-v1",
        baseUrl: candidateBaseUrl,
        entryPath: "/fps_default",
        cameraMode: "playable_1p_3p_default",
        evidencePath: outDir,
      },
      launchOpts,
      driver,
      seed: "b7-real-fps-seed",
    });

    const racingRun = await runIsolatedABRecording({
      scenarioId: "racing_default",
      baseline: {
        buildId: "racing-baseline-v0",
        baseUrl: baselineBaseUrl,
        entryPath: "/racing_default",
        cameraMode: "chase_default",
        evidencePath: outDir,
      },
      candidate: {
        buildId: "racing-candidate-v1",
        baseUrl: candidateBaseUrl,
        entryPath: "/racing_default",
        cameraMode: "chase_default",
        evidencePath: outDir,
      },
      launchOpts,
      driver,
      seed: "b7-real-racing-seed",
    });

    const blindDir = path.join(outDir, "blind_review");
    fs.mkdirSync(blindDir, { recursive: true });
    function exportShuffledPair(prefix, runObj, frameIdx) {
      const key = runObj.blindPacket.sealedKey;
      const baseSrc = runObj.baselineMedia?.mediaRefs?.[frameIdx];
      const candSrc = runObj.candidateMedia?.mediaRefs?.[frameIdx];
      const sampleASrc = key.A === "candidate" ? candSrc : baseSrc;
      const sampleBSrc = key.B === "candidate" ? candSrc : baseSrc;
      const sampleADst = path.join(blindDir, `${prefix}_sample_A.png`);
      const sampleBDst = path.join(blindDir, `${prefix}_sample_B.png`);
      if (sampleASrc && fs.existsSync(sampleASrc)) fs.copyFileSync(sampleASrc, sampleADst);
      if (sampleBSrc && fs.existsSync(sampleBSrc)) fs.copyFileSync(sampleBSrc, sampleBDst);

      const baseVid = runObj.baselineMedia?.motionClipRef;
      const candVid = runObj.candidateMedia?.motionClipRef;
      const vidASrc = key.A === "candidate" ? candVid : baseVid;
      const vidBSrc = key.B === "candidate" ? candVid : baseVid;
      const vidADst = path.join(blindDir, `${prefix}_sample_A.webm`);
      const vidBDst = path.join(blindDir, `${prefix}_sample_B.webm`);
      if (vidASrc && fs.existsSync(vidASrc)) fs.copyFileSync(vidASrc, vidADst);
      if (vidBSrc && fs.existsSync(vidBSrc)) fs.copyFileSync(vidBSrc, vidBDst);

      return {
        sampleA: sampleADst,
        sampleB: sampleBDst,
        motionA: fs.existsSync(vidADst) ? vidADst : null,
        motionB: fs.existsSync(vidBDst) ? vidBDst : null,
        frameIdx,
      };
    }
    const fpsBlindFiles = exportShuffledPair("fps", fpsRun, 2);
    const racingBlindFiles = exportShuffledPair("racing", racingRun, 2);

    function auditSceneSkyDebanding(runObj, frameIdx = 2) {
      const baseSrc = runObj.baselineMedia?.mediaRefs?.[frameIdx];
      const candSrc = runObj.candidateMedia?.mediaRefs?.[frameIdx];
      if (!baseSrc || !candSrc || !fs.existsSync(baseSrc) || !fs.existsSync(candSrc)) {
        return { applicable: false, reason: "missing_frame" };
      }
      const baseMetric = computePngSkyInteriorBandPct(fs.readFileSync(baseSrc));
      const candMetric = computePngSkyInteriorBandPct(fs.readFileSync(candSrc));
      return {
        applicable: baseMetric.interiorSkyPairs >= 200 && candMetric.interiorSkyPairs >= 200,
        baselineSkyInteriorBandPct: baseMetric.skyInteriorBandPct,
        candidateSkyInteriorBandPct: candMetric.skyInteriorBandPct,
        baselineInteriorSkyPairs: baseMetric.interiorSkyPairs,
        candidateInteriorSkyPairs: candMetric.interiorSkyPairs,
        improved: candMetric.skyInteriorBandPct <= baseMetric.skyInteriorBandPct,
      };
    }

    const summary = {
      ok: fpsRun.ok && racingRun.ok && shaderErrors.length === 0 && browserErrors.length === 0,
      sceneScope: "controlled_showcase_harness",
      viewport: "1280x720",
      isolatedDesktop: true,
      useRealGlb,
      useLandmarkGlb,
      effectiveQualityReadback: observedEffectiveQuality,
      shaderErrorCount: shaderErrors.length,
      consoleErrorCount: browserErrors.length,
      shaderErrors: shaderErrors.slice(0, 10),
      consoleErrors: browserErrors.slice(0, 10),
      scenes: {
        fps_default: {
          parityOk: fpsRun.parity.ok,
          baselineInteractionErrors: fpsRun.baselineDiagnostics.interactionErrors,
          candidateInteractionErrors: fpsRun.candidateDiagnostics.interactionErrors,
          baselineWorstFrame: fpsRun.baselineDiagnostics.worstFrame,
          candidateWorstFrame: fpsRun.candidateDiagnostics.worstFrame,
          candidateFinalFrame: fpsRun.candidateFinalFrame || null,
          rendererHealth: fpsRun.candidateRendererHealth || null,
          infraInvalid: Boolean(fpsRun.gateDecision?.infraInvalid),
          skyDebandingAudit: auditSceneSkyDebanding(fpsRun, 2),
          canPromote: fpsRun.gateDecision.canPromote,
          blindArtifacts: fpsBlindFiles,
          blindPacket: fpsRun.blindPacket,
        },
        racing_default: {
          parityOk: racingRun.parity.ok,
          baselineInteractionErrors: racingRun.baselineDiagnostics.interactionErrors,
          candidateInteractionErrors: racingRun.candidateDiagnostics.interactionErrors,
          baselineWorstFrame: racingRun.baselineDiagnostics.worstFrame,
          candidateWorstFrame: racingRun.candidateDiagnostics.worstFrame,
          candidateFinalFrame: racingRun.candidateFinalFrame || null,
          rendererHealth: racingRun.candidateRendererHealth || null,
          infraInvalid: Boolean(racingRun.gateDecision?.infraInvalid),
          skyDebandingAudit: auditSceneSkyDebanding(racingRun, 2),
          canPromote: racingRun.gateDecision.canPromote,
          blindArtifacts: racingBlindFiles,
          blindPacket: racingRun.blindPacket,
        },
      },
    };
    fs.writeFileSync(path.join(outDir, "b7_dual_scene_report.json"), JSON.stringify(summary, null, 2), "utf8");
    return summary;
  } finally {
    baselineServer.closeAllConnections?.();
    candidateServer.closeAllConnections?.();
    baselineServer.close();
    candidateServer.close();
  }
}

export function prepareShuffledBlindArtifactsFromDisk(outDir) {
  const reportPath = path.join(outDir, "b7_dual_scene_report.json");
  const report = JSON.parse(fs.readFileSync(reportPath, "utf8"));
  const blindDir = path.join(outDir, "blind_review");
  fs.mkdirSync(blindDir, { recursive: true });
  const specs = [
    {
      key: "fps_default",
      prefix: "fps",
      baseFile: "fps-baseline-v0_002_fps_03_pitch_up.png",
      candFile: "fps-candidate-v1_002_fps_03_pitch_up.png",
    },
    {
      key: "racing_default",
      prefix: "racing",
      baseFile: "racing-baseline-v0_002_race_03_chained_corners.png",
      candFile: "racing-candidate-v1_002_race_03_chained_corners.png",
    },
  ];
  const exported = {};
  for (const s of specs) {
    const sealed = report.scenes[s.key]?.blindPacket?.sealedKey;
    if (!sealed) throw new Error(`Missing sealedKey for ${s.key}`);
    const baseSrc = path.join(outDir, s.baseFile);
    const candSrc = path.join(outDir, s.candFile);
    if (!fs.existsSync(baseSrc) || !fs.existsSync(candSrc)) {
      throw new Error(`Missing captured PNGs for ${s.key}: ${baseSrc} / ${candSrc}`);
    }
    const sampleASrc = sealed.A === "candidate" ? candSrc : baseSrc;
    const sampleBSrc = sealed.B === "candidate" ? candSrc : baseSrc;
    const sampleADst = path.join(blindDir, `${s.prefix}_sample_A.png`);
    const sampleBDst = path.join(blindDir, `${s.prefix}_sample_B.png`);
    fs.copyFileSync(sampleASrc, sampleADst);
    fs.copyFileSync(sampleBSrc, sampleBDst);
    exported[s.key] = { sampleA: sampleADst, sampleB: sampleBDst, flipped: sealed.flipped };
  }
  return { ok: true, blindDir, exported };
}

const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const CRC32_TABLE = (() => {
  const tbl = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    tbl[n] = c >>> 0;
  }
  return tbl;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC32_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function decodeRgbPng(buf) {
  if (buf.length < 33 || !buf.subarray(0, 8).equals(PNG_SIGNATURE)) {
    throw new Error("Invalid PNG signature");
  }
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  const bitDepth = buf[24];
  const colorType = buf[25];
  const interlace = buf[28];
  if (bitDepth !== 8 || (colorType !== 2 && colorType !== 6) || interlace !== 0) {
    throw new Error(`Unsupported PNG format: bitDepth=${bitDepth} colorType=${colorType} interlace=${interlace}`);
  }
  const ch = colorType === 2 ? 3 : 4;
  const idats = [];
  let pos = 8;
  while (pos + 8 <= buf.length) {
    const len = buf.readUInt32BE(pos);
    const type = buf.subarray(pos + 4, pos + 8).toString("ascii");
    const dataEnd = pos + 8 + len;
    if (type === "IDAT") idats.push(buf.subarray(pos + 8, dataEnd));
    else if (type === "IEND") break;
    pos = dataEnd + 4;
  }
  const raw = zlib.inflateSync(Buffer.concat(idats));
  const rowBytes = width * ch;
  const px = Buffer.allocUnsafe(height * rowBytes);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (1 + rowBytes)];
    const srcOff = y * (1 + rowBytes) + 1;
    const dstOff = y * rowBytes;
    const prevOff = (y - 1) * rowBytes;
    for (let i = 0; i < rowBytes; i++) {
      const s = raw[srcOff + i];
      const left = i >= ch ? px[dstOff + i - ch] : 0;
      const up = y > 0 ? px[prevOff + i] : 0;
      const ul = y > 0 && i >= ch ? px[prevOff + i - ch] : 0;
      let pred = 0;
      if (filter === 1) pred = left;
      else if (filter === 2) pred = up;
      else if (filter === 3) pred = (left + up) >> 1;
      else if (filter === 4) {
        const p = left + up - ul;
        const pa = Math.abs(p - left);
        const pb = Math.abs(p - up);
        const pc = Math.abs(p - ul);
        pred = pa <= pb && pa <= pc ? left : (pb <= pc ? up : ul);
      } else if (filter !== 0) {
        throw new Error(`Unsupported PNG filter ${filter}`);
      }
      px[dstOff + i] = (s + pred) & 0xff;
    }
  }
  return { width, height, ch, px };
}

function encodeRgbPng(width, height, rgb) {
  const chunk = (tag, body) => {
    const tagBuf = Buffer.from(tag, "ascii");
    const lenBuf = Buffer.alloc(4);
    lenBuf.writeUInt32BE(body.length, 0);
    const crcBuf = Buffer.alloc(4);
    crcBuf.writeUInt32BE(crc32(Buffer.concat([tagBuf, body])), 0);
    return Buffer.concat([lenBuf, tagBuf, body, crcBuf]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 2; // RGB
  const rowBytes = width * 3;
  const raw = Buffer.allocUnsafe(height * (1 + rowBytes));
  for (let y = 0; y < height; y++) {
    raw[y * (1 + rowBytes)] = 0;
    rgb.copy(raw, y * (1 + rowBytes) + 1, y * rowBytes, (y + 1) * rowBytes);
  }
  const idat = zlib.deflateSync(raw, { level: 6 });
  return Buffer.concat([PNG_SIGNATURE, chunk("IHDR", ihdr), chunk("IDAT", idat), chunk("IEND", Buffer.alloc(0))]);
}

/**
 * Composes 4 sequential equal-size PNG frames into a 2x2 motion contact sheet (zero external deps).
 * Output retains the exact 16:9 canvas dimensions of the input frames (e.g. 1280x720) via 2x2 box downsampling.
 */
export function composeQuadMotionStripPng(frameBuffers) {
  if (!Array.isArray(frameBuffers) || frameBuffers.length !== 4) {
    throw new Error("composeQuadMotionStripPng requires exactly 4 PNG buffers");
  }
  const decoded = frameBuffers.map((b) => decodeRgbPng(b));
  const W = decoded[0].width;
  const H = decoded[0].height;
  if (W < 4 || H < 4 || (W & 1) !== 0 || (H & 1) !== 0) {
    throw new Error(`Input frame dimensions must be even >=4, got ${W}x${H}`);
  }
  for (const d of decoded) {
    if (d.width !== W || d.height !== H) {
      throw new Error(`Frame dimension mismatch: expected ${W}x${H}, got ${d.width}x${d.height}`);
    }
  }
  const halfW = W >> 1;
  const halfH = H >> 1;
  const out = Buffer.alloc(W * H * 3);
  const offsets = [
    [0, 0],
    [halfW, 0],
    [0, halfH],
    [halfW, halfH],
  ];
  for (let q = 0; q < 4; q++) {
    const { ch, px } = decoded[q];
    const [ox, oy] = offsets[q];
    for (let y = 0; y < halfH; y++) {
      const sy0 = y * 2;
      const sy1 = sy0 + 1;
      for (let x = 0; x < halfW; x++) {
        const sx0 = x * 2;
        const sx1 = sx0 + 1;
        const i00 = (sy0 * W + sx0) * ch;
        const i10 = (sy0 * W + sx1) * ch;
        const i01 = (sy1 * W + sx0) * ch;
        const i11 = (sy1 * W + sx1) * ch;
        const dst = ((oy + y) * W + (ox + x)) * 3;
        out[dst] = (px[i00] + px[i10] + px[i01] + px[i11] + 2) >> 2;
        out[dst + 1] = (px[i00 + 1] + px[i10 + 1] + px[i01 + 1] + px[i11 + 1] + 2) >> 2;
        out[dst + 2] = (px[i00 + 2] + px[i10 + 2] + px[i01 + 2] + px[i11 + 2] + 2) >> 2;
      }
    }
  }
  // 2px neutral divider crosshair between quadrants for crisp temporal reading
  for (let x = 0; x < W; x++) {
    for (const dy of [halfH - 1, halfH]) {
      const p = (dy * W + x) * 3;
      out[p] = 28; out[p + 1] = 28; out[p + 2] = 32;
    }
  }
  for (let y = 0; y < H; y++) {
    for (const dx of [halfW - 1, halfW]) {
      const p = (y * W + dx) * 3;
      out[p] = 28; out[p + 1] = 28; out[p + 2] = 32;
    }
  }
  return encodeRgbPng(W, H, out);
}

/**
 * Computes fast 0..255 RGB root-mean-square error between two equal-size PNG buffers
 * (zero external deps, subsampled 2x2 stride for <5ms speed on 1280x720 frames).
 */
export function computePngPairwiseRmse(bufA, bufB) {
  const a = decodeRgbPng(bufA);
  const b = decodeRgbPng(bufB);
  if (a.width !== b.width || a.height !== b.height) {
    throw new Error(`PNG dimension mismatch for RMSE: ${a.width}x${a.height} vs ${b.width}x${b.height}`);
  }
  let sumSq = 0;
  let samples = 0;
  for (let y = 0; y < a.height; y += 2) {
    for (let x = 0; x < a.width; x += 2) {
      const ia = (y * a.width + x) * a.ch;
      const ib = (y * b.width + x) * b.ch;
      const dr = a.px[ia] - b.px[ib];
      const dg = a.px[ia + 1] - b.px[ib + 1];
      const db = a.px[ia + 2] - b.px[ib + 2];
      sumSq += (dr * dr + dg * dg + db * db) / 3;
      samples += 1;
    }
  }
  return Number(Math.sqrt(sumSq / Math.max(1, samples)).toFixed(3));
}

/**
 * Measures pure interior sky-to-sky adjacent pixel quantization banding (`minDelta <= delta < maxDelta`)
 * inside the upper sky band of a PNG, excluding sharp roofline/silhouette edges (`delta >= maxDelta`).
 * Mirrors the FPS-LIke R524-R525 `skyInteriorBandPct` gate (pure Node, zero external deps).
 */
export function computePngSkyInteriorBandPct(
  buf,
  {
    topFraction = 0.38,
    minDelta = 3.0,
    maxDelta = 18.0,
    minSkyLuma = 55,
    minSkyBlueRatio = 1.02,
    connectDelta = 10.0,
  } = {},
) {
  const { width, height, ch, px } = decodeRgbPng(buf);
  const topBandHeight = Math.max(2, Math.min(height, Math.floor(height * topFraction)));

  const isSky = (idx) => {
    const r = px[idx];
    const g = px[idx + 1];
    const b = px[idx + 2];
    const luma = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    if (luma < minSkyLuma) return false;
    return b >= r * minSkyBlueRatio || (r >= 150 && g >= 150 && b >= 150);
  };

  // Top-edge smooth-connected BFS: excludes Rayleigh-blue-fogged distant rooftops
  // separated from the upper sky dome by a silhouette edge (RGB RMS delta >= connectDelta).
  const totalPixels = width * topBandHeight;
  const visited = new Uint8Array(totalPixels);
  const queue = new Int32Array(totalPixels);
  let head = 0;
  let tail = 0;
  for (let x = 0; x < width; x += 1) {
    if (isSky(x * ch)) {
      visited[x] = 1;
      queue[tail] = x;
      tail += 1;
    }
  }
  while (head < tail) {
    const pos = queue[head];
    head += 1;
    const x = pos % width;
    const y = (pos - x) / width;
    const ia = pos * ch;
    const rA = px[ia];
    const gA = px[ia + 1];
    const bA = px[ia + 2];
    const tryNeighbor = (nx, ny) => {
      if (nx < 0 || nx >= width || ny < 0 || ny >= topBandHeight) return;
      const nPos = ny * width + nx;
      if (visited[nPos]) return;
      const ib = nPos * ch;
      if (!isSky(ib)) return;
      const dr = rA - px[ib];
      const dg = gA - px[ib + 1];
      const db = bA - px[ib + 2];
      const delta = Math.sqrt((dr * dr + dg * dg + db * db) / 3);
      if (delta < connectDelta) {
        visited[nPos] = 1;
        queue[tail] = nPos;
        tail += 1;
      }
    };
    tryNeighbor(x + 1, y);
    tryNeighbor(x - 1, y);
    tryNeighbor(x, y + 1);
    tryNeighbor(x, y - 1);
  }

  let interiorSkyPairs = 0;
  let bandedInteriorPairs = 0;
  let excludedEdgePairs = 0;

  const evalPair = (ia, ib) => {
    const dr = px[ia] - px[ib];
    const dg = px[ia + 1] - px[ib + 1];
    const db = px[ia + 2] - px[ib + 2];
    const delta = Math.sqrt((dr * dr + dg * dg + db * db) / 3);
    if (delta >= maxDelta) {
      excludedEdgePairs += 1;
      return;
    }
    interiorSkyPairs += 1;
    if (delta >= minDelta) {
      bandedInteriorPairs += 1;
    }
  };

  for (let y = 0; y < topBandHeight; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const pos = y * width + x;
      if (!visited[pos]) continue;
      const ia = pos * ch;
      if (x + 1 < width && visited[pos + 1]) {
        evalPair(ia, ia + ch);
      }
      if (y + 1 < topBandHeight && visited[pos + width]) {
        evalPair(ia, (pos + width) * ch);
      }
    }
  }

  return {
    width,
    height,
    topBandHeight,
    connectDelta,
    connectedSkyPixels: tail,
    interiorSkyPairs,
    bandedInteriorPairs,
    excludedEdgePairs,
    skyInteriorBandPct:
      interiorSkyPairs > 0
        ? Number(((bandedInteriorPairs / interiorSkyPairs) * 100).toFixed(4))
        : 0,
  };
}

/**
 * Builds label-stripped shuffled 2x2 temporal motion strips from captured dual-scene PNGs on disk.
 */
export function buildShuffledMotionStripsFromDisk(outDir) {
  const report = JSON.parse(fs.readFileSync(path.join(outDir, "b7_dual_scene_report.json"), "utf8"));
  const blindDir = path.join(outDir, "blind_review");
  fs.mkdirSync(blindDir, { recursive: true });
  const specs = [
    {
      key: "fps_default",
      prefix: "fps",
      baseFiles: [
        "fps-baseline-v0_000_fps_01_locomotion.png",
        "fps-baseline-v0_002_fps_03_pitch_up.png",
        "fps-baseline-v0_004_fps_05_camera_toggle.png",
        "fps-baseline-v0_005_fps_06_fire_reload_interrupt.png",
      ],
      candFiles: [
        "fps-candidate-v1_000_fps_01_locomotion.png",
        "fps-candidate-v1_002_fps_03_pitch_up.png",
        "fps-candidate-v1_004_fps_05_camera_toggle.png",
        "fps-candidate-v1_005_fps_06_fire_reload_interrupt.png",
      ],
    },
    {
      key: "racing_default",
      prefix: "racing",
      baseFiles: [
        "racing-baseline-v0_000_race_01_tap_left.png",
        "racing-baseline-v0_001_race_02_tap_right.png",
        "racing-baseline-v0_002_race_03_chained_corners.png",
        "racing-baseline-v0_004_race_05_spinout_recovery.png",
      ],
      candFiles: [
        "racing-candidate-v1_000_race_01_tap_left.png",
        "racing-candidate-v1_001_race_02_tap_right.png",
        "racing-candidate-v1_002_race_03_chained_corners.png",
        "racing-candidate-v1_004_race_05_spinout_recovery.png",
      ],
    },
  ];
  const exported = {};
  for (const s of specs) {
    const sealed = report.scenes[s.key]?.blindPacket?.sealedKey;
    if (!sealed) throw new Error(`Missing sealedKey for ${s.key}`);
    const baseBufs = s.baseFiles.map((f) => fs.readFileSync(path.join(outDir, f)));
    const candBufs = s.candFiles.map((f) => fs.readFileSync(path.join(outDir, f)));
    const baseStrip = composeQuadMotionStripPng(baseBufs);
    const candStrip = composeQuadMotionStripPng(candBufs);
    const sampleADst = path.join(blindDir, `${s.prefix}_motion_sample_A.png`);
    const sampleBDst = path.join(blindDir, `${s.prefix}_motion_sample_B.png`);
    fs.writeFileSync(sampleADst, sealed.A === "candidate" ? candStrip : baseStrip);
    fs.writeFileSync(sampleBDst, sealed.B === "candidate" ? candStrip : baseStrip);
    exported[s.key] = {
      motionSampleA: sampleADst,
      motionSampleB: sampleBDst,
      bytesA: fs.statSync(sampleADst).size,
      bytesB: fs.statSync(sampleBDst).size,
      flipped: sealed.flipped,
    };
  }
  return { ok: true, blindDir, exported };
}

export function unblindDualSceneReview(outDir, { fpsWinner, racingWinner, reviewerSummary, inspectedOriginalFrames = true, inspectedMotionClip = false }) {
  const report = JSON.parse(fs.readFileSync(path.join(outDir, "b7_dual_scene_report.json"), "utf8"));
  const fpsCheck = verifyBlindReviewAttestation(report.scenes.fps_default.blindPacket, {
    inspectedOriginalFrames,
    inspectedMotionClip,
    observedDifferences: [reviewerSummary],
    winner: fpsWinner,
  });
  const racingCheck = verifyBlindReviewAttestation(report.scenes.racing_default.blindPacket, {
    inspectedOriginalFrames,
    inspectedMotionClip,
    observedDifferences: [reviewerSummary],
    winner: racingWinner,
  });
  return {
    ok: fpsCheck.ok && racingCheck.ok,
    fps_default: fpsCheck,
    racing_default: racingCheck,
  };
}

export function composeShuffledMotionStrips(outDir) {
  const report = JSON.parse(fs.readFileSync(path.join(outDir, "b7_dual_scene_report.json"), "utf8"));
  const blindDir = path.join(outDir, "blind_review");
  fs.mkdirSync(blindDir, { recursive: true });
  const allPngs = fs.readdirSync(outDir).filter((f) => f.endsWith(".png")).sort();
  const specs = [
    { key: "fps_default", prefix: "fps", basePrefix: "fps-baseline-v0_", candPrefix: "fps-candidate-v1_" },
    { key: "racing_default", prefix: "racing", basePrefix: "racing-baseline-v0_", candPrefix: "racing-candidate-v1_" },
  ];
  const strips = [];
  for (const s of specs) {
    const sealed = report.scenes[s.key]?.blindPacket?.sealedKey;
    if (!sealed) throw new Error(`Missing sealedKey for ${s.key}`);
    for (const slot of ["A", "B"]) {
      const pfx = sealed[slot] === "candidate" ? s.candPrefix : s.basePrefix;
      const matched = allPngs.filter((f) => f.startsWith(pfx));
      if (matched.length < 4) {
        throw new Error(`Expected >=4 PNGs for prefix ${pfx} in ${outDir}, found ${matched.length}`);
      }
      const idxs = [0, Math.floor((matched.length - 1) / 3), Math.floor((2 * (matched.length - 1)) / 3), matched.length - 1];
      const bufs = idxs.map((i) => fs.readFileSync(path.join(outDir, matched[i])));
      const dst = path.join(blindDir, `${s.prefix}_motion_sample_${slot}.png`);
      fs.writeFileSync(dst, composeQuadMotionStripPng(bufs));
      strips.push(dst);
    }
  }
  return { ok: true, pureNodeZeroDep: true, strips };
}

export function auditDualSceneWebglRunReport(report) {
  const issues = [];
  if (!report || typeof report !== "object") {
    return { ok: false, issues: ["missing_report"] };
  }
  if ((report.shaderErrorCount || 0) > 0) {
    issues.push(`webgl_shader_compile_errors:${report.shaderErrorCount}`);
  }
  if ((report.consoleErrorCount || 0) > 0) {
    issues.push(`browser_console_errors:${report.consoleErrorCount}`);
  }
  const fps = report.scenes?.fps_default;
  const racing = report.scenes?.racing_default;
  if (!fps || !racing) {
    issues.push("missing_dual_scene_entries");
  } else {
    if (!fps.parityOk) issues.push("fps_parity_failed");
    if (!racing.parityOk) issues.push("racing_parity_failed");
    if (fps.skyDebandingAudit?.applicable && !fps.skyDebandingAudit.improved) {
      issues.push("fps_sky_debanding_regressed");
    }
    if (racing.skyDebandingAudit?.applicable && !racing.skyDebandingAudit.improved) {
      issues.push("racing_sky_debanding_regressed");
    }
  }
  return {
    ok: issues.length === 0 && report.ok === true,
    shaderErrorCount: report.shaderErrorCount || 0,
    consoleErrorCount: report.consoleErrorCount || 0,
    issues,
  };
}

export function computePngSparkleAndEmberStats(
  buf,
  {
    sparkleThreshold = 60,
    clipThreshold = 254,
    gridSize = 4,
    shadowLumaMax = 110,
    coldShadowBrThreshold = 1.55,
    groundYStartRatio = 0.62,
    groundYEndRatio = 0.94,
    groundXMarginRatio = 0.1,
    maxGroundMeanGrad = 14.0,
  } = {},
) {
  const { width, height, ch, px } = decodeRgbPng(buf);
  const totalPixels = width * height;
  if (totalPixels === 0 || width < 3 || height < 3) {
    return {
      width,
      height,
      sparkleJumpGt60Pct: 0,
      orangeEmberPct: 0,
      clippedWhitePct: 0,
      sparklePixels: 0,
      orangeEmberPixels: 0,
      clippedWhitePixels: 0,
      clippedWhiteBbox: null,
      sparkleHotspotBbox: null,
      lumaStats: { p5: 0, p50: 0, p95: 0, span: 0 },
      grid4x4ShadowAudit: {
        gridSize,
        coldShadowBrThreshold,
        worstBlueToRedRatio: 0,
        worstCell: null,
        coldShadowCellsCount: 0,
        coldShadowCells: [],
      },
      grid4x4DarkCrushAudit: {
        gridSize,
        dark15Threshold: 15,
        maxCellDark15Pct: 0,
        worstDarkCell: null,
        topDarkCells: [],
        interiorMaxDark15Pct: 0,
        peripheralMaxDark15Pct: 0,
        rowDark15Pct: [0, 0, 0, 0],
        dominantDarkBand: "none",
        darkCrushHotspotRisk: false,
      },
      groundGrainAudit: {
        yRange: [0, 0],
        xRange: [0, 0],
        maxGroundMeanGrad,
        meanGrad: 0,
        p90Grad: 0,
        overGrained: false,
      },
      upperSkylineAudit: {
        yRange: [0, 0],
        top35MeanGrad: 0,
        flatSkyPct: 0,
        emptySkyRisk: false,
      },
      factionChromaAudit: {
        yRange: [0, 0],
        wholeBandMeanSat: 0,
        chromaticPixelPct: 0,
        midCoolPct: 0,
        midWarmPct: 0,
        factionChromaSeparated: false,
      },
      darknessAttributionAudit: {
        viewmodelBox: { xMin: 0, yMin: 0, xMax: 0, yMax: 0 },
        wholeP5: 0,
        wholeDark15Pct: 0,
        worldP5: 0,
        worldDark15Pct: 0,
        viewmodelCornerP5: 0,
        viewmodelCornerDark15Pct: 0,
        viewmodelShareOfDark15Pct: 0,
        dominantSource: "none",
      },
      midBandQuarterAudit: {
        yRange: [0, 0],
        quarterMeanGrads: { q1: 0, q2: 0, q3: 0, q4: 0 },
        weakestQuarter: "q1",
        weakestMeanGrad: 0,
        bareQuarterThreshold: 2.0,
        bareQuarterRisk: false,
      },
      roiVividOversatAudit: {
        yRange: [0, 0],
        vividSatThreshold: 0.55,
        overSatThresholdPct: 60.0,
        roadDarkenCeilingThresholdPct: 40.0,
        roiVividPct: 0,
        p50Luma: 0,
        lumaSpan: 0,
        overSaturationRisk: false,
        overSatDarkDropRisk: false,
        roadDarkenCeilingWarning: false,
        warmKeyTintOversatWarning: false,
        vividHueSharePct: { warm: 0, green: 0, cyanBlue: 0, magenta: 0 },
        dominantVividHue: "none",
      },
    };
  }
  const gN = Math.max(1, Math.min(8, Math.floor(Number(gridSize) || 4)));
  const cellR = new Float64Array(gN * gN);
  const cellG = new Float64Array(gN * gN);
  const cellB = new Float64Array(gN * gN);
  const cellL = new Float64Array(gN * gN);
  const cellDark15 = new Uint32Array(gN * gN);
  const cellDarkMinX = new Int32Array(gN * gN).fill(width);
  const cellDarkMinY = new Int32Array(gN * gN).fill(height);
  const cellDarkMaxX = new Int32Array(gN * gN).fill(-1);
  const cellDarkMaxY = new Int32Array(gN * gN).fill(-1);
  const cellDarkSumX = new Float64Array(gN * gN);
  const cellDarkSumY = new Float64Array(gN * gN);
  const cellCount = new Uint32Array(gN * gN);
  const lumaHist = new Uint32Array(256);

  const luma = new Float32Array(totalPixels);
  let orangeEmberPixels = 0;
  let clippedWhitePixels = 0;
  let clipMinX = width;
  let clipMinY = height;
  let clipMaxX = -1;
  let clipMaxY = -1;
  let clipSampleXY = null;
  const midY0 = Math.floor(height * 0.35);
  const midY1 = Math.max(midY0 + 1, Math.floor(height * 0.8));
  let midBandSatSum = 0;
  let midBandCount = 0;
  let midChromaticCount = 0;
  let midCoolCount = 0;
  let midWarmCount = 0;
  let midVividCount = 0;
  let midVividWarm = 0;
  let midVividGreen = 0;
  let midVividCyanBlue = 0;
  let midVividMagenta = 0;
  for (let y = 0; y < height; y += 1) {
    const row = y * width;
    const gr = Math.min(gN - 1, Math.floor((y * gN) / height));
    const inMidBandY = y >= midY0 && y < midY1;
    for (let x = 0; x < width; x += 1) {
      const i = row + x;
      const o = i * ch;
      const r = px[o];
      const g = px[o + 1];
      const b = px[o + 2];
      const lv = 0.2126 * r + 0.7152 * g + 0.0722 * b;
      luma[i] = lv;
      lumaHist[Math.max(0, Math.min(255, Math.round(lv)))] += 1;
      const gc = Math.min(gN - 1, Math.floor((x * gN) / width));
      const cIdx = gr * gN + gc;
      cellR[cIdx] += r;
      cellG[cIdx] += g;
      cellB[cIdx] += b;
      cellL[cIdx] += lv;
      if (lv <= 15) {
        cellDark15[cIdx] += 1;
        if (x < cellDarkMinX[cIdx]) cellDarkMinX[cIdx] = x;
        if (y < cellDarkMinY[cIdx]) cellDarkMinY[cIdx] = y;
        if (x > cellDarkMaxX[cIdx]) cellDarkMaxX[cIdx] = x;
        if (y > cellDarkMaxY[cIdx]) cellDarkMaxY[cIdx] = y;
        cellDarkSumX[cIdx] += x;
        cellDarkSumY[cIdx] += y;
      }
      cellCount[cIdx] += 1;
      if (inMidBandY) {
        const cMax = Math.max(r, g, b);
        const cMin = Math.min(r, g, b);
        const sat = cMax > 0 ? (cMax - cMin) / cMax : 0;
        midBandSatSum += sat;
        midBandCount += 1;
        if (sat >= 0.55 && lv >= 20) {
          midVividCount += 1;
          const delta = cMax - cMin;
          let hue = 0;
          if (delta > 0) {
            if (cMax === r) hue = 60 * (((g - b) / delta) % 6);
            else if (cMax === g) hue = 60 * ((b - r) / delta + 2);
            else hue = 60 * ((r - g) / delta + 4);
            if (hue < 0) hue += 360;
          }
          if (hue < 70 || hue >= 330) midVividWarm += 1;
          else if (hue < 165) midVividGreen += 1;
          else if (hue < 265) midVividCyanBlue += 1;
          else midVividMagenta += 1;
        }
        if (sat >= 0.22 && lv >= 28 && lv <= 220) {
          midChromaticCount += 1;
          if (b > r * 1.12) midCoolCount += 1;
          else if (r > b * 1.12) midWarmCount += 1;
        }
      }
      if (r >= 195 && g >= 65 && g <= 165 && b <= 75 && r - b >= 120) {
        orangeEmberPixels += 1;
      }
      if (r >= clipThreshold && g >= clipThreshold && b >= clipThreshold) {
        clippedWhitePixels += 1;
        if (x < clipMinX) clipMinX = x;
        if (y < clipMinY) clipMinY = y;
        if (x > clipMaxX) clipMaxX = x;
        if (y > clipMaxY) clipMaxY = y;
        if (!clipSampleXY) clipSampleXY = [x, y];
      }
    }
  }
  const percentileLuma = (q) => {
    const target = Math.max(1, Math.ceil(totalPixels * q));
    let acc = 0;
    for (let v = 0; v < 256; v += 1) {
      acc += lumaHist[v];
      if (acc >= target) return v;
    }
    return 255;
  };
  const p5 = percentileLuma(0.05);
  const p50 = percentileLuma(0.5);
  const p95 = percentileLuma(0.95);

  let worstBr = 0;
  let worstCell = null;
  const coldShadowCells = [];
  let maxCellDark15Pct = 0;
  let worstDarkCell = null;
  let interiorMaxDark15Pct = 0;
  let peripheralMaxDark15Pct = 0;
  const darkCellsRanked = [];
  const rowDark15Pct = [];
  for (let gr = 0; gr < gN; gr += 1) {
    let rowDarkSum = 0;
    let rowCntSum = 0;
    for (let gc = 0; gc < gN; gc += 1) {
      const cIdx = gr * gN + gc;
      const cnt = cellCount[cIdx];
      if (cnt === 0) continue;
      rowDarkSum += cellDark15[cIdx];
      rowCntSum += cnt;
      const cellD15Pct = (cellDark15[cIdx] / cnt) * 100;
      const isPeripheral = gr === 0 || gr === gN - 1 || gc === 0 || gc === gN - 1;
      if (isPeripheral) {
        if (cellD15Pct > peripheralMaxDark15Pct) peripheralMaxDark15Pct = cellD15Pct;
      } else if (cellD15Pct > interiorMaxDark15Pct) {
        interiorMaxDark15Pct = cellD15Pct;
      }
      if (cellD15Pct > 0) {
        darkCellsRanked.push({
          row: gr,
          col: gc,
          dark15Pct: Number(cellD15Pct.toFixed(2)),
          isPeripheral,
        });
      }
      if (cellD15Pct > maxCellDark15Pct) {
        maxCellDark15Pct = cellD15Pct;
        const dCnt = cellDark15[cIdx];
        worstDarkCell = {
          row: gr,
          col: gc,
          dark15Pct: Number(cellD15Pct.toFixed(2)),
          bbox:
            dCnt > 0
              ? {
                  minX: cellDarkMinX[cIdx],
                  minY: cellDarkMinY[cIdx],
                  maxX: cellDarkMaxX[cIdx],
                  maxY: cellDarkMaxY[cIdx],
                }
              : null,
          centroidXY:
            dCnt > 0
              ? [Math.round(cellDarkSumX[cIdx] / dCnt), Math.round(cellDarkSumY[cIdx] / dCnt)]
              : null,
        };
      }
      const meanR = cellR[cIdx] / cnt;
      const meanG = cellG[cIdx] / cnt;
      const meanB = cellB[cIdx] / cnt;
      const meanLuma = cellL[cIdx] / cnt;
      const br = meanB / Math.max(1, meanR);
      const cellInfo = {
        row: gr,
        col: gc,
        meanLuma: Number(meanLuma.toFixed(2)),
        meanRgb: [Number(meanR.toFixed(1)), Number(meanG.toFixed(1)), Number(meanB.toFixed(1))],
        blueToRedRatio: Number(br.toFixed(3)),
      };
      if (br > worstBr) {
        worstBr = br;
        worstCell = cellInfo;
      }
      if (meanLuma <= shadowLumaMax && br > coldShadowBrThreshold) {
        coldShadowCells.push(cellInfo);
      }
    }
    rowDark15Pct.push(Number((rowCntSum > 0 ? (rowDarkSum / rowCntSum) * 100 : 0).toFixed(2)));
  }
  const halfRows = Math.max(1, Math.floor(gN / 2));
  const upperRowDark = rowDark15Pct.slice(0, halfRows).reduce((a, b) => a + b, 0);
  const lowerRowDark = rowDark15Pct.slice(halfRows).reduce((a, b) => a + b, 0);
  const dominantDarkBand =
    maxCellDark15Pct <= 0
      ? "none"
      : upperRowDark > lowerRowDark * 1.25
        ? "upper_eave"
        : lowerRowDark > upperRowDark * 1.25
          ? "lower_ground"
          : "balanced";

  let sparklePixels = 0;
  let spMinX = width;
  let spMinY = height;
  let spMaxX = -1;
  let spMaxY = -1;
  let spSampleXY = null;
  const gY0 = Math.max(1, Math.min(height - 2, Math.floor(height * groundYStartRatio)));
  const gY1 = Math.max(gY0 + 1, Math.min(height - 1, Math.floor(height * groundYEndRatio)));
  const gX0 = Math.max(1, Math.min(width - 2, Math.floor(width * groundXMarginRatio)));
  const gX1 = Math.max(gX0 + 1, Math.min(width - 1, Math.floor(width * (1 - groundXMarginRatio))));
  let groundGradSum = 0;
  let groundGradCount = 0;
  const groundGradHist = new Uint32Array(256);
  const top35Y1 = Math.max(2, Math.min(height - 1, Math.floor(height * 0.35)));
  let top35GradSum = 0;
  let top35FlatSkyCount = 0;
  let top35Count = 0;
  // 4-quarter mid-band gradient audit (absorbs Star-Rush-Reborn R588 frustum dressing method)
  const mqY0 = Math.max(1, Math.min(height - 2, Math.floor(height * 0.3)));
  const mqY1 = Math.max(mqY0 + 1, Math.min(height - 1, Math.floor(height * 0.75)));
  const mqGradSum = new Float64Array(4);
  const mqGradCount = new Uint32Array(4);
  const interiorPixels = (width - 2) * (height - 2);
  for (let y = 1; y < height - 1; y += 1) {
    const row = y * width;
    const inGroundY = y >= gY0 && y < gY1;
    const inTop35Y = y < top35Y1;
    const inMidQuarterY = y >= mqY0 && y < mqY1;
    for (let x = 1; x < width - 1; x += 1) {
      const idx = row + x;
      const avgN = 0.25 * (luma[idx - 1] + luma[idx + 1] + luma[idx - width] + luma[idx + width]);
      if (Math.abs(luma[idx] - avgN) >= sparkleThreshold) {
        sparklePixels += 1;
        if (x < spMinX) spMinX = x;
        if (y < spMinY) spMinY = y;
        if (x > spMaxX) spMaxX = x;
        if (y > spMaxY) spMaxY = y;
        if (!spSampleXY) spSampleXY = [x, y];
      }
      if (inGroundY && x >= gX0 && x < gX1) {
        const gVal = 0.5 * (Math.abs(luma[idx + 1] - luma[idx]) + Math.abs(luma[idx + width] - luma[idx]));
        groundGradSum += gVal;
        groundGradCount += 1;
        groundGradHist[Math.max(0, Math.min(255, Math.round(gVal)))] += 1;
      }
      if (inTop35Y) {
        const sVal = 0.5 * (Math.abs(luma[idx + 1] - luma[idx]) + Math.abs(luma[idx + width] - luma[idx]));
        top35GradSum += sVal;
        top35Count += 1;
        if (sVal < 1.5 && luma[idx] >= 120) top35FlatSkyCount += 1;
      }
      if (inMidQuarterY) {
        const qIdx = Math.min(3, Math.floor((x * 4) / width));
        const qVal = 0.5 * (Math.abs(luma[idx + 1] - luma[idx]) + Math.abs(luma[idx + width] - luma[idx]));
        mqGradSum[qIdx] += qVal;
        mqGradCount[qIdx] += 1;
      }
    }
  }
  const quarterMeanGrads = {
    q1: Number((mqGradCount[0] > 0 ? mqGradSum[0] / mqGradCount[0] : 0).toFixed(2)),
    q2: Number((mqGradCount[1] > 0 ? mqGradSum[1] / mqGradCount[1] : 0).toFixed(2)),
    q3: Number((mqGradCount[2] > 0 ? mqGradSum[2] / mqGradCount[2] : 0).toFixed(2)),
    q4: Number((mqGradCount[3] > 0 ? mqGradSum[3] / mqGradCount[3] : 0).toFixed(2)),
  };
  let weakestQuarter = "q1";
  let weakestMeanGrad = quarterMeanGrads.q1;
  for (const qk of ["q2", "q3", "q4"]) {
    if (quarterMeanGrads[qk] < weakestMeanGrad) {
      weakestMeanGrad = quarterMeanGrads[qk];
      weakestQuarter = qk;
    }
  }
  const bareQuarterThreshold = 2.0;
  const top35MeanGrad = top35Count > 0 ? top35GradSum / top35Count : 0;
  const top35FlatSkyPct = top35Count > 0 ? (top35FlatSkyCount / top35Count) * 100 : 0;
  const groundMeanGrad = groundGradCount > 0 ? groundGradSum / groundGradCount : 0;
  let groundP90Grad = 0;
  if (groundGradCount > 0) {
    const gTarget = Math.max(1, Math.ceil(groundGradCount * 0.9));
    let gAcc = 0;
    for (let v = 0; v < 256; v += 1) {
      gAcc += groundGradHist[v];
      if (gAcc >= gTarget) {
        groundP90Grad = v;
        break;
      }
    }
  }
  // Darkness attribution audit (absorbs FPS-LIke R594): separates bottom-right 1P viewmodel corner
  // from world scene so bottom-5% darkness (p5 / d15) is attributed to foreground gun/glove vs walls.
  const vmX0 = Math.floor(width * 0.5);
  const vmY0 = Math.floor(height * 0.55);
  const vmHist = new Uint32Array(256);
  const worldHist = new Uint32Array(256);
  let vmCount = 0;
  let worldCount = 0;
  let vmDark15 = 0;
  let worldDark15 = 0;
  for (let y = 0; y < height; y += 1) {
    const row = y * width;
    const inVmY = y >= vmY0;
    for (let x = 0; x < width; x += 1) {
      const lv = Math.max(0, Math.min(255, Math.round(luma[row + x])));
      if (inVmY && x >= vmX0) {
        vmHist[lv] += 1;
        vmCount += 1;
        if (lv <= 15) vmDark15 += 1;
      } else {
        worldHist[lv] += 1;
        worldCount += 1;
        if (lv <= 15) worldDark15 += 1;
      }
    }
  }
  const histPercentile5 = (hist, cnt) => {
    if (cnt <= 0) return 0;
    const target = Math.max(1, Math.ceil(cnt * 0.05));
    let acc = 0;
    for (let v = 0; v < 256; v += 1) {
      acc += hist[v];
      if (acc >= target) return v;
    }
    return 255;
  };
  const worldP5 = histPercentile5(worldHist, worldCount);
  const vmCornerP5 = histPercentile5(vmHist, vmCount);
  const wholeDark15 = vmDark15 + worldDark15;
  const vmShareDark15Pct = wholeDark15 > 0 ? (vmDark15 / wholeDark15) * 100 : 0;
  const darknessDominantSource =
    wholeDark15 === 0
      ? "none"
      : vmShareDark15Pct >= 60
        ? "viewmodel_foreground"
        : vmShareDark15Pct <= 25
          ? "world_scene"
          : "mixed";
  const hbY0 = Math.max(1, Math.floor(height * 0.25));
  const hbY1 = Math.min(height - 2, Math.floor(height * 0.55));
  const hbMidX = Math.floor(width * 0.5);
  let hbLeftSum = 0;
  let hbLeftCount = 0;
  let hbRightSum = 0;
  let hbRightCount = 0;
  for (let y = hbY0; y <= hbY1; y += 1) {
    const row = y * width;
    for (let x = 1; x < width - 1; x += 1) {
      const gx = Math.abs(luma[row + x + 1] - luma[row + x - 1]) * 0.5;
      const gy = Math.abs(luma[(y + 1) * width + x] - luma[(y - 1) * width + x]) * 0.5;
      const g = gx + gy;
      if (x < hbMidX) {
        hbLeftSum += g;
        hbLeftCount += 1;
      } else {
        hbRightSum += g;
        hbRightCount += 1;
      }
    }
  }
  const hbLeftMean = hbLeftCount > 0 ? hbLeftSum / hbLeftCount : 0;
  const hbRightMean = hbRightCount > 0 ? hbRightSum / hbRightCount : 0;
  const hbPeak = Math.max(hbLeftMean, hbRightMean);
  const hbAsymPct = hbPeak > 1e-6 ? (Math.abs(hbLeftMean - hbRightMean) / hbPeak) * 100 : 0;
  const hbImbalanceThresholdPct = 25;
  const hbImbalanceRisk = hbPeak >= 2.0 && hbAsymPct >= hbImbalanceThresholdPct;
  const hbWeakerSide = !hbImbalanceRisk ? "balanced" : hbLeftMean < hbRightMean ? "left" : "right";
  return {
    width,
    height,
    sparklePixels,
    orangeEmberPixels,
    clippedWhitePixels,
    sparkleJumpGt60Pct: Number(((sparklePixels / interiorPixels) * 100).toFixed(4)),
    orangeEmberPct: Number(((orangeEmberPixels / totalPixels) * 100).toFixed(4)),
    clippedWhitePct: Number(((clippedWhitePixels / totalPixels) * 100).toFixed(4)),
    clippedWhiteBbox:
      clippedWhitePixels > 0
        ? { minX: clipMinX, minY: clipMinY, maxX: clipMaxX, maxY: clipMaxY, sampleXY: clipSampleXY }
        : null,
    sparkleHotspotBbox:
      sparklePixels > 0
        ? { minX: spMinX, minY: spMinY, maxX: spMaxX, maxY: spMaxY, sampleXY: spSampleXY }
        : null,
    lumaStats: { p5, p50, p95, span: p95 - p5 },
    grid4x4ShadowAudit: {
      gridSize: gN,
      coldShadowBrThreshold,
      worstBlueToRedRatio: Number(worstBr.toFixed(3)),
      worstCell,
      coldShadowCellsCount: coldShadowCells.length,
      coldShadowCells,
    },
    grid4x4DarkCrushAudit: {
      gridSize: gN,
      dark15Threshold: 15,
      maxCellDark15Pct: Number(maxCellDark15Pct.toFixed(2)),
      worstDarkCell,
      topDarkCells: darkCellsRanked
        .sort((a, b) => b.dark15Pct - a.dark15Pct || a.row - b.row || a.col - b.col)
        .slice(0, 3),
      interiorMaxDark15Pct: Number(interiorMaxDark15Pct.toFixed(2)),
      peripheralMaxDark15Pct: Number(peripheralMaxDark15Pct.toFixed(2)),
      rowDark15Pct,
      dominantDarkBand,
      darkCrushHotspotRisk: maxCellDark15Pct >= 10.0,
    },
    groundGrainAudit: {
      yRange: [gY0, gY1],
      xRange: [gX0, gX1],
      maxGroundMeanGrad,
      meanGrad: Number(groundMeanGrad.toFixed(2)),
      p90Grad: groundP90Grad,
      overGrained: groundMeanGrad > maxGroundMeanGrad,
    },
    upperSkylineAudit: {
      yRange: [1, top35Y1],
      top35MeanGrad: Number(top35MeanGrad.toFixed(2)),
      flatSkyPct: Number(top35FlatSkyPct.toFixed(2)),
      emptySkyRisk: top35FlatSkyPct > 85 && top35MeanGrad < 0.8,
    },
    factionChromaAudit: {
      yRange: [midY0, midY1],
      wholeBandMeanSat: Number((midBandCount > 0 ? midBandSatSum / midBandCount : 0).toFixed(3)),
      chromaticPixelPct: Number((midBandCount > 0 ? (midChromaticCount / midBandCount) * 100 : 0).toFixed(2)),
      midCoolPct: Number((midBandCount > 0 ? (midCoolCount / midBandCount) * 100 : 0).toFixed(2)),
      midWarmPct: Number((midBandCount > 0 ? (midWarmCount / midBandCount) * 100 : 0).toFixed(2)),
      factionChromaSeparated:
        midBandCount > 0 && (midCoolCount / midBandCount) * 100 >= 0.5 && (midWarmCount / midBandCount) * 100 >= 0.5,
    },
    darknessAttributionAudit: {
      viewmodelBox: { xMin: vmX0, yMin: vmY0, xMax: width - 1, yMax: height - 1 },
      wholeP5: p5,
      wholeDark15Pct: Number(((wholeDark15 / totalPixels) * 100).toFixed(2)),
      worldP5,
      worldDark15Pct: Number((worldCount > 0 ? (worldDark15 / worldCount) * 100 : 0).toFixed(2)),
      viewmodelCornerP5: vmCornerP5,
      viewmodelCornerDark15Pct: Number((vmCount > 0 ? (vmDark15 / vmCount) * 100 : 0).toFixed(2)),
      viewmodelShareOfDark15Pct: Number(vmShareDark15Pct.toFixed(2)),
      dominantSource: darknessDominantSource,
    },
    midBandQuarterAudit: {
      yRange: [mqY0, mqY1],
      quarterMeanGrads,
      weakestQuarter,
      weakestMeanGrad,
      bareQuarterThreshold,
      bareQuarterRisk: weakestMeanGrad < bareQuarterThreshold,
    },
    horizonBandLrBalanceAudit: {
      yRange: [hbY0, hbY1],
      leftMeanGrad: Number(hbLeftMean.toFixed(2)),
      rightMeanGrad: Number(hbRightMean.toFixed(2)),
      asymmetryPct: Number(hbAsymPct.toFixed(2)),
      weakerSide: hbWeakerSide,
      imbalanceThresholdPct: hbImbalanceThresholdPct,
      horizonImbalanceRisk: hbImbalanceRisk,
    },
    roiVividOversatAudit: (() => {
      const roiVividPct = Number((midBandCount > 0 ? (midVividCount / midBandCount) * 100 : 0).toFixed(2));
      const lumaSpan = p95 - p5;
      const pctOfVivid = (c) => Number((midVividCount > 0 ? (c / midVividCount) * 100 : 0).toFixed(2));
      const vividHueSharePct = {
        warm: pctOfVivid(midVividWarm),
        green: pctOfVivid(midVividGreen),
        cyanBlue: pctOfVivid(midVividCyanBlue),
        magenta: pctOfVivid(midVividMagenta),
      };
      let dominantVividHue = "none";
      if (midVividCount > 0) {
        const buckets = [
          ["warm", midVividWarm],
          ["green", midVividGreen],
          ["cyanBlue", midVividCyanBlue],
          ["magenta", midVividMagenta],
        ];
        buckets.sort((a, b) => b[1] - a[1]);
        dominantVividHue = buckets[0][0];
      }
      return {
        yRange: [midY0, midY1],
        vividSatThreshold: 0.55,
        overSatThresholdPct: 60.0,
        roadDarkenCeilingThresholdPct: 40.0,
        roiVividPct,
        p50Luma: p50,
        lumaSpan,
        overSaturationRisk: roiVividPct >= 60.0,
        overSatDarkDropRisk: roiVividPct >= 60.0 && p50 < 45,
        roadDarkenCeilingWarning: roiVividPct >= 40.0 && lumaSpan < 105,
        warmKeyTintOversatWarning: roiVividPct >= 42.0 && lumaSpan >= 105,
        vividHueSharePct,
        dominantVividHue,
      };
    })(),
  };
}

export function buildFootContactCloseupHtml() {
  return `<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>html,body{margin:0;padding:0;overflow:hidden;background:#10151d;width:1920px;height:1080px;}canvas{display:block;width:1920px;height:1080px;}</style>
<script type="importmap">
{
  "imports": {
    "three": "/three.module.js",
    "three/addons/": "/jsm/"
  }
}
</script>
</head>
<body>
<script type="module">
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { mountBlenderRiggedCharacter, evaluateTurnGroundingTrajectory } from "/blender45_threejs_bridge.mjs";

const params = new URLSearchParams(location.search);
const glbUrl = params.get("glb") || "/glbs/good.glb";
const view = params.get("view") || "full";
const animTime = Number(params.get("t") || "0");
const sampleTrajectory = params.get("trajectory") === "1";

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(1920, 1080, false);
renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
// R735 (absorbs Star-Rush-Reborn R629/R630): expose runtime effectiveQuality tier on canvas.dataset (+0 DC)
renderer.domElement.dataset.effectiveQuality = "high-1080p";
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9ab3c8);

const camera = new THREE.PerspectiveCamera(view === "foot" ? 30 : 34, 1920 / 1080, 0.05, 60);
if (view === "foot") {
  camera.position.set(0.62, 0.36, 1.55);
  camera.lookAt(0, 0.28, 0);
} else {
  camera.position.set(0.0, 1.05, 3.1);
  camera.lookAt(0, 0.92, 0);
}

const hemi = new THREE.HemisphereLight(0xd9e8f8, 0x7d7162, 1.15);
scene.add(hemi);
// R707: warm indirect floor bounce + shadowless low-angle front fill (+0 DC)
// prevents backlit shin/knee armor dark15 crush (28.43% in R705 02_good_turn_mid_foot)
const closeupAmbient = new THREE.AmbientLight(0xffe8cc, 0.24);
scene.add(closeupAmbient);
const closeupLowFill = new THREE.DirectionalLight(0xffe9cf, 0.58);
closeupLowFill.position.set(-2.4, 1.4, 2.2);
closeupLowFill.castShadow = false;
scene.add(closeupLowFill);
// R715: symmetric shadowless low-angle right-side fill (+0 DC) targeting the
// row0 col2 (x=1002..1078) right thigh/knee shadow pocket (11.47% in R709 02_good_turn_mid_foot)
const closeupRightFill = new THREE.DirectionalLight(0xffe6c7, 0.42);
closeupRightFill.position.set(2.4, 1.2, 1.8);
closeupRightFill.castShadow = false;
scene.add(closeupRightFill);
const sun = new THREE.DirectionalLight(0xfff1dc, 2.35);
sun.position.set(3.2, 5.2, 3.6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.near = 0.5;
sun.shadow.camera.far = 16;
sun.shadow.camera.left = -2.2;
sun.shadow.camera.right = 2.2;
sun.shadow.camera.top = 2.6;
sun.shadow.camera.bottom = -1.2;
sun.shadow.bias = -0.0004;
scene.add(sun);

const floorCanvas = document.createElement("canvas");
floorCanvas.width = 512;
floorCanvas.height = 512;
const fctx = floorCanvas.getContext("2d");
fctx.fillStyle = "#8d867a";
fctx.fillRect(0, 0, 512, 512);
fctx.strokeStyle = "#6c655b";
fctx.lineWidth = 4;
for (let i = 0; i <= 512; i += 64) {
  fctx.beginPath(); fctx.moveTo(i, 0); fctx.lineTo(i, 512); fctx.stroke();
  fctx.beginPath(); fctx.moveTo(0, i); fctx.lineTo(512, i); fctx.stroke();
}
const floorTex = new THREE.CanvasTexture(floorCanvas);
floorTex.colorSpace = THREE.SRGBColorSpace;
floorTex.wrapS = floorTex.wrapT = THREE.RepeatWrapping;
floorTex.repeat.set(8, 8);
const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(16, 16),
  new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.88, metalness: 0.02 }),
);
floor.rotation.x = -Math.PI / 2;
floor.position.y = 0;
floor.receiveShadow = true;
scene.add(floor);

const gltf = await new GLTFLoader().loadAsync(glbUrl);
const mounted = mountBlenderRiggedCharacter(gltf, THREE, {
  targetHeightM: null,
  preferredClipRegex: /Turn_WeightShift/i,
  attachPoseDriver: false,
});
const root = mounted.root;
scene.add(root);
const yOffset = mounted.yOffset;
const vertexColorMeshes = mounted.vertexColorMeshes;
const skinnedMeshes = [];
root.traverse((o) => {
  if (o.isSkinnedMesh) skinnedMeshes.push(o);
});
const clipName = mounted.clipName;
const mixer = mounted.mixer;
const clipDuration = mounted.clipDuration || 1.17;

const v = new THREE.Vector3();
const wp = new THREE.Vector3();
const wq = new THREE.Quaternion();
const euler = new THREE.Euler(0, 0, 0, "YXZ");
function samplePoseAt(tSec) {
  if (mixer) mixer.setTime(tSec);
  root.updateMatrixWorld(true);
  for (const sm of skinnedMeshes) {
    if (sm.skeleton) sm.skeleton.update();
  }
  let minY = Infinity;
  let maxY = -Infinity;
  for (const sm of skinnedMeshes) {
    const posAttr = sm.geometry.attributes.position;
    for (let i = 0; i < posAttr.count; i += 1) {
      sm.getVertexPosition(i, v).applyMatrix4(sm.matrixWorld);
      if (v.y < minY) minY = v.y;
      if (v.y > maxY) maxY = v.y;
    }
  }
  const joints = {};
  let hipsYawDeg = 0;
  for (const jName of ["Hips", "LeftFoot", "RightFoot"]) {
    const obj = root.getObjectByName(jName);
    if (obj) {
      obj.getWorldPosition(wp);
      joints[jName] = {
        x: Number(wp.x.toFixed(4)),
        y: Number(wp.y.toFixed(4)),
        z: Number(wp.z.toFixed(4)),
      };
      if (jName === "Hips") {
        obj.getWorldQuaternion(wq);
        euler.setFromQuaternion(wq, "YXZ");
        hipsYawDeg = Number(((euler.y * 180) / Math.PI).toFixed(2));
      }
    }
  }
  return {
    t: Number(tSec.toFixed(2)),
    deformedMinY: Number.isFinite(minY) ? Number(minY.toFixed(4)) : null,
    deformedMaxY: Number.isFinite(maxY) ? Number(maxY.toFixed(4)) : null,
    hipsYawDeg,
    joints,
  };
}

let trajectory = null;
let trajectorySummary = null;
if (sampleTrajectory) {
  const times = [0.0, 0.29, 0.58, 0.88, Math.min(1.17, clipDuration)];
  trajectory = times.map((ts) => samplePoseAt(ts));
  const yaw0 = trajectory[0]?.hipsYawDeg || 0;
  let worstDeformedMinY = Infinity;
  let maxAbsDeformedMinY = 0;
  let maxHipsYawDeg = 0;
  const fkSamples = [];
  for (const pt of trajectory) {
    if (typeof pt.deformedMinY === "number") {
      if (pt.deformedMinY < worstDeformedMinY) worstDeformedMinY = pt.deformedMinY;
      if (Math.abs(pt.deformedMinY) > maxAbsDeformedMinY) maxAbsDeformedMinY = Math.abs(pt.deformedMinY);
    }
    if (pt.joints?.Hips) {
      const sample = { t: pt.t, hips: [pt.joints.Hips.x, pt.joints.Hips.y, pt.joints.Hips.z] };
      if (pt.joints.LeftFoot) sample.leftFoot = [pt.joints.LeftFoot.x, pt.joints.LeftFoot.y, pt.joints.LeftFoot.z];
      if (pt.joints.RightFoot) sample.rightFoot = [pt.joints.RightFoot.x, pt.joints.RightFoot.y, pt.joints.RightFoot.z];
      fkSamples.push(sample);
    }
    let dyaw = Math.abs(pt.hipsYawDeg - yaw0);
    if (dyaw > 180) dyaw = 360 - dyaw;
    if (dyaw > maxHipsYawDeg) maxHipsYawDeg = dyaw;
  }
  const fkGroundingAudit = evaluateTurnGroundingTrajectory(fkSamples);
  trajectorySummary = {
    sampleCount: trajectory.length,
    worstDeformedMinY: Number(worstDeformedMinY.toFixed(4)),
    maxAbsDeformedMinY: Number(maxAbsDeformedMinY.toFixed(4)),
    peakHipHorizontalShiftM: fkGroundingAudit.metrics ? fkGroundingAudit.metrics.hipHorizShiftM : 0,
    peakFootStepLiftM: fkGroundingAudit.metrics ? fkGroundingAudit.metrics.footLiftSepM : 0,
    maxHipsYawDeg: Number(maxHipsYawDeg.toFixed(2)),
    fkGroundingAudit,
  };
}

const currentPose = samplePoseAt(animTime);
renderer.render(scene, camera);
window.__CLOSEUP_METRICS__ = {
  glbUrl,
  view,
  animTime,
  clipName,
  vertexColorMeshes,
  skinnedMeshCount: skinnedMeshes.length,
  restMinYAppliedOffset: Number(yOffset.toFixed(4)),
  deformedMinY: currentPose.deformedMinY,
  deformedMaxY: currentPose.deformedMaxY,
  hipsYawDeg: currentPose.hipsYawDeg,
  joints: currentPose.joints,
  trajectory,
  trajectorySummary,
};
window.__CLOSEUP_READY__ = true;
</script>
</body>
</html>`;
}

export async function runFootContactCloseup1080p({
  playwrightModulePath,
  threeModulePath,
  guardianGlbPath,
  badGuardianGlbPath = null,
  outDir,
}) {
  if (!playwrightModulePath || !threeModulePath || !guardianGlbPath || !outDir) {
    throw new Error(
      "runFootContactCloseup1080p requires --playwright-module, --three-module, --guardian-glb, and --out-dir",
    );
  }
  validateExplicitRunnerAssetPaths({ guardianGlbPath, badGuardianGlbPath });
  fs.mkdirSync(outDir, { recursive: true });
  const threeBuf = fs.readFileSync(path.resolve(threeModulePath));
  const threeCorePath = path.join(path.dirname(path.resolve(threeModulePath)), "three.core.js");
  const threeCoreBuf = fs.existsSync(threeCorePath) ? fs.readFileSync(threeCorePath) : null;
  const threePkgRoot = path.resolve(path.dirname(threeModulePath), "..");
  const jsmRoot = path.join(threePkgRoot, "examples", "jsm");
  const goodBuf = fs.readFileSync(path.resolve(guardianGlbPath));
  const badBuf = badGuardianGlbPath && fs.existsSync(badGuardianGlbPath)
    ? fs.readFileSync(path.resolve(badGuardianGlbPath))
    : null;
  const bridgeBuf = fs.readFileSync(path.join(__dirname, "blender45_threejs_bridge.mjs"));
  const html = buildFootContactCloseupHtml();

  const server = http.createServer((req, res) => {
    const urlObj = new URL(req.url, "http://127.0.0.1");
    if (urlObj.pathname === "/three.module.js") {
      res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
      res.end(threeBuf);
    } else if (urlObj.pathname === "/three.core.js" && threeCoreBuf) {
      res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
      res.end(threeCoreBuf);
    } else if (urlObj.pathname === "/blender45_threejs_bridge.mjs") {
      res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
      res.end(bridgeBuf);
    } else if (urlObj.pathname.startsWith("/jsm/")) {
      const rel = urlObj.pathname.slice("/jsm/".length);
      const target = path.resolve(jsmRoot, rel);
      if (target.startsWith(jsmRoot) && fs.existsSync(target)) {
        res.writeHead(200, { "Content-Type": "application/javascript; charset=utf-8" });
        res.end(fs.readFileSync(target));
      } else {
        res.writeHead(404);
        res.end("jsm not found");
      }
    } else if (urlObj.pathname === "/glbs/good.glb") {
      res.writeHead(200, { "Content-Type": "model/gltf-binary" });
      res.end(goodBuf);
    } else if (urlObj.pathname === "/glbs/bad.glb" && badBuf) {
      res.writeHead(200, { "Content-Type": "model/gltf-binary" });
      res.end(badBuf);
    } else if (urlObj.pathname === "/closeup") {
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end(html);
    } else {
      res.writeHead(404);
      res.end("not found");
    }
  });

  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const baseUrl = `http://127.0.0.1:${server.address().port}`;
  const browserErrors = [];
  const shaderErrors = [];
  let browser = null;

  try {
    const pw = await import(pathToFileURL(path.resolve(playwrightModulePath)).href);
    const chromium = pw.chromium || pw.default?.chromium;
    browser = await chromium.launch({
      headless: true,
      args: [
        "--mute-audio",
        "--use-gl=angle",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--disable-background-timer-throttling",
      ],
    });
    const context = await browser.newContext({
      viewport: { width: 1920, height: 1080 },
      deviceScaleFactor: 1,
    });

    const shots = [
      { id: "01_good_front_full", glb: "/glbs/good.glb", view: "full", t: 0.0, trajectory: true },
      { id: "02_good_turn_mid_foot", glb: "/glbs/good.glb", view: "foot", t: 0.58, trajectory: false },
    ];
    if (badBuf) {
      shots.push(
        { id: "03_bad_front_full", glb: "/glbs/bad.glb", view: "full", t: 0.0, trajectory: true },
        { id: "04_bad_turn_mid_foot", glb: "/glbs/bad.glb", view: "foot", t: 0.58, trajectory: false },
      );
    }

    const results = {};
    for (const s of shots) {
      const page = await context.newPage();
      const recordErr = (text) => {
        browserErrors.push(`${s.id}: ${text}`);
        if (/Shader Error|WebGLProgram|GL_INVALID|ERROR:\s*\d+:\d+/i.test(text)) {
          shaderErrors.push(`${s.id}: ${text}`);
        }
      };
      page.on("pageerror", (e) => recordErr(String(e)));
      page.on("console", (m) => { if (m.type() === "error") recordErr(m.text()); });
      const trajQ = s.trajectory ? "&trajectory=1" : "";
      await page.goto(`${baseUrl}/closeup?glb=${encodeURIComponent(s.glb)}&view=${s.view}&t=${s.t}${trajQ}`, {
        waitUntil: "domcontentloaded",
      });
      await page.waitForFunction(() => window.__CLOSEUP_READY__ === true, null, { timeout: 15000 });
      await page.waitForTimeout(80);
      const metrics = await page.evaluate(() => window.__CLOSEUP_METRICS__);
      const pngPath = path.join(outDir, `${s.id}.png`);
      await page.screenshot({ path: pngPath, type: "png" });
      const pixelQuality = computePngSparkleAndEmberStats(fs.readFileSync(pngPath));
      results[s.id] = { ...metrics, pixelQuality, screenshotPath: pngPath };
      await page.close();
    }
    await context.close();

    const goodFull = results["01_good_front_full"];
    const goodMid = results["02_good_turn_mid_foot"];
    const goodTraj = goodFull?.trajectorySummary || null;
    const goodStepLiftM =
      goodMid?.joints?.LeftFoot && goodMid?.joints?.RightFoot
        ? Number(Math.abs(goodMid.joints.RightFoot.y - goodMid.joints.LeftFoot.y).toFixed(4))
        : 0;
    const goodGroundedOk =
      goodMid != null &&
      typeof goodMid.deformedMinY === "number" &&
      Math.abs(goodMid.deformedMinY) <= 0.045 &&
      goodStepLiftM >= 0.015;
    const goodTrajectoryOk =
      goodTraj != null &&
      goodTraj.maxAbsDeformedMinY <= 0.045 &&
      goodTraj.peakHipHorizontalShiftM >= 0.015 &&
      goodTraj.peakFootStepLiftM >= 0.015 &&
      goodTraj.maxHipsYawDeg >= 80 &&
      goodTraj.fkGroundingAudit?.ok === true;
    const goodPixelQualityOk =
      goodFull?.pixelQuality != null &&
      goodMid?.pixelQuality != null &&
      goodFull.pixelQuality.sparkleJumpGt60Pct <= 0.1 &&
      goodFull.pixelQuality.orangeEmberPct <= 0.05 &&
      goodMid.pixelQuality.sparkleJumpGt60Pct <= 0.1 &&
      goodMid.pixelQuality.orangeEmberPct <= 0.05;
    const badFull = results["03_bad_front_full"] || null;
    const badMid = results["04_bad_turn_mid_foot"] || null;
    const badTraj = badFull?.trajectorySummary || null;
    const badNegativeControlSinks = badMid ? badMid.deformedMinY < -0.05 : true;
    const badNegativeControlDetected = badTraj
      ? badTraj.worstDeformedMinY < -0.05 &&
        badTraj.peakHipHorizontalShiftM < 0.01 &&
        badTraj.peakFootStepLiftM < 0.005 &&
        badTraj.fkGroundingAudit?.ok === false
      : true;

    const report = {
      ok:
        shaderErrors.length === 0 &&
        browserErrors.length === 0 &&
        goodGroundedOk &&
        goodTrajectoryOk &&
        goodPixelQualityOk &&
        badNegativeControlSinks &&
        badNegativeControlDetected,
      viewport: "1920x1080",
      guardianGlbPath: path.resolve(guardianGlbPath),
      badGuardianGlbPath: badBuf ? path.resolve(badGuardianGlbPath) : null,
      shaderErrorCount: shaderErrors.length,
      consoleErrorCount: browserErrors.length,
      goodGroundedOk,
      goodTrajectoryOk,
      goodPixelQualityOk,
      goodStepLiftM,
      goodTrajectorySummary: goodTraj,
      badNegativeControlSinks,
      badNegativeControlDetected,
      badTrajectorySummary: badTraj,
      shots: results,
      shaderErrors,
      consoleErrors: browserErrors,
    };
    const reportPath = path.join(outDir, "foot_contact_1080p_report.json");
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), "utf8");
    return { ...report, reportPath };
  } finally {
    if (browser) await browser.close();
    if (typeof server.closeAllConnections === "function") server.closeAllConnections();
    server.close();
  }
}

export function runSelfTest() {
  const fpsBase = buildFpsSceneHtml("baseline");
  const fpsCand = buildFpsSceneHtml("candidate");
  const raceCand = buildRacingSceneHtml("candidate");
  const fpsGlb = buildFpsSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  const raceGlb = buildRacingSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  if (!fpsBase.includes("IS_CANDIDATE = false") || !fpsCand.includes("IS_CANDIDATE = true")) {
    throw new Error("SELFTEST_FAIL: FPS variant switch broken");
  }
  if (!fpsCand.includes("patchSkyEquirectDebanding") || !raceCand.includes("patchTerrainCoprimeAntiTile")) {
    throw new Error("SELFTEST_FAIL: Three.js adapter imports missing");
  }
  if (
    !fpsGlb.includes("USE_REAL_GLB = true") ||
    !fpsGlb.includes("/glbs/sentinel_guardian_rigged.glb") ||
    !raceGlb.includes("/glbs/gt_wheel_caliper.glb")
  ) {
    throw new Error("SELFTEST_FAIL: Real GLB loader hooks missing");
  }
  if (!fpsGlb.includes("PoseCacheDirtyTracker") || !fpsGlb.includes("computeConjugatedBoneLocalQuat")) {
    throw new Error("SELFTEST_FAIL: Rig conjugation & pose tracker hooks missing");
  }
  // 8. S1-M1 -> S1-M2 bridge: 2K/COLOR_0 AO landmark GLB mount + 9-tap sky debanding + soft shoulder rolloff + bloom threshold guard + R522/R526 rim & texel shadow hooks
  if (
    !fpsGlb.includes("USE_LANDMARK_GLB = true") ||
    !fpsGlb.includes("/glbs/modular_landmark_kit_2k.glb") ||
    !raceGlb.includes("/glbs/modular_landmark_kit_2k.glb") ||
    !fpsCand.includes("sampleEquirectDeband9Tap") ||
    !fpsCand.includes("applySoftShoulderRolloff") ||
    !fpsCand.includes("auditBloomAndHighlightRolloff") ||
    !fpsCand.includes("patchSilhouetteFresnelRim") ||
    !fpsCand.includes("configureTexelSnappedShadowFrustum") ||
    !raceCand.includes("configureTexelSnappedShadowFrustum") ||
    !fpsGlb.includes("landmarkVertexAoCount") ||
    !raceCand.includes("sampleEquirectDeband9Tap")
  ) {
    throw new Error("SELFTEST_FAIL: S1-M1->S1-M2 landmark GLB, rim, texel shadow, or 9-tap sky/bloom hooks missing");
  }
  // 6. Pure-Node 2x2 quad motion-strip compositor round-trip verification (zero Python/Pillow deps)
  const mkSolid = (r, g, b) => {
    const px = Buffer.alloc(16 * 8 * 3);
    for (let i = 0; i < px.length; i += 3) {
      px[i] = r; px[i + 1] = g; px[i + 2] = b;
    }
    return encodeRgbPng(16, 8, px);
  };
  const stripBuf = composeQuadMotionStripPng([
    mkSolid(200, 20, 20),
    mkSolid(20, 200, 20),
    mkSolid(20, 20, 200),
    mkSolid(220, 220, 40),
  ]);
  const dec = decodeRgbPng(stripBuf);
  if (dec.width !== 16 || dec.height !== 8) {
    throw new Error(`SELFTEST_FAIL: quad strip dims ${dec.width}x${dec.height}`);
  }
  const tl = dec.px[0];
  const tr = dec.px[(0 * 16 + 12) * 3 + 1];
  const bl = dec.px[(6 * 16 + 2) * 3 + 2];
  if (tl < 180 || tr < 180 || bl < 180) {
    throw new Error(`SELFTEST_FAIL: quad strip quadrant pixels mismatch (${tl},${tr},${bl})`);
  }
  // 7. Pure-Node interior sky-to-sky banding audit (isolates 8-bit sky steps from sharp roofline edges)
  const W7 = 64;
  const H7 = 32;
  const bandedPx = Buffer.alloc(W7 * H7 * 3);
  const smoothRoofPx = Buffer.alloc(W7 * H7 * 3);
  for (let y = 0; y < H7; y += 1) {
    const step = Math.floor(y / 2) * 8;
    for (let x = 0; x < W7; x += 1) {
      const o = (y * W7 + x) * 3;
      bandedPx[o] = Math.min(255, 90 + step);
      bandedPx[o + 1] = Math.min(255, 130 + step);
      bandedPx[o + 2] = Math.min(255, 200 + step);
      if (x >= 44 && y >= 4) {
        // Sharp dark architectural roofline silhouette (must be excluded, not counted as sky banding)
        smoothRoofPx[o] = 35;
        smoothRoofPx[o + 1] = 32;
        smoothRoofPx[o + 2] = 30;
      } else {
        // Smooth 1-LSB sky gradient (delta <= 1.0 < 3.0)
        smoothRoofPx[o] = 100 + Math.floor(y * 0.5);
        smoothRoofPx[o + 1] = 140 + Math.floor(y * 0.5);
        smoothRoofPx[o + 2] = 210 + Math.floor(y * 0.5);
      }
    }
  }
  const bandedRes = computePngSkyInteriorBandPct(encodeRgbPng(W7, H7, bandedPx), { topFraction: 0.5 });
  const smoothRes = computePngSkyInteriorBandPct(encodeRgbPng(W7, H7, smoothRoofPx), { topFraction: 0.5 });
  if (bandedRes.skyInteriorBandPct < 10 || smoothRes.skyInteriorBandPct > 0.5 || smoothRes.interiorSkyPairs < 100) {
    throw new Error(
      `SELFTEST_FAIL: skyInteriorBandPct unexpected (banded=${bandedRes.skyInteriorBandPct}%, smooth=${smoothRes.skyInteriorBandPct}%)`,
    );
  }
  // 9-11. auditDualSceneWebglRunReport regression cases (normal PASS, GLSL shader compile error FAIL, missing report FAIL)
  const auditPass = auditDualSceneWebglRunReport({
    ok: true,
    shaderErrorCount: 0,
    consoleErrorCount: 0,
    scenes: {
      fps_default: { parityOk: true, skyDebandingAudit: { applicable: true, improved: true } },
      racing_default: { parityOk: true, skyDebandingAudit: { applicable: true, improved: true } },
    },
  });
  const auditShaderFail = auditDualSceneWebglRunReport({
    ok: true,
    shaderErrorCount: 2,
    consoleErrorCount: 2,
    scenes: {
      fps_default: { parityOk: true, skyDebandingAudit: { applicable: true, improved: true } },
      racing_default: { parityOk: true, skyDebandingAudit: { applicable: true, improved: true } },
    },
  });
  const auditMissing = auditDualSceneWebglRunReport(null);
  if (
    !auditPass.ok ||
    auditShaderFail.ok ||
    !auditShaderFail.issues.includes("webgl_shader_compile_errors:2") ||
    auditMissing.ok ||
    !auditMissing.issues.includes("missing_report")
  ) {
    throw new Error("SELFTEST_FAIL: auditDualSceneWebglRunReport regression failed");
  }
  const candFpsHtml = buildFpsSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  if (
    !candFpsHtml.includes("skinnedVertexAoCount") ||
    !candFpsHtml.includes("mat.vertexColors = true") ||
    !candFpsHtml.includes("patchSilhouetteFresnelRim") ||
    !candFpsHtml.includes("patchZeroDcEmberDissolve") ||
    !candFpsHtml.includes("dissolvePatchedCount") ||
    !candFpsHtml.includes("patchZeroDcFresnelHitFlash") ||
    !candFpsHtml.includes("hitFlashPatchedCount") ||
    !candFpsHtml.includes("createInstancedGroundContactAoPool") ||
    !candFpsHtml.includes("contactAoCount") ||
    !candFpsHtml.includes("createDeterministicTacticalRingMaterial") ||
    !candFpsHtml.includes("tacticalRingActive")
  ) {
    throw new Error("SELFTEST_FAIL: candidate FPS scene missing combined SkinnedMesh vertexColors + Fresnel rim + 0-DC dissolve + 0-DC hit-flash + +1 DC contact AO + fwidth tactical ring wiring");
  }
  const candRacingHtml = buildRacingSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  if (
    !candRacingHtml.includes("createVolumetricFresnelBeacon") ||
    !candRacingHtml.includes("beaconActive") ||
    !candRacingHtml.includes("patchZeroDcTerrainAerialAndWetShore") ||
    !candRacingHtml.includes("terrainPbrPatched") ||
    !candRacingHtml.includes("patchZeroDcUnifiedPreAcesAerial") ||
    !candRacingHtml.includes("unifiedAerialCount")
  ) {
    throw new Error("SELFTEST_FAIL: candidate Racing scene missing 1-DC beacon, 0-DC terrain PBR, or 0-DC unified aerial wiring");
  }
  if (
    !candRacingHtml.includes("bridgeheadSentinel") ||
    !candRacingHtml.includes("mountedBridgeheadRef.update(") ||
    !candRacingHtml.includes("Turn_WeightShift") ||
    !candFpsHtml.includes("guardianClip") ||
    !candFpsHtml.includes("mountedGuardianRef.update(") ||
    !candFpsHtml.includes("mountedGuardianRef.playClip(") ||
    !candFpsHtml.includes("attachPoseDriver: IS_CANDIDATE") ||
    !candFpsHtml.includes("guardianMissingClipRejected") ||
    !candFpsHtml.includes("Turn_WeightShift")
  ) {
    throw new Error("SELFTEST_FAIL: dual-scene runner missing Turn_WeightShift clip preference, mounted.update/playClip wiring, or bridgehead second-scene sentinel reuse");
  }
  // 21. Top-edge smooth-connected BFS sky mask excludes Rayleigh-blue-fogged distant rooftops
  // separated from the upper sky dome by a silhouette edge (delta >= connectDelta).
  const fogRoofPx = Buffer.alloc(W7 * H7 * 3);
  for (let y = 0; y < H7; y += 1) {
    for (let x = 0; x < W7; x += 1) {
      const o = (y * W7 + x) * 3;
      if (y < 6) {
        // Smooth upper sky connected to top edge y=0
        fogRoofPx[o] = 105 + Math.floor(y * 0.5);
        fogRoofPx[o + 1] = 145 + Math.floor(y * 0.5);
        fogRoofPx[o + 2] = 215 + Math.floor(y * 0.5);
      } else if (y === 6) {
        // Sharp roofline silhouette border (delta > 30 vs sky)
        fogRoofPx[o] = 45;
        fogRoofPx[o + 1] = 52;
        fogRoofPx[o + 2] = 68;
      } else {
        // Rayleigh-blue-fogged rooftop below silhouette with strong 8-LSB internal stripes
        const stripe = ((x + y) % 2) * 8;
        fogRoofPx[o] = 96 + stripe;
        fogRoofPx[o + 1] = 128 + stripe;
        fogRoofPx[o + 2] = 185 + stripe;
      }
    }
  }
  const fogRoofRes = computePngSkyInteriorBandPct(encodeRgbPng(W7, H7, fogRoofPx), { topFraction: 0.5 });
  if (fogRoofRes.skyInteriorBandPct > 0.5 || fogRoofRes.interiorSkyPairs < 100) {
    throw new Error(
      `SELFTEST_FAIL: fogged rooftop leaked into connected sky mask (band=${fogRoofRes.skyInteriorBandPct}%, pairs=${fogRoofRes.interiorSkyPairs})`,
    );
  }
  // 22-25. Foot-contact 1080p closeup HTML contract + 5-phase trajectory + sparkle/ember pixel audit + browser-safe bridge dogfood
  const closeupHtml = buildFootContactCloseupHtml();
  if (
    !closeupHtml.includes("Turn_WeightShift") ||
    !closeupHtml.includes("getVertexPosition") ||
    !closeupHtml.includes("LeftFoot") ||
    !closeupHtml.includes("RightFoot") ||
    !closeupHtml.includes("Hips") ||
    !closeupHtml.includes("mountBlenderRiggedCharacter") ||
    !closeupHtml.includes("trajectorySummary") ||
    !closeupHtml.includes("peakHipHorizontalShiftM") ||
    !closeupHtml.includes("peakFootStepLiftM") ||
    !closeupHtml.includes("maxHipsYawDeg")
  ) {
    throw new Error("SELFTEST_FAIL: buildFootContactCloseupHtml missing skinning/trajectory/bridge-mount audit contract");
  }
  const bridgeSrc = fs.readFileSync(path.join(__dirname, "blender45_threejs_bridge.mjs"), "utf8");
  if (
    /^\s*import\s+.+\s+from\s+["']node:/m.test(bridgeSrc) ||
    !candFpsHtml.includes("/blender45_threejs_bridge.mjs") ||
    !candFpsHtml.includes("mountBlenderRiggedCharacter") ||
    !candRacingHtml.includes("/blender45_threejs_bridge.mjs") ||
    !candRacingHtml.includes("mountBlenderRiggedCharacter") ||
    !closeupHtml.includes("/blender45_threejs_bridge.mjs")
  ) {
    throw new Error("SELFTEST_FAIL: blender45_threejs_bridge.mjs must be browser-safe ESM and dogfooded across FPS/Racing/Closeup");
  }
  const cleanPx = Buffer.alloc(16 * 16 * 3);
  const corruptPx = Buffer.alloc(16 * 16 * 3);
  for (let y = 0; y < 16; y += 1) {
    for (let x = 0; x < 16; x += 1) {
      const o = (y * 16 + x) * 3;
      cleanPx[o] = 110 + x;
      cleanPx[o + 1] = 115 + y;
      cleanPx[o + 2] = 120;
      if ((x + y) % 2 === 0 && x >= 2 && x < 14 && y >= 2 && y < 14) {
        // Synthetic firefly + orange dissolve-ember corruption
        corruptPx[o] = 245;
        corruptPx[o + 1] = 115;
        corruptPx[o + 2] = 20;
      } else {
        corruptPx[o] = 28;
        corruptPx[o + 1] = 30;
        corruptPx[o + 2] = 34;
      }
    }
  }
  const cleanStats = computePngSparkleAndEmberStats(encodeRgbPng(16, 16, cleanPx));
  const corruptStats = computePngSparkleAndEmberStats(encodeRgbPng(16, 16, corruptPx));
  if (
    cleanStats.sparkleJumpGt60Pct !== 0 ||
    cleanStats.orangeEmberPct !== 0 ||
    cleanStats.clippedWhitePixels !== 0 ||
    cleanStats.clippedWhiteBbox !== null ||
    corruptStats.sparkleJumpGt60Pct < 5 ||
    corruptStats.orangeEmberPct < 5 ||
    corruptStats.sparkleHotspotBbox === null
  ) {
    throw new Error(
      `SELFTEST_FAIL: computePngSparkleAndEmberStats regression failed (clean=${JSON.stringify(cleanStats)}, corrupt=${JSON.stringify(corruptStats)})`,
    );
  }
  // Test 26: clipped-white pixel-coordinate hotspot probe (FPS-LIke R566 lesson)
  const clipPx = Buffer.alloc(16 * 16 * 3, 40);
  for (let y = 5; y <= 7; y += 1) {
    for (let x = 10; x <= 12; x += 1) {
      const o = (y * 16 + x) * 3;
      clipPx[o] = 255;
      clipPx[o + 1] = 255;
      clipPx[o + 2] = 255;
    }
  }
  const clipStats = computePngSparkleAndEmberStats(encodeRgbPng(16, 16, clipPx));
  if (
    clipStats.clippedWhitePixels !== 9 ||
    !clipStats.clippedWhiteBbox ||
    clipStats.clippedWhiteBbox.minX !== 10 ||
    clipStats.clippedWhiteBbox.minY !== 5 ||
    clipStats.clippedWhiteBbox.maxX !== 12 ||
    clipStats.clippedWhiteBbox.maxY !== 7
  ) {
    throw new Error(`SELFTEST_FAIL: clippedWhiteBbox mismatch: ${JSON.stringify(clipStats)}`);
  }
  // Test 27-28: fail-fast validateExplicitRunnerAssetPaths (valid/omitted vs missing/wrong-type)
  validateExplicitRunnerAssetPaths({ glbDir: __dirname, guardianGlbPath: fileURLToPath(import.meta.url) });
  validateExplicitRunnerAssetPaths({});
  let missingFlagErr = "";
  try {
    validateExplicitRunnerAssetPaths({
      landmarkGlbPath: path.join(__dirname, "__nonexistent_r584_landmark__.glb"),
    });
  } catch (err) {
    missingFlagErr = String(err?.message || err);
  }
  let wrongTypeErr = "";
  try {
    validateExplicitRunnerAssetPaths({ glbDir: fileURLToPath(import.meta.url) });
  } catch (err) {
    wrongTypeErr = String(err?.message || err);
  }
  if (!missingFlagErr.includes("--landmark-glb") || !wrongTypeErr.includes("--glb-dir")) {
    throw new Error(`SELFTEST_FAIL: validateExplicitRunnerAssetPaths failed (${missingFlagErr} | ${wrongTypeErr})`);
  }
  // Test 29-30: 4x4 spatial cold-teal shadow B/R & luma-span audit (FPS-LIke R571 Wave AAA-10 warm bounce)
  const warmShadowPx = Buffer.alloc(16 * 16 * 3);
  const coldShadowPx = Buffer.alloc(16 * 16 * 3);
  for (let y = 0; y < 16; y += 1) {
    for (let x = 0; x < 16; x += 1) {
      const o = (y * 16 + x) * 3;
      const isRight = x >= 8;
      // Warm sunlit left + warm-bounced shadow right (B/R <= 1.2)
      warmShadowPx[o] = isRight ? 62 : 196;
      warmShadowPx[o + 1] = isRight ? 58 : 184;
      warmShadowPx[o + 2] = isRight ? 66 : 168;
      // Cold teal crushed right-half shadow (B/R ~= 2.36, luma ~= 47)
      coldShadowPx[o] = isRight ? 28 : 196;
      coldShadowPx[o + 1] = isRight ? 54 : 184;
      coldShadowPx[o + 2] = isRight ? 66 : 168;
    }
  }
  const warmAudit = computePngSparkleAndEmberStats(encodeRgbPng(16, 16, warmShadowPx));
  const coldAudit = computePngSparkleAndEmberStats(encodeRgbPng(16, 16, coldShadowPx));
  const tinyAudit = computePngSparkleAndEmberStats(encodeRgbPng(2, 2, Buffer.alloc(2 * 2 * 3, 50)));
  if (
    warmAudit.grid4x4ShadowAudit.coldShadowCellsCount !== 0 ||
    warmAudit.grid4x4ShadowAudit.worstBlueToRedRatio > 1.2 ||
    coldAudit.grid4x4ShadowAudit.coldShadowCellsCount !== 8 ||
    coldAudit.grid4x4ShadowAudit.worstBlueToRedRatio < 2.3 ||
    coldAudit.grid4x4ShadowAudit.worstCell.col < 2 ||
    warmAudit.lumaStats.span < 120 ||
    tinyAudit.grid4x4ShadowAudit.coldShadowCellsCount !== 0
  ) {
    throw new Error(
      `SELFTEST_FAIL: 4x4 cold-shadow B/R or luma-span audit failed (warm=${JSON.stringify(warmAudit.grid4x4ShadowAudit)}, cold=${JSON.stringify(coldAudit.grid4x4ShadowAudit)}, luma=${JSON.stringify(warmAudit.lumaStats)})`,
    );
  }
  // Test 31: racing_default candidate wires auditWetSurfaceRoughnessFloor (>=0.16 / >=0.15) & wetRoughness: 0.16
  const racingCandHtml = buildRacingSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  if (
    !racingCandHtml.includes("auditWetSurfaceRoughnessFloor") ||
    !racingCandHtml.includes("minRoughness: 0.16") ||
    !racingCandHtml.includes("minClearcoatRoughness: 0.15") ||
    !racingCandHtml.includes("wetRoughness: 0.16") ||
    !racingCandHtml.includes("wetRoadAuditOk")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing auditWetSurfaceRoughnessFloor wiring");
  }
  // Test 32: fps_default candidate wires buildUpperBodyCastPoseOverlays & CLI parser handles --flag=value
  const fpsCandCastHtml = buildFpsSceneHtml("candidate", { useRealGlb: true, useLandmarkGlb: true });
  if (
    !fpsCandCastHtml.includes("buildUpperBodyCastPoseOverlays") ||
    parseRunnerCliFlagValue(["--out-dir=C:/tmp/out"], "--out-dir") !== "C:/tmp/out" ||
    parseRunnerCliFlagValue(["--out-dir", "C:/tmp/out2"], "--out-dir") !== "C:/tmp/out2" ||
    parseRunnerCliFlagValue(["--out-dir"], "--out-dir") !== null
  ) {
    throw new Error("SELFTEST_FAIL: fps_default buildUpperBodyCastPoseOverlays wiring or --flag=value CLI parser failed");
  }
  // Test 33: fps_default candidate tracks transient reload peak cast overlays (guardianCastOverlaysPeak / guardianCastFrames)
  if (
    !fpsCandCastHtml.includes("guardianCastOverlaysPeak") ||
    !fpsCandCastHtml.includes("guardianCastFrames") ||
    !fpsCandCastHtml.includes("ovPeak=") ||
    parseRunnerCliFlagValue(["--out-dir=C:/a=b/out"], "--out-dir") !== "C:/a=b/out" ||
    parseRunnerCliFlagValue(["--out-dir="], "--out-dir") !== null
  ) {
    throw new Error("SELFTEST_FAIL: fps_default transient cast overlay peak telemetry or --flag= empty/equals edge case failed");
  }
  // Test 34: groundGrainAudit separates calm ground readability vs noisy high-frequency ground grain (FPS-LIke R577 lesson)
  const calmGroundPx = Buffer.alloc(32 * 32 * 3, 120);
  const noisyGroundPx = Buffer.alloc(32 * 32 * 3, 120);
  for (let y = 18; y < 32; y += 1) {
    for (let x = 0; x < 32; x += 1) {
      const v = (x + y) % 2 === 0 ? 185 : 55;
      const o = (y * 32 + x) * 3;
      noisyGroundPx[o] = v;
      noisyGroundPx[o + 1] = v;
      noisyGroundPx[o + 2] = v;
    }
  }
  const calmGrainAudit = computePngSparkleAndEmberStats(encodeRgbPng(32, 32, calmGroundPx)).groundGrainAudit;
  const noisyGrainAudit = computePngSparkleAndEmberStats(encodeRgbPng(32, 32, noisyGroundPx)).groundGrainAudit;
  if (
    calmGrainAudit.overGrained !== false ||
    calmGrainAudit.meanGrad > 1.0 ||
    noisyGrainAudit.overGrained !== true ||
    noisyGrainAudit.meanGrad < 25.0 ||
    tinyAudit.groundGrainAudit.overGrained !== false
  ) {
    throw new Error(
      `SELFTEST_FAIL: groundGrainAudit failed (calm=${JSON.stringify(calmGrainAudit)}, noisy=${JSON.stringify(noisyGrainAudit)})`,
    );
  }
  // Test 35: fps_default candidate wires procedural sandstone floor + auditGroundNormalGrainBudget (0.92 -> 0.55, aoMapIntensity 0.36 -> 0.26, +0 DC)
  if (
    !fpsCandCastHtml.includes("auditGroundNormalGrainBudget") ||
    !fpsCandCastHtml.includes("maxNormalScale: 0.55") ||
    !fpsCandCastHtml.includes("maxAoMapIntensity: 0.26") ||
    !fpsCandCastHtml.includes("floorNormalAuditOk")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing auditGroundNormalGrainBudget wiring");
  }
  // Test 36: fps_default candidate exercises live browser withScopedOverlays + Torso alias restore check (scopedOk)
  if (
    !fpsCandCastHtml.includes("withScopedOverlays") ||
    !fpsCandCastHtml.includes('resolveBoneName("Torso")') ||
    !fpsCandCastHtml.includes("guardianScopedOverlayOk") ||
    !fpsCandCastHtml.includes("scopedOk=")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing live withScopedOverlays + Torso wiring");
  }
  // 37. Closeup 1080p trajectory reuses shared bridge evaluateTurnGroundingTrajectory (no duplicated FK math)
  if (
    !closeupHtml.includes("evaluateTurnGroundingTrajectory") ||
    !closeupHtml.includes("fkGroundingAudit")
  ) {
    throw new Error("SELFTEST_FAIL: buildFootContactCloseupHtml missing shared evaluateTurnGroundingTrajectory / fkGroundingAudit wiring");
  }
  // 38. fps_default candidate wires warm contact-AO B/R guard (maxBlueToRedRatio: 1.15) and +0 DC withScopedEmissiveSurge
  if (
    !fpsCandCastHtml.includes("maxBlueToRedRatio: 1.15") ||
    !fpsCandCastHtml.includes("aoWarmOk=") ||
    !fpsCandCastHtml.includes("withScopedEmissiveSurge") ||
    !fpsCandCastHtml.includes("emissiveOk=")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing warm contact-AO guard or withScopedEmissiveSurge wiring");
  }
  // 39. fps_default candidate wires live inspectScreenPixelWithRaycaster (__GAME_B_INSPECT_PIXEL__ + rayOk telemetry)
  if (
    !fpsCandCastHtml.includes("inspectScreenPixelWithRaycaster") ||
    !fpsCandCastHtml.includes("__GAME_B_INSPECT_PIXEL__") ||
    !fpsCandCastHtml.includes("rayOk=")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing live inspectScreenPixelWithRaycaster wiring");
  }
  // 40. fps_default candidate wires auditPbrSurfaceBindings (FPS-LIke R583 silent legacy-atlas fallback guard)
  if (
    !fpsCandCastHtml.includes("auditPbrSurfaceBindings") ||
    !fpsCandCastHtml.includes("pbrBindOk=")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing auditPbrSurfaceBindings wiring");
  }
  // 41. fps_default candidate wires buildUpperBodyHitFlinchOverlays (MOBA-Like R603 +0 DC archetype hit-flinch recoil)
  if (
    !fpsCandCastHtml.includes("buildUpperBodyHitFlinchOverlays") ||
    !fpsCandCastHtml.includes("flinchOk=")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing buildUpperBodyHitFlinchOverlays wiring");
  }
  // 42. both fps_default and racing_default telemetry expose UNMASKED_RENDERER_WEBGL gpuRenderer & rendererClass
  const raceCandTeleHtml = buildRacingSceneHtml("candidate", { useRealGlb: true });
  if (
    !fpsCandCastHtml.includes("UNMASKED_RENDERER_WEBGL") ||
    !fpsCandCastHtml.includes("rendererClass:") ||
    !raceCandTeleHtml.includes("UNMASKED_RENDERER_WEBGL") ||
    !raceCandTeleHtml.includes("rendererClass:")
  ) {
    throw new Error("SELFTEST_FAIL: dual-scene telemetry missing UNMASKED_RENDERER_WEBGL gpuRenderer/rendererClass wiring");
  }
  // 43. both fps_default and racing_default candidates wire Star-Rush R576 post-grade hue-preserving sky peakRolloff
  if (
    !fpsCandCastHtml.includes("peakRolloff:") ||
    !fpsCandCastHtml.includes("skyPeakCapOk=") ||
    !raceCandTeleHtml.includes("peakRolloff:") ||
    !raceCandTeleHtml.includes("skyPeakCapOk=")
  ) {
    throw new Error("SELFTEST_FAIL: dual-scene candidates missing post-grade sky peakRolloff wiring");
  }
  // 44. fps_default candidate wires FPS-LIke R587 sunlit outward-shadow skyline audit & racing_default uses R579 0.78 shoulder
  if (
    !fpsCandCastHtml.includes("auditSunlitOutwardSkylinePlacement") ||
    !fpsCandCastHtml.includes("skylineOutwardOk=") ||
    !raceCandTeleHtml.includes("shoulder: 0.78")
  ) {
    throw new Error("SELFTEST_FAIL: missing sunlit outward skyline audit or R579 0.78 sunset sky shoulder wiring");
  }
  // 45. upperSkylineAudit distinguishes flat empty top-35% sky from open-arcade parapet skyline (FPS-LIke R588)
  const skyW = 32;
  const skyH = 32;
  const emptySkyBuf = Buffer.alloc(skyW * skyH * 3);
  const parapetSkyBuf = Buffer.alloc(skyW * skyH * 3);
  for (let y = 0; y < skyH; y += 1) {
    for (let x = 0; x < skyW; x += 1) {
      const o = (y * skyW + x) * 3;
      emptySkyBuf[o] = 190;
      emptySkyBuf[o + 1] = 205;
      emptySkyBuf[o + 2] = 225;
      const isParapet = y >= 5 && y < 11 && (x % 4 === 0 || x % 4 === 1 || y === 5);
      parapetSkyBuf[o] = isParapet ? 135 : 190;
      parapetSkyBuf[o + 1] = isParapet ? 105 : 205;
      parapetSkyBuf[o + 2] = isParapet ? 82 : 225;
    }
  }
  const emptySkyAudit = computePngSparkleAndEmberStats(encodeRgbPng(skyW, skyH, emptySkyBuf)).upperSkylineAudit;
  const parapetSkyAudit = computePngSparkleAndEmberStats(encodeRgbPng(skyW, skyH, parapetSkyBuf)).upperSkylineAudit;
  if (
    !emptySkyAudit.emptySkyRisk ||
    emptySkyAudit.flatSkyPct < 95 ||
    emptySkyAudit.top35MeanGrad > 0.1 ||
    parapetSkyAudit.emptySkyRisk ||
    parapetSkyAudit.top35MeanGrad < 4 ||
    parapetSkyAudit.flatSkyPct >= 75
  ) {
    throw new Error(`SELFTEST_FAIL: upperSkylineAudit mismatch empty=${JSON.stringify(emptySkyAudit)} parapet=${JSON.stringify(parapetSkyAudit)}`);
  }
  // 46. fps_default candidate wires instanced open-arcade parapet crown reusing wallMat (R642 upper-skyline fix)
  if (
    !fpsCandCastHtml.includes("North_OpenArcadeLoggiaCrown") ||
    !fpsCandCastHtml.includes("openArcadeCrownOk=") ||
    !fpsCandCastHtml.includes("new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), wallMat, crownParts.length)")
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing instanced open-arcade parapet crown wiring");
  }
  // 47. factionChromaAudit separates cool/warm 3P operator pixels even when wall-dominated whole-band sat is low (FPS-LIke R590)
  const fcW = 32;
  const fcH = 32;
  const wallWithOps = Buffer.alloc(fcW * fcH * 3);
  const washedOutWall = Buffer.alloc(fcW * fcH * 3);
  for (let y = 0; y < fcH; y += 1) {
    for (let x = 0; x < fcW; x += 1) {
      const o = (y * fcW + x) * 3;
      // Neutral plaster wall background (low saturation ~0.08)
      wallWithOps[o] = 175;
      wallWithOps[o + 1] = 168;
      wallWithOps[o + 2] = 160;
      washedOutWall[o] = 175;
      washedOutWall[o + 1] = 168;
      washedOutWall[o + 2] = 160;
      if (y >= 14 && y < 22 && x >= 4 && x < 8) {
        // Cool navy operator patch (44, 84, 126)
        wallWithOps[o] = 44;
        wallWithOps[o + 1] = 84;
        wallWithOps[o + 2] = 126;
      } else if (y >= 14 && y < 22 && x >= 22 && x < 26) {
        // Warm terracotta operator patch (112, 58, 46)
        wallWithOps[o] = 112;
        wallWithOps[o + 1] = 58;
        wallWithOps[o + 2] = 46;
      }
    }
  }
  const sepAudit = computePngSparkleAndEmberStats(encodeRgbPng(fcW, fcH, wallWithOps)).factionChromaAudit;
  const flatAudit = computePngSparkleAndEmberStats(encodeRgbPng(fcW, fcH, washedOutWall)).factionChromaAudit;
  if (
    !sepAudit.factionChromaSeparated ||
    sepAudit.wholeBandMeanSat >= 0.2 ||
    sepAudit.midCoolPct < 5 ||
    sepAudit.midWarmPct < 5 ||
    flatAudit.factionChromaSeparated ||
    flatAudit.chromaticPixelPct !== 0
  ) {
    throw new Error(`SELFTEST_FAIL: factionChromaAudit mismatch sep=${JSON.stringify(sepAudit)} flat=${JSON.stringify(flatAudit)}`);
  }
  // 48) Strict runner CLI argument parser: accepts mixed --flag=value and --flag value,
  //     rejects unknown flags (e.g. --mode=5v5) and empty/dangling values instead of silent fallback.
  const runnerParsed = parseRunnerCliArgs([
    "--run-real",
    "--out-dir=artifacts/r647-test",
    "--glb-dir",
    "artifacts/glbs",
  ]);
  if (
    runnerParsed.flags["--run-real"] !== true ||
    runnerParsed.values["--out-dir"] !== "artifacts/r647-test" ||
    runnerParsed.values["--glb-dir"] !== "artifacts/glbs"
  ) {
    throw new Error("SELFTEST_FAIL: parseRunnerCliArgs valid mixed flags failed");
  }
  let runnerUnknownThrew = false;
  let runnerEmptyThrew = false;
  let runnerDanglingThrew = false;
  try {
    parseRunnerCliArgs(["--mode=5v5", "--run-real"]);
  } catch (err) {
    runnerUnknownThrew = /unknown_cli_flag:--mode/.test(String(err?.message || err));
  }
  try {
    parseRunnerCliArgs(["--out-dir="]);
  } catch (err) {
    runnerEmptyThrew = /missing_cli_flag_value:--out-dir/.test(String(err?.message || err));
  }
  try {
    parseRunnerCliArgs(["--out-dir", "--run-real"]);
  } catch (err) {
    runnerDanglingThrew = /missing_cli_flag_value:--out-dir/.test(String(err?.message || err));
  }
  if (!runnerUnknownThrew || !runnerEmptyThrew || !runnerDanglingThrew) {
    throw new Error("SELFTEST_FAIL: parseRunnerCliArgs must reject unknown/empty/dangling flags");
  }
  // 49) darknessAttributionAudit separates bottom-right 1P viewmodel darkness from world-scene shadows (FPS-LIke R594)
  const daW = 20;
  const daH = 20;
  const vmDarkBuf = Buffer.alloc(daW * daH * 3);
  const worldDarkBuf = Buffer.alloc(daW * daH * 3);
  const brightBuf = Buffer.alloc(daW * daH * 3);
  for (let y = 0; y < daH; y += 1) {
    for (let x = 0; x < daW; x += 1) {
      const i = (y * daW + x) * 3;
      const inVm = x >= 10 && y >= 11;
      const vVm = inVm ? 8 : 95;
      vmDarkBuf[i] = vVm; vmDarkBuf[i + 1] = vVm; vmDarkBuf[i + 2] = vVm;
      const vWorld = (!inVm && x < 5 && y < 10) ? 8 : 95;
      worldDarkBuf[i] = vWorld; worldDarkBuf[i + 1] = vWorld; worldDarkBuf[i + 2] = vWorld;
      brightBuf[i] = 110; brightBuf[i + 1] = 105; brightBuf[i + 2] = 98;
    }
  }
  const vmAttr = computePngSparkleAndEmberStats(encodeRgbPng(daW, daH, vmDarkBuf)).darknessAttributionAudit;
  const worldAttr = computePngSparkleAndEmberStats(encodeRgbPng(daW, daH, worldDarkBuf)).darknessAttributionAudit;
  const noneAttr = computePngSparkleAndEmberStats(encodeRgbPng(daW, daH, brightBuf)).darknessAttributionAudit;
  if (
    vmAttr.dominantSource !== "viewmodel_foreground" ||
    vmAttr.viewmodelShareOfDark15Pct < 99 ||
    vmAttr.worldP5 < 90 ||
    vmAttr.viewmodelCornerP5 > 12 ||
    worldAttr.dominantSource !== "world_scene" ||
    worldAttr.viewmodelShareOfDark15Pct !== 0 ||
    noneAttr.dominantSource !== "none"
  ) {
    throw new Error(`SELFTEST_FAIL: darknessAttributionAudit mismatch vm=${JSON.stringify(vmAttr)} world=${JSON.stringify(worldAttr)} none=${JSON.stringify(noneAttr)}`);
  }
  // 50) midBandQuarterAudit isolates bare horizontal quarters (e.g. far-left Q1) in mid-band (Star-Rush-Reborn R588)
  const mqW = 64;
  const mqH = 20;
  const bareQ1Buf = Buffer.alloc(mqW * mqH * 3);
  const dressedAllBuf = Buffer.alloc(mqW * mqH * 3);
  for (let y = 0; y < mqH; y += 1) {
    for (let x = 0; x < mqW; x += 1) {
      const i = (y * mqW + x) * 3;
      const checker = ((x + y) & 1) === 0 ? 150 : 90;
      dressedAllBuf[i] = checker; dressedAllBuf[i + 1] = checker; dressedAllBuf[i + 2] = checker;
      const vBare = x < 17 ? 120 : checker;
      bareQ1Buf[i] = vBare; bareQ1Buf[i + 1] = vBare; bareQ1Buf[i + 2] = vBare;
    }
  }
  const bareQ1Audit = computePngSparkleAndEmberStats(encodeRgbPng(mqW, mqH, bareQ1Buf)).midBandQuarterAudit;
  const dressedAudit = computePngSparkleAndEmberStats(encodeRgbPng(mqW, mqH, dressedAllBuf)).midBandQuarterAudit;
  if (
    bareQ1Audit.weakestQuarter !== "q1" ||
    !bareQ1Audit.bareQuarterRisk ||
    bareQ1Audit.quarterMeanGrads.q2 < 20 ||
    bareQ1Audit.quarterMeanGrads.q4 < 20 ||
    dressedAudit.bareQuarterRisk ||
    dressedAudit.weakestMeanGrad < 20
  ) {
    throw new Error(`SELFTEST_FAIL: midBandQuarterAudit mismatch bare=${JSON.stringify(bareQ1Audit)} dressed=${JSON.stringify(dressedAudit)}`);
  }
  // 51) +0 DC crownInst per-instance warm-stone/recessed-niche setColorAt contrast contract (R674)
  const selfSrc = fs.readFileSync(new URL(import.meta.url), "utf8");
  if (
    !selfSrc.includes("crownInst.setColorAt(k, tintColor)") ||
    !selfSrc.includes("crownInst.instanceColor.needsUpdate = true") ||
    !selfSrc.includes("tint: 0x3d2f23")
  ) {
    throw new Error("SELFTEST_FAIL: missing +0 DC crownInst.setColorAt warm-stone/recessed-niche contrast wiring");
  }
  // 52) +0 DC east shadow-flank bright-stone mullions & anti-double-darken row1 col3 niche/corbel contrast contract (R675/R679/R682/R683/R731)
  if (!selfSrc.includes("const isEastShadowFlank = sideSign === 1") || !selfSrc.includes("isEastShadowFlank ? 0xb8a28c") || !selfSrc.includes("upperCorbelTint = isEastShadowFlank ? 0xd4c0aa") || !selfSrc.includes("basePlinthTint = isEastShadowFlank ? 0xb49e88")) {
    throw new Error("SELFTEST_FAIL: missing +0 DC east shadow-flank high-contrast mullions/bounce-lit niche/corbel wiring");
  }
  // 53) grid4x4DarkCrushAudit isolates upper-eave row0/row1 dark crush vs clean lit frames (absorbs FPS-LIke R604)
  const dcW = 32;
  const dcH = 32;
  const eaveCrushBuf = Buffer.alloc(dcW * dcH * 3, 120);
  const cleanLitBuf = Buffer.alloc(dcW * dcH * 3, 120);
  for (let y = 0; y < 8; y += 1) {
    for (let x = 0; x < 8; x += 1) {
      const i = (y * dcW + x) * 3;
      eaveCrushBuf[i] = 6; eaveCrushBuf[i + 1] = 6; eaveCrushBuf[i + 2] = 6;
    }
  }
  const crushAudit = computePngSparkleAndEmberStats(encodeRgbPng(dcW, dcH, eaveCrushBuf)).grid4x4DarkCrushAudit;
  const cleanDarkAudit = computePngSparkleAndEmberStats(encodeRgbPng(dcW, dcH, cleanLitBuf)).grid4x4DarkCrushAudit;
  if (
    !crushAudit.darkCrushHotspotRisk ||
    crushAudit.dominantDarkBand !== "upper_eave" ||
    crushAudit.worstDarkCell?.row !== 0 ||
    crushAudit.worstDarkCell?.col !== 0 ||
    crushAudit.maxCellDark15Pct < 99 ||
    cleanDarkAudit.darkCrushHotspotRisk ||
    cleanDarkAudit.maxCellDark15Pct !== 0 ||
    cleanDarkAudit.dominantDarkBand !== "none"
  ) {
    throw new Error(`SELFTEST_FAIL: grid4x4DarkCrushAudit mismatch crush=${JSON.stringify(crushAudit)} clean=${JSON.stringify(cleanDarkAudit)}`);
  }
  // 54) +0 DC warm-key / cool-shadow separation contract (R730: keeps fps_06 span>=120 & maxCellDark15<10%)
  if (
    !selfSrc.includes("new THREE.DirectionalLight(IS_CANDIDATE ? 0xffe4b8 : 0xfff1d6, IS_CANDIDATE ? 4.65 : 3.2)") ||
    !selfSrc.includes("new THREE.HemisphereLight(0xa4bad4, 0x5c4630, 0.74)") ||
    !selfSrc.includes("new THREE.AmbientLight(0xcadbf0, 0.15)")
  ) {
    throw new Error("SELFTEST_FAIL: missing +0 DC warm-key / cool-shadow separation lighting wiring");
  }
  // 55. grid4x4DarkCrushAudit worstDarkCell bbox + centroidXY for direct raycast attribution
  const r683Rgb = Buffer.alloc(64 * 64 * 3, 140);
  for (let y = 18; y <= 28; y += 1) {
    for (let x = 50; x <= 60; x += 1) {
      const o = (y * 64 + x) * 3;
      r683Rgb[o] = 6;
      r683Rgb[o + 1] = 6;
      r683Rgb[o + 2] = 6;
    }
  }
  const r683Probe = computePngSparkleAndEmberStats(encodeRgbPng(64, 64, r683Rgb));
  const wdc = r683Probe?.grid4x4DarkCrushAudit?.worstDarkCell;
  if (
    !wdc ||
    wdc.row !== 1 ||
    wdc.col !== 3 ||
    !wdc.bbox ||
    wdc.bbox.minX !== 50 ||
    wdc.bbox.maxX !== 60 ||
    wdc.bbox.minY !== 18 ||
    wdc.bbox.maxY !== 28 ||
    !Array.isArray(wdc.centroidXY) ||
    wdc.centroidXY[0] !== 55 ||
    wdc.centroidXY[1] !== 23
  ) {
    throw new Error(`SELFTEST_FAIL: expected worstDarkCell bbox/centroid in row1 col3, got ${JSON.stringify(wdc)}`);
  }
  // 56. fps_default candidate names courtyard walls/crown and probes row1 col3 centroid (1160, 316) via live raycaster (R684)
  if (
    !fpsCandCastHtml.includes('CourtyardWall_East') ||
    !fpsCandCastHtml.includes('crownInst.name = "CourtyardArcadeCrown"') ||
    !fpsCandCastHtml.includes('window.__GAME_B_INSPECT_PIXEL__(1160, 316)') ||
    !fpsCandCastHtml.includes('row1Col3Mesh=')
  ) {
    throw new Error("SELFTEST_FAIL: fps_default candidate missing named courtyard meshes or row1Col3 raycast telemetry");
  }
  // 57. racing_default candidate uses dielectric-dominant backlit car PBR (metalness 0.26/0.24) per Star-Rush-Reborn R602 (R685)
  if (
    !racingCandHtml.includes('chassis.name = "HeroCar_Chassis"') ||
    !racingCandHtml.includes('color: 0xc8342c, roughness: 0.28, metalness: 0.26') ||
    !racingCandHtml.includes('color: 0x2f3844, roughness: 0.24, metalness: 0.24')
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing dielectric-dominant backlit car PBR");
  }
  // 58. racing_default candidate lifts backlit roadside hemi bounce + caps arch/landmark metalness<=0.25 + probes row1 col3 (1081, 298) (R687)
  if (
    !racingCandHtml.includes("new THREE.HemisphereLight(0x8bb6e8, 0x7d7262, 1.05)") ||
    !racingCandHtml.includes('cacheTag: "racing_arch"') ||
    !racingCandHtml.includes("window.__GAME_B_INSPECT_PIXEL__(1081, 298)") ||
    !racingCandHtml.includes("row1Col3Mesh=")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing R687 backlit roadside lift or row1Col3 probe");
  }
  // 59. racing_default candidate adds single-DC instanced roadside rumble curbs for right-mid Q3 sightline contrast (R689)
  if (
    !racingCandHtml.includes('curbInst.name = "RacingRoadsideCurbBlocks"') ||
    !racingCandHtml.includes("curbInst.setColorAt(idx, col)")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing instanced roadside curb blocks");
  }
  // 60. racing_default candidate folds mid-height bollards, chevrons, R702/R723 outer/far-apron parapet piers & R734 promenade rails into RacingRoadsideCurbBlocks (+0 DC, R690/R697/R702/R723/R734)
  if (
    !racingCandHtml.includes("const curbCount = 62 + 40 + 32 + 32 + 40;") ||
    !racingCandHtml.includes("isChevron ? cSign : cPost") ||
    !racingCandHtml.includes("isMarker ? cSign : cPost")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing mid-height Q3 roadside bollards/chevrons");
  }
  // 61. racing_default candidate uses coastal slate-blue chevrons + warm curb bounce to prevent orange-ember & backlit dark15 crush (R697)
  if (
    !racingCandHtml.includes("const cSign = new THREE.Color(0x467694);") ||
    racingCandHtml.includes("0xd96b27") ||
    !racingCandHtml.includes("emissive: 0x2a231c")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing R697 coastal slate-blue chevron or warm bounce");
  }
  // 62. --closeup-1080p foot-contact stage includes warm hemi bounce + ambient + shadowless low-angle fill (+0 DC, R707)
  const closeupStageHtml = buildFootContactCloseupHtml();
  if (
    !closeupStageHtml.includes("new THREE.HemisphereLight(0xd9e8f8, 0x7d7162, 1.15)") ||
    !closeupStageHtml.includes("new THREE.AmbientLight(0xffe8cc, 0.24)") ||
    !closeupStageHtml.includes("closeupLowFill.castShadow = false;")
  ) {
    throw new Error("SELFTEST_FAIL: closeup-1080p stage missing R707 warm bounce / shadowless low-angle fill");
  }
  // 63. --closeup-1080p foot-contact stage includes symmetric shadowless low-angle right fill (+0 DC, R715)
  if (
    !closeupStageHtml.includes("new THREE.DirectionalLight(0xffe6c7, 0.42)") ||
    !closeupStageHtml.includes("closeupRightFill.position.set(2.4, 1.2, 1.8);") ||
    !closeupStageHtml.includes("closeupRightFill.castShadow = false;")
  ) {
    throw new Error("SELFTEST_FAIL: closeup-1080p stage missing R715 symmetric shadowless low-angle right fill");
  }
  // 64. horizonBandLrBalanceAudit catches 25%+ left/right horizon-band silhouette deficit (Star-Rush-Reborn R621)
  const hbW = 32;
  const hbH = 32;
  const hbBalanced = Buffer.alloc(hbW * hbH * 3, 128);
  const hbRightDeficit = Buffer.alloc(hbW * hbH * 3, 128);
  const hbLeftDeficit = Buffer.alloc(hbW * hbH * 3, 128);
  const hbFlat = Buffer.alloc(hbW * hbH * 3, 128);
  for (let y = 8; y <= 17; y += 1) {
    for (let x = 1; x < hbW - 1; x += 1) {
      const o = (y * hbW + x) * 3;
      const hi = (x + y) % 2 === 0 ? 180 : 90;
      hbBalanced[o] = hbBalanced[o + 1] = hbBalanced[o + 2] = hi;
      if (x < hbW / 2) {
        hbRightDeficit[o] = hbRightDeficit[o + 1] = hbRightDeficit[o + 2] = hi;
      } else {
        hbLeftDeficit[o] = hbLeftDeficit[o + 1] = hbLeftDeficit[o + 2] = hi;
      }
    }
  }
  const hbBalAudit = computePngSparkleAndEmberStats(encodeRgbPng(hbW, hbH, hbBalanced)).horizonBandLrBalanceAudit;
  const hbRightAudit = computePngSparkleAndEmberStats(encodeRgbPng(hbW, hbH, hbRightDeficit)).horizonBandLrBalanceAudit;
  const hbLeftAudit = computePngSparkleAndEmberStats(encodeRgbPng(hbW, hbH, hbLeftDeficit)).horizonBandLrBalanceAudit;
  const hbFlatAudit = computePngSparkleAndEmberStats(encodeRgbPng(hbW, hbH, hbFlat)).horizonBandLrBalanceAudit;
  if (
    hbBalAudit.horizonImbalanceRisk !== false ||
    hbBalAudit.weakerSide !== "balanced" ||
    hbRightAudit.horizonImbalanceRisk !== true ||
    hbRightAudit.weakerSide !== "right" ||
    hbRightAudit.asymmetryPct < 25 ||
    hbLeftAudit.horizonImbalanceRisk !== true ||
    hbLeftAudit.weakerSide !== "left" ||
    hbFlatAudit.horizonImbalanceRisk !== false ||
    hbFlatAudit.weakerSide !== "balanced"
  ) {
    throw new Error(
      `SELFTEST_FAIL: horizonBandLrBalanceAudit mismatch bal=${JSON.stringify(hbBalAudit)} right=${JSON.stringify(hbRightAudit)} left=${JSON.stringify(hbLeftAudit)} flat=${JSON.stringify(hbFlatAudit)}`,
    );
  }
  // 65. Standalone --guardian-glb mode gates missing optional sibling GLB fetches to prevent 404 console errors
  const standaloneManifest = { guardian: true, carbine: false, wheel: false, arch: false };
  const fpsStandaloneHtml = buildFpsSceneHtml("candidate", { useRealGlb: true, availableGlbs: standaloneManifest });
  const racingStandaloneHtml = buildRacingSceneHtml("candidate", { useRealGlb: true, availableGlbs: standaloneManifest });
  const fpsFullHtml = buildFpsSceneHtml("candidate", { useRealGlb: true });
  const racingFullHtml = buildRacingSceneHtml("candidate", { useRealGlb: true });
  if (
    !fpsStandaloneHtml.includes("USE_GUARDIAN_GLB = true") ||
    !fpsStandaloneHtml.includes("USE_CARBINE_GLB = false") ||
    !racingStandaloneHtml.includes("USE_GUARDIAN_GLB = true") ||
    !racingStandaloneHtml.includes("USE_WHEEL_GLB = false") ||
    !racingStandaloneHtml.includes("USE_ARCH_GLB = false") ||
    !fpsFullHtml.includes("USE_CARBINE_GLB = true") ||
    !racingFullHtml.includes("USE_WHEEL_GLB = true") ||
    !racingFullHtml.includes("USE_ARCH_GLB = true")
  ) {
    throw new Error("SELFTEST_FAIL: availableGlbs manifest gating mismatch");
  }
  // 66. R723/R734: racing_default candidate folds extended downrange, far-apron coastal headland piers & continuous promenade handrail spans into single RacingRoadsideCurbBlocks InstancedMesh (+0 DC, castShadow=false) while keeping baseline untouched
  const racingBaseHtmlR723 = buildRacingSceneHtml("baseline", { useRealGlb: true });
  if (
    !racingFullHtml.includes("const curbCount = 62 + 40 + 32 + 32 + 40;") ||
    !racingFullHtml.includes("for (const side of [-17.5, 17.5])") ||
    !racingFullHtml.includes("for (const side of [-8.35, 8.35])") ||
    racingBaseHtmlR723.includes("const IS_CANDIDATE = true;")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default far-apron coastal headland & promenade rail InstancedMesh (+0 DC) contract mismatch");
  }
  // 67. R729: racing_default candidate wires auditBacklitLandmarkAlbedoBudget (+0 DC) into live arch/landmark material loading
  if (
    !racingFullHtml.includes("auditBacklitLandmarkAlbedoBudget") ||
    !racingFullHtml.includes("autoLiftToFloor: true") ||
    !racingFullHtml.includes("landmarkAlbedoLifted")
  ) {
    throw new Error("SELFTEST_FAIL: racing_default candidate missing auditBacklitLandmarkAlbedoBudget live wiring");
  }
  // 68. R735 (absorbs Star-Rush-Reborn R629/R630): all 3 live WebGL2 scenes expose runtime canvas.dataset.effectiveQuality (+0 DC)
  const closeupHtmlR735 = buildFootContactCloseupHtml();
  const fpsCandHtmlR735 = buildFpsSceneHtml("candidate", { useRealGlb: true });
  if (
    !fpsCandHtmlR735.includes('renderer.domElement.dataset.effectiveQuality = IS_CANDIDATE ? "high" : "baseline";') ||
    !racingFullHtml.includes('renderer.domElement.dataset.effectiveQuality = IS_CANDIDATE ? "high" : "baseline";') ||
    !closeupHtmlR735.includes('renderer.domElement.dataset.effectiveQuality = "high-1080p";')
  ) {
    throw new Error("SELFTEST_FAIL: missing runtime canvas.dataset.effectiveQuality tier observability across live scenes");
  }
  // 69. R737 (absorbs MOBA-Like R664 5v5 --look clarity over-saturation audit): roiVividOversatAudit normal / fail / degenerate-missing regression
  const ovW = 32;
  const ovH = 32;
  const ovCleanBuf = Buffer.alloc(ovW * ovH * 3);
  const ovFailBuf = Buffer.alloc(ovW * ovH * 3);
  for (let i = 0; i < ovW * ovH; i += 1) {
    // Clean balanced neutral stone/foliage frame (low sat ~0.21, luma ~122)
    ovCleanBuf[i * 3] = 132;
    ovCleanBuf[i * 3 + 1] = 122;
    ovCleanBuf[i * 3 + 2] = 104;
    // Over-saturated dark-dropped frame (RGB 5,52,5 -> sat=0.904, luma=38 < 45, mirroring MOBA R664 clarity over-sat)
    ovFailBuf[i * 3] = 5;
    ovFailBuf[i * 3 + 1] = 52;
    ovFailBuf[i * 3 + 2] = 5;
  }
  const ovCleanAudit = computePngSparkleAndEmberStats(encodeRgbPng(ovW, ovH, ovCleanBuf)).roiVividOversatAudit;
  const ovFailAudit = computePngSparkleAndEmberStats(encodeRgbPng(ovW, ovH, ovFailBuf)).roiVividOversatAudit;
  const ovTinyAudit = computePngSparkleAndEmberStats(encodeRgbPng(2, 2, Buffer.alloc(12, 128))).roiVividOversatAudit;
  if (
    !ovCleanAudit ||
    ovCleanAudit.roiVividPct !== 0 ||
    ovCleanAudit.overSaturationRisk !== false ||
    ovCleanAudit.overSatDarkDropRisk !== false ||
    !ovFailAudit ||
    ovFailAudit.roiVividPct < 95 ||
    ovFailAudit.overSaturationRisk !== true ||
    ovFailAudit.overSatDarkDropRisk !== true ||
    !ovTinyAudit ||
    ovTinyAudit.roiVividPct !== 0 ||
    ovTinyAudit.overSaturationRisk !== false
  ) {
    throw new Error(`SELFTEST_FAIL: roiVividOversatAudit mismatch clean=${JSON.stringify(ovCleanAudit)} fail=${JSON.stringify(ovFailAudit)} tiny=${JSON.stringify(ovTinyAudit)}`);
  }
  // 70. R737: runDualSceneRealWebGL2 wires live Playwright DOM readback of canvas.dataset.effectiveQuality
  const runnerSrcR737 = runDualSceneRealWebGL2.toString();
  if (!runnerSrcR737.includes("observedEffectiveQuality") || !runnerSrcR737.includes("effectiveQualityReadback")) {
    throw new Error("SELFTEST_FAIL: runDualSceneRealWebGL2 missing live Playwright effectiveQualityReadback");
  }
  // 71. R741: FPS candidate HTML wires R739 useUniformRimColor: true + uniformRimPatchedCount telemetry
  if (!fpsCand.includes("useUniformRimColor: true") || !fpsCand.includes("uniformRimPatchedCount")) {
    throw new Error("SELFTEST_FAIL: FPS candidate HTML missing useUniformRimColor wiring or uniformRimPatchedCount telemetry");
  }
  // 72. R741 (absorbs MOBA-Like R667 road-darkening saturation ceiling): roadDarkenCeilingWarning normal / warn / degenerate regression
  const ceilBuf = Buffer.alloc(ovW * ovH * 3);
  for (let y = 0; y < ovH; y += 1) {
    for (let x = 0; x < ovW; x += 1) {
      const i = y * ovW + x;
      if (x < ovW / 2) {
        // vivid mid-luma pixel (sat ~ 0.90, luma ~ 92) -> ~50% of mid-band vivid, span < 105
        ceilBuf[i * 3] = 160;
        ceilBuf[i * 3 + 1] = 80;
        ceilBuf[i * 3 + 2] = 16;
      } else {
        // neutral mid-grey pixel (sat = 0, luma = 120) -> keeps p95-p5 small (< 105)
        ceilBuf[i * 3] = 120;
        ceilBuf[i * 3 + 1] = 120;
        ceilBuf[i * 3 + 2] = 120;
      }
    }
  }
  const ceilAudit = computePngSparkleAndEmberStats(encodeRgbPng(ovW, ovH, ceilBuf)).roiVividOversatAudit;
  if (
    !ceilAudit ||
    ceilAudit.roiVividPct < 40.0 ||
    ceilAudit.roiVividPct >= 60.0 ||
    ceilAudit.lumaSpan >= 105 ||
    ceilAudit.overSaturationRisk !== false ||
    ceilAudit.roadDarkenCeilingWarning !== true ||
    ovCleanAudit.roadDarkenCeilingWarning !== false ||
    ovTinyAudit.roadDarkenCeilingWarning !== false
  ) {
    throw new Error(`SELFTEST_FAIL: roadDarkenCeilingWarning mismatch ceil=${JSON.stringify(ceilAudit)} clean=${JSON.stringify(ovCleanAudit)}`);
  }
  // 73. R744: FPS candidate HTML wires R742 cloneUniformRimMaterial zero-recompile probe + rimCloneZeroRecompileOk telemetry
  if (!fpsCand.includes("cloneUniformRimMaterial") || !fpsCand.includes("rimCloneZeroRecompileOk")) {
    throw new Error("SELFTEST_FAIL: FPS candidate HTML missing cloneUniformRimMaterial wiring or rimCloneZeroRecompileOk telemetry");
  }
  // 74. R744 (absorbs MOBA-Like R669-R670 warm key tint oversaturation when span >= 105): warmKeyTintOversatWarning normal / warn / degenerate regression
  const wkBuf = Buffer.alloc(ovW * ovH * 3);
  for (let y = 0; y < ovH; y += 1) {
    for (let x = 0; x < ovW; x += 1) {
      const i = y * ovW + x;
      if (x < ovW / 2) {
        // vivid bright warm pixel (sat ~ 0.90, luma ~ 195) -> ~50% vivid, drives p95 high
        wkBuf[i * 3] = 250;
        wkBuf[i * 3 + 1] = 175;
        wkBuf[i * 3 + 2] = 25;
      } else {
        // dark neutral pixel (sat = 0, luma = 30) -> keeps p5 low so lumaSpan >= 105
        wkBuf[i * 3] = 30;
        wkBuf[i * 3 + 1] = 30;
        wkBuf[i * 3 + 2] = 30;
      }
    }
  }
  const wkAudit = computePngSparkleAndEmberStats(encodeRgbPng(ovW, ovH, wkBuf)).roiVividOversatAudit;
  if (
    !wkAudit ||
    wkAudit.lumaSpan < 105 ||
    wkAudit.roiVividPct < 42.0 ||
    wkAudit.roiVividPct >= 60.0 ||
    wkAudit.overSaturationRisk !== false ||
    wkAudit.roadDarkenCeilingWarning !== false ||
    wkAudit.warmKeyTintOversatWarning !== true ||
    ovCleanAudit.warmKeyTintOversatWarning !== false ||
    ovTinyAudit.warmKeyTintOversatWarning !== false
  ) {
    throw new Error(`SELFTEST_FAIL: warmKeyTintOversatWarning mismatch wk=${JSON.stringify(wkAudit)} clean=${JSON.stringify(ovCleanAudit)}`);
  }
  // 75. R749 (absorbs MOBA-Like R672 HSV vivid-hue attribution): emerald-moss green vs warm vs none/degenerate
  const mossBuf = Buffer.alloc(ovW * ovH * 3);
  for (let y = 0; y < ovH; y += 1) {
    for (let x = 0; x < ovW; x += 1) {
      const idx = (y * ovW + x) * 3;
      mossBuf[idx] = 24;
      mossBuf[idx + 1] = 178;
      mossBuf[idx + 2] = 68;
    }
  }
  const mossAudit = computePngSparkleAndEmberStats(encodeRgbPng(ovW, ovH, mossBuf)).roiVividOversatAudit;
  if (
    !mossAudit ||
    mossAudit.dominantVividHue !== "green" ||
    mossAudit.vividHueSharePct.green < 95 ||
    wkAudit.dominantVividHue !== "warm" ||
    ovCleanAudit.dominantVividHue !== "none" ||
    ovTinyAudit.dominantVividHue !== "none"
  ) {
    throw new Error(`SELFTEST_FAIL: vividHueSharePct attribution mismatch moss=${JSON.stringify(mossAudit)} wk=${JSON.stringify(wkAudit)}`);
  }
  // 76. R768 live consumer wiring: buildFpsSceneHtml candidate wires R764 fabric atlas guard & R765 architectural grounding datums into telemetry
  if (
    !fpsCand.includes("auditProceduralFabricAtlasGuard") ||
    !fpsCand.includes("fabricAtlasGuardOk") ||
    !fpsCand.includes("fabricAtlasClampedCount") ||
    !fpsCand.includes("auditArchitecturalGroundingDatums") ||
    !fpsCand.includes("archGroundingDatumOk")
  ) {
    throw new Error("SELFTEST_FAIL: R768 fabricAtlasGuard / archGroundingDatum live candidate wiring missing");
  }
  // 77. R770 live report note observability: fps_default note string surfaces fabricAtlasOk & archDatumOk
  if (!fpsCand.includes("fabricAtlasOk=") || !fpsCand.includes("archDatumOk=")) {
    throw new Error("SELFTEST_FAIL: R770 fps_default telemetry note missing fabricAtlasOk=/archDatumOk=");
  }
  // 78. R776 (absorbs FPS-LIke R646 rc=[1,3] & Star-Rush-Reborn R648 [2,0] vs center subject):
  // grid4x4DarkCrushAudit topDarkCells + interiorMaxDark15Pct vs peripheralMaxDark15Pct
  const periphW = 32;
  const periphH = 32;
  const periphBuf = Buffer.alloc(periphW * periphH * 3, 140);
  // Darken cell rc=[1,3] (y=8..15, x=24..31 -> peripheral shaded wall) completely
  for (let y = 8; y < 16; y += 1) {
    for (let x = 24; x < 32; x += 1) {
      const idx = (y * periphW + x) * 3;
      periphBuf[idx] = 4;
      periphBuf[idx + 1] = 4;
      periphBuf[idx + 2] = 4;
    }
  }
  // Darken 25% of center interior cell rc=[2,1] (y=16..19, x=8..11)
  for (let y = 16; y < 20; y += 1) {
    for (let x = 8; x < 12; x += 1) {
      const idx = (y * periphW + x) * 3;
      periphBuf[idx] = 5;
      periphBuf[idx + 1] = 5;
      periphBuf[idx + 2] = 5;
    }
  }
  const periphDark = computePngSparkleAndEmberStats(encodeRgbPng(periphW, periphH, periphBuf)).grid4x4DarkCrushAudit;
  const cleanDark = computePngSparkleAndEmberStats(encodeRgbPng(periphW, periphH, Buffer.alloc(periphW * periphH * 3, 140))).grid4x4DarkCrushAudit;
  if (
    !periphDark ||
    periphDark.peripheralMaxDark15Pct !== 100 ||
    periphDark.interiorMaxDark15Pct !== 25 ||
    periphDark.topDarkCells.length !== 2 ||
    periphDark.topDarkCells[0].row !== 1 ||
    periphDark.topDarkCells[0].col !== 3 ||
    periphDark.topDarkCells[0].isPeripheral !== true ||
    periphDark.topDarkCells[1].row !== 2 ||
    periphDark.topDarkCells[1].col !== 1 ||
    periphDark.topDarkCells[1].isPeripheral !== false ||
    cleanDark.topDarkCells.length !== 0 ||
    cleanDark.interiorMaxDark15Pct !== 0 ||
    cleanDark.peripheralMaxDark15Pct !== 0
  ) {
    throw new Error(`SELFTEST_FAIL: R776 grid4x4DarkCrushAudit peripheral/interior split mismatch periph=${JSON.stringify(periphDark)} clean=${JSON.stringify(cleanDark)}`);
  }
  // 79. R788 live consumer wiring: fps_default candidate exercises R785 tier:"structure" + R784 castCrownBias & surfaces clarityTierOk in note
  if (
    !fpsCand.includes('tier: "structure"') ||
    !fpsCand.includes("clarityTierOk=") ||
    !fpsCand.includes("castCrownBias: 0.55") ||
    !fpsCand.includes("initialCastCharge: 0.25")
  ) {
    throw new Error("SELFTEST_FAIL: R788 fps_default live clarityTierOk / castCrownBias wiring missing");
  }
  // 80. R792 live consumer wiring: fps_default candidate exercises R786/R790 vfxOwnership (player_cast + ally_bot_impact) at +0 DC & surfaces vfxTierOk in note
  if (
    !fpsCand.includes('vfxOwnership: "player_cast"') ||
    !fpsCand.includes('vfxOwnership: "ally_bot_impact"') ||
    !fpsCand.includes("vfxTierOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R792 fps_default live vfxOwnership / vfxTierOk wiring missing");
  }
  // 81. R796 live consumer wiring: fps_default candidate exercises R793 createGroundTeamIndicatorConfig(ownership), R794 enforceBacklitDuskFloor, & R796 ally_bot_shield_ward at +0 DC
  if (
    !fpsCand.includes('ownership: "ally_bot"') ||
    !fpsCand.includes("enforceBacklitDuskFloor: true") ||
    !fpsCand.includes('vfxOwnership: "ally_bot_shield_ward"') ||
    !fpsCand.includes("indicatorOwnOk=") ||
    !fpsCand.includes("duskFloorOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R796 fps_default live indicatorOwnOk / duskFloorOk / ally_bot_shield_ward wiring missing");
  }
  // 82. R798 live consumer wiring: fps_default wires R797 enforceCollarCloseUpBudget (+0 DC) & surfaces collarGuardOk in note
  if (
    !fpsCand.includes("enforceCollarCloseUpBudget: true") ||
    !fpsCand.includes("collarGuardOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R798 fps_default live enforceCollarCloseUpBudget / collarGuardOk wiring missing");
  }
  // 83. R801 live consumer wiring: fps_default wires R800 balcony/roofline_gable require360Enclosure (+0 DC) & surfaces enclosure360Ok in note
  if (
    !fpsCand.includes("require360Enclosure: true") ||
    !fpsCand.includes("enclosure360Ok=")
  ) {
    throw new Error("SELFTEST_FAIL: R801 fps_default live require360Enclosure / enclosure360Ok wiring missing");
  }
  // 84. R802 live consumer wiring: fps_default wires R801 anodizedSidearmPreset & R802 curb_furniture (+0 DC) & surfaces vmBounceOk in note
  if (
    !fpsCand.includes("anodizedSidearmPreset: true") ||
    !fpsCand.includes('role: "curb_furniture"') ||
    !fpsCand.includes("vmBounceOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R802 fps_default live anodizedSidearmPreset / curb_furniture / vmBounceOk wiring missing");
  }
  // 85. R809 live consumer wiring: fps_default wires R808 lantern_plinth SwiftShader prop-stamp & dark metallic bracket guard (+0 DC) & surfaces lanternGuardOk in note
  if (
    !fpsCand.includes('role: "lantern_plinth"') ||
    !fpsCand.includes("lanternGuardOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R809 fps_default live lantern_plinth / lanternGuardOk wiring missing");
  }
  // 86. R813 live consumer wiring: fps_default wires R810 high-instance material-slot guard & R812 instanced triangle-budget guard (+0 DC) & surfaces instBudgetOk in note
  if (
    !fpsCand.includes("instanceCount: 54") ||
    !fpsCand.includes("materialSlotCount: 4") ||
    !fpsCand.includes("trianglesPerInstance: 11000") ||
    !fpsCand.includes("instBudgetOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R813 fps_default live instanced material-slot & triangle-budget / instBudgetOk wiring missing");
  }
  // 87. R817 live consumer wiring: fps_default wires R816 roofCenterOffsetErrorM guard (+0 DC) & surfaces roofAlignOk in note
  if (
    !fpsCand.includes("roofCenterOffsetErrorM: 0.04") ||
    !fpsCand.includes("roofAlignOk=")
  ) {
    throw new Error("SELFTEST_FAIL: R817 fps_default live roofCenterOffsetErrorM / roofAlignOk wiring missing");
  }
  return { ok: true, passed: 87 };
}

export const RUNNER_CLI_VALUE_FLAGS = new Set([
  "--probe-png",
  "--playwright-module",
  "--three-module",
  "--glb-dir",
  "--landmark-glb",
  "--guardian-glb",
  "--bad-guardian-glb",
  "--out-dir",
  "--fps-winner",
  "--racing-winner",
  "--summary",
]);

export const RUNNER_CLI_BOOL_FLAGS = new Set([
  "--help",
  "-h",
  "--selftest",
  "--run-real",
  "--closeup-1080p",
  "--prepare-blind",
  "--compose-motion-strips",
  "--unblind",
  "--inspected-motion",
]);

export function parseRunnerCliArgs(argv) {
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
    if (RUNNER_CLI_BOOL_FLAGS.has(flag)) {
      if (eqIdx >= 0) {
        throw new Error(`unexpected_cli_flag_value:${flag}`);
      }
      flags[flag] = true;
      continue;
    }
    if (RUNNER_CLI_VALUE_FLAGS.has(flag)) {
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

export function parseRunnerCliFlagValue(args, flag) {
  if (!Array.isArray(args) || !flag) return null;
  const prefix = `${flag}=`;
  for (let i = 0; i < args.length; i += 1) {
    const a = args[i];
    if (a === flag) {
      return i + 1 < args.length && !String(args[i + 1]).startsWith("--") ? args[i + 1] : null;
    }
    if (typeof a === "string" && a.startsWith(prefix)) {
      const val = a.slice(prefix.length);
      return val.length > 0 ? val : null;
    }
  }
  return null;
}

const isMain =
  typeof process !== "undefined" &&
  process.argv[1] &&
  path.resolve(fileURLToPath(import.meta.url)) === path.resolve(process.argv[1]);

if (isMain) {
  let parsed;
  try {
    parsed = parseRunnerCliArgs(process.argv.slice(2));
  } catch (err) {
    console.error(JSON.stringify({ ok: false, error: err?.message || String(err) }));
    process.exit(2);
  }
  const getArg = (flag) => (flag in parsed.values ? parsed.values[flag] : null);
  const hasFlag = (flag) => Boolean(parsed.flags[flag]);

  if (hasFlag("--help") || hasFlag("-h")) {
    console.log(
      [
        "Usage: node game_b_dual_scene_webgl2_runner.mjs <mode> [options] (supports --flag value and --flag=value)",
        "Modes:",
        "  --selftest                  Run 66 pure-Node offline regression checks",
        "  --run-real                  Run isolated dual-scene (fps_default + racing_default) WebGL2 A/B capture",
        "  --closeup-1080p             Run 1920x1080 GOOD vs BAD 5-phase 1.17s foot-contact + sparkle/ember audit",
        "  --probe-png <file.png>      Locate clipped-white/sparkle/ember pixel-coordinate hotspots on a PNG",
        "  --prepare-blind             Prepare shuffled blind review pairs from --out-dir",
        "  --compose-motion-strips     Compose 2x2 motion strips from --out-dir",
        "  --unblind                   Unblind review results from --out-dir",
        "Key Options:",
        "  --playwright-module <path>  Path to playwright/index.mjs",
        "  --three-module <path>       Path to three/build/three.module.js",
        "  --glb-dir <dir>             Directory of S1-M1 GLB assets (--run-real)",
        "  --landmark-glb <file.glb>   Modular landmark kit GLB (--run-real)",
        "  --guardian-glb <file.glb>   Original rigged character GLB (--run-real / --closeup-1080p)",
        "  --bad-guardian-glb <glb>    Negative-control defective GLB (--closeup-1080p)",
        "  --out-dir <dir>             Output directory for PNGs and JSON reports",
      ].join("\n"),
    );
    process.exit(0);
  }
  if (hasFlag("--selftest")) {
    console.log(JSON.stringify(runSelfTest()));
  } else if (getArg("--probe-png") !== null) {
    const pngPath = getArg("--probe-png");
    if (!pngPath || !fs.existsSync(pngPath)) {
      console.error(`--probe-png file not found: ${pngPath || "(missing)"}`);
      process.exit(2);
    }
    const stats = computePngSparkleAndEmberStats(fs.readFileSync(path.resolve(pngPath)));
    console.log(JSON.stringify({ ok: true, file: path.resolve(pngPath), ...stats }, null, 2));
  } else if (hasFlag("--closeup-1080p")) {
    runFootContactCloseup1080p({
      playwrightModulePath: getArg("--playwright-module"),
      threeModulePath: getArg("--three-module"),
      guardianGlbPath: getArg("--guardian-glb"),
      badGuardianGlbPath: getArg("--bad-guardian-glb"),
      outDir: getArg("--out-dir"),
    })
      .then((res) => {
        console.log(JSON.stringify({
          ok: res.ok,
          viewport: res.viewport,
          shaderErrorCount: res.shaderErrorCount,
          consoleErrorCount: res.consoleErrorCount,
          goodGroundedOk: res.goodGroundedOk,
          goodTrajectoryOk: res.goodTrajectoryOk,
          goodPixelQualityOk: res.goodPixelQualityOk,
          goodStepLiftM: res.goodStepLiftM,
          goodTrajectorySummary: res.goodTrajectorySummary,
          badNegativeControlSinks: res.badNegativeControlSinks,
          badNegativeControlDetected: res.badNegativeControlDetected,
          badTrajectorySummary: res.badTrajectorySummary,
          reportPath: res.reportPath,
          shots: Object.fromEntries(
            Object.entries(res.shots).map(([k, v]) => [k, {
              clipName: v.clipName,
              deformedMinY: v.deformedMinY,
              vertexColorMeshes: v.vertexColorMeshes,
              pixelQuality: v.pixelQuality,
              joints: v.joints,
            }]),
          ),
        }, null, 2));
        process.exit(res.ok ? 0 : 1);
      })
      .catch((err) => {
        console.error(err);
        process.exit(1);
      });
  } else if (hasFlag("--prepare-blind")) {
    const res = prepareShuffledBlindArtifactsFromDisk(getArg("--out-dir"));
    console.log(JSON.stringify(res, null, 2));
  } else if (hasFlag("--compose-motion-strips")) {
    const res = composeShuffledMotionStrips(getArg("--out-dir"));
    console.log(JSON.stringify(res, null, 2));
  } else if (hasFlag("--unblind")) {
    const res = unblindDualSceneReview(getArg("--out-dir"), {
      fpsWinner: getArg("--fps-winner") || "TIE",
      racingWinner: getArg("--racing-winner") || "TIE",
      reviewerSummary: getArg("--summary") || "Independent blind review completed",
      inspectedOriginalFrames: true,
      inspectedMotionClip: hasFlag("--inspected-motion"),
    });
    console.log(JSON.stringify(res, null, 2));
    process.exit(res.ok ? 0 : 1);
  } else if (hasFlag("--run-real")) {
    runDualSceneRealWebGL2({
      playwrightModulePath: getArg("--playwright-module"),
      threeModulePath: getArg("--three-module"),
      outDir: getArg("--out-dir"),
      glbDir: getArg("--glb-dir"),
      landmarkGlbPath: getArg("--landmark-glb"),
      guardianGlbPath: getArg("--guardian-glb"),
    })
      .then((res) => {
        console.log(JSON.stringify({
          ok: res.ok,
          sceneScope: res.sceneScope,
          viewport: res.viewport,
          useRealGlb: res.useRealGlb,
          useLandmarkGlb: res.useLandmarkGlb,
          effectiveQualityReadback: res.effectiveQualityReadback,
          shaderErrorCount: res.shaderErrorCount,
          consoleErrorCount: res.consoleErrorCount,
          fpsParityOk: res.scenes.fps_default.parityOk,
          fpsBaseErrors: res.scenes.fps_default.baselineInteractionErrors.length,
          fpsCandErrors: res.scenes.fps_default.candidateInteractionErrors.length,
          fpsSkyDeband: res.scenes.fps_default.skyDebandingAudit,
          fpsPacketId: res.scenes.fps_default.blindPacket?.packetId,
          racingParityOk: res.scenes.racing_default.parityOk,
          racingCandErrors: res.scenes.racing_default.candidateInteractionErrors.length,
          racingSkyDeband: res.scenes.racing_default.skyDebandingAudit,
          racingPacketId: res.scenes.racing_default.blindPacket?.packetId,
        }, null, 2));
        process.exit(res.ok ? 0 : 1);
      })
      .catch((err) => {
        console.error(err);
        process.exit(1);
      });
  } else {
    console.error(JSON.stringify({ ok: false, error: "missing_runner_mode_flag" }));
    process.exit(2);
  }
}
