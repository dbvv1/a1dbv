#!/usr/bin/env python3
"""Audit AI-coded game repositories for structural involution & dependency deadlocks.

Checks eight empirically verified failure modes observed across long-horizon
unattended Web3D / indie game development rounds:
  1. SIM_TO_RENDER_INVERSION: thin gameplay simulation vs bloated presentation code.
  2. MULTI_GEN_RENDER_LAYERING: co-existing legacy/candidate/AAA render generations
     and oversized monolith scene files (violating Deprecate-on-Replace).
  3. SHADER_PATCH_INVOLUTION: excessive WebGL2 onBeforeCompile / #include string
     monkey-patching (including chained multi-hook wrappers) instead of asset-level
     fixes or node-based materials (TSL).
  4. CROSS_GEN_DOMAIN_COUPLING: active Gen-2/Gen-3 or core runtime modules importing
     spatial/domain math or constants from Gen-1 legacy material files (preventing
     clean deletion of superseded render layers), plus tests locked to legacy names.
  5. UNREACHABLE_RUNTIME_DEBT: dead or route-shadowed runtime candidate trees left
     inside src/ that inflate maintenance surface without serving players.
  6. RUNTIME_GLB_BLOAT: oversized runtime .glb packages lacking decimation/compression.
  7. THREEJS_SILENT_RUNTIME_TRAPS: dead r186 #include <chunk> hooks, uniform-only
     dynamic customProgramCacheKey factories compiling duplicate WebGL programs,
     multi-pass EffectComposer/GTAO/Reflector/Water/RenderPipeline telemetry missing
     renderer.info.autoReset = false, GTAOPass overrideVisibility() dead overrides,
     reverse GLSL/WGSL smoothstep(high, low, x) UB, #include <roughnessmap_fragment>
     reading undeclared metalnessFactor before <metalnessmap_fragment>, 3D combat
     PointsMaterial stippling, WebGPU TSL fragment stage >14 sampled-texture overflow
     (approaching/exceeding universal 16 maxSampledTexturesPerShaderStage), and offline
     Cycles lightmap scripts using primitive proxy-box occluders instead of real GLBs.
  8. STATIC_BUNDLER_ASSET_BLOAT: top-level new URL('...', import.meta.url) binary
     assets inside unreachable modules or dual-generation co-bundled modules that
     silently bloat production Vite/Rollup bundles with superseded .glb/.webp/.hdr files.

Also provides --verify-capture and --verify-eval closed-loop hygiene gates to block
transient event-missed captures and cross-tab contaminated blind-eval receipts, plus
roiAssessment quantifying self-built engine subsystem tax vs WebGPU+TSL / Godot 4 /
Unity 6 / UE 5.8 break-even thresholds.

Zero third-party dependencies (Python 3.10+ standard library). Read-only scan.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

CODE_EXTS = {".ts", ".tsx", ".js", ".mjs", ".cjs", ".gd", ".cs"}
JS_TS_EXTS = (".ts", ".tsx", ".mjs", ".js", ".cjs", ".json")
IGNORE_DIRS = {
  ".git",
  "node_modules",
  "dist",
  "web-dist",
  "build",
  ".next",
  "coverage",
  "__pycache__",
  "outputs",
  "smoke-artifacts",
  ".tmp_blender_cc0_tex",
}

GEN_PREFIX_GROUPS = {
  "gen1_legacy_or_quiet": ("quiet-", "legacy-", "canvas-world", "old-"),
  "gen2_mid_transition": ("cc0-", "nano-banana-", "candidate-"),
  "gen3_aaa_overlay": ("aaa-", "arcane-", "s1-coast-"),
}

ON_BEFORE_COMPILE_RE = re.compile(r"\bonBeforeCompile\b")
CHAINED_COMPILE_RE = re.compile(
  r"(?:prev\w*|orig\w*|old\w*|existing\w*)\s*=\s*\w+\.onBeforeCompile\b"
)
SHADER_INCLUDE_REPLACE_RE = re.compile(r"\.replace\(\s*['\"]#include\s*<")
SHADER_INCLUDE_CHUNK_RE = re.compile(r"\.replace\(\s*['\"]#include\s*<([A-Za-z0-9_]+)>")
LOOK_FLAG_RE = re.compile(
  r"searchParams\.get(?:All)?\(\s*['\"](?:look|materials|dressing|lighting|scene|art|gameplay)['\"]\s*\)"
  r"|new\s+URLSearchParams\([^)]*\)\.get(?:All)?\(\s*['\"](?:look|materials|dressing|lighting|scene|art|gameplay)['\"]\s*\)"
)

THREE_R186_SHADER_CHUNKS = frozenset({
  "alphahash_fragment", "alphahash_pars_fragment", "alphamap_fragment", "alphamap_pars_fragment",
  "alphatest_fragment", "alphatest_pars_fragment", "aomap_fragment", "aomap_pars_fragment",
  "batching_pars_vertex", "batching_vertex", "begin_vertex", "beginnormal_vertex", "bsdfs",
  "bumpmap_pars_fragment", "clearcoat_normal_fragment_begin", "clearcoat_normal_fragment_maps",
  "clearcoat_pars_fragment", "clipping_planes_fragment", "clipping_planes_pars_fragment",
  "clipping_planes_pars_vertex", "clipping_planes_vertex", "color_fragment", "color_pars_fragment",
  "color_pars_vertex", "color_vertex", "colorspace_fragment", "colorspace_pars_fragment",
  "common", "cube_uv_reflection_fragment", "default_fragment", "default_vertex",
  "defaultnormal_vertex", "displacementmap_pars_vertex", "displacementmap_vertex",
  "dithering_fragment", "dithering_pars_fragment", "emissivemap_fragment",
  "emissivemap_pars_fragment", "envmap_common_pars_fragment", "envmap_fragment",
  "envmap_pars_fragment", "envmap_pars_vertex", "envmap_physical_pars_fragment", "envmap_vertex",
  "fog_fragment", "fog_pars_fragment", "fog_pars_vertex", "fog_vertex",
  "gradientmap_pars_fragment", "iridescence_fragment", "iridescence_pars_fragment",
  "lightmap_pars_fragment", "lightprobes_pars_fragment", "lights_fragment_begin",
  "lights_fragment_end", "lights_fragment_maps", "lights_lambert_fragment",
  "lights_lambert_pars_fragment", "lights_pars_begin", "lights_phong_fragment",
  "lights_phong_pars_fragment", "lights_physical_fragment", "lights_physical_pars_fragment",
  "lights_toon_fragment", "lights_toon_pars_fragment", "logdepthbuf_fragment",
  "logdepthbuf_pars_fragment", "logdepthbuf_pars_vertex", "logdepthbuf_vertex", "map_fragment",
  "map_pars_fragment", "map_particle_fragment", "map_particle_pars_fragment",
  "metalnessmap_fragment", "metalnessmap_pars_fragment", "morphcolor_vertex",
  "morphinstance_vertex", "morphnormal_vertex", "morphtarget_pars_vertex", "morphtarget_vertex",
  "normal_fragment_begin", "normal_fragment_maps", "normal_pars_fragment", "normal_pars_vertex",
  "normal_vertex", "normalmap_pars_fragment", "opaque_fragment", "packing",
  "premultiplied_alpha_fragment", "project_vertex", "roughnessmap_fragment",
  "roughnessmap_pars_fragment", "shadowmap_pars_fragment", "shadowmap_pars_vertex",
  "shadowmap_vertex", "shadowmask_pars_fragment", "skinbase_vertex", "skinning_pars_vertex",
  "skinning_vertex", "skinnormal_vertex", "specularmap_fragment", "specularmap_pars_fragment",
  "tonemapping_fragment", "tonemapping_pars_fragment", "transmission_fragment",
  "transmission_pars_fragment", "uv_pars_fragment", "uv_pars_vertex", "uv_vertex",
  "worldpos_vertex",
})

MULTIPASS_PIPELINE_RE = re.compile(
  r"\b(?:EffectComposer|GTAOPass|SSAOPass|Reflector|Water|RenderPipeline|SSGINode|TRAANode)\b"
)
DIRECT_RENDER_API_RE = re.compile(
  r"(?:from\s+['\"]three(?:/webgpu|/tsl|/addons/[^'\"]+)?['\"]"
  r"|\bnew\s+(?:THREE\.)?(?:WebGPURenderer|WebGLRenderer|RenderPipeline|MeshStandardNodeMaterial|MeshPhysicalNodeMaterial)\b)"
)
TSL_NODE_MAT_CTOR_RE = re.compile(
  r"\bnew\s+(?:THREE\.)?(?:MeshStandardNodeMaterial|MeshPhysicalNodeMaterial|MeshBasicNodeMaterial|NodeMaterial)\b"
)
TSL_TEXTURE_CALL_RE = re.compile(r"\btexture\(\s*([A-Za-z_$][A-Za-z0-9_$.]*)\s*[,)]")
TSL_MAT_SLOT_TEX_RE = re.compile(r"\.(?:lightMap|aoMap|map|normalMap|roughnessMap|metalnessMap)\s*=\s*([A-Za-z_$][A-Za-z0-9_$.]*)")
BAKE_CALL_PY_RE = re.compile(r"\bbpy\.ops\.object\.bake\s*\(")
GLTF_IMPORT_PY_RE = re.compile(r"\bbpy\.ops\.import_scene\.gltf\s*\(")
PROXY_OCCLUDER_PY_RE = re.compile(
  r"(?:\badd_occluder_(?:box|cylinder)\s*\(|\b(?:ParapetOcc|TowerOcc|RuinArchOcc|Occluder)[A-Za-z0-9_]*\b)"
)
INFO_AUTORESET_FALSE_RE = re.compile(r"\binfo\.autoReset\s*=\s*false\b")
INFO_RENDER_READ_RE = re.compile(r"\.info\.render\b")
GTAO_SUBCLASS_RE = re.compile(
  r"class\s+([A-Za-z0-9_$]+)\s+extends\s+(?:GTAOPass|SSAOPass)\s*\{"
)
FUNC_START_RE = re.compile(
  r"(?:function\s+([A-Za-z0-9_$]+)\s*\(([^)]*)\)(?:\s*:[^{=]+)?\s*\{|"
  r"(?:const|let)\s+([A-Za-z0-9_$]+)\s*=\s*\(([^)]*)\)(?:\s*:[^{=]+)?\s*=>\s*\{)"
)
CACHE_KEY_EXPR_RE = re.compile(
  r"customProgramCacheKey\s*=\s*(?:function\s*\([^)]*\)\s*\{\s*return\s*([^;]+);|\([^)]*\)\s*=>\s*([^\n;]+))"
)

SUBSYSTEM_PATTERNS = {
  "custom_physics_or_collision": re.compile(r"\b(?:raycast|SAT|AABB|sweep|collide|gravity|slipAngle)\b", re.IGNORECASE),
  "custom_nav_or_bot_ai": re.compile(r"\b(?:pathfind|waypoint|botIds|chooseAction|aggro|laneTarget)\b", re.IGNORECASE),
  "custom_skeletal_rig_or_ik": re.compile(r"\b(?:SkinnedMesh|SkeletonUtils|solveTwoBoneIK|quaternion|hipsBone)\b"),
  "custom_multipass_post_or_water": MULTIPASS_PIPELINE_RE,
  "custom_hud_or_spatial_audio": re.compile(r"\b(?:PannerNode|AudioContext|HRTF|hudAudit|worldToScreen)\b"),
}

STATIC_IMPORT_RE = re.compile(
  r"(?:import|export)\s+(?:type\s+)?(?:([\s\S]*?)\s+from\s+)?['\"]([^'\"]+)['\"]"
)
DYNAMIC_IMPORT_RE = re.compile(r"\bimport\(\s*['\"]([^'\"]+)['\"]\s*\)")
HTML_SCRIPT_SRC_RE = re.compile(
  r"<script\b[^>]*\bsrc=['\"]([^'\"]+)['\"][^>]*>", re.IGNORECASE
)
ROUTE_REDIRECT_CAND_RE = re.compile(
  r"getAll\(\s*['\"]gameplay['\"]\s*\)\.includes\(\s*['\"]([A-Za-z0-9_-]+)['\"]\s*\)\s*\)\s*return\b"
)
GLSL_SMOOTHSTEP_LIT_RE = re.compile(
  r"\bsmoothstep\s*\(\s*(?:float\s*\(\s*)?(-?(?:\d+(?:\.\d*)?|\.\d+))\s*\)?\s*,\s*(?:float\s*\(\s*)?(-?(?:\d+(?:\.\d*)?|\.\d+))\s*\)?\s*,"
)
POINTS_MATERIAL_RE = re.compile(r"\bnew\s+(?:THREE\.)?PointsMaterial\s*\(")
STATIC_ASSET_URL_RE = re.compile(
  r"new\s+URL\(\s*['\"]([^'\"]+\.(?:glb|gltf|hdr|exr|ktx2|webp|png|jpg|jpeg|wasm))['\"]\s*,\s*import\.meta\.url\s*\)"
)
NEWER_GEN_ASSET_HINT_RE = re.compile(
  r"(?:[-_](?:c[2-9]|v[3-9]|baked)(?:/|\.|-)|/cc0-benchmarks/)", re.IGNORECASE
)
LEGACY_FALLBACK_ASSET_DIR_RE = re.compile(
  r"(?:[-_]v[12]/|/content-set/|/quiet-family/)", re.IGNORECASE
)
CITED_IMAGE_FILE_RE = re.compile(
  r"\b([A-Za-z0-9_]{2,}[-_][A-Za-z0-9_-]+)\.(?:png|jpg|jpeg|webp)\b", re.IGNORECASE
)
ROUGHNESSMAP_REPLACE_START_RE = re.compile(
  r"\.replace\(\s*['\"]#include\s*<roughnessmap_fragment>['\"]\s*,"
)
# Trap 9 (MOBA-Like R883 empirical): `mix(deepAbyss, bed * beerTrans, beerTrans...)` or `mix(bed * beerTrans, deepAbyss, 1.0 - beerTrans...)` squares depth extinction!
DOUBLE_BEER_LAMBERT_RE = re.compile(
  r"\bmix\s*\(\s*[^,()]+,\s*[^,()]*\*\s*([A-Za-z_$][A-Za-z0-9_$]*)\b[^,()]*,\s*\1(?:\.[rgbxyz])?\s*\)"
  r"|\bmix\s*\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\b\s*\*[^,()]+,\s*[^,()]+,\s*(?:1(?:\.0)?|float\(1(?:\.0)?\))\s*(?:-|\.sub\()\s*\2(?:\.[rgbxyz])?"
)
# Trap 11 (FPS-LIke R853->R854 empirical): SpotLight/PointLight with non-physical decay < 1.8 blows out nearby walls!
DYNAMIC_LIGHT_CTOR_DECAY_RE = re.compile(
  r"\bnew\s+(?:THREE\.)?(SpotLight|PointLight)\s*\(\s*[^,()]+\s*,\s*[^,()]+\s*,\s*[^,()]+\s*,\s*(?:[^,()]+\s*,\s*[^,()]+\s*,\s*)?(0\.\d+|1\.[0-7]\d*)\s*\)"
)
DYNAMIC_LIGHT_PROP_DECAY_RE = re.compile(
  r"\.decay\s*=\s*(0\.\d+|1\.[0-7]\d*)\b"
)
# Trap 11 (FPS-LIke R853->R854 & R863 empirical): Semi-transparent Reflector bleeding underlying floor puddle/wet roughness < 0.22 GGX hotspot (scoped strictly to puddle/wet masks to avoid 1P weapon metal false positives), PLUS manual Reinhard pre-crush before ACES turning puddles into dark oil blotches!
REFLECTOR_USE_RE = re.compile(r"\bnew\s+(?:THREE\.)?Reflector\s*\(")
REFLECTOR_TRANSPARENT_RE = re.compile(r"\btransparent\s*[:=]\s*true\b|\bopacity\s*[:=]\s*0\.[1-8]\d*\b")
ULTRA_GLOSS_WET_FLOOR_RE = re.compile(
  r"\broughness(?:Factor)?\s*=\s*mix\s*\([^;\n]*,\s*(0\.(?:0\d|1\d|2[01])\d*)\s*,\s*[^;\n]*\b(?:puddle|wet|water|basin|rain|splash|tide)[A-Za-z0-9_]*\b",
  re.IGNORECASE,
)
ULTRA_GLOSS_PUDDLE_CONST_RE = re.compile(
  r"\bpuddle[A-Za-z0-9_]*Rough[A-Za-z0-9_]*\s*[:=]\s*(0\.(?:0\d|1\d|2[01])\d*)\b",
  re.IGNORECASE,
)
REFLECTOR_REINHARD_PRECRUSH_RE = re.compile(
  r"\b(refl[A-Za-z0-9_]*|mirror[A-Za-z0-9_]*)\s*/\s*\(\s*1(?:\.0)?\s*\+\s*(?:refl[A-Za-z0-9_]*|mirror[A-Za-z0-9_]*|\1)\s*\*\s*(\d+(?:\.\d+)?)\s*\)"
)
# Trap 12 (FPS-LIke R858 empirical): High-detail CC0 assets already on disk under public/assets models while render code still loads procedural placeholder GLBs!
ON_DISK_CC0_MODEL_RE = re.compile(
  r"(?:^|/)(?:public|assets)/(?:[^'\"]*/)?models/([^/'\"]+?)(?:/\1_[124]k\.(?:gltf|glb)|(?:_[124]k|_clean|_draco|_wholecard_draco)\.(?:gltf|glb))$",
  re.IGNORECASE,
)
PROCEDURAL_PLACEHOLDER_GLB_LOAD_RE = re.compile(
  r"(?:load|loadAsync)\s*\(\s*['\"]([^'\"]*(?:_b\.glb|\bgrab3d_[A-Za-z0-9_-]+\.glb|\bprocedural_[A-Za-z0-9_-]+\.glb|\bplaceholder_[A-Za-z0-9_-]+\.glb))['\"]"
)
# Trap 13 (FPS-LIke R858 & MOBA-Like R889 empirical): Single root-locked bootAo disc without per-foot bone projection, or unguarded CircleGeometry prop contact skirts!
ROOT_BOOT_AO_ATTACH_RE = re.compile(r"\b(?:wrapper|characterRoot|actorRoot|heroRoot)\.add\s*\(\s*(bootAo|footAo|contactAoDisc)\s*\)")
PER_FOOT_BOOT_AO_RE = re.compile(r"\b(?:leftBootAo|rightBootAo|placeFootAo|leftFootAo|rightFootAo)\b")
PROP_CONTACT_SKIRT_DEF_RE = re.compile(r"\b(?:Cc0PropContactSkirts|buildPropContactSkirts)\b")
PROP_CONTACT_SKIRT_GUARD_RE = re.compile(r"!\s*bakedArenaActive\b|\bbakedArenaActive\s*\?\s*null\b|\bdisabled\b")
# Trap 14 (MOBA-Like R892 empirical): Offline Blender vertical foot-darkening bake (<0.60) compounded with runtime shader vertical value darkening (<0.62 -> 0.36*0.30=0.108 black clump)!
OFFLINE_BAKE_VERT_DARK_PY_RE = re.compile(
  r"\b(?:grad_lift|vert_grad|height_grad|top_down_grad)\s*=\s*(0\.(?:[0-5]\d)\d*)\s*\+\s*\d+(?:\.\d+)?\s*\*\s*[^\n]*\bh_norm\b"
)
RUNTIME_SHADER_VERT_DARK_RE = re.compile(
  r"\b(?:heroValGrad|actorValGrad|unitValGrad|vertValGrad)\s*=\s*mix\s*\(\s*(0\.(?:[0-5]\d|6[01])\d*)\s*,"
)
# Trap 15 (MOBA-Like R892->R896 empirical): Dual-generation brazier/lantern flame emitters co-mounted across separate generation files without exclusive look/visible guard!
DUAL_GEN_BRAZIER_FLAME_TAG_RE = re.compile(
  r"['\"](Landmark-BrazierFlames|Cc0ParapetLanternGlow|LegacyBrazierFlames|Gen1BrazierFlames)['\"]"
)
BRAZIER_EXCLUSIVE_GUARD_RE = re.compile(
  r"\.visible\s*=\s*(?:false\b|look\s*!==\s*['\"]clarity-v2['\"]|!isClarityV2\b)|\bif\s*\(\s*look\s*!==\s*['\"]clarity-v2['\"]\s*\)"
)
CHARACTER_OR_TRIM_NON_SWAP_PLACEHOLDER_RE = re.compile(
  r"(?:^|/)(?:rifle|holster|weapon|pistol|knife|hand|arm|glove|operator|soldier|pergola_vine|courtyard_quoins)[A-Za-z0-9_-]*\.glb$",
  re.IGNORECASE,
)
# Trap 17 (MOBA-Like R895 empirical): Negative texture2D LOD mip bias (<= -0.20) on terrain/stone/grass normal, roughness, or albedo maps causes 28m grazing specular shimmer & Moire!
NEGATIVE_MIP_BIAS_SAMPLER_RE = re.compile(
  r"\btexture(?:2D)?\s*\(\s*([A-Za-z_$][A-Za-z0-9_$.]*)\s*,\s*[^,()]+?\s*,\s*(-\s*(?:0\.(?:[2-9]\d*)|[1-9]\d*(?:\.\d+)?))\s*\)"
)
# Trap 18 (a1dbv R920 Pass 22->24 empirical): Writing wet-collar / shoreline Fresnel sheen into linear emissiveNode or totalEmissiveRadiance (sRGB ^(1/2.2) boosts 0.08 -> ~0.32 pink-white washout; use specularIntensityNode + low roughness instead)!
LINEAR_EMISSIVE_WET_SHEEN_RE = re.compile(
  r"\b(?:emissiveNode|totalEmissiveRadiance)\s*(?:\+?=)\s*[^;\n]*\b(wetCollar|wetTideCollar|wetSheen|wetRim|puddleSheen|waterlineSheen)\b",
  re.IGNORECASE,
)
# Trap 19 (FPS-LIke R866-R870 empirical): Stacking >=4 overlapping AdditiveBlending muzzle-flame meshes inside muzzleAxialGroup/muzzleFlameGroup under Bloom white-washes into a milky yellow-white sphere & swallows NormalBlending cordite smoke!
MUZZLE_FLAME_GROUP_ADD_RE = re.compile(
  r"\b(muzzleAxialGroup|muzzleFlameGroup|muzzleFlashGroup|muzzleBurstGroup)\.add\s*\(([^)]+)\)"
)
MUZZLE_SPARK_OVERBRIGHT_HDR_RE = re.compile(
  r"\bfunction\s+createMuzzle[A-Za-z0-9_]*Material\b[\s\S]{0,2400}?\bgl_FragColor\s*=\s*vec4\s*\([^;\n]*?\*\s*([3-9](?:\.\d+)?|[1-9]\d+(?:\.\d+)?)\b"
)
# Trap 20 (FPS-LIke R868->R869 empirical): Oversized rectangular MultiplyBlending contact AO mats (aoPad >= 1.30 or wallBaseAoFootprints strip >= 8.0m duplicating floor wallFloorAo)!
OVERSIZED_AO_PAD_RE = re.compile(
  r"\bconst\s+aoPad\b[^;\n]*?(?<![A-Za-z0-9_.])(1\.(?:[3-9]\d*)|[2-9](?:\.\d+)?)\b"
)
WALL_BASE_AO_ARRAY_RE = re.compile(
  r"\bwallBaseAoFootprints\b[^=]*=\s*\[([\s\S]*?)\];"
)
WALL_BASE_AO_TUPLE_RE = re.compile(
  r"\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\]"
)
# Trap 21 (MOBA-Like R897->R898 empirical): Ground-hugging high-candela AoE bounce light (zoneBounceLight >= 80 cd over CircleGeometry/RingGeometry washing flagstones into cyan-white pancake) OR hiding 3D volumetric AoE spires/ribbons!
ZONE_BOUNCE_INTENSITY_RE = re.compile(
  r"\b(zoneBounceLight|aoeBounceLight|spellGroundLight)\.intensity\s*=\s*(\d+(?:\.\d+)?)\b"
)
HIDDEN_3D_AOE_VOLUME_RE = re.compile(
  r"\b(activeSpire|activeRibbons|aoeVolumeSpire)\.visible\s*=\s*false\b"
)
# Trap 22 (FPS-LIke R872->R874 empirical): Dynamic muzzleLight (SpotLight/PointLight at ~0.30m -> E=I/d^2 ~867) hitting 1P metallic shell casing (metalness >= 0.80) without fragment HDR output clamp blows past Bloom 2.25 into a glowing orange capsule!
MUZZLE_LIGHT_DEF_RE = re.compile(
  r"\bmuzzleLight\b[^\n;]*new\s+THREE\.(?:SpotLight|PointLight)\b"
)
METALLIC_CASING_MAT_RE = re.compile(
  r"\b([A-Za-z_$][A-Za-z0-9_$]*(?:Casing|Shell)Mat)\s*=\s*new\s+THREE\.Mesh(?:Standard|Physical)(?:Node)?Material\s*\(\s*\{([\s\S]*?)\}\s*\)"
)
CASING_METALNESS_HIGH_RE = re.compile(
  r"\bmetalness\s*:\s*(0\.(?:[89]\d*)|1(?:\.0+)?)\b"
)
CASING_HDR_CLAMP_GUARD_RE = re.compile(
  r"\b(?:min|clamp)\s*\(\s*(?:gl_FragColor\.rgb|outgoingLight)\b|casing-hdr-clamp|\.layers\.set\s*\("
)
# Trap 23 (FPS-LIke R873->R874 & a1dbv R923 Pass 29->30 empirical): Single-axis binary ternary wall projection or mix(uvXY, uvZY) UV-coordinate interpolation causes 45-deg corner/prow streaking (must blend 3 independent texture samples via pow(|N|,4))!
SINGLE_AXIS_WALL_TERNARY_RE = re.compile(
  r"\bvec2\s*\(\s*[A-Za-z0-9_$.]*NormalX\s*>\s*0\.5\s*\?\s*[A-Za-z0-9_$.]*WorldPos\.z\s*:\s*[A-Za-z0-9_$.]*WorldPos\.x\b"
)
UV_COORD_LERP_TRIPLANAR_RE = re.compile(
  r"\bmix\s*\(\s*vec2\s*\(\s*[^)]*?(?:positionWorld|WorldPos)\.[xz]\s*,\s*[^)]*?(?:positionWorld|WorldPos)\.y\s*\)\s*,\s*vec2\s*\(\s*[^)]*?(?:positionWorld|WorldPos)\.[xz]\s*,\s*[^)]*?(?:positionWorld|WorldPos)\.y\s*\)"
)
# Trap 24 (a1dbv R924 Pass 31a/31c empirical): Wiping wet-stone/boulder normal scale below 0.25 or mixing unpacked normal >=0.70 toward flat vec3(0,0,1) melts decimated rocks & pier bases into smooth untextured grey plastic blocks!
WET_NORMAL_SCALE_WIPE_RE = re.compile(
  r"\bmix\s*\(\s*(?:float\s*\(\s*)?1(?:\.0+)?\s*\)?\s*,\s*(?:float\s*\(\s*)?(0\.(?:0\d*|1\d*|2[0-4]\d*))\s*\)?\s*,\s*(wetCollar|wetTideCollar|wetMask|rockSplash)\b"
)
WET_FLAT_NORMAL_WIPE_RE = re.compile(
  r"\bmix\s*\([^,]+,\s*vec3\s*\(\s*0(?:\.0+)?\s*,\s*0(?:\.0+)?\s*,\s*1(?:\.0+)?\s*\)\s*,\s*(wetCollar|wetTideCollar|wetMask|rockSplash)\.mul\s*\(\s*(0\.[7-9]\d*|1(?:\.0+)?)\s*\)"
)
# Trap 25 (MOBA-Like R904 r904b 3.2/10 empirical): Applying arm.matrix_world.inverted() (100x scale) to meter-built armor vertices parented to an unapplied 0.01-scale Mixamo armature triggers 100x glTF inverseBindMatrices vertex explosion!
ARMATURE_INV_MATRIX_PY_RE = re.compile(
  r"\b([A-Za-z_][A-Za-z0-9_]*)\.matrix_world\.inverted\s*\(\s*\)"
)
ARMATURE_SCALE_APPLY_PY_RE = re.compile(
  r"transform_apply\s*\([^)]*scale\s*=\s*True"
)
# Trap 26 (MOBA-Like aaa-champions.ts:527,554 & Star-Rush-Reborn s1-coast-layer.mjs:2942,2958 empirical):
# Non-emissive PBR materials setting .color.setRGB(>1.04) or multiplying diffuseColor.rgb *= >1.30 violate
# Lambertian energy conservation (BRDF > 1/pi), erasing normal-map cavity contrast into self-glowing pastel plastic!
SUPER_UNITY_COLOR_SETRGB_RE = re.compile(
  r"\b([A-Za-z_$][A-Za-z0-9_$.]*)\.color\.setRGB\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)"
)
SUPER_UNITY_DIFFUSE_MULT_RE = re.compile(
  r"(?:^|[^A-Za-z0-9_$]|\\n)diffuseColor\.rgb\s*(?:\*=\s*|=(?!=)[^;]*?diffuseColor\.rgb\s*\*\s*)(1\.(?:[3-9]\d*)|[2-9](?:\.\d+)?)\b"
)
# Trap 27 (MOBA-Like R905 msg_1797623893316_6e9bc9 empirical):
# Whole-scene Box3().setFromObject(root) inside character/hero/operator height normalization (targetHeight / rawH)
# includes tall attached weapons/rifles/crests, shrinking the character body by 15%..45%!
CHAR_HEIGHT_DIV_RE = re.compile(
  r"\b(1\.[5-9]\d*|2\.[0-4]\d*|targetHeight|HERO_HEIGHT|OPERATOR_HEIGHT)\s*/\s*([A-Za-z_$][A-Za-z0-9_$]*)"
)
# Trap 28 (FPS-LIke R876 msg_1797623450476_73d1b1 empirical):
# Planar puddle Reflector shader computing puddle mask purely from radial pField/puddleField without cobblestone/grout
# height modulation (stoneH / uCobbleHeight / groutMask / crownBreakup) slices across stone crowns as flat oval decals!
PUDDLE_REFLECTOR_DEF_RE = re.compile(
  r"\bpuddle(?:Shader|Reflector)\b"
)
# Trap 29 (FPS-LIke R879 p0_operator_gear_kit.py 7.1->6.8 & p95 16.8->33.3ms + MOBA-Like R905c 7.2->5.8 empirical):
# Blender Python rig/gear scripts constructing procedural bmesh/ops cube/cone attachments bound to ARMATURE / vertex_groups
# with untextured solid-color BSDF_PRINCIPLED materials (zero ShaderNodeTexImage / TEX_IMAGE / bake)!
BMESH_PRIMITIVE_RIG_PY_RE = re.compile(
  r"\b(?:bmesh\.ops\.create_(?:cube|cone|icosphere|uvsphere)|bpy\.ops\.mesh\.primitive_(?:cube|cylinder|cone|ico_sphere|uv_sphere)_add)\b"
)
SKINNED_DEFORM_PY_RE = re.compile(
  r"\b(?:layers\.deform\.verify|vertex_groups\.new|modifiers\.new\s*\([^)]*['\"]ARMATURE['\"])\b"
)
TEX_IMAGE_OR_BAKE_PY_RE = re.compile(
  r"\b(?:ShaderNodeTexImage|TEX_IMAGE|bpy\.ops\.object\.bake|import_scene\.gltf)\b"
)
# Trap 30 (a1dbv Pass 18->24 & Pass 32b empirical):
# Dielectric MeshPhysical(Node)Material damping dry specularIntensity <= 0.35 while lowering wet/splash roughness <= 0.30
# without lifting specularIntensityNode / specularIntensityFactor >= 0.80 leaves wet stone at F0<=0.014 (dry crushed black soot)!
DAMPED_PHYSICAL_MAT_RE = re.compile(
  r"new\s+THREE\.MeshPhysical(?:Node)?Material\s*\(\s*\{[^}]*?\bspecularIntensity\s*:\s*(0\.(?:[0-2]\d*|3[0-5]?))\b[^}]*\}\s*\)"
)
WET_LOW_ROUGH_MIX_RE = re.compile(
  r"\b(?:rough|roughness)\w*\s*=\s*mix\s*\([^;]{0,140}?float\s*\(\s*(0\.(?:[0-2]\d*|30))\s*\)[^;]{0,90}?\b(wetTideCollar|wetCollar|rockSplash|wetMask|wetBand)\b"
)
WET_SPECULAR_LIFT_RE = re.compile(
  r"\b(?:specularIntensityNode|specularIntensityFactor|uWetSpecular)\b"
)
CUSTOM_BUILD_MODULE_LIT_RE = re.compile(
  r"['\"](\.?\.?/[A-Za-z0-9_./-]+\.(?:ts|tsx|js|mjs|cjs)|[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:ts|tsx|js|mjs|cjs))['\"]"
)
FRUSTUM_SUBJECT_KEYS = frozenset({
  "playerInFrame",
  "heroInFrame",
  "subjectInFrame",
  "protagonistInFrame",
  "localHeroInFrame",
  "veyraInFrame",
  "keyEntitiesInFrame",
  "targetInFrame",
})


def _count_lines(text: str) -> int:
  if not text:
    return 0
  return text.count("\n") + (0 if text.endswith("\n") else 1)


def _require(condition: bool, message: str) -> None:
  if not condition:
    raise AssertionError(message)


def _extract_balanced_brace_block(text: str, open_brace_idx: int) -> str:
  depth = 0
  in_str: str | None = None
  escaped = False
  for idx in range(open_brace_idx, len(text)):
    ch = text[idx]
    if in_str is not None:
      if escaped:
        escaped = False
      elif ch == "\\":
        escaped = True
      elif ch == in_str:
        in_str = None
      continue
    if ch in ("'", '"', "`"):
      in_str = ch
    elif ch == "{":
      depth += 1
    elif ch == "}":
      depth -= 1
      if depth == 0:
        return text[open_brace_idx : idx + 1]
  return text[open_brace_idx:]


def _extract_balanced_paren_block(text: str, open_paren_idx: int) -> str:
  depth = 0
  in_str: str | None = None
  escaped = False
  for idx in range(open_paren_idx, len(text)):
    ch = text[idx]
    if in_str is not None:
      if escaped:
        escaped = False
      elif ch == "\\":
        escaped = True
      elif ch == in_str:
        in_str = None
      continue
    if ch in ("'", '"', "`"):
      in_str = ch
    elif ch == "(":
      depth += 1
    elif ch == ")":
      depth -= 1
      if depth == 0:
        return text[open_paren_idx : idx + 1]
  return text[open_paren_idx:]


def _scan_roughness_before_metalness_traps(rel_posix: str, text: str) -> list[dict[str, Any]]:
  """Detect Trap #6: injecting `metalnessFactor` inside `#include <roughnessmap_fragment>`."""
  hits: list[dict[str, Any]] = []
  for m in ROUGHNESSMAP_REPLACE_START_RE.finditer(text):
    open_paren = text.find("(", m.start())
    if open_paren == -1:
      continue
    call_block = _extract_balanced_paren_block(text, open_paren)
    rel_arg_start = m.end() - open_paren
    arg2 = call_block[rel_arg_start:-1].strip() if call_block.endswith(")") else call_block[rel_arg_start:].strip()
    snippet = arg2
    if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", arg2):
      lookback = text[max(0, m.start() - 3000) : m.start()]
      var_matches = list(
        re.finditer(
          rf"(?:const|let|var)\s+{re.escape(arg2)}\s*=\s*([\s\S]*?);",
          lookback,
        )
      )
      if var_matches:
        snippet = var_matches[-1].group(1)

    active_lines: list[str] = []
    for raw_ln in snippet.splitlines():
      stripped_ln = raw_ln.split("//")[0]
      active_lines.append(stripped_ln)
    cleaned_glsl = "\n".join(active_lines)
    mf_match = re.search(r"\bmetalnessFactor\b", cleaned_glsl)
    if not mf_match:
      continue
    prefix_glsl = cleaned_glsl[: mf_match.start()]
    if "#include <metalnessmap_fragment>" in prefix_glsl or re.search(r"\bfloat\s+metalnessFactor\b", prefix_glsl):
      continue
    hits.append({
      "file": rel_posix,
      "line": text[: m.start()].count("\n") + 1,
      "hook": "roughnessmap_fragment",
      "undeclaredIdentifier": "metalnessFactor",
    })
  return hits


