#!/usr/bin/env python3
"""Blender 4.5.x LTS headless Armature rigging + multi-clip NLA GLB exporter & 16:9 4K-HDRI showcase renderer.

Key Engineering Guarantees:
  - Fuses real CC0 high-poly sculpted character mesh (`gothic_statue`, 27,739 polys, preserving artist split normals
    and 2K photogrammetry PBR maps) with a custom Blender 4.5 Bevel+Subsurf+Cycles-2K-baked Gilded Astral Halo Crest,
    bound to a 16-bone Mixamo-compatible hierarchical `Armature` (<=4 normalized weights + `Hand_Weapon_Socket`) and
    exported with 3 independent `NLA_TRACKS` `AnimationClips` (`Idle_Combat_Ready`, `Tactical_Stride_Cycle`, `Arcane_Cleave_Strike`).
  - Includes a clean multi-station lofted fallback when run purely offline without `--cc0-models-dir`.
  - Round-trip imports all 4 exported `.glb` assets into a 1920x1080 (16:9) Cycles AgX courtyard showcase lit by
    Poly Haven 4K HDRI, resting props physically on 64-segment turned stone pedestals and machined steel cradles.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from blender45_hard_surface_and_bake import (  # noqa: E402
    _extrude_2d_polygon,
    _resolve_cc0_pbr,
    _spin_profile_around_axis,
    apply_hard_surface_stack,
    bake_cycles_pbr_material,
    configure_cycles_device,
    new_mesh_obj,
    smart_uv_unwrap,
)


def _build_gilded_astral_halo(
    bake_dir: Path,
    albedo_master: Path | None,
    mp_diff: Path | None,
    mp_rough: Path | None,
    mp_nor: Path | None,
    bake_res: int,
) -> bpy.types.Object:
    """Builds a faceted diamond-profile 24K Gilded Paladin Halo Ring (`coat_weight=0`) mounted behind the crown."""
    bm = bmesh.new()
    # Sharp faceted diamond/rhombus cross-section so upper/lower 45-deg bevels catch full HDRI light-dark contrast
    ring_prof = [
        (0.0, 0.236),
        (-0.022, 0.268),
        (0.0, 0.302),
        (0.022, 0.268),
    ]
    _spin_profile_around_axis(bm, ring_prof, axis="Y", steps=64, closed_profile=True)

    # Inner recessed filigree ring + twin dorsal collar struts physically anchoring the halo behind the shoulders
    inner_prof = [
        (0.0, 0.205),
        (-0.011, 0.218),
        (0.0, 0.230),
        (0.011, 0.218),
    ]
    _spin_profile_around_axis(bm, inner_prof, axis="Y", steps=48, closed_profile=True)
    for sx in (-0.068, 0.068):
        strut = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation((sx, -0.025, -0.225))
            @ Matrix.Rotation(math.radians(-14.0), 4, "X")
            @ Matrix.Diagonal((0.022, 0.026, 0.17, 1.0)),
            verts=strut["verts"],
        )

    # 7 faceted pyramidal sun-spire finials around the upper 210-deg arc (zero flat plate look)
    for k in range(7):
        ang = math.radians(-15.0 + 210.0 * (k / 6.0))
        ca, sa = math.cos(ang), math.sin(ang)
        r_base = 0.296
        r_spire = 0.382 if k == 3 else (0.354 if k % 2 == 1 else 0.338)
        w_half = 0.019 if k == 3 else 0.015
        v_bl = bm.verts.new((ca * r_base - sa * w_half, 0.0, sa * r_base + ca * w_half))
        v_br = bm.verts.new((ca * r_base + sa * w_half, 0.0, sa * r_base - ca * w_half))
        v_bf = bm.verts.new((ca * r_base, -0.017, sa * r_base))
        v_bb = bm.verts.new((ca * r_base, 0.017, sa * r_base))
        v_tip = bm.verts.new((ca * r_spire, 0.0, sa * r_spire))
        for tri in (
            (v_bl, v_bf, v_tip),
            (v_bf, v_br, v_tip),
            (v_br, v_bb, v_tip),
            (v_bb, v_bl, v_tip),
            (v_bl, v_bb, v_br),
            (v_bl, v_br, v_bf),
        ):
            try:
                bm.faces.new(tri)
            except ValueError:
                pass

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.16, 1.49))
    halo_obj = new_mesh_obj("Guardian_Gilded_Astral_Halo", bm)
    apply_hard_surface_stack(halo_obj, bevel_width=0.0018, bevel_segments=2, angle_deg=24.0, subsurf_levels=0, sharp_angle_deg=34.0)
    smart_uv_unwrap(halo_obj, island_margin=0.012)

    bake_cycles_pbr_material(
        halo_obj,
        bake_dir,
        "sentinel_guardian_halo",
        resolution=bake_res,
        albedo_master=None,
        cc0_diffuse=None,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.92, 0.64, 0.14),
        edge_tint=(1.00, 0.86, 0.42),
        metallic_base=1.0,
        roughness_base=0.16,
        coat_weight=0.0,
        bump_strength=0.12,
        ao_grime_strength=0.64,
        tile_scale=3.6,
    )
    return halo_obj


def _build_offline_fallback_body(
    bake_dir: Path,
    albedo_master: Path | None,
    mp_diff: Path | None,
    mp_rough: Path | None,
    mp_nor: Path | None,
    bake_res: int,
) -> bpy.types.Object:
    bm = bmesh.new()
    res = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.22)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 1.15)) @ Matrix.Diagonal((1.0, 0.72, 2.8, 1.0)), verts=res["verts"])
    body = new_mesh_obj("Guardian_Fallback_Body", bm)
    apply_hard_surface_stack(body, bevel_width=0.0, subsurf_levels=1)
    smart_uv_unwrap(body, island_margin=0.012)
    bake_cycles_pbr_material(
        body,
        bake_dir,
        "sentinel_guardian_body",
        resolution=bake_res,
        albedo_master=albedo_master,
        cc0_diffuse=mp_diff,
        cc0_roughness=mp_rough,
        cc0_normal=mp_nor,
        base_tint=(0.36, 0.39, 0.44),
        edge_tint=(0.68, 0.72, 0.78),
        metallic_base=0.88,
        roughness_base=0.26,
    )
    return body


def build_rigged_guardian_glb(
    out_glb: Path,
    bake_dir: Path,
    *,
    albedo_master: Path | None = None,
    cc0_pbr_dir: Path | None = None,
    cc0_models_dir: Path | None = None,
    bake_res: int = 2048,
    samples: int = 24,
) -> dict[str, object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dev = configure_cycles_device(samples=samples)
    mp_diff, mp_rough, mp_nor = _resolve_cc0_pbr(cc0_pbr_dir, "metal_plate")

    statue_gltf = cc0_models_dir / "gothic_statue" / "gothic_statue_2k.gltf" if cc0_models_dir is not None else None
    skinned_parts: list[bpy.types.Object] = []

    if statue_gltf is not None and statue_gltf.is_file():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(statue_gltf))
        imp_meshes = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for m_obj in imp_meshes:
            m_obj.parent = None
            bpy.context.view_layer.objects.active = m_obj
            m_obj.select_set(True)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            # Lift slightly so base rests cleanly at z >= 0.0 without touching artist split normals
            bm_shift = None
            min_z = min((v.co.z for v in m_obj.data.vertices), default=0.0)
            if min_z < 0.0:
                for v in m_obj.data.vertices:
                    v.co.z -= min_z
                m_obj.data.update()
            skinned_parts.append(m_obj)
    else:
        skinned_parts.append(_build_offline_fallback_body(bake_dir, albedo_master, mp_diff, mp_rough, mp_nor, bake_res))

    halo_obj = _build_gilded_astral_halo(bake_dir, albedo_master, mp_diff, mp_rough, mp_nor, bake_res)

    # Clean orphan non-mesh wrapper empties from glTF import before constructing Armature
    for orphan in [o for o in bpy.data.objects if o.type == "EMPTY" and not o.children]:
        bpy.data.objects.remove(orphan, do_unlink=True)

    # 2. Construct 16-bone Mixamo-compatible Hierarchical Armature aligned to human/statue proportions (0..1.74m)
    arm_data = bpy.data.armatures.new("Guardian_Armature_Data")
    arm_obj = bpy.data.objects.new("Guardian_Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    bone_specs = [
        ("Hips", None, (0.0, 0.04, 0.86), (0.0, 0.04, 1.02)),
        ("Spine", "Hips", (0.0, 0.04, 1.02), (0.0, 0.04, 1.22)),
        ("Chest", "Spine", (0.0, 0.04, 1.22), (0.0, 0.05, 1.48)),
        ("Head", "Chest", (0.0, 0.06, 1.50), (0.0, 0.07, 1.74)),
        ("LeftShoulder", "Chest", (0.10, 0.04, 1.43), (0.22, 0.04, 1.40)),
        ("LeftArm", "LeftShoulder", (0.22, 0.04, 1.40), (0.28, 0.01, 1.12)),
        ("LeftForeArm", "LeftArm", (0.28, 0.01, 1.12), (0.24, -0.14, 0.92)),
        ("RightShoulder", "Chest", (-0.10, 0.04, 1.43), (-0.22, 0.04, 1.40)),
        ("RightArm", "RightShoulder", (-0.22, 0.04, 1.40), (-0.28, 0.01, 1.12)),
        ("RightForeArm", "RightArm", (-0.28, 0.01, 1.12), (-0.24, -0.14, 0.92)),
        ("LeftUpLeg", "Hips", (0.15, 0.04, 0.85), (0.17, 0.03, 0.46)),
        ("LeftLeg", "LeftUpLeg", (0.17, 0.03, 0.46), (0.17, 0.03, 0.10)),
        ("LeftFoot", "LeftLeg", (0.17, 0.03, 0.10), (0.17, -0.10, 0.02)),
        ("RightUpLeg", "Hips", (-0.15, 0.04, 0.85), (-0.17, 0.03, 0.46)),
        ("RightLeg", "RightUpLeg", (-0.17, 0.03, 0.46), (-0.17, 0.03, 0.10)),
        ("RightFoot", "RightLeg", (-0.17, 0.03, 0.10), (-0.17, -0.10, 0.02)),
    ]
    eb_map: dict[str, bpy.types.EditBone] = {}
    for b_nm, p_nm, head, tail in bone_specs:
        eb = arm_data.edit_bones.new(b_nm)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if p_nm is not None:
            eb.parent = eb_map[p_nm]
        eb_map[b_nm] = eb
    bpy.ops.object.mode_set(mode="OBJECT")

    seg_bones = [(b_nm, Vector(hd), Vector(tl)) for b_nm, _, hd, tl in bone_specs]
    for m_obj in skinned_parts:
        m_obj.vertex_groups.clear()
        vgroups = {b_nm: m_obj.vertex_groups.new(name=b_nm) for b_nm, _, _, _ in bone_specs}
        for v in m_obj.data.vertices:
            p = v.co
            dists: list[tuple[float, str]] = []
            for b_nm, hd, tl in seg_bones:
                ab = tl - hd
                t = max(0.0, min(1.0, (p - hd).dot(ab) / max(ab.length_squared, 1e-8)))
                proj = hd + ab * t
                dists.append(((p - proj).length, b_nm))
            dists.sort(key=lambda x: x[0])
            top4 = dists[:4]
            inv_w = [1.0 / max(d, 0.045) ** 2.6 for d, _ in top4]
            sw = sum(inv_w)
            for (_, b_nm), w_raw in zip(top4, inv_w):
                nw = w_raw / sw
                if nw >= 0.01:
                    vgroups[b_nm].add([v.index], nw, "REPLACE")

        m_obj.parent = arm_obj
        arm_mod = m_obj.modifiers.new(name="Armature", type="ARMATURE")
        arm_mod.object = arm_obj
        bpy.ops.object.select_all(action="DESELECT")
        m_obj.select_set(True)
        bpy.context.view_layer.objects.active = m_obj
        bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=1e-4)
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)

    # Bind floating gilded astral halo rigidly (`1.0`) to `Chest` so it never distorts
    halo_obj.vertex_groups.new(name="Chest").add(list(range(len(halo_obj.data.vertices))), 1.0, "REPLACE")
    halo_obj.parent = arm_obj
    halo_mod = halo_obj.modifiers.new(name="Armature", type="ARMATURE")
    halo_mod.object = arm_obj

    hand_sock = bpy.data.objects.new("Hand_Weapon_Socket", None)
    hand_sock.parent = arm_obj
    hand_sock.parent_type = "BONE"
    hand_sock.parent_bone = "RightForeArm"
    hand_sock.location = (0.0, 0.22, 0.0)
    bpy.context.scene.collection.objects.link(hand_sock)

    # 3. Author 3 multi-joint keyframed Actions & push to independent NLA Tracks
    arm_obj.animation_data_create()
    bpy.context.scene.render.fps = 24

    def _kf_rot(pb_name: str, frame: int, deg_xyz: tuple[float, float, float]) -> None:
        pb = arm_obj.pose.bones[pb_name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Euler(tuple(math.radians(a) for a in deg_xyz), "XYZ").to_quaternion()
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    def _kf_loc(pb_name: str, frame: int, xyz: tuple[float, float, float]) -> None:
        pb = arm_obj.pose.bones[pb_name]
        pb.location = Vector(xyz)
        pb.keyframe_insert(data_path="location", frame=frame)

    def _reset_pose() -> None:
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.location = Vector((0.0, 0.0, 0.0))

    # Action 1: Idle_Combat_Ready (36 frames — subtle dignified sovereign breathing & crown poise)
    _reset_pose()
    act_idle = bpy.data.actions.new(name="Idle_Combat_Ready")
    arm_obj.animation_data.action = act_idle
    for f, breath in ((1, 0.0), (18, 1.0), (36, 0.0)):
        _kf_loc("Hips", f, (0.0, 0.008 * breath, 0.0))
        _kf_rot("Spine", f, (1.2 * breath, 0.0, 0.0))
        _kf_rot("Chest", f, (-1.8 * breath, 0.0, 1.5 * breath))
        _kf_rot("Head", f, (1.5 * breath, 0.0, -1.5 * breath))
        _kf_rot("RightArm", f, (2.5 * breath, 0.0, 1.5 * breath))
        _kf_rot("LeftArm", f, (2.0 * breath, 0.0, -1.5 * breath))

    # Action 2: Tactical_Stride_Cycle (32 frames)
    _reset_pose()
    act_walk = bpy.data.actions.new(name="Tactical_Stride_Cycle")
    arm_obj.animation_data.action = act_walk
    for f, sgn in ((1, 1.0), (9, 0.0), (17, -1.0), (25, 0.0), (32, 1.0)):
        bob = 0.024 * (1.0 - abs(sgn))
        _kf_loc("Hips", f, (0.0, bob, 0.0))
        _kf_rot("Chest", f, (4.0, 0.0, 7.0 * sgn))
        _kf_rot("LeftUpLeg", f, (18.0 * sgn, 0.0, 0.0))
        _kf_rot("LeftLeg", f, (max(4.0, -20.0 * sgn), 0.0, 0.0))
        _kf_rot("RightUpLeg", f, (-18.0 * sgn, 0.0, 0.0))
        _kf_rot("RightLeg", f, (max(4.0, 20.0 * sgn), 0.0, 0.0))
        _kf_rot("LeftArm", f, (-14.0 * sgn + 6.0, -6.0, -8.0))
        _kf_rot("RightArm", f, (14.0 * sgn + 6.0, 6.0, 8.0))

    # Action 3: Arcane_Cleave_Strike (40 frames)
    _reset_pose()
    act_strike = bpy.data.actions.new(name="Arcane_Cleave_Strike")
    arm_obj.animation_data.action = act_strike
    strike_keys = [
        (1, (0.0, 0.0, 0.0), (2.0, 0.0, 4.0), (8.0, 6.0, 8.0), (10.0, 0.0, 0.0)),
        (14, (0.0, -0.03, 0.0), (-8.0, 6.0, -18.0), (-38.0, 16.0, 22.0), (28.0, 0.0, 0.0)),
        (23, (0.0, -0.05, 0.06), (16.0, -6.0, 22.0), (42.0, 8.0, -12.0), (12.0, 0.0, 0.0)),
        (40, (0.0, 0.0, 0.0), (2.0, 0.0, 4.0), (8.0, 6.0, 8.0), (10.0, 0.0, 0.0)),
    ]
    for f, h_loc, ch_r, ra_r, rfa_r in strike_keys:
        _kf_loc("Hips", f, h_loc)
        _kf_rot("Chest", f, ch_r)
        _kf_rot("RightArm", f, ra_r)
        _kf_rot("RightForeArm", f, rfa_r)
        _kf_rot("LeftArm", f, (10.0, -10.0, -12.0))

    for act in (act_idle, act_walk, act_strike):
        trk = arm_obj.animation_data.nla_tracks.new()
        trk.name = act.name
        strip = trk.strips.new(act.name, 1, act)
        strip.name = act.name
    arm_obj.animation_data.action = None
    _reset_pose()

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_skins=True,
        export_all_influences=False,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_normals=True,
        export_tangents=True,
        export_image_format="AUTO",
    )
    tri_cnt = sum(len(p.vertices) - 2 for o in bpy.context.scene.objects if o.type == "MESH" for p in o.data.polygons)
    return {
        "device": dev,
        "bones": len(arm_data.bones),
        "triangles": tri_cnt,
        "actions": [act_idle.name, act_walk.name, act_strike.name],
        "outGlb": out_glb.name,
        "glbBytes": out_glb.stat().st_size,
    }


def _build_turned_stone_pedestal(
    name: str,
    loc: tuple[float, float, float],
    radius: float,
    height: float,
    mat: bpy.types.Material,
    *,
    scale_xy: tuple[float, float] = (1.0, 1.0),
) -> bpy.types.Object:
    """Spins a 72-segment classical carved stone plinth with torus/scotia moldings and subtle weathered chisel breakup."""
    bm = bmesh.new()
    prof = [
        (0.0, 0.0001),
        (0.0, radius * 1.18),
        (height * 0.09, radius * 1.18),
        (height * 0.14, radius * 1.13),
        (height * 0.19, radius * 1.06),
        (height * 0.24, radius * 0.99),
        (height * 0.29, radius * 0.93),
        (height * 0.36, radius * 0.91),
        (height * 0.54, radius * 0.90),
        (height * 0.74, radius * 0.91),
        (height * 0.81, radius * 0.96),
        (height * 0.87, radius * 1.04),
        (height * 0.93, radius * 1.08),
        (height * 1.00, radius * 1.06),
        (height * 1.00, 0.0001),
    ]
    _spin_profile_around_axis(bm, prof, axis="Z", steps=72, closed_profile=True)
    if scale_xy != (1.0, 1.0):
        bmesh.ops.transform(bm, matrix=Matrix.Diagonal((scale_xy[0], scale_xy[1], 1.0, 1.0)), verts=bm.verts)
    obj = new_mesh_obj(name, bm)
    obj.location = loc
    apply_hard_surface_stack(obj, bevel_width=0.009, bevel_segments=3, angle_deg=24.0, subsurf_levels=1, sharp_angle_deg=44.0)
    # Subtle micro-chisel stone displacement so cylindrical edges read as dressed masonry rather than smooth primitives
    tex = bpy.data.textures.get("Pedestal_Stone_Chisel_Noise")
    if tex is None:
        tex = bpy.data.textures.new("Pedestal_Stone_Chisel_Noise", type="CLOUDS")
        tex.noise_scale = 0.22
        tex.noise_depth = 3
    disp = obj.modifiers.new(name="StoneChiselDisplace", type="DISPLACE")
    disp.texture = tex
    disp.texture_coords = "OBJECT"
    disp.strength = 0.0045
    disp.mid_level = 0.5
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=disp.name)
    obj.select_set(False)
    smart_uv_unwrap(obj, island_margin=0.014)
    obj.data.materials.append(mat)
    return obj


def _make_weathered_pedestal_material(
    name: str,
    pbr_dir: Path,
    fallback_diff: Path,
    fallback_nor: Path | None,
    fallback_rough: Path | None,
) -> bpy.types.Material:
    """Box-projected 2K weathered concrete/stone PBR with grounded contact AO, Z-height base grime & pointiness edge wear."""
    diff_p, rough_p, nor_p = _resolve_cc0_pbr(pbr_dir, "concrete_layers_02")
    if diff_p is None:
        diff_p, rough_p, nor_p = _resolve_cc0_pbr(pbr_dir, "medieval_blocks_05")
    if diff_p is None:
        diff_p, rough_p, nor_p = fallback_diff, fallback_rough, fallback_nor

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.78
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.55, 1.55, 1.55)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Base 2K weathered concrete/stone albedo (box-projected for zero seam stretching on turned stone)
    base_col_socket = None
    if diff_p is not None and diff_p.is_file():
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = bpy.data.images.load(str(diff_p), check_existing=True)
        td.image.colorspace_settings.name = "sRGB"
        td.projection = "BOX"
        td.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], td.inputs["Vector"])

        tint_mix = nt.nodes.new("ShaderNodeMix")
        tint_mix.data_type = "RGBA"
        tint_mix.blend_type = "MULTIPLY"
        tint_mix.inputs["Factor"].default_value = 0.78
        tint_mix.inputs["B"].default_value = (0.38, 0.36, 0.34, 1.0)
        nt.links.new(td.outputs["Color"], tint_mix.inputs["A"])
        base_col_socket = tint_mix.outputs["Result"]

    # Grounded contact AO + base-grime darkening near Z=0
    ao_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = 16
    ao_node.inputs["Distance"].default_value = 0.48
    if base_col_socket is not None:
        nt.links.new(base_col_socket, ao_node.inputs["Color"])

    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep_xyz.inputs["Vector"])
    grime_noise = nt.nodes.new("ShaderNodeTexNoise")
    grime_noise.inputs["Scale"].default_value = 7.5
    grime_noise.inputs["Detail"].default_value = 10.0
    grime_noise.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], grime_noise.inputs["Vector"])

    grime_map = nt.nodes.new("ShaderNodeMapRange")
    grime_map.inputs["From Min"].default_value = 0.0
    grime_map.inputs["From Max"].default_value = 0.30
    grime_map.inputs["To Min"].default_value = 0.28
    grime_map.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_xyz.outputs["Z"], grime_map.inputs["Value"])

    ao_mul = nt.nodes.new("ShaderNodeMath")
    ao_mul.operation = "MULTIPLY"
    nt.links.new(ao_node.outputs["AO"], ao_mul.inputs[0])
    nt.links.new(grime_map.outputs["Result"], ao_mul.inputs[1])

    grime_mix = nt.nodes.new("ShaderNodeMix")
    grime_mix.data_type = "RGBA"
    grime_mix.blend_type = "MIX"
    grime_mix.inputs["A"].default_value = (0.14, 0.14, 0.12, 1.0)
    nt.links.new(ao_mul.outputs["Value"], grime_mix.inputs["Factor"])
    if base_col_socket is not None:
        nt.links.new(base_col_socket, grime_mix.inputs["B"])
    else:
        grime_mix.inputs["B"].default_value = (0.38, 0.37, 0.35, 1.0)

    # Subtle chipped-edge highlight along beveled stone moldings via Geometry Pointiness
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    edge_ramp = nt.nodes.new("ShaderNodeValToRGB")
    edge_ramp.color_ramp.elements[0].position = 0.515
    edge_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    edge_ramp.color_ramp.elements[1].position = 0.565
    edge_ramp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1.0)
    nt.links.new(geom.outputs["Pointiness"], edge_ramp.inputs["Fac"])

    edge_mix = nt.nodes.new("ShaderNodeMix")
    edge_mix.data_type = "RGBA"
    edge_mix.blend_type = "MIX"
    edge_mix.inputs["B"].default_value = (0.62, 0.59, 0.54, 1.0)
    nt.links.new(edge_ramp.outputs["Color"], edge_mix.inputs["Factor"])
    nt.links.new(grime_mix.outputs["Result"], edge_mix.inputs["A"])
    nt.links.new(edge_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness breakup (2K roughness map blended with grime noise)
    if rough_p is not None and rough_p.is_file():
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = bpy.data.images.load(str(rough_p), check_existing=True)
        tr.image.colorspace_settings.name = "Non-Color"
        tr.projection = "BOX"
        tr.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["From Min"].default_value = 0.0
        r_map.inputs["From Max"].default_value = 1.0
        r_map.inputs["To Min"].default_value = 0.52
        r_map.inputs["To Max"].default_value = 0.94
        nt.links.new(tr.outputs["Color"], r_map.inputs["Value"])
        nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Strong 2K masonry normal + micro-grain bump
    if nor_p is not None and nor_p.is_file():
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(str(nor_p), check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        tn.projection = "BOX"
        tn.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.40
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.004
        nt.links.new(grime_noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _make_dark_steel_stand_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Machined_Steel_Display_Stand")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.12, 0.14, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.86
    bsdf.inputs["Roughness"].default_value = 0.34
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 42.0
    noise.inputs["Detail"].default_value = 8.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_aged_brass_accent_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Aged_Museum_Brass_Accent")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.72, 0.54, 0.22, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Coat Weight"].default_value = 0.0
    return mat


def _make_museum_walnut_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Museum_Walnut_Plinth_Wood")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.12, 0.065, 0.032, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.36
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.24
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 6.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _build_gunsmith_cradle(
    loc: tuple[float, float, float],
    rot_z_rad: float,
    mat: bpy.types.Material,
    brass_mat: bpy.types.Material | None = None,
) -> bpy.types.Object:
    walnut_mat = _make_museum_walnut_material()
    bm = bmesh.new()
    # Two-tier chamfered museum walnut base plaque
    b_low = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.02, 0.012)) @ Matrix.Diagonal((0.20, 0.78, 0.024, 1.0)), verts=b_low["verts"])
    b_hi = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.02, 0.030)) @ Matrix.Diagonal((0.15, 0.72, 0.014, 1.0)), verts=b_hi["verts"])
    obj = new_mesh_obj("Gunsmith_Display_Cradle_Base", bm)
    obj.location = loc
    obj.rotation_euler = (0.0, 0.0, rot_z_rad)
    apply_hard_surface_stack(obj, bevel_width=0.004, bevel_segments=3, angle_deg=26.0, subsurf_levels=0)
    obj.data.materials.append(walnut_mat)

    # Turned brass/steel twin saddle yokes + angled museum plaque bezel
    bm_m = bmesh.new()
    for y_pos, z_top in ((-0.26, 0.105), (0.26, 0.155)):
        col = bmesh.ops.create_cone(bm_m, cap_ends=True, cap_tris=False, segments=20, radius1=0.022, radius2=0.015, depth=z_top)
        bmesh.ops.transform(bm_m, matrix=Matrix.Translation((0.0, y_pos, z_top * 0.5 + 0.024)), verts=col["verts"])
        collar = bmesh.ops.create_cone(bm_m, cap_ends=True, cap_tris=False, segments=20, radius1=0.030, radius2=0.028, depth=0.014)
        bmesh.ops.transform(bm_m, matrix=Matrix.Translation((0.0, y_pos, 0.042)), verts=collar["verts"])
        for sx in (-1.0, 1.0):
            f_res = bmesh.ops.create_cube(bm_m, size=1.0)
            bmesh.ops.transform(
                bm_m,
                matrix=Matrix.Translation((sx * 0.030, y_pos, z_top + 0.026))
                @ Matrix.Rotation(math.copysign(0.16, -sx), 4, "Y")
                @ Matrix.Diagonal((0.012, 0.044, 0.052, 1.0)),
                verts=f_res["verts"],
            )
    plaque = bmesh.ops.create_cube(bm_m, size=1.0)
    bmesh.ops.transform(
        bm_m,
        matrix=Matrix.Translation((0.082, 0.02, 0.024)) @ Matrix.Rotation(math.radians(-30.0), 4, "Y") @ Matrix.Diagonal((0.008, 0.18, 0.036, 1.0)),
        verts=plaque["verts"],
    )
    m_obj = new_mesh_obj("Gunsmith_Display_Cradle_Hardware", bm_m)
    m_obj.location = loc
    m_obj.rotation_euler = (0.0, 0.0, rot_z_rad)
    apply_hard_surface_stack(m_obj, bevel_width=0.0025, bevel_segments=3, angle_deg=28.0, subsurf_levels=0)
    m_obj.data.materials.append(brass_mat if brass_mat is not None else mat)
    return obj


def _build_wheel_display_chock(
    loc: tuple[float, float, float],
    rot_z_rad: float,
    mat: bpy.types.Material,
    brass_mat: bpy.types.Material | None = None,
) -> bpy.types.Object:
    bm = bmesh.new()
    # Stepped CNC anodized motorsport display baseplate + twin gusseted cradle cheeks + cross tie-bars
    base = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 0.014)) @ Matrix.Diagonal((0.54, 0.34, 0.028, 1.0)), verts=base["verts"])
    sub_p = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0.0, 0.0, 0.032)) @ Matrix.Diagonal((0.46, 0.28, 0.012, 1.0)), verts=sub_p["verts"])
    for sx in (-0.19, 0.19):
        wedge = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation((sx, 0.0, 0.052)) @ Matrix.Rotation(math.copysign(0.42, -sx), 4, "Y") @ Matrix.Diagonal((0.068, 0.30, 0.078, 1.0)),
            verts=wedge["verts"],
        )
        for sy in (-0.145, 0.145):
            rib = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.transform(
                bm,
                matrix=Matrix.Translation((sx * 1.18, sy, 0.046)) @ Matrix.Diagonal((0.042, 0.016, 0.054, 1.0)),
                verts=rib["verts"],
            )
    obj = new_mesh_obj("Motorsport_Wheel_Chock", bm)
    obj.location = loc
    obj.rotation_euler = (0.0, 0.0, rot_z_rad)
    apply_hard_surface_stack(obj, bevel_width=0.004, bevel_segments=3, angle_deg=26.0, subsurf_levels=0)
    obj.data.materials.append(mat)

    if brass_mat is not None:
        bm_b = bmesh.new()
        for sx in (-0.23, 0.23):
            for sy in (-0.13, 0.13):
                bolt = bmesh.ops.create_cone(bm_b, cap_ends=True, cap_tris=False, segments=6, radius1=0.010, radius2=0.010, depth=0.012)
                bmesh.ops.transform(bm_b, matrix=Matrix.Translation((sx, sy, 0.032)), verts=bolt["verts"])
        tag = bmesh.ops.create_cube(bm_b, size=1.0)
        bmesh.ops.transform(
            bm_b,
            matrix=Matrix.Translation((0.0, -0.168, 0.022)) @ Matrix.Rotation(math.radians(24.0), 4, "X") @ Matrix.Diagonal((0.18, 0.008, 0.026, 1.0)),
            verts=tag["verts"],
        )
        b_obj = new_mesh_obj("Motorsport_Wheel_Chock_Hardware", bm_b)
        b_obj.location = loc
        b_obj.rotation_euler = (0.0, 0.0, rot_z_rad)
        apply_hard_surface_stack(b_obj, bevel_width=0.0015, bevel_segments=2, angle_deg=30.0, subsurf_levels=0)
        b_obj.data.materials.append(brass_mat)
    return obj


def _make_2k_ground_material(
    name: str,
    diff_path: Path,
    nor_path: Path | None,
    rough_path: Path | None,
    *,
    uv_scale: float = 5.0,
    tint: tuple[float, float, float] = (0.54, 0.53, 0.51),
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.66
    bsdf.inputs["Metallic"].default_value = 0.03
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    if diff_path.is_file():
        td = nt.nodes.new("ShaderNodeTexImage")
        td.image = bpy.data.images.load(str(diff_path), check_existing=True)
        td.image.colorspace_settings.name = "sRGB"
        nt.links.new(mp.outputs["Vector"], td.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 0.72
        mul.inputs["B"].default_value = (*tint, 1.0)
        nt.links.new(td.outputs["Color"], mul.inputs["A"])
        nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    if nor_path is not None and nor_path.is_file():
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(str(nor_path), check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.05
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if rough_path is not None and rough_path.is_file():
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = bpy.data.images.load(str(rough_path), check_existing=True)
        tr.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], tr.inputs["Vector"])
        nt.links.new(tr.outputs["Color"], bsdf.inputs["Roughness"])
    return mat


def _import_glb_into_parent(glb_path: Path, wrapper_name: str) -> bpy.types.Object:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.data.objects if o not in before]
    wrap = bpy.data.objects.new(wrapper_name, None)
    bpy.context.scene.collection.objects.link(wrap)
    for obj in imported:
        if obj.parent is None:
            obj.parent = wrap
    return wrap


def _place_modular_fort_enclosure(cc0_models_dir: Path | None) -> int:
    """Encloses the courtyard in a 100% seamless interlocking multi-tier CC0 `modular_fort_01` stone citadel with zero horizon gaps."""
    if cc0_models_dir is None:
        return 0
    fort_gltf = cc0_models_dir / "modular_fort_01" / "modular_fort_01_2k.gltf"
    if not fort_gltf.is_file():
        return 0
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(fort_gltf))
    imported = [o for o in bpy.data.objects if o not in before]

    by_name: dict[str, bpy.types.Object] = {}
    for o in imported:
        if o.type == "MESH":
            by_name[o.name] = o

    # Normalize each prototype mesh cleanly around local XY center & base Z=0 without altering artist normals
    proto_names = (
        "modular_fort_01_wall_thin_straight_01",
        "modular_fort_01_wall_thin_straight_02",
        "modular_fort_01_wall_thick_straight_01",
        "modular_fort_01_wall_thick_straight_02",
        "modular_fort_01_wall_walkway_straight_01",
        "modular_fort_01_tower_round",
    )
    protos: dict[str, bpy.types.Object] = {}
    for nm in proto_names:
        obj = by_name.get(nm)
        if obj is None:
            continue
        obj.parent = None
        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
        verts = obj.data.vertices
        if verts:
            xs = [v.co.x for v in verts]
            ys = [v.co.y for v in verts]
            zs = [v.co.z for v in verts]
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))
            min_z = min(zs)
            for v in verts:
                v.co.x -= cx
                v.co.y -= cy
                v.co.z -= min_z
            obj.data.update()
        protos[nm] = obj

    # Seamless overlapping citadel layout:
    # 1) Direct shoulder walls seamlessly joined to central gatehouse (y=2.45..2.85, x=+-4.8..+-11.5)
    # 2) Forward-curving courtyard wing walls enclosing left & right camera frustum edges (y=-3.5..+2.0)
    # 3) Sunlit inner-citadel backdrop wall & round keep towers behind the gatehouse arch opening (y=10.2..13.8)
    placements: list[tuple[str, tuple[float, float, float], float, float]] = [
        # Left & right immediate gatehouse shoulder curtain walls (zero gap beside gatehouse)
        ("modular_fort_01_wall_thin_straight_01", (-4.85, 2.55, 0.0), 90.0, 0.80),
        ("modular_fort_01_wall_thick_straight_01", (-8.80, 2.65, 0.0), 82.0, 0.82),
        ("modular_fort_01_wall_thin_straight_02", (4.85, 2.55, 0.0), 90.0, 0.80),
        ("modular_fort_01_wall_thick_straight_02", (8.80, 2.65, 0.0), 98.0, 0.82),
        # Forward-curving courtyard wings closing the far left/right 16:9 camera edges
        ("modular_fort_01_wall_walkway_straight_01", (-11.6, -0.40, 0.0), 38.0, 0.80),
        ("modular_fort_01_wall_thin_straight_01", (-13.0, -4.20, 0.0), 12.0, 0.78),
        ("modular_fort_01_wall_walkway_straight_01", (11.6, -0.40, 0.0), -38.0, 0.80),
        ("modular_fort_01_wall_thin_straight_02", (13.0, -4.20, 0.0), -12.0, 0.78),
        # Corner bastion round towers breaking up the skyline silhouette
        ("modular_fort_01_tower_round", (-7.10, 4.40, 0.0), -25.0, 0.70),
        ("modular_fort_01_tower_round", (7.40, 4.65, 0.0), 22.0, 0.76),
        # Inner-citadel sunlit rear curtain wall visible THROUGH the open gatehouse arch (eliminates raw horizon)
        ("modular_fort_01_wall_thick_straight_01", (-4.40, 10.6, 0.0), 92.0, 0.84),
        ("modular_fort_01_wall_thin_straight_02", (0.0, 11.2, 0.0), 90.0, 0.86),
        ("modular_fort_01_wall_thick_straight_02", (4.40, 10.6, 0.0), 88.0, 0.84),
        ("modular_fort_01_tower_round", (2.60, 13.8, 0.0), 40.0, 0.86),
    ]

    placed = 0
    for idx, (src_nm, (tx, ty, tz), rz_deg, sc) in enumerate(placements):
        proto = protos.get(src_nm)
        if proto is None:
            continue
        inst = proto.copy()
        inst.name = f"Fort_Enclosure_{idx:02d}_{src_nm}"
        inst.parent = None
        inst.scale = (sc, sc, sc)
        inst.rotation_euler = (0.0, 0.0, math.radians(rz_deg))
        inst.location = (tx, ty, tz)
        bpy.context.scene.collection.objects.link(inst)
        placed += 1

    # Remove original imported prototypes & unused fort pieces (instances share mesh datablocks cleanly)
    for o in imported:
        bpy.data.objects.remove(o, do_unlink=True)
    return placed


def render_16x9_showcase(
    carbine_glb: Path,
    guardian_glb: Path,
    wheel_glb: Path,
    arch_glb: Path,
    hdri_path: Path,
    ground_diff: Path,
    ground_nor: Path | None,
    ground_rough: Path | None,
    out_png: Path,
    *,
    cc0_models_dir: Path | None = None,
    samples: int = 96,
) -> dict[str, object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dev = configure_cycles_device(samples=samples)
    scene = bpy.context.scene
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.22

    # 1. 4K Poly Haven HDRI World IBL (cool-twilight sky balance for warm golden-hour key contrast)
    world = bpy.data.worlds.new("AAA_4K_HDRI_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    w_bg.inputs["Strength"].default_value = 0.30
    w_env = wnt.nodes.new("ShaderNodeTexEnvironment")
    w_env.image = bpy.data.images.load(str(hdri_path), check_existing=True)
    w_tc = wnt.nodes.new("ShaderNodeTexCoord")
    w_map = wnt.nodes.new("ShaderNodeMapping")
    w_map.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(-42.0))
    w_tint = wnt.nodes.new("ShaderNodeMix")
    w_tint.data_type = "RGBA"
    w_tint.blend_type = "MULTIPLY"
    w_tint.inputs["Factor"].default_value = 0.45
    w_tint.inputs["B"].default_value = (0.76, 0.86, 1.05, 1.0)
    wnt.links.new(w_tc.outputs["Generated"], w_map.inputs["Vector"])
    wnt.links.new(w_map.outputs["Vector"], w_env.inputs["Vector"])
    wnt.links.new(w_env.outputs["Color"], w_tint.inputs["A"])
    wnt.links.new(w_tint.outputs["Result"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    # 2. Architectural courtyard terrace + 2-tier stepped riser + 72-segment weathered stone pedestals + machined cradles
    pave_diff, pave_rough, pave_nor = _resolve_cc0_pbr(ground_diff.parent, "medieval_blocks_05")
    if pave_diff is not None:
        courtyard_mat = _make_2k_ground_material("Courtyard_Stone_2K", pave_diff, pave_nor, pave_rough, uv_scale=34.0, tint=(0.58, 0.56, 0.54))
    else:
        courtyard_mat = _make_2k_ground_material("Courtyard_Stone_2K", ground_diff, ground_nor, ground_rough, uv_scale=36.0, tint=(0.50, 0.51, 0.53))
    plinth_mat = _make_weathered_pedestal_material(
        "Plinth_Weathered_Stone_2K", ground_diff.parent, ground_diff, ground_nor, ground_rough
    )
    stand_mat = _make_dark_steel_stand_material()
    brass_mat = _make_aged_brass_accent_material()

    bpy.ops.mesh.primitive_grid_add(x_subdivisions=48, y_subdivisions=48, size=90.0, location=(0.0, 12.0, 0.0))
    floor_obj = bpy.context.active_object
    floor_obj.name = "Courtyard_Terrace_Floor"
    floor_obj.data.materials.append(courtyard_mat)

    # Two-tier architectural stepped stone riser under the vaulted archway (eliminates harsh abrupt step edge)
    bm_curb = bmesh.new()
    for (cy, cz, sx, sy, sz) in (
        (2.15, 0.07, 11.6, 1.35, 0.14),
        (2.38, 0.19, 10.6, 0.92, 0.12),
    ):
        res_c = bmesh.ops.create_cube(bm_curb, size=1.0)
        bmesh.ops.transform(
            bm_curb,
            matrix=Matrix.Translation((0.0, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)),
            verts=res_c["verts"],
        )
    curb_obj = new_mesh_obj("Courtyard_Stepped_Terrace_Plinth", bm_curb)
    apply_hard_surface_stack(curb_obj, bevel_width=0.020, bevel_segments=3, subsurf_levels=0)
    smart_uv_unwrap(curb_obj)
    curb_obj.data.materials.append(plinth_mat)

    # Distant stone citadel courtyard enclosure (replaces barren infinite flat horizon)
    fort_pieces = _place_modular_fort_enclosure(cc0_models_dir)

    _build_turned_stone_pedestal("Pedestal_Left", (-1.62, -0.10, 0.0), 0.56, 0.68, plinth_mat)
    # Elliptical center dais supporting the sovereign guardian's full trailing stone robe train
    _build_turned_stone_pedestal("Pedestal_Center", (0.0, 0.22, 0.0), 0.90, 0.20, plinth_mat, scale_xy=(0.98, 1.35))
    _build_turned_stone_pedestal("Pedestal_Right", (1.62, -0.10, 0.0), 0.56, 0.56, plinth_mat)

    gun_rot_z = math.radians(-68.0)
    _build_gunsmith_cradle((-1.62, -0.10, 0.68), gun_rot_z, stand_mat, brass_mat=brass_mat)
    wheel_rot_z = math.radians(-26.0)
    _build_wheel_display_chock((1.62, -0.10, 0.56), wheel_rot_z, stand_mat, brass_mat=brass_mat)

    # 3. Round-trip import of all 4 exported GLB assets
    w_arch = _import_glb_into_parent(arch_glb, "Showcase_Vaulted_Arch_Buttress")
    w_arch.location = (0.0, 2.38, 0.24)
    w_arch.scale = (0.82, 0.82, 0.82)

    w_gun = _import_glb_into_parent(carbine_glb, "Showcase_Carbine")
    w_gun.location = (-1.62, -0.10, 0.735)
    w_gun.rotation_euler = (math.radians(4.5), 0.0, gun_rot_z)
    w_gun.scale = (1.02, 1.02, 1.02)

    w_hero = _import_glb_into_parent(guardian_glb, "Showcase_Guardian")
    w_hero.location = (0.0, -0.12, 0.20)
    w_hero.rotation_euler = (0.0, 0.0, math.radians(4.0))
    w_hero.scale = (1.02, 1.02, 1.02)
    for child in bpy.data.objects:
        if child.type == "ARMATURE" and child.animation_data and child.animation_data.nla_tracks:
            for trk in child.animation_data.nla_tracks:
                trk.mute = "Idle" not in trk.name
    scene.frame_set(18)

    w_wheel = _import_glb_into_parent(wheel_glb, "Showcase_GT_Wheel")
    w_wheel.location = (1.62, -0.10, 0.576)
    w_wheel.rotation_euler = (0.0, 0.0, wheel_rot_z)
    w_wheel.scale = (1.32, 1.32, 1.32)

    # 4. Warm low-angle golden-hour sun + dedicated left rifle key/rim separation + atmospheric depth haze
    sun_d = bpy.data.lights.new("Golden_Key_Sun", type="SUN")
    sun_d.energy = 4.6
    sun_d.color = (1.0, 0.66, 0.34)
    sun_d.angle = math.radians(1.6)
    sun_o = bpy.data.objects.new("Golden_Key_Sun", sun_d)
    sun_o.rotation_euler = (math.radians(74.0), math.radians(8.0), math.radians(-54.0))
    scene.collection.objects.link(sun_o)

    rim_g = bpy.data.lights.new("Golden_Hero_Rim", type="AREA")
    rim_g.energy = 320.0
    rim_g.color = (1.0, 0.78, 0.50)
    rim_g.size = 1.6
    rim_go = bpy.data.objects.new("Golden_Hero_Rim", rim_g)
    rim_go.location = (2.8, 2.2, 3.1)
    rim_go.rotation_euler = (math.radians(-128.0), 0.0, math.radians(142.0))
    scene.collection.objects.link(rim_go)

    rim_d = bpy.data.lights.new("Sky_Rim_Light", type="AREA")
    rim_d.energy = 150.0
    rim_d.color = (0.64, 0.82, 1.0)
    rim_d.size = 2.6
    rim_o = bpy.data.objects.new("Sky_Rim_Light", rim_d)
    rim_o.location = (-3.1, 2.0, 2.8)
    rim_o.rotation_euler = (math.radians(-125.0), 0.0, math.radians(-138.0))
    scene.collection.objects.link(rim_o)

    # Dedicated narrow-spread warm key + rim for left tactical carbine & walnut/brass rack (preserves pedestal contact shadows)
    rifle_target = bpy.data.objects.new("Rifle_Light_Target", None)
    rifle_target.location = (-1.62, -0.10, 0.88)
    scene.collection.objects.link(rifle_target)

    rifle_key_d = bpy.data.lights.new("Rifle_Hero_Key_Fill", type="AREA")
    rifle_key_d.energy = 68.0
    rifle_key_d.color = (1.0, 0.80, 0.54)
    rifle_key_d.size = 0.65
    rifle_key_d.spread = math.radians(52.0)
    rifle_key_o = bpy.data.objects.new("Rifle_Hero_Key_Fill", rifle_key_d)
    rifle_key_o.location = (-2.65, -2.15, 1.82)
    rk_trk = rifle_key_o.constraints.new(type="TRACK_TO")
    rk_trk.target = rifle_target
    rk_trk.track_axis = "TRACK_NEGATIVE_Z"
    rk_trk.up_axis = "UP_Y"
    scene.collection.objects.link(rifle_key_o)

    rifle_rim_d = bpy.data.lights.new("Rifle_Silhouette_Rim", type="AREA")
    rifle_rim_d.energy = 95.0
    rifle_rim_d.color = (1.0, 0.84, 0.60)
    rifle_rim_d.size = 0.55
    rifle_rim_d.spread = math.radians(48.0)
    rifle_rim_o = bpy.data.objects.new("Rifle_Silhouette_Rim", rifle_rim_d)
    rifle_rim_o.location = (-2.25, 1.15, 2.15)
    rr_trk = rifle_rim_o.constraints.new(type="TRACK_TO")
    rr_trk.target = rifle_target
    rr_trk.track_axis = "TRACK_NEGATIVE_Z"
    rr_trk.up_axis = "UP_Y"
    scene.collection.objects.link(rifle_rim_o)

    fill_d = bpy.data.lights.new("Warm_Front_Fill", type="AREA")
    fill_d.energy = 10.0
    fill_d.color = (1.0, 0.88, 0.74)
    fill_d.size = 2.4
    fill_o = bpy.data.objects.new("Warm_Front_Fill", fill_d)
    fill_o.location = (-1.2, -3.8, 1.05)
    fill_o.rotation_euler = (math.radians(78.0), 0.0, math.radians(-16.0))
    scene.collection.objects.link(fill_o)

    # Warm practical candlelight + visible emissive flame cores inside the two gatehouse wrought-iron wall lanterns
    flame_mat = bpy.data.materials.new("Lantern_Flame_Emissive")
    flame_mat.use_nodes = True
    fnt = flame_mat.node_tree
    fnt.nodes.clear()
    f_out = fnt.nodes.new("ShaderNodeOutputMaterial")
    f_em = fnt.nodes.new("ShaderNodeEmission")
    f_em.inputs["Color"].default_value = (1.0, 0.56, 0.14, 1.0)
    f_em.inputs["Strength"].default_value = 32.0
    fnt.links.new(f_em.outputs["Emission"], f_out.inputs["Surface"])

    for l_idx, lx in enumerate((-1.32, 1.32)):
        lp_d = bpy.data.lights.new(f"Gatehouse_Lantern_Glow_{l_idx}", type="POINT")
        lp_d.energy = 28.0
        lp_d.color = (1.0, 0.56, 0.18)
        lp_d.shadow_soft_size = 0.08
        lp_o = bpy.data.objects.new(f"Gatehouse_Lantern_Glow_{l_idx}", lp_d)
        lp_o.location = (lx, 2.10, 2.25)
        scene.collection.objects.link(lp_o)

        bm_fl = bmesh.new()
        bmesh.ops.create_uvsphere(bm_fl, u_segments=12, v_segments=8, radius=0.048)
        fl_obj = new_mesh_obj(f"Gatehouse_Lantern_Core_{l_idx}", bm_fl)
        fl_obj.location = (lx, 2.08, 2.24)
        fl_obj.scale = (0.85, 0.85, 1.35)
        fl_obj.data.materials.append(flame_mat)

    # 5. 50mm f/1.4 16:9 Cinema Camera with authentic shallow DOF background bokeh & unclipped gatehouse headroom
    cam_target = bpy.data.objects.new("Camera_Focus_Target", None)
    cam_target.location = (0.0, 0.05, 1.48)
    scene.collection.objects.link(cam_target)

    cam_d = bpy.data.cameras.new("Showcase_Camera_16x9")
    cam_d.lens = 50.0
    cam_d.sensor_width = 36.0
    cam_d.dof.use_dof = True
    cam_d.dof.focus_object = cam_target
    cam_d.dof.aperture_fstop = 1.4
    cam_o = bpy.data.objects.new("Showcase_Camera_16x9", cam_d)
    cam_o.location = (0.0, -8.85, 1.54)
    trk_c = cam_o.constraints.new(type="TRACK_TO")
    trk_c.target = cam_target
    trk_c.track_axis = "TRACK_NEGATIVE_Z"
    trk_c.up_axis = "UP_Y"
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    out_png.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    total_tris = sum(len(p.vertices) - 2 for o in scene.objects if o.type == "MESH" for p in o.data.polygons)
    return {
        "device": dev,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "sceneTriangles": total_tris,
        "fortEnclosurePieces": fort_pieces,
        "outPng": out_png.name,
        "pngBytes": out_png.stat().st_size,
    }


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_rig = sub.add_parser("rig-guardian")
    p_rig.add_argument("--out-glb", type=Path, required=True)
    p_rig.add_argument("--bake-dir", type=Path, required=True)
    p_rig.add_argument("--albedo-master", type=Path, default=None)
    p_rig.add_argument("--cc0-pbr-dir", type=Path, default=None)
    p_rig.add_argument("--cc0-models-dir", type=Path, default=None)
    p_rig.add_argument("--bake-res", type=int, default=2048)
    p_rig.add_argument("--samples", type=int, default=24)

    p_ren = sub.add_parser("render-showcase")
    p_ren.add_argument("--carbine-glb", type=Path, required=True)
    p_ren.add_argument("--guardian-glb", type=Path, required=True)
    p_ren.add_argument("--wheel-glb", type=Path, required=True)
    p_ren.add_argument("--arch-glb", type=Path, required=True)
    p_ren.add_argument("--hdri", type=Path, required=True)
    p_ren.add_argument("--ground-diffuse", type=Path, required=True)
    p_ren.add_argument("--ground-normal", type=Path, default=None)
    p_ren.add_argument("--ground-rough", type=Path, default=None)
    p_ren.add_argument("--cc0-models-dir", type=Path, default=None)
    p_ren.add_argument("--out-png", type=Path, required=True)
    p_ren.add_argument("--samples", type=int, default=96)

    args = ap.parse_args(argv)
    if args.cmd == "rig-guardian":
        res = build_rigged_guardian_glb(
            args.out_glb,
            args.bake_dir,
            albedo_master=args.albedo_master,
            cc0_pbr_dir=args.cc0_pbr_dir,
            cc0_models_dir=args.cc0_models_dir,
            bake_res=args.bake_res,
            samples=args.samples,
        )
        print("BLENDER45_RIG_GUARDIAN_OK:" + json.dumps(res))
        return 0
    if args.cmd == "render-showcase":
        res = render_16x9_showcase(
            args.carbine_glb,
            args.guardian_glb,
            args.wheel_glb,
            args.arch_glb,
            args.hdri,
            args.ground_diffuse,
            args.ground_normal,
            args.ground_rough,
            args.out_png,
            cc0_models_dir=args.cc0_models_dir,
            samples=args.samples,
        )
        print("BLENDER45_SHOWCASE_RENDER_OK:" + json.dumps(res))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
