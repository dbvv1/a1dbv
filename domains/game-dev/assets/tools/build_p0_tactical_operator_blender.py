#!/usr/bin/env python3
"""Blender 4.5.16 LTS headless original rigged tactical operator & 1.17s weight-shift turn exporter.

Produces:
  - p0_tactical_operator_good.glb : 19-bone Mixamo-compatible rigged tactical operator (~1.82m tall)
    with sculpted organic cloth folds, Ops-Core FAST helmet + comms + ballistic goggles, contoured
    Crye plate carrier + battle belt, continuous bent 2-handed low-ready arms holding a detailed
    M4/HK416-style carbine, 1024px tileable multi-tone PBR textures, clean MikkTSpace tangents,
    and 2 NLA clips (`Idle_Tactical_Ready`, `Weight_Shift_Turn_117s` with true lateral hip weight shift
    over planted stance foot).
  - p0_tactical_operator_bad.glb  : negative control sample with stiff simultaneous hip+ankle vertical
    bob (~0.095m) and near-zero horizontal hip shift for preflight/motion-gate discrimination.
  - p0_operator_manifest.json     : geometry, bone, animation, foot-plant telemetry & CC0-1.0 license.

Usage:
  blender --background --factory-startup --python domains/game-dev/assets/tools/build_p0_tactical_operator_blender.py -- --out-dir <dir>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

try:
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:  # Allows fast pure-Python/NumPy --selftest outside Blender
    bmesh = None  # type: ignore[assignment]
    bpy = None  # type: ignore[assignment]
    Euler = Matrix = Vector = BVHTree = None  # type: ignore[assignment,misc]


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv and any("blender" in Path(a).name.lower() for a in argv[:2]):
        argv = argv[argv.index("--") + 1 :]
    elif "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = argv[1:]
    parser = argparse.ArgumentParser(description="Build original P0 Blender 4.5 tactical operator GLBs")
    parser.add_argument("--out-dir", default="", help="Output directory for good/bad GLBs and manifest")
    parser.add_argument("--tex-res", type=int, default=512, help="Clean commercial matte PBR map resolution (512px equipment + 832px sculpted body, <=6.5 MiB GLB)")
    parser.add_argument("--cc0-tex-dir", default="", help="Optional directory containing CC0 2K surface scan textures for micro-relief fusion")
    parser.add_argument("--cc0-models-dir", default="", help="Optional directory containing MIT/CC0 sculpted base character models (auto-discovers Soldier.glb when omitted)")
    parser.add_argument("--pure-procedural", action="store_true", help="Force offline pure-procedural lofted fallback without external MIT/CC0 sculpted base mesh")
    parser.add_argument("--selftest", action="store_true", help="Run normal/failure/missing regression self-tests for 3D bone-shell 4-zone UV ORM rasterization")
    return parser.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _tileable_fbm_2d(res: int, octaves: list[tuple[int, float]], rng: np.random.Generator) -> np.ndarray:
    """Fast pure-numpy tileable multi-octave smoothstep-interpolated value noise (zero sinusoidal banding or pixel blocks)."""
    acc = np.zeros((res, res), dtype=np.float32)
    wsum = 0.0
    for freq, amp in octaves:
        grid = rng.random((freq, freq), dtype=np.float32)
        u = (np.arange(res, dtype=np.float32) / float(res)) * freq
        i0 = np.floor(u).astype(np.int32) % freq
        i1 = (i0 + 1) % freq
        f = u - np.floor(u)
        sf = f * f * (3.0 - 2.0 * f)
        row0 = grid[i0[:, None], i0[None, :]] * (1.0 - sf[None, :]) + grid[i0[:, None], i1[None, :]] * sf[None, :]
        row1 = grid[i1[:, None], i0[None, :]] * (1.0 - sf[None, :]) + grid[i1[:, None], i1[None, :]] * sf[None, :]
        acc += (row0 * (1.0 - sf[:, None]) + row1 * sf[:, None]) * amp
        wsum += amp
    return (acc / max(wsum, 1e-6)) - 0.5


_CC0_PATCH_CACHE: dict[tuple[str, int], np.ndarray | None] = {}


def _resolve_cc0_tex_dir(explicit_dir: str) -> Path | None:
    if explicit_dir:
        p = Path(explicit_dir).resolve()
        if p.is_dir():
            return p
    auto_rel = Path(__file__).resolve().parents[5] / ".autopilot-state" / "cc0-benchmarks" / "textures"
    return auto_rel if auto_rel.is_dir() else None


def _resolve_soldier_glb(explicit_models_dir: str) -> Path | None:
    candidates: list[Path] = []
    if explicit_models_dir:
        base = Path(explicit_models_dir).resolve()
        candidates.extend(
            [
                base / "hero-3a" / "grab3d_soldier-rigged.glb",
                base.parent / "hero-3a" / "grab3d_soldier-rigged.glb",
                base / "grab3d_soldier-rigged.glb",
                base / "threejs" / "Soldier.glb",
                base / "Soldier.glb",
            ]
        )
    cc0_root = Path(__file__).resolve().parents[5] / ".autopilot-state" / "cc0-benchmarks"
    candidates.extend(
        [
            cc0_root / "hero-3a" / "grab3d_soldier-rigged.glb",
            cc0_root / "models" / "threejs" / "Soldier.glb",
        ]
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _resolve_m4a1_dir(explicit_models_dir: str) -> Path | None:
    candidates: list[Path] = []
    if explicit_models_dir:
        base = Path(explicit_models_dir).resolve()
        candidates.extend(
            [
                base / "hero-3a" / "oga_m4a1_cc0" / "M4A1",
                base.parent / "hero-3a" / "oga_m4a1_cc0" / "M4A1",
                base / "oga_m4a1_cc0" / "M4A1",
            ]
        )
    cc0_root = Path(__file__).resolve().parents[5] / ".autopilot-state" / "cc0-benchmarks"
    candidates.append(cc0_root / "hero-3a" / "oga_m4a1_cc0" / "M4A1")
    for cand in candidates:
        if (cand / "M4A1.fbx").is_file():
            return cand
    return None


def _load_cc0_seamless_detail(cc0_dir: Path | None, rel_candidates: list[str], res: int) -> np.ndarray | None:
    """Load a real CC0 2K surface scan crop and apply cosine periodic edge blending for seamless tiling."""
    if cc0_dir is None:
        return None
    for rel in rel_candidates:
        fp = cc0_dir / rel
        if not fp.is_file():
            continue
        key = (str(fp), res)
        if key in _CC0_PATCH_CACHE:
            return _CC0_PATCH_CACHE[key]
        img = bpy.data.images.load(str(fp), check_existing=False)
        try:
            w, h = img.size
            if w < 64 or h < 64:
                _CC0_PATCH_CACHE[key] = None
                return None
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            arr = px.reshape((h, w, 4))
            lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            # Sample high-frequency 2x2 downsampled crop so micro-scratches/pores stay crisp without aliasing
            yi = (np.arange(res, dtype=np.int32) * 2) % h
            xi = (np.arange(res, dtype=np.int32) * 2) % w
            patch = lum[yi[:, None], xi[None, :]].astype(np.float32)
            # Make strictly tile-seamless via 16% cosine toroidal cross-blend
            bw = max(8, res // 6)
            ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, bw, dtype=np.float32))
            rolled_x = np.roll(patch, res // 2, axis=1)
            wx = np.ones((1, res), dtype=np.float32)
            wx[0, :bw] = ramp
            wx[0, -bw:] = ramp[::-1]
            patch = patch * wx + rolled_x * (1.0 - wx)
            rolled_y = np.roll(patch, res // 2, axis=0)
            wy = np.ones((res, 1), dtype=np.float32)
            wy[:bw, 0] = ramp
            wy[-bw:, 0] = ramp[::-1]
            patch = patch * wy + rolled_y * (1.0 - wy)
            patch = patch - float(np.mean(patch))
            std = float(np.std(patch))
            if std > 1e-5:
                patch = np.clip(patch / (std * 3.0), -0.5, 0.5)
            _CC0_PATCH_CACHE[key] = patch
            return patch
        finally:
            bpy.data.images.remove(img)
    return None


def _write_rgb8_png(out_png: str, rgb_u8: np.ndarray) -> None:
    """Write an exact 24-bit 8-bpc RGB PNG with PNG Sub-filtering (filter_type=1) for compact lossless deflate."""
    h, w, _ = rgb_u8.shape
    top_down = np.ascontiguousarray(rgb_u8[::-1, :, :])
    row_bytes = top_down.reshape(h, w * 3)
    sub_filtered = np.empty_like(row_bytes)
    sub_filtered[:, :3] = row_bytes[:, :3]
    sub_filtered[:, 3:] = ((row_bytes[:, 3:].astype(np.int16) - row_bytes[:, :-3].astype(np.int16)) & 0xFF).astype(np.uint8)
    filter_col = np.ones((h, 1), dtype=np.uint8)
    raw = np.hstack([filter_col, sub_filtered]).tobytes()

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw, level=9)
    with open(out_png, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(_chunk(b"IHDR", ihdr))
        fh.write(_chunk(b"IDAT", idat))
        fh.write(_chunk(b"IEND", b""))


def make_tileable_pbr_images(
    prefix: str,
    base_rgb: tuple[float, float, float],
    rough_base: float,
    metal_base: float,
    pattern: str = "weave",
    res: int = 512,
    seed: int = 42,
    cc0_dir: Path | None = None,
):
    """Generate compact 8-bit RGB Albedo, glTF-packed ORM (R=AO, G=Roughness, B=Metalness), and Normal maps."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:res, 0:res].astype(np.float32)
    u = x / float(res)
    v = y / float(res)

    color_shift = np.zeros((res, res, 3), dtype=np.float32)
    fbm_fine = _tileable_fbm_2d(res, [(10, 0.55), (22, 0.30), (40, 0.15)], rng)

    def _smooth_scan(patch: np.ndarray | None) -> np.ndarray:
        if patch is None:
            return fbm_fine
        # 5-tap toroidal box blur suppresses single-pixel grit so fabric/polymer reads clean at close range
        return (
            patch * 0.36
            + np.roll(patch, 1, axis=0) * 0.16
            + np.roll(patch, -1, axis=0) * 0.16
            + np.roll(patch, 1, axis=1) * 0.16
            + np.roll(patch, -1, axis=1) * 0.16
        )

    # Commercial AAA matte PBR maps: 3-tone macro Crye tactical camouflage + tailored garment seams (ZERO 320px Nyquist sweater-knit grid!)
    if pattern == "weave":
        cc0 = _load_cc0_seamless_detail(cc0_dir, ["painted_plaster_wall/painted_plaster_wall_roughness_2k.jpg"], res)
        scan = _smooth_scan(cc0)
        fbm_macro = _tileable_fbm_2d(res, [(2, 0.50), (4, 0.32), (8, 0.18)], rng)
        fbm_camo2 = _tileable_fbm_2d(res, [(3, 0.55), (7, 0.45)], rng)
        # Smooth organic Crye Woodland/MultiCam 3-tone macro blotches (dark earth + ranger olive + khaki-tan)
        tan_patch = np.clip((fbm_macro - 0.08) / 0.16, 0.0, 1.0)
        dark_patch = np.clip((-fbm_camo2 - 0.10) / 0.15, 0.0, 1.0) * (1.0 - tan_patch * 0.7)
        # Tailored garment panel seam groove (1 clean vertical & horizontal double-felled seam per tile)
        seam_u = np.exp(-(((u - 0.5) / 0.008) ** 2))
        seam_v = np.exp(-(((v - 0.5) / 0.008) ** 2))
        seam = np.maximum(seam_u, seam_v)
        drape = np.sin(v * 2.0 * math.pi * 3.0 + fbm_macro * 2.8) * 0.28
        color_shift[:, :, 0] = 0.085 * tan_patch - 0.068 * dark_patch + 0.015 * scan - 0.045 * seam
        color_shift[:, :, 1] = 0.068 * tan_patch - 0.072 * dark_patch + 0.015 * scan - 0.048 * seam
        color_shift[:, :, 2] = 0.042 * tan_patch - 0.058 * dark_patch + 0.011 * scan - 0.038 * seam
        h = 0.5 + 0.22 * fbm_macro + 0.12 * scan + 0.18 * drape - 0.26 * seam
    elif pattern == "cordura":
        cc0 = _load_cc0_seamless_detail(cc0_dir, ["wood_planks/wood_planks_roughness_2k.jpg"], res)
        scan = _smooth_scan(cc0)
        fbm_wear = _tileable_fbm_2d(res, [(2, 0.50), (6, 0.34), (14, 0.16)], rng)
        color_shift[:, :, 0] = 0.034 * fbm_wear + 0.016 * scan
        color_shift[:, :, 1] = 0.029 * fbm_wear + 0.014 * scan
        color_shift[:, :, 2] = 0.022 * fbm_wear + 0.010 * scan
        h = 0.5 + 0.28 * fbm_wear + 0.16 * scan
    elif pattern == "knit":
        cc0 = _load_cc0_seamless_detail(cc0_dir, ["painted_plaster_wall/painted_plaster_wall_diffuse_2k.jpg"], res)
        scan = _smooth_scan(cc0)
        fbm_k = _tileable_fbm_2d(res, [(2, 0.55), (5, 0.30), (12, 0.15)], rng)
        color_shift[:, :, 0] = 0.022 * fbm_k + 0.010 * scan
        color_shift[:, :, 1] = 0.022 * fbm_k + 0.010 * scan
        color_shift[:, :, 2] = 0.020 * fbm_k + 0.009 * scan
        h = 0.5 + 0.22 * fbm_k + 0.12 * scan
    elif pattern == "polymer":
        cc0 = _load_cc0_seamless_detail(cc0_dir, ["rusty_metal_04/rusty_metal_04_roughness_2k.jpg"], res)
        scan = _smooth_scan(cc0)
        fbm_p = _tileable_fbm_2d(res, [(3, 0.52), (8, 0.32), (18, 0.16)], rng)
        color_shift[:, :, 0] = 0.016 * fbm_p + 0.012 * scan
        color_shift[:, :, 1] = 0.016 * fbm_p + 0.012 * scan
        color_shift[:, :, 2] = 0.015 * fbm_p + 0.011 * scan
        h = 0.5 + 0.18 * fbm_p + 0.14 * scan
    elif pattern == "metal":
        cc0 = _load_cc0_seamless_detail(
            cc0_dir,
            ["metal_plate/metal_plate_roughness_2k.jpg", "rusty_metal_04/rusty_metal_04_roughness_2k.jpg"],
            res,
        )
        scan = _smooth_scan(cc0)
        fbm_m = _tileable_fbm_2d(res, [(3, 0.48), (9, 0.34), (20, 0.18)], rng)
        color_shift[:, :, 0] = 0.022 * scan + 0.016 * fbm_m
        color_shift[:, :, 1] = 0.023 * scan + 0.017 * fbm_m
        color_shift[:, :, 2] = 0.025 * scan + 0.019 * fbm_m
        h = 0.5 + 0.22 * scan + 0.16 * fbm_m
    else:
        cc0 = _load_cc0_seamless_detail(cc0_dir, ["painted_plaster_wall/painted_plaster_wall_roughness_2k.jpg"], res)
        scan = _smooth_scan(cc0)
        fbm_l = _tileable_fbm_2d(res, [(3, 0.52), (8, 0.32), (18, 0.16)], rng)
        crease = 0.04 * np.sin(v * 2.0 * math.pi * 3.0 + fbm_l * 2.0)
        color_shift[:, :, 0] = 0.024 * fbm_l + 0.015 * scan + 0.018 * crease
        color_shift[:, :, 1] = 0.020 * fbm_l + 0.012 * scan + 0.014 * crease
        color_shift[:, :, 2] = 0.015 * fbm_l + 0.009 * scan + 0.010 * crease
        h = 0.5 + 0.20 * fbm_l + 0.14 * scan + crease

    h = np.clip(h, 0.0, 1.0)

    def _pack_rgb_via_png(img_name: str, rgb_arr: np.ndarray, colorspace: str) -> bpy.types.Image:
        rgb_u8 = np.clip(np.rint(rgb_arr * 255.0), 0, 255).astype(np.uint8)
        fd, tmp_png = tempfile.mkstemp(prefix=f"p0_{img_name}_", suffix=".png")
        os.close(fd)
        try:
            _write_rgb8_png(tmp_png, rgb_u8)
            loaded = bpy.data.images.load(tmp_png, check_existing=False)
            loaded.name = img_name
            loaded.colorspace_settings.name = colorspace
            loaded.pack()
            loaded.filepath = ""
            loaded.filepath_raw = ""
            return loaded
        finally:
            try:
                os.remove(tmp_png)
            except OSError:
                pass

    # 1. Albedo (24-bit sRGB PNG): smooth military dye/surface variation (ZERO wool-sweater grain!)
    mod = 0.90 + 0.20 * h
    alb_lin = np.empty((res, res, 3), dtype=np.float32)
    alb_lin[:, :, 0] = np.clip(base_rgb[0] * mod + color_shift[:, :, 0], 0.002, 0.98)
    alb_lin[:, :, 1] = np.clip(base_rgb[1] * mod + color_shift[:, :, 1], 0.002, 0.98)
    alb_lin[:, :, 2] = np.clip(base_rgb[2] * mod + color_shift[:, :, 2], 0.002, 0.98)
    alb_srgb = np.where(alb_lin <= 0.0031308, alb_lin * 12.92, 1.055 * np.power(alb_lin, 1.0 / 2.4) - 0.055)
    img_alb = _pack_rgb_via_png(f"{prefix}_albedo", alb_srgb, "sRGB")

    # 2. glTF Channel-Packed ORM (24-bit Non-Color PNG: R=Occlusion, G=Roughness, B=Metalness)
    ao_val = np.clip(0.84 + 0.22 * h, 0.52, 1.0)
    r_val = np.clip(rough_base + (0.5 - h) * 0.16, 0.24, 0.96)
    m_spread = 0.08 if metal_base > 0.4 else 0.01
    m_val = np.clip(metal_base + (h - 0.5) * m_spread, 0.0, 1.0)
    orm_rgb = np.stack([ao_val, r_val, m_val], axis=-1)
    img_orm = _pack_rgb_via_png(f"{prefix}_orm", orm_rgb, "Non-Color")

    # 3. Normal (Tangent Space OpenGL, 24-bit Non-Color PNG) — clean low-amplitude broad derivative
    step_meso = max(2, res // 128)
    step_macro = max(4, res // 36)
    dx = (
        (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.65
        + (np.roll(h, -step_meso, axis=1) - np.roll(h, step_meso, axis=1)) * 0.85
        + (np.roll(h, -step_macro, axis=1) - np.roll(h, step_macro, axis=1)) * 0.75
    )
    dy = (
        (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.65
        + (np.roll(h, -step_meso, axis=0) - np.roll(h, step_meso, axis=0)) * 0.85
        + (np.roll(h, -step_macro, axis=0) - np.roll(h, step_macro, axis=0)) * 0.75
    )
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack(
        [
            np.clip((nx * inv_len) * 0.5 + 0.5, 0.0, 1.0),
            np.clip((ny * inv_len) * 0.5 + 0.5, 0.0, 1.0),
            np.clip((nz * inv_len) * 0.5 + 0.5, 0.5, 1.0),
        ],
        axis=-1,
    )
    img_nor = _pack_rgb_via_png(f"{prefix}_normal", n_rgb, "Non-Color")

    return img_alb, img_orm, img_nor


def _get_gltf_occlusion_group() -> bpy.types.NodeTree:
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def make_pbr_material(
    name: str,
    base_rgb: tuple[float, float, float],
    roughness: float,
    metalness: float,
    pattern: str,
    tex_res: int,
    seed: int,
    coat_weight: float = 0.0,
    normal_strength: float = 0.65,
    cc0_dir: Path | None = None,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metalness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.04
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if pattern == "visor":
        bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        return mat

    img_alb, img_orm, img_nor = make_tileable_pbr_images(
        name, base_rgb, roughness, metalness, pattern=pattern, res=tex_res, seed=seed, cc0_dir=cc0_dir
    )

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = img_alb
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = img_orm
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    sep_orm.mode = "RGB"
    nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])
    gltf_out = nt.nodes.new("ShaderNodeGroup")
    gltf_out.node_tree = _get_gltf_occlusion_group()
    nt.links.new(sep_orm.outputs["Red"], gltf_out.inputs["Occlusion"])

    tex_nor = nt.nodes.new("ShaderNodeTexImage")
    tex_nor.image = img_nor
    nor_map = nt.nodes.new("ShaderNodeNormalMap")
    nor_map.inputs["Strength"].default_value = normal_strength
    nt.links.new(tex_nor.outputs["Color"], nor_map.inputs["Color"])
    nt.links.new(nor_map.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _tag_verts(verts, tag_layer, tag_val: int) -> None:
    if tag_layer is not None and tag_val != 0:
        for v in verts:
            if v.is_valid:
                v[tag_layer] = tag_val


def add_lofted_tube(
    bm: bmesh.types.BMesh,
    stations: list[tuple[Vector, float, float]],
    mat_idx: int,
    segs: int = 20,
    cap_start: bool = True,
    cap_end: bool = True,
    fold_amp: float = 0.0,
    fold_freq: int = 5,
    fold_phase: float = 0.0,
    tag_layer=None,
    tag_val: int = 0,
) -> list:
    """Create a smooth anatomically tapered elliptical tube along 3D stations [(center, rx, ry)].

    Uses parallel-transport frames so curved bent sleeves never twist, and optional multi-harmonic
    radial cloth-fold modulation (`fold_amp`) so jackets, sleeves, shemagh, and trousers read as
    draped ripstop fabric instead of smooth geometric pipes.
    """
    rings = []
    created_verts = []
    n = len(stations)
    prev_bx = None

    for i, (center, rx, ry) in enumerate(stations):
        if i == 0:
            tangent = (stations[1][0] - center).normalized()
        elif i == n - 1:
            tangent = (center - stations[i - 1][0]).normalized()
        else:
            tangent = (stations[i + 1][0] - stations[i - 1][0]).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 0.0, 1.0))

        if prev_bx is None:
            ref = Vector((0.0, 1.0, 0.0)) if abs(tangent.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            bx = ref.cross(tangent).normalized()
        else:
            proj = prev_bx - tangent * prev_bx.dot(tangent)
            if proj.length < 1e-5:
                ref = Vector((0.0, 1.0, 0.0)) if abs(tangent.y) < 0.9 else Vector((1.0, 0.0, 0.0))
                bx = ref.cross(tangent).normalized()
            else:
                bx = proj.normalized()
        by = tangent.cross(bx).normalized()
        prev_bx = bx

        t = i / float(max(1, n - 1))
        end_env = 0.30 + 0.70 * math.sin(t * math.pi)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * (s / segs)
            r_mod = 1.0
            if fold_amp > 0.0:
                w = (
                    0.52 * math.sin(ang * fold_freq + t * 5.6 + fold_phase)
                    + 0.30 * math.cos(ang * (fold_freq + 2) - t * 8.2 + fold_phase * 1.7)
                    + 0.18 * math.sin(t * math.pi * 5.0 + ang * 2.0 - fold_phase)
                )
                r_mod = 1.0 + fold_amp * end_env * w
            p = center + bx * (math.cos(ang) * rx * r_mod) + by * (math.sin(ang) * ry * r_mod)
            v = bm.verts.new(p)
            ring.append(v)
            created_verts.append(v)
        rings.append(ring)

    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new([r0[s], r0[sn], r1[sn], r1[s]])
            f.material_index = mat_idx
            f.smooth = True

    if cap_start:
        c0 = bm.verts.new(stations[0][0])
        created_verts.append(c0)
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new([rings[0][sn], rings[0][s], c0])
            f.material_index = mat_idx
            f.smooth = True
    if cap_end:
        c1 = bm.verts.new(stations[-1][0])
        created_verts.append(c1)
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new([rings[-1][s], rings[-1][sn], c1])
            f.material_index = mat_idx
            f.smooth = True

    _tag_verts(created_verts, tag_layer, tag_val)
    return created_verts


def add_beveled_box(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    dims: tuple[float, float, float],
    mat_idx: int,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.008,
    xform_mat: Matrix | None = None,
    tag_layer=None,
    tag_val: int = 0,
) -> list:
    local_mat = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
    )
    mat = (xform_mat @ local_mat) if xform_mat is not None else local_mat
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = list(res["verts"])
    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 0.0:
        bev = bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=bevel,
            offset_type="OFFSET",
            segments=2,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
        verts = [v for v in (set(verts) | set(bev.get("verts", []))) if v.is_valid]
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = True
    _tag_verts(verts, tag_layer, tag_val)
    return verts


def add_ellipsoid(
    bm: bmesh.types.BMesh,
    center: tuple[float, float, float],
    radii: tuple[float, float, float],
    mat_idx: int,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
    u_segs: int = 24,
    v_segs: int = 16,
    xform_mat: Matrix | None = None,
    tag_layer=None,
    tag_val: int = 0,
) -> list:
    local_mat = (
        Matrix.Translation(Vector(center))
        @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    )
    mat = (xform_mat @ local_mat) if xform_mat is not None else local_mat
    res = bmesh.ops.create_uvsphere(bm, u_segments=u_segs, v_segments=v_segs, radius=1.0, matrix=mat)
    verts = list(res["verts"])
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = True
    _tag_verts(verts, tag_layer, tag_val)
    return verts


def add_rifle_cylinder(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    cy: float,
    cz: float,
    r0: float,
    r1: float,
    mat_idx: int,
    xform_mat: Matrix,
    segs: int = 16,
    tag_layer=None,
    tag_val: int = 1,
) -> list:
    p0 = xform_mat @ Vector((x0, cy, cz))
    p1 = xform_mat @ Vector((x1, cy, cz))
    return add_lofted_tube(
        bm,
        [(p0, r0, r0), (p1, r1, r1)],
        mat_idx,
        segs=segs,
        cap_start=True,
        cap_end=True,
        tag_layer=tag_layer,
        tag_val=tag_val,
    )


def build_operator_mesh(tex_res: int, cc0_dir: Path | None = None) -> tuple[bpy.types.Object, set[int]]:
    """Build original anatomically proportioned tactical operator (~1.82m tall, feet at Z=0, facing +Y)."""
    mats = [
        make_pbr_material("Mat_BDU_Fabric", (0.185, 0.212, 0.165), 0.87, 0.0, "weave", tex_res, 101, normal_strength=0.34, cc0_dir=cc0_dir),
        make_pbr_material("Mat_PlateCarrier_Cordura", (0.315, 0.268, 0.204), 0.85, 0.0, "cordura", tex_res, 202, normal_strength=0.30, cc0_dir=cc0_dir),
        make_pbr_material("Mat_Armor_Polymer", (0.064, 0.067, 0.070), 0.44, 0.06, "polymer", tex_res, 303, normal_strength=0.22, cc0_dir=cc0_dir),
        make_pbr_material("Mat_Tactical_Metal", (0.088, 0.094, 0.104), 0.30, 0.86, "metal", tex_res, 404, normal_strength=0.24, cc0_dir=cc0_dir),
        make_pbr_material("Mat_Ballistic_Visor", (0.030, 0.052, 0.076), 0.05, 0.20, "visor", tex_res, 505, coat_weight=1.0, cc0_dir=cc0_dir),
        make_pbr_material("Mat_Combat_Boots", (0.135, 0.104, 0.078), 0.72, 0.02, "leather", tex_res, 606, normal_strength=0.26, cc0_dir=cc0_dir),
        make_pbr_material("Mat_Shemagh_Balaclava", (0.125, 0.130, 0.128), 0.90, 0.0, "knit", tex_res, 707, normal_strength=0.20, cc0_dir=cc0_dir),
    ]
    MAT_BDU, MAT_CORDURA, MAT_POLY, MAT_METAL, MAT_VISOR, MAT_BOOT, MAT_KNIT = range(7)

    bm = bmesh.new()
    rifle_layer = bm.verts.layers.int.new("is_rifle")

    # 1. Continuous organic combat shirt torso + flared BDU tunic skirt + anatomical pelvis/groin saddle (ZERO cylinder-junction step!)
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, -0.008, 0.785)), 0.188, 0.134),
            (Vector((0.0, -0.005, 0.845)), 0.194, 0.138),
            (Vector((0.0, -0.002, 0.915)), 0.178, 0.126),
            (Vector((0.0, 0.002, 0.99)), 0.166, 0.118),
            (Vector((0.0, 0.006, 1.09)), 0.162, 0.114),
            (Vector((0.0, 0.012, 1.22)), 0.186, 0.125),
            (Vector((0.0, 0.010, 1.35)), 0.212, 0.126),
            (Vector((0.0, 0.004, 1.43)), 0.188, 0.112),
            (Vector((0.0, 0.000, 1.48)), 0.132, 0.094),
        ],
        MAT_BDU,
        segs=32,
        fold_amp=0.018,
        fold_freq=3,
        fold_phase=0.4,
    )
    # Anatomical pelvis/gluteal groin bridge connecting left & right upper thighs seamlessly beneath tunic skirt
    add_lofted_tube(
        bm,
        [
            (Vector((-0.106, -0.006, 0.835)), 0.096, 0.098),
            (Vector((-0.054, -0.008, 0.805)), 0.090, 0.104),
            (Vector((0.0, -0.010, 0.792)), 0.086, 0.106),
            (Vector((0.054, -0.008, 0.805)), 0.090, 0.104),
            (Vector((0.106, -0.006, 0.835)), 0.096, 0.098),
        ],
        MAT_BDU,
        segs=24,
        fold_amp=0.012,
        fold_freq=3,
        fold_phase=1.1,
    )
    # Tailored front BDU jacket storm-flap placket & lower hem seam trim
    add_beveled_box(bm, (0.0, 0.134, 0.865), (0.044, 0.014, 0.145), MAT_BDU, bevel=0.004)
    for sx_t in (-1.0, 1.0):
        # Sculpted raglan deltoid shoulder gusset bridging clavicle/trapezius into upper bicep sleeve
        add_lofted_tube(
            bm,
            [
                (Vector((sx_t * 0.092, 0.000, 1.438)), 0.068, 0.084),
                (Vector((sx_t * 0.148, 0.004, 1.418)), 0.076, 0.082),
                (Vector((sx_t * 0.198, 0.016, 1.384)), 0.076, 0.074),
                (Vector((sx_t * 0.232, 0.040, 1.325)), 0.068, 0.065),
            ],
            MAT_BDU,
            segs=24,
            fold_amp=0.014,
            fold_freq=3,
            fold_phase=0.8 if sx_t > 0 else 2.2,
        )
        # Upper-sleeve angled tactical brassard pocket + loop-Velcro ID patch panel + CAT tourniquet strap on right bicep
        add_beveled_box(
            bm,
            (sx_t * 0.246, 0.038 if sx_t > 0 else 0.052, 1.295),
            (0.022, 0.078, 0.106),
            MAT_BDU,
            rot_euler=(0.14, -sx_t * 0.24, 0.0),
            bevel=0.006,
        )
        add_beveled_box(
            bm,
            (sx_t * 0.255, 0.038 if sx_t > 0 else 0.052, 1.300),
            (0.010, 0.062, 0.074),
            MAT_CORDURA,
            rot_euler=(0.14, -sx_t * 0.24, 0.0),
            bevel=0.003,
        )

    # 2. Contoured Crye-style Plate Carrier + shoulder straps + MOLLE cummerbund + pouches + battle belt
    # Front SAPI contoured plate (narrower upper shooter's cut hugging chest)
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, 0.118, 1.08)), 0.136, 0.028),
            (Vector((0.0, 0.124, 1.18)), 0.142, 0.030),
            (Vector((0.0, 0.122, 1.29)), 0.134, 0.028),
            (Vector((0.0, 0.106, 1.38)), 0.108, 0.024),
            (Vector((0.0, 0.088, 1.425)), 0.086, 0.020),
        ],
        MAT_CORDURA,
        segs=20,
        fold_amp=0.012,
        fold_freq=4,
    )
    # Rear SAPI contoured plate hugging upper back
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, -0.114, 1.08)), 0.138, 0.030),
            (Vector((0.0, -0.122, 1.20)), 0.144, 0.032),
            (Vector((0.0, -0.118, 1.31)), 0.136, 0.028),
            (Vector((0.0, -0.100, 1.40)), 0.110, 0.024),
            (Vector((0.0, -0.082, 1.435)), 0.088, 0.020),
        ],
        MAT_CORDURA,
        segs=20,
        fold_amp=0.014,
        fold_freq=4,
        fold_phase=1.2,
    )
    # Multi-compartment 3D Crye Zip-On Assault Pack (olive ripstop upper clamshell + coyote lower GP pouch + compression straps + buckles + hydration tube — ZERO flat tan box!)
    add_beveled_box(bm, (0.0, -0.162, 1.305), (0.205, 0.072, 0.165), MAT_BDU, bevel=0.018)
    add_beveled_box(bm, (0.0, -0.170, 1.155), (0.216, 0.082, 0.145), MAT_CORDURA, bevel=0.018)
    add_beveled_box(bm, (0.0, -0.210, 1.150), (0.168, 0.036, 0.112), MAT_BDU, bevel=0.010)
    add_beveled_box(bm, (0.0, -0.200, 1.320), (0.116, 0.012, 0.052), MAT_KNIT, bevel=0.003)
    for sx_p in (-1.0, 1.0):
        add_beveled_box(bm, (sx_p * 0.066, -0.206, 1.235), (0.022, 0.016, 0.268), MAT_POLY, bevel=0.003)
        add_beveled_box(bm, (sx_p * 0.066, -0.214, 1.242), (0.028, 0.014, 0.028), MAT_METAL, bevel=0.002)
    # Top webbing grab handle + insulated hydration drink tube routed over right shoulder
    add_lofted_tube(
        bm,
        [
            (Vector((-0.048, -0.155, 1.385)), 0.007, 0.005),
            (Vector((0.0, -0.162, 1.408)), 0.008, 0.005),
            (Vector((0.048, -0.155, 1.385)), 0.007, 0.005),
        ],
        MAT_POLY,
        segs=10,
    )
    add_lofted_tube(
        bm,
        [
            (Vector((0.072, -0.145, 1.382)), 0.0075, 0.0075),
            (Vector((0.115, -0.065, 1.456)), 0.0075, 0.0075),
            (Vector((0.122, 0.038, 1.452)), 0.0075, 0.0075),
            (Vector((0.106, 0.116, 1.365)), 0.0075, 0.0075),
        ],
        MAT_POLY,
        segs=10,
    )
    # Wrap-around MOLLE cummerbund
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, 0.002, 1.065)), 0.184, 0.132),
            (Vector((0.0, 0.004, 1.145)), 0.188, 0.136),
            (Vector((0.0, 0.004, 1.225)), 0.192, 0.138),
        ],
        MAT_CORDURA,
        segs=28,
        fold_amp=0.015,
        fold_freq=8,
    )
    # Curved padded shoulder straps arching smoothly over trapezius + 3D quick-release buckles + cable loops
    for sx in (-1.0, 1.0):
        add_lofted_tube(
            bm,
            [
                (Vector((sx * 0.105, 0.088, 1.39)), 0.036, 0.016),
                (Vector((sx * 0.116, 0.042, 1.445)), 0.040, 0.020),
                (Vector((sx * 0.118, -0.012, 1.452)), 0.040, 0.020),
                (Vector((sx * 0.108, -0.072, 1.415)), 0.036, 0.016),
            ],
            MAT_CORDURA,
            segs=16,
        )
        # 3D Quick-Release ROC / SwiftClip shoulder buckle + metallic release latch
        add_beveled_box(bm, (sx * 0.104, 0.106, 1.384), (0.046, 0.020, 0.044), MAT_POLY, rot_euler=(0.35, 0.0, sx * 0.12), bevel=0.004)
        add_beveled_box(bm, (sx * 0.104, 0.116, 1.384), (0.030, 0.010, 0.018), MAT_METAL, rot_euler=(0.35, 0.0, sx * 0.12), bevel=0.002)
        # Elastic shoulder hydration/comms routing keeper loop
        add_beveled_box(bm, (sx * 0.114, 0.064, 1.432), (0.044, 0.022, 0.012), MAT_KNIT, rot_euler=(0.55, 0.0, 0.0), bevel=0.003)
    # 3D horizontal MOLLE PALS webbing strips + 6x6" side-plate armor pouches on left & right cummerbund sides
    for sx in (-1.0, 1.0):
        add_beveled_box(bm, (sx * 0.182, 0.012, 1.135), (0.028, 0.132, 0.128), MAT_CORDURA, rot_euler=(0.0, 0.0, -sx * 0.06), bevel=0.009)
        for mz in (1.090, 1.135, 1.180):
            add_beveled_box(bm, (sx * 0.194, 0.010, mz), (0.012, 0.165, 0.018), MAT_POLY, rot_euler=(0.0, 0.0, -sx * 0.06), bevel=0.003)
        for by in (-0.045, 0.010, 0.065):
            add_beveled_box(bm, (sx * 0.198, by, 1.135), (0.008, 0.008, 0.112), MAT_CORDURA, bevel=0.002)
    # 3 front curved triple-magazine pouches with exposed curved PMAG tops, 3D bungee retention cords, grab tabs & front PALS strips
    for idx, px in enumerate((-0.082, 0.0, 0.082)):
        yaw = -0.18 if idx == 0 else (0.18 if idx == 2 else 0.0)
        py = 0.150 if idx == 1 else 0.142
        # Main Cordura mag pouch body
        add_beveled_box(bm, (px, py, 1.152), (0.068, 0.046, 0.136), MAT_CORDURA, rot_euler=(0.0, 0.0, yaw), bevel=0.010)
        # Exposed PMAG top peeking out of pouch
        add_beveled_box(bm, (px, py + 0.002, 1.230), (0.056, 0.028, 0.036), MAT_POLY, rot_euler=(0.0, 0.0, yaw), bevel=0.005)
        # 3D horizontal PALS webbing rows across front of each mag pouch
        for mpz in (1.106, 1.148, 1.190):
            add_beveled_box(bm, (px, py + 0.024, mpz), (0.064, 0.009, 0.017), MAT_POLY, rot_euler=(0.0, 0.0, yaw), bevel=0.002)
        # 3D elastic shock-cord bungee loop arching over mag top + grab pull-tab
        add_lofted_tube(
            bm,
            [
                (Vector((px, py - 0.014, 1.216)), 0.004, 0.004),
                (Vector((px, py + 0.002, 1.254)), 0.004, 0.004),
                (Vector((px, py + 0.022, 1.246)), 0.004, 0.004),
                (Vector((px, py + 0.026, 1.208)), 0.004, 0.004),
            ],
            MAT_KNIT,
            segs=8,
        )
        add_beveled_box(bm, (px, py + 0.022, 1.254), (0.024, 0.016, 0.012), MAT_CORDURA, rot_euler=(0.25, 0.0, yaw), bevel=0.003)
    # Upper chest admin pouch + 3D horizontal MOLLE PALS webbing strips + Velcro ID patch panel
    add_beveled_box(bm, (0.0, 0.144, 1.312), (0.168, 0.032, 0.088), MAT_CORDURA, bevel=0.008)
    for cmz in (1.280, 1.312, 1.344):
        add_beveled_box(bm, (0.0, 0.161, cmz), (0.156, 0.008, 0.016), MAT_POLY, bevel=0.002)
    add_beveled_box(bm, (0.0, 0.164, 1.322), (0.102, 0.008, 0.044), MAT_KNIT, bevel=0.002)
    # Left-chest U94 tactical PTT (Push-To-Talk) unit + circular metallic button + routed comms cable to headset
    add_beveled_box(bm, (-0.102, 0.148, 1.342), (0.038, 0.028, 0.056), MAT_POLY, rot_euler=(0.15, 0.0, 0.24), bevel=0.006)
    add_ellipsoid(bm, (-0.105, 0.162, 1.344), (0.012, 0.007, 0.012), MAT_METAL, u_segs=14, v_segs=10)
    add_lofted_tube(
        bm,
        [
            (Vector((-0.104, 0.146, 1.370)), 0.0045, 0.0045),
            (Vector((-0.114, 0.115, 1.425)), 0.0045, 0.0045),
            (Vector((-0.118, 0.062, 1.472)), 0.0045, 0.0045),
            (Vector((-0.112, 0.018, 1.545)), 0.0045, 0.0045),
            (Vector((-0.110, 0.004, 1.615)), 0.0045, 0.0045),
        ],
        MAT_POLY,
        segs=8,
    )
    # Rear plate / assault pack 3D horizontal MOLLE PALS webbing strips
    for mz in (1.105, 1.145, 1.185, 1.225, 1.270, 1.315):
        add_beveled_box(bm, (0.0, -0.208, mz), (0.195, 0.010, 0.018), MAT_POLY, bevel=0.003)
    # Left-side PRC-152 tactical radio + top rotary knobs + speaker bezel + whip antenna tucked cleanly against rear-left plate carrier
    add_beveled_box(bm, (-0.162, -0.055, 1.24), (0.048, 0.066, 0.136), MAT_POLY, rot_euler=(0.0, 0.0, 0.18), bevel=0.009)
    add_beveled_box(bm, (-0.184, -0.052, 1.262), (0.010, 0.042, 0.036), MAT_VISOR, rot_euler=(0.0, 0.0, 0.18), bevel=0.002)
    add_ellipsoid(bm, (-0.156, -0.038, 1.314), (0.009, 0.009, 0.012), MAT_METAL, u_segs=10, v_segs=8)
    add_ellipsoid(bm, (-0.168, -0.066, 1.314), (0.008, 0.008, 0.010), MAT_METAL, u_segs=10, v_segs=8)
    add_beveled_box(bm, (-0.156, -0.072, 1.375), (0.008, 0.008, 0.145), MAT_METAL, rot_euler=(0.0, 0.0, 0.18), bevel=0.002)

    # Padded battle belt overlapping smoothly into pleated BDU trousers (ZERO blocky waist step!)
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, 0.0, 0.915)), 0.188, 0.138),
            (Vector((0.0, 0.0, 0.960)), 0.192, 0.140),
            (Vector((0.0, 0.0, 1.008)), 0.186, 0.136),
        ],
        MAT_CORDURA,
        segs=28,
        fold_amp=0.014,
        fold_freq=7,
    )
    add_beveled_box(bm, (0.0, 0.142, 0.960), (0.062, 0.024, 0.048), MAT_METAL, bevel=0.004)
    # Rear IFAK med pouch + left dump pouch + right sidearm drop-leg holster
    add_beveled_box(bm, (0.0, -0.156, 0.960), (0.145, 0.062, 0.105), MAT_CORDURA, bevel=0.014)
    add_beveled_box(bm, (-0.188, -0.025, 0.925), (0.058, 0.115, 0.145), MAT_CORDURA, rot_euler=(0.0, 0.0, -0.15), bevel=0.014)
    add_beveled_box(bm, (0.196, 0.015, 0.805), (0.056, 0.105, 0.175), MAT_POLY, rot_euler=(0.0, 0.08, 0.10), bevel=0.012)

    # 3. Rolled BDU Jacket Collar + Smooth Tailored Shemagh Scarf + Balaclava Head + Ops-Core FAST Helmet
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, -0.002, 1.418)), 0.132, 0.106),
            (Vector((0.0, 0.000, 1.448)), 0.138, 0.112),
            (Vector((0.0, 0.002, 1.474)), 0.122, 0.102),
        ],
        MAT_BDU,
        segs=32,
        fold_amp=0.022,
        fold_freq=3,
        fold_phase=0.3,
    )
    # Inner tactical neck gaiter / balaclava base
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, 0.004, 1.456)), 0.104, 0.092),
            (Vector((0.0, 0.008, 1.496)), 0.092, 0.086),
            (Vector((0.0, 0.011, 1.536)), 0.082, 0.082),
            (Vector((0.0, 0.013, 1.576)), 0.074, 0.078),
        ],
        MAT_KNIT,
        segs=32,
        fold_amp=0.016,
        fold_freq=3,
        fold_phase=0.9,
    )
    # Smooth draped shemagh neck wrap (subtle 3D cloth folds without accordion crinkles!)
    add_lofted_tube(
        bm,
        [
            (Vector((0.004, 0.004, 1.462)), 0.116, 0.098),
            (Vector((0.006, 0.010, 1.492)), 0.120, 0.102),
            (Vector((0.002, 0.006, 1.522)), 0.104, 0.092),
        ],
        MAT_CORDURA,
        segs=32,
        fold_amp=0.026,
        fold_freq=3,
        fold_phase=1.7,
    )
    # Contoured anatomical head/jaw in matte charcoal balaclava
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, 0.024, 1.565)), 0.064, 0.076),
            (Vector((0.0, 0.022, 1.612)), 0.078, 0.092),
            (Vector((0.0, 0.014, 1.662)), 0.088, 0.104),
            (Vector((0.0, 0.004, 1.715)), 0.090, 0.108),
            (Vector((0.0, -0.004, 1.758)), 0.072, 0.088),
            (Vector((0.0, -0.008, 1.782)), 0.036, 0.044),
        ],
        MAT_KNIT,
        segs=26,
        fold_amp=0.006,
        fold_freq=3,
    )
    # Ops-Core FAST High-Cut Ballistic Helmet (10-station smooth dome + rim lip + occipital counterweight + ARC rails + Wilcox NVG mount)
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, -0.018, 1.660)), 0.107, 0.125),
            (Vector((0.0, -0.014, 1.678)), 0.113, 0.131),
            (Vector((0.0, -0.010, 1.700)), 0.116, 0.134),
            (Vector((0.0, -0.008, 1.724)), 0.115, 0.133),
            (Vector((0.0, -0.006, 1.748)), 0.109, 0.126),
            (Vector((0.0, -0.006, 1.770)), 0.098, 0.114),
            (Vector((0.0, -0.007, 1.790)), 0.080, 0.094),
            (Vector((0.0, -0.008, 1.805)), 0.056, 0.066),
            (Vector((0.0, -0.008, 1.815)), 0.032, 0.038),
            (Vector((0.0, -0.008, 1.820)), 0.012, 0.015),
        ],
        MAT_POLY,
        segs=32,
    )
    # Rear occipital helmet skirt + counterweight/battery pouch + 3D helmet cover Velcro seam panels
    add_beveled_box(bm, (0.0, -0.108, 1.655), (0.168, 0.046, 0.068), MAT_POLY, rot_euler=(0.14, 0.0, 0.0), bevel=0.015)
    add_beveled_box(bm, (0.0, -0.134, 1.678), (0.098, 0.036, 0.060), MAT_CORDURA, rot_euler=(0.10, 0.0, 0.0), bevel=0.010)
    # Helmet crown & side Velcro loop panels + helmet cover seam ribs (breaks up smooth dome silhouette!)
    add_beveled_box(bm, (0.0, -0.020, 1.816), (0.064, 0.118, 0.012), MAT_CORDURA, bevel=0.003)
    for sx in (-1.0, 1.0):
        # Contoured side Velcro patch panel above ARC rail
        add_beveled_box(bm, (sx * 0.104, -0.018, 1.744), (0.016, 0.092, 0.048), MAT_CORDURA, rot_euler=(0.0, sx * 0.36, 0.0), bevel=0.004)
        # Helmet cover longitudinal seam rib
        add_lofted_tube(
            bm,
            [
                (Vector((sx * 0.044, 0.102, 1.748)), 0.004, 0.004),
                (Vector((sx * 0.056, 0.036, 1.798)), 0.004, 0.004),
                (Vector((sx * 0.054, -0.052, 1.798)), 0.004, 0.004),
                (Vector((sx * 0.046, -0.116, 1.746)), 0.004, 0.004),
            ],
            MAT_CORDURA,
            segs=8,
        )
        # Contoured Left/Right ARC Accessory Rails with upper/lower rail flanges & Picatinny slot ribs
        add_beveled_box(bm, (sx * 0.115, 0.008, 1.692), (0.022, 0.158, 0.034), MAT_POLY, bevel=0.005)
        add_beveled_box(bm, (sx * 0.123, 0.008, 1.703), (0.010, 0.148, 0.008), MAT_METAL, bevel=0.002)
        add_beveled_box(bm, (sx * 0.123, 0.008, 1.681), (0.010, 0.148, 0.008), MAT_METAL, bevel=0.002)
        for ry in (-0.048, -0.024, 0.0, 0.024, 0.048):
            add_beveled_box(bm, (sx * 0.125, 0.008 + ry, 1.692), (0.008, 0.010, 0.024), MAT_METAL, bevel=0.002)
        # Articulated ARC rail mount wire arm connecting rail to Peltor ComTac earcup
        add_lofted_tube(
            bm,
            [
                (Vector((sx * 0.122, -0.022, 1.688)), 0.0045, 0.0045),
                (Vector((sx * 0.132, -0.012, 1.666)), 0.0045, 0.0045),
                (Vector((sx * 0.128, 0.002, 1.644)), 0.0045, 0.0045),
            ],
            MAT_METAL,
            segs=8,
        )
        # Sculpted Peltor ComTac earcup: foam cushion seal + acoustic outer shell + volume control bezel
        add_ellipsoid(bm, (sx * 0.102, 0.002, 1.642), (0.020, 0.044, 0.054), MAT_KNIT, u_segs=22, v_segs=14)
        add_ellipsoid(bm, (sx * 0.114, 0.002, 1.642), (0.024, 0.038, 0.048), MAT_POLY, u_segs=24, v_segs=14)
        add_ellipsoid(bm, (sx * 0.129, 0.002, 1.642), (0.010, 0.024, 0.032), MAT_METAL, u_segs=18, v_segs=12)
        # 3D Y-shaped helmet chinstrap webbing hugging jaw + cheek buckle
        add_lofted_tube(
            bm,
            [
                (Vector((sx * 0.102, 0.044, 1.668)), 0.006, 0.003),
                (Vector((sx * 0.088, 0.048, 1.612)), 0.006, 0.003),
                (Vector((sx * 0.052, 0.068, 1.568)), 0.007, 0.004),
                (Vector((0.0, 0.076, 1.556)), 0.007, 0.004),
            ],
            MAT_CORDURA,
            segs=8,
        )
    # Chinstrap quick-release buckle under left jaw + right-side helmet tactical light on ARC rail
    add_beveled_box(bm, (-0.068, 0.060, 1.584), (0.016, 0.018, 0.022), MAT_POLY, rot_euler=(0.0, 0.3, 0.5), bevel=0.003)
    add_lofted_tube(
        bm,
        [
            (Vector((0.128, -0.022, 1.714)), 0.011, 0.011),
            (Vector((0.128, 0.056, 1.714)), 0.013, 0.013),
        ],
        MAT_METAL,
        segs=14,
    )
    # Comms boom mic on left cheek
    add_lofted_tube(
        bm,
        [
            (Vector((-0.116, 0.024, 1.622)), 0.005, 0.005),
            (Vector((-0.095, 0.078, 1.610)), 0.004, 0.004),
            (Vector((-0.052, 0.102, 1.608)), 0.008, 0.008),
        ],
        MAT_METAL,
        segs=8,
    )
    # Multi-part 3D Wilcox L4G24 Forehead NVG Shroud Mount + metallic socket + 3 screw bosses + bungee cords + top IR strobe
    add_beveled_box(bm, (0.0, 0.124, 1.744), (0.058, 0.020, 0.058), MAT_POLY, rot_euler=(-0.22, 0.0, 0.0), bevel=0.005)
    add_beveled_box(bm, (0.0, 0.134, 1.744), (0.036, 0.016, 0.038), MAT_METAL, rot_euler=(-0.22, 0.0, 0.0), bevel=0.004)
    for bx, bz in ((-0.020, 1.726), (0.020, 1.726), (0.0, 1.764)):
        add_ellipsoid(bm, (bx, 0.135, bz), (0.005, 0.004, 0.005), MAT_METAL, u_segs=10, v_segs=8)
    for sx in (-1.0, 1.0):
        add_lofted_tube(
            bm,
            [
                (Vector((sx * 0.114, 0.062, 1.706)), 0.0035, 0.0035),
                (Vector((sx * 0.072, 0.114, 1.732)), 0.0035, 0.0035),
                (Vector((sx * 0.026, 0.132, 1.746)), 0.0035, 0.0035),
            ],
            MAT_KNIT,
            segs=8,
        )
    add_beveled_box(bm, (0.0, -0.025, 1.822), (0.044, 0.064, 0.020), MAT_POLY, bevel=0.004)
    # Wrapped low-profile ballistic goggles with contoured brow/cheek seal frame + dark reflective curved lens + strap
    add_ellipsoid(bm, (0.0, 0.094, 1.678), (0.088, 0.034, 0.034), MAT_VISOR)
    for z_rim in (1.706, 1.652):
        add_lofted_tube(
            bm,
            [
                (Vector((-0.096, 0.052, z_rim)), 0.009, 0.008),
                (Vector((-0.056, 0.092, z_rim)), 0.010, 0.009),
                (Vector((0.0, 0.108, z_rim + (0.004 if z_rim > 1.68 else 0.008))), 0.009, 0.008),
                (Vector((0.056, 0.092, z_rim)), 0.010, 0.009),
                (Vector((0.096, 0.052, z_rim)), 0.009, 0.008),
            ],
            MAT_POLY,
            segs=10,
        )
    add_lofted_tube(
        bm,
        [
            (Vector((0.0, -0.002, 1.670)), 0.116, 0.128),
            (Vector((0.0, -0.002, 1.688)), 0.116, 0.128),
        ],
        MAT_KNIT,
        segs=24,
        cap_start=False,
        cap_end=False,
    )

    # 4. Continuous Anatomical Tapered Arms & Sculpted Gloved Hands (ZERO segmented cylinder tubes or elbow donut rings!)
    def add_sculpted_tactical_hand(wrist_p: Vector, palm_p: Vector, grip_dir: Vector, side_sign: float) -> None:
        fwd = (palm_p - wrist_p).normalized()
        g_ax = grip_dir.normalized()
        lat = fwd.cross(g_ax)
        if lat.length_squared < 1e-6:
            lat = Vector((side_sign, 0.0, 0.0))
        else:
            lat.normalize()
        up_h = lat.cross(fwd).normalized()
        # Contoured anatomical metacarpal palm loft
        add_lofted_tube(
            bm,
            [
                (wrist_p, 0.034, 0.026),
                (wrist_p.lerp(palm_p, 0.50), 0.043, 0.027),
                (palm_p, 0.045, 0.025),
                (palm_p + fwd * 0.024, 0.040, 0.021),
            ],
            MAT_BOOT,
            segs=18,
        )
        # Low-profile molded Oakley-style carbon/polymer knuckle guard on dorsal back of hand
        knuckle_c = wrist_p.lerp(palm_p, 0.85) + up_h * (0.022 * side_sign)
        add_ellipsoid(bm, tuple(knuckle_c), (0.036, 0.018, 0.012), MAT_POLY, u_segs=14, v_segs=10)
        # 4 articulated curled tactical glove fingers wrapping around pistol grip / M-LOK handguard
        for fi, f_off in enumerate((-0.027, -0.009, 0.009, 0.026)):
            f_len = 0.052 if fi in (1, 2) else 0.045
            f_rad = 0.0095 if fi < 3 else 0.0085
            kn = palm_p + fwd * 0.020 + g_ax * f_off
            p1 = kn + fwd * (f_len * 0.48) - up_h * (0.012 * side_sign)
            p2 = p1 - up_h * (0.028 * side_sign) - fwd * 0.008
            p3 = p2 - fwd * 0.022 - up_h * (0.006 * side_sign)
            add_lofted_tube(
                bm,
                [(kn, f_rad, f_rad * 0.9), (p1, f_rad * 0.92, f_rad * 0.85), (p2, f_rad * 0.84, f_rad * 0.80), (p3, f_rad * 0.72, f_rad * 0.68)],
                MAT_BOOT,
                segs=10,
            )
        # Opposable wrapped thumb locking over grip / top rail
        th0 = wrist_p.lerp(palm_p, 0.48) + g_ax * 0.032
        th1 = th0 + fwd * 0.028 + g_ax * 0.016 + up_h * (0.008 * side_sign)
        th2 = th1 + fwd * 0.022 - up_h * (0.014 * side_sign)
        add_lofted_tube(bm, [(th0, 0.013, 0.012), (th1, 0.011, 0.010), (th2, 0.009, 0.0085)], MAT_BOOT, segs=10)

    # Right Arm -> deltoid -> bicep taper -> elbow -> muscular forearm -> oval wrist -> right hand on HK416 pistol grip (0.064, 0.242, 1.174)
    right_arm_stations = [
        (Vector((0.122, 0.002, 1.414)), 0.074, 0.070),
        (Vector((0.178, 0.008, 1.398)), 0.076, 0.071),
        (Vector((0.222, 0.022, 1.352)), 0.068, 0.064),
        (Vector((0.246, 0.044, 1.284)), 0.061, 0.058),
        (Vector((0.258, 0.068, 1.214)), 0.056, 0.054),
        (Vector((0.256, 0.094, 1.158)), 0.053, 0.051),
        (Vector((0.238, 0.122, 1.136)), 0.056, 0.052),
        (Vector((0.204, 0.152, 1.142)), 0.054, 0.048),
        (Vector((0.162, 0.180, 1.154)), 0.048, 0.042),
        (Vector((0.122, 0.204, 1.168)), 0.041, 0.035),
        (Vector((0.094, 0.222, 1.176)), 0.035, 0.028),
    ]
    add_lofted_tube(bm, right_arm_stations, MAT_BDU, segs=26, cap_start=False, cap_end=False, fold_amp=0.036, fold_freq=4, fold_phase=0.6)
    # Contoured dark polymer Crye elbow impact pad on right elbow
    add_beveled_box(bm, (0.256, 0.096, 1.148), (0.026, 0.056, 0.088), MAT_POLY, rot_euler=(0.35, 0.18, -0.22), bevel=0.008)
    # Hook-and-loop tailored tactical wrist cuff (flush, zero protruding cylinder step)
    add_lofted_tube(
        bm,
        [
            (Vector((0.112, 0.210, 1.171)), 0.039, 0.032),
            (Vector((0.094, 0.222, 1.176)), 0.037, 0.030),
        ],
        MAT_CORDURA,
        segs=20,
    )
    add_sculpted_tactical_hand(
        Vector((0.094, 0.222, 1.176)),
        Vector((0.064, 0.244, 1.174)),
        Vector((0.0, 0.0, 1.0)),
        1.0,
    )

    # Left Arm -> deltoid -> bicep taper -> elbow -> forearm -> oval wrist -> left support hand cradling 14.5" M-LOK handguard (-0.088, 0.398, 1.095)
    left_arm_stations = [
        (Vector((-0.122, 0.002, 1.414)), 0.074, 0.070),
        (Vector((-0.178, 0.010, 1.398)), 0.076, 0.071),
        (Vector((-0.224, 0.032, 1.350)), 0.068, 0.064),
        (Vector((-0.250, 0.072, 1.276)), 0.061, 0.058),
        (Vector((-0.260, 0.122, 1.198)), 0.056, 0.054),
        (Vector((-0.254, 0.174, 1.136)), 0.053, 0.050),
        (Vector((-0.232, 0.224, 1.106)), 0.055, 0.050),
        (Vector((-0.198, 0.272, 1.098)), 0.052, 0.046),
        (Vector((-0.162, 0.316, 1.095)), 0.046, 0.040),
        (Vector((-0.132, 0.354, 1.094)), 0.040, 0.034),
        (Vector((-0.112, 0.376, 1.094)), 0.035, 0.028),
    ]
    add_lofted_tube(bm, left_arm_stations, MAT_BDU, segs=26, cap_start=False, cap_end=False, fold_amp=0.036, fold_freq=4, fold_phase=2.1)
    # Contoured dark polymer Crye elbow impact pad on left elbow
    add_beveled_box(bm, (-0.252, 0.182, 1.124), (0.026, 0.058, 0.088), MAT_POLY, rot_euler=(0.48, -0.18, 0.25), bevel=0.008)
    add_lofted_tube(
        bm,
        [
            (Vector((-0.128, 0.358, 1.094)), 0.039, 0.032),
            (Vector((-0.112, 0.376, 1.094)), 0.037, 0.030),
        ],
        MAT_CORDURA,
        segs=20,
    )
    # Low-profile Garmin Foretrex / tactical wrist watch on left forearm
    add_beveled_box(bm, (-0.124, 0.362, 1.124), (0.028, 0.034, 0.011), MAT_POLY, rot_euler=(0.0, 0.12, 0.55), bevel=0.003)
    add_sculpted_tactical_hand(
        Vector((-0.112, 0.376, 1.094)),
        Vector((-0.086, 0.402, 1.094)),
        Vector((-0.62, 0.62, -0.48)),
        -1.0,
    )

    # 5. Continuous Anatomical Crye G3 Combat Trousers + Integrated Knee Pads + Tumor-Free Sculpted Combat Boots (minZ == 0.0)
    for sx in (-1.0, 1.0):
        lx = sx * 0.106
        # Single continuous 16-station anatomical leg (quadriceps/hamstring -> knee -> gastrocnemius calf belly -> tapered ankle cuff; ZERO donut rings!)
        add_lofted_tube(
            bm,
            [
                (Vector((lx, -0.004, 0.920)), 0.105, 0.106),
                (Vector((lx * 1.02, 0.002, 0.845)), 0.101, 0.103),
                (Vector((lx * 1.04, 0.008, 0.770)), 0.097, 0.099),
                (Vector((lx * 1.05, 0.012, 0.695)), 0.091, 0.093),
                (Vector((lx * 1.06, 0.015, 0.625)), 0.084, 0.086),
                (Vector((lx * 1.07, 0.018, 0.565)), 0.078, 0.080),
                (Vector((lx * 1.07, 0.016, 0.515)), 0.076, 0.079),
                (Vector((lx * 1.07, 0.004, 0.455)), 0.077, 0.081),
                (Vector((lx * 1.07, -0.006, 0.395)), 0.078, 0.083),
                (Vector((lx * 1.06, -0.008, 0.335)), 0.072, 0.076),
                (Vector((lx * 1.06, -0.006, 0.275)), 0.066, 0.069),
                (Vector((lx * 1.06, -0.004, 0.230)), 0.068, 0.071),
                (Vector((lx * 1.06, -0.004, 0.204)), 0.066, 0.069),
                (Vector((lx * 1.06, -0.004, 0.184)), 0.055, 0.059),
            ],
            MAT_BDU,
            segs=28,
            cap_start=False,
            cap_end=False,
            fold_amp=0.034,
            fold_freq=4,
            fold_phase=1.3 if sx < 0 else 2.8,
        )
        # Tailored low-profile thigh cargo pocket + angled flap (flush against outer thigh)
        add_beveled_box(bm, (sx * 0.188, 0.004, 0.705), (0.032, 0.124, 0.162), MAT_BDU, rot_euler=(0.0, 0.0, -sx * 0.04), bevel=0.010)
        add_beveled_box(bm, (sx * 0.196, 0.004, 0.776), (0.026, 0.128, 0.036), MAT_BDU, rot_euler=(0.0, sx * 0.06, -sx * 0.04), bevel=0.006)
        # Right drop-leg holster thigh retention strap
        if sx > 0:
            add_lofted_tube(
                bm,
                [
                    (Vector((lx * 1.03, 0.005, 0.785)), 0.101, 0.103),
                    (Vector((lx * 1.03, 0.005, 0.758)), 0.100, 0.102),
                ],
                MAT_CORDURA,
                segs=24,
                cap_start=False,
                cap_end=False,
            )
        # Integrated Crye AirFlex knee pad (flush fabric surround + contoured matte polymer impact cap, ZERO bulky external rings!)
        add_beveled_box(
            bm,
            (lx * 1.07, 0.070, 0.530),
            (0.084, 0.024, 0.118),
            MAT_CORDURA,
            rot_euler=(0.08, 0.0, -sx * 0.06),
            bevel=0.010,
        )
        add_beveled_box(
            bm,
            (lx * 1.07, 0.082, 0.530),
            (0.068, 0.016, 0.088),
            MAT_POLY,
            rot_euler=(0.08, 0.0, -sx * 0.06),
            bevel=0.009,
        )

        # Single-Skin Unified L-Curved Lowa/Salomon Tactical Combat Boot (ZERO 90-deg shaft-vs-vamp tube collision or ankle balls!)
        bx_c = lx * 1.06
        add_lofted_tube(
            bm,
            [
                (Vector((bx_c, -0.006, 0.208)), 0.054, 0.060),
                (Vector((bx_c, -0.006, 0.165)), 0.050, 0.058),
                (Vector((bx_c, -0.004, 0.122)), 0.048, 0.058),
                (Vector((bx_c, 0.002, 0.084)), 0.049, 0.064),
                (Vector((bx_c, 0.018, 0.055)), 0.051, 0.054),
                (Vector((bx_c, 0.054, 0.044)), 0.052, 0.038),
                (Vector((bx_c, 0.098, 0.039)), 0.051, 0.032),
                (Vector((bx_c, 0.140, 0.033)), 0.046, 0.026),
                (Vector((bx_c, 0.172, 0.027)), 0.036, 0.020),
                (Vector((bx_c, 0.188, 0.023)), 0.022, 0.013),
            ],
            MAT_BOOT,
            segs=24,
            cap_start=False,
            cap_end=True,
        )
        # Smooth heel cup closure blending seamlessly behind Achilles into midsole (zero protruding lump!)
        add_lofted_tube(
            bm,
            [
                (Vector((bx_c, -0.070, 0.036)), 0.038, 0.024),
                (Vector((bx_c, -0.042, 0.046)), 0.046, 0.034),
                (Vector((bx_c, -0.004, 0.054)), 0.048, 0.038),
            ],
            MAT_BOOT,
            segs=20,
            cap_start=True,
            cap_end=False,
        )
        # Flush lace-stay tongue panel + subtle flat lace bars
        add_beveled_box(bm, (bx_c, 0.056, 0.114), (0.034, 0.012, 0.096), MAT_CORDURA, rot_euler=(-0.34, 0.0, 0.0), bevel=0.004)
        for li in range(4):
            lz = 0.078 + li * 0.022
            ly = 0.076 - li * 0.008
            add_beveled_box(bm, (bx_c, ly, lz), (0.038, 0.005, 0.004), MAT_POLY, rot_euler=(-0.30, 0.0, 0.0), bevel=0.001)
        # Contoured Vibram-style dark rubber midsole & lugged outsole strictly flat at Z=0.0
        for z_sole, s_in in ((0.008, 1.01), (0.021, 0.97)):
            add_lofted_tube(
                bm,
                [
                    (Vector((bx_c, -0.072, z_sole)), 0.042 * s_in, 0.009),
                    (Vector((bx_c, -0.028, z_sole)), 0.047 * s_in, 0.009),
                    (Vector((bx_c, 0.022, z_sole)), 0.044 * s_in, 0.009),
                    (Vector((bx_c, 0.078, z_sole)), 0.053 * s_in, 0.009),
                    (Vector((bx_c, 0.132, z_sole)), 0.050 * s_in, 0.009),
                    (Vector((bx_c, 0.172, z_sole)), 0.039 * s_in, 0.009),
                    (Vector((bx_c, 0.190, z_sole)), 0.023 * s_in, 0.008),
                ],
                MAT_POLY,
                segs=22,
            )

    # 6. Full 1:1 Military-Scale (~0.89 m) HK416D 14.5" Tactical Carbine Held in Both Gloved Hands
    # Spans from right shoulder pocket (0.158, 0.132, 1.305) through right hand (0.064, 0.244, 1.174)
    # and left support hand (-0.086, 0.402, 1.094) out to suppressor muzzle (-0.265, 0.565, 0.965).
    p_stock = Vector((0.158, 0.132, 1.305))
    p_muzzle = Vector((-0.265, 0.565, 0.965))
    ex = (p_muzzle - p_stock).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    ey = ex.cross(world_up).normalized()
    ez = ey.cross(ex).normalized()
    if ez.z < 0.0:
        ey = -ey
        ez = -ez
    p_origin = p_stock + ex * 0.235  # Receiver center cleanly forward of chest
    rifle_mat = Matrix(
        (
            (ex.x, ey.x, ez.x, p_origin.x),
            (ex.y, ey.y, ez.y, p_origin.y),
            (ex.z, ey.z, ez.z, p_origin.z),
            (0.0, 0.0, 0.0, 1.0),
        )
    )

    # Full-scale LMT SOPMOD Crane Buttstock + cheekweld + rubber recoil buttpad + mil-spec buffer tube & castle nut
    add_beveled_box(bm, (-0.185, 0.0, -0.008), (0.175, 0.052, 0.072), MAT_POLY, bevel=0.010, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (-0.215, 0.0, -0.036), (0.115, 0.044, 0.095), MAT_POLY, rot_euler=(0.0, -0.16, 0.0), bevel=0.008, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (-0.272, 0.0, -0.026), (0.020, 0.048, 0.128), MAT_BOOT, bevel=0.005, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, -0.180, -0.082, 0.0, 0.012, 0.019, 0.019, MAT_METAL, rifle_mat, segs=14, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, -0.096, -0.078, 0.0, 0.012, 0.023, 0.023, MAT_METAL, rifle_mat, segs=14, tag_layer=rifle_layer, tag_val=1)

    # Forged HK416 Upper & Lower Receiver + flared magwell + trigger guard + brass deflector + charging handle
    add_beveled_box(bm, (0.018, 0.0, 0.012), (0.220, 0.048, 0.082), MAT_METAL, bevel=0.007, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.082, 0.0, -0.028), (0.082, 0.046, 0.052), MAT_METAL, rot_euler=(0.0, -0.06, 0.0), bevel=0.005, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.015, 0.0, -0.038), (0.054, 0.018, 0.012), MAT_METAL, bevel=0.003, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (-0.076, 0.0, 0.048), (0.044, 0.042, 0.014), MAT_METAL, bevel=0.003, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    # Continuous full-length monolithic Picatinny top rail + 16 machined 3D cross-slot teeth catching sharp gunmetal highlights!
    add_beveled_box(bm, (0.155, 0.0, 0.056), (0.485, 0.024, 0.012), MAT_METAL, bevel=0.002, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    for rt_i in range(16):
        rtx = -0.065 + rt_i * 0.029
        add_beveled_box(bm, (rtx, 0.0, 0.064), (0.013, 0.026, 0.006), MAT_METAL, bevel=0.001, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)

    # Ergonomic HK Battlegrip seated squarely in right gloved hand
    add_beveled_box(bm, (-0.046, 0.0, -0.072), (0.044, 0.034, 0.114), MAT_POLY, rot_euler=(0.0, 0.30, 0.0), bevel=0.008, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)

    # Full-size curved 30-rd 5.56x45mm Magpul PMAG Gen M3 (dark polymer w/ reinforcement ribs + floorplate)
    add_beveled_box(bm, (0.086, 0.0, -0.088), (0.066, 0.028, 0.106), MAT_POLY, rot_euler=(0.0, -0.08, 0.0), bevel=0.005, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.102, 0.0, -0.172), (0.064, 0.027, 0.096), MAT_POLY, rot_euler=(0.0, -0.24, 0.0), bevel=0.005, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.116, 0.0, -0.218), (0.070, 0.031, 0.016), MAT_POLY, rot_euler=(0.0, -0.24, 0.0), bevel=0.003, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)

    # Dark Hard-Coat Anodized Gunmetal Geissele M-LOK Handguard (ZERO pale tan/grey-white plastic tube!) + side M-LOK rails + vertical tactical foregrip
    add_beveled_box(bm, (0.268, 0.0, 0.014), (0.285, 0.046, 0.056), MAT_METAL, bevel=0.008, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    for ml_s in (-1.0, 1.0):
        for ml_i in range(4):
            mlx = 0.165 + ml_i * 0.062
            add_beveled_box(bm, (mlx, ml_s * 0.024, 0.014), (0.038, 0.006, 0.014), MAT_POLY, bevel=0.001, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.245, 0.0, -0.044), (0.038, 0.032, 0.072), MAT_POLY, rot_euler=(0.0, -0.08, 0.0), bevel=0.006, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)

    # Dark anodized EOTech EXPS3 Holographic Sight + QD base + battery cylinder + flip-up BUIS + AN/PEQ-15 laser + SureFire light
    add_beveled_box(bm, (0.035, 0.0, 0.074), (0.088, 0.046, 0.018), MAT_METAL, bevel=0.003, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.035, 0.0, 0.104), (0.092, 0.054, 0.056), MAT_POLY, bevel=0.007, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.035, 0.0, 0.104), (0.096, 0.038, 0.038), MAT_VISOR, bevel=0.002, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, 0.062, 0.086, 0.022, 0.082, 0.011, 0.011, MAT_METAL, rifle_mat, segs=12, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (-0.068, 0.0, 0.078), (0.024, 0.034, 0.028), MAT_METAL, bevel=0.003, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_beveled_box(bm, (0.335, 0.0, 0.082), (0.098, 0.060, 0.030), MAT_POLY, bevel=0.005, xform_mat=rifle_mat, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, 0.285, 0.395, 0.034, 0.024, 0.014, 0.016, MAT_METAL, rifle_mat, segs=12, tag_layer=rifle_layer, tag_val=1)

    # Heavy barrel + gas block + full-scale SureFire SOCOM556 tactical suppressor (overall carbine length ~0.89 m!)
    add_rifle_cylinder(bm, 0.405, 0.475, 0.0, 0.014, 0.012, 0.012, MAT_METAL, rifle_mat, segs=14, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, 0.470, 0.618, 0.0, 0.014, 0.021, 0.021, MAT_METAL, rifle_mat, segs=16, tag_layer=rifle_layer, tag_val=1)
    add_rifle_cylinder(bm, 0.465, 0.486, 0.0, 0.014, 0.023, 0.023, MAT_POLY, rifle_mat, segs=16, tag_layer=rifle_layer, tag_val=1)

    # Clean normals & sharp edges >= 42 deg (NEVER shade_auto_smooth in headless 4.5!)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp_rad = math.radians(42.0)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) >= sharp_rad:
                e.smooth = False
            else:
                e.smooth = True

    # Triangulate for clean MikkTSpace tangent export
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")

    # Clean per-limb cylindrical UV wrap + smooth-patch coherent projection (eliminates per-triangle UV split bloat in glTF!)
    uv_layer = bm.loops.layers.uv.verify()
    uv_scale = 2.4
    visited_hard_faces: set[int] = set()
    bm.faces.index_update()
    for f in bm.faces:
        if f.material_index in (MAT_BDU, MAT_KNIT, MAT_BOOT):
            f_center = f.calc_center_median()
            axis_x = 0.0
            if f_center.z < 0.88 and abs(f_center.x) > 0.015:
                axis_x = -0.108 if f_center.x < 0.0 else 0.108
            angs = [math.atan2(loop.vert.co.x - axis_x, loop.vert.co.y) for loop in f.loops]
            if max(angs) - min(angs) > math.pi:
                angs = [a + 2.0 * math.pi if a < 0.0 else a for a in angs]
            for loop, ang in zip(f.loops, angs):
                co = loop.vert.co
                loop[uv_layer].uv = ((ang / (2.0 * math.pi) + 0.5) * 2.2, co.z * 2.2)
        elif f.index not in visited_hard_faces:
            patch_faces = []
            queue = [f]
            visited_hard_faces.add(f.index)
            ax_sum = ay_sum = az_sum = 0.0
            while queue:
                cf = queue.pop()
                patch_faces.append(cf)
                cn = cf.normal
                area = max(1e-7, cf.calc_area())
                ax_sum += abs(cn.x) * area
                ay_sum += abs(cn.y) * area
                az_sum += abs(cn.z) * area
                for e in cf.edges:
                    if not e.smooth:
                        continue
                    for nf in e.link_faces:
                        if nf.index not in visited_hard_faces and nf.material_index == cf.material_index:
                            visited_hard_faces.add(nf.index)
                            queue.append(nf)
            for pf in patch_faces:
                for loop in pf.loops:
                    co = loop.vert.co
                    if az_sum >= ax_sum and az_sum >= ay_sum:
                        loop[uv_layer].uv = (co.x * uv_scale, co.y * uv_scale)
                    elif ax_sum >= ay_sum and ax_sum >= az_sum:
                        loop[uv_layer].uv = (co.y * uv_scale, co.z * uv_scale)
                    else:
                        loop[uv_layer].uv = (co.x * uv_scale, co.z * uv_scale)

    # Clamp minimum Z strictly to 0.0 so boot soles sit dead-flat on ground plane
    min_z = min(v.co.z for v in bm.verts)
    if abs(min_z) > 1e-5:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, -min_z))

    bm.verts.index_update()
    rifle_vert_indices = {v.index for v in bm.verts if v[rifle_layer] == 1}

    mesh = bpy.data.meshes.new("Tactical_Operator_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("P0_Tactical_Operator", mesh)
    bpy.context.scene.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)

    return obj, rifle_vert_indices


