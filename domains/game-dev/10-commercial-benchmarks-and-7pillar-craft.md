# 商业实机标杆、四仓 800 轮复盘与反内卷制作方法

> **核心原则：先用真实游戏默认可玩入口、连续输入动作与品类商业标杆决定取舍；严禁拿孤立样板间单帧截图、光度代理数字或未落地的自测脚本冒充整作达标。**
> 本页汇总本机三款实战 Web3D 游戏仓（`FPS-LIke`、`MOBA-Like`、`Star-Rush-Reborn`）与现代渲染对照仓（`aaa-fps-benchmark`）累计 800+ 轮的一手成败实证，对照 Riot、Valve、Playground Games 等商业标杆，给出破除 `6.5–7.5` 平台期的工程纪律与可复用工具套件（`domains/game-dev/assets/tools/`）。

<a id="four-repo-800-round-postmortem"></a>
## 1. 四仓 800 轮一手源码与人类 AAA 零宽容复盘：为什么 AI Web3D 常卡死在玩具 Demo？

在无人值守长程循环中让 AI 持续迭代 Web3D 游戏，最危险的陷阱不是报错崩溃，而是**在缺乏商业标杆锚点（`refGood`）的自嗨打分里误以为拿到了 `7.4–8.2/10`，实则被人类资深 AAA 开发者一眼看穿为 `<5.5–6.0` 的粗糙玩具 Demo**（2026-12-18 人类零宽容校准后，收紧标尺的 `ultra-vision` 对 `FPS-LIke` R821 与 `MOBA-Like` R858 同步回落至 `6.4 FAIL`）。

下表由本仓 [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) **v15**（双态 `--selftest` `56/56 PASS`）对五座本地仓库/样板只读实测并结合最新盲评回执汇总（2026-12-19，零跨仓写入）：

| 仓库与人类 AAA 真实标尺 | 他仓已采用本仓方法 vs 代码实测（分开记录） | 真实踩中的「玩具感与内卷死胡同」 | 他仓已验证修复与本仓新工具破局门槛 |
|---|---|---|---|
| **FPS-LIke**（人类 `~5.5–6.0`；**R941 `6.4/10 FAIL`**；R942–957 `UNREVIEWED`） | **【已采用+反哺】** R1028 实测 `sim` `1,999L/19f` vs `render` `19,233L/55f`（**`9.62×`**，`0.0 MiB` 死资源、`3` 死文件/`28L`）；R947–R957 Draco6、扩边、WebP 双门禁、`accessors[].count` 门禁 #21 与拆分 `courtyard-props-dressing.ts`（`-59.2%`） | R1028 `audit v15` 检出 `1` 处 `stackedAdditiveMuzzleBloomWhiteouts`；`street_lamp_01_arm_1k` 共享玻璃陷阱；`m4a1.glb` 外链误删；R942–957 连续 `ultra-vision` 超时 | 【R955–R957 已验证】R955 `47.01→26.58 MB`；R957 `30/30` GLB `maxSingle=106,949 <= 120k`/`totalUnique=522,126 <= 600k`/`28.87 MB <= 32 MiB`，`build 740ms` + `21/21` + `@gpu 19/19 PASS`（`58.6 FPS, p95=16.8ms`） |
| **MOBA-Like**（人类 `<5.5`；R974–R982 `5.8`；R983 `5.4`；R984 **`6.4/10 FAIL`**；R986–R987 `UNREVIEWED`） | **【已采用+回传】** R1028 实测 `sim` `9,886L/22f` vs `render` `21,524L/72f`（**`2.18×`**，`19` 死文件/`1,376L`、`20` 死资源/`3.21 MiB`）；R972–R987 采纳 `alphaTest=0.19`、二分隔离、扩边、真 Z-Height、BSP 石板、有机破损路缘簇与亚泛光 VFX 甜点 | R1028 `audit v15` 检出 `7` 处 `negativeMipBiasTerrainShimmers` 与 `1` 处 `nonPhysicalDynamicLightDecays`；① 历史圆形污斑真源：`terrain_ao_2k.png` 黑洞叠合圆盘；② 6-step POM 高帧耗；③ `clarityV2` 塔基 AO `opacity=0` | 【R984–R987 实测】R984 冲至 `6.4/10 FAIL`；R986 BSP 石板+单步微视差+塔基 AO（`opacity=0.88`），5v5 `p95 22.7→17.0ms / 84.7 FPS`；**R987** 亚泛光 3D VFX（`PointLight=115.0`，`meanLuma 80.04→80.41`）+ `0` 采样器微磨损 + `+160` 草丛（`1 DC`），5v5 **`75.2 FPS / p95=17.6ms / 218 DC / 4.30M tris / 0 err`**（`UNREVIEWED`） |
| **Star-Rush-Reborn**（人类实判 `<5.5` 画风割裂偏塑料） | **【待采用 v15 修复】** 驾驶模拟 `1,497` 行 vs `10` 渲染模块 `10,132` 行（`6.77×`，`148` 处补丁）；v15 检出 `:831` `2` 处反向 `smoothstep` 与 `4` 处超单位反照率 | ① `:2942,2958` `setRGB(1.32) * 1.36` 超单位岩壁泛粉白；② R818c 蹭栏胎烟无软深度切穿护栏与车盖（`7.6→7.2 FAIL`） | 【他仓实测】R818 `bmesh` 叶岛抽稀放大 `2.1×` 保 `60 FPS`；下一步钳反照率 `<=1.0`、修 `:831` `smoothstep` 并校准 `Game Loop` 三跑法 |
| **aaa-fps-benchmark & 本仓 P0 样板**（对照与冻结门禁） | **【单调锁存】** `aaa-fps-benchmark` `125` 行管线（`0` 补丁）；冻结 `audit v15`/`uv2_kit v12`；R1012 `8/8` 岩石扩边；R1016 真 3 轴 Triplanar+岸沫；R1022 八边形尖艏帽+`leaf_stride=6`；**R1026 `>25m` 树 LOD1 分距实例化** | R1015 `6.4/10 FAIL`；R1023 `206.26M tris`（`46.7–51.1 FPS`）；R1024 `135.68M tris`（`59.6–64.8 FPS`）仍为 R1016 `2.59×`，根因：`324/340`（`95.3%`）`>25m` 远树仍载 LOD0 占 `16.09M / 25.68M` 1-pass 面 | **【R1026 实测恢复】** 保留 `16` 棵 `<=25m` 近景密树冠与八边形尖艏帽(`+432 tris`)，`324` 棵 `>25m` 远树切 `tree_*_lod1.glb`（`9,873`/`7,102 tris`），RTX 5070 压至 **`56.62M tris (-58.3%) / 82.5–98.9 FPS`（近景 `p95=10.3ms`）/ `23 DC / 0 err`**（`meanAbsDiff=3.168–4.589`，`UNREVIEWED`） |

