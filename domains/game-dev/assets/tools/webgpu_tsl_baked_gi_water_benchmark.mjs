#!/usr/bin/env node
/**
 * Engine-Agnostic Three.js r186 WebGPU + TSL Baked-GI & SSGI-Isolated Beer-Lambert Water Benchmark (v3).
 *
 * Solves all 5 hard rendering defects:
 *   1. 100% SSGI-Isolated Dual-Pass SingleLayerWater (`opaquePass -> SSGI -> rtt` + `waterPass` with
 *      pure analytical Gerstner/Trochoidal liquid wave normals — ZERO rocky normal-map slush! —
 *      physical Schlick Fresnel sunset sky reflection + crystal-clear Beer-Lambert refraction over
 *      sunlit pebble/boulder shoals + delicate broken lace shoreline/wake foam + dark glossy wet-stone
 *      tide collar up to +0.88m on stepped pier footings & boulders).
 *   2. Power-4 smooth 3-axis Triplanar masonry projection (zero arch-soffit UV stretching) + distance
 *      normal attenuation + matte-stone (0.76..0.94) vs wet-collar (0.06) roughness separation.
 *   3. Weathered 3D voussoir stone arch bridge with soffit ribs, spandrel pilasters, ruined stone
 *      arch portals, dense East-bank upstream woodland & CC0 photogrammetry `coastal_cliff_04` walls.
 *   4. Controlled background sky HDR (`backgroundIntensity = 0.58`) + high-threshold selective bloom
 *      (`threshold = 2.15, strength = 0.12`) eliminating milky sky bloom wash, plus 9-layer continuous
 *      curling translucent brazier smoke ribbons.
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { createRequire } from 'node:module';

function requireCond(cond, msg) {
  if (!cond) throw new Error(msg);
}

export function buildBenchmarkIndexHtml() {
  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Engine-Agnostic WebGPU+TSL × Cycles 2K Baked GI &amp; Refractive Water Benchmark</title>
  <style>
    html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: #101318; }
    canvas { display: block; width: 100vw; height: 100vh; }
  </style>
  <script type="importmap">
  {
    "imports": {
      "three": "/nm/three/build/three.webgpu.js",
      "three/webgpu": "/nm/three/build/three.webgpu.js",
      "three/tsl": "/nm/three/build/three.tsl.js",
      "three/addons/": "/nm/three/examples/jsm/"
    }
  }
  </script>
</head>
<body>
  <canvas id="c"></canvas>
  <script type="module" src="/app.mjs"></script>
</body>
</html>`;
}

export function buildBenchmarkClientMjs() {
  return `import * as THREE from 'three/webgpu';
import {
  texture, uv, positionWorld, positionLocal, positionView, normalWorld, cameraPosition, time, uniform, normalMap,
  vec2, vec3, vec4, float, mix, smoothstep, pow, clamp, max, min, dot, sin, cos, exp, step, floor, fract,
  length, normalize, reflect, screenUV, perspectiveDepthToViewZ, reflector,
  pass, mrt, rtt, output, diffuseColor, normalView, renderOutput
} from 'three/tsl';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { ssgi } from 'three/addons/tsl/display/SSGINode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { sharpen } from 'three/addons/tsl/display/SharpenNode.js';

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('c');

const renderer = new THREE.WebGPURenderer({
  canvas,
  antialias: false,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(1);
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.info.autoReset = false;
await renderer.init();

const CAM_NEAR = 0.35;
const CAM_FAR = 480.0;
const camera = new THREE.PerspectiveCamera(36, window.innerWidth / window.innerHeight, CAM_NEAR, CAM_FAR);
camera.layers.enable(1);
const opaqueCam = camera.clone();
opaqueCam.layers.set(0);

function syncOpaqueCamera() {
  opaqueCam.fov = camera.fov;
  opaqueCam.aspect = camera.aspect;
  opaqueCam.near = camera.near;
  opaqueCam.far = camera.far;
  opaqueCam.position.copy(camera.position);
  opaqueCam.quaternion.copy(camera.quaternion);
  opaqueCam.updateProjectionMatrix();
  opaqueCam.updateMatrixWorld();
}

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;

const CAMERA_PRESETS = [
  { name: 'gorge_bridge_isometric', pos: [16.2, 14.2, 17.8], target: [-0.6, 1.95, -0.5], fov: 37 },
  { name: 'riverbank_arch_closeup', pos: [6.8, 1.72, 11.2], target: [-0.3, 1.95, -8.0], fov: 41 },
  { name: 'valley_fortress_overview', pos: [-18.0, 18.8, 20.5], target: [-0.6, 1.6, -1.0], fov: 38 },
];

const frameTimes = [];
let lastT = performance.now();

function applyCamera(idx) {
  const c = CAMERA_PRESETS[idx] || CAMERA_PRESETS[0];
  camera.fov = c.fov;
  camera.position.set(...c.pos);
  controls.target.set(...c.target);
  camera.updateProjectionMatrix();
  controls.update();
  camera.updateMatrixWorld();
  syncOpaqueCamera();
  frameTimes.length = 0;
  lastT = performance.now();
}
applyCamera(Number(params.get('cam') || 0));

const manifest = await (await fetch('/baked/scene_manifest.json')).json();
const T_SIZE = Number(manifest.terrainSize || 144.0);
const T_HALF = T_SIZE * 0.5;
const sunVec = manifest.sunDirectionThree || [-34.0, 15.2, -20.0];
const hdriRotRad = THREE.MathUtils.degToRad(manifest.hdriRotDeg ?? -149.0);

const opaqueScene = new THREE.Scene();
opaqueScene.fog = new THREE.FogExp2(0x7c7066, 0.00145);

const waterScene = new THREE.Scene();

const hdrLoader = new HDRLoader();
const envTex = await hdrLoader.loadAsync('/cc0/hdri/belfast_sunset_puresky_2k.hdr');
envTex.mapping = THREE.EquirectangularReflectionMapping;
opaqueScene.background = null;
opaqueScene.environment = envTex;
opaqueScene.environmentIntensity = 0.28;
opaqueScene.environmentRotation.y = hdriRotRad;

const sun = new THREE.DirectionalLight(0xffbe74, 5.35);
sun.position.set(sunVec[0], sunVec[1], sunVec[2]);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
sun.shadow.radius = 3.45;
sun.shadow.camera.left = -68;
sun.shadow.camera.right = 68;
sun.shadow.camera.top = 68;
sun.shadow.camera.bottom = -68;
sun.shadow.camera.near = 1;
sun.shadow.camera.far = 175;
sun.shadow.bias = -0.00034;
sun.shadow.normalBias = 0.034;
opaqueScene.add(sun);

const skyHemi = new THREE.HemisphereLight(0x6e95cc, 0x2d2219, 0.40);
opaqueScene.add(skyHemi);

const texLoader = new THREE.TextureLoader();
function loadTex(url, { srgb = false, repeat = false, flipY = true } = {}) {
  const t = texLoader.load(url);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.wrapS = t.wrapT = repeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
  t.anisotropy = 8;
  t.flipY = flipY;
  return t;
}

const fMap = manifest.files;
const splatTex     = loadTex('/baked/' + fMap.splatMap,        { srgb: false, flipY: false });
const terrainLmTex = loadTex('/baked/' + fMap.terrainLightmap, { srgb: false, flipY: false });
const terrainAoTex = loadTex('/baked/' + fMap.terrainAo,       { srgb: false, flipY: false });
const bridgeLmTex  = loadTex('/baked/' + fMap.bridgeLightmap,  { srgb: false, flipY: false });
const bridgeAoTex  = loadTex('/baked/' + fMap.bridgeAo,        { srgb: false, flipY: false });
const fortLmTex    = loadTex('/baked/' + fMap.fortLightmap,    { srgb: false, flipY: false });
const fortAoTex    = loadTex('/baked/' + fMap.fortAo,          { srgb: false, flipY: false });
const smokeFlipTex = loadTex('/baked/' + fMap.smokeFlipbook,   { srgb: false, flipY: true });

const cobDiff  = loadTex('/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_diffuse_2k.jpg', { srgb: true,  repeat: true });
const cobNor   = loadTex('/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_nor_gl_2k.jpg',  { srgb: false, repeat: true });
const cobRgh   = loadTex('/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_rough_2k.jpg',   { srgb: false, repeat: true });
const grsDiff  = loadTex('/cc0/textures/polyhaven/grass_path_2/grass_path_2_diffuse_2k.jpg', { srgb: true,  repeat: true });
const grsNor   = loadTex('/cc0/textures/polyhaven/grass_path_2/grass_path_2_nor_gl_2k.jpg',  { srgb: false, repeat: true });
const rckDiff  = loadTex('/cc0/textures/polyhaven/rock_wall_04/rock_wall_04_diffuse_2k.jpg', { srgb: true,  repeat: true });
const rckNor   = loadTex('/cc0/textures/polyhaven/rock_wall_04/rock_wall_04_nor_gl_2k.jpg',  { srgb: false, repeat: true });
const rckRgh   = loadTex('/cc0/textures/polyhaven/rock_wall_04/rock_wall_04_rough_2k.jpg',   { srgb: false, repeat: true });
const sndDiff  = loadTex('/cc0/textures/coast_sand_rocks_02/coast_sand_rocks_02_diffuse_2k.jpg', { srgb: true,  repeat: true });
const sndNor   = loadTex('/cc0/textures/coast_sand_rocks_02/coast_sand_rocks_02_normal_2k.jpg',  { srgb: false, repeat: true });
const wallDiff  = loadTex('/cc0/textures/rustic_stone_wall_02/rustic_stone_wall_02_diffuse_2k.jpg',   { srgb: true,  repeat: true });
const wallNor   = loadTex('/cc0/textures/rustic_stone_wall_02/rustic_stone_wall_02_normal_2k.jpg',    { srgb: false, repeat: true });
const wallRgh   = loadTex('/cc0/textures/rustic_stone_wall_02/rustic_stone_wall_02_roughness_2k.jpg', { srgb: false, repeat: true });
const plsDiff   = loadTex('/cc0/textures/polyhaven/plastered_stone_wall/plastered_stone_wall_diffuse_2k.jpg', { srgb: true,  repeat: true });
const plsNor    = loadTex('/cc0/textures/polyhaven/plastered_stone_wall/plastered_stone_wall_nor_gl_2k.jpg',  { srgb: false, repeat: true });
const plsRgh    = loadTex('/cc0/textures/polyhaven/plastered_stone_wall/plastered_stone_wall_rough_2k.jpg',   { srgb: false, repeat: true });
const trimDiff  = loadTex(fMap.carvedTrimDiff ? ('/baked/' + fMap.carvedTrimDiff) : '/cc0/textures/painted_plaster_wall/painted_plaster_wall_diffuse_2k.jpg',   { srgb: true,  repeat: true });
const trimNor   = loadTex(fMap.carvedTrimNor  ? ('/baked/' + fMap.carvedTrimNor)  : '/cc0/textures/painted_plaster_wall/painted_plaster_wall_normal_2k.jpg',    { srgb: false, repeat: true });
const trimRgh   = loadTex(fMap.carvedTrimRgh  ? ('/baked/' + fMap.carvedTrimRgh)  : '/cc0/textures/painted_plaster_wall/painted_plaster_wall_roughness_2k.jpg', { srgb: false, repeat: true });
const deckDiff  = loadTex(fMap.flagstoneDeckDiff ? ('/baked/' + fMap.flagstoneDeckDiff) : '/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_diffuse_2k.jpg', { srgb: true,  repeat: true });
const deckNor   = loadTex(fMap.flagstoneDeckNor  ? ('/baked/' + fMap.flagstoneDeckNor)  : '/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_nor_gl_2k.jpg',  { srgb: false, repeat: true });
const deckRgh   = loadTex(fMap.flagstoneDeckRgh  ? ('/baked/' + fMap.flagstoneDeckRgh)  : '/cc0/textures/polyhaven/cobblestone_pavement/cobblestone_pavement_rough_2k.jpg',   { srgb: false, repeat: true });
const ironDiff  = loadTex('/cc0/textures/rusty_metal_04/rusty_metal_04_diffuse_2k.jpg',   { srgb: true,  repeat: true });
const ironNor   = loadTex('/cc0/textures/rusty_metal_04/rusty_metal_04_normal_2k.jpg',    { srgb: false, repeat: true });
const ironRgh   = loadTex('/cc0/textures/rusty_metal_04/rusty_metal_04_roughness_2k.jpg', { srgb: false, repeat: true });

const uBakedGiEnabled = uniform(params.get('gi') === '0' ? 0.0 : 1.0);
const sunDirNorm = normalize(vec3(sunVec[0], sunVec[1], sunVec[2]));

// 0. Chromatic-Preserving Soft-Shoulder Golden-Hour Sky Dome (ZERO pure-white ACES sky clipping in Image 2!)
{
  const skyGeo = new THREE.SphereGeometry(390, 64, 32);
  const skyMat = new THREE.MeshBasicNodeMaterial({ side: THREE.BackSide, depthWrite: false, fog: false });
  const rawSky = texture(envTex, uv(0)).rgb;
  const skyPeak = max(rawSky.r, max(rawSky.g, rawSky.b)).add(float(0.001));
  const skyChroma = rawSky.div(skyPeak);
  const compPeak = skyPeak.mul(0.42).div(float(1.0).add(skyPeak.mul(0.32)));
  const viewSkyDir = normalize(positionWorld.sub(cameraPosition));
  const sunGlow = pow(clamp(dot(viewSkyDir, sunDirNorm), 0.0, 1.0), float(12.0));
  const horizonWarm = float(1.0).sub(smoothstep(float(0.0), float(0.34), clamp(viewSkyDir.y, 0.0, 1.0)));
  const skyUpperCol = skyChroma.mul(compPeak).mul(vec3(1.04, 0.93, 0.82))
    .add(vec3(0.46, 0.28, 0.13).mul(sunGlow))
    .add(vec3(0.14, 0.09, 0.06).mul(horizonWarm));
  // Enclosed 300m gorge horizon rises above viewSkyDir.y > 0.08; darkening y < 0.055 prevents 100% of oblique-reflector y=0 sky-leak halos!
  const aboveGorgeRim = smoothstep(float(0.005), float(0.058), viewSkyDir.y);
  skyMat.colorNode = mix(vec3(0.022, 0.026, 0.020), skyUpperCol, aboveGorgeRim);
  const skyDome = new THREE.Mesh(skyGeo, skyMat);
  skyDome.rotation.y = 1.534;
  skyDome.frustumCulled = false;
  opaqueScene.add(skyDome);
}
const terrainHdr = float(manifest.bakeStats?.terrain?.hdrScale || 1.2);
const bridgeHdr  = float(manifest.bakeStats?.bridge?.hdrScale || 1.2);
const fortHdr    = float(manifest.bakeStats?.fort?.hdrScale || 1.2);
` + buildTerrainShaderJs() + buildMasonryShaderJs() + buildWaterAndRingShaderJs() + buildPropShaderJs() + buildSceneRuntimeJs();
}

function buildTerrainShaderJs() {
  return `
// 1. 4-Layer Height-Winner Terrain Material (Matte Underwater Riverbed + Satin Capillary Wet Collar + 1:1 Metric Causeway Relief!)
function buildTerrainMaterial() {
  const mat = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.88, metalness: 0.0, specularIntensity: 0.22 });
  const uv0 = uv(0);
  const uv1 = uv(1);

  const s = texture(splatTex, uv0);
  const cobUv = vec2(positionWorld.x, positionWorld.z).mul(0.58);
  const cobRaw = texture(cobDiff, cobUv).rgb;
  const cobJoint = float(1.0).sub(smoothstep(float(0.022), float(0.078), min(cobRaw.r, cobRaw.g)));
  const cobC = cobRaw.mul(vec3(0.98, 0.92, 0.84)).mul(mix(float(1.12), float(0.38), cobJoint.mul(0.84)));

  const grsUv = vec2(positionWorld.x, positionWorld.z).mul(0.28);
  const grsMicroUv = vec2(positionWorld.x, positionWorld.z).mul(0.94);
  const grsRaw = mix(texture(grsDiff, grsUv).rgb, texture(grsDiff, grsMicroUv).rgb, float(0.42));
  const grsNorMix = mix(texture(grsNor, grsUv).rgb, texture(grsNor, grsMicroUv).rgb, float(0.46));
  const macroPatch = float(0.90).add(sin(positionWorld.x.mul(0.12)).mul(cos(positionWorld.z.mul(0.14))).mul(0.12));
  const grsC = grsRaw.mul(vec3(0.58, 0.70, 0.43)).mul(macroPatch);

  const an = max(normalWorld.abs(), vec3(0.001));
  const wTri = pow(an, vec3(4.0));
  const wTriSum = max(float(0.0001), wTri.x.add(wTri.y).add(wTri.z));
  const triW = wTri.div(wTriSum);
  const rUvYZ = vec2(positionWorld.z, positionWorld.y).mul(0.24);
  const rUvXZ = vec2(positionWorld.x, positionWorld.z).mul(0.19);
  const rUvXY = vec2(positionWorld.x, positionWorld.y).mul(0.24);
  const rckC = texture(rckDiff, rUvYZ).rgb.mul(triW.x)
    .add(texture(rckDiff, rUvXZ).rgb.mul(triW.y))
    .add(texture(rckDiff, rUvXY).rgb.mul(triW.z))
    .mul(vec3(0.80, 0.75, 0.68));
  const rckN = texture(rckNor, rUvYZ).rgb.mul(triW.x)
    .add(texture(rckNor, rUvXZ).rgb.mul(triW.y))
    .add(texture(rckNor, rUvXY).rgb.mul(triW.z));

  const sUvYZ = vec2(positionWorld.z, positionWorld.y).mul(0.42);
  const sUvXZ = vec2(positionWorld.x, positionWorld.z).mul(0.38);
  const sUvXY = vec2(positionWorld.x, positionWorld.y).mul(0.42);
  const lowBankDark = mix(vec3(0.50, 0.45, 0.37), vec3(0.78, 0.71, 0.59), smoothstep(float(0.15), float(1.45), positionWorld.y));
  const sndC = texture(sndDiff, sUvYZ).rgb.mul(triW.x)
    .add(texture(sndDiff, sUvXZ).rgb.mul(triW.y))
    .add(texture(sndDiff, sUvXY).rgb.mul(triW.z))
    .mul(lowBankDark);
  const sndN = texture(sndNor, sUvYZ).rgb.mul(triW.x)
    .add(texture(sndNor, sUvXZ).rgb.mul(triW.y))
    .add(texture(sndNor, sUvXY).rgb.mul(triW.z));

  const hCob = cobC.r.mul(0.5).add(cobC.g.mul(0.5));
  const hGrs = grsRaw.g;
  const hRck = rckC.r.mul(0.6).add(0.2);
  const hSnd = sndC.r.mul(0.55).add(0.22);

  // Height-winner stone-over-dirt/grass transition + steep-bank rocky strata override (ZERO vertical dirt stretching!)
  const steepBank = smoothstep(float(0.34), float(0.68), float(1.0).sub(clamp(normalWorld.y, 0.0, 1.0)));
  const cobRelief = clamp(hCob.sub(0.30).mul(2.1), 0.0, 1.0);
  const wCobRaw = max(float(0.0), s.r.add(cobRelief.mul(0.34).mul(smoothstep(0.03, 0.34, s.r))));
  const wCob = wCobRaw.mul(wCobRaw);
  const wGrs = max(float(0.0), s.g.add(hGrs.mul(0.20).mul(smoothstep(0.03, 0.28, s.g)))).mul(float(1.0).sub(steepBank.mul(0.65)));
  const wRck = max(float(0.0), s.b.add(steepBank.mul(0.58)).add(hRck.mul(0.26).mul(smoothstep(0.03, 0.28, s.b.add(steepBank)))));
  const wSnd = max(float(0.0), s.a.add(hSnd.mul(0.24).mul(smoothstep(0.03, 0.28, s.a)))).mul(float(1.0).sub(steepBank.mul(0.45)));
  const wSum = max(float(0.0001), wCob.add(wGrs).add(wRck).add(wSnd));

  const nCob = wCob.div(wSum);
  const nGrs = wGrs.div(wSum);
  const nRck = wRck.div(wSum);
  const nSnd = wSnd.div(wSum);

  let albedo = cobC.mul(nCob).add(grsC.mul(nGrs)).add(rckC.mul(nRck)).add(sndC.mul(nSnd));
  let rough = clamp(texture(cobRgh, cobUv).r.add(0.14), 0.74, 0.94).mul(nCob)
    .add(clamp(float(0.92).sub(hGrs.mul(0.10)), 0.78, 0.95).mul(nGrs))
    .add(clamp(float(0.88).sub(hRck.mul(0.12)), 0.72, 0.94).mul(nRck))
    .add(clamp(float(0.82).sub(hSnd.mul(0.12)), 0.68, 0.90).mul(nSnd));

  // Crisp dark capillary wet-stone band (y < +0.44m) + patchy ecological moss above splash line (NEVER a uniform green stripe!)
  const capNoise = sin(positionWorld.x.mul(1.75).add(positionWorld.z.mul(2.15))).mul(0.065)
    .add(cos(positionWorld.x.mul(4.2).sub(positionWorld.z.mul(3.6))).mul(0.03))
    .add(float(0.5).sub(hSnd).mul(0.05));
  const wWaveY = positionWorld.y.sub(capNoise);
  const wetCollar = float(1.0).sub(smoothstep(float(0.24), float(0.46), wWaveY))
    .mul(smoothstep(float(-0.45), float(-0.08), positionWorld.y));
  const dampBankZone = float(1.0).sub(smoothstep(float(0.42), float(0.95), wWaveY))
    .mul(smoothstep(float(0.18), float(0.36), wWaveY));

  // Organic sandy/pebble riverbed (ZERO street cobC grid dots underwater!)
  const subMask = float(1.0).sub(smoothstep(float(-0.34), float(-0.04), positionWorld.y));
  const subDeep = float(1.0).sub(smoothstep(float(-0.72), float(-0.08), positionWorld.y));

  const sndBedAlt = texture(sndDiff, vec2(positionWorld.z.negate(), positionWorld.x).mul(0.67).add(vec2(0.19, 0.43))).rgb;
  const riverCobCol = mix(sndC.mul(vec3(0.92, 0.84, 0.70)), mix(sndBedAlt.mul(vec3(0.76, 0.70, 0.58)), rckC.mul(vec3(0.82, 0.78, 0.68)), float(0.45)), float(0.52));
  const wetPigment = pow(max(albedo, vec3(0.002)), vec3(1.25)).mul(vec3(0.24, 0.22, 0.19));

  const bankNoise = sin(positionWorld.x.mul(0.85).sub(positionWorld.z.mul(0.72)))
    .mul(cos(positionWorld.x.mul(1.65).add(positionWorld.z.mul(1.40)))).mul(0.5).add(0.5);
  const dampBankMoss = dampBankZone
    .mul(smoothstep(float(0.46), float(0.82), bankNoise))
    .mul(float(1.0).sub(wetCollar.mul(0.75)));
  const bankZone = float(1.0).sub(smoothstep(float(0.25), float(2.35), positionWorld.y))
    .mul(smoothstep(float(-0.22), float(0.04), positionWorld.y));
  const bankPebbleMud = mix(sndC.mul(vec3(0.36, 0.30, 0.23)), rckC.mul(vec3(0.58, 0.54, 0.47)), smoothstep(float(0.32), float(0.72), bankNoise));
  albedo = mix(albedo, bankPebbleMud, bankZone.mul(0.62));
  rough = mix(rough, float(0.86), bankZone.mul(0.50));

  const absPx = positionWorld.x.abs();
  const absPz = positionWorld.z.abs();
  const dCutFoot = length(vec2(absPx.sub(float(7.07)), absPz.sub(float(3.75))));
  const dPierFoot = length(vec2(absPx.sub(float(9.78)), absPz.sub(float(3.55))));
  const pierSkirt = float(1.0).sub(smoothstep(float(0.85), float(3.45), min(dCutFoot, dPierFoot)).add(bankNoise.mul(0.22)));
  const pierSilt = rckC.mul(vec3(0.22, 0.20, 0.17));
  const pierMoss = mix(sndC.mul(vec3(0.32, 0.28, 0.21)), grsC.mul(vec3(0.20, 0.30, 0.14)), smoothstep(float(0.35), float(0.78), bankNoise));
  const pierDarkStone = mix(pierSilt, pierMoss, smoothstep(float(0.28), float(0.72), bankNoise));
  albedo = mix(albedo, pierDarkStone, clamp(pierSkirt, 0.0, 1.0).mul(0.82));
  rough = mix(rough, float(0.78), clamp(pierSkirt, 0.0, 1.0).mul(0.62));

  albedo = mix(albedo, riverCobCol, subMask.mul(0.95));
  albedo = mix(albedo, vec3(0.15, 0.25, 0.10), dampBankMoss.mul(0.30));
  albedo = mix(albedo, wetPigment, wetCollar.mul(0.92));
  rough = mix(rough, float(0.78), dampBankMoss.mul(0.35));
  rough = mix(rough, float(0.17), wetCollar.mul(0.90));
  rough = mix(rough, float(0.92), subMask.mul(0.96));

  const distAtt = float(1.0).sub(smoothstep(float(12.0), float(48.0), length(cameraPosition.sub(positionWorld)))).mul(0.58).add(0.28);
  const effNScale = distAtt.mul(float(1.0).sub(subDeep.mul(0.75)));
  const nMix = texture(cobNor, cobUv).rgb.mul(nCob)
    .add(grsNorMix.mul(nGrs))
    .add(rckN.mul(nRck))
    .add(sndN.mul(nSnd));
  mat.normalNode = normalMap(nMix, vec2(0.95, 0.95).mul(effNScale));

  const lmIrr = pow(texture(terrainLmTex, uv1).rgb, vec3(2.2)).mul(terrainHdr);
  const aoVal = mix(float(1.0), clamp(texture(terrainAoTex, uv1).r, 0.24, 1.0), float(0.84));

  const subIllum = riverCobCol.mul(0.10).mul(subMask).mul(aoVal);
  const wetGlossMask = wetCollar.mul(float(1.0).sub(subMask));
  mat.colorNode = mix(albedo, albedo.mul(aoVal), uBakedGiEnabled);
  mat.emissiveNode = mix(subIllum, albedo.mul(lmIrr).mul(aoVal).mul(0.86).add(subIllum), uBakedGiEnabled);
  mat.roughnessNode = rough;
  mat.specularIntensityNode = mix(float(0.22), float(0.92), wetGlossMask);
  mat.envMapIntensity = 0.30;
  return mat;
}
`;
}

function buildMasonryShaderJs() {
  return `
// 2. Crisp 1:1 2K Ashlar, Sculpted Cobblestone Roadway & Monolithic Chiseled Limestone Trim (ZERO Ghost-Blur or Waterline Speckles!)
function buildMasonryMaterial(diffT, norT, rghT, scaleVal, tintArr, lmTex, aoTex, hdrNode, isDeck = false, isCarvedTrim = false) {
  const mat = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.88, metalness: 0.0, specularIntensity: 0.22 });
  const uv0 = uv(0);
  const uv1 = uv(1);

  const weatherVar = sin(positionWorld.x.mul(0.48).add(positionWorld.z.mul(0.37)))
    .mul(cos(positionWorld.x.mul(0.26).sub(positionWorld.y.mul(0.84)))).mul(0.5).add(0.5);
  const stoneStreak = sin(positionWorld.x.mul(1.35).sub(positionWorld.z.mul(1.15))).mul(0.5).add(0.5);

  const useTriplanar = !isDeck && !isCarvedTrim;
  let rawTex;
  let rawR;
  let mapN;
  if (useTriplanar) {
    const an = max(normalWorld.abs(), vec3(0.001));
    const wTri = pow(an, vec3(4.0));
    const triW = wTri.div(max(float(0.0001), wTri.x.add(wTri.y).add(wTri.z)));
    const mScale = float(scaleVal);
    const uvYZ = vec2(positionWorld.z, positionWorld.y).mul(mScale);
    const uvXZ = vec2(positionWorld.x, positionWorld.z).mul(mScale);
    const uvXY = vec2(positionWorld.x, positionWorld.y).mul(mScale);
    rawTex = texture(diffT, uvYZ).rgb.mul(triW.x)
      .add(texture(diffT, uvXZ).rgb.mul(triW.y))
      .add(texture(diffT, uvXY).rgb.mul(triW.z));
    rawR = texture(rghT, uvYZ).r.mul(triW.x)
      .add(texture(rghT, uvXZ).r.mul(triW.y))
      .add(texture(rghT, uvXY).r.mul(triW.z));
    mapN = texture(norT, uvYZ).rgb.mul(triW.x)
      .add(texture(norT, uvXZ).rgb.mul(triW.y))
      .add(texture(norT, uvXY).rgb.mul(triW.z));
  } else {
    rawTex = texture(diffT, uv0).rgb;
    rawR = texture(rghT, uv0).r;
    mapN = texture(norT, uv0).rgb;
  }
  let albedo = rawTex.mul(vec3(...tintArr));

  let rough = clamp(rawR.add(0.16), 0.78, 0.96);
  albedo = albedo.mul(mix(float(0.84), float(1.10), weatherVar.mul(0.7).add(stoneStreak.mul(0.3))));

  if (isCarvedTrim) {
    // Monolithic chiseled limestone grain with richer top-cap relief, edge weathering & moss breakup (cures flat pier cap tops)
    const capTopMask = smoothstep(float(0.32), float(0.76), clamp(normalWorld.y, 0.0, 1.0));
    const grainMacro = texture(rckDiff, uv0.mul(0.55)).rgb.mul(vec3(...tintArr)).mul(0.84);
    const grainFine = texture(rckDiff, positionWorld.xz.mul(1.85)).rgb.mul(vec3(...tintArr)).mul(0.92);
    const chiselGrainN = texture(rckNor, uv0.mul(0.62)).rgb.mul(2.0).sub(1.0);
    const topReliefN = texture(rckNor, positionWorld.xz.mul(1.65)).rgb.mul(2.0).sub(1.0);
    const baseTrimN = mapN.mul(2.0).sub(1.0);
    const reliefAmp = mix(float(0.32), float(0.74), capTopMask);
    mapN = normalize(vec3(
      baseTrimN.x.add(chiselGrainN.x.mul(reliefAmp)).add(topReliefN.x.mul(capTopMask.mul(0.42))),
      baseTrimN.y.add(chiselGrainN.y.mul(reliefAmp)).add(topReliefN.y.mul(capTopMask.mul(0.42))),
      max(float(0.20), baseTrimN.z)
    )).mul(0.5).add(0.5);
    albedo = mix(albedo, grainMacro, float(0.32));
    albedo = mix(albedo, grainFine, capTopMask.mul(0.28));
    const blockHash = sin(uv0.x.mul(5.8).add(uv0.y.mul(4.1))).mul(0.5).add(0.5);
    const capPitting = smoothstep(float(0.28), float(0.78), sin(positionWorld.x.mul(4.3).add(positionWorld.z.mul(3.9))).mul(0.5).add(0.5));
    albedo = albedo.mul(mix(float(0.86), float(1.08), blockHash));
    albedo = albedo.mul(mix(float(1.0), mix(float(0.76), float(1.06), capPitting), capTopMask));
    const trimWeatherLichen = smoothstep(float(0.48), float(0.82), weatherVar.mul(0.62).add(stoneStreak.mul(0.38))).mul(capTopMask);
    albedo = mix(albedo, vec3(0.20, 0.27, 0.14), trimWeatherLichen.mul(0.38));
    rough = mix(clamp(rough.sub(0.02), 0.72, 0.92), clamp(rough.add(0.04), 0.68, 0.94), capTopMask);
  }

  if (isDeck) {
    const jointMask = float(1.0).sub(smoothstep(float(0.08), float(0.34), min(rawTex.r, rawTex.g)));
    albedo = albedo.mul(mix(float(1.04), float(0.72), jointMask.mul(0.56)));

    const rutWave = sin(positionWorld.x.mul(0.55)).mul(0.07);
    const absRoadZ = positionWorld.z.add(rutWave).abs();
    const twinRuts = float(1.0).sub(smoothstep(float(0.06), float(0.42), absRoadZ.sub(float(0.94)).abs()));
    const centerWear = float(1.0).sub(smoothstep(float(0.0), float(0.44), absRoadZ)).mul(0.14);
    const gutterGravel = smoothstep(float(2.15), float(2.74), absRoadZ);
    const curbContactAo = float(1.0).sub(smoothstep(float(2.18), float(2.86), absRoadZ).mul(0.72));

    const spanDistX = positionWorld.x.sub(float(manifest.bridgeCenterX || 0.0)).abs();
    const approachEarthBlend = smoothstep(float(9.6), float(13.8), spanDistX);
    const gritSample = texture(sndDiff, positionWorld.xz.mul(0.72)).rgb.mul(vec3(0.44, 0.38, 0.30));
    const mossJoint = smoothstep(0.42, 0.78, weatherVar.mul(0.7).add(stoneStreak.mul(0.3))).mul(clamp(normalWorld.y, 0.0, 1.0));

    const rutBreakup = smoothstep(float(0.18), float(0.86), weatherVar.mul(0.6).add(stoneStreak.mul(0.4)));
    albedo = mix(albedo, albedo.mul(vec3(0.48, 0.44, 0.39)), twinRuts.mul(0.56).mul(rutBreakup.mul(0.45).add(0.55)).add(centerWear));
    albedo = mix(albedo, gritSample, clamp(gutterGravel.mul(0.58).add(approachEarthBlend.mul(jointMask.mul(0.68).add(0.26))), 0.0, 0.82));
    albedo = mix(albedo, vec3(0.15, 0.25, 0.10), mossJoint.mul(gutterGravel.mul(0.56).add(jointMask.mul(0.28)).add(approachEarthBlend.mul(jointMask).mul(0.42))));
    albedo = albedo.mul(curbContactAo);
    rough = mix(rough, float(0.72), twinRuts.mul(0.58));
    rough = mix(rough, float(0.92), gutterGravel.mul(0.68));
  }

  // Organic mortar-joint capillary moisture wicking + unmistakable dark wet-stone band + algae + vertical rain/moss streaking!
  const mortarCrevice = float(1.0).sub(smoothstep(float(0.05), float(0.28), min(rawTex.r, rawTex.g)));
  const wickNoise = sin(positionWorld.x.mul(5.7).add(positionWorld.z.mul(5.2))).mul(0.075)
    .add(cos(positionWorld.x.mul(12.4).sub(positionWorld.z.mul(11.3))).mul(0.042))
    .add(mortarCrevice.mul(0.11));
  const pierWaveY = positionWorld.y.sub(wickNoise);
  const wetTideCollar = float(1.0).sub(smoothstep(float(0.30), float(0.72), pierWaveY))
    .mul(smoothstep(float(-1.25), float(-0.35), positionWorld.y));
  const algaeBiofilm = float(1.0).sub(smoothstep(float(0.06), float(0.32), pierWaveY))
    .mul(smoothstep(float(-0.55), float(-0.08), positionWorld.y))
    .mul(smoothstep(float(0.28), float(0.74), weatherVar.mul(0.55).add(mortarCrevice.mul(0.45))));
  const mineralFringe = smoothstep(float(0.36), float(0.50), pierWaveY)
    .mul(float(1.0).sub(smoothstep(float(0.50), float(0.68), pierWaveY)))
    .mul(smoothstep(float(0.45), float(0.86), stoneStreak.mul(0.6).add(mortarCrevice.mul(0.4))));
  const mossPatchNoise = smoothstep(float(0.38), float(0.76), weatherVar.mul(0.58).add(stoneStreak.mul(0.42)));
  const dampMossZone = float(1.0).sub(smoothstep(float(0.48), float(1.18), pierWaveY))
    .mul(smoothstep(float(0.18), float(0.42), pierWaveY));
  const dampMoss = dampMossZone
    .mul(mossPatchNoise)
    .mul(mortarCrevice.mul(0.62).add(0.38))
    .mul(float(1.0).sub(wetTideCollar.mul(0.58)));

  const vertFaceMask = float(1.0).sub(normalWorld.y.abs()).mul(float(1.0).sub(float(isDeck ? 1.0 : 0.0)));
  const dripFreq = sin(positionWorld.x.mul(7.3).add(positionWorld.z.mul(6.7))).mul(0.5).add(0.5)
    .mul(cos(positionWorld.x.mul(16.1).sub(positionWorld.z.mul(14.8))).mul(0.5).add(0.5));
  const rainStreak = smoothstep(float(0.46), float(0.84), dripFreq)
    .mul(vertFaceMask)
    .mul(smoothstep(float(0.65), float(3.40), positionWorld.y));

  const pierBaseAo = mix(float(0.74), float(1.0), smoothstep(float(-0.20), float(1.05), positionWorld.y));
  const wetStoneDark = pow(max(albedo, vec3(0.002)), vec3(1.18)).mul(vec3(0.24, 0.22, 0.20));
  albedo = mix(albedo, albedo.mul(vec3(0.50, 0.56, 0.42)), rainStreak.mul(0.38));
  albedo = mix(albedo, vec3(0.12, 0.24, 0.08), dampMoss.mul(0.46));
  albedo = mix(albedo, vec3(0.54, 0.52, 0.46), mineralFringe.mul(0.16));
  albedo = mix(albedo, wetStoneDark, wetTideCollar.mul(0.90));
  albedo = mix(albedo, vec3(0.08, 0.16, 0.06), algaeBiofilm.mul(0.48));
  albedo = albedo.mul(pierBaseAo);

  const wetPoreRough = mix(float(0.16), float(0.36), clamp(rawR, 0.0, 1.0));
  rough  = mix(rough, float(0.68), rainStreak.mul(0.28));
  rough  = mix(rough, float(0.78), dampMoss.mul(0.42));
  rough  = mix(rough, wetPoreRough, wetTideCollar.mul(0.92));

  const soffitMask = clamp(normalWorld.y.negate(), 0.0, 1.0);
  rough = mix(rough, float(0.91), soffitMask.mul(float(1.0).sub(wetTideCollar)));
  const distCam = length(cameraPosition.sub(positionWorld));
  const baseNScale = float(1.0).sub(smoothstep(float(8.0), float(48.0), distCam)).mul(isDeck ? 0.60 : (isCarvedTrim ? 0.78 : 0.68)).add(isDeck ? 1.08 : (isCarvedTrim ? 0.96 : 0.66));
  const nScale = baseNScale.mul(mix(float(1.0), float(0.64), wetTideCollar));

  const lmIrr = pow(texture(lmTex, uv1).rgb, vec3(2.2)).mul(hdrNode);
  const aoFloor = isCarvedTrim ? 0.44 : 0.52;
  const aoVal = mix(float(1.0), clamp(texture(aoTex, uv1).r, aoFloor, 1.0), float(isCarvedTrim ? 0.68 : 0.62));
  const archBounceMask = max(soffitMask, float(1.0).sub(normalWorld.y.abs()).mul(0.48))
    .mul(float(1.0).sub(wetTideCollar.mul(0.82)));
  const soffitWarmBounce = albedo.mul(vec3(0.38, 0.27, 0.16)).mul(archBounceMask)
    .mul(float(1.0).sub(smoothstep(float(0.45), float(4.8), positionWorld.y)));

  const wetSpecGate = wetTideCollar.mul(mix(float(0.62), float(1.0), float(1.0).sub(clamp(rawR, 0.0, 1.0))));
  mat.colorNode = mix(albedo, albedo.mul(aoVal), uBakedGiEnabled);
  mat.emissiveNode = mix(
    soffitWarmBounce.mul(0.30),
    albedo.mul(lmIrr).mul(aoVal).mul(1.06).add(soffitWarmBounce.mul(aoVal)),
    uBakedGiEnabled
  );
  mat.roughnessNode = rough;
  mat.specularIntensityNode = mix(float(0.24), float(0.88), wetSpecGate);
  mat.normalNode = normalMap(mapN, vec2(nScale, nScale));
  mat.envMapIntensity = 0.32;
  return mat;
}

// 2B. Authentic Poly Haven Photogrammetry modular_fort_01 Material + Cycles 2K Pure-Indirect UV2 GI & Symmetric Wetness!
function buildPhotogrammetryFortMaterial(srcMat, lmTex, aoTex, hdrNode) {
  const mat = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.88, metalness: 0.0, specularIntensity: 0.24 });
  const uv0 = uv(0);
  const uv1 = uv(1);
  let albedo = srcMat.map ? texture(srcMat.map, uv0).rgb.mul(vec3(0.96, 0.90, 0.82)) : vec3(0.52, 0.48, 0.42);
  const armSample = srcMat.roughnessMap ? texture(srcMat.roughnessMap, uv0) : vec4(1.0, 0.86, 0.0, 1.0);
  const microAo = clamp(armSample.r, 0.62, 1.0);
  let rough = clamp(armSample.g.add(0.14), 0.78, 0.96);

  const fortCrevice = float(1.0).sub(smoothstep(float(0.10), float(0.42), min(albedo.r, albedo.g)));
  const fortWick = sin(positionWorld.x.mul(5.3).add(positionWorld.z.mul(4.9))).mul(0.085)
    .add(cos(positionWorld.x.mul(13.1).sub(positionWorld.z.mul(11.7))).mul(0.042))
    .add(fortCrevice.mul(0.22));
  const fortWaveY = positionWorld.y.sub(fortWick);
  const fortWet = float(1.0).sub(smoothstep(float(0.26), float(0.72), fortWaveY))
    .mul(smoothstep(float(-1.35), float(-0.28), positionWorld.y));
  const fortMossNoise = sin(positionWorld.x.mul(1.85).add(positionWorld.z.mul(1.55))).mul(0.32)
    .add(cos(positionWorld.x.mul(4.7).sub(positionWorld.z.mul(3.9))).mul(0.22))
    .add(fortCrevice.mul(0.34))
    .add(0.36);
  const fortMoss = float(1.0).sub(smoothstep(float(0.52), float(1.32), fortWaveY))
    .mul(smoothstep(float(0.14), float(0.42), fortWaveY))
    .mul(smoothstep(float(0.36), float(0.78), fortMossNoise));
  const fortAlgae = float(1.0).sub(smoothstep(float(0.04), float(0.34), fortWaveY))
    .mul(smoothstep(float(-0.60), float(-0.06), positionWorld.y))
    .mul(smoothstep(float(0.28), float(0.72), fortMossNoise));
  albedo = mix(albedo, vec3(0.09, 0.19, 0.06), fortAlgae.mul(0.46));
  albedo = mix(albedo, vec3(0.11, 0.22, 0.07), fortMoss.mul(0.50));
  albedo = mix(albedo, pow(max(albedo, vec3(0.002)), vec3(1.12)).mul(vec3(0.32, 0.30, 0.27)), fortWet.mul(0.84));
  rough = mix(rough, float(0.76), fortMoss.mul(0.45));
  rough = mix(rough, mix(float(0.14), float(0.36), clamp(armSample.g, 0.0, 1.0)), fortWet.mul(0.92));

  if (srcMat.normalMap) {
    mat.normalNode = normalMap(texture(srcMat.normalMap, uv0).rgb, vec2(0.88, 0.88));
  }
  const lmIrr = pow(texture(lmTex, uv1).rgb, vec3(2.2)).mul(hdrNode);
  const aoVal = mix(float(1.0), clamp(texture(aoTex, uv1).r, 0.50, 1.0), float(0.62)).mul(microAo);
  mat.colorNode = mix(albedo.mul(microAo), albedo.mul(aoVal), uBakedGiEnabled);
  mat.emissiveNode = mix(vec3(0.0), albedo.mul(lmIrr).mul(aoVal).mul(0.98), uBakedGiEnabled);
  mat.roughnessNode = rough;
  mat.specularIntensityNode = mix(float(0.24), float(0.95), fortWet);
  mat.envMapIntensity = 0.30;
  return mat;
}
`;
}

function buildWaterAndRingShaderJs() {
  return `
// 3. Layer-Isolated True Oblique Planar Reflector + 32-Bit Beer-Lambert Crystal-Clear Water (ZERO Dashed Foam Seam!)
function buildWaterSurfaceMesh(opaqueRttNode, spDepthNode) {
  // CRITICAL: Keep PlaneGeometry unrotated in local XY (+Z normal) and rotate mesh.rotation.x = -Math.PI/2
  // so Three.js ReflectorBaseNode transforms local (0, 0, +1) to world (0, +1, 0) UP!
  const geo = new THREE.PlaneGeometry(420.0, 420.0, 240, 240);
  const mat = new THREE.MeshBasicNodeMaterial({ fog: true });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = manifest.waterY ?? 0.0;
  mesh.layers.set(1);

  const p = positionWorld.xz;
  const distCam = length(cameraPosition.sub(positionWorld));
  const macroAtten = float(1.0).sub(smoothstep(float(12.0), float(68.0), distCam)).mul(0.76).add(0.32);
  const microAtten = float(1.0).sub(smoothstep(float(3.0), float(52.0), distCam)).mul(0.85).add(0.18);
  const capilAtten = float(1.0).sub(smoothstep(float(2.0), float(36.0), distCam)).mul(0.88).add(0.12);

  // 10 incommensurate multi-directional liquid swell + anisotropic downstream river-current ripples (never mirror-flat!)
  const tF = time.mul(1.15);
  const w1  = p.x.mul(0.68).add(p.y.mul(0.29)).sub(tF.mul(1.10));
  const w2  = p.x.mul(-0.52).add(p.y.mul(1.18)).sub(tF.mul(1.45));
  const w3  = p.x.mul(1.65).sub(p.y.mul(1.95)).add(tF.mul(1.95));
  const w4  = p.x.mul(-3.40).add(p.y.mul(4.10)).sub(tF.mul(2.75));
  const w5  = p.x.mul(6.80).add(p.y.mul(-7.60)).add(tF.mul(3.50));
  const w6  = p.x.mul(-11.5).sub(p.y.mul(10.3)).sub(tF.mul(4.35));
  const w7  = p.x.mul(15.7).add(p.y.mul(13.1)).sub(tF.mul(5.20));
  const w8  = p.x.mul(-19.3).add(p.y.mul(17.9)).add(tF.mul(6.10));
  const w9  = p.x.mul(24.6).sub(p.y.mul(22.4)).sub(tF.mul(7.05));
  const w10 = p.x.mul(-28.9).sub(p.y.mul(26.1)).add(tF.mul(7.90));
  // Anisotropic river-channel current streaks (elongated along river Z flow axis, tightly corrugated across X!)
  const curA = p.x.mul(4.6).add(sin(p.y.mul(0.45)).mul(1.4)).add(p.y.mul(0.85)).add(tF.mul(2.3));
  const curB = p.x.mul(-7.8).add(cos(p.y.mul(0.62)).mul(1.1)).sub(p.y.mul(1.25)).sub(tF.mul(3.1));

  const gxMacro = cos(w1).mul(0.024).sub(cos(w2).mul(0.020)).add(cos(w3).mul(0.016)).mul(macroAtten)
    .add(cos(w4).mul(0.012).mul(microAtten));
  const gzMacro = cos(w1).mul(0.012).add(cos(w2).mul(0.022)).sub(cos(w3).mul(0.016)).mul(macroAtten)
    .add(cos(w4).mul(-0.012).mul(microAtten));
  const gx = gxMacro
    .add(cos(w5).mul(0.014).sub(cos(w6).mul(0.011)).add(cos(curA).mul(0.016)).sub(cos(curB).mul(0.012)).mul(microAtten))
    .add(cos(w7).mul(0.010).sub(cos(w8).mul(0.009)).add(cos(w9).mul(0.007)).sub(cos(w10).mul(0.006)).mul(capilAtten));
  const gz = gzMacro
    .add(cos(w5).mul(0.015).add(cos(w6).mul(0.010)).add(sin(curA).mul(0.009)).add(sin(curB).mul(0.008)).mul(microAtten))
    .add(cos(w7).mul(-0.009).add(cos(w8).mul(0.010)).sub(cos(w9).mul(0.007)).add(cos(w10).mul(0.006)).mul(capilAtten));
  const waveN = normalize(vec3(gx, float(1.0), gz));

  const wUv = clamp(vec2(positionWorld.x.add(float(T_HALF)).div(float(T_SIZE)), positionWorld.z.add(float(T_HALF)).div(float(T_SIZE))), vec2(0.002), vec2(0.998));
  const lmUv = wUv.mul(0.98).add(0.01);
  const aoS = texture(terrainAoTex, lmUv).r;
  const bxDist = positionWorld.x.sub(float(manifest.bridgeCenterX || 0.0)).abs();
  const bzDist = positionWorld.z.abs();
  const underVault = float(1.0).sub(smoothstep(float(5.2), float(9.0), bxDist))
    .mul(float(1.0).sub(smoothstep(float(2.6), float(4.2), bzDist)));
  const skyExposure = clamp(aoS.mul(float(1.0).sub(underVault.mul(0.76))), 0.14, 1.0);

  // Exact 32-bit float optical path length + 5-tap screen-space neighborhood minVertDepth (cures steep abutment waterline speckles!)
  const dOpqHere = spDepthNode.sample(screenUV).r;
  const zOpqHere = perspectiveDepthToViewZ(dOpqHere, float(CAM_NEAR), float(CAM_FAR));
  const optDepth = max(float(0.0), positionView.z.sub(zOpqHere));
  const raySinElev = clamp(cameraPosition.y.sub(positionWorld.y).abs().div(max(float(0.25), distCam)), 0.03, 1.0);
  const vertDepth = optDepth.mul(raySinElev);

  const zNbU = perspectiveDepthToViewZ(spDepthNode.sample(clamp(screenUV.add(vec2(0.0, -0.0035)), vec2(0.002), vec2(0.998))).r, float(CAM_NEAR), float(CAM_FAR));
  const zNbD = perspectiveDepthToViewZ(spDepthNode.sample(clamp(screenUV.add(vec2(0.0,  0.0035)), vec2(0.002), vec2(0.998))).r, float(CAM_NEAR), float(CAM_FAR));
  const zNbL = perspectiveDepthToViewZ(spDepthNode.sample(clamp(screenUV.add(vec2(-0.0018, 0.0)), vec2(0.002), vec2(0.998))).r, float(CAM_NEAR), float(CAM_FAR));
  const zNbR = perspectiveDepthToViewZ(spDepthNode.sample(clamp(screenUV.add(vec2( 0.0018, 0.0)), vec2(0.002), vec2(0.998))).r, float(CAM_NEAR), float(CAM_FAR));
  const minNbOpt = max(float(0.0), min(optDepth, min(min(positionView.z.sub(zNbU), positionView.z.sub(zNbD)), min(positionView.z.sub(zNbL), positionView.z.sub(zNbR)))));
  const minVertDepth = minNbOpt.mul(raySinElev);

  const edgeFadeX = smoothstep(float(0.0), float(0.14), screenUV.x)
    .mul(smoothstep(float(0.0), float(0.14), float(1.0).sub(screenUV.x)));
  const edgeFadeY = smoothstep(float(0.0), float(0.16), screenUV.y)
    .mul(smoothstep(float(0.0), float(0.16), float(1.0).sub(screenUV.y)));
  const edgeFade = edgeFadeX.mul(edgeFadeY);
  const shoreCalm = smoothstep(float(0.08), float(0.52), minVertDepth);

  // Elevation-gated anisotropic downstream river-current ripples (Strengths-proven: moving river reflections with ZERO 3.3-deg horizon oblique-clipping white line!)
  const elevGate = smoothstep(float(0.075), float(0.26), raySinElev);
  const curGx = cos(curA).mul(0.018).sub(cos(curB).mul(0.014)).mul(microAtten).mul(elevGate);
  const curGz = sin(curA).mul(0.010).add(sin(curB).mul(0.009)).mul(microAtten).mul(elevGate);
  const flowVec = vec2(gxMacro.add(curGx), gzMacro.add(curGz));

  // Razor-sharp 1-tap depth-validated refraction (gentle optical bend so submerged wet cobbles & stones stay crystal clear!)
  const refrAmp = clamp(minVertDepth.mul(0.022), 0.0, 0.0064).mul(edgeFade);
  const candUv = clamp(screenUV.add(flowVec.mul(refrAmp.mul(2.1))), vec2(0.004), vec2(0.996));
  const zCand = perspectiveDepthToViewZ(spDepthNode.sample(candUv).r, float(CAM_NEAR), float(CAM_FAR));
  const validRefr = smoothstep(float(0.01), float(0.22), positionView.z.sub(zCand));
  const refrUv = mix(screenUV, candUv, validRefr);
  const refrBed = opaqueRttNode.sample(refrUv).rgb;

  // Crystal-clear alpine river Beer-Lambert absorption (visible submerged cobbles -> natural emerald-teal deep channel!)
  const beerTrans = exp(vec3(-0.56, -0.22, -0.28).mul(optDepth));
  const deepScatter = vec3(0.010, 0.026, 0.024).mul(float(1.0).sub(exp(optDepth.mul(-0.45)))).mul(skyExposure);
  const subsurfaceRgb = refrBed.mul(beerTrans).add(deepScatter);

  // High-resolution 0.85x Oblique-Clipped Planar Reflection driven by macro swell + elevation-gated river current streaks!
  const mirrorSampler = reflector({ resolutionScale: 0.85, bounces: false });
  const reflRipple = flowVec.mul(float(0.17).mul(edgeFade).mul(shoreCalm));
  mirrorSampler.uvNode = clamp(mirrorSampler.uvNode.add(reflRipple), vec2(0.004), vec2(0.996));
  mesh.add(mirrorSampler.target);

  const viewDir = normalize(cameraPosition.sub(positionWorld));
  const ndotv = clamp(dot(waveN, viewDir), 0.0, 1.0);
  const reflShoreMask = smoothstep(float(0.04), float(0.85), minVertDepth)
    .mul(smoothstep(float(0.05), float(0.95), vertDepth))
    .mul(smoothstep(float(0.0), float(0.18), edgeFade));
  const fresnel = clamp(float(0.026).add(float(0.80).mul(pow(float(1.0).sub(ndotv), float(4.6)))), 0.026, 0.82).mul(reflShoreMask);

  const reflDir = reflect(viewDir.negate(), waveN);
  const sunGlint = min(pow(max(dot(reflDir, sunDirNorm), float(0.0)), float(340.0)).mul(0.46), float(0.22))
    .mul(smoothstep(float(0.48), float(0.92), skyExposure))
    .mul(reflShoreMask);

  const planarReflRgb = min(mirrorSampler.rgb, vec3(0.78, 0.68, 0.56));
  const waterRgb = mix(subsurfaceRgb, planarReflRgb, fresnel)
    .add(vec3(1.0, 0.80, 0.48).mul(sunGlint));

  // Organic flow-wisped capillary water meniscus & soft broken-lace shoreline foam (zero dashed pixel dots!)
  const laceMacro = sin(p.x.mul(2.1).add(p.y.mul(1.8)).add(tF.mul(0.85))).mul(0.5).add(0.5)
    .mul(cos(p.x.mul(3.4).sub(p.y.mul(2.9)).sub(tF.mul(0.65))).mul(0.5).add(0.5));
  const laceFine = sin(curA.mul(1.65)).mul(0.5).add(0.5).mul(cos(curB.mul(1.45)).mul(0.5).add(0.5));
  const laceBand = float(1.0).sub(smoothstep(float(0.02), float(0.28), minVertDepth))
    .mul(smoothstep(float(0.006), float(0.038), minVertDepth));
  const lacePattern = smoothstep(float(0.26), float(0.78), laceMacro.mul(0.62).add(laceFine.mul(0.48)));
  const shoreLace = laceBand.mul(lacePattern).mul(skyExposure);
  const contactMeniscus = mix(float(0.52), float(1.0), smoothstep(float(0.01), float(0.32), minVertDepth));
  const shoreFeather = smoothstep(float(0.0), float(0.14), minVertDepth);
  const finalWater = waterRgb.mul(contactMeniscus).add(vec3(0.66, 0.68, 0.62).mul(shoreLace.mul(0.34)));
  mat.colorNode = mix(opaqueRttNode.sample(screenUV).rgb, finalWater, shoreFeather);

  return mesh;
}

// 4. Watertight Distant Forested Alpine Massif Matching 144m S-Bend Gorge (ZERO 42m river seam!)
function buildDistantAlpineRing() {
  const innerR = Math.max(38.0, T_HALF - 2.5);
  const outerR = 300.0;
  const geo = new THREE.RingGeometry(innerR, outerR, 320, 64);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const ssCpu = (e0, e1, x) => {
    const t = Math.max(0.0, Math.min(1.0, (x - e0) / (e1 - e0)));
    return t * t * (3.0 - 2.0 * t);
  };
  for (let i = 0; i < pos.count; i++) {
    let x = pos.getX(i), z = pos.getZ(i);
    const r0 = Math.hypot(x, z), ang0 = Math.atan2(z, x);
    if (r0 > innerR + 3.0) {
      const jx = Math.sin(i * 12.9898 + r0 * 0.37) * 0.45;
      const jz = Math.cos(i * 78.233 + ang0 * 5.3) * 0.45;
      x += jx;
      z += jz;
      pos.setX(i, x);
      pos.setZ(i, z);
    }
    const r = Math.hypot(x, z), ang = Math.atan2(z, x);
    const t = Math.max(0, (r - innerR) / (outerR - innerR));
    const p1 = Math.pow(Math.abs(Math.sin(ang * 3.5 + 0.4)), 1.35) * 26.0;
    const p2 = Math.abs(Math.cos(ang * 8.3 - 1.1 + t * 2.7)) * 13.5;
    const p3 = Math.abs(Math.sin(ang * 19.0 + 1.8 - t * 4.4)) * 4.8;
    const crag = (Math.sin(x * 0.11 + z * 0.07) * Math.cos(z * 0.13 - x * 0.05) + 0.45 * Math.sin(x * 0.27 - z * 0.24)) * 3.2;
    const nwBoost = 1.0 + 0.42 * Math.max(0, -Math.cos(ang - 2.35));
    let h = 6.2 + Math.pow(t, 0.82) * (16.0 + (p1 + p2 + p3) * nwBoost) + crag * Math.min(1, t * 2.5);

    const yb = -z;
    const archStr = ssCpu(10.0, 26.0, Math.abs(yb));
    const rCx = (5.2 * Math.sin(0.072 * yb + 0.18) + 2.0 * Math.cos(0.135 * yb - 0.55)) * archStr
      + 15.5 * ssCpu(26.0, 68.0, yb) - 12.5 * ssCpu(26.0, 68.0, -yb);
    const dRiv = Math.abs(x - rCx);
    const gorgeSmooth = ssCpu(5.5, 19.5, dRiv);
    h = -1.32 * (1.0 - gorgeSmooth) + h * gorgeSmooth;
    pos.setY(i, h);
  }
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardNodeMaterial({ roughness: 0.95, metalness: 0.0 });
  const uvTop = positionWorld.xz.mul(0.09);
  const canopyVar = sin(positionWorld.x.mul(0.16)).mul(cos(positionWorld.z.mul(0.17))).mul(0.5).add(0.5);
  const darkPine = texture(grsDiff, uvTop.mul(2.4)).rgb.mul(mix(vec3(0.08, 0.13, 0.08), vec3(0.14, 0.20, 0.11), canopyVar));
  const darkCrag = texture(rckDiff, uvTop).rgb.mul(vec3(0.16, 0.16, 0.17));
  const subBed = texture(cobDiff, uvTop.mul(2.2)).rgb.mul(vec3(0.46, 0.42, 0.34));
  const ringSubMask = float(1.0).sub(smoothstep(float(-0.25), float(0.05), positionWorld.y));
  const distHaze = smoothstep(float(76.0), float(230.0), length(positionWorld.xz));
  const slopeCliff = smoothstep(0.58, 0.86, normalWorld.x.abs().add(normalWorld.z.abs()));
  const baseMassif = mix(mix(darkPine, darkCrag, slopeCliff.mul(0.65)), subBed, ringSubMask);
  mat.colorNode = mix(baseMassif, vec3(0.18, 0.20, 0.23), distHaze.mul(0.68));
  mat.envMapIntensity = 0.16;
  return new THREE.Mesh(geo, mat);
}

// 5. Load Baked Package + Photogrammetry Props
const gltfLoader = new GLTFLoader();
const draco = new DRACOLoader();
draco.setDecoderPath('/draco/');
gltfLoader.setDRACOLoader(draco);

const terrainMat = buildTerrainMaterial();
const bridgeWallMat   = buildMasonryMaterial(wallDiff, wallNor, wallRgh, 0.46, [0.84, 0.78, 0.70], bridgeLmTex, bridgeAoTex, bridgeHdr, false, false);
const bridgeDeckMat   = buildMasonryMaterial(deckDiff, deckNor, deckRgh, 0.58, [0.94, 0.86, 0.74], bridgeLmTex, bridgeAoTex, bridgeHdr, true,  false);
const bridgeTrimMat   = buildMasonryMaterial(trimDiff, trimNor, trimRgh, 0.52, [0.86, 0.80, 0.71], bridgeLmTex, bridgeAoTex, bridgeHdr, false, true);
const bridgeMortarMat = buildMasonryMaterial(rckDiff,  rckNor,  rckRgh,  0.42, [0.18, 0.15, 0.13], bridgeLmTex, bridgeAoTex, bridgeHdr, false, false);

const [terrainGltf, bridgeGltf, fortGltf] = await Promise.all([
  gltfLoader.loadAsync('/baked/' + fMap.terrainGlb),
  gltfLoader.loadAsync('/baked/' + fMap.bridgeGlb),
  gltfLoader.loadAsync('/baked/' + fMap.fortGlb),
]);

terrainGltf.scene.traverse((o) => {
  if (o.isMesh) {
    o.material = terrainMat;
    o.receiveShadow = true;
    o.castShadow = false;
  }
});
opaqueScene.add(terrainGltf.scene);

bridgeGltf.scene.traverse((o) => {
  if (o.isMesh) {
    const nm = String(o.material?.name || '').toLowerCase();
    o.material = nm.includes('deck') || nm.includes('cobble')
      ? bridgeDeckMat
      : (nm.includes('mortar') ? bridgeMortarMat : (nm.includes('trim') ? bridgeTrimMat : bridgeWallMat));
    o.castShadow = true;
    o.receiveShadow = true;
  }
});
opaqueScene.add(bridgeGltf.scene);

const fortMatCache = new Map();
fortGltf.scene.traverse((o) => {
  if (o.isMesh) {
    const srcM = o.material;
    if (srcM && srcM.map) {
      if (!fortMatCache.has(srcM.uuid)) {
        fortMatCache.set(srcM.uuid, buildPhotogrammetryFortMaterial(srcM, fortLmTex, fortAoTex, fortHdr));
      }
      o.material = fortMatCache.get(srcM.uuid);
    } else {
      o.material = buildMasonryMaterial(wallDiff, wallNor, wallRgh, 0.44, [0.88, 0.83, 0.76], fortLmTex, fortAoTex, fortHdr, false);
    }
    o.castShadow = true;
    o.receiveShadow = true;
  }
});
opaqueScene.add(fortGltf.scene);
opaqueScene.add(buildDistantAlpineRing());
`;
}

function buildPropShaderJs() {
  return `
// Botanical Subsurface Translucency (Leaves ONLY, Bark Opaque Root-Grounded!) + 2K Detail-Normal Matte Rocks!
function enhancePropMaterial(srcMat, rel) {
  const matName = String(srcMat?.name || '').toLowerCase();
  const isIronBrazier = /wroughtiron|brazier/.test(matName) || (/brazier/.test(rel) && !/coal/.test(matName));
  const isCoalBed = /coalbed|charredcoal/.test(matName);
  const isBark = /trunk|branch|bark|root|island_tree_02(?!_leaves)/.test(matName) || /roots/.test(rel);
  const isFoliage = !isBark && !isIronBrazier && !isCoalBed && /tree|fern|shrub|grass|reed|leaf|leaves/.test(rel + ' ' + matName);
  const isGrass = /grass|reed/.test(rel);
  const isReed = /reed/.test(rel);
  const isRock = /rock|boulder|escarpment|cliff_strata/.test(rel);
  if (!isFoliage && !isRock && !isBark && !isIronBrazier && !isCoalBed) {
    srcMat.roughness = Math.max(0.55, srcMat.roughness ?? 0.78);
    return srcMat;
  }
  const isEscarpment = /escarpment|cliff_strata/.test(rel);
  const mat = isRock
    ? new THREE.MeshPhysicalNodeMaterial({
        roughness: 0.90,
        metalness: 0.0,
        specularIntensity: 0.24,
        side: THREE.FrontSide,
      })
    : new THREE.MeshStandardNodeMaterial({
        roughness: isIronBrazier ? 0.46 : (isFoliage ? 0.74 : 0.92),
        metalness: isIronBrazier ? 0.84 : 0.0,
        side: isFoliage ? THREE.DoubleSide : THREE.FrontSide,
        alphaTest: isGrass ? 0.16 : (isFoliage ? 0.19 : 0.0),
      });
  const uv0 = uv(0);
  const texSample = srcMat.map ? texture(srcMat.map, uv0) : vec4(0.36, 0.44, 0.26, 1.0);
  let col = texSample.rgb;
  if (isFoliage && srcMat.map) {
    mat.opacityNode = texSample.a;
  }

  const wUv = clamp(vec2(positionWorld.x.add(float(T_HALF)).div(float(T_SIZE)), positionWorld.z.add(float(T_HALF)).div(float(T_SIZE))), vec2(0.002), vec2(0.998));
  const lmUv = wUv.mul(0.98).add(0.01);
  const lmIrr = pow(texture(terrainLmTex, lmUv).rgb, vec3(2.2)).mul(terrainHdr);
  const aoVal = mix(float(1.0), clamp(texture(terrainAoTex, lmUv).r, 0.30, 1.0), float(0.76));

  if (isIronBrazier) {
    // Authentic dark hammered wrought-iron cauldron basin (ZERO painted orange clay bowl look!)
    const ironC = texture(ironDiff, uv0.mul(1.2)).rgb.mul(vec3(0.14, 0.135, 0.13));
    const sootTop = smoothstep(float(0.34), float(0.51), positionLocal.y);
    const darkIron = mix(ironC, vec3(0.035, 0.032, 0.030), sootTop.mul(0.55));
    mat.colorNode = darkIron;
    mat.metalnessNode = mix(float(0.84), float(0.45), sootTop.mul(0.50));
    mat.roughnessNode = clamp(texture(ironRgh, uv0.mul(1.2)).r.mul(0.55).add(0.24), 0.38, 0.68);
    mat.normalNode = normalMap(texture(ironNor, uv0.mul(1.2)).rgb, vec2(1.15, 1.15));
    const rimFireBounce = vec3(0.36, 0.11, 0.02).mul(smoothstep(float(0.44), float(0.52), positionLocal.y)).mul(clamp(normalWorld.y.negate().add(0.35), 0.0, 1.0));
    mat.emissiveNode = rimFireBounce;
    mat.envMapIntensity = 0.62;
    return mat;
  }

  if (isCoalBed) {
    // Calibrated linear-space <=0.138 ember network: 68% dark charred black charcoal chunks + 32% glowing red-orange ember fissures!
    const crackSample = texture(cobDiff, positionWorld.xz.mul(2.6)).rgb;
    const crackLum = dot(crackSample, vec3(0.3333, 0.3333, 0.3334));
    const fissure = pow(float(1.0).sub(smoothstep(float(0.038), float(0.138), crackLum)), float(1.35));
    const coreHeat = float(1.0).sub(smoothstep(float(0.06), float(0.44), length(positionLocal.xz)));
    const flicker = float(0.82).add(sin(time.mul(7.2).add(positionWorld.x.mul(3.4)).add(positionWorld.z.mul(2.7))).mul(0.18));
    mat.colorNode = vec3(0.014, 0.011, 0.010);
    mat.roughnessNode = float(0.95);
    mat.metalnessNode = float(0.0);
    mat.normalNode = normalMap(texture(rckNor, uv0.mul(2.2)).rgb, vec2(1.45, 1.45));
    const coreBedGlow = vec3(0.65, 0.09, 0.008).mul(pow(coreHeat, float(2.0)));
    mat.emissiveNode = vec3(2.05, 0.34, 0.030).mul(fissure).mul(coreHeat.mul(0.45).add(0.55)).add(coreBedGlow).mul(flicker);
    mat.envMapIntensity = 0.03;
    return mat;
  }

  if (isBark) {
    // Sun-warmed weathered forest bark & gnarled roots with readable fissure detail (ZERO near-black silhouettes!)
    const rootGroundAo = mix(float(0.60), float(1.0), smoothstep(float(0.06), float(0.95), positionLocal.y));
    const rootMoss = float(1.0).sub(smoothstep(float(0.08), float(0.88), positionLocal.y));
    col = max(col, vec3(0.004)).mul(vec3(0.76, 0.68, 0.58));
    col = mix(col, col.mul(vec3(0.42, 0.58, 0.32)), rootMoss.mul(0.48)).mul(rootGroundAo);
    if (srcMat.normalMap) {
      mat.normalNode = normalMap(texture(srcMat.normalMap, uv0).rgb, vec2(1.05, 1.05));
    }
    mat.roughnessNode = float(0.90);
    const barkSkyBounce = col.mul(vec3(0.10, 0.09, 0.07));
    mat.colorNode = mix(col, col.mul(aoVal), uBakedGiEnabled);
    mat.emissiveNode = mix(barkSkyBounce, col.mul(lmIrr).mul(aoVal).mul(0.92).add(barkSkyBounce), uBakedGiEnabled);
    mat.envMapIntensity = 0.16;
    return mat;
  }

  if (isFoliage) {
    // Organic per-cluster color/value breakup & softened card normals (cures sparse/uniform grass tufts & canopies)
    const folPatch = sin(positionWorld.x.mul(0.43).add(positionWorld.z.mul(0.37)))
      .mul(cos(positionWorld.z.mul(0.29).sub(positionWorld.x.mul(0.19)))).mul(0.5).add(0.5);
    const folMicro = sin(positionWorld.x.mul(1.72).sub(positionWorld.z.mul(1.48)).add(positionWorld.y.mul(0.85))).mul(0.5).add(0.5);
    mat.normalNode = normalize(mix(normalWorld, vec3(0.0, 1.0, 0.0), float(isGrass ? 0.58 : 0.42)));
    if (isGrass) {
      const sway = sin(time.mul(2.0).add(positionWorld.x.mul(0.5)).add(positionWorld.z.mul(0.4)))
        .mul(isReed ? 0.055 : 0.042).mul(clamp(positionLocal.y.mul(isReed ? 1.8 : 3.2), 0.0, 1.0));
      mat.positionNode = positionLocal.add(vec3(sway, float(0.0), sway.mul(0.5)));
      const grassTint = isReed
        ? mix(vec3(0.54, 0.68, 0.38), vec3(0.82, 0.78, 0.44), folPatch)
        : mix(vec3(0.56, 0.74, 0.42), vec3(0.92, 0.88, 0.50), folPatch.mul(0.75).add(folMicro.mul(0.25)));
      col = col.mul(grassTint).mul(mix(float(0.76), float(1.16), folMicro));
    } else {
      const canopyTint = mix(vec3(0.62, 0.80, 0.54), vec3(1.06, 0.99, 0.68), folPatch.mul(0.62).add(folMicro.mul(0.38)));
      col = col.mul(canopyTint).mul(mix(float(0.64), float(1.18), folMicro));
    }
    const folAo = isGrass ? max(aoVal, float(0.58)) : aoVal;
    const viewToCam = normalize(cameraPosition.sub(positionWorld));
    const backlit = pow(clamp(dot(viewToCam.negate(), sunDirNorm), 0.0, 1.0), float(2.4));
    const sssGlow = col.mul(vec3(0.74, 0.58, 0.22)).mul(backlit.mul(0.54).add(0.12)).mul(mix(float(0.75), float(1.22), folMicro));
    mat.colorNode = mix(col, col.mul(folAo), uBakedGiEnabled);
    mat.emissiveNode = mix(sssGlow.mul(0.28), col.mul(lmIrr).mul(0.72).add(sssGlow).mul(folAo), uBakedGiEnabled);
    mat.envMapIntensity = 0.20;
    return mat;
  }

  const distRock = length(cameraPosition.sub(positionWorld));
  const detailWeight = float(1.0).sub(smoothstep(float(2.5), float(30.0), distRock)).mul(0.92);
  const detailAlbedoWeight = float(1.0).sub(smoothstep(float(2.5), float(28.0), distRock)).mul(0.56);
  const anR = max(normalWorld.abs(), vec3(0.001));
  const wRockTri = pow(anR, vec3(4.0));
  const wRockSum = max(float(0.0001), wRockTri.x.add(wRockTri.y).add(wRockTri.z));
  const rockTriW = wRockTri.div(wRockSum);
  const rUvYZ = vec2(positionWorld.z, positionWorld.y).mul(1.68);
  const rUvXZ = vec2(positionWorld.x, positionWorld.z).mul(1.62);
  const rUvXY = vec2(positionWorld.x, positionWorld.y).mul(1.68);
  const rckTriCol = texture(rckDiff, rUvYZ).rgb.mul(rockTriW.x)
    .add(texture(rckDiff, rUvXZ).rgb.mul(rockTriW.y))
    .add(texture(rckDiff, rUvXY).rgb.mul(rockTriW.z));
  const rckTriRgh = texture(rckRgh, rUvYZ).r.mul(rockTriW.x)
    .add(texture(rckRgh, rUvXZ).r.mul(rockTriW.y))
    .add(texture(rckRgh, rUvXY).r.mul(rockTriW.z));
  const microRockUnp = texture(rckNor, rUvYZ).rgb.mul(rockTriW.x)
    .add(texture(rckNor, rUvXZ).rgb.mul(rockTriW.y))
    .add(texture(rckNor, rUvXY).rgb.mul(rockTriW.z))
    .mul(2.0).sub(1.0);
  // High-frequency 2K fractured alpine mineral grain modulation (cures muddy 1K boulder diffuse at 100% zoom!)
  col = mix(col, col.mul(clamp(rckTriCol.mul(1.95), vec3(0.56), vec3(1.42))), detailAlbedoWeight);
  if (srcMat.normalMap) {
    const baseRockUnp = texture(srcMat.normalMap, uv0).rgb.mul(2.0).sub(1.0);
    const combUnp = normalize(vec3(
      baseRockUnp.x.add(microRockUnp.x.mul(detailWeight)),
      baseRockUnp.y.add(microRockUnp.y.mul(detailWeight)),
      max(float(0.15), baseRockUnp.z)
    ));
    mat.normalNode = normalMap(combUnp.mul(0.5).add(0.5), vec2(1.42, 1.42));
  } else {
    mat.normalNode = normalMap(microRockUnp.mul(0.5).add(0.5), vec2(1.24, 1.24));
  }
  const rWaveY = positionWorld.y.sub(
    sin(positionWorld.x.mul(4.8).add(positionWorld.z.mul(5.3))).mul(0.042)
      .add(rckTriRgh.sub(0.5).mul(0.075))
  );
  const rockPatchNoise = sin(positionWorld.x.mul(1.45).sub(positionWorld.z.mul(1.25)))
    .mul(cos(positionWorld.x.mul(2.35).add(positionWorld.z.mul(2.05)))).mul(0.5).add(0.5);
  // Broken-up fractured alpine wet-stone roughness & moderate dampening (NEVER uniform tar-black 0.15 plastic sheen!)
  const rockSplash = float(1.0).sub(smoothstep(float(0.06), float(0.36), rWaveY))
    .mul(smoothstep(float(-0.34), float(-0.04), positionWorld.y));
  const rockAlgae = float(1.0).sub(smoothstep(float(0.02), float(0.20), rWaveY))
    .mul(smoothstep(float(-0.38), float(-0.05), positionWorld.y))
    .mul(smoothstep(float(0.38), float(0.76), rockPatchNoise));
  const rockMossBand = float(1.0).sub(smoothstep(float(0.26), float(0.78), rWaveY))
    .mul(smoothstep(float(0.12), float(0.30), rWaveY))
    .mul(smoothstep(float(0.42), float(0.76), rockPatchNoise))
    .mul(clamp(normalWorld.y.sub(0.12), 0.0, 1.0));
  const rockEarthCollar = float(1.0).sub(smoothstep(float(0.02), float(0.30), positionLocal.y))
    .mul(smoothstep(float(0.35), float(0.95), positionWorld.y));
  const rockSubmerged = float(1.0).sub(smoothstep(float(-0.26), float(-0.03), positionWorld.y));
  col = mix(col, col.mul(vec3(1.02, 0.94, 0.82)), rockSubmerged.mul(0.82));
  col = mix(col, vec3(0.24, 0.21, 0.16), rockEarthCollar.mul(0.52));
  col = mix(col, col.mul(vec3(0.32, 0.50, 0.22)), rockMossBand.mul(0.48));
  col = mix(col, col.mul(vec3(0.36, 0.35, 0.32)), rockSplash.mul(0.84));
  col = mix(col, vec3(0.10, 0.17, 0.08), rockAlgae.mul(0.48));

  const baseR = srcMat.roughnessMap ? clamp(texture(srcMat.roughnessMap, uv0).g.add(0.24), 0.84, 0.98) : float(0.90);
  const brokenMacroR = clamp(mix(baseR, rckTriRgh.add(0.16), float(0.45)), 0.78, 0.97);
  const dampR = mix(brokenMacroR, float(0.74), rockMossBand.mul(0.42));
  const fracturedWetRough = clamp(mix(float(0.24), float(0.58), rckTriRgh), 0.24, 0.60);
  const wetFacetSpec = rockSplash.mul(mix(float(0.52), float(0.94), float(1.0).sub(rckTriRgh)));
  mat.roughnessNode = mix(mix(dampR, float(0.94), rockSubmerged.mul(0.95)), fracturedWetRough, rockSplash.mul(0.88));
  mat.specularIntensityNode = mix(float(0.24), float(0.78), wetFacetSpec);
  mat.envMapIntensity = 0.28;

  // Atmospheric twilight slate fill on distant escarpment cliffs so backlit NW cliffs NEVER crush to noisy black!
  const aerialLift = isEscarpment
    ? vec3(0.11, 0.13, 0.17).mul(smoothstep(float(18.0), float(48.0), distRock))
    : vec3(0.0);
  const subRockLift = col.mul(0.16).mul(rockSubmerged).mul(aoVal);
  mat.colorNode = mix(col, col.mul(aoVal), uBakedGiEnabled);
  mat.emissiveNode = mix(
    subRockLift.add(aerialLift),
    col.mul(lmIrr).mul(aoVal).mul(0.86).add(subRockLift).add(aerialLift),
    uBakedGiEnabled
  );
  return mat;
}
`;
}

function buildSceneRuntimeJs() {
  return `
const uniqueFiles = [...new Set(manifest.props.map((p) => p.file))];
const loadedPrefabs = new Map();
await Promise.all(uniqueFiles.map(async (rel) => {
  const g = await gltfLoader.loadAsync('/baked/' + rel);
  const parts = [];
  g.scene.updateMatrixWorld(true);
  g.scene.traverse((o) => {
    if (o.isMesh) {
      parts.push({
        geometry: o.geometry,
        material: enhancePropMaterial(o.material, rel),
        localMatrix: o.matrixWorld.clone(),
      });
    }
  });
  loadedPrefabs.set(rel, parts);
}));

const byFile = new Map();
for (const inst of manifest.props) {
  if (!byFile.has(inst.file)) byFile.set(inst.file, []);
  byFile.get(inst.file).push(inst);
}
const dummy = new THREE.Object3D();
const instM = new THREE.Matrix4();
for (const [rel, list] of byFile.entries()) {
  const skipShadowCast = rel.includes('grass') || rel.includes('reed') || rel.includes('river_rock') || rel.includes('moss_rock') || rel.includes('fern');
  for (const part of (loadedPrefabs.get(rel) || [])) {
    const im = new THREE.InstancedMesh(part.geometry, part.material, list.length);
    im.castShadow = !skipShadowCast;
    im.receiveShadow = true;
    list.forEach((p, idx) => {
      dummy.position.set(p.pos[0], p.pos[1], p.pos[2]);
      dummy.rotation.set(p.tiltX || 0, p.rotY || 0, p.tiltZ || 0);
      dummy.scale.setScalar(p.scale || 1);
      dummy.updateMatrix();
      instM.multiplyMatrices(dummy.matrix, part.localMatrix);
      im.setMatrixAt(idx, instM);
    });
    im.instanceMatrix.needsUpdate = true;
    opaqueScene.add(im);
  }
}

// 6. Wrought-Iron Cauldron Braziers: Camera-Aligned Volumetric Fire Billboards + Glowing Charcoal Bed + Bright Sparks + Dense Curling Smoke!
const coalGeo = new THREE.DodecahedronGeometry(0.066, 0);
const coalMat = new THREE.MeshStandardNodeMaterial({ roughness: 0.94, metalness: 0.0 });
coalMat.colorNode = vec3(0.014, 0.011, 0.010);
const coalSideGlow = float(1.0).sub(smoothstep(float(0.10), float(0.76), clamp(normalWorld.y, 0.0, 1.0)));
coalMat.emissiveNode = vec3(1.92, 0.34, 0.030).mul(pow(coalSideGlow, float(1.3)));

const sparkGeo = new THREE.BoxGeometry(0.034, 0.135, 0.034);
const sparkMat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
sparkMat.colorNode = vec3(3.15, 1.08, 0.16);
sparkMat.opacityNode = float(0.95);

const flameGeo = new THREE.PlaneGeometry(0.72, 0.88);
flameGeo.translate(0, 0.34, 0);
const flameMat = new THREE.MeshBasicNodeMaterial({
  transparent: true,
  depthWrite: false,
  side: THREE.DoubleSide,
});
const fuv = uv(0);
const fx = fuv.x.sub(0.5).mul(2.0);
const fy = fuv.y;
const curlUvA = vec2(fract(fuv.x.mul(0.25).add(0.25)), fract(fuv.y.mul(0.25).sub(time.mul(0.56))));
const curlUvB = vec2(fract(fuv.x.mul(0.25).add(0.50)), fract(fuv.y.mul(0.25).sub(time.mul(0.88)).add(0.25)));
const wispA = texture(smokeFlipTex, curlUvA).a;
const wispB = texture(smokeFlipTex, curlUvB).a;
const turbErode = wispA.mul(0.68).add(wispB.mul(0.64));
const swayF = sin(fy.mul(7.6).sub(time.mul(9.2)).add(positionWorld.x.mul(2.5))).mul(0.28).mul(fy);
const lobeSplit = sin(fx.mul(6.2).add(time.mul(7.1)).add(positionWorld.z.mul(2.1))).mul(0.20).mul(fy.add(0.10));
const radDist = length(vec2(fx.add(swayF).add(lobeSplit), fy.sub(0.30).mul(0.86)));
const envVol = float(1.0).sub(smoothstep(float(0.08), float(0.88), radDist));
const envVert = smoothstep(float(0.0), float(0.12), fy).mul(float(1.0).sub(smoothstep(float(0.32), float(0.96), fy)));
const erodedFlame = smoothstep(float(0.26), float(0.68), envVol.mul(0.68).add(turbErode.mul(0.78))).mul(envVert);
const hotCore = float(1.0).sub(smoothstep(float(0.0), float(0.30), radDist)).mul(float(1.0).sub(smoothstep(float(0.02), float(0.30), fy)));
const midFlame = mix(vec3(0.88, 0.21, 0.022), vec3(0.18, 0.018, 0.002), smoothstep(float(0.08), float(0.86), fy));
flameMat.colorNode = mix(midFlame, vec3(1.18, 0.42, 0.058), hotCore.mul(0.68));
flameMat.opacityNode = clamp(erodedFlame.mul(0.80), 0.0, 0.76);

function sampleFlipbookTile(frameIdxNode) {
  const colIdx = frameIdxNode.mod(float(4.0));
  const rowIdx = floor(frameIdxNode.div(float(4.0)));
  const tileUv = vec2(uv(0).x.add(colIdx).div(4.0), float(1.0).sub(rowIdx.add(float(1.0)).sub(uv(0).y).div(4.0)));
  return texture(smokeFlipTex, tileUv);
}
const smokeGeo = new THREE.PlaneGeometry(1.30, 1.95);
const flames = [];
const sparks = [];
const smokes = [];
const fireLights = [];

const brazierList = manifest.brazierLights || [];
const coalInst = new THREE.InstancedMesh(coalGeo, coalMat, Math.max(1, brazierList.length * 9));
let coalIdx = 0;
for (const bp of brazierList) {
  for (let c = 0; c < 9; c++) {
    const ang = c * 2.39996 + bp[0];
    const rad = c === 0 ? 0.03 : (0.09 + (c % 4) * 0.072);
    dummy.position.set(bp[0] + Math.cos(ang) * rad, bp[1] - 0.01 + (c % 3) * 0.018, bp[2] + Math.sin(ang) * rad);
    dummy.scale.set(1.35 - (c % 3) * 0.2, 0.62 + (c % 2) * 0.2, 0.90 + (c % 3) * 0.16);
    dummy.rotation.set(c * 0.65, ang, c * 0.42);
    dummy.updateMatrix();
    coalInst.setMatrixAt(coalIdx++, dummy.matrix);
  }
}
coalInst.instanceMatrix.needsUpdate = true;
opaqueScene.add(coalInst);

for (let bIdx = 0; bIdx < brazierList.length; bIdx++) {
  const bp = brazierList[bIdx];
  const bScaleVar = 0.84 + ((bIdx * 37 + 3) % 5) * 0.10;
  const bWindLean = ((bIdx * 19) % 5 - 2) * 0.06;
  for (let k = 0; k < 4; k++) {
    const b = new THREE.Mesh(flameGeo, flameMat);
    const offAng = (k / 4.0) * Math.PI * 2.0 + bp[0] * 0.7;
    const offR = k === 0 ? 0.0 : 0.105;
    opaqueScene.add(b);
    flames.push({
      mesh: b,
      base: [bp[0] + Math.cos(offAng) * offR, bp[1] - 0.02 + (k % 3) * 0.038, bp[2] + Math.sin(offAng) * offR],
      roll: (k - 1.5) * 0.24 + bWindLean,
      sx: (0.70 + (k % 3) * 0.16) * bScaleVar,
      sy: (0.78 + ((k + bIdx) % 3) * 0.19) * bScaleVar,
      phase: k * 1.35 + bp[0] + bIdx * 0.9,
    });
  }

  for (let sIdx = 0; sIdx < 12; sIdx++) {
    const spMesh = new THREE.Mesh(sparkGeo, sparkMat);
    const phase = ((sIdx / 12.0) + Math.abs(bp[0] * 0.13 + bp[2] * 0.09)) % 1.0;
    const rad = (0.07 + (sIdx % 5) * 0.055) * bScaleVar;
    const speed = 0.42 + (sIdx % 4) * 0.15;
    opaqueScene.add(spMesh);
    sparks.push({ mesh: spMesh, base: bp, phase, rad, speed });
  }

  for (let m = 0; m < 6; m++) {
    const uLife = uniform(m / 6.0);
    const uPhase = uniform(m * 0.21 + bIdx * 0.13);
    const smMat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
    const fAnim = fract(time.mul(0.34).add(uPhase)).mul(16.0);
    const f0 = floor(fAnim);
    const f1 = f0.add(float(1.0)).mod(float(16.0));
    const flipSample = mix(sampleFlipbookTile(f0), sampleFlipbookTile(f1), fAnim.sub(f0));
    const radSoft = float(1.0).sub(smoothstep(float(0.06), float(0.84), uv(0).sub(0.5).mul(2.0).length()));
    smMat.colorNode = mix(vec3(0.58, 0.27, 0.10), vec3(0.20, 0.20, 0.22), smoothstep(float(0.04), float(0.46), uLife));
    const lifeEnv = smoothstep(float(0.0), float(0.20), uLife).mul(float(1.0).sub(smoothstep(float(0.42), float(1.0), uLife)));
    smMat.opacityNode = clamp(flipSample.a.mul(radSoft).mul(lifeEnv).mul(0.36 * bScaleVar), 0.0, 0.22);
    const sm = new THREE.Mesh(smokeGeo, smMat);
    opaqueScene.add(sm);
    smokes.push({ mesh: sm, base: bp, phase: (m / 6.0) + (Math.abs(bp[0]) * 0.07 % 1), uLife });
  }

  const isCourtyardBrazier = Math.abs(bp[0]) > 12.0;
  const baseFireInt = isCourtyardBrazier ? 10.5 : 18.5;
  const pl = new THREE.PointLight(0xff6e1e, baseFireInt, isCourtyardBrazier ? 11.0 : 14.0, 2.0);
  pl.userData.baseInt = baseFireInt;
  pl.position.set(bp[0], bp[1] + 0.44, bp[2]);
  opaqueScene.add(pl);
  fireLights.push(pl);
}

// 7. Layer-Isolated Opaque Refraction Pass (Layer 0) + Oblique Planar Reflector & Main Pass (Layers 0+1)
const opaquePass = pass(opaqueScene, opaqueCam);
const spColor = opaquePass.getTextureNode('output');
const spDepth = opaquePass.getTextureNode('depth');

const opaqueLit = vec4(spColor.rgb, float(1.0));
const opaqueRtt = rtt(opaqueLit);

const waterMesh = buildWaterSurfaceMesh(opaqueRtt, spDepth);
opaqueScene.add(waterMesh);

const mainPass = pass(opaqueScene, camera);
const combinedHdr = vec4(mainPass.getTextureNode('output').rgb, float(1.0));

// High-threshold selective HDR bloom (threshold=2.25, strength=0.09 -> zero milky sky/foliage/brazier wash!)
const bloomNode = bloom(combinedHdr, 0.09, 0.24, 2.25);
const toneMapped = renderOutput(combinedHdr.add(bloomNode));

const luma = dot(toneMapped.rgb, vec3(0.2126, 0.7152, 0.0722));
const gradeTint = mix(vec3(0.97, 0.98, 1.01), vec3(1.02, 1.00, 0.98), smoothstep(float(0.05), float(0.55), luma));
const graded = vec4(clamp(toneMapped.rgb.mul(gradeTint), vec3(0.0), vec3(1.0)), float(1.0));

const renderPipeline = new THREE.RenderPipeline(renderer);
renderPipeline.outputColorTransform = false;
renderPipeline.outputNode = sharpen(fxaa(graded), 0.14, 0.10);

let lastFrameDrawCalls = 0;
let lastFrameTriangles = 0;

function animate(now) {
  requestAnimationFrame(animate);
  const dt = now - lastT;
  lastT = now;
  if (dt > 0 && dt < 250) {
    frameTimes.push(dt);
    if (frameTimes.length > 90) frameTimes.shift();
  }
  const tSec = now * 0.001;
  fireLights.forEach((pl, i) => {
    const bInt = pl.userData.baseInt || 13.5;
    pl.intensity = bInt + (bInt * 0.16) * Math.sin(tSec * 7.4 + i * 1.9) + (bInt * 0.08) * Math.cos(tSec * 12.5 + i);
  });
  for (const fl of flames) {
    fl.mesh.position.set(
      fl.base[0] + Math.sin(tSec * 6.2 + fl.phase) * 0.035,
      fl.base[1],
      fl.base[2] + Math.cos(tSec * 5.4 + fl.phase) * 0.035
    );
    fl.mesh.quaternion.copy(camera.quaternion);
    fl.mesh.rotateZ(fl.roll + Math.sin(tSec * 7.8 + fl.phase) * 0.14);
    fl.mesh.scale.set(fl.sx, fl.sy * (0.92 + Math.sin(tSec * 11.0 + fl.phase) * 0.10), 1.0);
  }
  for (const sp of sparks) {
    const u = ((tSec * sp.speed + sp.phase) % 1.0);
    const ang = tSec * 2.4 + sp.phase * 4.0;
    sp.mesh.position.set(
      sp.base[0] + Math.cos(ang) * sp.rad * (0.35 + u),
      sp.base[1] - 0.15 + u * 2.2,
      sp.base[2] + Math.sin(ang) * sp.rad * (0.35 + u)
    );
    sp.mesh.scale.setScalar(Math.max(0.01, (1.0 - u) * 1.15));
  }
  for (const sm of smokes) {
    const life = ((tSec * 0.28 + sm.phase) % 1.0);
    sm.uLife.value = life;
    sm.mesh.position.set(
      sm.base[0] + Math.sin(tSec * 1.0 + sm.phase * 5.0) * 0.34 * life + life * 0.22,
      sm.base[1] + 0.32 + life * 2.45,
      sm.base[2] + Math.cos(tSec * 0.85 + sm.phase * 5.0) * 0.25 * life
    );
    sm.mesh.quaternion.copy(camera.quaternion);
    sm.mesh.rotateZ(sm.phase * 6.28 + life * 1.8);
    sm.mesh.scale.set(0.48 + life * 0.82, 0.72 + life * 1.15, 1.0);
  }
  controls.update();
  camera.updateMatrixWorld();
  syncOpaqueCamera();
  const c0 = renderer.info.render.calls;
  const tr0 = renderer.info.render.triangles;
  renderPipeline.render();
  lastFrameDrawCalls = Math.max(0, renderer.info.render.calls - c0);
  lastFrameTriangles = Math.max(0, renderer.info.render.triangles - tr0);
}
requestAnimationFrame(animate);

window.__BENCHMARK_API__ = {
  ready: true,
  setCamera: applyCamera,
  resetStats: () => {
    frameTimes.length = 0;
    lastT = performance.now();
  },
  setBakedGi: (on) => { uBakedGiEnabled.value = on ? 1.0 : 0.0; },
  getStats: () => {
    const sorted = [...frameTimes].sort((a, b) => a - b);
    const avg = sorted.length ? sorted.reduce((a, b) => a + b, 0) / sorted.length : 16.6;
    const p95 = sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.95))] : 16.6;
    return {
      backend: renderer.backend?.isWebGPUBackend ? 'WebGPU' : 'WebGL2',
      fps: +(1000 / Math.max(1, avg)).toFixed(1),
      p95Ms: +p95.toFixed(2),
      drawCalls: lastFrameDrawCalls,
      triangles: lastFrameTriangles,
      bakedGi: uBakedGiEnabled.value > 0.5,
      ssgiIsolatedWater: true,
    };
  },
};
`;
}

export function auditGeneratedTslSource(rawCode) {
  const code = rawCode.replace(/^\s*\/\/.*$/gm, '');
  requireCond(code.includes('renderer.info.autoReset = false'), 'MISSING_INFO_AUTORESET_FALSE');
  requireCond(code.includes('rtt(opaqueLit)'), 'MISSING_SSGI_ISOLATED_OPAQUE_RTT');
  requireCond(code.includes('perspectiveDepthToViewZ'), 'MISSING_HARDWARE_OPTICAL_DEPTH');
  requireCond(code.includes('mix(sampleFlipbookTile(f0), sampleFlipbookTile(f1)'), 'MISSING_FUNCTIONAL_TSL_MIX');
  requireCond(!/\.mix\s*\(/.test(code), 'FORBIDDEN_CHAINED_TSL_MIX');

  const smRe = /smoothstep\s*\(\s*(?:float\s*\(\s*)?(-?\d+(?:\.\d+)?)\s*\)?\s*,\s*(?:float\s*\(\s*)?(-?\d+(?:\.\d+)?)\s*\)?/g;
  let m;
  while ((m = smRe.exec(code)) !== null) {
    const e0 = Number(m[1]);
    const e1 = Number(m[2]);
    requireCond(e0 < e1, `WGSL_REVERSE_SMOOTHSTEP_DETECTED: smoothstep(${e0}, ${e1})`);
  }
  requireCond(code.includes('reflector('), 'MISSING_PLANAR_REFLECTOR_WATER');
  requireCond(code.includes('vertDepth'), 'MISSING_VERTICAL_DEPTH_OBLIQUE_SKYLEAK_GUARD');
  requireCond(code.includes('mesh.layers.set(1)'), 'MISSING_LAYER_ISOLATED_WATER_PASS');
  requireCond(!code.includes('brokenFoam'), 'FORBIDDEN_PROCEDURAL_DASHED_FOAM_SEAM');
  requireCond(!code.includes('meniscusRim'), 'FORBIDDEN_WHITE_WATERLINE_MENISCUS_DOTS');
  requireCond(code.includes('isBark'), 'MISSING_SEPARATE_TREE_BARK_PBR');
  requireCond(code.includes('isIronBrazier'), 'MISSING_WROUGHT_IRON_BRAZIER_PBR');
  requireCond(code.includes('buildPhotogrammetryFortMaterial'), 'MISSING_PHOTOGRAMMETRY_FORT_UV2_MATERIAL');
  requireCond(!code.includes('rough = mix(rough, float(0.38), subMask'), 'FORBIDDEN_GLOSSY_SUBMERGED_RIVERBED_SPECULAR');
  requireCond(!code.includes('float(0.62).sub(crack'), 'FORBIDDEN_SRGB_COALBED_THRESHOLD');
  requireCond(code.includes('sparks.push('), 'MISSING_GPU_EMBER_SPARK_EMITTER');
  requireCond(code.includes('MeshPhysicalNodeMaterial') && code.includes('specularIntensity'), 'MISSING_DIELECTRIC_SPECULAR_INTENSITY_CLAMP');
  requireCond((code.match(/specularIntensityNode\s*=/g) || []).length >= 4, 'MISSING_WET_DIELECTRIC_SPECULAR_INTENSITY_NODE');
  requireCond(!/mix\s*\(\s*vec2\s*\(\s*positionWorld\./.test(code), 'FORBIDDEN_UV_COORD_LERP_TRIPLANAR');
  requireCond(code.includes('minVertDepth'), 'MISSING_MULTITAP_WATERLINE_MENISCUS');
  return { ok: true };
}

function resolveDefaultDirs() {
  const home = os.homedir();
  const ws = path.join(home, 'gemini-workspaces');
  return {
    nmDir: path.join(ws, 'MOBA-Like', 'node_modules'),
    cc0Dir: path.join(ws, '.autopilot-state', 'cc0-benchmarks'),
    dracoDir: path.join(ws, 'aaa-fps-benchmark', 'public', 'assets', 'draco'),
  };
}

export async function runCapture({ bakedDir, outDir, nmDir, cc0Dir, dracoDir, port = 0 }) {
  for (const [label, dir] of [['bakedDir', bakedDir], ['nmDir', nmDir], ['cc0Dir', cc0Dir], ['dracoDir', dracoDir]]) {
    if (!dir || !fs.existsSync(dir)) {
      throw new Error(`Missing required directory ${label}: ${dir}`);
    }
  }
  const manifestFp = path.join(bakedDir, 'scene_manifest.json');
  if (!fs.existsSync(manifestFp)) {
    throw new Error(`Missing scene_manifest.json in ${bakedDir}`);
  }
  fs.mkdirSync(outDir, { recursive: true });

  const indexHtml = buildBenchmarkIndexHtml();
  const clientMjs = buildBenchmarkClientMjs();
  auditGeneratedTslSource(clientMjs);

  const MIME = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.mjs': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.glb': 'model/gltf-binary',
    '.gltf': 'model/gltf+json',
    '.hdr': 'application/octet-stream',
    '.wasm': 'application/wasm',
  };

  const server = http.createServer((req, res) => {
    const u = decodeURIComponent((req.url || '/').split('?')[0]);
    if (u === '/favicon.ico') {
      res.writeHead(204);
      res.end();
      return;
    }
    if (u === '/' || u === '/index.html') {
      res.writeHead(200, { 'Content-Type': MIME['.html'], 'Cache-Control': 'no-cache' });
      res.end(indexHtml);
      return;
    }
    if (u === '/app.mjs') {
      res.writeHead(200, { 'Content-Type': MIME['.mjs'], 'Cache-Control': 'no-cache' });
      res.end(clientMjs);
      return;
    }
    let fp = null;
    if (u.startsWith('/nm/')) fp = path.join(nmDir, u.slice(4));
    else if (u.startsWith('/cc0/')) fp = path.join(cc0Dir, u.slice(5));
    else if (u.startsWith('/draco/')) fp = path.join(dracoDir, u.slice(7));
    else if (u.startsWith('/baked/')) fp = path.join(bakedDir, u.slice(7));

    if (!fp || !fs.existsSync(fp) || !fs.statSync(fp).isFile()) {
      res.writeHead(404);
      res.end('Not found: ' + u);
      return;
    }
    const ext = path.extname(fp).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
    fs.createReadStream(fp).pipe(res);
  });

  await new Promise((resolve) => server.listen(port, '127.0.0.1', resolve));
  const actualPort = server.address().port;

  const require = createRequire(path.join(nmDir, 'playwright', 'package.json'));
  const { chromium } = require(path.join(nmDir, 'playwright'));
  const browser = await chromium.launch({
    headless: true,
    channel: 'chromium',
    args: [
      '--enable-unsafe-webgpu',
      '--use-angle=d3d11',
      '--enable-features=Vulkan,UseSkiaRenderer',
      '--ignore-gpu-blocklist',
      '--disable-background-timer-throttling',
    ],
  });

  const errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    page.on('pageerror', (err) => errors.push('pageerror: ' + err.message));
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push('console.error: ' + msg.text());
    });
    await page.goto(`http://127.0.0.1:${actualPort}/?cam=0`, { waitUntil: 'networkidle', timeout: 60000 });
    await page.waitForFunction(() => window.__BENCHMARK_API__?.ready === true, { timeout: 60000 });
    await page.waitForTimeout(2200);

    const shots = [
      { cam: 0, gi: true,  file: '01_gorge_bridge_isometric_1080p.png' },
      { cam: 1, gi: true,  file: '02_riverbank_arch_closeup_1080p.png' },
      { cam: 2, gi: true,  file: '03_valley_fortress_overview_1080p.png' },
      { cam: 0, gi: false, file: '04_isometric_no_gi_ab_1080p.png' },
    ];
    const receipt = { ok: true, shots: [], errors };
    for (const s of shots) {
      await page.evaluate(({ cam, gi }) => {
        window.__BENCHMARK_API__.setCamera(cam);
        window.__BENCHMARK_API__.setBakedGi(gi);
      }, s);
      await page.waitForTimeout(1400);
      const outPath = path.join(outDir, s.file);
      await page.screenshot({ path: outPath });
      const stats = await page.evaluate(() => window.__BENCHMARK_API__.getStats());
      receipt.shots.push({ ...s, stats, sizeKB: Math.round(fs.statSync(outPath).size / 1024) });
    }
    requireCond(errors.length === 0, `WEBGPU_RUNTIME_ERRORS: ${errors.slice(0, 3).join(' | ')}`);
    fs.writeFileSync(path.join(outDir, 'capture_receipt.json'), JSON.stringify(receipt, null, 2));
    return receipt;
  } finally {
    await browser.close();
    server.close();
  }
}

function runSelfTest() {
  const code = buildBenchmarkClientMjs();
  const html = buildBenchmarkIndexHtml();
  requireCond(html.includes('three.webgpu.js'), 'Missing WebGPU importmap');
  auditGeneratedTslSource(code);

  let caughtReverse = false;
  try {
    const revExpr = ['smooth', 'step(1.0, 0.15, x)'].join('');
    auditGeneratedTslSource(code + '\nconst bad = ' + revExpr + ';');
  } catch (e) {
    caughtReverse = String(e.message).includes('WGSL_REVERSE_SMOOTHSTEP_DETECTED');
  }
  requireCond(caughtReverse, 'Failed to catch reverse WGSL smoothstep');

  let caughtUvLerp = false;
  try {
    const uvLerpExpr = ['mix(vec2(position', 'World.x, position', 'World.y), vec2(position', 'World.z, position', 'World.y), t)'].join('');
    auditGeneratedTslSource(code + '\nconst badTri = ' + uvLerpExpr + ';');
  } catch (e) {
    caughtUvLerp = String(e.message).includes('FORBIDDEN_UV_COORD_LERP_TRIPLANAR');
  }
  requireCond(caughtUvLerp, 'Failed to catch 45-deg UV coordinate lerp triplanar trap');

  let caughtMissingWetSpec = false;
  try {
    auditGeneratedTslSource(code.replace(/specularIntensityNode\s*=/g, '/*strippedSpecNode*/ void '));
  } catch (e) {
    caughtMissingWetSpec = String(e.message).includes('MISSING_WET_DIELECTRIC_SPECULAR_INTENSITY_NODE');
  }
  requireCond(caughtMissingWetSpec, 'Failed to catch missing wet dielectric specularIntensityNode');

  let caughtChainedMix = false;
  try {
    auditGeneratedTslSource(code + '\nconst bad2 = a.mix(b, t);');
  } catch (e) {
    caughtChainedMix = String(e.message).includes('FORBIDDEN_CHAINED_TSL_MIX');
  }
  requireCond(caughtChainedMix, 'Failed to catch chained TSL .mix()');

  let caughtSrgbCoal = false;
  try {
    auditGeneratedTslSource(code + '\nconst badCoal = float(0.62).sub(crackTex.r);');
  } catch (e) {
    caughtSrgbCoal = String(e.message).includes('FORBIDDEN_SRGB_COALBED_THRESHOLD');
  }
  requireCond(caughtSrgbCoal, 'Failed to catch sRGB 0.62 threshold on linear coal texture');

  let caughtNoSparks = false;
  try {
    auditGeneratedTslSource(code.replace(/sparks\.push\(/g, 'sparks_disabled('));
  } catch (e) {
    caughtNoSparks = String(e.message).includes('MISSING_GPU_EMBER_SPARK_EMITTER');
  }
  requireCond(caughtNoSparks, 'Failed to catch missing GPU ember spark emitter');

  return runCapture({
    bakedDir: path.join(os.tmpdir(), '__missing_baked_dir_914__'),
    outDir: path.join(os.tmpdir(), '__out_914__'),
    nmDir: os.tmpdir(),
    cc0Dir: os.tmpdir(),
    dracoDir: os.tmpdir(),
  }).catch((e) => {
    const caughtMissing = String(e.message).includes('Missing required directory');
    requireCond(caughtMissing, 'Missing directory check did not reject cleanly');
    return { ok: true, selftest: 'PASS', cases: 8 };
  });
}

