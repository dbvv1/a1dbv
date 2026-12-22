#!/usr/bin/env python3
"""Blender 4.5.x LTS headless hard-surface modeling (Subsurf+Bevel+WeightedNormal) & Cycles 2K PBR baker.

Verified Blender 4.5 Headless Engineering Contracts:
  1. Never call `bpy.ops.object.shade_auto_smooth()` under `--background --factory-startup` (it silently returns
     `{'CANCELLED'}` and leaves faces flat-shaded); use deterministic BMesh smooth + dihedral sharp edges +
     `WEIGHTED_NORMAL(keep_sharp=True)`, and never overwrite imported custom split normals on photogrammetry CC0 meshes.
  2. Never bake glTF `baseColorTexture` via `bpy.ops.object.bake(type="DIFFUSE")` on metallic materials: Cycles
     attenuates diffuse color by `(1 - Metallic)`, turning `95%` brushed silver/titanium metals pitch-black (`0.05 * F0`).
     Always bake intrinsic un-attenuated `BaseColor`/`F0` via `ShaderNodeEmission -> bake(type="EMIT")`.
  3. Triangulate `>4`-vertex N-gons in `new_mesh_obj` so MikkTSpace `export_tangents=True` succeeds on every mesh.
  4. Isolate sibling meshes during `BaseColor`/`Normal`/`Roughness` baking, then unhide siblings during `AO` baking
     so packed `ORM.R` captures true multi-part contact ambient occlusion.
"""
from __future__ import annotations

import argparse
from array import array
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def configure_cycles_device(samples: int = 24, *, cpu_only: bool = False) -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = max(4, int(samples))
    scene.cycles.use_denoising = False
    if cpu_only:
        scene.cycles.device = "CPU"
        return "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    chosen = "CPU"
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devs = [d for d in prefs.devices if d.type != "CPU"]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                scene.cycles.device = "GPU"
                chosen = f"{backend}:{gpu_devs[0].name}"
                break
        except Exception:
            continue
    if chosen == "CPU":
        scene.cycles.device = "CPU"
    return chosen


