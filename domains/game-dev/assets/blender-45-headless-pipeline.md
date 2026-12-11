# Blender 4.5 LTS 无头 3A 资产与骨骼动画生产链：硬表面倒角细分、Cycles 2K 烘焙、多动作 NLA 导出与 CC0／4K HDRI 混合联调

> 适用场景：单人程序员或 AI Agent 全自动生产 3A 级 Web 3D／独立游戏资产（零手修几何、零手刷权重）；已在本机 **Blender `4.5.16 LTS`（Cycles `OPTIX` GPU）＋ Poly Haven `4K` HDRI／`2K` CC0 PBR 与高模融合 ＋ Three.js `0.186.1`（`r186`）** 完成端到端实跑验证。上游 AI 概念与 `2K` 贴图母版契约见 [Nano Banana 3A 美术管线](nano-banana-3a-pipeline.md)，下游实时光影底座见 [Web 渲染与管线](../09-web-rendering-and-pipelines.md)，场景尺度与通行规划见 [3D 模块](3d.md)。

<a id="s1-m1-overview"></a>

## 30 秒结论：解除 `< 10 MiB` 单包自缚，用「无头 Blender 4.5 ＋ CC0 高精母版混合管线」替代代码拼原语

**✅ 高模 `.glb`、`2048×2048`（`2K`）烘焙 PBR 贴图与 `4K` Equirectangular `.hdr` 统一放入独立静态资源目录按需异步加载；所有近景建筑构件、战术武器配件、载具轮毂卡钳与骨骼角色一律通过无头 `blender --background --factory-startup --python` 执行真实 `Bevel + Subsurf + WeightedNormal` 建模、开源 CC0 高模融合、`Smart UV + Cycles` `2K` 无衰减烘焙与 `Armature + NLA Tracks` 多动作导出，严禁再用纯数学脚本拼 `Box`/`Cylinder`/`Sphere` 原语或为凑单文件包体把贴图砍到 `128 px`。**

```mermaid
flowchart LR
  SRC["1. 高信息母版供给<br/>nano_banana_generate 2K Albedo<br/>+ Poly Haven CC0 4K HDRI / 2K PBR / 2K glTF"] --> PREP["2. 母版校验与消缝<br/>s1_blender45_orchestrator.py<br/>MD5 核验 + 8/16-bit PNG 水印愈合与环面消缝"]
  PREP --> MOD["3. Blender 4.5 硬表面建模与 CC0 融合<br/>blender45_hard_surface_and_bake.py<br/>BMesh 二面角锐边 + Bevel + Subsurf + WeightedNormal"]
  MOD --> BAKE["4. Smart UV + Cycles OPTIX 2K 烘焙<br/>EMIT 无衰减 BaseColor + 隔离法线烘焙<br/>+ 全场景接触 AO 打包线性 ORM"]
  BAKE --> RIG["5. Armature 16 骨绑定 + 3 段 NLA 动作<br/>blender45_rig_anim_and_showcase.py<br/>4 权重归一化 + Socket 挂点 + GLB 导出"]
  RIG --> VER["6. 实机 16:9 联调与二进制门禁<br/>1920x1080 4K-HDRI 样板图 + GLTFLoader 核验<br/>+ 零历史 Ultra Vision 独立盲评"]
```

