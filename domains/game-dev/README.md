# 领域分支：AI coding × 游戏开发（反内卷与 10x 提效主册）

> 本分支回答单人或小团队最痛的核心问题：**没有专职美术与音频人员时，为什么让 AI 跑几百轮 Web3D 仍常卡在 `6.5–7.5/10` 的技术 Demo，以及怎样用正确选型与分层把独立游戏真正推向「强可玩、风格统一、真可发布质量」？**
> 研究方向与基准场景（单人程序、无人工美术手修、垂直切片必过第二次需求修改）见 [AGENTS.md 方向锚点](../../AGENTS.md)；通用验证与合成规律前置阅读见 [07 工作流](../../docs/07-workflows.md)、[14 深度分析](../../docs/14-synthesis.md)。

## 30 秒总纲：四仓 800 轮复盘后的四条破局铁律

本机三款实战 Web3D 游戏（`FPS-LIke`、`MOBA-Like`、`Star-Rush-Reborn`）与独立现代渲染标杆仓（`aaa-fps-benchmark`）累计超过 800 轮无人值守与人机协同迭代的一手源码与原图盲评表明：**卡在 `6.5–7.5` 从来不是因为模型不够努力，而是做反了层次**——用几万行 WebGL2 字符串补丁修资产缺陷、在 `500` 行薄弱玩法上堆渲染、把不同画风的扫描件硬拼成写实恐怖谷，并用单张静帧打分代替实玩手感。

```mermaid
flowchart LR
  E["1. 引擎无关生产链 × Web 高频底座<br/>资产严守 glTF/FBX/USD + 2K PBR + UV2 Lightmap + 标准骨骼<br/>实战锁 WebGPU+TSL 10x 快验，未来零重做迁 Unity 6 / UE 5.8"] --> G["2. 玩法与 3C 灰盒先行<br/>贴第一张 2K 贴图前锁死 60s 核心循环<br/>有符号 3C + Hitstop + Game Loop 三跑法博弈"]
  G --> A["3. 量化 Art Bible 与单真源架构<br/>概念母图+三视图锁风格，离线 Cycles GI + 雕刻地貌<br/>单真源渲染 + 废弃即删（严禁拿换引擎掩盖粗糙资产）"]
  A --> V["4. 四层动态验收替代唯静帧论<br/>GLB/UV2 离线预检 + 代码/采样反内卷门禁<br/>多帧连续动作 + 商业 refGood 实玩双盲"]
```

