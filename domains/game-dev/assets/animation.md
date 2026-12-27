# 动画与绑定：先固定动作契约，再补生成

> 核实更新：2026-10-26；适用：单人程序员、不做人工美术修补。角色／武器模块已核公开文档与固定源码，MOBA 已采用可编辑角色源、五动作合同与实际事件消费者；生成服务及原生 Unity／Unreal 未运行；各来源原核实日期与许可见 [WP4](../../../docs/research/2026-10-14-game-wp4-animation.md)。

## 没有美术时：先交一名能完整行动的角色

**目标：** 交付一名角色的一组完整动作，而不是“模型能打开”。第一批至少覆盖 idle、移动、攻击／开火、受击、死亡；枪械另含瞄准、换弹及配套枪／弹匣。动作与玩法事件一致，源文件、许可和适配配方可回改。

**做法：**
1. 先找同作者、同骨架的成套许可资源，列出缺失动作；缺枪械接触动作就换完整供给或收窄玩法，不用 IK 掩盖不存在的动作。生成工具只补明确缺口，先验证导出骨架与使用权。
2. 固定原件，核单位、rest pose、父节点／root、骨层级与轨道目标。用一对角色／动作小样验证，再扩批；不要先导入几百条动作。
3. 每个实例独立拥有骨架、mixer 与状态；共享几何／纹理只读。玩法事件决定动作和时刻，动作结束、取消、死亡和销毁都要有明确归属。
4. 接收时先核真实网格采样与实例隔离，再在游戏固定机位检查移动→攻击→受击→死亡及枪／手／弹匣接触。CPU 坐标通过不等于观感通过；画面未看就保持候选，不换默认。

