# 关卡与遭遇：从可玩布局到值得再玩的一关

**默认先做一关可快速修改的真实玩法布局：一个清楚的体验主题、一条必经路线、一个有代价的可选分支，再用现有角色、敌人和胜负规则试玩。** 空间尺度还不确定时用原语白盒；已有成熟网格／模块编辑器时直接摆真组件，不必额外造一份白盒。先让玩家在空间里作选择，再决定美术和生成规模。

本页补全 [Gameplay 架构](05-gameplay-architecture.md)的关卡制作链；生命周期、存档和战斗规则仍归原模块。适合单人程序制作紧凑的动作／探索关卡；竞技地图还需双方出生、回防、交战时间与多人平衡验证。已解析 LDtk 官方样例验证数据分层。

## 1. 先选择制作路线，而不是选择地图生成器

| 当前问题 | 默认做法 | 何时换路线 |
|---|---|---|
| 3D 移动、镜头和战斗空间还没确定 | ✅ 现引擎原语／现成模块；Unity 需要挤出和面编辑时接 ProBuilder | 一组 Cube 就能测走廊宽度时，不先学完整建模工具 |
| 2D 房间、格子地形与交互点较多 | ✅ 保项目现有 Tilemap／编辑器；新增独立作者源时评估 LDtk 的 IntGrid＋Entities | 已有 Tiled 等导入链就继续用，不为这页迁移 |
| 玩法和编辑器已经成熟 | ✅ 用真敌人、真门、真奖励直接做可玩关卡 | 内容昂贵到不敢删、空间还在大改时，退回廉价占位 |
| 核心卖点是反复探索新组合 | 🧪 先手做合格房间，再限制连接、入口和内容组合 | 新鲜感依赖随机性且能持续检验种子时才扩生成；不要用随机摆怪代替遭遇设计 |
| 现工程是 Unreal | ✅ 沿已有角色、Level 和 Actor 制作布局，用原语／建模工具改几何 | 不为复用 Unity 工具换引擎；官方 Quick Start 只教搭房间，不保证关卡设计成立 |

**优秀制作流程不等于每次都“纸图→白盒→精装”。** Steve Lee 在 GDC 2025 分享《Tactical Breach Wizards》：编辑器已就绪、角色与敌人能力按需提供，直接做真实关卡比额外画草图更快，没有单独白盒阶段。值得借的是缩短“改想法→玩结果”，不是照搬其回合制尺寸。它的另一条质量参照是每关有可辨识的概念；同一批能力通过新组合产生新问题，而不只是数量递增。

Unity 默认也不是“ProBuilder 当前最好”。它适合场景内快速几何调整；2025 年真实用户同时报告对齐、选择和版本迁移摩擦。先在锁定包中完成一间房的移动、开口、碰撞与重载，再决定是否扩用。熟悉现有模块摆放的人不必被迫迁移。

