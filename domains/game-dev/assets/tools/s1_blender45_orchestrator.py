#!/usr/bin/env python3
"""Zero-dependency orchestrator for Blender 4.5 LTS headless 3A asset/animation production, Nano Banana 2K masters & Poly Haven CC0.

Subcommands:
  --selftest             Offline contract verification (Blender discovery, PNG/JPEG 2K audit, seam/watermark prep, GLB PBR/TANGENT/Armature/NLA & 16:9 screenshot verifier)
  fetch-polyhaven        Download & MD5-verify Poly Haven CC0 4K .hdr, 2K PBR PNG maps, or 2K glTF 3D models (`--kind hdri|pbr|model`)
  prep-nb-albedo         Heal bottom-right watermark corner & close toroidal seams on a 2K Nano Banana Albedo PNG
  run-suite              End-to-end Blender 4.5 build (3 hard-surface GLBs + 16-bone 3-clip rigged GLB + 1920x1080 16:9 showcase PNG)
  verify-glb             Inspect exported .glb for 2K baked PBR slots, UVs, TANGENT, sockets, Armature skinning & multi-clip NLA animations
  verify-screenshots     Enforce 16:9 >=1280x720 purity across a screenshot directory (reject icons, square textures & low-res renders)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zlib

THIS_DIR = Path(__file__).resolve().parent
HARD_SURFACE_SCRIPT = THIS_DIR / "blender45_hard_surface_and_bake.py"
RIG_SHOWCASE_SCRIPT = THIS_DIR / "blender45_rig_anim_and_showcase.py"
PNG_SIG = b"\x89PNG\r\n\x1a\n"
JPEG_SOI = b"\xff\xd8"
USER_AGENT = "a1dbv-s1-blender45-pipeline/1.0"


def discover_blender_binary(explicit: Path | None = None) -> Path:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    for env_k in ("BLENDER_BIN", "BLENDER_EXE"):
        ev = os.environ.get(env_k, "").strip()
        if ev:
            candidates.append(Path(ev))
    which_b = shutil.which("blender")
    if which_b:
        candidates.append(Path(which_b))
    tools_dir = Path.home() / "Tools"
    if tools_dir.is_dir():
        for folder in sorted(tools_dir.glob("blender-4.5*"), reverse=True):
            for exe_nm in ("blender.exe", "blender"):
                cand = folder / exe_nm
                if cand.is_file():
                    candidates.append(cand)
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()
    raise FileNotFoundError("Blender 4.5 binary not found; set BLENDER_BIN or pass --blender-bin")


def sniff_png_dimensions(blob: bytes) -> tuple[int, int]:
    if len(blob) < 24 or blob[:8] != PNG_SIG or blob[12:16] != b"IHDR":
        raise ValueError("Invalid PNG signature or IHDR header")
    w, h = struct.unpack_from(">II", blob, 16)
    if w <= 0 or h <= 0:
        raise ValueError(f"Invalid PNG dimensions: {w}x{h}")
    return w, h


def sniff_jpeg_dimensions(blob: bytes) -> tuple[int, int]:
    if len(blob) < 12 or blob[:2] != JPEG_SOI:
        raise ValueError("Invalid JPEG SOI header")
    pos = 2
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while pos + 4 <= len(blob):
        if blob[pos] != 0xFF:
            pos += 1
            continue
        while pos < len(blob) and blob[pos] == 0xFF:
            pos += 1
        if pos >= len(blob):
            break
        marker = blob[pos]
        pos += 1
        if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
            continue
        if pos + 2 > len(blob):
            break
        seg_len = struct.unpack_from(">H", blob, pos)[0]
        if seg_len < 2 or pos + seg_len > len(blob):
            break
        if marker in sof_markers and seg_len >= 7:
            h, w = struct.unpack_from(">HH", blob, pos + 3)
            if w <= 0 or h <= 0:
                raise ValueError(f"Invalid JPEG dimensions: {w}x{h}")
            return w, h
        pos += seg_len
    raise ValueError("JPEG SOF dimension marker not found")


def sniff_image_dimensions(blob: bytes) -> tuple[int, int] | None:
    if blob[:8] == PNG_SIG:
        return sniff_png_dimensions(blob)
    if blob[:2] == JPEG_SOI:
        return sniff_jpeg_dimensions(blob)
    return None


def _decode_rgb8_png(blob: bytes) -> tuple[int, int, int, bytearray]:
    w, h = sniff_png_dimensions(blob)
    bd, ct, cm, fm, im = struct.unpack_from(">BBBBB", blob, 24)
    if bd not in (8, 16) or ct not in (2, 6) or cm != 0 or fm != 0 or im != 0:
        raise ValueError(f"Expected 8/16-bit non-interlaced RGB/RGBA PNG, got bitDepth={bd}, colorType={ct}, interlace={im}")
    ch = 3 if ct == 2 else 4
    bps = 2 if bd == 16 else 1
    bpp = ch * bps
    pos = 8
    idat = bytearray()
    while pos + 8 <= len(blob):
        clen = struct.unpack_from(">I", blob, pos)[0]
        ctype = blob[pos + 4 : pos + 8]
        end_d = pos + 8 + clen
        if end_d + 4 > len(blob):
            raise ValueError("Truncated PNG chunk")
        if ctype == b"IDAT":
            idat.extend(blob[pos + 8 : end_d])
        elif ctype == b"IEND":
            break
        pos = end_d + 4
    raw = zlib.decompress(bytes(idat))
    rb = w * bpp
    if len(raw) != h * (1 + rb):
        raise ValueError("Decompressed PNG scanline byte length mismatch")
    px_raw = bytearray(h * rb)
    for y in range(h):
        fo = y * (1 + rb)
        flt = raw[fo]
        scan = raw[fo + 1 : fo + 1 + rb]
        do, po = y * rb, (y - 1) * rb
        if flt == 0:
            px_raw[do : do + rb] = scan
        elif flt in (1, 2, 3, 4):
            for i in range(rb):
                left = px_raw[do + i - bpp] if i >= bpp else 0
                up = px_raw[po + i] if y > 0 else 0
                ul = px_raw[po + i - bpp] if (y > 0 and i >= bpp) else 0
                if flt == 1:
                    pred = left
                elif flt == 2:
                    pred = up
                elif flt == 3:
                    pred = (left + up) >> 1
                else:
                    p = left + up - ul
                    pa, pb, pc = abs(p - left), abs(p - up), abs(p - ul)
                    pred = left if (pa <= pb and pa <= pc) else (up if pb <= pc else ul)
                px_raw[do + i] = (scan[i] + pred) & 0xFF
        else:
            raise ValueError(f"Unsupported PNG filter: {flt}")
    if bps == 2:
        px8 = bytearray(px_raw[0::2])
        return w, h, ch, px8
    return w, h, ch, px_raw


def _encode_rgb8_png(w: int, h: int, ch: int, px: bytes | bytearray) -> bytes:
    def _chunk(tag: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(tag + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", crc)

    ct = 2 if ch == 3 else 6
    ihdr = struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)
    rb = w * ch
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        rows.extend(px[y * rb : (y + 1) * rb])
    idat = zlib.compress(bytes(rows), level=6)
    return PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def prepare_nano_banana_2k_albedo(
    in_png: Path,
    out_png: Path,
    *,
    min_dim: int = 1024,
    heal_corner_px: int = 180,
    seam_band_px: int = 48,
) -> dict[str, object]:
    """Heals bottom-right watermark patch via homologous interior translation & closes toroidal edges."""
    w, h, ch, px = _decode_rgb8_png(in_png.read_bytes())
    if min(w, h) < min_dim:
        raise ValueError(f"Albedo master {w}x{h} is below 3A minimum {min_dim}px (refusing low-res upscale)")

    patch = min(heal_corner_px, w // 4, h // 4)
    if patch >= 8:
        src_ox, src_oy = w - 2 * patch - (patch // 2), h - 2 * patch - (patch // 2)
        dst_ox, dst_oy = w - patch, h - patch
        for py in range(patch):
            wy = 0.5 * (1.0 - math.cos(math.pi * min(1.0, py / max(1.0, patch * 0.35))))
            for px_i in range(patch):
                wx = 0.5 * (1.0 - math.cos(math.pi * min(1.0, px_i / max(1.0, patch * 0.35))))
                alpha = wx * wy
                si = ((src_oy + py) * w + (src_ox + px_i)) * ch
                di = ((dst_oy + py) * w + (dst_ox + px_i)) * ch
                for c in range(min(3, ch)):
                    px[di + c] = int(round((1.0 - alpha) * px[di + c] + alpha * px[si + c]))

    band = min(seam_band_px, w // 6, h // 6)
    if band >= 4:
        for y in range(h):
            for bx in range(band):
                t = 0.5 * (1.0 + math.cos(math.pi * (bx / float(band))))
                li = (y * w + bx) * ch
                ri = (y * w + (w - 1 - bx)) * ch
                for c in range(ch):
                    avg = 0.5 * (px[li + c] + px[ri + c])
                    px[li + c] = int(round((1.0 - t) * px[li + c] + t * avg))
                    px[ri + c] = int(round((1.0 - t) * px[ri + c] + t * avg))
        for by in range(band):
            t = 0.5 * (1.0 + math.cos(math.pi * (by / float(band))))
            for x in range(w):
                ti = (by * w + x) * ch
                bi = ((h - 1 - by) * w + x) * ch
                for c in range(ch):
                    avg = 0.5 * (px[ti + c] + px[bi + c])
                    px[ti + c] = int(round((1.0 - t) * px[ti + c] + t * avg))
                    px[bi + c] = int(round((1.0 - t) * px[bi + c] + t * avg))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    out_bytes = _encode_rgb8_png(w, h, ch, px)
    out_png.write_bytes(out_bytes)
    return {"width": w, "height": h, "channels": ch, "healedCornerPx": patch, "seamBandPx": band, "outBytes": len(out_bytes)}


def _download_md5_verified(url: str, expected_md5: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and hashlib.md5(dst.read_bytes()).hexdigest() == expected_md5:
        return
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as dr:
        payload = dr.read()
    if hashlib.md5(payload).hexdigest() != expected_md5:
        raise RuntimeError(f"MD5 mismatch downloading {dst.name}")
    dst.write_bytes(payload)


def fetch_polyhaven_asset(asset_id: str, out_dir: Path, *, kind: str = "hdri", resolution: str = "4k") -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://api.polyhaven.com/files/{asset_id}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        manifest = json.loads(resp.read().decode("utf-8"))

    downloaded: dict[str, str] = {}
    if kind == "hdri":
        entry = manifest["hdri"][resolution]["hdr"]
        dst = out_dir / f"{asset_id}_{resolution}.hdr"
        _download_md5_verified(entry["url"], entry["md5"], dst)
        downloaded["hdri"] = str(dst)
    elif kind == "pbr":
        for slot in ("Diffuse", "nor_gl", "arm", "Rough"):
            if slot in manifest and resolution in manifest[slot] and "png" in manifest[slot][resolution]:
                entry = manifest[slot][resolution]["png"]
                dst = out_dir / f"{asset_id}_{slot.lower()}_{resolution}.png"
                _download_md5_verified(entry["url"], entry["md5"], dst)
                downloaded[slot.lower()] = str(dst)
    elif kind == "model":
        entry = manifest["gltf"][resolution]["gltf"]
        model_dir = out_dir / asset_id
        gltf_dst = model_dir / f"{asset_id}_{resolution}.gltf"
        _download_md5_verified(entry["url"], entry["md5"], gltf_dst)
        downloaded["gltf"] = str(gltf_dst)
        for rel_path, inc in entry.get("include", {}).items():
            inc_dst = model_dir / rel_path
            _download_md5_verified(inc["url"], inc["md5"], inc_dst)
            downloaded[rel_path] = str(inc_dst)
    else:
        raise ValueError(f"Unsupported Poly Haven kind: {kind}")
    return {"assetId": asset_id, "kind": kind, "resolution": resolution, "license": "CC0-1.0", "files": downloaded}


def verify_exported_glb(
    glb_path: Path,
    *,
    min_triangles: int = 1000,
    min_tex_dim: int = 1024,
    expect_skin: bool = False,
    min_animations: int = 0,
    required_sockets: tuple[str, ...] = (),
    require_tangent: bool = True,
) -> dict[str, object]:
    raw = glb_path.read_bytes()
    if len(raw) < 28:
        raise ValueError(f"{glb_path.name}: truncated GLB")
    magic, ver, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or ver != 2 or total_len != len(raw):
        raise ValueError(f"{glb_path.name}: invalid GLB header")
    c0_len, c0_type = struct.unpack_from("<II", raw, 12)
    if c0_type != 0x4E4F534A:
        raise ValueError(f"{glb_path.name}: missing JSON chunk")
    gltf = json.loads(raw[20 : 20 + c0_len].decode("utf-8"))
    bin_off = 28 + c0_len
    bin_blob = raw[bin_off:] if bin_off <= len(raw) else b""

    accs = gltf.get("accessors", [])
    bvs = gltf.get("bufferViews", [])
    meshes = gltf.get("meshes", [])
    mats = gltf.get("materials", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])
    nodes = gltf.get("nodes", [])
    skins = gltf.get("skins", [])
    anims = gltf.get("animations", [])

    tris = 0
    has_uv = False
    has_tangent = False
    for m in meshes:
        for pr in m.get("primitives", []):
            at = pr.get("attributes", {})
            if "TEXCOORD_0" in at:
                has_uv = True
            if "TANGENT" in at:
                has_tangent = True
            if "indices" in pr:
                tris += accs[pr["indices"]]["count"] // 3
            elif "POSITION" in at:
                tris += accs[at["POSITION"]]["count"] // 3

    violations: list[str] = []
    if tris < min_triangles:
        violations.append(f"TRIANGLES_BELOW_BAR:{tris}<{min_triangles}")
    if not has_uv:
        violations.append("MISSING_TEXCOORD_0_UV")
    if require_tangent and not has_tangent:
        violations.append("MISSING_TANGENT_ATTRIBUTE")

    pbr_ok = False
    occ_shared_ok = False
    for mat in mats:
        pbr = mat.get("pbrMetallicRoughness", {})
        bc = pbr.get("baseColorTexture")
        mr = pbr.get("metallicRoughnessTexture")
        nm = mat.get("normalTexture")
        oc = mat.get("occlusionTexture")
        if isinstance(bc, dict) and isinstance(mr, dict) and isinstance(nm, dict):
            pbr_ok = True
            if isinstance(oc, dict) and textures[oc["index"]].get("source") == textures[mr["index"]].get("source"):
                occ_shared_ok = True
    if not pbr_ok:
        violations.append("MISSING_BAKED_PBR_TEXTURE_TRIO")
    if not occ_shared_ok:
        violations.append("MISSING_SHARED_ORM_OCCLUSION_CHANNEL")

    tex_dims: list[list[int]] = []
    for ii, im in enumerate(images):
        if "bufferView" in im:
            bv = bvs[im["bufferView"]]
            bo, bl = bv.get("byteOffset", 0), bv["byteLength"]
            sl = bin_blob[bo : bo + bl]
            dims = sniff_image_dimensions(sl)
            if dims is not None:
                w, h = dims
                tex_dims.append([w, h])
                if min(w, h) < min_tex_dim:
                    violations.append(f"TEXTURE_BELOW_RES_FLOOR:{ii}:{w}x{h}<{min_tex_dim}")

    node_names = {nd.get("name", "") for nd in nodes if isinstance(nd, dict)}
    for req_s in required_sockets:
        if req_s not in node_names:
            violations.append(f"MISSING_SOCKET:{req_s}")

    if expect_skin:
        if not skins or len(skins[0].get("joints", [])) < 10:
            violations.append("MISSING_OR_TRIVIAL_ARMATURE_SKIN")
    if len(anims) < min_animations:
        violations.append(f"INSUFFICIENT_ANIMATION_CLIPS:{len(anims)}<{min_animations}")

    return {
        "ok": not violations,
        "file": glb_path.name,
        "sizeMiB": round(len(raw) / float(1 << 20), 3),
        "triangles": tris,
        "hasUv": has_uv,
        "hasTangent": has_tangent,
        "materials": len(mats),
        "images": len(images),
        "textureDims": tex_dims,
        "skins": len(skins),
        "joints": len(skins[0].get("joints", [])) if skins else 0,
        "animationClips": [a.get("name", f"clip_{i}") for i, a in enumerate(anims)],
        "violations": violations,
    }


def _compute_png_photometry_and_thumb(blob: bytes, stride: int = 4) -> dict[str, object]:
    """Compute sRGB Rec.709 luminance percentiles (P5/P50/P95/span) and a 32x18 thumb."""
    w, h, ch, px = _decode_rgb8_png(blob)
    hist = [0] * 256
    total = 0
    step = max(1, stride)
    for y in range(0, h, step):
        row_off = y * w * ch
        for x in range(0, w, step):
            o = row_off + x * ch
            r, g, b = px[o], px[o + 1], px[o + 2]
            lum = int(0.2126 * r + 0.7152 * g + 0.0722 * b + 0.5)
            hist[255 if lum > 255 else lum] += 1
            total += 1

    def _pct(q: float) -> float:
        target = total * q
        acc = 0
        for i, c in enumerate(hist):
            acc += c
            if acc >= target:
                return float(i)
        return 255.0

    p5, p50, p95 = _pct(0.05), _pct(0.50), _pct(0.95)
    tw, th = 32, 18
    thumb: list[float] = []
    for ty in range(th):
        sy = min(h - 1, int((ty + 0.5) * h / th))
        row_off = sy * w * ch
        for tx in range(tw):
            sx = min(w - 1, int((tx + 0.5) * w / tw))
            o = row_off + sx * ch
            lum = (0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2]) / 255.0
            thumb.append(lum)
    return {
        "srgbP5": round(p5, 1),
        "srgbP50": round(p50, 1),
        "srgbP95": round(p95, 1),
        "span": round(p95 - p5, 1),
        "_thumb": thumb,
    }


def verify_screenshot_dir(
    screenshot_dir: Path,
    *,
    min_width: int = 1280,
    min_height: int = 720,
    aspect_tol: float = 0.02,
    check_photometry: bool = False,
    min_span: float = 95.0,
    max_p5: float = 32.0,
    max_p50: float | None = None,
    min_frame_rmse: float = 0.04,
) -> dict[str, object]:
    if not screenshot_dir.is_dir():
        raise FileNotFoundError(f"Screenshot directory not found: {screenshot_dir}")
    checked: list[dict[str, object]] = []
    violations: list[str] = []
    thumbs: list[tuple[str, list[float]]] = []
    for f_im in sorted(screenshot_dir.iterdir()):
        if not f_im.is_file() or f_im.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        blob = f_im.read_bytes()
        dims = sniff_image_dimensions(blob)
        if dims is None:
            violations.append(f"UNREADABLE_IMAGE:{f_im.name}")
            continue
        iw, ih = dims
        aspect = iw / float(ih)
        rec: dict[str, object] = {
            "file": f_im.name,
            "width": iw,
            "height": ih,
            "aspect": round(aspect, 4),
            "bytes": len(blob),
        }
        if iw < min_width or ih < min_height:
            violations.append(f"LOW_RES_IMAGE:{f_im.name}:{iw}x{ih}<{min_width}x{min_height}")
        if abs(aspect - (16.0 / 9.0)) > aspect_tol:
            violations.append(f"NON_16_9_ASPECT:{f_im.name}:{iw}x{ih}({aspect:.3f})")
        if check_photometry and blob.startswith(PNG_SIG):
            photo = _compute_png_photometry_and_thumb(blob)
            thumbs.append((f_im.name, photo.pop("_thumb")))  # type: ignore[arg-type]
            rec["photometry"] = photo
            if float(photo["span"]) < min_span:
                violations.append(f"LOW_CONTRAST_SPAN:{f_im.name}:span={photo['span']}<{min_span}")
            if float(photo["srgbP5"]) > max_p5:
                violations.append(f"WASHED_OUT_BLACKS:{f_im.name}:p5={photo['srgbP5']}>{max_p5}")
            if max_p50 is not None and float(photo["srgbP50"]) > max_p50:
                violations.append(f"TWILIGHT_DAYTIME_WASHOUT:{f_im.name}:p50={photo['srgbP50']}>{max_p50}")
        checked.append(rec)

    pairwise_rmse: list[dict[str, object]] = []
    if check_photometry and len(thumbs) >= 2:
        for i in range(len(thumbs)):
            for j in range(i + 1, len(thumbs)):
                n1, t1 = thumbs[i]
                n2, t2 = thumbs[j]
                mse = sum((a - b) ** 2 for a, b in zip(t1, t2)) / float(len(t1))
                rmse = math.sqrt(mse)
                pairwise_rmse.append({"pair": [n1, n2], "rmse": round(rmse, 4)})
                if rmse < min_frame_rmse:
                    violations.append(f"FROZEN_OR_DUPLICATE_CAMERA:{n1}~{n2}:rmse={rmse:.4f}<{min_frame_rmse}")

    if not checked:
        violations.append("EMPTY_SCREENSHOT_DIR")
    return {
        "ok": not violations,
        "dir": screenshot_dir.name,
        "count": len(checked),
        "images": checked,
        "pairwiseRmse": pairwise_rmse,
        "violations": violations,
    }


def run_blender_suite(
    work_dir: Path,
    screenshot_dir: Path,
    *,
    blender_bin: Path | None = None,
    albedo_master: Path | None = None,
    hdri_path: Path,
    ground_diff: Path,
    ground_nor: Path | None = None,
    ground_rough: Path | None = None,
    auto_fetch_cc0: bool = False,
    bake_res: int = 2048,
    bake_samples: int = 24,
    render_samples: int = 96,
) -> dict[str, object]:
    blender = discover_blender_binary(blender_bin)
    glb_dir = work_dir / "glbs"
    bake_dir = work_dir / "baked_2k"
    models_dir = work_dir / "polyhaven_models"
    glb_dir.mkdir(parents=True, exist_ok=True)
    bake_dir.mkdir(parents=True, exist_ok=True)
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    if auto_fetch_cc0:
        for pbr_id in ("concrete_layers_02", "metal_plate", "medieval_blocks_05"):
            fetch_polyhaven_asset(pbr_id, work_dir, kind="pbr", resolution="2k")
        for mdl_id in ("bolt_action_rifle_7_62", "gothic_statue", "old_tyre", "modular_fort_01"):
            fetch_polyhaven_asset(mdl_id, models_dir, kind="model", resolution="2k")

    healed_master: Path | None = None
    if albedo_master is not None and albedo_master.is_file():
        healed_master = work_dir / "nb_albedo_2k_seamless.png"
        prepare_nano_banana_2k_albedo(albedo_master, healed_master, min_dim=1024)

    def _exec_blender(script: Path, extra_args: list[str], timeout_s: int = 420) -> str:
        cmd = [str(blender), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", *extra_args]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        if proc.returncode != 0:
            raise RuntimeError(f"Blender failed ({script.name}, rc={proc.returncode}):\n{proc.stderr[-1400:]}\n{proc.stdout[-1400:]}")
        return proc.stdout

    carbine_glb = glb_dir / "tactical_carbine.glb"
    arch_glb = glb_dir / "arch_buttress.glb"
    wheel_glb = glb_dir / "gt_wheel_caliper.glb"
    guardian_glb = glb_dir / "sentinel_guardian_rigged.glb"
    showcase_png = screenshot_dir / "s1_m1_blender45_showcase_16x9.png"

    shared_cc0_args: list[str] = ["--cc0-pbr-dir", str(work_dir)]
    if models_dir.is_dir():
        shared_cc0_args.extend(["--cc0-models-dir", str(models_dir)])
    if healed_master is not None:
        shared_cc0_args.extend(["--albedo-master", str(healed_master)])

    for tpl, dst_g in (("tactical_carbine", carbine_glb), ("arch_buttress", arch_glb), ("gt_wheel_caliper", wheel_glb)):
        _exec_blender(
            HARD_SURFACE_SCRIPT,
            ["--template", tpl, "--out-glb", str(dst_g), "--bake-dir", str(bake_dir), "--bake-res", str(bake_res), "--samples", str(bake_samples), *shared_cc0_args],
        )

    _exec_blender(
        RIG_SHOWCASE_SCRIPT,
        ["rig-guardian", "--out-glb", str(guardian_glb), "--bake-dir", str(bake_dir), "--bake-res", str(bake_res), "--samples", str(bake_samples), *shared_cc0_args],
    )

    ren_args = [
        "render-showcase",
        "--carbine-glb", str(carbine_glb),
        "--guardian-glb", str(guardian_glb),
        "--wheel-glb", str(wheel_glb),
        "--arch-glb", str(arch_glb),
        "--hdri", str(hdri_path),
        "--ground-diffuse", str(ground_diff),
        "--out-png", str(showcase_png),
        "--samples", str(render_samples),
    ]
    if ground_nor is not None and ground_nor.is_file():
        ren_args.extend(["--ground-normal", str(ground_nor)])
    if ground_rough is not None and ground_rough.is_file():
        ren_args.extend(["--ground-rough", str(ground_rough)])
    if models_dir.is_dir():
        ren_args.extend(["--cc0-models-dir", str(models_dir)])
    _exec_blender(RIG_SHOWCASE_SCRIPT, ren_args, timeout_s=480)

    audits = {
        "tactical_carbine": verify_exported_glb(
            carbine_glb,
            min_triangles=3000,
            min_tex_dim=bake_res,
            required_sockets=("Muzzle_Socket", "Sight_Aim_Socket", "Grip_R_Socket", "Mag_Grab_Socket"),
        ),
        "arch_buttress": verify_exported_glb(arch_glb, min_triangles=3000, min_tex_dim=bake_res),
        "gt_wheel_caliper": verify_exported_glb(wheel_glb, min_triangles=3000, min_tex_dim=bake_res, required_sockets=("Wheel_Pivot",)),
        "sentinel_guardian_rigged": verify_exported_glb(
            guardian_glb,
            min_triangles=4000,
            min_tex_dim=bake_res,
            expect_skin=True,
            min_animations=3,
            required_sockets=("Hand_Weapon_Socket",),
        ),
    }
    if any(not v["ok"] for v in audits.values()):
        raise RuntimeError(f"Exported GLB contract check failed: {json.dumps(audits, indent=2)}")

    rw, rh = sniff_png_dimensions(showcase_png.read_bytes())
    if (rw, rh) != (1920, 1080):
        raise RuntimeError(f"Expected 1920x1080 16:9 showcase PNG, got {rw}x{rh}")

    # Enforce Rule #4: screenshot_dir must ONLY contain >=1280x720 16:9 images
    ss_audit = verify_screenshot_dir(screenshot_dir, min_width=1280, min_height=720, aspect_tol=0.02)
    if not ss_audit["ok"]:
        raise RuntimeError(f"Screenshot dir purity check failed: {json.dumps(ss_audit, indent=2)}")

    report = {
        "ok": True,
        "blenderVersionCheck": subprocess.check_output([str(blender), "--version"], text=True).splitlines()[0],
        "bakeResolution": bake_res,
        "showcaseRender": {"file": showcase_png.name, "size": [rw, rh], "bytes": showcase_png.stat().st_size},
        "screenshotDirAudit": ss_audit,
        "assets": audits,
    }
    (work_dir / "s1_m1_pipeline_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def run_selftest() -> dict[str, object]:
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        # 1. Test 2K Nano Banana Albedo watermark corner healing + toroidal seam closure
        w, h = 1024, 1024
        px = bytearray(w * h * 3)
        for y in range(h):
            for x in range(w):
                val = 80 if x < 512 else 150
                if x >= w - 120 and y >= h - 120:
                    val = 250  # simulated bright corner watermark
                o = (y * w + x) * 3
                px[o : o + 3] = bytes((val, val, val))
        raw_p = base / "nb_raw_1024.png"
        out_p = base / "nb_clean_1024.png"
        raw_p.write_bytes(_encode_rgb8_png(w, h, 3, px))
        prep = prepare_nano_banana_2k_albedo(raw_p, out_p, min_dim=1024, heal_corner_px=140, seam_band_px=32)
        _, _, _, cpx = _decode_rgb8_png(out_p.read_bytes())
        corner_v = cpx[((h - 10) * w + (w - 10)) * 3]
        left_edge = cpx[(512 * w + 0) * 3]
        right_edge = cpx[(512 * w + (w - 1)) * 3]
        if corner_v >= 200 or abs(int(left_edge) - int(right_edge)) > 4:
            raise AssertionError(f"Watermark heal or seam closure failed: corner={corner_v}, L={left_edge}, R={right_edge}")

        # 2. Test low-res 128px rejection & JPEG SOF dimension sniffing
        tiny_p = base / "tiny_128.png"
        tiny_p.write_bytes(_encode_rgb8_png(128, 128, 3, bytes([90] * (128 * 128 * 3))))
        try:
            prepare_nano_banana_2k_albedo(tiny_p, base / "out_tiny.png", min_dim=1024)
            raise AssertionError("128px blurry texture was not rejected")
        except ValueError:
            pass
        mock_jpg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xc0\x00\x11\x08\x08\x00\x08\x00\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01\xff\xd9"
        if sniff_jpeg_dimensions(mock_jpg) != (2048, 2048):
            raise AssertionError("JPEG SOF0 2048x2048 dimension sniff failed")

        # 3. Test GLB PBR + TANGENT + shared ORM Occlusion + Armature + 3-clip NLA verifier
        png_1k = out_p.read_bytes()
        idx_b = struct.pack("<3H2x", 0, 1, 2) * 400
        pos_b = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        uv_b = struct.pack("<6f", 0.0, 0.0, 1.0, 0.0, 0.0, 1.0)
        tan_b = struct.pack("<12f", 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0)
        bin_chunk = idx_b + pos_b + uv_b + tan_b + png_1k
        bin_chunk += b"\x00" * ((4 - len(bin_chunk) % 4) % 4)
        o_tan = len(idx_b) + len(pos_b) + len(uv_b)
        o_png = o_tan + len(tan_b)

        def _build_mock_glb(include_tangent: bool) -> bytes:
            attrs: dict[str, int] = {"POSITION": 1, "TEXCOORD_0": 2}
            if include_tangent:
                attrs["TANGENT"] = 3
            gltf_obj = {
                "asset": {"version": "2.0"},
                "buffers": [{"byteLength": len(bin_chunk)}],
                "bufferViews": [
                    {"buffer": 0, "byteOffset": 0, "byteLength": len(idx_b)},
                    {"buffer": 0, "byteOffset": len(idx_b), "byteLength": len(pos_b)},
                    {"buffer": 0, "byteOffset": len(idx_b) + len(pos_b), "byteLength": len(uv_b)},
                    {"buffer": 0, "byteOffset": o_tan, "byteLength": len(tan_b)},
                    {"buffer": 0, "byteOffset": o_png, "byteLength": len(png_1k)},
                ],
                "accessors": [
                    {"bufferView": 0, "componentType": 5123, "count": 1200, "type": "SCALAR"},
                    {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
                    {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC2"},
                    {"bufferView": 3, "componentType": 5126, "count": 3, "type": "VEC4"},
                ],
                "images": [{"mimeType": "image/png", "bufferView": 4}],
                "textures": [{"source": 0}],
                "materials": [{
                    "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 0}},
                    "normalTexture": {"index": 0},
                    "occlusionTexture": {"index": 0},
                }],
                "meshes": [{"primitives": [{"attributes": attrs, "indices": 0, "material": 0}]}],
                "nodes": [{"name": f"Bone_{i}"} for i in range(12)] + [{"name": "Hand_Weapon_Socket"}, {"name": "Mesh", "mesh": 0, "skin": 0}],
                "skins": [{"joints": list(range(12))}],
                "animations": [{"name": "Idle"}, {"name": "Walk"}, {"name": "Strike"}],
            }
            jb = json.dumps(gltf_obj, separators=(",", ":")).encode("utf-8")
            jb += b" " * ((4 - len(jb) % 4) % 4)
            return (
                struct.pack("<4sII", b"glTF", 2, 28 + len(jb) + len(bin_chunk))
                + struct.pack("<II", len(jb), 0x4E4F534A)
                + jb
                + struct.pack("<II", len(bin_chunk), 0x004E4942)
                + bin_chunk
            )

        glb_p = base / "mock_rigged.glb"
        glb_p.write_bytes(_build_mock_glb(include_tangent=True))
        vres = verify_exported_glb(glb_p, min_triangles=400, min_tex_dim=1024, expect_skin=True, min_animations=3, required_sockets=("Hand_Weapon_Socket",))
        if not vres["ok"] or not vres["hasTangent"]:
            raise AssertionError(f"Valid rigged GLB failed verifier: {vres}")

        glb_notan = base / "mock_notan.glb"
        glb_notan.write_bytes(_build_mock_glb(include_tangent=False))
        vbad = verify_exported_glb(glb_notan, min_triangles=400, min_tex_dim=1024, expect_skin=True, min_animations=3, required_sockets=("Hand_Weapon_Socket",))
        if vbad["ok"] or "MISSING_TANGENT_ATTRIBUTE" not in vbad["violations"]:
            raise AssertionError(f"GLB missing TANGENT was not rejected: {vbad}")

        # 4. Test 16:9 >=1280x720 screenshot dir purity + photometry + frame-RMSE gate
        ss_dir = base / "shots"
        ss_dir.mkdir()
        # High-contrast golden-hour gradient frame A (dark shadows P5<=20, bright highlights P95>=180)
        grad_a = bytearray(1280 * 720 * 3)
        grad_b = bytearray(1280 * 720 * 3)
        for y in range(720):
            va = 12 if y < 220 else (62 if y < 560 else 205)
            vb = 205 if y < 160 else (58 if y < 500 else 14)
            row_a = bytes((va, va, va)) * 1280
            row_b = bytes((vb, vb, vb)) * 1280
            grad_a[y * 1280 * 3 : (y + 1) * 1280 * 3] = row_a
            grad_b[y * 1280 * 3 : (y + 1) * 1280 * 3] = row_b
        (ss_dir / "view_01.png").write_bytes(_encode_rgb8_png(1280, 720, 3, grad_a))
        (ss_dir / "view_02.png").write_bytes(_encode_rgb8_png(1280, 720, 3, grad_b))
        ss_ok = verify_screenshot_dir(ss_dir, check_photometry=True, min_span=95.0, max_p5=28.0, max_p50=78.0)
        if not ss_ok["ok"] or ss_ok["count"] != 2:
            raise AssertionError(f"Valid multi-view 16:9 screenshot dir failed gate: {ss_ok}")

        # Negative test: frozen/duplicate camera-lock shot must be rejected by frame-RMSE
        dup_dir = base / "shots_dup"
        dup_dir.mkdir()
        (dup_dir / "cam_a.png").write_bytes(_encode_rgb8_png(1280, 720, 3, grad_a))
        (dup_dir / "cam_b.png").write_bytes(_encode_rgb8_png(1280, 720, 3, grad_a))
        ss_dup = verify_screenshot_dir(dup_dir, check_photometry=True)
        if ss_dup["ok"] or not any("FROZEN_OR_DUPLICATE_CAMERA" in v for v in ss_dup["violations"]):
            raise AssertionError(f"Frozen duplicate camera shots were not rejected: {ss_dup}")

        # Negative test: twilight daytime washout (flat bright P50=130, span=0) must be rejected
        flat_dir = base / "shots_flat"
        flat_dir.mkdir()
        (flat_dir / "washed.png").write_bytes(_encode_rgb8_png(1280, 720, 3, bytes([130] * (1280 * 720 * 3))))
        ss_flat = verify_screenshot_dir(flat_dir, check_photometry=True, max_p50=78.0)
        if ss_flat["ok"] or not any("TWILIGHT_DAYTIME_WASHOUT" in v for v in ss_flat["violations"]):
            raise AssertionError(f"Daytime-washed twilight frame was not rejected: {ss_flat}")

        # Negative test: 128x128 icon pollution must be rejected
        (ss_dir / "bad_icon_128.png").write_bytes(_encode_rgb8_png(128, 128, 3, bytes([64] * (128 * 128 * 3))))
        ss_bad = verify_screenshot_dir(ss_dir)
        if ss_bad["ok"] or not any("LOW_RES_IMAGE" in v for v in ss_bad["violations"]):
            raise AssertionError(f"Polluted screenshot dir with 128x128 icon was not rejected: {ss_bad}")
        return {"selftest": "S1_BLENDER45_ORCHESTRATOR_OK", "prep": prep, "verifiedJoints": vres["joints"], "screenshotGate": True}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")

    p_ph = sub.add_parser("fetch-polyhaven")
    p_ph.add_argument("asset_id")
    p_ph.add_argument("--out-dir", type=Path, required=True)
    p_ph.add_argument("--kind", choices=("hdri", "pbr", "model"), default="hdri")
    p_ph.add_argument("--resolution", default="4k")

    p_nb = sub.add_parser("prep-nb-albedo")
    p_nb.add_argument("in_png", type=Path)
    p_nb.add_argument("out_png", type=Path)
    p_nb.add_argument("--min-dim", type=int, default=1024)

    p_rs = sub.add_parser("run-suite")
    p_rs.add_argument("--work-dir", type=Path, required=True)
    p_rs.add_argument("--screenshot-dir", type=Path, required=True)
    p_rs.add_argument("--blender-bin", type=Path, default=None)
    p_rs.add_argument("--albedo-master", type=Path, default=None)
    p_rs.add_argument("--hdri", type=Path, required=True)
    p_rs.add_argument("--ground-diffuse", type=Path, required=True)
    p_rs.add_argument("--ground-normal", type=Path, default=None)
    p_rs.add_argument("--ground-rough", type=Path, default=None)
    p_rs.add_argument("--auto-fetch-cc0", action="store_true")
    p_rs.add_argument("--bake-res", type=int, default=2048)
    p_rs.add_argument("--bake-samples", type=int, default=24)
    p_rs.add_argument("--render-samples", type=int, default=96)

    p_vg = sub.add_parser("verify-glb")
    p_vg.add_argument("glb", type=Path)
    p_vg.add_argument("--min-triangles", type=int, default=1000)
    p_vg.add_argument("--min-tex-dim", type=int, default=1024)
    p_vg.add_argument("--expect-skin", action="store_true")
    p_vg.add_argument("--min-animations", type=int, default=0)
    p_vg.add_argument("--require-socket", action="append", default=[])
    p_vg.add_argument("--allow-missing-tangent", action="store_true")

    p_vs = sub.add_parser("verify-screenshots")
    p_vs.add_argument("screenshot_dir", type=Path)
    p_vs.add_argument("--min-width", type=int, default=1280)
    p_vs.add_argument("--min-height", type=int, default=720)
    p_vs.add_argument("--aspect-tol", type=float, default=0.02)
    p_vs.add_argument("--check-photometry", action="store_true")
    p_vs.add_argument("--min-span", type=float, default=95.0)
    p_vs.add_argument("--max-p5", type=float, default=32.0)
    p_vs.add_argument("--max-p50", type=float, default=None)
    p_vs.add_argument("--min-frame-rmse", type=float, default=0.04)

    args = ap.parse_args(argv)
    if args.selftest:
        print(json.dumps(run_selftest(), ensure_ascii=False))
        return 0
    if args.cmd == "fetch-polyhaven":
        print(json.dumps(fetch_polyhaven_asset(args.asset_id, args.out_dir, kind=args.kind, resolution=args.resolution), indent=2))
        return 0
    if args.cmd == "prep-nb-albedo":
        print(json.dumps(prepare_nano_banana_2k_albedo(args.in_png, args.out_png, min_dim=args.min_dim), indent=2))
        return 0
    if args.cmd == "run-suite":
        rep = run_blender_suite(
            args.work_dir,
            args.screenshot_dir,
            blender_bin=args.blender_bin,
            albedo_master=args.albedo_master,
            hdri_path=args.hdri,
            ground_diff=args.ground_diffuse,
            ground_nor=args.ground_normal,
            ground_rough=args.ground_rough,
            auto_fetch_cc0=args.auto_fetch_cc0,
            bake_res=args.bake_res,
            bake_samples=args.bake_samples,
            render_samples=args.render_samples,
        )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "verify-glb":
        res = verify_exported_glb(
            args.glb,
            min_triangles=args.min_triangles,
            min_tex_dim=args.min_tex_dim,
            expect_skin=args.expect_skin,
            min_animations=args.min_animations,
            required_sockets=tuple(args.require_socket),
            require_tangent=not args.allow_missing_tangent,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1
    if args.cmd == "verify-screenshots":
        res = verify_screenshot_dir(
            args.screenshot_dir,
            min_width=args.min_width,
            min_height=args.min_height,
            aspect_tol=args.aspect_tol,
            check_photometry=args.check_photometry,
            min_span=args.min_span,
            max_p5=args.max_p5,
            max_p50=args.max_p50,
            min_frame_rmse=args.min_frame_rmse,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["ok"] else 1
    ap.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