def _parse_param_names(raw_params: str) -> list[str]:
  names: list[str] = []
  depth = 0
  chunks: list[str] = []
  curr: list[str] = []
  for ch in raw_params:
    if ch in ("(", "<", "[", "{"):
      depth += 1
    elif ch in (")", ">", "]", "}"):
      depth = max(0, depth - 1)
    if ch == "," and depth == 0:
      chunks.append("".join(curr))
      curr = []
    else:
      curr.append(ch)
  if curr:
    chunks.append("".join(curr))
  for item in chunks:
    head = item.strip().lstrip(".").split(":")[0].split("=")[0].strip().rstrip("?")
    if head and head != "this" and re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", head):
      names.append(head)
  return names


def _scan_redundant_cache_keys(rel_posix: str, text: str) -> list[dict[str, Any]]:
  hits: list[dict[str, Any]] = []
  for m in FUNC_START_RE.finditer(text):
    fn_name = m.group(1) or m.group(3) or "anonymous"
    raw_params = m.group(2) if m.group(1) else (m.group(4) or "")
    params = _parse_param_names(raw_params)
    if not params:
      continue
    brace_idx = m.end() - 1
    body = _extract_balanced_brace_block(text, brace_idx)
    if "customProgramCacheKey" not in body or "onBeforeCompile" not in body:
      continue
    obc_match = re.search(r"\.onBeforeCompile\s*=\s*(?:function[^{]*|\([^)]*\)\s*=>|[A-Za-z0-9_$]+\s*=>)\s*\{", body)
    if not obc_match:
      continue
    obc_body = _extract_balanced_brace_block(body, obc_match.end() - 1)
    pre_obc = body[: obc_match.start()]
    for ck_m in CACHE_KEY_EXPR_RE.finditer(body):
      expr = (ck_m.group(1) or ck_m.group(2) or "").strip()
      for p_name in params:
        interp_re = re.compile(rf"\$\{{\s*{re.escape(p_name)}\s*\}}|\+\s*{re.escape(p_name)}\b|\b{re.escape(p_name)}\s*\+")
        if not interp_re.search(expr):
          continue
        token_re = re.compile(rf"\b{re.escape(p_name)}\b")
        if token_re.search(obc_body):
          continue
        # Check if pre_obc derives a local variable from p_name that IS used inside obc_body
        derived_used = False
        for dm in re.finditer(
          rf"(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=[^;\n]*\b{re.escape(p_name)}\b",
          pre_obc,
        ):
          d_var = dm.group(1)
          if re.search(rf"\b{re.escape(d_var)}\b", obc_body):
            derived_used = True
            break
        if not derived_used:
          abs_pos = brace_idx + ck_m.start()
          line_no = text[:abs_pos].count("\n") + 1
          hits.append({
            "file": rel_posix,
            "line": line_no,
            "function": fn_name,
            "unusedParamInKey": p_name,
            "cacheKeyExpr": expr[:96],
          })
  return hits


def _strip_js_comments(src: str) -> str:
  no_block = re.sub(r"/\*[\s\S]*?\*/", lambda m: " " + "\n" * m.group(0).count("\n"), src)
  return "\n".join(ln.split("//")[0] for ln in no_block.splitlines())


def _scan_webgpu_stage_texture_overflows(
  rel_posix: str,
  text: str,
  *,
  max_safe_user_textures: int = 14,
) -> list[dict[str, Any]]:
  """Detect TSL NodeMaterial builders sampling >14 user textures in one fragment shader.
  WebGPU universal baseline maxSampledTexturesPerShaderStage is 16; lit MeshStandard/PhysicalNodeMaterial
  reserves 2+ internal slots for PMREM environment IBL and directional shadowMap.
  """
  hits: list[dict[str, Any]] = []
  for m in FUNC_START_RE.finditer(text):
    fn_name = m.group(1) or m.group(3) or "anonymous"
    brace_idx = m.end() - 1
    body = _extract_balanced_brace_block(text, brace_idx)
    if not TSL_NODE_MAT_CTOR_RE.search(body):
      continue
    cleaned = _strip_js_comments(body)
    tex_ids: set[str] = set()
    for tm in TSL_TEXTURE_CALL_RE.finditer(cleaned):
      ident = tm.group(1).strip()
      if ident not in {"null", "undefined", "false", "true"}:
        tex_ids.add(ident)
    for sm in TSL_MAT_SLOT_TEX_RE.finditer(cleaned):
      ident = sm.group(1).strip()
      if ident not in {"null", "undefined", "false", "true"}:
        tex_ids.add(ident)
    if len(tex_ids) > max_safe_user_textures:
      line_no = text[: m.start()].count("\n") + 1
      hits.append({
        "file": rel_posix,
        "line": line_no,
        "function": fn_name,
        "distinctUserTextures": len(tex_ids),
        "safeBudget": max_safe_user_textures,
        "webgpuUniversalStageLimit": 16,
        "hardLimitExceeded": len(tex_ids) > 16,
        "textures": sorted(tex_ids)[:18],
      })
  return hits


def _classify_role(rel_parts: tuple[str, ...], filename: str) -> str:
  lowered = tuple(p.lower() for p in rel_parts)
  fname = filename.lower()
  if fname.endswith(".d.ts"):
    return "test_or_tooling"
  if any(
    p in {"tests", "test", "__tests__", "docs", "authoring", "experiments", "draco", "libs", "vendor"}
    for p in lowered
  ):
    return "test_or_tooling"
  if lowered and lowered[0] == "public":
    return "test_or_tooling"
  if any(p in {"tools", "scripts"} for p in lowered) or fname.startswith((
    "verify-",
    "test-",
    "test_",
    "serve.",
    "capture.",
    "build.",
    "esbuild.",
    "vite.config.",
    "vitest.config.",
    "rollup.config.",
    "playwright.config.",
  )):
    return "test_or_tooling"
  if fname.endswith((".test.ts", ".spec.ts", ".test.js", ".spec.js", ".test.mjs", "-test.mjs", "-test.js", "_test.mjs")):
    return "test_or_tooling"
  if "sim" in lowered or any(
    k in fname
    for k in (
      "simulation.",
      "physics.",
      "gunplay-3c.",
      "vehicle-core",
      "circuit.",
      "handling.",
      "race.",
      "race-features.",
      "racer.",
      "ranking.",
      "engine.",
    )
  ):
    return "sim"
  if "render" in lowered or any(
    k in fname
    for k in (
      "render-",
      "software-renderer",
      "scenery.",
      "coastal-space.",
      "world.",
      "scene.",
      "coast-layer",
      "coast-world",
      "webgpu-pipeline",
      "tsl-",
      "atmosphere",
      "ironline-vm",
      "hero-character",
    )
  ):
    return "render"
  return "other_runtime"


def _detect_gen(rel_posix: str, filename: str) -> str | None:
  lname = filename.lower()
  lrel = rel_posix.lower()
  for gen_key, prefixes in GEN_PREFIX_GROUPS.items():
    if lname.startswith(prefixes):
      return gen_key
  if "/quiet-family/" in lrel or lrel.startswith("asset-pipeline/quiet-family/"):
    return "gen1_legacy_or_quiet"
  return None


def _parse_named_symbols(clause: str | None) -> list[str]:
  if not clause:
    return []
  cleaned = re.sub(r"/\*[\s\S]*?\*/", " ", clause)
  symbols: list[str] = []
  brace_match = re.search(r"\{([^}]*)\}", cleaned)
  if brace_match:
    for raw_part in brace_match.group(1).split(","):
      token = raw_part.strip()
      if not token:
        continue
      if token.startswith("type "):
        token = token[5:].strip()
      token = token.split(" as ")[0].strip()
      if token and re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", token):
        symbols.append(token)
  prefix = cleaned.split("{")[0].strip().rstrip(",").strip()
  if prefix and not prefix.startswith("*"):
    if prefix.startswith("type "):
      prefix = prefix[5:].strip()
    if re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", prefix):
      symbols.append(prefix)
  return symbols


def _resolve_import_spec(
  importer_rel: str,
  spec: str,
  known_files: set[str],
) -> str | None:
  clean_spec = spec.split("?")[0].split("#")[0].strip()
  if not clean_spec:
    return None
  if clean_spec.startswith("/"):
    base_posix = clean_spec.lstrip("/")
  elif clean_spec.startswith("."):
    parent = Path(importer_rel).parent
    norm_parts: list[str] = []
    for part in (parent / clean_spec).as_posix().split("/"):
      if part in ("", "."):
        continue
      if part == "..":
        if norm_parts:
          norm_parts.pop()
      else:
        norm_parts.append(part)
    base_posix = "/".join(norm_parts)
  else:
    return None

  candidates = [base_posix]
  p_obj = Path(base_posix)
  if p_obj.suffix in (".js", ".mjs", ".cjs"):
    stem_posix = p_obj.with_suffix("").as_posix()
    for ext in (".ts", ".tsx", ".js", ".mjs", ".cjs"):
      candidates.append(stem_posix + ext)
  elif not p_obj.suffix:
    for ext in JS_TS_EXTS:
      candidates.append(base_posix + ext)
    for ext in (".ts", ".tsx", ".js", ".mjs"):
      candidates.append(f"{base_posix}/index{ext}")

  for cand in candidates:
    if cand in known_files:
      return cand
  return None


def _extract_imports(
  rel_posix: str,
  text: str,
  known_files: set[str],
) -> list[tuple[str, list[str], bool]]:
  edges: list[tuple[str, list[str], bool]] = []
  for match in STATIC_IMPORT_RE.finditer(text):
    clause, spec = match.group(1), match.group(2)
    target = _resolve_import_spec(rel_posix, spec, known_files)
    if target:
      edges.append((target, _parse_named_symbols(clause), False))
  for match in DYNAMIC_IMPORT_RE.finditer(text):
    spec = match.group(1)
    target = _resolve_import_spec(rel_posix, spec, known_files)
    if target:
      edges.append((target, [], True))
  return edges


def _discover_entrypoints(
  repo_dir: Path,
  known_files: set[str],
  runtime_files: set[str],
) -> list[str]:
  entrypoints: list[str] = []
  for html_file in sorted(repo_dir.glob("*.html")) + sorted(repo_dir.glob("*/*.html")):
    rel_html = html_file.relative_to(repo_dir).as_posix()
    if any(part in IGNORE_DIRS for part in Path(rel_html).parts):
      continue
    if Path(rel_html).parts[0].lower() in {"tests", "test", "docs", "experiments"}:
      continue
    html_text = html_file.read_text(encoding="utf-8", errors="ignore")
    for m in HTML_SCRIPT_SRC_RE.finditer(html_text):
      resolved = _resolve_import_spec(rel_html, m.group(1), known_files)
      if resolved and resolved in runtime_files and resolved not in entrypoints:
        entrypoints.append(resolved)

  conventional = (
    "src/boot.ts",
    "src/main.ts",
    "src/main.tsx",
    "src/main.js",
    "src/index.ts",
    "src/index.js",
    "src/client.ts",
    "src/capture/client.ts",
    "main.js",
    "main.ts",
    "index.js",
  )
  for cand in conventional:
    if cand in runtime_files and cand not in entrypoints:
      entrypoints.append(cand)

  # Custom bundler scripts (e.g. root build.mjs / esbuild.mjs / scripts/build.mjs concatenating or importing modules)
  custom_builders = (
    "build.mjs",
    "build.js",
    "build.ts",
    "build.cjs",
    "esbuild.mjs",
    "esbuild.js",
    "scripts/build.mjs",
    "scripts/build.js",
    "scripts/build.ts",
  )
  for b_rel in custom_builders:
    b_path = repo_dir / b_rel
    if not b_path.is_file():
      continue
    b_text = b_path.read_text(encoding="utf-8", errors="ignore")
    for target, _syms, _is_dyn in _extract_imports(b_rel, b_text, known_files):
      if target in runtime_files and target not in entrypoints:
        entrypoints.append(target)
    for lit_m in CUSTOM_BUILD_MODULE_LIT_RE.finditer(b_text):
      raw_spec = lit_m.group(1)
      norm_spec = raw_spec if raw_spec.startswith((".", "/")) else f"./{raw_spec}"
      resolved = _resolve_import_spec(b_rel, norm_spec, known_files)
      if resolved and resolved in runtime_files and resolved not in entrypoints:
        entrypoints.append(resolved)

  return entrypoints


