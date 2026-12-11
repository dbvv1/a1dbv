#!/usr/bin/env node
/**
 * Blender 4.5 -> Three.js r186+ Runtime Bridge & GLB Contract Verifier (ESM)
 *
 * Bridges Blender 4.5 LTS headless glTF 2.0 exports to Three.js r186+ runtime:
 * 1. BlenderRigPoseDriver: Quaternion conjugation for Blender +Y bone axes
 *    (q_local = inv(parentModelBindQ) * deltaCharQ * parentModelBindQ * restLocalQ)
 *    so procedural aim/recoil/hit-react never flips limbs on 180-deg rest bones.
 * 2. Blender Z-up -> glTF Y-up coordinate helpers & AABB ground-contact assertions.
 * 3. AgX/ACES PBR material & column-major GLSL ACES matrix guardrails.
 * 4. Headless Node 22 + Three.js r186+ GLTFLoader runtime auditor (TANGENT vec4,
 *    SkinnedMesh weight normalization, multi-clip conservative boundingSphere,
 *    and live bone conjugation verification on exported .glb assets).
 */

import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

// ---------------------------------------------------------------------------
// 1. Pure-Math Quaternion & Coordinate Primitives (Zero External Deps)
// ---------------------------------------------------------------------------

export function quatIdentity() {
  return [0, 0, 0, 1];
}

export function quatNormalize(q) {
  const len = Math.hypot(q[0], q[1], q[2], q[3]);
  if (len < 1e-12) return [0, 0, 0, 1];
  return [q[0] / len, q[1] / len, q[2] / len, q[3] / len];
}

export function quatConjugate(q) {
  return [-q[0], -q[1], -q[2], q[3]];
}

export function quatMultiply(a, b) {
  const [ax, ay, az, aw] = a;
  const [bx, by, bz, bw] = b;
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz,
  ];
}

export function quatFromAxisAngle(axis, rad) {
  const len = Math.hypot(axis[0], axis[1], axis[2]);
  if (len < 1e-12) return [0, 0, 0, 1];
  const half = rad * 0.5;
  const s = Math.sin(half) / len;
  return quatNormalize([axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(half)]);
}

export function quatRotateVec3(q, v) {
  const qv = [v[0], v[1], v[2], 0];
  const r = quatMultiply(quatMultiply(q, qv), quatConjugate(q));
  return [r[0], r[1], r[2]];
}

export function quatSlerp(a, b, t) {
  let [bx, by, bz, bw] = b;
  let dot = a[0] * bx + a[1] * by + a[2] * bz + a[3] * bw;
  if (dot < 0) {
    dot = -dot;
    bx = -bx;
    by = -by;
    bz = -bz;
    bw = -bw;
  }
  if (dot > 0.9995) {
    return quatNormalize([
      a[0] + t * (bx - a[0]),
      a[1] + t * (by - a[1]),
      a[2] + t * (bz - a[2]),
      a[3] + t * (bw - a[3]),
    ]);
  }
  const theta0 = Math.acos(Math.min(1, Math.max(-1, dot)));
  const sin0 = Math.sin(theta0);
  const w0 = Math.sin((1 - t) * theta0) / sin0;
  const w1 = Math.sin(t * theta0) / sin0;
  return quatNormalize([
    a[0] * w0 + bx * w1,
    a[1] * w0 + by * w1,
    a[2] * w0 + bz * w1,
    a[3] * w0 + bw * w1,
  ]);
}

