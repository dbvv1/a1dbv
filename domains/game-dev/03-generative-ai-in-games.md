# G1 资产管线总览：授权门槛、采用条件与外部约束

> 基准：单人程序员、无美术音频、不靠人工修图／刷权重／补动画；按玩法和目标设备定规格。阶段路线见[路线图](06-indie-roadmap.md)。

## 30 秒结论：先决定要验证什么，再决定是否需要资产管线

**只想验证玩法，先生成可玩小样，不必先搭资产管线；准备长期保留代码，再把二改与接管成本纳入选型。** 简单形状／程序化声音够用就先用，验证辨识、氛围或反馈时才需要相应质量资源。

| 这次要交付什么 | 当前首试与对照 | 什么时候换路 |
|---|---|---|
| 一次性玩法原型，允许扔掉代码 | 🧪（未试用）整包／托管试玩，对照原生 Agent＋最小工程；浏览器能让目标试玩者验证玩法即可 | 多轮修复仍不能验证核心机制，或素材制作主导时间；不为接管先建管线 |
| 可长期接管的小工程 | 原生 Agent＋最小工程／模板；🧪（未试用）整包平台只在二改与交付合适时用 | 想改规则只能重生成，或源码／依赖／资产不能接手；预计离平台就早试导出 |
| 已有 Unity／Unreal 工程扩展 | 留在原工程，按缺口生产或复用窄能力；参考 [WP13 入口／模板](../../docs/research/2026-10-14-game-wp13-agent-config.md#5-p32原生入口拆借模板还是整套游戏管线) | 新工具要求重搭行为／存档／引用且收益不明；网页整包不作迁移凭证 |
| 玩家生成就是玩法 | 先比预制部件＋参数，陌生形体有价值再试运行时生成 | 生成没增加玩家选择、等待／失配，或旧对象二改破坏体验；见[玩家造车比较](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#p63玩家造车生成的是形体还是新玩法) |

资源、许可和[游戏02](02-verification-and-playtesting.md)的设计／实现／呈现分验继续适用。

**候选怎样用：** 🧪（未试用）Phaser Game Agent 可打包 Web／桌面，Rosebud 称可下载可编辑源码，但分发包不等于完整源码接管；Rosebud 免费版不用于商业项目原型（包括内部使用），编辑、下载和商业权按套餐区分。证据见[WP13证据](../../docs/research/2026-10-14-game-wp13-agent-config.md#57-p93整包原型的交付与退出证据)。

**依据**：四用途与交付检查；[WP13 整包原型证据](../../docs/research/2026-10-14-game-wp13-agent-config.md#57-p93整包原型的交付与退出证据)（2026-10-22 核，均未试用；多人使用可能依赖外部服务）；核实 2026-10-23。

<a id="small-scene-quality-loop"></a>

### 小范围、高质量：先选画面样段还是完整小关卡

**🧪 把画面方向与内容范围分开写，不用“尽可能多的 3A 内容”同时代替两项决定。** 可以明确要求照片级雨后工业空间，也可以选风格化黄昏庭院；随后写清玩家实际做什么、走到哪里、哪些内容本轮不做。“照片级”能表达目标，却不能保证纹素密度、形体和性能，更不能由一次生成推断它优于另一种提示词。

| 本轮目标 | 交付范围怎么写 | 何时停止扩内容 |
|---|---|---|
| 验一个画面与反馈方向 | 一个小空间、一段可操作的交火或驾驶；近景、主要动作和声音一起成立 | 核心画面仍靠远景或特殊机位掩盖缺陷时，不加房间和新机制 |
| 做可独立游玩的小关卡 | 明确开场、推进、一次转场、控制权交接、失败重试和收尾；每段只留服务流程的内容 | 流程已闭合而新空间明显粗于已认可空间时，先补近景与形体，不继续加区域 |

**让执行者看真实运行结果并决定下一轮。** 交代入口、截图工具、目标设备与玩法／通行硬约束，不在简报里写死实现参数；每扩一段先在同视角对照新段改前改后，再用同距离/构图对比已认可近景（不拿旧大厅好图替粗劣新段背书）。控制权交还、贴门擦碰等运动时序须另看视频/帧序列。

**收窄单轮范围，并明确停止信号。** 例如指定本轮只修特定物件，要求正常站位下纹理与结构清晰且保留原用法痕；若明确验收线后连续同处失手，则切回同一镜头下的单变量对照（[现成 PBR／bpy 改造](assets/3d.md#licensed-closeup-assets) 或单变光照），仍由非作者复评结果。若需多轮持续接力，每次要求交回可运行入口、同机位图与最大未达项，续跑直接从最大差距推进（[单次中断案例](../../docs/collaboration/demo-trial-20261117.md)）。

**可直接填的三段简报（按任务删改）：**
1. **要什么：** 玩家体验目标【简述】；本轮范围【画面样段／独立小关卡】与核心操作；在正常视角对齐【可见差距】，保持【玩法／碰撞／镜头不变量】。
2. **几点事实：** 运行【版本与入口】及【目标设备】，自看同机位前后先修最大视觉差距；换资产走 [CC0／CC BY＋bpy 单件接入](assets/3d.md#licensed-closeup-assets)；改操控走真实按键响应与可分辨回归（[验证页 §2](02-verification-and-playtesting.md#handling-regression)）。
3. **交付：** 可玩入口、关键修改位置、同机位对照图/动作片段与最大未达项；未测项直接标出。

**换资产路线先跑通单件。** 用同环境选中对应最大缺口的单件合法素材，走通导出、游戏加载并从正常玩家视角入屏，交付来源/许可、加载标识与实图（缺工具时勿强行替代并记录未试到）。

**案例记录：** 参见 [扩关样本](../../docs/collaboration/demo-trial-20261117.md) 与 [卷闸/光材对照图](../../docs/img/2026-11-18-demo-fps-r4-shutter-1x.jpg)（同时改材质、扫描件与光照无法单独归因，图证于 [r5-r7 对照](../../docs/img/2026-11-19-demo-fps-r5-r7.jpg)）。将资产零散替换为“2005 旧人形库＋CC0 道具＋后处理”后出现**工程全绿但画面显著发灰退步的负优化反例**，完整拆解见 [第 9 批负优化复盘](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)。

**开源前沿参考与生产积木（按源码与实跑边界评级，非同题实测排名）：**

| 方向 | 评级 | 开源／开放参照 | 可直接复用的核心机制 | 核实范围与采用边界 |
|---|---|---|---|---|
| **近景写实静态件** | 🧪 试用 | [Poly Haven](https://polyhaven.com/)（CC0） | 摄影测量岩壁、工业道具 GLB 与 2K PBR／HDRI | **第 9 批实测帧耗正常（`1,881 calls` @ `100.2 FPS`），但未校比例与落位会产生 `1.6 m` 巨型道具与穿模岩壁**；须配缩放校准与同机位视觉门禁 |
| **旧代际人形与空手动捕** | 👀 评估 | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox)（MIT 代码／条款另核） | 完整骨骼人形与 `.max.fbx` 光学动捕库（含 Action Slots 批处理范式） | **第 9 批负优化实证**：2005–2010 年代低模＋空手平民动捕用于现代战术主角会造成清晰度退步与缝合怪效应，仅作绑定/动捕管线试验，**不作写实主角终版** |
| **山体侵蚀与可见度烘焙** | 🧪 试用 | [art-demo-terrain](https://github.com/petershk/art-demo-terrain) / [glacial-valley](https://github.com/deedy/glacial-valley) | 坡度阻尼 fBm、Horizon AO ＋ 多步太阳可见度 SunVis 烘焙、分析微凹凸 | **已阅读公开 `README`/`shaders.js`，第 9 批独立 Python 管线落地实证**：长山影依赖离线/首帧高度场可见度贴图；需避免表面积雪着色器糊平岩石轮廓 |
| **自动看图自迭代管线** | 👀 评估 | [Ponlai](https://github.com/HuberyLL/ponlai) | 暂停帧可复现渲染、分 pass GPU 耗时与同视角截图对照 | **仅阅读公开 `README` 设计说明**（WebGPU 架构）；截图对比与耗时观测模式可迁至 WebGL2／引擎 |
| **可商用绑定调研** | 👀 评估 | [Effigy 绑定调研](https://github.com/SifuInTheShell/Effigy/blob/main/docs/research/05-rigging-animation.md) | 区分 MIT/CC0（Mesh2Motion/KayKit/SkinTokens）与商用/地域受限权重（如 Hunyuan/Bones-SEED） | **仅阅读研究文档笔记**，商用仍须独立复核上游依赖许可 |

> 3D 人物、枪械与战术动作本质上**与 Web 运行时解耦**：引擎无关资产交付契约、2026 主流高画质 Web 渲染方案（Three WebGPU/TSL、Babylon 9、PlayCanvas）及 `Fable 5.2` 类作品的真实画质机制，见 [Web 渲染方案与资产解耦](09-web-rendering-and-pipelines.md)。

**依据**：第 9 批 RTX 5070 工程实跑与真人对照负优化复盘（[第 9 批复盘](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)）；`art-demo-terrain`、`glacial-valley`、`Ponlai`、`Effigy` 基于公开页面与源码核对；核实 2026-11-26（UTC+8）。

<a id="30-秒结论先定来源再选模型"></a>
<a id="有具体资源缺口时先定来源再选模型"></a>

### 一张选择图：要交付的不是同一种“生成游戏”

**所有路线共用三项检查：先清权，再验交付，最后按全部成本决定采用；任一项不通过或未知，就换来源或缩承诺。**

```mermaid
flowchart TD
  P{"这次要交付什么？"}
  P -->|一次性原型| O["整包或 Agent 小样<br/>能验证玩法即可"]
  P -->|长期小工程| L["可接管工程<br/>保源码、依赖与资源"]
  P -->|已有引擎工程| E["留在原工程<br/>按缺口扩展"]
  P -->|玩家生成是玩法| R["先比预制参数／规则<br/>生成须新增玩家选择"]
  L --> S{"成套来源／成熟方案<br/>能满足当前缺口？"}
  E --> S
  R --> S
  S -->|能| B["优先复用<br/>保源资产与既有行为"]
  S -->|不能| W{"确实需要生成什么？"}
  W -->|离线资源| A["按资源任务生成<br/>保批准源与输出"]
  W -->|可编辑世界| M["接入三维几何<br/>补语义与行为"]
  W -->|功能对象／NPC| F["生成形体或提议<br/>游戏掌握行为与状态"]
  W -->|交互视频| V["只试探索画面<br/>不当可编辑工程"]
  O --> Q{"权利、交付／二改、全部成本<br/>共同检查全通过？"}
  B --> Q
  A --> Q
  M --> Q
  F --> Q
  V --> Q
  Q -->|是| U["采用；保来源与版本"]
  Q -->|否或未知| X["换来源或缩承诺"]
```

- **权利与退出（所有用途）**：按所选版本核代码、权重、输入、输出、运行时提供权与发布渠道；付费或开源不单独放行（§1.3、§3）。
- **交付与二改（按承诺验）**：原型验核心玩法；长期内容还验接管、二改与旧内容兼容；场景、对象和视频分别验收（§2）。
- **全部成本与撤回**：按§2末成本表计入采购、调用与淘汰重试、处理、存储接入、设备性能、每玩家全程运转（含上下文／语音、安全审核与等待）、托管退出、分发更新与维护；实际交付不达标、二改破坏旧内容或总成本超预算，就换源或缩范围，保来源与批准产物（§2末）。

<a id="当前最高水平结构可编辑效果仍须同题比较"></a>

## 当前最高水平：按主要选择比较，不按一个生成演示排全页

**按结构控制与交付边界选型。**

| 主要选择 | 近期领先替代／对照 | 当前决定与撤回条件 |
|---|---|---|
| 原型还是长期工程 | Phaser／Rosebud 整包，对照原生 Agent | 按四用途选；二改／接管失败回原工程，不为小样先造管线 |
| 资源供给与风格 | 现成包／参数化源，对照多参考生成 | 首版与扩展一起选；不满足近看／新类别就换源或缩表现目标（§1.7） |
| 2D 与 UI | 原生参考／分层编辑，对照现成图标 | 独特静态缺口才生成；文字布局留引擎，静态图不代验动作（§1.4） |
| 3D 与动画 | 原生低模／分件、动作／动捕，对照成熟模块 | 刚体可试生成；角色保已验骨架与动作，减面／自动 rig 不补变形（§1.5、1.8） |
| 材质、特效、音频、视频 | 共同结构／重绘／可控镜头，对照参数图、成套声音 | 生成补明确缺口，事件与状态留运行时；二改破坏其他通道、时序或表演即换路（§1.6、1.9–1.10） |
| 玩家创建功能对象 | Dream Racers／Roblox 语义部件，对照预制参数 | 陌生形体是核心才试实时生成；新增能力须兼容旧作品，词语影响数值不证明需新几何（§2） |
| NPC 对话与行为 | Teammates、Smart Zoi，对照叙事、效用／FSM／BT | 自由表达确实增加可感知选择才加模型；菜单或稳定规则够用就保基线（§2） |
| [世界与场景](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#p97世界输出npc与整页供给选择) | Marble 几何、Genie 视频；Atlas／WorldMind 属不同分支 | 要工程内对象就选可接入几何并补语义；只测探索画面可试视频世界，不承诺可编辑工程（§2） |
| 权利与退出 | 正式导出／接口合同，对照平台播放 | 代码、权重、输入、输出、运行时提供与渠道逐项准入；付费／开源不一并放行（§1.3、§3） |
| 二改与完整成本 | 保源局改、版本化旧对象，对照整件重生 | 比到二改及玩家全程；等待、淘汰、接入或维护超预算就缩范围（§2末） |

**依据**：选择与撤回条件；World Labs／Google 发布、NPC 产品更新与研究方法，见[世界输出补研](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#p97世界输出npc与整页供给选择)；核实 2026-10-23。

## 从强网页作品学制作：先学整场景组织，不照搬“单提示”宣传

**目标：** 让一个可玩片段的空间、材质、天气、反馈与声音共同服务同一种体验。🧪 先在现有工程独立实现可解释的机制，保留可改参数与原版本；不把多张漂亮资产拼在一起当成完成。

| 作品与证据 | 已核到什么 | 不能据此声称什么 |
|---|---|---|
| Saltline，雨港内切断三个中继并撤离；已读镜像实际游戏代码、看菜单预览 | 材质生成、地表语义、天气、后处理、画质与混音由同一场景组织；成品有启动自测、降级、材质展示和路径测量入口 | 有自测代码不证明模型执行过全部测试 |
| Evensong，已读部署站公开模块 | 材质、后处理、效果池、画质与音频分模块；现有音频包含录音、ElevenLabs 与标为 CC0 的素材，保留素材组对照 | 不写成“所有声音都由代码生成”；作者过程仅有下文目录转引，耗时与总成本未核到，素材标签不是整站授权 |
| [FOG CITY 立面机制与本地入口](../../docs/research/2026-10-23-game-worth-trying.md#fog-city-facades)，已读固定 `c8d7f439` 源码 | 建议保原几何，远处先用过滤窗区＋纯色窗；近距收益可见且实机成本可接受，再加视差室内。照片分支会改楼高，不是纯材质替换 | 制作过程与复用授权待核 |

**怎么交给 Agent：** 给完整片段的体验、地图与玩法不变项、目标设备预算、可用合法资产、需要保留的旧入口和退出条件；让同一个执行者在整场景里联动光照、材质、远景、效果与声音。每次改动须回答“玩家先看见什么、先听见什么、哪里保持安静”，不要拆成互不知情的地面、墙、雨和声音小卡。首次对照用固定机位与画质，同一段玩法观察性能和反馈；具体手段见[整场景视听配方](assets/materials.md#web-scene-recipe)。

**同品类参照先收敛：** Star 近期选 [Redrock](https://github.com/StarKnightt/redrock/tree/028846ab4adf44358ce389f7f3a48738fc574f0b)，已看仓库 `social.png` 并读实际 cel／outline／audio 模块，重点学海岸道路的分区、共享分级光照与驾驶状态音频；包声明 ISC 但未核到独立许可正文，暂不搬代码。MOBA 近期选 [Citadel Mid 官方页](https://leejianming.itch.io/citadel-mid)，已看作者战斗截图，重点学单路、桥河与英雄轮廓的层级；作者保留所有权，只作本地参照。两者未试玩，不宣称动态效果或性能优于本作，也不公开复制参照图；下一步是同机位实玩取样，而不是再扩散搜链接。

**先让非作者说看见了什么，再解释实现。** 目标是找出机制正确、玩家却看不见的差距。同机位图先隐藏版本和改动清单，请非作者独立写下第一眼看到的东西，再问可读性与整体偏好。例如模拟确认车轮已离地，但镜头和背景让腾空无法辨认，数值过关不等于画面反馈到位。[Redrock 作者原始简报与修订说明](https://github.com/StarKnightt/redrock/blob/028846ab4adf44358ce389f7f3a48738fc574f0b/PROMPT.md)记录了仅看渲染结果的非作者评审如何发现这类落差；这是作者自述，本仓未复现。自由描述仅用于诊断，不另增换默认门槛。

按 [Redrock README](https://github.com/StarKnightt/redrock/blob/028846ab4adf44358ce389f7f3a48738fc574f0b/README.md)，在获准的本地研究环境里，用独立副本固定版本和赛道：

```bash
git clone https://github.com/StarKnightt/redrock.git redrock
cd redrock
git checkout --detach 028846ab4adf44358ce389f7f3a48738fc574f0b
npm ci
npm run serve
```

打开 `http://localhost:8123/#seed=22`，取 1280×720 对照图时记录实际渲染器及画质档。参照图只留本地，不进入公开质量记录。已从空目录实跑：检出该提交、按锁文件装依赖，服务在 8123 返回游戏首页 HTML；未在浏览器运行、试玩或截图。

**一次提示不等于一次回答，也不等于低成本。** Saltline 镜像说明转引作者自述：Fable 5.2 单提示、无人反馈运行约 8 小时，消耗 2.7M 输出／445M 输入 token（含大量缓存），折合约 550 美元 API 账面成本；因完整提示词、Agent 工具调用日志、人工微调与原始账单未公开可核，上述数字仅作转引参考，不直接用于估算工期。镜像说明还提到移除宿主 frame-runtime 并加页面头，不是原运行环境的逐字交付。

**把首次交付留出来，才能研究模型会在什么时候停。** 本仓的[《余压》r9 自主续作](../../docs/collaboration/demo-trial-20261117.md#fps-按整体作品目标自主续作r9)约 32 分钟后交回。独立作品 SUBLEVEL 07 使用 Fable 5.2，作者运行表为 40 分 46 秒、73 个内部回合。研究“单提示”时保存原目标、系统附加说明和首次可玩版本；以后中性续接、玩家反馈或人工修改再单列。[同型号的空工程首交与旧作续接](../../docs/collaboration/demo-trial-20261117.md#同型号在旧作续接与空工程首交中的表现)还给出不同结果：空工程同一次调用运行 82 分钟，首次通关后继续迭代。它成功建立了另一套视觉主题，近景模型仍显简化。题材和累计投入不同，现有样本无法据时长给模型排质量名次。核实 2026-11-19，[项目运行表](https://github.com/wquguru/fable52-fps-repro/blob/a7e1df3ce32eb2bb05e23ae457fe5fe2bffab961/data/metrics.tsv)及[本仓原提示与运行方式考证](../../docs/research/2026-10-23-game-worth-trying.md#sublevel-07保存有效提示不把调试通关当玩家通关)。

**把首次生成与后续修订分开核。** 同一个分享链接可以更新，不能用后来画面反证首轮提示词的能力。研究时固定源码版本，再把首稿入口、当前入口、作者补改和成本口径分别记清。Saltline 的 HN 原讨论给出另一个[首稿入口](https://claude.ai/artifact/2UXyB49DrVHFfhTMdNDFTA)，并转引作者补充的“小范围、高视觉质量”提示；本轮只核到讨论原文，未核两个 artifact 的字节差异，因此不把镜像认定为零人工首稿。API 等值、订阅实际支付和总制作时间也分别填写，未知留空，不能拿等值价格当制作预算。

**🧪 首屏二改先换玩家听不懂的词，再让新手指出下一步。** [Agent of Somebody 的作者复盘](https://www.anchorterminal.com/blog/how-we-built-agent-of-somebody)记录首发反馈后把生命条的 Context 换成 Health、改写拾取提示，并缩减早期三关的 Boss 技能栏；这是作者所述的历史版本，不是当前关卡配置。打开[当前试玩入口](https://www.anchorterminal.com/games/agent-of-somebody/)，在 London 开局核首屏能否说明自动攻击、红区危险和捡钥匙。迁移到自己的游戏时，让没见过首屏的人复述「现在该做什么」并实际做出第一步；能复述文案却没采取正确动作，不算通过。旧构建未公开，无法严格做前后对照。核实：2026-11-18。

**把外部资产、动画返工与玩法妥协分别计入制作流程。** Evensong 收录页摘引作者说明：约十次提示（多数用于调整角色动画），由 Tripo3D 生成角色模型、Claude 编写绑定与动画，并用标为 CC0 的乐器采样编曲。可借鉴的工程拆法是先固定合规角色底模与骨架，再让 Agent 迭代具体动作与接触，配乐单独留存采样来源与编排脚本；注意“提示次数”不代表工具调用轮数、会话时长或总成本。

**环境规模与近景资产分开选型。** 目标是把可参数化建筑交给脚本，同时保住玩家近距离看到的资产质量。一个未命名、开发中的迷宫射击作品作者[原帖](https://www.reddit.com/r/aigamedev/comments/1xsd3rx/claude_fable_52_made_this_distopian_maze_map_for/)自述：给 Claude Code 简报与参考图，让它直接运行 headless Blender Python，再在 Three.js 中组装，该作者未使用 MCP；作者称有机对象更难制作，近景资产通常需要基础网格／预制模型，并用了角色动画及旧作枪械。可借做法是先固定尺度、通行净空与玩家视点，再批量生成建筑，单独核近景资产许可与质量。失败反例是用鸟瞰建筑密度证明近景细节、导航或“从零全自制”。作者只公开部分提示，完整源码、实玩与成本未核；这不是 FOG CITY，也不纳入已验成品。核实 2026-11-12，证据仅为作者制作方法自述。

**展示模式先写清失败契约，再做视听收尾。** 🧪 要让观众看完短片段，可选择倒地救援而非失败重开，但必须把它与挑战模式分开评价。Evensong 的部署源码不是无敌开关：`fight` 中玩家死亡后等待 0.7 秒进入救援演出，结束回到战斗；救援只复活玩家，不调用重置双方、阶段与烛光的 `resetFight()`。因此“打到结尾”不能证明资源消耗、失败惩罚或难度平衡。代码注释将“不能输”的要求归于 Kevin Ngo；它是成品中保留的制作注释，不是完整作者对话或独立过程记录。“单提示”标签也不能覆盖目录所称的约十次提示。

**把过场当成有最终状态的交接，不把恢复寄托在最后一帧事件上。** 目标是让正常播完和中途跳过都能继续玩。Evensong 的救援把复活、光照恢复、隐藏道具和退出保护放在共同 `end(skipped)` 中；正常播完与跳过均经 `Cine.finish` 调用它。治疗火花、环形水波和声音仍留在演出的具体时点，跳过不补播整串特效。可以让 Agent 先写“进入前保存什么、正常终态是什么、跳过如何达到同一玩法状态”，再联动镜头、灯光与声音。失败反例是只在第 3 秒关键帧复活：提前跳过后玩家仍倒地；或跳过时重放所有事件，造成音效与闪光同时爆发。

**可用观察入口：** [Evensong 救援起点](https://evensong-phi.vercel.app/?dev&at=rescue)；获准运行时分别完整播放、治疗前跳过、治疗后跳过，比较角色可控／存活、敌人阶段与血量、道具显隐、光照及声音尾部，不要求镜头逐帧相同。这里只读源码，未打开此运行入口、拍摄或试听；它也不是整局验收。若项目本来应允许失败，不把救援机制直接搬成默认规则。

**源码依据**：[游戏状态机](https://evensong-phi.vercel.app/src/game.js)、[救援演出](https://evensong-phi.vercel.app/src/cine/rescue.js)、[过场退出调用](https://evensong-phi.vercel.app/src/cam/cine.js)、[观察参数](https://evensong-phi.vercel.app/src/dev.js)。归属为 Kevin Ngo 的 Evensong 部署站；核实 2026-11-13。所读 `game.js`／`rescue.js` SHA-256 分别为 `a5143d83ff8387b4824229f7b0972c7c265bf96afae81d5d9ffa553f861df81e`／`04c02fd3623fd7cb5d63db2b9e023f8a49dcbdc42bb62c05cb52737912972abd`，部署 URL 可变，未获代码复用许可。这里确认的是实现结构，不证明作者曾执行全部分支验证。

**来源与边界**：[Evensong 目录的逐项来源](https://tryaigame.com/made-with/claude/)、[提示次数原回复](https://x.com/kevin_t_ngo/status/2120242438392647932)、[建模与动画原回复](https://x.com/kevin_t_ngo/status/2120313594328011142)、[配乐原回复](https://x.com/kevin_t_ngo/status/2120295288435036432)、[作者时间线镜像](https://teapawt.net/kevin_t_ngo)。核实 2026-11-12；提示次数、建模／动画与配乐三项依据目录摘引整理，实际复用前仍需独立核验模型、动作与采样授权。同作者另一作品 [Gilt & Gutter](https://gilt-and-gutter.vercel.app/)（双色外套与弹色影响伤害／充能的 1v1 FPS）仅作视觉反馈设计线索留存。

**可直接使用的任务描述：** “完成一个能游玩的短片段，固定现有玩法、地图和角色尺度。先保存同机 1280×720 的本作默认与同品类网页参照，写玩家第一眼和首分钟的三处最大差距；由同一个执行者统筹整场景的光照、表面、天气、效果与声音，保持玩法净空。只用已获许可的代码和资产；给出来源及可编辑配方。沿现有入口完成整局、帧耗和退出验证，非作者比较当前默认与改后；玩家页面不出现研究、候选或诊断入口。”这是本页整理的执行提示，不是任何作者的原提示词。

**社区反例用来定试玩问题，不直接变成品质分。** HN 有人肯定 Saltline 的氛围，也有人具体报告移动触控、指针捕获和空中敌人难辨。先在自己的目标设备复现“移动、瞄准、辨认威胁、结束与重开”，再判断是否是游戏、设备或扩展问题；不照搬帖子评分，不为尚未复现的问题增加兼容代码。社区合集用于找成品和作者原文，不作为“单提示、全自主、全自制”的证据。

**来源**：[HN 原讨论与首稿线索](https://news.ycombinator.com/item?id=50444850)、[讨论 JSON](https://hn.algolia.com/api/v1/items/50444850)、[作者提示词补充链接](https://x.com/felixrieseberg/status/2119927483994907024)（2026-11-12 核；试玩体验引自社区讨论）。

**失败反例：** 只要能启动，就将雨、反射和材质标为成功。Saltline 成品允许复杂渲染失败后降级为普通 PBR／forward；因此必须核实际生效画质和回退状态。反过来，不能因为缺作者完整日志就停掉独立的机制研究。

**可用工具：** 源码阅读定位实际调用而非打包库中同名函数；合法且获准的研究环境可按 Saltline README 用 `python3 -m http.server 8731` 打开原镜像，`?q=medium&dynres=0` 固定档位。其 `?bench=1&q=medium&dynres=0` 仅沿预设路径测帧，不是完整玩家对局。镜像未提供项目 LICENSE，Evensong 部署源码未提供可复用许可；先学机制、用自己的代码和合法素材重写，不复制整站或生成资产。

**依据**：[Saltline 固定镜像说明](https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/README.md)、[游戏启动与观察入口](https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/index.html#L6182-L6189)、[原作者帖（本轮读取受限）](https://x.com/felixrieseberg/status/2119925633564463609)、[Evensong 音频实现](https://evensong-phi.vercel.app/src/audio/audio.js)。核实 2026-11-12，证据为源码、静态预览和明确标注的镜像转述；实玩、同机位参照图、试听及案例采用未完成。

### 全 AI 制作怎样落到玩家的一次操作上

**先保留一段玩家能亲手重复的操作。** 设想玩家从雨地走进棚里，举起武器，再开第一枪。美术决定他第一眼看见谁；模型与材质要在这个距离有分量；动作、声音和敌人的反应共同交代这一枪何时命中；转头和恢复控制时的帧间隔影响下一步操作。让执行者自己选最妨碍体验的一处，改完按同一路线、正常速度再玩。需要定位原因时，才拆开看原像素裁切、动作帧或性能记录。局部变好却无法在游玩中辨认，保留为局部结论。

| 从哪里开始查 | 成品或作者留下的证据 | 下一款游戏可怎样验证 |
| --- | --- | --- |
| 场景里的材质能否通过操作辨认 | Saltline 按落脚位置取地表类型；脚步事件驱动水面效果和声音，进出指定室内区域还会渐变武器湿度。这里核到成品源码，生成过程及声音听感另计。 | 找到自己的地表或环境状态，让玩家跨过边界。先走和听，再近看贴图；检查脚已经落到另一侧时声音与表面反应是否跟上。 |
| 模型和动作分别合格，组合后为什么失真 | The Rejected Hero 由人定玩法与美术、试玩取舍，AI 接入 KayKit 模型与动作。作者报告，单角度正确的握姿到了实玩却失真，导入骨架缺少原资产的持握挂点。团队还测了攻击接触帧与踩地脚滑移，按地速和体型匹配步态。 | 在玩家实际距离完成一次转身、迈步或攻击，对齐输入、动作接触、判定和反馈。静止展示可以看轮廓；握持是否滑动、命中是否有分量，要看连续过程。 |
| 单提示作品哪些做法值得复用 | Abyssal Garden 的作者公开了初始提示，指定海带林、透水光束和沉船，要求实机飞行和只看渲染的视觉检查。按作者复盘，菜单、碰撞、画质档与音频在首稿后补入。Ashlands 的公开复盘则承认，承诺的实物参照始终没有取得，“胜过 Morrowind”这一项评分依赖对原作的记忆。 | 看原提示、谁挑选或修过资产、用什么玩家行为验证、后续还有哪些干预。自由游览能检验运动中的空间感；战斗还需检验目标可读性、受击后果和输入响应。 |

用一段可玩的版本记录开发知识时，写清「执行者自己选了什么」「玩家在哪个动作能感觉到变化」「换到什么情境会失效」。投入、模型名和检查次数可解释成本；不同作品同时换了模型、题材、资源和运行环境时，无法从成品差距单独估算模型贡献。一个可复查的反例见[大厅材质样板的试玩与近景对照](../../docs/collaboration/demo-trial-20261117.md#fps-大厅材质样板的收益边界r8)。

核实于 2026-11-19。Saltline 为[成品镜像源码](https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/index.html)静读；其余为[The Rejected Hero 作者的动画与试玩复盘](https://thecallofdiamond.itch.io/the-rejected-hero/devlog/1776953/the-rejected-hero-building-a-game-with-an-ai-agent-in-the-open-glass-box-dev-log)、[Abyssal Garden 初始提示](https://github.com/Noniv/abyssal-garden/blob/main/prompt.txt)、[作者对后续提示的说明](https://www.reddit.com/r/ClaudeAI/comments/1xw376f/i_built_a_swimmable_underwater_world_in_one_97_kb/)和[Ashlands 项目自评](https://github.com/addable-labs/ashlands/blob/main/EVALUATION.md)。外部作品的操作与听感未在此对比中实测。

### 让一处设施成为玩家能用的地方

先做一个玩家能辨认、能操作、也能看见操作结果的地方，再决定要不要扩充布景。Bruno Simon 的 Folio 2025 是作者公开制作过程的可驾驶 Web 作品，这里借鉴场景设计，不据此推断 AI 参与比例。饼干摊用旗帜和炉火让远处的建筑可辨；近处才展开操作提示。一次确认会从烤炉送出饼干、增强炉火、请求提示音并增加计数。物体、出炉口和交互点各有场景锚点，不用给每扇门再贴一个按钮。分工时可以分别制作这些资产，但验收要按一次操作：提示对应哪台设备，结果出现在何处，哪些状态在离开后仍保留？

**可以借用这种反馈组合，不能照抄俯视驾驶的选点规则。** 用原键盘分发、近距选择和饼干确认函数做 CPU 试验，用合成点位、受控提示状态和模拟的物理、音频、动画与存储接口。按下再松开 23 次，只记 23 次确认；计数与声音请求各 23 次，实际选取的出炉物体槽只有 20 个，台面上的两件展示物不被轮换。另一组反例把两个可用点放在距玩家 1.0 和 1.3 个单位处，原代码不足 2.5 都会考虑，却没有在选中后更新最小距离。仅对调注册顺序，选中项便跟着改变；不挪步、只转头也不会重新选点。这个人造重叠布局不代表原作场景出现了误选。第一人称设施应让**玩家看见的提示与实际接收操作的设施一致**；用相邻设施、原地转向和离开重进来验证，而不是只检查单台设备的正面截图。

2026-12-27 核实：[作者成品](https://bruno-simon.com/)、[作者开发日志：交互区域](https://www.youtube.com/watch?v=O8LUJicF7v4)、[饼干摊源码](https://github.com/brunosimon/folio-2025/blob/70764a94756cc4de564e493c8ba46c4b5fe03ed1/sources/Game/World/Areas/CookieArea.js)、[近距选点源码](https://github.com/brunosimon/folio-2025/blob/70764a94756cc4de564e493c8ba46c4b5fe03ed1/sources/Game/InteractivePoints.js#L576-L635)、[代码许可](https://github.com/brunosimon/folio-2025/blob/70764a94756cc4de564e493c8ba46c4b5fe03ed1/license.md)。实测覆盖控制流与接收次数，未加载整作、试听声音或移植资产。

### 让制作端自己跑一圈：先用一个可玩空间试整景方法

**适合**没有美术、已经知道玩家要做什么，但正常操作视角下还缺空间层次的网页项目。先选一段两三分钟可玩的空间，让同一执行者在目标 GPU 上自己截取玩家视角、看图并修改。不要把材质、灯光、特效拆给几个人各自交孤立小样。开始前留原图，确认完整 brief 已送达；每轮记录最明显的差距，先解决最影响玩家读路、辨人或瞄准的一处。若没有看图能力，就先交能看实图的执行者，不用测试绿灯代替。

**三段 brief 可直接改：** ① 要什么：玩家正常持枪时能分清脚下路线、现有掩体边与远端交战点；先做一条通路，不改玩法。② 几点事实：给原可玩入口、同机位清单和截图工具；锁定碰撞、镜头和状态，不增加看似可挡却可穿过的布景。③ 交付：可玩入口、代码位置、几轮正常操作视角截图，以及一例改了仍无收益的做法。留一张开枪画面验准星／目标是否被高光淹没，全景只说明空间布局。

**依据与反例：** [本端庭院试验](../../docs/collaboration/demo-trial-20261117.md#结果)支持先在目标 GPU 上做小段、自看实图；原 FPS-Like 与 demo 不是同场景同机位，不据此替换默认。[第二批 MOBA 图](../../docs/collaboration/demo-trial-20261117.md)分别是开局和技能叠加，不足以比较团战可读性；应补拍相同交战阶段，而不是继续加植被。迁入案例仍验同状态同机位、目标 GPU 整局与帧耗。材质选择见[正常视角下的冷暖与湿区](assets/materials.md#lane-lighting-from-play-view)（本端样本，2026-11-17；独立 demo 未接入案例）。

### 分工做资产，合起来验留白：Papertrails 的区块反例

给远处地标和前景陈设分派两个 Agent 时，别只给两人各一张局部目标图。指定一张**跨两组资产的玩家视角**：例如从维修棚入口接近庭院时，塔冠应从哪段墙后露出来，哪些位置是刻意遮挡。先在整景比较现状和撤去一件非玩法陈设的版本；若路口辨认没变好，就保留原构图，不为突出塔而删掉交战掩体。**是否朝向正确、能否认出地标**仍要看实际视线；邻接规则只能筛出值得先拍的位置。

[Papertrails 可玩入口](https://xikhar.github.io/papertrails/)提供了比“多代理能做游戏”更具体的样本。[作者制作帖](https://x.com/xikhar/status/2122682962647122403)称以 Fable 5.2、Opus 5.5 分项制作，以参考图盲比，按实机画面定各区域目标，再[用同一镜头逐轮比较](https://x.com/xikhar/status/2122682981664149762)。这是作者对制作过程的说明，不是独立玩家评分。下一天的[公开 MIT 源码](https://github.com/xikhar/papertrails/blob/5a284f71164ea3bd54ee788553e21f7f21a1b7b7/src/world/wfc.js#L872-L913)把构图部分变成可复演的规则：区块内先放地标会降低旁边出密林、高丘的权重，先放树林也会降低旁边出地标的权重；邻块不参与这两项判断。不能认定发布帖图片对应此提交。

**实际消融**：同一生产生成器、种子 1–8，每种取 64×64 格，原版和仅关闭上述双向留白的对照各 32,768 格。表中分母是八类指定地标的正侧邻边数，分子是接密林、高丘等六类图块的边数（不是像素遮挡率）；只算样区内的邻格。

| 地标旁接高大图块 | 同一区块 | 跨区块边界 |
|---|---:|---:|
| 原版 | 50/1,339（3.7%） | 50/258（19.4%） |
| 只关闭双向留白 | 330/1,583（20.8%） | 71/287（24.7%） |

每组 648 个生成区块、零回退，样区相邻道路／河流／草地接口零错配。种子 1 的教堂在 `(-28,-28)`，向东 `(-27,-28)` 是森林，向北 `(-28,-29)` 是树丛；它恰好位于区块角，两个接口都合法，两个方向都没有享受到区块内部的留白。**接口合规不等于构图合格。** 这是 CPU 布局反例，不是实机遮挡证明，也不代表所有种子或其他游戏。复演：取上链固定提交，在本仓库执行 `node scripts/research/papertrails-clearing.mjs <Papertrails源码目录>`（Node 24，无需安装游戏依赖；不修改源库、不载入美术、不启动浏览器）。

### 为什么批量做对了贴图，整关仍不像成品？

**先决定哪些东西靠轮廓、哪些靠表面、哪些根本看不见。** 取一个能体现本作身份的场景，留玩家正常站位、向目标接近时的视线，以及确实需要近看的物件视角。用成套合法资产建立统一基线；塔顶的辨识靠轮廓，湿地与漆面金属的区分靠受光，阀门近观才可能靠磨损刻痕。某件东西不是因为占屏小就不重要，也不是因为素材库提供 4K 就该升档。

Painkiller RTX 的制作组沿用原作关卡，不是用提示从零生成世界。他们用 PBRFusion v3 成批制作材质初稿，随后在引擎中检查整景：远小物不一律放大、只给合适的大平面做高度图，金属、玻璃等单独处理，照明按场景手调。团队估算自动化的是约八成**重复工序**，不是八成游戏美术或总工时。访谈讨论了 35 关的材料规模，2026 年 8 月对玩家发布的更新明确为前 15 关完整重制。[制作负责人和模型作者访谈](https://developer.nvidia.com/blog/how-painkiller-rtx-uses-generative-ai-to-modernize-game-assets-at-scale/)／[发布范围](https://www.nvidia.com/en-us/geforce/news/rtx-remix-dlss-4-5-ray-reconstruction-painkiller-morrowind/)（核于 2026-12-27；未实玩原 Mod，方法借鉴不等于已核其 AI 权重商用许可）。

**实测选型：七件泵管保持 1K，不为全景升至 2K。** 同一套扫描管件的两组底色、法线和 ARM（环境遮蔽、粗糙度、金属度）原图六张，1K 共 4.29 MB，2K 共 16.09 MB。保留网格、UV、场景照明和曝光，仅替换六张贴图：1280×720 的站位图里，管身直接占 1,739 个像素；只统计这些像素，平均每通道相差 0.85/255。走近目标的低机位恰被右墙挡住，管件预计所在的整块裁切无像素变化。即使专设距管列中心 1.68 m 的检查镜头，54,089 个管身像素平均也仅差 0.87/255，95% 像素的最大通道差不超过 3/255。未参与制作的评审在原像素盲对照中无法稳定区分两档；锈斑、手轮和接头在低档已经可读。多花 11.79 MB 没解决整景的玩具感。材质观察是 Blender Cycles CPU 静帧（192 spp）；另在 Three.js 装配核到六图均为 1K，抽样复核站位与遮挡，未测 WebGL 观感或帧率。换成特写交互、强掠射灯或更高输出分辨率时重测，不据此给所有材质设 1K 上限。[扫描源与分辨率](https://polyhaven.com/a/modular_industrial_pipes_01)（Jorge Camacho，[CC0](https://polyhaven.com/license)；两档文件均核对[官方清单](https://api.polyhaven.com/files/modular_industrial_pipes_01)，2026-12-27）。

## 1. 资产管线：Agent 负责搬运和规范

**先用 Coding Agent 编排规则明确的下载、导入、参数和来源记录；速度与稳定性按实际产物验证，有损几何处理不当作普通规格。**

**何时不用：** 已有成套资源或只需一次性样机时，不走完整管线。

### 1.1 推荐流程（跨引擎）

**✅ 定玩法／设备规格 → 清权选源 → 保原件与配方 → 脚本接入 → 质量验收 → 批准入库。** 生成物与正式资源隔离，同目录保存来源、版本与许可；占位资源须有替换计划。

导入参数可批量设置；简化、补洞、删小部件属有损处理，先保原网格再验画面。代码／UV 缺陷先试程序修正；语义、姿态或蒙皮错误不能靠改格式修好。误删反例见[资产返工边界](../../docs/research/2026-10-13-game-asset-editing-boundary.md#生成资产返工先判断缺陷来自哪一层)。生成数量与费用设上限，淘汰重试算入总成本。

**实作：先看缩到真实卡片尺寸的图，不先批准漂亮大图。** Star-Rush 三张选卡插画已生成并接入；首版海岸缩图更像屋檐街景，用同一母版扩海面与岸线，保留小店身份、另两张图与 CSS。

![Star-Rush 大厅海岸二改：蓝色水面与岸线更明显，三卡路线、名称与选中边框仍由原界面绘制](../../docs/img/star-rush-course-art-v2-lobby.jpg)

**可直接借走：让模型画环境，代码继续画路线、文字与选中状态；保 PNG 母版、提示词、引用关系和缩图配方，只打包选中版本的 WebP，图片失败就移除装饰、保留原卡。** [原图与配方](../../docs/research/2026-10-13-game-asset-editing-boundary.md#选卡插画实作让真实缩图决定二改)可复查。缩图认不出主题或抢走路线时，撤回插画，不重做功能层。

**依据**：入库流程与有损处理边界；误删反例；选卡插画实作（三张运行图共 40,588 字节）；核实 2026-10-23。

### 1.2 先按资产任务判断，不按品牌整体推荐

**🧪 静态、连续动作和完整供给分验。** 三档见各资源专题。

Unity 原生生成器可作小批原型；正式生产仍核兼容包、Cloud／credits、点击条款与供应商，Promote 后重验旧引用。入口见[01 §6](01-engine-integration.md#6-unity-内生成器少量原型资产的候选入口)。

**依据**：分任务采用；Unity 内置生成器入口与商业许可边界（内置不等于商业总放行）；核实 2026-10-23。

### 1.3 授权与商用门槛总表（WP1）

**✅ 先过商业生产门槛，再比较质量。** 对选定版本分别核代码、权重、输入、输出和发布渠道；开源／付费／“输出归用户”各只解决一项，不能单独放行整条管线。

| 你准备做什么 | 先取得什么证据 |
|---|---|
| 使用现成素材 | 具体包的商用、改造、嵌入发行与署名许可 |
| 本地运行模型 | 代码、指定权重及实际依赖均允许该生产用途 |
| 使用商业生成服务 | 实际账户、地区、计划、生成时间与正式导出符合合同 |
| 将资源装入游戏 | 输入、人物／声音及输出用途已清权，完成渠道披露 |
| 向玩家开放生成或分发模型 | 重新核服务提供、权重分发、终端用户与内容安全义务 |

入口筛选见 [WP1](../../docs/research/2026-10-14-game-wp1-licensing.md)；本节以离线资产为主，平台接收另核。

**依据**：商用门槛与版本拆分；[WP1](../../docs/research/2026-10-14-game-wp1-licensing.md) 许可核查（准入不保证独占或无侵权）；核实 2026-10-23。

<a id="图像开放权重与商业服务分开"></a>
<a id="3d绑定与动作主模型许可不能覆盖整套依赖"></a>
<a id="音效音乐与配音同品牌也可能适用不同协议"></a>
<a id="视频先有制作必要性再核商业生产路径"></a>

#### 生成路线的关键排除项

**按路线核已选版本与依赖，再判断能否商用。**

| 路线 | 已核版本／合同怎样影响选择（截至 2026-12 复核） |
|---|---|
| 本地图像 | Qwen-Image-2512／Edit-2511／Layered、`FLUX.2-klein-4B` 可评估商用；**Qwen-Image-2.1（Qwen Research 许可）**、`FLUX.2-klein-9B`／`FLUX.2-dev` 免费权重禁止直接商用，新型号不继承旧版 Apache 许可 |
| 云端图像 | OpenAI 现以 **`gpt-image-2.6-sunburst`／`flare`** 为主力（`1.5`／`1-mini` 已于 12-01 下线）；**Recraft V4.1** 预付费 API 享完整商用权（与免费 Studio 条款分开）；Gemini API `imagen-4.0-*` 已迁至 **`gemini-nano-banana-3`**（2026-12-08 同价接替 `2.1`，无免费 API 档，新增原生 RGBA／分层／SVG；全链路派生见 [Nano Banana 3A 管线](assets/nano-banana-3a-pipeline.md)） |
| 本地3D／动作 | TRELLIS.2 主仓／权重虽为 MIT，但 `o_voxel.postprocess.to_glb` 烘焙调非商用 NVIDIA `nvdiffrast`、默认去背 `RMBG-2.0` 为 `CC BY-NC` 且必选 `DINOv3` 需单核许可；**`Hunyuan3D-3.1` 仅提供云端按次 API（约 `$0.40`/次，未开源权重）**，开源版 `2.1` 许可证 `§5(c)` 禁止在欧盟／英国／韩国分发或展示生成 `Output`；GVHMR 与 MoCapAnything V2 默认组合不作免费商用 |
| 3D与角色服务 | **Tripo H3.1／P2.0**（免费档限非商用）、**Meshy 7.1／N1**、**Rodin Gen-2.5** 均按生成当时的付费套餐与正式导出计权；Mixamo／Spine／ActorCore 的游戏嵌入权与原始资产再分发权分开核 |
| Meshy社区陷阱 | **Meshy Free 档输出为 CC BY 4.0（带署名与再分发传染性，不可闭源免署名直发）**；Community 的 Customer Output 为 CC0，参考上传图等其余内容为 CC BY-NC 4.0 |
| 音效／配音／音乐 | **ElevenLabs Music 用于电子游戏／影视／广告发行须在普通 TTS／SFX API 之外单独核查游戏商用条款与营收上限**；Suno 付费仍须正式 Download，免费期旧歌追溯不自动转商用 |
| 本地音频及下载 | Remiqora／ACE-Step 代码为 MIT，但混装的 **YuE2-3B 权重为 CC BY-NC 4.0（禁商用）**，Stable Audio 3 受年营收 `< $1M` 社区许可约束 |
| 视频服务 | **OpenAI Sora 2 API 已于 2026-09-24 关停返回 404**；**Gemini API 三个 Veo 3.1 Preview ID 已于 2026-10-22 停服转 `gemini-omni-1.2-flash`**（Vertex AI 仍保留 `001` GA）；**Kling 4.0** 国际会员与 API 商用权分开计 |
| 本地视频 | `Wan2.2-TI2V-5B` 等指定权重可评估本地商用；LTX-2.5 社区许可含合并年营收（`US$10M` 门槛）、依赖与披露约束；务必离线归档合法母版 |

入口摘要见 [WP1](../../docs/research/2026-10-14-game-wp1-licensing.md)。

**Eleven Music 另核发行增长。** Indie 条件：单游戏累计净收入低于 US$50 万，实体及关联方上一财年全部游戏净收入低于 US$100 万；Studio Game 需 Enterprise Music，Lite 不覆盖。见[条款细目](../../docs/research/2026-10-14-game-wp1-licensing.md#核对后的采用判断)。

逐项核[图像／视频](../../docs/research/2026-10-14-game-wp1-licensing.md#图像与视频精确版本服务入口和输出分开)、[3D／动作](../../docs/research/2026-10-14-game-wp1-licensing.md#3d绑定与动作主模型许可不是整条管线许可)、[音频](../../docs/research/2026-10-14-game-wp1-licensing.md#音频具体产品下载与生成时间决定授权)及[视频导出](../../docs/research/2026-10-14-game-wp1-licensing.md#wp7追加视频编辑正式导出与自动化入口)；原生 SDK、运行时生成与跨引擎出口另核。

**依据**：各路线版本、合同与依赖差异，见 [WP1](../../docs/research/2026-10-14-game-wp1-licensing.md)（离线许可不外推运行时或跨引擎出口）；Eleven Music 发行增长条件；核实 2026-10-23。

#### 现成资源、程序化工具与编排基线

**✅ 可修改的现成资源和参数化工具是正式生产来源，不只是占位。** 先挑符合玩法与风格的包；软件开源许可不替包内素材。

| 来源 | 要保留的条件 |
|---|---|
| Kenney、Quaternius、Poly Haven 已核包 | 保存包 CC0 证据；站点、API、商标与外部内容另核 |
| game-icons 已核作者图标 | CC BY 3.0，保作者、来源、许可与改造说明 |
| Material Maker、Effekseer | 主代码／运行时许可与社区材料／样例分别核；旧 Effekseer 样例不默认可换运行时或售包 |
| Substance、EmberGen 等商业工具 | 核软件席位、素材与 trial／教育版；Substance 库资产的 AI 训练／改进限制另保留 |
| ComfyUI 与网格处理工具 | 编排器、节点、权重、输入各自清权；输出不因经 GPL 软件处理就自动 GPL |

MatLat 免费权重为非商业许可，不作商用默认；Unity 原生包与 Infinigen 配方按引擎／依赖与素材条款判断。

逐项固定版本见[复用证据](../../docs/research/2026-10-14-game-wp1-licensing.md#现成资源和编排工具)、[3D 工具](../../docs/research/2026-10-14-game-wp1-licensing.md#wp3追加现成3d资产与处理工具)和[材质／特效增补](../../docs/research/2026-10-14-game-wp1-licensing.md#wp5追加材质特效与素材复用)。

**依据**：现成资源与参数化工具作为生产来源；各包与工具许可，见 [WP1](../../docs/research/2026-10-14-game-wp1-licensing.md)；核实 2026-10-23。

### 1.4 2D采用结论：先可修改，再生成

**✅ UI 文字与布局留在引擎，图标／瓦片先找[匹配现成资产](../../docs/research/2026-10-14-game-wp2-2d-assets.md)。** 独特静态资产再🧪生成，先保批准母版、原生参考和独立图层。按透明精改、无 alpha 或本地小批任务选方案，三档见 [2D 专题](assets/2d.md)。

自动 QA、透明通道和 sprite sheet 导出仍需人工验动作与瓦片连接。

**依据**：采用顺序、三档与固定源码，见 [WP2](../../docs/research/2026-10-14-game-wp2-2d-assets.md)；自动化验收边界；核实 2026-10-23。

### 1.5 3D采用结论：原生低模与可修改结构

**✅ 成套模块／角色优先，独特刚体再🧪原生低模T2.5并锁面数；旧合格T2配方保留，高细节近景对照7.1／Rodin2.5。** 目标面数不是硬上限；场景保门、挂点和碰撞边界，角色保已知骨架。近景先走[CC0／CC-BY 来源、CREDITS 与既有 bpy 改造](assets/3d.md#licensed-closeup-assets)，完整选型、二改与成本见[3D专题](assets/3d.md)；quad／自动绑定仍须验变形。

**依据**：3D 采用、处理与许可，见 [3D专题](assets/3d.md)；核实 2026-10-23。

### 1.6 音频采用结论：离线资产，运行时调度

**✅ 短反馈先用成套CC0／jsfxr，保合格子集，缺口才换源或生成。** SFX 按事件、配音按台词 ID 离线交付；音乐按出场密度选择相容曲目／段落。循环、切换、生命周期和持续补录一起验；新批次仍另核同声音供应。三档与版本见[音频专题](assets/audio.md)。

**依据**：音频采用、版本与处理边界，见[音频专题](assets/audio.md)；核实 2026-10-23。

<a id="17-跨资源风格优先共享源资产生成只补缺口"></a>

### 1.7 跨资源风格：首版与下次扩展一起选供给

**✅ 先选能持续补齐的成套来源，再承诺风格；能复用形体就别为图标重生。** 同源模型渲染图标，颜色、文字与角标改参数；新增身份、主题、体型或动作先查配套来源。SNKRX 与 Vampire Survivors 的替换均需单独承诺后续供给。见[成套供应二改](../../docs/research/2026-10-14-game-wp8-style-consistency.md#成套供应二改先选扩展承诺再选生产路线)。

| 扩展目标 | 采用与对照 | 撤回条件 |
|---|---|---|
| 同类增量，质量优先 | 保批准母版、共享形体和多参考／分件源，不从提示词重造 | 局部修改持续串改身份、轮廓或挂点 |
| 性价比／快速本地 | 已有合法资源、同源参数；硬件合适才试已清权本地模型 | 重试、筛选、环境维护与二改总成本超过复用 |
| 新职业／体型 | 比新 rig 的旧装备／变身兼容与类别内扩；Wildermyth 采用过后一种 | 必要组合不能程序补齐就缩范围；持物图可复用，不必逐 rig 重做 |
| 高清／新版本 | 比完整供给＋局部 UI、高低规格混合与缩目标；OpenGFX2 Classic／High Def 是对照 | 低清回退破坏近看目标、辨识或风格，或目标版本玩法仍缺图 |

反例见[WP8](../../docs/research/2026-10-14-game-wp8-style-consistency.md)、[WP8类别](../../docs/research/2026-10-14-game-wp8-style-consistency.md#类别扩展补研新类别不只增加一件资产)与[OpenGFX2](../../docs/research/2026-10-14-game-wp8-style-consistency.md#完整供给不等于高规格覆盖opengfx2的二改选择)。

**🧪 反复漂移、训练源清权、成本能摊销才加 LoRA；先用于少量换色，人物／门／UI 另验，保留未训练类别与旧资产作比较。**

**✅ 保配方和批准输出，换模型先旁路比较。** ComfyUI 保存输入／权重、节点依赖版本与执行参数；seed 或 workflow 不能独立复原环境，配置变了重跑缓存与 QA。混排后由人验敌我、危险、稀有度等语义；改武器长度同时看持握、碰撞与图标。

**依据**：成套供应、类别兼容与版本源，见 [WP8](../../docs/research/2026-10-14-game-wp8-style-consistency.md)；LoRA 适用范围；配方与固定源码；核实 2026-10-23。

### 1.8 动画采用结论：骨架、位移、循环与接触分验

**✅ 已绑定角色与完整动作组优先；文本表演、视频动捕、数值控制移动按缺口选。** 固定骨架和位移权威；清零 root 不等于 loop，首尾姿态相同仍需验接触。缺动作／蒙皮时手修或换源、缩范围；自动 rig、IK 或 FBX 不补缺失内容。三档与反例见[动画专题](assets/animation.md)。

**依据**：动画采用、三档与反例，见[动画专题](assets/animation.md)；核实 2026-10-23。

### 1.9 材质与特效采用结论：共同参数源与可控时间

**✅ 同风格材质／参数图优先，玩法特效先用原生粒子；贴图或视频只补缺口。** PBR 各通道由共同结构驱动；蓄力、取消、命中留运行时，flipbook 可承内部烟火，six-way 需正确多方向源。三档、源码、实际采用与许可见[材质与特效专题](assets/materials.md)。

**依据**：材质与特效采用、许可见[材质与特效专题](assets/materials.md)；核实 2026-10-23。

### 1.10 视频采用结论：可编辑镜头先行，生成只补固定片段

**✅ 引擎镜头或静态图＋程序运动优先，无叙事收益就删；🧪生成补外观固定、少分支短镜头。** 按局部编辑、首尾控制和对白选路线。字幕、音轨与进度独立，结束／跳过／恢复走幂等出口；非目标画面不变仍需验。三档、成本与二改见[视频专题](assets/video.md)。

**依据**：视频采用、成本与许可，见[视频专题](assets/video.md)；核实 2026-10-23。

### 1.11 入库与推荐的最低记录

**入库逐项登记；换版本／提供商、新地区、跨营收门槛或转运行时生成时重查 WP1。** 保留：模型／下载来源、代码与权重许可版本、生成日期、套餐／商业许可、输入／声音权利、下载状态、署名与披露、处理与筛查。未查清只作候选；准入后按 WP2–8 比较质量、成本与引擎可用性。

**依据**：按 WP1 条款差异制定；核实 2026-10-23。

### 1.12 机器可核的资产溯源与 Steam 2026 披露分类入库门禁

**《33 号远征队》占位贴图漏删与独立游戏商店下架纠纷，本质都是靠人脑记「哪个文件是临时 AI 占位、哪个包禁商用或禁 AI 混用」。** 在项目根目录维护一份随 Git 提交的 `assets/provenance.json`，并在打包前用离线门禁强制核对「磁盘已打包资产 100% 登记 + 零 `NC`/未结清试用许可 + 自动汇总 Steam `2026-01-16` 披露类别」：

```python
#!/usr/bin/env python3
"""游戏发行前资产溯源与 Steam 2026 AI 披露边界离线校验器。"""
import json
from pathlib import Path
import sys

SHIPPED_EXTS = {".png", ".jpg", ".ktx2", ".glb", ".gltf", ".fbx", ".ogg", ".wav", ".mp3", ".mp4", ".webm"}
FORBIDDEN_LICENSES = {"CC-BY-NC", "CC-BY-NC-SA", "CC-BY-NC-ND", "TRIAL_UNLICENSED", "PLACEHOLDER_DO_NOT_SHIP"}
# Steam 2026-01-16 规则：纯代码辅助 (code_only) 免披露；仅随包预生成资产与运行时实时生成需申报
VALID_STEAM_AI_CLASSES = {"none_traditional", "exempt_code_assisted_procedural", "pre_generated_shipped", "live_generated_runtime"}


def audit_shipped_assets(shipped_dir: Path, manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries: dict[str, dict] = {item["path"]: item for item in manifest.get("assets", [])}
    errors = []
    steam_disclosure_buckets: dict[str, int] = {k: 0 for k in VALID_STEAM_AI_CLASSES}

    for p in sorted(shipped_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in SHIPPED_EXTS:
            continue
        rel = p.relative_to(shipped_dir).as_posix()
        rec = entries.get(rel)
        if not rec:
            errors.append(f"Unregistered shipped asset (potential forgotten placeholder!): {rel}")
            continue
        lic = rec.get("license", "")
        if lic in FORBIDDEN_LICENSES or "NC" in lic.upper().split("-"):
            errors.append(f"Blocked non-commercial or placeholder license '{lic}' on shipped asset: {rel}")
        ai_cls = rec.get("steam_ai_class", "")
        if ai_cls not in VALID_STEAM_AI_CLASSES:
            errors.append(f"Invalid steam_ai_class '{ai_cls}' on {rel}")
        else:
            steam_disclosure_buckets[ai_cls] += 1

    requires_steam_pre_gen_disclosure = steam_disclosure_buckets["pre_generated_shipped"] > 0
    requires_steam_live_gen_disclosure = steam_disclosure_buckets["live_generated_runtime"] > 0
    return {
        "checked_shipped_files": sum(steam_disclosure_buckets.values()),
        "steam_2026_pre_generated_disclosure_required": requires_steam_pre_gen_disclosure,
        "steam_2026_live_generated_disclosure_required": requires_steam_live_gen_disclosure,
        "buckets": steam_disclosure_buckets,
        "errors": errors,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 check_asset_provenance.py <shipped_assets_dir> <provenance.json>", file=sys.stderr)
        sys.exit(2)
    rep = audit_shipped_assets(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    sys.exit(1 if rep["errors"] else 0)
```

## 2. 游戏运行时的 AI

**固定叙事仍是默认起点。** ink 状态叙事与开放说服各适其玩法；见[叙事研究](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#运行时叙事开放表达知识解锁与离线承诺)。

**先决定断网时保留什么玩法。** 可选闲聊回固定内容，核心开放说服须定义暂停／恢复或本地版本；Vaudeville 本地也有设备与语言成本，不能当免费兜底。

**台词生成和剧情提交分开。** 角色只收当前可知信息；关键词可提议解锁，进度与权限由游戏核验。Vaudeville 编辑器可作配置参照；提前泄题风险须自行验收。

**依据**：固定叙事与开放表达；Vaudeville 的离线与语言成本；台词提交边界；核实 2026-10-23。

### 功能道具：生成形体，复用已定义行为

**✅ 有限改装先用预制模块与参数；玩家创造本身是核心才试运行时生成。** Dream Racers 三词造车是近期参照；同样词语也可映射到已批准部件与数值，先比较生成几何的表达价值；运行时路线不等于更省开发费。

**行为仍由游戏定义。** Roblox 指南把多部件生成与 retargetable scripts 分开；形状变了，驾驶、挂点与合法能力仍须接入验收。人定功能、预算与体验；接口范围另核。

**二改要同时验旧作品。** Trailmakers 给旧铰链加模式后仍保旧默认，又热修旧蓝图回归，预制路线也有兼容成本。加能力时保对象身份、行为版本和旧默认，并验保存重载、取消后迟到结果与失败回退。批准车辆可保当前局可玩，但未必保住创造玩法。

**依据**：Dream Racers 与预制模块取舍；Roblox 行为接入与 Trailmakers 兼容成本（未证明 Roblox 产物可直接用于 Unity／Unreal）；三路成本与接受设计，见[同题研究](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#p63玩家造车生成的是形体还是新玩法)；核实 2026-10-23。

### 受限动作：先问玩家因此能做什么

**✅ 已知状态足够决定行为，就保留规则。** 固定规则用脚本，连续需求用已有评分，任务组合与打断用已有行为树；仅需“跟随／等待”菜单时不增加模型。

**👀 模型只提议高层动作和对象，既有逻辑负责执行。** Mantella 的 Follow 由游戏脚本落实，缺参时可能回退为整场会话动作。执行边界须拒绝缺失／失效对象及过期请求，兼容路径不扩大作用范围。

**⛔ 没有新增可感知选择，或模型说完成却未改变世界，就缩回菜单／规则。** 同场景对照对象状态、取消后迟到回复、延迟、费用及玩家理解；见[受限动作研究](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#受限动作补研开放意图不等于更强战斗-ai)。

**近期采用把“会说”推进到“能触发行动”，但尚无通用胜率。** Ubisoft Teammates 是语音队友的可玩研究；inZOI v0.10.0 用位置／活动上下文驱动 Smart Zoi 并标记所选动作。采用时验真实状态与玩家理解，不以单条好评替代菜单／规则对照。V2EX 实践可借“合法候选→模型选择→schema 与业务校验→执行”，源码与许可未核，不作可复制底座。

**依据**：Factorio 规则倒推；Mantella 执行边界；AI People 与同场景对照；Teammates、Smart Zoi 与 V2EX 实践，见[受限动作](../../docs/research/2026-10-14-game-wp11-gameplay-architecture.md#受限动作补研开放意图不等于更强战斗-ai)；核实 2026-10-23。

### 世界输出：可编辑场景、功能对象与交互视频分开

**🧪 需要三维空间，可把 Marble 与模块化场景作对照；要可开门、可驾驶、可存档的世界，还要自己的对象语义与行为。** Marble 的 Chisel 用粗布局约束结构、提示控制风格，支持编辑／扩展／组合；导出的 splat、粗 collider 和视觉 mesh 用途不同。几何可编辑不等于门与车辆已成为独立功能对象；Unity／Unreal 接入还要验导出、碰撞、导航、材质与设备预算。

**👀 Project Genie 可试短时探索，但 Revisit 不是恢复旧世界状态。** [当前官方帮助](https://support.google.com/labs/answer/16875695?hl=en)允许 Google AI Ultra 可用地区 18+ 订阅者使用，每次 60 秒；Revisit 以同提示重生成，结果可能不同。需旧状态续玩就不能当存档恢复。

**👀 前沿研究值得借分层，不值得直接替换引擎。** WorldMind 分开状态、NPC 决策、时序与视频生成；Orchestrated Reality 让模型提议 JSON 差异，校验后提交世界状态。前者不交付 Unity NPC SDK；后者仍是小规模 WIP、玩家研究待做；schema 外漂移、调用回放与并发费用仍有缺口。

**先走完整个目标区域，再改一扇门。** Clarence Dadson 的[2026-09 Marble亲测](https://design4real.de/en/world-labs-marble-practical-test/)报告中心外质量下降、派生 mesh 不理想，以及 Unity／UE 组合的深度、碰撞和性能问题。

据此比较行走区域、splat／mesh、混合几何与碰撞、目标设备和接入总成本；达不到就缩范围、限背景或换模块。二改门仍须保旧身份、状态和非目标外观；视频另验反馈与连续性。

**依据**：Marble 可编辑几何与工程接入；[Project Genie 官方帮助](https://support.google.com/labs/answer/16875695?hl=en)（Atlas 2026-09 为未来能力）；WorldMind／Orchestrated Reality 分层；[Marble 亲测](https://design4real.de/en/world-labs-marble-practical-test/)；核实 2026-10-23。

### 完整成本与第二次修改：按交付承诺算账

**✅ 比“一次真实交付＋下一次变更”的总投入，不比单次生成价。** Agent 记录候选、失败、筛选和接入工时；人决定质量、收益和等待是否值得。

| 路线 | 首次与持续成本 | 第二次修改必须保住什么 |
|---|---|---|
| 现成／程序化／离线生成 | 采购／许可、调用、淘汰重试、处理、存储、接入与设备性能；程序化也有维护 | 批准源、身份与引用；新旧混排、旧存档与设备；不因新模型全量重生 |
| 运行时对象／NPC | 每玩家全程调用与重试、上下文／语音、安全审核、等待；本地计最低设备和分发更新 | 行为与schema版本、合法能力、旧作品；取消后迟到结果、断网／停服承诺 |
| 世界生成／托管原型 | 生成外的编辑、几何接入、行为重建、托管与退出 | 已交付内容能否重开／续编；仅视频下载不算工程退出 |

模型调用放可替换接口，测试用固定回复；复演记录实际调用与状态。可选闲聊可回固定台词；核心开放说服／创造须明确暂停、保作品或退出模式，不能宣称降级后玩法未损。规则可无头验，真实呈现与玩家选择沿[02验证选择](02-verification-and-playtesting.md#1-30-秒结论这次改动什么结果还没有证据)分验；运行时过滤、分级和披露见下节。

## 3. 外部约束：披露与玩家态度

**✅ 生成许可与发布渠道分别检查。** 后台未访问的边界见 [WP1 发布渠道](../../docs/research/2026-10-14-game-wp1-licensing.md#发布渠道不能被生成许可替代)。

**何时不用：** 权限或渠道未清时不用；美术不符合授权与一致性验收时，改用重生成、程序处理或现成资源。

- **Steam（2026-01-16 披露表改版明确豁免 AI 编程助手）**：Valve 于 2026 年 1 月重写 AI 披露问卷后，明确**仅要求披露随游戏发布、由玩家实际消费（看到或听到）的 AI 生成内容**（美术、音频、叙事文本、本地化等，继续区分预生成与带安全护栏的运行时实时生成），**使用 Claude Code、Codex、Grok Build（原 Cursor）、GitHub Copilot 等编码助手编写游戏代码被明确列为开发效率工具豁免项，无需勾选 AI 内容披露**（[2026 规则详解](https://www.strayspark.studio/blog/steam-ai-disclosure-rules-2026-indie-developer-guide)）。
- **Unity Asset Store**：AI 内容说明适用于资产销售提交，不是所有 Unity 游戏的统一条款
- **Fab**：Standard License 允许商业整合、禁止独立再分发；购买时核完整 EULA 与商品许可
- **Godot**：引擎贡献与 Asset Store 按各自渠道规则判断

行业统计：

| 事实 | 来源 |
|---|---|
| GDC 2026：36% 的受访从业者在工作中用生成式 AI；**52% 认为它对行业有害**，视觉／技术美术 64%、设计与叙事 63%、程序开发 59% 组内负面较高 | [GDC 官方摘要](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/) |
| Steam：截至 2026-11-02，2026 年 Steam 新发游戏的 AI 披露率已升至 **40.1%**（2024 年为 13.2%，2026 年 10 月单月近半数新游披露）；早期普查中披露组达 ≥100 评测比例约为未披露组的 55%，失败组更集中于粗糙直出 AI 美术，成功组多用于配音与本地化（**仅关联，不作因果**） | [2026-11 统计](https://digg.com/entertainment/qm7i1ox2) · [Sulka Haro 普查](https://fragwyz.substack.com/p/three-years-of-ai-on-steam) |
| 2025-12《光与影：33号远征队》因开发使用生成式AI 被撤销 Indie Game Awards 年度游戏与首作奖；Sandfall 澄清占位贴图在发售后五天内移除，而非发售前 | [开发方澄清](https://elpais.com/cultura/2025-06-28/la-revolucion-creativa-low-cost-cuando-la-tecnologia-pone-el-arte-al-alcance-de-todos.html)；[撤奖声明](https://www.gamesradar.com/games/rpg/clair-obscur-expedition-33s-controversial-goty-wins-at-the-indie-game-awards-retracted-after-the-rpgs-use-of-generative-ai/) |
| Godot 2026-06-30 收紧贡献政策；有限辅助与实质生成分开，Asset Store 另有规则 | [Godot 官方贡献政策](https://contributing.godotengine.org/en/latest/development/contribution_rules.html#ai-assisted-contributions)、[核查记录](../../docs/research/2026-10-13-godot-contribution-policy.md) |

**对制作与交付的含义**：

| 用途 | 建议 |
|---|---|
| 代码、工具、管线、测试、本地化 | ✅ 优先探索工程用途；按项目／接收渠道政策使用并验证，披露不是准入 |
| 配音、辅助文本 | 🧪 有授权、经人工审核、如实披露 |
| 正式美术（角色、主视觉、宣传图） | 🧪 先过 §1.3 授权与显示／一致性验收；不符合就重生成、程序处理或用现成资源，不以人工修图兜底 |
| 向开源引擎或插件贡献代码 | 先读对方的贡献政策 |
| 商店披露 | 如实、具体地写明用途和人工审核环节 |

**依据**（2026-10-20 核查）：[GDC 2026 状态报告](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/) · [Sulka Haro Steam 普查](https://fragwyz.substack.com/p/three-years-of-ai-on-steam) · [Clair Obscur 澄清](https://elpais.com/cultura/2025-06-28/la-revolucion-creativa-low-cost-cuando-la-tecnologia-pone-el-arte-al-alcance-de-todos.html) / [撤奖声明](https://www.gamesradar.com/games/rpg/clair-obscur-expedition-33s-controversial-goty-wins-at-the-indie-game-awards-retracted-after-the-rpgs-use-of-generative-ai/) · [Godot 贡献政策](https://contributing.godotengine.org/en/latest/development/contribution_rules.html#ai-assisted-contributions) · 完整发布边界见 [WP1](../../docs/research/2026-10-14-game-wp1-licensing.md#发布渠道不能被生成许可替代)。