def audit_repo(
  repo_dir: Path,
  *,
  max_render_to_sim_ratio: float = 8.0,
  max_render_files: int = 24,
  max_single_render_lines: int = 1500,
  max_shader_patch_sites: int = 12,
  max_single_glb_mib: float = 12.0,
  max_unreachable_runtime_lines: int = 400,
  max_dead_bundle_mib: float = 1.0,
) -> dict[str, Any]:
  if not repo_dir.exists():
    raise FileNotFoundError(f"Repository path does not exist: {repo_dir}")
  if not repo_dir.is_dir():
    raise ValueError(f"Target path is not a directory: {repo_dir}")

  all_repo_files: set[str] = set()
  code_texts: dict[str, str] = {}
  code_roles: dict[str, str] = {}
  code_lines: dict[str, int] = {}
  file_gens: dict[str, str | None] = {}

  sim_lines = 0
  sim_files = 0
  render_lines = 0
  render_files: list[tuple[str, int]] = []
  other_runtime_lines = 0

  on_before_compile_hits = 0
  chained_compile_hits = 0
  include_replace_hits = 0
  url_look_flag_hits = 0
  shader_patch_by_file: list[dict[str, Any]] = []
  detected_generations: dict[str, list[str]] = {k: [] for k in GEN_PREFIX_GROUPS}
  oversized_glbs: list[dict[str, Any]] = []
  total_glb_count = 0
  shadowed_candidate_names: set[str] = set()
  dead_shader_hooks: list[dict[str, Any]] = []
  redundant_cache_keys: list[dict[str, Any]] = []
  gtao_missing_underscore: list[dict[str, Any]] = []
  reverse_smoothsteps: list[dict[str, Any]] = []
  roughness_reads_metalness: list[dict[str, Any]] = []
  points_material_sites: list[dict[str, Any]] = []
  webgpu_texture_overflows: list[dict[str, Any]] = []
  double_beer_lambert_sites: list[dict[str, Any]] = []
  non_physical_light_decays: list[dict[str, Any]] = []
  reflector_hotspot_bleeds: list[dict[str, Any]] = []
  reflector_double_tonemap_crushes: list[dict[str, Any]] = []
  bake_proxy_occluder_scripts: list[dict[str, Any]] = []
  offline_vert_dark_bakes: list[dict[str, Any]] = []
  runtime_vert_dark_shaders: list[dict[str, Any]] = []
  brazier_flame_gen_emitters: list[dict[str, Any]] = []
  negative_mip_bias_shimmers: list[dict[str, Any]] = []
  linear_emissive_wet_blowouts: list[dict[str, Any]] = []
  stacked_muzzle_bloom_whiteouts: list[dict[str, Any]] = []
  oversized_rect_contact_ao_mats: list[dict[str, Any]] = []
  flat_ground_cad_aoe_blowouts: list[dict[str, Any]] = []
  muzzle_light_files: list[str] = []
  unclamped_metallic_casings: list[dict[str, Any]] = []
  coord_lerp_triplanar_streaks: list[dict[str, Any]] = []
  wet_normal_wipe_blocks: list[dict[str, Any]] = []
  mixamo_unapplied_scale_inversions: list[dict[str, Any]] = []
  super_unity_pbr_albedos: list[dict[str, Any]] = []
  unfiltered_char_box3_shrinks: list[dict[str, Any]] = []
  desynced_puddle_height_masks: list[dict[str, Any]] = []
  untextured_bmesh_rig_attachments: list[dict[str, Any]] = []
  wet_dielectric_missing_speculars: list[dict[str, Any]] = []
  root_locked_contact_ao_discs: list[dict[str, Any]] = []
  procedural_placeholder_loads: list[dict[str, Any]] = []
  static_url_refs_by_file: dict[str, list[dict[str, Any]]] = {}
  multipass_files: list[str] = []
  info_autoreset_false_files: list[str] = []
  info_render_reader_files: list[str] = []
  detected_subsystems: set[str] = set()

  for path in sorted(repo_dir.rglob("*")):
    rel = path.relative_to(repo_dir)
    if any(part in IGNORE_DIRS for part in rel.parts):
      continue
    if not path.is_file() or path.is_symlink():
      continue

    rel_posix = rel.as_posix()
    all_repo_files.add(rel_posix)
    suffix = path.suffix.lower()

    if suffix == ".glb":
      total_glb_count += 1
      size_mib = path.stat().st_size / (1024 * 1024)
      if size_mib > max_single_glb_mib:
        oversized_glbs.append({"file": rel_posix, "sizeMiB": round(size_mib, 2)})
      continue

    if suffix == ".py":
      py_text = path.read_text(encoding="utf-8", errors="ignore")
      if BAKE_CALL_PY_RE.search(py_text) and PROXY_OCCLUDER_PY_RE.search(py_text) and not GLTF_IMPORT_PY_RE.search(py_text):
        pm = PROXY_OCCLUDER_PY_RE.search(py_text)
        line_no = py_text[: pm.start()].count("\n") + 1 if pm else 1
        bake_proxy_occluder_scripts.append({
          "file": rel_posix,
          "line": line_no,
          "proxyToken": pm.group(0).strip() if pm else "proxy_occluder",
        })
      for vd_m in OFFLINE_BAKE_VERT_DARK_PY_RE.finditer(py_text):
        offline_vert_dark_bakes.append({
          "file": rel_posix,
          "line": py_text[: vd_m.start()].count("\n") + 1,
          "offlineFloor": float(vd_m.group(1)),
        })
      for aim_m in ARMATURE_INV_MATRIX_PY_RE.finditer(py_text):
        arm_var = aim_m.group(1)
        if re.search(rf"\.parent\s*=\s*{re.escape(arm_var)}\b", py_text) and "ARMATURE" in py_text:
          pre_win = py_text[max(0, aim_m.start() - 1200) : aim_m.start()]
          if not ARMATURE_SCALE_APPLY_PY_RE.search(pre_win):
            mixamo_unapplied_scale_inversions.append({
              "file": rel_posix,
              "line": py_text[: aim_m.start()].count("\n") + 1,
              "armatureVar": arm_var,
            })
      # Trap 29: Procedural bmesh cube/cone rig/gear attachments without any baked/image texture nodes
      if (
        not any(part.lower().startswith("test") for part in rel.parts)
        and "BSDF_PRINCIPLED" in py_text
        and BMESH_PRIMITIVE_RIG_PY_RE.search(py_text)
        and SKINNED_DEFORM_PY_RE.search(py_text)
        and not TEX_IMAGE_OR_BAKE_PY_RE.search(py_text)
      ):
        bm_hit = BMESH_PRIMITIVE_RIG_PY_RE.search(py_text)
        untextured_bmesh_rig_attachments.append({
          "file": rel_posix,
          "line": py_text[: bm_hit.start()].count("\n") + 1 if bm_hit else 1,
          "primitiveCall": bm_hit.group(0) if bm_hit else "bmesh_primitive",
        })
      continue

    if suffix not in CODE_EXTS:
      continue

    text = path.read_text(encoding="utf-8", errors="ignore")
    line_count = _count_lines(text)
    role = _classify_role(rel.parts, path.name)
    if (
      role == "other_runtime"
      and suffix in {".ts", ".tsx", ".js", ".mjs", ".cjs"}
      and DIRECT_RENDER_API_RE.search(text)
    ):
      role = "render"
    gen = _detect_gen(rel_posix, path.name)

    code_texts[rel_posix] = text
    code_roles[rel_posix] = role
    code_lines[rel_posix] = line_count
    file_gens[rel_posix] = gen

    for redirected in ROUTE_REDIRECT_CAND_RE.findall(text):
      shadowed_candidate_names.add(redirected)

    if role == "sim":
      sim_files += 1
      sim_lines += line_count
    elif role == "render":
      render_files.append((rel_posix, line_count))
      render_lines += line_count
      if gen in detected_generations:
        detected_generations[gen].append(rel_posix)
    elif role == "other_runtime":
      other_runtime_lines += line_count

    if role in {"sim", "render", "other_runtime"}:
      for sub_name, sub_re in SUBSYSTEM_PATTERNS.items():
        if sub_re.search(text):
          detected_subsystems.add(sub_name)
      if suffix in {".ts", ".tsx", ".js", ".mjs", ".cjs"}:
        for inc_m in SHADER_INCLUDE_CHUNK_RE.finditer(text):
          chunk_name = inc_m.group(1)
          if chunk_name not in THREE_R186_SHADER_CHUNKS:
            dead_shader_hooks.append({
              "file": rel_posix,
              "line": text[: inc_m.start()].count("\n") + 1,
              "missingChunk": chunk_name,
            })
        redundant_cache_keys.extend(_scan_redundant_cache_keys(rel_posix, text))
        roughness_reads_metalness.extend(_scan_roughness_before_metalness_traps(rel_posix, text))
        webgpu_texture_overflows.extend(_scan_webgpu_stage_texture_overflows(rel_posix, text))
        cleaned_shader_ts = _strip_js_comments(text)
        for dbl_m in DOUBLE_BEER_LAMBERT_RE.finditer(cleaned_shader_ts):
          tok = dbl_m.group(1) or dbl_m.group(2) or "trans"
          if re.search(r"(?:beer|trans|absorb|extinct|atten)", tok, re.IGNORECASE):
            double_beer_lambert_sites.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: dbl_m.start()].count("\n") + 1,
              "transmittanceVar": tok,
            })
        for ld_m in DYNAMIC_LIGHT_CTOR_DECAY_RE.finditer(cleaned_shader_ts):
          non_physical_light_decays.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: ld_m.start()].count("\n") + 1,
            "lightType": ld_m.group(1),
            "decay": float(ld_m.group(2)),
          })
        for ldp_m in DYNAMIC_LIGHT_PROP_DECAY_RE.finditer(cleaned_shader_ts):
          non_physical_light_decays.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: ldp_m.start()].count("\n") + 1,
            "lightType": "DynamicLight.decay",
            "decay": float(ldp_m.group(1)),
          })
        if REFLECTOR_USE_RE.search(cleaned_shader_ts) and REFLECTOR_TRANSPARENT_RE.search(cleaned_shader_ts):
          ug_m = ULTRA_GLOSS_WET_FLOOR_RE.search(cleaned_shader_ts) or ULTRA_GLOSS_PUDDLE_CONST_RE.search(cleaned_shader_ts)
          if ug_m:
            r_val = float(ug_m.group(1))
            reflector_hotspot_bleeds.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: ug_m.start()].count("\n") + 1,
              "underlyingWetRoughness": r_val,
            })
        if REFLECTOR_USE_RE.search(cleaned_shader_ts):
          for rc_m in REFLECTOR_REINHARD_PRECRUSH_RE.finditer(cleaned_shader_ts):
            reflector_double_tonemap_crushes.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: rc_m.start()].count("\n") + 1,
              "reflVar": rc_m.group(1),
              "reinhardKnee": float(rc_m.group(2)),
            })
        for ph_m in PROCEDURAL_PLACEHOLDER_GLB_LOAD_RE.finditer(cleaned_shader_ts):
          ph_glb = ph_m.group(1)
          if CHARACTER_OR_TRIM_NON_SWAP_PLACEHOLDER_RE.search(ph_glb):
            continue
          procedural_placeholder_loads.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: ph_m.start()].count("\n") + 1,
            "placeholderGlb": ph_glb,
          })
        rb_m = ROOT_BOOT_AO_ATTACH_RE.search(cleaned_shader_ts)
        if rb_m and not PER_FOOT_BOOT_AO_RE.search(cleaned_shader_ts):
          root_locked_contact_ao_discs.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: rb_m.start()].count("\n") + 1,
            "kind": "single_root_boot_ao_without_foot_bones",
            "symbol": rb_m.group(1),
          })
        sk_m = PROP_CONTACT_SKIRT_DEF_RE.search(cleaned_shader_ts)
        if sk_m and "CircleGeometry" in cleaned_shader_ts and "bakedArena" in cleaned_shader_ts and not PROP_CONTACT_SKIRT_GUARD_RE.search(cleaned_shader_ts):
          root_locked_contact_ao_discs.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: sk_m.start()].count("\n") + 1,
            "kind": "unguarded_prop_contact_skirt_under_baked_arena",
            "symbol": sk_m.group(0),
          })
        for rvd_m in RUNTIME_SHADER_VERT_DARK_RE.finditer(cleaned_shader_ts):
          runtime_vert_dark_shaders.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: rvd_m.start()].count("\n") + 1,
            "runtimeFloor": float(rvd_m.group(1)),
          })
        for bf_m in DUAL_GEN_BRAZIER_FLAME_TAG_RE.finditer(cleaned_shader_ts):
          ctx_win = cleaned_shader_ts[max(0, bf_m.start() - 220) : min(len(cleaned_shader_ts), bf_m.end() + 220)]
          if BRAZIER_EXCLUSIVE_GUARD_RE.search(ctx_win):
            continue
          brazier_flame_gen_emitters.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: bf_m.start()].count("\n") + 1,
            "emitterTag": bf_m.group(1),
          })
        for nmb_m in NEGATIVE_MIP_BIAS_SAMPLER_RE.finditer(cleaned_shader_ts):
          bias_val = float(nmb_m.group(2).replace(" ", ""))
          negative_mip_bias_shimmers.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: nmb_m.start()].count("\n") + 1,
            "sampler": nmb_m.group(1),
            "mipBias": bias_val,
          })
        for lew_m in LINEAR_EMISSIVE_WET_SHEEN_RE.finditer(cleaned_shader_ts):
          linear_emissive_wet_blowouts.append({
            "file": rel_posix,
            "line": cleaned_shader_ts[: lew_m.start()].count("\n") + 1,
            "wetTerm": lew_m.group(1),
          })
        if "AdditiveBlending" in cleaned_shader_ts:
          muzzle_children: list[str] = []
          first_muzzle_line = 1
          for mg_m in MUZZLE_FLAME_GROUP_ADD_RE.finditer(cleaned_shader_ts):
            if not muzzle_children:
              first_muzzle_line = cleaned_shader_ts[: mg_m.start()].count("\n") + 1
            for raw_arg in mg_m.group(2).split(","):
              tok_m = raw_arg.strip()
              if not tok_m or tok_m.endswith("AxialGroup") or tok_m.endswith("FlameGroup"):
                continue
              muzzle_children.append(tok_m)
          if len(muzzle_children) >= 4:
            stacked_muzzle_bloom_whiteouts.append({
              "file": rel_posix,
              "line": first_muzzle_line,
              "additiveLayerCount": len(muzzle_children),
              "layers": muzzle_children[:10],
            })
          for mso_m in MUZZLE_SPARK_OVERBRIGHT_HDR_RE.finditer(text):
            hdr_mult = float(mso_m.group(1))
            if hdr_mult > 2.5:
              stacked_muzzle_bloom_whiteouts.append({
                "file": rel_posix,
                "line": text[: mso_m.start()].count("\n") + 1,
                "kind": "overbright_additive_muzzle_spark_bokeh",
                "hdrMultiplier": hdr_mult,
              })
        for aop_m in OVERSIZED_AO_PAD_RE.finditer(cleaned_shader_ts):
          pad_v = float(aop_m.group(1))
          if pad_v >= 1.30:
            oversized_rect_contact_ao_mats.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: aop_m.start()].count("\n") + 1,
              "kind": "oversized_prop_ao_pad",
              "aoPad": pad_v,
            })
        for wba_m in WALL_BASE_AO_ARRAY_RE.finditer(cleaned_shader_ts):
          base_ln = cleaned_shader_ts[: wba_m.start()].count("\n") + 1
          for tup_m in WALL_BASE_AO_TUPLE_RE.finditer(wba_m.group(1)):
            aw_v, ad_v = float(tup_m.group(3)), float(tup_m.group(4))
            if max(aw_v, ad_v) >= 8.0:
              oversized_rect_contact_ao_mats.append({
                "file": rel_posix,
                "line": base_ln + wba_m.group(1)[: tup_m.start()].count("\n"),
                "kind": "oversized_wall_divider_ao_strip",
                "widthM": aw_v,
                "depthM": ad_v,
              })
        if "CircleGeometry" in cleaned_shader_ts or "RingGeometry" in cleaned_shader_ts:
          for zb_m in ZONE_BOUNCE_INTENSITY_RE.finditer(cleaned_shader_ts):
            cand_cd = float(zb_m.group(2))
            zb_var = zb_m.group(1)
            ctx_zb = cleaned_shader_ts[max(0, zb_m.start() - 260) : min(len(cleaned_shader_ts), zb_m.end() + 180)]
            pos_y_m = re.search(
              rf"\b{re.escape(zb_var)}\.position\.set\s*\([^,]+,\s*(-?\d+(?:\.\d+)?)\s*,",
              ctx_zb,
            )
            light_h = max(0.30, float(pos_y_m.group(1))) if pos_y_m else 1.0
            ground_lux = cand_cd / (light_h * light_h)
            torso_dist = max(abs(light_h - 1.45), 0.45)
            torso_lux = cand_cd / (torso_dist * torso_dist)
            if cand_cd >= 80.0 and ground_lux >= 65.0:
              flat_ground_cad_aoe_blowouts.append({
                "file": rel_posix,
                "line": cleaned_shader_ts[: zb_m.start()].count("\n") + 1,
                "kind": "high_candela_ground_aoe_bounce_blowout",
                "lightVar": zb_var,
                "intensityCd": cand_cd,
                "heightM": round(light_h, 2),
                "groundIlluminance": round(ground_lux, 1),
              })
            elif cand_cd >= 45.0 and 0.45 <= light_h <= 2.60 and torso_lux >= 110.0:
              flat_ground_cad_aoe_blowouts.append({
                "file": rel_posix,
                "line": cleaned_shader_ts[: zb_m.start()].count("\n") + 1,
                "kind": "hero_torso_aoe_faction_color_bleed",
                "lightVar": zb_var,
                "intensityCd": cand_cd,
                "heightM": round(light_h, 2),
                "torsoIlluminance": round(torso_lux, 1),
              })
          for hv_m in HIDDEN_3D_AOE_VOLUME_RE.finditer(cleaned_shader_ts):
            flat_ground_cad_aoe_blowouts.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: hv_m.start()].count("\n") + 1,
              "kind": "disabled_3d_aoe_volume_spire",
              "meshVar": hv_m.group(1),
            })
        if MUZZLE_LIGHT_DEF_RE.search(cleaned_shader_ts):
          muzzle_light_files.append(rel_posix)
        for mc_m in METALLIC_CASING_MAT_RE.finditer(text):
          mat_var = mc_m.group(1)
          mat_props = mc_m.group(2)
          met_m = CASING_METALNESS_HIGH_RE.search(mat_props)
          if met_m:
            trail_win = text[mc_m.end() : min(len(text), mc_m.end() + 950)]
            if not CASING_HDR_CLAMP_GUARD_RE.search(trail_win):
              unclamped_metallic_casings.append({
                "file": rel_posix,
                "line": text[: mc_m.start()].count("\n") + 1,
                "materialVar": mat_var,
                "metalness": float(met_m.group(1)),
              })
        for saw_m in SINGLE_AXIS_WALL_TERNARY_RE.finditer(text):
          win_saw = text[saw_m.start() : min(len(text), saw_m.end() + 1800)]
          # Flag if single-axis wp/wpBase UV is still fed into texture2D() (exempt only when 100% migrated to 3-sample triplanar)
          if "sampleTri" not in win_saw or re.search(r"\btexture2D\s*\(\s*\w+\s*,\s*wp", win_saw):
            coord_lerp_triplanar_streaks.append({
              "file": rel_posix,
              "line": text[: saw_m.start()].count("\n") + 1,
              "kind": "single_axis_binary_ternary_wall_uv",
            })
        for ucl_m in UV_COORD_LERP_TRIPLANAR_RE.finditer(text):
          coord_lerp_triplanar_streaks.append({
            "file": rel_posix,
            "line": text[: ucl_m.start()].count("\n") + 1,
            "kind": "uv_coord_lerp_45deg_streak",
          })
        for wnw_m in WET_NORMAL_SCALE_WIPE_RE.finditer(text):
          wet_normal_wipe_blocks.append({
            "file": rel_posix,
            "line": text[: wnw_m.start()].count("\n") + 1,
            "kind": "wet_normal_scale_under_0_25",
            "minNormalScale": float(wnw_m.group(1)),
            "wetTerm": wnw_m.group(2),
          })
        for wfw_m in WET_FLAT_NORMAL_WIPE_RE.finditer(text):
          wet_normal_wipe_blocks.append({
            "file": rel_posix,
            "line": text[: wfw_m.start()].count("\n") + 1,
            "kind": "wet_tangent_normal_flattened_to_z",
            "wetTerm": wfw_m.group(1),
            "flattenWeight": float(wfw_m.group(2)),
          })
        # Trap 26: Super-unity (>1.04) PBR diffuse albedo violating Lambertian energy conservation
        for suc_m in SUPER_UNITY_COLOR_SETRGB_RE.finditer(cleaned_shader_ts):
          owner_tok = suc_m.group(1)
          cr, cg, cb = float(suc_m.group(2)), float(suc_m.group(3)), float(suc_m.group(4))
          peak_c = max(cr, cg, cb)
          if peak_c > 1.04 and not re.search(r"(?:scratch|spark|flash|glow|beam|trail|vfx|particle|light|sky|sun)", owner_tok, re.IGNORECASE):
            ctx_suc = cleaned_shader_ts[max(0, suc_m.start() - 75) : min(len(cleaned_shader_ts), suc_m.end() + 135)]
            if not re.search(r"(?:isRune|isGlow|isEmissive|MeshBasicMaterial|PointsMaterial|SpriteMaterial|emissive\.set(?:Hex|RGB)\s*\(\s*(?!0x000000\b))", ctx_suc):
              super_unity_pbr_albedos.append({
                "file": rel_posix,
                "line": cleaned_shader_ts[: suc_m.start()].count("\n") + 1,
                "kind": "color_setrgb_over_1_04",
                "target": owner_tok,
                "maxChannel": round(peak_c, 3),
              })
        for sud_m in SUPER_UNITY_DIFFUSE_MULT_RE.finditer(text):
          mult_v = float(sud_m.group(1))
          if mult_v >= 1.30:
            super_unity_pbr_albedos.append({
              "file": rel_posix,
              "line": text[: sud_m.start()].count("\n") + 1,
              "kind": "map_fragment_diffuse_mult_over_1_30",
              "multiplier": mult_v,
            })
        # Trap 27: Unfiltered whole-scene Box3.setFromObject() in character height normalization
        for chd_m in CHAR_HEIGHT_DIV_RE.finditer(cleaned_shader_ts):
          win_ch = cleaned_shader_ts[max(0, chd_m.start() - 620) : chd_m.end() + 80]
          if ".setFromObject(" in win_ch and re.search(r"(?:soldier|hero|champion|operator|character|avatar)", win_ch, re.IGNORECASE):
            if not re.search(r"\.traverse\s*\([\s\S]{0,360}?(?:weapon|rifle|gun|spear|staff|sword|shield|armorkit|crest|attachment)", win_ch, re.IGNORECASE):
              unfiltered_char_box3_shrinks.append({
                "file": rel_posix,
                "line": cleaned_shader_ts[: chd_m.start()].count("\n") + 1,
                "targetHeightExpr": chd_m.group(1),
                "heightVar": chd_m.group(2),
              })
        # Trap 28: Planar puddle Reflector height-mask desync from cobblestone/grout heightfield
        if PUDDLE_REFLECTOR_DEF_RE.search(cleaned_shader_ts) and "new Reflector(" in cleaned_shader_ts:
          if re.search(r"(?:uCobbleHeight|cobbleHeight|stoneHeight)", cleaned_shader_ts):
            for pr_m in re.finditer(r"\bpuddleShader\b[\s\S]{0,4800}?new\s+Reflector\s*\(", cleaned_shader_ts):
              puddle_blk = pr_m.group(0)
              frag_m = re.search(r"\bfragmentShader\s*:\s*([`'\"][\s\S]*?[`'\"])\s*(?:,|\})", puddle_blk)
              frag_src = frag_m.group(1) if frag_m else puddle_blk
              if not re.search(r"(?:stoneH|uCobbleHeight|groutMask|crownBreakup|cobbleHeight)", frag_src):
                desynced_puddle_height_masks.append({
                  "file": rel_posix,
                  "line": cleaned_shader_ts[: pr_m.start()].count("\n") + 1,
                  "kind": "puddle_reflector_missing_cobble_height_blend",
                })
        # Trap 30: Damped dielectric MeshPhysical(Node)Material lowering wet roughness without lifting specularIntensityNode
        for dpm_m in DAMPED_PHYSICAL_MAT_RE.finditer(cleaned_shader_ts):
          blk_end = cleaned_shader_ts.find("return mat", dpm_m.end())
          if blk_end == -1 or blk_end - dpm_m.start() > 5200:
            blk_end = min(len(cleaned_shader_ts), dpm_m.end() + 4200)
          mat_win = cleaned_shader_ts[dpm_m.start() : blk_end]
          wet_m = WET_LOW_ROUGH_MIX_RE.search(mat_win)
          if wet_m and not WET_SPECULAR_LIFT_RE.search(mat_win):
            wet_dielectric_missing_speculars.append({
              "file": rel_posix,
              "line": cleaned_shader_ts[: dpm_m.start() + wet_m.start()].count("\n") + 1,
              "drySpecularIntensity": float(dpm_m.group(1)),
              "wetRoughness": float(wet_m.group(1)),
              "wetMask": wet_m.group(2),
            })
        if MULTIPASS_PIPELINE_RE.search(text):
          multipass_files.append(rel_posix)
        if INFO_AUTORESET_FALSE_RE.search(text):
          info_autoreset_false_files.append(rel_posix)
        if INFO_RENDER_READ_RE.search(text):
          info_render_reader_files.append(rel_posix)
        for gtao_m in GTAO_SUBCLASS_RE.finditer(text):
          cls_name = gtao_m.group(1)
          cls_block = _extract_balanced_brace_block(text, gtao_m.end() - 1)
          has_plain = bool(re.search(r"(?<![A-Za-z0-9_$])overrideVisibility\s*\(", cls_block))
          has_under = bool(re.search(r"\b_overrideVisibility\s*\(", cls_block))
          if has_plain and not has_under:
            gtao_missing_underscore.append({
              "file": rel_posix,
              "line": text[: gtao_m.start()].count("\n") + 1,
              "className": cls_name,
            })
        text_lines = text.splitlines()
        for sm_m in GLSL_SMOOTHSTEP_LIT_RE.finditer(text):
          edge0 = float(sm_m.group(1))
          edge1 = float(sm_m.group(2))
          if edge0 >= edge1:
            line_idx = text[: sm_m.start()].count("\n")
            line_start_pos = text.rfind("\n", 0, sm_m.start()) + 1
            col_pos = sm_m.start() - line_start_pos
            raw_line = text_lines[line_idx] if line_idx < len(text_lines) else ""
            c_idx = raw_line.find("//")
            if c_idx != -1 and c_idx < col_pos:
              continue
            if raw_line.lstrip().startswith("*"):
              continue
            reverse_smoothsteps.append({
              "file": rel_posix,
              "line": line_idx + 1,
              "edge0": edge0,
              "edge1": edge1,
            })
        if role == "render":
          for pm_m in POINTS_MATERIAL_RE.finditer(text):
            points_material_sites.append({
              "file": rel_posix,
              "line": text[: pm_m.start()].count("\n") + 1,
            })
        for url_m in STATIC_ASSET_URL_RE.finditer(text):
          raw_rel_asset = url_m.group(1)
          cand_asset = (repo_dir / Path(rel_posix).parent / raw_rel_asset).resolve()
          try:
            asset_rel_posix = cand_asset.relative_to(repo_dir.resolve()).as_posix()
          except ValueError:
            continue
          size_bytes = cand_asset.stat().st_size if cand_asset.is_file() else 0
          static_url_refs_by_file.setdefault(rel_posix, []).append({
            "importer": rel_posix,
            "line": text[: url_m.start()].count("\n") + 1,
            "asset": asset_rel_posix,
            "bytes": size_bytes,
          })

    if role in {"render", "other_runtime"}:
      obc = len(ON_BEFORE_COMPILE_RE.findall(text))
      chained = len(CHAINED_COMPILE_RE.findall(text))
      inc = len(SHADER_INCLUDE_REPLACE_RE.findall(text))
      on_before_compile_hits += obc
      chained_compile_hits += chained
      include_replace_hits += inc
      url_look_flag_hits += len(LOOK_FLAG_RE.findall(text))
      if obc + inc > 0:
        shader_patch_by_file.append({
          "file": rel_posix,
          "patches": obc + inc,
          "onBeforeCompile": obc,
          "includeReplace": inc,
          "chainedWrappers": chained,
        })

  runtime_files = {
    rel_p for rel_p, role in code_roles.items() if role in {"sim", "render", "other_runtime"}
  }
  if not runtime_files:
    raise ValueError(f"No runtime game source files found under: {repo_dir}")

  # Build import graph across all JS/TS modules (runtime + tests)
  import_edges: dict[str, list[tuple[str, list[str], bool]]] = {}
  for rel_p, text in code_texts.items():
    if Path(rel_p).suffix.lower() in {".ts", ".tsx", ".js", ".mjs", ".cjs"}:
      import_edges[rel_p] = _extract_imports(rel_p, text, all_repo_files)

  entrypoints = _discover_entrypoints(repo_dir, all_repo_files, runtime_files)
  reachable_runtime: set[str] = set()
  shadowed_runtime_files: set[str] = set()

  if entrypoints:
    queue: deque[str] = deque(entrypoints)
    while queue:
      curr = queue.popleft()
      if curr in reachable_runtime:
        continue
      reachable_runtime.add(curr)
      for target, _syms, is_dyn in import_edges.get(curr, []):
        if target not in runtime_files:
          continue
        # If a dynamic candidate branch is unconditionally redirected in route resolution, mark shadowed
        is_shadowed_cand = any(
          f"candidates/{cand}/" in target for cand in shadowed_candidate_names
        )
        if is_dyn and is_shadowed_cand:
          shadowed_runtime_files.add(target)
          continue
        if target not in reachable_runtime:
          queue.append(target)

  # Expand transitive closure of route-shadowed candidate trees so we measure full dead tree size
  if shadowed_runtime_files:
    sq: deque[str] = deque(list(shadowed_runtime_files))
    while sq:
      sc = sq.popleft()
      for target, _syms, _is_dyn in import_edges.get(sc, []):
        if target in runtime_files and target not in reachable_runtime and target not in shadowed_runtime_files:
          shadowed_runtime_files.add(target)
          sq.append(target)

  unreachable_runtime = (
    sorted(runtime_files - reachable_runtime) if entrypoints else []
  )
  unreachable_runtime_lines = sum(code_lines.get(f, 0) for f in unreachable_runtime)

  # Detect Cross-Generation Domain Coupling (non-Gen1 runtime modules importing Gen1 legacy modules)
  cross_gen_edges: list[dict[str, Any]] = []
  shared_gen1_symbols: dict[str, set[str]] = {}
  for src_file in sorted(runtime_files):
    src_gen = file_gens.get(src_file)
    if src_gen == "gen1_legacy_or_quiet":
      continue
    for target, syms, _is_dyn in import_edges.get(src_file, []):
      if file_gens.get(target) == "gen1_legacy_or_quiet":
        cross_gen_edges.append({
          "importer": src_file,
          "importerGen": src_gen or "core_runtime",
          "legacyTarget": target,
          "symbols": syms,
        })
        if syms:
          shared_gen1_symbols.setdefault(target, set()).update(syms)

  # Detect Test-Locked Legacy or Unreachable Modules
  unreachable_set = set(unreachable_runtime)
  test_locked_legacy: list[dict[str, str]] = []
  for test_file, role in sorted(code_roles.items()):
    if role != "test_or_tooling":
      continue
    for target, _syms, _is_dyn in import_edges.get(test_file, []):
      if file_gens.get(target) == "gen1_legacy_or_quiet" or target in unreachable_set:
        test_locked_legacy.append({
          "testOrToolFile": test_file,
          "lockedModule": target,
          "reason": "gen1_legacy" if file_gens.get(target) == "gen1_legacy_or_quiet" else "unreachable_runtime",
        })

  render_files.sort(key=lambda item: -item[1])
  shader_patch_by_file.sort(key=lambda item: -item["patches"])
  active_gens = [k for k, v in detected_generations.items() if v]
  ratio = round(render_lines / max(sim_lines, 1), 2)
  shader_patch_total = on_before_compile_hits + include_replace_hits
  monolith_files = [
    {"file": f, "lines": n} for f, n in render_files if n > max_single_render_lines
  ]

  findings: list[dict[str, str]] = []
  if sim_lines == 0 or ratio > max_render_to_sim_ratio:
    findings.append({
      "code": "SIM_TO_RENDER_INVERSION",
      "severity": "error",
      "detail": (
        f"render_lines={render_lines} vs sim_lines={sim_lines} "
        f"(ratio={ratio}x > {max_render_to_sim_ratio}x). "
        "Freeze visual micro-tuning and deepen core gameplay/3C simulation first."
      ),
    })

  if len(active_gens) >= 2 or len(render_files) > max_render_files or monolith_files:
    findings.append({
      "code": "MULTI_GEN_RENDER_LAYERING",
      "severity": "error" if (len(active_gens) >= 3 or monolith_files) else "warning",
      "detail": (
        f"render_file_count={len(render_files)} (limit {max_render_files}), "
        f"coexisting_generations={len(active_gens)} ({active_gens}), "
        f"monoliths_over_{max_single_render_lines}L={len(monolith_files)}, "
        f"url_look_flags={url_look_flag_hits}. "
        "Enforce single-truth render architecture and Deprecate-on-Replace via Git."
      ),
    })

  if shader_patch_total > max_shader_patch_sites:
    findings.append({
      "code": "SHADER_PATCH_INVOLUTION",
      "severity": "error" if shader_patch_total > max_shader_patch_sites * 2 else "warning",
      "detail": (
        f"shader_patch_sites={shader_patch_total} "
        f"(onBeforeCompile={on_before_compile_hits}, includeReplace={include_replace_hits}, "
        f"chainedWrappers={chained_compile_hits} > limit {max_shader_patch_sites}). "
        "Stop stacking WebGL2 GLSL string patches; move material fixes to Blender baking or TSL nodes."
      ),
    })

  if cross_gen_edges:
    findings.append({
      "code": "CROSS_GEN_DOMAIN_COUPLING",
      "severity": "warning" if len(cross_gen_edges) < 4 else "error",
      "detail": (
        f"{len(cross_gen_edges)} active runtime module(s) import symbols directly from Gen-1 legacy "
        f"modules (e.g. {cross_gen_edges[0]['importer']} -> {cross_gen_edges[0]['legacyTarget']}), "
        f"with {len(test_locked_legacy)} test/tool lock(s). Extract pure terrain/spatial math before deleting Gen-1."
      ),
    })

  if unreachable_runtime_lines > max_unreachable_runtime_lines:
    findings.append({
      "code": "UNREACHABLE_RUNTIME_DEBT",
      "severity": "warning" if unreachable_runtime_lines < 2000 else "error",
      "detail": (
        f"{len(unreachable_runtime)} runtime file(s) ({unreachable_runtime_lines} lines, "
        f"route-shadowed={len(shadowed_runtime_files)}) are unreachable from active entrypoints {entrypoints[:4]}."
      ),
    })

  if oversized_glbs:
    findings.append({
      "code": "RUNTIME_GLB_BLOAT",
      "severity": "warning",
      "detail": (
        f"{len(oversized_glbs)} runtime .glb file(s) exceed {max_single_glb_mib} MiB: "
        f"{oversized_glbs[:5]}"
      ),
    })

  reachable_check_set = reachable_runtime if entrypoints else runtime_files
  active_multipass = [f for f in multipass_files if f in reachable_check_set]
  active_info_readers = [f for f in info_render_reader_files if f in reachable_check_set]
  missing_autoreset_trap = bool(
    active_multipass and active_info_readers and not info_autoreset_false_files
  )

  # Trap 12: Cross-reference on-disk CC0 high-detail models against reachable runtime references & active placeholder GLB loads
  reachable_concat_lower = "\n".join(code_texts.get(f, "") for f in sorted(reachable_check_set)).lower()
  unmounted_cc0_models: list[str] = []
  seen_cc0_stems: set[str] = set()
  for repo_fp in sorted(all_repo_files):
    cc0_m = ON_DISK_CC0_MODEL_RE.search(repo_fp)
    if not cc0_m:
      continue
    stem = cc0_m.group(1)
    stem_low = stem.lower()
    if stem_low in seen_cc0_stems:
      continue
    seen_cc0_stems.add(stem_low)
    if stem_low not in reachable_concat_lower and Path(repo_fp).name.lower() not in reachable_concat_lower:
      unmounted_cc0_models.append(repo_fp)

  active_placeholder_loads = [
    item for item in procedural_placeholder_loads if item["file"] in reachable_check_set
  ]
  unmounted_cc0_placeholder_swaps: list[dict[str, Any]] = []
  if unmounted_cc0_models and active_placeholder_loads:
    for item in active_placeholder_loads[:8]:
      unmounted_cc0_placeholder_swaps.append({
        **item,
        "unmountedCc0Candidates": unmounted_cc0_models[:6],
      })
  active_root_contact_ao_discs = [
    item for item in root_locked_contact_ao_discs if item["file"] in reachable_check_set
  ]
  active_runtime_vert_dark = [
    item for item in runtime_vert_dark_shaders if item["file"] in reachable_check_set
  ]
  double_vertical_value_darkenings: list[dict[str, Any]] = []
  if offline_vert_dark_bakes and active_runtime_vert_dark:
    off0 = offline_vert_dark_bakes[0]
    for rt_item in active_runtime_vert_dark:
      double_vertical_value_darkenings.append({
        "offlineBakeFile": off0["file"],
        "offlineBakeLine": off0["line"],
        "offlineFloor": off0["offlineFloor"],
        "runtimeFile": rt_item["file"],
        "runtimeLine": rt_item["line"],
        "runtimeFloor": rt_item["runtimeFloor"],
        "compoundedFloor": round(off0["offlineFloor"] * rt_item["runtimeFloor"], 4),
      })

  active_brazier_emitters = [
    item for item in brazier_flame_gen_emitters if item["file"] in reachable_check_set
  ]
  distinct_brazier_files = {item["file"] for item in active_brazier_emitters}
  distinct_brazier_tags = {item["emitterTag"] for item in active_brazier_emitters}
  dual_gen_brazier_flame_leaks: list[dict[str, Any]] = (
    active_brazier_emitters if (len(distinct_brazier_files) >= 2 and len(distinct_brazier_tags) >= 2) else []
  )

  active_negative_mip_biases = [
    item for item in negative_mip_bias_shimmers if item["file"] in reachable_check_set
  ]
  active_linear_emissive_wet = [
    item for item in linear_emissive_wet_blowouts if item["file"] in reachable_check_set
  ]
  active_stacked_muzzle_bloom = [
    item for item in stacked_muzzle_bloom_whiteouts if item["file"] in reachable_check_set
  ]
  active_oversized_rect_ao = [
    item for item in oversized_rect_contact_ao_mats if item["file"] in reachable_check_set
  ]
  active_flat_cad_aoe = [
    item for item in flat_ground_cad_aoe_blowouts if item["file"] in reachable_check_set
  ]
  has_active_muzzle_light = any(f in reachable_check_set for f in muzzle_light_files)
  active_muzzle_casing_blowouts = (
    [item for item in unclamped_metallic_casings if item["file"] in reachable_check_set]
    if (has_active_muzzle_light and active_multipass)
    else []
  )
  active_coord_lerp_triplanar = [
    item for item in coord_lerp_triplanar_streaks if item["file"] in reachable_check_set
  ]
  active_wet_normal_wipes = [
    item for item in wet_normal_wipe_blocks if item["file"] in reachable_check_set
  ]
  active_super_unity_albedos = [
    item for item in super_unity_pbr_albedos if item["file"] in reachable_check_set
  ]
  active_char_box3_shrinks = [
    item for item in unfiltered_char_box3_shrinks if item["file"] in reachable_check_set
  ]
  active_desynced_puddle_masks = [
    item for item in desynced_puddle_height_masks if item["file"] in reachable_check_set
  ]
  active_wet_missing_speculars = [
    item for item in wet_dielectric_missing_speculars if item["file"] in reachable_check_set
  ]

  silent_traps_summary = {
    "deadShaderIncludeHooks": dead_shader_hooks,
    "redundantCacheKeyParams": redundant_cache_keys,
    "multiPassInfoAutoResetMissing": {
      "triggered": missing_autoreset_trap,
      "multiPassFiles": active_multipass[:6],
      "infoRenderReaders": active_info_readers[:6],
    },
    "gtaoSubclassMissingUnderscore": gtao_missing_underscore,
    "reverseGlslSmoothsteps": reverse_smoothsteps,
    "roughnessMapReadsMetalnessFactor": roughness_reads_metalness,
    "pointsMaterialIn3dRender": points_material_sites,
    "webgpuStageTextureOverflows": webgpu_texture_overflows,
    "doubleBeerLambertExtinction": double_beer_lambert_sites,
    "nonPhysicalDynamicLightDecays": non_physical_light_decays,
    "semiTransparentReflectorHotspotBleeds": reflector_hotspot_bleeds,
    "reflectorDoubleTonemapCrushes": reflector_double_tonemap_crushes,
    "bakeProxyOccluderScripts": bake_proxy_occluder_scripts,
    "unmountedCc0PlaceholderSwaps": unmounted_cc0_placeholder_swaps,
    "rootLockedContactAoDiscs": active_root_contact_ao_discs,
    "doubleVerticalValueDarkenings": double_vertical_value_darkenings,
    "dualGenBrazierFlameLeaks": dual_gen_brazier_flame_leaks,
    "negativeMipBiasTerrainShimmers": active_negative_mip_biases,
    "linearEmissiveWetSheenBlowouts": active_linear_emissive_wet,
    "stackedAdditiveMuzzleBloomWhiteouts": active_stacked_muzzle_bloom,
    "oversizedRectangularContactAoMats": active_oversized_rect_ao,
    "flatGroundCadRingAoeBlowouts": active_flat_cad_aoe,
    "nearFieldMuzzleLightMetallicCasingBlowouts": active_muzzle_casing_blowouts,
    "coordLerpOrSingleAxisTriplanarStreaks": active_coord_lerp_triplanar,
    "wetNormalWipePlasticBlocks": active_wet_normal_wipes,
    "mixamoUnappliedScaleParentInversions": mixamo_unapplied_scale_inversions,
    "superUnityPbrDiffuseAlbedos": active_super_unity_albedos,
    "unfilteredCharacterBox3HeightShrinks": active_char_box3_shrinks,
    "desyncedPuddleReflectorHeightMasks": active_desynced_puddle_masks,
    "untexturedBmeshRigAttachments": untextured_bmesh_rig_attachments,
    "wetDielectricMissingSpecularIntensities": active_wet_missing_speculars,
  }
  total_silent_traps = (
    len(dead_shader_hooks)
    + len(redundant_cache_keys)
    + (1 if missing_autoreset_trap else 0)
    + len(gtao_missing_underscore)
    + len(reverse_smoothsteps)
    + len(roughness_reads_metalness)
    + len(points_material_sites)
    + len(webgpu_texture_overflows)
    + len(double_beer_lambert_sites)
    + len(non_physical_light_decays)
    + len(reflector_hotspot_bleeds)
    + len(reflector_double_tonemap_crushes)
    + len(bake_proxy_occluder_scripts)
    + len(unmounted_cc0_placeholder_swaps)
    + len(active_root_contact_ao_discs)
    + len(double_vertical_value_darkenings)
    + len(dual_gen_brazier_flame_leaks)
    + len(active_negative_mip_biases)
    + len(active_linear_emissive_wet)
    + len(active_stacked_muzzle_bloom)
    + len(active_oversized_rect_ao)
    + len(active_flat_cad_aoe)
    + len(active_muzzle_casing_blowouts)
    + len(active_coord_lerp_triplanar)
    + len(active_wet_normal_wipes)
    + len(mixamo_unapplied_scale_inversions)
    + len(active_super_unity_albedos)
    + len(active_char_box3_shrinks)
    + len(active_desynced_puddle_masks)
    + len(untextured_bmesh_rig_attachments)
    + len(active_wet_missing_speculars)
  )
  if total_silent_traps > 0:
    trap_severity = (
      "error"
      if (
        dead_shader_hooks
        or gtao_missing_underscore
        or reverse_smoothsteps
        or roughness_reads_metalness
        or any(h.get("hardLimitExceeded") for h in webgpu_texture_overflows)
        or double_beer_lambert_sites
        or bake_proxy_occluder_scripts
      )
      else "warning"
    )
    findings.append({
      "code": "THREEJS_SILENT_RUNTIME_TRAPS",
      "severity": trap_severity,
      "detail": (
        f"dead_r186_include_hooks={len(dead_shader_hooks)}, "
        f"redundant_cache_key_factories={len(redundant_cache_keys)}, "
        f"multipass_missing_info_autoreset_false={missing_autoreset_trap}, "
        f"gtao_dead_override_visibility={len(gtao_missing_underscore)}, "
        f"reverse_glsl_or_wgsl_smoothsteps={len(reverse_smoothsteps)}, "
        f"roughness_reads_metalness_order_traps={len(roughness_reads_metalness)}, "
        f"points_material_3d_sites={len(points_material_sites)}, "
        f"webgpu_stage_texture_overflows={len(webgpu_texture_overflows)}, "
        f"double_beer_lambert_extinctions={len(double_beer_lambert_sites)}, "
        f"non_physical_light_decays={len(non_physical_light_decays)}, "
        f"reflector_hotspot_bleeds={len(reflector_hotspot_bleeds)}, "
        f"reflector_double_tonemap_crushes={len(reflector_double_tonemap_crushes)}, "
        f"bake_proxy_occluder_scripts={len(bake_proxy_occluder_scripts)}, "
        f"unmounted_cc0_placeholder_swaps={len(unmounted_cc0_placeholder_swaps)}, "
        f"root_locked_contact_ao_discs={len(active_root_contact_ao_discs)}, "
        f"double_vertical_value_darkenings={len(double_vertical_value_darkenings)}, "
        f"dual_gen_brazier_flame_leaks={len(dual_gen_brazier_flame_leaks)}, "
        f"negative_mip_bias_terrain_shimmers={len(active_negative_mip_biases)}, "
        f"linear_emissive_wet_sheen_blowouts={len(active_linear_emissive_wet)}, "
        f"stacked_additive_muzzle_bloom_whiteouts={len(active_stacked_muzzle_bloom)}, "
        f"oversized_rectangular_contact_ao_mats={len(active_oversized_rect_ao)}, "
        f"flat_ground_cad_ring_aoe_blowouts={len(active_flat_cad_aoe)}, "
        f"near_field_muzzle_light_metallic_casing_blowouts={len(active_muzzle_casing_blowouts)}, "
        f"coord_lerp_or_single_axis_triplanar_streaks={len(active_coord_lerp_triplanar)}, "
        f"wet_normal_wipe_plastic_blocks={len(active_wet_normal_wipes)}, "
        f"mixamo_unapplied_scale_parent_inversions={len(mixamo_unapplied_scale_inversions)}, "
        f"super_unity_pbr_diffuse_albedos={len(active_super_unity_albedos)}, "
        f"unfiltered_character_box3_height_shrinks={len(active_char_box3_shrinks)}, "
        f"desynced_puddle_reflector_height_masks={len(active_desynced_puddle_masks)}, "
        f"untextured_bmesh_rig_attachments={len(untextured_bmesh_rig_attachments)}, "
        f"wet_dielectric_missing_specular_intensities={len(active_wet_missing_speculars)}. "
        "Fix silent no-op hooks, reverse GLSL/WGSL smoothstep(high,low,x) UB, <roughnessmap> metalnessFactor ordering, "
        "WebGPU >14 fragment texture sampler overflow, double-extinction Beer-Lambert water mix(), "
        "unmounted on-disk CC0 assets while loading procedural placeholder GLBs, single-root bootAo discs, "
        "offline-bake x runtime-shader double vertical darkening, dual-gen co-mounted brazier flames, "
        "offline Cycles proxy-box occluders (use --input-glb real meshes), "
        "3D PointsMaterial stippling, and set renderer.info.autoReset=false."
      ),
    })

  # Audit static bundler new URL(..., import.meta.url) dead / dual-generation co-bundled asset bloat
  repo_uses_cc0_benchmarks = any(
    "/cc0-benchmarks/" in code_texts.get(f, "") for f in reachable_check_set
  )
  total_static_bundled_bytes = 0
  seen_total_assets: set[str] = set()
  superseded_bundled_assets: dict[str, dict[str, Any]] = {}
  for imp_file, refs in sorted(static_url_refs_by_file.items()):
    imp_text = code_texts.get(imp_file, "")
    module_has_newer_gen = bool(NEWER_GEN_ASSET_HINT_RE.search(imp_text))
    is_unreachable_imp = imp_file in unreachable_set
    for ref in refs:
      asset_path = ref["asset"]
      b_size = int(ref["bytes"])
      if asset_path not in seen_total_assets:
        seen_total_assets.add(asset_path)
        total_static_bundled_bytes += b_size
      reason: str | None = None
      if is_unreachable_imp:
        reason = "unreachable_module_static_url"
      elif module_has_newer_gen and not NEWER_GEN_ASSET_HINT_RE.search(asset_path):
        reason = "same_module_dual_gen_superseded"
      elif (
        repo_uses_cc0_benchmarks
        and len(active_gens) >= 2
        and (
          file_gens.get(imp_file) == "gen1_legacy_or_quiet"
          or LEGACY_FALLBACK_ASSET_DIR_RE.search(asset_path)
        )
      ):
        reason = "multi_gen_fallback_static_url"
      if reason and asset_path not in superseded_bundled_assets:
        superseded_bundled_assets[asset_path] = {
          "asset": asset_path,
          "importer": imp_file,
          "line": ref["line"],
          "sizeMiB": round(b_size / (1024 * 1024), 3),
          "bytes": b_size,
          "reason": reason,
        }

  superseded_bundled_list = sorted(
    superseded_bundled_assets.values(), key=lambda item: -item["bytes"]
  )
  superseded_bundled_mib = round(
    sum(item["bytes"] for item in superseded_bundled_list) / (1024 * 1024), 2
  )
  total_static_bundled_mib = round(total_static_bundled_bytes / (1024 * 1024), 2)
  if superseded_bundled_mib > max_dead_bundle_mib:
    findings.append({
      "code": "STATIC_BUNDLER_ASSET_BLOAT",
      "severity": "error" if superseded_bundled_mib >= 5.0 else "warning",
      "detail": (
        f"{len(superseded_bundled_list)} dead/superseded static new URL(..., import.meta.url) "
        f"asset(s) total {superseded_bundled_mib} MiB (limit {max_dead_bundle_mib} MiB) across "
        f"unreachable or dual-generation modules (total static URL assets={total_static_bundled_mib} MiB). "
        "Remove superseded Gen-1/Gen-2 new URL bindings so Vite/Rollup stops packing dead GLBs/textures into dist."
      ),
    })

  sorted_subsystems = sorted(detected_subsystems)
  if render_lines <= 3500 and shader_patch_total <= max_shader_patch_sites and len(active_gens) <= 1:
    recommended_route = "STAY_SINGLE_TRUTH_WEBGPU_TSL"
    roi_rationale = (
      "Render footprint is within the <=3,500 LoC single-truth WebGPU+TSL sweet spot; "
      "invest engineering budget in gameplay loop, skeletal IK constraints, and 3C feel."
    )
  elif render_lines > 12000 and len(sorted_subsystems) >= 3:
    recommended_route = "WEB_INSTANT_PLAY_REFACTOR_TSL_ELSE_GODOT4_UNITY6"
    roi_rationale = (
      f"Repo carries heavy self-built engine tax ({render_lines} render LoC, "
      f"{shader_patch_total} GLSL patches across {len(sorted_subsystems)} engine subsystems). "
      "If instant URL play is required, execute 4-step Deprecate-on-Replace and migrate shaders to WebGPURenderer+TSL; "
      "for Steam/desktop/mobile titles, start next project or full port on Godot 4.7+ / Unity 6 / UE 5.8."
    )
  else:
    recommended_route = "REFACTOR_WEB3D_SINGLE_TRUTH"
    roi_rationale = (
      "Prune superseded render layers via deprecatePlan and replace WebGL2 string patches with offline Blender 4.5 baking or TSL nodes."
    )
  roi_assessment = {
    "webgpuTslSweetSpotRenderLines": 3500,
    "actualRenderLines": render_lines,
    "selfBuiltSubsystemsDetected": sorted_subsystems,
    "recommendedRoute": recommended_route,
    "rationale": roi_rationale,
  }

  deprecate_plan = {
    "step1_extractSharedDomainSymbols": [
      {"fromLegacyModule": mod, "symbolsToMoveToNeutralMath": sorted(syms)}
      for mod, syms in sorted(shared_gen1_symbols.items())
    ],
    "step2_migrateTestOrCaptureLocks": test_locked_legacy[:12],
    "step3_pruneUnreachableOrShadowedFiles": {
      "fileCount": len(unreachable_runtime),
      "totalLines": unreachable_runtime_lines,
      "sampleFiles": unreachable_runtime[:12],
    },
    "step4_freezeOrSplitShaderHotspots": shader_patch_by_file[:5],
    "step5_pruneStaticBundlerDeadAssets": {
      "assetCount": len(superseded_bundled_list),
      "totalDeadMiB": superseded_bundled_mib,
      "topAssets": superseded_bundled_list[:10],
    },
  }

  has_error = any(item["severity"] == "error" for item in findings)
  return {
    "ok": not has_error,
    "repoName": repo_dir.name,
    "metrics": {
      "entrypoints": entrypoints,
      "simFiles": sim_files,
      "simLines": sim_lines,
      "renderFiles": len(render_files),
      "renderLines": render_lines,
      "otherRuntimeLines": other_runtime_lines,
      "renderToSimRatio": ratio,
      "reachableRuntimeFiles": len(reachable_runtime),
      "unreachableRuntimeFiles": len(unreachable_runtime),
      "unreachableRuntimeLines": unreachable_runtime_lines,
      "routeShadowedCandidateFiles": len(shadowed_runtime_files),
      "coexistingGenerations": active_gens,
      "crossGenCouplingCount": len(cross_gen_edges),
      "testLockedLegacyCount": len(test_locked_legacy),
      "monolithRenderFiles": monolith_files[:5],
      "topRenderFiles": [{"file": f, "lines": n} for f, n in render_files[:5]],
      "onBeforeCompileCount": on_before_compile_hits,
      "chainedOnBeforeCompileCount": chained_compile_hits,
      "shaderIncludeReplaceCount": include_replace_hits,
      "shaderPatchTotal": shader_patch_total,
      "topShaderPatchFiles": shader_patch_by_file[:5],
      "urlLookFlagHits": url_look_flag_hits,
      "deadShaderIncludeHookCount": len(dead_shader_hooks),
      "redundantCacheKeyFactoryCount": len(redundant_cache_keys),
      "multiPassMissingAutoReset": missing_autoreset_trap,
      "gtaoMissingUnderscoreCount": len(gtao_missing_underscore),
      "reverseGlslSmoothstepCount": len(reverse_smoothsteps),
      "roughnessReadsMetalnessOrderCount": len(roughness_reads_metalness),
      "pointsMaterial3dCount": len(points_material_sites),
      "webgpuStageTextureOverflowCount": len(webgpu_texture_overflows),
      "nonPhysicalLightDecayCount": len(non_physical_light_decays),
      "reflectorHotspotBleedCount": len(reflector_hotspot_bleeds),
      "reflectorDoubleTonemapCrushCount": len(reflector_double_tonemap_crushes),
      "bakeProxyOccluderScriptCount": len(bake_proxy_occluder_scripts),
      "unmountedCc0ModelCount": len(unmounted_cc0_models),
      "unmountedCc0PlaceholderSwapCount": len(unmounted_cc0_placeholder_swaps),
      "rootLockedContactAoDiscCount": len(active_root_contact_ao_discs),
      "doubleVerticalValueDarkeningCount": len(double_vertical_value_darkenings),
      "dualGenBrazierFlameLeakCount": len(dual_gen_brazier_flame_leaks),
      "negativeMipBiasTerrainShimmerCount": len(active_negative_mip_biases),
      "linearEmissiveWetSheenBlowoutCount": len(active_linear_emissive_wet),
      "stackedAdditiveMuzzleBloomWhiteoutCount": len(active_stacked_muzzle_bloom),
      "oversizedRectangularContactAoMatCount": len(active_oversized_rect_ao),
      "flatGroundCadRingAoeBlowoutCount": len(active_flat_cad_aoe),
      "nearFieldMuzzleLightMetallicCasingBlowoutCount": len(active_muzzle_casing_blowouts),
      "coordLerpOrSingleAxisTriplanarStreakCount": len(active_coord_lerp_triplanar),
      "wetNormalWipePlasticBlockCount": len(active_wet_normal_wipes),
      "mixamoUnappliedScaleParentInversionCount": len(mixamo_unapplied_scale_inversions),
      "superUnityPbrDiffuseAlbedoCount": len(active_super_unity_albedos),
      "unfilteredCharacterBox3HeightShrinkCount": len(active_char_box3_shrinks),
      "desyncedPuddleReflectorHeightMaskCount": len(active_desynced_puddle_masks),
      "untexturedBmeshRigAttachmentCount": len(untextured_bmesh_rig_attachments),
      "wetDielectricMissingSpecularIntensityCount": len(active_wet_missing_speculars),
      "staticBundledAssetMiB": total_static_bundled_mib,
      "supersededStaticBundledAssetCount": len(superseded_bundled_list),
      "supersededStaticBundledMiB": superseded_bundled_mib,
      "glbCount": total_glb_count,
      "oversizedGlbs": oversized_glbs,
    },
    "silentRuntimeTraps": silent_traps_summary,
    "roiAssessment": roi_assessment,
    "crossGenCouplingEdges": cross_gen_edges[:15],
    "deprecatePlan": deprecate_plan,
    "findings": findings,
  }