### 1.1 为什么「无人值守静帧打分」既掩盖玩具感又卡死在 6.5–7.5？（五大机理与破局分层）

结合 [第十四批清零重构虚假通关复盘](../../docs/collaboration/demo-trial-20261117.md#fourteenth-batch-plan-a-rebuild)、人类 AAA 开发者零宽容复核与 v4 回执门禁实测，单靠静帧循环存在五道死锁：

1. **无商业标杆锚点的评委分膨胀（Unanchored VLM Inflation）**：不传入同品类真实商业实机标杆（`refGood`）时，视觉大模型会被“有 HDR 天空、有 Bloom、无报错”欺骗打出 `7.4–8.2`，掩盖了笔直方块河道、低模贴墙拉伸与材质拼凑感；一旦接入零宽容商业锚点与人类美术总监视角，真实得分立刻显形为 `<5.5–6.4`。
2. **开环瞬态脱靶与跨页签串台污染反馈闭环（Open-Loop Capture & Eval Contamination）**：用固定 `sleep` 抓拍 `50ms` 枪口焰或 5v5 团战，常把 `ok=false`、`p95=33.3ms` 主机争用（`FPS-LIke` `r820f`）、`playerHit=false` 无飘字帧（`MOBA-Like` `r856b`）甚至 `reusedTab` 抓回其他游戏的旧 DOM（`FPS-LIke` R774 误收 `02-skirmish-combat.jpg` `4.5` 分）直接送入下一轮决策，诱导 Agent 错误回滚有效改动。**必须在工作流中串联 `game_repo_anti_involution_audit.py --verify-capture` 与 `--verify-eval` 双重门禁**（本轮对 8 份真实历史回执回测 `8/8` 精准区分放行与拦截）。
3. **阻力最小补丁偏置（LLM String-Patch Bias）**：改 `.ts` 字符串注入 `onBeforeCompile` 只需 10 秒，而重做三维倒角、烘单张 ORM 图集或修关卡几何需要跨工具链；无门禁拦阻必然叠出 200 处 GLSL 创可贴。
4. **静帧与单视角完全失明于「时间域」与「博弈策略退化」**：静帧既测不出 3P 转身抬头变低头与松键代数瞬移，也测不出“全程蹭护栏比干净漂移更快”（见 [`awesome-gamedev-agent-skills` Game Loop](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) 对抗试玩原则）。
5. **半吊子写实拼盘恐怖谷与局部光度古德哈特定律**：把 `351k` 面扫描树、程序化平滑坡面、生硬 CAD 盒子与 `ctx.arc` 示意图小地图拼进同一画面，人眼会以最高精度扫描件为基准将周围一切低频元素判为廉价玩具。

**破局的唯一路径是严格执行「四层架构分工」**：
- **第 0 层（Gameplay & 3C 灰盒层）**：先锁死固定步长规则、二阶弹簧 3C、Hitstop/音画反馈与核心遭遇循环（过 [`02` 有符号真实按键探针](02-verification-and-playtesting.md#handling-regression) 与 [`06` 12 帧相空间轨迹门禁](06-indie-roadmap.md)）。
- **第 1 层（量化 Art Bible & 离线资产层）**：按视距锁死色板、明度差与粗糙度分带；所有 `.glb` 进引擎前过 Blender 4.5 减面/烘焙/骨骼标准化与 [`game_b_glb_preflight.mjs`](assets/tools/game_b_glb_preflight.mjs) 离线一票否决。
- **第 2 层（引擎无关工业资产 × 单真源 WebGPU/TSL 渲染层）**：资产严守 `glTF 2.0`（`TEXCOORD_0` 平铺 PBR ＋ `TEXCOORD_1` `UV2` Cycles Lightmap GI ＋ 标准骨骼），实战锁死 `WebGPURenderer + TSL` 高频迭代（未来零重做迁 Unity 6 / UE 5.8），用 [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) 强制废弃即删。
- **第 3 层（多帧连续动作 & 商业标杆实玩验收层）**：在默认可玩入口、最重交火机位采集连续动作序列与打乱顺序的 A/B 对照包（[`game_b_playable_ab_harness.mjs`](assets/tools/game_b_playable_ab_harness.mjs)），只有具备实玩连续操作与商业标杆对照的整体验收才允许计为整作质量分。

## 2. 商业实机标杆一手拆解（严格区分观察、推断与未观看）

下表仅记录本端实际读取的官方工程文档、论文与公开仓库；凡内嵌视频未直接播放画面像素的，均如实标注**未观看视频**（原核实日期：2026-12-12）。

| 商业标杆与一手来源 | 核实范围 | 可直接复用的核心制作纪律 | 对照本机三款案例的收口重点 |
|---|---|---|---|
| **Riot《Clarity in League》**（[官方 Dev 博文](https://www.leagueoflegends.com/en-us/news/dev/clarity-in-league/)） | 正文观察（2026-12-12） | ① 信息层级严格排序：大招/硬控 > 常规伤害 > 装饰；② **仅凭纯黑剪影须一眼辨认英雄朝向与力量来源**；③ 特效边界与实际碰撞判定框严格对齐 | `MOBA-Like`：在 Blender 离线放大肩甲/武器剪影并烘焙顶光渐变，压暗中路石板噪声，确保 5v5 混战一眼分清阵营与危险区 |
| **Riot《ArtEdu Ep.7: Visual Effects》**（[官方页](https://www.riotgames.com/en/artedu/visual-effects)） | 正文观察；**内嵌视频未观看**（2026-12-12） | **VFX 的最高原则是克制（Restraint）**：特效服务于战斗可读性而非堆满屏粒子，同一角色全套技能须共享统一的形状与色彩签名 | `MOBA-Like` / `FPS-LIke`：禁用 32px 纯白噪点粒子与均匀 26 条放射星芒贴片，改用低数量高辨识度手绘符文贴花与非对称重力火屑 |
| **Riot《The Art of VALORANT Map Environments》**（[官方 Dev 博文](https://playvalorant.com/en-gb/news/dev/the-art-of-valorant-map-environments/)） | 正文观察（2026-12-12） | ① 灰盒→白模→美术全程每周试玩；② **场景永远服从对枪可读性**：角色视线高度（`0.95–2.15m`）墙面保持干净中明度，高频涂鸦与装饰抬高至视线带以上；③ 重复建筑件 GPU Instancing 合批 | `FPS-LIke`：墙根返潮污渍严格控在 `<=0.45m`，近景转角用 Blender 三维倒角壁柱替代高开销 4 步 POM，保持对枪视线带干员剪影锐利 |
| **Valve《Illustrative Rendering in Team Fortress 2》**（[NPAR 2007 PDF](https://steamcdn-a.akamaihd.net/apps/valve/2007/NPAR07_IllustrativeRenderingInTeamFortress2.pdf)） | 论文引言与摘要观察（2026-12-12） | 为多人高速对抗设计风格化光照：用强区分剪影、漫反射半兰伯特扭曲（Diffuse Warping）与受控视角边缘光保证明暗区皆可秒级索敌 | `MOBA-Like` / `FPS-LIke`：风格化角色锁低金属度（`<=0.25`）防漫反射坍缩发黑，收紧 Fresnel 幂次（`~3.5–3.8`）防躯干泛粉发白 |
| **GDC《Motion Matching》**（[GDC Vault 摘要](https://gdcvault.com/play/1023280/Motion-Matching-and-The-Road)） | 摘要观察；**演讲视频未观看**（2026-12-12） | 同时匹配当前骨骼速度姿态与未来预测轨迹，消除传统状态机生硬切帧 | [本端推断] Web 端在无大型动捕库时，须用清晰优先级状态机＋短淡入淡出＋`blender45_threejs_bridge.mjs` 四元数共轭杜绝同权抢骨与停步僵直 |
| **《Forza Horizon 5》官方技术介绍** & **《LibreCorsa》开源赛车**（[Forza.net](https://forza.net/news/welcome-to-forza-horizon-5) · [GitHub](https://github.com/librecorsa/librecorsa)） | 正文与 README 观察；**视频未观看、LibreCorsa 未实玩**（2026-12-12） | 实采 HDR 天空、多地貌自然过渡、车漆清漆反射；*LibreCorsa*（AGPL-3.0 仅鉴工程方法）采用 `500 Hz` 固定子步物理、随车速衰减键盘转向、赛道渲染压缩不改物理碰撞网格与大资产独立静态托管 | `Star-Rush-Reborn`：已落地 `computeSpeedSensitiveKeyboardSteer` 与静态高模按需托管；下一步须消除海岸裸坡与道路的生硬切边并减面远景大树 |
| **Three.js 2026 `RenderPipeline` 与 MRT 指南**（[Three.js Roadmap](https://threejsroadmap.com/blog/the-complete-guide-to-threejs-post-processing-in-2026)） | 正文与代码观察（2026-12-12） | `EffectComposer` 跨 Pass 无法共享法线/深度（需 `overrideMaterial` 重绘整场 `2–3×` DC）；`WebGPURenderer` + `RenderPipeline` 通过 `scenePass.setMRT(...)` 单次几何遍历同时输出颜色、法线、粗糙金属度与速度 | 直接解释了三款 WebGL2 案例为何在 AO/反射上捉襟见肘，以及新高画质 Web3D 项目为何应直接采用 `RenderPipeline` 4-MRT 底座 |

### 2.1 三品类技术拆解字幕实核与迁移边界

> **诚实核查边界**：以下三条视频仅读取了带 `[HH:MM:SS]` 时间戳的英文字幕与章节结构（2026-12-12 核），**未逐帧观看视频画面像素**，严格分列字幕观察、迁移推断与本机差距：

| 品类与字幕来源 | 字幕实核要点（2026-12-12） | 独立游戏／Web3D 迁移准则 |
|---|---|---|
| **竞速**：Digital Foundry《[Forza Horizon 6 PC Tech Review](https://www.youtube.com/watch?v=sbXRoQnyYvk)》（`04:04–22:20`） | 着色器预编译消除首跑卡顿；车体几何 LOD 极省帧率但降档肉眼明显，**真正吃掉 GPU 的是远景植被几何密度与高分辨率反射** | 主角赛车保持高精倒角与清漆，把性能优化重锤砸在**背景树木 Blender 离线减面（`351k → 18k`）与反射探针分辨率/更新频率分级**上 |
| **MOBA**：VFX Apprentice《[League of Effects Breakdown](https://www.youtube.com/watch?v=YAEK3LWeONQ)》（`02:15–18:55`） | 每个技能严格拆为 **蓄力前兆（Buildup）→ 释放爆发（Cast）→ 飞行弹道（Projectile）→ 命中结算（Impact）** 四拍，且地面判定框外沿清晰、中心留白不遮挡脚底 | 技能特效必须与 `sim` 帧数据四拍对齐；地面 AoE 用“暗墨外晕＋清晰符文边＋透明中心”手绘贴花，严禁铺不透明亮色圆饼盖住英雄接触影 |
| **战术 FPS**：Riot《[Creating VALORANT Key Art Ep.5](https://www.youtube.com/watch?v=brjk26jHZeA)》（`40:28–48:30`） | 造型语言锁定**硬朗矩形、直角与三角形**，减少软泥状曲线；仅在大体块转折处加克制边缘光，靠明度对比而非碎纹理拉开前后景 | 单人做战术射击优先学 *VALORANT* 的**硬朗几何块面＋干净明度分层**，切忌用未重拓扑的泥糊文生 3D 网格充当第一人称近景枪械 |

## 3. 七维制作纪律与可复用工具套件映射

工具与生成模型只是手段，最终只按**真实默认可玩机位的连续操作观感与手感**验收。下表将商业标杆特征与本仓 `domains/game-dev/assets/tools/` 零构建依赖工具链一一绑定：

| 维度 | 可直接执行的工程纪律 | 本仓可复用工具与模块入口 | 验收门禁（先默认机位，再跨场景复验） |
|---|---|---|---|
| **0. 架构反内卷与零死重打包** | 强制 `sim/` 只读快照驱动单一 `render/` 管线；清退旧代、反向 `smoothstep`、`>3` 层枪焰、超单位 PBR 反照率、未滤武器 `Box3`、无纹理 `bmesh` 挂件与湿介电漏抬 `specularIntensity` | [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) **v15**（双态 `--selftest` `56/56 PASS`，涵盖三十陷阱含 Trap 29–30） | 里程碑前跑 `--repo <path>`，送审前后必跑 `--verify-capture --require-player-in-frame` 与 `--verify-eval --expected-score <score>` |
| **1. Art Bible 与离线资产** | 先定色板与粗糙度区间（织物 `0.82..0.94` vs 护具 `0.38..0.64`，暗金属 `sRGB >= 56`）；远景堡垒/大树必走离线 `LOD1` | [`game_b_glb_preflight.mjs`](assets/tools/game_b_glb_preflight.mjs)、[`blender45_modular_fort_lod_builder.py`](assets/tools/blender45_modular_fort_lod_builder.py)、[`blender45_foliage_island_lod_builder.py`](assets/tools/blender45_foliage_island_lod_builder.py) | 导出 GLB 必过 `TANGENT+UV0`、非平坦 `COLOR_0` 与多材质保树干校验（剪影待实机盲审） |
| **2. 剪影造型与战斗可读性** | 角色与地面明度差 `>= 22%`；视线带背景控饱和度（`sat <= 0.38`）；`>20m` 俯视英雄离线夸大肩甲/武器 `1.3×`；世界血条与地面指示圈按透明队列分层零互遮 | [`game_b_core_client_kit.mjs`](assets/tools/game_b_core_client_kit.mjs)（`applyEyeLevelClarityMaterial`、`resolveWorldOverlayClarity`） | 5v5 团战／庭院对枪连续录屏下秒级辨认阵营、朝向、施法前兆与残血状态 |
| **3. 骨骼运动与有符号 3C** | Blender `+Y` 骨轴必走四元数共轭驱动；3P 俯仰与赛车转向必过有符号世界方向断言；键盘转向随车速衰减；开火/换弹与移动按优先级互斥占骨 | [`blender45_threejs_bridge.mjs`](assets/tools/blender45_threejs_bridge.mjs)、[`game_b_client_runtime.mjs`](assets/tools/game_b_client_runtime.mjs) | 真实键鼠跑完起停、转身 `[0, π, -2.15]` 抬头低头、换弹打断恢复与高速漂移回正 |
| **4. 离线断微法线 GI、2D 势流河道与采样/烘焙/多帧门禁** | 静态场景用 `--input-glb --indirect-only --draco` 烘 `TEXCOORD_1` 纯间接光与独立 `ao_map.png`；河道用 `bake-river-flowmap --upscale 2..4`；提交前过 `audit-webgl2-samplers`＋`audit-scene-prop-lod`＋`audit-bake-script`＋`audit-capture-sequence` | [`blender45_uv2_lightmap_gi_and_flipbook.py`](assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py) **v12（双态 `75/75 PASS` 冻结）**、[`webgpu_tsl_baked_gi_water_benchmark.mjs`](assets/tools/webgpu_tsl_baked_gi_water_benchmark.mjs)（`8/8 PASS`） | 离线必验 `<=16` 槽零复绑/零循环 `new NodeMaterial`、`ShaderNodeMix` 数值槽 `6/7/2`、直审 `shots` 拦 `hp<=0`/`<110px`/`losClear=false` |
| **5. 空间音频与优先级混音** | 关键战斗提示（前兆/命中/脚步/胎噪）走分层 CC0 母带＋Web Audio `HRTF`＋互质音高洗牌袋；高优事件对环境铺底做 `-4.5 dB` Ducking | [`game_b_core_client_kit.mjs`](assets/tools/game_b_core_client_kit.mjs)（`AudioPriorityBus`）、[`audio.md`](assets/audio.md) | 连续 5 次触发零机械重音，混战中关键大招与受击声清晰穿透 |
| **6. 默认相机与最重交火性能** | 严禁拿出生点空载帧率或展台特写充数；推进至最重多单位交火机位测原始 rAF `p95 <= 16.8ms`，重复几何强制 `InstancedMesh` 且低矮小道具关 `castShadow` | [`game_b_playable_ab_harness.mjs`](assets/tools/game_b_playable_ab_harness.mjs)、[`game_b_ab_cli.mjs`](assets/tools/game_b_ab_cli.mjs)、[`game_b_isolated_ab_recorder.mjs`](assets/tools/game_b_isolated_ab_recorder.mjs) | 关截图测最重交火稳 60+ FPS，跨机位 `RMSE >= 0.04` 防相机锁死，双序打乱 A/B 盲评胜出 |

## 4. 高频引擎与资产排雷速查表（四仓血泪实证精炼）

下表浓缩四仓在 Three.js `r186+`、Blender `4.5.16 LTS` 与自动化采集中踩出的最高频真故障（去掉过程流水账，只留根因与一招根治法）：

| 故障现象 | 真实物理／引擎根因 | 强制根治方案 |
|---|---|---|
| **Blender 4.5 无头导出模型全平直折痕，或 Cycles 金属贴图烘成死黑** | `--background --factory-startup` 下 `shade_auto_smooth()` 静默返回 `CANCELLED`；Cycles `bake('DIFFUSE')` 会乘 `(1 - Metallic)` 把高金属反照率压成 `0` | 直接在 `BMesh` 设 `f.smooth=True` + 二面角锐边 + `WEIGHTED_NORMAL(keep_sharp=True)`；BaseColor 统一走 `Emission -> bake('EMIT')`；`use_empty=True` 后烘 AO 前必先建 `scene.world`；导出显式设 `export_vertex_color='ACTIVE', export_attributes=False` 防哑白 `COLOR_0` |
| **角色四肢翻转 `180°`、转身抬头变低头、停步卡在跨步中间帧** | 直接覆写含 Blender `+Y` 绑定四元数的骨骼；3P 根转 `π` 后未共轭直接 `rotateX(+pitch)`；姿态缓存漏判 `moving/strideBlend` 归零 | 统一用 `blender45_threejs_bridge.mjs` 执行 `q_local = inv(parentBindQ) * deltaQ * parentBindQ * bindLocalQ`；接入 `verifySignedAimOffset` 与 `PoseCacheDirtyTracker` |
| **D3D11 着色器冷编译卡死 `>50s`，或近景墙面法线反向／掉到 `30 FPS`** | 在带 3 级联 `CSM` 的 `MeshPhysicalMaterial` 内重复 5 次展开 `exp()` 引爆 FXC 寄存器；无行列式符号的 `dFdx/dFdy` 压反掠射墙法线；4 步 POM 每像素多采 5 次 2K 图打穿 `16.7ms` | 高度权重改单次代数 `pow8`（冷编译 `3006→645ms`）；墙面用带符号切线 TBN＋最多 2 步近景 POM，真凹凸转角直接换 Blender `6k` 面三维倒角壁柱/隅石 |
| **水面成死白高光板或纯色蓝漆，车辆四轮悬浮** | `Water.js` `getNoise` 内部除以 `103` 致小河道无波纹，且 `onBeforeRender` 隐藏全部岸岩后 `mirrorSampler` 只映过曝夕阳天空；矩形车底 AO 用圆形 `length(p)` 淡出擦掉了四角轮胎影 | 小尺度河道噪声坐标乘 `24×`，反射 Pass 保留低模岸线/拱桥暗剪影并加河床吸收；车底接触 AO 改用圆角矩形 `max(abs(x), abs(y))` 淡出覆盖四轮接地处 |
| **不透明血条被透明技能圈遮挡，或 `OutputPass` 后叠加特效过曝裁切** | Three.js 严格先画全部 `transparent:false` 再画 `transparent:true`（无视 `renderOrder`）；8-bit sRGB 输出帧缓冲后叠 `AdditiveBlending` 直接截断 `>1.0` | 世界顶层血条设 `transparent:true, depthTest:false, renderOrder:40`；发光指示与枪口火光必须留在 HDR 线性通道（色调映射之前），且弹壳设 `emissive=0` 靠 `envMapIntensity` 反射防糊成黄斑 |
| **官方 `ferrari.glb` 驾驶员穿出右尾灯，或 `GTAOPass` 误唤醒隐藏 `Reflector` 翻倍 DC** | `ferrari.glb` 中 `"wheel"` 节点实为右后轮 `rim_rr` 子网格；把 `visible=false` 的平面镜放进 `GTAOPass` 显隐恢复列表会在首帧后被强制设回 `visible=true` | 外部模型挂点先核子网格世界包围盒（左舵用 `rim_fl/rim_rl` 插值定位）；离屏 `Reflector` 严禁放入全场景遍历恢复数组，改在预热或受控帧显式单次调用 |
| **反向 `smoothstep`、超单位 PBR 反照率、未滤武器 `Box3`、无纹理 `bmesh` 蒙皮挂件或湿石漏抬镜面强度** | 简写/TSL 反向 `smoothstep`；非自发光 `.color.setRGB(>1.04)`；整树 `Box3` 含武器；纯色 `bmesh` 挂骨骼；湿带只降 `roughness` 漏抬 `specularIntensityNode` | 跑 `game_repo_anti_involution_audit.py` v15（`56/56`）：漫反射 `<=1.0`，`Box3` 排除武器，删无纹理 `bmesh` 挂件，湿带同步拉升 `specularIntensityNode` |
| **重烘穿模、N-gon 静默丢 `TANGENT`、`ShaderNodeMix(RGBA)` 变灰、闭合块 `inside` AO 归零或双绑压黑** | 含 `>=5` 边形 N-gon 调 `export_tangents=True` 静默丢弃切线；`ShaderNodeMix(RGBA)` 绑字符串隐藏浮点槽；闭合块 `AO(inside=True,only_local=True)` 全压 `0.004` | 导出前必跑 `bmesh.ops.triangulate` 并断言 glTF `"TANGENT"`；接入 `uv2_kit v12` 强制 `ShaderNodeMix` 槽 `6/7/2`、跨块 AO 设 `only_local=False` 并分拆 `lightmap_gi` 与 `ao_map` |
| **28–35m 俯视沿用 FPS Toksvig 抹平法线、运行时覆写吞掉重烘、LOD1 误选 raw 源档或低掩体强耦合锁头** | MOBA 沿用 `smoothstep(12,38)` 抹平 `58–62%` 2K 法线；`cc0-arena-props.ts` 残留旧 `normalScale/aoMapIntensity` 覆写；对 raw `351k` 源档减半反高出运行时 Draco `4.17×`；低掩体遮挡躯干触发 `!bodyVisibleIds` 强制锁头 | 俯视 Toksvig 外推至 `42–86m`（上限 `0.32–0.34`）；Blender 重烘必查并清理运行时材质覆写；跑 LOD1 前必核运行时 GLB 面数；AI 掩体站位变更必跑 `600` 局多 seed 批测 |
| **WebGL Shader Error 1282（`metalnessFactor` 未声明）、`Bloom` 阈值杀死 HDR 特效、1P 微法线 Nyquist 闪烁或 9 帧锁脚滞空** | Three.js `r186` 中 `#include <roughnessmap_fragment>` 先于 `<metalnessmap_fragment>`，`metalnessFactor` 尚未声明（`MOBA-Like` R971）；`UnrealBloomPass` 阈值 `2.45` 吞没 `1.68–2.15` 法术辉光（R970）；1P `520` 频 `beadN` 触发像素闪烁、`1.05m` 解析 AO 叠乘 Cycles `2K aoMap`（`FPS-LIke` R942）；仅对 `9` 个稀疏关键帧锁脚因 Bezier 插值滞空（R943） | 联合粗糙/金属分档一律注入 `#include <metalnessmap_fragment>` **之后**；Bloom 阈值压至 `1.18`、塔基 AO 裙边扩至 `9.6m`；删 `520` 频微法线改三平面 `0.045`/`rough>=0.32`、建筑改 `0.18–0.20m` 窄缝 AO；奔跑动画改 `1..25` 逐帧 `depsgraph` 锁脚（误差 `<0.8mm`） |
| **盲评通道超时时陷入「盲调着色器」、忽略采集退步或放任打包死重** | `ultra-vision` `60s` 超时若继续微调 GLSL 会无复核污染基准；若同时叠加采集耗时翻倍（`FPS-LIke` R944/R944b `86.4s→164s`, `19/19→18/19`）、连续 9 轮缺全量 `npm test`（`MOBA-Like` R973）及 `web-dist` 退役/双份 GLB 堆积（`11MB+` / 双份 `arcane-shrine`），假性回归会掩盖真实改动 | 盲评断档期**严禁盲调着色器**，按优先级清三债：① 采集门禁止血（排查耗时翻倍与 ROI 误判）；② 补跑全量 `npm test`/smoke 与 `headkill`/弹壳落石等确定性 3C 视听反馈；③ 清理 `web-dist` 退役与双份冗余 GLB 恢复单真源打包 |
| **树冠 `alphaTest` 过低掉帧或过高呈塑料碎块，及路缘硬切/黑影扁平** | `alphaTest 0.14/0.13` 触发大量半透明过绘（`a1dbv` R979 跌至 `51.1 FPS`）；而 `0.40` 过狠裁秃叶片；碎石路与草皮直贴、阴影缺天光冷色填充呈死黑（`MOBA-Like` `r970` Blocker #5） | **锁甜点 `alphaTest=0.19`（远景 `0.16`）**＋`vLeafWorldPos` 世界空间色彩/SSS 微差（`MOBA-Like` R972 零新增 GLB 扩至 `18+17` 群落/`84` 蕨/`305` 草簇，`+` `|z|=7.15..9.50` 路缘过渡草簇贴合碎石，`97.1 FPS / p95=15.1ms / 225 DC`）；同步抬升冷蓝暮光阴影天光（`shadow.radius 2.65→3.15`, `env 0.50→0.56`, 日照填充比 `>=5.5`） |
| **Blender 导出前新建空白 runtime 材质静默覆盖 `Roughness=0.50` 致石/地发蜡** | Blender `Principled BSDF` 默认 `Roughness=0.50`，若导出前重建空白材质未显式赋值，源材质风化粗糙度被覆盖（`a1dbv` R992 捕获 `BridgeStoneWall.001` `0.500 < 0.55`） | 导出前对 runtime 占位材质显式写死 `Roughness`（地形 `0.90`、石桥 `0.86`、`Metallic=0.0`），并重跑 `art_bible_pbr_consistency_gate.py`（R992/R993 升至 **`23/23 PASS`**）；重烘后务必串联 `LOD1` 减面 props（R993：`160.07M→52.37M (-67.3%)`，`03_overview p95 30.0→20.2ms`） |
| **LOD1 构建器默认漏开 Draco 致体积反涨，及松散 `.gltf`／贴图黑边绕过 PBR 审计** | `bpy.ops.export_scene.gltf` 默认不启用 Draco（`FPS-LIke` R947）；仅扫 `.glb` 的门禁会放过 PolyHaven 松散 `.gltf + .bin` 重型道具（`FPS-LIke` R948：`potted_plant_01` `176,226 tris`，前 6 项 `355,638 tris`）；仅扫标量 `roughnessFactor=1.0` 会漏过贴图内嵌的 `0` 粗糙度 UV 黑边（`MOBA-Like`/`a1dbv` 共享的 `rock_moss_set_02_rough_1k.jpg` 有 **`22.2%` 像素 `<=2/255`**、`76.8%` `>=128/255`） | 两款 LOD1 构建器默认开 Draco（`level=6, pos=14, norm=10, uv=12, image_format='AUTO'`）；**`art_bible_pbr_consistency_gate.py`（当前 `17/17 PASS`，含 `missing_external_uri` 与 `EXT_texture_webp.source` 回退）支持 `.glb`、松散 `.gltf + .bin` 及 `--sample-textures`，跨仓实扫 `53/53` 份（`errors=0`, `sampledMats=60`, `9` 处 `texture_roughness_low_p10` 警告均命中 `rock_moss_set_01/02`）——导入/烘焙时须用 `uv_gutter_margin_dilator.py`（`--threshold 12`, `skip_shared_glass=True`）填平 UV gutter** |
| **纯运行时 GLSL 微调卡死 `5.8/10` 天花板（伪 POM / 植被矫枉过正 / 逐点猜删贴花）** | `MOBA-Like` R974–R978 慢环实证连续 4 轮 `5.8/10 FAIL`：① **伪 POM 陷阱**（无独立 Height/Displacement 图时用 `roughnessMap.r * 0.56 + luma * 0.62` 伪造高度并在双正交网格采同一 albedo，调 UV 频次 4 轮零增益）；② **植被去剪影矫枉过正**（球形法线混至 `0.72`＋抬 AO 底限 `0.22→0.42`＋关 `Cc0SmallTree` `castShadow`，立刻反转为过度平滑塑料感＋缺接触 AO）；③ **逐点猜修贴花低效**（连删 5 处径向斑与塔/道具/弹坑圆盘后 `07c` 仍留 1 处圆斑） | **触发 2 轮停滞即禁纯 shader 微调**：① 视觉顽疾必须先做**图层二分屏蔽隔离（Layer Binary-Search Isolation）**定位源图层，再改源资产；② 石板立体感回 Blender 4.5 离线烘焙真高反差位移高度图；③ 植被保持哑光粗糙度（`0.82–0.94`）＋烘焙冠层内 AO＋`alphaTest=0.19` 甜点，严禁抹平法线与阴影 |

## 5. `aaa-fps-benchmark` 三轨诚实标尺：WebGPU/TSL 的真实上限与未过关项

对照本机独立标杆仓 `aaa-fps-benchmark` 一手实测回执（`track-a-cyber-receipt.json`、`ab_cyber_vs_threejspunk_v2.json`、`blind_review_track_a_v3.json`、`tracks-bc-receipt.json`，2026-12-17～18 只读核实），必须同时看清现代渲染管线的**巨大红利**与**不可替代项**：

| 对照轨道 | 技术与资产构成 | RTX 5070 `1080p` 实测结果 | 必须遵守的诚实边界 |
|---|---|---|---|
| **Track-A（上限探路轨）** | 艺术家高精度清权 MIT/CC-BY/CC0 资产 ＋ `WebGPURenderer` 4-MRT `SSGINode + BloomNode + TRAANode`（`125` 行管线） | 稳锁 `100.0 FPS (p95 10.2ms, 0 err)`；双序盲评 `2:0` 胜泛雾对照；**场景 Lookdev `C3=8.0 PASS`（赛博雨夜）、`C4=7.8 PASS`（工业港）** | **整作仍未通关**：同份盲评中 **`C1=4.5 FAIL`**（换弹左手抓上护木未握弹匣）与 **`C2=4.0 FAIL`**（开火枪焰、曳光与 5.56mm 抛壳同框未对齐）。证明 **WebGPU 一步拉满光影，但救不了骨骼 IK 与战斗帧时序** |
| **Track-B（Blender 4.5 自研资产轨）** | Blender `4.5.16 LTS` 无头原创建模、UV、2K 烘焙、16–19 骨绑定 ＋ 现代 PBR 运行时 | `tracks-bc-receipt.json` 锁 `100.0 FPS`；本仓原创 P0 干员（`4.91 MiB`，4 区骨骼壳层 UV ORM 粗糙度跨度 `0.67 >= 0.42`）双场景样板盲评由 `6.4` 升至 `7.6/10 FAIL` | 诚实量化了“程序驱动 Blender 自建角色”与顶尖手工雕刻角色的剩余差距（衣褶锐度、座舱剪影等）；在下游游戏实装前统一标 **待采用** |
| **Track-C（零外部资产纯代码轨）** | `externalAssetRequests = 0`，100% 程序化几何与着色器纹理 | 锁 `100.0 FPS (p95 10.1ms)`，包体极小 | 仅作零依赖自动化基准与灰盒对照；**严禁拿纯程序化方块或未精修文生 3D 冒充商业 3A 交付** |

## 6. 三类证据诚实分列（他仓采用本仓方法 / 他仓独立演进 / 本仓自测）

严格遵循知识库核验纪律，将「下游真实采用」「下游独立实作」与「本仓自测待采用」分账记录（核实截至 2026-12-19）：

1. **他仓已采用本仓方法与工具（三款下游游戏 3/3 全覆盖）**：
   - **`game_b_glb_preflight.mjs` 离线 GLB 二进制门禁与 `art_bible_pbr_consistency_gate.py`（当前 `17/17 PASS`）**：前者已获三仓全部直接运行采用；后者于 **2026-12-19 R951 全量只读实扫 `101` 份 `.glb`**：`MOBA-Like` **`38/38 PASS`**，`FPS-LIke` **`41/42 PASS`**（抓 `alley_dressing_b.glb` `AlleyStonePlinthMat` `roughness=0.500`），`Star-Rush-Reborn` **`18/21 PASS`**（抓 `street.glb` `house-a` `COLOR_0 sRGB=0.099` 压黑，及 `s1-architecture.glb` `0.26`/`s1-supercar.glb` `0.14` 需按写实/风格化分档）；`MOBA-Like`（R616–R617 检出 12 件英雄/小兵僵直木板倒地并驱动重建至 `20/20 PASS`）、`Star-Rush-Reborn`（R589–R599 检出 `scene.world=None` 纯白顶点 AO 与 `COLOR_1` 遮蔽导出 bug 并修复至 `3/3 0 err / 0 warn`）、`FPS-LIke`（R601–R604 接入 `--keep-raw-glb --require-color0 --hero-viewmodel` 实现核心 3 件 Blender GLB `0 err / 0 warn`）。
   - **`blender45_threejs_bridge.mjs` 四元数共轭骨骼驱动**：已获 `MOBA-Like`（R593 上肢倒置肩臂共轭修复、R627 扩展至全身 12 骨）落地验证，保持 `seed=1` 确定性黄金哈希零漂移。
   - **离线 `UV2` 纯间接 GI/AO、外偏星刃枪芯、`.001` 树干护栏、`LOD1` 减面、`alphaTest=0.19` 甜点与 PBR 门禁**：`FPS-LIke` R914–R932 实装 `2K` GI/AO 与非平铺 `2K` 地板 GI，并采用 `blender45_modular_fort_lod_builder.py`（`-64.54%`，`16` 实例）与 `art_bible_pbr_consistency_gate.py --style realistic`（当时 `9/9`，现 **`17/17 PASS`**），天际线降 `512px` 后稳锁 `59.1 FPS / p95=16.8ms (19/19 PASS)`；`MOBA-Like` R945–R957 采纳 `.001` 树干护栏＋`modular_fort_01`＋域扭曲 `4K` 非平铺 CC0 宏图与 PBR 门禁（`89.3–112.4 FPS`），并在 **R972 正式采纳本仓 R982 Pass 54 `alphaTest=0.19` 甜点**＋`305` 路缘过渡草簇＋冷蓝阴影填充，5v5 实测 **`97.1 FPS / p95=15.1ms / 225 DC / 0 err / 5/5 PASS`**（`UNREVIEWED`）。
2. **他仓独立演进、沙盒负向戒律与外部公开前沿对照（分账记录，不冒充本仓实作）**：
   - **本机三仓一手教训**：`FPS-LIke` R927–R933 证伪双采样旋转地板与远景天际线 `2K` 未压缩 GI/AO＋解析 AO 双乘（`p95=33.4ms`），写实玻璃须传 `--style realistic`；`MOBA-Like` R953–R959 证伪 `3.4m` 平铺主车道（`3.8`）、金属低粗糙度(`0.16–0.18`)、堆砌散件（`5.8→5.2`）及 **R959 确认 4 条停滞铁律**（平滑 8 棱锥粘土拉伸、1.5% 高宽比扁圆盘退化贴花、软噪加色 VFX 连调 5 轮发糊、`12°` 轻偏移仍僵硬）；`Star-Rush-Reborn` R818 叶岛抽稀保 `60 FPS`。
   - **外部公开前沿核查（2026-12-18 一手仓库核，本端未装插件项标“未试用”）**：引擎桥接对照 [`CoplayDev/unity-mcp`](https://github.com/CoplayDev/unity-mcp)（MIT）、[`hi-godot/godot-ai`](https://github.com/hi-godot/godot-ai)（MIT）与 [`nexu-io/opengame`](https://github.com/nexu-io/opengame)（Apache-2.0）；3D／音频清权核实 `ubisoft-laforge-chord`（`Research-Only` 禁商用，改推 MIT `DreamMat`）、[`wgsxm/PartCrafter`](https://github.com/wgsxm/PartCrafter)（MIT，`>=8GB`，换预抠 RGBA 避非商用 `RMBG-1.4`）、[`wrong-nebula/sculta`](https://github.com/wrong-nebula/sculta)（`GPL-3.0-or-later` 仅限离线出 GLB）、[`VAST-AI-Research/UniRig`](https://github.com/VAST-AI-Research/UniRig)（MIT `>8GB`）、[`flowhmr/flowhmr`](https://github.com/flowhmr/flowhmr)（代码 Apache-2.0，禁打包非商用 `SMPL` 网格）、[`ACE-Music/ACE-Step-1.5`](https://github.com/ACE-Music/ACE-Step-1.5)（MIT）与 `Hunyuan3D-2.1`/`HY-Motion-1.0`（欧英韩排除）。
3. **本仓样板自测通过、下游待采用 / 未验证边界**：
   - **`blender45_uv2_lightmap_gi_and_flipbook.py` v12（双态 `75/75 PASS` 冻结）与 P0 WebGPU/OPTIX 样板（`17/17 PASS`）**：P0 单调锁存 Pass 34c **`7.2/10 FAIL @ 59.6/60.4 FPS, 23 DC`**；R941 Pass 45/45b（`5.4→6.2 @ 63.0/66.7 FPS, 23 DC`）根治 `.001` 树干误套 `sssGlow` 亮白根、以 `potted_plant_02/04` 替 `shrub_02` 枯枝并证伪 `bridgeAo×wearCavity` 双乘黑边带，确证 `bmesh` 桥上限后字节级回锁。
   - **`game_repo_anti_involution_audit.py` v15（双态 `--selftest` `56/56 PASS` 冻结）**：驱动 `FPS-LIke` R922–R923 删 `149L` 死枪焰并在 R922 创 `7.4` 新高（`Star-Rush-Reborn` `6` 处待修）；本机未装外部生成模型（均标「未试用」）、淘汰 `bmesh` 桥换真 AI-3D／扫描桥壳冲 `>=7.5`、Unity 6 / UE 5.8 导入及多帧 `Game Loop` 仍标 **待采用／未验证**。
   - **旧孤立样板间冻结与整作验收边界**：已全面停修本仓孤立庭院/海岸样板间，全部研发算力锁定引擎无关全 AI 内容生产链与三款实战案例反哺；局部工具自检与单帧/双帧盲评仅作里程碑回归证据，**只有默认实玩入口、连续输入动作及品类商业标杆（`refGood`）对照的独立整体验收通过后，才可视为整作达标**。
