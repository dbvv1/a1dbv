#!/usr/bin/env node
/**
 * Game Track B — Zero-Dependency Offline GLB Binary Preflight Gate (S1-M1 / B23)
 *
 * Parses glTF 2.0 binary (.glb) JSON & BIN chunks directly in pure Node.js (no GPU,
 * no Blender, no npm packages required) to catch cross-repo 3D asset regressions:
 *  1) MikkTSpace TANGENT VEC4 coverage on normal-mapped / lit primitives
 *  2) Blender 4.5.16 LTS import boundaries (EXT_meshopt_compression, Draco)
 *  3) PBR material darkening & low-res embedded texture guards
 *  4) SkinnedMesh joint budget (<=128) & real BIN-chunk WEIGHTS_0 normalization
 *  5) AABB & conservative recommendedBoundingSphere (1.35x margin for skinned rigs)
 */

import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const GLB_MAGIC = 0x46546c67; // 'glTF'
const CHUNK_JSON = 0x4e4f534a; // 'JSON'
const CHUNK_BIN = 0x004e4942; // 'BIN\0'

const TYPE_COMPONENTS = {
  SCALAR: 1,
  VEC2: 2,
  VEC3: 3,
  VEC4: 4,
  MAT2: 4,
  MAT3: 9,
  MAT4: 16,
};

const COMPONENT_BYTES = {
  5120: 1, // BYTE
  5121: 1, // UNSIGNED_BYTE
  5122: 2, // SHORT
  5123: 2, // UNSIGNED_SHORT
  5125: 4, // UNSIGNED_INT
  5126: 4, // FLOAT
};

export function parseGlbBinary(input) {
  const buf = Buffer.isBuffer(input) ? input : Buffer.from(input);
  if (buf.byteLength < 20) {
    throw new Error(`GLB buffer too small (${buf.byteLength} bytes)`);
  }
  const magic = buf.readUInt32LE(0);
  const version = buf.readUInt32LE(4);
  const declaredLength = buf.readUInt32LE(8);
  if (magic !== GLB_MAGIC) {
    throw new Error(`Invalid GLB magic 0x${magic.toString(16)} (expected 0x46546c67)`);
  }
  if (version !== 2) {
    throw new Error(`Unsupported glTF version ${version} (expected 2)`);
  }
  if (declaredLength > buf.byteLength) {
    throw new Error(`Truncated GLB: header declares ${declaredLength} bytes, got ${buf.byteLength}`);
  }

  let offset = 12;
  let gltf = null;
  let binChunk = null;

  while (offset + 8 <= declaredLength) {
    const chunkLength = buf.readUInt32LE(offset);
    const chunkType = buf.readUInt32LE(offset + 4);
    const dataStart = offset + 8;
    const dataEnd = dataStart + chunkLength;
    if (dataEnd > declaredLength) {
      throw new Error(`GLB chunk exceeds declared length (${dataEnd} > ${declaredLength})`);
    }
    if (chunkType === CHUNK_JSON && gltf === null) {
      const jsonText = buf.subarray(dataStart, dataEnd).toString('utf8').replace(/\0+$/, '').trim();
      gltf = JSON.parse(jsonText);
    } else if (chunkType === CHUNK_BIN && binChunk === null) {
      binChunk = buf.subarray(dataStart, dataEnd);
    }
    offset = dataEnd;
  }

  if (!gltf || typeof gltf !== 'object') {
    throw new Error('GLB missing JSON chunk');
  }

  return {
    header: { magic, version, declaredLength },
    gltf,
    binChunk,
  };
}

function readComponent(view, byteOffset, componentType, normalized) {
  switch (componentType) {
    case 5126:
      return view.getFloat32(byteOffset, true);
    case 5121: {
      const v = view.getUint8(byteOffset);
      return normalized ? v / 255 : v;
    }
    case 5123: {
      const v = view.getUint16(byteOffset, true);
      return normalized ? v / 65535 : v;
    }
    case 5120: {
      const v = view.getInt8(byteOffset);
      return normalized ? Math.max(v / 127, -1) : v;
    }
    case 5122: {
      const v = view.getInt16(byteOffset, true);
      return normalized ? Math.max(v / 32767, -1) : v;
    }
    case 5125:
      return view.getUint32(byteOffset, true);
    default:
      return NaN;
  }
}

export function readAccessorValues(gltf, binChunk, accessorIndex, maxElements = 50000) {
  if (!binChunk || !Array.isArray(gltf.accessors) || !Array.isArray(gltf.bufferViews)) {
    return null;
  }
  const acc = gltf.accessors[accessorIndex];
  if (!acc || typeof acc.bufferView !== 'number') return null;
  const bv = gltf.bufferViews[acc.bufferView];
  if (!bv) return null;
  if (bv.extensions && bv.extensions.EXT_meshopt_compression) {
    return { skipped: 'EXT_meshopt_compression' };
  }

  const numComp = TYPE_COMPONENTS[acc.type];
  const compSize = COMPONENT_BYTES[acc.componentType];
  if (!numComp || !compSize) return null;

  const elemBytes = numComp * compSize;
  const stride = bv.byteStride || elemBytes;
  const baseOffset = (bv.byteOffset || 0) + (acc.byteOffset || 0);
  const count = Math.min(acc.count || 0, maxElements);
  if (baseOffset + (count > 0 ? (count - 1) * stride + elemBytes : 0) > binChunk.byteLength) {
    return null;
  }

  const view = new DataView(binChunk.buffer, binChunk.byteOffset, binChunk.byteLength);
  const out = new Float64Array(count * numComp);
  const normalized = Boolean(acc.normalized);
  for (let i = 0; i < count; i++) {
    const rowOff = baseOffset + i * stride;
    for (let c = 0; c < numComp; c++) {
      out[i * numComp + c] = readComponent(view, rowOff + c * compSize, acc.componentType, normalized);
    }
  }
  return { count, totalCount: acc.count || 0, numComp, values: out };
}

export function sniffImageDimensions(bytes) {
  if (!bytes || bytes.byteLength < 24) return null;
  // PNG: 89 50 4E 47 0D 0A 1A 0A + IHDR
  if (
    bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47 &&
    bytes[12] === 0x49 && bytes[13] === 0x48 && bytes[14] === 0x44 && bytes[15] === 0x52
  ) {
    return {
      format: 'png',
      lossless: true,
      width: bytes.readUInt32BE(16),
      height: bytes.readUInt32BE(20),
    };
  }
  // WebP (RFC 9649): 'RIFF' <size> 'WEBP' <VP8 |VP8L|VP8X>
  if (
    bytes.byteLength >= 30 &&
    bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46 &&
    bytes[8] === 0x57 && bytes[9] === 0x45 && bytes[10] === 0x42 && bytes[11] === 0x50
  ) {
    const fourcc = bytes.subarray(12, 16).toString('ascii');
    if (fourcc === 'VP8X') {
      const width = 1 + (bytes[24] | (bytes[25] << 8) | (bytes[26] << 16));
      const height = 1 + (bytes[27] | (bytes[28] << 8) | (bytes[29] << 16));
      // Scan subchunks after VP8X (10-byte payload at offset 20) to detect lossy VP8 vs lossless VP8L
      let off = 30;
      let hasLossyVp8 = false;
      let hasLosslessVp8l = false;
      while (off + 8 <= bytes.byteLength) {
        const tag = bytes.subarray(off, off + 4).toString('ascii');
        const sz = bytes.readUInt32LE(off + 4);
        if (tag === 'VP8 ') hasLossyVp8 = true;
        if (tag === 'VP8L') hasLosslessVp8l = true;
        off += 8 + sz + (sz & 1);
      }
      return {
        format: 'webp',
        webpChunk: 'VP8X',
        lossless: hasLosslessVp8l && !hasLossyVp8,
        width,
        height,
      };
    }
    if (fourcc === 'VP8L' && bytes[20] === 0x2f) {
      const b0 = bytes[21];
      const b1 = bytes[22];
      const b2 = bytes[23];
      const b3 = bytes[24];
      const width = 1 + (b0 | ((b1 & 0x3f) << 8));
      const height = 1 + (((b1 & 0xc0) >> 6) | (b2 << 2) | ((b3 & 0x0f) << 10));
      return { format: 'webp', webpChunk: 'VP8L', lossless: true, width, height };
    }
    if (fourcc === 'VP8 ' && bytes[23] === 0x9d && bytes[24] === 0x01 && bytes[25] === 0x2a) {
      const width = bytes.readUInt16LE(26) & 0x3fff;
      const height = bytes.readUInt16LE(28) & 0x3fff;
      return { format: 'webp', webpChunk: 'VP8 ', lossless: false, width, height };
    }
  }
  // JPEG: FF D8 ... SOF0..SOF3
  if (bytes[0] === 0xff && bytes[1] === 0xd8) {
    let off = 2;
    while (off + 9 < bytes.byteLength) {
      if (bytes[off] !== 0xff) {
        off++;
        continue;
      }
      const marker = bytes[off + 1];
      if (marker === 0xd9 || marker === 0xda) break;
      const segLen = bytes.readUInt16BE(off + 2);
      if (segLen < 2) break;
      if (
        (marker >= 0xc0 && marker <= 0xc3) ||
        (marker >= 0xc5 && marker <= 0xc7) ||
        (marker >= 0xc9 && marker <= 0xcb) ||
        (marker >= 0xcd && marker <= 0xcf)
      ) {
        return {
          format: 'jpeg',
          lossless: false,
          height: bytes.readUInt16BE(off + 5),
          width: bytes.readUInt16BE(off + 7),
        };
      }
      off += 2 + segLen;
    }
  }
  return null;
}

