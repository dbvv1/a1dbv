#!/usr/bin/env python3
"""Engine-agnostic UV Gutter Margin Dilator for PBR textures & GLB assets.

Eliminates near-zero UV gutter black borders (<= threshold/255) that bleed
shiny/plastic mipmap seams across rock, wall, and prop silhouettes in WebGL2,
WebGPU/TSL, Unity, and Unreal Engine.

Key guarantees:
  - Valid interior pixels (channel > threshold) are NEVER modified.
  - Uses iterative 8-neighbor pull/dilation from valid island edges outward
    (pure Pillow + NumPy when installed; falls back to stdlib queue on Pillow-only).
  - Supports standalone images (PNG/JPG/WebP) and embedded glTF 2.0 GLB
    metallicRoughnessTexture maps, preserving every other chunk and extension.

Usage:
  python3 uv_gutter_margin_dilator.py --input rock_rough.png --output rock_rough_fixed.png
  python3 uv_gutter_margin_dilator.py --input moss_rock_0.glb --output moss_rock_0_fixed.glb
  python3 uv_gutter_margin_dilator.py --input moss_rock_0.glb --dry-run --json
  python3 uv_gutter_margin_dilator.py --selftest
"""

from __future__ import annotations

import argparse
import io
import json
import struct
import sys
import tempfile
from collections import deque
from pathlib import Path
from typing import Any

try:
    from PIL import Image as _PIL_Image  # type: ignore
except Exception:
    _PIL_Image = None

try:
    import numpy as _np  # type: ignore
except Exception:
    _np = None

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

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
    if any(tok in name for tok in _GLASS_NAME_TOKENS):
        return True
    return False


def _pad4(data: bytes, fill: bytes = b"\x00") -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + (fill * (4 - rem))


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