export function angleBetweenVec3Deg(u, v) {
  const lu = Math.hypot(u[0], u[1], u[2]);
  const lv = Math.hypot(v[0], v[1], v[2]);
  if (lu < 1e-12 || lv < 1e-12) return 0;
  const dot = (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (lu * lv);
  return (Math.acos(Math.min(1, Math.max(-1, dot))) * 180) / Math.PI;
}

/**
 * Exact Blender Z-up (+X right, +Y forward, +Z up) -> glTF/Three.js Y-up
 * (+X right, +Y up, -Z forward) coordinate mapping.
 */
export function convertBlenderToGltfPoint(x, y, z) {
  return [x, z, -y];
}

export function convertGltfToBlenderPoint(x, y, z) {
  return [x, -z, y];
}

// ---------------------------------------------------------------------------
// 2. BlenderRigPoseDriver (Quaternion Conjugation for +Y Bone Axes)
// ---------------------------------------------------------------------------

function readNodeQuat(node) {
  if (Array.isArray(node.quaternion)) return quatNormalize(node.quaternion);
  if (node.quaternion && typeof node.quaternion.x === "number") {
    return quatNormalize([
      node.quaternion.x,
      node.quaternion.y,
      node.quaternion.z,
      node.quaternion.w,
    ]);
  }
  return quatIdentity();
}

function writeNodeQuat(node, q) {
  if (Array.isArray(node.quaternion)) {
    node.quaternion[0] = q[0];
    node.quaternion[1] = q[1];
    node.quaternion[2] = q[2];
    node.quaternion[3] = q[3];
  } else if (node.quaternion && typeof node.quaternion.set === "function") {
    node.quaternion.set(q[0], q[1], q[2], q[3]);
  } else if (node.quaternion) {
    node.quaternion.x = q[0];
    node.quaternion.y = q[1];
    node.quaternion.z = q[2];
    node.quaternion.w = q[3];
  }
}

export class BlenderRigPoseDriver {
  /**
   * Captures bind-pose model-space quaternions for every bone under `root`.
   * Works with Three.js Object3D/Bone trees as well as plain JS bone trees.
   */
  constructor(root) {
    this.root = root;
    this.records = new Map();
    this._captureTree(root, quatIdentity());
  }

  _captureTree(node, parentModelQ) {
    if (!node) return;
    const restLocalQ = readNodeQuat(node);
    const modelBindQ = quatNormalize(quatMultiply(parentModelQ, restLocalQ));
    if (node.isBone || node.type === "Bone") {
      const key = node.name || `bone_${this.records.size}`;
      this.records.set(key, {
        name: key,
        node,
        restLocalQ,
        parentModelBindQ: parentModelQ,
        invParentModelBindQ: quatConjugate(parentModelQ),
        modelBindQ,
      });
    }
    const children = node.children || [];
    for (const child of children) {
      this._captureTree(child, modelBindQ);
    }
  }

  getBoneNames() {
    return Array.from(this.records.keys());
  }

  resetToBindPose() {
    for (const rec of this.records.values()) {
      writeNodeQuat(rec.node, rec.restLocalQ);
    }
  }

  /**
   * Computes conjugated local quaternion for a character-space delta rotation:
   *   deltaLocalQ = inv(parentModelBindQ) * deltaCharQ * parentModelBindQ
   *   q_local     = deltaLocalQ * restLocalQ
   */
  computeConjugatedLocalQuat(boneName, deltaCharQ, blend = 1.0) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const qChar = quatNormalize(deltaCharQ);
    const deltaLocal = quatNormalize(
      quatMultiply(
        quatMultiply(rec.invParentModelBindQ, qChar),
        rec.parentModelBindQ
      )
    );
    const targetLocal = quatNormalize(quatMultiply(deltaLocal, rec.restLocalQ));
    if (blend >= 0.9999) return targetLocal;
    if (blend <= 0.0001) return [...rec.restLocalQ];
    return quatSlerp(rec.restLocalQ, targetLocal, blend);
  }

  applyCharacterSpaceDelta(boneName, deltaCharQ, blend = 1.0) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const q = this.computeConjugatedLocalQuat(boneName, deltaCharQ, blend);
    writeNodeQuat(rec.node, q);
    return q;
  }

  /**
   * Evaluates a bone's current model-space orientation relative to `this.root`.
   */
  getCurrentModelQuat(boneName) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const chain = [];
    let cur = rec.node;
    while (cur && cur !== this.root) {
      chain.push(cur);
      cur = cur.parent;
    }
    let acc = readNodeQuat(this.root);
    for (let i = chain.length - 1; i >= 0; i--) {
      acc = quatNormalize(quatMultiply(acc, readNodeQuat(chain[i])));
    }
    return acc;
  }
}

// ---------------------------------------------------------------------------
// 3. AABB, PBR Material & ACES Column-Major Matrix Guardrails
// ---------------------------------------------------------------------------

