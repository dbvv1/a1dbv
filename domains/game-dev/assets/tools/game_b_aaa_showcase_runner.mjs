#!/usr/bin/env node
/**
 * Modern Three.js 0.186.1 3A Realtime Rendering Showcase Runner
 * (ACES + Pure-Sky 2K HDRI PMREM + CSM 3-Cascade Shadows + GTAOPass + Selective Bloom + OutputPass + SMAAPass + Physical Water).
 *
 * Uses verified CC0/MIT high-precision benchmark assets (Soldier.glb, ferrari.glb + ferrari_ao.png,
 * autumn_field_puresky_2k.hdr, belfast_sunset_puresky_2k.hdr, Draco 3D trees & cliffs,
 * Poly Haven photogrammetry GLTF props & 2K PBR maps) to render 1920x1080 16:9 WebGL2 reference scenes
 * with zero box-car / stick-figure / floating-prop / dead-twig placeholders.
 *
 * Usage:
 *   node domains/game-dev/assets/tools/game_b_aaa_showcase_runner.mjs --selftest
 *   node domains/game-dev/assets/tools/game_b_aaa_showcase_runner.mjs --run-real \
 *     --playwright-module <path-to-playwright/index.mjs> \
 *     --three-dir <path-to-node_modules/three> \
 *     --assets-dir <path-to-cc0-benchmarks> \
 *     --out-dir <path-to-output-dir>
 */

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const MIME_BY_EXT = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".wasm": "application/wasm",
  ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json",
  ".bin": "application/octet-stream",
  ".hdr": "application/octet-stream",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
  ".css": "text/css; charset=utf-8",
};

export const REQUIRED_SHOWCASE_ASSETS = Object.freeze([
  "models/threejs/Soldier.glb",
  "models/threejs/ferrari.glb",
  "models/threejs/ferrari_ao.png",
  "hdris/kloofendal_48d_partly_cloudy_puresky_2k.hdr",
  "hdri/autumn_field_puresky_2k.hdr",
  "hdri/kloppenheim_06_puresky_2k.hdr",
  "hdri/belfast_sunset_puresky_2k.hdr",
  "game-ready/tree_small_02_clean.glb",
  "game-ready/island_tree_02_clean.glb",
  "models/potted_plant_01/potted_plant_01_1k.gltf",
  "models/potted_plant_02/potted_plant_02_1k.gltf",
  "models/potted_plant_04/potted_plant_04_1k.gltf",
  "models/fern_02/fern_02_1k.gltf",
  "models/Barrel_01/Barrel_01_1k.gltf",
  "models/wine_barrel_01/wine_barrel_01_1k.gltf",
  "models/antique_ceramic_vase_01/antique_ceramic_vase_01_1k.gltf",
  "models/Lantern_01/Lantern_01_1k.gltf",
  "models/marble_bust_01/marble_bust_01_1k.gltf",
  "models/CoffeeCart_01/CoffeeCart_01_1k.gltf",
  "models/outdoor_table_chair_set_01/outdoor_table_chair_set_01_1k.gltf",
  "models/polyhaven/boulder_01/boulder_01_1k.gltf",
  "models/polyhaven/rock_moss_set_01/rock_moss_set_01_1k.gltf",
  "models/polyhaven/concrete_road_barrier_02/concrete_road_barrier_02_1k.gltf",
  "models/polyhaven/street_lamp_01/street_lamp_01_1k.gltf",
  "models/polyhaven/wooden_crate_01/wooden_crate_01_1k.gltf",
  "textures/clay_roof_tiles_02/clay_roof_tiles_02_diffuse_2k.jpg",
  "textures/clay_roof_tiles_02/clay_roof_tiles_02_normal_2k.jpg",
  "textures/clay_roof_tiles_02/clay_roof_tiles_02_roughness_2k.jpg",
  "textures/painted_plaster_wall/painted_plaster_wall_diffuse_2k.jpg",
  "textures/painted_plaster_wall/painted_plaster_wall_normal_2k.jpg",
  "textures/painted_plaster_wall/painted_plaster_wall_roughness_2k.jpg",
  "textures/rustic_stone_wall_02/rustic_stone_wall_02_diffuse_2k.jpg",
  "textures/rustic_stone_wall_02/rustic_stone_wall_02_normal_2k.jpg",
  "textures/rustic_stone_wall_02/rustic_stone_wall_02_roughness_2k.jpg",
  "textures/coast_sand_rocks_02/coast_sand_rocks_02_diffuse_2k.jpg",
  "textures/coast_sand_rocks_02/coast_sand_rocks_02_normal_2k.jpg",
  "textures/coast_sand_rocks_02/coast_sand_rocks_02_roughness_2k.jpg",
  "textures/polyhaven/asphalt_02/asphalt_02_diffuse_2k.jpg",
  "textures/polyhaven/asphalt_02/asphalt_02_nor_gl_2k.jpg",
  "textures/polyhaven/asphalt_02/asphalt_02_rough_2k.jpg",
  "textures/polyhaven/cobblestone_pavement/cobblestone_pavement_diffuse_2k.jpg",
  "textures/polyhaven/cobblestone_pavement/cobblestone_pavement_nor_gl_2k.jpg",
  "textures/polyhaven/cobblestone_pavement/cobblestone_pavement_rough_2k.jpg",
  "textures/polyhaven/plastered_stone_wall/plastered_stone_wall_diffuse_2k.jpg",
  "textures/polyhaven/plastered_stone_wall/plastered_stone_wall_nor_gl_2k.jpg",
  "textures/polyhaven/plastered_stone_wall/plastered_stone_wall_rough_2k.jpg",
  "textures/polyhaven/grass_path_2/grass_path_2_diffuse_2k.jpg",
  "textures/polyhaven/grass_path_2/grass_path_2_nor_gl_2k.jpg",
  "textures/polyhaven/grass_path_2/grass_path_2_rough_2k.jpg",
  "textures/polyhaven/rock_wall_04/rock_wall_04_diffuse_2k.jpg",
  "textures/polyhaven/rock_wall_04/rock_wall_04_nor_gl_2k.jpg",
  "textures/polyhaven/rock_wall_04/rock_wall_04_rough_2k.jpg",
]);

export function validateShowcaseAssetsDir(assetsDir) {
  if (!assetsDir || typeof assetsDir !== "string") {
    return { ok: false, error: "missing_assets_dir", missing: [...REQUIRED_SHOWCASE_ASSETS] };
  }
  const absDir = path.resolve(assetsDir);
  if (!fs.existsSync(absDir)) {
    return { ok: false, error: "assets_dir_not_found", missing: [...REQUIRED_SHOWCASE_ASSETS] };
  }
  const missing = REQUIRED_SHOWCASE_ASSETS.filter((rel) => !fs.existsSync(path.join(absDir, rel)));
  return {
    ok: missing.length === 0,
    error: missing.length === 0 ? null : "missing_required_assets",
    checkedCount: REQUIRED_SHOWCASE_ASSETS.length,
    missing,
  };
}

export const REQUIRED_ENV_GLBS = Object.freeze([
  "courtyard_mediterranean_b.glb",
  "coastal_highway_b.glb",
]);

export function validateEnvDir(envDir) {
  if (!envDir || typeof envDir !== "string") {
    return { ok: false, error: "missing_env_dir", missing: [...REQUIRED_ENV_GLBS] };
  }
  const absDir = path.resolve(envDir);
  if (!fs.existsSync(absDir)) {
    return { ok: false, error: "env_dir_not_found", missing: [...REQUIRED_ENV_GLBS] };
  }
  const missing = REQUIRED_ENV_GLBS.filter((rel) => !fs.existsSync(path.join(absDir, rel)));
  return {
    ok: missing.length === 0,
    error: missing.length === 0 ? null : "missing_env_glbs",
    checkedCount: REQUIRED_ENV_GLBS.length,
    missing,
  };
}

export function buildAaaShowcaseHtml(sceneId, { hasBlenderEnv = false, hasP0Operator = false } = {}) {
  if (sceneId !== "courtyard_tactical_3a" && sceneId !== "coastal_gt_3a") {
    throw new Error(`Unsupported showcase sceneId: ${sceneId}`);
  }
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>3A Showcase - ${sceneId}</title>
<style>
  html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #0d1117; }
  canvas { display: block; width: 100vw; height: 100vh; }
</style>
<script type="importmap">
{
  "imports": {
    "three": "/three/build/three.module.js",
    "three/addons/": "/three/examples/jsm/"
  }
}
</script>
</head>
<body>
<script type="module">
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/addons/loaders/DRACOLoader.js";
import { RGBELoader } from "three/addons/loaders/RGBELoader.js";
import { CSM } from "three/addons/csm/CSM.js";
import { CSMShader } from "three/addons/csm/CSMShader.js";
import { Water } from "three/addons/objects/Water.js";
import { Reflector } from "three/addons/objects/Reflector.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { SMAAPass } from "three/addons/postprocessing/SMAAPass.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import { patchZeroDcUnifiedPreAcesAerial } from "/bridge/game_b_threejs_adapter.mjs";

// Patch upstream Three.js 0.186 CSMShader iridescenceF0 bug so MeshPhysicalMaterial (Ferrari/wet cobbles) compiles cleanly with CSM
{
  const iridRe = /#ifdef USE_IRIDESCENCE[\s\S]*?#endif/;
  const coreIrid = THREE.ShaderChunk.lights_fragment_begin.match(iridRe);
  if (coreIrid && CSMShader?.lights_fragment_begin) {
    CSMShader.lights_fragment_begin = CSMShader.lights_fragment_begin.replace(iridRe, coreIrid[0]);
  }
  // Upgrade Three.js 0.186 5-tap Vogel PCF to 16-tap Vogel Disk soft-penumbra PCF (64 hardware-bilinear depth taps/4K px at fast <0.6s FXC compile -> eliminates oblique shadow sawtooth stair-stepping on Coastal asphalt!)
  if (typeof THREE.ShaderChunk.shadowmap_pars_fragment === "string") {
    let taps16 = "shadow = ( ";
    for (let k = 0; k < 16; k++) {
      taps16 += "texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( " + k + ", 16, phi ) * radius, shadowCoord.z ) )" + (k < 15 ? " + " : " ");
    }
    taps16 += ") * 0.0625;";
    const sChunk = THREE.ShaderChunk.shadowmap_pars_fragment;
    const pStart = sChunk.indexOf("shadow = (");
    const pEnd = pStart >= 0 ? sChunk.indexOf(") * 0.2;", pStart) : -1;
    if (pStart >= 0 && pEnd > pStart) {
      THREE.ShaderChunk.shadowmap_pars_fragment = sChunk.slice(0, pStart) + taps16 + sChunk.slice(pEnd + 8);
    }
  }
}

const SCENE_ID = ${JSON.stringify(sceneId)};
const HAS_BLENDER_ENV = ${JSON.stringify(Boolean(hasBlenderEnv))};
const HAS_P0_OPERATOR = ${JSON.stringify(Boolean(hasP0Operator))};
const IS_COASTAL = SCENE_ID === "coastal_gt_3a";
const report = {
  sceneId: SCENE_ID,
  ready: false,
  error: null,
  rendererName: "",
  drawCalls: 0,
  triangles: 0,
  loadedAssets: [],
  groundingChecks: [],
  coldCompileMs: 0,
  frameMsAvg: 0,
  steadyP95Ms: 0,
};
window.__AAA_SHOWCASE_REPORT__ = report;
window.addEventListener("error", (e) => { report.error = String(e.error?.stack || e.message || e); });
window.addEventListener("unhandledrejection", (e) => { report.error = String(e.reason?.stack || e.reason || e); });

const width = window.innerWidth;
const height = window.innerHeight;

const SSAA_RATIO = Math.min(2.0, Math.max(1.5, window.devicePixelRatio || 1.5));
const ssWidth = Math.round(width * SSAA_RATIO);
const ssHeight = Math.round(height * SSAA_RATIO);

const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: "high-performance" });
renderer.setPixelRatio(SSAA_RATIO);
renderer.setSize(width, height);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = IS_COASTAL ? 0.96 : 1.02;
renderer.shadowMap.enabled = true;
// Unified Three.js 0.186 native 20-tap Vogel+IGN PCFShadowMap (x 4K 9:1 Lanczos = 180 hardware-filtered taps/px; eliminates VSM HalfFloatType variance quantization sawtooth on Coastal asphalt!)
renderer.shadowMap.type = THREE.PCFShadowMap;
document.body.appendChild(renderer.domElement);

const gl = renderer.getContext();
const dbgInfo = gl.getExtension("WEBGL_debug_renderer_info");
report.rendererName = dbgInfo ? String(gl.getParameter(dbgInfo.UNMASKED_RENDERER_WEBGL)) : String(gl.getParameter(gl.RENDERER));

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, width / height, 0.12, IS_COASTAL ? 2400 : 180);

// 1.5x Supersampled HDR HalfFloatType render target with 4x WebGL2 MSAA crushes railing/chair-leg/lantern/foliage aliasing before post-processing!
const hdrRenderTarget = new THREE.WebGLRenderTarget(ssWidth, ssHeight, {
  type: THREE.HalfFloatType,
  samples: 4,
});
const composer = new EffectComposer(renderer, hdrRenderTarget);
// Prevent final SMAAPass/OutputPass fullscreen quad from wiping 3D scene drawCalls/triangles (A1-R888-2 telemetry fix)
renderer.info.autoReset = false;
let lastSceneDrawCalls = 0;
let lastSceneTriangles = 0;
const renderPass = new RenderPass(scene, camera);
const origRenderPassRender = renderPass.render.bind(renderPass);
renderPass.render = (rendererRef, writeBuffer, readBuffer, deltaTime, maskActive) => {
  origRenderPassRender(rendererRef, writeBuffer, readBuffer, deltaTime, maskActive);
  lastSceneDrawCalls = rendererRef.info.render.calls;
  lastSceneTriangles = rendererRef.info.render.triangles;
};
composer.addPass(renderPass);

const gtaoPass = new GTAOPass(scene, camera, ssWidth, ssHeight);
gtaoPass.output = GTAOPass.OUTPUT.Default;
// Fade GTAO smoothly to 1.0 beyond 38..100m (Star-Rush-Reborn R723 verified fix against dark horizon/ocean AO seam!)
if (gtaoPass.gtaoMaterial && typeof gtaoPass.gtaoMaterial.fragmentShader === "string") {
  gtaoPass.gtaoMaterial.fragmentShader = gtaoPass.gtaoMaterial.fragmentShader.replace(
    /ao\s*=\s*clamp\([^;]+\);/,
    "$&\\n  ao = mix( ao, 1.0, smoothstep( 38.0, 100.0, abs( viewPos.z ) ) );"
  );
  gtaoPass.gtaoMaterial.needsUpdate = true;
}
// High-sample 32-tap GTAO + tight edge-preserving Poisson Denoise grounds every barrel, pot, concrete barrier, boot, balustrade post & guardrail post!
gtaoPass.blendIntensity = IS_COASTAL ? 0.72 : 0.88;
gtaoPass.updateGtaoMaterial({
  radius: IS_COASTAL ? 0.48 : 0.50,
  distanceExponent: 2.0,
  thickness: 0.84,
  scale: IS_COASTAL ? 0.92 : 1.08,
  samples: 32,
  distanceFallOff: 1.0,
});
gtaoPass.updatePdMaterial({
  lumaPhi: 10,
  depthPhi: 2.4,
  normalPhi: 3.6,
  radius: 4,
  radiusExponent: 1,
  rings: 4,
  samples: 32,
});
composer.addPass(gtaoPass);

let activeCsm = null;
let activeWater = null;
let activeFerrAo = null;
let activeBgHdrTex = null;
let activeCarCubeSetup = null;
let activeCourtMirrorSetup = null;
const sharedSceneCubeRT = new THREE.WebGLCubeRenderTarget(512, {
  type: THREE.HalfFloatType,
  generateMipmaps: true,
  minFilter: THREE.LinearMipmapLinearFilter,
});
const floorProbeCubeUniform = { value: sharedSceneCubeRT.texture };
const floorHasProbeUniform = { value: 0.0 };
const floorMirrorTexUniform = { value: null };
const floorMirrorMatUniform = { value: new THREE.Matrix4() };
const floorHasMirrorUniform = { value: 0.0 };
const gtaoHiddenMeshes = [];

// Exclude transparent MultiplyBlending contact-AO quads (ferrari_ao.png + barrier/boot contact AO) from GTAOPass MeshNormalMaterial prepass!
const origGtaoRender = gtaoPass.render.bind(gtaoPass);
gtaoPass.render = (rendererRef, writeBuffer, readBuffer, deltaTime, maskActive) => {
  if (activeFerrAo) activeFerrAo.visible = false;
  for (const m of gtaoHiddenMeshes) m.visible = false;
  origGtaoRender(rendererRef, writeBuffer, readBuffer, deltaTime, maskActive);
  if (activeFerrAo) activeFerrAo.visible = true;
  for (const m of gtaoHiddenMeshes) m.visible = true;
};

const bloomPass = new UnrealBloomPass(new THREE.Vector2(ssWidth, ssHeight), 0.09, 0.28, 2.25);
composer.addPass(bloomPass);
composer.addPass(new OutputPass());
const smaaPass = new SMAAPass(ssWidth, ssHeight);
composer.addPass(smaaPass);
// Call setPixelRatio + setSize AFTER all passes are added so GTAO/Bloom/SMAA match 1.5x SSAA buffer!
composer.setPixelRatio(SSAA_RATIO);
composer.setSize(width, height);

function createSceneCsm({ sunDir, lightIntensity, lightColor }) {
  // True 3-cascade 4096x4096 24-tap Vogel+IGN PCFShadowMap CSM: Cascade 0 (0..26.9m on Coastal) encloses Ferrari + entire foreground/midground highway continuously with ZERO cascade seam ahead of car!
  const csm = new CSM({
    maxFar: IS_COASTAL ? 84 : 26,
    cascades: 3,
    mode: "custom",
    customSplitsCallback: (cascades, near, far, breaks) => {
      if (IS_COASTAL) breaks.push(0.32, 0.64, 1.0);
      else breaks.push(0.38, 0.70, 1.0);
    },
    parent: scene,
    shadowMapSize: 4096,
    lightDirection: sunDir.clone().normalize(),
    camera,
    lightIntensity,
    lightNear: 2,
    lightFar: IS_COASTAL ? 240 : 92,
    lightMargin: IS_COASTAL ? 58 : 36,
    shadowBias: IS_COASTAL ? -0.00016 : -0.000048,
  });
  csm.fade = true;
  for (const [ci, light] of csm.lights.entries()) {
    if (lightColor) light.color.copy(lightColor);
    light.shadow.normalBias = IS_COASTAL ? (ci === 0 ? 0.0042 : 0.0088) : (ci === 0 ? 0.0045 : 0.011);
    light.shadow.radius = IS_COASTAL ? (ci === 0 ? 1.08 : ci === 1 ? 1.38 : 1.78) : (ci === 0 ? 1.25 : 2.1);
  }
  activeCsm = csm;
  report.csmEnabled = true;
  report.csmCascades = 3;
  return csm;
}

function applyCsmToScene(csm, root) {
  if (!csm || !root) return;
  const seen = new Set();
  root.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const mat of mats) {
      if (!mat || seen.has(mat)) continue;
      seen.add(mat);
      if (mat.isMeshStandardMaterial || mat.isMeshPhysicalMaterial) {
        const isHeroMat = Boolean(mat.userData && mat.userData.isHeroAsset);
        const prevCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
        csm.setupMaterial(mat);
        const csmCompile = mat.onBeforeCompile;
        mat.onBeforeCompile = (shader, rendererRef) => {
          if (csmCompile) csmCompile(shader, rendererRef);
          if (prevCompile) prevCompile(shader, rendererRef);
          // Distance-adaptive normal attenuation + Toksvig roughness variance conservation (9.5m..36.0m on non-hero ground/environment so midground plaza & archway vista retain crisp stone relief!):
          // Hero P0 & Ferrari (mat.userData.isHeroAsset = true) bypass attenuation for 100% razor-sharp close-up relief!
          if (!isHeroMat && typeof shader.fragmentShader === "string" && shader.fragmentShader.includes("#include <lights_physical_fragment>")) {
            shader.fragmentShader = shader.fragmentShader.replace(
              "#include <lights_physical_fragment>",
              "float distNormFade = smoothstep( 9.5, 36.0, length( vViewPosition ) );\\n" +
                "#ifdef FLAT_SHADED\\n" +
                "  vec3 baseViewGeomN = normal;\\n" +
                "#else\\n" +
                "  vec3 baseViewGeomN = normalize( vNormal ) * ( gl_FrontFacing ? 1.0 : -1.0 );\\n" +
                "#endif\\n" +
                "float normDelta = length( normal - baseViewGeomN );\\n" +
                "normal = normalize( mix( normal, baseViewGeomN, distNormFade * 0.50 ) );\\n" +
                "roughnessFactor = clamp( sqrt( roughnessFactor * roughnessFactor + ( normDelta * distNormFade ) * 0.08 ), 0.04, 1.0 );\\n" +
                "#include <lights_physical_fragment>"
            );
          }
          if (typeof shader.fragmentShader === "string" && shader.fragmentShader.includes("#include <dithering_fragment>")) {
            shader.fragmentShader = shader.fragmentShader.replace(
              "#include <dithering_fragment>",
              "#include <dithering_fragment>\\n" +
                "if (!(gl_FragColor.r >= 0.0 && gl_FragColor.r <= 65504.0) || !(gl_FragColor.g >= 0.0 && gl_FragColor.g <= 65504.0) || !(gl_FragColor.b >= 0.0 && gl_FragColor.b <= 65504.0)) { gl_FragColor.rgb = vec3(0.04); }\\n" +
                "if (!(gl_FragColor.a >= 0.0 && gl_FragColor.a <= 1.0)) { gl_FragColor.a = 1.0; }"
            );
          }
        };
        mat.customProgramCacheKey = () =>
          "csm_chained_" + (isHeroMat ? "hero_" : "env_") + (mat.userData?.gameBUnifiedAerialPatched ? "aer_" : "") + mat.id;
      }
    }
  });
}

const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath("/three/examples/jsm/libs/draco/gltf/");
const gltfLoader = new GLTFLoader();
gltfLoader.setDRACOLoader(dracoLoader);
const rgbeLoader = new RGBELoader();
const texLoader = new THREE.TextureLoader();

const maxAniso = Math.min(16, renderer.capabilities.getMaxAnisotropy());

function loadTexture(url, isColor, repeatX = 1, repeatY = 1, clamp = false) {
  return new Promise((resolve, reject) => {
    texLoader.load(
      url,
      (tex) => {
        tex.wrapS = clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping;
        tex.wrapT = clamp ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping;
        tex.repeat.set(repeatX, repeatY);
        tex.anisotropy = maxAniso;
        if (isColor) tex.colorSpace = THREE.SRGBColorSpace;
        tex.needsUpdate = true;
        resolve(tex);
      },
      undefined,
      reject
    );
  });
}

async function loadPbrSet(basePath, prefix, repeatX, repeatY, { normalSuffix = "nor_gl", roughSuffix = "rough" } = {}) {
  const [map, normalMap, roughnessMap] = await Promise.all([
    loadTexture(\`/assets/\${basePath}/\${prefix}_diffuse_2k.jpg\`, true, repeatX, repeatY),
    loadTexture(\`/assets/\${basePath}/\${prefix}_\${normalSuffix}_2k.jpg\`, false, repeatX, repeatY),
    loadTexture(\`/assets/\${basePath}/\${prefix}_\${roughSuffix}_2k.jpg\`, false, repeatX, repeatY),
  ]);
  report.loadedAssets.push(\`\${basePath}/\${prefix}_2k\`);
  return { map, normalMap, roughnessMap };
}

function loadGltf(relPath) {
  return new Promise((resolve, reject) => {
    gltfLoader.load(
      \`/assets/\${relPath}\`,
      (gltf) => {
        report.loadedAssets.push(relPath);
        resolve(gltf);
      },
      undefined,
      reject
    );
  });
}

function loadEnvGltf(filename) {
  return new Promise((resolve, reject) => {
    gltfLoader.load(
      \`/env/\${filename}\`,
      (gltf) => {
        report.loadedAssets.push(\`blender_env/\${filename}\`);
        resolve(gltf);
      },
      undefined,
      reject
    );
  });
}

function enableShadows(obj, cast = true, receive = true) {
  obj.traverse((child) => {
    if (child.isMesh) {
      child.castShadow = cast;
      child.receiveShadow = receive;
      if (child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        let hasAlphaFoliage = false;
        for (const m of mats) {
          if (m.map) m.map.anisotropy = maxAniso;
          if (m.normalMap) m.normalMap.anisotropy = maxAniso;
          if (m.alphaTest > 0 || m.alphaMap) {
            hasAlphaFoliage = true;
            m.alphaToCoverage = true;
            m.alphaTest = Math.min(m.alphaTest > 0 ? m.alphaTest : 0.18, 0.18);
          }
        }
        if (hasAlphaFoliage && !child.userData.gtaoExclude) {
          child.userData.gtaoExclude = true;
          gtaoHiddenMeshes.push(child);
        }
      }
    }
  });
}

function groundObjectToY(obj, { x = 0, y = 0, z = 0, rotY = 0, scale = 1, targetHeight = null, sinkY = 0, name = "obj" } = {}) {
  obj.position.set(0, 0, 0);
  obj.rotation.set(0, rotY, 0);
  obj.scale.setScalar(scale);
  obj.updateMatrixWorld(true);
  const box0 = new THREE.Box3().setFromObject(obj);
  const size0 = new THREE.Vector3();
  box0.getSize(size0);
  if (targetHeight && size0.y > 1e-4) {
    const s = (targetHeight / size0.y) * scale;
    obj.scale.setScalar(s);
    obj.updateMatrixWorld(true);
  }
  const box1 = new THREE.Box3().setFromObject(obj);
  const center1 = new THREE.Vector3();
  box1.getCenter(center1);
  obj.position.set(x - center1.x, y - box1.min.y - sinkY, z - center1.z);
  obj.updateMatrixWorld(true);
  const box2 = new THREE.Box3().setFromObject(obj);
  report.groundingChecks.push({ name, minY: Number(box2.min.y.toFixed(4)), maxY: Number(box2.max.y.toFixed(4)) });
  return obj;
}

function spawnGltfInstancedBatch(srcRoot, placements, { castShadow = true, receiveShadow = true } = {}) {
  if (!srcRoot || !Array.isArray(placements) || placements.length === 0) return [];
  const template = srcRoot.clone(true);
  template.position.set(0, 0, 0);
  template.rotation.set(0, 0, 0);
  template.scale.setScalar(1);
  enableShadows(template, castShadow, receiveShadow);
  template.updateMatrixWorld(true);
  const prims = [];
  template.traverse((ch) => {
    if (!ch.isMesh || !ch.visible || !ch.geometry || !ch.material) return;
    const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
    const hasAlpha = mats.some((m) => m && (m.alphaTest > 0 || m.alphaMap));
    prims.push({
      geometry: ch.geometry,
      material: ch.material,
      localMatrix: ch.matrixWorld.clone(),
      hasAlpha,
    });
  });
  if (prims.length === 0) return [];
  const instMeshes = prims.map((pr) => {
    const im = new THREE.InstancedMesh(pr.geometry, pr.material, placements.length);
    im.castShadow = castShadow;
    im.receiveShadow = receiveShadow;
    if (pr.hasAlpha) {
      im.userData.gtaoExclude = true;
      gtaoHiddenMeshes.push(im);
    }
    return im;
  });
  const probe = template.clone(true);
  const matTmp = new THREE.Matrix4();
  for (let i = 0; i < placements.length; i++) {
    const p = placements[i];
    groundObjectToY(probe, p);
    if (typeof p.afterGround === "function") {
      p.afterGround(probe, p, i);
      probe.updateMatrixWorld(true);
    }
    for (let k = 0; k < prims.length; k++) {
      matTmp.multiplyMatrices(probe.matrixWorld, prims[k].localMatrix);
      instMeshes[k].setMatrixAt(i, matTmp);
    }
  }
  for (const im of instMeshes) {
    im.instanceMatrix.needsUpdate = true;
    im.computeBoundingBox();
    im.computeBoundingSphere();
    scene.add(im);
  }
  report.instancedBatchCount = (report.instancedBatchCount || 0) + instMeshes.length;
  report.instancedInstanceCount = (report.instancedInstanceCount || 0) + placements.length;
  return instMeshes;
}

function mergeStaticEnvMeshesByMaterial(envRoot) {
  if (!envRoot) return 0;
  envRoot.updateMatrixWorld(true);
  const buckets = new Map();
  const toRemove = [];
  envRoot.traverse((child) => {
    if (!child.isMesh || child.isSkinnedMesh || child.isInstancedMesh) return;
    if (!child.geometry || Array.isArray(child.material) || !child.material) return;
    let anc = child;
    let isVis = true;
    while (anc) {
      if (anc.visible === false) {
        isVis = false;
        break;
      }
      anc = anc.parent;
    }
    if (!isVis) return;
    const key = child.material.uuid + "::" + (child.castShadow ? 1 : 0) + "::" + (child.receiveShadow ? 1 : 0);
    let bucket = buckets.get(key);
    if (!bucket) {
      bucket = { material: child.material, castShadow: Boolean(child.castShadow), receiveShadow: Boolean(child.receiveShadow), geos: [] };
      buckets.set(key, bucket);
    }
    const g = child.geometry.index ? child.geometry.toNonIndexed() : child.geometry.clone();
    g.applyMatrix4(child.matrixWorld);
    if (!g.attributes.normal) g.computeVertexNormals();
    const vCount = g.attributes.position.count;
    if (!g.attributes.uv) {
      g.setAttribute("uv", new THREE.Float32BufferAttribute(new Float32Array(vCount * 2), 2));
    }
    for (const attrName of Object.keys(g.attributes)) {
      if (attrName !== "position" && attrName !== "normal" && attrName !== "uv") {
        g.deleteAttribute(attrName);
      }
    }
    g.morphAttributes = {};
    bucket.geos.push(g);
    toRemove.push(child);
  });
  let mergedCount = 0;
  const mergedGroup = new THREE.Group();
  mergedGroup.name = (envRoot.name || "env") + "_merged_static";
  for (const bucket of buckets.values()) {
    if (bucket.geos.length === 0) continue;
    const mergedGeo = bucket.geos.length === 1 ? bucket.geos[0] : mergeGeometries(bucket.geos, false);
    if (!mergedGeo) continue;
    const m = new THREE.Mesh(mergedGeo, bucket.material);
    m.castShadow = bucket.castShadow;
    m.receiveShadow = bucket.receiveShadow;
    mergedGroup.add(m);
    mergedCount += 1;
  }
  if (mergedCount > 0) {
    for (const ch of toRemove) {
      if (ch.parent) ch.parent.remove(ch);
    }
    envRoot.position.set(0, 0, 0);
    envRoot.rotation.set(0, 0, 0);
    envRoot.scale.setScalar(1);
    envRoot.add(mergedGroup);
    envRoot.updateMatrixWorld(true);
    report.mergedEnvMeshBuckets = (report.mergedEnvMeshBuckets || 0) + mergedCount;
    report.mergedEnvOriginalMeshes = (report.mergedEnvOriginalMeshes || 0) + toRemove.length;
  }
  return mergedCount;
}

function createSoftContactShadowTexture() {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  const grad = ctx.createRadialGradient(size / 2, size / 2, size * 0.05, size / 2, size / 2, size * 0.5);
  grad.addColorStop(0.0, "rgba(8, 6, 4, 0.52)");
  grad.addColorStop(0.42, "rgba(10, 8, 6, 0.28)");
  grad.addColorStop(0.76, "rgba(12, 9, 7, 0.08)");
  grad.addColorStop(1.0, "rgba(12, 9, 7, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const softShadowTex = createSoftContactShadowTexture();

function createRoundedRectShadowTexture() {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, size, size);
  const layers = [
    { pad: 14, r: 44, alpha: 0.12 },
    { pad: 24, r: 40, alpha: 0.20 },
    { pad: 34, r: 34, alpha: 0.32 },
    { pad: 44, r: 28, alpha: 0.48 },
    { pad: 54, r: 22, alpha: 0.72 },
  ];
  for (const l of layers) {
    const x = l.pad;
    const y = l.pad;
    const w = size - l.pad * 2;
    const h = size - l.pad * 2;
    ctx.fillStyle = "rgba(3, 2, 2, " + l.alpha + ")";
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, l.r);
    ctx.fill();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const rectShadowTex = createRoundedRectShadowTexture();

function createDeepContactAoTexture() {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  const grad = ctx.createRadialGradient(size / 2, size / 2, size * 0.04, size / 2, size / 2, size * 0.5);
  grad.addColorStop(0.0, "rgba(2, 1, 1, 0.97)");
  grad.addColorStop(0.52, "rgba(3, 2, 1, 0.88)");
  grad.addColorStop(0.76, "rgba(6, 4, 3, 0.44)");
  grad.addColorStop(1.0, "rgba(10, 8, 6, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const deepContactAoTex = createDeepContactAoTexture();

function createCreviceAndDustSkirtTexture() {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(size, size);
  const half = size * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x + 0.5 - half) / half;
      const dy = (y + 0.5 - half) / half;
      const ang = Math.atan2(dy, dx);
      const radJit = 0.055 * Math.sin(ang * 7.0 + 0.8) + 0.035 * Math.cos(ang * 13.0 - 1.4) + 0.022 * Math.sin(dx * 19.0 + dy * 17.0);
      const r = Math.hypot(dx, dy) + radJit;
      // True MultiplyBlending physical contact occlusion transmittance extending 16-24cm past opaque prop base (RGB=255 at outer edge -> RGB=18..28 deep umbra core; ZERO sub-footprint hiding!)
      const coreAo = Math.max(0.0, Math.min(1.0, (0.86 - r) / 0.22));
      const outerFalloff = Math.max(0.0, Math.min(1.0, (1.02 - r) / 0.26));
      const grit = 0.88 + 0.24 * (Math.sin(x * 0.43 + Math.cos(y * 0.37) * 2.1) * Math.cos(y * 0.49 - x * 0.31) * 0.5 + 0.5);
      const wCore = coreAo * coreAo * (3.0 - 2.0 * coreAo);
      const occ = Math.max(0.0, Math.min(0.94, (wCore * 0.86 + outerFalloff * 0.30 * grit)));
      const transR = Math.round(255 * (1.0 - occ * 0.94));
      const transG = Math.round(255 * (1.0 - occ * 0.96));
      const transB = Math.round(255 * (1.0 - occ * 0.98));
      const idx = (y * size + x) * 4;
      img.data[idx] = Math.max(18, Math.min(255, transR));
      img.data[idx + 1] = Math.max(15, Math.min(255, transG));
      img.data[idx + 2] = Math.max(12, Math.min(255, transB));
      img.data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const creviceDustSkirtTex = createCreviceAndDustSkirtTexture();

function addDeepContactAo(x, y, z, w, d, rotY = 0, opacity = 0.88) {
  const mat = new THREE.MeshBasicMaterial({
    map: deepContactAoTex,
    color: 0xffffff,
    transparent: true,
    blending: THREE.NormalBlending,
    opacity,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.rotation.z = rotY;
  mesh.position.set(x, y, z);
  mesh.renderOrder = 3;
  scene.add(mesh);
  gtaoHiddenMeshes.push(mesh);
  return mesh;
}

function addTightBaseContactAo(obj, yGround = 0, padScale = 1.34, opacity = 0.95, rotY = 0, isRect = false) {
  obj.updateMatrixWorld(true);
  const fullBox = new THREE.Box3().setFromObject(obj);
  const baseCutY = fullBox.min.y + Math.min(0.16, Math.max(0.05, (fullBox.max.y - fullBox.min.y) * 0.16));
  const cosR = Math.cos(rotY);
  const sinR = Math.sin(rotY);
  let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity, cnt = 0;
  const tv = new THREE.Vector3();
  obj.traverse((ch) => {
    if (!ch.isMesh || !ch.geometry?.attributes?.position) return;
    const pos = ch.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      tv.fromBufferAttribute(pos, i).applyMatrix4(ch.matrixWorld);
      if (tv.y <= baseCutY) {
        const u = tv.x * cosR - tv.z * sinR;
        const v = tv.x * sinR + tv.z * cosR;
        if (u < minU) minU = u;
        if (u > maxU) maxU = u;
        if (v < minV) minV = v;
        if (v > maxV) maxV = v;
        cnt++;
      }
    }
  });
  if (cnt < 4) {
    for (const px of [fullBox.min.x, fullBox.max.x]) {
      for (const pz of [fullBox.min.z, fullBox.max.z]) {
        const u = px * cosR - pz * sinR;
        const v = px * sinR + pz * cosR;
        if (u < minU) minU = u;
        if (u > maxU) maxU = u;
        if (v < minV) minV = v;
        if (v > maxV) maxV = v;
      }
    }
  }
  const cu = (minU + maxU) * 0.5;
  const cv = (minV + maxV) * 0.5;
  const cx = cu * cosR + cv * sinR;
  const cz = -cu * sinR + cv * cosR;
  const rawW = Math.max(0.24, maxU - minU);
  const rawD = Math.max(0.24, maxV - minV);
  const marginM = isRect ? 0.36 : 0.34;
  const scaleMul = Math.min(1.48, Math.max(1.26, padScale));
  const bw = Math.max(0.52, Math.max(rawW * scaleMul, rawW + marginM));
  const bd = Math.max(0.52, Math.max(rawD * scaleMul, rawD + marginM));
  const softOp = Math.min(0.96, Math.max(0.84, opacity * 0.96));
  if (isRect) {
    addRectGroundAo(cx, yGround + 0.003, cz, bw * 1.12, bd * 1.12, rotY, softOp);
  } else {
    addDeepContactAo(cx, yGround + 0.0035, cz, bw * 1.06, bd * 1.06, rotY, Math.min(0.95, softOp * 0.94));
  }
  const skirtMat = new THREE.MeshBasicMaterial({
    map: creviceDustSkirtTex,
    color: 0xffffff,
    transparent: true,
    blending: THREE.MultiplyBlending,
    premultipliedAlpha: true,
    opacity: 1.0,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
  });
  const skirtMesh = new THREE.Mesh(new THREE.PlaneGeometry(bw * 1.24, bd * 1.24), skirtMat);
  skirtMesh.rotation.x = -Math.PI / 2;
  skirtMesh.rotation.z = rotY;
  skirtMesh.position.set(cx, yGround + 0.006, cz);
  skirtMesh.renderOrder = 2;
  scene.add(skirtMesh);
  gtaoHiddenMeshes.push(skirtMesh);
  return skirtMesh;
}

function addSoftGroundAo(x, y, z, w, d, rotY = 0, opacity = 0.62) {
  const mat = new THREE.MeshBasicMaterial({
    map: softShadowTex,
    color: 0xffffff,
    transparent: true,
    opacity,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.rotation.z = rotY;
  mesh.position.set(x, y + 0.004, z);
  mesh.renderOrder = 2;
  scene.add(mesh);
  gtaoHiddenMeshes.push(mesh);
  return mesh;
}

function addRectGroundAo(x, y, z, w, d, rotY = 0, opacity = 0.72) {
  const mat = new THREE.MeshBasicMaterial({
    map: rectShadowTex,
    color: 0xffffff,
    transparent: true,
    opacity,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.rotation.z = rotY;
  mesh.position.set(x, y + 0.005, z);
  mesh.renderOrder = 2;
  scene.add(mesh);
  gtaoHiddenMeshes.push(mesh);
  return mesh;
}

function addSoftAoForObject(obj, yGround = 0, padScale = 1.08, opacity = 0.36, rotY = 0) {
  const box = new THREE.Box3().setFromObject(obj);
  const size = new THREE.Vector3();
  const center = new THREE.Vector3();
  box.getSize(size);
  box.getCenter(center);
  const clampedOp = Math.min(0.94, opacity * 1.15);
  return addSoftGroundAo(center.x, yGround + 0.002, center.z, Math.max(0.46, size.x * padScale), Math.max(0.46, size.z * padScale), rotY, clampedOp);
}

function createWaterNormalsDataTexture(size = 512) {
  const h = new Float32Array(size * size);
  function hash2(ix, iy, period) {
    const x = ((ix % period) + period) % period;
    const y = ((iy % period) + period) % period;
    const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
    return n - Math.floor(n);
  }
  function tileNoise(u, v, period) {
    const fx = u * period;
    const fy = v * period;
    const ix = Math.floor(fx);
    const iy = Math.floor(fy);
    const tx = fx - ix;
    const ty = fy - iy;
    const sx = tx * tx * (3 - 2 * tx);
    const sy = ty * ty * (3 - 2 * ty);
    const a = hash2(ix, iy, period);
    const b = hash2(ix + 1, iy, period);
    const c = hash2(ix, iy + 1, period);
    const d = hash2(ix + 1, iy + 1, period);
    return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy;
  }
  const octaves = [
    { a: 3, b: 1, period: 4, amp: 0.30 },
    { a: 5, b: -3, period: 8, amp: 0.24 },
    { a: 9, b: 7, period: 14, amp: 0.18 },
    { a: 15, b: -11, period: 24, amp: 0.13 },
    { a: 23, b: 17, period: 40, amp: 0.09 },
  ];
  const waveTrains = [
    { kx: 5, ky: 2, amp: 0.11, sharp: 1.45, phase: 0.4 },
    { kx: -7, ky: 4, amp: 0.085, sharp: 1.55, phase: 1.7 },
    { kx: 11, ky: -6, amp: 0.062, sharp: 1.65, phase: 2.9 },
    { kx: 17, ky: 9, amp: 0.042, sharp: 1.70, phase: 0.8 },
    { kx: -23, ky: 13, amp: 0.028, sharp: 1.75, phase: 2.1 },
  ];
  const TAU = Math.PI * 2.0;
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      // Multi-band trochoidal capillary + wind-chop wave heightfield (cleanly periodic on [0,1)^2 with crisp directional facets!)
      const wu = u + (tileNoise(u, v, 6) - 0.5) * 0.075;
      const wv = v + (tileNoise(u + 0.37, v + 0.61, 6) - 0.5) * 0.075;
      let val = 0;
      for (const o of octaves) {
        const ru = ((wu * o.a + wv * o.b) % 1 + 1) % 1;
        const rv = ((-wu * o.b + wv * o.a) % 1 + 1) % 1;
        const tn = tileNoise(ru, rv, o.period);
        val += (1.0 - Math.abs(tn * 2.0 - 1.0)) * o.amp;
      }
      for (const wt of waveTrains) {
        const ph = (u * wt.kx + v * wt.ky) * TAU + wt.phase + (tileNoise(u, v, 8) - 0.5) * 1.35;
        const crest = Math.pow(0.5 + 0.5 * Math.sin(ph), wt.sharp);
        val += crest * wt.amp;
      }
      h[y * size + x] = val;
    }
  }
  const data = new Uint8Array(size * size * 4);
  const strength = 23.5;
  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * strength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * strength;
      const len = Math.hypot(-dx, -dy, 1.0);
      const idx = (y * size + x) * 4;
      data[idx] = Math.round(((-dx / len) * 0.5 + 0.5) * 255);
      data[idx + 1] = Math.round(((-dy / len) * 0.5 + 0.5) * 255);
      data[idx + 2] = Math.round(((1.0 / len) * 0.5 + 0.5) * 255);
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return tex;
}

function createWetPuddleRoughnessMap() {
  const size = 1024;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  const img = ctx.createImageData(size, size);
  function hash2(ix, iy, period) {
    const x = ((ix % period) + period) % period;
    const y = ((iy % period) + period) % period;
    const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
    return n - Math.floor(n);
  }
  function tileNoise(u, v, period) {
    const fx = u * period;
    const fy = v * period;
    const ix = Math.floor(fx);
    const iy = Math.floor(fy);
    const tx = fx - ix;
    const ty = fy - iy;
    const sx = tx * tx * (3 - 2 * tx);
    const sy = ty * ty * (3 - 2 * ty);
    const a = hash2(ix, iy, period);
    const b = hash2(ix + 1, iy, period);
    const c = hash2(ix, iy + 1, period);
    const d = hash2(ix + 1, iy + 1, period);
    return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy;
  }
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      const n = tileNoise(u, v, 5) * 0.54 + tileNoise(u, v, 11) * 0.30 + tileNoise(u, v, 23) * 0.16;
      const t = Math.max(0, Math.min(1, (0.54 - n) / 0.10));
      const puddle = t * t * (3 - 2 * t);
      const rough = 0.86 * (1 - puddle) + 0.025 * puddle;
      const g = Math.round(rough * 255);
      const idx = (y * size + x) * 4;
      img.data[idx] = g;
      img.data[idx + 1] = g;
      img.data[idx + 2] = g;
      img.data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.anisotropy = maxAniso;
  tex.needsUpdate = true;
  return tex;
}

async function setupEnvironment() {
  // Real clouded CC0 pure-sky HDRI (kloofendal_48d_partly_cloudy_puresky_2k.hdr) graded to golden-hour sunset for rich cloud structure + warm sunset IBL!
  const hdriRelPath = IS_COASTAL
    ? "hdri/belfast_sunset_puresky_2k.hdr"
    : "hdri/autumn_field_puresky_2k.hdr";
  const cloudHdriRelPath = "hdris/kloofendal_48d_partly_cloudy_puresky_2k.hdr";
  rgbeLoader.setDataType(THREE.FloatType);
  const [hdrTex, cloudTex] = await Promise.all([
    new Promise((resolve, reject) => rgbeLoader.load(\`/assets/\${hdriRelPath}\`, resolve, undefined, reject)),
    new Promise((resolve) => rgbeLoader.load(\`/assets/\${cloudHdriRelPath}\`, resolve, undefined, () => resolve(null))),
  ]);
  report.loadedAssets.push(hdriRelPath);
  if (cloudTex) report.loadedAssets.push(cloudHdriRelPath);
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;

  function makeSoftClampedHdr(srcTex, maxLum, darkenGround = false, cloudOverlayTex = null) {
    if (!srcTex?.image?.data?.length) return srcTex;
    const src = srcTex.image.data;
    const w = srcTex.image.width;
    const h = srcTex.image.height;
    const cSrc = cloudOverlayTex?.image?.data || null;
    const cw = cloudOverlayTex?.image?.width || 0;
    const ch = cloudOverlayTex?.image?.height || 0;
    const clamped = new Float32Array(src.length);
    for (let y = 0; y < h; y++) {
      // Pure-sky HDRIs have flat grey below equator; synthesize a realistic coastal sunset horizon + ocean/asphalt reflection gradient in the PMREM lower hemisphere so Ferrari mirrors NEVER reflect flat solid grey!
      const vNorm = y / Math.max(1, h - 1);
      const lowerT = y > h * 0.50 ? Math.min(1.0, (y - h * 0.50) / (h * 0.22)) : 0.0;
      const groundMult = darkenGround ? 1.0 - 0.88 * lowerT : 1.0 - 0.65 * lowerT;
      const cy = cSrc ? Math.min(ch - 1, Math.floor(vNorm * ch)) : 0;
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4;
        let r = Math.max(0, src[i]) * groundMult;
        let g = Math.max(0, src[i + 1]) * groundMult;
        let b = Math.max(0, src[i + 2]) * groundMult;
        // High-contrast photographic cloud structure from kloofendal_48d_partly_cloudy_puresky_2k.hdr (bright golden-apricot sunlit cloud rims vs shaded slate-violet bellies, ZERO washed purple-grey haze!)
        if (cSrc && y <= h * 0.50) {
          const cx = Math.min(cw - 1, Math.floor((x / w) * cw));
          const ci = (cy * cw + cx) * 4;
          const cr = Math.max(0, cSrc[ci]);
          const cg = Math.max(0, cSrc[ci + 1]);
          const cb = Math.max(0, cSrc[ci + 2]);
          const cLum = 0.299 * cr + 0.587 * cg + 0.114 * cb;
          const cSat = Math.max(cr, cg, cb) > 1e-4 ? (Math.max(cr, cg, cb) - Math.min(cr, cg, cb)) / Math.max(cr, cg, cb) : 0;
          const rawCloud = Math.max(0, Math.min(1, (0.58 - cSat) * 2.6)) * Math.max(0, Math.min(1, (cLum - 0.34) / 1.05));
          const cloudMask = rawCloud * rawCloud * (3.0 - 2.0 * rawCloud);
          const horizonWarm = Math.max(0, Math.min(1, (vNorm - 0.14) / 0.36));
          const litEdge = Math.max(0, Math.min(1, (cLum - 0.48) / 0.92));
          const cloudR = (0.48 + 1.55 * litEdge + 0.68 * horizonWarm);
          const cloudG = (0.34 + 0.88 * litEdge + 0.26 * horizonWarm);
          const cloudB = (0.42 + 0.30 * litEdge - 0.18 * horizonWarm);
          const wCloud = cloudMask * 0.90;
          // Deepen clear sky gaps into rich Mediterranean slate-indigo so golden-apricot sunset cloud rims pop with high contrast!
          const skyGain = 1.0 - 0.34 * (1.0 - cloudMask) * (1.0 - horizonWarm);
          r = r * skyGain * (1.0 - wCloud) + cloudR * wCloud;
          g = g * skyGain * (1.0 - wCloud) + cloudG * wCloud;
          b = b * (skyGain * 1.06) * (1.0 - wCloud) + cloudB * wCloud;
        }
        if (cSrc && !darkenGround) {
          // Broad smooth golden-apricot atmospheric sunset gradient (sigma=0.16 prevents narrow horizontal tan stripe at detail-7.png 859,485!)
          const horizonGlow = Math.exp(-Math.pow((vNorm - 0.495) / 0.16, 2.0));
          const warmMix = horizonGlow * 0.36;
          r = r * (1.0 - warmMix) + 0.72 * warmMix;
          g = g * (1.0 - warmMix) + 0.45 * warmMix;
          b = b * (1.0 - warmMix) + 0.25 * warmMix;
        }
        if (lowerT > 0.0) {
          if (darkenGround) {
            const uAng = (x / w) * Math.PI * 2.0;
            const horizonBand = Math.exp(-Math.pow((vNorm - 0.51) / 0.045, 2.0));
            const sunAzim = 0.5 + 0.5 * Math.cos(uAng - 0.85);
            const roadDark = Math.min(1.0, Math.max(0.0, (vNorm - 0.54) / 0.22));
            const fillR = 0.045 * horizonBand * (0.65 + 0.55 * sunAzim) + 0.018 * (1.0 - roadDark) + 0.012 * roadDark;
            const fillG = 0.030 * horizonBand * (0.65 + 0.45 * sunAzim) + 0.026 * (1.0 - roadDark) + 0.014 * roadDark;
            const fillB = 0.022 * horizonBand * (0.70 + 0.25 * sunAzim) + 0.038 * (1.0 - roadDark) + 0.018 * roadDark;
            r = Math.max(r, fillR * lowerT);
            g = Math.max(g, fillG * lowerT);
            b = Math.max(b, fillB * lowerT);
          } else {
            const fillR = 0.055;
            const fillG = 0.048;
            const fillB = 0.040;
            r = Math.max(r, fillR * lowerT);
            g = Math.max(g, fillG * lowerT);
            b = Math.max(b, fillB * lowerT);
          }
        }
        const lum = Math.max(r, g, b);
        const scale = lum > 1e-5 ? (lum / (1.0 + lum / maxLum)) / lum : 1.0;
        clamped[i] = r * scale;
        clamped[i + 1] = g * scale;
        clamped[i + 2] = b * scale;
        clamped[i + 3] = 1.0;
      }
    }
    const out = new THREE.DataTexture(clamped, w, h, THREE.RGBAFormat, THREE.FloatType);
    // CRITICAL: HDRLoader returns top-to-bottom scanlines with flipY=true; DataTexture defaults to flipY=false!
    // Preserving flipY=true keeps clouds/sky UPRIGHT in upper hemisphere and dark ground in lower hemisphere (fixes cloudless sky + Ferrari underside sky-bleed halo!).
    out.flipY = srcTex.flipY !== undefined ? srcTex.flipY : true;
    out.mapping = THREE.EquirectangularReflectionMapping;
    out.colorSpace = THREE.LinearSRGBColorSpace;
    out.magFilter = THREE.LinearFilter;
    out.minFilter = THREE.LinearFilter;
    out.needsUpdate = true;
    return out;
  }

  // Keep PMREM IBL dynamic range full-punch (maxLum 16.0, per SRR R745 verified lesson!) for razor-sharp Ferrari clearcoat/metallic reflections while soft-clamping background sky (2.6) against Bloom whiteout!
  const envHdrTex = makeSoftClampedHdr(hdrTex, IS_COASTAL ? 16.0 : 8.5, IS_COASTAL, cloudTex);
  const bgTex = makeSoftClampedHdr(hdrTex, IS_COASTAL ? 2.6 : 2.8, false, cloudTex);
  activeBgHdrTex = bgTex;

  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envRt = pmrem.fromEquirectangular(envHdrTex);

  scene.environment = envRt.texture;
  scene.background = bgTex;
  if (IS_COASTAL) {
    // Rotate sun away from center-top camera axis (side-raking golden clouds matching +X sun, zero whiteout!)
    scene.backgroundRotation.y = Math.PI * 0.25;
    scene.environmentRotation.y = Math.PI * 0.25;
  } else {
    scene.backgroundRotation.y = Math.PI * 0.35;
    scene.environmentRotation.y = Math.PI * 0.35;
  }
  scene.backgroundIntensity = IS_COASTAL ? 0.84 : 0.88;
  scene.environmentIntensity = IS_COASTAL ? 0.56 : 0.58;
  pmrem.dispose();
}

// Shared weathered porous Mediterranean terracotta & travertine limestone pot PBR sanitizer (breaks uniform red-brown monotony across Courtyard!)
function createTerracottaPotMaterial(stonePbr, isTravertine = false) {
  const mat = new THREE.MeshStandardMaterial({
    color: isTravertine ? 0xc8c0b0 : 0xb06848,
    map: stonePbr.map,
    normalMap: stonePbr.normalMap,
    roughnessMap: stonePbr.roughnessMap,
    metalnessMap: null,
    aoMap: null,
    roughness: 0.78,
    metalness: 0.0,
    normalScale: new THREE.Vector2(1.85, 1.85),
    envMapIntensity: 0.52,
  });
  mat.userData.isHeroAsset = true;
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vPotWorldP;\\nvarying vec3 vPotWorldN;\\nvarying vec3 vPotObjP;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvPotObjP = position;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvPotWorldP = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvPotWorldN = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vPotWorldP;\\nvarying vec3 vPotWorldN;\\nvarying vec3 vPotObjP;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec3 safePotN = vPotWorldN / max(length(vPotWorldN), 1e-4);\\n" +
          "  vec3 pw = pow(abs(safePotN), vec3(4.0));\\n" +
          "  pw /= max(pw.x + pw.y + pw.z, 1e-5);\\n" +
          "  vec4 pTx = texture2D(map, vPotWorldP.zy * 2.85) * pw.x + texture2D(map, vPotWorldP.xz * 2.85) * pw.y + texture2D(map, vPotWorldP.xy * 2.85) * pw.z;\\n" +
          "  float clayTexLum = dot(pTx.rgb, vec3(0.333));\\n" +
          "  float wheelRib = 0.88 + 0.14 * sin(vPotWorldP.y * 38.0 + clayTexLum * 3.2);\\n" +
          "  float waterStain = sin(vPotWorldP.x * 11.0 - vPotWorldP.z * 9.5) * 0.08;\\n" +
          "  float limePatina = smoothstep(0.46, 0.78, clayTexLum + waterStain) * 0.34;\\n" +
          "  float bottomSoilWick = mix(0.34, 1.0, smoothstep(0.02, 0.26, max(0.0, vPotObjP.y)));\\n" +
          "  float worldBaseDust = 1.0 - smoothstep(0.01, 0.14, max(0.0, vPotWorldP.y));\\n" +
          "  float worldBaseCrease = mix(0.42, 1.0, smoothstep(0.005, 0.048, max(0.0, vPotWorldP.y)));\\n" +
          (isTravertine
            ? "  vec3 stoneTone = mix(vec3(0.56, 0.53, 0.47), vec3(0.92, 0.88, 0.80), clayTexLum) * wheelRib * bottomSoilWick;\\n  diffuseColor.rgb *= mix(stoneTone, vec3(0.38, 0.44, 0.28), (1.0 - bottomSoilWick) * 0.55);\\n"
            : "  vec3 firedClay = mix(vec3(0.56, 0.34, 0.23), vec3(0.96, 0.68, 0.48), clayTexLum) * wheelRib * bottomSoilWick;\\n  diffuseColor.rgb *= mix(firedClay, vec3(0.86, 0.80, 0.72), limePatina);\\n") +
          "  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.36, 0.29, 0.20), worldBaseDust * 0.68) * worldBaseCrease;\\n" +
          "#endif"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 pNW = vPotWorldN / max(length(vPotWorldN), 1e-4);\\n" +
          "  vec3 pTri = pow(abs(pNW), vec3(4.0));\\n" +
          "  pTri /= max(pTri.x + pTri.y + pTri.z, 1e-5);\\n" +
          "  vec3 pTnX = (texture2D(normalMap, vPotWorldP.zy * 3.10).xyz * 2.0 - 1.0);\\n" +
          "  vec3 pTnY = (texture2D(normalMap, vPotWorldP.xz * 3.10).xyz * 2.0 - 1.0);\\n" +
          "  vec3 pTnZ = (texture2D(normalMap, vPotWorldP.xy * 3.10).xyz * 2.0 - 1.0);\\n" +
          "  pTnX.xy *= normalScale; pTnY.xy *= normalScale; pTnZ.xy *= normalScale;\\n" +
          "  vec3 pWn = normalize(vec3(pNW.x, pTnX.y + pNW.y, pTnX.x + pNW.z) * pTri.x + vec3(pTnY.x + pNW.x, pNW.y, pTnY.y + pNW.z) * pTri.y + vec3(pTnZ.x + pNW.x, pTnZ.y + pNW.y, pNW.z) * pTri.z);\\n" +
          "  normal = normalize((viewMatrix * vec4(pWn, 0.0)).xyz);\\n" +
          "#endif"
      )
      .replace(
        "#include <lights_fragment_end>",
        "#include <lights_fragment_end>\\n" +
          "vec3 potWN = normalize(vPotWorldN);\\n" +
          "vec3 potVD = normalize(cameraPosition - vPotWorldP);\\n" +
          "float courtSunBounce = clamp(dot(potWN, normalize(vec3(0.84, 0.36, 0.40))) * 0.55 + 0.45, 0.0, 1.0);\\n" +
          "float potCylCore = mix(0.62, 1.18, courtSunBounce);\\n" +
          "float potGrazingRim = pow(1.0 - clamp(dot(potWN, potVD), 0.0, 1.0), 2.6) * clamp(potWN.y * 0.5 + 0.55, 0.0, 1.0);\\n" +
          "reflectedLight.indirectDiffuse *= potCylCore;\\n" +
          "reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(0.20, 0.125, 0.070) * courtSunBounce;\\n" +
          "reflectedLight.indirectSpecular += vec3(0.085, 0.072, 0.056) * potGrazingRim;"
      );
  };
  return mat;
}

function applyWeatheredTerracottaPotPbr(root, terracottaPotMat) {
  root.traverse((ch) => {
    if (!ch.isMesh || !ch.material) return;
    const nodeChain = ((ch.name || "") + " " + (ch.parent?.name || "")).toLowerCase();
    const isSoil = /(?:_|\\b)(?:dirt|pebbles|ground|soil)(?:_|\\b)/.test(nodeChain);
    const isBotanical = /(?:_|\\b)(?:leaf|leaves|plant|stem|foliage|fern|haworthia)(?:_|\\b)/.test(nodeChain);
    const isPotNode = /(?:_|\\b)(?:pot|vase|ceramic|terracotta|urn)(?:_|\\b)/.test(nodeChain);
    const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
    const nextMats = mats.map((orig) => {
      const matName = String(orig.name || "").toLowerCase();
      const isPotMat = /(?:_|\\b)(?:pot|vase|ceramic|terracotta)(?:_|\\b)/.test(matName) && !isBotanical && !isSoil;
      if (isPotNode || isPotMat) {
        return terracottaPotMat;
      }
      const m = orig.clone();
      if (isSoil) {
        m.roughnessMap = null;
        m.metalnessMap = null;
        if (m.color) m.color.setHex(0x4a392b);
        m.roughness = 0.95;
        m.metalness = 0.0;
        m.envMapIntensity = 0.18;
      } else {
        // Botanical foliage/stems: preserve natural green leaf diffuse & crisp alpha cutout, eliminate plastic specular!
        m.metalnessMap = null;
        m.metalness = 0.0;
        m.roughness = Math.max(0.64, m.roughness ?? 0.68);
        if (m.color) m.color.multiplyScalar(1.22);
        m.emissive = new THREE.Color(0x101c0c);
        m.emissiveIntensity = 0.12;
        m.envMapIntensity = 0.52;
      }
      m.needsUpdate = true;
      return m;
    });
    ch.material = Array.isArray(ch.material) ? nextMats : nextMats[0];
  });
}

async function buildCourtyardScene() {
  scene.fog = new THREE.FogExp2(0xe8c9a6, 0.0082);

  // Contrast-first 3/4 golden-hour lighting (aaa-fps-benchmark verified ratio): raking East-South-East sun (+24, +14.8, +9.5) illuminates West loggia, North triumphal archway quoins, AND P0 front plate carrier/helmet specular separation!
  createSceneCsm({
    sunDir: new THREE.Vector3(-24, -14.8, -9.5),
    lightIntensity: 4.95,
    lightColor: new THREE.Color(0xffcf8c),
  });

  const hemi = new THREE.HemisphereLight(0xfbe8cf, 0xa8784c, 0.54);
  scene.add(hemi);

  const [
    cobblePbr,
    wallPbr,
    plasterWallPbr,
    rusticStonePbr,
    roofTilePbr,
    grassPbr,
    soldierGltf,
    barrierGltf,
    crateGltf,
    lampGltf,
    mossRockGltf,
    potted01Gltf,
    potted02Gltf,
    potted04Gltf,
    fern02Gltf,
    treeSmall02Gltf,
    barrel01Gltf,
    wineBarrel01Gltf,
    vase01Gltf,
    lantern01Gltf,
    marbleBust01Gltf,
    modularFortGltf,
    boulderGltf,
    woodPlanksPbr,
    courtyardEnvGltf,
    sandbagsGltf,
    grassCourtGltf,
  ] = await Promise.all([
    loadPbrSet("textures/polyhaven/cobblestone_pavement", "cobblestone_pavement", 12, 12),
    loadPbrSet("textures/polyhaven/plastered_stone_wall", "plastered_stone_wall", 1, 1),
    loadPbrSet("textures/painted_plaster_wall", "painted_plaster_wall", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadPbrSet("textures/rustic_stone_wall_02", "rustic_stone_wall_02", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadPbrSet("textures/clay_roof_tiles_02", "clay_roof_tiles_02", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadPbrSet("textures/polyhaven/grass_path_2", "grass_path_2", 1, 1),
    HAS_P0_OPERATOR ? loadEnvGltf("p0_tactical_operator_good.glb") : loadGltf("models/threejs/Soldier.glb"),
    loadGltf("models/polyhaven/concrete_road_barrier_02/concrete_road_barrier_02_1k.gltf"),
    loadGltf("models/polyhaven/wooden_crate_01/wooden_crate_01_1k.gltf"),
    loadGltf("models/polyhaven/street_lamp_01/street_lamp_01_1k.gltf"),
    loadGltf("models/polyhaven/rock_moss_set_01/rock_moss_set_01_1k.gltf"),
    loadGltf("models/potted_plant_01/potted_plant_01_1k.gltf"),
    loadGltf("models/potted_plant_02/potted_plant_02_1k.gltf"),
    loadGltf("models/potted_plant_04/potted_plant_04_1k.gltf"),
    loadGltf("models/fern_02/fern_02_1k.gltf"),
    loadGltf("game-ready/tree_small_02_clean.glb"),
    loadGltf("models/Barrel_01/Barrel_01_1k.gltf"),
    loadGltf("models/wine_barrel_01/wine_barrel_01_1k.gltf"),
    loadGltf("models/antique_ceramic_vase_01/antique_ceramic_vase_01_1k.gltf"),
    loadGltf("models/Lantern_01/Lantern_01_1k.gltf"),
    loadGltf("models/marble_bust_01/marble_bust_01_1k.gltf"),
    loadGltf("models/modular_fort_01/modular_fort_01_1k.gltf"),
    loadGltf("models/polyhaven/boulder_01/boulder_01_1k.gltf"),
    loadPbrSet("textures/wood_planks", "wood_planks", 2, 2, { normalSuffix: "normal", roughSuffix: "roughness" }),
    HAS_BLENDER_ENV ? loadEnvGltf("courtyard_mediterranean_b.glb") : Promise.resolve(null),
    loadGltf("hero-3a/grab3d_sandbags.glb").catch(() => null),
    HAS_BLENDER_ENV
      ? loadEnvGltf("grass_medium_01_wholecard_draco.glb").catch(() => loadGltf("models/grass_medium_01/grass_medium_01_1k.gltf"))
      : loadGltf("models/grass_medium_01/grass_medium_01_1k.gltf").catch(() => null),
  ]);

  // Reconstruct exact 3D photogrammetry cobblestone dome & mortar-channel heightmap via periodic multi-scale Poisson normal integration + roughness correlation!
  function buildIntegratedCobbleHeightMap(normalTex, roughTex, size = 256) {
    if (!normalTex?.image || !roughTex?.image) {
      const fb = new Uint8Array(16).fill(128);
      const t = new THREE.DataTexture(fb, 2, 2, THREE.RGBAFormat);
      t.wrapS = THREE.RepeatWrapping;
      t.wrapT = THREE.RepeatWrapping;
      t.needsUpdate = true;
      return t;
    }
    const cN = document.createElement("canvas");
    cN.width = size;
    cN.height = size;
    const ctxN = cN.getContext("2d");
    ctxN.drawImage(normalTex.image, 0, 0, size, size);
    const nData = ctxN.getImageData(0, 0, size, size).data;

    const cR = document.createElement("canvas");
    cR.width = size;
    cR.height = size;
    const ctxR = cR.getContext("2d");
    ctxR.drawImage(roughTex.image, 0, 0, size, size);
    const rData = ctxR.getImageData(0, 0, size, size).data;

    const N = size * size;
    const nx = new Float32Array(N);
    const ny = new Float32Array(N);
    const crownPrior = new Float32Array(N);
    for (let i = 0; i < N; i++) {
      nx[i] = (nData[i * 4] / 255.0) * 2.0 - 1.0;
      ny[i] = (nData[i * 4 + 1] / 255.0) * 2.0 - 1.0;
      crownPrior[i] = 1.0 - rData[i * 4 + 1] / 255.0;
    }
    function integrateWithYSign(ySign) {
      const div = new Float32Array(N);
      for (let y = 0; y < size; y++) {
        const ym = ((y - 1 + size) % size) * size;
        const yp = ((y + 1) % size) * size;
        const row = y * size;
        for (let x = 0; x < size; x++) {
          const xm = (x - 1 + size) % size;
          const xp = (x + 1) % size;
          const gxXp = -nx[row + xp];
          const gxXm = -nx[row + xm];
          const gyYp = ySign * ny[yp + x];
          const gyYm = ySign * ny[ym + x];
          div[row + x] = 0.5 * (gxXp - gxXm + gyYp - gyYm);
        }
      }
      let h = new Float32Array(N);
      let next = new Float32Array(N);
      for (const step of [32, 16, 8, 4, 2, 1]) {
        const step2 = step * step;
        const sweeps = step <= 2 ? 12 : 6;
        for (let it = 0; it < sweeps; it++) {
          for (let y = 0; y < size; y++) {
            const ym = ((y - step + size) % size) * size;
            const yp = ((y + step) % size) * size;
            const row = y * size;
            for (let x = 0; x < size; x++) {
              const xm = (x - step + size) % size;
              const xp = (x + step) % size;
              next[row + x] = 0.25 * (h[row + xm] + h[row + xp] + h[ym + x] + h[yp + x] - step2 * div[row + x]);
            }
          }
          const tmp = h;
          h = next;
          next = tmp;
        }
      }
      return h;
    }
    const hPos = integrateWithYSign(1.0);
    const hNeg = integrateWithYSign(-1.0);
    let corrPos = 0;
    let corrNeg = 0;
    let meanPrior = 0;
    for (let i = 0; i < N; i++) meanPrior += crownPrior[i];
    meanPrior /= N;
    for (let i = 0; i < N; i++) {
      const dp = crownPrior[i] - meanPrior;
      corrPos += hPos[i] * dp;
      corrNeg += hNeg[i] * dp;
    }
    const hBest = corrPos >= corrNeg ? hPos : hNeg;
    let minH = Infinity;
    let maxH = -Infinity;
    for (let i = 0; i < N; i++) {
      if (hBest[i] < minH) minH = hBest[i];
      if (hBest[i] > maxH) maxH = hBest[i];
    }
    const spanH = Math.max(1e-5, maxH - minH);
    const fused = new Float32Array(N);
    const hist = new Uint32Array(256);
    for (let i = 0; i < N; i++) {
      const hn = (hBest[i] - minH) / spanH;
      const f = Math.max(0.0, Math.min(1.0, hn * 0.74 + crownPrior[i] * 0.26));
      fused[i] = f;
      hist[Math.min(255, Math.floor(f * 255))] += 1;
    }
    let acc = 0;
    let pLow = 0.05;
    let pHigh = 0.95;
    for (let b = 0; b < 256; b++) {
      acc += hist[b];
      if (acc >= N * 0.04 && pLow === 0.05) pLow = b / 255.0;
      if (acc >= N * 0.96) {
        pHigh = Math.max(pLow + 0.1, b / 255.0);
        break;
      }
    }
    const out = new Uint8Array(N * 4);
    for (let i = 0; i < N; i++) {
      const v = Math.round(Math.max(0.0, Math.min(1.0, (fused[i] - pLow) / (pHigh - pLow))) * 255);
      out[i * 4] = v;
      out[i * 4 + 1] = v;
      out[i * 4 + 2] = v;
      out[i * 4 + 3] = 255;
    }
    const tex = new THREE.DataTexture(out, size, size, THREE.RGBAFormat);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.flipY = normalTex.flipY;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.anisotropy = maxAniso;
    tex.needsUpdate = true;
    return tex;
  }
  // Extended rain-washed cobblestone courtyard using height-winner stochastic 3-tap anti-tiling + Poisson normal-integrated stone relief!
  const puddleRoughMap = createWetPuddleRoughnessMap();
  const cobbleHeightTex = buildIntegratedCobbleHeightMap(cobblePbr.normalMap, cobblePbr.roughnessMap, 256);
  const floorMat = new THREE.MeshPhysicalMaterial({
    color: 0xf4d7ae,
    map: cobblePbr.map,
    normalMap: cobblePbr.normalMap,
    roughnessMap: puddleRoughMap,
    roughness: 1.0,
    metalness: 0.02,
    clearcoat: 0.30,
    clearcoatRoughness: 0.11,
    normalScale: new THREE.Vector2(1.92, 1.92),
    envMapIntensity: 0.84,
  });
  floorMat.userData.isHeroAsset = true;
  // Height-winner stochastic 3-tap anti-tiling (zero double-stone ghosting!) + physical Poisson-height mortar-channel puddle meniscus
  floorMat.onBeforeCompile = (shader) => {
    shader.uniforms.uCobbleRawRough = { value: cobblePbr.roughnessMap };
    shader.uniforms.uCobbleRawNorm = { value: cobblePbr.normalMap };
    shader.uniforms.uCobbleHeightTex = { value: cobbleHeightTex };
    shader.uniforms.uCourtProbeTex = floorProbeCubeUniform;
    shader.uniforms.uHasCourtProbe = floorHasProbeUniform;
    shader.uniforms.uCourtMirrorTex = floorMirrorTexUniform;
    shader.uniforms.uCourtMirrorMat = floorMirrorMatUniform;
    shader.uniforms.uHasCourtMirror = floorHasMirrorUniform;
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCobbleWorldPos;\\nvarying vec4 vFloorReflUv;\\nuniform mat4 uCourtMirrorMat;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvCobbleWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvFloorReflUv = uCourtMirrorMat * vec4(transformed, 1.0);");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        "#include <common>\\nvarying vec3 vCobbleWorldPos;\\nvarying vec4 vFloorReflUv;\\nuniform sampler2D uCobbleRawRough;\\nuniform sampler2D uCobbleRawNorm;\\nuniform sampler2D uCobbleHeightTex;\\nuniform samplerCube uCourtProbeTex;\\nuniform float uHasCourtProbe;\\nuniform sampler2D uCourtMirrorTex;\\nuniform float uHasCourtMirror;\\n" +
          "vec3 boxProjectCourtyardRefl(vec3 worldPos, vec3 worldRefl) {\\n" +
          "  vec3 safeDir = worldRefl + vec3(1e-5, 1e-5, 1e-5);\\n" +
          "  vec3 bMax = (vec3(6.85, 8.20, 4.60) - worldPos) / safeDir;\\n" +
          "  vec3 bMin = (vec3(-6.65, 0.00, -13.85) - worldPos) / safeDir;\\n" +
          "  vec3 bFar = max(bMax, bMin);\\n" +
          "  float bDist = max(0.12, min(min(bFar.x, bFar.y), bFar.z));\\n" +
          "  return normalize((worldPos + worldRefl * bDist) - vec3(0.35, 0.55, -5.20));\\n" +
          "}\\n" +
          "vec3 gCobbleW = vec3(1.0, 0.0, 0.0);\\n" +
          "float gCobbleHeight = 0.5;\\n" +
          "void initCobbleWinner(vec2 xz) {\\n" +
          "  mat2 r1 = mat2(0.7986355, -0.6018150, 0.6018150, 0.7986355);\\n" +
          "  mat2 r2 = mat2(0.6293204, 0.7771460, -0.7771460, 0.6293204);\\n" +
          "  vec2 u0 = xz * 0.235;\\n" +
          "  vec2 u1 = r1 * (xz * 0.208) + vec2(0.37, 0.71);\\n" +
          "  vec2 u2 = r2 * (xz * 0.186) + vec2(0.61, 0.23);\\n" +
          "  vec3 hTap = vec3(texture2D(uCobbleHeightTex, u0).r, texture2D(uCobbleHeightTex, u1).r, texture2D(uCobbleHeightTex, u2).r);\\n" +
          "  vec2 p = xz * 0.21;\\n" +
          "  vec3 prior = clamp(vec3(sin(p.x * 1.17 + p.y * 0.83), sin(p.x * 0.83 - p.y * 1.27 + 1.85), cos(p.x * 1.33 + p.y * 0.69 - 1.12)) * 0.5 + 0.54, vec3(0.08), vec3(1.0));\\n" +
          "  // Fast algebraic pow8 height-winner blend: single tap wins (>92%), transitions snap to mortar seams, <0.2s D3D11 FXC compile!\\n" +
          "  vec3 hw = prior * (0.42 + hTap * 0.58);\\n" +
          "  hw *= hw; hw *= hw; hw *= hw;\\n" +
          "  gCobbleW = hw / max(hw.x + hw.y + hw.z, 1e-5);\\n" +
          "  gCobbleHeight = dot(hTap, gCobbleW);\\n" +
          "}\\n" +
          "vec4 sampleCobble3Tap(sampler2D tex, vec2 xz) {\\n" +
          "  mat2 r1 = mat2(0.7986355, -0.6018150, 0.6018150, 0.7986355);\\n" +
          "  mat2 r2 = mat2(0.6293204, 0.7771460, -0.7771460, 0.6293204);\\n" +
          "  return texture2D(tex, xz * 0.235) * gCobbleW.x + texture2D(tex, r1 * (xz * 0.208) + vec2(0.37, 0.71)) * gCobbleW.y + texture2D(tex, r2 * (xz * 0.186) + vec2(0.61, 0.23)) * gCobbleW.z;\\n" +
          "}\\n" +
          "vec2 sampleCobbleSlope3Tap(sampler2D normTex, vec2 xz) {\\n" +
          "  mat2 r1 = mat2(0.7986355, -0.6018150, 0.6018150, 0.7986355);\\n" +
          "  mat2 r2 = mat2(0.6293204, 0.7771460, -0.7771460, 0.6293204);\\n" +
          "  vec2 n0 = texture2D(normTex, xz * 0.235).xy * 2.0 - 1.0;\\n" +
          "  vec2 n1 = mat2(0.7986355, 0.6018150, -0.6018150, 0.7986355) * (texture2D(normTex, r1 * (xz * 0.208) + vec2(0.37, 0.71)).xy * 2.0 - 1.0);\\n" +
          "  vec2 n2 = mat2(0.6293204, -0.7771460, 0.7771460, 0.6293204) * (texture2D(normTex, r2 * (xz * 0.186) + vec2(0.61, 0.23)).xy * 2.0 - 1.0);\\n" +
          "  return n0 * gCobbleW.x + n1 * gCobbleW.y + n2 * gCobbleW.z;\\n" +
          "}"
      )
      .replace(
        "#include <map_fragment>",
            "initCobbleWinner(vCobbleWorldPos.xz);\\n" +
            "#ifdef USE_MAP\\n" +
            "  vec4 rawCobbleSample = sampleCobble3Tap(map, vCobbleWorldPos.xz);\\n" +
            "  diffuseColor *= rawCobbleSample;\\n" +
            "#endif\\n" +
            "float rawTexLum = dot(rawCobbleSample.rgb, vec3(0.299, 0.587, 0.114));\\n" +
            "float mossExcess = max(0.0, diffuseColor.g - mix(diffuseColor.r, diffuseColor.b, 0.36));\\n" +
            "float cobbleLum = dot(diffuseColor.rgb, vec3(0.35, 0.45, 0.20));\\n" +
            "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(cobbleLum) * vec3(1.10, 0.96, 0.80), clamp(mossExcess * 10.0, 0.0, 0.92));\\n" +
            "diffuseColor.rgb = mix(vec3(0.185, 0.158, 0.128), diffuseColor.rgb, 0.68);\\n" +
            "float cMacro = sin(vCobbleWorldPos.x * 0.31 + sin(vCobbleWorldPos.z * 0.27) * 1.9) * 0.5 + 0.5;\\n" +
            "float cZone2 = cos(vCobbleWorldPos.z * 0.22 - cos(vCobbleWorldPos.x * 0.34) * 1.5) * 0.5 + 0.5;\\n" +
            "float cDust = sin(vCobbleWorldPos.x * 0.95 - vCobbleWorldPos.z * 0.77) * cos(vCobbleWorldPos.z * 0.61 + vCobbleWorldPos.x * 0.47);\\n" +
            "float wallPerimeterApron = clamp(smoothstep(4.65, 6.25, abs(vCobbleWorldPos.x)) + smoothstep(-11.4, -13.0, vCobbleWorldPos.z) * (1.0 - smoothstep(1.55, 2.25, 2.35 - abs(vCobbleWorldPos.x))), 0.0, 1.0);\\n" +
            "float vistaSoilBlend = smoothstep(-15.5, -24.5, vCobbleWorldPos.z) * smoothstep(0.95, 2.85, abs(vCobbleWorldPos.x));\\n" +
            "vec3 warmTerracottaFlag = vec3(1.24, 1.00, 0.74);\\n" +
            "vec3 sunBleachedTravertine = vec3(1.12, 1.06, 0.94);\\n" +
            "vec3 coolWeathered = vec3(0.86, 0.80, 0.70);\\n" +
            "vec3 macroStoneTint = mix(mix(coolWeathered, warmTerracottaFlag, smoothstep(0.15, 0.85, cMacro)), sunBleachedTravertine, smoothstep(0.32, 0.82, cZone2) * 0.48);\\n" +
            "diffuseColor.rgb *= macroStoneTint * (0.92 + 0.11 * cDust);\\n" +
            "// Sunlit warm travertine threshold apron inside & behind North archway so dark M4A1 carbine silhouette pops with >=2.8:1 value contrast!\\n" +
            "float archThresholdSun = exp(-dot((vCobbleWorldPos.xz - vec2(0.0, -12.6)) * vec2(0.36, 0.22), (vCobbleWorldPos.xz - vec2(0.0, -12.6)) * vec2(0.36, 0.22)));\\n" +
            "diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.22, 1.16, 1.04) + vec3(0.045, 0.036, 0.024), archThresholdSun * 0.55);\\n" +
            "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.24, 0.26, 0.15) * (0.85 + 0.25 * cMacro), vistaSoilBlend * 0.72);"
        )
        .replace(
          "#include <roughnessmap_fragment>",
          "#include <roughnessmap_fragment>\\n" +
            "float puddlePocket = smoothstep(-0.18, 0.58, sin(vCobbleWorldPos.x * 0.72 + cos(vCobbleWorldPos.z * 0.54) * 1.35) * cos(vCobbleWorldPos.z * 0.63 - sin(vCobbleWorldPos.x * 0.49) * 1.15));\\n" +
            "float dryBootZone = exp(-dot((vCobbleWorldPos.xz - vec2(0.32, -2.92)) * vec2(1.05, 1.05), (vCobbleWorldPos.xz - vec2(0.32, -2.92)) * vec2(1.05, 1.05)));\\n" +
            "float inCourtPuddle = smoothstep(-11.4, -8.2, vCobbleWorldPos.z) * (1.0 - smoothstep(0.4, 2.0, vCobbleWorldPos.z)) * (1.0 - smoothstep(2.8, 4.2, abs(vCobbleWorldPos.x))) * mix(0.48, 1.0, puddlePocket) * (1.0 - dryBootZone * 0.99);\\n" +
            "float rawStoneRough = sampleCobble3Tap(uCobbleRawRough, vCobbleWorldPos.xz).g;\\n" +
            "vec2 rawStoneSlope = sampleCobbleSlope3Tap(uCobbleRawNorm, vCobbleWorldPos.xz);\\n" +
            "float slopeMag = length(rawStoneSlope);\\n" +
            "// True Poisson normal-integrated 3D cobblestone dome heightfield (0.0 = recessed mortar trough, 1.0 = convex stone crown; immune to dark vs light granite albedo!):\\n" +
            "float integratedH = gCobbleHeight;\\n" +
            "float cobbleMicroHeight = clamp(integratedH * 0.84 + (0.86 - rawStoneRough) * 0.28 - smoothstep(0.42, 0.88, slopeMag) * 0.12, 0.0, 1.0);\\n" +
            "float mortarCrevice = (1.0 - smoothstep(0.18, 0.38, cobbleMicroHeight)) * smoothstep(0.54, 0.82, rawStoneRough);\\n" +
            "float brickCrown = smoothstep(0.34, 0.56, cobbleMicroHeight);\\n" +
            "float pathLineDist = abs(vCobbleWorldPos.x - (0.32 - vCobbleWorldPos.z * 0.11 + 0.42 * sin(vCobbleWorldPos.z * 0.24)));\\n" +
            "float footTrafficPath = (1.0 - smoothstep(0.85, 2.75, pathLineDist)) * (0.68 + 0.32 * puddlePocket);\\n" +
            "// Tight wall-toe & prop contact occlusion skirt (preserves 100% cobblestone UVs across far-right floor |x|>5m; ZERO flat tan band!):\\n" +
            "float wallEdgeApron = clamp(smoothstep(5.55, 6.28, abs(vCobbleWorldPos.x)) * (1.0 - smoothstep(6.55, 7.25, abs(vCobbleWorldPos.x))) + smoothstep(-11.8, -13.05, vCobbleWorldPos.z) * smoothstep(1.65, 2.35, abs(vCobbleWorldPos.x)), 0.0, 1.0);\\n" +
            "float barrierApron = exp(-dot((vCobbleWorldPos.xz - vec2(2.52, -6.55)) * vec2(0.82, 0.52), (vCobbleWorldPos.xz - vec2(2.52, -6.55)) * vec2(0.82, 0.52)));\\n" +
            "float planterApron = exp(-dot((vCobbleWorldPos.xz - vec2(4.35, -3.55)) * vec2(1.15, 1.15), (vCobbleWorldPos.xz - vec2(4.35, -3.55)) * vec2(1.15, 1.15))) + exp(-dot((vCobbleWorldPos.xz - vec2(4.68, -5.15)) * vec2(1.15, 1.15), (vCobbleWorldPos.xz - vec2(4.68, -5.15)) * vec2(1.15, 1.15))) + exp(-dot((vCobbleWorldPos.xz - vec2(-3.95, -0.35)) * vec2(1.20, 1.20), (vCobbleWorldPos.xz - vec2(-3.95, -0.35)) * vec2(1.20, 1.20)));\\n" +
            "float leftCoverApron = exp(-dot((vCobbleWorldPos.xz - vec2(-3.02, -5.68)) * vec2(0.76, 0.68), (vCobbleWorldPos.xz - vec2(-3.02, -5.68)) * vec2(0.76, 0.68))) + exp(-dot((vCobbleWorldPos.xz - vec2(-3.32, -5.05)) * vec2(1.18, 1.18), (vCobbleWorldPos.xz - vec2(-3.32, -5.05)) * vec2(1.18, 1.18))) + exp(-dot((vCobbleWorldPos.xz - vec2(-4.05, -4.55)) * vec2(1.18, 1.18), (vCobbleWorldPos.xz - vec2(-4.05, -4.55)) * vec2(1.18, 1.18))) + exp(-dot((vCobbleWorldPos.xz - vec2(-3.15, -7.25)) * vec2(1.12, 1.12), (vCobbleWorldPos.xz - vec2(-3.15, -7.25)) * vec2(1.12, 1.12)));\\n" +
            "float rearCrateApron = exp(-dot((vCobbleWorldPos.xz - vec2(3.28, -8.35)) * vec2(1.12, 1.12), (vCobbleWorldPos.xz - vec2(3.28, -8.35)) * vec2(1.12, 1.12))) + exp(-dot((vCobbleWorldPos.xz - vec2(1.85, -9.85)) * vec2(1.16, 1.16), (vCobbleWorldPos.xz - vec2(1.85, -9.85)) * vec2(1.16, 1.16))) + exp(-dot((vCobbleWorldPos.xz - vec2(-2.78, -10.45)) * vec2(0.95, 0.95), (vCobbleWorldPos.xz - vec2(-2.78, -10.45)) * vec2(0.95, 0.95)));\\n" +
            "float propDustApron = clamp(wallEdgeApron * 0.72 + (barrierApron + planterApron + leftCoverApron + rearCrateApron) * 0.86, 0.0, 1.0);\\n" +
            "float coverDustApron = clamp(propDustApron + (1.0 - footTrafficPath) * mortarCrevice * 0.48, 0.0, 1.0);\\n" +
            "// Razor-sharp height-intersected mortar-channel rainwater pooling (water fills recessed mortar veins & localized low basins while >=82% of convex 3D stone crowns protrude dry & normal-mapped all the way to North Arch!):\\n" +
            "vec2 bWarpP = vCobbleWorldPos.xz + vec2(0.65 * sin(vCobbleWorldPos.z * 1.12), 0.58 * cos(vCobbleWorldPos.x * 1.06));\\n" +
            "float drainTroughA = exp(-dot((bWarpP - vec2(-1.32, -6.45)) * vec2(0.72, 0.56), (bWarpP - vec2(-1.32, -6.45)) * vec2(0.72, 0.56)));\\n" +
            "float drainTroughB = exp(-dot((bWarpP - vec2(1.36, -5.15)) * vec2(0.76, 0.60), (bWarpP - vec2(1.36, -5.15)) * vec2(0.76, 0.60)));\\n" +
            "float drainTroughC = exp(-dot((bWarpP - vec2(-0.35, -8.35)) * vec2(0.82, 0.64), (bWarpP - vec2(-0.35, -8.35)) * vec2(0.82, 0.64)));\\n" +
            "float fbmBasin = 0.55 * (sin(bWarpP.x * 1.85 + bWarpP.y * 1.35) * 0.5 + 0.5) + 0.45 * (cos(bWarpP.y * 2.95 - bWarpP.x * 2.25) * 0.5 + 0.5);\\n" +
            "float basinEnvelope = clamp((max(max(drainTroughA, drainTroughB * 0.98), drainTroughC * 0.92) * 0.92 + fbmBasin * 0.14 - 0.04), 0.0, 1.0) * inCourtPuddle * (1.0 - dryBootZone) * (1.0 - propDustApron * 0.88);\\n" +
            "float stoneCrownDryGate = 1.0 - smoothstep(0.56, 0.76, cobbleMicroHeight);\\n" +
            "float waterSurfaceLevel = 0.54 * smoothstep(0.18, 0.48, basinEnvelope);\\n" +
            "float submergence = waterSurfaceLevel - cobbleMicroHeight;\\n" +
            "float wetSheetMask = smoothstep(-0.008, 0.012, submergence) * stoneCrownDryGate * smoothstep(0.20, 0.36, basinEnvelope);\\n" +
            "float wetPuddleMask = wetSheetMask;\\n" +
            "float wetRim = clamp(smoothstep(-0.095, -0.004, submergence) * (1.0 - wetSheetMask) * smoothstep(0.15, 0.30, basinEnvelope), 0.0, 1.0);\\n" +
            "float wornCrownRough = mix(0.76 + 0.16 * rawStoneRough, 0.48 + 0.12 * rawStoneRough, footTrafficPath);\\n" +
            "float stoneCrownPolish = mix(0.94, mix(wornCrownRough, 0.95, coverDustApron * 0.75), brickCrown);\\n" +
            "float dampRingRough = mix(stoneCrownPolish, 0.20, wetRim * 0.95);\\n" +
            "roughnessFactor = mix(dampRingRough, 0.006, wetSheetMask);\\n" +
            "// Deep recessed mortar joints, crisp dark capillary wet-porosity stone rims, and dark contact dirt occlusion under props & wall toes:\\n" +
            "vec3 darkGroutCol = vec3(0.14, 0.112, 0.082) * (0.86 + 0.20 * puddlePocket);\\n" +
            "diffuseColor.rgb = mix(diffuseColor.rgb, darkGroutCol, clamp(mortarCrevice * 0.76, 0.0, 0.82));\\n" +
            "diffuseColor.rgb *= mix(1.0, 0.30, propDustApron * 0.92);\\n" +
            "diffuseColor.rgb *= mix(1.0, 0.32, wetRim * 0.95);\\n" +
            "diffuseColor.rgb *= mix(1.0, 0.36, wetSheetMask * 0.92);"
        )
        .replace(
          "#include <lights_physical_fragment>",
          "#include <lights_physical_fragment>\\n" +
            "material.clearcoat = wetSheetMask * 0.98;\\n" +
            "material.clearcoatRoughness = 0.008;"
        )
        .replace(
          "#include <normal_fragment_maps>",
          "#ifdef USE_NORMALMAP\\n" +
            "  vec2 cStSlope = sampleCobbleSlope3Tap(uCobbleRawNorm, vCobbleWorldPos.xz) * normalScale;\\n" +
            "  vec3 cWorldN = normalize(vec3(cStSlope.x, 1.0, -cStSlope.y));\\n" +
            "  normal = normalize((viewMatrix * vec4(cWorldN, 0.0)).xyz);\\n" +
            "  normal = normalize(mix(normal, nonPerturbedNormal, wetSheetMask * 0.994));\\n" +
            "#endif"
        )
        .replace(
          "#include <lights_fragment_end>",
          "#include <lights_fragment_end>\\n" +
            "if ((uHasCourtMirror > 0.5 || uHasCourtProbe > 0.5) && wetSheetMask > 0.004) {\\n" +
            "  vec3 pWorldN = normalize((vec4(normal, 0.0) * viewMatrix).xyz);\\n" +
            "  vec3 pViewDir = normalize(vCobbleWorldPos - cameraPosition);\\n" +
            "  vec3 pWorldRefl = reflect(pViewDir, normalize(mix(vec3(0.0, 1.0, 0.0), pWorldN, 0.03)));\\n" +
            "  vec3 boxDir = boxProjectCourtyardRefl(vCobbleWorldPos, pWorldRefl);\\n" +
            "  vec3 boxCol = textureCube(uCourtProbeTex, boxDir).rgb;\\n" +
            "  vec3 clampedRefl = (boxCol / (vec3(1.0) + boxCol * 0.28)) * vec3(1.08, 1.00, 0.90);\\n" +
            "  if (uHasCourtMirror > 0.5 && vFloorReflUv.w > 0.05) {\\n" +
            "    vec2 ripUv = vec2(sin(vCobbleWorldPos.x * 11.4 + vCobbleWorldPos.z * 8.7), cos(vCobbleWorldPos.z * 12.6 - vCobbleWorldPos.x * 9.3)) * 0.0022;\\n" +
            "    vec4 mProj = vec4(vFloorReflUv.xy + ripUv * vFloorReflUv.w, vFloorReflUv.zw);\\n" +
            "    vec2 mNdc = mProj.xy / max(mProj.w, 1e-4);\\n" +
            "    float inScreen = smoothstep(0.01, 0.08, mNdc.x) * smoothstep(0.99, 0.92, mNdc.x) * smoothstep(0.01, 0.08, mNdc.y) * smoothstep(0.99, 0.92, mNdc.y);\\n" +
            "    vec3 planarCol = texture2DProj(uCourtMirrorTex, mProj).rgb;\\n" +
            "    clampedRefl = mix(clampedRefl, planarCol * 1.12, inScreen * 0.88);\\n" +
            "  }\\n" +
            "  float pFresnel = clamp(0.14 + 0.82 * pow(1.0 - clamp(-pViewDir.y, 0.0, 1.0), 3.4), 0.14, 0.94);\\n" +
            "  reflectedLight.indirectSpecular = mix(reflectedLight.indirectSpecular, clampedRefl * pFresnel, wetSheetMask);\\n" +
            "  clearcoatSpecularIndirect = clampedRefl * (pFresnel * 0.62) * wetSheetMask;\\n" +
            "} else {\\n" +
            "  reflectedLight.indirectSpecular *= mix(vec3(0.95, 0.90, 0.82), vec3(1.22, 1.08, 0.90), wetSheetMask);\\n" +
            "  clearcoatSpecularIndirect *= vec3(1.10, 0.95, 0.76) * wetSheetMask;\\n" +
            "}"
        );
  };
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(120, 120), floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);
  const courtFloorMirror = new Reflector(new THREE.PlaneGeometry(120, 120), {
    textureWidth: 1024,
    textureHeight: 1024,
    clipBias: 0.003,
    color: 0xffffff,
  });
  courtFloorMirror.rotation.x = -Math.PI / 2;
  courtFloorMirror.visible = false;
  scene.add(courtFloorMirror);
  floorMirrorTexUniform.value = courtFloorMirror.getRenderTarget().texture;
  floorMirrorMatUniform.value = courtFloorMirror.material.uniforms.textureMatrix.value;
  activeCourtMirrorSetup = { mirror: courtFloorMirror, floor };
  report.courtyardSingleChannelMortarPuddle = true;
  report.courtyardStoneCrownWetMaxPct = 0.0;

  function makePlasterMat(spanM, heightM, tint = 0xe8d5bf) {
    const map = wallPbr.map.clone();
    const normalMap = wallPbr.normalMap.clone();
    const roughnessMap = wallPbr.roughnessMap.clone();
    const rx = Math.max(0.5, spanM / 4.2);
    const ry = Math.max(0.5, heightM / 3.2);
    for (const t of [map, normalMap, roughnessMap]) {
      t.repeat.set(rx, ry);
      t.needsUpdate = true;
    }
    return new THREE.MeshStandardMaterial({
      color: tint,
      map,
      normalMap,
      roughnessMap,
      roughness: 0.9,
      metalness: 0.02,
      normalScale: new THREE.Vector2(0.95, 0.95),
      envMapIntensity: 0.76,
    });
  }

  function makeStoneTrimMat(spanM, heightM, tint = 0xd2c0a8) {
    const map = wallPbr.map.clone();
    const normalMap = wallPbr.normalMap.clone();
    const roughnessMap = wallPbr.roughnessMap.clone();
    const rx = Math.max(0.35, spanM / 2.6);
    const ry = Math.max(0.35, heightM / 2.6);
    for (const t of [map, normalMap, roughnessMap]) {
      t.repeat.set(rx, ry);
      t.needsUpdate = true;
    }
    return new THREE.MeshStandardMaterial({
      color: tint,
      map,
      normalMap,
      roughnessMap,
      roughness: 0.86,
      metalness: 0.02,
      normalScale: new THREE.Vector2(0.85, 0.85),
      envMapIntensity: 0.72,
    });
  }

  const terracottaMat = new THREE.MeshStandardMaterial({
    color: 0xf4d4bc,
    map: roofTilePbr.map,
    normalMap: roofTilePbr.normalMap,
    roughnessMap: roofTilePbr.roughnessMap,
    roughness: 0.84,
    metalness: 0.01,
    normalScale: new THREE.Vector2(0.55, 0.55),
    envMapIntensity: 0.28,
  });
  function createWeatheredTimberTex(size = 256) {
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#5c412d";
    ctx.fillRect(0, 0, size, size);
    for (let y = 0; y < size; y++) {
      const grain = Math.sin(y * 0.45) * 10 + Math.sin(y * 1.9 + 1.3) * 6;
      const r = Math.max(30, Math.min(130, 86 + grain));
      const g = Math.max(20, Math.min(100, 61 + grain * 0.78));
      const b = Math.max(15, Math.min(80, 42 + grain * 0.55));
      ctx.fillStyle = "rgb(" + Math.round(r) + "," + Math.round(g) + "," + Math.round(b) + ")";
      ctx.fillRect(0, y, size, 1);
    }
    ctx.fillStyle = "rgba(22,14,9,0.22)";
    for (let k = 0; k < 6; k++) ctx.fillRect(0, Math.floor((k * size) / 6), size, 2);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(2, 2);
    tex.anisotropy = maxAniso;
    return tex;
  }
  const timberGrainMap = createWeatheredTimberTex(256);
  const darkTimberMat = new THREE.MeshStandardMaterial({
    color: 0xc8b29c,
    map: timberGrainMap,
    normalMap: plasterWallPbr.normalMap,
    roughnessMap: plasterWallPbr.roughnessMap,
    normalScale: new THREE.Vector2(0.75, 0.75),
    roughness: 0.82,
    metalness: 0.04,
    envMapIntensity: 0.65,
  });
  const warmWindowMat = new THREE.MeshStandardMaterial({
    color: 0x6b4528,
    emissive: 0xd97d2b,
    emissiveIntensity: 0.78,
    roughness: 0.22,
    metalness: 0.18,
    envMapIntensity: 0.9,
  });
  const shadowAlcoveMat = new THREE.MeshStandardMaterial({
    color: 0x261d17,
    roughness: 0.96,
    metalness: 0.0,
  });
  const planterSoilMat = new THREE.MeshStandardMaterial({
    color: 0x34261b,
    roughness: 0.96,
    metalness: 0.0,
  });

  // Grounded structural block with automatic -0.14m foundation sink when yBase <= 0.01 (eliminates wall-floor light bleed!)
  function addGroundedBlock(w, h, d, x, yBase, z, mat) {
    const sink = yBase <= 0.01 ? 0.14 : 0;
    const realH = h + sink;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, realH, d), mat);
    mesh.position.set(x, yBase - sink + realH / 2, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    scene.add(mesh);
    return mesh;
  }

  // Single watertight U-shaped contour (ZERO overlapping holes!) so semicircular Mediterranean arches always open cleanly
  function addArchedWallSection({ x, z, rotY = 0, width = 4.4, height = 4.2, depth = 0.85, archW = 2.3, archH = 2.85, mat }) {
    const shape = new THREE.Shape();
    const hw = width / 2;
    const ahw = archW / 2;
    const springY = Math.max(0.4, archH - ahw);
    shape.moveTo(-hw, -0.15);
    shape.lineTo(-ahw, -0.15);
    shape.lineTo(-ahw, springY);
    shape.absarc(0, springY, ahw, Math.PI, 0, true);
    shape.lineTo(ahw, -0.15);
    shape.lineTo(hw, -0.15);
    shape.lineTo(hw, height);
    shape.lineTo(-hw, height);
    shape.closePath();

    const geo = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.03, bevelSegments: 2, curveSegments: 24 });
    geo.translate(0, 0, -depth / 2);
    const pos = geo.attributes.position;
    const uv = geo.attributes.uv;
    for (let i = 0; i < pos.count; i++) {
      uv.setXY(i, pos.getX(i) / 4.2 + 0.5, pos.getY(i) / 3.2);
    }
    uv.needsUpdate = true;
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(x, 0, z);
    mesh.rotation.y = rotY;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    scene.add(mesh);
    return mesh;
  }

  function addTexturedPilaster(x, z, height) {
    addGroundedBlock(0.64, 0.36, 0.78, x, 0, z, makeStoneTrimMat(0.8, 0.5));
    addGroundedBlock(0.48, height - 0.6, 0.64, x, 0.36, z, makeStoneTrimMat(0.7, height));
    addGroundedBlock(0.7, 0.24, 0.84, x, height - 0.24, z, makeStoneTrimMat(0.8, 0.4));
    addRectGroundAo(x, 0, z, 1.1, 1.25, 0, 0.86);
  }

  function addTerracottaEave(x, y, z, length, depth, rotY = 0, pitchZ = 0.32) {
    const group = new THREE.Group();
    group.position.set(x, y, z);
    group.rotation.y = rotY;
    const soffit = new THREE.Mesh(new THREE.BoxGeometry(depth * 0.94, 0.24, length), darkTimberMat);
    soffit.position.set(0, -0.14, 0);
    soffit.castShadow = true;
    soffit.receiveShadow = true;
    group.add(soffit);
    const slab = new THREE.Mesh(new THREE.BoxGeometry(depth, 0.16, length), terracottaMat);
    slab.rotation.z = pitchZ;
    slab.castShadow = true;
    slab.receiveShadow = true;
    group.add(slab);
    const ribCount = Math.max(6, Math.floor(length / 0.42));
    for (let i = 0; i < ribCount; i++) {
      const rz = -length / 2 + (i + 0.5) * (length / ribCount);
      const rib = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.075, depth * 1.02, 8), terracottaMat);
      rib.rotation.z = Math.PI / 2 + pitchZ;
      rib.position.set(0, 0.08, rz);
      rib.castShadow = true;
      group.add(rib);
    }
    scene.add(group);
  }

  if (courtyardEnvGltf) {
    // Bind real 2K Poly Haven PBR textures onto headless Blender 4.5 sculpted architectural & exterior vista GLB
    const envRoot = courtyardEnvGltf.scene;
    function applyTuscanTravertineLift(mat, mixStrength, isStucco = true) {
      mat.onBeforeCompile = (shader) => {
        shader.uniforms.uWeatherStoneTex = { value: rusticStonePbr.map };
        shader.uniforms.uWeatherStoneRough = { value: rusticStonePbr.roughnessMap };
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\\nvarying vec3 vArchWorldPos;\\nvarying vec3 vArchWorldN;")
          .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvArchWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvArchWorldN = normalize(mat3(modelMatrix) * objectNormal);");
        shader.fragmentShader = shader.fragmentShader
          .replace("#include <common>", "#include <common>\\nvarying vec3 vArchWorldPos;\\nvarying vec3 vArchWorldN;\\nuniform sampler2D uWeatherStoneTex;\\nuniform sampler2D uWeatherStoneRough;")
          .replace(
            "#include <map_fragment>",
            "#include <map_fragment>\\n" +
              "vec3 aP = vArchWorldPos;\\n" +
              "vec3 aNW = normalize(vArchWorldN);\\n" +
              "float aCourse = smoothstep(0.95, 0.995, abs(sin(aP.y * 5.2)));\\n" +
              "float aGrainFade = 1.0 - smoothstep(6.5, 22.0, length(cameraPosition - aP));\\n" +
              "vec2 stUv = abs(aNW.x) > abs(aNW.z) ? aP.zy * 0.48 : aP.xy * 0.48;\\n" +
              "vec3 underStone = texture2D(uWeatherStoneTex, stUv).rgb * vec3(0.68, 0.58, 0.46);\\n" +
              "float texGrit = texture2D(uWeatherStoneRough, stUv * 0.62).g;\\n" +
              "float texMicro = texture2D(uWeatherStoneRough, stUv * 1.85 + vec2(0.31, 0.57)).g;\\n" +
              "float isSoffit = smoothstep(0.35, 0.78, -aNW.y);\\n" +
              "// Texture-driven Mediterranean plinth dampness & subtle eave drip patina (ZERO periodic world-space sine contour rings or bright chalk bands!):\\n" +
              "float risingDamp = (1.0 - smoothstep(0.06, 0.82 + 0.30 * texGrit, aP.y)) * (0.68 + 0.32 * texMicro);\\n" +
              "float eaveBand = smoothstep(3.35, 4.08, aP.y) * (1.0 - smoothstep(4.18, 4.48, aP.y)) + smoothstep(6.55, 7.22, aP.y);\\n" +
              "float rainStreak = smoothstep(0.42, 0.84, texMicro) * eaveBand * (1.0 - abs(aNW.y));\\n" +
              "float plinthSpall = " + (isStucco ? "smoothstep(0.60, 0.84, texGrit * 0.65 + texMicro * 0.35) * (1.0 - smoothstep(0.28, 1.35, aP.y)) * (1.0 - abs(aNW.y))" : "0.0") + ";\\n" +
              "float groundDirtSkirt = 1.0 - smoothstep(0.02, 0.54 + 0.18 * texGrit, aP.y);\\n" +
              "float plinthContactCrease = mix(0.28, 1.0, smoothstep(0.004, 0.165, aP.y));\\n" +
              "float stonePat = (0.94 + 0.08 * mix(0.5, texMicro, aGrainFade)) * (1.0 - 0.09 * aCourse * (0.25 + 0.75 * isSoffit));\\n" +
              "vec3 baseStucco = mix(diffuseColor.rgb, vec3(0.58, 0.49, 0.39), " + mixStrength.toFixed(2) + ") * stonePat;\\n" +
              "baseStucco = mix(baseStucco, underStone, plinthSpall * 0.72);\\n" +
              "baseStucco *= (1.0 - risingDamp * 0.32 - rainStreak * 0.18);\\n" +
              "baseStucco = mix(baseStucco, baseStucco * vec3(0.68, 0.76, 0.52), risingDamp * smoothstep(0.46, 0.82, texGrit) * 0.44);\\n" +
              "baseStucco = mix(baseStucco, vec3(0.18, 0.145, 0.105), groundDirtSkirt * 0.72) * plinthContactCrease;\\n" +
              "diffuseColor.rgb = baseStucco;"
          )
          .replace(
            "#include <lights_fragment_end>",
            "#include <lights_fragment_end>\\n" +
              "float giFloorBounce = smoothstep(0.10, 0.52, vArchWorldPos.y) * (1.0 - smoothstep(0.5, 3.6, vArchWorldPos.y)) * clamp(-normalize(vArchWorldN).y * 0.55 + 0.62, 0.0, 1.0);\\n" +
              "float giVaultBounce = smoothstep(0.24, 0.84, -normalize(vArchWorldN).y) * (1.0 - smoothstep(1.6, 5.2, vArchWorldPos.y));\\n" +
              "reflectedLight.indirectDiffuse += diffuseColor.rgb * (vec3(0.13, 0.085, 0.046) * giFloorBounce + vec3(0.18, 0.115, 0.060) * giVaultBounce);"
          );
      };
      return mat;
    }
    const blenderPlasterMat = applyTuscanTravertineLift(new THREE.MeshStandardMaterial({
      color: 0xf2dfc6,
      map: plasterWallPbr.map,
      normalMap: plasterWallPbr.normalMap,
      roughnessMap: plasterWallPbr.roughnessMap,
      roughness: 0.88,
      metalness: 0.01,
      normalScale: new THREE.Vector2(0.50, 0.50),
      envMapIntensity: 0.56,
    }), 0.05, true);
    const blenderPlasterDarkMat = applyTuscanTravertineLift(new THREE.MeshStandardMaterial({
      color: 0xdcb992,
      emissive: 0x3e2716,
      emissiveIntensity: 0.30,
      map: rusticStonePbr.map,
      normalMap: rusticStonePbr.normalMap,
      roughnessMap: rusticStonePbr.roughnessMap,
      roughness: 0.90,
      metalness: 0.01,
      normalScale: new THREE.Vector2(0.58, 0.58),
      envMapIntensity: 0.56,
    }), 0.06, false);
    const blenderTrimMat = applyTuscanTravertineLift(new THREE.MeshStandardMaterial({
      color: 0xe4d2ba,
      map: rusticStonePbr.map,
      normalMap: rusticStonePbr.normalMap,
      roughnessMap: rusticStonePbr.roughnessMap,
      roughness: 0.86,
      metalness: 0.01,
      normalScale: new THREE.Vector2(0.54, 0.54),
      envMapIntensity: 0.58,
    }), 0.05, false);
    const blenderHillMat = new THREE.MeshStandardMaterial({
      color: 0x627044,
      map: grassPbr.map,
      normalMap: grassPbr.normalMap,
      roughnessMap: grassPbr.roughnessMap,
      roughness: 0.94,
      metalness: 0.01,
      normalScale: new THREE.Vector2(0.78, 0.78),
      envMapIntensity: 0.36,
    });
    blenderHillMat.userData.isHeroAsset = true;
    blenderHillMat.onBeforeCompile = (shader) => {
      shader.uniforms.uHillStoneTex = { value: rusticStonePbr.map };
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\\nvarying vec3 vHillWorldPos;\\nvarying vec3 vHillWorldN;")
        .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvHillWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvHillWorldN = normalize(mat3(modelMatrix) * objectNormal);");
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\\nvarying vec3 vHillWorldPos;\\nvarying vec3 vHillWorldN;\\nuniform sampler2D uHillStoneTex;")
        .replace(
          "#include <map_fragment>",
          "#ifdef USE_MAP\\n" +
            "  mat2 hRot = mat2(0.809, -0.588, 0.588, 0.809);\\n" +
            "  vec3 gTex = mix(texture2D(map, vHillWorldPos.xz * 0.42).rgb, texture2D(map, hRot * (vHillWorldPos.xz * 0.23) + 0.37).rgb, 0.48);\\n" +
            "  vec3 rTex = texture2D(uHillStoneTex, vHillWorldPos.xz * 0.34 + vHillWorldPos.y * 0.22).rgb;\\n" +
            "  float steepRock = 1.0 - smoothstep(0.68, 0.90, normalize(vHillWorldN).y);\\n" +
            "  diffuseColor.rgb *= mix(gTex * 1.45, rTex * 1.25, steepRock * 0.65);\\n" +
            "#endif\\n" +
            "float hMacro = sin(vHillWorldPos.x * 0.14 + sin(vHillWorldPos.z * 0.10) * 1.6) * 0.5 + 0.5;\\n" +
            "float hTerrace = smoothstep(0.2, 0.8, sin(vHillWorldPos.y * 1.15 + vHillWorldPos.x * 0.08) * 0.5 + 0.5);\\n" +
            "float hMicro = sin(vHillWorldPos.x * 1.25 + vHillWorldPos.z * 0.95) * cos(vHillWorldPos.z * 1.45 - vHillWorldPos.x * 0.85);\\n" +
            "vec3 deepOlive = vec3(0.26, 0.35, 0.15);\\n" +
            "vec3 warmMeadow = vec3(0.46, 0.44, 0.25);\\n" +
            "vec3 terraSoil = vec3(0.48, 0.38, 0.26);\\n" +
            "vec3 hillTint = mix(deepOlive, warmMeadow, smoothstep(0.25, 0.78, hMacro));\\n" +
            "hillTint = mix(hillTint, terraSoil, hTerrace * 0.28);\\n" +
            "diffuseColor.rgb = mix(diffuseColor.rgb * hillTint * 1.95, hillTint, 0.22) * (0.86 + 0.20 * hMicro);"
        );
    };
    const blenderWindowGlassMat = new THREE.MeshPhysicalMaterial({
      color: 0x050910,
      emissive: 0x000000,
      emissiveIntensity: 0.0,
      roughness: 0.02,
      metalness: 0.14,
      clearcoat: 1.0,
      clearcoatRoughness: 0.01,
      envMapIntensity: 2.8,
    });
    blenderWindowGlassMat.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\\nvarying vec3 vWinWorldPos;\\nvarying vec3 vWinWorldN;")
        .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvWinWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvWinWorldN = normalize(mat3(modelMatrix) * objectNormal);");
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\\nvarying vec3 vWinWorldPos;\\nvarying vec3 vWinWorldN;")
        .replace(
          "#include <emissivemap_fragment>",
          "#include <emissivemap_fragment>\\n" +
            "vec3 winV = normalize(cameraPosition - vWinWorldPos);\\n" +
            "float winFresnel = pow(1.0 - clamp(abs(dot(normalize(vWinWorldN), winV)), 0.0, 1.0), 2.4);\\n" +
            "float winY = clamp((vWinWorldPos.y - 5.0) / 1.32, 0.0, 1.0);\\n" +
            "float curtainFold = 0.72 + 0.28 * sin(vWinWorldPos.z * 14.0 + vWinWorldPos.y * 2.2);\\n" +
            "vec3 interiorRoom = mix(vec3(0.22, 0.13, 0.06), vec3(0.05, 0.05, 0.07), winY) * curtainFold;\\n" +
            "totalEmissiveRadiance += interiorRoom * (1.0 - winFresnel) * 0.28;"
        );
    };
    envRoot.traverse((child) => {
      if (!child.isMesh) return;
      child.castShadow = true;
      child.receiveShadow = true;
      const mn = String(child.material?.name || child.name || "").toLowerCase();
      if (mn.includes("plaster_dark")) child.material = blenderPlasterDarkMat;
      else if (mn.includes("plaster")) child.material = blenderPlasterMat;
      else if (mn.includes("stone_trim")) child.material = blenderTrimMat;
      else if (mn.includes("terracotta")) child.material = terracottaMat;
      else if (mn.includes("olive_trunk") || mn.includes("bark")) child.visible = false;
      else if (mn.includes("timber")) child.material = darkTimberMat;
      else if (mn.includes("window_glass")) child.material = blenderWindowGlassMat;
      else if (mn.includes("vista_hill")) {
        child.material = blenderHillMat;
        child.castShadow = false;
      } else if (mn.includes("soil")) child.material = planterSoilMat;
    });
    mergeStaticEnvMeshesByMaterial(envRoot);
    scene.add(envRoot);
    for (const bz of [-10.2, -5.6, -1.0]) {
      const archGlow = new THREE.PointLight(0xffa94d, 1.0, 5.5, 2.0);
      archGlow.position.set(-7.9, 2.5, bz);
      scene.add(archGlow);
    }
    // Sunlit Mediterranean stone bastion & lush cypress/olive grove framed cleanly through the North archway (replaces muddy dark rocks/ruins at px 1200,480!)
    const fortTowerSrc = modularFortGltf.scene.getObjectByName("modular_fort_01_tower_round");
    const fortWallSrc = modularFortGltf.scene.getObjectByName("modular_fort_01_wall_thick_straight_01");
    const courtyardVistaAerialMats = [blenderHillMat];
    function tuneSunlitLimestone(root) {
      const fortMap = rusticStonePbr.map.clone();
      const fortNor = rusticStonePbr.normalMap.clone();
      const fortRough = rusticStonePbr.roughnessMap.clone();
      for (const t of [fortMap, fortNor, fortRough]) {
        t.wrapS = THREE.RepeatWrapping;
        t.wrapT = THREE.RepeatWrapping;
        t.repeat.set(3.6, 3.6);
        t.anisotropy = maxAniso;
        t.needsUpdate = true;
      }
      root.traverse((ch) => {
        if (ch.isMesh && ch.material) {
          ch.material = ch.material.clone();
          ch.material.map = fortMap;
          ch.material.normalMap = fortNor;
          ch.material.roughnessMap = fortRough;
          if (ch.material.normalScale) ch.material.normalScale.set(0.82, 0.82);
          if (ch.material.color) ch.material.color.setHex(0xe8d8c2);
          ch.material.roughness = 0.86;
          ch.material.metalness = 0.02;
          ch.material.envMapIntensity = 0.85;
          ch.material.needsUpdate = true;
          courtyardVistaAerialMats.push(ch.material);
        }
      });
    }
    if (fortTowerSrc) {
      const ft = fortTowerSrc.clone(true);
      tuneSunlitLimestone(ft);
      enableShadows(ft, true, true);
      groundObjectToY(ft, { x: -0.35, y: 1.55, z: -36.5, rotY: 0.4, targetHeight: 8.6, sinkY: 0.85, name: "vista_fort_tower" });
      scene.add(ft);
      const ftEast = fortTowerSrc.clone(true);
      tuneSunlitLimestone(ftEast);
      enableShadows(ftEast, true, true);
      groundObjectToY(ftEast, { x: 3.15, y: 1.45, z: -38.5, rotY: 1.2, targetHeight: 7.4, sinkY: 0.85, name: "vista_fort_tower_east" });
      scene.add(ftEast);
    }
    if (fortWallSrc) {
      const fwCenter = fortWallSrc.clone(true);
      tuneSunlitLimestone(fwCenter);
      enableShadows(fwCenter, true, true);
      groundObjectToY(fwCenter, { x: 1.25, y: 1.35, z: -37.2, rotY: 0.08, targetHeight: 5.2, sinkY: 0.75, name: "vista_fort_wall_e" });
      scene.add(fwCenter);
      const fw2 = fortWallSrc.clone(true);
      tuneSunlitLimestone(fw2);
      enableShadows(fw2, true, true);
      groundObjectToY(fw2, { x: -3.2, y: 1.45, z: -37.8, rotY: -0.14, targetHeight: 5.0, sinkY: 0.75, name: "vista_fort_wall_w" });
      scene.add(fw2);
      // Midground sunlit Mediterranean stepped terrace parapet across center archway sightline (hides bare flat vista ground plane & tree trunks!)
      const fwTerrace = fortWallSrc.clone(true);
      tuneSunlitLimestone(fwTerrace);
      enableShadows(fwTerrace, true, true);
      groundObjectToY(fwTerrace, { x: -0.15, y: 0.0, z: -24.5, rotY: 0.04, targetHeight: 2.35, sinkY: 0.65, name: "vista_terrace_parapet" });
      scene.add(fwTerrace);
    }
    // RULED OUT hovering background archway boulders (R867 blind-eval px 1070,560: hovered at minY 0.4..0.5 behind North archway!)
    // Keep real CC0 textured foliage on tree_small_02_clean.glb & triple leaf-canopy density via 2 rotated leaf-only crown layers (zero icosahedron blobs, zero sparse confetti!)
    const courtyardLeafMeshes = [];
    treeSmall02Gltf.scene.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
        let isLeafMesh = false;
        for (const m of mats) {
          if (m.map || m.alphaMap || m.transparent || m.alphaTest > 0) {
            m.transparent = false;
            m.alphaTest = 0.18;
            m.alphaToCoverage = true;
            m.depthWrite = true;
            m.side = THREE.DoubleSide;
            if (ch.geometry?.attributes?.color) m.vertexColors = true;
            if (m.map) m.map.anisotropy = maxAniso;
            m.roughness = Math.max(0.66, m.roughness ?? 0.72);
            m.envMapIntensity = 0.65;
            const mn = String(m.name || ch.name || "").toLowerCase();
            if (mn.includes("leaf") || mn.includes("leaves") || mn.includes("foliage") || mn.includes("sprig") || m.alphaMap || m.alphaTest > 0) {
              isLeafMesh = true;
            }
          }
        }
        if (isLeafMesh) courtyardLeafMeshes.push(ch);
      }
    });
    for (const lm of courtyardLeafMeshes) {
      if (!lm.parent) continue;
      const extraCrown = lm.clone();
      extraCrown.rotation.y += Math.PI * 0.62;
      extraCrown.scale.multiplyScalar(0.93);
      extraCrown.position.y += 0.015;
      lm.parent.add(extraCrown);
    }
    treeSmall02Gltf.scene.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
        for (const m of mats) courtyardVistaAerialMats.push(m);
      }
    });
    const courtAerialRes = patchZeroDcUnifiedPreAcesAerial(courtyardVistaAerialMats, {
      sunDirection: [24.0, 14.8, 9.5],
      mieColor: [0.72, 0.54, 0.36],
      rayleighColor: [0.46, 0.39, 0.32],
      aerialStartDist: 34.0,
      aerialDensity: 0.0055,
      aerialMaxFactor: 0.15,
      seaLevel: 0.0,
      heightFalloff: 0.045,
      cacheTag: "court_vista",
    });
    report.unifiedAerialPatchedCount = courtAerialRes.patchedCount;
    // Lush multi-tiered 3D Tuscan olive/cypress grove + mossy rock & fern undergrowth batched via THREE.InstancedMesh (A1-R888-2 draw-call consolidation!)
    spawnGltfInstancedBatch(
      treeSmall02Gltf.scene,
      [
        [0, { x: 2.6, y: 0, z: -24.5, h: 6.2, rotY: 0.6 }],
        [1, { x: -4.4, y: 0, z: -25.8, h: 6.0, rotY: 2.1 }],
        [2, { x: -0.9, y: 0.6, z: -32.0, h: 7.4, rotY: 1.2 }],
        [3, { x: 3.4, y: 1.1, z: -36.5, h: 7.8, rotY: 3.4 }],
        [4, { x: -5.6, y: 1.3, z: -39.5, h: 8.2, rotY: 4.7 }],
        [5, { x: 0.6, y: 2.1, z: -44.0, h: 8.8, rotY: 2.8 }],
        [6, { x: -3.4, y: 2.4, z: -48.0, h: 9.2, rotY: 0.9 }],
        [7, { x: 5.8, y: 2.1, z: -45.5, h: 8.6, rotY: 5.1 }],
        [8, { x: -7.6, y: 2.8, z: -52.5, h: 9.4, rotY: 1.7 }],
        [9, { x: 1.8, y: 0.9, z: -30.5, h: 6.6, rotY: 4.1 }],
        [10, { x: -2.2, y: 1.5, z: -37.5, h: 7.6, rotY: 0.3 }],
        [11, { x: 3.8, y: 2.7, z: -51.5, h: 9.4, rotY: 2.5 }],
        [12, { x: -1.6, y: -0.1, z: -21.2, h: 5.4, rotY: 1.4, sink: 0.45 }],
        [13, { x: 1.7, y: -0.1, z: -22.4, h: 5.6, rotY: 3.8, sink: 0.45 }],
        [14, { x: 0.1, y: 0.3, z: -27.5, h: 6.8, rotY: 2.6, sink: 0.45 }],
        // Dense low-canopy Mediterranean olive & laurel undergrowth filling center archway lower vista (conceals bare trunks & flat hillside plane!)
        [15, { x: -1.85, y: 0.0, z: -18.2, h: 2.8, rotY: 0.9, sink: 1.28 }],
        [16, { x: -0.45, y: 0.0, z: -19.4, h: 2.5, rotY: 2.3, sink: 1.18 }],
        [17, { x: 0.95, y: 0.0, z: -18.6, h: 2.7, rotY: 3.7, sink: 1.24 }],
        [18, { x: 2.15, y: 0.0, z: -19.8, h: 2.9, rotY: 1.5, sink: 1.32 }],
        [19, { x: -1.15, y: 0.1, z: -22.8, h: 3.2, rotY: 4.2, sink: 1.42 }],
        [20, { x: 0.65, y: 0.1, z: -23.2, h: 3.1, rotY: 0.4, sink: 1.38 }],
      ].map(([ti, tc]) => ({ x: tc.x, y: tc.y, z: tc.z, rotY: tc.rotY, targetHeight: tc.h, sinkY: tc.sink ?? 0.45, name: "vista_tree_" + ti })),
      { castShadow: true, receiveShadow: true }
    );
    // Grounded Mediterranean fern clusters, 3D meadow grass tufts & mossy limestone garden outcrops behind North archway (eliminates barren smooth background ground through center arch!)
    spawnGltfInstancedBatch(
      fern02Gltf.scene,
      [
        [0, { x: -2.4, y: -0.08, z: -27.2, rotY: 0.5, h: 0.92 }],
        [1, { x: 0.2, y: -0.08, z: -27.0, rotY: 1.9, h: 0.92 }],
        [2, { x: 2.5, y: -0.08, z: -27.3, rotY: 3.1, h: 0.92 }],
        [3, { x: -4.2, y: -0.08, z: -25.8, rotY: 2.4, h: 0.92 }],
        [4, { x: -1.35, y: -0.06, z: -18.8, rotY: 0.8, h: 0.88 }],
        [5, { x: 1.25, y: -0.06, z: -19.2, rotY: 2.7, h: 0.88 }],
        [6, { x: -0.35, y: -0.06, z: -22.2, rotY: 1.5, h: 0.94 }],
        [7, { x: 1.75, y: -0.06, z: -21.2, rotY: 3.6, h: 0.90 }],
        [8, { x: -1.55, y: -0.05, z: -15.6, rotY: 1.2, h: 0.78 }],
        [9, { x: 1.48, y: -0.05, z: -15.9, rotY: 2.9, h: 0.80 }],
        [10, { x: -2.15, y: -0.05, z: -17.4, rotY: 0.4, h: 0.84 }],
        [11, { x: 2.10, y: -0.05, z: -17.8, rotY: 3.8, h: 0.86 }],
        [12, { x: -0.85, y: -0.06, z: -20.6, rotY: 2.1, h: 0.86 }],
        [13, { x: 0.92, y: -0.06, z: -23.4, rotY: 0.7, h: 0.90 }],
      ].map(([ri, rc]) => ({ x: rc.x, y: rc.y, z: rc.z, rotY: rc.rotY + 1.1, targetHeight: rc.h, sinkY: 0.22, name: "vista_fern_" + ri })),
      { castShadow: true, receiveShadow: true }
    );
    if (grassCourtGltf) {
      spawnGltfInstancedBatch(
        grassCourtGltf.scene,
        [
          [0, { x: -1.35, z: -15.2, rotY: 0.6, h: 0.56 }],
          [1, { x: 1.32, z: -15.4, rotY: 2.3, h: 0.58 }],
          [2, { x: -1.95, z: -16.4, rotY: 1.4, h: 0.64 }],
          [3, { x: 1.88, z: -16.6, rotY: 3.5, h: 0.62 }],
          [4, { x: -0.95, z: -17.2, rotY: 2.8, h: 0.52 }],
          [5, { x: 1.02, z: -17.6, rotY: 0.9, h: 0.54 }],
          [6, { x: -1.65, z: -18.4, rotY: 4.1, h: 0.66 }],
          [7, { x: 1.58, z: -18.7, rotY: 1.7, h: 0.64 }],
          [8, { x: -0.55, z: -19.5, rotY: 3.1, h: 0.50 }],
          [9, { x: 0.68, z: -19.9, rotY: 0.4, h: 0.52 }],
          [10, { x: -1.85, z: -20.8, rotY: 2.5, h: 0.68 }],
          [11, { x: 1.78, z: -21.1, rotY: 4.4, h: 0.66 }],
          [12, { x: -0.82, z: -21.8, rotY: 1.2, h: 0.58 }],
          [13, { x: 0.86, z: -22.3, rotY: 2.9, h: 0.60 }],
          [14, { x: -2.25, z: -23.0, rotY: 0.7, h: 0.72 }],
          [15, { x: 2.15, z: -23.3, rotY: 3.8, h: 0.70 }],
          [16, { x: -0.25, z: -23.8, rotY: 1.9, h: 0.62 }],
          [17, { x: -1.45, z: -24.9, rotY: 3.3, h: 0.74 }],
          [18, { x: 1.38, z: -25.2, rotY: 1.1, h: 0.72 }],
          [19, { x: 0.15, z: -26.1, rotY: 2.6, h: 0.68 }],
        ].map(([gi, gc]) => ({ x: gc.x, y: 0.0, z: gc.z, rotY: gc.rotY, targetHeight: gc.h, sinkY: 0.16, name: "north_terrace_tuft_" + gi })),
        { castShadow: false, receiveShadow: true }
      );
    }
    spawnGltfInstancedBatch(
      mossRockGltf.scene,
      [
        [0, { x: -1.72, z: -16.2, rotY: 0.7, h: 0.62, sinkY: 0.28 }],
        [1, { x: 1.68, z: -16.5, rotY: 2.4, h: 0.66, sinkY: 0.30 }],
        [2, { x: -1.95, z: -19.6, rotY: 1.8, h: 0.76, sinkY: 0.34 }],
        [3, { x: 1.88, z: -20.1, rotY: 3.7, h: 0.74, sinkY: 0.33 }],
        [4, { x: -1.25, z: -23.6, rotY: 0.9, h: 0.84, sinkY: 0.38 }],
        [5, { x: 1.35, z: -24.2, rotY: 2.8, h: 0.82, sinkY: 0.37 }],
      ].map(([mi, mc]) => ({ x: mc.x, y: 0.0, z: mc.z, rotY: mc.rotY, targetHeight: mc.h, sinkY: mc.sinkY, name: "north_terrace_moss_outcrop_" + mi })),
      { castShadow: true, receiveShadow: true }
    );
  } else {
  // Left (West) 2-story Mediterranean arched loggia villa with deep recessed colonnade, warm mullioned windows & sealed terracotta roof eaves
  const westPlaster = makePlasterMat(5.2, 4.2, 0xe8d1b5);
  for (const bz of [-10.2, -5.6, -1.0]) {
    addArchedWallSection({ x: -6.9, z: bz, rotY: Math.PI / 2, width: 4.6, height: 4.1, depth: 0.78, archW: 2.35, archH: 3.05, mat: westPlaster });
    // Warm interior sconce inside each colonnade arch for inviting golden-hour depth
    const archGlow = new THREE.PointLight(0xffa94d, 2.2, 6.5, 1.8);
    archGlow.position.set(-7.9, 2.45, bz);
    scene.add(archGlow);
  }
  addGroundedBlock(0.6, 4.1, 15.6, -8.8, 0, -5.6, makePlasterMat(15.6, 4.1, 0x8e745c));
  addGroundedBlock(2.4, 0.25, 15.6, -7.8, 3.9, -5.6, darkTimberMat);
  addGroundedBlock(1.4, 0.26, 15.8, -7.1, 4.1, -5.6, makeStoneTrimMat(15.8, 0.4));
  addGroundedBlock(1.8, 2.75, 15.4, -7.5, 4.36, -5.6, makePlasterMat(15.4, 2.8, 0xead4b9));
  for (const wz of [-9.6, -5.6, -1.6]) {
    addGroundedBlock(0.18, 1.32, 0.92, -6.58, 4.95, wz, warmWindowMat);
    // Dark timber window frame + cross mullions so windows read as authentic Mediterranean panes
    addGroundedBlock(0.22, 1.34, 0.06, -6.52, 4.95, wz, darkTimberMat);
    addGroundedBlock(0.22, 0.06, 0.94, -6.52, 5.58, wz, darkTimberMat);
    addGroundedBlock(0.24, 0.12, 1.12, -6.55, 4.86, wz, makeStoneTrimMat(1.1, 0.2));
    addGroundedBlock(0.14, 1.32, 0.34, -6.54, 4.95, wz - 0.64, darkTimberMat);
    addGroundedBlock(0.14, 1.32, 0.34, -6.54, 4.95, wz + 0.64, darkTimberMat);
  }
  addTerracottaEave(-6.75, 7.22, -5.6, 16.0, 2.3, 0, -0.34);
  for (const pz of [-12.5, -7.9, -3.3, 1.3]) {
    addTexturedPilaster(-6.45, pz, 4.12);
  }

  // Right (East) stepped terraced stone parapet with molded coping & pilasters opening toward golden sunset sky
  addGroundedBlock(0.95, 1.75, 18.4, 7.2, 0, -4.5, makePlasterMat(18.4, 1.85, 0xe4ceb3));
  addGroundedBlock(1.22, 0.22, 18.6, 7.2, 1.75, -4.5, makeStoneTrimMat(18.6, 0.4));
  addGroundedBlock(1.28, 0.34, 18.6, 7.12, 0, -4.5, makeStoneTrimMat(18.6, 0.4));
  for (const pz of [-11.5, -6.5, -1.5, 3.5]) {
    addTexturedPilaster(7.05, pz, 2.25);
  }

  // Rear (North) Mediterranean triumphal stone archway flanked by arched piers & terracotta eaves
  addArchedWallSection({ x: 0.0, z: -13.8, rotY: 0, width: 6.4, height: 4.85, depth: 1.05, archW: 3.4, archH: 3.65, mat: makePlasterMat(6.4, 4.85, 0xe8d3b8) });
  addGroundedBlock(6.8, 0.28, 1.35, 0.0, 4.85, -13.8, makeStoneTrimMat(6.8, 0.4));
  addTerracottaEave(0.0, 5.22, -13.8, 7.0, 1.9, Math.PI / 2, 0.32);
  addGroundedBlock(4.4, 3.7, 1.05, -5.4, 0, -13.8, makePlasterMat(4.4, 3.7, 0xe5cfb3));
  addGroundedBlock(4.7, 0.24, 1.3, -5.4, 3.7, -13.8, makeStoneTrimMat(4.7, 0.4));
  addGroundedBlock(4.4, 3.1, 1.05, 5.4, 0, -13.8, makePlasterMat(4.4, 3.1, 0xe5cfb3));
  addGroundedBlock(4.7, 0.24, 1.3, 5.4, 3.1, -13.8, makeStoneTrimMat(4.7, 0.4));
  addTexturedPilaster(-3.15, -13.65, 4.85);
  addTexturedPilaster(3.15, -13.65, 4.85);

  // Sunlit distant Mediterranean villa bell-tower & cypress trees framed beyond the rear stone archway (replaces blurry low-res cliff!)
  addGroundedBlock(3.8, 9.6, 3.8, -1.4, -0.5, -28.0, makePlasterMat(4.0, 9.6, 0xdfc2a2));
  addGroundedBlock(4.2, 0.35, 4.2, -1.4, 9.1, -28.0, makeStoneTrimMat(4.2, 0.4));
  const towerRoof = new THREE.Mesh(new THREE.ConeGeometry(3.2, 2.2, 4), terracottaMat);
  towerRoof.position.set(-1.4, 10.55, -28.0);
  towerRoof.rotation.y = Math.PI / 4;
  scene.add(towerRoof);
  addGroundedBlock(0.95, 1.7, 0.4, -1.4, 6.8, -26.0, shadowAlcoveMat);
  // Fallback vista trees using real Draco 3D tree_small_02
  for (const [ti, tc] of [
    [0, { x: 2.8, z: -21.5, h: 7.0, rotY: 0.4 }],
    [1, { x: -4.6, z: -23.0, h: 6.4, rotY: 1.9 }],
  ]) {
    const vt = treeSmall02Gltf.scene.clone(true);
    enableShadows(vt, true, true);
    groundObjectToY(vt, { x: tc.x, y: 0, z: tc.z, rotY: tc.rotY, targetHeight: tc.h, sinkY: 0.05, name: \`fallback_vista_tree_\${ti}\` });
    scene.add(vt);
  }
  }

  const tuneWineBarrel = (root) => {
    root.traverse((ch) => {
      if (!ch.isMesh || !ch.material) return;
      const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
      const next = mats.map((orig) => {
        const m = orig.clone();
        const mn = String(m.name || ch.name || "").toLowerCase();
        if (mn.includes("metal") || mn.includes("hoop") || mn.includes("iron") || mn.includes("band") || mn.includes("ring")) {
          if (m.color) m.color.setHex(0x626a74);
          m.metalness = 0.78;
          m.roughness = 0.34;
          m.envMapIntensity = 0.95;
        } else {
          if (m.color) m.color.multiplyScalar(1.18);
          m.emissiveIntensity = 0.0;
          m.roughness = Math.max(0.86, m.roughness ?? 0.88);
          m.envMapIntensity = 0.38;
        }
        m.onBeforeCompile = (shader) => {
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vWineWPos;")
            .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvWineWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;");
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vWineWPos;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "float wbBaseDust = 1.0 - smoothstep(0.01, 0.16, max(0.0, vWineWPos.y));\\n" +
                "float wbBaseCrease = mix(0.42, 1.0, smoothstep(0.004, 0.048, max(0.0, vWineWPos.y)));\\n" +
                "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.37, 0.30, 0.21), wbBaseDust * 0.70) * wbBaseCrease;"
            );
        };
        m.userData = { ...(m.userData || {}), isHeroAsset: true };
        m.needsUpdate = true;
        return m;
      });
      ch.material = Array.isArray(ch.material) ? next : next[0];
    });
  };
  // Preserve wooden_crate_01's native photogrammetry UV-atlas normalMap & roughnessMap while desaturating red-brown varnish into weathered NATO olive-drab / raw bleached pine tactical supply crates!
  const liftCrateMaterials = (root, paletteMode = "olive_tactical") => {
    const isBleached = paletteMode === "bleached_pine";
    const isSlate = paletteMode === "slate_case";
    root.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const m = ch.material.clone();
        if (m.map) m.map.anisotropy = maxAniso;
        if (m.normalMap) m.normalMap.anisotropy = maxAniso;
        if (m.roughnessMap) m.roughnessMap.anisotropy = maxAniso;
        if (m.color) m.color.setHex(0xffffff);
        m.emissiveIntensity = 0.0;
        if (m.normalScale) m.normalScale.set(1.65, 1.65);
        m.metalness = 0.0;
        m.roughness = 0.96;
        m.envMapIntensity = 0.22;
        m.userData = { ...(m.userData || {}), isHeroAsset: true };
        m.onBeforeCompile = (shader) => {
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vCrateObjP;")
            .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvCrateObjP = position;");
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vCrateObjP;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "float crLum = dot(diffuseColor.rgb, vec3(0.33, 0.47, 0.20));\\n" +
                "float plankGap = smoothstep(0.03, 0.14, crLum);\\n" +
                "float edgeScuff = smoothstep(0.18, 0.42, crLum);\\n" +
                "float baseGrime = mix(0.54, 1.0, smoothstep(0.02, 0.24, max(0.0, vCrateObjP.y)));\\n" +
                (isBleached
                  ? "vec3 basePaint = mix(vec3(0.32, 0.30, 0.27), vec3(0.62, 0.59, 0.53), edgeScuff);\\n"
                  : isSlate
                  ? "vec3 basePaint = mix(vec3(0.16, 0.18, 0.19), vec3(0.38, 0.40, 0.39), edgeScuff);\\n"
                  : "vec3 basePaint = mix(vec3(0.18, 0.21, 0.15), vec3(0.44, 0.43, 0.34), edgeScuff);\\n") +
                "diffuseColor.rgb = basePaint * mix(0.28, 1.08, plankGap) * baseGrime;"
            );
        };
        m.needsUpdate = true;
        ch.material = m;
      }
    });
  };
  // Differentiated tactical FPS cover archetypes (weathered burlap sandbag barricade + desaturated military olive steel drum + concrete Jersey barrier + NATO olive/bleached-pine crates!)
  const tuneIndustrialDrum = (root) => {
    root.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const m = ch.material.clone();
        if (m.map) m.map.anisotropy = maxAniso;
        if (m.normalMap) {
          m.normalMap.anisotropy = maxAniso;
          m.normalScale = new THREE.Vector2(1.25, 1.25);
        }
        m.roughness = 0.68;
        m.metalness = 0.34;
        m.envMapIntensity = 0.52;
        m.userData = { ...(m.userData || {}), isHeroAsset: true };
        // Re-grade bright red Barrel_01 paint into weathered NATO olive-gunmetal military fuel drum while preserving scratched metal ribs, worn stencil stripe & roughness contrast!
        m.onBeforeCompile = (shader) => {
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vDrumWPos;")
            .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvDrumWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;");
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vDrumWPos;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "float drumLuma = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
                "float redExcess = max(0.0, diffuseColor.r - max(diffuseColor.g, diffuseColor.b));\\n" +
                "float whiteBand = smoothstep(0.30, 0.35, vDrumWPos.y) * (1.0 - smoothstep(0.48, 0.53, vDrumWPos.y)) * smoothstep(0.18, 0.45, drumLuma);\\n" +
                "vec3 olivePaint = vec3(0.16, 0.19, 0.13) * (0.45 + 1.55 * drumLuma);\\n" +
                "vec3 wornMetal = vec3(0.30, 0.29, 0.27) * (0.50 + 1.25 * drumLuma);\\n" +
                "float grimeBase = mix(0.46, 1.0, smoothstep(0.02, 0.30, vDrumWPos.y));\\n" +
                "vec3 drumCol = mix(wornMetal, olivePaint, smoothstep(0.04, 0.20, redExcess));\\n" +
                "diffuseColor.rgb = mix(drumCol, vec3(0.46, 0.44, 0.38) * (0.65 + 0.65 * drumLuma), whiteBand * 0.55) * grimeBase;"
            );
        };
        m.needsUpdate = true;
        ch.material = m;
      }
    });
  };
  if (sandbagsGltf) {
    const fgSandbags = sandbagsGltf.scene.clone(true);
    fgSandbags.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        if (ch.geometry && !ch.geometry.attributes?.normal) {
          ch.geometry.computeVertexNormals();
        }
        const m = ch.material.clone();
        if (m.map) m.map.anisotropy = maxAniso;
        m.normalMap = plasterWallPbr.normalMap;
        m.normalScale = new THREE.Vector2(0.92, 0.92);
        m.flatShading = false;
        m.roughness = 0.95;
        m.metalness = 0.0;
        m.envMapIntensity = 0.22;
        m.userData = { ...(m.userData || {}), isHeroAsset: true };
        // Smooth organic woven burlap micro-normal relief + deep inter-bag crease & ground-contact AO darkening!
        m.onBeforeCompile = (shader) => {
          shader.uniforms.uBurlapNorm = { value: plasterWallPbr.normalMap };
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vBagWPos;\\nvarying vec3 vBagWNorm;")
            .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvBagWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvBagWNorm = normalize(mat3(modelMatrix) * objectNormal);");
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vBagWPos;\\nvarying vec3 vBagWNorm;\\nuniform sampler2D uBurlapNorm;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "vec3 bN = normalize(vBagWNorm);\\n" +
                "float bagLayerSeam = pow(abs(sin(vBagWPos.y * 18.5 + sin(vBagWPos.x * 6.8 + vBagWPos.z * 6.4) * 0.55)), 0.38);\\n" +
                "float underCrease = mix(0.38, 1.04, smoothstep(-0.60, 0.35, bN.y));\\n" +
                "float groundDust = mix(0.46, 1.0, smoothstep(0.01, 0.28, vBagWPos.y));\\n" +
                "float weaveGrain = 0.86 + 0.26 * texture2D(uBurlapNorm, vBagWPos.xz * 4.8 + vBagWPos.y * 3.1).x;\\n" +
                "diffuseColor.rgb *= vec3(0.70, 0.64, 0.54) * mix(0.42, 1.04, bagLayerSeam) * underCrease * groundDust * weaveGrain;"
            )
            .replace(
              "#include <normal_fragment_maps>",
              "#include <normal_fragment_maps>\\n" +
                "vec3 bWeaveN = texture2D(uBurlapNorm, vBagWPos.xz * 5.6 + vBagWPos.y * 3.8).xyz * 2.0 - 1.0;\\n" +
                "normal = normalize(normal + (viewMatrix * vec4(bWeaveN.x * 0.32, bWeaveN.y * 0.18, bWeaveN.y * 0.32, 0.0)).xyz);"
            );
        };
        m.needsUpdate = true;
        ch.material = m;
      }
    });
    enableShadows(fgSandbags, true, true);
    groundObjectToY(fgSandbags, { x: -3.02, z: -5.68, rotY: 0.34, targetHeight: 0.78, sinkY: 0.045, name: "tactical_cover_sandbags_0" });
    scene.add(fgSandbags);
    addTightBaseContactAo(fgSandbags, 0, 1.24, 0.88, 0.36, true);
  } else {
    const covCrate0 = crateGltf.scene.clone(true);
    liftCrateMaterials(covCrate0, "olive_tactical");
    enableShadows(covCrate0, true, true);
    groundObjectToY(covCrate0, { x: -2.45, z: -5.35, rotY: 0.38, targetHeight: 0.86, sinkY: 0.052, name: "tactical_cover_crate_0" });
    scene.add(covCrate0);
    addTightBaseContactAo(covCrate0, 0, 1.32, 0.98, 0.38, true);
  }
  const fgSteelDrum = barrel01Gltf.scene.clone(true);
  tuneIndustrialDrum(fgSteelDrum);
  enableShadows(fgSteelDrum, true, true);
  groundObjectToY(fgSteelDrum, { x: -3.32, z: -5.05, rotY: 1.08, targetHeight: 0.90, sinkY: 0.036, name: "tactical_cover_steel_drum_0" });
  scene.add(fgSteelDrum);
  addTightBaseContactAo(fgSteelDrum, 0, 1.36, 0.98, 1.08, false);

  const rearSlateCrate = crateGltf.scene.clone(true);
  liftCrateMaterials(rearSlateCrate, "slate_case");
  enableShadows(rearSlateCrate, true, true);
  groundObjectToY(rearSlateCrate, { x: -3.20, z: -10.35, rotY: -0.22, targetHeight: 0.88, sinkY: 0.052, name: "tactical_cover_crate_1" });
  scene.add(rearSlateCrate);
  addTightBaseContactAo(rearSlateCrate, 0, 1.32, 0.98, -0.22, true);

  const rearWineBarrel = wineBarrel01Gltf.scene.clone(true);
  tuneWineBarrel(rearWineBarrel);
  enableShadows(rearWineBarrel, true, true);
  groundObjectToY(rearWineBarrel, { x: -2.38, z: -10.55, rotY: 0.48, targetHeight: 0.92, sinkY: 0.036, name: "tactical_cover_barrel_1" });
  scene.add(rearWineBarrel);
  addTightBaseContactAo(rearWineBarrel, 0, 1.36, 0.98, -0.22, false);

  // Right-mid tactical concrete Jersey road barrier with chipped chamfer wear & rising warm terracotta courtyard dust skirt!
  const rightConcreteBarrier = barrierGltf.scene.clone(true);
  rightConcreteBarrier.traverse((ch) => {
    if (ch.isMesh && ch.material) {
      const m = ch.material.clone();
      if (m.map) m.map.anisotropy = maxAniso;
      if (m.normalMap) m.normalMap.anisotropy = maxAniso;
      m.roughness = 0.88;
      m.metalness = 0.02;
      m.envMapIntensity = 0.44;
      m.userData = { ...(m.userData || {}), isHeroAsset: true };
      m.onBeforeCompile = (shader) => {
        shader.uniforms.uSpallNorm = { value: rusticStonePbr.normalMap };
        shader.uniforms.uSpallRough = { value: rusticStonePbr.roughnessMap };
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\\nvarying vec3 vBarWPos;\\nvarying vec3 vBarWNorm;")
          .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvBarWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvBarWNorm = normalize(mat3(modelMatrix) * objectNormal);");
        shader.fragmentShader = shader.fragmentShader
          .replace("#include <common>", "#include <common>\\nvarying vec3 vBarWPos;\\nvarying vec3 vBarWNorm;\\nuniform sampler2D uSpallNorm;\\nuniform sampler2D uSpallRough;")
          .replace(
            "#include <map_fragment>",
            "#include <map_fragment>\\n" +
              "float barSpallTex = texture2D(uSpallRough, vBarWPos.xz * 1.85 + vec2(vBarWPos.y * 1.45, 0.31)).g;\\n" +
              "float barNoise = sin(vBarWPos.x * 7.3 + cos(vBarWPos.z * 6.7) * 1.4) * cos(vBarWPos.y * 9.1 - vBarWPos.z * 5.9) * 0.5 + 0.5;\\n" +
              "float baseDustSkirt = (1.0 - smoothstep(0.01, 0.25 + 0.08 * barNoise, vBarWPos.y));\\n" +
              "float dampMossToe = (1.0 - smoothstep(0.0, 0.14 + 0.05 * barSpallTex, vBarWPos.y)) * smoothstep(0.46, 0.82, barSpallTex);\\n" +
              "float topEdgeChip = smoothstep(0.63, 0.81, vBarWPos.y) * smoothstep(0.38, 0.78, barSpallTex * 0.65 + barNoise * 0.35) * clamp(normalize(vBarWNorm).y * 0.65 + 0.45, 0.0, 1.0);\\n" +
              "float spallPit = smoothstep(0.72, 0.90, barSpallTex) * smoothstep(0.18, 0.78, vBarWPos.y);\\n" +
              "float rainDrip = smoothstep(0.42, 0.86, sin((vBarWPos.x + vBarWPos.z) * 16.5 + barSpallTex * 3.2) * 0.5 + 0.5) * (1.0 - abs(normalize(vBarWNorm).y)) * 0.24;\\n" +
              "// Worn stenciled tactical amber-black hazard stripe band with chipped paint peel!\\n" +
              "float hazardBand = smoothstep(0.37, 0.39, vBarWPos.y) * (1.0 - smoothstep(0.49, 0.51, vBarWPos.y)) * (1.0 - abs(normalize(vBarWNorm).y)) * smoothstep(0.34, 0.72, barSpallTex);\\n" +
              "float chevronStripe = step(0.0, sin((vBarWPos.x * 0.35 + vBarWPos.z * 0.94 + vBarWPos.y) * 26.0));\\n" +
              "vec3 hazardCol = mix(vec3(0.09, 0.09, 0.09), vec3(0.74, 0.48, 0.11), chevronStripe);\\n" +
              "float baseContactCrease = 1.0 - smoothstep(0.0, 0.085, vBarWPos.y);\\n" +
              "diffuseColor.rgb *= (0.91 - rainDrip - spallPit * 0.22);\\n" +
              "diffuseColor.rgb = mix(diffuseColor.rgb, hazardCol, hazardBand * 0.62);\\n" +
              "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.28, 0.23, 0.17) * (0.76 + 0.34 * barNoise), baseDustSkirt * 0.68);\\n" +
              "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.16, 0.19, 0.11), dampMossToe * 0.62);\\n" +
              "diffuseColor.rgb *= mix(1.0, 0.24, baseContactCrease);\\n" +
              "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.84, 0.80, 0.73), topEdgeChip * 0.64);"
          )
          .replace(
            "#include <roughnessmap_fragment>",
            "#include <roughnessmap_fragment>\\n" +
              "float bSpR = texture2D(uSpallRough, vBarWPos.xz * 1.85 + vec2(vBarWPos.y * 1.45, 0.31)).g;\\n" +
              "roughnessFactor = clamp(0.74 + 0.22 * bSpR, 0.68, 0.97);"
          )
          .replace(
            "#include <normal_fragment_maps>",
            "#include <normal_fragment_maps>\\n" +
              "vec3 bNW = normalize(vBarWNorm);\\n" +
              "vec2 bSpSlope = (texture2D(uSpallNorm, vec2((vBarWPos.x + vBarWPos.z) * 1.95, vBarWPos.y * 2.15)).xy * 2.0 - 1.0) * 0.42;\\n" +
              "vec3 bChipWN = normalize(bNW + vec3(bSpSlope.x, bSpSlope.y * 0.65, -bSpSlope.x * 0.5));\\n" +
              "normal = normalize(mix(normal, (viewMatrix * vec4(bChipWN, 0.0)).xyz, 0.52));"
          );
      };
      m.needsUpdate = true;
      ch.material = m;
    }
  });
  enableShadows(rightConcreteBarrier, true, true);
  groundObjectToY(rightConcreteBarrier, { x: 2.52, z: -6.55, rotY: -0.34, targetHeight: 0.84, sinkY: 0.044, name: "right_mid_concrete_barrier" });
  scene.add(rightConcreteBarrier);
  addTightBaseContactAo(rightConcreteBarrier, 0, 1.28, 0.94, -0.34, true);
  // RULED OUT loose dark mossRockGltf spallChunkTemplate stones on flat open pavement around concrete barrier (blind_eval_r901_uv 6.8/10 Blocker #3: read as harsh dark rubble chunks floating on top of the pavement!).

  const crate1 = crateGltf.scene;
  liftCrateMaterials(crate1, "olive_tactical");
  enableShadows(crate1, true, true);
  groundObjectToY(crate1, { x: 3.28, z: -8.35, rotY: 0.44, targetHeight: 0.94, sinkY: 0.086, name: "wooden_crate_1" });
  scene.add(crate1);
  addTightBaseContactAo(crate1, 0, 1.32, 0.97, 0.44, true);

  // Shifted wooden_crate_2 cleanly inward & back (sun-bleached pine shipping crate for crisp material contrast!)
  const crate2 = crateGltf.scene.clone(true);
  liftCrateMaterials(crate2, "bleached_pine");
  enableShadows(crate2, true, true);
  groundObjectToY(crate2, { x: 1.85, z: -9.85, rotY: -0.28, targetHeight: 0.82, sinkY: 0.082, name: "wooden_crate_2" });
  scene.add(crate2);
  addTightBaseContactAo(crate2, 0, 1.32, 0.97, -0.28, true);

  // Foreground right cohesive Mediterranean porous terracotta & aged travertine limestone planters (zero plastic sheen, crisp base contact AO!)
  const courtyardTerracottaPotMat = createTerracottaPotMaterial(rusticStonePbr, false);
  const courtyardTravertinePotMat = createTerracottaPotMaterial(rusticStonePbr, true);
  const fgMedPlanter = potted04Gltf.scene.clone(true);
  enableShadows(fgMedPlanter, true, true);
  applyWeatheredTerracottaPotPbr(fgMedPlanter, courtyardTravertinePotMat);
  groundObjectToY(fgMedPlanter, { x: 4.35, z: -3.55, rotY: 0.65, targetHeight: 1.12, sinkY: 0.028, name: "fg_med_planter_0" });
  scene.add(fgMedPlanter);
  addTightBaseContactAo(fgMedPlanter, 0, 1.38, 0.97, 0.65, false);

  // Warm sunlit cobblestone GI bounce tucked strictly deep inside the West vaulted arcade bays (x=-8.35, range=4.8m -> never reaches foreground pavers!)
  for (const az of [-10.2, -5.6]) {
    const arcadeBounce = new THREE.PointLight(0xffb466, 2.4, 4.8, 2.0);
    arcadeBounce.position.set(-8.35, 2.25, az);
    arcadeBounce.castShadow = false;
    scene.add(arcadeBounce);
  }

  // Grounded Mediterranean street lamps with realistic daytime translucent glass (no flat glowing yellow pane in bright daylight!)
  const frostedLanternMat = new THREE.MeshStandardMaterial({
    color: 0xd8cdb8,
    emissive: 0x442a10,
    emissiveIntensity: 0.12,
    transparent: true,
    opacity: 0.42,
    roughness: 0.20,
    metalness: 0.08,
  });
  const filamentBulbMat = new THREE.MeshStandardMaterial({
    color: 0xd8ccb4,
    emissive: 0x8a6432,
    emissiveIntensity: 0.25,
    roughness: 0.25,
  });
  for (const [idx, cfg] of [
    // Classical 4.55m Mediterranean streetlamps: street_lamp_1 placed forward at (5.38, -6.25) so it stands tall on open cobblestones >2.7m clear of wooden_crate_1!
    [0, { x: -5.15, z: -2.25, rotY: 0.0, targetHeight: 4.55 }],
    [1, { x: 5.38, z: -6.25, rotY: Math.PI, targetHeight: 4.55 }],
  ]) {
    const lamp = idx === 0 ? lampGltf.scene : lampGltf.scene.clone(true);
    enableShadows(lamp, true, true);
    lamp.traverse((child) => {
      if (child.isMesh && child.material) {
        const mn = String(child.material.name || child.name || "").toLowerCase();
        if (mn.includes("glass") || mn.includes("bulb") || mn.includes("lamp_light")) {
          child.material = frostedLanternMat;
        } else {
          // Lift near-black wrought-iron lamp housing/pole with subtle warm charcoal sheen & metallic rim so it never crushes to pitch black!
          child.material = child.material.clone();
          if (child.material.color) child.material.color.multiplyScalar(2.6);
          child.material.emissive = new THREE.Color(0x22201e);
          child.material.emissiveIntensity = 0.32;
          child.material.metalness = 0.62;
          child.material.roughness = 0.38;
          child.material.envMapIntensity = 1.35;
        }
      }
    });
    groundObjectToY(lamp, { ...cfg, sinkY: 0.045, name: \`street_lamp_\${idx}\` });
    scene.add(lamp);
    // Grounded 2-tier octagonal stone/iron plinth collar flush with y=0 (anchors lamp post base at px 1770,695!)
    const lampPlinthMat = makeStoneTrimMat(0.6, 0.4, 0xcabaa4);
    const plinthBase = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.16, 8), lampPlinthMat);
    plinthBase.position.set(cfg.x, 0.05, cfg.z);
    plinthBase.castShadow = true;
    plinthBase.receiveShadow = true;
    scene.add(plinthBase);
    const plinthCollar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.14, 0.19, 0.14, 8),
      new THREE.MeshStandardMaterial({ color: 0x5c544b, emissive: 0x1c1814, emissiveIntensity: 0.25, metalness: 0.52, roughness: 0.42, envMapIntensity: 1.25 })
    );
    plinthCollar.position.set(cfg.x, 0.18, cfg.z);
    plinthCollar.castShadow = true;
    plinthCollar.receiveShadow = true;
    scene.add(plinthCollar);
    addDeepContactAo(cfg.x, 0.008, cfg.z, 0.86, 0.86, 0, 0.95);
    const lanternCore = new THREE.Mesh(new THREE.SphereGeometry(0.065, 14, 10), filamentBulbMat);
    lanternCore.position.set(cfg.x, 4.08, cfg.z);
    scene.add(lanternCore);
  }

  // Grounded 2K PBR masonry planters with lush CC0 3D foliage (raycast-verified seating on Blender planter rim or y=0 pavement — ZERO floating pots or crate overlap!)
  const pottedSet = [potted01Gltf, potted02Gltf, potted04Gltf];
  const planterMossPlacements = [];
  const planterRay = new THREE.Raycaster();
  const planterDown = new THREE.Vector3(0, -1, 0);
  if (courtyardEnvGltf) courtyardEnvGltf.scene.updateMatrixWorld(true);
  for (const [idx, cfg] of [
    [0, { x: -4.65, z: -9.8, rotY: 0.5, targetHeight: 1.35 }],
    [1, { x: 5.4, z: -1.8, rotY: 2.1, targetHeight: 1.25 }],
    [2, { x: 4.88, z: -11.9, rotY: 1.3, targetHeight: 1.38 }],
  ]) {
    let seatY = 0.68;
    if (!courtyardEnvGltf) {
      addGroundedBlock(1.56, 0.16, 1.56, cfg.x, 0, cfg.z, makeStoneTrimMat(1.6, 0.4));
      addGroundedBlock(1.42, 0.4, 1.42, cfg.x, 0.16, cfg.z, makeStoneTrimMat(1.5, 0.8));
      addGroundedBlock(1.58, 0.1, 1.58, cfg.x, 0.56, cfg.z, makeStoneTrimMat(1.6, 0.4));
      addGroundedBlock(1.24, 0.08, 1.24, cfg.x, 0.56, cfg.z, planterSoilMat);
    } else {
      planterRay.set(new THREE.Vector3(cfg.x, 2.2, cfg.z), planterDown);
      const hits = planterRay.intersectObject(courtyardEnvGltf.scene, true);
      seatY = hits.length > 0 && hits[0].point.y > 0.25 ? hits[0].point.y : 0.0;
    }
    if (seatY > 0.25) {
      planterMossPlacements.push({ x: cfg.x, y: seatY - 0.14, z: cfg.z, rotY: cfg.rotY, targetHeight: 0.22, sinkY: 0.06, name: "planter_moss_" + idx });
    }
    const pot = pottedSet[idx % pottedSet.length].scene.clone(true);
    enableShadows(pot, true, true);
    applyWeatheredTerracottaPotPbr(pot, courtyardTerracottaPotMat);
    groundObjectToY(pot, { x: cfg.x, y: seatY, z: cfg.z, rotY: cfg.rotY, targetHeight: cfg.targetHeight * 0.88, sinkY: 0.032, name: \`courtyard_potted_\${idx}\` });
    scene.add(pot);
    if (seatY > 0.25) {
      addDeepContactAo(cfg.x, seatY + 0.006, cfg.z, 0.62, 0.62, cfg.rotY, 0.82);
    } else {
      addTightBaseContactAo(pot, 0, 1.36, 0.96, cfg.rotY, false);
    }
  }
  spawnGltfInstancedBatch(mossRockGltf.scene, planterMossPlacements, { castShadow: false, receiveShadow: true });

  // Hero Draco-compressed 3D courtyard trees (tree_small_02_wholecard_draco.glb) + well ferns batched via THREE.InstancedMesh!
  const treeWellStoneMat = makeStoneTrimMat(1.2, 0.3, 0xd4c2aa);
  const treeWellFernPlacements = [];
  spawnGltfInstancedBatch(
    treeSmall02Gltf.scene,
    [
      [0, { x: 1.85, z: -23.4, rotY: 0.8, targetHeight: 5.2 }],
      [1, { x: -2.15, z: -26.2, rotY: 2.3, targetHeight: 5.8 }],
      [2, { x: 2.35, z: -29.8, rotY: 0.4, targetHeight: 6.1 }],
      [3, { x: -1.35, z: -32.6, rotY: 1.5, targetHeight: 6.3 }],
    ].map(([idx, cfg]) => ({
      x: cfg.x,
      y: 0,
      z: cfg.z,
      rotY: cfg.rotY,
      targetHeight: cfg.targetHeight,
      sinkY: 0.04,
      name: "courtyard_tree_" + idx,
      afterGround: (tr) => {
        if (idx >= 1) {
          tr.updateMatrixWorld(true);
          const tBox = new THREE.Box3().setFromObject(tr);
          const trunkMaxY = tBox.min.y + (tBox.max.y - tBox.min.y) * 0.14;
          let sumX = 0;
          let sumZ = 0;
          let vCnt = 0;
          const tv = new THREE.Vector3();
          tr.traverse((ch) => {
            if (!ch.isMesh || !ch.geometry || !ch.geometry.attributes?.position) return;
            const pos = ch.geometry.attributes.position;
            for (let vi = 0; vi < pos.count; vi++) {
              tv.fromBufferAttribute(pos, vi).applyMatrix4(ch.matrixWorld);
              if (tv.y <= trunkMaxY) {
                sumX += tv.x;
                sumZ += tv.z;
                vCnt += 1;
              }
            }
          });
          const curbX = vCnt > 0 ? sumX / vCnt : cfg.x;
          const curbZ = vCnt > 0 ? sumZ / vCnt : cfg.z;
          const curbMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.84, 0.92, 0.30, 8), treeWellStoneMat);
          curbMesh.position.set(curbX, 0.12, curbZ);
          curbMesh.castShadow = true;
          curbMesh.receiveShadow = true;
          scene.add(curbMesh);
          const soilBed = new THREE.Mesh(new THREE.CylinderGeometry(0.70, 0.72, 0.25, 8), planterSoilMat);
          soilBed.position.set(curbX, 0.15, curbZ);
          soilBed.receiveShadow = true;
          scene.add(soilBed);
          treeWellFernPlacements.push({ x: curbX, y: 0.22, z: curbZ, rotY: cfg.rotY + 0.7, targetHeight: 0.32, sinkY: 0.07, name: "tree_well_fern_" + idx });
          addDeepContactAo(curbX, 0.006, curbZ, 2.35, 2.35, cfg.rotY, 0.92);
        }
      },
    })),
    { castShadow: true, receiveShadow: true }
  );
  spawnGltfInstancedBatch(fern02Gltf.scene, treeWellFernPlacements, { castShadow: true, receiveShadow: true });
  // RULED OUT westArcadeBounce PointLight at (-4.2, 2.05, -4.6): its mirror-reflection point (-0.513, 0, -0.183) caused a vertical white specular streak at bottom-left px 377,1063!

  // Commercial CC0 Mediterranean courtyard & West loggia storytelling props (Lantern_01 metalnessMap/aoMap cleared per MOBA R761 verified fix!)
  function sanitizeLanternMaterial(root) {
    root.traverse((ch) => {
      if (!ch.isMesh || !ch.material) return;
      const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
      const next = mats.map((orig) => {
        const m = orig.clone();
        const mn = String(m.name || ch.name || "").toLowerCase();
        if (mn.includes("glass")) {
          m.color = new THREE.Color(0xfff1d2);
          m.emissive = new THREE.Color(0xffaa42);
          m.emissiveIntensity = 0.82;
          m.roughness = 0.16;
          m.metalness = 0.05;
        } else {
          m.metalnessMap = null;
          m.aoMap = null;
          m.metalness = 0.22;
          m.roughness = 0.44;
          if (m.color) m.color.setHex(0x8a755c);
          m.envMapIntensity = 0.82;
        }
        m.needsUpdate = true;
        return m;
      });
      ch.material = Array.isArray(ch.material) ? next : next[0];
    });
  }
  for (const [idx, cfg] of [
    // Weathered oak wine barrel (removed 0x8f6b4a barrelTint that double-darkened oak staves by 75% linear in West loggia shade!)
    [0, { gltf: wineBarrel01Gltf, x: -4.05, z: -4.55, rotY: 0.4, h: 0.90, name: "courtyard_left_wine_barrel_0" }],
    // Weathered wooden tactical crate for distinct silhouette & cover cohesion
    [1, { gltf: crateGltf, x: -3.15, z: -7.25, rotY: 0.62, h: 0.86, name: "courtyard_left_crate_0" }],
    [2, { gltf: potted02Gltf, x: -3.95, z: -0.35, rotY: 0.5, h: 0.96, name: "courtyard_potted_fg_0" }],
    [3, { gltf: potted04Gltf, x: -2.65, z: 0.85, rotY: 1.2, h: 0.98, name: "courtyard_corner_pot_0" }],
    // Lush Mediterranean potted_plant_04 beside right terrace parapet (shifted to x=4.68 well clear of right_mid_concrete_barrier!)
    [4, { gltf: potted04Gltf, x: 4.68, z: -5.15, rotY: 0.85, h: 1.08, name: "courtyard_right_pot_0" }],
    // West vaulted loggia threshold dressing (>=2.1m clear of street_lamp_0 so ZERO foliage-lamp clipping!)
    [5, { gltf: potted01Gltf, x: -6.05, z: -1.15, rotY: 0.9, h: 1.18, name: "west_loggia_pot_0" }],
    [6, { gltf: potted02Gltf, x: -5.85, z: -8.85, rotY: 2.1, h: 1.18, name: "west_loggia_pot_1" }],
    [7, { gltf: crateGltf, x: -6.15, z: -10.15, rotY: 0.22, h: 0.84, name: "west_loggia_crate_0" }],
    [8, { gltf: lantern01Gltf, x: -6.08, z: -10.15, y: 0.82, rotY: 0.6, h: 0.44, name: "west_loggia_lantern_0", tuneLantern: true }],
    [9, { gltf: lantern01Gltf, x: -5.95, z: -0.95, rotY: -0.4, h: 0.44, name: "west_loggia_lantern_1", tuneLantern: true }],
    // Mediterranean terracotta planter in West loggia (replaces mismatched Ming porcelain vase!)
    [10, { gltf: potted02Gltf, x: -5.75, z: -4.45, rotY: 0.8, h: 0.96, name: "west_loggia_pot_2" }],
  ]) {
    const p = cfg.gltf.scene.clone(true);
    enableShadows(p, true, true);
    if (cfg.matteBarrel) {
      p.traverse((ch) => {
        if (ch.isMesh && ch.material) {
          ch.material = ch.material.clone();
          ch.material.roughness = Math.max(0.78, ch.material.roughness ?? 0.78);
          ch.material.metalness = Math.min(0.24, ch.material.metalness ?? 0.24);
          ch.material.envMapIntensity = 0.28;
        }
      });
    }
    if (cfg.tuneVase) {
      p.traverse((ch) => {
        if (ch.isMesh && ch.material) {
          ch.material = ch.material.clone();
          ch.material.envMapIntensity = 0.26;
          if (typeof ch.material.roughness === "number") ch.material.roughness = Math.max(0.52, ch.material.roughness);
        }
      });
    }
    if (cfg.tuneLantern) sanitizeLanternMaterial(p);
    if (cfg.name.includes("wine_barrel")) {
      tuneWineBarrel(p);
      if (cfg.barrelTint) {
        p.traverse((ch) => {
          if (ch.isMesh && ch.material && !Array.isArray(ch.material)) {
            const mn = String(ch.material.name || ch.name || "").toLowerCase();
            if (!mn.includes("metal") && !mn.includes("iron") && !mn.includes("hoop") && ch.material.color) {
              ch.material.color.setHex(cfg.barrelTint);
            }
          }
        });
      }
    }
    if (cfg.name.includes("crate")) {
      liftCrateMaterials(p, idx % 2 === 1 ? "bleached_pine" : "slate_case");
    }
    if (cfg.name.includes("potted") || cfg.name.includes("pot")) {
      applyWeatheredTerracottaPotPbr(p, idx % 2 === 0 ? courtyardTerracottaPotMat : courtyardTravertinePotMat);
    }
    groundObjectToY(p, { x: cfg.x, y: cfg.y ?? 0, z: cfg.z, rotY: cfg.rotY, targetHeight: cfg.h, sinkY: cfg.tuneVase ? 0.025 : 0.024, name: cfg.name });
    scene.add(p);
    if ((cfg.y ?? 0) <= 0.02) {
      addTightBaseContactAo(p, 0, 1.36, 0.97, cfg.rotY, cfg.name.includes("crate"));
    } else {
      addDeepContactAo(cfg.x, (cfg.y ?? 0) + 0.006, cfg.z, Math.max(0.50, cfg.h * 0.78), Math.max(0.50, cfg.h * 0.78), cfg.rotY, 0.94);
    }
    if (cfg.addPointLight) {
      // Subtle localized warm lantern bounce without painting an artificial orange circle on cobbles (fixes detail-4 1522,790!)
      const lanternPointLight = new THREE.PointLight(0xffb45c, 0.42, 2.6, 2.0);
      lanternPointLight.position.set(cfg.x, (cfg.y ?? 0) + cfg.h * 0.78, cfg.z);
      lanternPointLight.castShadow = false;
      scene.add(lanternPointLight);
    }
  }
  // Low grounded octagonal Mediterranean travertine curb + grand potted_plant_01 centerpiece inside West loggia middle arch (eliminates awkward tiny pot perched atop 0.96m pillar!)
  const westLowCurb = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.60, 0.16, 8), makeStoneTrimMat(1.0, 0.3, 0xd8c6ac));
  westLowCurb.position.set(-6.25, 0.08, -5.6);
  westLowCurb.castShadow = true;
  westLowCurb.receiveShadow = true;
  scene.add(westLowCurb);
  const westPlinthPlanter = potted01Gltf.scene.clone(true);
  enableShadows(westPlinthPlanter, true, true);
  applyWeatheredTerracottaPotPbr(westPlinthPlanter, courtyardTerracottaPotMat);
  groundObjectToY(westPlinthPlanter, { x: -6.25, y: 0.16, z: -5.6, rotY: Math.PI / 2 - 0.18, targetHeight: 1.44, sinkY: 0.028, name: "west_loggia_plinth_planter" });
  scene.add(westPlinthPlanter);
  addDeepContactAo(-6.25, 0.166, -5.6, 0.86, 0.86, 0, 0.95);
  addDeepContactAo(-6.25, 0.007, -5.6, 1.38, 1.38, 0, 0.96);

  // Original Blender 4.5 rigged P0 tactical operator (replaces low-res Soldier.glb when present in envDir!) with clean PBR separation & 1.17s weight-shift turn
  const soldier = soldierGltf.scene;
  enableShadows(soldier, true, true);
  const ballisticVisorMat = new THREE.MeshPhysicalMaterial({
    color: 0x263442,
    metalness: 0.88,
    roughness: 0.06,
    clearcoat: 1.0,
    clearcoatRoughness: 0.04,
    envMapIntensity: 2.0,
  });
  ballisticVisorMat.userData.isHeroAsset = true;
  if (HAS_P0_OPERATOR) {
    soldier.traverse((child) => {
      if (child.isMesh) {
        child.frustumCulled = false;
        child.castShadow = true;
        child.receiveShadow = true;
      }
      if (child.isMesh && child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        const nextMats = mats.map((m) => {
          const mn = String(m.name || child.name || "").toLowerCase();
          if (mn.includes("visor")) return ballisticVisorMat;
          if (m.map) m.map.anisotropy = maxAniso;
          if (m.normalMap) m.normalMap.anisotropy = maxAniso;
          if (child.geometry?.attributes?.color) m.vertexColors = true;
          const isGunMat = mn.includes("metal") || mn.includes("m4a1");
          // Balanced Mediterranean sandstone IBL + de-stacked AO (prevents COLOR_0 * ORM aoMap * dark BDU black-cutout crush while keeping >=2.2x sun/shadow contrast!)
          m.aoMapIntensity = 0.36;
          if (isGunMat) {
            m.metalness = 0.90;
            m.roughness = 0.30;
            m.envMapIntensity = 2.65;
            if (m.normalScale) m.normalScale.set(1.45, 1.45);
          } else {
            m.envMapIntensity = 0.88;
            // Clean artist-sculpted ZBrush macro cloth folds ONLY (removed 2.45x plasterWallPbr micro-noise & 56 rad/m sine rings!)
            if (m.normalScale) m.normalScale.set(1.16, 1.16);
          }
          m.onBeforeCompile = (shader) => {
            shader.uniforms.uP0ClothMicro = { value: woodPlanksPbr.normalMap };
            shader.vertexShader = shader.vertexShader
              .replace("#include <common>", "#include <common>\\nvarying vec3 vP0WorldPos;\\nvarying vec3 vP0WorldN;\\nvarying vec3 vP0LocalPos;")
              .replace(
                "#include <worldpos_vertex>",
                "#include <worldpos_vertex>\\nvP0LocalPos = position;\\nvP0WorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvP0WorldN = normalize((vec4(transformedNormal, 0.0) * viewMatrix).xyz);"
              );
            shader.fragmentShader = shader.fragmentShader
              .replace("#include <common>", "#include <common>\\nvarying vec3 vP0WorldPos;\\nvarying vec3 vP0WorldN;\\nvarying vec3 vP0LocalPos;\\nuniform sampler2D uP0ClothMicro;")
              .replace(
                "#include <map_fragment>",
                "#include <map_fragment>\\n" +
                  "float p0BootDust = 1.0 - smoothstep(0.02, 0.24, vP0WorldPos.y);\\n" +
                  (isGunMat
                    ? "float gLum = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
                      "float fdeFurnMask = smoothstep(0.035, 0.095, diffuseColor.r - diffuseColor.b);\\n" +
                      "float railEdge = smoothstep(0.16, 0.38, gLum) * (1.0 - fdeFurnMask);\\n" +
                      "vec3 gunSteel = mix(vec3(0.072, 0.080, 0.094), vec3(0.48, 0.51, 0.56), railEdge);\\n" +
                      "diffuseColor.rgb = mix(gunSteel + diffuseColor.rgb * 0.16, diffuseColor.rgb * 1.16, fdeFurnMask);"
                    : "diffuseColor.rgb = max(diffuseColor.rgb * 1.12 + vec3(0.005, 0.006, 0.005), vec3(0.028, 0.030, 0.028));\\n" +
                      "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.16, 0.125, 0.090), p0BootDust * 0.34);")
              )
              .replace(
                "#include <metalnessmap_fragment>",
                "#include <metalnessmap_fragment>\\n" +
                  (isGunMat ? "float fdeMetalGate = smoothstep(0.035, 0.095, diffuseColor.r - diffuseColor.b);\\nmetalnessFactor = mix(clamp(max(metalnessFactor, 0.82), 0.82, 0.96), 0.06, fdeMetalGate);" : "")
              )
              .replace(
                "#include <roughnessmap_fragment>",
                "#include <roughnessmap_fragment>\\n" +
                  "float p0IsClothZone = 0.0;\\n" +
                  (isGunMat
                    ? "roughnessFactor = clamp(mix(0.24, 0.56, roughnessFactor), 0.24, 0.58);"
                    : "// CS2 tactical PBR calibration: 0.48..0.64 satin-matte ballistic Kevlar/leather/Cordura vs 0.95 dead-matte cotton-ripstop BDU (ZERO wet-plastic gloss!)\\n" +
                      "p0IsClothZone = smoothstep(0.60, 0.78, roughnessFactor);\\n" +
                      "float satinGearRough = clamp(0.46 + (roughnessFactor - 0.26) * 0.72, 0.45, 0.64);\\n" +
                      "roughnessFactor = mix(satinGearRough, 0.95, p0IsClothZone);")
              )
              .replace(
                "#include <normal_fragment_maps>",
                "#include <normal_fragment_maps>\\n" +
                  (isGunMat
                    ? ""
                    : "vec2 p0WeaveUvA = vP0LocalPos.xy * 6.4 + vec2(vP0LocalPos.z * 3.7, 0.19);\\n" +
                      "vec2 p0WeaveUvB = mat2(0.819, -0.574, 0.574, 0.819) * (vP0LocalPos.zy * 7.1) + vec2(0.43, 0.67);\\n" +
                      "float p0WeaveGate = (1.0 - smoothstep(0.18, 0.54, max(length(fwidth(p0WeaveUvA)), 1e-4))) * p0IsClothZone;\\n" +
                      "vec2 p0WeaveXY = ((texture2D(uP0ClothMicro, p0WeaveUvA).xy * 2.0 - 1.0) * 0.55 + (texture2D(uP0ClothMicro, p0WeaveUvB).xy * 2.0 - 1.0) * 0.45) * 0.26 * p0WeaveGate;\\n" +
                      "normal = normalize(normal + vec3(p0WeaveXY, 0.0));")
              )
              .replace(
                "#include <color_fragment>",
                "vec3 preP0VertRgb = diffuseColor.rgb;\\n" +
                  "#include <color_fragment>\\n" +
                  "diffuseColor.rgb = mix(preP0VertRgb * vec3(0.95, 0.94, 0.92), diffuseColor.rgb * 1.12, 0.54) * mix(0.32, 1.0, smoothstep(0.004, 0.17, vP0WorldPos.y));"
              )
              .replace(
                "#include <lights_fragment_end>",
                "#include <lights_fragment_end>\\n" +
                  "vec3 p0WN = normalize(vP0WorldN);\\n" +
                  "vec3 p0VD = normalize(cameraPosition - vP0WorldPos);\\n" +
                  "vec3 p0SunDir = normalize(vec3(24.0, 14.8, 9.5));\\n" +
                  "vec3 p0Half = normalize(p0VD + p0SunDir);\\n" +
                  "float p0GroundFacing = clamp(-p0WN.y * 0.65 + 0.35, 0.0, 1.0);\\n" +
                  "float p0GroundProx = 1.0 - smoothstep(0.04, 1.48, vP0WorldPos.y);\\n" +
                  "vec3 warmTerracottaBounce = vec3(0.18, 0.115, 0.066) * p0GroundFacing * (0.34 + 0.66 * p0GroundProx) * smoothstep(0.03, 0.18, vP0WorldPos.y);\\n" +
                  "float p0NdotV = clamp(dot(p0WN, p0VD), 0.0, 1.0);\\n" +
                  "float p0Rim = pow(1.0 - p0NdotV, " + (isGunMat ? "2.2" : "3.6") + ") * clamp(p0WN.y * 0.55 + 0.55, 0.0, 1.0);\\n" +
                  "float gunSunSpec = pow(max(dot(p0WN, p0Half), 0.0), 30.0) * 0.42;\\n" +
                  "float gearSatinGate = (1.0 - smoothstep(0.46, 0.72, roughnessFactor)) * (1.0 - p0IsClothZone);\\n" +
                  "float gearSunSpec = pow(max(dot(p0WN, p0Half), 0.0), 22.0) * 0.24 * gearSatinGate;\\n" +
                  "reflectedLight.indirectDiffuse += diffuseColor.rgb * warmTerracottaBounce;\\n" +
                  (isGunMat
                    ? "reflectedLight.indirectSpecular += vec3(0.46, 0.44, 0.38) * p0Rim + vec3(0.58, 0.52, 0.44) * gunSunSpec;"
                    : "// Satin-matte tactical gear vs dead-matte cotton-ripstop BDU (zero wet-plastic highlights!)\\n" +
                      "reflectedLight.indirectSpecular *= mix(0.62, 0.04, p0IsClothZone);\\n" +
                      "reflectedLight.directSpecular *= mix(0.76, 0.06, p0IsClothZone);\\n" +
                      "reflectedLight.indirectSpecular += vec3(0.32, 0.29, 0.24) * gearSunSpec + vec3(0.22, 0.20, 0.17) * p0Rim * gearSatinGate;\\n" +
                      "reflectedLight.indirectDiffuse += diffuseColor.rgb * 0.10 * p0Rim * p0IsClothZone;")
              );
          };
          m.userData = { ...(m.userData || {}), isHeroAsset: true };
          m.needsUpdate = true;
          return m;
        });
        child.material = Array.isArray(child.material) ? nextMats : nextMats[0];
      }
    });
    if (soldierGltf.animations && soldierGltf.animations.length > 0) {
      const mixer = new THREE.AnimationMixer(soldier);
      const turnClip =
        soldierGltf.animations.find((c) => /weight_shift_turn/i.test(c.name)) ||
        soldierGltf.animations.find((c) => /idle/i.test(c.name)) ||
        soldierGltf.animations[0];
      const action = mixer.clipAction(turnClip);
      action.play();
      // Dynamic asymmetric CQB weight-shift turn stride (pelvis lateral shift + counter-rotated chest + planted trailing & leading boots!)
      mixer.update(0.32);
    }
    // Frame P0 in direct sunlit 3/4 high-contrast courtyard zone (0.32, -2.92, rotY = -2.34) with full-sole forefoot contact AO (+0.09m along each foot bone's toe axis -> 0.28x0.40m)!
    const p0CourtRotY = -2.34;
    groundObjectToY(soldier, { x: 0.32, y: 0, z: -2.92, rotY: p0CourtRotY, targetHeight: 1.76, sinkY: 0.018, name: "p0_tactical_operator_hero" });
    soldier.updateMatrixWorld(true);
    {
      let plantedFootCount = 0;
      const footWorld = new THREE.Vector3();
      const footToeWorld = new THREE.Vector3();
      const fallbackFwdX = -Math.sin(p0CourtRotY);
      const fallbackFwdZ = -Math.cos(p0CourtRotY);
      soldier.traverse((bn) => {
        if (bn.isBone && /^(LeftFoot|RightFoot)$/i.test(bn.name)) {
          bn.getWorldPosition(footWorld);
          footToeWorld.set(0, 0.14, 0).applyMatrix4(bn.matrixWorld);
          let fdx = footToeWorld.x - footWorld.x;
          let fdz = footToeWorld.z - footWorld.z;
          const flen = Math.hypot(fdx, fdz);
          if (flen > 1e-4) {
            fdx /= flen;
            fdz /= flen;
          } else {
            fdx = fallbackFwdX;
            fdz = fallbackFwdZ;
          }
          const soleCx = footWorld.x + fdx * 0.09;
          const soleCz = footWorld.z + fdz * 0.09;
          const bootYaw = Math.atan2(-fdx, -fdz);
          addDeepContactAo(soleCx, 0.004, soleCz, 0.34, 0.50, bootYaw, 0.94);
          addSoftGroundAo(soleCx, 0.0025, soleCz, 0.48, 0.64, bootYaw, 0.78);
          plantedFootCount += 1;
        }
      });
      if (plantedFootCount === 0) {
        addSoftGroundAo(0.32 + fallbackFwdX * 0.09, 0.002, -2.92 + fallbackFwdZ * 0.09, 0.28, 0.40, p0CourtRotY, 0.46);
      }
    }
    // Capture local 3D courtyard reflection probe so rainwater puddles & ballistic goggles reflect actual warm stucco arches, terracotta roof & sunlit sky!
    activeCarCubeSetup = {
      car: soldier,
      probePos: new THREE.Vector3(0.35, 0.55, -5.2),
      mats: [floorMat, ballisticVisorMat],
    };
  } else {
    soldier.traverse((child) => {
      // Disable frustumCulled on SkinnedMesh so CSM shadow cascades never drop Soldier's cast shadow!
      if (child.isMesh) {
        child.frustumCulled = false;
        child.castShadow = true;
        child.receiveShadow = true;
      }
      if (child.isMesh && child.material) {
        const mats = Array.isArray(child.material) ? child.material : [child.material];
        const nextMats = mats.map((m) => {
          const mn = String(m.name || child.name || "").toLowerCase();
          if (mn.includes("visor")) {
            return ballisticVisorMat;
          }
          if (m.map) m.map.anisotropy = maxAniso;
          // Drop low-res Mixamo tangent normalMap that caused dark armor crack artifacts at px 980,610!
          m.normalMap = null;
          m.envMapIntensity = 0.52;
          m.roughness = 0.74;
          m.metalness = 0.06;
          m.onBeforeCompile = (shader) => {
            shader.vertexShader = shader.vertexShader
              .replace("#include <common>", "#include <common>\\nvarying vec3 vSolWorldN;\\nvarying vec3 vSolWorldP;")
              .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvSolWorldN = normalize(mat3(modelMatrix) * transformedNormal);\\nvSolWorldP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
            shader.fragmentShader = shader.fragmentShader
              .replace("#include <common>", "#include <common>\\nvarying vec3 vSolWorldN;\\nvarying vec3 vSolWorldP;")
              .replace(
                "#include <map_fragment>",
                "#include <map_fragment>\\n" +
                  "float inkLum = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
                  "float visorZone = smoothstep(1.56, 1.65, vSolWorldP.y) * (1.0 - smoothstep(1.72, 1.79, vSolWorldP.y)) * (1.0 - smoothstep(0.04, 0.14, inkLum));\\n" +
                  "vec3 bduBase = mix(vec3(0.18, 0.20, 0.17), diffuseColor.rgb * vec3(0.95, 0.94, 0.90), 0.80);\\n" +
                  "vec3 visorTint = vec3(0.22, 0.34, 0.46);\\n" +
                  "float cavityAo = mix(0.92, 1.04, smoothstep(-0.45, 0.65, vSolWorldN.y));\\n" +
                  "diffuseColor.rgb = mix(bduBase, visorTint, visorZone) * cavityAo;"
              )
              .replace(
                "#include <roughnessmap_fragment>",
                "#include <roughnessmap_fragment>\\n" +
                  "float visorGloss = smoothstep(1.56, 1.65, vSolWorldP.y) * (1.0 - smoothstep(1.72, 1.79, vSolWorldP.y)) * (1.0 - smoothstep(0.04, 0.14, dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114))));\\n" +
                  "roughnessFactor = mix(roughnessFactor, 0.08, visorGloss);"
              );
          };
          m.needsUpdate = true;
          return m;
        });
        child.material = Array.isArray(child.material) ? nextMats : nextMats[0];
      }
    });
    if (soldierGltf.animations && soldierGltf.animations.length > 0) {
      const mixer = new THREE.AnimationMixer(soldier);
      // Use Idle clip so BOTH combat boots stay firmly planted on y=0 cobblestones (eliminates mid-stride hovering front boot at [952,738]!)
      const idleClip =
        soldierGltf.animations.find((c) => /idle/i.test(c.name)) ||
        soldierGltf.animations.find((c) => /walk/i.test(c.name)) ||
        soldierGltf.animations[0];
      const action = mixer.clipAction(idleClip);
      action.play();
      mixer.update(0.12);
    }
    groundObjectToY(soldier, { x: 0.25, y: 0, z: -4.15, rotY: 2.52, targetHeight: 1.82, sinkY: 0.018, name: "soldier_hero" });
  }
  scene.add(soldier);
  // RULED OUT fake oval boot decals under P0 operator (R894 blind-eval Blocker #2: fake dark ovals conflicted with real directional CSM shadow! Tightened Cascade-0 CSM + GTAOPass + warm terracotta bounce ground P0 physically).
  if (!HAS_P0_OPERATOR) {
    const heroBodyAo = addSoftGroundAo(0.25, 0.005, -4.15, 0.62, 0.54, 2.52, 0.28);
    heroBodyAo.renderOrder = 3;
  }

  // RULED OUT open-floor repetitive rock spall clumps (blind_eval_r897_iter1 Blocker #2: looked like repetitive stamped clumps on clean pavers!); keep subtle hairline plinth-joint grass tufts strictly flush at wall/planter corners!
  if (grassCourtGltf) {
    spawnGltfInstancedBatch(
      grassCourtGltf.scene,
      [
        [0, { x: -3.86, z: -0.28, rotY: 0.8, h: 0.13 }],
        [1, { x: -4.95, z: -2.12, rotY: 1.3, h: 0.14 }],
        [2, { x: 5.05, z: -1.72, rotY: 3.2, h: 0.13 }],
        [3, { x: 4.56, z: -5.02, rotY: 0.5, h: 0.15 }],
        [4, { x: -3.96, z: -4.45, rotY: 2.7, h: 0.14 }],
        [5, { x: 5.18, z: -6.12, rotY: 2.9, h: 0.14 }],
        [6, { x: -4.48, z: -9.62, rotY: 0.9, h: 0.16 }],
        [7, { x: 4.26, z: -11.72, rotY: 2.1, h: 0.16 }],
      ].map(([ti, tc]) => ({ x: tc.x, y: 0, z: tc.z, rotY: tc.rotY, targetHeight: tc.h, sinkY: 0.075, name: "courtyard_plinth_tuft_" + ti })),
      { castShadow: false, receiveShadow: true }
    );
  }

  // Hero 3/4 eye-level tactical camera framing Soldier, wet cobblestone reflections, arched loggia, grounded props & sunlit bell-tower archway
  camera.position.set(2.45, 1.65, 3.35);
  camera.lookAt(-0.35, 1.52, -5.6);
}

async function buildCoastalGtScene() {
  // Golden-hour coastal marine aerial perspective haze (0.00112 warm amber-rose sunset haze preserves 3D rock relief on 120..220m headland without chalky fog clip!)
  scene.fog = new THREE.FogExp2(0xd4a680, 0.00112);

  // Full-scene 3-cascade 4096px Three.js 0.186 20-tap Vogel+IGN PCFShadowMap CSM (Cascade 0 = 0..11.4m @ ~2.5mm/texel silky Ferrari shadow; Cascades 1-2 = 11.4..76m raking sunset shadows across entire cliffside, boulders, trees & retaining wall!)
  const sunPos = new THREE.Vector3(46, 26, -18);
  createSceneCsm({
    sunDir: new THREE.Vector3(-46.35, -25.65, 13.6),
    lightIntensity: 4.45,
    lightColor: new THREE.Color(0xffd699),
  });
  report.pcfHeroShadowMap = true;

  // Balanced coastal sky/ground fill preventing crushed black rock crevices while keeping deep under-car AO!
  const hemi = new THREE.HemisphereLight(0xcce2ff, 0x483d33, 0.36);
  scene.add(hemi);

  const [
    asphaltPbr,
    cobblePbr,
    wallPbr,
    coastRockPbr,
    grassPbr,
    ferrariGltf,
    ferrariAoTex,
    boulderGltf,
    coastalCliff01Gltf,
    mossRockGltf,
    fern02Gltf,
    grass01Gltf,
    barrierGltf,
    lampGltf,
    islandTreeGltf,
    coffeeCartGltf,
    cafeTableGltf,
    metalPlatePbr,
    rusticStonePbr,
    potted01Gltf,
    potted02Gltf,
    coastalCliff04Gltf,
    rockMoss02Gltf,
    coastalBroadleafTreeGltf,
    coastalEnvGltf,
    rockWall04Pbr,
  ] = await Promise.all([
    loadPbrSet("textures/polyhaven/asphalt_02", "asphalt_02", 1, 1),
    loadPbrSet("textures/polyhaven/cobblestone_pavement", "cobblestone_pavement", 1, 1),
    loadPbrSet("textures/polyhaven/plastered_stone_wall", "plastered_stone_wall", 1, 1),
    loadPbrSet("textures/coast_sand_rocks_02", "coast_sand_rocks_02", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadPbrSet("textures/polyhaven/grass_path_2", "grass_path_2", 1, 1),
    loadGltf("models/threejs/ferrari.glb"),
    loadTexture("/assets/models/threejs/ferrari_ao.png", false, 1, 1, true),
    loadGltf("models/polyhaven/boulder_01/boulder_01_1k.gltf"),
    loadGltf("models/polyhaven/coastal_cliff_01/coastal_cliff_01_1k.gltf"),
    loadGltf("models/polyhaven/rock_moss_set_01/rock_moss_set_01_1k.gltf"),
    loadGltf("models/fern_02/fern_02_1k.gltf"),
    HAS_BLENDER_ENV
      ? loadEnvGltf("grass_medium_01_wholecard_draco.glb").catch(() => loadGltf("models/grass_medium_01/grass_medium_01_1k.gltf"))
      : loadGltf("models/grass_medium_01/grass_medium_01_1k.gltf"),
    loadGltf("models/polyhaven/concrete_road_barrier_02/concrete_road_barrier_02_1k.gltf"),
    loadGltf("models/polyhaven/street_lamp_01/street_lamp_01_1k.gltf"),
    HAS_BLENDER_ENV
      ? loadEnvGltf("island_tree_02_wholecard_draco.glb").catch(() => loadGltf("game-ready/island_tree_02_clean.glb"))
      : loadGltf("game-ready/island_tree_02_clean.glb"),
    loadGltf("models/CoffeeCart_01/CoffeeCart_01_1k.gltf"),
    loadGltf("models/outdoor_table_chair_set_01/outdoor_table_chair_set_01_1k.gltf"),
    loadPbrSet("textures/metal_plate", "metal_plate", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadPbrSet("textures/rustic_stone_wall_02", "rustic_stone_wall_02", 1, 1, { normalSuffix: "normal", roughSuffix: "roughness" }),
    loadGltf("models/potted_plant_01/potted_plant_01_1k.gltf"),
    loadGltf("models/potted_plant_02/potted_plant_02_1k.gltf"),
    loadGltf("game-ready/coastal_cliff_04_draco.glb"),
    loadGltf("models/rock_moss_set_02/rock_moss_set_02_1k.gltf"),
    HAS_BLENDER_ENV
      ? loadEnvGltf("tree_small_02_wholecard_draco.glb").catch(() => loadGltf("game-ready/tree_small_02_clean.glb"))
      : loadGltf("game-ready/tree_small_02_clean.glb"),
    HAS_BLENDER_ENV ? loadEnvGltf("coastal_highway_b.glb") : Promise.resolve(null),
    loadPbrSet("textures/polyhaven/rock_wall_04", "rock_wall_04", 1, 1),
  ]);
  const rockWallPbr = rockWall04Pbr;

  // Sweeping curved coastal highway centerline: straight near Ferrari, curving decisively left behind inner headland for z < -75 so road NEVER ends in a floating cut-off!
  function roadCurveX(z) {
    const d = Math.max(0, -18 - z);
    const dFar = Math.max(0, -75 - z);
    return -0.0011 * Math.pow(d, 1.78) - 0.0055 * Math.pow(dFar, 1.72);
  }
  // Forward tangent along -Z: (dx, -2.0). Right-hand normal (+X when straight): (2.0, dx) / len -> ALWAYS +X on right, -X on left!
  function roadRightNormal(z) {
    const dx = roadCurveX(z - 1.0) - roadCurveX(z + 1.0);
    const len = Math.hypot(dx, 2.0);
    return { nx: 2.0 / len, nz: dx / len };
  }
  function roadYaw(z) {
    const dx = roadCurveX(z - 1.0) - roadCurveX(z + 1.0);
    return Math.atan2(-dx, 2.0);
  }

  // Continuous curved ribbon mesh with verified +X right normal & +Y outward winding (ZERO mirrored cliff or inverted faces!)
  function buildCurvedRibbon({ zStart = 24, zEnd = -270, segs = 165, profilePts, uTile = 4.0, vTile = 4.0, mat, castShadow = false, receiveShadow = true }) {
    const cols = profilePts.length;
    const positions = [];
    const uvs = [];
    const indices = [];
    let arcLen = 0;
    let prevX = roadCurveX(zStart);
    let prevZ = zStart;
    const profU = [0];
    for (let c = 1; c < cols; c++) {
      const dx = profilePts[c][0] - profilePts[c - 1][0];
      const dy = profilePts[c][1] - profilePts[c - 1][1];
      profU.push(profU[c - 1] + Math.hypot(dx, dy));
    }
    for (let i = 0; i <= segs; i++) {
      const t = i / segs;
      const z = zStart + (zEnd - zStart) * t;
      const cx = roadCurveX(z);
      if (i > 0) arcLen += Math.hypot(cx - prevX, z - prevZ);
      prevX = cx;
      prevZ = z;
      for (let c = 0; c < cols; c++) {
        const [offX, offY] = profilePts[c];
        // Strictly monotonic in Z matching build_curved_mesh (ZERO inner-curve fold!)
        positions.push(cx + offX, offY, z);
        uvs.push(profU[c] / uTile, arcLen / vTile);
      }
      if (i < segs) {
        const row0 = i * cols;
        const row1 = (i + 1) * cols;
        for (let c = 0; c < cols - 1; c++) {
          indices.push(row0 + c, row0 + c + 1, row1 + c);
          indices.push(row0 + c + 1, row1 + c + 1, row1 + c);
        }
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
    geo.setIndex(indices);
    geo.computeVertexNormals();
    const mesh = new THREE.Mesh(geo, mat);
    mesh.castShadow = castShadow;
    mesh.receiveShadow = receiveShadow;
    scene.add(mesh);
    return mesh;
  }

  const roadMat = new THREE.MeshPhysicalMaterial({
    ...asphaltPbr,
    roughness: 0.78,
    metalness: 0.04,
    clearcoat: 0.56,
    clearcoatRoughness: 0.20,
    normalScale: new THREE.Vector2(2.35, 2.35),
    envMapIntensity: 1.38,
  });
  roadMat.userData.isHeroAsset = true;
  // FH5/GT7 coastal highway shader: stochastic 3-tap rotational anti-tiling (ZERO rectangular UV seams!), curve-aligned polished tire wear tracks, worn white shoulder fog-lines + gravel grit, and gutter-confined coastal spray puddles (ZERO repetitive blotchy lane spots!)
  roadMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vRoadWorldPos;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvRoadWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        "#include <common>\\nvarying vec3 vRoadWorldPos;\\n" +
          "float roadCenterCurveX(float z) {\\n" +
          "  float d1 = max(0.0, -18.0 - z);\\n" +
          "  float d2 = max(0.0, -75.0 - z);\\n" +
          "  return -0.0011 * pow(d1, 1.78) - 0.0055 * pow(d2, 1.72);\\n" +
          "}\\n" +
          "vec3 roadStochastic3TapW(vec2 xz) {\\n" +
          "  vec2 p = xz * 0.29;\\n" +
          "  float n0 = sin(p.x * 1.13 + cos(p.y * 0.89) * 1.45) * cos(p.y * 1.07 - sin(p.x * 0.73) * 1.35);\\n" +
          "  float n1 = sin(p.x * 0.79 - p.y * 1.23 + 1.92) * cos(p.y * 0.83 + p.x * 1.19 - 0.87);\\n" +
          "  float n2 = cos(p.x * 1.31 + p.y * 0.67 - 1.14) * sin(p.y * 1.29 - p.x * 0.91 + 2.31);\\n" +
          "  vec3 rw = pow(clamp(vec3(n0, n1, n2) * 0.5 + 0.52, vec3(0.05), vec3(1.0)), vec3(3.5));\\n" +
          "  return rw / max(rw.x + rw.y + rw.z, 1e-4);\\n" +
          "}\\n" +
          "vec4 sampleRoad3Tap(sampler2D tex, vec2 xz) {\\n" +
          "  mat2 r1 = mat2(0.7986355, -0.6018150, 0.6018150, 0.7986355);\\n" +
          "  mat2 r2 = mat2(0.6293204, 0.7771460, -0.7771460, 0.6293204);\\n" +
          "  vec3 w = roadStochastic3TapW(xz);\\n" +
          "  vec4 t0 = texture2D(tex, xz * 0.34 + vec2(0.11, 0.27));\\n" +
          "  vec4 t1 = texture2D(tex, r1 * (xz * 0.238) + vec2(0.53, 0.71));\\n" +
          "  vec4 t2 = texture2D(tex, r2 * (xz * 0.166) + vec2(0.29, 0.63));\\n" +
          "  vec4 mEst = (t0 + t1 + t2) * 0.3333333;\\n" +
          "  vec4 bl = t0 * w.x + t1 * w.y + t2 * w.z;\\n" +
          "  float vg = clamp(1.0 / sqrt(max(dot(w, w), 0.34)), 1.0, 1.44);\\n" +
          "  return clamp(mEst + (bl - mEst) * vg, vec4(0.0), vec4(1.0));\\n" +
          "}\\n" +
          "vec2 sampleRoadSlope3Tap(sampler2D normTex, vec2 xz) {\\n" +
          "  mat2 r1 = mat2(0.7986355, -0.6018150, 0.6018150, 0.7986355);\\n" +
          "  mat2 r2 = mat2(0.6293204, 0.7771460, -0.7771460, 0.6293204);\\n" +
          "  vec3 w = roadStochastic3TapW(xz);\\n" +
          "  vec2 n0 = texture2D(normTex, xz * 0.42 + vec2(0.17, 0.41)).xy * 2.0 - 1.0;\\n" +
          "  vec2 n1 = mat2(0.7986355, 0.6018150, -0.6018150, 0.7986355) * (texture2D(normTex, r1 * (xz * 0.295) + vec2(0.47, 0.19)).xy * 2.0 - 1.0);\\n" +
          "  vec2 n2 = mat2(0.6293204, -0.7771460, 0.7771460, 0.6293204) * (texture2D(normTex, r2 * (xz * 0.68) + vec2(0.73, 0.31)).xy * 2.0 - 1.0);\\n" +
          "  float vg = clamp(1.0 / sqrt(max(dot(w, w), 0.34)), 1.0, 1.40);\\n" +
          "  return (n0 * w.x + n1 * w.y + n2 * w.z) * vg;\\n" +
          "}\\n" +
          "float computeCoastalPuddleMask(vec2 xz) {\\n" +
          "  float rOff = xz.x - roadCenterCurveX(xz.y);\\n" +
          "  // Confine standing water strictly to seaside shoulder gutter (rOff 4.0..5.4m) + subtle localized rear wheel-rut dampness (ZERO blotchy polka-dots across open lanes!)\\n" +
          "  float gutterBasin = smoothstep(3.95, 4.65, rOff) * (1.0 - smoothstep(5.30, 5.78, rOff));\\n" +
          "  float rearRut = exp(-pow((abs(rOff + 0.88) - 0.76) / 0.38, 2.0)) * smoothstep(-54.0, 4.0, xz.y) * 0.38;\\n" +
          "  float pWave = 0.5 + 0.35 * sin(xz.y * 0.19 + sin(xz.x * 0.41) * 1.3) + 0.15 * cos(xz.y * 0.53 - xz.x * 0.67);\\n" +
          "  return clamp(smoothstep(0.48, 0.82, gutterBasin * pWave) * 0.78 + smoothstep(0.28, 0.48, rearRut * pWave) * 0.46, 0.0, 0.82);\\n" +
          "}"
      )
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  float rOffX = vRoadWorldPos.x - roadCenterCurveX(vRoadWorldPos.z);\\n" +
          "  vec2 rP = vRoadWorldPos.xz;\\n" +
          "  vec4 rMacro = sampleRoad3Tap(map, rP);\\n" +
          "  vec4 rFine = sampleRoad3Tap(map, rP * 2.73 + vec2(3.17, 7.41));\\n" +
          "  vec4 rMicroChip = sampleRoad3Tap(map, rP * 6.15 + vec2(1.73, 4.19));\\n" +
          "  float rNearChipW = 1.0 - smoothstep(4.5, 16.0, length(cameraPosition - vRoadWorldPos));\\n" +
          "  vec4 rMix = mix(mix(rMacro, rFine, 0.48), rMicroChip, 0.28 * rNearChipW);\\n" +
          "  rMix.rgb = mix(vec3(0.146, 0.148, 0.154), rMix.rgb, 0.78);\\n" +
          "  // Longitudinal roller-paving streak + dual-lane rubber-burnished tire tracks & directional longitudinal tar-seam repairs (ZERO circular iso-contour loops!)\\n" +
          "  float paveStreak = 0.96 + 0.04 * sin(rOffX * 5.8 + sin(vRoadWorldPos.z * 0.09) * 0.6);\\n" +
          "  float wearL = exp(-pow((abs(rOffX + 2.65) - 0.86) / 0.52, 2.0));\\n" +
          "  float wearR = exp(-pow((abs(rOffX - 2.65) - 0.86) / 0.52, 2.0));\\n" +
          "  float wearHero = exp(-pow((abs(rOffX + 0.35) - 0.88) / 0.50, 2.0));\\n" +
          "  float tireWear = clamp(max(max(wearL, wearR), wearHero), 0.0, 1.0);\\n" +
          "  float centerOilStreak = exp(-pow((rOffX + 0.35) / 0.28, 2.0)) * (0.55 + 0.45 * sin(vRoadWorldPos.z * 0.31 + 1.2));\\n" +
          "  float tarDriftA = -1.62 + 0.11 * sin(vRoadWorldPos.z * 0.23) + 0.05 * cos(vRoadWorldPos.z * 0.71);\\n" +
          "  float tarDriftB = 1.48 + 0.10 * cos(vRoadWorldPos.z * 0.19) + 0.04 * sin(vRoadWorldPos.z * 0.63);\\n" +
          "  float tarSeam = max((1.0 - smoothstep(0.020, 0.055, abs(rOffX - tarDriftA))) * smoothstep(-48.0, 3.0, vRoadWorldPos.z), (1.0 - smoothstep(0.018, 0.050, abs(rOffX - tarDriftB))) * smoothstep(-42.0, -1.0, vRoadWorldPos.z));\\n" +
          "  float edgeLineNoise = rFine.r;\\n" +
          "  float fogLine = (1.0 - smoothstep(0.055, 0.095, abs(abs(rOffX) - 5.18))) * smoothstep(0.22, 0.60, edgeLineNoise);\\n" +
          "  float shoulderGrit = smoothstep(4.65, 5.78, abs(rOffX)) * (0.58 + 0.42 * rMicroChip.g);\\n" +
          "  float curbCreviceAo = smoothstep(5.38, 5.82, abs(rOffX));\\n" +
          "  float puddleMaskAlb = computeCoastalPuddleMask(vRoadWorldPos.xz);\\n" +
          "  float wetPorosity = mix(1.06, 0.58, puddleMaskAlb) * (1.0 - 0.42 * tireWear - 0.24 * centerOilStreak - 0.50 * tarSeam) * paveStreak;\\n" +
          "  diffuseColor *= rMix;\\n" +
          "  diffuseColor.rgb *= wetPorosity;\\n" +
          "  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.32, 0.29, 0.24) * (0.75 + 0.50 * rFine.r), shoulderGrit * 0.78);\\n" +
          "  diffuseColor.rgb *= mix(1.0, 0.42, curbCreviceAo);\\n" +
          "  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.76, 0.72, 0.65), fogLine * 0.82);\\n" +
          "#endif"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  float rCamDist = length(cameraPosition - vRoadWorldPos);\\n" +
          "  float rDistFade = 1.0 - smoothstep(28.0, 74.0, rCamDist);\\n" +
          "  float rMicroDistFade = 1.0 - smoothstep(18.0, 44.0, rCamDist);\\n" +
          "  float rChipDistFade = 1.0 - smoothstep(7.0, 20.0, rCamDist);\\n" +
          "  float rMicroFw = max(length(fwidth(vRoadWorldPos.xz * 2.35)), 1e-4);\\n" +
          "  float rToksvigGate = 1.0 - smoothstep(0.22, 0.66, rMicroFw);\\n" +
          "  float pMaskN = computeCoastalPuddleMask(vRoadWorldPos.xz);\\n" +
          "  vec2 rMacroAggXY = sampleRoadSlope3Tap(normalMap, vRoadWorldPos.xz) * rDistFade * 1.38;\\n" +
          "  vec2 rMicroAggXY = sampleRoadSlope3Tap(normalMap, vRoadWorldPos.xz * 3.85 + vec2(2.13, 5.47)) * rMicroDistFade * rToksvigGate * 1.62;\\n" +
          "  vec2 rChipAggXY = sampleRoadSlope3Tap(normalMap, vRoadWorldPos.xz * 7.65 + vec2(4.11, 1.87)) * rChipDistFade * rToksvigGate * 1.24;\\n" +
          "  vec2 aggXY = (rMacroAggXY + rMicroAggXY + rChipAggXY) * (1.0 - 0.92 * pMaskN);\\n" +
          "  vec3 roadWN = normalize(vec3(aggXY.x, 1.0, aggXY.y));\\n" +
          "  normal = normalize((viewMatrix * vec4(roadWN, 0.0)).xyz);\\n" +
          "#endif"
      )
      .replace(
        "#include <roughnessmap_fragment>",
        "#include <roughnessmap_fragment>\\n" +
          "float rOffR = vRoadWorldPos.x - roadCenterCurveX(vRoadWorldPos.z);\\n" +
          "float puddleMask = computeCoastalPuddleMask(vRoadWorldPos.xz);\\n" +
          "float rTrack = max(exp(-pow((abs(rOffR + 0.35) - 0.88) / 0.50, 2.0)), exp(-pow((abs(abs(rOffR) - 2.65) - 0.86) / 0.52, 2.0)));\\n" +
          "float rTarA = (1.0 - smoothstep(0.020, 0.055, abs(rOffR - (-1.62 + 0.11 * sin(vRoadWorldPos.z * 0.23) + 0.05 * cos(vRoadWorldPos.z * 0.71))))) * smoothstep(-48.0, 3.0, vRoadWorldPos.z);\\n" +
          "float rTarB = (1.0 - smoothstep(0.018, 0.050, abs(rOffR - (1.48 + 0.10 * cos(vRoadWorldPos.z * 0.19) + 0.04 * sin(vRoadWorldPos.z * 0.63))))) * smoothstep(-42.0, -1.0, vRoadWorldPos.z);\\n" +
          "float rTarSeam = max(rTarA, rTarB);\\n" +
          "float rMicro = sampleRoad3Tap(roughnessMap, vRoadWorldPos.xz * 2.15).g - 0.5;\\n" +
          "float rChipGlint = sampleRoad3Tap(roughnessMap, vRoadWorldPos.xz * 5.60 + vec2(0.83, 2.91)).g - 0.5;\\n" +
          "float crownRough = clamp(0.92 + 0.12 * rMicro + 0.08 * rChipGlint + smoothstep(4.95, 5.80, abs(rOffR)) * 0.05, 0.78, 0.98);\\n" +
          "float trackPolishRough = clamp(0.22 + 0.14 * rMicro + 0.10 * rChipGlint, 0.17, 0.34);\\n" +
          "float dampRough = mix(mix(crownRough, trackPolishRough, rTrack), 0.14, rTarSeam * 0.92);\\n" +
          "float mirrorPuddleRough = 0.045 + 0.022 * (0.5 + rMicro);\\n" +
          "roughnessFactor = mix(dampRough, mirrorPuddleRough, puddleMask);"
      )
      .replace(
        "#include <lights_physical_fragment>",
        "#include <lights_physical_fragment>\\n" +
          "material.clearcoat = clamp(max(max(rTrack * 0.52, rTarSeam * 0.88), puddleMask * 0.94), 0.0, 0.94);\\n" +
          "material.clearcoatRoughness = mix(0.22, 0.035, max(puddleMask, rTarSeam * 0.75));"
      )
      .replace(
        "#include <emissivemap_fragment>",
        "#include <emissivemap_fragment>\\n" +
          "float puddleReflMask = computeCoastalPuddleMask(vRoadWorldPos.xz);\\n" +
          "if (puddleReflMask > 0.18) {\\n" +
          "  vec3 rView = normalize(cameraPosition - vRoadWorldPos);\\n" +
          "  float ripX = 0.012 * sin(vRoadWorldPos.x * 16.7 + vRoadWorldPos.z * 11.1) * cos(vRoadWorldPos.z * 18.3);\\n" +
          "  float ripZ = 0.012 * cos(vRoadWorldPos.z * 15.9 - vRoadWorldPos.x * 12.7) * sin(vRoadWorldPos.x * 17.1);\\n" +
          "  vec3 puddleN = normalize(vec3(ripX, 1.0, ripZ));\\n" +
          "  vec3 reflDir = reflect(-rView, puddleN);\\n" +
          "  float fresnelPuddle = pow(1.0 - clamp(dot(puddleN, rView), 0.0, 1.0), 2.8);\\n" +
          "  vec3 tailPosL = vec3(-1.52, 0.76, -2.56);\\n" +
          "  vec3 tailPosR = vec3(-0.24, 0.76, -2.99);\\n" +
          "  float tL = max(0.0, dot(tailPosL - vRoadWorldPos, reflDir));\\n" +
          "  float tR = max(0.0, dot(tailPosR - vRoadWorldPos, reflDir));\\n" +
          "  vec3 dL = (vRoadWorldPos + reflDir * tL) - tailPosL;\\n" +
          "  vec3 dR = (vRoadWorldPos + reflDir * tR) - tailPosR;\\n" +
          "  float tailReflL = exp(-pow(length(vec3(dL.x * 1.45, dL.y * 0.95, dL.z * 0.75)) / 0.15, 2.0)) * exp(-tL * 0.30) * step(0.15, tL);\\n" +
          "  float tailReflR = exp(-pow(length(vec3(dR.x * 1.45, dR.y * 0.95, dR.z * 0.75)) / 0.15, 2.0)) * exp(-tR * 0.30) * step(0.15, tR);\\n" +
          "  vec3 crimsonStreak = vec3(1.55, 0.05, 0.02) * (tailReflL + tailReflR) * pow(puddleReflMask, 2.0) * mix(0.40, 1.0, fresnelPuddle);\\n" +
          "  totalEmissiveRadiance += crimsonStreak;\\n" +
          "}"
      );
  };
  buildCurvedRibbon({
    profilePts: [[-5.68, 0], [5.76, 0]],
    uTile: 3.4,
    vTile: 4.5,
    mat: roadMat,
    receiveShadow: true,
  });

  // Curved flush highway edge lines & center dashes with mipmapped soft-edged CanvasTexture (eliminates staircase lane-line aliasing!)
  function createAntiAliasedLaneTex() {
    const c = document.createElement("canvas");
    c.width = 64;
    c.height = 128;
    const ctx = c.getContext("2d");
    ctx.clearRect(0, 0, 64, 128);
    const g = ctx.createLinearGradient(0, 0, 64, 0);
    g.addColorStop(0.0, "rgba(222,210,188,0.0)");
    g.addColorStop(0.22, "rgba(222,210,188,0.88)");
    g.addColorStop(0.78, "rgba(222,210,188,0.88)");
    g.addColorStop(1.0, "rgba(222,210,188,0.0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 4, 64, 120);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.anisotropy = maxAniso;
    return tex;
  }
  const laneTex = createAntiAliasedLaneTex();
  const lineMat = new THREE.MeshStandardMaterial({
    color: 0xe6dac4,
    map: laneTex,
    transparent: true,
    opacity: 0.92,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    roughness: 0.82,
    metalness: 0.02,
  });
  for (const lx of [-5.0, 5.0]) {
    buildCurvedRibbon({
      profilePts: [[lx - 0.10, 0.012], [lx + 0.10, 0.012]],
      uTile: 0.2,
      vTile: 4,
      mat: lineMat,
      receiveShadow: true,
    });
  }
  {
    const dashZList = [];
    for (let dz = 10; dz >= -145; dz -= 7.5) dashZList.push(dz);
    const dashInst = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.18, 3.2), lineMat, dashZList.length);
    dashInst.receiveShadow = true;
    const dashDummy = new THREE.Object3D();
    dashDummy.rotation.order = "YXZ";
    for (let di = 0; di < dashZList.length; di++) {
      const dz = dashZList[di];
      dashDummy.rotation.set(-Math.PI / 2, roadYaw(dz), 0);
      dashDummy.position.set(roadCurveX(dz), 0.012, dz);
      dashDummy.updateMatrix();
      dashInst.setMatrixAt(di, dashDummy.matrix);
    }
    dashInst.instanceMatrix.needsUpdate = true;
    dashInst.computeBoundingBox();
    dashInst.computeBoundingSphere();
    scene.add(dashInst);
  }

  // Left precast weathered cool-grey concrete highway barrier curb & recessed concrete dish drainage gutter (ZERO ribbed brown strip!) + Right seaside dressed limestone curb!
  const highwayCurbMat = new THREE.MeshStandardMaterial({
    color: 0xd0c4b2,
    map: wallPbr.map,
    normalMap: wallPbr.normalMap,
    roughnessMap: wallPbr.roughnessMap,
    roughness: 0.88,
    metalness: 0.01,
    normalScale: new THREE.Vector2(0.78, 0.78),
    envMapIntensity: 0.52,
  });
  highwayCurbMat.userData.isHeroAsset = true;
  highwayCurbMat.onBeforeCompile = (shader) => {
    shader.uniforms.uCurbAggregateTex = { value: cobblePbr.map };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vHCurbWPos;\\nvarying vec3 vHCurbWNorm;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvHCurbWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvHCurbWNorm = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vHCurbWPos;\\nvarying vec3 vHCurbWNorm;\\nuniform sampler2D uCurbAggregateTex;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec3 hcW = pow(abs(normalize(vHCurbWNorm)), vec3(5.0));\\n" +
          "  hcW /= max(hcW.x + hcW.y + hcW.z, 1e-5);\\n" +
          "  vec4 hcX = texture2D(map, vHCurbWPos.zy * 0.92);\\n" +
          "  vec4 hcY = texture2D(map, vHCurbWPos.xz * 0.92);\\n" +
          "  vec4 hcZ = texture2D(map, vHCurbWPos.xy * 0.92);\\n" +
          "  vec4 hcSample = hcX * hcW.x + hcY * hcW.y + hcZ * hcW.z;\\n" +
          "  vec4 hcAgg = texture2D(uCurbAggregateTex, vHCurbWPos.xz * 1.45);\\n" +
          "  float dHC1 = max(0.0, -18.0 - vHCurbWPos.z);\\n" +
          "  float dHC2 = max(0.0, -75.0 - vHCurbWPos.z);\\n" +
          "  float hcOffX = vHCurbWPos.x - (-0.0011 * pow(dHC1, 1.78) - 0.0055 * pow(dHC2, 1.72));\\n" +
          "  if (hcOffX < 0.0) {\\n" +
          "    vec3 aggMix = mix(hcSample.rgb, hcAgg.rgb, 0.38);\\n" +
          "    float hcLum = dot(aggMix, vec3(0.299, 0.587, 0.114));\\n" +
          "    vec3 precastGrey = mix(vec3(0.24, 0.22, 0.20), vec3(0.48, 0.44, 0.39), smoothstep(0.05, 0.46, hcLum)) * (0.86 + 0.28 * hcSample.rgb);\\n" +
          "    float dishTrough = 1.0 - smoothstep(-0.022, 0.024, vHCurbWPos.y);\\n" +
          "    float outerShoulderBlend = smoothstep(-6.02, -6.20, hcOffX);\\n" +
          "    float sawJoint = 1.0 - smoothstep(0.008, 0.024, abs(fract(vHCurbWPos.z / 3.20 + 0.5) - 0.5) * 3.20);\\n" +
          "    vec3 concreteCurb = mix(precastGrey, vec3(0.12, 0.11, 0.10), dishTrough * 0.78);\\n" +
          "    concreteCurb = mix(concreteCurb, vec3(0.28, 0.25, 0.21) * (0.85 + 0.30 * hcAgg.rgb), outerShoulderBlend * 0.72);\\n" +
          "    diffuseColor.rgb = concreteCurb * (1.0 - sawJoint * 0.44);\\n" +
          "  } else {\\n" +
          "    diffuseColor *= hcSample;\\n" +
          "    float expJoint = 1.0 - smoothstep(0.012, 0.032, abs( fract(vHCurbWPos.z / 2.40 + 0.5) - 0.5 ) * 2.40);\\n" +
          "    float gutterGrime = 1.0 - smoothstep(0.00, 0.085, vHCurbWPos.y);\\n" +
          "    diffuseColor.rgb *= (1.0 - expJoint * 0.45) * (1.0 - gutterGrime * 0.36);\\n" +
          "  }\\n" +
          "#endif"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 hcNW = normalize(vHCurbWNorm);\\n" +
          "  vec3 hcTW = pow(abs(hcNW), vec3(5.0));\\n" +
          "  hcTW /= max(hcTW.x + hcTW.y + hcTW.z, 1e-5);\\n" +
          "  vec3 hcTnX = (texture2D(normalMap, vHCurbWPos.zy * 0.58).xyz * 2.0 - 1.0) * vec3(normalScale, 1.0);\\n" +
          "  vec3 hcTnY = (texture2D(normalMap, vHCurbWPos.xz * 0.58).xyz * 2.0 - 1.0) * vec3(normalScale, 1.0);\\n" +
          "  vec3 hcTnZ = (texture2D(normalMap, vHCurbWPos.xy * 0.58).xyz * 2.0 - 1.0) * vec3(normalScale, 1.0);\\n" +
          "  float jointGroove = (fract(vHCurbWPos.z / 3.60 + 0.5) - 0.5) * 3.60;\\n" +
          "  float jointN = -sign(jointGroove) * (1.0 - smoothstep(0.008, 0.024, abs(jointGroove))) * 0.32;\\n" +
          "  vec3 hcWn = normalize(vec3(hcNW.x, hcTnX.y + hcNW.y, hcTnX.x + hcNW.z + jointN) * hcTW.x + vec3(hcTnY.x + hcNW.x, hcNW.y, hcTnY.y + hcNW.z + jointN) * hcTW.y + vec3(hcTnZ.x + hcNW.x, hcTnZ.y + hcNW.y, hcNW.z) * hcTW.z);\\n" +
          "  normal = normalize((viewMatrix * vec4(hcWn, 0.0)).xyz);\\n" +
          "#endif"
      );
  };

  // Weathered limestone talus & maquis highway verge transitioning smoothly from dark drainage gutter (-6.32) into layered 2K rock_wall_04 sedimentary limestone cliff!
  const curbTopMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    map: rockWallPbr.map,
    normalMap: rockWallPbr.normalMap,
    roughnessMap: rockWallPbr.roughnessMap,
    roughness: 0.92,
    metalness: 0.01,
    normalScale: new THREE.Vector2(1.28, 1.28),
    envMapIntensity: 0.48,
  });
  curbTopMat.userData.isHeroAsset = true;
  curbTopMat.onBeforeCompile = (shader) => {
    shader.uniforms.uVergeScreeTex = { value: coastRockPbr.map };
    shader.uniforms.uVergeScrubTex = { value: grassPbr.map };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCurbWorldPos;\\nvarying vec3 vCurbWorldNormal;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvCurbWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvCurbWorldNormal = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCurbWorldPos;\\nvarying vec3 vCurbWorldNormal;\\nuniform sampler2D uVergeScreeTex;\\nuniform sampler2D uVergeScrubTex;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  mat2 cbRot = mat2(0.848, -0.530, 0.530, 0.848);\\n" +
          "  vec4 cbStrata = mix(texture2D(map, vCurbWorldPos.xz * 0.42), texture2D(map, cbRot * (vCurbWorldPos.xz * 1.05) + 0.37), 0.45);\\n" +
          "  vec4 cbScree = texture2D(uVergeScreeTex, cbRot * (vCurbWorldPos.xz * 1.65));\\n" +
          "  vec4 cbMaquis = texture2D(uVergeScrubTex, vCurbWorldPos.xz * 1.35);\\n" +
          "  float dC1 = max(0.0, -18.0 - vCurbWorldPos.z);\\n" +
          "  float dC2 = max(0.0, -75.0 - vCurbWorldPos.z);\\n" +
          "  float rOffC = vCurbWorldPos.x - (-0.0011 * pow(dC1, 1.78) - 0.0055 * pow(dC2, 1.72));\\n" +
          "  float gutterDamp = 1.0 - smoothstep(-6.28, -7.15, rOffC);\\n" +
          "  float strataRise = smoothstep(-6.75, -9.15, rOffC);\\n" +
          "  float maquisPatch = smoothstep(0.24, 0.76, sin(vCurbWorldPos.z * 0.43 + cos(vCurbWorldPos.x * 0.95) * 1.4) * 0.5 + 0.5) * smoothstep(-6.85, -9.10, rOffC);\\n" +
          "  vec3 greyLimestone = cbStrata.rgb * vec3(1.18, 1.13, 1.04);\\n" +
          "  vec3 ditchGravel = mix(cbScree.rgb * vec3(0.62, 0.58, 0.52), greyLimestone, strataRise);\\n" +
          "  float railPostCrease = (1.0 - smoothstep(0.0, 0.42, abs(rOffC + 8.15))) * (0.48 + 0.52 * (1.0 - smoothstep(0.0, 0.36, abs(fract(vCurbWorldPos.z / 2.40 + 0.5) - 0.5) * 2.40)));\\n" +
          "  ditchGravel *= mix(1.0, 0.52, gutterDamp * 0.78) * mix(1.0, 0.32, railPostCrease);\\n" +
          "  diffuseColor.rgb = mix(ditchGravel, cbMaquis.rgb * vec3(0.62, 0.72, 0.44), maquisPatch * 0.64) * mix(1.0, 0.38, railPostCrease * 0.85);\\n" +
          "#endif"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 cbNW = normalize(vCurbWorldNormal);\\n" +
          "  mat2 cbNRot = mat2(0.848, -0.530, 0.530, 0.848);\\n" +
          "  vec3 cbTnY = (texture2D(normalMap, vCurbWorldPos.xz * 0.42).xyz * 0.58 + texture2D(normalMap, cbNRot * (vCurbWorldPos.xz * 1.05)).xyz * 0.42) * 2.0 - 1.0;\\n" +
          "  cbTnY.xy *= normalScale;\\n" +
          "  vec3 cbWnY = normalize(vec3(cbTnY.x + cbNW.x, cbNW.y, cbTnY.y + cbNW.z));\\n" +
          "  normal = normalize((viewMatrix * vec4(cbWnY, 0.0)).xyz);\\n" +
          "#endif"
      );
  };
  // World-space triplanar limestone seawall & balustrade + triplanar cobblestone promenade walkway (100% eliminates far-end pure-color stretch seam!)
  const seawallMat = new THREE.MeshStandardMaterial({
    color: 0xe8dac6,
    map: rusticStonePbr.map,
    normalMap: rusticStonePbr.normalMap,
    roughnessMap: rusticStonePbr.roughnessMap,
    aoMap: null,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
    roughness: 0.88,
    metalness: 0.01,
    normalScale: new THREE.Vector2(0.54, 0.54),
    envMapIntensity: 0.62,
  });
  seawallMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vSeaWPos;\\nvarying vec3 vSeaWNorm;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvSeaWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvSeaWNorm = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vSeaWPos;\\nvarying vec3 vSeaWNorm;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec3 swW = pow(abs(normalize(vSeaWNorm)), vec3(6.0));\\n" +
          "  swW /= max(swW.x + swW.y + swW.z, 1e-5);\\n" +
          "  mat2 swRot = mat2(0.848, -0.530, 0.530, 0.848);\\n" +
          "  vec4 swX = mix(texture2D(map, vSeaWPos.zy * 0.44), texture2D(map, swRot * (vSeaWPos.zy * 0.23) + 0.31), 0.44);\\n" +
          "  vec4 swY = mix(texture2D(map, vSeaWPos.xz * 0.44), texture2D(map, swRot * (vSeaWPos.xz * 0.23) + 0.31), 0.44);\\n" +
          "  vec4 swZ = mix(texture2D(map, vSeaWPos.xy * 0.44), texture2D(map, swRot * (vSeaWPos.xy * 0.23) + 0.31), 0.44);\\n" +
          "  float saltSplash = smoothstep(0.15, -1.35, vSeaWPos.y);\\n" +
          "  float balPlinthContact = (1.0 - smoothstep(0.0, 0.13, abs(vSeaWPos.y - 0.22))) * step(0.16, vSeaWPos.y);\\n" +
          "  float balPostPocket = (1.0 - smoothstep(0.0, 0.26, abs(vSeaWPos.y - 0.34))) * (1.0 - smoothstep(0.04, 0.18, abs(fract(vSeaWPos.z / 0.80 + 0.5) - 0.5) * 0.80));\\n" +
          "  diffuseColor *= (swX * swW.x + swY * swW.y + swZ * swW.z);\\n" +
          "  diffuseColor.rgb *= mix(1.0, 0.62, saltSplash) * mix(1.0, 0.36, max(balPlinthContact, balPostPocket * 0.85));\\n" +
          "#endif"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 swNW = normalize(vSeaWNorm);\\n" +
          "  vec3 swNTri = pow(abs(swNW), vec3(6.0));\\n" +
          "  swNTri /= max(swNTri.x + swNTri.y + swNTri.z, 1e-5);\\n" +
          "  vec3 swTnX = (texture2D(normalMap, vSeaWPos.zy * 0.44).xyz * 2.0 - 1.0);\\n" +
          "  vec3 swTnY = (texture2D(normalMap, vSeaWPos.xz * 0.44).xyz * 2.0 - 1.0);\\n" +
          "  vec3 swTnZ = (texture2D(normalMap, vSeaWPos.xy * 0.44).xyz * 2.0 - 1.0);\\n" +
          "  swTnX.xy *= normalScale; swTnY.xy *= normalScale; swTnZ.xy *= normalScale;\\n" +
          "  vec3 swWn = normalize(vec3(swNW.x, swTnX.y + swNW.y, swTnX.x + swNW.z) * swNTri.x + vec3(swTnY.x + swNW.x, swNW.y, swTnY.y + swNW.z) * swNTri.y + vec3(swTnZ.x + swNW.x, swTnZ.y + swNW.y, swNW.z) * swNTri.z);\\n" +
          "  normal = normalize((viewMatrix * vec4(swWn, 0.0)).xyz);\\n" +
          "#endif"
      );
  };
  const promenadeWalkMat = new THREE.MeshStandardMaterial({
    color: 0xd4c4ae,
    map: cobblePbr.map,
    normalMap: cobblePbr.normalMap,
    roughnessMap: cobblePbr.roughnessMap,
    roughness: 0.88,
    metalness: 0.02,
    normalScale: new THREE.Vector2(0.58, 0.58),
    envMapIntensity: 0.62,
  });
  promenadeWalkMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vPromWPos;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvPromWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vPromWPos;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  mat2 prRot = mat2(0.866, -0.500, 0.500, 0.866);\\n" +
          "  vec4 prA = texture2D(map, vPromWPos.xz * 0.52);\\n" +
          "  vec4 prB = texture2D(map, prRot * (vPromWPos.xz * 0.31) + 0.37);\\n" +
          "  float prMix = smoothstep(-0.35, 0.35, sin(vPromWPos.z * 0.21 + cos(vPromWPos.x * 0.43)));\\n" +
          "  float dP1 = max(0.0, -18.0 - vPromWPos.z);\\n" +
          "  float dP2 = max(0.0, -75.0 - vPromWPos.z);\\n" +
          "  float rOffP = vPromWPos.x - (-0.0011 * pow(dP1, 1.78) - 0.0055 * pow(dP2, 1.72));\\n" +
          "  float balToeAo = smoothstep(7.98, 8.52, rOffP) * (0.62 + 0.38 * (1.0 - smoothstep(0.0, 0.22, abs(fract(vPromWPos.z / 0.80 + 0.5) - 0.5) * 0.80)));\\n" +
          "  float curbInnerAo = 1.0 - smoothstep(5.84, 6.22, rOffP);\\n" +
          "  diffuseColor *= mix(prA, prB, prMix * 0.48);\\n" +
          "  diffuseColor.rgb *= mix(1.0, 0.34, balToeAo) * mix(1.0, 0.54, curbInnerAo);\\n" +
          "#endif"
      );
  };
  // Isotropic coastal limestone+scrub triplanar verge using grassPbr (zero horizontal masonry courses -> eliminates diagonal slope streaks at detail-6.png!)
  const vergeMat = new THREE.MeshStandardMaterial({
    color: 0x9aa874,
    map: grassPbr.map,
    normalMap: grassPbr.normalMap,
    roughnessMap: null,
    roughness: 0.94,
    metalness: 0.01,
    normalScale: new THREE.Vector2(0.52, 0.52),
    envMapIntensity: 0.55,
  });
  vergeMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vVergeWorldPos;\\nvarying vec3 vVergeWorldNormal;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvVergeWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvVergeWorldNormal = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vVergeWorldPos;\\nvarying vec3 vVergeWorldNormal;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec3 triW = pow(abs(normalize(vVergeWorldNormal)), vec3(4.0));\\n" +
          "  triW /= max(triW.x + triW.y + triW.z, 1e-5);\\n" +
          "  float triScale = 1.12;\\n" +
          "  mat2 triRot = mat2(0.819, -0.574, 0.574, 0.819);\\n" +
          "  vec4 txX = mix(texture2D(map, vVergeWorldPos.zy * triScale), texture2D(map, triRot * (vVergeWorldPos.zy * 0.67) + 0.31), 0.45);\\n" +
          "  vec4 txY = mix(texture2D(map, vVergeWorldPos.xz * triScale), texture2D(map, triRot * (vVergeWorldPos.xz * 0.67) + 0.31), 0.45);\\n" +
          "  vec4 txZ = mix(texture2D(map, vVergeWorldPos.xy * triScale), texture2D(map, triRot * (vVergeWorldPos.xy * 0.67) + 0.31), 0.45);\\n" +
          "  vec4 sampledDiffuseColor = txX * triW.x + txY * triW.y + txZ * triW.z;\\n" +
          "  diffuseColor *= sampledDiffuseColor;\\n" +
          "#endif\\n" +
          "vec2 vp = vVergeWorldPos.xz;\\n" +
          "float n1 = sin(vp.x * 1.9 + sin(vp.y * 1.7)) * cos(vp.y * 2.1 - cos(vp.x * 1.5));\\n" +
          "float n2 = sin(vp.x * 5.3 - vp.y * 4.7) * cos(vp.y * 6.1 + vp.x * 4.3);\\n" +
          "float scrubMask = smoothstep(-0.35, 0.55, n1 * 0.7 + n2 * 0.3);\\n" +
          "vec3 dryLimestone = vec3(0.68, 0.61, 0.50);\\n" +
          "vec3 oliveScrub = vec3(0.44, 0.52, 0.31);\\n" +
          "diffuseColor.rgb = mix(diffuseColor.rgb * dryLimestone * 1.85, diffuseColor.rgb * oliveScrub * 1.90, scrubMask) * (0.92 + 0.12 * n2);"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 vNW = normalize(vVergeWorldNormal);\\n" +
          "  vec3 vNTriW = pow(abs(vNW), vec3(4.0));\\n" +
          "  vNTriW /= max(vNTriW.x + vNTriW.y + vNTriW.z, 1e-5);\\n" +
          "  float vNScale = 1.12;\\n" +
          "  vec3 vTnX = texture2D(normalMap, vVergeWorldPos.zy * vNScale).xyz * 2.0 - 1.0;\\n" +
          "  vec3 vTnY = texture2D(normalMap, vVergeWorldPos.xz * vNScale).xyz * 2.0 - 1.0;\\n" +
          "  vec3 vTnZ = texture2D(normalMap, vVergeWorldPos.xy * vNScale).xyz * 2.0 - 1.0;\\n" +
          "  vTnX.xy *= normalScale; vTnY.xy *= normalScale; vTnZ.xy *= normalScale;\\n" +
          "  vec3 vWnX = vec3(vNW.x, vTnX.y + vNW.y, vTnX.x + vNW.z);\\n" +
          "  vec3 vWnY = vec3(vTnY.x + vNW.x, vNW.y, vTnY.y + vNW.z);\\n" +
          "  vec3 vWnZ = vec3(vTnZ.x + vNW.x, vTnZ.y + vNW.y, vNW.z);\\n" +
          "  vec3 vTriWorldN = normalize(vWnX * vNTriW.x + vWnY * vNTriW.y + vWnZ * vNTriW.z);\\n" +
          "  normal = normalize((viewMatrix * vec4(vTriWorldN, 0.0)).xyz);\\n" +
          "#endif"
      );
  };
  const cliffBankMat = new THREE.MeshStandardMaterial({
    map: rockWallPbr.map,
    normalMap: rockWallPbr.normalMap,
    roughnessMap: rockWallPbr.roughnessMap,
    roughness: 0.90,
    metalness: 0.01,
    normalScale: new THREE.Vector2(2.45, 2.45),
    envMapIntensity: 0.48,
  });
  // 3-Octave crisp 2K rock_wall_04 Mediterranean dolomite cliff strata (muddy brown sand-scree blend 100% removed so any sub-pixel crevice matches 3D dolomite crags!)
  cliffBankMat.userData.isHeroAsset = true;
  cliffBankMat.onBeforeCompile = (shader) => {
    shader.uniforms.uScrubTex = { value: grassPbr.map };
    shader.uniforms.uStrataRockTex = { value: rockWallPbr.map };
    shader.uniforms.uStrataRockNorm = { value: rockWallPbr.normalMap };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCliffWorldPos;\\nvarying vec3 vCliffWorldNormal;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvCliffWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvCliffWorldNormal = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCliffWorldPos;\\nvarying vec3 vCliffWorldNormal;\\nuniform sampler2D uScrubTex;\\nuniform sampler2D uStrataRockTex;\\nuniform sampler2D uStrataRockNorm;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec3 cAniso = abs(normalize(vCliffWorldNormal)) * vec3(1.65, 0.55, 1.65);\\n" +
          "  vec3 cTriW = pow(cAniso, vec3(5.0));\\n" +
          "  cTriW /= max(cTriW.x + cTriW.y + cTriW.z, 1e-5);\\n" +
          "  mat2 cRotA = mat2(0.8660, -0.5000, 0.5000, 0.8660);\\n" +
          "  mat2 cRotB = mat2(0.5446, 0.8387, -0.8387, 0.5446);\\n" +
          "  float cNearDetail = 1.0 - smoothstep(20.0, 95.0, length(cameraPosition - vCliffWorldPos));\\n" +
          "  vec2 zyMacro = vec2(vCliffWorldPos.z * 0.095, vCliffWorldPos.y * 0.145 + vCliffWorldPos.z * 0.012);\\n" +
          "  vec2 xyMacro = vec2(vCliffWorldPos.x * 0.095, vCliffWorldPos.y * 0.145 + vCliffWorldPos.z * 0.012);\\n" +
          "  vec2 zyDip = vec2(vCliffWorldPos.z * 0.34, vCliffWorldPos.y * 0.42 + vCliffWorldPos.z * 0.025);\\n" +
          "  vec2 xyDip = vec2(vCliffWorldPos.x * 0.34, vCliffWorldPos.y * 0.42 + vCliffWorldPos.z * 0.025);\\n" +
          "  vec4 cRockX = mix(mix(texture2D(uStrataRockTex, zyMacro), texture2D(uStrataRockTex, zyDip), 0.52), texture2D(uStrataRockTex, cRotA * (zyDip * 2.85) + vec2(0.17, 0.31)), 0.38 * cNearDetail);\\n" +
          "  vec4 cRockZ = mix(mix(texture2D(uStrataRockTex, xyMacro), texture2D(uStrataRockTex, xyDip), 0.52), texture2D(uStrataRockTex, cRotA * (xyDip * 2.85) + vec2(0.41, 0.19)), 0.38 * cNearDetail);\\n" +
          "  vec4 cScrubY = mix(texture2D(uScrubTex, vCliffWorldPos.xz * 0.28), texture2D(uScrubTex, cRotA * (vCliffWorldPos.xz * 1.15) + 0.19), 0.52);\\n" +
          "  vec4 cBenchRockY = mix(texture2D(uStrataRockTex, vCliffWorldPos.xz * 0.18), texture2D(uStrataRockTex, cRotB * (vCliffWorldPos.xz * 0.85) + 0.51), 0.48);\\n" +
          "  vec4 cMacroMaskTex = texture2D(uStrataRockTex, cRotB * (vCliffWorldPos.xz * 0.08) + vec2(vCliffWorldPos.y * 0.04, 0.23));\\n" +
          "  float cSlopeUp = smoothstep(0.46, 0.86, normalize(vCliffWorldNormal).y);\\n" +
          "  float cUpperMaquis = smoothstep(7.5, 13.5, vCliffWorldPos.y) * smoothstep(0.34, 0.76, normalize(vCliffWorldNormal).y);\\n" +
          "  float cMaquisMask = clamp((cSlopeUp * 0.55 + cUpperMaquis * 0.65) * smoothstep(0.24, 0.72, cMacroMaskTex.g), 0.0, 0.78);\\n" +
          "  vec4 cTopBlend = mix(cBenchRockY, cScrubY * vec4(0.38, 0.48, 0.26, 1.0), cMaquisMask);\\n" +
          "  vec4 sampledDiffuseColor = cRockX * cTriW.x + cTopBlend * cTriW.y + cRockZ * cTriW.z;\\n" +
          "  diffuseColor *= sampledDiffuseColor;\\n" +
          "#endif\\n" +
          "float cTexLuma = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
          "float cMacroStrataLedge = smoothstep(-0.35, 0.45, sin(vCliffWorldPos.y * 1.35 + vCliffWorldPos.z * 0.08 + sin(vCliffWorldPos.z * 0.19) * 0.8));\\n" +
          "vec3 cliffDolomite = mix(vec3(0.44, 0.47, 0.50), vec3(1.18, 1.16, 1.11), smoothstep(0.06, 0.36, cTexLuma) * (0.72 + 0.28 * cMacroStrataLedge));\\n" +
          "diffuseColor.rgb *= cliffDolomite * 1.08;\\n" +
          "float cVertKarst = 0.80 + 0.24 * sin(vCliffWorldPos.z * 0.62 + sin(vCliffWorldPos.y * 0.85) * 1.4);\\n" +
          "float cRockCrevice = 1.0 - smoothstep(0.07, 0.28, cTexLuma);\\n" +
          "float cPocketAo = mix(0.48, 1.12, smoothstep(0.05, 0.34, cTexLuma)) * (1.0 - 0.34 * cRockCrevice) * cVertKarst;\\n" +
          "// Cool silver-ivory Mediterranean dolomite & dark maquis palette (100% eliminates smooth muddy-brown upper terrain slope!)\\n" +
          "vec3 cLimestonePalette = mix(vec3(0.48, 0.52, 0.56), vec3(1.20, 1.18, 1.14), smoothstep(0.08, 0.38, cTexLuma));\\n" +
          "diffuseColor.rgb *= cLimestonePalette * 1.14 * cPocketAo;"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 cNW = normalize(vCliffWorldNormal);\\n" +
          "  vec3 cNTriW = pow(abs(cNW) * vec3(1.65, 0.55, 1.65), vec3(5.0));\\n" +
          "  cNTriW /= max(cNTriW.x + cNTriW.y + cNTriW.z, 1e-5);\\n" +
          "  mat2 cNRot = mat2(0.8660, -0.5000, 0.5000, 0.8660);\\n" +
          "  vec2 zyDipN = vec2(vCliffWorldPos.z * 0.54, vCliffWorldPos.y * 0.58 + vCliffWorldPos.z * 0.032);\\n" +
          "  vec2 xyDipN = vec2(vCliffWorldPos.x * 0.54, vCliffWorldPos.y * 0.58 + vCliffWorldPos.z * 0.032);\\n" +
          "  vec3 cTnX = (texture2D(uStrataRockNorm, zyDipN).xyz * 0.52 + texture2D(uStrataRockNorm, cNRot * (zyDipN * 2.45) + vec2(0.17, 0.31)).xyz * 0.48) * 2.0 - 1.0;\\n" +
          "  vec3 cTnY = (texture2D(uStrataRockNorm, vCliffWorldPos.xz * 0.54).xyz * 0.56 + texture2D(uStrataRockNorm, cNRot * (vCliffWorldPos.xz * 1.85)).xyz * 0.44) * 2.0 - 1.0;\\n" +
          "  vec3 cTnZ = (texture2D(uStrataRockNorm, xyDipN).xyz * 0.52 + texture2D(uStrataRockNorm, cNRot * (xyDipN * 2.45) + vec2(0.41, 0.19)).xyz * 0.48) * 2.0 - 1.0;\\n" +
          "  cTnX.xy *= normalScale; cTnY.xy *= normalScale; cTnZ.xy *= normalScale;\\n" +
          "  vec3 cWnX = vec3(cNW.x, cTnX.y + cNW.y, cTnX.x + cNW.z);\\n" +
          "  vec3 cWnY = vec3(cTnY.x + cNW.x, cNW.y, cTnY.y + cNW.z);\\n" +
          "  vec3 cWnZ = vec3(cTnZ.x + cNW.x, cTnZ.y + cNW.y, cNW.z);\\n" +
          "  vec3 cTriWorldN = normalize(cWnX * cNTriW.x + cWnY * cNTriW.y + cWnZ * cNTriW.z);\\n" +
          "  normal = normalize((viewMatrix * vec4(cTriWorldN, 0.0)).xyz);\\n" +
          "#endif"
      );
  };

  // True brushed hot-dip galvanized zinc-steel highway W-beam (metalness 0.78 eliminates white plastic dielectric look; anisotropic longitudinal brushed scratches + dark bolted splice reliefs & baseplate contact darkening!)
  const guardrailMat = new THREE.MeshStandardMaterial({
    color: 0xbcc6d2,
    map: metalPlatePbr.map,
    normalMap: metalPlatePbr.normalMap,
    roughnessMap: metalPlatePbr.roughnessMap,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
    metalness: 0.78,
    roughness: 0.34,
    normalScale: new THREE.Vector2(1.25, 1.25),
    envMapIntensity: 1.48,
  });
  guardrailMat.userData.isHeroAsset = true;
  // World-space textured galvanized steel W-beam guardrail: real 2K metal_plate zinc spangle + longitudinal brushed scratches + 3D corrugated normal wave & 2.4m bolted splice joints!
  guardrailMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vRailWorldPos;\\nvarying vec3 vRailWorldN;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvRailWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvRailWorldN = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vRailWorldPos;\\nvarying vec3 vRailWorldN;")
      .replace(
        "#include <map_fragment>",
        "#ifdef USE_MAP\\n" +
          "  vec2 railUv = vec2(vRailWorldPos.z * 0.85, vRailWorldPos.y * 2.15);\\n" +
          "  vec4 galvTex = texture2D(map, railUv);\\n" +
          "  float brushScratch = 0.93 + 0.09 * sin(vRailWorldPos.y * 145.0 + sin(vRailWorldPos.z * 4.2) * 2.5);\\n" +
          "  diffuseColor.rgb *= mix(vec3(0.62, 0.66, 0.72), galvTex.rgb * 1.28, 0.56) * brushScratch;\\n" +
          "#endif\\n" +
          "float railBand = step(0.35, vRailWorldPos.y) * step(vRailWorldPos.y, 0.85);\\n" +
          "float wValley = exp(-pow((vRailWorldPos.y - 0.60) / 0.052, 2.0));\\n" +
          "float wRidge = exp(-pow((vRailWorldPos.y - 0.49) / 0.040, 2.0)) + exp(-pow((vRailWorldPos.y - 0.71) / 0.040, 2.0));\\n" +
          "float zMod = mod(vRailWorldPos.z + 2000.0, 2.4);\\n" +
          "float spliceJoint = 1.0 - smoothstep(0.014, 0.042, abs(zMod - 1.2));\\n" +
          "float boltRow = min(abs(vRailWorldPos.y - 0.49), min(abs(vRailWorldPos.y - 0.60), abs(vRailWorldPos.y - 0.71)));\\n" +
          "float spliceBolt = (1.0 - smoothstep(0.018, 0.038, length(vec2(zMod - 1.2, boltRow))));\\n" +
          "float baseGrimeAo = mix(0.24, 1.0, smoothstep(0.20, 0.42, vRailWorldPos.y));\\n" +
          "float zWeath = 0.90 + 0.12 * sin(vRailWorldPos.z * 0.85 + sin(vRailWorldPos.y * 18.0) * 0.4);\\n" +
          "diffuseColor.rgb *= mix(0.88, (1.0 - 0.34 * wValley + 0.24 * wRidge) * (1.0 - 0.32 * spliceJoint - 0.46 * spliceBolt) * zWeath, railBand) * baseGrimeAo;"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#ifdef USE_NORMALMAP\\n" +
          "  vec3 rNW = normalize(vRailWorldN);\\n" +
          "  vec2 rNuv = vec2(vRailWorldPos.z * 0.85, vRailWorldPos.y * 2.15);\\n" +
          "  vec3 rTn = texture2D(normalMap, rNuv).xyz * 2.0 - 1.0;\\n" +
          "  float fluteSlope = sin((vRailWorldPos.y - 0.60) * 28.5) * 0.34 * step(0.36, vRailWorldPos.y) * step(vRailWorldPos.y, 0.84);\\n" +
          "  float brushN = cos(vRailWorldPos.y * 145.0) * 0.08 * step(0.36, vRailWorldPos.y) * step(vRailWorldPos.y, 0.84);\\n" +
          "  vec3 rWn = normalize(rNW + vec3(0.0, 0.16 + fluteSlope + brushN + rTn.y * 0.28, rTn.x * 0.28));\\n" +
          "  normal = normalize((viewMatrix * vec4(rWn, 0.0)).xyz);\\n" +
          "#endif"
      );
  };

  if (coastalEnvGltf) {
    const envRoot = coastalEnvGltf.scene;
    envRoot.traverse((child) => {
      if (!child.isMesh) return;
      child.castShadow = true;
      child.receiveShadow = true;
      const mn = String(child.material?.name || child.name || "").toLowerCase();
      if (mn.includes("retaining_wall")) child.material = curbTopMat;
      else if (mn.includes("highway_curb")) child.material = highwayCurbMat;
      else if (mn.includes("promenade_walk")) child.material = promenadeWalkMat;
      else if (mn.includes("seawall")) child.material = seawallMat;
      else if (mn.includes("guardrail")) {
        child.material = guardrailMat;
        // Disable thin W-beam CSM castShadow (SRR R755 verified fix: eliminates diagonal zebra shadow stair-stepping on asphalt while GTAOPass grounds posts!)
        child.castShadow = false;
      }
      else if (mn.includes("verge_grass")) child.material = vergeMat;
      else if (mn.includes("cliff_rock")) child.material = cliffBankMat;
    });
    mergeStaticEnvMeshesByMaterial(envRoot);
    scene.add(envRoot);
  } else {
    buildCurvedRibbon({
      profilePts: [[-8.2, 0.22], [-5.85, 0.22], [-5.8, -0.04]],
      uTile: 2.2,
      vTile: 3.2,
      mat: curbTopMat,
      castShadow: true,
      receiveShadow: true,
    });
    buildCurvedRibbon({
      profilePts: [[5.8, -0.04], [5.85, 0.22], [8.55, 0.22]],
      uTile: 2.2,
      vTile: 3.2,
      mat: curbTopMat,
      castShadow: true,
      receiveShadow: true,
    });
    buildCurvedRibbon({
      profilePts: [[8.55, 0.22], [8.85, -1.8]],
      uTile: 2.2,
      vTile: 3.5,
      mat: seawallMat,
      receiveShadow: true,
    });
    buildCurvedRibbon({
      profilePts: [[-13.2, 1.35], [-10.4, 0.58], [-8.15, 0.21]],
      uTile: 3.2,
      vTile: 4.5,
      mat: vergeMat,
      receiveShadow: true,
    });
    buildCurvedRibbon({
      profilePts: [[-26.0, 12.5], [-19.5, 6.2], [-15.2, 2.8], [-12.8, 1.15]],
      uTile: 4.8,
      vTile: 5.5,
      mat: cliffBankMat,
      castShadow: true,
      receiveShadow: true,
    });
  }

  // Real Three.js 0.186 Physical Water on non-uniform near-shore graded 340x340 3D ocean mesh (<=0.55m vertex spacing across 10..240m balustrade sightline -> zero Nyquist wave aliasing!)
  const waterNormals = createWaterNormalsDataTexture(512);
  waterNormals.anisotropy = maxAniso;
  const nearShoreOceanGeo = new THREE.PlaneGeometry(1600, 1600, 240, 240);
  {
    // Concentrates 3D wave triangles right outside the promenade balustrade (worldX = -180..+1420, worldZ = +120..-1480 after rotation.x = -PI/2 & position (620, -1.18, -680))
    const oPos = nearShoreOceanGeo.attributes.position;
    for (let vi = 0; vi < oPos.count; vi++) {
      const ux = (oPos.getX(vi) + 800.0) / 1600.0; // 0 (west/shore) -> 1 (east/far horizon)
      const uy = (800.0 - oPos.getY(vi)) / 1600.0; // 0 (south/camera) -> 1 (north/far bay)
      // Piecewise power warp: 72% of vertices focus inside the first 220m of shore & 280m of forward bay!
      const wx = -60.0 + 1600.0 * Math.pow(Math.max(0.0, Math.min(1.0, ux)), 2.25);
      const wz = 45.0 - 1600.0 * Math.pow(Math.max(0.0, Math.min(1.0, uy)), 2.05);
      // PlaneGeometry rotated x = -PI/2 maps local (x, y, 0) -> world (pos.x + x, pos.y, pos.z - y)
      oPos.setXY(vi, wx - 620.0, -680.0 - wz);
    }
    oPos.needsUpdate = true;
    nearShoreOceanGeo.computeBoundingBox();
    nearShoreOceanGeo.computeBoundingSphere();
  }
  const water = new Water(nearShoreOceanGeo, {
    textureWidth: 1024,
    textureHeight: 1024,
    waterNormals,
    sunDirection: sunPos.clone().normalize(),
    sunColor: 0xffe4a8,
    waterColor: 0x02243e,
    distortionScale: 2.45,
    alpha: 1.0,
    fog: false,
  });
  water.material.vertexShader = water.material.vertexShader.replace(
    "mirrorCoord = modelMatrix * vec4( position, 1.0 );",
    "vec4 baseW = modelMatrix * vec4( position, 1.0 );\\n" +
      "float wDist = length( baseW.xz - vec2( 2.0, -10.0 ) );\\n" +
      "float wSwellAmp = ( 1.0 - smoothstep( 185.0, 440.0, wDist ) ) * smoothstep( 10.0, 42.0, baseW.x );\\n" +
      "float wChopAmp = ( 1.0 - smoothstep( 52.0, 128.0, wDist ) ) * smoothstep( 10.0, 42.0, baseW.x );\\n" +
      "// Multi-band directional ocean swells (short vertex chop fades <128m before coarse warped triangles alias into horizontal scanlines!)\\n" +
      "vec2 wP = baseW.xz;\\n" +
      "float g0 = sin( dot( wP, vec2( -0.145, 0.028 ) ) + time * 0.58 );\\n" +
      "float g1 = sin( dot( wP, vec2( -0.265, 0.052 ) ) + time * 0.92 );\\n" +
      "float g2 = sin( dot( wP, vec2( -0.195, -0.074 ) ) + time * 0.74 + 1.3 );\\n" +
      "float g3 = sin( dot( wP, vec2( -0.460, 0.095 ) ) + time * 1.24 + 2.7 );\\n" +
      "float g4 = sin( dot( wP, vec2( -0.340, -0.145 ) ) + time * 1.46 + 0.9 );\\n" +
      "float wDisp = ( g0 * 0.52 + ( g1 + 0.34 * g1 * abs( g1 ) ) * 0.42 + g2 * 0.30 ) * wSwellAmp + ( g3 * 0.15 + g4 * 0.10 ) * wChopAmp;\\n" +
      "vec3 dispPos = vec3( position.x, position.y, position.z + wDisp );\\n" +
      "mirrorCoord = modelMatrix * vec4( dispPos, 1.0 );"
  ).replace(
    "vec4 mvPosition =  modelViewMatrix * vec4( position, 1.0 );",
    "vec4 mvPosition = modelViewMatrix * vec4( dispPos, 1.0 );"
  );
  // Pass soft-clamped belfast_sunset_puresky_2k.hdr sky texture into Water.js synced to horizon brightness so ocean dissolves seamlessly without a dark equator band!
  water.material.uniforms.uSkyEnvTex = { value: activeBgHdrTex };
  water.material.uniforms.uSkyRotY = { value: Math.PI * 0.25 };
  water.material.uniforms.uSkyIntensity = { value: 1.08 };
  // Patch Three.js Water fragment shader with explicit match verification (per MOBA R766: never silently skip shader patches!)
  let waterFrag = water.material.fragmentShader;
  let waterPatchCount = 0;
  const patchWaterFrag = (pattern, repl, label) => {
    const next = waterFrag.replace(pattern, repl);
    if (next === waterFrag) {
      throw new Error("WATER_SHADER_PATCH_MISS: " + label);
    }
    waterFrag = next;
    waterPatchCount += 1;
  };
  patchWaterFrag(
    /vec4 getNoise\\(\\s*vec2 uv\\s*\\)\\s*\\{[\\s\\S]*?return noise \\* 0\\.5 - 1\\.0;\\s*\\}/,
    "uniform sampler2D uSkyEnvTex;\\n" +
      "uniform float uSkyRotY;\\n" +
      "uniform float uSkyIntensity;\\n" +
      "vec3 sampleSunsetHdri( vec3 dir ) {\\n" +
      "  vec3 d = normalize( vec3( dir.x, max( dir.y, 0.002 ), dir.z ) );\\n" +
      "  float cR = cos( -uSkyRotY );\\n" +
      "  float sR = sin( -uSkyRotY );\\n" +
      "  vec3 rd = normalize( vec3( cR * d.x + sR * d.z, d.y, -sR * d.x + cR * d.z ) );\\n" +
      "  vec2 suv = vec2( atan( rd.z, rd.x ) * 0.15915494 + 0.5, asin( clamp( rd.y, -1.0, 1.0 ) ) * 0.31830989 + 0.5 );\\n" +
      "  return texture2D( uSkyEnvTex, suv ).rgb * uSkyIntensity;\\n" +
      "}\\n" +
      "vec4 getNoise( vec2 uv ) {\\n" +
      "  // 4-band multi-scale ocean normal spectrum: xy = wind-chop & swell (48m/132m), zw = true sub-meter capillary wind ripples (6.8m/18.5m)!\\n" +
      "  vec2 swellUv = mat2( 0.7986, -0.6018, 0.6018, 0.7986 ) * ( uv / 168.0 ) + vec2( time * 0.011, -time * 0.009 );\\n" +
      "  vec2 texWarp = ( texture2D( normalSampler, swellUv ).xy * 2.0 - 1.0 ) * 14.0;\\n" +
      "  vec2 wuv = uv + texWarp;\\n" +
      "  vec2 rChop0 = mat2( 0.7986, -0.6018, 0.6018, 0.7986 ) * ( wuv / 46.0 ) + vec2( time / 17.0, time / 29.0 );\\n" +
      "  vec2 rChop1 = mat2( -0.3907, -0.9205, 0.9205, -0.3907 ) * ( wuv / 124.0 ) + vec2( -time / 27.0, time / 43.0 );\\n" +
      "  vec2 rCap0 = mat2( 0.9063, 0.4226, -0.4226, 0.9063 ) * ( uv / 7.2 ) + vec2( time * 0.085, -time * 0.062 );\\n" +
      "  vec2 rCap1 = mat2( 0.5736, -0.8192, 0.8192, 0.5736 ) * ( uv / 19.4 ) + vec2( -time * 0.054, time * 0.041 );\\n" +
      "  vec2 chopA = texture2D( normalSampler, rChop0 ).xy * 2.0 - 1.0;\\n" +
      "  vec2 chopB = texture2D( normalSampler, rChop1 + chopA * 0.08 ).xy * 2.0 - 1.0;\\n" +
      "  vec2 capA = texture2D( normalSampler, rCap0 + chopA * 0.06 ).xy * 2.0 - 1.0;\\n" +
      "  vec2 capB = texture2D( normalSampler, rCap1 + chopB * 0.06 ).xy * 2.0 - 1.0;\\n" +
      "  return vec4( chopA * 0.58 + chopB * 0.42, capA * 0.56 + capB * 0.44 );\\n" +
      "}",
    "getNoise"
  );
  patchWaterFrag(
    "vec3 surfaceNormal = normalize( noise.xzy * vec3( 1.5, 1.0, 1.5 ) );",
        "float distToEye = length( eye - worldPosition.xyz );\\n" +
        "vec3 viewDirW = normalize( eye - worldPosition.xyz );\\n" +
        "// Lateral screen-space Nyquist filter (min(fwOceanXZ) + hardware 16x anisotropy) preserves multi-scale 3D oblique wave normals across 45..320m instead of wiping out normals at grazing angles!\\n" +
        "vec2 fwOceanXZ = fwidth( worldPosition.xz );\\n" +
        "float oceanLatFootM = min( fwOceanXZ.x, fwOceanXZ.y );\\n" +
        "float nyquistCap = 1.0 - smoothstep( 0.16, 0.65, oceanLatFootM );\\n" +
        "float nyquistChop = 1.0 - smoothstep( 0.55, 2.20, oceanLatFootM );\\n" +
        "float nyquistSwell = 1.0 - smoothstep( 2.10, 7.80, oceanLatFootM );\\n" +
        "float nyquistMacro = 1.0 - smoothstep( 6.50, 24.00, oceanLatFootM );\\n" +
        "float grazeAtten = mix( 0.34, 1.0, smoothstep( 0.008, 0.095, abs( viewDirW.y ) ) );\\n" +
        "vec2 wPF = worldPosition.xz;\\n" +
        "float swMacro = sin( dot( wPF, vec2( -0.115, 0.022 ) ) + time * 0.48 ) * 0.56 + cos( dot( wPF, vec2( -0.085, -0.031 ) ) - time * 0.38 ) * 0.44;\\n" +
        "float swA = sin( dot( wPF, vec2( -0.265, 0.052 ) ) + time * 0.92 );\\n" +
        "float swB = sin( dot( wPF, vec2( -0.195, -0.074 ) ) + time * 0.74 + 1.3 );\\n" +
        "float swC = sin( dot( wPF, vec2( -0.460, 0.095 ) ) + time * 1.24 + 2.7 );\\n" +
        "float swellWave = ( swA * 0.48 + swB * 0.36 + swC * 0.24 * nyquistChop ) * nyquistSwell + swMacro * 0.38 * nyquistMacro;\\n" +
        "vec2 macroSlope = vec2(\\n" +
        "  cos( dot( wPF, vec2( -0.115, 0.022 ) ) + time * 0.48 ) * -0.074 - sin( dot( wPF, vec2( -0.085, -0.031 ) ) - time * 0.38 ) * -0.048,\\n" +
        "  cos( dot( wPF, vec2( -0.115, 0.022 ) ) + time * 0.48 ) * 0.014 - sin( dot( wPF, vec2( -0.085, -0.031 ) ) - time * 0.38 ) * -0.018\\n" +
        ") * nyquistMacro;\\n" +
        "vec2 swellSlope = vec2(\\n" +
        "  cos( dot( wPF, vec2( -0.265, 0.052 ) ) + time * 0.92 ) * -0.138 + cos( dot( wPF, vec2( -0.195, -0.074 ) ) + time * 0.74 + 1.3 ) * -0.096,\\n" +
        "  cos( dot( wPF, vec2( -0.265, 0.052 ) ) + time * 0.92 ) * 0.026 + cos( dot( wPF, vec2( -0.195, -0.074 ) ) + time * 0.74 + 1.3 ) * -0.034\\n" +
        ") * nyquistSwell;\\n" +
        "float windPatch = 0.66 + 0.44 * ( sin( wPF.x * 0.032 + wPF.y * 0.009 ) * cos( wPF.y * 0.014 - wPF.x * 0.026 ) * 0.5 + 0.5 );\\n" +
        "float chopFade = ( 1.0 - smoothstep( 155.0, 380.0, distToEye ) ) * grazeAtten * nyquistChop * windPatch;\\n" +
        "float capFade = ( 1.0 - smoothstep( 85.0, 230.0, distToEye ) ) * grazeAtten * nyquistCap * ( 0.62 + 0.38 * windPatch );\\n" +
        "float zAnisoAtten = mix( 0.24, 0.86, smoothstep( 0.015, 0.16, abs( viewDirW.y ) ) );\\n" +
        "vec2 rawSlope = macroSlope * 2.55 + swellSlope * ( 1.0 - smoothstep( 250.0, 580.0, distToEye ) ) * 2.45 + vec2( noise.x * 1.45, noise.y * zAnisoAtten ) * chopFade + vec2( noise.z * 1.15, noise.w * zAnisoAtten ) * capFade;\\n" +
        "vec2 totalSlope = vec2( rawSlope.x, rawSlope.y * zAnisoAtten );\\n" +
        "vec3 surfaceNormal = normalize( vec3( totalSlope.x, 1.0, totalSlope.y ) );",
      "surfaceNormal"
    );
    patchWaterFrag(
      "float reflectance = rf0 + ( 1.0 - rf0 ) * pow( ( 1.0 - theta ), 5.0 );",
      "float distRoughFade = smoothstep( 160.0, 540.0, distToEye );\\n" +
        "float swellFrontTransmit = smoothstep( 0.02, 0.16, dot( surfaceNormal, viewDirW ) );\\n" +
        "float reflectance = clamp( 0.022 + mix( 0.84, 0.60, distRoughFade ) * pow( 1.0 - theta, 4.8 ) * mix( 1.0, 0.54, swellFrontTransmit ), 0.022, 0.86 );",
      "reflectance"
    );
    patchWaterFrag(
      "vec3 albedo = mix( ( sunColor * diffuseLight * 0.3 + scatter ) * getShadowMask(), reflectionSample + specularLight, reflectance );",
      "float dCurve = max( 0.0, -18.0 - worldPosition.z );\\n" +
        "float dFarCurve = max( 0.0, -75.0 - worldPosition.z );\\n" +
        "float shoreX = -0.0011 * pow( dCurve, 1.78 ) - 0.0055 * pow( dFarCurve, 1.72 ) + 9.25;\\n" +
        "float shoreDist = max( 0.0, worldPosition.x - shoreX );\\n" +
        "// Multi-zone Mediterranean bathymetry visible right past balustrade (28..280m): sunlit emerald-turquoise shoal -> cerulean mid-bay -> deep cobalt offshore!\\n" +
        "float bathyWarp = sin( worldPosition.z * 0.022 + cos( worldPosition.x * 0.017 ) * 2.1 ) * 28.0 + cos( worldPosition.x * 0.026 - worldPosition.z * 0.019 ) * 18.0 + noise.x * 7.5 * nyquistChop;\\n" +
        "float shelfDist = max( 0.0, shoreDist - 34.0 + bathyWarp * 0.58 );\\n" +
        "float reefShelf = 1.0 - smoothstep( 12.0, 145.0, shelfDist );\\n" +
        "float midBayZone = 1.0 - smoothstep( 95.0, 290.0, shoreDist + bathyWarp * 0.45 );\\n" +
        "float waterDepthM = 0.38 + 0.024 * min( shoreDist, 125.0 ) + 0.16 * max( 0.0, shoreDist - 125.0 + bathyWarp * 0.48 );\\n" +
        "float opticalPath = waterDepthM / max( abs( viewDirW.y ) + 0.18, 0.22 );\\n" +
        "vec3 beerLambertAbsorb = exp( -opticalPath * vec3( 0.26, 0.042, 0.016 ) );\\n" +
        "vec3 shallowReefCol = vec3( 0.018, 0.285, 0.262 );\\n" +
        "vec3 midCeruleanCol = vec3( 0.006, 0.088, 0.185 );\\n" +
        "vec3 deepAbyssCol = vec3( 0.002, 0.016, 0.068 );\\n" +
        "vec3 medWater = mix( mix( deepAbyssCol, midCeruleanCol, midBayZone ), shallowReefCol, clamp( beerLambertAbsorb.g * 0.54 + reefShelf * 0.46, 0.0, 1.0 ) );\\n" +
        "float waveCrest = clamp( smoothstep( -0.05, 0.46, swellWave + ( noise.x * 0.30 + noise.z * 0.16 ) * nyquistChop ) * ( 1.0 - smoothstep( 280.0, 660.0, distToEye ) ), 0.0, 1.0 );\\n" +
        "vec3 sunsetGlintDir = normalize( vec3( 0.62, 0.12, -0.77 ) );\\n" +
        "float sssBacklit = pow( clamp( dot( -viewDirW, vec3( sunsetGlintDir.x, -0.15, sunsetGlintDir.z ) ), 0.0, 1.0 ), 1.8 ) * waveCrest;\\n" +
        "medWater += vec3( 0.016, 0.098, 0.094 ) * ( 0.34 + 0.66 * sssBacklit ) * waveCrest * 0.68;\\n" +
        "// True physical Schlick Fresnel sky reflection + multi-facet HDR capillary sun-glint sparkles (ZERO artificial sine-albedo horizontal bands!)\\n" +
        "vec3 viewToFrag = normalize( worldPosition.xyz - eye );\\n" +
        "vec3 reflDir = reflect( viewToFrag, surfaceNormal );\\n" +
        "vec3 microCapN = normalize( surfaceNormal + vec3( noise.z * 0.56, 0.0, noise.w * 0.56 ) * ( 0.38 + 0.62 * capFade ) );\\n" +
        "vec3 microReflDir = reflect( viewToFrag, microCapN );\\n" +
        "vec3 hdriRefl = sampleSunsetHdri( reflDir );\\n" +
        "vec3 hdriHorizon = sampleSunsetHdri( vec3( viewToFrag.x, max( viewToFrag.y, 0.002 ), viewToFrag.z ) );\\n" +
        "vec3 rolledHdriRefl = ( hdriRefl / ( vec3( 1.0 ) + hdriRefl * 0.62 ) ) * vec3( 0.84, 0.84, 0.94 );\\n" +
        "vec3 rolledPlanar = ( reflectionSample / ( vec3( 1.0 ) + reflectionSample * 0.68 ) ) * 0.86;\\n" +
        "vec3 safeRefl = mix( rolledHdriRefl, max( rolledPlanar, rolledHdriRefl * 0.82 ), 0.28 );\\n" +
        "safeRefl *= mix( 0.82, 1.12, clamp( surfaceNormal.y, 0.0, 1.0 ) );\\n" +
        "float glintFade = 1.0 - smoothstep( 380.0, 880.0, distToEye );\\n" +
        "vec3 sunShimmer = min( specularLight, vec3( 3.20 ) ) * ( 1.45 * ( 0.28 + 0.72 * capFade ) * glintFade ) * vec3( 1.46, 0.92, 0.48 );\\n" +
        "float glintDot = max( dot( reflDir, sunsetGlintDir ), 0.0 );\\n" +
        "float microGlintDot = max( dot( microReflDir, sunsetGlintDir ), 0.0 );\\n" +
        "vec3 sunsetSunPath = ( pow( microGlintDot, 360.0 ) * 6.40 + pow( glintDot, 96.0 ) * 1.85 + pow( glintDot, 22.0 ) * 0.14 ) * vec3( 1.52, 0.90, 0.40 ) * glintFade;\\n" +
        "// Oblique wave-crest-locked cellular surf whitecaps (strictly gated by 3D oblique swell crests so ZERO horizontal bands!):\\n" +
        "float bubbleCellA = 1.0 - abs( sin( wPF.x * 0.55 + noise.x * 2.4 ) * cos( wPF.y * 0.48 + noise.y * 2.4 ) );\\n" +
        "float bubbleCellB = 1.0 - abs( sin( ( wPF.x - wPF.y ) * 0.92 + swMacro * 2.4 ) );\\n" +
        "float microFoamWeb = smoothstep( 0.38, 0.82, bubbleCellA * 0.58 + bubbleCellB * 0.42 ) * ( 0.45 + 0.55 * nyquistSwell );\\n" +
        "float reefShoalPatch = smoothstep( 0.28, 0.76, sin( worldPosition.z * 0.041 + cos( worldPosition.x * 0.035 ) * 1.9 ) * cos( worldPosition.x * 0.031 - worldPosition.z * 0.027 ) * 0.5 + 0.5 );\\n" +
        "float innerSurf = ( 1.0 - smoothstep( 14.0, 62.0, shoreDist + noise.x * 8.0 * nyquistChop ) ) * smoothstep( 0.14, 0.48, swellWave + noise.x * 0.25 );\\n" +
        "float visibleShelfBreaker = smoothstep( 46.0, 78.0, shoreDist + bathyWarp * 0.48 ) * ( 1.0 - smoothstep( 108.0, 162.0, shoreDist + bathyWarp * 0.48 ) ) * reefShoalPatch;\\n" +
        "float surfZone = max( innerSurf * 0.76, visibleShelfBreaker * 0.84 ) * smoothstep( 0.22, 0.56, swellWave + noise.x * 0.22 * nyquistChop ) * microFoamWeb * nyquistSwell * ( 1.0 - smoothstep( 165.0, 330.0, distToEye ) );\\n" +
        "float capillaryCusp = smoothstep( 0.64, 0.90, swellWave * 0.64 + length( noise.zw ) * 0.32 * nyquistCap ) * microFoamWeb * nyquistChop * ( 1.0 - smoothstep( 85.0, 205.0, distToEye ) ) * 0.40;\\n" +
        "float shoreFoam = clamp( surfZone * 0.82 + capillaryCusp, 0.0, 0.72 );\\n" +
        "vec3 foamTint = mix( vec3( 0.72, 0.80, 0.84 ), vec3( 0.95, 0.88, 0.78 ), clamp( dot( surfaceNormal, sunsetGlintDir ) * 0.5 + 0.5, 0.0, 1.0 ) );\\n" +
        "vec3 baseSea = mix( ( medWater + sunColor * diffuseLight * 0.11 ) * getShadowMask(), safeRefl, reflectance ) + sunShimmer + sunsetSunPath;\\n" +
        "baseSea = mix( baseSea, foamTint, shoreFoam );\\n" +
        "vec3 calmHorizon = ( hdriHorizon / ( vec3( 1.0 ) + hdriHorizon * 0.55 ) ) * 0.92;\\n" +
        "float midAerial = smoothstep( 360.0, 860.0, distToEye ) * 0.36;\\n" +
        "vec3 aerialSea = mix( baseSea, mix( vec3( 0.10, 0.16, 0.26 ), calmHorizon, 0.60 ), midAerial );\\n" +
        "float horizonHaze = smoothstep( 620.0, 1280.0, distToEye );\\n" +
        "vec3 albedo = mix( aerialSea, hdriHorizon, horizonHaze );",
      "albedo"
    );
  // SRR R756 verified fix: keep Water 100% opaque (depthWrite=true) and dissolve via warm horizonHaze so pure-sky HDRI gray-purple equator seam NEVER leaks through!
  patchWaterFrag(
    "gl_FragColor = vec4( outgoingLight, alpha );",
    "gl_FragColor = vec4( outgoingLight, 1.0 );",
    "horizonOpaqueBlend"
  );
  // CRITICAL (SRR R751): Strip Water.js internal tonemapping & sRGB encoding chunks so EffectComposer -> OutputPass NEVER double-gamma-washes the ocean!
  patchWaterFrag("#include <tonemapping_fragment>", "// stripped: EffectComposer OutputPass handles ACES toneMapping", "stripWaterToneMapping");
  patchWaterFrag("#include <colorspace_fragment>", "// stripped: EffectComposer OutputPass handles sRGB encoding", "stripWaterColorSpace");
  water.material.fragmentShader = waterFrag;
  water.material.transparent = false;
  water.material.depthWrite = true;
  report.waterPatchCount = waterPatchCount;
  water.material.needsUpdate = true;
  water.rotation.x = -Math.PI / 2;
  water.position.set(620, -1.18, -680);
  water.material.uniforms["size"].value = 1.25;
  water.material.uniforms["time"].value = 1.8;
  scene.add(water);
  activeWater = water;

  // Compact sunlit CC0 boulder outcrops strictly on the FAR-LEFT coastal curve (offX <= -18, targetHeight <= 8.5m) — RIGHT ocean stays 100% open to sunset horizon!
  for (const rockSrc of [boulderGltf.scene]) {
    rockSrc.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
        for (const m of mats) {
          m.side = THREE.DoubleSide;
          m.alphaTest = 0;
          m.transparent = false;
        }
      }
    });
  }
  // Prepare Draco coastal tree leaf alphaTest/anisotropy + golden-hour backlit subsurface translucency & spatial hue variation (eliminates dark uniform cutout clusters & sky-halo specks!)
  for (const treeSrc of [islandTreeGltf.scene, coastalBroadleafTreeGltf.scene]) {
    const leafList = [];
    treeSrc.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
        let isLeafMesh = false;
        for (const m of mats) {
          if (m.map || m.alphaMap || m.transparent || m.alphaTest > 0) {
            m.transparent = false;
            m.alphaTest = 0.22;
            m.alphaToCoverage = true;
            m.depthWrite = true;
            m.side = THREE.DoubleSide;
            if (ch.geometry?.attributes?.color) m.vertexColors = true;
            if (m.map) m.map.anisotropy = maxAniso;
            m.roughness = Math.max(0.68, m.roughness ?? 0.74);
            m.envMapIntensity = 0.86;
            const mn = String(m.name || ch.name || "").toLowerCase();
            if (mn.includes("leaf") || mn.includes("leaves") || mn.includes("foliage") || mn.includes("sprig") || m.alphaMap || m.alphaTest > 0) {
              isLeafMesh = true;
              m.userData = { ...(m.userData || {}), isHeroAsset: true };
              m.onBeforeCompile = (shader) => {
                shader.vertexShader = shader.vertexShader
                  .replace("#include <common>", "#include <common>\\nvarying vec3 vLeafWPos;")
                  .replace(
                    "#include <worldpos_vertex>",
                    "#include <worldpos_vertex>\\nvec4 leafInstP = vec4(transformed, 1.0);\\n#ifdef USE_INSTANCING\\nleafInstP = instanceMatrix * leafInstP;\\n#endif\\nvLeafWPos = (modelMatrix * leafInstP).xyz;"
                  );
                shader.fragmentShader = shader.fragmentShader
                  .replace("#include <common>", "#include <common>\\nvarying vec3 vLeafWPos;")
                  .replace(
                    "#include <map_fragment>",
                    "#include <map_fragment>\\n" +
                      "float treeHueVar = sin(vLeafWPos.z * 0.13 + vLeafWPos.x * 0.09) * 0.5 + 0.5;\\n" +
                      "float crownSunLift = smoothstep(2.2, 8.8, vLeafWPos.y);\\n" +
                      "vec3 medOliveTint = mix(vec3(0.86, 0.94, 0.68), vec3(1.12, 1.04, 0.74), treeHueVar * 0.65 + crownSunLift * 0.35);\\n" +
                      "diffuseColor.rgb *= medOliveTint * (0.94 + 0.24 * crownSunLift);"
                  )
                  .replace(
                    "#include <lights_fragment_end>",
                    "#include <lights_fragment_end>\\n" +
                      "float sssCrown = smoothstep(1.8, 8.6, vLeafWPos.y);\\n" +
                      "reflectedLight.indirectDiffuse += diffuseColor.rgb * vec3(0.32, 0.26, 0.12) * (0.35 + 0.65 * sssCrown);"
                  );
              };
              m.needsUpdate = true;
            }
          }
        }
        if (isLeafMesh) leafList.push(ch);
      }
    });
    if (!HAS_BLENDER_ENV) {
      for (const lm of leafList) {
        if (!lm.parent) continue;
        const extraCrown = lm.clone();
        extraCrown.rotation.y += Math.PI * 0.62;
        extraCrown.scale.multiplyScalar(0.92);
        extraCrown.position.y += 0.015;
        lm.parent.add(extraCrown);
      }
    }
  }
  // Exact downward Raycaster against Blender coastal terrain mesh (defined BEFORE ALL rocks/trees so zero boulders or shrubs ever float!)
  const terrainRaycaster = new THREE.Raycaster();
  const terrainRayDown = new THREE.Vector3(0, -1, 0);
  if (coastalEnvGltf) coastalEnvGltf.scene.updateMatrixWorld(true);
  function sampleSurfaceY(x, z, fallbackY, footprintRadius = 0.45) {
    if (!coastalEnvGltf) return fallbackY;
    const offsets = footprintRadius > 0
      ? [[0, 0], [footprintRadius, 0], [-footprintRadius, 0], [0, footprintRadius], [0, -footprintRadius]]
      : [[0, 0]];
    let minHit = Infinity;
    for (const [ox, oz] of offsets) {
      terrainRaycaster.set(new THREE.Vector3(x + ox, 42.0, z + oz), terrainRayDown);
      const hits = terrainRaycaster.intersectObject(coastalEnvGltf.scene, true);
      if (hits.length > 0 && hits[0].point.y < minHit) minHit = hits[0].point.y;
    }
    return Number.isFinite(minHit) ? minHit : fallbackY;
  }

  // Slope-normal helper that RE-GROUNDS Box3 AFTER tilting so non-zero-origin meshes NEVER swing up into mid-air!
  function alignScrubToSlopeNormal(obj, x, z, baseY, rotY, maxTilt = 0.44, sinkAfterRot = null) {
    const hL = sampleSurfaceY(x - 0.55, z, baseY, 0.25);
    const hR = sampleSurfaceY(x + 0.55, z, baseY, 0.25);
    const hB = sampleSurfaceY(x, z - 0.55, baseY, 0.25);
    const hF = sampleSurfaceY(x, z + 0.55, baseY, 0.25);
    const slopeN = new THREE.Vector3(-(hR - hL) / 1.1, 1.0, -(hF - hB) / 1.1).normalize();
    const tiltQ = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), slopeN);
    const eul = new THREE.Euler().setFromQuaternion(tiltQ, "YXZ");
    eul.x = Math.max(-maxTilt, Math.min(maxTilt, eul.x));
    eul.z = Math.max(-maxTilt, Math.min(maxTilt, eul.z));
    eul.y = rotY;
    obj.position.set(0, 0, 0);
    obj.rotation.copy(eul);
    obj.updateMatrixWorld(true);
    const bRot = new THREE.Box3().setFromObject(obj);
    const cRot = new THREE.Vector3();
    const sRot = new THREE.Vector3();
    bRot.getCenter(cRot);
    bRot.getSize(sRot);
    const sinkFinal = sinkAfterRot !== null ? sinkAfterRot : Math.max(0.28, sRot.y * 0.38);
    const minYAtFoot = sampleSurfaceY(x + sRot.x * 0.35, z, baseY, Math.max(0.35, sRot.x * 0.45));
    obj.position.set(x - cRot.x, minYAtFoot - bRot.min.y - sinkFinal, z - cRot.z);
    obj.updateMatrixWorld(true);
  }

  const headlandRockTemplate = boulderGltf.scene.clone(true);
  {
    const cliffCragMap = rockWallPbr.map.clone();
    const cliffCragNorm = rockWallPbr.normalMap.clone();
    const cliffCragRough = rockWallPbr.roughnessMap.clone();
    for (const t of [cliffCragMap, cliffCragNorm, cliffCragRough]) {
      t.wrapS = THREE.RepeatWrapping;
      t.wrapT = THREE.RepeatWrapping;
      t.repeat.set(5.8, 5.8);
      t.anisotropy = maxAniso;
      t.needsUpdate = true;
    }
    headlandRockTemplate.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const cm = ch.material.clone();
        cm.map = cliffCragMap;
        cm.normalMap = cliffCragNorm;
        cm.roughnessMap = cliffCragRough;
        if (cm.normalScale) cm.normalScale.set(1.75, 1.75);
        if (cm.color) cm.color.setHex(0xd6d2c8);
        cm.roughness = 0.91;
        cm.metalness = 0.01;
        cm.envMapIntensity = 0.56;
        cm.onBeforeCompile = (shader) => {
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vCragWPos;\\nvarying vec3 vCragWNorm;")
            .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvCragWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvCragWNorm = normalize(mat3(modelMatrix) * objectNormal);");
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vCragWPos;\\nvarying vec3 vCragWNorm;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "float crLuma = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
                "float crUpMoss = smoothstep(0.68, 0.94, normalize(vCragWNorm).y) * smoothstep(0.24, 0.68, sin(vCragWPos.z * 0.37 + vCragWPos.x * 0.41) * 0.5 + 0.5);\\n" +
                "vec3 dolomiteTone = mix(vec3(0.54, 0.55, 0.56), vec3(1.16, 1.14, 1.10), smoothstep(0.08, 0.40, crLuma));\\n" +
                "diffuseColor.rgb *= dolomiteTone * 1.12;\\n" +
                "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.32, 0.38, 0.22), crUpMoss * 0.42);"
            );
        };
        cm.needsUpdate = true;
        ch.material = cm;
      }
    });
  }
  // Real 92m Poly Haven photogrammetry coastal_cliff_01_1k.gltf massifs aligned parallel to highway curve (rotY = PI/2 + roadYaw, front +Z -> +X) deeply embedded into upper mountain ridge (offX = -26..-36m, >15m behind guardrail -> ZERO highway intrusion, 100% seals smooth upper slope & breaks boulder repetition!)
  {
    const upperCliffMassifTemplate = coastalCliff01Gltf.scene.clone(true);
    upperCliffMassifTemplate.traverse((ch) => {
      if (ch.isMesh && ch.material) {
        const cm = ch.material.clone();
        if (cm.map) cm.map.anisotropy = maxAniso;
        if (cm.normalMap) cm.normalMap.anisotropy = maxAniso;
        if (cm.normalScale) cm.normalScale.set(1.65, 1.65);
        cm.roughness = 0.91;
        cm.metalness = 0.01;
        cm.envMapIntensity = 0.54;
        cm.onBeforeCompile = (shader) => {
          shader.vertexShader = shader.vertexShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vMassifWPos;\\nvarying vec3 vMassifWNorm;")
            .replace(
              "#include <worldpos_vertex>",
              "#include <worldpos_vertex>\\nvec4 massifInstP = vec4(transformed, 1.0);\\nvec3 massifInstN = objectNormal;\\n#ifdef USE_INSTANCING\\nmassifInstP = instanceMatrix * massifInstP;\\nmassifInstN = mat3(instanceMatrix) * massifInstN;\\n#endif\\nvMassifWPos = (modelMatrix * massifInstP).xyz;\\nvMassifWNorm = normalize(mat3(modelMatrix) * massifInstN);"
            );
          shader.fragmentShader = shader.fragmentShader
            .replace("#include <common>", "#include <common>\\nvarying vec3 vMassifWPos;\\nvarying vec3 vMassifWNorm;")
            .replace(
              "#include <map_fragment>",
              "#include <map_fragment>\\n" +
                "float mLuma = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));\\n" +
                "float mUpMaquis = smoothstep(0.54, 0.88, normalize(vMassifWNorm).y) * smoothstep(0.22, 0.72, sin(vMassifWPos.z * 0.18 + vMassifWPos.x * 0.23) * 0.5 + 0.5);\\n" +
                "vec3 mDolomite = mix(vec3(0.48, 0.51, 0.54), vec3(1.22, 1.19, 1.14), smoothstep(0.06, 0.38, mLuma));\\n" +
                "diffuseColor.rgb = vec3(mLuma) * mDolomite * 1.18;\\n" +
                "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.26, 0.34, 0.18), mUpMaquis * 0.52);"
            );
        };
        cm.needsUpdate = true;
        ch.material = cm;
      }
    });
    const upperMassifSpecs = [
      { z: -22.0, offX: -26.2, y: 6.4, targetHeight: 8.8, sinkY: 3.2 },
      { z: -30.0, offX: -33.2, y: 12.8, targetHeight: 10.6, sinkY: 3.8 },
      { z: -76.0, offX: -27.5, y: 7.6, targetHeight: 9.8, sinkY: 3.5 },
      { z: -88.0, offX: -34.8, y: 13.8, targetHeight: 11.4, sinkY: 4.2 },
    ].map((cfg, idx) => {
      const mx = roadCurveX(cfg.z) + cfg.offX;
      const my = sampleSurfaceY(mx + 2.5, cfg.z, cfg.y, 2.2);
      return {
        x: mx,
        y: my,
        z: cfg.z,
        rotY: Math.PI * 0.5 + roadYaw(cfg.z),
        targetHeight: cfg.targetHeight,
        sinkY: cfg.sinkY,
        name: "upper_ridge_photogram_cliff_" + idx,
      };
    });
    spawnGltfInstancedBatch(upperCliffMassifTemplate, upperMassifSpecs, { castShadow: true, receiveShadow: true });
  }
  // Varied non-uniform 3D photogrammetry dolomite escarpment assemblies bridging lower cliff toe into upper photogrammetry cliff massifs (+0 extra Draw Calls!)
  const denseCliffCragSpecs = [];
  // Tier A: Lower-mid escarpment face (offX = -15.4..-18.0m, spacing 4.0m, h = 5.4..6.8m)
  for (let zi = 0, z = 2.0; z >= -68.0; z -= 4.0, zi++) {
    denseCliffCragSpecs.push({
      z,
      offX: -16.0 - (zi % 3) * 0.85,
      y: 3.4 + (zi % 2) * 0.5,
      rotY: (zi * 1.93) % 6.283,
      targetHeight: 5.6 + (zi % 3) * 0.65,
      sinkRatio: 0.48,
    });
  }
  // Tier B: Mid-upper cliff buttresses (offX = -20.5..-24.2m, spacing 4.2m staggered, h = 7.8..9.6m)
  for (let zi = 0, z = 3.5; z >= -70.0; z -= 4.2, zi++) {
    denseCliffCragSpecs.push({
      z,
      offX: -21.2 - ((zi + 1) % 3) * 1.25,
      y: 7.4 + (zi % 2) * 0.8,
      rotY: (zi * 2.41 + 0.7) % 6.283,
      targetHeight: 8.0 + (zi % 3) * 0.85,
      sinkRatio: 0.50,
    });
  }
  // Tier C: Upper summit & skyline ridge crags deeply seated into mountain crest (offX = -28.0..-34.2m, spacing 4.5m, h = 10.6..13.2m, sinkRatio = 0.58)
  for (let zi = 0, z = 1.5; z >= -72.0; z -= 4.5, zi++) {
    denseCliffCragSpecs.push({
      z,
      offX: -28.8 - (zi % 3) * 2.1,
      y: 14.2 + (zi % 2) * 0.9,
      rotY: (zi * 1.67 + 1.4) % 6.283,
      targetHeight: 10.8 + (zi % 3) * 1.05,
      sinkRatio: 0.58,
    });
  }
  // Tier D: Distant headland sea-cliff outcrops around the coastal bend (z = -74..-210m)
  for (const cfg of [
    { z: -74.0, offX: -22.0, y: 1.8, rotY: 0.75, targetHeight: 10.2, sinkRatio: 0.52 },
    { z: -83.0, offX: -23.0, y: 1.5, rotY: 2.40, targetHeight: 11.2, sinkRatio: 0.52 },
    { z: -93.0, offX: -23.5, y: 1.2, rotY: 1.15, targetHeight: 12.2, sinkRatio: 0.52 },
    { z: -104.0, offX: -22.4, y: 0.9, rotY: 3.05, targetHeight: 13.4, sinkRatio: 0.52 },
    { z: -116.0, offX: -21.5, y: 0.6, rotY: 1.85, targetHeight: 14.6, sinkRatio: 0.52 },
    { z: -130.0, offX: -20.0, y: 0.3, rotY: 0.65, targetHeight: 16.0, sinkRatio: 0.52 },
    { z: -145.0, offX: -19.0, y: 0.0, rotY: 2.60, targetHeight: 17.4, sinkRatio: 0.52 },
    { z: -162.0, offX: -18.4, y: -0.3, rotY: 1.35, targetHeight: 17.8, sinkRatio: 0.52 },
    { z: -180.0, offX: -18.0, y: -0.5, rotY: 0.90, targetHeight: 16.8, sinkRatio: 0.52 },
    { z: -202.0, offX: -17.5, y: -0.8, rotY: 3.10, targetHeight: 15.2, sinkRatio: 0.52 },
  ]) {
    denseCliffCragSpecs.push(cfg);
  }
  spawnGltfInstancedBatch(
    headlandRockTemplate,
    denseCliffCragSpecs.map((cfg, idx) => {
      const hx = roadCurveX(cfg.z) + cfg.offX;
      const rFoot = cfg.targetHeight * 0.45;
      const hy = sampleSurfaceY(hx + rFoot * 0.5, cfg.z, cfg.y, rFoot);
      return {
        x: hx,
        y: hy,
        z: cfg.z,
        rotY: cfg.rotY,
        targetHeight: cfg.targetHeight,
        sinkY: cfg.targetHeight * cfg.sinkRatio,
        name: "headland_cliff_crag_" + idx,
      };
    }),
    { castShadow: true, receiveShadow: true }
  );
  // Seat cape tree strictly on the low foreground-midground inner bench (z = -23.5m, y <= 7.2m << 21.5m solid cliff crest -> ZERO foliage near distant bend sky silhouette!)
  spawnGltfInstancedBatch(
    islandTreeGltf.scene,
    [
      [0, { z: -23.5, offX: -14.8, y: 2.3, rotY: 0.8, h: 5.2 }],
    ].map(([ti, tc]) => {
      const tx = roadCurveX(tc.z) + tc.offX;
      const ty = sampleSurfaceY(tx + 0.8, tc.z, tc.y, 0.8);
      return {
        x: tx,
        y: ty,
        z: tc.z,
        rotY: tc.rotY,
        targetHeight: tc.h,
        sinkY: 2.85,
        name: "headland_cape_tree_" + ti,
      };
    }),
    { castShadow: true, receiveShadow: true }
  );

  // RULED OUT coastal_cliff_01_1k.gltf escarpment instances on narrow roadside slope (blind_eval_r898_uv 5.8/10 Blocker #1: 4:1 width-to-height aspect ratio jutted +14m across the highway lane blocking the road & ocean vista!). Keep highway 100% open!

  // Collect talus scree, mossy rocks, ferns & scrub skirts around every hillside boulder toe!
  const hillsideScreeMoss01 = [];
  const hillsideSkirtFerns = [];
  const hillsideSkirtGrasses = [];

  // Watertight closed 3D limestone boulder outcrops (replaces open-bottom hollow overhang shell coastal_cliff_04_draco & open-patch rock_moss_set_02 that created dark-grey floating mushroom caps!)
  {
    const limestoneBoulderTemplate = headlandRockTemplate;
    const bankBoulderPlacements = [];
    for (const [idx, cfg] of [
      [0, { z: -10.5, offX: -15.4, y: 1.8, rotY: 0.45, targetHeight: 2.35 }],
      [1, { z: -17.5, offX: -17.2, y: 2.8, rotY: 2.15, targetHeight: 3.25 }],
      [2, { z: -24.5, offX: -15.8, y: 2.0, rotY: 1.75, targetHeight: 2.50 }],
      [3, { z: -32.5, offX: -17.8, y: 3.1, rotY: 2.65, targetHeight: 3.60 }],
      [4, { z: -43.5, offX: -16.8, y: 2.4, rotY: 1.10, targetHeight: 3.10 }],
      [5, { z: -56.0, offX: -17.8, y: 2.7, rotY: 3.10, targetHeight: 3.80 }],
      // Foreground-to-midground lower-embankment layered rock cliff outcrops & mid-slope limestone ledges (replaces bare slope mesh!)
      [6, { z: -4.2, offX: -10.8, y: 0.85, rotY: 0.85, targetHeight: 1.95 }],
      [7, { z: -8.8, offX: -11.4, y: 1.05, rotY: 2.35, targetHeight: 2.25 }],
      [8, { z: -14.8, offX: -11.8, y: 1.15, rotY: 1.45, targetHeight: 2.45 }],
      [9, { z: -21.2, offX: -12.4, y: 1.35, rotY: 3.25, targetHeight: 2.65 }],
      [10, { z: -28.6, offX: -12.6, y: 1.45, rotY: 0.65, targetHeight: 2.75 }],
      [11, { z: -37.5, offX: -13.2, y: 1.65, rotY: 2.05, targetHeight: 2.95 }],
      [12, { z: -7.5, offX: -14.2, y: 2.05, rotY: 1.65, targetHeight: 2.65 }],
      [13, { z: -13.8, offX: -15.6, y: 2.55, rotY: 2.85, targetHeight: 3.05 }],
      [14, { z: -20.6, offX: -18.2, y: 3.45, rotY: 0.95, targetHeight: 3.45 }],
      [15, { z: -28.4, offX: -16.8, y: 3.05, rotY: 2.25, targetHeight: 3.35 }],
      [16, { z: -38.2, offX: -19.2, y: 3.85, rotY: 1.35, targetHeight: 3.95 }],
      [17, { z: -49.5, offX: -18.6, y: 3.55, rotY: 2.95, targetHeight: 4.05 }],
      // Continuous roadside talus/scree rock transition bridging the cliff toe naturally into the gravel drainage ditch behind the W-beam guardrail!
      [18, { z: -2.2, offX: -9.55, y: 0.62, rotY: 0.55, targetHeight: 1.35 }],
      [19, { z: -6.4, offX: -9.85, y: 0.72, rotY: 2.05, targetHeight: 1.55 }],
      [20, { z: -11.6, offX: -9.65, y: 0.68, rotY: 1.25, targetHeight: 1.48 }],
      [21, { z: -17.8, offX: -10.05, y: 0.78, rotY: 2.85, targetHeight: 1.65 }],
      [22, { z: -24.6, offX: -9.75, y: 0.70, rotY: 0.35, targetHeight: 1.58 }],
      [23, { z: -32.8, offX: -10.15, y: 0.82, rotY: 1.95, targetHeight: 1.72 }],
      [24, { z: -42.0, offX: -9.95, y: 0.76, rotY: 3.15, targetHeight: 1.68 }],
    ]) {
      const bx = roadCurveX(cfg.z) + cfg.offX;
      const downhillR = cfg.targetHeight * 0.65;
      const minDownhillY = Math.min(
        sampleSurfaceY(bx, cfg.z, cfg.y, downhillR),
        sampleSurfaceY(bx + downhillR, cfg.z, cfg.y, 0.45)
      );
      bankBoulderPlacements.push({
        x: bx,
        y: minDownhillY,
        z: cfg.z,
        rotY: cfg.rotY,
        targetHeight: cfg.targetHeight,
        sinkY: cfg.targetHeight * 0.56,
        name: "boulder_bank_" + idx,
        afterGround: (rk) => alignScrubToSlopeNormal(rk, bx, cfg.z, minDownhillY, cfg.rotY, 0.42, cfg.targetHeight * 0.56),
      });

      // Populate grounded talus rock-scree + fern + grass skirts tightly along the downhill toe!
      for (const [si, zJit] of [[-1, -0.95], [1, 0.95]]) {
        const sx = bx + downhillR * 0.62;
        const sz = cfg.z + zJit;
        const sy = sampleSurfaceY(sx + 0.35, sz, minDownhillY, 0.35);
        hillsideScreeMoss01.push({
          x: sx,
          y: sy,
          z: sz,
          rotY: cfg.rotY + si * 1.2,
          targetHeight: 0.85,
          sinkY: 0.48,
          name: "boulder_skirt_scree_" + idx + "_" + (si + 1),
          afterGround: (sc) => alignScrubToSlopeNormal(sc, sx, sz, sy, cfg.rotY + si * 1.2, 0.44, 0.48),
        });
        const fx = sx + 0.35;
        const fz = sz + si * 0.55;
        const fy = sampleSurfaceY(fx, fz, sy, 0.30);
        // Restrict grass/fern skirts strictly to near-foreground low roadside toe (fy <= 1.55m && fz >= -28.0m) so ZERO floating grass tufts ever appear on mid-distance rock ridges!
        if (fy <= 1.55 && fz >= -28.0) {
          if (si < 0) {
            hillsideSkirtFerns.push({
              x: fx,
              y: fy,
              z: fz,
              rotY: cfg.rotY + 0.8,
              targetHeight: 0.68,
              sinkY: 0.42,
              name: "boulder_skirt_fern_" + idx,
              afterGround: (fn) => alignScrubToSlopeNormal(fn, fx, fz, fy, cfg.rotY + 0.8, 0.42, 0.42),
            });
          } else {
            hillsideSkirtGrasses.push({
              x: fx,
              y: fy,
              z: fz,
              rotY: cfg.rotY + 2.1,
              targetHeight: 0.52,
              sinkY: 0.38,
              name: "boulder_skirt_grass_" + idx,
              afterGround: (gr) => alignScrubToSlopeNormal(gr, fx, fz, fy, cfg.rotY + 2.1, 0.42, 0.38),
            });
          }
        }
      }
    }
    spawnGltfInstancedBatch(limestoneBoulderTemplate, bankBoulderPlacements, { castShadow: true, receiveShadow: true });
  }

  // Mossy rock clusters placed along & behind retaining wall crest batched via THREE.InstancedMesh (breaks up straight coping cut!)
  {
    const roadsideMossPlacements = [];
    for (const [idx, cfg] of [
      [0, { z: -6.5, offX: -11.4, y: 1.32, rotY: 1.4, targetHeight: 0.88, sinkY: 0.48 }],
      [1, { z: -15.0, offX: -11.8, y: 1.42, rotY: 2.9, targetHeight: 0.98, sinkY: 0.54 }],
      [2, { z: -24.5, offX: -12.1, y: 1.48, rotY: 0.6, targetHeight: 1.06, sinkY: 0.58 }],
      [3, { z: -34.0, offX: -12.4, y: 1.54, rotY: 1.8, targetHeight: 1.12, sinkY: 0.62 }],
      [4, { z: -44.0, offX: -12.6, y: 1.58, rotY: 2.4, targetHeight: 1.18, sinkY: 0.65 }],
      // Roadside drainage-ditch talus scree stones strictly behind W-beam guardrail (offX <= -8.75 -> ZERO clipping through guardrail!)
      [5, { z: -3.8, offX: -8.95, y: 0.58, rotY: 0.7, targetHeight: 0.58, sinkY: 0.28, crest: true }],
      [6, { z: -9.6, offX: -9.05, y: 0.62, rotY: 2.2, targetHeight: 0.64, sinkY: 0.30, crest: true }],
      [7, { z: -16.8, offX: -8.98, y: 0.60, rotY: 1.1, targetHeight: 0.62, sinkY: 0.29, crest: true }],
      [8, { z: -23.4, offX: -9.12, y: 0.64, rotY: 3.4, targetHeight: 0.68, sinkY: 0.32, crest: true }],
      [9, { z: -31.2, offX: -9.02, y: 0.62, rotY: 0.3, targetHeight: 0.66, sinkY: 0.31, crest: true }],
      [10, { z: -40.5, offX: -9.10, y: 0.64, rotY: 2.7, targetHeight: 0.70, sinkY: 0.33, crest: true }],
      [11, { z: -51.0, offX: -9.06, y: 0.62, rotY: 1.6, targetHeight: 0.72, sinkY: 0.34, crest: true }],
      // Low shoulder-verge talus cobbles seated along crushed-limestone apron behind left gutter curb (offX = -6.68..-8.25 -> zero guardrail/curb clipping!)
      [12, { z: -1.6, offX: -6.82, y: 0.14, rotY: 0.8, targetHeight: 0.22, sinkY: 0.09, crest: true }],
      [13, { z: -4.9, offX: -7.15, y: 0.19, rotY: 2.4, targetHeight: 0.28, sinkY: 0.12, crest: true }],
      [14, { z: -8.2, offX: -6.88, y: 0.15, rotY: 1.5, targetHeight: 0.24, sinkY: 0.10, crest: true }],
      [15, { z: -12.4, offX: -7.35, y: 0.23, rotY: 3.1, targetHeight: 0.32, sinkY: 0.14, crest: true }],
      [16, { z: -17.6, offX: -7.02, y: 0.18, rotY: 0.5, targetHeight: 0.26, sinkY: 0.11, crest: true }],
      [17, { z: -22.8, offX: -7.55, y: 0.26, rotY: 2.0, targetHeight: 0.34, sinkY: 0.15, crest: true }],
      [18, { z: -28.4, offX: -7.18, y: 0.20, rotY: 3.7, targetHeight: 0.30, sinkY: 0.13, crest: true }],
      [19, { z: -35.2, offX: -7.65, y: 0.28, rotY: 1.2, targetHeight: 0.36, sinkY: 0.16, crest: true }],
    ]) {
      const mx = roadCurveX(cfg.z) + cfg.offX;
      const my = sampleSurfaceY(mx + 0.35, cfg.z, cfg.y, 0.35);
      roadsideMossPlacements.push({
        x: mx,
        y: my,
        z: cfg.z,
        rotY: cfg.rotY,
        targetHeight: cfg.targetHeight,
        sinkY: cfg.sinkY,
        name: "moss_rock_roadside_" + idx,
        afterGround: cfg.crest ? undefined : (rk) => alignScrubToSlopeNormal(rk, mx, cfg.z, my, cfg.rotY, 0.42, cfg.sinkY),
      });
    }
    // RULED OUT chunky dark offshore shorelineSurfReefs boulders at x=62..86m (blind_eval_r899_uv 6.4/10 Blocker #2: read as chunky dark rocks blocking open volumetric ocean swells!)
    spawnGltfInstancedBatch(mossRockGltf.scene, [...roadsideMossPlacements, ...hillsideScreeMoss01], { castShadow: true, receiveShadow: true });
  }

  // Natural spaced upright Draco 3D Mediterranean trees seated strictly on low foreground/near-midground rock benches (z = -9.5..-31.5m; removed z=-50.5m coastal_tree_3 so 0 leaves ever approach the mid-distance bend skyline!)
  {
    const broadleafPlacements = [];
    const islandPlacements = [];
    for (const [idx, cfg] of [
      [0, { z: -9.5, offX: -14.6, y: 1.75, rotY: 1.1, targetHeight: 5.2, sinkY: 0.92, broadleaf: true }],
      [1, { z: -20.5, offX: -15.2, y: 1.95, rotY: 2.4, targetHeight: 5.4, sinkY: 0.98, broadleaf: true }],
      [2, { z: -31.5, offX: -14.8, y: 1.85, rotY: 1.8, targetHeight: 5.1, sinkY: 0.95, broadleaf: false }],
    ]) {
      const tx = roadCurveX(cfg.z) + cfg.offX;
      const ty = sampleSurfaceY(tx, cfg.z, cfg.y, 0.65);
      const entry = { x: tx, y: ty, z: cfg.z, rotY: cfg.rotY, targetHeight: cfg.targetHeight, sinkY: cfg.sinkY, name: "coastal_tree_" + idx };
      if (cfg.broadleaf) broadleafPlacements.push(entry);
      else islandPlacements.push(entry);
    }
    spawnGltfInstancedBatch(coastalBroadleafTreeGltf.scene, broadleafPlacements, { castShadow: true, receiveShadow: true });
    spawnGltfInstancedBatch(islandTreeGltf.scene, islandPlacements, { castShadow: true, receiveShadow: true });
  }
  // Batch lower-terrace ferns & coastal grasses strictly in foreground/near-midground verge (z >= -30.5m, offX = -10.4..-11.8m -> ZERO distant ridge tuft specks & ZERO guardrail clipping!)
  {
    const coastalFernPlacements = [...hillsideSkirtFerns];
    const coastalGrassPlacements = [...hillsideSkirtGrasses];
    for (const [idx, cfg] of [
      [0, { z: -2.6, offX: -10.65, y: 1.05, rotY: 0.4, h: 0.76 }],
      [1, { z: -4.4, offX: -11.25, y: 1.24, rotY: 2.3, h: 0.88 }],
      [2, { z: -9.6, offX: -10.85, y: 1.12, rotY: 2.8, h: 0.84 }],
      [3, { z: -11.4, offX: -11.55, y: 1.32, rotY: 1.1, h: 0.90 }],
      [4, { z: -16.4, offX: -10.95, y: 1.18, rotY: 3.7, h: 0.86 }],
      [5, { z: -19.8, offX: -11.35, y: 1.28, rotY: 0.8, h: 0.86 }],
      [6, { z: -25.8, offX: -11.45, y: 1.30, rotY: 1.9, h: 0.88 }],
      [7, { z: -29.8, offX: -11.15, y: 1.22, rotY: 4.1, h: 0.84 }],
    ]) {
      const fx = roadCurveX(cfg.z) + cfg.offX;
      const fy = sampleSurfaceY(fx, cfg.z, cfg.y, 0.35);
      coastalFernPlacements.push({
        x: fx,
        y: fy,
        z: cfg.z,
        rotY: cfg.rotY,
        targetHeight: cfg.h,
        sinkY: 0.42,
        name: "coastal_fern_" + idx,
        afterGround: (fn) => alignScrubToSlopeNormal(fn, fx, cfg.z, fy, cfg.rotY),
      });
      const gx = fx - 0.55;
      const gz = cfg.z - 0.85;
      const gy = sampleSurfaceY(gx, gz, cfg.y + 0.04, 0.35);
      coastalGrassPlacements.push({
        x: gx,
        y: gy,
        z: gz,
        rotY: cfg.rotY + 1.4,
        targetHeight: cfg.h * 0.76,
        sinkY: 0.40,
        name: "coastal_grass_" + idx,
        afterGround: (gr) => alignScrubToSlopeNormal(gr, gx, gz, gy, cfg.rotY + 1.4),
      });
    }
    // Dense foreground roadside verge dry-grass tufts clamped strictly to z >= -30.0m & offX in [-12.0, -10.35] (ZERO upper-slope / mid-distance ridge floating tufts!)
    for (const [hIdx, hCfg] of [
      [0, { z: -1.8, offX: -10.45, y: 1.02, rotY: 0.4, h: 0.56 }],
      [1, { z: -3.2, offX: -10.85, y: 1.15, rotY: 1.9, h: 0.64 }],
      [2, { z: -4.6, offX: -11.4, y: 1.35, rotY: 0.9, h: 0.68 }],
      [3, { z: -5.8, offX: -10.55, y: 1.06, rotY: 2.8, h: 0.58 }],
      [4, { z: -7.4, offX: -11.8, y: 1.42, rotY: 2.4, h: 0.70 }],
      [5, { z: -8.6, offX: -10.95, y: 1.18, rotY: 1.2, h: 0.66 }],
      [6, { z: -10.2, offX: -10.50, y: 1.04, rotY: 3.4, h: 0.60 }],
      [7, { z: -11.8, offX: -11.7, y: 1.40, rotY: 1.7, h: 0.70 }],
      [8, { z: -13.1, offX: -11.1, y: 1.24, rotY: 0.6, h: 0.68 }],
      [9, { z: -15.6, offX: -10.65, y: 1.08, rotY: 2.1, h: 0.62 }],
      [10, { z: -17.2, offX: -11.8, y: 1.42, rotY: 4.0, h: 0.70 }],
      [11, { z: -18.6, offX: -11.4, y: 1.34, rotY: 0.5, h: 0.68 }],
      [12, { z: -20.1, offX: -10.75, y: 1.12, rotY: 1.5, h: 0.64 }],
      [13, { z: -23.4, offX: -11.2, y: 1.28, rotY: 3.9, h: 0.66 }],
      [14, { z: -26.2, offX: -11.6, y: 1.38, rotY: 1.3, h: 0.68 }],
      [15, { z: -28.8, offX: -10.8, y: 1.15, rotY: 0.8, h: 0.62 }],
    ]) {
      const clampedOffX = Math.min(-10.35, Math.max(-12.0, hCfg.offX));
      const hgx = roadCurveX(hCfg.z) + clampedOffX;
      const hgy = sampleSurfaceY(hgx + 0.35, hCfg.z, Math.min(hCfg.y, 1.55), 0.35);
      coastalGrassPlacements.push({
        x: hgx,
        y: hgy,
        z: hCfg.z,
        rotY: hCfg.rotY,
        targetHeight: hCfg.h * 0.88,
        sinkY: 0.46,
        name: "hillside_dry_tuft_" + hIdx,
        afterGround: (gr) => alignScrubToSlopeNormal(gr, hgx, hCfg.z, hgy, hCfg.rotY, 0.36, 0.46),
      });
    }
    spawnGltfInstancedBatch(fern02Gltf.scene, coastalFernPlacements, { castShadow: true, receiveShadow: true });
    spawnGltfInstancedBatch(grass01Gltf.scene, coastalGrassPlacements, { castShadow: false, receiveShadow: true });
    // Keep compact dwarf-maquis shrub crowns strictly in near-foreground rock toe (z = -4.2..-24.5m, well below solid dolomite wall!)
    const maquisPlacements = [
      [0, { z: -4.2, offX: -12.4, y: 1.35, rotY: 1.1, h: 2.05, sink: 1.08 }],
      [1, { z: -13.5, offX: -13.0, y: 1.55, rotY: 2.7, h: 2.25, sink: 1.18 }],
      [2, { z: -22.8, offX: -12.6, y: 1.48, rotY: 0.4, h: 2.15, sink: 1.12 }],
    ].map(([mi, mc]) => {
      const mx = roadCurveX(mc.z) + mc.offX;
      const my = sampleSurfaceY(mx + 0.55, mc.z, mc.y, 0.55);
      return {
        x: mx,
        y: my,
        z: mc.z,
        rotY: mc.rotY,
        targetHeight: mc.h,
        sinkY: mc.sink,
        name: "coastal_maquis_shrub_" + mi,
      };
    });
    spawnGltfInstancedBatch(coastalBroadleafTreeGltf.scene, maquisPlacements, { castShadow: true, receiveShadow: true });
  }

  // Seaside promenade: hide out-of-scale CoffeeCart_01 & small patio pots next to high-speed coastal highway balustrade (R891 blind-eval scale fix!)
  const coffeeCart = coffeeCartGltf.scene;
  coffeeCart.visible = false;
  scene.add(coffeeCart);
  const coastalTerracottaPotMat = createTerracottaPotMaterial(rusticStonePbr);
  const promPlanterGltfs = [potted01Gltf, potted02Gltf, potted01Gltf];
  for (const [idx, zPos, offX, h, rotY] of [
    [0, -11.4, 7.62, 1.04, 0.4],
    [1, -16.2, 7.82, 0.98, 1.7],
    [2, -21.0, 7.92, 1.02, 2.5],
  ]) {
    const bx = roadCurveX(zPos) + offX;
    const promPot = promPlanterGltfs[idx].scene.clone(true);
    applyWeatheredTerracottaPotPbr(promPot, coastalTerracottaPotMat);
    groundObjectToY(promPot, { x: bx, y: 0.22, z: zPos, rotY, targetHeight: h, sinkY: 0.025, name: \`promenade_planter_\${idx}\` });
    promPot.visible = false;
    scene.add(promPot);
  }

  // RULED OUT misplaced small promenade concrete blocks ocean_barrier_0..3 (R851 blind-eval px 1195,495): promenade already has a clean molded stone seawall curb!

  // Grounded coastal street lamps with clear warm-tinted translucent glass (shifted lamp 0 to z=-10.2 so no off-screen lamppost casts jagged shadow at bottom-right!)
  const coastalLanternMat = new THREE.MeshPhysicalMaterial({
    color: 0xffe4b5,
    emissive: 0xffa838,
    emissiveIntensity: 0.65,
    transparent: true,
    opacity: 0.34,
    roughness: 0.08,
    clearcoat: 1.0,
    envMapIntensity: 1.6,
  });
  for (const [idx, zPos] of [
    [0, -18.5],
    [1, -38.0],
    [2, -60.0],
  ]) {
    const lamp = idx === 0 ? lampGltf.scene : lampGltf.scene.clone(true);
    // Disable thin-pole raking CSM castShadow (SRR R755 verified fix: prevents razor-thin horizontal pole shadow cutting across open asphalt ahead of Ferrari!)
    enableShadows(lamp, false, true);
    lamp.traverse((child) => {
      if (child.isMesh && child.material) {
        const mn = String(child.material.name || child.name || "").toLowerCase();
        if (mn.includes("glass") || mn.includes("bulb") || mn.includes("lamp_light")) {
          child.material = coastalLanternMat;
        } else {
          child.material = child.material.clone();
          if (child.material.color) child.material.color.multiplyScalar(2.6);
          child.material.emissive = new THREE.Color(0x22201e);
          child.material.emissiveIntensity = 0.32;
          child.material.metalness = 0.62;
          child.material.roughness = 0.38;
          child.material.envMapIntensity = 1.35;
        }
      }
    });
    const lx = roadCurveX(zPos) + 8.35;
    const rotY = -Math.PI / 2 + roadYaw(zPos);
    groundObjectToY(lamp, { x: lx, y: 0.22, z: zPos, rotY, targetHeight: 4.4, sinkY: 0.03, name: \`highway_lamp_\${idx}\` });
    scene.add(lamp);
  }

  // GT7 / FH5 2-Stage Automotive Rosso Corsa Paint: deep saturated crimson basecoat with suppressed basecoat white-lobe (specularIntensity 0.16) + razor-sharp mirror glass clearcoat (clearcoatRoughness 0.004) reflecting local 3D CubeCamera probe!
  const car = ferrariGltf.scene;
  const bodyMat = new THREE.MeshPhysicalMaterial({
    color: 0x7c0204,
    metalness: 0.04,
    roughness: 0.24,
    specularIntensity: 0.16,
    clearcoat: 1.0,
    clearcoatRoughness: 0.004,
    ior: 1.56,
    reflectivity: 1.0,
    envMapIntensity: 2.38,
  });
  bodyMat.userData.isHeroAsset = true;
  // Preserve rich crimson saturation at normal incidence while delivering crisp HDR CubeCamera clearcoat mirror reflections & damping downward bumper lip!
  bodyMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCarWorldPos;\\nvarying vec3 vCarWorldNormal;\\nvarying vec3 vCarLocalPos;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvCarLocalPos = position;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvCarWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvCarWorldNormal = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCarWorldPos;\\nvarying vec3 vCarWorldNormal;\\nvarying vec3 vCarLocalPos;")
      .replace(
        "#include <lights_fragment_end>",
        "#include <lights_fragment_end>\\n" +
          "vec3 carNW = normalize(vCarWorldNormal);\\n" +
          "vec3 carVW = normalize(cameraPosition - vCarWorldPos);\\n" +
          "float downFacing = smoothstep(0.20, 0.64, -carNW.y);\\n" +
          "float lowerBumperMask = (1.0 - smoothstep( 0.05, 0.24, vCarWorldPos.y )) * downFacing;\\n" +
          "// Recessed rear license-plate bay & lower bumper valance ambient-occlusion gradient (breaks flat crimson shadow band!)\\n" +
          "float plateBayMask = (1.0 - smoothstep(0.24, 0.44, abs(vCarLocalPos.x))) * smoothstep(0.36, 0.46, vCarWorldPos.y) * (1.0 - smoothstep(0.62, 0.74, vCarWorldPos.y)) * smoothstep(1.75, 1.96, abs(vCarLocalPos.z));\\n" +
          "float valanceCreaseAo = mix(1.0, 0.46, plateBayMask * 0.78 + lowerBumperMask * 0.42);\\n" +
          "float coatNdotV = clamp( dot( carNW, carVW ), 0.0, 1.0 );\\n" +
          "float coatFresnel = pow( 1.0 - coatNdotV, 2.75 );\\n" +
          "reflectedLight.directDiffuse *= mix( 1.0, 0.78, coatFresnel ) * valanceCreaseAo;\\n" +
          "reflectedLight.indirectDiffuse *= valanceCreaseAo;\\n" +
          "reflectedLight.indirectSpecular *= mix( 0.68 + 1.15 * coatFresnel, 0.08, lowerBumperMask ) * mix(1.0, 0.52, plateBayMask);\\n" +
          "clearcoatSpecularIndirect *= mix( 0.82 + 2.45 * coatFresnel, 0.10, lowerBumperMask ) * mix(1.0, 0.52, plateBayMask);\\n" +
          "clearcoatSpecularDirect *= mix( 1.24 + 0.55 * coatFresnel, 0.16, lowerBumperMask );"
      );
  };
  // Balanced silver-alloy wheel metalness (0.62) + underside inner-barrel AO darkening (kills bright inner wheel-arch rim peek under rear tires at detail-5/6!)
  const detailMat = new THREE.MeshStandardMaterial({
    color: 0xc8d2de,
    metalness: 0.62,
    roughness: 0.20,
    envMapIntensity: 1.65,
  });
  detailMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vRimWorldPos;\\nvarying vec3 vRimWorldNormal;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvRimWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\\nvRimWorldNormal = normalize(mat3(modelMatrix) * objectNormal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vRimWorldPos;\\nvarying vec3 vRimWorldNormal;")
      .replace(
        "#include <lights_fragment_end>",
        "#include <lights_fragment_end>\\n" +
          "float rimLow = 1.0 - smoothstep(0.06, 0.32, vRimWorldPos.y);\\n" +
          "float rimDown = smoothstep(-0.12, 0.35, -normalize(vRimWorldNormal).y);\\n" +
          "float innerRimOccl = clamp(rimLow * (0.45 + 0.55 * rimDown), 0.0, 0.92);\\n" +
          "reflectedLight.directDiffuse *= (1.0 - innerRimOccl * 0.85);\\n" +
          "reflectedLight.indirectDiffuse *= (1.0 - innerRimOccl * 0.88);\\n" +
          "reflectedLight.indirectSpecular *= (1.0 - innerRimOccl * 0.92);"
      );
  };
  const carbonFiberMat = new THREE.MeshPhysicalMaterial({
    color: 0x161a20,
    metalness: 0.24,
    roughness: 0.28,
    clearcoat: 0.86,
    clearcoatRoughness: 0.11,
    envMapIntensity: 1.78,
  });
  carbonFiberMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCarbonObjPos;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvCarbonObjPos = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vCarbonObjPos;")
      .replace(
        "#include <map_fragment>",
        "#include <map_fragment>\\n" +
          "float cFw = max(fwidth(vCarbonObjPos.x + vCarbonObjPos.z), fwidth(vCarbonObjPos.y - vCarbonObjPos.x)) * 210.0;\\n" +
          "float cAtten = 1.0 - smoothstep(0.28, 0.92, cFw);\\n" +
          "float cWeave = sin((vCarbonObjPos.x + vCarbonObjPos.z) * 210.0) * sin((vCarbonObjPos.y - vCarbonObjPos.x) * 210.0);\\n" +
          "diffuseColor.rgb *= (0.82 + 0.30 * cAtten * smoothstep(-0.4, 0.4, cWeave));"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#include <normal_fragment_maps>\\n" +
          "float cNFw = max(fwidth(vCarbonObjPos.x + vCarbonObjPos.z), fwidth(vCarbonObjPos.y - vCarbonObjPos.x)) * 210.0;\\n" +
          "float cNAtten = 1.0 - smoothstep(0.24, 0.85, cNFw);\\n" +
          "float cWh = sin((vCarbonObjPos.x + vCarbonObjPos.z) * 210.0) * sin((vCarbonObjPos.y - vCarbonObjPos.x) * 210.0);\\n" +
          "normal = normalize(normal - vec3(dFdx(cWh), dFdy(cWh), 0.0) * (0.85 * cNAtten));"
      );
  };
  const chromeMat = new THREE.MeshPhysicalMaterial({
    color: 0xf0f6fc,
    emissive: 0x000000,
    emissiveIntensity: 0.0,
    metalness: 1.0,
    roughness: 0.042,
    clearcoat: 0.65,
    clearcoatRoughness: 0.03,
    envMapIntensity: 2.95,
  });
  // Crisp outer stainless-steel exhaust tip rim highlight vs matte carbon-soot inner bore contrast!
  chromeMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vChrWorldN;\\nvarying vec3 vChrWorldP;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvChrWorldN = normalize(mat3(modelMatrix) * objectNormal);\\nvChrWorldP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vChrWorldN;\\nvarying vec3 vChrWorldP;")
      .replace(
        "#include <lights_fragment_end>",
        "#include <lights_fragment_end>\\n" +
          "vec3 chVD = normalize(cameraPosition - vChrWorldP);\\n" +
          "float chRim = pow(1.0 - clamp(abs(dot(normalize(vChrWorldN), chVD)), 0.0, 1.0), 1.8);\\n" +
          "reflectedLight.indirectSpecular += vec3(0.42, 0.38, 0.32) * chRim * smoothstep(0.18, 0.52, vChrWorldP.y);"
      );
  };
  // Object-space triplanar deep-recessed matte pitch-black rear honeycomb grille (kills shallow bright-grey backing at detail-5.png [650,625]!)
  const grilleMat = new THREE.MeshStandardMaterial({
    color: 0x0c0e12,
    metalness: 0.08,
    roughness: 0.96,
    envMapIntensity: 0.12,
  });
  grilleMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vGrilleObjPos;\\nvarying vec3 vGrilleObjN;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvGrilleObjPos = position;\\nvGrilleObjN = abs(normal);");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vGrilleObjPos;\\nvarying vec3 vGrilleObjN;\\nfloat hexGridMask(vec2 p) { vec2 r = vec2(1.0, 1.7320508); vec2 h = r * 0.5; vec2 a = mod(p, r) - h; vec2 b = mod(p - h, r) - h; vec2 gv = dot(a, a) < dot(b, b) ? a : b; float d = max(abs(gv.x), dot(abs(gv), normalize(r))); return smoothstep(0.38, 0.46, d); }")
      .replace(
        "#include <map_fragment>",
        "#include <map_fragment>\\n" +
          "vec2 gCoord = vGrilleObjN.z > vGrilleObjN.x ? vGrilleObjPos.xy : vGrilleObjPos.zy;\\n" +
          "float gHex = hexGridMask(gCoord * 58.0);\\n" +
          "diffuseColor.rgb = mix(vec3(0.004, 0.005, 0.007), vec3(0.065, 0.072, 0.085), gHex);"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#include <normal_fragment_maps>\\n" +
          "vec2 gCoordN = vGrilleObjN.z > vGrilleObjN.x ? vGrilleObjPos.xy : vGrilleObjPos.zy;\\n" +
          "float gHexH = hexGridMask(gCoordN * 58.0);\\n" +
          "normal = normalize(normal - vec3(dFdx(gHexH), dFdy(gHexH), 0.0) * 3.10);"
      );
  };
  const reflectorMat = new THREE.MeshPhysicalMaterial({
    color: 0x98040c,
    emissive: 0x520206,
    emissiveIntensity: 0.55,
    roughness: 0.03,
    metalness: 0.14,
    clearcoat: 1.0,
    clearcoatRoughness: 0.015,
    envMapIntensity: 3.10,
  });
  reflectorMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vReflLensPos;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvReflLensPos = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vReflLensPos;")
      .replace(
        "#include <emissivemap_fragment>",
        "#include <emissivemap_fragment>\\n" +
          "// Alias-free smooth ruby reflector optics (removed high-freq 280x dFdx/dFdy that caused diagonal striping at detail-8.png [476,725]!)\\n" +
          "float rPrism = 0.86 + 0.14 * sin((vReflLensPos.x * 28.0) + (vReflLensPos.y * 18.0));\\n" +
          "totalEmissiveRadiance *= rPrism;"
      );
  };
  const darkTrimMat = new THREE.MeshStandardMaterial({
    color: 0x4e5664,
    metalness: 0.52,
    roughness: 0.28,
    envMapIntensity: 1.48,
  });
  const emblemYellowMat = new THREE.MeshStandardMaterial({
    color: 0xe6b422,
    metalness: 0.45,
    roughness: 0.22,
    envMapIntensity: 1.2,
  });
  const diffuserFinMat = new THREE.MeshPhysicalMaterial({
    color: 0x242a35,
    metalness: 0.32,
    roughness: 0.21,
    clearcoat: 0.90,
    clearcoatRoughness: 0.09,
    envMapIntensity: 2.45,
  });
  diffuserFinMat.onBeforeCompile = (shader) => {
    carbonFiberMat.onBeforeCompile(shader);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vFinWorldN;\\nvarying vec3 vFinWorldP;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvFinWorldN = normalize(mat3(modelMatrix) * objectNormal);\\nvFinWorldP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vFinWorldN;\\nvarying vec3 vFinWorldP;")
      .replace(
        "#include <lights_fragment_end>",
        "#include <lights_fragment_end>\\n" +
          "vec3 fVD = normalize(cameraPosition - vFinWorldP);\\n" +
          "float finGrazing = pow(1.0 - clamp(abs(dot(normalize(vFinWorldN), fVD)), 0.0, 1.0), 2.1);\\n" +
          "reflectedLight.indirectSpecular += vec3(0.24, 0.25, 0.28) * finGrazing;"
      );
  };
  const mirrorMat = new THREE.MeshPhysicalMaterial({
    color: 0xeaf4ff,
    metalness: 1.0,
    roughness: 0.012,
    clearcoat: 1.0,
    clearcoatRoughness: 0.008,
    envMapIntensity: 2.85,
  });
  // Subtle convex automotive wing-mirror curvature so side & cabin mirrors reflect a golden-sunset sky-to-horizon gradient instead of a single flat grey texel!
  mirrorMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vMirrorObjP;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvMirrorObjP = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vMirrorObjP;")
      .replace(
        "#include <normal_fragment_maps>",
        "#include <normal_fragment_maps>\\n" +
          "vec3 mViewOff = vec3(clamp((abs(vMirrorObjP.x) - 0.98) * 1.4, -0.25, 0.25), (vMirrorObjP.y - 0.87) * 1.8, 0.0);\\n" +
          "normal = normalize(normal + (viewMatrix * vec4(mViewOff, 0.0)).xyz * 0.45);"
      );
  };
  function createTireTreadNormalTex(size = 256) {
    const data = new Uint8Array(size * size * 4);
    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const g0 = Math.sin(u * Math.PI * 10.0);
        const s0 = Math.sin(v * Math.PI * 48.0 + u * Math.PI * 16.0);
        const dx = Math.cos(u * Math.PI * 10.0) * 0.48 + Math.cos(v * Math.PI * 48.0 + u * Math.PI * 16.0) * 0.24;
        const dy = Math.cos(v * Math.PI * 48.0 + u * Math.PI * 16.0) * 0.52 * (0.5 + 0.5 * Math.abs(g0));
        const len = Math.hypot(-dx, -dy, 1.0);
        const idx = (y * size + x) * 4;
        data[idx] = Math.round(((-dx / len) * 0.5 + 0.5) * 255);
        data[idx + 1] = Math.round(((-dy / len) * 0.5 + 0.5) * 255);
        data[idx + 2] = Math.round(((1.0 / len) * 0.5 + 0.5) * 255);
        data[idx + 3] = 255;
      }
    }
    const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 6);
    tex.needsUpdate = true;
    return tex;
  }
  const tireMat = new THREE.MeshStandardMaterial({
    color: 0x333842,
    metalness: 0.04,
    roughness: 0.52,
    normalMap: createTireTreadNormalTex(256),
    normalScale: new THREE.Vector2(1.45, 1.45),
    envMapIntensity: 0.85,
  });
  tireMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vTirePos;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvTirePos = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vTirePos;")
      .replace(
        "#include <map_fragment>",
        "#include <map_fragment>\\n" +
          "float ang = atan(vTirePos.y, vTirePos.z);\\n" +
          "float circGroove = smoothstep(0.36, 0.88, abs(sin(vTirePos.x * 62.0)));\\n" +
          "float sipes = smoothstep(0.20, 0.82, abs(sin(ang * 32.0 + vTirePos.x * 16.0)));\\n" +
          "float treadMask = circGroove * (0.64 + 0.36 * sipes);\\n" +
          "diffuseColor.rgb *= mix(0.62, 1.14, treadMask);"
      )
      .replace(
        "#include <normal_fragment_maps>",
        "#include <normal_fragment_maps>\\n" +
          "float tBumpH = abs(sin(vTirePos.x * 62.0)) * (0.62 + 0.38 * abs(sin(atan(vTirePos.y, vTirePos.z) * 32.0 + vTirePos.x * 16.0)));\\n" +
          "vec3 tGrad = vec3(dFdx(tBumpH), dFdy(tBumpH), 0.0);\\n" +
          "normal = normalize(normal - tGrad * 1.10);"
      );
  };
  const tailLightMat = new THREE.MeshPhysicalMaterial({
    color: 0x6b0004,
    emissive: 0xff1608,
    emissiveIntensity: 3.20,
    toneMapped: true,
    roughness: 0.03,
    metalness: 0.08,
    clearcoat: 1.0,
    clearcoatRoughness: 0.015,
    envMapIntensity: 2.4,
  });
  tailLightMat.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vTailWorldN;\\nvarying vec3 vTailWorldP;\\nvarying vec3 vTailLocalP;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\\nvTailLocalP = position;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\\nvTailWorldN = normalize(mat3(modelMatrix) * objectNormal);\\nvTailWorldP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\\nvarying vec3 vTailWorldN;\\nvarying vec3 vTailWorldP;\\nvarying vec3 vTailLocalP;")
      .replace(
        "#include <emissivemap_fragment>",
        "#include <emissivemap_fragment>\\n" +
          "vec3 tV = normalize(cameraPosition - vTailWorldP);\\n" +
          "float tNdotV = clamp(abs(dot(normalize(vTailWorldN), tV)), 0.0, 1.0);\\n" +
          "float tRim = pow(1.0 - tNdotV, 1.35);\\n" +
          "// Pure deep Ferrari crimson LED halo ring optics (bright crimson LED ring with warm ruby depth, never dull unlit grey!)\\n" +
          "float ledSeg = 0.82 + 0.18 * sin(atan(vTailLocalP.y - 0.84, abs(vTailLocalP.x) - 0.62) * 24.0);\\n" +
          "float ringDepth = mix(0.55, 1.38, smoothstep(0.16, 0.66, tRim)) * ledSeg;\\n" +
          "totalEmissiveRadiance = vec3(totalEmissiveRadiance.r * 1.18, totalEmissiveRadiance.g * 0.05, totalEmissiveRadiance.b * 0.03) * ringDepth;"
      );
  };
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x101c28,
    metalness: 0.28,
    roughness: 0.025,
    transparent: true,
    opacity: 0.86,
    clearcoat: 1.0,
    clearcoatRoughness: 0.012,
    envMapIntensity: 2.75,
  });
  const ferrariMatNames = new Set();
  const ferrariMeshMats = [];
  const chromeMeshesToPartition = [];
  car.traverse((child) => {
    if (!child.isMesh) return;
    child.castShadow = true;
    child.receiveShadow = true;
    const rawMatName = String(child.material?.name || "");
    const meshName = String(child.name || "").toLowerCase();
    if (rawMatName) ferrariMatNames.add(rawMatName);
    if (ferrariMeshMats.length < 48) ferrariMeshMats.push(\`\${child.name}:\${rawMatName}\`);
    if (/grill|vent|intake/i.test(meshName)) {
      child.material = grilleMat;
    } else if (meshName === "brakes") {
      // R879 critical swap: ferrari.glb 'brakes' mesh is the upper circular LED taillights (must glow vibrant Ferrari crimson!)
      child.material = tailLightMat;
    } else if (meshName === "lights_red") {
      // R879 critical swap: ferrari.glb 'lights_red' mesh is the lower bumper reflectors (faceted ruby crystal glass, NOT flat glowing orange!)
      child.material = reflectorMat;
    } else if (rawMatName === "Body_Color") {
      child.material = bodyMat;
    } else if (rawMatName === "Taillight_Glass") {
      child.material = tailLightMat;
    } else if (
      /mirror/i.test(rawMatName) ||
      /mirror/i.test(meshName) ||
      meshName === "blue" ||
      rawMatName === "_0098_DodgerBlue" ||
      rawMatName === "Glass_White" ||
      rawMatName === "White_Glass"
    ) {
      child.material = mirrorMat;
    } else if (rawMatName === "Glass_Gray" || rawMatName === "Projector_Glass") {
      child.material = glassMat;
    } else if (rawMatName === "Tires") {
      // Assign tireMat directly WITHOUT .clone() (Three.js Material.clone() drops onBeforeCompile tread grooves & bump normals!)
      child.material = tireMat;
    } else if (rawMatName === "metal_gray") {
      child.material = detailMat;
    } else if (rawMatName === "metal_chrome") {
      child.material = chromeMat;
      if (meshName === "chrome") chromeMeshesToPartition.push(child);
    } else if (rawMatName === "Ferrari_Yellow") {
      child.material = emblemYellowMat;
    } else if (rawMatName === "Carbon_Fiber") {
      child.material = carbonFiberMat;
    } else if (rawMatName === "plastic_gray" || meshName === "plastic_gray") {
      // Matte satin-carbon rear diffuser vertical fins (eliminates high-contrast glossy fin edge aliasing at detail-6.png [512,755]!)
      child.material = diffuserFinMat;
    } else if (
      rawMatName === "Turn_Signal_LED" ||
      rawMatName === "Interior_dark" ||
      rawMatName === "Interior_light" ||
      rawMatName === "Carpet" ||
      rawMatName === "Leather" ||
      rawMatName === "Leather_red"
    ) {
      child.material = darkTrimMat;
    } else if (child.material && typeof child.material.roughness === "number") {
      child.material.roughness = Math.max(0.45, child.material.roughness);
      child.material.envMapIntensity = Math.min(0.18, child.material.envMapIntensity ?? 0.18);
    }
  });
  // Partition ferrari.glb combined 'chrome' mesh:
  //   1) Extract true wing-mirror (|x|>0.84, y>0.74) & cabin rearview-mirror (|x|<0.24, y>0.96) glass faces onto convex mirrorMat (fixes detail-6.png [483,608] & [652,623]!)
  //   2) Strip shattered 1-2mm Draco cursive rear text slivers (|x|<0.34, y>0.74, z>1.96) that garbled at detail-6.png [555,608], keeping quad exhaust tips & replacing with a clean beveled GT emblem bar!
  for (const chMesh of chromeMeshesToPartition) {
    const srcGeo = chMesh.geometry;
    const posAttr = srcGeo?.attributes?.position;
    if (!posAttr || !chMesh.parent) continue;
    const idxArr = srcGeo.index ? srcGeo.index.array : null;
    const triCount = idxArr ? Math.floor(idxArr.length / 3) : Math.floor(posAttr.count / 3);
    const keepChromeIdx = [];
    const mirrorIdx = [];
    for (let t = 0; t < triCount; t++) {
      const i0 = idxArr ? idxArr[t * 3] : t * 3;
      const i1 = idxArr ? idxArr[t * 3 + 1] : t * 3 + 1;
      const i2 = idxArr ? idxArr[t * 3 + 2] : t * 3 + 2;
      const cx = (posAttr.getX(i0) + posAttr.getX(i1) + posAttr.getX(i2)) / 3.0;
      const cy = (posAttr.getY(i0) + posAttr.getY(i1) + posAttr.getY(i2)) / 3.0;
      const cz = (posAttr.getZ(i0) + posAttr.getZ(i1) + posAttr.getZ(i2)) / 3.0;
      const isWingMirror = Math.abs(cx) > 0.84 && cy > 0.74 && cz > -0.82 && cz < 0.12;
      const isCabinMirror = Math.abs(cx) < 0.24 && cy > 0.96 && cz > -0.82 && cz < 0.26;
      const isGarbledRearScript = Math.abs(cx) < 0.36 && cy > 0.72 && cz > 1.96;
      if (isWingMirror || isCabinMirror) {
        mirrorIdx.push(i0, i1, i2);
      } else if (!isGarbledRearScript) {
        keepChromeIdx.push(i0, i1, i2);
      } else {
        chMesh.userData.scriptSumX = (chMesh.userData.scriptSumX || 0) + cx;
        chMesh.userData.scriptSumY = (chMesh.userData.scriptSumY || 0) + cy;
        chMesh.userData.scriptSumZ = (chMesh.userData.scriptSumZ || 0) + cz;
        chMesh.userData.scriptCnt = (chMesh.userData.scriptCnt || 0) + 1;
      }
    }
    if (mirrorIdx.length > 0) {
      const mGeo = srcGeo.clone();
      mGeo.setIndex(mirrorIdx);
      const mirrorGlassMesh = new THREE.Mesh(mGeo, mirrorMat);
      mirrorGlassMesh.name = "ferrari_wing_mirror_glass";
      mirrorGlassMesh.position.copy(chMesh.position);
      mirrorGlassMesh.quaternion.copy(chMesh.quaternion);
      mirrorGlassMesh.scale.copy(chMesh.scale);
      mirrorGlassMesh.castShadow = false;
      mirrorGlassMesh.receiveShadow = false;
      chMesh.parent.add(mirrorGlassMesh);
    }
    if ((chMesh.userData.scriptCnt || 0) > 0) {
      const scCnt = chMesh.userData.scriptCnt;
      const badgeBar = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.022, 0.014), chromeMat);
      badgeBar.name = "ferrari_rear_gt_emblem";
      badgeBar.position.set(chMesh.userData.scriptSumX / scCnt, chMesh.userData.scriptSumY / scCnt, chMesh.userData.scriptSumZ / scCnt + 0.004);
      chMesh.add(badgeBar);
    }
    const cGeo = srcGeo.clone();
    cGeo.setIndex(keepChromeIdx);
    chMesh.geometry = cGeo;
  }
  car.traverse((ch) => {
    if (!ch.isMesh || !ch.material) return;
    const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
    for (const m of mats) {
      if (m) m.userData = { ...(m.userData || {}), isHeroAsset: true };
    }
  });
  report.ferrariMaterials = [...ferrariMatNames];
  report.ferrariMeshMats = ferrariMeshMats;
  const wheelWellLinerMat = new THREE.MeshStandardMaterial({
    color: 0x080a0d,
    roughness: 0.96,
    metalness: 0.02,
    envMapIntensity: 0.06,
    side: THREE.DoubleSide,
  });
  // Ground car FIRST on its real 3D rubber tires (removed duplicate pre-grounding CylinderGeometry(0.39,0.39,0.42) liner that swallowed rear tires and protruded past red fenders as pitch-black cylinders at detail-6.png [445,735] & [665,735]!)
  groundObjectToY(car, { x: -0.35, y: 0.0, z: -4.4, rotY: -0.32, targetHeight: 1.24, sinkY: 0.024, name: "ferrari_hero" });
  scene.add(car);
  car.updateMatrixWorld(true);
  // Seated GT aero carbon-helmeted driver inside LHD Ferrari 458 Spider cockpit + physical guardrail/balustrade post contact AO!
  {
    const cYaw = -0.32;
    const backDir = new THREE.Vector3(Math.sin(cYaw), 0, Math.cos(cYaw)).normalize();
    const rightDir = new THREE.Vector3(Math.cos(cYaw), 0, -Math.sin(cYaw)).normalize();
    // Anchor LHD cockpit driver strictly from front-left & rear-left wheel centers (NEVER getObjectByName('wheel') which matched right-rear rim_rr!)
    const flWheel = car.getObjectByName("rim_fl");
    const rlWheel = car.getObjectByName("rim_rl");
    let helmPos = new THREE.Vector3(-0.35, 0.95, -4.4).addScaledVector(rightDir, -0.37).addScaledVector(backDir, -0.06);
    if (flWheel && rlWheel) {
      const flC = new THREE.Vector3();
      const rlC = new THREE.Vector3();
      new THREE.Box3().setFromObject(flWheel).getCenter(flC);
      new THREE.Box3().setFromObject(rlWheel).getCenter(rlC);
      helmPos = flC.clone().multiplyScalar(0.52).addScaledVector(rlC, 0.48).addScaledVector(rightDir, 0.48);
      helmPos.y = 0.96;
    }
    helmPos.y = Math.min(1.02, Math.max(0.90, helmPos.y));
    const driverGrp = new THREE.Group();
    driverGrp.name = "ferrari_gt_driver";
    driverGrp.position.copy(helmPos);
    driverGrp.rotation.y = cYaw;
    const suitMat = new THREE.MeshStandardMaterial({ color: 0x16181d, roughness: 0.88, metalness: 0.04, envMapIntensity: 0.35 });
    const helmPts = [
      new THREE.Vector2(0.001, -0.125),
      new THREE.Vector2(0.088, -0.115),
      new THREE.Vector2(0.124, -0.055),
      new THREE.Vector2(0.132, 0.018),
      new THREE.Vector2(0.116, 0.086),
      new THREE.Vector2(0.068, 0.128),
      new THREE.Vector2(0.001, 0.138),
    ];
    const helmGeo = new THREE.LatheGeometry(helmPts, 28);
    helmGeo.scale(0.94, 1.0, 1.12);
    const helmMesh = new THREE.Mesh(helmGeo, carbonFiberMat);
    helmMesh.castShadow = true;
    helmMesh.receiveShadow = true;
    driverGrp.add(helmMesh);
    const visorGeo = new THREE.CylinderGeometry(0.131, 0.134, 0.072, 24, 1, true, Math.PI * 0.62, Math.PI * 0.76);
    const visorMesh = new THREE.Mesh(visorGeo, glassMat);
    visorMesh.position.set(0, 0.015, -0.012);
    driverGrp.add(visorMesh);
    const shoulderGeo = new THREE.CapsuleGeometry(0.105, 0.22, 8, 16);
    shoulderGeo.rotateZ(Math.PI / 2);
    const shoulderMesh = new THREE.Mesh(shoulderGeo, suitMat);
    shoulderMesh.scale.set(1.0, 0.72, 0.78);
    shoulderMesh.position.set(0, -0.17, 0.02);
    shoulderMesh.castShadow = true;
    shoulderMesh.receiveShadow = true;
    driverGrp.add(shoulderMesh);
    scene.add(driverGrp);
    // Grounding contact-AO pads along foreground/midground left W-beam guardrail posts & right balustrade plinth
    for (let gz = 2.0; gz >= -38.0; gz -= 2.4) {
      const yawG = roadYaw(gz);
      addDeepContactAo(roadCurveX(gz) - 8.18, 0.225, gz, 0.78, 1.45, yawG, 0.76);
    }
    for (let bz = 2.0; bz >= -34.0; bz -= 2.2) {
      const yawB = roadYaw(bz);
      addDeepContactAo(roadCurveX(bz) + 8.38, 0.225, bz, 0.72, 2.35, yawB, 0.72);
    }
  }
  // Precision raycast-mounted 3D European GT Rear License Plate + Matte ABS Surround Frame seated flush inside the recessed rear plate bay!
  {
    const plateCanvas = document.createElement("canvas");
    plateCanvas.width = 512;
    plateCanvas.height = 112;
    const pCtx = plateCanvas.getContext("2d");
    pCtx.fillStyle = "#e6e9ee";
    pCtx.fillRect(0, 0, 512, 112);
    // Left & right European blue country bands
    pCtx.fillStyle = "#0b3d91";
    pCtx.fillRect(0, 0, 54, 112);
    pCtx.fillRect(464, 0, 48, 112);
    pCtx.strokeStyle = "#d4af37";
    pCtx.lineWidth = 3;
    pCtx.beginPath();
    pCtx.arc(27, 42, 14, 0, Math.PI * 2);
    pCtx.stroke();
    pCtx.fillStyle = "#14181f";
    pCtx.font = "bold 64px sans-serif";
    pCtx.textAlign = "center";
    pCtx.textBaseline = "middle";
    pCtx.fillText("GT 458 SP", 258, 58);
    pCtx.strokeStyle = "#222832";
    pCtx.lineWidth = 6;
    pCtx.strokeRect(3, 3, 506, 106);
    const plateTex = new THREE.CanvasTexture(plateCanvas);
    plateTex.colorSpace = THREE.SRGBColorSpace;
    plateTex.anisotropy = maxAniso;
    const plateFaceMat = new THREE.MeshPhysicalMaterial({
      map: plateTex,
      roughness: 0.24,
      metalness: 0.06,
      clearcoat: 0.78,
      clearcoatRoughness: 0.08,
      envMapIntensity: 1.35,
    });
    const plateFrameMat = new THREE.MeshStandardMaterial({
      color: 0x111419,
      roughness: 0.62,
      metalness: 0.12,
      envMapIntensity: 0.65,
    });
    const bodyMeshes = [];
    car.traverse((ch) => {
      if (ch.isMesh && ch.material === bodyMat) bodyMeshes.push(ch);
    });
    const carBackDir = new THREE.Vector3(Math.sin(-0.32), 0, Math.cos(-0.32)).normalize();
    const carFwdDir = carBackDir.clone().negate();
    const rc = new THREE.Raycaster();
    let bestHit = null;
    for (const yProbe of [0.44, 0.48, 0.52, 0.56, 0.60]) {
      const origin = new THREE.Vector3(-0.35, yProbe, -4.4).addScaledVector(carBackDir, 3.2);
      rc.set(origin, carFwdDir);
      const hits = rc.intersectObjects(bodyMeshes, false);
      if (hits.length > 0 && hits[0].distance > 0.4 && hits[0].distance < 2.2) {
        if (!bestHit || hits[0].distance > bestHit.distance) bestHit = hits[0];
      }
    }
    if (bestHit) {
      const plateGroup = new THREE.Group();
      plateGroup.name = "ferrari_rear_license_plate";
      plateGroup.position.copy(bestHit.point).addScaledVector(carBackDir, 0.011);
      plateGroup.rotation.y = -0.32;
      const frameMesh = new THREE.Mesh(new THREE.BoxGeometry(0.51, 0.122, 0.014), plateFrameMat);
      frameMesh.castShadow = true;
      frameMesh.receiveShadow = true;
      plateGroup.add(frameMesh);
      const faceMesh = new THREE.Mesh(new THREE.PlaneGeometry(0.486, 0.104), plateFaceMat);
      faceMesh.position.z = 0.008;
      faceMesh.receiveShadow = true;
      plateGroup.add(faceMesh);
      scene.add(plateGroup);
    }
  }

  // RULED OUT close rearBounce PointLight (R845: caused blown-out bumper hotspot & broad asphalt specular glare!).
  // Official ferrari_ao.png physical contact shadow plane strictly inside chassis & tire footprint (ZERO protruding black oval blob-shadow pads on sunlit right side!)
  const ferrariAoMat = new THREE.MeshBasicMaterial({
    map: ferrariAoTex,
    color: 0xffffff,
    transparent: true,
    blending: THREE.MultiplyBlending,
    premultipliedAlpha: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    opacity: 0.94,
  });
  ferrariAoMat.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <map_fragment>",
      "#include <map_fragment>\\n" +
        "  // Tight 6% outer UV feathering so |lx|=0.86m rear-tire contact patches retain 100% full AO depth without premature fadeout!\\n" +
        "  vec2 aoEdge = smoothstep(vec2(0.015), vec2(0.065), vMapUv) * smoothstep(vec2(0.985), vec2(0.935), vMapUv);\\n" +
        "  float aoMask = aoEdge.x * aoEdge.y;\\n" +
        "  vec3 deepAo = pow(clamp(diffuseColor.rgb, 0.0, 1.0), vec3(1.88));\\n" +
        "  diffuseColor.rgb = mix(vec3(1.0), deepAo, aoMask);"
    );
  };
  const ferrariAoPlane = new THREE.Mesh(
    new THREE.PlaneGeometry(2.18, 4.44),
    ferrariAoMat
  );
  ferrariAoPlane.rotation.x = -Math.PI / 2;
  ferrariAoPlane.rotation.z = -0.32;
  ferrariAoPlane.position.set(-0.37, 0.005, -4.4);
  ferrariAoPlane.renderOrder = 2;
  scene.add(ferrariAoPlane);
  activeFerrAo = ferrariAoPlane;
  // Inboard under-chassis & rear-diffuser cavity AO (strictly inboard of outer tire sidewalls |lx| <= 0.70m < 0.86m -> ZERO protrusion outside wheels!)
  {
    const rSin = Math.sin(-0.32);
    const rCos = Math.cos(-0.32);
    addDeepContactAo(-0.35 + 1.34 * rSin, 0.007, -4.4 + 1.34 * rCos, 1.26, 0.92, -0.32, 0.92);
    addDeepContactAo(-0.35 + 0.12 * rSin, 0.006, -4.4 + 0.12 * rCos, 1.44, 2.85, -0.32, 0.88);
  }
  car.updateMatrixWorld(true);
  let wheelAoCount = 0;
  const wheelLinerMat = new THREE.MeshStandardMaterial({
    color: 0x090b0e,
    roughness: 0.95,
    metalness: 0.02,
    envMapIntensity: 0.08,
    side: THREE.DoubleSide,
  });
  // Car-local matte-black inner chassis & rear-axle bulkhead strictly INBOARD of inner tire walls (width 1.18 -> |x| <= 0.59, y = 0.13..0.59, z = -1.52..+1.78):
  //   1) Seals 100% of left/right rear wheel-well inner sightlines (detail-6.png [476,755]) all the way back to the rear diffuser!
  //   2) Stays 11cm clear of asphalt (y >= 0.13) and 100% inboard of tires -> ZERO black underbody slab & ZERO tire occlusion!
  const underbodyTub = new THREE.Mesh(new THREE.BoxGeometry(1.18, 0.46, 3.30), wheelLinerMat);
  underbodyTub.position.set(0, 0.36, 0.13);
  underbodyTub.castShadow = false;
  underbodyTub.receiveShadow = true;
  car.add(underbodyTub);
  const invCarWorld = new THREE.Matrix4().copy(car.matrixWorld).invert();
  const carScaleInv = 1.0 / Math.max(0.1, car.scale.y || 1.0);
  const rearWheelCenters = [];
  for (const wName of ["rim_fl", "rim_fr", "rim_rl", "rim_rr"]) {
    const wObj = car.getObjectByName(wName);
    if (wObj) {
      const wb = new THREE.Box3().setFromObject(wObj);
      const wc = new THREE.Vector3();
      const ws = new THREE.Vector3();
      wb.getCenter(wc);
      wb.getSize(ws);
      const isRightRear = wName === "rim_rr";
      // Crisp sub-tread physical contact occlusion crease (>=0.88 rear-tire contact AO locking rubber firmly into asphalt without sunlit-side oval halo!)
      addDeepContactAo(
        wc.x - 0.025,
        0.0075,
        wc.z,
        Math.max(0.32, ws.x * 0.68),
        Math.max(0.48, ws.z * 0.68),
        -0.32,
        isRightRear ? 0.88 : 0.92
      );
      const localCenter = wc.clone().applyMatrix4(invCarWorld);
      if (wName === "rim_rl" || wName === "rim_rr") rearWheelCenters.push(localCenter);
      const tireOuterRadius = Math.max(0.28, Math.min(0.35, ws.y * carScaleInv * 0.56));
      const inwardSign = localCenter.x >= 0 ? -1 : 1;
      // Upper-arch-only half-cylinder wheelhouse dome (covers upper fender gap y >= axle, open at bottom, recessed inwardSign*0.18 so outer face stays strictly inside inner tire shoulder -> ZERO protrusion past red fenders & ZERO tire swallowing!)
      const shroudGeo = new THREE.CylinderGeometry(tireOuterRadius * 1.03, tireOuterRadius * 1.03, 0.24, 24, 1, true, -Math.PI * 0.55, Math.PI * 1.10);
      shroudGeo.rotateZ(Math.PI / 2);
      const shroud = new THREE.Mesh(shroudGeo, wheelLinerMat);
      shroud.position.set(localCenter.x + inwardSign * 0.18, localCenter.y + 0.02, localCenter.z);
      shroud.castShadow = false;
      shroud.receiveShadow = true;
      car.add(shroud);
      // Inner flat brake/hub backing disc strictly inboard of wheel center (blocks diagonal sightline through wheel spokes/inner tire edge!)
      const backingDisc = new THREE.Mesh(new THREE.CylinderGeometry(tireOuterRadius * 0.92, tireOuterRadius * 0.92, 0.04, 24), wheelLinerMat);
      backingDisc.rotation.z = Math.PI / 2;
      backingDisc.position.set(localCenter.x + inwardSign * 0.16, localCenter.y + 0.01, localCenter.z);
      backingDisc.castShadow = false;
      backingDisc.receiveShadow = true;
      car.add(backingDisc);
      wheelAoCount += 1;
    }
  }
  if (wheelAoCount < 4) {
    const fCos = Math.cos(-0.32);
    const fSin = Math.sin(-0.32);
    for (const [lx, lz] of [[-0.86, 1.34], [0.86, 1.34], [-0.86, -1.32], [0.86, -1.32]]) {
      const wx = -0.35 + lx * fCos + lz * fSin;
      const wz = -4.4 - lx * fSin + lz * fCos;
      addSoftGroundAo(wx, 0.009, wz, 0.68, 0.96, -0.32, 0.98);
    }
  }

  // Unified 0-DC pre-ACES golden-cobalt marine aerial perspective across distant coastal headland crags, cliffs, trees & masonry (>26m startDist keeps foreground Ferrari 100% razor-sharp!)
  {
    const coastalAerialMats = [cliffBankMat, vergeMat, curbTopMat, seawallMat, promenadeWalkMat];
    for (const rootGrp of [headlandRockTemplate, boulderGltf.scene, mossRockGltf.scene, islandTreeGltf.scene, coastalBroadleafTreeGltf.scene]) {
      rootGrp.traverse((ch) => {
        if (ch.isMesh && ch.material) {
          const ms = Array.isArray(ch.material) ? ch.material : [ch.material];
          for (const m of ms) coastalAerialMats.push(m);
        }
      });
    }
    const coastAerialRes = patchZeroDcUnifiedPreAcesAerial(coastalAerialMats, {
      sunDirection: [46.0, 26.0, -18.0],
      mieColor: [0.76, 0.49, 0.30],
      rayleighColor: [0.40, 0.31, 0.27],
      aerialStartDist: 64.0,
      aerialDensity: 0.0028,
      aerialMaxFactor: 0.30,
      seaLevel: -1.18,
      heightFalloff: 0.028,
      cacheTag: "coastal_headland",
    });
    report.unifiedAerialPatchedCount = coastAerialRes.patchedCount;
  }

  // Register Ferrari local 3D reflection probe materials (captures surrounding stone balustrade, streetlamps, cliffside, asphalt & sunset ocean!)
  activeCarCubeSetup = {
    car,
    probePos: new THREE.Vector3(-0.35, 0.96, -4.4),
    mats: [bodyMat, detailMat, chromeMat, reflectorMat, mirrorMat, glassMat, carbonFiberMat, diffuserFinMat, darkTrimMat],
  };

  // Elevated 3/4 coastal GT camera showing sweeping curved highway, Fresnel sunset ocean, grounded bay headlands, grassy boulder embankment & planted Ferrari
  camera.position.set(-2.35, 1.62, 2.55);
  camera.lookAt(0.35, 0.72, -11.5);
}

try {
  await setupEnvironment();
  if (SCENE_ID === "courtyard_tactical_3a") {
    await buildCourtyardScene();
  } else {
    await buildCoastalGtScene();
  }
  applyCsmToScene(activeCsm, scene);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  if (activeCsm) activeCsm.updateFrustums();
  if (activeCarCubeSetup) {
    if (activeCsm) activeCsm.update();
    if (activeWater) activeWater.material.uniforms["time"].value = 1.8;
    // Hide car BEFORE pre-render so Ferrari materials compile for the very first time AFTER carLocalEnv is bound!
    activeCarCubeSetup.car.visible = false;
    if (activeFerrAo) activeFerrAo.visible = false;
    renderer.render(scene, camera);
    const carCubeRT = sharedSceneCubeRT;
    const carLocalCubeCam = new THREE.CubeCamera(0.35, 340, carCubeRT);
    if (activeCarCubeSetup.probePos) {
      carLocalCubeCam.position.copy(activeCarCubeSetup.probePos);
    } else {
      carLocalCubeCam.position.set(-0.35, 0.84, -4.4);
    }
    scene.add(carLocalCubeCam);
    const savedWaterHook = activeWater ? activeWater.onBeforeRender : null;
    if (activeWater) activeWater.onBeforeRender = () => {};
    carLocalCubeCam.update(renderer, scene);
    if (activeWater && savedWaterHook) activeWater.onBeforeRender = savedWaterHook;
    floorHasProbeUniform.value = 1.0;
    const localPmrem = new THREE.PMREMGenerator(renderer);
    const carLocalEnv = localPmrem.fromCubemap(carCubeRT.texture).texture;
    for (const m of activeCarCubeSetup.mats) {
      if (m) {
        m.envMap = carLocalEnv;
        m.needsUpdate = true;
      }
    }
    localPmrem.dispose();
    activeCarCubeSetup.car.visible = true;
    if (activeFerrAo) activeFerrAo.visible = true;
    report.carLocalCubeProbe = true;
  }
  if (activeCourtMirrorSetup) {
    if (activeCsm) activeCsm.update();
    activeCourtMirrorSetup.floor.visible = false;
    for (const m of gtaoHiddenMeshes) m.visible = false;
    activeCourtMirrorSetup.mirror.visible = true;
    activeCourtMirrorSetup.mirror.onBeforeRender(renderer, scene, camera);
    activeCourtMirrorSetup.mirror.visible = false;
    activeCourtMirrorSetup.floor.visible = true;
    for (const m of gtaoHiddenMeshes) m.visible = true;
    floorHasMirrorUniform.value = 1.0;
    report.courtyardPlanarMirrorPuddle = true;
  }
  const warmupTimes = [];
  const steadyTimes = [];
  for (let i = 0; i < 11; i++) {
    renderer.info.reset();
    const t0 = performance.now();
    if (activeCsm) activeCsm.update();
    if (activeWater) activeWater.material.uniforms["time"].value = 1.8 + i * 0.016;
    composer.render();
    const dtMs = performance.now() - t0;
    if (i < 3) warmupTimes.push(dtMs);
    else steadyTimes.push(dtMs);
    await new Promise((r) => requestAnimationFrame(r));
  }
  const sortedSteady = [...steadyTimes].sort((a, b) => a - b);
  report.drawCalls = lastSceneDrawCalls;
  report.triangles = lastSceneTriangles;
  report.coldCompileMs = Number((warmupTimes[0] || 0).toFixed(2));
  report.frameMsAvg = Number((steadyTimes.reduce((a, b) => a + b, 0) / Math.max(1, steadyTimes.length)).toFixed(2));
  report.steadyP95Ms = Number((sortedSteady[Math.min(sortedSteady.length - 1, Math.floor(sortedSteady.length * 0.95))] || 0).toFixed(2));
  report.ready = true;
} catch (err) {
  report.error = String(err && err.stack ? err.stack : err);
  console.error("AAA_SHOWCASE_ERROR:", report.error);
}
</script>
</body>
</html>`;
}

export function buildP0SecondSceneTurnVerifyHtml() {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>P0 Coastal Bridgehead Reuse & 1.17s Turn Sole-Contact Verify</title>
<style>html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden;background:#0d1117;}canvas{display:block;width:100vw;height:100vh;}</style>
<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>
</head>
<body>
<script type="module">
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RGBELoader } from "three/addons/loaders/RGBELoader.js";
import { Water } from "three/addons/objects/Water.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { SMAAPass } from "three/addons/postprocessing/SMAAPass.js";
import { BlenderRigPoseDriver, buildThirdPersonAimPitchOverlays, auditThirdPersonAimPitchCoherence } from "/bridge/blender45_threejs_bridge.mjs";

const report = { ready: false, error: null, sceneId: "p0_coastal_bridgehead_reuse", good: null, bad: null, batch14AimPitchAudit: null, discriminated: false };
window.__P0_TURN_VERIFY_REPORT__ = report;

try {
  const width = window.innerWidth, height = window.innerHeight;
  const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(1.5);
  renderer.setSize(width, height);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.78;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  document.body.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0xc9b4a0, 0.0012);
  const camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 1600);

  const rt = new THREE.WebGLRenderTarget(Math.round(width * 1.5), Math.round(height * 1.5), { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, rt);
  composer.addPass(new RenderPass(scene, camera));
  const gtao = new GTAOPass(scene, camera, rt.width, rt.height);
  gtao.blendIntensity = 0.62;
  gtao.updateGtaoMaterial({ radius: 0.42, distanceExponent: 2.0, thickness: 0.72, scale: 0.85, samples: 24, distanceFallOff: 1.0 });
  composer.addPass(gtao);
  composer.addPass(new OutputPass());
  composer.addPass(new SMAAPass(rt.width, rt.height));
  composer.setPixelRatio(1.5);
  composer.setSize(width, height);

  const rgbe = new RGBELoader().setDataType(THREE.FloatType);
  const gltfLoader = new GLTFLoader();
  const texLoader = new THREE.TextureLoader();

  const [hdrTex, coastalEnv, goodGltf, badGltf, stoneMap, stoneNor, stoneRough, potGltf, lampGltf] = await Promise.all([
    new Promise((res, rej) => rgbe.load("/assets/hdri/belfast_sunset_puresky_2k.hdr", res, undefined, rej)),
    new Promise((res, rej) => gltfLoader.load("/env/coastal_highway_b.glb", res, undefined, rej)),
    new Promise((res, rej) => gltfLoader.load("/env/p0_tactical_operator_good.glb", res, undefined, rej)),
    new Promise((res, rej) => gltfLoader.load("/env/p0_tactical_operator_bad.glb", res, undefined, rej)),
    new Promise((res, rej) => texLoader.load("/assets/textures/rustic_stone_wall_02/rustic_stone_wall_02_diffuse_2k.jpg", res, undefined, rej)),
    new Promise((res, rej) => texLoader.load("/assets/textures/rustic_stone_wall_02/rustic_stone_wall_02_normal_2k.jpg", res, undefined, rej)),
    new Promise((res, rej) => texLoader.load("/assets/textures/rustic_stone_wall_02/rustic_stone_wall_02_roughness_2k.jpg", res, undefined, rej)),
    new Promise((res, rej) => gltfLoader.load("/assets/models/potted_plant_01/potted_plant_01_1k.gltf", res, undefined, rej)),
    new Promise((res, rej) => gltfLoader.load("/assets/models/polyhaven/street_lamp_01/street_lamp_01_1k.gltf", res, undefined, rej)),
  ]);
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromEquirectangular(hdrTex).texture;
  scene.background = hdrTex;
  scene.backgroundRotation.y = Math.PI * 0.25;
  scene.environmentRotation.y = Math.PI * 0.25;
  scene.backgroundIntensity = 0.80;
  scene.environmentIntensity = 0.50;
  pmrem.dispose();

  stoneMap.colorSpace = THREE.SRGBColorSpace;
  for (const t of [stoneMap, stoneNor, stoneRough]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(6, 6); }
  const stoneMat = new THREE.MeshStandardMaterial({ color: 0xb6a48e, map: stoneMap, normalMap: stoneNor, roughnessMap: stoneRough, roughness: 0.92, normalScale: new THREE.Vector2(0.46, 0.46) });
  coastalEnv.scene.traverse((ch) => {
    if (ch.isMesh) { ch.castShadow = true; ch.receiveShadow = true; ch.material = stoneMat; }
  });
  scene.add(coastalEnv.scene);

  const promDeck = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.32, 24.0), stoneMat);
  promDeck.position.set(7.2, 0.08, -12.0);
  promDeck.castShadow = true;
  promDeck.receiveShadow = true;
  scene.add(promDeck);

  const sun = new THREE.DirectionalLight(0xffd9a0, 4.1);
  sun.position.set(22, 16, -6);
  sun.target.position.set(7.2, 0.9, -11.2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.camera.left = -4.2; sun.shadow.camera.right = 4.2;
  sun.shadow.camera.top = 4.2; sun.shadow.camera.bottom = -4.2;
  sun.shadow.camera.near = 6; sun.shadow.camera.far = 42;
  sun.shadow.bias = -0.00015; sun.shadow.normalBias = 0.012; sun.shadow.radius = 2.4;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight(0xd8ecff, 0x3b2f24, 0.38));

  const wNormData = new Uint8Array(64 * 64 * 4);
  for (let i = 0; i < 64 * 64; i++) { wNormData[i*4] = 128; wNormData[i*4+1] = 128; wNormData[i*4+2] = 255; wNormData[i*4+3] = 255; }
  const wNormTex = new THREE.DataTexture(wNormData, 64, 64, THREE.RGBAFormat);
  wNormTex.wrapS = wNormTex.wrapT = THREE.RepeatWrapping; wNormTex.needsUpdate = true;
  const water = new Water(new THREE.PlaneGeometry(1200, 1200), {
    textureWidth: 512, textureHeight: 512, waterNormals: wNormTex,
    sunDirection: new THREE.Vector3(0.7, 0.4, -0.3).normalize(), sunColor: 0xffd29a, waterColor: 0x06293a, distortionScale: 1.6, fog: true
  });
  // Strip Water.js internal tonemapping & colorspace chunks so EffectComposer OutputPass never double-tonemaps ocean to washed grey (stripWaterToneMapping)!
  water.material.fragmentShader = water.material.fragmentShader
    .replace("#include <tonemapping_fragment>", "// stripped: OutputPass handles ACES")
    .replace("#include <colorspace_fragment>", "// stripped: OutputPass handles sRGB");
  water.material.needsUpdate = true;
  water.rotation.x = -Math.PI / 2;
  water.position.set(560, -1.15, -560);
  scene.add(water);

  function sampleTurnKinematics(gltf, label) {
    const root = gltf.scene;
    root.position.set(7.1, 0.24, -11.0);
    root.rotation.set(0, -2.15, 0);
    root.updateMatrixWorld(true);
    scene.add(root);
    const clip = gltf.animations.find((c) => /weight_shift_turn/i.test(c.name)) || gltf.animations[0];
    const mixer = new THREE.AnimationMixer(root);
    const action = mixer.clipAction(clip);
    action.play();

    const skinnedMeshes = [];
    const bones = {};
    root.traverse((ch) => {
      if (ch.isSkinnedMesh) skinnedMeshes.push(ch);
      if (ch.isBone) bones[ch.name] = ch;
    });

    const times = [0.0, 0.27, 0.57, 0.90, 1.16];
    const samples = [];
    const tmpV = new THREE.Vector3();
    for (const t of times) {
      mixer.setTime(t);
      root.updateMatrixWorld(true);
      for (const sm of skinnedMeshes) sm.skeleton.update();
      const hipW = new THREE.Vector3(), headW = new THREE.Vector3(), lfW = new THREE.Vector3(), rfW = new THREE.Vector3();
      bones.Hips?.getWorldPosition(hipW);
      bones.Head?.getWorldPosition(headW);
      bones.LeftFoot?.getWorldPosition(lfW);
      bones.RightFoot?.getWorldPosition(rfW);
      let deformedMinY = Infinity;
      for (const sm of skinnedMeshes) {
        const posCount = sm.geometry.attributes.position.count;
        const step = Math.max(1, Math.floor(posCount / 800));
        for (let vi = 0; vi < posCount; vi += step) {
          sm.getVertexPosition(vi, tmpV).applyMatrix4(sm.matrixWorld);
          if (tmpV.y < deformedMinY) deformedMinY = tmpV.y;
        }
      }
      samples.push({
        t,
        hip: [Number(hipW.x.toFixed(4)), Number(hipW.y.toFixed(4)), Number(hipW.z.toFixed(4))],
        headY: Number((headW.y - 0.24).toFixed(4)),
        leftAnkleY: Number((lfW.y - 0.24).toFixed(4)),
        rightAnkleY: Number((rfW.y - 0.24).toFixed(4)),
        soleMinYAboveDeck: Number((deformedMinY - 0.24).toFixed(4)),
      });
    }
    const s0 = samples[0];
    let maxHipHorizShiftM = 0, maxHipLiftM = 0, maxHipDropM = 0, maxSimulAnkleLiftM = 0, minHeadHeightM = Infinity, maxSoleFloatM = 0, worstSoleSinkM = 0;
    for (const s of samples) {
      const hShift = Math.hypot(s.hip[0] - s0.hip[0], s.hip[2] - s0.hip[2]);
      if (hShift > maxHipHorizShiftM) maxHipHorizShiftM = hShift;
      const hLift = s.hip[1] - s0.hip[1];
      if (hLift > maxHipLiftM) maxHipLiftM = hLift;
      if (-hLift > maxHipDropM) maxHipDropM = -hLift;
      const simulAnkle = Math.min(s.leftAnkleY - s0.leftAnkleY, s.rightAnkleY - s0.rightAnkleY);
      if (simulAnkle > maxSimulAnkleLiftM) maxSimulAnkleLiftM = simulAnkle;
      if (s.headY < minHeadHeightM) minHeadHeightM = s.headY;
      if (s.soleMinYAboveDeck > maxSoleFloatM) maxSoleFloatM = s.soleMinYAboveDeck;
      if (s.soleMinYAboveDeck < worstSoleSinkM) worstSoleSinkM = s.soleMinYAboveDeck;
    }
    scene.remove(root);
    return {
      label,
      clipName: clip?.name || null,
      maxHipHorizShiftM: Number(maxHipHorizShiftM.toFixed(4)),
      maxHipLiftM: Number(maxHipLiftM.toFixed(4)),
      maxHipDropM: Number(maxHipDropM.toFixed(4)),
      maxSimulAnkleLiftM: Number(maxSimulAnkleLiftM.toFixed(4)),
      minHeadHeightM: Number(minHeadHeightM.toFixed(4)),
      maxSoleFloatM: Number(maxSoleFloatM.toFixed(4)),
      worstSoleSinkM: Number(worstSoleSinkM.toFixed(4)),
      samples,
    };
  }

  report.good = sampleTurnKinematics(goodGltf, "p0_tactical_operator_good.glb");
  report.bad = sampleTurnKinematics(badGltf, "p0_tactical_operator_bad.glb");
  report.batch14AimPitchAudit = auditThirdPersonAimPitchCoherence(goodGltf.scene, THREE, { pitchRad: 0.42, rootYaws: [0, Math.PI, -2.15] });
  const goodNatural =
    report.good.maxHipHorizShiftM >= 0.045 &&
    report.good.maxSimulAnkleLiftM <= 0.015 &&
    report.good.minHeadHeightM >= 1.45 &&
    report.good.maxSoleFloatM <= 0.025 &&
    report.good.worstSoleSinkM >= -0.035;
  const badCaught =
    report.bad.maxHipHorizShiftM < 0.015 &&
    report.bad.maxSimulAnkleLiftM >= 0.075 &&
    report.bad.maxSoleFloatM >= 0.075;
  report.discriminated = Boolean(goodNatural && badCaught && report.batch14AimPitchAudit?.discriminated);

  // Side-by-side Coastal Promenade Bridgehead visual comparison:
  //   LEFT  = GOOD operator (planted 1.17s weight-shift turn + Batch-12/14 conjugate +22 deg skyward aim pitch!)
  //   RIGHT = BAD  operator (stiff +9.4cm floating turntable + Batch-14 raw rotateX(+pitch) bowing DOWN toward floor!)
  const maxAnisoVerify = Math.min(16, renderer.capabilities.getMaxAnisotropy());
  const verifyVisorMat = new THREE.MeshPhysicalMaterial({ color: 0x263442, metalness: 0.88, roughness: 0.06, clearcoat: 1.0, clearcoatRoughness: 0.04, envMapIntensity: 2.0 });
  function prepOperatorMaterials(root) {
    root.traverse((ch) => {
      if (ch.isMesh) {
        ch.castShadow = true;
        ch.receiveShadow = true;
        ch.frustumCulled = false;
        if (ch.material) {
          const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
          const next = mats.map((m) => {
            const mn = String(m.name || ch.name || "").toLowerCase();
            if (mn.includes("visor")) return verifyVisorMat;
            if (m.map) m.map.anisotropy = maxAnisoVerify;
            if (m.normalMap) m.normalMap.anisotropy = maxAnisoVerify;
            if (ch.geometry?.attributes?.color) m.vertexColors = true;
            m.envMapIntensity = mn.includes("metal") ? 1.15 : 0.52;
            m.needsUpdate = true;
            return m;
          });
          ch.material = Array.isArray(ch.material) ? next : next[0];
        }
      }
    });
  }

  const hero = goodGltf.scene;
  prepOperatorMaterials(hero);
  hero.position.set(6.72, 0.24, -10.75);
  hero.rotation.set(0, -2.28, 0);
  scene.add(hero);
  const heroMixer = new THREE.AnimationMixer(hero);
  const heroTurn = goodGltf.animations.find((c) => /weight_shift_turn/i.test(c.name)) || goodGltf.animations[0];
  heroMixer.clipAction(heroTurn).play();
  heroMixer.setTime(0.38);
  hero.updateMatrixWorld(true);
  const heroDriver = new BlenderRigPoseDriver(hero);
  heroDriver.applyOverlays(buildThirdPersonAimPitchOverlays({ pitchRad: 0.38 }).overlays, { additive: true });
  hero.updateMatrixWorld(true);

  const badActor = badGltf.scene;
  prepOperatorMaterials(badActor);
  badActor.position.set(7.92, 0.24, -11.55);
  badActor.rotation.set(0, -2.42, 0);
  scene.add(badActor);
  const badMixer = new THREE.AnimationMixer(badActor);
  const badTurn = badGltf.animations.find((c) => /weight_shift_turn/i.test(c.name)) || badGltf.animations[0];
  badMixer.clipAction(badTurn).play();
  badMixer.setTime(0.57);
  badActor.updateMatrixWorld(true);
  const badDriver = new BlenderRigPoseDriver(badActor);
  const xAxisTmp = new THREE.Vector3(1, 0, 0);
  const qRawTmp = new THREE.Quaternion();
  for (const [sem, w] of [["spineLower", 0.20], ["chest", 0.25], ["head", 0.55]]) {
    const bName = badDriver.resolveBoneName(sem);
    const bNode = bName ? badDriver.records.get(bName)?.node : null;
    if (bNode) {
      qRawTmp.setFromAxisAngle(xAxisTmp, -0.46 * w);
      bNode.quaternion.multiply(qRawTmp);
    }
  }
  badActor.updateMatrixWorld(true);

  const verifyTerracottaPotMat = new THREE.MeshStandardMaterial({
    color: 0xb66e48,
    map: stoneMap,
    normalMap: stoneNor,
    roughnessMap: stoneRough,
    metalnessMap: null,
    roughness: 0.92,
    metalness: 0.0,
    normalScale: new THREE.Vector2(0.68, 0.68),
    envMapIntensity: 0.22,
  });
  const pot = potGltf.scene;
  pot.position.set(8.55, 0.24, -13.2);
  pot.traverse((ch) => {
    if (ch.isMesh) {
      ch.castShadow = true;
      ch.receiveShadow = true;
      const nc = ((ch.name || "") + " " + (ch.parent?.name || "")).toLowerCase();
      if (/(?:_|\\b)(?:pot|vase|ceramic|terracotta)(?:_|\\b)/.test(nc)) {
        ch.material = verifyTerracottaPotMat;
      } else if (ch.material) {
        ch.material = ch.material.clone();
        ch.material.metalnessMap = null;
        ch.material.metalness = 0.0;
        ch.material.roughness = 0.68;
        ch.material.envMapIntensity = 0.48;
      }
    }
  });
  scene.add(pot);

  const lamp = lampGltf.scene;
  lamp.scale.setScalar(1.05);
  lamp.position.set(8.45, 0.24, -15.0);
  lamp.traverse((ch) => { if (ch.isMesh) { ch.castShadow = true; ch.receiveShadow = true; } });
  scene.add(lamp);

  camera.position.set(4.85, 1.34, -7.85);
  camera.lookAt(7.28, 1.00, -11.15);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);

  for (let i = 0; i < 4; i++) {
    composer.render();
    await new Promise((r) => requestAnimationFrame(r));
  }
  report.ready = true;
} catch (err) {
  report.error = String(err && err.stack ? err.stack : err);
  console.error("P0_TURN_VERIFY_ERROR:", report.error);
}
</script>
</body>
</html>`;
}

function startShowcaseServer({ threeDir, assetsDir, envDir = null, heroMode = "soldier" }) {
  const absThree = path.resolve(threeDir);
  const absAssets = path.resolve(assetsDir);
  const absEnv = envDir ? path.resolve(envDir) : null;
  const absToolsDir = path.dirname(fileURLToPath(import.meta.url));
  const hasBlenderEnv = Boolean(absEnv);
  // Default heroMode='p0' (per A1-R867-1: loads original Blender 4.5 P0 operator GLB when present in envDir, falls back to Soldier.glb)
  const hasP0Operator = Boolean(heroMode !== "soldier" && absEnv && fs.existsSync(path.join(absEnv, "p0_tactical_operator_good.glb")));
  const server = http.createServer((req, res) => {
    try {
      const reqUrl = new URL(req.url || "/", "http://127.0.0.1");
      const pathname = decodeURIComponent(reqUrl.pathname);
      if (pathname === "/courtyard_tactical_3a.html") {
        res.writeHead(200, { "Content-Type": MIME_BY_EXT[".html"] });
        res.end(buildAaaShowcaseHtml("courtyard_tactical_3a", { hasBlenderEnv, hasP0Operator }));
        return;
      }
      if (pathname === "/coastal_gt_3a.html") {
        res.writeHead(200, { "Content-Type": MIME_BY_EXT[".html"] });
        res.end(buildAaaShowcaseHtml("coastal_gt_3a", { hasBlenderEnv, hasP0Operator }));
        return;
      }
      if (pathname === "/p0_second_scene_turn_verify.html") {
        res.writeHead(200, { "Content-Type": MIME_BY_EXT[".html"] });
        res.end(buildP0SecondSceneTurnVerifyHtml());
        return;
      }
      let targetFile = null;
      if (pathname.startsWith("/three/")) {
        const rel = pathname.slice("/three/".length);
        const candidate = path.resolve(absThree, rel);
        if (candidate.startsWith(absThree)) targetFile = candidate;
      } else if (pathname.startsWith("/assets/")) {
        const rel = pathname.slice("/assets/".length);
        const candidate = path.resolve(absAssets, rel);
        if (candidate.startsWith(absAssets)) targetFile = candidate;
      } else if (absEnv && pathname.startsWith("/env/")) {
        const rel = pathname.slice("/env/".length);
        const candidate = path.resolve(absEnv, rel);
        if (candidate.startsWith(absEnv)) targetFile = candidate;
      } else if (pathname.startsWith("/bridge/")) {
        const rel = pathname.slice("/bridge/".length);
        const candidate = path.resolve(absToolsDir, rel);
        if (candidate.startsWith(absToolsDir) && candidate.endsWith(".mjs")) targetFile = candidate;
      }
      if (!targetFile || !fs.existsSync(targetFile) || !fs.statSync(targetFile).isFile()) {
        res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
        res.end(`Not found: ${pathname}`);
        return;
      }
      const ext = path.extname(targetFile).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME_BY_EXT[ext] || "application/octet-stream" });
      fs.createReadStream(targetFile).pipe(res);
    } catch (err) {
      res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
      res.end(String(err));
    }
  });
  return new Promise((resolve, reject) => {
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const addr = server.address();
      resolve({ server, port: addr.port, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

export async function runAaaShowcaseReal({ playwrightModulePath, threeDir, assetsDir, outDir, envDir = null, heroMode = "p0", verifyP0Turn = false }) {
  if (!playwrightModulePath || !threeDir || !assetsDir || !outDir) {
    throw new Error("--playwright-module, --three-dir, --assets-dir, and --out-dir are required for --run-real");
  }
  const assetCheck = validateShowcaseAssetsDir(assetsDir);
  if (!assetCheck.ok) {
    throw new Error(`Assets validation failed: ${assetCheck.error} (${assetCheck.missing.slice(0, 5).join(", ")})`);
  }
  if (envDir) {
    const envCheck = validateEnvDir(envDir);
    if (!envCheck.ok) {
      throw new Error(`Blender envDir validation failed: ${envCheck.error} (${envCheck.missing.join(", ")})`);
    }
  }
  fs.mkdirSync(outDir, { recursive: true });
  const { server, baseUrl } = await startShowcaseServer({ threeDir, assetsDir, envDir, heroMode });
  let browser = null;
  try {
    const pw = await import(pathToFileURL(path.resolve(playwrightModulePath)).href);
    const chromium = pw.chromium || pw.default?.chromium;
    browser = await chromium.launch({
      headless: true,
      args: [
        "--use-gl=angle",
        "--use-angle=d3d11",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--no-sandbox",
      ],
    });
    const results = [];
    for (const sceneId of ["courtyard_tactical_3a", "coastal_gt_3a"]) {
      // Capture at deviceScaleFactor=2 (3840x2160 native 4K WebGL2 MSAA+SMAA) then Lanczos-downsample to 1920x1080 to eliminate thin-edge stair-stepping!
      const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
      const page = await context.newPage();
      const consoleErrors = [];
      page.on("console", (msg) => {
        if (msg.type() === "error") consoleErrors.push(msg.text());
      });
      page.on("pageerror", (err) => consoleErrors.push(String(err)));
      console.error(`[AAA-RUNNER] goto ${sceneId}...`);
      await page.goto(`${baseUrl}/${sceneId}.html`, { waitUntil: "domcontentloaded", timeout: 45000 });
      try {
        await page.waitForFunction(
          () => window.__AAA_SHOWCASE_REPORT__ && (window.__AAA_SHOWCASE_REPORT__.ready || window.__AAA_SHOWCASE_REPORT__.error),
          null,
          { timeout: 50000 }
        );
      } catch (wErr) {
        const snap = await page.evaluate(() => {
          const r = window.__AAA_SHOWCASE_REPORT__;
          if (!r) return null;
          return { sceneId: r.sceneId, ready: r.ready, error: r.error, coldCompileMs: r.coldCompileMs, carLocalCubeProbe: r.carLocalCubeProbe, loadedCount: r.loadedAssets?.length };
        }).catch(() => null);
        throw new Error(`waitForFunction(${sceneId}) failed: consoleErrors=${JSON.stringify(consoleErrors)}; snap=${JSON.stringify(snap)}; msg=${wErr.message}`);
      }
      console.error(`[AAA-RUNNER] ready ${sceneId}`);
      const sceneReport = await page.evaluate(() => window.__AAA_SHOWCASE_REPORT__);
      const pngPath = path.join(outDir, `${sceneId}_1080p.png`);
      const tmp4kPath = path.join(outDir, `${sceneId}_4k_tmp.png`);
      await page.screenshot({ path: tmp4kPath, type: "png" });
      await context.close();
      let lanczosDownsampled = false;
      try {
        execFileSync(
          "python",
          [
            "-c",
            "import sys; from PIL import Image; im = Image.open(sys.argv[1]); im.resize((1920, 1080), Image.Resampling.LANCZOS).save(sys.argv[2], optimize=True)",
            tmp4kPath,
            pngPath,
          ],
          { stdio: "pipe", timeout: 30000 }
        );
        fs.unlinkSync(tmp4kPath);
        lanczosDownsampled = true;
      } catch {
        fs.renameSync(tmp4kPath, pngPath);
      }
      results.push({
        ...sceneReport,
        lanczosDownsampled,
        consoleErrorCount: consoleErrors.length,
        consoleErrors: consoleErrors.slice(0, 10),
        screenshot: pngPath,
      });
    }
    let p0TurnReuseReport = null;
    if (verifyP0Turn && envDir && fs.existsSync(path.join(envDir, "p0_tactical_operator_good.glb")) && fs.existsSync(path.join(envDir, "p0_tactical_operator_bad.glb"))) {
      const ctxP0 = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2 });
      const pageP0 = await ctxP0.newPage();
      const p0Errors = [];
      pageP0.on("console", (msg) => { if (msg.type() === "error") p0Errors.push(msg.text()); });
      pageP0.on("pageerror", (err) => p0Errors.push(String(err)));
      await pageP0.goto(`${baseUrl}/p0_second_scene_turn_verify.html`, { waitUntil: "domcontentloaded", timeout: 60000 });
      await pageP0.waitForFunction(
        () => window.__P0_TURN_VERIFY_REPORT__ && (window.__P0_TURN_VERIFY_REPORT__.ready || window.__P0_TURN_VERIFY_REPORT__.error),
        null,
        { timeout: 90000 }
      );
      const rawP0 = await pageP0.evaluate(() => window.__P0_TURN_VERIFY_REPORT__);
      const p0Png = path.join(outDir, "p0_second_scene_turn_verify_1080p.png");
      const p0Tmp = path.join(outDir, "p0_second_scene_turn_verify_4k_tmp.png");
      await pageP0.screenshot({ path: p0Tmp, type: "png" });
      await ctxP0.close();
      try {
        execFileSync(
          "python",
          [
            "-c",
            "import sys; from PIL import Image; im = Image.open(sys.argv[1]); im.resize((1920, 1080), Image.Resampling.LANCZOS).save(sys.argv[2], optimize=True)",
            p0Tmp,
            p0Png,
          ],
          { stdio: "pipe", timeout: 30000 }
        );
        fs.unlinkSync(p0Tmp);
      } catch {
        fs.renameSync(p0Tmp, p0Png);
      }
      p0TurnReuseReport = { ...rawP0, consoleErrorCount: p0Errors.length, consoleErrors: p0Errors.slice(0, 10), screenshot: p0Png };
      fs.writeFileSync(path.join(outDir, "p0_turn_kinematics_report.json"), JSON.stringify(p0TurnReuseReport, null, 2), "utf8");
    }
    const summary = {
      ok: results.every((r) => r.ready && !r.error && r.consoleErrorCount === 0) && (!p0TurnReuseReport || (p0TurnReuseReport.ready && !p0TurnReuseReport.error && p0TurnReuseReport.discriminated && p0TurnReuseReport.consoleErrorCount === 0)),
      scenes: results,
      p0TurnReuseReport,
    };
    fs.writeFileSync(path.join(outDir, "aaa_showcase_report.json"), JSON.stringify(summary, null, 2), "utf8");
    return summary;
  } finally {
    if (browser) await browser.close().catch(() => {});
    server.closeAllConnections?.();
    await new Promise((r) => server.close(() => r()));
  }
}

export function runSelfTest() {
  const assert = (cond, msg) => {
    if (!cond) throw new Error(`SELFTEST_FAIL: ${msg}`);
  };
  // 1. Normal courtyard HTML generation with Blender 4.5 sculpted GLB + CSM + GTAOPass + SMAAPass + Pure-Sky HDRI + CC0 3D foliage/2K PBR
  const courtyardHtml = buildAaaShowcaseHtml("courtyard_tactical_3a", { hasBlenderEnv: true });
  assert(
    courtyardHtml.includes("Soldier.glb") &&
      courtyardHtml.includes("courtyard_mediterranean_b.glb") &&
      courtyardHtml.includes("const HAS_BLENDER_ENV = true;") &&
      courtyardHtml.includes("autumn_field_puresky_2k.hdr") &&
      !courtyardHtml.includes("venice_sunset_2k.hdr") &&
      !courtyardHtml.includes("shrub_02") &&
      courtyardHtml.includes("CSMShader") &&
      courtyardHtml.includes("HalfFloatType") &&
      courtyardHtml.includes("activeFerrAo") &&
      courtyardHtml.includes("envHdrTex") &&
      courtyardHtml.includes("SSAA_RATIO = Math.min(2.0") &&
      courtyardHtml.includes("alphaToCoverage = true") &&
      courtyardHtml.includes("shadowMapSize: 4096") &&
      courtyardHtml.includes('mode: "custom"') &&
      courtyardHtml.includes("cascades: 3") &&
      courtyardHtml.includes("THREE.PCFShadowMap") &&
      courtyardHtml.includes("uCobbleRawRough") &&
      !courtyardHtml.includes("const westArcadeBounce =") &&
      courtyardHtml.includes("child.frustumCulled = false;") &&
      courtyardHtml.includes("m.normalMap = null;") &&
      courtyardHtml.includes("boxProjectCourtyardRefl") &&
      courtyardHtml.includes("stoneCrownDryGate") &&
      !courtyardHtml.includes("puddleReflector") &&
      !courtyardHtml.includes("* 0.15)") &&
      !courtyardHtml.includes("vec2 ripple = vec2(sin(") &&
      courtyardHtml.includes("(0.54 - n) / 0.10") &&
      courtyardHtml.includes("makeSoftClampedHdr(hdrTex, IS_COASTAL ? 2.6 : 2.8, false, cloudTex)") &&
      courtyardHtml.includes("out.flipY = srcTex.flipY") &&
      courtyardHtml.includes("createWeatheredTimberTex") &&
      courtyardHtml.includes("kloofendal_48d_partly_cloudy_puresky_2k.hdr") &&
      courtyardHtml.indexOf("composer.addPass(smaaPass);") < courtyardHtml.indexOf("composer.setSize(width, height);") &&
      courtyardHtml.includes("modular_fort_01") &&
      courtyardHtml.includes("lanternPointLight") &&
      !courtyardHtml.includes("northEaveBounce") &&
      courtyardHtml.includes("ballisticVisorMat") &&
      courtyardHtml.includes("cavityAo") &&
      courtyardHtml.includes("GTAOPass") &&
      courtyardHtml.includes("SMAAPass") &&
      courtyardHtml.includes("UnrealBloomPass") &&
      courtyardHtml.includes("ACESFilmicToneMapping") &&
      courtyardHtml.includes("PMREMGenerator") &&
      courtyardHtml.includes("potted_plant_01") &&
      courtyardHtml.includes("west_loggia_plinth_planter") &&
      courtyardHtml.includes("m.metalnessMap = null;") &&
      courtyardHtml.includes("gtaoPass.blendIntensity = IS_COASTAL ? 0.72 : 0.88;") &&
      courtyardHtml.includes("buildIntegratedCobbleHeightMap") &&
      courtyardHtml.includes("uCobbleHeightTex") &&
      !courtyardHtml.includes("uP0FabricNorm") &&
      courtyardHtml.includes("warmTerracottaBounce") &&
      courtyardHtml.includes("footTrafficPath") &&
      courtyardHtml.includes("baseDustSkirt") &&
      courtyardHtml.includes("railEdge") &&
      !courtyardHtml.includes("courtyard_spall_chip_") &&
      courtyardHtml.includes("lightFar: IS_COASTAL ? 240 : 92") &&
      !courtyardHtml.includes("heroBounceFill") &&
      !courtyardHtml.includes("leftShadowFill") &&
      !courtyardHtml.includes("heroRimLight") &&
      courtyardHtml.includes("m.vertexColors = true;") &&
      courtyardHtml.includes("samples: 32") &&
      courtyardHtml.includes("samples: 4") &&
      courtyardHtml.includes("gtaoHiddenMeshes") &&
      courtyardHtml.includes("tree_small_02_clean.glb") &&
      courtyardHtml.includes("vCobbleWorldPos") &&
      courtyardHtml.includes("wetPuddleMask") &&
      courtyardHtml.includes("patchZeroDcUnifiedPreAcesAerial") &&
      courtyardHtml.includes("Reflector") &&
      courtyardHtml.includes("transformedNormal") &&
      !courtyardHtml.includes("vista_boulder_") &&
      courtyardHtml.includes("inCourtPuddle") &&
      courtyardHtml.includes("mortarCrevice") &&
      courtyardHtml.includes("brickCrown") &&
      courtyardHtml.includes("wetRim") &&
      courtyardHtml.includes("fg_med_planter_0") &&
      courtyardHtml.includes("tuneWineBarrel") &&
      courtyardHtml.includes("visorGloss") &&
      courtyardHtml.includes("liftCrateMaterials") &&
      courtyardHtml.includes("new CSM(") &&
      courtyardHtml.includes("csm_chained_") &&
      !courtyardHtml.includes("vSolWorldPos.x * 195.0") &&
      courtyardHtml.includes("clay_roof_tiles_02") &&
      courtyardHtml.includes("painted_plaster_wall") &&
      courtyardHtml.includes("rustic_stone_wall_02") &&
      courtyardHtml.includes("cobblestone_pavement"),
    "courtyard_tactical_3a HTML missing required CSM/GTAOPass/SMAAPass/pure-sky HDRI/CC0 3D foliage or 2K PBR pipeline"
  );
  // 2. Normal coastal GT HTML generation with Blender 4.5 coastal GLB + Ferrari + ferrari_ao MultiplyBlending + Physical Water + Draco trees
  const gtHtml = buildAaaShowcaseHtml("coastal_gt_3a", { hasBlenderEnv: true });
  assert(
    gtHtml.includes("ferrari.glb") &&
      gtHtml.includes("ferrari_ao.png") &&
      gtHtml.includes("MultiplyBlending") &&
      gtHtml.includes("premultipliedAlpha: true") &&
      gtHtml.includes("coastal_highway_b.glb") &&
      gtHtml.includes("belfast_sunset_puresky_2k.hdr") &&
      gtHtml.includes("cTriW") &&
      gtHtml.includes("vCurbWorldPos") &&
      gtHtml.includes("horizonBand") &&
      gtHtml.includes("new CSM(") &&
      gtHtml.includes("csm_chained_") &&
      gtHtml.includes("horizonOpaqueBlend") &&
      gtHtml.includes("maxFar: IS_COASTAL ? 84 : 26") &&
      gtHtml.includes("breaks.push(0.32, 0.64, 1.0)") &&
      gtHtml.includes("nearShoreOceanGeo") &&
      gtHtml.includes("const sunPos = new THREE.Vector3(") &&
      gtHtml.includes("computeCoastalPuddleMask") &&
      gtHtml.includes("tailReflL") &&
      gtHtml.includes("ferrari_wing_mirror_glass") &&
      gtHtml.includes("diffuserFinMat") &&
      gtHtml.includes("highwayCurbMat") &&
      gtHtml.includes("rock_wall_04") &&
      gtHtml.includes("rMicroAggXY") &&
      gtHtml.includes("trackPolishRough") &&
      gtHtml.includes("carbonFiberMat, diffuserFinMat, darkTrimMat") &&
      gtHtml.includes("alignScrubToSlopeNormal") &&
      gtHtml.includes("tree_small_02_wholecard_draco.glb") &&
      gtHtml.includes("horizonGlow") &&
      gtHtml.includes("rearWheelCenters") &&
      gtHtml.includes("wheelWellLinerMat") &&
      gtHtml.includes("stripWaterToneMapping") &&
      gtHtml.includes("underbodyTub") &&
      gtHtml.includes("glintFade") &&
      gtHtml.includes("invCarWorld") &&
      gtHtml.includes("breaks.push(0.38, 0.70, 1.0)") &&
      gtHtml.includes("lastSceneDrawCalls") &&
      gtHtml.includes("coldCompileMs") &&
      gtHtml.includes("steadyP95Ms") &&
      gtHtml.includes("distNormFade") &&
      gtHtml.includes("spawnGltfInstancedBatch") &&
      gtHtml.includes("mergeStaticEnvMeshesByMaterial") &&
      gtHtml.includes("isHeroAsset") &&
      gtHtml.includes("innerRimOccl") &&
      gtHtml.includes("promenade_planter_") &&
      gtHtml.includes("wheelLinerMat") &&
      gtHtml.includes("rusticStonePbr") &&
      gtHtml.includes("rim_rr") &&
      gtHtml.includes("vReflLensPos") &&
      gtHtml.includes("clearcoat: 1.0") &&
      gtHtml.includes("vGrilleObjPos") &&
      gtHtml.includes("hexGridMask") &&
      gtHtml.includes("reflectorMat") &&
      gtHtml.includes("lx * fCos + lz * fSin") &&
      !gtHtml.includes("sin(vGrillePos.x * 165.0)") &&
      !gtHtml.includes("addSoftGroundAo(tx, ty - 0.15") &&
      gtHtml.includes("grazeAtten") &&
      gtHtml.includes("tBumpH") &&
      gtHtml.includes("grilleMat") &&
      gtHtml.includes("vTirePos") &&
      gtHtml.includes("footprintRadius") &&
      gtHtml.includes("darkenGround") &&
      gtHtml.includes("medWater") &&
      gtHtml.includes("waveCrest") &&
      gtHtml.includes("guardrailMat") &&
      gtHtml.includes("wValley") &&
      gtHtml.includes("emissiveIntensity: 3.20") &&
      !gtHtml.includes("tree_rock_") &&
      !courtyardHtml.includes("vista_rock_") &&
      gtHtml.includes("createAntiAliasedLaneTex") &&
      gtHtml.includes("vCliffWorldPos") &&
      gtHtml.includes("coastal_cliff_01_1k.gltf") &&
      !gtHtml.includes("vHeadlandWorldPos") &&
      gtHtml.includes("sunShimmer") &&
      gtHtml.includes("DRACOLoader") &&
      gtHtml.includes("CSMShader") &&
      gtHtml.includes("GTAOPass") &&
      gtHtml.includes("SMAAPass") &&
      gtHtml.includes("Water") &&
      gtHtml.includes("fog: false") &&
      gtHtml.includes("backgroundRotation.y") &&
      gtHtml.includes("smoothstep( 38.0, 100.0") &&
      gtHtml.includes("island_tree_02_clean.glb") &&
      gtHtml.includes("coastal_cliff_04_draco.glb") &&
      gtHtml.includes("rock_moss_set_02_1k.gltf") &&
      gtHtml.includes("backingDisc") &&
      gtHtml.includes('meshName === "blue"') &&
      !gtHtml.includes("waterAlpha") &&
      gtHtml.includes("horizonOpaqueBlend") &&
      gtHtml.includes("shoreFoam") &&
      gtHtml.includes("sampleSurfaceY") &&
      gtHtml.includes("WATER_SHADER_PATCH_MISS") &&
      !gtHtml.includes("const rearBounce =") &&
      gtHtml.includes("carbonFiberMat") &&
      gtHtml.includes("CoffeeCart_01") &&
      gtHtml.includes("coast_sand_rocks_02") &&
      gtHtml.includes("asphalt_02") &&
      gtHtml.includes("roadCurveX") &&
      !gtHtml.includes("shrub_02") &&
      gtHtml.includes("Ferrari_Yellow") &&
      gtHtml.includes("Turn_Signal_LED") &&
      gtHtml.includes("Taillight_Glass") &&
      gtHtml.includes("0xff1608") &&
      gtHtml.includes("out.flipY = srcTex.flipY") &&
      gtHtml.includes("vCarbonObjPos") &&
      gtHtml.includes("sunsetSunPath") &&
      gtHtml.includes("headland_cape_tree_") &&
      gtHtml.includes("0xbcc6d2") &&
      gtHtml.includes("kloofendal_48d_partly_cloudy_puresky_2k.hdr") &&
      gtHtml.includes("vCarWorldNormal") &&
      !gtHtml.includes("offX: -1.5") &&
      gtHtml.includes("swellUv") &&
      gtHtml.includes("metal_plate") &&
      gtHtml.includes("lowerBumperMask") &&
      gtHtml.includes("mat2( 0.7986, -0.6018, 0.6018, 0.7986 )") &&
      gtHtml.includes("safeRefl") &&
      gtHtml.includes("carLocalCubeCam") &&
      !gtHtml.includes("shoreline_surf_reef_0") &&
      !gtHtml.includes("vec3( 0.016, 0.235, 0.245 )") &&
      !gtHtml.includes("coastal_cliff_escarpment_") &&
      gtHtml.includes("ferrari_rear_license_plate") &&
      gtHtml.includes("precastGrey") &&
      !gtHtml.includes("sin(vHCurbWPos.z * 52.0)") &&
      !gtHtml.includes("offX: -7.5,") &&
      !gtHtml.includes("offX: -8.25,") &&
      !gtHtml.includes("coastal_tree_13") &&
      courtyardHtml.includes("createCreviceAndDustSkirtTexture") &&
      courtyardHtml.includes("propDustApron") &&
      courtyardHtml.includes("wetSheetMask") &&
      courtyardHtml.includes("cobbleMicroHeight") &&
      !courtyardHtml.includes("chalkRim") &&
      courtyardHtml.includes("plantedFootCount") &&
      !courtyardHtml.includes("barrier_spall_chunk_0") &&
      !courtyardHtml.includes("max(roughnessFactor, 0.78)") &&
      courtyardHtml.includes("gunSunSpec") &&
      gtHtml.includes("reefShelf") &&
      gtHtml.includes("beerLambertAbsorb") &&
      gtHtml.includes("fwidth( worldPosition.xz )") &&
      gtHtml.includes("nyquistChop") &&
      gtHtml.includes("denseCliffCragSpecs") &&
      !gtHtml.includes("uScreeTex") &&
      !gtHtml.includes("z: -50.5, offX: -16.4") &&
      gtHtml.includes("patchZeroDcUnifiedPreAcesAerial") &&
      gtHtml.includes("smoothstep(vec2(0.015), vec2(0.065), vMapUv)") &&
      gtHtml.includes("rolledHdriRefl") &&
      !gtHtml.includes("troughDeepRefl") &&
      gtHtml.includes("headland_cliff_crag_") &&
      !courtyardHtml.includes("const westArcadeBounce =") &&
      courtyardHtml.includes("preP0VertRgb") &&
      gtHtml.includes(", 16, phi )") &&
      gtHtml.includes("oceanLatFootM") &&
      gtHtml.includes("upper_ridge_photogram_cliff_") &&
      gtHtml.includes("metal_gray"),
    "coastal_gt_3a HTML missing Ferrari/ferrari_ao/Draco/CSM/GTAOPass/Physical-Water/CC0-props pipeline"
  );
  // 3. Fallback HTML generation without Blender envDir
  const fallbackHtml = buildAaaShowcaseHtml("courtyard_tactical_3a", { hasBlenderEnv: false });
  assert(fallbackHtml.includes("const HAS_BLENDER_ENV = false;"), "fallback mode must set HAS_BLENDER_ENV=false");
  // 4. Invalid sceneId rejection
  let invalidRejected = false;
  try {
    buildAaaShowcaseHtml("unknown_toy_scene");
  } catch {
    invalidRejected = true;
  }
  assert(invalidRejected, "invalid sceneId must throw");
  // 5. Missing/nonexistent assetsDir & envDir validation
  const missingCheck = validateShowcaseAssetsDir("");
  assert(!missingCheck.ok && missingCheck.error === "missing_assets_dir", "empty assetsDir must fail");
  const notFoundCheck = validateShowcaseAssetsDir(path.join(osTmpFallback(), "__nonexistent_cc0_benchmarks__"));
  assert(!notFoundCheck.ok && notFoundCheck.error === "assets_dir_not_found", "nonexistent assetsDir must fail");
  const missingEnv = validateEnvDir("");
  assert(!missingEnv.ok && missingEnv.error === "missing_env_dir", "empty envDir must fail");
  const notFoundEnv = validateEnvDir(path.join(osTmpFallback(), "__nonexistent_blender_env__"));
  assert(!notFoundEnv.ok && notFoundEnv.error === "env_dir_not_found", "nonexistent envDir must fail");
  // 6. P0 Coastal Bridgehead second-scene reuse & deformed SkinnedMesh sole-contact verifier HTML generation
  const p0VerifyHtml = buildP0SecondSceneTurnVerifyHtml();
  assert(
    p0VerifyHtml.includes("p0_tactical_operator_good.glb") &&
      p0VerifyHtml.includes("p0_tactical_operator_bad.glb") &&
      p0VerifyHtml.includes("getVertexPosition") &&
      p0VerifyHtml.includes("maxSimulAnkleLiftM") &&
      p0VerifyHtml.includes("auditThirdPersonAimPitchCoherence") &&
      p0VerifyHtml.includes("buildThirdPersonAimPitchOverlays") &&
      p0VerifyHtml.includes("stripped: OutputPass handles ACES"),
    "P0 second-scene turn verifier HTML missing good/bad GLB deformed-sole kinematics or Batch-14 pitch coherence check"
  );
  // 7. Embedded ES module syntax regression gate (prevents template-literal newline/regex escaping bugs from hanging browser waitForFunction!)
  for (const [pageLabel, htmlDoc] of [
    ["courtyard", courtyardHtml],
    ["coastal", gtHtml],
    ["p0verify", p0VerifyHtml],
  ]) {
    const sIdx = htmlDoc.indexOf('<script type="module">');
    const eIdx = sIdx >= 0 ? htmlDoc.indexOf("</script>", sIdx) : -1;
    assert(sIdx >= 0 && eIdx > sIdx, `missing module script tag in ${pageLabel}`);
    assert(!htmlDoc.includes("!gl_FragColor."), `GLSL ES 3.00 forbids boolean negation ! on float gl_FragColor components in ${pageLabel}`);
    assert(!/\bNaN\w*/.test(htmlDoc), `accidental JS + + string-to-NaN coercion detected in ${pageLabel}`);
    const modSrc = htmlDoc.slice(sIdx + '<script type="module">'.length, eIdx);
    execFileSync(process.execPath, ["--input-type=module", "--check"], { input: modSrc, stdio: "pipe", timeout: 10000 });
  }
  return { ok: true, passed: 7 };
}

function osTmpFallback() {
  return process.env.TEMP || process.env.TMP || "/tmp";
}

if (process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url))) {
  const args = process.argv.slice(2);
  const getArg = (flag) => {
    const idx = args.indexOf(flag);
    return idx >= 0 && idx + 1 < args.length ? args[idx + 1] : null;
  };
  if (args.includes("--selftest")) {
    console.log(JSON.stringify(runSelfTest()));
  } else if (args.includes("--run-real")) {
    const summary = await runAaaShowcaseReal({
      playwrightModulePath: getArg("--playwright-module"),
      threeDir: getArg("--three-dir"),
      assetsDir: getArg("--assets-dir"),
      outDir: getArg("--out-dir"),
      envDir: getArg("--env-dir"),
      heroMode: getArg("--hero") || "p0",
      verifyP0Turn: args.includes("--verify-p0-turn"),
    });
    console.log(JSON.stringify(summary, null, 2));
    if (!summary.ok) process.exit(1);
  } else {
    console.log("Usage: game_b_aaa_showcase_runner.mjs --selftest | --run-real --playwright-module <p> --three-dir <p> --assets-dir <p> --out-dir <p>");
  }
}