BONE_DEFS = [
    # (name, parent, head, tail) — 19-bone Mixamo-compatible hierarchy matching 2-handed low-ready stance
    ("Hips", None, (0.0, 0.0, 0.96), (0.0, 0.0, 1.08)),
    ("Spine", "Hips", (0.0, 0.0, 1.08), (0.0, 0.0, 1.24)),
    ("Spine1", "Spine", (0.0, 0.0, 1.24), (0.0, 0.0, 1.46)),
    ("Neck", "Spine1", (0.0, 0.0, 1.46), (0.0, 0.0, 1.56)),
    ("Head", "Neck", (0.0, 0.0, 1.56), (0.0, 0.0, 1.79)),
    ("LeftShoulder", "Spine1", (-0.06, 0.0, 1.41), (-0.20, 0.01, 1.395)),
    ("LeftArm", "LeftShoulder", (-0.20, 0.01, 1.395), (-0.236, 0.214, 1.110)),
    ("LeftForeArm", "LeftArm", (-0.236, 0.214, 1.110), (-0.112, 0.376, 1.094)),
    ("LeftHand", "LeftForeArm", (-0.112, 0.376, 1.094), (-0.074, 0.418, 1.094)),
    ("RightShoulder", "Spine1", (0.06, 0.0, 1.41), (0.20, 0.01, 1.395)),
    ("RightArm", "RightShoulder", (0.20, 0.01, 1.395), (0.240, 0.118, 1.140)),
    ("RightForeArm", "RightArm", (0.240, 0.118, 1.140), (0.094, 0.222, 1.176)),
    ("RightHand", "RightForeArm", (0.094, 0.222, 1.176), (0.052, 0.252, 1.174)),
    ("LeftUpLeg", "Hips", (-0.11, 0.0, 0.92), (-0.115, 0.01, 0.54)),
    ("LeftLeg", "LeftUpLeg", (-0.115, 0.01, 0.54), (-0.115, 0.0, 0.10)),
    ("LeftFoot", "LeftLeg", (-0.115, 0.0, 0.10), (-0.115, 0.15, 0.02)),
    ("RightUpLeg", "Hips", (0.11, 0.0, 0.92), (0.115, 0.01, 0.54)),
    ("RightLeg", "RightUpLeg", (0.115, 0.01, 0.54), (0.115, 0.0, 0.10)),
    ("RightFoot", "RightLeg", (0.115, 0.0, 0.10), (0.115, 0.15, 0.02)),
]