export function assertGlbAabbContract(aabb, spec = {}) {
  const {
    minHeight = 0.05,
    maxHeight = 100.0,
    groundTolerance = 0.05,
    requireGrounded = true,
  } = spec;
  const issues = [];
  const vals = [...aabb.min, ...aabb.max];
  if (vals.some((v) => !Number.isFinite(v))) {
    issues.push("AABB contains non-finite coordinates");
    return { ok: false, issues };
  }
  const dx = aabb.max[0] - aabb.min[0];
  const dy = aabb.max[1] - aabb.min[1];
  const dz = aabb.max[2] - aabb.min[2];
  if (dx <= 1e-5 || dy <= 1e-5 || dz <= 1e-5) {
    issues.push(`Degenerate AABB extent (${dx.toFixed(4)}, ${dy.toFixed(4)}, ${dz.toFixed(4)})`);
  }
  if (dy < minHeight || dy > maxHeight) {
    issues.push(`Height ${dy.toFixed(4)}m outside [${minHeight}, ${maxHeight}]m`);
  }
  if (requireGrounded && Math.abs(aabb.min[1]) > groundTolerance) {
    issues.push(`minY=${aabb.min[1].toFixed(4)}m exceeds groundTolerance=${groundTolerance}m`);
  }
  return { ok: issues.length === 0, extent: [dx, dy, dz], issues };
}

export function auditPbrMaterialContract(mat, role = "generic") {
  const issues = [];
  const metalness = typeof mat.metalness === "number" ? mat.metalness : 0;
  const clearcoat = typeof mat.clearcoat === "number" ? mat.clearcoat : 0;
  const envMapIntensity =
    typeof mat.envMapIntensity === "number" ? mat.envMapIntensity : 1.0;

  // AgX/ACES guardrail: pure untextured metal + clearcoat > 0 creates milky plastic sheen.
  // Note: when metalnessMap (ORM) is bound, glTF metalnessFactor=1.0 acts as a texture
  // multiplier (e.g., dielectric clearcoat paint with B=0.05 in ORM), so only flag
  // scalar pure metals without a metalnessMap.
  const hasMetalnessMap = Boolean(mat.metalnessMap);
  if (!hasMetalnessMap && metalness >= 0.85 && clearcoat > 0.05) {
    issues.push(
      `Material "${mat.name || "unnamed"}" has clearcoat=${clearcoat.toFixed(2)} on pure metal (metalness=${metalness.toFixed(2)}); set clearcoat=0`
    );
  }
  // Stylized character diffuse protection (MOBA/FPS lesson: keep 0.14..0.16)
  if (role === "stylized_character" && metalness > 0.25) {
    issues.push(
      `Stylized character material "${mat.name || "unnamed"}" metalness=${metalness.toFixed(2)} > 0.25 risks dark diffuse collapse; use 0.14..0.16`
    );
  }
  // Outdoor ground shadow protection (Star-Rush/MOBA lesson: envMapIntensity ~0.20)
  if (role === "outdoor_ground" && envMapIntensity > 0.35) {
    issues.push(
      `Outdoor ground material "${mat.name || "unnamed"}" envMapIntensity=${envMapIntensity.toFixed(2)} > 0.35 washes out key-sun shadows; use <=0.25`
    );
  }
  return { ok: issues.length === 0, issues };
}

/**
 * Verifies GLSL mat3 ACES input matrix is in GLSL column-major order
 * (first column ~ [0.59719, 0.07600, 0.02840]) rather than transposed row-major
 * (first 3 floats ~ [0.59719, 0.35458, 0.04823], which shifts skies magenta).
 */
export function verifyAcesMatrixColumnMajor(glslSource) {
  const matRegex = /mat3\s*\(([^)]+)\)/g;
  const issues = [];
  let checked = 0;
  let match;
  while ((match = matRegex.exec(glslSource)) !== null) {
    const nums = match[1]
      .split(",")
      .map((s) => Number.parseFloat(s.trim()))
      .filter((n) => Number.isFinite(n));
    if (nums.length !== 9) continue;
    // Detect ACES sRGB->AP1 input matrix signature
    if (Math.abs(nums[0] - 0.59719) < 0.01) {
      checked++;
      if (Math.abs(nums[1] - 0.35458) < 0.02 && Math.abs(nums[3] - 0.076) < 0.02) {
        issues.push(
          "ACES input mat3 is in row-major order (nums[1]~0.35458); GLSL mat3() is column-major and will shift sky tones magenta"
        );
      }
    }
  }
  return { ok: issues.length === 0, checked, issues };
}

// ---------------------------------------------------------------------------
// 4. Headless Three.js r186+ GLB Runtime Auditor
// ---------------------------------------------------------------------------