依据与核实（2026-10-26）：[Steve Lee GDC 2025 原始演讲稿](https://media.gdcvault.com/gdc2025/Slides/Lee_Steve_TheUnusualLevel.pdf)、[ProBuilder 官方手册](https://docs.unity3d.com/Packages/com.unity.probuilder@6.0/manual/index.html)、[用户原帖与不同工作流](https://www.reddit.com/r/Unity3D/comments/1oqd2qc/am_i_the_only_one_who_struggles_a_lot_with/)、[UE 官方起点](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-designer-quick-start-in-unreal-engine)。

## 2. 第一关只证明一个有趣的选择

**先写玩家会做什么，不写“做一个废弃工厂”。** 示例目标：“玩家先看见控制高台的远程敌人，再在短而暴露的直路与长但能绕后的侧路之间选择；夺下高台后打开返回入口的捷径。”这是原创教学示例，不是某作品地图复刻。

准备四个东西即可开工：

1. **现有玩法基线**：角色移动／冲刺、视角、敌人射程和攻击预告、死亡与重试都用项目现成实现。若这些仍大改，关卡尺寸也只作暂定。
2. **本关概念**：一句选择及其代价；先保留两个敌人职能，例如压制与逼迫移动，而非十个只差血量的变体。
3. **一个短路线图**：入口、第一次观察、交战、喘息、可选风险、终点。路线上每段有作用；无作用的长路先删。
4. **一组可换的占位组件**：地面／墙／坡道／遮挡，出生点、敌人点、门和补给。颜色表达危险／可交互／背景，不以细节数量表示完成。

```mermaid
flowchart LR
  A["安全入口 / 看见目标"] --> B["低压试一次机制"]
  B --> C{"观察高台后选路线"}
  C --> D["直路：短 / 暴露"]
  C --> E["侧路：长 / 局部风险"]
  D --> F["组合遭遇 / 夺下高台"]
  E --> F
  F --> G["喘息 / 奖励 / 看见下一目标"]
  F --> H["开启回入口捷径"]
```

图是空间意图，不是自动成立的玩法。侧路必须改变接敌方向、资源或观察条件；如果只是多走一截同样的走廊，它没有选择价值。玩家可以跳过的奖励放在支路，关卡完成所需能力／任务条件不能因选路而永久错过。

## 3. 用角色和摄像机决定尺寸

**做一个小型动作标尺区，再搭完整布局。** 用当前角色实走单人通道、双敌交会、转角、坡道与落差；把实际能顺畅通过的尺寸作为组件参数，不从现实建筑尺寸直接推“游戏一定舒服”。

| 需要判断的空间 | 怎么设起点 | 试玩时看什么 |
|---|---|---|
| 暴露路段 | 以当前移动速度估算暴露时间：距离／速度；另计起步、转向、开火和敌人反应 | 玩家是否有机会理解并执行换位，而不是出门即被无解命中 |
| 掩体与射击孔 | 用真实镜头、枪口／投射物轨迹、站立／蹲下姿态测试 | 镜头看得见却打不到；肩侧镜头被竖柱挡住；退后一步突然暴露 |
| 近战区域 | 两侧留真实闪避、敌人包围和摄像机旋转空间 | 玩家能读到攻击并选方向，墙边不持续被镜头遮挡 |
| 高台与坡道 | 从进入该区域时的视角看地标与敌人，不只用俯视编辑视图 | 高度提供信息／路线变化，还是迫使玩家持续找屏外威胁 |
| 门洞与捷径 | 用碰撞体、敌人导航尺寸与门的实际打开状态测试 | 视觉可通但角色或 AI 过不去，重试后路径含义改变 |

不要把“全灰”理解成可以延后辨识。占位阶段就应有敌人与背景的轮廓／明度差，以及可见的入口和目标。2026 年一份真实白盒反馈指出肩侧镜头与掩体冲突、进入时缺乏观察机会；作者解释自己想直接投入战斗。这不是谁的审美必胜，而是要把“突入紧张”与“来不及看懂”分开验证。

依据与核实（2026-10-26）：[白盒作者与试玩反馈原帖](https://www.reddit.com/r/UnrealEngine5/comments/1sfpici/ive_been_learning_level_design_for_3_months/)、[Level Design Book：可玩白盒与尺度](https://book.leveldesignbook.com/process/blockout)。表中尺寸推导是项目起点，不提供通用最佳米数。

### 岔路的光该落在哪一侧？

**从玩家第一次要选路的位置，比主路和支路，不比整张图有多亮。** 先写清希望玩家注意什么、另一条路是否仍值得探索。锁住视角和曝光，只调整局部灯，让光落在入口的门框、内壁或门槛上；不要只把灯具自身做亮。若支路仍可选，保留它的入口轮廓。《Redfall》的巢穴关卡用远处屋顶的红光定位建筑，近处则用轨道和门内暖光指向入口。若玩法靠躲在阴影中，亮门可以表示值得注意却更危险，不能一律解释成安全路线。

![同一对门的两次 CPU 渲染：上图照亮左边支路，下图照亮右边主路，两图整体明度近乎相同](../../docs/img/2026-12-27-crossroads-light-placement.webp)

原创双门样例把右侧 02 设为主路。Blender 4.3.2／Cycles CPU 固定几何、材质、1.62 m 眼高及 AgX 曝光，仅交换两门面光的 700 W 与 20 W。两张原始 PNG 换算出的全图平均明度 L* 都是 32.4，左／右门槛相同地面区域的中位数却从 77.9／28.1 变为 28.2／77.9。全图统计分不出灯在强调哪条路。这只证明画面重心可控；回到可玩关卡，让不知目标位置的人从正常入口走，分别问“你认为主路是哪条”“为什么选了这条”，别把主动探支路记成迷路。

来源（2026-12-27 核实）：[Lilian Chow 讲解其巢穴关卡构图](https://vsquad.art/blog/expert-interviews/how-aaa-games-build-living-worlds/) · [《Thick As Thieves》美术总监 Matt Moore 解释明暗与风险](https://www.creativebloq.com/3d/video-game-design/how-unreal-engine-5-helped-thick-as-thieves-build-its-gorgeous-magic-punk-world) · [Unity：在实际选路点使用引导线](https://unity.com/blog/level-design-basics) · [Epic：固定曝光、用局部灯标出兴趣点](https://dev.epicgames.com/documentation/en-us/unreal-engine/artist-02-light-a-scene)。

### 地标能从两面辨认，不等于两面都能操作

灰盒阶段画出两个不同的量：**从哪里能认出装置，站在哪里满足操作的位置条件**。标识可以对称，操作区不一定对称。若两者不重合，保留两面的状态灯作远处地标，让地面导向指向真正的操作区；不要把每个灯窗都做成“站在这里按键”的暗示。UE 的 [Smart Object 槽](https://dev.epicgames.com/documentation/en-us/unreal-engine/smart-objects-in-unreal-engine---overview)将交互位置与朝向相对于物体锚点定义，而非从外观猜测。

**实测范围（2026-12-26）：** 固定 FPS 检修站 [场景数据](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/content/map.ts#L8-L21)、[双面贴装](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/render/relay-service.ts#L59-L68)与[初次交互距离判断](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/sim/game.ts#L387-L393)：在模拟坐标中心线，离两侧墙面各 0.80 m 的两点距圈心分别为 1.25 m 与 3.95 m，只有前者在 2 m 半径内。这个几何反例只证距离条件不同，不证玩家会误会；玩家是否被导到正确位置，要让其在普通入口分别从两面接近再判。

**长按的进度属于动作，不属于射线打到的那片网格。** [Luanti 5.18.1](https://github.com/luanti-org/luanti/releases/tag/5.18.1) 的[命中比较](https://github.com/luanti-org/luanti/blob/d4692a50d06084b2ad422a8c6b050693563225af/src/util/pointedthing.cpp#L73-L93)会区分方块的面，但[持续挖掘](https://github.com/luanti-org/luanti/blob/d4692a50d06084b2ad422a8c6b050693563225af/src/client/game.cpp#L2748-L2770)允许视线滑过同一块的棱。2026-12-26 抽取这两个原版 C++ 分支编译，用替身记录停止命令和裂纹撤销：从 0.75 秒出发，保持原面、转到同块另一面都保留 0.75 秒；换块、移向空处、松键各自清零，且各停止、撤销一次。仅测这一步判定，不是客户端实玩。

不要照搬“移向空处就断”：FPS 检修站[按住动作的实际规则](https://github.com/dbvv1/FPS-Like/blob/e75255fd350145bb6eeb290bad83c81d5073c471/src/candidates/offline-training-v1/sim/game.ts#L390-L402)看操作者、阵营／携带状态、距离、移动等资格和当前阶段，不看朝向。做多部件装置时，对照两条输入：原地按住只转镜头，进度应连续；同位置同镜头松键，进度应中断。反馈跟这条规则走，不给灯框、铭牌分别挂计时器。

### 标签还能看见时，动作是否还能开始？

**提示防闪和动作宽限要分开设计。** 在近距离抓取游戏里，目标短暂脱离准星后仍允许按键，可以容忍短暂失准；在争夺同一个检修站的对局里，让旧标签多留几帧，不应把过期的位置资格也交给玩家。分别验“失去目标后才按键”和“失去目标同时有了新目标”，别只看标签消失得是否平滑。

《Operación Siesta》作者用 71 个 Agent 分七条工作流制作一间可探索的 3D 客厅。其抓取不是简单延迟切换：在 Three.js r170 上运行原版交互模块，以替身提供物理命中，固定 60 步/秒。先选中 0.4 米处的可拉物，再把相机移到距它 2.4 米处并转身，之后不再命中。第 12 步（0.20 秒）才按住 E，旧目标仍开始拉动，第 63 步发出拉动完成事件；第 21 步（0.35 秒）才按则没有开始。若转身当步命中新的可拉物，E 当步作用于新物。FPS 检修站应保留按当步距离与操作者裁决的规则，不引入这 0.3 秒；若以后调整边缘提示，验旧标签尚在时圈外按键仍不开始。这里仅运行交互模块并看过[作者的客厅画面](https://github.com/alandaitch/operacion-siesta/blob/8157953526d0ff5a3d7c5b0a543f4c64dbb4c6bf/docs/frames/hero.png)，未整局实玩或验证玩家偏好。

来源（2026-12-27）：[制作复盘与试玩入口](https://github.com/alandaitch/operacion-siesta/tree/8157953526d0ff5a3d7c5b0a543f4c64dbb4c6bf#how-it-was-built) · [原版目标保留与切换](https://github.com/alandaitch/operacion-siesta/blob/8157953526d0ff5a3d7c5b0a543f4c64dbb4c6bf/src/gameplay/interactions.js#L233-L263) · [真实按键消费](https://github.com/alandaitch/operacion-siesta/blob/8157953526d0ff5a3d7c5b0a543f4c64dbb4c6bf/src/gameplay/interactions.js#L864-L887) · [FPS 检修站资格选择](https://github.com/dbvv1/FPS-LIke/blob/a1834ea98f3f916b614de6a33f41896465001618/src/candidates/offline-training-v1/sim/game.ts#L390-L403)。

## 4. 编排遭遇：改变问题，不只增加敌人数

**先单独介绍一种威胁，再让两种互补威胁与空间相互作用。** 示例先让玩家处理会明确预告的高台射手；组合遭遇加入迫使离开掩体的近战单位。射手控制一条路线，但侧路仍提供可读的对策。不要同时换新敌人、缩小场地、减少补给再增加波次，否则失败无法归因。

- **观察到承诺**：首轮允许识别目标、危险方向和一处可用位置；突袭段可以压缩准备，但用声音、入口动作或前一段建立预期。
- **活动敌人决定实际压力**：同时瞄准、包抄、封路的单位比房间总数更重要。沿已有 AI／Spawner 设置激活条件、加入顺序与空间分布；一批倒下后不必立刻刷同数量下一批。
- **高峰后有变化**：喘息可以是安全观察、补给选择、短探索或打开捷径，不必都关门发奖励。补给放在风险位置会改变选择，免费放脚下只会改资源曲线。
- **胜利后看得出结果**：高台被夺下、门打开、原来危险的路线变安全；下一目标清楚。完成条件沿现有任务规则，不从“视野里没敌人”猜通关。
- **难度分开调**：先改攻击重叠、空间逃生机会与读招时间，再决定血量／伤害是否需要变；保留关卡主题，避免简单档变成无事可做。

给自己一个低成本记录：每段的玩家问题、敌人职能、可用对策、结束后的新信息。它比密密麻麻的秒表脚本更能支撑改关。实际节奏仍由试玩决定；固定步长回放能验行为，却不能自动判断紧张和疲劳。

**重复游玩开始可预测时，先试改变危险出现的时机。** TAKE ZERO 作者描述，Agent 编写的传统运行时导演按地图和队伍处境安排声源、假警报、威胁与喘息；游戏运行时无需调用语言模型，人负责选择合作生存的体验方向并反复试玩。可对照 Valve 在《求生之路》公开的做法：在原敌人和路线的基础上，用队伍压力调节危险出现的节奏，保留紧张与释放。让 Agent 用同一小段分别重放顺利通过和队伍濒危的过程，查恢复窗口有没有出现、下一次威胁是否仍可读；再由玩家判断是否更愿意重玩。固定教学或强调记招的遭遇通常受益于稳定时序，先沿用作者编排。两篇材料分别是 AI 制作案例的作者报告与成熟游戏的设计依据，未在本仓接入动态导演。[TAKE ZERO 制作复盘](https://izhard.itch.io/take-zero/devlog/1780259/we-never-opened-the-unreal-editor-before-how-an-ai-agent-built-take-zero-in-four-days) · [Valve 技术讲座，第 78–92 页](https://cdn.akamai.steamstatic.com/apps/valve/2009/ai_systems_of_l4d_mike_booth.pdf#page=78)（2026-11-19 核实）

<a id="chapter-timing"></a>

### 先定位哪一段超时，再改该段需求

**👀 按章节记录完成时间和等待原因，再调整造成拖延的目标。** Solhex 作者的 v99 日志记第 4 章解码耗时 26 分钟，超过自定 15 分钟窗口，于是把需求从 30 降至 20 张数据卡，test player 约快 3 分钟。可借的是先定位超时章节再调需求，不是统一缩短全部关卡；约快 3 分钟并不证明已达到 15 分钟。日志中第 1–6 章 53 分钟是作者跨当晚多个版本的有效游玩，不能充当同一构建的前后对照。

作者自述负责设计试玩、Claude 编码；v99 当轮只核日志，未实玩该版或复现 test player，也未取得代码／素材复用许可。来源：[Solhex 开发日志](https://kraigadams.com/solhex/devlog/)v99，2026-10-19 03:40（纽约时间）；核实 2026-11-06。

<a id="tutorial-input-and-result"></a>
### 首局教学：分别反馈操作和目标进展

**🧪 将操作反馈与目标完成分开验，尤其保留“指令已发出、结果尚未发生”的等待段。** Solhex v173 实玩中，采矿卡已勾选选船、右键移动，但货舱只有16/42时仍停在采矿目标，满舱才切到返航；返航指令打勾后仍等实际靠港卸货、货舱归零，才进入建造。FPS／MOBA 首局及重开后的检查也应响应真实输入，再用玩法结果推进任务，不能把按键或按钮成功当作已经完成交互。

**教学卡还要解释当前为什么做不了，并给出恢复操作。** 同版续玩到第一章9/13，造 constructor 时矿石只剩8、需要15：建造按钮显示缺7，卡片同时指向铁矿碎块，并说明选船后右键前往。开发者应按实际资源重新计算缺口和下一步，不能只有禁用按钮或重复“建造”目标。前一步铁产出从4/10、7/10推进到完成；“Ten iron bars”叙事在4/10时已出现，不能拿日志文案代替目标计数验收。

**把“已经产出”“送到使用者”和“动作生效”分别接到可见状态。** 同一存档补矿后接通弹药生产，教程计数到10发进入11/13，但船尚未装弹；卡片解释无人机正在搬运，随后船面板才显示14/14和已就绪。Sensor建成、按下Ping后仍是13/13，充能结束、探测结果出现才进入第二章。长动作应告诉玩家正在等运输、充能还是规则结果，不让人重复点已成功的按钮。

**等待时可提示并行准备，但要说清它与当前主线的关系。** 第二章飞往淡显铜矿时，界面给出上次位置、预计航时与低速原因；出航时建议准备冶炼炉，返航时改为选择铜配方并接入输送；船带 24 份铜返航时目标仍 0/10，卸货后才进入 2/6。接下来的实际主目标是装入电源核心：卡片说明核心上船、靠港后由无人机送入 RTG，电力条将增加一核心。准备炉的建议没有取代这条主线。后续拾到一核心，船舱已显示持有时目标仍为2/6、0/1；返港后RTG由1增至2核心、电量上限6060→12060，才进入3/6建铜炉。运输中的持有与安装完成要各有状态，不让玩家误以为拾取已完成整条任务；铜炉与铜生产仍未完成。

**自动恢复接管操作时，说明原因并保住已取得的成果。** 同档电池耗尽后，右键改航被“Battery flat: drifting home”解释，船自动漂回港；货舱42/42卸成0、铜库存24→62，电池与弹药补满，船体恢复到100。无修理包时面板显示慢修及剩余秒数，日志说明只损失时间。可借的是把输入为何无效、成果是否保留、还要等多久一起反馈；不能把船恢复当作站点模块也已修好。

**恢复建议也要跟当前目标一起切换。** Sensor已经建好、Ping正在充能时，卡片仍显示再造一件所缺的14矿及回采建议。那是额外建造按钮的缺口，并不阻碍本次探测跨章；把这条提示放在当前目标下，容易把正常等待说成资源阻塞。已完成建造后，应优先显示充能／探测进度，再把额外建造的资源要求留给对应按钮。

![Solhex v173：Sensor正在充能，教程仍同时显示额外建造的缺矿提示](../../docs/img/2026-11-12-solhex-ping-charging.jpg)

![Solhex v173：探测完成后进入第二章，目标为带回10份铜矿](../../docs/img/2026-11-12-solhex-chapter2.jpg)

![Solhex v173：返港安装后RTG有2核心，主线进入3/6建铜炉，并显示缺14铁矿](../../docs/img/2026-11-12-solhex-core-installed.jpg)

作者 v173 复盘说修改来自新玩家在部署基地后、采矿前停住的记录。本端跨六次会话从新游戏推进第一章 1/13 至第二章 Copper 3/6，电源核心已安装，菜单累计 55 分钟，部分使用游戏自身×4；这是游戏内累计时间，不是连续实时时长。此前取消“New game”的清档确认保留进度，在8/13、7/10暂停刷新也恢复目标和计数，但倍速回到×1。第二章飞行中暂停、查看设置并继续后保留原航线；末次走通电池耗尽返航恢复与核心安装，建铜炉仍缺14铁矿，已菜单暂停保档。陨石将撞击时倍速自动回到×1并说明原因；实见模块受损，修复未完成。未比较旧版、确认重开、经历死亡或完整终局，不据此推断留存改善或复现上文v99章节时长。

来源：[v173 作者复盘](https://kraigadams.com/solhex/devlog/#v173)（2026-11-11 核）；[公开试玩入口](https://kraigadams.com/solhex/play/#norec)的原生浏览器二维实玩与截图摄于 2026-11-12（未测音频与帧耗）。

## 5. 接进已有工程，不另写一套关卡游戏

### Unity／Unreal：一个关卡入口，复用现有运行逻辑

**复制一个已能启动的测试场景，保住 Bootstrap、玩家与输入配置，再替换布局。** 把碰撞／导航、视觉表现、玩法点位分组；用现有 EncounterRunner、Spawner 或同等接口消费敌人定义和场景锚点。已有系统叫别的名字就沿其入口，不为了文档改架构。

程序员的第一步是查清“谁开始这一关、谁创建敌人、谁判完成、谁重试”，然后只加本关内容与必要适配。没有遭遇数据时，先用一个序列化定义保存敌人引用、出现条件、点位与完成规则即可，不先写图编辑器。作者工具接 [内容作者工具](unity/05-content-authoring-tools.md)，规则与持久状态接 [Gameplay](05-gameplay-architecture.md)。

Unity 需要改几何时从项目兼容的 `com.unity.probuilder` 与官方菜单开始；脚本化生成才读对应版本 API。此次源码 HEAD 为 6.1.3、要求 Unity 6000.0，而 6.0 文档显示 6.0.9，不能按仓库 HEAD 推断项目已装版本。官方 `CreatePolyShape` 演示多边形生成，但它定时随机重建，不是关卡内容生成器；旧 `RenameNewObjects` 示例还有关闭的编译开关和旧命名空间，不能不检查就粘进新工程。ProBuilder 是 Unity Companion License，不当作跨引擎通用 MIT 库。

### 2D：语义格子驱动玩法，图块负责外观

**沿现有导入器把地形语义、交互实体和表现分开。** LDtk 的 IntGrid 可表达墙／可走区域，Entities 表达门、按钮、出生和拾取；自动图块负责将规则变成外观。不要从渲染图块的图片编号倒推“这是墙”。

官方 `Typical_TopDown_example.ldtk` 已有 Collisions、Entities、自动墙顶／地板层，先在现项目导入该结构的最小自有版本，再换自己的合法图块。导入时按稳定实体身份匹配既有对象／引用；正确处理网格大小、层偏移和像素到世界单位。换墙皮应不动门的玩法身份；移动墙语义则要重新生成碰撞／导航。外部关卡文件选项与格式升级按锁定版本导入器处理，不从导出的图片丢失玩法数据。

依据与核实（2026-10-26）：[ProBuilder 固定源码与许可](https://github.com/Unity-Technologies/com.unity.probuilder/tree/4d190ef81b8d0b8db9970b2638450362309f3641)、[LDtk 固定样例和源码](https://github.com/deepnight/ldtk/tree/2b7b5512f2f88fa281cb6492debbb26ead7838d4)、[JSON 分层与外部关卡](https://ldtk.io/docs/game-dev/json-overview/)。LDtk 代码 MIT；样例美术不随代码许可自动转成项目素材。离线解析确认样例的语义与自动图块分列，不等于导入器、碰撞或寻路已通过。

<a id="data-driven-encounter-schema-and-headless-validator"></a>

### 数据驱动空间 Schema 与进 3D 前的无头拓扑／交火／掩体校验器

**✅ 让 AI 改 3D 关卡前，先把墙体包围盒、出生点、目标点与装饰物退让禁区写成纯数据文件（如 [`FPS-Like` `content/map.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/content/map.ts) 或 [`MOBA-Like` `layout.json`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/quiet-family.ts#L2)），在进 3D 渲染前用无头脚本抓出死路、出生暴毙与假半身掩体。** AI 纯凭坐标数字摆白盒时，最常见的四类空间硬伤——胶囊体擦不过窄门、单通道缺绕后侧翼、开局 0 秒跨图对狙、以及半身掩体高度低于蹲姿头部——全部可以在零 GPU 环境下毫秒级静态证伪。

用下方 Python 校验器直接扫描 `FPS-Like` 现行 `relay-yard-v1` 真实数据时，立刻抓出两条仅凭俯视图极易漏判的定量事实：① `center-dogleg`（`x ∈ [-1.1, 1.1]`）虽挡住了 $t = 0$ 出生点直视，但双方沿最短路侧移一步绕开折角后，中路在 **`1.33 s`**（按 `4.5 m/s` 计）即打通长视线，若设计预期为“3 秒观察铺垫”则需加宽中路折墙；② `site-cover` 顶高仅 `0.4 + 0.4 = 0.80 m`，低于 [`sim/bot.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/sim/bot.ts#L62) 的蹲姿头部瞄准高度 `1.02 m`，只能挡胸腹而挡不住蹲姿爆头（将掩体顶高抬至 `1.15–1.25 m` 才能形成“蹲下全遮蔽、站起 `1.62 m` 可探头”的真半身掩体）：

```python
#!/usr/bin/env python3
"""Headless 3D level layout validator: capsule reachability, flank redundancy, TTFC & crouch cover."""
from __future__ import annotations
from collections import deque
import json, math, sys
from typing import Any

EYE_STAND_Y, EYE_CROUCH_Y = 1.62, 1.02

def ray_hits_aabb(o: tuple[float, float, float], t: tuple[float, float, float], box: dict[str, Any]) -> bool:
    tmin, tmax = 0.0, 1.0
    c, h = box["center"], box["half"]
    for axis, ov, tv in zip(("x", "y", "z"), o, t):
        d, bmin, bmax = tv - ov, c[axis] - h[axis], c[axis] + h[axis]
        if abs(d) < 1e-9:
            if ov < bmin or ov > bmax:
                return False
        else:
            t1, t2 = (bmin - ov) / d, (bmax - ov) / d
            tmin, tmax = max(tmin, min(t1, t2)), min(tmax, max(t1, t2))
            if tmin > tmax:
                return False
    return True

def has_los(a: tuple[float, float, float], b: tuple[float, float, float], walls: list[dict[str, Any]]) -> bool:
    return not any(ray_hits_aabb(a, b, w) for w in walls)

def build_nav_grid(spec: dict[str, Any], cell: float = 0.5, radius: float = 0.45):
    bx, bz = spec["bounds"]["x"], spec["bounds"]["z"]
    nx, nz = int(round(2 * bx / cell)), int(round(2 * bz / cell))
    grid = [[True] * nz for _ in range(nx)]
    for ix in range(nx):
        wx = -bx + (ix + 0.5) * cell
        for iz in range(nz):
            wz = -bz + (iz + 0.5) * cell
            for w in spec["walls"]:
                if w["center"]["y"] + w["half"]["y"] > 0.35 and (
                    abs(wx - w["center"]["x"]) <= w["half"]["x"] + radius
                    and abs(wz - w["center"]["z"]) <= w["half"]["z"] + radius
                ):
                    grid[ix][iz] = False
                    break
    return grid, nx, nz, -bx, -bz

def bfs_shortest_path(grid: list[list[bool]], nx: int, nz: int, ox: float, oz: float, cell: float,
                      start: dict[str, float], goal: dict[str, float]) -> list[tuple[float, float]] | None:
    s = (max(0, min(nx - 1, int((start["x"] - ox) / cell))), max(0, min(nz - 1, int((start["z"] - oz) / cell))))
    g = (max(0, min(nx - 1, int((goal["x"] - ox) / cell))), max(0, min(nz - 1, int((goal["z"] - oz) / cell))))
    if not grid[s[0]][s[1]] or not grid[g[0]][g[1]]:
        return None
    q, prev = deque([s]), {s: None}
    while q:
        cx, cz = q.popleft()
        if (cx, cz) == g:
            pts, cur = [], g
            while cur is not None:
                pts.append((ox + (cur[0] + 0.5) * cell, oz + (cur[1] + 0.5) * cell))
                cur = prev[cur]
            return list(reversed(pts))
        for dx, dz in ((1,0), (-1,0), (0,1), (0,-1), (1,1), (1,-1), (-1,1), (-1,-1)):
            mx, mz = cx + dx, cz + dz
            if 0 <= mx < nx and 0 <= mz < nz and grid[mx][mz] and (mx, mz) not in prev:
                if dx != 0 and dz != 0 and (not grid[cx + dx][cz] or not grid[cx][cz + dz]):
                    continue
                prev[(mx, mz)] = (cx, cz)
                q.append((mx, mz))
    return None

def validate_level(spec: dict[str, Any], speed_mps: float = 4.5, min_ttfc_s: float = 1.8, min_cover_pct: float = 20.0):
    walls, atk, dfn, site = spec["walls"], spec["spawns"]["attack"], spec["spawns"]["defend"], spec["site"]
    reasons: list[str] = []
    if has_los((atk["x"], EYE_STAND_Y, atk["z"]), (dfn["x"], EYE_STAND_Y, dfn["z"]), walls):
        reasons.append("spawn_to_spawn_exposed_at_t0")

    grid, nx, nz, ox, oz = build_nav_grid(spec)
    atk_path = bfs_shortest_path(grid, nx, nz, ox, oz, 0.5, atk, site)
    dfn_path = bfs_shortest_path(grid, nx, nz, ox, oz, 0.5, dfn, site)
    if not atk_path or not dfn_path:
        return {"verdict": "FAIL", "reasons": ["objective_unreachable_from_spawn"]}

    # 封锁主路中点后重跑 BFS，验证是否存在非重叠侧翼绕行路线
    mid = atk_path[len(atk_path) // 2]
    b_spec = {**spec, "walls": walls + [{"id": "_probe", "center": {"x": mid[0], "y": 1.5, "z": mid[1]}, "half": {"x": 2.0, "y": 1.5, "z": 2.0}}]}
    b_grid, *_ = build_nav_grid(b_spec)
    has_flank = bfs_shortest_path(b_grid, nx, nz, ox, oz, 0.5, atk, site) is not None
    if not has_flank:
        reasons.append("single_corridor_no_flank_route")

    # 出生至首场视线接触耗时（Time-to-First-Contact）
    dt, ttfc_s = 0.5 / max(speed_mps, 0.1), None
    for i in range(max(len(atk_path), len(dfn_path))):
        ax, az = atk_path[min(i, len(atk_path) - 1)]
        dx, dz = dfn_path[min(i, len(dfn_path) - 1)]
        if has_los((ax, EYE_STAND_Y, az), (dx, EYE_STAND_Y, dz), walls):
            ttfc_s = round(i * dt, 2)
            break
    if ttfc_s is not None and ttfc_s < min_ttfc_s:
        reasons.append(f"premature_time_to_contact: {ttfc_s}s < {min_ttfc_s}s")

    # 目标点 6m 交战圈内蹲姿头部（1.02m）对防守架枪位的真实遮蔽率
    anchor = (dfn["x"], EYE_STAND_Y, site["z"] + 3.2)
    total, crouched_safe = 0, 0
    for ix in range(nx):
        for iz in range(nz):
            wx, wz = ox + (ix + 0.5) * 0.5, oz + (iz + 0.5) * 0.5
            if grid[ix][iz] and math.hypot(wx - site["x"], wz - site["z"]) <= 6.0:
                total += 1
                if not has_los((wx, EYE_CROUCH_Y, wz), anchor, walls):
                    crouched_safe += 1
    cover_pct = round(crouched_safe / max(total, 1) * 100.0, 1)
    if cover_pct < min_cover_pct:
        reasons.append(f"insufficient_crouch_head_cover: {cover_pct}% < {min_cover_pct}%")
    return {"verdict": "FAIL" if reasons else "PASS", "ttfc_s": ttfc_s, "has_flank": has_flank, "crouch_cover_pct": cover_pct, "reasons": reasons}

if __name__ == "__main__":
    sample = json.loads(sys.stdin.read()) if not sys.stdin.isatty() else {
        "bounds": {"x": 13, "z": 18}, "site": {"x": 0, "y": 0, "z": 10},
        "spawns": {"attack": {"x": 0, "y": 0, "z": -14}, "defend": {"x": 0, "y": 0, "z": 14}},
        "walls": [
            {"id": "left-div", "center": {"x": -4, "y": 1.7, "z": -1}, "half": {"x": 0.6, "y": 1.7, "z": 8}},
            {"id": "right-div", "center": {"x": 4, "y": 1.7, "z": -1}, "half": {"x": 0.6, "y": 1.7, "z": 8}},
            {"id": "dogleg", "center": {"x": 0, "y": 1.7, "z": -6}, "half": {"x": 2.6, "y": 1.7, "z": 0.6}},
            {"id": "site-half-cover", "center": {"x": 0, "y": 0.6, "z": 11.8}, "half": {"x": 2.4, "y": 0.6, "z": 0.55}},
        ],
    }
    res = validate_level(sample)
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["verdict"] == "PASS" else 1)
```

## 6. 第二次改关：再加一处远程威胁，而不是推倒全部地图

**保留“夺高台”的概念，在侧路增加另一处远程威胁，把原有侧路改成能观察该射手但需要一次暴露穿越的绕行。** 先不加新素材、不重写敌人系统。

1. 复制内容版本，保原关可玩；复用已有远程敌人定义，在新锚点放置，确认从入口能识别它。
2. 改两处遮挡与侧路出口，不把“加难度”简化成缩窄所有通道。记下想改变的选择：玩家应先处理压制、再进入近战，而不是被同时围住。
3. 移动补给到能看见但需要决策的位置；如风险已明显增加，不再同时减资源和加生命值。
4. 用同一角色、镜头和难度重跑旧路线、新路线、抢跑、绕过与死亡重试。看看一条路线是否在所有条件下都更优。
5. 邀请没看过编辑器的试玩者从入口开始；只记录他第一次看向哪里、何时理解目标、为何死亡和何时感到重复，不在旁边指路。

一个关卡作者在 2026 年自己的白盒复盘里明确承认：局部区域与引导有所进步，但宏观节拍、情绪和趣味深度仍不足。它提醒我们，能摆出连通场景与能组织完整体验是两种成果；不要把路线检查通过当关卡质量通过。

依据与核实（2026-10-26）：[《阿勒忒亚山》作者原始复盘](https://voidcake.site/article/Aletheia)。以上二改是建议流程，未称为该作品或本仓案例的实测结果。

<a id="racing-geometry-and-assist"></a>
### 竞速二改：先找失败弯段，再决定改路还是改辅助

**👀 固定车辆、起点、输入与辅助模式，把失败定位到弯段，再改该段的半径、宽度或入弯速度。** 适合已有车辆与赛道系统、准备重做入门路线的项目；自动驾驶能完赛，只能证明这套驾驶策略走得通，不能证明新玩家看得懂刹车点。

Turbo Kartz 作者记录将路宽从 15 m 增至 24 m，Candy Canyon／Snowy Peaks 的最紧弯半径分别从 13.6／11.1 m 改为 24／17 m，并称四条赛道都通过 EASY 模式“按住油门、不输入转向、单圈零撞墙”。这里的 EASY 会沿当前车道自动转向，目标位置离边缘至少 2.3 m；它不是直行测试。作者另有 20 秒的 EASY／MANUAL 对照，也不能替代四条完整单圈数据。原文把两个旧半径都解释为小于半路宽 12 m，其中 13.6 m 不符合，不能照搬这个自交归因。

照此拟定自己的二改检查时，分开三件事：

| 检查层 | 交给 Agent 的具体工作 | 过关后能说明什么 |
|---|---|---|
| 道路几何 | 从实际中心线和路宽生成左右边界，检查边缘挤缩、自交与碰撞面；输出出错弯段的位置 | 路面构造有效，不等于车辆能以任意速度通过 |
| 指定驾驶策略 | 锁定同一车辆、起点、辅助参数和步长，逐圈记完赛时间、护栏接触事件、最小边缘净距及发生位置；从碰撞求解器记接触，不用减速猜撞墙 | 该模式满足预先约定的可达性／容错标准 |
| 玩家教学与节奏 | 关闭自动驾驶，用实际镜头从前一段进入；检查何时看见弯、是否来得及减速，出弯后有没有恢复与下一次选择 | 需由试玩判断观察、操作和喘息是否连贯 |

**参照作品的结算规则也要分开看。** Turbo Kartz 当前源码在所有人类玩家完赛后退出比赛态，再延迟1.8秒显示结果；AI只在比赛态推进。它不能直接充当“首位冲线后，让其他对手继续到既定截止”的实现范本。借的是逐模式、逐弯定位方法，完整比赛仍按自己作品的结束条件逐车验收。

**失败反例：弯道撞墙就把整条路加宽。** 对平面等宽圆弧，内缘半径是中心线半径减半路宽；只加宽会进一步挤压内侧。先核边界，再选择放缓局部曲线、调整宽度或降低入弯速度，每次只改一类并复跑原失败段及前后衔接；局部条件成立后仍要查整条路线的交叉。上述几何关系是推导，不是对 Turbo Kartz 旧版网格的复现。

Star 的现有自动驾驶提供了可用的复跑入口，但标准不同：`roadDriverControls` 读取前方 12–75 m 的曲率并主动刹车，`tests/road-client.mjs` 检查三条路线能完赛、状态数值有限，并另查比赛未 DNF，没有整圈零接触断言。沿真实消费者定位失败根因：轮胎候选的两名 AI 侧顶护栏后长期停滞，而玩家完赛和载荷断言全部通过；应优先修控制／碰撞恢复消费者，而非误判整条道路都需加宽。实测与适用边界见[逐车驾驶与恢复](05-gameplay-architecture.md#换车辆模型后逐车验实际驾驶与恢复)；上述固定版本仍有缺陷，修复接收与待验层见当前 TASKS。[^star-level-assist]

依据与核实（2026-11-11）：[Turbo Kartz 作者复盘](https://www.kartit.net/blog/claude-sonnet-5-5-kart-racer-sony-tv-split-screen)（2026-10-02，10-03 更新）、[当前页面的路宽／路线定义](https://www.kartit.net/games/turbo-kartz/)、[公开打包源码](https://www.kartit.net/games/turbo-kartz/game.js)。本次只读日志与源码；未试玩、未复现四条赛道的单圈结果，旧版几何与逐圈数据未取得，代码／资产复用许可未确认。采用的是检查思路，不复制资源或提高作品评级。

[^star-level-assist]: Star-Rush-Reborn 已发布版本 `ce7b870`：[驾驶策略](https://github.com/dbvv1/Star-Rush-Reborn/blob/ce7b87083f48c8e8b3bf538148bfa1349d7efa29/race-features.js#L16-L22)、[完赛回归断言](https://github.com/dbvv1/Star-Rush-Reborn/blob/ce7b87083f48c8e8b3bf538148bfa1349d7efa29/tests/road-client.mjs#L30-L37)。2026-11-11 已完成真实组装客户端 CPU 复核（见上段）。

<a id="three-genre-second-pass-metrics"></a>

### 三类网页 3D 空间的二次修改定量检验对照

**✅ 布景精装与空间二改必须保持原有的导航净空、威胁边界与攻守胜率区间，禁止用装饰件偷改碰撞规则。** 结合本仓三大案例的真实返工记录，在关卡进入美术替换或加掩体二改时，按品类锁定下表中的不变量：

| 空间品类与案例基线 | 二次修改高频破坏点 | 定量无头校验指标（AI 自动跑） | 必须留给人的视角与体验核查 |
|---|---|---|---|
| **战术射击庭院**（`FPS-Like` [`relay-yard-v1`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/content/map.ts)） | 加庭院立柱／扫描巨石切入门洞堵死侧路；半身掩体高矮错配导致蹲下仍露头或站起打不出子弹 | ① `validate_level` $t=0$ 零直视、封单路仍有侧翼、`TTFC >= 1.8 s`；② `npm run sim` 500 局同难度攻方胜率落在 `40%–60%`，0 单位卡死 | 第一人称持枪贴掩体探头／下蹲切换：准星看得见的目标枪口不被掩体边缘暗吃 |
| **单线 MOBA 森林走道**（`MOBA-Like` [`forest-lane-v1`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/render/quiet-family.ts#L69-L90)） | 路肩草坡与废墟塔基挤进可行走带导致英雄脚踝陷地；兵群软分离跨过凹角折线把小兵推入树林 | ① `\|z\| <= 9 m`（`WALKABLE_HALF_DEPTH`）内地形高度恒为 `ROAD_SURFACE_Y = 0`；② 塔圈半径严格对齐 `attackRange + playerRadius`，200 局镜像胜率 95% 区间覆盖 `50%` | 俯视团战机位下，森林阴影与塔基碎石不吞掉敌塔普攻警戒闪边与地面技能预警圈 |
| **闭环海岸公路**（`Star-Rush-Reborn` [`coast-reborn`](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/race.js#L60-L85)） | 盲目加宽路面导致急弯内缘自交；街屋／路障碰撞盒侵入车道，或弯道路牌在擦墙后遮挡出弯视线 | ① 任意里程站 $R_{\text{center}}(s) > W_{\text{half}}$，装饰锥桶外推至 `roadsideL = ±12 m` 非碰撞区；② 玩家＋3 名 AI 逐车完赛 `0 DNF` | 非作者无 HUD 连续帧盲认弯道箭头首次可辨秒数（[`B-STAR-COAST-READ-TURN-20261117`](../../docs/collaboration/local-jobs/B-STAR-COAST-READ-TURN-20261117.md)）及擦墙回看遮挡 |

<a id="encounter-sightline-and-braking-gate"></a>

### 遭遇刷怪视线遮挡与竞速入弯制动视距离线门禁

**✅ 在把关卡 JSON 导入 3D 场景前，先离线拦截「触发区九宫采样点无遮挡近距刷怪骑脸」与「急弯提示牌前置弧长不足入弯反应与减速视距」两类高频空间硬伤。** AI 生成或二改关卡布局时最常见的两类体验崩塌，一是玩家踏入触发区 $Z = [x_{\min}, x_{\max}] \times [y_{\min}, y_{\max}]$ 瞬间，敌人在无任何不透明掩体阻挡的近距离视线内凭空刷出（Pop-in Ambush）；二是竞速赛道缩窄弯道半径 $R$ 或提高进弯车速 $v_0$ 后，弯前导向牌（Chevron／制动参照物）距入弯点弧长 $\Delta s = s_{\text{entry}} - s_{\text{cue}}$ 小于反应加减速所需制动距离：

$$d_{\text{brake}} = v_0 \cdot t_{\text{react}} + \frac{\max\!\left(0,\, v_0^2 - \mu g R\right)}{2 a_{\text{brake}}}$$

下方 `audit_encounter_and_sightline.py` 采用 `fractions.Fraction` 精确有理数 Liang-Barsky 线段裁剪判定触发区 9 个标准采样点（四角、四边中点与中心 $\{x_{\min}, x_{\text{mid}}, x_{\max}\} \times \{y_{\min}, y_{\text{mid}}, y_{\max}\}$）到刷怪点连线是否穿过单个不透明 AABB 掩体的**开区间内部正长度线段**（即开线段 $\{P + t(S-P) : t \in (0,1)\}$ 与开矩形 $(x_{\min}, x_{\max}) \times (y_{\min}, y_{\max})$ 交集非空，仅擦过角点或沿掩体外边界滑行均不算有效遮挡；相邻拼接墙体须在导出前合并为完整凸块），并通过 `Decimal -> Fraction` 精确保留 JSON 十进制字面量校验每处弯道反应加减速视距：

**适用边界与「未验证」声明**：本脚本仅对 2D 平面俯视 AABB 触发区 9 个标准采样点与一维弧长运动学制动模型做离线几何校验（内置 `--selftest` 回归）；不含高低差地形跨越视线、复杂非凸网格缝隙透视与轮胎载荷转移非线性物理，进引擎后的三维相机实机遮挡与真人入弯手感仍属「未验证」项，须结合实机走图与试驾验收。

```python
#!/usr/bin/env python3
"""audit_encounter_and_sightline.py —— 精确有理数刷怪视线遮挡与竞速弯前制动视距离线几何门禁。"""
from decimal import Decimal
from fractions import Fraction
import json
import math
import sys
from pathlib import Path


def _load_strict_decimal_json(raw_text: str):
    def _no_dup(pairs: list[tuple[str, object]]) -> dict:
        out: dict[str, object] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"JSON 对象存在重复键: {k!r}")
            out[k] = v
        return out
    return json.loads(
        raw_text,
        parse_float=Decimal,
        object_pairs_hook=_no_dup,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"非法 JSON 常量: {c}")),
    )


def _is_num(v: object) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, Decimal):
        return v.is_finite()
    if isinstance(v, float):
        return math.isfinite(v)
    return False


def _to_q(v: object, label: str) -> Fraction:
    if not _is_num(v):
        raise ValueError(f"{label} 必须为有限数值")
    return Fraction(v)


def _parse_aabb(box: object, label: str) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    if not (isinstance(box, list) and len(box) == 4):
        raise ValueError(f"{label} 必须为 [xmin, ymin, xmax, ymax] 四元数组")
    x0, y0, x1, y1 = (_to_q(box[i], f"{label}[{i}]") for i in range(4))
    if not (x0 < x1 and y0 < y1):
        raise ValueError(f"{label} 退化或反转 (须满足 xmin < xmax 且 ymin < ymax)")
    return x0, y0, x1, y1


def _strictly_inside_aabb(px: Fraction, py: Fraction, box: tuple[Fraction, Fraction, Fraction, Fraction]) -> bool:
    x0, y0, x1, y1 = box
    return x0 < px < x1 and y0 < py < y1


def _segment_occluded_by_aabb(
    ax: Fraction, ay: Fraction, bx: Fraction, by: Fraction, box: tuple[Fraction, Fraction, Fraction, Fraction]
) -> bool:
    """Exact rational Liang-Barsky; requires positive clipped parameter chord (t1 > t0) so single-vertex grazing is not counted."""
    x0, y0, x1, y1 = box
    dx = bx - ax
    dy = by - ay
    t0 = Fraction(0)
    t1 = Fraction(1)
    if dx == 0 and dy == 0:
        return False
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q <= 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t1 > t0


def audit_level_sightlines(spec: dict) -> list[str]:
    if not isinstance(spec, dict):
        return ["顶层关卡配置必须为 JSON 对象"]
    errors: list[str] = []
    try:
        blockers = [_parse_aabb(b, f"opaque_blockers[{i}]") for i, b in enumerate(spec.get("opaque_blockers", []))]
    except ValueError as exc:
        return [str(exc)]

    encounters = spec.get("encounters", [])
    if not isinstance(encounters, list):
        return ["encounters 必须为数组"]
    for idx, enc in enumerate(encounters):
        if not isinstance(enc, dict):
            errors.append(f"encounters[{idx}]: 必须为对象")
            continue
        ename = str(enc.get("id", f"enc_{idx}"))
        try:
            zx0, zy0, zx1, zy1 = _parse_aabb(enc.get("trigger_aabb"), f"{ename}.trigger_aabb")
            min_unocc_q = _to_q(enc.get("min_unoccluded_dist_m", 18.0), f"{ename}.min_unoccluded_dist_m")
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if min_unocc_q <= 0:
            errors.append(f"{ename}: min_unoccluded_dist_m 必须为正数")
            continue
        min_sq_q = min_unocc_q * min_unocc_q
        xs = (zx0, (zx0 + zx1) / 2, zx1)
        ys = (zy0, (zy0 + zy1) / 2, zy1)
        samples = [(px, py) for px in xs for py in ys]
        if any(_strictly_inside_aabb(px, py, blk) for px, py in samples for blk in blockers):
            errors.append(f"{ename}: trigger_aabb 采样点嵌入不透明阻挡体内部")
            continue

        spawns = enc.get("spawns", [])
        if not isinstance(spawns, list) or not spawns:
            errors.append(f"{ename}: spawns 必须为非空数组")
            continue
        for s_idx, sp in enumerate(spawns):
            if not (isinstance(sp, list) and len(sp) == 2):
                errors.append(f"{ename}.spawns[{s_idx}]: 必须为 [x, y] 坐标")
                continue
            try:
                sx, sy = _to_q(sp[0], "spawn.x"), _to_q(sp[1], "spawn.y")
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if any(_strictly_inside_aabb(sx, sy, blk) for blk in blockers):
                errors.append(f"{ename}.spawns[{s_idx}]: 刷怪点嵌入不透明阻挡体内部")
                continue
            for px, py in samples:
                dist_sq = (sx - px) * (sx - px) + (sy - py) * (sy - py)
                if dist_sq < min_sq_q and not any(_segment_occluded_by_aabb(px, py, sx, sy, blk) for blk in blockers):
                    dist_m = math.sqrt(float(dist_sq))
                    errors.append(
                        f"{ename}.spawns[{s_idx}]: 距触发区采样点无遮挡直视距离 {dist_m:.2f}m < 安全下限 {float(min_unocc_q):.2f}m"
                    )
                    break

    corners = spec.get("braking_zones", [])
    if not isinstance(corners, list):
        return [*errors, "braking_zones 必须为数组"]
    for idx, cz in enumerate(corners):
        if not isinstance(cz, dict):
            errors.append(f"braking_zones[{idx}]: 必须为对象")
            continue
        cid = str(cz.get("id", f"corner_{idx}"))
        fields = ("approach_speed_mps", "radius_m", "grip_mu", "gravity_mps2", "reaction_sec", "brake_decel_mps2", "cue_arc_m", "entry_arc_m")
        raw_vals = {
            "gravity_mps2": cz.get("gravity_mps2", Decimal("9.81")),
            "reaction_sec": cz.get("reaction_sec", Decimal("0.35")),
            **{k: cz.get(k) for k in ("approach_speed_mps", "radius_m", "grip_mu", "brake_decel_mps2", "cue_arc_m", "entry_arc_m")},
        }
        if not all(_is_num(raw_vals[k]) for k in fields):
            errors.append(f"{cid}: 制动参数必须全部为有限数值")
            continue
        v0_q = _to_q(raw_vals["approach_speed_mps"], f"{cid}.approach_speed_mps")
        rad_q = _to_q(raw_vals["radius_m"], f"{cid}.radius_m")
        mu_q = _to_q(raw_vals["grip_mu"], f"{cid}.grip_mu")
        grav_q = _to_q(raw_vals["gravity_mps2"], f"{cid}.gravity_mps2")
        t_react_q = _to_q(raw_vals["reaction_sec"], f"{cid}.reaction_sec")
        a_brake_q = _to_q(raw_vals["brake_decel_mps2"], f"{cid}.brake_decel_mps2")
        cue_s_q = _to_q(raw_vals["cue_arc_m"], f"{cid}.cue_arc_m")
        ent_s_q = _to_q(raw_vals["entry_arc_m"], f"{cid}.entry_arc_m")
        if not (v0_q > 0 and rad_q > 0 and mu_q > 0 and grav_q > 0 and t_react_q >= 0 and a_brake_q > 0 and ent_s_q >= cue_s_q):
            errors.append(f"{cid}: 速度/半径/摩擦/减速度必须为正且 entry_arc_m >= cue_arc_m")
            continue
        v_corner_sq_q = mu_q * grav_q * rad_q
        decel_term_q = max(Fraction(0), v0_q * v0_q - v_corner_sq_q) / (2 * a_brake_q)
        req_dist_q = v0_q * t_react_q + decel_term_q
        avail_dist_q = ent_s_q - cue_s_q
        if avail_dist_q < req_dist_q:
            errors.append(f"{cid}: 弯前提示前置弧长 {float(avail_dist_q):.2f}m < 所需反应与制动视距 {float(req_dist_q):.2f}m")
    return errors


def _selftest() -> None:
    # 1. Valid wall-occluded close spawn + sufficient hairpin braking cue
    good = {
        "opaque_blockers": [[4.0, -4.0, 6.0, 4.0]],
        "encounters": [{"id": "arena_1", "trigger_aabb": [0.0, -1.0, 2.0, 1.0], "min_unoccluded_dist_m": 18.0, "spawns": [[10.0, 0.0]]}],
        "braking_zones": [{"id": "turn_3", "approach_speed_mps": 45.0, "radius_m": 35.0, "grip_mu": 1.15, "brake_decel_mps2": 14.0, "cue_arc_m": 310.0, "entry_arc_m": 385.0}],
    }
    assert audit_level_sightlines(good) == [], f"Valid level rejected: {audit_level_sightlines(good)}"

    # 2. Corner-grazing trap (segment (0,0)->(10,10) only touches blocker [5,0,10,5] at single vertex (5,5), t0==t1==0.5 -> NOT occluded!) + short braking cue
    bad = {
        "opaque_blockers": [[5.0, 0.0, 10.0, 5.0]],
        "encounters": [{"id": "ambush_grazing", "trigger_aabb": [-1.0, -1.0, 0.0, 0.0], "min_unoccluded_dist_m": 20.0, "spawns": [[10.0, 10.0]]}],
        "braking_zones": [{"id": "blind_hairpin", "approach_speed_mps": 50.0, "radius_m": 25.0, "grip_mu": 1.0, "brake_decel_mps2": 12.0, "cue_arc_m": 400.0, "entry_arc_m": 440.0}],
    }
    errs = audit_level_sightlines(bad)
    assert any("ambush_grazing" in e for e in errs) and any("blind_hairpin" in e for e in errs), f"Expected failures missing: {errs}"
    edge_cases = _load_strict_decimal_json('{"opaque_blockers":[[-1,-1,0,0],[0.5,0,1,0.50000000000000001]],'
        '"encounters":[{"id":"zero_len","trigger_aabb":[0,0,1,1],"min_unoccluded_dist_m":5,"spawns":[[0,0]]},'
        '{"id":"dec_occ","trigger_aabb":[0,-0.1,0.1,0],"min_unoccluded_dist_m":5,"spawns":[[1,1]]}],'
        '"braking_zones":[{"id":"react_only","approach_speed_mps":10,"radius_m":20,"grip_mu":1,"gravity_mps2":10,"reaction_sec":0.35,"brake_decel_mps2":10,"cue_arc_m":100,"entry_arc_m":101}]}')
    ec_errs = audit_level_sightlines(edge_cases)
    assert any("zero_len" in e for e in ec_errs) and any("react_only" in e for e in ec_errs) and not any("dec_occ" in e for e in ec_errs), f"Edge cases failed: {ec_errs}"


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
        print("ENCOUNTER_SIGHTLINE_SELFTEST_OK")
        sys.exit(0)
    cfg = _load_strict_decimal_json(Path(sys.argv[1]).read_text("utf-8"))
    found = audit_level_sightlines(cfg)
    print(json.dumps({"passed": not found, "errors": found}, ensure_ascii=False, indent=2))
    sys.exit(1 if found else 0)
```

## 7. AI 做什么，以及怎样判定可交付

**让 AI 实现清楚的空间意图并找反例，人决定节奏是否成立。** 可以直接给 Agent 这一项：

> 沿现项目可启动场景和已有角色／敌人系统做“观察高台→直路或侧路→夺点→开捷径”的一关。先报告现有接入点与移动／相机尺度，不换控制器、不新建战斗框架。用可编辑原语或现成模块保留本关点位身份；输出可玩入口、两条路线的预期代价和二改入口。验证视觉可达与实际碰撞／导航一致，列自动检查结果以及仍需真人判断的体验。

| 验证层 | 实际要证明什么 | AI 常见误判 |
|---|---|---|
| 数据／静态检查 | 内容引用、点位、门条件、生成预算，必经目标未被可选路线绕坏 | 把 JSON 合法或图连通当成关卡可玩 |
| 原生实际运行 | 当前角色能走、镜头能看、敌人能到位，出生／胜负／重试正常 | 用俯视截图／浏览器示意替代角色视角和引擎导航 |
| 完整试玩 | 玩家理解目标，两路线有真实取舍，遭遇后有节奏变化 | 自动通关率高就宣布有趣，或者把迷路全归玩家 |
| 第二次需求修改 | 改空间、敌人组合和补给仍可继续制作，旧关没被连带破坏 | 每次重建所有对象导致引用和手工调整丢失 |
| 目标设备剖析 | 最重遭遇的帧时间、同时活动 AI、可见物与内存符合项目预算 | 用编辑器空场景帧率推断完整关卡性能 |

达到以上相关门槛再做材质／光照和装饰；换美术后重看轮廓、通路和读招。作品需要叙事气氛或光影才成立时，可以提前用一小段真实表现验证，不强迫全关始终灰色。暂不需要开放世界、全程序化生成或复杂导演系统来证明这一关有趣。

来源比较、源码阅读与离线验证范围见[研究记录](../../docs/research/2026-10-26-level-design-and-encounters.md)。