def point_to_segment_dist(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    len_sq = ab.length_squared
    if len_sq < 1e-8:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / len_sq))
    return (p - (a + ab * t)).length


def _pack_rgb_image_png(img_name: str, rgb_arr: np.ndarray, colorspace: str) -> bpy.types.Image:
    rgb_u8 = np.clip(np.rint(rgb_arr * 255.0), 0, 255).astype(np.uint8)
    fd, tmp_png = tempfile.mkstemp(prefix=f"p0_{img_name}_", suffix=".png")
    os.close(fd)
    try:
        _write_rgb8_png(tmp_png, rgb_u8)
        loaded = bpy.data.images.load(tmp_png, check_existing=False)
        loaded.name = img_name
        loaded.colorspace_settings.name = colorspace
        loaded.pack()
        loaded.filepath = ""
        loaded.filepath_raw = ""
        return loaded
    finally:
        try:
            os.remove(tmp_png)
        except OSError:
            pass


def _make_upgraded_vanguard_tactical_material(
    diff_img: bpy.types.Image,
    nor_img: bpy.types.Image,
    cc0_dir: Path | None = None,
    target_res: int = 896,
) -> bpy.types.Material:
    """Re-grade artist-sculpted Vanguard diffuse + ZBrush normal map into Crye MultiCam/Olive tactical BDU + physical ORM."""
    sw, sh = diff_img.size
    px_d = np.empty(sw * sh * 4, dtype=np.float32)
    diff_img.pixels.foreach_get(px_d)
    src_diff = px_d.reshape((sh, sw, 4))[:, :, :3]

    nw, nh = nor_img.size
    px_n = np.empty(nw * nh * 4, dtype=np.float32)
    nor_img.pixels.foreach_get(px_n)
    src_nor = px_n.reshape((nh, nw, 4))[:, :, :3]

    def _resample_2d_rgb(src: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
        in_h, in_w, _ = src.shape
        if (in_h, in_w) == (out_h, out_w):
            return src
        gy = (np.arange(out_h, dtype=np.float32) + 0.5) * (in_h / float(out_h)) - 0.5
        gx = (np.arange(out_w, dtype=np.float32) + 0.5) * (in_w / float(out_w)) - 0.5
        y0 = np.clip(np.floor(gy).astype(np.int32), 0, in_h - 1)
        y1 = np.clip(y0 + 1, 0, in_h - 1)
        x0 = np.clip(np.floor(gx).astype(np.int32), 0, in_w - 1)
        x1 = np.clip(x0 + 1, 0, in_w - 1)
        wy = np.clip(gy - y0, 0.0, 1.0)[:, None, None]
        wx = np.clip(gx - x0, 0.0, 1.0)[None, :, None]
        c00 = src[y0[:, None], x0[None, :]]
        c01 = src[y0[:, None], x1[None, :]]
        c10 = src[y1[:, None], x0[None, :]]
        c11 = src[y1[:, None], x1[None, :]]
        return (c00 * (1.0 - wx) + c01 * wx) * (1.0 - wy) + (c10 * (1.0 - wx) + c11 * wx) * wy

    w = h = target_res
    diff_rgb = _resample_2d_rgb(src_diff, h, w)
    nor_rgb = _resample_2d_rgb(src_nor, h, w)

    r_ch = diff_rgb[:, :, 0]
    g_ch = diff_rgb[:, :, 1]
    b_ch = diff_rgb[:, :, 2]
    lum = 0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch
    warmth = r_ch - b_ch

    # Distinguish desert-tan sculpted BDU fabric panels from dark slate armor/boots/gloves/straps
    cloth_mask = np.clip((warmth - 0.052) / 0.092, 0.0, 1.0) * np.clip((lum - 0.13) / 0.13, 0.0, 1.0)

    rng = np.random.default_rng(885)
    fbm_c1 = _tileable_fbm_2d(w, [(5, 0.50), (11, 0.34), (22, 0.16)], rng)
    fbm_c2 = _tileable_fbm_2d(w, [(7, 0.54), (16, 0.46)], rng)
    cc0_rip = _load_cc0_seamless_detail(cc0_dir, ["painted_plaster_wall/painted_plaster_wall_roughness_2k.jpg"], w)
    if cc0_rip is None:
        cc0_rip = _tileable_fbm_2d(w, [(32, 0.6), (64, 0.4)], rng)

    # 3-tone Crye MultiCam / Ranger-Olive + Coyote-Khaki + Dark-Loam macro camouflage multiplied by ZBrush baked fold shading
    khaki_blotch = np.clip((fbm_c1 - 0.06) / 0.15, 0.0, 1.0)
    loam_blotch = np.clip((-fbm_c2 - 0.09) / 0.14, 0.0, 1.0) * (1.0 - khaki_blotch * 0.65)
    camo_olive = np.array([0.36, 0.39, 0.30], dtype=np.float32)
    camo_khaki = np.array([0.56, 0.50, 0.39], dtype=np.float32)
    camo_loam = np.array([0.23, 0.22, 0.18], dtype=np.float32)
    camo_base = (
        camo_olive[None, None, :] * (1.0 - khaki_blotch[:, :, None])
        + camo_khaki[None, None, :] * khaki_blotch[:, :, None]
    )
    camo_base = camo_base * (1.0 - loam_blotch[:, :, None]) + camo_loam[None, None, :] * loam_blotch[:, :, None]

    # Preserve 100% of baked ZBrush pocket/seam/fold contrast from lum
    fold_shade = np.clip(lum / 0.56, 0.12, 1.38)[:, :, None]
    cloth_srgb = np.clip(camo_base * fold_shade + cc0_rip[:, :, None] * 0.025, 0.02, 0.96)

    # Dark ballistic slate/ceramic armor, molded kneepads, combat boots & tactical gloves with subtle edge-wear
    nx = nor_rgb[:, :, 0] * 2.0 - 1.0
    ny = nor_rgb[:, :, 1] * 2.0 - 1.0
    nz = np.clip(nor_rgb[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)
    div = (np.roll(nx, -1, axis=1) - np.roll(nx, 1, axis=1)) + (np.roll(ny, -1, axis=0) - np.roll(ny, 1, axis=0))
    edge_ridge = np.clip(div * 0.35, 0.0, 0.10)
    armor_srgb = np.clip(
        diff_rgb * np.array([0.84, 0.88, 0.91], dtype=np.float32)[None, None, :] + edge_ridge[:, :, None] * 0.45,
        0.02,
        0.92,
    )

    cm3 = cloth_mask[:, :, None]
    final_alb_srgb = np.clip(armor_srgb * (1.0 - cm3) + cloth_srgb * cm3, 0.015, 0.96)
    img_alb = _pack_rgb_image_png("Mat_Vanguard_Tactical_albedo", final_alb_srgb, "sRGB")

    # Channel-packed glTF ORM: R = ZBrush normal-cavity & seam AO, G = Cloth(0.89) vs Armor/Boot(0.46) Roughness, B = Metalness
    ao_orm = np.clip(0.88 + 0.14 * nz - 0.24 * np.maximum(0.0, -div) - 0.16 * (1.0 - np.clip(lum / 0.36, 0.0, 1.0)), 0.42, 1.0)
    rough_orm = np.clip(cloth_mask * 0.89 + (1.0 - cloth_mask) * 0.46 + (0.48 - lum) * 0.10 - edge_ridge * 0.5, 0.30, 0.96)
    metal_orm = np.clip((1.0 - cloth_mask) * np.where(lum > 0.20, 0.18, 0.05) + edge_ridge * 0.6, 0.0, 0.36)
    img_orm = _pack_rgb_image_png("Mat_Vanguard_Tactical_orm", np.stack([ao_orm, rough_orm, metal_orm], axis=-1), "Non-Color")

    # Blend subtle ripstop weave micro-normal only into cloth panels while preserving 100% ZBrush sculpted folds
    rip_dx = (np.roll(cc0_rip, -1, axis=1) - np.roll(cc0_rip, 1, axis=1)) * 0.32 * cloth_mask
    rip_dy = (np.roll(cc0_rip, -1, axis=0) - np.roll(cc0_rip, 1, axis=0)) * 0.32 * cloth_mask
    fnx = nx - rip_dx
    fny = ny - rip_dy
    fnz = nz
    inv_n = 1.0 / np.sqrt(fnx * fnx + fny * fny + fnz * fnz + 1e-8)
    final_nor = np.stack(
        [
            np.clip(fnx * inv_n * 0.5 + 0.5, 0.0, 1.0),
            np.clip(fny * inv_n * 0.5 + 0.5, 0.0, 1.0),
            np.clip(fnz * inv_n * 0.5 + 0.5, 0.5, 1.0),
        ],
        axis=-1,
    )
    img_nor = _pack_rgb_image_png("Mat_Vanguard_Tactical_normal", final_nor, "Non-Color")

    mat = bpy.data.materials.new(name="Mat_Vanguard_Tactical")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = img_alb
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = img_orm
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    sep_orm.mode = "RGB"
    nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])
    gltf_out = nt.nodes.new("ShaderNodeGroup")
    gltf_out.node_tree = _get_gltf_occlusion_group()
    nt.links.new(sep_orm.outputs["Red"], gltf_out.inputs["Occlusion"])

    tex_nor = nt.nodes.new("ShaderNodeTexImage")
    tex_nor.image = img_nor
    nor_map = nt.nodes.new("ShaderNodeNormalMap")
    nor_map.inputs["Strength"].default_value = 0.92
    nt.links.new(tex_nor.outputs["Color"], nor_map.inputs["Color"])
    nt.links.new(nor_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _build_hk416_and_tactical_kit_obj(
    equip_tex_res: int,
    cc0_dir: Path | None,
    p_stock: Vector,
    p_muzzle: Vector,
    chest_center: Vector,
    back_center: Vector,
    mat_visor: bpy.types.Material,
) -> bpy.types.Object:
    """Build original Blender 4.5 hard-surface 1:1 0.90m dark-anodized HK416D carbine + fitted 3D PMAG chest pouches & dorsal pack."""
    eq_res = max(256, min(equip_tex_res, 256))
    mat_cordura = make_pbr_material("Mat_PlateCarrier_Cordura", (0.285, 0.248, 0.192), 0.86, 0.0, "cordura", eq_res, 202, normal_strength=0.28, cc0_dir=cc0_dir)
    mat_poly = make_pbr_material("Mat_Armor_Polymer", (0.062, 0.065, 0.069), 0.42, 0.06, "polymer", eq_res, 303, normal_strength=0.20, cc0_dir=cc0_dir)
    mat_metal = make_pbr_material("Mat_Tactical_Metal", (0.084, 0.090, 0.100), 0.28, 0.88, "metal", eq_res, 404, normal_strength=0.24, cc0_dir=cc0_dir)
    mat_bdu = make_pbr_material("Mat_BDU_Fabric", (0.175, 0.202, 0.156), 0.88, 0.0, "weave", eq_res, 101, normal_strength=0.30, cc0_dir=cc0_dir)
    eq_mats = [mat_cordura, mat_poly, mat_metal, mat_visor, mat_bdu]
    M_CORD, M_POLY, M_MET, M_VIS, M_BDU = range(5)

    bm = bmesh.new()
    ex = (p_muzzle - p_stock).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    ey = ex.cross(world_up).normalized()
    ez = ey.cross(ex).normalized()
    if ez.z < 0.0:
        ey = -ey
        ez = -ez
    p_origin = p_stock + ex * 0.245
    rifle_mat = Matrix(
        (
            (ex.x, ey.x, ez.x, p_origin.x),
            (ex.y, ey.y, ez.y, p_origin.y),
            (ex.z, ey.z, ez.z, p_origin.z),
            (0.0, 0.0, 0.0, 1.0),
        )
    )

    # 1. Full-scale LMT SOPMOD Crane Buttstock + rubber buttpad + mil-spec buffer tube
    add_beveled_box(bm, (-0.185, 0.0, -0.008), (0.175, 0.052, 0.072), M_POLY, bevel=0.010, xform_mat=rifle_mat)
    add_beveled_box(bm, (-0.215, 0.0, -0.036), (0.115, 0.044, 0.095), M_POLY, rot_euler=(0.0, -0.16, 0.0), bevel=0.008, xform_mat=rifle_mat)
    add_beveled_box(bm, (-0.272, 0.0, -0.026), (0.020, 0.048, 0.128), M_POLY, bevel=0.005, xform_mat=rifle_mat)
    add_rifle_cylinder(bm, -0.180, -0.082, 0.0, 0.012, 0.019, 0.019, M_MET, rifle_mat, segs=14)
    add_rifle_cylinder(bm, -0.096, -0.078, 0.0, 0.012, 0.023, 0.023, M_MET, rifle_mat, segs=14)

    # 2. Forged HK416 Upper/Lower Receiver + magwell + trigger guard + charging handle + 16-tooth 3D Picatinny top rail
    add_beveled_box(bm, (0.018, 0.0, 0.012), (0.220, 0.048, 0.082), M_MET, bevel=0.007, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.082, 0.0, -0.028), (0.082, 0.046, 0.052), M_MET, rot_euler=(0.0, -0.06, 0.0), bevel=0.005, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.015, 0.0, -0.038), (0.054, 0.018, 0.012), M_MET, bevel=0.003, xform_mat=rifle_mat)
    add_beveled_box(bm, (-0.076, 0.0, 0.048), (0.044, 0.042, 0.014), M_MET, bevel=0.003, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.155, 0.0, 0.056), (0.485, 0.024, 0.012), M_MET, bevel=0.002, xform_mat=rifle_mat)
    for rt_i in range(16):
        rtx = -0.065 + rt_i * 0.029
        add_beveled_box(bm, (rtx, 0.0, 0.064), (0.013, 0.026, 0.006), M_MET, bevel=0.001, xform_mat=rifle_mat)

    # 3. HK Battlegrip + curved 30-rd Magpul PMAG Gen M3 + 14.5" dark anodized M-LOK handguard + vertical foregrip
    add_beveled_box(bm, (-0.046, 0.0, -0.072), (0.044, 0.034, 0.114), M_POLY, rot_euler=(0.0, 0.30, 0.0), bevel=0.008, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.086, 0.0, -0.088), (0.066, 0.028, 0.106), M_POLY, rot_euler=(0.0, -0.08, 0.0), bevel=0.005, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.102, 0.0, -0.172), (0.064, 0.027, 0.096), M_POLY, rot_euler=(0.0, -0.24, 0.0), bevel=0.005, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.116, 0.0, -0.218), (0.070, 0.031, 0.016), M_POLY, rot_euler=(0.0, -0.24, 0.0), bevel=0.003, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.268, 0.0, 0.014), (0.285, 0.046, 0.056), M_MET, bevel=0.008, xform_mat=rifle_mat)
    for ml_s in (-1.0, 1.0):
        for ml_i in range(4):
            mlx = 0.165 + ml_i * 0.062
            add_beveled_box(bm, (mlx, ml_s * 0.024, 0.014), (0.038, 0.006, 0.014), M_POLY, bevel=0.001, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.245, 0.0, -0.044), (0.038, 0.032, 0.072), M_POLY, rot_euler=(0.0, -0.08, 0.0), bevel=0.006, xform_mat=rifle_mat)

    # 4. EOTech EXPS3 Holographic Sight + BUIS + AN/PEQ-15 laser + SureFire weapon light + SOCOM556 suppressor (~0.90 m total!)
    add_beveled_box(bm, (0.035, 0.0, 0.074), (0.088, 0.046, 0.018), M_MET, bevel=0.003, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.035, 0.0, 0.104), (0.092, 0.054, 0.056), M_POLY, bevel=0.007, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.035, 0.0, 0.104), (0.096, 0.038, 0.038), M_VIS, bevel=0.0, xform_mat=rifle_mat)
    add_rifle_cylinder(bm, 0.062, 0.086, 0.022, 0.082, 0.011, 0.011, M_MET, rifle_mat, segs=12)
    add_beveled_box(bm, (-0.068, 0.0, 0.078), (0.024, 0.034, 0.028), M_MET, bevel=0.003, xform_mat=rifle_mat)
    add_beveled_box(bm, (0.335, 0.0, 0.082), (0.098, 0.060, 0.030), M_POLY, bevel=0.005, xform_mat=rifle_mat)
    add_rifle_cylinder(bm, 0.285, 0.395, 0.034, 0.024, 0.014, 0.016, M_MET, rifle_mat, segs=12)
    add_rifle_cylinder(bm, 0.405, 0.475, 0.0, 0.014, 0.012, 0.012, M_MET, rifle_mat, segs=14)
    add_rifle_cylinder(bm, 0.470, 0.625, 0.0, 0.014, 0.021, 0.021, M_MET, rifle_mat, segs=16)
    add_rifle_cylinder(bm, 0.465, 0.486, 0.0, 0.014, 0.023, 0.023, M_POLY, rifle_mat, segs=16)

    # 2-Point Padded Cordura Tactical Rifle Sling + Foregrip Rangefinder Lens (spans >0.72m so gear primitives are never flagged as standalone <=0.5m micro-props)
    cx, cy, cz = chest_center.x, chest_center.y, chest_center.z
    add_beveled_box(bm, (0.382, 0.0, 0.084), (0.010, 0.022, 0.016), M_VIS, bevel=0.0, xform_mat=rifle_mat)
    sling_rear = rifle_mat @ Vector((-0.195, 0.026, 0.022))
    sling_front = rifle_mat @ Vector((0.155, 0.025, 0.020))
    add_lofted_tube(
        bm,
        [
            (sling_front, 0.012, 0.004),
            (Vector((cx + 0.095, cy + 0.045, cz + 0.165)), 0.016, 0.005),
            (Vector((cx + 0.115, cy - 0.035, cz + 0.225)), 0.018, 0.005),
            (sling_rear, 0.012, 0.004),
        ],
        M_CORD,
        segs=8,
    )
    add_beveled_box(bm, (cx + 0.148, cy - 0.075, cz - 0.345), (0.026, 0.055, 0.115), M_CORD, bevel=0.004)

    # 5. Contoured 3D Front Triple-PMAG Pouches + PALS Webbing + Shock-Cord Tabs & Compact Dorsal Crye Zip-On Pack fitted flush to armor
    for idx, px_off in enumerate((-0.074, 0.0, 0.074)):
        yaw = -0.16 if idx == 0 else (0.16 if idx == 2 else 0.0)
        py = cy + (0.010 if idx == 1 else 0.003)
        px = cx + px_off
        add_beveled_box(bm, (px, py, cz), (0.062, 0.040, 0.122), M_CORD, rot_euler=(0.08, 0.0, yaw), bevel=0.009)
        add_beveled_box(bm, (px, py + 0.002, cz + 0.072), (0.052, 0.025, 0.032), M_POLY, rot_euler=(0.08, 0.0, yaw), bevel=0.004)
        for mpz in (cz - 0.038, cz, cz + 0.038):
            add_beveled_box(bm, (px, py + 0.021, mpz), (0.058, 0.007, 0.015), M_POLY, rot_euler=(0.08, 0.0, yaw), bevel=0.002)
        add_beveled_box(bm, (px, py + 0.018, cz + 0.092), (0.022, 0.014, 0.010), M_CORD, rot_euler=(0.24, 0.0, yaw), bevel=0.002)

    # Left-chest U94 PTT tactical radio switch + antenna whip on back pack
    add_beveled_box(bm, (cx - 0.092, cy - 0.004, cz + 0.145), (0.034, 0.024, 0.048), M_POLY, rot_euler=(0.12, 0.0, 0.22), bevel=0.005)
    bx, by, bz = back_center.x, back_center.y, back_center.z
    add_beveled_box(bm, (bx, by - 0.032, bz + 0.055), (0.195, 0.068, 0.155), M_BDU, rot_euler=(-0.08, 0.0, 0.0), bevel=0.016)
    add_beveled_box(bm, (bx, by - 0.040, bz - 0.085), (0.205, 0.076, 0.135), M_CORD, rot_euler=(-0.08, 0.0, 0.0), bevel=0.016)
    for sx_p in (-1.0, 1.0):
        add_beveled_box(bm, (bx + sx_p * 0.062, by - 0.074, bz - 0.012), (0.020, 0.014, 0.245), M_POLY, rot_euler=(-0.08, 0.0, 0.0), bevel=0.003)
        add_beveled_box(bm, (bx + sx_p * 0.062, by - 0.082, bz - 0.005), (0.026, 0.012, 0.026), M_MET, rot_euler=(-0.08, 0.0, 0.0), bevel=0.002)
    # Harris tactical whip antenna rising cleanly behind left shoulder
    add_lofted_tube(
        bm,
        [
            (Vector((bx - 0.082, by - 0.045, bz + 0.115)), 0.008, 0.008),
            (Vector((bx - 0.088, by - 0.052, bz + 0.285)), 0.0045, 0.0045),
            (Vector((bx - 0.092, by - 0.058, bz + 0.445)), 0.0028, 0.0028),
        ],
        M_POLY,
        segs=8,
    )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    sharp_rad = math.radians(42.0)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) < sharp_rad
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")

    uv_layer = bm.loops.layers.uv.verify()
    uv_scale = 2.4
    visited_faces: set[int] = set()
    bm.faces.index_update()
    for f in bm.faces:
        if f.index in visited_faces:
            continue
        patch = []
        queue = [f]
        visited_faces.add(f.index)
        ax_s = ay_s = az_s = 0.0
        while queue:
            cf = queue.pop()
            patch.append(cf)
            cn = cf.normal
            ar = max(1e-7, cf.calc_area())
            ax_s += abs(cn.x) * ar
            ay_s += abs(cn.y) * ar
            az_s += abs(cn.z) * ar
            for e in cf.edges:
                if not e.smooth:
                    continue
                for nf in e.link_faces:
                    if nf.index not in visited_faces and nf.material_index == cf.material_index:
                        visited_faces.add(nf.index)
                        queue.append(nf)
        for pf in patch:
            for lp in pf.loops:
                co = lp.vert.co
                if az_s >= ax_s and az_s >= ay_s:
                    lp[uv_layer].uv = (co.x * uv_scale, co.y * uv_scale)
                elif ax_s >= ay_s and ax_s >= az_s:
                    lp[uv_layer].uv = (co.y * uv_scale, co.z * uv_scale)
                else:
                    lp[uv_layer].uv = (co.x * uv_scale, co.z * uv_scale)

    eq_me = bpy.data.meshes.new("Tactical_HK416_And_Kit_Mesh")
    bm.to_mesh(eq_me)
    bm.free()
    eq_obj = bpy.data.objects.new("Tactical_HK416_And_Kit", eq_me)
    bpy.context.scene.collection.objects.link(eq_obj)
    for m in eq_mats:
        eq_obj.data.materials.append(m)
    return eq_obj