export function auditGlbBuffer(input, options = {}) {
  const {
    assetName = 'unnamed.glb',
    requireAllTangents = false,
    stylizedMode = false,
    maxUnmappedMetalness = 0.25,
    maxJointsPerSkin = 128,
    minTextureDim = 256,
    weightSumTolerance = 0.02,
    allowMeshopt = false,
    requireColor0 = false,
    minColor0LumaStd = 0.015,
    microPropMaxExtent = 0.5,
    microPropMaxTris = 250,
    failOnMicroPropBloat = false,
    heroViewmodel = false,
    maxGlbMiB = null,
  } = options;

  const errors = [];
  const warnings = [];
  const fileSizeMiB = Number(((input?.byteLength || 0) / (1024 * 1024)).toFixed(4));
  if (maxGlbMiB !== null && maxGlbMiB !== undefined) {
    const budgetMiB = Number(maxGlbMiB);
    if (!Number.isFinite(budgetMiB) || budgetMiB <= 0) {
      return {
        ok: false,
        assetName,
        byteLength: input?.byteLength || 0,
        errors: [{ code: 'invalid_max_glb_mib', message: `maxGlbMiB must be a positive finite number, got ${maxGlbMiB}` }],
        warnings: [],
        metrics: null,
      };
    }
    if (fileSizeMiB > budgetMiB) {
      errors.push({
        code: 'glb_file_size_budget_exceeded',
        fileSizeMiB,
        maxGlbMiB: budgetMiB,
        message: `${assetName} file size ${fileSizeMiB} MiB exceeds maxGlbMiB budget ${budgetMiB} MiB`,
      });
    }
  }
  let parsed;
  try {
    parsed = parseGlbBinary(input);
  } catch (err) {
    return {
      ok: false,
      assetName,
      byteLength: input?.byteLength || 0,
      errors: [{ code: 'invalid_glb_binary', message: err.message }],
      warnings: [],
      metrics: null,
    };
  }

  const { gltf, binChunk } = parsed;
  const extensionsUsed = Array.isArray(gltf.extensionsUsed) ? gltf.extensionsUsed : [];
  const extensionsRequired = Array.isArray(gltf.extensionsRequired) ? gltf.extensionsRequired : [];
  const hasMeshopt = extensionsUsed.includes('EXT_meshopt_compression') || extensionsRequired.includes('EXT_meshopt_compression');
  const hasDraco = extensionsUsed.includes('KHR_draco_mesh_compression') || extensionsRequired.includes('KHR_draco_mesh_compression');

  if (hasMeshopt) {
    const entry = {
      code: 'blender45_meshopt_import_blocked',
      message: 'EXT_meshopt_compression is unsupported by Blender 4.5.16 LTS glTF importer; audit pre-compression .glb or decompress before re-importing',
    };
    if (allowMeshopt) warnings.push(entry);
    else errors.push(entry);
  }
  if (hasDraco) {
    warnings.push({
      code: 'draco_compressed_buffers',
      message: 'KHR_draco_mesh_compression present; raw BIN vertex weight verification is skipped',
    });
  }

  const materials = Array.isArray(gltf.materials) ? gltf.materials : [];
  const meshes = Array.isArray(gltf.meshes) ? gltf.meshes : [];
  const skins = Array.isArray(gltf.skins) ? gltf.skins : [];
  const animations = Array.isArray(gltf.animations) ? gltf.animations : [];
  const images = Array.isArray(gltf.images) ? gltf.images : [];

  // 1. Primitives: MikkTSpace TANGENT VEC4 + AABB + Skinning weights
  let totalPrimitives = 0;
  let primitivesWithNormal = 0;
  let primitivesRequiringTangent = 0;
  let primitivesWithTangentVec4 = 0;
  let requiredPrimitivesWithTangentVec4 = 0;
  let skinnedPrimitives = 0;
  let weightVerticesSampled = 0;
  let unnormalizedWeightVertices = 0;
  let zeroWeightVertices = 0;
  let maxWeightSumDeviation = 0;
  let weightCheckSkippedCompressed = false;
  let primitivesWithColor0 = 0;
  let color0VerticesSampled = 0;
  let flatColor0Primitives = 0;
  let emissiveNeutralColor0Primitives = 0;
  let color0CheckSkippedCompressed = false;
  let color0MinLuma = Infinity;
  let color0MaxLuma = -Infinity;
  let color0MaxStd = 0;
  let totalTriangles = 0;
  let microPropPrimitives = 0;
  let microPropBloatPrimitives = 0;

  const aabbMin = [Infinity, Infinity, Infinity];
  const aabbMax = [-Infinity, -Infinity, -Infinity];
  let hasPositionBounds = false;
  let nonFiniteAttributeValues = 0;

  for (let mIdx = 0; mIdx < meshes.length; mIdx++) {
    const mesh = meshes[mIdx];
    const prims = Array.isArray(mesh.primitives) ? mesh.primitives : [];
    for (let pIdx = 0; pIdx < prims.length; pIdx++) {
      const prim = prims[pIdx];
      totalPrimitives++;
      const attrs = prim.attributes || {};

      // Binary float NaN/Infinity guard across geometry/shading/UV/skinning attributes (catches dUV=0 MikkTSpace NaN tangents before HalfFloat UnrealBloomPass corruption)
      if (!hasDraco && binChunk) {
        for (const attrKey of ['POSITION', 'NORMAL', 'TANGENT', 'TEXCOORD_0', 'COLOR_0', 'WEIGHTS_0']) {
          const accIdx = attrs[attrKey];
          if (typeof accIdx !== 'number') continue;
          const accMeta = gltf.accessors?.[accIdx];
          if (!accMeta || accMeta.componentType !== 5126) continue;
          const fData = readAccessorValues(gltf, binChunk, accIdx, 100000);
          if (!fData || fData.skipped || !fData.values) continue;
          let badCount = 0;
          for (let k = 0; k < fData.values.length; k++) {
            if (!Number.isFinite(fData.values[k])) badCount++;
          }
          if (badCount > 0) {
            nonFiniteAttributeValues += badCount;
            errors.push({
              code: 'non_finite_accessor_values',
              message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) attribute ${attrKey} contains ${badCount} NaN/Infinity float values (degenerate dUV=0 MikkTSpace tangent or broken export)`,
            });
          }
        }
      }
      const hasNormal = typeof attrs.NORMAL === 'number';
      if (hasNormal) primitivesWithNormal++;

      const mat = typeof prim.material === 'number' ? materials[prim.material] : null;
      const hasNormalTex = Boolean(mat && mat.normalTexture);
      const needsTangent = hasNormal && (requireAllTangents || hasNormalTex);
      if (needsTangent) primitivesRequiringTangent++;

      if (typeof attrs.TANGENT === 'number') {
        const tanAcc = gltf.accessors?.[attrs.TANGENT];
        if (tanAcc && tanAcc.type === 'VEC4') {
          primitivesWithTangentVec4++;
          if (needsTangent) requiredPrimitivesWithTangentVec4++;
        } else {
          errors.push({
            code: 'invalid_tangent_type',
            message: `mesh[${mIdx}].prim[${pIdx}] TANGENT accessor must be VEC4 (got ${tanAcc?.type || 'unknown'})`,
          });
        }
      } else if (needsTangent) {
        errors.push({
          code: 'missing_mikktspace_tangent',
          message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) uses normal map without MikkTSpace TANGENT VEC4`,
        });
      }

      // COLOR_0 vertex AO presence & non-flat luminance variance check
      if (typeof attrs.COLOR_0 === 'number') {
        const colAcc = gltf.accessors?.[attrs.COLOR_0];
        if (colAcc && (colAcc.type === 'VEC3' || colAcc.type === 'VEC4')) {
          primitivesWithColor0++;
          if (hasDraco) {
            color0CheckSkippedCompressed = true;
          } else {
            const cData = readAccessorValues(gltf, binChunk, attrs.COLOR_0, 50000);
            if (cData && cData.skipped) {
              color0CheckSkippedCompressed = true;
            } else if (cData && cData.count > 0 && cData.numComp >= 3) {
              color0VerticesSampled += cData.count;
              let sum = 0;
              let sumSq = 0;
              let pMin = Infinity;
              let pMax = -Infinity;
              for (let v = 0; v < cData.count; v++) {
                const base = v * cData.numComp;
                const luma = 0.2126 * cData.values[base] + 0.7152 * cData.values[base + 1] + 0.0722 * cData.values[base + 2];
                if (luma < pMin) pMin = luma;
                if (luma > pMax) pMax = luma;
                sum += luma;
                sumSq += luma * luma;
              }
              const mean = sum / cData.count;
              const variance = Math.max(0, sumSq / cData.count - mean * mean);
              const std = Math.sqrt(variance);
              if (pMin < color0MinLuma) color0MinLuma = pMin;
              if (pMax > color0MaxLuma) color0MaxLuma = pMax;
              if (std > color0MaxStd) color0MaxStd = std;
              if (cData.count >= 3 && std < minColor0LumaStd) {
                const matEmissiveFactor = Array.isArray(mat?.emissiveFactor) ? mat.emissiveFactor : null;
                const isEmissiveOrUnlitMat =
                  Boolean(matEmissiveFactor && matEmissiveFactor.some((v) => Number(v) > 0.05)) ||
                  Boolean(mat?.emissiveTexture) ||
                  Boolean(mat?.extensions?.KHR_materials_unlit);
                // Absorbs MOBA-Like R685: unlit/emissive sub-primitives intentionally stamped neutral-white
                // COLOR_0 ([1,1,1]) pass strict 100% primitive COLOR_0 coverage without darkening emissive cores.
                if (isEmissiveOrUnlitMat && pMin >= 0.95 && typeof attrs.COLOR_1 !== 'number') {
                  emissiveNeutralColor0Primitives++;
                } else {
                  flatColor0Primitives++;
                  const issue = {
                    code: 'flat_color0_vertex_ao',
                    message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) has near-flat COLOR_0 luminance (std=${std.toFixed(4)} < ${minColor0LumaStd}, range=[${pMin.toFixed(3)}, ${pMax.toFixed(3)}])`,
                  };
                  if (requireColor0) errors.push(issue);
                  else warnings.push(issue);
                  if (typeof attrs.COLOR_1 === 'number') {
                    // Blender 4.5 default export_vertex_color='MATERIAL' + export_attributes=True emits dummy white COLOR_0 and pushes real vertex colors/splat weights into COLOR_1 (Star-Rush-Reborn R599)
                    const shadowIssue = {
                      code: 'color0_shadowed_by_color1_export_bug',
                      message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) has flat COLOR_0 alongside COLOR_1; set active_color_index=0 and export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_attributes=False in Blender 4.5`,
                    };
                    if (requireColor0) errors.push(shadowIssue);
                    else warnings.push(shadowIssue);
                  }
                }
              }
            }
          }
        } else {
          errors.push({
            code: 'invalid_color0_type',
            message: `mesh[${mIdx}].prim[${pIdx}] COLOR_0 accessor must be VEC3 or VEC4 (got ${colAcc?.type || 'unknown'})`,
          });
        }
      } else if (requireColor0) {
        errors.push({
          code: 'missing_color0_vertex_ao',
          message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) missing required COLOR_0 vertex AO attribute`,
        });
      }

      // AABB from POSITION accessor min/max + micro-prop triangle bloat check (Star-Rush R523 SwiftShader guard)
      let primTris = 0;
      const primMode = typeof prim.mode === 'number' ? prim.mode : 4;
      if (primMode === 4) {
        if (typeof prim.indices === 'number') {
          const idxAcc = gltf.accessors?.[prim.indices];
          if (idxAcc && typeof idxAcc.count === 'number') primTris = Math.floor(idxAcc.count / 3);
        } else if (typeof attrs.POSITION === 'number') {
          const pAcc = gltf.accessors?.[attrs.POSITION];
          if (pAcc && typeof pAcc.count === 'number') primTris = Math.floor(pAcc.count / 3);
        }
      }
      totalTriangles += primTris;

      if (typeof attrs.POSITION === 'number') {
        const posAcc = gltf.accessors?.[attrs.POSITION];
        if (posAcc && Array.isArray(posAcc.min) && Array.isArray(posAcc.max) && posAcc.min.length >= 3 && posAcc.max.length >= 3) {
          for (let k = 0; k < 3; k++) {
            aabbMin[k] = Math.min(aabbMin[k], posAcc.min[k]);
            aabbMax[k] = Math.max(aabbMax[k], posAcc.max[k]);
          }
          hasPositionBounds = true;
          const dx = Math.abs(posAcc.max[0] - posAcc.min[0]);
          const dy = Math.abs(posAcc.max[1] - posAcc.min[1]);
          const dz = Math.abs(posAcc.max[2] - posAcc.min[2]);
          const primMaxExtent = Math.max(dx, dy, dz);
          if (!heroViewmodel && primMaxExtent > 0 && primMaxExtent <= microPropMaxExtent) {
            microPropPrimitives++;
            if (primTris > microPropMaxTris) {
              microPropBloatPrimitives++;
              const issue = {
                code: 'micro_prop_microbevel_bloat',
                message: `mesh[${mIdx}].prim[${pIdx}] (${mesh.name || 'unnamed'}) has ${primTris} tris within maxExtent=${primMaxExtent.toFixed(3)}m (> ${microPropMaxTris} tris for <=${microPropMaxExtent}m prop; strip micro-bevels to prevent SwiftShader/GLB bloat)`,
              };
              if (failOnMicroPropBloat) errors.push(issue);
              else warnings.push(issue);
            }
          }
        }
      }

      // Skinning attributes
      const hasJoints = typeof attrs.JOINTS_0 === 'number';
      const hasWeights = typeof attrs.WEIGHTS_0 === 'number';
      if (hasJoints || hasWeights) {
        skinnedPrimitives++;
        if (!hasJoints || !hasWeights) {
          errors.push({
            code: 'incomplete_skin_attributes',
            message: `mesh[${mIdx}].prim[${pIdx}] missing paired JOINTS_0 / WEIGHTS_0`,
          });
        } else if (!hasDraco) {
          const wData = readAccessorValues(gltf, binChunk, attrs.WEIGHTS_0);
          if (wData && wData.skipped) {
            weightCheckSkippedCompressed = true;
          } else if (wData && wData.numComp === 4) {
            weightVerticesSampled += wData.count;
            for (let v = 0; v < wData.count; v++) {
              const o = v * 4;
              const sum = wData.values[o] + wData.values[o + 1] + wData.values[o + 2] + wData.values[o + 3];
              const dev = Math.abs(sum - 1.0);
              if (dev > maxWeightSumDeviation) maxWeightSumDeviation = dev;
              if (sum <= 1e-4) zeroWeightVertices++;
              else if (dev > weightSumTolerance) unnormalizedWeightVertices++;
            }
          }
        }
      }
    }
  }

  if (zeroWeightVertices > 0) {
    errors.push({
      code: 'zero_weight_skin_vertices',
      message: `${zeroWeightVertices} skinned vertices have zero total weight (will collapse to origin)`,
    });
  }
  if (unnormalizedWeightVertices > 0) {
    errors.push({
      code: 'unnormalized_skin_weights',
      message: `${unnormalizedWeightVertices}/${weightVerticesSampled} skinned vertices deviate from weight sum 1.0 (maxDev=${maxWeightSumDeviation.toFixed(4)})`,
    });
  }

  // 2. Skins joint count budget
  let maxSkinJoints = 0;
  for (let sIdx = 0; sIdx < skins.length; sIdx++) {
    const jCount = Array.isArray(skins[sIdx].joints) ? skins[sIdx].joints.length : 0;
    if (jCount > maxSkinJoints) maxSkinJoints = jCount;
    if (jCount > maxJointsPerSkin) {
      errors.push({
        code: 'exceeds_webgl2_joint_budget',
        message: `skin[${sIdx}] has ${jCount} joints (> ${maxJointsPerSkin} WebGL2 uniform budget)`,
      });
    }
  }

  // 3. PBR Material & Darkening Guards
  let materialsWithOrmMap = 0;
  let materialsWithNormalMap = 0;
  for (let i = 0; i < materials.length; i++) {
    const mat = materials[i];
    const pbr = mat.pbrMetallicRoughness || {};
    const hasOrm = Boolean(pbr.metallicRoughnessTexture);
    if (hasOrm) materialsWithOrmMap++;
    if (mat.normalTexture) materialsWithNormalMap++;

    const metallic = typeof pbr.metallicFactor === 'number' ? pbr.metallicFactor : 1.0;
    const roughness = typeof pbr.roughnessFactor === 'number' ? pbr.roughnessFactor : 1.0;
    const baseColor = Array.isArray(pbr.baseColorFactor) ? pbr.baseColorFactor : [1, 1, 1, 1];
    const baseLuma = 0.2126 * baseColor[0] + 0.7152 * baseColor[1] + 0.0722 * baseColor[2];

    if (!hasOrm && stylizedMode && metallic > maxUnmappedMetalness) {
      errors.push({
        code: 'stylized_unmapped_high_metalness',
        message: `material[${i}] (${mat.name || 'unnamed'}) has metallicFactor=${metallic} without metallicRoughnessTexture (stylized diffuse darkening risk)`,
      });
    } else if (!hasOrm && metallic >= 0.95 && !pbr.baseColorTexture && baseLuma < 0.08) {
      warnings.push({
        code: 'dark_unmapped_conductor',
        message: `material[${i}] (${mat.name || 'unnamed'}) is near-black unmapped conductor (metallic=${metallic}, luma=${baseLuma.toFixed(3)})`,
      });
    } else if (!hasOrm && !pbr.baseColorTexture && metallic >= 0.85 && baseLuma < 0.04) {
      warnings.push({
        code: 'crushed_dark_metallic_albedo',
        message: `material[${i}] (${mat.name || 'unnamed'}) has crushed dark metallic albedo (metallic=${metallic}, linearLuma=${baseLuma.toFixed(3)} < 0.04 / ~sRGB 56; lift sRGB>=56 or metal<=0.78 to avoid ACES p5 crush)`,
      });
    }

    if (!hasOrm && roughness < 0.04) {
      warnings.push({
        code: 'mirror_roughness_clamp',
        message: `material[${i}] (${mat.name || 'unnamed'}) has roughnessFactor=${roughness} (< 0.04) without roughness map`,
      });
    }
  }

  // 4. Embedded Image Resolution & Data-Map Lossy WebP Audit
  const dataMapImageIndices = new Set();
  const textures = Array.isArray(gltf.textures) ? gltf.textures : [];
  const resolveTexImg = (texInfo) => {
    if (!texInfo || typeof texInfo.index !== 'number') return null;
    const t = textures[texInfo.index];
    if (!t) return null;
    if (typeof t.source === 'number') return t.source;
    if (typeof t.extensions?.EXT_texture_webp?.source === 'number') return t.extensions.EXT_texture_webp.source;
    return null;
  };
  for (const mat of materials) {
    const nImg = resolveTexImg(mat.normalTexture);
    if (nImg !== null) dataMapImageIndices.add(nImg);
    const ormImg = resolveTexImg(mat.pbrMetallicRoughness?.metallicRoughnessTexture);
    if (ormImg !== null) dataMapImageIndices.add(ormImg);
  }

  const embeddedImages = [];
  for (let i = 0; i < images.length; i++) {
    const img = images[i];
    if (typeof img.bufferView === 'number' && binChunk && gltf.bufferViews?.[img.bufferView]) {
      const bv = gltf.bufferViews[img.bufferView];
      if (bv.extensions?.EXT_meshopt_compression) continue;
      const start = bv.byteOffset || 0;
      const end = start + (bv.byteLength || 0);
      if (end <= binChunk.byteLength) {
        const imgSlice = binChunk.subarray(start, end);
        const dims = sniffImageDimensions(imgSlice);
        if (dims) {
          const sha256 = crypto.createHash('sha256').update(imgSlice).digest('hex').slice(0, 16);
          embeddedImages.push({
            index: i,
            name: img.name || `image_${i}`,
            byteLength: imgSlice.byteLength,
            sha256,
            ...dims,
          });
          if (Math.min(dims.width, dims.height) < minTextureDim) {
            warnings.push({
              code: 'low_res_embedded_texture',
              message: `image[${i}] (${img.name || 'unnamed'}) is ${dims.width}x${dims.height} (< ${minTextureDim}px floor)`,
            });
          }
          if (dims.format === 'webp' && dims.lossless === false && dataMapImageIndices.has(i)) {
            warnings.push({
              code: 'lossy_webp_data_texture',
              message: `image[${i}] (${img.name || 'unnamed'}) uses lossy WebP (${dims.webpChunk}) on normal/ORM data slot; use VP8L lossless or PNG/UASTC`,
            });
          }
        }
      }
    }
  }

  // 5. Turn-in-place animation channel audit (catches rigid turntable spin & hip/ankle floor sink by default on --file)
  const nodes = Array.isArray(gltf.nodes) ? gltf.nodes : [];
  const hasHumanoidLegNodes = nodes.some((n) => /(leg|shin|calf|knee)/i.test(n?.name || '') && !/up/i.test(n?.name || ''));
  const turnAudit = [];
  if (!hasDraco && binChunk && animations.length > 0) {
    const quatDeltaDeg = (qData) => {
      if (!qData || qData.numComp !== 4 || qData.count < 2) return 0;
      const q0x = qData.values[0], q0y = qData.values[1], q0z = qData.values[2], q0w = qData.values[3];
      let maxDeg = 0;
      for (let i = 1; i < qData.count; i++) {
        const o = i * 4;
        const dot = Math.abs(q0x * qData.values[o] + q0y * qData.values[o + 1] + q0z * qData.values[o + 2] + q0w * qData.values[o + 3]);
        const deg = (2 * Math.acos(Math.min(1, dot)) * 180) / Math.PI;
        if (deg > maxDeg) maxDeg = deg;
      }
      return maxDeg;
    };
    for (const anim of animations) {
      const animName = anim?.name || 'unnamed_anim';
      const channels = Array.isArray(anim?.channels) ? anim.channels : [];
      const samplers = Array.isArray(anim?.samplers) ? anim.samplers : [];
      let hipsRotDeg = 0;
      let hipHorizShiftM = 0;
      let hipVertDropM = 0;
      let hipVertRiseM = 0;
      let maxKneeFlexDeg = 0;
      let hasLegRot = false;
      for (const ch of channels) {
        const nodeName = nodes[ch?.target?.node]?.name || '';
        const targetPath = ch?.target?.path || '';
        const sampler = samplers[ch?.sampler];
        if (!sampler || typeof sampler.output !== 'number') continue;
        if (/^(?:(?:mixamorig\d*|bip\d+|valvebiped|def|org|mch|armature|rig|skel)[_:\-.]*)?(?:hips|pelvis|root)$/i.test(nodeName)) {
          if (targetPath === 'rotation') {
            const qData = readAccessorValues(gltf, binChunk, sampler.output);
            hipsRotDeg = Math.max(hipsRotDeg, quatDeltaDeg(qData));
          } else if (targetPath === 'translation') {
            const tData = readAccessorValues(gltf, binChunk, sampler.output);
            if (tData && tData.numComp === 3 && tData.count >= 2) {
              const x0 = tData.values[0], y0 = tData.values[1], z0 = tData.values[2];
              for (let i = 1; i < tData.count; i++) {
                const o = i * 3;
                const hShift = Math.hypot(tData.values[o] - x0, tData.values[o + 2] - z0);
                if (hShift > hipHorizShiftM) hipHorizShiftM = hShift;
                const vDrop = y0 - tData.values[o + 1];
                if (vDrop > hipVertDropM) hipVertDropM = vDrop;
                const vRise = tData.values[o + 1] - y0;
                if (vRise > hipVertRiseM) hipVertRiseM = vRise;
              }
            }
          }
        } else if (/(leg|shin|calf|knee)/i.test(nodeName) && !/up/i.test(nodeName) && targetPath === 'rotation') {
          const qData = readAccessorValues(gltf, binChunk, sampler.output);
          if (qData && qData.numComp === 4 && qData.count >= 2) {
            hasLegRot = true;
            maxKneeFlexDeg = Math.max(maxKneeFlexDeg, quatDeltaDeg(qData));
          }
        }
      }
      const isTurnClip = /turn/i.test(animName) || hipsRotDeg >= 45;
      if (isTurnClip && hipsRotDeg >= 10) {
        const rec = {
          name: animName,
          maxRotDeg: Number(hipsRotDeg.toFixed(2)),
          hipHorizontalShiftM: Number(hipHorizShiftM.toFixed(4)),
          hipVerticalDropM: Number(hipVertDropM.toFixed(4)),
          hipVerticalRiseM: Number(hipVertRiseM.toFixed(4)),
          maxKneeFlexDeg: Number(maxKneeFlexDeg.toFixed(2)),
        };
        turnAudit.push(rec);
        if (hipsRotDeg >= 45 && hipHorizShiftM < 0.015) {
          errors.push({
            code: 'robotic_turntable_no_weight_shift',
            message: `animation "${animName}" rotates Hips ${rec.maxRotDeg}deg with near-zero horizontal weight shift (${rec.hipHorizontalShiftM}m < 0.015m)`,
          });
        }
        if (hipsRotDeg >= 45 && (hasLegRot || hasHumanoidLegNodes) && maxKneeFlexDeg < 8.0) {
          errors.push({
            code: 'robotic_turntable_no_knee_flex',
            message: `animation "${animName}" rotates Hips ${rec.maxRotDeg}deg with stiff knees (${rec.maxKneeFlexDeg}deg < 8.0deg)`,
          });
        }
        if (hipVertDropM > 0.045) {
          errors.push({
            code: 'turn_hip_floor_sink',
            message: `animation "${animName}" drops Hips vertically by ${rec.hipVerticalDropM}m (> 0.045m grounding limit)`,
          });
        }
        if (hipVertRiseM > 0.045) {
          errors.push({
            code: 'turn_hip_floor_float',
            message: `animation "${animName}" lifts Hips vertically by ${rec.hipVerticalRiseM}m (> 0.045m grounding limit)`,
          });
        }
      }
    }
  }

  // 6. AABB & Recommended Conservative Bounding Sphere
  let aabb = null;
  let recommendedBoundingSphere = null;
  if (hasPositionBounds) {
    const size = [
      aabbMax[0] - aabbMin[0],
      aabbMax[1] - aabbMin[1],
      aabbMax[2] - aabbMin[2],
    ];
    const center = [
      (aabbMin[0] + aabbMax[0]) * 0.5,
      (aabbMin[1] + aabbMax[1]) * 0.5,
      (aabbMin[2] + aabbMax[2]) * 0.5,
    ];
    const baseRadius = 0.5 * Math.hypot(size[0], size[1], size[2]);
    const isSkinned = skins.length > 0 || skinnedPrimitives > 0;
    const margin = isSkinned ? 1.35 : 1.05;
    aabb = { min: aabbMin, max: aabbMax, size, center };
    recommendedBoundingSphere = {
      center: center.map((v) => Number(v.toFixed(4))),
      baseRadius: Number(baseRadius.toFixed(4)),
      margin,
      radius: Number((baseRadius * margin).toFixed(4)),
    };
  }

  const tangentCoverageRatio =
    primitivesRequiringTangent > 0
      ? Number((requiredPrimitivesWithTangentVec4 / primitivesRequiringTangent).toFixed(4))
      : 1;

  const skippedMeshoptAttributes = [];
  if (color0CheckSkippedCompressed) skippedMeshoptAttributes.push('COLOR_0');
  if (weightCheckSkippedCompressed) skippedMeshoptAttributes.push('WEIGHTS_0');
  const preCompressionAuditRecommended = skippedMeshoptAttributes.length > 0;
  if (preCompressionAuditRecommended) {
    warnings.push({
      code: 'meshopt_attribute_sampling_skipped',
      message: `EXT_meshopt_compression skipped binary sampling on ${skippedMeshoptAttributes.join(', ')}; run preflight post-Blender-export and pre-meshopt-compression to verify AO flatness and skin weight sums`,
    });
  }

  return {
    ok: errors.length === 0,
    assetName,
    byteLength: input.byteLength,
    errors,
    warnings,
    metrics: {
      fileSizeMiB,
      meshes: meshes.length,
      totalPrimitives,
      totalTriangles,
      microPropPrimitives,
      microPropBloatPrimitives,
      primitivesWithNormal,
      primitivesRequiringTangent,
      primitivesWithTangentVec4,
      tangentCoverageRatio,
      primitivesWithColor0,
      color0CoverageRatio: totalPrimitives > 0 ? Number((primitivesWithColor0 / totalPrimitives).toFixed(4)) : 1,
      flatColor0Primitives,
      emissiveNeutralColor0Primitives,
      color0VerticesSampled,
      color0MinLuma: Number.isFinite(color0MinLuma) ? Number(color0MinLuma.toFixed(4)) : null,
      color0MaxLuma: Number.isFinite(color0MaxLuma) ? Number(color0MaxLuma.toFixed(4)) : null,
      color0MaxStd: color0VerticesSampled > 0 ? Number(color0MaxStd.toFixed(4)) : null,
      color0CheckSkippedCompressed,
      preCompressionAuditRecommended,
      microPropBloatSkippedHeroViewmodel: Boolean(heroViewmodel),
      turnAudit,
      materials: materials.length,
      materialsWithOrmMap,
      materialsWithNormalMap,
      skins: skins.length,
      maxSkinJoints,
      animations: animations.length,
      skinnedPrimitives,
      weightVerticesSampled,
      unnormalizedWeightVertices,
      zeroWeightVertices,
      nonFiniteAttributeValues,
      maxWeightSumDeviation: Number(maxWeightSumDeviation.toFixed(6)),
      weightCheckSkippedCompressed,
      extensionsUsed,
      embeddedImagesCount: embeddedImages.length,
      embeddedImages,
      minEmbeddedImageDim:
        embeddedImages.length > 0
          ? Math.min(...embeddedImages.map((im) => Math.min(im.width, im.height)))
          : null,
      aabb,
      recommendedBoundingSphere,
    },
  };
}

export function auditGlbFile(filePath, options = {}) {
  const buf = fs.readFileSync(filePath);
  return auditGlbBuffer(buf, { ...options, assetName: path.basename(filePath) });
}

function collectGlbFiles(dirPath, recursive = false, maxDepth = 5, depth = 0, out = []) {
  if (depth > maxDepth || !fs.existsSync(dirPath)) return out;
  const entries = fs.readdirSync(dirPath, { withFileTypes: true });
  for (const e of entries) {
    if (e.name === 'node_modules' || e.name === '.git' || e.name === 'dist' || e.name === 'web-dist') continue;
    const full = path.join(dirPath, e.name);
    if (e.isDirectory() && recursive) {
      collectGlbFiles(full, true, maxDepth, depth + 1, out);
    } else if (e.isFile() && e.name.toLowerCase().endsWith('.glb')) {
      out.push(full);
    }
  }
  return out;
}

export function auditCrossGlbDuplicateImages(results) {
  const byHash = new Map();
  for (const r of results || []) {
    const imgs = r?.metrics?.embeddedImages || [];
    for (const im of imgs) {
      if (!im.sha256 || !im.byteLength) continue;
      if (!byHash.has(im.sha256)) {
        byHash.set(im.sha256, { sha256: im.sha256, byteLength: im.byteLength, refs: [] });
      }
      byHash.get(im.sha256).refs.push(`${r.assetName}#${im.name}`);
    }
  }
  const duplicateGroups = [];
  let wastedDuplicateImageBytes = 0;
  for (const group of byHash.values()) {
    if (group.refs.length > 1) {
      const wasted = group.byteLength * (group.refs.length - 1);
      wastedDuplicateImageBytes += wasted;
      duplicateGroups.push({
        sha256: group.sha256,
        byteLength: group.byteLength,
        copies: group.refs.length,
        wastedBytes: wasted,
        refs: group.refs,
      });
    }
  }
  duplicateGroups.sort((a, b) => b.wastedBytes - a.wastedBytes);
  return {
    ok: duplicateGroups.length === 0,
    wastedDuplicateImageBytes,
    duplicateGroupCount: duplicateGroups.length,
    duplicateGroups,
  };
}

export function auditGlbDirectory(dirPath, options = {}) {
  const { recursive = false } = options;
  const glbFiles = collectGlbFiles(dirPath, recursive).sort();
  const results = glbFiles.map((fp) => auditGlbFile(fp, options));
  const passed = results.filter((r) => r.ok).length;
  const errorCounts = {};
  const warningCounts = {};
  const extensionCounts = {};
  const preCompressionAssets = [];
  let aggTotalPrimitives = 0;
  let aggTotalTriangles = 0;
  let aggTotalByteLength = 0;
  let aggTangentVec4 = 0;
  let aggColor0 = 0;
  let aggFlatColor0 = 0;
  for (const r of results) {
    for (const e of r.errors) errorCounts[e.code] = (errorCounts[e.code] || 0) + 1;
    for (const w of r.warnings) warningCounts[w.code] = (warningCounts[w.code] || 0) + 1;
    for (const ext of r.metrics?.extensionsUsed || []) {
      extensionCounts[ext] = (extensionCounts[ext] || 0) + 1;
    }
    if (r.metrics?.preCompressionAuditRecommended) {
      const rel = r.filePath ? path.relative(dirPath, r.filePath).replace(/\\/g, '/') : r.assetName;
      preCompressionAssets.push(rel || r.assetName);
    }
    aggTotalPrimitives += Number(r.metrics?.totalPrimitives || 0);
    aggTotalTriangles += Number(r.metrics?.totalTriangles || 0);
    aggTotalByteLength += Number(r.byteLength || 0);
    aggTangentVec4 += Number(r.metrics?.primitivesWithTangentVec4 || 0);
    aggColor0 += Number(r.metrics?.primitivesWithColor0 || 0);
    aggFlatColor0 += Number(r.metrics?.flatColor0Primitives || 0);
  }
  const attributeCoverage = {
    totalPrimitives: aggTotalPrimitives,
    totalTriangles: aggTotalTriangles,
    totalByteLength: aggTotalByteLength,
    totalMiB: Number((aggTotalByteLength / (1024 * 1024)).toFixed(4)),
    primitivesWithTangentVec4: aggTangentVec4,
    primitivesWithColor0: aggColor0,
    flatColor0Primitives: aggFlatColor0,
    tangentCoverageRatio:
      aggTotalPrimitives > 0 ? Number((aggTangentVec4 / aggTotalPrimitives).toFixed(4)) : 1,
    color0CoverageRatio:
      aggTotalPrimitives > 0 ? Number((aggColor0 / aggTotalPrimitives).toFixed(4)) : 1,
    fullTangentAndColor0:
      aggTotalPrimitives > 0 &&
      aggTangentVec4 === aggTotalPrimitives &&
      aggColor0 === aggTotalPrimitives &&
      aggFlatColor0 === 0,
  };
  const crossGlbDuplicates = auditCrossGlbDuplicateImages(results);
  const skinnedActors = [];
  for (const r of results) {
    const sz = r?.metrics?.aabb?.size;
    if (
      r?.metrics?.skins > 0 &&
      Array.isArray(sz) &&
      sz.length === 3 &&
      sz.every((v) => Number.isFinite(v) && v > 0)
    ) {
      skinnedActors.push({
        name: r.assetName,
        spanXYZ: sz,
        primitiveCount: Number(r.metrics.totalPrimitives || 1),
        fileSizeMiB: Number(((r.byteLength || 0) / (1024 * 1024)).toFixed(4)),
      });
    }
  }
  const rosterSilhouetteLadder =
    skinnedActors.length >= 2
      ? { applicable: true, ...auditRosterSilhouetteLadder(skinnedActors, options.rosterSilhouetteOpts || {}) }
      : { applicable: false, actorCount: skinnedActors.length };
  let overheadBarClearance = { applicable: false, checkedActors: 0 };
  if (options.overheadVisualHeights && typeof options.overheadVisualHeights === 'object') {
    const clearanceEntries = [];
    for (const r of results) {
      const cfg = options.overheadVisualHeights[r.assetName];
      const sz = r?.metrics?.aabb?.size;
      if (cfg !== undefined && cfg !== null && Array.isArray(sz) && sz.length === 3 && Number.isFinite(sz[1]) && sz[1] > 0) {
        const visualHeight = typeof cfg === 'number' ? cfg : Number(cfg.visualHeight);
        const scaleY = typeof cfg === 'object' && cfg.scaleY !== undefined ? Number(cfg.scaleY) : 1;
        clearanceEntries.push({
          name: r.assetName,
          aabbSpanY: sz[1],
          scaleY,
          visualHeight,
        });
      }
    }
    if (clearanceEntries.length > 0) {
      overheadBarClearance = {
        applicable: true,
        ...auditGlbOverheadClearance(clearanceEntries, options.overheadClearanceOpts || {}),
      };
    }
  }
  return {
    ok: results.length > 0 && passed === results.length,
    totalFiles: results.length,
    passed,
    failed: results.length - passed,
    preCompressionAuditRecommendedCount: preCompressionAssets.length,
    preCompressionAssets,
    errorCounts,
    warningCounts,
    extensionCounts,
    crossGlbDuplicates: {
      ok: crossGlbDuplicates.ok,
      wastedDuplicateImageBytes: crossGlbDuplicates.wastedDuplicateImageBytes,
      duplicateGroupCount: crossGlbDuplicates.duplicateGroupCount,
    },
    attributeCoverage,
    rosterSilhouetteLadder,
    overheadBarClearance,
    results,
  };
}

/**
 * Audit skinned-actor triangle budget under software WebGL (SwiftShader) + shadow pass.
 * Absorbs FPS-LIke R634: 10 skinned operators x 23,556 tris x 2 (shadow pass) = 471,120
 * effective skinned tris/frame caused 1683ms active rAF frames on SwiftShader, starving a
 * 230ms keypress smoke test even after fixing shader-recompile storms.
 */
export function auditSwiftShaderSkinnedTriBudget(opts = {}) {
  const actorCount = Number(opts?.actorCount);
  const trisPerActor = Number(opts?.trisPerActor);
  const shadowPassMultiplier =
    opts?.shadowPassMultiplier === undefined ? 2 : Number(opts.shadowPassMultiplier);
  const singlePassMode = Number.isFinite(shadowPassMultiplier) && shadowPassMultiplier <= 1;
  // Absorbs FPS-LIke R649: even with software-GL shadow maps disabled (shadowPassMultiplier=1),
  // 9 x 18,560 = 167,040 single-pass skinned tris still hit a 649.9ms SwiftShader spike inside a
  // 230ms keyboard hold; tighten default single-pass ceiling to 150,000 (<=16.5k tris/op @ 9 actors).
  const defaultMaxEffectiveTris = singlePassMode ? 150000 : 280000;
  const maxEffectiveSkinnedTris =
    opts?.maxEffectiveSkinnedTris === undefined ? defaultMaxEffectiveTris : Number(opts.maxEffectiveSkinnedTris);
  const holdMs = opts?.holdMs === undefined ? 230 : Number(opts.holdMs);
  const estimatedMsPer100kTris =
    opts?.estimatedMsPer100kTris === undefined ? 350 : Number(opts.estimatedMsPer100kTris);

  if (
    !Number.isFinite(actorCount) ||
    actorCount <= 0 ||
    !Number.isFinite(trisPerActor) ||
    trisPerActor <= 0 ||
    !Number.isFinite(shadowPassMultiplier) ||
    shadowPassMultiplier <= 0 ||
    !Number.isFinite(maxEffectiveSkinnedTris) ||
    maxEffectiveSkinnedTris <= 0
  ) {
    return {
      ok: false,
      error: 'invalid_skinned_tri_budget_input',
      warnings: [{ code: 'invalid_skinned_tri_budget_input', message: 'actorCount, trisPerActor, shadowPassMultiplier, and maxEffectiveSkinnedTris must be positive numbers.' }],
    };
  }

  const effectiveSkinnedTris = Math.round(actorCount * trisPerActor * shadowPassMultiplier);
  const maxTrisPerActor = Math.floor(maxEffectiveSkinnedTris / (actorCount * shadowPassMultiplier));
  const budgetRatio = Number((effectiveSkinnedTris / maxEffectiveSkinnedTris).toFixed(4));
  const overBudget = effectiveSkinnedTris > maxEffectiveSkinnedTris;
  const estimatedSwiftShaderFrameMs =
    Number.isFinite(estimatedMsPer100kTris) && estimatedMsPer100kTris > 0
      ? Math.round((effectiveSkinnedTris / 100000) * estimatedMsPer100kTris)
      : null;
  const inputHoldStarvationRisk =
    estimatedSwiftShaderFrameMs !== null && Number.isFinite(holdMs) && holdMs > 0 && estimatedSwiftShaderFrameMs >= holdMs;

  const warnings = [];
  if (overBudget) {
    warnings.push({
      code: 'swiftshader_skinned_tri_budget_exceeded',
      message: `${actorCount} skinned actors x ${trisPerActor} tris x ${shadowPassMultiplier} = ${effectiveSkinnedTris} effective skinned tris exceeds SwiftShader budget ${maxEffectiveSkinnedTris}; trim to <=${maxTrisPerActor} tris/actor.`,
    });
  }
  if (inputHoldStarvationRisk) {
    warnings.push({
      code: 'swiftshader_input_hold_starvation_risk',
      message: `Estimated SwiftShader frame (${estimatedSwiftShaderFrameMs}ms) >= input hold window (${holdMs}ms).`,
    });
  }

  return {
    ok: !overBudget,
    overBudget,
    singlePassMode,
    actorCount,
    trisPerActor,
    shadowPassMultiplier,
    maxEffectiveSkinnedTris,
    effectiveSkinnedTris,
    maxTrisPerActor,
    budgetRatio,
    estimatedSwiftShaderFrameMs,
    inputHoldStarvationRisk,
    warnings,
  };
}

/**
 * Audit high-instance modular roadside/architectural trim meshes, poles/signs, and hero/prop
 * bevel segments for triangle bloat.
 * - Absorbs Star-Rush-Reborn R636: removing bevel_width=0 on 4 high-instance trim meshes
 *   (Guardrail 531x, Curb 296x, StoneWall 116x, Sidewalk 62x) cut 453,694 world tris (-29.6%)
 *   and sped up SwiftShader smoke by -5.32s with +0 DC.
 * - Absorbs Star-Rush-Reborn R638: eliminating default bevel_segments=2 on 6 buildings/boats/props
 *   (Cafe_Seaside_A 9378->4340t, Pavilion_Overlook_A 4394->2028t) & bevel_width=0 on 3 poles/signs
 *   (Streetlight_Coastal 1472->464t, Chevron_Sign 1444->304t) cut s1-architecture.glb -952 KB
 *   (4.71->3.80 MiB) and static world tris to 848,646 (-44.6% vs R635), keeping all 5 shots <2.0M
 *   tris and 4346 frames at 60 FPS (max 16.8ms, 0 spikes).
 * - Absorbs FPS-LIke R639: smart bevel LOD (eff_segs=1 for slender parts with min(sx,sy,sz)<0.22m)
 *   shrank courtyard_arch_kit.glb 1,555.56->1,248.12 kB (-307 kB) while adding a belfry landmark.
 */
export function auditInstancedTrimTriangleBudget(entries, opts = {}) {
  if (!Array.isArray(entries) || entries.length === 0) {
    return {
      ok: false,
      error: 'invalid_instanced_trim_input',
      warnings: [{ code: 'invalid_instanced_trim_input', message: 'entries must be a non-empty array of { name, instanceCount, trisPerInstance }.' }],
    };
  }
  const highInstanceThreshold =
    opts?.highInstanceThreshold === undefined ? 50 : Number(opts.highInstanceThreshold);
  const maxTrisPerHighInstanceTrim =
    opts?.maxTrisPerHighInstanceTrim === undefined ? 200 : Number(opts.maxTrisPerHighInstanceTrim);
  const maxTotalInstancedTris =
    opts?.maxTotalInstancedTris === undefined ? 1200000 : Number(opts.maxTotalInstancedTris);
  const maxBevelSegments =
    opts?.maxBevelSegments === undefined ? 1 : Number(opts.maxBevelSegments);
  const maxTrisPerPole =
    opts?.maxTrisPerPole === undefined ? 500 : Number(opts.maxTrisPerPole);
  const slenderBevelLodMinAxisM =
    opts?.slenderBevelLodMinAxisM === undefined ? 0.22 : Number(opts.slenderBevelLodMinAxisM);

  if (
    !Number.isFinite(highInstanceThreshold) ||
    highInstanceThreshold <= 0 ||
    !Number.isFinite(maxTrisPerHighInstanceTrim) ||
    maxTrisPerHighInstanceTrim <= 0 ||
    !Number.isFinite(maxTotalInstancedTris) ||
    maxTotalInstancedTris <= 0 ||
    !Number.isFinite(maxBevelSegments) ||
    maxBevelSegments < 0 ||
    !Number.isFinite(maxTrisPerPole) ||
    maxTrisPerPole <= 0 ||
    !Number.isFinite(slenderBevelLodMinAxisM) ||
    slenderBevelLodMinAxisM < 0
  ) {
    return {
      ok: false,
      error: 'invalid_instanced_trim_input',
      warnings: [{ code: 'invalid_instanced_trim_input', message: 'Budget thresholds must be positive finite numbers (maxBevelSegments >= 0, slenderBevelLodMinAxisM >= 0).' }],
    };
  }

  const VALID_PROP_CLASSES = new Set(['trim', 'pole', 'building', 'prop', 'gantry', 'street_prop']);
  let totalInstancedTris = 0;
  let potentialSavingsTris = 0;
  const offenders = [];
  const warnings = [];

  for (const raw of entries) {
    const name = String(raw?.name || '').trim();
    const instanceCount = Number(raw?.instanceCount);
    const trisPerInstance = Number(raw?.trisPerInstance);
    const propClass = raw?.propClass === undefined ? 'trim' : String(raw.propClass).trim();
    const hasBevelSegs = raw?.bevelSegments !== undefined && raw?.bevelSegments !== null;
    const bevelSegments = hasBevelSegs ? Number(raw.bevelSegments) : null;
    const hasMinAxis = raw?.minAxisExtentM !== undefined && raw?.minAxisExtentM !== null;
    const minAxisExtentM = hasMinAxis ? Number(raw.minAxisExtentM) : null;
    if (
      !name ||
      !Number.isFinite(instanceCount) ||
      instanceCount <= 0 ||
      !Number.isFinite(trisPerInstance) ||
      trisPerInstance <= 0 ||
      !VALID_PROP_CLASSES.has(propClass) ||
      (hasBevelSegs && (!Number.isInteger(bevelSegments) || bevelSegments < 0)) ||
      (hasMinAxis && (!Number.isFinite(minAxisExtentM) || minAxisExtentM <= 0))
    ) {
      return {
        ok: false,
        error: 'invalid_instanced_trim_input',
        warnings: [{ code: 'invalid_instanced_trim_input', message: `Invalid trim entry: ${JSON.stringify(raw)}` }],
      };
    }
    const subtotal = Math.round(instanceCount * trisPerInstance);
    totalInstancedTris += subtotal;
    let flagged = false;
    let entrySavings = 0;
    const entryReasons = [];

    if (propClass === 'trim' && instanceCount >= highInstanceThreshold && trisPerInstance > maxTrisPerHighInstanceTrim) {
      const savings = Math.round(instanceCount * (trisPerInstance - maxTrisPerHighInstanceTrim));
      entrySavings = Math.max(entrySavings, savings);
      flagged = true;
      entryReasons.push('instanced_trim_bevel_bloat');
      warnings.push({
        code: 'instanced_trim_bevel_bloat',
        message: `${name} (${instanceCount}x @ ${trisPerInstance} tris = ${subtotal}) exceeds ${maxTrisPerHighInstanceTrim} tris/inst high-instance trim ceiling; remove micro-bevel to save ~${savings} tris.`,
      });
    }
    if (propClass === 'pole' && trisPerInstance > maxTrisPerPole) {
      const savings = Math.round(instanceCount * (trisPerInstance - maxTrisPerPole));
      entrySavings = Math.max(entrySavings, savings);
      flagged = true;
      entryReasons.push('pole_sign_bevel_bloat');
      warnings.push({
        code: 'pole_sign_bevel_bloat',
        message: `${name} (pole/sign ${instanceCount}x @ ${trisPerInstance} tris) exceeds ${maxTrisPerPole} tris/inst ceiling; set bevel_width=0 to save ~${savings} tris.`,
      });
    }
    if ((propClass === 'gantry' || propClass === 'street_prop') && hasBevelSegs && bevelSegments > 0) {
      const savings = Math.round(subtotal * 0.3);
      entrySavings = Math.max(entrySavings, savings);
      flagged = true;
      entryReasons.push('gantry_street_prop_bevel_bloat');
      warnings.push({
        code: 'gantry_street_prop_bevel_bloat',
        message: `${name} (${propClass} ${instanceCount}x @ ${trisPerInstance} tris, bevel_segments=${bevelSegments} > 0) bloats GLB on truss/street props; make bevel-free (bevel_segments=0) while preserving hero building bevels to save ~${savings} tris (Star-Rush-Reborn R655).`,
      });
    }
    const slenderBlot =
      hasMinAxis &&
      hasBevelSegs &&
      slenderBevelLodMinAxisM > 0 &&
      minAxisExtentM < slenderBevelLodMinAxisM &&
      bevelSegments > 1;
    if (slenderBlot) {
      const savings = Math.round(subtotal * 0.35);
      entrySavings = Math.max(entrySavings, savings);
      flagged = true;
      entryReasons.push('slender_part_bevel_lod_bloat');
      warnings.push({
        code: 'slender_part_bevel_lod_bloat',
        message: `${name} (minAxis=${minAxisExtentM.toFixed(3)}m < ${slenderBevelLodMinAxisM}m, bevel_segments=${bevelSegments} > 1) bloats GLB on slender geometry; clamp to eff_segs=1 to save ~${savings} tris (FPS-LIke R639).`,
      });
    } else if (hasBevelSegs && bevelSegments > maxBevelSegments) {
      const savings = Math.round(subtotal * 0.45);
      entrySavings = Math.max(entrySavings, savings);
      flagged = true;
      entryReasons.push('default_bevel_segments_bloat');
      warnings.push({
        code: 'default_bevel_segments_bloat',
        message: `${name} (${propClass}, bevel_segments=${bevelSegments} > ${maxBevelSegments}) silently doubles GLB geometry; drop to bevel_segments=${maxBevelSegments} to save ~${savings} tris.`,
      });
    }

    if (flagged) {
      potentialSavingsTris += entrySavings;
      offenders.push({
        name,
        propClass,
        instanceCount,
        trisPerInstance,
        ...(hasBevelSegs ? { bevelSegments } : {}),
        ...(hasMinAxis ? { minAxisExtentM } : {}),
        subtotalTris: subtotal,
        potentialSavingsTris: entrySavings,
        reasons: entryReasons,
      });
    }
  }

  const overTotalBudget = totalInstancedTris > maxTotalInstancedTris;
  if (overTotalBudget) {
    warnings.push({
      code: 'instanced_world_tri_budget_exceeded',
      message: `Total instanced trim triangles (${totalInstancedTris}) exceed budget (${maxTotalInstancedTris}).`,
    });
  }

  return {
    ok: offenders.length === 0 && !overTotalBudget,
    totalInstancedTris,
    overTotalBudget,
    offenderCount: offenders.length,
    potentialSavingsTris,
    offenders,
    warnings,
  };
}

function packSyntheticGlb(gltf, binBuffer) {
  const jsonRaw = Buffer.from(JSON.stringify(gltf), 'utf8');
  const jsonPad = (4 - (jsonRaw.length % 4)) % 4;
  const jsonChunk = Buffer.concat([jsonRaw, Buffer.alloc(jsonPad, 0x20)]);

  const binPad = (4 - (binBuffer.length % 4)) % 4;
  const binChunk = Buffer.concat([binBuffer, Buffer.alloc(binPad, 0x00)]);

  const totalLen = 12 + 8 + jsonChunk.length + 8 + binChunk.length;
  const header = Buffer.alloc(12);
  header.writeUInt32LE(GLB_MAGIC, 0);
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(totalLen, 8);

  const jsonHdr = Buffer.alloc(8);
  jsonHdr.writeUInt32LE(jsonChunk.length, 0);
  jsonHdr.writeUInt32LE(CHUNK_JSON, 4);

  const binHdr = Buffer.alloc(8);
  binHdr.writeUInt32LE(binChunk.length, 0);
  binHdr.writeUInt32LE(CHUNK_BIN, 4);

  return Buffer.concat([header, jsonHdr, jsonChunk, binHdr, binChunk]);
}

function buildSyntheticGlb(variant) {
  // 3 vertices (1 triangle): POSITION(36B) + NORMAL(36B) + TANGENT(48B) + JOINTS_0(12B) + WEIGHTS_0(48B)
  const pos = new Float32Array([0, 0, 0, 1, 0, 0, 0, 2, 0]);
  const nrm = new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]);
  const tan = new Float32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1]);
  const jnt = new Uint8Array([0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0]);
  const wgt =
    variant === 'defective'
      ? new Float32Array([0.25, 0.25, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0])
      : new Float32Array([0.7, 0.3, 0, 0, 0.5, 0.5, 0, 0, 1.0, 0, 0, 0]);

  const bin = Buffer.concat([
    Buffer.from(pos.buffer),
    Buffer.from(nrm.buffer),
    Buffer.from(tan.buffer),
    Buffer.from(jnt.buffer),
    Buffer.from(wgt.buffer),
  ]);

  const attributes = {
    POSITION: 0,
    NORMAL: 1,
    JOINTS_0: 3,
    WEIGHTS_0: 4,
  };
  if (variant === 'clean') {
    attributes.TANGENT = 2;
  }

  const gltf = {
    asset: { version: '2.0', generator: 'game_b_glb_preflight_selftest' },
    extensionsUsed: variant === 'defective' ? ['EXT_meshopt_compression'] : [],
    buffers: [{ byteLength: bin.byteLength }],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: 36 },
      { buffer: 0, byteOffset: 36, byteLength: 36 },
      { buffer: 0, byteOffset: 72, byteLength: 48 },
      { buffer: 0, byteOffset: 120, byteLength: 12 },
      { buffer: 0, byteOffset: 132, byteLength: 48 },
    ],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 2, 0] },
      { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
      { bufferView: 2, componentType: 5126, count: 3, type: 'VEC4' },
      { bufferView: 3, componentType: 5121, count: 3, type: 'VEC4' },
      { bufferView: 4, componentType: 5126, count: 3, type: 'VEC4' },
    ],
    materials: [
      {
        name: variant === 'clean' ? 'hero_orm' : 'bad_stylized_metal',
        normalTexture: { index: 0 },
        pbrMetallicRoughness:
          variant === 'clean'
            ? { metallicFactor: 1.0, roughnessFactor: 1.0, metallicRoughnessTexture: { index: 1 } }
            : { metallicFactor: 0.92, roughnessFactor: 0.02 },
      },
    ],
    skins: [{ joints: [0, 1] }],
    meshes: [{ name: 'test_mesh', primitives: [{ attributes, material: 0 }] }],
  };

  return packSyntheticGlb(gltf, bin);
}

