#!/usr/bin/env python3
"""Engine-agnostic Blender 4.5 connected leaf-island LOD builder for scanned foliage glTF/GLB.

Never runs DECIMATE(COLLAPSE) on leaf cards (which turns lush crowns into bare twigs).
Instead:
  - Uses Blender `.001`-safe regex to separate bark vs leaf-card meshes/materials.
  - Runs gentle DECIMATE(COLLAPSE) only on opaque bark/trunk geometry.
  - Extracts connected leaf-card islands in bmesh, deterministically keeps every N-th island,
    and scales each surviving island around its own centroid to preserve canopy volume.
  - Explicitly triangulates all exported meshes so glTF always emits TANGENT vectors.

Usage:
  python3 blender45_foliage_island_lod_builder.py --selftest
  blender --background --factory-startup --python blender45_foliage_island_lod_builder.py -- \
    build --input <path/to/tree.gltf> --out-dir <out_dir> [--keep-every 3] [--island-scale 1.75] [--bark-ratio 0.45]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path

BARK_MAT_RE = re.compile(r"trunk|branch|bark|root|island_tree_02(?!_leaves)|tree_small_02(?!_leaves)", re.IGNORECASE)
BRANCH_MAT_RE = re.compile(r"branch|branches|twig|twigs|bough", re.IGNORECASE)
LEAF_MAT_RE = re.compile(r"leaf|leaves|foliage|twig|frond|needle|canopy|grass|shrub|fern|reed", re.IGNORECASE)


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def classify_part(obj_name: str, mat_names: list[str]) -> str:
    joined_mats = " ".join(m.lower() for m in mat_names if m)
    low_obj = obj_name.lower()
    if LEAF_MAT_RE.search(joined_mats) or LEAF_MAT_RE.search(low_obj):
        return "leaves"
    if BARK_MAT_RE.search(joined_mats) or BARK_MAT_RE.search(low_obj):
        return "bark"
    return "other"


def select_kept_island_indices(total_islands: int, keep_every: int) -> set[int]:
    step = max(1, int(keep_every))
    return {i for i in range(total_islands) if (i % step) == 0}


def is_branch_only_material(mat_name: str) -> bool:
    name = (mat_name or "").strip()
    if not name or LEAF_MAT_RE.search(name):
        return False
    return bool(BRANCH_MAT_RE.search(name))


def is_branch_only_part(obj_name: str, mat_names: list[str]) -> bool:
    """True for standalone split branch/twig meshes without any leaf material slot."""
    joined_mats = " ".join(m.lower() for m in mat_names if m)
    low_obj = (obj_name or "").lower()
    if LEAF_MAT_RE.search(joined_mats) or LEAF_MAT_RE.search(low_obj):
        return False
    return bool(BRANCH_MAT_RE.search(low_obj) or any(is_branch_only_material(m) for m in mat_names))


def clamp_decimate_ratio(ratio: float, label: str) -> float:
    val = float(ratio)
    if val <= 0.0 or val > 1.0:
        raise ValueError(f"{label} must be in (0.0, 1.0], got {val}")
    return max(0.15, min(1.0, val))


def compute_vertex_group_decimate_ratio(total_tris: int, group_tris: int, desired_group_ratio: float) -> float:
    """Blender DECIMATE(COLLAPSE) applies mod.ratio against total mesh tris even when vertex_group is set."""
    total = max(1, int(total_tris))
    grp = max(0, min(total, int(group_tris)))
    r = clamp_decimate_ratio(desired_group_ratio, "branch_ratio")
    target_total = (total - grp) + (grp * r)
    return max(0.05, min(1.0, target_total / float(total)))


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
    _require(classify_part("tree", ["island_tree_02"]) == "bark", "Base bark name must classify as bark")
    _require(classify_part("tree", ["island_tree_02.001"]) == "bark", "Blender .001 bark suffix must classify as bark")
    _require(classify_part("tree", ["island_tree_02_leaves"]) == "leaves", "Leaf slot must classify as leaves")
    _require(classify_part("tree", ["island_tree_02_leaves.002"]) == "leaves", "Blender .002 leaf suffix must classify as leaves")
    _require(classify_part("canopy", ["tree_small_02.001"]) == "leaves", "Object name canopy should classify as leaves")
    kept = select_kept_island_indices(10, 3)
    _require(kept == {0, 3, 6, 9}, f"Unexpected kept indices: {kept}")
    _require(is_branch_only_material("island_tree_02_branches") is True, "Branch slot must match branch-only filter")
    _require(is_branch_only_material("island_tree_02_leaves") is False, "Leaf slot must never match branch-only filter")
    _require(is_branch_only_material("island_tree_02_bark") is False, "Trunk bark slot must stay excluded from branch decimation")
    bad_raised = False
    try:
        clamp_decimate_ratio(0.0, "branch_ratio")
    except ValueError:
        bad_raised = True
    _require(bad_raised, "Zero branch_ratio must raise ValueError")
    vg_r = compute_vertex_group_decimate_ratio(600000, 330000, 0.40)
    _require(abs(vg_r - 0.67) < 0.005, f"Expected vertex-group compensated ratio ~0.67, got {vg_r}")
    _require(compute_vertex_group_decimate_ratio(1000, 0, 0.40) == 1.0, "Zero group tris must yield ratio 1.0")
    _require(is_branch_only_part("island_tree_02_branches", ["island_tree_02_branches"]) is True, "Standalone branch mesh must match branch-only filter")
    _require(is_branch_only_part("island_tree_02_trunk", ["island_tree_02_bark"]) is False, "Standalone trunk mesh must stay excluded from branch decimation")
    _require(is_branch_only_part("island_tree_02_branches", ["island_tree_02_leaves"]) is False, "Mesh with leaf material must never match branch-only filter")
    _require(classify_part("Plane.073", ["grass_medium_01"]) == "leaves", "Ground grass material must classify as leaves")
    _require(classify_part("Plane.051", ["shrub_02"]) == "leaves", "Shrub material must classify as leaves")
    _require(classify_part("Plane.045", ["fern_02"]) == "leaves", "Fern material must classify as leaves")
    _require(classify_part("Plane.077", ["shoreline_reed"]) == "leaves", "Reed material must classify as leaves")
    draco_on = build_gltf_export_kwargs("out.glb")
    _require(draco_on.get("export_draco_mesh_compression_enable") is True, "Draco must be enabled by default")
    _require(draco_on.get("export_draco_mesh_compression_level") == 6, "Default Draco level must be 6")
    _require(draco_on.get("export_draco_position_quantization") == 14, "Default Draco pos quantization must be 14")
    _require(draco_on.get("export_draco_normal_quantization") == 10, "Default Draco norm quantization must be 10")
    _require(draco_on.get("export_draco_texcoord_quantization") == 12, "Default Draco uv quantization must be 12")
    draco_off = build_gltf_export_kwargs("out.glb", draco_enabled=False)
    _require("export_draco_mesh_compression_enable" not in draco_off, "--no-draco must omit Draco export flags")
    bad_draco_raised = False
    try:
        build_gltf_export_kwargs("out.glb", draco_level=11)
    except ValueError:
        bad_draco_raised = True
    _require(bad_draco_raised, "Out-of-range draco_level must raise ValueError")
    print(json.dumps({"ok": True, "selftest": "PASS", "cases": 26}))
    return 0


def _decimate_leaf_islands(obj, keep_every: int, island_scale: float, mat_names: list[str]) -> tuple[int, int]:
    import bmesh  # type: ignore
    from mathutils import Vector  # type: ignore

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Multi-material safety: restrict island decimation strictly to leaf material slots so
    # trunks and branches inside the same merged mesh are NEVER deleted!
    leaf_mat_indices = {i for i, m in enumerate(mat_names) if LEAF_MAT_RE.search(m)}
    if leaf_mat_indices:
        candidate_verts = {v.index for f in bm.faces if f.material_index in leaf_mat_indices for v in f.verts}
        non_leaf_verts = {v.index for f in bm.faces if f.material_index not in leaf_mat_indices for v in f.verts}
        leaf_only_verts = candidate_verts - non_leaf_verts
    else:
        leaf_only_verts = {v.index for v in bm.verts}

    visited_v: set[int] = set()
    islands: list[list[object]] = []
    for v in bm.verts:
        if v.index in visited_v or v.index not in leaf_only_verts:
            continue
        comp = []
        q = deque([v])
        visited_v.add(v.index)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited_v and nb.index in leaf_only_verts:
                    visited_v.add(nb.index)
                    q.append(nb)
        islands.append(comp)

    total_islands = len(islands)
    if total_islands <= 1:
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
        return total_islands, total_islands

    kept = select_kept_island_indices(total_islands, keep_every)
    verts_to_delete = []
    for idx, comp in enumerate(islands):
        if idx in kept:
            if abs(island_scale - 1.0) > 1e-4:
                centroid = Vector((0.0, 0.0, 0.0))
                for v in comp:
                    centroid += v.co
                centroid /= float(len(comp))
                for v in comp:
                    v.co = centroid + (v.co - centroid) * island_scale
        else:
            verts_to_delete.extend(comp)

    if verts_to_delete:
        bmesh.ops.delete(bm, geom=verts_to_delete, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return total_islands, len(kept)


def _decimate_branch_slots(obj, branch_ratio: float, mat_names: list[str]) -> tuple[int, int]:
    import bpy  # type: ignore

    ratio = clamp_decimate_ratio(branch_ratio, "branch_ratio")
    if ratio >= 0.999:
        return 0, 0
    branch_mat_indices = {i for i, m in enumerate(mat_names) if is_branch_only_material(m)}
    if not branch_mat_indices:
        return 0, 0

    total_tris_before = 0
    branch_tris_before = 0
    branch_verts: set[int] = set()
    non_branch_verts: set[int] = set()
    for poly in obj.data.polygons:
        tri_count = max(0, len(poly.vertices) - 2)
        total_tris_before += tri_count
        if poly.material_index in branch_mat_indices:
            branch_tris_before += tri_count
            branch_verts.update(poly.vertices)
        else:
            non_branch_verts.update(poly.vertices)

    branch_only_verts = sorted(branch_verts - non_branch_verts)
    if branch_tris_before <= 400 or len(branch_only_verts) < 16:
        return branch_tris_before, branch_tris_before

    vg_global_ratio = compute_vertex_group_decimate_ratio(total_tris_before, branch_tris_before, ratio)
    vg_name = "__lod_branch_only"
    old_vg = obj.vertex_groups.get(vg_name)
    if old_vg is not None:
        obj.vertex_groups.remove(old_vg)
    vg = obj.vertex_groups.new(name=vg_name)
    vg.add(branch_only_verts, 1.0, "REPLACE")
    mod = obj.modifiers.new(name="Branch_LOD1", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = vg_global_ratio
    mod.vertex_group = vg_name
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    rem_vg = obj.vertex_groups.get(vg_name)
    if rem_vg is not None:
        obj.vertex_groups.remove(rem_vg)

    branch_tris_after = sum(
        max(0, len(p.vertices) - 2)
        for p in obj.data.polygons
        if p.material_index in branch_mat_indices
    )
    obj.data.update()
    return branch_tris_before, branch_tris_after


def run_build(
    input_path: Path,
    out_dir: Path,
    keep_every: int,
    island_scale: float,
    bark_ratio: float,
    branch_ratio: float = 1.0,
    draco_enabled: bool = True,
    draco_level: int = 6,
) -> int:
    import bpy  # type: ignore
    import bmesh  # type: ignore

    _require(input_path.exists(), f"Input glTF/GLB not found: {input_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(input_path))

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    _require(len(meshes) > 0, f"No mesh objects found in {input_path}")

    parts_report: list[dict[str, object]] = []
    total_before = 0
    total_after = 0

    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        mat_names = [m.name for m in obj.data.materials if m]
        kind = classify_part(obj.name, mat_names)
        tris_before = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        islands_before = 0
        islands_after = 0

        branch_tris_before = 0
        branch_tris_after = 0

        if kind == "leaves":
            islands_before, islands_after = _decimate_leaf_islands(obj, keep_every=keep_every, island_scale=island_scale, mat_names=mat_names)
            if branch_ratio < 0.999:
                branch_tris_before, branch_tris_after = _decimate_branch_slots(obj, branch_ratio=branch_ratio, mat_names=mat_names)
        elif kind == "bark" and tris_before > 400 and (
            (branch_ratio < 0.999 and is_branch_only_part(obj.name, mat_names)) or bark_ratio < 0.999
        ):
            use_branch = branch_ratio < 0.999 and is_branch_only_part(obj.name, mat_names)
            chosen_ratio = clamp_decimate_ratio(branch_ratio if use_branch else bark_ratio, "branch_ratio" if use_branch else "bark_ratio")
            mod = obj.modifiers.new(name="Branch_LOD1" if use_branch else "Bark_LOD1", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = chosen_ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bm.to_mesh(obj.data)
            bm.free()
            if use_branch:
                branch_tris_before = tris_before
                branch_tris_after = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        else:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bm.to_mesh(obj.data)
            bm.free()

        tris_after = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
        total_before += tris_before
        total_after += tris_after
        parts_report.append(
            {
                "name": obj.name,
                "kind": kind,
                "materials": mat_names,
                "trisBefore": tris_before,
                "trisAfter": tris_after,
                "reductionPct": round((1.0 - (tris_after / max(1, tris_before))) * 100.0, 2),
                "islandsBefore": islands_before,
                "islandsAfter": islands_after,
                "branchTrisBefore": branch_tris_before,
                "branchTrisAfter": branch_tris_after,
                "hasUv0": len(obj.data.uv_layers) > 0,
            }
        )

    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]

    out_glb = out_dir / f"{input_path.stem}_island_lod1.glb"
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
        "keepEvery": keep_every,
        "islandScale": island_scale,
        "barkRatio": bark_ratio,
        "branchRatio": branch_ratio,
        "totalTrisBefore": total_before,
        "totalTrisAfter": total_after,
        "totalReductionPct": round((1.0 - (total_after / max(1, total_before))) * 100.0, 2),
        "parts": parts_report,
    }
    manifest_path = out_dir / f"{input_path.stem}_island_lod1_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FOLIAGE_LOD1_JSON=" + json.dumps(manifest, ensure_ascii=False))
    return 0


def _parse_argv() -> list[str]:
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1 :]
    return sys.argv[1:]


def main() -> int:
    parser = argparse.ArgumentParser(description="Engine-agnostic Blender 4.5 connected leaf-island LOD builder")
    parser.add_argument("--selftest", action="store_true", help="Run pure-Python unit checks")
    sub = parser.add_subparsers(dest="cmd")
    p_build = sub.add_parser("build", help="Build leaf-island LOD1 GLB + manifest")
    p_build.add_argument("--input", required=True, type=Path)
    p_build.add_argument("--out-dir", required=True, type=Path)
    p_build.add_argument("--keep-every", type=int, default=3)
    p_build.add_argument("--island-scale", type=float, default=1.75)
    p_build.add_argument("--bark-ratio", type=float, default=0.45)
    p_build.add_argument("--branch-ratio", type=float, default=1.0, help="Optional DECIMATE ratio for branch/twig slots in merged meshes and standalone split branch/twig meshes")
    p_build.add_argument("--no-draco", action="store_true", help="Disable default Draco mesh compression on exported GLB")
    p_build.add_argument("--draco-level", type=int, default=6, help="Draco compression level [0..10], default 6")

    args = parser.parse_args(_parse_argv())
    if args.selftest:
        return run_selftest()
    if args.cmd == "build":
        return run_build(
            args.input,
            args.out_dir,
            args.keep_every,
            args.island_scale,
            args.bark_ratio,
            args.branch_ratio,
            draco_enabled=not args.no_draco,
            draco_level=args.draco_level,
        )
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
