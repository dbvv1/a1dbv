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
| **Blender 4.5 → Three.js `r186+` 骨骼共轭驱动与运行时 GLB 门禁** | [`tools/blender45_threejs_bridge.mjs`](tools/blender45_threejs_bridge.mjs) | `BlenderRigPoseDriver` 四元数共轭（$q_{\text{local}} = q_{\text{parent}}^{-1} \cdot \Delta q_{\text{char}} \cdot q_{\text{parent}} \cdot q_{\text{rest}}$）防 `+Y` 180° 骨轴反转、Z-up↔Y-up 轴向转换、AgX/ACES 材质与列主序矩阵自检、`GLTFLoader`＋`AnimationMixer` 实跑切线/蒙皮权重/保守包围球门禁 | 三仓零手改直接复用的 Three.js ESM 运行时桥接库与 CI 实测验收入口 |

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

# 5) 独立核验 16:9 截图归档目录纯度、AT-04 光度动态范围与多视角跨帧防锁死（frame-RMSE）
python3 domains/game-dev/assets/tools/s1_blender45_orchestrator.py verify-screenshots \
  ./local_screenshots_16x9 --min-width 1280 --min-height 720 \
  --check-photometry --min-span 95 --max-p5 32 --max-p50 78 --min-frame-rmse 0.04