export function runSelfTest() {
  const checks = [];
  const assert = (name, cond, detail = '') => {
    checks.push({ name, pass: Boolean(cond), detail });
    if (!cond) throw new Error(`Self-test failed [${name}]: ${detail}`);
  };

  // 1. Clean rigged MikkTSpace GLB passes
  const cleanGlb = buildSyntheticGlb('clean');
  const cleanRes = auditGlbBuffer(cleanGlb, { assetName: 'clean_rigged.glb', stylizedMode: true });
  assert('clean_rigged_pass', cleanRes.ok === true && cleanRes.errors.length === 0, JSON.stringify(cleanRes.errors));
  assert('clean_tangent_100pct', cleanRes.metrics.tangentCoverageRatio === 1, `ratio=${cleanRes.metrics.tangentCoverageRatio}`);
  assert('clean_weights_norm', cleanRes.metrics.unnormalizedWeightVertices === 0 && cleanRes.metrics.zeroWeightVertices === 0, JSON.stringify(cleanRes.metrics));
  assert(
    'clean_conservative_sphere',
    cleanRes.metrics.recommendedBoundingSphere.margin === 1.35 && cleanRes.metrics.recommendedBoundingSphere.radius > 1.5,
    JSON.stringify(cleanRes.metrics.recommendedBoundingSphere),
  );

  // 2. Defective GLB catches meshopt, missing tangent, stylized high metalness, unnormalized & zero weights
  const badGlb = buildSyntheticGlb('defective');
  const badRes = auditGlbBuffer(badGlb, { assetName: 'defective.glb', stylizedMode: true });
  const codes = new Set(badRes.errors.map((e) => e.code));
  assert('defective_fails', badRes.ok === false, 'expected ok=false');
  assert('catches_meshopt_boundary', codes.has('blender45_meshopt_import_blocked'), [...codes].join(','));
  assert('catches_missing_tangent', codes.has('missing_mikktspace_tangent'), [...codes].join(','));
  assert('catches_stylized_metalness', codes.has('stylized_unmapped_high_metalness'), [...codes].join(','));
  assert('catches_bad_skin_weights', codes.has('unnormalized_skin_weights') && codes.has('zero_weight_skin_vertices'), [...codes].join(','));

  // 3. Invalid binary fails gracefully
  const invalidRes = auditGlbBuffer(Buffer.from('NOT_A_GLB_FILE_00000000'), { assetName: 'bad.glb' });
  assert('invalid_magic_rejected', invalidRes.ok === false && invalidRes.errors[0]?.code === 'invalid_glb_binary', JSON.stringify(invalidRes.errors));

  // 4. WebP VP8L lossless & VP8X+VP8 lossy dimension + bitstream sniffing
  const vp8lBuf = Buffer.alloc(32);
  vp8lBuf.write('RIFF', 0, 'ascii');
  vp8lBuf.writeUInt32LE(24, 4);
  vp8lBuf.write('WEBPVP8L', 8, 'ascii');
  vp8lBuf.writeUInt32LE(12, 16);
  vp8lBuf[20] = 0x2f;
  // width=512 (511=0x1FF -> b0=0xFF, b1 low6=0x01), height=512 (511 -> b1 hi2=0xC0, b2=0x7F, b3 low4=0x00)
  const wM1 = 511;
  const hM1 = 511;
  vp8lBuf[21] = wM1 & 0xff;
  vp8lBuf[22] = ((wM1 >> 8) & 0x3f) | ((hM1 & 0x03) << 6);
  vp8lBuf[23] = (hM1 >> 2) & 0xff;
  vp8lBuf[24] = (hM1 >> 10) & 0x0f;
  const vp8lInfo = sniffImageDimensions(vp8lBuf);
  assert(
    'webp_vp8l_lossless_sniff',
    vp8lInfo && vp8lInfo.format === 'webp' && vp8lInfo.lossless === true && vp8lInfo.width === 512 && vp8lInfo.height === 512,
    JSON.stringify(vp8lInfo),
  );

  const vp8xLossyBuf = Buffer.alloc(46);
  vp8xLossyBuf.write('RIFF', 0, 'ascii');
  vp8xLossyBuf.writeUInt32LE(38, 4);
  vp8xLossyBuf.write('WEBPVP8X', 8, 'ascii');
  vp8xLossyBuf.writeUInt32LE(10, 16);
  // 1024x1024 -> 1023 = 0x0003FF
  vp8xLossyBuf[24] = 0xff;
  vp8xLossyBuf[25] = 0x03;
  vp8xLossyBuf[26] = 0x00;
  vp8xLossyBuf[27] = 0xff;
  vp8xLossyBuf[28] = 0x03;
  vp8xLossyBuf[29] = 0x00;
  vp8xLossyBuf.write('VP8 ', 30, 'ascii');
  vp8xLossyBuf.writeUInt32LE(8, 34);
  const vp8xInfo = sniffImageDimensions(vp8xLossyBuf);
  assert(
    'webp_vp8x_lossy_sniff',
    vp8xInfo && vp8xInfo.format === 'webp' && vp8xInfo.lossless === false && vp8xInfo.width === 1024 && vp8xInfo.height === 1024,
    JSON.stringify(vp8xInfo),
  );

  // 5. Lossy WebP on normalTexture slot triggers warning inside GLB
  const webpGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: vp8xLossyBuf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: vp8xLossyBuf.byteLength }],
      images: [{ name: 'bad_normal_webp', bufferView: 0, mimeType: 'image/webp' }],
      textures: [{ extensions: { EXT_texture_webp: { source: 0 } } }],
      materials: [{ name: 'm', normalTexture: { index: 0 } }],
    },
    vp8xLossyBuf,
  );
  const webpRes = auditGlbBuffer(webpGlb, { assetName: 'lossy_webp_norm.glb' });
  assert(
    'catches_lossy_webp_normal_map',
    webpRes.warnings.some((w) => w.code === 'lossy_webp_data_texture'),
    JSON.stringify(webpRes.warnings),
  );

  // 6. Cross-GLB duplicate embedded image detection (MOBA-Like R516 patina/dedup guard)
  const dupAudit = auditCrossGlbDuplicateImages([
    { ...webpRes, assetName: 'hero_teal.glb' },
    { ...webpRes, assetName: 'hero_rust.glb' },
  ]);
  assert(
    'catches_cross_glb_duplicate_images',
    dupAudit.ok === false && dupAudit.duplicateGroupCount === 1 && dupAudit.wastedDuplicateImageBytes === vp8xLossyBuf.byteLength,
    JSON.stringify(dupAudit),
  );
  const uniqueAudit = auditCrossGlbDuplicateImages([{ ...webpRes, assetName: 'hero_teal.glb' }]);
  assert('unique_images_zero_waste', uniqueAudit.ok === true && uniqueAudit.wastedDuplicateImageBytes === 0, JSON.stringify(uniqueAudit));

  // 7. COLOR_0 vertex AO presence & non-flat luminance variance regression tests (normal / flat / missing)
  const variedColorBuf = Buffer.alloc(3 * 4 * 4);
  const variedVals = [
    0.38, 0.38, 0.38, 1.0,
    0.72, 0.72, 0.72, 1.0,
    0.98, 0.98, 0.98, 1.0,
  ];
  for (let i = 0; i < variedVals.length; i++) variedColorBuf.writeFloatLE(variedVals[i], i * 4);
  const validColor0Glb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: variedColorBuf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: variedColorBuf.byteLength }],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 3, type: 'VEC4' },
      ],
      meshes: [
        { name: 'Arch_VCAO', primitives: [{ attributes: { COLOR_0: 0 } }] },
      ],
    },
    variedColorBuf,
  );
  const validColor0Res = auditGlbBuffer(validColor0Glb, { assetName: 'arch_vcao.glb', requireColor0: true });
  assert(
    'accepts_non_flat_color0_vertex_ao',
    validColor0Res.ok === true &&
      validColor0Res.metrics.primitivesWithColor0 === 1 &&
      validColor0Res.metrics.flatColor0Primitives === 0 &&
      validColor0Res.metrics.color0MaxStd > 0.2,
    JSON.stringify(validColor0Res),
  );

  const flatColorBuf = Buffer.alloc(3 * 4 * 4);
  for (let i = 0; i < 12; i++) flatColorBuf.writeFloatLE(1.0, i * 4);
  const flatColor0Glb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: flatColorBuf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: flatColorBuf.byteLength }],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 3, type: 'VEC4' },
      ],
      meshes: [
        { name: 'Flat_White_VCAO', primitives: [{ attributes: { COLOR_0: 0 } }] },
      ],
    },
    flatColorBuf,
  );
  const flatColor0Res = auditGlbBuffer(flatColor0Glb, { assetName: 'flat_vcao.glb', requireColor0: true });
  assert(
    'rejects_flat_white_color0_vertex_ao',
    flatColor0Res.ok === false &&
      flatColor0Res.metrics.flatColor0Primitives === 1 &&
      flatColor0Res.errors.some((e) => e.code === 'flat_color0_vertex_ao'),
    JSON.stringify(flatColor0Res),
  );

  const missingColor0Glb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      meshes: [{ name: 'No_VCAO', primitives: [{ attributes: {} }] }],
    },
    Buffer.alloc(0),
  );
  const missingColor0Res = auditGlbBuffer(missingColor0Glb, { assetName: 'no_vcao.glb', requireColor0: true });
  assert(
    'rejects_missing_color0_when_required',
    missingColor0Res.ok === false &&
      missingColor0Res.metrics.primitivesWithColor0 === 0 &&
      missingColor0Res.errors.some((e) => e.code === 'missing_color0_vertex_ao'),
    JSON.stringify(missingColor0Res),
  );

  // 8. Micro-prop micro-bevel triangle bloat guard (Star-Rush R523: normal / bloated / large-boundary)
  const makeExtentTrisGlb = (name, maxExtent, tris) =>
    packSyntheticGlb(
      {
        asset: { version: '2.0' },
        accessors: [
          { componentType: 5126, count: Math.max(3, tris * 3), type: 'VEC3', min: [0, 0, 0], max: [maxExtent, maxExtent * 0.5, maxExtent * 0.25] },
        ],
        meshes: [{ name, primitives: [{ attributes: { POSITION: 0 }, mode: 4 }] }],
      },
      Buffer.alloc(0),
    );

  const cleanStudRes = auditGlbBuffer(makeExtentTrisGlb('Road_CatsEye_Clean', 0.2, 36), {
    assetName: 'clean_stud.glb',
    failOnMicroPropBloat: true,
  });
  assert(
    'accepts_clean_micro_prop_low_tris',
    cleanStudRes.ok === true &&
      cleanStudRes.metrics.microPropPrimitives === 1 &&
      cleanStudRes.metrics.microPropBloatPrimitives === 0 &&
      cleanStudRes.metrics.totalTriangles === 36,
    JSON.stringify(cleanStudRes),
  );

  const bloatedStudRes = auditGlbBuffer(makeExtentTrisGlb('Road_CatsEye_MicroBevel', 0.18, 600), {
    assetName: 'bloated_stud.glb',
    failOnMicroPropBloat: true,
  });
  assert(
    'rejects_micro_prop_microbevel_bloat',
    bloatedStudRes.ok === false &&
      bloatedStudRes.metrics.microPropBloatPrimitives === 1 &&
      bloatedStudRes.errors.some((e) => e.code === 'micro_prop_microbevel_bloat'),
    JSON.stringify(bloatedStudRes),
  );

  const largeArchRes = auditGlbBuffer(makeExtentTrisGlb('Coastal_Gantry_Large', 4.2, 1200), {
    assetName: 'large_arch.glb',
    failOnMicroPropBloat: true,
  });
  assert(
    'allows_large_mesh_high_tris_boundary',
    largeArchRes.ok === true &&
      largeArchRes.metrics.microPropPrimitives === 0 &&
      largeArchRes.metrics.microPropBloatPrimitives === 0,
    JSON.stringify(largeArchRes),
  );

  // Turn-in-place animation channel audit self-tests (weight-shift vs robotic turntable + floor sink/float + Mixamo prefix + empty animations)
  const makeTurnAnimGlb = (hipShiftX, hipDropY, kneeDeg, hipName = 'Hips', legName = 'LeftLeg') => {
    const times = new Float32Array([0, 0.5, 1.0]);
    const hipPos = new Float32Array([0, 0.92, 0, hipShiftX, 0.92 - hipDropY, 0, 0, 0.92, 0]);
    const s45 = Math.sin(Math.PI / 4);
    const c45 = Math.cos(Math.PI / 4);
    const hipRot = new Float32Array([0, 0, 0, 1, 0, s45, 0, c45, 0, s45, 0, c45]);
    const kr = (kneeDeg * Math.PI) / 360;
    const kneeRot = new Float32Array([0, 0, 0, 1, Math.sin(kr), 0, 0, Math.cos(kr), 0, 0, 0, 1]);
    const bin = Buffer.concat([
      Buffer.from(times.buffer),
      Buffer.from(hipPos.buffer),
      Buffer.from(hipRot.buffer),
      Buffer.from(kneeRot.buffer),
    ]);
    return packSyntheticGlb(
      {
        asset: { version: '2.0' },
        nodes: [{ name: hipName }, { name: legName }],
        buffers: [{ byteLength: bin.byteLength }],
        bufferViews: [
          { buffer: 0, byteOffset: 0, byteLength: times.byteLength },
          { buffer: 0, byteOffset: times.byteLength, byteLength: hipPos.byteLength },
          { buffer: 0, byteOffset: times.byteLength + hipPos.byteLength, byteLength: hipRot.byteLength },
          { buffer: 0, byteOffset: times.byteLength + hipPos.byteLength + hipRot.byteLength, byteLength: kneeRot.byteLength },
        ],
        accessors: [
          { bufferView: 0, componentType: 5126, count: 3, type: 'SCALAR' },
          { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
          { bufferView: 2, componentType: 5126, count: 3, type: 'VEC4' },
          { bufferView: 3, componentType: 5126, count: 3, type: 'VEC4' },
        ],
        animations: [
          {
            name: 'Turn_WeightShift_L90',
            samplers: [
              { input: 0, output: 1 },
              { input: 0, output: 2 },
              { input: 0, output: 3 },
            ],
            channels: [
              { sampler: 0, target: { node: 0, path: 'translation' } },
              { sampler: 1, target: { node: 0, path: 'rotation' } },
              { sampler: 2, target: { node: 1, path: 'rotation' } },
            ],
          },
        ],
      },
      bin,
    );
  };
  const goodTurnRes = auditGlbBuffer(makeTurnAnimGlb(0.048, 0.008, 28), { assetName: 'good_turn.glb' });
  assert(
    'accepts_weight_shifted_turn_clip',
    goodTurnRes.ok === true && goodTurnRes.metrics.turnAudit.length === 1 && goodTurnRes.metrics.turnAudit[0].maxRotDeg >= 89,
    JSON.stringify(goodTurnRes),
  );
  const badTurnRes = auditGlbBuffer(makeTurnAnimGlb(0.0, 0.095, 2), { assetName: 'bad_turn.glb' });
  assert(
    'rejects_robotic_turntable_and_hip_sink',
    badTurnRes.ok === false &&
      badTurnRes.errors.some((e) => e.code === 'robotic_turntable_no_weight_shift') &&
      badTurnRes.errors.some((e) => e.code === 'robotic_turntable_no_knee_flex') &&
      badTurnRes.errors.some((e) => e.code === 'turn_hip_floor_sink'),
    JSON.stringify(badTurnRes),
  );
  const mixamoBadRes = auditGlbBuffer(makeTurnAnimGlb(0.0, 0.0, 2, 'mixamorig:Hips', 'mixamorig:LeftLeg'), {
    assetName: 'mixamo_bad_turn.glb',
  });
  assert(
    'rejects_mixamo_prefixed_robotic_turn',
    mixamoBadRes.ok === false &&
      mixamoBadRes.metrics.turnAudit.length === 1 &&
      mixamoBadRes.errors.some((e) => e.code === 'robotic_turntable_no_weight_shift') &&
      mixamoBadRes.errors.some((e) => e.code === 'robotic_turntable_no_knee_flex'),
    JSON.stringify(mixamoBadRes),
  );
  const floatTurnRes = auditGlbBuffer(makeTurnAnimGlb(0.048, -0.095, 28, 'DEF-hips', 'Shin_L'), {
    assetName: 'float_turn.glb',
  });
  assert(
    'rejects_turn_hip_floor_float',
    floatTurnRes.ok === false &&
      floatTurnRes.metrics.turnAudit[0]?.hipVerticalRiseM >= 0.09 &&
      floatTurnRes.errors.some((e) => e.code === 'turn_hip_floor_float'),
    JSON.stringify(floatTurnRes),
  );
  const omittedLegTrackBuf = (() => {
    const times = new Float32Array([0, 0.5, 1.0]);
    const hipPos = new Float32Array([0, 0.92, 0, 0.002, 1.015, 0, 0, 0.92, 0]);
    const s45 = Math.sin(Math.PI / 4);
    const c45 = Math.cos(Math.PI / 4);
    const hipRot = new Float32Array([0, 0, 0, 1, 0, s45, 0, c45, 0, s45, 0, c45]);
    const bin = Buffer.concat([Buffer.from(times.buffer), Buffer.from(hipPos.buffer), Buffer.from(hipRot.buffer)]);
    return packSyntheticGlb(
      {
        asset: { version: '2.0' },
        nodes: [{ name: 'Hips' }, { name: 'LeftLeg' }, { name: 'RightLeg' }],
        buffers: [{ byteLength: bin.byteLength }],
        bufferViews: [
          { buffer: 0, byteOffset: 0, byteLength: times.byteLength },
          { buffer: 0, byteOffset: times.byteLength, byteLength: hipPos.byteLength },
          { buffer: 0, byteOffset: times.byteLength + hipPos.byteLength, byteLength: hipRot.byteLength },
        ],
        accessors: [
          { bufferView: 0, componentType: 5126, count: 3, type: 'SCALAR' },
          { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
          { bufferView: 2, componentType: 5126, count: 3, type: 'VEC4' },
        ],
        animations: [
          {
            name: 'Weight_Shift_Turn_117s',
            samplers: [{ input: 0, output: 1 }, { input: 0, output: 2 }],
            channels: [
              { sampler: 0, target: { node: 0, path: 'translation' } },
              { sampler: 1, target: { node: 0, path: 'rotation' } },
            ],
          },
        ],
      },
      bin,
    );
  })();
  const omittedLegRes = auditGlbBuffer(omittedLegTrackBuf, { assetName: 'omitted_leg_bad_turn.glb' });
  assert(
    'rejects_humanoid_turn_with_omitted_leg_tracks_and_bob',
    omittedLegRes.ok === false &&
      omittedLegRes.errors.some((e) => e.code === 'robotic_turntable_no_weight_shift') &&
      omittedLegRes.errors.some((e) => e.code === 'robotic_turntable_no_knee_flex') &&
      omittedLegRes.errors.some((e) => e.code === 'turn_hip_floor_float'),
    JSON.stringify(omittedLegRes),
  );
  const noAnimRes = auditGlbBuffer(packSyntheticGlb({ asset: { version: '2.0' }, nodes: [{ name: 'Pelvis' }], animations: [] }, Buffer.alloc(4)), {
    assetName: 'no_anim.glb',
  });
  assert(
    'accepts_missing_turn_animation_gracefully',
    noAnimRes.ok === true && Array.isArray(noAnimRes.metrics.turnAudit) && noAnimRes.metrics.turnAudit.length === 0,
    JSON.stringify(noAnimRes),
  );

  // Test 27: AGENTS.md:55 regression — strict parseCliArgs (--flag=value + space + unknown/missing/invalid number fail-fast)
  const cliEq = parseCliArgs([
    '--file=courtyard_sentinel_original.glb',
    '--micro-prop-max-extent=0.45',
    '--micro-prop-max-tris=180',
    '--stylized',
    '--json',
  ]);
  const cliSpace = parseCliArgs(['--dir', 'glbs', '-r', '--allow-meshopt', '--require-color0']);
  let cliUnknownErr = '';
  try {
    parseCliArgs(['--stilized']);
  } catch (e) {
    cliUnknownErr = e?.message || String(e);
  }
  let cliEmptyErr = '';
  try {
    parseCliArgs(['--file=']);
  } catch (e) {
    cliEmptyErr = e?.message || String(e);
  }
  let cliDanglingErr = '';
  try {
    parseCliArgs(['--file', '--json']);
  } catch (e) {
    cliDanglingErr = e?.message || String(e);
  }
  let cliBoolValErr = '';
  try {
    parseCliArgs(['--stylized=true']);
  } catch (e) {
    cliBoolValErr = e?.message || String(e);
  }
  let cliBadNumErr = '';
  try {
    parseCliArgs(['--micro-prop-max-tris=abc']);
  } catch (e) {
    cliBadNumErr = e?.message || String(e);
  }
  assert(
    'strict_parse_cli_args_pos_neg_missing',
    cliEq.file === 'courtyard_sentinel_original.glb' &&
      cliEq.microPropMaxExtent === 0.45 &&
      cliEq.microPropMaxTris === 180 &&
      cliEq.stylized === true &&
      cliEq.json === true &&
      cliSpace.dir === 'glbs' &&
      cliSpace.recursive === true &&
      cliSpace.allowMeshopt === true &&
      cliSpace.requireColor0 === true &&
      cliUnknownErr.startsWith('unknown_cli_flag:') &&
      cliEmptyErr.startsWith('missing_cli_flag_value:') &&
      cliDanglingErr.startsWith('missing_cli_flag_value:') &&
      cliBoolValErr.startsWith('unexpected_cli_flag_value:') &&
      cliBadNumErr.startsWith('invalid_cli_flag_number:'),
    JSON.stringify({ cliEq, cliUnknownErr, cliEmptyErr, cliDanglingErr, cliBoolValErr, cliBadNumErr }),
  );

  // Test 28: AGENTS.md:55 regression — crushed_dark_metallic_albedo (FPS-LIke R595 gunmetal sRGB<56 & metal>=0.85)
  const crushedGunmetalGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      materials: [
        {
          name: 'RX24_Gunmetal_Crushed',
          pbrMetallicRoughness: { baseColorFactor: [0.028, 0.03, 0.033, 1], metallicFactor: 0.87, roughnessFactor: 0.35 },
        },
      ],
    },
    Buffer.alloc(4),
  );
  const calibratedGunmetalGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      materials: [
        {
          name: 'RX24_Gunmetal_Calibrated',
          pbrMetallicRoughness: { baseColorFactor: [0.064, 0.068, 0.074, 1], metallicFactor: 0.78, roughnessFactor: 0.35 },
        },
      ],
    },
    Buffer.alloc(4),
  );
  const crushedRes = auditGlbBuffer(crushedGunmetalGlb, { assetName: 'crushed_gunmetal.glb' });
  const calibratedRes = auditGlbBuffer(calibratedGunmetalGlb, { assetName: 'calibrated_gunmetal.glb' });
  assert(
    'flags_crushed_dark_metallic_albedo_and_accepts_calibrated',
    crushedRes.warnings.some((w) => w.code === 'crushed_dark_metallic_albedo') &&
      !calibratedRes.warnings.some((w) => w.code === 'crushed_dark_metallic_albedo'),
    JSON.stringify({ crushedWarnings: crushedRes.warnings, calibratedWarnings: calibratedRes.warnings }),
  );

  // Test 29: AGENTS.md:55 regression — meshopt_attribute_sampling_skipped & preCompressionAuditRecommended (FPS-LIke R601)
  const meshoptCompressedAttrsGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      extensionsUsed: ['EXT_meshopt_compression'],
      buffers: [{ byteLength: 16 }],
      bufferViews: [
        {
          buffer: 0,
          byteOffset: 0,
          byteLength: 16,
          extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: 0, byteLength: 16, byteStride: 16, count: 1, mode: 'ATTRIBUTES' } },
        },
      ],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 1, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 1] },
        { bufferView: 0, componentType: 5126, count: 1, type: 'VEC4' },
        { bufferView: 0, componentType: 5121, count: 1, type: 'VEC4' },
        { bufferView: 0, componentType: 5126, count: 1, type: 'VEC4' },
      ],
      meshes: [
        {
          name: 'CompressedRigMesh',
          primitives: [{ attributes: { POSITION: 0, COLOR_0: 1, JOINTS_0: 2, WEIGHTS_0: 3 } }],
        },
      ],
    },
    Buffer.alloc(16),
  );
  const meshoptAllowedRes = auditGlbBuffer(meshoptCompressedAttrsGlb, {
    assetName: 'compressed_rig.glb',
    allowMeshopt: true,
  });
  assert(
    'flags_meshopt_attribute_sampling_skipped_when_compressed',
    meshoptAllowedRes.ok === true &&
      meshoptAllowedRes.metrics.preCompressionAuditRecommended === true &&
      meshoptAllowedRes.metrics.color0CheckSkippedCompressed === true &&
      meshoptAllowedRes.metrics.weightCheckSkippedCompressed === true &&
      meshoptAllowedRes.warnings.some((w) => w.code === 'meshopt_attribute_sampling_skipped') &&
      cleanRes.metrics.preCompressionAuditRecommended === false &&
      !cleanRes.warnings.some((w) => w.code === 'meshopt_attribute_sampling_skipped'),
    JSON.stringify({
      meshoptMetrics: {
        preCompressionAuditRecommended: meshoptAllowedRes.metrics.preCompressionAuditRecommended,
        color0Skipped: meshoptAllowedRes.metrics.color0CheckSkippedCompressed,
        weightSkipped: meshoptAllowedRes.metrics.weightCheckSkippedCompressed,
      },
      warnings: meshoptAllowedRes.warnings,
      cleanFlag: cleanRes.metrics.preCompressionAuditRecommended,
    }),
  );

  // 30) auditGlbDirectory surfaces top-level preCompressionAuditRecommendedCount & preCompressionAssets[]
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'game-b-preflight-test-'));
  const cleanOnlyDir = path.join(tmpDir, 'clean_only');
  try {
    fs.mkdirSync(cleanOnlyDir, { recursive: true });
    fs.writeFileSync(path.join(tmpDir, 'compressed_rig.glb'), meshoptCompressedAttrsGlb);
    fs.writeFileSync(path.join(tmpDir, 'clean_uncompressed.glb'), cleanGlb);
    fs.writeFileSync(path.join(cleanOnlyDir, 'clean_only.glb'), cleanGlb);
    const mixedDirRes = auditGlbDirectory(tmpDir, { allowMeshopt: true, stylizedMode: true });
    const cleanDirRes = auditGlbDirectory(cleanOnlyDir, { allowMeshopt: true, stylizedMode: true });
    assert(
      'directory_summary_surfaces_precompression_meshopt_assets',
      mixedDirRes.ok === true &&
        mixedDirRes.totalFiles === 2 &&
        mixedDirRes.preCompressionAuditRecommendedCount === 1 &&
        Array.isArray(mixedDirRes.preCompressionAssets) &&
        mixedDirRes.preCompressionAssets.length === 1 &&
        mixedDirRes.preCompressionAssets[0] === 'compressed_rig.glb' &&
        cleanDirRes.ok === true &&
        cleanDirRes.preCompressionAuditRecommendedCount === 0 &&
        Array.isArray(cleanDirRes.preCompressionAssets) &&
        cleanDirRes.preCompressionAssets.length === 0,
      JSON.stringify({
        mixedCount: mixedDirRes.preCompressionAuditRecommendedCount,
        mixedAssets: mixedDirRes.preCompressionAssets,
        cleanCount: cleanDirRes.preCompressionAuditRecommendedCount,
        cleanAssets: cleanDirRes.preCompressionAssets,
      }),
    );
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }

  // 31) --hero-viewmodel exempts close-up 1P weapon/glove meshes (<=0.5m) from micro_prop_microbevel_bloat (FPS-LIke R603)
  const vmGltf = {
    asset: { version: '2.0' },
    meshes: [{ name: 'FP_Rx24_Receiver', primitives: [{ attributes: { POSITION: 0, NORMAL: 1, TEXCOORD_0: 2 }, indices: 3, material: 0 }] }],
    materials: [{ name: 'WeaponSteel', pbrMetallicRoughness: { baseColorFactor: [0.35, 0.36, 0.38, 1], metallicFactor: 0.2, roughnessFactor: 0.45 } }],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 1200, type: 'VEC3', min: [-0.18, -0.08, -0.22], max: [0.18, 0.08, 0.22] },
      { bufferView: 1, componentType: 5126, count: 1200, type: 'VEC3' },
      { bufferView: 2, componentType: 5126, count: 1200, type: 'VEC2' },
      { bufferView: 3, componentType: 5123, count: 7500, type: 'SCALAR' },
    ],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: 1200 * 12 },
      { buffer: 0, byteOffset: 1200 * 12, byteLength: 1200 * 12 },
      { buffer: 0, byteOffset: 1200 * 24, byteLength: 1200 * 8 },
      { buffer: 0, byteOffset: 1200 * 32, byteLength: 7500 * 2 },
    ],
    buffers: [{ byteLength: 1200 * 32 + 7500 * 2 }],
  };
  const vmGlb = packSyntheticGlb(vmGltf, Buffer.alloc(1200 * 32 + 7500 * 2));
  const vmDefaultRes = auditGlbBuffer(vmGlb, { assetName: 'fp_rx24_rig.glb', stylizedMode: true });
  const vmExemptRes = auditGlbBuffer(vmGlb, { assetName: 'fp_rx24_rig.glb', stylizedMode: true, heroViewmodel: true, failOnMicroPropBloat: true });
  const vmCliArgs = parseCliArgs(['--file', 'fp_rx24_rig.glb', '--hero-viewmodel', '--require-color0']);
  assert(
    'hero_viewmodel_exempts_micro_prop_bloat_warnings',
    vmDefaultRes.warnings.some((w) => w.code === 'micro_prop_microbevel_bloat') &&
      vmDefaultRes.metrics.microPropBloatSkippedHeroViewmodel === false &&
      vmExemptRes.ok === true &&
      vmExemptRes.errors.length === 0 &&
      !vmExemptRes.warnings.some((w) => w.code === 'micro_prop_microbevel_bloat') &&
      vmExemptRes.metrics.microPropBloatPrimitives === 0 &&
      vmExemptRes.metrics.microPropBloatSkippedHeroViewmodel === true &&
      vmCliArgs.heroViewmodel === true &&
      vmCliArgs.requireColor0 === true,
    JSON.stringify({
      defaultWarnings: vmDefaultRes.warnings.map((w) => w.code),
      exemptErrors: vmExemptRes.errors,
      exemptWarnings: vmExemptRes.warnings,
      skipped: vmExemptRes.metrics.microPropBloatSkippedHeroViewmodel,
      cliHeroViewmodel: vmCliArgs.heroViewmodel,
    }),
  );

  // Test 32: AGENTS.md:55 regression — Blender 4.5 dummy white COLOR_0 + real COLOR_1 export bug (Star-Rush-Reborn R599)
  const flatC0Buf = Buffer.alloc(3 * 3 * 4);
  const variedC1Buf = Buffer.alloc(3 * 3 * 4);
  for (let i = 0; i < 3; i++) {
    flatC0Buf.writeFloatLE(1.0, (i * 3 + 0) * 4);
    flatC0Buf.writeFloatLE(1.0, (i * 3 + 1) * 4);
    flatC0Buf.writeFloatLE(1.0, (i * 3 + 2) * 4);
    const v = 0.25 + i * 0.35;
    variedC1Buf.writeFloatLE(v, (i * 3 + 0) * 4);
    variedC1Buf.writeFloatLE(v, (i * 3 + 1) * 4);
    variedC1Buf.writeFloatLE(v, (i * 3 + 2) * 4);
  }
  const pos3Buf = Buffer.alloc(3 * 3 * 4);
  pos3Buf.writeFloatLE(1.0, 3 * 4);
  pos3Buf.writeFloatLE(1.0, 7 * 4);
  const shadowedBin = Buffer.concat([pos3Buf, flatC0Buf, variedC1Buf]);
  const shadowedColor1Glb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: shadowedBin.length }],
      bufferViews: [
        { buffer: 0, byteOffset: 0, byteLength: pos3Buf.length },
        { buffer: 0, byteOffset: pos3Buf.length, byteLength: flatC0Buf.length },
        { buffer: 0, byteOffset: pos3Buf.length + flatC0Buf.length, byteLength: variedC1Buf.length },
      ],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] },
        { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
        { bufferView: 2, componentType: 5126, count: 3, type: 'VEC3' },
      ],
      meshes: [
        { name: 'Coastal_Peninsula_Mesh', primitives: [{ attributes: { POSITION: 0, COLOR_0: 1, COLOR_1: 2 } }] },
      ],
    },
    shadowedBin,
  );
  const cleanColor0Bin = Buffer.concat([pos3Buf, variedC1Buf]);
  const cleanColor0Glb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: cleanColor0Bin.length }],
      bufferViews: [
        { buffer: 0, byteOffset: 0, byteLength: pos3Buf.length },
        { buffer: 0, byteOffset: pos3Buf.length, byteLength: variedC1Buf.length },
      ],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] },
        { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
      ],
      meshes: [
        { name: 'Coastal_Peninsula_Mesh', primitives: [{ attributes: { POSITION: 0, COLOR_0: 1 } }] },
      ],
    },
    cleanColor0Bin,
  );
  const shadowedRes = auditGlbBuffer(shadowedColor1Glb, { assetName: 'peninsula_bug.glb', requireColor0: true });
  const cleanColor0Res = auditGlbBuffer(cleanColor0Glb, { assetName: 'peninsula_fixed.glb', requireColor0: true });
  assert(
    'flags_color0_shadowed_by_color1_export_bug_and_accepts_active_color0',
    !shadowedRes.ok &&
      shadowedRes.errors.some((e) => e.code === 'color0_shadowed_by_color1_export_bug') &&
      cleanColor0Res.ok &&
      !cleanColor0Res.errors.some((e) => e.code === 'color0_shadowed_by_color1_export_bug'),
    JSON.stringify({ shadowedErrors: shadowedRes.errors, cleanErrors: cleanColor0Res.errors }),
  );

  // Test 33: AGENTS.md:55 regression — auditSwiftShaderSkinnedTriBudget (FPS-LIke R634: normal / over-budget / missing-invalid)
  const swBudgetPass = auditSwiftShaderSkinnedTriBudget({
    actorCount: 10,
    trisPerActor: 12000,
    shadowPassMultiplier: 2,
    maxEffectiveSkinnedTris: 280000,
  });
  const swBudgetFail = auditSwiftShaderSkinnedTriBudget({
    actorCount: 10,
    trisPerActor: 23556,
    shadowPassMultiplier: 2,
    maxEffectiveSkinnedTris: 280000,
    holdMs: 230,
  });
  const swBudgetInvalid = auditSwiftShaderSkinnedTriBudget({ actorCount: 0, trisPerActor: -100 });
  const swBudgetMissing = auditSwiftShaderSkinnedTriBudget();
  assert(
    'audits_swiftshader_skinned_tri_budget_normal_fail_and_missing',
    swBudgetPass.ok === true &&
      swBudgetPass.overBudget === false &&
      swBudgetPass.effectiveSkinnedTris === 240000 &&
      swBudgetPass.maxTrisPerActor === 14000 &&
      swBudgetFail.ok === false &&
      swBudgetFail.overBudget === true &&
      swBudgetFail.effectiveSkinnedTris === 471120 &&
      swBudgetFail.maxTrisPerActor === 14000 &&
      swBudgetFail.inputHoldStarvationRisk === true &&
      swBudgetFail.warnings.some((w) => w.code === 'swiftshader_skinned_tri_budget_exceeded') &&
      swBudgetFail.warnings.some((w) => w.code === 'swiftshader_input_hold_starvation_risk') &&
      swBudgetInvalid.ok === false &&
      swBudgetInvalid.error === 'invalid_skinned_tri_budget_input' &&
      swBudgetMissing.ok === false &&
      swBudgetMissing.error === 'invalid_skinned_tri_budget_input',
    JSON.stringify({ swBudgetPass, swBudgetFail, swBudgetInvalid, swBudgetMissing }),
  );

  // Test 34: AGENTS.md:55 regression — auditInstancedTrimTriangleBudget (Star-Rush-Reborn R636: normal / bevel-bloat fail / missing-invalid)
  const trimClean = auditInstancedTrimTriangleBudget([
    { name: 'Guardrail_Coastal_4m', instanceCount: 531, trisPerInstance: 168 },
    { name: 'Road_Curb_Gutter_4m', instanceCount: 296, trisPerInstance: 156 },
    { name: 'StoneWall_Coastal_6m', instanceCount: 116, trisPerInstance: 84 },
    { name: 'Town_Sidewalk_4m', instanceCount: 62, trisPerInstance: 120 },
  ]);
  const trimBloated = auditInstancedTrimTriangleBudget([
    { name: 'Guardrail_Coastal_4m', instanceCount: 531, trisPerInstance: 616 },
    { name: 'Road_Curb_Gutter_4m', instanceCount: 296, trisPerInstance: 572 },
    { name: 'StoneWall_Coastal_6m', instanceCount: 116, trisPerInstance: 756 },
    { name: 'Town_Sidewalk_4m', instanceCount: 62, trisPerInstance: 320 },
  ]);
  const trimInvalid = auditInstancedTrimTriangleBudget([{ name: '', instanceCount: -5, trisPerInstance: 100 }]);
  const trimMissing = auditInstancedTrimTriangleBudget([]);
  assert(
    'audits_instanced_trim_bevel_bloat_normal_fail_and_missing',
    trimClean.ok === true &&
      trimClean.offenderCount === 0 &&
      trimClean.totalInstancedTris === 152568 &&
      trimBloated.ok === false &&
      trimBloated.offenderCount === 4 &&
      trimBloated.totalInstancedTris === 603944 &&
      trimBloated.potentialSavingsTris > 400000 &&
      trimBloated.warnings.some((w) => w.code === 'instanced_trim_bevel_bloat') &&
      trimInvalid.ok === false &&
      trimInvalid.error === 'invalid_instanced_trim_input' &&
      trimMissing.ok === false &&
      trimMissing.error === 'invalid_instanced_trim_input',
    JSON.stringify({ trimClean, trimBloated, trimInvalid, trimMissing }),
  );

  // Test 35: AGENTS.md:55 regression — bevelSegments & pole/sign bloat in auditInstancedTrimTriangleBudget (Star-Rush-Reborn R638)
  const archClean = auditInstancedTrimTriangleBudget([
    { name: 'Cafe_Seaside_A', propClass: 'building', instanceCount: 8, trisPerInstance: 4340, bevelSegments: 1 },
    { name: 'Streetlight_Coastal', propClass: 'pole', instanceCount: 40, trisPerInstance: 464, bevelSegments: 0 },
    { name: 'Chevron_Sign', propClass: 'pole', instanceCount: 30, trisPerInstance: 304, bevelSegments: 0 },
  ]);
  const archBloated = auditInstancedTrimTriangleBudget([
    { name: 'Cafe_Seaside_A', propClass: 'building', instanceCount: 8, trisPerInstance: 9378, bevelSegments: 2 },
    { name: 'Pavilion_Overlook_A', propClass: 'building', instanceCount: 6, trisPerInstance: 4394, bevelSegments: 2 },
    { name: 'Streetlight_Coastal', propClass: 'pole', instanceCount: 40, trisPerInstance: 1472, bevelSegments: 1 },
  ]);
  const archBadBevel = auditInstancedTrimTriangleBudget([
    { name: 'Cafe_Seaside_A', propClass: 'building', instanceCount: 8, trisPerInstance: 4340, bevelSegments: -1 },
  ]);
  const archBadClass = auditInstancedTrimTriangleBudget([
    { name: 'Cafe_Seaside_A', propClass: 'unknown_class', instanceCount: 8, trisPerInstance: 4340 },
  ]);
  assert(
    'audits_bevel_segments_and_pole_bloat_normal_fail_and_invalid',
    archClean.ok === true &&
      archClean.offenderCount === 0 &&
      archBloated.ok === false &&
      archBloated.offenderCount === 3 &&
      archBloated.warnings.some((w) => w.code === 'default_bevel_segments_bloat') &&
      archBloated.warnings.some((w) => w.code === 'pole_sign_bevel_bloat') &&
      archBloated.potentialSavingsTris > 80000 &&
      archBadBevel.ok === false &&
      archBadBevel.error === 'invalid_instanced_trim_input' &&
      archBadClass.ok === false &&
      archBadClass.error === 'invalid_instanced_trim_input',
    JSON.stringify({ archClean, archBloated, archBadBevel, archBadClass }),
  );

  // Test 36: AGENTS.md:55 regression — slender_part_bevel_lod_bloat (FPS-LIke R639: minAxisExtentM < 0.22m -> eff_segs=1)
  const slenderClean = auditInstancedTrimTriangleBudget(
    [
      { name: 'Belfry_Mullion_Iron', propClass: 'prop', instanceCount: 12, trisPerInstance: 320, bevelSegments: 1, minAxisExtentM: 0.08 },
      { name: 'Courtyard_Arch_Pillar', propClass: 'building', instanceCount: 6, trisPerInstance: 1800, bevelSegments: 2, minAxisExtentM: 0.45 },
    ],
    { maxBevelSegments: 2, slenderBevelLodMinAxisM: 0.22 },
  );
  const slenderBloated = auditInstancedTrimTriangleBudget(
    [
      { name: 'Belfry_Mullion_Iron', propClass: 'prop', instanceCount: 12, trisPerInstance: 680, bevelSegments: 3, minAxisExtentM: 0.08 },
      { name: 'Courtyard_Arch_Pillar', propClass: 'building', instanceCount: 6, trisPerInstance: 1800, bevelSegments: 2, minAxisExtentM: 0.45 },
    ],
    { maxBevelSegments: 2, slenderBevelLodMinAxisM: 0.22 },
  );
  const slenderInvalidAxis = auditInstancedTrimTriangleBudget([
    { name: 'Belfry_Mullion_Iron', propClass: 'prop', instanceCount: 12, trisPerInstance: 320, bevelSegments: 1, minAxisExtentM: 0 },
  ]);
  const slenderInvalidThresh = auditInstancedTrimTriangleBudget(
    [{ name: 'Belfry_Mullion_Iron', propClass: 'prop', instanceCount: 12, trisPerInstance: 320, bevelSegments: 1, minAxisExtentM: 0.08 }],
    { slenderBevelLodMinAxisM: -0.1 },
  );
  assert(
    'audits_slender_part_bevel_lod_normal_fail_and_invalid',
    slenderClean.ok === true &&
      slenderClean.offenderCount === 0 &&
      slenderBloated.ok === false &&
      slenderBloated.offenderCount === 1 &&
      slenderBloated.offenders[0].name === 'Belfry_Mullion_Iron' &&
      slenderBloated.warnings.some((w) => w.code === 'slender_part_bevel_lod_bloat') &&
      slenderInvalidAxis.ok === false &&
      slenderInvalidAxis.error === 'invalid_instanced_trim_input' &&
      slenderInvalidThresh.ok === false &&
      slenderInvalidThresh.error === 'invalid_instanced_trim_input',
    JSON.stringify({ slenderClean, slenderBloated, slenderInvalidAxis, slenderInvalidThresh }),
  );

  // Test 37: AGENTS.md:55 regression — auditRosterSilhouetteLadder 4-hero widthToHeight separation (MOBA-Like R680)
  const ladderPass = auditRosterSilhouetteLadder(
    [
      { name: 'Morrow', widthToHeight: 0.535, primitiveCount: 1 },
      { name: 'Solen', widthToHeight: 0.689, primitiveCount: 1 },
      { name: 'Veyra', spanXYZ: [2.453, 3.074, 2.101], primitiveCount: 1 },
      { name: 'Kael', spanXYZ: [2.371, 2.523, 1.692], primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.1, bundleMiB: 34.482, maxBundleMiB: 48, maxPrimitivesPerActor: 1 },
  );
  const ladderFail = auditRosterSilhouetteLadder(
    [
      { name: 'HeroA', widthToHeight: 0.78, primitiveCount: 3 },
      { name: 'HeroB', widthToHeight: 0.81, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.1, bundleMiB: 52.5, maxBundleMiB: 48, maxPrimitivesPerActor: 1 },
  );
  const ladderMissing = auditRosterSilhouetteLadder([]);
  const ladderInvalid = auditRosterSilhouetteLadder([
    { name: 'BadHero', spanXYZ: [1, 0, 1] },
    { name: 'OkHero', widthToHeight: 0.7 },
  ]);
  assert(
    'audits_roster_silhouette_ladder_normal_fail_and_invalid',
    ladderPass.ok === true &&
      ladderPass.sortedLadder.length === 4 &&
      ladderPass.minObservedGap >= 0.108 &&
      ladderFail.ok === false &&
      ladderFail.warnings.some((w) => w.code === 'silhouette_ladder_overlap') &&
      ladderFail.warnings.some((w) => w.code === 'excessive_actor_primitives') &&
      ladderFail.warnings.some((w) => w.code === 'roster_bundle_mib_overrun') &&
      ladderMissing.ok === false &&
      ladderMissing.error === 'missing_roster_entries' &&
      ladderInvalid.ok === false &&
      ladderInvalid.error === 'invalid_roster_silhouette_input',
    JSON.stringify({ ladderPass, ladderFail, ladderMissing, ladderInvalid }),
  );

  // Test 38: AGENTS.md:55 regression — auditGlbDirectory live consumer wiring for auditRosterSilhouetteLadder (R768)
  const build3dSkinnedGlb = (sx, sy, sz) => {
    const pos = new Float32Array([0, 0, 0, sx, 0, sz, 0, sy, sz]);
    const nrm = new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]);
    const tan = new Float32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1]);
    const jnt = new Uint8Array([0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0]);
    const wgt = new Float32Array([0.7, 0.3, 0, 0, 0.5, 0.5, 0, 0, 1.0, 0, 0, 0]);
    const bin = Buffer.concat([
      Buffer.from(pos.buffer),
      Buffer.from(nrm.buffer),
      Buffer.from(tan.buffer),
      Buffer.from(jnt.buffer),
      Buffer.from(wgt.buffer),
    ]);
    return packSyntheticGlb(
      {
        asset: { version: '2.0', generator: 'r768_dir_ladder_selftest' },
        buffers: [{ byteLength: bin.byteLength }],
        bufferViews: [
          { buffer: 0, byteOffset: 0, byteLength: 36 },
          { buffer: 0, byteOffset: 36, byteLength: 36 },
          { buffer: 0, byteOffset: 72, byteLength: 48 },
          { buffer: 0, byteOffset: 120, byteLength: 12 },
          { buffer: 0, byteOffset: 132, byteLength: 48 },
        ],
        accessors: [
          { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [sx, sy, sz] },
          { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
          { bufferView: 2, componentType: 5126, count: 3, type: 'VEC4' },
          { bufferView: 3, componentType: 5121, count: 3, type: 'VEC4' },
          { bufferView: 4, componentType: 5126, count: 3, type: 'VEC4' },
        ],
        meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1, TANGENT: 2, JOINTS_0: 3, WEIGHTS_0: 4 } }] }],
        skins: [{ joints: [0, 1] }],
        nodes: [{ name: 'Root', children: [1] }, { name: 'Bone1' }, { name: 'Actor', mesh: 0, skin: 0 }],
        scenes: [{ nodes: [0, 2] }],
      },
      bin,
    );
  };
  const ladderDirBase = fs.mkdtempSync(path.join(os.tmpdir(), 'game-b-ladder-dir-'));
  try {
    const passDir = path.join(ladderDirBase, 'pass');
    const failDir = path.join(ladderDirBase, 'fail');
    const singleDir = path.join(ladderDirBase, 'single');
    fs.mkdirSync(passDir, { recursive: true });
    fs.mkdirSync(failDir, { recursive: true });
    fs.mkdirSync(singleDir, { recursive: true });
    fs.writeFileSync(path.join(passDir, 'hero_morrow.glb'), build3dSkinnedGlb(0.54, 1.0, 0.4));
    fs.writeFileSync(path.join(passDir, 'hero_kael.glb'), build3dSkinnedGlb(0.94, 1.0, 0.5));
    fs.writeFileSync(path.join(failDir, 'hero_a.glb'), build3dSkinnedGlb(0.78, 1.0, 0.4));
    fs.writeFileSync(path.join(failDir, 'hero_b.glb'), build3dSkinnedGlb(0.81, 1.0, 0.4));
    fs.writeFileSync(path.join(singleDir, 'hero_solo.glb'), build3dSkinnedGlb(0.7, 1.0, 0.4));
    const dirLadderPass = auditGlbDirectory(passDir, { minAdjacentRatioGap: 0.1 });
    const dirLadderFail = auditGlbDirectory(failDir, { minAdjacentRatioGap: 0.1 });
    const dirLadderSingle = auditGlbDirectory(singleDir, { minAdjacentRatioGap: 0.1 });
    assert(
      'wires_roster_silhouette_ladder_into_audit_glb_directory',
      dirLadderPass.rosterSilhouetteLadder &&
        dirLadderPass.rosterSilhouetteLadder.applicable === true &&
        dirLadderPass.rosterSilhouetteLadder.ok === true &&
        dirLadderPass.rosterSilhouetteLadder.minObservedGap >= 0.39 &&
        dirLadderFail.rosterSilhouetteLadder &&
        dirLadderFail.rosterSilhouetteLadder.applicable === true &&
        dirLadderFail.rosterSilhouetteLadder.ok === false &&
        dirLadderFail.rosterSilhouetteLadder.warnings.some((w) => w.code === 'silhouette_ladder_overlap') &&
        dirLadderSingle.rosterSilhouetteLadder &&
        dirLadderSingle.rosterSilhouetteLadder.applicable === false &&
        dirLadderSingle.rosterSilhouetteLadder.actorCount === 1,
      JSON.stringify({
        pass: dirLadderPass.rosterSilhouetteLadder,
        fail: dirLadderFail.rosterSilhouetteLadder,
        single: dirLadderSingle.rosterSilhouetteLadder,
      }),
    );
  } finally {
    fs.rmSync(ladderDirBase, { recursive: true, force: true });
  }

  // Test 39: AGENTS.md:55 regression — auditGlbOverheadClearance + live auditGlbDirectory wiring (MOBA-Like R681)
  const clrPass = auditGlbOverheadClearance([
    { name: 'veyra.glb', aabbSpanY: 3.074, scaleY: 1.66, visualHeight: 5.12 },
    { name: 'solen.glb', aabbSpanY: 2.85, scaleY: 1.59, visualHeight: 4.56 },
    { name: 'kael.glb', aabbSpanY: 2.523, scaleY: 1.58, visualHeight: 4.02 },
    { name: 'morrow.glb', aabbSpanY: 2.605, scaleY: 1.5, visualHeight: 3.94 },
  ]);
  const clrFail = auditGlbOverheadClearance([
    { name: 'veyra.glb', aabbSpanY: 3.074, scaleY: 1.66, visualHeight: 4.25 },
    { name: 'morrow.glb', aabbSpanY: 2.605, scaleY: 1.5, visualHeight: 3.1 },
  ]);
  const clrMissing = auditGlbOverheadClearance([]);
  const clrInvalid = auditGlbOverheadClearance([{ name: 'bad.glb', aabbSpanY: -1, scaleY: 1, visualHeight: 2 }]);
  const clrDirBase = fs.mkdtempSync(path.join(os.tmpdir(), 'game-b-overhead-clr-'));
  try {
    fs.writeFileSync(path.join(clrDirBase, 'hero_tall.glb'), build3dSkinnedGlb(0.6, 2.5, 0.4));
    const dirClrPass = auditGlbDirectory(clrDirBase, {
      overheadVisualHeights: { 'hero_tall.glb': { visualHeight: 5.12, scaleY: 2.0 } },
    });
    const dirClrFail = auditGlbDirectory(clrDirBase, {
      overheadVisualHeights: { 'hero_tall.glb': { visualHeight: 4.25, scaleY: 2.0 } },
    });
    const dirClrNone = auditGlbDirectory(clrDirBase);
    assert(
      'audits_glb_overhead_bar_clearance_and_wires_directory_consumer',
      clrPass.ok === true &&
        clrPass.checkedActors === 4 &&
        clrFail.ok === false &&
        clrFail.offenders.length === 2 &&
        clrFail.warnings.some((w) => w.code === 'overhead_bar_crown_clip') &&
        clrMissing.ok === false &&
        clrMissing.error === 'missing_overhead_clearance_entries' &&
        clrInvalid.ok === false &&
        clrInvalid.error === 'invalid_overhead_clearance_input' &&
        dirClrPass.overheadBarClearance.applicable === true &&
        dirClrPass.overheadBarClearance.ok === true &&
        dirClrFail.overheadBarClearance.applicable === true &&
        dirClrFail.overheadBarClearance.ok === false &&
        dirClrFail.overheadBarClearance.warnings.some((w) => w.code === 'overhead_bar_crown_clip') &&
        dirClrNone.overheadBarClearance.applicable === false,
      JSON.stringify({ clrPass, clrFail, clrMissing, clrInvalid, dirClrPass: dirClrPass.overheadBarClearance, dirClrFail: dirClrFail.overheadBarClearance }),
    );
  } finally {
    fs.rmSync(clrDirBase, { recursive: true, force: true });
  }

  // Test 40: AGENTS.md:55 regression — auditGlbDirectory attributeCoverage (TANGENT+COLOR_0 aggregate, Star-Rush-Reborn R647)
  const covDirBase = fs.mkdtempSync(path.join(os.tmpdir(), 'game-b-attr-cov-'));
  try {
    const fullDir = path.join(covDirBase, 'full');
    const partialDir = path.join(covDirBase, 'partial');
    const emptyDir = path.join(covDirBase, 'empty');
    fs.mkdirSync(fullDir, { recursive: true });
    fs.mkdirSync(partialDir, { recursive: true });
    fs.mkdirSync(emptyDir, { recursive: true });
    const buildAttrGlb = (withTan, withColor0) => {
      const pos = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
      const nrm = new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]);
      const tan = new Float32Array([1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1]);
      const col = new Float32Array([0.4, 0.4, 0.4, 0.7, 0.7, 0.7, 0.95, 0.95, 0.95]);
      const bin = Buffer.concat([Buffer.from(pos.buffer), Buffer.from(nrm.buffer), Buffer.from(tan.buffer), Buffer.from(col.buffer)]);
      const attrs = { POSITION: 0, NORMAL: 1 };
      if (withTan) attrs.TANGENT = 2;
      if (withColor0) attrs.COLOR_0 = 3;
      return packSyntheticGlb(
        {
          asset: { version: '2.0', generator: 'attr_cov_selftest' },
          buffers: [{ byteLength: bin.byteLength }],
          bufferViews: [
            { buffer: 0, byteOffset: 0, byteLength: 36 },
            { buffer: 0, byteOffset: 36, byteLength: 36 },
            { buffer: 0, byteOffset: 72, byteLength: 48 },
            { buffer: 0, byteOffset: 120, byteLength: 36 },
          ],
          accessors: [
            { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] },
            { bufferView: 1, componentType: 5126, count: 3, type: 'VEC3' },
            { bufferView: 2, componentType: 5126, count: 3, type: 'VEC4' },
            { bufferView: 3, componentType: 5126, count: 3, type: 'VEC3' },
          ],
          meshes: [{ name: 'arch', primitives: [{ attributes: attrs }] }],
          nodes: [{ name: 'arch', mesh: 0 }],
          scenes: [{ nodes: [0] }],
          scene: 0,
        },
        bin,
      );
    };
    fs.writeFileSync(path.join(fullDir, 'a.glb'), buildAttrGlb(true, true));
    fs.writeFileSync(path.join(fullDir, 'b.glb'), buildAttrGlb(true, true));
    fs.writeFileSync(path.join(partialDir, 'a.glb'), buildAttrGlb(true, true));
    fs.writeFileSync(path.join(partialDir, 'missing.glb'), buildAttrGlb(false, false));
    const covFull = auditGlbDirectory(fullDir, { requireColor0: true });
    const covPartial = auditGlbDirectory(partialDir);
    const covEmpty = auditGlbDirectory(emptyDir);
    assert(
      'aggregates_directory_tangent_and_color0_attribute_coverage',
      covFull.ok === true &&
        covFull.attributeCoverage.totalPrimitives === 2 &&
        covFull.attributeCoverage.totalTriangles === 2 &&
        covFull.attributeCoverage.primitivesWithTangentVec4 === 2 &&
        covFull.attributeCoverage.primitivesWithColor0 === 2 &&
        covFull.attributeCoverage.flatColor0Primitives === 0 &&
        covFull.attributeCoverage.tangentCoverageRatio === 1 &&
        covFull.attributeCoverage.color0CoverageRatio === 1 &&
        covFull.attributeCoverage.fullTangentAndColor0 === true &&
        covFull.attributeCoverage.totalMiB > 0 &&
        covPartial.attributeCoverage.totalPrimitives === 2 &&
        covPartial.attributeCoverage.primitivesWithTangentVec4 === 1 &&
        covPartial.attributeCoverage.primitivesWithColor0 === 1 &&
        covPartial.attributeCoverage.tangentCoverageRatio === 0.5 &&
        covPartial.attributeCoverage.color0CoverageRatio === 0.5 &&
        covPartial.attributeCoverage.fullTangentAndColor0 === false &&
        covEmpty.ok === false &&
        covEmpty.attributeCoverage.totalPrimitives === 0 &&
        covEmpty.attributeCoverage.fullTangentAndColor0 === false,
      JSON.stringify({
        full: covFull.attributeCoverage,
        partial: covPartial.attributeCoverage,
        empty: covEmpty.attributeCoverage,
      }),
    );
  } finally {
    fs.rmSync(covDirBase, { recursive: true, force: true });
  }

  // 41. Roster silhouette widthToHeight ladder + parent/hero height subordination (absorbs MOBA-Like R684)
  const mobaMinionsPass = auditRosterSilhouetteLadder(
    [
      { name: 'minion_ranged.glb', widthToHeight: 0.47, heightM: 1.99, primitiveCount: 1 },
      { name: 'minion_melee.glb', widthToHeight: 0.86, heightM: 1.75, primitiveCount: 1 },
      { name: 'minion_siege.glb', widthToHeight: 1.21, heightM: 1.27, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.3, heroMinHeightM: 2.44, minHeroHeightClearanceM: 0.45 },
  );
  const mobaMinionsTallFail = auditRosterSilhouetteLadder(
    [
      { name: 'minion_ranged.glb', widthToHeight: 0.47, heightM: 1.99, primitiveCount: 1 },
      { name: 'minion_melee_tall.glb', widthToHeight: 0.86, heightM: 2.15, primitiveCount: 1 },
      { name: 'minion_siege.glb', widthToHeight: 1.21, heightM: 1.27, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.3, heroMinHeightM: 2.44, minHeroHeightClearanceM: 0.45 },
  );
  const mobaMinionsMissingHeight = auditRosterSilhouetteLadder(
    [
      { name: 'minion_ranged.glb', widthToHeight: 0.47, primitiveCount: 1 },
      { name: 'minion_melee.glb', widthToHeight: 0.86, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.3, heroMinHeightM: 2.44, minHeroHeightClearanceM: 0.45 },
  );
  const mobaMinionsInvalidBound = auditRosterSilhouetteLadder(
    [
      { name: 'minion_ranged.glb', widthToHeight: 0.47, heightM: 1.99, primitiveCount: 1 },
      { name: 'minion_melee.glb', widthToHeight: 0.86, heightM: 1.75, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.3, heroMinHeightM: 0.4, minHeroHeightClearanceM: 0.45 },
  );
  assert(
    'roster_silhouette_height_subordination_moba_r684',
    mobaMinionsPass.ok === true &&
      mobaMinionsPass.minObservedGap >= 0.35 &&
      mobaMinionsPass.heightSubordination.applicable === true &&
      mobaMinionsPass.heightSubordination.ok === true &&
      mobaMinionsPass.heightSubordination.maxAllowedHeightM === 1.99 &&
      mobaMinionsPass.heightSubordination.maxObservedHeightM === 1.99 &&
      mobaMinionsPass.heightSubordination.violations.length === 0 &&
      mobaMinionsTallFail.ok === false &&
      mobaMinionsTallFail.heightSubordination.ok === false &&
      mobaMinionsTallFail.heightSubordination.violations.length === 1 &&
      mobaMinionsTallFail.warnings.some((w) => w.code === 'height_subordination_violation') &&
      mobaMinionsMissingHeight.ok === false &&
      mobaMinionsMissingHeight.error === 'missing_height_for_subordination' &&
      mobaMinionsInvalidBound.ok === false &&
      mobaMinionsInvalidBound.error === 'invalid_roster_silhouette_input',
    JSON.stringify({
      pass: mobaMinionsPass.heightSubordination,
      tallFail: mobaMinionsTallFail.heightSubordination,
      missing: mobaMinionsMissingHeight.error,
      invalid: mobaMinionsInvalidBound.error,
    }),
  );

  // 42. Emissive/unlit sub-primitive neutral-white COLOR_0 exemption (absorbs MOBA-Like R685)
  const whiteVec4Buf = Buffer.alloc(3 * 4 * 4);
  const darkVec4Buf = Buffer.alloc(3 * 4 * 4);
  for (let i = 0; i < 12; i++) {
    whiteVec4Buf.writeFloatLE(1.0, i * 4);
    darkVec4Buf.writeFloatLE(i % 4 === 3 ? 1.0 : 0.3, i * 4);
  }
  const emissiveWhiteGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: whiteVec4Buf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: whiteVec4Buf.byteLength }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC4' }],
      materials: [{ name: 'CrystalCore', emissiveFactor: [0.4, 0.85, 1.0] }],
      meshes: [{ name: 'Shrine_CrystalCore', primitives: [{ attributes: { COLOR_0: 0 }, material: 0 }] }],
    },
    whiteVec4Buf,
  );
  const emissiveDarkGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: darkVec4Buf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: darkVec4Buf.byteLength }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC4' }],
      materials: [{ name: 'CrystalCore_Dark', emissiveFactor: [0.4, 0.85, 1.0] }],
      meshes: [{ name: 'Shrine_CrystalCore_Dark', primitives: [{ attributes: { COLOR_0: 0 }, material: 0 }] }],
    },
    darkVec4Buf,
  );
  const emissiveWhiteRes = auditGlbBuffer(emissiveWhiteGlb, { assetName: 'shrine_core.glb', requireColor0: true });
  const emissiveDarkRes = auditGlbBuffer(emissiveDarkGlb, { assetName: 'shrine_core_dark.glb', requireColor0: true });
  assert(
    'emissive_neutral_white_color0_exempt_moba_r685',
    emissiveWhiteRes.ok === true &&
      emissiveWhiteRes.metrics.flatColor0Primitives === 0 &&
      emissiveWhiteRes.metrics.emissiveNeutralColor0Primitives === 1 &&
      emissiveDarkRes.ok === false &&
      emissiveDarkRes.metrics.flatColor0Primitives === 1 &&
      emissiveDarkRes.metrics.emissiveNeutralColor0Primitives === 0 &&
      emissiveDarkRes.errors.some((e) => e.code === 'flat_color0_vertex_ao'),
    JSON.stringify({
      white: { ok: emissiveWhiteRes.ok, flat: emissiveWhiteRes.metrics.flatColor0Primitives, exempt: emissiveWhiteRes.metrics.emissiveNeutralColor0Primitives },
      dark: { ok: emissiveDarkRes.ok, flat: emissiveDarkRes.metrics.flatColor0Primitives, errors: emissiveDarkRes.errors },
    }),
  );

  // 43. Single-pass (shadowPassMultiplier=1) SwiftShader skinned tri ceiling (absorbs FPS-LIke R649: 9 x 18,560 -> 649.9ms spike vs <=16.5k)
  const spPass = auditSwiftShaderSkinnedTriBudget({
    actorCount: 9,
    trisPerActor: 16500,
    shadowPassMultiplier: 1,
    holdMs: 230,
  });
  const spFail = auditSwiftShaderSkinnedTriBudget({
    actorCount: 9,
    trisPerActor: 18560,
    shadowPassMultiplier: 1,
    holdMs: 230,
  });
  assert(
    'audits_swiftshader_single_pass_no_shadow_ceiling_fps_r649',
    spPass.ok === true &&
      spPass.singlePassMode === true &&
      spPass.maxEffectiveSkinnedTris === 150000 &&
      spPass.effectiveSkinnedTris === 148500 &&
      spPass.maxTrisPerActor === 16666 &&
      spFail.ok === false &&
      spFail.singlePassMode === true &&
      spFail.overBudget === true &&
      spFail.effectiveSkinnedTris === 167040 &&
      spFail.inputHoldStarvationRisk === true &&
      spFail.warnings.some((w) => w.code === 'swiftshader_skinned_tri_budget_exceeded') &&
      spFail.warnings.some((w) => w.code === 'swiftshader_input_hold_starvation_risk'),
    JSON.stringify({ spPass, spFail }),
  );

  // 44. R789 auditInstancedTrimTriangleBudget bevel-free gantry & street_prop audit (absorbs Star-Rush-Reborn R655)
  const r789Clean = auditInstancedTrimTriangleBudget([
    { name: 'Villa_Machiya_A', propClass: 'building', instanceCount: 8, trisPerInstance: 3600, bevelSegments: 1 },
    { name: 'Start_Gantry_GT', propClass: 'gantry', instanceCount: 1, trisPerInstance: 2800, bevelSegments: 0 },
    { name: 'Town_Bench_A', propClass: 'street_prop', instanceCount: 18, trisPerInstance: 220, bevelSegments: 0 },
  ]);
  const r789Bloated = auditInstancedTrimTriangleBudget([
    { name: 'Villa_Machiya_A', propClass: 'building', instanceCount: 8, trisPerInstance: 3600, bevelSegments: 1 },
    { name: 'Start_Gantry_GT', propClass: 'gantry', instanceCount: 1, trisPerInstance: 4400, bevelSegments: 1 },
    { name: 'Town_Bench_A', propClass: 'street_prop', instanceCount: 18, trisPerInstance: 480, bevelSegments: 1 },
  ]);
  const r789Invalid = auditInstancedTrimTriangleBudget([
    { name: 'Mystery_Obj', propClass: 'invalid_tier', instanceCount: 4, trisPerInstance: 300, bevelSegments: 1 },
  ]);
  assert(
    'audits_gantry_and_street_prop_bevel_free_srr_r655',
    r789Clean.ok === true &&
      r789Clean.offenderCount === 0 &&
      r789Bloated.ok === false &&
      r789Bloated.offenderCount === 2 &&
      r789Bloated.warnings.filter((w) => w.code === 'gantry_street_prop_bevel_bloat').length === 2 &&
      r789Bloated.potentialSavingsTris > 3000 &&
      r789Invalid.ok === false &&
      r789Invalid.error === 'invalid_instanced_trim_input',
    JSON.stringify({ r789Clean, r789Bloated, r789Invalid }),
  );

  // 45. R798 auditSideBySideCandidateAssetRouting (absorbs MOBA-Like R695 Candidate C isolation outside frozen runtime/)
  const r798Isolated = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/champions-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'veyra-teal.glb',
    candidateAssets: ['veyra-teal.glb', 'veyra-rust.glb', 'kael-teal.glb', 'kael-rust.glb'],
    skinnedMeshCount: 1,
    totalCandidateMiB: 4.47,
    maxCandidateMiB: 12.0,
  });
  const r798BaselineFallback = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/champions-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'baseline',
    assetName: 'veyra-teal.glb',
    candidateAssets: ['veyra-teal.glb'],
    skinnedMeshCount: 1,
  });
  const r798Polluting = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/runtime/champions-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'veyra-teal.glb',
    candidateAssets: ['veyra-teal.glb'],
    skinnedMeshCount: 1,
  });
  const r798Invalid = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: '',
    candidateOverlayDir: 'champions-c2',
  });
  assert(
    'audits_side_by_side_candidate_glb_routing_moba_r695',
    r798Isolated.ok === true &&
      r798Isolated.extraDrawCalls === 0 &&
      r798Isolated.routedToCandidate === true &&
      r798Isolated.resolvedPath === 'asset-pipeline/nano-banana/champions-c2/veyra-teal.glb' &&
      r798BaselineFallback.ok === true &&
      r798BaselineFallback.routedToCandidate === false &&
      r798BaselineFallback.resolvedPath === 'asset-pipeline/nano-banana/runtime/veyra-teal.glb' &&
      r798Polluting.ok === false &&
      r798Polluting.issues.includes('CANDIDATE_POLLUTES_FROZEN_RUNTIME_DIR') &&
      r798Invalid.ok === false &&
      r798Invalid.issues.includes('INVALID_ROUTING_DIRS'),
    JSON.stringify({ r798Isolated, r798BaselineFallback, r798Polluting, r798Invalid }),
  );

  // 46. R804 auditSideBySideCandidateAssetRouting non-humanoid horde_unit rig profile (absorbs MOBA-Like R697 minions-c2/ 6-bone SiegeRig)
  const r804SiegePass = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/minions-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'siege-teal.glb',
    candidateAssets: ['ranged-teal.glb', 'melee-teal.glb', 'siege-teal.glb'],
    skinnedMeshCount: 1,
    totalCandidateMiB: 3.03,
    maxCandidateMiB: 12.0,
    rigProfile: 'horde_unit',
    boneCount: 6,
    isHumanoid: false,
  });
  const r804SiegeWrongProfile = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/minions-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'siege-teal.glb',
    candidateAssets: ['siege-teal.glb'],
    skinnedMeshCount: 1,
    rigProfile: 'character',
    boneCount: 6,
    isHumanoid: false,
  });
  const r804InvalidProfile = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/minions-c2',
    assetName: 'siege-teal.glb',
    rigProfile: 'unknown_rig',
  });
  assert(
    'audits_non_humanoid_horde_unit_rig_profile_moba_r697',
    r804SiegePass.ok === true &&
      r804SiegePass.extraDrawCalls === 0 &&
      r804SiegePass.routedToCandidate === true &&
      r804SiegePass.rigProfile === 'horde_unit' &&
      r804SiegeWrongProfile.ok === false &&
      r804SiegeWrongProfile.issues.includes('NON_HUMANOID_REQUIRES_HORDE_UNIT_PROFILE') &&
      r804InvalidProfile.ok === false &&
      r804InvalidProfile.issues.includes('INVALID_RIG_PROFILE'),
    JSON.stringify({ r804SiegePass, r804SiegeWrongProfile, r804InvalidProfile }),
  );

  // 47. R805 auditSideBySideCandidateAssetRouting structure footprint slimming & preserved-node guard (absorbs MOBA-Like R699 structures-c2/tower-{teal,rust}.glb)
  const r805TowerPass = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/structures-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'tower-teal.glb',
    candidateAssets: ['tower-teal.glb', 'tower-rust.glb'],
    skinnedMeshCount: 1,
    totalCandidateMiB: 1.7,
    maxCandidateMiB: 12.0,
    rigProfile: 'static',
    baselineFootprintWidthM: 4.19,
    candidateFootprintWidthM: 3.13,
    minFootprintReductionPct: 20,
    requiredPreservedNodes: ['CrystalCore'],
    actualNodes: ['TowerSpire', 'CrystalCore'],
  });
  const r805NotSlimmed = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/structures-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'tower-teal.glb',
    candidateAssets: ['tower-teal.glb'],
    rigProfile: 'static',
    baselineFootprintWidthM: 4.19,
    candidateFootprintWidthM: 4.1,
    minFootprintReductionPct: 20,
  });
  const r805MissingCore = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/structures-c2',
    candidateLook: 'clarity-v2',
    activeLook: 'clarity-v2',
    assetName: 'tower-teal.glb',
    candidateAssets: ['tower-teal.glb'],
    rigProfile: 'static',
    requiredPreservedNodes: ['CrystalCore'],
    actualNodes: ['TowerSpire'],
  });
  const r805InvalidFootprint = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'asset-pipeline/nano-banana/runtime',
    candidateOverlayDir: 'asset-pipeline/nano-banana/structures-c2',
    assetName: 'tower-teal.glb',
    baselineFootprintWidthM: 0,
    candidateFootprintWidthM: 3.13,
  });
  assert(
    'audits_structure_footprint_slimming_and_preserved_nodes_moba_r699',
    r805TowerPass.ok === true &&
      r805TowerPass.extraDrawCalls === 0 &&
      r805TowerPass.routedToCandidate === true &&
      r805TowerPass.footprintReductionPct === 25.3 &&
      r805TowerPass.missingPreservedNodes.length === 0 &&
      r805NotSlimmed.ok === false &&
      r805NotSlimmed.issues.includes('STRUCTURE_FOOTPRINT_NOT_REDUCED') &&
      r805MissingCore.ok === false &&
      r805MissingCore.issues.includes('MISSING_PRESERVED_STRUCTURE_NODE') &&
      r805MissingCore.missingPreservedNodes.includes('CrystalCore') &&
      r805InvalidFootprint.ok === false &&
      r805InvalidFootprint.issues.includes('INVALID_FOOTPRINT_AUDIT_INPUT'),
    JSON.stringify({ r805TowerPass, r805NotSlimmed, r805MissingCore, r805InvalidFootprint }),
  );

  // 48. R806 auditRosterSilhouetteLadder faction 3P held-weapon silhouette & boot sole grounding guard (absorbs FPS-LIke R661 tactical_operator.glb)
  const r806FpsOperatorsPass = auditRosterSilhouetteLadder(
    [
      {
        name: 'friendly_recon',
        widthToHeight: 0.44,
        heightM: 1.777,
        primitiveCount: 1,
        soleMinYM: 0.0,
        faction: 'friendly',
        heldWeaponProfile: 'carbine_suppressor_lpvo',
      },
      {
        name: 'enemy_breacher',
        widthToHeight: 0.56,
        heightM: 1.777,
        primitiveCount: 1,
        soleMinYM: 0.0,
        faction: 'enemy',
        heldWeaponProfile: 'carbine_brake_twin_mag_holo',
      },
    ],
    {
      minAdjacentRatioGap: 0.1,
      maxBundleMiB: 4.5,
      bundleMiB: 3.45,
      requireDistinctFactionWeaponProfiles: true,
      maxSoleGroundingOffsetM: 0.005,
    },
  );
  const r806SharedWeaponFail = auditRosterSilhouetteLadder(
    [
      {
        name: 'friendly_recon',
        widthToHeight: 0.44,
        heightM: 1.777,
        soleMinYM: 0.0,
        faction: 'friendly',
        heldWeaponProfile: 'generic_carbine',
      },
      {
        name: 'enemy_breacher',
        widthToHeight: 0.56,
        heightM: 1.777,
        soleMinYM: 0.0,
        faction: 'enemy',
        heldWeaponProfile: 'generic_carbine',
      },
    ],
    { requireDistinctFactionWeaponProfiles: true },
  );
  const r806FloatingSoleFail = auditRosterSilhouetteLadder(
    [
      { name: 'friendly_recon', widthToHeight: 0.44, heightM: 1.777, soleMinYM: 0.035 },
      { name: 'enemy_breacher', widthToHeight: 0.56, heightM: 1.777, soleMinYM: 0.0 },
    ],
    { maxSoleGroundingOffsetM: 0.005 },
  );
  assert(
    'audits_faction_3p_weapon_silhouette_and_sole_grounding_fps_r661',
    r806FpsOperatorsPass.ok === true &&
      r806FpsOperatorsPass.factionWeaponAudit.applicable === true &&
      r806FpsOperatorsPass.factionWeaponAudit.ok === true &&
      r806FpsOperatorsPass.soleGroundingViolations.length === 0 &&
      r806SharedWeaponFail.ok === false &&
      r806SharedWeaponFail.warnings.some((w) => w.code === 'faction_weapon_silhouette_collision') &&
      r806FloatingSoleFail.ok === false &&
      r806FloatingSoleFail.warnings.some((w) => w.code === 'sole_grounding_offset_exceeded'),
    JSON.stringify({ r806FpsOperatorsPass, r806SharedWeaponFail, r806FloatingSoleFail }),
  );

  // 49. R808 frozen-baseline file mutation guard (Star-Rush-Reborn R663 scenery.js hash-pin drift) & 3-tier structure w2h ladder (MOBA-Like R700 structures-c2/)
  const r808FrozenClean = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'assets/s1/frozen-a',
    candidateOverlayDir: 'assets/s1/runtime',
    candidateLook: 's1-craft',
    activeLook: 's1-craft',
    assetName: 's1-architecture.glb',
    candidateAssets: ['s1-architecture.glb'],
    rigProfile: 'static',
    frozenBaselineFiles: ['src/scenery.js', 'assets/s1/frozen-a/track.glb'],
    modifiedFiles: ['tools/build_s1_blender_world.py', 'assets/s1/runtime/s1-architecture.glb'],
  });
  const r808FrozenMutated = auditSideBySideCandidateAssetRouting({
    frozenRuntimeDir: 'assets/s1/frozen-a',
    candidateOverlayDir: 'assets/s1/runtime',
    candidateLook: 's1-craft',
    activeLook: 's1-craft',
    assetName: 's1-architecture.glb',
    candidateAssets: ['s1-architecture.glb'],
    rigProfile: 'static',
    frozenBaselineFiles: ['src/scenery.js'],
    modifiedFiles: ['src/scenery.js', 'assets/s1/runtime/s1-architecture.glb'],
  });
  const r808MobaStructureLadder = auditRosterSilhouetteLadder(
    [
      { name: 'tower', widthToHeight: 0.537, heightM: 5.83, primitiveCount: 1 },
      { name: 'base', widthToHeight: 0.699, heightM: 5.4, primitiveCount: 1 },
      { name: 'barracks', widthToHeight: 1.02, heightM: 3.9, primitiveCount: 1 },
    ],
    { minAdjacentRatioGap: 0.12, maxBundleMiB: 6.0, bundleMiB: 5.1092 },
  );
  assert(
    'audits_frozen_baseline_mutation_and_moba_r700_structure_ladder',
    r808FrozenClean.ok === true &&
      r808FrozenClean.mutatedFrozenFiles.length === 0 &&
      r808FrozenMutated.ok === false &&
      r808FrozenMutated.issues.includes('FROZEN_BASELINE_FILE_MUTATED') &&
      r808FrozenMutated.mutatedFrozenFiles.includes('src/scenery.js') &&
      r808MobaStructureLadder.ok === true &&
      r808MobaStructureLadder.minObservedGap >= 0.16,
    JSON.stringify({ r808FrozenClean, r808FrozenMutated, r808MobaStructureLadder }),
  );

  // 51. R889 maxGlbMiB runtime byte-budget gate + CLI --max-glb-mib validation (prevents 104.83 MiB uncompressed PNG character bloat)
  const budgetUnderRes = auditGlbBuffer(emissiveWhiteGlb, { assetName: 'slim_op.glb', maxGlbMiB: 6.5 });
  const budgetOverRes = auditGlbBuffer(emissiveWhiteGlb, { assetName: 'bloated_op.glb', maxGlbMiB: 0.00005 });
  const budgetInvalidRes = auditGlbBuffer(emissiveWhiteGlb, { assetName: 'bad_opt.glb', maxGlbMiB: -1 });
  const parsedBudgetCli = parseCliArgs(['--file', 'op.glb', '--max-glb-mib=8.0']);
  let invalidBudgetCliCaught = false;
  try {
    parseCliArgs(['--file', 'op.glb', '--max-glb-mib', '0']);
  } catch (err) {
    invalidBudgetCliCaught = String(err?.message || '').includes('invalid_cli_flag_number:--max-glb-mib');
  }
  assert(
    'enforces_max_glb_mib_budget_and_cli_validation',
    budgetUnderRes.ok === true &&
      typeof budgetUnderRes.metrics?.fileSizeMiB === 'number' &&
      budgetOverRes.ok === false &&
      budgetOverRes.errors.some((e) => e.code === 'glb_file_size_budget_exceeded') &&
      budgetInvalidRes.ok === false &&
      budgetInvalidRes.errors.some((e) => e.code === 'invalid_max_glb_mib') &&
      parsedBudgetCli.maxGlbMiB === 8.0 &&
      invalidBudgetCliCaught === true,
    JSON.stringify({ budgetUnderRes: budgetUnderRes.ok, budgetOverErrors: budgetOverRes.errors, parsedBudgetCli, invalidBudgetCliCaught }),
  );

  // 52. R893 non-finite float accessor gate (catches degenerate dUV=0 MikkTSpace NaN tangents before HalfFloat Bloom black-tile corruption)
  const nanTanBuf = Buffer.alloc(3 * 4 * 4);
  const nanTanFloats = [
    1, 0, 0, 1,
    Number.NaN, 0, 0, 1,
    0, 1, 0, 1,
  ];
  for (let i = 0; i < nanTanFloats.length; i++) nanTanBuf.writeFloatLE(nanTanFloats[i], i * 4);
  const nanTanGlb = packSyntheticGlb(
    {
      asset: { version: '2.0' },
      buffers: [{ byteLength: nanTanBuf.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: nanTanBuf.byteLength }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC4' }],
      meshes: [{ name: 'Sling_NaN_Tangent', primitives: [{ attributes: { TANGENT: 0 } }] }],
    },
    nanTanBuf,
  );
  const nanTanRes = auditGlbBuffer(nanTanGlb, { assetName: 'sling_nan.glb' });
  assert(
    'catches_non_finite_mikktspace_nan_tangent',
    cleanRes.metrics?.nonFiniteAttributeValues === 0 &&
      nanTanRes.ok === false &&
      nanTanRes.metrics?.nonFiniteAttributeValues === 1 &&
      nanTanRes.errors.some((e) => e.code === 'non_finite_accessor_values'),
    JSON.stringify({ ok: nanTanRes.ok, metrics: nanTanRes.metrics, errors: nanTanRes.errors }),
  );

  return { ok: true, passed: checks.length, total: checks.length, checks };
}