def new_mesh_obj(name: str, bm: bmesh.types.BMesh, collection: bpy.types.Collection | None = None) -> bpy.types.Object:
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def ensure_bmesh_smooth_and_weighted_normals(obj: bpy.types.Object, *, sharp_angle_deg: float = 42.0) -> int:
    """Headless `--factory-startup`-safe replacement for `shade_auto_smooth` + WeightedNormal on newly modeled BMesh geometry."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    thr = math.radians(sharp_angle_deg)
    sharp_edges = 0
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) >= thr:
            e.smooth = False
            sharp_edges += 1
        else:
            e.smooth = True
    bm.to_mesh(obj.data)
    bm.free()

    wn = obj.modifiers.new(name="AAA_WeightedNormal", type="WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA_WITH_ANGLE"
    wn.keep_sharp = True
    try:
        bpy.ops.object.modifier_apply(modifier=wn.name)
    except RuntimeError:
        pass
    return sharp_edges


def should_skip_micro_bevel(obj: bpy.types.Object, *, min_extent_m: float = 0.35) -> tuple[bool, float]:
    """Guard against SwiftShader/GLB triangle bloat from micro-bevels on tiny repeated props (Star-Rush R523)."""
    if obj is None or getattr(obj, "type", None) != "MESH":
        raise ValueError("should_skip_micro_bevel requires a valid MESH object")
    if min_extent_m < 0.0:
        raise ValueError(f"min_extent_m must be >= 0.0 (got {min_extent_m})")
    dims = getattr(obj, "dimensions", (0.0, 0.0, 0.0))
    max_extent = float(max(dims[0], dims[1], dims[2]))
    return (min_extent_m > 0.0 and max_extent < float(min_extent_m)), max_extent


def resolve_smart_bevel_segments(
    dims: tuple[float, float, float],
    bevel_segments: int,
    *,
    slender_min_axis_m: float = 0.22,
) -> tuple[int, float, bool]:
    """Smart bevel LOD for slender architectural/prop parts (FPS-LIke R639: -307 kB GLB).

    When `slender_min_axis_m > 0` and `min(sx, sy, sz) < slender_min_axis_m` (e.g. mullions,
    thin trim bars, rails), clamp bevel segments to `1` (single chamfer) instead of multi-segment
    arcs that bloat GLB size without adding readable silhouette curvature at gameplay distance.
    """
    if dims is None or len(dims) != 3:
        raise ValueError("resolve_smart_bevel_segments requires a 3-tuple of dimensions")
    sx, sy, sz = float(dims[0]), float(dims[1]), float(dims[2])
    if any(not math.isfinite(v) or v < 0.0 for v in (sx, sy, sz)):
        raise ValueError(f"dimensions must be finite non-negative numbers (got {dims})")
    if not isinstance(bevel_segments, int) or isinstance(bevel_segments, bool) or bevel_segments < 0:
        raise ValueError(f"bevel_segments must be a non-negative int (got {bevel_segments!r})")
    if not math.isfinite(slender_min_axis_m) or slender_min_axis_m < 0.0:
        raise ValueError(f"slender_min_axis_m must be finite and >= 0.0 (got {slender_min_axis_m})")
    min_axis = min(sx, sy, sz)
    if bevel_segments == 0:
        return 0, min_axis, False
    if slender_min_axis_m > 0.0 and min_axis < float(slender_min_axis_m) and bevel_segments > 1:
        return 1, min_axis, True
    return max(1, int(bevel_segments)), min_axis, False


def apply_hard_surface_stack(
    obj: bpy.types.Object,
    *,
    solidify_thickness: float = 0.0,
    bevel_width: float = 0.005,
    bevel_segments: int = 3,
    angle_deg: float = 30.0,
    subsurf_levels: int = 0,
    sharp_angle_deg: float = 42.0,
    apply_modifiers: bool = True,
    min_bevel_extent_m: float = 0.0,
    smart_bevel_lod_min_axis_m: float = 0.0,
) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    if solidify_thickness > 0.0:
        sol = obj.modifiers.new(name="AAA_Solidify", type="SOLIDIFY")
        sol.thickness = float(solidify_thickness)
        sol.offset = 1.0
        sol.use_even_offset = True
        sol.use_rim = True

    skip_bevel = False
    if bevel_width > 0.0 and min_bevel_extent_m > 0.0:
        skip_bevel, _ = should_skip_micro_bevel(obj, min_extent_m=min_bevel_extent_m)

    if bevel_width > 0.0 and not skip_bevel:
        if smart_bevel_lod_min_axis_m > 0.0:
            dims = getattr(obj, "dimensions", (0.0, 0.0, 0.0))
            eff_segs, _, _ = resolve_smart_bevel_segments(
                (float(dims[0]), float(dims[1]), float(dims[2])),
                int(bevel_segments),
                slender_min_axis_m=float(smart_bevel_lod_min_axis_m),
            )
        else:
            eff_segs = max(1, int(bevel_segments))
        if eff_segs > 0:
            bev = obj.modifiers.new(name="AAA_Bevel", type="BEVEL")
            bev.width = float(bevel_width)
            bev.segments = eff_segs
            bev.limit_method = "ANGLE"
            bev.angle_limit = math.radians(angle_deg)
            bev.miter_outer = "MITER_ARC"
            bev.profile = 0.55
            bev.use_clamp_overlap = True

    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="AAA_Subsurf", type="SUBSURF")
        sub.levels = int(subsurf_levels)
        sub.render_levels = int(subsurf_levels)
        sub.subdivision_type = "CATMULL_CLARK"

    if apply_modifiers:
        for mod in list(obj.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except RuntimeError:
                pass
        ensure_bmesh_smooth_and_weighted_normals(obj, sharp_angle_deg=sharp_angle_deg)


def smart_uv_unwrap(obj: bpy.types.Object, *, angle_deg: float = 62.0, island_margin: float = 0.014) -> tuple[float, float]:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        island_margin=island_margin,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    uvs = me.uv_layers.active.data
    us = [d.uv[0] for d in uvs]
    vs = [d.uv[1] for d in uvs]
    u_span = (max(us) - min(us)) if us else 0.0
    v_span = (max(vs) - min(vs)) if vs else 0.0
    if u_span <= 1e-4 or v_span <= 1e-4:
        raise RuntimeError(f"UV unwrap degenerated on {obj.name}: span=({u_span}, {v_span})")
    return u_span, v_span


def _ensure_gltf_occlusion_group() -> bpy.types.NodeTree:
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng is None:
        ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def bake_cycles_pbr_material(
    obj: bpy.types.Object,
    bake_dir: Path,
    prefix: str,
    *,
    resolution: int = 2048,
    albedo_master: Path | None = None,
    cc0_diffuse: Path | None = None,
    cc0_roughness: Path | None = None,
    cc0_normal: Path | None = None,
    albedo_blend: float = 0.55,
    base_tint: tuple[float, float, float] = (0.34, 0.36, 0.40),
    edge_tint: tuple[float, float, float] = (0.64, 0.67, 0.72),
    metallic_base: float = 0.85,
    roughness_base: float = 0.30,
    coat_weight: float = 0.0,
    bump_strength: float = 0.14,
    ao_grime_strength: float = 0.38,
    edge_chip_bump: float = 0.10,
    tile_scale: float = 2.6,
) -> dict[str, str]:
    """Bakes un-attenuated 2K BaseColor (via EMIT), Tangent Normal, Roughness & multi-part contact AO -> packed ORM."""
    bake_dir.mkdir(parents=True, exist_ok=True)
    mat = bpy.data.materials.new(name=f"{prefix}_BakedPBR")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    emit_sh = nt.nodes.new("ShaderNodeEmission")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (tile_scale, tile_scale, tile_scale)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 16
    ao_node.inputs["Distance"].default_value = 0.42

    bev_node = nt.nodes.new("ShaderNodeBevel")
    bev_node.samples = 8
    bev_node.inputs["Radius"].default_value = 0.009
    geom_node = nt.nodes.new("ShaderNodeNewGeometry")
    vec_math = nt.nodes.new("ShaderNodeVectorMath")
    vec_math.operation = "DISTANCE"
    nt.links.new(bev_node.outputs["Normal"], vec_math.inputs[0])
    nt.links.new(geom_node.outputs["Normal"], vec_math.inputs[1])
    edge_map = nt.nodes.new("ShaderNodeMapRange")
    edge_map.inputs["From Min"].default_value = 0.03
    edge_map.inputs["From Max"].default_value = 0.30
    nt.links.new(vec_math.outputs["Value"], edge_map.inputs["Value"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    # Blender 4.5 ShaderNodeMix(RGBA): inputs[0]=Factor, inputs[6]=A(RGBA), inputs[7]=B(RGBA), outputs[2]=Result(RGBA)
    mix_col.inputs[6].default_value = (*base_tint, 1.0)
    mix_col.inputs[7].default_value = (*edge_tint, 1.0)
    nt.links.new(edge_map.outputs["Result"], mix_col.inputs[0])
    col_src = mix_col.outputs[2]

    tex_master = cc0_diffuse if (cc0_diffuse is not None and cc0_diffuse.is_file()) else albedo_master
    if tex_master is not None and tex_master.is_file():
        m_img = bpy.data.images.load(str(tex_master), check_existing=True)
        m_img.colorspace_settings.name = "sRGB"
        m_tex = nt.nodes.new("ShaderNodeTexImage")
        m_tex.image = m_img
        m_tex.projection = "BOX"
        m_tex.projection_blend = 0.28
        nt.links.new(mapping.outputs["Vector"], m_tex.inputs["Vector"])
        if cc0_diffuse is not None and cc0_diffuse.is_file():
            mix_tex = nt.nodes.new("ShaderNodeMix")
            mix_tex.data_type = "RGBA"
            mix_tex.blend_type = "MIX"
            mix_tex.inputs[0].default_value = albedo_blend
            nt.links.new(m_tex.outputs["Color"], mix_tex.inputs[6])
            nt.links.new(mix_col.outputs[2], mix_tex.inputs[7])
            col_src = mix_tex.outputs[2]
        else:
            mix_tex = nt.nodes.new("ShaderNodeMix")
            mix_tex.data_type = "RGBA"
            mix_tex.blend_type = "MIX"
            mix_tex.inputs[0].default_value = albedo_blend
            nt.links.new(mix_col.outputs[2], mix_tex.inputs[6])
            nt.links.new(m_tex.outputs["Color"], mix_tex.inputs[7])
            col_src = mix_tex.outputs[2]

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 24.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.55
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    # Modulate edge wear & cavity grime with multi-scale noise + raytraced AO so bevels never look like sterile CAD
    grime_mul = nt.nodes.new("ShaderNodeMix")
    grime_mul.data_type = "RGBA"
    grime_mul.blend_type = "MULTIPLY"
    grime_mul.inputs[0].default_value = max(0.0, min(0.85, float(ao_grime_strength)))
    nt.links.new(col_src, grime_mul.inputs[6])
    nt.links.new(ao_node.outputs["Color"], grime_mul.inputs[7])
    col_with_ao = grime_mul.outputs[2]

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.004
    if cc0_normal is not None and cc0_normal.is_file():
        cn_img = bpy.data.images.load(str(cc0_normal), check_existing=True)
        cn_img.colorspace_settings.name = "Non-Color"
        cn_tex = nt.nodes.new("ShaderNodeTexImage")
        cn_tex.image = cn_img
        cn_tex.projection = "BOX"
        cn_tex.projection_blend = 0.28
        nt.links.new(mapping.outputs["Vector"], cn_tex.inputs["Vector"])
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(cn_tex.outputs["Color"], sep_n.inputs["Color"])
        # Combine CC0 micro-normal height with edge-concentrated chipping noise
        chip_math = nt.nodes.new("ShaderNodeMath")
        chip_math.operation = "MULTIPLY_ADD"
        nt.links.new(edge_map.outputs["Result"], chip_math.inputs[0])
        chip_math.inputs[1].default_value = edge_chip_bump
        nt.links.new(sep_n.outputs["Green"], chip_math.inputs[2])
        nt.links.new(chip_math.outputs["Value"], bump.inputs["Height"])
    else:
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])

    if cc0_roughness is not None and cc0_roughness.is_file():
        cr_img = bpy.data.images.load(str(cc0_roughness), check_existing=True)
        cr_img.colorspace_settings.name = "Non-Color"
        cr_tex = nt.nodes.new("ShaderNodeTexImage")
        cr_tex.image = cr_img
        cr_tex.projection = "BOX"
        cr_tex.projection_blend = 0.28
        nt.links.new(mapping.outputs["Vector"], cr_tex.inputs["Vector"])
        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.inputs["From Min"].default_value = 0.05
        rough_map.inputs["From Max"].default_value = 0.95
        rough_map.inputs["To Min"].default_value = max(0.06, roughness_base - 0.14)
        rough_map.inputs["To Max"].default_value = min(0.96, roughness_base + 0.16)
        nt.links.new(cr_tex.outputs["Color"], rough_map.inputs["Value"])
    else:
        rough_map = nt.nodes.new("ShaderNodeMapRange")
        rough_map.inputs["To Min"].default_value = max(0.06, roughness_base - 0.08)
        rough_map.inputs["To Max"].default_value = min(0.95, roughness_base + 0.10)
        nt.links.new(noise.outputs["Fac"], rough_map.inputs["Value"])

    nt.links.new(col_with_ao, bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = metallic_base
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    def _create_target(img_name: str, non_color: bool) -> tuple[bpy.types.Image, bpy.types.Node]:
        im = bpy.data.images.new(img_name, width=resolution, height=resolution, alpha=False, float_buffer=False)
        im.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = im
        for n_i in nt.nodes:
            n_i.select = n_i == nd
        nt.nodes.active = nd
        return im, nd

    all_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    prev_hide = {o: o.hide_render for o in all_meshes}

    margin_px = max(16, resolution // 64)

    # 1. Bake intrinsic un-attenuated BaseColor + full-scene contact AO grime via EMIT (never blacked out by `1 - Metallic`!)
    for o, h_state in prev_hide.items():
        o.hide_render = h_state
    nt.links.new(col_with_ao, emit_sh.inputs["Color"])
    nt.links.new(emit_sh.outputs["Emission"], out_node.inputs["Surface"])
    bc_img, _ = _create_target(f"{prefix}_basecolor", non_color=False)
    bpy.ops.object.bake(type="EMIT", margin=margin_px, margin_type="EXTEND", use_clear=True)
    # Neutralize any remaining pure-black unbaked UV gutters with base_tint so mipmaps never bleed black seams
    bc_arr = array("f", bc_img.pixels)
    bt_r, bt_g, bt_b = float(base_tint[0]), float(base_tint[1]), float(base_tint[2])
    for i in range(0, len(bc_arr), 4):
        if bc_arr[i] <= 1e-4 and bc_arr[i + 1] <= 1e-4 and bc_arr[i + 2] <= 1e-4:
            bc_arr[i] = bt_r
            bc_arr[i + 1] = bt_g
            bc_arr[i + 2] = bt_b
            bc_arr[i + 3] = 1.0
    # Edge-preserving morphological despike: clamp isolated single-pixel Cycles AO/Bevel fireflies
    # strictly outside their 4-neighbor min/max range without blurring real UV/material step edges.
    try:
        import numpy as np  # type: ignore

        px = np.frombuffer(bc_arr, dtype=np.float32).reshape((resolution, resolution, 4)).copy()
        rgb = px[:, :, :3]
        for _ in range(2):
            pad = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
            n_up = pad[:-2, 1:-1, :]
            n_dn = pad[2:, 1:-1, :]
            n_lt = pad[1:-1, :-2, :]
            n_rt = pad[1:-1, 2:, :]
            n_min = np.minimum(np.minimum(n_up, n_dn), np.minimum(n_lt, n_rt))
            n_max = np.maximum(np.maximum(n_up, n_dn), np.maximum(n_lt, n_rt))
            rgb = np.clip(rgb, n_min, n_max)
        px[:, :, :3] = rgb
        bc_arr = array("f", px.ravel().tobytes())
    except Exception:
        pass
    bc_img.pixels.foreach_set(bc_arr)
    bc_path = bake_dir / f"{prefix}_basecolor_2k.png"
    bc_img.filepath_raw = str(bc_path)
    bc_img.file_format = "PNG"
    bc_img.save()

    # 2. Isolate sibling meshes for Tangent-Space Normal & Roughness baking (zero cross-part raycast bleed)
    for o in all_meshes:
        o.hide_render = o != obj
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    nrm_img, _ = _create_target(f"{prefix}_normal", non_color=True)
    bpy.ops.object.bake(
        type="NORMAL",
        normal_space="TANGENT",
        normal_r="POS_X",
        normal_g="POS_Y",
        normal_b="POS_Z",
        margin=margin_px,
        margin_type="EXTEND",
        use_clear=True,
    )
    nrm_path = bake_dir / f"{prefix}_normal_2k.png"
    nrm_img.filepath_raw = str(nrm_path)
    nrm_img.file_format = "PNG"
    nrm_img.save()

    # 3. Bake linear Roughness via EMIT
    nt.links.new(rough_map.outputs["Result"], emit_sh.inputs["Color"])
    nt.links.new(emit_sh.outputs["Emission"], out_node.inputs["Surface"])
    rgh_img, _ = _create_target(f"{prefix}_rough", non_color=True)
    bpy.ops.object.bake(type="EMIT", margin=margin_px, margin_type="EXTEND", use_clear=True)

    # 4. Restore sibling meshes and bake multi-component Contact Ambient Occlusion
    for o, h_state in prev_hide.items():
        o.hide_render = h_state
    nt.links.new(ao_node.outputs["AO"], emit_sh.inputs["Color"])
    nt.links.new(emit_sh.outputs["Emission"], out_node.inputs["Surface"])
    ao_img, _ = _create_target(f"{prefix}_ao", non_color=True)
    bpy.ops.object.bake(type="EMIT", margin=margin_px, margin_type="EXTEND", use_clear=True)

    px_cnt = resolution * resolution
    ao_arr = array("f", ao_img.pixels)
    rgh_arr = array("f", rgh_img.pixels)
    nrm_arr = array("f", nrm_img.pixels)

    # Non-flat pixel variance audit (catches empty/white AO or flat 0.5/0.5/1.0 Normal bakes)
    stride = max(1, px_cnt // 4096)
    ao_samples: list[float] = []
    nrm_xy_dev: list[float] = []
    for idx in range(0, px_cnt, stride):
        b4 = idx * 4
        ao_samples.append(ao_arr[b4])
        dx = nrm_arr[b4] - 0.5
        dy = nrm_arr[b4 + 1] - 0.5
        nrm_xy_dev.append(math.hypot(dx, dy))
    ao_mean = sum(ao_samples) / max(1, len(ao_samples))
    ao_var = sum((v - ao_mean) ** 2 for v in ao_samples) / max(1, len(ao_samples))
    ao_std = math.sqrt(ao_var)
    ao_min = min(ao_samples) if ao_samples else 1.0
    ao_max = max(ao_samples) if ao_samples else 1.0
    nrm_dev_mean = sum(nrm_xy_dev) / max(1, len(nrm_xy_dev))
    nrm_dev_max = max(nrm_xy_dev) if nrm_xy_dev else 0.0
    bake_audit = {
        "prefix": prefix,
        "resolution": resolution,
        "aoMin": round(ao_min, 4),
        "aoMax": round(ao_max, 4),
        "aoStd": round(ao_std, 4),
        "normalDevMean": round(nrm_dev_mean, 4),
        "normalDevMax": round(nrm_dev_max, 4),
        "aoNonFlat": (ao_max - ao_min) >= 0.02 and ao_std >= 0.004,
        "normalNonFlat": nrm_dev_max >= 0.015 and nrm_dev_mean >= 0.002,
    }

    orm_arr = array("f", [1.0]) * (px_cnt * 4)
    m_clamped = max(0.0, min(1.0, float(metallic_base)))
    rgh_floor = max(0.18, min(0.88, float(roughness_base) * 0.65))
    rgh_gutter = max(0.24, min(0.92, float(roughness_base)))
    for i in range(px_cnt):
        b4 = i * 4
        ao_v = ao_arr[b4]
        rgh_v = rgh_arr[b4]
        # Unbaked UV gutters default to (0,0,0) under use_clear=True; never leave roughness=0.0 mirror gutters!
        if ao_v <= 1e-4 and rgh_v <= 1e-4:
            orm_arr[b4] = 0.88
            orm_arr[b4 + 1] = rgh_gutter
        else:
            orm_arr[b4] = max(0.12, min(1.0, ao_v))
            orm_arr[b4 + 1] = max(rgh_floor, min(1.0, rgh_v))
        orm_arr[b4 + 2] = m_clamped
        orm_arr[b4 + 3] = 1.0

    # Edge-preserving 4-neighbor despike on ORM R(AO) & G(Roughness) channels to remove isolated 16-sample Cycles fireflies
    try:
        import numpy as np  # type: ignore

        opx = np.frombuffer(orm_arr, dtype=np.float32).reshape((resolution, resolution, 4)).copy()
        rg = opx[:, :, :2]
        for _ in range(2):
            opad = np.pad(rg, ((1, 1), (1, 1), (0, 0)), mode="edge")
            o_up = opad[:-2, 1:-1, :]
            o_dn = opad[2:, 1:-1, :]
            o_lt = opad[1:-1, :-2, :]
            o_rt = opad[1:-1, 2:, :]
            o_min = np.minimum(np.minimum(o_up, o_dn), np.minimum(o_lt, o_rt))
            o_max = np.maximum(np.maximum(o_up, o_dn), np.maximum(o_lt, o_rt))
            rg = np.clip(rg, o_min, o_max)
        opx[:, :, :2] = rg
        orm_arr = array("f", opx.ravel().tobytes())
    except Exception:
        pass

    orm_img = bpy.data.images.new(f"{prefix}_orm", width=resolution, height=resolution, alpha=False, float_buffer=False)
    orm_img.colorspace_settings.name = "Non-Color"
    orm_img.pixels.foreach_set(orm_arr)
    orm_path = bake_dir / f"{prefix}_orm_2k.png"
    orm_img.filepath_raw = str(orm_path)
    orm_img.file_format = "PNG"
    orm_img.save()

    # Rebuild clean glTF 2.0 export shader graph (BaseColor + Normal + ORM -> Roughness/Metallic/Occlusion)
    nt.nodes.clear()
    out_g = nt.nodes.new("ShaderNodeOutputMaterial")
    pbr_g = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pbr_g.inputs["Coat Weight"].default_value = coat_weight
    pbr_g.inputs["Coat Roughness"].default_value = 0.04 if coat_weight > 0.0 else 0.2
    nt.links.new(pbr_g.outputs["BSDF"], out_g.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_path), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(t_bc.outputs["Color"], pbr_g.inputs["Base Color"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(str(nrm_path), check_existing=True)
    t_nrm.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], pbr_g.inputs["Normal"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_path), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], pbr_g.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], pbr_g.inputs["Metallic"])

    occ_grp = nt.nodes.new("ShaderNodeGroup")
    occ_grp.node_tree = _ensure_gltf_occlusion_group()
    nt.links.new(sep.outputs["Red"], occ_grp.inputs["Occlusion"])

    bpy.data.images.remove(rgh_img)
    bpy.data.images.remove(ao_img)
    return {"baseColor": str(bc_path), "normal": str(nrm_path), "orm": str(orm_path), "bakeAudit": bake_audit}


def _spin_profile_around_axis(
    bm: bmesh.types.BMesh,
    pts_2d: list[tuple[float, float]],
    *,
    axis: str = "Y",
    steps: int = 64,
    closed_profile: bool = True,
) -> None:
    verts = []
    for a_coord, r_coord in pts_2d:
        if axis == "Y":
            verts.append(bm.verts.new((r_coord, a_coord, 0.0)))
        elif axis == "X":
            verts.append(bm.verts.new((a_coord, 0.0, r_coord)))
        else:
            verts.append(bm.verts.new((r_coord, 0.0, a_coord)))
    n = len(verts)
    edge_cnt = n if closed_profile else (n - 1)
    edges = [bm.edges.new((verts[i], verts[(i + 1) % n])) for i in range(edge_cnt)]
    ax_vec = (0.0, 1.0, 0.0) if axis == "Y" else ((1.0, 0.0, 0.0) if axis == "X" else (0.0, 0.0, 1.0))
    bmesh.ops.spin(bm, geom=verts + edges, angle=math.tau, steps=steps, axis=ax_vec, cent=(0.0, 0.0, 0.0))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)


def _extrude_2d_polygon(
    bm: bmesh.types.BMesh,
    poly_2d: list[tuple[float, float]],
    *,
    thickness: float,
    plane: str = "YZ",
    center_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> list[bmesh.types.BMVert]:
    half = thickness * 0.5
    v_loop = []
    for u, v in poly_2d:
        if plane == "YZ":
            v_loop.append(bm.verts.new((-half, u, v)))
        elif plane == "XZ":
            v_loop.append(bm.verts.new((u, -half, v)))
        else:
            v_loop.append(bm.verts.new((u, v, -half)))
    face = bm.faces.new(v_loop)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    ext_verts = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    delta = (thickness, 0.0, 0.0) if plane == "YZ" else ((0.0, thickness, 0.0) if plane == "XZ" else (0.0, 0.0, thickness))
    bmesh.ops.translate(bm, verts=ext_verts, vec=delta)
    all_v = list(set(v_loop + ext_verts))
    xf = Matrix.Translation(Vector(center_offset)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xf, verts=all_v)
    return all_v


def _resolve_cc0_pbr(cc0_pbr_dir: Path | None, asset_prefix: str) -> tuple[Path | None, Path | None, Path | None]:
    if cc0_pbr_dir is None or not cc0_pbr_dir.is_dir():
        return None, None, None
    d = cc0_pbr_dir / f"{asset_prefix}_diffuse_2k.png"
    r = cc0_pbr_dir / f"{asset_prefix}_rough_2k.png"
    n = cc0_pbr_dir / f"{asset_prefix}_nor_gl_2k.png"
    return (d if d.is_file() else None, r if r.is_file() else None, n if n.is_file() else None)


def _make_coated_optic_lens_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Optic_AntiReflective_Glass")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.05, 0.34, 0.44, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Emission Color"].default_value = (0.02, 0.16, 0.24, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.45
    return mat


def build_tactical_carbine(
    bake_dir: Path,
    albedo_master: Path | None,
    bake_res: int,
    *,
    cc0_pbr_dir: Path | None = None,
    cc0_models_dir: Path | None = None,
) -> bpy.types.Object:
    """Suppressed tactical marksman rifle: preserves CC0 walnut/steel chassis split normals + custom CNC scope & ported suppressor."""
    mp_diff, mp_rough, mp_nor = _resolve_cc0_pbr(cc0_pbr_dir, "metal_plate")
    cc0_rifle = (
        cc0_models_dir / "bolt_action_rifle_7_62" / "bolt_action_rifle_7_62_2k.gltf"
        if cc0_models_dir is not None
        else None
    )

    root = bpy.data.objects.new("Tactical_Carbine_Root", None)
    bpy.context.scene.collection.objects.link(root)

    if cc0_rifle is not None and cc0_rifle.is_file():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(cc0_rifle))
        imported = [o for o in bpy.data.objects if o not in before]
        rifle_pivot = bpy.data.objects.new("CC0_Marksman_Chassis", None)
        bpy.context.scene.collection.objects.link(rifle_pivot)

        # Strip `wrap` & `scope` meshes (whose alpha-cutout camo ribbons lacked an alpha texture in Poly Haven's glTF)
        # while preserving the crisp walnut stock, blued-steel receiver, bolt handle, trigger & internal rounds untouched!
        for o in list(imported):
            if any(tag in o.name.lower() for tag in ("wrap", "scope")):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            if o.parent is None:
                o.parent = rifle_pivot

        rifle_pivot.rotation_euler = (0.0, 0.0, math.radians(90.0))
        rifle_pivot.location = (0.0, 0.0, 0.11)
        rifle_pivot.parent = root

        # Custom Blender 4.5 CNC Precision Sniper Scope + Dual Picatinny Rings + 8-Flute Ported Suppressor
        bm_tac = bmesh.new()
        # 1) Spun baffled suppressor at muzzle (y = +0.575..+0.825m, z = 0.149m)
        sup_prof = [
            (0.575, 0.0085), (0.575, 0.0150), (0.602, 0.0150), (0.608, 0.0225),
            (0.642, 0.0225), (0.645, 0.0200), (0.654, 0.0200), (0.657, 0.0228),
            (0.768, 0.0228), (0.771, 0.0200), (0.780, 0.0200), (0.783, 0.0228),
            (0.818, 0.0228), (0.825, 0.0190), (0.825, 0.0068), (0.805, 0.0068),
            (0.805, 0.0085),
        ]
        v_before = set(bm_tac.verts)
        _spin_profile_around_axis(bm_tac, sup_prof, axis="Y", steps=56, closed_profile=True)
        bmesh.ops.translate(bm_tac, verts=[v for v in bm_tac.verts if v not in v_before], vec=(0.0, 0.0, 0.149))

        # 2) Spun variable-power tactical sniper scope body above receiver (y = -0.34..-0.01m, z = 0.214m)
        scope_prof = [
            (-0.345, 0.019), (-0.345, 0.0235), (-0.285, 0.0225), (-0.270, 0.0165),
            (-0.130, 0.0165), (-0.095, 0.0265), (-0.015, 0.0275), (-0.015, 0.0235),
            (-0.032, 0.0235), (-0.032, 0.0001), (-0.332, 0.0001), (-0.332, 0.019),
        ]
        v_before = set(bm_tac.verts)
        _spin_profile_around_axis(bm_tac, scope_prof, axis="Y", steps=56, closed_profile=True)
        bmesh.ops.translate(bm_tac, verts=[v for v in bm_tac.verts if v not in v_before], vec=(0.0, 0.0, 0.214))

        # Elevation & windage tactical turrets + Picatinny receiver rail & dual scope mount stanchions
        res_te = bmesh.ops.create_cone(bm_tac, cap_ends=True, cap_tris=False, segments=24, radius1=0.013, radius2=0.012, depth=0.022)
        bmesh.ops.transform(bm_tac, matrix=Matrix.Translation((0.0, -0.195, 0.236)), verts=res_te["verts"])
        res_tw = bmesh.ops.create_cone(bm_tac, cap_ends=True, cap_tris=False, segments=24, radius1=0.012, radius2=0.011, depth=0.022)
        bmesh.ops.transform(bm_tac, matrix=Matrix.Translation((0.022, -0.195, 0.214)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"), verts=res_tw["verts"])

        _extrude_2d_polygon(bm_tac, [(-0.28, 0.168), (-0.09, 0.168), (-0.09, 0.180), (-0.28, 0.180)], thickness=0.022, plane="YZ")
        for ry in (-0.245, -0.145):
            _extrude_2d_polygon(bm_tac, [(ry - 0.012, 0.178), (ry + 0.012, 0.178), (ry + 0.010, 0.204), (ry - 0.010, 0.204)], thickness=0.026, plane="YZ")

        tac_obj = new_mesh_obj("CNC_Tactical_Optic_And_Suppressor", bm_tac)
        tac_obj.parent = root

        # Boolean-cut 8 cooling flutes into suppressor sleeve
        bm_cut = bmesh.new()
        for k in range(8):
            ang = math.tau * k / 8.0
            cx = math.cos(ang) * 0.0225
            cz = math.sin(ang) * 0.0225
            res = bmesh.ops.create_cone(bm_cut, cap_ends=True, cap_tris=False, segments=16, radius1=0.0038, radius2=0.0038, depth=0.096)
            bmesh.ops.transform(bm_cut, matrix=Matrix.Translation((cx, 0.712, 0.149 + cz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=res["verts"])
        cut_obj = new_mesh_obj("_Sup_Boolean_Cutter", bm_cut)
        bool_m = tac_obj.modifiers.new(name="FluteCut", type="BOOLEAN")
        bool_m.operation = "DIFFERENCE"
        bool_m.solver = "EXACT"
        bool_m.object = cut_obj
        bpy.context.view_layer.objects.active = tac_obj
        tac_obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=bool_m.name)
        bpy.data.objects.remove(cut_obj, do_unlink=True)

        apply_hard_surface_stack(tac_obj, bevel_width=0.0011, bevel_segments=3, angle_deg=28.0, subsurf_levels=0, sharp_angle_deg=40.0)
        smart_uv_unwrap(tac_obj, island_margin=0.012)
        bake_cycles_pbr_material(
            tac_obj,
            bake_dir,
            "tactical_carbine_suppressor",
            resolution=bake_res,
            albedo_master=None,
            cc0_diffuse=None,
            cc0_roughness=mp_rough,
            cc0_normal=mp_nor,
            base_tint=(0.055, 0.062, 0.072),
            edge_tint=(0.28, 0.31, 0.36),
            metallic_base=0.94,
            roughness_base=0.24,
            ao_grime_strength=0.45,
            tile_scale=4.0,
        )

        # Coated glass objective & ocular lenses inside scope ends
        bm_lens = bmesh.new()
        for ly, lr in ((-0.026, 0.023), (-0.338, 0.0185)):
            rl = bmesh.ops.create_cone(bm_lens, cap_ends=True, cap_tris=False, segments=32, radius1=lr, radius2=lr, depth=0.005)
            bmesh.ops.transform(bm_lens, matrix=Matrix.Translation((0.0, ly, 0.214)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=rl["verts"])
        lens_obj = new_mesh_obj("Scope_Coated_Lenses", bm_lens)
        lens_obj.parent = root
        ensure_bmesh_smooth_and_weighted_normals(lens_obj)
        smart_uv_unwrap(lens_obj)
        lens_obj.data.materials.append(_make_coated_optic_lens_material())

        sockets = {
            "Muzzle_Socket": (0.0, 0.826, 0.149),
            "Sight_Aim_Socket": (0.0, -0.355, 0.214),
            "Grip_R_Socket": (0.0, -0.335, 0.088),
            "Mag_Grab_Socket": (0.0, -0.195, 0.048),
        }
    else:
        # Standalone multi-material contoured CNC carbine fallback
        bm_met = bmesh.new()
        _extrude_2d_polygon(
            bm_met,
            [(-0.14, 0.115), (0.16, 0.115), (0.175, 0.132), (0.175, 0.178), (-0.125, 0.178), (-0.145, 0.152)],
            thickness=0.046,
            plane="YZ",
        )
        _spin_profile_around_axis(
            bm_met,
            [(0.17, 0.012), (0.56, 0.011), (0.56, 0.020), (0.76, 0.020), (0.76, 0.006), (0.17, 0.006)],
            axis="Y",
            steps=48,
        )
        bmesh.ops.translate(bm_met, verts=[v for v in bm_met.verts if abs(v.co.z) < 0.03], vec=(0.0, 0.0, 0.148))
        met_obj = new_mesh_obj("Carbine_CNC_Receiver", bm_met)
        apply_hard_surface_stack(met_obj, bevel_width=0.0022, bevel_segments=3, angle_deg=28.0, subsurf_levels=1)
        smart_uv_unwrap(met_obj, island_margin=0.012)
        bake_cycles_pbr_material(
            met_obj,
            bake_dir,
            "tactical_carbine_metal",
            resolution=bake_res,
            albedo_master=albedo_master,
            cc0_diffuse=mp_diff,
            cc0_roughness=mp_rough,
            cc0_normal=mp_nor,
            base_tint=(0.30, 0.33, 0.37),
            edge_tint=(0.62, 0.66, 0.72),
            metallic_base=0.88,
            roughness_base=0.27,
        )
        met_obj.parent = root
        sockets = {
            "Muzzle_Socket": (0.0, 0.765, 0.148),
            "Sight_Aim_Socket": (0.0, 0.02, 0.205),
            "Grip_R_Socket": (0.0, -0.095, 0.055),
            "Mag_Grab_Socket": (0.0, 0.085, -0.020),
        }

    for s_name, s_loc in sockets.items():
        emp = bpy.data.objects.new(s_name, None)
        emp.empty_display_size = 0.04
        emp.location = s_loc
        emp.parent = root
        bpy.context.scene.collection.objects.link(emp)
    return root


def build_arch_buttress(
    bake_dir: Path,
    albedo_master: Path | None,
    bake_res: int,
    *,
    cc0_pbr_dir: Path | None = None,
    cc0_models_dir: Path | None = None,
) -> bpy.types.Object:
    """Photogrammetry CC0 weathered stone citadel gatehouse archway + Blender 4.5 sculpted wrought-iron sconce brackets."""
    conc_diff, conc_rough, conc_nor = _resolve_cc0_pbr(cc0_pbr_dir, "concrete_layers_02")
    mp_diff, mp_rough, mp_nor = _resolve_cc0_pbr(cc0_pbr_dir, "metal_plate")

    root = bpy.data.objects.new("Architectural_Arch_Root", None)
    bpy.context.scene.collection.objects.link(root)

    fort_gltf = cc0_models_dir / "modular_fort_01" / "modular_fort_01_2k.gltf" if cc0_models_dir is not None else None
    if fort_gltf is not None and fort_gltf.is_file():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(fort_gltf))
        imported = [o for o in bpy.data.objects if o not in before]
        gate_obj = next((o for o in imported if o.type == "MESH" and o.name == "modular_fort_01_wall_thin_gate_01"), None)
        for o in imported:
            if o is not gate_obj:
                bpy.data.objects.remove(o, do_unlink=True)
        if gate_obj is not None:
            gate_obj.parent = None
            gate_obj.location = (0.0, 0.0, 0.0)
            gate_obj.rotation_euler = (0.0, 0.0, 0.0)
            gate_obj.scale = (1.0, 1.0, 1.0)
            bpy.context.view_layer.update()
            verts = gate_obj.data.vertices
            if verts:
                xs = [v.co.x for v in verts]
                ys = [v.co.y for v in verts]
                zs = [v.co.z for v in verts]
                cx = 0.5 * (min(xs) + max(xs))
                cy = 0.5 * (min(ys) + max(ys))
                min_z = min(zs)
                span_z = max(zs) - min_z
                sc = 3.75 / max(span_z, 1e-4)
                # Rotate 90 deg around Z so the gate opening faces -Y (toward camera) while preserving artist normals
                rot_m = Matrix.Rotation(math.pi * 0.5, 4, "Z")
                for v in verts:
                    p = Vector((v.co.x - cx, v.co.y - cy, v.co.z - min_z)) * sc
                    v.co = rot_m @ p
                gate_obj.data.update()
            gate_obj.name = "Arch_Citadel_Stone_Gatehouse"
            gate_obj.parent = root

            # Sculpted dark wrought-iron flanking gothic wall lanterns & bolted brackets mounted cleanly to the stone piers
            bm_s = bmesh.new()
            for side in (-1.0, 1.0):
                xc = side * 1.38
                _extrude_2d_polygon(bm_s, [(-0.075, -0.02), (0.075, -0.02), (0.075, 0.02), (-0.075, 0.02)], thickness=0.46, plane="XY", center_offset=(xc, -0.66, 1.72))
                _extrude_2d_polygon(bm_s, [(-0.032, -0.18), (0.032, -0.18), (0.032, 0.02), (-0.032, 0.02)], thickness=0.055, plane="XY", center_offset=(xc, -0.76, 1.88))
                for bz in (1.56, 1.88):
                    rb = bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=6, radius1=0.018, radius2=0.018, depth=0.024)
                    bmesh.ops.transform(bm_s, matrix=Matrix.Translation((xc, -0.688, bz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=rb["verts"])
                # Hexagonal wrought-iron gothic lantern cage + stepped finial cap hanging beneath each bracket
                lx, ly, lz = xc, -0.84, 1.66
                cap_res = bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=6, radius1=0.11, radius2=0.025, depth=0.12)
                bmesh.ops.transform(bm_s, matrix=Matrix.Translation((lx, ly, lz + 0.16)), verts=cap_res["verts"])
                bot_res = bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=6, radius1=0.035, radius2=0.095, depth=0.09)
                bmesh.ops.transform(bm_s, matrix=Matrix.Translation((lx, ly, lz - 0.13)), verts=bot_res["verts"])
                fin_res = bmesh.ops.create_uvsphere(bm_s, u_segments=12, v_segments=8, radius=0.026)
                bmesh.ops.transform(bm_s, matrix=Matrix.Translation((lx, ly, lz + 0.23)), verts=fin_res["verts"])
                for k_rib in range(6):
                    ka = math.tau * k_rib / 6.0
                    rx, ry = lx + math.cos(ka) * 0.088, ly + math.sin(ka) * 0.088
                    rib_c = bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=6, radius1=0.010, radius2=0.010, depth=0.22)
                    bmesh.ops.transform(bm_s, matrix=Matrix.Translation((rx, ry, lz + 0.01)), verts=rib_c["verts"])
            iron_obj = new_mesh_obj("Arch_Wrought_Iron_Brackets", bm_s)
            iron_obj.parent = root
            apply_hard_surface_stack(iron_obj, bevel_width=0.0025, bevel_segments=2, angle_deg=28.0, subsurf_levels=1, sharp_angle_deg=42.0)
            smart_uv_unwrap(iron_obj, island_margin=0.012)
            bake_cycles_pbr_material(
                iron_obj,
                bake_dir,
                "arch_buttress_steel",
                resolution=bake_res,
                albedo_master=None,
                cc0_diffuse=None,
                cc0_roughness=mp_rough,
                cc0_normal=mp_nor,
                base_tint=(0.055, 0.058, 0.064),
                edge_tint=(0.24, 0.25, 0.28),
                metallic_base=0.92,
                roughness_base=0.38,
                bump_strength=0.22,
                ao_grime_strength=0.58,
                tile_scale=3.0,
            )
            return root

    bm_c = bmesh.new()
    for side in (-1.0, 1.0):
        xc = side * 1.46
        _extrude_2d_polygon(bm_c, [(-0.46, -0.44), (0.46, -0.44), (0.46, 0.44), (-0.46, 0.44)], thickness=0.26, plane="XY", center_offset=(xc, 0.0, 0.13))
        _extrude_2d_polygon(bm_c, [(-0.40, -0.38), (0.40, -0.38), (0.40, 0.38), (-0.40, 0.38)], thickness=0.18, plane="XY", center_offset=(xc, 0.0, 0.352))
        _extrude_2d_polygon(bm_c, [(-0.34, -0.33), (0.34, -0.33), (0.34, 0.33), (-0.34, 0.33)], thickness=1.08, plane="XY", center_offset=(xc, 0.0, 0.985))
        _extrude_2d_polygon(bm_c, [(-0.42, -0.40), (0.42, -0.40), (0.42, 0.40), (-0.42, 0.40)], thickness=0.16, plane="XY", center_offset=(xc, 0.0, 1.608))

    z_spring = 1.69
    r_in = 1.12
    n_vous = 13

    # Solid inner masonry mortar core along arch vault (eliminates pitch-black open air slits between voussoirs!)
    core_poly = []
    n_core = 32
    for kc in range(n_core + 1):
        ac = math.pi * (kc / float(n_core))
        core_poly.append((-math.cos(ac) * (r_in + 0.022), z_spring + math.sin(ac) * (r_in + 0.022)))
    for kc in range(n_core, -1, -1):
        ac = math.pi * (kc / float(n_core))
        core_poly.append((-math.cos(ac) * 1.47, z_spring + math.sin(ac) * 1.47))
    _extrude_2d_polygon(bm_c, core_poly, thickness=0.60, plane="XZ", center_offset=(0.0, 0.0, 0.0))

    # 13 radial wedge-shaped arch voussoirs with tight 4mm recessed masonry joints
    for k in range(n_vous):
        is_key = k == (n_vous // 2)
        a0 = math.pi * (k / float(n_vous)) + 0.0025
        a1 = math.pi * ((k + 1) / float(n_vous)) - 0.0025
        am = 0.5 * (a0 + a1)
        ri = r_in - (0.030 if is_key else 0.0)
        ro = 1.57 if is_key else 1.50
        dep = 0.70 if is_key else 0.64
        poly_xz = [
            (-math.cos(a0) * ri, z_spring + math.sin(a0) * ri),
            (-math.cos(a1) * ri, z_spring + math.sin(a1) * ri),
            (-math.cos(a1) * ro, z_spring + math.sin(a1) * ro),
            (-math.cos(am) * (ro + (0.035 if is_key else 0.01)), z_spring + math.sin(am) * (ro + (0.035 if is_key else 0.01))),
            (-math.cos(a0) * ro, z_spring + math.sin(a0) * ro),
        ]
        _extrude_2d_polygon(bm_c, poly_xz, thickness=dep, plane="XZ", center_offset=(0.0, 0.0, 0.0))

    _extrude_2d_polygon(bm_c, [(-1.92, -0.38), (1.92, -0.38), (1.92, 0.38), (-1.92, 0.38)], thickness=0.14, plane="XY", center_offset=(0.0, 0.0, 3.20))
    _extrude_2d_polygon(bm_c, [(-2.02, -0.44), (2.02, -0.44), (2.02, 0.44), (-2.02, 0.44)], thickness=0.10, plane="XY", center_offset=(0.0, 0.0, 3.325))

    conc_obj = new_mesh_obj("Arch_Weathered_Concrete", bm_c)
    conc_obj.parent = root
    # Generous 24mm 4-segment worn stone bevel + organic procedural stone displacement to break up sharp CG edges
    apply_hard_surface_stack(conc_obj, bevel_width=0.024, bevel_segments=4, angle_deg=22.0, subsurf_levels=1, sharp_angle_deg=48.0)
    stone_tex = bpy.data.textures.new("WeatheredStoneDisplace", type="CLOUDS")
    stone_tex.noise_scale = 0.32
    stone_tex.noise_depth = 4
    disp_m = conc_obj.modifiers.new(name="StoneWear", type="DISPLACE")
    disp_m.texture = stone_tex
    disp_m.texture_coords = "GLOBAL"
    disp_m.strength = 0.012
    bpy.context.view_layer.objects.active = conc_obj
    conc_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=disp_m.name)
    ensure_bmesh_smooth_and_weighted_normals(conc_obj, sharp_angle_deg=48.0)
    smart_uv_unwrap(conc_obj, island_margin=0.012)

    # Bolted forged-steel pier collar bands &hex bolts (zero bars obstructing arch opening)
    bm_s = bmesh.new()
    for side in (-1.0, 1.0):
        xc = side * 1.46
        for z_col in (0.54, 1.44):
            _extrude_2d_polygon(bm_s, [(-0.365, -0.355), (0.365, -0.355), (0.365, -0.325), (-0.365, -0.325)], thickness=0.11, plane="XY", center_offset=(xc, 0.0, z_col))
            _extrude_2d_polygon(bm_s, [(-0.365, 0.325), (0.365, 0.325), (0.365, 0.355), (-0.365, 0.355)], thickness=0.11, plane="XY", center_offset=(xc, 0.0, z_col))
            _extrude_2d_polygon(bm_s, [(-0.365, -0.325), (-0.335, -0.325), (-0.335, 0.325), (-0.365, 0.325)], thickness=0.11, plane="XY", center_offset=(xc, 0.0, z_col))
            _extrude_2d_polygon(bm_s, [(0.335, -0.325), (0.365, -0.325), (0.365, 0.325), (0.335, 0.325)], thickness=0.11, plane="XY", center_offset=(xc, 0.0, z_col))
            for bx in (-0.23, 0.0, 0.23):
                res_b = bmesh.ops.create_cone(bm_s, cap_ends=True, cap_tris=False, segments=6, radius1=0.022, radius2=0.022, depth=0.024)
                bmesh.ops.transform(bm_s, matrix=Matrix.Translation((xc + bx, -0.368, z_col)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=res_b["verts"])

    steel_obj = new_mesh_obj("Arch_Forged_Steel_Collars", bm_s)
    steel_obj.parent = root
    apply_hard_surface_stack(steel_obj, bevel_width=0.0035, bevel_segments=2, angle_deg=28.0, subsurf_levels=0, sharp_angle_deg=42.0)
    smart_uv_unwrap(steel_obj, island_margin=0.012)

    bake_cycles_pbr_material(
        conc_obj,
        bake_dir,
        "arch_buttress_concrete",
        resolution=bake_res,
        albedo_master=albedo_master,
        cc0_diffuse=conc_diff,
        cc0_roughness=conc_rough,
        cc0_normal=conc_nor,
        albedo_blend=0.18,
        base_tint=(0.44, 0.42, 0.39),
        edge_tint=(0.68, 0.65, 0.60),
        metallic_base=0.02,
        roughness_base=0.84,
        bump_strength=0.36,
        ao_grime_strength=0.68,
        edge_chip_bump=0.26,
        tile_scale=2.2,
    )
    bake_cycles_pbr_material(
        steel_obj,
        bake_dir,
        "arch_buttress_steel",
        resolution=bake_res,
        albedo_master=None,
        cc0_diffuse=None,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.065, 0.070, 0.078),
        edge_tint=(0.30, 0.32, 0.35),
        metallic_base=0.94,
        roughness_base=0.34,
        bump_strength=0.22,
        ao_grime_strength=0.55,
        tile_scale=3.0,
    )
    return root


def build_gt_wheel_caliper(
    bake_dir: Path,
    albedo_master: Path | None,
    bake_res: int,
    *,
    cc0_pbr_dir: Path | None = None,
    cc0_models_dir: Path | None = None,
) -> bpy.types.Object:
    """True 20-inch low-profile GT3 wheel (74.7% rim-to-tire ratio): sculpted low-profile treaded rubber tire + 3D crowned concave forged Y-spoke rim + 385mm 40-hole drilled rotor + 6-piston Brembo caliper."""
    mp_diff, mp_rough, mp_nor = _resolve_cc0_pbr(cc0_pbr_dir, "metal_plate")
    tyre_tex_dir = cc0_models_dir / "old_tyre" / "textures" if cc0_models_dir is not None else None
    tyre_nor = (tyre_tex_dir / "old_tyre_nor_gl_2k.jpg") if (tyre_tex_dir and (tyre_tex_dir / "old_tyre_nor_gl_2k.jpg").is_file()) else mp_nor
    tyre_rgh = (tyre_tex_dir / "old_tyre_arm_2k.jpg") if (tyre_tex_dir and (tyre_tex_dir / "old_tyre_arm_2k.jpg").is_file()) else None

    wheel_z = 0.332
    rim_outer_r = 0.250
    spoke_outer_r = 0.232
    rotor_outer_r = 0.170
    tire_half_w = 0.142

    root = bpy.data.objects.new("GT3_Forged_Wheel_Assembly", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. Sleek 20-inch Low-Profile GT3 Semi-Slick Tire (R_inner=0.246m, R_outer=0.332m -> authentic 84mm low-profile sidewall!)
    bm_tire = bmesh.new()
    tire_prof = [
        (-0.136, 0.244),
        (-0.144, 0.253),  # rim-protector bead lip
        (-0.141, 0.264),
        (-0.145, 0.274),  # raised sidewall performance lettering/rib band 1
        (-0.143, 0.286),
        (-0.146, 0.298),  # raised sidewall performance rib band 2
        (-0.142, 0.314),
        (-0.128, 0.328),  # low-profile rounded GT3 shoulder
        (-0.086, 0.332), (-0.082, 0.324), (-0.072, 0.324), (-0.068, 0.332),
        (-0.032, 0.332), (-0.028, 0.324), (-0.018, 0.324), (-0.014, 0.332),
        (0.014, 0.332), (0.018, 0.324), (0.028, 0.324), (0.032, 0.332),
        (0.068, 0.332), (0.072, 0.324), (0.082, 0.324), (0.086, 0.332),
        (0.128, 0.328), (0.142, 0.314), (0.145, 0.288), (0.144, 0.253),
        (0.136, 0.244), (0.122, 0.240), (-0.122, 0.240),
    ]
    _spin_profile_around_axis(bm_tire, tire_prof, axis="Y", steps=80, closed_profile=True)
    # 40 angled shoulder sipes/lugs along outer & inner tread shoulders for unmistakable semi-slick grip detail
    for lug_k in range(40):
        ang_l = math.tau * lug_k / 40.0
        ca, sa = math.cos(ang_l), math.sin(ang_l)
        for sy in (-0.106, 0.106):
            rl = bmesh.ops.create_cube(bm_tire, size=1.0)
            xf_l = (
                Matrix.Rotation(-ang_l, 4, "Y")
                @ Matrix.Translation((0.3305, sy, 0.0))
                @ Matrix.Rotation(math.copysign(0.32, sy), 4, "X")
                @ Matrix.Diagonal((0.005, 0.034, 0.016, 1.0))
            )
            bmesh.ops.transform(bm_tire, matrix=xf_l, verts=rl["verts"])
    bmesh.ops.translate(bm_tire, verts=bm_tire.verts, vec=(0.0, 0.0, wheel_z))
    tire_obj = new_mesh_obj("GT3_Matte_Treaded_Tire", bm_tire)
    tire_obj.parent = root
    ensure_bmesh_smooth_and_weighted_normals(tire_obj, sharp_angle_deg=44.0)
    smart_uv_unwrap(tire_obj, island_margin=0.010)
    bake_cycles_pbr_material(
        tire_obj,
        bake_dir,
        "gt_wheel_tire_rubber",
        resolution=bake_res,
        cc0_roughness=tyre_rgh,
        cc0_normal=tyre_nor,
        base_tint=(0.026, 0.028, 0.031),
        edge_tint=(0.068, 0.072, 0.078),
        metallic_base=0.0,
        roughness_base=0.74,
        bump_strength=0.22,
        ao_grime_strength=0.55,
        tile_scale=4.2,
    )

    # 2. 20-Inch Deep-Dish Concave Forged Y-Spoke Alloy Rim (6-sided crowned 3D CNC cross-section + Subsurf!)
    bm_rim = bmesh.new()
    rim_barrel_prof = [
        (-tire_half_w, rim_outer_r),
        (-tire_half_w, rim_outer_r - 0.007),
        (-tire_half_w + 0.016, rim_outer_r - 0.008),
        (-tire_half_w + 0.024, spoke_outer_r),
        (tire_half_w - 0.012, spoke_outer_r),
        (tire_half_w, rim_outer_r - 0.004),
        (tire_half_w, spoke_outer_r - 0.009),
        (-tire_half_w + 0.018, spoke_outer_r - 0.009),
        (-tire_half_w + 0.010, rim_outer_r - 0.014),
        (-tire_half_w, rim_outer_r - 0.014),
    ]
    _spin_profile_around_axis(bm_rim, rim_barrel_prof, axis="Y", steps=80, closed_profile=True)

    # Deep concave center-lock bowl (sunken +70mm inward from outer lip for authentic GT3 forged concavity!)
    hub_prof = [
        (-tire_half_w + 0.066, 0.0001),
        (-tire_half_w + 0.066, 0.026),
        (-tire_half_w + 0.048, 0.032),
        (-tire_half_w + 0.048, 0.048),
        (-tire_half_w + 0.070, 0.058),
        (-tire_half_w + 0.070, 0.078),
        (-0.006, 0.082),
        (-0.006, 0.0001),
    ]
    _spin_profile_around_axis(bm_rim, hub_prof, axis="Y", steps=56, closed_profile=True)

    for pair_i in range(5):
        base_a = math.tau * pair_i / 5.0 + math.radians(18.0)
        for sgn in (-1.0, 1.0):
            rings = []
            # 4 radial stations sweeping in a deep 3D forged concave S-curve with thick sculpted chamfered beams
            for st_idx, (r_val, y_val, w_half, d_half, a_off) in enumerate((
                (0.066, -tire_half_w + 0.068, 0.024, 0.022, sgn * math.radians(5.5)),
                (0.118, -tire_half_w + 0.050, 0.020, 0.020, sgn * math.radians(11.0)),
                (0.176, -tire_half_w + 0.028, 0.018, 0.018, sgn * math.radians(15.5)),
                (spoke_outer_r + 0.004, -tire_half_w + 0.016, 0.022, 0.016, sgn * math.radians(19.0)),
            )):
                ang = base_a + a_off
                ca, sa = math.cos(ang), math.sin(ang)
                rad_dir = Vector((ca, 0.0, sa))
                tan_dir = Vector((-sa, 0.0, ca))
                ctr = rad_dir * r_val + Vector((0.0, y_val, 0.0))
                # 6-vertex crowned diamond/hexagonal CNC cross-section so normals curve dynamically across light!
                rv = [
                    bm_rim.verts.new(ctr - tan_dir * (w_half * 0.42) - Vector((0.0, d_half * 1.22, 0.0))),
                    bm_rim.verts.new(ctr + tan_dir * (w_half * 0.42) - Vector((0.0, d_half * 1.22, 0.0))),
                    bm_rim.verts.new(ctr + tan_dir * w_half - Vector((0.0, d_half * 0.25, 0.0))),
                    bm_rim.verts.new(ctr + tan_dir * (w_half * 0.72) + Vector((0.0, d_half, 0.0))),
                    bm_rim.verts.new(ctr - tan_dir * (w_half * 0.72) + Vector((0.0, d_half, 0.0))),
                    bm_rim.verts.new(ctr - tan_dir * w_half - Vector((0.0, d_half * 0.25, 0.0))),
                ]
                rings.append([bm_rim.edges.new((rv[j], rv[(j + 1) % 6])) for j in range(6)])
                if st_idx in (0, 3):
                    bm_rim.faces.new(rv if st_idx == 3 else list(reversed(rv)))
            for k_br in range(3):
                bmesh.ops.bridge_loops(bm_rim, edges=rings[k_br] + rings[k_br + 1])

    bmesh.ops.translate(bm_rim, verts=bm_rim.verts, vec=(0.0, 0.0, wheel_z))
    rim_obj = new_mesh_obj("GT3_Forged_TwinSpoke_Rim", bm_rim)
    rim_obj.parent = root
    apply_hard_surface_stack(rim_obj, bevel_width=0.0022, bevel_segments=3, angle_deg=26.0, subsurf_levels=1, sharp_angle_deg=42.0)
    smart_uv_unwrap(rim_obj, island_margin=0.010)

    # 3. 60-Hole Deeply-Recessed Ventilated Cross-Drilled Brushed Steel Brake Rotor (clear barrel gap)
    bm_rot = bmesh.new()
    y_rot_front = -tire_half_w + 0.076
    rotor_prof = [
        (y_rot_front - 0.004, 0.052),
        (y_rot_front - 0.004, 0.076),
        (y_rot_front, 0.080),
        (y_rot_front, rotor_outer_r),
        (y_rot_front + 0.020, rotor_outer_r),
        (y_rot_front + 0.020, 0.074),
        (y_rot_front + 0.010, 0.070),
        (y_rot_front + 0.010, 0.052),
    ]
    _spin_profile_around_axis(bm_rot, rotor_prof, axis="Y", steps=72, closed_profile=True)
    bmesh.ops.translate(bm_rot, verts=bm_rot.verts, vec=(0.0, 0.0, wheel_z))
    rotor_obj = new_mesh_obj("GT3_Drilled_Steel_Rotor", bm_rot)
    rotor_obj.parent = root

    bm_holes = bmesh.new()
    for sweep_i in range(12):
        a_base = math.tau * sweep_i / 12.0
        for h_j in range(5):
            r_h = 0.086 + h_j * ((rotor_outer_r - 0.096) / 4.0)
            ang_h = a_base + h_j * 0.08
            hx = math.cos(ang_h) * r_h
            hz = wheel_z + math.sin(ang_h) * r_h
            res_h = bmesh.ops.create_cone(bm_holes, cap_ends=True, cap_tris=False, segments=12, radius1=0.0038, radius2=0.0038, depth=0.055)
            bmesh.ops.transform(bm_holes, matrix=Matrix.Translation((hx, y_rot_front + 0.010, hz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=res_h["verts"])
    hole_obj = new_mesh_obj("_Rotor_Drill_Cutter", bm_holes)
    bm_mod = rotor_obj.modifiers.new(name="CrossDrill", type="BOOLEAN")
    bm_mod.operation = "DIFFERENCE"
    bm_mod.solver = "EXACT"
    bm_mod.object = hole_obj
    bpy.context.view_layer.objects.active = rotor_obj
    rotor_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bm_mod.name)
    bpy.data.objects.remove(hole_obj, do_unlink=True)
    ensure_bmesh_smooth_and_weighted_normals(rotor_obj, sharp_angle_deg=42.0)
    smart_uv_unwrap(rotor_obj, island_margin=0.012)

    # 4. Sculpted Deep-Crimson Clearcoat 6-Piston Brembo Monobloc Caliper + Dark Inner Dust-Shield & Lug Bolts
    bm_cal = bmesh.new()
    cal_poly_xz = []
    r_cal_in = rotor_outer_r - 0.036
    r_cal_out = rotor_outer_r + 0.022
    for i_c in range(13):
        ang = math.radians(140.0 + 80.0 * (i_c / 12.0))
        r_step = r_cal_out - (0.006 if i_c in (0, 1, 5, 6, 7, 11, 12) else 0.0)
        cal_poly_xz.append((math.cos(ang) * r_step, wheel_z + math.sin(ang) * r_step))
    for i_c in range(12, -1, -1):
        ang = math.radians(144.0 + 72.0 * (i_c / 12.0))
        cal_poly_xz.append((math.cos(ang) * r_cal_in, wheel_z + math.sin(ang) * r_cal_in))
    _extrude_2d_polygon(bm_cal, cal_poly_xz, thickness=0.062, plane="XZ", center_offset=(0.0, y_rot_front + 0.008, 0.0))
    # Outer raised Brembo 3-piston rib manifold ridge on -Y face
    rib_poly_xz = []
    for i_c in range(11):
        ang = math.radians(148.0 + 64.0 * (i_c / 10.0))
        rib_poly_xz.append((math.cos(ang) * (rotor_outer_r + 0.004), wheel_z + math.sin(ang) * (rotor_outer_r + 0.004)))
    for i_c in range(10, -1, -1):
        ang = math.radians(150.0 + 60.0 * (i_c / 10.0))
        rib_poly_xz.append((math.cos(ang) * (rotor_outer_r - 0.024), wheel_z + math.sin(ang) * (rotor_outer_r - 0.024)))
    _extrude_2d_polygon(bm_cal, rib_poly_xz, thickness=0.016, plane="XZ", center_offset=(0.0, y_rot_front - 0.024, 0.0))

    cal_obj = new_mesh_obj("GT3_Brembo_Clearcoat_Caliper", bm_cal)
    cal_obj.parent = root
    apply_hard_surface_stack(cal_obj, bevel_width=0.0026, bevel_segments=3, angle_deg=25.0, subsurf_levels=0, sharp_angle_deg=40.0)
    smart_uv_unwrap(cal_obj, island_margin=0.012)

    # 5. Matte Charcoal Inner Brake Dust-Shield + 5 Recessed Dark Titanium Lug Bolts & Caliper Bridge Pins
    bm_shd = bmesh.new()
    shd_prof = [
        (y_rot_front + 0.024, 0.0001),
        (y_rot_front + 0.024, spoke_outer_r - 0.004),
        (y_rot_front + 0.034, spoke_outer_r - 0.004),
        (y_rot_front + 0.034, 0.0001),
    ]
    _spin_profile_around_axis(bm_shd, shd_prof, axis="Y", steps=64, closed_profile=True)
    bmesh.ops.translate(bm_shd, verts=bm_shd.verts, vec=(0.0, 0.0, wheel_z))
    for lug_i in range(5):
        la = math.tau * lug_i / 5.0 + math.radians(54.0)
        lx = math.cos(la) * 0.034
        lz = wheel_z + math.sin(la) * 0.034
        rl = bmesh.ops.create_cone(bm_shd, cap_ends=True, cap_tris=False, segments=6, radius1=0.0065, radius2=0.0065, depth=0.018)
        bmesh.ops.transform(bm_shd, matrix=Matrix.Translation((lx, -tire_half_w + 0.030, lz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=rl["verts"])
    for p_deg in (158.0, 180.0, 202.0):
        pa = math.radians(p_deg)
        px = math.cos(pa) * (rotor_outer_r - 0.018)
        pz = wheel_z + math.sin(pa) * (rotor_outer_r - 0.018)
        rp = bmesh.ops.create_cone(bm_shd, cap_ends=True, cap_tris=False, segments=16, radius1=0.0075, radius2=0.0065, depth=0.008)
        bmesh.ops.transform(bm_shd, matrix=Matrix.Translation((px, y_rot_front - 0.029, pz)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=rp["verts"])

    shd_obj = new_mesh_obj("GT3_Dark_DustShield_And_Hardware", bm_shd)
    shd_obj.parent = root
    apply_hard_surface_stack(shd_obj, bevel_width=0.0012, bevel_segments=2, angle_deg=28.0, subsurf_levels=0)
    smart_uv_unwrap(shd_obj, island_margin=0.012)

    bake_cycles_pbr_material(
        shd_obj,
        bake_dir,
        "gt_wheel_dust_shield",
        resolution=bake_res,
        base_tint=(0.022, 0.024, 0.028),
        edge_tint=(0.12, 0.13, 0.15),
        metallic_base=0.45,
        roughness_base=0.68,
        ao_grime_strength=0.50,
        tile_scale=4.0,
    )
    bake_cycles_pbr_material(
        rim_obj,
        bake_dir,
        "gt_wheel_forged_rim",
        resolution=bake_res,
        albedo_master=None,
        cc0_diffuse=None,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.56, 0.59, 0.64),
        edge_tint=(0.90, 0.93, 0.98),
        metallic_base=1.0,
        roughness_base=0.16,
        coat_weight=0.0,
        bump_strength=0.05,
        ao_grime_strength=0.72,
        tile_scale=3.5,
    )
    bake_cycles_pbr_material(
        rotor_obj,
        bake_dir,
        "gt_wheel_drilled_rotor",
        resolution=bake_res,
        cc0_diffuse=None,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.28, 0.30, 0.34),
        edge_tint=(0.58, 0.61, 0.66),
        metallic_base=1.0,
        roughness_base=0.22,
        coat_weight=0.0,
        bump_strength=0.14,
        ao_grime_strength=0.62,
        tile_scale=5.0,
    )
    bake_cycles_pbr_material(
        cal_obj,
        bake_dir,
        "gt_wheel_clearcoat_caliper",
        resolution=bake_res,
        base_tint=(0.28, 0.005, 0.006),
        edge_tint=(0.46, 0.016, 0.012),
        metallic_base=0.05,
        roughness_base=0.12,
        coat_weight=1.0,
        bump_strength=0.03,
        ao_grime_strength=0.58,
        tile_scale=4.0,
    )

    piv = bpy.data.objects.new("Wheel_Pivot", None)
    piv.location = (0.0, 0.0, wheel_z)
    piv.parent = root
    bpy.context.scene.collection.objects.link(piv)
    return root


def audit_modular_landmark_budget(
    root_obj: bpy.types.Object,
    *,
    allowed_material_buckets: set[str],
    max_wall_margin_m: float = 0.35,
    wall_plane_y: float = 0.0,
) -> dict:
    """Pre-export audit for zero-extra-DrawCall modular architectural landmarks.

    Verifies:
      1. Every child mesh uses only pre-approved shared PBR material buckets (+0 extra Draw Calls).
      2. Every landmark mesh attaches within `<= max_wall_margin_m` of the backing wall plane (`wall_plane_y`).
      3. Every mesh has an active UV map and zero `>4`-vertex N-gons so glTF `export_tangents=True`
         emits 100% MikkTSpace `TANGENT VEC4` coverage.
    """
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and (o == root_obj or o.parent == root_obj)]
    used_buckets: set[str] = set()
    violations: list[str] = []
    missing_uv: list[str] = []
    ngon_count = 0
    total_tris = 0
    max_observed_margin = 0.0

    for obj in meshes:
        me = obj.data
        if not me.uv_layers:
            missing_uv.append(obj.name)
            violations.append(f"missing_uv:{obj.name}")
        for poly in me.polygons:
            if len(poly.vertices) > 4:
                ngon_count += 1
            total_tris += max(0, len(poly.vertices) - 2)
        if not me.materials:
            violations.append(f"missing_material:{obj.name}")
        for m in me.materials:
            if m is None:
                violations.append(f"empty_material_slot:{obj.name}")
                continue
            used_buckets.add(m.name)
            if m.name not in allowed_material_buckets:
                violations.append(f"unbucketed_material:{obj.name}:{m.name}")
        if me.vertices:
            mat_w = obj.matrix_world
            ys = [(mat_w @ v.co).y for v in me.vertices]
            min_y, max_y = min(ys), max(ys)
            if min_y <= wall_plane_y <= max_y:
                margin = 0.0
            else:
                margin = min(abs(min_y - wall_plane_y), abs(max_y - wall_plane_y))
            max_observed_margin = max(max_observed_margin, margin)
            if margin > max_wall_margin_m:
                violations.append(f"wall_margin_exceeded:{obj.name}:{margin:.4f}m>{max_wall_margin_m}m")

    if ngon_count > 0:
        violations.append(f"ngons_present:{ngon_count}")

    return {
        "ok": len(violations) == 0,
        "meshCount": len(meshes),
        "totalTriangles": total_tris,
        "materialBuckets": sorted(used_buckets),
        "maxWallMarginM": round(max_observed_margin, 4),
        "ngonCount": ngon_count,
        "missingUvMeshes": missing_uv,
        "violations": violations,
    }


def build_modular_landmark_kit(
    bake_dir: Path,
    albedo_master: Path | None,
    bake_res: int = 1024,
    *,
    cc0_pbr_dir: Path | None = None,
    cc0_models_dir: Path | None = None,
) -> tuple[bpy.types.Object, dict]:
    """Builds a 3-piece zero-extra-DC modular architectural landmark kit (KeystoneArch, RecessedShutterBay, SunCanopyAwning).

    All pieces share strictly 2 baked PBR material buckets (`Mat_Landmark_Stone`, `Mat_Landmark_TrimMetal`),
    attach flush to the backing wall plane (`y = 0`, margin <= 0.35m), and triangulate all N-gons for 100% MikkTSpace tangents.
    """
    _ = cc0_models_dir
    root = bpy.data.objects.new("Modular_Landmark_Kit_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # 1) KeystoneArch (flush against y=0 backing wall, protruding to y=-0.30m)
    bm_arch = bmesh.new()
    for side in (-1.0, 1.0):
        xc = side * 1.15
        _extrude_2d_polygon(bm_arch, [(-0.24, -0.30), (0.24, -0.30), (0.24, 0.0), (-0.24, 0.0)], thickness=0.22, plane="XY", center_offset=(xc, 0.0, 0.11))
        _extrude_2d_polygon(bm_arch, [(-0.19, -0.26), (0.19, -0.26), (0.19, 0.0), (-0.19, 0.0)], thickness=1.42, plane="XY", center_offset=(xc, 0.0, 0.93))
        _extrude_2d_polygon(bm_arch, [(-0.25, -0.31), (0.25, -0.31), (0.25, 0.0), (-0.25, 0.0)], thickness=0.14, plane="XY", center_offset=(xc, 0.0, 1.71))
    n_vous = 9
    z_sp = 1.78
    for k in range(n_vous):
        is_key = k == (n_vous // 2)
        a0 = math.pi * (k / float(n_vous)) + 0.004
        a1 = math.pi * ((k + 1) / float(n_vous)) - 0.004
        ri = 0.96 - (0.025 if is_key else 0.0)
        ro = 1.32 if is_key else 1.24
        dep = 0.30 if is_key else 0.25
        poly = [
            (-math.cos(a0) * ri, z_sp + math.sin(a0) * ri),
            (-math.cos(a1) * ri, z_sp + math.sin(a1) * ri),
            (-math.cos(a1) * ro, z_sp + math.sin(a1) * ro),
            (-math.cos(a0) * ro, z_sp + math.sin(a0) * ro),
        ]
        _extrude_2d_polygon(bm_arch, poly, thickness=dep, plane="XZ", center_offset=(0.0, -dep * 0.5, 0.0))
    arch_obj = new_mesh_obj("Landmark_KeystoneArch", bm_arch)
    arch_obj.parent = root
    apply_hard_surface_stack(arch_obj, bevel_width=0.014, bevel_segments=3, angle_deg=26.0, subsurf_levels=0, sharp_angle_deg=44.0)
    smart_uv_unwrap(arch_obj, island_margin=0.015)

    # 2) RecessedShutterBay (placed at x=+3.6m, flush to y=0 wall)
    bm_bay = bmesh.new()
    bx = 3.6
    _extrude_2d_polygon(bm_bay, [(-0.68, -0.26), (0.68, -0.26), (0.68, 0.0), (-0.68, 0.0)], thickness=0.12, plane="XY", center_offset=(bx, 0.0, 1.15))
    _extrude_2d_polygon(bm_bay, [(-0.64, -0.22), (0.64, -0.22), (0.64, 0.0), (-0.64, 0.0)], thickness=0.14, plane="XY", center_offset=(bx, 0.0, 2.55))
    for side in (-1.0, 1.0):
        _extrude_2d_polygon(bm_bay, [(-0.11, -0.20), (0.11, -0.20), (0.11, 0.0), (-0.11, 0.0)], thickness=1.28, plane="XY", center_offset=(bx + side * 0.52, 0.0, 1.85))
    bay_obj = new_mesh_obj("Landmark_RecessedShutterBay", bm_bay)
    bay_obj.parent = root
    apply_hard_surface_stack(bay_obj, bevel_width=0.010, bevel_segments=3, angle_deg=28.0, subsurf_levels=0, sharp_angle_deg=44.0)
    smart_uv_unwrap(bay_obj, island_margin=0.015)

    # 3) SunCanopyAwning (placed at x=-3.6m, brackets anchored flush at y=0 wall)
    bm_awn = bmesh.new()
    ax = -3.6
    # Sloped canopy roof ribs & fascia bar anchored to wall y=0..y=-0.95
    canopy_profile = [(0.0, 2.58), (-0.92, 2.26), (-0.92, 2.20), (0.0, 2.50)]
    _extrude_2d_polygon(bm_awn, canopy_profile, thickness=2.10, plane="YZ", center_offset=(ax, 0.0, 0.0))
    for side in (-0.92, 0.0, 0.92):
        _extrude_2d_polygon(bm_awn, [(-0.035, -0.05), (0.035, -0.05), (0.035, 0.0), (-0.035, 0.0)], thickness=0.68, plane="XY", center_offset=(ax + side, 0.0, 2.24))
        strut = [(0.0, 1.98), (-0.72, 2.28), (-0.72, 2.23), (0.0, 1.92)]
        _extrude_2d_polygon(bm_awn, strut, thickness=0.045, plane="YZ", center_offset=(ax + side, 0.0, 0.0))
    awn_obj = new_mesh_obj("Landmark_SunCanopyAwning", bm_awn)
    awn_obj.parent = root
    apply_hard_surface_stack(awn_obj, bevel_width=0.006, bevel_segments=3, angle_deg=28.0, subsurf_levels=0, sharp_angle_deg=42.0)
    smart_uv_unwrap(awn_obj, island_margin=0.015)

    def _find_cc0(stems: tuple[str, ...]) -> tuple[Path | None, Path | None, Path | None]:
        if cc0_pbr_dir is None or not cc0_pbr_dir.is_dir():
            return None, None, None
        for st in stems:
            d = next(iter(cc0_pbr_dir.glob(f"{st}*diff*.png")), None) or next(iter(cc0_pbr_dir.glob(f"{st}*diff*.jpg")), None)
            r = next(iter(cc0_pbr_dir.glob(f"{st}*rough*.png")), None) or next(iter(cc0_pbr_dir.glob(f"{st}*rough*.jpg")), None)
            n = next(iter(cc0_pbr_dir.glob(f"{st}*nor_gl*.png")), None) or next(iter(cc0_pbr_dir.glob(f"{st}*nor_gl*.jpg")), None)
            if d or r or n:
                return d, r, n
        return None, None, None

    cc0_diff, cc0_rough, cc0_nor = _find_cc0(("concrete_layers_02", "medieval_blocks_05", "plastered_stone_wall"))
    mp_diff, mp_rough, mp_nor = _find_cc0(("metal_plate", "painted_metal_shutter"))

    stone_baked = bake_cycles_pbr_material(
        arch_obj,
        bake_dir,
        "landmark_stone",
        resolution=bake_res,
        albedo_master=albedo_master,
        cc0_diffuse=cc0_diff,
        cc0_roughness=cc0_rough,
        cc0_normal=cc0_nor,
        base_tint=(0.46, 0.42, 0.36),
        edge_tint=(0.64, 0.59, 0.51),
        metallic_base=0.0,
        roughness_base=0.80,
        bump_strength=0.22,
        ao_grime_strength=0.52,
        tile_scale=2.2,
    )
    stone_mat = arch_obj.data.materials[0]
    stone_mat.name = "Mat_Landmark_Stone"
    bay_obj.data.materials.clear()
    bay_obj.data.materials.append(stone_mat)

    trim_baked = bake_cycles_pbr_material(
        awn_obj,
        bake_dir,
        "landmark_trim_metal",
        resolution=bake_res,
        albedo_master=None,
        cc0_diffuse=mp_diff,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.14, 0.16, 0.19),
        edge_tint=(0.34, 0.36, 0.40),
        metallic_base=0.78,
        roughness_base=0.44,
        bump_strength=0.16,
        ao_grime_strength=0.48,
        tile_scale=2.5,
    )
    trim_mat = awn_obj.data.materials[0]
    trim_mat.name = "Mat_Landmark_TrimMetal"

    audit = audit_modular_landmark_budget(
        root,
        allowed_material_buckets={"Mat_Landmark_Stone", "Mat_Landmark_TrimMetal"},
        max_wall_margin_m=0.35,
        wall_plane_y=0.0,
    )
    bake_audits = [stone_baked["bakeAudit"], trim_baked["bakeAudit"]]
    for ba in bake_audits:
        if not ba["aoNonFlat"]:
            audit["violations"].append(f"flat_ao_bake:{ba['prefix']}")
        if not ba["normalNonFlat"]:
            audit["violations"].append(f"flat_normal_bake:{ba['prefix']}")
    audit["bakeAudits"] = bake_audits
    audit["ok"] = len(audit["violations"]) == 0
    if not audit["ok"]:
        raise RuntimeError(f"MODULAR_LANDMARK_AUDIT_FAILED: {audit['violations']}")
    return root, audit


def bake_vertex_ao_color0(
    ao_floor: float = 0.38,
    samples: int = 16,
    attr_name: str = "Col",
    isolate_by_parent: bool = False,
    ao_distance: float | None = None,
    ground_contact_ao: bool = False,
    spin_symmetric_groups: list[str] | set[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Bake Cycles CPU raytraced contact AO into CORNER FLOAT_COLOR (glTF COLOR_0) at 0 extra DC.

    When isolate_by_parent=True (FPS-LIke R539 shared-origin modular kit pattern), meshes are grouped
    by their immediate parent (or self if unparented) and sibling groups are hidden during each bake
    pass via hide_render/hide_viewport so co-located kit modules do not falsely occlude each other.

    When ground_contact_ao=True (Star-Rush-Reborn R525 vehicle/prop pattern), a temporary z=0
    ground occluder plane is created for non-spinning meshes and removed in finally:. Any object or
    parent matching spin_symmetric_groups (e.g. ['Wheel', 'Rotor']) is automatically isolated and
    baked WITHOUT the ground plane so spinning wheel/rotor spoke AO stays 100% rotationally symmetric.
    """
    if not isinstance(ao_floor, (int, float)) or ao_floor < 0.0 or ao_floor > 0.95:
        raise ValueError(f"ao_floor must be in [0.0, 0.95], got {ao_floor!r}")
    if not isinstance(samples, int) or samples < 4:
        raise ValueError(f"samples must be an int >= 4, got {samples!r}")
    if ao_distance is not None and (not isinstance(ao_distance, (int, float)) or ao_distance <= 0.0):
        raise ValueError(f"ao_distance must be > 0, got {ao_distance!r}")

    spin_tokens = [str(s).strip().lower() for s in (spin_symmetric_groups or []) if str(s).strip()]

    def _is_spin_symmetric(o: bpy.types.Object) -> bool:
        if not spin_tokens:
            return False
        oname = o.name.lower()
        pname = o.parent.name.lower() if o.parent is not None else ""
        return any(tok in oname or (pname and tok in pname) for tok in spin_tokens)

    scene = bpy.context.scene
    prev_samples = scene.cycles.samples
    prev_target = scene.render.bake.target
    scene.cycles.samples = int(samples)
    scene.render.bake.target = "VERTEX_COLORS"
    prev_world = scene.world
    tmp_ao_world = None
    world_auto_created = False
    world_cleaned_up = True
    if scene.world is None:
        # Blender 4.5 read_factory_settings(use_empty=True) leaves scene.world=None,
        # which causes Cycles AO baking to degenerate to flat 1.0 (Star-Rush-Reborn R590/R593).
        tmp_ao_world = bpy.data.worlds.new("_TmpBakeAoWorld")
        tmp_ao_world.use_nodes = True
        scene.world = tmp_ao_world
        world_auto_created = True
        world_cleaned_up = False
    prev_ao_dist = None
    if ao_distance is not None and scene.world is not None and hasattr(scene.world, "light_settings"):
        prev_ao_dist = getattr(scene.world.light_settings, "distance", None)
        try:
            scene.world.light_settings.distance = max(0.05, float(ao_distance))
        except Exception:
            prev_ao_dist = None
    mesh_objs = [o for o in scene.objects if o.type == "MESH"]
    prev_vis = {o: (o.hide_render, o.hide_viewport) for o in mesh_objs}
    mesh_audits: list[dict[str, Any]] = []
    floor_clamped = float(ao_floor)

    groups: dict[str, list[bpy.types.Object]] = {}
    if isolate_by_parent or spin_tokens:
        for obj in mesh_objs:
            if _is_spin_symmetric(obj):
                gkey = f"__spin__:{obj.parent.name if obj.parent is not None else obj.name}"
            elif isolate_by_parent:
                gkey = obj.parent.name if obj.parent is not None else obj.name
            else:
                gkey = "__static_body__"
            groups.setdefault(gkey, []).append(obj)
    else:
        groups["__all__"] = mesh_objs

    ground_plane: bpy.types.Object | None = None
    try:
        if ground_contact_ao:
            bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, 0.0))
            ground_plane = bpy.context.active_object
            ground_plane.name = "_TmpBakeGroundPlane"
            ground_plane.hide_render = False
            ground_plane.hide_viewport = False

        for gkey, group_objs in groups.items():
            is_spin_group = gkey.startswith("__spin__:")
            if isolate_by_parent or spin_tokens:
                gset = set(group_objs)
                for o in mesh_objs:
                    hide = o not in gset
                    o.hide_render = hide
                    o.hide_viewport = hide
            if ground_plane is not None:
                # Rotating wheels/rotors MUST NOT see the z=0 road plane so spoke/barrel AO stays rotationally symmetric
                ground_plane.hide_render = is_spin_group
                ground_plane.hide_viewport = is_spin_group

            for obj in group_objs:
                me = obj.data
                if attr_name in me.color_attributes:
                    me.color_attributes.remove(me.color_attributes[attr_name])
                col_attr = me.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="CORNER")
                me.color_attributes.active_color = col_attr
                me.color_attributes.render_color_index = me.color_attributes.find(attr_name)

                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                bpy.ops.object.bake(type="AO")

                vals: list[float] = []
                for item in col_attr.data:
                    raw_ao = max(0.0, min(1.0, float(item.color[0])))
                    remapped = floor_clamped + (1.0 - floor_clamped) * raw_ao
                    item.color = (remapped, remapped, remapped, 1.0)
                    vals.append(remapped)
                v_min = min(vals) if vals else 1.0
                v_max = max(vals) if vals else 1.0
                v_mean = sum(vals) / max(1, len(vals))
                v_std = math.sqrt(sum((v - v_mean) ** 2 for v in vals) / max(1, len(vals)))
                mesh_audits.append(
                    {
                        "object": obj.name,
                        "group": gkey if (isolate_by_parent or spin_tokens) else None,
                        "spinSymmetric": is_spin_group,
                        "groundPlaneApplied": bool(ground_contact_ao and not is_spin_group),
                        "corners": len(vals),
                        "min": round(v_min, 4),
                        "max": round(v_max, 4),
                        "mean": round(v_mean, 4),
                        "std": round(v_std, 4),
                        "nonFlat": (v_max - v_min) >= 0.02 and v_std >= 0.004,
                    }
                )
    finally:
        if ground_plane is not None:
            try:
                gp_mesh = ground_plane.data
                bpy.data.objects.remove(ground_plane, do_unlink=True)
                if gp_mesh is not None and gp_mesh.users == 0:
                    bpy.data.meshes.remove(gp_mesh)
            except Exception:
                pass
        for o, (hr, hv) in prev_vis.items():
            o.hide_render = hr
            o.hide_viewport = hv
        scene.cycles.samples = prev_samples
        scene.render.bake.target = prev_target
        if prev_ao_dist is not None and scene.world is not None and hasattr(scene.world, "light_settings"):
            try:
                scene.world.light_settings.distance = prev_ao_dist
            except Exception:
                pass
        if tmp_ao_world is not None:
            scene.world = prev_world
            try:
                if tmp_ao_world.users == 0:
                    bpy.data.worlds.remove(tmp_ao_world)
                world_cleaned_up = True
            except Exception:
                world_cleaned_up = False

    non_flat_all = all(m["nonFlat"] for m in mesh_audits) and len(mesh_audits) > 0
    return {
        "ok": non_flat_all,
        "attribute": attr_name,
        "aoFloor": floor_clamped,
        "samples": int(samples),
        "isolateByParent": bool(isolate_by_parent),
        "groundContactAo": bool(ground_contact_ao),
        "spinSymmetricGroups": spin_tokens,
        "aoDistance": float(ao_distance) if ao_distance is not None else None,
        "worldAutoCreated": world_auto_created,
        "worldCleanedUp": world_cleaned_up,
        "groupCount": len(groups),
        "meshes": mesh_audits,
    }


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--template",
        choices=("tactical_carbine", "arch_buttress", "gt_wheel_caliper", "modular_landmark_kit"),
        required=True,
    )
    ap.add_argument("--out-glb", type=Path, required=True)
    ap.add_argument("--bake-dir", type=Path, required=True)
    ap.add_argument("--albedo-master", type=Path, default=None)
    ap.add_argument("--cc0-pbr-dir", type=Path, default=None)
    ap.add_argument("--cc0-models-dir", type=Path, default=None)
    ap.add_argument("--bake-res", type=int, default=2048)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--cpu-only", action="store_true", help="Force Cycles CPU baking to avoid GPU contention.")
    ap.add_argument(
        "--bake-vertex-ao",
        action="store_true",
        help="Also bake Cycles raytraced contact AO into CORNER FLOAT_COLOR (glTF COLOR_0) at [0.38, 1.0].",
    )
    ap.add_argument("--vertex-ao-floor", type=float, default=0.38)
    ap.add_argument(
        "--isolate-vertex-ao-groups",
        action="store_true",
        help="Isolate sibling parent groups via hide_render/hide_viewport during COLOR_0 AO bake (prevents cross-occlusion on shared-origin modular kits).",
    )
    ap.add_argument(
        "--vertex-ao-distance",
        type=float,
        default=None,
        help="Optional Cycles AO ray distance in meters (e.g. 0.65).",
    )
    ap.add_argument(
        "--ground-contact-ao",
        action="store_true",
        help="Add a temporary z=0 ground occluder plane during COLOR_0 AO bake for non-spinning parts (deleted before export).",
    )
    ap.add_argument(
        "--spin-symmetric-groups",
        type=str,
        default="",
        help="Comma-separated object/parent name tokens (e.g. 'Wheel,Rotor') baked isolated & without ground plane for 100%% rotational symmetry.",
    )
    args = ap.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    dev = configure_cycles_device(samples=args.samples, cpu_only=args.cpu_only)
    landmark_audit = None
    if args.template == "tactical_carbine":
        obj = build_tactical_carbine(
            args.bake_dir,
            args.albedo_master,
            args.bake_res,
            cc0_pbr_dir=args.cc0_pbr_dir,
            cc0_models_dir=args.cc0_models_dir,
        )
    elif args.template == "arch_buttress":
        obj = build_arch_buttress(
            args.bake_dir,
            args.albedo_master,
            args.bake_res,
            cc0_pbr_dir=args.cc0_pbr_dir,
            cc0_models_dir=args.cc0_models_dir,
        )
    elif args.template == "modular_landmark_kit":
        obj, landmark_audit = build_modular_landmark_kit(
            args.bake_dir,
            args.albedo_master,
            args.bake_res,
            cc0_pbr_dir=args.cc0_pbr_dir,
            cc0_models_dir=args.cc0_models_dir,
        )
    else:
        obj = build_gt_wheel_caliper(
            args.bake_dir,
            args.albedo_master,
            args.bake_res,
            cc0_pbr_dir=args.cc0_pbr_dir,
            cc0_models_dir=args.cc0_models_dir,
        )

    vertex_ao_audit = None
    if args.bake_vertex_ao:
        spin_groups = [s.strip() for s in args.spin_symmetric_groups.split(",") if s.strip()]
        vertex_ao_audit = bake_vertex_ao_color0(
            ao_floor=args.vertex_ao_floor,
            samples=min(16, args.samples),
            isolate_by_parent=args.isolate_vertex_ao_groups,
            ao_distance=args.vertex_ao_distance,
            ground_contact_ao=args.ground_contact_ao,
            spin_symmetric_groups=spin_groups or None,
        )
        if not vertex_ao_audit["ok"]:
            raise RuntimeError(f"VERTEX_AO_COLOR0_AUDIT_FAILED: {vertex_ao_audit}")

    args.out_glb.parent.mkdir(parents=True, exist_ok=True)
    export_kwargs: dict[str, Any] = {
        "filepath": str(args.out_glb),
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": True,
        "export_normals": True,
        "export_tangents": True,
        "export_image_format": "AUTO",
    }
    if args.bake_vertex_ao:
        export_kwargs["export_vertex_color"] = "ACTIVE"
    bpy.ops.export_scene.gltf(**export_kwargs)
    tri_cnt = sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)
    payload = {
        "template": args.template,
        "device": dev,
        "object": obj.name,
        "triangles": tri_cnt,
        "outGlb": args.out_glb.name,
        "glbBytes": args.out_glb.stat().st_size,
    }
    if landmark_audit is not None:
        payload["landmarkAudit"] = landmark_audit
    if vertex_ao_audit is not None:
        payload["vertexAoAudit"] = vertex_ao_audit
    print("BLENDER45_HARD_SURFACE_OK:" + json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