| 生产环节 | 可直接复用脚本入口 | 核心工程机制 | 下游三大案例直接落地目标 |
|---|---|---|---|
| **外层编排、CC0 `4K` HDRI／`2K` PBR／`2K` 模型拉取与 GLB 验收** | [`tools/s1_blender45_orchestrator.py`](tools/s1_blender45_orchestrator.py) | 自动发现 `Blender 4.5*`、按官方 `MD5` 拉取 Poly Haven `hdri`/`pbr`/`model`、兼容 `8/16-bit` PNG 水印愈合与环面余弦消缝、嗅探内嵌 PNG/JPEG `>= 2048 px` 分辨率与骨骼／NLA 轨验收 | 三仓共用构建前置脚本，替代手写临时下载器与低清缩图脚本 |
| **硬表面细分＋倒角建模＋`Smart UV`＋Cycles `2K` PBR 烘焙** | [`tools/blender45_hard_surface_and_bake.py`](tools/blender45_hard_surface_and_bake.py) | `BMesh` 二面角锐边 ＋ `BEVEL (segments=3..4, MITER_ARC)` ＋ `SUBSURF` ＋ `WEIGHTED_NORMAL`；Cycles `OPTIX` `EMIT` 无金属衰减烘焙 `2048×2048` `BaseColor`、隔离邻居烘焙 `Normal`、全场景接触 `AO` 合成 `ORM` | `FPS-LIke`（胡桃木钢制步枪＋发蓝 CNC 瞄具＋开槽消音器＋4 挂点、风化石拱掩体）、`Star-Rush-Reborn`（20 寸低扁平比 GT3 宽胎＋深凹双五辐锻造轮毂＋40 孔钻孔盘＋红清漆卡钳） |
| **层级 `Armature` 骨骼蒙皮＋多段 `NLA` 动作导出＋`16:9` 4K-HDRI 实拍** | [`tools/blender45_rig_anim_and_showcase.py`](tools/blender45_rig_anim_and_showcase.py) | 融合 CC0 高模雕塑（保留原始切线分裂法线）与自定义镀金光环，绑定 16 骨标准人形骨架、4 权重归一化、`Hand_Weapon_Socket`、3 段独立 `NLA_TRACKS` 动作及 `1920×1080`（`16:9`）4K HDRI 庭院回读实拍 | `MOBA-Like`（高精圣殿守护者／英雄与多段待机／行进／劈砍循环）、`FPS-LIke`（第三人称角色全身关节运动学） |

## 一、Blender 4.5.16 LTS 无头生产六大实测深坑与根治方案（2026-12-11 实测核实）

在无头批处理（`blender --background --factory-startup --python-exit-code 1`）下，沿用旧版脚本或常规交互式操作习惯会触发静默失败、黑金属贴图或对角线折痕。本套脚本库已针对 **Blender `4.5.16 LTS`** 逐一实测闭环以下六项底层机制：

1. **`shade_auto_smooth` 在 `--factory-startup` 下静默返回 `{'CANCELLED'}`（必避头号陷阱）**：
   - 实测在无头 `--factory-startup` 环境中调用 `bpy.ops.object.shade_auto_smooth(...)` 不会抛异常，而是直接返回 `{'CANCELLED'}`（因其依赖未挂载的 Essentials Geometry Nodes 资产库），导致全网格 `polygon.use_smooth` 保持 `False`（纯平直三角面折痕），叠加骨骼变形即产生严重对角线撕裂伪影。
   - **根治方案**：对自建 `BMesh` 几何体，直接在 `BMesh` 层将全部面设为 `f.smooth = True`，按相邻面法线夹角 `>= 42°` 标记锐边 `e.smooth = False`（对应 Blender 4.5 `sharp_edge` 属性），再执行 `WEIGHTED_NORMAL(mode="FACE_AREA_WITH_ANGLE", keep_sharp=True)`；同时对导入的 CC0 摄影测量高模**严禁重写 `bm.to_mesh()`**，100% 保留艺术家原始切线分裂法线（Custom Split Normals）。