/**
 * Side-by-side Candidate GLB directory isolation & look-gated routing guard
 * (absorbs MOBA-Like R695: placing upgraded Blender 4.5 Candidate C hero GLBs in
 * `champions-c2/` OUTSIDE frozen `runtime/` so frozen A `audit-dir` has zero drift,
 * routed only under `?look=clarity-v2` with +0 DC / 1 skinned mesh per hero).
 */
export function auditSideBySideCandidateAssetRouting(opts = {}) {
  const norm = (p) => String(p || '').replace(/\\/g, '/').replace(/\/+/g, '/').replace(/^\/+|\/+$/g, '');
  const frozenDir = norm(opts.frozenRuntimeDir);
  const candDir = norm(opts.candidateOverlayDir);
  const candidateLook = String(opts.candidateLook || 'clarity-v2').trim();
  const activeLook = String(opts.activeLook || '').trim();
  const assetName = String(opts.assetName || '').trim();
  const candidateAssets = Array.isArray(opts.candidateAssets) ? opts.candidateAssets.map(String) : [];
  const skinnedMeshCount = opts.skinnedMeshCount === undefined ? 1 : Number(opts.skinnedMeshCount);
  const totalCandidateMiB = opts.totalCandidateMiB === undefined ? null : Number(opts.totalCandidateMiB);
  const maxCandidateMiB = opts.maxCandidateMiB === undefined ? 12.0 : Number(opts.maxCandidateMiB);
  const rigProfile =
    opts.rigProfile === undefined || opts.rigProfile === null || opts.rigProfile === ''
      ? null
      : String(opts.rigProfile).trim().toLowerCase();
  const boneCount = opts.boneCount === undefined || opts.boneCount === null ? null : Number(opts.boneCount);
  const isHumanoid = opts.isHumanoid === undefined || opts.isHumanoid === null ? null : Boolean(opts.isHumanoid);
  const baselineFootprintWidthM =
    opts.baselineFootprintWidthM === undefined || opts.baselineFootprintWidthM === null
      ? null
      : Number(opts.baselineFootprintWidthM);
  const candidateFootprintWidthM =
    opts.candidateFootprintWidthM === undefined || opts.candidateFootprintWidthM === null
      ? null
      : Number(opts.candidateFootprintWidthM);
  const minFootprintReductionPct =
    opts.minFootprintReductionPct === undefined || opts.minFootprintReductionPct === null
      ? 0
      : Number(opts.minFootprintReductionPct);
  const requiredPreservedNodes = Array.isArray(opts.requiredPreservedNodes)
    ? opts.requiredPreservedNodes.map((n) => String(n).trim()).filter(Boolean)
    : [];
  const actualNodesSet = new Set(
    Array.isArray(opts.actualNodes) ? opts.actualNodes.map((n) => String(n).trim()).filter(Boolean) : [],
  );
  const frozenBaselineFiles = Array.isArray(opts.frozenBaselineFiles)
    ? opts.frozenBaselineFiles.map(norm).filter(Boolean)
    : [];
  const modifiedFilesSet = new Set(
    Array.isArray(opts.modifiedFiles) ? opts.modifiedFiles.map(norm).filter(Boolean) : [],
  );
  const issues = [];

  if (!frozenDir || !candDir) {
    return {
      ok: false,
      extraDrawCalls: 0,
      routedToCandidate: false,
      resolvedPath: '',
      issues: ['INVALID_ROUTING_DIRS'],
    };
  }
  if (!assetName) {
    return {
      ok: false,
      extraDrawCalls: 0,
      routedToCandidate: false,
      resolvedPath: '',
      issues: ['MISSING_ASSET_NAME'],
    };
  }
  if (
    frozenDir === candDir ||
    candDir.startsWith(`${frozenDir}/`) ||
    frozenDir.startsWith(`${candDir}/`)
  ) {
    issues.push('CANDIDATE_POLLUTES_FROZEN_RUNTIME_DIR');
  }
  if (!Number.isFinite(skinnedMeshCount) || skinnedMeshCount < 1 || skinnedMeshCount > 1) {
    issues.push('CANDIDATE_EXCEEDS_SINGLE_SKINNED_MESH_DC_BUDGET');
  }
  if (totalCandidateMiB !== null && (!Number.isFinite(totalCandidateMiB) || totalCandidateMiB > maxCandidateMiB)) {
    issues.push('CANDIDATE_BUNDLE_MIB_EXCEEDED');
  }
  if (rigProfile !== null) {
    const validProfiles = new Set(['character', 'horde_unit', 'vehicle', 'static']);
    if (!validProfiles.has(rigProfile)) {
      issues.push('INVALID_RIG_PROFILE');
    } else {
      if (isHumanoid === false && rigProfile === 'character') {
        issues.push('NON_HUMANOID_REQUIRES_HORDE_UNIT_PROFILE');
      }
      if (rigProfile === 'horde_unit' && boneCount !== null && (!Number.isFinite(boneCount) || boneCount < 2 || boneCount > 24)) {
        issues.push('HORDE_UNIT_BONE_BUDGET_OUT_OF_RANGE');
      }
    }
  }
  let footprintReductionPct = null;
  if (baselineFootprintWidthM !== null || candidateFootprintWidthM !== null) {
    if (
      baselineFootprintWidthM === null ||
      candidateFootprintWidthM === null ||
      !Number.isFinite(baselineFootprintWidthM) ||
      baselineFootprintWidthM <= 0 ||
      !Number.isFinite(candidateFootprintWidthM) ||
      candidateFootprintWidthM <= 0 ||
      !Number.isFinite(minFootprintReductionPct) ||
      minFootprintReductionPct < 0
    ) {
      issues.push('INVALID_FOOTPRINT_AUDIT_INPUT');
    } else {
      footprintReductionPct = Number(
        (((baselineFootprintWidthM - candidateFootprintWidthM) / baselineFootprintWidthM) * 100).toFixed(2),
      );
      if (footprintReductionPct < minFootprintReductionPct - 1e-6) {
        issues.push('STRUCTURE_FOOTPRINT_NOT_REDUCED');
      }
    }
  }
  const missingPreservedNodes = requiredPreservedNodes.filter((n) => !actualNodesSet.has(n));
  if (missingPreservedNodes.length > 0) {
    issues.push('MISSING_PRESERVED_STRUCTURE_NODE');
  }
  const mutatedFrozenFiles = frozenBaselineFiles.filter((f) => modifiedFilesSet.has(f));
  if (mutatedFrozenFiles.length > 0) {
    issues.push('FROZEN_BASELINE_FILE_MUTATED');
  }

  const routedToCandidate =
    issues.length === 0 && activeLook === candidateLook && candidateAssets.includes(assetName);
  const resolvedPath = `${routedToCandidate ? candDir : frozenDir}/${assetName}`;

  return {
    ok: issues.length === 0,
    extraDrawCalls: 0,
    routedToCandidate,
    resolvedPath,
    frozenRuntimeDir: frozenDir,
    candidateOverlayDir: candDir,
    rigProfile,
    footprintReductionPct,
    missingPreservedNodes,
    mutatedFrozenFiles,
    issues,
  };
}