async function loadThreeRuntime(threeDir) {
  const candidates = [];
  if (threeDir) {
    candidates.push(path.join(threeDir, "node_modules", "three", "build", "three.module.js"));
    candidates.push(path.join(threeDir, "three", "build", "three.module.js"));
  }
  if (process.env.THREE_VERIFY_DIR) {
    candidates.push(
      path.join(process.env.THREE_VERIFY_DIR, "node_modules", "three", "build", "three.module.js")
    );
  }
  for (const cand of candidates) {
    if (fs.existsSync(cand)) {
      const threeRoot = path.dirname(path.dirname(cand));
      const THREE = await import(pathToFileURL(cand).href);
      const gltfPath = path.join(threeRoot, "examples", "jsm", "loaders", "GLTFLoader.js");
      const { GLTFLoader } = await import(pathToFileURL(gltfPath).href);
      return { THREE, GLTFLoader };
    }
  }
  const THREE = await import("three");
  const { GLTFLoader } = await import("three/examples/jsm/loaders/GLTFLoader.js");
  return { THREE, GLTFLoader };
}

function installHeadlessDomShims() {
  if (typeof globalThis.self === "undefined") {
    globalThis.self = globalThis;
  }
  if (typeof globalThis.createImageBitmap === "undefined") {
    globalThis.createImageBitmap = async () => ({
      width: 4,
      height: 4,
      close() {},
    });
  }
  if (typeof globalThis.document === "undefined") {
    globalThis.document = {
      createElementNS: () => ({}),
      createElement: () => ({}),
    };
  }
}

export async function auditGlbWithThree(glbPath, options = {}) {
  const { threeDir = null, samplesPerClip = 8, role = "generic" } = options;
  installHeadlessDomShims();
  const { THREE, GLTFLoader } = await loadThreeRuntime(threeDir);

  const buf = fs.readFileSync(glbPath);
  const arrayBuffer = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  const loader = new GLTFLoader();

  const gltf = await new Promise((resolve, reject) => {
    loader.parse(arrayBuffer, "", resolve, reject);
  });

  gltf.scene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(gltf.scene);
  const aabb = {
    min: [box.min.x, box.min.y, box.min.z],
    max: [box.max.x, box.max.y, box.max.z],
  };

  let meshCount = 0;
  let skinnedMeshCount = 0;
  let totalTris = 0;
  const issues = [];
  const materialsChecked = new Set();

  gltf.scene.traverse((obj) => {
    if (!obj.isMesh) return;
    meshCount++;
    const geom = obj.geometry;
    if (geom.index) totalTris += Math.floor(geom.index.count / 3);
    else if (geom.attributes.position) totalTris += Math.floor(geom.attributes.position.count / 3);

    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    const hasNormalMap = mats.some((m) => m && m.normalMap);
    if (hasNormalMap && !geom.attributes.tangent) {
      issues.push(`Normal-mapped mesh "${obj.name}" missing TANGENT vec4 attribute`);
    }
    for (const m of mats) {
      if (!m || materialsChecked.has(m.uuid)) continue;
      materialsChecked.add(m.uuid);
      const res = auditPbrMaterialContract(m, role);
      if (!res.ok) issues.push(...res.issues);
    }

    if (obj.isSkinnedMesh) {
      skinnedMeshCount++;
      const sw = geom.attributes.skinWeight;
      if (!sw) {
        issues.push(`SkinnedMesh "${obj.name}" missing skinWeight attribute`);
      } else {
        let badWeights = 0;
        for (let i = 0; i < sw.count; i++) {
          const sum = sw.getX(i) + sw.getY(i) + sw.getZ(i) + sw.getW(i);
          if (!Number.isFinite(sum) || Math.abs(sum - 1.0) > 2e-3) badWeights++;
        }
        if (badWeights > 0) {
          issues.push(`SkinnedMesh "${obj.name}" has ${badWeights} unnormalized skinWeight vertices`);
        }
      }
      const ibms = obj.skeleton?.boneInverses || [];
      for (let b = 0; b < ibms.length; b++) {
        if (ibms[b].elements.some((v) => !Number.isFinite(v))) {
          issues.push(`SkinnedMesh "${obj.name}" bone ${b} has non-finite inverseBindMatrix`);
        }
      }
    }
  });

  // Live BlenderRigPoseDriver conjugation check + multi-clip boundingSphere
  let rigAudit = null;
  const driver = new BlenderRigPoseDriver(gltf.scene);
  const boneNames = driver.getBoneNames();
  if (boneNames.length > 0) {
    const testDelta = quatFromAxisAngle([1, 0, 0], Math.PI / 4); // +45 deg char-space pitch
    let maxConjugationErrDeg = 0;
    for (const bName of boneNames) {
      driver.resetToBindPose();
      const bindModelQ = driver.records.get(bName).modelBindQ;
      const expectedDir = quatRotateVec3(
        quatMultiply(testDelta, bindModelQ),
        [0, 1, 0]
      );
      driver.applyCharacterSpaceDelta(bName, testDelta, 1.0);
      const actualModelQ = driver.getCurrentModelQuat(bName);
      const actualDir = quatRotateVec3(actualModelQ, [0, 1, 0]);
      const errDeg = angleBetweenVec3Deg(expectedDir, actualDir);
      if (errDeg > maxConjugationErrDeg) maxConjugationErrDeg = errDeg;
    }
    driver.resetToBindPose();
    if (maxConjugationErrDeg > 1e-3) {
      issues.push(
        `BlenderRigPoseDriver max conjugation error ${maxConjugationErrDeg.toFixed(5)} deg > 1e-3 deg`
      );
    }

    // Evaluate multi-clip animated conservative bounding sphere
    let maxRadius = 0;
    const center = new THREE.Vector3();
    box.getCenter(center);
    const clips = gltf.animations || [];
    if (clips.length > 0) {
      const mixer = new THREE.AnimationMixer(gltf.scene);
      const bonePos = new THREE.Vector3();
      for (const clip of clips) {
        const action = mixer.clipAction(clip);
        action.reset().play();
        const dur = Math.max(clip.duration, 1e-3);
        for (let s = 0; s <= samplesPerClip; s++) {
          mixer.setTime((dur * s) / samplesPerClip);
          gltf.scene.updateMatrixWorld(true);
          for (const rec of driver.records.values()) {
            rec.node.getWorldPosition(bonePos);
            const d = bonePos.distanceTo(center);
            if (d > maxRadius) maxRadius = d;
          }
        }
        action.stop();
      }
      driver.resetToBindPose();
    }
    const baseSphere = box.getBoundingSphere(new THREE.Sphere());
    rigAudit = {
      boneCount: boneNames.length,
      clipCount: clips.length,
      clipNames: clips.map((c) => c.name),
      maxConjugationErrDeg: Number(maxConjugationErrDeg.toFixed(6)),
      recommendedBoundingSphere: {
        center: [
          Number(baseSphere.center.x.toFixed(4)),
          Number(baseSphere.center.y.toFixed(4)),
          Number(baseSphere.center.z.toFixed(4)),
        ],
        radius: Number((Math.max(baseSphere.radius, maxRadius) * 1.15).toFixed(4)),
      },
    };
  }

  return {
    ok: issues.length === 0,
    file: path.basename(glbPath),
    bytes: buf.length,
    meshCount,
    skinnedMeshCount,
    totalTris,
    materialCount: materialsChecked.size,
    aabb: {
      min: aabb.min.map((v) => Number(v.toFixed(4))),
      max: aabb.max.map((v) => Number(v.toFixed(4))),
    },
    rigAudit,
    issues,
  };
}

