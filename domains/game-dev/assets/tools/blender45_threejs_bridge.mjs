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

// Universal ESM: Node built-ins (`node:fs`, `node:path`, `node:url`) are lazily
// imported only inside CLI / headless auditor functions so browser Three.js
// consumers can `import { mountBlenderRiggedCharacter, BlenderRigPoseDriver }`
// directly without a bundler.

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

const BONE_ROLE_PATTERNS = {
  hips: /^(hips|pelvis|root_?hips|mixamorig:?hips)$/i,
  pelvis: /^(hips|pelvis|root_?hips|mixamorig:?hips)$/i,
  spine: [/^(spine|spine_01|mixamorig:?spine)$/i, /^(spine1|mixamorig:?spine1)$/i],
  spinelower: [/^(spine|spine_01|torso|mixamorig:?spine)$/i, /^(spine1|mixamorig:?spine1)$/i],
  torso: [/^(torso|spine_01|spine|mixamorig:?spine)$/i, /^(spine1|chest|spine_02)$/i],
  chest: [/^(chest|spine_02|spine_03|spine2|upper_?chest|mixamorig:?spine2)$/i, /^(spine1|mixamorig:?spine1)$/i],
  upperchest: [/^(upper_?chest|spine_03|spine2|chest|spine_02|mixamorig:?spine2)$/i, /^(spine1|mixamorig:?spine1)$/i],
  neck: /^(neck|neck_01|mixamorig:?neck)$/i,
  head: /^(head|mixamorig:?head)$/i,
  leftfoot: /^(leftfoot|foot_l|foot\.l|l_foot|mixamorig:?leftfoot)$/i,
  rightfoot: /^(rightfoot|foot_r|foot\.r|r_foot|mixamorig:?rightfoot)$/i,
  lefthand: /^(lefthand|hand_l|hand\.l|l_hand|mixamorig:?lefthand)$/i,
  righthand: /^(righthand|hand_r|hand\.r|r_hand|mixamorig:?righthand)$/i,
  leftupperarm: /^(leftupperarm|leftarm|upperarm_l|upper_?arm_l|upperarm\.l|upper_?arm\.l|l_upper_?arm|arm_l|arm\.l|mixamorig:?leftarm)$/i,
  rightupperarm: /^(rightupperarm|rightarm|upperarm_r|upper_?arm_r|upperarm\.r|upper_?arm\.r|r_upper_?arm|arm_r|arm\.r|mixamorig:?rightarm)$/i,
  leftforearm: /^(leftforearm|leftlowerarm|forearm_l|fore_?arm_l|forearm\.l|lowerarm_l|lower_?arm_l|lowerarm\.l|l_fore_?arm|mixamorig:?leftforearm)$/i,
  rightforearm: /^(rightforearm|rightlowerarm|forearm_r|fore_?arm_r|forearm\.r|lowerarm_r|lower_?arm_r|lowerarm\.r|r_fore_?arm|mixamorig:?rightforearm)$/i,
  leftthigh: /^(leftthigh|leftupleg|thigh_l|thigh\.l|upleg_l|upleg\.l|l_thigh|mixamorig:?leftupleg)$/i,
  rightthigh: /^(rightthigh|rightupleg|thigh_r|thigh\.r|upleg_r|upleg\.r|r_thigh|mixamorig:?rightupleg)$/i,
  leftshin: /^(leftshin|leftleg|leftcalf|shin_l|shin\.l|calf_l|calf\.l|leg_l|leg\.l|l_shin|l_calf|mixamorig:?leftleg)$/i,
  rightshin: /^(rightshin|rightleg|rightcalf|shin_r|shin\.r|calf_r|calf\.r|leg_r|leg\.r|r_shin|r_calf|mixamorig:?rightleg)$/i,
};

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

  _isRootBone() {
    return Boolean(this.root && (this.root.isBone || this.root.type === "Bone"));
  }

  _captureTree(node, parentModelQ) {
    if (!node) return;
    const isContainerRoot = node === this.root && !(node.isBone || node.type === "Bone");
    const restLocalQ = isContainerRoot ? quatIdentity() : readNodeQuat(node);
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

  /**
   * Resolves an exact bone name, RegExp, or cross-rig semantic alias
   * (Mixamo `Hips`/`Chest`/`LeftFoot`, UE5_CORE `Pelvis`/`Spine_02`/`Foot_L`,
   * or Blender `.L`/`.R` conventions). Returns `null` when unmatched.
   */
  resolveBoneName(query) {
    if (!query) return null;
    if (typeof query === "string" && this.records.has(query)) return query;
    if (query instanceof RegExp) {
      for (const name of this.records.keys()) {
        if (query.test(name)) return name;
      }
      return null;
    }
    if (typeof query === "string") {
      const normalized = query.trim().toLowerCase().replace(/[\s_-]+/g, "");
      const pat = BONE_ROLE_PATTERNS[normalized];
      if (pat) {
        const tiers = Array.isArray(pat) ? pat : [pat];
        for (const tierPat of tiers) {
          for (const name of this.records.keys()) {
            if (tierPat.test(name)) return name;
          }
        }
      }
      const lower = query.trim().toLowerCase();
      for (const name of this.records.keys()) {
        if (name.toLowerCase() === lower) return name;
      }
    }
    return null;
  }

  resetToBindPose() {
    for (const rec of this.records.values()) {
      writeNodeQuat(rec.node, rec.restLocalQ);
    }
  }

  /**
   * Evaluates a bone's parent chain current model-space orientation relative to `this.root`.
   */
  getParentCurrentModelQuat(boneName) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const chain = [];
    let cur = rec.node.parent;
    while (cur && cur !== this.root) {
      chain.push(cur);
      cur = cur.parent;
    }
    let acc = this._isRootBone() ? readNodeQuat(this.root) : quatIdentity();
    for (let i = chain.length - 1; i >= 0; i--) {
      acc = quatNormalize(quatMultiply(acc, readNodeQuat(chain[i])));
    }
    return acc;
  }

  /**
   * Computes conjugated local quaternion for a character-space delta rotation:
   *   - Default (`additive: false`): relative to bind pose (`parentModelBindQ` & `restLocalQ`), drift-free on static bones.
   *   - `additive: true`: relative to live animated pose (`getParentCurrentModelQuat` & `readNodeQuat(node)`),
   *     preserving `AnimationMixer` keyframes so `M_new = deltaCharQ * M_cur`.
   */
  computeConjugatedLocalQuat(boneName, deltaCharQ, blend = 1.0, options = {}) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const additive = options && options.additive === true;
    const qChar = quatNormalize(deltaCharQ);
    const parentModelQ = additive ? this.getParentCurrentModelQuat(boneName) : rec.parentModelBindQ;
    const invParentModelQ = additive ? quatConjugate(parentModelQ) : rec.invParentModelBindQ;
    const baseLocalQ = additive ? readNodeQuat(rec.node) : rec.restLocalQ;
    const deltaLocal = quatNormalize(
      quatMultiply(
        quatMultiply(invParentModelQ, qChar),
        parentModelQ
      )
    );
    const targetLocal = quatNormalize(quatMultiply(deltaLocal, baseLocalQ));
    if (blend >= 0.9999) return targetLocal;
    if (blend <= 0.0001) return [...baseLocalQ];
    return quatSlerp(baseLocalQ, targetLocal, blend);
  }

  applyCharacterSpaceDelta(boneName, deltaCharQ, blend = 1.0, options = {}) {
    const rec = this.records.get(boneName);
    if (!rec) throw new Error(`Unknown bone: ${boneName}`);
    const q = this.computeConjugatedLocalQuat(boneName, deltaCharQ, blend, options);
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
    let acc = this._isRootBone() ? readNodeQuat(this.root) : quatIdentity();
    for (let i = chain.length - 1; i >= 0; i--) {
      acc = quatNormalize(quatMultiply(acc, readNodeQuat(chain[i])));
    }
    return acc;
  }

  /**
   * Persistently applies an array of conjugated character-space pose overlays (+0 DC).
   */
  applyOverlays(overlays, options = {}) {
    const defaultAdditive = options && options.additive !== undefined ? options.additive === true : true;
    const applied = [];
    const skipped = [];
    if (Array.isArray(overlays)) {
      for (const ov of overlays) {
        if (!ov || !ov.boneName || !ov.deltaCharQ) continue;
        const resolved = this.resolveBoneName(ov.boneName);
        if (!resolved) {
          skipped.push(String(ov.boneName));
          continue;
        }
        const weight = typeof ov.weight === "number" ? ov.weight : 1.0;
        const additive = ov.additive !== undefined ? ov.additive === true : defaultAdditive;
        this.applyCharacterSpaceDelta(resolved, ov.deltaCharQ, weight, { additive });
        applied.push(resolved);
      }
    }
    return { applied, skipped };
  }

  /**
   * Applies conjugated character-space pose overlays inside a `try/finally` scope
   * and restores every touched bone's exact pre-call local quaternion on exit
   * (even if `fn` throws), preventing frame-to-frame drift at +0 DC.
   * Absorbs MOBA-Like R592/R593 GuardRig cast-pose overlay & inverted-arm conjugation.
   */
  withScopedOverlays(overlays, fn, options = {}) {
    if (typeof fn !== "function") {
      throw new Error("withScopedOverlays requires a callback function");
    }
    const defaultAdditive = options && options.additive !== undefined ? options.additive === true : true;
    const saved = [];
    const savedNames = new Set();
    const applied = [];
    const skipped = [];
    try {
      if (Array.isArray(overlays)) {
        for (const ov of overlays) {
          if (!ov || !ov.boneName || !ov.deltaCharQ) continue;
          const resolved = this.resolveBoneName(ov.boneName);
          if (!resolved) {
            skipped.push(String(ov.boneName));
            continue;
          }
          const rec = this.records.get(resolved);
          if (!savedNames.has(resolved)) {
            savedNames.add(resolved);
            saved.push({ node: rec.node, quat: readNodeQuat(rec.node) });
          }
          const weight = typeof ov.weight === "number" ? ov.weight : 1.0;
          const additive = ov.additive !== undefined ? ov.additive === true : defaultAdditive;
          this.applyCharacterSpaceDelta(resolved, ov.deltaCharQ, weight, { additive });
          applied.push(resolved);
        }
      }
      return fn({ applied, skipped });
    } finally {
      for (let i = saved.length - 1; i >= 0; i--) {
        writeNodeQuat(saved[i].node, saved[i].quat);
      }
    }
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

/**
 * Builds +0-DC character-space 3P vertical/horizontal aim overlays using right-hand
 * `(Forward x Up)` pitch axis derivation and Batch 12 verified spine/head distribution
 * (`torso=0.20, chest=0.25, head=0.55` -> preserves 2-handed rifle grip alignment) while
 * preventing Batch 14's `Math.PI` root-flip + naive `rotateX(+pitch)` bow-down inversion.
 */
export function buildThirdPersonAimPitchOverlays(options = {}) {
  if (!options || typeof options !== "object" || Array.isArray(options)) {
    return { ok: false, reason: "invalid_aim_options", overlays: [] };
  }
  const {
    pitchRad = 0,
    yawRad = 0,
    maxPitchRad = 1.15,
    forwardSign = -1,
    torsoWeight = 0.2,
    chestWeight = 0.25,
    headWeight = 0.55,
  } = options;
  if (!Number.isFinite(pitchRad)) {
    return { ok: false, reason: "invalid_aim_pitch", overlays: [] };
  }
  if (!Number.isFinite(yawRad)) {
    return { ok: false, reason: "invalid_aim_yaw", overlays: [] };
  }
  if (!Number.isFinite(maxPitchRad) || maxPitchRad <= 0) {
    return { ok: false, reason: "invalid_max_pitch", overlays: [] };
  }
  if (forwardSign !== -1 && forwardSign !== 1) {
    return { ok: false, reason: "invalid_forward_sign", overlays: [] };
  }
  const clampedPitch = Math.max(-maxPitchRad, Math.min(maxPitchRad, pitchRad));
  // Character Forward = [0, 0, forwardSign], Up = [0, 1, 0] -> Right = Forward x Up = [-forwardSign, 0, 0].
  // Rotating +clampedPitch around Right ALWAYS pitches Forward toward +Y (sky), never into -Y (floor)!
  const pitchAxis = [-forwardSign, 0, 0];
  const yawAxis = [0, 1, 0];
  const mkDelta = (w) =>
    quatNormalize(
      quatMultiply(
        quatFromAxisAngle(yawAxis, yawRad * w),
        quatFromAxisAngle(pitchAxis, clampedPitch * w),
      ),
    );
  const overlays = [];
  if (Math.abs(clampedPitch) > 1e-7 || Math.abs(yawRad) > 1e-7) {
    overlays.push(
      { boneName: "Torso", deltaCharQ: mkDelta(torsoWeight), weight: 1.0 },
      { boneName: "chest", deltaCharQ: mkDelta(chestWeight), weight: 1.0 },
      { boneName: "head", deltaCharQ: mkDelta(headWeight), weight: 1.0 },
    );
  }
  return {
    ok: true,
    clampedPitchRad: Number(clampedPitch.toFixed(6)),
    pitchAxis,
    forwardSign,
    overlays,
  };
}

/**
 * Audits a `BlenderRigPoseDriver` across arbitrary root world yaws (including Batch 14's
 * `Math.PI` 180-deg facing flip and Bridgehead `-2.15 rad`) to verify that positive look-up
 * pitch raises world gaze elevation (+Y) and negative look-down pitch lowers world gaze (-Y),
 * catching Batch 14's 3C pitch-inversion failure (`aim_pitch_vertical_inversion_batch14`).
 */
export function auditThirdPersonAimPitchCoherence(driverOrRoot, maybeThreeOrOpts = {}, maybeOpts = undefined) {
  const options =
    maybeOpts !== undefined
      ? maybeOpts
      : maybeThreeOrOpts && typeof maybeThreeOrOpts === "object" && !maybeThreeOrOpts.Scene
        ? maybeThreeOrOpts
        : {};
  let poseDriver = null;
  if (driverOrRoot && typeof driverOrRoot.resolveBoneName === "function" && driverOrRoot.records) {
    poseDriver = driverOrRoot;
  } else if (driverOrRoot && Array.isArray(driverOrRoot.children)) {
    poseDriver = new BlenderRigPoseDriver(driverOrRoot);
  }
  if (!poseDriver) {
    return { ok: false, discriminated: false, issues: ["missing_pose_driver"], samples: [] };
  }
  const testPitchRad = options.testPitchRad ?? options.pitchRad ?? 0.45;
  const forwardSign = options.forwardSign ?? -1;
  const rootYawRads = options.rootYawRads ?? options.rootYaws ?? [0, Math.PI, -2.15];
  const simulateNaiveBatch14Bug = Boolean(options.simulateNaiveBatch14Bug);
  if (!Number.isFinite(testPitchRad) || testPitchRad <= 0.05) {
    return { ok: false, discriminated: false, issues: ["invalid_test_pitch_rad"], samples: [] };
  }
  if (forwardSign !== -1 && forwardSign !== 1) {
    return { ok: false, discriminated: false, issues: ["invalid_forward_sign"], samples: [] };
  }
  if (!Array.isArray(rootYawRads) || rootYawRads.length === 0 || rootYawRads.some((y) => !Number.isFinite(y))) {
    return { ok: false, discriminated: false, issues: ["invalid_root_yaw_list"], samples: [] };
  }
  const gazeBoneName = poseDriver.resolveBoneName("head") || poseDriver.resolveBoneName("chest");
  if (!gazeBoneName || !poseDriver.records.has(gazeBoneName)) {
    return { ok: false, discriminated: false, issues: ["missing_gaze_bone"], samples: [] };
  }

  const preRootQuat = poseDriver.root && poseDriver.root.quaternion ? readNodeQuat(poseDriver.root) : null;
  const preQuats = new Map();
  for (const [bName, rec] of poseDriver.records.entries()) {
    preQuats.set(bName, readNodeQuat(rec.node));
  }

  const bindModelQ = poseDriver.records.get(gazeBoneName).modelBindQ;
  const charForward = [0, 0, forwardSign];
  const boneLocalForward = quatRotateVec3(quatConjugate(bindModelQ), charForward);

  const effectiveSign = simulateNaiveBatch14Bug ? -forwardSign : forwardSign;
  const upBuild = buildThirdPersonAimPitchOverlays({ pitchRad: testPitchRad, forwardSign: effectiveSign });
  const downBuild = buildThirdPersonAimPitchOverlays({ pitchRad: -testPitchRad, forwardSign: effectiveSign });

  const issues = [];
  const samples = [];
  try {
    for (const yaw of rootYawRads) {
      const rootWorldQ = quatFromAxisAngle([0, 1, 0], yaw);
      if (poseDriver.root && poseDriver.root.quaternion && !poseDriver._isRootBone()) {
        writeNodeQuat(poseDriver.root, rootWorldQ);
      }
      let upWorldY = 0;
      let downWorldY = 0;
      poseDriver.withScopedOverlays(
        upBuild.overlays,
        () => {
          const curModelQ = poseDriver.getCurrentModelQuat(gazeBoneName);
          const modelGaze = quatRotateVec3(curModelQ, boneLocalForward);
          const worldGaze = quatRotateVec3(rootWorldQ, modelGaze);
          upWorldY = worldGaze[1];
        },
        { additive: true },
      );
      poseDriver.withScopedOverlays(
        downBuild.overlays,
        () => {
          const curModelQ = poseDriver.getCurrentModelQuat(gazeBoneName);
          const modelGaze = quatRotateVec3(curModelQ, boneLocalForward);
          const worldGaze = quatRotateVec3(rootWorldQ, modelGaze);
          downWorldY = worldGaze[1];
        },
        { additive: true },
      );
      if (upWorldY <= 0.08 || downWorldY >= -0.08 || upWorldY <= downWorldY) {
        if (!issues.includes("aim_pitch_vertical_inversion_batch14")) {
          issues.push("aim_pitch_vertical_inversion_batch14");
        }
      }
      samples.push({
        rootYawRad: Number(yaw.toFixed(4)),
        lookUpWorldY: Number(upWorldY.toFixed(4)),
        lookDownWorldY: Number(downWorldY.toFixed(4)),
      });
    }
  } finally {
    if (preRootQuat && poseDriver.root && poseDriver.root.quaternion) {
      writeNodeQuat(poseDriver.root, preRootQuat);
    }
  }

  let maxRestoreErr = 0;
  for (const [bName, rec] of poseDriver.records.entries()) {
    const pre = preQuats.get(bName);
    const cur = readNodeQuat(rec.node);
    for (let i = 0; i < 4; i++) {
      const d = Math.abs(pre[i] - cur[i]);
      if (d > maxRestoreErr) maxRestoreErr = d;
    }
  }
  if (maxRestoreErr > 1e-6) {
    issues.push("aim_pitch_overlay_restore_drift");
  }

  let discriminated = false;
  let badControlIssues = [];
  if (!simulateNaiveBatch14Bug) {
    const badCtrl = auditThirdPersonAimPitchCoherence(poseDriver, {
      testPitchRad,
      forwardSign,
      rootYawRads,
      simulateNaiveBatch14Bug: true,
    });
    badControlIssues = badCtrl.issues;
    discriminated = Boolean(
      issues.length === 0 && !badCtrl.ok && badCtrl.issues.includes("aim_pitch_vertical_inversion_batch14"),
    );
  }

  return {
    ok: issues.length === 0,
    discriminated,
    gazeBoneName,
    maxRestoreErr: Number(maxRestoreErr.toExponential(3)),
    issues,
    badControlIssues,
    samples,
  };
}

// ---------------------------------------------------------------------------
// 4. Headless Three.js r186+ GLB Runtime Auditor
// ---------------------------------------------------------------------------

async function loadNodeModules() {
  const [{ default: fs }, { default: path }, { pathToFileURL }] = await Promise.all([
    import("node:fs"),
    import("node:path"),
    import("node:url"),
  ]);
  return { fs, path, pathToFileURL };
}

async function loadThreeRuntime(threeDir, threeModulePath = null) {
  const { fs, path, pathToFileURL } = await loadNodeModules();
  const candidates = [];
  if (threeModulePath) {
    candidates.push(path.resolve(threeModulePath));
  }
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

/**
 * Evaluates world-space Forward Kinematics (FK) turn-in-place weight shift and
 * foot/ankle grounding from sampled `THREE.AnimationMixer` world positions.
 * Catches rigid turntable spin (`fk_turn_no_weight_shift`), simultaneous hip/ankle
 * floor sink (`fk_turn_hip_floor_sink` / `fk_turn_foot_floor_sink`), hip float
 * (`fk_turn_hip_floor_float`), and zero foot-lift separation (`fk_turn_no_foot_step_separation`).
 */
export function evaluateTurnGroundingTrajectory(samples, options = {}) {
  const {
    minHipHorizShiftM = 0.015,
    maxVertDriftM = 0.045,
    maxFootDropM = 0.045,
    minFootSepM = 0.01,
  } = options;

  if (
    !Array.isArray(samples) ||
    samples.length < 2 ||
    !Array.isArray(samples[0]?.hips) ||
    samples[0].hips.length < 3 ||
    samples[0].hips.some((v) => !Number.isFinite(v))
  ) {
    return { ok: false, issues: ["missing_turn_samples"], metrics: null };
  }

  const s0 = samples[0];
  const hx0 = s0.hips[0];
  const hy0 = s0.hips[1];
  const hz0 = s0.hips[2];
  const hasFeet =
    Array.isArray(s0.leftFoot) &&
    s0.leftFoot.length >= 3 &&
    Array.isArray(s0.rightFoot) &&
    s0.rightFoot.length >= 3;
  const lfY0 = hasFeet ? s0.leftFoot[1] : 0;
  const rfY0 = hasFeet ? s0.rightFoot[1] : 0;

  let hipHorizShiftM = 0;
  let hipVertDropM = 0;
  let hipVertRiseM = 0;
  let leftFootDropM = 0;
  let rightFootDropM = 0;
  let footLiftSepM = 0;

  for (let i = 1; i < samples.length; i++) {
    const s = samples[i];
    if (!Array.isArray(s?.hips) || s.hips.length < 3) continue;
    const hShift = Math.hypot(s.hips[0] - hx0, s.hips[2] - hz0);
    if (hShift > hipHorizShiftM) hipHorizShiftM = hShift;
    const hDrop = hy0 - s.hips[1];
    if (hDrop > hipVertDropM) hipVertDropM = hDrop;
    const hRise = s.hips[1] - hy0;
    if (hRise > hipVertRiseM) hipVertRiseM = hRise;

    if (hasFeet && Array.isArray(s.leftFoot) && Array.isArray(s.rightFoot)) {
      const lDrop = lfY0 - s.leftFoot[1];
      const rDrop = rfY0 - s.rightFoot[1];
      if (lDrop > leftFootDropM) leftFootDropM = lDrop;
      if (rDrop > rightFootDropM) rightFootDropM = rDrop;
      const sep = Math.abs((s.leftFoot[1] - lfY0) - (s.rightFoot[1] - rfY0));
      if (sep > footLiftSepM) footLiftSepM = sep;
    }
  }

  const maxObservedFootDropM = hasFeet ? Math.max(leftFootDropM, rightFootDropM) : 0;
  const issues = [];
  if (hipHorizShiftM < minHipHorizShiftM) issues.push("fk_turn_no_weight_shift");
  if (hipVertDropM > maxVertDriftM) issues.push("fk_turn_hip_floor_sink");
  if (hipVertRiseM > maxVertDriftM) issues.push("fk_turn_hip_floor_float");
  if (hasFeet && maxObservedFootDropM > maxFootDropM) issues.push("fk_turn_foot_floor_sink");
  if (hasFeet && footLiftSepM < minFootSepM) issues.push("fk_turn_no_foot_step_separation");

  return {
    ok: issues.length === 0,
    issues,
    metrics: {
      sampleCount: samples.length,
      hasFeet,
      hipHorizShiftM: Number(hipHorizShiftM.toFixed(4)),
      hipVertDropM: Number(hipVertDropM.toFixed(4)),
      hipVertRiseM: Number(hipVertRiseM.toFixed(4)),
      leftFootDropM: Number(leftFootDropM.toFixed(4)),
      rightFootDropM: Number(rightFootDropM.toFixed(4)),
      maxFootDropM: Number(maxObservedFootDropM.toFixed(4)),
      footLiftSepM: Number(footLiftSepM.toFixed(4)),
    },
  };
}

export async function auditGlbWithThree(glbPath, options = {}) {
  const { threeDir = null, threeModulePath = null, samplesPerClip = 8, role = "generic" } = options;
  const { fs, path } = await loadNodeModules();
  installHeadlessDomShims();
  const { THREE, GLTFLoader } = await loadThreeRuntime(threeDir, threeModulePath);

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

    // Real-GLB integration audit for Torso alias + withScopedOverlays (normal + throw exact restore)
    const resolvedTorso = driver.resolveBoneName("Torso");
    const castSample = buildUpperBodyCastPoseOverlays({ slot: "R", phase: "commit", progress: 1.0 });
    const scopedOverlays = resolvedTorso
      ? [{ boneName: "Torso", deltaCharQ: quatFromAxisAngle([0, 1, 0], 0.18), weight: 1.0 }, ...castSample.overlays]
      : castSample.overlays;
    const preQuats = new Map();
    for (const [bName, rec] of driver.records.entries()) {
      preQuats.set(bName, readNodeQuat(rec.node));
    }
    let scopedApplied = [];
    let scopedSkipped = [];
    driver.withScopedOverlays(scopedOverlays, ({ applied, skipped }) => {
      scopedApplied = applied;
      scopedSkipped = skipped;
    });
    let exceptionRestoreOk = false;
    try {
      driver.withScopedOverlays(scopedOverlays, () => {
        throw new Error("audit_scoped_overlay_throw");
      });
    } catch (err) {
      exceptionRestoreOk = Boolean(err && err.message === "audit_scoped_overlay_throw");
    }
    let maxScopedRestoreErr = 0;
    for (const [bName, rec] of driver.records.entries()) {
      const pre = preQuats.get(bName);
      const cur = readNodeQuat(rec.node);
      for (let i = 0; i < 4; i++) {
        const diff = Math.abs(pre[i] - cur[i]);
        if (diff > maxScopedRestoreErr) maxScopedRestoreErr = diff;
      }
    }
    if (!exceptionRestoreOk || maxScopedRestoreErr > 1e-6) {
      issues.push(
        `withScopedOverlays restore failed (exceptionRestoreOk=${exceptionRestoreOk}, maxRestoreErr=${maxScopedRestoreErr.toExponential(2)})`
      );
    }

    // Real-GLB integration audit for archetype-distinct hit-flinch recoil (MOBA-Like R603)
    const braceFlinch = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.9, archetype: "shield_brace" });
    const staggerFlinch = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.9, archetype: "stagger" });
    let braceSnapshot = null;
    let staggerSnapshot = null;
    let flinchAppliedCount = 0;
    driver.withScopedOverlays(braceFlinch.overlays, ({ applied, skipped }) => {
      if (skipped.length === 0) flinchAppliedCount = applied.length;
      const chestName = driver.resolveBoneName("chest");
      if (chestName && driver.records.has(chestName)) {
        braceSnapshot = readNodeQuat(driver.records.get(chestName).node);
      }
    });
    driver.withScopedOverlays(staggerFlinch.overlays, () => {
      const chestName = driver.resolveBoneName("chest");
      if (chestName && driver.records.has(chestName)) {
        staggerSnapshot = readNodeQuat(driver.records.get(chestName).node);
      }
    });
    let flinchArchetypeDiff = 0;
    if (braceSnapshot && staggerSnapshot) {
      for (let i = 0; i < 4; i++) {
        const d = Math.abs(braceSnapshot[i] - staggerSnapshot[i]);
        if (d > flinchArchetypeDiff) flinchArchetypeDiff = d;
      }
    }
    let maxFlinchRestoreErr = 0;
    for (const [bName, rec] of driver.records.entries()) {
      const pre = preQuats.get(bName);
      const cur = readNodeQuat(rec.node);
      for (let i = 0; i < 4; i++) {
        const diff = Math.abs(pre[i] - cur[i]);
        if (diff > maxFlinchRestoreErr) maxFlinchRestoreErr = diff;
      }
    }
    if (flinchAppliedCount < 5 || flinchArchetypeDiff <= 0.02 || maxFlinchRestoreErr > 1e-6) {
      issues.push(
        `hitFlinchAudit failed (applied=${flinchAppliedCount}, diff=${flinchArchetypeDiff.toFixed(4)}, maxRestoreErr=${maxFlinchRestoreErr.toExponential(2)})`
      );
    }

    // Real-GLB integration audit for 4-archetype persistent upper-body combat stances (MOBA-Like R611)
    const stanceNames = Object.keys(ARCHETYPE_COMBAT_STANCES);
    let stanceMinApplied = Infinity;
    const stanceChestSnaps = Object.create(null);
    for (const arch of stanceNames) {
      const st = buildArchetypeCombatStanceOverlays({ archetype: arch, blend: 1.0 });
      driver.withScopedOverlays(st.overlays, ({ applied, skipped }) => {
        const okCount = skipped.length === 0 ? applied.length : 0;
        if (okCount < stanceMinApplied) stanceMinApplied = okCount;
        const chestName = driver.resolveBoneName("chest");
        if (chestName && driver.records.has(chestName)) {
          stanceChestSnaps[arch] = readNodeQuat(driver.records.get(chestName).node);
        }
      });
    }
    if (!Number.isFinite(stanceMinApplied)) stanceMinApplied = 0;
    let stanceGuardVsCasterDiff = 0;
    if (stanceChestSnaps.shield_guardian && stanceChestSnaps.hover_caster) {
      for (let i = 0; i < 4; i++) {
        const d = Math.abs(stanceChestSnaps.shield_guardian[i] - stanceChestSnaps.hover_caster[i]);
        if (d > stanceGuardVsCasterDiff) stanceGuardVsCasterDiff = d;
      }
    }
    let maxStanceRestoreErr = 0;
    for (const [bName, rec] of driver.records.entries()) {
      const pre = preQuats.get(bName);
      const cur = readNodeQuat(rec.node);
      for (let i = 0; i < 4; i++) {
        const diff = Math.abs(pre[i] - cur[i]);
        if (diff > maxStanceRestoreErr) maxStanceRestoreErr = diff;
      }
    }
    if (stanceMinApplied < 5 || stanceGuardVsCasterDiff <= 0.02 || maxStanceRestoreErr > 1e-6) {
      issues.push(
        `archetypeStanceAudit failed (minApplied=${stanceMinApplied}, diff=${stanceGuardVsCasterDiff.toFixed(4)}, maxRestoreErr=${maxStanceRestoreErr.toExponential(2)})`
      );
    }

    // Real-GLB integration audit for Batch 14 3P aim-pitch coherence across root yaws [0, Math.PI, -2.15]
    const aimPitchAudit = auditThirdPersonAimPitchCoherence(driver, { forwardSign: -1 });
    if (!aimPitchAudit.ok) {
      issues.push(`aimPitchCoherenceAudit failed (${aimPitchAudit.issues.join(",")})`);
    }

    // Evaluate multi-clip animated conservative bounding sphere + real FK turn grounding audit
    let maxRadius = 0;
    const center = new THREE.Vector3();
    box.getCenter(center);
    const clips = gltf.animations || [];
    const turnGroundingAudit = [];
    const hipsBoneName = driver.resolveBoneName("hips");
    const leftFootBoneName = driver.resolveBoneName("leftFoot");
    const rightFootBoneName = driver.resolveBoneName("rightFoot");
    const hipsNode = hipsBoneName ? driver.records.get(hipsBoneName)?.node : null;
    const leftFootNode = leftFootBoneName ? driver.records.get(leftFootBoneName)?.node : null;
    const rightFootNode = rightFootBoneName ? driver.records.get(rightFootBoneName)?.node : null;

    if (clips.length > 0) {
      const mixer = new THREE.AnimationMixer(gltf.scene);
      const bonePos = new THREE.Vector3();
      const fkPos = new THREE.Vector3();
      for (const clip of clips) {
        const action = mixer.clipAction(clip);
        action.reset().play();
        const dur = Math.max(clip.duration, 1e-3);
        const isTurnClip = /turn/i.test(clip.name || "");
        const stepCount = isTurnClip ? Math.max(samplesPerClip, 12) : samplesPerClip;
        const fkSamples = [];
        for (let s = 0; s <= stepCount; s++) {
          const t = (dur * s) / stepCount;
          mixer.setTime(t);
          gltf.scene.updateMatrixWorld(true);
          for (const rec of driver.records.values()) {
            rec.node.getWorldPosition(bonePos);
            const d = bonePos.distanceTo(center);
            if (d > maxRadius) maxRadius = d;
          }
          if (isTurnClip && hipsNode) {
            hipsNode.getWorldPosition(fkPos);
            const sample = { t: Number(t.toFixed(4)), hips: [fkPos.x, fkPos.y, fkPos.z] };
            if (leftFootNode) {
              leftFootNode.getWorldPosition(fkPos);
              sample.leftFoot = [fkPos.x, fkPos.y, fkPos.z];
            }
            if (rightFootNode) {
              rightFootNode.getWorldPosition(fkPos);
              sample.rightFoot = [fkPos.x, fkPos.y, fkPos.z];
            }
            fkSamples.push(sample);
          }
        }
        if (isTurnClip && fkSamples.length >= 2) {
          const fkEval = evaluateTurnGroundingTrajectory(fkSamples);
          turnGroundingAudit.push({
            clipName: clip.name,
            hipsBone: hipsBoneName,
            leftFootBone: leftFootBoneName,
            rightFootBone: rightFootBoneName,
            ok: fkEval.ok,
            issues: fkEval.issues,
            metrics: fkEval.metrics,
          });
          if (!fkEval.ok) {
            for (const code of fkEval.issues) {
              issues.push(`Turn clip "${clip.name}" FK grounding failed: ${code}`);
            }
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
      scopedOverlayAudit: {
        resolvedTorso,
        appliedCount: scopedApplied.length,
        appliedBones: scopedApplied,
        skippedCount: scopedSkipped.length,
        maxRestoreErr: Number(maxScopedRestoreErr.toExponential(2)),
        exceptionRestoreOk,
      },
      hitFlinchAudit: {
        appliedCount: flinchAppliedCount,
        archetypeDiff: Number(flinchArchetypeDiff.toFixed(4)),
        maxRestoreErr: Number(maxFlinchRestoreErr.toExponential(2)),
        ok: flinchAppliedCount >= 5 && flinchArchetypeDiff > 0.02 && maxFlinchRestoreErr <= 1e-6,
      },
      archetypeStanceAudit: {
        archetypesTested: stanceNames.length,
        minAppliedCount: stanceMinApplied,
        guardVsCasterDiff: Number(stanceGuardVsCasterDiff.toFixed(4)),
        maxRestoreErr: Number(maxStanceRestoreErr.toExponential(2)),
        ok: stanceMinApplied >= 5 && stanceGuardVsCasterDiff > 0.02 && maxStanceRestoreErr <= 1e-6,
      },
      aimPitchCoherenceAudit: aimPitchAudit,
      turnGroundingAudit,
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
    turnGroundingAudit: rigAudit?.turnGroundingAudit ?? [],
    aimPitchCoherenceAudit: rigAudit?.aimPitchCoherenceAudit ?? null,
    issues,
  };
}

// ---------------------------------------------------------------------------
// 4B. Consumer Drop-In Character Mount Adapter (Grounding + COLOR_0 AO + Mixer)
// ---------------------------------------------------------------------------

/**
 * Consumer-ready drop-in adapter for mounting a Blender 4.5 rigged character GLB
 * in any Three.js scene (courtyard, bridgehead, or custom game entry):
 *   1) Optional uniform scale to `targetHeightM` (for cross-scene scale parity);
 *   2) Exact AABB grounding (`root.position.y -= box.min.y`);
 *   3) Enables `castShadow`/`receiveShadow`, disables SkinnedMesh frustum culling,
 *      and activates `mat.vertexColors = true` whenever `COLOR_0` exists;
 *   4) Creates `THREE.AnimationMixer` preferring `Turn_WeightShift` clip + `BlenderRigPoseDriver`.
 */
export function mountBlenderRiggedCharacter(gltf, THREE, options = {}) {
  if (!gltf || !gltf.scene) {
    throw new Error("mountBlenderRiggedCharacter: missing gltf.scene");
  }
  if (!THREE || typeof THREE.Box3 !== "function") {
    throw new Error("mountBlenderRiggedCharacter: missing THREE runtime");
  }
  const {
    targetHeightM = null,
    preferredClipRegex = /Turn_WeightShift/i,
    autoPlay = true,
    enableShadows = true,
    enableVertexColors = true,
    attachPoseDriver = true,
    isolateMaterials = false,
    materialTintHex = null,
    materialTintBlend = 0,
  } = options;

  const root = gltf.scene;
  if (typeof root.updateMatrixWorld === "function") root.updateMatrixWorld(true);
  let box = new THREE.Box3().setFromObject(root);
  const rawHeight = box.max.y - box.min.y;
  let scaleFactor = 1.0;
  if (typeof targetHeightM === "number" && targetHeightM > 0 && rawHeight > 1e-4) {
    scaleFactor = targetHeightM / rawHeight;
    if (root.scale && typeof root.scale.multiplyScalar === "function") {
      root.scale.multiplyScalar(scaleFactor);
    }
    if (typeof root.updateMatrixWorld === "function") root.updateMatrixWorld(true);
    box = new THREE.Box3().setFromObject(root);
  }

  const yOffset = Number.isFinite(box.min.y) ? -box.min.y : 0;
  if (root.position && typeof root.position.y === "number") {
    root.position.y += yOffset;
  }
  if (typeof root.updateMatrixWorld === "function") root.updateMatrixWorld(true);
  box = new THREE.Box3().setFromObject(root);

  let meshCount = 0;
  let skinnedMeshCount = 0;
  let vertexColorMeshes = 0;
  let isolatedMaterialCount = 0;
  const clonedMaterials = isolateMaterials ? new Map() : null;
  const tintHex = Number.isInteger(materialTintHex) ? materialTintHex & 0xffffff : null;
  const tintBlend = Number.isFinite(materialTintBlend) ? Math.max(0, Math.min(1, materialTintBlend)) : 0;
  const cloneMaterialOnce = (m) => {
    if (!m || !clonedMaterials || typeof m.clone !== "function") return m;
    if (clonedMaterials.has(m)) return clonedMaterials.get(m);
    const copy = m.clone();
    // MOBA-Like R641 fix: Three.js Material.clone() silently drops own onBeforeCompile & customProgramCacheKey.
    if (
      typeof m.onBeforeCompile === "function" &&
      (Object.prototype.hasOwnProperty.call(m, "onBeforeCompile") ||
        m.onBeforeCompile !== copy.onBeforeCompile)
    ) {
      copy.onBeforeCompile = m.onBeforeCompile;
    }
    if (
      typeof m.customProgramCacheKey === "function" &&
      (Object.prototype.hasOwnProperty.call(m, "customProgramCacheKey") ||
        m.customProgramCacheKey !== copy.customProgramCacheKey)
    ) {
      copy.customProgramCacheKey = m.customProgramCacheKey;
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
    clonedMaterials.set(m, copy);
    isolatedMaterialCount += 1;
    return copy;
  };
  if (typeof root.traverse === "function") {
    root.traverse((o) => {
      if (!o || !o.isMesh) return;
      meshCount += 1;
      if (clonedMaterials && o.material) {
        o.material = Array.isArray(o.material) ? o.material.map(cloneMaterialOnce) : cloneMaterialOnce(o.material);
      }
      if (enableShadows) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
      if (o.isSkinnedMesh) {
        skinnedMeshCount += 1;
        o.frustumCulled = false;
      }
      if (enableVertexColors && o.geometry?.attributes?.color) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (m) {
            m.vertexColors = true;
            m.needsUpdate = true;
          }
        }
        vertexColorMeshes += 1;
      }
    });
  }

  const extractClipAnimatedBones = (clip) => {
    const out = new Set();
    if (!clip || !Array.isArray(clip.tracks)) return out;
    for (const tr of clip.tracks) {
      const name = typeof tr?.name === "string" ? tr.name : "";
      if (!name.endsWith(".quaternion")) continue;
      const boneToken = name.slice(0, -".quaternion".length);
      if (!boneToken) continue;
      out.add(boneToken);
      const bonesMatch = boneToken.match(/\.?bones\[([^\]]+)\]$/);
      if (bonesMatch && bonesMatch[1]) {
        out.add(bonesMatch[1]);
      } else {
        const slashIdx = boneToken.lastIndexOf("/");
        const tail = slashIdx >= 0 ? boneToken.slice(slashIdx + 1) : boneToken;
        if (tail) out.add(tail);
        const dotIdx = tail.lastIndexOf(".");
        if (dotIdx >= 0 && dotIdx < tail.length - 1) {
          out.add(tail.slice(dotIdx + 1));
        }
      }
    }
    return out;
  };

  const clips = Array.isArray(gltf.animations) ? gltf.animations : [];
  let mixer = null;
  let activeAction = null;
  let activeClipName = null;
  let activeClipDuration = null;
  let activeAnimatedBones = new Set();
  let isPlaying = false;
  let disposed = false;
  const actions = new Map();
  if (clips.length > 0 && typeof THREE.AnimationMixer === "function") {
    mixer = new THREE.AnimationMixer(root);
    for (const c of clips) {
      if (c && c.name) {
        actions.set(c.name, mixer.clipAction(c));
      }
    }
    const preferred =
      (preferredClipRegex ? clips.find((c) => preferredClipRegex.test(c.name || "")) : null) ||
      clips[0];
    activeClipName = preferred?.name || null;
    activeClipDuration = typeof preferred?.duration === "number" ? preferred.duration : null;
    activeAnimatedBones = extractClipAnimatedBones(preferred);
    activeAction = (activeClipName && actions.get(activeClipName)) || mixer.clipAction(preferred);
    if (autoPlay && activeAction && typeof activeAction.play === "function") {
      activeAction.play();
      isPlaying = true;
    }
  }

  const poseDriver = attachPoseDriver ? new BlenderRigPoseDriver(root) : null;

  function isActionActivelyDriving() {
    if (disposed || !mixer || !activeAction) return false;
    if (typeof activeAction.isRunning === "function") {
      return Boolean(activeAction.isRunning());
    }
    return isPlaying && activeAction.paused !== true && activeAction.enabled !== false;
  }

  function playClip(nameOrRegex, { fadeDurationSec = 0.15, reset = true } = {}) {
    if (disposed) {
      return { ok: false, reason: "disposed", clipName: null };
    }
    if (!mixer || clips.length === 0) {
      return { ok: false, reason: "no_mixer_or_clips", clipName: activeClipName };
    }
    const target =
      typeof nameOrRegex === "string"
        ? clips.find((c) => c && c.name === nameOrRegex)
        : nameOrRegex instanceof RegExp
          ? clips.find((c) => c && nameOrRegex.test(c.name || ""))
          : null;
    if (!target) {
      return { ok: false, reason: "clip_not_found", clipName: activeClipName };
    }
    const nextAction = actions.get(target.name) || mixer.clipAction(target);
    if (!nextAction) {
      return { ok: false, reason: "action_unavailable", clipName: activeClipName };
    }
    if (nextAction === activeAction) {
      if (reset && typeof nextAction.reset === "function") nextAction.reset();
      if (typeof nextAction.play === "function") nextAction.play();
      activeAnimatedBones = extractClipAnimatedBones(target);
      isPlaying = true;
      return { ok: true, clipName: activeClipName, clipDuration: activeClipDuration, faded: false };
    }
    if (reset && typeof nextAction.reset === "function") nextAction.reset();
    if (typeof nextAction.play === "function") nextAction.play();
    let faded = false;
    if (activeAction && fadeDurationSec > 0 && typeof activeAction.crossFadeTo === "function") {
      activeAction.crossFadeTo(nextAction, fadeDurationSec, false);
      faded = true;
    } else if (activeAction && typeof activeAction.stop === "function") {
      activeAction.stop();
    }
    activeAction = nextAction;
    activeClipName = target.name;
    activeClipDuration = typeof target.duration === "number" ? target.duration : null;
    activeAnimatedBones = extractClipAnimatedBones(target);
    isPlaying = true;
    return { ok: true, clipName: activeClipName, clipDuration: activeClipDuration, faded };
  }

  function stop() {
    if (disposed) {
      return { ok: false, reason: "disposed", clipName: null };
    }
    if (activeAction && typeof activeAction.stop === "function") {
      activeAction.stop();
    } else if (mixer && typeof mixer.stopAllAction === "function") {
      mixer.stopAllAction();
    }
    isPlaying = false;
    return { ok: true, clipName: activeClipName };
  }

  function dispose({ disposeGpuResources = false } = {}) {
    if (disposed) {
      return { ok: true, alreadyDisposed: true, disposeGpuResources: Boolean(disposeGpuResources) };
    }
    disposed = true;
    isPlaying = false;
    if (mixer) {
      if (typeof mixer.stopAllAction === "function") mixer.stopAllAction();
      if (typeof mixer.uncacheRoot === "function") mixer.uncacheRoot(root);
    }
    if (disposeGpuResources && typeof root.traverse === "function") {
      root.traverse((o) => {
        if (!o || !o.isMesh) return;
        if (o.geometry && typeof o.geometry.dispose === "function") {
          o.geometry.dispose();
        }
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (m && typeof m.dispose === "function") {
            m.dispose();
          }
        }
      });
    }
    return { ok: true, alreadyDisposed: false, disposeGpuResources: Boolean(disposeGpuResources) };
  }

  function update(dtSec, { overlays = null } = {}) {
    if (disposed) {
      return { clipName: null, overlaysApplied: 0, skippedOverlays: [], disposed: true };
    }
    if (mixer && typeof mixer.update === "function" && Number.isFinite(dtSec) && dtSec >= 0) {
      mixer.update(dtSec);
    }
    const mixerDriving = isActionActivelyDriving();
    let overlaysApplied = 0;
    const skippedOverlays = [];
    if (poseDriver && Array.isArray(overlays)) {
      for (const ov of overlays) {
        if (!ov || !ov.boneName || !ov.deltaCharQ) continue;
        const resolved = poseDriver.resolveBoneName(ov.boneName);
        if (!resolved) {
          skippedOverlays.push(String(ov.boneName));
          continue;
        }
        const useAdditive =
          typeof ov.additive === "boolean"
            ? ov.additive
            : Boolean(mixerDriving && activeAnimatedBones.has(resolved));
        if (poseDriver.applyCharacterSpaceDelta(resolved, ov.deltaCharQ, ov.weight ?? 1.0, { additive: useAdditive })) {
          overlaysApplied += 1;
        }
      }
    }
    return { clipName: activeClipName, overlaysApplied, skippedOverlays };
  }

  return {
    root,
    mixer,
    actions,
    get action() {
      return activeAction;
    },
    get clipName() {
      return activeClipName;
    },
    get clipDuration() {
      return activeClipDuration;
    },
    get isDisposed() {
      return disposed;
    },
    clipNames: clips.map((c) => c.name),
    poseDriver,
    resolveBoneName: (query) => (poseDriver ? poseDriver.resolveBoneName(query) : null),
    withScopedOverlays: (overlays, fn, options) =>
      poseDriver ? poseDriver.withScopedOverlays(overlays, fn, options) : fn({ applied: [], skipped: [] }),
    playClip,
    stop,
    dispose,
    update,
    scaleFactor: Number(scaleFactor.toFixed(4)),
    yOffset: Number(yOffset.toFixed(4)),
    meshCount,
    skinnedMeshCount,
    vertexColorMeshes,
    isolatedMaterialCount,
    aabb: {
      min: [Number(box.min.x.toFixed(4)), Number(box.min.y.toFixed(4)), Number(box.min.z.toFixed(4))],
      max: [Number(box.max.x.toFixed(4)), Number(box.max.y.toFixed(4)), Number(box.max.z.toFixed(4))],
    },
  };
}