/**
 * Multi-archetype GLB roster silhouette widthToHeight ladder audit (absorbs MOBA-Like R680 & R684).
 * Verifies that every adjacent archetype pair in sorted widthToHeight order maintains
 * >= minAdjacentRatioGap (default 0.10; MOBA-Like R680 verified 0.535/0.689/0.798/0.940 -> gap >= 0.109;
 * R684 minion ladder verified 0.47/0.86/1.21 -> gap >= 0.35), enforces single-primitive draw-call
 * discipline, optional total bundle MiB budget, and optional height subordination below a parent/hero
 * tier (heroMinHeightM - minHeroHeightClearanceM; R684 minions <= 1.99m vs shortest hero kael 2.44m).
 */
export function auditRosterSilhouetteLadder(rosterEntries, opts = {}) {
  const minAdjacentRatioGap = opts.minAdjacentRatioGap === undefined ? 0.1 : Number(opts.minAdjacentRatioGap);
  const maxBundleMiB = opts.maxBundleMiB === undefined ? 48 : Number(opts.maxBundleMiB);
  const maxPrimitivesPerActor = opts.maxPrimitivesPerActor === undefined ? 1 : Number(opts.maxPrimitivesPerActor);
  const explicitBundleMiB = opts.bundleMiB === undefined || opts.bundleMiB === null ? null : Number(opts.bundleMiB);
  const heroMinHeightM =
    opts.heroMinHeightM === undefined || opts.heroMinHeightM === null ? null : Number(opts.heroMinHeightM);
  const minHeroHeightClearanceM =
    opts.minHeroHeightClearanceM === undefined ? 0.45 : Number(opts.minHeroHeightClearanceM);
  const maxSoleGroundingOffsetM =
    opts.maxSoleGroundingOffsetM === undefined ? 0.005 : Number(opts.maxSoleGroundingOffsetM);
  const requireDistinctFactionWeaponProfiles = Boolean(opts.requireDistinctFactionWeaponProfiles);

  const emptySubordination = { applicable: false, ok: false, violations: [] };
  if (
    !Number.isFinite(minAdjacentRatioGap) ||
    minAdjacentRatioGap <= 0 ||
    !Number.isFinite(maxBundleMiB) ||
    maxBundleMiB <= 0 ||
    !Number.isInteger(maxPrimitivesPerActor) ||
    maxPrimitivesPerActor <= 0 ||
    (explicitBundleMiB !== null && (!Number.isFinite(explicitBundleMiB) || explicitBundleMiB < 0)) ||
    !Number.isFinite(minHeroHeightClearanceM) ||
    minHeroHeightClearanceM < 0 ||
    !Number.isFinite(maxSoleGroundingOffsetM) ||
    maxSoleGroundingOffsetM < 0 ||
    (heroMinHeightM !== null && (!Number.isFinite(heroMinHeightM) || heroMinHeightM <= minHeroHeightClearanceM))
  ) {
    return {
      ok: false,
      error: 'invalid_roster_silhouette_input',
      sortedLadder: [],
      minObservedGap: null,
      overlaps: [],
      heightSubordination: emptySubordination,
      warnings: [],
    };
  }

  if (!Array.isArray(rosterEntries) || rosterEntries.length < 2) {
    return {
      ok: false,
      error: 'missing_roster_entries',
      sortedLadder: [],
      minObservedGap: null,
      overlaps: [],
      heightSubordination: emptySubordination,
      warnings: [],
    };
  }

  const parsed = [];
  const warnings = [];
  const soleGroundingViolations = [];
  let summedMiB = 0;
  let hasFileSizes = false;

  for (let i = 0; i < rosterEntries.length; i += 1) {
    const e = rosterEntries[i];
    if (!e || typeof e !== 'object') {
      return {
        ok: false,
        error: 'invalid_roster_silhouette_input',
        sortedLadder: [],
        minObservedGap: null,
        overlaps: [],
        heightSubordination: emptySubordination,
        warnings: [],
      };
    }
    const name = String(e.name || `actor_${i}`);
    let wth = null;
    let heightM = null;
    if (e.heightM !== undefined && e.heightM !== null) {
      heightM = Number(e.heightM);
      if (!Number.isFinite(heightM) || heightM <= 0) {
        return {
          ok: false,
          error: 'invalid_roster_silhouette_input',
          sortedLadder: [],
          minObservedGap: null,
          overlaps: [],
          heightSubordination: emptySubordination,
          warnings: [],
        };
      }
    }
    if (e.widthToHeight !== undefined && e.widthToHeight !== null) {
      wth = Number(e.widthToHeight);
      if (heightM === null && Array.isArray(e.spanXYZ) && e.spanXYZ.length === 3) {
        const sy = Number(e.spanXYZ[1]);
        if (Number.isFinite(sy) && sy > 0) heightM = sy;
      }
    } else if (Array.isArray(e.spanXYZ) && e.spanXYZ.length === 3) {
      const [sx, sy, sz] = e.spanXYZ.map(Number);
      if (!Number.isFinite(sx) || !Number.isFinite(sy) || !Number.isFinite(sz) || sx <= 0 || sy <= 0 || sz <= 0) {
        return {
          ok: false,
          error: 'invalid_roster_silhouette_input',
          sortedLadder: [],
          minObservedGap: null,
          overlaps: [],
          heightSubordination: emptySubordination,
          warnings: [],
        };
      }
      wth = Math.max(sx, sz) / sy;
      if (heightM === null) heightM = sy;
    }
    if (wth === null || !Number.isFinite(wth) || wth <= 0) {
      return {
        ok: false,
        error: 'invalid_roster_silhouette_input',
        sortedLadder: [],
        minObservedGap: null,
        overlaps: [],
        heightSubordination: emptySubordination,
        warnings: [],
      };
    }
    const prims = e.primitiveCount === undefined || e.primitiveCount === null ? 1 : Number(e.primitiveCount);
    if (!Number.isInteger(prims) || prims <= 0) {
      return {
        ok: false,
        error: 'invalid_roster_silhouette_input',
        sortedLadder: [],
        minObservedGap: null,
        overlaps: [],
        heightSubordination: emptySubordination,
        warnings: [],
      };
    }
    if (prims > maxPrimitivesPerActor) {
      warnings.push({
        code: 'excessive_actor_primitives',
        actor: name,
        primitiveCount: prims,
        maxPrimitivesPerActor,
      });
    }
    if (e.fileSizeMiB !== undefined && e.fileSizeMiB !== null) {
      const sz = Number(e.fileSizeMiB);
      if (!Number.isFinite(sz) || sz < 0) {
        return {
          ok: false,
          error: 'invalid_roster_silhouette_input',
          sortedLadder: [],
          minObservedGap: null,
          overlaps: [],
          heightSubordination: emptySubordination,
          warnings: [],
        };
      }
      summedMiB += sz;
      hasFileSizes = true;
    }
    if (e.soleMinYM !== undefined && e.soleMinYM !== null) {
      const soleY = Number(e.soleMinYM);
      if (!Number.isFinite(soleY)) {
        return {
          ok: false,
          error: 'invalid_roster_silhouette_input',
          sortedLadder: [],
          minObservedGap: null,
          overlaps: [],
          heightSubordination: emptySubordination,
          warnings: [],
        };
      }
      if (Math.abs(soleY) > maxSoleGroundingOffsetM + 1e-9) {
        const sv = { actor: name, soleMinYM: Number(soleY.toFixed(4)), maxSoleGroundingOffsetM };
        soleGroundingViolations.push(sv);
        warnings.push({ code: 'sole_grounding_offset_exceeded', ...sv });
      }
    }
    parsed.push({
      name,
      widthToHeight: Number(wth.toFixed(4)),
      heightM: heightM !== null ? Number(heightM.toFixed(4)) : null,
      primitiveCount: prims,
      faction: e.faction !== undefined && e.faction !== null ? String(e.faction).trim().toLowerCase() : null,
      heldWeaponProfile:
        e.heldWeaponProfile !== undefined && e.heldWeaponProfile !== null
          ? String(e.heldWeaponProfile).trim().toLowerCase()
          : null,
    });
  }

  let factionWeaponAudit = { applicable: false, ok: true, distinctFactions: [], collisions: [] };
  if (requireDistinctFactionWeaponProfiles) {
    const profileToFactions = new Map();
    const factionSet = new Set();
    const collisions = [];
    for (const p of parsed) {
      if (!p.faction || !p.heldWeaponProfile) {
        warnings.push({ code: 'missing_faction_weapon_profile', actor: p.name });
        continue;
      }
      factionSet.add(p.faction);
      if (!profileToFactions.has(p.heldWeaponProfile)) {
        profileToFactions.set(p.heldWeaponProfile, new Set());
      }
      profileToFactions.get(p.heldWeaponProfile).add(p.faction);
    }
    for (const [weaponProfile, fSet] of profileToFactions.entries()) {
      if (fSet.size > 1) {
        const c = { weaponProfile, factions: [...fSet].sort() };
        collisions.push(c);
        warnings.push({ code: 'faction_weapon_silhouette_collision', ...c });
      }
    }
    factionWeaponAudit = {
      applicable: true,
      ok: collisions.length === 0 && !warnings.some((w) => w.code === 'missing_faction_weapon_profile'),
      distinctFactions: [...factionSet].sort(),
      collisions,
    };
  }

  let heightSubordination = { applicable: false, ok: true, violations: [] };
  if (heroMinHeightM !== null) {
    if (parsed.some((p) => p.heightM === null)) {
      return {
        ok: false,
        error: 'missing_height_for_subordination',
        sortedLadder: [],
        minObservedGap: null,
        overlaps: [],
        heightSubordination: { applicable: true, ok: false, heroMinHeightM, minHeroHeightClearanceM, violations: [] },
        warnings: [],
      };
    }
    const maxAllowedHeightM = Number((heroMinHeightM - minHeroHeightClearanceM).toFixed(4));
    let maxObservedHeightM = 0;
    const violations = [];
    for (const p of parsed) {
      if (p.heightM > maxObservedHeightM) maxObservedHeightM = p.heightM;
      if (p.heightM > maxAllowedHeightM + 1e-6) {
        const v = {
          actor: p.name,
          heightM: p.heightM,
          maxAllowedHeightM,
          excessM: Number((p.heightM - maxAllowedHeightM).toFixed(4)),
        };
        violations.push(v);
        warnings.push({ code: 'height_subordination_violation', ...v });
      }
    }
    heightSubordination = {
      applicable: true,
      ok: violations.length === 0,
      heroMinHeightM,
      minHeroHeightClearanceM,
      maxAllowedHeightM,
      maxObservedHeightM: Number(maxObservedHeightM.toFixed(4)),
      violations,
    };
  }

  parsed.sort((a, b) => a.widthToHeight - b.widthToHeight);
  let minObservedGap = Infinity;
  const overlaps = [];
  for (let i = 1; i < parsed.length; i += 1) {
    const gap = Number((parsed[i].widthToHeight - parsed[i - 1].widthToHeight).toFixed(4));
    if (gap < minObservedGap) minObservedGap = gap;
    if (gap < minAdjacentRatioGap - 1e-9) {
      const entry = { pair: [parsed[i - 1].name, parsed[i].name], gap, minRequiredGap: minAdjacentRatioGap };
      overlaps.push(entry);
      warnings.push({ code: 'silhouette_ladder_overlap', ...entry });
    }
  }

  const totalBundleMiB = explicitBundleMiB !== null ? explicitBundleMiB : hasFileSizes ? Number(summedMiB.toFixed(3)) : null;
  if (totalBundleMiB !== null && totalBundleMiB > maxBundleMiB + 1e-9) {
    warnings.push({ code: 'roster_bundle_mib_overrun', totalBundleMiB, maxBundleMiB });
  }

  return {
    ok: warnings.length === 0,
    error: null,
    sortedLadder: parsed,
    minObservedGap: Number.isFinite(minObservedGap) ? minObservedGap : null,
    totalBundleMiB,
    maxBundleMiB,
    overlaps,
    heightSubordination,
    soleGroundingViolations,
    factionWeaponAudit,
    warnings,
  };
}

