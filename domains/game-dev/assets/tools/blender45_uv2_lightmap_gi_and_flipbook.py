#!/usr/bin/env python3
"""Engine-agnostic Blender 4.5 LTS UV2 (TEXCOORD_1) Cycles Lightmap GI, Meandering Splat Terrain & Curl-Eroded VFX Flipbook Baker.

Bridges offline AI/DCC content creation to Three.js (WebGPURenderer + TSL uv(1) / WebGL2 lightMap) today
and Unity 6 / Unreal Engine 5.8 tomorrow via standard glTF 2.0 + PNG textures:
  1. Dual-UV Static World & Meandering S-Curve Canyon Terrain:
     - TEXCOORD_0 (`UVMap`): metric tiled PBR UVs (`> 1.0` span) for crisp 2K close-up texel density.
     - TEXCOORD_1 (`LightmapUV`): non-overlapping padded `[0, 1]` islands for Cycles multi-bounce indirect GI.
     - Neutral diffuse irradiance collector OR `--preserve-color-bleed` AAA Lightmass Hygiene (temporarily
       disconnecting micro `Normal` map links to eliminate bake streaks while clamping `Metallic=0` and
       preserving inter-object BaseColor/Emission indirect bounce with `use_pass_color=False`).
     - Optional `--hdr-max` soft-shoulder HDR irradiance encoding + `height_slope_map.png` (`flipY=false`
       aligned elevation/slope/water-depth texture for 0-DC analytical Beer-Lambert river depth & shore foam).
     - `--sculpt-once` custom-property stamp idempotency guard preventing multi-pass geometry compounding
       (root-cause fix for MOBA-Like R859 `1.42^3 = 2.86x` unguarded in-place sculpt bug).
  2. High-Frequency Curl-Eroded `4x4` Volumetric VFX Flipbook Baker & Sausage-Blob Veto Gate:
     - Divergence-free streamfunction curl advection + multi-octave cellular Worley erosion + directional
       Beer-Lambert self-shadowing (`borderMaxAlpha == 0` across all tile perimeters).
     - `verify_flipbook_wispiness()` objectively vetoes smooth low-frequency Gaussian/value-noise blobs
       (root-cause fix for FPS-LIke R824 `4x4` dark capsule/sausage smoke regression).

Usage:
  python3 domains/game-dev/assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py --selftest
  python3 domains/game-dev/assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py bake-vfx-flipbook --out ./smoke_4x4.png
  python3 domains/game-dev/assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py run-blender-bake --out-dir ./baked_world --indirect-only
  python3 domains/game-dev/assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py run-blender-bake --input-glb ./arch.glb --out-dir ./baked_arch --indirect-only
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

PNG_SIG = b"\x89PNG\r\n\x1a\n"
GLB_MAGIC = 0x46546C67
JSON_CHUNK_TYPE = 0x4E4F534A
BIN_CHUNK_TYPE = 0x004E4942
SCULPT_STAMP_KEY = "a1dbv_sculpt_stamp_v1"


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


# ---------------------------------------------------------------------------
# 1. Zero-Dependency RFC 2083 RGBA8 PNG Codec
# ---------------------------------------------------------------------------

def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag)
    crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def encode_rgba8_png(width: int, height: int, rgba: bytes | bytearray) -> bytes:
    if width <= 0 or height <= 0 or len(rgba) != width * height * 4:
        raise ValueError(f"Invalid RGBA8 buffer length {len(rgba)} for {width}x{height}")
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        row_start = y * stride
        raw.extend(rgba[row_start : row_start + stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    comp = zlib.compress(bytes(raw), level=6)
    return PNG_SIG + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", comp) + _png_chunk(b"IEND", b"")


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_rgba8_png(blob: bytes) -> tuple[int, int, bytearray]:
    if len(blob) < 24 or blob[:8] != PNG_SIG or blob[12:16] != b"IHDR":
        raise ValueError("Invalid PNG header")
    width, height, bit_depth, color_type, comp_m, filt_m, interlace = struct.unpack_from(">IIBBBBB", blob, 16)
    if bit_depth != 8 or color_type not in (2, 6) or comp_m != 0 or filt_m != 0 or interlace != 0:
        raise ValueError(f"Unsupported PNG format bitDepth={bit_depth} colorType={color_type} interlace={interlace}")
    channels = 4 if color_type == 6 else 3
    pos = 8
    idat = bytearray()
    while pos + 8 <= len(blob):
        clen = struct.unpack_from(">I", blob, pos)[0]
        ctype = blob[pos + 4 : pos + 8]
        cdata = blob[pos + 8 : pos + 8 + clen]
        pos += 12 + clen
        if ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    row_bytes = width * channels
    expected = height * (1 + row_bytes)
    if len(raw) < expected:
        raise ValueError(f"Truncated PNG scanlines: {len(raw)} < {expected}")

    recon = bytearray(height * row_bytes)
    src_off = 0
    for y in range(height):
        ftype = raw[src_off]
        src_off += 1
        dst_off = y * row_bytes
        prev_off = (y - 1) * row_bytes
        for i in range(row_bytes):
            x = raw[src_off + i]
            a = recon[dst_off + i - channels] if i >= channels else 0
            b = recon[prev_off + i] if y > 0 else 0
            c = recon[prev_off + i - channels] if (y > 0 and i >= channels) else 0
            if ftype == 0:
                val = x
            elif ftype == 1:
                val = (x + a) & 0xFF
            elif ftype == 2:
                val = (x + b) & 0xFF
            elif ftype == 3:
                val = (x + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                val = (x + _paeth(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unsupported PNG filter {ftype}")
            recon[dst_off + i] = val
        src_off += row_bytes

    if channels == 4:
        return width, height, recon
    rgba = bytearray(width * height * 4)
    for px in range(width * height):
        rgba[px * 4 : px * 4 + 3] = recon[px * 3 : px * 3 + 3]
        rgba[px * 4 + 3] = 255
    return width, height, rgba


# ---------------------------------------------------------------------------
# 2. Procedural Curl-Eroded Volumetric VFX Flipbook Baker & Blob Veto Gate
# ---------------------------------------------------------------------------

def _hash2(ix: int, iy: int, seed: int) -> tuple[float, float]:
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    h1 = ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    n2 = ((n * 2246822519) ^ (n >> 15)) & 0xFFFFFFFF
    h2 = (n2 & 0xFFFF) / 65535.0
    return h1, h2


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _value_noise2(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    v00 = _hash2(ix, iy, seed)[0]
    v10 = _hash2(ix + 1, iy, seed)[0]
    v01 = _hash2(ix, iy + 1, seed)[0]
    v11 = _hash2(ix + 1, iy + 1, seed)[0]
    a = v00 + (v10 - v00) * ux
    b = v01 + (v11 - v01) * ux
    return a + (b - a) * uy


def _worley_f1(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    min_d2 = 4.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx = ix + dx
            cy = iy + dy
            jx, jy = _hash2(cx, cy, seed)
            px = cx + jx
            py = cy + jy
            dd = (px - x) ** 2 + (py - y) ** 2
            if dd < min_d2:
                min_d2 = dd
    return min(1.0, math.sqrt(min_d2))


def _ridged_fbm(x: float, y: float, seed: int, octaves: int = 4) -> float:
    acc = 0.0
    amp = 0.52
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        n = _value_noise2(x * freq, y * freq, seed + i * 31)
        ridge = 1.0 - abs(2.0 * n - 1.0)
        acc += amp * (ridge * ridge)
        norm += amp
        freq *= 2.07
        amp *= 0.52
    return acc / max(1e-6, norm)


def _curl_advect(x: float, y: float, strength: float, seed: int) -> tuple[float, float]:
    eps = 0.045
    psi_x1 = _value_noise2(x + eps, y, seed) + 0.5 * _value_noise2(2.1 * (x + eps), 2.1 * y, seed + 17)
    psi_x0 = _value_noise2(x - eps, y, seed) + 0.5 * _value_noise2(2.1 * (x - eps), 2.1 * y, seed + 17)
    psi_y1 = _value_noise2(x, y + eps, seed) + 0.5 * _value_noise2(2.1 * x, 2.1 * (y + eps), seed + 17)
    psi_y0 = _value_noise2(x, y - eps, seed) + 0.5 * _value_noise2(2.1 * x, 2.1 * (y - eps), seed + 17)
    vx = (psi_y1 - psi_y0) / (2.0 * eps)
    vy = -(psi_x1 - psi_x0) / (2.0 * eps)
    return x + strength * vx, y + strength * vy


def synthesize_curl_smoke_flipbook(
    *,
    grid: int = 4,
    tile_size: int = 128,
    seed: int = 701,
    low_freq_blob_control: bool = False,
) -> bytes:
    """Bake a `grid x grid` RGBA8 volumetric smoke flipbook with divergence-free curl erosion & Beer-Lambert self-shadowing."""
    if grid < 2 or tile_size < 32:
        raise ValueError("grid >= 2 and tile_size >= 32 required")
    total_frames = grid * grid
    sheet_w = grid * tile_size
    sheet_h = grid * tile_size
    rgba = bytearray(sheet_w * sheet_h * 4)

    sun_dx, sun_dy = 0.60, -0.80  # Upper-right incoming golden sun in image space (y down)

    for frame_idx in range(total_frames):
        t = frame_idx / max(1, total_frames - 1)
        row = frame_idx // grid
        col = frame_idx % grid
        ox = col * tile_size
        oy = row * tile_size

        radius = 0.27 + 0.44 * (t ** 0.62)
        buoyancy_y = -0.09 * t
        advect_amt = 0.16 + 0.36 * t
        erode_amt = 0.26 + 0.52 * t
        life_gain = (1.0 - 0.58 * (t ** 1.35))

        density = [0.0] * (tile_size * tile_size)

        for py in range(tile_size):
            ny = (py + 0.5) / tile_size * 2.0 - 1.0
            for px in range(tile_size):
                nx = (px + 0.5) / tile_size * 2.0 - 1.0
                # Guarantee strict zero alpha on outer perimeter so quad borders never clip
                r_border = max(abs(nx), abs(ny))
                if r_border >= 0.94:
                    continue
                border_mask = 1.0 - _smoothstep(0.76, 0.94, math.hypot(nx, ny))
                if border_mask <= 1e-4:
                    continue

                sx = nx
                sy = ny - buoyancy_y
                dist = math.hypot(sx, sy)

                if low_freq_blob_control:
                    # Reproduces FPS-LIke R824 RULED_OUT failure: smooth low-frequency blob
                    lf = _value_noise2(sx * 1.6 + 2.0, sy * 1.6 + 2.0, seed)
                    base = (1.0 - _smoothstep(0.0, radius * 1.08, dist)) * (0.72 + 0.28 * lf)
                    d = max(0.0, min(1.0, base * border_mask * life_gain))
                else:
                    # Multi-step curl advection + multi-scale Worley/FBM wispy erosion
                    ax, ay = _curl_advect(sx * 2.4 + t * 0.7, sy * 2.4 - t * 0.9, advect_amt, seed)
                    ax2, ay2 = _curl_advect(ax * 1.85, ay * 1.85, advect_amt * 0.55, seed + 97)
                    ring_shell = 1.0 - _smoothstep(radius * 0.22, radius * 1.12, dist)
                    vortex_lobes = 0.58 + 0.42 * _ridged_fbm(ax * 1.45, ay * 1.45, seed + 13, octaves=4)
                    worley_hi = _worley_f1(ax2 * 3.1, ay2 * 3.1, seed + 53)
                    wispy_detail = _ridged_fbm(ax2 * 3.9, ay2 * 3.9, seed + 211, octaves=3)
                    raw_d = ring_shell * vortex_lobes - erode_amt * (0.58 * worley_hi + 0.42 * (1.0 - wispy_detail))
                    # Carve internal turbulent voids in mid/late dissipation frames
                    core_hole = 0.34 * _smoothstep(0.25, 0.95, t) * (1.0 - _smoothstep(0.0, radius * 0.46, dist)) * worley_hi
                    d = _smoothstep(0.03, 0.44, raw_d - core_hole) * (0.62 + 0.38 * wispy_detail) * border_mask * life_gain
                density[py * tile_size + px] = max(0.0, min(1.0, d))

        # Directional Beer-Lambert self-shadowing pass
        step_px = max(1.0, tile_size * 0.035)
        for py in range(tile_size):
            for px in range(tile_size):
                d = density[py * tile_size + px]
                if d <= 1e-4:
                    continue
                tau = 0.0
                for s in range(1, 6):
                    qx = int(round(px + sun_dx * step_px * s))
                    qy = int(round(py + sun_dy * step_px * s))
                    if 0 <= qx < tile_size and 0 <= qy < tile_size:
                        tau += density[qy * tile_size + qx] * 0.42
                trans = math.exp(-1.65 * tau)
                # Warm golden rim/crown vs cool slate-charcoal occluded core (never flat white or pitch-black)
                r_lin = 0.14 + 0.68 * trans
                g_lin = 0.15 + 0.61 * trans
                b_lin = 0.17 + 0.52 * trans
                r_srgb = int(max(0, min(255, round((r_lin ** (1.0 / 2.2)) * 255.0))))
                g_srgb = int(max(0, min(255, round((g_lin ** (1.0 / 2.2)) * 255.0))))
                b_srgb = int(max(0, min(255, round((b_lin ** (1.0 / 2.2)) * 255.0))))
                a_u8 = int(max(0, min(255, round(d * 242.0))))
                dst = ((oy + py) * sheet_w + (ox + px)) * 4
                rgba[dst] = r_srgb
                rgba[dst + 1] = g_srgb
                rgba[dst + 2] = b_srgb
                rgba[dst + 3] = a_u8

    return encode_rgba8_png(sheet_w, sheet_h, rgba)


def verify_flipbook_wispiness(png_blob: bytes, *, grid: int = 4) -> dict[str, object]:
    """Audit a `grid x grid` RGBA flipbook for tile-border leaks, temporal dissipation & high-frequency wispiness."""
    w, h, rgba = decode_rgba8_png(png_blob)
    issues: list[str] = []
    if w != h or (w % grid) != 0:
        return {"ok": False, "issues": [f"INVALID_FLIPBOOK_DIMENSIONS:{w}x{h}_grid={grid}"]}
    tile = w // grid
    border_max_alpha = 0
    frame_means: list[float] = []
    wispiness_scores: list[float] = []

    for f_idx in range(grid * grid):
        ox = (f_idx % grid) * tile
        oy = (f_idx // grid) * tile
        alpha_sum = 0.0
        active_px = 0
        grad_sum = 0.0

        for ty in range(tile):
            for tx in range(tile):
                a = rgba[((oy + ty) * w + (ox + tx)) * 4 + 3]
                if tx == 0 or ty == 0 or tx == tile - 1 or ty == tile - 1:
                    if a > border_max_alpha:
                        border_max_alpha = a
                alpha_sum += a / 255.0
                if a >= 12:
                    active_px += 1
                    if 1 <= tx < tile - 1 and 1 <= ty < tile - 1:
                        ax0 = rgba[((oy + ty) * w + (ox + tx - 1)) * 4 + 3] / 255.0
                        ax1 = rgba[((oy + ty) * w + (ox + tx + 1)) * 4 + 3] / 255.0
                        ay0 = rgba[((oy + ty - 1) * w + (ox + tx)) * 4 + 3] / 255.0
                        ay1 = rgba[((oy + ty + 1) * w + (ox + tx)) * 4 + 3] / 255.0
                        ac = a / 255.0
                        lap = abs(ax0 + ax1 + ay0 + ay1 - 4.0 * ac)
                        grad = math.hypot(ax1 - ax0, ay1 - ay0) * 0.5
                        grad_sum += 0.55 * grad + 0.45 * lap

        frame_means.append(alpha_sum / (tile * tile))
        if active_px >= 24:
            # Normalize by tile linear scale so wispiness metric is resolution-consistent across 64..256px tiles
            scale_norm = tile / 64.0
            wispiness_scores.append((grad_sum / active_px) * math.sqrt(scale_norm))

    if border_max_alpha > 2:
        issues.append(f"FLIPBOOK_TILE_BORDER_CLIP_LEAK:maxBorderAlpha={border_max_alpha}")
    if len(frame_means) >= 4 and frame_means[1] <= frame_means[-1]:
        issues.append("FLIPBOOK_NO_TEMPORAL_DISSIPATION")
    mean_wispiness = sum(wispiness_scores) / max(1, len(wispiness_scores))
    if mean_wispiness < 0.085:
        issues.append(f"LOW_FREQ_SAUSAGE_BLOB_VETO:wispiness={mean_wispiness:.4f}<0.085")

    return {
        "ok": len(issues) == 0,
        "width": w,
        "height": h,
        "grid": grid,
        "tileSize": tile,
        "borderMaxAlpha": border_max_alpha,
        "earlyMeanAlpha": round(frame_means[1], 5) if len(frame_means) > 1 else 0.0,
        "lateMeanAlpha": round(frame_means[-1], 5) if frame_means else 0.0,
        "wispinessIndex": round(mean_wispiness, 4),
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# 2B. Engine-Agnostic Offline 2D Potential-Flow River Flowmap & Obstacle-Wake Baker
#     (Eliminates analytical sin*cos swimming-pool lane stripes & vertical-wall white foam seams)
# ---------------------------------------------------------------------------

def _flow_smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 <= e0:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def _bilinear_sample_grid(grid: list[float], gw: int, gh: int, u: float, v: float) -> float:
    fx = max(0.0, min(float(gw - 1), u * gw - 0.5))
    fy = max(0.0, min(float(gh - 1), v * gh - 0.5))
    x0 = int(math.floor(fx))
    y0 = int(math.floor(fy))
    x1 = min(gw - 1, x0 + 1)
    y1 = min(gh - 1, y0 + 1)
    tx = fx - x0
    ty = fy - y0
    v00 = grid[y0 * gw + x0]
    v10 = grid[y0 * gw + x1]
    v01 = grid[y1 * gw + x0]
    v11 = grid[y1 * gw + x1]
    return (v00 * (1.0 - tx) + v10 * tx) * (1.0 - ty) + (v01 * (1.0 - tx) + v11 * tx) * ty


def synthesize_river_flow_wake_map(
    height_slope_png_blob: bytes,
    *,
    flow_dir: tuple[float, float] = (0.0, 1.0),
    obstacles: list[tuple[float, float, float]] | None = None,
    seed: int = 929,
    upscale: int = 1,
) -> bytes:
    """Bake an engine-agnostic RGBA8 river flow & wake map aligned 1:1 (`flipY=false`) with `height_slope_map.png`.

    Supports `upscale=1..4` (e.g., `512px` terrain heightmap -> `1024px/2048px` `7..14 cm/texel` flow/wake map)
    so sub-meter river boulders resolve sharp V-shaped Karman-vortex wakes instead of `28 cm/texel` blurred decals.

    Channel contract (compatible with Three.js WebGPU/TSL dual-phase advection, Unity 6 URP Water & UE 5.8 SingleLayerWater):
      - R, G: normalized 2D velocity `(vx, vy)` in `[-1, +1]` encoded as `round(128 + v * 127)` (`128, 128` on dry land).
      - B: downstream obstacle Karman-vortex wake turbulence `[0..255]` behind bridge piers & submerged boulders.
      - A: slope-gated shallow-shoal riffle foam mask `[0..255]` (strictly suppressed to `0` on steep/vertical abutment walls).
    """
    if not isinstance(upscale, int) or upscale < 1 or upscale > 4:
        raise ValueError(f"upscale must be an integer in 1..4, got {upscale}")
    hw, hh, hs = decode_rgba8_png(height_slope_png_blob)
    fx, fy = float(flow_dir[0]), float(flow_dir[1])
    flen = math.hypot(fx, fy)
    if flen < 1e-6:
        raise ValueError(f"flow_dir must be non-zero, got {flow_dir}")
    fx /= flen
    fy /= flen
    tx_perp, ty_perp = -fy, fx
    obs_list = list(obstacles or [])

    raw_depth = [hs[(i * 4) + 2] / 255.0 for i in range(hw * hh)]
    raw_slope = [hs[(i * 4) + 1] / 255.0 for i in range(hw * hh)]
    w = hw * upscale
    h = hh * upscale
    if upscale == 1:
        depth = raw_depth
        slope = raw_slope
    else:
        depth = [0.0] * (w * h)
        slope = [0.0] * (w * h)
        for yy in range(h):
            uv_v = (yy + 0.5) / float(h)
            row_o = yy * w
            for xx in range(w):
                uv_u = (xx + 0.5) / float(w)
                depth[row_o + xx] = _bilinear_sample_grid(raw_depth, hw, hh, uv_u, uv_v)
                slope[row_o + xx] = _bilinear_sample_grid(raw_slope, hw, hh, uv_u, uv_v)

    # Box-smoothed depth field for clean shoreline tangent steering without single-texel staircasing
    smooth_d = [0.0] * (w * h)
    for y in range(h):
        y0, y1 = max(0, y - 2), min(h - 1, y + 2)
        for x in range(w):
            x0, x1 = max(0, x - 2), min(w - 1, x + 2)
            acc = 0.0
            cnt = 0
            for yy in range(y0, y1 + 1):
                row_off = yy * w
                for xx in range(x0, x1 + 1):
                    acc += depth[row_off + xx]
                    cnt += 1
            smooth_d[y * w + x] = acc / max(1, cnt)

    # Estimate per-row wet channel fraction for Bernoulli narrowing acceleration through bridge arches/gorges
    row_wet_frac = [0.35] * h
    for y in range(h):
        wet_cnt = sum(1 for x in range(w) if depth[y * w + x] > 0.015)
        row_wet_frac[y] = max(0.08, wet_cnt / float(w))
    mean_wet_frac = max(0.10, sum(row_wet_frac) / max(1, len(row_wet_frac)))

    out = bytearray(w * h * 4)
    for y in range(h):
        u_y = (y + 0.5) / float(h)
        bernoulli_boost = max(0.78, min(1.35, (mean_wet_frac / row_wet_frac[y]) ** 0.35))
        for x in range(w):
            idx = y * w + x
            d = depth[idx]
            sl = slope[idx]
            dst = idx * 4
            if d <= 0.004:
                out[dst] = 128
                out[dst + 1] = 128
                out[dst + 2] = 0
                out[dst + 3] = 0
                continue

            u_x = (x + 0.5) / float(w)
            # 1) Shoreline tangent deflection from smoothed depth gradient (zero flow into dry banks!)
            xm = max(0, x - 2)
            xp = min(w - 1, x + 2)
            ym = max(0, y - 2)
            yp = min(h - 1, y + 2)
            gdx = (smooth_d[y * w + xp] - smooth_d[y * w + xm]) * 0.5
            gdy = (smooth_d[yp * w + x] - smooth_d[ym * w + x]) * 0.5
            glen = math.hypot(gdx, gdy)

            speed = bernoulli_boost * (0.42 + 0.52 * _flow_smoothstep(0.02, 0.45, d))
            vx = fx * speed
            vy = fy * speed
            if glen > 1e-4:
                # Outward normal towards shallower bank = (-gdx, -gdy)/glen
                nx_b, ny_b = -gdx / glen, -gdy / glen
                into_bank = vx * nx_b + vy * ny_b
                shore_prox = 1.0 - _flow_smoothstep(0.04, 0.42, d)
                # Remove normal component into bank and add gentle S-bend secondary helical curl
                if into_bank > 0.0:
                    vx -= into_bank * nx_b * (0.92 * shore_prox + 0.25)
                    vy -= into_bank * ny_b * (0.92 * shore_prox + 0.25)
                tang_x, tang_y = -ny_b, nx_b
                if tang_x * fx + tang_y * fy < 0.0:
                    tang_x, tang_y = -tang_x, -tang_y
                vx = vx * (1.0 - 0.55 * shore_prox) + tang_x * speed * (0.55 * shore_prox)
                vy = vy * (1.0 - 0.55 * shore_prox) + tang_y * speed * (0.55 * shore_prox)

            # 2) Potential-flow cylinder dipole around bridge piers / boulders + downstream Karman vortex wake
            wake = 0.0
            inside_solid_obs = False
            for o_idx, (ou, ov, orad) in enumerate(obs_list):
                rad = max(0.004, float(orad))
                dx = u_x - float(ou)
                dy = u_y - float(ov)
                r2 = dx * dx + dy * dy
                r = math.sqrt(r2)
                if r <= rad * 0.92:
                    inside_solid_obs = True
                    break
                # Inviscid 2D dipole deflection: u_dipole = -U * (R^2 / r^2) * (2 cos(theta) e_r - U_hat)
                ratio2 = min(0.88, (rad * rad) / max(1e-6, r2))
                er_x, er_y = dx / max(1e-5, r), dy / max(1e-5, r)
                udot_r = fx * er_x + fy * er_y
                vx += speed * ratio2 * (fx - 2.0 * udot_r * er_x) * 1.15
                vy += speed * ratio2 * (fy - 2.0 * udot_r * er_y) * 1.15

                # Downstream advected V-wake envelope behind obstacle
                s_down = dx * fx + dy * fy
                s_lat = dx * tx_perp + dy * ty_perp
                if s_down > -rad * 0.25:
                    s_pos = max(0.0, s_down)
                    wake_half_w = rad * (1.05 + 1.85 * math.sqrt(s_pos / max(0.005, rad * 3.5)))
                    lat_env = math.exp(-((s_lat / max(1e-4, wake_half_w)) ** 2) * 1.65)
                    long_decay = math.exp(-s_pos / max(0.02, rad * 8.5)) * _flow_smoothstep(-rad * 0.25, rad * 0.65, s_down)
                    shed = 0.58 + 0.42 * _ridged_fbm(u_x * 26.0 + o_idx * 3.7, u_y * 26.0 - s_pos * 18.0, seed + 17, octaves=3)
                    wake = max(wake, lat_env * long_decay * shed)

            if inside_solid_obs:
                out[dst] = 128
                out[dst + 1] = 128
                out[dst + 2] = 0
                out[dst + 3] = 0
                continue

            # Add subtle natural non-periodic turbulent curl perturbation (breaks rigid parallel lane lines!)
            curl_e = 0.015
            p_xp = _ridged_fbm((u_x + curl_e) * 7.5, u_y * 7.5, seed, octaves=3)
            p_xm = _ridged_fbm((u_x - curl_e) * 7.5, u_y * 7.5, seed, octaves=3)
            p_yp = _ridged_fbm(u_x * 7.5, (u_y + curl_e) * 7.5, seed, octaves=3)
            p_ym = _ridged_fbm(u_x * 7.5, (u_y - curl_e) * 7.5, seed, octaves=3)
            curl_vx = (p_yp - p_ym) / (2.0 * curl_e) * 0.045
            curl_vy = -(p_xp - p_xm) / (2.0 * curl_e) * 0.045
            vx += curl_vx
            vy += curl_vy

            vmag = math.hypot(vx, vy)
            if vmag > 0.98:
                vx = (vx / vmag) * 0.98
                vy = (vy / vmag) * 0.98

            # 3) Slope-gated shallow-shoal riffle foam mask (ZERO white ruler seam on steep vertical abutment walls!)
            gentle_shoal_gate = 1.0 - _flow_smoothstep(0.36, 0.56, sl)
            shoal_depth_band = _flow_smoothstep(0.010, 0.045, d) * (1.0 - _flow_smoothstep(0.11, 0.28, d))
            cell_breakup = _flow_smoothstep(
                0.46,
                0.82,
                _ridged_fbm(u_x * 19.0 + vx * 0.8, u_y * 19.0 + vy * 0.8, seed + 53, octaves=4),
            )
            riffle = min(1.0, shoal_depth_band * gentle_shoal_gate * cell_breakup * 0.92 + wake * 0.62 * cell_breakup)

            out[dst] = max(1, min(254, int(round(128.0 + vx * 127.0))))
            out[dst + 1] = max(1, min(254, int(round(128.0 + vy * 127.0))))
            out[dst + 2] = max(0, min(255, int(round(min(1.0, wake) * 255.0))))
            out[dst + 3] = max(0, min(255, int(round(min(1.0, riffle) * 255.0))))

    return encode_rgba8_png(w, h, out)


def verify_river_flow_wake_map(flow_png_blob: bytes, height_slope_png_blob: bytes) -> dict[str, object]:
    """Audit an offline river flow/wake PNG against `height_slope_map.png` (supports 1x..4x integer upscale)."""
    fw, fh, frgba = decode_rgba8_png(flow_png_blob)
    hw, hh, hrgba = decode_rgba8_png(height_slope_png_blob)
    if fw % hw != 0 or fh % hh != 0 or (fw // hw) != (fh // hh) or not (1 <= (fw // hw) <= 4):
        return {"ok": False, "issues": [f"FLOWMAP_DIMENSION_MISMATCH:{fw}x{fh}!={hw}x{hh}*(1..4)"]}
    up_k = fw // hw
    raw_d = [hrgba[idx_h * 4 + 2] / 255.0 for idx_h in range(hw * hh)]
    raw_s = [hrgba[idx_h * 4 + 1] / 255.0 for idx_h in range(hw * hh)]

    issues: list[str] = []
    dry_max_dev = 0
    wet_angles: list[float] = []
    wake_peak = 0.0
    steep_wall_foam_vals: list[float] = []
    gentle_shoal_foam_peak = 0.0

    for i in range(fw * fh):
        o = i * 4
        if up_k == 1:
            sl = raw_s[i]
            d = raw_d[i]
        else:
            yy_f, xx_f = divmod(i, fw)
            uv_u = (xx_f + 0.5) / float(fw)
            uv_v = (yy_f + 0.5) / float(fh)
            sl = _bilinear_sample_grid(raw_s, hw, hh, uv_u, uv_v)
            d = _bilinear_sample_grid(raw_d, hw, hh, uv_u, uv_v)
        r_u8, g_u8, b_u8, a_u8 = frgba[o], frgba[o + 1], frgba[o + 2], frgba[o + 3]
        if d <= (0.004 if up_k == 1 else 0.001):
            dry_max_dev = max(dry_max_dev, abs(r_u8 - 128), abs(g_u8 - 128))
        else:
            vx = (r_u8 - 128.0) / 127.0
            vy = (g_u8 - 128.0) / 127.0
            sp = math.hypot(vx, vy)
            if sp >= 0.08:
                wet_angles.append(math.atan2(vy, vx))
            wake_peak = max(wake_peak, b_u8 / 255.0)
            foam_v = a_u8 / 255.0
            if d <= 0.12 and sl >= 0.62:
                steep_wall_foam_vals.append(foam_v)
            elif 0.015 <= d <= 0.24 and sl <= 0.34:
                gentle_shoal_foam_peak = max(gentle_shoal_foam_peak, foam_v)

    if dry_max_dev > 2:
        issues.append(f"DRY_BANK_FLOW_LEAK:maxDev={dry_max_dev}>2")
    if len(wet_angles) < 16:
        issues.append(f"INSUFFICIENT_WET_FLOW_PIXELS:{len(wet_angles)}")
        angle_std_deg = 0.0
    else:
        sin_m = sum(math.sin(a) for a in wet_angles) / len(wet_angles)
        cos_m = sum(math.cos(a) for a in wet_angles) / len(wet_angles)
        mean_a = math.atan2(sin_m, cos_m)
        var_a = sum((((a - mean_a + math.pi) % (2.0 * math.pi)) - math.pi) ** 2 for a in wet_angles) / len(wet_angles)
        angle_std_deg = math.degrees(math.sqrt(var_a))
        if angle_std_deg < 3.5:
            issues.append(f"UNIFORM_SWIMMING_POOL_FLOW_VETO:angleStdDeg={angle_std_deg:.2f}<3.5")

    steep_foam_mean = sum(steep_wall_foam_vals) / max(1, len(steep_wall_foam_vals))
    if steep_wall_foam_vals and steep_foam_mean > 0.04:
        issues.append(f"STEEP_WALL_FOAM_SEAM_VETO:meanFoam={steep_foam_mean:.4f}>0.04")

    return {
        "ok": len(issues) == 0,
        "width": fw,
        "height": fh,
        "wetFlowPixels": len(wet_angles),
        "dryMaxVelocityDev": dry_max_dev,
        "flowAngleStdDeg": round(angle_std_deg, 2),
        "wakePeak": round(wake_peak, 4),
        "steepWallMeanFoam": round(steep_foam_mean, 4),
        "gentleShoalFoamPeak": round(gentle_shoal_foam_peak, 4),
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# 3. Sculpt-Once Idempotency & Binary GLB UV2 (TEXCOORD_1) Inspector
# ---------------------------------------------------------------------------

def compute_adaptive_uv2_island_margin(bake_res: int, total_faces: int) -> float:
    """Compute UV2 smart_project island_margin preventing p50=0 black bakes on dense/Draco-split architecture.
    Verified against FPS-LIke R834 (138k-vert 5-object courtyard_arches_v2.glb: margin >= 0.012 collapses islands to 0px).
    """
    if bake_res < 32 or total_faces < 0:
        raise ValueError(f"Invalid bake_res={bake_res} or total_faces={total_faces}")
    texel_pad = 2.0 / float(bake_res)
    if total_faces >= 1500:
        return round(max(0.0015, min(0.0025, texel_pad * 0.55)), 5)
    return round(max(0.002, min(0.008, texel_pad * 2.0)), 5)


def apply_sculpt_stamp_state(
    meta: dict[str, int],
    *,
    base_scale: float = 1.0,
    factor: float = 1.32,
    sculpt_once: bool = False,
    undo_compounded_passes: int = 0,
    external_world_arch: bool = False,
) -> dict[str, object]:
    """Pure-function contract backing `--sculpt-once` / `--undo-compounded-passes` (MOBA-Like R859 + FPS-LIke R834 guard)."""
    current_stamp = int(meta.get(SCULPT_STAMP_KEY, 0))
    if undo_compounded_passes > 0:
        corrected = base_scale / (factor ** undo_compounded_passes)
        meta[SCULPT_STAMP_KEY] = 1
        return {"applied": True, "mode": "undo_compounded", "newScale": corrected, "stamp": 1}
    if external_world_arch:
        return {
            "applied": False,
            "mode": "skipped_external_world_arch",
            "newScale": base_scale,
            "stamp": current_stamp,
        }
    if not sculpt_once:
        return {"applied": False, "mode": "bake_only_no_sculpt", "newScale": base_scale, "stamp": current_stamp}
    if current_stamp >= 1:
        return {"applied": False, "mode": "skipped_already_stamped", "newScale": base_scale, "stamp": current_stamp}
    meta[SCULPT_STAMP_KEY] = 1
    return {"applied": True, "mode": "sculpted_once", "newScale": base_scale * factor, "stamp": 1}


def _read_accessor_floats(gltf: dict, bin_blob: bytes, acc_idx: int) -> tuple[int, list[tuple[float, ...]]]:
    acc = gltf["accessors"][acc_idx]
    comp_type = int(acc["componentType"])
    normalized = bool(acc.get("normalized", False))
    comp_specs: dict[int, tuple[str, int, float]] = {
        5126: ("f", 4, 1.0),
        5123: ("H", 2, 65535.0 if normalized else 1.0),
        5122: ("h", 2, 32767.0 if normalized else 1.0),
        5121: ("B", 1, 255.0 if normalized else 1.0),
        5120: ("b", 1, 127.0 if normalized else 1.0),
    }
    if comp_type not in comp_specs:
        raise ValueError(f"Unsupported glTF accessor componentType {comp_type}")
    c_code, c_bytes, denom = comp_specs[comp_type]
    type_counts = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    n_comp = type_counts[acc["type"]]
    count = int(acc["count"])
    bv = gltf["bufferViews"][acc["bufferView"]]
    base_off = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride", n_comp * c_bytes))
    fmt = "<" + (c_code * n_comp)
    out: list[tuple[float, ...]] = []
    for i in range(count):
        off = base_off + i * stride
        raw_vals = struct.unpack_from(fmt, bin_blob, off)
        if comp_type == 5126 or denom == 1.0:
            out.append(tuple(float(v) for v in raw_vals))
        else:
            out.append(tuple(max(-1.0, float(v) / denom) for v in raw_vals))
    return n_comp, out


def plan_lightmass_hygiene_state(materials_spec: list[dict[str, object]]) -> dict[str, object]:
    """Pure-function AAA Lightmass Hygiene planner:
    Disconnect micro Normal links (eliminating Cycles DIFFUSE GI normal-map streaks) and clamp Metallic->0.0
    (eliminating 1-Metallic blackening) while keeping BaseColor & Emission intact for inter-object colored bounce,
    then verify exact post-bake restoration snapshot.
    """
    bake_state: list[dict[str, object]] = []
    restore_tokens: list[dict[str, object]] = []
    disconnected_normals = 0
    clamped_metallics = 0
    for idx, mat in enumerate(materials_spec):
        name = str(mat.get("name", f"mat_{idx}"))
        has_normal = bool(mat.get("normalLinked", False))
        has_metal_link = bool(mat.get("metallicLinked", False))
        orig_metal = float(mat.get("metallic", 0.0))
        if not math.isfinite(orig_metal) or orig_metal < 0.0 or orig_metal > 1.0:
            raise ValueError(f"Invalid metallic value {orig_metal} on material {name}")
        if has_normal:
            disconnected_normals += 1
        if has_metal_link or orig_metal > 1e-4:
            clamped_metallics += 1
        bake_state.append({
            "name": name,
            "baseColor": mat.get("baseColor", (0.8, 0.8, 0.8)),
            "emissionStrength": float(mat.get("emissionStrength", 0.0)),
            "normalLinked": False,
            "metallicLinked": False,
            "metallic": 0.0,
        })
        restore_tokens.append({
            "name": name,
            "normalLinked": has_normal,
            "metallicLinked": has_metal_link,
            "metallic": orig_metal,
        })
    return {
        "disconnectedNormals": disconnected_normals,
        "clampedMetallics": clamped_metallics,
        "bakeState": bake_state,
        "restoreState": restore_tokens,
    }


def encode_hdr_irradiance_rgba8(linear_rgba_floats: list[float], *, max_hdr: float = 3.0) -> bytearray:
    """Encode linear HDR irradiance [0, max_hdr] with gamma 1/2.2 into RGBA8 for smooth 8-bit shadow precision."""
    if max_hdr <= 0.0 or not math.isfinite(max_hdr):
        raise ValueError(f"max_hdr must be finite > 0, got {max_hdr}")
    if len(linear_rgba_floats) % 4 != 0:
        raise ValueError("linear_rgba_floats length must be a multiple of 4")
    inv_gamma = 1.0 / 2.2
    out = bytearray(len(linear_rgba_floats))
    for i in range(0, len(linear_rgba_floats), 4):
        for c in range(3):
            raw = linear_rgba_floats[i + c]
            safe = raw if (math.isfinite(raw) and raw > 0.0) else 0.0
            norm = min(1.0, safe / max_hdr)
            out[i + c] = max(0, min(255, int(round((norm ** inv_gamma) * 255.0))))
        out[i + 3] = 255
    return out


def _count_glb_triangles_and_verts(glb_path: Path) -> tuple[int, int]:
    """Fast zero-dependency glTF 2.0 binary parser returning `(triangles, vertices)` across all primitives (including Draco)."""
    blob = glb_path.read_bytes()
    if len(blob) < 20:
        raise ValueError(f"Truncated GLB: {glb_path.name}")
    magic, version, total_len = struct.unpack_from("<III", blob, 0)
    if magic != GLB_MAGIC or version != 2 or total_len > len(blob):
        raise ValueError(f"Invalid GLB header: {glb_path.name}")
    pos = 12
    gltf: dict | None = None
    while pos + 8 <= total_len:
        clen, ctype = struct.unpack_from("<II", blob, pos)
        cdata = blob[pos + 8 : pos + 8 + clen]
        pos += 8 + clen
        if ctype == JSON_CHUNK_TYPE:
            gltf = json.loads(cdata.decode("utf-8"))
            break
    if not gltf:
        raise ValueError(f"Missing JSON chunk: {glb_path.name}")
    accessors = gltf.get("accessors") or []
    tris = 0
    verts = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes") or {}
            v_cnt = 0
            if "POSITION" in attrs and int(attrs["POSITION"]) < len(accessors):
                v_cnt = int(accessors[int(attrs["POSITION"])].get("count", 0))
            verts += v_cnt
            if "indices" in prim and int(prim["indices"]) < len(accessors):
                tris += int(accessors[int(prim["indices"])].get("count", 0)) // 3
            else:
                tris += v_cnt // 3
    return tris, verts


def audit_scene_prop_lod_budget(
    manifest_path: Path,
    *,
    cameras_xz: list[tuple[float, float]] | None = None,
    multipass_count: int = 4,
    lod1_dist_m: float = 14.5,
    lod1_scale_max: float = 0.64,
    heavy_scatter_tri_thresh: int = 6000,
    tree_lod1_dist_m: float = 25.0,
    heavy_tree_tri_thresh: int = 38_000,
    max_wasted_multipass_tris: int = 12_000_000,
    max_single_uv2_bake_verts: int = 450_000,
) -> dict[str, object]:
    """Audit engine-agnostic `scene_manifest.json` + `.glb` package for distant/sub-meter LOD0 scatter/tree waste & UV2 island starvation.

    Codifies three live RTX 5070 WebGPU+Cycles empirical laws (R930-R933):
      1. Distant (`> lod1_dist_m`) or small (`scale < lod1_scale_max`) scatter rocks/foliage bound to `>6k`-tri LOD0 meshes
         silently burn 50M-70M triangles across 4-pass (`Shadow + Opaque + PlanarReflector + Main`) rendering.
      2. Distant (`> tree_lod1_dist_m`) woodland trees bound to dense `>=38k`-tri closeup `LOD0` canopies (e.g. R933 Pass 38b
         `leaf_stride=6` across 318 ridge trees: `176.9M` tris / `51.2 FPS` vs `tree_*_lod1` `114.7M` tris / `66.7-71.4 FPS`)
         must route to `*_lod1.glb` (`~65%` canopy thinning) to hold `>=60 FPS`.
      3. Packing `>450k` glTF split vertices of subdivided stone sub-blocks (e.g. R931 Pass 37 `1.52M` verts) into a single
         `2048x2048` Smart-UV `TEXCOORD_1` receiver starves UV2 islands and creates black soffit striping.
    """
    if not manifest_path.is_file():
        return {"ok": False, "issues": [f"MISSING_MANIFEST:{manifest_path.name}"]}
    if multipass_count < 1:
        raise ValueError(f"multipass_count must be >= 1, got {multipass_count}")

    base_dir = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cams = list(cameras_xz or [(16.2, 17.8), (6.8, 11.2)])
    issues: list[str] = []

    # 1. Check static UV2 lightmap receivers for Smart-UV island starvation vertex overload
    files_map = manifest.get("files") or {}
    static_uv2_verts: dict[str, int] = {}
    for gk in ("terrainGlb", "bridgeGlb", "fortGlb"):
        rel_g = files_map.get(gk)
        if isinstance(rel_g, str) and (base_dir / rel_g).is_file():
            _, v_c = _count_glb_triangles_and_verts(base_dir / rel_g)
            static_uv2_verts[rel_g] = v_c
            if max_single_uv2_bake_verts > 0 and v_c > max_single_uv2_bake_verts:
                issues.append(f"UV2_SINGLE_ATLAS_ISLAND_STARVATION_RISK:{rel_g}:{v_c}>{max_single_uv2_bake_verts}")

    # 2. Measure per-prefab triangle counts and distant/small LOD0 scatter & distant dense-tree waste
    prefab_cache: dict[str, tuple[int, int]] = {}
    total_single_pass_tris = 0
    wasted_single_pass_tris = 0
    wasted_tree_single_pass_tris = 0
    distant_heavy_instances = 0
    distant_heavy_tree_instances = 0
    foreground_faceted_lod1_instances = 0

    for inst in manifest.get("props") or []:
        rel = str(inst.get("file", ""))
        if not rel:
            continue
        if rel not in prefab_cache:
            gp = base_dir / rel
            if not gp.is_file():
                issues.append(f"MISSING_PROP_GLB:{rel}")
                prefab_cache[rel] = (0, 0)
            else:
                prefab_cache[rel] = _count_glb_triangles_and_verts(gp)
        p_tris, _ = prefab_cache[rel]
        total_single_pass_tris += p_tris

        pos = inst.get("pos") or [0.0, 0.0, 0.0]
        sc = float(inst.get("scale", 1.0))
        d_min = min(math.hypot(float(pos[0]) - cx, float(pos[2]) - cz) for cx, cz in cams) if cams else 0.0
        is_tree = "tree" in rel.lower()
        if not is_tree:
            if "lod1" in rel.lower() and p_tris < 1200 and sc >= 0.78 and d_min < 24.0:
                foreground_faceted_lod1_instances += 1
            is_small_or_far_scatter = d_min > lod1_dist_m or sc < lod1_scale_max
            if is_small_or_far_scatter and p_tris >= heavy_scatter_tri_thresh:
                distant_heavy_instances += 1
                # Switching to ~12% LOD1 saves ~88% of triangles on distant/sub-meter scatter instances
                wasted_single_pass_tris += int(round(p_tris * 0.88))
        else:
            if d_min > tree_lod1_dist_m and p_tris >= heavy_tree_tri_thresh and not rel.lower().endswith("_lod1.glb"):
                distant_heavy_tree_instances += 1
                # Routing distant >25m trees to leaf_stride=15..16 LOD1 saves ~62% of canopy triangles
                wasted_tree_single_pass_tris += int(round(p_tris * 0.62))

    total_multipass_tris = total_single_pass_tris * multipass_count
    wasted_multipass_tris = (wasted_single_pass_tris + wasted_tree_single_pass_tris) * multipass_count
    if max_wasted_multipass_tris > 0 and wasted_multipass_tris > max_wasted_multipass_tris:
        if wasted_single_pass_tris * multipass_count > max_wasted_multipass_tris:
            issues.append(
                f"LOD0_DISTANT_SCATTER_TRIANGLE_WASTE:{wasted_multipass_tris}>{max_wasted_multipass_tris}"
                f"(instances={distant_heavy_instances})"
            )
        if wasted_tree_single_pass_tris > 0 and (
            wasted_tree_single_pass_tris * multipass_count > max_wasted_multipass_tris
            or wasted_multipass_tris > max_wasted_multipass_tris
        ):
            issues.append(
                f"LOD0_DISTANT_TREE_CANOPY_TRIANGLE_WASTE:{wasted_tree_single_pass_tris * multipass_count}"
                f"(treeInstances={distant_heavy_tree_instances})"
            )
    if foreground_faceted_lod1_instances >= 6:
        issues.append(
            f"FOREGROUND_AGGRESSIVE_LOD1_FACETING_RISK:instances={foreground_faceted_lod1_instances}>=6_under_24m_with_scale>=0.78"
        )

    return {
        "ok": len(issues) == 0,
        "multipassCount": multipass_count,
        "totalSinglePassPropTris": total_single_pass_tris,
        "totalMultipassPropTris": total_multipass_tris,
        "distantHeavyScatterInstances": distant_heavy_instances,
        "distantHeavyTreeInstances": distant_heavy_tree_instances,
        "foregroundFacetedLod1Instances": foreground_faceted_lod1_instances,
        "wastedMultipassTris": wasted_multipass_tris,
        "staticUv2ReceiverVerts": static_uv2_verts,
        "issues": issues,
    }


def audit_blender_pbr_bake_script(script_path: Path) -> dict[str, object]:
    """Static preflight audit for headless Blender 4.5 PBR / High-to-Low bake scripts before GPU Cycles runs.

    Catches four empirically falsified cross-repo Blender 4.5 authoring traps (MOBA-Like R926, FPS-LIke R899, a1dbv R933):
      1. `NORMAL_MAP_WIRED_TO_BUMP_HEIGHT`: connecting an RGB tangent-space normal map (`*nor*` / `normal`) into
         `ShaderNodeBump.inputs["Height"]` instead of `ShaderNodeNormalMap.inputs["Color"]` (collapses Cycles bakes to flat clay).
      2. `DIFFUSE_COLOR_BAKE_WITH_NONZERO_METALLIC`: baking baseColor via `bake(type="DIFFUSE", pass_filter={"COLOR"})`
         on a script with `Metallic > 0` without `ShaderNodeEmission` / `bake(type="EMIT")` (Cycles multiplies diffuse COLOR
         by `1 - Metallic`, turning exposed metal/armor/barrel rims pitch black).
      3. `EXCESSIVE_LOWPOLY_BMESH_CHIP_GAPS`: setting `chip_amp >= 0.030` on `subdiv_cuts <= 1` `bmesh` stone blocks, pulling
         adjacent corners apart into ungrounded jutting gaps (`Pass 38b/38c` `6.8 -> 5.8` regression).
      4. `INTERNAL_MORTAR_GRID_ON_MONOLITHIC_TRIM`: baking multi-course brick grids (`n_courses` + `mortar_t`) inside
         `bake_high_to_low_carved_ashlar` monolithic 3D quoin/voussoir trim textures.
    """
    if not script_path.is_file():
        return {"ok": False, "issues": [f"MISSING_BAKE_SCRIPT:{script_path.name}"]}
    src = script_path.read_text(encoding="utf-8", errors="replace")
    # Strip full-line Python comments so explanatory doc comments don't self-trigger
    active_lines = [ln for ln in src.splitlines() if not ln.lstrip().startswith("#")]
    code = "\n".join(active_lines)
    issues: list[str] = []

    import re as _re

    # 1. Detect tangent-space normal map node wired into ShaderNodeBump Height socket
    nor_vars: set[str] = set()
    for m_nv in _re.finditer(r"\b([A-Za-z_]\w*)\.image\s*=\s*[^\n]*(?:_nor|normal)", code, flags=_re.IGNORECASE):
        nor_vars.add(m_nv.group(1))
    for m_lk in _re.finditer(
        r"links\.new\(\s*([A-Za-z_]\w*)\.outputs\[['\"]Color['\"]\]\s*,\s*([A-Za-z_]\w*)\.inputs\[['\"]Height['\"]\]\s*\)",
        code,
    ):
        from_var = m_lk.group(1)
        if from_var in nor_vars or _re.search(r"(?:^|_)(?:nor|normal|tn)(?:$|_|\d)", from_var, flags=_re.IGNORECASE):
            issues.append(f"NORMAL_MAP_WIRED_TO_BUMP_HEIGHT:{from_var}->Height")

    # 2. Detect DIFFUSE(COLOR) albedo bake on non-zero Metallic materials lacking EMIT albedo routing
    has_nonzero_metallic = bool(
        _re.search(r"inputs\[['\"]Metallic['\"]\]\.default_value\s*=\s*(?:0\.[1-9]\d*|1(?:\.0*)?)\b", code)
        or _re.search(r"links\.new\([^)]*,\s*[A-Za-z_]\w*\.inputs\[['\"]Metallic['\"]\]\s*\)", code)
    )
    has_diffuse_color_bake = bool(
        _re.search(
            r"bpy\.ops\.object\.bake\([^)]*type\s*=\s*['\"]DIFFUSE['\"][^)]*pass_filter\s*=\s*\{[^}]*['\"]COLOR['\"][^}]*\}",
            code,
        )
    )
    has_emit_albedo_bake = bool(
        _re.search(r"bpy\.ops\.object\.bake\([^)]*type\s*=\s*['\"]EMIT['\"]", code)
        or "ShaderNodeEmission" in code
    )
    if has_nonzero_metallic and has_diffuse_color_bake and not has_emit_albedo_bake:
        issues.append("DIFFUSE_COLOR_BAKE_WITH_NONZERO_METALLIC:use_EMIT_for_metallic_baseColor")

    # 3. Detect excessive inward chip_amp >= 0.030 paired with subdiv_cuts <= 1
    for m_call in _re.finditer(
        r"(?:add_sculpted_stone|_sculpt_chipped_stone_bmesh)\s*\(([\s\S]{0,420}?chip_amp\s*=\s*0\.\d+[\s\S]{0,140}?)\)",
        code,
    ):
        args_blob = m_call.group(1)
        m_chip = _re.search(r"chip_amp\s*=\s*(0\.\d+)", args_blob)
        m_sub = _re.search(r"subdiv_cuts\s*=\s*(\d+)", args_blob)
        if m_chip:
            c_val = float(m_chip.group(1))
            s_val = int(m_sub.group(1)) if m_sub else 1
            if c_val >= 0.030 and s_val <= 1:
                issues.append(f"EXCESSIVE_LOWPOLY_BMESH_CHIP_GAPS:chip_amp={c_val}>=0.030_at_subdiv={s_val}")
                break

    # 4. Detect internal brick-mortar grid or periodic sine chisel stripes baked into monolithic carved_ashlar trim
    m_fn = _re.search(r"def\s+bake_high_to_low_carved_ashlar_2k\b([\s\S]{0,4500}?)(?:\n\s*def\s+|\Z)", code)
    if m_fn:
        fn_body = m_fn.group(1)
        if "n_courses" in fn_body and "mortar_t" in fn_body:
            issues.append("INTERNAL_MORTAR_GRID_ON_MONOLITHIC_TRIM:bake_high_to_low_carved_ashlar_2k")
        if _re.search(r"math\.sin\(\s*ax\s*\*\s*(?:1[2-9]|[2-9]\d)", fn_body):
            issues.append("PERIODIC_SINE_CHISEL_IN_ASHLAR_H2L:use_photogrammetry_height_instead_of_sin_ax_18")

    # 5. Detect dark CC0 metal_plate / rusty_metal MULTIPLY >= 0.35 crushing rigged character/champion silhouettes (MOBA R928 4.2/10 trap)
    has_dark_metal_tex = bool(_re.search(r"(?:metal_plate|rusty_metal)_[A-Za-z0-9_]*diff", code, flags=_re.IGNORECASE))
    has_char_context = bool(_re.search(r"(?:ARMATURE|champion|hero|operator|SkinnedMesh)", code, flags=_re.IGNORECASE))
    if has_dark_metal_tex and has_char_context:
        for m_mul in _re.finditer(
            r"blend_type\s*=\s*['\"]MULTIPLY['\"][\s\S]{0,220}?inputs\[(?:0|['\"]Factor['\"])\]\.default_value\s*=\s*(0\.\d+|1(?:\.0*)?)",
            code,
        ):
            fac_v = float(m_mul.group(1))
            if fac_v >= 0.35:
                issues.append(f"CC0_DARK_MULTIPLY_ALBEDO_CRUSH:factor={fac_v}>=0.35_crushes_character_silhouette")
                break

    # 6. Detect low-frequency analytical NumPy noise 2K wall/plaster weathering atlas without 3D high-to-low geometry (FPS R900 trap)
    has_wall_atlas_name = bool(_re.search(r"(?:wall_weathered|plaster_weathering)[A-Za-z0-9_]*2k", code, flags=_re.IGNORECASE))
    has_numpy_trig_grid = bool(_re.search(r"np\.(?:sin|cos)\s*\(", code))
    has_true_3d_h2l = ("use_selected_to_active" in code) or ("import_scene.gltf" in code)
    if has_wall_atlas_name and has_numpy_trig_grid and not has_true_3d_h2l:
        issues.append("LOW_FREQ_PROCEDURAL_WALL_NOISE_ATLAS:bake_3d_sculpted_geometry_instead_of_2d_numpy_noise")

    # 7. Detect unguarded `PIL` import inside headless Blender (`bpy`) Python blocks (Blender 4.5 bundled Python omits Pillow!)
    if ("import bpy" in code or "bpy.data" in code) and _re.search(r"(?:^|\n)\s*(?:from\s+PIL\s+import|import\s+PIL\b)", code):
        if "except ImportError" not in code and "except ModuleNotFoundError" not in code:
            issues.append("UNBUNDLED_PIL_IMPORT_IN_BLENDER_SCRIPT:use_bpy_data_images_scale_foreach_get")

    # 8. Detect Blender 4.0-4.5+ `ShaderNodeMix(data_type='RGBA'|'VECTOR')` indexed via string keys
    #    `inputs["A"|"B"]` or `outputs["Result"]` (which resolve to hidden FLOAT sockets 2/3/0 and collapse color to greyscale;
    #    live-caught MOBA-Like R936/R937 `blender_bake_r936_stylized_lane_pbr.py:94-141`).
    if "ShaderNodeMix" in code:
        mix_vars = set(
            _re.findall(
                r"\b([A-Za-z_]\w*)\s*=\s*[^\n=]*?\.nodes\.new\(\s*['\"]ShaderNodeMix['\"]\s*\)",
                code,
            )
        )
        for mv in sorted(mix_vars):
            if _re.search(rf"\b{_re.escape(mv)}\.data_type\s*=\s*['\"](?:RGBA|VECTOR)['\"]", code):
                bad_sock = _re.search(
                    rf"\b{_re.escape(mv)}\.(?:inputs\[\s*['\"](?:A|B)['\"]\s*\]|outputs\[\s*['\"]Result['\"]\s*\])",
                    code,
                )
                if bad_sock:
                    issues.append(
                        f"SHADERNODEMIX_STRING_SOCKET_GREYSCALE_TRAP:{mv}:use_numeric_RGBA_inputs_6_7_outputs_2_or_typed_socket_lookup"
                    )

    # 9. v12: Detect oversized top-down stone/cobblestone radius on periodic tile bakers (MOBA-Like R938 4.2/10 antiToyVeto:
    #    rad=0.24..0.54m on TILE_SIZE=4.0m -> >1.0m boulders when tiled; enforce 2*rad_max/tile_size <= 0.19 -> 14-30cm stones).
    m_tile = _re.search(r"\b(?:TILE_SIZE|tile_size)\s*=\s*(\d+(?:\.\d+)?)", code)
    if m_tile and _re.search(r"(?:stone_slab|flagstone|cobble)", code, flags=_re.IGNORECASE):
        tile_sz = float(m_tile.group(1))
        if 1.0 <= tile_sz <= 12.0:
            for m_rad in _re.finditer(
                r"\b(?:rad|radius)\s*=\s*rng\.uniform\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)",
                code,
            ):
                rad_max = float(m_rad.group(2))
                diam_ratio = (2.0 * rad_max) / tile_sz
                if diam_ratio > 0.19:
                    issues.append(
                        f"OVERSIZED_TOPDOWN_STONE_SLAB_RADIUS:radMax={rad_max:.2f}m_on_tile={tile_sz:.1f}m"
                        f"(diamRatio={diam_ratio:.2f}>0.19_projects_giant_boulders)"
                    )
                    break

    return {"ok": len(issues) == 0, "script": script_path.name, "issues": issues}


def audit_webgl2_material_sampler_budget(
    target_path: Path,
    *,
    csm_cascades: int = 3,
    max_units: int = 16,
) -> dict[str, object]:
    """Static audit for WebGL2 `MAX_TEXTURE_IMAGE_UNITS` (16) overflow & duplicate built-in PBR sampler bindings.

    Catches two real production WebGL2 shader traps verified across MOBA-Like R930 & FPS-LIke R900-R903:
      1. `WEBGL2_DUPLICATE_BUILTIN_SAMPLER_BINDING`: binding the exact same texture variable to a built-in
         `MeshStandardMaterial`/`MeshPhysicalMaterial` slot (`map`, `normalMap`, `roughnessMap`, etc.) AND
         re-binding it to a custom `shader.uniforms.<uName>` `uniform sampler2D` in `onBeforeCompile`
         (e.g., FPS-LIke `candidate-b-courtyard.ts:1228-1244` binding `wallDiff`/`wallNor`/`wallRough` twice,
         wasting 3 of WebGL2's 16 fragment texture units).
      2. `WEBGL2_FRAGMENT_SAMPLER_BUDGET_OVERFLOW`: exceeding `max_units` (16 in WebGL2 ANGLE/D3D11) on an
         `onBeforeCompile` PBR material once built-in texture slots + custom `uniform sampler2D`s + `envMap` (1)
         + `csm_cascades` shadow maps are summed (passes `tsc`/Vite build silently, then throws runtime
         `THREE.WebGLProgram: Shader Error 0 / GL_INVALID_OPERATION 1282`).
    """
    if not target_path.exists():
        return {"ok": False, "filesScanned": 0, "issues": [f"MISSING_SAMPLER_AUDIT_PATH:{target_path.name}"]}

    import re as _re

    files: list[Path] = []
    if target_path.is_file():
        files = [target_path]
    else:
        for ext in ("*.ts", "*.js", "*.mjs"):
            files.extend(sorted(target_path.rglob(ext)))

    builtin_slots = (
        "map",
        "normalMap",
        "roughnessMap",
        "metalnessMap",
        "aoMap",
        "lightMap",
        "emissiveMap",
        "alphaMap",
        "bumpMap",
        "clearcoatMap",
        "clearcoatNormalMap",
        "clearcoatRoughnessMap",
    )
    slot_alt = "|".join(builtin_slots)
    issues: list[str] = []
    materials_checked = 0
    max_observed_units = 0

    for fp in files:
        raw_src = fp.read_text(encoding="utf-8", errors="replace")
        clean_lines = [ln for ln in raw_src.splitlines() if not ln.lstrip().startswith("//")]
        src = "\n".join(clean_lines)
        for m_obc in _re.finditer(r"([A-Za-z_$][\w$]*)\.onBeforeCompile\s*=\s*", src):
            mat_var = m_obc.group(1)
            obc_start = m_obc.start()
            ctx_before = src[max(0, obc_start - 2600) : obc_start]
            # Locate end of onBeforeCompile block via balanced braces from first `{` after `=`
            brace_idx = src.find("{", m_obc.end())
            if brace_idx < 0:
                continue
            depth = 0
            end_idx = min(len(src), brace_idx + 14000)
            for pos_i in range(brace_idx, end_idx):
                ch = src[pos_i]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end_idx = pos_i + 1
                        break
            obc_body = src[brace_idx:end_idx]

            custom_samplers = list(dict.fromkeys(_re.findall(r"uniform\s+sampler2D\s+([A-Za-z_]\w*)\s*;", obc_body)))
            if not custom_samplers:
                continue

            # Confirm this is a lit PBR MeshStandard/PhysicalMaterial (not a postprocess ShaderMaterial quad)
            is_pbr_mat = bool(
                _re.search(
                    rf"\b{_re.escape(mat_var)}\s*=\s*new\s+THREE\.Mesh(?:Standard|Physical)Material\b",
                    ctx_before,
                )
                or _re.search(
                    r"material\s*:\s*THREE\.Mesh(?:Standard|Physical)Material",
                    ctx_before,
                )
                or _re.search(rf"\b{_re.escape(mat_var)}\.(?:roughnessMap|normalMap|lightMap|aoMap)\s*=", ctx_before)
            )
            if not is_pbr_mat:
                continue
            materials_checked += 1

            # Extract built-in slot -> assigned RHS identifier (excluding null/undefined)
            slot_bindings: dict[str, str] = {}
            m_ctor = _re.search(
                rf"\b{_re.escape(mat_var)}\s*=\s*new\s+THREE\.Mesh(?:Standard|Physical)Material\s*\(\s*\{{([\s\S]{{0,1400}}?)\}}\s*\)",
                ctx_before,
            )
            if m_ctor:
                ctor_body = m_ctor.group(1)
                for m_kv in _re.finditer(rf"\b({slot_alt})\s*:\s*([A-Za-z_$][\w$.]*)", ctor_body):
                    sl_nm, rhs_v = m_kv.group(1), m_kv.group(2)
                    if rhs_v not in ("null", "undefined", "false"):
                        slot_bindings[sl_nm] = rhs_v
            for m_prop in _re.finditer(
                rf"\b{_re.escape(mat_var)}\.({slot_alt})\s*=\s*([A-Za-z_$][\w$.]*)",
                ctx_before,
            ):
                sl_nm, rhs_v = m_prop.group(1), m_prop.group(2)
                if rhs_v in ("null", "undefined", "false"):
                    slot_bindings.pop(sl_nm, None)
                else:
                    slot_bindings[sl_nm] = rhs_v

            # Extract custom uniform -> assigned value identifier inside onBeforeCompile
            uniform_bindings: dict[str, str] = {}
            for m_ub in _re.finditer(
                r"shader\.uniforms(?:\[['\"]([A-Za-z_]\w*)['\"]\]|\.([A-Za-z_]\w*))\s*=\s*\{\s*value\s*:\s*([A-Za-z_$][\w$.]*)",
                obc_body,
            ):
                u_nm = m_ub.group(1) or m_ub.group(2)
                rhs_u = m_ub.group(3)
                if u_nm in custom_samplers:
                    uniform_bindings[u_nm] = rhs_u

            builtin_rhs_to_slot = {v: k for k, v in slot_bindings.items()}
            dup_pairs: list[str] = []
            for u_nm, u_rhs in uniform_bindings.items():
                if u_rhs in builtin_rhs_to_slot:
                    dup_pairs.append(f"{u_nm}=={builtin_rhs_to_slot[u_rhs]}({u_rhs})")
            if dup_pairs:
                issues.append(
                    f"WEBGL2_DUPLICATE_BUILTIN_SAMPLER_BINDING:{fp.name}:{mat_var}:{','.join(dup_pairs)}"
                )

            env_units = 1  # PMREM scene.environment / envMap
            est_units = len(slot_bindings) + len(custom_samplers) + env_units + max(0, int(csm_cascades))
            max_observed_units = max(max_observed_units, est_units)
            if est_units > max_units:
                issues.append(
                    f"WEBGL2_FRAGMENT_SAMPLER_BUDGET_OVERFLOW:{fp.name}:{mat_var}:"
                    f"estUnits={est_units}>max={max_units}"
                    f"(builtIn={len(slot_bindings)},custom={len(custom_samplers)},env={env_units},csm={csm_cascades})"
                )

        # v11: Detect man-made stacked masonry wall textures (`rock_wall_*` / `brick_wall_*` / `stone_wall_*`)
        # triplanar-projected onto natural organic boulder / river-rock prefabs (a1dbv Pass 34c TSL:925 & MOBA R933 trap)
        wall_tex_vars: set[str] = set()
        for m_wt in _re.finditer(
            r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*[^\n;]*(?:rock_wall_|brick_wall_|stone_wall_|cobblestone_pavement)[A-Za-z0-9_./-]*",
            src,
        ):
            wall_tex_vars.add(m_wt.group(1))
        if wall_tex_vars:
            for m_rk in _re.finditer(
                r"(?:const\s+isRock\b|enhancePropMaterial\b)([\s\S]{0,6500})",
                src,
            ):
                rk_blk = m_rk.group(1)
                # Scan only from natural rock triplanar section (`distRock` / `rockTriW` / `isRock`)
                m_rock_sec = _re.search(r"(?:distRock|rockTriW|wRockTri)([\s\S]{0,2200})", rk_blk)
                if not m_rock_sec:
                    continue
                sec_body = m_rock_sec.group(1)
                bad_vars = sorted(
                    v_nm for v_nm in wall_tex_vars
                    if _re.search(rf"\btexture\s*\(\s*{_re.escape(v_nm)}\b", sec_body)
                )
                if bad_vars:
                    issues.append(
                        f"MANMADE_WALL_TEXTURE_ON_NATURAL_BOULDER:{fp.name}:{','.join(bad_vars)}"
                    )
                    break

        # v11: Detect instantiating separate WebGPU/TSL `Mesh*NodeMaterial` objects inside a `for (...)` loop
        # (a1dbv Pass 41a 60 -> 24.2 FPS WGSL pipeline compilation thrash; use 1 shared NodeMaterial + positionWorld hash)
        helper_node_mat_fns = set(
            _re.findall(
                r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{[\s\S]{0,1200}?new\s+THREE\.Mesh\w*NodeMaterial\b",
                src,
            )
        )
        for m_for in _re.finditer(r"\bfor\s*\([^)\n]+\)\s*\{([\s\S]{0,1400}?)\}", src):
            loop_body = m_for.group(1)
            if _re.search(r"\bnew\s+THREE\.Mesh\w*NodeMaterial\b", loop_body):
                issues.append(f"PER_INSTANCE_TSL_NODEMATERIAL_LOOP:{fp.name}:new_NodeMaterial_inside_for_loop")
                break
            if helper_node_mat_fns and any(_re.search(rf"\b{_re.escape(fn_nm)}\s*\(", loop_body) for fn_nm in helper_node_mat_fns):
                issues.append(f"PER_INSTANCE_TSL_NODEMATERIAL_LOOP:{fp.name}:helper_NodeMaterial_inside_for_loop")
                break

        # v12: Detect top-down/isometric oversized cobblestone world-space UV scale (<0.28/m -> >0.9-1.8m giant stones,
        # MOBA-Like R938 4.2/10 antiToyVeto) and un-height-weighted dual-rotation linear `mix()` normal blur (MOBA R937 5.6 plateau).
        for m_cuv in _re.finditer(
            r"\bvec2\s+(cobUv[A-Za-z0-9_]*|flagstoneUv[A-Za-z0-9_]*|laneStoneUv[A-Za-z0-9_]*)\s*=\s*vec2\(\s*"
            r"(?:vArenaWorldPos|vWorldPos|worldPos)\.[xz]\s*\*\s*(-?\d+(?:\.\d+)?)\s*[+-]\s*"
            r"(?:vArenaWorldPos|vWorldPos|worldPos)\.[xz]\s*\*\s*(-?\d+(?:\.\d+)?)",
            src,
        ):
            uv_var = m_cuv.group(1)
            kx = float(m_cuv.group(2))
            kz = float(m_cuv.group(3))
            uv_freq = math.hypot(kx, kz)
            if uv_freq < 0.28:
                issues.append(
                    f"TOPDOWN_OVERSIZED_COBBLESTONE_UV_SCALE:{fp.name}:{uv_var}:freq={uv_freq:.3f}<0.28_per_m"
                )
        for m_lin in _re.finditer(
            r"\bmix\s*\(\s*texture2D\(\s*(?:map|normalMap|uLane\w*)\s*,\s*(cobUv[A-Za-z0-9_]*)\s*\)"
            r"\s*,\s*texture2D\(\s*(?:map|normalMap|uLane\w*)\s*,\s*(cobUv[A-Za-z0-9_]*)\s*\)\s*,\s*"
            r"([A-Za-z_]\w*\s*\*\s*0\.\d+)\s*\)",
            src,
        ):
            issues.append(
                f"LINEAR_DUAL_ROTATION_NORMAL_BLUR_MIX:{fp.name}:{m_lin.group(1)}_{m_lin.group(2)}_use_height_winner_smoothstep"
            )
            break

        # v12: Detect harsh unsmoothed `fwidth(vNormal) * >=4.0` mixed toward bright near-white (>=0.75) metal edge wear
        # (FPS-LIke R910-R911 1P charging-handle/receiver white zebra aliasing trap; use smoothstep + satin <=0.40 tint).
        for m_fw in _re.finditer(r"fwidth\s*\(\s*vNormal\s*\)\s*\*\s*(\d+(?:\.\d+)?)", src):
            fw_gain = float(m_fw.group(1))
            ctx_fw = src[max(0, m_fw.start() - 120) : min(len(src), m_fw.end() + 260)]
            if fw_gain >= 4.0 and "smoothstep" not in ctx_fw:
                if _re.search(r"vec3\(\s*0\.(?:7[5-9]|[89]\d)|vec3\(\s*1\.0", ctx_fw):
                    issues.append(
                        f"HARSH_FWIDTH_WHITE_EDGE_WEAR_ALIASING:{fp.name}:gain={fw_gain:.1f}_use_smoothstep_and_satin_tint"
                    )
                    break

    return {
        "ok": len(issues) == 0,
        "filesScanned": len(files),
        "pbrMaterialsChecked": materials_checked,
        "maxEstimatedFragmentUnits": max_observed_units,
        "issues": issues,
    }


def _parse_clock_seconds(val: object) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s:
        return None
    if ":" in s:
        parts = s.split(":")
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        if len(parts) == 3:
            return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
    return float(s)


def audit_multiframe_capture_sequence(
    manifest_path: Path,
    *,
    min_action_rmse: float = 0.015,
    max_combat_dist_m: float = 0.0,
    min_subject_height_px: float = 0.0,
) -> dict[str, object]:
    """Audit multi-frame 16:9 1080p capture sequences for monotonic HUD/sim clocks, live phase & non-frozen action deltas.

    Prevents four empirical multi-frame blind-eval traps:
      - `NON_MONOTONIC_CAPTURE_TIMESTAMP`: pairing screenshots across reset phases where match clock reverses
        (e.g., MOBA-Like R928 Shot A `0:38` -> Shot B `0:35`), causing zero-history critics to deduct for HUD desync.
      - `STATIC_DUPLICATE_ACTION_FRAMES`: frozen rAF / duplicate frames in continuous action sequences (`rmse < 0.015`).
      - `CAPTURE_CONTAMINATED_BY_UI_OVERLAY_OR_ROUND_END`: capturing modal round-end / summary / loading overlays
        (e.g., FPS-LIke R902b Shot 05 darkened `round-summary` popup dragging `ultra-vision` to `5.4/10`).
      - `COMBAT_SUBJECT_TOO_DISTANT`: 3P combat target drifting past `max_combat_dist_m` (e.g., FPS-LIke R902 `14.69m > 11.0m`).
    """
    if not manifest_path.is_file():
        return {"ok": False, "issues": [f"MISSING_CAPTURE_MANIFEST:{manifest_path.name}"]}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "issues": [f"INVALID_CAPTURE_JSON:{exc}"]}

    raw_frames_obj = data.get("frames") if isinstance(data, dict) else None
    if raw_frames_obj is None and isinstance(data, dict):
        raw_frames_obj = data.get("shots")
    # v11: Support top-level `shots` dictionary schema (e.g. FPS-LIke `r909-dynamic-capture-report.json`)
    raw_frames: list[dict] = []
    if isinstance(raw_frames_obj, dict):
        for shot_key, shot_val in raw_frames_obj.items():
            if isinstance(shot_val, dict):
                merged = dict(shot_val)
                merged.setdefault("_shotKey", str(shot_key))
                pl = shot_val.get("player")
                if isinstance(pl, dict):
                    if "hp" not in merged and "playerHp" not in merged and "hp" in pl:
                        merged["playerHp"] = pl.get("hp")
                    if "phase" not in merged and "phase" in pl:
                        merged["phase"] = pl.get("phase")
                    if "activeSmokeUtilities" not in merged and "activeUtilities" in pl:
                        merged["activeSmokeUtilities"] = pl.get("activeUtilities")
                te = shot_val.get("targetEnemy")
                if isinstance(te, dict):
                    if "nearest3pDist" not in merged and isinstance(te.get("dist"), (int, float)):
                        merged["nearest3pDist"] = te.get("dist")
                    if "losClear" not in merged and "losClear" in te:
                        merged["losClear"] = te.get("losClear")
                    if "occluder" not in merged and "occluder" in te:
                        merged["occluder"] = te.get("occluder")
                    sb = te.get("screenBbox")
                    if "heightPx" not in merged and isinstance(sb, dict):
                        h_cand = sb.get("heightPx", sb.get("height"))
                        if isinstance(h_cand, (int, float)):
                            merged["heightPx"] = h_cand
                raw_frames.append(merged)
    elif isinstance(raw_frames_obj, list):
        raw_frames = raw_frames_obj
    if len(raw_frames) < 2:
        return {"ok": False, "issues": ["INSUFFICIENT_CAPTURE_FRAMES:need_at_least_2"]}

    action_seq = bool(data.get("actionSequence", False)) if isinstance(data, dict) else False
    eff_max_dist = float(max_combat_dist_m)
    if eff_max_dist <= 0.0 and isinstance(data, dict) and isinstance(data.get("maxCombatDistM"), (int, float)):
        eff_max_dist = float(data["maxCombatDistM"])
    eff_min_h_px = float(min_subject_height_px)
    if eff_min_h_px <= 0.0 and isinstance(data, dict) and isinstance(data.get("minSubjectHeightPx"), (int, float)):
        eff_min_h_px = float(data["minSubjectHeightPx"])
    forbidden_phases = {"summary", "round-summary", "round_summary", "round_over", "roundover", "gameover", "game_over", "loading", "menu", "ended", "dead", "spectating"}
    base_dir = manifest_path.parent
    issues: list[str] = []
    times: list[float] = []
    decoded_rgbs: list[tuple[int, int, bytearray]] = []

    for idx, entry in enumerate(raw_frames):
        if not isinstance(entry, dict):
            issues.append(f"INVALID_FRAME_ENTRY:{idx}")
            continue
        rel = entry.get("path") or entry.get("file") or ""
        fp = Path(str(rel))
        if not fp.is_absolute():
            fp = base_dir / fp
        if not fp.is_file():
            issues.append(f"MISSING_FRAME_PNG:{fp.name}")
            continue
        try:
            fw, fh, rgba = decode_rgba8_png(fp.read_bytes())
        except Exception as exc:
            issues.append(f"CORRUPT_FRAME_PNG:{fp.name}:{exc}")
            continue
        aspect = fw / max(1.0, float(fh))
        if fw < 1280 or fh < 720 or abs(aspect - (16.0 / 9.0)) > 0.03:
            issues.append(f"NON_16_9_HD_CAPTURE_FRAME:{fp.name}:{fw}x{fh}")
        decoded_rgbs.append((fw, fh, rgba))

        if (
            bool(entry.get("overlayVisible", False))
            or bool(entry.get("roundOver", False))
            or bool(entry.get("summaryVisible", False))
            or str(entry.get("phase", "")).strip().lower() in forbidden_phases
        ):
            issues.append(f"CAPTURE_CONTAMINATED_BY_UI_OVERLAY_OR_ROUND_END:frame_{idx}:{fp.name}")

        if bool(entry.get("smokeOccluded", False)) or (
            bool(entry.get("requireClearSightline", False))
            and int(entry.get("activeSmokeUtilities", entry.get("activeSmokeCount", 0)) or 0) > 0
        ):
            issues.append(f"CAPTURE_OCCLUDED_BY_RESIDUAL_SMOKE_UTILITY:frame_{idx}:{fp.name}")

        subj_d = entry.get("nearest3pDist", entry.get("combatDistM", entry.get("subjectDistM")))
        if eff_max_dist > 0.0 and isinstance(subj_d, (int, float)) and float(subj_d) > eff_max_dist:
            issues.append(f"COMBAT_SUBJECT_TOO_DISTANT:frame_{idx}:{float(subj_d):.2f}m>{eff_max_dist:.2f}m")

        # v11: Block dead-player / 0-HP darkened combat captures (FPS-LIke R907b Shot 05 hp=0 trap)
        hp_val = entry.get("playerHp", entry.get("hp"))
        if (
            (isinstance(hp_val, (int, float)) and not isinstance(hp_val, bool) and float(hp_val) <= 0.0)
            or entry.get("alive") is False
            or bool(entry.get("isDead", False))
            or bool(entry.get("dead", False))
        ):
            issues.append(f"CAPTURE_TAKEN_WHILE_PLAYER_DEAD:frame_{idx}:{fp.name}:hp={hp_val}")

        # v11: Block sub-legible 3P combat silhouettes (FPS-LIke R907 heightPx=98.8 < 110px)
        subj_h_px = entry.get("heightPx", entry.get("subjectHeightPx", entry.get("nearest3pHeightPx")))
        if eff_min_h_px > 0.0 and isinstance(subj_h_px, (int, float)) and float(subj_h_px) < eff_min_h_px:
            issues.append(f"COMBAT_SUBJECT_SILHOUETTE_TOO_SMALL:frame_{idx}:{float(subj_h_px):.1f}px<{eff_min_h_px:.1f}px")

        # v11: Block wall-clipped / LOS-blocked 3P combat captures (FPS-LIke R910c WeatheredStoneQuoins@0.3m 4.2/10 trap)
        los_clear = entry.get("losClear")
        occ_raw = entry.get("occluder")
        occ_dist_m: float | None = None
        if isinstance(entry.get("occluderDistM"), (int, float)):
            occ_dist_m = float(entry["occluderDistM"])
        elif isinstance(occ_raw, str):
            import re as _re
            m_occ = _re.search(r"@\s*(\d+(?:\.\d+)?)m\b", occ_raw)
            if m_occ:
                occ_dist_m = float(m_occ.group(1))
        if los_clear is False or (occ_dist_m is not None and occ_dist_m < 1.0):
            issues.append(f"COMBAT_SUBJECT_LOS_OCCLUDED:frame_{idx}:{fp.name}:{occ_raw or 'losClear=false'}")

        t_raw = entry.get("timeSec", entry.get("clockSec", entry.get("clock")))
        if t_raw is not None:
            try:
                t_sec = _parse_clock_seconds(t_raw)
            except Exception:
                issues.append(f"INVALID_CLOCK_VALUE:{fp.name}:{t_raw}")
                t_sec = None
            if t_sec is not None:
                if times and t_sec < times[-1] - 1e-6:
                    issues.append(f"NON_MONOTONIC_CAPTURE_TIMESTAMP:frame_{idx}:{t_sec:.2f}s<{times[-1]:.2f}s")
                times.append(t_sec)

    pairwise_rmse: list[float] = []
    if action_seq and len(decoded_rgbs) >= 2:
        for i in range(len(decoded_rgbs) - 1):
            w0, h0, b0 = decoded_rgbs[i]
            w1, h1, b1 = decoded_rgbs[i + 1]
            if (w0, h0) != (w1, h1):
                issues.append(f"MISMATCHED_FRAME_DIMENSIONS:{w0}x{h0}_vs_{w1}x{h1}")
                continue
            # Subsample stride 16 pixels across full frame for deterministic <5ms 1080p RMSE check
            total_px = w0 * h0
            step = max(1, total_px // 4096)
            sq_sum = 0.0
            cnt = 0
            for p_idx in range(0, total_px, step):
                o = p_idx * 4
                dr = (b0[o] - b1[o]) / 255.0
                dg = (b0[o + 1] - b1[o + 1]) / 255.0
                db = (b0[o + 2] - b1[o + 2]) / 255.0
                sq_sum += (dr * dr + dg * dg + db * db) / 3.0
                cnt += 1
            rmse = math.sqrt(sq_sum / max(1, cnt))
            pairwise_rmse.append(round(rmse, 5))
            if rmse < min_action_rmse:
                issues.append(f"STATIC_DUPLICATE_ACTION_FRAMES:pair_{i}_{i+1}:rmse={rmse:.5f}<{min_action_rmse}")

    return {
        "ok": len(issues) == 0,
        "frameCount": len(raw_frames),
        "timestampsChecked": len(times),
        "pairwiseRmse": pairwise_rmse,
        "issues": issues,
    }


def inspect_glb_uv2_and_lightmap(
    glb_path: Path,
    *,
    lightmap_png_path: Path | None = None,
    ao_png_path: Path | None = None,
    splatmap_png_path: Path | None = None,
    heightmap_png_path: Path | None = None,
    allow_atlas_uv0: bool = False,
    allow_partial_uv2: bool = False,
    max_multipass_verts: int = 0,
) -> dict[str, object]:
    """Verify exported GLB carries tiled TEXCOORD_0 + non-overlapping [0,1] TEXCOORD_1 (UV2) + finite VEC4 TANGENT."""
    if not glb_path.is_file():
        return {"ok": False, "issues": [f"MISSING_GLB:{glb_path.name}"]}
    blob = glb_path.read_bytes()
    if len(blob) < 20:
        return {"ok": False, "issues": ["TRUNCATED_GLB_HEADER"]}
    magic, version, total_len = struct.unpack_from("<III", blob, 0)
    if magic != GLB_MAGIC or version != 2 or total_len > len(blob):
        return {"ok": False, "issues": ["INVALID_GLB_MAGIC_OR_VERSION"]}

    pos = 12
    gltf: dict | None = None
    bin_blob = b""
    while pos + 8 <= total_len:
        clen, ctype = struct.unpack_from("<II", blob, pos)
        cdata = blob[pos + 8 : pos + 8 + clen]
        pos += 8 + clen
        if ctype == JSON_CHUNK_TYPE:
            gltf = json.loads(cdata.decode("utf-8"))
        elif ctype == BIN_CHUNK_TYPE:
            bin_blob = cdata

    if not gltf or not gltf.get("meshes"):
        return {"ok": False, "issues": ["EMPTY_GLTF_MESHES"]}

    issues: list[str] = []
    prim_count = 0
    draco_prim_count = 0
    uv2_prim_count = 0
    total_vertex_count = 0
    uv0_max_span = 0.0
    uv1_global_min = 999.0
    uv1_global_max = -999.0
    exts_used = set(gltf.get("extensionsUsed") or [])
    buffer_views = gltf.get("bufferViews") or []
    accessors = gltf.get("accessors") or []

    for mesh in gltf.get("meshes", []):
        mname = mesh.get("name", "mesh")
        for p_idx, prim in enumerate(mesh.get("primitives", [])):
            prim_count += 1
            attrs = prim.get("attributes", {})
            if "POSITION" in attrs and int(attrs["POSITION"]) < len(accessors):
                total_vertex_count += int(accessors[int(attrs["POSITION"])].get("count", 0))
            draco_ext = (prim.get("extensions") or {}).get("KHR_draco_mesh_compression")
            if draco_ext is not None:
                draco_prim_count += 1
                if "KHR_draco_mesh_compression" not in exts_used:
                    issues.append(f"UNDECLARED_DRACO_EXTENSION:{mname}[{p_idx}]")
                draco_attrs = draco_ext.get("attributes") or {}
                has_draco_uv2 = ("TEXCOORD_1" in attrs and "TEXCOORD_1" in draco_attrs)
                if has_draco_uv2:
                    uv2_prim_count += 1
                for req_attr in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1"):
                    if req_attr == "TEXCOORD_1" and allow_partial_uv2 and not has_draco_uv2:
                        continue
                    if req_attr not in attrs or req_attr not in draco_attrs:
                        issues.append(f"MISSING_ATTR:{mname}[{p_idx}].{req_attr}")
                    else:
                        acc = accessors[int(attrs[req_attr])]
                        if int(acc.get("count", 0)) <= 0:
                            issues.append(f"EMPTY_DRACO_ACCESSOR:{mname}[{p_idx}].{req_attr}")
                if "POSITION" in attrs:
                    p_acc = accessors[int(attrs["POSITION"])]
                    p_min = p_acc.get("min")
                    p_max = p_acc.get("max")
                    if (
                        not isinstance(p_min, list)
                        or not isinstance(p_max, list)
                        or len(p_min) != 3
                        or len(p_max) != 3
                        or any(not math.isfinite(float(v)) for v in (*p_min, *p_max))
                    ):
                        issues.append(f"NON_FINITE_POSITION_BOUNDS:{mname}[{p_idx}]")
                bv_idx = draco_ext.get("bufferView")
                if not isinstance(bv_idx, int) or bv_idx < 0 or bv_idx >= len(buffer_views):
                    issues.append(f"INVALID_DRACO_BUFFERVIEW:{mname}[{p_idx}]")
                else:
                    bv = buffer_views[bv_idx]
                    bv_off = int(bv.get("byteOffset", 0))
                    bv_len = int(bv.get("byteLength", 0))
                    if bv_len < 16 or bv_off + bv_len > len(bin_blob) or bin_blob[bv_off : bv_off + 5] != b"DRACO":
                        issues.append(f"CORRUPT_DRACO_BITSTREAM:{mname}[{p_idx}]")
                if "TEXCOORD_0" in attrs:
                    t0_acc = accessors[int(attrs["TEXCOORD_0"])]
                    if isinstance(t0_acc.get("min"), list) and isinstance(t0_acc.get("max"), list):
                        span0 = max(float(hi) - float(lo) for lo, hi in zip(t0_acc["min"], t0_acc["max"]))
                        uv0_max_span = max(uv0_max_span, span0)
                if "TEXCOORD_1" in attrs:
                    t1_acc = accessors[int(attrs["TEXCOORD_1"])]
                    if isinstance(t1_acc.get("min"), list) and isinstance(t1_acc.get("max"), list):
                        lo = min(float(v) for v in t1_acc["min"])
                        hi = max(float(v) for v in t1_acc["max"])
                        uv1_global_min = min(uv1_global_min, lo)
                        uv1_global_max = max(uv1_global_max, hi)
                        if lo < -0.005 or hi > 1.005:
                            issues.append(f"UV2_OUT_OF_UNIT_BOUNDS:{mname}[{p_idx}]:[{lo:.4f},{hi:.4f}]")
                continue

            if "TEXCOORD_1" in attrs:
                uv2_prim_count += 1
            for req_attr in ("POSITION", "NORMAL", "TANGENT", "TEXCOORD_0", "TEXCOORD_1"):
                if req_attr == "TEXCOORD_1" and allow_partial_uv2 and "TEXCOORD_1" not in attrs:
                    continue
                if req_attr not in attrs:
                    issues.append(f"MISSING_ATTR:{mname}[{p_idx}].{req_attr}")
            if "TANGENT" in attrs:
                _, tangs = _read_accessor_floats(gltf, bin_blob, attrs["TANGENT"])
                if any(not all(math.isfinite(c) for c in t) for t in tangs):
                    issues.append(f"NON_FINITE_TANGENT:{mname}[{p_idx}]")
            if "TEXCOORD_0" in attrs:
                _, uv0 = _read_accessor_floats(gltf, bin_blob, attrs["TEXCOORD_0"])
                us = [u[0] for u in uv0]
                vs = [u[1] for u in uv0]
                span0 = max(max(us) - min(us), max(vs) - min(vs)) if us else 0.0
                uv0_max_span = max(uv0_max_span, span0)
                if span0 <= 1e-4:
                    issues.append(f"DEGENERATE_TEXCOORD_0:{mname}[{p_idx}]")
            if "TEXCOORD_1" in attrs:
                _, uv1 = _read_accessor_floats(gltf, bin_blob, attrs["TEXCOORD_1"])
                us1 = [u[0] for u in uv1]
                vs1 = [u[1] for u in uv1]
                if not us1 or any(not (math.isfinite(u[0]) and math.isfinite(u[1])) for u in uv1):
                    issues.append(f"NON_FINITE_TEXCOORD_1:{mname}[{p_idx}]")
                else:
                    lo = min(min(us1), min(vs1))
                    hi = max(max(us1), max(vs1))
                    span1 = max(max(us1) - min(us1), max(vs1) - min(vs1))
                    uv1_global_min = min(uv1_global_min, lo)
                    uv1_global_max = max(uv1_global_max, hi)
                    if lo < -0.005 or hi > 1.005:
                        issues.append(f"UV2_OUT_OF_UNIT_BOUNDS:{mname}[{p_idx}]:[{lo:.4f},{hi:.4f}]")
                    if span1 <= 1e-4:
                        issues.append(f"DEGENERATE_TEXCOORD_1:{mname}[{p_idx}]:span={span1:.6f}")

    # Recover pre-Draco UV bounds recorded by `_run_inside_blender` when Draco accessors omit UV min/max
    manifest_candidate = glb_path.parent / "bake_manifest.json"
    if draco_prim_count > 0 and manifest_candidate.is_file():
        try:
            mf = json.loads(manifest_candidate.read_text(encoding="utf-8"))
            pre_uv = mf.get("preDracoUvStats") or {}
            if uv0_max_span == 0.0 and isinstance(pre_uv.get("uv0MaxSpan"), (int, float)):
                uv0_max_span = float(pre_uv["uv0MaxSpan"])
            if uv1_global_max < -900.0 and isinstance(pre_uv.get("uv1Bounds"), list) and len(pre_uv["uv1Bounds"]) == 2:
                uv1_global_min = float(pre_uv["uv1Bounds"][0])
                uv1_global_max = float(pre_uv["uv1Bounds"][1])
                if uv1_global_min < -0.005 or uv1_global_max > 1.005:
                    issues.append(f"UV2_OUT_OF_UNIT_BOUNDS:preDraco:[{uv1_global_min:.4f},{uv1_global_max:.4f}]")
        except Exception:
            pass

    if allow_partial_uv2 and uv2_prim_count == 0:
        issues.append("NO_PRIMITIVES_CARRY_TEXCOORD_1")
    if max_multipass_verts > 0 and total_vertex_count > max_multipass_verts:
        issues.append(f"MULTIPASS_VERTEX_BUDGET_EXCEEDED:verts={total_vertex_count}>max={max_multipass_verts}")

    if uv1_global_max > -900.0 and (uv1_global_max - uv1_global_min) < 0.15:
        issues.append(f"UV2_COLLAPSED_ISLAND:global_span={uv1_global_max - uv1_global_min:.4f}")

    if not allow_atlas_uv0 and draco_prim_count == 0 and uv0_max_span < 1.05:
        issues.append(f"UV0_NOT_TILED_METRIC:span={uv0_max_span:.4f}")
    elif not allow_atlas_uv0 and draco_prim_count > 0 and uv0_max_span > 0.0 and uv0_max_span < 1.05:
        issues.append(f"UV0_NOT_TILED_METRIC:span={uv0_max_span:.4f}")

    lm_stats: dict[str, object] = {}
    if lightmap_png_path is not None:
        if not lightmap_png_path.is_file():
            issues.append(f"MISSING_LIGHTMAP_PNG:{lightmap_png_path.name}")
        else:
            lw, lh, lrgba = decode_rgba8_png(lightmap_png_path.read_bytes())
            lumas = sorted(
                int(round(0.2126 * lrgba[i] + 0.7152 * lrgba[i + 1] + 0.0722 * lrgba[i + 2]))
                for i in range(0, len(lrgba), 4)
            )
            n = len(lumas)
            p5 = lumas[int(n * 0.05)]
            p50 = lumas[int(n * 0.50)]
            p95 = lumas[int(n * 0.95)]
            lm_stats = {"width": lw, "height": lh, "p5": p5, "p50": p50, "p95": p95, "span": p95 - p5}
            if p95 <= 12 or (p95 - p5) < 16:
                issues.append(f"FLAT_OR_BLACK_LIGHTMAP:p5={p5},p95={p95}")

    ao_stats: dict[str, object] = {}
    if ao_png_path is not None:
        if not ao_png_path.is_file():
            issues.append(f"MISSING_AO_PNG:{ao_png_path.name}")
        else:
            aw, ah, argba = decode_rgba8_png(ao_png_path.read_bytes())
            alumas = sorted(argba[i] for i in range(0, len(argba), 4))
            an = len(alumas)
            ap5 = alumas[int(an * 0.05)]
            ap50 = alumas[int(an * 0.50)]
            ap95 = alumas[int(an * 0.95)]
            ao_stats = {"width": aw, "height": ah, "p5": ap5, "p50": ap50, "p95": ap95, "span": ap95 - ap5}
            if ap95 <= 12:
                issues.append(f"FLAT_OR_BLACK_AO_MAP:p5={ap5},p95={ap95}")

    splat_stats: dict[str, object] = {}
    if splatmap_png_path is not None:
        if not splatmap_png_path.is_file():
            issues.append(f"MISSING_SPLATMAP_PNG:{splatmap_png_path.name}")
        else:
            sw, sh, srgba = decode_rgba8_png(splatmap_png_path.read_bytes())
            ch_sums = [0, 0, 0, 0]
            for i in range(0, len(srgba), 4):
                for c in range(4):
                    if srgba[i + c] >= 40:
                        ch_sums[c] += 1
            splat_stats = {"width": sw, "height": sh, "activeBiomePixels": ch_sums}
            if sum(1 for cnt in ch_sums if cnt > 0) < 3:
                issues.append(f"SPLATMAP_MISSING_BIOME_VARIETY:{ch_sums}")

    height_stats: dict[str, object] = {}
    if heightmap_png_path is not None:
        if not heightmap_png_path.is_file():
            issues.append(f"MISSING_HEIGHTMAP_PNG:{heightmap_png_path.name}")
        else:
            hw, hh, hrgba = decode_rgba8_png(heightmap_png_path.read_bytes())
            elevs = sorted(hrgba[i] for i in range(0, len(hrgba), 4))
            slopes = sorted(hrgba[i + 1] for i in range(0, len(hrgba), 4))
            hn = len(elevs)
            hp5, hp95 = elevs[int(hn * 0.05)], elevs[int(hn * 0.95)]
            sp95 = slopes[int(hn * 0.95)]
            height_stats = {
                "width": hw,
                "height": hh,
                "elevP5": hp5,
                "elevP95": hp95,
                "elevSpan": hp95 - hp5,
                "slopeP95": sp95,
            }
            if (hp95 - hp5) < 20 or sp95 < 8:
                issues.append(f"FLAT_OR_CORRUPT_HEIGHT_SLOPE_MAP:elevSpan={hp95 - hp5},slopeP95={sp95}")

    return {
        "ok": len(issues) == 0,
        "primitiveCount": prim_count,
        "dracoPrimitiveCount": draco_prim_count,
        "uv2PrimitiveCount": uv2_prim_count,
        "totalVertexCount": total_vertex_count,
        "uv0MaxSpan": round(uv0_max_span, 4),
        "uv1Bounds": [round(uv1_global_min, 4), round(uv1_global_max, 4)] if uv1_global_max > -900.0 else [],
        "lightmap": lm_stats,
        "aoMap": ao_stats,
        "splatmap": splat_stats,
        "heightMap": height_stats,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# 4. Headless Blender 4.5.x Internal Baker (`_blender-internal-bake`)
# ---------------------------------------------------------------------------

def _canyon_center_z(x: float) -> float:
    return 3.15 * math.sin(0.18 * x) + 1.25 * math.sin(0.39 * x + 0.65)


def _canyon_height_and_weights(x: float, z: float) -> tuple[float, tuple[int, int, int, int]]:
    zc = _canyon_center_z(x)
    dz = z - zc
    abs_d = abs(dz)
    # Asymmetric meandering river channel + cobble road bench + mossy outer ridge
    asym = 1.0 + 0.18 * math.sin(0.27 * x - 0.4) * (1.0 if dz >= 0 else -1.0)
    d_eff = abs_d / max(0.65, asym)
    river_t = _smoothstep(1.6, 3.6, d_eff)
    ridge_t = _smoothstep(7.2, 12.5, d_eff)
    micro = 0.22 * math.sin(0.45 * x) * math.cos(0.38 * z)
    y = -1.25 * (1.0 - river_t) + 2.65 * ridge_t + micro * river_t

    w_silt = 1.0 - river_t
    w_bank = _smoothstep(1.4, 3.2, d_eff) * (1.0 - _smoothstep(3.8, 5.6, d_eff))
    w_cobble = _smoothstep(3.4, 5.2, d_eff) * (1.0 - _smoothstep(6.8, 8.6, d_eff))
    w_moss = _smoothstep(6.6, 9.4, d_eff)
    tot = max(1e-5, w_cobble + w_moss + w_bank + w_silt)
    r = int(round(255.0 * w_cobble / tot))
    g = int(round(255.0 * w_moss / tot))
    b = int(round(255.0 * w_bank / tot))
    a = max(0, min(255, 255 - (r + g + b)))
    return y, (r, g, b, a)


def bake_meandering_splatmap_png(size: int = 256, extent_m: float = 28.0) -> bytes:
    """Encode RGBA8 4-biome splatmap aligned to glTF flipY=false (`v = (z + half) / extent`, row 0 = -half)."""
    rgba = bytearray(size * size * 4)
    half = extent_m * 0.5
    for py in range(size):
        z = ((py + 0.5) / size * 2.0 - 1.0) * half
        for px in range(size):
            x = ((px + 0.5) / size * 2.0 - 1.0) * half
            _, (r, g, b, a) = _canyon_height_and_weights(x, z)
            off = (py * size + px) * 4
            rgba[off] = r
            rgba[off + 1] = g
            rgba[off + 2] = b
            rgba[off + 3] = a
    return encode_rgba8_png(size, size, rgba)


def bake_meandering_height_slope_png(
    size: int = 256,
    extent_m: float = 28.0,
    water_y: float = -0.35,
) -> tuple[bytes, tuple[float, float]]:
    """Bake analytical R=elevation, G=slope, B=waterDepth RGBA8 PNG aligned to glTF flipY=false (`v = (z+half)/extent`).
    Eliminates screen-space depth stalls for Beer-Lambert river absorption & shoreline foam in WebGPU/TSL, Unity, and UE5.
    """
    half = extent_m * 0.5
    step = extent_m / max(1, size)
    grid_h = [[0.0] * size for _ in range(size)]
    h_min = 1e9
    h_max = -1e9
    for py in range(size):
        z = ((py + 0.5) / size * 2.0 - 1.0) * half
        for px in range(size):
            x = ((px + 0.5) / size * 2.0 - 1.0) * half
            y_val, _ = _canyon_height_and_weights(x, z)
            grid_h[py][px] = y_val
            if y_val < h_min:
                h_min = y_val
            if y_val > h_max:
                h_max = y_val
    span = max(1e-4, h_max - h_min)
    rgba = bytearray(size * size * 4)
    for py in range(size):
        py0 = max(0, py - 1)
        py1 = min(size - 1, py + 1)
        dz_m = max(1e-4, (py1 - py0) * step)
        for px in range(size):
            px0 = max(0, px - 1)
            px1 = min(size - 1, px + 1)
            dx_m = max(1e-4, (px1 - px0) * step)
            dh_dx = (grid_h[py][px1] - grid_h[py][px0]) / dx_m
            dh_dz = (grid_h[py1][px] - grid_h[py0][px]) / dz_m
            grad = math.hypot(dh_dx, dh_dz)
            h_norm = max(0.0, min(1.0, (grid_h[py][px] - h_min) / span))
            s_norm = max(0.0, min(1.0, grad / 1.75))
            depth_norm = max(0.0, min(1.0, (water_y - grid_h[py][px]) / 2.0))
            off = (py * size + px) * 4
            rgba[off] = int(round(h_norm * 255.0))
            rgba[off + 1] = int(round(s_norm * 255.0))
            rgba[off + 2] = int(round(depth_norm * 255.0))
            rgba[off + 3] = 255
    return encode_rgba8_png(size, size, rgba), (round(h_min, 4), round(h_max, 4))


def _run_inside_blender(
    out_dir: Path,
    *,
    bake_res: int,
    samples: int,
    sculpt_once: bool,
    input_glb: Path | None = None,
    out_glb: Path | None = None,
    indirect_only: bool = True,
    preserve_color_bleed: bool = True,
    hdr_max: float = 0.0,
    allow_input_sculpt: bool = False,
    export_draco: bool = False,
) -> dict[str, object]:
    import bmesh  # type: ignore[import-not-found]
    import bpy  # type: ignore[import-not-found]
    from mathutils import Vector  # type: ignore[import-not-found]

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = max(8, int(samples))
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 4
    scene.cycles.use_denoising = False

    chosen_dev = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type != "CPU"]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type != "CPU"
                    scene.cycles.device = "GPU"
                    chosen_dev = f"{backend}:{gpus[0].name}"
                    break
            except Exception:
                continue
    except Exception:
        scene.cycles.device = "CPU"

    # 1. World sky dome + golden-hour directional bounce sun
    # Note: In Cycles DIFFUSE bake with use_pass_direct=False (--indirect-only), direct sky/sun hits are excluded
    # so hybrid scenes with a realtime DirectionalLight never double-count direct sun; strong sun energy drives
    # multi-bounce warm ground/wall indirect irradiance into shadowed arches, alcoves, and canyon banks.
    world = bpy.data.worlds.new("AAA_GI_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs[0].default_value = (0.28, 0.38, 0.58, 1.0)
        bg.inputs[1].default_value = 1.35 if indirect_only else 1.15

    sun_data = bpy.data.lights.new("GoldenSun", type="SUN")
    sun_data.energy = 14.5 if indirect_only else 4.6
    sun_data.color = (1.0, 0.84, 0.64)
    sun_data.angle = math.radians(3.5)
    sun_obj = bpy.data.objects.new("GoldenSun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(52.0), math.radians(14.0), math.radians(-36.0))

    extent = 28.0
    saved_mats: dict[str, list] = {}
    saved_poly_mat_indices: dict[str, list[int]] = {}
    stage_objs: list = []

    if input_glb is not None:
        # 2A. Import existing downstream static scene / architecture GLB (FPS-LIke / MOBA-Like / SRR)
        bpy.ops.import_scene.gltf(filepath=str(input_glb.resolve()))
        # Remove any imported punctual lights/cameras so helper bake lighting stays controlled
        for extra_obj in [o for o in list(scene.objects) if o != sun_obj and o.type in {"LIGHT", "CAMERA"}]:
            bpy.data.objects.remove(extra_obj, do_unlink=True)
        stage_objs = [o for o in scene.objects if o.type == "MESH" and o.data is not None and len(o.data.polygons) > 0]
        if not stage_objs:
            raise RuntimeError(f"EMPTY_INPUT_GLB_MESHES:{input_glb.name}")
        welded_verts_total = 0
        sharp_thr = math.radians(42.0)
        for o in stage_objs:
            o.hide_viewport = False
            o.hide_render = False
            if o.name not in scene.collection.objects:
                try:
                    scene.collection.objects.link(o)
                except RuntimeError:
                    pass
            if o.data.users > 1:
                o.data = o.data.copy()
            saved_mats[o.name] = list(o.data.materials)
            if not o.data.uv_layers:
                o.data.uv_layers.new(name="UVMap")
            # Weld coincident Draco/glTF split corner vertices (preserving per-loop UV0 & sharp hard-surface edges)
            # so smart_project builds contiguous architectural islands instead of 10k zero-area micro-triangles (FPS-LIke R834)
            bm_w = bmesh.new()
            bm_w.from_mesh(o.data)
            v_before = len(bm_w.verts)
            bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts[:], dist=1e-4)
            welded_verts_total += max(0, v_before - len(bm_w.verts))
            ngon_faces = [f for f in bm_w.faces if len(f.verts) > 4]
            if ngon_faces:
                bmesh.ops.triangulate(bm_w, faces=ngon_faces)
            bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces[:])
            for f in bm_w.faces:
                f.smooth = True
            for e in bm_w.edges:
                if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) >= sharp_thr:
                    e.smooth = False
                else:
                    e.smooth = True
            bm_w.to_mesh(o.data)
            bm_w.free()
            o.data.update()
            saved_poly_mat_indices[o.name] = [int(poly.material_index) for poly in o.data.polygons]

        stamp_meta = {SCULPT_STAMP_KEY: int(stage_objs[0].get(SCULPT_STAMP_KEY, 0))}
        stamp_res = apply_sculpt_stamp_state(
            stamp_meta,
            sculpt_once=sculpt_once,
            external_world_arch=(not allow_input_sculpt),
        )
        if stamp_res.get("applied"):
            stage_objs[0][SCULPT_STAMP_KEY] = stamp_meta[SCULPT_STAMP_KEY]
    else:
        welded_verts_total = 0
        # 2B. Build organic meandering canyon terrain + warm sandstone archway bounce pillars (joined static receiver)
        bm = bmesh.new()
        uv0_layer = bm.loops.layers.uv.new("UVMap")
        grid_n = 36
        half = extent * 0.5
        verts_grid = []
        for iz in range(grid_n + 1):
            z = -half + extent * (iz / grid_n)
            row = []
            for ix in range(grid_n + 1):
                x = -half + extent * (ix / grid_n)
                y_up, _ = _canyon_height_and_weights(x, z)
                # Blender internal Z-up: (x, -z, y_up) -> exports to glTF Y-up (x, y_up, z)
                v = bm.verts.new((x, -z, y_up))
                row.append((v, x, z))
            verts_grid.append(row)

        for iz in range(grid_n):
            for ix in range(grid_n):
                v00, x00, z00 = verts_grid[iz][ix]
                v10, x10, z10 = verts_grid[iz][ix + 1]
                v11, x11, z11 = verts_grid[iz + 1][ix + 1]
                v01, x01, z01 = verts_grid[iz + 1][ix]
                f = bm.faces.new((v00, v10, v11, v01))
                f.smooth = True
                for loop, (lx, lz) in zip(f.loops, ((x00, z00), (x10, z10), (x11, z11), (x01, z01))):
                    # Metric tiled UV0 (0.42 repeats/meter -> span ~11.7 > 1.0)
                    loop[uv0_layer].uv = (lx * 0.42, lz * 0.42)

        # Add two arched tactical/sanctuary stone pillars beside the cobble lane to cast real indirect bounce & AO
        for side in (-1.0, 1.0):
            px = side * 4.2
            pz = _canyon_center_z(px) + side * 5.2
            py_base, _ = _canyon_height_and_weights(px, pz)
            box = bmesh.ops.create_cube(bm, size=1.0)
            pillar_verts = box["verts"]
            for v in pillar_verts:
                v.co.x = v.co.x * 1.45 + px
                v.co.y = v.co.y * 1.45 - pz
                v.co.z = (v.co.z + 0.5) * 3.8 + py_base - 0.15
            for f in bm.faces:
                if all(v in pillar_verts for v in f.verts):
                    f.smooth = True
                    n = f.normal
                    for loop in f.loops:
                        co = loop.vert.co
                        if abs(n.z) > 0.7:
                            loop[uv0_layer].uv = (co.x * 0.5, co.y * 0.5)
                        else:
                            loop[uv0_layer].uv = ((co.x + co.y) * 0.5, co.z * 0.5)

        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

        me = bpy.data.meshes.new("MeanderingCanyonStage_Mesh")
        bm.to_mesh(me)
        bm.free()
        stage_obj = bpy.data.objects.new("MeanderingCanyonStage", me)
        scene.collection.objects.link(stage_obj)

        # Enforce --sculpt-once idempotency stamp on the Blender object
        stamp_meta = {SCULPT_STAMP_KEY: int(stage_obj.get(SCULPT_STAMP_KEY, 0))}
        stamp_res = apply_sculpt_stamp_state(stamp_meta, sculpt_once=sculpt_once)
        stage_obj[SCULPT_STAMP_KEY] = stamp_meta[SCULPT_STAMP_KEY]

        # Headless-safe sharp edges + WeightedNormal (never call shade_auto_smooth in --factory-startup)
        bpy.ops.object.select_all(action="DESELECT")
        stage_obj.select_set(True)
        bpy.context.view_layer.objects.active = stage_obj

        bm2 = bmesh.new()
        bm2.from_mesh(stage_obj.data)
        thr = math.radians(44.0)
        for f in bm2.faces:
            f.smooth = True
        for e in bm2.edges:
            if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) >= thr:
                e.smooth = False
            else:
                e.smooth = True
        bm2.to_mesh(stage_obj.data)
        bm2.free()

        wn = stage_obj.modifiers.new(name="AAA_WeightedNormal", type="WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA_WITH_ANGLE"
        wn.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=wn.name)
        stage_objs = [stage_obj]

    # 3. Create non-overlapping second UV channel `LightmapUV` (exported as glTF TEXCOORD_1 / Three.js uv1)
    # Multi-object Edit Mode packs all static meshes into ONE shared non-overlapping [0, 1] LightmapUV atlas!
    total_faces = sum(len(o.data.polygons) for o in stage_objs)
    uv2_island_margin = compute_adaptive_uv2_island_margin(bake_res, total_faces)
    bpy.ops.object.select_all(action="DESELECT")
    for o in stage_objs:
        if "LightmapUV" in o.data.uv_layers:
            lm_uv = o.data.uv_layers["LightmapUV"]
        else:
            lm_uv = o.data.uv_layers.new(name="LightmapUV")
        o.data.uv_layers.active = lm_uv
        lm_uv.active_render = True
        o.select_set(True)
    bpy.context.view_layer.objects.active = stage_objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(66.0),
        island_margin=uv2_island_margin,
        area_weight=1.0,
        scale_to_bounds=True,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Compute world AABB across stage_objs to position bounce reflectors around any external GLB scale
    bb_min = [1e9, 1e9, 1e9]
    bb_max = [-1e9, -1e9, -1e9]
    for o in stage_objs:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            for axis in range(3):
                bb_min[axis] = min(bb_min[axis], float(wc[axis]))
                bb_max[axis] = max(bb_max[axis], float(wc[axis]))
    cx = 0.5 * (bb_min[0] + bb_max[0])
    cy = 0.5 * (bb_min[1] + bb_max[1])
    span_x = max(4.0, bb_max[0] - bb_min[0])
    span_y = max(4.0, bb_max[1] - bb_min[1])
    span_z = max(2.5, bb_max[2] - bb_min[2])

    # 4. Warm bounce reflector proxies + neutral irradiance collector material for Cycles Lightmap GI bake
    helper_objs: list = []
    bounce_mat = bpy.data.materials.new("WarmTerracottaReflector")
    bounce_mat.use_nodes = True
    b_bsdf = bounce_mat.node_tree.nodes.get("Principled BSDF")
    if b_bsdf is not None:
        b_bsdf.inputs["Base Color"].default_value = (0.76, 0.44, 0.26, 1.0)
        b_bsdf.inputs["Roughness"].default_value = 0.85

    bounce_wall_data = bpy.data.meshes.new("WarmBounceReflector_Mesh")
    bm_b = bmesh.new()
    bmesh.ops.create_cube(bm_b, size=1.0)
    wall_y = bb_min[1] - max(1.2, 0.18 * span_y)
    for v in bm_b.verts:
        v.co = Vector((cx + v.co.x * span_x * 0.9, wall_y + v.co.y * 0.5, bb_min[2] + (v.co.z + 0.5) * span_z * 1.15))
    bm_b.to_mesh(bounce_wall_data)
    bm_b.free()
    bounce_obj = bpy.data.objects.new("WarmBounceReflector", bounce_wall_data)
    scene.collection.objects.link(bounce_obj)
    bounce_obj.data.materials.append(bounce_mat)
    helper_objs.append(bounce_obj)

    if input_glb is not None:
        # Provide warm sunlit courtyard/lane ground plane below standalone architecture GLBs for upward bounce
        ground_data = bpy.data.meshes.new("WarmGroundBounce_Mesh")
        bm_g = bmesh.new()
        bmesh.ops.create_cube(bm_g, size=1.0)
        for v in bm_g.verts:
            v.co = Vector((cx + v.co.x * span_x * 2.2, cy + v.co.y * span_y * 2.2, bb_min[2] - 0.12 + v.co.z * 0.16))
        bm_g.to_mesh(ground_data)
        bm_g.free()
        ground_obj = bpy.data.objects.new("WarmGroundBounce", ground_data)
        scene.collection.objects.link(ground_obj)
        ground_mat = bpy.data.materials.new("WarmLimestoneGroundBounce")
        ground_mat.use_nodes = True
        g_bsdf = ground_mat.node_tree.nodes.get("Principled BSDF")
        if g_bsdf is not None:
            g_bsdf.inputs["Base Color"].default_value = (0.72, 0.62, 0.48, 1.0)
            g_bsdf.inputs["Roughness"].default_value = 0.88
        ground_obj.data.materials.append(ground_mat)
        helper_objs.append(ground_obj)

    use_hdr_float = hdr_max > 0.0
    bake_img = bpy.data.images.new(
        "Lightmap_GI_2K", width=bake_res, height=bake_res, alpha=False, float_buffer=use_hdr_float
    )
    ao_img = bpy.data.images.new("Lightmap_AO_2K", width=bake_res, height=bake_res, alpha=False, float_buffer=False)
    bake_mat = bpy.data.materials.new("StageNeutralIrradianceCollector")
    bake_mat.use_nodes = True
    nt = bake_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is not None:
        # Neutral diffuse collector prevents Metallic->0 blackening and Albedo^2 darkening
        bsdf.inputs["Base Color"].default_value = (0.82, 0.80, 0.78, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.96
        bsdf.inputs["Metallic"].default_value = 0.0

    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "LightmapUV"
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = bake_img
    nt.links.new(uv_node.outputs["UV"], tex_node.inputs["Vector"])
    for n in nt.nodes:
        n.select = False
    tex_node.select = True
    nt.nodes.active = tex_node

    # AAA Lightmass Hygiene: on --input-glb with --preserve-color-bleed, keep original
    # materials so terracotta walls & emissive braziers bounce real colored GI, while temporarily disconnecting
    # micro Normal Map links (zero normal-map bake streaks!) and clamping Metallic=0.0 (zero metallic blackening!).
    saved_normal_links: list[tuple[object, object, object]] = []
    saved_metal_links: list[tuple[object, object, object]] = []
    saved_metal_vals: list[tuple[object, float]] = []
    temp_bake_nodes: list[tuple[object, object, object]] = []
    temp_uv0_pin_nodes: list[tuple[object, object]] = []
    use_inplace_hygiene = bool(input_glb is not None and preserve_color_bleed)
    uv0_default_name = stage_objs[0].data.uv_layers[0].name if stage_objs[0].data.uv_layers else "UVMap"

    def _save_blender_image_png_guaranteed(img_obj, dst_path: Path, *, srgb_encode: bool) -> None:
        dst_path = dst_path.resolve()
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        img_obj.filepath_raw = str(dst_path)
        img_obj.file_format = "PNG"
        try:
            img_obj.save()
        except Exception:
            pass
        if not dst_path.is_file() or dst_path.stat().st_size < 64:
            w_i, h_i = int(img_obj.size[0]), int(img_obj.size[1])
            raw_f = [0.0] * (w_i * h_i * 4)
            img_obj.pixels.foreach_get(raw_f)
            enc = encode_hdr_irradiance_rgba8(raw_f, max_hdr=1.0) if srgb_encode else bytearray(w_i * h_i * 4)
            if not srgb_encode:
                for p_i in range(0, len(raw_f), 4):
                    for c_i in range(3):
                        v_f = raw_f[p_i + c_i]
                        safe_v = v_f if (math.isfinite(v_f) and v_f > 0.0) else 0.0
                        enc[p_i + c_i] = max(0, min(255, int(round(min(1.0, safe_v) * 255.0))))
                    enc[p_i + 3] = 255
            row_stride = w_i * 4
            top_down = bytearray(len(enc))
            for ry_i in range(h_i):
                s_off = (h_i - 1 - ry_i) * row_stride
                d_off = ry_i * row_stride
                top_down[d_off : d_off + row_stride] = enc[s_off : s_off + row_stride]
            dst_path.write_bytes(encode_rgba8_png(w_i, h_i, top_down))

    bpy.ops.object.select_all(action="DESELECT")
    if use_inplace_hygiene:
        seen_mats: set[str] = set()
        for o in stage_objs:
            if not o.data.materials or all(m is None for m in o.data.materials):
                o.data.materials.clear()
                o.data.materials.append(bake_mat)
            else:
                for slot_idx, m in enumerate(list(o.data.materials)):
                    if m is None:
                        o.data.materials[slot_idx] = bake_mat
                        continue
                    if m.name in seen_mats:
                        continue
                    seen_mats.add(m.name)
                    m.use_nodes = True
                    nt_m = m.node_tree
                    for node in list(nt_m.nodes):
                        if node.type == "TEX_IMAGE":
                            vec_in = node.inputs.get("Vector")
                            if vec_in is not None and not vec_in.is_linked:
                                pin_uv = nt_m.nodes.new("ShaderNodeUVMap")
                                pin_uv.uv_map = uv0_default_name
                                nt_m.links.new(pin_uv.outputs["UV"], vec_in)
                                temp_uv0_pin_nodes.append((nt_m, pin_uv))
                        elif node.type == "BSDF_PRINCIPLED":
                            n_in = node.inputs.get("Normal")
                            if n_in is not None and n_in.is_linked:
                                for lk in list(n_in.links):
                                    saved_normal_links.append((nt_m, lk.from_socket, n_in))
                                    nt_m.links.remove(lk)
                            m_in = node.inputs.get("Metallic")
                            if m_in is not None:
                                if m_in.is_linked:
                                    for lk in list(m_in.links):
                                        saved_metal_links.append((nt_m, lk.from_socket, m_in))
                                        nt_m.links.remove(lk)
                                saved_metal_vals.append((m_in, float(m_in.default_value)))
                                m_in.default_value = 0.0
                    u_n = nt_m.nodes.new("ShaderNodeUVMap")
                    u_n.uv_map = "LightmapUV"
                    t_n = nt_m.nodes.new("ShaderNodeTexImage")
                    t_n.name = "__A1DBV_BAKE_TARGET__"
                    t_n.image = bake_img
                    nt_m.links.new(u_n.outputs["UV"], t_n.inputs["Vector"])
                    for node in nt_m.nodes:
                        node.select = False
                    t_n.select = True
                    nt_m.nodes.active = t_n
                    temp_bake_nodes.append((nt_m, u_n, t_n))
            o.select_set(True)
    else:
        for o in stage_objs:
            if len(o.data.materials) == 0:
                o.data.materials.append(bake_mat)
            else:
                for slot_idx in range(len(o.data.materials)):
                    o.data.materials[slot_idx] = bake_mat
            o.select_set(True)
    bpy.context.view_layer.objects.active = stage_objs[0]

    # Step 4A: Bake pure indirect GI by default (`use_pass_direct=False` prevents double-counting realtime sun!)
    scene.render.bake.use_clear = True
    scene.render.bake.use_pass_direct = not indirect_only
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    scene.render.bake.margin = max(2, min(8, bake_res // 128))
    bpy.ops.object.bake(type="DIFFUSE")

    # Save baked lightmap PNG to disk BEFORE clean glTF PBR material assignment (prevents 0-byte black PNG trap)
    lm_path = (out_dir / "lightmap_gi.png").resolve()
    if use_hdr_float:
        raw_px = [0.0] * (bake_res * bake_res * 4)
        bake_img.pixels.foreach_get(raw_px)
        enc_rgba = encode_hdr_irradiance_rgba8(raw_px, max_hdr=hdr_max)
        # Blender stores pixels bottom-up; PNG rows are top-down -> flip Y rows so glTF flipY=false matches 1:1
        row_b = bake_res * 4
        flipped = bytearray(len(enc_rgba))
        for ry in range(bake_res):
            src_r = (bake_res - 1 - ry) * row_b
            dst_r = ry * row_b
            flipped[dst_r : dst_r + row_b] = enc_rgba[src_r : src_r + row_b]
        lm_path.write_bytes(encode_rgba8_png(bake_res, bake_res, flipped))
    else:
        _save_blender_image_png_guaranteed(bake_img, lm_path, srgb_encode=True)

    # Step 4B: Bake decoupled ambient occlusion (`ao_map.png`) on `LightmapUV` with helper walls hidden
    # so runtime never binds `lightmap_gi.png` to both `aoNode`/`aoMap` and `lightMap` (preventing 8x dark crush)
    for h in helper_objs:
        h.hide_render = True
    tex_node.image = ao_img
    for n in nt.nodes:
        n.select = False
    tex_node.select = True
    nt.nodes.active = tex_node
    for nt_m, _u_n, t_n in temp_bake_nodes:
        t_n.image = ao_img
        for node in nt_m.nodes:
            node.select = False
        t_n.select = True
        nt_m.nodes.active = t_n
    bpy.ops.object.bake(type="AO")
    ao_path = (out_dir / "ao_map.png").resolve()
    _save_blender_image_png_guaranteed(ao_img, ao_path, srgb_encode=False)

    # Clean up temporary bake nodes & restore micro Normal links + Metallic inputs before glTF export
    for nt_m, u_n, t_n in temp_bake_nodes:
        nt_m.nodes.remove(t_n)
        nt_m.nodes.remove(u_n)
    for nt_m, pin_uv in temp_uv0_pin_nodes:
        nt_m.nodes.remove(pin_uv)
    for m_in, orig_val in saved_metal_vals:
        m_in.default_value = orig_val
    for nt_m, from_sock, to_sock in saved_metal_links:
        nt_m.links.new(from_sock, to_sock)
    for nt_m, from_sock, to_sock in saved_normal_links:
        nt_m.links.new(from_sock, to_sock)

    # Remove bounce-only helper proxies & bake sun before exporting clean runtime GLB
    for h in helper_objs:
        bpy.data.objects.remove(h, do_unlink=True)
    bpy.data.objects.remove(sun_obj, do_unlink=True)

    # Restore original PBR materials WITHOUT calling `o.data.materials.clear()` (which resets poly.material_index=0!)
    if input_glb is not None:
        fallback_mat = None
        for o in stage_objs:
            orig_list = saved_mats.get(o.name, [])
            if orig_list and any(m is not None for m in orig_list):
                while len(o.data.materials) < len(orig_list):
                    o.data.materials.append(None)
                for slot_idx, orig_m in enumerate(orig_list):
                    if orig_m is not None:
                        o.data.materials[slot_idx] = orig_m
                    else:
                        if fallback_mat is None:
                            fallback_mat = bpy.data.materials.new("ImportedStage_PBR")
                            fallback_mat.use_nodes = True
                        o.data.materials[slot_idx] = fallback_mat
                saved_indices = saved_poly_mat_indices.get(o.name)
                if saved_indices and len(saved_indices) == len(o.data.polygons):
                    max_slot = max(0, len(orig_list) - 1)
                    for poly, m_idx in zip(o.data.polygons, saved_indices):
                        poly.material_index = max(0, min(max_slot, int(m_idx)))
            else:
                if fallback_mat is None:
                    fallback_mat = bpy.data.materials.new("ImportedStage_PBR")
                    fallback_mat.use_nodes = True
                if len(o.data.materials) == 0:
                    o.data.materials.append(fallback_mat)
                else:
                    o.data.materials[0] = fallback_mat
    else:
        runtime_mat = bpy.data.materials.new("MeanderingCanyon_PBR")
        runtime_mat.use_nodes = True
        r_bsdf = runtime_mat.node_tree.nodes.get("Principled BSDF")
        if r_bsdf is not None:
            r_bsdf.inputs["Base Color"].default_value = (0.58, 0.55, 0.50, 1.0)
            r_bsdf.inputs["Roughness"].default_value = 0.84
            r_bsdf.inputs["Metallic"].default_value = 0.04
        for o in stage_objs:
            o.data.materials.clear()
            o.data.materials.append(runtime_mat)

    if out_glb is not None:
        glb_path = out_glb.resolve()
        glb_path.parent.mkdir(parents=True, exist_ok=True)
    elif input_glb is not None:
        glb_path = out_dir / f"{input_glb.stem}_uv2_gi.glb"
    else:
        glb_path = out_dir / "meandering_canyon_uv2_gi.glb"

    # Compute exact pre-Draco UV0 span & UV1 [0,1] bounds, then restore UV0 as active_render for glTF TEXCOORD_0
    pre_uv0_span = 0.0
    pre_uv1_min = 999.0
    pre_uv1_max = -999.0
    for o in stage_objs:
        if len(o.data.uv_layers) >= 1:
            uv0_d = o.data.uv_layers[0].data
            if len(uv0_d) > 0:
                u0s = [lp.uv[0] for lp in uv0_d]
                v0s = [lp.uv[1] for lp in uv0_d]
                pre_uv0_span = max(pre_uv0_span, max(u0s) - min(u0s), max(v0s) - min(v0s))
            o.data.uv_layers[0].active_render = True
            o.data.uv_layers.active_index = 0
        if "LightmapUV" in o.data.uv_layers:
            uv1_d = o.data.uv_layers["LightmapUV"].data
            if len(uv1_d) > 0:
                u1s = [lp.uv[0] for lp in uv1_d]
                v1s = [lp.uv[1] for lp in uv1_d]
                # Blender V flips to 1 - V in glTF Y-up UV export; both lie inside [0, 1]
                pre_uv1_min = min(pre_uv1_min, min(u1s), min(1.0 - v for v in v1s))
                pre_uv1_max = max(pre_uv1_max, max(u1s), max(1.0 - v for v in v1s))

    bpy.ops.object.select_all(action="DESELECT")
    for o in stage_objs:
        o.select_set(True)
    export_kwargs: dict[str, object] = {
        "filepath": str(glb_path),
        "export_format": "GLB",
        "use_selection": (input_glb is None),
        "export_yup": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_tangents": (not export_draco),
        "export_materials": "EXPORT",
    }
    if export_draco:
        export_kwargs["export_draco_mesh_compression_enable"] = True
        export_kwargs["export_draco_mesh_compression_level"] = 6
    bpy.ops.export_scene.gltf(**export_kwargs)

    splat_path = out_dir / "splatmap_rgba.png"
    splat_path.write_bytes(bake_meandering_splatmap_png(size=256, extent_m=extent))
    height_path = out_dir / "height_slope_map.png"
    height_png, height_range = bake_meandering_height_slope_png(size=256, extent_m=extent)
    height_path.write_bytes(height_png)
    vfx_path = out_dir / "muzzle_smoke_curl_4x4.png"
    vfx_path.write_bytes(synthesize_curl_smoke_flipbook(grid=4, tile_size=128))

    manifest = {
        "mode": "external_glb" if input_glb is not None else "synthetic_canyon",
        "indirectOnly": indirect_only,
        "preserveColorBleed": use_inplace_hygiene,
        "dracoExported": export_draco,
        "weldedSplitVertices": welded_verts_total,
        "uv2IslandMargin": uv2_island_margin,
        "preDracoUvStats": {
            "uv0MaxSpan": round(pre_uv0_span, 4),
            "uv1Bounds": [round(pre_uv1_min, 4), round(pre_uv1_max, 4)] if pre_uv1_max > -900.0 else [],
        },
        "disconnectedNormalLinks": len(saved_normal_links),
        "clampedMetallicSockets": len(saved_metal_vals),
        "lightmapMaxHdr": hdr_max if use_hdr_float else 1.0,
        "heightRange": list(height_range),
        "cyclesDevice": chosen_dev,
        "bakeResolution": bake_res,
        "samples": samples,
        "meshObjectCount": len(stage_objs),
        "sculptStampResult": stamp_res,
        "glb": glb_path.name,
        "glbBytes": glb_path.stat().st_size if glb_path.is_file() else 0,
        "lightmap": lm_path.name,
        "aoMap": ao_path.name,
        "splatmap": splat_path.name,
        "heightMap": height_path.name,
        "vfxFlipbook": vfx_path.name,
    }
    (out_dir / "bake_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def discover_blender_45(explicit: Path | None = None) -> Path:
    cands: list[Path] = []
    if explicit is not None:
        cands.append(explicit)
    for k in ("BLENDER_BIN", "BLENDER_EXE"):
        v = os.environ.get(k, "").strip()
        if v:
            cands.append(Path(v))
    wb = shutil.which("blender")
    if wb:
        cands.append(Path(wb))
    tools_dir = Path.home() / "Tools"
    if tools_dir.is_dir():
        for folder in sorted(tools_dir.glob("blender-4.5*"), reverse=True):
            for exe in ("blender.exe", "blender"):
                p = folder / exe
                if p.is_file():
                    cands.append(p)
    for c in cands:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError("Blender 4.5 binary not found; set BLENDER_BIN or pass --blender-bin")


# ---------------------------------------------------------------------------
# 5. Offline Dual-Mode `--selftest` (Normal, Negative/Veto & Missing Inputs)
# ---------------------------------------------------------------------------

def _build_synthetic_uv2_glb(
    *,
    include_uv1: bool = True,
    uv0_scale: float = 4.0,
    uv1_max: float = 0.94,
    inject_nan_tangent: bool = False,
    add_small_subprim: bool = False,
    quantize_uv_ushort: bool = False,
) -> bytes:
    positions = [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.0, 0.0, 2.0)]
    normals = [(0.0, 1.0, 0.0)] * 3
    t_val = float("nan") if inject_nan_tangent else 1.0
    tangents = [(t_val, 0.0, 0.0, 1.0)] * 3
    uv0 = [(0.0, 0.0), (uv0_scale, 0.0), (0.0, uv0_scale)]
    uv1 = [(0.06, 0.06), (uv1_max, 0.06), (0.06, uv1_max)]

    bin_buf = bytearray()
    views = []
    accessors = []

    def add_attr(items: list[tuple[float, ...]], vtype: str, *, ushort_norm: bool = False) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        off = len(bin_buf)
        if ushort_norm:
            fmt = "<" + ("H" * len(items[0]))
            for it in items:
                bin_buf.extend(struct.pack(fmt, *(max(0, min(65535, int(round(c * 65535.0)))) for c in it)))
            comp_type = 5123
        else:
            fmt = "<" + ("f" * len(items[0]))
            for it in items:
                bin_buf.extend(struct.pack(fmt, *it))
            comp_type = 5126
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(bin_buf) - off})
        idx = len(accessors)
        acc: dict[str, object] = {
            "bufferView": idx,
            "componentType": comp_type,
            "count": len(items),
            "type": vtype,
        }
        if ushort_norm:
            acc["normalized"] = True
        if vtype == "VEC3" and idx == 0:
            acc["min"] = [0.0, 0.0, 0.0]
            acc["max"] = [2.0, 0.0, 2.0]
        accessors.append(acc)
        return idx

    attrs = {
        "POSITION": add_attr(positions, "VEC3"),
        "NORMAL": add_attr(normals, "VEC3"),
        "TANGENT": add_attr(tangents, "VEC4"),
        "TEXCOORD_0": add_attr(uv0, "VEC2", ushort_norm=quantize_uv_ushort),
    }
    if include_uv1:
        attrs["TEXCOORD_1"] = add_attr(uv1, "VEC2", ushort_norm=quantize_uv_ushort)

    prims = [{"attributes": attrs}]
    if add_small_subprim:
        sub_uv1 = [(0.90, 0.90), (0.96, 0.90), (0.90, 0.96)]
        sub_attrs = {
            "POSITION": attrs["POSITION"],
            "NORMAL": attrs["NORMAL"],
            "TANGENT": attrs["TANGENT"],
            "TEXCOORD_0": attrs["TEXCOORD_0"],
            "TEXCOORD_1": add_attr(sub_uv1, "VEC2", ushort_norm=quantize_uv_ushort),
        }
        prims.append({"attributes": sub_attrs})

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    doc = {
        "asset": {"version": "2.0", "generator": "a1dbv-uv2-selftest"},
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": views,
        "accessors": accessors,
        "meshes": [{"name": "TestStage", "primitives": prims}],
        "nodes": [{"mesh": 0, "name": "TestStage"}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    jb = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0:
        jb += b" "
    total = 12 + 8 + len(jb) + 8 + len(bin_buf)
    return (
        struct.pack("<III", GLB_MAGIC, 2, total)
        + struct.pack("<II", len(jb), JSON_CHUNK_TYPE)
        + jb
        + struct.pack("<II", len(bin_buf), BIN_CHUNK_TYPE)
        + bytes(bin_buf)
    )


def run_selftest() -> int:
    # 1. Crisp curl-eroded flipbook PASS vs FPS-LIke R824 smooth sausage-blob VETO + border leak VETO
    good_flip = synthesize_curl_smoke_flipbook(grid=4, tile_size=64, low_freq_blob_control=False)
    rep_good = verify_flipbook_wispiness(good_flip, grid=4)
    _require(rep_good["ok"] is True and rep_good["borderMaxAlpha"] == 0, f"good flipbook failed: {rep_good}")

    bad_blob = synthesize_curl_smoke_flipbook(grid=4, tile_size=64, low_freq_blob_control=True)
    rep_blob = verify_flipbook_wispiness(bad_blob, grid=4)
    _require(
        rep_blob["ok"] is False and any("LOW_FREQ_SAUSAGE_BLOB_VETO" in x for x in rep_blob["issues"]),
        f"smooth blob was not vetoed: {rep_blob}",
    )

    w, h, leak_rgba = decode_rgba8_png(good_flip)
    leak_rgba[3] = 180  # Leak top-left border pixel alpha
    rep_leak = verify_flipbook_wispiness(encode_rgba8_png(w, h, leak_rgba), grid=4)
    _require(
        rep_leak["ok"] is False and any("FLIPBOOK_TILE_BORDER_CLIP_LEAK" in x for x in rep_leak["issues"]),
        f"border leak not caught: {rep_leak}",
    )

    # 2. Sculpt-once idempotency & undo-compounded recovery (MOBA-Like R859 contract)
    meta: dict[str, int] = {}
    r_bake = apply_sculpt_stamp_state(meta, base_scale=1.0, factor=1.35, sculpt_once=False)
    _require(r_bake["applied"] is False and r_bake["newScale"] == 1.0, f"default bake mutated scale: {r_bake}")
    r_s1 = apply_sculpt_stamp_state(meta, base_scale=1.0, factor=1.35, sculpt_once=True)
    _require(r_s1["applied"] is True and abs(float(r_s1["newScale"]) - 1.35) < 1e-6, f"first sculpt failed: {r_s1}")
    r_s2 = apply_sculpt_stamp_state(meta, base_scale=1.35, factor=1.35, sculpt_once=True)
    _require(r_s2["applied"] is False and abs(float(r_s2["newScale"]) - 1.35) < 1e-6, f"double sculpt compounded: {r_s2}")
    r_undo = apply_sculpt_stamp_state(meta, base_scale=1.35 ** 3, factor=1.35, undo_compounded_passes=2)
    _require(abs(float(r_undo["newScale"]) - 1.35) < 1e-6, f"undo compounded failed: {r_undo}")

    # 3. Binary GLB UV2 (TEXCOORD_1) + Lightmap + 4-biome meandering Splatmap gates & missing inputs
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        lm_ok = td / "lm_ok.png"
        lm_rgba = bytearray(32 * 32 * 4)
        for y in range(32):
            for x in range(32):
                v = int(28 + 190 * (x / 31.0) * (0.65 + 0.35 * (y / 31.0)))
                i = (y * 32 + x) * 4
                lm_rgba[i : i + 4] = bytes((v, int(v * 0.94), int(v * 0.86), 255))
        lm_ok.write_bytes(encode_rgba8_png(32, 32, lm_rgba))

        splat_ok = td / "splat_ok.png"
        splat_ok.write_bytes(bake_meandering_splatmap_png(size=64, extent_m=28.0))

        glb_ok = td / "good_uv2.glb"
        glb_ok.write_bytes(_build_synthetic_uv2_glb())
        res_ok = inspect_glb_uv2_and_lightmap(glb_ok, lightmap_png_path=lm_ok, splatmap_png_path=splat_ok)
        _require(res_ok["ok"] is True, f"good UV2 GLB failed: {res_ok}")

        # Negative A: missing TEXCOORD_1
        glb_no_uv2 = td / "no_uv2.glb"
        glb_no_uv2.write_bytes(_build_synthetic_uv2_glb(include_uv1=False))
        res_no_uv2 = inspect_glb_uv2_and_lightmap(glb_no_uv2)
        _require(
            res_no_uv2["ok"] is False and any("TEXCOORD_1" in e for e in res_no_uv2["issues"]),
            f"missing UV2 not rejected: {res_no_uv2}",
        )

        # Negative B: UV2 out of [0,1] bounds + NaN tangent
        glb_oob = td / "oob_uv2.glb"
        glb_oob.write_bytes(_build_synthetic_uv2_glb(uv1_max=1.42, inject_nan_tangent=True))
        res_oob = inspect_glb_uv2_and_lightmap(glb_oob)
        _require(
            res_oob["ok"] is False
            and any("UV2_OUT_OF_UNIT_BOUNDS" in e for e in res_oob["issues"])
            and any("NON_FINITE_TANGENT" in e for e in res_oob["issues"]),
            f"OOB UV2 / NaN tangent not rejected: {res_oob}",
        )

        # Negative C: pitch-black metal-corrupted lightmap
        lm_black = td / "lm_black.png"
        lm_black.write_bytes(encode_rgba8_png(16, 16, bytes([2, 2, 2, 255] * 256)))
        res_blk = inspect_glb_uv2_and_lightmap(glb_ok, lightmap_png_path=lm_black)
        _require(
            res_blk["ok"] is False and any("FLAT_OR_BLACK_LIGHTMAP" in e for e in res_blk["issues"]),
            f"black lightmap not rejected: {res_blk}",
        )

        # Negative D: missing file input handling
        res_missing = inspect_glb_uv2_and_lightmap(td / "does_not_exist.glb")
        _require(
            res_missing["ok"] is False and any("MISSING_GLB" in e for e in res_missing["issues"]),
            f"missing GLB not handled cleanly: {res_missing}",
        )

        # 4. External multi-primitive atlas GLB (`allow_atlas_uv0=True`), quantized USHORT UVs & decoupled AO gate
        ao_ok = td / "ao_ok.png"
        ao_ok.write_bytes(lm_ok.read_bytes())
        glb_multi_atlas = td / "external_arch_uv2.glb"
        glb_multi_atlas.write_bytes(
            _build_synthetic_uv2_glb(
                uv0_scale=0.88,
                uv1_max=0.84,
                add_small_subprim=True,
                quantize_uv_ushort=True,
            )
        )
        res_atlas_strict = inspect_glb_uv2_and_lightmap(glb_multi_atlas, allow_atlas_uv0=False)
        _require(
            res_atlas_strict["ok"] is False and any("UV0_NOT_TILED_METRIC" in e for e in res_atlas_strict["issues"]),
            f"atlas UV0 should require allow_atlas_uv0: {res_atlas_strict}",
        )
        res_atlas_ok = inspect_glb_uv2_and_lightmap(
            glb_multi_atlas,
            lightmap_png_path=lm_ok,
            ao_png_path=ao_ok,
            allow_atlas_uv0=True,
        )
        _require(
            res_atlas_ok["ok"] is True and res_atlas_ok["primitiveCount"] == 2,
            f"multi-prim quantized external GLB failed: {res_atlas_ok}",
        )

        ao_black = td / "ao_black.png"
        ao_black.write_bytes(encode_rgba8_png(16, 16, bytes([4, 4, 4, 255] * 256)))
        res_ao_bad = inspect_glb_uv2_and_lightmap(glb_multi_atlas, ao_png_path=ao_black, allow_atlas_uv0=True)
        _require(
            res_ao_bad["ok"] is False and any("FLAT_OR_BLACK_AO_MAP" in e for e in res_ao_bad["issues"]),
            f"black AO map not rejected: {res_ao_bad}",
        )

        # Missing --input-glb fails fast before invoking Blender subprocess
        rc_missing_in = main(
            [
                "run-blender-bake",
                "--out-dir",
                str(td / "out_missing"),
                "--input-glb",
                str(td / "no_such_external_scene.glb"),
            ]
        )
        _require(rc_missing_in == 1, f"missing --input-glb should return 1, got {rc_missing_in}")

        # 5. AAA Lightmass Hygiene planner: micro-normal disconnect + metallic->0 clamp + lossless restore & invalid reject
        hyg = plan_lightmass_hygiene_state([
            {"name": "TerracottaWall", "baseColor": (0.76, 0.42, 0.24), "normalLinked": True, "metallic": 0.0},
            {"name": "GildedTrim", "baseColor": (0.85, 0.68, 0.28), "normalLinked": True, "metallic": 0.94, "metallicLinked": True},
        ])
        _require(
            hyg["disconnectedNormals"] == 2
            and hyg["clampedMetallics"] == 1
            and all(m["normalLinked"] is False and m["metallic"] == 0.0 for m in hyg["bakeState"])
            and hyg["restoreState"][1]["metallic"] == 0.94
            and hyg["restoreState"][1]["normalLinked"] is True,
            f"lightmass hygiene plan mismatch: {hyg}",
        )
        bad_hyg_caught = False
        try:
            plan_lightmass_hygiene_state([{"name": "CorruptMat", "metallic": 1.5}])
        except ValueError:
            bad_hyg_caught = True
        _require(bad_hyg_caught, "out-of-range metallic in lightmass hygiene plan must raise ValueError")

        # 6. HDR soft-shoulder irradiance RGBA8 encoding & NaN/negative safety
        hdr_enc = encode_hdr_irradiance_rgba8([0.0, 1.5, 3.0, 1.0, -0.5, float("nan"), 6.0, 1.0], max_hdr=3.0)
        _require(
            hdr_enc[0] == 0 and 180 <= hdr_enc[1] <= 190 and hdr_enc[2] == 255
            and hdr_enc[4] == 0 and hdr_enc[5] == 0 and hdr_enc[6] == 255,
            f"HDR irradiance encoding mismatch: {list(hdr_enc)}",
        )

        # 7. Analytical elevation+slope+waterDepth heightmap (`flipY=false` aligned) + corrupt flat-heightmap rejection
        hm_ok = td / "height_ok.png"
        hm_bytes, hm_range = bake_meandering_height_slope_png(size=64, extent_m=28.0)
        hm_ok.write_bytes(hm_bytes)
        _require(hm_range[0] < -0.5 and hm_range[1] > 2.0, f"unexpected canyon height range: {hm_range}")
        res_hm_ok = inspect_glb_uv2_and_lightmap(glb_ok, lightmap_png_path=lm_ok, heightmap_png_path=hm_ok)
        _require(res_hm_ok["ok"] is True and res_hm_ok["heightMap"]["elevSpan"] >= 180, f"heightmap gate failed: {res_hm_ok}")

        hm_flat = td / "height_flat.png"
        hm_flat.write_bytes(encode_rgba8_png(16, 16, bytes([128, 0, 0, 255] * 256)))
        res_hm_bad = inspect_glb_uv2_and_lightmap(glb_ok, heightmap_png_path=hm_flat)
        _require(
            res_hm_bad["ok"] is False and any("FLAT_OR_CORRUPT_HEIGHT_SLOPE_MAP" in e for e in res_hm_bad["issues"]),
            f"flat heightmap was not rejected: {res_hm_bad}",
        )

        # 8. FPS-LIke R834 downstream field regressions:
        #    a) external_world_arch guard blocks --sculpt-once 1.32x world-scale mutation on imported architecture GLBs
        ext_meta: dict[str, int] = {}
        r_ext_guard = apply_sculpt_stamp_state(
            ext_meta, base_scale=1.0, factor=1.32, sculpt_once=True, external_world_arch=True
        )
        _require(
            r_ext_guard["applied"] is False
            and r_ext_guard["mode"] == "skipped_external_world_arch"
            and abs(float(r_ext_guard["newScale"]) - 1.0) < 1e-9
            and SCULPT_STAMP_KEY not in ext_meta,
            f"external architecture sculpt guard failed: {r_ext_guard}",
        )

        #    b) adaptive UV2 island_margin keeps dense architecture <= 0.0025 (never >= 0.012 black-bake collapse)
        m_dense = compute_adaptive_uv2_island_margin(512, 8500)
        m_terrain = compute_adaptive_uv2_island_margin(512, 400)
        _require(0.0015 <= m_dense <= 0.0025 and m_terrain >= m_dense, f"bad adaptive margin: {m_dense}, {m_terrain}")
        bad_margin_caught = False
        try:
            compute_adaptive_uv2_island_margin(16, -1)
        except ValueError:
            bad_margin_caught = True
        _require(bad_margin_caught, "invalid bake_res/total_faces must raise ValueError")

        #    c) KHR_draco_mesh_compression GLB binary bitstream & TEXCOORD_1 gate (positive + corrupt magic + missing UV2)
        draco_dir = td / "draco_stage"
        draco_dir.mkdir()
        draco_payload = b"DRACO" + b"\x02\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        draco_doc_ok = {
            "asset": {"version": "2.0"},
            "extensionsUsed": ["KHR_draco_mesh_compression"],
            "buffers": [{"byteLength": len(draco_payload)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(draco_payload)}],
            "accessors": [
                {"componentType": 5126, "count": 72, "type": "VEC3", "min": [-6.0, 0.0, -8.0], "max": [6.0, 4.5, 8.0]},
                {"componentType": 5126, "count": 72, "type": "VEC3"},
                {"componentType": 5126, "count": 72, "type": "VEC2"},
                {"componentType": 5126, "count": 72, "type": "VEC2"},
            ],
            "meshes": [{
                "name": "CourtyardArchesDraco",
                "primitives": [{
                    "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "TEXCOORD_1": 3},
                    "extensions": {
                        "KHR_draco_mesh_compression": {
                            "bufferView": 0,
                            "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "TEXCOORD_1": 3},
                        }
                    },
                }],
            }],
        }

        def _pack_glb_doc(doc_obj: dict, raw_bin: bytes) -> bytes:
            jb_d = json.dumps(doc_obj, separators=(",", ":")).encode("utf-8")
            while len(jb_d) % 4 != 0:
                jb_d += b" "
            rb_d = bytearray(raw_bin)
            while len(rb_d) % 4 != 0:
                rb_d.append(0)
            tot_d = 12 + 8 + len(jb_d) + 8 + len(rb_d)
            return (
                struct.pack("<III", GLB_MAGIC, 2, tot_d)
                + struct.pack("<II", len(jb_d), JSON_CHUNK_TYPE)
                + jb_d
                + struct.pack("<II", len(rb_d), BIN_CHUNK_TYPE)
                + bytes(rb_d)
            )

        (draco_dir / "bake_manifest.json").write_text(
            json.dumps({"preDracoUvStats": {"uv0MaxSpan": 6.4, "uv1Bounds": [0.002, 0.996]}}),
            encoding="utf-8",
        )
        draco_glb_ok = draco_dir / "arches_draco_ok.glb"
        draco_glb_ok.write_bytes(_pack_glb_doc(draco_doc_ok, draco_payload))
        res_draco_ok = inspect_glb_uv2_and_lightmap(
            draco_glb_ok, lightmap_png_path=lm_ok, ao_png_path=ao_ok, allow_atlas_uv0=True
        )
        _require(
            res_draco_ok["ok"] is True
            and res_draco_ok["dracoPrimitiveCount"] == 1
            and res_draco_ok["uv1Bounds"] == [0.002, 0.996],
            f"valid Draco UV2 GLB failed inspection: {res_draco_ok}",
        )

        # Corrupt Draco bitstream magic & missing TEXCOORD_1 in Draco attributes must both fail
        draco_bad_bin = b"NOTDR" + b"\x00" * 19
        draco_doc_bad = json.loads(json.dumps(draco_doc_ok))
        del draco_doc_bad["meshes"][0]["primitives"][0]["extensions"]["KHR_draco_mesh_compression"]["attributes"]["TEXCOORD_1"]
        draco_glb_bad = td / "arches_draco_bad.glb"
        draco_glb_bad.write_bytes(_pack_glb_doc(draco_doc_bad, draco_bad_bin))
        res_draco_bad = inspect_glb_uv2_and_lightmap(draco_glb_bad, allow_atlas_uv0=True)
        _require(
            res_draco_bad["ok"] is False
            and any("CORRUPT_DRACO_BITSTREAM" in e for e in res_draco_bad["issues"])
            and any("MISSING_ATTR" in e and "TEXCOORD_1" in e for e in res_draco_bad["issues"]),
            f"corrupt/no-UV2 Draco GLB not rejected: {res_draco_bad}",
        )

        #    d) Selective hero-receiver partial UV2 mode (`--allow-partial-uv2`, FPS-LIke R834 sign-decal skip)
        partial_doc = json.loads(json.dumps(draco_doc_ok))
        partial_doc["meshes"].append({
            "name": "SignDecalPlane",
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                "extensions": {
                    "KHR_draco_mesh_compression": {
                        "bufferView": 0,
                        "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                    }
                },
            }],
        })
        partial_glb = td / "arches_partial_uv2.glb"
        partial_glb.write_bytes(_pack_glb_doc(partial_doc, draco_payload))
        res_part_strict = inspect_glb_uv2_and_lightmap(partial_glb, allow_atlas_uv0=True, allow_partial_uv2=False)
        _require(res_part_strict["ok"] is False, f"strict mode must reject partial UV2: {res_part_strict}")
        res_part_allow = inspect_glb_uv2_and_lightmap(partial_glb, allow_atlas_uv0=True, allow_partial_uv2=True)
        _require(
            res_part_allow["ok"] is True
            and res_part_allow["primitiveCount"] == 2
            and res_part_allow["uv2PrimitiveCount"] == 1,
            f"partial UV2 receiver mode failed: {res_part_allow}",
        )
        # Even with allow_partial_uv2=True, a GLB with ZERO TEXCOORD_1 primitives must still fail
        res_zero_uv2 = inspect_glb_uv2_and_lightmap(glb_no_uv2, allow_atlas_uv0=True, allow_partial_uv2=True)
        _require(
            res_zero_uv2["ok"] is False and any("NO_PRIMITIVES_CARRY_TEXCOORD_1" in e for e in res_zero_uv2["issues"]),
            f"zero-UV2 GLB must fail even under allow_partial_uv2: {res_zero_uv2}",
        )

        #    e) Automated 3-pass (Main+CSM+Reflector) 60Hz VSync vertex budget gate (`--max-multipass-verts 32500`)
        res_vbudget_ok = inspect_glb_uv2_and_lightmap(draco_glb_ok, allow_atlas_uv0=True, max_multipass_verts=32500)
        _require(
            res_vbudget_ok["ok"] is True and res_vbudget_ok["totalVertexCount"] == 72,
            f"within-budget multipass vertex gate failed: {res_vbudget_ok}",
        )
        res_vbudget_exceed = inspect_glb_uv2_and_lightmap(draco_glb_ok, allow_atlas_uv0=True, max_multipass_verts=60)
        _require(
            res_vbudget_exceed["ok"] is False
            and any("MULTIPASS_VERTEX_BUDGET_EXCEEDED:verts=72>max=60" in e for e in res_vbudget_exceed["issues"]),
            f"over-budget multipass vertex gate did not veto: {res_vbudget_exceed}",
        )

        # 8. Offline 2D Potential-Flow River Flowmap & Slope-Gated Obstacle Wake Baker (positive, 2 negatives, missing CLI)
        hs_sz = 64
        hs_buf = bytearray(hs_sz * hs_sz * 4)
        for yy in range(hs_sz):
            vf = (yy + 0.5) / hs_sz
            rcx = 0.50 + 0.10 * math.sin(vf * math.pi * 2.0)
            for xx in range(hs_sz):
                uf = (xx + 0.5) / hs_sz
                dist_c = abs(uf - rcx)
                # Left bank (uf < rcx) is a steep vertical masonry abutment; right bank is a gentle pebble shoal!
                is_left = uf < rcx
                hw_ch = 0.20 if is_left else 0.30
                if dist_c >= hw_ch:
                    d_norm = 0.0
                    sl_norm = 0.78 if (is_left and dist_c < hw_ch + 0.04) else 0.18
                else:
                    t_ch = dist_c / hw_ch
                    d_norm = (1.0 - t_ch * t_ch) * 0.85
                    sl_norm = 0.82 if (is_left and t_ch > 0.72) else (0.16 * t_ch)
                o_hs = (yy * hs_sz + xx) * 4
                hs_buf[o_hs] = int(round((1.0 - d_norm) * 180.0))
                hs_buf[o_hs + 1] = int(round(min(1.0, sl_norm) * 255.0))
                hs_buf[o_hs + 2] = int(round(min(1.0, d_norm) * 255.0))
                hs_buf[o_hs + 3] = 255
        hs_png_bytes = encode_rgba8_png(hs_sz, hs_sz, hs_buf)
        flow_ok_bytes = synthesize_river_flow_wake_map(
            hs_png_bytes,
            flow_dir=(0.0, 1.0),
            obstacles=[(0.50, 0.42, 0.045)],
            seed=929,
        )
        rep_flow_ok = verify_river_flow_wake_map(flow_ok_bytes, hs_png_bytes)
        _require(
            rep_flow_ok["ok"] is True
            and rep_flow_ok["flowAngleStdDeg"] >= 3.5
            and rep_flow_ok["wakePeak"] >= 0.30
            and rep_flow_ok["steepWallMeanFoam"] <= 0.005
            and rep_flow_ok["gentleShoalFoamPeak"] >= 0.45,
            f"valid meandering + pier river flowmap failed verification: {rep_flow_ok}",
        )

        # Negative A: rigid constant-direction swimming-pool lane flow must be vetoed
        pool_buf = bytearray(hs_sz * hs_sz * 4)
        for i_p in range(hs_sz * hs_sz):
            o_p = i_p * 4
            if hs_buf[o_p + 2] > 2:
                pool_buf[o_p] = 128
                pool_buf[o_p + 1] = 220
            else:
                pool_buf[o_p] = 128
                pool_buf[o_p + 1] = 128
        rep_pool_bad = verify_river_flow_wake_map(encode_rgba8_png(hs_sz, hs_sz, pool_buf), hs_png_bytes)
        _require(
            rep_pool_bad["ok"] is False
            and any("UNIFORM_SWIMMING_POOL_FLOW_VETO" in e for e in rep_pool_bad["issues"]),
            f"uniform swimming-pool lane flow did not veto: {rep_pool_bad}",
        )

        # Negative B: un-gated minVertDepth shoreline foam painting a white seam on steep masonry abutments must be vetoed
        seam_w, seam_h, seam_rgba = decode_rgba8_png(flow_ok_bytes)
        for i_s in range(seam_w * seam_h):
            o_s = i_s * 4
            if 2 < hs_buf[o_s + 2] <= 30 and hs_buf[o_s + 1] >= 160:
                seam_rgba[o_s + 3] = 210
        rep_seam_bad = verify_river_flow_wake_map(encode_rgba8_png(seam_w, seam_h, seam_rgba), hs_png_bytes)
        _require(
            rep_seam_bad["ok"] is False
            and any("STEEP_WALL_FOAM_SEAM_VETO" in e for e in rep_seam_bad["issues"]),
            f"steep abutment wall foam seam did not veto: {rep_seam_bad}",
        )

        # Missing input CLI check for `bake-river-flowmap`
        rc_missing_hm = main([
            "bake-river-flowmap",
            "--heightmap",
            str(td / "nonexistent_height_slope.png"),
            "--out",
            str(td / "flow_out.png"),
        ])
        _require(rc_missing_hm == 1, f"missing --heightmap must return exit code 1, got {rc_missing_hm}")

        # Positive C (v6): 2x sub-texel upscaled flowmap resolves sub-meter boulder wakes cleanly without dry leak or wall foam seam
        flow_up2 = synthesize_river_flow_wake_map(
            hs_png_bytes,
            flow_dir=(0.0, 1.0),
            obstacles=[(0.50, 0.44, 0.018)],
            seed=930,
            upscale=2,
        )
        rep_up2 = verify_river_flow_wake_map(flow_up2, hs_png_bytes)
        _require(
            rep_up2["ok"] is True and rep_up2["width"] == hs_sz * 2 and rep_up2["wakePeak"] >= 0.35,
            f"2x upscaled river flowmap failed verification: {rep_up2}",
        )

        # Negative C (v6): invalid upscale factor outside 1..4 must raise ValueError
        caught_bad_upscale = False
        try:
            synthesize_river_flow_wake_map(hs_png_bytes, upscale=5)
        except ValueError:
            caught_bad_upscale = True
        _require(caught_bad_upscale, "upscale=5 must raise ValueError")

        # Negative D (v6): non-integer-multiple flowmap dimensions must be rejected cleanly
        bad_dim_png = encode_rgba8_png(hs_sz + 6, hs_sz + 6, bytearray((hs_sz + 6) * (hs_sz + 6) * 4))
        rep_bad_dim = verify_river_flow_wake_map(bad_dim_png, hs_png_bytes)
        _require(
            rep_bad_dim["ok"] is False and any("FLOWMAP_DIMENSION_MISMATCH" in e for e in rep_bad_dim["issues"]),
            f"non-multiple flowmap dimension did not veto: {rep_bad_dim}",
        )

        # v7 Scene Prop Multi-Pass LOD & Single-2K Smart-UV Island Starvation Budget Gate (4 regression cases: 32 -> 36)
        lod_dir = td / "lod_audit_pkg"
        (lod_dir / "props").mkdir(parents=True, exist_ok=True)

        def _write_minimal_tri_glb(fp: Path, tri_count: int, vert_count: int) -> None:
            g_json = json.dumps({
                "asset": {"version": "2.0"},
                "meshes": [{"name": fp.stem, "primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
                "accessors": [
                    {"componentType": 5126, "count": vert_count, "type": "VEC3"},
                    {"componentType": 5123, "count": tri_count * 3, "type": "SCALAR"},
                ],
            }).encode("utf-8")
            while len(g_json) % 4 != 0:
                g_json += b" "
            hdr = struct.pack("<III", GLB_MAGIC, 2, 12 + 8 + len(g_json))
            fp.write_bytes(hdr + struct.pack("<II", len(g_json), JSON_CHUNK_TYPE) + g_json)

        _write_minimal_tri_glb(lod_dir / "bridge_ok.glb", 36000, 387255)
        _write_minimal_tri_glb(lod_dir / "bridge_overloaded.glb", 98000, 620000)
        _write_minimal_tri_glb(lod_dir / "props" / "hero_rock_lod0.glb", 16500, 9000)
        _write_minimal_tri_glb(lod_dir / "props" / "pebble_lod1.glb", 1500, 900)

        # Case 33 (Positive): close hero rocks use LOD0, distant/small pebbles use LOD1, bridge <=135k verts -> PASS
        man_ok = lod_dir / "manifest_ok.json"
        man_ok.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_ok.glb"},
            "props": [
                {"file": "props/hero_rock_lod0.glb", "pos": [8.0, 0.0, 12.0], "scale": 1.1},
                *[{"file": "props/pebble_lod1.glb", "pos": [45.0, 0.0, 45.0], "scale": 0.4} for _ in range(400)],
            ],
        }), encoding="utf-8")
        rep_lod_ok = audit_scene_prop_lod_budget(man_ok, cameras_xz=[(6.8, 11.2)])
        _require(rep_lod_ok["ok"] is True and rep_lod_ok["wastedMultipassTris"] == 0, f"clean LOD manifest failed: {rep_lod_ok}")

        # Case 34 (Negative A): 400 distant <0.5m pebbles using 16.5k-tri LOD0 -> >23M 4-pass wasted tris -> VETO
        man_waste = lod_dir / "manifest_waste.json"
        man_waste.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_ok.glb"},
            "props": [{"file": "props/hero_rock_lod0.glb", "pos": [45.0, 0.0, 45.0], "scale": 0.4} for _ in range(400)],
        }), encoding="utf-8")
        rep_lod_waste = audit_scene_prop_lod_budget(man_waste, cameras_xz=[(6.8, 11.2)])
        _require(
            rep_lod_waste["ok"] is False
            and any("LOD0_DISTANT_SCATTER_TRIANGLE_WASTE" in e for e in rep_lod_waste["issues"]),
            f"LOD0 distant pebble waste did not veto: {rep_lod_waste}",
        )

        # Case 35 (Negative B): 198,739-vert subdivided block bridge on single 2K Smart-UV lightmap -> island starvation VETO
        man_uv2_starve = lod_dir / "manifest_uv2_starve.json"
        man_uv2_starve.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_overloaded.glb"},
            "props": [],
        }), encoding="utf-8")
        rep_uv2_starve = audit_scene_prop_lod_budget(man_uv2_starve, cameras_xz=[(6.8, 11.2)])
        _require(
            rep_uv2_starve["ok"] is False
            and any("UV2_SINGLE_ATLAS_ISLAND_STARVATION_RISK" in e for e in rep_uv2_starve["issues"]),
            f"198k-vert single-2K Smart-UV starvation did not veto: {rep_uv2_starve}",
        )

        # Case 36 (Missing Input CLI): missing --manifest path returns exit code 1 with MISSING_MANIFEST
        rc_missing_man = main(["audit-scene-prop-lod", "--manifest", str(td / "no_such_manifest.json")])
        _require(rc_missing_man == 1, f"missing --manifest must return exit code 1, got {rc_missing_man}")

        # v8 Distant Dense-Tree Canopy LOD1 Budget & Headless Blender PBR Bake-Script Hygiene Gate (5 cases: 36 -> 41)
        _write_minimal_tri_glb(lod_dir / "props" / "tree_oak_lush.glb", 54000, 32000)
        _write_minimal_tri_glb(lod_dir / "props" / "tree_oak_lush_lod1.glb", 20000, 12000)

        # Case 37 (Positive): close trees use dense LOD0 (54k tris) while >25m ridge trees route to *_lod1.glb -> PASS
        man_tree_ok = lod_dir / "manifest_tree_ok.json"
        man_tree_ok.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_ok.glb"},
            "props": [
                {"file": "props/tree_oak_lush.glb", "pos": [10.0, 0.0, 15.0], "scale": 2.1},
                *[{"file": "props/tree_oak_lush_lod1.glb", "pos": [52.0, 0.0, 48.0], "scale": 2.2} for _ in range(180)],
            ],
        }), encoding="utf-8")
        rep_tree_ok = audit_scene_prop_lod_budget(man_tree_ok, cameras_xz=[(6.8, 11.2)])
        _require(rep_tree_ok["ok"] is True and rep_tree_ok["distantHeavyTreeInstances"] == 0, f"clean tree LOD1 manifest failed: {rep_tree_ok}")

        # Case 38 (Negative): 180 distant >25m trees bound to 54k-tri dense LOD0 canopy -> >12M 4-pass wasted tris -> VETO
        man_tree_waste = lod_dir / "manifest_tree_waste.json"
        man_tree_waste.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_ok.glb"},
            "props": [{"file": "props/tree_oak_lush.glb", "pos": [52.0, 0.0, 48.0], "scale": 2.2} for _ in range(180)],
        }), encoding="utf-8")
        rep_tree_waste = audit_scene_prop_lod_budget(man_tree_waste, cameras_xz=[(6.8, 11.2)])
        _require(
            rep_tree_waste["ok"] is False
            and any("LOD0_DISTANT_TREE_CANOPY_TRIANGLE_WASTE" in e for e in rep_tree_waste["issues"]),
            f"distant dense-tree LOD0 waste did not veto: {rep_tree_waste}",
        )

        # Case 39 (Positive): clean Blender 4.5 PBR bake script (including EMIT metallic albedo routing) passes audit_blender_pbr_bake_script
        good_bake_py = td / "good_bake.py"
        good_bake_py.write_text(
            "tex_diff.image = load('stone_diff_2k.jpg')\n"
            "tex_nor.image = load('stone_nor_2k.jpg')\n"
            "bsdf.inputs['Metallic'].default_value = 0.85\n"
            "emit = nt.nodes.new('ShaderNodeEmission')\n"
            "bpy.ops.object.bake(type='EMIT')\n"
            "nt.links.new(tex_nor.outputs['Color'], normal_map.inputs['Color'])\n"
            "add_sculpted_stone('Quoin_0', (0,0,0), (0.5,0.5,0.4), chip_amp=0.020, subdiv_cuts=1)\n",
            encoding="utf-8",
        )
        rep_bake_ok = audit_blender_pbr_bake_script(good_bake_py)
        _require(rep_bake_ok["ok"] is True, f"clean bake script failed hygiene audit: {rep_bake_ok}")

        # Case 40 (Negative): normal->Bump.Height + DIFFUSE(COLOR) on Metallic>0 + chip_amp>=0.030 on subdiv=1 + mortar grid in ashlar -> VETO
        bad_bake_py = td / "bad_bake.py"
        bad_bake_py.write_text(
            "tex_nor.image = load('tower_nor_2k.jpg')\n"
            "nt.links.new(tex_nor.outputs['Color'], bump_node.inputs['Height'])\n"
            "bsdf.inputs['Metallic'].default_value = 0.90\n"
            "bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'})\n"
            "add_sculpted_stone('Quoin_0', (0,0,0), (0.5,0.5,0.4), chip_amp=0.036, subdiv_cuts=1)\n"
            "def bake_high_to_low_carved_ashlar_2k():\n"
            "    n_courses = 4\n"
            "    mortar_t = 0.5\n",
            encoding="utf-8",
        )
        rep_bake_bad = audit_blender_pbr_bake_script(bad_bake_py)
        _require(
            rep_bake_bad["ok"] is False
            and any("NORMAL_MAP_WIRED_TO_BUMP_HEIGHT" in e for e in rep_bake_bad["issues"])
            and any("DIFFUSE_COLOR_BAKE_WITH_NONZERO_METALLIC" in e for e in rep_bake_bad["issues"])
            and any("EXCESSIVE_LOWPOLY_BMESH_CHIP_GAPS" in e for e in rep_bake_bad["issues"])
            and any("INTERNAL_MORTAR_GRID_ON_MONOLITHIC_TRIM" in e for e in rep_bake_bad["issues"]),
            f"bad bake script traps were not all caught: {rep_bake_bad}",
        )

        # Case 41 (Missing Input CLI): missing --script path returns exit code 1 with MISSING_BAKE_SCRIPT
        rc_missing_bake = main(["audit-bake-script", "--script", str(td / "no_such_bake_script.py")])
        _require(rc_missing_bake == 1, f"missing --script must return exit code 1, got {rc_missing_bake}")

        # v9 Bake-Script Trap Extensions (CC0 dark metal crush / 2D wall noise atlas / periodic sine chisel) + Multi-Frame Capture Sequence Gate (6 cases: 41 -> 47)
        bad_bake_v9_py = td / "bad_bake_v9.py"
        bad_bake_v9_py.write_text(
            "arm = bpy.data.objects['Hero_ARMATURE']\n"
            "t_m.image = load('metal_plate_diffuse_2k.jpg')\n"
            "mx.blend_type = 'MULTIPLY'\n"
            "mx.inputs[0].default_value = 0.42\n"
            "out_name = 'wall_weathered_2k_diff.jpg'\n"
            "n_val = np.sin(gx * 3.0) * np.cos(gy * 3.0)\n"
            "def bake_high_to_low_carved_ashlar_2k():\n"
            "    chisel = 0.0045 * math.sin(ax * 18.0 + ay * 6.0)\n",
            encoding="utf-8",
        )
        rep_bake_v9_bad = audit_blender_pbr_bake_script(bad_bake_v9_py)
        _require(
            rep_bake_v9_bad["ok"] is False
            and any("CC0_DARK_MULTIPLY_ALBEDO_CRUSH" in e for e in rep_bake_v9_bad["issues"])
            and any("LOW_FREQ_PROCEDURAL_WALL_NOISE_ATLAS" in e for e in rep_bake_v9_bad["issues"])
            and any("PERIODIC_SINE_CHISEL_IN_ASHLAR_H2L" in e for e in rep_bake_v9_bad["issues"]),
            f"v9 bake traps did not all trigger: {rep_bake_v9_bad}",
        )

        # Case 43 (Positive): character bake with safe <= 0.22 CC0 metal multiply + 3D H2L passes
        good_bake_v9_py = td / "good_bake_v9.py"
        good_bake_v9_py.write_text(
            "arm = bpy.data.objects['Hero_ARMATURE']\n"
            "t_m.image = load('metal_plate_diffuse_2k.jpg')\n"
            "mx.blend_type = 'MULTIPLY'\n"
            "mx.inputs[0].default_value = 0.22\n"
            "scene.render.bake.use_selected_to_active = True\n",
            encoding="utf-8",
        )
        rep_bake_v9_ok = audit_blender_pbr_bake_script(good_bake_v9_py)
        _require(rep_bake_v9_ok["ok"] is True, f"safe 0.22 character multiply falsely vetoed: {rep_bake_v9_ok}")

        # Build two 1280x720 (16:9) synthetic action frames for capture sequence tests
        fw_c, fh_c = 1280, 720
        f0_buf = bytes([40, 90, 140, 255]) * (fw_c * fh_c)
        f1_buf = (bytes([40, 90, 140, 255]) * ((fw_c * fh_c) // 2)) + (bytes([185, 145, 70, 255]) * ((fw_c * fh_c) // 2))
        f0_png = td / "shot_01.png"
        f1_png = td / "shot_02.png"
        f0_png.write_bytes(encode_rgba8_png(fw_c, fh_c, f0_buf))
        f1_png.write_bytes(encode_rgba8_png(fw_c, fh_c, f1_buf))

        # Case 44 (Positive): monotonic timestamps (0:35 -> 0:38) + distinct action frames -> PASS
        cap_ok_json = td / "capture_ok.json"
        cap_ok_json.write_text(json.dumps({
            "actionSequence": True,
            "frames": [
                {"file": "shot_01.png", "clock": "0:35"},
                {"file": "shot_02.png", "clock": "0:38"},
            ],
        }), encoding="utf-8")
        rep_cap_ok = audit_multiframe_capture_sequence(cap_ok_json)
        _require(rep_cap_ok["ok"] is True and rep_cap_ok["pairwiseRmse"][0] > 0.15, f"valid capture sequence failed: {rep_cap_ok}")

        # Case 45 (Negative A): reversed match clock (0:38 -> 0:35, MOBA R928 trap) -> VETO
        cap_rev_json = td / "capture_rev.json"
        cap_rev_json.write_text(json.dumps({
            "actionSequence": False,
            "frames": [
                {"file": "shot_01.png", "clock": "0:38"},
                {"file": "shot_02.png", "clock": "0:35"},
            ],
        }), encoding="utf-8")
        rep_cap_rev = audit_multiframe_capture_sequence(cap_rev_json)
        _require(
            rep_cap_rev["ok"] is False and any("NON_MONOTONIC_CAPTURE_TIMESTAMP" in e for e in rep_cap_rev["issues"]),
            f"reversed HUD clock did not veto: {rep_cap_rev}",
        )

        # Case 46 (Negative B): frozen identical frames in actionSequence=True -> VETO
        cap_frozen_json = td / "capture_frozen.json"
        cap_frozen_json.write_text(json.dumps({
            "actionSequence": True,
            "frames": [
                {"file": "shot_01.png", "timeSec": 1.00},
                {"file": "shot_01.png", "timeSec": 1.12},
            ],
        }), encoding="utf-8")
        rep_cap_frz = audit_multiframe_capture_sequence(cap_frozen_json)
        _require(
            rep_cap_frz["ok"] is False and any("STATIC_DUPLICATE_ACTION_FRAMES" in e for e in rep_cap_frz["issues"]),
            f"frozen duplicate action frames did not veto: {rep_cap_frz}",
        )

        # Case 47 (Missing Input CLI): missing --manifest path on audit-capture-sequence returns exit code 1
        rc_missing_cap = main(["audit-capture-sequence", "--manifest", str(td / "no_such_capture.json")])
        _require(rc_missing_cap == 1, f"missing capture --manifest must return exit code 1, got {rc_missing_cap}")

        # Case 48 (Negative): >=6 aggressive <1200-tri *_lod1 boulders (scale>=0.78) placed within <24m isometric foreground pool -> VETO
        _write_minimal_tri_glb(lod_dir / "props" / "river_pebble_lod1_0.glb", 650, 420)
        man_fg_lod1 = lod_dir / "manifest_fg_lod1_faceted.json"
        man_fg_lod1.write_text(json.dumps({
            "files": {"bridgeGlb": "bridge_ok.glb"},
            "props": [{"file": "props/river_pebble_lod1_0.glb", "pos": [14.0, -0.2, 19.0], "scale": 1.05} for _ in range(10)],
        }), encoding="utf-8")
        rep_fg_lod1 = audit_scene_prop_lod_budget(man_fg_lod1, cameras_xz=[(16.2, 17.8), (6.4, 11.2)])
        _require(
            rep_fg_lod1["ok"] is False
            and any("FOREGROUND_AGGRESSIVE_LOD1_FACETING_RISK" in e for e in rep_fg_lod1["issues"]),
            f"foreground faceted LOD1 rocks (<24m, scale>=0.78) did not veto: {rep_fg_lod1}",
        )

        # v10 WebGL2 16-Sampler Budget / Duplicate Built-in Binding + Capture Overlay & Blender PIL Gates (8 cases: 48 -> 56)
        # Case 49 (Positive): clean WebGL2 PBR terrain material within <=16 fragment texture image units & 0 duplicate bindings -> PASS
        ts_clean = td / "terrain_clean.ts"
        ts_clean.write_text(
            "const terrainMat = new THREE.MeshPhysicalMaterial({ map: cobDiff, normalMap: cobNor, roughnessMap: cobOrm, lightMap: lmTex, aoMap: aoTex });\n"
            "terrainMat.onBeforeCompile = (shader) => {\n"
            "  shader.uniforms['uSplatMap'] = { value: splatTex };\n"
            "  shader.uniforms['uGrassBase'] = { value: grsDiff };\n"
            "  shader.uniforms['uRockBase'] = { value: rckDiff };\n"
            "  shader.fragmentShader = 'uniform sampler2D uSplatMap; uniform sampler2D uGrassBase; uniform sampler2D uRockBase;' + shader.fragmentShader;\n"
            "};\n",
            encoding="utf-8",
        )
        rep_smp_ok = audit_webgl2_material_sampler_budget(ts_clean, csm_cascades=3, max_units=16)
        _require(
            rep_smp_ok["ok"] is True and rep_smp_ok["maxEstimatedFragmentUnits"] == 12,
            f"clean WebGL2 12-unit terrain shader failed sampler audit: {rep_smp_ok}",
        )

        # Case 50 (Negative A): duplicate built-in map/normalMap/roughnessMap + >16 WebGL2 fragment sampler overflow -> VETO
        ts_bad = td / "courtyard_wall_overflow.ts"
        ts_bad.write_text(
            "const wallMat = new THREE.MeshStandardMaterial({ map: wallDiff, normalMap: wallNor, roughnessMap: wallRough, lightMap: lm, aoMap: ao });\n"
            "wallMat.onBeforeCompile = (shader) => {\n"
            "  shader.uniforms.uPlasterDiff = { value: wallDiff };\n"
            "  shader.uniforms.uPlasterNor = { value: wallNor };\n"
            "  shader.uniforms.uPlasterRough = { value: wallRough };\n"
            "  shader.uniforms.uStoneA = { value: stA };\n"
            "  shader.uniforms.uStoneB = { value: stB };\n"
            "  shader.uniforms.uStoneC = { value: stC };\n"
            "  shader.uniforms.uWearA = { value: wrA };\n"
            "  shader.uniforms.uWearB = { value: wrB };\n"
            "  shader.fragmentShader = `\n"
            "    uniform sampler2D uPlasterDiff;\n"
            "    uniform sampler2D uPlasterNor;\n"
            "    uniform sampler2D uPlasterRough;\n"
            "    uniform sampler2D uStoneA;\n"
            "    uniform sampler2D uStoneB;\n"
            "    uniform sampler2D uStoneC;\n"
            "    uniform sampler2D uWearA;\n"
            "    uniform sampler2D uWearB;\n"
            "  ` + shader.fragmentShader;\n"
            "};\n",
            encoding="utf-8",
        )
        rep_smp_bad = audit_webgl2_material_sampler_budget(ts_bad, csm_cascades=3, max_units=16)
        _require(
            rep_smp_bad["ok"] is False
            and any("WEBGL2_DUPLICATE_BUILTIN_SAMPLER_BINDING" in e for e in rep_smp_bad["issues"])
            and any("WEBGL2_FRAGMENT_SAMPLER_BUDGET_OVERFLOW" in e for e in rep_smp_bad["issues"]),
            f"duplicate built-in sampler & >16 WebGL2 unit overflow did not veto: {rep_smp_bad}",
        )

        # Case 51 (Missing Input CLI): missing --path on audit-webgl2-samplers returns exit code 1
        rc_missing_smp = main(["audit-webgl2-samplers", "--path", str(td / "no_such_shader_dir")])
        _require(rc_missing_smp == 1, f"missing --path on audit-webgl2-samplers must return 1, got {rc_missing_smp}")

        # Case 52 (Negative): round-end summary overlay (`overlayVisible: true` / `phase: 'round-summary'`) in capture -> VETO
        cap_ov_json = td / "capture_overlay.json"
        cap_ov_json.write_text(json.dumps({
            "actionSequence": False,
            "frames": [
                {"file": "shot_01.png", "clock": "0:35", "phase": "live", "overlayVisible": False},
                {"file": "shot_02.png", "clock": "0:40", "phase": "round-summary", "overlayVisible": True},
            ],
        }), encoding="utf-8")
        rep_cap_ov = audit_multiframe_capture_sequence(cap_ov_json)
        _require(
            rep_cap_ov["ok"] is False
            and any("CAPTURE_CONTAMINATED_BY_UI_OVERLAY_OR_ROUND_END" in e for e in rep_cap_ov["issues"]),
            f"round-summary overlay capture did not veto: {rep_cap_ov}",
        )

        # Case 53 (Negative): 3P combat target drifting to 14.69m > 11.0m maxCombatDistM -> VETO
        cap_dist_json = td / "capture_far_3p.json"
        cap_dist_json.write_text(json.dumps({
            "actionSequence": False,
            "maxCombatDistM": 11.0,
            "frames": [
                {"file": "shot_01.png", "clock": "0:12", "phase": "live", "nearest3pDist": 9.4},
                {"file": "shot_02.png", "clock": "0:15", "phase": "live", "nearest3pDist": 14.69},
            ],
        }), encoding="utf-8")
        rep_cap_dist = audit_multiframe_capture_sequence(cap_dist_json)
        _require(
            rep_cap_dist["ok"] is False
            and any("COMBAT_SUBJECT_TOO_DISTANT" in e for e in rep_cap_dist["issues"]),
            f"distant 14.69m 3P combat framing did not veto: {rep_cap_dist}",
        )

        # Case 54 (Positive): live combat capture with overlayVisible=False and nearest3pDist=9.2m <= 11.0m -> PASS
        cap_live_ok_json = td / "capture_live_ok.json"
        cap_live_ok_json.write_text(json.dumps({
            "actionSequence": False,
            "maxCombatDistM": 11.0,
            "frames": [
                {"file": "shot_01.png", "clock": "0:12", "phase": "live", "overlayVisible": False, "nearest3pDist": 8.8},
                {"file": "shot_02.png", "clock": "0:16", "phase": "live", "overlayVisible": False, "nearest3pDist": 9.6},
            ],
        }), encoding="utf-8")
        rep_cap_live_ok = audit_multiframe_capture_sequence(cap_live_ok_json)
        _require(rep_cap_live_ok["ok"] is True, f"valid live 3P capture failed: {rep_cap_live_ok}")

        # Case 55 (Negative): unguarded `from PIL import Image` inside headless Blender `bpy` script -> VETO
        bad_pil_py = td / "bad_blender_pil.py"
        bad_pil_py.write_text("import bpy\nfrom PIL import Image\nimg = bpy.data.images\n", encoding="utf-8")
        rep_bad_pil = audit_blender_pbr_bake_script(bad_pil_py)
        _require(
            rep_bad_pil["ok"] is False
            and any("UNBUNDLED_PIL_IMPORT_IN_BLENDER_SCRIPT" in e for e in rep_bad_pil["issues"]),
            f"unguarded PIL import in Blender script did not veto: {rep_bad_pil}",
        )

        # Case 56 (Positive): guarded or native `bpy.data.images.scale` Blender script -> PASS
        good_bpy_py = td / "good_blender_native_img.py"
        good_bpy_py.write_text("import bpy\nim = bpy.data.images.load('a.jpg')\nim.scale(128, 128)\n", encoding="utf-8")
        rep_good_bpy = audit_blender_pbr_bake_script(good_bpy_py)
        _require(rep_good_bpy["ok"] is True, f"native bpy.data.images.scale script failed: {rep_good_bpy}")

        # Case 57 (Negative): residual Shot 4 smoke utility occluding 3P combat Shot 5 (FPS-LIke R905b trap) -> VETO
        cap_smoke_json = td / "capture_smoke_occluded.json"
        cap_smoke_json.write_text(json.dumps({
            "actionSequence": False,
            "frames": [
                {"file": "shot_01.png", "clock": "0:18", "phase": "live"},
                {"file": "shot_02.png", "clock": "0:22", "phase": "live", "requireClearSightline": True, "activeSmokeUtilities": 1},
            ],
        }), encoding="utf-8")
        rep_cap_smoke = audit_multiframe_capture_sequence(cap_smoke_json)
        _require(
            rep_cap_smoke["ok"] is False
            and any("CAPTURE_OCCLUDED_BY_RESIDUAL_SMOKE_UTILITY" in e for e in rep_cap_smoke["issues"]),
            f"residual smoke utility occlusion did not veto: {rep_cap_smoke}",
        )

        # v11 Dead-Player / Tiny-Silhouette Capture Gates & Man-Made Wall-Brick on Natural Boulder Gate (5 cases: 57 -> 62)
        # Case 58 (Negative): player killed (`hp: 0`) during combat Shot 5 capture (FPS-LIke R907b 7.4->5.8 trap) -> VETO
        cap_dead_json = td / "capture_player_dead.json"
        cap_dead_json.write_text(json.dumps({
            "actionSequence": False,
            "frames": [
                {"file": "shot_01.png", "clock": "0:14", "phase": "live", "hp": 84},
                {"file": "shot_02.png", "clock": "0:19", "phase": "live", "hp": 0},
            ],
        }), encoding="utf-8")
        rep_cap_dead = audit_multiframe_capture_sequence(cap_dead_json)
        _require(
            rep_cap_dead["ok"] is False
            and any("CAPTURE_TAKEN_WHILE_PLAYER_DEAD" in e for e in rep_cap_dead["issues"]),
            f"dead-player hp=0 capture did not veto: {rep_cap_dead}",
        )

        # Case 59 (Negative): tiny 3P silhouette (`heightPx: 98.8 < 110.0`) -> VETO
        cap_small_sil = td / "capture_tiny_3p.json"
        cap_small_sil.write_text(json.dumps({
            "actionSequence": False,
            "minSubjectHeightPx": 110.0,
            "frames": [
                {"file": "shot_01.png", "clock": "0:14", "phase": "live", "hp": 100, "heightPx": 142.0},
                {"file": "shot_02.png", "clock": "0:18", "phase": "live", "hp": 42, "heightPx": 98.8},
            ],
        }), encoding="utf-8")
        rep_cap_tiny = audit_multiframe_capture_sequence(cap_small_sil)
        _require(
            rep_cap_tiny["ok"] is False
            and any("COMBAT_SUBJECT_SILHOUETTE_TOO_SMALL" in e for e in rep_cap_tiny["issues"]),
            f"tiny 98.8px 3P silhouette did not veto: {rep_cap_tiny}",
        )

        # Case 60 (Positive): live healthy player (`hp: 64`) + readable 3P silhouette (`heightPx: 128.4 >= 110`) -> PASS
        cap_healthy_json = td / "capture_healthy_3p.json"
        cap_healthy_json.write_text(json.dumps({
            "actionSequence": False,
            "minSubjectHeightPx": 110.0,
            "frames": [
                {"file": "shot_01.png", "clock": "0:14", "phase": "live", "hp": 100, "heightPx": 136.0},
                {"file": "shot_02.png", "clock": "0:18", "phase": "live", "hp": 64, "heightPx": 128.4},
            ],
        }), encoding="utf-8")
        rep_cap_healthy = audit_multiframe_capture_sequence(cap_healthy_json)
        _require(rep_cap_healthy["ok"] is True, f"healthy live 128px 3P capture failed: {rep_cap_healthy}")

        # Case 61 (Negative): man-made `rock_wall_04` stacked wall-brick scan projected onto natural boulder triplanar -> VETO
        tsl_wall_on_boulder = td / "boulder_wall_brick.mjs"
        tsl_wall_on_boulder.write_text(
            "const rckDiff = loadTex('/cc0/textures/polyhaven/rock_wall_04/rock_wall_04_diffuse_2k.jpg');\n"
            "function enhancePropMaterial(srcMat, rel) {\n"
            "  const isRock = /rock|boulder/.test(rel);\n"
            "  const distRock = length(cameraPosition.sub(positionWorld));\n"
            "  const rockTriW = vec3(0.33);\n"
            "  const c = texture(rckDiff, uv0).rgb.mul(rockTriW.x);\n"
            "  return c;\n"
            "}\n",
            encoding="utf-8",
        )
        rep_wall_boulder = audit_webgl2_material_sampler_budget(tsl_wall_on_boulder)
        _require(
            rep_wall_boulder["ok"] is False
            and any("MANMADE_WALL_TEXTURE_ON_NATURAL_BOULDER" in e for e in rep_wall_boulder["issues"]),
            f"rock_wall_04 on natural boulder did not veto: {rep_wall_boulder}",
        )

        # Case 62 (Positive): natural mineral scan `coast_sand_rocks_02` projected onto natural boulder triplanar -> PASS
        tsl_mineral_boulder = td / "boulder_natural_mineral.mjs"
        tsl_mineral_boulder.write_text(
            "const rckDiff = loadTex('/cc0/textures/polyhaven/rock_wall_04/rock_wall_04_diffuse_2k.jpg');\n"
            "const sndDiff = loadTex('/cc0/textures/coast_sand_rocks_02/coast_sand_rocks_02_diffuse_2k.jpg');\n"
            "function enhancePropMaterial(srcMat, rel) {\n"
            "  const isRock = /rock|boulder/.test(rel);\n"
            "  const distRock = length(cameraPosition.sub(positionWorld));\n"
            "  const rockTriW = vec3(0.33);\n"
            "  const c = texture(sndDiff, uv0).rgb.mul(rockTriW.x);\n"
            "  return c;\n"
            "}\n",
            encoding="utf-8",
        )
        rep_mineral_boulder = audit_webgl2_material_sampler_budget(tsl_mineral_boulder)
        _require(rep_mineral_boulder["ok"] is True, f"natural coast_sand_rocks_02 boulder falsely vetoed: {rep_mineral_boulder}")

        # Case 63 (Positive): `shots` dict schema with nested `player` & `targetEnemy` (FPS-LIke R909 schema) -> PASS
        cap_dict_ok = td / "capture_shots_dict_ok.json"
        cap_dict_ok.write_text(json.dumps({
            "shots": {
                "live_1p_spawn": {"file": "shot_01.png", "player": {"phase": "live", "hp": 100}},
                "live_3p_combat": {
                    "file": "shot_02.png",
                    "player": {"phase": "live", "hp": 72, "activeUtilities": 0},
                    "targetEnemy": {"dist": 9.1, "screenBbox": {"height": 134.0}},
                },
            },
        }), encoding="utf-8")
        rep_dict_ok = audit_multiframe_capture_sequence(cap_dict_ok, max_combat_dist_m=11.0, min_subject_height_px=110.0)
        _require(rep_dict_ok["ok"] is True and rep_dict_ok["frameCount"] == 2, f"shots dict schema failed: {rep_dict_ok}")

        # Case 64 (Negative): `shots` dict schema with nested `player.hp = 0` & `targetEnemy.dist = 12.65 > 11.0` -> VETO
        cap_dict_bad = td / "capture_shots_dict_bad.json"
        cap_dict_bad.write_text(json.dumps({
            "shots": {
                "live_1p_spawn": {"file": "shot_01.png", "player": {"phase": "live", "hp": 100}},
                "live_3p_combat": {
                    "file": "shot_02.png",
                    "player": {"phase": "live", "hp": 0},
                    "targetEnemy": {"dist": 12.65, "screenBbox": {"height": 96.0}},
                },
            },
        }), encoding="utf-8")
        rep_dict_bad = audit_multiframe_capture_sequence(cap_dict_bad, max_combat_dist_m=11.0, min_subject_height_px=110.0)
        _require(
            rep_dict_bad["ok"] is False
            and any("CAPTURE_TAKEN_WHILE_PLAYER_DEAD" in e for e in rep_dict_bad["issues"])
            and any("COMBAT_SUBJECT_TOO_DISTANT" in e for e in rep_dict_bad["issues"])
            and any("COMBAT_SUBJECT_SILHOUETTE_TOO_SMALL" in e for e in rep_dict_bad["issues"]),
            f"shots dict bad 3P capture did not veto all 3 traps: {rep_dict_bad}",
        )

        # Case 65 (Negative): WebGPU/TSL helper instantiating separate `MeshBasicNodeMaterial` inside `for` loop (Pass 41a 24 FPS trap) -> VETO
        tsl_mat_loop = td / "flame_pipeline_loop.mjs"
        tsl_mat_loop.write_text(
            "function createFlameMat(seed) { return new THREE.MeshBasicNodeMaterial({ transparent: true }); }\n"
            "for (let k = 0; k < 24; k++) { const m = createFlameMat(k); }\n",
            encoding="utf-8",
        )
        rep_mat_loop = audit_webgl2_material_sampler_budget(tsl_mat_loop)
        _require(
            rep_mat_loop["ok"] is False
            and any("PER_INSTANCE_TSL_NODEMATERIAL_LOOP" in e for e in rep_mat_loop["issues"]),
            f"per-instance NodeMaterial loop did not veto: {rep_mat_loop}",
        )

        # Case 66 (Negative): Blender 4.5 `ShaderNodeMix(data_type='RGBA')` indexed by string `"A"`/`"B"`/`"Result"` -> VETO
        mix_rgba_bad = td / "bake_mix_rgba_bad.py"
        mix_rgba_bad.write_text(
            "import bpy\n"
            "def make_mat(nt):\n"
            "    mix_var = nt.nodes.new('ShaderNodeMix')\n"
            "    mix_var.data_type = 'RGBA'\n"
            "    mix_var.inputs['Factor'].default_value = 0.24\n"
            "    mix_var.inputs['A'].default_value = (0.42, 0.36, 0.28, 1.0)\n"
            "    mix_var.inputs['B'].default_value = (0.28, 0.24, 0.18, 1.0)\n"
            "    return mix_var.outputs['Result']\n",
            encoding="utf-8",
        )
        rep_mix_bad = audit_blender_pbr_bake_script(mix_rgba_bad)
        _require(
            rep_mix_bad["ok"] is False
            and any("SHADERNODEMIX_STRING_SOCKET_GREYSCALE_TRAP:mix_var" in e for e in rep_mix_bad["issues"]),
            f"ShaderNodeMix RGBA string socket trap did not veto: {rep_mix_bad}",
        )

        # Case 67 (Positive): Blender 4.5 `ShaderNodeMix(data_type='RGBA')` using explicit RGBA socket indices 6/7/2 -> PASS
        mix_rgba_ok = td / "bake_mix_rgba_ok.py"
        mix_rgba_ok.write_text(
            "import bpy\n"
            "def make_mat(nt):\n"
            "    mix_var = nt.nodes.new('ShaderNodeMix')\n"
            "    mix_var.data_type = 'RGBA'\n"
            "    mix_var.inputs[0].default_value = 0.24\n"
            "    mix_var.inputs[6].default_value = (0.42, 0.36, 0.28, 1.0)\n"
            "    mix_var.inputs[7].default_value = (0.28, 0.24, 0.18, 1.0)\n"
            "    return mix_var.outputs[2]\n",
            encoding="utf-8",
        )
        rep_mix_ok = audit_blender_pbr_bake_script(mix_rgba_ok)
        _require(
            rep_mix_ok["ok"] is True and rep_mix_ok["issues"] == [],
            f"ShaderNodeMix RGBA numeric socket indices false-positive: {rep_mix_ok}",
        )

        # Case 68 (Negative): `shots` dict with wall-clipped `targetEnemy.losClear=false` & `WeatheredStoneQuoins@0.3m` (FPS-LIke R910c) -> VETO
        dict_los_bad = td / "shots_los_blocked.json"
        dict_los_bad.write_text(
            json.dumps(
                {
                    "maxCombatDistM": 11.0,
                    "minSubjectHeightPx": 110.0,
                    "shots": {
                        "live_1p_spawn": {"file": "shot_01.png", "player": {"hp": 100, "phase": "live"}},
                        "live_3p_combat": {
                            "file": "shot_02.png",
                            "player": {"hp": 100, "phase": "live"},
                            "targetEnemy": {
                                "dist": 9.4,
                                "losClear": False,
                                "occluder": "WeatheredStoneQuoins@0.3m",
                                "screenBbox": {"heightPx": 118.0},
                            },
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        rep_los_bad = audit_multiframe_capture_sequence(dict_los_bad)
        _require(
            rep_los_bad["ok"] is False
            and any("COMBAT_SUBJECT_LOS_OCCLUDED" in e for e in rep_los_bad["issues"]),
            f"wall-clipped losClear=false capture did not veto: {rep_los_bad}",
        )

        # Case 69 (Positive): `shots` dict with `losClear=true`, `occluder=None`, `screenBbox.heightPx=124.5` -> PASS
        dict_los_ok = td / "shots_los_clear.json"
        dict_los_ok.write_text(
            json.dumps(
                {
                    "maxCombatDistM": 11.0,
                    "minSubjectHeightPx": 110.0,
                    "shots": {
                        "live_1p_spawn": {"file": "shot_01.png", "player": {"hp": 100, "phase": "live"}},
                        "live_3p_combat": {
                            "file": "shot_02.png",
                            "player": {"hp": 100, "phase": "live"},
                            "targetEnemy": {
                                "dist": 8.8,
                                "losClear": True,
                                "occluder": None,
                                "screenBbox": {"heightPx": 124.5},
                            },
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        rep_los_ok = audit_multiframe_capture_sequence(dict_los_ok)
        _require(
            rep_los_ok["ok"] is True and rep_los_ok["issues"] == [],
            f"losClear=true capture false-positive: {rep_los_ok}",
        )

        # v12 Top-Down Stone Scale / Dual-Rotation Blur & 1P Harsh fwidth White-Zebra Edge-Wear Gates (6 cases: 69 -> 75)
        # Case 70 (Negative): oversized `rad = rng.uniform(0.24, 0.54)` on `TILE_SIZE = 4.0` top-down lane baker (MOBA R938) -> VETO
        stone_rad_bad = td / "bake_giant_cobbles_bad.py"
        stone_rad_bad.write_text(
            "TILE_SIZE = 4.0\n"
            "def add_organic_stone_slab():\n"
            "    rad = rng.uniform(0.24, 0.54)\n",
            encoding="utf-8",
        )
        rep_rad_bad = audit_blender_pbr_bake_script(stone_rad_bad)
        _require(
            rep_rad_bad["ok"] is False
            and any("OVERSIZED_TOPDOWN_STONE_SLAB_RADIUS" in e for e in rep_rad_bad["issues"]),
            f"oversized 0.54m stone radius on 4m tile did not veto: {rep_rad_bad}",
        )

        # Case 71 (Positive): crisp 14-28cm stylized flagstones `rad = rng.uniform(0.11, 0.24)` on `TILE_SIZE = 4.0` (MOBA R939) -> PASS
        stone_rad_ok = td / "bake_crisp_flagstones_ok.py"
        stone_rad_ok.write_text(
            "TILE_SIZE = 4.0\n"
            "def add_organic_stone_slab():\n"
            "    rad = rng.uniform(0.11, 0.24)\n",
            encoding="utf-8",
        )
        rep_rad_ok = audit_blender_pbr_bake_script(stone_rad_ok)
        _require(rep_rad_ok["ok"] is True, f"crisp 0.24m stone radius falsely vetoed: {rep_rad_ok}")

        # Case 72 (Negative): oversized world-space cobble UV (<0.28/m) + linear dual-rotation normal/albedo mix blur -> VETO
        arena_uv_bad = td / "arena_cobble_bad.ts"
        arena_uv_bad.write_text(
            "const s = `\n"
            "  vec2 cobUvA = vec2(vArenaWorldPos.x * 0.16 - vArenaWorldPos.z * 0.08, vArenaWorldPos.x * 0.08 + vArenaWorldPos.z * 0.16);\n"
            "  vec2 cobUvB = vec2(vArenaWorldPos.x * 0.14 + vArenaWorldPos.z * 0.11, -vArenaWorldPos.x * 0.11 + vArenaWorldPos.z * 0.14);\n"
            "  vec4 c = mix(texture2D(map, cobUvA), texture2D(map, cobUvB), tileMix * 0.58);\n"
            "`;\n",
            encoding="utf-8",
        )
        rep_uv_bad = audit_webgl2_material_sampler_budget(arena_uv_bad)
        _require(
            rep_uv_bad["ok"] is False
            and any("TOPDOWN_OVERSIZED_COBBLESTONE_UV_SCALE" in e for e in rep_uv_bad["issues"])
            and any("LINEAR_DUAL_ROTATION_NORMAL_BLUR_MIX" in e for e in rep_uv_bad["issues"]),
            f"oversized cobble UV & linear dual-rotation mix did not veto: {rep_uv_bad}",
        )

        # Case 73 (Positive): >=0.38/m cobble UV + height-selected smoothstep transition -> PASS
        arena_uv_ok = td / "arena_cobble_ok.ts"
        arena_uv_ok.write_text(
            "const s = `\n"
            "  vec2 cobUvA = vec2(vArenaWorldPos.x * 0.435 - vArenaWorldPos.z * 0.134, vArenaWorldPos.x * 0.134 + vArenaWorldPos.z * 0.435);\n"
            "  vec2 cobUvB = vec2(vArenaWorldPos.x * 0.312 + vArenaWorldPos.z * 0.234, -vArenaWorldPos.x * 0.234 + vArenaWorldPos.z * 0.312);\n"
            "  float cobSel = smoothstep(0.42, 0.58, tileMix + (cobOrmB.b - cobOrmA.b) * 0.68);\n"
            "  vec3 cobStoneTex = mix(texture2D(map, cobUvA).rgb, texture2D(map, cobUvB).rgb, cobSel);\n"
            "`;\n",
            encoding="utf-8",
        )
        rep_uv_ok = audit_webgl2_material_sampler_budget(arena_uv_ok)
        _require(rep_uv_ok["ok"] is True, f"height-selected 0.455/m cobble UV falsely vetoed: {rep_uv_ok}")

        # Case 74 (Negative): harsh unsmoothed `fwidth(vNormal) * 8.4` driving white `vec3(0.86, 0.89, 0.94)` edge wear (FPS R911) -> VETO
        fp_fw_bad = td / "fp_edge_zebra_bad.ts"
        fp_fw_bad.write_text(
            "const glsl = `float ew = clamp(length(fwidth(vNormal) * 8.4), 0.0, 1.0); col = mix(col, vec3(0.86, 0.89, 0.94), ew);`;\n",
            encoding="utf-8",
        )
        rep_fw_bad = audit_webgl2_material_sampler_budget(fp_fw_bad)
        _require(
            rep_fw_bad["ok"] is False
            and any("HARSH_FWIDTH_WHITE_EDGE_WEAR_ALIASING" in e for e in rep_fw_bad["issues"]),
            f"harsh fwidth white edge-wear aliasing did not veto: {rep_fw_bad}",
        )

        # Case 75 (Positive): smoothstep anti-aliased `fwidth(vNormal)` with satin `vec3(0.26, 0.29, 0.34)` steel tint -> PASS
        fp_fw_ok = td / "fp_edge_satin_ok.ts"
        fp_fw_ok.write_text(
            "const glsl = `float ew = smoothstep(0.18, 0.62, length(fwidth(vNormal))) * fpEdgeBreak; col = mix(col, vec3(0.26, 0.29, 0.34), ew);`;\n",
            encoding="utf-8",
        )
        rep_fw_ok = audit_webgl2_material_sampler_budget(fp_fw_ok)
        _require(rep_fw_ok["ok"] is True, f"anti-aliased satin fwidth edge wear falsely vetoed: {rep_fw_ok}")

    print(
        json.dumps(
            {
                "ok": True,
                "testsPassed": 75,
                "goodWispiness": rep_good["wispinessIndex"],
                "vetoedBlobWispiness": rep_blob["wispinessIndex"],
                "riverFlowAngleStdDeg": rep_flow_ok["flowAngleStdDeg"],
                "riverWakePeak": rep_flow_ok["wakePeak"],
                "upscale2xWidth": rep_up2["width"],
                "vetoedLod0WastedTris": rep_lod_waste["wastedMultipassTris"],
                "vetoedTreeLod0WastedTris": rep_tree_waste["wastedMultipassTris"],
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--" in raw and ("_blender-internal-bake" in raw):
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true", help="Run 75 offline positive/negative/missing tests")
    sub = parser.add_subparsers(dest="cmd")

    p_bs = sub.add_parser("audit-bake-script", help="Audit headless Blender 4.5 PBR bake script for normal->Bump.Height, PIL & bmesh gap traps")
    p_bs.add_argument("--script", type=Path, required=True, help="Path to headless Blender Python bake script")

    p_ws = sub.add_parser("audit-webgl2-samplers", help="Audit WebGL2 onBeforeCompile PBR shaders for >16 sampler overflow & duplicate built-in slots")
    p_ws.add_argument("--path", type=Path, required=True, help="Path to TypeScript/JS file or directory")
    p_ws.add_argument("--csm-cascades", type=int, default=3, help="Shadow map cascade count (default 3)")
    p_ws.add_argument("--max-units", type=int, default=16, help="WebGL2 MAX_TEXTURE_IMAGE_UNITS budget (default 16)")

    p_cs = sub.add_parser("audit-capture-sequence", help="Audit multi-frame 16:9 capture JSON for monotonic timestamps, live phase & non-frozen action deltas")
    p_cs.add_argument("--manifest", type=Path, required=True, help="Path to capture sequence JSON")
    p_cs.add_argument("--min-action-rmse", type=float, default=0.015, help="Min pairwise RGB RMSE when actionSequence=true")
    p_cs.add_argument("--max-combat-dist", type=float, default=0.0, help="Optional max 3P combat subject distance in meters (e.g. 11.0)")
    p_cs.add_argument("--min-subject-height-px", type=float, default=0.0, help="Optional min 3P combat silhouette height in px (e.g. 110.0)")

    p_lod = sub.add_parser("audit-scene-prop-lod", help="Audit scene_manifest.json + GLBs for distant LOD0 scatter waste & UV2 island starvation")
    p_lod.add_argument("--manifest", type=Path, required=True, help="Path to scene_manifest.json")
    p_lod.add_argument("--multipass", type=int, default=4, help="Render pass multiplier (default 4: Shadow+Opaque+Reflector+Main)")
    p_lod.add_argument("--max-wasted-tris", type=int, default=12_000_000, help="Max allowed wasted multi-pass LOD0 scatter triangles")
    p_lod.add_argument("--max-uv2-verts", type=int, default=450_000, help="Max single-2K Smart-UV lightmap receiver glTF split vertices")

    p_flow = sub.add_parser("bake-river-flowmap", help="Bake offline 2D potential-flow river flowmap & slope-gated wake/riffle PNG")
    p_flow.add_argument("--heightmap", type=Path, required=True, help="Input height_slope_map.png / terrain_height_1k.png")
    p_flow.add_argument("--out", type=Path, required=True, help="Output RGBA8 flow_wake_map.png")
    p_flow.add_argument("--flow-dir", type=str, default="0.0,1.0", help="Downstream UV flow vector dx,dy (default 0.0,1.0)")
    p_flow.add_argument("--obstacle", action="append", default=[], help="Optional u,v,radius_uv pier/boulder obstacle (repeatable)")
    p_flow.add_argument("--upscale", type=int, default=1, choices=[1, 2, 3, 4], help="Sub-texel upscale factor 1..4 (e.g. 2 -> 1024px 14cm/px sharp rock wakes)")
    p_flow.add_argument("--seed", type=int, default=929)

    p_vfx = sub.add_parser("bake-vfx-flipbook", help="Bake curl-eroded RGBA8 volumetric smoke flipbook PNG")
    p_vfx.add_argument("--out", type=Path, required=True)
    p_vfx.add_argument("--grid", type=int, default=4)
    p_vfx.add_argument("--tile-size", type=int, default=128)
    p_vfx.add_argument("--seed", type=int, default=701)

    p_ins = sub.add_parser("inspect-glb-uv2", help="Inspect GLB for TEXCOORD_0 + TEXCOORD_1 + TANGENT & lightmap/AO")
    p_ins.add_argument("glb", type=Path)
    p_ins.add_argument("--lightmap", type=Path, default=None)
    p_ins.add_argument("--ao", type=Path, default=None)
    p_ins.add_argument("--splatmap", type=Path, default=None)
    p_ins.add_argument("--heightmap", type=Path, default=None)
    p_ins.add_argument("--allow-atlas-uv0", action="store_true", help="Allow [0,1] atlas TEXCOORD_0 on imported GLBs")
    p_ins.add_argument("--allow-partial-uv2", action="store_true", help="Allow selective UV2 receivers (requires >=1 UV2 prim)")
    p_ins.add_argument("--max-multipass-verts", type=int, default=0, help="Veto GLB exceeding 3-pass VSync vertex budget (e.g. 32500)")

    p_run = sub.add_parser("run-blender-bake", help="Invoke headless Blender 4.5 to bake UV2 Lightmap GI + AO + GLB")
    p_run.add_argument("--out-dir", type=Path, required=True)
    p_run.add_argument("--input-glb", type=Path, default=None, help="Optional existing scene/arch GLB to import & bake")
    p_run.add_argument("--out-glb", type=Path, default=None, help="Optional output GLB path")
    p_run.add_argument("--blender-bin", type=Path, default=None)
    p_run.add_argument("--bake-res", type=int, default=512)
    p_run.add_argument("--samples", type=int, default=24)
    p_run.add_argument("--sculpt-once", action="store_true")
    p_run.add_argument("--allow-input-sculpt", action="store_true", help="Allow --sculpt-once scaling on --input-glb props")
    p_run.add_argument("--draco", action="store_true", help="Export GLB with Draco level-6 compression (recommended for multi-mesh Web scenes)")
    p_run.add_argument("--indirect-only", action="store_true", default=True, help="Bake pure indirect GI (default)")
    p_run.add_argument("--include-direct", action="store_true", help="Include direct sun pass for unlit-only scenes")
    p_run.add_argument("--neutral-collector-only", action="store_true", help="Disable in-place color bleed & use grey collector")
    p_run.add_argument("--hdr-max", type=float, default=0.0, help="Optional linear HDR range (e.g. 3.0) encoded with gamma 1/2.2")

    p_int = sub.add_parser("_blender-internal-bake")
    p_int.add_argument("--out-dir", type=Path, required=True)
    p_int.add_argument("--input-glb", type=Path, default=None)
    p_int.add_argument("--out-glb", type=Path, default=None)
    p_int.add_argument("--bake-res", type=int, default=512)
    p_int.add_argument("--samples", type=int, default=24)
    p_int.add_argument("--sculpt-once", action="store_true")
    p_int.add_argument("--allow-input-sculpt", action="store_true")
    p_int.add_argument("--draco", action="store_true")
    p_int.add_argument("--indirect-only", action="store_true", default=True)
    p_int.add_argument("--include-direct", action="store_true")
    p_int.add_argument("--neutral-collector-only", action="store_true")
    p_int.add_argument("--hdr-max", type=float, default=0.0)

    args = parser.parse_args(raw)
    if args.selftest:
        return run_selftest()
    if args.cmd == "audit-bake-script":
        rep_bs = audit_blender_pbr_bake_script(args.script)
        out_bs = json.dumps(rep_bs)
        if not rep_bs["ok"]:
            print(out_bs, file=sys.stderr)
            return 1
        print(out_bs)
        return 0
    if args.cmd == "audit-webgl2-samplers":
        rep_ws = audit_webgl2_material_sampler_budget(
            args.path,
            csm_cascades=args.csm_cascades,
            max_units=args.max_units,
        )
        out_ws = json.dumps(rep_ws)
        if not rep_ws["ok"]:
            print(out_ws, file=sys.stderr)
            return 1
        print(out_ws)
        return 0
    if args.cmd == "audit-capture-sequence":
        rep_cs = audit_multiframe_capture_sequence(
            args.manifest,
            min_action_rmse=args.min_action_rmse,
            max_combat_dist_m=args.max_combat_dist,
            min_subject_height_px=args.min_subject_height_px,
        )
        out_cs = json.dumps(rep_cs)
        if not rep_cs["ok"]:
            print(out_cs, file=sys.stderr)
            return 1
        print(out_cs)
        return 0
    if args.cmd == "audit-scene-prop-lod":
        rep_lod = audit_scene_prop_lod_budget(
            args.manifest,
            multipass_count=args.multipass,
            max_wasted_multipass_tris=args.max_wasted_tris,
            max_single_uv2_bake_verts=args.max_uv2_verts,
        )
        out_s = json.dumps(rep_lod)
        if not rep_lod["ok"]:
            print(out_s, file=sys.stderr)
            return 1
        print(out_s)
        return 0
    if args.cmd == "bake-river-flowmap":
        if not args.heightmap.is_file():
            print(json.dumps({"ok": False, "issues": [f"MISSING_HEIGHTMAP_PNG:{args.heightmap.name}"]}), file=sys.stderr)
            return 1
        fparts = [float(p.strip()) for p in args.flow_dir.split(",")]
        if len(fparts) != 2:
            print(json.dumps({"ok": False, "issues": ["INVALID_FLOW_DIR_FORMAT"]}), file=sys.stderr)
            return 1
        obs_parsed: list[tuple[float, float, float]] = []
        for raw_o in args.obstacle:
            op = [float(p.strip()) for p in str(raw_o).split(",")]
            if len(op) != 3:
                print(json.dumps({"ok": False, "issues": [f"INVALID_OBSTACLE_SPEC:{raw_o}"]}), file=sys.stderr)
                return 1
            obs_parsed.append((op[0], op[1], op[2]))
        hm_bytes = args.heightmap.read_bytes()
        flow_blob = synthesize_river_flow_wake_map(
            hm_bytes,
            flow_dir=(fparts[0], fparts[1]),
            obstacles=obs_parsed,
            seed=args.seed,
            upscale=args.upscale,
        )
        rep_f = verify_river_flow_wake_map(flow_blob, hm_bytes)
        if not rep_f["ok"]:
            print(json.dumps(rep_f), file=sys.stderr)
            return 1
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(flow_blob)
        print(json.dumps({**rep_f, "out": args.out.name}))
        return 0
    if args.cmd == "bake-vfx-flipbook":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        blob = synthesize_curl_smoke_flipbook(grid=args.grid, tile_size=args.tile_size, seed=args.seed)
        rep = verify_flipbook_wispiness(blob, grid=args.grid)
        if not rep["ok"]:
            print(json.dumps(rep), file=sys.stderr)
            return 1
        args.out.write_bytes(blob)
        print(json.dumps({**rep, "out": args.out.name}))
        return 0
    if args.cmd == "inspect-glb-uv2":
        rep = inspect_glb_uv2_and_lightmap(
            args.glb,
            lightmap_png_path=args.lightmap,
            ao_png_path=args.ao,
            splatmap_png_path=args.splatmap,
            heightmap_png_path=args.heightmap,
            allow_atlas_uv0=args.allow_atlas_uv0,
            allow_partial_uv2=args.allow_partial_uv2,
            max_multipass_verts=args.max_multipass_verts,
        )
        print(json.dumps(rep))
        return 0 if rep["ok"] else 1
    if args.cmd == "_blender-internal-bake":
        manifest = _run_inside_blender(
            args.out_dir.resolve(),
            bake_res=args.bake_res,
            samples=args.samples,
            sculpt_once=args.sculpt_once,
            input_glb=(args.input_glb.resolve() if args.input_glb is not None else None),
            out_glb=(args.out_glb.resolve() if args.out_glb is not None else None),
            indirect_only=(not args.include_direct),
            preserve_color_bleed=(not args.neutral_collector_only),
            hdr_max=args.hdr_max,
            allow_input_sculpt=args.allow_input_sculpt,
            export_draco=args.draco,
        )
        print("BLENDER_UV2_GI_BAKE_DONE:" + json.dumps(manifest))
        return 0
    if args.cmd == "run-blender-bake":
        if args.input_glb is not None and not args.input_glb.is_file():
            print(
                json.dumps({"ok": False, "issues": [f"MISSING_INPUT_GLB:{args.input_glb.name}"]}),
                file=sys.stderr,
            )
            return 1
        resolved_out_dir = args.out_dir.resolve()
        resolved_out_dir.mkdir(parents=True, exist_ok=True)
        blender_exe = discover_blender_45(args.blender_bin)
        cmd = [
            str(blender_exe),
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "_blender-internal-bake",
            "--out-dir",
            str(resolved_out_dir),
            "--bake-res",
            str(args.bake_res),
            "--samples",
            str(args.samples),
        ]
        if args.input_glb is not None:
            cmd.extend(["--input-glb", str(args.input_glb.resolve())])
        if args.out_glb is not None:
            cmd.extend(["--out-glb", str(args.out_glb.resolve())])
        if args.sculpt_once:
            cmd.append("--sculpt-once")
        if args.allow_input_sculpt:
            cmd.append("--allow-input-sculpt")
        if args.draco:
            cmd.append("--draco")
        if args.include_direct:
            cmd.append("--include-direct")
        if args.neutral_collector_only:
            cmd.append("--neutral-collector-only")
        if args.hdr_max > 0.0:
            cmd.extend(["--hdr-max", str(args.hdr_max)])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            print(proc.stdout[-1500:], file=sys.stderr)
            print(proc.stderr[-1500:], file=sys.stderr)
            return proc.returncode
        target_glb = (
            args.out_glb.resolve()
            if args.out_glb is not None
            else (
                resolved_out_dir / f"{args.input_glb.stem}_uv2_gi.glb"
                if args.input_glb is not None
                else resolved_out_dir / "meandering_canyon_uv2_gi.glb"
            )
        )
        rep = inspect_glb_uv2_and_lightmap(
            target_glb,
            lightmap_png_path=resolved_out_dir / "lightmap_gi.png",
            ao_png_path=resolved_out_dir / "ao_map.png",
            splatmap_png_path=(None if args.input_glb is not None else resolved_out_dir / "splatmap_rgba.png"),
            heightmap_png_path=(None if args.input_glb is not None else resolved_out_dir / "height_slope_map.png"),
            allow_atlas_uv0=(args.input_glb is not None),
        )
        vfx_rep = verify_flipbook_wispiness((resolved_out_dir / "muzzle_smoke_curl_4x4.png").read_bytes(), grid=4)
        combined = {
            "ok": bool(rep["ok"] and vfx_rep["ok"]),
            "mode": "external_glb" if args.input_glb is not None else "synthetic_canyon",
            "indirectOnly": not args.include_direct,
            "uv2Stage": rep,
            "vfxFlipbook": vfx_rep,
        }
        print(json.dumps(combined))
        return 0 if combined["ok"] else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