export const CAST_SLOT_WEIGHTS = Object.freeze({
  R: 1.35,
  E: 1.18,
  Q: 1.0,
  W: 1.0,
  basicAttack: 0.58,
});

const CAST_PHASE_PROFILE = Object.freeze({
  anticipation: Object.freeze({ torsoYaw: -0.34, torsoPitch: -0.14, headCounterYaw: 0.24, mainArmPitch: -0.62, mainForearmPitch: -0.48, offArmPitch: 0.22 }),
  commit: Object.freeze({ torsoYaw: 0.42, torsoPitch: 0.22, headCounterYaw: -0.26, mainArmPitch: 0.85, mainForearmPitch: 0.36, offArmPitch: -0.34 }),
  followThrough: Object.freeze({ torsoYaw: 0.18, torsoPitch: 0.09, headCounterYaw: -0.1, mainArmPitch: 0.32, mainForearmPitch: 0.14, offArmPitch: -0.14 }),
  idle: null,
});

/**
 * Builds 0-DC multi-joint upper-body additive pose overlays (`chest`, `head`,
 * `rightUpperArm`/`leftUpperArm`, `rightForearm`/`leftForearm`) scaled by MOBA/action
 * cast slot hierarchy (`R=1.35 > E=1.18 > Q/W=1.0 > basicAttack=0.58`), ready to pass
 * directly into `mounted.update(dt, { overlays })` without touching lower-body gait.
 */