/**
 * GLB-height-to-overhead-UI-bar clearance invariant (absorbs MOBA-Like R681).
 * Verifies that every actor's scaled GLB POSITION Y-span (aabbSpanY * scaleY) plus optional
 * minClearanceM fits strictly within the declared overhead UI visualHeight so floating
 * healthbars never slice through raised Blender crowns/weapons during casts.
 */
export function auditGlbOverheadClearance(actorSpecs, opts = {}) {
  const minClearanceM = opts.minClearanceM === undefined ? 0.0 : Number(opts.minClearanceM);
  if (!Number.isFinite(minClearanceM) || minClearanceM < 0) {
    return {
      ok: false,
      error: 'invalid_overhead_clearance_input',
      checkedActors: 0,
      offenders: [],
      warnings: [],
    };
  }
  if (!Array.isArray(actorSpecs) || actorSpecs.length === 0) {
    return {
      ok: false,
      error: 'missing_overhead_clearance_entries',
      checkedActors: 0,
      offenders: [],
      warnings: [],
    };
  }
  const offenders = [];
  const warnings = [];
  for (let i = 0; i < actorSpecs.length; i += 1) {
    const e = actorSpecs[i];
    if (!e || typeof e !== 'object') {
      return {
        ok: false,
        error: 'invalid_overhead_clearance_input',
        checkedActors: 0,
        offenders: [],
        warnings: [],
      };
    }
    const name = String(e.name || `actor_${i}`);
    const spanY = Number(e.aabbSpanY);
    const scaleY = e.scaleY === undefined || e.scaleY === null ? 1 : Number(e.scaleY);
    const visualHeight = Number(e.visualHeight);
    if (
      !Number.isFinite(spanY) ||
      spanY <= 0 ||
      !Number.isFinite(scaleY) ||
      scaleY <= 0 ||
      !Number.isFinite(visualHeight) ||
      visualHeight <= 0
    ) {
      return {
        ok: false,
        error: 'invalid_overhead_clearance_input',
        checkedActors: 0,
        offenders: [],
        warnings: [],
      };
    }
    const scaledHeightM = Number((spanY * scaleY).toFixed(4));
    const requiredVisualHeightM = Number((scaledHeightM + minClearanceM).toFixed(4));
    if (visualHeight + 1e-6 < requiredVisualHeightM) {
      const deficitM = Number((requiredVisualHeightM - visualHeight).toFixed(4));
      const offender = { name, scaledHeightM, visualHeight, requiredVisualHeightM, deficitM };
      offenders.push(offender);
      warnings.push({
        code: 'overhead_bar_crown_clip',
        ...offender,
        message: `${name} scaled GLB height ${scaledHeightM}m + clearance ${minClearanceM}m exceeds visualHeight ${visualHeight}m by ${deficitM}m`,
      });
    }
  }
  return {
    ok: offenders.length === 0,
    error: null,
    checkedActors: actorSpecs.length,
    minClearanceM,
    offenders,
    warnings,
  };
}