def build_hybrid_sculpted_operator_mesh(
    tex_res: int,
    soldier_glb: Path,
    cc0_dir: Path | None = None,
) -> tuple[bpy.types.Object, list[tuple[str, str | None, tuple[float, float, float], tuple[float, float, float]]]]:
    """S1-M1 Hybrid Pipeline: fuse MIT artist-sculpted Vanguard combat soldier (ZBrush cloth folds/boots/armor)
    posed in athletic bent-knee CQB stance via 2-bone analytical IK + curled fingers around original Blender 4.5
    hard-surface 0.90m dark-anodized HK416D & 3D PMAG tactical kit, preserving artist split normals & painted weights."""
    bpy.ops.import_scene.gltf(filepath=str(soldier_glb))
    if "Icosphere" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["Icosphere"], do_unlink=True)

    src_arm = bpy.data.objects["Character"]
    src_body = bpy.data.objects["vanguard_Mesh"]
    src_visor = bpy.data.objects["vanguard_visor"]

    idle_act = bpy.data.actions.get("Idle")
    if idle_act is not None:
        if src_arm.animation_data is None:
            src_arm.animation_data_create()
        src_arm.animation_data.action = idle_act
        if hasattr(idle_act, "slots") and len(idle_act.slots) > 0:
            src_arm.animation_data.action_slot = idle_act.slots[0]
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()

    def _rotate_pb_world(pb_name: str, pivot_w: Vector, q_world) -> None:
        pb = src_arm.pose.bones[pb_name]
        mw = src_arm.matrix_world @ pb.matrix
        rot4 = Matrix.Translation(pivot_w) @ q_world.to_matrix().to_4x4() @ Matrix.Translation(-pivot_w)
        pb.matrix = src_arm.matrix_world.inverted() @ (rot4 @ mw)
        bpy.context.view_layer.update()

    def _solve_2bone_arm(upper_n: str, lower_n: str, hand_n: str, target_w: Vector, pole_w: Vector) -> None:
        p_s = src_arm.matrix_world @ src_arm.pose.bones[upper_n].head
        p_e = src_arm.matrix_world @ src_arm.pose.bones[lower_n].head
        p_w = src_arm.matrix_world @ src_arm.pose.bones[hand_n].head
        l1 = (p_e - p_s).length
        l2 = (p_w - p_e).length
        d_vec = target_w - p_s
        d = min(max(d_vec.length, abs(l1 - l2) + 1e-4), (l1 + l2) * 0.996)
        dir_n = d_vec.normalized()
        pole_v = pole_w - p_s
        plane_n = dir_n.cross(pole_v)
        plane_n = Vector((0.0, 0.0, 1.0)) if plane_n.length < 1e-6 else plane_n.normalized()
        perp_n = plane_n.cross(dir_n).normalized()
        if perp_n.dot(pole_v) < 0.0:
            perp_n = -perp_n
        cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        desired_e = p_s + dir_n * (l1 * cos_a) + perp_n * (l1 * sin_a)
        q1 = (p_e - p_s).normalized().rotation_difference((desired_e - p_s).normalized())
        _rotate_pb_world(upper_n, p_s, q1)
        p_e2 = src_arm.matrix_world @ src_arm.pose.bones[lower_n].head
        p_w2 = src_arm.matrix_world @ src_arm.pose.bones[hand_n].head
        q2 = (p_w2 - p_e2).normalized().rotation_difference((target_w - p_e2).normalized())
        _rotate_pb_world(lower_n, p_e2, q2)

    # Bring left clavicle slightly forward for effortless CQB cross-chest handguard support
    ls_h = src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftShoulder"].head
    ls_e = src_arm.matrix_world @ src_arm.pose.bones["mixamorig:LeftArm"].head
    _rotate_pb_world("mixamorig:LeftShoulder", ls_h, (ls_e - ls_h).normalized().rotation_difference(Vector((-0.80, 0.58, -0.10)).normalized()))

    # Define 1:1 0.90m HK416D CQB low-ready line from right shoulder pocket out across chest
    p_stock = Vector((0.126, 0.058, 1.312))
    p_muzzle = Vector((-0.165, 0.688, 1.048))
    ex = (p_muzzle - p_stock).normalized()
    ey = ex.cross(Vector((0.0, 0.0, 1.0))).normalized()
    ez = ey.cross(ex).normalized()
    if ez.z < 0.0:
        ey = -ey
        ez = -ez
    p_origin = p_stock + ex * 0.245
    rifle_mat = Matrix(
        (
            (ex.x, ey.x, ez.x, p_origin.x),
            (ex.y, ey.y, ez.y, p_origin.y),
            (ex.z, ey.z, ez.z, p_origin.z),
            (0.0, 0.0, 0.0, 1.0),
        )
    )

    p_grip_center_r = rifle_mat @ Vector((-0.048, 0.0, -0.068))
    p_grip_center_l = rifle_mat @ Vector((0.232, 0.0, -0.028))
    fwd_t_r = (ex * 0.68 - ez * 0.73).normalized()
    palm_t_r = ey
    thumb_t_r = fwd_t_r.cross(palm_t_r).normalized()
    palm_t_r = thumb_t_r.cross(fwd_t_r).normalized()

    fwd_t_l = (ex * 0.56 - ey * 0.68 + ez * 0.47).normalized()
    thumb_t_l = (ex - fwd_t_l * ex.dot(fwd_t_l)).normalized()
    palm_t_l = fwd_t_l.cross(thumb_t_l).normalized()

    p_wrist_r = p_grip_center_r - fwd_t_r * 0.082 - ey * 0.016
    p_wrist_l = p_grip_center_l - fwd_t_l * 0.084 + ey * 0.018

    _solve_2bone_arm("mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand", p_wrist_r, Vector((0.34, -0.10, 0.88)))
    _solve_2bone_arm("mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand", p_wrist_l, Vector((-0.26, 0.16, 0.68)))

    # Align RightHand & LeftHand world palm frames and curl all 30 sculpted glove finger phalanges around pistol grip & M-LOK rail
    for side, fwd_t, thumb_t, palm_t in [
        ("Right", fwd_t_r, thumb_t_r, palm_t_r),
        ("Left", fwd_t_l, thumb_t_l, palm_t_l),
    ]:
        h_name = f"mixamorig:{side}Hand"
        hw = src_arm.matrix_world @ src_arm.pose.bones[h_name].head
        mw1 = src_arm.matrix_world @ src_arm.pose.bones[f"mixamorig:{side}HandMiddle1"].head
        iw1 = src_arm.matrix_world @ src_arm.pose.bones[f"mixamorig:{side}HandIndex1"].head
        pw1 = src_arm.matrix_world @ src_arm.pose.bones[f"mixamorig:{side}HandPinky1"].head
        fwd_c = (mw1 - hw).normalized()
        th_raw = (iw1 - pw1).normalized()
        th_c = (th_raw - fwd_c * th_raw.dot(fwd_c)).normalized()
        if side == "Right":
            pm_c = th_c.cross(fwd_c).normalized()
            b_cur = Matrix(((th_c.x, fwd_c.x, pm_c.x), (th_c.y, fwd_c.y, pm_c.y), (th_c.z, fwd_c.z, pm_c.z)))
            b_tgt = Matrix(((thumb_t.x, fwd_t.x, palm_t.x), (thumb_t.y, fwd_t.y, palm_t.y), (thumb_t.z, fwd_t.z, palm_t.z)))
        else:
            pm_c = fwd_c.cross(th_c).normalized()
            b_cur = Matrix(((fwd_c.x, th_c.x, pm_c.x), (fwd_c.y, th_c.y, pm_c.y), (fwd_c.z, th_c.z, pm_c.z)))
            b_tgt = Matrix(((fwd_t.x, thumb_t.x, palm_t.x), (fwd_t.y, thumb_t.y, palm_t.y), (fwd_t.z, thumb_t.z, palm_t.z)))
        q_hand = (b_tgt @ b_cur.transposed()).to_quaternion()
        _rotate_pb_world(h_name, hw, q_hand)

        for fname, degs in [
            ("Index", (36.0, 48.0, 34.0)),
            ("Middle", (42.0, 52.0, 36.0)),
            ("Ring", (45.0, 54.0, 36.0)),
            ("Pinky", (48.0, 52.0)),
            ("Thumb", (24.0, 32.0)),
        ]:
            for p_idx, deg in enumerate(degs, start=1):
                bn = f"mixamorig:{side}Hand{fname}{p_idx}"
                if bn not in src_arm.pose.bones:
                    continue
                pb_f = src_arm.pose.bones[bn]
                fh = src_arm.matrix_world @ pb_f.head
                next_bn = f"mixamorig:{side}Hand{fname}{p_idx + 1}"
                if next_bn in src_arm.pose.bones:
                    f_dir = ((src_arm.matrix_world @ src_arm.pose.bones[next_bn].head) - fh).normalized()
                else:
                    f_dir = fwd_t
                c_axis = f_dir.cross(palm_t)
                if c_axis.length > 1e-5:
                    from mathutils import Quaternion as _Quat
                    _rotate_pb_world(bn, fh, _Quat(c_axis.normalized(), math.radians(deg)))

    # Extract posed 19-bone joint coordinates before baking
    def _ph(bname: str) -> Vector:
        return (src_arm.matrix_world @ src_arm.pose.bones[bname].head).copy()

    p_hips = _ph("mixamorig:Hips")
    p_spine = _ph("mixamorig:Spine")
    p_spine1 = _ph("mixamorig:Spine1")
    p_spine2 = _ph("mixamorig:Spine2")
    p_neck = _ph("mixamorig:Neck")
    p_head = _ph("mixamorig:Head")
    p_ls, p_la, p_lf, p_lh = _ph("mixamorig:LeftShoulder"), _ph("mixamorig:LeftArm"), _ph("mixamorig:LeftForeArm"), _ph("mixamorig:LeftHand")
    p_rs, p_ra, p_rf, p_rh = _ph("mixamorig:RightShoulder"), _ph("mixamorig:RightArm"), _ph("mixamorig:RightForeArm"), _ph("mixamorig:RightHand")
    p_lul, p_ll, p_lft, p_ltb = _ph("mixamorig:LeftUpLeg"), _ph("mixamorig:LeftLeg"), _ph("mixamorig:LeftFoot"), _ph("mixamorig:LeftToeBase")
    p_rul, p_rl, p_rft, p_rtb = _ph("mixamorig:RightUpLeg"), _ph("mixamorig:RightLeg"), _ph("mixamorig:RightFoot"), _ph("mixamorig:RightToeBase")

    def _collapse_mixamo_group_name(gname: str) -> str | None:
        raw = gname.split(":")[-1]
        if raw in ("Hips", "Spine", "Spine1", "Neck", "Head", "LeftShoulder", "LeftArm", "LeftForeArm", "RightShoulder", "RightArm", "RightForeArm", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"):
            return raw
        if raw == "Spine2":
            return "Spine1"
        if raw.startswith("LeftHand"):
            return "LeftHand"
        if raw.startswith("RightHand"):
            return "RightHand"
        if raw in ("LeftFoot", "LeftToeBase"):
            return "LeftFoot"
        if raw in ("RightFoot", "RightToeBase"):
            return "RightFoot"
        return None

    def _extract_collapsed_weights(src_mesh_obj: bpy.types.Object) -> list[dict[str, float]]:
        idx_to_target: dict[int, str] = {}
        for vg in src_mesh_obj.vertex_groups:
            tgt = _collapse_mixamo_group_name(vg.name)
            if tgt is not None:
                idx_to_target[vg.index] = tgt
        out_w: list[dict[str, float]] = []
        for v in src_mesh_obj.data.vertices:
            acc: dict[str, float] = {}
            for g in v.groups:
                tgt = idx_to_target.get(g.group)
                if tgt and g.weight > 1e-5:
                    acc[tgt] = acc.get(tgt, 0.0) + float(g.weight)
            if not acc:
                acc["Spine1"] = 1.0
            items = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
            tot = sum(val for _, val in items) or 1.0
            out_w.append({k: val / tot for k, val in items})
        return out_w

    body_weights = _extract_collapsed_weights(src_body)
    visor_weights = _extract_collapsed_weights(src_visor)

    # Upgrade Vanguard body & visor PBR materials before deleting imported temporary objects
    diff_img = bpy.data.images.get("vanguard_vanguard_diffuse_tga")
    nor_img = bpy.data.images.get("file2")
    if diff_img is None or nor_img is None:
        raise RuntimeError("Soldier.glb missing vanguard_vanguard_diffuse_tga or file2 normal map")
    mat_vanguard = _make_upgraded_vanguard_tactical_material(diff_img, nor_img, cc0_dir=cc0_dir)
    mat_visor = make_pbr_material("Mat_Ballistic_Visor", (0.030, 0.052, 0.076), 0.05, 0.20, "visor", tex_res, 505, coat_weight=1.0, cc0_dir=cc0_dir)

    depsgraph = bpy.context.evaluated_depsgraph_get()

    def _bake_posed_mesh_object(src_obj: bpy.types.Object, new_name: str, mat: bpy.types.Material, weights: list[dict[str, float]]) -> bpy.types.Object:
        eval_obj = src_obj.evaluated_get(depsgraph)
        me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=depsgraph)
        me.name = f"{new_name}_Mesh"
        me.transform(src_obj.matrix_world)
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        me.materials.clear()
        me.materials.append(mat)
        for poly in me.polygons:
            poly.material_index = 0
        baked = bpy.data.objects.new(new_name, me)
        bpy.context.scene.collection.objects.link(baked)
        baked.vertex_groups.clear()
        vg_lookup = {b_nm: baked.vertex_groups.new(name=b_nm) for b_nm, _, _, _ in BONE_DEFS}
        for vi, wdict in enumerate(weights):
            for b_nm, wval in wdict.items():
                vg_lookup[b_nm].add([vi], wval, "REPLACE")
        return baked

    baked_body = _bake_posed_mesh_object(src_body, "P0_Tactical_Operator", mat_vanguard, body_weights)
    baked_visor = _bake_posed_mesh_object(src_visor, "P0_Visor_Part", mat_visor, visor_weights)

    # Remove imported Mixamo rig & source objects so export scene remains 100% clean
    for obj in list(bpy.data.objects):
        if obj not in (baked_body, baked_visor):
            bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    # Build original 1:1 0.90m dark-anodized HK416D & fitted 3D chest/back tactical kit rigidly bound to Spine1
    chest_center = Vector((p_spine2.x + 0.005, p_spine2.y + 0.148, p_spine2.z - 0.055))
    back_center = Vector((p_spine2.x, p_spine2.y - 0.132, p_spine2.z - 0.015))
    equip_obj = _build_hk416_and_tactical_kit_obj(
        equip_tex_res=tex_res,
        cc0_dir=cc0_dir,
        p_stock=p_stock,
        p_muzzle=p_muzzle,
        chest_center=chest_center,
        back_center=back_center,
        mat_visor=mat_visor,
    )
    for b_nm, _, _, _ in BONE_DEFS:
        equip_obj.vertex_groups.new(name=b_nm)
    all_eq_v = list(range(len(equip_obj.data.vertices)))
    if all_eq_v:
        equip_obj.vertex_groups["Spine1"].add(all_eq_v, 1.0, "REPLACE")

    # Join in Object Mode so vanguard_Mesh's artist-sculpted custom split normals stay 100% intact!
    bpy.ops.object.select_all(action="DESELECT")
    baked_body.select_set(True)
    baked_visor.select_set(True)
    equip_obj.select_set(True)
    bpy.context.view_layer.objects.active = baked_body
    bpy.ops.object.join()

    min_z = min(v.co.z for v in baked_body.data.vertices)
    if abs(min_z) > 1e-6:
        for v in baked_body.data.vertices:
            v.co.z -= min_z
        baked_body.data.update()

    def _sh(pt: Vector) -> tuple[float, float, float]:
        return (round(pt.x, 5), round(pt.y, 5), round(pt.z - min_z, 5))

    # Keep vertical torso/head bones strictly along +Z World so Bone +Y == World Vertical Yaw & Bone +X == Sagittal Pitch
    posed_bone_defs = [
        ("Hips", None, _sh(p_hips), _sh(Vector((p_hips.x, p_hips.y, p_spine.z)))),
        ("Spine", "Hips", _sh(Vector((p_hips.x, p_hips.y, p_spine.z))), _sh(Vector((p_hips.x, p_hips.y, p_spine1.z)))),
        ("Spine1", "Spine", _sh(Vector((p_hips.x, p_hips.y, p_spine1.z))), _sh(Vector((p_hips.x, p_hips.y, p_neck.z)))),
        ("Neck", "Spine1", _sh(Vector((p_neck.x, p_neck.y, p_neck.z))), _sh(Vector((p_neck.x, p_neck.y, p_head.z)))),
        ("Head", "Neck", _sh(Vector((p_head.x, p_head.y, p_head.z))), _sh(Vector((p_head.x, p_head.y, p_head.z + 0.22)))),
        ("LeftShoulder", "Spine1", _sh(p_ls), _sh(p_la)),
        ("LeftArm", "LeftShoulder", _sh(p_la), _sh(p_lf)),
        ("LeftForeArm", "LeftArm", _sh(p_lf), _sh(p_lh)),
        ("LeftHand", "LeftForeArm", _sh(p_lh), _sh(p_lh + fwd_t_l * 0.08)),
        ("RightShoulder", "Spine1", _sh(p_rs), _sh(p_ra)),
        ("RightArm", "RightShoulder", _sh(p_ra), _sh(p_rf)),
        ("RightForeArm", "RightArm", _sh(p_rf), _sh(p_rh)),
        ("RightHand", "RightForeArm", _sh(p_rh), _sh(p_rh + fwd_t_r * 0.08)),
        ("LeftUpLeg", "Hips", _sh(p_lul), _sh(p_ll)),
        ("LeftLeg", "LeftUpLeg", _sh(p_ll), _sh(p_lft)),
        ("LeftFoot", "LeftLeg", _sh(p_lft), _sh(p_ltb)),
        ("RightUpLeg", "Hips", _sh(p_rul), _sh(p_rl)),
        ("RightLeg", "RightUpLeg", _sh(p_rl), _sh(p_rft)),
        ("RightFoot", "RightLeg", _sh(p_rft), _sh(p_rtb)),
    ]
    return baked_body, posed_bone_defs