export function buildUpperBodyCastPoseOverlays({
  slot = "Q",
  phase = "commit",
  progress = 1.0,
  handedness = "right",
  intensity = 1.0,
} = {}) {
  const slotKey = String(slot || "").trim();
  const normalizedSlot = slotKey === "basicAttack" || slotKey.toLowerCase() === "basicattack"
    ? "basicAttack"
    : slotKey.toUpperCase();
  const slotWeight = CAST_SLOT_WEIGHTS[normalizedSlot];
  if (typeof slotWeight !== "number") {
    return { ok: false, reason: "invalid_slot", slot: slotKey, slotWeight: 0, phase: String(phase || ""), overlays: [] };
  }
  const phaseKey = String(phase || "").trim();
  if (!Object.prototype.hasOwnProperty.call(CAST_PHASE_PROFILE, phaseKey)) {
    return { ok: false, reason: "invalid_phase", slot: normalizedSlot, slotWeight, phase: phaseKey, overlays: [] };
  }
  const profile = CAST_PHASE_PROFILE[phaseKey];
  const clampedProgress = Math.max(0, Math.min(1, Number.isFinite(progress) ? Number(progress) : 0));
  const clampedIntensity = Math.max(0, Math.min(2, Number.isFinite(intensity) ? Number(intensity) : 0));
  if (!profile || clampedProgress <= 1e-4 || clampedIntensity <= 1e-4) {
    return { ok: true, slot: normalizedSlot, slotWeight, phase: phaseKey, overlays: [] };
  }
  const dir = String(handedness).toLowerCase() === "left" ? -1 : 1;
  const scale = slotWeight * clampedProgress * clampedIntensity;
  const mainUpper = dir > 0 ? "rightUpperArm" : "leftUpperArm";
  const mainFore = dir > 0 ? "rightForearm" : "leftForearm";
  const offUpper = dir > 0 ? "leftUpperArm" : "rightUpperArm";
  const torsoQ = quatNormalize(
    quatMultiply(
      quatFromAxisAngle([0, 1, 0], dir * profile.torsoYaw * scale),
      quatFromAxisAngle([1, 0, 0], profile.torsoPitch * scale),
    ),
  );
  const headQ = quatFromAxisAngle([0, 1, 0], dir * profile.headCounterYaw * scale);
  const mainArmQ = quatFromAxisAngle([1, 0, 0], profile.mainArmPitch * scale);
  const mainForeQ = quatFromAxisAngle([1, 0, 0], profile.mainForearmPitch * scale);
  const offArmQ = quatFromAxisAngle([1, 0, 0], profile.offArmPitch * scale);
  return {
    ok: true,
    slot: normalizedSlot,
    slotWeight,
    phase: phaseKey,
    overlays: [
      { boneName: "chest", deltaCharQ: torsoQ, weight: 1.0 },
      { boneName: "head", deltaCharQ: headQ, weight: 1.0 },
      { boneName: mainUpper, deltaCharQ: mainArmQ, weight: 1.0 },
      { boneName: mainFore, deltaCharQ: mainForeQ, weight: 1.0 },
      { boneName: offUpper, deltaCharQ: offArmQ, weight: 1.0 },
    ],
  };
}