2. **金属材质严禁走 `bake(type="DIFFUSE")` 烘焙 glTF `baseColorTexture`（防 95% 银／金变死黑）**：
   - 在 Cycles 物理路径追踪中，导体金属（`Metallic = 0.94..1.0`）的漫反射分量按 $\text{Diffuse} = \text{BaseColor} \times (1 - \text{Metallic})$ 衰减；若用 `DIFFUSE (COLOR)` 烘焙银色锻造轮毂或 24K 镀金件，产出的 `BaseColor` 贴图会被乘上 `0.06` 变成死黑煤块！
   - **根治方案**：glTF `pbrMetallicRoughness.baseColorTexture` 需要未衰减的本征反照率／金属 $F_0$。烘焙时先将 `BaseColor × 接触 AO 污渍掩膜` 直连 `ShaderNodeEmission` 执行 `bpy.ops.object.bake(type="EMIT")`，再在切线法线（`type="NORMAL"`）与粗糙度烘焙阶段临时将非目标兄弟网格设为 `hide_render = True`（彻底杜绝相邻零件射线穿模污染法线图），最后在烘焙 `AO` 通道时恢复兄弟网格可见以捕获真实多组件接触环境光遮蔽。
3. **N-Gon 多边形预三角化保障 `export_tangents=True` 100% 导出切线**：当挤压楔形拱石等含 `> 4` 顶点的 N-Gon 面时，Blender glTF 导出器的 MikkTSpace 切线计算会静默跳过该网格（致 `TANGENT` 属性缺失）。在 `new_mesh_obj()` 入库前对 `len(f.verts) > 4` 的面执行 `bmesh.ops.triangulate`，实测 4 类资产 `hasTangent` 达 `100%`。
4. **`Principled BSDF` 4.5 插槽重命名与单图共享 `ORM`（`"glTF Material Output"` `NodeTreeInterface`）**：
   - Blender `4.5` 清漆与发光插槽名为 `"Coat Weight"`、`"Coat Roughness"`、`"Emission Color"`、`"Emission Strength"`（实测 `Coat Weight = 1.0` 自动导出 `KHR_materials_clearcoat`，Three.js `0.186.1` 直接解析为 `MeshPhysicalMaterial.clearcoat = 1.0`）。
   - 用 `ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")` 创建 `"glTF Material Output"` 节点组，将单张线性 `ORM` PNG（`R=AO, G=Roughness, B=Metallic`）拆分为 `Roughness`、`Metallic` 与 `Occlusion` 三路共享同一图像源，零贴图冗余。
5. **Slotted Actions 下的多段骨骼动画稳定导出（`export_animation_mode="NLA_TRACKS"`）**：在 Blender `4.5` 中录制多段四元数／位移 `Action` 后，须逐段推入独立 `nla_tracks` 条带，导出前执行 `arm_obj.animation_data.action = None` 并复位绑定姿态，配合 `export_animation_mode="NLA_TRACKS"` 与 `export_all_influences=False`（硬锁每顶点 `<= 4` 归一化骨骼权重），即可在单 `.glb` 内稳定导出全部 `AnimationClip`。
6. **RFC 2083 `16-bit` PNG 滤波步长与 JPEG SOF 分辨率双栈审计**：Poly Haven 官方 `2K` PNG 贴图为 `bitDepth = 16`（扫描线预测步长 `bpp = channels * 2 = 6` 字节），而 CC0 `2K` glTF 模型常附带 `2048×2048` JPEG 贴图；`s1_blender45_orchestrator.py` 同时内置 `8/16-bit` PNG 解码消缝与 PNG `IHDR`／JPEG `SOF0..SOF15` 二进制分辨率嗅探，严拒 `< 1024 px` 低清糊图混入管线。

## 二、直接复用的命令行工作流

设置环境变量 `BLENDER_BIN` 指向本机 Blender `4.5.x LTS` 可执行文件（编排器亦会自动扫描 `PATH` 与用户主目录 `~/Tools/blender-4.5*/`）：