**批量生成镜像步态时，把动作标签和支撑脚一起变换。** [100STYLE](https://www.ianxmason.com/100style/) 的原始 BVH 是一人演出的不同风格，`Frame_Cuts.csv` 用于剔除准备和收尾，`Dataset_List.csv` 则标注对称性。实际读后者：`BouncyLeft` 与 `BouncyRight` 是两行，均非对称；`DragRightLeg` 注明侧步先出左脚。镜像可以用于二改，但不能把原片和镜像都标作同一侧拖腿；交换左右标签和接触事件，在目标骨架上核先迈哪只脚，再决定能否替代对侧原片。当前 FPS 的[角色适配样例](https://github.com/dbvv1/FPS-Like/blob/233acd885d4fa16f9de7c4f1ae6734c871755ab7/asset-pipeline/training-character-adapter/adapter.ts#L177-L213)只选通用 `walk`，不按伤侧选步态，无须为这条方法加新动作。

真实制作参照：[MORBO 发布版的署名清单](https://html-classic.itch.zone/html/21866105/licenses.txt)记载从 100STYLE 选取步行、重定向、裁成循环再混合编辑；[原始数据](https://zenodo.org/records/8127870)为 CC BY 4.0，复用从原件取材、署名并注明改动，不据此复用成品角色。2026-12-26 实际从[游戏入口](https://hotrocket93.itch.io/morbo)打开该构建，云浏览器停在显卡检测，未验证游戏内所用具体片段、接触或观感。

**一个失败反例：** KayKit 小样的核心骨同名，但动作还驱动 `Rig_Medium` 父节点，Knight 父节点叫 `Rig`。直接复用漏掉三条父轨道，两类换弹中点的头部世界 Y 从约 1.236 落到 0.037／-0.079。后续窄适配保留曲线并验证完整世界矩阵与 CPU 蒙皮，只修复这组输入的坐标合同，不证明完整动作、武器接触或 GPU 画面合格。[^animation-practical-case]

**可直接用的工具／命令：** 在本仓库根目录，准备固定小样及 Three 0.186.1；下列环境变量填实际目录。前一条保留未适配反例，后一条核窄适配，不会修改原 GLB。

```sh
node experiments/kaykit-rig-intake/probe.mjs "$KAYKIT_SAMPLE" "$THREE_NODE_MODULES"
node experiments/kaykit-rig-intake/verify-remap.mjs "$KAYKIT_SAMPLE" "$THREE_NODE_MODULES"
```

输入取得方式、校验及负例见[可复跑说明](../../../experiments/kaykit-rig-intake/README.md)。交给 AI 的最小任务是“固定这名角色与动作包，交完整动作清单、适配代码、同机位过渡视频和未验项”，不是“自动做一套高品质动画”。本节复用已有实测，不计新增品质或内容覆盖。

[^animation-practical-case]: 案例源：FPS-Like `78a892c6cf057ddb63b4fc21daafdd7e4313453a`，[原件、许可与小样](https://github.com/dbvv1/FPS-Like/tree/78a892c6cf057ddb63b4fc21daafdd7e4313453a/asset-pipeline/character-action-sources)。本仓探针 2026-11-09 的 CPU 实测与边界见[接收说明](../../../experiments/kaykit-rig-intake/README.md)；不是本轮重新运行或最终角色采用。

<a id="assembly-clip-single-clock"></a>
## 刚性装配动作：先做分件＋一条总时间，再考虑骨架

**✅ 原创升降箱盖、滑轨、转盘等少量刚性分件，直接给有稳定局部枢轴的节点做 TRS 动作即可；无需自动人体绑定。** 不把多个部件压成一张带动画的网格，也不先为这类装配做皮肤权重。保原 `.blend`、局部枢轴／层级、各阶段的接触约束和许可独立于运行 GLB；回改时优先调同一动作的阶段，不重新生成整个模型。变形软管等确有柔性需求时另选骨架或形变路线。

- Blender 4.5 LTS 制作端：若是一个跨对象带槽 Action，把各部件分到有效 slot；若用独立 Action 的 NLA 组合，选 `export_animation_mode="NLA_TRACKS"`，为同一完整动作的各对象使用独一的公共轨名（不要沿用默认 NlaTrack），显式核时间范围与动作槽。4.4 起，默认 **Actions** 路径以共用 Action/slot 为合并依据，不能照搬旧版只改 NLA 名的脚本。固定版本里 `Scene` 可按场景可见的求值结果对指定单个动作整体烘焙；存在跨对象约束时先用整体烘焙作诊断，不能只看同名轨或假定所有约束都已正确采样。现有[带槽 NLA 动捕经验](#rocketbox-slotted-nla-ik)解决的是角色导出，不能替代多部件相位检查。[Blender 4.5 release 固定源码文档](https://github.com/KhronosGroup/glTF-Blender-IO/blob/19602b6a033bccd99763327c1e47a22d93db1d3b/docs/blender_docs/scene_gltf2.rst#L713-L779)
- 运行端：一个有意义的装配动作交一个 clip，内含不同节点／分量的多个 channel；事件相对整个 clip 的时刻，而不是每条轨的局部循环。glTF 允许各 sampler 关键帧时间范围不同，超出范围取相邻端点；只有玩家明确要求循环才对**总时长**取模，不能各轨按自身结束时刻取模。Three r186 的 [AnimationClip.resetDuration](https://github.com/mrdoob/three.js/blob/r186/src/animation/AnimationClip.js#L300-L316) 取最后键最大值、[AnimationAction](https://github.com/mrdoob/three.js/blob/r186/src/animation/AnimationAction.js#L597-L630) 将同一个 clipTime 送给全部插值器。运行由既有状态决定开始／取消／重开；有碰撞或交互的部件另核既有状态机，不让表现 clip 自己决定游戏结果。

**CPU 实证与反例（2026-12-25）：** 读 Cesium 的 Khronos 官方 [BoxAnimated 固定样例](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BoxAnimated/README.md)（CC BY 4.0，未入库），实际解码其 [embedded glTF](https://github.com/KhronosGroup/glTF-Sample-Assets/blob/6927e3f720516e33929f0361d564a2c075f4b3d2/Models/BoxAnimated/glTF-Embedded/BoxAnimated.gltf) 的 buffer/accessor。旋转采样区间 1.25–2.5 s、平移区间 0–3.708329916 s，完整动作是抬升→翻转→降回。第二次循环 0.25 s（绝对时间 3.958329916 s）统一时钟得到升高约 0.504 m、旋转 0°；错误地独立按旋转末键 2.5 s 取模，得到约 30°，此时不应翻转；第二圈 0.50 s 则 (0° vs 66°)。这个反例来自真实输入和 CPU 插值，并非 Three 浏览器渲染或碰撞实测。

复算此单轴固定小样：读取 accessor 6／7（旋转时间／四元数）和 8／9（平移时间／向量）；先按完整时长取余，再把各轨采样时间限制在其自己的键区间，用平移 lerp／旋转最短路径 slerp。负例只把旋转时钟换成 `absoluteTime % 2.5`。不能将这个固定样例的数字当通用装配阈值。自己的 GLB 在任何重烘焙、时段拉长或压缩裁键后二改时，对全部部件检查实际轨道目标及完整阶段、第二圈／中断后返回到一致状态，按实际世界接触点净空和连续画面验收；无可见动作需求的静态场景不增加装配系统。

依据：[glTF 2.0 动画规范](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations) 与上述固定官方导出／消费源码；本次没有运行 Blender、Three 或 GPU，也未验证当前 FPS 已有交互以外的动作。当前露天检修站不为本节新增装配玩法。

## 30 秒结论

**先拿完整合法动作组，把一名角色和一把武器的移动／瞄准／换弹接通，再补缺口。** 新项目直接从下方[角色武器模块](#weapon-animation-module)开始；已有角色按断点查后半页，2D／非人形／对白另走各自路线。

```mermaid
flowchart TD
  A{缺内容还是接入不合}
  A -->|缺内容| B[先复用完整合格供给<br/>缺口才比较离线生成]
  A -->|接入不合| C[按断点修接入<br/>混合、映射、IK、输入或剔除]
  B --> D[复核资产、工具、权重<br/>与服务的适用权限]
  C --> D
  D --> E[真实相机验接触与响应<br/>再改一次，计全部成本]
  E --> F{有限程序处理后合格}
  F -->|是| G[保留方案<br/>与可编辑源]
  F -->|否| H[换供给或收窄<br/>动作与玩法]
```

生成负责补动作内容，Agent负责配置／适配和回归，人验目标相机下的接触与响应。二改仍须手摆姿／补画时，换来源或收窄动作；不把控制器变复杂当作素材问题已解决。

## 先采用什么

<a id="weapon-animation-module"></a>
### 从一把长枪做出完整角色，再扩动作和武器

**✅ 无动画师的第三人称项目，先选“角色＋同风格完整动作组”，再让 AI 补明确缺口；Unity 用同一 Animator 组合移动、武器动作与局部约束。** 目标不是能播放走路和开枪，而是玩家移动、瞄准、射击、换弹后都能继续操作，手握得住、脚站得稳、姿态能说明当前动作。近景双手换弹是内容门槛：只有普通走跑和一个 rifle idle 时，先换有对应动作的枪／资产组，或明确采用更简单的换弹表现，不把缺口交给 IK 掩盖。

先在目标相机确定一名角色、一把长枪和支持的活动：自由移动、面向瞄准方向横移、启停／转向、开火后坐、站立与移动换弹、受击／死亡。第一版不需要每种动作十个变体，但“允许移动换弹”就必须有可组合的上身动作；若现成 reload 依赖全身重心，则先采用站定换弹，把移动限制写成玩法，而不是粗暴切掉下半身。

| 先取得的内容 | 可以借什么；AI 做什么 | 留下什么才能二改 |
|---|---|---|
| 角色、骨架与武器 | 优先现有合格角色／骨架；AI 核命名、比例、蒙皮和握持覆盖，已有骨架不因换外观重生 | 原模型／骨架、rest pose、武器源、单位与朝向、具体许可 |
| 自由移动与持枪移动组 | 现成同风格动作先用；[Mixamo](https://www.mixamo.com/) 可作地区可用时的基础来源，但逐项核横移、启停、转身和持物姿态 | 未处理 clip、来源版本、动作角色／武器条件、接触相位 |
| 同风格集合确实缺失 | 👀比较 Motorica 的集合／站姿与轨迹回灌；短受控走路缺口再比 [Uthana Locomotion](https://uthana.com/docs/api/capabilities/locomotion)，不让自由文本反复猜方向／速度 | 输入条件、实际模型／输出身份、原始结果和淘汰原因；生成集合不自动包含 reload |
| 换弹、抬枪与特殊动作 | 先找匹配枪型的现成动作；能演出来且许可允许再比较视频动捕，文本适合容忍接触误差的短表演 | 原录制／生成结果、可编辑作者工程、武器／弹匣参照；缺手指与交接姿态就换源 |

**生成后的编辑也要选路线。** 只改速度、事件或有限对位，保原片段并派生处理版；要改手取弹匣的路径，就需要对应作者源／新动作，而不是对压缩后 FBX 许诺任意局部编辑。已有 Cascadeur 工程保 `.casc` 中的 rig、层与约束，再导运行 clip；只有烘焙曲线时，Unbaking 是重建近似可编辑表示，不是找回原作者层。按本页零人工美术修补基准，仍需手摆姿／刷权重才合格的方案应换供给或缩动作，不能把劳动藏到“AI 后处理”。

成套生成的正向价值是补**一致的动作覆盖**：Motorica 的 Key Idle Pose 面向 idle／start／stop／loop 的共同站姿，轨迹回灌面向已有玩法的启停／转向缺口；持枪还要手部姿态与 IK。厂商采访中的作者仍曾 Control Rig 手改特定姿态，因此只把它列为有明确缺口时的候选，不承诺单人零手修。价格／地区／商业与训练权利先过[许可入口](#授权与成本会改变自动化路线)。

**依据**：[一手] [Motorica 回灌与双手道具](https://motorica.com/blog/motion-matching-made-simple-episode-4-retargeting-props-and-the-reverse-workflow)、[站姿与作者二改](https://motorica.com/blog/masters-2026-michal-navratil-interview)、[Cascadeur 层限制](https://cascadeur.com/help/category/318)；[研究] 资源组合与零手修取舍沿 [WP4](../../../docs/research/2026-10-14-game-wp4-animation.md#角色武器模块来源层求解和二改)；核实 2026-10-25，未试用生成服务／引擎。

### 第一步接入：先保同一个人和一条位移链

**✅ 先导一个 idle、一个移动循环和一个完整 reload，确认比例／骨轴／root，再批量导入。** 同骨架且不用 Humanoid 专属能力可保 Generic；跨人形复用或需要 Mecanim 内建 IK 时先配置 Humanoid Avatar，动画文件复用正确的 Avatar。Animation Rigging 的 Two Bone IK 与 `OnAnimatorIK` 不是同一条能力链，不能因教程装了 Rigging 包就把手 IK 当包内约束。

本例普通移动采用 motor 驱动、in-place 视觉：输入进既有角色控制器，动画读实际局部速度与转向，不另写角色平移。跳跃、攀爬等若采用 root motion，另按动作声明 XZ／Y／yaw 谁消费；细则沿[位移与接触](#root-motion循环接触是三份承诺)。接着保存 clip 范围、loop、root 配置、压缩设置与事件；比较同一源的低压缩诊断版，不把导入抖动先算给生成器。

角色尺寸不因替换 clip 改动；速度提高时先看实际步幅和接触相位，再做有限变速。站姿没有正确肩托、手指包握或负重重心，先补适配动作，不能只把支撑手拖到枪管上就宣称动作完成。

**同名骨动作复用还要核骨架父节点与 root 的坐标合同。** FPS 的 [KayKit 固定小样实测](../../../experiments/kaykit-rig-intake/README.md)中，Three 能加载原文件，但重导出动作指向 `Rig_Medium`，角色只有 `Rig`；两类 reload 各漏三条父节点轨道，片段中点的头部世界高度由约 1.236 降到 0.037／-0.079。先检查所有轨道绑定及父节点旋转、采样源与目标的世界坐标，再核实际网格和手枪接触；不能用同名骨清单或加载成功直接批准采用。固定小样的父轨道克隆改名已通过两类 reload 全关键帧／中点／60Hz 网格的24节点世界矩阵与六片网格 CPU 蒙皮对照，原曲线不变；真实 FPS 刚性消费者仍拒绝它并回退。先做明确的蒙皮消费者适配，再验完整动作与枪械接触，不能把坐标修正当游戏采用。贴图和画面仍待验。**[经验，2026-11-09]**

**依据**：[一手] [Unity 6.3 动画导入](https://docs.unity3d.com/6000.3/Documentation/Manual/class-AnimationClip.html)、[内建 IK 回调](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/MonoBehaviour.OnAnimatorIK.html)；[研究] [WP4 同骨架取舍](../../../docs/research/2026-10-14-game-wp4-animation.md#同骨架复用补研先保原动作再决定转换)；核实 2026-10-25，未运行引擎。

### 第二步组合：武器配置换内容，层决定谁覆盖谁

**✅ 保共享控制骨架，按武器配置动作／握点／阶段，不为第二把同类枪复制整个控制器。** 以下 `WeaponPoseProfile` 是项目自定义数据设计，不是 Unity 内建类型或本仓已实现组件；与运行中剩余时间、当前弹药等可变状态分开。

| 拟议配置／运行消费者 | 起步内容 |
|---|---|
| `clipSet` → 动画状态 | 自由／持枪移动、启停、转向、抬枪、reload 与必要全身动作；缺项明确禁用对应玩法 |
| `layerPolicy` → Animator | 上身 mask、override 权重、additive 参考姿态、哪些全身动作优先；不假设所有 clip 可拆上下身 |
| `weaponMount / supportGrip / elbowHint` → 姿态适配器 | 主手到武器的局部变换、相对武器的支撑手骨目标姿态、肘提示及坐标空间；保持目标节点身份稳定 |
| `reloadPhases` → 动画表现 | 分阶段的支撑手、瞄准、后坐权重，弹匣显示／交接时点；游戏是否完成装填由技能／武器规则决定 |
| `importAndSource` → 导入／二改工具 | 来源、作者工程、骨架／Avatar、root、压缩与事件配置；用它重建运行 clip，不手工覆盖唯一源 |

**三类层分别服务不同修改。** 全身基底提供重心、步态和转向；upper override 只覆盖选定上身骨骼，使腿继续移动；additive 叠加相对参考姿态的后坐／小幅修饰，不把完整绝对持枪姿态直接当偏移。先看上身替换是否误带 root／骨盆，再调权重；全身 reload／受击接管时按政策退掉相冲突的上身和瞄准约束，避免两个系统同时拉同一只手。Avatar Mask 的 IK 曲线选项也不等于关闭任意 Rigging 约束。

结构相同、只换动作时可用 [Animator Override Controller](https://docs.unity3d.com/6000.3/Documentation/Manual/AnimatorOverrideController.html) 复用状态与转场；它不新增分层逻辑，也不能替缺失动作。若长枪 B 需要“逐发装填”，而 A 是“换弹匣”，先增加明确的动作阶段和内容，不把两者硬塞进同一换 clip 接口。换成更短 clip 时一并核转场、混合和阶段时点。

**依据**：[一手] [Unity Layers](https://docs.unity3d.com/6000.3/Documentation/Manual/AnimationLayers.html)、[Avatar Mask](https://docs.unity3d.com/6000.3/Documentation/Manual/class-AvatarMask.html)、上述 Override Controller；[研究] 配置与分工为本模块实现建议，核实 2026-10-25。

### 第三步接触：同帧只保一条主手—武器—支撑手依赖

**✅ 本例让主手带武器、支撑手追武器，不让两只手反过来同时决定枪的位置。** 输入／相机给独立 `AimTarget`，主手姿态来自动作与瞄准修正；武器沿主手挂点运动，支撑手最后求解。只有换成“独立武器目标驱动双手”的架构时才反转这一关系，不能混用两种权威。

```mermaid
flowchart LR
  M[运动状态与全身动作] --> B[骨盆与身体修正]
  A[独立 AimTarget] --> U[躯干与主手瞄准修正]
  B --> U
  U --> W[主手挂点与 WeaponProxy]
  W --> G[枪上 SupportGrip]
  G --> H[支撑手 Two Bone IK]
  R[换弹阶段] --> Q[支撑手与瞄准权重]
  Q --> H
  Q --> U
```

这张图是**求值依赖，不是让每个方框都变成一个 Update 脚本**。Animation Rigging 在 Animator 基础姿态后应用约束；Rig Builder 按层组织，同一 Rig 的层级顺序影响约束顺序。将身体／骨盆放在依赖它们的手接触之前；瞄准先改躯干／主手，随后让支撑手读取已更新武器握点。若又在最后移动骨盆或上身，先前贴合的手就会被再次带走。

**最小接线先把目标空间写死。** 以右手为主手，角色根放 Animator＋RigBuilder，后者登记 RigRoot；下列名字是项目节点名，不是自动生成接口。

```text
角色根（Animator＋RigBuilder）
├─ 骨架 … 右手骨 → WeaponProxy → SupportGrip
│                             └→ 视觉枪模型
└─ RigRoot（Rig，与骨架根并列）
   ├─ Body 修正
   ├─ Aim 修正
   ├─ SupportArmIK（Two Bone IK Constraint）
   └─ ElbowHint（以角色根为基准校准的提示）
```

`SupportArmIK` 的 Root／Mid／Tip 分别接左上臂／前臂／手骨，Target 接 `SupportGrip`，Hint 接 `ElbowHint`。**SupportGrip 存的是支撑手骨 Tip 应到达的位置与旋转，不是枪网格表面的接触点。** 在已适配的持枪姿态中采样该手骨相对 WeaponProxy 的姿态；手腕原点、骨轴和手指包握不能靠把目标放在枪管表面解决。首次接线将 Maintain Target Offset 的 Position／Rotation 都关闭，以显式目标为准；其 offset 在建 job 时取得，不是随切枪自动重算的握持配置。先核位置／旋转权重各为 1 时目标是否正确，再以有效弯肘方向校准 Hint 与其权重，不用降低权重掩盖错误坐标。[Two Bone IK 官方字段说明](https://docs.unity3d.com/Packages/com.unity.animation.rigging@1.4/manual/constraints/TwoBoneIKConstraint.html)

本例的代理**直接随主手骨的父子链**进入动画 stream，不放在角色根下再用普通脚本复制主手世界姿态。切枪更新稳定代理的局部变换与握点数据、替换视觉模型，而非每次销毁被 Rig 绑定的目标。只靠父级移动、又未被约束直接引用的控制节点按 [Rigging Workflow](https://docs.unity3d.com/Packages/com.unity.animation.rigging@1.4/manual/RiggingWorkflow.html) 配 `RigTransform`。用同一动画 stream 内的依赖取目标，不在普通脚本中读上一轮骨骼世界坐标再要求它神奇地变成当前帧；确需换绑定则受控重建并核返回首帧。

瞄准超出肩／臂可用范围时，先转身体或降低瞄准权重，不拉伸手臂追枪口。相机意图与枪口遮挡仍由既有[瞄准／命中模块](../05-gameplay-architecture.md#瞄准与命中按失误类型改不只提高辅助强度)处理。LlamAcademy 作者明确警告从枪方向推 AimTarget、再由 IK 把枪瞄向该目标的循环；它的 `PlayerIK` 实际走 `OnAnimatorIK`，本例只借用武器配置／握点入口，不把教程代码直接混入上述 Two Bone IK 链。

**依据**：[一手：固定源码] [Rigging 1.4.1 层构建](https://github.com/needle-mirror/com.unity.animation.rigging/blob/1bd2bf88886c18e9012b90f9c3c331bc85c2f513/Runtime/AnimationRig/RigBuilderUtils.cs)、[绑定句柄](https://github.com/needle-mirror/com.unity.animation.rigging/blob/1bd2bf88886c18e9012b90f9c3c331bc85c2f513/Runtime/AnimationJobs/TransformHandle.cs)、[LlamAcademy README](https://github.com/llamacademy/scriptable-object-based-guns/blob/81cb444d25f1c0044835440977da48305ca6325e/README.md)；[研究] 单向链与稳定代理为设计推导，核实 2026-10-25，未引擎验证。

### 第四步换弹：手离开枪是动作的一部分

**✅ 主手保持持枪时，支撑手必须按阶段离开握点、完成弹匣动作，再回到握点。** 下表是一种换弹匣设计，阶段界线取自已取得的动作，不给所有枪套相同百分比。这里的“支撑手权重”具体消费到 `SupportArmIK.weight`：离枪降至 0，让 reload 动作接管，回握再渐增至 1；不降低整个 Rig 的权重连带关掉身体修正。瞄准／后坐权重由各自约束或层消费，阶段数据须在该 Animator 的求值前送入，实际更新模式另验。

| 阶段 | 姿态与表现怎么接 | 需要保住什么 |
|---|---|---|
| 进入换弹 | 从持枪过渡到 reload；按动作减瞄准／后坐，支撑手权重开始下降 | 退出支撑约束与手离枪时机一致，不突然弹到另一目标 |
| 取／换弹匣 | 支撑手由 reload clip 或独立交互目标控制；弹匣在身体／手／枪间按动作换参照 | 不继续追枪上握点；若主手也离枪，另有明确持枪支撑与动作，不能沿本例假设 |
| 回握 | 在动作已接近握点时渐增支撑约束，恢复瞄准 | IK 修小偏差，不跨身体拉手；肘弯与枪托仍合理 |
| 完成或中断 | 表现归还相应层／约束；技能按自身阶段决定装填结果 | 切枪／受击后旧动作不能改新武器配置，不能因动画淡出又加一次弹 |

**✅ 近景接触已配套、袖臂仍整组平移时，先保掌—弹匣接触再解身体端。** FPS-Like 的原掌指和既有可见弹匣路径作为腕端目标，相机空间肩锚、两段定长与外侧肘提示只驱动原创袖形；Three 与 Canvas 共用这一变形，不再分别拼动作。分件接缝须共享腕段的轴、环向与末圈顶点；中心对齐仍会露楔形背景，不能靠放大袖口遮住。短连射→换弹→就绪的双后端连续片验证了弯肘可读、整袖平移减少；只适用于已校验腕目标全程可达的近景换弹；换握、取新匣或躯干联动不由这套袖形解决。左腕折面与固定手指仍缺，不据此声称 Unity/Unreal 已验证。实现起点是 [FPS-Like 的末端求解与共截面袖形](https://github.com/dbvv1/FPS-Like/blob/0d8c0c2c29e3b5d208b943d46a8f713392a9e855/src/render/arm.ts)，输入仍来自原武器阶段；当前效果见 [FPS-Like](https://dbvv1-fps-like.pretty-llama-9945.chatgpt.site)。

[LlamAcademy 的实际示例](https://github.com/llamacademy/scriptable-object-based-guns/blob/81cb444d25f1c0044835440977da48305ca6325e/Assets/Scripts/Guns/Demo/PlayerAction.cs)在换弹起点把手／肘权重统一降到 0.25，结束再回 1。这是读得见的教学接线，不是分阶段双手装填已解决；本模块改成按接触职责控制，动作路径不兼容时仍换动作，而不把常数调得更低当完成。

**依据**：[一手：固定源码] 上述 `PlayerAction` 与同版 `PlayerIK`；[研究] 分阶段路线沿 [WP4 接触／对位证据](../../../docs/research/2026-10-14-game-wp4-animation.md#比例与装备补研接触参照可达性与体积)推导，2026-10-25 核实，Unity 接线未实测；[案例实测] FPS-Like `0d8c0c2`，2026-10-26 正常输入核 Three／Canvas 的程序袖形与接缝。

### 什么时候换更强方案

**✅ 先区别“缺内容”和“编排已太贵”，再决定升级。** 更强的采样／生成系统不能省掉手势、接触阶段和玩法意图。

| 路线 | 值得采用的条件 | 比默认多付出什么 |
|---|---|---|
| 同 Animator＋武器配置／局部 rig | 一组角色骨架，少量武器家族，动作已够；本例默认 | 自己接好层、阶段和参照；不会自动长出新 reload |
| 武器家族专用动作与层 | 握持、重心、装填或移动语义明显不同 | 新内容与转场维护；保共享状态／运动接口，不必复制整个角色 |
| 成套生成＋局部补洞 | 同风格移动集合缺失，输入／输出和商用合同可闭合 | 生成淘汰、转换、姿态／接触验证；Key Idle Pose 也不替手部素材 |
| 局部 MM／GASP 参照 | 数据覆盖已齐，急转启停与转场编排成为瓶颈 | 数据／特征／接触维护；攻击和换弹仍可走显式阶段 |
| UE Lyra linked layers | 已用 UE，希望共享主图而按武器换动作／修正 | 用 UE 原生接口而非照搬 Unity 配置；工程／资产使用和 AI 输入权限另核 |

[Lyra 官方动画说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-in-lyra-sample-game-in-unreal-engine)把按武器内容放入 linked-layer 子蓝图，并结合上／下身混合、启停 distance matching 与循环 stride warping。可借的是“共享运行机制、按武器提供内容”，不是所有武器共用一段移动，也不是把整套多人样例搬进单机。新在线生成候选沿[连续性升级](#连续性升级先修具体断点再选-motion-matching)评估，不据演示替换默认。

**依据**：[一手] Lyra 公开文档、Motorica 工作流；[研究] [既有连续性比较](../../../docs/research/2026-10-14-game-wp4-animation.md#连续性补研与升级边界)；核实 2026-10-25，最高零手修品质／净工时未知。

### 给 AI 一次真正完整的二改

**任务：保留旧枪 A，让新长枪 B 能移动射击与换弹；缩短 B 的换弹，并提高移动速度。** 先让 Agent 读原动作覆盖、源文件与 `WeaponPoseProfile`，判断哪些是配置、哪些需要新源动作，给可采用的现成／生成候选；不要直接要求“把 IK 修好”。源不够时明确退回，不默默用旧 reload 冒充新枪。

交付依次是：未修改源及许可 → 新动作或派生 clip → 导入／层／握点／阶段配置 → 既有运行消费者适配 → A／B 同相机回归。缩短换弹须重定位离枪、装填承诺与回握，不只加快整段；提高移动速度后同时检查步幅、启停和两脚接触，必要时补新速度动作。第二把枪的弹匣位置、枪托、重量或持姿变化可能要求新 reload **和** locomotion，offset 只修兼容范围内的局部差异。

| 实际消费者要验什么 | 通过时应能观察到什么 |
|---|---|
| A／B 前后左右移动、启停、上下瞄准与开火 | 动作回应符合输入；肩托／主手／支撑手合理，脚接触与轮廓不被上身层毁掉 |
| 站定／允许的移动换弹，进入／换匣／回握分别观察 | 手按动作离开并重新握住；弹匣路径连续，缩时后各阶段仍成立 |
| 切枪、受击中断、重生，回到旧枪 A | 目标、层权重和事件归属正确，旧枪没有被二改污染 |
| 同源压缩差分、最大姿态、屏外返回和目标机采样 | 新枪末端无新增明显漂移／跳变；范围与更新满足真实骨骼消费者，成本在项目预算内 |

Agent 可以批量核配置／引用、做事件轨迹、实现适配和回归脚本；人或获准的真实运行端看最终相机、判断姿态／风格／重量与可玩性。几何距离、文件检查和模型自报都不能代替这一关；没有运行引擎时交接上表具体待验场景，不把整条制作链标成通过。

**依据**：[研究] 本模块二改设计；机制／来源沿 [WP4](../../../docs/research/2026-10-14-game-wp4-animation.md#角色武器模块来源层求解和二改)，2026-10-25，二改与观感验收未执行。

## 当前最高水平：全页主要选择与领先替代

**完整许可动作组＋固定骨架是默认，按内容缺口和可见断点升级。** 既有十二项供给／接入比较支持条件选择；整套零手修品质和净工时未知，不把候选拼成排行榜。

| 问题 | 默认与领先替代 | 改变选择的边界 |
|---|---|---|
| 人形玩法动作与移动风格 | 完整动作组；Motorica 成套生成、Uthana／Kimodo 补缺，GASP／JLPM 局部检索 | 生成补内容，检索消费内容；许可、接触与第二改都要成立 |
| 绑定、比例与交互 | 已验骨架；SkinTokens 保骨架蒙皮、按动作对位、Relative IK 候选 | 几何／路径不兼容时换模型或动作，不靠无限 IK 修正 |
| 非人形与在线动作 | 专用完整供给／程序控制；BlendAnything、MotionBricks／ARDY 观察 | 异拓扑混合已有动作、在线生成过渡不是视频动捕；工件／许可未闭合不替默认 |
| 2D 与对白 | 完整图层／骨骼资产、LPC 动作交集；先有嘴形／面部源再选求解器 | 新方向、遮挡或嘴形缺失须补源，不靠重定向补不存在内容 |
| 交付与二改 | 原生压缩／ACL、明确 bounds 与更新消费者；CurveCodec 2 存储候选 | 最终相机接触、目标机预算与作者源可修改性决定去留 |

**👀 BlendAnything（2026-07）跨骨架混合已有动作，异拓扑细节会损失且限非商业研究。** 不替代商业完整供给；[固定机制与反证](../../../docs/research/2026-10-14-game-wp4-animation.md#全页收口十二项选择与新机制2026-10-22)留在 WP4。角色／武器的默认、强替代和实施顺序见[完整模块](#weapon-animation-module)。

**依据**：[一手／研究] [WP4 既有比较](../../../docs/research/2026-10-14-game-wp4-animation.md)，原核实至 2026-10-23；新模块固定源码核查至 2026-10-25，均非同资产品质实测。

## 三档首试：完整资产优先，生成补缺

先满足[授权总表](../03-generative-ai-in-games.md#13-授权与商用门槛总表wp1)对应的具体版本、地区、输入和发行条件。零手修是准入条件；两路均合格时，再按承重、接触、连续性与输入回应选择。[研究]

|任务|质量优先|性价比优先|本地／免费|
|---|---|---|---|
|**人形角色与动作**|✅ 已验骨架＋完整动作组；状态／混合与局部MM见[连续性取舍](#连续性升级先修具体断点再选-motion-matching)；短表演缺口🧪Uthana Text3.0／Video2.1|✅ 地区可用时 Mixamo 现成动作；需要数值移动控制再🧪Uthana Locomotion；较多自录视频对照 Rokoko Vision 3.0|✅ 已有许可动作先同骨架复用，按需重定向／IK；🧪SkinTokens 补绑定；缺可控短人形动作时👀Kimodo-SOMA-RP-v1.2，不作质量冠军|
|**2D 角色**|✅ 完整现成骨骼／逐帧角色包；Spine 资产、编辑器及 runtime 分别清权|✅ 已正确分层和绑定的结构＋Unity 2D Animation，复用换装／参数|✅ 自有或已核许可逐帧包、Sprite 动画与刚体部件曲线；需多人换装可🧪LPC已覆盖组合，先核完整动作交集|
|**非人形／精确接触**|✅ 专用完整资产组；覆盖不到时修改角色或玩法|🧪 明确身体与支撑规则的程序步态；依赖基础姿态时先取得许可资产|👀 SkinTokens／MoCapAnything 专项研究，先解决依赖和目标骨架问题|

**接 Uthana 前先固定实际返回版本。** Video2.1 显式传 `video-to-motion-2.1`，旧别名仍指向 2.0；2.1 返回后处理 motion IDs，Text3.0 则走异步 `create_text_to_motion_job`。保存请求、job／motion 身份和原结果，不把重传次数当新候选；Text3.0 资格口径仍有冲突，账户未获准就保可用路线。接口细节沿 [WP4](../../../docs/research/2026-10-14-game-wp4-animation.md#uthana-模型与返回契约补核2026-10-15-utc8)。

**依据**：[一手] [Video API](https://uthana.com/docs/api/capabilities/video-to-motion)、[GraphQL](https://uthana.com/docs/api/graphql#create_video_to_motion)、[Text3.0 能力页](https://uthana.com/docs/api/capabilities/text-to-motion#text-to-motion-30)、[异步入口](https://uthana.com/docs/api/graphql#create_text_to_motion_job)；核实 2026-10-15，未调用。

**👀 Kimodo-SOMA-RP-v1.2补可控短人形动作。** 文本、路径与末端约束仍需SOMA转换、重定向和后处理；有限修正后还需手摆姿，就换许可动作或缩范围。[一手／研究]

本轮没有零手修效果实测，旧v1.1分数还受作者披露的测试泄漏与精度口径影响。版本、文本编码器访问、算力与分层许可见[P9补核](../../../docs/research/2026-10-14-game-wp4-animation.md#p9补核本地可控短动作)，不能按代码Apache放行整链。[一手／研究；2026-10-20]

**撤回条件：** 有限重新生成／录制与程序修正后，仍必须刷权重、补画肢体或逐帧摆姿才能过关，就换资产、缩小动作或改变玩法。若完整现成动作已满足需求，不为使用 AI 而重新生成。[经验]

## 成套移动缺口：生成数据库，不只挑单段

**👀 需要一整套同风格启停／转向时比较 Motorica，不为已有完整集合重做管线。** 站姿约束、轨迹回灌和双手道具各有消费者，采用步骤已进入[角色制作入口](#从一把长枪做出完整角色再扩动作和武器)；武器手势／reload 仍另核覆盖，免费数据页不等于商用许可。

**依据**：[一手／研究] [WP4 成套供给](../../../docs/research/2026-10-14-game-wp4-animation.md#成套供给与在线生成补齐剩余选择2026-10-23)，2026-10-23；2026-10-25复核制作工作流，未试用。

## 自动绑定：有骨架不等于变形正确

**🧪 规范人形输入比较 Mixamo／AccuRIG，本地候选比较 SkinTokens。** Mixamo 限定二足人形，严重异形、大附肢／道具、非中性姿势、游离部件和脏网格可能失败；中国国家码账户不可用。AccuRIG 是 guided rigging，免费版不包含全部高级蒙皮／减骨能力，不能按“免费自动绑定”省略检查。[一手]

SkinTokens 固定版本提供`--use_skeleton`保已有骨架、只生成 skin，以及保纹理的`--use_transfer`。第二版只改外观时可优先比较这条路径，而不是重新预测骨架；作者的绑定指标仍不是游戏发布通过率。[一手／经验]

错误先分层：骨轴／rest 映射错，修重定向；已明确识别的剑或硬壳被弯曲，修刚性部件权重；关节几何不足、缺面或部件粘连，不能承诺用平滑或“再加骨头”修好。权重总和为 1 只说明数值合法，不代表剑握得对。[一手／研究]

## 文本、视频和程序动画各补什么

**先按输出承诺选输入，不按“生成器最新”选工具。**

| 路线 | 起点与决定性限制 |
|---|---|
| 文本 | 背景 idle、招呼、短表演；Uthana Text3.0 不保证精确末姿／场景接触，HY-Motion 不支持 seamless loop、in-place、多人和非人形 |
| 数值移动 | Uthana Locomotion 的方向／速度／步数／风格更便于二改；只生成 clip，不做寻路、碰撞或动态平衡 |
| 视频 | 能演出节奏、单人全身可见、镜头稳定时首试；遮挡／模糊的错误姿态不能靠滤波修成正确，不合格就重录或换源 |
| 程序动画 | 瞄准／后坐／门轴先用曲线；角色需“许可基础姿态＋修饰”或专用身体／支撑规则，两者都不是通用自动动画师 |

Overgrowth 的稀疏关键帧与 Rain World 的专用生物控制可借机制：前者仍补武器／物种动作并因工时撤招，后者按物种维护控制。改变速度／尺度可先复用，新增肢体、爬行／飞行和交互按新内容／控制估算；没有基础姿态时不能把“少关键帧”读成“无需素材”。

Rokoko Vision 3.0 已转离线录制后上传，不含手指；旧双机位／在线 webcam 路线退役。Cascadeur 2026.2 层仍 Alpha，不支持层导入／导出；保原生作者工程，Free 非商用且只导 CASC，Indie 门槛包括融资。具体资格沿许可节，不拿“辅助编辑”冒充零手修。

**依据**：[一手／研究] [程序生产参照](../../../docs/research/2026-10-14-game-wp4-animation.md#程序步态补研姿态来源与运动结构)、[Cascadeur 层限制](https://cascadeur.com/help/category/318)、[WP4 动态事实](../../../docs/research/2026-10-14-game-wp4-animation.md#8-动态事实表2026-10-14-补核)；原核实 2026-10-14—23，未试用。

**原创角色要拿放道具，分开交身体与物轨。** Ajian Motion 6.3.1 可用事件编排或稀疏姿势补间，保留 JSON 作为可二改母版；导入身体 BVH 时，另按同一时钟接入道具轨，再验手接触。其 [18 项目录](https://github.com/Ajian-Motion/ajian-motion/blob/26c7e24d6d4b81d446d9f0f964732cb32a5ec494/examples/index.json)是 3 条程序步态、15 条预制轨；[小模型](https://github.com/Ajian-Motion/ajian-motion/blob/26c7e24d6d4b81d446d9f0f964732cb32a5ec494/model/MODEL.md)只补稀疏上身轨迹，腿约束另解，不把播放预制片段当作模型生成。

[本端 CPU 实测] [举杯样本](https://github.com/Ajian-Motion/ajian-motion/blob/26c7e24d6d4b81d446d9f0f964732cb32a5ec494/examples/raise-cup.json)有 193 帧、51 关节、6.417 秒，另含杯和两个台面的独立轨；杯从起点到最高点升了 14.4 cm。等距抽 5 帧，保留／删去全部物轨，两次运行[官方 BVH 导出核心](https://github.com/Ajian-Motion/ajian-motion/blob/26c7e24d6d4b81d446d9f0f964732cb32a5ec494/movement/export.py)得到完全相同的 156 通道人体数据；手脚有曲线不能证明杯子随手或稳落。[许可表](https://github.com/Ajian-Motion/ajian-motion/blob/26c7e24d6d4b81d446d9f0f964732cb32a5ec494/NOTICE.md)将代码、合成权重、项目动作及随附输入生成的独立动作数据列为 MIT；商用用有权角色，勿打包另限非商用的 AC02 或嵌入它的播放器。本次未跑模型、重定向或验证真人观感。

**布片在 Blender 里会动，导成 GLB 可能只剩静止形状。** 视频能定镜头节奏，不能用来改网格或给游戏采样；可编辑工程能二改，但也不能代替导出验收。[围巾短片作者](https://news.sulat.com/2026/12/24/gpt-ada-animation/)提供了工程，下面是独立原创小样，不是对该工程的运行或评测。

[本端 CPU 导出并解码，2026-12-26] Blender 4.3.2／glTF Blender I/O 4.3.47，空场景做四顶点双三角布片：Basis 平铺，Lift 只把一个角抬高 1。24 fps，第 1/11/21 帧线性打键，A 用绝对形态键的 `Key.eval_time` 从 Basis 到 Lift 再返回，B 用相对形态键的 `Lift.value` 取 0→1→0。两者在 Blender 求值网格第 1/6/11/16/21 帧的角高都是 0/.5/1/.5/0。用 `bpy.ops.export_scene.gltf` 导 GLB，均开启 `export_animations`、`export_morph`、`export_force_sampling`、`export_frame_range`，其余默认。两份都有 1 个动画、1 个 morph target，目标 POSITION 增量最高也都是 1，但按 [glTF 动画](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations) 的 `weights` 通道解码 sampler.output：A 只有首尾两个 0，游戏照轨播放不会抬角；B 有 21 个值，中点为 1，升降保住了。

固定演出可用通过此检查的权重轨；若玩法要随角色碰撞或风改变，预烘焙回放不是实时解算。先留可改母版，以导出文件中同一顶点的**起点、极值、回落**三处做交付检查，不为没提出交互需求的 FPS 添加布料。本次未验证其他导出器版本、引擎播放或玩家观感。

## Root motion、循环、接触是三份承诺

**✅ 位移只设一个权威，循环另验相位，接触再看实际角色与道具。** motor 驱动配 in-place；root motion 的位移交给碰撞／控制器消费，跳跃／冲刺／攀爬按动作分 XZ／Y／yaw，不统一 Bake Into Pose。清零水平 root 不等于无缝循环，首尾姿态相同不等于脚不滑；Unity Loop Pose 分摊姿态差，不制造缺失的落脚阶段。

支撑期有限 IK、腾空释放；握持看实际武器。命中、脚步、恢复与取消窗口独立记录，“命中提前、恢复不变”改局部时序并重建事件，不全局加速。**⛔ 不把 Shards of Stone 原脚本当完整导入管线**：固定版本缺完整 rest 转换／身高缩放，`--loop` 仅清 hips 两轴，握剑滚转与成本也未闭合。

**依据**：[一手／研究] [WP4 引擎机制](../../../docs/research/2026-10-14-game-wp4-animation.md#3-引擎接入的机制依据unity优先)、[Shards 固定反证](../../../docs/research/2026-10-14-game-wp4-animation.md#e-真实游戏反证shards工具可以借鉴不能按readme全信)；原核实 2026-10-14，未引擎实测。

<a id="rifle-run-snapshot"></a>
**已有持枪跑要接实际位移，不能只接前进按键。** 先核源片段的父轨、root 与首尾，再在既有蒙皮消费者采样；motor 仍负责角色位置。FPS 固定`Running_HoldingRifle`是原地前跑，新增可选`rifleMovement`沿原父轨适配，不改源曲线。`syncKayKitRifleAction`取真实 Game 相邻快照的前向位移与权威模拟时刻，源相位按时长取余；暂停复用同一对快照。静止接回原生瞄准／开火／换弹，侧退、静步、蹲伏和移动射击／换弹仍回退，不用前跑冒充缺失动作。[^rifle-run-source]

**反例与复跑：** 按住前进撞墙，或碰撞求解器留下微小位移，都不代表正在跑；本例沿既有脚步的 1 mm 位移门槛，并限制横向修正，不将数值推广为所有控制器的阈值。运行`node --import tsx tools/check-kaykit-rifle-movement.ts <fixed-sample-directory>`，目录含已固定的 Knight、Med_CombatRanged 和 Med_MovementAdvanced 三文件。独立采样源循环之外，还要让真实 Game 以不同朝向前进、停步、开火与换弹；首尾一致只能证循环坐标，不证明脚滑、过渡或握枪合格。

**先验真实身体与运动源的地面适配，再找着地区间。** 固定 Knight 的静止鞋底每脚有 31 个顶点、13 个三角形；201 个前跑姿态中，左右最低点相对各自静止底面约低 8.37／8.52 cm。原运动 rig／clip 加 Knight inverse bind 的独立蒙皮与生产消费者误差低于 2e-15 m，说明父节点重映射没有引入这组差异；骨架同名、传姿准确和循环无缝仍不足以让这组固定重导 GLB 直接成为已接地前跑。静止底面不是实际游戏地板，也不是已识别的接触面，不据此自动抬根、加 IK 或归因未测的官方 FBX。

**步频标定只用实际支撑区间，不拿整圈脚骨摆幅当步幅。** 同一原地跑源的 root motion 为零，脚骨沿源 Z 的范围约 0.68 m、趾骨约 0.99 m，包含抬脚回摆。真实 Game 的约 4.5 m/s 乘源周期约 0.833 s，只得到约 3.75 m 的恒速外推距离。上述复跑命令同时输出真实鞋底的源／消费者比对，但保留 `contactIdentified=false`、`strideCalibrated=false`。先确定身体、动作和地面的适配，再比较支撑段足底后移与角色平移；没有这层证据就保留源速度，不把调倍速当接地修复。

**验脚滑，用支撑期的世界空间鞋底，不用脚踝高度。** 动画与 IK 求值后，在同一只鞋选固定脚跟和前掌顶点，记录支撑期相对接触面的切向位移和法向间隙；转身时也看同机位录像。Three r170 使用附着蒙皮、又在渲染外取样时，按正常渲染顺序从场景根调用 `updateMatrixWorld(true)`，再用 `getVertexPosition(i, v).applyMatrix4(mesh.matrixWorld)`。先做两个对照：角色根移动 12 cm、骨骼反向补偿 12 cm，应读 0；去掉补偿，应读 12 cm。反例：同一已补偿夹具只调用 `updateWorldMatrix(true, true)`，逆绑定矩阵未刷新，仍误报 12 cm。依据：[附着蒙皮覆盖方法](https://github.com/mrdoob/three.js/blob/r170/src/objects/SkinnedMesh.js#L203-L253) · [渲染前更新](https://github.com/mrdoob/three.js/blob/r170/src/renderers/WebGLRenderer.js#L1144-L1152)。[本端实测] 2026-11-25，Three 0.170.0 单骨夹具，未测现行作品的实机足底。

**接线先找实际调用路径。** 当前 KayKit 适配器仅由测试／工具调用；产品原 `characters-v1` 加载器明确拒绝 `SkinnedMesh`，不能把同一组 CPU 快照结果写成角色已进入 View。下一步须先选定身体与装备，再将脚底原点、世界坐标和源动画分开：游戏位置放独立父挂载，不覆盖 mixer 控制的源根。继续添加没有产品调用者的包装，不能补齐这一层。

[^rifle-run-source]: [FPS 同一消费者与快照用法](https://github.com/dbvv1/FPS-Like/blob/aeb48708f4a30511d50f6b0efd61a35565f90fe2/docs/native-ranged-candidate.md)，2026-11-11；真实 GLB、5 个朝向共 60 个单 tick Game 位移区间、201 姿态骨点／真实鞋底采样、测试／构建与非作者复核通过。Game 检查为原 1v1 CPU 模拟，仍是可选消费者，未注册 View；未改运行时动作、资产或模拟，不提高动作覆盖或品质分。

### 交接会发声的动作：别只交 GLB

让 Agent 换角色外观时，把**动作源、引擎导入设置、事件资源和接收节点路径**一起交接。Godot 可把片段另存为动画资源，开启保留自定义轨道；验收要在角色场景实际播放，数接收端触发了几次脚步，而不是只看骨架是否在跑。若游戏已按规则层的真实位移触发脚步，保留那个入口，不要再叠一套动画事件。

用 Footstepper 的第三人称示例做对照：Godot 4.8 无头播放一次 0.5 秒的 `sprint`（手动推进 60 步）。两次使用同字节 GLB，11 条姿态轨的 110 个键值和时间一致。保留作者的 `.glb.import` 和 `sprint_animation.res` 时，方法轨在 0.24、0.49 秒调用 `../../Footstepper.play_footstep()`，两个播放声部被实际占用；只将裸 GLB 重新导入并替换同一场景的片段，动作照播，事件与声部占用都是 0。这验证了引擎事件交接，不是听感、脚底对齐或 FPS 实机验收。[固定示例与动画资源](https://github.com/dragon1freak/df-godot-utils/tree/97058be28d2f496aa050a58577921b5f4dc72c71/footstepper/example-scenes/third-person) · [Godot 动画导入设置](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/advanced_import_settings.html#save-to-file)。2026-12-27。

### 二改移动片段：先在原骨架跨一次循环接缝

角色突然向后跳，不要先去修鞋底权重。Godot 的 [根运动增量](https://docs.godotengine.org/en/stable/classes/class_animationmixer.html#class-animationmixer-method-get-root-motion-position) 是这一步应走的距离；名字像累计里程的 [position accumulator](https://docs.godotengine.org/en/stable/classes/class_animationmixer.html#class-animationmixer-method-get-root-motion-position-accumulator) 却是当前混合位置。普通帧上两者看似一致，片段回到起点时，拿后者前后相减会把上一段路倒扣。

**用原动作复验。** [作者的 Ultimate Animation Library 1.0.0](https://store.godotengine.org/asset/fabbio-mendoza/ultimate-animation-library/) 同包提供带根位移和原地两份白模 GLB。Godot 4.8（`6b1d9928d`）无头实跑：用 `GLTFDocument.append_from_file → generate_scene` 取原生 65 骨的 `Skeleton3D` 和 `AnimationPlayer`；设手动推进，`root_motion_track = "Armature_001/Skeleton3D:root"`。选 003 冲刺，临时设 `LOOP_LINEAR`，从零播放，每圈 70 步、每步 `advance(片长 / 70)`。原片导入为**不循环**，这里主动跨接缝检验二改，不是作者原包的播放缺陷。同用骨架的 `global_basis` 换算到场景坐标，带位移版沿 Z 每圈 +2.450 m；第 71 步，引擎增量为 0，绝对位置差却是 **−2.450 m**；原地版没有这次倒跳。再选 075 奔跑、每圈 49 步：两份文件的整圈水平净位移都近零；若把竖直增量也交给移动控制器，重复三圈均下降约 5.0 cm。文件名带 RM 不等于这个片段能给跑速定标。

**选片与验收。** 现有 FPS 由规则层决定移动，原地动作就用实际水平位移驱动相位，别把根位移再加一次。若某个新动作确实要推动角色，才按玩法选轴，把每步增量交给碰撞／移动控制器。改腿长、鞋型、步速之前先保留原骨架，记录一圈净位移、接缝单步跳变和支撑时窗；修改后重播同一路径，在近景量**鞋底网格**相对地面的漂移、穿地及轮廓变化。本例证实读数错误，不证明足底着地，未做游戏内 GPU／玩家观感验收。

**授权影响母版选择。** 上述包的 Tomazod Commercial Game License 允许修改及集成进成品，不许把原件作为独立素材库或可提取的下载模板再发，本仓不收录模型。需要随开源项目分发可改源时可比较 [Quaternius UAL 2](https://quaternius.itch.io/universal-animation-library-2)：CC0，[2026-06 作者更新](https://quaternius.itch.io/universal-animation-library-2/devlog/1555892/added-root-motion-and-other-fixes)给移动片段增加根位移并统一八方向起步脚；免费版是导出件，可编辑 `.blend` 属单独版本。这个替代库未在上面的实验中跑过。

## 攻击后要防御：先修合法出口，再加连续性

**✅ 即时应对型近战先保短期意图和显式取消窗口，不把整段加速当响应修复。** 追击后改按防御先定是否替代旧请求；有预排承诺才保顺序队列。Hades II 分别修丢输入、恢复段 Dash 与取消后停顿，Wilds 发布前同时加强 hitstop、提前部分取消，说明重量与合法风险分别调。

二改固定“接触提前、恢复不变，再加短 hitstop”，验命中／落空、请求替代、暂停到期与重入；Agent 改时序和记录，人定取消政策并试玩，不为此迁框架。

**依据**：[一手／研究] [P39 同动作比较与边界](../../../docs/research/2026-10-14-game-wp4-animation.md#当前最高水平卡攻击后的防御出口p392026-10-21)，2026-10-21；二改未执行。

## 连续性升级：先修具体断点，再选 Motion Matching

**✅ 小动作组和明确攻击阶段先用状态机／Blend Tree；缺启停、转身或持物姿态先补内容。** [Unity Blend Trees](https://docs.unity3d.com/6000.3/Documentation/Manual/class-BlendTree.html)要对齐落脚相位，长混合不会制造重心转移。

| 可见断点 | 先比较的局部机制 |
|---|---|
| 步幅与实际速度不符 | 有限变速／stride warping；不靠拉坏髋膝追零滑动 |
| 停止姿态与剩余距离不符 | [Distance Matching](https://dev.epicgames.com/documentation/en-us/unreal-engine/distance-matching-in-unreal-engine) 驱动采样时间 |
| 转场突跳或支撑脚滑 | 惯性化／接触相位足锁；[Two Bone IK](https://docs.unity3d.com/Packages/com.unity.animation.rigging@1.4/manual/constraints/TwoBoneIKConstraint.html)只求解，接触识别、释放和伸展限幅另定 |
| 姿态方向／步幅／坡度不同 | 按消费者核 [Pose Warping](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-warping-in-unreal-engine)，不把它当采样／内容生成的替代 |

**🧪 动作覆盖已齐且近景急转／启停编排昂贵，再局部采用 MM。** Unity 的 JLPM 需同骨架 BVH、特征／标签、重定向和接触接入；UE [GASP5.8](https://www.unrealengine.com/tech-blog/download-the-latest-game-animation-sample-project-now-updated-for-ue-5-8)也将检索与显式混合并用，攻击／交互可保明确规则。样例可导出不代表跨引擎／训练已获许可。

**👀 神经控制与在线生成只在内容、许可和维护能力齐备时比较。** [AnimGen 示例](https://www.fab.com/listings/df37eb46-09bf-4604-9307-cdc39c769790)仍 Experimental，NPC 模型无训练数据；MotionBricks／ARDY 是在线生成候选，不是现成 Unity 插件，演示仍有玩法仲裁。重训数据、受限文本编码器、历史窗口和后处理成本见[既有研究](../../../docs/research/2026-10-14-game-wp4-animation.md#成套供给与在线生成补齐剩余选择2026-10-23)，不为名字先进迁移默认。

**依据**：[一手／研究] 上述官方资料、[WP4 连续性／固定实现／许可](../../../docs/research/2026-10-14-game-wp4-animation.md#连续性补研与升级边界)；原核实至 2026-10-23，未运行比较。

### 窄道动作：先决定能否让路，再选环境感知检索

**✅ 精确方向／取消是玩法承诺时，有限窄口先用明确侧身动作。🧪 侧身让路为核心且允许偏离目标路线，再比较环境感知 MM。** Ponton 等 2025 TOG 的窄道对照展示椭圆表达＋侧身通过，伴随 CPU／路线偏差成本，未测本项目响应或手持装备。

作者 Unity [代码 MIT](https://github.com/UPC-ViRVIG/Environment-aware-Motion-Matching/blob/273928addc94ddf4a3bd7b8bf1ef17c360b0000e/LICENSE)、[动作 CC-BY-4.0](https://zenodo.org/records/17220516)，角色／场景另核。验按下／松开、肩臂装备避障、脚支撑、退出／反退；二改收窄或增迎面角色，回归空旷／堵死入口。破坏控制、超预算或需人工修姿就撤回，接受明确动作／通道限制。

**依据**：[一手／研究] [WP4 窄道对照](../../../docs/research/2026-10-14-game-wp4-animation.md#p39窄道补研姿态与路线一起选择)，2026-10-21；最高完整链品质和零手修率未知。

## 交互目标二改：先对位，再判断是否仍是同一个动作

**✅ 支撑／腾空／抓握顺序兼容才分段对位，路径变了就换动作。** Unity [MatchTarget](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Animator.MatchTarget.html)在 base layer、`applyRootMotion` 开启时按进度对齐 Avatar 部位，同时只处理一项；UE [Motion Warping](https://dev.epicgames.com/documentation/en-us/unreal-engine/motion-warping-in-unreal-engine)在窗口内改 root motion。二者都不等于全程双手／脚约束，移动段对位后才用有限接触 IK。

姿态与位移共用动作进度，变速同步窗口／退出；低跨越、高攀、悬挂起身分别核高度、朝向、净空和目标运动。按剩余 root 高度选起点可能跳过蓄力，只在当前姿态可接入时用。手脚最终到了，不代表途中没漂浮／穿障碍。

按动作保存匹配轴／权重：[UpRoom 复盘](https://www.uproomgames.com/dev-log/procedural-climbing)将有限翻越与大量专用动作的自由攀爬分开；中文制作记录的 ClimbUp 新增前后对位后损伤旧 StepUp／JumpUp，遂拆权重。超过兼容范围就缩交互或增动作，不用一个“更强对齐”覆盖所有情况。

**依据**：[一手／社区／研究] [WP4 分段对位](../../../docs/research/2026-10-14-game-wp4-animation.md#交互与时长补研分段对位和动作进度)、[中文二改](../../../docs/research/2026-10-14-game-wp4-animation.md#成套供给与在线生成补齐剩余选择2026-10-23)；原核实至 2026-10-23，未作零手修实测。

### 道具离手后像突然停住：让物理接过运动，不只接姿态

**✅ 把离开前的世界位置和朝向曲线交给刚体。** 旋转展架上的标牌既随支点平移，又因离转轴有距离而横移，并且自身在转。只复制交接那一帧的位姿，静帧可以严丝合缝，松开后的运动却会断。Blender 中用 Active 刚体，最后一个受控帧保持 `Animated`，下一帧关掉；先让物理看到交接前的连续运动。改动作时长，就从改过的曲线重新交接，别沿用旧速度。

![旋转展架标牌离开后四个实测时刻的俯视投影，含完整运动、仅支点平移与半速对照](../../../docs/img/2026-12-27-blender-release-motion.svg)

**复做**：Blender 4.3.2，24 fps，支点沿 X 平移 0.5 m/s、绕 Z 转 90°/s，标牌中心距转轴 0.8 m。把标牌的世界位置与 Z 角逐帧烘到刚体，第 49 帧离架位置取半径指向 +X，第 50 帧交给物理；每帧 10 子步，线／角阻尼为 0。对照只给刚体支点的平移历史，交接位姿按各自起点对齐。到第 55 帧，两者同样下落约 31.2 cm，但完整运动另沿 +Y 移了 **31.4 cm**、转了 **22.5°**；对照这两项都是 0。支点平移和旋转一起放慢一倍后，同处离架得到 **15.7 cm、11.25°**。这是重力下无碰撞的刚体；布料、带铰链的摆件需保留自己的约束或模拟状态。

依据（核实 2026-12-27）：[OpenAI 动画研究](https://openai.com/index/animating-worlds/)展示由人和 Voyager 模型合作制作的太空帆板，分离时从母体运动算出速度与自转；[Blender 官方刚体动画说明](https://docs.blender.org/manual/en/5.4/physics/rigid_body/tips.html#animation)解释 `Animated` 关闭时的速度交接。图为独立的 Blender CPU 刚体轨迹示意，不是官方工程复现或游戏画面。

## 重定向与2D路线：复用结构，不补不存在的内容

**✅ 同骨架同体型先复用，跨人形才按需求转换。** Unity Generic 仍有 root motion、以 Root Node 为参照；已有 Humanoid 内建 IK 消费者不能为少转换而随意换 Generic。Humanoid 可能改变位移／中间骨／缩放，核 Import Messages、接触和事件。UE 先比共享 Skeleton／Compatible Skeletons，比例／结构差异再配 IK Retargeter 链、pose、root；不套 Unity 的映射解释。

比例／装备二改先分身体、道具和世界参照，再按求解顺序修。可达只是必要条件，soften 主动不到达可能是平滑取舍；需拉伸、穿装备或毁轮廓就换动作／模型。👀UE5.8 [Relative IK 操作栈](https://dev.epicgames.com/documentation/unreal-engine/retargeting-operation-stack-in-unreal-engine-5-8)可借烘焙身体接触适配比例，但修改对应 physics asset 需重烘焙，修 IK goals 不保证全网格无穿插。

**依据**：[一手／研究] [同骨架比较](../../../docs/research/2026-10-14-game-wp4-animation.md#同骨架复用补研先保原动作再决定转换)、[比例与装备](../../../docs/research/2026-10-14-game-wp4-animation.md#比例与装备补研接触参照可达性与体积)；原核实 2026-10-15，未引擎实测。

**✅ 2D 从关节遮盖完整、正确分层／绑定的资产起步。** Unity Auto Geometry／Auto Weights 不补隐藏肢体；Spine 是成熟创作／运行时工具而非 AI 自动绑定器，完整包可减起步工作但旧示例工程需迁移。换色／同规格装备复用 slot／sprite／骨架；转身、背面、大透视须有替换图或逐帧动作，保画布／pivot／事件，见 [2D 专题](2d.md)。

俯视像素换装先核“身体×方向×动作×装备×许可”交集；LPC 已核 male／锁子甲／连枷或战斧的走路／挥砍组合，没有持武器 run。缺层就换装备或缩动作，生成补有界缺口。Herodom 采用还含工具维护与委托美术，不能算零手修实证，免费也须履行逐件署名／SA。

**依据**：[一手／研究] [WP4 引擎与 2D 入口](../../../docs/research/2026-10-14-game-wp4-animation.md#3-引擎接入的机制依据unity优先)、[LPC 覆盖与生产反例](../../../docs/research/2026-10-14-game-wp8-style-consistency.md#像素角色扩装先核完整动作交集再换装备)；原核实至 2026-10-23，未验成图。

## 导入后握点或脚抖：先对照压缩，再返工动作

**✅ 同源、同骨架／映射／速度／相机下，比较当前压缩与高精度对照。** 差异随压缩变才局部收紧，均错则回源动作／转换；开发者调整骨压缩后消除腿抖是[作者自述](../../../docs/research/2026-10-14-game-wp4-animation.md#压缩补研导入后接触退化与装备二改2026-10-23)，非本仓复现。

- **Unity 6.3**：保原生默认，必要时比关键帧削减／低容差；Off 作诊断。Rotation Error 是角度，Position Error 是曲线百分比，不承诺世界空间握点精度。
- **UE5.8**：保 ACL 默认，核 Optimization Targets 与 socket／特殊骨的精度范围。仅使用 ACL Database 时另核质量流送：编辑器默认最高预览、cooked 默认最低；普通 ACL 不套此结论。

第二把长枪验真实末端、支撑脚、转场、解码误差与目标机成本；超预算或局部调参仍坏就保旧合格组合。👀CurveCodec 2 无随机姿态访问、代码／权重非商用，只列存储／整段传输候选，不改运行时默认。

**依据**：[一手／研究] [WP4 压缩、固定 ACL 与许可](../../../docs/research/2026-10-14-game-wp4-animation.md#压缩补研导入后接触退化与装备二改2026-10-23)，2026-10-23；未引擎实测。

## 换动作后消失或突跳：先分包围范围与屏外更新

**✅ 大挥击／长装备先显示 bounds，验中央、边缘、离屏返回。** 边缘消失查范围，屏外挂点停住查求值；正常求值仍扭曲、滑脚才回查动作。范围可预测先修范围，不能无条件扩巨大 bounds 或全开屏外更新。

Unity 后加动作／程序 IK 不保证被导入范围覆盖；`Update When Offscreen` 重算范围与 [Animator culling](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/AnimatorCullingMode.html) 是两件事，`CullUpdateTransforms` 会停重定向／IK／Transform 写入，`CullCompletely` 停动画，见[范围诊断](https://docs.unity3d.com/6000.3/Documentation/Manual/troubleshooting-skinned-mesh-renderer-visibility.html)。

UE 查 [bounds 来源／继承](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/USkinnedMeshComponent)；[`AlwaysTickPose`](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/EVisibilityBasedAnimTickOption?lang=en-US)屏外不刷新骨骼，`AlwaysTickPoseAndRefreshBones` 才两者都保。按实际挂点／判定消费者选择，纯装饰不必全开；位移／伤害规则不随视觉剔除停止。

**依据**：[一手／研究] [WP4 剔除](../../../docs/research/2026-10-14-game-wp4-animation.md#剔除补研范围更新与动作内容分开)；保存范围坐标／更新策略，发布构建验最大姿态、切枪与返回首帧；未测目标机性能。

## 授权与成本会改变自动化路线

- **Mixamo：** 可用于商业游戏，但不将原始动作作为素材包再分发，也不可用服务内容／输出训练、测试或改进 AI 模型。[一手]
- **Uthana：** 2026-08 起新客户按量；Text3.0 为 US$0.10／秒，Video2.1 为 US$0.05／秒，Locomotion 为 US$0.02／秒，循环另计。付费输出与免费 CC BY 4.0 输出不同；GraphQL 可用，默认数据改进条款仍须考虑。[一手]
- **Rokoko：** Basic 月付 US$12 含 600 秒处理，年付折合 US$10／月；免费 30 秒／月。条款禁止未另授权的脚本／自动化访问，不能因此搭无人值守网页批处理；自生内容和 Motion Library 资产许可也不同。[一手]
- **DeepMotion：** 免费非商用；付费期间生成的输出获永久商业许可，但不归用户独占所有，禁止独立素材再分发。逐帧纠错返积分需要人工劳动，不计作本基准的免费生产；网页自动化不默认允许，批量接入另核官方 API 授权。[一手／研究]
- **本地模型：** HY-Motion 输出地域条件、GVHMR 非商业限制沿用 WP1；MoCapAnything V2 主代码／权重 MIT，但默认 RMBG-1.4 依赖免费仅非商业。先获许可或验证替代，不能只删下载步骤就放行。[一手／研究]
- **Spine：** runtime 源码可读不等于 MIT；购买角色包不自动免除 runtime 集成许可。Essential／Pro 收入与投资融资合计门槛、Enterprise 及资产包再分发规则分别核对。[一手]

总成本计候选、淘汰、录制、算力、主动修复及本地硬件维护，再除合格动作数／秒；套餐额度和生成单价不等于通过成本。[研究]

## 对白改句：先有可用的脸，再选口型求解器

**✅ 先选无需手修、已覆盖所需嘴形或面部绑定的角色，再让工具对声音求口型。** 缺脸部源且接受动漫人形风格时，先比较 VRoid 预设路线；已有六嘴形、MetaHuman 或面部 rig 时，再按下表选求解器。缺嘴图、面部形变或统一风格时，先换完整角色来源，求解器不负责补齐这些资源。[一手／研究；证据与版本见 [WP4 面部供给补核](../../../docs/research/2026-10-14-game-wp4-animation.md#p28补核先解决面部供给再做对白二改)]

| 起点与分档 | AI／工具能承担 | 瓶颈与撤回条件 |
|---|---|---|
| ✅ 本地／低接入成本：已有 A–F 六种真实嘴形的 2D 角色＋Rhubarb | 从录音生成嘴形时序，程序员做映射和批处理 | 不生成嘴图、眼神与情绪；非英语识别质量须另验，嘴形缺失就换来源 |
| 🧪 风格化 3D 来源：VRoid→VRM1.0→UniVRM／uLipSync | 预设提供角色来源，现成组件驱动口部；不是 AI 生成造型 | 核真实表情绑定、许可与音色校准；五元音不等于六嘴形，情绪叠加须验 |
| 🧪 已选兼容 MetaHuman：UE 5.6 起的音频驱动 | 生成面部动画；mouth-region 掩码可作为替换口型的入口 | 新句与原眼神、头部表演能否合成仍须看角色；跨 Unity 的导出接入另计 |
| 👀 已有 rig／本地可控：Audio2Face SDK | 音频推理与既有形变基底拟合 | 缺 neutral/delta poses 就没有可用目标；后段 CPU 求解不代表整条管线免 GPU |

**AI给候选曲线，Agent映射／批查，人验表演。** 角色供给与表现需求仍可能先卡住，通过率和净工时未知。[研究]

**二改三句对白的中句，再做第二语言；声音／口型成对验收。** 重算字幕／触发，其他句资产可留但绝对时间可能移动；情绪和时机合适才留眼神／头部层，mouth-only不保证合成不变。[研究]

**失败保留旧声音／口型整对。** Rhubarb旧输出可能残留；候选通过退出状态、格式、嘴形映射与时长检查后，才与录音成对替换。静音、跳句、切语言须收口并清旧状态。[一手／研究]

**不达标可退文本／有限嘴形或远景，但接受风格、镜头和可读性损失。** 近景口部玩法不能无成本替代；Thimbleweed Park只证明录音／口型链可行，不证明单人零手修。[一手／研究]

## 第二次修改决定是否留下

**✅ 改已接入游戏的角色，先保骨架／绑定与动作语义，再改轮廓和必要动作；同时交可编辑源与运行 GLB。** MOBA 的骑士、枪盾兵、弩兵没有重新寻找一套互不兼容的 rig：复用本仓原创十五骨骼，保 `idle/walk/attack/hurt/death` 五个名字，重新制作可见网格。英雄用冠盔、肩甲、披风与剑盾；战斗尺度预览复评后，近战兵扩大圆盾，远程兵改尖风帽、窄肩和横弩。兵种分辨主要靠大轮廓，不靠加细节或换颜色；成套来源与场景所有权见 [3D 采用起点](3d.md#moba-battle-supply)，这里管动作如何继续接得上。

**五动作合同保的是语义和接口，不是每条曲线永远不变。** 枪兵的 `attack` 改成刺击、弩兵改成短后坐，不能让横弩继续播放过顶剑击。保原作者源的哈希作为回退起点，在派生源改几何／动作，检查骨名、顺序、层级、静止轴与绑定；相同名字或都是十五骨，不足以证明兼容。换体型、握柄或关节拓扑后重验蒙皮、脚底、武器扫掠和包围范围，不能沿用旧外观的通过结论。

**玩法已定为远程时，先改现有角色的持物与释放姿势，不靠改伤害时刻迁就挥剑。** Morrow 候选保双队盾卫身体、握柄与十五骨，只把剑刃／护手换成三叉荆棘法器，改 `attack` 的躯干与右臂四骨旋转；其余四动作、左盾和下身源曲线保留。源动画从第 1 帧开始，消费者先减去起始时间，因此 30 fps 的源帧 14／19／36 才对应准备末端 13/30 秒、释放 18/30 秒与恢复末端 35/30 秒。直接按同名数值改源帧会偏一帧；动画还必须服从真实提交／取消事件，不能反调模拟来“对齐”。

在固定 MOBA 候选根目录用 Blender 4.3.2 执行 `blender -b --disable-autoexec --python-exit-code 1 --python asset-pipeline/battle/morrow-ranged/build.py -- --output-dir outputs/morrow-ranged`，再跑同目录 `test_recipe.py` 与 `npx vitest run tests/client/morrow-ranged-source.test.ts`。两队可编辑源确已生成，可从配方重建；仓库发布的是隔离 GLB。重复导出逐字一致，非目标源曲线与身体权重精确保留，但重导四元数有约 1e-8 舍入差，不称运行轨字节不变。[双队配方与消费者](https://github.com/dbvv1/MOBA-Like/commit/b43428dd7b1ac212f12da84daeabb12d9e2d45d6)，2026-11-11；双队 GLB 已在代码的原完整试用入口经字节校验与角色映射接入真实动画器；默认／quiet／capture 保原。源／CPU 与独审通过，未部署，远程身份可读性及动作自然度仍需游戏画面验收。

| 交付层 | 留下什么 | 本例改后怎么验 |
|---|---|---|
| 作者输入 | 固定原始 rig／动作源、生成脚本、配方与许可；可继续打开的 `.blend` | 原始源不覆盖；派生源保合同并记录实际改了哪些几何／动作。简单 rig 没有完整动画师 IK 控制器，不凭 `.blend` 扩大承诺 |
| 运行资产 | 自包含 GLB，米制 Y-up／+Z 朝前，脚底锚点，十五骨与五 clip | 真文件核 skin／clip／高度／预算；硬边拆点后按变形位置而非顶点索引比较 |
| 游戏接入 | 英雄分层消费者、兵种混合器、权威事件与实例生命周期 | 每个逻辑步收事件；真实相机看移动中出手、接触、受击、死亡与重开，不以“文件能播放”代替采用 |

**检查导出时加一个快速动作的子帧，不只对齐首末 pose。** 本例源 Bezier 挥剑与 GLB 烘焙采样在半帧处曾差约 6 cm；在可编辑派生源按整数帧线性采样后，六角色×五动作各查五个整数帧及一个半帧：整数帧容差 0.3 mm、半帧容差 5 mm，实测英雄最大约 2.61 mm、兵约 0.142 mm。这样保住原整数帧姿态并收窄源／运行插值差异；抽样不证明所有时刻相同，也不证明动作自然。需要更柔和的源曲线时，应提高采样或重定误差线后复评，别只把容差放大到检查通过。

**从已发布的同一份源和消费者重做一次，而不是另搭演示角色。** 在 [MOBA 固定 b4dff100 的资源目录](https://github.com/dbvv1/MOBA-Like/tree/b4dff1007527a2f8bfae81ca4749e90321f7bd7f/asset-pipeline/battle)取得工程后，从产品根目录、Blender 4.3.2 与 Python 3 环境运行：

```sh
blender -b --factory-startup --threads 2 --python-exit-code 1 --python asset-pipeline/battle/tools/build.py
python3 asset-pipeline/battle/tests/test_assets.py
blender -b --factory-startup --threads 2 --python-exit-code 1 --python asset-pipeline/battle/tests/check_animation.py
```

早期“只改刃长”的小样仍可用来练不变量检查：`0.75→1.05` 米只改 `WeaponBlade` 顶点，握柄／护手随 `Hand_R`，其他网格、材质、骨骼与曲线不变，源→GLB 采样点最大约 0.0032 mm；它没有证明长刀的战斗扫掠已合格。旧三动作配方与 `placeholder/run.sh` 保留在[固定小样](https://github.com/dbvv1/MOBA-Like/tree/c66f250f817b1ad7357088cba12f6ad30c83b8c8/asset-pipeline/placeholder)，不再作为当前游戏角色入口。脚本重生成会覆盖派生 Blend 的手改，持续维护的改动应回到作者配方。

<a id="character-clip-library-revision"></a>

**👀 要补一整套动作时，可比较“每体型独立 clip 库＋明确覆盖顺序”，先保已有专用动作。** World of ClaudeCraft 的源码把两个体型各 23 段动作分别制作在各自 bind rig 上，以无 mesh 的 GLB 补库；idle、walk、run 等指定移动与普攻用新库，施法、侧移等保原库，武器皮肤自己的动作优先。无 mesh 省的是重复几何，不提供跨体型兼容。它的接触表还把双持伤害数字与音效从旧 0.125 秒移至新动作接触时刻，因此不能连时序搬到本例：MOBA 仍保权威命中 tick，再核视觉接触，换动作不改伤害合同。

这里只借组织与检查机制，不采用其角色或动作文件：作者记录动作按 WoW 参照的姿态／时序制作，并明确不主张重新打关键帧即可获得独立权利；代码 MIT 也不覆盖这些媒体资产。固定源码与未验范围见[角色动作来源核查](../../../docs/collaboration/local-jobs/artifacts/B-AI-GAME-CHARACTER-REVISION-20261104/sources.md)；2026-11-04 静态核查，未运行该游戏或重建其资产，尚未升为本仓默认做法。

<a id="multiunit-animation-consumer"></a>

**共享只读资产，隔离每个单位的骨架、混合器和可变外观状态。** 当前 `world.ts` 用 `loadBattleAssets()` 取成套 GLB，以 `hero-teal/hero-rust` 创建 `createPresentation({catalog, assets, heroesOnly:true})`；小兵和建筑由 `createBattlefield` 读同一快照。两条消费者都挂到真实 Three 场景，不再让旧分类几何冒充正式兵／塔。`SkeletonUtils.clone` 后，仅在同一角色内部、骨骼对象序列与逆绑定矩阵相同的 mesh 共用 skeleton，并保各自 bindMatrix；几何和只读 clip 可以跨单位共享，骨架与 mixer 不能共享。

英雄按源材质在实例内 clone 一次，需单独改色的部件再独立 clone／释放；当前小兵保共享只读材质，若以后要单兵染色，先分离它的材质再写，不能把英雄的隔离保证套到所有实例。`resourceInventory` 按对象与底层 ArrayBuffer 去重、`assertResourceBudget` 按调用方上限拒绝意外复制；只统计传入的 roots／clips，不含未传的派生轨、完整 JS 堆或 GPU 显存。

| 调用时机 | 真实消费者负责什么 |
|---|---|
| 资产加载成功后建 world | 英雄与兵种选择各自模型／动作；失败清理已载源，成功后源由 world 持有 |
| 每个 `step` 后 `world.sync(snapshot, playerId)` | 按实体 ID 同步位置、朝向与当步事件；英雄 sync 同 tick 幂等，不能跳过中间逻辑步只收最后快照 |
| 每个绘制帧 `world.draw(seconds, alpha)` | 插值位置；运行中英雄按 `latestTime-(1-alpha)/tickRate` 采动作，避免 catch-up 后再算一次 delta；兵种的独立 mixer 按绘制 delta 推进，不把画面位置写回模拟 |
| 回放倒退／换局 | 独立英雄 view 倒退前 `reset()`；游戏 Restart 销毁旧 world、重建模拟与消费者。复活重置插值端点，不从旧尸体滑回 |
| 离场 | 先释放实例骨架／克隆材质和自有地景，再由资产持有者释放共享源；迟到的 world 也随 lifetime 回收 |

原 `loadCharacterAssets(customLoad, {signal})` 仍是独立适配器的取消接口：取消的是本次消费，迟到结果回收；成功移交后再 abort 不销毁存活共享源，也不保证 GLTFLoader 网络 I/O 中断。当前游戏改走成套 `loadBattleAssets()`，不要误以为它自动继承了该 signal 参数。

**少量英雄可先关闭旧动画球剔除，把精确范围计算放到真正拾取时。** 本例 SkinnedMesh 的 `frustumCulled=false` 避免 idle 球漏掉挥刀顶点；实际 Raycaster 派发时按当前蒙皮点求 box→保守 sphere，并先更新世界矩阵。代价是离屏角色仍可能绘制、拾取要扫顶点；大量角色或高频拾取改用另验的粗代理／完整保守界，不把这次功能修复当性能胜出。

<a id="layered-animation-consumer"></a>

**攻击和受击由真实事件驱动，动作结束不反过来决定伤害。** 原剑盾英雄采用 `death > hurt > attack > idle/walk`；远程 Veyra 的已提交释放与普通受击分层，做法见下段。每步事件按 `(tick, ordinal)` 去重，reset 清游标。`castStarted` 建前摇，`castResolved` 或 `basicAttack` 启动出手；`castCancelled` 只取消相应 cast。只有 `heroDamaged.hpDamage>0` 才播身体受击，全护盾吸收不假装身体受伤。模拟死亡、选敌、伤害与复活都不等待动画；不存在权威命中事件时，不从冷却、castSlot 或 HP 差补造。

<a id="death-contact-consumer"></a>
**修脚底穿地后，用实际动画器重采样，不只验导出文件。** 先核源 clip 的起始时间、运行时平移与末帧冻结，再用生产动画消费者测世界空间蒙皮顶点；按骨名对齐，不按节点索引。MOBA Veyra 的源 clip 从 1/30 秒起，消费者移到零；两阵营各 61 个整帧／半帧采样中，旧脚最低约 -5.19 cm，候选约 -0.013 cm，且其他四动作的 key 时间、插值和数值及实例隔离均通过。测试还须直接覆盖材质分类：法器材质无条件排除，与“队伍材质且主导骨是持物手”不是同一条件，否则当前素材会遮住判断错误。

**替换运行资源前，把修正所依赖的旧源固定到提交与逐文件摘要。** 只复制当前发布目录不够：目录后来换成修正版，重新计算偏移会接近零；若同时信任该目录的 manifest，错误基线也能自洽。将两阵营旧源、GLB 与 manifest 的五份摘要独立固定，提取时先验全批，再写独立快照；缺文件、摘要不符或现有快照损坏就停止，不覆盖原件。

本例的离线固定源已进入 Python 检查／重建与真实 Three 消费测试：先验五文件，再直接消费已验证字节；缺快照停止，不自动取回或改读可变发布目录。新检出先准备离线快照，缺原提交或快照不能继续。缺文件、等长篡改与自洽的错误 manifest 都有反例。依据：[生产消费者测试](https://github.com/dbvv1/MOBA-Like/blob/6750585/docs/verification/veyra-contact-consumer.md)、[固定源消费配方](https://github.com/dbvv1/MOBA-Like/blob/8584c77/asset-pipeline/veyra-death-contact/README.md#0-pin-the-b489ed3-baseline-before-overwriting-the-heroes-release)；源包／生产动画器 CPU 实跑，2026-11-09，未验浏览器画面。

**把接地修正接回完整制作配方，并用“原值＋修正量”赋值。** 只改最终 GLB，下一次从角色源重建便会丢掉修正；每次在当前曲线上继续加偏移，又会让重复重定向越抬越高。本例沿原 `build.py` → UAL1 `retarget.py`，从固定旧 `.blend` 读取原 death Root Y，检查31键时间和当前值，再绝对赋值为原值加接触偏移。只改 death Root Y，不动角色外根、非死亡动作或玩法位置。

使用下方固定版本的 MOBA 配方源码，并备好 `baseline-lock.json` 指定的本地旧源提交，在仓库根目录用 Blender 4.3 执行：

```sh
python asset-pipeline/veyra-death-contact/tools/baseline.py
blender -b --disable-autoexec --python-exit-code 1 --python asset-pipeline/heroes/veyra-release/tools/build.py -- --output-dir outputs/veyra-recipe-contact
blender -b --disable-autoexec --python-exit-code 1 --python asset-pipeline/heroes/veyra-release/tools/retarget.py -- --output-dir outputs/veyra-recipe-contact --death-contact
python asset-pipeline/veyra-death-contact/tests/check_contact.py --candidate-dir outputs/veyra-recipe-contact --tolerance 0.005
```

两阵营完整重导已在 Blender 4.3.2 跑通，输出含可编辑源、GLB、manifest及原动作输入／许可。相对旧GLB，JSON相同，仅 death Root Y 的55字节变化；61点／阵营通过5毫米接触门槛。再跑一次 retarget，GLB逐字节不变；不启用修正的完整重建也与原运行GLB一致。这些检查可抓到“修正只在最终文件里”和“重复加偏移”两类回退。脚本要求修正输出到 `outputs/` 子目录，不自动覆盖运行源；换运行资源仍须更新资源pin并在实际游戏机位验死亡剪影和整场可读性。当前网页未采用本轮重导产物。依据：[可重跑配方与验收入口](https://github.com/dbvv1/MOBA-Like/blob/aade37cac456d898f8ed2a3bd61303891839bc3d/asset-pipeline/veyra-death-contact/README.md#rebuild-through-the-original-heroes-recipe-blender-43)，完整 Blender 重导／重复重定向及非作者源／产物复核，2026-11-11；未新增浏览器、GPU或画面验收。

**运行端核实际下载字节，再把同一缓冲交给解析器。** 固定旧源解决修正量复算，固定运行导出解决加载了哪一版，两者不能互代。MOBA 原候选只按 manifest 选路径；现在真实 FileLoader 下载后先核两阵营已接收 GLB 的 SHA-256 与字节数，再将该缓冲交 GLTFLoader。等长坏字节和截断在解析前失败，沿原清理／旧源恢复路径处理；不能重新下载另一份字节后仍引用前一次校验。复验用 `npm test -- tests/client/death-source-loader.test.ts tests/client/veyra-contact-consumer.test.ts tests/client/veyra-canonical-consumer.test.ts`，测试驱动真实下载／解析消费者但不创建 WebGL renderer。[^veyra-download-pin]

[^veyra-download-pin]: [原试用入口的4.3配方产物接线](https://github.com/dbvv1/MOBA-Like/tree/acf3f6589d898f4d112a437d220a8a917b9b76b3/asset-pipeline/veyra-death-contact/canonical)，2026-11-11。两队实际build→retarget并重复重导后接入原完整试用入口，默认／quiet／capture与旧5.2包不动；708测试、双构建、61点／队及双路独审通过。重导字节恰与旧binary fallback一致，但相同摘要只证明内容相同，不能证明制作路径；两份合计比5.2包大34,980B，也不是体积优化。仍未合产品main／部署，实际浏览器、双方死亡画面与整场观感待验。

**出手主形不够清楚时，先换合适的成熟动作源，再决定混合政策。** Veyra 的远程即时普攻不适合继续用短剑贴身挥击；已采用植物 focus 与 CC0 UAL1 Standard 的 `Spell_Simple_Enter/Shoot/Exit`，按准备、释放、收回重采样到原十五骨骼的八个上身骨，根与腿仍归移动。先比静止姿势、轴与实际空间侧：本例源 `hand_l` 和目标 `Hand_R` 都在正 X，照左右后缀配对会映错手。改作者配方与 Blend，再导出运行 GLB；检查旧四动作、骨架与绑定、子帧和脚底，不把同骨名当兼容证明。

**已提交短释放期间保主手臂，普通受击只做低权重躯干叠加；真实控制和死亡仍优先。** Veyra 使用 `recoilLayer:'torso-additive'`，从原 hurt 躯干轨相对 idle 参考姿势求增量；短释放期间压低这层权重，避免连续普通伤害反复抹掉发起姿势；短释放结束后恢复原受击覆盖策略。Morrow 的新法器动作也须接这条消费策略：只改攻击源而保留整上身 hurt 覆盖，实战仍会吞掉前指释放。原完整试用已让两队 Morrow 复用该策略，默认与 quiet 保原；双队真实 GLB 验证手臂局部旋转保留、躯干确实反冲，不把局部旋转相同说成世界空间手部或画面不变。[^morrow-recoil]

真实 cast 等 resolve 才释放；即时普攻从真实提交开始，没有视觉伪造的伤害前准备。若多逻辑步跨过主姿势，只在当前动作原生命周期内、第一次实际 draw 时补呈现一次；取消、控制、死亡或过期即丢弃，sync 不算已画，也不积压历史动作。正常 1／3 tick 采样与连续受击反例都要核，不能只针对低帧率调时长。

[^morrow-recoil]: [Morrow 原消费者接线及真实源回归](https://github.com/dbvv1/MOBA-Like/commit/25044115c335763b8670f52c40935a80072af395)，2026-11-11；`npx vitest run tests/client/morrow-ranged-source.test.ts tests/client/death-source-loader.test.ts` 可复验实际加载、映射和动画层。CPU／独立代码审查通过，未验游戏画面、手感或换默认。

实现从[正式源与重采样配方](https://github.com/dbvv1/MOBA-Like/tree/9311f43e1b396827bf27caebc8ab715f5cb2cc84/asset-pipeline/heroes/veyra-release)及[同版 motion／adapter](https://github.com/dbvv1/MOBA-Like/tree/9311f43e1b396827bf27caebc8ab715f5cb2cc84/asset-pipeline/presentation)开始。实际正常视距的伸臂已越出躯干、武器身份更符合远程释放，但兵群与血条仍遮挡手部；这项有限采用没有证明拥挤战斗已清楚。来源：[Quaternius UAL1 官方免费 Standard](https://quaternius.itch.io/universal-animation-library)，原件／许可／哈希随配方保存；固定消费者及正常画面核实于 2026-10-26，2026-10-27 合入。

**移动中的英雄优先分上下身责任；小兵先保武器动作和实际出手一致。** 英雄源轨先把首键归零，避免把导出前导帧算进循环；英雄八个上身骨、七个下身骨拆轨：腿与外根位移由移动／快照负责，受击默认只覆盖上身；源和派生轨只读缓存、mixer/action 逐角色独立。小兵在 `basicAttack` 后播放本兵种全身 `attack`，再回 `idle/walk`，仍不等于英雄分层或 hurt 消费。英雄观察 `alive→dead` 播 death、结束后再保留一秒尸体；初见已死不补播，复活清旧姿态。

验收沿真实普攻造成死亡，再让模拟自然复活，不只手工翻转 `alive`：原 19 GLB 整合消费者已核 Veyra／Morrow从致命接触、尸体隐藏到重新可见，复活后不残留 death，表现不改模拟 hash，仍未验画面。[^hero-natural-respawn]

[^hero-natural-respawn]: [原整合消费者与两英雄回归](https://github.com/dbvv1/MOBA-Like/commit/01a18901efef9bd2c6d87a1d27c92975affdbe91)，核实 2026-11-12；逐帧消费真实模拟与资源；外部贴图加载用替身，GLB 内嵌 PNG 实际解码，GPU提交／像素未验。728项、两构建及非作者聚焦8项通过；产品 main 与网站未变。

小兵死亡会在同逻辑步从模拟集合删除，不能靠下一张快照里的 `alive=false` 接动画：[正式消费者](https://github.com/dbvv1/MOBA-Like/blob/c45c2eb6e9326438753aec8ae74befd54ae13eca/src/render/battlefield.ts)改读 cleanup 在真实死亡移除前发出的 `minionDied`，只给已见存活实例播放原约 1.03 秒 death 与 0.15 秒尾停，立即退出选取和血条，再释放独立 mixer／骨架；不推迟模拟死亡、奖励或碰撞，也不把一般缺实体猜成死亡。每个 fixed step 都消费事件，长帧不能只取最后一批；后台无 draw 时尾段暂停，终局仍可收完，重开立即清理。真实正常群战录像支持“不当帧抹掉”的窄连续性增量，但倒下被英雄、活兵和血条遮挡，死亡辨识仍弱；死亡尾段接入不等于达到战斗品质参照。

**源动作改时长，消费者的结束条件也要读同一份 clip。** FPS 的已接收刚性角色源包能重建、能加载，但旧消费者把 fire／hit 窗口另写成 120／180 ms；仅将实际 GLB 的时间输入改为 240 ms，动作仍在旧时刻被截断。沿原消费者改为读取已加载 clip 的 duration，并拒绝无效／重复 clip 后，真实 Three 加载器采样跟随新时长；非时间 buffer 字节、另一个角色实例与源对象保持不变。动作仍从真实事件年龄采样，不能让视觉时长改写伤害或射击间隔。

改源还须更新批准的产物身份，并核上游事件保留期：本例 Feedback 只留 700 ms，240 ms 二改在范围内；超出该保留期的 hit／death 在启用前拒收，须先改完整事件生命周期才能支持更长动作。此为来源二改与 CPU 消费者验证，正式 GLB 未替换，未新增浏览器、引擎或作品采用证据。来源：[固定源包与动作合同](https://github.com/dbvv1/FPS-Like/tree/b198df62a56f4c520716fbc9cb4afac47dd62213/asset-pipeline/content-set)、[旧消费者](https://github.com/dbvv1/FPS-Like/blob/a0c8d52b952f04195c9ae31dca0af092c2418764/src/render/content-set-assets.ts)、[已修正候选与实源回归](https://github.com/dbvv1/FPS-Like/commit/02d5328cc86deafbc5e789dfb4f76e50efbb914f)；二改核实 2026-10-28 UTC。

**二改“受击仍要走路”时先改掩码，不先重画 GLB。** 默认 `hurtRegion:'upper'` 复用同一 hurt 源的上身轨；用 `motionOptions: {hurtRegion:'full', strike:.3, recovery:17/30}` 可比较旧全身反应或调整视觉出手，实际 resolve／命中时刻不变。活跃 attack/hurt 混合时按变形顶点求本地最低点，只向上补内部 Root，外根仍由模拟独占；这是局部平地接触修正，不是坡地足 IK，开销随角色与顶点数增长。

需要更细的源／分层修改，可复跑[同源实验](../../../experiments/character-animation/README.md)：旧 profile 的视觉接触 `.6s→.35s`、恢复仍 `17/30s`，分段采同一挥击；取消冻结出层采样后淡回移动。另一次倒下 `.8s→1.2s`、尾部保持 `.2s` 保其余四动作；混合穿地约 9.8 mm 的反例促成内部 Root 校正，两版本／四起点 60 Hz 检查达到本例 1 mm 容差。实验的 16 项 Three／GLB、5 项 Blender 检查与复用的 4 项预览检查仍是对应旧样本证据，不能拿来免验当前重塑人物或推广为任意重定向。

**验收从源继续走到实际主循环。** 在 Node ≥22.12、可用 WebGL2 浏览器的环境，从当前固定产品根目录执行 `npm ci`、`npm --prefix asset-pipeline/presentation ci`，随后 `npm test`、`npm --prefix asset-pipeline/presentation test` 和 `npm run smoke`；用 `npm run dev` 实际移动、施法、受击、死亡与 Restart，并在[可玩站](https://dbvv1-moba-like.pretty-llama-9945.chatgpt.site)观察当前采用结果。模拟为 30 Hz，主循环每步同步、每帧绘制；后台暂停本地对局并清积累，终局只让有限视觉尾段结束，不补造模拟取消或命中。Node 数值检查用于克隆／释放、取消、bounds、事件与混合差量；软件 WebGL 真帧和正常输入交战已采用，但不能代替自然步态、滑步、连续打击感和硬件 GPU 成本评估。

**何时换来源或收窄：** 需要手指握持、近景表演、全身重心参与或不兼容体型，而有限程序改源仍不能达到目标相机要求时，优先完整合格动作供给；别叠更复杂控制器掩盖素材缺口。本文当前实证是 Three 网页消费者，原生 Unity／Unreal 与生成服务未运行；整体战斗仍未达到 LoL 参照品质。软件检查通过与历史页面崩溃／旧版 GPU exit 9 的范围见 [3D 同次采用](3d.md#moba-battle-supply)，不据一次通过推断全设备稳定。

**依据与范围：** [本仓原创 CC0 源／实际消费者与二改] MOBA [b4dff100 资源源与验证](https://github.com/dbvv1/MOBA-Like/tree/b4dff1007527a2f8bfae81ca4749e90321f7bd7f/asset-pipeline/battle)、[同版英雄表现](https://github.com/dbvv1/MOBA-Like/tree/b4dff1007527a2f8bfae81ca4749e90321f7bd7f/asset-pipeline/presentation)、[主循环接线](https://github.com/dbvv1/MOBA-Like/blob/b4dff1007527a2f8bfae81ca4749e90321f7bd7f/src/render/world.ts)，2026-10-26 UTC；[旧样本实际范围与固定来源] [WP4 同例](../../../docs/research/2026-10-14-game-wp4-animation.md#程序化占位角色源与运行资产的实测差别)，保留原源→GLB、刃长、分层与反应动作实验入口。当前角色原始 rig 与派生资源按各自 CC0 文件，包内来源／哈希集中于产品，不将第三方来源既有 403 或未取得角色写成已解决。

### 蒙皮姿态变化后的剔除边界

FPS [独立消费者候选](https://github.com/dbvv1/FPS-Like/commit/770f60464e397336794f1f109f0b3e77c1da96b5)每次构造、播放、更新和停止后，先刷新父容器世界变换，再计算实例 SkinnedMesh 的包围盒和球，不修改共享 geometry 的静态包围体。CPU 视锥反例验证姿态从屏外移入、父容器移动、重播和停止；固定原始 GLB 173 帧、642868 个顶点均在边界内。每次刷新有两遍顶点计算，尚未做运行时性能测量。候选未接 View，也未验 GPU 剔除、纹理或完整动作与枪械接触，不能作为画面通过。


### 换弹动作跟模拟快照，而不是渲染帧计时

FPS [换弹快照适配候选](https://github.com/dbvv1/FPS-Like/commit/2e770621a6764bae43d68c1e4f33d28105dd0cf0)把真实 GameState 的换弹起止时间映射到既有单手／双手源片段的绝对相位。重复快照不推进动作，回退重新采样；切枪取消、完成或失效状态恢复静止姿态，不写模拟状态。真实 Game 的步进与 Three 蒙皮验证了换弹和取消，死亡／终局等使用复制快照，不冒充整局证据。

这个切片解决的是动作时钟和复位，不是完整角色：只具备两条已核源动作，换弹之外的静止姿态不能作为可玩表现方案。候选未注册到 View，默认和网站不变；下一步接可选场景消费者并补齐动作与枪械接触，再验浏览器、同机位图与非作者判断，不能用 CPU 对照替代画面验收。


<a id="native-ranged-first"></a>
### 没有完整动作包时，先消费角色原生动作

**目标**：没有美术也能先完成一个可采样的瞄准→开火→换弹候选，而不是因为另一个包清单未知就全部等待。

**做法**：先解析已固定原角色 GLB 的 animation 列表；同一 GLTFLoader 返回的 scene 与 animations 配套使用。FPS 的 Knight 自带 `2H_Ranged_Aiming`、`2H_Ranged_Shoot`、`2H_Ranged_Reload`；显式把 `nativeAnimations: target.animations` 传给既有蒙皮消费者，按绝对相位 `sample('native-fire-two-hand', 0.25)`，不重定向、不改源曲线。文件来源依固定 hash 加载合同保证，绑定检查本身不能识别动画来源。仍沿用旧 reload 输入，不是另一套独立消费者。

**失败反例**：另一个免费包的 CombatRanged 清单未取回，并不证明当前角色缺开火/换弹。反方向也不能夸大：只有这些身体动作和手部挂点，不能声称枪、弹匣接触及角色风格已完成；先保默认，画面与过渡另验，不用新 IK 掩盖供给缺口。

**直接运行**：在固定 FPS 候选运行 `npm run check:kaykit -- <fixed-sample-directory>`，随后 `npm test`、`npm run build`。真实源三动作274相位样本与独立mixer最大矩阵差0，含倒回和重启；另验原生play/update与旧reload互切、stop恢复。CPU不能代替观看，也不增加内容覆盖。

案例脚注：[FPS afb6fec](https://github.com/dbvv1/FPS-Like/commit/afb6fec462dacfb5854cd6e1b387bbfd77e1d72e)，[可运行用法及缺口](https://github.com/dbvv1/FPS-Like/blob/afb6fec462dacfb5854cd6e1b387bbfd77e1d72e/docs/native-ranged-candidate.md)。


### 原生动作跟已接受的开火事实，不跟按键猜测

**目标**：把已选的瞄准/开火/换弹源动作变成可重复的战斗快照呈现；暂停与倒回不靠本地墙钟补帧。

**做法**：显式调用 `syncKayKitNativeAction(character, state, actorId)`，取真实 `state.shots` 与该武器 `lastShot`，用源clip时长归一绝对相位。换弹优先；固定Knight的静止瞄准持源末帧，开火从源片段8/30秒起以原速播放剩余0.8秒，不重复举枪前摇；移动/蹲下/交互/死亡/手枪/结算恢复rest，不假装已有跑射动画。临时移动结束若仍在旧shot有效窗，恢复当前相位而非永久取消。调用者须处理朝向、装备与View，本单元没有代做IK。

**接受开火之后，实际切枪还要取消那次表现。** 用“按了开火”播放会把空弹、冷却与非法目标也画成开火；只看 `lastShot` 又会在切走／切回时复活旧动作。让规则层在接受射击时留下只读表现事实，在实际换武器时作废该角色先前射击的动作资格；命中结果、弹药和声音历史保留，同武器切换的空操作不取消。渲染器读当前快照，不靠“上一帧看见切枪”猜历史，这样同一帧间的两次切换也能正确处理。互斥动作也读同一选择器：FPS静止开火已认取消，前跑分支却仍查保留的旧shot，切枪切回后误退rest；统一判断后，取消恢复前跑，新接受射击仍排除尚无来源的跑射。

第一人称后坐和枪口闪光也须过滤已取消射击，不能只修第三人称角色；但自动连射仍累加每次有效冲量，不能直接改成只读最新一发。程序枪和RX24共用的武器姿态应保持同一规则。[^rifle-view-consumer]

**失败反例**：步枪冷却6tick短于切枪锁12tick，可以用冷却终点排除部分旧事件；手枪冷却15tick会被切枪的 `Math.max` 原样保留，同一等式失效。FPS 现以 `Shot.weaponActionActive` 的接受／取消事实供既有角色 View 与 Knight 共用选择器，Knight 仍只接步枪动作。旧固定快照缺该字段时，只保已证实的短冷却步枪兼容判断，旧手枪快照不补猜开火；原命令带重新模拟则会生成新事实。真实 Game→View→原 GLB 已核切回、同tick双切和后续新射击，绘制用 CPU 替身，不能据此宣称握枪或屏幕过渡合格。

[^rifle-view-consumer]: [武器动作取消及实际 View 回归](https://github.com/dbvv1/FPS-Like/commit/50be6e983a48729e0e9b7e3f0aba1b0f24891a70)，2026-11-11；在该固定候选运行 `node --import tsx --test tests/shot-action.test.ts tests/content-set.test.ts`，可复验真实 Game、原 GLB 和 View 消费。后继[前跑消费修复](https://github.com/dbvv1/FPS-Like/commit/ab98193569657a97a902927a92f4ce8d28bcb172)补同tick切枪取消、重复暂停及新射击，492项测试、构建、固定GLB消费者与独审通过；未验浏览器，Knight／RX24装配仍未接生产View。11-12沿原候选补[第一人称取消消费](https://github.com/dbvv1/FPS-Like/commit/79f7ef4e11c02eab5ca0926727205edad61182b7)：真实Game的手枪切回与步枪取消后连射均先复现失败，修后494项、构建及独审通过。影响原1v1程序枪／RX24／Canvas，当前默认训练与movement独立消费者不变；未新增画面或覆盖验收。

**选动作窗口也要核源姿态**：原实现把瞄准固定在0相位，实源手槽距1.007m；末帧约0.568m，与Shoot的8/30秒处41根骨世界矩阵误差小于1e-6。源clip完整播放正确，不代表该起点适合每次射击。只对这套固定源跳过已证实的举枪段，保原速度；不要把0.25当其他动画的通用裁切值，也不能据骨矩阵接近声称握枪或视觉过渡通过。

**直接运行**：`npm test` 与 `npm run check:kaykit -- <fixed-sample-directory>`；后者核持枪姿态窗口连接及实际Game的开火→换弹→切枪，重复快照不改姿态和模拟hash。未接生产View、未跑浏览器，也未提高内容覆盖。

案例脚注：[FPS固定源窗口修正](https://github.com/dbvv1/FPS-Like/commit/100d104e98ac41d364374bdc4907b9dd6a8a787b)，2026-11-10；457测试、构建、真实GLB检查通过，独立41骨连接误差4.33e-7。

### 动作名和手部挂点不等于配套枪械

**目标**：在投入角色场景接线前，知道已有源是否真的提供武器和独立弹匣，而不把“换弹clip播放正常”误作完整内容。

**做法**：锁定GLB hash，检查全部node→mesh/skin/material及父链，再采样手骨与挂点世界矩阵。固定Knight的15个网格节点是剑、盾及身体装备；固定Med_CombatRanged没有网格。它们有手部挂点和原生射击动作，但本轮未识别出枪/弹匣几何。缺物件时接触距离必须记null和原因，不记0；挂点只是后续组合输入，不是通过。先复用项目已验来源的独立枪/弹匣，去掉第一人称手臂后再定持枪合同，不必重找整个人。

**失败反例**：把`handslot.r`当枪，或把骨点到AABB的距离当掌面接触。前者没有被握物件，后者不能排除手掌穿插、朝向错误或错误的装卸过程。GLTFLoader还会规范化带点节点名；应核其保存的原名映射，不吞掉缺节点错误。

**身体动作可用后，按角色用途显式选装备，不直接显示源包全部网格。** 固定 Knight 默认同时显示三把剑、四面盾和身体；步枪候选沿原生动作消费者隐藏这七件，保六个身体网格、头盔和披风的源可见性。只改实例，不删骨、不改共享源；退出步枪语义或 `stop()` 恢复每件原状态，原本隐藏的披风也不能被打开。具名节点缺失、重复或不是 Mesh 时拒收，不能把未知资产当同一身体。实际瞄准→射击→换弹→切枪快照已验证选择与恢复，但没有接 View、装配 RX24 或解决地面适配；源人物比例也不能仅凭碰撞胶囊反推缩放。

此身体准备可沿 `npm run check:kaykit -- <fixed-sample-directory>` 复验；固定源 274 个原生采样、实例隔离与缺网格反例通过，动作矩阵不变。[实际消费者与适用范围](https://github.com/dbvv1/FPS-Like/commit/e69f32721969a41a47de90a988974140822a37f1)，2026-11-11，CPU 与非作者代码审查；未验画面，不计完整角色采用。

**可直接用**：固定案例下运行 `node --import tsx tools/check-kaykit-contact.ts "$FIXED_KAYKIT_SAMPLE" > contact.json`。目录放已取得的`Knight.glb`与`Med_CombatRanged.glb`；缺文件/hash错误/缺关键节点会失败，不联网补源。工具输出完整库存和三动作各五个相位；两遍输出一致，独立复算一个真实手位差0。单位按glTF声明，实际人体比例、纹理解码、握持画面尚未验，不能增加覆盖。[经验]

案例脚注：[固定源诊断与结果](https://github.com/dbvv1/FPS-Like/tree/2e6559f9d8f4bfcd1e9f6c34f8d3c386128bd69f/asset-pipeline/kaykit-contact)，2026-11-10，专项3项与typecheck通过。

### 复用已有枪械：先分离，再定骨挂接

**目标**：已有第一人称枪械可给第三人称角色使用，不重新搜包，也不把玩家手臂一并挂到角色手上。

**做法**：从固定GLB按节点身份保留枪体、独立弹匣/枪栓和原挂点，排除手臂子树；保留根坐标、材质和量化声明，用真实GLTFLoader重新加载并逐点对照源。挂点的角色随数据保留：本例`grip`虽标`support-palm-contact`，实际是换弹抓匣目标，不是常态支撑掌或主手握把；第一人称camera restMount不用于骨挂接。几何复用之后仍需定角色尺寸/主手变换和瞄准、开火、换弹同框验收。

**失败反例**：CLI允许源、GLB输出、manifest共用路径，命令可成功却覆盖原素材或把JSON写成GLB。先拒绝路径别名与目录目标，再验证临时产物，处理普通发布失败时恢复已有文件；不把两次rename描述成崩溃原子事务。

**三种语义分别消费**：`anchors.json`从真实`weaponParts`派生主掌、常态支撑掌和换弹抓匣点，并与固定GLB核对。常态两掌距0.270780m，主掌到抓匣目标0.186926m，不能混作同一个握持距离。GLB抓匣点有四位小数舍入，保留双值和误差；掌面朝向、Knight绑定及接触容差仍为null。骨槽原点不是掌面，先标定再匹配，不靠放大枪械抹平差距。

**变形手套用真实表面点，不用固定骨偏移代替。** 在选定姿态记录实际三角形及重心坐标，后续每帧重新计算其蒙皮顶点；顶点混合手、腕和前臂权重时，固定手骨偏移会离开表面。再比较角色两接触点与枪械两锚的距离：刚体变换不能消除间距差。固定Knight手槽最近的表面候选相距0.562282m，对RX24的0.270780m，主手对齐后支撑点至少差0.291502m；固定骨偏移在三动作15姿态中另有最大0.017840m漂移。这里只否决这组选点，不代表已经识别真正掌面或所有配对不可行。

复算命令：`node --import tsx tools/check-kaykit-rx24-contact.ts <fixed-sample-directory>`，目录放已固定的`Knight.glb`与`Med_CombatRanged.glb`；先验hash，缺源或坏源失败，不联网补源。独立逐顶点蒙皮、两点刚体拟合和15姿态复算一致；15姿态只是数值采样，不能当握持图。依据：[表面候选、配方与明确拒收范围](https://github.com/dbvv1/FPS-Like/blob/aea766602680f310d48aff72094d312b36d8e3a9/asset-pipeline/kaykit-rx24/README.md#knight-接触拟合拒绝手槽最近表面方案)，固定源CPU实跑，2026-11-11。

**先用真实蒙皮几何做制作图，再决定握点。** 没有游戏拍摄槽时，可从原消费者导出当前姿态的蒙皮顶点，用 Blender CPU 看前／侧／上近景，保源尺度；这种粘土图只核几何，不替代游戏光照与同机位验收。先定主手掌腔、枪柄向下、枪背向上的完整接触框，再核枪轴和枪托间隙；左掌目标需在原肩肘腕骨长可达范围内，先离线试作，不直接新增运行时 IK。

失败反例：把最近手槽的表面点作为掌面，再按两手向量刚体对齐，侧图出现枪托进入前臂、顶图左拳到了枪口而非前护木。两点能确定位置／轴向，不能定义握柄朝向或证明拳套包住枪柄；不靠整体放大枪或拉长手臂掩盖。可直接打开[制作源与四张视图](https://github.com/dbvv1/FPS-Like/tree/0e12d631047606cb46cea96f2fcd6556d3d8b718/asset-pipeline/kaykit-rx24/grip-study)的 `knight-rx24-study.blend`，按随附步骤试主手框、左臂可达性及瞄准／开火／换弹接触。源是静态蒙皮采样，不是可复用动画绑定。该候选经非作者看图拒收，未接游戏 View、未增加覆盖。依据：固定源 Three 消费者与 Blender 4.3.2 CPU 制作、非作者几何审查，2026-11-12。

**直接使用**：FPS仓库`asset-pipeline/kaykit-rx24/weapon-only.glb`可由GLTFLoader载入；重建用`node --import tsx asset-pipeline/kaykit-rx24/extract.ts --src assets/content-set/fp-arms-rx24.glb --out asset-pipeline/kaykit-rx24/weapon-only.glb --manifest asset-pipeline/kaykit-rx24/manifest.json`。

案例脚注：[RX24配方与静态产物](https://github.com/dbvv1/FPS-Like/tree/841386e0f584b0989106c369831f0ba3efcbe17e/asset-pipeline/kaykit-rx24)，2026-11-10：1958三角、5874顶点，非作者根空间逐点误差0；仅CPU资产验收，未入View、未验握持或画面，不增加内容覆盖。

三锚数据已随[固定配方](https://github.com/dbvv1/FPS-Like/tree/f5e99a5a052d601c8f91ff99332fcdcb261912ea/asset-pipeline/kaykit-rx24)接收。需要重算时运行 `node --import tsx asset-pipeline/kaykit-rx24/anchors.ts --src assets/content-set/fp-arms-rx24.glb`，stdout仅在验证成功后输出JSON；先输出临时文件、退出0后替换，勿直接重定向覆盖已有数据。Node24复验465项与构建通过、独立复算通过；仍非游戏握持或画面验收。

### 双手握持：先随动作释放，再做有限接触修正

**目标**：保持整身动作的挥砍、施法与平衡语义，同时让需要双手握持的区间真正贴住握把；不把支撑手永久钉死。

**做法**：先播放身体／肩臂动作，主手挂接武器；将支撑掌投影到武器握柄轴并限制在可握区间，再按掌到目标的距离平滑混合附着权重。先对齐掌方向，再求肩肘腕的可达目标；动作主动离开握柄时迅速释放，并限制每帧拉动距离。地面接触修正另限定腕／肩转角，不能用无限抬臂补穿地。Evensong 的 `dressCantor` 实作了握柄轴投影、距离权重、`leftArm.align` 后 `reach`；`rideFloor` 限制最多四轮局部修正。这是源码机制观察，不是三案已经采用或验过画面。

**失败反例**：全程强锁左手会破坏单手突刺／施法；只拟合两个掌点不能确定握柄朝向；把源码按角色尺度归一化的剑柄阈值照搬为步枪米制阈值会错误吸附。先用本作固定源离线核主手框、左臂可达性及释放区间，再考虑接运行时，不据此启动一套新 IK 框架。

**可用命令**：`curl -fL https://evensong-phi.vercel.app/src/chars/wardrobe.js -o wardrobe.js && rg -n 'gripLo|leftOn|leftPull|leftArm.align|leftArm.reach' wardrobe.js`；地面修正可对 `src/chars/boss.js` 搜索 `rideFloor`。命令只取得公开源码供阅读，不授予再分发许可；原模型／动画许可须另核，不复制资产或整段实现。

依据：[握持源码](https://evensong-phi.vercel.app/src/chars/wardrobe.js)和[动作消费者](https://evensong-phi.vercel.app/src/chars/boss.js)，2026-11-12 实际读取，响应 SHA256 分别 `1b02308099bea882dc7b9f242a03838b2b865068c182a7f46c28c227b4ccce9a`、`3ed805b180484d5df76909c05383eb93252078c07a1c34d94403e89461f2cea1`。作者制作过程与运行画面未由此次源码读取核实，不推断全 AI 生成动画。

<a id="rocketbox-slotted-nla-ik"></a>

### Blender 4.5 带槽动捕烘焙与 `Bip01` 跨动作运行时对齐实证

**使用 Blender 4.5 批处理 `.max.fbx` 光学动捕＋运行时手臂 IK 时，仅凭“导出 12 条动画名齐全”或“骨长匹配”远远不够；第 9 批《雪线回波》实机迭代证实四个直接决定人物是否变形的关键契约：**[本端实测，2026-11-26]

1. **Blender 4.5 Action Slots 与 NLA 静音陷阱**：Blender 4.5 导入 FBX 会生成**带槽动作（`action.slots`）**，剥离根位移须遍历 `strip.channelbag(slot).fcurves` 并赋 `strip.action_slot`；导出 GLB 的 `export_animation_mode="NLA_TRACKS"` **不可把 `strip.mute` 设为 `True`**，否则所有轨道都按静默栈烘焙成全片段 `242` 通道 `0` 旋转方差的静帧 T-pose。导出后立即用二进制读数脚本核对活动旋转通道数（例如本批解静音后 `walk` 相对首帧波动 `>0.02` 恢复到 `44` 通道、全区间共 `54` 条活动旋转通道、`sprint` 相对首帧 `53` 通道），不跳过直接进游戏猜。
2. **Three.js `crossFadeTo` 与蹲姿时间锚点**：`AnimationMixer` 中调用 `activeAction.crossFadeTo(next, fade, false)` 前必须对 `next` 调用 `.play()`，否则新状态不会参与混合。对站→蹲过渡慢的长动捕（本批 `crouch_in` 全长 `4.50 s`、末端 `Bip01 L Calf` 才达 `115.3°` 屈膝）可直接令 `activeAction.setEffectiveTimeScale(0)` 并把 `time = duration * crouch` 与角色控制器蹲伏度 `1:1` 同步，避免半拍卡在站立态。
3. **每帧股骨归正与世界坐标轴逆父链旋转**：不同光学动捕 `.max.fbx` 常带不同初始根朝向，且 3ds Max `Bip01` 局部骨轴旋转了 `90°`（直接乘局部欧拉俯仰会让上半身侧歪或头顶朝下）。每帧先计算 `hipR - hipL` 在角色根空间的前向 `cross(UP, hipVec)` 将模型归正朝 `-Z`，再把世界空间右向量与 `UP` 用 `parent.getWorldQuaternion().invert()` 映入父骨局部轴并通过 `bone.quaternion.premultiply(...)` 叠加俯仰与转向。
4. **双骨手臂 IK 矩阵同步与动态脚踝接地**：`UpperArm` 转动后必须立刻 `updateMatrixWorld(true)` 再求 `Forearm`，且枪械装配须先 `camera.updateMatrixWorld(true)` 再驱动 `hands()`；运行时在 `mixer.update` 之后取左右脚踝最低世界高度纠偏骨盆 Y。第 9 批 RTX 5070 实测站姿双脚 `-0.014 m`、动捕深蹲双脚 `[0.024, 0.027] m`，近景双腕握枪误差压到 `[0.029 m, 0.000 m]`（[第 9 批复盘](../../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)）。
5. **⛔ 视觉反例：空手平民动捕＋双骨手腕 IK ≠ 战术持枪动作**：上述工程数值全绿下，真人对照仍判定第 9 批人物姿态劣于旧版——空手步态导致立正僵直、左肘外撇、宽腿平民深蹲，手腕 IK 把枪身压进胸口且不驱动肩胛与指掌抓握。持枪角色必须选用成套**专用持枪战术动作源**（含持枪戒备/移动/蹲姿瞄准/换弹），禁止用空手生活动捕硬改 IK 冒充战术 3C。

<a id="ik-hand-gun-bladed-stance"></a>

### 持枪角色：先定武器姿态，再验接触、脚底和视角切换

**🧪 独立验收三个问题：手贴没贴住、身体姿势对不对、镜头里有没有多出一套手。** 适用于仍以肩窝和持枪接触控制武器的步枪角色。挡住视线的手指、埋进地面的腿，都不能靠更小的 IK 误差抵消。

1. **先定整身，再解双手。** 先采样身体动作并叠加瞄准偏转，保留能让支撑手够到前护木的侧身肩角。再用肩窝、瞄准方向和后坐状态确定唯一的武器世界变换，从枪上的左右握点分别解手臂。不要在解完手臂之后再转动它们的父骨。换弹等主动松手阶段由动作控制释放和重抓。
2. **在最后一层动画之后量接触。** 同一坐标空间里分别比掌面到握点的距离、掌面相对握把的旋转；若用 Three.js `Quaternion.angleTo`，两边先归一化，比较预期的掌面朝向而不是裸手骨的轴。两个掌点都恰好贴合时，绕两点连线转动仍可保持位置误差为零；另看离轴的指根或掌边，才能发现握把被手拧穿。蹲姿先要屈膝；落脚期按脚下地面和实际蒙皮鞋底量穿入或悬空，别把脚踝骨离地高度当作鞋底误差。
3. **验切换过程，不只验切完的帧。** 用游戏实际渲染相机，在走动、开镜、换弹中切 1P／3P，回看切换前后的连续画面。第三人称只能看到全身持枪模型，第一人称不能叠上第三人称的手；光学瞄点居中之后还要看手指是否遮挡视窗。先做正、侧与握持近景定位，再回看片段，判断手掌接触是否在动作里保持、松开和重抓。

**失败反例**：第 11 批的后背远景放过了默认握姿错误和双套手臂重叠；第 12 批首轮增加蹲姿检查后，又发现小腿埋入地面。修正屈膝和接地后，通过的是同机截图及姿态采样，不是用户复玩或持续动作接触验证。

依据：[《雪线回波》第 12 批局部实测与复核范围](../../../docs/collaboration/demo-trial-20261117.md#twelfth-batch-aaa-gates)（本端实测，单批次）；[Three.js r187 固定源码：旋转夹角](https://github.com/mrdoob/three.js/blob/7e89746a687bb88271253698fa108b1dd59825d0/src/math/Quaternion.js#L506-L516)（一手，核实 2026-11-27）。两点绕轴反例经离线几何复算；鞋底取样和切换录像检查是下一轮验法，未在该批证实。

<a id="batch13-rig-deadblend-1p-mag"></a>

### 手部与换弹：先分清蒙皮、过渡还是道具挂接

**🧪 一次只关一层，先找哪一层会让手或脚跑掉。** 先用无混合的原动作核蒙皮，再看动作切换，最后看手与道具的接触。三层分别通过后，再看玩家视角的连续动作。

1. **静止也断腕：先验资产。** 在改绑定姿态或切网格前留一份腕口和腋下的原始分区，用 Blender 对照原模型与导出的 GLB。指骨有下一解剖关节就以两关节定轴；末端没有可信下一关节时，用已标定关节朝向，不取导入尾骨的长度。复查掌部顶点仍随手、腋下仍随躯干，并在屈指和抬臂代表姿态看有无尖刺；顶点计数只能辅助诊断。
2. **只有切动作时跳：先对齐采样，再调过渡。** Dead Blending 外推离开时的姿态，再向新动作混合。速度用同一坐标系下两次有效采样的实际间隔；重生、传送、重新绑骨等不连续点清空历史，不拿跨断点差值当速度。按本角色正常动作的速度范围设限，保存动作源、混合输出与落脚相位；若速度没尖峰却仍跳，检查相对旋转的混合方向是否在接近半圈时翻转，不靠持续加重限速掩盖它。
3. **手对而道具悬空：核最终掌面和换父节点的那一帧。** 掌面与道具握点按各自实际比例标定。在手的 IK 和世界矩阵更新后，用掌窝位置和朝向解道具变换，补偿道具枢轴，再换到目标父节点空间。释放、抓取、插回分别看接触点和朝向；在同一采样时刻比较换父前后的世界位置与旋转，区分换父跳变和手本来就在移动。非均匀缩放留给渲染网格，不放在换挂点的祖先链里；点能对上，不代表整个握持坐标框没有歪斜。

**失败反例**：第 13 批原来用静置手的位置和导入尾骨预卷手指，改绑定后手掌顶点跑到了腋下；同批换弹曾出现手和弹匣各自运动却不贴合。修复记录包含连续动作采样与独立截图评审，未证明其他骨架能沿用这组偏移，也未验正常入口整局。

依据：[《雪线回波》第 13 批](../../../docs/collaboration/demo-trial-20261117.md#thirteenth-batch-aaa-pass)（本端实测，单批次）；[Daniel Holden 的 Dead Blending](https://theorangeduck.com/page/dead-blending)及 [Three.js r187 固定源码：换父节点的缩放限制](https://github.com/mrdoob/three.js/blob/7e89746a687bb88271253698fa108b1dd59825d0/src/core/Object3D.js#L881-L895)（一手，核实 2026-11-27）。相对混合翻向和换父缩放是迁移排查项，不是该批已观测缺陷。

<a id="rig-space-additive-and-1p-ik"></a>

### 1P 专业武器手部绑定、视口构图与 3P 有符号俯仰／Rig-Space 增量契约

**参考商业 3A FPS（Infinity Ward *MW*、UE5 [Lyra](https://dev.epicgames.com/documentation/en-us/unreal-engine/lyra-sample-game-in-unreal-engine) / Game Animation Sample）与开源高精度实作 [`FP_FRAMING.md`](https://github.com/cktang88/3d-fps/blob/130ac2a5c856401ec36e7d35afcfefe40c5801f4/docs/FP_FRAMING.md) 的一手契约，结合本端失败教训，1P/3P 持枪动画须守住以下通用约束（详拆见[商业 3A FPS 架构研究](../../../docs/research/2026-11-27-aaa-fps-architecture-and-judge-teardown.md)）：**[一手源码／文档＋本端失败实证，2026-11-27]

1. **独立视模、分件武器，离线逐姿态查接触。** 写实近景采用独立手臂网格，不带胸腔或躯干；弹匣、枪机与拉机柄可单独运动。按实际资产比例标定握点，用独立视模相机保腰射视线；换弹时能看清手和弹匣，不让袖口挡中心。辅手可用两骨 IK 和前臂扭转骨随护木或弹匣；在 Blender 用 BVH 分查基础握姿与各握把变体，再回看正常入口走动中的开火、弹匣交接和重新握持。**反例：** [参考项目的 GLB 导出](https://github.com/cktang88/3d-fps/blob/130ac2a5c856401ec36e7d35afcfefe40c5801f4/tools/blender/build_rig.py#L764-L778)只把基础握姿的穿入量写入 extras；作者的变体测量已出现基础姿态低于自身目标、变体超出的组合。不要把导出成功或单个字段当作动作通过；详细数字见[研究页 §3](../../../docs/research/2026-11-27-aaa-fps-architecture-and-judge-teardown.md#3-1p-武器手臂绑定视口构图与动画管线)。
2. **主动作与二阶弹簧动力分层，严禁同骨剪辑互斥打架 ＋ 真准直视差瞄具**：换弹/切枪/拉栓靠手 K 主剪辑表达重量与卡点，滞后、微摆与开火后坐回弹靠**二阶弹簧阻尼层（`F = -kx - cv`）**驱动叠加；触发 `Fire` 时不得让同权重 `Idle`/`Walk` 剪辑与持枪主骨抢权，亦不得让后坐位移撞入近裁面。光学瞄具红点采用基于视线与光轴夹角的视差准直着色器按镜框裁切，不用静态 3D 球体占位。
3. **3P 有符号垂直俯仰校验 ＋ 后置 `ik_hand_gun` 锁枪 ＋ Rig-Space 冲刺姿态**：
   - 核对 DCC 与运行时坐标系转换（例如 Blender `+Y 朝前 / +Z 朝上` 导出 glTF Y-up 后映射为 `-Z 朝前 / +Y 朝上`）确保武器挂点与头盔衣领留足净空。
   - **AimOffset 与脊柱/头部俯仰必须在世界或角色空间做有符号校验**：模型若在根节点绕垂直轴旋转了 `180°`，绝不可沿用局部 `rotateX(+pitch)`，须确保向上瞄准（`+pitch`）时世界头骨与枪口真实上仰；并在脊柱旋转之后由 `ik_hand_gun` 锁死支撑手位置，避免左手悬空。
   - 跨异构骨架叠加冲刺前倾或胸前低姿持枪（Low-Ready）时，不在任意局部骨轴直接叠加角度（不同 Rest Bone Roll 会把枪口扳向天空），而是从角色根空间指定旋转经父骨局部共轭转换（`inv(qParent) * qDeltaWorld * qParent`）后左乘 `bone.quaternion`，配合 Motion Matching / Distance＋Stride＋Orientation Warping 消除“腿动躯干平推”。