export const HIT_FLINCH_ARCHETYPES = Object.freeze({
  shield_brace: Object.freeze({
    torsoYaw: -0.24,
    torsoPitch: 0.14,
    headPitch: 0.18,
    leftUpperArmPitch: -0.52,
    leftUpperArmYaw: 0.42,
    leftForearmPitch: -0.45,
    rightUpperArmPitch: 0.22,
  }),
  stagger: Object.freeze({
    torsoYaw: 0.28,
    torsoPitch: -0.34,
    headPitch: -0.32,
    leftUpperArmPitch: -0.26,
    leftUpperArmYaw: -0.35,
    leftForearmPitch: -0.15,
    rightUpperArmPitch: -0.32,
  }),
});

/**
 * Builds 0-DC archetype-distinct upper-body hit-flinch recoil overlays (`shield_brace` vs `stagger`),
 * absorbed from MOBA-Like R603, designed for frame-scoped `withScopedOverlays(...)` with exact
 * `try/finally` restoration and zero simulation-hash impact.
 */
export function buildUpperBodyHitFlinchOverlays({
  hitImpulse = 0,
  archetype = "stagger",
  intensity = 1.0,
} = {}) {
  const archKey = String(archetype || "").trim();
  const profile = HIT_FLINCH_ARCHETYPES[archKey];
  if (!profile) {
    return { ok: false, reason: "invalid_archetype", archetype: archKey, hitImpulse: 0, overlays: [] };
  }
  const rawImpulse = Number(hitImpulse ?? 0);
  if (!Number.isFinite(rawImpulse) || rawImpulse < 0) {
    return { ok: false, reason: "invalid_hit_impulse", archetype: archKey, hitImpulse: rawImpulse, overlays: [] };
  }
  const clampedImpulse = Math.min(1, rawImpulse);
  const clampedIntensity = Math.max(0, Math.min(2, Number.isFinite(intensity) ? Number(intensity) : 1.0));
  const scale = clampedImpulse * clampedIntensity;
  if (scale <= 1e-4) {
    return { ok: true, archetype: archKey, hitImpulse: clampedImpulse, overlays: [] };
  }
  const chestQ = quatNormalize(
    quatMultiply(
      quatFromAxisAngle([0, 1, 0], profile.torsoYaw * scale),
      quatFromAxisAngle([1, 0, 0], profile.torsoPitch * scale),
    ),
  );
  const headQ = quatFromAxisAngle([1, 0, 0], profile.headPitch * scale);
  const leftUpperQ = quatNormalize(
    quatMultiply(
      quatFromAxisAngle([0, 1, 0], profile.leftUpperArmYaw * scale),
      quatFromAxisAngle([1, 0, 0], profile.leftUpperArmPitch * scale),
    ),
  );
  const leftForeQ = quatFromAxisAngle([1, 0, 0], profile.leftForearmPitch * scale);
  const rightUpperQ = quatFromAxisAngle([1, 0, 0], profile.rightUpperArmPitch * scale);
  return {
    ok: true,
    archetype: archKey,
    hitImpulse: clampedImpulse,
    overlays: [
      { boneName: "chest", deltaCharQ: chestQ, weight: 1.0 },
      { boneName: "head", deltaCharQ: headQ, weight: 1.0 },
      { boneName: "leftUpperArm", deltaCharQ: leftUpperQ, weight: 1.0 },
      { boneName: "leftForearm", deltaCharQ: leftForeQ, weight: 1.0 },
      { boneName: "rightUpperArm", deltaCharQ: rightUpperQ, weight: 1.0 },
    ],
  };
}

export const ARCHETYPE_COMBAT_STANCES = Object.freeze({
  shield_guardian: Object.freeze({
    torsoYaw: 0.16,
    torsoPitch: 0.08,
    headPitch: -0.05,
    leftUpperArmYaw: -0.28,
    leftUpperArmPitch: -0.22,
    leftForearmPitch: -0.34,
    rightUpperArmPitch: 0.18,
  }),
  hover_caster: Object.freeze({
    torsoYaw: 0.0,
    torsoPitch: -0.1,
    headPitch: 0.06,
    leftUpperArmYaw: 0.22,
    leftUpperArmPitch: -0.18,
    leftForearmPitch: -0.14,
    rightUpperArmPitch: -0.18,
  }),
  spear_vanguard: Object.freeze({
    torsoYaw: -0.14,
    torsoPitch: 0.06,
    headPitch: -0.04,
    leftUpperArmYaw: -0.1,
    leftUpperArmPitch: 0.12,
    leftForearmPitch: -0.24,
    rightUpperArmPitch: -0.42,
  }),
  crouch_stalker: Object.freeze({
    torsoYaw: 0.12,
    torsoPitch: 0.26,
    headPitch: -0.2,
    leftUpperArmYaw: -0.16,
    leftUpperArmPitch: 0.22,
    leftForearmPitch: -0.4,
    rightUpperArmPitch: 0.24,
  }),
});

/**
 * Builds +0 DC persistent 5-bone upper-body combat stance overlays differentiated by
 * hero archetype (MOBA-Like R611 computeClarityArchetypeStance pattern). Smoothly
 * attenuates under `activeCastWeight` so persistent stances never fight active casts.
 */