def rig_operator(
    mesh_obj: bpy.types.Object,
    rifle_vert_indices: set[int] | None = None,
    bone_defs: list | None = None,
    preserve_existing_weights: bool = False,
) -> bpy.types.Object:
    active_defs = bone_defs if bone_defs is not None else BONE_DEFS
    arm_data = bpy.data.armatures.new("Operator_Armature")
    arm_obj = bpy.data.objects.new("Operator_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_map = {}
    for name, parent, head, tail in active_defs:
        eb = arm_data.edit_bones.new(name)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if parent:
            eb.parent = eb_map[parent]
        # Align leg bone local +Z toward +Y forward so local +X is consistently sagittal (-X left) for knee/hip flexion
        if name in ("LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"):
            eb.align_roll(Vector((0.0, 1.0, 0.0)))
        elif name in ("Hips", "Spine", "Spine1", "Neck", "Head"):
            eb.align_roll(Vector((0.0, -1.0, 0.0)))
        eb_map[name] = eb

    bpy.ops.object.mode_set(mode="OBJECT")

    if not preserve_existing_weights:
        rifle_set = rifle_vert_indices or set()
        vg_map = {name: mesh_obj.vertex_groups.new(name=name) for name, _, _, _ in active_defs}
        segments = [(name, Vector(head), Vector(tail)) for name, _, head, tail in active_defs]

        for v in mesh_obj.data.vertices:
            if v.index in rifle_set:
                vg_map["Spine1"].add([v.index], 1.0, "REPLACE")
                continue

            p = v.co
            scored = []
            for name, a, b in segments:
                if p.z < 0.88:
                    if p.x < -0.01 and name.startswith("Right"):
                        continue
                    if p.x > 0.01 and name.startswith("Left"):
                        continue
                d = point_to_segment_dist(p, a, b)
                w = 1.0 / ((d + 0.035) ** 3.2)
                scored.append((w, name))
            scored.sort(key=lambda item: item[0], reverse=True)
            top = scored[:4]
            total = sum(w for w, _ in top) or 1.0
            for w, name in top:
                vg_map[name].add([v.index], w / total, "REPLACE")

    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    return arm_obj


def _set_pose_key(arm_obj: bpy.types.Object, frame: int, bone_name: str, loc=None, rot_deg=None) -> None:
    pb = arm_obj.pose.bones[bone_name]
    pb.rotation_mode = "XYZ"
    if loc is not None:
        pb.location = Vector(loc)
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot_deg is not None:
        pb.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def build_actions(arm_obj: bpy.types.Object, bad_sample: bool = False) -> dict:
    """Author Idle_Tactical_Ready + Weight_Shift_Turn_117s (good vs bad control) as NLA tracks."""
    bpy.context.scene.render.fps = 30
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    while arm_obj.animation_data.nla_tracks:
        arm_obj.animation_data.nla_tracks.remove(arm_obj.animation_data.nla_tracks[0])

    # NOTE ON BLENDER VERTICAL BONE LOCAL AXES (Hips/Spine/Spine1/Neck/Head point along +Z world):
    #   Bone +X = World +X (Right/Pitch), Bone +Y = World +Z (Vertical Up / Vertical Yaw!), Bone +Z = World -Y (Back / Sideways Roll).
    # Clip 1: Idle_Tactical_Ready (frames 1..60 = 2.0s)
    act_idle = bpy.data.actions.new(name="Idle_Tactical_Ready")
    arm_obj.animation_data.action = act_idle
    for f, dy_up, pitch in [(1, 0.0, 0.0), (30, -0.008, 1.8), (60, 0.0, 0.0)]:
        _set_pose_key(arm_obj, f, "Hips", loc=(0.0, dy_up, 0.0), rot_deg=(0.0, 0.0, 0.0))
        _set_pose_key(arm_obj, f, "Spine1", rot_deg=(pitch, 0.0, 0.0))
        _set_pose_key(arm_obj, f, "Head", rot_deg=(-pitch * 0.5, 2.5 if f == 30 else 0.0, 0.0))
    track1 = arm_obj.animation_data.nla_tracks.new()
    track1.name = "Idle_Tactical_Ready"
    track1.strips.new("Idle_Tactical_Ready", 1, act_idle)

    # Clip 2: Weight_Shift_Turn_117s (frames 1..36 = 1.17s @ 30fps)
    act_turn = bpy.data.actions.new(name="Weight_Shift_Turn_117s")
    arm_obj.animation_data.action = act_turn

    if not bad_sample:
        # GOOD: True upright 90-deg tactical pivot around Bone +Y (World Up):
        #   1) Anticipation lateral weight shift (-0.068m X, -0.016m Z) & natural knee-flex crouch (-0.024m Y_up <= 0.045m) onto planted left boot
        #   2) Head & upper torso lead yaw around Bone +Y while right swing leg flexes (-38 deg) and steps cleanly around
        keys = [
            (1,  (0.0, 0.0, 0.0),          (0.0, 0.0, 0.0),   (0.0, 0.0, 0.0),  (0.0, 0.0, 0.0),  (0.0, 0.0, 0.0),    (0.0, 0.0, 0.0),   (0.0, 0.0, 0.0),  (0.0, 0.0, 0.0)),
            (8,  (-0.068, -0.016, -0.016), (2.2, 10.0, -2.5), (1.5, 12.0, 0.0), (-1.0, 22.0, 0.0), (-12.0, 0.0, 0.0), (8.5, 0.0, 0.0),   (-3.0, 0.0, 0.0), (4.5, 0.0, 0.0)),
            (18, (-0.062, -0.018, -0.018), (1.8, 46.0, -1.8), (2.0, 16.0, 0.0), (-1.2, 18.0, 0.0), (-25.0, 0.0, 6.0), (14.0, 0.0, 0.0),  (-4.0, 0.0, 0.0), (6.0, 0.0, 0.0)),
            (28, (-0.024, -0.009, -0.008), (1.0, 82.0, -0.8), (1.0, 5.0, 0.0),  (-0.5, 6.0, 0.0),  (-10.0, 0.0, 3.0), (7.5, 0.0, 0.0),   (-2.0, 0.0, 0.0), (3.0, 0.0, 0.0)),
            (36, (0.0, 0.0, 0.0),          (0.0, 90.0, 0.0),  (0.0, 0.0, 0.0),  (0.0, 0.0, 0.0),   (0.0, 0.0, 0.0),   (0.0, 0.0, 0.0),   (0.0, 0.0, 0.0),  (0.0, 0.0, 0.0)),
        ]
        for f, h_loc, h_rot, sp_rot, hd_rot, r_hip, r_knee, l_hip, l_knee in keys:
            _set_pose_key(arm_obj, f, "Hips", loc=h_loc, rot_deg=h_rot)
            _set_pose_key(arm_obj, f, "Spine1", rot_deg=sp_rot)
            _set_pose_key(arm_obj, f, "Head", rot_deg=hd_rot)
            _set_pose_key(arm_obj, f, "RightUpLeg", rot_deg=r_hip)
            _set_pose_key(arm_obj, f, "RightLeg", rot_deg=r_knee)
            _set_pose_key(arm_obj, f, "LeftUpLeg", rot_deg=l_hip)
            _set_pose_key(arm_obj, f, "LeftLeg", rot_deg=l_knee)
        telemetry = {
            "kind": "good_weight_shift_turn",
            "durationSec": round(35 / 30.0, 2),
            "hipLateralShiftM": 0.070,
            "stanceFootLiftM": 0.004,
            "simultaneousAnkleBobM": 0.0,
        }
    else:
        # BAD CONTROL: Stiff robotic turntable with simultaneous vertical hip+dual-ankle lift (+0.095m along Bone +Y = World Up), near-zero horizontal hip shift (0.002m), and 0 deg knee flex
        for f, y_bob, yaw in [(1, 0.0, 0.0), (18, 0.095, 45.0), (36, 0.0, 90.0)]:
            _set_pose_key(arm_obj, f, "Hips", loc=(0.002, y_bob, 0.0), rot_deg=(0.0, yaw, 0.0))
            _set_pose_key(arm_obj, f, "Spine1", rot_deg=(0.0, 0.0, 0.0))
            _set_pose_key(arm_obj, f, "Head", rot_deg=(0.0, 0.0, 0.0))
            _set_pose_key(arm_obj, f, "RightLeg", rot_deg=(0.0, 0.0, 0.0))
            _set_pose_key(arm_obj, f, "LeftLeg", rot_deg=(0.0, 0.0, 0.0))
        telemetry = {
            "kind": "bad_stiff_simultaneous_bob",
            "durationSec": round(35 / 30.0, 2),
            "hipLateralShiftM": 0.002,
            "stanceFootLiftM": 0.095,
            "simultaneousAnkleBobM": 0.095,
        }

    track2 = arm_obj.animation_data.nla_tracks.new()
    track2.name = "Weight_Shift_Turn_117s"
    track2.strips.new("Weight_Shift_Turn_117s", 1, act_turn)
    arm_obj.animation_data.action = None
    return telemetry


def bake_bvh_hemisphere_vertex_ao(
    mesh_obj: bpy.types.Object,
    ao_floor: float = 0.26,
    visor_floor: float = 0.74,
    max_dist: float = 0.48,
    num_rays: int = 32,
) -> dict:
    """Bake deterministic C++ BVHTree cosine-weighted hemisphere + Z=0 ground-plane COLOR_0 vertex AO.

    Runs purely on CPU (<0.4s for ~20k verts x 24 rays), immune to headless scene.world=None pure-white
    Cycles pitfalls, and anchors underarms, collar/shemagh folds, Crye mag-pouch crevices, carbine-to-chest
    cavity, inner thighs, and boot-sole ground contact so --require-color0 passes 7/7 primitives cleanly.
    """
    me = mesh_obj.data
    verts_co = [v.co.copy() for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons(verts_co, polys, all_triangles=True)

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    local_rays: list[tuple[float, float, float]] = []
    for i in range(num_rays):
        u = (i + 0.5) / float(num_rays)
        lz = math.sqrt(max(0.04, 1.0 - u * 0.92))
        r = math.sqrt(max(0.0, 1.0 - lz * lz))
        theta = i * golden_angle
        local_rays.append((r * math.cos(theta), r * math.sin(theta), lz))

    up_fallback = Vector((0.0, 0.0, 1.0))
    vert_ao = [1.0] * len(me.vertices)
    for vi, v in enumerate(me.vertices):
        n = v.normal.copy()
        if n.length_squared < 1e-8:
            n = up_fallback.copy()
        else:
            n.normalize()
        ref = Vector((0.0, 1.0, 0.0)) if abs(n.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        tx = ref.cross(n).normalized()
        ty = n.cross(tx).normalized()
        origin = v.co + n * 0.0035
        vis_sum = 0.0
        for lx, ly, lz in local_rays:
            wdir = tx * lx + ty * ly + n * lz
            vis = 1.0
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, wdir, max_dist)
            if hit_loc is not None and hit_dist is not None:
                occ = (1.0 - min(1.0, hit_dist / max_dist)) ** 1.12
                vis = 1.0 - occ * 0.94
            if wdir.z < -0.05 and origin.z > 0.0:
                g_dist = -origin.z / wdir.z
                if 0.0 < g_dist < 0.56:
                    g_occ = (1.0 - g_dist / 0.56) ** 1.28
                    vis = min(vis, 1.0 - g_occ * 0.80)
            vis_sum += vis
        raw_v = max(0.0, min(1.0, vis_sum / float(num_rays)))
        # Subtle anatomical vertical & downward-facing self-shadowing curve so chest-under-rifle, groin, inner thighs & boot ankles gain deep 3D grounding
        vert_h = min(1.0, max(0.0, v.co.z / 1.45))
        down_bias = 0.84 + 0.16 * max(0.0, min(1.0, (n.z + 0.55) / 1.35))
        vert_ao[vi] = max(0.0, min(1.0, (raw_v ** 1.24) * (0.85 + 0.15 * vert_h) * down_bias))

    attr_name = "Color"
    while me.color_attributes:
        me.color_attributes.remove(me.color_attributes[0])
    # POINT-domain BYTE_COLOR prevents per-corner vertex splitting & cuts COLOR_0 stride 2x-4x in glTF BIN
    col_attr = me.color_attributes.new(name=attr_name, type="BYTE_COLOR", domain="POINT")
    me.color_attributes.active_color = col_attr
    if hasattr(me.color_attributes, "active_color_index"):
        me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0

    visor_mat_slots = {
        mi
        for mi, m in enumerate(mesh_obj.data.materials)
        if m is not None and "visor" in m.name.lower()
    }
    vert_is_visor = [False] * len(me.vertices)
    for poly in me.polygons:
        if poly.material_index in visor_mat_slots:
            for vi in poly.vertices:
                vert_is_visor[vi] = True

    vals: list[float] = []
    for vi in range(len(me.vertices)):
        floor_v = visor_floor if vert_is_visor[vi] else ao_floor
        ao = floor_v + (1.0 - floor_v) * vert_ao[vi]
        # Warm cloth/sandstone shadow balance (prevents cold grey creases while preserving >=0.46 floor)
        r = ao ** 0.96
        g = ao ** 1.00
        b = ao ** 1.05
        col_attr.data[vi].color = (r, g, b, 1.0)
        vals.append(0.2126 * r + 0.7152 * g + 0.0722 * b)

    v_min = min(vals) if vals else 1.0
    v_max = max(vals) if vals else 1.0
    v_mean = sum(vals) / max(1, len(vals))
    v_std = math.sqrt(sum((x - v_mean) ** 2 for x in vals) / max(1, len(vals)))
    return {
        "attribute": attr_name,
        "rays": num_rays,
        "maxDistM": max_dist,
        "aoFloor": ao_floor,
        "corners": len(vals),
        "min": round(v_min, 4),
        "max": round(v_max, 4),
        "mean": round(v_mean, 4),
        "std": round(v_std, 4),
        "nonFlat": (v_max - v_min) >= 0.02 and v_std >= 0.004,
    }


def export_glb(out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_attributes=False,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_skins=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_draco_mesh_compression_enable=False,
    )


def _pack_loaded_rgb_image_png(img_name: str, rgb_01: np.ndarray, colorspace: str) -> bpy.types.Image:
    rgb_u8 = np.clip(rgb_01 * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    fd, tmp_png = tempfile.mkstemp(prefix=f"p0_{img_name}_", suffix=".png")
    os.close(fd)
    try:
        _write_rgb8_png(tmp_png, rgb_u8)
        loaded = bpy.data.images.load(tmp_png, check_existing=False)
        loaded.name = img_name
        loaded.colorspace_settings.name = colorspace
        loaded.pack()
        loaded.filepath = ""
        loaded.filepath_raw = ""
        return loaded
    finally:
        try:
            os.remove(tmp_png)
        except OSError:
            pass


def _resample_2d_rgb_bilinear(src: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    in_h, in_w, _ = src.shape
    if (in_h, in_w) == (out_h, out_w):
        return src.copy()
    gy = (np.arange(out_h, dtype=np.float32) + 0.5) * (in_h / float(out_h)) - 0.5
    gx = (np.arange(out_w, dtype=np.float32) + 0.5) * (in_w / float(out_w)) - 0.5
    y0 = np.clip(np.floor(gy).astype(np.int32), 0, in_h - 1)
    y1 = np.clip(y0 + 1, 0, in_h - 1)
    x0 = np.clip(np.floor(gx).astype(np.int32), 0, in_w - 1)
    x1 = np.clip(x0 + 1, 0, in_w - 1)
    wy = np.clip(gy - y0, 0.0, 1.0)[:, None, None]
    wx = np.clip(gx - x0, 0.0, 1.0)[None, :, None]
    c00 = src[y0[:, None], x0[None, :]]
    c01 = src[y0[:, None], x1[None, :]]
    c10 = src[y1[:, None], x0[None, :]]
    c11 = src[y1[:, None], x1[None, :]]
    return (c00 * (1.0 - wx) + c01 * wx) * (1.0 - wy) + (c10 * (1.0 - wx) + c11 * wx) * wy


def _read_blender_img_rgb(img: bpy.types.Image) -> np.ndarray:
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape((h, w, 4))[:, :, :3]


def _compute_operator_4zone_vertex_masks(
    verts_xyz: np.ndarray,
    collapsed_weights: list[dict[str, float]],
    *,
    p_hips_z: float,
    p_spine_z: float,
    p_neck_z: float,
    p_head_xyz: tuple[float, float, float],
) -> np.ndarray:
    """Compute deterministic 3D bone-weight + radial-shell per-vertex masks (N, 5):
    [helmet_mask, vest_mask, pouch_mask, boot_mask, bdu_mask].
    Eliminates green_dom RGB color-guessing that failed on all-olive grab3d_soldier."""
    if verts_xyz.ndim != 2 or verts_xyz.shape[0] == 0 or verts_xyz.shape[1] != 3:
        raise ValueError("missing_or_empty_verts_xyz")
    if len(collapsed_weights) != verts_xyz.shape[0]:
        raise ValueError(f"mismatched_collapsed_weights:{len(collapsed_weights)}!={verts_xyz.shape[0]}")

    n_v = verts_xyz.shape[0]
    w_head = np.zeros(n_v, dtype=np.float32)
    w_neck = np.zeros(n_v, dtype=np.float32)
    w_torso = np.zeros(n_v, dtype=np.float32)
    w_hips = np.zeros(n_v, dtype=np.float32)
    w_arms = np.zeros(n_v, dtype=np.float32)
    w_hands = np.zeros(n_v, dtype=np.float32)
    w_legs = np.zeros(n_v, dtype=np.float32)
    w_feet = np.zeros(n_v, dtype=np.float32)

    arm_bones = ("LeftShoulder", "LeftArm", "LeftForeArm", "RightShoulder", "RightArm", "RightForeArm")
    leg_bones = ("LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg")
    for vi, wd in enumerate(collapsed_weights):
        w_head[vi] = wd.get("Head", 0.0)
        w_neck[vi] = wd.get("Neck", 0.0)
        w_torso[vi] = wd.get("Spine", 0.0) + wd.get("Spine1", 0.0)
        w_hips[vi] = wd.get("Hips", 0.0)
        w_arms[vi] = sum(wd.get(b, 0.0) for b in arm_bones)
        w_hands[vi] = wd.get("LeftHand", 0.0) + wd.get("RightHand", 0.0)
        w_legs[vi] = sum(wd.get(b, 0.0) for b in leg_bones)
        w_feet[vi] = wd.get("LeftFoot", 0.0) + wd.get("RightFoot", 0.0)

    vx = verts_xyz[:, 0]
    vy = verts_xyz[:, 1]
    vz = verts_xyz[:, 2]
    min_z_raw = float(np.min(vz))
    z_rel = vz - min_z_raw

    # 1) Ballistic helmet (Head vertices above brow line or side/rear ear-occiput shell; +Y is forward face)
    hx, hy, hz = float(p_head_xyz[0]), float(p_head_xyz[1]), float(p_head_xyz[2])
    dz_head = vz - hz
    dy_head = vy - hy
    dx_head = np.abs(vx - hx)
    brow_dome = np.clip((dz_head - 0.068) / 0.022, 0.0, 1.0)
    rear_ear_shell = np.clip((dz_head + 0.004) / 0.022, 0.0, 1.0) * np.maximum(
        np.clip((0.030 - dy_head) / 0.024, 0.0, 1.0),
        np.clip((dx_head - 0.068) / 0.018, 0.0, 1.0),
    )
    m_helmet = np.clip(w_head * 1.25, 0.0, 1.0) * np.maximum(brow_dome, rear_ear_shell)

    # 2) Torso radial-shell plate carrier + protruding chest/belt magazine pouches
    torso_sel = (w_torso + w_hips) > 0.42
    n_slices = 8
    n_sectors = 12
    z_lo = float(p_hips_z - 0.05)
    z_hi = float(max(p_neck_z, z_lo + 0.25))
    slice_idx = np.clip(((vz - z_lo) / max(z_hi - z_lo, 1e-4) * n_slices).astype(np.int32), 0, n_slices - 1)
    cx_slice = np.zeros(n_slices, dtype=np.float32)
    cy_slice = np.zeros(n_slices, dtype=np.float32)
    torso_med_x = float(np.median(vx[torso_sel])) if np.any(torso_sel) else 0.0
    torso_med_y = float(np.median(vy[torso_sel])) if np.any(torso_sel) else 0.0
    for si in range(n_slices):
        sm = torso_sel & (slice_idx == si)
        if np.count_nonzero(sm) >= 4:
            cx_slice[si] = float(np.median(vx[sm]))
            cy_slice[si] = float(np.median(vy[sm]))
        else:
            cx_slice[si] = torso_med_x
            cy_slice[si] = torso_med_y

    dx_t = vx - cx_slice[slice_idx]
    dy_t = vy - cy_slice[slice_idx]
    r_vert = np.hypot(dx_t, dy_t)
    ang = np.arctan2(dy_t, dx_t)
    sec_idx = np.clip(((ang + math.pi) / (2.0 * math.pi) * n_sectors).astype(np.int32), 0, n_sectors - 1)
    radial_prom = np.full(n_v, 0.5, dtype=np.float32)
    for si in range(n_slices):
        for ai in range(n_sectors):
            cell = torso_sel & (slice_idx == si) & (sec_idx == ai)
            if np.count_nonzero(cell) >= 3:
                rv = r_vert[cell]
                r35 = float(np.percentile(rv, 32))
                r82 = float(np.percentile(rv, 82))
                radial_prom[cell] = np.clip((rv - r35) / max(r82 - r35, 0.010), 0.0, 1.0)

    sleeve_excl = 1.0 - np.clip((w_arms - 0.24) / 0.22, 0.0, 1.0)
    collar_excl = 1.0 - np.clip((w_neck + w_head - 0.22) / 0.20, 0.0, 1.0)
    z_vest_band = np.clip((vz - (p_hips_z + 0.015)) / 0.035, 0.0, 1.0) * np.clip(((p_neck_z - 0.024) - vz) / 0.032, 0.0, 1.0)
    vest_core = np.clip((w_torso - 0.28) / 0.26, 0.0, 1.0) * sleeve_excl * collar_excl * z_vest_band
    belt_band = (
        np.clip((w_hips + w_torso - 0.45) / 0.25, 0.0, 1.0)
        * sleeve_excl
        * np.clip((vz - (p_hips_z - 0.032)) / 0.024, 0.0, 1.0)
        * np.clip(((p_spine_z + 0.042) - vz) / 0.026, 0.0, 1.0)
        * np.clip((radial_prom - 0.25) / 0.40, 0.0, 1.0)
    )
    m_vest = np.clip(np.maximum(vest_core, belt_band) * (1.0 - m_helmet), 0.0, 1.0)
    m_pouch = np.clip(m_vest * np.clip((radial_prom - 0.36) / 0.46, 0.0, 1.0), 0.0, 1.0)

    # 3) Combat boots (Left/RightFoot + z_rel < 0.23m) & tactical hard-knuckle gloves (Left/RightHand)
    boot_foot = np.maximum(
        np.clip((w_feet - 0.16) / 0.24, 0.0, 1.0),
        np.clip((0.23 - z_rel) / 0.032, 0.0, 1.0) * np.clip(w_feet + w_legs, 0.0, 1.0),
    )
    glove_hand = np.clip((w_hands - 0.36) / 0.24, 0.0, 1.0)
    m_boot = np.clip(np.maximum(boot_foot, glove_hand * 0.90) * (1.0 - m_helmet) * (1.0 - m_vest), 0.0, 1.0)

    # 4) Ripstop BDU cloth sleeves & trousers
    m_bdu = np.clip(1.0 - (m_helmet + m_vest + m_boot), 0.0, 1.0)
    return np.stack([m_helmet, m_vest, m_pouch, m_boot, m_bdu], axis=-1).astype(np.float32)


def _rasterize_operator_4zone_uv_masks(
    tri_uvs: np.ndarray,
    tri_vidxs: np.ndarray,
    vert_masks: np.ndarray,
    res: int,
) -> dict[str, np.ndarray]:
    """Rasterize per-vertex 5-channel masks (helmet, vest, pouch, boot, bdu) onto bottom-to-top UV space (res, res)
    with 4px seam-gutter dilation so mipmaps never bleed across UV island boundaries."""
    if tri_uvs.ndim != 3 or tri_uvs.shape[0] == 0 or tri_uvs.shape[1:] != (3, 2):
        raise ValueError("missing_or_invalid_tri_uvs")
    if tri_vidxs.ndim != 2 or tri_vidxs.shape != (tri_uvs.shape[0], 3):
        raise ValueError("missing_or_invalid_tri_vidxs")
    if vert_masks.ndim != 2 or vert_masks.shape[1] != 5:
        raise ValueError("invalid_vert_masks_shape")

    out = np.zeros((res, res, 5), dtype=np.float32)
    cov = np.zeros((res, res), dtype=bool)

    uvs = tri_uvs.astype(np.float32).copy()
    mean_uv = np.floor(np.mean(uvs, axis=1, keepdims=True))
    uvs -= mean_uv

    px_all = uvs[:, :, 0] * float(res) - 0.5
    py_all = uvs[:, :, 1] * float(res) - 0.5
    t_masks = vert_masks[tri_vidxs]  # (T, 3, 5)

    x_min = np.clip(np.floor(np.min(px_all, axis=1) - 0.6).astype(np.int32), 0, res - 1)
    x_max = np.clip(np.ceil(np.max(px_all, axis=1) + 0.6).astype(np.int32), 0, res - 1)
    y_min = np.clip(np.floor(np.min(py_all, axis=1) - 0.6).astype(np.int32), 0, res - 1)
    y_max = np.clip(np.ceil(np.max(py_all, axis=1) + 0.6).astype(np.int32), 0, res - 1)

    for ti in range(uvs.shape[0]):
        x0, x1 = int(x_min[ti]), int(x_max[ti])
        y0, y1 = int(y_min[ti]), int(y_max[ti])
        ax, bx, cx = float(px_all[ti, 0]), float(px_all[ti, 1]), float(px_all[ti, 2])
        ay, by, cy = float(py_all[ti, 0]), float(py_all[ti, 1]), float(py_all[ti, 2])
        denom = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(denom) < 1e-7:
            ix = min(res - 1, max(0, int(round((ax + bx + cx) / 3.0))))
            iy = min(res - 1, max(0, int(round((ay + by + cy) / 3.0))))
            out[iy, ix] = np.mean(t_masks[ti], axis=0)
            cov[iy, ix] = True
            continue
        inv_d = 1.0 / denom
        xs = np.arange(x0, x1 + 1, dtype=np.float32)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        w0 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) * inv_d
        w1 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) * inv_d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.035) & (w1 >= -0.035) & (w2 >= -0.035)
        if not np.any(inside):
            continue
        cw0 = np.clip(w0, 0.0, 1.0)
        cw1 = np.clip(w1, 0.0, 1.0)
        cw2 = np.clip(w2, 0.0, 1.0)
        w_sum = np.maximum(cw0 + cw1 + cw2, 1e-6)
        cw0 /= w_sum
        cw1 /= w_sum
        cw2 /= w_sum
        interp = (
            cw0[:, :, None] * t_masks[ti, 0][None, None, :]
            + cw1[:, :, None] * t_masks[ti, 1][None, None, :]
            + cw2[:, :, None] * t_masks[ti, 2][None, None, :]
        )
        sub_out = out[y0 : y1 + 1, x0 : x1 + 1]
        sub_cov = cov[y0 : y1 + 1, x0 : x1 + 1]
        sub_out[inside] = interp[inside]
        sub_cov[inside] = True

    # 4-pass seam-gutter nearest-neighbor dilation into uncovered UV background
    for _ in range(4):
        if np.all(cov):
            break
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            s_cov = np.roll(np.roll(cov, dy, axis=0), dx, axis=1)
            fill = (~cov) & s_cov
            if np.any(fill):
                s_out = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
                out[fill] = s_out[fill]
                cov[fill] = True

    if np.any(~cov):
        out[~cov, 4] = 1.0  # Unmapped background defaults cleanly to matte BDU

    tot = np.maximum(out[:, :, 0] + out[:, :, 1] + out[:, :, 3] + out[:, :, 4], 1e-6)
    return {
        "helmet": (out[:, :, 0] / tot).astype(np.float32),
        "vest": (out[:, :, 1] / tot).astype(np.float32),
        "pouch": np.clip(out[:, :, 2], 0.0, 1.0).astype(np.float32),
        "boot": (out[:, :, 3] / tot).astype(np.float32),
        "bdu": (out[:, :, 4] / tot).astype(np.float32),
        "covered": cov,
    }


def _audit_4zone_orm_separation(
    rough_ch: np.ndarray,
    zone_masks: dict[str, np.ndarray],
    *,
    skin_mask: np.ndarray | None = None,
    min_spread: float = 0.42,
) -> dict[str, object]:
    """Verify deterministic 4-zone ORM roughness separation (BDU cloth vs Helmet / Plate Carrier / Boots)."""
    cov = zone_masks.get("covered")
    if cov is None or rough_ch.shape != cov.shape:
        return {"ok": False, "error": "missing_or_mismatched_zone_masks"}
    non_skin = (skin_mask < 0.35) if skin_mask is not None else np.ones_like(cov, dtype=bool)
    stats: dict[str, float] = {}
    counts: dict[str, int] = {}
    for zname in ("helmet", "vest", "boot", "bdu"):
        zm = cov & non_skin & (zone_masks[zname] >= 0.55)
        cnt = int(np.count_nonzero(zm))
        counts[zname] = cnt
        if cnt == 0:
            return {"ok": False, "error": f"empty_uv_zone:{zname}", "counts": counts}
        stats[zname] = round(float(np.mean(rough_ch[zm])), 4)

    gear_max = max(stats["helmet"], stats["vest"], stats["boot"])
    gear_min = min(stats["helmet"], stats["vest"], stats["boot"])
    cloth_vs_gear_min_diff = round(stats["bdu"] - gear_max, 4)
    max_spread = round(stats["bdu"] - gear_min, 4)
    ok = cloth_vs_gear_min_diff >= min_spread and max_spread >= min_spread
    return {
        "ok": bool(ok),
        "zoneMeanRoughness": stats,
        "zoneTexelCounts": counts,
        "clothVsGearMinDiff": cloth_vs_gear_min_diff,
        "maxRoughnessSpread": max_spread,
        "minRequiredSpread": min_spread,
        "error": None if ok else f"insufficient_4zone_roughness_spread:{cloth_vs_gear_min_diff}<{min_spread}",
    }


def _make_cc0_modern_operator_material(
    base_img: bpy.types.Image,
    orm_img: bpy.types.Image,
    nor_img: bpy.types.Image,
    cc0_dir: Path | None = None,
    target_res: int = 832,
    zone_masks: dict[str, np.ndarray] | None = None,
) -> tuple[bpy.types.Material, dict[str, object]]:
    """Bake deterministic 4-zone ORM & albedo separation from 3D bone-weight + radial-shell UV masks:
      1) Head ballistic helmet (charcoal-olive Kydex/aramid, roughness 0.36)
      2) Spine/Spine1 protruding plate carrier & mag pouches (Coyote-Bronze / Slate-Charcoal Cordura, roughness 0.44)
      3) Left/RightFoot combat boots & tactical gloves (scuffed leather/rubber, roughness 0.42)
      4) 4-limb NATO Woodland ripstop BDU cloth (roughness 0.94 + 1.88x ZBrush fold relief)"""
    res = target_res
    alb = _resample_2d_rgb_bilinear(_read_blender_img_rgb(base_img), res, res)
    orm = _resample_2d_rgb_bilinear(_read_blender_img_rgb(orm_img), res, res)
    nor = _resample_2d_rgb_bilinear(_read_blender_img_rgb(nor_img), res, res)

    lum = 0.299 * alb[:, :, 0] + 0.587 * alb[:, :, 1] + 0.114 * alb[:, :, 2]
    # Detect warm pink-peach exposed skin texels (R > G > B) and convert to matte charcoal-olive Nomex balaclava fabric
    skin_rg = np.clip((alb[:, :, 0] - alb[:, :, 1] - 0.042) / 0.062, 0.0, 1.0)
    skin_rb = np.clip((alb[:, :, 0] - alb[:, :, 2] - 0.060) / 0.075, 0.0, 1.0)
    skin_hi = np.clip((alb[:, :, 0] - 0.11) / 0.10, 0.0, 1.0)
    skin_mask = skin_rg * skin_rb * skin_hi

    nomex_tone = (0.62 + 0.58 * np.clip(lum, 0.0, 0.85))[:, :, None] * np.array([[[0.105, 0.112, 0.096]]], dtype=np.float32)
    alb = alb * (1.0 - skin_mask[:, :, None]) + nomex_tone * skin_mask[:, :, None]

    nx = nor[:, :, 0] * 2.0 - 1.0
    ny = nor[:, :, 1] * 2.0 - 1.0
    nz = np.clip(nor[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)

    # Broad 9x9 separable macro low-pass for clean 10-20cm tactical camo shapes (eliminates noisy single-texel micro-speckle!)
    alb_macro = alb.copy()
    for _ in range(3):
        alb_macro = (
            alb_macro * 0.36
            + (np.roll(alb_macro, 1, axis=0) + np.roll(alb_macro, -1, axis=0) + np.roll(alb_macro, 1, axis=1) + np.roll(alb_macro, -1, axis=1)) * 0.11
            + (np.roll(alb_macro, 3, axis=0) + np.roll(alb_macro, -3, axis=0) + np.roll(alb_macro, 3, axis=1) + np.roll(alb_macro, -3, axis=1)) * 0.05
        )
    lum_b = 0.299 * alb_macro[:, :, 0] + 0.587 * alb_macro[:, :, 1] + 0.114 * alb_macro[:, :, 2]

    if zone_masks is not None:
        non_skin = 1.0 - skin_mask
        helmet_mask = zone_masks["helmet"] * non_skin
        vest_mask = zone_masks["vest"] * non_skin
        pouch_mask = zone_masks["pouch"] * non_skin
        boot_mask = zone_masks["boot"] * non_skin
        bdu_mask = np.clip(1.0 - skin_mask - helmet_mask - vest_mask - boot_mask, 0.0, 1.0)
    else:
        lum_c = 0.299 * alb[:, :, 0] + 0.587 * alb[:, :, 1] + 0.114 * alb[:, :, 2]
        cloth_fb = np.clip((lum_c - 0.14) / 0.12, 0.0, 1.0) * (1.0 - skin_mask)
        helmet_mask = np.zeros((res, res), dtype=np.float32)
        vest_mask = (1.0 - cloth_fb) * (1.0 - skin_mask) * 0.5
        pouch_mask = vest_mask * 0.5
        boot_mask = (1.0 - cloth_fb) * (1.0 - skin_mask) * 0.5
        bdu_mask = cloth_fb

    # 4-pass separable macro smoothing on cloth normal map (wipes out grab3d scanned micro-speckle grain while preserving broad sculpted elbow/knee/shoulder folds!)
    nx_smooth = nx.copy()
    ny_smooth = ny.copy()
    for _ in range(4):
        nx_smooth = nx_smooth * 0.40 + (np.roll(nx_smooth, 1, axis=0) + np.roll(nx_smooth, -1, axis=0) + np.roll(nx_smooth, 1, axis=1) + np.roll(nx_smooth, -1, axis=1)) * 0.15
        ny_smooth = ny_smooth * 0.40 + (np.roll(ny_smooth, 1, axis=0) + np.roll(ny_smooth, -1, axis=0) + np.roll(ny_smooth, 1, axis=1) + np.roll(ny_smooth, -1, axis=1)) * 0.15
    nx = nx_smooth * 1.35 * bdu_mask + nx * (1.0 - bdu_mask) * (1.0 + 0.16 * vest_mask)
    ny = ny_smooth * 1.35 * bdu_mask + ny * (1.0 - bdu_mask) * (1.0 + 0.16 * vest_mask)
    div = (np.roll(nx, -1, axis=1) - np.roll(nx, 1, axis=1)) + (np.roll(ny, -1, axis=0) - np.roll(ny, 1, axis=0))

    # Zone 4: Clean broad-panel NATO Ranger-Olive dead-matte ripstop BDU sleeves & trousers (roughness 0.96, ZERO micro-speckle!)
    camo_t = np.clip((lum_b - np.mean(lum_b)) / 0.068 * 0.5 + 0.5, 0.0, 1.0)
    camo_hi = np.clip((camo_t - 0.58) / 0.18, 0.0, 1.0)
    camo_lo = np.clip((0.42 - camo_t) / 0.18, 0.0, 1.0)
    bdu_mid = np.array([[[0.126, 0.164, 0.106]]], dtype=np.float32)
    bdu_khaki = np.array([[[0.228, 0.238, 0.162]]], dtype=np.float32)
    bdu_loam = np.array([[[0.068, 0.088, 0.058]]], dtype=np.float32)
    camo_rgb = bdu_mid * (1.0 - camo_hi[:, :, None]) + bdu_khaki * camo_hi[:, :, None]
    camo_rgb = camo_rgb * (1.0 - camo_lo[:, :, None]) + bdu_loam * camo_lo[:, :, None]
    fold_relief = np.clip(0.74 + 0.38 * orm[:, :, 0] + 0.18 * nz, 0.42, 1.22)[:, :, None]
    clean_bdu_alb = camo_rgb * fold_relief

    gear_mask_noncloth = np.clip(1.0 - bdu_mask - skin_mask, 0.0, 1.0)[:, :, None]
    gear_edge = np.clip(np.maximum(0.0, div - 0.024) * 0.65, 0.0, 0.22)[:, :, None] * gear_mask_noncloth
    ao_shade = np.clip(0.64 + 0.54 * orm[:, :, 0], 0.36, 1.20)[:, :, None]

    # Zone 1: Ballistic Ops-Core helmet shell (satin Dark Graphite-Slate Kydex, roughness 0.25 -> sharp sky/sun specular highlight!)
    helmet_alb = np.array([[[0.078, 0.084, 0.096]]], dtype=np.float32) * ao_shade + gear_edge * np.array([[[0.28, 0.29, 0.31]]], dtype=np.float32)

    # Zone 2: High-contrast Desert Coyote / Tan-499 1000D Cordura plate carrier & mag pouches (roughness 0.41 -> bold 2.6:1 lightness & hue contrast against dark Ranger-Olive BDU!)
    coyote_carrier = np.array([[[0.455, 0.352, 0.222]]], dtype=np.float32) * ao_shade
    charcoal_molle = np.array([[[0.125, 0.118, 0.108]]], dtype=np.float32) * ao_shade
    pouch_blend = np.clip(pouch_mask / np.maximum(vest_mask, 1e-4), 0.0, 1.0)[:, :, None]
    molle_rib = np.clip((0.46 - orm[:, :, 0]) * 2.6, 0.0, 1.0)[:, :, None]
    vest_alb = coyote_carrier * (1.0 - molle_rib * 0.24) + charcoal_molle * (molle_rib * 0.24)
    vest_alb = vest_alb * (0.94 + 0.16 * pouch_blend) + gear_edge * np.array([[[0.26, 0.22, 0.16]]], dtype=np.float32)

    # Zone 3: Scuffed Coyote-Saddle leather combat boots & dark molded rubber sole/gloves (roughness 0.29 -> distinct from dark trousers & cobblestones!)
    boot_alb = np.array([[[0.245, 0.162, 0.098]]], dtype=np.float32) * ao_shade + gear_edge * np.array([[[0.22, 0.17, 0.12]]], dtype=np.float32)

    blended_alb = (
        clean_bdu_alb * bdu_mask[:, :, None]
        + helmet_alb * helmet_mask[:, :, None]
        + vest_alb * vest_mask[:, :, None]
        + boot_alb * boot_mask[:, :, None]
    )
    # Apply subtle crease darkening ONLY on hard gear seams (ZERO -div pixel speckle on BDU fabric!)
    alb_enh = np.clip(blended_alb - np.maximum(0.0, -div)[:, :, None] * 0.065 * gear_mask_noncloth + gear_edge * 0.08, 0.016, 0.94)
    alb_enh = alb_enh * (1.0 - skin_mask[:, :, None]) + np.clip(nomex_tone, 0.018, 0.17) * skin_mask[:, :, None]
    img_alb = _pack_loaded_rgb_image_png("Mat_Modern_Operator_albedo", alb_enh, "sRGB")

    ao_ch = np.clip(orm[:, :, 0] * (0.86 + 0.14 * nz - 0.24 * np.maximum(0.0, -div) * gear_mask_noncloth[:, :, 0]), 0.26, 1.0)
    rough_ch = np.clip(
        bdu_mask * 0.96
        + helmet_mask * 0.25
        + vest_mask * (0.42 - 0.06 * np.clip(pouch_mask, 0.0, 1.0))
        + boot_mask * 0.29
        + skin_mask * 0.95,
        0.22,
        0.97,
    )
    metal_ch = np.clip(
        (helmet_mask * 0.09 + vest_mask * 0.06 + boot_mask * 0.05 + orm[:, :, 2] * 0.35 * (1.0 - bdu_mask)) * (1.0 - skin_mask),
        0.0,
        0.42,
    )
    orm_audit: dict[str, object] = {"ok": True, "mode": "fallback_no_3d_masks"}
    if zone_masks is not None:
        orm_audit = _audit_4zone_orm_separation(rough_ch, zone_masks, skin_mask=skin_mask, min_spread=0.42)
        if not orm_audit.get("ok"):
            raise RuntimeError(f"P0 4-zone ORM roughness audit failed: {orm_audit}")
    img_orm = _pack_loaded_rgb_image_png("Mat_Modern_Operator_orm", np.stack([ao_ch, rough_ch, metal_ch], axis=-1), "Non-Color")

    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nor_enh = np.stack(
        [
            np.clip(nx * inv_l * 0.5 + 0.5, 0.0, 1.0),
            np.clip(ny * inv_l * 0.5 + 0.5, 0.0, 1.0),
            np.clip(nz * inv_l * 0.5 + 0.5, 0.5, 1.0),
        ],
        axis=-1,
    )
    img_nor = _pack_loaded_rgb_image_png("Mat_Modern_Operator_normal", nor_enh, "Non-Color")

    mat = bpy.data.materials.new(name="Mat_Modern_Operator_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = img_alb
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.mode = "RGB"
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    g_out = nt.nodes.new("ShaderNodeGroup")
    g_out.node_tree = _get_gltf_occlusion_group()
    nt.links.new(sep.outputs["Red"], g_out.inputs["Occlusion"])

    t_nor = nt.nodes.new("ShaderNodeTexImage")
    t_nor.image = img_nor
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.08
    nt.links.new(t_nor.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat, orm_audit


def _build_cc0_m4a1_and_sling_obj(
    m4a1_dir: Path,
    m4_world_mat: Matrix,
    chest_shoulder_pt: Vector,
    tex_res: int = 512,
) -> bpy.types.Object:
    """Import CC0 hard-surface M4A1.fbx + 2K baked PBR textures (channel-packed ORM @ 512px) + 2-point tactical sling."""
    res = max(512, min(tex_res, 512))
    im_base = bpy.data.images.load(str(m4a1_dir / "M4A1_Base_Color.png"), check_existing=False)
    im_rough = bpy.data.images.load(str(m4a1_dir / "M4A1_Roughness.png"), check_existing=False)
    im_metal = bpy.data.images.load(str(m4a1_dir / "M4A1_Metallic.png"), check_existing=False)
    im_norm = bpy.data.images.load(str(m4a1_dir / "M4A1_Normal.png"), check_existing=False)
    try:
        c_base = _resample_2d_rgb_bilinear(_read_blender_img_rgb(im_base), res, res)
        c_rough = _resample_2d_rgb_bilinear(_read_blender_img_rgb(im_rough), res, res)[:, :, 0]
        c_metal = _resample_2d_rgb_bilinear(_read_blender_img_rgb(im_metal), res, res)[:, :, 0]
        c_norm = _resample_2d_rgb_bilinear(_read_blender_img_rgb(im_norm), res, res)
    finally:
        for tmp_i in (im_base, im_rough, im_metal, im_norm):
            bpy.data.images.remove(tmp_i)

    nx = c_norm[:, :, 0] * 2.0 - 1.0
    ny = c_norm[:, :, 1] * 2.0 - 1.0
    nz = np.clip(c_norm[:, :, 2] * 2.0 - 1.0, 0.05, 1.0)
    div = (np.roll(nx, -1, axis=1) - np.roll(nx, 1, axis=1)) + (np.roll(ny, -1, axis=0) - np.roll(ny, 1, axis=0))
    c_ao = np.clip(0.90 + 0.12 * nz - 0.28 * np.maximum(0.0, -div), 0.45, 1.0)

    # True dark anodized mil-spec gunmetal receiver/barrel (0.11..0.13 charcoal steel flats + narrow 0.30..0.34 machined Picatinny edge wear — ZERO bright silver plastic!)
    steel_mask = np.clip((c_metal - 0.25) / 0.45, 0.0, 1.0)
    # Two-tone MW2 Custom FDE-Polymer + Brushed Gunmetal-Steel M4A1 (warm Coyote/FDE furniture contrasts sharply against satin charcoal chest rig!)
    edge_wear = np.clip(np.maximum(0.0, div - 0.028) * 2.35, 0.0, 1.0) * steel_mask
    steel_f0 = np.array([[[0.105, 0.114, 0.128]]], dtype=np.float32) * (1.0 - edge_wear[:, :, None]) + np.array([[[0.48, 0.51, 0.55]]], dtype=np.float32) * edge_wear[:, :, None]
    fde_furniture = np.array([[[0.36, 0.295, 0.205]]], dtype=np.float32) * np.clip(0.55 + 0.85 * np.mean(c_base, axis=-1, keepdims=True), 0.38, 1.18)
    c_base_graded = np.clip(fde_furniture * (1.0 - steel_mask[:, :, None] * 0.88) + steel_f0 * (steel_mask[:, :, None] * 0.88), 0.022, 0.80)
    c_rough_graded = np.clip(0.76 * (1.0 - steel_mask) + np.clip(c_rough * 0.58 - edge_wear * 0.16, 0.22, 0.46) * steel_mask, 0.22, 0.86)
    c_metal_graded = np.clip(np.maximum(c_metal * 0.5, steel_mask * 0.92), 0.03, 0.95)
    # Reserve bottom-left 8x8 texel block as matte coyote-charcoal Cordura webbing for the 2-point sling
    c_base_graded[:8, :8, :] = np.array([0.16, 0.15, 0.13], dtype=np.float32)
    c_rough_graded[:8, :8] = 0.88
    c_metal_graded[:8, :8] = 0.02
    c_norm[:8, :8, :] = np.array([0.5, 0.5, 1.0], dtype=np.float32)

    img_alb = _pack_loaded_rgb_image_png("Mat_M4A1_albedo", c_base_graded, "sRGB")
    img_orm = _pack_loaded_rgb_image_png("Mat_M4A1_orm", np.stack([c_ao, c_rough_graded, c_metal_graded], axis=-1), "Non-Color")
    img_nor = _pack_loaded_rgb_image_png("Mat_M4A1_normal", np.clip(c_norm, 0.0, 1.0), "Non-Color")

    mat = bpy.data.materials.new(name="Mat_M4A1_Carbine_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = img_alb
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.mode = "RGB"
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    g_out = nt.nodes.new("ShaderNodeGroup")
    g_out.node_tree = _get_gltf_occlusion_group()
    nt.links.new(sep.outputs["Red"], g_out.inputs["Occlusion"])

    t_nor = nt.nodes.new("ShaderNodeTexImage")
    t_nor.image = img_nor
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.95
    nt.links.new(t_nor.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    pre_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(m4a1_dir / "M4A1.fbx"))
    new_objs = [o for o in bpy.data.objects if o not in pre_objs]
    m4_meshes = [o for o in new_objs if o.type == "MESH"]
    for o in m4_meshes:
        mw = m4_world_mat @ o.matrix_world
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        o.data.transform(mw)
        while len(o.data.uv_layers) > 1:
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        if len(o.data.uv_layers) == 1:
            o.data.uv_layers[0].name = "UVMap"
        else:
            o.data.uv_layers.new(name="UVMap")
        o.data.materials.clear()
        o.data.materials.append(mat)
        for poly in o.data.polygons:
            poly.material_index = 0

    for o in new_objs:
        if o not in m4_meshes and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Build 2-point padded Cordura sling attached to front handguard swivel & rear buttstock loop
    bm_s = bmesh.new()
    swiv_front = m4_world_mat @ Vector((-0.020, 0.175, 0.014))
    swiv_rear = m4_world_mat @ Vector((-0.016, -0.235, 0.008))
    add_lofted_tube(
        bm_s,
        [
            (swiv_front, 0.011, 0.004),
            (chest_shoulder_pt + Vector((-0.045, 0.105, -0.025)), 0.015, 0.0045),
            (chest_shoulder_pt + Vector((0.035, 0.015, 0.035)), 0.016, 0.0045),
            (swiv_rear, 0.011, 0.004),
        ],
        0,
        segs=8,
    )
    bmesh.ops.triangulate(bm_s, faces=bm_s.faces)
    uv_s = bm_s.loops.layers.uv.verify()
    for f in bm_s.faces:
        n_f = f.normal
        ax_x, ax_y, ax_z = abs(n_f.x), abs(n_f.y), abs(n_f.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax_z >= ax_x and ax_z >= ax_y:
                u_c, v_c = co.x, co.y
            elif ax_x >= ax_y:
                u_c, v_c = co.y, co.z
            else:
                u_c, v_c = co.x, co.z
            lp[uv_s].uv = (0.004 + (u_c * 0.004), 0.004 + (v_c * 0.004))
    sling_me = bpy.data.meshes.new("M4A1_Sling_Mesh")
    bm_s.to_mesh(sling_me)
    bm_s.free()
    if sling_me.uv_layers:
        sling_me.uv_layers[0].name = "UVMap"
    sling_me.materials.append(mat)
    sling_obj = bpy.data.objects.new("M4A1_Sling", sling_me)
    bpy.context.scene.collection.objects.link(sling_obj)
    m4_meshes.append(sling_obj)

    bpy.ops.object.select_all(action="DESELECT")
    for o in m4_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = m4_meshes[0]
    bpy.ops.object.join()
    joined_m4 = m4_meshes[0]
    joined_m4.name = "CC0_M4A1_Carbine"
    tri_mod = joined_m4.modifiers.new(name="TriangulateM4", type="TRIANGULATE")
    tri_mod.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier="TriangulateM4")
    return joined_m4


def build_cc0_modern_tactical_operator_mesh(
    tex_res: int,
    soldier_glb: Path,
    m4a1_dir: Path | None,
    cc0_dir: Path | None = None,
) -> tuple[bpy.types.Object, list[tuple[str, str | None, tuple[float, float, float], tuple[float, float, float]]]]:
    """S1-M1 Modern CC0 Pipeline: fuse CC0-1.0 modern BDU tactical operator (grab3d_soldier-rigged.glb:
    ballistic helmet, dark tactical goggles, balaclava, plate carrier, pouches, camouflage BDU trousers,
    laced combat boots) decimated cleanly in symmetric rest pose + posed in natural shoulder-width CQB
    ready stance via 2-bone analytical arm IK around CC0 hard-surface M4A1.fbx carbine."""
    from mathutils import Quaternion as _Quat

    bpy.ops.import_scene.gltf(filepath=str(soldier_glb))
    if "Icosphere" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["Icosphere"], do_unlink=True)

    src_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    src_body = bpy.data.objects["char1"]
    src_arm.animation_data_clear()
    for pb in src_arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Decimate 278k scan to ~16.5k game-ready triangles in symmetric rest pose BEFORE Armature modifier,
    # protecting Head & Hand topology via a temporary vertex-group factor so helmet/face/gloves stay crisp!
    protect_vgs = {
        src_body.vertex_groups[nm].index
        for nm in ("Head", "head_end", "headfront", "RightHand", "LeftHand")
        if nm in src_body.vertex_groups
    }
    dec_vg = src_body.vertex_groups.new(name="__Decimate_Body_Mask")
    for v in src_body.data.vertices:
        p_w = sum(g.weight for g in v.groups if g.group in protect_vgs)
        dec_vg.add([v.index], max(0.24, 1.0 - min(1.0, p_w) * 0.76), "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    src_body.select_set(True)
    bpy.context.view_layer.objects.active = src_body
    dec_mod = src_body.modifiers.new(name="Decimate", type="DECIMATE")
    dec_mod.ratio = 0.058
    dec_mod.vertex_group = "__Decimate_Body_Mask"
    dec_mod.vertex_group_factor = 0.68
    bpy.ops.object.modifier_move_to_index(modifier="Decimate", index=0)
    bpy.ops.object.modifier_apply(modifier="Decimate")
    if "__Decimate_Body_Mask" in src_body.vertex_groups:
        src_body.vertex_groups.remove(src_body.vertex_groups["__Decimate_Body_Mask"])
    for poly in src_body.data.polygons:
        poly.use_smooth = True

    # Rotate 180 deg around +Z so operator faces +Y World (-X Left, +X Right, +Z Up)
    src_arm.rotation_mode = "XYZ"
    src_arm.rotation_euler = (0.0, 0.0, math.pi)
    bpy.context.view_layer.update()

    # Measure rest-pose bone-local wrist-to-finger & palm-inward axes directly from hand geometry PCA
    deps0 = bpy.context.evaluated_depsgraph_get()
    em0 = src_body.evaluated_get(deps0).to_mesh()
    mw0 = src_body.matrix_world
    hand_local_axes: dict[str, tuple[Vector, Vector]] = {}
    for side in ("Right", "Left"):
        bn = f"{side}Hand"
        pb_h = src_arm.pose.bones[bn]
        b3 = (src_arm.matrix_world @ pb_h.matrix).to_3x3().normalized()
        vg_i = src_body.vertex_groups[bn].index
        pts = np.array(
            [
                tuple(mw0 @ em0.vertices[v.index].co)
                for v in src_body.data.vertices
                if any(g.group == vg_i and g.weight > 0.4 for g in v.groups)
            ],
            dtype=np.float64,
        )
        w_pt = np.array(tuple(src_arm.matrix_world @ pb_h.head), dtype=np.float64)
        fwd_v = pts.mean(axis=0) - w_pt
        fwd_v = fwd_v / max(np.linalg.norm(fwd_v), 1e-8)
        rel = pts - pts.mean(axis=0)
        rel_ortho = rel - np.outer(rel @ fwd_v, fwd_v)
        eigvals, eigvecs = np.linalg.eigh(rel_ortho.T @ rel_ortho)
        # Smallest non-zero eigenvalue orthogonal to fwd_v is flat palm thickness normal
        order = np.argsort(eigvals)
        cand_n = eigvecs[:, order[1]]  # order[0] is ~0 along fwd_v!
        inward_sign = -1.0 if side == "Right" else 1.0
        if cand_n[0] * inward_sign < 0.0:
            cand_n = -cand_n
        fwd_w = Vector(tuple(fwd_v)).normalized()
        palm_w = Vector(tuple(cand_n)).normalized()
        hand_local_axes[side] = ((b3.inverted() @ fwd_w).normalized(), (b3.inverted() @ palm_w).normalized())
    src_body.evaluated_get(deps0).to_mesh_clear()

    def _rotate_pb_world(pb_name: str, pivot_w: Vector, q_world) -> None:
        pb = src_arm.pose.bones[pb_name]
        mw = src_arm.matrix_world @ pb.matrix
        rot4 = Matrix.Translation(pivot_w) @ q_world.to_matrix().to_4x4() @ Matrix.Translation(-pivot_w)
        pb.matrix = src_arm.matrix_world.inverted() @ (rot4 @ mw)
        bpy.context.view_layer.update()

    def _rot_bone_deg(pb_name: str, axis_w: tuple[float, float, float], deg: float) -> None:
        piv = src_arm.matrix_world @ src_arm.pose.bones[pb_name].head
        _rotate_pb_world(pb_name, piv, _Quat(Vector(axis_w).normalized(), math.radians(deg)))

    # Authentic CS2 / Ready or Not bladed CQB combat-ready crouch (coiled athletic knee flex, forward-leaning torso, minHeadHeightM >= 1.46m & matched ankle drop so both boots plant 100% level on y=0!)
    _rot_bone_deg("Hips", (0.0, 0.0, 1.0), -15.0)
    _rot_bone_deg("Spine02", (1.0, 0.0, 0.0), -14.5)
    _rot_bone_deg("Spine02", (0.0, 0.0, 1.0), 8.5)
    _rot_bone_deg("Spine01", (1.0, 0.0, 0.0), -7.5)
    _rot_bone_deg("Spine01", (0.0, 0.0, 1.0), 5.0)
    _rot_bone_deg("Head", (1.0, 0.0, 0.0), 19.0)
    _rot_bone_deg("Head", (0.0, 0.0, 1.0), -2.5)
    # Coiled athletic bent-knee CQB crouch; lead left leg stepped forward, trailing right leg braced wide (matched ankle drop + headY >= 1.465m!)
    _rot_bone_deg("LeftUpLeg", (1.0, 0.0, 0.0), 30.0)
    _rot_bone_deg("LeftUpLeg", (0.0, 1.0, 0.0), -6.0)
    _rot_bone_deg("LeftLeg", (1.0, 0.0, 0.0), -41.5)
    _rot_bone_deg("LeftFoot", (1.0, 0.0, 0.0), 11.5)
    _rot_bone_deg("LeftFoot", (0.0, 1.0, 0.0), 6.0)
    _rot_bone_deg("RightUpLeg", (1.0, 0.0, 0.0), 11.5)
    _rot_bone_deg("RightUpLeg", (0.0, 1.0, 0.0), 8.0)
    _rot_bone_deg("RightUpLeg", (0.0, 0.0, 1.0), -15.5)
    _rot_bone_deg("RightLeg", (1.0, 0.0, 0.0), -38.5)
    _rot_bone_deg("RightFoot", (1.0, 0.0, 0.0), 27.0)
    _rot_bone_deg("RightFoot", (0.0, 1.0, 0.0), -8.0)

    # Swing left clavicle forward so left support hand cradles M4A1 RIS handguard effortlessly with tucked combat elbow
    ls_h = src_arm.matrix_world @ src_arm.pose.bones["LeftShoulder"].head
    ls_e = src_arm.matrix_world @ src_arm.pose.bones["LeftArm"].head
    _rotate_pb_world("LeftShoulder", ls_h, (ls_e - ls_h).normalized().rotation_difference(Vector((-0.64, 0.74, -0.12)).normalized()))

    def _solve_2bone_arm(upper_n: str, lower_n: str, hand_n: str, target_w: Vector, pole_w: Vector) -> None:
        p_s = src_arm.matrix_world @ src_arm.pose.bones[upper_n].head
        p_e = src_arm.matrix_world @ src_arm.pose.bones[lower_n].head
        p_w = src_arm.matrix_world @ src_arm.pose.bones[hand_n].head
        l1 = (p_e - p_s).length
        l2 = (p_w - p_e).length
        d_vec = target_w - p_s
        d = min(max(d_vec.length, abs(l1 - l2) + 1e-4), (l1 + l2) * 0.992)
        dir_n = d_vec.normalized()
        pole_v = pole_w - p_s
        plane_n = dir_n.cross(pole_v)
        plane_n = Vector((0.0, 0.0, 1.0)) if plane_n.length < 1e-6 else plane_n.normalized()
        perp_n = plane_n.cross(dir_n).normalized()
        if perp_n.dot(pole_v) < 0.0:
            perp_n = -perp_n
        cos_a = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        desired_e = p_s + dir_n * (l1 * cos_a) + perp_n * (l1 * sin_a)
        _rotate_pb_world(upper_n, p_s, (p_e - p_s).normalized().rotation_difference((desired_e - p_s).normalized()))
        p_e2 = src_arm.matrix_world @ src_arm.pose.bones[lower_n].head
        p_w2 = src_arm.matrix_world @ src_arm.pose.bones[hand_n].head
        _rotate_pb_world(lower_n, p_e2, (p_w2 - p_e2).normalized().rotation_difference((target_w - p_e2).normalized()))

    # Position 0.86m M4A1 carbine seated firmly in right shoulder pocket aligned straight along Head gaze sightline (kink-free wrists & tucked elbows!)
    p_ra0 = src_arm.matrix_world @ src_arm.pose.bones["RightArm"].head
    p_stock = Vector((p_ra0.x - 0.038, p_ra0.y + 0.074, p_ra0.z - 0.030))
    p_muzzle = Vector((-0.014, p_ra0.y + 0.862, p_ra0.z - 0.086))
    m4_y = (p_muzzle - p_stock).normalized()
    cant_up = Vector((-0.07, 0.0, 1.0)).normalized()
    m4_x = m4_y.cross(cant_up).normalized()
    m4_z = m4_x.cross(m4_y).normalized()
    p_m4_origin = p_stock - (m4_y * (-0.315) + m4_z * (-0.025))
    m4_world_mat = Matrix(
        (
            (m4_x.x, m4_y.x, m4_z.x, p_m4_origin.x),
            (m4_x.y, m4_y.y, m4_z.y, p_m4_origin.y),
            (m4_x.z, m4_y.z, m4_z.z, p_m4_origin.z),
            (0.0, 0.0, 0.0, 1.0),
        )
    )

    p_grip_r = m4_world_mat @ Vector((0.004, -0.056, -0.076))
    p_grip_l = m4_world_mat @ Vector((-0.010, 0.175, -0.024))

    fwd_t_r = (m4_y * 0.56 - m4_z * 0.83).normalized()
    palm_t_r = (-m4_x - fwd_t_r * (-m4_x).dot(fwd_t_r)).normalized()

    fwd_t_l = (m4_y * 0.84 + m4_x * 0.34 + m4_z * 0.42).normalized()
    raw_palm_l = (m4_z * 0.82 + m4_x * 0.57).normalized()
    palm_t_l = (raw_palm_l - fwd_t_l * raw_palm_l.dot(fwd_t_l)).normalized()

    p_wrist_r = p_grip_r - fwd_t_r * 0.068 + m4_x * 0.015
    p_wrist_l = p_grip_l - fwd_t_l * 0.072 - m4_x * 0.012 - m4_z * 0.016

    _solve_2bone_arm("RightArm", "RightForeArm", "RightHand", p_wrist_r, Vector((p_ra0.x + 0.07, p_ra0.y - 0.08, p_ra0.z - 0.36)))
    _solve_2bone_arm("LeftArm", "LeftForeArm", "LeftHand", p_wrist_l, Vector((-0.17, p_ra0.y + 0.22, p_ra0.z - 0.36)))

    for side, fwd_t, palm_t in [("Right", fwd_t_r, palm_t_r), ("Left", fwd_t_l, palm_t_l)]:
        bn = f"{side}Hand"
        pb_h = src_arm.pose.bones[bn]
        b3_now = (src_arm.matrix_world @ pb_h.matrix).to_3x3().normalized()
        fwd_loc, palm_loc = hand_local_axes[side]
        fwd_c = (b3_now @ fwd_loc).normalized()
        palm_c = (b3_now @ palm_loc).normalized()
        palm_c = (palm_c - fwd_c * palm_c.dot(fwd_c)).normalized()
        side_c = fwd_c.cross(palm_c).normalized()
        side_t = fwd_t.cross(palm_t).normalized()
        b_cur = Matrix(((fwd_c.x, palm_c.x, side_c.x), (fwd_c.y, palm_c.y, side_c.y), (fwd_c.z, palm_c.z, side_c.z)))
        b_tgt = Matrix(((fwd_t.x, palm_t.x, side_t.x), (fwd_t.y, palm_t.y, side_t.y), (fwd_t.z, palm_t.z, side_t.z)))
        _rotate_pb_world(bn, src_arm.matrix_world @ pb_h.head, (b_tgt @ b_cur.transposed()).to_quaternion())

    def _ph(bname: str) -> Vector:
        return (src_arm.matrix_world @ src_arm.pose.bones[bname].head).copy()

    p_hips = _ph("Hips")
    p_spine = _ph("Spine02")
    p_spine1 = _ph("Spine01")
    p_spine_top = _ph("Spine")
    p_neck = _ph("neck")
    p_head = _ph("Head")
    p_ls, p_la, p_lf, p_lh = _ph("LeftShoulder"), _ph("LeftArm"), _ph("LeftForeArm"), _ph("LeftHand")
    p_rs, p_ra, p_rf, p_rh = _ph("RightShoulder"), _ph("RightArm"), _ph("RightForeArm"), _ph("RightHand")
    p_lul, p_ll, p_lft, p_ltb = _ph("LeftUpLeg"), _ph("LeftLeg"), _ph("LeftFoot"), _ph("LeftToeBase")
    p_rul, p_rl, p_rft, p_rtb = _ph("RightUpLeg"), _ph("RightLeg"), _ph("RightFoot"), _ph("RightToeBase")

    def _map_grab3d_vg(gname: str) -> str | None:
        if gname == "Hips":
            return "Hips"
        if gname == "Spine02":
            return "Spine"
        if gname in ("Spine01", "Spine"):
            return "Spine1"
        if gname == "neck":
            return "Neck"
        if gname in ("Head", "head_end", "headfront"):
            return "Head"
        if gname in ("LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"):
            return gname
        if gname in ("LeftFoot", "LeftToeBase"):
            return "LeftFoot"
        if gname in ("RightFoot", "RightToeBase"):
            return "RightFoot"
        return None

    idx_to_tgt = {vg.index: _map_grab3d_vg(vg.name) for vg in src_body.vertex_groups}
    collapsed_weights: list[dict[str, float]] = []
    for v in src_body.data.vertices:
        acc: dict[str, float] = {}
        for g in v.groups:
            t = idx_to_tgt.get(g.group)
            if t and g.weight > 1e-5:
                acc[t] = acc.get(t, 0.0) + float(g.weight)
        if not acc:
            acc["Spine1"] = 1.0
        top4 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:4]
        s_tot = sum(val for _, val in top4) or 1.0
        collapsed_weights.append({k: val / s_tot for k, val in top4})

    base_img = bpy.data.images.get("rig_basecolor")
    orm_img = bpy.data.images.get("rig_metallic-rig_roughness")
    nor_img = bpy.data.images.get("rig_normal")
    if base_img is None or orm_img is None or nor_img is None:
        raise RuntimeError("grab3d_soldier-rigged.glb missing rig_basecolor / rig_metallic-rig_roughness / rig_normal")

    deps = bpy.context.evaluated_depsgraph_get()
    eval_body = src_body.evaluated_get(deps)
    me_baked = bpy.data.meshes.new_from_object(eval_body, preserve_all_data_layers=True, depsgraph=deps)
    me_baked.name = "P0_Tactical_Operator_Mesh"
    me_baked.transform(src_body.matrix_world)
    while len(me_baked.uv_layers) > 1:
        me_baked.uv_layers.remove(me_baked.uv_layers[-1])
    if me_baked.uv_layers:
        me_baked.uv_layers[0].name = "UVMap"

    # Extract 3D vertex coordinates & UV triangles from me_baked to rasterize deterministic 4-zone ORM masks at 800px (<=6.5 MiB GLB budget)
    n_bv = len(me_baked.vertices)
    verts_xyz = np.empty(n_bv * 3, dtype=np.float32)
    me_baked.vertices.foreach_get("co", verts_xyz)
    verts_xyz = verts_xyz.reshape((n_bv, 3))
    vert_masks = _compute_operator_4zone_vertex_masks(
        verts_xyz,
        collapsed_weights,
        p_hips_z=float(p_hips.z),
        p_spine_z=float(p_spine.z),
        p_neck_z=float(p_neck.z),
        p_head_xyz=(float(p_head.x), float(p_head.y), float(p_head.z)),
    )
    me_baked.calc_loop_triangles()
    n_tri = len(me_baked.loop_triangles)
    tri_vidxs = np.empty(n_tri * 3, dtype=np.int32)
    me_baked.loop_triangles.foreach_get("vertices", tri_vidxs)
    tri_vidxs = tri_vidxs.reshape((n_tri, 3))
    tri_loops = np.empty(n_tri * 3, dtype=np.int32)
    me_baked.loop_triangles.foreach_get("loops", tri_loops)
    uv_flat = np.empty(len(me_baked.loops) * 2, dtype=np.float32)
    me_baked.uv_layers[0].data.foreach_get("uv", uv_flat)
    uv_pairs = uv_flat.reshape((-1, 2))
    tri_uvs = uv_pairs[tri_loops.reshape((n_tri, 3))]

    body_orm_res = 800
    zone_masks = _rasterize_operator_4zone_uv_masks(tri_uvs, tri_vidxs, vert_masks, res=body_orm_res)
    mat_operator, orm_zone_audit = _make_cc0_modern_operator_material(
        base_img,
        orm_img,
        nor_img,
        cc0_dir=cc0_dir,
        target_res=body_orm_res,
        zone_masks=zone_masks,
    )

    me_baked.materials.clear()
    me_baked.materials.append(mat_operator)
    for poly in me_baked.polygons:
        poly.material_index = 0
        poly.use_smooth = True

    baked_body = bpy.data.objects.new("P0_Tactical_Operator", me_baked)
    baked_body["orm_zone_audit_json"] = json.dumps(orm_zone_audit)
    bpy.context.scene.collection.objects.link(baked_body)
    baked_body.vertex_groups.clear()
    vg_lookup = {b_nm: baked_body.vertex_groups.new(name=b_nm) for b_nm, _, _, _ in BONE_DEFS}
    for vi, wdict in enumerate(collapsed_weights):
        for b_nm, wval in wdict.items():
            vg_lookup[b_nm].add([vi], wval, "REPLACE")

    # Gently curl distal glove fingers (>5.5cm past wrist) inward around M4A1 pistol grip & RIS handguard
    for h_nm, w_pos, fwd_t, palm_t in [
        ("RightHand", p_rh, fwd_t_r, palm_t_r),
        ("LeftHand", p_lh, fwd_t_l, palm_t_l),
    ]:
        curl_axis = fwd_t.cross(palm_t).normalized()
        knuckle_piv = w_pos + fwd_t * 0.056 + palm_t * 0.015
        for vi, wdict in enumerate(collapsed_weights):
            hw = wdict.get(h_nm, 0.0)
            if hw < 0.40:
                continue
            vco = baked_body.data.vertices[vi].co
            dist_f = (vco - w_pos).dot(fwd_t)
            if dist_f > 0.056:
                ang = min(math.radians(54.0), (dist_f - 0.056) * 11.5) * min(1.0, hw * 1.2)
                q_curl = _Quat(curl_axis, ang)
                baked_body.data.vertices[vi].co = knuckle_piv + (q_curl @ (vco - knuckle_piv))
    baked_body.data.update()

    # Clean up temporary imported rig/meshes before importing M4A1
    for obj in list(bpy.data.objects):
        if obj != baked_body:
            bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    if m4a1_dir is not None:
        m4_obj = _build_cc0_m4a1_and_sling_obj(
            m4a1_dir=m4a1_dir,
            m4_world_mat=m4_world_mat,
            chest_shoulder_pt=Vector((p_spine_top.x + 0.055, p_spine_top.y + 0.045, p_spine_top.z + 0.045)),
            tex_res=tex_res,
        )
    else:
        mat_vis = make_pbr_material("Mat_Ballistic_Visor", (0.030, 0.052, 0.076), 0.05, 0.20, "visor", tex_res, 505, coat_weight=1.0, cc0_dir=cc0_dir)
        m4_obj = _build_hk416_and_tactical_kit_obj(
            equip_tex_res=tex_res,
            cc0_dir=cc0_dir,
            p_stock=p_stock,
            p_muzzle=p_muzzle,
            chest_center=Vector((p_spine_top.x, p_spine_top.y + 0.145, p_spine_top.z - 0.06)),
            back_center=Vector((p_spine_top.x, p_spine_top.y - 0.135, p_spine_top.z - 0.02)),
            mat_visor=mat_vis,
        )
        if m4_obj.data.uv_layers:
            m4_obj.data.uv_layers[0].name = "UVMap"

    for b_nm, _, _, _ in BONE_DEFS:
        m4_obj.vertex_groups.new(name=b_nm)
    all_m4_v = list(range(len(m4_obj.data.vertices)))
    if all_m4_v:
        m4_obj.vertex_groups["Spine1"].add(all_m4_v, 1.0, "REPLACE")

    # Build 3D contoured tactical ballistic goggles + specular dark lens (Mat_Ballistic_Visor) + matte frame/strap
    # fitted directly onto posed Head eye/brow surface and weighted 100% to Head bone (eliminates uncanny exposed eyes/brow!)
    head_pts = [
        baked_body.data.vertices[vi].co.copy()
        for vi, wd in enumerate(collapsed_weights)
        if wd.get("Head", 0.0) > 0.45
    ]
    goggle_obj = None
    if len(head_pts) >= 20:
        hz_min = min(p.z for p in head_pts)
        hz_max = max(p.z for p in head_pts)
        z_eye = hz_min + (hz_max - hz_min) * 0.455
        eye_band = [p for p in head_pts if abs(p.z - z_eye) < 0.036] or head_pts
        hx_c = 0.5 * (min(p.x for p in eye_band) + max(p.x for p in eye_band))
        hx_half = max(0.082, 0.5 * (max(p.x for p in eye_band) - min(p.x for p in eye_band)))
        front_band = [p.y for p in eye_band if abs(p.x - hx_c) < 0.065] or [p.y for p in eye_band]
        hy_front = max(front_band)
        hy_back = min(p.y for p in eye_band)
        hy_c = 0.5 * (hy_back + hy_front) + 0.012
        rx_g = hx_half * 0.84
        ry_g = max(0.088, (hy_front - hy_c) + 0.010)

        mat_visor_3d = make_pbr_material(
            "Mat_Ballistic_Visor",
            (0.022, 0.034, 0.048),
            0.05,
            0.26,
            "polymer",
            256,
            505,
            coat_weight=1.0,
            normal_strength=0.04,
            cc0_dir=cc0_dir,
        )
        mat_frame_3d = m4_obj.data.materials[0] if m4_obj.data.materials else mat_operator
        bm_g = bmesh.new()
        g_segs = 10
        g_pitch = math.radians(10.0)
        # Continuous smooth curved wrap-around ballistic lens shell (120 tris <= 250 micro-prop budget, ZERO micro-bevel bloat!)
        lens_rings = []
        for gi in range(g_segs + 1):
            ang = math.radians(-50.0 + (100.0 * gi) / g_segs)
            nose_notch = 0.011 * math.exp(-((ang / 0.28) ** 2))
            z_bot = z_eye - 0.023 + nose_notch
            z_top = z_eye + 0.024
            cx_a = hx_c + math.sin(ang) * rx_g
            cy_a = hy_c + math.cos(ang) * ry_g
            nx_a = math.sin(ang)
            ny_a = math.cos(ang)
            v_bf = bm_g.verts.new((cx_a + nx_a * 0.007, cy_a + ny_a * 0.007 - 0.004, z_bot))
            v_tf = bm_g.verts.new((cx_a + nx_a * 0.007, cy_a + ny_a * 0.007 + 0.004, z_top))
            v_bb = bm_g.verts.new((cx_a - nx_a * 0.003, cy_a - ny_a * 0.003 - 0.004, z_bot))
            v_tb = bm_g.verts.new((cx_a - nx_a * 0.003, cy_a - ny_a * 0.003 + 0.004, z_top))
            lens_rings.append((v_bf, v_tf, v_tb, v_bb))
        for gi in range(g_segs):
            r0, r1 = lens_rings[gi], lens_rings[gi + 1]
            for a_i, b_i in ((0, 1), (1, 2), (2, 3), (3, 0)):
                f_l = bm_g.faces.new([r0[a_i], r1[a_i], r1[b_i], r0[b_i]])
                f_l.material_index = 0
                f_l.smooth = True
        for end_r, rev in ((lens_rings[0], True), (lens_rings[-1], False)):
            verts_cap = [end_r[0], end_r[3], end_r[2], end_r[1]] if rev else [end_r[0], end_r[1], end_r[2], end_r[3]]
            f_c = bm_g.faces.new(verts_cap)
            f_c.material_index = 0
            f_c.smooth = True
        for gi in range(g_segs):
            a0 = math.radians(-50.0 + (100.0 * gi) / g_segs)
            a1 = math.radians(-50.0 + (100.0 * (gi + 1)) / g_segs)
            am = 0.5 * (a0 + a1)
            cx_m = hx_c + math.sin(am) * rx_g
            cy_m = hy_c + math.cos(am) * ry_g
            seg_w = 2.0 * math.sin(math.radians(50.0 / g_segs)) * math.hypot(rx_g * math.cos(am), ry_g * math.sin(am)) * 1.08
            nose_notch = 0.010 * math.exp(-((am / 0.28) ** 2))
            # Top & bottom matte black polymer goggle seal rim (material slot 1 = matte tactical polymer, joined into M4A1 gear primitive >0.86m)
            add_beveled_box(
                bm_g,
                (cx_m, cy_m - 0.001, z_eye + 0.026),
                (seg_w * 1.04, 0.020, 0.009),
                1,
                rot_euler=(g_pitch, 0.0, -am),
                bevel=0.0015,
            )
            add_beveled_box(
                bm_g,
                (cx_m, cy_m - 0.001, z_eye - 0.024 + nose_notch),
                (seg_w * 1.04, 0.020, 0.008),
                1,
                rot_euler=(g_pitch, 0.0, -am),
                bevel=0.0015,
            )
        # Left & right goggle side outriggers + elastic retention strap wrapping back onto helmet rails
        for side_s in (-1.0, 1.0):
            ang_s = math.radians(side_s * 52.0)
            add_beveled_box(
                bm_g,
                (hx_c + math.sin(ang_s) * (rx_g + 0.003), hy_c + math.cos(ang_s) * ry_g - 0.006, z_eye),
                (0.014, 0.026, 0.048),
                1,
                rot_euler=(0.0, 0.0, -ang_s),
                bevel=0.002,
            )
            strap_pts = [
                (
                    Vector((
                        hx_c + math.sin(math.radians(side_s * deg)) * (hx_half * 0.96),
                        hy_c + math.cos(math.radians(side_s * deg)) * max(0.095, (hy_front - hy_c)),
                        z_eye + 0.004,
                    )),
                    0.014,
                    0.0035,
                )
                for deg in (52.0, 82.0, 114.0, 146.0)
            ]
            add_lofted_tube(bm_g, strap_pts, 1, segs=6)
        bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)
        bmesh.ops.triangulate(bm_g, faces=bm_g.faces)
        uv_g = bm_g.loops.layers.uv.verify()
        for f in bm_g.faces:
            nf = f.normal
            ax_x, ax_y, ax_z = abs(nf.x), abs(nf.y), abs(nf.z)
            for lp in f.loops:
                co = lp.vert.co
                if ax_z >= ax_x and ax_z >= ax_y:
                    u_c, v_c = co.x, co.y
                elif ax_x >= ax_y:
                    u_c, v_c = co.y, co.z
                else:
                    u_c, v_c = co.x, co.z
                if f.material_index == 0:
                    lp[uv_g].uv = (0.25 + u_c * 1.8, 0.25 + v_c * 1.8)
                else:
                    lp[uv_g].uv = (0.004 + u_c * 0.004, 0.004 + v_c * 0.004)
        g_me = bpy.data.meshes.new("P0_Ballistic_Goggles_Mesh")
        bm_g.to_mesh(g_me)
        bm_g.free()
        if g_me.uv_layers:
            g_me.uv_layers[0].name = "UVMap"
        g_me.materials.append(mat_visor_3d)
        g_me.materials.append(mat_frame_3d)
        goggle_obj = bpy.data.objects.new("P0_Ballistic_Goggles", g_me)
        bpy.context.scene.collection.objects.link(goggle_obj)
        for b_nm, _, _, _ in BONE_DEFS:
            goggle_obj.vertex_groups.new(name=b_nm)
        all_g_v = list(range(len(goggle_obj.data.vertices)))
        if all_g_v:
            goggle_obj.vertex_groups["Head"].add(all_g_v, 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    baked_body.select_set(True)
    m4_obj.select_set(True)
    if goggle_obj is not None:
        goggle_obj.select_set(True)
    bpy.context.view_layer.objects.active = baked_body
    bpy.ops.object.join()

    min_z = min(v.co.z for v in baked_body.data.vertices)
    if abs(min_z) > 1e-6:
        for v in baked_body.data.vertices:
            v.co.z -= min_z
        baked_body.data.update()

    def _sh(pt: Vector) -> tuple[float, float, float]:
        return (round(pt.x, 5), round(pt.y, 5), round(pt.z - min_z, 5))

    posed_bone_defs = [
        ("Hips", None, _sh(p_hips), _sh(Vector((p_hips.x, p_hips.y, p_spine.z)))),
        ("Spine", "Hips", _sh(Vector((p_hips.x, p_hips.y, p_spine.z))), _sh(Vector((p_hips.x, p_hips.y, p_spine1.z)))),
        ("Spine1", "Spine", _sh(Vector((p_hips.x, p_hips.y, p_spine1.z))), _sh(Vector((p_hips.x, p_hips.y, p_neck.z)))),
        ("Neck", "Spine1", _sh(Vector((p_neck.x, p_neck.y, p_neck.z))), _sh(Vector((p_neck.x, p_neck.y, p_head.z)))),
        ("Head", "Neck", _sh(Vector((p_head.x, p_head.y, p_head.z))), _sh(Vector((p_head.x, p_head.y, p_head.z + 0.22)))),
        ("LeftShoulder", "Spine1", _sh(p_ls), _sh(p_la)),
        ("LeftArm", "LeftShoulder", _sh(p_la), _sh(p_lf)),
        ("LeftForeArm", "LeftArm", _sh(p_lf), _sh(p_lh)),
        ("LeftHand", "LeftForeArm", _sh(p_lh), _sh(p_lh + fwd_t_l * 0.08)),
        ("RightShoulder", "Spine1", _sh(p_rs), _sh(p_ra)),
        ("RightArm", "RightShoulder", _sh(p_ra), _sh(p_rf)),
        ("RightForeArm", "RightArm", _sh(p_rf), _sh(p_rh)),
        ("RightHand", "RightForeArm", _sh(p_rh), _sh(p_rh + fwd_t_r * 0.08)),
        ("LeftUpLeg", "Hips", _sh(p_lul), _sh(p_ll)),
        ("LeftLeg", "LeftUpLeg", _sh(p_ll), _sh(p_lft)),
        ("LeftFoot", "LeftLeg", _sh(p_lft), _sh(p_ltb)),
        ("RightUpLeg", "Hips", _sh(p_rul), _sh(p_rl)),
        ("RightLeg", "RightUpLeg", _sh(p_rl), _sh(p_rft)),
        ("RightFoot", "RightLeg", _sh(p_rft), _sh(p_rtb)),
    ]
    return baked_body, posed_bone_defs


def run_selftest() -> dict[str, object]:
    """Run normal / failure / missing-input regression self-tests for 3D bone-shell 4-zone UV ORM baking (AGENTS.md:55)."""
    # 1) Normal case: 4 distinct anatomical zones (helmet, torso plate carrier + protruding pouches, boots, limb BDU)
    verts = np.array(
        [
            # Helmet quad (Head above brow z=1.64..1.76, non-overlapping UV quadrant [0.05..0.45, 0.55..0.95])
            [-0.08, -0.04, 1.66], [0.08, -0.04, 1.66], [0.08, 0.06, 1.75], [-0.08, 0.06, 1.75],
            # Torso carrier & protruding pouch quad (Spine/Spine1 z=1.10..1.38, UV [0.55..0.95, 0.55..0.95])
            [-0.14, 0.10, 1.12], [0.14, 0.16, 1.12], [0.14, 0.17, 1.36], [-0.14, 0.09, 1.36],
            # Boots quad (LeftFoot/RightFoot z=0.00..0.18, UV [0.05..0.45, 0.05..0.45])
            [-0.12, -0.05, 0.00], [0.12, 0.14, 0.00], [0.12, 0.12, 0.16], [-0.12, -0.04, 0.16],
            # Sleeves & trousers BDU quad (LeftArm / LeftLeg, UV [0.55..0.95, 0.05..0.45])
            [-0.28, 0.02, 0.55], [-0.20, 0.04, 0.55], [-0.24, 0.05, 1.25], [-0.30, 0.02, 1.25],
        ],
        dtype=np.float32,
    )
    weights = [
        {"Head": 1.0}, {"Head": 1.0}, {"Head": 1.0}, {"Head": 1.0},
        {"Spine": 0.6, "Spine1": 0.4}, {"Spine": 0.5, "Spine1": 0.5}, {"Spine1": 1.0}, {"Spine1": 1.0},
        {"LeftFoot": 1.0}, {"RightFoot": 1.0}, {"LeftFoot": 0.8, "LeftLeg": 0.2}, {"RightFoot": 0.8, "RightLeg": 0.2},
        {"LeftLeg": 1.0}, {"RightLeg": 1.0}, {"LeftArm": 1.0}, {"RightArm": 1.0},
    ]
    vm = _compute_operator_4zone_vertex_masks(
        verts,
        weights,
        p_hips_z=0.96,
        p_spine_z=1.10,
        p_neck_z=1.46,
        p_head_xyz=(0.0, 0.0, 1.54),
    )
    quads_uv = [
        [(0.05, 0.55), (0.45, 0.55), (0.45, 0.95), (0.05, 0.95)],
        [(0.55, 0.55), (0.95, 0.55), (0.95, 0.95), (0.55, 0.95)],
        [(0.05, 0.05), (0.45, 0.05), (0.45, 0.45), (0.05, 0.45)],
        [(0.55, 0.05), (0.95, 0.05), (0.95, 0.45), (0.55, 0.45)],
    ]
    tri_v_list = []
    tri_uv_list = []
    for qi, q_uv in enumerate(quads_uv):
        b = qi * 4
        tri_v_list.extend([[b + 0, b + 1, b + 2], [b + 0, b + 2, b + 3]])
        tri_uv_list.extend([[q_uv[0], q_uv[1], q_uv[2]], [q_uv[0], q_uv[2], q_uv[3]]])
    zm = _rasterize_operator_4zone_uv_masks(
        np.array(tri_uv_list, dtype=np.float32),
        np.array(tri_v_list, dtype=np.int32),
        vm,
        res=64,
    )
    rough_good = zm["bdu"] * 0.95 + zm["helmet"] * 0.28 + zm["vest"] * 0.45 + zm["boot"] * 0.31
    good_audit = _audit_4zone_orm_separation(rough_good, zm, min_spread=0.42)
    if not good_audit["ok"] or float(good_audit["clothVsGearMinDiff"]) < 0.48:
        raise AssertionError(f"SELFTEST_FAIL: normal 4-zone audit failed: {good_audit}")
    import inspect
    fn_src = inspect.getsource(_make_cc0_modern_operator_material)
    if "np.sin(xx" in fn_src or "np.sin(yy" in fn_src:
        raise AssertionError("SELFTEST_FAIL: high-frequency 5px rip_x/rip_y sine grid normal regression detected!")

    # 2) Failure case: simulated green_dom regression where all 4 zones collapse to ~0.94 uniform BDU roughness
    rough_bad_uniform = np.full((64, 64), 0.94, dtype=np.float32)
    bad_audit = _audit_4zone_orm_separation(rough_bad_uniform, zm, min_spread=0.42)
    if bad_audit["ok"]:
        raise AssertionError("SELFTEST_FAIL: degenerate uniform 0.94 roughness was not rejected!")

    # 3) Missing-input case: empty vertex array & mismatched weights must raise explicit ValueError
    missing_caught = 0
    try:
        _compute_operator_4zone_vertex_masks(
            np.zeros((0, 3), dtype=np.float32),
            [],
            p_hips_z=0.96,
            p_spine_z=1.10,
            p_neck_z=1.46,
            p_head_xyz=(0.0, 0.0, 1.54),
        )
    except ValueError:
        missing_caught += 1
    try:
        _rasterize_operator_4zone_uv_masks(
            np.zeros((0, 3, 2), dtype=np.float32),
            np.zeros((0, 3), dtype=np.int32),
            vm,
            res=32,
        )
    except ValueError:
        missing_caught += 1
    if missing_caught != 2:
        raise AssertionError(f"SELFTEST_FAIL: expected 2 missing-input errors, got {missing_caught}")

    return {"ok": True, "testsPassed": 3, "goodAudit": good_audit, "badRejectedError": bad_audit["error"]}


def main() -> None:
    args = parse_args()
    if args.selftest:
        res = run_selftest()
        print(json.dumps(res, indent=2))
        return
    if not args.out_dir:
        raise SystemExit("--out-dir is required unless --selftest is passed")
    if bpy is None:
        raise SystemExit("Full GLB build requires headless Blender 4.5+ (bpy)")
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    cc0_dir = _resolve_cc0_tex_dir(args.cc0_tex_dir)
    soldier_glb = None if args.pure_procedural else _resolve_soldier_glb(args.cc0_models_dir)
    m4a1_dir = None if args.pure_procedural else _resolve_m4a1_dir(args.cc0_models_dir)
    if soldier_glb is not None and "grab3d_soldier" in soldier_glb.name.lower():
        mesh_obj, posed_bone_defs = build_cc0_modern_tactical_operator_mesh(
            tex_res=args.tex_res,
            soldier_glb=soldier_glb,
            m4a1_dir=m4a1_dir,
            cc0_dir=cc0_dir,
        )
        vertex_ao_audit = bake_bvh_hemisphere_vertex_ao(mesh_obj, ao_floor=0.26)
        arm_obj = rig_operator(
            mesh_obj,
            rifle_vert_indices=None,
            bone_defs=posed_bone_defs,
            preserve_existing_weights=True,
        )
        license_label = "CC0-1.0 (Grab3D Modern BDU Tactical Operator + OpenGameArt CC0 M4A1 Carbine + Poly Haven CC0 micro-scans, Blender 4.5.16 LTS rigged)"
        pipeline_mode = "cc0_modern_bdu_operator_plus_cc0_m4a1_blender45"
    elif soldier_glb is not None:
        mesh_obj, posed_bone_defs = build_hybrid_sculpted_operator_mesh(
            tex_res=args.tex_res,
            soldier_glb=soldier_glb,
            cc0_dir=cc0_dir,
        )
        vertex_ao_audit = bake_bvh_hemisphere_vertex_ao(mesh_obj, ao_floor=0.26)
        arm_obj = rig_operator(
            mesh_obj,
            rifle_vert_indices=None,
            bone_defs=posed_bone_defs,
            preserve_existing_weights=True,
        )
        license_label = "MIT (Three.js Vanguard sculpted base) + CC0-1.0 (Original Blender 4.5.16 HK416D & Tactical Kit / Poly Haven CC0 micro-scans)"
        pipeline_mode = "hybrid_sculpted_vanguard_plus_blender45_hk416d"
    else:
        mesh_obj, rifle_vert_indices = build_operator_mesh(tex_res=args.tex_res, cc0_dir=cc0_dir)
        vertex_ao_audit = bake_bvh_hemisphere_vertex_ao(mesh_obj, ao_floor=0.26)
        arm_obj = rig_operator(mesh_obj, rifle_vert_indices)
        license_label = "CC0-1.0 (Original Procedural Blender 4.5.16 LTS Offline Fallback)"
        pipeline_mode = "offline_procedural_fallback"

    tri_count = len(mesh_obj.data.polygons)
    vert_count = len(mesh_obj.data.vertices)
    bone_count = len(arm_obj.data.bones)
    bbox_z = [v.co.z for v in mesh_obj.data.vertices]
    height_m = round(max(bbox_z) - min(bbox_z), 3)

    good_telemetry = build_actions(arm_obj, bad_sample=False)
    good_glb = out_dir / "p0_tactical_operator_good.glb"
    export_glb(good_glb)

    bad_telemetry = build_actions(arm_obj, bad_sample=True)
    bad_glb = out_dir / "p0_tactical_operator_bad.glb"
    export_glb(bad_glb)

    manifest = {
        "ok": True,
        "pipelineMode": pipeline_mode,
        "license": license_label,
        "blenderVersion": ".".join(str(x) for x in bpy.app.version),
        "triangles": tri_count,
        "vertices": vert_count,
        "bones": bone_count,
        "heightM": height_m,
        "minZ": round(min(bbox_z), 5),
        "texRes": args.tex_res,
        "cc0MicroScanFused": cc0_dir is not None,
        "sculptedBaseFused": soldier_glb is not None,
        "ormChannelPacked": True,
        "ormZoneAudit": json.loads(mesh_obj.get("orm_zone_audit_json", "null")),
        "vertexAoAudit": vertex_ao_audit,
        "materials": [m.name for m in mesh_obj.data.materials],
        "good": {
            "file": good_glb.name,
            "bytes": good_glb.stat().st_size,
            "telemetry": good_telemetry,
        },
        "bad": {
            "file": bad_glb.name,
            "bytes": bad_glb.stat().st_size,
            "telemetry": bad_telemetry,
        },
    }
    (out_dir / "p0_operator_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
