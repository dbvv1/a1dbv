#!/usr/bin/env python3
"""Engine-agnostic Blender 4.5 headless LOD1 builder for modular glTF fort/wall kits.

Preserves UV0, multi-material assignments, and glTF TANGENT safety (explicit triangulation)
so downstream WebGPU/TSL, WebGL2, Unity 6, or UE 5.8 scenes can instance distant skyline
structures without hitting full-poly frame-time cliffs (e.g. >13 full-poly modular_fort_01).

Usage:
  python3 blender45_modular_fort_lod_builder.py --selftest
  blender --background --factory-startup --python blender45_modular_fort_lod_builder.py -- \
    build --input <path/to/modular_fort_01_1k.gltf> --out-dir <out_dir> [--ratio 0.35]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def _compute_target_ratio(tri_count: int, default_ratio: float, min_tris: int = 180) -> float:
    if tri_count <= min_tris:
        return 1.0
    floor_ratio = min_tris / float(tri_count)
    return max(floor_ratio, min(1.0, float(default_ratio)))


def _filter_mesh_names(names: Iterable[str], tags: tuple[str, ...]) -> list[str]:
    if not tags:
        return list(names)
    out: list[str] = []
    for n in names:
        low = n.lower()
        if any(t in low for t in tags):
            out.append(n)
    return out


def build_gltf_export_kwargs(
    filepath: str,
    draco_enabled: bool = True,
    draco_level: int = 6,
    draco_pos: int = 14,
    draco_norm: int = 10,
    draco_uv: int = 12,
) -> dict[str, object]:
    level = int(draco_level)
    if level < 0 or level > 10:
        raise ValueError(f"draco_level must be in [0, 10], got {level}")
    kwargs: dict[str, object] = {
        "filepath": filepath,
        "export_format": "GLB",
        "use_selection": True,
        "export_apply": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_tangents": True,
        "export_materials": "EXPORT",
        "export_image_format": "AUTO",
    }
    if draco_enabled:
        kwargs.update(
            {
                "export_draco_mesh_compression_enable": True,
                "export_draco_mesh_compression_level": level,
                "export_draco_position_quantization": int(draco_pos),
                "export_draco_normal_quantization": int(draco_norm),
                "export_draco_texcoord_quantization": int(draco_uv),
            }
        )
    return kwargs


def run_selftest() -> int:
    _require(_compute_target_ratio(4772, 0.35) == 0.35, "Expected 0.35 ratio for 4772-tri tower")
    _require(_compute_target_ratio(150, 0.35) == 1.0, "Small meshes below min_tris must stay untouched")
    r_small = _compute_target_ratio(300, 0.35, min_tris=180)
    _require(abs(r_small - 0.6) < 1e-6, f"Expected min_tris floor ratio 0.6, got {r_small}")
    matched = _filter_mesh_names(
        ["modular_fort_01_tower_round", "modular_fort_01_wall_thick_end_01", "cube_helper"],
        ("tower_round", "thick_end_01"),
    )
    _require(matched == ["modular_fort_01_tower_round", "modular_fort_01_wall_thick_end_01"], f"Bad filter: {matched}")
    draco_on = build_gltf_export_kwargs("out.glb")
    _require(draco_on.get("export_draco_mesh_compression_enable") is True, "Draco must be enabled by default")
    _require(draco_on.get("export_draco_mesh_compression_level") == 6, "Default Draco level must be 6")
    draco_off = build_gltf_export_kwargs("out.glb", draco_enabled=False)
    _require("export_draco_mesh_compression_enable" not in draco_off, "--no-draco must omit Draco export flags")
    bad_draco_raised = False
    try:
        build_gltf_export_kwargs("out.glb", draco_level=-1)
    except ValueError:
        bad_draco_raised = True
    _require(bad_draco_raised, "Negative draco_level must raise ValueError")
    print(json.dumps({"ok": True, "selftest": "PASS", "cases": 8}))
    return 0


def run_build(
    input_path: Path,
    out_dir: Path,
    ratio: float,
    min_tris: int,
    tags: tuple[str, ...],
    draco_enabled: bool = True,
    draco_level: int = 6,
) -> int:
    import bpy  # type: ignore
    import bmesh  # type: ignore

    _require(input_path.exists(), f"Input glTF/GLB not found: {input_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(input_path))

    candidates = [o for o in bpy.data.objects if o.type == "MESH"]
    keep_names = set(_filter_mesh_names([o.name for o in candidates], tags))

    manifest_modules: list[dict[str, object]] = []
    exported_objs = []
    total_before = 0
    total_after = 0

    for obj in candidates:
        if obj.name not in keep_names:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        tris_before = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        eff_ratio = _compute_target_ratio(tris_before, ratio, min_tris=min_tris)

        if eff_ratio < 0.999:
            mod = obj.modifiers.new(name="LOD1_Decimate", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = eff_ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Explicitly triangulate so Blender glTF exporter always writes TANGENT vectors.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()

        tris_after = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        xs = [v.co.x for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        zs = [v.co.z for v in obj.data.vertices]
        total_before += tris_before
        total_after += tris_after
        manifest_modules.append(
            {
                "name": obj.name,
                "trisBefore": tris_before,
                "trisAfter": tris_after,
                "reductionPct": round((1.0 - (tris_after / max(1, tris_before))) * 100.0, 2),
                "hasUv0": len(obj.data.uv_layers) > 0,
                "materials": [m.name for m in obj.data.materials if m],
                "sizeMetersZUp": [
                    round(max(xs) - min(xs), 3),
                    round(max(ys) - min(ys), 3),
                    round(max(zs) - min(zs), 3),
                ],
            }
        )
        exported_objs.append(obj)

    _require(len(exported_objs) > 0, "No mesh modules matched filter tags")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in exported_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = exported_objs[0]

    out_glb = out_dir / f"{input_path.stem}_lod1.glb"
    export_kwargs = build_gltf_export_kwargs(
        filepath=str(out_glb),
        draco_enabled=draco_enabled,
        draco_level=draco_level,
    )
    bpy.ops.export_scene.gltf(**export_kwargs)

    manifest = {
        "ok": True,
        "input": input_path.name,
        "outputGlb": out_glb.name,
        "outputBytes": out_glb.stat().st_size,
        "dracoEnabled": bool(draco_enabled),
        "dracoLevel": int(draco_level) if draco_enabled else None,
        "targetRatio": ratio,
        "minTris": min_tris,
        "moduleCount": len(manifest_modules),
        "totalTrisBefore": total_before,
        "totalTrisAfter": total_after,
        "totalReductionPct": round((1.0 - (total_after / max(1, total_before))) * 100.0, 2),
        "modules": manifest_modules,
    }
    manifest_path = out_dir / f"{input_path.stem}_lod1_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("LOD1_MANIFEST_JSON=" + json.dumps(manifest, ensure_ascii=False))
    return 0


def _parse_argv() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return sys.argv[1:]


def main() -> int:
    parser = argparse.ArgumentParser(description="Engine-agnostic modular fort LOD1 GLB builder")
    parser.add_argument("--selftest", action="store_true", help="Run pure-Python unit checks")
    sub = parser.add_subparsers(dest="cmd")
    p_build = sub.add_parser("build", help="Decimate and export LOD1 GLB + manifest")
    p_build.add_argument("--input", required=True, type=Path)
    p_build.add_argument("--out-dir", required=True, type=Path)
    p_build.add_argument("--ratio", type=float, default=0.35)
    p_build.add_argument("--min-tris", type=int, default=180)
    p_build.add_argument(
        "--tags",
        default="tower_round,thin_gate_01,thick_end_01,thick_end_02,thick_corner_01,thick_corner_02,thick_straight_01,thick_straight_02,thin_straight_02",
        help="Comma-separated substring filters; empty exports all meshes",
    )
    p_build.add_argument("--no-draco", action="store_true", help="Disable default Draco mesh compression on exported GLB")
    p_build.add_argument("--draco-level", type=int, default=6, help="Draco compression level [0..10], default 6")

    args = parser.parse_args(_parse_argv())
    if args.selftest:
        return run_selftest()
    if args.cmd == "build":
        tags = tuple(t.strip().lower() for t in args.tags.split(",") if t.strip())
        return run_build(
            args.input,
            args.out_dir,
            args.ratio,
            args.min_tris,
            tags,
            draco_enabled=not args.no_draco,
            draco_level=args.draco_level,
        )
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