export function buildArchetypeCombatStanceOverlays({
  archetype = "shield_guardian",
  blend = 0,
  activeCastWeight = 0,
  includeLowerBody = false,
} = {}) {
  const archKey = String(archetype || "").trim();
  const profile = ARCHETYPE_COMBAT_STANCES[archKey];
  if (!profile) {
    return { ok: false, reason: "invalid_archetype", archetype: archKey, effectiveBlend: 0, overlays: [] };
  }
  const rawBlend = Number(blend ?? 0);
  const rawCast = Number(activeCastWeight ?? 0);
  if (!Number.isFinite(rawBlend) || rawBlend < 0 || !Number.isFinite(rawCast) || rawCast < 0) {
    return { ok: false, reason: "invalid_blend_weight", archetype: archKey, effectiveBlend: 0, overlays: [] };
  }
  const clampedBlend = Math.min(1, rawBlend);
  const clampedCast = Math.min(1, rawCast);
  const effectiveBlend = Number((clampedBlend * (1 - 0.85 * clampedCast)).toFixed(6));
  if (effectiveBlend <= 1e-4) {
    return { ok: true, archetype: archKey, effectiveBlend: 0, overlays: [] };
  }
  const chestQ = quatNormalize(
    quatMultiply(
      quatFromAxisAngle([0, 1, 0], profile.torsoYaw * effectiveBlend),
      quatFromAxisAngle([1, 0, 0], profile.torsoPitch * effectiveBlend),
    ),
  );
  const headQ = quatFromAxisAngle([1, 0, 0], profile.headPitch * effectiveBlend);
  const leftUpperQ = quatNormalize(
    quatMultiply(
      quatFromAxisAngle([0, 1, 0], profile.leftUpperArmYaw * effectiveBlend),
      quatFromAxisAngle([1, 0, 0], profile.leftUpperArmPitch * effectiveBlend),
    ),
  );
  const leftForeQ = quatFromAxisAngle([1, 0, 0], profile.leftForearmPitch * effectiveBlend);
  const rightUpperQ = quatFromAxisAngle([1, 0, 0], profile.rightUpperArmPitch * effectiveBlend);
  const overlays = [
    { boneName: "chest", deltaCharQ: chestQ, weight: 1.0 },
    { boneName: "head", deltaCharQ: headQ, weight: 1.0 },
    { boneName: "leftUpperArm", deltaCharQ: leftUpperQ, weight: 1.0 },
    { boneName: "leftForearm", deltaCharQ: leftForeQ, weight: 1.0 },
    { boneName: "rightUpperArm", deltaCharQ: rightUpperQ, weight: 1.0 },
  ];
  if (includeLowerBody) {
    // Optional +0 DC lower-body CoG/lunge conjugation (absorbs MOBA-Like R627 12-bone full-body articulation)
    const lowerScale = archKey === "crouch_stalker" ? 1.35 : archKey === "spear_vanguard" ? 1.15 : archKey === "arcane_caster" ? 0.45 : 0.85;
    const pelvisPitch = 0.08 * lowerScale * effectiveBlend;
    const leadThighPitch = -0.22 * lowerScale * effectiveBlend;
    const trailThighPitch = 0.14 * lowerScale * effectiveBlend;
    const leadShinPitch = 0.28 * lowerScale * effectiveBlend;
    const trailShinPitch = 0.12 * lowerScale * effectiveBlend;
    overlays.push(
      { boneName: "pelvis", deltaCharQ: quatFromAxisAngle([1, 0, 0], pelvisPitch), weight: 1.0 },
      { boneName: "leftThigh", deltaCharQ: quatFromAxisAngle([1, 0, 0], leadThighPitch), weight: 1.0 },
      { boneName: "rightThigh", deltaCharQ: quatFromAxisAngle([1, 0, 0], trailThighPitch), weight: 1.0 },
      { boneName: "leftShin", deltaCharQ: quatFromAxisAngle([1, 0, 0], leadShinPitch), weight: 1.0 },
      { boneName: "rightShin", deltaCharQ: quatFromAxisAngle([1, 0, 0], trailShinPitch), weight: 1.0 },
    );
  }
  return {
    ok: true,
    archetype: archKey,
    effectiveBlend,
    includeLowerBody: Boolean(includeLowerBody),
    overlays,
  };
}

/**
 * Parses both `--flag value` and `--flag=value` CLI arguments safely so `=` syntax
 * never silently falls back to defaults.
 */