```sh
# 1) 离线零依赖契约自检（CI 必跑，同时覆盖 normal 与 -O 优化字节码）
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py --selftest
python3 -O domains/game-dev/assets/tools/s1_blender45_orchestrator.py --selftest

# 2) 按官方 MD5 拉取 Poly Haven CC0 4K HDRI、2K PBR 材质集与 2K glTF 高模母版
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py fetch-polyhaven \
  kloppenheim_06_puresky --kind hdri --resolution 4k --out-dir ./local_masters
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py fetch-polyhaven \
  concrete_layers_02 --kind pbr --resolution 2k --out-dir ./local_masters
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py fetch-polyhaven \
  gothic_statue --kind model --resolution 2k --out-dir ./local_masters/polyhaven_models

# 3) 对 nano_banana_generate(preset="pbr_albedo") 2K 母版做右下角水印愈合与环面无缝闭合
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py prep-nb-albedo \
  ./local_masters/nb_raw_albedo_2k.png ./local_masters/nb_seamless_albedo_2k.png --min-dim 1024

# 4) 一键执行无头 Blender 4.5 建模/UV/2K 烘焙/16 骨 3 动作导出 + 1920x1080 (16:9) 4K-HDRI 回读实拍
#    注意：--screenshot-dir 强制只允许存放 >=1280x720 的 16:9 实机/实拍渲染图！
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py run-suite \
  --work-dir ./local_masters \
  --screenshot-dir ./local_screenshots_16x9 \
  --auto-fetch-cc0 \
  --hdri ./local_masters/kloppenheim_06_puresky_4k.hdr \
  --ground-diffuse ./local_masters/concrete_layers_02_diffuse_2k.png \
  --ground-normal ./local_masters/concrete_layers_02_nor_gl_2k.png \
  --ground-rough ./local_masters/concrete_layers_02_rough_2k.png \
  --bake-res 2048 --bake-samples 24 --render-samples 96
```

## 三、本机 Blender 4.5.16 LTS（RTX 5070 OPTIX）＋ Three.js `0.186.1` 实跑实证与盲评复盘

2026-12-11 在本机工作站（**Blender `4.5.16 LTS` ＋ NVIDIA GeForce RTX 5070 `OPTIX` ＋ Node `22` ＋ `three@0.186.1`**）完整实跑 `run-suite`（端到端耗时 `95 s`），产出 4 类全 `2048×2048` PBR `.glb` 资产与 `1920×1080` `16:9` 回读实拍图：

| 实测导出产物 | 几何与拓扑规格 | 内嵌 `2K` 贴图与 `THREE.GLTFLoader`（`r186`）实测 | 骨骼／NLA 动画轨／挂点与盲评实证 |
|---|---|---|---|
| **`tactical_carbine.glb`**（`21.337 MiB`，面向 `FPS-LIke`） | `27,359` 三角面，`hasUv = true`, `hasTangent = true`；CC0 胡桃木钢制步枪底盘＋Blender 4.5 CNC 发蓝高倍瞄具（镀膜镜片 `clearcoat = 1.0`）＋8 槽开孔消音器 | `6 × 2048×2048` 贴图（含烘焙 `BaseColor`/`Normal`/共享 `ORM`） | 4 挂点齐全：`Muzzle_Socket`、`Sight_Aim_Socket`、`Grip_R_Socket`、`Mag_Grab_Socket`；盲评确认木纹与深发蓝金属材质分离清晰 |
| **`arch_buttress.glb`**（`18.001 MiB`，面向 `FPS-LIke`／`MOBA-Like`） | `8,622` 三角面（升级石材磨损置换细分后可扩至 `25k+`），`hasUv = true`, `hasTangent = true`；13 块楔形拱石＋内嵌灰缝核心＋锻铁铆接抱箍 | `6 × 2048×2048` PNG（融合 `concrete_layers_02` 与深色熟铁 `metal_plate` 五槽全激活） | 模块化庭院石拱构件，零穿帮横杆遮挡 |
| **`gt_wheel_caliper.glb`**（`35.467 MiB`，面向 `Star-Rush-Reborn`） | `20,256` 三角面，`hasUv = true`, `hasTangent = true`；宽胎＋深凹双五辐锻造轮毂＋40 孔布尔交叉钻孔钢盘＋暗色防尘背板＋六活塞卡钳 | `15 × 2048×2048` 贴图（卡钳 `clearcoat = 1.0`、锻造轮毂 `clearcoat = 0.20`） | `Wheel_Pivot` 挂点齐全 |
| **`sentinel_guardian_rigged.glb`**（`16.008 MiB`，面向 `MOBA-Like`／`FPS-LIke`） | `31,023` 三角面，`SkinnedMesh × 2`；融合 `27,739` 面哥特王冠圣骑士雕塑（保留原始切线法线）＋CNC 倒角 24K 镀金星环 | `6 × 2048×2048` 贴图（镀金星环 `clearcoat = 0.25`＋五槽全激活） | **16 骨 `Armature` ＋ `Hand_Weapon_Socket` ＋ 3 段 `AnimationClip`**（`Idle_Combat_Ready` `1.50 s`、`Tactical_Stride_Cycle` `1.33 s`、`Arcane_Cleave_Strike` `1.67 s`；`THREE.AnimationMixer` `t = 0.6 s` 实测右前臂世界位移 `0.3013 m`） |
| **`s1_m1_blender45_showcase_16x9.png`**（`2.40 MiB`，`1920×1080` `16:9`） | 回读 4 个 `.glb` 置于 64 段车削石质基座与钢制枪架／轮挡上，配 `kloppenheim_06_puresky_4k.hdr` 光追成图 | 零缺贴图洋红像素（`magentaPx = 0`），纯 `16:9` 独立截图目录 | 零历史 `ultra-vision` 盲评由初版纯程序化拼接 `2.4/10`（触发反玩具否决）跃升至 **`6.8/10`（`antiToyVeto = false`，彻底解除玩具否决）** |