export const PREFLIGHT_CLI_VALUE_FLAGS = Object.freeze([
  '--file',
  '--dir',
  '--micro-prop-max-extent',
  '--micro-prop-max-tris',
  '--max-glb-mib',
]);

export const PREFLIGHT_CLI_BOOL_FLAGS = Object.freeze([
  '--help',
  '-h',
  '--selftest',
  '--recursive',
  '-r',
  '--stylized',
  '--allow-meshopt',
  '--require-color0',
  '--fail-on-micro-prop-bloat',
  '--hero-viewmodel',
  '--json',
]);

export function parseCliArgs(argv = []) {
  if (!Array.isArray(argv)) {
    throw new Error('invalid_cli_argv: expected array');
  }
  const args = {
    help: false,
    selftest: false,
    file: null,
    dir: null,
    recursive: false,
    stylized: false,
    allowMeshopt: false,
    requireColor0: false,
    failOnMicroPropBloat: false,
    heroViewmodel: false,
    microPropMaxExtent: 0.5,
    microPropMaxTris: 250,
    maxGlbMiB: null,
    json: false,
  };
  const valueSet = new Set(PREFLIGHT_CLI_VALUE_FLAGS);
  const boolSet = new Set(PREFLIGHT_CLI_BOOL_FLAGS);
  for (let i = 0; i < argv.length; i++) {
    const raw = String(argv[i]);
    const eqIdx = raw.indexOf('=');
    const flag = eqIdx >= 0 ? raw.slice(0, eqIdx) : raw;
    const hasInlineVal = eqIdx >= 0;
    if (boolSet.has(flag)) {
      if (hasInlineVal) {
        throw new Error(`unexpected_cli_flag_value:${flag}`);
      }
      if (flag === '--help' || flag === '-h') args.help = true;
      else if (flag === '--selftest') args.selftest = true;
      else if (flag === '--recursive' || flag === '-r') args.recursive = true;
      else if (flag === '--stylized') args.stylized = true;
      else if (flag === '--allow-meshopt') args.allowMeshopt = true;
      else if (flag === '--require-color0') args.requireColor0 = true;
      else if (flag === '--fail-on-micro-prop-bloat') args.failOnMicroPropBloat = true;
      else if (flag === '--hero-viewmodel') args.heroViewmodel = true;
      else if (flag === '--json') args.json = true;
      continue;
    }
    if (valueSet.has(flag)) {
      let val;
      if (hasInlineVal) {
        val = raw.slice(eqIdx + 1);
      } else {
        const next = argv[i + 1];
        if (next === undefined || String(next).startsWith('-')) {
          throw new Error(`missing_cli_flag_value:${flag}`);
        }
        val = String(argv[++i]);
      }
      if (!val.trim()) {
        throw new Error(`missing_cli_flag_value:${flag}`);
      }
      if (flag === '--file') args.file = val;
      else if (flag === '--dir') args.dir = val;
      else if (flag === '--micro-prop-max-extent') {
        const n = Number(val);
        if (!Number.isFinite(n) || n <= 0) throw new Error(`invalid_cli_flag_number:${flag}=${val}`);
        args.microPropMaxExtent = n;
      } else if (flag === '--micro-prop-max-tris') {
        const n = Number(val);
        if (!Number.isFinite(n) || n <= 0) throw new Error(`invalid_cli_flag_number:${flag}=${val}`);
        args.microPropMaxTris = n;
      } else if (flag === '--max-glb-mib') {
        const n = Number(val);
        if (!Number.isFinite(n) || n <= 0) throw new Error(`invalid_cli_flag_number:${flag}=${val}`);
        args.maxGlbMiB = n;
      }
      continue;
    }
    throw new Error(`unknown_cli_flag:${raw}`);
  }
  return args;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const usageText =
    'Usage: node game_b_glb_preflight.mjs --help | --selftest | --file <asset.glb> | --dir <glb_dir> [--recursive] [--stylized] [--allow-meshopt] [--require-color0] [--fail-on-micro-prop-bloat] [--hero-viewmodel] [--micro-prop-max-extent <m>] [--micro-prop-max-tris <n>] [--max-glb-mib <n>] [--json] (both --flag value and --flag=value supported)';
  let args;
  try {
    args = parseCliArgs(process.argv.slice(2));
  } catch (err) {
    console.error(JSON.stringify({ ok: false, error: err?.message || String(err), usage: usageText }));
    process.exit(2);
  }
  if (args.help) {
    console.log(usageText);
    process.exit(0);
  }
  const auditOpts = {
    stylizedMode: args.stylized,
    allowMeshopt: args.allowMeshopt,
    requireColor0: args.requireColor0,
    failOnMicroPropBloat: args.failOnMicroPropBloat,
    heroViewmodel: args.heroViewmodel,
    microPropMaxExtent: args.microPropMaxExtent,
    microPropMaxTris: args.microPropMaxTris,
    maxGlbMiB: args.maxGlbMiB,
  };
  if (args.selftest) {
    const res = runSelfTest();
    console.log(JSON.stringify(res, null, 2));
    process.exit(res.ok ? 0 : 1);
  } else if (args.file) {
    const res = auditGlbFile(args.file, auditOpts);
    console.log(JSON.stringify(res, null, 2));
    process.exit(res.ok ? 0 : 1);
  } else if (args.dir) {
    const res = auditGlbDirectory(args.dir, { recursive: args.recursive, ...auditOpts });
    console.log(JSON.stringify(res, null, 2));
    process.exit(res.ok ? 0 : 1);
  } else {
    console.error(usageText);
    process.exit(2);
  }
}