// ---------------------------------------------------------------------------
// 5. Built-in Self-Test (Positive + Negative Regression Coverage)
// ---------------------------------------------------------------------------

function runSelfTest() {
  const results = [];
  const check = (name, cond, detail = "") => {
    if (!cond) throw new Error(`SELFTEST FAILED [${name}]: ${detail}`);
    results.push({ name, ok: true, detail });
  };

  // Test 1: 180-deg flipped Blender +Y bone chain conjugation vs naive bug
  const root = { name: "Armature", type: "Object3D", quaternion: [0, 0, 0, 1], children: [] };
  const parentBone = {
    name: "UpperArm_L",
    type: "Bone",
    isBone: true,
    parent: root,
    // 180-deg around Z (common Blender +Y bone axis export)
    quaternion: quatFromAxisAngle([0, 0, 1], Math.PI),
    children: [],
  };
  const childBone = {
    name: "ForeArm_L",
    type: "Bone",
    isBone: true,
    parent: parentBone,
    quaternion: quatFromAxisAngle([0, 1, 0], Math.PI * 0.5),
    children: [],
  };
  root.children.push(parentBone);
  parentBone.children.push(childBone);

  const driver = new BlenderRigPoseDriver(root);
  const deltaChar = quatFromAxisAngle([1, 0, 0], Math.PI / 3); // +60 deg char-space pitch
  const bindQ = driver.records.get("ForeArm_L").modelBindQ;
  const expectedDir = quatRotateVec3(quatMultiply(deltaChar, bindQ), [0, 1, 0]);

  // Naive bug proof: multiplying deltaChar directly in local space flips rotation (120 deg error)
  const naiveLocal = quatMultiply(deltaChar, childBone.quaternion);
  const naiveModel = quatMultiply(parentBone.quaternion, naiveLocal);
  const naiveDir = quatRotateVec3(naiveModel, [0, 1, 0]);
  const naiveErr = angleBetweenVec3Deg(expectedDir, naiveDir);
  check("naive_override_fails_on_flipped_bone", naiveErr > 60, `naiveErr=${naiveErr.toFixed(2)}deg`);

  // Conjugated driver proof: exact 0.0000 deg error
  driver.applyCharacterSpaceDelta("ForeArm_L", deltaChar, 1.0);
  const conjModel = driver.getCurrentModelQuat("ForeArm_L");
  const conjDir = quatRotateVec3(conjModel, [0, 1, 0]);
  const conjErr = angleBetweenVec3Deg(expectedDir, conjDir);
  check("conjugated_driver_exact", conjErr < 1e-4, `conjErr=${conjErr.toFixed(6)}deg`);

  // Test 2: Blender Z-up <-> glTF Y-up round-trip
  const gPt = convertBlenderToGltfPoint(1.5, 2.0, 3.5);
  check("blender_to_gltf_axis", gPt[0] === 1.5 && gPt[1] === 3.5 && gPt[2] === -2.0);
  const bPt = convertGltfToBlenderPoint(...gPt);
  check("gltf_to_blender_roundtrip", bPt[0] === 1.5 && bPt[1] === 2.0 && bPt[2] === 3.5);

  // Test 3: AABB contract positive & negative
  check("aabb_valid", assertGlbAabbContract({ min: [-1, 0, -1], max: [1, 1.8, 1] }).ok);
  check("aabb_floating_rejected", !assertGlbAabbContract({ min: [-1, 0.4, -1], max: [1, 2.2, 1] }).ok);

  // Test 4: PBR material guardrails positive & negative
  check("pbr_pure_gold_clean", auditPbrMaterialContract({ name: "Gold24K", metalness: 0.98, clearcoat: 0 }).ok);
  check("pbr_gold_clearcoat_rejected", !auditPbrMaterialContract({ name: "BadGold", metalness: 0.98, clearcoat: 0.8 }).ok);
  check("pbr_ground_env_rejected", !auditPbrMaterialContract({ name: "Ground", envMapIntensity: 0.9 }, "outdoor_ground").ok);

  // Test 5: ACES column-major matrix guard positive & negative
  const goodGlsl = "const mat3 ACESIn = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);";
  const badGlsl = "const mat3 ACESIn = mat3(0.59719, 0.35458, 0.04823, 0.07600, 0.90834, 0.01566, 0.02840, 0.13383, 0.83777);";
  check("aces_col_major_pass", verifyAcesMatrixColumnMajor(goodGlsl).ok);
  check("aces_row_major_rejected", !verifyAcesMatrixColumnMajor(badGlsl).ok);

  return { ok: true, passed: results.length, checks: results };
}