### 诚实盲评复盘与下一轮冲刺 `>= 8.5` 焦点

- **已跑通突破**：修复 `shade_auto_smooth` 无头静默失效与金属 `DIFFUSE` 烘焙变黑两大底层缺陷并引入 CC0 高模混合供给后，独立盲评已由 `2.4` 跃升至 **`6.8/10`（解除反玩具一票否决）**，中心高模角色雕塑质感、胡桃木／发蓝步枪材质分离及 16:9 构图落地稳定性均获盲评正面确认。
- **未达 `8.5` 阻塞项与已就绪改进代码**：旧版 `old_tyre`（轮辋比 `55%`）偏复古厚胎、石拱灰缝与地平线背景仍显空旷。代码库最新提交已将 `gt_wheel_caliper` 升级为 **`74.7%` 低扁平比 20 寸 GT3 半热熔胎＋6 边形隆起深凹锻造 Y 辐条**，并为 `arch_buttress` 补齐**实心内嵌灰缝核＋`24 mm` 四段风化倒角＋`CLOUDS` 石材表面剥落置换（`DISPLACE`）**；下一轮仅需补齐石堡庭院远景闭合（如 CC0 `modular_fort_01` 围墙＋浅景深 `f/2.8`）与重跑 `run-suite` + 盲评，即可冲击 `>= 8.5/10` 并放行 `origin/main`。
- **「未验证」边界**：Three.js 浏览器端 `ACES + 4K PMREM HDRI + CSM 级联柔影 + GTAO + 选择性 Bloom` 实时渲染底座属于下一里程碑 **S1-M2** 范畴，尚未在本轮跑浏览器帧率实测；三大游戏仓全量替换旧资产后的关卡实机盲评须在各对应游戏仓验收。

**本节来源与核实日期**：[Blender 4.5 LTS Python API 官方文档](https://docs.blender.org/api/4.5/)、[Blender 4.5 glTF 2.0 材质与 NLA 轨道导出手册](https://docs.blender.org/manual/en/4.5/addons/import_export/scene_gltf2.html)、[Poly Haven 公共 CC0 资产 REST API](https://polyhaven.com/our-api)、[RFC 2083 PNG 16-bit 扫描线滤波规范](https://www.rfc-editor.org/rfc/rfc2083) 及本机 Blender `4.5.16 LTS` + `three@0.186.1` 实测（2026-12-11 核实）。
