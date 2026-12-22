#!/usr/bin/env python3
"""Zero-dependency Art Bible & PBR/BYTE_COLOR Consistency Gate (pure stdlib).

Catches cross-repo stylized/PBR visual regressions before GPU capture:
  1) Over-unit albedo (baseColorFactor channel > 1.0 -> blown-out plastic rock/walls)
  2) Stylized metal plastic sheen (metalness >= 0.40 & roughness < 0.30, or envMapIntensity > 0.95)
  3) Matte dielectric waxiness (stone/cloth/ground roughness < 0.55)
  4) BYTE_COLOR sRGB vertex AO dark-crush (min sRGB luminance < 0.56 -> < 0.28 linear)
  5) Oversized SkinnedMesh GLB binary (> 6.5 MiB default budget)

Usage:
  python3 art_bible_pbr_consistency_gate.py --input path/to/asset.glb --sample-textures
  python3 art_bible_pbr_consistency_gate.py --input path/to/asset.gltf
  python3 art_bible_pbr_consistency_gate.py --input path/to/manifest.json --json
  python3 art_bible_pbr_consistency_gate.py --selftest
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import struct
import sys
import tempfile
import urllib.parse
import zlib
from pathlib import Path
from typing import Any

try:
    from PIL import Image as _PIL_Image  # type: ignore
except Exception:
    _PIL_Image = None

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

MAX_SKINNED_BYTES = int(6.5 * 1024 * 1024)
MIN_BYTE_COLOR_AO_SRGB = 0.56
STYLIZED_METAL_MIN_ROUGHNESS = 0.30
STYLIZED_METAL_MAX_ENV = 0.95
MATTE_DIELECTRIC_MIN_ROUGHNESS = 0.55
TEX_MATTE_MEDIAN_MIN_ROUGHNESS = 0.50
TEX_STYLIZED_METAL_MEDIAN_MIN_ROUGHNESS = 0.28
TEX_LOW_P10_ROUGHNESS_WARN = 0.20
TEX_GUTTER_BLACK_WARN_FRAC = 0.05

MATTE_ROLE_HINTS = ("stone", "fort", "plinth", "wall", "ground", "cloth", "fabric", "wood", "rock", "dielectric_matte")
METAL_ROLE_HINTS = ("steel", "bronze", "iron", "gold", "armor", "metal", "weapon", "stylized_metal")
EMISSIVE_ROLE_HINTS = ("crystal", "gem", "rune", "emissive", "glow")
_GLASS_NAME_TOKENS = (
    "glass",
    "window",
    "lens",
    "mirror",
    "visor",
    "optic",
    "pane",
    "bulb",
    "transmissive",
    "water",
)


def _is_specular_or_glass_material(mat: dict[str, Any]) -> bool:
    """Detect glass/mirror/transmissive materials whose rough<=2/255 pixels are intentional."""
    exts = mat.get("extensions") or {}
    if isinstance(exts, dict) and "KHR_materials_transmission" in exts:
        return True
    if str(mat.get("alphaMode") or "").upper() == "BLEND":
        return True
    name = str(mat.get("name") or "").lower()
    return any(tok in name for tok in _GLASS_NAME_TOKENS)


def _has_nonzero_emissive(mat: dict[str, Any]) -> bool:
    emissive = mat.get("emissiveFactor")
    if isinstance(emissive, list) and any(float(c) > 1e-4 for c in emissive[:3]):
        return True
    return False


def _srgb_to_linear(v: float) -> float:
    return math.pow(max(0.0, min(1.0, v)), 2.2)


def _infer_role(name: str, explicit_role: str | None, mat: dict[str, Any] | None = None) -> str:
    if explicit_role:
        return explicit_role.lower().strip()
    low = (name or "").lower()
    if any(k in low for k in EMISSIVE_ROLE_HINTS) or (mat is not None and _has_nonzero_emissive(mat)):
        return "emissive_or_gem"
    if any(k in low for k in METAL_ROLE_HINTS):
        return "stylized_metal"
    if any(k in low for k in MATTE_ROLE_HINTS):
        return "dielectric_matte"
    return "generic"


def _audit_material_dict(mat: dict[str, Any], asset_name: str, style: str, findings: list[dict[str, Any]]) -> None:
    mat_name = str(mat.get("name", "<unnamed>"))
    role = _infer_role(mat_name, mat.get("role"), mat)
    pbr = mat.get("pbrMetallicRoughness") or {}

    base_color = mat.get("baseColorFactor", pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0]))
    if isinstance(base_color, list) and len(base_color) >= 3:
        max_rgb = max(float(c) for c in base_color[:3])
        if max_rgb > 1.0 + 1e-4:
            findings.append({
                "severity": "error",
                "code": "over_unit_albedo",
                "asset": asset_name,
                "material": mat_name,
                "detail": f"baseColorFactor max RGB {max_rgb:.3f} > 1.0 (causes blown-out plastic albedo)",
            })

    metalness = float(mat.get("metallicFactor", pbr.get("metallicFactor", 1.0)))
    roughness = float(mat.get("roughnessFactor", pbr.get("roughnessFactor", 1.0)))
    env_intensity = mat.get("envMapIntensity")

    if style == "stylized" and (metalness >= 0.40 or role == "stylized_metal"):
        if roughness < STYLIZED_METAL_MIN_ROUGHNESS:
            findings.append({
                "severity": "error",
                "code": "stylized_metal_plastic_sheen",
                "asset": asset_name,
                "material": mat_name,
                "detail": (
                    f"roughness={roughness:.3f} < {STYLIZED_METAL_MIN_ROUGHNESS:.2f} "
                    f"(metalness={metalness:.2f}); stylized metal needs 0.34-0.46 to avoid plastic glare"
                ),
            })
        if env_intensity is not None and float(env_intensity) > STYLIZED_METAL_MAX_ENV:
            findings.append({
                "severity": "error",
                "code": "env_map_overbright",
                "asset": asset_name,
                "material": mat_name,
                "detail": (
                    f"envMapIntensity={float(env_intensity):.2f} > {STYLIZED_METAL_MAX_ENV:.2f} "
                    "on stylized metal blows out sunset speculars"
                ),
            })

    if role == "dielectric_matte" and roughness < MATTE_DIELECTRIC_MIN_ROUGHNESS:
        findings.append({
            "severity": "error",
            "code": "matte_dielectric_waxy",
            "asset": asset_name,
            "material": mat_name,
            "detail": f"roughness={roughness:.3f} < {MATTE_DIELECTRIC_MIN_ROUGHNESS:.2f} on matte dielectric ({mat_name})",
        })

    if mat.get("vertexAoMinSrgb") is not None:
        ao_srgb = float(mat["vertexAoMinSrgb"])
        if ao_srgb < MIN_BYTE_COLOR_AO_SRGB:
            findings.append({
                "severity": "error",
                "code": "byte_color_ao_dark_crush",
                "asset": asset_name,
                "material": mat_name,
                "detail": (
                    f"BYTE_COLOR vertex AO min sRGB={ao_srgb:.3f} (~{_srgb_to_linear(ao_srgb):.3f} linear) "
                    f"< {MIN_BYTE_COLOR_AO_SRGB:.2f} floor (crushes stone/masonry to pitch black)"
                ),
            })


def _parse_glb(data: bytes) -> tuple[dict[str, Any], bytes]:
    if len(data) < 20:
        raise ValueError(f"GLB too small ({len(data)} bytes)")
    magic, version, declared_len = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC:
        raise ValueError(f"Invalid GLB magic 0x{magic:08x}")
    if version != 2:
        raise ValueError(f"Unsupported glTF version {version}")
    if declared_len > len(data):
        raise ValueError(f"Truncated GLB ({declared_len} > {len(data)})")

    offset = 12
    gltf: dict[str, Any] | None = None
    bin_chunk = b""
    while offset + 8 <= declared_len:
        chunk_len, chunk_type = struct.unpack_from("<II", data, offset)
        start = offset + 8
        end = start + chunk_len
        if end > declared_len:
            raise ValueError("GLB chunk exceeds declared length")
        if chunk_type == CHUNK_JSON and gltf is None:
            gltf = json.loads(data[start:end].rstrip(b"\x00").decode("utf-8"))
        elif chunk_type == CHUNK_BIN and not bin_chunk:
            bin_chunk = data[start:end]
        offset = end
    if gltf is None:
        raise ValueError("GLB missing JSON chunk")
    return gltf, bin_chunk


def _sample_color0_min_srgb(gltf: dict[str, Any], bin_chunk: bytes, accessor_idx: int) -> float | None:
    accessors = gltf.get("accessors") or []
    views = gltf.get("bufferViews") or []
    if accessor_idx < 0 or accessor_idx >= len(accessors):
        return None
    acc = accessors[accessor_idx]
    bv_idx = acc.get("bufferView")
    if bv_idx is None or bv_idx >= len(views):
        return None
    bv = views[bv_idx]
    acc_type = acc.get("type", "")
    comp_type = acc.get("componentType")
    count = int(acc.get("count", 0))
    if count <= 0 or acc_type not in ("VEC3", "VEC4"):
        return None
    ncomp = 3 if acc_type == "VEC3" else 4
    base_off = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride", 0))
    min_lum = 1.0
    if comp_type == 5121:  # UNSIGNED_BYTE (BYTE_COLOR)
        step = stride if stride >= ncomp else ncomp
        for i in range(min(count, 4096)):
            pos = base_off + i * step
            if pos + ncomp > len(bin_chunk):
                break
            r, g, b = (bin_chunk[pos] / 255.0, bin_chunk[pos + 1] / 255.0, bin_chunk[pos + 2] / 255.0)
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            if lum < min_lum:
                min_lum = lum
        return min_lum
    if comp_type == 5126:  # FLOAT
        step = stride if stride >= ncomp * 4 else ncomp * 4
        for i in range(min(count, 4096)):
            pos = base_off + i * step
            if pos + ncomp * 4 > len(bin_chunk):
                break
            r, g, b = struct.unpack_from("<fff", bin_chunk, pos)
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            if lum < min_lum:
                min_lum = lum
        return min_lum
    return None


def _load_gltf_buffers(gltf: dict[str, Any], base_dir: Path) -> tuple[bytes, int]:
    """Load buffer 0 bytes (for COLOR_0 sampling) and sum external buffer sizes."""
    bin_chunk = b""
    ext_bytes = 0
    for idx, buf in enumerate(gltf.get("buffers") or []):
        uri = buf.get("uri")
        if not isinstance(uri, str) or not uri:
            continue
        if uri.startswith("data:"):
            comma = uri.find(",")
            if comma != -1:
                header, payload = uri[:comma], uri[comma + 1 :]
                if ";base64" in header and idx == 0:
                    try:
                        bin_chunk = base64.b64decode(payload)
                    except Exception:
                        pass
            continue
        buf_path = base_dir / uri
        if buf_path.is_file():
            data = buf_path.read_bytes()
            ext_bytes += len(data)
            if idx == 0:
                bin_chunk = data
    return bin_chunk, ext_bytes


def _resolve_texture_source_index(tex: dict[str, Any]) -> int | None:
    src_idx = tex.get("source")
    if src_idx is None:
        exts = tex.get("extensions")
        if isinstance(exts, dict):
            webp_ext = exts.get("EXT_texture_webp")
            if isinstance(webp_ext, dict):
                src_idx = webp_ext.get("source")
    if isinstance(src_idx, bool) or not isinstance(src_idx, int):
        return None
    return src_idx


def _load_gltf_image_bytes(
    gltf: dict[str, Any], bin_chunk: bytes, base_dir: Path, tex_index: int
) -> tuple[bytes | None, str]:
    textures = gltf.get("textures") or []
    images = gltf.get("images") or []
    if tex_index < 0 or tex_index >= len(textures):
        return None, f"texture[{tex_index}] out of range"
    tex = textures[tex_index]
    src_idx = _resolve_texture_source_index(tex)
    if src_idx is None or src_idx < 0 or src_idx >= len(images):
        return None, f"texture[{tex_index}] missing image source"
    img = images[src_idx]
    bv_idx = img.get("bufferView")
    if bv_idx is not None and bin_chunk:
        views = gltf.get("bufferViews") or []
        if 0 <= bv_idx < len(views):
            bv = views[bv_idx]
            start = int(bv.get("byteOffset", 0))
            end = start + int(bv.get("byteLength", 0))
            if 0 <= start < end <= len(bin_chunk):
                return bin_chunk[start:end], str(img.get("name") or f"bufferView:{bv_idx}")
    uri = img.get("uri")
    if isinstance(uri, str) and uri:
        if uri.startswith("data:"):
            comma = uri.find(",")
            if comma != -1 and ";base64" in uri[:comma]:
                try:
                    return base64.b64decode(uri[comma + 1 :]), "data-uri"
                except Exception as exc:
                    return None, f"invalid data URI: {exc}"
        img_path = base_dir / uri
        if img_path.is_file():
            return img_path.read_bytes(), str(uri)
        return None, f"external image missing: {uri}"
    return None, f"image[{src_idx}] has no readable source"


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def _sample_mr_texture_stats(
    image_bytes: bytes, roughness_factor: float, metalness_factor: float
) -> dict[str, float] | None:
    if _PIL_Image is None:
        return None
    with _PIL_Image.open(io.BytesIO(image_bytes)) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        max_dim = max(w, h)
        if max_dim > 128:
            scale = 128.0 / max_dim
            rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        pixels = list(rgb.get_flattened_data() if hasattr(rgb, "get_flattened_data") else rgb.getdata())
    if not pixels:
        return None
    rough_vals = sorted((px[1] / 255.0) * roughness_factor for px in pixels)
    metal_vals = sorted((px[2] / 255.0) * metalness_factor for px in pixels)
    gutter_black = sum(1 for px in pixels if px[1] <= 2)
    return {
        "pixelCount": float(len(pixels)),
        "roughP10": _percentile(rough_vals, 0.10),
        "roughMedian": _percentile(rough_vals, 0.50),
        "roughP90": _percentile(rough_vals, 0.90),
        "roughGutterBlackFrac": gutter_black / float(len(pixels)),
        "metalMedian": _percentile(metal_vals, 0.50),
    }


def _audit_parsed_gltf(
    gltf: dict[str, Any],
    bin_chunk: bytes,
    path: Path,
    total_bytes: int,
    style: str,
    sample_textures: bool = False,
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    asset_name = path.name
    tex_stats: list[dict[str, Any]] = []
    tex_skipped = 0

    has_skins = bool(gltf.get("skins"))
    if has_skins and total_bytes > MAX_SKINNED_BYTES:
        findings.append({
            "severity": "error",
            "code": "skinned_mesh_size_budget_exceeded",
            "asset": asset_name,
            "material": f"<{path.suffix.lower().lstrip('.')}>",
            "detail": f"SkinnedMesh asset size {total_bytes / (1024 * 1024):.2f} MiB > 6.50 MiB budget",
        })

    # External URI integrity check (catches dead-asset cleanups that miss GLB/glTF JSON-chunk external links).
    for section in ("buffers", "images"):
        for idx, item in enumerate(gltf.get(section) or []):
            if not isinstance(item, dict):
                continue
            uri = item.get("uri")
            if not isinstance(uri, str) or not uri:
                continue
            lower_uri = uri.lower()
            if lower_uri.startswith(("data:", "http://", "https://")):
                continue
            rel_path = urllib.parse.unquote(uri.split("#", 1)[0].split("?", 1)[0])
            if not rel_path:
                continue
            resolved = (path.parent / rel_path).resolve()
            if not resolved.exists():
                findings.append({
                    "severity": "error",
                    "code": "missing_external_uri",
                    "asset": asset_name,
                    "material": f"<{section}[{idx}]>",
                    "detail": (
                        f"External {section}[{idx}].uri '{uri}' not found relative to {path.parent.name}; "
                        "dead-asset audits must parse GLB/glTF JSON-chunk URIs"
                    ),
                })

    textures = gltf.get("textures") or []
    mr_image_glass_mats: dict[int, list[str]] = {}
    for mat in gltf.get("materials") or []:
        if not _is_specular_or_glass_material(mat):
            continue
        pbr = mat.get("pbrMetallicRoughness") or {}
        mr_tex = pbr.get("metallicRoughnessTexture")
        if not isinstance(mr_tex, dict) or mr_tex.get("index") is None:
            continue
        tidx = int(mr_tex["index"])
        if 0 <= tidx < len(textures):
            src_idx = _resolve_texture_source_index(textures[tidx])
            if src_idx is not None:
                mr_image_glass_mats.setdefault(src_idx, []).append(str(mat.get("name", "<unnamed>")))

    for mat in gltf.get("materials") or []:
        _audit_material_dict(mat, asset_name, style, findings)
        if sample_textures:
            pbr = mat.get("pbrMetallicRoughness") or {}
            mr_tex = pbr.get("metallicRoughnessTexture")
            if isinstance(mr_tex, dict) and mr_tex.get("index") is not None:
                mat_name = str(mat.get("name", "<unnamed>"))
                role = _infer_role(mat_name, mat.get("role"), mat)
                tidx = int(mr_tex["index"])
                src_idx = _resolve_texture_source_index(textures[tidx]) if 0 <= tidx < len(textures) else None
                shared_glass_mats = mr_image_glass_mats.get(src_idx, []) if src_idx is not None else []
                if _PIL_Image is None:
                    tex_skipped += 1
                    findings.append({
                        "severity": "warning",
                        "code": "texture_sampling_unavailable_no_pil",
                        "asset": asset_name,
                        "material": mat_name,
                        "detail": "Pillow not installed; skipped metallicRoughnessTexture pixel sampling",
                    })
                    continue
                img_bytes, src_label = _load_gltf_image_bytes(
                    gltf, bin_chunk, path.parent, int(mr_tex["index"])
                )
                if img_bytes is None:
                    tex_skipped += 1
                    continue
                try:
                    rf = float(pbr.get("roughnessFactor", 1.0))
                    mf = float(pbr.get("metallicFactor", 1.0))
                    stats = _sample_mr_texture_stats(img_bytes, rf, mf)
                except Exception as exc:
                    tex_skipped += 1
                    findings.append({
                        "severity": "warning",
                        "code": "texture_decode_error",
                        "asset": asset_name,
                        "material": mat_name,
                        "detail": f"failed to decode {src_label}: {exc}",
                    })
                    continue
                if stats is None:
                    tex_skipped += 1
                    continue
                entry: dict[str, Any] = {
                    "material": mat_name,
                    "role": role,
                    "source": src_label,
                    "roughP10": round(stats["roughP10"], 3),
                    "roughMedian": round(stats["roughMedian"], 3),
                    "roughP90": round(stats["roughP90"], 3),
                    "gutterBlackFrac": round(stats["roughGutterBlackFrac"], 3),
                    "metalMedian": round(stats["metalMedian"], 3),
                }
                if shared_glass_mats:
                    entry["sharedWithGlassMaterials"] = shared_glass_mats
                tex_stats.append(entry)
                if role == "dielectric_matte" and stats["roughMedian"] < TEX_MATTE_MEDIAN_MIN_ROUGHNESS:
                    findings.append({
                        "severity": "error",
                        "code": "texture_matte_dielectric_waxy",
                        "asset": asset_name,
                        "material": mat_name,
                        "detail": (
                            f"metallicRoughnessTexture ({src_label}) median effective roughness="
                            f"{stats['roughMedian']:.3f} < {TEX_MATTE_MEDIAN_MIN_ROUGHNESS:.2f} "
                            f"(p10={stats['roughP10']:.3f}, metalMed={stats['metalMedian']:.3f})"
                        ),
                    })
                elif (
                    style == "stylized"
                    and (stats["metalMedian"] >= 0.40 or role == "stylized_metal")
                    and stats["roughMedian"] < TEX_STYLIZED_METAL_MEDIAN_MIN_ROUGHNESS
                ):
                    findings.append({
                        "severity": "error",
                        "code": "texture_stylized_metal_plastic_sheen",
                        "asset": asset_name,
                        "material": mat_name,
                        "detail": (
                            f"metallicRoughnessTexture ({src_label}) median effective roughness="
                            f"{stats['roughMedian']:.3f} < {TEX_STYLIZED_METAL_MEDIAN_MIN_ROUGHNESS:.2f} "
                            f"(metalMed={stats['metalMedian']:.3f})"
                        ),
                    })
                elif role in ("dielectric_matte", "stylized_metal") and stats["roughP10"] < TEX_LOW_P10_ROUGHNESS_WARN:
                    gutter_frac = stats["roughGutterBlackFrac"]
                    if gutter_frac >= TEX_GUTTER_BLACK_WARN_FRAC:
                        if not shared_glass_mats:
                            findings.append({
                                "severity": "warning",
                                "code": "texture_uv_gutter_black_border",
                                "asset": asset_name,
                                "material": mat_name,
                                "detail": (
                                    f"metallicRoughnessTexture ({src_label}) has {gutter_frac * 100:.1f}% near-zero UV gutter "
                                    f"pixels (<=2/255), driving p10={stats['roughP10']:.3f} while med={stats['roughMedian']:.3f}; "
                                    "dilate bake margins instead of clamping shader roughness"
                                ),
                            })
                    else:
                        findings.append({
                            "severity": "warning",
                            "code": "texture_roughness_low_p10",
                            "asset": asset_name,
                            "material": mat_name,
                            "detail": (
                                f"metallicRoughnessTexture ({src_label}) p10 effective roughness="
                                f"{stats['roughP10']:.3f} < {TEX_LOW_P10_ROUGHNESS_WARN:.2f} "
                                f"(med={stats['roughMedian']:.3f})"
                            ),
                        })

    for mesh in gltf.get("meshes") or []:
        mname = str(mesh.get("name", "<mesh>"))
        for prim in mesh.get("primitives") or []:
            attrs = prim.get("attributes") or {}
            if "COLOR_0" in attrs and bin_chunk:
                min_srgb = _sample_color0_min_srgb(gltf, bin_chunk, int(attrs["COLOR_0"]))
                if min_srgb is not None and min_srgb < MIN_BYTE_COLOR_AO_SRGB:
                    findings.append({
                        "severity": "error",
                        "code": "byte_color_ao_dark_crush",
                        "asset": asset_name,
                        "material": mname,
                        "detail": (
                            f"COLOR_0 min sRGB lum={min_srgb:.3f} (~{_srgb_to_linear(min_srgb):.3f} linear) "
                            f"< {MIN_BYTE_COLOR_AO_SRGB:.2f} floor (FortPlinth dark-crush risk)"
                        ),
                    })

    errors = [f for f in findings if f["severity"] == "error"]
    report: dict[str, Any] = {
        "ok": len(errors) == 0,
        "input": str(path),
        "style": style,
        "errorCount": len(errors),
        "findings": findings,
    }
    if sample_textures:
        report["textureAudit"] = {
            "sampledCount": len(tex_stats),
            "skippedCount": tex_skipped,
            "materials": tex_stats,
        }
    return report


def audit_glb(path: Path, style: str = "stylized", sample_textures: bool = False) -> dict[str, Any]:
    data = path.read_bytes()
    gltf, bin_chunk = _parse_glb(data)
    return _audit_parsed_gltf(gltf, bin_chunk, path, len(data), style, sample_textures=sample_textures)


def audit_gltf(path: Path, style: str = "stylized", sample_textures: bool = False) -> dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8")
    gltf = json.loads(raw_text)
    if not isinstance(gltf, dict):
        raise ValueError("glTF JSON root must be an object")
    bin_chunk, ext_bytes = _load_gltf_buffers(gltf, path.parent)
    total_bytes = len(raw_text.encode("utf-8")) + ext_bytes
    return _audit_parsed_gltf(gltf, bin_chunk, path, total_bytes, style, sample_textures=sample_textures)


def audit_manifest(path: Path, default_style: str = "stylized") -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Manifest JSON must be an object")
    style = str(raw.get("style", default_style)).lower()
    findings: list[dict[str, Any]] = []

    assets = raw.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Manifest JSON missing 'assets' list")

    for asset in assets:
        aname = str(asset.get("name", "<asset>"))
        skinned_bytes = asset.get("skinnedBytes")
        if skinned_bytes is not None and int(skinned_bytes) > MAX_SKINNED_BYTES:
            findings.append({
                "severity": "error",
                "code": "skinned_mesh_size_budget_exceeded",
                "asset": aname,
                "material": "<asset>",
                "detail": f"skinnedBytes {int(skinned_bytes) / (1024 * 1024):.2f} MiB > 6.50 MiB budget",
            })
        for mat in asset.get("materials") or []:
            _audit_material_dict(mat, aname, style, findings)

    errors = [f for f in findings if f["severity"] == "error"]
    return {
        "ok": len(errors) == 0,
        "input": str(path),
        "style": style,
        "errorCount": len(errors),
        "findings": findings,
    }


def _build_synthetic_glb(gltf: dict[str, Any], bin_data: bytes) -> bytes:
    json_bytes = json.dumps(gltf).encode("utf-8")
    jpad = (4 - len(json_bytes) % 4) % 4
    json_bytes += b" " * jpad
    bpad = (4 - len(bin_data) % 4) % 4
    bin_data += b"\x00" * bpad
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    return (
        struct.pack("<III", GLB_MAGIC, 2, total)
        + struct.pack("<II", len(json_bytes), CHUNK_JSON)
        + json_bytes
        + struct.pack("<II", len(bin_data), CHUNK_BIN)
        + bin_data
    )


def _make_solid_png(r: int, g: int, b: int, size: int = 8) -> bytes:
    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    raw_rows = b"".join(b"\x00" + bytes([r, g, b]) * size for _ in range(size))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw_rows)) + _chunk(b"IEND", b"")


def _make_split_png(top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int], size: int = 8, top_rows: int = 2) -> bytes:
    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    raw_rows = b"".join(
        b"\x00" + bytes(top_rgb if y < top_rows else bot_rgb) * size
        for y in range(size)
    )
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw_rows)) + _chunk(b"IEND", b"")


def run_selftest() -> int:
    passed = 0
    total = 17
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 1. Good stylized hero + tiling stone fort manifest
        good_m = tmp / "good.json"
        good_m.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "hero_knight",
                "skinnedBytes": 4200000,
                "materials": [
                    {"name": "steel_armor", "metallicFactor": 0.80, "roughnessFactor": 0.38, "envMapIntensity": 0.88},
                    {"name": "fort_plinth_stone", "role": "dielectric_matte", "roughnessFactor": 0.78, "vertexAoMinSrgb": 0.62},
                ],
            }],
        }), encoding="utf-8")
        r1 = audit_manifest(good_m)
        assert r1["ok"] and r1["errorCount"] == 0, r1
        passed += 1

        # 2. Bad MOBA-Like R955 glossy hero steel regression
        bad_gloss = tmp / "bad_gloss.json"
        bad_gloss.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "hero_steel",
                "materials": [
                    {"name": "hero_steel", "metallicFactor": 0.90, "roughnessFactor": 0.17, "envMapIntensity": 1.55},
                ],
            }],
        }), encoding="utf-8")
        r2 = audit_manifest(bad_gloss)
        codes2 = {f["code"] for f in r2["findings"]}
        assert not r2["ok"] and "stylized_metal_plastic_sheen" in codes2 and "env_map_overbright" in codes2, r2
        passed += 1

        # 3. Bad MOBA-Like R955 FortPlinth BYTE_COLOR AO dark-crush
        bad_ao = tmp / "bad_ao.json"
        bad_ao.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "fort_plinth",
                "materials": [
                    {"name": "stone_plinth", "role": "dielectric_matte", "roughnessFactor": 0.72, "vertexAoMinSrgb": 0.17},
                ],
            }],
        }), encoding="utf-8")
        r3 = audit_manifest(bad_ao)
        codes3 = {f["code"] for f in r3["findings"]}
        assert not r3["ok"] and "byte_color_ao_dark_crush" in codes3, r3
        passed += 1

        # 4. Bad Star-Rush-Reborn over-unit albedo
        bad_alb = tmp / "bad_alb.json"
        bad_alb.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "coast_rock",
                "materials": [
                    {"name": "rock_wall", "baseColorFactor": [1.32, 1.25, 1.18, 1.0], "roughnessFactor": 0.80},
                ],
            }],
        }), encoding="utf-8")
        r4 = audit_manifest(bad_alb)
        assert not r4["ok"] and any(f["code"] == "over_unit_albedo" for f in r4["findings"]), r4
        passed += 1

        # 5. Synthetic GLB with BYTE_COLOR AO 0.17 (43/255) -> dark crush caught
        bad_color_bin = bytes([43, 43, 43, 255]) * 4
        bad_glb_path = tmp / "bad_plinth.glb"
        bad_glb_path.write_bytes(_build_synthetic_glb({
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(bad_color_bin)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(bad_color_bin)}],
            "accessors": [{"bufferView": 0, "componentType": 5121, "normalized": True, "count": 4, "type": "VEC4"}],
            "materials": [{"name": "fort_stone", "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.8}}],
            "meshes": [{"name": "FortPlinth", "primitives": [{"attributes": {"COLOR_0": 0}, "material": 0}]}],
        }, bad_color_bin))
        r5 = audit_glb(bad_glb_path)
        assert not r5["ok"] and any(f["code"] == "byte_color_ao_dark_crush" for f in r5["findings"]), r5
        passed += 1

        # 6. Synthetic good GLB (BYTE_COLOR AO 0.70 = 179/255, stylized metal roughness 0.40)
        good_color_bin = bytes([179, 179, 179, 255]) * 4
        good_glb_path = tmp / "good_knight.glb"
        good_glb_path.write_bytes(_build_synthetic_glb({
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(good_color_bin)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(good_color_bin)}],
            "accessors": [{"bufferView": 0, "componentType": 5121, "normalized": True, "count": 4, "type": "VEC4"}],
            "materials": [{"name": "steel_trim", "pbrMetallicRoughness": {"metallicFactor": 0.8, "roughnessFactor": 0.40}}],
            "meshes": [{"name": "KnightMesh", "primitives": [{"attributes": {"COLOR_0": 0}, "material": 0}]}],
        }, good_color_bin))
        r6 = audit_glb(good_glb_path)
        assert r6["ok"] and r6["errorCount"] == 0, r6
        passed += 1

        # 7. Missing input file check via main()
        rc7 = main(["--input", str(tmp / "nonexistent.glb")])
        assert rc7 == 2, f"expected exit 2, got {rc7}"
        passed += 1

        # 8. MOBA-Like R956 feedback: emissive/crystal/gem/rune materials under Fort* prefix are exempt
        emissive_m = tmp / "emissive_fort.json"
        emissive_m.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "fort_tower",
                "materials": [
                    {"name": "FortTowerCrystal_Blue", "metallicFactor": 0.0, "roughnessFactor": 0.16},
                    {"name": "FortTowerRune_Amber", "metallicFactor": 0.0, "roughnessFactor": 0.22},
                    {"name": "FortGlowTrim", "metallicFactor": 0.0, "roughnessFactor": 0.18, "emissiveFactor": [0.0, 0.8, 1.0]},
                ],
            }],
        }), encoding="utf-8")
        r8 = audit_manifest(emissive_m)
        assert r8["ok"] and r8["errorCount"] == 0, r8
        passed += 1

        # 9. Non-emissive Fort stone wall with low roughness MUST still fail matte_dielectric_waxy
        bad_fort_m = tmp / "bad_fort_stone.json"
        bad_fort_m.write_text(json.dumps({
            "style": "stylized",
            "assets": [{
                "name": "fort_tower",
                "materials": [
                    {"name": "FortStoneWall", "metallicFactor": 0.0, "roughnessFactor": 0.25},
                ],
            }],
        }), encoding="utf-8")
        r9 = audit_manifest(bad_fort_m)
        assert not r9["ok"] and any(f["code"] == "matte_dielectric_waxy" for f in r9["findings"]), r9
        passed += 1

        # 10. Loose .gltf + external .bin good prop passes audit_gltf & main()
        good_bin_path = tmp / "good_prop.bin"
        good_bin_path.write_bytes(good_color_bin)
        good_gltf_path = tmp / "good_prop.gltf"
        good_gltf_path.write_text(json.dumps({
            "asset": {"version": "2.0"},
            "buffers": [{"uri": "good_prop.bin", "byteLength": len(good_color_bin)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(good_color_bin)}],
            "accessors": [{"bufferView": 0, "componentType": 5121, "normalized": True, "count": 4, "type": "VEC4"}],
            "materials": [{"name": "steel_lantern", "pbrMetallicRoughness": {"metallicFactor": 0.8, "roughnessFactor": 0.42}}],
            "meshes": [{"name": "LanternMesh", "primitives": [{"attributes": {"COLOR_0": 0}, "material": 0}]}],
        }), encoding="utf-8")
        r10 = audit_gltf(good_gltf_path)
        assert r10["ok"] and r10["errorCount"] == 0, r10
        assert main(["--input", str(good_gltf_path)]) == 0
        passed += 1

        # 11. Loose .gltf + external .bin bad prop catches dark crush & glossy metal
        bad_bin_path = tmp / "bad_prop.bin"
        bad_bin_path.write_bytes(bad_color_bin)
        bad_gltf_path = tmp / "bad_prop.gltf"
        bad_gltf_path.write_text(json.dumps({
            "asset": {"version": "2.0"},
            "buffers": [{"uri": "bad_prop.bin", "byteLength": len(bad_color_bin)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(bad_color_bin)}],
            "accessors": [{"bufferView": 0, "componentType": 5121, "normalized": True, "count": 4, "type": "VEC4"}],
            "materials": [{"name": "shiny_trim", "pbrMetallicRoughness": {"metallicFactor": 0.9, "roughnessFactor": 0.18}}],
            "meshes": [{"name": "BadLantern", "primitives": [{"attributes": {"COLOR_0": 0}, "material": 0}]}],
        }), encoding="utf-8")
        r11 = audit_gltf(bad_gltf_path)
        codes11 = {f["code"] for f in r11["findings"]}
        assert not r11["ok"] and "byte_color_ao_dark_crush" in codes11 and "stylized_metal_plastic_sheen" in codes11, r11
        passed += 1

        # 12. Embedded PNG metallicRoughnessTexture good matte stone (G=200/255=0.784, B=0)
        good_png = _make_solid_png(255, 200, 0)
        good_tex_glb = tmp / "good_tex_stone.glb"
        good_tex_glb.write_bytes(_build_synthetic_glb({
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(good_png)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(good_png)}],
            "images": [{"name": "stone_mr", "mimeType": "image/png", "bufferView": 0}],
            "textures": [{"source": 0}],
            "materials": [{
                "name": "fort_stone_wall",
                "pbrMetallicRoughness": {
                    "metallicFactor": 1.0,
                    "roughnessFactor": 1.0,
                    "metallicRoughnessTexture": {"index": 0},
                },
            }],
        }, good_png))
        r12 = audit_glb(good_tex_glb, style="stylized", sample_textures=True)
        assert r12["ok"] and r12["errorCount"] == 0, r12
        passed += 1

        # 13. External PNG metallicRoughnessTexture waxy stone (G=60/255=0.235) caught even with roughnessFactor=1.0
        bad_png = _make_solid_png(255, 60, 0)
        bad_png_path = tmp / "waxy_stone_mr.png"
        bad_png_path.write_bytes(bad_png)
        bad_tex_gltf = tmp / "bad_tex_stone.gltf"
        bad_tex_gltf.write_text(json.dumps({
            "asset": {"version": "2.0"},
            "images": [{"uri": "waxy_stone_mr.png"}],
            "textures": [{"source": 0}],
            "materials": [{
                "name": "fort_stone_wall",
                "pbrMetallicRoughness": {
                    "metallicFactor": 1.0,
                    "roughnessFactor": 1.0,
                    "metallicRoughnessTexture": {"index": 0},
                },
            }],
        }), encoding="utf-8")
        r13 = audit_gltf(bad_tex_gltf, style="stylized", sample_textures=True)
        if _PIL_Image is not None:
            codes13 = {f["code"] for f in r13["findings"]}
            assert not r13["ok"] and "texture_matte_dielectric_waxy" in codes13, r13
        passed += 1

        # 14. UV gutter black border (25% G=0, 75% matte G=215) -> warning texture_uv_gutter_black_border, NOT waxy error
        gutter_png = _make_split_png((255, 0, 0), (255, 215, 0), size=8, top_rows=2)
        gutter_png_path = tmp / "gutter_stone_mr.png"
        gutter_png_path.write_bytes(gutter_png)
        gutter_gltf = tmp / "gutter_stone.gltf"
        gutter_gltf.write_text(json.dumps({
            "asset": {"version": "2.0"},
            "images": [{"uri": "gutter_stone_mr.png"}],
            "textures": [{"source": 0}],
            "materials": [{
                "name": "rock_moss_gutter",
                "pbrMetallicRoughness": {
                    "metallicFactor": 1.0,
                    "roughnessFactor": 1.0,
                    "metallicRoughnessTexture": {"index": 0},
                },
            }],
        }), encoding="utf-8")
        r14 = audit_gltf(gutter_gltf, style="realistic", sample_textures=True)
        if _PIL_Image is not None:
            codes14 = {f["code"] for f in r14["findings"]}
            assert r14["ok"] and "texture_uv_gutter_black_border" in codes14, r14
            assert "texture_matte_dielectric_waxy" not in codes14, r14
        passed += 1

        # 15. Shared glass/transmissive ARM texture (like street_lamp_01_arm_1k) must NOT trigger gutter black-border warning
        shared_png = _make_split_png((0, 0, 0), (255, 210, 0), size=8, top_rows=2)
        shared_png_path = tmp / "street_lamp_arm.png"
        shared_png_path.write_bytes(shared_png)
        shared_gltf = tmp / "street_lamp_shared.gltf"
        shared_gltf.write_text(json.dumps({
            "asset": {"version": "2.0"},
            "images": [{"uri": "street_lamp_arm.png"}],
            "textures": [{"source": 0}],
            "materials": [
                {
                    "name": "lamp_stone_post",
                    "pbrMetallicRoughness": {
                        "metallicFactor": 1.0,
                        "roughnessFactor": 1.0,
                        "metallicRoughnessTexture": {"index": 0},
                    },
                },
                {
                    "name": "lamp_glass_pane",
                    "extensions": {"KHR_materials_transmission": {"transmissionFactor": 0.9}},
                    "pbrMetallicRoughness": {
                        "metallicFactor": 0.0,
                        "roughnessFactor": 1.0,
                        "metallicRoughnessTexture": {"index": 0},
                    },
                },
            ],
        }), encoding="utf-8")
        r15 = audit_gltf(shared_gltf, style="realistic", sample_textures=True)
        if _PIL_Image is not None:
            codes15 = {f["code"] for f in r15["findings"]}
            assert r15["ok"] and "texture_uv_gutter_black_border" not in codes15, r15
            assert any(
                m.get("material") == "lamp_stone_post" and m.get("sharedWithGlassMaterials") == ["lamp_glass_pane"]
                for m in r15["textureAudit"]["materials"]
            ), r15
        passed += 1

        # 16. FPS-LIke R953 regression: GLB JSON chunk external images[].uri missing on disk MUST fail
        ext_uri_glb = tmp / "m4a1_ext_uri.glb"
        ext_uri_glb.write_bytes(_build_synthetic_glb({
            "asset": {"version": "2.0"},
            "images": [{"uri": "arms_basecolor.webp"}],
            "textures": [{"source": 0}],
            "materials": [{
                "name": "arms_skin",
                "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.72},
            }],
        }, b""))
        r16_missing = audit_glb(ext_uri_glb)
        assert not r16_missing["ok"] and any(f["code"] == "missing_external_uri" for f in r16_missing["findings"]), r16_missing
        (tmp / "arms_basecolor.webp").write_bytes(b"RIFF")
        r16_ok = audit_glb(ext_uri_glb)
        assert r16_ok["ok"] and r16_ok["errorCount"] == 0, r16_ok
        passed += 1

        # 17. FPS-LIke R955 regression: EXT_texture_webp.source fallback for pure WebP textures
        webp_glb = tmp / "pure_ext_webp.glb"
        if _PIL_Image is not None:
            buf_io = io.BytesIO()
            _PIL_Image.new("RGB", (8, 8), (0, 200, 0)).save(buf_io, format="PNG")
            png_bytes = buf_io.getvalue()
        else:
            png_bytes = _make_solid_png(0, 200, 0, size=8)
        webp_glb.write_bytes(_build_synthetic_glb({
            "asset": {"version": "2.0"},
            "extensionsUsed": ["EXT_texture_webp"],
            "buffers": [{"byteLength": len(png_bytes)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(png_bytes)}],
            "images": [{"bufferView": 0, "mimeType": "image/png", "name": "arm_webp_fallback"}],
            "textures": [{"extensions": {"EXT_texture_webp": {"source": 0}}}],
            "materials": [{
                "name": "weapon_matte_grip",
                "pbrMetallicRoughness": {
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                    "metallicRoughnessTexture": {"index": 0},
                },
            }],
        }, png_bytes))
        r17 = audit_glb(webp_glb, style="realistic", sample_textures=True)
        assert r17["ok"] and r17["errorCount"] == 0, r17
        if _PIL_Image is not None:
            assert r17["textureAudit"]["sampledCount"] == 1 and r17["textureAudit"]["skippedCount"] == 0, r17
            assert r17["textureAudit"]["materials"][0]["source"] == "arm_webp_fallback", r17
        passed += 1

    print(f"SELFTEST PASS: {passed}/{total}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Art Bible & PBR/BYTE_COLOR Consistency Gate")
    parser.add_argument("--input", type=str, help="Path to .glb, .gltf, or .json manifest")
    parser.add_argument("--style", type=str, default="stylized", choices=("stylized", "realistic"))
    parser.add_argument("--sample-textures", action="store_true", help="Sample metallicRoughnessTexture pixels (requires Pillow)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument("--selftest", action="store_true", help="Run built-in regression tests")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()
    if not args.input:
        print("Error: --input is required unless --selftest is given", file=sys.stderr)
        return 2

    target = Path(args.input)
    if not target.exists():
        print(f"Error: input not found: {target}", file=sys.stderr)
        return 2

    try:
        suffix = target.suffix.lower()
        if suffix == ".glb":
            report = audit_glb(target, style=args.style, sample_textures=args.sample_textures)
        elif suffix == ".gltf":
            report = audit_gltf(target, style=args.style, sample_textures=args.sample_textures)
        elif suffix == ".json":
            report = audit_manifest(target, default_style=args.style)
        else:
            print(f"Error: unsupported file type: {target.suffix}", file=sys.stderr)
            return 2
    except Exception as exc:
        print(f"Error: failed to audit {target}: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(f"[{status}] {report['input']} (errors={report['errorCount']})")
        for f in report["findings"]:
            print(f"  - [{f['code']}] {f['asset']} / {f['material']}: {f['detail']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