def _pack_glb(gltf: dict[str, Any], bin_chunk: bytes) -> bytes:
    json_bytes = _pad4(json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8"), b" ")
    bin_bytes = _pad4(bin_chunk, b"\x00")
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    header = struct.pack("<III", GLB_MAGIC, 2, total_len)
    return (
        header
        + struct.pack("<II", len(json_bytes), CHUNK_JSON)
        + json_bytes
        + struct.pack("<II", len(bin_bytes), CHUNK_BIN)
        + bin_bytes
    )


def _dilate_image_numpy(rgb_arr: Any, threshold: int, channel: int, max_passes: int) -> tuple[Any, dict[str, Any]]:
    h, w, _ = rgb_arr.shape
    total_px = int(h * w)
    chan = rgb_arr[:, :, channel] if 0 <= channel < 3 else rgb_arr.max(axis=2)
    valid = chan > threshold
    before_black = int(total_px - int(valid.sum()))
    if before_black == 0 or int(valid.sum()) == 0:
        return rgb_arr, {
            "width": w,
            "height": h,
            "totalPixels": total_px,
            "gutterPixelsBefore": before_black,
            "gutterPixelsFilled": 0,
            "gutterPixelsAfter": before_black,
            "gutterFracBefore": round(before_black / max(1, total_px), 4),
            "gutterFracAfter": round(before_black / max(1, total_px), 4),
            "passes": 0,
            "backend": "numpy",
        }

    out = rgb_arr.copy()
    filled_mask = valid.copy()
    passes = 0
    shifts = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    pass_limit = max_passes if max_passes > 0 else max(h, w)

    while passes < pass_limit:
        missing = ~filled_mask
        if not bool(missing.any()):
            break
        sum_rgb = _np.zeros((h, w, 3), dtype=_np.float32)
        cnt = _np.zeros((h, w), dtype=_np.float32)
        for dy, dx in shifts:
            src_y0 = max(0, -dy)
            src_y1 = h - max(0, dy)
            src_x0 = max(0, -dx)
            src_x1 = w - max(0, dx)
            dst_y0 = max(0, dy)
            dst_y1 = h - max(0, -dy)
            dst_x0 = max(0, dx)
            dst_x1 = w - max(0, -dx)
            m = filled_mask[src_y0:src_y1, src_x0:src_x1]
            if bool(m.any()):
                cnt[dst_y0:dst_y1, dst_x0:dst_x1] += m
                sum_rgb[dst_y0:dst_y1, dst_x0:dst_x1] += (
                    out[src_y0:src_y1, src_x0:src_x1] * m[:, :, None]
                )
        grow = missing & (cnt > 0)
        if not bool(grow.any()):
            break
        out[grow] = _np.clip(_np.rint(sum_rgb[grow] / cnt[grow, None]), 0, 255).astype(_np.uint8)
        filled_mask[grow] = True
        passes += 1

    after_black = int(total_px - int(filled_mask.sum()))
    return out, {
        "width": w,
        "height": h,
        "totalPixels": total_px,
        "gutterPixelsBefore": before_black,
        "gutterPixelsFilled": before_black - after_black,
        "gutterPixelsAfter": after_black,
        "gutterFracBefore": round(before_black / max(1, total_px), 4),
        "gutterFracAfter": round(after_black / max(1, total_px), 4),
        "passes": passes,
        "backend": "numpy",
    }


def _dilate_image_python(im: Any, threshold: int, channel: int, max_passes: int) -> tuple[Any, dict[str, Any]]:
    w, h = im.size
    total_px = w * h
    src = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    out = list(src)
    valid = [False] * total_px
    q: deque[tuple[int, int, int]] = deque()
    for y in range(h):
        row = y * w
        for x in range(w):
            px = src[row + x]
            v = px[channel] if 0 <= channel < 3 else max(px[0], px[1], px[2])
            if v > threshold:
                valid[row + x] = True
    before_black = sum(1 for ok in valid if not ok)
    if before_black == 0 or before_black == total_px:
        return im, {
            "width": w,
            "height": h,
            "totalPixels": total_px,
            "gutterPixelsBefore": before_black,
            "gutterPixelsFilled": 0,
            "gutterPixelsAfter": before_black,
            "gutterFracBefore": round(before_black / max(1, total_px), 4),
            "gutterFracAfter": round(before_black / max(1, total_px), 4),
            "passes": 0,
            "backend": "python-bfs",
        }

    shifts = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    for y in range(h):
        row = y * w
        for x in range(w):
            if not valid[row + x]:
                for dy, dx in shifts:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and valid[ny * w + nx]:
                        q.append((x, y, 1))
                        break

    seen = {y * w + x for x, y, _ in q}
    max_depth = 0
    while q:
        x, y, d = q.popleft()
        if max_passes > 0 and d > max_passes:
            continue
        idx = y * w + x
        if valid[idx]:
            continue
        sr = sg = sb = cnt = 0
        for dy, dx in shifts:
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and valid[ny * w + nx]:
                npx = out[ny * w + nx]
                sr += npx[0]
                sg += npx[1]
                sb += npx[2]
                cnt += 1
        if cnt == 0:
            continue
        out[idx] = (int(round(sr / cnt)), int(round(sg / cnt)), int(round(sb / cnt)))
        valid[idx] = True
        if d > max_depth:
            max_depth = d
        for dy, dx in shifts:
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w:
                nidx = ny * w + nx
                if not valid[nidx] and nidx not in seen:
                    seen.add(nidx)
                    q.append((nx, ny, d + 1))

    after_black = sum(1 for ok in valid if not ok)
    res_im = _PIL_Image.new("RGB", (w, h))
    res_im.putdata(out)
    return res_im, {
        "width": w,
        "height": h,
        "totalPixels": total_px,
        "gutterPixelsBefore": before_black,
        "gutterPixelsFilled": before_black - after_black,
        "gutterPixelsAfter": after_black,
        "gutterFracBefore": round(before_black / max(1, total_px), 4),
        "gutterFracAfter": round(after_black / max(1, total_px), 4),
        "passes": max_depth,
        "backend": "python-bfs",
    }


def dilate_image_bytes(
    image_bytes: bytes,
    threshold: int = 12,
    channel: int = 1,
    max_passes: int = 0,
    output_format: str = "PNG",
) -> tuple[bytes, dict[str, Any]]:
    if _PIL_Image is None:
        raise RuntimeError(
            "Pillow (PIL) is required to dilate image pixels. "
            "On Windows, run with `python` (or Blender's bundled Python) instead of `python3` if PIL is absent there, "
            "and check $LASTEXITCODE so batch loops do not mask failures."
        )
    with _PIL_Image.open(io.BytesIO(image_bytes)) as im:
        rgb = im.convert("RGB")
        if _np is not None:
            arr = _np.asarray(rgb, dtype=_np.uint8)
            fixed_arr, stats = _dilate_image_numpy(arr, threshold=threshold, channel=channel, max_passes=max_passes)
            fixed_im = _PIL_Image.fromarray(fixed_arr, mode="RGB")
        else:
            fixed_im, stats = _dilate_image_python(rgb, threshold=threshold, channel=channel, max_passes=max_passes)
    if stats["gutterPixelsFilled"] == 0:
        return image_bytes, stats
    buf = io.BytesIO()
    fmt = output_format.upper()
    if fmt == "PNG":
        fixed_im.save(buf, format="PNG", optimize=False)
    elif fmt == "WEBP":
        fixed_im.save(buf, format="WEBP", lossless=True)
    else:
        fixed_im.save(buf, format=fmt)
    return buf.getvalue(), stats


def dilate_glb_mr_textures(
    glb_path: Path,
    out_path: Path | None,
    threshold: int = 12,
    max_passes: int = 0,
    dry_run: bool = False,
    skip_shared_glass: bool = True,
) -> dict[str, Any]:
    raw = glb_path.read_bytes()
    gltf, bin_chunk = _parse_glb(raw)
    textures = gltf.get("textures") or []
    images = gltf.get("images") or []
    buffer_views = gltf.get("bufferViews") or []

    mr_img_indices: list[int] = []
    seen_img: set[int] = set()
    sharing_mats: dict[int, list[str]] = {}
    glass_mats: dict[int, list[str]] = {}
    for mat in gltf.get("materials") or []:
        mat_name = str(mat.get("name") or "<unnamed>")
        is_glass = _is_specular_or_glass_material(mat)
        pbr = mat.get("pbrMetallicRoughness") or {}
        mr_tex = pbr.get("metallicRoughnessTexture")
        if isinstance(mr_tex, dict) and mr_tex.get("index") is not None:
            t_idx = int(mr_tex["index"])
            if 0 <= t_idx < len(textures):
                s_idx = textures[t_idx].get("source")
                if isinstance(s_idx, int) and 0 <= s_idx < len(images):
                    sharing_mats.setdefault(s_idx, []).append(mat_name)
                    if is_glass:
                        glass_mats.setdefault(s_idx, []).append(mat_name)
                    if s_idx not in seen_img:
                        seen_img.add(s_idx)
                        mr_img_indices.append(s_idx)

    replaced_by_bv: dict[int, bytes] = {}
    img_reports: list[dict[str, Any]] = []
    modified_count = 0
    skipped_glass_count = 0

    for s_idx in mr_img_indices:
        img = images[s_idx]
        if skip_shared_glass and glass_mats.get(s_idx):
            skipped_glass_count += 1
            img_reports.append(
                {
                    "imageIndex": s_idx,
                    "name": img.get("name", ""),
                    "skipped": "shared_with_specular_or_glass_material",
                    "sharingMaterials": sharing_mats.get(s_idx, []),
                    "glassMaterials": glass_mats.get(s_idx, []),
                }
            )
            continue
        bv_idx = img.get("bufferView")
        if bv_idx is None or not (0 <= int(bv_idx) < len(buffer_views)):
            img_reports.append({"imageIndex": s_idx, "name": img.get("name", ""), "skipped": "no_bufferView"})
            continue
        bv_idx = int(bv_idx)
        bv = buffer_views[bv_idx]
        start = int(bv.get("byteOffset", 0))
        end = start + int(bv.get("byteLength", 0))
        orig_bytes = bin_chunk[start:end]
        fixed_bytes, stats = dilate_image_bytes(
            orig_bytes,
            threshold=threshold,
            channel=1,  # glTF metallicRoughnessTexture green channel = roughness
            max_passes=max_passes,
            output_format="PNG",
        )
        rep = {"imageIndex": s_idx, "name": img.get("name", ""), "bufferView": bv_idx, **stats}
        if stats["gutterPixelsFilled"] > 0:
            replaced_by_bv[bv_idx] = fixed_bytes
            img["mimeType"] = "image/png"
            modified_count += 1
        img_reports.append(rep)

    out_bytes_len = len(raw)
    if modified_count > 0 and not dry_run and out_path is not None:
        # Rebuild BIN chunk while updating bufferView byteOffset/byteLength cleanly
        new_bin = bytearray()
        # Preserve original order of bufferViews by sorting by byteOffset
        ordered_bv_indices = sorted(
            range(len(buffer_views)),
            key=lambda i: int(buffer_views[i].get("byteOffset", 0)),
        )
        for i in ordered_bv_indices:
            bv = buffer_views[i]
            while len(new_bin) % 4 != 0:
                new_bin.append(0)
            new_offset = len(new_bin)
            if i in replaced_by_bv:
                payload = replaced_by_bv[i]
            else:
                s = int(bv.get("byteOffset", 0))
                e = s + int(bv.get("byteLength", 0))
                payload = bin_chunk[s:e]
            new_bin.extend(payload)
            bv["byteOffset"] = new_offset
            bv["byteLength"] = len(payload)
        if gltf.get("buffers"):
            gltf["buffers"][0]["byteLength"] = len(new_bin)
        packed = _pack_glb(gltf, bytes(new_bin))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(packed)
        out_bytes_len = len(packed)

    return {
        "ok": True,
        "input": str(glb_path),
        "output": str(out_path) if (out_path is not None and not dry_run and modified_count > 0) else None,
        "dryRun": dry_run,
        "mrImagesChecked": len(mr_img_indices),
        "mrImagesModified": modified_count,
        "mrImagesSkippedGlass": skipped_glass_count,
        "inputBytes": len(raw),
        "outputBytes": out_bytes_len,
        "images": img_reports,
    }


def _run_selftest() -> int:
    if _PIL_Image is None:
        print("SELFTEST SKIP: Pillow not installed", file=sys.stderr)
        return 1

    passed = 0
    # 1) Standalone PNG with black UV gutter -> interior unchanged, gutter filled
    w, h = 16, 16
    im = _PIL_Image.new("RGB", (w, h), (0, 0, 0))
    for y in range(4, 12):
        for x in range(4, 12):
            im.putpixel((x, y), (0, 210 + ((x + y) % 15), 0))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    fixed_bytes, stats = dilate_image_bytes(buf.getvalue(), threshold=2, channel=1)
    assert stats["gutterPixelsBefore"] == 192, stats
    assert stats["gutterPixelsFilled"] == 192, stats
    assert stats["gutterPixelsAfter"] == 0, stats
    with _PIL_Image.open(io.BytesIO(fixed_bytes)) as fim:
        for y in range(4, 12):
            for x in range(4, 12):
                assert fim.getpixel((x, y)) == im.getpixel((x, y)), f"Interior altered at {(x, y)}"
    passed += 1

    # 2) Clean image with zero black gutter -> untouched (0 filled)
    clean_im = _PIL_Image.new("RGB", (8, 8), (0, 200, 0))
    cbuf = io.BytesIO()
    clean_im.save(cbuf, format="PNG")
    _, cstats = dilate_image_bytes(cbuf.getvalue(), threshold=2, channel=1)
    assert cstats["gutterPixelsBefore"] == 0 and cstats["gutterPixelsFilled"] == 0, cstats
    passed += 1

    # 3) GLB round-trip with embedded MR texture having black gutter
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        gltf = {
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(buf.getvalue())}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(buf.getvalue())}],
            "images": [{"name": "test_mr", "mimeType": "image/png", "bufferView": 0}],
            "textures": [{"source": 0}],
            "materials": [
                {
                    "name": "moss_rock_mat",
                    "pbrMetallicRoughness": {
                        "metallicFactor": 0.0,
                        "roughnessFactor": 1.0,
                        "metallicRoughnessTexture": {"index": 0},
                    },
                }
            ],
        }
        src_glb = td_path / "src.glb"
        dst_glb = td_path / "dst.glb"
        src_glb.write_bytes(_pack_glb(gltf, buf.getvalue()))
        rep = dilate_glb_mr_textures(src_glb, dst_glb, threshold=2)
        assert rep["ok"] and rep["mrImagesModified"] == 1 and dst_glb.is_file(), rep
        # Re-check packed GLB
        r_gltf, r_bin = _parse_glb(dst_glb.read_bytes())
        bv0 = r_gltf["bufferViews"][0]
        img_bytes = r_bin[bv0["byteOffset"] : bv0["byteOffset"] + bv0["byteLength"]]
        _, after_stats = dilate_image_bytes(img_bytes, threshold=2, channel=1)
        assert after_stats["gutterPixelsAfter"] == 0, after_stats
        passed += 1

        # 4) Missing input check
        try:
            dilate_glb_mr_textures(td_path / "does_not_exist.glb", None)
            raise AssertionError("Expected FileNotFoundError")
        except FileNotFoundError:
            passed += 1

    # 5) JPEG ringing halo (3..8/255) around island must NOT flood gutter with 0.012
    rim = _PIL_Image.new("RGB", (12, 12), (0, 0, 0))
    for y in range(4, 8):
        for x in range(4, 8):
            rim.putpixel((x, y), (0, 220, 0))
    rim.putpixel((3, 5), (0, 4, 0))  # simulate JPEG ringing pixel
    rbuf = io.BytesIO()
    rim.save(rbuf, format="PNG")
    rfixed, rstats = dilate_image_bytes(rbuf.getvalue(), threshold=12, channel=1)
    assert rstats["gutterPixelsAfter"] == 0, rstats
    with _PIL_Image.open(io.BytesIO(rfixed)) as rfim:
        assert rfim.getpixel((0, 0))[1] >= 200, rfim.getpixel((0, 0))
    passed += 1

    # 6) Shared ARM texture referenced by a glass/transmissive material must be skipped by default
    with tempfile.TemporaryDirectory() as td2:
        td2_path = Path(td2)
        g_gltf = {
            "asset": {"version": "2.0"},
            "buffers": [{"byteLength": len(rbuf.getvalue())}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(rbuf.getvalue())}],
            "images": [{"name": "street_lamp_arm", "mimeType": "image/png", "bufferView": 0}],
            "textures": [{"source": 0}],
            "materials": [
                {
                    "name": "street_lamp_iron",
                    "pbrMetallicRoughness": {"metallicRoughnessTexture": {"index": 0}},
                },
                {
                    "name": "street_lamp_glass",
                    "alphaMode": "BLEND",
                    "pbrMetallicRoughness": {"metallicRoughnessTexture": {"index": 0}},
                },
            ],
        }
        glass_glb = td2_path / "street_lamp.glb"
        glass_out = td2_path / "street_lamp_out.glb"
        glass_glb.write_bytes(_pack_glb(g_gltf, rbuf.getvalue()))
        grep = dilate_glb_mr_textures(glass_glb, glass_out, threshold=12, skip_shared_glass=True)
        assert grep["mrImagesModified"] == 0 and grep["mrImagesSkippedGlass"] == 1, grep
        assert grep["images"][0]["skipped"] == "shared_with_specular_or_glass_material", grep
        assert not glass_out.exists(), "Skipped glass GLB must not write output"
        passed += 1

    print(f"SELFTEST PASS: {passed}/6 checks green")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Dilate near-zero UV gutter pixels in PBR textures or GLB files.")
    ap.add_argument("--input", type=Path, help="Input image (.png/.jpg/.webp) or .glb file")
    ap.add_argument("--output", type=Path, help="Output file path")
    ap.add_argument("--in-place", action="store_true", help="Overwrite input file in place")
    ap.add_argument(
        "--threshold",
        type=int,
        default=12,
        help="Gutter threshold (<= value/255 treated as gutter; default 12 strips JPEG 3..8/255 ringing halos)",
    )
    ap.add_argument("--channel", type=int, default=1, help="Channel index for standalone images (0=R,1=G,2=B,-1=max)")
    ap.add_argument("--max-passes", type=int, default=0, help="Max dilation passes (0 = full fill)")
    ap.add_argument("--dry-run", action="store_true", help="Inspect gutter coverage without writing output")
    ap.add_argument(
        "--force-glass",
        action="store_true",
        help="Allow dilating MR textures even when shared with a glass/mirror/BLEND material",
    )
    ap.add_argument("--json", action="store_true", help="Print JSON summary")
    ap.add_argument("--selftest", action="store_true", help="Run built-in unit tests")
    args = ap.parse_args()

    if args.selftest:
        return _run_selftest()

    if not args.input:
        ap.error("--input is required unless --selftest is set")
    if not (0 <= args.threshold <= 64):
        ap.error("--threshold must be between 0 and 64")
    in_path = args.input
    if not in_path.is_file():
        print(f"Error: input not found: {in_path}", file=sys.stderr)
        return 1

    out_path = in_path if args.in_place else args.output
    if not args.dry_run and out_path is None:
        ap.error("Specify --output or --in-place (or --dry-run)")

    suf = in_path.suffix.lower()
    if suf == ".glb":
        report = dilate_glb_mr_textures(
            in_path,
            out_path=out_path,
            threshold=args.threshold,
            max_passes=args.max_passes,
            dry_run=args.dry_run,
            skip_shared_glass=not args.force_glass,
        )
    elif suf in (".png", ".jpg", ".jpeg", ".webp"):
        orig = in_path.read_bytes()
        fmt = "WEBP" if suf == ".webp" else "PNG"
        fixed, stats = dilate_image_bytes(
            orig,
            threshold=args.threshold,
            channel=args.channel,
            max_passes=args.max_passes,
            output_format=fmt,
        )
        if not args.dry_run and out_path is not None and stats["gutterPixelsFilled"] > 0:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(fixed)
        report = {
            "ok": True,
            "input": str(in_path),
            "output": str(out_path) if (not args.dry_run and stats["gutterPixelsFilled"] > 0) else None,
            "dryRun": args.dry_run,
            **stats,
        }
    else:
        print(f"Error: unsupported file type: {suf}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        if suf == ".glb":
            print(
                f"[UV-Gutter] {in_path.name}: modified {report['mrImagesModified']}/{report['mrImagesChecked']} "
                f"MR textures ({report['inputBytes']} -> {report['outputBytes']} B)"
            )
            for imr in report["images"]:
                if "gutterFracBefore" in imr:
                    print(
                        f"  - img[{imr['imageIndex']}] {imr['name']}: "
                        f"{imr['gutterFracBefore']:.1%} -> {imr['gutterFracAfter']:.1%} "
                        f"(filled {imr['gutterPixelsFilled']} px in {imr['passes']} passes, {imr['backend']})"
                    )
        else:
            print(
                f"[UV-Gutter] {in_path.name}: {report['gutterFracBefore']:.1%} -> {report['gutterFracAfter']:.1%} "
                f"(filled {report['gutterPixelsFilled']} px in {report['passes']} passes, {report['backend']})"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