export function parseCliFlagValue(args, flag) {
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

  // Test 6: mountBlenderRiggedCharacter drop-in consumer adapter (positive + negative + crossfade + update)
  childBone.quaternion = [...driver.records.get("ForeArm_L").restLocalQ];
  let playedClip = null;
  let crossFadeTarget = null;
  let mixerUpdateCount = 0;
  const mockMat = { vertexColors: false, needsUpdate: false };
  const mockMesh = {
    isMesh: true,
    isSkinnedMesh: true,
    castShadow: false,
    receiveShadow: false,
    frustumCulled: true,
    geometry: { attributes: { color: { count: 3 } } },
    material: mockMat,
  };
  const mockRoot = {
    name: "SentinelRoot",
    position: { x: 0, y: 0, z: 0 },
    scale: {
      v: 1,
      multiplyScalar(s) { this.v *= s; },
    },
    children: [parentBone],
    updateMatrixWorld() {},
    traverse(fn) { fn(this); fn(mockMesh); },
  };
  const mockThree = {
    Box3: class {
      setFromObject(obj) {
        const s = obj.scale.v;
        const py = obj.position.y;
        this.min = { x: -0.5 * s, y: 0.1 * s + py, z: -0.5 * s };
        this.max = { x: 0.5 * s, y: 2.1 * s + py, z: 0.5 * s };
        return this;
      }
    },
    AnimationMixer: class {
      update() {
        mixerUpdateCount += 1;
      }
      clipAction(clip) {
        return {
          _name: clip.name,
          reset() { return this; },
          play() { playedClip = clip.name; return this; },
          crossFadeTo(next) { crossFadeTarget = next._name; },
          stop() {},
        };
      }
    },
  };
  const mounted = mountBlenderRiggedCharacter(
    { scene: mockRoot, animations: [{ name: "Idle", duration: 1.5 }, { name: "Turn_WeightShift_L90", duration: 1.17 }] },
    mockThree,
    { targetHeightM: 1.85 },
  );
  check(
    "mount_character_dropin_pass",
    mounted.clipName === "Turn_WeightShift_L90" &&
      playedClip === "Turn_WeightShift_L90" &&
      mounted.vertexColorMeshes === 1 &&
      mockMat.vertexColors === true &&
      mockMesh.frustumCulled === false &&
      Math.abs(mounted.aabb.min[1]) < 1e-4 &&
      Math.abs(mounted.scaleFactor - 0.925) < 1e-3,
    `clip=${mounted.clipName}, minY=${mounted.aabb.min[1]}, scale=${mounted.scaleFactor}`,
  );
  let mountMissingThrew = false;
  try {
    mountBlenderRiggedCharacter(null, mockThree);
  } catch {
    mountMissingThrew = true;
  }
  check("mount_character_missing_gltf_rejected", mountMissingThrew);
  const mockMatNoVc = { vertexColors: false, needsUpdate: false };
  const mockRootNoVc = {
    name: "SentinelNoVc",
    position: { x: 0, y: 0, z: 0 },
    scale: { v: 1, multiplyScalar(s) { this.v *= s; } },
    children: [],
    updateMatrixWorld() {},
    traverse(fn) {
      fn(this);
      fn({ isMesh: true, isSkinnedMesh: false, geometry: { attributes: { color: { count: 3 } } }, material: mockMatNoVc });
    },
  };
  const mountedNoVc = mountBlenderRiggedCharacter(
    { scene: mockRootNoVc, animations: [{ name: "Turn_WeightShift_L90", duration: 1.17 }] },
    mockThree,
    { enableVertexColors: false, attachPoseDriver: false },
  );
  check(
    "mount_character_vertex_colors_opt_out_and_duration",
    mockMatNoVc.vertexColors === false &&
      mountedNoVc.vertexColorMeshes === 0 &&
      Math.abs(mountedNoVc.clipDuration - 1.17) < 1e-4,
    `vc=${mockMatNoVc.vertexColors}, dur=${mountedNoVc.clipDuration}`,
  );
  const fadeRes = mounted.playClip("Idle", { fadeDurationSec: 0.2 });
  check(
    "mount_character_play_clip_crossfade",
    fadeRes.ok && fadeRes.faded && crossFadeTarget === "Idle" && mounted.clipName === "Idle",
    `clip=${mounted.clipName}, target=${crossFadeTarget}`,
  );
  const missRes = mounted.playClip("Missing_Clip_Name");
  check(
    "mount_character_play_clip_missing_rejected",
    !missRes.ok && missRes.reason === "clip_not_found" && mounted.clipName === "Idle",
    `reason=${missRes.reason}`,
  );
  const updRes = mounted.update(0.016, {
    overlays: [{ boneName: "ForeArm_L", deltaCharQ: deltaChar, weight: 1.0 }],
  });
  const updModel = mounted.poseDriver.getCurrentModelQuat("ForeArm_L");
  const updErr = angleBetweenVec3Deg(expectedDir, quatRotateVec3(updModel, [0, 1, 0]));
  check(
    "mount_character_update_mixer_then_overlay",
    mixerUpdateCount === 1 && updRes.overlaysApplied === 1 && updRes.skippedOverlays.length === 0 && updErr < 1e-4,
    `updates=${mixerUpdateCount}, overlays=${updRes.overlaysApplied}, err=${updErr.toFixed(6)}deg`,
  );

  // Tests 18-20: Cross-rig semantic bone alias resolution (Mixamo / UE5_CORE) + safe missing-bone skip
  const ue5FootL = { isBone: true, name: "Foot_L", quaternion: [0, 0, 0, 1], children: [] };
  const ue5Spine02 = { isBone: true, name: "Spine_02", quaternion: [0, 0, 1, 0], children: [] };
  const ue5Pelvis = { isBone: true, name: "Pelvis", quaternion: [0, 0, 0, 1], children: [ue5Spine02, ue5FootL] };
  const ue5Mounted = mountBlenderRiggedCharacter(
    { scene: { position: { y: 0 }, scale: { multiplyScalar() {} }, children: [ue5Pelvis], traverse() {} }, animations: [] },
    mockThree,
    { attachPoseDriver: true },
  );
  check(
    "resolve_bone_name_cross_rig_aliases",
    ue5Mounted.resolveBoneName("hips") === "Pelvis" &&
      ue5Mounted.resolveBoneName("chest") === "Spine_02" &&
      ue5Mounted.resolveBoneName("leftFoot") === "Foot_L" &&
      ue5Mounted.resolveBoneName("NonExistent_Bone") === null,
    `hips=${ue5Mounted.resolveBoneName("hips")}, chest=${ue5Mounted.resolveBoneName("chest")}, leftFoot=${ue5Mounted.resolveBoneName("leftFoot")}`,
  );
  const skipRes = ue5Mounted.update(0.016, {
    overlays: [{ boneName: "NonExistent_Bone", deltaCharQ: deltaChar, weight: 1.0 }],
  });
  check(
    "update_skips_missing_bone_without_throw",
    skipRes.overlaysApplied === 0 && skipRes.skippedOverlays.length === 1 && skipRes.skippedOverlays[0] === "NonExistent_Bone",
    `skipped=${JSON.stringify(skipRes.skippedOverlays)}`,
  );
  const aliasRes = ue5Mounted.update(0.016, {
    overlays: [{ boneName: "chest", deltaCharQ: deltaChar, weight: 1.0 }],
  });
  const ue5ChestModel = ue5Mounted.poseDriver.getCurrentModelQuat("Spine_02");
  const ue5ChestExpected = quatRotateVec3(deltaChar, [0, -1, 0]);
  const ue5ChestErr = angleBetweenVec3Deg(ue5ChestExpected, quatRotateVec3(ue5ChestModel, [0, 1, 0]));
  check(
    "update_resolves_semantic_alias_overlay",
    aliasRes.overlaysApplied === 1 && aliasRes.skippedOverlays.length === 0 && ue5ChestErr < 1e-4,
    `applied=${aliasRes.overlaysApplied}, err=${ue5ChestErr.toFixed(6)}deg`,
  );

  // Tests 21-23: Additive overlay on live animated bones (preserves AnimationMixer pose + parent chain) & drift-free static bones
  const animHead = { isBone: true, name: "Head", quaternion: [0, 0, 0, 1], children: [] };
  const animSpine02 = { isBone: true, name: "Spine_02", quaternion: [0, 0, 1, 0], children: [animHead] };
  const animPelvis = { isBone: true, name: "Pelvis", quaternion: [0, 0, 0, 1], children: [animSpine02] };
  animSpine02.parent = animPelvis;
  animHead.parent = animSpine02;
  const animRoot = {
    name: "AnimRoot",
    position: { y: 0 },
    scale: { multiplyScalar() {} },
    children: [animPelvis],
    traverse() {},
  };
  animPelvis.parent = animRoot;
  const pelvisTurn45 = quatFromAxisAngle([0, 1, 0], Math.PI / 4);
  const spineAnim30 = quatMultiply(quatFromAxisAngle([0, 1, 0], Math.PI / 6), [0, 0, 1, 0]);
  const pitch15 = quatFromAxisAngle([1, 0, 0], Math.PI / 12);
  const animThree = {
    ...mockThree,
    AnimationMixer: class {
      clipAction(clip) {
        return { clip, reset() { return this; }, play() { return this; }, stop() {} };
      }
      update() {
        // Simulates live AnimationMixer writing keyframed Pelvis + Spine_02 each frame (Head is NOT animated)
        animPelvis.quaternion = [...pelvisTurn45];
        animSpine02.quaternion = [...spineAnim30];
      }
    },
  };
  const animMounted = mountBlenderRiggedCharacter(
    {
      scene: animRoot,
      animations: [{ name: "Turn_WeightShift_L90", duration: 1.17, tracks: [{ name: "Pelvis.quaternion" }, { name: "Spine_02.quaternion" }] }],
    },
    animThree,
    { attachPoseDriver: true },
  );
  // Pre-overlay animated model orientation of Spine_02: pelvisTurn45 * spineAnim30
  const preAnimModel = quatNormalize(quatMultiply(pelvisTurn45, spineAnim30));
  const expectedAdditiveModel = quatNormalize(quatMultiply(pitch15, preAnimModel));
  const addRes1 = animMounted.update(0.016, {
    overlays: [
      { boneName: "chest", deltaCharQ: pitch15, weight: 1.0 },
      { boneName: "head", deltaCharQ: pitch15, weight: 1.0 },
    ],
  });
  const afterAdditiveModel1 = animMounted.poseDriver.getCurrentModelQuat("Spine_02");
  const headLocalAfter1 = [...animHead.quaternion];
  const additiveErr1 = angleBetweenVec3Deg(
    quatRotateVec3(expectedAdditiveModel, [0, 1, 0]),
    quatRotateVec3(afterAdditiveModel1, [0, 1, 0]),
  );
  check(
    "additive_overlay_preserves_animated_parent_and_bone_pose",
    addRes1.overlaysApplied === 2 && additiveErr1 < 1e-4,
    `err=${additiveErr1.toFixed(6)}deg`,
  );
  // Second consecutive update: animated Spine_02 stays exact AND un-animated Head does NOT accumulate drift
  animMounted.update(0.016, {
    overlays: [
      { boneName: "chest", deltaCharQ: pitch15, weight: 1.0 },
      { boneName: "head", deltaCharQ: pitch15, weight: 1.0 },
    ],
  });
  const afterAdditiveModel2 = animMounted.poseDriver.getCurrentModelQuat("Spine_02");
  const headLocalAfter2 = [...animHead.quaternion];
  const headDriftDeg = angleBetweenVec3Deg(
    quatRotateVec3(headLocalAfter1, [0, 1, 0]),
    quatRotateVec3(headLocalAfter2, [0, 1, 0]),
  );
  const additiveErr2 = angleBetweenVec3Deg(
    quatRotateVec3(expectedAdditiveModel, [0, 1, 0]),
    quatRotateVec3(afterAdditiveModel2, [0, 1, 0]),
  );
  check(
    "mount_update_auto_additive_and_drift_free_static_bone",
    additiveErr2 < 1e-4 && headDriftDeg < 1e-4,
    `spineErr=${additiveErr2.toFixed(6)}deg, headDrift=${headDriftDeg.toFixed(6)}deg`,
  );
  let additiveMissingThrew = false;
  try {
    animMounted.poseDriver.computeConjugatedLocalQuat("MissingBone", pitch15, 1.0, { additive: true });
  } catch {
    additiveMissingThrew = true;
  }
  check("additive_overlay_missing_bone_throws_cleanly", additiveMissingThrew);

  // Tests 24-26: autoPlay:false / stop() spin-drift guard, path/bracket track parsing, and idempotent dispose()
  const guardHead = { isBone: true, name: "Head", quaternion: [0, 0, 0, 1], children: [] };
  const guardSpine = { isBone: true, name: "Spine_02", quaternion: [0, 0, 1, 0], children: [guardHead] };
  const guardPelvis = { isBone: true, name: "Pelvis", quaternion: [0, 0, 0, 1], children: [guardSpine] };
  guardSpine.parent = guardPelvis;
  guardHead.parent = guardSpine;
  let guardStopAllCount = 0;
  let guardUncacheCount = 0;
  const guardRoot = {
    name: "GuardRoot",
    position: { y: 0 },
    scale: { multiplyScalar() {} },
    children: [guardPelvis],
    traverse() {},
  };
  const guardThree = {
    Box3: mockThree.Box3,
    AnimationMixer: class {
      constructor() {
        this._running = false;
      }
      clipAction(clip) {
        const self = this;
        return {
          _clip: clip,
          paused: false,
          enabled: true,
          reset() { return this; },
          play() { self._running = true; return this; },
          stop() { self._running = false; return this; },
          isRunning() { return self._running && !this.paused && this.enabled; },
        };
      }
      stopAllAction() { this._running = false; guardStopAllCount += 1; }
      uncacheRoot() { guardUncacheCount += 1; }
      update() {
        if (!this._running) return;
        // Write a deterministic live animation pose when playing
        guardPelvis.quaternion = quatFromAxisAngle([0, 1, 0], Math.PI / 6);
        guardSpine.quaternion = [0, 0, 1, 0];
        guardHead.quaternion = [0, 0, 0, 1];
      }
    },
  };
  const guardClip = {
    name: "Turn_WeightShift_L90",
    duration: 1.17,
    tracks: [
      { name: "Armature/Spine_02.quaternion" },
      { name: ".bones[Head].quaternion" },
    ],
  };
  const guardMounted = mountBlenderRiggedCharacter(
    { scene: guardRoot, animations: [guardClip] },
    guardThree,
    { autoPlay: false, attachPoseDriver: true },
  );
  // With autoPlay:false, repeated update() must NOT accumulate additive spin drift on animated tracks
  guardMounted.update(0.016, { overlays: [{ boneName: "chest", deltaCharQ: pitch15, weight: 1.0 }] });
  const pausedSnap1 = [...guardSpine.quaternion];
  for (let i = 0; i < 4; i++) {
    guardMounted.update(0.016, { overlays: [{ boneName: "chest", deltaCharQ: pitch15, weight: 1.0 }] });
  }
  const pausedSnap5 = [...guardSpine.quaternion];
  const pausedDriftDeg = angleBetweenVec3Deg(
    quatRotateVec3(pausedSnap1, [0, 1, 0]),
    quatRotateVec3(pausedSnap5, [0, 1, 0]),
  );
  check(
    "mount_autoplay_false_prevents_additive_spin_drift",
    pausedDriftDeg < 1e-4,
    `pausedDrift=${pausedDriftDeg.toFixed(6)}deg`,
  );
  // Play clip: both "Armature/Spine_02.quaternion" and ".bones[Head].quaternion" must be recognized as animated
  guardMounted.playClip("Turn_WeightShift_L90");
  guardMounted.update(0.016, {
    overlays: [
      { boneName: "chest", deltaCharQ: pitch15, weight: 1.0 },
      { boneName: "head", deltaCharQ: pitch15, weight: 1.0 },
    ],
  });
  const liveExpectedHead = quatNormalize(
    quatMultiply(pitch15, guardMounted.poseDriver.getCurrentModelQuat("Spine_02")),
  );
  const liveHeadModel = guardMounted.poseDriver.getCurrentModelQuat("Head");
  const liveHeadErrDeg = angleBetweenVec3Deg(
    quatRotateVec3(liveExpectedHead, [0, 1, 0]),
    quatRotateVec3(liveHeadModel, [0, 1, 0]),
  );
  // Stop clip: subsequent updates must again avoid cumulative spin drift
  const stopRes = guardMounted.stop();
  guardMounted.update(0.016, { overlays: [{ boneName: "chest", deltaCharQ: pitch15, weight: 1.0 }] });
  const stoppedSnap1 = [...guardSpine.quaternion];
  for (let i = 0; i < 4; i++) {
    guardMounted.update(0.016, { overlays: [{ boneName: "chest", deltaCharQ: pitch15, weight: 1.0 }] });
  }
  const stoppedDriftDeg = angleBetweenVec3Deg(
    quatRotateVec3(stoppedSnap1, [0, 1, 0]),
    quatRotateVec3(guardSpine.quaternion, [0, 1, 0]),
  );
  check(
    "extract_path_bracket_tracks_and_stop_drift_guard",
    stopRes.ok && liveHeadErrDeg < 1e-4 && stoppedDriftDeg < 1e-4,
    `liveHeadErr=${liveHeadErrDeg.toFixed(6)}deg, stoppedDrift=${stoppedDriftDeg.toFixed(6)}deg`,
  );
  const disp1 = guardMounted.dispose();
  const disp2 = guardMounted.dispose();
  const afterDispUpd = guardMounted.update(0.016, { overlays: [{ boneName: "chest", deltaCharQ: pitch15, weight: 1.0 }] });
  const afterDispPlay = guardMounted.playClip("Turn_WeightShift_L90");
  check(
    "mount_dispose_idempotent_and_safe_noop",
    disp1.ok &&
      !disp1.alreadyDisposed &&
      disp2.ok &&
      disp2.alreadyDisposed &&
      guardMounted.isDisposed &&
      guardStopAllCount === 1 &&
      guardUncacheCount === 1 &&
      afterDispUpd.disposed === true &&
      afterDispUpd.overlaysApplied === 0 &&
      !afterDispPlay.ok &&
      afterDispPlay.reason === "disposed",
    `stopAll=${guardStopAllCount}, uncache=${guardUncacheCount}`,
  );

  // Tests 27-30: Upper-body cross-rig arm aliases, 0-DC multi-joint cast pose builder & --flag=value CLI parser
  const armUpperR = { isBone: true, name: "UpperArm_R", quaternion: [0, 0, 0, 1], children: [] };
  const armForeR = { isBone: true, name: "ForeArm_R", quaternion: [0, 0, 0, 1], children: [] };
  const armUpperL = { isBone: true, name: "mixamorig:LeftArm", quaternion: [0, 0, 0, 1], children: [] };
  const armForeL = { isBone: true, name: "mixamorig:LeftForeArm", quaternion: [0, 0, 0, 1], children: [] };
  const armHead = { isBone: true, name: "Head", quaternion: [0, 0, 0, 1], children: [] };
  const armSpine = { isBone: true, name: "Spine_02", quaternion: [0, 0, 0, 1], children: [armHead, armUpperR, armUpperL] };
  armUpperR.children.push(armForeR);
  armUpperL.children.push(armForeL);
  armHead.parent = armSpine;
  armUpperR.parent = armSpine;
  armUpperL.parent = armSpine;
  armForeR.parent = armUpperR;
  armForeL.parent = armUpperL;
  const castRoot = { name: "CastRoot", position: { y: 0 }, scale: { multiplyScalar() {} }, children: [armSpine], traverse() {} };
  armSpine.parent = castRoot;
  const castMounted = mountBlenderRiggedCharacter({ scene: castRoot, animations: [] }, mockThree, { attachPoseDriver: true });
  check(
    "resolve_bone_name_upper_body_arm_aliases",
    castMounted.resolveBoneName("rightUpperArm") === "UpperArm_R" &&
      castMounted.resolveBoneName("rightForearm") === "ForeArm_R" &&
      castMounted.resolveBoneName("leftUpperArm") === "mixamorig:LeftArm" &&
      castMounted.resolveBoneName("leftForearm") === "mixamorig:LeftForeArm",
    `R=${castMounted.resolveBoneName("rightUpperArm")}/${castMounted.resolveBoneName("rightForearm")}, L=${castMounted.resolveBoneName("leftUpperArm")}/${castMounted.resolveBoneName("leftForearm")}`,
  );
  const castR = buildUpperBodyCastPoseOverlays({ slot: "R", phase: "commit", progress: 1.0 });
  const castE = buildUpperBodyCastPoseOverlays({ slot: "E", phase: "commit", progress: 1.0 });
  const castQ = buildUpperBodyCastPoseOverlays({ slot: "Q", phase: "commit", progress: 1.0 });
  const castBasic = buildUpperBodyCastPoseOverlays({ slot: "basicAttack", phase: "commit", progress: 1.0 });
  const castAnticip = buildUpperBodyCastPoseOverlays({ slot: "R", phase: "anticipation", progress: 1.0 });
  const castApply = castMounted.update(0.016, { overlays: castR.overlays });
  check(
    "build_upper_body_cast_pose_slot_weight_hierarchy",
    castR.ok &&
      castR.slotWeight > castE.slotWeight &&
      castE.slotWeight > castQ.slotWeight &&
      castQ.slotWeight > castBasic.slotWeight &&
      castR.overlays.length === 5 &&
      castAnticip.overlays[0].deltaCharQ[1] * castR.overlays[0].deltaCharQ[1] < 0 &&
      castApply.overlaysApplied === 5 &&
      castApply.skippedOverlays.length === 0,
    `weights=${castR.slotWeight}>${castE.slotWeight}>${castQ.slotWeight}>${castBasic.slotWeight}, applied=${castApply.overlaysApplied}`,
  );
  const castIdle = buildUpperBodyCastPoseOverlays({ slot: "Q", phase: "idle", progress: 1.0 });
  const castBadPhase = buildUpperBodyCastPoseOverlays({ slot: "Q", phase: "unknown_phase" });
  const castBadSlot = buildUpperBodyCastPoseOverlays({ slot: "Z", phase: "commit" });
  check(
    "build_upper_body_cast_pose_idle_and_invalid_rejected",
    castIdle.ok &&
      castIdle.overlays.length === 0 &&
      !castBadPhase.ok &&
      castBadPhase.reason === "invalid_phase" &&
      !castBadSlot.ok &&
      castBadSlot.reason === "invalid_slot",
    `idle=${castIdle.overlays.length}, badPhase=${castBadPhase.reason}, badSlot=${castBadSlot.reason}`,
  );
  check(
    "parse_cli_flag_value_supports_equals_and_space",
    parseCliFlagValue(["audit-glb", "x.glb", "--three-module=C:/three.js"], "--three-module") === "C:/three.js" &&
      parseCliFlagValue(["audit-glb", "x.glb", "--three-module", "C:/three.js"], "--three-module") === "C:/three.js" &&
      parseCliFlagValue(["audit-glb", "x.glb", "--three-module"], "--three-module") === null,
    "flag=value and space-delimited both parsed",
  );

  // Test 31: Torso alias resolves GuardRig Spine_01 (absorbs MOBA-Like R593 silent null lookup fix)
  const guardUpperArmR = {
    isBone: true,
    name: "UpperArm_R",
    quaternion: quatFromAxisAngle([0, 0, 1], (166.7 * Math.PI) / 180), // w ~= 0.116 (~167 deg inverted Blender bone)
    children: [],
  };
  const guardSpine01 = {
    isBone: true,
    name: "Spine_01",
    quaternion: quatFromAxisAngle([0, 1, 0], 0.12),
    children: [guardUpperArmR],
  };
  guardUpperArmR.parent = guardSpine01;
  const guardRigRoot = { name: "GuardRigRoot", position: { y: 0 }, scale: { multiplyScalar() {} }, children: [guardSpine01], traverse() {} };
  guardSpine01.parent = guardRigRoot;
  const guardRigMounted = mountBlenderRiggedCharacter({ scene: guardRigRoot, animations: [] }, mockThree, { attachPoseDriver: true });
  check(
    "resolve_bone_name_torso_alias_guardrig",
    guardRigMounted.resolveBoneName("Torso") === "Spine_01" &&
      guardRigMounted.resolveBoneName("torso") === "Spine_01",
    `Torso->${guardRigMounted.resolveBoneName("Torso")}`,
  );

  // Test 32: ~167-deg inverted UpperArm_R conjugation dot-product accuracy (<1e-5) + try/finally exact quaternion restore
  const preSpineQ = [...guardSpine01.quaternion];
  const preArmQ = [...guardUpperArmR.quaternion];
  const bindArmModelQ = guardRigMounted.poseDriver.getCurrentModelQuat("UpperArm_R");
  const bindArmFwd = quatRotateVec3(bindArmModelQ, [0, 0, 1]);
  const armDeltaCharQ = quatFromAxisAngle([1, 0, 0], 0.45);
  const expectedArmFwd = quatRotateVec3(armDeltaCharQ, bindArmFwd);
  let insideDot = -1;
  let insideApplied = 0;
  guardRigMounted.withScopedOverlays(
    [
      { boneName: "Torso", deltaCharQ: quatFromAxisAngle([0, 1, 0], 0.25), weight: 1.0 },
      { boneName: "rightUpperArm", deltaCharQ: armDeltaCharQ, weight: 1.0 },
    ],
    ({ applied, skipped }) => {
      insideApplied = applied.length;
      // Measure UpperArm_R isolated effect (undo Torso twist by checking relative to parent or testing UpperArm alone)
      if (skipped.length !== 0) throw new Error(`unexpected skipped: ${skipped.join(",")}`);
    },
  );
  // Isolated UpperArm_R conjugation check on ~167 deg inverted bone
  guardRigMounted.withScopedOverlays(
    [{ boneName: "rightUpperArm", deltaCharQ: armDeltaCharQ, weight: 1.0 }],
    () => {
      const postModelQ = guardRigMounted.poseDriver.getCurrentModelQuat("UpperArm_R");
      const postFwd = quatRotateVec3(postModelQ, [0, 0, 1]);
      insideDot = postFwd[0] * expectedArmFwd[0] + postFwd[1] * expectedArmFwd[1] + postFwd[2] * expectedArmFwd[2];
    },
  );
  // Exception-path restore check
  let threwAsExpected = false;
  try {
    guardRigMounted.withScopedOverlays(
      [{ boneName: "rightUpperArm", deltaCharQ: armDeltaCharQ, weight: 1.0 }],
      () => {
        throw new Error("simulated_render_throw");
      },
    );
  } catch (err) {
    threwAsExpected = err && err.message === "simulated_render_throw";
  }
  const maxRestoreErr = Math.max(
    ...preSpineQ.map((v, i) => Math.abs(v - guardSpine01.quaternion[i])),
    ...preArmQ.map((v, i) => Math.abs(v - guardUpperArmR.quaternion[i])),
  );
  check(
    "inverted_167deg_upper_arm_conjugation_and_scoped_restore",
    Math.abs(preArmQ[3] - 0.116) < 0.01 &&
      insideApplied === 2 &&
      Math.abs(1 - insideDot) < 1e-5 &&
      threwAsExpected &&
      maxRestoreErr < 1e-12,
    `w=${preArmQ[3].toFixed(3)}, applied=${insideApplied}, dotErr=${Math.abs(1 - insideDot).toExponential(2)}, restoreErr=${maxRestoreErr.toExponential(2)}`,
  );

  // Test 33: evaluateTurnGroundingTrajectory positive natural turn vs negative turntable-sink & hip-float
  const goodTurnEval = evaluateTurnGroundingTrajectory([
    { t: 0.0, hips: [0, 0.95, 0], leftFoot: [-0.12, 0.10, 0], rightFoot: [0.12, 0.10, 0] },
    { t: 0.58, hips: [0.025, 0.942, 0.018], leftFoot: [-0.12, 0.102, 0], rightFoot: [0.11, 0.136, 0.04] },
    { t: 1.17, hips: [0.004, 0.95, 0.002], leftFoot: [-0.10, 0.10, 0.02], rightFoot: [0.10, 0.10, -0.02] },
  ]);
  const badTurntableEval = evaluateTurnGroundingTrajectory([
    { t: 0.0, hips: [0, 0.95, 0], leftFoot: [-0.12, 0.10, 0], rightFoot: [0.12, 0.10, 0] },
    { t: 0.58, hips: [0.001, 0.855, 0.001], leftFoot: [-0.12, 0.005, 0], rightFoot: [0.12, 0.005, 0] },
    { t: 1.17, hips: [0, 0.95, 0], leftFoot: [-0.12, 0.10, 0], rightFoot: [0.12, 0.10, 0] },
  ]);
  const floatTurnEval = evaluateTurnGroundingTrajectory([
    { t: 0.0, hips: [0, 0.95, 0], leftFoot: [-0.12, 0.10, 0], rightFoot: [0.12, 0.10, 0] },
    { t: 0.58, hips: [0.03, 1.04, 0], leftFoot: [-0.12, 0.10, 0], rightFoot: [0.12, 0.14, 0] },
  ]);
  check(
    "evaluate_turn_grounding_trajectory_pos_neg_float",
    goodTurnEval.ok === true &&
      goodTurnEval.metrics.footLiftSepM >= 0.03 &&
      badTurntableEval.ok === false &&
      badTurntableEval.issues.includes("fk_turn_no_weight_shift") &&
      badTurntableEval.issues.includes("fk_turn_hip_floor_sink") &&
      badTurntableEval.issues.includes("fk_turn_foot_floor_sink") &&
      badTurntableEval.issues.includes("fk_turn_no_foot_step_separation") &&
      floatTurnEval.ok === false &&
      floatTurnEval.issues.includes("fk_turn_hip_floor_float"),
    `good=${goodTurnEval.ok}, badIssues=${badTurntableEval.issues.join(",")}, floatIssues=${floatTurnEval.issues.join(",")}`,
  );

  // Test 34: evaluateTurnGroundingTrajectory missing/malformed inputs rejected cleanly
  const missingTurnNull = evaluateTurnGroundingTrajectory(null);
  const missingTurnEmpty = evaluateTurnGroundingTrajectory([]);
  const missingTurnBadSample = evaluateTurnGroundingTrajectory([{ t: 0 }]);
  check(
    "evaluate_turn_grounding_trajectory_missing_inputs",
    missingTurnNull.ok === false &&
      missingTurnNull.issues.includes("missing_turn_samples") &&
      missingTurnEmpty.ok === false &&
      missingTurnEmpty.issues.includes("missing_turn_samples") &&
      missingTurnBadSample.ok === false &&
      missingTurnBadSample.issues.includes("missing_turn_samples"),
    `null=${missingTurnNull.issues.join(",")}, empty=${missingTurnEmpty.issues.join(",")}`,
  );

  // Test 35: AGENTS.md:55 regression — buildUpperBodyHitFlinchOverlays normal (shield_brace vs stagger), failure, and missing/zero-impulse
  const flinchBrace = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.9, archetype: "shield_brace" });
  const flinchStagger = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.9, archetype: "stagger" });
  const flinchZero = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0, archetype: "shield_brace" });
  const flinchMissing = buildUpperBodyHitFlinchOverlays();
  const flinchBadArch = buildUpperBodyHitFlinchOverlays({ hitImpulse: 0.8, archetype: "unknown_arch" });
  const flinchBadImp = buildUpperBodyHitFlinchOverlays({ hitImpulse: -0.5, archetype: "stagger" });
  let braceChestY = 0;
  let staggerChestY = 0;
  castMounted.withScopedOverlays(flinchBrace.overlays, ({ applied, skipped }) => {
    check("hit_flinch_brace_applied", applied.length === 5 && skipped.length === 0, `applied=${applied.length}`);
    braceChestY = flinchBrace.overlays[0].deltaCharQ[1];
  });
  castMounted.withScopedOverlays(flinchStagger.overlays, ({ applied, skipped }) => {
    staggerChestY = flinchStagger.overlays[0].deltaCharQ[1];
    if (applied.length !== 5 || skipped.length !== 0) {
      throw new Error(`stagger apply mismatch: ${applied.length}/${skipped.length}`);
    }
  });
  check(
    "build_upper_body_hit_flinch_archetype_pos_neg_missing",
    flinchBrace.ok &&
      flinchStagger.ok &&
      flinchBrace.overlays.length === 5 &&
      flinchStagger.overlays.length === 5 &&
      braceChestY * staggerChestY < 0 &&
      flinchZero.ok &&
      flinchZero.overlays.length === 0 &&
      flinchMissing.ok &&
      flinchMissing.overlays.length === 0 &&
      flinchBadArch.ok === false &&
      flinchBadArch.reason === "invalid_archetype" &&
      flinchBadImp.ok === false &&
      flinchBadImp.reason === "invalid_hit_impulse",
    `braceY=${braceChestY.toFixed(4)}, staggerY=${staggerChestY.toFixed(4)}, badArch=${flinchBadArch.reason}, badImp=${flinchBadImp.reason}`,
  );

  // Test 37: AGENTS.md:55 regression — buildArchetypeCombatStanceOverlays (MOBA-Like R611 +0 DC 4-archetype persistent stance + cast blend-down + failure/missing)
  const stGuard = buildArchetypeCombatStanceOverlays({ archetype: "shield_guardian", blend: 1.0 });
  const stCaster = buildArchetypeCombatStanceOverlays({ archetype: "hover_caster", blend: 1.0 });
  const stVanguard = buildArchetypeCombatStanceOverlays({ archetype: "spear_vanguard", blend: 1.0 });
  const stStalker = buildArchetypeCombatStanceOverlays({ archetype: "crouch_stalker", blend: 1.0 });
  const stCastAtten = buildArchetypeCombatStanceOverlays({ archetype: "shield_guardian", blend: 1.0, activeCastWeight: 1.0 });
  const stMissing = buildArchetypeCombatStanceOverlays();
  const stBadArch = buildArchetypeCombatStanceOverlays({ archetype: "unknown_role", blend: 1.0 });
  const stBadBlend = buildArchetypeCombatStanceOverlays({ archetype: "hover_caster", blend: -0.2 });
  let stanceAppliedCount = 0;
  castMounted.withScopedOverlays(stGuard.overlays, ({ applied, skipped }) => {
    stanceAppliedCount = skipped.length === 0 ? applied.length : -1;
  });
  check(
    "build_archetype_combat_stance_pos_neg_missing",
    stGuard.ok &&
      stCaster.ok &&
      stVanguard.ok &&
      stStalker.ok &&
      stGuard.overlays.length === 5 &&
      stanceAppliedCount === 5 &&
      stGuard.overlays[0].deltaCharQ[0] * stCaster.overlays[0].deltaCharQ[0] < 0 &&
      stVanguard.overlays[4].deltaCharQ[0] < 0 &&
      stStalker.overlays[0].deltaCharQ[0] > stGuard.overlays[0].deltaCharQ[0] &&
      Math.abs(stCastAtten.effectiveBlend - 0.15) < 1e-6 &&
      stMissing.ok &&
      stMissing.overlays.length === 0 &&
      stBadArch.ok === false &&
      stBadArch.reason === "invalid_archetype" &&
      stBadBlend.ok === false &&
      stBadBlend.reason === "invalid_blend_weight",
    `applied=${stanceAppliedCount}, castAtten=${stCastAtten.effectiveBlend}, badArch=${stBadArch.reason}, badBlend=${stBadBlend.reason}`,
  );

  // Test 38: AGENTS.md:55 regression — strict parseBridgeCliArgs (--flag=value + space + unknown/missing/bool-value fail-fast)
  const cliBridgeEq = parseBridgeCliArgs(["audit-glb", "hero.glb", "--three-module=C:/three.module.js"]);
  const cliBridgeSpace = parseBridgeCliArgs(["audit-glb", "glbs", "--three-dir", "C:/three"]);
  const cliBridgeSelf = parseBridgeCliArgs(["--selftest"]);
  let brUnknownErr = "";
  try {
    parseBridgeCliArgs(["audit-glb", "hero.glb", "--three-mod=bad"]);
  } catch (e) {
    brUnknownErr = e?.message || String(e);
  }
  let brMissingValErr = "";
  try {
    parseBridgeCliArgs(["audit-glb", "hero.glb", "--three-module="]);
  } catch (e) {
    brMissingValErr = e?.message || String(e);
  }
  let brMissingTargetErr = "";
  try {
    parseBridgeCliArgs(["audit-glb", "--three-module=C:/three.js"]);
  } catch (e) {
    brMissingTargetErr = e?.message || String(e);
  }
  let brBoolValErr = "";
  try {
    parseBridgeCliArgs(["--selftest=1"]);
  } catch (e) {
    brBoolValErr = e?.message || String(e);
  }
  check(
    "strict_parse_bridge_cli_args_pos_neg_missing",
    cliBridgeEq.command === "audit-glb" &&
      cliBridgeEq.target === "hero.glb" &&
      cliBridgeEq.threeModulePath === "C:/three.module.js" &&
      cliBridgeSpace.command === "audit-glb" &&
      cliBridgeSpace.target === "glbs" &&
      cliBridgeSpace.threeDir === "C:/three" &&
      cliBridgeSelf.selftest === true &&
      brUnknownErr.startsWith("unknown_cli_flag:") &&
      brMissingValErr.startsWith("missing_cli_flag_value:") &&
      brMissingTargetErr.startsWith("missing_audit_glb_target") &&
      brBoolValErr.startsWith("unexpected_cli_flag_value:"),
    `unknown=${brUnknownErr}, empty=${brMissingValErr}, target=${brMissingTargetErr}, bool=${brBoolValErr}`,
  );

  // Test 39: +0 DC lower-body Pelvis/Thigh/Shin CoG/lunge conjugation (absorbs MOBA-Like R627 12-bone articulation)
  const fullRigRoot = {
    name: "FullBodyArmature",
    type: "Object3D",
    quaternion: [0, 0, 0, 1],
    children: [
      {
        name: "Pelvis",
        type: "Bone",
        isBone: true,
        quaternion: [0, 0, 0, 1],
        children: [
          {
            name: "Spine_02",
            type: "Bone",
            isBone: true,
            quaternion: [0, 0, 0, 1],
            children: [
              { name: "Head", type: "Bone", isBone: true, quaternion: [0, 0, 0, 1], children: [] },
              {
                name: "UpperArm_L",
                type: "Bone",
                isBone: true,
                quaternion: [0, 0, 0, 1],
                children: [{ name: "Forearm_L", type: "Bone", isBone: true, quaternion: [0, 0, 0, 1], children: [] }],
              },
              { name: "UpperArm_R", type: "Bone", isBone: true, quaternion: [0, 0, 0, 1], children: [] },
            ],
          },
          {
            name: "Thigh_L",
            type: "Bone",
            isBone: true,
            quaternion: [0, 0, 0, 1],
            children: [{ name: "Shin_L", type: "Bone", isBone: true, quaternion: [0, 0, 0, 1], children: [] }],
          },
          {
            name: "Thigh_R",
            type: "Bone",
            isBone: true,
            quaternion: [0, 0, 0, 1],
            children: [{ name: "Shin_R", type: "Bone", isBone: true, quaternion: [0, 0, 0, 1], children: [] }],
          },
        ],
      },
    ],
  };
  const fullDriver = new BlenderRigPoseDriver(fullRigRoot);
  const fullStance = buildArchetypeCombatStanceOverlays({ archetype: "crouch_stalker", blend: 1.0, includeLowerBody: true });
  let fullApplied = 0;
  fullDriver.withScopedOverlays(fullStance.overlays, ({ applied, skipped }) => {
    fullApplied = skipped.length === 0 ? applied.length : -1;
  });
  const thighLRestored = fullDriver.records.get("Thigh_L").node.quaternion;
  const shinLRestored = fullDriver.records.get("Shin_L").node.quaternion;
  const lowerRestoreErr = Math.max(
    Math.abs(thighLRestored[0]) + Math.abs(thighLRestored[1]) + Math.abs(thighLRestored[2]) + Math.abs(thighLRestored[3] - 1),
    Math.abs(shinLRestored[0]) + Math.abs(shinLRestored[1]) + Math.abs(shinLRestored[2]) + Math.abs(shinLRestored[3] - 1),
  );
  check(
    "archetype_full_body_lower_limb_conjugation_and_restore",
    fullStance.ok &&
      fullStance.includeLowerBody === true &&
      fullStance.overlays.length === 10 &&
      fullApplied === 10 &&
      fullDriver.resolveBoneName("leftThigh") === "Thigh_L" &&
      fullDriver.resolveBoneName("rightShin") === "Shin_R" &&
      lowerRestoreErr < 1e-6,
    `overlays=${fullStance.overlays.length}, applied=${fullApplied}, restoreErr=${lowerRestoreErr}`,
  );

  // 40. mountBlenderRiggedCharacter isolateMaterials per-instance clone & shared texture guard
  const sharedTexStub = { id: "shared_albedo_tex" };
  const makeCloneableMat = (hex = 0xc0c0c0) => {
    const m = {
      map: sharedTexStub,
      emissiveIntensity: 0.1,
      vertexColors: false,
      needsUpdate: false,
      color: {
        hex,
        getHex() {
          return this.hex;
        },
        setHex(v) {
          this.hex = v & 0xffffff;
        },
      },
      clone() {
        const c = makeCloneableMat(this.color.getHex());
        c.map = this.map;
        c.emissiveIntensity = this.emissiveIntensity;
        return c;
      },
    };
    return m;
  };
  const sharedMatStub = makeCloneableMat(0xc0c0c0);
  const makeMountScene = (mat) => {
    const mesh = { isMesh: true, isSkinnedMesh: true, material: mat, geometry: { attributes: { color: {} } } };
    return {
      mesh,
      position: { x: 0, y: 0, z: 0 },
      scale: { x: 1, y: 1, z: 1, multiplyScalar() {} },
      traverse(fn) {
        fn(mesh);
      },
    };
  };
  const mockThreeForIso = {
    Box3: class {
      setFromObject() {
        this.min = { x: -0.4, y: 0, z: -0.4 };
        this.max = { x: 0.4, y: 1.85, z: 0.4 };
        return this;
      }
    },
  };
  const sceneIsoA = makeMountScene(sharedMatStub);
  const sceneIsoB = makeMountScene(sharedMatStub);
  const sceneShared = makeMountScene(sharedMatStub);
  const mountedIsoA = mountBlenderRiggedCharacter({ scene: sceneIsoA, animations: [] }, mockThreeForIso, {
    attachPoseDriver: false,
    isolateMaterials: true,
  });
  const mountedIsoB = mountBlenderRiggedCharacter({ scene: sceneIsoB, animations: [] }, mockThreeForIso, {
    attachPoseDriver: false,
    isolateMaterials: true,
    materialTintHex: 0x90b8e8,
    materialTintBlend: 0.3,
  });
  const mountedShared = mountBlenderRiggedCharacter({ scene: sceneShared, animations: [] }, mockThreeForIso, {
    attachPoseDriver: false,
    isolateMaterials: false,
  });
  sceneIsoA.mesh.material.emissiveIntensity = 1.75;
  check(
    "mount_isolate_materials_shared_texture_and_tint",
    mountedIsoA.isolatedMaterialCount === 1 &&
      mountedIsoB.isolatedMaterialCount === 1 &&
      mountedShared.isolatedMaterialCount === 0 &&
      sceneShared.mesh.material === sharedMatStub &&
      sceneIsoA.mesh.material !== sceneIsoB.mesh.material &&
      sceneIsoA.mesh.material.map === sharedTexStub &&
      sceneIsoB.mesh.material.map === sharedTexStub &&
      sceneIsoB.mesh.material.emissiveIntensity === 0.1 &&
      sceneIsoB.mesh.material.color.getHex() !== sceneIsoA.mesh.material.color.getHex() &&
      sceneIsoA.mesh.material.vertexColors === true,
    `isoA=${mountedIsoA.isolatedMaterialCount}, isoB=${mountedIsoB.isolatedMaterialCount}, bleed=${sceneIsoB.mesh.material.emissiveIntensity}`,
  );

  // 41. mountBlenderRiggedCharacter preserves onBeforeCompile & customProgramCacheKey across clone() (MOBA-Like R641)
  const customHookStub = function (shader) {
    shader.rim = true;
  };
  const customCacheKeyStub = () => "sentinel-rim-r641";
  const hookedMatStub = makeCloneableMat(0xa8a096);
  hookedMatStub.onBeforeCompile = customHookStub;
  hookedMatStub.customProgramCacheKey = customCacheKeyStub;
  const sceneHooked = makeMountScene(hookedMatStub);
  const mountedHooked = mountBlenderRiggedCharacter({ scene: sceneHooked, animations: [] }, mockThreeForIso, {
    attachPoseDriver: false,
    isolateMaterials: true,
  });
  check(
    "mount_isolate_materials_preserves_shader_hooks",
    mountedHooked.isolatedMaterialCount === 1 &&
      sceneHooked.mesh.material !== hookedMatStub &&
      sceneHooked.mesh.material.onBeforeCompile === customHookStub &&
      sceneHooked.mesh.material.customProgramCacheKey === customCacheKeyStub &&
      sceneHooked.mesh.material.map === sharedTexStub,
    `hookOk=${sceneHooked.mesh.material.onBeforeCompile === customHookStub}, keyOk=${sceneHooked.mesh.material.customProgramCacheKey === customCacheKeyStub}`,
  );

  // 42. Batch 14 3P vertical aim-pitch coherence across root yaws [0, Math.PI, -2.15] (live root.quaternion mutation + 2-spine Spine->Spine1 fallback) vs naive Math.PI bow-down inversion & malformed inputs
  const twoSpineRoot = {
    name: "TwoSpineRig",
    quaternion: [0, 0, 0, 1],
    children: [
      {
        name: "Hips",
        type: "Bone",
        quaternion: [0, 0, 0, 1],
        children: [
          {
            name: "Spine",
            type: "Bone",
            quaternion: [0, 0, 0, 1],
            children: [
              {
                name: "Spine1",
                type: "Bone",
                quaternion: [0, 0, 0, 1],
                children: [{ name: "Head", type: "Bone", quaternion: [0, 0, 0, 1], children: [] }],
              },
            ],
          },
        ],
      },
    ],
  };
  const twoSpineDriver = new BlenderRigPoseDriver(twoSpineRoot);
  const twoSpineAim = auditThirdPersonAimPitchCoherence(twoSpineRoot, { pitchRad: 0.42, rootYaws: [0, Math.PI, -2.15] });
  const aimGoodNegZ = auditThirdPersonAimPitchCoherence(fullDriver, { forwardSign: -1, rootYawRads: [0, Math.PI, -2.15] });
  const aimGoodPosZ = auditThirdPersonAimPitchCoherence(fullDriver, { forwardSign: 1, rootYawRads: [0, Math.PI] });
  const aimBadBatch14 = auditThirdPersonAimPitchCoherence(fullDriver, {
    forwardSign: -1,
    rootYawRads: [Math.PI],
    simulateNaiveBatch14Bug: true,
  });
  const aimMissingDriver = auditThirdPersonAimPitchCoherence(null);
  const aimBadSign = buildThirdPersonAimPitchOverlays({ pitchRad: 0.4, forwardSign: 0 });
  const aimBadNan = buildThirdPersonAimPitchOverlays({ pitchRad: Number.NaN });
  check(
    "batch14_third_person_aim_pitch_coherence_pos_neg_missing",
    aimGoodNegZ.ok === true &&
      aimGoodNegZ.discriminated === true &&
      aimGoodNegZ.samples.length === 3 &&
      aimGoodNegZ.samples.every((s) => s.lookUpWorldY > 0.2 && s.lookDownWorldY < -0.2) &&
      twoSpineDriver.resolveBoneName("Torso") === "Spine" &&
      twoSpineDriver.resolveBoneName("chest") === "Spine1" &&
      twoSpineAim.ok === true &&
      twoSpineAim.discriminated === true &&
      aimGoodPosZ.ok === true &&
      aimBadBatch14.ok === false &&
      aimBadBatch14.issues.includes("aim_pitch_vertical_inversion_batch14") &&
      aimBadBatch14.samples[0].lookUpWorldY < -0.2 &&
      aimMissingDriver.ok === false &&
      aimMissingDriver.issues.includes("missing_pose_driver") &&
      aimBadSign.ok === false &&
      aimBadSign.reason === "invalid_forward_sign" &&
      aimBadNan.ok === false &&
      aimBadNan.reason === "invalid_aim_pitch",
    `goodPiUp=${aimGoodNegZ.samples[1]?.lookUpWorldY}, badPiUp=${aimBadBatch14.samples[0]?.lookUpWorldY}, badIssues=${aimBadBatch14.issues.join(",")}`,
  );

  return { ok: true, passed: results.length, checks: results };
}