- **马上开新项目**：先看 [01 引擎无关资产标准与五大运行时 ROI 矩阵](01-engine-integration.md#engine-roi-matrix-2026) 划清「离线内容生产链 vs 运行时底座」，再按 [06 独立游戏反内卷路线图](06-indie-roadmap.md) 走通灰盒玩法与第二次需求修改。
- **已有 Web3D 项目卡在玩具感平台期**：绝不以“换引擎就能治好玩具感”逃避资产与光照短板——先跑 [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) 清退多代死代码与静态打包死重，再接入 [`blender45_uv2_lightmap_gi_and_flipbook.py`](assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py) 升级离线 `UV2` Lightmap GI、宏观蜿蜒 Splat 地形与卷曲侵蚀 Flipbook（见 [09 §4.4](09-web-rendering-and-pipelines.md#uv2-lightmap-gi-splat-and-flipbook) 与 [10 四仓 800 轮复盘](10-commercial-benchmarks-and-7pillar-craft.md#four-repo-800-round-postmortem)）。

## 四仓一手实证对照与人类 AAA 零宽容校准

**线上历史试玩入口**（供快速体验基线，不代替固定构建验收）：[Star-Rush-Reborn · 海岸公路](https://dbvv1-star-rush.pretty-llama-9945.chatgpt.site/road/) ｜ [FPS-Like · 爆破训练](https://dbvv1-fps-like.pretty-llama-9945.chatgpt.site/) ｜ [MOBA-Like · 单线乱斗](https://dbvv1-moba-like.pretty-llama-9945.chatgpt.site/)。

> **2026-12-18 人类 AAA 开发者零宽容实判校准**：早期无商业标杆锚点（缺 `refGood`）的多模态静帧盲评存在 `+1.5 ~ +2.5` 分虚高（曾打出 `7.4–8.2/10`）。经人类资深 AAA 开发者直审原图并升级零宽容商业锚点标尺后核实：**`MOBA-Like` 与 `Star-Rush-Reborn` 真实观感仍在 `<5.5` 未及格线（死直河道、平绿草皮、三代资产混搭塑料感），`FPS-LIke` 仅 1P 持枪初看尚可、细看墙/树/道具与薄弱核心玩法仍属 `~5.5–6.0` 玩具 Demo（收紧 checklist 后 R821 实测回落至 `6.4 FAIL`，`MOBA-Like` R858 回落至 `6.4 FAIL`）**。下表严格按该真实标尺与 `game_repo_anti_involution_audit.py` **v15**（双态 `56/56 PASS`）只读实测记录（外部仓库本地实验分支不冒充线上已发布）：

| 案例仓库 | 他仓采用本仓方法 vs 源码/打包实测（分开记录） | 人类 AAA 实判与他仓最新实测真相（一手证据） | 高杠杆破局路径（引擎无关全 AI 生产链落 Web） |
|---|---|---|---|
| **FPS-LIke**（战术庭院 WebGL2） | **【已采用本仓方法】** R1028 只读实测 `sim` `1,999L/19f`（根 `549L`）vs `render` `19,233L/55f`（**`9.62×`**，`0.0 MiB` 死资源，`3` 死文件/`28L`）；R946–R955 Draco6、归档 `111` 份死重（`-30.78%`）、扩边与 WebP 双门禁；R957 采纳 R1023 预算纪律，落地 Draco `accessors[].count` 门禁 #21 并拆分 `courtyard-props-dressing.ts`（`1,222→498L, -59.2%`） | **人类 AAA 实判 `~5.5–6.0`**；【他仓实测】R955 `19/30 GLB` 更新（`47.01→26.58 MB`）；R957 `30/30` 活跃 GLB `maxSingle=106,949 <= 120k`/`totalUnique=522,126 <= 600k`/`totalBytes=28.87 MB <= 32 MiB`，`build 740ms` + `21/21 PASS` + RTX 5070 `@gpu 19/19 PASS`（`58.6 FPS, p95=16.8ms`）；R1028 `audit v15` 检出 `1` 处 `stackedAdditiveMuzzleBloomWhiteouts` | 清零 `1` 处叠加态枪口 Bloom 过曝；本仓 `art_bible_pbr_consistency_gate.py`（`17/17 PASS`）已补 `EXT_texture_webp.source` 回退；视觉过 `8.0` 后需补强根 `src/sim/`（`9.62×` 倒挂） |
| **MOBA-Like**（单线乱斗 WebGL2） | **【已采用本仓方法】** R1028 只读实测 `sim` `9,886L/22f` vs `render` `21,524L/72f`（**`2.18×`**，`19` 死文件/`1,376L`，`20` 死资源/`3.21 MiB`）；R971–R987 采纳 `alphaTest=0.19`、断档铁律、二分隔离、UV 扩边、真 Z-Height、破碎 `shoreLace`、VFX Bloom 甜点、BSP 石板、有机破损路缘簇与 `0` 采样器微磨损 | **人类 AAA 实判 `<5.5` 未及格**；【他仓实测】R984 冲至 **`6.4/10 FAIL`**；R986 5v5 `p95 22.7→17.0ms / 84.7 FPS`；**R987** 亚泛光 3D 体积 VFX（`PointLight=115.0`、炭黑底烟+受光碎屑，亮度稳 `80.04→80.41`）+ `0` 采样器塔/英雄微磨损 + `+160` 丛草（`1 DC`），5v5 **`75.2 FPS / p95=17.6ms / 218 DC / 4.30M tris / 0 err`**（`UNREVIEWED`）；R1028 `audit v15` 检出 `7` 处 `negativeMipBiasTerrainShimmers` 与 `1` 处 `nonPhysicalDynamicLightDecays` | 待 `ultra-vision` 恢复复评 R986–R987；清退 `19` 份不可达死文件（`1,376L`）与 `20` 份静态死资源（`3.21 MiB`），修复 `7` 处负 mip 偏置与 `1` 处非物理光衰减 |
| **Star-Rush-Reborn**（海岸竞速 WebGL2） | **【待采用本仓 v15 修复】** 驾驶模拟 `1,497` 行 vs `10` 渲染模块 `10,132` 行（`6.77×`，`148` 处补丁）；`audit.py` v15 检出 `render-three-island.js:831` `2` 处反向 `smoothstep` 与 `s1-coast-layer.mjs` `4` 处超单位 PBR 反照率（达 `1.80×` 粉白塑料化）；**R951 PBR 门禁只读实扫 `18/21 PASS`**（检出 `street.glb` `house-a` `COLOR_0 sRGB=0.099` 压黑及 `s1-architecture.glb`/`s1-supercar.glb` 写实金属低粗糙度需分档） | **人类 AAA 实判 `<5.5` 未及格**；【他仓实测】R818 `bmesh` 叶岛抽稀放大 `2.1×` 锁 `60 FPS`（`r818b` `7.6` → `r818c` `7.2 FAIL`），蹭栏浓烟无软深度切穿护栏与引擎盖 | 钳回超单位反照率 `<=1.0`、抬升 `street.glb` 顶点 AO 至 `>=0.56`、修 `831` 行 `1.0 - smoothstep`，胎烟换卷曲软粒子 Flipbook 并按 `Game Loop` 三跑法校准漂移快于蹭墙 |
| **aaa-fps-benchmark & P0 引擎无关 WebGPU 样板**（对照与零宽容门禁） | **【本机对照与门禁冻结】** `aaa-fps-benchmark`（`125` 行 `webgpu-pipeline.js`，`0` 处 `onBeforeCompile`）；冻结 `audit.py v15`（`56/56`）与 `uv2_kit v12`（`75/75`）；R1012 `8/8` 岩石扩边；R1016 真接 3 轴 Triplanar+湿石岸沫；R1022 两阶八边形尖艏帽+`leaf_stride=6` 密树冠；**R1026 补 `>25m` 远景树 LOD1 分距实例化（保留 `16` 棵 `<=25m` 近景密冠）** | `aaa-fps-benchmark` `100 FPS` Lookdev `8.0`；R1015 `ultra-vision` `6.4/10 FAIL`；R1023 全量重烘 `206.26M tris`（`46.7–51.1 FPS`）；R1024 切 `15` 非树 LOD1 恢复 `135.68M tris / 59.6–64.8 FPS`；**R1026 `324/340`（`95.3%`）`>25m` 树切 LOD1（`9,873`/`7,102 tris`），4-pass 压至 `56.62M tris (-58.3%)`，RTX 5070 恢复 `82.5–98.9 FPS`（近景 `p95=10.3ms`）/ `23 DC / 0 err`（vs R1024 `meanAbsDiff=3.168–4.589`）** | 待 `ultra-vision` 恢复独立盲评 `r1026_p0_tree_lod1`（本轮诚实记 `UNREVIEWED`）；R934-P1 扫描桥壳待盲评恢复后推进 |

> **核验边界说明**：严格区分四类证据——① **他仓采用本仓方法**（**`FPS-LIke` R914–R925 实装 `2K` OPTIX `UV2` 纯间接 GI/AO（`12/16` 槽 `0` 告警）、Blender `depsgraph` 逐帧接地锁、删净 `149` 行死枪焰代码、挂载 `5` 类 `modular_fort_01` 扫描墙塔（`13` 处实例），并在 R922 按本仓 R940 Trap 19 处方改用 `FrontSide` `±1.5cm` 外偏星刃枪芯将 `refGood` 推升 `+1.2` 至 `7.4/10`**；**`MOBA-Like` R945–R950 采纳 `bmesh.ops.triangulate` 保 `TANGENT`、NumPy `28` 叶簇卡树（`-94k tris`）、`4K` 非平铺主色宏图与 `only_local=False` 真实 `glTF Occlusion` 连线，在 `89.3 FPS / p95=13.8ms / 14/16 槽` 下将放射圣坛与鎏金 HUD 双双送入 `Strengths`**）；② **他仓独立实测**（`FPS-LIke` R922b–R925b 证伪砍半 1P `indirectSpecular` 与浅泥黄 3P 背心并恢复 Keep-or-Revert 纪律；`MOBA-Like` R949b–R950 证伪 `25.6 px/m` 全图低纹素法线、全技能浓烟/`2K` 塔过绘并定位 `voronoi_polygonal_slabs` 六边形网格源头）；③ **本仓样板自测**（冻结 `audit.py v15 56/56` 与 `uv2_kit v12 75/75`，R941 Pass 45/45b 在 `63.0–66.7 FPS / 23 DC` 下根治 `.001` 树干误挂 `sssGlow` 亮白树根、淘汰 `shrub_02` 枯枝并证伪 `bridgeAo × wearCavity` 双乘黑边带，字节级回锁 Pass 34c `7.2/10 FAIL`，2026-12-19）；④ 本机未安装的外部生成模型（`Hunyuan3D-2.1`、`PartCrafter`、`Sculta`、`UniRig`、`HY-Motion-1.0`、`ACE-Step-1.5` 等均标**「未试用」**）、`Star-Rush-Reborn` `6` 处 v15 待修项、Unity 6 / UE 5.8 实际导入及连续多帧 `Game Loop` 在实装验收前记为**「待采用／未验证」**。

<a id="核心页面成熟度"></a>
## 模块与制作链地图

成熟度定义：**案例证实**＝已在真实可玩案例中落地并完成独立验证；**可用**＝有明确默认方案、代码起点与撤回条件；**研究中**＝仅有局部试验。未在目标商业引擎实跑的方案最高标“可用”。

| 核心模块 | 决策与实现入口 | 当前成熟度 |
|---|---|---|
| 引擎选型、CLI/MCP 桥接与无头防假绿门禁 | [01 引擎接入与选型矩阵](01-engine-integration.md) | 案例证实（Web3D／Godot 4.7 无头实跑）；Unity 6 CLI／UE 5.8 MCP 可用 |
| 动态验证、有符号 3C 探针与最重交火机位门禁 | [02 验证与试玩](02-verification-and-playtesting.md) | 案例证实（三款网页游戏采用） |
| 概念锚定 Art Bible、生成式资产与商用授权清权 | [03 生成式 AI 资产管线](03-generative-ai-in-games.md)、[Nano Banana 3A 管线](assets/nano-banana-3a-pipeline.md) | 案例证实（2K PBR／HDRI／GLB 预检三仓全覆盖） |
| 输入、二阶弹簧 3C、主机级 HUD 与空间音频 | [04 客户端核心模块](04-client-modules.md)、[音频管线](assets/audio.md) | 案例证实（网页键鼠与 HRTF 接线）；原生手柄待实机 |
| 确定性游戏循环、五轨战斗帧数据与状态机 | [05 Gameplay 架构](05-gameplay-architecture.md) | 案例证实（网页 30Hz/60Hz 确定性哈希锁死） |
| 反内卷七阶段路线图与垂直切片「第二次需求修改」 | [06 独立游戏路线图](06-indie-roadmap.md) | 案例证实（G1 v1→v2 迁移及三案离线轨迹复算） |
| 联网同步、预测回滚与房间状态确认 | [07 联网与服务端](07-networking-and-server.md) | 可用（Colyseus 双端模拟帧消费实试） |
| 关卡灰盒尺度、视线引导与遭遇战节奏 | [08 关卡与遭遇](08-level-design-and-encounters.md) | 可用 |
| WebGPU/TSL 4-MRT 管线、单真源解耦与反玩具门禁 | [09 Web 渲染与资产解耦](09-web-rendering-and-pipelines.md) | 案例证实（RTX 5070 WebGPU vs WebGL2 同机位实测） |
| 商业实机标杆拆解、800 轮复盘与可复用工具套件 | [10 商业标杆与反内卷工艺](10-commercial-benchmarks-and-7pillar-craft.md) | 案例证实（`game_b_glb_preflight.mjs` 等获三仓直接采用） |
| Blender 4.5 无头建模/烘焙/骨骼共轭桥接 | [Blender 4.5 无头管线](assets/blender-45-headless-pipeline.md) | 案例证实（四元数共轭与离线烘焙已在下游落地） |

## 用 AI 做游戏

**先借外部创作者验证过的制作分工，不在纯程序几何里死磕写实资产。** 下表汇总社区公开 AI 游戏案例的真实人机分工与本端复核范围（核实截至 2026-11-02，未在本端实玩的均如实标注）：

| 作品与入口 | AI 与人各自做了什么 | 可借用的高杠杆机制与核实范围 |
|---|---|---|
| 🧪 [Riposte: Frontline](https://www.playriposte.com/)（网页 FPS） | Claude Code 写 Three.js 玩法与灰盒，作者锁真实建筑尺度并接入外部照片贴图、动作与音效 | **先锁通行尺度与立面体块，再上贴图**；代码 MIT 不含资产许可（[拆解](../../docs/research/2026-10-23-game-worth-trying.md#riposte建筑先有构造再加材质)，未本端实玩） |
| 🧪 [Formula Minus One](https://fm1.app/)（反重力赛车） | 6 个月迭代：草图→生图→Tripo 3D→Blender 人工清理＋外部音效与风格指南 | **概念图锁风格指南＋3D 生成过 Blender 清理**，证伪“零清理直出商业赛道”（[拆解](../../docs/research/2026-10-23-game-worth-trying.md#formula-minus-one混合供给仍需设计与清理)） |
| 👀 [Blackout](https://github.com/anstapnever/blackout) & *Saltline*（Fable 5.2 网页 3D） | *Blackout* 用 6 步 MRT + 背景 Kuwahara 笔触统一画风；*Saltline* 用第一人称雨夜＋无人机敌人规避写实人形短板 | **单人团队靠强风格化 Shader 或题材裁剪避开写实人体恐怖谷**（公开源码与 [HuggingFace 复盘](https://huggingface.co/blog/aiddroid/how-saltline-ai-game-was-built-with-claude-fable) 观察） |
| 🧪 [哈耶克的文明](https://hkingauditore.github.io/civ-game/)（网页策略） | 仓库公开 AI 协作协议，按槽位管理存档与回合状态 | 本端已在 v2.3.64 实跑建造、存读档与状态回读；验证存档恢复必须指定手动槽位而非仅刷最新时间戳 |
| 🧪 [Battle Drones v4](https://simonw.github.io/battledrones/v4/)（2D RTS） | 作者用 Claude Code 快原型迭代并每轮亲自试玩改平衡 | 本端实玩两局败局＋Rematch；**战后具体事件回放＋高频真人试玩**比空跑自动化更能推动玩法进化 |

![Battle Drones v4 2026-10-22 历史窄试玩：Airpad 与 Wasp 生产队列](../../docs/img/2026-10-23-game-battledrones-v4.jpg)

**依据**：公开源码、创作者复盘（2026-10～11 核）与 [外部案例总表](../../docs/research/2026-10-23-game-worth-trying.md#8-用-ai-做游戏制作过程与采用边界)。

## 游戏版值得一试

| 任务场景 | 推荐入口与做法 | 撤回条件与本端状态 |
|---|---|---|
| **小切片快原型与对抗性试玩调参** | ✅ 借鉴 [`awesome-gamedev-agent-skills`](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) 3.0 `Game Loop`（Apache-2.0）：先做可重开计时切片，再让 Agent **按三种策略跑同一关卡/弯道**（如早刹 vs 漂移 vs 蹭墙）校准风险收益，严禁蹭墙快于漂移 | 核心博弈无收益差即停铺美术；G1 与三款网页案例已验证确定性单测基线 |
| **开源/商业引擎成熟 MCP 与模板复用** | ✅ Godot 4 原生 `--headless` 或 [`hi-godot/godot-ai`](https://github.com/hi-godot/godot-ai)（MIT，旋转凭据＋多编辑器 `session_id` 隔离）；Unity 6 用官方 `Unity CLI 1.0` 或 [`CoplayDev/unity-mcp`](https://github.com/CoplayDev/unity-mcp)（MIT，50 工具＋Roslyn 校验）；多品类原型对照 [`nexu-io/opengame`](https://github.com/nexu-io/opengame)（Apache-2.0） | 严禁同编辑器混装多套重跌 MCP；外部 MCP 项目于 2026-12-18 完成公开仓库核查（本机未装插件标“未试用”） |
| **组合式部件 3D 生成、硬表面 CAD 与 PBR 分解** | ✅ 多部件道具/武器/载具评估 [`wgsxm/PartCrafter`](https://github.com/wgsxm/PartCrafter)（NeurIPS 2025，**MIT**，`>=8GB` 显存适配本机 12GB RTX 5070，一次生成分件网格防粘连）；硬表面用离线 [`wrong-nebula/sculta`](https://github.com/wrong-nebula/sculta) 或 [`img2threejs/img2threejs`](https://github.com/img2threejs/img2threejs)（Apache-2.0）；PBR 生成评估 [`zzzyuqing/DreamMat`](https://github.com/zzzyuqing/DreamMat)（MIT） | **商用清权红线（2026-12-18 一手核）**：`PartCrafter` 默认去背 `briaai/RMBG-1.4` 非商用（须传预抠 RGBA 或换 MIT `BiRefNet`）；**[`ubisoft/ubisoft-laforge-chord`](https://github.com/ubisoft/ubisoft-laforge-chord) 为 `Research-Only - Copyleft` 严禁商用**；`Sculta`（`GPL-3.0-or-later`）禁将 `sculta.wasm` 打入闭源客户端 |
| **12GB 显卡自动绑骨、动作生成、本地配乐与语音** | ✅ 自动绑骨用 [`VAST-AI-Research/UniRig`](https://github.com/VAST-AI-Research/UniRig)（MIT，`>8GB`）；本地商用配乐用 [`ACE-Music/ACE-Step-1.5`](https://github.com/ACE-Music/ACE-Step-1.5)（MIT，`2B <4GB` / `4B XL >=12GB` offload）；多语角色语音设计用 [`OpenBMB/VoxCPM`](https://github.com/OpenBMB/VoxCPM)（`VoxCPM2` Apache-2.0）；静态大远景评估 [`sparkjsdev/spark`](https://github.com/sparkjsdev/spark)（MIT 3DGS） | **显存、地域与依赖红线**：`Hunyuan3D-2.1`（`Shape 10GB`/`Paint 21GB`）与 `HY-Motion-1.0`（默认 `24GB`）均**排除欧盟/英国/韩国商用**；[`flowhmr/flowhmr`](https://github.com/flowhmr/flowhmr)（代码 Apache-2.0，`12GB+` 视频转动作）底层 `SMPL/MANO` 人体网格非商用（商用仅限提取关节旋转重定向至开放骨架）；`MMAudio` 预训练权重 `CC-BY-NC` 禁入商业包 |
| **离线 `UV2` 纯间接 Lightmap GI、亚纹素 2D 势流河道与采样/烘焙/采集门禁** | ✅ [`blender45_uv2_lightmap_gi_and_flipbook.py`](assets/tools/blender45_uv2_lightmap_gi_and_flipbook.py) **v12**（`--input-glb --indirect-only --draco` 断微法线保彩弹光＋槽位原地恢复＋`bake-river-flowmap --upscale 2..4` 亚纹素绕石尾迹＋`audit-webgl2-samplers` 拦 `>16` 采样槽/重复绑定/自然岩误贴人工砖墙纹/WebGPU 循环 `new NodeMaterial`/俯视 `<0.28/m` 过疏石板 UV 与双旋线性 `mix` 糊法线/1P 未抗锯齿 `fwidth(vNormal)` 白边条纹＋`audit-bake-script` 拦 Blender 4.5 `ShaderNodeMix(RGBA)` 字符串槽变灰、俯视石块直径比 `>0.19` 巨石与无头裸导 `PIL`＋`audit-capture-sequence` 直审 `shots` 字典拦 `hp<=0`/`<110px`/`losClear=false` 贴墙废帧） | 双态 `--selftest` **`75/75 PASS`（已冻结）**；已获 `FPS-LIke` R914–R916（10 主墙实装 OPTIX `2K` `UV2` `lightmap_gi`+`ao_map` `12/16` 槽 `0` 告警、`p95` `50.0→16.7ms`、`7.64m` 近距 3P `6/6` 过采集门禁）与 `MOBA-Like` R940–R943（`14/16` 槽 `0` 告警、高金属英雄改走 `2K EMIT` 烘焙、清零 `ao_factor²` 双乘与 `CircleGeometry` 圆盘解除 `antiToyVeto`）双仓持续实装 |
| **工程结构、WebGPU/GLSL 30 大静默陷阱审计、PBR 一致性门禁与盲评校验** | ✅ [`game_repo_anti_involution_audit.py`](assets/tools/game_repo_anti_involution_audit.py) **v15**（`56/56` 双态自检＋Trap 29–30）+ [`art_bible_pbr_consistency_gate.py`](assets/tools/art_bible_pbr_consistency_gate.py)（**`17/17 PASS`**，支持 `.glb` + 松散 `.gltf/.bin` + `.json` + `--sample-textures`、`missing_external_uri` 与 `EXT_texture_webp.source` 回退解析、共享玻璃 ARM 免误报，分档 `--style stylized|realistic`）+ [`blender45_modular_fort_lod_builder.py`](assets/tools/blender45_modular_fort_lod_builder.py)（`8/8`）+ [`blender45_foliage_island_lod_builder.py`](assets/tools/blender45_foliage_island_lod_builder.py)（`26/26`）+ [`game_b_glb_preflight.mjs`](assets/tools/game_b_glb_preflight.mjs) | R951 实扫 `101` 份 `.glb`；R1000 实扫 `30/30` 松散 `.gltf`；R1001 `--sample-textures` 跨仓只读实扫 `53/53` 份（`errors=0` / `sampledMats=60`）；R1012 `r1012_p0_pass56_dilated` `23/23` GLB `0 err / 0 warn`；R1019–R1022 补 `EXT_texture_webp` 回退并修无 PIL 回退分支（`17/17 PASS`）；`FPS-LIke` R956–R957 交叉验证 `30/30` 活跃 GLB 零告警并上线 Draco 预算门禁 #21 |

## 1. 结合方式全景：每个环节 AI 与人的真实分工

| 开发环节 | AI 高杠杆职责 | 验证入口（缺一不可） | 人必须亲自拍板的决定 | 详见 |
|---|---|---|---|---|
| **1. 选型与立项规格** | 对比引擎底座成本、盘点合规 CC0/商用资产源、输出 1 页量化 Art Bible | 许可清权核查＋目标最低设备预算表 | **定目标玩家、核心乐趣钩子与美术风格边界** | [01](01-engine-integration.md)、[06](06-indie-roadmap.md) |
| **2. 灰盒玩法与 3C 原型** | 编写确定性模拟、二阶弹簧 3C、Hitstop/震屏/洗牌袋音效与遭遇战状态机 | 真实按键有符号 3C 探针＋60 秒无贴图真人试玩 | **灰盒不好玩绝不进美术量产；决定留哪条核心循环** | [04](04-client-modules.md)、[05](05-gameplay-architecture.md)、[08](08-level-design-and-encounters.md) |
| **3. 资产生产与离线合法化** | 调 Nano Banana 出概念/贴图母版，调 Blender 4.5 无头建模/减面/烘焙/绑骨 | `game_b_glb_preflight.mjs` 二进制预检（法线/AO/粗糙度跨度/面数） | **淘汰风格割裂资产，锁死角色剪影与地面明度分离** | [03](03-generative-ai-in-games.md)、[Blender 管线](assets/blender-45-headless-pipeline.md) |
| **4. 单真源渲染集成** | 在单一现代管线（原生引擎或 `WebGPURenderer + TSL`）挂载资产并合批 | `game_repo_anti_involution_audit.py`＋最重交火机位 P95 帧耗 | **严守废弃即删；连续 2 轮无实质提升立即停调 Shader** | [09](09-web-rendering-and-pipelines.md) |
| **5. 整体验收与发布二改** | 跑跨系统「第二次需求修改」、旧档迁移回归与多帧打乱顺序 A/B 盲评包 | 五层二改门禁＋连续动作录屏＋Steam AI 披露合规扫描 | **以完整可玩体验对标品类商业基准，决定是否发布** | [02](02-verification-and-playtesting.md)、[10](10-commercial-benchmarks-and-7pillar-craft.md) |

## 2. 和普通软件相比，AI 做游戏的三个致命分水岭

1. **源码与资产严禁混同修补**：代码 bug 改源码，**几何剪影、UV 拉伸、法线接缝与材质分区缺陷必须回 DCC（Blender 4.5）或资产源头重烘**。用运行时 `onBeforeCompile` 正则替换去给劣质网格“美颜”，是三款 Web3D 案例写出 `110–212` 处着色器补丁仍卡在 `6.8–7.8` 的头号病根。
2. **静帧好看 ≠ 好玩且能动**：单张平视摆拍 `7.5/10` 可能同时隐藏着「转身抬头变低头、换弹手穿护木、28m 俯视混战找不到自己、500 行模拟毫无重玩价值」。必须把**有符号 3C 连续动作、最重交火帧率与核心循环试玩**放在静帧打分之前（见 [02](02-verification-and-playtesting.md)）。
3. **版权清权与商店披露是前置硬门禁**：Steam 要求准确披露预生成 AI 资产；`TRELLIS.2` 默认烘焙链含非商用依赖、`Hunyuan3D-2.1` 排除欧英韩发行、`MMAudio` 预训练权重为 `CC-BY-NC`，必须在立项首日按 [06 §8.5](06-indie-roadmap.md#frontier-3d-and-audio-pipeline-comparison-2026) 拦截。

## 3. 按项目形态选起点

| 你的目标形态 | 首选起点与核心文档 | 何时必须换路 |
|---|---|---|
| **免安装链接即玩、全 AI 资产/玩法高频验证底座** | **Three.js `r186+` `WebGPURenderer` + TSL**（[09 Web 渲染](09-web-rendering-and-pipelines.md)）＋引擎无关工业标准 `.glb + 2K PBR + UV2 Lightmap` 离线管线 | **严禁拿“换引擎”掩盖粗糙资产**——网页高频验证期守死单真源 `render/ <= 24` 模块、`<= 3,500` 行并用成熟 WASM（Rapier/Recast）替代手搓物理寻路；仅当转向主机／Steam 大体量离线发行时，将同一套标准 `.glb` 资产零重做迁入 Godot 4.7+ / Unity 6 / UE 5.8 |
| **单人 2D / 风格化中小型 3D Steam 独立游戏** | **Godot `4.7.2 / 4.8`**（[01 §4.2](01-engine-integration.md#godot-text-uid-contract)）：纯文本场景＋强静态类型 GDScript＋原生 `--headless` 门禁 | 需要主机全平台商业发行中间件或重度写实大世界 GI 时转 Unity 6 / UE 5.8 |
| **多平台商业独立游戏 / 重度 3C 动作与战术品类** | **Unity `6 LTS`**（[unity/](unity/README.md)）：`Unity CLI 1.0`＋成熟 URP/Cinemachine/动画重定向与商店合规资产 | 团队目标为高写实微多边形建筑群与免烘焙动态全局光照时转 UE 5.8 |
| **高写实 3A 视觉标尺 / 高密度开放场景** | **Unreal Engine `5.8`**（[unreal/](unreal/README.md)）：Lumen + Nanite + VSM + Mover/GAS，免除手工减面与级联阴影调参内卷 | 硬件门槛高、Web 端不可达；小体量 2D/轻 3D 切勿杀鸡用牛刀 |

## 4. 核心目录

| 文档 / 工具 | 解决什么实际问题 |
|---|---|
| [**01 引擎接入与五大路线选型矩阵**](01-engine-integration.md) | WebGL2 vs WebGPU+TSL vs Godot 4 vs Unity 6 vs UE 5.8 投入产出比；官方 CLI/MCP 接入与无头防假绿门禁 |
| [**02 验证与动态试玩闭环**](02-verification-and-playtesting.md) | 按待证事实选观察入口、有符号 3C 按键探针、最重交火机位 P95 门禁与预警可读性实测 |
| [**03 生成式 AI 资产管线总览**](03-generative-ai-in-games.md) | 概念锚定 Art Bible、2D/3D/音频供给选型、商用清权与成套二改防退步契约 |
| [**04 客户端核心模块**](04-client-modules.md) | 输入绑定、二阶弹簧 3C、主机级 `<12%` 墨水预算 HUD、幽灵掉血条与空间音频总线 |
| [**05 Gameplay 架构**](05-gameplay-architecture.md) | 固定步长确定性模拟、组件/状态机边界、五轨毫秒战斗帧数据与存档兼容 |
| [**06 独立游戏反内卷路线图**](06-indie-roadmap.md) | 七阶段关口、「第二次需求修改」五层门禁、2 轮平台期强制升维律与 2026 3D/音频商用准入 |
| [**07 联网与服务端**](07-networking-and-server.md) | 状态/输入同步、客户端预测回滚与双端权威结算验证 |
| [**08 关卡设计与遭遇战**](08-level-design-and-encounters.md) | 灰盒真实角色尺度、视线高度净空引导与战斗遭遇节奏 |
| [**09 Web 渲染方案与单真源解耦**](09-web-rendering-and-pipelines.md) | WebGL2 补丁陷阱 vs `WebGPURenderer + TSL` 4-MRT 基线、单真源「废弃即删」纪律、视角尺度校准与反玩具门禁 |
| [**10 商业标杆、800 轮复盘与可复用套件**](10-commercial-benchmarks-and-7pillar-craft.md) | Riot/Valve/FH5 标杆拆解、四仓 800 轮挫点全景剖析、四层验收体系与三类证据诚实台账 |
| [**资产与桥接工具集（`assets/`）**](assets/blender-45-headless-pipeline.md) | [Blender 4.5 无头管线](assets/blender-45-headless-pipeline.md)、[Nano Banana 3A 管线](assets/nano-banana-3a-pipeline.md)、[2D](assets/2d.md)、[3D](assets/3d.md)、[动画](assets/animation.md)、[材质](assets/materials.md)、[音频](assets/audio.md)、[视频](assets/video.md) 及 `assets/tools/`（含 `game_repo_anti_involution_audit.py`、`art_bible_pbr_consistency_gate.py`、`blender45_modular_fort_lod_builder.py`、`blender45_foliage_island_lod_builder.py`、`game_b_glb_preflight.mjs`、`blender45_threejs_bridge.mjs`） |
| [**Unity / Unreal 专项与项目模板**](unity/README.md) | [unity/](unity/README.md)、[unreal/](unreal/README.md) 与可拷贝 [游戏质量/内容 Skill 模板](templates/.claude/skills/) |

## 5. 历史盘点与演进边界

读者直接按 [01 选型矩阵](01-engine-integration.md#engine-roi-matrix-2026) 与 [06 路线图](06-indie-roadmap.md) 推进即可，无需按早期 WP0–13 工作包编号阅读（历史覆盖基线归档于 [WP0 盘点](../../docs/research/2026-10-14-game-wp0-inventory.md)）。[G1「潮汐邮差」实战](06-indie-roadmap.md#g1-旗舰实战给潮汐邮差真的生成资产再改一次规则)已完成生图、源码与 v1→v2 规则二改迁移复验；本机四仓 800 轮实证持续反哺本分支方法论与自动化门禁脚本。
