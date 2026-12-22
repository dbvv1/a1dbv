# 09 Web 渲染方案、单真源解耦与 Art Bible 护栏

> 回答三个核心问题：**① 为什么在 WebGL2 里叠上百处 `onBeforeCompile` 字符串补丁仍锁死在 `6.5–7.8/10`，而 `WebGPURenderer + TSL` 能用 1/10 代码跨代破局？② 怎样用「单真源渲染架构＋废弃即删」终结 40+ 文件三代叠床架屋？③ 怎样用视角匹配的量化 Art Bible 避免“半吊子写实拼盘恐怖谷”？**

## 1. 30 秒结论：网页 3D 卡在 6.5–7.5，根源是补丁代偿、多代叠层与风格拼盘

**桌面浏览器早已不是跑不动高面数的硬件瓶底；让 AI 跑几百轮仍原地踏步，90% 出在三件事：用 WebGL2 字符串补丁硬修 3D 资产硬伤、把三代新旧渲染代码同时留在主干里互相污染、以及把不同尺度的扫描件与程序化方块硬凑成写实拼盘。**

- **高帧率 ≠ 高画质**：第 9 批《雪线回波》在 RTX 5070 上跑出 `5.78M` 三角面与 `100.2 FPS`（[第 9 批负优化复盘](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)），却因 `AgX` 叠高环境底光把暗部 `P5` 抬灰（`18.31 → 49.92`）且低模混排方块，被真人盲评直接判负。
- **WebGL2 字符串补丁的边际陷阱 vs WebGPU+TSL 代差**：本机 `FPS-LIke`（`125` 处 GLSL 补丁）、`MOBA-Like`（`236` 处 GLSL 补丁）、`Star-Rush-Reborn`（`148` 处 GLSL 补丁）在 `WebGLRenderer + EffectComposer` 下反复遭遇 D3D11 FXC `exp()` `>50s` 编译挂死、4 步 POM `33.4ms` 掉帧悬崖与跨 Pass 双倍重绘；而独立对照仓 `aaa-fps-benchmark` 切入 `Three.js r186+ WebGPURenderer + TSL RenderPipeline`，仅用 **`125` 行** `webgpu-pipeline.js`（`0` 处 `onBeforeCompile`）即实现单 Pass 4-MRT（`28 B/sample`）+ `SSGINode` + `BloomNode` + `TRAANode`，在 RTX 5070 稳跑 `100 FPS (p95 10.2ms)` 并拿下场景 Lookdev `8.0/10 PASS`。

## 2. 2026 主流高画质 Web 3D 渲染方案横评与投入产出边界

**新做高画质 Web3D 游戏默认上 `Three.js r186+ WebGPURenderer + TSL`（保留自动 WebGL2 降级）；只有在目标仅为全兼容轻量风格化，或维护既有稳定 WebGL2 线上包时才留在纯 WebGL2。** 切换管线前先锁同机位跑 1–2 镜 A/B 验证（核实截至 2026-12-18）。