// ---------------------------------------------------------------------------
// 6. CLI Entry
// ---------------------------------------------------------------------------

export const BRIDGE_CLI_VALUE_FLAGS = Object.freeze(["--three-dir", "--three-module"]);
export const BRIDGE_CLI_BOOL_FLAGS = Object.freeze(["--help", "-h", "--selftest"]);

export function parseBridgeCliArgs(argv = []) {
  if (!Array.isArray(argv)) {
    throw new Error("invalid_cli_argv: expected array");
  }
  const parsed = {
    help: false,
    selftest: false,
    command: null,
    target: null,
    threeDir: null,
    threeModulePath: null,
  };
  const valueSet = new Set(BRIDGE_CLI_VALUE_FLAGS);
  const boolSet = new Set(BRIDGE_CLI_BOOL_FLAGS);
  const positionals = [];
  for (let i = 0; i < argv.length; i++) {
    const raw = String(argv[i]);
    if (raw.startsWith("-")) {
      const eqIdx = raw.indexOf("=");
      const flag = eqIdx >= 0 ? raw.slice(0, eqIdx) : raw;
      const hasInlineVal = eqIdx >= 0;
      if (boolSet.has(flag)) {
        if (hasInlineVal) throw new Error(`unexpected_cli_flag_value:${flag}`);
        if (flag === "--help" || flag === "-h") parsed.help = true;
        else if (flag === "--selftest") parsed.selftest = true;
        continue;
      }
      if (valueSet.has(flag)) {
        let val;
        if (hasInlineVal) {
          val = raw.slice(eqIdx + 1);
        } else {
          const next = argv[i + 1];
          if (next === undefined || String(next).startsWith("-")) {
            throw new Error(`missing_cli_flag_value:${flag}`);
          }
          val = String(argv[++i]);
        }
        if (!val.trim()) throw new Error(`missing_cli_flag_value:${flag}`);
        if (flag === "--three-dir") parsed.threeDir = val;
        else if (flag === "--three-module") parsed.threeModulePath = val;
        continue;
      }
      throw new Error(`unknown_cli_flag:${raw}`);
    }
    positionals.push(raw);
  }
  if (parsed.help || parsed.selftest) return parsed;
  const cmd = positionals[0] || null;
  if (cmd === "audit-glb") {
    parsed.command = "audit-glb";
    parsed.target = positionals[1] || null;
    if (!parsed.target) {
      throw new Error("missing_audit_glb_target: audit-glb requires <file.glb|dir>");
    }
    if (positionals.length > 2) {
      throw new Error(`unexpected_cli_positional:${positionals[2]}`);
    }
    return parsed;
  }
  if (cmd) {
    throw new Error(`unknown_cli_command:${cmd}`);
  }
  return parsed;
}