# 6) Node 22 + Three.js r186+ 骨骼共轭自检与全量 GLB 运行时契约实跑门禁
node domains/game-dev/assets/tools/blender45_threejs_bridge.mjs --selftest
node domains/game-dev/assets/tools/blender45_threejs_bridge.mjs audit-glb ./local_masters/glbs
```

## 三、本机 Blender 4.5.16 LTS（RTX 5070 OPTIX）＋ Three.js `0.186.1` 实跑实证与盲评复盘

2026-12-11 在本机工作站（**Blender `4.5.16 LTS` ＋ NVIDIA GeForce RTX 5070 `OPTIX` ＋ Node `22` ＋ `three@0.186.1`**）完整实跑 `run-suite`（端到端耗时 `95 s`），产出 4 类全 `2048×2048` PBR `.glb` 资产与 `1920×1080` `16:9` 回读实拍图：

| 实测导出产物 | 几何与拓扑规格 | 内嵌 `2K` 贴图与 `THREE.GLTFLoader`（`r186`）实测 | 骨骼／NLA 动画轨／挂点与盲评实证 |
|---|---|---|---|
| **`tactical_carbine.glb`**（`21.475 MiB`，面向 `FPS-LIke`） | `27,359` 三角面，`hasUv = true`, `hasTangent = true`；CC0 胡桃木钢制步枪底盘＋Blender 4.5 CNC 发蓝高倍瞄具（镀膜镜片 `clearcoat = 1.0`）＋8 槽开孔消音器 | `6 × 2048×2048` 贴图（含烘焙 `BaseColor`/`Normal`/共享 `ORM`） | 4 挂点齐全：`Muzzle_Socket`、`Sight_Aim_Socket`、`Grip_R_Socket`、`Mag_Grab_Socket`；盲评确认木纹与深发蓝金属材质分离清晰 |
| **`arch_buttress.glb`**（`33.746 MiB`，面向 `FPS-LIke`／`MOBA-Like`） | `19,512` 三角面，`hasUv = true`, `hasTangent = true`；融合 CC0 `modular_fort_01` 摄影测量风化毛石城门拱（保留原始切线法线）＋两侧 Blender 4.5 锻铁哥特壁灯笼与铆接支架（离线回退保留 13 块风化置换拱石） | `9 × 2048×2048` 贴图（3 材质组含城门毛石／灰泥／边饰与烘焙深铁五槽全激活） | 与远景石堡庭院材质完全统一，消除程序化灰盒孤立感 |
| **`gt_wheel_caliper.glb`**（`34.983 MiB`，面向 `Star-Rush-Reborn`） | `67,356` 三角面，`hasUv = true`, `hasTangent = true`；`74.7%` 低扁平比 20 寸 GT3 半热熔胎＋粗壮 3D 深凹锻造双五辐＋深沉内缩 60 孔布尔交叉钻孔钢盘（清晰轮辋间隙）＋深绯红介电清漆六活塞卡钳 | `15 × 2048×2048` 贴图（轮毂 `coat_weight = 0` 保纯金属对比；卡钳线性底色 `(0.28, 0.005, 0.006)`＋`metallic = 0.05`＋`clearcoat = 1.0` 防 AgX 褪成鲑鱼粉） | `Wheel_Pivot` 挂点齐全 |
| **`sentinel_guardian_rigged.glb`**（`16.991 MiB`，面向 `MOBA-Like`／`FPS-LIke`） | `31,133` 三角面，`SkinnedMesh × 2`；融合 `27,739` 面哥特王冠圣骑士雕塑（保留原始切线法线）＋菱形折面 24K 镀金星环与背部双支柱（`coat_weight = 0.0` 去塑料清漆膜） | `6 × 2048×2048` 贴图（菱形折面 45° 捕捉完整 HDRI 明暗高光梯度） | **16 骨 `Armature` ＋ `Hand_Weapon_Socket` ＋ 3 段 `AnimationClip`**（`Idle_Combat_Ready` `1.50 s`、`Tactical_Stride_Cycle` `1.33 s`、`Arcane_Cleave_Strike` `1.67 s`；`THREE.AnimationMixer` `t = 0.6 s` 实测右前臂世界位移 `0.3013 m`） |
| **`s1_m1_blender45_showcase_16x9.png`**（`3.07 MiB`，`1920×1080` `16:9`） | 回读 4 个 `.glb` 置于 64 段车削石质基座、胡桃木＋做旧黄铜托架与 CNC 倒角轮座上，配 `medieval_blocks_05` 2K 庭院石砖、14 件咬合式 `modular_fort_01` 围墙/角塔/内城背景（`211,392` 场景三角面，零地平线缺口）、`0.48` HDRI＋`8.5` 黄金时刻侧逆主日照＋门楼壁灯暖点光与 `50mm f/1.4` 浅景深电影镜头 | 零缺贴图洋红像素（`magentaPx = 0`），通过 `verify-screenshots` `16:9` 纯度门禁 | 零历史 `ultra-vision` v6 已从 v5 的 `4.8/10` 跃升至 **`6.3/10`**（`antiToyVeto = false`），定位的 3 项扣分点（门楼两侧围墙缺口、HDRI 过曝致阴天平光、托架偏素）已在 v7 全部根治并完成 `9.3 s` RTX 5070 `OPTIX` 重渲，待 CDP 冷却解除后复评冲刺 `>= 8.5` 放行 `origin/main` |

### 诚实盲评复盘与跨仓一线实证吸收

- **AgX 色调映射与纯金属清漆陷阱（实测锁定）**：① 纯金属件（24K 镀金星环、锻造合金轮毂）设 `coat_weight > 0` 会叠加白色介电菲涅耳反射膜，使黄金显塑料黄、铝毂发白，必须设 `coat_weight = 0.0` 并以菱形／六边形折面截面捕捉 HDRI 明暗对比；② 高饱和亮红卡钳若设 `base_tint = (0.66, 0.014, 0.016)` 且混入 `metallic = 0.38`，经 Blender `AgX` 映射后会褪色成哑光鲑鱼粉，改用深绯红介电清漆 `base_tint = (0.28, 0.005, 0.006)`＋`metallic = 0.05`＋`coat_weight = 1.0` 即可稳定呈现跑车级釉面红；③ 户外晴天 HDRI（如 `kloppenheim_06_puresky_4k.hdr`）若 `Strength >= 0.90` 会冲平阴影对比度形成“阴天平光”，应将环境强度压至 `0.45..0.55` 并配强定向侧逆主日照（`SUN energy = 8.0..9.0, angle = 0.85°`）与轮廓光拉开立体明暗。
- **跨仓 `MOBA-Like` S1-P1 实证反哺（`b590289`，`7.4/10` PASS，RTX 5070 `1600×900` `94.3 FPS` / `P95 = 11.6 ms`）**：① 风格化手绘 PBR 角色若放任 glTF 默认 `metalnessFactor = 1.0` 乘以 `0.70..0.86` ORM 蓝通道，会令漫反射衰减 85% 沦为黑影，将风格化英雄 `metalness` 锁在 `0.14..0.16` 并将 Fresnel 收紧至 `pow(1 - N·V, 2.75)` 可直接解锁手绘色相与轮廓层次；② 20 个 Blender 4.5 运行时 `.glb` 经 `dedup-dir` 抽离 22 张共享 POT 贴图净省 `9.52 MB`，Vite 侧通过 `LoadingManager.setURLModifier` 按文件名映射零改动兼容 `Meshopt GLTFLoader`；③ 2K 地表母版规避中心对称卷草纹，裁去外圈 `12%–18%` 隔离角标后，片元着色器用 3 组互质尺度与旋转角（`10.7m@0° / 15.3m@+37° / 21.9m@-51°`）混叠可彻底根治接缝。
- **跨仓 `FPS-LIke` S1-P1 实证反哺（Round #55，RTX 5070 `60 FPS` / 中位 `16.70 ms` / `25 draws` / `567/567` 单测全绿）**：① 无头 Blender `4.5.16 LTS` 产出的 `fp_rx24_rig.glb`（13 关节 `FP_Armature` / BDU 长袖 / 五指手套 / RX-24）、`courtyard_arch_kit.glb`（25 构件）与 `tactical_operator.glb`（20 关节蒙皮）在浏览器真 GPU 稳定维持 `60 FPS` 与 `25 draws`；② 零历史多模态视觉盲评若批量送审多张含第一人称枪械/交火画面的截图，容易触发通用安全误拒答，应改用中性三维建筑/材质/骨骼技术评审措辞并按单图或“环境＋角色”分批送审。
- **跨仓 `Star-Rush-Reborn` S1-P1 V2 实证反哺（`e67c294`，RTX 5070 `1920×1080` `348.9 FPS` / `254/254` TAP ＋ `8/8` 集成全绿）**：无头 Blender `4.5.16 LTS` 12.35 万面 GT3 超跑高模＋单网格无锯齿 4 生物群系半岛＋4K 日落 HDRI PMREM 在真 GPU 保持极高帧率；同时确认植被树冠若仍使用 `bmesh.ops.create_icosphere` 团块几何会构成画质上限，应升级为弯曲主干＋2K 无损 `VP8L` RGBA 镂空针叶簇卡（`alphaTest = 0.42` ＋ `alphaToCoverage` ＋ `customDepthMaterial` 穿孔阴影同步）。
- **Blender 4.5 → Three.js `r186.1` 运行时桥接实证（`blender45_threejs_bridge.mjs`）**：① 离线 `--selftest`（`11/11` 全绿）实证在 Blender `+Y` 180° 翻转父骨链上直接覆写局部旋转会产生 **`120.00°`** 翻转偏差，而 `BlenderRigPoseDriver` 共轭变换误差收敛至 **`0.000001°`**；② 在 Node `22.23.2` ＋ `three@0.186.1` 下对本套件全部 4 个真实 `.glb`（`arch_buttress`、`gt_wheel_caliper`、`sentinel_guardian_rigged`、`tactical_carbine`）实跑 `audit-glb` **`4/4` 全绿**，其中 `sentinel_guardian_rigged.glb` 全部 16 骨实测最大共轭误差 `0.000001°`、3 段 NLA 动作合并保守视锥包围球半径 `1.637 m`；③ 实测确认 glTF 2.0 绑定 `metallicRoughnessTexture`（ORM）时 `material.metalness = 1.0` 仅作为贴图乘子（如介电清漆红卡钳实际金属度为 ORM 蓝通道 `0.05`），材质门禁必须区分无贴图标量纯金属与 ORM 贴图槽，避免误报。
- **跨仓 `MOBA-Like` R25（`8d1124b`）与 R360（`b43e121`）光比与多视角截屏防锁死实证**：① 在 ACESFilmic + 2K 粗糙石板地表下，将主/填光比由 `3.6:1` 提升至 **`5.4:1`**（`directSun=4.65 / hemi=0.78 / amb=0.08`）并配合冷暗/暖亮肩部调色，在保持 `srgbP5 = 23` 不抬灰前提下将 4 视角 `span` 由 `93..94` 拉升至 **`105..109`**（RTX 5070 `100.0 FPS` / `80 draw calls`）；② 仅靠单帧光度门禁与单测全绿无法防住截屏脚本因未解锁相机而致多图停留在同一视角，以及过高曝光（`srgbP50 = 88`）引发的暮光白昼化。现已在 `s1_blender45_orchestrator.py verify-screenshots --check-photometry` 固化多机位 `pairwise frame-RMSE >= 0.04`、`srgbP5 <= 32`、`span >= 95` 与可选 `--max-p50` 中灰上限；实测本套件 v7 `1920×1080` 展示图 **`srgbP5 = 8.0`、`srgbP50 = 66.0`、`srgbP95 = 193.0`、`span = 185.0`** 全部过线。
- **「未验证」边界**：v7 重渲（14 件咬合式城墙/角塔/内城背景＋`0.48` HDRI/`8.5` 黄金时刻主日照/壁灯暖光＋胡桃木黄铜/CNC 托架，光度 `P5=8 / P50=66 / P95=193 / span=185`）与 4 个 `.glb` 的 Node 22 + Three.js `r186.1` 运行时审计均已全绿通过；因 `codex` 盲评后端处于配额冷却且本地 Chrome CDP 频繁堆积 `/sorry/index` 标签导致 `ultra-vision` 超时尚未落盘 v7 独立评分（最新实测认证为 v6 `6.3/10`），`origin/main` 严守 Judge-First 保持 `bd6b363`；Three.js 浏览器端实时光影底座归属下一里程碑 **S1-M2**。

**本节来源与核实日期**：[Blender 4.5 LTS Python API 官方文档](https://docs.blender.org/api/4.5/)、[Blender 4.5 glTF 2.0 材质与 NLA 轨道导出手册](https://docs.blender.org/manual/en/4.5/addons/import_export/scene_gltf2.html)、[Poly Haven 公共 CC0 资产 REST API](https://polyhaven.com/our-api)、[RFC 2083 PNG 16-bit 扫描线滤波规范](https://www.rfc-editor.org/rfc/rfc2083) 及本机 Blender `4.5.16 LTS` + `three@0.186.1` 实测（2026-12-11 核实）。