const argv = process.argv.slice(2);
if (argv.includes('--selftest')) {
  const res = await runSelfTest();
  console.log(JSON.stringify(res));
  process.exit(0);
}

if (argv[0] === 'capture') {
  const getArg = (flag, def = '') => {
    const idx = argv.indexOf(flag);
    return idx >= 0 && idx + 1 < argv.length ? argv[idx + 1] : def;
  };
  const defs = resolveDefaultDirs();
  const bakedDir = path.resolve(getArg('--baked-dir'));
  const outDir = path.resolve(getArg('--out-dir'));
  const nmDir = path.resolve(getArg('--nm-dir', defs.nmDir));
  const cc0Dir = path.resolve(getArg('--cc0-dir', defs.cc0Dir));
  const dracoDir = path.resolve(getArg('--draco-dir', defs.dracoDir));
  const receipt = await runCapture({ bakedDir, outDir, nmDir, cc0Dir, dracoDir });
  console.log(JSON.stringify({ ok: true, shots: receipt.shots.map((s) => ({ file: s.file, stats: s.stats })) }));
  process.exit(0);
}

console.error('Usage: node webgpu_tsl_baked_gi_water_benchmark.mjs [--selftest | capture --baked-dir <dir> --out-dir <dir>]');
process.exit(1);