async function main() {
  const usageText = [
    "Usage: node blender45_threejs_bridge.mjs <command> [options] (both --flag value and --flag=value supported)",
    "Commands:",
    "  --selftest                                                         Run pure-Node offline regression suite",
    "  audit-glb <file.glb|dir> [--three-dir <dir> | --three-module <js>] Audit GLB with real Three.js r186+ GLTFLoader",
    "Exports:",
    "  BlenderRigPoseDriver, mountBlenderRiggedCharacter, buildUpperBodyCastPoseOverlays, buildUpperBodyHitFlinchOverlays, buildArchetypeCombatStanceOverlays, evaluateTurnGroundingTrajectory, auditGlbWithThree, assertGlbAabbContract, parseBridgeCliArgs",
  ].join("\n");
  let parsed;
  try {
    parsed = parseBridgeCliArgs(process.argv.slice(2));
  } catch (err) {
    console.error(JSON.stringify({ ok: false, error: err?.message || String(err) }));
    process.exit(2);
  }
  if (parsed.help) {
    console.log(usageText);
    return;
  }
  if (parsed.selftest) {
    const out = runSelfTest();
    console.log(JSON.stringify(out, null, 2));
    return;
  }
  if (parsed.command === "audit-glb") {
    const { fs, path } = await loadNodeModules();
    const stat = fs.statSync(parsed.target);
    const files = stat.isDirectory()
      ? fs.readdirSync(parsed.target).filter((f) => f.toLowerCase().endsWith(".glb")).sort().map((f) => path.join(parsed.target, f))
      : [parsed.target];

    const reports = [];
    for (const f of files) {
      reports.push(await auditGlbWithThree(f, { threeDir: parsed.threeDir, threeModulePath: parsed.threeModulePath }));
    }
    const allOk = reports.every((r) => r.ok);
    console.log(JSON.stringify({ ok: allOk, count: reports.length, reports }, null, 2));
    if (!allOk) process.exit(1);
    return;
  }

  console.error(usageText);
  process.exit(2);
}

if (typeof process !== "undefined" && process.argv && process.argv[1]) {
  Promise.all([import("node:path"), import("node:url")]).then(([{ default: path }, { pathToFileURL }]) => {
    if (pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url) {
      main().catch((err) => {
        console.error(err?.stack || String(err));
        process.exit(1);
      });
    }
  });
}