| 渲染方案 | 评级 | 关键渲染与画质能力 | 适合的 3D 游戏形态 | 采用条件、投入产出比与硬边界 |
|---|---|---|---|---|
| **Three.js `r186+` `WebGPURenderer` + TSL `RenderPipeline`** | ✅ **默认首选**（桌面高画质） | 单 Pass 原生 4-MRT、节点式 `SSGINode`（屏幕空间漫反射弹光＋接触 AO）、`GTAONode`、`TRAANode`（速度缓冲时域抗锯齿）与选择性 Bloom，自动输出 WGSL 并在旧环境回退 WebGL2（[WebGPURenderer 手册](https://threejs.org/manual/pages/webgpurenderer)、[后处理文档](https://threejs.org/manual/pages/webgpu-postprocessing.html)） | 战术射击、第三人称动作、竞速、高质感俯视竞技等主力 Web3D 游戏 | **本机 `aaa-fps-benchmark` 与第 10 批 RTX 5070 实测 `100 FPS` / 双盲胜出**（见 [§6](#webgpu-vs-webgl2-ab)）；须守住默认 `<=32 B/sample` MRT 预算；注意 `4,000+` 未合批散网格下 CPU 提交开销偏高（必配 `InstancedMesh`/`BatchedMesh`），且 `transmission > 0` 禁与半分辨率平面反射同帧混用 |
| **Babylon.js `9.38.1`（`@babylonjs/core`，9.0 起）** | 🧪 试用 | 8.0 起原生双写 GLSL+WGSL；9.0 **Frame Graph v1.0**、**Clustered Lighting**、**Area Lights**、计算着色器 **Volumetric Lighting**、**Dynamic IBL Shadows** 及内置 Havok 物理与 Inspector（[9.0 官宣](https://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0)） | 需要内置 Havok 物理、多动态光源与在线 Inspector 的中大型 Web 作品 | `IBL Shadows` 体素追踪主要适合静态投射体，高频蒙皮角色实时重体素化开销高（[文档](https://aka.ms/babylon9IBLSDoc)） |
| **PlayCanvas `v2.24.3`（MIT，v2.19+ 起）** | 🧪 试用 | WebGL2 + WebGPU 双后端、WebGPU 基数排序 **3D Gaussian Splatting（3DGS）** 与分段流式 **Streamed SOG** LOD（[PlayCanvas Engine](https://github.com/playcanvas/engine)） | 实景扫描背景＋低模碰撞壳＋前场少数高精度角色/载具的展示型玩法 | 3DGS 背景难做动态破坏与实时昼夜打光；纯本地代码自驱可控度弱于 Three.js |
| **裸 WebGPU + WGSL（无引擎）** | 👀 评估 | 零框架包体，直接用 Compute Shader 驱动百万级实例海藻/粒子与体积散射（如 [Abyssal Garden](https://github.com/Noniv/abyssal-garden) `97 KB`） | **纯程序地貌、流体/水下氛围体验与极简技术原型** | 缺 glTF 蒙皮混合、物理与 UI 生态；**严禁用于多角色持枪或重度交互商业游戏** |
| **WebGL2 定制 MRT 风格化／标定 PBR** | 👀 保底回退／强风格化专用 | 风格化走 MRT + 背景 Kuwahara 笔触 + 选择性描边（如 [Blackout](https://github.com/anstapnever/blackout)）；PBR 走 2K HDRI + 3 级联 CSM + 半分辨率 AO + 校准 `ACESFilmic`（[世界光照与玩法提示](04-client-modules.md#世界光照与玩法提示后处理只改世界不把提示一起压暗)） | 强手绘/水粉风格化作品，或作为 `WebGPURenderer` 不可用时的保底管线 | 缺原生动态 GI 与速度缓冲 TRAA；**严禁靠堆叠 `>12` 处 `onBeforeCompile` 字符串替换硬冲写实 3A**（实证边际收益归零且极易引爆编译与状态污染） |

> 注：**严禁把资产粗糙或玩法单薄归咎于 Web 引擎**。实战验证阶段坚持锁死 `Three.js r186+ WebGPURenderer + TSL` 享受 10x 热更与自动试玩闭环，同时所有资产（`glTF 2.0`、`2K` PBR、`TEXCOORD_1` `UV2` Lightmap GI、标准骨骼 `NLA`）保持 100% 引擎无关工业标准——今天在浏览器跑出 3A 光影质感，未来面向主机/Steam 大体量原生发行时可零重做无损迁入 Unity 6 / Godot 4 / UE 5.8（见 [01 §3.1](01-engine-integration.md#engine-roi-matrix-2026)）。
>
> **2026-12-19 离线贴图根修与双防线实证（R1008–R1015）**：① 针对 Poly Haven JPEG 贴图在 `0` 黑边与有效岩岛间存在 `[3..8/255]` DCT 振铃晕的陷阱，离线修复器 [`uv_gutter_margin_dilator.py`](assets/tools/uv_gutter_margin_dilator.py)（`--selftest 6/6 PASS`）采用默认 `--threshold 12` 8 邻域迭代扩边（实测 R1012 全量 `8/8` 岩石 GLB `gutter 0.218/0.333 → 0.0, 23/23 0 err/0 warn`），并内置 `skip_shared_glass=True` 护栏跳过含玻璃/透射/`BLEND` 的共享 ARM 贴图；② 审计门禁 [`art_bible_pbr_consistency_gate.py`](assets/tools/art_bible_pbr_consistency_gate.py)（`--selftest 17/17 PASS`）除共享玻璃识别与 `missing_external_uri` 硬校验外，**R1019 应 `FPS-LIke` R955 回传补齐 `_resolve_texture_source_index()` 的 `EXT_texture_webp.source` 回退解析**，避免纯 `EXT_texture_webp` 内嵌 GLB 在 `--sample-textures` 时被静默跳过；③ **本机 WebGPU 静态阴影优化与零历史盲评实证（R1012/R1014/R1015）**：`webgpu_tsl_baked_gi_water_benchmark.mjs` 关闭静态 `shadowMap.autoUpdate` 并于 R1014 修复 `applyCamera` 切换机位时重置 `frameTimes`/`lastT` 后，**R1015** RTX 5070 `1080p` 复测：`cam0 83.3 FPS (p95=20.1ms)`、`cam1 98.9 FPS (p95=10.1ms)`、`cam2 90.0 FPS (p95=20.1ms)`、**`noGI 97.8 FPS (p95 19.9→10.2ms)`**（`23 DC / 52.37M tris`；`20.1ms` 属 ~100Hz 交换链双帧量化），**R1015 零历史 `ultra-vision`（`25.29s`）判 `6.4/10 FAIL`（较 `r993` `6.1/10` 净升 `+0.3`）**，明确确认岩石 UV 接缝干净无黑边晕（实证扩边有效），剩余 5 项硬伤为：蘑菇状低密桥墩帽、缺湿石水线与破碎岸沫、树冠稀疏卡片感、左下角乳白薄雾片、桥面/拱底粗灰缝与轻度 UV 拉伸；**R1016** 定位 `buildMasonryMaterial()` 注释声称 Power-4 Triplanar 实则直采 `uv(0)` 且桥面/墙体灰缝双重压黑，遂补真 3 轴纹理级 Power-4 Triplanar 采样、柔化 `jointMask`（`0.08..0.34`, 混合底 `0.72`）、强化湿石毛细水线带（`0.30..0.72`, `wetStoneDark * 0.90`）并升级水面双频流向岸沫 `shoreLace`（`0.02..0.28m`）；RTX 5070 实测 `cam0 81.0 / cam1 97.8 / cam2 95.7 FPS (p95=10.3ms) / noGI 92.9 FPS`（`23 DC / 0 err`），像素差分 vs `r1012` `arch_closeup meanAbsDiff=8.936`（`isometric=4.007`，`--selftest 8/8 PASS`），待 `ultra-vision` 恢复复评（本轮 MCP `DEADLINE_EXCEEDED`；**R1020 源码核实 & R1022 已落源码修复**两处几何硬伤真源：`blender45_p0_environment_gi_benchmark.py` `add_sculpted_cutwater_cap` 已由 `12` 段锥形拱穹帽改为两阶倒角八边形尖艏砌石帽（`_add_cutwater_tier`，平顶滴水檐），`build_lush_tree_prefab` 由 `leaf_stride=12/11`（`leaf_scale=1.92/1.86`）提密至 `leaf_stride=6`（`leaf_scale=1.38/1.34`），`--selftest 10/10 PASS`（待重烘与 `ultra-vision` 复评））；④ **他仓实测**：`FPS-LIke` R951 清零 `courtyard_wall_relief_b.glb` `12.0%` 黑边，R953 复测 R1010 门禁达 `30/30` 活跃 GLB `0 err / 0 warn` 并补解析 `.glb` JSON chunk `images[].uri`（恢复 `m4a1.glb` 外链贴图），**R954** 实测 **PSNR+体积双门禁 WebP 转码**（`PIL method=6`，烘焙 GI/AO/Wear PNG `>=44–45 dB`、法线 `>=39 dB`、漫反射/粗糙度 `>=37.5 dB` 且严格小于原体积）：`34/37` 转成功（`minPsnr=38.11 dB`）+ 归档 2 闲置 PNG 使 `101.14→47.35 MB (-53.19%)`、`web-dist 185.38→131.59 MB (-29.0%)`，**高频法线贴图（`rustic_stone_wall_02`/`rock_wall_04`/`burlap_weave`）在无损 WebP 下体积反超 JPG 必须保留原 JPG**，RTX 5070 `19/19 PASS`（`55.8 FPS, p50=16.7ms, p95=16.8ms`），**R955** 进一步对 30 份活跃 Binary GLB 在不动 Draco/骨骼/动画/UV 字节前提下做内嵌贴图 **PSNR+体积双门禁 `EXT_texture_webp` 重组**（normal q=92 `>=39dB` / mr_ao q=92 `>=40dB` / color q=88 `>=37.5dB`，缩减 `>=5%`）：`19/30 GLB` 更新、`64` 张转 WebP/`22` 张保留原格式（`minPsnr=38.80 dB`），**GLB 总重 `47.01→26.58 MB (-43.46%)`、`web-dist 131.59→111.15 MB (-20.44 MB)`**，RTX 5070 `@gpu 19/19 PASS`（`57.6 FPS, p95=16.8ms, maxMs 149.9→99.9ms`）；`MOBA-Like` R979 抬升 `terrain_ao_2k.png` 黑洞并补烘真 Z-Height `ORM.b`（OPTIX `11.58s`），R980 28-iter 扩边清零 `rock_moss_set_02.glb` 并暴露 `bakedArenaSkipProps` 遗留 `'grass_medium_01'` 致 4 轮草地静默回落（`2.31M→4.06M tris`），R981 重建飞扶壁哥特塔与破碎路缘（PBR `3/3 PASS`, `76.9 FPS / p95=19.8ms / 4.04M tris`），`ultra-vision`（`19.4s/23.2s`）均报 `5.8/10 FAIL`，锁定 **4m 重复 Voronoi 石板纹理 + 平薄叠加态刀光** 为结构天花板；**R982** 在 Blender 4.5 OPTIX 以 **6.0m 周期交错破损哥特方石板**（6 排运行砌筑+38% 斜裂子板+倒角/微拱+6 色砂岩/青石/苔藓调色+真 Cycles AO/Z-Height `2K ORM`, `6.93s`）替换 Voronoi 石板，配 6m 对齐 6 步真高度 POM、抬升路缘 `0.30–0.42m`（24 段非对称布置）并将 `impact.ts` 平面 `RingGeometry` 刀光升级为 **3D 拱脊弧面（`+0.24m` 厚度）+ 4×4 卷曲烟尘 Flipbook + 命中动态地面 `PointLight` 闪光**，RTX 5070 5v5 实测 **`92.6 FPS (+15.7) / med=10.8ms / p95=17.8ms / max=23.0ms / 0 spikes>50ms / 215 DC / 4.08M tris / 0 err`**，像素差分 vs R981 `meanAbsDiff=21.41/27.13`，`r982-blind-eval.json` 随后恢复判 **`5.8/10 FAIL`**；**R983** 进一步定位并根修三处俯视渲染陷阱：① **POM 法线方位角解耦**（切回巷道对齐 POM 后 `nCobRaw.xy` 残留 `17°` 旋转 `0.956/0.292`，去旋并激活真实凹陷 `gArenaPuddleMask` `roughness=0.14`/展平水洼法线）；② **45° 俯视水面 `skyElev` 天顶饱和**（`clamp(reflDir.y * 1.85, 0, 1)` 全河饱和 `1.0` 涂成平板蓝条，改为加深 Beer-Lambert 吸收 `vec3(2.95,1.45,0.90)` + 扩宽岸冠反射 `bankReflMask` + 波纹扰动落日天空碎裂反射 + R1016 式破碎 `shoreLace<=0.56`）；③ **独立路缘悬浮感**（将 `0.30–0.42m` 独立块下沉 `-0.12..-0.18m` 搭接并加宽泥土/AO 护肩裙边 `0.48` + 朝上混合 SSS 树叶法线）；RTX 5070 5v5 实测 **`86.2 FPS / p95=19.0ms / 0 spikes / 0 err / 5/5 PASS`**，像素差分 vs R982 `meanAbsDiff=27.595/29.340`（`79.7%/82.5% px>8`）；补评 `r983-blind-eval.json` 暴露 `5.8→5.4/10` 回退根因：**`impact.ts` `340.0` 动态点光 + `1.95/1.55` 刀光烟尘击穿 `1.18` `UnrealBloom` 阈值导致白金过曝糊团，且双 `smoothstep` 相乘将 `shoreLace` 压至 `~0.04` 隐形**。**R984** 完成三项根修：① 压回 `impactLight 340→85`、烟尘 `<=0.96` 亚泛光、刀光主体 `0.94` 仅外刃 `1.32` 轻泛光；② 水体去掉双 `smoothstep` 叠乘改单阈值破碎 `shoreLace(0.28..0.72)` + 放宽浅水 Beer-Lambert(`1.65/0.72/0.42`) 与湿岸带(`uWaterY+2.55`)，使河道水深与岸线从 blocker 转入 `Strengths`；③ 2 阶非周期 fBm 双尺度石板混合 + 2.4m 连续嵌地路缘；RTX 5070 5v5 **`81.3 FPS / med=12.3ms / p95=22.7ms / 212 DC / 0 err / 5/5 PASS`**，零历史 `ultra-vision`（`19.5s`）判 **`6.4/10 FAIL`**（较 R983 `+1.0`，打破连续 5 轮 `5.8` 平台 `+0.6`）。

## 3. 拆解“Fable 5.2 类网页 3D 作品质感好”的四条真实机制与天花板

社区基于 `Claude Fable 5.2` 的高口碑网页 3D 作品（参考 [awesome-fable-5.2](https://github.com/fengyiqicoder/awesome-fable-5.2) 与 [03 节公开源码参照](03-generative-ai-in-games.md)），视觉出彩**不是单凭纯代码就自动做出 3A 写实人物**，而是沿四条结构路径分流：

1. **路线 A：概念图 ＋ Tripo 3D ＋ Three.js 多轮精修（带人物的头部作品真实做法）**：例如 *What the Water Keeps*（[TheNewStack 拆解](https://thenewstack.io/claude-fable-game-demos)）由作者用 Tripo 生成 3D 模型、Suno 配乐，再用 Three.js 自定义水面/灯笼光影组合；*Gilt & Gutter* 同样用 Tripo 出角色再绑定动画；国人长篇演示《雾锁山门 / Mist-Locked Mountain Gate》则是即梦出概念图＋Tripo 3D 模型＋Fable 多轮精修（并非纯手搓写实角色）。
2. **路线 B：放弃硬拼写实 PBR，用定制多通道（MRT）Shader 统一强艺术风格**：如 [Blackout](https://github.com/anstapnever/blackout) 用 Three.js r170 WebGL2 跑 6 步 MRT 链（硬边阴影 → Color/Depth/ObjectID/MaterialID/Normal → **仅背景施加 Kuwahara 水粉笔触** → 选择性描边 → 夜景胶片调色），并配合 `three-mesh-bvh` 穿模检测（`qa.mjs`）、`smooth.mjs` 与 `pops.mjs` 自动排障；同类还有世界空间笔触渲染的 *Oil Paint* 与全着色器彩铅 RPG *Brushwild*。
3. **路线 C：靠强氛围题材避开写实人形短板，配裸 WebGPU 或自写 WebGL2**：*Saltline*（[HuggingFace 拆解](https://huggingface.co/blog/aiddroid/how-saltline-ai-game-was-built-with-claude-fable)，约 `8 h / $550`）全靠雨夜集装箱港＋湿路高光粗糙度 Shader 出质感，刻意使用纯第一人称且敌人全为无人机与机器狗，规避了第三人称写实人体；[Abyssal Garden](https://github.com/Noniv/abyssal-garden)（`97 KB` 裸 WebGPU + WGSL）专注水下体积散射与两百万海藻实例化，且在 `prompt.txt` 强制规定**上下文隔离视觉 Critic（新子代理只看 6 张 1440p 固定机位图＋飞越录像、严禁看代码，按 Major/Medium/Minor 打回清零）**。
4. **硬边界反例**：用同样“裸 WebGPU ＋ 6 机位隔离 Critic”去纯代码造大众熟知的真实车辆（[Reddit 实录](https://reddit.com/r/ClaudeAI/s/fHqt8s59wU)），跑满 `7 小时 12 分钟`、8 轮、`~$348`，第 8 轮仍剩 **4 项 Major 形体缺陷**。说明写实人/枪/车近景无法绕开现代 3D 资产供给（见第 10 批实验 B 实证）。

<a id="single-truth-render-architecture"></a>
## 4. 架构原则：资产解耦、单真源渲染与量化 Art Bible 护栏

**先把离线资产生产与运行时渲染彻底切开，再在运行时强制执行「单真源渲染架构＋废弃即删（Deprecate-on-Replace）」。**

```mermaid
flowchart LR
  A["1. 离线资产与 Art Bible 锚定<br/>概念图锁色板/粗糙度区间<br/>CC0 扫描减面 / 商用生成3D / Blender 4.5 烘焙<br/>game_b_glb_preflight.mjs 离线门禁"] --> B["2. 引擎无关交付合同<br/>glTF 2.0 GLB (米制 Y-up)<br/>EXT_meshopt_compression + 量化<br/>KTX2 (ETC1S sRGB / UASTC Linear)"]
  B --> C["3. 单真源渲染底座 (禁止多代共存)<br/>sim/ 只读快照 → 单一 render/ 管线<br/>(<=15 模块, 0 遗留 look 开关)<br/>game_repo_anti_involution_audit.py 门禁"]
  C --> D["4. 四层动态验收闭环<br/>有符号 3C 探针 → 最重交火 P95 →<br/>锁同机位双序盲评 → 2轮停滞即升维"]
```

### 4.1 单真源渲染架构与「废弃即删」五步解耦手术（终结三代叠床架屋）

为什么 AI 长程维护的 Web3D 仓库明明知道应该“废弃即删”，却依然越堆越厚、改一处坏三处？本仓静态依赖图审计工具 [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) 对四座本地仓库的实测，揪出了让旧渲染代码“删不掉”的**三类结构性依赖死锁**：

- **死锁一：几何/地形纯函数混入初代材质模块（`CROSS_GEN_DOMAIN_COUPLING`）**——`MOBA-Like`（全仓 `59` 个渲染文件 `16,621` 行、`217` 处 GLSL 补丁）在入口 `entry-lighting.ts` 默认同时注入 `materials=quiet-family-v1`、`scene=forest-lane-v1` 与 `look=clarity-v2`，且 `terrain-composition.ts`、`canyon-profile.ts`、`forest.ts`、`ground-surfaces.ts` 等 **`11` 处现役模块直接从初代材质文件 `quiet-family.ts` 导入 `groundHeightAt`、`roadDistance`、`ROAD_SURFACE_Y`、`walkableRamp` 等纯空间几何函数**。一旦尝试删掉初代材质，二代/三代地形高度与碰撞立刻断链，迫使后续轮次用 `prevCompile = mat.onBeforeCompile` 链式包裹钩子（全仓达 **`18` 处链式钩子嵌套**）。
- **死锁二：入口路由静默遮蔽留下僵尸候选树（`UNREACHABLE_RUNTIME_DEBT`）**——`FPS-LIke`（`57` 个渲染文件 `18,070` 行、`110` 处 GLSL 补丁，其中 `candidate-b-courtyard.ts` 单文件浓缩 `76` 处补丁）在 `default-route.ts` 中已将 `?gameplay=movement-v2` 重定向至 `offline-training-v1`，导致 `boot.ts` 分支下的整棵 `src/candidates/movement-v2/`（**`41` 个路由遮蔽文件**，连同其余孤立模块共 **`48` 个不可达运行时文件、`2,789` 行死代码**）在正式入口永远不会执行，却仍留在 `src/` 内消耗检索上下文与类型编译预算。
- **死锁三：自动化测试锁死淘汰代号而非行为契约（`testLockedLegacyCount`）**——`FPS-LIke` 与 `MOBA-Like` 各有数十处测试/采集直接 `import` 旧模块或锁死 `quiet-five-v1` 等一代标识，导致 Agent 一删旧层就触发 `npm test` 红灯而退缩。
- **死锁四：顶层 `new URL(..., import.meta.url)` 双代静态打包膨胀（`STATIC_BUNDLER_ASSET_BLOAT`）**——即使运行时默认分支已切向 `public/` 下的新版烘焙资产（如 `/cc0-benchmarks/champions-baked/*.glb`），只要现役模块顶部仍保留旧代回退表（如 `MOBA-Like` 的 `aaa-structures.ts`、`aaa-champions.ts`、`aaa-minions.ts` 同时静态声明 `runtime/{structures,champions,minions}/*.glb`），Vite/Rollup 就会无条件把**`40` 件已淘汰旧资产（实测达 `37.94 MiB`，占全仓静态 URL 资产 `74.21 MiB` 的一半以上）**硬拷贝进 `web-dist/assets/`。
- **叠加反例与新型 3DGS 背景参考**：`Star-Rush-Reborn` 四代海岸层层包裹（`9,332` 行，`148` 处补丁）；反观对照仓 `aaa-fps-benchmark` 用 `125` 行 `WebGPURenderer + TSL` 单真源管线做到 **`0` 处 `onBeforeCompile`、`0` 条跨代耦合、`0` 字节废弃静态打包**（审计 `ok=true`）。对于不想承受 `67M` 三角面高模树林压力的静态实景/奇幻大背景，也可在 Three.js 管线内评估 MIT 许可的 [`sparkjsdev/spark`](https://github.com/sparkjsdev/spark)（`@sparkjsdev/spark@2.2.0`，Rust/WASM 3D Gaussian Splatting，支持 `.SPZ`/`.SOG` 与网格深度融合）配合低模碰撞壳。

**执行「单真源＋废弃即删」的五步解耦手术（含每步验证入口与回滚条件）**：
1. **第一步（抽纯几何 → 零耦合验证）**：按 `game_repo_anti_involution_audit.py --repo <dir>` 输出的 `deprecatePlan.step1_extractSharedDomainSymbols`，将高度场、路宽、碰撞边界等纯数学函数抽入零材质依赖的 `sim/terrain-math.ts`；**验证**：`crossGenCouplingEdges` 下降且固定种子模拟哈希 `0` 漂移；**回滚**：任一物理/高度回归不一致即撤回该符号搬移。
2. **第二步（迁测试锁 → 行为契约验证）**：将锁定 `?materials=quiet-*` 或旧候选路径的测试改为断言**默认可玩入口的行为与光度不变量**（帧率 `p95 <= 16.7ms`、零报错、角色接地、明度差 `>= 22%`）；**验证**：`testLockedLegacyCount == 0` 且默认入口冒烟全绿；**回滚**：若新测试漏检真实渲染崩溃则补回行为断言后再删旧锁。
3. **第三步（整棵物理删除＋Git 管 A/B）**：直接物理删除 `step3_pruneUnreachableOrShadowedFiles` 列出的全部不可达/路由遮蔽候选树（如 `FPS-LIke` 一次删净 `55` 个僵尸文件）；前后画质对比统一用 Git Worktree 配合 [`game_b_ab_cli.mjs`](assets/tools/game_b_ab_cli.mjs) 双目录采集；**验证**：`unreachableRuntimeFiles == 0` 且 `npm run build` 零断链；**回滚**：严禁在主干留 `?look=` 平行分支，仅在构建失败时回退单个误删活跃入口。
4. **第四步（清零双代 `new URL` 静态打包死重）**：按 `step5_pruneStaticBundlerDeadAssets` 移除模块顶部指向淘汰代资产的 `new URL('...', import.meta.url)` 静态绑定（如 `MOBA-Like` R860 一次剥离 `40` 件 `37.94 MiB` 废弃 GLB）；**验证**：`supersededAssetCount == 0` 且生产包加载 `0` 404；**回滚**：缺资产 404 时修 `public/` 现役清单路径，绝不恢复双代并存导入。
5. **第五步（守死单真源规模与离线资产门禁）**：运行时 `render/` 文件数 `<= 24`、单文件 `<= 1,500` 行、`render / sim <= 8.0x`、全仓 GLSL 字符串补丁 `<= 12` 处（`0` 链式包裹）；网格与贴图入库前必过 `game_b_glb_preflight.mjs` 与 `inspect-glb-uv2 --max-multipass-verts 45000`；**验证**：`audit.py` 返回 `ok=true`；**回滚**：单轮改动若令最重交火 `p95 > 16.7ms` 或零宽容盲评倒退 `>= 0.3` 分，立即整批回退重做离线资产。

### 4.2 视角尺度校准与风格化 Art Bible 量化护栏（破除半吊子写实恐怖谷）

单人或小团队借助 AI 做 3D 游戏，**最大的审美陷阱是“无差别追求照片级写实 3A”，最后拼出「写实砖墙＋未减面扫描树＋硬块塑料车＋蓝漆平水＋高饱和染色人」的恐怖谷拼盘**。必须在立项和每次换视角时锁死以下四条量化护栏（均经三仓 `ultra-vision` 零历史盲评正反双向实证）：

| 护栏维度 | 实证踩坑反例（本机三仓一手教训） | 强制量化标准与已验证破局做法 |
|---|---|---|
| **1. 相机距离决定阴影/AO/接地影盘尺度** | `MOBA-Like` R846/R852 套 1P 近景 `CSM maxFar=48`/`GTAO 0.28` 锁死 `6.8`；R855 在 `28m` 俯视将脚底影盘缩至 `0.54×` 指望 `2048px` CSM 接管，致英雄浮空暴跌 `-1.0`（`7.4 → 6.4`） | **1P 近景（`1–18m`）**：`CSM maxFar 55..85m`、`GTAO radius 0.22..0.35m`；**俯视 MOBA/RTS（`24–38m`）**：`CSM maxFar 66..80m`、**`GTAO radius 0.75..0.95m`**，不透明接地道具保持 `skipWorldAo=false`，且英雄必留 `>=1.0×` 沿日照拉伸的贴地接触影盘 |
| **2. 明度金字塔、单图集倒角纹素对齐与零自发光金属** | `MOBA-Like` R855 白金甲过曝、`FPS-LIke` R817 4 步 POM 掉帧至 `33.3ms`、R820 隅石 `1.45×` UV 与墙砖尺度割裂＋黄铜弹壳 `emissive=0.38` 糊成黄斑、R821 4 材质路障 `+20 DC` 掉帧 | **角色受光面与地面明度差 `>= 22%`**；金属件严禁靠 `emissive > 0.06` 假提亮（回 Blender 烘暗锻钢 `r=0.42` / 黄铜 `metalness=0.94` 吃 HDRI 反射）；三维倒角隅石按正交切线投影与邻墙对齐纹素密度（`0.85×`），多部件小道具合并单张 ORM 图集控在 `1–2 DC` |
| **3. 视距匹配造型剪影、挖空 AoE 与告别点阵粒子/示意图 UI** | `MOBA-Like` R848–R851 细瘦英雄调 `Fresnel` 停滞；R854 实心高锥挡人（`-0.6`）；R856–R857 `32px` `PointsMaterial` 点阵遮挡近战剪影且 `244×92` `ctx.arc` 小地图锁死玩具感 | `>20m` 俯视英雄离线拓宽肩甲/武器 `1.25×–1.40×` 并烘顶光渐变；AoE 走**挖空中心符文贴花（`centerCut`）**，近战受击改用**Alpha 混合定向斩击弧光**（禁 `PointsMaterial` 点阵），烟雾粒子必加软深度衰减防切穿护栏/车盖，小地图换离线预绘正交地形底图 |
| **4. 叶卡树连通岛抽稀（禁直接 Collapse）与水体反射** | `Star-Rush-Reborn` 直装 `351k` 面扫描树炸面降档（`3.8`），直接跑 `DECIMATE(COLLAPSE)` 塌成枯枝（`7.1`）；`MOBA-Like` `Water.js` 剔光岸景只映过曝天空 | **扫描叶卡树严禁跑 `DECIMATE(COLLAPSE)`**：在 Blender `bmesh` 拆连通叶岛抽稀 `1/3–1/4` 并绕质心放大 `2.1×–2.2×`（R818 减面 `3.5×` 保冠锁 `60 FPS` 破 `7.6`）；水体反射用 `240-tri` 1-DC 低模岸崖剪影代理＋3D 沉底河床 Beer-Lambert 吸收（`composerMs` 降 `51%`） |
| **5. 合法 PBR 反照率/粗糙度区间锁与零灰盒原语戒律** | `MOBA-Like` R868 在 2K 塔下塞无贴图 8 边 `CylinderGeometry` 灰盒底座立扣 `-0.9` 分（`5.3 vs 6.2`）；R869b 画 `foamMask=0.38` 死白岸沫倒退 `-0.6`；战术头盔 `roughness=0.18` 泛湿塑料光 | **严禁任何无 PBR 贴图的 `Box/Cylinder/ConeGeometry` 灰盒进入正式画面**；非金属 BaseColor 锁死 sRGB `[34, 216]`、战术织物/石材 `roughness ∈ [0.45, 0.92]`（跨度 `>= 0.35`，禁 `<0.35` 湿塑料）、暗黑剪影 `srgbP5 <= 32` 且动态跨度 `P95 - P5 >= 95`（由 `s1_blender45_orchestrator.py verify-screenshots --check-photometry` 与 `game_b_glb_preflight.mjs` 自动拦截） |
| **6. 离线非平铺世界宏图 vs 片元双采样/小周期平铺** | `MOBA-Like` R953 将真 CC0 `rustic_stone_wall_02` 烘为 `3.4m` 平铺主车道仍触发 `3.8/10 antiToyVeto`；`FPS-LIke` R927 在全屏地板片元叠第 2 次旋转 `map` 采样致 `p95 16.8→33.3ms` 与重影，抬 `bootAo` 至 `y=0.012` 露悬空缝，降 puddle 阈值致眩光 | **反平铺一律离线完成**：大场景主地面走世界空间域扭曲 `4K` 非平铺 CC0 宏图（`MOBA-Like` R953b 获 `5.1/10` 零平铺否决；不增采样槽复用 `uRockNormal` 双尺度 `0.58/1.18/m` 补砂砾浮雕，防微法线压至 `0.12` 退化糊米色板），近景地板走 Blender `2K` OPTIX 纯间接 `UV2` GI+独立 AO（`FPS-LIke` R928 `19/19` 全绿 `58.8 FPS / p95=16.8ms`），`bootAo` 贴地 `y=0.003..0.004` |
| **7. 扫描石塔禁套无贴图环盖、远景 LOD1 预算与 VFX 下限** | `MOBA-Like` R953b 石塔套纯色金属环盖被判拼装、VFX hit-ring 压至 `0.09` 显稀薄；`FPS-LIke` R929 在 `13` 处全模 `fort*` 上再增 `3` 处（即便零阴影/零反射）仍令 `p95 16.8→33.3ms`（`17/19`） | 塔体全石雕一体化+饱和晶核；远景 `fort*` 扩量走离线减面 LOD1（禁堆全模），主光阴影锥收紧提纹素（R929 `+26%`, `58.5 FPS`）；VFX 禁洗白并保留焦痕(`1.52×`)+`48`火花+`0.58`环；树冠开 `castShadow=true` |

<a id="threejs-silent-runtime-traps"></a>
### 4.3 Three.js `r186+` 三十大静默运行时、双代同屏与 WebGPU/物理光度/离线骨骼陷阱（`game_repo_anti_involution_audit.py` v15 自动门禁）

WebGL2 字符串补丁、早期 WebGPU/TSL 迁移与无头 Blender 离线烘焙之所以容易陷入长程空转，是因为 **Three.js `r186+`、ANGLE D3D11、WGSL 与 Blender 4.5 骨骼烘焙链路存在三十类静默失效、双代同屏污染、HDR Bloom 过曝、超单位反照率能量违例、无纹理 `bmesh` 蒙皮挂件或湿介电漏抬镜面强度陷阱**。升级后的 [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) **v15**（双态 `--selftest` `56/56 PASS`，保行号剥离多行 JSDoc 注释，新增无纹理纯色 `bmesh` 骨骼挂件、压低干石 `specularIntensity` 后潮湿带漏抬 `specularIntensityNode` 及英雄躯干高度 `>=45cd` AoE 点光阵营染色三大实战门禁）已内置 `THREEJS_SILENT_RUNTIME_TRAPS` 全量静态门禁：

1. **陷阱一：替换不存在的 `#include <chunk>` 静默零匹配（`deadShaderIncludeHooks`）**——`three@0.186` 的 `ShaderLib.physical` 并无 `#include <clearcoat_roughness_fragment>`（清漆粗糙度在 `#include <lights_physical_fragment>` 内初始化为 `material.clearcoatRoughness`），且未扰动几何法线名为 `nonPerturbedNormal` 而非 `geometryNormal`。写错 chunk 名的 `.replace(...)` 不抛任何异常，Agent 会对着死代码空转十余轮（`Star-Rush-Reborn` R804 实证修复后车体闪点立降 `56%`）。
2. **陷阱二：仅改 Uniform 却把实例标签拼进 `customProgramCacheKey` 引爆重复编译（`redundantCacheKeyParams`）**——`MOBA-Like` R838 与 `FPS-LIke` R799 曾因把颜色/阵营拼进缓存键编译出 `16–33` 份重复 `SkinnedMesh` 程序（修复后帧率立涨 `+56.6%`）；`MOBA-Like` R859 进一步按本仓审计清理 `5` 处冗余后缀省去 `14` 份重复程序。**铁律：凡已走 Uniform 的参数，缓存键必须用静态常量字符串。**
3. **陷阱三：WebGL2 多 Pass 或 WebGPU `RenderPipeline` 漏锁 `renderer.info.autoReset=false` 致统计失真（`multiPassInfoAutoResetMissing`）**——在 WebGL2 中 `GTAOPass`/`Water`/`Reflector` 会清空 `info.render` 计数；而在 **`WebGPURenderer + RenderPipeline`（`SSGINode + BloomNode + TRAANode`）** 中若不显式设 `renderer.info.autoReset = false` 并每帧 `renderer.info.reset()`，`renderer.info.render.calls` 会跨帧无限累加（`web-baked-gi-arena` 实测第 39→547 帧虚报 `731 → 9,875` DC！）。
4. **陷阱四：`@types/three` 下划线漂移、`Material.clone()` 钩子擦除与 CSM/太阳反向（`gtaoSubclassMissingUnderscore`）**——`three@0.186` 运行时调 `GTAOPass._overrideVisibility()` 而非声明文件的 `overrideVisibility()`；`Material.clone()` 会清空 `onBeforeCompile`/`customProgramCacheKey`；且 Three.js `CSM` 的 `lightDirection` 为光线向下行进向量，而 `Water.js` `sunDirection` 为指向太阳向上向量。
5. **陷阱五：GLSL（含 `.72`/`1.` 简写小数）与 TSL/WGSL `smoothstep(float(high), float(low), x)` 反向参数双双属未定义行为（`reverseGlslSmoothsteps`）**——不仅 GLSL ES 3.00 §8.3 规定 `edge0 >= edge1` 属未定义行为（在 ANGLE D3D11 恒返 `0`；`FPS-LIke` R854 修净 `ballistics.ts:1886`，**`MOBA-Like` R890 修净 `baked-arena.ts:542` 并在 R904 清零 `effects.ts:579,1130` 两处 `.72→.16`/`1.→.36` 简写反向 `smoothstep` 归零**），**W3C WGSL §16.7.68 同样规定 `smoothstep(low, high, x)` 在 `low >= high` 时结果未定义**（v13 升级 TSL `float()` 解析后新抓出 `aaa-fps-benchmark` `track-a-depot.js:83,327` 与 `track-c-pure-ai.js:351` 共 `6` 处，加 `Star-Rush-Reborn` `render-three-island.js:831` `2` 处待修复）。**铁律：GLSL 与 TSL 反向平滑过渡一律写为 `1.0 - smoothstep(low, high, x)` / `float(1.0).sub(smoothstep(float(low), float(high), x))`。**
6. **陷阱六：`#include <roughnessmap_fragment>` 内读取未声明 `metalnessFactor` 崩溃，以及 TSL 链式 `a.mix(b, t)` 参数倒置（`roughnessMapReadsMetalnessFactor`）**——`ShaderLib.physical` 中 `<roughnessmap_fragment>` 位于 `<metalnessmap_fragment>` 之前，`metalnessFactor` 尚未声明；同时 `three@0.186` `MathNode.js` 将链式方法定义为 `a.mix(b, t) => mix(b, t, a)`（把接收者 `a` 当权重致 `uFrame=0` 输出 `[0,0,0]` 全黑）。**铁律：联合粗糙/金属钳制放 `<metalnessmap_fragment>` 之后；TSL 插值一律用函数式 `mix(a, b, t)`。**
7. **陷阱七：WebGPU TSL 单材质采样超 `14` 张用户贴图撞破通用 `16` 槽上限（`webgpuStageTextureOverflows`）**——WebGPU 规范通用基线 `maxSampledTexturesPerShaderStage = 16`，而受光 `MeshStandardNodeMaterial` 内部已为 `PMREM` 环境反射与 `DirectionalLight` 阴影预留 `2+` 个采样槽；若四层地形同时绑 `4×(Albedo+Normal+Roughness) + Splat + Height + Lightmap + AO = 16` 张用户贴图，总采样数达 `18 > 16` 会直接导致管线创建崩溃。**铁律：从反照率亮度代数派生微粗糙度（省去 4 张粗糙度图），将单材质用户贴图严控在 `<= 14` 张（实测 `11` 张稳跑 `100 FPS`）。**
8. **陷阱八：离线 Cycles 烘焙用 `ParapetOcc` 穿模假矩形盒烧黑路缘、多材质 `.clear()` 冲毁材质槽，或透明水面进 `SSGI`/画死白岸沫（`bakeProxyOccluderScripts` + 水面分层）**——`MOBA-Like` R865–R867 曾因 `ParapetOcc` 假方盒烧黑路缘跌至 `5.2`（**R868 按本仓 v6 审计清零假遮挡盒 `1→0`、改导真实哥特桥栏/塔 `.glb` 断微法线纯间接烘焙后立涨 `+1.0` 至 `6.2`，R869 换雕刻 2K PBR 塔座升至 `6.4 @ 105.3 FPS`**）；同时沙盒实测对 `depthWrite=false` 透明河水跑 `SSGINode` 会印出水下河床三角块，而收紧高不透明白沫（`MOBA-Like` `r869b`）会画出假白边倒退 `-0.6`。**铁律：离线烘焙必导真实 `.glb`（严禁假遮挡盒与 `o.data.materials.clear()`），透明水体必排除出 `SSGI` 并保持浅水柔和羽化与湿岸压暗。**
9. **陷阱九：Beer-Lambert 折射水体 `mix()` 二次消光、线性阈值过曝、水岸噪波白点与湿岩 `clearcoat` 锡纸高光（`doubleBeerLambertExtinction`）**——`MOBA-Like` R882 前把水体吸收写为 `mix(deepAbyss, underwaterBed * beerTrans, beerTrans.g)` 致透射率被平方变暗青漆；**R883 改为单次消光 `underwaterBed * beerTrans + deepAbyss * (1.0 - beerTrans)` 后河水直晋 `Strengths`（`100 FPS / p95 14.8 ms`）**。同理：① 已设 `SRGBColorSpace` 的贴图在 TSL/GLSL 内采样为线性值（本仓 R918 Pass 16→18 将炭床裂隙切至线性 `smoothstep(0.038, 0.138)` 彻底根治 sRGB `0.62` 烧出的白圆饼，并证伪水岸 `vec3(0.52)` `meniscusRim` 噪波白边——其在低机位画出虚线白点致 Pass 17 卡 `6.8`，移除改用纯暗色光学弯月面 `contactMeniscus` 后 Pass 18 跃升至 **`7.2/10`** 且水体零贴纸白沫晋级 `Strengths`）；② 干石材在 `28 m` 斜向夕阳下须用 `MeshPhysicalMaterial(specularIntensity=0.14..0.24)` 消除默认 `F0=0.04` 蜡光（`MOBA-Like` R885–R888 已在 `107.5–112.4 FPS` 实证），**且减面岸岩毛细湿带严禁挂 `clearcoatNode` 或设 `roughness < 0.22`（本仓 Pass 19 `clearcoat=0.68, rough=0.13` 触发低模棱线锡纸白斑倒退 `7.2 → 6.6` 已回滚；湿石应保持 `roughness = 0.23..0.28` 配深暗反照率与灰缝噪声苔藓，禁涂均匀绿腰带）**。
10. **陷阱十：`SpotLight` / `PointLight` 非物理衰减 `decay < 1.8` 及贴地高强点光吹白接触影（`nonPhysicalLightDecays`）**——Three.js 物理光照要求严格遵守平方反比衰减 `decay = 2.0`；`decay = 1.25..1.65` 会把远墙洗成平白雾斑，而贴地高强点光（如 `MOBA-Like` R888 `zoneBounceLight` `intensity=66 @ y=1.65m`）会产生 `>34×` 照度吹白并抹平 CSM 脚底影。**`FPS-LIke` R859（`3→0`）与 `MOBA-Like` R889–R890（`5→0`，`intensity` 压回 `14` 配 `NormalBlending` 暗边外环）已按本仓 v8 报警 100% 清零该陷阱，外圈预警与开火护木暖反射双双晋级 `Strengths`。** 此外，`MOBA-Like` R956 实证多目标技能并发下 `impact.ts` 命中动态点光（`118/98 cd × 多目标 ≈ 470 cd`）叠加会二次引爆 `UnrealBloomPass` 洗白画面；将命中点光降至 `46/36 cd`、Bloom 阈值提至 `2.45`、强度降至 `0.08` 后 5v5 稳跑 `91.7 FPS / p95=16.8ms / 251 DC / 0 err`（`ultra-vision` 超时待复评）。
11. **陷阱十一：半透明平面 `Reflector` 下方湿水洼掩膜 `roughness < 0.22` 圆形 GGX 白斑、Alpha-card 叶片低粗糙度 PMREM 洗白，以及英雄 `roughness <= 0.22` 塑料高光（`reflectorHotspotBleeds`）**——在半透明水洼 `Reflector` 覆盖的 `puddleMask/wetMask` 区域留 `roughness <= 0.20` 会令底层太阳 GGX 高光穿透成圆形白斑（须钳 `>=0.32`；v10 将正则严格限定于水洼/湿地面掩膜上下文，彻底消除对 1P 钢制枪身 `roughness=0.18` 的误报）；同理，**Alpha-card 植被严禁将 `roughness` 压至 `0.44..0.46` 配 `envMapIntensity >= 0.62`（`FPS-LIke` R857 实证 PMREM 洗白立扣 `-0.6`，须锁 `roughness = 0.82..0.84, envMapIntensity = 0.12..0.16`）**，俯视英雄金属严禁下压至 `0.16..0.22`（`MOBA-Like` R894 及 **R955 实证：Cycles 钢/青铜 `roughness=0.16..0.18` 配夕阳 `envMapIntensity=1.32..1.78` 诱发塑料油光致盲评由 `6.1` 跌回 `5.2 FAIL`**，手绘/风格化金属须锁 **`roughness = 0.34..0.46`、`envMapIntensity <= 0.95`**、布料 `0.84..0.96`），且 1P 枪烟/技能 VFX 严禁叠 `alpha > 0.65` 圆形内核或拉高模糊锥体（`FPS-LIke` R864 棉花球与 `MOBA-Like` `r890b` `6.4→5.2` 双双证伪）。另注意：`MOBA-Like` R955 证实对程序化 `bmesh` 塔基混贴非平铺 `modular_fort_01` trim 图集叠加 sRGB `BYTE_COLOR` 顶点 AO（`0.17^2.2=0.02` 线性反射率）会将石材压至死黑，必改用平铺 CC0 石墙＋`bmesh.ops.recalc_face_normals`＋`BYTE_COLOR` 下限 `>=0.56`（可用 [`art_bible_pbr_consistency_gate.py`](assets/tools/art_bible_pbr_consistency_gate.py) 离线拦截；该门禁经 `MOBA-Like` R956 实跑反馈已补齐 `crystal|gem|rune|emissive` 或非零 `emissiveFactor` 材质豁免，避免误报塔体水晶/符文）。
12. **陷阱十二：磁盘 `public/models/` 已放真 CC0 高精资产，但渲染层仍硬编码加载 `*_b.glb` / `grab3d_*` 中路/建筑占位低模（`unmountedCc0PlaceholderSwaps`）**——**`FPS-LIke` R861–R870 按本仓 v9–v11 报警已完成 `100%` 清零验证（挂载 `concrete_road_barrier_02_1k`、`street_lamp_01_1k` 与 `modular_fort_01_1k` `wall_thick_end_01`/`wall_walkway_end_01`，卸净 `grab3d_street-planter`/`courtyard_bench_b` 并把 `sandbag_stack_b.glb` 升级为 Blender `MULTIRES(3)` `153.6k→4.8k` Cycles `2K` 高烘低雕塑＋去蜡光 `F0` 直晋 `Strengths`，v12 复扫 `unmountedCc0ModelCount: 1→0`、`unmountedCc0PlaceholderSwapCount: 3→0`）**。同时锁死三平面与石材映射铁律：**三平面映射必须对 `XY/YZ/XZ` 三次独立采样做 `pow(|N|,4)` 混合，严禁写 `texture(T, mix(uvX, uvZ, mask))` 插值 UV 坐标（在 `45°` 分水尖斜面上 `k*dz+(1-k)*dx=0` 会拉出水平条纹，本仓 Pass 29 `7.1` 证伪、Pass 30 改真 3 轴采样混合后特写石雕直晋 `Strengths`）**。
13. **陷阱十三：3P 角色单根 `bootAo` 跨步浮脚、单圆盘 `2.04m` 黑饼与浮脚死锁、散装 `SkinnedMesh` 装备挂件引爆 DrawCalls，以及迁塔未重烘地形贴图留幽灵黑坑（`rootLockedContactAoDiscs`）**——**`MOBA-Like` R898 已验证将单一 `2.04m` 黑圆饼解耦为 `0.94m` 靴底柔边 AO（`#070d16, opacity=0.64`）＋3 级联 CSM（`maxFar=64, lightMargin=30`）可一举打破 4 轮死锁锁住 `7.2/10 @ 95.2 FPS`；R901 进一步实证给 10 名英雄挂载 `9` 件独立 `SkinnedMesh` 护甲会使 5v5 DC 由 `163` 暴涨至 `525`（`p95=29.4ms`），必须在 Blender 合并为单网格顶点色 `HeroArmorKit` 并跳过配件 3 级联 CSM 投影（保留主体英雄投影）才能将 DC 压回 `204`（`p95=15.2ms @ 86.2 FPS`）**；同时 3P 角色分区着色器必须采样 rest-pose `vLocalPos.y` 而非世界 `vWorldPos.y`（`FPS-LIke` R871 根治蹲姿头盔掉入背心区）。
14. **陷阱十四：离线 Blender 烘焙已压暗角色脚部或叠多弹射 AO（`<0.60`），运行时又二次乘算 `BaseColor × ORM.R` 或垂直明度梯度致全身/下肢死黑（`doubleVerticalValueDarkenings`）**——`MOBA-Like` R896 调低 `heroValGrad=0.54` 曾被本仓 Trap 14 捕获 `0.36 × 0.54 = 0.1944`（跌至 `6.1`），R900 在多壳层英雄上用 `ao_bounces=2 / dist=0.36` 并将 AO 同时烘入 `BaseColor` 与 `ORM.R` 亦导致长袍压黑至 `0.42`（跌至 `6.2`）。**铁律：离线 AO 仅单真源写入 `ORM.R`（归一化钳制 `[0.58, 1.0]`），BaseColor 严禁预乘 AO。**
15. **陷阱十五：新旧两代地标模块同时挂载火盆/灯笼火焰发光体且无互斥显隐守卫（`dualGenBrazierFlameLeaks`）**——多代渲染文件并存时，新代 `Landmark-BrazierFlames` 与旧代 `Cc0ParapetLanternGlow` 同屏共燃会烧白炭床（**`MOBA-Like` R896 按本仓报警在 `aaa-landmarks.ts:296` 补齐 `flameInstanced.visible = look !== 'clarity-v2'` 运行时互斥守卫后清零 `3 → 0`**）。
16. **陷阱十六：在 `HalfFloatType` `Reflector` 内部手写 Reinhard 预压缩（`reflRaw / (1 + reflPeak * k)`）致水洼成黑油斑，以及屏幕空间浅水白沫环造成前景水体切边与岸岩噪点（`reflectorDoubleTonemapCrushes`）**——`FPS-LIke` R863–R865 移除手动 Reinhard 预压缩配宽边 `wetHalo`＋卷曲暗烟升至 **`7.4/10 @ 55.4 FPS`**；本仓 Pass 27（`6.1`）与 Pass 30（`7.1`）进一步实证水面严禁叠加解析平面波 `wakeSheen` 斜条纹或屏幕空间 `minVertDepth` 亮白沫带（会在等轴前景拉出灰青色深度断层并在岸岩边缘产生金属感锯齿噪点），保持纯暗色毛细弯月面 `contactMeniscus` 才最干净。
17. **陷阱十七：地表草皮、岩石或粗糙度贴图传入负 `mipBias <= -0.20` 引发掠射角亚像素摩尔纹与高频颗粒闪烁（`negativeMipBiasTerrainShimmers`）**——在 `22–32m` 俯视或斜掠相机下调用 `texture2D(sampler, uv, -0.30..-0.55)` 会越过各向异性滤波锁定高倍率 Mip 层，令远景草石裂解为椒盐噪点（**`MOBA-Like` R898–R901 已按本仓 v11 报警将 `src/render/baked-arena.ts` 全部负 `mipBias` 100% 清零 `6 → 0`，石板路面稳驻 `Strengths`**）。
18. **陷阱十八：将水岸潮线或水洼边缘 Fresnel 湿光项直接加进线性 `emissiveNode` / `totalEmissiveRadiance` 造成粉白过曝斑块（`linearEmissiveWetSheenBlowouts`）**——线性空间写入 `wetCollar * 0.08..0.12` 经 sRGB 编码会放大为 `~0.35` 假荧光带（本仓 Pass 22 `6.8` 证伪）。**铁律：潮湿石材只允许压暗漫反射反照率并调高非自发光 `specularIntensityNode`（`0.65..0.94`，`emissive=0`）——该配方已在 `MOBA-Like` R899–R901（`specularIntensity=mix(0.24, 0.94, gArenaWetShore)`）与本仓 Pass 29 左拱墩特写双双独立复现并晋级 `Strengths`！**
19. **陷阱十九：同一枪口/爆炸组堆叠 `>= 5` 层 `AdditiveBlending` 网格，或在单层加法火星着色器内写 `> 2.5×` HDR 乘子炸出双焦外光斑圆球（`stackedAdditiveMuzzleBloomWhiteouts`）**——**`FPS-LIke` R874–R875 按本仓 Trap 19 将枪口 `AdditiveBlending` 网格由 `12` 层裁至 `3` 层（`jetPrimary + portCross + sparksFront`），并在 R875b 将 `createMuzzleSparkMaterial` 内 `9.6×` HDR 乘子压至 `<= 2.12×` 后，一举根治黄白双焦外圆球使 5 瓣星芒枪焰晋级 `Strengths`（v13 复扫 `1 → 0`，`refGood` 达 `7.7/10` 新峰值）**。**铁律：枪口焰同组最多保留 `<= 3` 层加法网格且单层输出 HDR 严禁超 `2.2×`。**
20. **陷阱二十：为整段长墙或复合掩体铺设 `>2.0m × 10m` 超宽矩形接触 AO 黑地毯，或重复生成重叠墙根阴影带（`oversizedRectangularContactAoMats`）**——用单块巨型矩形 `PlaneGeometry` 包围整排分隔墙（或 `aoPad >= 1.35` 叠双份 `divider` 条带）会在明亮庭院石板上印出死硬黑胶垫（**`FPS-LIke` R869 移除重复 `2.15m×16.9m` `left/right-divider` 并收紧 `aoPad 1.38→1.10..1.14` 后，v13 复扫 `0` 告警**）。
21. **陷阱二十一：地面技能 AoE 叠高地面照度点光（`cd / max(h, 0.30)² >= 65 lux`）烧白石板、在英雄胸高（`0.45..2.6m`）挂 `>= 45cd` 阵营点光把敌方染成青色（躯干照度 `>= 110 lux`），或粗暴 `visible=false` 隐藏 3D 体积尖塔退化为扁平 CAD 圈（`flatGroundCadRingAoeBlowouts`）**——`MOBA-Like` R896b 在 `y=1.4m` 叠 `115cd` 烧白石板（`6.2`），R898 Pass 2 设 `activeSpire.visible=false` 退化 2D 圆环（`6.8`），R904–R908 将 `zoneBounceLight = 96cd` 抬至 `y=2.05m` 虽避开地面过曝却对 `1.45m` 英雄躯干产生 `266.7 lux` 青光漫反射污染（**R909 按本仓门禁将其压回 `16..20cd @ y=1.15..1.20m` 后通过 v15 复检 `0` 告警，并进一步隔离出剩余红方英雄脚影洗白源于 `effects.ts:1496-1508` 相机侧 3 层 3D 体积丝带/羽流前弧叠加**）。
22. **陷阱二十二：近场枪口点光（`~0.30m`、`70–90 cd`）轰击高金属抛壳（`metalness >= 0.80`）且片元输出无 HDR 钳制或放大弹壳截面，把黄铜弹壳吹成发光胶囊（`nearFieldMuzzleLightMetallicCasingBlowouts`）**——距离枪口 `0.30m` 的 `78 cd` 动态 `muzzleLight` 按平方反比产生 `~867` 线性照度冲穿 Bloom `2.25`（`FPS-LIke` R875 补 `min(gl_FragColor.rgb, vec3(1.42))` 助推 `7.7/10`，R876–R878 进一步实证 `1.0×` 真实 `5.56mm` 尺度＋`<=1.12` HDR 最稳，放大 `1.30×` 立遭盲评扣分）。
23. **陷阱二十三：三平面映射插值 UV 坐标 `mix(uvX, uvZ, mask)` 或用单轴二值三元 `abs(N.x) > 0.5 ? pos.z : pos.x` 采墙/采 POM 高度，在 `45°` 倒角与斜墙拉出水平条纹（`coordLerpOrSingleAxisTriplanarStreaks`）**——插值两套正交 UV 坐标会在 `45°` 面上令切向导数归零拉出条纹（本仓 Pass 29 `7.1` 证伪），而单轴二值切换会在 `|N.x|=0.5` 产生硬接缝（**`FPS-LIke` R874 将主漫反射切入本仓 Pass 30 `sampleTri3(pow(|N|,4))` 并在 R877 按本仓 v13 报警将 `candidate-b-courtyard.ts:1218` 2 步 POM 高度采样一并切入 `sampleTri3`，v14 复扫 `1 → 0` 清零**）。
24. **陷阱二十四：在潮湿岸石/桥墩掩膜内将法线贴图强度压至 `< 0.25` 或以 `>= 0.70` 权重混向平坦 `vec3(0,0,1)`，把减面岩石与石墩抹成无纹理塑料灰块（`wetNormalWipePlasticBlocks`）**——试图靠抹平微法线模拟水膜镜面（本仓 R924 Pass 31c 测试 `nScale → 0.04` 及 `mix(unpackedN, vec3(0,0,1), 0.84)`）会直接擦除烘焙凹凸细节，被零历史 `ultra-vision` 一眼判为“光滑无纹理灰几何块与塑料反光圆石”（`7.2 → 6.8/10 FAIL`，已字节级回滚）。**铁律：潮湿石材只允许压暗反照率与调高 `specularIntensityNode`（并把 `roughness` 下限锁在 `>=0.23`），切线法线幅度必须保留 `>= 0.80`。**
25. **陷阱二十五：离线 Blender 脚本对未 `transform_apply(scale=True)` 的 `0.01` 厘米制 Mixamo 骨架调用 `arm.matrix_world.inverted()` 父子挂接 `1.0×` 米制装备网格，引爆 `100×` 蒙皮顶点炸裂（`mixamoUnappliedScaleParentInversions`）**——Mixamo FBX 导入常带 `Armature.scale = (0.01, 0.01, 0.01)`；未应用缩放直接父子挂接会触发 `100×` 逆绑定矩阵炸裂（`MOBA-Like` R904b `3.2/10` 暴雷；**R905–R906 已按本仓 v13 报警在 `blender_bake_clarity_3a_units.py:404,469` 实装 `transform_apply(scale=True)` 与评估态世界包围盒门禁 `0.9<=z_max<=3.8`，v14 复扫 `2 → 0` 清零**）。
26. **陷阱二十六：给非自发光 PBR 材质设 `.color.setRGB(> 1.04)` 或在 `<map_fragment>` 内乘 `diffuseColor.rgb *= >= 1.30` 超单位反照率，以及把 sRGB 猜测值（`0.39`）直传线性 `.setRGB()` 刷成粉白塑料（`superUnityPbrDiffuseAlbedos`）**——物理朗伯漫反射率上限为 `1.0`；用超单位 `color.setRGB(1.10..1.32)` 硬提暗模型会抹平法线腔体微阴影并令高光泛白（**`MOBA-Like` R908 已按本仓 v14 报警将 `aaa-champions.ts:418,430,527,554` 与 `world.ts:907,912` 共 `6` 处全部钳回 `<=1.0` 实现 `6 → 0` 清零；`Star-Rush-Reborn` `s1-coast-layer.mjs:2942,2958,3018,3039` `4` 处待修复**）；同时 Three.js `Color.setRGB(0.39, 0.41, 0.46)` 为线性空间（等效 `sRGB ~0.66` 白锡色，`FPS-LIke` R876 压回真阳极氧化线性色 `0.18/0.195/0.225` 后 1P 枪身直晋近商业级 `Strengths`）。**铁律：非自发光 PBR 漫反射严守 `<= 1.0` 且严格遵循线性空间换算，模型偏暗只准调光照/曝光或重烘本征 BaseColor。**
27. **陷阱二十七：角色/干员身高归一化（`targetHeight / rawH`）直接对整棵场景树调 `Box3().setFromObject(root)`，被高举的长枪/法杖/头饰把角色本体缩矮 `15%–45%`（`unfilteredCharacterBox3HeightShrinks`）**——**`MOBA-Like` R905 实证 `3.17m` 武器挂件令 `Box3().setFromObject(model.scene)` 将英雄身体缩水 `41%`（R905c 排除武器子网格后清零），`FPS-LIke` R880 亦按本仓 v14 报警将 `candidate-b-courtyard.ts:2615-2629` 改为仅遍历有机躯干 `SkinnedMesh` 求 `Box3` 清零 `1 → 0`（并修复 R881 `bodyRoot.scale.setScalar` 帧更新覆写漏洞）**。
28. **陷阱二十八：平面水洼 `Reflector` 片元仅用平滑径向场裁切透明度，未与底层 `floorMaterial` 同步砖石高度与砖缝遮罩（`desyncedPuddleReflectorHeightMasks`）**——双层水洼若 `Reflector` 不减去 `stoneH` 并叠加 `groutMask/crownBreakup`，镜面会像椭圆塑料贴纸一样平切凸起石冠（**`FPS-LIke` R876 双端同步 `fieldH = pf - stoneH*0.72 + groutMask*0.44` 后，水洼在 `100%` 放大盲评直晋 `Strengths` `7.6/10`，v15 复扫 `0` 告警**）。
29. **陷阱二十九：离线 Blender 角色/装备脚本用 `bmesh.ops.create_cube/cone` 堆无纹理纯色 `BSDF_PRINCIPLED` 几何体并挂 `ARMATURE` 蒙皮权重，既拉出塑料积木感又因双 `SkinnedMesh` 打穿 60 FPS（`untexturedBmeshRigAttachments`）**——`MOBA-Like` R905 挂程序 `bmesh` 武器令盲评从 `7.2` 暴跌至 `5.8`，`FPS-LIke` R879 挂 `Gear_Tactical_Kit` 副 `SkinnedMesh` 更令 RTX 5070 `p95` 从 `16.8ms` 退化至 `33.3ms`（`6.8/10`；R880 卸除副网格后立复 `16.8ms @ 59.5 FPS` 与 `7.4/10`，**R884 按本仓 v15 报警删除遗留 `tools/blender/p0_operator_gear_kit.py` 清零 `1 → 0`，并将 `632` 顶点倒角护具直接合入唯一 `P0_Tactical_Operator` `SkinnedMesh` 复用 4 材质槽，保持 `3.10 MiB` Draco 与 `+0` 新增蒙皮网格**）。**铁律：严禁把无烘焙贴图的 `bmesh` 原语或副 `SkinnedMesh` 直接绑上骨骼；角色护具必须合入单一 `SkinnedMesh` 并走 AI 3D/高模雕刻 → Cycles `2K` 高烘低。**
30. **陷阱三十：为消除干石/干土 `F0=0.04` 蜡光将 `MeshPhysical(Node)Material` 的 `specularIntensity` 压至 `<= 0.35`，但在潮湿水岸/水洼掩膜内仅把 `roughness` 降到 `<= 0.30` 却漏抬 `specularIntensityNode`（`wetDielectricMissingSpecularIntensities`）**——干多孔岩石压低 `specularIntensity = 0.16..0.24` 后，若湿潮带不显式写 `mat.specularIntensityNode = mix(float(0.22), float(0.96), wetTideCollar)`，Fresnel 镜面反射仍被锁死在 `0.22×` 导致湿石暗淡像干泥（本仓 Pass 34a 清零自身 4 类材质漏绑实现 `4 → 0` 与 `MOBA-Like` R899 `0.24→0.94` 双端证实物理水膜必须同步拉升非自发光 `specularIntensityNode` 且保持 `emissive=0`）。

<a id="uv2-lightmap-gi-splat-and-flipbook"></a>
### 4.4 Web 端离线全局光照与地貌工程规范：多材质 Draco 无损 `UV2` 保彩弹光 Cycles GI ＋ 解析高度水深 ＋ `<=14` 纹理三平面 Splat ＋ 软粒子 Flipbook

要在 Web 端保持 `60–100+ FPS` 的同时彻底消灭背光死黑、3P 青灰假人（`FPS-LIke` R826–R828）、假代理盒烧黑路缘（`MOBA-Like` R867→R868 已根治）与香肠烟团（`FPS-LIke` R829），核心是**把多重漫反射全局光照、地形高度坡度与流体侵蚀前移到 Blender 4.5 离线烘焙，再按引擎无关 `glTF 2.0` 契约喂给 `WebGPURenderer + TSL`**。

> **零宽容视觉门禁与下游破局边界（全项不过线绝不报 `PASS`，严禁半途跳阶段）**：**`FPS-LIke` R934–R937 稳锁 `12/16` 槽 `0` 告警、`42/42 PBR PASS`、`npm test 501/501 PASS`，R936 清除 `courtyard_wall_relief_b.glb` 次像素倒角（`3,676→1,492t -59.4%`）锁回 `59.2 FPS / p95=16.8ms`＋修 `pathToFileURL`（`200` 局 `sim`、`6` 回合 `smoke PASS`），**R937 生产验证本仓 `--branch-ratio 0.45`（`island_tree_02_clean.glb` 枝桠 `15,999→7,199t -55%`、总面 `-49.24%`、`2.99s`、`0` PBR 告警）＋`+0DC setColorAt` 非均匀缩放/倾角（`58.9 FPS / p95=16.8ms / 19/19 PASS / v12 6f PASS`），并补入两条实战护栏：① 建筑石材暖偏限幅 `R<=1.03` 防干扰 1P 准星红点；② Playwright `page.reload()` 关 `<dialog>` 后发 `ShiftLeft+mouse.move` 唤醒 D3D11 合成器防空帧；③ R938 慢环总审锁死：R928–R937 连续 `10` 轮盲评断档（`r927 6.2/10 FAIL`）期间禁再盲飞堆渲染微调，且须同步修复 `200` 局 `sim` 进攻胜率 `0.635`（越界 `40%–60%`）与爆头率 `1.0%` 失衡**；`MOBA-Like` R960–R963 根治塔体黑描边（R961 `67.1 FPS`），退役 `impact.ts` 10 个软烟球改硬边 3D 刀光弧＋16 碎屑＋`setColorAt` `+0DC`（R962 `95.2 FPS`），R963 增 `0` 采样器石板崩边与草路接缝碎石（`+0DC`）、`849/849 PASS`、`61.7 FPS / 225 DC`；R964 采用本仓树冠 LOD1（`island_tree_02` `-52.62%`、`tree_small_02` `-52.94%`、`0` PBR 告警）＋清理 `11` 个退役 GLB（`~16.3MB`）与 `6` 张遗留 2K WebP，5v5 `61.7→97.1 FPS (+57.4%) / p95=17.5ms / max=20.4ms / 1.66M tris (-21.45%) / 225 DC`；本仓冻结 `audit.py v15`（`56/56`）与 `uv2_kit v12`（`75/75`），P0 锁存 Pass 34c（`7.2/10 FAIL`），Pass 49 `6.4/10 FAIL`，Pass 50 修水线死黑（`7.66%→6.03%`），R963–R968 LOD1 修复 `LEAF_MAT_RE` 将 WebGPU 压至 `49.78M (-62.1%)`、`cam1/cam2 100.0 FPS / p95=10.1ms`；R970–R971 Pass 50（12 边切水石帽+拱腹正交 UV+180 远岸灌丛）使 `02_closeup meanAbsDiff=8.914`、死黑 `7.66%→5.84%`，但捕获重烘未串联 LOD1 回升至 `137.70M tris / 65.9 FPS / p95=20.1ms`；**R973 补串 17 项 LOD1 压至 `52.37M (-61.97%)`、`cam0 84.6 FPS / cam1 98.5 FPS / p95=10.8ms`，核盘 `blind_eval_r973_uv.json`（`21.37s` 零历史）实判 `6.4/10 FAIL`，首要短板为切水石帽偏平偏浅无做旧 PBR；R974–R975 Pass 51（复用 `rustic_stone_wall_02` 深风化 `mat_cutwater_cap`＋自动串联 17 项 LOD1，`props=7141`）实测 `52.37M tris / 23 DC / 0 err`、`cam0 80.5 FPS / cam1 100.0 FPS (p95=10.2ms) / cam2 95.8 FPS (p95=12.1ms)`、`02_closeup meanAbsDiff=5.053`（`pctPxOver8=14.23%`，`ultra-vision` 超时暂记 `UNREVIEWED`）**；**`FPS-LIke` R940 验证 LOD1 源档陷阱（误对 raw `tree_small_02_clean.glb` `351,830t` 减半反高出运行时 `4.17x`，改用运行时 `tree_small_02_draco.glb` `42,885→21,977t -48.75%`、`11` 实例省 `229,988t` 恢复 `58.6 FPS / p95=16.8ms / 19/19 PASS`）**；**`MOBA-Like` R967–R968 根治 VFX 蓝白糊雾与河道硬岸缝，并在 R968 排查出 Blender 重烘后运行时 `cc0-arena-props.ts` 残留 `normalScale/aoMapIntensity` 覆写及脚底接触影需随 `hNode.position.y+0.032`（5v5 `90.9 FPS / p95=15.0ms / 226 DC / 5/5 PASS / 74/74 Vitest`，`ultra-vision 21.4s` 恢复实判 `5.8/10 FAIL`，清零铭牌/黑描边/塑料反光 3 项 blocker）；**R977 Pass 52（修复 `webgpu_tsl_baked_gi_water_benchmark.mjs` 三大源码缺陷：移除树皮 `pow(0.84)` 泛白提亮改自然深褐、`twinRuts` 车辙粗糙度 `0.44→0.72` 并加纹理打散、石帽单体 `isCarvedTrim` 从 `wallDiff`/`wallNor` 砖缝改用 `rckDiff`/`rckNor` 整石肌理，并深化 `pierSkirt` 桥台泥苔碎石过渡 `rough=0.78`）**：复用 Pass 51 烘焙 `2K` GI，RTX 5070 WebGPU+TSL `4/4 PASS`（`23 DC / 52.37M tris / 0 err`：`cam0 65.9 FPS / p95=21.8ms`、`cam1 86.5 FPS`、`cam2 73.8 FPS`），像素差相对 R975 达 `01_iso meanAbsDiff=3.442 (12.29%)`、`02_closeup 3.482 (13.75%)`、`03_overview 2.934 (10.85%)`（`tsl_selftest 8/8 PASS`；R977 当轮 `ultra-vision` 遇 60s 超时，**R978 改用单张主图＋`asyncMode=true` 经 `ultra-vision-cdp 21.1s` 恢复实判 `6.6/10 FAIL`（`+0.2` vs R973 `6.4`，`antiToyVeto=false`）**：哑光石板/车辙打散与黄金时刻 GI 晋级 `Strengths`，剩余 3 项 Blocker 为稀疏卡片树冠与均匀草簇、半圆石帽顶面偏平、左下前景水面斜向硬反射/阴影边）；**`MOBA-Like` R969** 实证回传（`68.0 FPS / p95=22.6ms / 224 DC / 5/5 PASS`，暂 `UNREVIEWED`）：28–35m 俯视沿用 FPS `smoothstep(12,38)` Toksvig 会抹平塔/圣坛 `58%–62%` 2K 法线（须外推至 `42–86m / 40–84m` 上限 `0.32–0.34`）、主路面须由 `160m` 宏图翻回 2K `cobStoneTex` 主导、小兵接触影硬编码 `y=0.015` 沉入中央圣坛（`+0.15m`）需改 `y=0.168 / max(0.068, y+0.032)` 与 `opacity=0.84`；**`FPS-LIke` R941** 打破 13 轮盲评断档（`ultra-vision-cdp 19.6s`，`refGood: ta_depot_02_1p_m4a1.png`）：**`5.8→6.4/10 FAIL (+0.6)`**（同步地板 PBR 与 `Reflector` 噪声羽化 `wetRimNoise`＋`dryBase>=0.72`＋`0.62/0.42/0.24` 渐变粗糙度与掠射限幅将湿石板水洼翻转为 `Strength`，补 3P 轮廓光与鞋底 AO，`58.8 FPS / p95=16.8ms / 19/19 PASS`），并新暴露 3 个共性 Blocker：① 地面/拱门 `normalScale` 过高引发颗粒高光锯齿；② 1P 步枪高频程序噪点在直射阳光下金属像素闪烁；③ 3P 奔跑滞空帧僵硬且与暗拱门融合。** **R979 Pass 53（针对 Pass 52 三项 Blocker 落盘 TSL 修复并复用 Pass 51 烘焙 `2K` GI：`sun.shadow.radius 2.45→3.45`、水面 `validRefr` 由硬 `step()` 改为 WGSL 正向 `smoothstep(0.01,0.22,positionView.z-zCand)`＋柔化 `reflShoreMask`/`edgeFade`/`shoreFeather`、`isCarvedTrim` 石帽顶面增强双频凿石法线与苔藓斑驳、`alphaTest` 由 `0.24/0.16` 降至 `0.14/0.13` 并加世界空间 `folPatch`/`folMicro` 树冠与草簇色彩微差）**：`tsl_selftest 8/8 PASS`、RTX 5070 WebGPU+TSL `4/4 PASS`（`23 DC / 52.37M tris / 0 err`），像素差相对 R977 达 `01_iso meanAbsDiff=4.401 (15.56% px>8)`、`02_closeup 3.365 (12.19%)`、`03_overview 4.604 (18.71%)`；**性能回落警示**：降低 `alphaTest` 叠加树冠/草簇过绘使 `01_iso` 由 `65.9→51.1 FPS / p95=30.1ms`、`02_closeup 86.5→60.4 FPS / p95=30.0ms`、`03_overview 73.8→64.3 FPS / p95=30.0ms`（需在下轮结合盲评决定保留或回抬至 `0.18` 平衡帧率）；本轮 `ultra-vision` 超时无落盘回执，诚实记 `UNREVIEWED`。** **R982 Pass 54（`alphaTest 0.14/0.13→0.19/0.16` 过绘甜点回抬，保留 Pass 53 水面柔化、石帽双频凿纹与树冠微差）**：`tsl_selftest 8/8 PASS`、RTX 5070 WebGPU+TSL `4/4 PASS`（`23 DC / 52.37M tris / 0 err`），`01_iso 51.1→68.9 FPS (+34.8%) / p95=20.1ms`（反超 Pass 52 `65.9 FPS`）、`02_closeup 60.4→100.0 FPS (+65.6%) / p95=10.2ms`、`03_overview 64.3→94.7 FPS (+47.3%) / p95=19.6ms`、`04_no_gi 90.0→97.8 FPS / p95=10.2ms`；像素差相对 Pass 53 仅 `meanAbsDiff=1.215–2.089`（中位亮度几乎持平：`45.10→44.95`、`38.73→38.92`、`52.58→52.50`）；本轮 `ultra-vision` 超时无落盘回执，诚实记 `UNREVIEWED`。 **R981 补评与跨仓排雷同步**：`r979_p0_pass53` 单图零历史 `ultra-vision` 返回不完整回复，维持 `UNREVIEWED`；新增两条高价值跨仓根因铁律：① **`MOBA-Like` R970**（`r969-blind-eval.json` 落盘 **`5.8/10 FAIL`**，水体晋 `Strengths`；5v5 **`92.6 FPS / p95=16.1ms / 224 DC / 5/5 PASS`**, `UNREVIEWED`）：`UnrealBloomPass` 阈值 `2.45` 静默杀死全部 `1.68–2.15` HDR 法术辉光（须降至 **`1.18`**，漫反射石材 `<0.95` 不溢光）；`6.6m` `StructureContactAoSkirt` 95% 被 `3.2–3.8m` 塔基遮挡（须扩至 **`9.6m`** 配方向偏移 `(0.48, 0.075, 0.36)`）；补 4-step 高度门控石板 POM＋太阳自影并回压过锐 `normalScale`（地形 `2.15→1.50` / 塔 `1.58→1.06` / 英雄 `1.65→1.15`）。② **`FPS-LIke` R942**（RTX 5070 **`19/19 57.3 FPS / p95=16.8ms`**, `0 src/sim/`, `UNREVIEWED`）：1P `courtyard-hero-weapon.ts` 的 `520` 频微法线 `beadN`＋`115` 频划痕在 1080p 触发次像素 Nyquist 闪烁（删除 `beadN`、三平面法线压 `0.045`、`rough 0.22→0.32`、`env 1.92→1.12`）；建筑法线叠加 `2.78×` 与 `1.05m` 解析压黑叠乘 Cycles `2K aoMap` 成泥糊暗带（`normalScale 0.42–0.48`、干石 `>=0.74`、`aoMapIntensity=0.86`、窄缝 `0.18–0.20m`）；3P `Run` 封顶 `runW<=0.62` 混低姿架枪并设 `bootAo toneMapped=false` 防 ACES 冲淡。③ **`FPS-LIke` R943**（`57.8 FPS / p95=16.8ms / 19/19 PASS`, `UNREVIEWED`）：`Run_Tactical_Combat` 由 9 稀疏关键帧改为 1..25 逐帧 depsgraph 锁脚（误差 `<0.8mm`）并配侧身低重心奔跑（`hip_pitch=-7.2°`, `yaw=+13.5°+4.8s`, `runW=0.76`）。④ **`MOBA-Like` R971**（`r970-blind-eval.json` `5.8/10 FAIL`；5v5 **`81.3 FPS / p95=17.4ms / 226 DC / 5/5 PASS`**, `UNREVIEWED`）：Blender 4.5 OPTIX 重烘斜面哥特塔墩 `tower-{teal,rust}.glb`（`12,888t`, `only_local=False` `0.95m` 凹角 AO）替代直角堆块；主路面由 `166KB` 程序 Voronoi 切真 2K 扫描 `cobblestone_pavement`＋AO/亮度 4-step POM；英雄护甲在 `#include <metalnessmap_fragment>` 后分档哑光(`0.72–0.95`)与缎面金属(`0.44–0.64`)（`envMapIntensity=0.38`）；VFX 改软体积 HDR 火星/羽雾与高斯冲击弧。

经 `FPS-LIke` R834–R911 与 `MOBA-Like` R929–R939 下游实战检验并加固的本仓生产工具 [`blender45_uv2_lightmap_gi_and_flipbook.py`](assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py) **v12**（双态 `--selftest` `75/75 PASS`：`bake-river-flowmap` 支持 `--upscale 1..4` 亚纹素双线性超采样离线 2D 势流＋卡门涡街尾迹＋坡度门控浅滩泡沫烘焙；`audit-webgl2-samplers` 离线审计带 CSM+IBL+`lightMap`/`aoMap` 的 WebGL2 材质总片元纹理单元是否突破 `16` 槽硬上限、是否重复绑定内置贴图、是否把 `rock_wall_*` 人工砖墙纹误贴自然巨石、是否在 WebGPU/TSL `for` 循环内逐实例 `new Mesh*NodeMaterial`、是否用 `<0.28/m` 过疏俯视石板 UV 或无高度比较双旋线性 `mix` 抹糊法线、以及是否对 1P 枪械裸乘 `fwidth(vNormal)*>=4` 混亮白造成锯齿条纹；`audit-scene-prop-lod` 离线审计远景散石/`>25m` 密冠树 `LOD0` 空耗、`<24m` 俯视前景池 `LOD1` 折面岩及单张 `2K` Smart-UV `<=450k` 裂点饥饿；`audit-bake-script` 离线阻断法线贴图误连 `Bump.Height`、金属 `DIFFUSE` 压黑、暗金属 `MULTIPLY>=0.35` 压黑角色、低频 2D NumPy 墙面噪声图集、正弦凿纹、无头 Blender 裸导未捆绑 `PIL`、Blender 4.5 `ShaderNodeMix(RGBA/VECTOR)` 字符串槽 `inputs["A"|"B"]`/`outputs["Result"]` 静默变灰、俯视石板直径比 `2*rad_max/tile_size > 0.19` 巨石与低模过量 `chip_amp`；`audit-capture-sequence` 原生兼容 `frames[]` 与 `shots{}` 字典回执，离线阻断时钟倒流、冻结帧、结算 UI 浮层、`hp<=0` 阵亡黑屏、`>11m`/`<110px` 过小剪影、`losClear=false` 贴墙废帧与残留烟雾遮挡；RTX 5070 OPTIX `--draco` 实测 `1.52 MiB → 325 KiB` `4.92×` 压缩、`13→13` 图元与 `11→11` 材质零丢失）锁死四条跨引擎工业标准契约：

1. **多对象多材质 `.glb` 无损接管、Draco 裂点焊接与 `1.0×` 世界尺度保护**：`--input-glb` 自动将相对 `--out-dir` 解析为绝对路径并提供 `foreach_get` 像素落盘保底（根治无头工厂模式 `Image.save()` 静默丢文件）；烘焙前以 `remove_doubles(dist=1e-4)` 焊接 Draco 裂点并保留 `>=42°` 硬边与每环 `TEXCOORD_0`，按面数自适应收缩 `smart_project` `island_margin` 至 `~0.002`（根治 `>=0.012` 在万面建筑上挤压成全黑 `p50=0`）并在烘焙全程锁 `LightmapUV.active_render=True`；恢复材质时**严禁调用 `o.data.materials.clear()`**（Blender 会将全网格 `poly.material_index` 清零致 13 图元坍缩为 5 图元！必须按槽位原地写回并校验 `saved_poly_mat_indices`）；且对外部世界建筑默认阻断 `--sculpt-once` 的 `1.32×` 缩放（`skipped_external_world_arch`）。
2. **AAA Lightmass 卫生纪律（断微法线防竖纹＋钳 `Metallic=0` 保彩色弹光＋独立 `ao_map.png`）**：默认 `--indirect-only`（`use_pass_direct=False, use_pass_indirect=True, use_pass_color=False`）在烘焙前**自动暂存并断开所有 `Principled BSDF` 的微法线贴图连线（100% 消除法线贴图烘焙竖条纹），并将 `Metallic` 临时钳为 `0.0`**——既保住邻近暖墙与火盆 `Emission` 的真实彩色漫反射弹光（受控 A/B `R/B` `1.145→1.407`；`FPS-LIke` R835 实装后 `p50` `146.8→166.8`），又根治金属饰条死黑与 `Albedo²` 自乘；烘完独立 `ao_map.png` 后在导出前无损恢复全部法线连线与金属度。
3. **Draco 压缩导出、三通道 `--max-multipass-verts 45000` 自动门禁与近景 `lightMapIntensity` 防糊护栏**：支持 `--draco` 导出并内置零依赖 `b"DRACO"` 魔数、选择性接收器 `--allow-partial-uv2` 与 **`--max-multipass-verts 45000` 自动 glTF GPU 裂点上限否决门禁（超限直接报 `MULTIPASS_VERTEX_BUDGET_EXCEEDED`）**。**运行时预算红线（`FPS-LIke` R834–R850 实证）**：① 区分 Blender `BMVert` 与 glTF GPU 裂点：同时参与「主渲染＋级联阴影＋平面水洼反射」的大建筑网格须控在 **Blender `<= 32.5k` `BMVert`（对应 glTF `--max-multipass-verts 45000`；`16k–20k` 面纯装饰三维隅石如 `courtyard_quoins_b.glb` 必须设 `castShadow = false, receiveShadow = true`，`FPS-LIke` R850 实测将 RTX 5070 4K 阴影帧耗从 `83.3 ms` 立压回 `16.8 ms @ 58.8 FPS`）**；② 1P 近景石材挂 `512px` 全局 Lightmap 时，`lightMapIntensity` 须控在 **`0.80..1.00`** 并保 `normalScale >= 1.05`，避免 `1.35` 过强低频弹光冲淡 `2K` 砖墙微法线锐度。
4. **`flipY=false` 对齐的四通道 `splatmap_rgba.png`、解析 `height_slope_map.png`、图层隔离 `reflector()` 斜裁剪反射水体与半透明填充率红线**：Blender/glTF PNG 底行对应 `-half`，在 Three.js 设 `flipY = false` 时世界 `(x, z)` 精确映射为 `v = (z + half) / extent`（**切勿反写 `1.0 - v`！**）；配套输出 `R=归一化高程 / G=坡度 / B=解析水深` 的 `height_slope_map.png` 驱动柔和浅水 Beer-Lambert 吸收。在 `three@0.186.1` `WebGPURenderer + TSL` 中叠加真实水面平面倒影（`reflector({ resolutionScale: 0.65, bounces: false })`）与水底折射（`rtt(opaqueLit)`）时，须用 **Layer `0` 离屏不透明相机 + Layer `1` 水面网格（`PlaneGeometry` 保持未旋转局部 `XY`、仅设 `waterMesh.rotation.x = -Math.PI / 2`）**，并用真实垂直水深 `vertDepth = optDepth * clamp(|camY - posY| / distCam, 0.03, 1.0)` 在 `< 0.24 m` 浅岸压零反射偏移与菲涅耳天空项（根治低机位掠射角 Lengyel `y = 0` 斜近裁剪面漏出高亮天空白边；[`webgpu_tsl_baked_gi_water_benchmark.mjs`](assets/tools/webgpu_tsl_baked_gi_water_benchmark.mjs) Pass 11 实证消除远岸乳白亮边并将水体光学管线推入 `ultra-vision` 首要 `Strengths`，整景 `6.1 → 6.8/10 FAIL`；`MOBA-Like` R878 采用本仓离屏折射水体＋3D 石路缘契约达 `6.8/10 @ 87.7 FPS`，R880–R881 隔帧更新稳锁 `p95 = 14.7 ms`）。大面积半透明水洼/烟雾严禁把 `discard` 阈值放宽至 `< 0.10` 或对 `alphaTest` 树叶开 `receiveShadow = true`（`FPS-LIke` R845–R848 实证二者均触发 RTX 5070 `16.8 ms → 50.1 ms` VSync 悬崖），烟雾统一过 `verify_flipbook_wispiness >= 0.085`。

以下 Three.js `r186+` TSL 代码严格遵守 WebGPU `<= 14` 纹理槽预算（从反照率亮度代数派生微粗糙度＋陡崖世界空间三平面投影防竖向拉伸＋`flipY=false` 解析高度/Splat 对齐）：

```ts
import * as THREE from 'three/webgpu';
import {
  uv, texture, uniform, float, vec2, vec3, floor, mod, clamp, max, mix, smoothstep,
  normalWorld, positionWorld, viewportDepthTexture, screenUV, positionView, cameraNear, cameraFar, perspectiveDepthToViewZ
} from 'three/tsl';

/** 1. WebGPU <=14 采样槽安全版：TEXCOORD_1 纯间接 GI + 独立 AO + 三平面陡崖投影 + 反照率派生微粗糙度四层 Splat */
export function applyBakedUv2LightmapAndFourBiomeSplat(stageRoot, {
  lightmapTex, aoTex = null, splatTex, cobbleTex, mossTex, rockTex, siltTex, extentM = 28.0, giIntensity = 1.25,
}) {
  lightmapTex.colorSpace = THREE.SRGBColorSpace;
  lightmapTex.channel = 1; // 精确对齐 glTF TEXCOORD_1 (uv1)，迁入 Unity/UE 同样为 Channel 1
  splatTex.flipY = false;  // 对齐 glTF/Blender 底行 -half 约定：worldUv = (xz + half) / extentM（严禁写 1 - v）
  if (aoTex) aoTex.channel = 1; // 线性数据贴图，严禁把 lightmapTex 复绑到 aoNode 造成二次自乘 8x 压黑

  stageRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.geometry?.getAttribute('uv1')) return;
    const mat = new THREE.MeshStandardNodeMaterial({ metalness: 0.02 });
    const tiledUv = uv(0);
    const worldUv = clamp(positionWorld.xz.div(float(extentM)).add(0.5), vec2(0.002), vec2(0.998));
    const w = texture(splatTex, worldUv);

    // 陡坡岩壁采用采样混合三平面投影（严禁 Trap 23 插值 UV 坐标 mix(uvA, uvB)！同绑 1 个 rockTex 槽零增绑定上限）
    const an = normalWorld.abs();
    const cliffSideMask = smoothstep(0.45, 0.78, an.x.add(an.z));
    const cRockXY = texture(rockTex, vec2(positionWorld.x, positionWorld.y).mul(0.22)).rgb;
    const cRockZY = texture(rockTex, vec2(positionWorld.z, positionWorld.y).mul(0.22)).rgb;
    const cRockSide = mix(cRockXY, cRockZY, smoothstep(0.42, 0.58, an.x.div(an.x.add(an.z).max(1e-4))));
    const cCobble = texture(cobbleTex, tiledUv).rgb;
    const cMoss = texture(mossTex, tiledUv).rgb;
    const cRock = mix(texture(rockTex, tiledUv).rgb, cRockSide, cliffSideMask);
    const cSilt = texture(siltTex, tiledUv).rgb;
    mat.colorNode = cCobble.mul(w.r).add(cMoss.mul(w.g)).add(cRock.mul(w.b)).add(cSilt.mul(w.a));

    // 从各层反照率亮度直接派生微粗糙度（省去 4 张独立 Roughness 贴图，确保总采样数 <= 14 < WebGPU 16 槽硬上限！）
    const rCob = clamp(float(0.72).sub(cCobble.g.mul(0.22)), 0.44, 0.84);
    const rMos = clamp(float(0.92).sub(cMoss.g.mul(0.14)), 0.74, 0.96);
    const rRck = clamp(float(0.86).sub(cRock.r.mul(0.18)), 0.62, 0.92);
    const rSlt = clamp(float(0.64).sub(cSilt.r.mul(0.20)), 0.36, 0.82);
    mat.roughnessNode = rCob.mul(w.r).add(rMos.mul(w.g)).add(rRck.mul(w.b)).add(rSlt.mul(w.a));

    // TSL 原生读取 uv(1) 离线纯间接反弹辐照度，零实时 GI 帧耗；AO 仅在传入独立 ao_map.png 时绑定
    mat.lightMap = lightmapTex;
    mat.lightMapIntensity = giIntensity;
    if (aoTex) {
      mat.aoNode = texture(aoTex, uv(1)).r.clamp(0.18, 1.0);
    }
    obj.material = mat;
  });
}

/** 2. 零穿模软粒子 (Soft-Particle Depth Fade) 4x4 卷曲侵蚀烟雾 Flipbook TSL 材质 */
export function createSoftCurlFlipbookNodeMaterial(flipbookTex, { grid = 4, softFadeM = 0.65 } = {}) {
  flipbookTex.colorSpace = THREE.SRGBColorSpace;
  const uFrame = uniform(0.0); // [0, 15] 连续帧进度
  const uOpacity = uniform(0.66);
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });

  const sampleTile = (frameIdx) => {
    const col = mod(frameIdx, float(grid));
    const row = floor(frameIdx.div(float(grid)));
    const tileUv = vec2(uv().x.add(col), float(grid - 1).sub(row).add(uv().y)).div(float(grid));
    return texture(flipbookTex, tileUv);
  };

  const f0 = floor(clamp(uFrame, 0.0, float(grid * grid - 1)));
  const f1 = clamp(f0.add(1.0), 0.0, float(grid * grid - 1));
  // 必须使用函数式 mix(a, b, t)！链式 a.mix(b, t) 在 three@0.186 MathNode 中会把 a 当作权重导致 uFrame=0 全黑
  const blended = mix(sampleTile(f0), sampleTile(f1), uFrame.sub(f0));

  const sceneDepth = viewportDepthTexture(screenUV);
  const sceneViewZ = perspectiveDepthToViewZ(sceneDepth, cameraNear, cameraFar);
  const depthDelta = positionView.z.sub(sceneViewZ); // 距离后方护栏/墙体/车盖的真实米制深度差
  const softFade = smoothstep(0.0, float(softFadeM), max(depthDelta, 0.0));

  mat.colorNode = blended.rgb;
  mat.opacityNode = blended.a.mul(uOpacity).mul(softFade);
  return { material: mat, uFrame, uOpacity };
}
```

> **现役 WebGL2 `MeshStandardMaterial` 过渡接入约定（必过 `audit-webgl2-samplers` `<=16` 槽门禁）**：尚未切完 `WebGPURenderer` 的存量模块导入 `--input-glb` 产出的带 `uv1` `.glb` 后，设 `lightmapTex.colorSpace = THREE.SRGBColorSpace; lightmapTex.channel = 1;` 赋给 `mat.lightMap = lightmapTex; mat.lightMapIntensity = 1.15;`，独立 `ao_map.png` 设 `aoTex.channel = 1; mat.aoMap = aoTex; mat.aoMapIntensity = 0.75;`（切忌把 `lightmapTex` 复挂到 `mat.aoMap`！）。**注意 WebGL2 默认 `MAX_TEXTURE_IMAGE_UNITS = 16` 硬顶**：带 3 级联 CSM（`3`）+ PMREM `envMap`（`1`）+ `map/normalMap/roughnessMap`（`3`）+ `lightMap/aoMap`（`2`）已占 `9–10` 槽，`onBeforeCompile` 自定义 `uniform sampler2D` 必须控在 `<=5` 个，且严禁将已绑入 `map/normalMap/roughnessMap` 的贴图再绑一份自定义 `uPlaster*`（直接用内置 `#include <map_fragment>` 纹素或离线烘焙合并图集，提交前必跑 `blender45_uv2_lightmap_gi_and_flipbook.py audit-webgl2-samplers --path src/render`）。
>
> **跨仓排障纪律（2026-12-19 `MOBA-Like` R978–R987 & `FPS-LIke` R949 实证）**：① **禁伪 POM 替代真高度图**——缺乏独立 `Height/Displacement` 贴图时，用 `roughness * 0.56 + luma * 0.62` 伪造高度并在双正交网格采样同一 albedo，调 UV 频次 4 轮零增益，必须回 Blender 4.5 烘真位移高度图；② **砍重型 6-step POM 换离线 BSP + 零采样器世界空间贴花**——`MOBA-Like` R986 将 6 行水平顺丁砖改写为非周期多尺度不规则斜切 BSP 石板（OPTIX `8.65s`），移除 6-step POM 改单步微视差+零额外采样器世界空间磨损贴花，并将直线路缘 `38→20` 有机破损簇（`-76k tris`），5v5 实测 **`p95 22.7→17.0ms (-5.7ms)` / `81.3→84.7 FPS` / `max=21.5ms` / `0 spikes`**；③ **排查可读性预设误关建筑接触 AO**——`MOBA-Like` R986 查出 `clarityV2` 误将塔基结构接触影设成 `opacity: 0` 且跳过挂载，恢复 `opacity=0.88, renderOrder=8` 可立即消除建筑悬浮感；④ **禁植被法线矫枉过正**——为消硬黑影而把球形法线混至 `0.72`、抬高 AO 底限并关 `castShadow` 会立刻反转成塑料感，应锁哑光粗糙度（`0.82–0.94`）＋烘焙冠层内 AO＋`alphaTest=0.19` 甜点；⑤ **图层二分屏蔽隔离**——顽固圆斑/脏影严禁逐点猜删贴花，先按图层二分 `visible=false` 隔离再改源资产；⑥ **松散 `.gltf` 清零化**——运行时活跃道具统一转单文件 Draco6 GLB（`FPS-LIke` R949 清零活跃 `.gltf`：`33 文件→6 GLB`，`-27 HTTP 请求`）；⑦ **ACES + Bloom(1.18) 亚泛光 3D 体积 VFX 甜点**——`MOBA-Like` R987 实证拱脊刀光弧高 `0.24→0.42m`、2 层接地炭黑底烟托 4 层边缘光升烟、飞散碎屑由 `MeshBasicMaterial` 切受光切面 `MeshStandardMaterial` 且冲击点光锁定 **`PointLight=115.0`**（介于 R984 保守 `85.0` 与 R983 过曝 `340.0` 之间），可零泛光洗白保持帧均值亮度稳定（`80.04→80.41`），叠加 `0` 采样器塔/英雄微磨损与 `+160` 丛摄影测量草（`960→1,120`, `1 DC`）仍稳守 **`75.2 FPS / p95=17.6ms / 218 DC / 4.30M tris / 0 err`**（`meanAbsDiff=19.58–21.30`，`UNREVIEWED`）。
>
> **远景建筑、天际线 Lightmap 与高模扫描植被离线 `LOD1` 硬约束**：① `FPS-LIke` R929 实测证实，在 `13` 处全模 `modular_fort_01` 基础上再叠 `3` 处（即便关阴影与水洼反射）仍会将 RTX 5070 帧时从 `p95=16.8ms` 拉爆至 `33.3ms`；② `FPS-LIke` R930–R931 进一步证实，给远景天际线（`courtyard_skyline_v2`）挂 2 张未压缩 `2048×2048` PNG UV2 GI/AO（未开 Draco）且保留 `4` 层解析 AO（`skyCourseAO*skyBaseAO*skySoffitAO*ashlarMask`）与 UV2 AO 双乘时，即使关闭 `receiveShadow` 与开启 `puddleReflectSkip=true`，仍将帧时从 `58.5 FPS / p95=16.8ms`（`19/19 PASS`）压垮至 `52.1 FPS / p95=33.4ms`（`18/19 FAIL`）；远景天际线必须先清退解析 AO、光照贴图限 `512px` 并开 Draco；③ 远景塔墙扩量一律改走 [`blender45_modular_fort_lod_builder.py`](assets/tools/blender45_modular_fort_lod_builder.py)（`-64.9%` 三角面，保留 `TANGENT+UV0`），高模扫描树木远景一律改走 [`blender45_foliage_island_lod_builder.py`](assets/tools/blender45_foliage_island_lod_builder.py)（按 `leaf_mat_indices` 做连通叶岛抽稀放大，`-44%~-63%` 三角面且零误删树干，视觉剪影待实机盲审）；④ 本仓样板 R942（Pass 46）将前景桥墩/分水尖/挡墙翼从手写 `bmesh` 换装为 CC0 `modular_fort_01`（`8×tower_round + 4×thick_end`），OPTIX `2K` 烘焙由 `136.63s → 90.21s`（`-46s`），桥梁顶点骤降 **`-70%`**（`343,695 → 102,334`，`21.72 → 6.47 MB`），`bridge p50Luma` `77 → 98`，`4×1080p` WebGPU 实测 `59.6/61.2/50.6/54.9 FPS`（`23 DC`, `p95=20.2–30.1ms`；因盲评通道 `disposal=incomplete` / 超时，视觉得分标 **`UNREVIEWED`**）。

<a id="tone-mapping-calibration"></a>

## 5. 色调映射、第 9 批“雪线缝合怪”机理与离线像素门禁

**色调映射只决定高光滚落与色域映射规则，绝不能“直接换上 `AgX` 就以为更电影感”。** 第 9 批《雪线回波》之所以在 `5,783,263` 三角面、`100.2 FPS`、零报错、自动通关全绿的前提下被真人一眼判负，根源是两层物理退步同时叠加却未被工程指标捕获：

1. **资产年代与粗糙度响应断层（“缝合怪”成因）**：场景主体 80% 仍为平坦 `BoxGeometry`，却混入 2005 年代低模 `Rocketbox Military_Male_01`、Blender 硬粘的无贴图灰方块护肩／枪件、被放大到 `1.6 m` 的塑料质感探照灯，以及高精 Poly Haven 扫描岩壁；空手平民步态动捕强套双骨手腕 IK 后左肘外撇、枪身陷胸。高精局部件非但没有拉高总分，反而把相邻程序方块的廉价感衬托得更刺眼。
2. **线性空间环境底光越界碰上 `AgX` 宽趾部曲线（P5 抬灰机理）**：`AgXToneMapping` 为保护高光不死白，压缩了中高频对比度斜率并放宽了暗部趾部（Toe）。当场景同时开启高 `HemisphereLight`、高 `environmentIntensity` IBL 与柔化暗隙的 `N8AO halfRes` 时，线性暗部辐照度被垫高至非零常数底，经 `AgX` 与 sRGB OETF 映射后，同机位阴影黑电平 `P5` 从 **`18.31` 暴涨至 `49.92`**（`+31.61`），深暗像素（`Y < 40`）占比从 **`19.85%` 坍塌到 `2.62%`**，`RMS` 亮度对比度跌去 **`32.33%`**（`50.7 → 34.31`），平均饱和度腰斩 **`45.01%`**（`0.2984 → 0.1641`），整幅冷暖光影退化为灰白雾纱。

| 色调映射路线（Three.js `r186+` 精确常量） | 适用场景 | 典型误用与防发灰校准规则 |
|---|---|---|
| **`THREE.ACESFilmicToneMapping`**（`4`） | **3A 户外／战术／竞速默认基线**：强明暗反差、冷暖对撞强烈的日光赛道、工业中继站与夜景交战 | 配合太阳辐射峰 `Y_max ≈ 8..16` 与下半球锁黑（`P10 <= 0.05`）的真 `.hdr` IBL（如 `Star-Rush-Reborn` RTX 5070 实测 `peak_linear_y = 15.19..15.54`、下半球 `P10 <= 0.0032`，四机位 `P5 = 2..27 <= 28`、`P95 - P5 = 131..221`）；严禁为提亮暗景把环境底光硬抬到 `> 0.4` |
| **`THREE.NeutralToneMapping`**（`7`，即 Khronos PBR Neutral） | 需要精确还原贴图固有色、避免色相漂移与过饱和发灰的写实 PBR 资产审视（[Khronos 官方说明](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products)） | **严禁幻觉写成不存在的 `THREE.PBRNeutralToneMapping`（实测值为 `undefined`，会静默回退无色调映射）**；强逆光／爆炸高光滚落较陡，需配选择性 `emissive` Bloom |
| **`THREE.AgXToneMapping`**（`6`） | 高亮度色彩保持自然不偏色的极宽动态 HDR 管线 | **严禁配合高强度 `HemisphereLight`＋高 `environmentIntensity`＋全屏后乘 AO 直接套用**，宽趾部曲线会把暗部阴影黑电平抬灰（第 9 批实测 `P5: 18.31 → 49.92`、`RMS: 50.7 → 34.31`） |

**强制硬约束**：任何渲染后端、自定义 Shader、HDRI、AO 或 Tone Mapping 改动后，必须先跑 [`visual_pregate.py`](templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py) 与下方的离线异常像素预检脚本（完整门禁流程见 [02 视觉反负优化四道门](02-verification-and-playtesting.md#visual-anti-regression-gates)）。AI 没有眼睛，常把材质丢失的洋红（`#FF00FF`）、法线除零导致的 `NaN` 死黑块或未标定 Bloom 引发的全屏泛白放进交付物；以下 `numpy`/`Pillow` 自检脚本可在无头 CI 或提审前毫秒级阻断这四类事故：

```python
#!/usr/bin/env python3
"""Offline render sanity & quantile pre-gate: magenta, NaN black blocks, whiteout, and P5 gray lift."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image

def analyze_frame(rgb: np.ndarray, block: int = 8) -> dict[str, float]:
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    magenta = (rgb[..., 0] > 240) & (rgb[..., 1] < 20) & (rgb[..., 2] > 240)
    h, w, _ = rgb.shape
    bh, bw = h // block, w // block
    dead_blocks = 0.0
    if bh > 0 and bw > 0:
        zero_px = rgb[: bh * block, : bw * block].max(axis=-1) == 0.0
        dead_blocks = float(zero_px.reshape(bh, block, bw, block).all(axis=(1, 3)).mean() * 100.0)
    p5, p50, p95 = (float(np.percentile(lum, q)) for q in (5, 50, 95))
    return {
        "p5": round(p5, 2), "p50": round(p50, 2), "p95": round(p95, 2),
        "rms": round(float(lum.std()), 2),
        "magenta_pct": round(float(magenta.mean() * 100.0), 4),
        "dead_black_block_pct": round(dead_blocks, 3),
        "overexposed_pct": round(float((lum > 250.0).mean() * 100.0), 2),
    }

def evaluate_gate(cand_rgb: np.ndarray, base_rgb: np.ndarray | None = None) -> dict[str, object]:
    cand = analyze_frame(cand_rgb)
    reasons: list[str] = []
    if cand["magenta_pct"] > 0.05:
        reasons.append(f"missing_material_magenta: {cand['magenta_pct']}% > 0.05%")
    if cand["dead_black_block_pct"] > 1.0:
        reasons.append(f"nan_or_ssr_dead_black_blocks: {cand['dead_black_block_pct']}% > 1.0%")
    if cand["overexposed_pct"] > 18.0:
        reasons.append(f"fullscreen_overexposure_clip: {cand['overexposed_pct']}% > 18.0%")
    report: dict[str, object] = {"candidate": cand}
    if base_rgb is not None:
        base = analyze_frame(base_rgb)
        p5_lift = round(cand["p5"] - base["p5"], 2)
        rms_drop = round(((base["rms"] - cand["rms"]) / max(base["rms"], 1e-6)) * 100.0, 2)
        report["baseline"], report["deltas"] = base, {"p5_lift": p5_lift, "rms_drop_pct": rms_drop}
        if p5_lift > 15.0:
            reasons.append(f"p5_shadow_floor_gray_lift: +{p5_lift} > +15.0")
        if rms_drop > 20.0:
            reasons.append(f"rms_contrast_collapse: -{rms_drop}% > -20.0%")
    report["verdict"], report["reasons"] = ("FAIL" if reasons else "PASS"), reasons
    return report

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--baseline", type=Path)
    args = ap.parse_args()
    c_arr = np.asarray(Image.open(args.candidate).convert("RGB"), dtype=np.float32)
    b_arr = np.asarray(Image.open(args.baseline).convert("RGB"), dtype=np.float32) if args.baseline else None
    out = evaluate_gate(c_arr, b_arr)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["verdict"] == "PASS" else 1)
```

<a id="webgpu-vs-webgl2-ab"></a>

## 6. 先比较完整画面，再决定要不要隔离渲染后端

**留原管线，用同一批素材、灯光、输入和固定机位比较两套可交付配置。** 《雪线回波》第十批的 RTX 5070 三机位试验比较的是 WebGL2 原后处理与 Three r187 WebGPU 的 SSGI、TRAA、Bloom 组合。WebGPU 组合的 P95 为 10.2–10.3 ms，原组合为 10.3–13.0 ms；同一非作者在三组图左右互换后仍都偏好新组合，但原人物特写仍为 2/5。这回答「该试哪套画面」，不回答「API 本身省了多少」。若确需隔离后端，可用 r187 的 `forceWebGL` 尝试同一受支持的 TSL 图，固定格式与质量，记录实际后端和回退；图或效果不等价就标为管线比较。这次没有做同图换后端和整局验收。

**MRT 黑屏先验附件格式预算，不先减光效。** 同时查设备的 `maxColorAttachments` 和 `maxColorAttachmentBytesPerSample`。默认 32 bytes/sample 的实测配置放不进五个 RGBA16Float（40）；改成四个目标并把阈值 Bloom 移到合成后即跑通。反例：只将其中一张换成 RGBA8Unorm，存储少了，但两种格式的验证成本都是 8，五张仍是 40。可先保默认四目标的可移植路线；确需更多时，只有适配器支持才请求更高设备限制，并保留回退。

依据：[第十批本机固定机位记录](../../docs/collaboration/demo-trial-20261117.md#tenth-batch-ab-tests)（单次整套管线实测） · [r187 后端选项](https://github.com/mrdoob/three.js/blob/r187/src/renderers/webgpu/WebGPURenderer.js#L41-L70) · [WebGPU 限制](https://www.w3.org/TR/webgpu/#limits)及[格式成本](https://www.w3.org/TR/webgpu/#plain-color-formats)（一手规范）。

<a id="webgpu-tsl-production-lessons"></a>

## 7. 把 TSL 画面从三张测试图接进可玩场景

**目标：迁移后，转动镜头时光照仍贴在物体上，镜头边缘的反射消失时地面不会变黑。** 先保留旧管线作对照；在同一材质上固定灯光与几何，只转相机，检查主画面、法线缓冲和反射缓冲。再用同一段真实输入穿过室外干路面到室内湿地面：先关 SSR 保住底图，再单开 SSR，观察反射物移出屏幕时底图是否仍然成立。

1. **自定义法线先匹配空间。** Three r187 的 `normalNode` 结果会当作视图空间法线使用。世界空间三平面扰动应从几何法线 `normalWorldGeometry` 起算，然后转到视图空间并归一化；物体局部法线用 `transformNormalToView`。不要在 `normalNode` 内把已读取材质结果的 `normalWorld` 当几何输入。若材质开启 `vertexColors`，颜色节点结果还会乘几何顶点色。岩壁已靠顶点色压暗时，先去掉自定义颜色中重复的暗色乘数，再决定是否调灯。依据：[r187 法线构建](https://github.com/mrdoob/three.js/blob/r187/src/nodes/accessors/Normal.js#L70-L119)、[r187 材质颜色与法线入口](https://github.com/mrdoob/three.js/blob/r187/src/materials/nodes/NodeMaterial.js#L801-L906)。
2. **反射先保底，再扫镜头。** 保持底图与光照不变，先关 SSR，再只打开 SSR；沿相同路径转动或上下扫相机，查看可见的湿地面，不只挑一张静帧。反例：先把漫反射乘暗、再与 SSR 取最大值，射线没有贡献时底图仍被压黑。先用原底图加受材质控制的 SSR RGB，有环境回退时不要重复叠同一份环境高光；反射物接近采样边界时，逐渐降低反射贡献，再检查干湿材质是否仍有区分。不要用 `ssrPass.a` 充当通用命中权重：r187 在原始命中结果中写的是距离，随机路线的环境回退也可写非零值；内置命中边缘渐隐只在随机分支调用。需要测命中就单独输出遮罩。依据：[r187 SSR 命中、渐隐与回退](https://github.com/mrdoob/three.js/blob/r187/examples/jsm/tsl/display/SSRNode.js#L1198-L1249)、[官方 SSR 合成](https://github.com/mrdoob/three.js/blob/r187/examples/webgpu_postprocessing_ssr.html#L160-L175)。
3. **预热真实首用，而不是清点已分配对象。** 先记录每段交火第一次出现的玩家枪口焰、敌方投射物等效果；复用池与材质，再用该段实际相机、灯光、图层、渲染目标与 MRT 预热对应变体。挂在场景树上仍不够：r187 默认 `compileAsync` 走绘制列表，`visible=false` 的对象和被相机剔除的对象不入列。让代表对象在加载时有机会走同一渲染路径，恢复状态后，从新页面用相同输入重跑首战和后续首次交火；分开报预热耗时、首用长帧和稳态长帧，关掉截图再测。等待几个浏览器帧不能替代覆盖复查。依据：[r187 编译入口](https://github.com/mrdoob/three.js/blob/r187/src/renderers/common/Renderer.js#L947-L1056)、[绘制列表筛选](https://github.com/mrdoob/three.js/blob/r187/src/renderers/common/StandardDrawingPipeline.js#L169-L218)。
4. **资产和输入验真实动作。** 角色减面绑定后，用侧面及握持特写验掌位、枪托和落脚，连续看起停、蹲姿或换弹，而非只看背影；第一人称武器按实际最近视距单独判断。若 Windows 无头自动化必须使用 Pointer Lock 替身，结果只证明游戏对替身事件的响应；真实浏览器的锁定、退出和降级仍要独立验。粒子需要可变尺寸时，用实例化朝相机四边形替代原生点图元；MRT 格式和通道配对见[第 6 节](#webgpu-vs-webgl2-ab)。依据：[WebGPU 点图元光栅化](https://www.w3.org/TR/webgpu/#rasterization)。
5. **1P 视图臂材质槽显式拆分、逐像素重心 UV 烘焙与建筑体净空退让**：由全身网格裁切生成的第一人称手臂若保留单一共享材质槽，整副手套会被误染成外套灰蓝色且产生错乱高光；编译期应显式拆分为双材质槽（例如 `[VP_ParkaSleeve, VP_TacticalGloves]`），移除强加的指关节硬块贴片盒体，并将袖口橙色反光带由逐三角面二值着色改为**逐像素重心坐标 UV 栅格化**以消除近距锯齿。同步地，户外地貌巨岩与随机散点碰撞体必须把避难舱、机房掩体等建筑占地列入显式排除区间，防止岩石模型与隐形碰撞盒切入室内堵死通行。

**已用在哪里**：[《雪线回波》第 11 批](../../docs/collaboration/demo-trial-20261117.md#eleventh-batch-webgpu-remake)把管线和绑定角色接进独立可玩副本，静帧盲评两胜两平，却没检出用户实玩指出的错误握姿、随俯仰移动的反射截断和卡顿。[第 12 批](../../docs/collaboration/demo-trial-20261117.md#twelfth-batch-aaa-gates)加入俯仰扫线、不同姿态的握持和脚底检查，并覆盖后段战区的效果预热。复测记录显示俯仰扫线过关，关截图跑到第 3 阶段的稳态战斗未记录到超过 50 ms 的长帧。不能把这些结果归给单一手段，也还未验证第 4 阶段撤离结算、真人操控或其他硬件，不据此替换原默认。

<a id="three-r187-webgpu-template"></a>
<a id="aaa-webgpu-physical-pbr-baseline"></a>

## 8. 3A 级 WebGPU / Three.js `r186+` 七大支柱 Physical PBR 统一渲染基线

**✅ 新建或重构写实／高质感 Web3D 游戏统一对齐以下七大支柱 Physical PBR 基线（`three@0.186+` `WebGPURenderer` + TSL `RenderPipeline`），严禁把「有阴影＋开了 Bloom」的纯色几何白盒冒充 3A 管线。** 下表整合 Three.js `r180–r187` 源码契约、[Nano Banana 3A 资产管线](assets/nano-banana-3a-pipeline.md)以及三大案例仓（`Star-Rush-Reborn` RTX 5070 实机与 `MOBA-Like` 双后端实测）的一手参数边界：

| 渲染支柱 | 推荐 API 与推荐起手区间（`three@0.186+`） | 硬红线与实证踩坑反例 |
|---|---|---|
| **1. PMREM IBL 环境光** | `HDRLoader`（`r180+` 替代 `RGBELoader`）读 `.hdr` → `await renderer.init()` 后同步调 `pmrem.fromEquirectangular(hdrTex)`，立即 `.dispose()` 原始贴图与生成器；太阳辐射峰 `Y_max ≈ 8..16`、下半球 `P10 <= 0.05` | **严禁拿 8 位 PNG/JPG 直喂 `PMREMGenerator`**（高光被钳死在 `<= 1.0`，清漆车身与金属枪身瞬间死灰，触发 [§13 反玩具 `<= 4.0` 红线](#anti-toy-blind-eval-and-render-gate)）；`MOBA-Like` 实测 SwiftShader 软件 WebGL2 下全局 `scene.environment` 会对 `100%` 哑光地面跑 16-tap CubeUV（5 次冷启烟雾慢 `+50–60 s` 且 `P5` 抬灰 `+4.43`），软件 CI 回退档应改为仅英雄／建筑／金属材质按需绑定 `material.envMap`（`envMapIntensity = 0.30..0.65`） |
| **2. ACES Filmic 色调映射** | 户外／战术／竞速默认 `THREE.ACESFilmicToneMapping`（`4`，`toneMappingExposure = 0.95..1.10`）；严苛固有色审视用 `THREE.NeutralToneMapping`（`7`）；技能预警圈与世界空间准星强制 `material.toneMapped = false` | 实机截图须满足暗部黑电平 `sRGB P5 <= 28`、动态跨度 `P95 - P5 >= 110`；严禁误写 `THREE.PBRNeutralToneMapping`（`undefined`）或未压低半球底光就盲套 `AgXToneMapping` |
| **3. 间接光专属 SSAO / GTAO** | 单采样不透明预通道 `prePass` 输出 `normalView` + `depth` → `ao(depth, normal, camera)`（`resolutionScale = 0.5`，世界半径 `radius = 0.25..0.6 m`）→ **`rtt(denoise(...))` 离屏物化一次** → `scenePass.contextNode = builtinAOContext(aoRtt.sample(screenUV).r)` | **严禁把屏幕 AO 直接乘在最终已受光 `sceneColor` 上**（会把太阳直射高光面一并抹黑成煤灰圈）；`DenoiseNode` 属 `TempNode`（无 `.sample()` 方法，若直连 `denoised.r` 会在主场景每个过绘制片元内重复执行 17-tap 双边核），须经 `rtt()` 物化为单次离屏纹理；传 `MRT normalView` 约 `52` 次采样／像素，传 `normalNode = null` 则飙至 `~188` 次／像素 |
| **4. 软阴影与分级 CSM** | `renderer.shadowMap.type = THREE.PCFShadowMap`（`r186+` 原生内置 5 点 Vogel 圆盘＋逐像素 IGN 旋转＋4-tap 硬件 PCF＝等效 `20` tap 软阴影，由 `shadow.radius = 1.5..2.5` 控制）；`> 40 m` 场地挂 `CSMShadowNode`（`cascades: 3`，`mode: 'practical'`，`maxFar: 140..180`，`fade: true`） | **`THREE.PCFSoftShadowMap` 自 `r186` 起已正式弃用**；`CSMShadowNode` 仅限 `WebGPURenderer`（`WebGLRenderer` 回退档须切 `CSM`），且须配 `bias = -0.0005`、`normalBias = 0.02 m` 防自阴影摩尔纹与脚底浮空（Peter-Panning） |
| **5. 选择性泛光与大气散射** | 主通道 `scenePass.setMRT(mrt({ output, emissive }))`（`2 × rgba16float = 16 B/sample <= 32 B/sample` 默认上限）→ `bloom(scenePass.getTextureNode('emissive'), 0.35, 0.4, 0.0)`；天空用 Preetham `SkyMesh` 锁同一归一化太阳向量，远景挂 `scene.fogNode = fog(horizonColor, exponentialHeightFogFactor(density, height))` | **严禁对全屏 `output` 跑低阈值（`< 0.8`）泛光**（亮色水泥路面与 HUD 瞬间泛白）；`SkyMesh.sunPosition`、`DirectionalLight.position` 与程序 IBL 太阳方位余弦夹角必须 `>= 0.98`，高度指数雾只退晕远景中低空，不得把近景暗部 `P5` 垫高成白雾 |
| **6. GPU Instancing 与合批** | 同网格重复 `>= 8` 件（树木、护栏、弹壳、朝相机软粒子四边形）强制用 `THREE.InstancedMesh`（或 TSL `instancedArray` 计算裁剪）；共享图集／材质的异构模块化建筑／岩石（`10..200` 种）装入 `THREE.BatchedMesh`（`perObjectFrustumCulled = true`） | 桌面单帧 Draw Calls 预算 `<= 150`（移动端 `<= 100`）；严禁用数百个独立 `new THREE.Mesh()` 逐棵摆树或逐块拼墙 |
| **7. KTX2 双轨与 Physical PBR** | `baseColor`/`emissive` 走 `ETC1S + SRGBColorSpace`；`normal` 与 `ORM (R=AO, G=Roughness, B=Metalness)` 强制走 `UASTC + Zstd + LinearSRGBColorSpace`；几何体复用同一 `BufferAttribute` 零拷贝挂载 `uv1`（`g.setAttribute('uv1', g.attributes.uv)`）；仅主角车漆／武器机匣／湿水洼升 `MeshPhysicalNodeMaterial`（`clearcoat` / `ior` / `anisotropy`） | **法线贴图严禁走有损 `VP8` WebP 或 `ETC1S`**（`Star-Rush-Reborn` 实测有损 VP8 `quality=88` 的 4:2:0 色度下采样令玄武岩法线 `5.81%` 纹素偏离单位模长，切无损 `VP8L`／`UASTC` 后降至 `0.0000`）；哑光大地形保持 `MeshStandardNodeMaterial`，避免全场景无差别开 Clearcoat 双层镜面 |

### 大模型在 `three@0.180–0.187` 最常写错的六类过时／幻觉 API

1. **幻觉常量 `THREE.PBRNeutralToneMapping`（实为 `undefined`）**：Three.js 真实导出名为 **`THREE.NeutralToneMapping`（`7`）** 与 **`THREE.ACESFilmicToneMapping`（`4`）**，写错属性名会导致 `renderer.toneMapping = undefined` 静默失灵。
2. **`FXAA` 误跑在线性 HDR 空间**：`THREE.RenderPipeline`（`r183+` 替代 `PostProcessing` 与 `EffectComposer`）默认 `outputColorTransform = true`，会在 `outputNode` **之后**才执行色调映射与 sRGB 转换；接 `fxaa()` 时必须显式设 **`pipeline.outputColorTransform = false`** 并包裹 **`fxaa(renderOutput(hdrColor))`**，否则高光边缘抗锯齿失效且泛光火萤扩散。
3. **已弃用的异步预过滤与纹理解码入口**：`r180+` 已将 `RGBELoader` 更名为 **`HDRLoader`**，并弃用 `KTX2Loader.detectSupportAsync()`；`r181+` 弃用 `pmrem.fromEquirectangularAsync()`／`fromSceneAsync()`——统一在 **`await renderer.init()` 之后**调用同步方法。
4. **已弃用的软阴影与雾函数**：`r186` 弃用 `THREE.PCFSoftShadowMap`（合并入 Vogel 20-tap **`THREE.PCFShadowMap`**）及 `GTAONode.distanceExponent`；`r172+` 弃用 `densityFog()`／`rangeFog()`，统一改写为 **`fog(color, densityFogFactor(d))`** 或 **`fog(color, exponentialHeightFogFactor(d, h))`**。
5. **链式后处理与旧内置变量移除**：`#29187` 移除 `scenePassColor.fxaa()` 链式写法，统一从 `three/addons/tsl/display/` 导入纯函数 `ao()`、`denoise()`、`bloom()`、`fxaa()`；`THREE.Clock` 改用 **`THREE.Timer`**（非活跃标签页兼容按需调 `timer.connect(document)`）。
6. **漏绑 `uv1` 致 `aoMap` 静默失效**：Three.js 标准与节点 PBR 材质默认在 `uv` 采样 `roughnessMap`/`metalnessMap`，而在 **`uv1`** 采样 `aoMap`；单张 `ORM` 贴图若未执行 `geometry.setAttribute('uv1', geometry.attributes.uv)`，腔体环境光遮蔽会静默归零或读错坐标。

### 可直接接入项目的 `three@0.186+` 七大支柱 Physical PBR 生产骨架

以下模块已在 Node 22 + `three@0.186.1`（`three/webgpu`、`three/tsl` 与 `three/addons`）下完成真实符号导入、节点图构造、`BatchedMesh` 几何打包与 `uv1` 零拷贝绑定校验（完整浏览器 WebGPU 设备初始化与真机帧率需在目标硬件浏览器独立实测，离线阶段标为「未验证」），同时严格守住 W3C 默认 `<= 32 B/sample` MRT 附件预算（`prePass` `8 B/sample`，`scenePass` `16 B/sample`）：

```js
import * as THREE from 'three/webgpu';
import {
  pass, mrt, output, emissive, normalView, renderOutput, rtt,
  builtinAOContext, screenUV, fog, exponentialHeightFogFactor, color
} from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { denoise } from 'three/addons/tsl/display/DenoiseNode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { SkyMesh } from 'three/addons/objects/SkyMesh.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

/** 零额外顶点缓冲绑定单张线性 ORM (R=AO->uv1, G=Roughness->uv, B=Metalness->uv) */
export function bindZeroCopyOrmAndPhysicalMaterial(root, { allowClearcoat = false } = {}) {
  root.traverse((obj) => {
    if (!obj.isMesh || !obj.geometry) return;
    const uvAttr = obj.geometry.getAttribute('uv');
    if (uvAttr && !obj.geometry.getAttribute('uv1')) {
      obj.geometry.setAttribute('uv1', uvAttr);
    }
    obj.castShadow = true;
    obj.receiveShadow = true;
    if (allowClearcoat && obj.userData.heroClearcoat === true && obj.material) {
      const src = obj.material;
      obj.material = new THREE.MeshPhysicalNodeMaterial({
        map: src.map ?? null,
        normalMap: src.normalMap ?? null,
        roughnessMap: src.roughnessMap ?? null,
        metalnessMap: src.metalnessMap ?? null,
        aoMap: src.aoMap ?? src.roughnessMap ?? null,
        aoMapIntensity: 0.85,
        roughness: src.roughness ?? 0.35,
        metalness: src.metalness ?? 0.8,
        clearcoat: 0.9,
        clearcoatRoughness: 0.12,
      });
    }
  });
}

/** 将共享材质图集的异构静态模块件（建筑立面/护栏/岩块）合并为单次 Multi-Draw BatchedMesh */
export function packStaticModularKitToBatchedMesh(geometries, placements, sharedMaterial) {
  let maxVerts = 0;
  let maxIndices = 0;
  for (const g of geometries) {
    const uvAttr = g.getAttribute('uv');
    if (uvAttr && !g.getAttribute('uv1')) g.setAttribute('uv1', uvAttr);
    maxVerts += g.attributes.position.count;
    maxIndices += g.index ? g.index.count : g.attributes.position.count;
  }
  const batched = new THREE.BatchedMesh(placements.length, maxVerts, maxIndices, sharedMaterial);
  batched.perObjectFrustumCulled = true;
  batched.sortObjects = true;
  batched.castShadow = true;
  batched.receiveShadow = true;

  const geomIds = geometries.map((g) => batched.addGeometry(g));
  const mat4 = new THREE.Matrix4();
  for (const item of placements) {
    const instId = batched.addInstance(geomIds[item.geometryIndex]);
    mat4.compose(item.position, item.quaternion, item.scale);
    batched.setMatrixAt(instId, mat4);
  }
  return batched;
}

/** 构建对齐 3A 七大支柱的 WebGPU Physical PBR 舞台 */
export async function createAaaPhysicalPbrStage(canvas, scene, camera, opts = {}) {
  const {
    hdrUrl = '/assets/env/coast_golden_2k.hdr',
    basisPath = '/basis/',
    sunDirection = new THREE.Vector3(0.52, 0.42, -0.74).normalize(),
    isSoftwareFallback = false,
    arenaMaxFar = 160,
  } = opts;

  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap; // r186+ 20-tap Vogel + IGN 软阴影
  await renderer.init();

  // 1. KTX2 (UASTC/ETC1S) + Meshopt 引擎无关资产加载链
  const ktx2 = new KTX2Loader().setTranscoderPath(basisPath).detectSupport(renderer);
  const gltfLoader = new GLTFLoader().setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);

  // 2. 大气瑞利/米氏散射天空盒 + 高度指数退晕雾（与主太阳光严格同向）
  const sky = new SkyMesh();
  sky.scale.setScalar(10000);
  sky.turbidity.value = 2.2;
  sky.rayleigh.value = 1.15;
  sky.mieCoefficient.value = 0.0045;
  sky.mieDirectionalG.value = 0.82;
  sky.sunPosition.value.copy(sunDirection);
  scene.add(sky);
  scene.fogNode = fog(color(0x9bb2c9), exponentialHeightFogFactor(0.0018, 22.0));

  // 3. 真浮点 HDR -> PMREM GGX VNDF 预过滤 IBL（软件渲染回退档禁挂全局重度 CubeUV）
  const pmrem = new THREE.PMREMGenerator(renderer);
  const hdrTex = await new HDRLoader().loadAsync(hdrUrl);
  const envRT = pmrem.fromEquirectangular(hdrTex);
  hdrTex.dispose();
  pmrem.dispose();
  if (!isSoftwareFallback) {
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.65;
  }

  // 4. 主太阳光 + 3 级 Practical CSM 级联软阴影
  const sunLight = new THREE.DirectionalLight(0xfff1dc, 3.2);
  sunLight.position.copy(sunDirection).multiplyScalar(120);
  sunLight.castShadow = true;
  sunLight.shadow.mapSize.set(2048, 2048);
  sunLight.shadow.radius = 2.0;
  sunLight.shadow.bias = -0.0005;
  sunLight.shadow.normalBias = 0.02;
  const csm = new CSMShadowNode(sunLight, { cascades: 3, maxFar: arenaMaxFar, mode: 'practical' });
  csm.fade = true;
  sunLight.shadow.shadowNode = csm;
  scene.add(sunLight);

  // 5. RenderPipeline: 半分辨率 GTAO 仅作用于间接光 + 单遍 Emissive 选择性泛光 + 显示域 FXAA
  const pipeline = new THREE.RenderPipeline(renderer);
  pipeline.outputColorTransform = false; // 必须先 renderOutput 到 sRGB 再跑 FXAA

  const scenePass = pass(scene, camera);
  scenePass.setMRT(mrt({ output, emissive })); // 2 x rgba16float = 16 B/sample <= 32 B

  let aoRtt = null;
  if (!isSoftwareFallback) {
    const prePass = pass(scene, camera, { samples: 0 });
    prePass.transparent = false;
    prePass.setMRT(mrt({ output: normalView })); // 1 x rgba16float = 8 B/sample
    const preDepth = prePass.getTextureNode('depth');
    const preNormal = prePass.getTextureNode();
    const aoPass = ao(preDepth, preNormal, camera);
    aoPass.resolutionScale = 0.5;
    aoPass.radius.value = 0.4;
    // DenoiseNode 为 TempNode，必须经 rtt() 离屏物化一次，避免在主场景过绘制片元内重复跑 17-tap 核
    aoRtt = rtt(denoise(aoPass.getTextureNode(), preDepth, preNormal, camera));
    scenePass.contextNode = builtinAOContext(aoRtt.sample(screenUV).r);
  }

  const hdrLit = scenePass.getTextureNode('output');
  const selectiveBloom = bloom(scenePass.getTextureNode('emissive'), 0.35, 0.4, 0.0);
  pipeline.outputNode = fxaa(renderOutput(hdrLit.add(selectiveBloom)));

  const timer = new THREE.Timer();
  timer.connect(document);
  renderer.setAnimationLoop((timestamp) => {
    timer.update(timestamp);
    const dt = Math.min(timer.getDelta(), 0.05);
    scene.userData.onTick?.(dt);
    pipeline.render();
  });

  return {
    renderer,
    pipeline,
    gltfLoader,
    ktx2,
    sunLight,
    csm,
    envTexture: envRT.texture,
    dispose() {
      renderer.setAnimationLoop(null);
      timer.dispose();
      aoRtt?.dispose();
      csm.dispose();
      ktx2.dispose();
      envRT.dispose();
      pipeline.dispose();
      renderer.dispose();
    },
  };
}
```

**依据**：[Three.js 官方 Migration Guide（r171–r186，2026-12-04 更新）](https://github.com/mrdoob/three.js/wiki/Migration-Guide)、[`CSMShadowNode` 文档](https://threejs.org/docs/pages/CSMShadowNode.html)、[`GTAONode` 源码契约](https://threejs.org/docs/pages/GTAONode.html)、[`RenderPipeline` 后处理架构指南](https://threejsresources.com/webgpu/post-processing)、[Khronos PBR Neutral 规范](https://www.khronos.org/news/press/khronos-pbr-neutral-tone-mapper-released-for-true-to-life-color-rendering-of-3d-products) 及 `three@0.186.1` 发行包源码与 `Star-Rush-Reborn`（RTX 5070 `92.25 FPS`）／`MOBA-Like` 双端实证；核实截至 2026-12-10。

<a id="ai-technical-art-shaders"></a>

## 9. 单人程序的 AI 技术美术：信号包络、TSL 战斗着色器与贴花隔离

**✅ 给 AI 下达特效与 Shader 需求时，禁止写“更有打击感／更炫酷”，必须写成受时间包络、屏幕空间导数（`fwidth`）与色调映射豁免约束的数学函数。** 没有美术人员时，AI 生成的战斗 VFX 最常犯三类错误：① 用线性透明度渐变画半透明大圆盘，既糊又吞掉地面与角色轮廓；② 在复杂森林地表铺满高频噪点，同时又让技能预警圈走场景 `AgX`/`ACES` 色调映射，高光滚落把红蓝技能圈压成死灰；③ 用无过滤的体积贴花把地面 AoE 印到角色裤腿、第一人称枪管或薄墙背面。

### 视觉直觉到确定性数学包络的翻译表

| 战斗视觉阶段 | 直观体验目标 | AI 可精确实现的数学包络（归一化或真实秒 $t$） | 案例实证锚点 |
|---|---|---|---|
| **施法前摇预警（Windup）** | 危险边界第一帧即锁死真实判定半径，内部波前随蓄力加速逼近外圈 | 外环固定在 $r = 1$；内部填充半径 $r_{\text{fill}}(p) = p^2(3 - 2p)$（$p \in [0,1]$），命中帧恰好推满外环 | `MOBA-Like` Veyra R 预警圈需区分「持续毒潭」与「倒计时爆发」（[02 盲看预警试验](02-verification-and-playtesting.md#handling-regression)） |
| **受击／开火瞬态冲击（Impulse）** | 极快起音（6–8 ms）抓眼球，随后指数平滑回落，无机械折返尖角 | $I(t) = (1 - e^{-t / \tau_{\text{atk}}}) \cdot e^{-t / \tau_{\text{dec}}}$（典型 $\tau_{\text{atk}} = 0.006\text{ s}$，$\tau_{\text{dec}} = 0.085\text{ s}$） | `FPS-Like` 枪口后坐恢复包络（[`render/weapon.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/render/weapon.ts#L45-L53)） |
| **锐利抗锯齿 SDF 边界** | 俯视远景不断线、贴脸近看无马赛克，同时兼容浅色石路与深色草地 | 屏幕导数宽度 $w = \max(\text{fwidth}(d), \epsilon)$，`1 - smoothstep(0, w, abs(d) - thickness)`；外衬深暗描边、内嵌高亮边 | `MOBA-Like` 双极性弹体遮罩（[`render/effects.ts` `lancetMask`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/effects.ts#L10-L38)） |
| **角色受击闪白（Rim Flash）** | 保留角色内部体积明暗，不糊成纯白剪影纸片 | 视图空间菲涅尔边缘 $F = (1 - \text{clamp}(\mathbf{N}_{\text{view}} \cdot \mathbf{V}_{\text{view}}, 0, 1))^{2.8}$，中心仅叠 $0.35 I(t)$、边缘叠 $1.2 I(t)$ | 兼容蒙皮网格且无需额外描边 Pass |
| **阵亡退场消融（Dissolve）** | 尸体退出碰撞后干净退场，边缘带窄灼烧带，无半透明排序闪烁 | 3D 位置哈希噪声 $n(\mathbf{x}) \in [0,1)$ 与阈值 $u \in [0,1]$ 比较；窄带 $n \in [u - 0.05, u]$ 叠加自发光 | 配合 `alphaTest` 或短尾停清理（[`brief.md` `minionDied`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/docs/brief.md)） |

### 地表“安静材质族”与后处理色调映射下的玩法提示保护

`MOBA-Like` 在引入森林走道（`forest-lane-v1`）初期曾遭遇**复杂地表吞没技能指示器**的典型可读性退化：一旦地面贴图含高频黑白碎石噪点，且全屏 Bloom 扫过亮色石板，半透明预警圈立刻糊进背景。经 [`B-MOBA-QUIET-PAIR-20261112`](../../docs/collaboration/local-jobs/B-MOBA-QUIET-PAIR-20261112.md) 实测确立三条硬隔离防线：

1. **地表低频化与漫反射明度封顶**：可行走主路（[`quiet-family.ts` `createLaneSurfaceTexture`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/quiet-family.ts#L20-L50)）禁用逐像素高频噪点，改用低频大块磨损石灰岩色板（主底色 `#c8bf98`，明度上限封顶在 sRGB `~0.82`，粗糙度 `>= 0.85`），并把立体地形起伏严格限制在模拟可行走带 `|z| <= 9 m`（`WALKABLE_HALF_DEPTH = 9`）之外。
2. **玩法指示器豁免色调映射（`toneMapped: false`）＋双极性轮廓**：`AgX` 与 `ACESFilmic` 会把高饱和纯色高光向白色或中灰压缩。所有技能范围圈、弹道侧翼与瞄准线必须显式设置 **`material.toneMapped = false`**、**`depthWrite = false`**，并在外沿同时绘制窄暗边（在浅灰石路上分离）与高亮内环（在深绿林地上分离）。
3. **泛光按图层白名单隔离**：如 [`selective-bloom.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/selective-bloom.ts#L9-L36) 所示，仅将防御塔能量核心等发光体挂入 `CRYSTAL_BLOOM_LAYER = 1` 单独提取辉光，绝不对图层 `0` 的地表与角色跑低阈值全屏 Bright-Pass。

### Three.js `r187` TSL 完整战斗着色器与贴花接收层隔离实现

以下代码已在 `three@0.187.0` 严格模式下通过类型与节点图构建验证，涵盖**双极性抗锯齿扇形／圆环预警**、**受击 Fresnel 脉冲消融**与**防爬腿贴花池**：

```ts
import * as THREE from 'three/webgpu';
import {
  Fn, uv, uniform, color, float, vec2, vec3,
  length, dot, max, clamp, oneMinus, pow, smoothstep, mix, fwidth,
  normalView, positionViewDirection, positionWorld, sin
} from 'three/tsl';
import { DecalGeometry } from 'three/examples/jsm/geometries/DecalGeometry.js';

/** 1. 双极性抗锯齿 SDF 扇形/圆环预警材质（豁免 AgX/ACES 压灰，兼顾浅色石路与深色林地） */
export function createSkillTelegraphMaterial(teamHex = 0xf45b67) {
  const uProgress = uniform(0.0);                   // [0, 1] 施法前摇进度
  const uCosHalfAngle = uniform(Math.cos(Math.PI)); // 默认整圆；60° 锥形传 Math.cos(Math.PI / 6)
  const uTeamColor = uniform(color(teamHex));
  const uDarkBacking = uniform(color(0x14080c));

  const material = new THREE.MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  material.toneMapped = false; // 核心防线：防止场景色调映射把高饱和警戒色压灰

  material.colorNode = Fn(() => {
    const p = uv().mul(2.0).sub(1.0);
    const r = length(p);
    const aaR = max(fwidth(r), float(0.006));
    const outerDark = smoothstep(float(0.93), float(0.96), r);
    const innerBright = smoothstep(float(0.89), float(0.92), r)
      .mul(oneMinus(smoothstep(float(0.95), float(0.98), r)));
    const eased = uProgress.mul(uProgress).mul(float(3.0).sub(uProgress.mul(2.0)));
    const sweepFront = smoothstep(eased.sub(0.035), eased, r)
      .mul(oneMinus(smoothstep(eased, eased.add(aaR), r))).mul(0.85);
    const brightWeight = clamp(innerBright.add(sweepFront), 0.0, 1.0);
    return mix(
      mix(uTeamColor, uDarkBacking, outerDark.mul(0.78)),
      mix(uTeamColor, vec3(1.0, 0.96, 0.92), 0.55),
      brightWeight
    );
  })();

  material.opacityNode = Fn(() => {
    const p = uv().mul(2.0).sub(1.0);
    const r = length(p);
    const cosTheta = dot(p.div(max(r, float(1e-5))), vec2(0.0, 1.0));
    const aaR = max(fwidth(r), float(0.006));
    const aaA = max(fwidth(cosTheta), float(0.008));
    const mask = oneMinus(smoothstep(float(1.0).sub(aaR), float(1.0), r))
      .mul(smoothstep(uCosHalfAngle.sub(aaA), uCosHalfAngle.add(aaA), cosTheta));
    const eased = uProgress.mul(uProgress).mul(float(3.0).sub(uProgress.mul(2.0)));
    const rimAlpha = smoothstep(float(0.89), float(0.93), r).mul(0.80);
    const fillAlpha = float(0.14).add(oneMinus(smoothstep(eased.sub(aaR), eased.add(aaR), r)).mul(0.30));
    return mask.mul(clamp(max(rimAlpha, fillAlpha), 0.0, 0.94));
  })();

  return {
    material,
    setProgress: (p: number) => { uProgress.value = Math.max(0, Math.min(1, p)); },
    setHalfAngleRad: (rad: number) => { uCosHalfAngle.value = Math.cos(Math.max(0.05, Math.min(Math.PI, rad))); },
  };
}

/** 2. 角色受击 Fresnel 边缘冲击闪白 + 阵亡世界坐标噪声消融 */
export function createHitFlashDissolveMaterial(baseHex = 0x4b5d6b) {
  const uHitAgeSec = uniform(99.0); // 受击瞬间置 0，每帧累加 dt
  const uDissolve = uniform(0.0);   // [0, 1] 消融阈值
  const material = new THREE.MeshStandardNodeMaterial({ color: baseHex, roughness: 0.72, transparent: true });

  material.emissiveNode = Fn(() => {
    const t = max(uHitAgeSec, float(0.0));
    const impulse = clamp(
      float(1.0).sub(pow(float(2.7182818), t.negate().div(0.008)))
        .mul(pow(float(2.7182818), t.negate().div(0.095))),
      0.0, 1.0
    );
    const fresnel = pow(oneMinus(clamp(dot(normalView, positionViewDirection), 0.0, 1.0)), float(2.8));
    const n = sin(dot(positionWorld, vec3(12.9898, 78.233, 37.719))).mul(43758.5453);
    const noise01 = n.sub(n.floor());
    const burn = smoothstep(uDissolve.sub(0.06), uDissolve, noise01)
      .mul(oneMinus(smoothstep(uDissolve, uDissolve.add(0.015), noise01)));
    return vec3(1.0, 0.95, 0.88).mul(float(0.35).add(fresnel.mul(0.85)).mul(impulse).mul(2.2))
      .add(vec3(1.0, 0.42, 0.15).mul(burn.mul(3.0)));
  })();

  material.opacityNode = Fn(() => {
    const n = sin(dot(positionWorld, vec3(12.9898, 78.233, 37.719))).mul(43758.5453);
    return smoothstep(uDissolve, uDissolve.add(0.02), n.sub(n.floor()));
  })();
  return { material, uHitAgeSec, uDissolve };
}

/** 3. 投射贴花接收白名单与薄墙深度守卫（防技能圈爬角色裤腿、1P 枪身或穿透薄隔墙背面） */
export function projectIsolatedDecal(
  hitMesh: THREE.Object3D, hitPoint: THREE.Vector3, hitNormal: THREE.Vector3,
  projectorDir: THREE.Vector3, width: number, material: THREE.Material
): THREE.Mesh | null {
  if (!(hitMesh instanceof THREE.Mesh) || hitMesh.userData.decalReceiver !== true) return null;
  if (hitNormal.dot(projectorDir) > -0.35) return null; // 拒绝大掠射角竖向拉丝
  const rot = new THREE.Euler().setFromQuaternion(
    new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), hitNormal)
  );
  // 深度严格卡在 <=0.05 m：本仓实测 0.20 m 投影盒会包进相邻薄墙反向平面（见 B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115）
  return new THREE.Mesh(new DecalGeometry(hitMesh, hitPoint, rot, new THREE.Vector3(width, width, 0.05)), material);
}
```

> **跨引擎等价核心片段（Unity URP ／ Godot 4）**：同一套 SDF＋`fwidth` 扇形预警与接收层隔离可直接迁往原生引擎——
> - **Unity URP HLSL**（Unlit Pass，关闭 Tonemapping 影响可走 UI/Overlay Camera 或 HDR 倍增前裁剪；Decal Projector 用 **`Rendering Layer Mask`** 仅勾选静态地面层，角色 SkinnedMeshRenderer 取消该 bit）：
>   `float2 p = IN.uv * 2.0 - 1.0; float r = length(p); float aa = max(fwidth(r), 0.006); float cosA = dot(p / max(r, 1e-5), float2(0, 1)); float mask = (1.0 - smoothstep(1.0 - aa, 1.0, r)) * smoothstep(_CosHalf - aa, _CosHalf + aa, cosA);`
> - **Godot 4 `shader_type spatial`**：声明 `render_mode unshaded, cull_disabled, depth_draw_never;`（`unshaded` 自动绕过场景光照，若开全屏 AgX/ACES 需控制发光幅值在 `[0, 1]` 线性域内）；贴花节点 `Decal` 将 **`cull_mask`** 设为仅匹配地面 `VisualInstance3D.layers`（例如 Layer 2），角色与武器留在 Layer 1，即可零代码杜绝贴花爬裤腿。

依据：[`B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115`](../../docs/collaboration/local-jobs/B-CORE-PROJECTED-DECAL-RECEIVER-SOURCES-20261115.md)（Three `DecalGeometry` 与 Babylon `decalBuilder` 接收裁剪核查）· [`MOBA-Like` `effects.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/effects.ts) · [`selective-bloom.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/selective-bloom.ts)（2026-12-08 核实）。

<a id="gltfpack-ktx2-asset-pipeline"></a>

## 10. 离线资产构建配方：Meshopt 几何量化与 KTX2 色彩空间防反转

**✅ 漫反射／自发光走 `ETC1S + sRGB`，法线／金属粗糙度走 `UASTC + Linear + Zstd`；严禁对整包贴图无脑跑同一条压缩命令。** AI 编写资产构建脚本时最常踩两个隐蔽大坑：① 把切线空间法线贴图错标为 `sRGB` 或压成低码率 `ETC1S`，导致伽马非线性扭曲单位法线长度、表面高光碎裂成马赛克；② 看到教程有 `toktx --normal_mode` 就直接套进标准 glTF 管线——该参数会把法线 `XY` 重排进 `RGB + Alpha` 双通道并丢弃 `Z`，而 Three.js 标准 `MeshStandardMaterial` / `MeshStandardNodeMaterial` 默认读取三通道 `RGB` 法线而不做双通道 `Z` 重建，上屏瞬间整面受光塌陷。

| 贴图语义槽位 | KTX2 编码格式 | 传输函数（OETF） | 压缩比／显存收益与必守防反转红线 |
|---|---|---|---|
| `baseColorTexture` / `emissiveTexture` | **BasisLZ / `ETC1S`**（近景英雄主角特写可升 `UASTC`） | **`sRGB`** | 磁盘体积小、GPU 实时转码 BC1/ETC2；漏标 `sRGB` 会令上屏固有色整体发白泛灰 |
| `normalTexture` | **`UASTC`（Level 2–4）+ Zstd（`18`）**（散图过渡期仅准用**无损 `VP8L` WebP / PNG**） | **`Linear`** | GPU 转码 BC7/ASTC 4×4；**标准 glTF 禁用 `--normal_mode` 且严禁有损 `VP8` WebP**（4:2:0 色度下采样实测破坏 `5.81%` 单位法线模长），统一 OpenGL `+Y` 朝上约定（DirectX `-Y` 须先翻转绿通道 G） |
| `metallicRoughnessTexture` / `occlusionTexture` | **`UASTC` + Zstd**（低频纯色块才试 `ETC1S`） | **`Linear`** | 物理标量通道（R=AO 读 `uv1`、G=Roughness 读 `uv`、B=Metalness 读 `uv`），几何体须零拷贝别名绑定 `uv1 = uv`；错标 `sRGB` 会将 `0.5` 中等粗糙度压成 `~0.21` 塑料镜面 |

可直接放入离线 `asset-pipeline/` 的批处理构建脚本（依赖 [`meshoptimizer` `gltfpack`](https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md)、[`@gltf-transform/cli`](https://gltf-transform.dev/cli) 与 Khronos [`KTX-Software`](https://github.khronos.org/KTX-Software/ktxtools/ktx_create.html)；KTX-Software 4.3+ 新版推荐 `ktx create` 替代逐步弃用的 `toktx`）：

```bash
#!/usr/bin/env bash
set -euo pipefail
# 用法: ./build_web_glb.sh raw/field-technician.glb dist/assets/field-technician.opt.glb
IN_GLB="${1:?missing input .glb}"
OUT_GLB="${2:?missing output .glb}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

# 1. 限制单张贴图上限 2048，防止生成式 3D 导出的 4K 散图撑爆移动端/Web 显存
gltf-transform resize "$IN_GLB" "$TMP_DIR/01_resized.glb" --width 2048 --height 2048

# 2. 按语义槽位分流编码：法线与 ORM 强制走 UASTC (Linear 空间 + Zstd 超压缩)
gltf-transform uastc "$TMP_DIR/01_resized.glb" "$TMP_DIR/02_uastc.glb" \
  --slots "{normalTexture,occlusionTexture,metallicRoughnessTexture}" \
  --level 2 --rdo --rdo-lambda 2.0 --zstd 18

# 3. 漫反射与自发光走高压缩比 ETC1S (gltf-transform 按槽位自动锁定 sRGB 传输函数)
gltf-transform etc1s "$TMP_DIR/02_uastc.glb" "$TMP_DIR/03_ktx2.glb" \
  --slots "{baseColorTexture,emissiveTexture}" --quality 192

# 4. Meshopt 几何顶点缓存重排 + 网格/骨骼动画量化压缩 (-cc 高压，-kn 保留挂载锚点命名节点)
gltfpack -i "$TMP_DIR/03_ktx2.glb" -o "$OUT_GLB" -cc -kn

# 附：独立散装 PNG 直转 KTX2（不经 GLB 时使用 KTX-Software 4.3+ ktx create 显式锁色彩空间）
# 漫反射: ktx create --format R8G8B8A8_SRGB --encode basis-lz --generate-mipmap albedo.png albedo.ktx2
# 法线图: ktx create --format R8G8B8A8_UNORM --assign-tf linear --encode uastc --uastc-quality 2 --zstd 18 --generate-mipmap normal_gl.png normal.ktx2
```

依据：[Khronos KTX Artist Guide](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md) · [`ktx create` 官方手册](https://github.khronos.org/KTX-Software/ktxtools/ktx_create.html) · [`gltfpack` 文档](https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md) · 本仓 [`B-PIPE-MATERIAL-KTX-SEMANTICS-SOURCES-20261113`](../../docs/collaboration/local-jobs/B-PIPE-MATERIAL-KTX-SEMANTICS-SOURCES-20261113.md)（2026-12-08 核实）。

<a id="auto-quality-hysteresis"></a>

## 11. 滑动窗口 P95 滞回自动画质控制器（防档位闪烁）

**✅ 自动画质（Auto Quality）必须基于原始前台 `rAF` 帧间隔的最近秩 P95 与非对称滞回死区（Hysteresis Deadband），严禁用单阈值平均 FPS 触发升降档。** 在 [`Star-Rush-Reborn` 自动画质复核](../../docs/collaboration/local-jobs/B-STAR-AUTO-PACING-20261120.md)中，朴素自动画质暴露出三类高频工程故障：① **乒乓闪烁**：高档 `24 ms` 降到中档变 `15.5 ms`，下一秒立刻升回高档再次卡顿，循环切换引发渲染目标重建闪烁（候选引入滞回与退避后，持续同负载下的失败升档从 `6` 次压至 `1` 次）；② **生命周期污染**：倒计时、结算弹窗或后台切回首帧混入采样窗，导致冷首局与热重开初始档位不一致；③ **像素预算倒挂**：高档锁 `DPR=1` 而低档漏限 `devicePixelRatio` 画出更多像素。

以下零依赖 TypeScript 实现可直接接入 Web3D 主循环，内置像素单调性校验、非对称升降档窗口、乒乓失败指数退避与生命周期清窗契约：

```ts
export type QualityTierId = 'high' | 'medium' | 'low';

export interface QualityTierSpec {
  id: QualityTierId;
  renderScale: number; // 强制单调递减：低档绝不能比高档画更多像素
  shadowMapSize: number;
  enableHalfResAO: boolean;
  enableBloom: boolean;
}

export const DEFAULT_QUALITY_TIERS: readonly QualityTierSpec[] = [
  { id: 'high', renderScale: 1.0, shadowMapSize: 2048, enableHalfResAO: true, enableBloom: true },
  { id: 'medium', renderScale: 0.85, shadowMapSize: 1024, enableHalfResAO: false, enableBloom: true },
  { id: 'low', renderScale: 0.67, shadowMapSize: 0, enableHalfResAO: false, enableBloom: false },
];

export class AutoQualityGovernor {
  private tierIndex = 0;
  private samples: number[] = [];
  private slowStreak = 0;
  private fastStreak = 0;
  private lastSwitchWallMs = -Infinity;
  private failedUpgradeCount = 0;
  private upgradedFromIndex: number | null = null;

  constructor(
    private readonly tiers: readonly QualityTierSpec[] = DEFAULT_QUALITY_TIERS,
    private readonly cfg = {
      windowFrames: 90,          // 约 1.5 s 前台窗口
      downgradeP95Ms: 22.0,      // P95 > 22.0 ms 连续 2 窗快速降档止损
      upgradeP95Ms: 14.2,        // P95 < 14.2 ms 连续 5 窗才谨慎升档（60 Hz 锁帧 ~16.7 ms 稳留死区不乱跳）
      downgradeWindows: 2,
      upgradeWindows: 5,
      baseCooldownMs: 4000,
    }
  ) {
    for (let i = 1; i < tiers.length; i++) {
      if (tiers[i]!.renderScale > tiers[i - 1]!.renderScale) {
        throw new Error(`Invalid tier budget: ${tiers[i]!.id} renders more pixels than ${tiers[i - 1]!.id}`);
      }
    }
  }

  get currentTier(): QualityTierSpec { return this.tiers[this.tierIndex]!; }

  /** 倒计时、暂停、document.hidden 或重开对局时调用：只清采样窗，不篡改已收敛档位 */
  resetSamplingWindow(): void {
    this.samples.length = 0;
    this.slowStreak = 0;
    this.fastStreak = 0;
  }

  /** 仅在局内前台运行态（running && !document.hidden）喂入未截断的原始 rAF 间隔 */
  recordForegroundFrame(rawDeltaMs: number, wallNowMs: number): QualityTierSpec | null {
    if (!Number.isFinite(rawDeltaMs) || rawDeltaMs <= 0) return null;
    this.samples.push(rawDeltaMs); // 保留 >=1000 ms 真卡顿样本，不粉饰尾部毛刺
    if (this.samples.length < this.cfg.windowFrames) return null;

    const sorted = [...this.samples].sort((a, b) => a - b);
    const p95 = sorted[Math.min(sorted.length - 1, Math.max(0, Math.ceil(0.95 * sorted.length) - 1))]!;
    this.samples.length = 0;

    const cooldown = this.cfg.baseCooldownMs * Math.pow(2, Math.min(this.failedUpgradeCount, 3));
    if (wallNowMs - this.lastSwitchWallMs < cooldown) return null;

    if (p95 > this.cfg.downgradeP95Ms) {
      this.slowStreak++;
      this.fastStreak = 0;
      if (this.slowStreak >= this.cfg.downgradeWindows && this.tierIndex < this.tiers.length - 1) {
        if (this.upgradedFromIndex !== null) this.failedUpgradeCount++; // 升档后被打回，指数退避防闪烁
        this.tierIndex++;
        this.slowStreak = 0;
        this.lastSwitchWallMs = wallNowMs;
        return this.currentTier;
      }
      return null;
    }

    if (p95 < this.cfg.upgradeP95Ms) {
      this.fastStreak++;
      this.slowStreak = 0;
      if (this.fastStreak >= this.cfg.upgradeWindows && this.tierIndex > 0) {
        this.upgradedFromIndex = this.tierIndex;
        this.tierIndex--;
        this.fastStreak = 0;
        this.lastSwitchWallMs = wallNowMs;
        return this.currentTier;
      }
      return null;
    }

    this.slowStreak = 0;
    this.fastStreak = 0;
    return null;
  }
}
```

**注意事项**：在 60 Hz 垂直同步显示器上，即使低档 GPU 余量充足，浏览器 `requestAnimationFrame` 间隔仍稳定在 `~16.7 ms`（恰落在 `[14.2, 22.0] ms` 滞回死区内）；控制器保守停留在已降档位属于防止盲目回跳的预期行为，若需在 VSync 下探测升档余量，须结合 WebGPU `timestamp-query` 或 CPU `drawMs` 渲染提交耗时辅助判定，不能把 `16.7 ms` rAF 间隔误读为 GPU 满载。
<a id="webgpu-compute-mrt-telemetry-gate"></a>

## 12. WebGPU 计算管线、MRT 字节对齐预算与时间戳／显存遥测离线门禁

**✅ WebGPU 管线提交前必须用离线清单门禁同时核验「颜色附件字节与组件对齐成本（`maxColorAttachmentBytesPerSample <= 32`）」「WGSL 计算工作组调用与共享内存上限（`<= 256` 线程、`<= 16384 B`）」以及「`timestamp-query` 256 字节解析对齐与重载常驻显存泄漏斜率」，严禁只凭贴图存储字节估算渲染目标预算。**

如 §6 与 §11 所述，浏览器 WebGPU 生产管线存在三类高频静态与遥测陷阱：
1. **颜色附件像素字节成本与槽位对齐损耗**：按 [W3C WebGPU 规范 §26.1.1 颜色附件字节数计算](https://www.w3.org/TR/webgpu/#abstract-opdef-calculating-color-attachment-bytes-per-sample)及[素色格式表](https://www.w3.org/TR/webgpu/#plain-color-formats)，管线按附件槽位顺序递推 `total = round_up(total, renderTargetComponentAlignment) + renderTargetPixelByteCost`。其中可混合归一化格式 `rgba8unorm`／`bgra8unorm`（及 `-srgb`）因片上混合精度的验证成本高达 **`8` bytes/sample**（与 `rgba16float` 相同，而整数格式 `rgba8uint`／`rgb10a2uint` 成本为 `4` bytes），`rg11b10ufloat` 作为渲染目标成本为 `(8, 4)` 且必须显式启用 `"rg11b10ufloat-renderable"` 特性；此外，若把低对齐附件（如 `r8unorm` `(1, 1)`）排在 `rgba32float` `(16, 4)` 之前，对齐填充会额外吃掉 `3` bytes/sample，使原本可放进默认 `32` bytes/sample 的多目标延迟渲染直接触发 `createRenderPipeline` 校验失败。
2. **WGSL 计算着色器工作组上限与非一致控制流屏障**：W3C 默认兼容限制要求 `workgroup_size` 满足 `x <= 256, y <= 256, z <= 64`、`x * y * z <= 256` 且 `var<workgroup>` 共享存储总字节 `<= 16384`；任何落入线程分歧分支（Non-Uniform Control Flow）的 `workgroupBarrier()`／`storageBarrier()` 均违反 WGSL 一致性静态规则。
3. **GPU 时间戳量化噪声、计数器回绕与热重开显存泄漏**：[Chrome WebGPU 开发者特性文档](https://developer.chrome.com/docs/web-platform/webgpu/developer-features)明确说明，未开启开发者标志的常规用户浏览器会将 `timestamp-query` 结果量化至 `100 µs`（`0.1 ms`）防侧信道计时，且 `resolveQuerySet` 的 `destinationOffset` 必须按 `256` 字节对齐、单个 `GPUQuerySet` 容量 `<= 4096`；解析遥测日志时必须剔除硬件计时器偶发重置造成的 `end_ns < begin_ns` 负增量样本（异常比例 `> 5%` 直接阻断），并在连续 `>= 3` 次对局销毁重开快照中拦截未调用 `.destroy()` 的 `GPUBuffer`／`GPUTexture` 单调常驻显存增长。「未验证」：下方离线脚本仅在无 GPU CI 中静态校验 WebGPU 规范预算与遥测快照 JSON，不替代目标显卡驱动、浏览器 Dawn／wgpu 后端与真实页面帧率的实机验收。

```python
#!/usr/bin/env python3
"""audit_webgpu_pipeline_budget.py —— WebGPU MRT 对齐字节成本、WGSL 工作组上限与时间戳/显存重开泄漏离线门禁。"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

# W3C WebGPU Plain Color Formats: format -> (renderTargetPixelByteCost, renderTargetComponentAlignment)
_COLOR_FORMAT_COST_ALIGN: dict[str, tuple[int, int]] = {
    "r8unorm": (1, 1),
    "r8uint": (1, 1),
    "r8sint": (1, 1),
    "r16uint": (2, 2),
    "r16sint": (2, 2),
    "r16float": (2, 2),
    "rg8unorm": (2, 1),
    "rg8uint": (2, 1),
    "rg8sint": (2, 1),
    "r32uint": (4, 4),
    "r32sint": (4, 4),
    "r32float": (4, 4),
    "rg16uint": (4, 2),
    "rg16sint": (4, 2),
    "rg16float": (4, 2),
    "rgba8unorm": (8, 1),
    "rgba8unorm-srgb": (8, 1),
    "bgra8unorm": (8, 1),
    "bgra8unorm-srgb": (8, 1),
    "rgba8uint": (4, 1),
    "rgba8sint": (4, 1),
    "rgb10a2uint": (4, 4),
    "rgb10a2unorm": (8, 4),
    "rg11b10ufloat": (8, 4),
    "rg32uint": (8, 4),
    "rg32sint": (8, 4),
    "rg32float": (8, 4),
    "rgba16uint": (8, 2),
    "rgba16sint": (8, 2),
    "rgba16float": (8, 2),
    "rgba32uint": (16, 4),
    "rgba32sint": (16, 4),
    "rgba32float": (16, 4),
}

_DEFAULT_LIMITS: dict[str, int] = {
    "maxColorAttachments": 8,
    "maxColorAttachmentBytesPerSample": 32,
    "maxComputeWorkgroupSizeX": 256,
    "maxComputeWorkgroupSizeY": 256,
    "maxComputeWorkgroupSizeZ": 64,
    "maxComputeInvocationsPerWorkgroup": 256,
    "maxComputeWorkgroupStorageSize": 16384,
    "maxQuerySetCount": 4096,
    "queryResolveAlignment": 256,
}


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_pos_finite_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)) and float(v) > 0.0


def compute_mrt_bytes_per_sample(
    targets: list[str | None],
    enabled_features: set[str],
) -> tuple[int, list[str]]:
    errs: list[str] = []
    total = 0
    for slot, fmt in enumerate(targets):
        if fmt is None:
            continue
        if not isinstance(fmt, str) or fmt not in _COLOR_FORMAT_COST_ALIGN:
            errs.append(f"slot[{slot}] 使用未知或不可作为颜色渲染目标的格式: {fmt!r}")
            continue
        if fmt == "rg11b10ufloat" and "rg11b10ufloat-renderable" not in enabled_features:
            errs.append(f"slot[{slot}] 使用 rg11b10ufloat 渲染目标但未启用 'rg11b10ufloat-renderable' 特性")
        cost, align = _COLOR_FORMAT_COST_ALIGN[fmt]
        total = ((total + align - 1) // align) * align + cost
    return total, errs


def audit_webgpu_manifest(manifest: dict[str, object]) -> dict[str, object]:
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return {"verdict": "FAIL", "errors": ["顶层清单必须为 JSON 对象"]}

    raw_feats = manifest.get("enabled_features", [])
    if not isinstance(raw_feats, list) or not all(isinstance(x, str) for x in raw_feats):
        return {"verdict": "FAIL", "errors": ["enabled_features 必须为字符串数组"]}
    features = set(raw_feats)

    limits = dict(_DEFAULT_LIMITS)
    raw_limits = manifest.get("limits", {})
    if not isinstance(raw_limits, dict):
        return {"verdict": "FAIL", "errors": ["limits 必须为对象"]}
    for k, v in raw_limits.items():
        if k not in _DEFAULT_LIMITS or not _is_int(v) or int(v) < _DEFAULT_LIMITS[k]:
            errors.append(f"limits.{k}={v!r} 非法（仅允许已知键且不得低于 W3C WebGPU 基础下界 {_DEFAULT_LIMITS.get(k)}）")
        else:
            limits[k] = int(v)

    # 1. 渲染管线 MRT 颜色附件对齐字节成本校验
    r_passes = manifest.get("render_pipelines", [])
    mrt_summaries: list[dict[str, object]] = []
    if not isinstance(r_passes, list):
        errors.append("render_pipelines 必须为数组")
    else:
        for idx, rp in enumerate(r_passes):
            if not isinstance(rp, dict):
                errors.append(f"render_pipelines[{idx}] 必须为对象")
                continue
            name = str(rp.get("name", f"rp_{idx}"))
            targets = rp.get("color_targets", [])
            has_ds = rp.get("has_depth_stencil", False)
            if not isinstance(targets, list) or not isinstance(has_ds, bool):
                errors.append(f"{name}: color_targets 须为数组且 has_depth_stencil 须为布尔值")
                continue
            if len(targets) > limits["maxColorAttachments"]:
                errors.append(f"{name}: 颜色附件槽位数 {len(targets)} 超出上限 {limits['maxColorAttachments']}")
            if all(t is None for t in targets) and not has_ds:
                errors.append(f"{name}: 渲染管线至少需包含一个有效颜色附件或深度模板附件")
            bps, fmt_errs = compute_mrt_bytes_per_sample(targets, features)
            errors.extend(f"{name}: {e}" for e in fmt_errs)
            if bps > limits["maxColorAttachmentBytesPerSample"]:
                errors.append(
                    f"{name}: 颜色附件对齐后总成本 {bps} B/sample 超出上限 {limits['maxColorAttachmentBytesPerSample']} B/sample"
                )
            mrt_summaries.append({"name": name, "bytes_per_sample": bps})

    # 2. WGSL 计算管线工作组线程、共享内存与一致性屏障校验
    c_pipes = manifest.get("compute_pipelines", [])
    if not isinstance(c_pipes, list):
        errors.append("compute_pipelines 必须为数组")
    else:
        for idx, cp in enumerate(c_pipes):
            if not isinstance(cp, dict):
                errors.append(f"compute_pipelines[{idx}] 必须为对象")
                continue
            name = str(cp.get("name", f"cp_{idx}"))
            wg = cp.get("workgroup_size")
            smem = cp.get("workgroup_storage_bytes", 0)
            bad_bar = cp.get("has_non_uniform_workgroup_barrier", False)
            if (
                not isinstance(wg, list)
                or len(wg) != 3
                or not all(_is_int(d) and int(d) >= 1 for d in wg)
                or not _is_int(smem)
                or int(smem) < 0
                or not isinstance(bad_bar, bool)
            ):
                errors.append(f"{name}: workgroup_size/workgroup_storage_bytes/has_non_uniform_workgroup_barrier 字段类型非法")
                continue
            wx, wy, wz = int(wg[0]), int(wg[1]), int(wg[2])
            inv = wx * wy * wz
            if (
                wx > limits["maxComputeWorkgroupSizeX"]
                or wy > limits["maxComputeWorkgroupSizeY"]
                or wz > limits["maxComputeWorkgroupSizeZ"]
            ):
                errors.append(f"{name}: workgroup_size=({wx},{wy},{wz}) 单维超出设备上限")
            if inv > limits["maxComputeInvocationsPerWorkgroup"]:
                errors.append(f"{name}: 工作组总调用数 {inv} 超出上限 {limits['maxComputeInvocationsPerWorkgroup']}")
            if int(smem) > limits["maxComputeWorkgroupStorageSize"]:
                errors.append(f"{name}: workgroup 共享存储 {smem} B 超出上限 {limits['maxComputeWorkgroupStorageSize']} B")
            if bad_bar:
                errors.append(f"{name}: 存在非一致控制流内的 workgroupBarrier/storageBarrier（违反 WGSL 一致性规则）")

    # 3. timestamp-query 对齐/回绕过滤与重开常驻显存泄漏斜率校验
    ts_cfg = manifest.get("timestamp_telemetry")
    p95_gpu_ms: float | None = None
    if ts_cfg is not None:
        if not isinstance(ts_cfg, dict):
            errors.append("timestamp_telemetry 必须为对象")
        else:
            if "timestamp-query" not in features:
                errors.append("启用 timestamp_telemetry 时 enabled_features 必须声明 'timestamp-query'")
            q_cnt = ts_cfg.get("query_count")
            r_off = ts_cfg.get("resolve_offset_bytes", 0)
            budget_ms = ts_cfg.get("gpu_frame_budget_ms")
            pairs = ts_cfg.get("frame_pass_ns_pairs", [])
            if not _is_int(q_cnt) or not (2 <= int(q_cnt) <= limits["maxQuerySetCount"]):
                errors.append(f"query_count={q_cnt!r} 须为 [2, {limits['maxQuerySetCount']}] 内整数")
            if not _is_int(r_off) or int(r_off) < 0 or (int(r_off) % limits["queryResolveAlignment"]) != 0:
                errors.append(f"resolve_offset_bytes={r_off!r} 必须为 {limits['queryResolveAlignment']} 字节的非负整数倍")
            if not _is_pos_finite_num(budget_ms):
                errors.append("gpu_frame_budget_ms 须为有限正数")
            if not isinstance(pairs, list) or len(pairs) == 0:
                errors.append("frame_pass_ns_pairs 须为非空时间戳对数组")
            else:
                valid_ms: list[float] = []
                reset_drops = 0
                u64_max = (1 << 64) - 1
                for p_i, pair in enumerate(pairs):
                    if (
                        not isinstance(pair, list)
                        or len(pair) != 2
                        or not (_is_int(pair[0]) and _is_int(pair[1]))
                        or not (0 <= int(pair[0]) <= u64_max and 0 <= int(pair[1]) <= u64_max)
                    ):
                        errors.append(f"frame_pass_ns_pairs[{p_i}] 须为 uint64 整数对 [begin_ns, end_ns]")
                        continue
                    b_ns, e_ns = int(pair[0]), int(pair[1])
                    if e_ns < b_ns:
                        reset_drops += 1
                    else:
                        valid_ms.append((e_ns - b_ns) / 1_000_000.0)
                if reset_drops * 20 > len(pairs):
                    errors.append(f"GPU 时间戳回绕/负增量样本占比 {reset_drops}/{len(pairs)} > 5%")
                if not valid_ms:
                    errors.append("过滤回绕样本后无有效 GPU 帧耗时数据")
                elif _is_pos_finite_num(budget_ms):
                    valid_ms.sort()
                    idx95 = min(len(valid_ms) - 1, max(0, math.ceil(0.95 * len(valid_ms)) - 1))
                    p95_gpu_ms = round(valid_ms[idx95], 4)
                    if valid_ms[idx95] > float(budget_ms):
                        errors.append(f"GPU 渲染提交 P95={p95_gpu_ms} ms 超出帧预算 {float(budget_ms)} ms")

    vram_snaps = manifest.get("vram_reload_snapshots_mib")
    if vram_snaps is not None:
        max_drift = manifest.get("max_vram_reload_drift_mib", 4.0)
        if (
            not isinstance(vram_snaps, list)
            or len(vram_snaps) < 3
            or not all(_is_pos_finite_num(x) for x in vram_snaps)
            or not _is_pos_finite_num(max_drift)
        ):
            errors.append("vram_reload_snapshots_mib 须包含 >=3 个正有限数值快照，且 max_vram_reload_drift_mib > 0")
        else:
            vals = [float(x) for x in vram_snaps]
            net_growth = vals[-1] - vals[0]
            strictly_creeping = all((vals[i] - vals[i - 1]) > 0.5 for i in range(1, len(vals)))
            if net_growth > float(max_drift) or strictly_creeping:
                errors.append(
                    f"连续重开后常驻显存疑似泄漏: 快照 {vals} MiB (净增长 {net_growth:.2f} MiB, 阈值 {float(max_drift):.2f} MiB)"
                )

    return {
        "verdict": "FAIL" if errors else "PASS",
        "mrt_pipelines": mrt_summaries,
        "p95_gpu_ms": p95_gpu_ms,
        "errors": errors,
    }


def _run_selftest() -> None:
    good = {
        "enabled_features": ["timestamp-query", "rg11b10ufloat-renderable"],
        "render_pipelines": [
            {
                "name": "gbuffer_optimal_order",
                "color_targets": ["rgba32float", "rgba16float", "rg16float", "r8unorm"],  # 16 + 8 + 4 + 1 = 29 <= 32
                "has_depth_stencil": True,
            },
            {
                "name": "hdr_bloom_rg11b10",
                "color_targets": ["rg11b10ufloat"],
                "has_depth_stencil": False,
            },
        ],
        "compute_pipelines": [
            {"name": "cull_tiles", "workgroup_size": [8, 8, 1], "workgroup_storage_bytes": 4096}
        ],
        "timestamp_telemetry": {
            "query_count": 64,
            "resolve_offset_bytes": 512,
            "gpu_frame_budget_ms": 11.5,
            "frame_pass_ns_pairs": [[1000, 9_400_000]] * 39 + [[5_000_000, 4_000_000]],
        },
        "vram_reload_snapshots_mib": [212.0, 213.1, 212.8, 213.0],
    }
    res_good = audit_webgpu_manifest(good)
    assert res_good["verdict"] == "PASS", f"Expected PASS, got {res_good}"

    bad_rgba8 = dict(good, render_pipelines=[{"name": "mrt5", "color_targets": ["rgba16float"] * 4 + ["rgba8unorm"]}])
    assert audit_webgpu_manifest(bad_rgba8)["verdict"] == "FAIL"

    bad_align = dict(
        good,
        render_pipelines=[
            {"name": "misaligned_mrt", "color_targets": ["r8unorm", "rgba32float", "r8unorm", "rgba16float", "rg16float"]}
        ],
    )
    rep_align = audit_webgpu_manifest(bad_align)
    assert rep_align["verdict"] == "FAIL" and rep_align["mrt_pipelines"][0]["bytes_per_sample"] == 34

    bad_feat = dict(
        good,
        enabled_features=["timestamp-query"],
        timestamp_telemetry=dict(good["timestamp_telemetry"], resolve_offset_bytes=128),
    )
    assert len(audit_webgpu_manifest(bad_feat)["errors"]) >= 2

    bad_vram = dict(good, vram_reload_snapshots_mib=[210.0, 210.8, 211.7, 212.6])
    assert audit_webgpu_manifest(bad_vram)["verdict"] == "FAIL"


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        _run_selftest()
        print(json.dumps({"selftest": "PASS"}))
        sys.exit(0)
    if len(sys.argv) != 2:
        print("Usage: python3 audit_webgpu_pipeline_budget.py <manifest.json | --selftest>", file=sys.stderr)
        sys.exit(2)
    report = audit_webgpu_manifest(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["verdict"] == "PASS" else 1)
```

依据：[W3C WebGPU 颜色附件字节成本算法](https://www.w3.org/TR/webgpu/#abstract-opdef-calculating-color-attachment-bytes-per-sample) · [W3C WebGPU 默认限制表](https://www.w3.org/TR/webgpu/#limits) · [Chrome WebGPU 时间戳量化与开发者特性](https://developer.chrome.com/docs/web-platform/webgpu/developer-features)（2026-12-09 核实）。

<a id="anti-toy-blind-eval-and-render-gate"></a>

## 13. 「反玩具（Anti-Toy）」≤ 4.0/10 盲评强否决标准与 3A 渲染基线离线门禁

**✅ 独立视觉盲评必须执行「非补偿式一票封顶（Non-Compensatory Veto）」：凡命中以下六类玩具级视觉或伪 PBR 接线红线之一，无论单元测试覆盖率或 FPS 多高，最终盲评得分强制封顶 `≤ 4.0 / 10` 并判 `FAIL`；命中七大支柱非玩具类配置缺口则封顶 `≤ 6.5 / 10` 判 `FAIL`。** AI Agent 在无严格否决项的加权打分制下，极易靠「100 FPS＋阴影开启＋文字排版工整」把球体树、纯色平地和浏览器默认 `<select>` 下拉框打到 `7.5–8.5` 虚假高分；下表将主观审美固化为不可伪造的几何／材质／DOM／像素判据：

| 红线编号 | 强否决项（命中任意一条强制 `≤ 4.0 / 10 FAIL`） | 视觉盲评直觉特征（截图可辨） | 离线清单／DOM／像素确定性拦截口径 |
|---|---|---|---|
| **`AT-01`** | **原始基础几何冒充具象资产** | 树木是绿球／二十面体插圆柱，角色／敌人是胶囊或方块拼人，车辆／枪械是无倒角积木 | 可见具象语义节点（`tree`/`foliage`/`character`/`hero`/`enemy`/`vehicle`/`weapon`/`rock`，排除 `visible=false` 的 `UCX_` 碰撞代理壳）使用 `Sphere`/`Icosahedron`/`Capsule`/`Box`/`Cone`/`Cylinder` 等原始几何 |
| **`AT-02`** | **无纹理纯色平面／漏绑 `uv1` 假 PBR** | 路面、草地、兵线或建筑立面呈平滑塑料纯色，接缝与凹槽无微粗糙度与腔体暗部 | 可见主表面（`terrain`/`road`/`track`/`lane`/`wall`/`building`）缺 `baseColorTexture`、线性 `normalTexture` 或 `ORM`/粗糙度图；或启用 `aoMap` 却漏绑 `uv1` 顶点属性 |
| **`AT-03`** | **带缝／拉伸／烤死阴影或有损法线** | 地面重复十字格纹刺眼、墙面贴图横向拉丝模糊、反照率自带死黑斜影，或高光呈方块马赛克 | `uv_stretch_ratio > 2.5`、平铺跨边 `seam_rmse > 1.5`；或法线图误用有损 `VP8` WebP／`ETC1S`／`sRGB`／双通道 `--normal_mode` 致偏离单位模长纹素占比 `bad_unit_normal_ratio > 0.02` |
| **`AT-04`** | **8 位 LDR 死灰环境光或未标定抬灰** | 金属与清漆无高光火花、天顶星状极点撕裂或 `±180°` 竖缝，或整幅画面像蒙了一层灰白雾纱 | 拿 8 位 PNG/JPG（`peak_linear_y <= 1.05`）直喂 `PMREMGenerator`、下半球 `P10 > 0.25`；或实机 8 位 `sRGB` 截图暗部 `P5 > 32`、明暗跨度 `P95 - P5 < 95`（注意区分本节 8 位 `sRGB [0,255]` 像素分位与 [Nano Banana `target-look`](assets/nano-banana-3a-pipeline.md) 的 `[0,1]` 线性辐射亮度标尺） |
| **`AT-05`** | **浏览器原生 HTML 表单冒充局内 HUD** | 战斗或驾驶主视口悬浮灰白系统默认 `<select>` 下拉框、原生 `<input>` 滑块或未样式化系统按钮 | 活跃游玩态下存在可见原生 `<select>`/`<input>`/`<textarea>` 或 `appearance: auto` 按钮（含 `<details>` 折叠抽屉被作者 CSS `display: flex` 击穿 `:not([open])` 致子 `<select>` 宽度 `> 0` 的隐性泄漏） |
| **`AT-06`** | **伪 3A 管线空转与 Draw-Call 失控** | 边缘高光狗牙飞白、太阳直射面被屏幕 AO 染成黑灰煤圈、局部粉紫 `#FF00FF` 或死黑方块／透明底漏出 | 错写 `undefined` 色调映射（如 `PBRNeutralToneMapping`）、`FXAA` 跑在 `renderOutput` 之前、屏幕 AO 直乘最终受光色、`>= 8` 件同构重复网格未走 `InstancedMesh`/`BatchedMesh`、Draw Calls 超预算，或截图检出洋红／`8×8` 死黑块／透明画布漏底 |

### 可直接注入 `universal_blind_eval` 的反玩具强否决评分卡（`AAA-Web3D-Blind-Rubric-v2`）

```text
[AAA-Web3D-Blind-Rubric-v2 · 非补偿式强否决规则]
你正在以 2026 商业级 WebGPU / Three.js Physical PBR 标准独立盲评实机 100% 原分辨率截图与渲染清单。
第一步（一票封顶预审，先于任何加权打分）：逐项核查是否存在以下 6 类「玩具级自嗨」缺陷：
  AT-01 球体/二十面体/胶囊/积木方块直接充当树木、植被、岩石、载具、武器或角色；
  AT-02 地表/赛道/兵线/建筑主体为无纹理纯色平面，或缺少法线/粗糙度微表面受光细节；
  AT-03 明显十字平铺接缝、UV 严重拉伸贴纸墙、烤死定向黑影或块状崩坏的法线高光；
  AT-04 8 位 LDR 死灰环境反射、天空极点捏合/接缝，或暗部黑电平抬灰发雾（无深暗接触阴影）；
  AT-05 活跃战斗/驾驶画面暴露浏览器原生 <select>/<input>/<textarea> 或默认系统表单按钮充当 HUD；
  AT-06 错写色调映射常量、FXAA 未经色调映射锯齿、太阳直射面被 AO 抹黑、重复网格未实例化致 Draw-Call 超预算，或 #FF00FF 洋红／NaN 死黑块／透明画布漏底。
裁决铁律：只要命中 AT-01..AT-06 任意一条，最终总分必须强制封顶 <= 4.0 / 10 且 verdict = "FAIL"（高帧率、零报错或玩法测试全绿均不得抵消画面否决项）。仅当 6 项反玩具预审全部清零且满足七大支柱 PBR 光影层次时，才允许进入 7.0–10.0 分段评定。
```

### 零依赖 3A 渲染七大支柱与反玩具离线门禁脚本（纯 Python 3.10+ 标准库）

将下方脚本保存为 `tools/audit_aaa_web_render_gate.py`，无需安装 `numpy` 或 `Pillow`，仅凭 Python 3.10+ 标准库即可同时审计 **渲染管线／场景图／HUD DOM 清单 JSON** 与 **实机 8 位 RGB/RGBA PNG 截图**（严格校验 PNG 签名、Chunk CRC-32、防压缩炸弹解压上限与五种 RFC 2083 扫描线滤波器）。内置 `--selftest` 兼容常规模式与 `python3 -O` 优化模式。**适用边界与「未验证」声明**：本脚本在离线与无头 CI 阶段确定性拦截 `AT-01..AT-06` 几何／贴图契约／DOM 泄漏／静态像素分位事故；跨帧时域稳定性（TRAA 鬼影、CSM 级联切换闪烁、SSR 俯仰扫线截断）及目标硬件浏览器真实 WebGPU 帧率不在单帧离线门禁证明范围内，交付前仍须结合真机连续采样与独立双序盲评，未跑真机前一律标为**「未验证」**。

```python
#!/usr/bin/env python3
"""audit_aaa_web_render_gate.py —— 零依赖 3A WebGPU/Three.js 七大支柱渲染清单 + 实机 PNG 反玩具 (<=4.0 FAIL) 门禁。"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_PRIMITIVE_GEOMS = frozenset({
    "spheregeometry", "icosahedrongeometry", "dodecahedrongeometry",
    "octahedrongeometry", "tetrahedrongeometry", "capsulegeometry",
    "boxgeometry", "conegeometry", "cylindergeometry", "torusgeometry",
})
_REPRESENTATIONAL_ROLES = frozenset({
    "tree", "foliage", "pine", "bush", "canopy", "character", "hero",
    "minion", "enemy", "npc", "vehicle", "car", "weapon", "gun", "rifle", "rock", "boulder",
})
_PRIMARY_SURFACE_ROLES = frozenset({
    "terrain", "ground", "road", "track", "asphalt", "lane", "wall", "building", "facade", "structure",
})
_VALID_TONE_MAPPINGS = frozenset({"ACESFilmicToneMapping", "NeutralToneMapping", "AgXToneMapping"})
_BATCH_MODES = frozenset({"InstancedMesh", "BatchedMesh", "gpu_compute_instanced"})


def _is_strict_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_finite_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _load_strict_json(raw: str) -> object:
    def _no_dups(pairs: list[tuple[str, object]]) -> dict[str, object]:
        out: dict[str, object] = {}
        for k, val in pairs:
            if k in out:
                raise ValueError(f"JSON 存在重复键: {k!r}")
            out[k] = val
        return out

    return json.loads(
        raw,
        object_pairs_hook=_no_dups,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"非法非标准 JSON 常量: {c}")),
    )


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png_rgba8(data: bytes) -> tuple[int, int, int, bytes]:
    """严格解码 8-bit 非隔行 RGB(2)/RGBA(6) PNG，返回 (width, height, channels, raw_pixels)。"""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 33 or data[:8] != _PNG_SIG:
        raise ValueError("无效 PNG 文件头")
    pos = 8
    n = len(data)
    width = height = color_type = -1
    idat_parts: list[bytes] = []
    seen_ihdr = False
    seen_iend = False

    while pos < n:
        if pos + 8 > n:
            raise ValueError("PNG chunk 头部截断")
        length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
        pos += 8
        if pos + length + 4 > n:
            raise ValueError(f"PNG chunk {ctype!r} 数据截断")
        payload = data[pos : pos + length]
        expected_crc = struct.unpack(">I", data[pos + length : pos + length + 4])[0]
        pos += length + 4
        actual_crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"PNG chunk {ctype.decode('latin1', 'replace')} CRC32 校验失败")

        if not seen_ihdr:
            if ctype != b"IHDR" or length != 13:
                raise ValueError("PNG 首块必须为 13 字节 IHDR")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
            if not (1 <= width <= 8192 and 1 <= height <= 8192):
                raise ValueError(f"PNG 尺寸越界: {width}x{height}")
            if bit_depth != 8 or color_type not in (2, 6) or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(
                    f"仅支持 8-bit 非隔行 RGB/RGBA PNG (got depth={bit_depth}, color_type={color_type}, interlace={interlace})"
                )
            seen_ihdr = True
        elif ctype == b"IHDR":
            raise ValueError("PNG 出现重复 IHDR")
        elif ctype == b"IDAT":
            idat_parts.append(payload)
        elif ctype == b"IEND":
            seen_iend = True
            break

    if not seen_ihdr or not seen_iend or not idat_parts:
        raise ValueError("PNG 缺少有效 IDAT 或 IEND 块")

    channels = 3 if color_type == 2 else 4
    stride = width * channels
    expected_raw = height * (1 + stride)
    compressed_idat = b"".join(idat_parts)
    try:
        decomp = zlib.decompressobj()
        chunks: list[bytes] = []
        out_len = 0
        buf = compressed_idat
        while buf:
            piece = decomp.decompress(buf, (expected_raw + 1) - out_len)
            chunks.append(piece)
            out_len += len(piece)
            if out_len > expected_raw:
                raise ValueError(f"PNG 解压超出预期像素上限 {expected_raw} B（疑似压缩炸弹）")
            buf = decomp.unconsumed_tail
            if not piece and buf:
                raise ValueError("PNG zlib 流停滞且未达 EOF")
        raw = b"".join(chunks)
    except zlib.error as exc:
        raise ValueError(f"PNG IDAT zlib 解压失败: {exc}") from exc
    if len(raw) != expected_raw or not decomp.eof or decomp.unconsumed_tail or decomp.unused_data:
        raise ValueError(
            f"PNG 解压流长度或尾标异常: expected={expected_raw}, got={len(raw)}, eof={decomp.eof}, unused={len(decomp.unused_data)}"
        )

    out = bytearray(height * stride)
    prev = bytearray(stride)
    src_off = 0
    dst_off = 0
    for _ in range(height):
        ftype = raw[src_off]
        src_off += 1
        cur = bytearray(raw[src_off : src_off + stride])
        src_off += stride
        if ftype == 0:
            pass
        elif ftype == 1:
            for i in range(channels, stride):
                cur[i] = (cur[i] + cur[i - channels]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - channels] if i >= channels else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = cur[i - channels] if i >= channels else 0
                up = prev[i]
                up_left = prev[i - channels] if i >= channels else 0
                cur[i] = (cur[i] + _paeth(left, up, up_left)) & 0xFF
        else:
            raise ValueError(f"未知 PNG 扫描线滤波器类型: {ftype}")
        out[dst_off : dst_off + stride] = cur
        prev = cur
        dst_off += stride

    return width, height, channels, bytes(out)


def _percentile_sorted(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (q / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def analyze_png_bytes(png_bytes: bytes, block: int = 8) -> dict[str, float | int]:
    w, h, ch, pix = decode_png_rgba8(png_bytes)
    total = w * h
    lums: list[float] = [0.0] * total
    magenta_cnt = 0
    overexp_cnt = 0
    trans_cnt = 0
    sum_l = 0.0
    sum_l2 = 0.0

    idx = 0
    for p in range(total):
        r = pix[idx]
        g = pix[idx + 1]
        b = pix[idx + 2]
        a = pix[idx + 3] if ch == 4 else 255
        idx += ch
        if a < 250:
            trans_cnt += 1
        if r > 240 and g < 20 and b > 240:
            magenta_cnt += 1
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        lums[p] = lum
        sum_l += lum
        sum_l2 += lum * lum
        if lum > 250.0:
            overexp_cnt += 1

    bh, bw = h // block, w // block
    dead_blocks = 0
    total_blocks = bh * bw
    if total_blocks > 0:
        row_stride = w * ch
        for by in range(bh):
            for bx in range(bw):
                all_zero = True
                base_y = by * block
                base_x = bx * block
                for dy in range(block):
                    off = (base_y + dy) * row_stride + base_x * ch
                    for _ in range(block):
                        if pix[off] != 0 or pix[off + 1] != 0 or pix[off + 2] != 0:
                            all_zero = False
                            break
                        off += ch
                    if not all_zero:
                        break
                if all_zero:
                    dead_blocks += 1

    sorted_l = sorted(lums)
    p5 = _percentile_sorted(sorted_l, 5.0)
    p50 = _percentile_sorted(sorted_l, 50.0)
    p95 = _percentile_sorted(sorted_l, 95.0)
    mean_l = sum_l / total
    var_l = max(0.0, (sum_l2 / total) - (mean_l * mean_l))
    return {
        "width": w,
        "height": h,
        "srgb_p5": round(p5, 2),
        "srgb_p50": round(p50, 2),
        "srgb_p95": round(p95, 2),
        "srgb_span_p95_p5": round(p95 - p5, 2),
        "srgb_rms": round(math.sqrt(var_l), 2),
        "magenta_pct": round((magenta_cnt / total) * 100.0, 4),
        "dead_black_block_pct": round((dead_blocks / total_blocks) * 100.0, 3) if total_blocks else 0.0,
        "overexposed_pct": round((overexp_cnt / total) * 100.0, 2),
        "transparent_canvas_pct": round((trans_cnt / total) * 100.0, 3),
    }


def _role_tokens(role: str) -> set[str]:
    return {tok for tok in re.split(r"[^a-z0-9]+", role.lower()) if tok}


def _cosine_similarity(v1: object, v2: object) -> float | None:
    if not (isinstance(v1, list) and isinstance(v2, list) and len(v1) == 3 and len(v2) == 3):
        return None
    if not (all(_is_finite_num(x) for x in v1) and all(_is_finite_num(x) for x in v2)):
        return None
    ax, ay, az = float(v1[0]), float(v1[1]), float(v1[2])
    bx, by, bz = float(v2[0]), float(v2[1]), float(v2[2])
    na = math.sqrt(ax * ax + ay * ay + az * az)
    nb = math.sqrt(bx * bx + by * by + bz * bz)
    if na < 1e-8 or nb < 1e-8:
        return None
    return (ax * bx + ay * by + az * bz) / (na * nb)


def audit_aaa_render_gate(
    manifest: object,
    png_bytes: bytes | None = None,
) -> dict[str, object]:
    anti_toy_hits: list[dict[str, str]] = []
    pillar_failures: list[str] = []

    def _hit(code: str, detail: str) -> None:
        anti_toy_hits.append({"code": code, "detail": detail})

    if not isinstance(manifest, dict):
        _hit("AT-06", "顶层渲染清单必须为 JSON 对象")
        return {
            "verdict": "FAIL",
            "max_allowed_blind_score": 4.0,
            "anti_toy_hits": anti_toy_hits,
            "pillar_failures": pillar_failures,
            "frame_metrics": None,
        }

    # 1. 场景节点几何与主表面 PBR 槽位审计 (AT-01 / AT-02 / AT-03)
    nodes = manifest.get("scene_nodes", [])
    if not isinstance(nodes, list) or len(nodes) == 0:
        pillar_failures.append("scene_nodes 必须为非空数组")
    else:
        for i, node in enumerate(nodes):
            if not isinstance(node, dict):
                pillar_failures.append(f"scene_nodes[{i}] 必须为对象")
                continue
            name = str(node.get("name", f"node_{i}"))
            role = str(node.get("role", ""))
            tokens = _role_tokens(role) | _role_tokens(name)
            visible = node.get("visible", True) is not False
            is_collider = node.get("is_collision_proxy", False) is True
            if not visible or is_collider:
                continue

            gtype = str(node.get("geometry_type", "")).strip().lower()
            if (tokens & _REPRESENTATIONAL_ROLES) and gtype in _PRIMITIVE_GEOMS:
                _hit("AT-01", f"{name} ({role}): 使用原始几何 {node.get('geometry_type')} 冒充具象资产")

            if tokens & _PRIMARY_SURFACE_ROLES:
                if not (
                    node.get("has_base_color_tex") is True
                    and node.get("has_normal_tex") is True
                    and node.get("has_orm_or_roughness_tex") is True
                ):
                    _hit("AT-02", f"{name} ({role}): 主表面缺少 baseColor / normal / ORM(roughness) 完整物理贴图")
                if node.get("has_ao_map") is True and node.get("has_uv1") is not True:
                    _hit("AT-02", f"{name} ({role}): 挂载 aoMap 但漏绑 uv1 顶点属性（AO 静默失效）")

            uv_stretch = node.get("uv_stretch_ratio", 1.0)
            if not _is_finite_num(uv_stretch) or float(uv_stretch) > 2.5:
                _hit("AT-03", f"{name}: UV 拉伸比 {uv_stretch!r} 超出 2.5 上限")

    has_visible_primary = any(
        isinstance(nd, dict)
        and nd.get("visible", True) is not False
        and nd.get("is_collision_proxy", False) is not True
        and bool((_role_tokens(str(nd.get("role", ""))) | _role_tokens(str(nd.get("name", "")))) & _PRIMARY_SURFACE_ROLES)
        for nd in (nodes if isinstance(nodes, list) else [])
    )

    # 2. KTX2 / 法线模长 / 平铺接缝审计 (AT-03)
    textures = manifest.get("textures", [])
    if not isinstance(textures, list):
        pillar_failures.append("textures 必须为数组")
    elif has_visible_primary and len(textures) == 0:
        pillar_failures.append("存在可见主表面但 textures 清单为空")
    else:
        for i, tex in enumerate(textures):
            if not isinstance(tex, dict):
                pillar_failures.append(f"textures[{i}] 必须为对象")
                continue
            tname = str(tex.get("name", f"tex_{i}"))
            slot = str(tex.get("slot", "")).lower()
            enc = str(tex.get("encoding", "")).lower()
            cspace = str(tex.get("color_space", "")).lower()

            seam_rmse = tex.get("seam_rmse", 0.0)
            if _is_finite_num(seam_rmse) and float(seam_rmse) > 1.5:
                _hit("AT-03", f"{tname}: 平铺跨边接缝 seam_rmse={seam_rmse} > 1.5")

            if slot in ("normal", "normaltexture", "normalmap"):
                if enc in ("etc1s", "basis-lz", "lossy_vp8", "jpeg", "jpg"):
                    _hit("AT-03", f"{tname}: 法线贴图严禁使用有损色度/低码率编码 {enc!r}（须用 UASTC 或无损 VP8L）")
                if cspace != "linear":
                    _hit("AT-03", f"{tname}: 法线贴图色彩空间必须为 'linear'（当前 {cspace!r}）")
                if tex.get("normal_mode_2ch") is True:
                    _hit("AT-03", f"{tname}: 标准 Three.js PBR 禁用双通道 --normal_mode")
                bad_unit = tex.get("bad_unit_normal_ratio", 0.0)
                if not _is_finite_num(bad_unit) or float(bad_unit) > 0.02:
                    _hit("AT-03", f"{tname}: 偏离单位模长法线纹素占比 {bad_unit!r} > 0.02")
            elif slot in ("orm", "metallicroughness", "roughness", "occlusion"):
                if cspace != "linear":
                    _hit("AT-03", f"{tname}: 物理标量贴图 ({slot}) 色彩空间必须为 'linear'")
                if enc in ("lossy_vp8", "jpeg", "jpg"):
                    _hit("AT-03", f"{tname}: 物理标量贴图 ({slot}) 严禁使用有损光栅编码 {enc!r}")
                elif enc in ("etc1s", "basis-lz"):
                    pillar_failures.append(f"{tname}: ORM/粗糙度数据图应采用 UASTC 线性压缩而非 {enc!r}")
            elif slot in ("basecolor", "albedo", "emissive"):
                if cspace != "srgb":
                    pillar_failures.append(f"{tname}: 颜色贴图 ({slot}) 色彩空间必须为 'srgb'")
                if tex.get("has_baked_directional_shadow") is True:
                    _hit("AT-03", f"{tname}: BaseColor 烤入定向死黑阴影")

    # 3. PMREM IBL 辐射度与下半球黑电平审计 (AT-04)
    ibl = manifest.get("ibl")
    if not isinstance(ibl, dict):
        pillar_failures.append("缺少 ibl 配置对象")
    else:
        if ibl.get("source_is_hdr_float") is not True or ibl.get("pmrem_prefiltered") is not True:
            _hit("AT-04", "环境光未采用浮点 HDR 经 PMREMGenerator 预过滤（严禁 8-bit LDR 直喂 PMREM）")
        peak_y = ibl.get("peak_linear_y", 0.0)
        if not _is_finite_num(peak_y) or float(peak_y) < 4.0:
            _hit("AT-04", f"IBL 太阳/高光线性辐射峰 peak_linear_y={peak_y!r} < 4.0（高光死灰）")
        low_p10 = ibl.get("lower_hemisphere_p10", 1.0)
        if not _is_finite_num(low_p10) or float(low_p10) > 0.25:
            _hit("AT-04", f"IBL 下半球黑电平 lower_hemisphere_p10={low_p10!r} > 0.25（引发全局暗部抬灰）")
        if ibl.get("has_seam_or_pole_pinch") is True:
            _hit("AT-04", "天空盒存在 +-180 度经度裂缝或天顶极点星状捏合")

    # 4. 局内原生 HTML 表单 HUD 与 <details> 抽屉击穿审计 (AT-05)
    hud = manifest.get("hud", {})
    if not isinstance(hud, dict):
        pillar_failures.append("hud 字段必须为对象")
    else:
        controls = hud.get("controls", [])
        if not isinstance(controls, list):
            pillar_failures.append("hud.controls 必须为数组")
        else:
            for c_idx, c in enumerate(controls):
                if not isinstance(c, dict):
                    pillar_failures.append(f"hud.controls[{c_idx}] 必须为对象")
                    continue
                tag = str(c.get("tag", "")).strip().lower()
                in_play = c.get("in_active_gameplay", True) is True
                vis = c.get("visible", False) is True or (
                    _is_finite_num(c.get("bbox_width", 0))
                    and _is_finite_num(c.get("bbox_height", 0))
                    and float(c.get("bbox_width", 0)) > 0.0
                    and float(c.get("bbox_height", 0)) > 0.0
                )
                if in_play and vis:
                    if tag in ("select", "input", "textarea"):
                        _hit("AT-05", f"活跃游玩视口暴露原生 HTML <{tag}> 控件 ({c.get('id', 'unnamed')})")
                    elif tag == "button" and c.get("native_unstyled") is True:
                        _hit("AT-05", f"活跃游玩视口暴露未样式化系统默认 <button> ({c.get('id', 'unnamed')})")

        css_text = str(hud.get("css_snippet", ""))
        html_text = str(hud.get("html_snippet", ""))
        if html_text:
            if "<details" in html_text.lower() and re.search(r"<(select|input|textarea)\b", html_text, re.I):
                has_flex_body = bool(re.search(r"display\s*:\s*(?:inline-)?(?:flex|grid|block)", css_text, re.I))
                has_closed_guard = bool(
                    re.search(r":not\(\s*\[open\]\s*\)[^{]*\{[^}]*display\s*:\s*none", css_text, re.I)
                )
                if has_flex_body and not has_closed_guard:
                    _hit("AT-05", "<details> 折叠抽屉子容器设置 display:flex/grid 但缺少 :not([open]){display:none} 隐藏守卫")
            stripped_details = re.sub(r"<details\b[\s\S]*?</details>", "", html_text, flags=re.I)
            if re.search(r"<(select|textarea)\b(?![^>]*\bhidden\b)", stripped_details, re.I) or re.search(
                r"<input\b(?![^>]*\btype\s*=\s*['\"]hidden['\"])(?![^>]*\bhidden\b)", stripped_details, re.I
            ):
                _hit("AT-05", "HUD HTML 片段在折叠抽屉外直接暴露原生 <select>/<input>/<textarea> 表单控件")

    # 5. 七大支柱渲染管线、阴影、大气与合批预算审计 (AT-06 & Pillar Gates)
    pipe = manifest.get("pipeline")
    if not isinstance(pipe, dict):
        pillar_failures.append("缺少 pipeline 配置对象")
    else:
        tm = pipe.get("tone_mapping")
        if tm not in _VALID_TONE_MAPPINGS:
            _hit("AT-06", f"非法或幻觉色调映射常量 tone_mapping={tm!r}（严禁 PBRNeutralToneMapping/NoToneMapping）")
        elif tm == "AgXToneMapping":
            hemi = pipe.get("hemisphere_intensity", 0.0)
            env_i = pipe.get("env_intensity", 0.0)
            if (_is_finite_num(hemi) and float(hemi) > 0.35) or (_is_finite_num(env_i) and float(env_i) > 0.65):
                _hit("AT-04", f"AgXToneMapping 搭配过高底光 (hemisphere={hemi}, env={env_i}) 触发 P5 暗部抬灰")

        if pipe.get("aa_mode") == "fxaa":
            if not (pipe.get("output_color_transform") is False and pipe.get("fxaa_after_render_output") is True):
                _hit("AT-06", "FXAA 未在 outputColorTransform=false + renderOutput() 之后的 sRGB 显示域执行")

        if pipe.get("gtao_enabled") is True:
            if pipe.get("gtao_applied_to") == "final_lit_color":
                _hit("AT-06", "GTAO 直接乘在最终已受光颜色上抹黑直射高光（须经 builtinAOContext 仅作用于间接光）")
            elif pipe.get("gtao_applied_to") != "indirect_builtin_ao_context":
                pillar_failures.append("开启 GTAO 时 gtao_applied_to 须为 'indirect_builtin_ao_context'")
            if pipe.get("gtao_denoise_in_rtt") is False:
                pillar_failures.append("DenoiseNode 未经 rtt() 离屏物化，将在主通道过绘制片元内重复执行 17-tap 采样")

        sh_type = pipe.get("shadow_map_type")
        if sh_type == "PCFSoftShadowMap":
            pillar_failures.append("PCFSoftShadowMap 自 Three.js r186 已弃用，请改用内置 20-tap Vogel 软阴影的 PCFShadowMap")
        elif sh_type not in ("PCFShadowMap", "VSMShadowMap"):
            pillar_failures.append(f"未启用软阴影过滤 shadow_map_type={sh_type!r}")

        extent = pipe.get("arena_extent_m", 0.0)
        if _is_finite_num(extent) and float(extent) > 45.0 and pipe.get("csm_enabled") is not True:
            pillar_failures.append(f"场景尺度 arena_extent_m={extent} > 45m 但未挂载 CSMShadowNode/CSM 级联阴影")

        if pipe.get("bloom_enabled") is True:
            b_src = pipe.get("bloom_source")
            b_thr = pipe.get("bloom_threshold", 0.0)
            if b_src != "emissive_mrt" and (not _is_finite_num(b_thr) or float(b_thr) < 0.85):
                pillar_failures.append(f"全屏颜色泛光阈值 bloom_threshold={b_thr!r} < 0.85 且未走 emissive MRT 隔离")

        cos_sun = _cosine_similarity(pipe.get("sky_sun_direction"), pipe.get("directional_light_direction"))
        if cos_sun is None or cos_sun < 0.98:
            pillar_failures.append(f"SkyMesh 大气太阳向量与主方向光夹角余弦 {cos_sun!r} < 0.98（光影方向脱节）")

    batch = manifest.get("batching")
    if not isinstance(batch, dict):
        pillar_failures.append("缺少 batching 配置对象")
    else:
        dc = batch.get("frame_draw_calls")
        budget = batch.get("draw_call_budget", 150)
        if not (_is_strict_int(dc) and _is_strict_int(budget) and 0 < int(dc) <= int(budget) <= 150):
            _hit("AT-06", f"单帧 Draw Calls ({dc!r}) 超出桌面 3A 预算上限 ({budget!r} <= 150) 或数值非法")
        reps = batch.get("repeated_archetypes", [])
        if not isinstance(reps, list):
            pillar_failures.append("batching.repeated_archetypes 必须为数组")
        else:
            for r_idx, item in enumerate(reps):
                if not isinstance(item, dict):
                    pillar_failures.append(f"batching.repeated_archetypes[{r_idx}] 必须为对象")
                    continue
                cnt = item.get("count", 0)
                mode = item.get("mode", "")
                if not _is_strict_int(cnt) or int(cnt) < 0:
                    pillar_failures.append(f"batching.repeated_archetypes[{r_idx}].count={cnt!r} 须为非负整数")
                elif int(cnt) >= 8 and mode not in _BATCH_MODES:
                    _hit("AT-06", f"重复资产 {item.get('name', 'archetype')} 数量={cnt} >= 8 未采用 InstancedMesh/BatchedMesh")

    # 6. 实机 8-bit PNG 截图分位与坏像素门禁 (AT-04 / AT-06)
    frame_metrics: dict[str, float | int] | None = None
    if png_bytes is not None:
        try:
            frame_metrics = analyze_png_bytes(png_bytes)
        except ValueError as exc:
            _hit("AT-06", f"实机截图 PNG 解码失败: {exc}")
        else:
            max_p5 = float(manifest.get("max_srgb_p5", 32.0)) if _is_finite_num(manifest.get("max_srgb_p5", 32.0)) else 32.0
            min_span = (
                float(manifest.get("min_srgb_span", 95.0))
                if _is_finite_num(manifest.get("min_srgb_span", 95.0))
                else 95.0
            )
            if float(frame_metrics["magenta_pct"]) > 0.05:
                _hit("AT-06", f"截图检出材质丢失洋红像素 {frame_metrics['magenta_pct']}% > 0.05%")
            if float(frame_metrics["dead_black_block_pct"]) > 1.0:
                _hit("AT-06", f"截图检出 8x8 NaN/SSR 死黑块 {frame_metrics['dead_black_block_pct']}% > 1.0%")
            if float(frame_metrics["overexposed_pct"]) > 18.0:
                _hit("AT-06", f"截图检出大面积过曝死白 {frame_metrics['overexposed_pct']}% > 18.0%")
            if float(frame_metrics["transparent_canvas_pct"]) > 1.0:
                _hit("AT-06", f"截图检出 WebGPU 透明画布漏底 {frame_metrics['transparent_canvas_pct']}% > 1.0%")
            if float(frame_metrics["srgb_p5"]) > max_p5:
                _hit("AT-04", f"截图暗部黑电平抬灰 sRGB P5={frame_metrics['srgb_p5']} > {max_p5}")
            if float(frame_metrics["srgb_span_p95_p5"]) < min_span:
                _hit("AT-04", f"截图明暗动态跨度塌缩 P95-P5={frame_metrics['srgb_span_p95_p5']} < {min_span}")

    if anti_toy_hits:
        cap = 4.0
        verdict = "FAIL"
    elif pillar_failures:
        cap = 6.5
        verdict = "FAIL"
    else:
        cap = 10.0
        verdict = "PASS"

    return {
        "verdict": verdict,
        "max_allowed_blind_score": cap,
        "anti_toy_hits": anti_toy_hits,
        "pillar_failures": pillar_failures,
        "frame_metrics": frame_metrics,
    }


def _encode_test_png_rgba(w: int, h: int, pixel_fn) -> bytes:
    """生成带混合扫描线滤波器 (0..4) 的标准 8-bit RGBA PNG 供确定性自检。"""
    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
        return struct.pack(">I4s", len(payload), ctype) + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    stride = w * 4
    raw = bytearray()
    prev = bytearray(stride)
    for y in range(h):
        cur = bytearray(stride)
        for x in range(w):
            r, g, b, a = pixel_fn(x, y, w, h)
            off = x * 4
            cur[off], cur[off + 1], cur[off + 2], cur[off + 3] = r, g, b, a
        ftype = y % 5
        filt = bytearray(stride)
        for i in range(stride):
            left = cur[i - 4] if i >= 4 else 0
            up = prev[i]
            up_left = prev[i - 4] if i >= 4 else 0
            if ftype == 0:
                filt[i] = cur[i]
            elif ftype == 1:
                filt[i] = (cur[i] - left) & 0xFF
            elif ftype == 2:
                filt[i] = (cur[i] - up) & 0xFF
            elif ftype == 3:
                filt[i] = (cur[i] - ((left + up) >> 1)) & 0xFF
            else:
                filt[i] = (cur[i] - _paeth(left, up, up_left)) & 0xFF
        raw.append(ftype)
        raw.extend(filt)
        prev = cur
    return _PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _chunk(b"IEND", b"")


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(f"SELFTEST_FAILED: {msg}")


def _run_selftest() -> None:
    good_manifest: dict[str, object] = {
        "scene_nodes": [
            {
                "name": "coast_asphalt_road",
                "role": "road_track",
                "geometry_type": "BufferGeometry",
                "has_base_color_tex": True,
                "has_normal_tex": True,
                "has_orm_or_roughness_tex": True,
                "has_ao_map": True,
                "has_uv1": True,
                "uv_stretch_ratio": 1.15,
            },
            {
                "name": "black_pine_cluster",
                "role": "tree_foliage",
                "geometry_type": "BufferGeometry",
                "has_base_color_tex": True,
                "has_normal_tex": True,
                "has_orm_or_roughness_tex": True,
            },
            {
                "name": "UCX_car_hull",
                "role": "vehicle_collider",
                "geometry_type": "CapsuleGeometry",
                "visible": False,
                "is_collision_proxy": True,
            },
        ],
        "textures": [
            {"name": "asphalt_albedo.ktx2", "slot": "baseColor", "encoding": "etc1s", "color_space": "srgb"},
            {
                "name": "asphalt_normal.ktx2",
                "slot": "normal",
                "encoding": "uastc",
                "color_space": "linear",
                "bad_unit_normal_ratio": 0.0,
            },
            {"name": "asphalt_orm.ktx2", "slot": "orm", "encoding": "uastc", "color_space": "linear"},
        ],
        "ibl": {
            "source_is_hdr_float": True,
            "pmrem_prefiltered": True,
            "peak_linear_y": 15.2,
            "lower_hemisphere_p10": 0.0032,
            "has_seam_or_pole_pinch": False,
        },
        "hud": {
            "controls": [{"id": "arcane-card-q", "tag": "div", "in_active_gameplay": True, "visible": True}],
            "html_snippet": "<details class='match-setup-drawer'><div class='body'><select></select></div></details>",
            "css_snippet": ".body { display: flex; } .match-setup-drawer:not([open]) .body { display: none; }",
        },
        "pipeline": {
            "tone_mapping": "ACESFilmicToneMapping",
            "aa_mode": "fxaa",
            "output_color_transform": False,
            "fxaa_after_render_output": True,
            "gtao_enabled": True,
            "gtao_applied_to": "indirect_builtin_ao_context",
            "gtao_denoise_in_rtt": True,
            "shadow_map_type": "PCFShadowMap",
            "arena_extent_m": 140.0,
            "csm_enabled": True,
            "bloom_enabled": True,
            "bloom_source": "emissive_mrt",
            "sky_sun_direction": [0.52, 0.42, -0.74],
            "directional_light_direction": [0.52, 0.42, -0.74],
        },
        "batching": {
            "frame_draw_calls": 84,
            "draw_call_budget": 150,
            "repeated_archetypes": [
                {"name": "coast_pine", "count": 64, "mode": "InstancedMesh"},
                {"name": "guardrail_kit", "count": 48, "mode": "BatchedMesh"},
            ],
        },
    }

    good_png = _encode_test_png_rgba(
        64,
        64,
        lambda x, y, w, h: (
            int(6 + 225 * ((x / (w - 1)) ** 1.8)),
            int(8 + 210 * ((x / (w - 1)) ** 1.8)),
            int(10 + 185 * ((x / (w - 1)) ** 1.6)),
            255,
        ),
    )
    res_ok = audit_aaa_render_gate(good_manifest, good_png)
    _require(res_ok["verdict"] == "PASS" and res_ok["max_allowed_blind_score"] == 10.0, f"good case failed: {res_ok}")

    # 验证 AT-01..AT-06 每一类玩具缺陷均独立触发 <= 4.0 FAIL 强否决
    toy_cases: list[tuple[str, dict[str, object], bytes | None]] = [
        (
            "AT-01",
            {**good_manifest, "scene_nodes": [{"name": "pine", "role": "tree", "geometry_type": "IcosahedronGeometry"}]},
            good_png,
        ),
        (
            "AT-02",
            {
                **good_manifest,
                "scene_nodes": [
                    {
                        "name": "lane",
                        "role": "lane_ground",
                        "geometry_type": "BufferGeometry",
                        "has_base_color_tex": True,
                        "has_normal_tex": True,
                        "has_orm_or_roughness_tex": True,
                        "has_ao_map": True,
                        "has_uv1": False,
                    }
                ],
            },
            good_png,
        ),
        (
            "AT-03",
            {
                **good_manifest,
                "textures": [
                    {
                        "name": "rock_normal.webp",
                        "slot": "normal",
                        "encoding": "lossy_vp8",
                        "color_space": "linear",
                        "bad_unit_normal_ratio": 0.0581,
                    }
                ],
            },
            good_png,
        ),
        (
            "AT-04",
            {**good_manifest, "ibl": {**good_manifest["ibl"], "source_is_hdr_float": False, "peak_linear_y": 1.0}},
            _encode_test_png_rgba(32, 32, lambda x, y, w, h: (90, 92, 95, 255)),
        ),
        (
            "AT-05",
            {
                **good_manifest,
                "hud": {
                    "controls": [],
                    "html_snippet": "<details class='drawer'><div class='b'><select></select></div></details>",
                    "css_snippet": ".b { display: flex; }",
                },
            },
            good_png,
        ),
        (
            "AT-06",
            {
                **good_manifest,
                "pipeline": {**good_manifest["pipeline"], "tone_mapping": "PBRNeutralToneMapping"},
                "batching": {
                    "frame_draw_calls": 260,
                    "draw_call_budget": 150,
                    "repeated_archetypes": [{"name": "tree", "count": 32, "mode": "Mesh"}],
                },
            },
            good_png,
        ),
    ]
    for expected_code, bad_m, bad_img in toy_cases:
        rep = audit_aaa_render_gate(bad_m, bad_img)
        codes = {h["code"] for h in rep["anti_toy_hits"]}
        _require(
            rep["verdict"] == "FAIL" and rep["max_allowed_blind_score"] == 4.0 and expected_code in codes,
            f"expected {expected_code} <=4.0 cap, got {rep}",
        )

    # 非玩具级管线缺口（例如 r186 弃用 PCFSoftShadowMap）封顶 6.5 FAIL
    pillar_only = {
        **good_manifest,
        "pipeline": {**good_manifest["pipeline"], "shadow_map_type": "PCFSoftShadowMap"},
    }
    rep_p = audit_aaa_render_gate(pillar_only, good_png)
    _require(rep_p["verdict"] == "FAIL" and rep_p["max_allowed_blind_score"] == 6.5, f"pillar cap mismatch: {rep_p}")

    # 损坏 zlib IDAT 流与抽屉外裸 <select> 同样优雅拦截不抛未捕获异常
    bad_idat_payload = b"corrupt_deflate_stream"
    bad_idat_crc = zlib.crc32(bad_idat_payload, zlib.crc32(b"IDAT")) & 0xFFFFFFFF
    corrupt_png = (
        good_png[:33]
        + struct.pack(">I4s", len(bad_idat_payload), b"IDAT")
        + bad_idat_payload
        + struct.pack(">I", bad_idat_crc)
        + good_png[-12:]
    )
    rep_corrupt = audit_aaa_render_gate(
        {**good_manifest, "hud": {"controls": [], "html_snippet": "<div class='hud'><select></select></div>"}},
        corrupt_png,
    )
    corrupt_codes = {h["code"] for h in rep_corrupt["anti_toy_hits"]}
    _require(
        rep_corrupt["verdict"] == "FAIL"
        and rep_corrupt["max_allowed_blind_score"] == 4.0
        and {"AT-05", "AT-06"}.issubset(corrupt_codes),
        f"corrupt/bare-select check failed: {rep_corrupt}",
    )

    # 压缩炸弹（4 MB 零流伪装 8x8 PNG）、截断 Adler32 与尾随垃圾字节均在上限内被 decode_png_rgba8 拒绝
    small_png = _encode_test_png_rgba(8, 8, lambda x, y, w, h: (20, 40, 60, 255))
    bomb_idat = zlib.compress(b"\x00" * (4 * 1024 * 1024), 9)
    valid_idat = zlib.compress((b"\x00" + b"\x10" * 32) * 8, 6)
    for bad_stream in (bomb_idat, valid_idat[:-2], valid_idat + b"EXTRA"):
        crc = zlib.crc32(bad_stream, zlib.crc32(b"IDAT")) & 0xFFFFFFFF
        crafted = small_png[:33] + struct.pack(">I4s", len(bad_stream), b"IDAT") + bad_stream + struct.pack(">I", crc) + small_png[-12:]
        rejected = False
        try:
            decode_png_rgba8(crafted)
        except ValueError:
            rejected = True
        _require(rejected, "malformed/bomb zlib stream should raise ValueError")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="运行内置确定性自检")
    ap.add_argument("--manifest", type=Path, help="渲染管线与 HUD 清单 JSON")
    ap.add_argument("--screenshot", type=Path, help="可选 8-bit RGB/RGBA 实机截图 PNG")
    args = ap.parse_args(argv)

    if args.selftest:
        _run_selftest()
        print(json.dumps({"selftest": "PASS"}, ensure_ascii=False))
        return 0
    if args.manifest is None:
        ap.error("必须提供 --manifest <path.json> 或 --selftest")
    try:
        manifest = _load_strict_json(args.manifest.read_text(encoding="utf-8"))
        png_data = args.screenshot.read_bytes() if args.screenshot is not None else None
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"verdict": "FAIL", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    report = audit_aaa_render_gate(manifest, png_data)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
```

**依据**：[Three.js `r186` `RenderPipeline`／`GTAONode`／`CSMShadowNode` 源码契约](https://github.com/mrdoob/three.js/releases)、[W3C PNG 规范（ISO/IEC 15948 扫描线滤波）](https://www.w3.org/TR/png/)、[Nano Banana 3A 美术与反玩具红线](assets/nano-banana-3a-pipeline.md#anti-toy-blind-eval-redlines) 及 `Star-Rush-Reborn`／`MOBA-Like` 实机回传数据（2026-12-10 核实）。