def _load_json_object(receipt_path: Path, label: str) -> dict[str, Any]:
  if not receipt_path.exists():
    raise FileNotFoundError(f"{label} path does not exist: {receipt_path}")
  if not receipt_path.is_file():
    raise ValueError(f"{label} path is not a file: {receipt_path}")
  try:
    raw = json.loads(receipt_path.read_text(encoding="utf-8"))
  except json.JSONDecodeError as exc:
    raise ValueError(f"Invalid JSON in {label} {receipt_path.name}: {exc}") from exc
  if not isinstance(raw, dict):
    raise ValueError(f"{label} root must be a JSON object: {receipt_path.name}")
  return raw


def _collect_frustum_flags(node: Any, prefix: str = "", depth: int = 0) -> list[tuple[str, bool]]:
  found: list[tuple[str, bool]] = []
  if depth > 4:
    return found
  if isinstance(node, dict):
    for k, v in node.items():
      path = f"{prefix}.{k}" if prefix else str(k)
      if isinstance(v, bool) and (
        k in FRUSTUM_SUBJECT_KEYS
        or k.endswith(("InFrame", "InFrustum", "InViewport"))
      ):
        found.append((path, v))
      elif isinstance(v, (dict, list)):
        found.extend(_collect_frustum_flags(v, path, depth + 1))
  elif isinstance(node, list):
    for idx, item in enumerate(node[:24]):
      if isinstance(item, (dict, list)):
        found.extend(_collect_frustum_flags(item, f"{prefix}[{idx}]", depth + 1))
  return found


