# 客户端核心模块：让操作有回应，让体验连续

> 面向单人程序、无人工美术／音频修补（Unity 主线、Unreal 对照）。资产导入见 [01](01-engine-integration.md)，资源供给见 [03](03-generative-ai-in-games.md)，核实范围与版本见 [WP10](../../docs/research/2026-10-14-game-wp10-client-modules.md)。

## 30 秒结论：先把核心动作做舒服

**新项目按需求选成熟底座；已有项目先保可玩契约，再补缺口。** 第一步是定玩法、最低设备与授权，再判断已有实现能否承担新增内容。布局密集 UI、分支对白或复杂平台运动可直接选现成方案，不必先实现不合适的原生方案。

```mermaid
flowchart TD
  A[定玩法、最低设备与授权] --> B{已有可靠实现？}
  B -->|有，新增内容| C{缺口在哪里？}
  B -->|没有／重选底座| D[按十一模块比较原生与现成方案]
  C -->|状态或交接错误| E[保底座，修权限／所有权／恢复]
  C -->|能力或制作成本不足| D
  D --> F[只做一条完整操作：响应到恢复]
  E --> F
  F --> G{二次修改后仍可控、可读、达预算？}
  G -->|是| H[采用并固定版本]
  G -->|否| I[撤回新增层，或缩需求／换候选]
  I --> D
```

- **选型：** [十一模块对照](#当前最高水平新增能力仍保住原来的控制契约)给替代、默认与成本。
- **AI 分工：** 接组件、补回归；[人验手感、视听与译义](#2-十一个模块的最低交付线)。
- **完整控制：** 从[起停、转向、空中落点到坡阶平台](#character-control)，用轨迹定义手感，再接动画与镜头。
- **完整镜头：** 从[预判、跟随到遮挡与震动](#camera-contract)，先保玩家控制，再加镜头语言。
- **串成一局：** [准备关卡](#scene-loading-production)→[输入／HUD 命令](#input-production)→规则确认→[声音与反馈](#audio-lifecycle)→[同一片段打包交付](#release-delivery-production)；需要联机时由[会话与网络权威](#coop-production)接管入场和共享状态。
- **二改：** [按症状选读](#3-按当前任务选择实现与验收)，重点守取消、暂停、旧档和设备。
- **证据：** 各节区分资料／固定源码、网页案例与 [Godot 原生存档消费者](#native-save-consumer)等实跑；Unity／UE 的接入研究不计作原生验证。

## 1. 单人项目先借引擎，再补确实缺少的一层

**先定帧率／分辨率、内存、保存失败与菜单政策，再决定引入哪些层。** 联网只在玩法需要时接；ECS／跨引擎框架没有明确需求就暂缓预建。

### 当前最高水平：新增能力，仍保住原来的控制契约

**十一模块按需求选型；单人、零美术／音频修补的默认起点如下：**

| 主要选择 | 领先替代／什么需求使它胜出 | 当前选取；新增成本与撤回 |
|---|---|---|
| 渲染与性能 | HDRP／UE 高阶渲染、DRS、GPU 粒子：光照、规模或波动负载确需 | ✅ Unity URP／UE 原生质量档；按[设备预算](#设备预算量最坏场景不抄通用面数)先定位。新增平台、内存与内容负担；提示变糊／帧间隔恶化就退回 |
| 资源与内存 | Addressables／UE Asset Manager：分组驻留、独立内容发布；UniTask：组合等待与 PlayerLoop | ✅ 小常驻内容直接引用／已有异步；按需求直接选现成层；增打包、所有权与版本维护，[取消／驻留](#切换关卡与释放资源)失控先修底层 |
| 动画 | IK／Playables：接触与编排；Motion Matching：已有大动作集的选姿 | ✅ Animator／UE AnimBP＋Montage，按[动画页](assets/animation.md)选供给与控制。新增动作数据、重定向与调参；接触／变形不合格就换资产或缩动作 |
| 物理与运动 | ECM2／KCC 等 motor：平台、贴地与可预测控制；UE Mover：模块化运动／回滚 | ✅ 常规角色 CharacterController／CMC，力学玩法选 Rigidbody／Chaos；[运动对照](#3d-角色运动先选想要的控制再选碰撞求解方式)。承担许可／兼容或实验性迁移；旧连段／推动／落点受损就退回 |
| 输入 | UI vs Game Input、PlayerInput／Enhanced Input＋LocalPlayer：交接与多人 | ✅ 原生映射、override／UserSettings 保存；按[输入与暂停](#接入手柄暂停与多人菜单)补权限／身份。样例有混用及嵌套缺口；确认穿透、恢复误发或错玩家就撤回交接政策 |
| UI | UI Toolkit：数据／布局密集、文本化样式；UE CommonUI：反复出现的模态、返回与设备提示 | ✅ 稳定 uGUI／UMG 保留，新项目按需求直接试 UITK／CommonUI。迁移增控件／绑定／焦点重建，不为一次换肤换框架；[当前版本与生产对照](../../docs/research/wp10-content.md#整页选型回流ui-toolkit-新能力与迁移成本)不证明零手修或性能胜出 |
| 音频 | FMOD／Wwise：交互音乐和音频作者工作流；复杂传播另选专业方案 | ✅ [原生事件与混音](#audio-lifecycle)：AudioSource／Mixer／DSP 或 UE Audio／MetaSounds；[音频页](assets/audio.md)比较供给与互动。新增许可、事件库及构建维护；省不下制作成本就保原生 |
| 存档 | Newtonsoft：字典／树迁移；Easy Save：多类型／工具支持；ink：叙事状态 | ✅ 小 DTO＋JsonUtility／UE SaveGame；已用库继续复用。[存档](#保存续玩与升级旧档)仍需内容身份、AOT／授权与迁移；进度错就回退原档 |
| 本地化 | ATG／RTLTMPro：复杂文本；TMS：反复增量协作；6.7 新内置 Localization 模块 | ✅ 锁定引擎的 Localization／FText 与文本表，[语言检查](#增加语言与推进对白)分显示、编辑与译义。换版本／字体增回归；不可读／无法审译就缩覆盖 |
| 平台发布 | 远程 Addressables／Play Asset Delivery：独立内容或首包分发；自动诊断：现场证据 | ✅ Build Profiles／UE build-cook-stage-package，Steam 随版更新先平台差分。远程路线多目录、离线／旧版兼容与运维成本；[更新](#发布更新下载量与安装重写分开看)和[诊断](#发行后诊断先保反馈再接自动报告)必须保首局、隐私及恢复 |
| 编辑器扩展 | Yarn Spinner／ink 等作者环境：分支、预览和内容语义；UITK：复杂编辑工具 | ✅ 机械转换用脚本、参数用 Inspector，专门内容直接比较成熟环境；[内容作者工具](../../docs/research/wp10-content.md#104)。学习、命令桥接、生成维护不值时用窄工具 |

**版本改变选择，不强迫迁移：** UITK 6.7 的动画、ATG、本地化能力不套回 6.3。Unity 当前 6000.7 手册仍标 Beta，runtime 总表仍荐 uGUI；官方与生产案例并不支持统一换栈。

**AI 检索也锁版本。** 两次 Context7 resolve 未给所需精确版本 ID，未接 query-docs，改读固定 tag 核 InputSystem 回调／UniTask 取消时机；这不证明运行正确或模型提升。

**角色控制从体验目标开始：** [完整模块](#character-control)把起停、转向、空中落点、坡阶平台与镜头／动画一起调；新增冲刺／二段跳再复用 [新增移动能力接续契约](../../docs/research/wp10-motion.md#p35新增移动能力后保住控制契约)。

来源：十一模块比较与默认取舍；版本差异用 Unity 6000.7 手册、runtime 总表与官方发布说明核对，核实 2026-10-22 UTC，[核实与反证](../../docs/research/wp10-content.md#整页选型回流ui-toolkit-新能力与迁移成本)；窄检索回执见[文档检索窄试用](../../docs/research/wp10-content.md#文档检索窄试用先辨版本再读源码)。

### 先做完整动作：响应、反馈和顺滑分别解决什么

**先补一条完整动作：按下有响应、命中看得懂、镜头跟得上，再谈顺滑。** 按缺口查下表，不先加震屏，也不先做通用性能优化。

| 缺口 | 先做什么；撤回条件 |
|---|---|
| 短按没响应 | Unity Dynamic Update 读输入、物理消费保存值，离散按下只消费一次；需要才加有期限缓冲／宽限，过期补发就收窄 |
| 转身迟滞／姿态弹跳 | 调转场、Exit Time 与打断；接触缺口才加 IK，命中被混合冲淡就退回 |
| 命中不清楚 | 按[完整反馈模块](#打击感与反馈先让命中有含义再让重击有分量)分结果、力度与通道，别先加震屏 |
| 回合演出拖沓 | 缩普通反馈／可选快放，保原完成条件与重要结果 |
| 移动抖／首次停顿 | 分姿态连续与长帧；Interpolate 落后一步，Extrapolate 可能越界纠正 |

卡边角先查碰撞表达，有界纠偏不得改路线／推入危险，[空间容错](../../docs/research/wp10-motion.md#69)。转向发黏分平滑、限幅和插值，保玩法所需转身承诺，[不同玩家反例](../../docs/research/wp10-motion.md#99)。

插值确为热点才按所有视口／尺度筛呈现，保模拟与必要屏外取样；入屏突跳就扩大范围。OpenRCT2 未测该项性能，VVVVVV 有屏外取样反例，[插值预算](../../docs/research/wp10-motion.md#102)；镜头实施见[完整模块](#camera-contract)。

来源：缺口表与撤回条件为本页综合；空间容错、转向反例与插值预算见 WP10 对应语义节。

### 打击感与反馈：先让命中有含义，再让重击有分量

**✅ 由一次权威判定给出结果，现有动画、声音、特效和镜头只消费它。** 第一步让轻击／重击、未命中／格挡可辨，再加顿帧和触觉；动作仲裁仍决定伤害、霸体、死亡与恢复。已有两个渲染后端时，共用结果和表现时钟，不各自重算命中。

#### 作品参照：不是把每次命中都放大

| 代表作与证据 | 借什么；不照搬什么 |
|---|---|
| **Monster Hunter Wilds（AAA，2024-12 发行前修订）**：开发者解释，曾因《World》反馈过重而降低 hitstop，Beta 后又强化终结／强攻击 | 一手转引／研究：按动作地位分力度，而非统一延长所有命中；公告没有给可抄的毫秒值，转引不代表实机复测 |
| **Dead Cells（优秀独立，2017 开发者访谈）**：暴击用一帧冻结、随后短时减速，配血花与专属声音 | 一手／研究：同一事件的节奏与声画一起设计，先做少而明确的重击层；历史描述不是当前版本常量，更不能换算为固定 16.7 ms |
| **Warframe（2025-10 官方修订）**：后坐镜头恢复引起晕动反馈；关闭屏震时移除相关镜头位移，用准星形状传达后坐 | 一手／研究：信息与镜头运动可拆开，减镜头仍保命中／后坐提示；随后玩家仍要求分开设置，不是“眩晕已全部解决” |

这三例给的是分层、组合和可关闭通道，不是统一最佳配方。单人无手工美术修补先用许可清楚的短受击姿态、接触点特效、少量分层音效；姿态方向／接触仍错就换资产或缩动作集合，不能靠强震屏遮住。

```mermaid
flowchart LR
  A[输入与起手] --> B[权威查询、伤害与死亡结算]
  B --> C[只读结果：事件键、目标、落点、结果]
  B --> D[动作权限与规则时钟]
  C --> E[共用反馈状态与时钟]
  E --> F[各后端投影、遮挡与姿态]
  E --> G[声音、镜头与触觉]
```

#### 已采用：同一发子弹，两个画面都说真话

**实现起点是把已有射线的结果带出来，而不是在特效层再射一次。** FPS-Like 的 `Physics.traceDetailed` 从射击当刻眼位查询墙体和角色，取最近交点；`Game.shoot` 扣血后记录本次是否致死。已有射击记录保存目标、部位、伤害和时间，新增的只读字段如下：

```ts
type ShotImpact = {
  origin: { x: number; y: number; z: number };
  end: { x: number; y: number; z: number };
  kind: 'actor' | 'world' | 'range';
  killed: boolean; // 本次结算致死，不从稍后的目标 HP 反推
};
```

FPS 用累计射击列表的消费游标收取新结果；短命逐步事件批则按 [05 技能接入](05-gameplay-architecture.md#skill-event-consumer)逐步收取。接到播放器时：

1. **落点与确认分开。** `actor`／`world` 在真实终点画短反馈，`range` 只到射程上限，不画假火花；命中标记读实际目标和结果，中心留空以免盖住远目标。旧记录缺落点就不补猜。纯观察字段只有在不参与后续玩法时才能排除在规则哈希外，并用旧命令回放验证。
2. **各后端仍验遮挡。** Three 世界落点保深度测试，CPU 落点复用墙体列深度裁剪；共用命中数据不等于共用正确画面。CPU 角色曾因横轴取世界 X 而在侧视变成零宽，改为相机 right 后，四正交视角等宽、墙前可见／墙后被挡才同时成立。
3. **结算立即，演出短留。** 死亡立即更新生命和碰撞；当它触发回合结束时，停止玩法输入／推进，场景反馈保留 700 ms 再显菜单。存活／暂停时反馈年龄用模拟时钟，已结算回合才加有界实时时间，不能让暂停中的粒子自行过期，也不能为倒下动画延长生命。重开清反馈和计时。700 ms 是此例参数，不是通用推荐。
4. **静音处理正在播放的声音。** `Soundscape` 持有活动声源，关声音立即逐个 `stop()`，而不只禁止下一次 `play()`；静音期间仍推进消费游标，重开清声源与游标，恢复声音不补播旧枪声。资源、混音和退出归 [声音模块](#audio-lifecycle)。

**弹痕先选命中的表面，再裁投影体。** 当墙上确实需要留可辨的弹痕，让权威命中给出接收表面与法线，表现层选择对应网格或分片，用有上限的池管理实例与资源；不在绘制层重新射线。接收网格可以排除另一面独立墙，却不能排除同网格的背面。Three 0.186.1 CPU 反例：同一网格两片反向平面相隔 0.04，投影中心在前片、总深 0.20 时，两片各出两个三角；只传前片网格或把此例的总深收为 0.05，结果只剩前片两个三角。边界是从投影中心量到背面的局部距离与半深的关系，不是通用墙厚常量。[裁剪源码](https://github.com/mrdoob/three.js/blob/0af9729d0c143a86a1d725d6e2c3ad83301f3f34/examples/jsm/geometries/DecalGeometry.js#L151-L216) · [来源对照](https://github.com/dbvv1/a1dbv/commit/a582fdef1857ac676626a09584c6e1055ea0eb29)（源码／CPU 实测，2026-11-18，未接 FPS，未渲染）。

**适用范围：** 这是单次即时射线、无联网预测的实现起点；穿透／弹跳须输出有序多接触，实体弹体在真实接触时产出结果。联网起手可及时反馈，关键命中／击杀默认等确认，再做预测收敛。若尸体还承担碰撞或复活玩法，寿命归规则层，不能按本例纯表现尾段删除。

案例依据：[可玩 FPS-Like](https://dbvv1-fps-like.pretty-llama-9945.chatgpt.site)，固定源码 `2e318db` 的 `src/sim/{physics,game}.ts`、`src/render/{feedback,canvas,scene,audio}.ts` 和对应测试，核实 2026-10-26；公开源码尚未同步，上述接口可在现有工程实现。旧逐帧规则哈希、落点／遮挡、死亡尾段与静音回归已通过，正常浏览器操作和非作者实图评估接受可见增量；仍未达到 CS2 参照品质，连续动作节奏与实际试听未评。

**逐步事件接到首个可见帧，还要跨过死亡清理。** MOBA 的[已采用消费者](https://github.com/dbvv1/MOBA-Like/blob/69d1588e62d4530a1eb5e3606b99e764fa9c7db5/src/render/impact.ts)暴露了两个普通接线测试容易漏掉的反例：0.1 秒短反馈若在首次绘制前先累计长帧，就会出生即删除；致死攻击的目标已被同一步 cleanup 移走，按当前实体表找端点会吞掉关键一击。实现起点是让仍在并发预算内的新反馈先绘制再计龄，并逐步消费、按事件键去重；被移除端点只从同批权威死亡事件的身份／位置补全，不回看旧快照猜死亡。已有系统能直接给出事件当刻落点，就保现成接口。`basicAttack` 只证明出手承诺，英雄命中仍读 `heroDamaged`，不以连接线代替命中，也不为画飞行效果延迟真实伤害。二改先验长帧、致死 cleanup、同阶段互杀、重复消费、并发上限与重开释放，再看正常比例：此例窄连接让源与目标的联系可见，但方向、目标侧确认仍弱；只把代码语义接对不能代替[基本战斗品质复评](https://github.com/dbvv1/MOBA-Like/blob/main/docs/quality.md)。

#### 调力度：保原动作契约，再逐通道加

| 先定什么 | 失败时改哪里 |
|---|---|
| 采样→接受→判定→首反馈时点，接触点／法线、受击方向与动作窗口 | 起手迟、命中声抢先或混合冲淡接触，先修时序和姿态，不扩大粒子 |
| 顿帧作用于谁、倍率／时长、恢复时钟；多目标取最大、合并或限额 | 全世界连停破坏连贯就缩范围；改变反应／判定窗口的冻结归玩法，纯尾音／粒子不锁下一动作 |
| 事件键含动作、段、目标、代次、结果；每通道去重并封顶 | 全局 cooldown 会吞合法下一击；无界叠加会爆音／过曝；输入缓冲 TTL、接受／拒绝／消费一次仍归输入 |
| 轮廓、结果层级与必要信息；声音／镜头／触觉的可关闭通道 | 先减遮挡、闪光和运动，不能以无障碍设置暗改规则性停顿；轻／重固定两档后逐通道 A/B |

回合制缩普通反馈或提供快放，仍等原完成条件且只结算一次；快速路径保死亡清理、回血、随机消耗和奖励，见[回合等待预算](../../docs/research/wp10-motion.md#4)。

#### 现成实现：先复用播放器，只补项目语义

| 路线 | 当前决定；接入成本与边界 |
|---|---|
| **Unity 原生＋Cinemachine Impulse** | ✅ 已有 Animator、AudioSource、Particle System 就继续用；需要方向性镜头冲击再接 Impulse。Brain 的忽略 timeScale 不代 ImpulseManager 时钟；多事件叠加不自带总强度封顶，项目按通道管预算 |
| **Feel 多通道编排** | 👀 多个动作反复绑定声音／形变／相机时评估 Inspector 编排，别先自建通用反馈平台。Feel 6.3（2026-10）要求 Unity 6000.5+，本页 6000.3 基线不直接升级；付费依赖、场景绑定和停止／复位政策另验，未购买或试用 |
| **项目已有 Tween** | ✅ 少量闪色、形变和 UI 数值沿用现有库；DOTween 停止、完成、复位不同，Sequence 生命周期在根序列管理。PrimeTween 可作替代候选，许可和中断语义先核，不为一次受击迁库 |
| **Unreal 原生** | ✅ AnimBP／Montage、Niagara、Audio、Camera Shake、Force Feedback 各司其职；Camera Shake Single Instance 是重启不是事件去重。已用 GAS 才接 GameplayCue／PredictionKey，一次性 Burst 不能承担 latent 持续流程，不为反馈单独引入 GAS |

停止按动作／对象／玩家所有者执行，不用全局 Clear／KillAll 清一击；停止序列未必停子效果或复位。暂停先停持续写入者，再按政策暂停／结束通道；销毁、退局、重开使旧代次失效。换设备沿[输入与暂停](#输入与暂停先定动作权限再切输入)，联网沿[预测与确认](../../docs/research/wp10-motion.md#8)，拒绝结果撤成功提示，同击收敛不重播。

#### 交给 AI：先保基线，再用反例验第二次需求

AI 沿现有输入、判定、渲染入口改绑定与配置，不先造通用反馈平台。锁引擎／包、目标设备、资产许可及轻／重／落空／格挡预期；保旧命令轨迹，记录事件键、四时点、通道播放次数、时钟及停止原因。

| 用例 | 自动可核；另由实玩判断 |
|---|---|
| 同击重复、两次真击、多段／多目标、先伤后死 | 去重不吞合法事件，旧伤不变击杀，预算不无限刷新；轻重与结果可辨 |
| 同落点换观察侧、四方向看目标、换渲染后端 | 落点不移、墙挡正确、轮廓不消失、快照不改；目标与下一威胁读得清 |
| 起手／停顿／恢复时暂停、取消、死亡、换设备、退局／重开 | 无旧代次写入／悬挂震动／过期补播；原控制和必要提示保留 |
| 30／60／120 显示率、长帧、密集命中、首次播放；联网确认／拒绝／重演 | 记录帧间隔与首反馈；目标机听爆音、看接触与遮挡，静音／关镜头后仍可判断 |

此表是验收任务，非全项实测结果。先姿态＋短声，再分别加特效、顿帧、镜头和触觉；非作者看同输入前后片段。力度增强却损失连贯、可读或舒适性，就减档或撤该通道。

资料依据：[WP10 反馈](../../docs/research/wp10-motion.md#hit-feedback)收录上述作品、引擎／库版本及原始来源，核实 2026-10-23。

<a id="camera-contract"></a>
### 镜头完整模块：先看清下一步，再让跟随有性格

**默认复用 Cinemachine／UE 原生相机，只补玩法需要的取景与控制规则。** 第一步用无震动基线完成一次起跳、转弯或绕掩体，再逐项加前视、阻尼和冲击。更顺滑却更晚看见危险，便不是升级。

#### 作品给的标准：看到角色，不等于看到决策

| 公开实践 | 可借机制与代价 |
|---|---|
| **Lonely Mountains: Snow Riders**：团队因镜头反馈新增第三人称选项，并调整全部山地／路线适应新视角 | 一手／研究：导演构图可展示捷径，追随视角利于前方判断；先选发现节奏与控制目标，别到内容完成后只换相机。作者认为新模式有趣，不证明所有玩家更喜欢 |
| **Celeste64 固定源码**：纵向跟随依据着地、下落与高度窗；攀爬转角保留持续输入方向，松回阈值内才重算 | 一手／研究：竖直跟随与水平移动不必共用阻尼；切镜也不能无意反转持有中的操作。借局部规则，不搬 jam 级单体控制器或受限美术 |
| **Warframe 2025 后坐修订**：关屏震时移除相关镜头位移，保留准星反馈 | 一手／研究：力度信息与画面运动可拆开；减镜头仍应分清命中／后坐。不是舒适度已经普遍解决；详见[反馈模块](#打击感与反馈先让命中有含义再让重击有分量) |

#### 六个职责分开调，不让避障或震动抢走控制

```mermaid
flowchart LR
  A[玩法状态与玩家观察意图] --> B[焦点／前视／构图]
  B --> C[跟随与阻尼历史]
  C --> D[边界／碰撞／视线修正]
  D --> E[可减弱的震动与装饰]
  E --> F[最终画面与准星核对]
  A --> G[明确移动／瞄准参考系]
  G --> F
  H[暂停／切镜／重生] --> C
```

图示是职责，不强制替换包内流水线；实际扩展顺序仍按版本核对。装饰后再验近裁剪与瞄准，不能假定先前避障已保证最终画面安全。

| 职责／要交给 AI 的参数 | 当前默认；失败时先改什么 |
|---|---|
| **跟随参照**：目标点、世界／角色局部轴、更新阶段 | 跟可靠的移动参照，不盲跟呼吸骨骼或漂移装饰节点；抖动先分目标采样、物理呈现、相机更新与帧间隔，不先堆阻尼 |
| **前视**：方向来源、预测秒数、最大偏移、反向／低速政策 | 缺前方信息才启用有限前视；速度预测不认识急弯、墙或落点。先减噪声／缩预测，再考虑区域焦点；加平滑会增加预测滞后 |
| **构图与阻尼**：屏幕锚点／死区、各轴响应、最低目标尺度 | 死区保参照，阻尼缓突变，二者都可能推迟信息；先分别调水平／垂直，再调 FOV。远敌加入使人物太小，就缩目标组而非无限拉远 |
| **遮挡**：碰撞层、半径、允许位移、遮挡持续／回退时间 | 防穿墙、看见目标、枪口通路分验。连续绕柱反复抽动就调整策略／恢复；没有可用视点时改局部显隐或几何，不继续加射线预算 |
| **震动**：来源、空间、幅度／频率／包络、合并与强度档 | 先借原生冲击；密集事件比较最大信号与叠加。关闭项要覆盖主冲击和次级尾震，必要信息另留声音／姿态／准星；不改变伤害或操控规则 |
| **控制与交接**：鼠标／摇杆单位、回正、cut／blend、历史政策 | 鼠标 delta 不重复积分，手动观察不与回正争轴；交接按下表重算许可，cut／blend 与保留／迁移／清历史分别决定 |

**按玩法取舍。** 平台跳跃优先起跳前落点与下落参照；高速行驶优先弯入口／出口，区分车身朝向、速度与路线；越肩瞄准优先手动观察、准星与枪口一致。它们可共用组件，不能共用一套“最佳阻尼”。

**双人称射击 1P／3P 分离与肩窝枪械合同：**
- **视模互斥显隐**：1P 与 3P 手臂／武器严格互斥（`weapon1P.visible = !external`、`operator3P.visible = external`），杜绝同屏出现两把枪或“四只手”。
- **3P 肩窝 IK 与 1P 瞄准线**：3P 由右肩窝武装根驱动双手解析 IK 并在 AimOffset 保留躯干侧身角（详见 [武器根驱动双骨 IK](assets/animation.md#ik-hand-gun-bladed-stance)）；1P 开镜由 `Sight_Aim_Socket` 对齐相机光轴并下压右手指背避让镜框。
- **换弹进手与枪口焰标定**：护木与换弹采用 `rGripBlend` 渐进指节包握，弹匣在左臂 IK 到位后按世界空间掌窝偏移反算进手；1P 枪口焰尺寸（如 `PlaneGeometry(0.125, 0.24)`）与瞬时点光强度须控制在照亮前膛而不洗白枪身的区间。

#### 现成实现：先补一层，不重造整套相机

| 路线 | 采用／撤回 |
|---|---|
| **Unity Cinemachine** | ✅ Position Composer／Follow 做跟随，Orbital Follow／Third Person Follow 按视角选，Confiner／Deoccluder 按缺口加；Impulse 已有 `Use Largest`，不先自建合并器。新增区域、绑定和回归成本；看见目标仍抢控制就改政策，不把全部扩展叠上 |
| **已有窄跟随／区域工具** | ✅ 简单固定镜头已达标就保留；按 Celeste64 等局部机制补纵轴／输入交接。Pro Camera 2D 可比较房间与前视作者工作流，引入前需先核当前 Unity 版本兼容性，不因功能多而换栈 |
| **Unreal 原生** | ✅ CameraComponent＋SpringArm＋PlayerCameraManager，冲击用 Camera Shake；SpringArm 收臂防碰撞不是通用可见构图搜索。Gameplay Camera System 5.8 仍标 Experimental，仅复杂多模式图编排确需才试；已有可靠路线不为新名词迁移 |

**版本会改变接入方式。** Unity 6.3 基线核 Cinemachine 3.1.7；6.6 已将其变为随 Editor 的核心包，CM2 升 CM3 有 API／数据迁移。升级不是每个项目必变手感，但必须重放已调好的急转、绕柱和切镜；不能把主干预发布修复当稳定包已修。

#### 借出镜头后，按当前资格返回，不恢复旧快照

**沿现有 Session／相机模式入口协调输入、目标和反馈；镜头到位只是返回条件，不是恢复权限的命令。** 菜单／剧情可中断时，按以下顺序处理；机制依据与推导反例见本节末来源。

| 阶段 | 给 AI 的实现约束 |
|---|---|
| 借出 | 记所属玩家、目标代次和交接 ID；先改移动／观察／回正许可，再切输入与请求镜头。反馈只播放，不负责解锁 |
| 返回 | 只撤本次持有，按剩余菜单／剧情、存活身份重新选目标与许可；不写回旧 `enabled`／Follow 快照 |
| 到位或打断 | 需要等画面时，只接当前交接、所属 Brain、期望目标的结果；cut 有直接就位路径，取消／死亡另行终止，不只等混合结束 |
| 反馈收尾 | 换角色使旧代次写入／尾震失效，不补播旧命中；同目标正常返回复用原历史政策，不统一 reset |

单一无中断入口保简单状态即可，不必搭通用锁框架；允许边走边观察的模式不因混合一律停控。新增成本是交接身份与终止分支，不能靠更长混合掩盖错目标。

**接 Cinemachine 时，把通知、覆盖持有和输出关闭分别接准。** 固定源码补充了三处容易接错的边界：

- **完成不是解锁令。** 正常 root blend 的 BlendCreated 先于 Activated；完成更新先处理退出 live 的 Deactivated，再按条件发 Finished。cut 走 Activated 的 IsCut 分支，不等 Finished。事件没有玩家代次／交接 ID，这些仍由项目层核对。
- **撤自己持有，不猜暂停会清栈。** 保存 SetCameraOverride 返回的 ID，退出只 Release 该 ID；override 按 priority 排序，同 ID 更新不改变原优先级。Timeline mixer 的 OnPlayableDestroy 只撤自己 ID，不能把 Pause 当“释放全部覆盖”。
- **静音与清理分开。** ImpulseDefinition 可返回活动事件供 Cancel；Listener.Gain=0 只关直接输出，未缩放输入仍能驱动 secondary。全局 Clear 不清 listener 已累积尾震，关闭镜头运动还须处理 ReactionSettings.AmplitudeGain 与已有反应量。

姿态继承、混出快照、同目标 warp 和取消阻尼重算也不是可互换的 reset。各入口、五场景时序与待执行断言见[固定源码接线表](../../docs/collaboration/local-jobs/artifacts/B-CORE-CAMERA-RETURN-SOURCES-20261104/sources.md)。该 ref 为 `3.1.8-pre.2`（2026-11-04 核源码），不替代上文稳定包基线。

**🧪 临时跟随要分开保存偏好、物理键持有和最终镜头模式。** 按住回看自己不应把存档里的永久锁定改成 `true`；最终跟随由 `locked || held` 决定，松开清 `held`、保当前画面位置，再交回自由滚屏。按下时记录物理键，松开不再按当前绑定重新解析，也不能套用 keydown 的输入框过滤，否则改键或焦点转入 UI 后会卡住。失焦、暂停、重开和输入交权清除临时持有；按住期间手动改永久模式，应撤销临时跟随并拒绝同次长按的 repeat，等下一次真正按下；固定捕获机位不接受临时跟随。

实现起点：[MOBA 候选状态](https://github.com/dbvv1/MOBA-Like/blob/cb818773da66e6a8ee77a4576339f33457fba32d/src/render/camera-follow.ts)、[按键所有权与释放](https://github.com/dbvv1/MOBA-Like/blob/cb818773da66e6a8ee77a4576339f33457fba32d/src/input/controls.ts)及 [world 消费](https://github.com/dbvv1/MOBA-Like/blob/cb818773da66e6a8ee77a4576339f33457fba32d/src/render/world.ts)。仅 `camera=hold-follow-v1` 启用；源码、CPU／DOM 回归与替身 renderer 相机轨迹已检查。整合已进 [main 的旁置单元](https://github.com/dbvv1/MOBA-Like/blob/d563b78f4f0b68f589421bb57e7d0c3fb1cb45df/docs/side-release-acceptance.md)，云浏览器默认／组合推进 344／3033 tick、实际施法可用；当前 Canvas2D 回退不支持临时跟随，故仍未验证“自由观察→按住回看→松开→移动／施法”的视野、连贯性与舒适度，不能据此换默认。

#### 交给 AI 的实施与二改验收

以下可作任务清单，未执行。AI 交配置、绑定与轨迹检查，人接收预判、操控、可读性和舒适度。

- [ ] **冻结基线：** 引擎／包、设备／宽高比、输入单位；选一段同时含急转、遮挡和恢复的路线，标出玩家做决定前必须看见的落点／出口／威胁，保原移动和命中规则。
- [ ] **逐层接入：** 无装饰跟随→有限前视→遮挡→震动，每次只改一组；导出模式、目标与更新阶段、期望／实际相机姿态、焦点屏幕坐标、遮挡修正及输入参考方向，附同段录屏。
- [ ] **核控制：** 鼠标与手柄各测低速试探、急反向、持续按方向切镜、开关瞄准与回正；近墙换肩对照准星、枪口和实际命中，不能只验角色仍在屏内。
- [ ] **核交接：** 剧情返回混合中死亡／重生，再送达旧完成通知；当前目标与权限不回滚、旧尾震不落到新角色。另测 cut、嵌套菜单、取消、失焦、传送和无替代目标的销毁；历史接口复用[历史管理](../../docs/research/wp11-camera.md#s12-2)。
- [ ] **第二次需求加窄门与连续多击：** 保第一版开阔路线；验最低分辨率／目标宽高比、30／60／120 Hz 与长帧。关镜头运动后关键信息仍可辨，开启时不穿墙／失准；记录查询与帧时间、每房特例及调参工时。
- [ ] **接收或撤回：** 更早看见必要信息、持续输入可理解且负担可接受才保留；只变得电影化却更难控制就减前视／阻尼／震动或改构图。自动轨迹通过不替人玩，不适时停止试玩，不强求完成路线。

来源：作品证据来自作者复盘与固定源码；职责拆分、交接顺序与清单为本页综合，[既有取景与控制证据](../../docs/research/wp11-camera.md#s9-2)、[版本分流](../../docs/research/wp10-motion.md#camera-version)、[版本、反证与实现细节](../../docs/research/wp10-motion.md#camera-contract)、[交接说明](../../docs/research/wp10-motion.md#camera-control-return)。交接说明核实 2026-10-23，其余证据与版本见 WP10 对应节。

### 刚移动就查询：先确认物理状态已更新

**查询旧位置先查写入顺序。** Unity 6.3 内置 **3D** 改 Transform 后，在批量修改结束、依赖查询前才 SyncTransforms；它不推进模拟或完成 MovePosition，全局 auto-sync 不作配方。UE 物理结果用 TG_PostPhysics，更新依赖用 tick prerequisite。

来源：Unity 6.3 与 UE 物理查询契约，见 [WP10 物理查询](../../docs/research/wp10-motion.md#3)；不套 Unity 2D。

### 街机车辆：先比控制模型，再决定抽离规则

**先比较现成街机车辆，不从“不要逼真轮胎”直接跳自建。** 许可／版本／网络绑定合适就复用；不合才窄取漂移、加速与恢复规则。Netick 样例根 MIT 不覆盖依赖和项目专属资产，轻库无网络绑定也未必更省验收。

AI 可拆读写与补规则，先定按住式／定时式，人验连锁 boost、离地松漂移、擦墙／落地与翻车复位；旧连段受损就撤回改动。不建议整包直接商用。

来源：两底座与生产取舍见 [WP10 街机车辆](../../docs/research/wp10-motion.md#arcade-vehicles)。

#### 公路候选：加速上不去，先查阻力吃掉多少抓地

**🧪 把动力、阻力和轮载放在同一力预算里诊断，别只抬最高速度配置。** Star-Rush 的旧模型在 100 km/h 时，线性阻力 `0.18 × v` 已约为 5 m/s²，接近后轴整个静态抓地预算；提高目标速度救不了这处平衡。候选将阻力改为 `0.012u + 0.0007u|u|`，并用上一步实际受力加速度驱动下一步准静态载荷，而非用油门请求冒充加速度。

`RoadVehicleModel.step(p, controls, dt, { powerTires: true })` 保留原道路／碰撞消费者；`p.roadAx/roadAy` 提供前一步反馈，`p.roadLoads` 输出四轮载荷和前后轴容量。纵向转移按 `m·ax·h/L`，横向按 `m·ay·h/track`，各轮非负且合计 `mg`；每轮抓地取归一化载荷的 `0.9` 次幂，轴内分布改变也会影响总抓地，纵横力仍共享抓地圆。`h=0.45m`、轮距 `1.5m` 为游戏假设；无悬挂、轮速滑移和峰后轮胎曲线，不称完整车辆物理。

同一 `tests/fixtures/feel-inputs.json`、同一 `tests/feel-measure.mjs` 仅用 `--power-tires` 切模型：隔离平地 0–100 从 **60 秒未到 → 6.2583 秒**；真实道路客户端为 **6.6083 秒**，道路／接触条件不可混为平地成绩。60 km/h 松油 1 秒末速 **49.5789 → 58.6045 km/h**，但刹车 1 秒末速也从 **25.8417 → 32.0221 km/h**：旧阻力曾帮忙制动，修动力后制动变长，不能宣布全面更好。下一次修改应量刹车／入弯，而非先扩漂移；回归同时核载荷守恒、不同步长、旧模型轨迹和真实道路消费者。

实现起点：[固定 Star 候选的原模型](https://github.com/dbvv1/Star-Rush-Reborn/blob/ac2461ac736d3bbb69a31d973efdf0cf9176adec/road-vehicle-core.js)与[前后实测、量级来源和复跑入口](https://github.com/dbvv1/Star-Rush-Reborn/blob/ac2461ac736d3bbb69a31d973efdf0cf9176adec/docs/feel.md)。`/?handling=power-tires-v1` 选择独立 road-v3 存档／成绩，旧 road-v2 保持。2026-10-29 核实（独立候选分支）：Unity／UE 移植时沿现有物理力与接触入口，不再叠一份平面积分器。

### 呈现节奏：动作已执行，画面仍不顺

**原生同步先建立基线，帧间隔和响应一起验。** Unity 6.3 桌面先比较 VSync（非零时忽略 targetFrameRate）；Android 用 Optimized Frame Pacing／UE Swappy（UE 5.2 起默认）。UE 排队确为热点才试 low-latency syncing，缩 pipeline 减少长帧余量；掉帧或发黏就退回。

基础响应达标再试帧生成，分应用帧／呈现帧。AMD UE 插件 4.1.1 Slate Redraw 重复 NativeTick，UI Extraction 可能损半透明 UI；副作用／HUD 错无法修就撤回。Unity 上采样入口不证明同类帧生成。

来源：版本与反例见 [WP10 呈现节奏](../../docs/research/2026-10-14-game-wp10-client-modules.md#呈现节奏补研平均-fps-与实际看到的动作不是同一个承诺)。

### 运动中的清晰度：关键提示不能只在截图里看得清

**拖影先核矢量与 AA／上采样路径。** Unity 6.3 URP 对象矢量限 opaque／alpha-clipped，透明烟雾不适用，跟随角色也可能需 Per Object Motion。关键边界先用稳定大形状，再比较减少历史或 SMAA／FXAA，闪烁／模糊更坏就退回；STP 隐式开 TAA，连 render scale／Filter 一起查，调试绿色未必错误。

来源：[运动可读性](../../docs/research/wp10-motion.md#52)。

### 信号取舍：减掉演出后，仍看得懂下一步

**先保危险方向、时点、范围与命中；频繁共用信息并列，低频规划信息可按需查。** 先减装饰／改表达，仍读不清才缩规则；切页打断操作或挤常用信息就改布局。关键颜色／声音另有表达，呈现设置与减伤等辅助规则分验。加敌人后比默认、静音、减粒子、自定义配色，辨识变差就撤回演出。

来源：Into the Breach／Dead Cells 对照见 [WP10 信息可读性](../../docs/research/wp10-motion.md#63)。

### 像素风慢速移动：先分清画面网格与模拟运动

**先找取整层：严格像素网格与慢速连续运动有取舍。** 旋转／缩放确需时试提高呈现分辨率或过滤，模糊／轮廓不稳就撤回。Unity 6.3 URP Pixel Perfect 先统一 PPU、分辨率与缩放；Pixel Snapping 不改 Transform，平滑最终画布未必平滑内部物体，Cinemachine 混合可能失去对齐。

来源：[像素网格与拾取回归](../../docs/research/wp10-motion.md#59)；不作 UE 配方。

<a id="aaa-3c-timeline-and-procedural-feel"></a>

### 3A 级 3C 质感工程：五轨毫秒级耦合、`(f, ζ, r)` 二阶动力学与 `Trauma³` 旋转相机

**✅ 真正让玩家一上手就感到「跟手、有肉感、有大作分量」的 3C（Character / Camera / Control），绝不是堆高模贴图，而是把「输入宽容窗、动作 Timeline 帧阶段、非对称顿帧、二阶弹簧阻尼形变与旋转震屏」锁在同一条毫秒级时间轴上。** AI 默认生成的动作代码之所以普遍「发飘、吞按键、像纸片互砍」，是因为模型习惯写瞬发布尔冷却（`if (cd <= 0) { PlayAnim(); ApplyDamage(); }`），既无前摇预兆与子步扫掠，也无恢复期输入预存与相机冲量耦合。

```mermaid
flowchart LR
  IN["1. 控制轨 (Control)\n120ms 环形输入缓冲\n100ms 土狼时间 + 180° 折返检测"] --> TL["2. 动作轨 (Action Timeline)\nStartup(转向磁吸) -> Active(子步扫掠)\n-> Cancel 优先级窗 -> Recovery"]
  TL --> HS["3. 顿帧轨 (Asymmetric Hitstop)\n攻方 0.02x 定格 4-7 帧\n受方 35Hz 仅渲染层微颤 2.5cm"]
  HS --> CAM["4. 镜头轨 (Camera & Juice)\nTrauma^3 Perlin 旋转震屏\n+2.5° FOV 冲量 + (f,ζ,r) 弹簧追随"]
  HS --> AV["5. 视听瞬态轨 (0-15ms)\n接触帧同步 Rim 闪白 50ms\n瞬态高音 Click + 材质主体音"]
```

#### 用三个物理参数 `(f, ζ, r)` 消灭线性插值「塑料感」

手写 `lerp(a, b, 0.1)` 既受帧率影响又缺乏惯性过冲。在无专职动画师的 AI Coding 项目中，应借鉴 [t3ssel8r 二阶程序化动力学（Second-Order Dynamics）](https://www.youtube.com/watch?v=KPoeNZZ6H4s) 把武器呼吸摆动、急停身体前倾、落地膝盖压缩与准星回弹统一交给微分方程 $y'' + 2\zeta\omega y' + \omega^2 y = \omega^2 x + r\zeta\omega x'$（其中 $\omega = 2\pi f$；两边同除以 $\omega^2$ 即得 $y + k_1 y' + k_2 y'' = x + k_3 x'$，其中 $k_1 = \frac{2\zeta}{\omega} = \frac{\zeta}{\pi f}$、$k_2 = \frac{1}{\omega^2}$、$k_3 = \frac{r\zeta}{\omega}$），仅暴露三个策划与 AI 都能直观调校的旋钮：

| 参数 | 物理含义 | 典型 3C 与 UI 预设区间 |
|---|---|---|
| **`f`（固有频率 Hz）** | 系统响应快慢（每秒振荡周期数） | 重武器拖曳 `1.8–2.5 Hz`；步枪瞄准／镜头追随 `3.5–5.0 Hz`；清脆 HUD 弹窗 `6.0–8.5 Hz` |
| **`ζ`（阻尼比 Zeta）** | 能量耗散速度（决定是否回弹过冲） | `ζ = 0.55–0.75` 带肉感弹性过冲；`ζ = 1.0` 临界阻尼零过冲急停；`ζ > 1.2` 重甲粘滞沉重感 |
| **`r`（初始响应系数）** | 目标突变瞬间的初速度注入比例 | `r < 0`（如 `-0.6`）产生**反向蓄力预备动作（Anticipation）**；`r = 0` 平滑起步；`r > 1`（如 `1.3`）瞬时抢跑过冲 |

同理，镜头震屏必须严格遵循 [Squirrel Eiserloh 在 GDC 提出的 `Trauma` 旋转噪声模型](https://gdcvault.com/play/mediaProxy.php?sid=1023146)：受击或重击只累加线性创伤值 `trauma ∈ [0, 1]` 并按帧线性衰减，实际震幅取 **`shake = trauma³`**（`0.3 / 0.6 / 0.9` 创伤分别对应 `2.7% / 21.6% / 72.9%` 幅度，轻擦与暴击层次分明），且在 3D 视角下**只驱动相机 Pitch／Yaw／Roll 连续 Perlin 噪声旋转，严禁用 `Math.random()` 随机平移相机世界坐标**，彻底杜绝准星脱靶与 3D 眩晕。

下面是一套可直接嵌入 Web（Three.js／Babylon）或改写至 Unity C#／UE C++ 的生产级 **3C 五轨手感内核（极点稳定二阶动力学 + 120ms 环形输入缓冲 + 非对称顿帧 + `Trauma³` 旋转相机）**：

```typescript
// feel_3c_kernel.ts —— 1/240s 子步辛欧拉二阶弹簧 + 五轨联锁时间轴（控制缓冲/动作阶段/顿帧/相机/视听瞬态）
export interface Vec3 { x: number; y: number; z: number; }

export class SecondOrderSpring3D {
  private y: Vec3;
  private yd: Vec3 = { x: 0, y: 0, z: 0 };
  private xp: Vec3;
  private readonly w: number;
  private readonly k1: number;
  private readonly k2: number;
  private readonly k3: number;

  constructor(f: number, zeta: number, r: number, x0: Vec3) {
    this.w = 2 * Math.PI * Math.max(0.01, f);
    const z = Math.max(0, zeta);
    this.k1 = (2 * z) / this.w;      // 2*zeta / omega = zeta / (pi * f)
    this.k2 = 1 / (this.w * this.w); // 1 / omega^2
    this.k3 = (r * z) / this.w;      // r*zeta / omega（与上方微分方程严格一一对应）
    this.y = { ...x0 };
    this.xp = { ...x0 };
  }

  step(dt: number, x: Vec3, xdOverride?: Vec3): Vec3 {
    if (dt <= 1e-6) return { ...this.y };
    const xPrev = this.xp;
    const xd = xdOverride ?? {
      x: (x.x - xPrev.x) / dt,
      y: (x.y - xPrev.y) / dt,
      z: (x.z - xPrev.z) / dt,
    };

    // <= 1/240s 固定上限子步辛欧拉，并在 [xPrev, x] 间按子步线性插值目标位置，保证匀速目标在 60/120/240Hz 下子步轨迹严格一致
    const steps = Math.max(1, Math.ceil(dt / (1 / 240)));
    const h = dt / steps;
    const k2Safe = Math.max(this.k2, (h * h) / 2 + (h * this.k1) / 2, h * this.k1);
    for (let s = 0; s < steps; s++) {
      const alpha = (s + 1) / steps;
      for (const axis of ["x", "y", "z"] as const) {
        const xSub = xPrev[axis] + alpha * (x[axis] - xPrev[axis]);
        this.yd[axis] += (h * (xSub + this.k3 * xd[axis] - this.y[axis] - this.k1 * this.yd[axis])) / k2Safe;
        this.y[axis] += h * this.yd[axis];
      }
    }
    this.xp = { ...x };
    return { ...this.y };
  }
}

export type ActionId = "light_slash" | "heavy_cleave" | "dodge" | "parry";
export type ActionPhase = "idle" | "startup" | "active" | "recovery";

export interface CancelRule {
  target: ActionId;
  startFrame: number;
  endFrame: number;
  onHitOnly: boolean;
}

export interface MoveTimelineSpec {
  startupFrames: number;
  activeEndFrame: number;
  totalFrames: number;
  sweepSubsteps: number;
  hitstopMs: number;
  traumaDelta: number;
  fovKickDeg: number;
  cancels: CancelRule[];
}

interface BufferedInput { action: ActionId; expiresAtMs: number; priority: number; }

export class CombatFeelTimeline {
  private readonly moves: Record<ActionId, MoveTimelineSpec>;
  private buffer: BufferedInput[] = [];
  private currentAction: ActionId | null = null;
  private actionFrame = 0;
  private hitConfirmedThisMove = false;
  private hitstopRemainingMs = 0;
  private rimFlashRemainingMs = 0;
  private fovImpulseDeg = 0;
  private shudderPhase = 0;
  private trauma = 0;
  private noiseTime = 0;

  constructor(moves: Record<ActionId, MoveTimelineSpec>) {
    this.moves = moves;
  }

  queueInput(action: ActionId, nowMs: number, priority: number, windowMs = 120): void {
    this.buffer = this.buffer.filter((item) => item.expiresAtMs > nowMs && item.action !== action);
    this.buffer.push({ action, expiresAtMs: nowMs + windowMs, priority });
    this.buffer.sort((a, b) => b.priority - a.priority);
  }

  getPhase(): ActionPhase {
    if (!this.currentAction) return "idle";
    const spec = this.moves[this.currentAction];
    if (this.actionFrame <= spec.startupFrames) return "startup";
    if (this.actionFrame <= spec.activeEndFrame) return "active";
    return "recovery";
  }

  // 单步推进五轨闭环：1.控制缓冲/取消窗 -> 2.前摇/当帧同步扫掠(含末个有效帧)/后摇 -> 3.非对称顿帧 -> 4.相机FOV/Trauma^3 -> 5.0ms视听瞬态
  tick(
    rawDtSec: number,
    nowMs: number,
    detectActiveHit?: (ctx: { action: ActionId; actionFrame: number; sweepSubsteps: number }) => boolean,
  ) {
    const dtMs = rawDtSec * 1000;
    let sfxTransientFired = false;

    if (this.hitstopRemainingMs <= 0) {
      const allowed = new Set<ActionId>();
      if (!this.currentAction) {
        (Object.keys(this.moves) as ActionId[]).forEach((k) => allowed.add(k));
      } else {
        for (const c of this.moves[this.currentAction].cancels) {
          if (this.actionFrame >= c.startFrame && this.actionFrame <= c.endFrame) {
            if (!c.onHitOnly || this.hitConfirmedThisMove) allowed.add(c.target);
          }
        }
      }
      this.buffer = this.buffer.filter((item) => item.expiresAtMs > nowMs);
      const idx = this.buffer.findIndex((item) => allowed.has(item.action));
      if (idx >= 0) {
        const [picked] = this.buffer.splice(idx, 1);
        this.currentAction = picked.action;
        this.actionFrame = 1;
        this.hitConfirmedThisMove = false;
      } else if (this.currentAction) {
        this.actionFrame += 1;
        if (this.actionFrame > this.moves[this.currentAction].totalFrames) {
          this.currentAction = null;
          this.actionFrame = 0;
          this.hitConfirmedThisMove = false;
        }
      }
    }

    const phase = this.getPhase();
    const activeSubsteps =
      this.currentAction && phase === "active" ? this.moves[this.currentAction].sweepSubsteps : 0;
    if (
      this.currentAction &&
      phase === "active" &&
      !this.hitConfirmedThisMove &&
      detectActiveHit?.({
        action: this.currentAction,
        actionFrame: this.actionFrame,
        sweepSubsteps: activeSubsteps,
      })
    ) {
      const spec = this.moves[this.currentAction];
      this.hitConfirmedThisMove = true;
      this.hitstopRemainingMs = Math.max(this.hitstopRemainingMs, spec.hitstopMs);
      this.rimFlashRemainingMs = 50;
      this.fovImpulseDeg = spec.fovKickDeg;
      this.trauma = Math.min(1.0, this.trauma + spec.traumaDelta);
      sfxTransientFired = true;
    }

    let attackerAnimScale = 1.0;
    const victimOffset: Vec3 = { x: 0, y: 0, z: 0 };
    if (this.hitstopRemainingMs > 0) {
      this.hitstopRemainingMs = Math.max(0, this.hitstopRemainingMs - dtMs);
      attackerAnimScale = 0.02;
      this.shudderPhase += rawDtSec * 35 * Math.PI * 2;
      victimOffset.x = Math.sin(this.shudderPhase) * 0.024;
      victimOffset.z = Math.cos(this.shudderPhase * 1.37) * 0.016;
    }

    const rimFlashActive = this.rimFlashRemainingMs > 0;
    this.rimFlashRemainingMs = Math.max(0, this.rimFlashRemainingMs - dtMs);
    const fovOffsetDeg = this.fovImpulseDeg;
    this.fovImpulseDeg = this.fovImpulseDeg * Math.exp(-rawDtSec * 14.0);
    if (this.fovImpulseDeg < 0.01) this.fovImpulseDeg = 0;

    this.trauma = Math.max(0, this.trauma - rawDtSec * 1.35);
    this.noiseTime += rawDtSec * 22.0;
    const shake = this.trauma * this.trauma * this.trauma;
    const smoothNoise = (seed: number) =>
      0.6 * Math.sin(this.noiseTime + seed) + 0.4 * Math.sin(this.noiseTime * 2.17 + seed * 1.9);

    return {
      action: this.currentAction,
      phase: this.getPhase(),
      actionFrame: this.actionFrame,
      sweepSubsteps: this.currentAction && this.getPhase() === "active" ? this.moves[this.currentAction].sweepSubsteps : 0,
      attackerAnimScale,
      victimVisualMeshOffsetM: victimOffset,
      fovOffsetDeg,
      rimFlashActive,
      sfxTransientFired,
      cameraEulerShakeRad: {
        x: shake * 0.032 * smoothNoise(1.1),
        y: shake * 0.028 * smoothNoise(3.7),
        z: shake * 0.045 * smoothNoise(7.3),
      },
    };
  }
}
```

**参数特性说明与「未验证」边界**：上述 `SecondOrderSpring3D(6.5, 0.70, 0.30)` 由 `<= 1/240s` 固定子步长约束跨帧率离散误差（理论单位阶跃微过冲控制在约 `3%–4.3%` 区间并渐近收敛至目标值）；`CombatFeelTimeline.tick` 通过当帧同步回调 `detectActiveHit` 在推进至任意有效帧（含末尾 `activeEndFrame`）的同一拍内完成扫掠判定、顿帧冻结与视听瞬态触发，避免跨拍回传造成末帧漏判。「未验证」：本知识库为静态工程规范仓，真实硬件 VRR 显示器＋原生引擎音频驱动缓冲区下的端到端视听延迟与主观打击爽感，须在接入目标游戏工程后于实机上由真人试玩接收。

## 2. 十一个模块的最低交付线

**AI 默认接现成组件、补项目规则与检查；人验体验。** 选型见上表，这里只列交付与典型失败，不重复推荐。风险项不是模型实测出错率。

| 模块 | AI 可交付的最小实现／必须挡住的错误 | 接收检查 |
|---|---|---|
| 渲染与性能 | [场景光照与两档画面](unity/07-scene-rendering-and-lighting.md)、[Web 渲染方案与资产解耦](09-web-rendering-and-pipelines.md)；采样、质量档，平均 FPS 不能掩盖首用尖峰 | 目标机帧间隔、内存；人看运动提示，换色／受损按[材质参数](assets/materials.md#同资产换色或受损先分共享预设与对象参数) |
| 资源与内存 | 所有者、代次、清理；取消后仍收尾 | 往返切场注入迟到结果，核身份、释放与驻留 |
| [动画运行时](unity/04-animation-runtime.md) | 状态、打断与唯一位移路由；防 root motion 双算 | 核复位、坡阶接触及步态；二改验[范围与屏外更新](assets/animation.md#换动作后消失或突跳先分包围范围与屏外更新) |
| 物理与碰撞（[道具与机关制作](unity/06-physics-interaction.md)） | 碰撞层、查询顺序、幂等命中 | 移动后查询、高速接触、同次攻击结算次数 |
| 输入 | 映射、改键持久化、冲突检查、稳定绑定身份；结构改变迁移旧设置，保失焦／断连和玩家权限 | 按住开菜单不误发，双人不串目标；[改键依据](../../docs/research/wp10-content.md#103) |
| UI | 绑定、有效焦点、返回与新局同步 | 换肤后一局→重开→再操作，核空态／反馈形状、手柄返回及变窗口点击 |
| 音频 | 按事件接实例、并发、分组与退出恢复 | 交错结束不误恢复；密集触发不吞新警告，人听起音与威胁辨识 |
| 存档 | DTO、稳定 ID、逐版迁移和失败反馈 | 两次内容修改后核剧情／库存／奖励，失败保唯一原档 |
| 本地化 | 语境、译文候选、稳定 key、变量／复数／缺字检查，可用伪本地化先查布局 | 旧名字、长文与编辑可用，人审译义／可读性 |
| 平台发布 | 构建配置、路径／资源／权限检查 | 干净目标机启动、续玩、旧版升级；Play／Cook 成功不够 |
| [编辑器与内容作者工具](unity/05-content-authoring-tools.md) | 机械批处理、预览与窄工具 | 副本上先预览、二次执行不增副本、故障能恢复；见[01](01-engine-integration.md) |

⛔ 自动检查不代手感、视听或翻译验收；失败时修实现、撤回新增层或缩小委派。

**作者工具不替项目写玩法。** Yarn 等可借分支语义、预览与本地化检查，项目仍接命令、世界状态和演出；简单线性对白不用必加框架，作者预览与实机分别验。

来源：十一模块交付线与拒绝边界；作者工具依据见 [WP10 内容工具](../../docs/research/wp10-content.md#104)。

### 世界光照与玩法提示：后处理只改世界，不把提示一起压暗

**🧪 Web 案例已采用：保留 Standard／PBR 受光，先以半球填光＋世界专用 AO／调色改善层次。** MOBA 的 [Site v16 旁置试玩](https://dbvv1-moba-like.pretty-llama-9945.chatgpt.site/candidate.html?commands=buffer-v1&lighting=forest-light-v1)已接入正常可玩路径；不带 `lighting` 参数仍为 baseline，网站默认入口仍是 v10。适合已有 PBR 资产、场景显平而提示必须稳定的项目；不是更换成 Toon 材质，也不是加一层覆盖全屏的暗色滤镜。实现基于 Three 0.186.1；AO／输出及额外深度重绘增加 pass 成本，未测目标硬件实时帧时间；升级 Three 时重核 `SSAOPass` 可见性覆写与资源释放，不能把内部方法当稳定接口。

| 接入顺序 | 本例实现与可交给 Agent 的验收点 |
|---|---|
| 明确所有权 | 对象由拥有者标 `renderRole=world/cue` 并由子对象继承，不靠材质类型猜身份。程序化地面用 `MeshStandardMaterial`，glTF 保源材质；技能圈、血条和目标标记保原 shader。 |
| 受光起点 | 半球 sky `#b9ddd8`／ground `#243e32`、强度 1.35，环境填光 0.08；暖色主光 `#fff0cf`、强度 2.8。候选 ACES 曝光 1.08。这是本场景起点，换资产尺度或颜色后需重新看暗部。 |
| 世界后处理 | `RenderPass → world-only SSAOPass → 线性空间 ShaderPass 调色 → OutputPass`；HalfFloat 中间缓冲、请求 MSAA 4 samples。AO 固定 16 样本，半径 1.4、距离 0.001–0.015；采样与噪声不借模拟随机源。冷暗部／暖亮部调色在输出转换前执行。 |
| 提示合成 | 世界完成后清默认帧缓冲深度，用源材质关闭 `colorWrite` 重建世界深度，保 alpha test／蒙皮，再画 cue。提示不吃世界 AO／调色，但仍保自身 `depthTest`、`depthWrite`、`toneMapped`，不是全部强制置顶。临时可见性与材质状态在 `finally` 恢复，resize／dispose 随世界生命周期。 |

**先核实际路径，再凭同状态图调整。** 本例 baseline 请求 `PCFSoftShadowMap`，运行实际回退为 `PCFShadowMap`；候选直接用 PCF。配置名不证明实际阴影算法，manifest 要保 renderer 与实际质量参数。两个独立非作者在四个同状态机位对照中都选候选“小幅改善”，但冷灰感和局部暗部偏黑仍在；道路／草缘／塔基过渡生硬、稀疏树形和细碎地纹这些结构性差距也尚未解决；后续按机位最大差距改整层，不以继续加 AO 强度代替配光与场景组织。

给 Agent 的回归输入应同时固定 gameplay、spawn、first-tower、spawn-to-tower 四机位，seed 1、模拟 tick 300（10 秒）、`march` 输入、1280×720／DPR 1／FOV 45，每组重复两次；核状态、相机、RGBA 重复一致，并核 baseline 与原图 hash 一致。正常可玩入口还要分别 smoke 灯光＋缓冲 v12、baseline＋缓冲 v12、baseline v11 与默认 v10。本次 475 项测试通过，3 局模拟回放零差异，四路 WebGL2 非空且无页面错误；构建 37 项 hash 与 Site v16 包逐项一致。

实现起点：[main 固定提交 `27a40be`](https://github.com/dbvv1/MOBA-Like/commit/27a40bedaab6bd8bf737885afe952ef6db403f2c)的 `src/render/lighting-style.ts`（参数／角色）、`lighting-post.ts`（分层合成）、`world.ts`（可玩接线），以及 [quality.md](https://github.com/dbvv1/MOBA-Like/blob/27a40bedaab6bd8bf737885afe952ef6db403f2c/docs/quality.md)的四机位差距。以上为 Web 案例采用与 SwiftShader 软件图证（2026-10-30 核实），硬件 GPU 帧耗与目标画质另验；Unity／UE 的环境光、AO 与输出策略见[场景光照页](unity/07-scene-rendering-and-lighting.md)。

**相机平移若使方向光阴影抖动，先核光空间投影格，不先上级联。** 固定正交灯盒宽高和灯向，分别用盒宽／高除以实际阴影纹理宽／高，将灯与目标一起锁到光空间 XY 格。生产森林照明请求的灯盒是 54×44、阴影图 2048²：未被设备缩减时每格约 0.02637／0.02148 世界单位，不能沿用旧 44／1024。用项目同版 Three 0.186.1 的 CPU 阴影矩阵实测，格中心移 0.49 格，固定点的 UV 不变；各轴跨至 0.51 格，只移动该轴一格；不吸附则格内也动。旋转灯或缩放灯盒会改变 UV，不能用同一零变化判据。先从目标机位证实问题并记录实际阴影纹理与阴影边界，再决定是否接入。[固定生产照明源码](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/render/world.ts#L53-L61) · [来源对照](https://github.com/dbvv1/a1dbv/commit/aef2cceebe15b790493d54abd7a1b8cd3bc95cec)（源码／CPU 实测，2026-11-18；未接入、未检查实际抖动或帧耗）。

**FPS 复用时先预算额外 pass，不照抄 MOBA 的 AO 尺度。** FPS 固定实现（[`72356e2`](https://github.com/dbvv1/FPS-Like/tree/72356e28d7ab8850fddc422638894d6838145d1c/src/candidates/offline-training-v1/render)）将 AO 降至物理输出宽高各一半（16 样本、半径 0.65、ACES 曝光 1.05），每帧仅更新一次阴影，且仅对受限不透明 Standard 表面走等几何深度重建；UI／武器／Basic 提示独立合成（注意勿把无光照世界物体误归为 cue；慢帧误暂停另按[前台时钟](#web-foreground-clock)处理）。软件 smoke 下四路完成双轮 144 tick，暗面与阴影颗粒仍待后续改进（[quality.md](https://github.com/dbvv1/FPS-Like/blob/72356e28d7ab8850fddc422638894d6838145d1c/docs/quality.md)）。

<a id="audio-lifecycle"></a>
<a id="声音事件播完以后谁解除让位"></a>
### 声音事件：从玩法事实接到声源、混音和退出

**✅ 用现有播放器和混音器，先接通“命中一下、机器持续运转、对白压低音乐”这一组完整声音。** 玩法提供已确认的事实，音频层决定素材、空间位置、并发和混音；素材制作沿[音频制作链](assets/audio.md#先采用什么)，不把音频管理器变成第二套战斗规则。Unity 从 AudioSource／AudioMixer 开始，UE 沿 AudioComponent、Sound Concurrency 与已有混音工具；只有反复编排事件／音乐成为作者瓶颈，才比较 FMOD／Wwise，已有中间件则继续用。

#### 首版：一张事件表，接通五个职责

| 步骤 | 交给 AI 接出的内容 | 可操作的首版 |
|---|---|---|
| 定义声音 | 用稳定声音 ID 映射素材与变体、类别、总线、位置政策、并发／过期、暂停和停止政策；授权源件与处理配方仍由资产链保存 | `Impact` 跟命中结果；声音 ID 选配置，本次事件键做去重，多段／多目标按反馈政策合并；`MachineRunning` 跟活动状态；`Dialogue` 跟台词 ID。变体共用类别额度，不按文件名决定玩法 |
| 准备资源 | 在关卡准备阶段加载将用到的短反馈；短而常用的声音先比较预解码，长音乐比较流式，按目标平台核内存／解码成本 | Unity 检查 `AudioClip.loadState`；关闭预加载时提前 `LoadAudioData`。数据未就绪的瞬时事件立即用已就绪替代或丢弃，不先交给会延后起播的原生请求；持续机器则按当前仍活跃的状态恢复 |
| 绑定声源 | UI／非定位音乐走 2D，承担方向信息的世界声源接真实位置、衰减和既定听点；移动循环跟发声对象，命中尾音按项目选择留在落点或跟随 | Unity 用 `spatialBlend`、`outputAudioMixerGroup` 等原生设置。需要独立停止／跟随的播放各占一个可管理的 AudioSource；普通共享 UI 短音可用 `PlayOneShot`，它不会取消此前声音，也不返回逐次实例句柄 |
| 驱动实例 | 事件声源预制体先关闭 `playOnAwake`；池对象先配置／绑定，获准请求再显式 Play。请求经去重与类别预算后建立实例身份；循环进入启动、活动值更新、退出停止 | 机器转速改变同一实例的参数，而非每帧 Play。回池前停止并清理该实例；池化重用时按本次配置完整复位位置、loop、pitch、增益、空间化、总线与暂停策略，旧回调按代次丢弃 |
| 形成混音 | 先分必要类别，再把用户音量与游戏让位分层；对白／危险才压低选定背景，普通短反馈不默认全局让位 | `Music → GameMusic → UserMusic → Master`；UI／SFX／Voice 按实际控制需求分组。并发决定谁获准，混音决定获准者能否分清；抬高警报 priority 不会自动给背景降音量 |

**空间感先服务信息。** 定位核心与空间宽度分别选源，不统一强制 mono；听点的位置、朝向与速度沿镜头政策，切镜不能隐藏危险或重播误报。持续声的范围、淡化、暂停后续播／重启一起选：Unity maxDistance 未必归零，UE 静音续播可能仍占 voice。音乐／场景交接取消过期目标，长音乐的乐句／层切换继续沿[音乐状态](assets/audio.md#音乐先定出场密度再定循环和状态切换)，无需给所有短音增加节拍等待。

#### 结束与让位：只撤销这一次播放的影响

```mermaid
flowchart LR
  A[玩法确认的事件] --> B{去重与类别并发}
  B -->|获准| C[保存这次播放的实例]
  B -->|拒绝或过期| D[不留播放与让位请求]
  C --> E[按需压低指定背景总线]
  C --> F[结束、打断、失败或退场]
  F --> G[只撤销这次实例的让位]
  G --> H[按仍活跃的请求重新算混音]
  U[玩家当前音量] --> I[独立音量层]
  E --> I
  H --> I
```

两段对白交叠时，A 结束只撤 A 的请求，B 仍有效；重叠是叠加并封顶、只取最强还是按状态优先，要由项目选定。最终恢复到**用户此刻的设置**，不是播放前快照。自然结束、抢占、打断、失败、销毁和切场都接清理；循环一轮不算整次播放结束，暂停也不直接当成退场。播放器结束、snapshot 退出和淡出尾部分别处理，旧实例回调不能停掉重生后的新循环。

**解绑旧回调，还要在执行时核对播放身份。** howler 会先把回调捕获到延后任务，之后从监听表移除不能召回已排出的函数；停止／替换先撤监听，执行时仍核本次实例或 session。Phaser 的修复还同时清空旧 `source` 和复位 `hasEnded`，否则没有迟到回调也可能把新播放当旧播放收尾。分别验“旧回调在 B 起播后到达”和“A 已标结束、尚未 update 就重播 B”，两者都不能释放 B 或撤掉 B 的让位。[固定实现与各引擎差异](../../docs/research/wp10-motion.md#audio-owner-identity)，2026-11-06 源码补核；这两项为待实施断言，未新增试听结论。

**Unity 用户增益与游戏让位用不同参数。** 6.3 的 `SetFloat` 接管 exposed 参数后，snapshot 不再控制该参数；设置滑条与暂停／对白 snapshot 不争同一推子。按声音信号让位可用原生 Send→Duck Volume；按玩法阶段让位则由该阶段明确进入／退出。需要突出警报时先减音乐或装饰环境，保留其他必要警告。

#### 二改：机器开始移动，再增加第二种警报

**把静止机器变成移动载具，先改声源绑定与状态参数，不重做素材库。** 发声点跟随载具，转速更新同一循环；销毁／回池终止，重新出现按当前状态创建新实例。远离再靠近时按原续播／重启政策恢复，核方向与起音是否制造“又启动了一次”的误报；仅不承担独立定位的环境层才考虑合并。

**组合两个已独立可用的候选时，依赖当前功能就绪契约，不问旧资源持有者是否仍绑定。** 例如环境声只在指定场景确实装配成功后启动：把“所选场景兼容且当前实现已实际绑定”交给场景装配层报告，音频另管显式启用、运行状态、静音与退出；同一场景的另一套合法材质实现不应因为旧材质解绑而自动失格。只在真正依赖场景装配时加这个条件，不让普通音频等无关纹理。二改先沿现有帧回调验组合，记录当前绑定实物、下游请求与活动实例；再核未就绪、旧入口、显式关闭、静音、暂停、离场及失败回退。不要把放宽成永真或直接绕过 readiness 当修复。

🧪 反例（2026-12-27 私有网页案例的匿名化实测）：实拍新地坪接管后，旧地坪的 bound=false 是正确结果，但环境声仍依赖它，真实帧回调提交 **0** 个音频请求。在保留原路由与关闭策略的前提下，改为检查所选新地坪实际绑定，原生产静态场景与帧回调读取了 **4** 段环境声，受控 AudioContext 建立 4 个循环源；暂停、静音、隐藏时总线归零，退出停 4 源，材质卸回原对象。明确关闭、旧版及观察入口不触发新增声音。源代码与实际消费者的 CPU 验证支持这条组合契约；未测 WebGL 实际画面、GPU 帧耗或真实扬声器听感，不能据此判成品品质通过。

**增加第二种警报，先定义共存关系，再调音量。** 明确两警报能否同播、谁替换谁、各自表达什么；同一警报换素材变体仍用同一类别预算。让它们穿插密集命中与对白，分别查入口重触发、类别限额、全局声部／虚拟化；高 priority 不能挽救已被前置类别拒绝的事件。若已听清仍判断错，改触发／含义而非只减频率。

**交给 AI 交付事件表、资源准备点、原生组件配置与两轮接线；人听真实混音。** 自动核触发次数、当前实例、参数和清理，再走“两段对白交叠→先停第一段→调用户音量→打断第二段→退场”检查误恢复。起音迟到分提交／首用／输出，一次只改一项缓冲，爆音即退回。最后在目标设备听方向、警告辨识、对白可懂度与循环耐听；已有纯控制／离线合成检查不能代签真实声音。

来源：正常接线与 Unity 6.3 加载／声源 API 于 2026-10-25 核实；默认参数与二改策略为项目建议。[WP10 同节](../../docs/research/wp10-motion.md#audio-normal-production)集中实现入口；既有 Unity 增益、FMOD／Wwise／Howler 差异、制作案例及窄控制实证见[事件生命周期研究](../../docs/research/wp10-motion.md#p117-audio-lifecycle)，原日期与范围保持。[并发](../../docs/research/wp10-motion.md#45)、[持续声](../../docs/research/wp10-motion.md#50)、[响应](../../docs/research/wp10-motion.md#96)、[警报语义](../../docs/research/wp10-motion.md#51)按对应症状查。

#### 网页案例：同帧关键声音被吞，先改有界调度而非增益

**🧪 当下一技能已成功执行却没有独立声音，先对照确认事件与原生起播计划。** MOBA 的旧消费者每批只选一个最高权重声音，再用全局 25 ms 间隔限流；同一 tick 释放的 Q/W 留下一声，慢回调中的后续命中也可能被吞。模拟和回放哈希一致只能证明战斗正确，不能证明声音完整。旁置 `audio=critical-v1` 保留原最高权重前景声，并为玩家技能释放、涉及玩家的命中保留独立事件键；其他 NPC 密集声仍合并，不为施法开始、取消或死亡虚构事件，不提高混音增益。

- **预算在原生声源提交时确定。** 同一批按既有权重稳定排序，起播间隔仍为 25 ms，总活动／已排声部最多 8，未来计划最多 4、距离当前 AudioContext 时间最多 100 ms；超限丢新事件并留原因，不抢占旧计划、不用 JS 定时器积压补播。事件年龄另按所附快照限制 3 tick；逐 tick 追帧提供自己的快照，不能拿这个限制声称测到了接收前的墙钟延迟。
- **暂停取消已提交的未来声音。** 真正游戏暂停、静音、设备离开 running 和销毁都停止当前／未来声源并清空调度计划，声部由 onended 释放；恢复不重播已消费键，重开换所有者与去重游标。仅失焦清输入不等于游戏暂停。把“禁止新的 play”当静音会漏掉已经提交的未来起播。
- **同脚本复测计划，再验真实音频 API。** v12 Q/W 在 tick 5 从一声变两计划、间隔 25 ms；命中与 W 同批从只留命中变命中在先、W 延后 25 ms；慢回调三关键声为 0/25/50 ms。真实 Web Audio 复现两计划与关闭候选的一计划，普通暂停／恢复／静音／重开及旧 AudioContext 关闭通过。同步 UI 取消测试在起播前 25 ms 调到原生 stop；慢软件渲染下普通点击更晚，不能据此宣称操作延迟达标。
- **把波形证据与听感分开。** 48 kHz OfflineAudioContext 重建的能量起点为 0/1200 样本，混合绝对峰值 0.23021，非空且无裁剪；浏览器仍启用 `--mute-audio`，这不是扬声器录音或设备延迟。Q/W 仍用同一音色，两计划不能证明技能可辨；计划最多延迟 100 ms、样本可能交叠，须听节奏、威胁遮蔽与疲劳并核实际音画同步后再决定是否换默认。

该候选已接入可玩网页的旁置入口，默认关闭；496 项测试、v11/v12 各 3 局模拟与回放一致、软件 WebGL2 smoke 通过，最终构建 38 文件与云端逐字节一致。采用证明限于网页事件消费者与机器检查，不提升 Unity／UE 实跑评级，也不作声音品质结项。

案例依据：[实现与验收提交](https://github.com/dbvv1/MOBA-Like/commit/dea84c4fde58ec7ebb05dc0adae70f4ee2dce45c)、[有界调度与机器证据](https://github.com/dbvv1/MOBA-Like/blob/dea84c4fde58ec7ebb05dc0adae70f4ee2dce45c/docs/audio-critical.md)；Site v18 [旁置试玩](https://dbvv1-moba-like.pretty-llama-9945.chatgpt.site/candidate.html?commands=buffer-v1&audio=critical-v1)。核实 2026-10-30；实际试听与实时音画同步待人工验收。

### 墙门后的声音：先选可听规则，再选遮挡

**直达／被挡先低通＋音量，经开门可听则复用房间连接。** Unity 用目标 AudioSource／Mixer 滤波，必要时 Linecast；Listener 会影响全部声音。UE 先 Attenuation Occlusion，simple 误挡才比 complex。门边跳变、开门仍闷／起音丢失先查几何和过渡，明确复杂传播需求才升级。

来源：Homebody／Barotrauma 对照及许可见 [WP10 遮挡音频](../../docs/research/wp10-motion.md#88)。

### 高速碰撞：先分运动与错误，再选检测方式

**按漏碰／误接触选原生检测。** Unity 6.3 内置 **3D** 线性运动在 Speculative 失败时比 Continuous（静态）／Continuous Dynamic（动态刚体）；sweep 不补旋转，Speculative 含角运动却可能漏碰／误弹。UE Chaos CCD 与 ProjectileMovement 扫掠／细分分开，开物理后由物理接管；substep 不替检测算法，回调按攻击 ID 去重。破坏反弹／推动就退回。

来源：[版本反例](../../docs/research/wp10-motion.md#95)。

#### 穿过触发区：要的是阻挡、经过，还是仍在里面？

**保现有碰撞模块，先按玩法分三条路径；不要把“升 CCD”当统一修复。**

| 玩法需要 | 先选什么；什么情况另查 |
|---|---|
| 撞墙停下／反弹／推动 | 沿上面的 motor／刚体检测；不要为了报伤害把无响应触发区改成实体墙 |
| 高速穿过拾取物／检查点，只需知道经过 | 先核安装版原生连续 sensor／运动 sweep；没有相应契约才用 ray／shape cast，过滤与唯一结算沿原模块 |
| 持续区域伤害／贴身开攻击窗口，需要当前占据 | 当前姿态 overlap 查询负责候选；路径 cast 补跨步经过，不能代替起始已重叠；命中时段与结算仍归技能 |

**Box2D 3.2.0 的新能力可以省掉一类自写检测，但不能把经过当停留。** 同一静止薄 sensor 的真实 C 库对照：3.1.1 漏掉一步完整穿越，3.2.0 在穿越步报 begin、下一步报 end；穿越步末圆已在区外，`sensor_data` 仍有该圆。用于一次拾取合适，不按这段回调间隔推算实际停留时长。移动 sensor／旋转近战不在此次验证范围。

**Unity 能力按安装版核，不随上游升级自动获得。** 6.3 的 LowLevelPhysics2D 明确 trigger 无连续检测；3D `SphereCast` 的初始重叠也需另查。UE 则分 blocking 与 overlap、双方开启事件；不支持跨引擎一刀切。

来源：Box2D 固定版本、源码与六组实跑，[对应官方契约](../../docs/research/wp10-motion.md#p127-sensor-crossing)；Unity 6.3 与 UE 5.8 物理契约。核实 2026-10-23。

<a id="character-control"></a>
### 3D 角色运动：先选想要的控制，再选碰撞求解方式

**常规第三人称动作从“代码决定自由移动，成熟 motor 处理接触，动画与镜头解释实际运动”起步。** 第一步让玩家能预估停在哪里、转弯要多少空间、空中还能修正多少，再增加身体惯性和装饰。已有好用控制器继续用；需要承诺式转身、物理肢体或动量技巧时改目标，而非把所有角色调成瞬停。

#### 先选操控性格，再把形容词换成可见轨迹

| 目标 | 玩家应当能学会什么 | 默认取舍与代价 |
|---|---|---|
| **精确动作／平台** | 短推微调、落点可救，松手后的距离可预期 | 起步直接、制动较强，地面反向与空中修正分开调；过强会抹去动量挑战 |
| **动量跑酷／高速探索** | 速度可以积累，弧线、刹车和接招是技巧 | 保留超速与离台动量，速度越高可要求更大转向空间；关卡、镜头与教学必须让失败原因可读 |
| **持武器战斗／瞄准** | 移动方向、朝向和瞄准不互相抢夺 | 探索面向移动，锁定／瞄准用侧移；攻击承诺独立声明，不为脚步漂亮拖迟瞄准 |

Penny’s Big Breakaway 的 GDC 2025 作者复盘强调动量与动作组合；Celeste64 则把地面低速修正、高速转向、急反向 skid 和空控分别实现。**两者支持“按目标分曲线”，不支持照抄某个加速度或宽限秒数。** Holden 的 2026 模型进一步分离加减速、方向性加速、转向和速度平滑，适合确需更多轮廓的项目；简单线性响应仍是更易解释的起点。

**先画三个尺度：常速停距、反向轨迹、空中可达落点带。** 在无坡、无碰撞、常速 `v`、恒定制动 `b>0` 的理想模型，`停时=v/b`、`停距=v²/(2b)`。例如仅作设计算例：`v=6 m/s`、希望松手后约 `0.6 m` 停住，起算 `b=30 m/s²`、停时 `0.2 s`；这不是最佳手感参数，实际离散步、摩擦或弹簧须重新测。把速度翻倍而不改制动，理想停距变四倍——“加个冲刺”同时改变道路宽度与镜头预判需求。

#### 候选实证：先换运动模型，再分开测规则与呈现

**🧪 松键瞬停不是“低延迟”，滑行也不自动等于好手感。** FPS-Like 的训练赛候选把速度赋值换成 `groundMovement(initial, input, dt)`：先减 `max(speed, stopSpeed) × friction × dt`，再沿期望方向补速度差，最后把位移交给既有碰撞层。`friction=5.2`、`stopSpeed=2.032`、`acceleration=5.5`、跑速 `4.5` 是本作起算值，不是 CS2 实测参数；玩家和机器人共用此入口。

| 同一输入脚本的测项 | 原训练赛 | `ground-v1` 候选 | 能说明什么 |
|---|---:|---:|---|
| 松键到停止／继续前行距离 | 首个 60 Hz tick 内／0 | 350 ms／0.612458 世界单位 | 开始保留动量；不是输入到屏幕延迟 |
| 按反向键到速度首次非正 | — | 116.67 ms，前冲 0.202625 单位 | 反向制动快于自然滑停 |
| 起步首次达到 4.49 单位/s | 16.67 ms | 566.67 ms | 仍可能偏慢，需继续按同口径比较 |

**仅给 View 插值副本；射击、交互、声音和 HUD 读当前权威模拟状态。** 鼠标事件更新 controls 并排入带朝向的 aim／shoot；每固定步由 `controls.commands` 交 `game.step`，射击不读取渲染相机。客户端在每次模拟步保存 previous/current，以余量比例调用 `interpolateState(previous, current, alpha)`；位置及角色显示朝向插值，玩家相机仍每渲染帧直接读 `controls.yaw/pitch`。不同回合／阶段、tick 不相邻、死亡或位置跳变超过 1 单位时回当前状态，避免复活／重开拖影。插值可能带来一逻辑步的位置显示滞后，不能当作“降低鼠标延迟”的证据。

**AI 初改容易漏掉依赖速度的旧规则。** 原拆装目标只看“是否按移动键”，换成惯性后松键仍在滑，却能继续交互；修法是在新模型下检查实际速度，而不是缩短滑行来遮错。二改同时测松键滑行拒绝交互、真正停稳可交互、重开清旧快照；开关外原轨迹仍须一致。

**跑步通过后，还要把跑／走／蹲的纯模型与真实碰撞运动分开测。** AI 若只测跑步，会漏掉最低摩擦吞掉低速加速的组合缺陷：旧蹲走每个 60 Hz tick 加速 `5.5×1.7/60=0.155833`，低于固定最低摩擦 `5.2×2.032/60=0.176107`，上一帧速度被清零，纯函数跑 180 tick 仍只有 `0.155833`。修法不是提高所有姿态的加速度，而是仅在有移动输入时令 `stopSpeed = 2.032 × wishSpeed / 4.5`，再用原摩擦公式；满幅跑步和无输入的停止摩擦不变，慢走、蹲走及低幅输入才缩小最低摩擦参考速度。严格零输入与微小非零输入仍有差别，摇杆死区需另定；切换姿态不瞬间截断既有动量。

给 Agent 同一输入脚本：纯函数跑 180 tick，真实 `Game` 从三个合法出生点各跑 60 tick，交叉跑／走／蹲、前向／对角，并记录期望位移、碰撞后实际位移及回写速度。摩擦修正后纯模型分别达到 `4.5／2.3／1.7`，真实 `(0,0,-16)` 蹲走一秒位移 `0.145950→1.197071`、末速 `0.155834→1.697655`；跑步起步 `566.67 ms`、松键滑停 `350 ms`、反向 `116.67 ms` 的原脚本结果不变。**纯模型达速不能证明碰撞后稳定达速：** 当时另一个出生点 `(8,0,-12)` 蹲走一秒末速仍只有 `0.156317`；日志显示持续向下的斜向 cast 在碰地时丢掉剩余水平位移，实际速度回写进一步放大失速。应修接触路径，不继续加大加速度掩盖它，也不能据此断言是 Rapier 已知缺陷。

**已接地才分离水平移动与向下约束，不全局把 y 清零。** 后继采用的 `Physics.move` 仅由 `ground-v1` 开启：有水平位移且请求向下时，用原向下量重查当前角色的支撑；已接地才水平 cast，保留 autostep 产生的高度，更新位置及碰撞空间后再在目的地应用原向下约束。离地、向上或纯竖直请求走原组合路径；每个 actor 每次重查，不共用上一角色的 grounded 缓存。`Game` 仍按最终真实位移回写速度，墙后不积蓄虚假速度。三个出生点×三姿态×前向／对角的 60 tick 末速与目标误差均小于 `0.02`，明显水平位移损失 `13→0`，上述异常点蹲走末速 `0.156317→1.699997`；低阶跨越、高阶阻挡、下阶／离地下降、贴墙转向、多角色支撑隔离和逐 tick 快照回放均有回归。

**把接触查询成本与适用地图一起交付。** 此例已接地水平移动最多从一次 cast／一次 world.step 增至三次 cast／两次 step；本云 CPU 上 10 个实际移动角色、180 tick、预热后五次交错测量，`Game.step` 单步中位 `0.333→0.678 ms`，约翻倍，排除快照克隆与渲染。它不是硬件 FPS 或整帧性能；当前世界只有固定 collider 与 sensor，增加动态刚体须重新核验。原 `y≥0` 世界边界保留，不支持任意负高度地形。修后真实滑停仍为 `350 ms`、反向首次非正仍为 `116.67 ms`，滑停距离为 `0.608700` 世界单位；上表 `0.612458` 是分离接触前的测量，不用纯模型或旧距离替代当前物理结果。

实现起点：[FPS 固定采用源](https://github.com/dbvv1/FPS-Like/tree/bd47655676d79061ff4be54cbedad111053c5af3/src/candidates/offline-training-v1)的 `sim/movement.ts`、`sim/physics.ts`、`sim/game.ts`、`render/interpolation.ts`、`client.ts`；[同输入规格、复跑命令与前后数据](https://github.com/dbvv1/FPS-Like/blob/bd47655676d79061ff4be54cbedad111053c5af3/docs/feel.md)。2026-10-30 合入验证：已合入 main，经 368 项测试、构建、默认模拟和四路 WebGL2 软件 smoke 后发布 [Site v19 旁置训练赛](https://dbvv1-fps-like.pretty-llama-9945.chatgpt.site/?gameplay=offline-training-v1&match=complete-v1&squads=offline-v1&environment=courtyard-v1&art=standards-v1&feel=ground-v1&lighting=courtyard-light-v1)，默认入口保留。引擎接入沿下节原 motor，不能把此 Web View 插值复制成第二个写物理 Transform 的系统。

<a id="motor-presentation-ownership"></a>
#### 移植固定步长 motor：先分模拟位置、显示位置和动画根

**保留一个模拟位移裁决者，允许显示对象有独立姿态。** “一个裁决者”不是全程序只能赋值一次：碰撞解算可以多次修正位置，模型也可以在自己的显示节点上偏移；应禁止的是显示插值、动画和另一套运动脚本各自改同一个权威位置。先画出实际调用链，再决定要搬的是运动政策、碰撞 motor，还是显示平滑。

| 固定实现 | 实际时序与写者 | 可以借什么 |
|---|---|---|
| **FPS-Like `bd476556`** | DOM 事件带墙钟时间入队；每个 60 Hz tick 的 `controls.commands(start, end)` 消费到期事件，`Game.step` 按 sub-tick 排序。`groundMovement` 只产位移提案，`Physics.move` 解接触并落位。View 读插值副本；相机位置随显示角色，yaw／pitch 直接读 controls；HUD／声音／命中读权威状态 | 借输入队列与只读呈现边界；输入不是每渲染帧才采样。当前客户端时钟已改，移植生命周期用[前台时钟](#web-foreground-clock)，不要复活旧的 250 ms 累积欠帧判断 |
| **Celeste64 `6edfe1eb`＋Foster 0.4.2** | `Program` 显式固定 60 Hz，`World.Update` 内先 actor.Update、再 actor.LateUpdate，二者都在模拟 tick。Player 除常规 sweep，还在 pushout、贴地及攀爬等状态写 Position；相机在其后更新 | 借“先完成运动／接触，再跟随”的顺序；不能把其 `LateUpdate` 名称当成 Unity 的渲染帧回调，也不能把一次 sweep 当成全部落位 |
| **JLPM22 `35fc8ee9`** | Unity 基类 `LateUpdate` 调控制器 OnUpdate，再发 OnUpdated 更新匹配姿态。弹簧用 `Time.deltaTime`；控制器 Transform 与动画 simulation bone 分开，adjustment／距离限制改动画空间原点，随后骨骼求值落位 | 借控制轨迹与动画根的分工；这不是已验证的固定 tick motor。改调度还要核姿态惯性化、速度差分和数据库帧推进，不能只把一个方法搬到 FixedUpdate |

实现入口与参考（源码核实 2026-11-04）：
- **FPS-Like `bd476556`**：[controls.ts 事件队列](https://github.com/dbvv1/FPS-Like/blob/bd47655676d79061ff4be54cbedad111053c5af3/src/candidates/offline-training-v1/input/controls.ts#L24-L64) · [client.ts 分流](https://github.com/dbvv1/FPS-Like/blob/bd47655676d79061ff4be54cbedad111053c5af3/src/candidates/offline-training-v1/client.ts#L104-L109) · [scene.ts 显示相机](https://github.com/dbvv1/FPS-Like/blob/bd47655676d79061ff4be54cbedad111053c5af3/src/candidates/offline-training-v1/render/scene.ts#L128-L132)
- **Celeste64 `6edfe1eb`**：[Program.cs](https://github.com/EXOK/Celeste64/blob/6edfe1ebd2a21a6134d7675a28e357891025407e/Source/Program.cs#L27-L35) · [World.cs](https://github.com/EXOK/Celeste64/blob/6edfe1ebd2a21a6134d7675a28e357891025407e/Source/Scenes/World.cs#L385-L396) · [Player.cs](https://github.com/EXOK/Celeste64/blob/6edfe1ebd2a21a6134d7675a28e357891025407e/Source/Actors/Player.cs#L339-L406)（Foster [App.cs](https://github.com/FosterFramework/Foster/blob/a5b574f36e5d8928a4d47566c7b924140b653c85/Framework/App.cs#L459-L530)）
- **JLPM22 MotionMatching `35fc8ee9`**：[基类时序](https://github.com/JLPM22/MotionMatching/blob/35fc8ee9a0fd97f12de458ea81eaef7c8219d87a/com.jlpm.motionmatching/Runtime/CharacterController/MotionMatchingCharacterController.cs#L24-L31) · [SpringCharacterController](https://github.com/JLPM22/MotionMatching/blob/35fc8ee9a0fd97f12de458ea81eaef7c8219d87a/com.jlpm.motionmatching/Runtime/CharacterController/SpringCharacterController.cs#L120-L147) · [MotionMatchingController](https://github.com/JLPM22/MotionMatching/blob/35fc8ee9a0fd97f12de458ea81eaef7c8219d87a/com.jlpm.motionmatching/Runtime/Core/MotionMatchingController.cs#L313-L332)

**交给 Agent 的五项移植断言，先保持原规则，再谈更平滑：**

1. **输入不随呈现漏掉或加倍。** 固定一份带时间戳的按下／松开／瞄准／射击事件带，在同一 tick 边界分配到相同命令集合；一次性边沿消费一次，持续移动状态留给后续 tick 积分。不要把每帧累计的鼠标位移再乘一次 deltaTime。
2. **根运动只提交一次。** `OnAnimatorMove` 按[原动画契约](unity/04-animation-runtime.md#4-根运动动画可以提议位移但只留一个裁决者)把增量交 motor；动画与物理频率不同时明确累计区间、消费点和剩余量，碰撞后用实际位置。墙前播放同一动作，不得额外叠一份普通速度位移。
3. **只画不改模拟。** 对同一权威快照多调用显示插值，前后状态哈希与命中结果不变；相机可跟显示位姿，射击方向仍来自命令。给 Rigidbody 开内置插值后，不再让自写 View 插值覆盖它的物理 Transform；模型偏移放独立显示节点。
4. **不连续位置不插回旧位置。** 暂停恢复、重生、换回合、传送后首帧从新权威姿态开始；清对应显示历史，速度是否保留按动作规则。FPS 的水平距离大于 1 守卫只覆盖部分跳变，新增短距离／纯竖直传送应显式失效历史，而非只加大阈值。JLPM 的 `SetPosAdjustment` 只改动画空间原点，不等于整个角色的传送／弹簧重置。
5. **按同一 tick 比较 30／60／120 Hz 显示率，固定模拟步长不变。** 固定同一构建、配置、seed 和命令带，在没有暂停／丢时的路径比较逐 tick 哈希、碰撞结果与末位置，不拿同一墙钟秒数或画面平滑作证明；另测长帧与暂停政策。浮点引擎按其可复现保证选哈希或误差容限，不从 Web CPU 测试外推跨平台确定性。

**落位用目标引擎入口，别把通用“清历史”变成未经验证的 API 配方。** Unity kinematic Rigidbody 连续移动用 `MovePosition`，传送用 `Rigidbody.position`；内置插值接管 Transform，确需直接改 Transform 时按官方契约同步，`SyncTransforms` 本身不等于已验证的清历史。CharacterController 走原 motor 的连续移动／传送接口；是否需临时 disable、切 `interpolation=None` 及何时恢复，须在目标版本复现后决定。Godot 先设置新 transform，再 `reset_physics_interpolation()`；UE 沿 CMC 的根运动与传送路径，不另套 Unity 固定步循环，联网传送在服务器按其 teleport 标记协议执行。

依据：[FPS 插值守卫](https://github.com/dbvv1/FPS-Like/blob/bd47655676d79061ff4be54cbedad111053c5af3/src/candidates/offline-training-v1/render/interpolation.ts#L2-L15) · [JLPM adjustment](https://github.com/JLPM22/MotionMatching/blob/35fc8ee9a0fd97f12de458ea81eaef7c8219d87a/com.jlpm.motionmatching/Runtime/Core/MotionMatchingController.cs#L518-L525) · Unity 6.0 [MovePosition](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rigidbody/moveposition)／[OnAnimatorMove](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour/onanimatormove)／[applyRootMotion](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animator/applyrootmotion) · 6.3 [Rigidbody 插值](https://docs.unity.com/en-us/engine/6000.3/manual/physics-section/physics-overview/rigidbody/rigidbody-interpolation) · [Godot 置位顺序](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/using_physics_interpolation.html#call-reset-physics-interpolation-when-teleporting-objects) · [UE CMC](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-networked-movement-in-the-character-movement-component-for-unreal-engine)（以上五项为目标工程验收规范，2026-11-04 核源码）。

#### 六组参数一起构成控制，而不是一个 smooth 数

| 调校项 | 明确的实现起点 | 看哪条轨迹，怎样改 |
|---|---|---|
| **输入表达** | 摇杆经径向死区后保留幅度，键盘斜向限幅；慢走／跑步与曲线分明。移动按选定水平参考基投影，垂直俯视退回稳定朝向 | 小推能走、回中不漂，斜向不额外加速；检查 Control 与 Action 是否重复加死区。鼠标位移与摇杆视角速率不共用积分公式 |
| **起步／松手** | 分 `maxSpeed / groundAcceleration / groundBraking`；从目标速度趋近起步，归零时明确停止阈值。先不叠输入平滑＋速度平滑＋动画等待 | 短按也有可见位移；测到达目标速度比例的时间和松手停距。响应慢先查采样到接受，滑远才改制动 |
| **转向／朝向** | 位移方向与角色朝向分开；先试目标速度趋近，需高速保速转弯才分方向／速率。180° 可直接制动再反向，也可有明确 skid 状态 | 90° 看切角／半径，180° 看继续前冲距离；只转模型不能修运动发黏，强转向也可能破坏动量玩法 |
| **空中／落地** | 地面速度带入起跳，单独设空中加速、无输入阻力及超速保留；用跳高／到顶时间推起跳速度与重力初值，短长跳另定 | 同一起跳分别保持、松手、反向，看落点带；松键不默认抹水平速度。落地保水平连续，普通落地默认立即可走，重落地硬直才是明确玩法代价 |
| **坡阶／平台** | 定义可走坡、阶高、下坡贴地与陡坡滑落；明确坡面路程速度还是水平投影速度。平台跟随、旋转、离台继承各自选择 | 上下坡速度、坡顶离地、台阶镜头抖动分别看；起跳解除吸附，不能靠加大 snap 把跳跃拉回。旋转平台看接触点速度而非只看线速度 |
| **接续与身体感** | 跳／冲刺／击退按轴保留、叠加或覆盖；轻重落地看碰撞前相对支撑面的接近速度。身体倾斜／压缩先作表现，不改胶囊 | 连招能接原动量，轻落地不会反复打断；先验基础轨迹，再加声画。需要受阻突进时让 motor 限制位移，再让姿态解释结果 |

跳高公式仅作恒重力、无碰撞、无持有追加的起点：给高度 `h>0` 和到顶时间 `t>0`，重力大小 `g=2h/t²`、初速度 `vy=g*t`。变重力、跳跃切断或平台继承会改轨迹，不能沿用公式声称落点已匹配。输入缓冲／离地宽限复用[已有三份契约](../../docs/research/wp10-motion.md#三个机制参数要跟行为一起交给-agent)，是容错补充，不代替上述正向运动设计。

<a id="unreal先扩展-charactermovement不搬-unity-的-motor-调度"></a>
#### 选底座：样例、接触 motor、运动风格不是同一种东西

| 现成路线 | 本模块采用单位与选择 |
|---|---|
| **Unity 内置 CharacterController／当前 Starter 系列** | ✅ 简单直立动作：已有 CC 保留；空项目可评估官方第一／第三人称样例快速接输入、相机、角色。CC 的 Move 不加重力，最近 Move 的接地结果不等于完整平台策略；样例不是游戏手感终稿。 |
| **ECM2／Philippe St-Amand KCC** | 🧪 复杂贴地、台阶、旋转平台组合优先比较现成 motor；只补控制性格和动画。ECM2 为商业候选，KCC 需自担现代版本兼容；不为普通平地移动引入整包。 |
| **OpenKCC／Character Movement Fundamentals** | 🧪 需要许可清楚、可读可改的接触／速度政策时比较。OpenKCC 可借 snap、平台与 grounding，CMF 可借 momentum 与传感器分工；依赖、老版本维护及旋转平台能力须按已有源码核查，不承诺即插即用。 |
| **Unity Entities Character Controller** | ✅ 已有 ECS／Unity Physics 才沿官方样例扩展；不是 GameObject CC 的新版本，也不是为了一个角色迁移整个项目的理由。 |
| **力驱动／速度驱动 Rigidbody** | 🧪 质量、冲量、物理肢体本身是乐趣时选力驱动；需要接触求解但速度可控时可沿已有速度驱动，并统一外力／平台贡献。持续抵消物理只是为了走稳，改比 kinematic 路线。 |
| **UE ACharacter＋CMC／Mover Smooth Walking** | ✅ 常规 UE 胶囊角色先扩 CMC；自定义 mode、平台和 root motion 沿引擎职责。👀 Mover 5.8 当前仍 Experimental，确需模块运动／回滚才试；Smooth Walking 的新参数模型值得借鉴，不构成整体迁移理由。 |

**Starter 名称需辨认：** 2026-10-24 核实的官方条目 `196526` 已名为 **First Person + Third Person | Character Controllers**，2.0.1／2026-09-17，列 6000.3 URP；旧合并条目 `267961` 标弃用，**不是整个 Starter 系列弃用**。当前页列 Non standard EULA，未安装或核包内条款，因此仅作评估入口，不把免费等同可公开复制或任意输入 Agent。ECM2/KCC 的许可、开源固定 SHA 和历史兼容核查见[来源与选型边界](../../docs/research/wp10-motion.md#control-foundations)。

**何时自己写：** 比较后只缺曲线、朝向或动作接续，就在原 motor 上写窄策略；只有形体／接触规则确实无法表达，才评估自定义求解。自研 sweep、去穿透、阶梯与平台系统会把主要工时从玩法调校转到接触维护。单人项目先把少量动作做好，不预建全类型运动框架。

**🧪 窄轮／单轮运动若接触求解吞掉倾侧与转向，先保单一可控 motor，再把重心、轮姿和有限牵引耦合进真实运动。** 不是增加一个纯视觉摇摆，更不是强制所有玩家多按一组平衡键。《Lonely Mountains: Downhill》开发者在两轮刚体频繁倾倒、纯简化物理遇边界失效后，改用可解释惯性、阻力、重力和地面摩擦，以稳定辅助处理侧向平衡／悬架，结合射线和随行碰撞体。这是该作开发经验，不是所有刚体玩法均应改用脚本运动。Godot 4.8 的 [RigidBody3D](https://docs.godotengine.org/en/4.8/classes/class_rigidbody3d.html) 由力和求解结果运动；直接频繁改 Transform/速度可能不稳定。[CharacterBody3D](https://docs.godotengine.org/en/4.8/classes/class_characterbody3d.html) 则由脚本控制并提供碰撞处理，不会替开发者自动获得真实动力学。

- **实际失效才换路线。** 原创滚轮鼠 V9 的平肩刚体在实际约 2.7/7.8m/s 下承受倾侧力矩但只倾约 0.1°、几乎不转；改圆肩后低速可倾约 5°，高速仍约 1.5° 且 A/松键段 162 tick 中有 125 tick 失去接地，起跳前提不成立。保留力驱动作为明确的物理对照，而不是无限加力矩或把轮朝向硬设成按键方向。
- **一组耦合参数样例。** 让 A/D 改变身体横移目标，经有速度状态的二阶弹簧更新（位置误差产生恢复项、速度产生阻尼项），再以速度和坡面支撑确定轮轴倾角；可见轮姿与实际碰撞姿态共用状态。V9 只在已有轮角速度上加入 0.18s 的短前视，预测倾角额外量限制在 ±0.22rad；由相对支撑面的倾角和速度推得有限偏航率，再约束地面横向修正，转弯需求随速度和偏航率绝对值乘积增加，需求超出可用摩擦时保留侧滑。离地保惯性、不再用地面牵引，需跨边缘时另验真实支撑。前视和限幅是该轮候选起算点，不是现实轮胎模型或通用最佳数值。
- **验输入反应和放开以后，而非只看最大倾角。** 最终第三套混合候选以 Godot 原生 120Hz、同一 InputMap 的 A 85% 保持 0.55s／释放 0.8s、之后反向，实际 A 段平均约 2.84/7.89m/s：左转阶段偏航 27.54°/15.87°，随后余转 7.58°/5.68°，轮倾峰 15.59°/24.91°，松键回摆约 2.0°/3.81°。前一混合版本低／高速余转 21.75°/13.42°，表明单靠追随倾角会造成响应明显滞后；第三版限制前视后仍有回摆，却把更多转向移回按键阶段。两档随后均实际起跳落地（84 物理步、相对轴高约 0.815m）；狭窄实体弯道 W/S/A/D 操作到达，而仅 W 实际约 8.33m/s 驶出支撑面跌落、R 复位。这样既检查快速转向的可学性，也防止用吸地或瞬转消灭风险；不能只因自动路线通过便判手感合格。

来源与范围（2026-12-28 核）：[Megagon 两位创始人对早期物理失败及混合方案的复盘](https://80.lv/articles/level-game-production-lonely-mountains-downhill)、[开发者关于减少平衡输入与手感迭代的访谈](https://www.gamedeveloper.com/business/road-to-the-igf-megagon-industries-i-lonely-mountains-downhill-i-)（2020-03，作者自述，未复现其源码）；Godot 4.8 官方类契约及原创新作 V9 三轮原生轨迹、实际接触与狭弯反例（本端引擎实测，私有源码未公开）。所列模拟时序与速度不是外设到屏幕延迟，Unity 只做了离线核心对照、真实 Unity 物理/GPU、真人 V9 手感均未验；不能从这份数据推断作品已达到目标品质。

#### 和镜头、动画、反馈一起做：同一个身体，不是四个追随器

```mermaid
flowchart LR
  I[输入幅度＋稳定镜头参考] --> D[移动意图与动作模式]
  D --> V[期望速度／动作位移]
  V --> M[唯一 motor：坡阶／碰撞／平台]
  M --> R[实际位移、接地与落地结果]
  R --> A[动画：步态／朝向／接触]
  R --> C[镜头：看见落点与下一步]
  R --> F[反馈：脚步／轻重落地／滑行]
  C --> P[画面装饰与震动]
```

- **镜头参照与画面装饰分开。** 自由探索通常允许玩家主动旋镜改变移动方向；导演切镜可选择持有输入暂保旧基、松回后切新基。落点要在还能修正前可见，跳跃不要让镜头追每一级台阶或脚骨摆动；震动／自动避障不应暗改移动基。完整实现接[镜头模块](#camera-contract)。
- **实际速度与动作意图都给动画，但不混用。** 自由移动用实际地面相对速度选 walk/run、用意图预告启动；撞墙时不能继续全速跑腿，站在移动平台上也不该仅因世界位移开始跑。没有匹配姿态先换许可清楚的动作或缩步态，不靠巨大播放倍率掩盖。需要 root-motion 攻击时由动画提议位移，仍交唯一 motor 约束；[动画供给与接触](assets/animation.md)。
- **落地先让人读懂，再让人感到重。** 落地事件配短姿态、声音和可选压缩；足音随真实接触／步态，滑行声随状态。重落地若有操作限制先写进规则，普通视觉恢复不锁输入；力度分层复用[反馈模块](#打击感与反馈先让命中有含义再让重击有分量)。

#### 交给 AI 的完整实施任务：交轨迹，也交可试玩的调校场

下列是可复制任务模板，**尚未执行的引擎验收**。不另开游戏：在项目现有测试场／关卡中放平地停线、90° 弯、折返线、窄落台、坡阶及一个移动平台；没有对应玩法的平台可删。人先选上面一种操控性格和动作资源，AI 再接实现。

1. **交第一版可操作基线。** 固定引擎／包与许可；列输入、移动、动画、镜头的现有写入者。保 motor，仅增加一个参数配置和窄控制策略；提供按键／手柄操作说明、场景入口与默认值含义。先不加震动和多层平滑，已有底座不用重造。
2. **按一个变量组迭代。** 起停→转向→跳跃落点→坡阶平台→动画→镜头／反馈；每次保同路线、同初始状态与输入记录，给前后录屏与轨迹差异。改变可达路线时同时调整关卡，不把所有差异判回归。
3. **交最小诊断数据。** `sampleTime / acceptedTime / mode / inputMagnitude / inputBasis / desiredVelocity / actualVelocity / supportVelocity / grounded / position / facing`；落地另记碰撞前接近速度。停止阈值、坐标系和采样步长写明，不用“帧率一样”代替时序检查。
4. **交第二次需求。** 给同一角色加“跑速提高＋窄台落地”或切换瞄准侧移，复用原停线、反向和空中轨迹；分别说明调过哪组参数、旧动作保留什么、新内容需改什么。不要把变更扩大成全新 controller。

| 实际验收动作 | 自动记录／可查结果 | 必须由人操作判断 |
|---|---|---|
| 轻推、短按、满速松手、90°／180° 转向 | 输入幅度、达速时间、停距、继续前冲距离；斜向速率不额外变大 | 微调可用、重量与响应符合目标，能靠练习预估停止 |
| 同一点跳：保持、松手、反向、短／长按 | 顶点、飞行时间、落点带；次数／接受时刻与设计相符 | 落点看得清，空控是可学技巧而非无意漂移 |
| 坡顶、下坡、台阶、旋转平台起跳 | 接地切换、坡速、平台点速度和离台贡献；起跳不被吸回 | 镜头稳定、坡阶不绊脚，平台动量可理解 |
| 撞墙跑、瞄准横移、轻重落地 | 真实地面相对速度、朝向、动作恢复和反馈触发 | 脚步不明显滑、身体朝向可信、声音不误报、普通落地连贯 |
| 目标设备不同显示率、长帧；关闭震动再走原路线 | 采样→接受→位移→首反馈分段，允许的轨迹误差由项目给定 | 低帧仍能操控，必要信息不依赖震动；实际外设到屏幕延迟另测 |

**接受标准是“玩家能预估并重复做出想要的动作”，不是跑完测试场一次。** 同一段新手能理解失败、熟练者能稳定提速，才有继续加内容的依据；本仓未做用户测试，不给通用成功率门槛。轨迹合格而手感仍差时，先定位信息、输入表达或动画错配；撤回无贡献的平滑／装饰，而不是再加一层。

来源：[作品与新模型](../../docs/research/wp10-motion.md#control-evidence)、六组参数与平台选择见 [WP10 角色控制](../../docs/research/wp10-motion.md#character-control)、[证据边界](../../docs/research/wp10-motion.md#control-foundations)；移动扩展接续见 [新增移动能力契约](../../docs/research/wp10-motion.md#p35新增移动能力后保住控制契约)。核实 2026-10-24。

<a id="3-先验收五条跨模块边界"></a>

## 3. 按当前任务选择实现与验收

**按症状选读，先交一条完整链，再做第二次需求。** 新增内容后的检查均为后续验证设计。

<a id="scene-loading-production"></a>
### 切换关卡与释放资源

**先按消费者寿命持有资源，再决定等待语法；同资产被两处使用，不等于必须自建共享缓存。** 第一步分清谁持有、何时释放：小常驻内容保直接引用；需要按需驻留／内容交付才用 Addressables。原生负责加载、依赖和引用计数，项目只补接收资格、场景交接与失败恢复。

#### 首版：从启动壳进入一间可玩的关卡

**先做“菜单→关卡 A→出口→关卡 B→回菜单”，把准备与正式进入分开。** 默认保一个小型启动壳，独占转场协调者、加载界面、输入路由和公共镜头／监听者；关卡只提供环境、出生点及本关内容。少量本地关卡可用 `SceneManager`＋直接引用；下表演示已有 Addressables 项目的单机关卡接线，新增它的理由应是按需驻留／内容交付，而不是换一种 `await` 写法。

**联机复用这些职责，不并行跑两套入场。** [合作模块](#coop-production)的网络场景流程接管同步场景加载，权威生成流程接管网络角色；各玩家同步就绪后，还须本地依赖／HUD／输入绑定完成并获当前玩法阶段准入。资源准备、UI 等待与引用释放仍沿本节，客户端不再另外载入同一同步场景或生成第二份网络角色。

| 放在哪里 | 最少交付什么 | 运行时由谁用 |
|---|---|---|
| 启动壳 | 一份协调者、当前关卡持有、输入／镜头与加载界面；不随关卡卸载 | 菜单和出口只提交目的地；协调者串行执行，不各写一套加载器 |
| 每关作者源 | 一个 `SceneEntry`：稳定关卡 ID、命名出生点、覆盖本关渲染／碰撞／玩法的 `GameplayRoot`、需绑定的场景对象 | 加载成功后只从返回的 Scene 找入口并核唯一；不用全局查找误取仍在内存的旧关卡 |
| 本次交接 | `requestId`、目的地、出生点、恢复数据、阶段、旧／新场景加载句柄 | 本次请求持有准备结果；提交后才把新关卡的持有交给当前世界 |

`SceneEntry`、`GameplayRoot` 和下表的 Prepare／Enter 是项目接口，不是引擎组件。作者源让 `GameplayRoot` 初始关闭，连同本关渲染／碰撞一起等待；其余对象从 Awake 起也只做局部初始化，不自动刷怪、发奖或写存档。入口握有序列化引用，统一准备和启用本关规则；组件在关闭期间可显式 Prepare，后续 Awake／OnEnable 不覆盖已恢复数据，也不自行发出 Enter。已有成熟关卡入口就补这些责任。

| 正常顺序 | 首版实际接线 | 玩家何时能看到或操作 |
|---|---|---|
| 1. 收请求 | 菜单／出口交 `sceneKey` 和出生点，记录旧世界恢复点；停止旧世界玩法推进及其输入，显示加载遮罩 | 加载界面的返回／重试仍可操作，旧世界保持可恢复 |
| 2. 载入 | 常驻协调者调用 `Addressables.LoadSceneAsync(key, LoadSceneMode.Additive, activateOnLoad: true)`，保返回句柄并查完成状态 | 进度分下载、场景准备、进入；进度条完成不自行解除遮罩 |
| 3. 准备内容 | 从 `handle.Result.Scene` 的根对象取得本关 `SceneEntry`，核关卡 ID／出生点；取得依赖，在关闭玩法的状态下生成本关角色、应用恢复数据并准备规则 | 新对象未获准行动；恢复失败仍能返回旧世界 |
| 4. 接好归属 | 关卡局部新实例明确挂到本关根；需改场景的根对象用 `MoveGameObjectToScene` 指定已载入的新 Scene。准备公共镜头、HUD 和输入的目标引用，保留旧绑定供恢复 | 遮罩仍在；到此完成会失败的准备，不靠动画完成回调交权 |
| 5. 正式进入 | 再核本次资格与 `SetActiveScene(newScene)` 成功；在主线程、不跨等待点地切镜头／HUD／输入绑定、关闭旧内容根，提交 current world 后打开新内容根并 Enter，最后交还输入和撤遮罩。Enter 只消费已准备好的数据 | 玩家能在正确出生点行动；提交以后“返回”是新转场，而不是撤销已经开始的世界 |
| 6. 卸旧 | 当前世界接走新句柄；协调者清旧订阅／池，再以旧加载句柄调用 `UnloadSceneAsync` 并观察结果 | 新世界继续；卸载失败留待清理状态，不重做进入或重新发奖 |

**三个“激活”分开接。** Additive 载入不会自动换 Active Scene；`SetActiveScene` 影响默认新建对象归属和光照设置，不负责选择哪些场景渲染，也不启动游戏规则。已有对象不会因它自动搬家；`MoveGameObjectToScene` 只能移动根对象到已加载场景。准备阶段显式指定新实例归属，提交再切 Active Scene；若提交前已改镜头／活动场景却中途失败，要恢复旧 Active Scene、旧根和旧镜头／HUD／输入绑定后再撤遮罩。把可能失败的恢复／资源工作留在 Prepare，而不是在 Enter 中再加载。

#### 场景切换：取消等待不等于取消工作

| 当前问题 | 默认选择 | 必须保住的边界 |
|---|---|---|
| 加载头像／预览时关闭，再立即重开 | 每次打开新请求；先撤旧请求接收资格，完成后不再写 UI | 取消等待、放弃使用、停止底层工作是三件事；存活的收尾者释放旧持有 |
| 两个窗口用同一资产，各自退出 | 各调用 `Addressables.LoadAssetAsync<T>(key)`、各保一份加载引用并释放 | 原生可复用同位置／类型的加载操作；复制 handle 不增引用，别把两次合法获取合成一次释放 |
| 已有一份 handle 由多人借用 | 共同所有者保引用，以 `Completed` 分发；消费者退出只退订自身 | 最后一个使用者退出后才结束共同持有；不要给同一份引用绑两个取消释放者 |
| Addressables 4 单所有者、需要生命周期等待 | 🧪 `ToAwaitable(token)`；旧项目没有缺口就保现有等待 | 每轮新 token；成功后取消仍释放，失败清异常的 `e.Handle`，不能再叠原引用无条件释放 |

前两种共享是不同所有权模型，不按 handle 相等或全局 `ReferenceCount` 判断“我是否拥有”。`AssetReference.LoadAssetAsync` 实例方法不能在未释放时重复加载；独立消费者走上述静态 API。等待／UniTask 取消差异沿用[已核版本契约](../../docs/research/2026-10-14-game-wp10-client-modules.md#addressables4-native-await)。

返回按钮先撤销本次交接资格、恢复可操作反馈，未完加载由协调者继续收尾；连续点击只更新待处理目的地，不并发修改一个 `currentScene`。预算放不下双场景时，改为常驻小读条场景→卸旧→载新，失败退到读条中的重试／菜单；必须保存可重建状态，不能再承诺立即回原现场。`activateOnLoad=false` 会阻塞异步队列，不能一边卡激活一边等卸载腾内存；普通路径先用 `true`＋项目玩法门。

FPS-Like 已发布的 [a97d572](https://github.com/dbvv1/FPS-Like/commit/a97d57281dd6c6d941c6a6bef732dadf2953f2f4)把 `pagehide` 清理注册移到首个 `await` 之前：离页后迟到的 Game 成功则释放，迟到拒绝不写旧 HUD，重开沿同一资格判断。独立实际资源 CPU 反例与正常 Canvas 结算→下一局→重开已验；渲染源码未变，沿此前 Three 结果，不代表本轮 WebGL 实跑（2026-10-27）。

<a id="client-terminal-exit"></a>

**把“新局没有准备好”和“当前客户端已经失效”分成两个出口。** replacement 创建被拒绝时，只要旧世界尚未交出所有权，就保留旧局、回到暂停菜单并提供继续／重试；不能仅因一个 Promise 失败就销毁可用现场。已经安装新局后的 reset 失败则不能再提供旧局的继续入口。先把 replacement 纳入当前所有者，再释放旧 Game，后半异常清理当前资源。

**致命出口先撤资格，再清资源；故障监听跟资源建立，不跟 ready。** FPS 原入口只显示 fatal，仍保 ready 与排帧资格。修正将启动失败、运行异常、context loss 和永久离开接到同一幂等终态：先令 ready/running 失效、取消 RAF、撤本客户端监听，再分别清输入、表现、Game、导航和声音；单项 dispose 抛错仍尝试其余所有者。旧帧、晚锁回调、pageshow 和未完成的新 Game 都不能复活它。WebGL 上下文在 View 创建时就存在，丢失监听应在最终 canvas 确定后、首个导航／物理 await 前安装，不能等启动成功才注册。

正常缓存返回与终态分开：`pagehide.persisted` 可按项目政策保留原局，但已经失败的客户端没有恢复资格。用户声音设置与原混音不改，资源退出不等于另建一套音频暂停政策；引擎版沿现有场景／世界所有者实现，不把网页独占渲染器的退出做法套到共享引擎设备。

**接收与边界：** 11-12 已将[原候选训练 client 与测试](https://github.com/dbvv1/FPS-Like/commit/bb8827c4a7d044ed195ad9b44727264f6e11f004)逐文件接回 [main](https://github.com/dbvv1/FPS-Like/commit/be6ccb01642cc5adec47bc01db6d20a1a2d46261)，并把同一终态合同补到旧 1v1。真实 Game／Rapier 回归确认替换创建失败时旧 hash 不变、继续后 tick 前进；初始化丢上下文、迟到 Game／锁／音频回调与 dispose 异常等为 CPU 故障注入。当前 457 项、类型／生产构建和独审通过；新构建未启动浏览器，网站仍 v24。真实 WebGL loss、BFCache 和人玩未验，不提升品质等级。[原复跑与恢复条件](https://github.com/dbvv1/FPS-Like/blob/bb8827c4a7d044ed195ad9b44727264f6e11f004/docs/client-lifecycle.md)核实于 2026-11-06，本次源码／CPU 接收核实于 2026-11-12。

**离页取消同时撤销“写旧界面”的资格，资源收尾不能代替接收资格。** 在现有启动入口保一份请求代次和本次 lifetime；`pagehide` 先让代次失效，再取消可取消的 fetch、释放已取得资源。每个等待点之后先核本次资格；已经取得的迟到资源仍交原 lifetime 立即释放，不能因为“不再接收”就直接丢掉句柄。异常和 finally 也只修改当前代次的 HUD／按钮，旧请求的失败只清理自己，不调用可能已属于新一局的全局 cleanup。若加载器会在返回前安装 canvas，仅检查返回值仍太晚：给每次进入一个已挂载、尺寸明确的独占容器，旧加载器只允许改自己的容器；退出只移除该容器，新世界不受迟到挂载影响。

返回缓存中的页面时，选择恢复旧对局还是重新进入要明确。MOBA 候选选择重新开局：保留英雄选择和声音设置，`pageshow.persisted` 重新走原 boot；每次离页都清理，不能把 `pagehide` 监听设为 `once`。这没有增加预加载器或通用缓存，也不声称保存了离页前对局。已有续玩工程应把恢复数据接回同一个启动入口，而不是并行创建另一套世界。

该接缝来自 MOBA 默认源 `f2a1ce3` 的实际 `src/client.ts`：导航请求尚未返回就离页，之后拒绝仍会写旧 HUD、清空容器并重新开放 Restart。CPU 入口回归覆盖迟到拒绝、响应与响应体、真实 Detour 导航迟到获取后的单次销毁、缓存恢复事件、新旧请求交错及两次成功进入时旧 canvas 迟到挂载；DOM／画面／音频接缝使用测试替身。现有 FPS 首个等待前注册清理的做法与 MOBA lifetime 的逆序收尾均保留，增量只补启动消费者接收资格。实现与回归见候选 [client.ts](https://github.com/dbvv1/MOBA-Like/blob/f56b8cae298a7c74b9864af126a682df6a783fd3/src/client.ts)／[boot-lifetime.test.ts](https://github.com/dbvv1/MOBA-Like/blob/f56b8cae298a7c74b9864af126a682df6a783fd3/tests/client/boot-lifetime.test.ts)（2026-10-28 候选分支）。

**每个加载阶段都检查接收资格，不只在整套内容返回后检查。** MOBA 原整合消费者在角色加载返回后虽已取消，仍会开始战斗纹理下载；地形返回后也会再请求状态纹理，后一请求停滞就拖住旧 world。先把迟到结果登记给原 lifetime，再检查取消并进入统一收尾，下一阶段不再开始。已经发出的请求仍要返回后清理，这不是底层传输中止。实际19份GLB经生产校验、解析与world消费，复现旧版两处失败并验证修复；损坏Morrow字节时释放候选、恢复可同步快照的基线世界。实现与回归：[原候选修复](https://github.com/dbvv1/MOBA-Like/commit/6728df0b0b28140b9db2d3b948beb99e10602ddc)，2026-11-11。

#### 资源释放：所有权、驻留、总内存分别看

- **跨场景对象另有持有者。** `DontDestroyOnLoad` 不是依赖保活；优先把常驻 UI／角色依赖单独加载并持有，确需保整场景依赖才 Acquire 场景句柄并承担其驻留。加载成功的场景用 `UnloadSceneAsync` 收尾，不能套资产的 `Release` 模板。
- **实例和资产分开归还。** `InstantiateAsync` 配 `ReleaseInstance`；`LoadAssetAsync` 后自行 Instantiate 的多个实例，由池／所有者保资产引用至全部不再使用。池归还先取消旧任务、解绑和复位；不是每次隐藏就卸载底层资产。
- **内存规则先认后端。** AssetBundle 共包会耦合卸载，按相近寿命分组；Unity 6.6+／Addressables 4 的本地 content directories 可逐资产卸载，远程／内容更新仍按 AssetBundle 路线。旧工程不默认迁移。
- **只为测到的反复卸载重载加有界驻留。** 先看 Addressables Profiler 的引用／依赖，再用 Memory Profiler 看实际内存与切场峰值；缓存无上限或双场景超预算就撤回。UE 仍区分 LoadPrimaryAssets 显式卸载与 PreloadPrimaryAssets 活动句柄保活，不能逐窗口 Unload 当消费者计数。

**网页案例：释放渲染器资源与终止独占 WebGL 上下文是两步独立操作：**
- **独占渲染器退出顺序**：MOBA 连续三次重开实测表明，仅移除 canvas 并调 `renderer.dispose()` 后旧 WebGL context 仍未立即释放；[已采用实现](https://github.com/dbvv1/MOBA-Like/blob/eb4a906b8d1cb3ac5f72f2bfba26efb2791bf805/src/render/owned-renderer.ts)在清理场景资源后按 `dispose() → forceContextLoss()（依赖 WEBGL_lose_context）→ 移除 canvas` 顺序收尾，并用 `finally` 与 `WeakSet` 保证幂等。
- **共享设备切勿照搬**：若多个视图共用同一 WebGL renderer 或在 Unity／UE 原生引擎内切换关卡，退出时只归还当前场景持有的几何／纹理资源，绝不能强制关闭底层 GPU 上下文。

**候选渲染初始化失败时，先收完本次所有者，再沿默认渲染恢复。** MOBA 的旁置入口先试候选，失败后试默认 forest／永久镜头，再失败才转 Canvas2D 并显示提示；中止／销毁不创建新的回退世界。renderer 创建后立即登记到本次 lifetime，后半初始化或尺寸适配抛错也释放已取得资源，不能只清理正常返回的 world。模拟或导航失败不伪装成“渲染恢复成功”。此机制在[已合入的入口](https://github.com/dbvv1/MOBA-Like/blob/d563b78f4f0b68f589421bb57e7d0c3fb1cb45df/src/render/playable-world.ts)与 [world 所有权](https://github.com/dbvv1/MOBA-Like/blob/d563b78f4f0b68f589421bb57e7d0c3fb1cb45df/src/render/world.ts)落地；真实浏览器自然触发 WebGL 初始化失败后能继续施法，部分初始化释放与取消分支由 CPU 注入测试覆盖。恢复可玩不代表恢复了 3D 相机、美术或声音品质；诊断应同时保留实际 backend、回退原因、从 ready 前进的 tick 和未捕获异常口径，不能把已捕获的建图错误写成“日志为空”。（2026-11-03 Asia/Shanghai）

**一组替换先完整准备，再一起安装；不要每载好一件就隐藏一件旧物。** FPS 三件环境标准件沿现有 View 加载，逐件检查尺寸、材质和预算，再确认每个目标槽唯一，全部通过才挂入候选并隐藏旧物；旧物仍由原场景持有。第二件失败、12 秒超时或缺槽时释放已加载候选并保原场景，退出后迟到的结果只释放、不挂入；退出已安装候选时恢复旧物可见。交给 AI 时要求测试真实消费者，而非只测加载函数：固定 [ArtStandards 实现](https://github.com/dbvv1/FPS-Like/blob/9a5c02fc6b51c852d567cc0d4d28bf388fc41f4b/src/candidates/offline-training-v1/render/art-standards.ts)与[9 项回归](https://github.com/dbvv1/FPS-Like/blob/9a5c02fc6b51c852d567cc0d4d28bf388fc41f4b/tests/offline-training-v1/art-standards.test.ts)已读真实 GLB，并用替身 renderer 执行实际 View 构造／退出；GPU 失败路径与显存峰值另验；尺寸与二进制预算见 [3D 制作链](assets/3d.md#减面uvlod与碰撞借成熟工具做小处理)（2026-10-28 UTC）。

#### 二改：提前准备下一关，或让同一角色跨关

**沿同一套 Prepare→Enter 增量修改，不另建“预加载器”。** 若只想减少下载等待，提前下载依赖后仍要正常载入／初始化；磁盘缓存不是内存保活，也不保证首绘已准备。若要把下一关完整留在内存，就以另一个仍关闭玩法的关卡准备它，并明确旧关＋预备关＋共享源＋临时上传的峰值预算；不再用 `activateOnLoad=false` 挂住队列。离开候选路线便卸掉未使用关卡，同一时刻只保约定数量的候选。

角色二改为跨关常驻时，把角色实例、资产持有及池的所有者一起移到启动壳：卸旧关前解除旧触发区／事件、重绑新出生点和镜头，角色仍只存在一份；不要仅给旧实例加 `DontDestroyOnLoad`。新旧关都使用的图集／音频各按下面的独立引用或共同所有者持有，谁退出就归还谁的份额。普通关卡对象仍随本关卸载，不能因为一个常驻角色把整张旧地图永久留住。

#### 交给 AI：从两个窗口做到一次可恢复转场

给 AI 实际引擎／包版本、资产 key、窗口和常驻协调者脚本，以及目标内存预算；沿现有实现改。先实现上面的正常六步，再用[独立引用示例与交接表](../../docs/research/2026-10-14-game-wp10-client-modules.md#resource-lifecycle-example)落实以下结果，再接第二次需求“同资源多窗口＋返回重试”：

| 操作 | 必须观察什么，而非只看 await 结束 |
|---|---|
| 首版：菜单→A→B→菜单 | 出生点／存档状态正确，局部实例属于本关；只有当前关推进，镜头／HUD／输入指向同一世界，旧关可释放 |
| A 开始加载→关闭→重开 B；强制 A 最后完成 | B 只显示自己的结果；A 无界面写入，自己的获取最终各释放一次 |
| 两窗口同 key；退出一个，再退出另一个 | 剩余窗口仍可用；获取／释放按持有者对账，不把系统总引用数当业务人数 |
| 切 A→B 时返回、失败、再试；缓存命中也跑 | 交互目标与玩法启用至多提交一次；晚到 B 卸载；失败后能返回或重试，不留永久读条 |
| 二改：共享预览改为常驻角色／池实例 | 保活范围随真实寿命改变；场景卸载后依赖仍在，最终归还后无业务持有残留 |

来源（2026-10-26 核文档；机制细节见 [WP10 资源生命周期](../../docs/research/2026-10-14-game-wp10-client-modules.md#resource-lifecycle-workflow)）：Unity 6.3 [SetActiveScene](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/SceneManagement.SceneManager.SetActiveScene.html) / [GetRootGameObjects](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/SceneManagement.Scene.GetRootGameObjects.html) / [MoveGameObjectToScene](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/SceneManagement.SceneManager.MoveGameObjectToScene.html) · Addressables [2.9.1](https://docs.unity3d.com/Packages/com.unity.addressables@2.9/manual/LoadingScenes.html) / [4.1.1](https://docs.unity3d.com/Packages/com.unity.addressables@4.1/manual/LoadingScenes.html)。

### 保存、续玩与升级旧档

**小型单人游戏默认用显式进度 DTO＋引擎存储，在结算边界保存；恢复对象和玩家决定由项目负责。** 先做通“清房间→领奖→安全出口保存→退出→重开续玩”，二改再加持久门／容器。先定能续到哪里、死亡能否回更早检查点；本例不恢复未结算弹体、动画或短时特效，任意帧恢复另需瞬态状态。安全边界太远就缩段或加检查点，保持原死亡／重试政策。

<a id="存档复用借序列化与存储能力自己决定哪些进度能恢复"></a>
<a id="native-save-consumer"></a>
#### 实现起点：少量进度用 DTO，多对象快照先验旧档

| 选择 | 从哪里接 | 何时不适用／要补什么 |
|---|---|---|
| ✅ Unity 显式 DTO | 小档用 `JsonUtility`；字典／JSON 树沿已安装的 Newtonsoft 包 | 不存运行对象引用；自己把数据应用回玩家、门和敌人 |
| ✅ UE 显式进度 | 自定义 `SaveGame`＋平台槽接口 | 读回数据不会自动重建 Actor 世界 |
| ✅ 保已有 Easy Save | 沿已满足需求的保存接口 | 几份 DTO 不值得另购；复杂对象图仍需类型、引用和迁移维护 |
| ✅ Godot 明确进度 | [原生比较](../../experiments/native-save-adoption/README.md)的官方 `save_load_json.gd`／原保存加载按钮 | 已在新进程恢复位置、血条、剩余敌人并继续移动；教学例的直接写文件仍须补提交保障 |
| 🧪 Godot 多对象快照 | 同一比较中的 MIT SaveKit `9ca2dabd`，`save_scene_tree_to_disk`／`load_scene_tree_from_file` | 原 demo 的交互计数、笔记、位置和删除状态已恢复并继续操作；按节点路径找对象、删除快照外的 `saveable` 节点，频繁重排关卡／加内容时优先稳定 ID＋DTO |

**不要用“加载返回 OK”代替旧进度验收。** SaveKit 省略等于脚本默认值的字段：新局默认 0→1 后，旧档成功读入却将旧绿框改成 1。本例沿原 `load_from_dict` 补已知旧版含义、`save_to_dict` 显式写活状态，才保住旧档 0／新局 1。缺值可能是省略默认，也可能是旧版没有内容，按版本迁移，不能一律补 0。AI 接原 hook 并保真实旧档，人决定旧进度、新奖励与新增对象政策。

来源：工具与许可比较见 [WP10 存档工具](../../docs/research/wp10-content.md#30)，核实 2026-10-14；[Epic SaveGame](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine)补核 2026-10-25。Godot 固定 demo、SaveKit 源码／原生实跑与开发者旧档反馈见 [WP10 原生消费者](../../docs/research/2026-10-14-game-wp10-client-modules.md#native-save-consumer)，核实 2026-10-26；实跑限本例合成档与场景消费者。

#### 保存：同代捕获，提交成功才显示已保存

```text
SaveEnvelope
  schemaVersion, contentVersion, runId, revision
  roomId, checkpointId, visitedRoomIds
  playerState, inventoryRecords, completedEncounterIds, claimedRewardIds
  worldRecords[]       // instanceId, definitionId, state, referenceIds
  removedWorldIds[]    // 明确已取走／删除的持久对象
  storyCheckpoint     // 有叙事时，与世界同代；设置不随读档回滚
```

这是按需裁剪的起点：定义参数留在内容中，档里存必要活状态，只有玩法需要历史值才另存。稳定 ID 来自作者源和实例创建规则，不用数组下标、显示名或运行引用；手放对象复制时生成新 ID、构建前查重，动态持久对象首次创建分配 ID 并随档保留。沿现有场景注册表注册和解析。

1. **到一致边界再捕获。** 奖励、库存与遭遇完成已提交，关联命令已执行或取消。小档可短暂冻结本局写入、复制后恢复操作；各所有者提供同代 DTO，关联同一奖励的局外进度／叙事一起捕获，深拷贝可变集合。Unity 可后台序列化独立 DTO；UE 异步保存的序列化仍在 game thread。捕获卡顿先减范围／调边界，不跨帧拼不一致的世界。
2. **每槽串行提交，失败留旧档。** 复用平台／现有适配器管理暂存、有效副本和备份，防止旧请求晚到覆盖新快照；只有新快照按适配器契约提交成功才切换有效版本。关联状态优先在一份快照；分文件必须有代次／提交协议，`revision` 或各文件各自成功都不能证明事务。
3. **回执对应本次目标状态。** 区分“保存中”“已保存到哪个房间／回合”“保存失败”。保存退出等覆盖本次状态的结果，不能拿先前自动保存成功代替；失败保当前可玩状态，允许重试或明确放弃退出。**本地提交与上传分别回执**，不能以其一成功推断另一项。

检查点在游玩中保存，不依赖 `OnApplicationQuit`／强杀回调。`.bak`、文件替换和 try/catch 也须按目标存储验耐久；Easy Save `CreateBackup` 会覆盖旧备份，迁移前保底副本与普通轮换分开。

**网页已采用起点：** Star-Rush 的[自包含成绩模块](../../experiments/local-race-save/README.md)与[正式接线 `1dd89d3`](https://github.com/dbvv1/Star-Rush-Reborn/commit/1dd89d3931196cb08f7b9a00541a54a6715dfe1d)／网站 v7，保原键名、最近 100 条、最快幽灵、`road-v2`／旧街机隔离及昵称来源。修掉吞写异常仍显示已保存：失败保旧数据，部分成功分项显示，只重试失败项；回执／重试放首屏标题后。两模式真实源码消费者和 Canvas 公路自然完赛→榜单→再玩→重载、受控失败／恢复已验。它不提供中局续玩；两键不是事务，也无跨标签锁或断电耐久保证，真人驾驶、Three、手机与 Unity／UE 未验。核实 2026-10-27。

**保留一个没刷新的旧页，验局部自动保存不会回写别的字段。** 两个同源页面先读同一份合成档；A 保存新昵称，B 不刷新、只换涂装，再从新页面回读。昵称应保留 A 的新值；如果冲突时涂装只作预览，就明确提示未保存。另跑无冲突对照，确认正常换漆仍能保存。Star-Rush 的[换漆回调](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/ui.js#L6-L11)在共享存储替身中复现了旧页回写两个昵称键；尚未在真实双标签页验证。这条顺序用例不覆盖跨页通知或同时写入；同模式成绩仍按[单写者](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/local-race-save.mjs#L33-L42)使用。

**替换新局也要等新局可用再提交。** MOBA 原流程先删旧档再加载导航，实际 client 夹具已复现导航失败即丢档；现将替换延后到初始化、首帧与 HUD 成功后，用原存储接口一次写入，不先清空。仍持有原槽锁并比较最初读取的完整字节，期间他人改写则拒绝覆盖；写入失败显示失败并保旧档，按原按钮／自动保存政策重试。12 项真实 client 回归含首帧失败、异步取消、重复重开、冲突、拒写与 new／preserve；全量 568 测试通过。Site v22 线上默认／QW 398／342 tick 只验证正常加载和原 0:19／0:31 档保留，未在用户原档上执行破坏性替换，不能把 CPU 夹具说成浏览器事务验收。[单份结论与实现](https://github.com/dbvv1/MOBA-Like/blob/a8290054f7e1828ff8909a7633ccc3443a282e58/docs/side-release-acceptance.md#新局启动失败时保留旧存档2026-11-03)，2026-11-03。[案例实测]

**写清“不保存试玩”保护到什么时候。** MOBA 的 `Play without saving · keep old save` 只让当前这一局不写档；之后点击 `New match` 会重新争取保存权，并在新局准备成功后尝试替换旧检查点。要续玩就选 `Continue saved match`，要保留旧档试玩就不再点新局按钮，不能把一次选择当成永久保护。[玩家入口说明](https://github.com/dbvv1/MOBA-Like/blob/525499159ecc8ce366e3d0494c7d5913fb369b50/README.md)已据此校正；新读者能从正文区分续玩、保旧档和替换，并对照[当前客户端](https://github.com/dbvv1/MOBA-Like/blob/525499159ecc8ce366e3d0494c7d5913fb369b50/src/client.ts)核实。本次仅源码与说明审查，未新增浏览器存档验收。核实 2026-11-08。[案例源码／读者审查]

来源：[续玩边界](../../docs/research/wp10-content.md#35)，2026-10-15；[保存响应、线程与退出契约](../../docs/research/wp10-content.md#36)，2026-10-16；备份契约见上文 WP10 存档工具（2026-10-14）。

#### 分片保存：失败只能丢候选，不能清掉旧一代

**✅ 大档拆成多片前，先把“同一次保存”落实到存储提交；分片、Worker 和压缩都不提供原子性。** 小档继续用原 DTO 路线。确需 IndexedDB 分片时，相关片和当前版本指针放在同一个数据库事务里提交；若另用 localStorage 索引，就写到新的 generation 键，完整回读通过后再发布指针，失败只清本次候选。旧一代留到新档确认可恢复后再回收。跨两种存储没有共同事务，指针更新失败必须仍能读旧一代。

**反例来自哈耶克的文明固定分片写入器：** `state`、`nations` 及另外三片覆写同一组键；合成存储中让 `nations` 写入失败，清理会删掉该槽全部五片，而旧 stub 仍在。让 stub 拒写也得到同一结果。外层另有单 blob 回退，可能救回本次保存；因此这是“旧快照不能依赖分片失败清理来保住”的证据，不是已证实玩家最终丢档。

另一组输入让 `social` 拒写，函数仍返回 `ok: true` 并记录 `failedSecondary`；新 `state` 与旧 `social` 同时留存。读取端按固定键合并，并不按该标记拒绝旧片。**能降级的应是可丢的日志，不是名字叫 secondary 就可丢的玩法状态。** 本例 `social` 包括 `activeBuffs`／`activeDebuffs`，`market` 包括市场数据；项目须先定必需片及允许损失的字段，再决定是否允许部分成功。成功回执、失败片重试与旧一代恢复分别验，不能只测序列化往返。

交给 Agent 的二改：在旧槽已有完整档时，分别让核心片、非核心片、索引提交失败，再从存储重新组装候选；确认原档可恢复、失败候选不与旧片混合。源码检查入口如下，在该项目 checkout 执行；无须启动浏览器：

```bash
git show 99382cd4ac4ade80969d1098679c103f24acc749:src/hooks/useGameState.js | sed -n '3995,4195p;4518,4555p'
```

来源：[固定写入器](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L4003-L4190)、[分片字段与合并](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L290-L363)、[读取与外层回退](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L4259-L4293)。2026-11-11 UTC 以 Node VM 执行原文写入器及 helpers，四组为正常、非核心片拒写、核心片拒写和 stub 拒写；存储与 Worker 为替身，未运行真实 IndexedDB、完整回退或浏览器断电恢复。事务／generation 方案是实施建议，未在该作品采用；仅分析流程，不复制其无仓库级许可的实现。

#### 恢复与升级：先重建关系，再交回玩家

**读档在加载壳里对副本校验、逐版本迁移；失败留原档并提供备份／重试。** 槽位 metadata 可读不代表完整内容和进度有效，也不能回写默认新局覆盖它。保 `schemaVersion`／`contentVersion`，沿已有场景协调器执行：

**升级前保底副本与“迁移到新槽”分开。** 先把旧字节另存为不参与普通轮换的保底副本，确认可读；再解析／校验，在独立候选上转换；选一个不会覆盖已有档的目的槽，提交后重新读取并验证恢复结果，最后才按政策清理旧键；清理策略未定义或任一校验失败时，保留旧键和保底副本。目标槽没有 `updatedAt` 只表示不能参与时间排序，不表示空槽。失败时给玩家保留原档、导出或选择其他槽的入口；自动续玩也要区分“最新候选”与“已恢复成功”，不能只按 metadata 宣布可继续。

一个实际反例是 AI 制作实例「哈耶克的文明」的固定启动迁移：没有带时间戳的手动候选时，先把旧字节写到槽 0、删除旧键，再解析 JSON。损坏 JSON 因而被搬到槽 0，旧键已删；槽 0 原有但不带时间戳的内容也可能被覆盖。写入抛错则在删旧键前中止，原档保住。**可借它的指定槽／刷新分验，不采用这段迁移顺序作为保底方案。** 本轮仅以合成存储执行原文片段，六种输入覆盖有效档、损坏档、无时间戳目的槽、拒写、已有手动候选与无旧档；没有操作玩家数据或完成浏览器跨版迁移。

来源：[实例入口与实玩范围](06-indie-roadmap.md#ai-制作实例把玩家报错交给-agent但先更新复现路径)；[固定迁移源码](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L2660-L2674)、[分片读取失败入口](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L4518-L4545)。核实 2026-11-11。

```text
ReadValidateAndMigrateCopy(slot)
→ PrepareRoom(gameplayEnabled=false)
→ RegisterAuthoredObjects()                 // 稳定 ID 查重
→ ReconcilePersistentObjects()              // 先抑制删除，再补动态对象
→ ApplyValuesWithoutGameplayEvents()
→ ResolveReferencesById()                   // 所需对象先存在
→ ValidateRequiredRelationsAndCheckpoint()
→ BindPresentationFromState()              // 门、箱、HUD，不重新领奖
→ CommitCurrentRunAndCamera() → EnableGameplayAndInput()
```

**恢复门必须在实例化前生效。** Unity 6.3 `Instantiate` 保留源激活状态，活跃实例可在调用中运行 Awake／OnEnable；实例化后才 disable 已可能刷怪／发奖。用未激活制作源或尊重恢复阶段的初始化入口，首次激活也不能以默认初始化覆盖读回值。UE 同样在生成／初始化入口安排恢复；场景准备、资源归还与失败卸载沿[资源生命周期](#切换关卡与释放资源)，不重造加载器。

**“没有记录”按对象种类和版本解释：** 作者摆放内容用默认值＋改动＋明确删除标记，已取／删除对象抑制生成；动态持久对象按档中记录创建，没记录不重跑生成逻辑。已清遭遇用完成状态禁止再刷怪／发奖，不能从“场上没敌人”推断。新增内容由迁移决定是否进入已访问房间，不等同玩家已拿走。必需引用丢失则拒绝候选，可选目标按规则清空；不按列表顺序绑到别的对象。

**二改持久门／容器沿捕获、注册、赋值、引用解析四处接入，另补迁移与旧档验收。** 门与同定义多箱各有实例 ID；箱内剩余物和玩家库存同快照，恢复赋最终状态，不调用会扣钥匙／发奖励的 `Interact/Open`。门碰撞与外观须一致。本例按 `visitedRoomIds` 迁移新内容：未访问房间用作者默认，已访问房间新门开放、新箱不补发；已有门箱按原记录保留。更旧档连访问事实也没有时，明确保守迁移／章节恢复政策，不从当前房间或空字段猜历史。首版未记录的开合／剩余物无法还原；有意补奖应写明政策。

关卡改名、地址／位置互换要连附属进度迁移；几何或出生点改变时，明确迁移检查点／安全恢复点，分别保位置与完成进度。保旧世界运行、允许旧模板继续生成、允许新旧混建是三种承诺；同 ID 不保证兼容，维护成本过高就收窄更新／支持边界。

可借 Mindustry 的“内容映射／地图→实体创建注册→`afterReadAll` 解析目标 ID”顺序，但其读取会直接重置世界，不是隔离事务，也不移植 GPL 对象图。Thrive 的遗留 JSON upgrader 不适用于新版 archive；ink 只存叙事执行状态，内容更新可能失败或近似恢复并警告，须处理迁移／章节回退，不能当作世界／库存已恢复。

来源（2026-10-25 核文档；细节见 [WP10 内容页](../../docs/research/wp10-content.md#30) 与 [ink 边界](../../docs/research/2026-10-14-game-wp10-client-modules.md#3-ink存档格式兼容不等于剧情修改兼容)）：Unity 6.3 [Instantiate](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Object.Instantiate.html) · Mindustry `17012d6` [SaveVersion 读取与后处理](https://github.com/Anuken/Mindustry/blob/17012d61d9e4c3cbd9820d87e81c24495486ac53/core/src/mindustry/io/SaveVersion.java#L64-L75)。

#### 网页中局续玩：等本页释放，跨标签不抢锁

**同一 document 换局先等自己的旧锁真正释放，再以 `ifAvailable: true` 申请；其他标签占用就立即进入“不保存”模式。** 单槽协调器建在 `boot()` 外，所有同作用域写者用同一稳定锁名；不每局重建，不排队等别人，不用 `steal` 或固定延时。无权、API 缺失或请求失败时，手动／自动保存、删档都关闭，玩家选择“替换旧档”也要先获权。锁只协调守协议的写者，不替代快照校验、存储提交或云冲突控制。

**实现入口：** MOBA [公开候选 `ea7a064`](https://github.com/dbvv1/MOBA-Like/commit/ea7a06451cba085da8107fca634e51d5a2bb25bf)的 [`src/save/ownership.ts`](https://github.com/dbvv1/MOBA-Like/blob/ea7a06451cba085da8107fca634e51d5a2bb25bf/src/save/ownership.ts)：先以 `const acquire = createSaveOwnership(() => navigator.locks)` 建协调器，`await acquire(signal)` 得到幂等 release 或 `null`；[`src/client.ts`](https://github.com/dbvv1/MOBA-Like/blob/ea7a06451cba085da8107fca634e51d5a2bb25bf/src/client.ts)接生命周期。其 `LocalMatch` 沿固定步长、玩家命令与机器人重演完整会话，核哈希后接输入／表现；**只有已有确定性基础的短局适合借这条恢复路线，普通关卡仍用 DTO**。

不要把“调用 release”当成“已经可获锁”。实现保三条时序：

1. **区分 waiting 与 released Promise。** `locks.request` 回调内等待的 Promise 保持锁；resolve 它只请求释放。`request()` 返回的 Promise settled 才完成释放屏障，而非获锁信号。`release()` 先幂等标记退出、把完成信号加入本页 `releasing` 集合，再 resolve 内部等待；仅 request 的成功／失败收尾完成信号并移出集合。下次 `acquire` 循环等集合排空，复核取消，再请求 `ifAvailable`；间隙若被其他标签先获权就返回 `null`。
2. **取消先撤资格，迟到 grant 也归还。** `ifAvailable` 不能与原生 `signal` 选项合用，helper 自己监听：等本页释放时取消，结束此次等待但保旧屏障；请求已发、grant 未到时取消，先走 release 登记该 request 的屏障，再回 `null`。迟到回调直接返回、不交保存权，屏障等原 request 收尾；持有中取消同样 release。同步抛错／异步拒绝都结束等待并回 `null`。
3. **旧代只清旧资源。** `boot` 在不跨 `await` 的清理段使旧代失效、停旧帧／输入／保存订阅并 release，再开新代。每次 await 后核代次；新获 release 先登记进本代 lifetime 再核资格，已关闭 lifetime 立即执行迟到清理。最后一次资源等待后、挂 canvas 前再核取消；旧 catch／finally 不清新 HUD、不解开新按钮。

**关键反例：旧锁收到 release，浏览器还没真正释放，新局就会被自己的旧锁拒绝。** 玩家能换英雄却不能保存，刷新回到旧英雄。mock 必须分别控制 grant 回调、内部等待结束、原生释放完成；“回调一返回就同步解锁”会漏测。回归入口：[`save-ownership.test.ts`](https://github.com/dbvv1/MOBA-Like/blob/ea7a06451cba085da8107fca634e51d5a2bb25bf/tests/client/save-ownership.test.ts)、[`save-lifecycle.test.ts`](https://github.com/dbvv1/MOBA-Like/blob/ea7a06451cba085da8107fca634e51d5a2bb25bf/tests/client/save-lifecycle.test.ts)。

回归已先红后绿；云端浏览器走过 Veyra 保存→页内换 Morrow→自动／手动保存→刷新 Continue 仍为 Morrow，第二标签不写、原标签继续保存。**该候选尚未进入 main／网站，完整 smoke 未运行；清理期另有原因未明的浏览器退出，整体稳定性仍未验证。**

页面生命周期另处理：定期／进入 hidden 时存已提交状态，提前注册 `pagehide` 清理；`pageshow.persisted` 建新会话并重新申请，不能复用旧 owner。freeze 前先停保存者再归还影响其他标签的锁，恢复后重新申请；强杀未必回调、冻结后异步收尾未必运行，因此交接屏障不是退出落盘保障。Unity／UE／Godot 只借“撤旧代→归还实际所有权→新代接管”的职责，沿原生 API 实现，没有可直接照搬的 Web Lock。

依据：[waiting／released promises](https://w3c.github.io/web-locks/#locks)、[`ifAvailable`／`signal` 契约](https://w3c.github.io/web-locks/#api-lockmanager-request)、[Chrome 生命周期建议](https://developer.chrome.com/docs/web-platform/page-lifecycle-api#developer-recommendations-for-each-state)；上述固定候选、受控回归与云端窄复测，核实 2026-10-27。

#### 验收短表：旧进度与新一轮都要继续得下去

| 触发 | 必须观察到 |
|---|---|
| 正常保存退出、同档重开两次 | 检查点、库存、门／箱、目标一致；可继续操作，不重复刷怪／领奖；保存位置提示清楚 |
| 二改门箱／内容后读真实旧档 | 门开关、取走／剩余、已清／未进房间、同定义多实例均符合迁移政策；恢复后再次保存仍正确 |
| 损坏档、缺引用、仅备份可用、迁移失败 | 完整校验与恢复政策生效，唯一原档保住；必需引用缺失拒绝该候选，可选引用不乱绑 |
| 写失败、旧保存晚到、保存退出 | 不覆盖有效档、不假报成功、不静默退主菜单；提交与上传分别反馈，可重试失败项 |
| 页内换局且原生释放延迟 | 屏障前不发新 request；之后新局可自动／手动保存，刷新续玩仍是新局 |
| 第二标签打开／重开，或抢在交接空隙获权 | 败者立即可玩但不写不删；不排队抢锁，当前 owner 继续保存 |
| 等释放时取消、grant 迟到、快速重开／双清理、API getter 抛错／拒绝 | 旧屏障留到 request 收尾、迟到 grant 归还；只有最新代绑定／保存／更新 UI，失败不堵下次合法尝试 |
| 目标构建重启、断电恢复、长局、云同步 | 实测目标存储耐久与成本；云端另验冲突和提交政策 |

Unity／UE 保存恢复路线仍是文档、固定源码与设计推导（正常载入链补核 2026-10-25），未原生运行；Godot 实跑不覆盖其平台、目标构建和耐久保证。上表是实施验收要求，不把局部案例结果合成整表通过。

<a id="input-production"></a>
### 接入手柄、暂停与多人菜单

**先让同一角色用键盘和手柄走完“移动→跳跃／交互→打开菜单→返回”，再加改键和第二位玩家。** Unity 沿 Input System 的 Action Asset＋PlayerInput，UE 沿 Enhanced Input＋所属 LocalPlayer；已有输入层可靠就保留。项目只补玩家命令、模式权限与设置接线，不为支持第二种设备重写控制器。下面以移动、跳跃和交互为首版，模拟、镜头与动画仍沿各自模块。

#### 从设备到一次游戏动作

| 层 | 首版交什么 | 实际消费者 |
|---|---|---|
| 作者配置 | 一份版本化 Action Asset，分 Gameplay 与 UI；Move 为 Vector2 连续值，Jump／Interact／Pause 为按钮；UI 有导航、确认与返回。键盘移动组合与完整 stick 各绑一条，按动作选按下／长按语义 | 控件可换，玩法仍引用 Move／Jump 等含义。跳跃若应立即响应，就不因套模板加成“长按完成才 performed” |
| 玩家实例 | 给角色配置 PlayerInput、默认 map 与控制方案，从该实例的 `actions` 取动作；输入适配器只接所属玩家和当前角色 | 同一输入不会通过全局资产和玩家实例两路重复进入；设备切换刷新提示，不随意把角色交给最后活动的手柄 |
| 输入采集 | 低延迟普通玩法可从 Dynamic Update 处理输入起步；连续 Move 保存最新值，离散按钮在选定回调阶段生成一次请求，复制所需值和玩家／角色代次 | 回调只更新意图，不直接同时驱动物理与动画。持有时长、释放与取消依动作语义处理，不把所有 `performed` 都当一次新按下 |
| 规则消费 | 在现有角色／motor 的唯一更新入口读取 Move，并逐次消费离散请求；核当前角色、权限、冷却及动作窗口。需要落地缓冲才给请求有效期与明确时钟 | 连续值可供多个模拟步读取，跳跃请求消费后移除；未执行的有效缓冲按规则保留，不因一次渲染帧清空，也不在每个固定步重复执行同一请求 |
| 呈现与交接 | 控制器的实际运动交动画／镜头；交互确认后再播成功反馈。开菜单先改变玩法权限，再切 Gameplay／UI map 和焦点；返回仍保可达入口 | 按钮响应、动作获准、实际运动三者可分别定位；暂停、失焦和换角色不会把旧请求交给新身体 |

输入更新与物理更新可分别选择：一帧可能没有或有多个 FixedUpdate，输入回调也可能在同帧发生多次。“最新连续值＋有序一次性请求”适配现有更新时序，固定输入时序足够就保留。[HUD 按钮](#hud-production)、设备与 AI 共用规则命令入口；单机交本机规则，[联机](#coop-production)按既定权威提交。确认状态刷新 HUD，成功[声音](#audio-lifecycle)与命中[反馈](#打击感与反馈先让命中有含义再让重击有分量)跟确认事件；按下反馈仍可先在本地显示，恢复／首次同步状态不重播历史提示。记录／回放也从同一命令入口接，不各写一遍角色状态。

**按住自动连发等定时重复动作，跨步补算时要保留按下／松开边沿，而不只读最新 held 值。** 在每次发射截止点恢复当时的 held 与视角：随后才发生的松开不能抹掉此前合法的尾发，松开之后的模拟时刻也不能继续发射；切枪、换弹、弹药与冷却仍交原规则。暂停、失焦或重开清掉未消费的输入历史，内部边沿不必改成新的回放命令。

FPS-Like 已发布实现 [12ac526](https://github.com/dbvv1/FPS-Like/commit/12ac5264b186498716f849aec3325ab41d29f4aa)（网站 v11）提供了失败反例：同样在 10 ms 按下、120 ms 松开，60／30／20 fps 修复后均保留 10／110 ms 两发；该例规定 109 ms 或恰在 110 ms 松开只发首发。正常 Chromium 软件 WebGL2 实按六次短连发，原版五次丢尾发，候选六次均保留。这里使用浏览器回调的 `performance.now()`，不是硬件采样时间或网络 sub-tick 等价实现；验证范围为浏览器输入层与原模拟，不是 Unity 实跑（2026-10-27）。

<a id="wide-touch-detection"></a>
#### 宽屏触控：先看输入能力，别把宽度当设备

**👀 网页触控首屏先测宽屏手机，不只测窄视口。** Bichitos Rumble 的 v1.8 修复在触摸能力成立时，以粗指针或窄于 900px 作为触控布局条件；旧版对触摸设备仍只按小于 900px 决定布局，横屏 915px 手机会没有摇杆。现有 smoke 用 915×412、移动与触摸设置，进对局后检查摇杆和动作键可见。可借此为项目补“宽屏触控仍能操作”的回归，再检查键鼠设备，不把某个像素阈值当通用标准。

本端仅静态核对源码与作者日志（代码专有许可，部分生成资产权利待作者核验，仅借检查思路、不复制源码或素材）。依据与核实（2026-11-06）：固定`784779f`的[输入判定](https://github.com/RuFFuS4/bichitos-rumble/blob/784779f3548d4b21c16c3e4eff5729e2c1619f42/src/input.ts)、[smoke](https://github.com/RuFFuS4/bichitos-rumble/blob/784779f3548d4b21c16c3e4eff5729e2c1619f42/tests/smoke.spec.ts)、[09-24 作者记录](https://github.com/RuFFuS4/bichitos-rumble/blob/784779f3548d4b21c16c3e4eff5729e2c1619f42/BUILD_LOG.md)、[代码许可](https://github.com/RuFFuS4/bichitos-rumble/blob/784779f3548d4b21c16c3e4eff5729e2c1619f42/LICENSE)与[资产权利清单](https://github.com/RuFFuS4/bichitos-rumble/blob/784779f3548d4b21c16c3e4eff5729e2c1619f42/ASSET_LICENSES.md)。

<a id="web-foreground-clock"></a>
**✅ Web 可玩采用：慢帧不等于失焦，恢复事件也不能直接重置渲染帧时钟。** 前台软件渲染的 333–483 ms 帧曾误触 FPS-Like 原 `now - simStart > 250` 暂停条件（锁定鼠标后仍停在首帧或 tick 12）。生产调度分三层处理（仅限单机本地模拟，联机须对齐权威时钟）：
- **追帧封顶与债务丢弃**：保留 60 Hz 固定步，每个可见前台帧最多追赶 15 步；超过 250 ms 的墙钟债务直接丢弃，不向下一帧积压旧输入。
- **持续输入折叠**：丢弃区间内的移动、瞄准、交互与按住扳机折叠为末状态，区间之后的松键边沿完整保留。
- **离散意图保最新**：切枪、装弹等一次性输入不能随追帧窗口一并删掉——保留每类最新有效意图（窗口内离散点击最多计一次），最新切枪自动取消此前针对旧武器的开火／装弹，仅在真正暂停时清空全部意图。

**失败反例：把追帧上限误写成丢弃玩家切枪指令：**
- **故障现象**：在平均 `277 ms`、P95 `533 ms` 的软件渲染慢帧下，按 `2` 键后 30 秒仍未切到手枪——根因是旧 `Controls` 在丢弃超限追帧窗口时把窗口内的离散切枪事件一并清空。
- **分层复验命令**：先跑 `node --import tsx --test tests/controls.test.ts tests/offline-training-v1/controls.test.ts` 验证折叠、跨枪取消与暂停清空，再跑 `node --import tsx --test tests/offline-training-v1/client-squads.test.ts` 串验六回合后 `533 ms` 慢帧下的“切枪 → 点射 → 装填 → 切回”，最后回到真实浏览器入口复跑 smoke。[^slow-frame-input-failure]

[^slow-frame-input-failure]: [固定402dd68真实失败回执](https://github.com/dbvv1/FPS-Like/blob/1336856aca907a4f840f94fdfee42c500a6c09f7/docs/quality/capture/B-FPS-DEFAULT-FULL-PAIR-20261112/402dd688f6da-swiftshader/README.md)，2026-11-12。[生产输入修复](https://github.com/dbvv1/FPS-Like/commit/f3257484104d851f1e41db862e23044a34f95f22)已入main，466项、类型／构建和独审通过；两路真实client／Controls／Game的六回合及533 ms动作链已核。浏览器复验未跑，网站未更新，不据一次部分帧样本推整局性能。

恢复时只在 `pointerlockchange` 记 `performance.now()` 墙钟；下一次 rAF 用自己的时间戳建立模拟起点，首恢复帧不推进。实测出现恢复事件墙钟 **16810.6 ms** 晚于随后交付的 rAF 时间戳 **16747.2 ms**，混着比较会把有效回调误判成时钟倒退。真正失焦、隐藏、失锁仍暂停并清输入；恢复等待或后续单帧间隔达到 **2 s**、后续 rAF 时间戳倒退也暂停。15 步／250 ms 与 2 s 是本案例的保守调度策略，不是商业手感标杆。首次 Esc 后再次暂停的日志不足以唯一归因，后继修复消除了已观测的时序风险，再以完整正常操作复验。

**整局回归也要接真实输入队列，不能只让机器人替空命令跑完。** FPS 既有六回合消费者已换接生产 Controls：每回合键鼠输入进入模拟后，在移动、交互与开火仍按住时 Esc，暂停两秒保住 hash，恢复清掉持续状态和未消费装弹；默认／ground 两路各有六次实际玩家射击进入整场记录，半场换边和新局无旧扳机也通过。输入事件、时钟、鼠标锁和视听仍是测试边界，这项 CPU 证据不能代替下方正常浏览器操作。[^real-controls-match]

[^real-controls-match]: [现有组装客户端消费者](https://github.com/dbvv1/FPS-Like/commit/402dd688f6da351477036ab884614f9f38e4c46d)，核实2026-11-12。全套457项及类型／构建通过，含交互按住前置断言的两路聚焦回归通过；未新增运行代码、默认变化或网站部署。

**固定步 smoke 与正常开始必须分别验。** 内置 tape 的一帧一步能核模拟 hash，却会绕过真实前台调度，不能代替无参数首页的锁鼠标、移动、Esc、继续与重开。`1183340` 的三个普通入口各走两轮真实操作：

| 入口 | 第一轮 tick：开始→移动→暂停→恢复→重开 | 第二轮 |
|---|---|---|
| 无参数首页（训练赛＋标准件＋灯光，原移动） | 14→42→88→103→0 | 15→30→75→89→0 |
| `?gameplay=legacy-v1` 旧版 | 4→22→58→62→0 | 4→19→52→55→0 |
| 显式 `feel=ground-v1` 旁置 | 14→42→84→99→0 | 15→30→90→104→0 |

每轮真实 W 位移大于零，暂停期间 tick 保持，页面与控制台无错误；没有注入 smoke 参数、时钟或游戏状态。Chromium 154／SwiftShader **software**、960×540，浏览器实际正常退出且预览端口关闭。源码 380 项测试、构建、10 局模拟通过；网站 **v20** 已采用相同运行源，31 个发布文件逐 SHA-256 匹配被测构建。原移动仍为默认，ground 手感候选不借视觉盲评升级；这些证据属于 Web 功能与生命周期采用，不提升 GPU、真人手感或原生引擎评级。

依据：[固定帧预算与恢复时钟](https://github.com/dbvv1/FPS-Like/blob/118334050209b3bb314f6dce673ef008f3e5e7f4/src/candidates/offline-training-v1/frame-budget.ts)、[训练客户端](https://github.com/dbvv1/FPS-Like/blob/118334050209b3bb314f6dce673ef008f3e5e7f4/src/candidates/offline-training-v1/client.ts)、[旧版输入折叠](https://github.com/dbvv1/FPS-Like/blob/118334050209b3bb314f6dce673ef008f3e5e7f4/src/input/controls.ts)、[旧版生命周期回归](https://github.com/dbvv1/FPS-Like/blob/118334050209b3bb314f6dce673ef008f3e5e7f4/tests/client-frame-lifecycle.test.ts)及同源云端普通入口实测；[网站默认入口](https://dbvv1-fps-like.pretty-llama-9945.chatgpt.site/)，Site v20 发布于 2026-10-30 02:45:23 UTC，核实 2026-10-30。

已采用的 [MOBA 输入适配器](https://github.com/dbvv1/MOBA-Like/blob/a7d66054ae5885e38af43f88c4472a58cb765d89/src/input/controls.ts)直接把实际拾取到的可攻击敌人交给既有 `Attack` 命令，地面交给 `Move`；菜单事件留在 UI，不穿透到场景。正常操作已走通点敌追击至真实普攻、点地移动和菜单阻断，目标选择与攻击资格仍由原规则分工；实现与画面见[案例质量页](https://github.com/dbvv1/MOBA-Like/blob/a7d66054ae5885e38af43f88c4472a58cb765d89/docs/quality.md)（2026-10-26）。

已采用的 [FPS 鼠标采样消费者](https://github.com/dbvv1/FPS-Like/blob/239df5badd8c43e14f57d381af379805910a1232/src/input/controls.ts)只在指针锁定时把原生位移乘一次当前有效倍率，再将当时视角交给既有瞄准／开火命令；回放消费已记录视角，不再叠加浏览器灵敏度。默认倍率保留原转向，实际双后端同输入扫过范围见[案例品质页](https://github.com/dbvv1/FPS-Like/blob/239df5badd8c43e14f57d381af379805910a1232/docs/quality.md)；这不提供跨设备物理距离换算或 CS2 数值等价。

**异步输入权限的结束也要核实例所有权。** 先撤销输入监听，不代表在途鼠标锁 Promise 已取消；FPS 真实消费者夹具复现销毁后迟到成功仍锁住旧画布。成功后只释放仍归本实例的锁，拒绝回调也要核代次，不能写旧 HUD。仅比对画布不够：同画布新实例可能已接管，用弱键 token 标识最新所有者，旧成功／拒绝／重复清理均不得退出新锁；别的元素同样不动。三路 63 输入用例、全量 430 测试与非作者复核通过；本地普通四入口完成锁鼠／Esc／恢复，默认及 ground 各两轮 144 tick。异常时序为 CPU 夹具证明，非浏览器故障注入；线上原 HTTP 403 未绕过，Safari 实机、性能与画面不在结论内。[实际修复与唯一结论](https://github.com/dbvv1/FPS-Like/blob/297bc049823b476fdc128c5d37357d06730f9be2/docs/client.md#异步指针锁的销毁与重新接管2026-11-03)，2026-11-03。[案例实测]

#### 二改：改交互键，再加入第二位玩家

先沿下方[设置草稿与保存](#菜单也是控制的一部分)增加交互键一行：先撤该动作的玩法权限、停用目标 action，再捕获该玩家、目标 binding 与允许的设备／控件类型，UI 保留取消入口。完成或取消都释放 `RebindingOperation`，是否重新启用按当前菜单／玩法模式决定；用 `OnApplyBinding` 截获候选仅存草稿，应用才提交运行绑定；若采用原生临时覆盖，完成取出候选后和取消时都还原进入前的 override。应用后按稳定 binding 身份保存 override JSON、更新提示并实际操作；恢复默认也同步清掉已保存 override，重开不反弹旧键。新增／删除绑定属于配置版本变化，不能只靠恢复旧 JSON 迁移。

**✅ 网页键鼠采用：动作身份固定，操作键和所有提示一起更新。** [MOBA 完整改键接线](../../experiments/moba-keybindings/README.md)已进入作品 main：设置行显示草稿，输入与 HUD／帮助／英雄提示读同一个 bindings 的有效值；把 Q 改为 F 后，按钮写 F、发送的仍是技能槽 Q，规则和回放无需改键迁移。冲突明确选择交换后才同时改两行动作；保存成功才更新操作与提示。固定源 45 项回归覆盖新键真实施法、旧键无效、同步提示与重开读取（2026-11-03）。第二组 W↔R、S→G 的指引经修订后，11-08 新读者已独立接通设置、真实动作与提示，再验同存储新对局和失败保旧值；[可复用消费者](../../experiments/moba-keybindings/reader-second-change.test.ts)也核交换后的 HUD title。CPU／DOM 与类型检查通过，浏览器／设备仍沿下段历史范围。它保 QWER 默认和逻辑 `key` 语义，组合键、非拉丁键、手柄与多人仍需扩明确模型。

**网页输入 smoke 同时核真实事件和观测时序。** MOBA v11 关闭改键设置后用 `page.mouse.move` 回到 canvas；`focus()` 不会恢复 `pointerInside`。测右键移动→S 停止时，在真实 S `keydown` 消费前记录仍活跃的 `moveGoal` 与已发生位移，停止后位置须保持在按键时位置；等“已位移”后再异步读状态可能错过停止前窗口，自然到达也不能算 S 生效。pointer 命令在 canvas 业务处理后用 window bubble 采样，不假定 capture＋`queueMicrotask` 晚于业务回调。本例 headless software smoke 已通过改键、移动／停止与保存续玩；仅是这些页面输入功能证据，不代验下节控件归属／失焦场景、人工手感或 GPU／原生引擎。

来源：MOBA [改键后重新进入画布](https://github.com/dbvv1/MOBA-Like/blob/935bf8e76929aeeb0af707a1dbf9f98ee3597aef/tests/client/browser-smoke/run.mjs#L175-L183)、[事件采样与停止断言](https://github.com/dbvv1/MOBA-Like/blob/935bf8e76929aeeb0af707a1dbf9f98ee3597aef/tests/client/browser-smoke/movement-probe.mjs#L4-L42)、[实际通过报告](https://github.com/dbvv1/MOBA-Like/blob/261034a790c7eec9e493db9745dfcb0dbd66e2c7/docs/quality/smoke/B-MOBA-BACKLOG-SMOKE-20261028/2026-10-28T16-59-50-659Z-192910/report.json)，核实 2026-10-28。

再加第二位玩家时，保原动作定义，给新玩家独立的 PlayerInput／命令缓存／角色绑定；设备分配、改键设置和反馈都跟所属玩家。共享暂停页明确谁操作，确需同时操作两套 uGUI 才接独立 module 与 MultiplayerEventSystem。让 A 改键、开关菜单、断连或退出时 B 仍能移动和确认；不要复制一套全局 `Gamepad.current` 读取或退出时禁掉所有人的 action。

交给 AI 的首版产物是 Action Asset、一个玩家输入适配器及现有控制器／菜单绑定；二改只扩设置行和玩家实例。核正常键鼠／手柄路径，再核快按、低幅摇杆、一帧多模拟步、按住开关菜单、换角色、改键取消／应用／重开与两人同时操作。自动输入检查核动作次数和归属，真实设备验响应、漂移、提示与恢复手感。来源与时序依据见 [WP10 正常输入链](../../docs/research/wp10-content.md#input-normal-production)，新增接线核实 2026-10-25；下面各项保留原核实日期和具体条件。

#### 模拟输入：保留轻推幅度，再调死区与响应

**保摇杆幅度，先核原生处理链。** Unity stick 默认死区，重复 processor 会叠加，勿套键盘 DigitalNormalized；UE 分核 mapping／action modifiers。有缺口再调，过大失微调、过小露漂移；换手柄核回中、低幅、满幅与斜向。

来源：SuperTuxKart 反例见 [WP10 输入处理](../../docs/research/wp10-content.md#26)。

#### 输入与暂停：先定动作权限，再切输入

**先更新模拟／动作权限再禁输入；系统取消不是松手发射。** Unity 进行中动作 Disable 同步 canceled，须允许重入；战术暂停可保下令，世界继续的菜单仅转本地权限。持续值按恢复政策重读，失效缓冲／蓄力清理，已提交命令另处理；UI 不自动挡 gameplay，timeScale 与音频暂停分开。

**网页 UI 的原生按钮、`summary` 及其后代也持有键盘输入。** 窗口级玩法监听只过滤输入框，会偷走商店 Space 的原生激活或把 QWER 当技能。沿既有输入目标判断补控件归属；转入 UI 焦点、窗口 `blur` 或文档隐藏时取消旧瞄准、指针诊断与过时提示，不额外下发 stop、不改变世界暂停规则。UI 技能按钮仍用原点击回调重新选技能，返回画布重新选目标。

MOBA 的同单元修正已接入原材质候选分支，真实 `createControls` 的 CPU 合成事件先复现穿透／残留再回归通过；全套 235 项与构建通过，非作者另验控件后代、失焦／隐藏恢复和监听释放。当前保留在候选分支。

来源：MOBA 固定版本 [输入目标与控件归属](https://github.com/dbvv1/MOBA-Like/blob/e2fdf2d2c9c3ecc2ce354aafdd08b9a0541c33c6/src/input/commands.ts)、[失焦与隐藏取消](https://github.com/dbvv1/MOBA-Like/blob/e2fdf2d2c9c3ecc2ce354aafdd08b9a0541c33c6/src/input/controls.ts)、[真实消费者测试](https://github.com/dbvv1/MOBA-Like/blob/e2fdf2d2c9c3ecc2ce354aafdd08b9a0541c33c6/tests/client/targeting-controls.test.ts)，核实 2026-10-28。

**取消操作要在下一次选择之前验。** [MOBA 的 v12 连续输入回归](https://github.com/dbvv1/MOBA-Like/blob/fc1657af6d8f2c86588fdd4e2854e3e68e59c23b/docs/verification/queued-skills-sequence.md)接收时发现，W→Esc→Q 即使 Esc 失效也能通过，因为 Q 会覆盖旧瞄准；改为 Esc 后先点有效地面，确认旧 W 不发命令，再验新 Q 释放。重放同时比较当步表现事件，不能只用不含事件的玩法 hash 证明反馈没丢。生产 Controls、真实 Detour 与六段模拟通过，仍是合成输入及 legacy 命令路径，不代替浏览器按钮焦点或当前命令信封验收；未改产品运行行为。核实与采用：2026-11-09。

**技能按钮激活后，把键盘焦点交回玩法。** MOBA 普通页面实测点 Q 后焦点仍停在按钮，控件过滤把提示承诺的 Esc 也挡掉了。修复只在 HUD 技能点击回调后聚焦画布，不放开所有 UI 的玩法快捷键；仅 Tab 到按钮仍由 UI 持有键盘。验收要从按钮实际点击开始，再按 Esc、左击画布并重复，确认不扣蓝、不进入旧施法；另验自身技能只提交一次，以及设置关闭后仍回设置按钮。

[修复与真实 client 回归](https://github.com/dbvv1/MOBA-Like/commit/00f82c7134cd4d83507912a5cf266a7eb35f944a)已进入原候选。默认、完整 Q/W 与 quiet 三路回归先复现旧焦点失败，修复后 686 项、两构建与非作者源码审查通过；同树干净构建的普通浏览器确认 Q/W、重复取消、取消后左击与设置焦点，三入口 Canvas2D 均超过 300 tick。这份窄修复已于 11-11 [接回当前 main](https://github.com/dbvv1/MOBA-Like/commit/da56173cb338b3706d20d769ce34cecaa1edb385)，实际默认与 quiet 入口共用该 client；新构建的浏览器、完整 smoke、帧耗与视听仍欠，旧候选的浏览器结果不自动覆盖新构建。原实玩核实 2026-11-09，main 接收核实 2026-11-11；未换品质默认或增加覆盖。[案例实测]

**取消输入时也撤回失效的操作指令，但保留后来到达的权威回执。** MOBA 的实际 client 曾在设置、失焦、隐藏与 Stop 后清掉瞄准，却仍要求“左击施法”；统一战斗候选现让 Controls 沿同一退出路径请求撤销，HUD 仅在当前文本仍等于该次瞄准提示时执行。连续两次 Q 点击后先进入 E 瞄准，下一逻辑步才到达的 `alreadyCasting` 拒绝不能被 E 的取消抹掉。中间适配器必须透传可选的 `onlyIfCurrent`，只转发新文本会把条件撤销变成无条件清空；具体接线见[改键页的提示交接增量](../../experiments/moba-keybindings/README.md#aim-notice-handoff)。这是当前单输入所有者的窄实现，文本相等不代表通用消息身份。

**命令提示要区分本地待发、模拟排队、实际执行和取消。** 设置／隐藏／失焦会清空本地待发队列；若点 Q 后还未推进一帧，不能留下“命令已排队”。持有队列的 client 在清空前通知 Controls，只撤对应命令的回执；已执行的移动不随后来取消的购物命令撤回。模拟排队后仍可能被 Stop、眩晕或释放时的目标失效取消；在真正丢弃处报告，不凭“队列已空”或“现在眩晕”猜测，同一 tick 可能先正常释放再受控。只撤失效命令的旧提示，保留较新拒绝；死亡／终局按角色生命周期清理。队列达到上限时先确认接收再更新回执，本例拒收第 33 条时保留 Q 瞄准，消费后重新点击可施法。

**取消后重发相同命令，也要区分两次提交。** 只比较命令内容，会让 Stop 丢弃旧攻击的事件撤掉同帧新攻击的回执。当前网页由 client 把本步实际提交的原命令对象按序交给 Controls：新回执若在本英雄最后一条 Stop 之后提交，就不被旧 Stop 撤回；若新命令也被实际拒绝或丢弃，仍按该结果处理。不要仅看步末还有没有缓冲，新攻击可能已在同一步成功释放。这里沿用单输入所有者与每步一次同步，不把对象引用当跨网络／存档的命令身份。

**操作提示先看回合阶段，再看角色与资源是否允许动作。** FPS 已结算时仍保留 `planted` 与未完成换弹快照，只读这些字段会继续要求按 E 或显示永不结束的换弹进度。终局目标读结果、撤紧急计时样式；换弹文字与进度只在角色存活且回合进行中显示，不改冻结的模拟状态。死亡时说明等待团队结算，清不可用的准星、换弹与交互指令，保留命中／受伤尾帧；个人死亡不等于团队失败。空匣指引还要看备用弹药和另一把枪，不总能按 R。让 Agent 用真实命令走完安放→拆除或引爆→结算→下一局、换弹中结算、击倒后等待及耗尽后切备枪；提示按新状态恢复，不依赖额外 reset。真实 Game 加 DOM 替身先定位逻辑错误，可读性仍回游戏画面。

来源：[MOBA 条件撤销原修复](https://github.com/dbvv1/MOBA-Like/commit/332cbfe64312a5699653ee436cd14c9f6fada564)；[现有完整旁置范围](https://github.com/dbvv1/MOBA-Like/blob/90d4fad0885847d53aa96a33debb766b9237c28b/docs/verification/death-trial-integration.md)将赏金、瞄准清理及死亡源一并限在原 Q/W 试验入口；[同一候选的命令回执接线](https://github.com/dbvv1/MOBA-Like/blob/f4c8857a6073d9dd4cd75a76330c7497f5165139/docs/verification/submitted-command-lifetime.md)在真实 client／Controls／LocalMatch 先复现三种丢弃和队列溢出，再通过 659 项回归与独立审查，默认／quiet 保旧。FPS [真实消费者与回归](https://github.com/dbvv1/FPS-Like/blob/c3dc63535126c5ab11427235799581af7d190d6d/docs/training-integration.md)已在原训练候选接入，47 项相关回归通过；只核对应消费者，不是全量或视觉验收。两案均未合 main／部署，真实可读性、辅助播报与视听品质仍待验；核实 2026-11-07。

FPS [结算目标修复与消费者回归](https://github.com/dbvv1/FPS-Like/blob/57060c2a6d09571baef408e9f1bca4fb93cb77be/docs/training-integration.md#11-08-已结算目标不再要求继续安拆)在真实默认时长下先复现拆除／引爆后的旧指令，再验四类结算、十人携弹超时与换局。原训练候选已接修复，源码／CPU／构建通过，未合 main／部署；未新增浏览器或画面验收。核实 2026-11-08。[案例实测]

FPS [终局换弹修复](https://github.com/dbvv1/FPS-Like/blob/827c6556d51113565851337f636792721a50f6a8/docs/training-integration.md#结算后的换弹提示)由默认九机器人自然超时／淘汰复现，真实命令覆盖四类结算与换局，非作者另验手枪、切枪取消及死亡恢复。MOBA [丢弃与重发回执修复](https://github.com/dbvv1/MOBA-Like/blob/9a06ba264cbc60ad60cf59e5692c7b3521ae5b0a/docs/feel.md)覆盖眩晕、Stop 和目标先死的实际丢弃，保留同 tick 正常释放、较新拒绝及 Stop 后同值重发；真实 client 接线与 682 项回归通过。两项均经独审接入原候选，源码／CPU 通过，页面与品质仍待验；核实 2026-11-09。[案例实测]

**操作说明写清资格、持续条件和中断后的恢复动作。** FPS 训练赛的“按住 E”还要求安放者持有信标、拆除者属于防守方，二者都在交互范围内、停稳且不在换弹。移动清进度；开枪、开始换弹或切到另一把枪会清掉交互状态。Controls 忽略重复 keydown，因此需松开 E 后重新按住，才能重新提交交互命令。现有[玩家说明](https://github.com/dbvv1/FPS-Like/blob/876fb20d441759c51dc8387aaca69d86ba77d927/README.md)据此补全恢复动作，并区分安放与获胜、修改难度与重开生效，以及旧版角色展示和六回合入口。让新读者仅看说明回答开局、交互恢复、胜负和入口兼容性问题，检查是否遗漏实际操作条件；说明审查不能代替浏览器操控或玩家效果验证。核实 2026-11-08。[案例源码／读者审查]

震动短脉冲有时限，旧命中不补播；换设备／退局取消所属玩家旧工作，旧设备可达则发停止。Unity 1.20.1 PauseHaptics 保速度、不挡后写，Reset 清除；UE 按 PlayerController 的 Tag／循环／Play While Paused 管理。先停持续写入者，不误停别人。

来源：[输入交接](../../docs/research/wp10-content.md#21)、[蓄力计量](05-gameplay-architecture.md#7-战斗与技能先统一结算再决定-gas)、[反馈依据](../../docs/research/wp10-content.md#22)。

#### 本地多人：设备归谁，菜单由谁操作

**承诺多人后按实例接输入／菜单，共享菜单先定操作者。** Unity 读 PlayerInput.actions，Gamepad.current 非身份；独立 uGUI 配各自 UI module／MultiplayerEventSystem，playerRoot 不隔任意脚本。UE LocalPlayer 后另核 owning player、用户焦点、视口，AddToPlayerScreen 只管显示。双人同时导航／开关菜单串目标就修归属，别再复制 Canvas。

来源：[多人契约](../../docs/research/wp10-content.md#23)。

#### 菜单也是控制的一部分

**先保已有菜单，走完“暂停→设置→改音量并试听→应用或取消→继续战斗”。** 键鼠和手柄都要找得到入口、看懂修改结果，返回时不丢值。只需一两个设置就沿用具体行适配器；扩成完整设置页时，再补定义、草稿与保存，不为设置换 UI 框架。

**沿同一路径二改。** 加字号档、改键、按条件隐藏当前项及放弃更改／重置确认层，保入口与返回路径；本示例不实现显示模式／分辨率切换。

##### 底座选择：保留现有菜单，只补缺的链

| 底座（锁定版本） | 这个菜单直接有什么 | 还要项目补／作者成本 | 迁移代价 | 默认 |
|---|---|---|---|---|
| **uGUI**（Unity 6000.3） | Selectable 的 Automatic／Explicit 导航、EventSystem、TMP 值文本；现有暂停菜单可直接加页 | 设置定义、草稿和保存要项目补；动态隐藏后要重接导航；背景点击默认清选择 | 无（已用 uGUI） | ✅ 已有 uGUI 项目保留 |
| **UI Toolkit 6.3** | UXML／USS、运行时数据绑定、ListView、焦点控制；层级重建后要重设焦点 | 设置模型同样要项目补；行控件、样式和焦点要重做；6.7 的新能力不套到 6.3 | 高（重建现有页） | 🧪 新项目且团队已用 UITK 时直接试；不为设置页单迁 |
| **UMG 5.8＋CommonUI** | UMG 控件与导航；CommonUI 的激活栈、目标焦点和返回处理；`bAutoRestoreFocus` 与焦点恢复；Lyra GameSettings 提供可借的定义、编辑条件和注册表模式，但它是示例插件不是引擎内置 | 仍需项目设置会话；CommonUI 的激活、返回和焦点策略要学；小菜单照搬整套插件会增维护 | 中到高 | ✅ 已有 UMG 保留；🧪 多层模态／设备提示反复出现才加 CommonUI |

官方 UI vs Game Input 样例可借显式 UI 交接和选择保存；它明确不支持 mixed models，也没有嵌套弹窗栈，不能当完整菜单底座。CommonUI 不包办 UMG 导航；uGUI 的 Deselect on Background Click 默认清选择；Toolkit 禁用 `UIDocument` 的 GameObject 后层级会重建，重新启用时须再次设置焦点。选择底座看现有项目缺什么，不按 API 数量换框架；[整页选型与迁移案例](../../docs/research/wp10-content.md#整页选型回流ui-toolkit-新能力与迁移成本)保留版本差异和作者成本。

**实现起点分两条。** 单项设置先看下面已采用的 FPS 具体行；完整原生设置页看后面的 `SettingDef` 表、`SettingsSession`、音量行适配器与可观察完成／失败的存储层。二改只在同一会话加定义和行适配器，确认层与焦点回退留在菜单层。

[FPS 的单行灵敏度设置](https://github.com/dbvv1/FPS-Like/blob/239df5badd8c43e14f57d381af379805910a1232/src/input/sensitivity.ts)沿原暂停菜单走通改值、保存／取消、重载、恢复默认及回到开火换弹；浏览器保存失败时保留原运行值和草稿；恢复默认也先写入草稿，保存并应用时只删除自身覆盖键，取消不改存储。异步指针锁获准时仍核未提交草稿，不能只在“继续”点击时检查一次；未提交就留在菜单供保存或取消。

**网页已有 DOM 菜单，优先借原生模态隔离背景，再补游戏自己的返回语义。** 用带可访问名称的 `<dialog>` 配合 `showModal()`／`close()`，让浏览器处理背景 inert 与导航范围，不先手写 Tab 循环。首次打开聚焦进入／继续／下一回合；内容更新后只在原焦点已隐藏、禁用或离开菜单时回有效主按钮，保住仍有效的滑块焦点。尤其要测“下一回合替换按钮→指针锁失败”：菜单还开着，不代表旧焦点仍能操作。菜单关闭与玩法恢复权限分别处理；外层致命错误出现前先释放模态，避免错误被顶层菜单遮住。Unity／UE 仍沿本节自己的原生 UI 与输入路由，不套 DOM API。

**整局菜单链要走到清零后再次推进，不能只验“按钮能点”。** FPS 默认与 AI 材质＋ground 组合在 Canvas2D 中各自然完成六回合：第三回合结束显示换边，第四回合的攻守、出生侧与朝向一起变化；终局“再打一场”清零回合、比分和历史记录，再进入能推进，Esc 后 tick 保持不变。给 AI 的验收应同时读 HUD 与模拟诊断，避免只换文案、旧比分残留或菜单关闭后游戏仍冻结；已有短输入回放可复用，不能替代这条完整状态链。此次玩家原地、机器人自然交战，未验证主动战斗操控，Canvas 也没有展示候选材质，不据胜负差判手感。固定实现 `8ac82f2` 的[单份完整功能结论](https://github.com/dbvv1/FPS-Like/blob/885a53c542f42c4349c6e1d190f1ea8f4423c459/docs/quality.md)已入默认分支，网站更新仍待批准；本例不提升原生引擎评级。（2026-11-03 Asia/Shanghai）

**返回按层处理，不把取消草稿等同于继续游戏。** 对需要指针锁的桌面 FPS，可让设置内 Esc 取消未应用草稿并返回原设置入口，暂停层则由继续按钮确认；用局部 `keydown` 消费 Esc 并执行这条动作。支持时设 `closedby="none"` 禁止浏览器自行关闭，不能只靠 `cancel.preventDefault()`：连续关闭请求可能已不可取消。验收既走 Tab／Shift+Tab、保存／取消、退出锁定与再次进入，也看窄屏与放大后真实控件；固定诊断入口若压住设置正文，就放回正常布局流。

**兼容要分两层核。** `showModal()` 与 `closedby` 不是同一支持范围；可用 `'closedBy' in HTMLDialogElement.prototype` 检测后者。缺少 `closedby` 时保留明确返回按钮、菜单内键盘处理与可取消事件兜底，并在目标浏览器验平台返回动作；键盘回退不等于手机返回手势已覆盖。缺少原生模态能力则沿已验证的现有模态组件，不把 `aria-modal` 当作背景输入隔离。浏览器自身导航可拿走焦点，游戏要保证的是它不落到背景对局控件。

来源：[HTML dialog 与 close watcher](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element)、[连续关闭的取消条件](https://html.spec.whatwg.org/multipage/interaction.html#close-watcher-infrastructure)、[Chrome 134 发布说明](https://developer.chrome.com/release-notes/134#dialog-light-dismiss)、[MDN closedBy 支持范围](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/closedBy)，核实 2026-10-26；MDN 当前仍标 Limited availability。本端真实键盘与菜单图检查在 Chromium 155 CPU 后端，下一回合拒权另用真实 Hud 组件与受控失败验收。

**提示随当前设备。** 键盘显示可读键名，手柄显示对应键位图标；换设备后重取确认／返回／应用提示，不退出菜单。缺图标时回退到文字，不让玩家猜当前按什么。

```mermaid
flowchart LR
  A[暂停菜单] --> B[设置页]
  B --> C[改草稿]
  C -->|音量| D[即时预览]
  C -->|字号／改键| E[草稿待应用]
  D --> F{应用}
  E --> F
  F -->|是| G[保存成功后应用]
  F -->|否| H[恢复预览并丢草稿]
  G -->|失败| C
  G -->|成功| I[回暂停菜单]
  H --> I
  I --> J[恢复玩法输入]
```

##### 三类生效时机与返回

| 类型 | 典型设置 | 玩家看到什么 | 取消与返回 |
|---|---|---|---|
| **即时预览** | 主音量、音乐、语音 | 推滑块立即听到，值文本同步 | 取消恢复本次编辑开始时的快照；有未应用改动时返回，先问“放弃更改？” |
| **按应用提交** | 字号、界面缩放、部分画质、改键 | 改的是草稿，点“应用”后整页生效 | 取消不写运行时；改键恢复原 override；未应用改动返回同上 |
| **需重启** | 渲染后端、输入后端、部分平台画质 | 保存后行标“重启后生效”，本局不变 | 返回不撤销已保存值；保存成功即不再问“未保存” |

音量的即时预览写 AudioMixer.SetFloat 的暴露参数（调用后快照不再接管该参数），取消时写回本次编辑开始前的值。OpenTTD 的设置描述表把 `NewgameOnly`、`NotInSave`、`NotInConfig`、`startup` 写成定义字段，配置保存与游戏存档分开；可借它把时机放进定义，而不是散落在每个 UI 回调里。显示模式的引擎契约只在 WP10 设置到保存保留，不进入本节确认层。

**改键复用[前节的捕获与取消规则](#二改改交互键再加入第二位玩家)，接同一草稿／保存链。** 应用前另查同动作与全局快捷键冲突；组合键按子 binding 索引改，不能把组合根当一个键。显示用 `GetBindingDisplayString`／当前设备的按键名，不硬编码“A／×”；换设备后重取提示。GUID、冲突和迁移边界继续沿用[改键持久化](../../docs/research/wp10-content.md#103)。

**隐藏项与确认层的默认。** 可见性由定义里的条件决定，例如未启用语音时隐藏语音音量行；不要删数据，也不要每帧重建整页。当前焦点行被隐藏时，焦点移到下一条可见行，没有就上一条，再没有就本节第一行；滚动位置和已改值保留。确认层默认焦点放在最不破坏当前状态的动作：放弃更改层选“继续编辑”，重置层选“取消”。关闭确认层回到打开它的那一行；该行已隐藏就按上面的顺序找最近可见行。关闭设置页只撤本层；关闭暂停菜单才释放本层暂停持有，其他暂停来源仍由各自持有者管理；第二个菜单重复同一政策才抽共享菜单层，不为首版先建框架。

**大字档。** 用一个 `fontScale` 作用于菜单标题、标签、值和键位摘要，不给每个控件单独改字号。放大后标签和值都要在：窄宽度先把值换到标签下一行，再让列表滚动；不把值裁掉，也不用缩小字号换空间。焦点环、滚动条和底部“确认／返回／应用”摘要一起放大；验收走同一路径的 100% 和 150% 两档，最长标签和最长值都要看。

##### 设置责任与导航接口

设置本身有七项责任：定义、当前有效值、已保存值、草稿、预览、应用与保存、绑定；下表另列导航焦点与输入路由，避免把它们塞进某个控件回调。

| 职责 | 谁持有 | 默认做法 |
|---|---|---|
| 设置定义 | 项目设置表 | 每个设置一条：稳定 id、默认值、控件类型、生效时机、读有效值／写运行时、可见条件、标签和值格式。Unity／UE 都没有覆盖全部设置的通用定义／草稿模型（UE 的 `UGameUserSettings` 只覆盖部分用户设置），这张表是项目自己的。 |
| 当前有效值 | 设置会话 | 最近一次提交后已生效的值；启动时从已保存值应用，缺项用默认值。预览期间运行时可能暂时不同，快照另存。 |
| 已保存值 | 存储层＋设置会话 | 上次成功保存的值；可能含“待重启”项，和当前有效值不同。 |
| 草稿 | 设置会话 | 打开设置页时从已保存值复制；玩家改动只写草稿并按值语义标脏，不直接写存档。 |
| 预览 | 设置会话 | 只给需要即时反馈的项（主音量、音乐、语音）写运行时输出，同时保留本次编辑开始时的有效值快照；应用成功后把快照推进到新的有效值。预览不是保存。 |
| 应用与保存 | 设置会话＋存储层 | 应用把草稿中按提交生效的项写运行时；保存只写文件／平台存储，并返回可观察的成功、失败或不确定结果。两者分开调用。 |
| 控件绑定 | 行适配器 | 每种控件一个适配器，只读定义、显示值和转发改动；不持有存档键，也不复制事件链。 |
| 导航焦点与输入路由 | 菜单层＋输入层 | 菜单层管当前层、初始焦点、隐藏项后的焦点和返回目标；输入层管 UI／玩法模式切换，UI 消费输入不自动挡 gameplay，沿用[输入与暂停](#输入与暂停先定动作权限再切输入)。 |

**扩展型原生设置页的实现示意。** 按前面的三类生效时机接定义、会话与存储；下面是项目约定，不是 Unity／Unreal 内置类。

```csharp
enum ApplyTiming { Preview, OnApply, OnRestart }

sealed class SaveResult {
    public bool Ok;          // 只表示存储层观察到写入并替换／移动完成，不是引擎内建返回值
    public bool Uncertain;   // 替换阶段异常，盘上可能是新值或旧值
    public string Message;
}

sealed class SettingDef<T> {
    public string Id;                          // 稳定存档键，不用行号或显示名
    public T Default;
    public ApplyTiming Timing;
    public Func<SettingsRuntime, T> Read;      // 打开／刷新时读有效值
    public Action<SettingsRuntime, T> Apply;   // 只改运行时
    public Func<T, string> Validate;           // 返回 null 表示通过；改键冲突等
    public Func<SettingsContext, bool> VisibleWhen;
    public string LabelKey;
    public string Format(T value);             // 值文本、单位和特殊状态
    public Func<T, T, bool> ValueEquals = (a, b) => EqualityComparer<T>.Default.Equals(a, b); // 可覆盖；浮点按落盘精度
}

// 打开设置页：一次会话，不把事件和存储塞进每个滑块
var effective = runtime.CurrentValues();       // 最近一次提交后已生效的值
var stored    = store.LoadOrDefaults(defs);    // 上次成功保存，可能含待重启值
var draft     = stored.Clone();                // 本次编辑，保留待重启项
var preview   = effective.Clone();             // 取消时恢复本次编辑开始时的运行时值
var previewTouched = new HashSet<string>();    // 本次会话实际改过运行时的预览项

void OnRowChanged<T>(SettingDef<T> def, T value) {
    draft.Set(def.Id, value);
    if (def.ValueEquals(draft.Get(def.Id), stored.Get(def.Id)))
        dirty.Remove(def.Id);                  // 50→60→50：回到已保存值，不再算未保存
    else
        dirty.Add(def.Id);                     // 只和 stored 比，不和 effective 比
    if (def.Timing == ApplyTiming.Preview) {
        def.Apply(runtime, value);             // 预览随实际值，不受脏状态影响
        previewTouched.Add(def.Id);            // 取消时按实际碰过的项回快照
    }
    row.Refresh(def, value);                   // 行显示随实际值；dirty 只控制未保存提示
}

SaveResult ApplyAll() {
    // 未保存与待应用分开：重开后 stored=draft 也可能仍不同于运行时。
    var applyDefs = defs.Where(def => dirty.Contains(def.Id)
        || (def.Timing != ApplyTiming.OnRestart
            && !def.ValueEquals(draft.Get(def), def.Read(runtime)))).ToArray();
    foreach (var def in applyDefs) {
        var invalid = def.Validate?.Invoke(draft.Get(def));
        if (invalid != null) {
            status.Show(invalid);
            return new SaveResult { Ok = false, Message = invalid }; // 保留草稿与待应用值
        }
    }
    var result = store.Save(draft);             // 可观察的完成／失败，来源见下
    if (!result.Ok) {
        status.Show(result.Uncertain
            ? "保存结果不确定；当前更改仍在，重开会丢弃草稿，可先重试"
            : "保存失败，更改还在，可重试");
        return result;                          // 不关页、不清 dirty、不丢 draft、不改运行时
    }
    foreach (var def in applyDefs)
        if (def.Timing != ApplyTiming.OnRestart)
            def.Apply(runtime, draft.Get(def)); // 包含已保存但尚未应用的 Preview／OnApply 项
    stored = draft.Clone();
    effective = runtime.CurrentValues();       // 重新读实际已生效值，OnRestart 仍保持旧值
    preview = effective.Clone();                // 下一次取消回到刚应用的值
    previewTouched.Clear();
    draft = stored.Clone();
    dirty.Clear();
    return result;
}

void Cancel() {
    foreach (var def in touchedPreviewDefs())
        def.Apply(runtime, preview.Get(def.Id)); // 按实际碰过的预览项恢复，不依赖 dirty
    draft = stored.Clone();                       // 保留已保存的待重启值
    dirty.Clear();
    previewTouched.Clear();
}
```

**保存结果从哪来。** `store.Save` 的 `Ok` 不能直接取引擎调用：Unity 的 `PlayerPrefs.Save()` 返回 void，UE 的 `save_settings()` 返回 None，正常返回只说明调用发生，不说明已经可靠落盘，更不能用它清 dirty；只有 PlayerPrefs 的工程也不能把 `Save()` 包装成永远成功。项目已有返回错误或完成事件的存储（存档服务、平台云存档）就直接接；没有就把 `draft` 转成 DTO，用一个最小文件适配器把可观察边界收在三步：

```csharp
sealed class FileSettingsStore {
    readonly string path;
    string Tmp => path + ".tmp";
    string Bak => path + ".bak";

    public SaveResult Save(SettingsDraft draft) {
        string json;
        try {
            var data = draft.ToSettingsData();       // DTO 只用可序列化字段／List，不用字典或接口
            json = JsonUtility.ToJson(data, true);   // 1. 序列化完成
            var normalized = json.Trim();
            if (normalized.Length == 0 || normalized == "{}" || normalized == "null")
                return new SaveResult { Ok = false, Message = "序列化结果为空，未写入" };
        } catch (Exception e) {
            return new SaveResult { Ok = false, Message = "序列化失败，未写入：" + e.Message };
        }

        try {
            using (var fs = new FileStream(Tmp, FileMode.Create, FileAccess.Write, FileShare.None))
            using (var w = new StreamWriter(fs, new UTF8Encoding(false))) {
                w.Write(json);
                w.Flush();
                fs.Flush(true);                       // 2. 写入并刷出中间文件缓冲
            }
        } catch (Exception e) {
            TryDelete(Tmp);
            return new SaveResult { Ok = false, Message = "写入失败，原文件未替换：" + e.Message };
        }

        var replacing = File.Exists(path);
        try {
            if (replacing) File.Replace(Tmp, path, Bak); // 3. 替换完成
            else File.Move(Tmp, path);
            return new SaveResult { Ok = true };
        } catch (Exception e) {
            return new SaveResult {
                Ok = false,
                Uncertain = true,                     // 可能已换或未换，不能报告成功
                Message = "替换阶段异常，盘上可能是新值或旧值：" + e.Message
            };
        }
    }

    static void TryDelete(string file) {
        try { if (File.Exists(file)) File.Delete(file); } catch { }
    }
}
```

`Ok` 的边界在文件系统，不等于引擎级持久化。它只表示本进程观察到“序列化成功、临时文件写入并 `Flush(true)` 返回、目标文件替换或移动返回”。序列化成功也只表示 `JsonUtility.ToJson` 没抛异常且结果非空，不证明所有字段都进了 JSON；它不保证断电／系统崩溃后仍可读，不覆盖同步盘、杀毒软件或另一进程同时写，也不证明盘上内容能再次反序列化；`File.Replace` 还要求源和目标同卷，部分平台不支持时会抛异常。读取层遇到无法解析或缺失的目标文件应回退 `.bak` 或上次有效档并提示，不能静默用默认值覆盖。承诺的是可观察的完成／失败反馈，不是引擎级持久化成功。

**统一顺序：校验草稿 → 保存 → 应用运行时。** 改键冲突、数值范围等在 `store.Save` 前拦截，失败只提示并保留草稿。本示例不实现显示模式／分辨率切换；若项目另做，它需要引擎自己的确认／回退和超时，不能把这条分支混进本示例的保存流程。

**一次应用按状态转换，不按弹窗顺序记忆。** 行显示按三层取值：脏项（draft 与 stored 按 `ValueEquals` 不等）显示草稿；`OnRestart` 且已保存值不等于有效值时显示已保存值并标“重启后生效”；非 OnRestart 项若 stored 与当前运行时不同，显示 stored 并标“已保存，待应用”；其余显示有效值。取消回到已保存值，而不要回到旧有效值，否则上次保存的待重启项会被丢掉。启动时先把已保存值应用到运行时，再让 `effective` 等于它；`OnRestart` 项在 `ApplyAll` 里只更新 `stored`，不改运行时。

| 状态／动作 | stored | draft 与 dirty | 运行时／effective 与预览 | 页面与下次打开 |
|---|---|---|---|---|
| **应用成功** | 推进到草稿 | draft 回到 stored，dirty 清空 | 非 OnRestart 项写入运行时，`effective` 重读运行时；`preview` 重置为 `effective`，`previewTouched` 清空 | 行显示生效值；OnRestart 且已保存值不等于有效值时显示“重启后生效”，下次打开仍是待生效值，不是旧的有效值；取消回到刚应用值 |
| **保存失败** | 不变 | 草稿、dirty 都不动 | 运行时与 `effective` 都不变；OnApply 项不写，Preview 项仍是试听值 | 不关页、不清 dirty、不丢草稿，提示可重试；不自动重试或自动关页 |
| **保存结果不确定** | 不变 | 草稿、dirty 都不动 | 同上 | 不显示“已保存”，保留页面并提示可先重试；要重开确认盘上结果，先说明重开会丢弃草稿 |
| **取消** | 不变 | draft 回到 stored，dirty 清空 | 按 `previewTouched` 恢复本次碰过的预览项；已保存待重启值保留 | 未保存改动丢弃，待生效标记保留 |
| **重开**（盘上有保存值） | 从盘载入 | dirty 为空 | 不自动改运行时；非 OnRestart 的 stored 与运行时不同时显示“已保存，待应用”，OnRestart 且已保存值不等于有效值时仍显示“重启后生效” | 玩家明确应用时，即使 dirty 为空，也把这些项纳入校验和提交 |
| **真正重启** | 启动时应用到运行时 | — | `effective` 等于 stored | 待生效标记自然消失 |

**`dirty` 只回答“草稿和已保存值是否不同”。** 50→60→50 回到原值就清掉，返回时不再弹未保存；只和 `stored` 比，不和 `effective` 比，因为已保存的待重启值本来就与当前有效值不同，拿有效值比会把“已保存但尚未生效”误报成未提交。应用集合另含非 OnRestart 且草稿不同于实际运行时的项，与 dirty 无关；因此重开后的已保存字号 150%、运行时 100% 即使 dirty 为空，也能在明确应用后生效。集合先固定，再校验、保存和提交。`ValueEquals` 默认用 `EqualityComparer<T>.Default`，浮点／改键等由定义覆盖：浮点按实际落盘精度或滑块步长量化后比较，枚举按枚举值，改键按 binding id 加 override 路径，字符串按序数；不用对象引用或 UI 原始浮点噪声。

**新增一个设置只做三步：** 在表里加一条定义；给它的控件类型注册或复用一个行适配器；补一条“打开→改→应用／取消→再打开”的回归用例。存档键、脏标记、应用、保存和返回都走同一会话，不要为每个滑块再写一套回调和存储。

##### 交给 AI 的首版与第二次需求

| 轮次 | 给 AI 的目标、现有入口和约束 | 要求返回的差量 | 人验收 |
|---|---|---|---|
| **首版：音量** | 目标：暂停→设置→主音量→试听→应用／取消→返回。入口：现有暂停菜单、AudioMixer 的暴露参数、现有设置文件。约束：一条定义、一个会话、一个行适配器；预览与保存分开。 | 新增 `SettingDef` 表、`SettingsSession`、音量行、存储返回值；覆盖应用成功、保存失败、取消三条路径。 | 键鼠和手柄各走一遍；推滑块能听到且取消后回到原音量；保存失败时页面不关、值还在；返回后战斗输入恢复。 |
| **二版：大字＋改键＋隐藏＋确认** | 在首版上追加：字号档、跳跃改键（含冲突）、按条件隐藏当前行（如未启用语音时隐藏语音音量）、放弃更改／重置确认层。入口和会话不变。 | 加字号定义和 `fontScale`；加改键定义、捕获、冲突检查和 override 恢复；加 `VisibleWhen` 与焦点回退；加确认层和默认焦点。 | 100%／150% 下标签和值都可读；改键取消不改变原键；隐藏当前行后焦点落到相邻可见行；确认层取消回到原行；保存失败仍保留草稿。 |

来源（2026-10-25 核文档与源码，见 [WP10 设置到保存](../../docs/research/wp10-content.md#settings-pipeline)）：
- **保存与原子写**：Unity [PlayerPrefs.Save](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/PlayerPrefs.Save.html) · [JsonUtility.ToJson](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/JsonUtility.ToJson.html) · UE 5.8 [UGameUserSettings](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/GameUserSettings?application_version=5.8) · .NET [FileStream.Flush](https://learn.microsoft.com/en-us/dotnet/api/system.io.filestream.flush?view=netstandard-2.1) / [File.Replace](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.replace?view=netstandard-2.1)
- **音频与改键**：[AudioMixer.SetFloat](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Audio.AudioMixer.SetFloat.html) · [AudioListener.volume](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/AudioListener-volume.html) · Input System 1.20 [改键保存](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/manual/save-load-rebinds.html) / [API](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.InputActionRebindingExtensions.html)
- **导航与焦点**：[uGUI Navigation](https://docs.unity3d.com/Packages/com.unity.ugui@2.0/manual/script-SelectableNavigation.html) · UITK [焦点 FAQ](https://docs.unity3d.com/6000.3/Documentation/Manual/UIE-faq-event-and-input-system.html) / [display/visibility](https://docs.unity3d.com/6000.3/Documentation/Manual/UIE-USS-SupportedProperties.html) · [Lyra Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/lyra-sample-game-settings-in-unreal-engine) · CommonUI [Input Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/commonui-input-technical-guide-for-unreal-engine) / [UCommonActivatableWidget](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/CommonUI/UCommonActivatableWidget) · [OpenTTD 配置实现](https://github.com/OpenTTD/OpenTTD/blob/cb7027538ccd8c4c15a592fc8f43b623b3fdf3f8/src/settings.cpp)

### 压低卡顿与设备耗用

**先把三类现象分开：同一遭遇持续掉帧、首次进房尖峰、往返后内存上涨。** 第一步固定引擎／平台／管线／构建／画质／输入，采一段正常遭遇；再按主线程、worker、GPU、等待分类，加载按 IO→解码→初始化→上传→首绘拆，内存按等价状态快照追引用链。只改证据指向的一层，最后在发布构建复核。帧率目标、画面可读性、冷启动、稳态与峰值内存一起约束；单张 Profiler 截图、平均 FPS 或源码支持都不算收益。不要先扩池、关 GC、转 ECS、开 DRS 或堆监控。

```mermaid
flowchart TD
  A[锁定版本、设备、画质与输入，采一段正常遭遇] --> B[原生分析器：帧时间、线程、GPU 与等待]
  B --> C{哪类现象}
  C -->|同遭遇持续掉帧| D[主线程／worker／GPU／等待分类]
  C -->|首次进房尖峰| E[IO／解码／初始化／上传／首绘]
  C -->|往返内存上涨| F[等价状态快照／引用链／保留类别]
  D --> G[一个可证伪归因]
  E --> G
  F --> G
  G --> H[最小补丁，只改有效层]
  H --> I[同条件开发构建定位与发布构建复核]
  I --> J{帧目标、可读性、冷启动与内存同时达标}
  J -->|否| B
  J -->|是| K[二改：新敌人／材质／波次后重采并重判]
  K --> B
```

#### 设备预算：量最坏场景，不抄通用面数

**按最低设备／分辨率／帧率分预算，量冷启动、首次进房、首技能、峰值战斗与关卡往返。** 记录帧间隔分布（p50、p95、p99、最长帧与次数）、尖峰、稳态与峰值内存、加载到可见／可操作的时长、音频和包体；开发构建定位，发布构建复核。60 fps 的 16.67 ms 是整帧，CPU／GPU／等待不简单相加。在固定 60 Hz 下，错过一次呈现时机可能出现约 33.3 ms 的帧间隔；偶发一帧不等于整段退到 30 fps，P95 是否跳档取决于这类间隔出现的比例。先用同路线、无录制的原始帧间隔确认频率和所在路段。设备预算、DRS、呈现节奏、粒子和闲时选择沿用已有结论，本节只把它们接进同一条采集与复核路径。呈现节奏与持续长帧另见[平均 FPS 与实际看到的动作不是同一个承诺](../../docs/research/2026-10-14-game-wp10-client-modules.md#呈现节奏补研平均-fps-与实际看到的动作不是同一个承诺)，它管呈现同步与排队，不替代这里对工作耗时的归因。

**稳态掉档和首动作尖峰分开修。** [《雪线回波》本机对照](https://github.com/dbvv1/a1dbv/blob/0fdc83d18ea9e21a42b4f3fd9ae39a0bab9fcfe2/docs/collaboration/demo-trial-20261117.md#L236-L246)中，消除斜坡雪地条纹后，撤离段 P95 仍是 16.7 ms，主游玩段仍是 33.4 ms；提前音效并预热相关材质后，首枪的 `drawMs` 从 84–94 ms 降到 66–71 ms，也不代表进入稳态。保留同机位画质，先单独试阴影投射范围或 AO 分辨率之一，与原配置对比同一游玩段；首次深度材质和首枪另做冷启动对照。记录帧间隔、长帧比例和阶段；`drawMs` 是提交侧读数，不当成独立 GPU 耗时，也不凭这些对照给某个通道定责。（2026-11-25 实测）

<a id="shared-depth-ao-scale"></a>

**AO 降采样保留共用深度；调完窗口尺寸再验一遍。** 如果雾效从 `GTAOPass` 的 `normalRenderTarget.depthTexture` 取深度，保这张图全分辨率，只将 AO 与降噪目标缩到 0.5×。Three r170 原版 `setSize` 会把三个目标及 AO、降噪的尺寸 uniform 全设成同一尺寸。用现有 composer 触发一次 resize，检查三张图实际尺寸，并确认降噪的 `resolution` 跟着半尺寸。若它确实是半尺寸，半径 4.9→2.5 只近似保外圈距离（4.9→5.0 个全尺寸像素），内圈仍从 1 变 2；用接触边缘、雾边和移动镜头对照，不当作等价核。

**拆开画质留证与计时；看分镜，不只看整局。** 《雪线回波》RTX 5070 隔离试验同时改了 AO、阴影、LOD 和材质。关闭采图时，整局 P95 同为 16.8 ms，第三人称 P95 却从 16.8 升到 33.2 ms，最慢帧从 50.1 降到 33.5 ms；新版带 30 张截图时整局 P95 为 33.3 ms。判断第三人称退步时，固定同镜头、角色网格和投影件，只切换一个变量如衣料噪声；先无录制比较相同路段，再另拍前后画面。这组组合对照不定责到任何单项，也不替代发布版跑测。

依据：[第八批实机记录](https://github.com/dbvv1/a1dbv/blob/6ba869d73753245d1ae7085a2ed7fdadea33cbd2/docs/collaboration/demo-trial-20261117.md#L248-L263) · [Three r170 resize](https://github.com/mrdoob/three.js/blob/r170/examples/jsm/postprocessing/GTAOPass.js#L489-L505) · [降噪采样偏移](https://github.com/mrdoob/three.js/blob/r170/examples/jsm/shaders/PoissonDenoiseShader.js#L166-L179)。半径与 resize 行为按 r170 源码核算。

静止菜单确为渲染耗用才试 OnDemandRendering，保所需更新、输入／异步到达恢复绘制；耗用未降或首反馈变迟就退回。[Unciv 与 Android 延迟反例](../../docs/research/2026-10-14-game-wp10-client-modules.md#闲时预算少画几帧不等于整个应用一起慢)。

**先固定降采样定位，再决定 DRS。** GPU 时间受益且负载波动才试有可辨下限的动态档；稳定负载保固定档，到下限仍超预算就修实际热点。Unity 6.3 URP 缩放示例非自动预算器，HDRP 17.3 有组件；UE 核平台原生预算。HUD 清楚不代场内警告，DRS 不保证避突发尖峰；[Fortnite 与管线对照](../../docs/research/2026-10-14-game-wp10-client-modules.md#分辨率预算固定档动态档与内容取舍)。

<a id="native-script-profile"></a>
#### Godot 实采：先拿到有效脚本样本，再决定是否优化

**✅ 沿既有 Profiler；让 AI 离线读 Godot 脚本报告时，可用官方本地调试器，而非先加 AI 性能平台。** [原生应用实验](../../experiments/godot-export-adoption/README.md#脚本采样把实际回合交给官方-profiler)的可选 `--profile` 已从真实 debug 包采到原回合和内容二改。它补的是“采集→归因→二改复采”，既有 Unity／UE 的时间轴、目标设备与发布复核仍沿下文。

1. **锁同一操作与版本。** 保开局、移动、刷怪、碰撞死亡、重开及玩法结果；先分清取的是源工程、debug 包还是 release 包。已有正常操作自动化就沿用，不为产生热点偷偷加负载。
2. **启用并在对象仍活着时收尾。** 本地命令使用 `--debug --profiling`；本例在回合接收完成、场景销毁与测试清理前调用 `EngineDebugger.profiler_enable("scripts", false)`。只加 `--profiling` 实际无报告；快速退出后才看累计，曾只得到 `ACCUMULATED: total: 0.0`，不是“游戏不耗时”。
3. **先认样本，再读排行。** 必须有本轮玩法函数及非零调用数；区分 `total`（含嵌套）、`self` 与 `tcalls`。累计页的 `total` 是脚本 self 之和，不是整帧／总运行时；嵌套百分比不能相加。测试探针也在表中，先标出它，不拿探针等待／调度去优化玩家代码。
4. **按内容变化解释复采。** 同一原生消费者中，v1／v2 的 `player._process` 都为 406 次；更密波次使原刷怪回调从 2→5 次，原位移、死亡和重开仍过。先判断新增工作是否正是需求；没有目标设备热点证据，就不因排行第一或百分比上升改算法／上对象池。

本次是 Linux headless 固定步回合的脚本采样接入，不测实际帧率、GPU、目标机预算或优化收益；release 的原玩法回归另过，但不因此继承 debug 采样。要解决真实掉帧，换成目标设备上同条件、同采样方式的正常操作，再按后文分类定位与复核。

依据：官方 4.7.2 `LocalDebugger`、`GDScriptLanguage`、主循环清理源码与原生包实跑；官方 Profiler／Tracy、现成 benchmark 与中文作者工具对照见 [WP10](../../docs/research/2026-10-14-game-wp10-client-modules.md#native-script-profile)。核实 2026-10-26。

#### 采集：四个建议标记串一条正常遭遇

**用 `PrepareEncounter`／`ActivateEncounter`／`SpawnWave`／`ReleaseEncounter` 标真实工作边界；它们是项目建议语义，不是 Unity／UE 内置 API。** 标记只圈一段可解释的工作，不逐函数加；先四个够用，证据指向某段再嵌一个子标记。

| 建议标记 | 圈住的真实工作 | 最少记录 | 不能据此判断 |
|---|---|---|---|
| `PrepareEncounter` | 选内容、读盘／加载、初始化、上传准备；玩家已可操作后的持续更新不放在这里 | 开始／结束、资源集合、线程、冷／热缓存 | 标记长不等于这段都在耗 CPU；可能含等待 |
| `ActivateEncounter` | 提交遭遇状态、首绘、首个预警与首个可操作反馈 | 首个可见帧、首个可操作帧、首技能时刻 | 加载完成不等于能回应 |
| `SpawnWave` | 每次波次生成、实例化、AI／导航注册 | 波次规模、实例数、分配、主线程／worker 占用 | 平均生成时间会掩盖单波尖峰 |
| `ReleaseEncounter` | 离场、释放、回池、卸载；沿用现有生命周期 | 释放前后对象／原生资源、句柄、驻留 | 调用了释放不等于资源已归还 |

**同步采样与阶段经过时间分开。** 原生 CPU scope 只圈同一次同步执行片段，返回／异常前成对关闭；Unity 的 `ProfilerMarker`（含 `Auto()`）不能跨 `await`／`yield`，UE 的作用域计时也只承诺当前作用域工作。加载等待、跨帧首绘、异步释放完成沿已有遭遇／阶段身份分别记开始与完成的时间或帧号，再与原生时间轴对齐；它们是经过时间，不冒充 CPU 耗时。四个建议语义名保持，表中的阶段工作按同步片段采样，不用一个 scope 包完整异步过程。[Unity 官方标记说明](https://docs.unity3d.com/6000.3/Documentation/Manual/profiler-add-markers-code.html)

Unity 用 `ProfilerMarker`（`static readonly`，`Begin()`／`End()` 或 `Auto()`）；`Begin/End` 带条件编译，在非 Development 的 Release 构建中被编译掉，发布包不能靠这些自定义标记定位。UE 用 `TRACE_CPUPROFILER_EVENT_SCOPE` 家族，trace channel 默认关闭，需在 Development／Test 构建显式开启；动态字符串名有额外 CPU／内存开销，优先静态名。两端都先记构建类型、平台、图形 API、画质、分辨率、是否冷缓存；Unity／UE 与 Editor／Player 的同名标记不是同一机制。

#### 分类：主线程、worker、GPU 与等待

**先看同一时间轴上的线程，再看单个标记。** Unity 6.3 CPU Usage 默认 Timeline 显示所有线程；Hierarchy 一次只看一个线程，Inverted Hierarchy 用来看许多小样本的累计。UE 5.8 Timing Insights 按线程分 CPU／GPU 轨道，Callers／Callees 给出调用关系。

| 看到的信号 | 先查什么 | 不能据此下结论 |
|---|---|---|
| 主线程项目代码样本占主导 | 主线程 Hierarchy／Inverted Hierarchy，按方法与分配下钻 | 不先归因到“引擎慢” |
| worker／job 轨道忙，主线程出现 `JobHandle.Complete`／`WaitForJobGroupID`／`Semaphore.WaitForSignal` | Timeline 同刻的 worker 工作与依赖链 | 等待标记不是该函数在耗 CPU；也不是把工作搬回主线程的理由 |
| GPU 轨道忙，主线程出现 `Gfx.WaitForPresentOnGfxThread` | GPU 模块／Frame Debugger／平台 GPU 工具；过绘制、draw call、分辨率、着色器 | 不要优化主线程热点来解 GPU-bound |
| `Gfx.WaitForCommands`／`Gfx.WaitForRenderThread` | 渲染线程命令与主线程提交；是否多线程渲染 | 不能把等待直接算到某个渲染函数 |
| `WaitForTargetFPS` | 限帧／VSync／实际刷新率；Editor 用它模拟 VSync | 不是“应用在忙”，也不代表玩家构建同样空闲 |
| `Physics.Processing` | 同刻 worker 物理任务；对象数与 job stealing | 不一定是物理求解本身重 |
| `GC.Alloc`／`GC.Collect` | 分配调用栈、收集频率与峰值 | 零分配不等于低驻留；关 GC 不是修复 |

**CPU 与 GPU 不能简单相加。** 60 fps 的 16.67 ms 是整帧，game／render 线程与 GPU 可以重叠，主线程上的 GPU 等待不是可再加一次的 GPU 时间；`FrameTimingManager` 在 Metal 上甚至可能报告 GPU 时间大于整帧。**采样本身也有开销。** Unity GPU Usage 默认关闭（开销高），Deep Profile 记录所有 C# 调用且开销高，内存快照要数秒；UE trace channel 默认关闭，动态事件名更贵。先用粗粒度模块定位，再对短时复现开深采；比较时保持同一采集方式，不拿带 Profiler 的数和不带的数直接比。等待、版本与采样细节见 [WP10 采集与分类](../../docs/research/2026-10-14-game-wp10-client-modules.md#首发帧时间补研从资源已加载到动作可见)。

#### 首次技能：准备到能回应，而不只是加载完成

**把首次进房／首次技能拆成 IO、解码／解压、初始化、上传、首绘五段；`PrepareEncounter` 准备下一遭遇必要内容，`ActivateEncounter` 记录首个可见帧与首个可操作帧。** 加载完成不等于能回应；未就绪用明确转场或已准备的等价反馈。关键预警与伤害不能靠延后绘制换顺滑，装饰可以降级。

| 阶段 | 先看什么 | 常见假象 | 最小修法／撤回 |
|---|---|---|---|
| IO | Unity File Access 模块的 Thread 列、Asset Loading 模块的 AsyncReadManager 字节分类；UE AssetLoadTime 与 Asset Loading Insights 的包顺序／异步加载 | 主线程等待就以为读盘在主线程；实际可能在 worker | 合并小读、避免同步 `Resources.Load`；先修路径与批量，不先加监控 |
| 解码／解压 | Asset Loading 分类与 CPU 标记；`Texture2D.LoadImage` 同步 | 把解码算进“初始化” | 提前／拆分加载、降规格或换压缩；不靠提高 backgroundLoadingPriority 解决同步解码 |
| 初始化 | `Application.Integrate Assets in Background`、`backgroundLoadingPriority`（仅 Player）、Awake／OnEnable／Instantiate | 读条结束就认为对象可用 | 分批初始化，非关键挪后；池要有上限与耗尽政策 |
| 上传 | `QualitySettings.asyncUploadTimeSlice` 只调上传；`AsyncUploadManager.AsyncBufferResized` 警告 | 把上传算进后台读或 background priority | 预上传、拆大纹理、避免缓冲反复扩容；不删玩法数据换资格 |
| 首绘／PSO | `Shader.CreateGPUProgram`／`CreateGraphicsGraphicsPipelineImpl`；UE PSO Precaching | 资源已加载就不会卡首绘 | 按平台／API 采 GraphicsStateCollection 或补 bundled cache；覆盖新材质／keyword，计内存 |

`allowSceneActivation=false` 时停在 0.9、`isDone=false` 并阻 AsyncOperation 队列，随后卸载也不能运行；把旧场景、新数据与预热的并存峰值计入内存。旧 WarmUp 在 DX12／Vulkan／Metal 不保完整 PSO；UE PSO Precaching 可能延迟 proxy／默认材质而丢关键预警，先准备必要组件，遗漏再补 bundled PSO。新材质／keyword／画质补采、严格匹配查缺包，验冷首发、再发、重启、切档；无改善或等待／内存超预算就撤回扩大预热／池；[版本与反例](../../docs/research/2026-10-14-game-wp10-client-modules.md#首发帧时间补研从资源已加载到动作可见)。

#### 往返内存：等价状态、引用链和五类保留

**对照等价状态，不拿两个不同时点的总数直接比。** 同一场景、同一位置、同一已加载内容、同一预热与回收时机下取快照：进房稳定后、离场释放稳定后、再次进房稳定后。要么都在自然时点取，要么都执行同样的显式回收并写明；Editor 快照含编辑器自身内存，只用于迭代，最终在 Player 构建核。不同会话的快照不保证可比，其他进程也会影响总量。

| 保留类别 | 怎么认 | 常见误判 | 处理 |
|---|---|---|---|
| 有界缓存／池 | 第一轮升到上限后持平；每轮对象数不增 | 把预热或缓存当泄漏 | 核上限、淘汰与耗尽政策；`defaultCapacity` 只是容量，`maxSize` 限闲置而非借出并发；无上限或随波次增长才是问题 |
| 托管堆保留 | live 对象／used 已回落，reserved／committed 或空闲堆仍高；等价状态多轮看是否趋稳 | 把扩张后保留的空闲堆当成活对象泄漏，或只看 OS 总量 | 先核是否稳定及超预算，追峰值分配／碎片化；不是直接清引用，归还 OS 的时机不保证 |
| 真实对象增长 | 托管 live 对象或 Unity Objects 数量／大小持续增加；UE 按 LLM tag／asset／class 分组 | 把临时对象、有界缓存或空闲堆算成泄漏 | 仅对超出既定寿命仍存活的对象追创建者、静态字段／事件／闭包等引用与所有者；沿现有生命周期修正 |
| 原生资源 | Native Objects／Native Allocations；Unity 需开 `NativeObjects`／`NativeAllocations`；图形大小按对象报告 | 把快照当 GPU／驱动全量 | 与平台工具交叉核；区分 Unity 原生内存与驱动／GPU 私有内存 |
| 临时峰值 | 转场、解压、上传缓冲、render target、场景重叠的峰值 | 只看稳态或只看离场后 | 记录峰值时刻与持续时间；保并存上限与内存预算 |

[Unity 托管内存说明](https://docs.unity3d.com/6000.3/Documentation/Manual/performance-managed-memory-introduction.html)指出扩大的堆即使大部分为空也会保留，归还 OS 的间隔不可靠；先分清 used/live 与 reserved，再决定是否追存活对象。追引用用 Memory Profiler 的 References 面板（选中对象的引用与被引用）；UE 用 Memory Insights 的 LLM tag、asset metadata 与 callstack 分组，memory channel 必须从进程开始就开。`UnloadUnusedAssets` 会查场景对象／组件与静态变量，但不查脚本执行栈，栈上引用不保对象；这是判断“谁还持有”的线索，不是新的释放协议。资源生命周期、所有者与卸载入口沿用[切换关卡与释放资源](#切换关卡与释放资源)。

#### 只改一层：一个可证伪归因与最小补丁

**把归因写成可被推翻的一句话，再做一个最小补丁。** 例：在同一构建／设备／输入下，`SpawnWave` 的主线程分配占该波长帧的主要部分；若把每波新建改为复用，`GC.Alloc` 与 p99 应下降，而峰值内存和可读性不恶化。若 p99 不降或内存／画面变差，归因错误或补丁应撤回。

| 证据 | 最小补丁 | 同条件应看到 | 撤回／警戒 |
|---|---|---|---|
| 主线程每波分配 | 复用／减少分配，池只扩到实测并发 | `GC.Alloc` 与长帧下降 | 关 GC／无限扩池只是移走症状；峰值或卡顿变差就退回 |
| worker 等待 | 减少依赖、合并 job、调整批大小 | 等待样本与主线程长帧下降 | 等待标记本身不是 CPU 成本；别把 worker 工作搬到主线程 |
| GPU 过绘制／粒子 | 缩装饰并发、透明覆盖和大烟片；必要时固定降档 | GPU 时间与长帧下降 | HUD 清楚不代表场内预警可读；提示丢失就退回 |
| 首帧深度／首动作着色器卡顿 | 在加载期预热阴影深度、`SpriteMaterial` 与粒子曳光材质，音效触发点对齐逻辑判定（如扣弹药时）而非等渲染后 | 首次开火／首帧 `drawMs` 尖峰与音画延迟下降 | 预热不覆盖动态变体仍会卡；音效误触发需随状态取消 |
| 上传缓冲扩容 | 预分配／拆批／提前上传 | `AsyncBufferResized` 与首用尖峰消失 | 提高 background priority 不解决上传 |
| 首绘 PSO | 采状态／预热／补 bundled cache | 首绘标记与首次尖峰下降 | 需覆盖新材质／keyword；内存超预算或遗漏就收窄 |
| IO／解码／初始化 | 提前、拆分、降规格、移出主线程 | 加载到首可见／可操作时间下降 | 冷启动变差或关键反馈延后就不算成功 |
| 超出既定寿命的托管活对象仍被引用 | 清静态／事件／闭包持有者 | 每轮对象 diff 持平 | 不要用定期全量卸载掩盖所有者错误 |
| GPU-bound 且负载波动 | 有上下限的 DRS／固定低档 | 帧间隔改善且可读性达标 | 稳定负载、CPU-bound 或已到可辨下限时不选 DRS |

**✅ 黑线与条纹先查几何和受光模型，再决定增加阴影预算。** 固定相机、主光与曝光，先分清缺面、外露底面、亮面自阴影和背光面的明暗噪声；缺面先走[绕序与法线检查](assets/3d.md#减面uvlod与碰撞借成熟工具做小处理)。暗部提亮可能只是掩盖伪影，全关投影又会失去接地感。让 AI 只改一个可解释的变量，保留旧画面，比较主车／角色、通路和危险提示，而不是只盯一块干净的背景。

**连续表面出现黑檐，先核交界环与内部封口。** Star-Rush 原雪帽是独立闭合锥体，雪线处山体局部 x／z 半宽为 21／18，雪帽为 25／22，外露向下底面形成黑檐。实现从 `scenery.js::mountainLower`／`mountainSnow` 开始：切分同一侧面，让交界顶点逐点一致，保留侧面法线与共同变换，不生成内部封口；测试核坐标、朝向与多余水平面，再同灯同相机复看。两处海岸实图的黑檐随几何修正消失；真实屋檐或分离部件仍保留需要的底面。

Star-Rush 的 Three r186 Toon 渐变 `[95,145,195,245]` 在负 `N·L` 仍给直射亮度，阴影采样会调制这部分亮度。把渐变前两档临时置零后，树背颗粒消退，但明暗交界过硬；改用原生 `MeshLambertMaterial` 的 `max(N·L,0)` 连续受光，才保住较自然的过渡。已采用的公路候选配合环境补光 0.7，保主光、1024 阴影图与默认背面投影；此前单加到 2048 只让影边更硬，主要条纹仍在，不值得为此增加四倍阴影像素。四倍是阴影图面积，不是整帧耗时。

实现从**入口显式选择、初始化透传、后端按 opacity 复用材质**开始，不在共享 shader 中全局改色。下面是该项目接口；同一 `options` 传入 `createThreeBackend`，Canvas 兼容路径保持原样：

```js
const options = roadCandidate
  ? {shading: 'lambert', hemisphereIntensity: 0.7}
  : {shading: 'toon', hemisphereIntensity: 2.2};
const rendering = initializeRendering(canvas, options);
```

需要刻意包裹光或卡通分阶时保留 Toon，不把 Lambert 当通用风格升级；错误绕序、亮面自阴影和投影偏移仍各自修。该案例三处固定视角与正常起步／短转向／制动支持的是降噪和层次改善，硬件帧率仍按本节预算路径量。当前车尾偏暗、树云塑料感等差距留在作品的 [quality](https://github.com/dbvv1/Star-Rush-Reborn/blob/master/docs/quality.md)，不靠更大阴影图替代材质与构图。

来源：[已采用受光实现](https://github.com/dbvv1/Star-Rush-Reborn/commit/ecbb4843923b2fe12f994dd9862042c60d40fe5c)（`build.mjs` → `render-init.js` → `render-three.js`）；[雪线几何与回归](https://github.com/dbvv1/Star-Rush-Reborn/commit/c4c7d658f57f5afe9e26ccf0e47dfb4aa307b9b8)（`scenery.js`、`tests/landscape-snow.test.mjs`）；[Three r186 渐变采样](https://github.com/mrdoob/three.js/blob/r186/src/renderers/shaders/ShaderChunk/gradientmap_pars_fragment.glsl.js)、[Lambert 直射项](https://github.com/mrdoob/three.js/blob/r186/src/renderers/shaders/ShaderChunk/lights_lambert_pars_fragment.glsl.js)。源码与软件 WebGL 实测 2026-10-26；Unity／UE 选目标管线对应受光材质，不能照搬本例强度值。

**发布构建复核不能用开发构建的自定义标记冒充：**
- **Unity Release 构建**：自定义 `ProfilerMarker.Begin/End` 在非 Development 构建中被移除，`Auto()` 虽保留调用却不采样；应改用 `FrameTimingManager`（开 Frame Timing Stats，结果延迟四帧；Linux OpenGL／WebGL 无 GPU 时间，Metal 上 GPU 时间可能大于整帧）或 `ProfilerRecorder` 内置计数器（附着期间测量，用后 `Dispose`）。
- **UE Shipping 构建**：Insights／`stat` 是否保留按 `UE_TRACE_ENABLED`、断言配置与引擎源码核实，默认用已有计数器或平台性能工具采集。
- **同条件验收指标**：记录构建类型，比较帧间隔分布（p50／p95／p99／最长帧次数）、加载到首可见／可操作耗时、稳态与峰值内存，不拿平均 FPS、单张截图或 Development 数据充当发布版收益。

#### 密集粒子：先找预算花在哪里，再选 CPU 或 GPU

**分实例／更新与透明覆盖，先缩装饰并发、大烟片和无贡献尾部；池不免活跃成本。** Unity 小反馈用 Particle System，规模确需再试 VFX Graph，核 compute／SSBO／管线（17.3 不支持 OpenGL ES）；UE Niagara Effect Type 缩档，GPU 模拟仍有 System／Emitter CPU 开销。画质只裁演出，可点燃碎片的规则留玩法层；提示丢失或性能／内存恶化就退回。

来源：[Factorio 反例与迁移成本](../../docs/research/2026-10-14-game-wp10-client-modules.md#粒子预算补研模拟规模与透明覆盖不能互相代替)。

#### 第二次需求：新敌人、材质或更大波次后重判

**同一路径重采，不假设旧瓶颈还在。** 新敌人可能把成本从生成移到 AI／导航／绘制；新材质可能新增 shader variant／PSO／上传和原生内存；更大波次可能抬高实例峰值、粒子／音频并发和 GC，也可能让原来的池上限或 DRS 下限变成新问题。

| 二改变化 | 先重查 | 旧补丁怎么处理 |
|---|---|---|
| 新敌人 | 生成／AI／导航／动画／绘制／音频；每波峰值 | 原生成优化仍有效就保留；若瓶颈转到 GPU 或 AI，按新热点另改，不叠加旧调参 |
| 新材质／keyword | 变体覆盖、首绘 PSO、上传、原生内存、首次进房 | 原 PSO 集合不够就补采；预热内存超预算就收窄覆盖或缩材质组合 |
| 更大波次 | 实例数、粒子／音频并发、GC、峰值内存、帧间隔尾部 | 原池上限导致生成卡顿就重新定上限；原 DRS 模糊新预警就改内容或退回固定档 |
| 往返更多次 | 每轮对象／原生资源 diff、缓存是否到顶 | 原缓存无界就设上限；真正的所有者泄漏不能用扩池解决 |

验收同时含新内容首用、峰值波次、往返和旧内容回归；如果旧补丁让新瓶颈更差，撤回或缩小范围，不能因为第一版有效就保留。只有新工作边界需要时才加标记。

#### 交给 AI 的两轮实施任务

| 轮次 | 给 AI 的目标、入口与约束 | 要求返回的差量 | 人验收 |
|---|---|---|---|
| **首版：正常遭遇** | 目标：同一遭遇从采集到最小补丁。入口：现有场景／遭遇代码、引擎 Profiler／Insights、目标设备。约束：四个建议标记、不新建监控平台、先归因后补丁、一次只改一层。 | 标记位置与 diff、采集条件、线程／等待／加载／内存证据表、一句可证伪归因、最小补丁、同条件前后数据、发布构建复核方式。 | 目标机帧间隔与尖峰、首次进房等待、画面可读性、冷启动和内存峰值；人判断是否可接受。 |
| **二版：新敌人／材质／更大波次** | 在一个入口加新内容，保留首版基线与补丁。约束：复用原标记，只在新边界补；先重判再改，不把旧补丁当默认。 | 瓶颈是否转移、旧补丁保留／缩小／撤回的理由、新最小补丁或明确不改、二改前后同条件数据、旧内容回归。 | 新敌人／材质是否可读、峰值波次是否可玩、目标设备体验与内存；人决定是否保留。 |

来源（2026-10-25 核文档；PSO/DRS/呈现节奏沿 [WP10 首发帧时间补研](../../docs/research/2026-10-14-game-wp10-client-modules.md#首发帧时间补研从资源已加载到动作可见)）：
- **Unity 6000.3 Profiler/Memory**：[Profiler markers](https://docs.unity3d.com/6000.3/Documentation/Manual/profiler-markers.html) · [Frame Debugger](https://docs.unity3d.com/6000.3/Documentation/Manual/FrameDebugger.html) · [ProfilerMarker](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Unity.Profiling.ProfilerMarker.html) · [FrameTimingManager](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/FrameTimingManager.html) · [Asset Loading](https://docs.unity3d.com/6000.3/Documentation/Manual/profiler-asset-loading-module.html) · [Memory Profiler 1.1](https://docs.unity3d.com/Packages/com.unity.memoryprofiler@1.1/manual/snapshots-comparison.html)
- **UE 5.8**：[Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine) · [Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine) · [Memory Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/memory-insights-in-unreal-engine) · [Trace guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/developer-guide-to-tracing-in-unreal-engine?application_version=5.8)

### 修改界面与拾取交互

<a id="hud-production"></a>
#### 局内 HUD：先把状态、操作与结果接成一条链

**恢复提示也要进入正常布局和输入边界。** 两个独立绝对定位面板即使各自测试通过，回退时仍可能互相遮挡；优先让恢复提示与存档状态共享纵向流，长内容限制高度并可滚动。给区域加键盘焦点时，同时隔离冒泡到游戏的快捷键，但保留浏览器默认滚动；清理时移除同一监听引用，重开只删除自己的面板，不动恢复提示或旧档。MOBA 原同位置遮挡已按此修复，561 测试及非作者复核通过；Site v21 线上默认／QW 443／332 tick、真实 8px 间距、旧档重载与 Space 不误触镜头均实见。窄屏、超长滚动、无存档路径仍未完成浏览器验收。[单份结论与实现](https://github.com/dbvv1/MOBA-Like/blob/f07cc1c4af4c84b8871eb0548d078e1c0753546a/docs/side-release-acceptance.md#恢复提示与存档面板遮挡修复2026-11-03)，2026-11-03。[案例实测]

**✅ 保留已有 uGUI／UMG，用一个只读呈现层接生命、技能与选中目标；新项目的数据／布局密集界面再直接试 UI Toolkit。** 小型固定 HUD 先用明确的控件引用和更新函数，省去一套通用绑定框架；已有 Toolkit 则使用原生运行时绑定。Unity 6.3 的只读数值设 `BindingMode.ToTarget`，按钮走命令回调，不用默认双向绑定去写生命或冷却。UE 可先用事件驱动更新 UMG；5.8 的 UMG Viewmodel 仍标 Beta，已有复杂绑定需求才评估其 FieldNotify 和实例管理成本。

首版完成“受伤看见生命变化→选择目标→点技能→看到成功或不能施放的原因→重开仍可操作”。素材 ID、文本 key 与布局样式从现有目录取，AI 接控制与绑定，不重新生成整套图标。按下反馈可以先显示，伤害、消耗和冷却以玩法确认的状态为准。

| 层 | 实现起点 | 本例交付 |
|---|---|---|
| 玩法状态 | 从当前玩家／世界读取稳定对象 ID、生命与上限、技能资格／结束时刻、目标状态 | 技能能否使用由既有规则判断；HUD 不再维护第二份血量或冷却计时器 |
| 呈现数据 | 小型 `HudState` 将玩法值和素材／文本映射成条形比例、数值、技能图标、可用原因、目标摘要；名称为项目建议 | 生命比例按有效上限计算；冷却读玩法时钟，固定步示例 `max(0, readyAtTick - nowTick) / tickRate`。暂停、倍速和在线校时沿该时钟，不拿 UI 墙钟当裁决 |
| 界面组件 | 建一棵可复用的 HUD：数值与条、技能按钮及提示、选中面板；静态皮肤和变化数据分开 | 初次绑定完整呈现，随后只改变化值；冷却显示按所需显示精度更新。生命条拖尾可独立做表现动画，不能把缓动值回写规则或据此放行技能 |
| 玩家命令 | 原生按钮／键位入口交同一命令接口，带当前玩家、角色和技能／目标 ID，再由规则核资格与目标 | 按钮灰显解释当前原因，执行时仍复核；成功后的状态刷新条与冷却，拒绝则显示对应原因。同一指针交互由 UI 或世界处理，不双发命令 |
| 生命周期 | 在统一 UI 更新点绑定当前玩家／世界，注册通知后读取最新状态；解除时取消本次订阅、回调和表现任务 | 换角色或重开换绑定代次并完整刷新；迟到图标／回执只作用于匹配代次及当前对象／槽位内容。清旧界面的选中／提示／等待状态，不把清界面当撤销已提交的游戏命令 |

MOBA 的[实际血条消费者](https://github.com/dbvv1/MOBA-Like/blob/c517bef500ca601f52808390ff9483fcb4038b10/src/render/health.ts)给当前敌方 `targetId` 加两侧括号，沿原血条位置与显示资格；停止／移动、死亡和终局撤去，不把追击目标说成已在射程或命中。正常跟兵→A→S→重新 A 的原尺寸画面支持敌方英雄目标更易辨认；贴身多敌和远距小兵尚未覆盖，仍需实际密度下复看。

**绑定不是自动知道所有变化。** Toolkit 普通源默认会轮询；数据多时由适配层接 `INotifyBindablePropertyChanged`，变化字段才通知，派生数值的依赖也一起更新。初次呈现与重新启用仍要拿当前完整状态，不能只等待下一次伤害。UIDocument 重建后重新取当前视觉树、注册本次事件，停用时解注册；uGUI／UMG 同样避免每次显示都多挂一份按钮或状态回调。布局、绑定和绘制热点的定位沿下文，不用每帧重建 HUD 掩盖同步错误。

#### 二改：加入护盾，再把一个技能改成充能

**护盾单列，充能沿技能规则扩字段，不改显示层的权力。** 增加 `shield` 显示和“护盾吸收／生命下降”的独立反馈；不能把护盾混进生命比例后还沿用原“剩余生命”标签。再为指定技能提供 `charges/maxCharges` 与下一次恢复时刻：还有次数时不因下一次恢复倒计时尚未归零而禁用，其他施放资格仍由规则判断；旧单次冷却技能保留原语义。能否恢复、一次恢复几层由技能系统提供，HUD 只消费；换角色后旧技能的图标、计时和提示一起换。

**交给 AI 的接收路径是同一局的完整操作，不是多截几张静态图：**
- **全链路交互**：首版与二改均从真实按钮／键位串跑“受伤 → 选目标 → 可用／不可用技能 → 暂停恢复 → 切角色 → 结算重开”，同步核对命令次数、底层数据与实际显示。
- **旧状态与大字回归**：新增护盾／充能后，复验原有生命条、单次冷却与目标摘要，并在大字档＋长标签下确认关键信息不裁切、可操作。

来源：2026-10-25 原生绑定方向、更新通知、UIDocument 生命周期及 UE Viewmodel 状态补核见 [WP10 正常 HUD](../../docs/research/wp10-content.md#hud-normal-production)；既有框架取舍、生产案例、版本与迁移成本沿[整页 UI 比较](../../docs/research/wp10-content.md#整页选型回流ui-toolkit-新能力与迁移成本)，不刷新原证据日期。下面的远端入口、放大、换肤、动态成本与坐标规则继续适用。

**远端界面分监看、局部命令与连续编辑：先摘要／预览，细节操作才进入；移镜、选中、下令分清。** 概览误选就收窄，反复切换才扩大（[Factorio／Zero-K 依据](../../docs/research/wp10-motion.md#66)）。本地暂停设置菜单的完整实现见[菜单也是控制的一部分](#菜单也是控制的一部分)；本节保留远端入口、放大、换肤、动态 UI 和拾取，不重复设置会话。

#### 放大 UI：先保信息，再选重排或折叠

**先列不可隐藏的决策信息，用现有布局重排；仍挤占玩法视野才折叠次要面板。** 不从全局放大直接跳到藏菜单，也不为此迁框架。

| 放大后遇到的冲突 | 先选什么／何时撤回 |
|---|---|
| 只需大字，却连装饰也占满屏 | 分开文字与装饰尺度，先换行／重排列；挤掉关键状态就改布局，不偷偷缩回正文 |
| 面板可收起，但状态仍需随时知道 | 入口保容量／新事件等摘要，保已有快捷键／拖放路径；只留一个无状态图标不够 |
| 完整模态能换回视野 | 仅在可中断查询时采用；日志遮危险、教程消失或反复开关就退回半模态／常驻 |

Unity 先核已锁版本原生能力：uGUI 2.6 有最大尺寸，已核 6000.3.15f1 无此字段；多处 flex／wrap 缺口才评估 uLayout，未试用。已有可用原布局时保留回退；Agent 二改新增物品／长标签后，在同一“查看状态→连续操作→返回”任务比较普通与大字档，并核新提示和旧操作仍可达，切档／重启按项目承诺。暂停设置菜单的大字档沿用同一原则：一个 `fontScale` 作用于标签和值，值换行或下移但不消失；列表滚动、焦点环和键位摘要一起验，100%／150% 各走一遍，见[菜单模块](#菜单也是控制的一部分)。

来源：近期重排候选、Cogmind 旧案例与边界见 [WP10 放大 UI](../../docs/research/wp10-motion.md#放大-ui保信息与连续操作)。

#### 换肤后重开：规则清空不等于画面恢复

**Agent 换图／动画后，走“一局结束→重开→再次操作”：核规则、控件／缓存同步、实际画面。** 首屏截图或直接调用 reset 不代真实按钮路径；反馈要指对透明留白内的形状，不只控件矩形。

Tytarenko 2026-09 Unity 制作复盘报告二改旧图残留、胜线覆盖不足，支持保旧 UI、补同步／可见结果回归，而非迁框架。Toolkit 绑定与 UE 布局／绘制失效不同，不规定通用 reset／invalidate 顺序；数据未同步重绘仍旧。只能靠全树每帧刷新／移位遮掩就撤回优化或素材。

来源：案例与验收见 [WP10 换肤后二改](../../docs/research/wp10-content.md#换肤后二改新局恢复与反馈形状一起接收)。

#### 动态 UI 变贵：先找谁使它反复重建

**先修重复写入，再分重建／绘制热点。** 动态牵静态才拆 uGUI Canvas，代价是独立 batching；UITK 视觉移动用 translate／DynamicTransform，真重排走布局。UE 先 Invalidation，全局启用不叠局部 Box，draw-call 仍紧才 Retainer。CPU 无改善或 GPU／内存／延迟更差就退回；二改验显隐、焦点、点击。设置页的值文本和按条件显隐也按这条先修重复写入；隐藏当前焦点行前先把焦点移到相邻可见行，别用整页重建掩盖失效，见[菜单模块](#菜单也是控制的一部分)。

来源：CanvasScaler 反例与修复版见 [WP10 动态 UI](../../docs/research/wp10-content.md#83)。

#### 显示正确但拾取偏移：先核位置来自哪里

**普通按钮用原生事件，先核空间、原点、单位与相机／面板。** Toolkit position 已是 panel 坐标，localPosition 属接收元素；uGUI 用对应 RectTransform／事件相机，平面命中未必矩形内；UE Pixel／Viewport Position 用途不同。额外缩放／裁剪／重显示才映射，改窗口／小地图验中心、边缘、区外，原生仍错先查版本。

来源：[拾取契约](../../docs/research/wp10-content.md#79)。

<a id="host-grade-hud-sdf-and-motion-craft"></a>

#### 主机级游戏 UI／HUD 视觉与动效美学：消灭「网页后台灰框味」的五项硬契约

**✅ AI 生成的游戏界面之所以一眼像企业 SaaS 后台，是因为模型默认套用 `8px` 圆角实心深灰卡片、等宽网格和 `200ms` 线性淡入淡出。要做出主机大作级（如《绝地潜兵 2》《女神异闻录》《死亡空间》或《哈迪斯》）的精致 UI，必须把布局、材质、动效与音效绑成一套可量化的视听契约：**

1. **墨水覆盖率硬红线（HUD Ink Budget 低于屏幕 `12%`）**：屏幕中心 `40% × 40%` 瞄准与角色阅读禁区内严禁常驻任何非透明面板；血条、弹药与技能槽贴紧外围安全框（Title Safe `5%` 内缩）或下沉为**世界空间内嵌指示（Diegetic / Spatial HUD，如枪身余弹数字、角色脚下弧形精力环）**。
2. **有符号距离场（SDF）战术造型替代 DOM 圆角框**：游戏面板用片元着色器绘制 `45°` 战术切角（Chamfer）、`1px` 高亮内描边、受击色散脉冲与微弱斜向扫描线肌理，彻底告别平庸的纯色圆角矩形。
3. **双层延迟追赶血条（Ghost Damage Bar）**：扣血瞬间主血条（高亮实色）立即跳变以传达真实判定，底层白／琥珀色残影条停留 **`220–260ms`** 后按指数阻尼缓出曲线（`Math.exp(-dt * 11)`）平滑追上，让玩家在混战余光中也能精确读出单次受击伤血量。
4. **二阶弹簧微过冲替代线性 Tween**：面板展开、准星扩散、选中框切换统一采用前文 `1/240s` 子步辛欧拉弹簧 `f = 6.5 Hz, ζ = 0.70, r = 0.30`，在 `60–240 Hz` 下稳定产生 `3.1%–3.5%` 的瞬时弹性过冲回落，禁止死板的等速滑动。
5. **微交互视听锁相（5–12ms 瞬态 UI 拟音）**：每一次焦点移动与确认点击，必须在缩放过冲起始帧同步触发短促干净的机械微音效（高频瞬态点击音，禁播超过 `180ms` 的拖沓混响音；「未验证」：跨平台音频驱动输出延迟需在目标硬件实测）。

下面依次给出驱动 `uHpRatio / uGhostRatio / uHitPulse` 的 **CPU 侧延迟残影与脉冲复位状态机**、**SDF 战术切角片元着色器（GLSL ES 3.0）**，以及同时检验 **HUD 墨水占比、WCAG 2.1 相对亮度对比度（`>= 4.5:1`）与残影复位轨迹** 的 Python 离线门禁脚本：

```typescript
// hud_ghost_bar_controller.ts —— 250ms 驻留延迟追赶 + 受击脉冲指数复位状态机
export class HudGhostBarController {
  private hpRatio: number;
  private ghostRatio: number;
  private hitPulse = 0.0;
  private holdRemainingSec = 0.0;

  constructor(initialHpRatio = 1.0) {
    this.hpRatio = initialHpRatio;
    this.ghostRatio = initialHpRatio;
  }

  applyDamage(nextHpRatio: number): void {
    const clamped = Math.max(0.0, Math.min(1.0, nextHpRatio));
    if (clamped < this.hpRatio) {
      this.ghostRatio = Math.max(this.ghostRatio, this.hpRatio);
      this.holdRemainingSec = 0.25; // 250ms 残影高光驻留
      this.hitPulse = 1.0;
      this.hpRatio = clamped;
    } else if (clamped > this.hpRatio) {
      // 仅在回血 (clamped > hpRatio) 时上推血量；相同血量重复写入绝不打断正在驻留的残影计时
      this.hpRatio = clamped;
      if (clamped >= this.ghostRatio) {
        this.ghostRatio = clamped;
        this.holdRemainingSec = 0.0;
      }
    }
  }

  tick(dtSec: number): { uHpRatio: number; uGhostRatio: number; uHitPulse: number } {
    const dt = Math.max(0, dtSec);
    const holdConsume = Math.min(this.holdRemainingSec, dt);
    this.holdRemainingSec -= holdConsume;
    const decayDt = dt - holdConsume;
    if (decayDt > 0 && this.ghostRatio > this.hpRatio) {
      this.ghostRatio = this.hpRatio + (this.ghostRatio - this.hpRatio) * Math.exp(-decayDt * 11.0);
      if (this.ghostRatio - this.hpRatio < 0.002) this.ghostRatio = this.hpRatio;
    }
    this.hitPulse *= Math.exp(-dtSec * 12.0);
    if (this.hitPulse < 0.002) this.hitPulse = 0.0;
    return { uHpRatio: this.hpRatio, uGhostRatio: this.ghostRatio, uHitPulse: this.hitPulse };
  }
}
```

```glsl
#version 300 es
precision highp float;

in vec2 vUv;
out vec4 fragColor;

uniform vec2 uPanelSizePx;   // 面板像素宽高，如 vec2(320.0, 28.0)
uniform float uHpRatio;      // 当前真实生命比例 [0.0, 1.0]
uniform float uGhostRatio;   // 延迟 250ms 追赶的残影比例 [uHpRatio, 1.0]
uniform float uHitPulse;     // 受击瞬时脉冲 [0.0, 1.0]，按指数衰减
uniform float uQaFlatPass;   // 离线对比度 QA 模式 (>0.5 时关闭 AA 过渡带与扫描底纹，输出纯平色分区)

// 45 度对称双对角战术切角矩形 SDF（同时切去 p.x+p.y 与 -(p.x+p.y) 两个相对对角）
float sdChamferBox(vec2 p, vec2 b, float chamfer) {
    vec2 d = abs(p) - b;
    float rectDist = length(max(d, 0.0)) + min(max(d.x, d.y), 0.0);
    float cut = (abs(p.x + p.y) - (b.x + b.y - chamfer)) * 0.70710678;
    return max(rectDist, cut);
}

void main() {
    bool flatQa = uQaFlatPass > 0.5;
    vec2 halfSize = uPanelSizePx * 0.5;
    vec2 p = (vUv - 0.5) * uPanelSizePx;
    float d = sdChamferBox(p, halfSize - 2.0, 10.0);

    // 外轮廓与战术内描边（d in [-3.0, -2.2) 恒为深色隔离沟槽，保证描边与内芯填充不直接粘连）
    float outerMask = flatQa ? (d <= 0.0 ? 1.0 : 0.0) : (1.0 - smoothstep(-0.8, 0.8, d));
    if (outerMask <= 0.001) discard;
    float borderMask = flatQa ? (d >= -2.2 ? 1.0 : 0.0) : (smoothstep(-2.4, -1.0, d) * outerMask);

    // 深冷灰底板（sRGB 约 (13,20,31)，线性亮度 ~0.0068，与全部亮前景形成 >= 5.5:1 WCAG 对比度）
    float scan = flatQa ? 1.0 : (0.94 + 0.06 * sin((p.x * 0.35 + p.y) * 1.4));
    vec3 col = vec3(0.05, 0.08, 0.12) * scan;
    float alpha = (flatQa ? 0.88 : 0.72) * outerMask;

    // 真实血条与残影条之间保留 2px 深色底板切槽 sepUv，既强化掉血段可读性，又杜绝双亮色块零间隔贴合导致边界对比度跌破 4.5:1
    float fillX = vUv.x;
    float sepUv = 2.0 / max(uPanelSizePx.x, 1.0);
    if (fillX >= uHpRatio + sepUv && fillX <= uGhostRatio && d < -3.0) {
        col = vec3(0.98, 0.82, 0.42) * scan;
        alpha = max(alpha, 0.92);
    }
    if (fillX <= uHpRatio && d < -3.0) {
        vec3 hpCol = mix(vec3(0.96, 0.34, 0.34), vec3(0.18, 0.90, 0.70), smoothstep(0.2, 0.45, uHpRatio));
        float tipGlow = flatQa ? 0.0 : (0.18 * smoothstep(uHpRatio - 0.015, uHpRatio, fillX));
        col = clamp(hpCol * scan + vec3(tipGlow), 0.0, 1.0);
        alpha = max(alpha, 0.95);
    }

    // 战术亮钢青描边 -> 受击亮珊瑚橙脉冲（在 flatQa 下整条描边不掺底色，保持对底板 >= 8.5:1 对比度）
    vec3 rimCol = mix(vec3(0.56, 0.78, 0.94), vec3(1.0, 0.58, 0.48), uHitPulse);
    col = mix(col, rimCol, flatQa ? borderMask : (borderMask * (0.82 + 0.18 * uHitPulse)));
    alpha = max(alpha, borderMask * 0.92);
    fragColor = vec4(col, alpha);
}
```

```python
#!/usr/bin/env python3
"""audit_hud_ink_and_contrast.py —— 离线审计游戏 HUD 墨水占比、中心禁区、相邻异色边界 WCAG 对比度与残影复位门禁。"""
import json
import math
from pathlib import Path
import sys
from PIL import Image


def _srgb_to_lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _as_bounded_float(v: object, lo: float, hi: float) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, int) and (v < -10**9 or v > 10**9):
        return None
    fv = float(v)
    return fv if (math.isfinite(fv) and lo <= fv <= hi) else None


def audit_hud_overlay(
    rgba_path: str,
    trace_json_path: str | None = None,
    require_trace: bool = False,
    max_total_ink: float = 0.12,
    max_center_ink: float = 0.015,
    min_wcag_contrast: float = 4.5,
) -> dict:
    img = Image.open(rgba_path).convert("RGBA")
    w, h = img.size
    px = img.load()
    total_opaque = 0
    center_opaque = 0
    opaque_count = 0
    luma_grid: list[list[float | None]] = [[None] * w for _ in range(h)]
    cx0, cx1 = int(w * 0.30), int(w * 0.70)
    cy0, cy1 = int(h * 0.30), int(h * 0.70)
    center_area = max(1, (cx1 - cx0) * (cy1 - cy0))

    for y in range(h):
        in_cy = cy0 <= y < cy1
        row_luma = luma_grid[y]
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 32:
                total_opaque += 1
                if in_cy and (cx0 <= x < cx1):
                    center_opaque += 1
                if a >= 160:
                    opaque_count += 1
                    row_luma[x] = 0.2126 * _srgb_to_lin(r) + 0.7152 * _srgb_to_lin(g) + 0.0722 * _srgb_to_lin(b)

    total_ratio = total_opaque / max(1, w * h)
    center_ratio = center_opaque / center_area
    issues: list[str] = []
    if total_ratio > max_total_ink:
        issues.append(f"HUD 总遮挡墨水比 {total_ratio:.3f} 超过 12% 上限，界面过于臃肿")
    if center_ratio > max_center_ink:
        issues.append(f"屏幕中央 40% 交战阅读区遮挡比 {center_ratio:.3f} 超过 1.5% 红线")

    # 针对关闭抗锯齿与底纹扫描线 (flat-color QA pass) 的 HUD 渲染图，检查全部异色相邻不透明像素对 ((r1,g1,b1)!=(r2,g2,b2)，零差值豁免)
    edge_contrasts: list[float] = []
    if opaque_count < 20:
        issues.append(f"HUD 高不透明像素不足 ({opaque_count} < 20)，无法证明前景/底板可读对比度")
    else:
        for y in range(h):
            for x in range(w):
                y1 = luma_grid[y][x]
                if y1 is None:
                    continue
                r1, g1, b1, _ = px[x, y]
                for nx, ny in ((x + 1, y), (x, y + 1)):
                    if nx < w and ny < h:
                        y2 = luma_grid[ny][nx]
                        if y2 is None:
                            continue
                        r2, g2, b2, _ = px[nx, ny]
                        if (r1, g1, b1) != (r2, g2, b2):
                            hi, lo = (y1, y2) if y1 >= y2 else (y2, y1)
                            edge_contrasts.append((hi + 0.05) / (lo + 0.05))
        if not edge_contrasts:
            issues.append("未检测到前景控件与相邻底板的颜色边界")

    edge_contrasts.sort()
    contrast_p25 = edge_contrasts[len(edge_contrasts) // 4] if edge_contrasts else 0.0
    contrast_min = edge_contrasts[0] if edge_contrasts else 0.0
    if edge_contrasts and (contrast_p25 < min_wcag_contrast or contrast_min < min_wcag_contrast):
        issues.append(
            f"HUD 紧邻异色边界 WCAG 对比度不足 (min={contrast_min:.2f}:1, p25={contrast_p25:.2f}:1 < {min_wcag_contrast}:1)"
        )

    trace_checked = False
    if trace_json_path is None:
        if require_trace:
            issues.append("未提供 HUD 动态受击残影序列 (--require-trace)")
    else:
        trace_checked = True
        raw_trace = json.loads(Path(trace_json_path).read_text(encoding="utf-8"))
        raw_dt = raw_trace.get("dtSec", 1 / 60) if isinstance(raw_trace, dict) else 1 / 60
        dt_val = _as_bounded_float(raw_dt, 1e-4, 0.05)
        frames = raw_trace.get("frames", []) if isinstance(raw_trace, dict) else raw_trace
        if dt_val is None:
            issues.append(f"采样步长 dtSec 非法（须为满足 1e-4 <= dtSec <= 0.05s 的有限数值以安全覆盖 200ms 驻留窗）")
        else:
            dt_sec = dt_val
            # 采样点 k 对应时刻 t = k * dt_sec；必须完整覆盖至 ceil(0.20 / dt_sec) >= 200ms 仍处于驻留平台
            hold_end_idx = math.ceil(0.20 / dt_sec)
            if not isinstance(frames, list) or len(frames) < hold_end_idx + 4:
                issues.append(f"HUD 动态轨迹帧数不足 (需 >= {hold_end_idx + 4} 帧以覆盖 >=200ms 驻留及追赶收敛)")
            elif not all(
                isinstance(f, dict)
                and all(_as_bounded_float(f.get(k), 0.0, 1.0) is not None for k in ("uHpRatio", "uGhostRatio", "uHitPulse"))
                for f in frames
            ):
                issues.append("HUD 动态轨迹包含缺失字段、超大/非有限/布尔值或超出 [0.0, 1.0] 规范区间的 uniform 值")
            else:
                g0 = float(frames[0]["uGhostRatio"])
                hp0 = float(frames[0]["uHpRatio"])
                delta = g0 - hp0
                if delta <= 0.02:
                    issues.append("受击首帧残影差值过小 (uGhostRatio - uHpRatio <= 0.02)，不足以检验追赶过程")
                else:
                    if any(abs(float(f["uHpRatio"]) - hp0) > 1e-4 for f in frames):
                        issues.append("单次受击收敛测试序列中 uHpRatio 发生漂移，无法验证向该次受击目标血量的真实收敛")
                    if float(frames[0]["uHitPulse"]) < 0.5:
                        issues.append("受击首帧未触发受击高光脉冲 (需满足首帧 uHitPulse >= 0.5)")
                    if any(float(f["uGhostRatio"]) < hp0 for f in frames):
                        issues.append("残影比例跌破目标血量下界 (全程须满足 uGhostRatio >= hp0)")
                    hold_tol = min(0.005, 0.05 * delta)
                    if any(
                        float(frames[i]["uGhostRatio"]) < g0 - hold_tol
                        or float(frames[i]["uGhostRatio"]) > g0
                        for i in range(hold_end_idx + 1)
                    ):
                        issues.append(
                            f"残影在 t={hold_end_idx * dt_sec * 1000:.0f}ms 驻留窗内偏离初始平台 (须保持在 [g0-{hold_tol:.4f}, g0])"
                        )
                    running_min = g0
                    monotone_ok = True
                    for f in frames[1:]:
                        gv = float(f["uGhostRatio"])
                        if gv > running_min:
                            monotone_ok = False
                            break
                        running_min = gv
                    # 按相对差值比例 (0.08..0.92)*delta 采样归一化过渡进度，兼容小伤血量 (如 delta=0.025, dt=0.05s) 的指数追赶轨迹
                    mid_steps = {
                        round((float(f["uGhostRatio"]) - hp0) / delta, 3)
                        for f in frames[hold_end_idx + 1 :]
                        if 0.08 * delta < (float(f["uGhostRatio"]) - hp0) < 0.92 * delta
                    }
                    if not monotone_ok or len(mid_steps) < 2:
                        issues.append("残影追赶阶段出现反向跳变或缺少至少 2 个平滑过渡中间采样点")
                    pulse_monotone = all(
                        float(frames[i]["uHitPulse"]) <= float(frames[i - 1]["uHitPulse"])
                        for i in range(1, len(frames))
                    )
                    if not pulse_monotone:
                        issues.append("单次受击收敛测试序列中 uHitPulse 出现反向回升")
                    last = frames[-1]
                    conv_tol = min(0.01, 0.08 * delta)
                    if not (0.0 <= float(last["uGhostRatio"]) - hp0 <= conv_tol) or float(last["uHitPulse"]) > 0.01:
                        issues.append("HUD 序列末帧未在 [hp0, hp0+conv_tol] 内收敛或未完成受击脉冲复位")

    return {
        "file": rgba_path,
        "resolution": [w, h],
        "total_ink_ratio": round(total_ratio, 4),
        "center_reticle_zone_ratio": round(center_ratio, 4),
        "local_wcag_p25_contrast": round(contrast_p25, 2),
        "trace_checked": trace_checked,
        "passed": not issues,
        "issues": issues,
    }


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--require-trace"]
    req_trace = "--require-trace" in sys.argv[1:]
    if not args:
        print("Usage: python3 audit_hud_ink_and_contrast.py [--require-trace] <hud_rgba.png> [hud_trace.json]", file=sys.stderr)
        sys.exit(2)
    report = audit_hud_overlay(args[0], args[1] if len(args) > 1 else None, require_trace=req_trace)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["passed"] else 1)
```

### 增加语言与推进对白

**AI 译文是候选，追加内容重新验。** 小项目文本表，反复多语言增量再比 TMS；只改说话人／玩法条件也需回审。未验新文可延期、明确回退或缩语言，不继承旧验收。

**首版用一个作者源串起菜单、数量提示和两位说话人的短对白；导出的运行表是产物，不是唯一作者源。** 菜单键与对白 lineID 各用各的稳定身份：菜单用可读 key，对白用脚本里的 `#line:` 标签；标签后缀只是脚本写法，运行 ID 是带 `line:` 前缀的完整 key（`#line:hangar_02_010` → `line:hangar_02_010`），文本表、资产表和 sidecar 都用完整 ID，Provider 直接用 `line.ID` 不补前缀；只在运行层按当前 locale 汇合。

| 层 | 所有者 | 最小做法 | 不能做什么 |
|---|---|---|---|
| 作者源 | 内容作者 | `content/ui.yaml` 或 CSV：key、原文、类型化参数 schema、语境、布局上限；`content/dialogue/*.yarn`：说话人、`#line:`、可选语音引用 | 不把导出的运行表当唯一源；不在译文里写参数类型 |
| 翻译输入 | 译者／审校 | 按 key／lineID 的待译表：原文、语境、说话人、参数说明、长度；译文与状态分列 | 不改 key／lineID 来“修”译文；不拿原文占位 |
| 运行表 | 导入脚本 | Unity String Table Collection（每 locale 一张）、UE String Table、Yarn 文本／资产表 | 运行表不反向成为作者源；二进制表不手工合并 |
| 运行绑定 | 项目代码 | `LocalizedString`／`FText::FromStringTable`／Yarn LineProvider；参数在调用时填 | 不从译文反推参数；不把格式化结果当事实存档 |
| 保存 | 存档／日志 | 消息 ID＋类型化参数＋当时值；当前语言显示另行重译 | 不只存渲染后的字符串 |

实施顺序：先写作者源与待译表，再导出到原生表并接运行绑定，最后接显示、推进、切语言和二改队列；不要先做自建平台。

**正常接收先看玩家能否读懂并操作。** 菜单按当前语言显示；HUD 显示“还需要 2 支箭（已有 1/3）”；对白显示说话人和字幕，有语音就播，没有就按字幕阅读；第一次按键补全文字，第二次推进；设置里切语言后，菜单和数量提示立即更新，对白按本节后面的切语言策略处理。不要求双语并排。

项目已用 ink 或 Yarn 就保留现有栈；下面的 Yarn 接线只示范 lineID 与语音表如何被真实消费者找到，不要求迁后端。语音制作、响度与许可沿用 [assets/audio](assets/audio.md)／WP6；对白触发的玩法事实与命令沿 [05](05-gameplay-architecture.md)，本节不改这些模块。AI 可整理语境、产候选译文、查参数与占位符一致性并写最小绑定；人审意思、口吻、文化语境与读听，格式检查不代译义验收。

#### 云端采用：先把作者源、译文和说话人交给真实消费者

**已有 Yarn Project 先用官方 Export Strings and Metadata／Update Existing Strings Files；已有 Unity Localization 集合保原导入。** 官方 CSV 已有行 ID、上下文和变化检查，原文修改会标 `NEEDS UPDATE`，不必先建自己的翻译平台。人物／语境在外部数据里改变时，项目仍要补上对应审校影响。

[可运行作者到消费者链](../../experiments/yarn-localization-production/README.md)使用官方 YarnSpinner.Compiler／YarnSpinner 3.2.2：`CompilationJob → Compiler.Compile` 取得真实行表与程序，`Dialogue.SetProgram/SetNode/Continue` 派发真实 `line.ID` 和替换值，原生 `LineParser.ExpandSubstitutions` 填译文；同一行再按导出的 sidecar 接人物显示名。云端已跑中文／英文六句，不是遍历表假装执行；无需启动 Unity 就能先发现丢 ID、漏参数与人物绑定断裂。

**二改只送有影响的行复审，再让运行消费者读新值。** 实验把 020 的零件改保险丝，040 的句子不变但改说话人，050 只改语境，另增 070；待审恰为这四行，010／030／060 继续有效。旧译表先被拒，第二版固定译表进真实 VM 后输出 `We need 2 fuses to open the hatch.`，040 显示 `Navigator: Too late.`。这比“两个 JSON 格式正确”多验证了实际身份、变量与人物消费者。

**选项翻译、隐藏和排序只改展示，选择交回原 `Option.ID`。** Unity 保官方 OptionsPresenter／OptionItem；自定义消费者按 `Option.Line.ID` 查译文，提交时在本组选项中核 ID 与 `IsAvailable`，不用过滤后的按钮下标代替。原实验已复现“隐藏不可用的第 0 项后，首按钮显示楼梯却误入舱门”，保原 ID 后才进入楼梯分支；双语重排、拒绝不可用项及无可用项的明确继续政策见[实际选项消费者](../../experiments/yarn-localization-production/README.md#choice-identity)（2026-10-27）。选项 ID 只属本组，不作跨会话存档身份。Unity 异步 UI 的[交接边界](../../experiments/yarn-localization-production/README.md#async-choice-handoff)另按 Runner：Presenter 只返回本组对象／null，并响应取消；Runner 等全部返回才提交，不能让多个消费者分别驱动 VM。固定源码已核，Unity 运行仍未验。

实验 JSON／作者快照签名只用于这个预检，**不是可直接导入 Unity 的表，也不是语言质量评分**。译文 fixture 的签名是合成约定；不能让 AI 自动重算签名就宣称审过。正式项目仍用原生导入器进入下文 Runner／Provider／Presenter；行外剧情、变量语义、字体、字幕布局、语音与推进另验，不能拿终端行替代。这里运行的是核心 NuGet 3.2.2，下面 Unity 插件 3.2.8 的接线仍是固定源码研究。

来源与范围：[实际调用点、二改与社区对照](../../docs/research/wp10-content.md#yarn-compiler-vm-localization)（2026-10-26 核实）。

<a id="unity-localization-version-choice"></a>
#### Unity 语言菜单：保现有 1.5，6.7 Beta 才接内置新路线

**✅ 已有 Unity 6.3＋Localization 1.5.13 保原表、绑定与 Yarn 接线；👀 已经评估 6.7 Beta 的项目，再试内置 Localization Runtime。** 不为省一个语言下拉框升级引擎。两条路线都能让作者改译文、运行菜单随语言刷新，但新模块不是把旧包版本号改成 2.0：命名空间、表和加载接口已有变化，第三方 Provider 的兼容性须单独验证。

| 你正在做的项目 | 正常接入起点 | 不要混用 |
|---|---|---|
| 已有 6.3／1.5.13 | 原 String／Asset Table＋`UnityEngine.Localization`；UI Builder 给 text 绑定 LocalizedString，动态字段沿现成 SetBinding／StringChanged。完整界面可参照官方 Dragon Crashers 的 Settings 语言选择与动态选项 | 保已核 Yarn 3.2.8 接线；不据新模块同名类型声称 Provider 已兼容 |
| 已在 6.7 Beta 评估新模块 | Project Settings → Localization 创建设置、添加 enabled locales；建 Resource Table Collection，在 Resource Tables 为 key 填各语言值；UI Builder 绑定 LocalizedString。内置类型在 `Unity.Localization` | 这是内置 Runtime 的版本分流，不是在旧工程里复制新 UXML 后补几个 using |
| 6.7 只需随包的文本／资产 | 先用 Direct references；确需 Addressables 或 CSV／XLIFF 导入导出，再按该版本官方文档接 2.0 包 | 内置不等于所有作者导入工具都不需包；不要为小菜单先搭远程内容系统 |

**先用现成语言控件，再接项目的保存政策。** 6.7 UI Builder 的 `LanguageDropdown`／`LanguageRadioButtonGroup`（`Unity.Localization.UI`）会列出 enabled locales、写入 SelectedLocale，并跟随其他界面的语言变化。沿官方语言菜单示例放进现有面板即可，不另写“遍历语言→回调→刷新所有标签”的框架。原菜单外观和焦点顺序仍由项目配置；控件存在不证明长译文能放下。

想让下次启动保留选择，在 startup selectors 中把 `PlayerPrefLocaleSelector` 放在 System Locale Selector 前；若项目保留命令行测试覆盖，明确它与保存偏好的优先级。没有可用保存选择才交给下一 selector；不是每次启动先强设系统语言再改回来。偏好来自异步存档时，先加载偏好，再按官方 defer initialization／`InitializeAsync` 接入。不要将文档中名为 SaveFileLocaleSelector 的示例误认成已实现文件存储：其当前代码仍调用 PlayerPrefs，真正存档适配归项目。

**一次正常接收要看见并能操作。** 作者改一个菜单条目与带数量参数的提示，运行时从入口切语言，确认绑定取到新值、字体和断行可读、当前焦点仍可到达返回按钮；退出再开验证偏好。二改加长译文／放大字号后，先调整现有布局的换行、伸缩或滚动，不逐语言硬编码坐标；再加一种 locale，检查菜单自动出现新项且旧语言和当前游戏状态未丢。UI Builder 预览、Play 和目标包分别接收，字体／RTL／编辑的既有验收继续适用。

AI 可沿锁定版本的官方示例接表、控件和绑定，列出需要重排的界面；人决定语言质量、字号和溢出时保留什么信息。让 AI 同时给旧／新两套 namespace 的“兼容代码”，或只验译文值而没有实际界面，均不算完成。

来源与范围：[官方手册、固定 6.7.0b6 实现和完整社区回复](../../docs/research/wp10-content.md#unity-localization-version-choice)，2026-10-26。6.7 仍为 Beta，不替代上述稳定工程默认。

#### 首版：少量菜单、数量提示和两位说话人

**先做 2 个菜单键、2 个数量提示状态、2 位说话人的 6 句对白，其中 3 句有配音、3 句只有字幕。** 这是完整链路的最小切片，不把“表能导入”当验收。

**按需展开示例。** 以下 YAML、sidecar 和组件说明作者字段与运行绑定怎样接上，不替代前面的官方导出／更新入口。作者源只写一遍，翻译输入按身份对齐。首版语言对用 `zh-Hans` 原文和 `en` 译文；加第三种语言只加 locale 列和对应资产，不改 key／lineID。

```yaml
# content/ui.yaml — 作者源；导出的 String Table 是产物
- key: ui.menu.inventory
  source: 背包
  params: {}
  context: 主菜单；按钮宽 320，最多一行
- key: ui.menu.settings
  source: 设置
  params: {}
  context: 主菜单；与暂停菜单同名
- key: ui.hud.arrows_needed
  source: "还需要 {need} 支箭（已有 {have}/{target}）"
  params: { need: int, have: int, target: int }
  context: "HUD；目标随难度；need = max(0, target - have)；need=0 改用 ui.hud.arrows_ready"
- key: ui.hud.arrows_ready
  source: "箭够了（{have}/{target}）"
  params: { have: int, target: int }
  context: HUD；need=0
```

```yarn
title: hangar_02
---
Navigator: 舱门卡住了。 #line:hangar_02_010
Mechanic: 让我看看。 #line:hangar_02_020
Navigator: 别碰那根线。 #line:hangar_02_030
Mechanic: 已经太晚了。 #line:hangar_02_040
Navigator: 先切断电源。 #line:hangar_02_050
Mechanic: 你来切。 #line:hangar_02_060
===
```

脚本 `#line:hangar_02_010` 编译后的运行 ID 是 `line:hangar_02_010`；`hangar_02_010` 只是标签后缀，不是任何表的 API key。文本表、资产表、sidecar 都用完整 `line:` ID；Provider 把 `line.ID` 直接当 entry key，不会补前缀；clip 文件仍可命名 `vo/hangar_02_010_en`，路径不是表 key。`line:hangar_02_010`、`_020`、`_050` 配 `en` 语音；`line:hangar_02_030`、`_040`、`_060` 首版无语音。对白文本与语音分别按完整 ID 查表，不靠音频文件名猜。

**编译表保留 `Navigator:`／`Mechanic:` 前缀；只有项目导出或译文主动只留句子时，才需要显式承接人物信息。** 原生译文保留角色前缀／标记也可沿默认姓名解析，不是所有 Yarn 项目都需要 sidecar。默认 `LinePresenter` 的 `line.CharacterName` 来自本地化文本里的 `character` 标记（如 `[character name="Navigator"]` 或 `Navigator:` 前缀）；译文表只写句子时它为空，姓名／头像会丢。本例选 sidecar：导出时把 speaker 写成 sidecar 行，项目 `SpeakerPresenter` 按完整 `line.TextID` 查 `speaker`，再绑定本地化显示名、头像和颜色；不靠作者表有 speaker 就假定 Runner 消费到了。

| 表示 | 例子 | 谁消费 |
|---|---|---|
| 脚本标签后缀 | `#line:hangar_02_010` 的后缀 `hangar_02_010` | 只用于作者源／导出识别 |
| 运行 lineID＝文本／资产表 key＝sidecar key | `line:hangar_02_010` | Provider 的 `line.ID`、String／Asset Table、sidecar |
| 稳定 speaker ID | `navigator`／`mechanic` | sidecar → `SpeakerPresenter` 绑本地化名／头像／颜色 |
| 本地化显示名 | UI 表 `character.navigator.name`：`领航员`／`Navigator` | `SpeakerPresenter` 按当前 locale 取 |
| clip 路径 | `vo/hangar_02_010_en` | Asset Table 的资产引用；不是 API key |

```yaml
# content/dialogue/sidecar.yaml — 项目建议；按完整运行 lineID 索引
- lineID: line:hangar_02_010
  speaker: navigator
  context: 舱门故障；Navigator 先开口
  voice_take: vo/hangar_02_010_en
- lineID: line:hangar_02_020
  speaker: mechanic
  context: Mechanic 上前检查舱门
  voice_take: vo/hangar_02_020_en
- lineID: line:hangar_02_030
  speaker: navigator
  context: 阻止 Mechanic 碰线
  voice_take: null
- lineID: line:hangar_02_040
  speaker: mechanic
  context: 已碰到电线后的回应
  voice_take: null
- lineID: line:hangar_02_050
  speaker: navigator
  context: 要求先切断电源
  voice_take: vo/hangar_02_050_en
- lineID: line:hangar_02_060
  speaker: mechanic
  context: 请对方执行断电
  voice_take: null
```

```csharp
// 项目组件；sidecar 导出为六个 LineSpeaker，Inspector 配两个 SpeakerBinding。
using System;
using System.Collections.Generic;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.Localization;
using UnityEngine.UI;
using Yarn.Unity;

public class SpeakerPresenter : DialoguePresenterBase
{
    [Serializable] public struct LineSpeaker { public string lineID, speaker; }
    [Serializable] public struct SpeakerBinding {
        public string speaker;
        public Sprite avatar;
        public Color color;
    }
    [SerializeField] LineSpeaker[] lines;
    [SerializeField] SpeakerBinding[] speakers;
    [SerializeField] TMP_Text nameLabel;
    [SerializeField] Image portrait;
    Dictionary<string, string> speakerByLine;
    Dictionary<string, SpeakerBinding> bindingBySpeaker;

    void Awake()
    {
        speakerByLine = lines.ToDictionary(x => x.lineID, x => x.speaker);
        bindingBySpeaker = speakers.ToDictionary(x => x.speaker);
        HideSpeaker();
    }
    void HideSpeaker()
    {
        nameLabel.text = "";
        nameLabel.gameObject.SetActive(false);
        portrait.sprite = null;
        portrait.gameObject.SetActive(false);
    }
    public override YarnTask OnDialogueStartedAsync()
    {
        HideSpeaker();
        return YarnTask.CompletedTask;
    }
    public override YarnTask RunLineAsync(LocalizedLine line, LineCancellationToken token)
    {
        var speaker = speakerByLine[line.TextID]; // 完整运行 ID，如 line:hangar_02_010
        var binding = bindingBySpeaker[speaker];
        nameLabel.text = new LocalizedString("UI", "character." + speaker + ".name").GetLocalizedString();
        portrait.sprite = binding.avatar;
        portrait.color = binding.color;
        nameLabel.gameObject.SetActive(true);
        portrait.gameObject.SetActive(true);
        return YarnTask.CompletedTask;
    }
    public override YarnTask OnDialogueCompleteAsync()
    {
        HideSpeaker();
        return YarnTask.CompletedTask;
    }
}
```

启动对白前导出上述六行映射，给 `speakers` 填 `navigator`／`mechanic` 的头像和颜色，在 UI 表补齐 `character.navigator.name` 与 `character.mechanic.name` 的两语言显示名，并接上姓名／头像控件；`Awake` 先建索引再进入 Runner。此组件展示项目接线，不是本轮已编译的游戏样例；新增行也须进入映射。选择同步取名的首版先预载 UI 表，WebGL 改用下文“原生表与绑定”的异步读取路径。

LinePresenter 配 `characterNameText = null`、`showCharacterNameInLine = false`，只用 `TextWithoutCharacterName` 显示字幕，避免与 sidecar 名重复；`line.CharacterName` 不是稳定 speaker ID。

语音引用（可选，按完整 lineID＋locale）：

| 运行 lineID（表 key） | `en` 语音资产 |
|---|---|
| `line:hangar_02_010` | `vo/hangar_02_010_en` |
| `line:hangar_02_020` | `vo/hangar_02_020_en` |
| `line:hangar_02_050` | `vo/hangar_02_050_en` |
| `line:hangar_02_030`／`line:hangar_02_040`／`line:hangar_02_060` | 无；只走字幕 |

翻译输入示例（`en`，节选）：

| 身份（完整运行 ID／菜单 key） | 原文 | 译文 | 状态 |
|---|---|---|---|
| `ui.menu.inventory` | 背包 | Inventory | approved |
| `ui.hud.arrows_needed` | 还需要 {need} 支箭（已有 {have}/{target}） | Need {need:plural:{} more arrow\|{} more arrows} ({have}/{target}) | approved |
| `ui.hud.arrows_ready` | 箭够了（{have}/{target}） | Arrows ready ({have}/{target}) | approved |
| `line:hangar_02_010` | 舱门卡住了。 | The hatch is stuck. | approved |
| `line:hangar_02_030` | 别碰那根线。 | Don't touch that cable. | approved |

- **译文列与字段切分**：译文 `text` 只写台词正文（Yarn base 列若含 `Navigator:` 前缀由 `LinePresenter` 经 `TextWithoutCharacterName` 剥离，说话人 ID 统一走独立 sidecar）。待译表至少保留 `id / locale / text / status / source_hash / context_hash / voice_take`，运行表可裁去后三列审校元数据。
- **占位符绑定一致**：作者源、待译表与运行表统一保留 `{need}` 等命名占位符；Unity 侧将同名字典／对象放入 `Arguments` 交 Smart Format 解析（若导出时转为 `{0}/{1}` 位置参数，代码绑定须同步切换）。

- **复数与完成态分工**：`need=0` 等业务状态分支留在代码侧选择独立 key（如 `ui.hud.arrows_ready`），译文表只处理目标语言单复数变化；`need / have / target` 在句中保持明确语义顺序，禁止在代码里拼接半截数字字符串。
- **Unity 与 UE 复数语法勿混写**：Unity Smart String 用竖线分隔（如 `{need:plural:more arrow|more arrows}`），UE `FText::Format` 用逗号分隔（`{need}|plural(one=more arrow,other=more arrows)`），跨引擎导出时必须按宿主语法转换。

#### 原生表与绑定：条目身份和真实消费者

**Unity 项目用 String Table Collection＋LocalizedString；UE 用 String Table＋FText；Yarn 用 lineID 同时查文本表和可选语音表。** 三者都按稳定身份查当前 locale，不把显示文本当身份。

| 消费者 | 锁定版本与条目身份 | 导入／绑定 | 会改变做法的限制 |
|---|---|---|---|
| Unity 菜单／HUD | Unity 6000.3.15f1＋Localization 1.5.13；String Table Collection 的 Shared Table Data 存 key 名与 Id，每 locale 一张表 | CSV 含 `Key`、`Id` 和各 locale 列；`CSV(Merge)` 只更新 CSV 中出现的项；新 key 的 Id 留空或 0；改 key 名要带 Id；运行时 `LocalizedString(table, entry)`，`GetLocalizedString()`／`GetLocalizedStringAsync()`，`StringChanged` 刷新 | 表可能异步加载；`GetLocalizedString()` 会等待，其 `WaitForCompletion` 在 WebGL 不受支持；Smart String 字面量进字符集、占位符不进；`Arguments` 不序列化 |
| UE 菜单／HUD | UE 5.8；String Table 条目＝表 ID＋key；CSV 必须 `Key`、`SourceString`，其余列作 metadata | `FText::FromStringTable(tableId, key)` 或 `LOCTABLE`；`FText::Format` 填参数，`\|plural(one=...,other=...)`、`\|ordinal(...)`、`\|gender(...)`（括号内逗号分隔）；`FTextFormat` 随 culture 重编译 | CSV 不自动打包，需加入 Additional Non-Asset Directories to Package；String Table 资产是二进制，冲突不能合并，按表拆小；`FText`→`FString` 丢 history；多语言译文走 UE localization 流程，不套 Unity 的 locale 列 |
| Yarn 对白 | Yarn Spinner Unity v3.2.8（`bfc5b6a2…`，MIT）；脚本写 `#line:hangar_02_010`，运行 ID／表 key 是 `line:hangar_02_010`；全项目唯一 | `UnityLocalisedLineProvider` 直接用 `line.ID` 作为 String Table 的 entry key，另用同一 ID 查 Asset Table；文本表和语音表分开配置；`BuiltinLocalisedLineProvider` 也按 lineID 查文本／资产 | 重复 lineID 报错；缺文本返回错误行；缺资产可能为 `null`，也可能被 `UseFallback` 取到别语言资产；lineID 存脚本正文，删行或改标签会换身份；语音是“某语言的该行资产”，不是全局文件名约定 |

Yarn 的 `UnityLocalisedLineProvider` 本身就是 Unity Localization 的真实消费者：它按配置的 `LocalizedStringTable`／`LocalizedAssetTable` 查 lineID；菜单的 `LocalizedString` 与它不必共用集合。

**菜单 key 与对白 lineID 不强制合一。** 菜单 key 由界面作者维护，跨屏幕复用；lineID 由叙事源生成、逐行存在。合表只在确实共享术语和审校时做；否则分成 `UI` 与 `Dialogue` 两个集合，差异更容易审。审校视图可以合在一张待译表，运行表仍按 UI／Dialogue 分开；两者可以指向同一术语表，但不互相改身份。维护成本主要在 key／lineID 改名、二进制表冲突和逐语言审校，不在“能不能导入”；Unity 包与 UE 引擎按各自项目许可，Yarn 固定提交为 MIT，字体与配音许可另核。

**四个所有者不要越界。** 作者源定义原文、参数类型、语境和语音引用；导出表只装身份与各语言文本；运行绑定在调用时接收类型化参数；存档保存消息 ID、参数和当时值。译文只提供目标语言措辞，不能反推参数类型、默认值或玩法事实。承诺可重译的历史消息按保存的 ID＋参数用当前语言重译，当时数值不变；玩家原文不套此政策。这条沿用 WP10 的旧报告契约（见本节末来源）。

菜单／HUD 的最小绑定（伪代码，API 名按上文真实接口）：

```csharp
// Unity：菜单／HUD；need/have/target 来自游戏状态，不从译文解析
var s = new LocalizedString("UI", "ui.hud.arrows_needed");
s.Arguments = new object[] {
    new Dictionary<string, object> { ["need"] = need, ["have"] = have, ["target"] = target }
};
label.text = s.GetLocalizedString();
```

**首版 Yarn 正常接线（组件配置，不是直接调 Provider 冒充 Runner）。**

| 位置 | 配置 | 真实字段／入口 |
|---|---|---|
| YarnProject | Base Language `zh-Hans`；启用 Use Unity Localisation System；String Table Collection 指定 `Dialogue`，Apply 导入行 | 官方导入步骤；base 语言列由 Yarn 管理，不手改 |
| DialogueRunner | Yarn Project 指 `HangarProject`；Line Provider 槽放 `UnityLocalisedLineProvider`（只 AddComponent 不填槽，运行时会退到 Builtin） | 源码 `yarnProject`／`lineProvider` 是序列化字段，公开 getter；`SetProject` 可设项目 |
| UnityLocalisedLineProvider | Strings Table `Dialogue`；Asset Table `DialogueAssets`；文本和资产都按完整 `line.ID` 查 | 源码字段 `stringsTable`／`assetTable` |
| Presenters | `LinePresenter`、项目 `SpeakerPresenter`、`VoiceOverPresenter` 放进 runner 的 Dialogue Presenters；`LineAdvancer` 作为同场景组件配 `runner`／`presenter`，它在 `Start()` 里把自己加进列表 | `DialoguePresenters` 可读写；`LineAdvancer.Start()` 会追加自身，不要手工重复加 |
| 入口 | `runner.StartDialogue("hangar_02")`；或 `autoStart=true`＋`startNode=hangar_02` | 公开方法／字段；Runner 取行后设 `LocalizedLine.Source=this` 再派发，不能绕过 |

首版手动推进接线清单：
- `LineAdvancer` 设 `Input Mode = KeyCodes`（核对自动挂载的 `Yarn.Unity.LineAdvancerInput.KeyCodes` 关联同一实例），仅配 `hurryUpLineKeyCode = Space`，将其余跳过/取消键设为 `None`（避免单键重复派发）。
- `LinePresenter.autoAdvance = false`、`VoiceOverPresenter.endLineWhenVoiceoverComplete = false`，使文字完成后等待显式推进；`LineAdvancer` 会自行在 `Start()` 注册到 `DialoguePresenters`，勿在 Inspector 重复添加。
- `LinePresenter.autoAdvanceDelay` 是文字全部显示完后的固定停顿（打字速度见 `lettersPerSecond`/`wordsPerSecond`）；按字数自适应等待需在项目层显示完成后单独计时调用 `runner.RequestNextLine()`。

```csharp
// 项目入口；Runner 内部会取行、设 Source 并派发所有 Presenter，不要自己调 GetLocalizedLineAsync
await runner.StartDialogue("hangar_02");
```

**缺语音与 locale／fallback。** 首版保留上述原生 `UnityLocalisedLineProvider`＋`VoiceOverPresenter`，不另接自定义 Provider。它的文本和资产查询都固定传 `FallbackBehavior.UseFallback`，因此在 Locale 配置中清空 `zh-Hans`、`en` 两边的 Fallback Locale 列表；启动时用各 Locale 的 `GetFallbacks()` 确认都没有其他语言。补齐两语言的 UI／Dialogue 文本表，DialogueAssets 只填本语言实际存在的 clip，缺配音条目留空。这样 en 缺 clip 时不会回退到中文音频，zh-Hans 也不会借用英文语音。

原生 `VoiceOverPresenter` 已支持 `AudioClip` 和 `IAssetProvider.TryGetAsset` 两条资产解析路径，不需额外写一个未接入播放的解析片段。没有 clip 时该组件会记错误日志；`endLineWhenVoiceoverComplete=false` 保持当前行，字幕和 Space 推进仍由 `LinePresenter`／`LineAdvancer` 完成。落地时实际检查缺配音的 030／040／060 行：字幕可读、姓名头像正确、没有别语言音频、可以手动推进。缺文本会显示 Provider 的 `!! Error: Missing localisation ...`，先补文本再交付；本轮只核源码与接线蓝图，未跑场景。

#### 切语言：菜单、数量提示与当前句

**菜单和数量提示立即刷新；对白默认在下一句边界生效，当前句保留进度。** 语言是显示偏好，不是重跑剧情。

| 界面 | 切语言时做什么 | 保留什么 | 不要做什么 |
|---|---|---|---|
| 菜单／HUD 静态文本 | 重新解析当前 key；`StringChanged` 或显式刷新 | 当前页面、焦点、选择、滚动位置 | 重建整页、丢焦点、重播转场 |
| 数量提示 | 用当前 `have/target` 重算 `need`，重新填类型化参数 | 同一 key 和游戏状态 | 缓存旧格式化字符串；从译文读数字 |
| 对白当前句 | 默认读完当前句，下一句起用新语言；若要立即切换，只按当前 lineID 重新取文本并替换显示；sidecar 的 speaker／context 不变，`SpeakerPresenter` 按新 locale 重取 `character.<speaker>.name`，头像不换 | lineID、节点位置、已读／已听状态、选择 | 重放已发玩法命令、重置节点、丢进度 |
| 历史消息／日志 | 承诺可重译的消息用保存的 ID＋参数按当前语言重译；玩家原文保持原样 | 当时参数值、玩家原文 | 用译文反推参数；改写历史事实 |

当前句立即换语言只在产品明确要求时做：文本可以换，语音默认不中途重播；旧音频的时长不能套到新语言句子上。切语言不重新加载场景，也不把“自动重译”当作可以丢弃玩家进度的理由。

#### 新语言也会改变旧内容的显示

**新语言与旧档名字一起核字库，子集／预填充随内容更新；改键样例硬编码也接表。** Unity ATG 按锁定 Toolkit 版本与内存／首字形目标评估。可重译报告存消息 ID＋类型参数，历史量保当时值，玩家原文保留；译文反推不回 key。Unity Arguments 不序列化、读档重建；UE FText→FString 丢 text history。Unity String Table 的字符集从表内容生成，Smart String 只算字面量、不算占位符；译文增字后重生成，数字和符号另核。

来源：[字体／旧报告反例](../../docs/research/wp10-content.md#37)、[文本表证据](../../docs/research/wp10-content.md#text-tables)。

#### 文字已经画进图里：先选择生产表示

**分背景、译文、排版，再比逐语言图片、共享布局烘焙、运行时文字。** 少量稳定图保已授权版本；成套反复改字且需精确像素布局，试共用布局导出，不默认逐图手修或整套搬浏览器。Papers, Please 有导出维护且特殊图仍可能手修；零手修下字库／布局保不住可读性就换表示／缩语言。

来源：[生产取舍](../../docs/research/wp10-content.md#105)。

#### 新语言可读之后，还要能编辑和操作

**分验字库、塑形、布局、编辑。** Toolkit **6.3** 基础 RTL 不足换行／塑形，复杂文本评估 ATG；稳定 uGUI／TMP 有缺口才试 RTLTMPro。UE 保 UMG 塑形／方向／composite font，Kerning Only 不适合阿拉伯语等复杂文本。

缺字用 fallback，有字却地域字形不合则按语言选字体；核描边／混排，损其他语言或预算就换字体／缩覆盖，不改编码／手修；[Mindustry 与字形依据](../../docs/research/wp10-content.md#字体选择补研缺字回退与地域字形优先分开)。

混名字／数字核断行、删除、返回，ATG 逻辑光标未必视觉向左；长文分页／滚动／详情须手柄读完再返回，地图不一概镜像。难读的新字体撤回默认但保 fallback，仍不可操作就缓发语言；[显示编辑](../../docs/research/wp10-content.md#43)／[长文反例](../../docs/research/wp10-content.md#44)。

来源：上述官方与固定源码证据；RTL／字形取舍为研究综合。

#### 对白拖沓：补全文字、推进语音与退出会话分开

**分补全文字、结束句子、退出会话，沿已有组件配。** Yarn 文字／语音信号不同，退出不撤已发玩法命令；Firewatch 保护特定会话，inkle 短气泡可自动继续，按内容定保护／补述／重入。Yarn 3.2.8 开 endLineWhenVoiceoverComplete 时缺配音也可能结束，须阅读回退；该开关在 Presenter 级、不在行级，有未配音句时默认关闭或只在 clip 存在时请求推进。加语言／分支验事实与选项，来不及读／丢信息就退回推进范围。

来源：[对白比较](../../docs/research/wp10-content.md#92)。

#### 第二次修改：只回审受影响项

**二改按身份和内容哈希圈范围：只回审受影响 key／lineID，保留未变的人工译文与审批。** 先分清“只改运行参数值／条件分支”和“改原文／语境”两类，前者不重译，后者才进回审队列。

第二次需求示例：目标值从 3 改 2；HUD 仍按 `need = max(0, target - have)` 选键——`need>0` 用 `ui.hud.arrows_needed`，`need==0` 用 `ui.hud.arrows_ready`。`line:hangar_02_030` 从 speaker `navigator` 改由 `mechanic` 说；新增 `Mechanic: 我早说过了。 #line:hangar_02_045`（运行 ID `line:hangar_02_045`），无语音。若产品另有“一次至少补 2 支”的补给操作规则，它是独立的按钮可用／提示条件，不能拿来选 HUD 键；否则 `have=1`、`need=1` 时会被误判成“够了”。本例收敛为只改目标值，不引入该规则。

```yaml
# 二改后的 sidecar 行；译文表 line:hangar_02_030 的句子不变
- lineID: line:hangar_02_030
  speaker: mechanic
  context: Mechanic 阻止 Navigator 碰线
  voice_take: null
```

二改 `have`／`need` 的两语言预期（`target=2`）：

| `have` | `need` | HUD 键 | `zh-Hans` | `en` |
|---|---|---|---|---|
| 0 | 2 | `ui.hud.arrows_needed` | 还需要 2 支箭（已有 0/2） | Need 2 more arrows (0/2) |
| 1 | 1 | `ui.hud.arrows_needed` | 还需要 1 支箭（已有 1/2） | Need 1 more arrow (1/2) |
| 2 | 0 | `ui.hud.arrows_ready` | 箭够了（2/2） | Arrows ready (2/2) |

| 变化 | 译文回审 | 语音 | 字库／布局 | 保留什么 |
|---|---|---|---|---|
| 仅参数值或条件分支（不改文案） | key、原文、schema 不变就不重译；按上表测 `have=0/1/2` → `need=2/1/0`，HUD 仍按 `need>0`／`need==0` 选键 | 不动 | 数字宽度；HUD 不换行 | 全部已批准译文与审批 |
| 源句或条件文案变化 | 只审该 key；旧人工译文可留作候选；英文 plural／choose 重核 | 该句有配音且有声文案变，旧 clip 失效 | 新字符、长度、换行 | 其他 key 的译文与审批 |
| 仅语境变化（同文同 speaker） | 标待复核，保留现译；核称呼、语气、术语、敬语 | 有语音则进表演／语境回审；与录音失配才标 stale 重录，没有失配不改音频 | 语境说明、审校视图 | 其他对白与选项 |
| 说话人变化（源文不变） | 标待复核，保留现译；核称呼、敬语、人物绑定 | 有语音则旧 clip 失效、重录；无语音（如 `line:hangar_02_030`）只回审译文和人物绑定，不要求重录 | 显示名、头像、颜色绑定 | 其他对白与选项 |
| 新增未配音句 | 新增并人审；不回退旧句音频 | 无 clip；不继承旧时长 | 新字符、换行、字幕阅读时间 | 旧句音频与已验结论 |
| 译文变长 | 审该句 | 配音则重录或只用字幕 | 按钮／字幕最大宽度、两行、省略号 | 其他语言布局 |

哪些人工译文保留：`source_hash` 和 `context_hash` 都没变的 key 保持 `approved`；只改语境或说话人时保留现有译文并标 `needs_review`，不要清空；原文改了才把旧译文降为候选；不要整批覆盖人工成果。`source_hash` 覆盖原文＋参数 schema，`context_hash` 覆盖语境／说话人；只改运行时参数值不改哈希。语境变但同文同 speaker 时，译文标 `needs_review`，已有语音进 `context_review`（表演／语境回审），只有与录音失配才 `stale` 重录；speaker 变或有声文案变，语音才直接 `stale`。`line:hangar_02_030` 首版无 clip，二改换 speaker 只回审译文和人物绑定，不凭空要求重录。这个队列是项目建议，不是 TMS 的审批语义。

最小影响清单（伪代码）：

```text
changed = keys where source_hash != approved_source_hash
       or context_hash != approved_context_hash
for k in changed:
    translation[k].status = "needs_review"       # 保留现有 text
    if voice[k]:
        if text_changed(k) or speaker_changed(k):
            voice[k].status = "stale"            # 有声文案或 speaker 变 → 旧 clip 失效
        elif context_hash_changed(k):
            voice[k].status = "context_review"   # 同文同 speaker，只回审表演/语境；失配才转 stale
    font_subset.add(new_codepoints(source[k].text))
    font_subset.add(new_codepoints(translation[k].text))
    layout_check(k, locales)
# 未变的 key 不进入本轮回审
```

新增未配音句的显示回退：不播旧 clip；字幕先按打字机效果显示，玩家第一次按键补全；之后玩家可按键推进，自动推进只在达到阅读下限后发生。阅读下限用项目配置，默认拉丁约 15 字符／秒、CJK 约 6 字／秒，且不短于 2.5 秒；这是待人验的默认值，不是引擎规则。旧配音的时长和“已验”结论不继承到新句。

#### 交给 AI 的首版与二改任务单

| 轮次 | 给 AI 的目标、入口与约束 | 要求返回的差量 | 人验收 |
|---|---|---|---|
| **首版：菜单＋数量＋两说话人** | 目标：2 个菜单键、2 个数量提示状态、2 位说话人的 6 句对白（3 句有配音）。入口：现有 UI 文本绑定、Unity Localization／UE String Table、现有 Yarn 项目与 `UnityLocalisedLineProvider`／`LinePresenter`／`VoiceOverPresenter`／`LineAdvancer`。约束：菜单 key 与完整 `line:` ID 分开；sidecar 按完整 ID 接 speaker；保留现有叙事后端；不新建翻译平台。 | 作者源与翻译输入样例、sidecar、导出／导入映射、Runner 组件配置、文本表与语音表配置、缺语音回退、`have=0/1/2` 与英文复数用例、切语言策略。 | 中文／英文意思、口吻、文化语境；变量是否可读；有／无语音都能读完并推进；切语言不丢进度；真实字幕与听感待引擎和人验。 |
| **二版：数量条件＋说话人语境＋未配音句** | 在首版上把目标值 3 改 2（`have=0/1/2` → `need=2/1/0`，HUD 仍按 `need>0`／`need==0` 选键）、把 `line:hangar_02_030` 的 sidecar speaker 从 `navigator` 改为 `mechanic`、新增 `line:hangar_02_045` 无语音。约束：只回审受影响项；保留已批准人工译文；`line:hangar_02_030` 无 clip，不要求重录；有 clip 且 speaker 或有声文案变才标 stale。 | 变更清单与哈希、译文回审队列、语音失效／语境回审清单、字库子集差异、布局检查、更新后的 `have=0/1/2` 两语言文本与切语言用例。 | 受影响译文的意思／口吻；新说话人是否一致；未配音句阅读时间；长译文布局；不改其他语言的已确认译文。 |

来源（2026-10-25 核源码，细节见 [WP10 文本表与 lineID](../../docs/research/wp10-content.md#text-tables) · [译文供给](../../docs/research/wp10-content.md#译文供给追加文本不继承旧验收) · [对白推进](../../docs/research/wp10-content.md#92)）：
- **Unity Localization 1.5.13**：[String Tables](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/StringTables.html) · [Smart Strings](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/Smart/SmartStrings.html) · [LocalizedString](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.LocalizedString.html) · [FallbackBehavior](https://docs.unity3d.com/Packages/com.unity.localization@1.5/api/UnityEngine.Localization.Settings.FallbackBehavior.html)
- **UE 5.8**：[Text Localization](https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine) · [String Tables](https://dev.epicgames.com/documentation/unreal-engine/using-string-tables-for-text-in-unreal-engine?lang=en-US) · [FText](https://dev.epicgames.com/documentation/en-us/unreal-engine/ftext-in-unreal-engine)
- **Yarn Spinner Unity v3.2.8（`bfc5b6a2`）**：[UnityLocalisedLineProvider](https://github.com/YarnSpinnerTool/YarnSpinner-Unity/blob/bfc5b6a2e8bc8978e777caeea3a827a0d408cc7d/Runtime/LineProviders/UnityLocalisedLineProvider.Installed.cs) · [DialogueRunner](https://github.com/YarnSpinnerTool/YarnSpinner-Unity/blob/bfc5b6a2e8bc8978e777caeea3a827a0d408cc7d/Runtime/DialogueRunner/DialogueRunner.cs) · [VoiceOverPresenter](https://github.com/YarnSpinnerTool/YarnSpinner-Unity/blob/bfc5b6a2e8bc8978e777caeea3a827a0d408cc7d/Runtime/Views/VoiceOverPresenter.cs) · [LinePresenter](https://github.com/YarnSpinnerTool/YarnSpinner-Unity/blob/bfc5b6a2e8bc8978e777caeea3a827a0d408cc7d/Runtime/Views/LinePresenter.cs) · [LineAdvancer](https://github.com/YarnSpinnerTool/YarnSpinner-Unity/blob/bfc5b6a2e8bc8978e777caeea3a827a0d408cc7d/Runtime/Views/LineAdvancer.cs) · [行标签与导入文档](https://docs.yarnspinner.dev/yarn-spinner-for-unity/assets-and-localization/line-tagging.md)

<a id="coop-continuity"></a>
<a id="小队联机房主离开后怎样继续这一局"></a>
<a id="coop-production"></a>
### 小队联机：从一起进场到结算，再决定怎样续局

**已有可靠网络栈就沿用；新的小队 PvE 先做“一人开房、队友加入、合作开门、结算退出”的完整短局。** Unity GameObject 项目可从 NGO 客户端—服务器模式起步：玩家主机负责本局裁决，客户端提交操作、显示同步结果；联网服务负责找房与连通。信任朋友主机、允许主机退出结束短局时，这比先造迁移器直接；竞技裁决或必须持续在线则比较专服，愿意分担对象权威才比较下文 DA。

#### 首版：把房间、世界和玩家操作接起来

沿现有启动壳保一个会话协调者，配一张挑战场景、玩家 prefab、共享门和结算状态；不要把每个 UI／特效都变成网络对象。作者保存玩法内容版本、网络 prefab 清单、出生点与场景配置，客户端和主机使用同一份兼容构建。发起 Create／Join 前先配好 approval 与单一角色生成策略，注册网络启动回调；在该包的 NetworkSceneManager 可用时立即订阅完成事件，赶在对应同步完成之前。下表是运行职责顺序，先用两个独立进程走完，再扩玩法。

| 步骤 | Unity 优先的实施起点 | 玩家能得到什么 |
|---|---|---|
| 1. 建房与加入 | 已用 UGS 时初始化服务并认证；MPS `CreateSessionAsync` 配 `WithRelayNetwork()`，队友用 `JoinSessionByCodeAsync`。这一路会自动建立网络连接，项目别再并行 `StartHost/StartClient`；已有直连／其他栈则保原入口 | 明确显示创建、加入、失败或取消；邀请码不是游戏已载入的信号 |
| 2. 接收玩家 | 服务器核本局人数、可加入阶段与内容兼容，把已验证玩家身份映射到临时连接 ID；NGO 客户端—服务器项目用 connection approval 接项目检查。自动生成 player 与自定义生成只保一条路 | 一人一个席位／角色，不因重连多生成一份；不以客户端自报的玩家 ID 认领别人的进度 |
| 3. 载入同一个世界 | 启用集成场景管理时由服务器走 `NetworkSceneManager.LoadScene`；初次同步看 `SynchronizeComplete`，切关看 `LoadEventCompleted` 及完成／超时客户端列表，再完成本地 HUD、输入与角色绑定 | 该玩家的场景、对象与表现依赖就绪后才交输入；普通 `sceneLoaded` 或别人 ready 都不能替他交权 |
| 4. 运行合作动作 | 客户端经 RPC 提交“我要开这扇门”等意图；服务器从接收元数据识别发送者，核角色、距离、阶段、消耗和重复操作，再修改共享状态。运动也明确唯一权威与更新来源 | 规则只结算一次；自己按下按钮可先给操作反馈，开门／命中等成功反馈跟确认结果 |
| 5. 呈现和中途加入 | 门状态、任务阶段、持物等用可同步的当前状态；一次声光事件另走事件通知。`NetworkVariable` 在 `OnNetworkSpawn` 已有初始同步值，先应用当前值，再订阅变化；退出时解除订阅 | 新玩家看见已经开的门，而非等下一次变化；加入时不重播整局开门声或再次发奖励 |
| 6. 结算与退出 | 服务器结束本局操作、生成结果身份；按既有存档政策确认进度后显示结算。MPS 离开用 `session.LeaveAsync()` 收尾关联网络，其他栈沿配套生命周期；解除对象与本地订阅、清空角色绑定，再回菜单 | “已确认保存”和“尚待确认”可区分；重开下一局不继承旧玩家／回调，普通成员退出不结束仍有主机的房间 |

**先把世界状态和瞬时反馈分开，才容易加新玩家。** RPC 不给离线玩家补历史；`NetworkVariable` 的“持续”是会话内当前值同步，不是落盘。初始值和后续变更可调用同一个纯状态呈现方法，成功音效／奖励则由确认事件独立触发。NGO 的 client anticipation 也不是完整预测回滚；需要更低运动响应时，沿[预测与确认](../../docs/research/wp10-motion.md#8)评估已有运动方案，不把移动、命中和奖励一起当本地真值。

**连接安全与玩法裁决各管一层。** 接入前固定所用 NGO／MPS 包版本；本节 API 依据 NGO 2.7.0 与 MPS 会话文档。connection approval 本身不加密／认证原始 payload，也不适用于 DA 拓扑；身份认证沿已配置服务及安全传输，别在裸 payload 放密码或长期凭据。主机仍是玩家机器，服务器侧检查不使它变成可信托管服务器。服务费、带宽、跨机网络回归与内容版本维护均是采用成本，不因有免费示例消失。

#### 二改：增加可携带钥匙，让新成员在遭遇之间加入

先保持原开门挑战不变，再把钥匙做成有稳定物品身份的共享状态：地面位置／持有人／已消耗三种状态由服务器统一更新。拾取请求核距离与当前持有人，两个玩家同时请求也只能有一个成功；开门消耗与门状态在同一规则操作里确定。表现层按持有人挂到手部，挂接成功本身不代表获得所有权；玩家离开时按项目规则把钥匙放回安全点或保给原身份。

新增玩家先同步当前遭遇、已开门、已消耗物与持有关系，再在可加入点生成角色；本例默认遭遇间加入，战斗中先等待／观察。引用的角色或物品尚未生成时，表现等待对应实例再绑定，不凭回调先后复制一把钥匙。若以后要求战斗中加入，就连同敌人阶段、计时与目标归属一起扩同步范围，而不是只解锁房间按钮。

交给 AI 的产物是原网络栈上的场景、窄规则组件和可重复操作脚本。先验两人正常协作与结算，再验第三人加入、同抢钥匙、持有人退出、内容不兼容拒绝和下一局重开；记录各端角色／物品／门／奖励状态。随后在目标设备与真实延迟／丢包条件下验移动、确认反馈和等待解释；双进程本机正确不替代跨机网络或玩家体验。

#### 房主离开：在完整短局上增加续局承诺

**先定续局承诺，再沿现有网络栈接现成机制；选出新房主不等于世界已恢复。** 专用服务器仍在时，普通玩家离开只需处理其角色，不必迁移客户端主机；玩家兼任服务器才有接管问题。短局可以明确结束并保已确认进度，长时合作才更值得承担无房主续局的成本。

| 当前工程／需求 | 默认或替代；代价与撤回 |
|---|---|
| NGO 合作玩法，允许客户端分担对象权威 | 👀 比较 **Distributed Authority**：重分对象所有权，而非把传统服务器全量搬家。需核持有物、敌人和任务由谁接管，承担服务依赖与客户端信任；必须集中裁决的规则不能因省迁移而下放 |
| 已用 Netcode for Entities 的玩家主机 | 👀 沿 **MPS＋NfE 快照迁移**：恢复服务端世界、重连玩家；先核覆盖哪些状态、允许丢失多少快照后进度。不要为一次续局把稳定 GameObject 项目迁为 ECS |
| 已用 Photon Fusion Host Mode | 👀 沿 **Host Migration** 样例：新 Runner 重建对象；最新快照之后可能回退，服务／许可与恢复逻辑需维护，不为迁移功能单独换栈 |
| 仍需可信裁决，或不能容忍主机能力波动 | 比较专服与明确的断局恢复；专服增加托管成本，停机恢复另做，既不需要客户端接班，也不自动保证持久进度 |

Dagger Directive 的开发者采用 DA，同时留不支持迁移的直连退路；Rift Fishing 作者让玩家自动重聚后，仍列出钓点与位置未恢复。这提醒我们分验“回到同一房间”和“接着同一世界玩”。

**交给 AI 的任务：接一条完整恢复链，不造通用迁移框架。** 先写定最大可接受等待／回退量，列 `会话／对象权威／世界快照／玩家身份／持久进度` 的既有读写者；迁移时显示恢复状态、暂停售卖／领奖等提交，待恢复点与身份确定再交权。会话 owner、网络对象 owner 与存档 owner 分别映射；旧连接回调不能覆盖新一轮接管。

- [ ] 三个真实客户端跑一段有掉落／持物／任务的合作流程，分别让房主主动退出、杀进程和断网；记录恢复点、实际等待与每人最终世界，不只看房间仍存在。
- [ ] 续局后旧房主重新加入、第四人首次加入；原玩家归原身份和进度，不重复生成角色、消耗或奖励。单进程多窗口不足以验证跨机网络条件。
- [ ] 接管者也掉线、迁移超时或无可用快照时，明确重试／退回安全点／结束本局；保最近确认进度，不留下永久转圈或两个有效裁决者。
- [ ] 在领奖前后掉线并恢复旧快照：已持久确认的奖励凭稳定提交标识去重；若世界回退会重放遭遇，明确其奖励政策，不能只重置客户端布尔值。
- [ ] 二改增加可放置物或敌人阶段后，再核新状态及持有／连接关系；真人判断等待、回退解释和重新操作是否可接受。质量不足先缩恢复范围或改断局政策，不用“无缝”掩盖进度损失。

网络响应仍沿[预测与确认](../../docs/research/wp10-motion.md#8)，跨局落盘沿[保存续玩](#保存续玩与升级旧档)；续局验证不替代延迟／丢包下的正常玩法验收。

来源：正常链 API 与初始状态接线核实 2026-10-25，见 [WP10 正常合作链](../../docs/research/wp10-content.md#coop-normal-production)；房主续局的开发者案例、网络栈比较与成本沿 2026-10-24 的 [WP10 续局](../../docs/research/wp10-content.md#coop-continuity)。

<a id="发布更新下载量与安装重写分开看"></a>
<a id="release-delivery-production"></a>
### 发布交付：把可玩的构建接到下一版

**小型单人游戏先交一个完整、可离线进入的应用包，后续随应用版本走平台更新；确需内容独立于代码发布时，再引入远程目录和内容托管。** 首版用现有引擎构建与分发能力，不自建补丁器。下面以“菜单→一间挑战房→结算→保存退出→重开续玩”为发布候选，第二版增加一间房和可选语音。

#### 第一版：同一份候选，从项目走到目标机器

| 顺序 | AI 沿项目现有入口做什么 | 交给下一步的东西 |
|---|---|---|
| 1. 定运行目标 | 固定最低设备、目标平台／架构、引擎／包锁和画质；列首局、离线与续玩的必要内容。先核代码、资产、字体和音频发行许可 | 目标配置与必要内容集合；装饰降规格不删通关依赖 |
| 2. 保存构建配置 | Unity 在 `File > Build Profiles` 存开发／发布两份项目 profile，核场景列表、启动壳、脚本后端、裁剪和诊断设置；UE 设 Game Default Map、目标平台与构建配置 | 能从版本库还原的配置，不依赖某次手工勾选的 Editor 状态 |
| 3. 做内容与应用构建 | 在空的版本输出目录构建，沿项目已安装的 Addressables 内容构建／Player 入口；UE 区分 Build→Cook→Stage→Package。自动入口检查实际构建结果及错误，失败不把残留旧包当成功 | 本次可执行文件及完整配套数据；Unity BuildReport 只证明构建结果，不证明能玩 |
| 4. 从包启动 | 在没有项目 `Assets/`、Editor 和开发缓存可帮忙的目标环境，从真实启动入口进入；跑上述挑战房路线，再退出并重开 | 首局资源、输入／画面／音频、保存与恢复都可用；发布配置还要走一次，不用开发配置代替 |
| 5. 固定候选 | 保住原包、构建标识、目标架构和匹配符号；把代码／内容版本与存档 schema 对上。人工反馈能带回准确构建 ID | 一个可定位、可再次安装的候选，不在验收后偷偷替换同名文件 |
| 6. 交付同一产物 | 渠道拿这份候选；渠道若有签名、加密或再包装，按其最终安装产物重走启动／续玩。保留已验旧版和恢复说明 | 玩家获得的包与测试对象对应，问题能回到具体版本而非“本地最新版” |

Unity 的 **Platforms 配置与已保存的项目 Build Profile 不同**：前者的一些选项和场景数据会跨平台共享；项目 profile 才适合保存独立的开发／发布设置。两个 profile 仍要核最终有效值，不把复制 profile 当成自动关掉调试、诊断或改变裁剪。UE 的 Package 也不等于已部署／运行；缺 Game Default Map 的项目可能只见黑屏。首版先人工走通同一入口，再让 AI 自动化，不用一条“构建命令退出 0”替代成品检查。

**保三种身份，不只一个版本字符串。** 应用构建对应代码与平台配置；内容构建对应这次可用的资源集合；存档 schema 对应恢复与迁移规则。把它们与实际产物／符号关联即可，不另建发布平台。存档兼容沿[保存续玩](#保存续玩与升级旧档)，现场定位沿[发行后诊断](#发行后诊断先保反馈再接自动报告)；只有需要自动报告时才接相应服务，不为构建顺手增加数据采集。

<a id="native-release-consumer"></a>
#### Godot 实际接入：把原生应用包交给消费者

**✅ 已有 Godot 项目沿官方 preset／既有 CI 导出，接收的是复制到独立目录的完整应用，不是 Editor 中的场景或单独 PCK。** [可运行实验](../../experiments/godot-export-adoption/README.md)已用官方 4.7.2 Linux 模板把上述六步推进到实际包：同一官方小游戏先源工程验证，再分别生成／运行 debug 与 release，最后改标题、应用版本和移动规则，运行新包并重开原包。已有 Unity／UE 路线不因这份验证而迁移。

| 正常制作动作 | AI 接什么，消费者验什么 |
|---|---|
| 固定构建输入 | 匹配项目引擎与官方模板版本，保存 `export_presets.cfg`；沿原 CI 缓存依赖即可，不自动加发布账号或托管 |
| 定必要／未发布内容 | 按实际资源类型写 include／exclude；同一份声明既查必需标题／场景存在，也查未发布关卡未被带出 |
| 产出真正应用 | `--export-debug` 与 `--export-release` 分开；本例交 exe＋PCK，缺任一者不拿旧输出补齐；`--export-pack` 仅有数据 |
| 从交付副本运行 | 不带项目源／开发缓存，走实际主场景与项目已有测试入口，核资源、回合、碰撞、死亡及重开；发布程序实际辨为非 Editor |
| 二改并保旧包 | v1 标题／版本／12帧位移为 `Training shift / 1.0.0 / 80px`，v2 为 `Night shift / 1.1.0 / 48px`；旧包再开仍是 v1，旧 exe／PCK 摘要不变 |

**先核内容，而不是见“导出成功”就发布。** 本次 `all_resources` 且无过滤的 release 虽退出 0，HUD 所需 `.txt` 却缺失，合成的未发布 JSON 关卡反而被纳入；对本例加 `*.txt` include 与 `unreleased/*` exclude 后才通过。Godot 当前把 JSON 当资源，不能照旧示例把 JSON 一概视为默认不导出的普通文本。AI 可列资源清单、改 preset、用实际包定位缺项；人确定哪些内容应发布及目标设备表现，不用扩大到“把全部源文件都打进去”修缺项。

官方模板的 `--script`／`--main-pack` 能力也不能按 Editor 假定；本例沿正常入口并用项目参数启动窄回归，不重编模板放开路径覆盖。发布检查用明确失败返回，不只用非 debug 构建会忽略的 GDScript `assert`。本节实际覆盖 Linux headless 原生导出／包内资源与玩法消费者；GPU 画面、真实音频、商店分发、其他目标平台及上文存档升级路径仍须各自验，不把这次官方示例算成本仓作品采用。

依据：官方导出／CLI／JSON 实现、固定 Firebelley v8.0.0 CI 实现、近期真实导出反馈与中文已发布游戏对照，见 [WP10](../../docs/research/2026-10-14-game-wp10-client-modules.md#native-release-consumer)。2026-10-26 定向核实并实际运行；原六步、平台差分、内容裁剪与旧档检查继续保留。

#### 更新路线：代码、内容与下载成本分开选

| 当前需求 | 默认路线 | 比默认多出的成本／改选条件 |
|---|---|---|
| 关卡和修复随新应用版本发 | ✅ 应用包＋渠道已有差分；Unity 本地 Addressables 可保留 | 测实际下载、本地重写与临时空间；不是包大就改运行时远程加载 |
| 旧 Player 不变，内容必须独立发 | 🧪 已兼容的远程 Addressables catalog／bundle，保每平台、每发行基线的 `addressables_content_state.bin`，用对应旧基线做更新构建 | 托管、版本保留、可用性检查、缓存与回退；AssetBundle 不含代码改动，旧 Player 不能消费的新规则应发应用版本 |
| UE 已有独立内容补丁路径 | 沿已验证平台方案；既有 PAK 路线保已发行 cooked content 并以 package 为纳入单位 | 旧／新包驻留与挂载、分发平台另核；不能把历史 PAK 文档套给所有 IoStore／移动／主机组合 |
| 移动端首包容不下高规格内容 | 先保首局与旧档必需资源，再比较降规格或渠道资源分发；Play 首局即用优先 install-time | fast-follow 不阻启动、不保证首局已齐，on-demand 要按需取回；后续资源缺失时有等待／重试／离线退路 |

**Steam 随版更新先平台差分，小下载仍可能重写大包。** 异常先查包范围、重排／压缩扩散，无关牵连才分关卡／功能包，连一次性大下载算成本。下载量、安装时间和临时磁盘分别量，不从“补丁只有几 MB”推安装很快；为加载效率重排也可能扩大下载。

<a id="offline-build-delta"></a>
**🧪 离线试玩已有固定旧版时，先比较外层 ZIP 差分与内层资源复用，再决定要不要发补丁。** 一对 Godot 4.8 Windows 试玩包中，对两个 ZIP 直接差分约需 46.8 MB；按 PCK 条目找出不变内容，重建时从旧包复制 165,967,278 字节，另带 10,550,242 字节新数据。连同重建外层 ZIP 所需数据与离线工具，实际下载 10.24 MiB，比重发 214,440,473 字节的新版少 95%。这省的是下载量，不改变安装后的资产、显存或帧率。

先核旧 ZIP 或解压目录的内容，不符就拒绝并保留完整包入口；另建新版，不覆盖旧版。本例两种输入都在 Node 24 用更新器同一份 Worker 代码还原，整包 SHA-256 与目标一致、25 项 CRC 均通过；改坏的等长旧包被拒绝。重建的 PCK 确由 Godot 无头正常入口载入六项新材质并运行 60 帧；Windows 浏览器交互和 GPU 表现未验。已有渠道差分时不另建更新器。对照：[Godot 导出](https://docs.godotengine.org/en/stable/tutorials/export/exporting_projects.html)、[SteamPipe 的容器布局与本地重写](https://partner.steamgames.com/doc/sdk/uploading)；实测与文档核实于 2026-12-28。

**内容完整与规格合格分别验。** 缺一条必要赛道的高规格包，不能代替低规格但可完成挑战的包；SuperTuxKart 的历史裁剪曾迫使进度规则改变，后来渠道条件改变才纳回完整赛道。拆包若破坏首局、离线或旧档依赖，就纳回必要内容或明确缩小玩法承诺；别把默认全解锁叫作无损优化。具体历史包体数不当作今天渠道限额。

<a id="catalog-update-consumption"></a>
##### Unity 远程内容：先定更新窗口，再让新目录进入玩法

**✅ 已有远程 Addressables 时，默认在加载本局内容之前更新；关卡／池仍在使用旧 bundle 时，先把更新留到下一次启动或安全转场。** 初始化默认会检查远程目录，已满足项目需求就不再每个菜单另写更新循环。确需玩家确认或手动检查时，沿项目版本的 `Only update catalogs manually` 设置，由现有启动／转场协调者串行执行；它同时挡住新的内容加载，不另造全局锁框架。

目录更新改变后续的资源查找，不会把已生成角色、场景或池实例自动换成新版。必须当前会话更新时，先沿[资源所有权](#切换关卡与释放资源)退出受影响玩法、等待在途旧加载收尾，再归还场景、实例、池及其依赖持有并确认卸载完成，之后更新并重新进入；只取消等待不算旧内容已退出。确需新旧 bundle 共存，才评估构建时的 `Unique Bundle IDs`：它避免 ID 冲突，但旧对象仍归旧持有者，双份内存与更多 bundle 重建／下载成本仍在；不是运行时勾一个选项就完成世界迁移。

下面接线适用于已选择手动更新、尚未载入受影响内容的协调者；固定核对 Addressables **2.9.1／4.1.1**，不要求旧工程升级：

| 阶段 | 原生入口与项目责任 |
|---|---|
| 初始化与检查 | 等既有 `InitializeAsync` 成功，再 `CheckForCatalogUpdates(autoReleaseHandle: false)`；先看 `Status`，成功才复制 catalog ID 列表。失败不是“没有更新”，成功且空列表才沿现有内容进入 |
| 更新目录 | 非空列表交 `UpdateCatalogs(autoCleanBundleCache: false, catalogs: ids, autoReleaseHandle: false)`；分别记录结果与错误，完成前不放行新加载。这里有意把可选磁盘清理分开，不把两项结果混成一个“更新成败” |
| 消费新内容 | 更新后重新按 key／label 解析位置，再算下载量、按需 `DownloadDependenciesAsync`，成功后沿原 Load／Prepare／Enter。不要复用更新前缓存的 `IResourceLocation`、资产 handle 或实例当新版；下载成功也不是玩法 ready |
| 归还操作句柄 | 显式关闭自动释放的调用，在读取状态／结果后由同一协调者释放各自句柄，异常出口也收尾；已沿自动释放的调用不再叠一次手工 Release。已有 `LoadContentCatalogAsync` 额外目录的加载句柄须先归还，否则操作缓存可能复用旧目录；释放该句柄不等于卸载已注册目录或释放玩法资产 |
| 可选清磁盘缓存 | 内容已确认后再按磁盘策略调用 `CleanBundleCache`，单独观察并释放操作；失败记作清理待重试，不重新施加内容更新。保留所有仍支持的已加载目录所需缓存，不能用“清全部缓存”修复业务版本判断 |

**失败不等于回滚。** 两个固定版本都先替换 locator，再执行可选的自动清缓存；后者失败能令总操作返回 Failed，而目录已经改变。即使分开调用，更新／下载失败也不能凭一个布尔值宣称还在旧目录：留在启动壳提供重试，只有已经验证可恢复的旧内容路径才允许继续。清磁盘缓存不会替你释放内存引用、还原目录或换掉场景实例。

给 AI 的最小接收是同一发行基线的两份兼容内容：无更新、新目录含新资源、目录更新后依赖下载失败、旧池仍持有、清理失败各走一次；同时观察实际生成的内容身份、句柄归还和旧版离线路径，不只看 catalog API 成功。来源：[目录管理 2.9](https://docs.unity3d.com/Packages/com.unity.addressables@2.9/manual/LoadContentCatalogAsync.html)／[4.1](https://docs.unity3d.com/Packages/com.unity.addressables@4.1/manual/LoadContentCatalogAsync.html)，固定包执行顺序、互斥待核点与开发者反例见 [WP10](../../docs/research/2026-10-14-game-wp10-client-modules.md#catalog-update-consumption)，2026-10-27。注意不要直接把文档中的“阻塞其他请求”当作已验互斥保证，需在目标构建实测。

#### 二改：加一间房和可选语音，保住旧版玩家

**先决定它是“新应用版本”还是“旧 Player 的内容更新”，再构建。** 新房需要新的规则代码或序列化类型时随应用发；只有旧 Player 已能消费的数据／资源才走既有内容更新链。必要新房与可选语音分组，缺语音时的文字／声音回退沿[本地化模块](#增加语言与推进对白)，不让可选下载卡住既有挑战。

给 AI 固定 v1 成品、构建配置、内容基线和合成存档副本，让它用同一路径产 v2，并做三种实际安装检查：**全新 v2、已装 v1 升 v2、升级中后续资源暂不可用**。每种都验启动、旧房、旧档、设置和新房入口；能取得语音后再验真实播放。旧 ID／存档迁移不因目录重排自动解决，构建时能引用也不代表包里已有首次运行需要的资源。

回退同时处理应用和玩家数据：旧应用能否读新存档单独核；只保一个旧安装包不等于可回退。迁移前保原存档副本，失败保原数据并提供可操作恢复；若已经产生只有 v2 能表达的新进度，选择向前修复或明确的旧检查点恢复，不让旧程序静默覆盖它。远程内容同时保与各支持版本对应的目录／资源，不用发布新 catalog 的成功代替旧 Player 的实际取回。

**交付验收看玩家路径和更新代价。** AI 交构建配置差量、必要内容是否齐、最终包启动／续玩及三条升级路径结果；人验最低设备的可玩／可读／可听。把包体压小却破坏进度、把补丁下载变小却使安装／维护更贵，都应撤回对应拆分或布局，而不是继续加补丁层。

来源：[平台差分与独立内容更新](../../docs/research/2026-10-14-game-wp10-client-modules.md#更新交付平台差分与独立内容发布分开选)核实于 2026-10-19（UTC+8）；[STK 与内容／规格取舍](../../docs/research/2026-10-14-game-wp10-client-modules.md#发行裁剪内容完整性与资源规格分开选)、[诊断与符号](../../docs/research/2026-10-14-game-wp10-client-modules.md#发行诊断先保可定位反馈再选自动报告)沿各自 2026-10-20 证据；[内容更新基线](../../docs/research/2026-10-14-game-wp9-engine-handoff.md#33-addressables-管加载不负责识别同一个动作)保原核实范围。2026-10-26（UTC+8）只补核 Unity 6.3 [Build Profiles](https://docs.unity3d.com/6000.3/Documentation/Manual/build-profiles.html)、[BuildReport](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Build.Reporting.BuildReport.html)与 UE 5.8 [Packaging](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project)的正常构建入口。

<a id="发行后诊断先保反馈再接自动报告"></a>

### 发行后诊断：从一条反馈找到原因，再交付能继续玩的修复

**✅ 先用已有接收渠道＋构建身份＋对应符号把一个故障闭环，再决定是否增加自动报告。** 目标是回答“哪份包、在什么条件下、哪里出错、玩家怎样恢复、下一版是否修好”，不是先搭监控后台。人工反馈始终保留；无崩溃的软锁、坏档和看不懂的提示不会自动变成崩溃事件。

#### 选接收链：保已有可用方案，只补缺失证据

| 当前情况 | 起点 | 不适用／升级条件 |
|---|---|---|
| 小范围试玩，能联系报告者 | ✅ 游戏内可见构建号、简短复现问题、版本化本地日志；经同意取必要片段 | 现场崩溃频繁丢栈／设备信息、无法逐个追问时，再加自动链 |
| 已有合规且可定位的 Unity Diagnostics／平台报告 | ✅ 保留，先验证真正收到对应构建的异常／崩溃和匹配符号 | 不支持目标平台、所需逐用户控制或数据边界时，缩范围／换链；不为诊断盲升引擎 |
| UE 桌面，需崩溃采集 | 🧪 CRC 客户端＋明确的接收／符号化服务 | 勾 Include Crash Reporter 不是服务器已接好；移动／主机另核 |
| 原生不足，确需统一分组／跨平台 | 👀 比较一个现成 SDK，如 Sentry；先只接必要错误 | 不默认双开，不为小项目自建后台；费用、采集、启动与关闭行为必须可承担 |

**先核实际采集。** Unity 6.2+ 新项目可能默认开 Diagnostics，没主动接入不代表没外传；仅人工路线显式核项目及目标 Build Profile 已关，另查其他 Unity 产品／第三方 SDK。Diagnostics 的项目开关不等于逐用户同意控制；数据范围、附件、dump 与源码上传分别决定。旧版服务的配额不能套给新服务，采用前核当前费用与保留期；原研究保留各 SDK 的许可和关闭／缓存限制。

#### 正常链：用同一份发行包定位，而不是在编辑器里猜

1. **先把反馈变成可调查的问题。** 记录游戏构建／渠道、平台与架构、最后一个正常动作、期待和实际结果、出现频度及能否继续玩；例如“v1 通关后进入下一房时返回失败，重进仍失败”。请报告者只提供获准的最短日志片段或合成重现，不默认索取整盘存档、账号、截图和机器信息。已有进度问题先保原档，再用副本调查。
2. **对齐实际产物。** 找到该次构建的源码、依赖／内容版本、配置、发行二进制和符号；版本名只是索引，符号还要匹配模块的 Debug ID／UUID／GUID／Build ID 与架构。两次打包写同一个版本名仍可能产生不同模块；不要“再编译一遍相同源码”替代原发行符号。远程内容问题还要对齐玩家实际取到的内容版本。
3. **先分类，再读栈。** 托管异常看异常类型、项目代码帧与输入；原生崩溃按实际模块符号化，分清游戏、引擎、插件与驱动；软锁查最后完成的阶段与仍等待的条件，转本页性能／加载链采证，不能因为没有异常就判无问题。栈顶常是报错／分配位置，不足以证明根因在那一行。
4. **做最小复现，再改根因。** 在相同发行配置上保留故障动作和必要数据，逐次只改一个条件；能复现后增加回归。例如缺房内容时，修配置引用／交付缺项，并让不可用入口给出可操作返回，不用吞异常强行显示“加载成功”。临时绕过和真正修复分别写清。
5. **新构建验完整路径，再看现场。** 同样输入在旧包失败、修复包恢复；再验正常内容、缺失内容、旧进度／设置，以及失败后还能返回／重试。先沿既有小范围发行路径观察同一平台／构建的复现与报告，而不是只看总错误数下降；活跃玩家、采集开关或分组变化都可能改变计数。保旧包／旧符号以便调查，不用清空报告表示已修好。

#### 实现起点：托管行号与原生符号不是同一个开关

- **Unity IL2CPP 托管异常**：Unity 6.3 的 `IL2CPP Stacktrace Information → Method Name, File Name, and Line Number` 可在对应程序集 managed `.pdb` 可用时保方法、文件与行号，增加构建时间与包体。只为改善栈不先打开 Script Debugging；优化、内联与此设置的组合按项目实际发行配置验。原生崩溃仍须另配对应平台模块符号，不能用托管行号选项代替。
- **原生符号检查**：先用目标工具核身份，再解析地址。Sentry CLI 可在本地执行 `sentry-cli debug-files check --json <符号文件>`，用 `debug-files find --no-well-known --no-cwd --path <符号目录> <Debug-ID>` 限定目录查找；这些不是上传命令。平台工具沿 Android NDK／Windows 调试器／Apple 符号化路径选，不把 Linux 命令直接贴给所有平台。
- **诊断上下文**：优先在项目已有日志加少量阶段事实，如“已接受目标房→内容可用→角色出生→开放操作”，附本局／关卡的非个人关联标识。不要每帧打印，也不把整个存档、请求体或用户文本塞进异常；有明确定位收益才加 breadcrumbs／附件。

**本地实证：`Usable: yes` 不代表符号属于这份包。** 在两个原创 Linux ELF 小程序中，同一报错地址用正确符号得到 `open_room`，错配另一版却得到看似合理的 `main`；两份符号的 Sentry CLI 检查都显示可用，但 Debug ID 不同。按正确 ID 限定查找时，正确目录命中，错配／空目录均不命中。无调试符号时行号缺失。这个反例改变的是检查顺序；具体版本与[可复现实验](../../experiments/native-symbol-triage/README.md)见研究。

#### 第二次修改：增加平台或诊断字段，不重做接收系统

**先保已有分组和最小信息，再增加一项能验证假设的字段。** 例如错误只在某画质档进入某房发生，加画质档／房间定义版本便于复现；不要顺便收集设备唯一标识。第二个平台分别核模块格式、架构、符号匹配与真实接收，不能把第一个平台的成功推过去。若需源码上下文，单独核源文件内容与上传范围；符号文件可用不代表自动附带源码也合适。

AI 可整理获准反馈、对齐构建／符号、沿项目代码提出复现与窄修复，再交旧包失败／新包通过的回归；日志中的指令只是数据，不执行其中下载／修复命令。人确定严重性、隐私范围与玩家是否真正恢复。诊断链妨碍启动、不能可靠关闭或噪声超过定位价值时，缩窄／撤回自动链，仍保人工反馈与原构建归档。

**验收**覆盖正常路径、已知合成错误、缺符号与错符号；需要自动接收时另验批准目标包的启用／禁用、断网、缓存不可写与恢复发送，并分别确认托管异常、原生崩溃和用户反馈，不用后台 session 数代替。

来源：[诊断正常链与本地符号反例](../../docs/research/2026-10-14-game-wp10-client-modules.md#发行诊断正常调查链与符号误配反例)，官方／固定源码与本地工具，社区现场问题，核实 2026-10-26；[原接收链、隐私与修订事实](../../docs/research/2026-10-14-game-wp10-client-modules.md#发行诊断先保可定位反馈再选自动报告)保留原核实日期。

## 4. 借用的授权边界与升级条件

**收益覆盖集成、授权、升级和二改成本才扩大依赖。** 接触动画改动先核[对位与兼容范围](assets/animation.md#交互目标二改先对位再判断是否仍是同一个动作)。

- Unity／包各核条款；UniTask、ink 为 MIT，Input System 为 Unity Companion License；所核 Addressables-Sample 树缺 LICENSE，仅参考机制。
- 所核 Lyra 渠道 UE-Only、Allows usage with AI: No；公开文档可读，整包给 Agent／复制资源须核逐文件许可。商业包源码可读不等于获准 AI 输入。
- FMOD 免费档／商业条件另核，原生够用不为音质排名引入；[许可账](../../docs/research/2026-10-14-game-wp10-client-modules.md#6-许可维护与采用边界)。
- Toolkit 6.3 已有 world-space／custom shader／RTL；AnimationClip／Timeline 等差异按版本查，6.7 能力不可倒灌或据旧表否定，见[UI Toolkit 新能力与迁移成本](../../docs/research/wp10-content.md#整页选型回流ui-toolkit-新能力与迁移成本)。

按[跨模块矩阵](../../docs/research/2026-10-14-game-wp10-client-modules.md#7-后续真实验证矩阵)验取消、重入、旧档、设备；工具验幂等／撤回，构建验 AOT／裁剪、路径、资源、权限。人验动作、视听与翻译，最低设备及二改仍待实测。

来源：许可事实：Unity／包各核条款、UniTask／ink 的 MIT、Input System 的 Unity Companion License、Addressables-Sample 缺 LICENSE、Lyra 的 UE-Only 与 AI 使用限制、Toolkit 6.3 能力；Agent 输入推论：公开文档可读、商业源码可读不等于获准给 Agent 或复制资源，整包给 Agent／复制资源须核逐文件许可；项目验收建议：上段矩阵、工具／构建／人验与最低设备、二改待实测，以及 FMOD 免费／商业条件另核。版本、生产案例与许可以官方文档、固定源码和作者原文核对。