// ---------------------------------------------------------------------------
// 6. CLI Entry
// ---------------------------------------------------------------------------

async function main() {
  const args = process.argv.slice(2);
  if (args.includes("--selftest")) {
    const out = runSelfTest();
    console.log(JSON.stringify(out, null, 2));
    return;
  }

  const cmd = args[0];
  if (cmd === "audit-glb") {
    const target = args[1];
    if (!target) {
      console.error("Usage: node blender45_threejs_bridge.mjs audit-glb <file.glb|dir> [--three-dir <dir>]");
      process.exit(2);
    }
    const tdIdx = args.indexOf("--three-dir");
    const threeDir = tdIdx >= 0 ? args[tdIdx + 1] : null;
    const stat = fs.statSync(target);
    const files = stat.isDirectory()
      ? fs.readdirSync(target).filter((f) => f.toLowerCase().endsWith(".glb")).sort().map((f) => path.join(target, f))
      : [target];

    const reports = [];
    for (const f of files) {
      reports.push(await auditGlbWithThree(f, { threeDir }));
    }
    const allOk = reports.every((r) => r.ok);
    console.log(JSON.stringify({ ok: allOk, count: reports.length, reports }, null, 2));
    if (!allOk) process.exit(1);
    return;
  }

  console.error("Usage: node blender45_threejs_bridge.mjs [--selftest | audit-glb <path> [--three-dir <dir>]]");
  process.exit(2);
}

const isMain = process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url;
if (isMain) {
  main().catch((err) => {
    console.error(err?.stack || String(err));
    process.exit(1);
  });
}