def verify_capture_receipt(
  receipt_path: Path,
  *,
  max_p95_ms: float = 20.0,
  require_player_in_frame: bool = False,
) -> dict[str, Any]:
  """Pre-blind-eval deterministic event-latch & telemetry gate."""
  data = _load_json_object(receipt_path, "Capture receipt")
  issues: list[dict[str, str]] = []

  if data.get("ok") is False:
    issues.append({
      "code": "CAPTURE_TOP_LEVEL_NOT_OK",
      "detail": "Capture report has top-level ok=false; fix capture or host contention before calling blind-eval.",
    })

  for err_key in ("pageErrors", "consoleErrors", "httpErrors"):
    errs = data.get(err_key)
    if isinstance(errs, list) and len(errs) > 0:
      issues.append({
        "code": "CAPTURE_RUNTIME_ERRORS",
        "detail": f"{err_key} contains {len(errs)} error(s): {str(errs[0])[:120]}",
      })

  t_checks = data.get("telemetryChecks")
  if isinstance(t_checks, dict):
    failed_checks = sorted(k for k, v in t_checks.items() if v is False)
    if failed_checks:
      issues.append({
        "code": "CAPTURE_TELEMETRY_CHECK_FAILED",
        "detail": f"telemetryChecks failed: {failed_checks}",
      })

  phase_ver = data.get("phaseVerification")
  if isinstance(phase_ver, dict):
    failures = phase_ver.get("failures")
    failed_phases = sorted(
      k for k, v in phase_ver.items()
      if isinstance(v, dict) and v.get("passed") is False
    )
    if phase_ver.get("allPassed") is False or (isinstance(failures, list) and failures) or failed_phases:
      issues.append({
        "code": "CAPTURE_PHASE_VERIFICATION_FAILED",
        "detail": (
          f"phaseVerification failed (phases={failed_phases}, "
          f"failures={failures[:2] if isinstance(failures, list) else []})"
        ),
      })

  if max_p95_ms > 0:
    p95_val: float | None = None
    for block_key in ("frameTiming", "perfStats"):
      blk = data.get(block_key)
      if isinstance(blk, dict) and isinstance(blk.get("p95Ms"), (int, float)):
        p95_val = float(blk["p95Ms"])
        break
    if p95_val is not None and p95_val > max_p95_ms:
      issues.append({
        "code": "CAPTURE_P95_BUDGET_EXCEEDED",
        "detail": f"p95Ms={p95_val:.2f}ms exceeds budget {max_p95_ms:.2f}ms.",
      })

  for key, val in data.items():
    if "EqualsShot" in key and val is True:
      issues.append({
        "code": "CAPTURE_DUPLICATE_OR_LOCKED_CAMERA",
        "detail": f"Duplicate frame detected ({key}=true); camera or input latch failed.",
      })
    elif key.endswith("Rmse") and isinstance(val, (int, float)) and float(val) < 2.0:
      issues.append({
        "code": "CAPTURE_DUPLICATE_OR_LOCKED_CAMERA",
        "detail": f"Cross-shot RMSE too low ({key}={val}); camera or combat state barely moved.",
      })

  frustum_flags = _collect_frustum_flags(data)
  out_of_frame = [label for label, flag in frustum_flags if flag is False]
  if out_of_frame:
    issues.append({
      "code": "CAPTURE_SUBJECT_OUT_OF_FRAME",
      "detail": f"Protagonist or key combat subject out of camera frustum: {out_of_frame[:6]}",
    })
  elif require_player_in_frame and not frustum_flags:
    issues.append({
      "code": "CAPTURE_MISSING_PLAYER_IN_FRAME_ASSERTION",
      "detail": "Capture receipt lacks explicit *InFrame/*InFrustum protagonist framing assertion (--require-player-in-frame).",
    })

  return {
    "ok": len(issues) == 0,
    "receiptName": receipt_path.name,
    "issueCount": len(issues),
    "issues": issues,
  }


def verify_eval_receipt(
  receipt_path: Path,
  *,
  expected_keywords: list[str] | None = None,
  forbidden_keywords: list[str] | None = None,
  expected_score: float | None = None,
) -> dict[str, Any]:
  """Post-blind-eval cross-tab contamination, score-fidelity & integrity gate."""
  data = _load_json_object(receipt_path, "Blind-eval receipt")
  issues: list[dict[str, str]] = []

  err_str = str(data.get("error") or "")
  if data.get("ok") is False or any(tok in err_str for tok in ("结论冲突", "未评估", "DEADLINE_EXCEEDED")):
    issues.append({
      "code": "EVAL_NOT_OK_OR_CONFLICT",
      "detail": f"Eval receipt failed or conflicted (ok={data.get('ok')}, error={err_str[:120]}).",
    })

  score = data.get("score")
  if isinstance(score, bool) or not isinstance(score, (int, float)) or not (0.0 <= float(score) <= 10.0):
    issues.append({
      "code": "EVAL_INVALID_SCORE",
      "detail": f"Missing or out-of-range numeric score: {score!r}",
    })
  elif expected_score is not None and abs(float(score) - float(expected_score)) > 1e-3:
    issues.append({
      "code": "EVAL_REPORTED_SCORE_MISMATCH",
      "detail": f"Reported round score {expected_score} disagrees with receipt score {score} in {receipt_path.name}.",
    })

  strengths = data.get("strengths") if isinstance(data.get("strengths"), list) else []
  blockers = data.get("blockers") if isinstance(data.get("blockers"), list) else []
  if not strengths and not blockers:
    issues.append({
      "code": "EVAL_EMPTY_CRITIQUE",
      "detail": "Both strengths and blockers are empty.",
    })

  text_parts = [
    *[str(x) for x in strengths],
    *[str(x) for x in blockers],
    str(data.get("nextHighestLeverageFix") or ""),
    str(data.get("rawResponse") or ""),
  ]
  combined_text = "\n".join(text_parts)

  images_eval = data.get("imagesEvaluated")
  if isinstance(images_eval, list) and images_eval:
    eval_stems = {
      Path(str(p).replace("\\", "/")).stem.lower()
      for p in images_eval
      if str(p).strip()
    }
    foreign_cited: set[str] = set()
    for m in CITED_IMAGE_FILE_RE.finditer(combined_text):
      cited_stem = m.group(1).lower()
      if cited_stem not in eval_stems:
        foreign_cited.add(m.group(0))
    if foreign_cited:
      issues.append({
        "code": "EVAL_FILENAME_CONTAMINATION",
        "detail": (
          f"Critique cites foreign image filename(s) {sorted(foreign_cited)} not in "
          f"imagesEvaluated stems {sorted(eval_stems)} (likely reusedTab cross-session DOM leak)."
        ),
      })

  lower_text = combined_text.lower()
  if forbidden_keywords:
    hit_forbidden = [kw for kw in forbidden_keywords if kw and kw.lower() in lower_text]
    if hit_forbidden:
      issues.append({
        "code": "EVAL_FORBIDDEN_KEYWORD_HIT",
        "detail": f"Critique matched forbidden cross-domain keyword(s): {hit_forbidden}",
      })

  if expected_keywords:
    clean_expected = [kw for kw in expected_keywords if kw]
    if clean_expected and not any(kw.lower() in lower_text for kw in clean_expected):
      issues.append({
        "code": "EVAL_EXPECTED_KEYWORD_MISSING",
        "detail": f"Critique did not mention any expected domain keyword from: {clean_expected}",
      })

  return {
    "ok": len(issues) == 0,
    "receiptName": receipt_path.name,
    "score": score if not isinstance(score, bool) and isinstance(score, (int, float)) else None,
    "reusedTab": bool(data.get("reusedTab", False)),
    "issueCount": len(issues),
    "issues": issues,
  }


def run_selftest() -> int:
  with tempfile.TemporaryDirectory(prefix="anti_involution_selftest_") as tmp:
    base = Path(tmp)

    # 1. Normal / healthy single-truth game repo -> must PASS (ok=True, 0 findings)
    healthy = base / "healthy_game"
    (healthy / "src" / "sim").mkdir(parents=True)
    (healthy / "src" / "render").mkdir(parents=True)
    (healthy / "src" / "sim" / "combat.ts").write_text(
      "\n".join(["export function stepSim(dt: number) { return dt; }"] * 120) + "\n",
      encoding="utf-8",
    )
    (healthy / "src" / "render" / "pipeline.ts").write_text(
      "import { stepSim } from '../sim/combat.js';\n"
      + "\n".join(["export function renderFrame() { return stepSim(0.016); }"] * 220)
      + "\n",
      encoding="utf-8",
    )
    (healthy / "src" / "main.ts").write_text(
      "import { renderFrame } from './render/pipeline.js';\nrenderFrame();\n",
      encoding="utf-8",
    )
    res_ok = audit_repo(healthy)
    _require(res_ok["ok"] is True and len(res_ok["findings"]) == 0, f"Expected healthy PASS, got {res_ok}")
    _require(
      res_ok["roiAssessment"]["recommendedRoute"] == "STAY_SINGLE_TRUTH_WEBGPU_TSL",
      f"Unexpected healthy route: {res_ok['roiAssessment']}",
    )

    # 2. Involution / bloated repo -> must FAIL with structural error codes + chained wrapper count
    bloated = base / "bloated_game"
    (bloated / "src" / "sim").mkdir(parents=True)
    (bloated / "src" / "render").mkdir(parents=True)
    (bloated / "src" / "sim" / "game.ts").write_text("export const x = 1;\n" * 20, encoding="utf-8")
    (bloated / "src" / "render" / "quiet-stone.ts").write_text("export const q = 1;\n" * 80, encoding="utf-8")
    (bloated / "src" / "render" / "cc0-props.ts").write_text("export const c = 1;\n" * 80, encoding="utf-8")
    patch_line = (
      "const prevCompile = mat.onBeforeCompile;\n"
      "mat.onBeforeCompile = s => { prevCompile?.(s); s.fragmentShader = s.fragmentShader.replace('#include <map_fragment>', ''); };\n"
    )
    (bloated / "src" / "render" / "aaa-world.ts").write_text(
      "import { q } from './quiet-stone.js';\nimport { c } from './cc0-props.js';\n"
      + ("export const a = q + c;\n" * 1550)
      + (patch_line * 15),
      encoding="utf-8",
    )
    (bloated / "src" / "main.ts").write_text("import './render/aaa-world.js';\n", encoding="utf-8")
    res_bad = audit_repo(bloated)
    codes = {f["code"] for f in res_bad["findings"]}
    _require(res_bad["ok"] is False, "Expected bloated repo to FAIL")
    _require("SIM_TO_RENDER_INVERSION" in codes, f"Missing SIM_TO_RENDER_INVERSION: {codes}")
    _require("MULTI_GEN_RENDER_LAYERING" in codes, f"Missing MULTI_GEN_RENDER_LAYERING: {codes}")
    _require("SHADER_PATCH_INVOLUTION" in codes, f"Missing SHADER_PATCH_INVOLUTION: {codes}")
    _require(res_bad["metrics"]["chainedOnBeforeCompileCount"] == 15, f"Unexpected chained count: {res_bad['metrics']}")

    # 3. Cross-gen domain coupling + route-shadowed zombie tree + test lock -> must pinpoint deprecatePlan
    coupled = base / "coupled_game"
    (coupled / "src" / "sim").mkdir(parents=True)
    (coupled / "src" / "render").mkdir(parents=True)
    (coupled / "src" / "candidates" / "movement-v2").mkdir(parents=True)
    (coupled / "tests").mkdir(parents=True)
    (coupled / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 200, encoding="utf-8")
    (coupled / "src" / "render" / "quiet-family.ts").write_text(
      "export function groundHeightAt(x: number) { return x * 0; }\nexport function bindQuiet() {}\n",
      encoding="utf-8",
    )
    for idx in range(4):
      (coupled / "src" / "render" / f"aaa-part{idx}.ts").write_text(
        "import { groundHeightAt } from './quiet-family.js';\nexport const h = groundHeightAt(1);\n",
        encoding="utf-8",
      )
    (coupled / "src" / "default-route.ts").write_text(
      "export function resolve(s: string) {\n"
      "  if (new URLSearchParams(s).getAll('gameplay').includes('movement-v2')) return '?gameplay=v3';\n"
      "  return s;\n}\n",
      encoding="utf-8",
    )
    (coupled / "src" / "candidates" / "movement-v2" / "dead-client.ts").write_text(
      "export const deadLine = 1;\n" * 450,
      encoding="utf-8",
    )
    (coupled / "src" / "boot.ts").write_text(
      "import { tick } from './sim/core.js';\n"
      "import { resolve } from './default-route.js';\n"
      "import './render/aaa-part0.js';\n"
      "import './render/aaa-part1.js';\n"
      "import './render/aaa-part2.js';\n"
      "import './render/aaa-part3.js';\n"
      "void (resolve('') ? tick : import('./candidates/movement-v2/dead-client.js'));\n",
      encoding="utf-8",
    )
    (coupled / "tests" / "legacy.test.ts").write_text(
      "import { bindQuiet } from '../src/render/quiet-family.js';\nvoid bindQuiet;\n",
      encoding="utf-8",
    )
    res_coupled = audit_repo(coupled)
    coupled_codes = {f["code"] for f in res_coupled["findings"]}
    _require("CROSS_GEN_DOMAIN_COUPLING" in coupled_codes, f"Expected CROSS_GEN_DOMAIN_COUPLING: {coupled_codes}")
    _require("UNREACHABLE_RUNTIME_DEBT" in coupled_codes, f"Expected UNREACHABLE_RUNTIME_DEBT: {coupled_codes}")
    _require(res_coupled["metrics"]["routeShadowedCandidateFiles"] == 1, f"Unexpected shadowed count: {res_coupled['metrics']}")
    _require(res_coupled["metrics"]["testLockedLegacyCount"] == 1, f"Unexpected test lock count: {res_coupled['metrics']}")
    extracted = res_coupled["deprecatePlan"]["step1_extractSharedDomainSymbols"]
    _require(bool(extracted and "groundHeightAt" in extracted[0]["symbolsToMoveToNeutralMath"]), f"Unexpected extracted: {extracted}")

    # 4. Dead Three.js r186 #include chunk + GTAOPass dead overrideVisibility -> must FAIL with THREEJS_SILENT_RUNTIME_TRAPS
    silent_dead = base / "silent_dead_hook_game"
    (silent_dead / "src" / "sim").mkdir(parents=True)
    (silent_dead / "src" / "render").mkdir(parents=True)
    (silent_dead / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 80, encoding="utf-8")
    (silent_dead / "src" / "render" / "post.ts").write_text(
      "class WorldGTAO extends GTAOPass {\n"
      "  overrideVisibility() { return; }\n"
      "}\n"
      "export function patchCar(mat: any) {\n"
      "  mat.onBeforeCompile = (s: any) => {\n"
      "    s.fragmentShader = s.fragmentShader.replace('#include <clearcoat_roughness_fragment>', '');\n"
      "  };\n"
      "  return new WorldGTAO();\n"
      "}\n",
      encoding="utf-8",
    )
    (silent_dead / "src" / "main.ts").write_text("import { patchCar } from './render/post.js';\nvoid patchCar;\n", encoding="utf-8")
    res_silent = audit_repo(silent_dead)
    _require(res_silent["ok"] is False, f"Expected dead hook / GTAO trap to FAIL: {res_silent}")
    _require(res_silent["metrics"]["deadShaderIncludeHookCount"] == 1, f"Expected 1 dead hook: {res_silent['metrics']}")
    _require(res_silent["metrics"]["gtaoMissingUnderscoreCount"] == 1, f"Expected 1 GTAO trap: {res_silent['metrics']}")

    # 5. Uniform-only dynamic customProgramCacheKey vs legitimate branching key + missing info.autoReset=false
    cache_trap = base / "cache_and_autoreset_game"
    (cache_trap / "src" / "sim").mkdir(parents=True)
    (cache_trap / "src" / "render").mkdir(parents=True)
    (cache_trap / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 80, encoding="utf-8")
    (cache_trap / "src" / "render" / "cues.ts").write_text(
      "export function makeBadCue(colorHex: number, tag: string) {\n"
      "  const mat: any = { colorHex };\n"
      "  mat.customProgramCacheKey = () => `cue-v1-${tag}`;\n"
      "  mat.onBeforeCompile = (shader: any) => {\n"
      "    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', '#include <common>');\n"
      "  };\n"
      "  return mat;\n"
      "}\n"
      "export function makeGoodBranch(kind: 'road' | 'forest') {\n"
      "  const isRoad = kind === 'road';\n"
      "  const mat: any = {};\n"
      "  mat.customProgramCacheKey = () => `terrain-${kind}`;\n"
      "  mat.onBeforeCompile = (shader: any) => {\n"
      "    shader.fragmentShader = isRoad ? shader.fragmentShader : shader.fragmentShader;\n"
      "  };\n"
      "  return mat;\n"
      "}\n"
      "export function readFrameStats(renderer: any, composer: EffectComposer) {\n"
      "  void composer;\n"
      "  return renderer.info.render.calls;\n"
      "}\n",
      encoding="utf-8",
    )
    (cache_trap / "src" / "main.ts").write_text(
      "import { makeBadCue, makeGoodBranch, readFrameStats } from './render/cues.js';\n"
      "void makeBadCue; void makeGoodBranch; void readFrameStats;\n",
      encoding="utf-8",
    )
    res_cache = audit_repo(cache_trap)
    cache_codes = {f["code"] for f in res_cache["findings"]}
    _require("THREEJS_SILENT_RUNTIME_TRAPS" in cache_codes, f"Expected THREEJS_SILENT_RUNTIME_TRAPS: {cache_codes}")
    _require(
      res_cache["metrics"]["redundantCacheKeyFactoryCount"] == 1,
      f"Expected exactly 1 redundant key factory (makeBadCue only), got: {res_cache['silentRuntimeTraps']}",
    )
    _require(
      res_cache["metrics"]["multiPassMissingAutoReset"] is True,
      f"Expected multiPassMissingAutoReset=True, got: {res_cache['silentRuntimeTraps']}",
    )

    # 6. Multi-pass repo WITH renderer.info.autoReset = false -> must NOT trigger multiPassMissingAutoReset
    clean_mp = base / "clean_multipass_game"
    (clean_mp / "src" / "sim").mkdir(parents=True)
    (clean_mp / "src" / "render").mkdir(parents=True)
    (clean_mp / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 60, encoding="utf-8")
    (clean_mp / "src" / "render" / "view.ts").write_text(
      "export function run(renderer: any, composer: EffectComposer) {\n"
      "  renderer.info.autoReset = false;\n"
      "  renderer.info.reset();\n"
      "  void composer;\n"
      "  return renderer.info.render.calls;\n"
      "}\n",
      encoding="utf-8",
    )
    (clean_mp / "src" / "main.ts").write_text("import { run } from './render/view.js';\nvoid run;\n", encoding="utf-8")
    res_clean_mp = audit_repo(clean_mp)
    _require(res_clean_mp["ok"] is True and len(res_clean_mp["findings"]) == 0, f"Expected clean multipass PASS: {res_clean_mp}")

    # 7. Missing path -> must raise FileNotFoundError
    missing_caught = False
    try:
      audit_repo(base / "does_not_exist")
    except FileNotFoundError:
      missing_caught = True
    _require(missing_caught, "Expected FileNotFoundError on missing path")

    # 8. Empty repo -> must raise ValueError
    empty_dir = base / "empty_repo"
    empty_dir.mkdir()
    empty_caught = False
    try:
      audit_repo(empty_dir)
    except ValueError:
      empty_caught = True
    _require(empty_caught, "Expected ValueError on empty repo without runtime source")

    # 9. Dual-gen static bundler new URL(..., import.meta.url) bloat -> must flag STATIC_BUNDLER_ASSET_BLOAT
    bundle_bloat = base / "bundle_bloat_game"
    (bundle_bloat / "src" / "sim").mkdir(parents=True)
    (bundle_bloat / "src" / "render").mkdir(parents=True)
    (bundle_bloat / "assets" / "legacy").mkdir(parents=True)
    (bundle_bloat / "assets" / "units-c2").mkdir(parents=True)
    (bundle_bloat / "assets" / "legacy" / "old-hero.glb").write_bytes(b"\x00" * (1600 * 1024))
    (bundle_bloat / "assets" / "units-c2" / "new-hero.glb").write_bytes(b"\x00" * (500 * 1024))
    (bundle_bloat / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 60, encoding="utf-8")
    (bundle_bloat / "src" / "render" / "units.ts").write_text(
      "const OLD_URL = new URL('../../assets/legacy/old-hero.glb', import.meta.url).href;\n"
      "const NEW_URL = new URL('../../assets/units-c2/new-hero.glb', import.meta.url).href;\n"
      "export const urls = { OLD_URL, NEW_URL };\n",
      encoding="utf-8",
    )
    (bundle_bloat / "src" / "main.ts").write_text("import { urls } from './render/units.js';\nvoid urls;\n", encoding="utf-8")
    res_bundle = audit_repo(bundle_bloat, max_dead_bundle_mib=1.0)
    bundle_codes = {f["code"] for f in res_bundle["findings"]}
    _require("STATIC_BUNDLER_ASSET_BLOAT" in bundle_codes, f"Expected STATIC_BUNDLER_ASSET_BLOAT: {bundle_codes}")
    _require(res_bundle["metrics"]["supersededStaticBundledAssetCount"] == 1, f"Expected 1 superseded asset: {res_bundle['metrics']}")

    # 10. Reverse GLSL smoothstep(high, low, x) D3D11 UB + 3D PointsMaterial stipple detection
    glsl_ub = base / "glsl_ub_game"
    (glsl_ub / "src" / "sim").mkdir(parents=True)
    (glsl_ub / "src" / "render").mkdir(parents=True)
    (glsl_ub / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 60, encoding="utf-8")
    (glsl_ub / "src" / "render" / "vfx.ts").write_text(
      "export function makeVfx(THREE: any) {\n"
      "  const glsl = 'float fade = smoothstep(1.0, 0.16, r);';\n"
      "  const pts = new THREE.PointsMaterial({ size: 32 });\n"
      "  return { glsl, pts };\n"
      "}\n",
      encoding="utf-8",
    )
    (glsl_ub / "src" / "main.ts").write_text("import { makeVfx } from './render/vfx.js';\nvoid makeVfx;\n", encoding="utf-8")
    res_glsl = audit_repo(glsl_ub)
    _require(res_glsl["ok"] is False, f"Expected reverse smoothstep UB to fail: {res_glsl}")
    _require(res_glsl["metrics"]["reverseGlslSmoothstepCount"] == 1, f"Expected 1 reverse smoothstep: {res_glsl['metrics']}")
    _require(res_glsl["metrics"]["pointsMaterial3dCount"] == 1, f"Expected 1 PointsMaterial site: {res_glsl['metrics']}")

    # 11. Pre-blind-eval capture receipt gate (positive, negative event-flake, missing file)
    cap_good = base / "cap_good.json"
    cap_good.write_text(
      json.dumps({
        "ok": True,
        "pageErrors": [],
        "frameTiming": {"p95Ms": 16.8},
        "telemetryChecks": {"fpsLocked60": True, "rifleFired": True},
        "phaseVerification": {"allPassed": True, "failures": []},
        "shot01EqualsShot02": False,
        "shot02VsShot07cRmse": 44.2,
      }),
      encoding="utf-8",
    )
    _require(verify_capture_receipt(cap_good)["ok"] is True, "Expected cap_good PASS")

    cap_bad = base / "cap_bad.json"
    cap_bad.write_text(
      json.dumps({
        "ok": False,
        "pageErrors": [],
        "frameTiming": {"p95Ms": 33.3},
        "telemetryChecks": {"fpsLocked60": False},
        "phaseVerification": {"allPassed": False, "failures": ["skirmishCombat:playerHit=false"]},
      }),
      encoding="utf-8",
    )
    cap_bad_res = verify_capture_receipt(cap_bad)
    cap_bad_codes = {i["code"] for i in cap_bad_res["issues"]}
    _require(cap_bad_res["ok"] is False, "Expected cap_bad FAIL")
    _require("CAPTURE_PHASE_VERIFICATION_FAILED" in cap_bad_codes, f"Missing phase failure: {cap_bad_codes}")
    _require("CAPTURE_P95_BUDGET_EXCEEDED" in cap_bad_codes, f"Missing p95 failure: {cap_bad_codes}")
    cap_missing = False
    try:
      verify_capture_receipt(base / "no_such_capture.json")
    except FileNotFoundError:
      cap_missing = True
    _require(cap_missing, "Expected FileNotFoundError on missing capture receipt")

    # 12. Post-blind-eval cross-tab contamination & integrity gate (positive, cross-tab filename leak, missing)
    eval_good = base / "eval_good.json"
    eval_good.write_text(
      json.dumps({
        "ok": True,
        "score": 8.2,
        "imagesEvaluated": ["shots/02_live_1p_advance_1080p.png", "shots/03_live_1p_fire_1080p.png"],
        "strengths": ["Crisp 1P metallic receiver in 02_live_1p_advance_1080p.png"],
        "blockers": ["Minor shadow softness"],
      }),
      encoding="utf-8",
    )
    _require(verify_eval_receipt(eval_good, expected_keywords=["1p"])["ok"] is True, "Expected eval_good PASS")

    eval_leaked = base / "eval_leaked.json"
    eval_leaked.write_text(
      json.dumps({
        "ok": True,
        "score": 4.5,
        "reusedTab": True,
        "imagesEvaluated": ["shots/02_live_1p_advance_1080p.png", "shots/05_live_3p_combat_1080p.png"],
        "strengths": ["Isometric lane layout"],
        "blockers": ["Dark riverbank in 02-skirmish-combat.jpg and 07c-cast-impact.jpg"],
      }),
      encoding="utf-8",
    )
    eval_leak_res = verify_eval_receipt(eval_leaked, forbidden_keywords=["isometric"])
    eval_leak_codes = {i["code"] for i in eval_leak_res["issues"]}
    _require(eval_leak_res["ok"] is False, "Expected eval_leaked FAIL")
    _require("EVAL_FILENAME_CONTAMINATION" in eval_leak_codes, f"Missing filename contamination: {eval_leak_codes}")
    _require("EVAL_FORBIDDEN_KEYWORD_HIT" in eval_leak_codes, f"Missing forbidden keyword hit: {eval_leak_codes}")
    eval_missing = False
    try:
      verify_eval_receipt(base / "no_such_eval.json")
    except FileNotFoundError:
      eval_missing = True
    _require(eval_missing, "Expected FileNotFoundError on missing eval receipt")

    # 13. Custom bundler build.mjs entrypoint discovery (Star-Rush-Reborn pattern) + orphan runtime detection
    custom_bundler = base / "custom_bundler_game"
    (custom_bundler / "src").mkdir(parents=True)
    (custom_bundler / "vehicle-core.js").write_text("export const speed = 1;\n" * 40, encoding="utf-8")
    (custom_bundler / "render-init.js").write_text("import { speed } from './vehicle-core.js';\nexport const r = speed;\n" * 30, encoding="utf-8")
    (custom_bundler / "dead-orphan-layer.js").write_text("export const dead = true;\n" * 260, encoding="utf-8")
    (custom_bundler / "build.mjs").write_text(
      "import { readFileSync } from 'node:fs';\n"
      "const intro = `import { r } from './render-init.js';`;\n"
      "const files = ['vehicle-core.js'];\n"
      "void readFileSync; void intro; void files;\n",
      encoding="utf-8",
    )
    res_cb = audit_repo(custom_bundler, max_unreachable_runtime_lines=200)
    _require(
      "render-init.js" in res_cb["metrics"]["entrypoints"] and "vehicle-core.js" in res_cb["metrics"]["entrypoints"],
      f"Expected build.mjs entrypoints discovered, got: {res_cb['metrics']['entrypoints']}",
    )
    _require(
      res_cb["metrics"]["unreachableRuntimeFiles"] == 1
      and any(f["code"] == "UNREACHABLE_RUNTIME_DEBT" for f in res_cb["findings"]),
      f"Expected dead-orphan-layer.js caught via build.mjs entrypoints: {res_cb['metrics']}",
    )

    # 14. Trap #6: #include <roughnessmap_fragment> reading undeclared metalnessFactor (vs safe <metalnessmap_fragment>)
    trap6_repo = base / "trap6_order_game"
    (trap6_repo / "src" / "sim").mkdir(parents=True)
    (trap6_repo / "src" / "render").mkdir(parents=True)
    (trap6_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 60, encoding="utf-8")
    (trap6_repo / "src" / "render" / "armor.ts").write_text(
      "export function patchArmor(shader: any) {\n"
      "  const badChunk = `#include <roughnessmap_fragment>\n"
      "  roughnessFactor = max(roughnessFactor, mix(0.32, 0.18, metalnessFactor));`;\n"
      "  shader.fragmentShader = shader.fragmentShader.replace('#include <roughnessmap_fragment>', badChunk);\n"
      "  shader.fragmentShader = shader.fragmentShader.replace(\n"
      "    '#include <metalnessmap_fragment>',\n"
      "    `#include <metalnessmap_fragment>\nroughnessFactor = max(roughnessFactor, metalnessFactor * 0.2);`\n"
      "  );\n"
      "}\n",
      encoding="utf-8",
    )
    (trap6_repo / "src" / "main.ts").write_text("import { patchArmor } from './render/armor.js';\nvoid patchArmor;\n", encoding="utf-8")
    res_t6 = audit_repo(trap6_repo)
    _require(res_t6["ok"] is False, f"Expected Trap #6 error verdict: {res_t6}")
    _require(
      res_t6["metrics"]["roughnessReadsMetalnessOrderCount"] == 1,
      f"Expected exactly 1 roughness->metalness order trap (ignoring safe metalnessmap_fragment): {res_t6['silentRuntimeTraps']}",
    )

    # 15. Protagonist / key subject frustum in-frame capture gate (`playerInFrame` / `--require-player-in-frame`)
    _require(
      verify_capture_receipt(cap_good, require_player_in_frame=True)["ok"] is False,
      "Expected missing playerInFrame to fail when require_player_in_frame=True",
    )
    cap_out_of_frame = base / "cap_oof.json"
    cap_out_of_frame.write_text(
      json.dumps({
        "ok": True,
        "pageErrors": [],
        "frameTiming": {"p95Ms": 15.4},
        "framing": {"shot01": {"playerInFrame": False, "turretInFrame": True}},
      }),
      encoding="utf-8",
    )
    oof_res = verify_capture_receipt(cap_out_of_frame)
    _require(
      oof_res["ok"] is False and any(i["code"] == "CAPTURE_SUBJECT_OUT_OF_FRAME" for i in oof_res["issues"]),
      f"Expected CAPTURE_SUBJECT_OUT_OF_FRAME on playerInFrame=false: {oof_res}",
    )
    cap_in_frame = base / "cap_in_frame.json"
    cap_in_frame.write_text(
      json.dumps({
        "ok": True,
        "pageErrors": [],
        "frameTiming": {"p95Ms": 15.4},
        "framing": {"playerInFrame": True},
      }),
      encoding="utf-8",
    )
    _require(
      verify_capture_receipt(cap_in_frame, require_player_in_frame=True)["ok"] is True,
      "Expected playerInFrame=true to pass require_player_in_frame=True",
    )

    # 16. Flat WebGPU/TSL repo: content-aware render role + RenderPipeline missing info.autoReset=false
    webgpu_flat = base / "webgpu_flat_arena"
    (webgpu_flat / "src").mkdir(parents=True)
    (webgpu_flat / "src" / "sim.js").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (webgpu_flat / "src" / "main.js").write_text(
      "import * as THREE from 'three/webgpu';\n"
      "import { pass } from 'three/tsl';\n"
      "import { tick } from './sim.js';\n"
      "const renderer = new THREE.WebGPURenderer();\n"
      "const pipe = new THREE.RenderPipeline(renderer);\n"
      "export function stats() { void pass; void tick; void pipe; return renderer.info.render.calls; }\n",
      encoding="utf-8",
    )
    res_wgpu_flat = audit_repo(webgpu_flat)
    _require(
      res_wgpu_flat["metrics"]["renderFiles"] == 1 and res_wgpu_flat["metrics"]["renderLines"] >= 6,
      f"Expected src/main.js promoted to render role via three/webgpu, got: {res_wgpu_flat['metrics']}",
    )
    _require(
      res_wgpu_flat["metrics"]["multiPassMissingAutoReset"] is True,
      f"Expected RenderPipeline without info.autoReset=false to trigger trap: {res_wgpu_flat['silentRuntimeTraps']}",
    )

    # 17. WebGPU TSL >14 fragment texture sampler overflow (universal 16 maxSampledTexturesPerShaderStage) vs <=14 safe
    wgpu_tex = base / "webgpu_tex_overflow_game"
    (wgpu_tex / "src" / "sim").mkdir(parents=True)
    (wgpu_tex / "src" / "render").mkdir(parents=True)
    (wgpu_tex / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    bad_samples = "\n".join([f"  const s{i} = texture(tex{i}, uv0);" for i in range(17)])
    good_samples = "\n".join([f"  const g{i} = texture(gtex{i}, uv0);" for i in range(11)])
    (wgpu_tex / "src" / "render" / "terrain-tsl.ts").write_text(
      "import * as THREE from 'three/webgpu';\n"
      "import { texture, uv } from 'three/tsl';\n"
      "export function buildOverflowTerrain() {\n"
      "  const mat = new THREE.MeshStandardNodeMaterial();\n"
      "  const uv0 = uv(0);\n"
      + bad_samples + "\n"
      "  void uv0; return { mat, s0 };\n"
      "}\n"
      "export function buildSafeLumaRoughTerrain() {\n"
      "  const mat = new THREE.MeshStandardNodeMaterial();\n"
      "  const uv0 = uv(0);\n"
      + good_samples + "\n"
      "  void uv0; return { mat, g0 };\n"
      "}\n",
      encoding="utf-8",
    )
    (wgpu_tex / "src" / "main.ts").write_text(
      "import { buildOverflowTerrain, buildSafeLumaRoughTerrain } from './render/terrain-tsl.js';\n"
      "void buildOverflowTerrain; void buildSafeLumaRoughTerrain;\n",
      encoding="utf-8",
    )
    res_wtex = audit_repo(wgpu_tex)
    _require(res_wtex["ok"] is False, f"Expected >16 WebGPU texture overflow to fail: {res_wtex}")
    _require(
      res_wtex["metrics"]["webgpuStageTextureOverflowCount"] == 1
      and res_wtex["silentRuntimeTraps"]["webgpuStageTextureOverflows"][0]["function"] == "buildOverflowTerrain",
      f"Expected only buildOverflowTerrain flagged (17>14), got: {res_wtex['silentRuntimeTraps']['webgpuStageTextureOverflows']}",
    )

    # 18. Offline Cycles lightmap bake proxy-box occluder trap (MOBA-Like R864-R867 ParapetOcc black-band bug) vs real GLB import
    proxy_bake_repo = base / "proxy_bake_game"
    (proxy_bake_repo / "src" / "sim").mkdir(parents=True)
    (proxy_bake_repo / "src" / "render").mkdir(parents=True)
    (proxy_bake_repo / "tools").mkdir(parents=True)
    (proxy_bake_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (proxy_bake_repo / "src" / "render" / "lane.ts").write_text("export const lane = 1;\n" * 60, encoding="utf-8")
    (proxy_bake_repo / "src" / "main.ts").write_text("import { lane } from './render/lane.js';\nvoid lane;\n", encoding="utf-8")
    (proxy_bake_repo / "tools" / "bake_bad_lightmap.py").write_text(
      "import bpy\n"
      "add_occluder_box('ParapetOcc_1', 0, 9.3, 5.4, 1.35, 2.6, 0.0, None, z_base=-0.3)\n"
      "bpy.ops.object.bake(type='DIFFUSE')\n",
      encoding="utf-8",
    )
    (proxy_bake_repo / "tools" / "bake_good_glb_lightmap.py").write_text(
      "import bpy\n"
      "bpy.ops.import_scene.gltf(filepath='arena_arch.glb')\n"
      "bpy.ops.object.bake(type='DIFFUSE')\n",
      encoding="utf-8",
    )
    res_pbake = audit_repo(proxy_bake_repo)
    _require(
      res_pbake["ok"] is False
      and res_pbake["metrics"]["bakeProxyOccluderScriptCount"] == 1
      and res_pbake["silentRuntimeTraps"]["bakeProxyOccluderScripts"][0]["file"] == "tools/bake_bad_lightmap.py",
      f"Expected only bake_bad_lightmap.py caught as proxy-box occluder trap, got: {res_pbake['silentRuntimeTraps']}",
    )

    # 19. Clean single-truth WebGPU+TSL repo with info.autoReset=false & <=14 textures -> must PASS (ok=True)
    wgpu_clean = base / "webgpu_clean_game"
    (wgpu_clean / "src" / "sim").mkdir(parents=True)
    (wgpu_clean / "src" / "render").mkdir(parents=True)
    (wgpu_clean / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 60, encoding="utf-8")
    (wgpu_clean / "src" / "render" / "tsl-world.ts").write_text(
      "import * as THREE from 'three/webgpu';\n"
      "import { texture, uv, float } from 'three/tsl';\n"
      "export function initWorld(texA: any, texB: any) {\n"
      "  const renderer = new THREE.WebGPURenderer();\n"
      "  renderer.info.autoReset = false;\n"
      "  const pipe = new THREE.RenderPipeline(renderer);\n"
      "  const mat = new THREE.MeshStandardNodeMaterial();\n"
      "  mat.colorNode = texture(texA, uv(0)).mul(float(1.0)).add(texture(texB, uv(1)));\n"
      "  return { pipe, mat, calls: renderer.info.render.calls };\n"
      "}\n",
      encoding="utf-8",
    )
    (wgpu_clean / "src" / "main.ts").write_text("import { initWorld } from './render/tsl-world.js';\nvoid initWorld;\n", encoding="utf-8")
    res_wclean = audit_repo(wgpu_clean)
    _require(res_wclean["ok"] is True and len(res_wclean["findings"]) == 0, f"Expected clean WebGPU+TSL PASS: {res_wclean}")

    # 20. Trap 9 (MOBA-Like R883): Double Beer-Lambert extinction `mix(deepAbyss, bed * beerTrans, beerTrans.g)` vs single extinction
    dbl_repo = base / "double_beer_lambert_repo"
    (dbl_repo / "src" / "sim").mkdir(parents=True)
    (dbl_repo / "src" / "render").mkdir(parents=True)
    (dbl_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (dbl_repo / "src" / "render" / "water-bad.ts").write_text(
      "export const glsl = `vec3 water = mix(deepAbyss, underwaterBed * beerTrans, beerTrans.g);`;\n",
      encoding="utf-8",
    )
    (dbl_repo / "src" / "main.ts").write_text("import { glsl } from './render/water-bad.js';\nvoid glsl;\n", encoding="utf-8")
    res_dbl = audit_repo(dbl_repo)
    _require(
      res_dbl["ok"] is False
      and len(res_dbl["silentRuntimeTraps"]["doubleBeerLambertExtinction"]) == 1,
      f"Expected double Beer-Lambert water mix() caught, got: {res_dbl['silentRuntimeTraps']}",
    )
    (dbl_repo / "src" / "render" / "water-bad.ts").write_text(
      "export const glsl = `vec3 water = underwaterBed * beerTrans + deepAbyss * (1.0 - beerTrans);`;\n",
      encoding="utf-8",
    )
    res_dbl_fixed = audit_repo(dbl_repo)
    _require(
      res_dbl_fixed["ok"] is True
      and len(res_dbl_fixed["silentRuntimeTraps"]["doubleBeerLambertExtinction"]) == 0,
      f"Expected single-extinction Beer-Lambert water PASS, got: {res_dbl_fixed}",
    )

    # 21. Trap 11 & 12 (FPS-LIke R853->R854): non-physical SpotLight decay < 1.8 & semi-transparent Reflector over <0.22 floor roughness
    puddle_repo = base / "puddle_hotspot_repo"
    (puddle_repo / "src" / "sim").mkdir(parents=True)
    (puddle_repo / "src" / "render").mkdir(parents=True)
    (puddle_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (puddle_repo / "src" / "render" / "scene-bad.ts").write_text(
      "import * as THREE from 'three';\n"
      "const renderer = new THREE.WebGLRenderer();\n"
      "renderer.info.autoReset = false;\n"
      "const mir = new THREE.Reflector(new THREE.PlaneGeometry(4, 4));\n"
      "mir.material.transparent = true;\n"
      "const flash = new THREE.SpotLight(0xffaa44, 185, 9.0, 0.6, 0.5, 1.12);\n"
      "export const floorGlsl = `roughnessFactor = mix(roughnessFactor, 0.02, puddleMask);`;\n"
      "export function draw() { void mir; void flash; return renderer.info.render.calls; }\n",
      encoding="utf-8",
    )
    (puddle_repo / "src" / "main.ts").write_text("import { draw } from './render/scene-bad.js';\nvoid draw;\n", encoding="utf-8")
    res_puddle_bad = audit_repo(puddle_repo)
    _require(
      res_puddle_bad["metrics"]["nonPhysicalLightDecayCount"] == 1
      and res_puddle_bad["metrics"]["reflectorHotspotBleedCount"] == 1
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_puddle_bad["findings"]),
      f"Expected non-physical decay=1.12 & Reflector roughness=0.02 bleed caught, got: {res_puddle_bad['silentRuntimeTraps']}",
    )
    (puddle_repo / "src" / "render" / "scene-bad.ts").write_text(
      "import * as THREE from 'three';\n"
      "const renderer = new THREE.WebGLRenderer();\n"
      "renderer.info.autoReset = false;\n"
      "const mir = new THREE.Reflector(new THREE.PlaneGeometry(4, 4));\n"
      "mir.material.transparent = true;\n"
      "const flash = new THREE.SpotLight(0xffaa44, 75, 8.5, 0.6, 0.5, 2.0);\n"
      "export const floorGlsl = `roughnessFactor = mix(roughnessFactor, 0.32, puddleMask);`;\n"
      "export function draw() { void mir; void flash; return renderer.info.render.calls; }\n",
      encoding="utf-8",
    )
    res_puddle_good = audit_repo(puddle_repo)
    _require(
      res_puddle_good["ok"] is True
      and res_puddle_good["metrics"]["nonPhysicalLightDecayCount"] == 0
      and res_puddle_good["metrics"]["reflectorHotspotBleedCount"] == 0,
      f"Expected decay=2.0 & underlying roughness=0.32 PASS, got: {res_puddle_good}",
    )

    # Case 22 & 23: Trap 12 (Unmounted on-disk CC0 model + procedural placeholder GLB) & Trap 13 (Single-root bootAo vs per-foot bone projection)
    cc0_repo = base / "cc0_swap_and_boot_ao_repo"
    (cc0_repo / "src" / "sim").mkdir(parents=True)
    (cc0_repo / "src" / "render").mkdir(parents=True)
    (cc0_repo / "public" / "models" / "wooden_crate_01").mkdir(parents=True)
    (cc0_repo / "public" / "models" / "wooden_crate_01" / "wooden_crate_01_1k.gltf").write_text("{}", encoding="utf-8")
    (cc0_repo / "src" / "sim" / "core.ts").write_text("\n".join(f"export const c{i} = {i};" for i in range(30)), encoding="utf-8")
    (cc0_repo / "src" / "render" / "courtyard.ts").write_text(
      "import * as THREE from 'three';\n"
      "export async function boot(gltfLoader: any, wrapper: THREE.Group) {\n"
      "  await gltfLoader.loadAsync('/models/tactical_crate_b.glb');\n"
      "  const bootAo = new THREE.Mesh();\n"
      "  wrapper.add(bootAo);\n"
      "}\n",
      encoding="utf-8",
    )
    (cc0_repo / "src" / "main.ts").write_text("import { boot } from './render/courtyard.js';\nvoid boot;\n", encoding="utf-8")
    res_cc0_bad = audit_repo(cc0_repo)
    _require(
      res_cc0_bad["metrics"]["unmountedCc0PlaceholderSwapCount"] == 1
      and res_cc0_bad["metrics"]["rootLockedContactAoDiscCount"] == 1
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_cc0_bad["findings"]),
      f"Expected Trap 12 & Trap 13 caught, got: {res_cc0_bad['silentRuntimeTraps']}",
    )
    (cc0_repo / "src" / "render" / "courtyard.ts").write_text(
      "import * as THREE from 'three';\n"
      "export async function boot(gltfLoader: any, wrapper: THREE.Group) {\n"
      "  await gltfLoader.loadAsync('/models/wooden_crate_01/wooden_crate_01_1k.gltf');\n"
      "  const bootAo = new THREE.Mesh();\n"
      "  const leftBootAo = new THREE.Mesh();\n"
      "  const rightBootAo = new THREE.Mesh();\n"
      "  wrapper.add(bootAo); wrapper.add(leftBootAo); wrapper.add(rightBootAo);\n"
      "}\n",
      encoding="utf-8",
    )
    res_cc0_good = audit_repo(cc0_repo)
    _require(
      res_cc0_good["ok"] is True
      and res_cc0_good["metrics"]["unmountedCc0PlaceholderSwapCount"] == 0
      and res_cc0_good["metrics"]["rootLockedContactAoDiscCount"] == 0,
      f"Expected mounted CC0 & per-foot bootAo PASS, got: {res_cc0_good}",
    )

    # Case 24: verify_eval_receipt --expected-score mismatch guard (FPS-LIke R857->R858 7.3 vs 7.4 drift prevention)
    score_receipt = base / "eval_73.json"
    score_receipt.write_text(
      json.dumps({
        "ok": True,
        "score": 7.3,
        "strengths": ["Crisp arch masonry."],
        "blockers": ["Thin muzzle flash."],
      }),
      encoding="utf-8",
    )
    eval_match = verify_eval_receipt(score_receipt, expected_score=7.3)
    eval_drift = verify_eval_receipt(score_receipt, expected_score=7.4)
    _require(
      eval_match["ok"] is True
      and eval_drift["ok"] is False
      and any(iss["code"] == "EVAL_REPORTED_SCORE_MISMATCH" for iss in eval_drift["issues"]),
      f"Expected score mismatch detection 7.3 vs 7.4, got match={eval_match}, drift={eval_drift}",
    )

    # Case 25 & 26: Trap 14 (Offline-bake x runtime-shader double vertical darkening) & Trap 15 (Dual-gen co-mounted brazier flames)
    moba_trap_repo = base / "moba_double_dark_and_dual_flame_repo"
    (moba_trap_repo / "src" / "sim").mkdir(parents=True)
    (moba_trap_repo / "src" / "render").mkdir(parents=True)
    (moba_trap_repo / "tools").mkdir(parents=True)
    (moba_trap_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (moba_trap_repo / "tools" / "bake_champions.py").write_text(
      "def bake(h_norm):\n"
      "  grad_lift = 0.36 + 0.92 * (max(0.0, min(1.0, h_norm)) ** 0.90)\n"
      "  return grad_lift\n",
      encoding="utf-8",
    )
    (moba_trap_repo / "src" / "render" / "aaa-landmarks.ts").write_text(
      "export function mountGen3() {\n"
      "  const f = { name: 'Landmark-BrazierFlames' };\n"
      "  const glsl = 'float heroValGrad = mix(0.30, 1.82, smoothstep(0.08, 0.82, heroGradT));';\n"
      "  return { f, glsl };\n"
      "}\n",
      encoding="utf-8",
    )
    (moba_trap_repo / "src" / "render" / "cc0-arena-props.ts").write_text(
      "export function mountGen2() { return 'Cc0ParapetLanternGlow'; }\n",
      encoding="utf-8",
    )
    (moba_trap_repo / "src" / "main.ts").write_text(
      "import { mountGen3 } from './render/aaa-landmarks.js';\n"
      "import { mountGen2 } from './render/cc0-arena-props.js';\n"
      "void mountGen3; void mountGen2;\n",
      encoding="utf-8",
    )
    res_moba_bad = audit_repo(moba_trap_repo)
    _require(
      res_moba_bad["metrics"]["doubleVerticalValueDarkeningCount"] == 1
      and res_moba_bad["silentRuntimeTraps"]["doubleVerticalValueDarkenings"][0]["compoundedFloor"] == 0.108
      and res_moba_bad["metrics"]["dualGenBrazierFlameLeakCount"] == 2,
      f"Expected Trap 14 (0.108) & Trap 15 (2 emitters) caught, got: {res_moba_bad['silentRuntimeTraps']}",
    )
    (moba_trap_repo / "src" / "render" / "aaa-landmarks.ts").write_text(
      "export function mountGen3() {\n"
      "  const glsl = 'float heroValGrad = mix(0.84, 1.28, smoothstep(0.08, 0.82, heroGradT));';\n"
      "  return { glsl };\n"
      "}\n",
      encoding="utf-8",
    )
    res_moba_fixed = audit_repo(moba_trap_repo)
    _require(
      res_moba_fixed["metrics"]["doubleVerticalValueDarkeningCount"] == 0
      and res_moba_fixed["metrics"]["dualGenBrazierFlameLeakCount"] == 0,
      f"Expected single-owner vertical value & single-gen brazier flame PASS, got: {res_moba_fixed['silentRuntimeTraps']}",
    )

    # Case 27 & 28: FPS-LIke R863 reader-task fix (1P weapon metal roughness=0.18 in Reflector file must NOT false-positive Trap 11) & Trap 16 (Reflector Reinhard pre-crush before ACES)
    refl_fp_repo = base / "reflector_weapon_vs_reinhard_repo"
    (refl_fp_repo / "src" / "sim").mkdir(parents=True)
    (refl_fp_repo / "src" / "render").mkdir(parents=True)
    (refl_fp_repo / "src" / "sim" / "core.ts").write_text("export const tick = 1;\n" * 40, encoding="utf-8")
    (refl_fp_repo / "src" / "render" / "courtyard.ts").write_text(
      "import * as THREE from 'three';\n"
      "const renderer = new THREE.WebGLRenderer();\n"
      "renderer.info.autoReset = false;\n"
      "const mir = new THREE.Reflector(new THREE.PlaneGeometry(4, 4));\n"
      "mir.material.transparent = true;\n"
      "export const floorGlsl = `roughnessFactor = mix(roughnessFactor, 0.36, puddleMask);`;\n"
      "export const gunGlsl = `roughnessFactor = mix(roughnessFactor, 0.18, receiverEdgeWear);`;\n"
      "export const puddleCrush = `vec3 c = reflRaw / (1.0 + reflPeak * 1.65);`;\n"
      "export function draw() { void mir; return renderer.info.render.calls; }\n",
      encoding="utf-8",
    )
    (refl_fp_repo / "src" / "main.ts").write_text("import { draw } from './render/courtyard.js';\nvoid draw;\n", encoding="utf-8")
    res_refl_crush = audit_repo(refl_fp_repo)
    _require(
      res_refl_crush["metrics"]["reflectorHotspotBleedCount"] == 0
      and res_refl_crush["metrics"]["reflectorDoubleTonemapCrushCount"] == 1,
      f"Expected 0 weapon-metal false positive & 1 Reflector Reinhard pre-crush caught, got: {res_refl_crush['silentRuntimeTraps']}",
    )
    (refl_fp_repo / "src" / "render" / "courtyard.ts").write_text(
      "import * as THREE from 'three';\n"
      "const renderer = new THREE.WebGLRenderer();\n"
      "renderer.info.autoReset = false;\n"
      "const mir = new THREE.Reflector(new THREE.PlaneGeometry(4, 4));\n"
      "mir.material.transparent = true;\n"
      "export const floorGlsl = `roughnessFactor = mix(roughnessFactor, 0.36, puddleMask);`;\n"
      "export const gunGlsl = `roughnessFactor = mix(roughnessFactor, 0.18, receiverEdgeWear);`;\n"
      "export const puddleClean = `vec3 c = min(reflRaw, vec3(4.0));`;\n"
      "export function draw() { void mir; return renderer.info.render.calls; }\n",
      encoding="utf-8",
    )
    res_refl_clean = audit_repo(refl_fp_repo)
    _require(
      res_refl_clean["ok"] is True
      and res_refl_clean["metrics"]["reflectorHotspotBleedCount"] == 0
      and res_refl_clean["metrics"]["reflectorDoubleTonemapCrushCount"] == 0,
      f"Expected clean HDR Reflector + weapon metal 0.18 PASS, got: {res_refl_clean}",
    )

    # Case 29..32: v11 reader-task precision (3P rifle/holster & look!=='clarity-v2' brazier guard non-FP) + Trap 17 (negative mipBias <= -0.20 shimmer) + Trap 18 (linear emissive wet sheen blowout)
    v11_repo = base / "v11_precision_and_traps_repo"
    (v11_repo / "src" / "sim").mkdir(parents=True)
    (v11_repo / "src" / "render").mkdir(parents=True)
    (v11_repo / "public" / "models" / "modular_fort_01").mkdir(parents=True)
    (v11_repo / "public" / "models" / "modular_fort_01" / "modular_fort_01_1k.gltf").write_text("{}", encoding="utf-8")
    (v11_repo / "src" / "sim" / "core.ts").write_text("export const step = 1;\n" * 40, encoding="utf-8")
    (v11_repo / "src" / "render" / "arena.ts").write_text(
      "export function buildArena(loader: any, look: string, mat: any) {\n"
      "  loader.load('/models/rifle_3p_b.glb');\n"
      "  loader.load('/models/holster_3p_b.glb');\n"
      "  loader.load('/models/grab3d_sandbags.glb');\n"
      "  const f1: any = { name: 'Landmark-BrazierFlames' };\n"
      "  f1.visible = look !== 'clarity-v2';\n"
      "  const glsl = `vec4 orm = texture2D(roughnessMap, uv, -0.55);`;\n"
      "  mat.emissiveNode = wetCollar.mul(0.09);\n"
      "  return { f1, glsl };\n"
      "}\n",
      encoding="utf-8",
    )
    (v11_repo / "src" / "render" / "props.ts").write_text(
      "export function buildProps() {\n"
      "  return { name: 'Cc0ParapetLanternGlow' };\n"
      "}\n",
      encoding="utf-8",
    )
    (v11_repo / "src" / "main.ts").write_text(
      "import { buildArena } from './render/arena.js';\n"
      "import { buildProps } from './render/props.js';\n"
      "void buildArena; void buildProps;\n",
      encoding="utf-8",
    )
    res_v11_bad = audit_repo(v11_repo)
    _require(
      res_v11_bad["metrics"]["unmountedCc0PlaceholderSwapCount"] == 1
      and res_v11_bad["metrics"]["dualGenBrazierFlameLeakCount"] == 0
      and res_v11_bad["metrics"]["negativeMipBiasTerrainShimmerCount"] == 1
      and res_v11_bad["metrics"]["linearEmissiveWetSheenBlowoutCount"] == 1,
      f"Expected v11 exact 1 prop swap, 0 guarded brazier FP, 1 mipBias & 1 linear wet emissive, got: {res_v11_bad['silentRuntimeTraps']}",
    )
    (v11_repo / "src" / "render" / "arena.ts").write_text(
      "export function buildArena(loader: any, look: string, mat: any) {\n"
      "  loader.load('/models/modular_fort_01/modular_fort_01_1k.gltf');\n"
      "  loader.load('/models/rifle_3p_b.glb');\n"
      "  const f1: any = { name: 'Landmark-BrazierFlames' };\n"
      "  f1.visible = look !== 'clarity-v2';\n"
      "  const glsl = `vec4 orm = texture2D(roughnessMap, uv);`;\n"
      "  mat.specularIntensityNode = mix(0.22, 0.92, wetCollar);\n"
      "  return { f1, glsl };\n"
      "}\n",
      encoding="utf-8",
    )
    res_v11_clean = audit_repo(v11_repo)
    _require(
      res_v11_clean["ok"] is True
      and res_v11_clean["metrics"]["unmountedCc0PlaceholderSwapCount"] == 0
      and res_v11_clean["metrics"]["negativeMipBiasTerrainShimmerCount"] == 0
      and res_v11_clean["metrics"]["linearEmissiveWetSheenBlowoutCount"] == 0,
      f"Expected clean v11 PASS, got: {res_v11_clean}",
    )

    # Case 33..36: v12 Traps 19..21 (FPS-LIke R868-R870 >=4-layer Additive muzzle Bloom whiteout + oversized rectangular contact AO mats; MOBA-Like R897-R898 >=80cd ground AoE pancake / hidden 3D AoE spires)
    v12_repo = base / "v12_muzzle_ao_and_aoe_traps_repo"
    (v12_repo / "src" / "sim").mkdir(parents=True)
    (v12_repo / "src" / "render").mkdir(parents=True)
    (v12_repo / "src" / "sim" / "core.ts").write_text("export const step = 1;\n" * 40, encoding="utf-8")
    (v12_repo / "src" / "render" / "vfx.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildVfx(muzzleAxialGroup: any, muzzleFlameGroup: any, zoneBounceLight: any, activeSpire: any) {\n"
      "  const m = { blending: THREE.AdditiveBlending };\n"
      "  muzzleAxialGroup.add(coreCloud, innerFlameCone, flameCone, sparksFront, sparksCross);\n"
      "  muzzleFlameGroup.add(muzzleAxialGroup, portLeft, portRight, portTop);\n"
      "  const aoPad = 1.38;\n"
      "  const wallBaseAoFootprints = [[-9.7, 2.0, 2.15, 16.9]];\n"
      "  const ring = new THREE.RingGeometry(0.9, 1.0, 48);\n"
      "  zoneBounceLight.intensity = 115.0;\n"
      "  activeSpire.visible = false;\n"
      "  return { m, aoPad, wallBaseAoFootprints, ring };\n"
      "}\n",
      encoding="utf-8",
    )
    (v12_repo / "src" / "main.ts").write_text("import { buildVfx } from './render/vfx.js';\nvoid buildVfx;\n", encoding="utf-8")
    res_v12_bad = audit_repo(v12_repo)
    _require(
      res_v12_bad["metrics"]["stackedAdditiveMuzzleBloomWhiteoutCount"] == 1
      and res_v12_bad["silentRuntimeTraps"]["stackedAdditiveMuzzleBloomWhiteouts"][0]["additiveLayerCount"] == 8
      and res_v12_bad["metrics"]["oversizedRectangularContactAoMatCount"] == 2
      and res_v12_bad["metrics"]["flatGroundCadRingAoeBlowoutCount"] == 2
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_v12_bad["findings"]),
      f"Expected v12 Traps 19..21 caught, got: {res_v12_bad['silentRuntimeTraps']}",
    )
    (v12_repo / "src" / "render" / "vfx.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildVfx(muzzleAxialGroup: any, muzzleFlameGroup: any, zoneBounceLight: any, activeSpire: any) {\n"
      "  const m = { blending: THREE.AdditiveBlending };\n"
      "  muzzleAxialGroup.add(flameCone, sparksFront);\n"
      "  muzzleFlameGroup.add(muzzleAxialGroup, portTop);\n"
      "  const aoPad = 1.14;\n"
      "  const wallBaseAoFootprints = [[-9.7, 2.0, 4.55, 1.38]];\n"
      "  const ring = new THREE.RingGeometry(0.9, 1.0, 48);\n"
      "  zoneBounceLight.intensity = 26.0;\n"
      "  activeSpire.visible = true;\n"
      "  return { m, aoPad, wallBaseAoFootprints, ring };\n"
      "}\n",
      encoding="utf-8",
    )
    res_v12_clean = audit_repo(v12_repo)
    _require(
      res_v12_clean["ok"] is True
      and res_v12_clean["metrics"]["stackedAdditiveMuzzleBloomWhiteoutCount"] == 0
      and res_v12_clean["metrics"]["oversizedRectangularContactAoMatCount"] == 0
      and res_v12_clean["metrics"]["flatGroundCadRingAoeBlowoutCount"] == 0,
      f"Expected clean v12 PASS, got: {res_v12_clean}",
    )

    # Case 37..40: v13 Traps 22..24 (FPS-LIke R874 0.30m muzzleLight x metalness>=0.80 casing Bloom pill + R873 single-axis/coord-lerp triplanar 45-deg streak + a1dbv R924 Pass 31c wet normal-wipe plastic blocks)
    v13_repo = base / "v13_casing_triplanar_and_wet_normal_traps_repo"
    (v13_repo / "src" / "sim").mkdir(parents=True)
    (v13_repo / "src" / "render").mkdir(parents=True)
    (v13_repo / "src" / "sim" / "core.ts").write_text("export const step = 1;\n" * 40, encoding="utf-8")
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildScene(renderer: any, positionWorld: any, normalWorld: any, wetTideCollar: any, rockSplash: any, combUnp: any) {\n"
      "  renderer.info.autoReset = false;\n"
      "  const composer = new THREE.EffectComposer(renderer);\n"
      "  const muzzleLight = new THREE.SpotLight(0xff8c2e, 78, 12.5, 2.1, 0.82, 2.0);\n"
      "  const fpCasingMat = new THREE.MeshStandardMaterial({ color: 0xd8a84c, metalness: 0.92, roughness: 0.20 });\n"
      "  const glslWall = `vec2 wpBase = vec2(vWallNormalX > 0.5 ? vWallWorldPos.z : vWallWorldPos.x, vWallWorldPos.y);`;\n"
      "  const badTriUv = mix(vec2(positionWorld.x, positionWorld.y), vec2(positionWorld.z, positionWorld.y), normalWorld.x);\n"
      "  const badWetScale = mix(float(1.0), float(0.08), wetTideCollar);\n"
      "  const badRockN = mix(combUnp, vec3(0.0, 0.0, 1.0), rockSplash.mul(0.84));\n"
      "  return { composer, muzzleLight, fpCasingMat, glslWall, badTriUv, badWetScale, badRockN, dc: renderer.info.render.calls };\n"
      "}\n",
      encoding="utf-8",
    )
    (v13_repo / "src" / "main.ts").write_text(
      "import { buildScene } from './render/weapon_and_env.js';\nvoid buildScene;\n",
      encoding="utf-8",
    )
    res_v13_bad = audit_repo(v13_repo)
    _require(
      res_v13_bad["metrics"]["nearFieldMuzzleLightMetallicCasingBlowoutCount"] == 1
      and res_v13_bad["metrics"]["coordLerpOrSingleAxisTriplanarStreakCount"] == 2
      and res_v13_bad["metrics"]["wetNormalWipePlasticBlockCount"] == 2
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_v13_bad["findings"]),
      f"Expected v13 Traps 22..24 caught, got: {res_v13_bad['silentRuntimeTraps']}",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildScene(renderer: any, positionWorld: any, normalWorld: any, wetTideCollar: any, rockSplash: any, combUnp: any) {\n"
      "  renderer.info.autoReset = false;\n"
      "  const composer = new THREE.EffectComposer(renderer);\n"
      "  const muzzleLight = new THREE.SpotLight(0xff8c2e, 78, 12.5, 2.1, 0.82, 2.0);\n"
      "  const fpCasingMat = new THREE.MeshStandardMaterial({ color: 0xd8a84c, metalness: 0.92, roughness: 0.24 });\n"
      "  fpCasingMat.onBeforeCompile = (sh: any) => { sh.fragmentShader += 'gl_FragColor.rgb = min(gl_FragColor.rgb, vec3(1.42));'; };\n"
      "  const w = pow(normalWorld.abs(), 4.0);\n"
      "  const goodWetScale = mix(float(1.0), float(0.48), wetTideCollar);\n"
      "  const goodRockN = mix(combUnp, vec3(0.0, 0.0, 1.0), rockSplash.mul(0.28));\n"
      "  return { composer, muzzleLight, fpCasingMat, w, goodWetScale, goodRockN, dc: renderer.info.render.calls };\n"
      "}\n",
      encoding="utf-8",
    )
    res_v13_clean = audit_repo(v13_repo)
    _require(
      res_v13_clean["ok"] is True
      and res_v13_clean["metrics"]["nearFieldMuzzleLightMetallicCasingBlowoutCount"] == 0
      and res_v13_clean["metrics"]["coordLerpOrSingleAxisTriplanarStreakCount"] == 0
      and res_v13_clean["metrics"]["wetNormalWipePlasticBlockCount"] == 0,
      f"Expected clean v13 PASS, got: {res_v13_clean}",
    )

    # Case 41..42: Shorthand decimal reverse smoothstep (1., .16) + Trap 25 Mixamo 0.01 unapplied armature matrix_world.inverted() 100x vertex explosion
    (v13_repo / "tools").mkdir(parents=True)
    (v13_repo / "tools" / "bad_mixamo_kit.py").write_text(
      "def attach_kit(arm, kit_obj):\n"
      "  inv_m = arm.matrix_world.inverted()\n"
      "  kit_obj.data.transform(inv_m)\n"
      "  kit_obj.parent = arm\n"
      "  kit_obj.modifiers.new('Skin', type='ARMATURE')\n",
      encoding="utf-8",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "export function buildPlume() { return `float m = smoothstep(1., .16, dist);`; }\n",
      encoding="utf-8",
    )
    res_v13b_bad = audit_repo(v13_repo)
    _require(
      res_v13b_bad["metrics"]["reverseGlslSmoothstepCount"] == 1
      and res_v13b_bad["metrics"]["mixamoUnappliedScaleParentInversionCount"] == 1,
      f"Expected shorthand reverse smoothstep & Mixamo 100x inversion caught, got: {res_v13b_bad['silentRuntimeTraps']}",
    )
    (v13_repo / "tools" / "bad_mixamo_kit.py").write_text(
      "import bpy\n"
      "def attach_kit(arm, kit_obj):\n"
      "  bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)\n"
      "  inv_m = arm.matrix_world.inverted()\n"
      "  kit_obj.parent = arm\n"
      "  kit_obj.modifiers.new('Skin', type='ARMATURE')\n",
      encoding="utf-8",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "export function buildPlume() { return `float m = 1.0 - smoothstep(.16, 1., dist);`; }\n",
      encoding="utf-8",
    )
    res_v13b_clean = audit_repo(v13_repo)
    _require(
      res_v13b_clean["ok"] is True
      and res_v13b_clean["metrics"]["reverseGlslSmoothstepCount"] == 0
      and res_v13b_clean["metrics"]["mixamoUnappliedScaleParentInversionCount"] == 0,
      f"Expected shorthand forward smoothstep & applied-scale armature PASS, got: {res_v13b_clean}",
    )

    # Case 43..44: FPS-LIke R875 >2.5x HDR Additive muzzle spark double-bokeh orb trap
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "function createMuzzleSparksMaterial() {\n"
      "  return new THREE.ShaderMaterial({\n"
      "    blending: THREE.AdditiveBlending,\n"
      "    fragmentShader: `void main(){ gl_FragColor = vec4(col * 9.6, a); }`,\n"
      "  });\n"
      "}\n"
      "export { createMuzzleSparksMaterial };\n",
      encoding="utf-8",
    )
    res_v13c_bad = audit_repo(v13_repo)
    _require(
      res_v13c_bad["metrics"]["stackedAdditiveMuzzleBloomWhiteoutCount"] == 1,
      f"Expected 9.6x HDR Additive muzzle spark bokeh caught, got: {res_v13c_bad['silentRuntimeTraps']}",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "function createMuzzleSparksMaterial() {\n"
      "  return new THREE.ShaderMaterial({\n"
      "    blending: THREE.AdditiveBlending,\n"
      "    fragmentShader: `void main(){ gl_FragColor = vec4(col * 2.12, a); }`,\n"
      "  });\n"
      "}\n"
      "export { createMuzzleSparksMaterial };\n",
      encoding="utf-8",
    )
    res_v13c_clean = audit_repo(v13_repo)
    _require(
      res_v13c_clean["ok"] is True
      and res_v13c_clean["metrics"]["stackedAdditiveMuzzleBloomWhiteoutCount"] == 0,
      f"Expected <=2.12 HDR Additive muzzle spark PASS, got: {res_v13c_clean}",
    )

    # Case 45..50: v14 Traps 26..28 (super-unity PBR diffuse albedo, unfiltered Box3 character height shrink, desynced puddle Reflector height mask)
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildV14Bad(mat: any, soldierScene: any, uCobbleHeight: any, Reflector: any, puddlePlaneGeo: any) {\n"
      "  mat.color.setRGB(1.32, 1.22, 1.08);\n"
      "  mat.emissive.setHex(0x000000);\n"
      "  mat.onBeforeCompile = (sh: any) => {\n"
      "    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>\\ndiffuseColor.rgb *= 1.48;');\n"
      "  };\n"
      "  const sBox = new THREE.Box3().setFromObject(soldierScene);\n"
      "  const rawH = sBox.max.y - sBox.min.y;\n"
      "  const baseScale = 1.78 / rawH;\n"
      "  const puddleShader = { uniforms: { uCobbleHeight }, fragmentShader: `void main(){ float mask = smoothstep(0.2, 0.5, pField(vUv)); gl_FragColor = vec4(1.0, 1.0, 1.0, mask); }` };\n"
      "  const puddleReflector = new Reflector(puddlePlaneGeo, { shader: puddleShader });\n"
      "  return { baseScale, puddleReflector };\n"
      "}\n",
      encoding="utf-8",
    )
    res_v14_bad = audit_repo(v13_repo)
    _require(
      res_v14_bad["metrics"]["superUnityPbrDiffuseAlbedoCount"] == 2
      and res_v14_bad["metrics"]["unfilteredCharacterBox3HeightShrinkCount"] == 1
      and res_v14_bad["metrics"]["desyncedPuddleReflectorHeightMaskCount"] == 1
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_v14_bad["findings"]),
      f"Expected v14 Traps 26..28 caught, got: {res_v14_bad['silentRuntimeTraps']}",
    )

    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildV14Clean(mat: any, runeMat: any, soldierScene: any, uCobbleHeight: any, Reflector: any, puddlePlaneGeo: any) {\n"
      "  mat.color.setRGB(0.84, 0.80, 0.74);\n"
      "  const isRune = true;\n"
      "  if (isRune) { runeMat.color.setRGB(1.18, 0.54, 0.24); runeMat.emissive.setHex(0xd84e14); }\n"
      "  const sBox = new THREE.Box3();\n"
      "  const tmpBox = new THREE.Box3();\n"
      "  soldierScene.traverse((n: any) => {\n"
      "    if (!n.isMesh || /weapon|rifle|armorkit/i.test(n.name)) return;\n"
      "    tmpBox.setFromObject(n);\n"
      "    sBox.union(tmpBox);\n"
      "  });\n"
      "  const rawH = sBox.max.y - sBox.min.y;\n"
      "  const baseScale = 1.78 / rawH;\n"
      "  const puddleShader = { uniforms: { uCobbleHeight }, fragmentShader: `void main(){ float stoneH = texture2D(uCobbleHeight, vUv).r; float groutMask = 1.0 - stoneH; float crownBreakup = 1.0 - stoneH * 0.8; gl_FragColor = vec4(1.0, 1.0, 1.0, groutMask * crownBreakup); }` };\n"
      "  const puddleReflector = new Reflector(puddlePlaneGeo, { shader: puddleShader });\n"
      "  return { baseScale, puddleReflector };\n"
      "}\n",
      encoding="utf-8",
    )
    res_v14_clean = audit_repo(v13_repo)
    _require(
      res_v14_clean["ok"] is True
      and res_v14_clean["metrics"]["superUnityPbrDiffuseAlbedoCount"] == 0
      and res_v14_clean["metrics"]["unfilteredCharacterBox3HeightShrinkCount"] == 0
      and res_v14_clean["metrics"]["desyncedPuddleReflectorHeightMaskCount"] == 0,
      f"Expected clean v14 PASS, got: {res_v14_clean}",
    )

    # Case 51..54: v15 Traps 29..30 (untextured bmesh rig gear attachment & damped dielectric missing wet specularIntensityNode)
    (v13_repo / "tools" / "blender").mkdir(parents=True, exist_ok=True)
    bad_gear_py = v13_repo / "tools" / "blender" / "gear_kit_bad.py"
    bad_gear_py.write_text(
      "import bpy, bmesh\n"
      "def attach_gear(arm):\n"
      "  mat = bpy.data.materials.new('Vest')\n"
      "  bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')\n"
      "  bsdf.inputs['Base Color'].default_value = (0.2, 0.22, 0.18, 1.0)\n"
      "  bm = bmesh.new()\n"
      "  dvert = bm.verts.layers.deform.verify()\n"
      "  bmesh.ops.create_cube(bm, size=0.25)\n"
      "  obj = bpy.data.objects.new('Gear_Kit', bpy.data.meshes.new('GearMesh'))\n"
      "  mod = obj.modifiers.new(name='Armature', type='ARMATURE')\n"
      "  mod.object = arm\n",
      encoding="utf-8",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three/webgpu';\n"
      "import { float, mix } from 'three/tsl';\n"
      "export function buildWetStoneBad(rough: any, wetTideCollar: any) {\n"
      "  const mat = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.88, metalness: 0.0, specularIntensity: 0.22 });\n"
      "  rough = mix(rough, float(0.18), wetTideCollar);\n"
      "  mat.roughnessNode = rough;\n"
      "  return mat;\n"
      "}\n",
      encoding="utf-8",
    )
    res_v15_bad = audit_repo(v13_repo)
    _require(
      res_v15_bad["metrics"]["untexturedBmeshRigAttachmentCount"] == 1
      and res_v15_bad["metrics"]["wetDielectricMissingSpecularIntensityCount"] == 1
      and any(f["code"] == "THREEJS_SILENT_RUNTIME_TRAPS" for f in res_v15_bad["findings"]),
      f"Expected v15 Traps 29..30 caught, got: {res_v15_bad['silentRuntimeTraps']}",
    )

    bad_gear_py.write_text(
      "import bpy, bmesh\n"
      "def bake_gear_with_pbr_maps(arm):\n"
      "  mat = bpy.data.materials.new('VestPBR')\n"
      "  tex = mat.node_tree.nodes.new('ShaderNodeTexImage')\n"
      "  bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')\n"
      "  bm = bmesh.new()\n"
      "  dvert = bm.verts.layers.deform.verify()\n"
      "  bmesh.ops.create_cube(bm, size=0.25)\n",
      encoding="utf-8",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three/webgpu';\n"
      "import { float, mix } from 'three/tsl';\n"
      "export function buildWetStoneClean(rough: any, wetTideCollar: any) {\n"
      "  const mat = new THREE.MeshPhysicalNodeMaterial({ roughness: 0.88, metalness: 0.0, specularIntensity: 0.24 });\n"
      "  rough = mix(rough, float(0.16), wetTideCollar);\n"
      "  mat.roughnessNode = rough;\n"
      "  mat.specularIntensityNode = mix(float(0.24), float(0.96), wetTideCollar);\n"
      "  return mat;\n"
      "}\n",
      encoding="utf-8",
    )
    res_v15_clean = audit_repo(v13_repo)
    _require(
      res_v15_clean["ok"] is True
      and res_v15_clean["metrics"]["untexturedBmeshRigAttachmentCount"] == 0
      and res_v15_clean["metrics"]["wetDielectricMissingSpecularIntensityCount"] == 0,
      f"Expected clean v15 PASS, got: {res_v15_clean}",
    )

    # Case 55..56: Trap 21 hero-torso AoE faction-color bleed (MOBA-Like R908 96cd @ y=2.05m floods 1.45m hero torso; R909 16cd @ y=1.15m passes)
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildAoeTorsoBleedBad(zoneBounceLight: any) {\n"
      "  const ring = new THREE.RingGeometry(0.9, 1.0, 48);\n"
      "  zoneBounceLight.position.set(0.0, 2.05, 0.0);\n"
      "  zoneBounceLight.intensity = 96.0;\n"
      "  return ring;\n"
      "}\n",
      encoding="utf-8",
    )
    res_v15_torso_bad = audit_repo(v13_repo)
    _require(
      res_v15_torso_bad["metrics"]["flatGroundCadRingAoeBlowoutCount"] == 1
      and res_v15_torso_bad["silentRuntimeTraps"]["flatGroundCadRingAoeBlowouts"][0]["kind"] == "hero_torso_aoe_faction_color_bleed",
      f"Expected Trap 21 hero_torso_aoe_faction_color_bleed caught, got: {res_v15_torso_bad['silentRuntimeTraps']}",
    )
    (v13_repo / "src" / "render" / "weapon_and_env.ts").write_text(
      "import * as THREE from 'three';\n"
      "export function buildAoeTorsoBleedClean(zoneBounceLight: any) {\n"
      "  const ring = new THREE.RingGeometry(0.9, 1.0, 48);\n"
      "  zoneBounceLight.position.set(0.0, 1.15, 0.0);\n"
      "  zoneBounceLight.intensity = 16.0;\n"
      "  return ring;\n"
      "}\n",
      encoding="utf-8",
    )
    res_v15_torso_clean = audit_repo(v13_repo)
    _require(
      res_v15_torso_clean["ok"] is True
      and res_v15_torso_clean["metrics"]["flatGroundCadRingAoeBlowoutCount"] == 0,
      f"Expected R909 16cd @ y=1.15m AoE bounce light PASS, got: {res_v15_torso_clean}",
    )

  cases_list = [
    "healthy_single_truth_pass",
    "bloated_multi_gen_and_chained_compile_fail",
    "cross_gen_coupling_and_route_shadowed_zombie_detected",
    "dead_r186_include_hook_and_gtao_override_detected",
    "redundant_cache_key_discriminated_and_missing_autoreset_detected",
    "clean_multipass_with_autoreset_false_pass",
    "missing_path_rejected",
    "empty_repo_rejected",
    "static_bundler_dual_gen_bloat_detected",
    "reverse_glsl_smoothstep_and_points_material_detected",
    "verify_capture_receipt_pos_neg_missing",
    "verify_eval_receipt_cross_tab_contamination_pos_neg_missing",
    "custom_bundler_build_mjs_entrypoints_and_orphan_detected",
    "trap6_roughnessmap_reads_undeclared_metalness_detected",
    "verify_capture_protagonist_in_frame_frustum_gate",
    "webgpu_flat_render_role_and_renderpipeline_autoreset_detected",
    "webgpu_tsl_stage_texture_limit_overflow_detected",
    "offline_cycles_proxy_box_occluder_lightmap_trap_detected",
    "clean_single_truth_webgpu_tsl_pass",
    "double_beer_lambert_water_extinction_pos_neg",
    "non_physical_light_decay_and_reflector_hotspot_bleed_pos_neg",
    "unmounted_cc0_placeholder_swap_and_single_root_boot_ao_detected",
    "mounted_cc0_and_per_foot_boot_ao_pass",
    "verify_eval_expected_score_drift_guard",
    "double_vertical_value_darkening_and_dual_gen_brazier_flame_detected",
    "single_owner_vertical_value_and_single_gen_brazier_flame_pass",
    "reflector_weapon_roughness_false_positive_eliminated_and_reinhard_crush_detected",
    "clean_hdr_reflector_with_weapon_metal_pass",
    "weapon_attachment_and_look_guarded_brazier_false_positive_eliminated",
    "negative_mip_bias_terrain_shimmer_detected",
    "linear_emissive_wet_sheen_blowout_detected",
    "non_emissive_specular_intensity_wet_collar_and_unbiased_mip_pass",
    "stacked_additive_muzzle_bloom_whiteout_detected",
    "oversized_rectangular_contact_ao_mat_detected",
    "flat_ground_cad_ring_aoe_blowout_and_hidden_3d_spire_detected",
    "bounded_3_layer_muzzle_tight_ao_and_26cd_volumetric_aoe_pass",
    "near_field_muzzle_light_metallic_casing_bloom_pill_detected",
    "coord_lerp_and_single_axis_triplanar_45deg_streak_detected",
    "wet_normal_wipe_plastic_block_melt_detected",
    "hdr_clamped_casing_3sample_triplanar_and_preserved_wet_normals_pass",
    "shorthand_decimal_reverse_smoothstep_and_mixamo_100x_inversion_detected",
    "shorthand_forward_smoothstep_and_applied_armature_scale_pass",
    "overbright_9_6x_additive_muzzle_spark_bokeh_detected",
    "bounded_2_12x_additive_muzzle_spark_pass",
    "super_unity_pbr_diffuse_albedo_energy_violation_detected",
    "energy_conserving_pbr_albedo_with_rune_emissive_exempt_pass",
    "unfiltered_character_box3_weapon_height_shrink_detected",
    "filtered_character_submesh_box3_height_norm_pass",
    "desynced_puddle_reflector_radial_mask_detected",
    "height_synced_puddle_reflector_crown_breakup_pass",
    "untextured_bmesh_rig_gear_attachment_detected",
    "baked_pbr_texture_rig_gear_pass",
    "wet_dielectric_missing_specular_intensity_detected",
    "physical_wet_specular_intensity_node_pass",
    "hero_torso_aoe_faction_color_bleed_96cd_detected",
    "ground_hugging_16cd_aoe_bounce_light_pass",
  ]
  print(json.dumps({
    "ok": True,
    "selftest": "PASS",
    "caseCount": len(cases_list),
    "cases": cases_list,
  }))
  return 0


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--repo", type=Path, help="Path to game repository root to audit (read-only)")
  parser.add_argument("--verify-capture", type=Path, help="Verify capture/telemetry JSON receipt before blind-eval")
  parser.add_argument("--verify-eval", type=Path, help="Verify blind-eval JSON receipt for cross-tab contamination/integrity")
  parser.add_argument("--max-ratio", type=float, default=8.0, help="Max render/sim line ratio (default: 8.0)")
  parser.add_argument("--max-render-files", type=int, default=24, help="Max render module count (default: 24)")
  parser.add_argument("--max-single-lines", type=int, default=1500, help="Max lines per render file (default: 1500)")
  parser.add_argument("--max-shader-patches", type=int, default=12, help="Max WebGL2 shader patch sites (default: 12)")
  parser.add_argument("--max-unreachable-lines", type=int, default=400, help="Max unreachable runtime lines (default: 400)")
  parser.add_argument("--max-dead-bundle-mib", type=float, default=1.0, help="Max dead/superseded static URL bundle MiB (default: 1.0)")
  parser.add_argument("--max-p95-ms", type=float, default=20.0, help="Max capture p95 frame time in ms (default: 20.0)")
  parser.add_argument("--require-player-in-frame", action="store_true", help="Require explicit *InFrame/*InFrustum protagonist framing assertion in capture receipt")
  parser.add_argument("--expected-keywords", type=str, default="", help="Comma-separated domain keywords expected in blind-eval critique")
  parser.add_argument("--forbidden-keywords", type=str, default="", help="Comma-separated cross-domain keywords forbidden in blind-eval critique")
  parser.add_argument("--expected-score", type=float, default=None, help="Optional reported round score to cross-verify against blind-eval JSON score")
  parser.add_argument("--selftest", action="store_true", help="Run built-in positive/negative/missing-input self-tests")
  args = parser.parse_args(argv)

  if args.selftest:
    return run_selftest()
  if args.repo is None and args.verify_capture is None and args.verify_eval is None:
    parser.error("Provide --repo <path>, --verify-capture <json>, --verify-eval <json>, or --selftest")

  try:
    if args.verify_capture is not None or args.verify_eval is not None:
      combined: dict[str, Any] = {"ok": True}
      if args.verify_capture is not None:
        cap_rep = verify_capture_receipt(
          args.verify_capture.resolve(),
          max_p95_ms=args.max_p95_ms,
          require_player_in_frame=args.require_player_in_frame,
        )
        combined["captureGate"] = cap_rep
        combined["ok"] = combined["ok"] and bool(cap_rep["ok"])
      if args.verify_eval is not None:
        exp_kw = [s.strip() for s in args.expected_keywords.split(",") if s.strip()]
        forb_kw = [s.strip() for s in args.forbidden_keywords.split(",") if s.strip()]
        eval_rep = verify_eval_receipt(
          args.verify_eval.resolve(),
          expected_keywords=exp_kw or None,
          forbidden_keywords=forb_kw or None,
          expected_score=args.expected_score,
        )
        combined["evalGate"] = eval_rep
        combined["ok"] = combined["ok"] and bool(eval_rep["ok"])
      print(json.dumps(combined, ensure_ascii=False, indent=2))
      return 0 if combined["ok"] else 1

    report = audit_repo(
      args.repo.resolve(),
      max_render_to_sim_ratio=args.max_ratio,
      max_render_files=args.max_render_files,
      max_single_render_lines=args.max_single_lines,
      max_shader_patch_sites=args.max_shader_patches,
      max_unreachable_runtime_lines=args.max_unreachable_lines,
      max_dead_bundle_mib=args.max_dead_bundle_mib,
    )
  except (FileNotFoundError, ValueError) as exc:
    print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
    return 2

  print(json.dumps(report, ensure_ascii=False, indent=2))
  return 0 if report["ok"] else 1


if __name__ == "__main__":
  raise SystemExit(main())
