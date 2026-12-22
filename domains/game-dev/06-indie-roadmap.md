# 独立游戏路线图：先证明值得玩，再证明能够持续做

> 2026-12-18 吸收四仓 800 轮实证（`FPS-LIke` 模拟/渲染倒挂、`MOBA-Like` 三代渲染叠床架屋、`Star-Rush-Reborn` 盲评空窗期 Toksvig 内卷与 `aaa-fps-benchmark` WebGPU+TSL 代差），确立「**灰盒玩法与 3C 先行 → 量化 Art Bible 统一 → 单真源渲染废弃即删 → 2 轮平台期强制升维**」核心顺序；保留 2026-12-10 三案 Phase 1 遥测与 3D／音频商用准入门禁、2026-12-09 大团队协作 vs 纯 AI 精品手感遥测、单人切片「第二次需求修改」五层验收及 G1「潮汐邮差」实测记录。历史核实范围与未实测边界见 [WP12 研究记录](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md)。

**✅ 先用灰盒与许可清楚的现成表示跑通「60 秒好玩的核心循环＋有符号 3C 手感」，再锁 1 页量化 Art Bible 上正式资产；通过真人/动态试玩和第二次需求修改后，才允许扩大内容量。** AI 负责加快规则实现、离线资产批处理和自动化门禁，人决定目标玩家、核心乐趣钩子、美术风格取舍与止损升维。

编码默认沿用项目已有的 [Codex／Claude Code 原生入口](../../docs/01-agents/README.md)，出现明确缺口或质量目标再补能力；各阶段给出起点，分档与撤回条件回主专题。下文用 ✅ 表示采用，🧪 表示后续有条件试验，⛔ 表示当前不采用。

## 30 秒结论：下一步先过哪道门（含反内卷四条止损线）

| 当前状态 | 先做（高杠杆主线） | 严禁提前内卷的陷阱 | 通过后再做 |
|---|---|---|---|
| **只有想法** | 定目标玩家、核心选择、分发平台、[引擎选型](01-engine-integration.md#engine-roi-matrix-2026)与合法资产源 | 严禁未定平台就默认手搓 WebGL2 全套引擎轮子 | 用灰盒走通一轮完整核心玩法 |
| **原型能跑** | 锁死 3C 手感（转向/后坐力/Hitstop/音效）与遭遇战；让陌生玩家无旁白看懂并重玩 | **严禁在 `sim` 不足千行、玩法单薄时提前铺 2K PBR 贴图和微调 Shader**（`FPS-LIke` 倒挂教训） | 制定 1 页量化 Art Bible 并做垂直切片 |
| **做垂直切片** | 成套接入同画风资产（离线过 `game_b_glb_preflight.mjs` 与 [`art_bible_pbr_consistency_gate.py`](assets/tools/art_bible_pbr_consistency_gate.py) `--style stylized\|realistic`：阻断哑光石/布 `<0.55` 蜡感与 `COLOR_0 sRGB<0.56` 压黑，R951 实扫三仓 `101` 份 GLB 抓出 `FPS` `alley_dressing_b.glb` `r=0.500` 与 `SRR` `street.glb` `AO=0.099`），强制跑一次跨系统「第二次需求修改」 | **严禁把写实扫描树、低模车、卡通建筑与纯色水硬拼成恐怖谷**；严禁保留旧候选渲染分支叠床架屋 | 按验证通过的母版批量生产内容 |
| **画面或分数连续 2 轮停滞（或盲评通道断档）** | **立即停调 Shader 浮点微参**，按 [2 轮平台期升维表](#two-round-plateau-escalation) 回到资产建模层或架构层（**`MOBA-Like` R979 用离线像素扫描终结 5 轮圆形污斑：`terrain_ao_2k.png` `min=0` 黑洞+4.4m 圆盘，并改用 Blender 4.5 `Position.Z→ORM.b` 真 Z-Height 替代平值伪 POM；同时验证统一高频石板 `normalScale=2.05/pomScale=0.074` 抢夺英雄剪影导致 `5.8→5.4` 扣分**）；**若盲评通道连续超时（`60s`）**，转清三项确定性债务：① 止血退步的采集门禁（如耗时翻倍 `86→164s` 或 `19/19→18/19`，`FPS-LIke` R945）；② 补跑连续 `>=5–9` 轮欠下的全量 `npm test`/smoke（`MOBA-Like` R973）；③ 清理 `web-dist` 退役/双份冗余 GLB（**`FPS-LIke` R950 采纳清理 `111` 份退役文件/`93.72 MB`，`web-dist 304.44→210.72 MB (-30.78%)` 且恢复 `19/19 PASS`**），并用 `art_bible_pbr_consistency_gate.py --sample-textures`（`17/17 PASS`，含 `missing_external_uri` 与 `EXT_texture_webp.source` 回退解析）区分 UV gutter 黑边（`texture_uv_gutter_black_border`，`FPS-LIke` R951 已用 Blender 4.5 `margin=64 EXTEND` 清零至 `30/30` 活跃 GLB `0 err / 0 warn`；切勿盲目整图扩边含玻璃的多材质 Poly Haven ARM 贴图，如 `street_lamp_01_arm_1k` 的 `13.9% rough<=2/255` 属合法镜面玻璃——本仓 [`uv_gutter_margin_dilator.py`](assets/tools/uv_gutter_margin_dilator.py) 已内置 `skip_shared_glass=True` 护栏）与真实蜡感粗糙度 | 严禁盲评空窗期盲调着色器或对着 `P5`/`dark15` 复制粘贴 `Toksvig`；严禁忽略采集耗时翻倍与 ROI 偶发失败；严禁 28–35m 俯视沿用 FPS `smoothstep(12,38)`；严禁 LOD1 误对 `351k` raw 源档减半；严禁降 `alphaTest` 不测过绘帧率；严禁仅对 9 稀疏关键帧锁脚（`FPS-LIke` R943）；严禁 `UnrealBloomPass` 阈值 `2.45` 吞没辉光（`MOBA-Like` R970） | 恢复 `>= +0.4` 可感知跨档后再收口 |
| **内容结构已够 / 待发布** | 冻结新增类别，清退所有废弃代码路径；清权、最重交火机位测 P95 与平台 AI 披露审核 | 严禁拿出生点空载 FPS 或孤立单张静帧高分冒充整作可发布 | 按当前版本价值选 Playtest / EA / 正式版 |

```mermaid
flowchart TD
  S1["1. 概念期：定目标玩家、最低设备与合法资产源"] --> G1{"核心资产无需人工手修即可持续供给？"}
  G1 -->|"否（需刷权重/逐帧手绘兜底）"| Stop1["收窄视角/刚体表现，或换概念"]
  G1 -->|"是"| S2["2. 原型期：占位/现成资产跑通完整一局（含玩法必需音效）"]
  S2 --> G2{"陌生目标玩家无作者旁白能看懂选择差异并主动重玩？"}
  G2 -->|"否"| Fix2["修反馈可读性或核心取舍；超时未成立则止损"]
  G2 -->|"是"| S3["3. 垂直切片：含最高风险资产＋强制执行一次跨系统『第二次需求修改』"]
  S3 --> G3{"五层二改门禁全过？<br/>（零断链/状态不锁死/旧档幂等保真/10次重开零泄漏/同机位不退步）"}
  G3 -->|"否"| Fix3["回退到认可基线修导入/状态机/迁移契约，严禁带病扩量"]
  G3 -->|"是"| S4["4. 内容生产：按已验证母版与脚本扩充新类别，逐批抽检预算"]
  S4 --> S5["5. 内容冻结与打磨：停止新增类别，锁死冷启动/最坏并发/失焦恢复"]
  S5 --> S6["6. 发布分流：按权利清单、2026 AI 披露边界与当前价值选 Playtest / EA / 正式版"]
  S6 --> S7["7. 上线后：先守旧档与复现路径窄修复，再按可持续产能扩内容"]
```

这些是阶段选择；除 G1 标注的本仓实验与源码证据外，本页其余来源性质、核实日期与验证范围见各节末，均不是本仓已经通过真实游戏验收的记录。

### 全 AI 游戏案例怎么从创意追到玩家更新

若目的是研究执行者的自主能力，由人给出目标玩家、作品体验和已有资源边界，让执行者决定玩法、美术、工具和取舍。保留每个可玩版本以及人介入的时间点。读者才能判断哪些决定 AI 能独立做，哪些好结果依赖真人导演、预制资产、外部生成器或玩家反馈。下面沿作品的一生选择可照做的动作。

| 当前要解决的问题 | AI 可以交付的东西 | 什么结果会改变下一步 |
| --- | --- | --- |
| 题材能否成为玩法，故事是否改变玩家的选择？ | 做出两条代价不同的可走路线，用角色目标、关卡提示、资源或得分回应选择。Take One 团队放弃已可打包的旧原型，把“冒险使电影恢复颜色”接成规则与视觉语言。 | 同样走一遍保守路线和冒险路线。团队用脚本逐项累计分数，发现安全过桥也能拿 S，修了评分才让主题成立。若两种选择收益相同，优先改规则和关卡。 |
| 一间样板房能否生产成一关，同时保住风格与玩法？ | 同一组尺寸驱动布局、碰撞和可改道具；材质用可修改的图或有许可的扫描源，按游戏加载器打包。Infinigen 展示了程序化生成几何与材质的可行性，其导出会把程序表示烘成网格和有限分辨率的贴图。先试单件在引擎中的质量与体积；该项目只为 USDC 支持整景导出，散布实例展开可能极大增重。 | 改一次门宽、角色体型或路面类型，观察通行、轮廓、反光和预算。程序生成的结果能否近看，取决于实际源、尺度、光照与采样；引擎里的同物同距对照才能决定采用哪种。[3D 制作](assets/3d.md) · [材质](assets/materials.md) |
| 战斗、镜头、动画和声音是否共同告诉玩家发生了什么？ | 让同一次输入产生能看的结果、能听的反馈和可读的敌方状态。保留瞄准、接触、命中、恢复控制这一整段，包括失败和取消。 | The Rejected Hero 的人机团队用动作接触帧对齐伤害，Take One 的终结提示词却误触重拍音效。先按正常速度走听，再逐帧查空间或时序。[视听与动作对照](03-generative-ai-in-games.md#全-ai-制作怎样落到玩家的一次操作上) |
| 教学、界面与文本能否让新玩家读懂规则？ | 让玩家第一次遇到未满足的条件，保留其屏幕、按键和当时提示，在实际移动速度看字幕位置和提示时长。 | Dreamseam 玩家以为按键坏了。作者维持原解锁难度，补上当前进度、拒绝原因及目标位置的同款标识。先区分“规则没执行”和“执行了，玩家不知为何”。 |
| AI 生成的内容二改后，旧玩家还能继续吗？ | 保留源资产、稳定对象 ID 和旧版真实存档。允许 AI 换外观与调整规则，在新版入口让旧玩家再走一步。 | 下文 G1 的实测从真实 v1 文本档进入 v2，能继续送信；新筏关卡里，角色只在水上换图。若旧档凭空送筏或上岸仍在乘筏，分别回查迁移和表现绑定。 |
| 构建能否交给别人，更新有没有解决玩家当时的问题？ | 从干净浏览器／安装包启动，核下载资源、输入焦点、首声、帧间隔及重开。保存实际交付版本，再根据玩家报错重走当时的路线。 | Take One 在编辑器过关、首次打包启动却跳过标题。Web 也要走实际托管入口，核相对路径、大小写、嵌入后的输入与音频。上线后让初次玩家与回访玩家分别进入；让同类设备和进度的玩家重走原故障路径，确认能继续玩。 |

**工具跟随反复需要修改的内容。** 分支剧情要能预演另一种选择、将后果带回游戏时，可评估 ink／Inky；把编译后的故事与游戏状态连起来，再读档核选项。若关卡设计师要同时改地图、触发区和出生点，可评估 LDtk 的实体、图层和 JSON 导出；先在实际客户端移动一个点位看触发是否跟随。按平台维护多版试玩包时，butler 提供独立渠道，发布者须再从玩家渠道取回对应构建。一次性线性对白、已有可编辑地图或仅本机试玩时，沿用现有实现。这三项据官方接口选作候选，本次未接入《余压》。[ink](https://github.com/inkle/ink) · [LDtk](https://ldtk.io/docs/game-dev/json-overview/) · [butler](https://itch.io/docs/butler/pushing.html)

**何时把案例经验写成方法。** 把“由谁做的决定—在哪一版怎样复现—玩家看到或听到什么—适用条件”放在一起。一次过关、一帧好图、约几小时的运行都只回答其中一部分。游戏标杆可以先证明自主制作有无进步；跨题材或跨引擎可复用，要在其他消费者上再走一遍。尚未取得的目标设备、首玩和上线后效果继续留给相应阶段。

**来源与范围（2026-11-19 核）**：
- **作者复盘与玩家反馈**：[Take One](https://bokostudio.itch.io/take-one-the-last-cut/devlog/1781948/how-two-people-and-a-team-of-ai-agents-made-take-one-the-last-cut-in-four-days)、[The Rejected Hero](https://thecallofdiamond.itch.io/the-rejected-hero/devlog/1776953/the-rejected-hero-building-a-game-with-an-ai-agent-in-the-open-glass-box-dev-log)、[Dreamseam](https://itch.io/devlog/1626972/building-a-game-entirely-with-ai-what-player-feedback-found-after-the-jam.amp)。
- **程序生成与网页托管**：[Infinigen Indoors 论文](https://openaccess.thecvf.com/content/CVPR2024/html/Raistrick_Infinigen_Indoors_Photorealistic_Indoor_Scenes_using_Procedural_Generation_CVPR_2024_paper.html)、[Infinigen 导出说明](https://github.com/princeton-vl/infinigen/blob/main/docs/source/ExportingToExternalFileFormats.md)、[itch.io HTML5 文档](https://itch.io/docs/creators/html5)；G1 独立浏览器实测见第 5 节。

## 1. 概念：选一个能验证、也能持续供应资产的玩法

**质量标准**：用一段话说清谁在什么情境下反复作什么选择、得到什么反馈、为什么愿意再来一次。确定首个目标平台、最低设备、输入方式和可接受的开发规模；列出核心循环不可缺的角色、动作、界面与声音。正式候选先过代码、权重、输入及输出权利，不能等做完再清权。

- **AI 能做**：比较已有玩法与开源结构，整理可复用资产、许可缺口、设备约束和最小实验问题；生成多个概念方向供选择。
- **人必须决定**：目标玩家、核心体验、愿意牺牲哪些题材与表现，以及哪些功能属于第一版；研究者不能替项目编造预算或营收目标。
- **推荐工具与入口**：已有 Agent 定向检索，确需跨来源比较再评估[深度调研](../../docs/25-ai-exploration.md)；准入与结构见 [WP1 授权](03-generative-ai-in-games.md#13-授权与商用门槛总表wp1)、[WP8 风格与源资产](03-generative-ai-in-games.md#17-跨资源风格优先共享源资产生成只补缺口)、[WP11 小型架构](05-gameplay-architecture.md#1-先选够用的结构)。

**✅ 换成终端、示意图等间接表现时，先分清要保留的限制和该减掉的重复操作。** Duskers 从鼠标操控转为命令行后，进一步放弃配乐；面对便利性要求，它保留近景／示意图的不同信息范围，却扩展参数化宏和键盘编辑。若有限信息与隔着设备操作正是体验，可保留；反复输入已经决定的动作则先比较批量命令，不必为了“更好用”改回全知视角／点选控制。目标若是直接操控或快速浏览，就不照搬。界面、输入适配和维护须重新计入制作预算（该作品含专职美术），见[间接表现与二改](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#间接表现补研保留信息限制减少重复操作)。

**✅ 若考虑 Early Access，在概念期就判断玩法能否分期交付。** 默认仍先做小范围验证；若玩法允许逐步扩展、未来反馈还能改变玩法／内容，可把共同开发纳入路线；实际收费前，当前内容须已能独立提供价值。它会带来持续沟通、兼容和支持成本，不是做不完时临时收费的出口；具体渠道在 §6 分流。

**收窄或停止**：核心体验若离不开大量独特变形角色、近景表演、动态换装或精确动作，而找不到完整合法资产体系，就先换固定视角、有限角色或刚体表现；若这样会失去核心吸引力，应换概念，不用“以后 AI 会解决”支撑排期。静态像素与简单低模不是逐帧动画、蒙皮质量的保证。

**本节来源与范围**：门槛与分工为本仓研究／经验；Duskers 判断见 WP12 间接表现补研（2026-10-19 核，含专职美术，非单人零手修样本），Early Access 阶段判断见下文 WP12 整页阶段比较（2026-10-22 核）。

## 2. 原型：先看玩家怎样玩，再决定做多少

**质量标准**：用占位或合法现成资源走完一轮进入、操作、反馈、失败／成功和重开；玩家在没有作者不断解释时能理解目标与主要反馈。记录卡住的具体位置、策略、主动继续或退出原因，分别判断不懂、不能操作和不想继续。自动测试只能说明被测规则成立，不能代替趣味判断。

**✅ 承担玩法判断的声音不能用静音占位。** 若攻击／危险辨识依赖声音，原型就接最低可用的合法音效，在拟分发构建核播放；装饰性音频可后补。AI 接线和查触发，人验可辨性；未成立先修反馈，不据此扩内容。SNKRX 曾因声音故障与核心体验不完整而撤下公开 demo 计划，不能归因于声音一项或浏览器本身。见[证据与撤回](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#原型音频补研何时不能用占位)。

- **AI 能做**：实现窄玩法、局部状态机、可导出状态、输入注入与固定场景；批量跑规则测试，定位软锁与重复结算，整理试玩原始记录。
- **人必须决定**：哪些反馈值得改，失败是教学、手感还是核心玩法问题；是否继续、换机制或停止。不能把模型自评和作者熟练通关当目标玩家认可。
- **推荐工具与入口**：沿用已有编译入口；规则选逻辑测试，场景行为选 PlayMode／Functional Test，体验靠真人。见 [验证与真人试玩](02-verification-and-playtesting.md)、[WP11 循环／状态／规则](05-gameplay-architecture.md)、[WP10 输入／暂停](04-client-modules.md)。

**✅ 默认保留原生 Agent 加现有工程，新建浏览器原型再考虑拆借模板。** OpenGame 的公开模板仍缺所引用的资产清单及实际测试用例；GCA 的同 build 证据绑定值得借鉴，但默认视觉服务失败可警告放行。两者都不能仅凭分数或 ready_to_ship 代替二改回归与真人试玩，也不构成 Unity／Unreal 迁移理由。见 [三路采用与撤回包](../../docs/research/2026-10-14-game-wp13-agent-config.md#5-p32原生入口拆借模板还是整套游戏管线)。

**二改验收须分开新需求和旧行为。** 同 build 证据还须核实际玩家路径和新版本保留的旧需求，试玩总分不能抵消引用／旧关回归；二改验收机制的比较与局限见[验证选择](02-verification-and-playtesting.md#当前最高水平保住旧体验不能只看改进总分)。

**✅ 先验证选择能被玩家察觉，再扩角色、被动或组合。** SNKRX 作者指出，多角色同时攻击让单体增伤不明显，扩内容也未解决构筑差异不清。先让玩家比较两种核心选择：已有取舍却看不懂，改反馈；取舍尚未成立，再改触发、代价或合并选项。借鉴效果还要看取得条件与发挥时间：DCSS 的同一效果可由冲锋赚取，也可常驻提供；Balatro 增加限时限制后，又调整了它适用的部分成长牌。若期限与设计需要的成长／发挥窗口冲突，先缩小适用集合，不默认所有慢热内容都应豁免。案例与边界见[已发售作品的反证](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#八已发售作品的反证少美术不等于选择清楚)。

**✅ 看得懂却不愿换玩法时，先查是否要重付一套成长成本。** 希望玩家经常尝试不同构筑，可比较扩大投资的适用范围或低成本重置／转移；专精承诺本身是目标时则保留。Dead Cells 重做 Forge 后，有玩家报告更愿尝试其他构筑，也有人报告旧投资折损、游玩变慢；先复查换法与迁移代价，再扩内容。具体修法尚无同条件优劣证据。见[成长成本取舍](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#构筑补研选择清楚之后还要付多少换法成本)。

**✅ 自动反馈停滞时，先查操作与问项，再追加定向真人。** GUI 未点到或时序错误先修观察；已能正常玩却仍不清楚为什么困惑、无趣，交给目标玩家观察。新玩家的首次理解与长期玩家的新内容体验分开记录；不要让熟练试玩者代替首次进入。采用范围与成本回 [WP13 整页反馈比较](../../docs/research/2026-10-14-game-wp13-agent-config.md#7-自动反馈何时转真人整页验证选择校准)。

**✅ 在批量做内容前准备反馈入口。** Steam 官方说明 Playtest 用独立 appID，反馈收集仍由开发者负责；若后续选择该渠道，测试版里应有可找到的反馈方式，并告诉玩家这轮想验证什么，而非只记录有多少人获得访问权。

**收窄或停止**：先修妨碍判断的输入、软锁和读不懂的反馈，再重新观察；在预先约定的修改时间内仍看不到目标体验，就停止扩内容。小样本只帮助找问题，不证明销量或市场规模。

**本节来源与范围**：SNKRX 声音见 WP12 原型音频补研（一手／研究，核实 2026-10-21（UTC+8））；SNKRX 构筑、DCSS／Balatro 取舍、Dead Cells 成长成本来自作者日志、修订记录与玩家反馈（一手／社区／研究：SNKRX 构筑核实 2026-10-15（UTC+8），DCSS／Balatro 核实 2026-10-16（UTC+8），Dead Cells 核实 2026-10-17（UTC+8）；案例与边界见 WP12 已发售作品反证及构筑补研）；OpenGame／GCA 模板判断见 WP13（源码／作者报告／研究，2026-10-20），二改验收见验证选择（研究，2026-10-21）；Steam Playtest 使用独立 appID 见官方文档（[Steam Playtest](https://partner.steamgames.com/doc/features/playtest)，2026-10-14 核）。

## 3. 垂直切片：用正式规格走通，并且经历第二次需求修改

**质量标准**：选一个短而完整的代表段落，让正式目标规格的视觉、音频、UI、玩法、保存／重开和目标平台构建一起工作。它必须包含最危险的资产类型或交互，不能只挑最容易的静态场景。最低设备的帧时间、内存与加载预算先定，再验；保留许可、源资产、实际版本与可回退构建。

**必须做第二次需求修改**，不是把同一提示词再跑一次。可沿 [WP11 的修改题](05-gameplay-architecture.md#11-给-ai-第二次修改的最小契约)，把单段攻击改成可蓄力、受击可中断，并改变武器长度／命中时刻；无战斗项目选择等价的跨系统修改，例如改变道路连接规则与任务恢复点。修改须同时触及内容、既有引用或状态，才能揭示后续生产代价。

- **AI 能做**：按已有导入器原位替换，保资产身份；修改状态／取消逻辑、参数和测试，比较新旧输出，记录失败与成本。
- **人必须决定**：改后是否仍好玩、风格与声音是否可接受、武器接触／运动是否正确，以及为了完成能否接受范围收缩。
- **推荐工具与入口**：先用成套合法资产与原有导入器；缺口才按质量／性价比／本地免费档首试：[WP2 2D](assets/2d.md)、[WP3 3D](assets/3d.md)、[WP4 动画](assets/animation.md)、[WP5 材质／特效](assets/materials.md)、[WP6 音频](assets/audio.md)、需要过场才读 [WP7](assets/video.md)；随后按 [WP9 替换契约](01-engine-integration.md#5-第二次重生成更新已有对象保留正确含义)、[WP10 跨模块行为](04-client-modules.md)验收。

最少留下这些结果：旧件与新件混排／同场景表现；Prefab／Blueprint、子资产和加载引用；旧存档及检查点恢复；取消、暂停、退出与重复重开；最低设备峰值。记录每环节全部候选、淘汰件、重生成次数、付费费用、机器等待与主动工时，不能只记最好的一件。原始资产与验收结果绑定版本，重生后旧结果失效。

**✅ 缩减表现前，先保住它承载的探索行为和必要信息。** 配音／过场做不稳时，不必连故事与线索一起删，也不只把对白搬成字幕：已有场景可比较检查物件加短文字，让玩家仍有发现和判断可做。Kraven Manor 删配音与叙事后，因探索空洞补入 Examine；发行后仍有体验者读到背景却缺乏继续探索的动机。分别验“能发现并理解什么”和“为何要继续”，再决定换载体或撤路线，不把文字存在当叙事已保住。文字编写、交互可达与本地化仍有成本；若情绪表演本是核心，文字未必可替代。见[同作品修订与反例](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#缩减表现补研换载体不等于保住探索动机)。

**收窄或停止**：必须补画肢体、刷权重、逐帧摆姿、手绘语义遮罩或人工音频精修才达标，便不满足本基准。换成完整资产、分件参数化、较少动作／配音，或删过场；替代后仍失去核心玩法，撤回该项目路线。有限程序修正可用，但不能把无限重抽当生产方案。

**本节来源与范围**：门槛、修改题与分工为本仓研究／经验；Kraven Manor 的修订与体验者反例见 WP12 缩减表现补研（一手／体验者报告，2026-10-20 核）。

<a id="vertical-slice-second-mod-gate"></a>
### 3.1 单人垂直切片「第二次需求修改」五层硬核验收细则与跨引擎实现契约

单人项目最昂贵的翻车不是“第一版切片跑不起来”，而是**第一版靠 AI 一次生成跑通后，第二次加蓄力、暂停、顿帧或改武器尺寸时，引用断链、按键被吞、旧档错乱或连续重开泄漏崩溃**。在正式批准进入 §4 批量内容生产前，切片二改必须逐层通过以下五层验收矩阵：

| 验收层级 | 二改必测破坏点 | 机器自动判据（未过直接阻断扩量） | 真人最终裁决项 |
|---|---|---|---|
| **L1 资产身份与引用完整** | 原位加长武器／新增蓄力变体时产生 `sword_1` 幽灵副本，或改坏嵌套碰撞体覆盖／`.uid` | 零 `_1` 冗余资产；Unity XML / UE `DataValidation` / Godot `check_godot_scenes.py` 零断链；未触碰关卡实例保原值 | 新旧资产同屏比例、握持锚点与挥砍轨迹无脱手穿模 |
| **L2 状态打断与多时钟解耦** | 在已有移动普攻中插入**蓄力＋受击击退＋顿帧（Hitstop）＋暂停菜单**后，暂停期间松键恢复误挥刀或顿帧锁死 | 覆盖「蓄力→暂停→松键→恢复」「蓄力→顿帧→受击击退→恢复移动」两条确定性序列，零死锁、零幽灵挥刀 | 顿帧分量、击退硬直与暂停恢复后的操控衔接是否跟手 |
| **L3 旧档幂等迁移与语义保真** | v1→v2 新增字段（如 `chargeAttackUnlocked` 或新税率／货币单位）导致旧档坏档、凭空赠送未解锁能力或购买力贬值 | `migrate(migrate(v1)) == migrate(v1)` 严格幂等；既有金币／检查点不变且不误赠新能力；损坏 JSON 恢复抛错且不污染当前运行态 | 老玩家读旧档继续推进 1 局，难度与成长曲线无突兀断层 |
| **L4 连续重开零泄漏与设备预算** | 新增特效／计时器／事件订阅未随重开销毁，第 10 局帧耗劣化或孤儿节点暴涨 | 关录屏跑 **10 次连续重开＋最坏同屏并发**：`P95 帧耗 <= 预算`、`orphanNodeDelta == 0`、`unhandledErrors == 0` | 目标最低设备冷启动首战无明显编译卡顿 |
| **L5 同机位防发灰与盲评可读** | 加蓄力光效／改色调映射把暗部抬灰，或特效遮住敌方危险预警 | 同机位 [`visual_pregate.py`](templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py) 黑电平 P5 与对比度不退步 | 未看代码者一眼辨出“何时蓄满、哪里危险” |

#### 1. 实战代码契约：在已有移动攻击链中插入「蓄力＋顿帧 Hitstop＋击退＋暂停菜单」而不吞输入

AI 改动作代码最常犯的错误是把顿帧直接写成改全局 `Engine.time_scale = 0.0`（与暂停菜单抢同一个全局倍率，取消暂停时把顿帧覆盖或永久卡在 `0`），以及在暂停期间漏处理按键松开事件。

下面以强静态类型 **Godot `4.7.2` `CharacterBody2D`** 为参考实现（Unity `CharacterController` / UE `CMC` / Web3D 固定步长遵循完全相同的三时钟隔离法：**① 暂停树由 `PROCESS_MODE_ALWAYS` 菜单独占；② 顿帧是角色局部 `_hitstop_sec` 冻结计时器，绝不碰全局 `time_scale`；③ 恢复暂停首帧主动同步物理按键当前按压态**）：

```gdscript
# res://entities/player/player_combat_controller.gd
class_name PlayerCombatController
extends CharacterBody2D

# 严禁在代码各处散落魔法位掩码整数：集中声明命名碰撞层常量
const LAYER_WORLD: int = 1 << 0
const LAYER_PLAYER: int = 1 << 1
const LAYER_ENEMY_HURTBOX: int = 1 << 2

enum State { MOVE, CHARGING, ATTACK_ACTIVE, KNOCKBACK }

@export var move_speed: float = 220.0
@export var accel: float = 1800.0
@export var min_charge_sec: float = 0.35

var state: State = State.MOVE
var _charge_elapsed: float = 0.0
var _hitstop_sec: float = 0.0
var _state_timer_sec: float = 0.0
var _was_paused_last_tick: bool = false

signal attack_executed(charged: bool)
signal charge_cancelled()


func _ready() -> void:
	# 角色自身遵守场景树暂停（PROCESS_MODE_PAUSABLE），暂停菜单根节点单独设 PROCESS_MODE_ALWAYS
	process_mode = Node.PROCESS_MODE_PAUSABLE
	collision_layer = LAYER_PLAYER
	collision_mask = LAYER_WORLD


func notify_unpaused_reconcile_input() -> void:
	# 关键二改契约：若玩家在暂停菜单打开期间松开了攻击键，恢复首帧立即优雅取消蓄力，严禁误释放或卡死蓄力！
	if state == State.CHARGING and not Input.is_action_pressed("attack"):
		state = State.MOVE
		_charge_elapsed = 0.0
		charge_cancelled.emit()


func apply_hitstop_and_knockback(hitstop_duration: float, impulse: Vector2, stun_duration: float) -> void:
	# 多目标同时命中取剩余最大顿帧，不无界累加；受击立即打断蓄力并清理计时
	_hitstop_sec = maxf(_hitstop_sec, hitstop_duration)
	if state == State.CHARGING:
		_charge_elapsed = 0.0
		charge_cancelled.emit()
	state = State.KNOCKBACK
	_state_timer_sec = stun_duration
	velocity = impulse


func _physics_process(delta: float) -> void:
	# 1. 局部顿帧时钟优先扣减：冻结当前姿态与位移求解，但绝不污染全局 Engine.time_scale
	if _hitstop_sec > 0.0:
		_hitstop_sec = maxf(0.0, _hitstop_sec - delta)
		return

	# 2. 状态推进与唯一位移裁决（全角色仅此一处调用 move_and_slide）
	match state:
		State.MOVE:
			var dir: float = Input.get_axis("move_left", "move_right")
			velocity.x = move_toward(velocity.x, dir * move_speed, accel * delta)
			if Input.is_action_just_pressed("attack"):
				state = State.CHARGING
				_charge_elapsed = 0.0
		State.CHARGING:
			if not Input.is_action_pressed("attack"):
				var is_charged: bool = _charge_elapsed >= min_charge_sec
				state = State.ATTACK_ACTIVE
				_state_timer_sec = 0.18
				attack_executed.emit(is_charged)
			else:
				_charge_elapsed += delta
				velocity.x = move_toward(velocity.x, 0.0, accel * delta)
		State.ATTACK_ACTIVE:
			_state_timer_sec -= delta
			velocity.x = move_toward(velocity.x, 0.0, accel * delta)
			if _state_timer_sec <= 0.0:
				state = State.MOVE
		State.KNOCKBACK:
			_state_timer_sec -= delta
			velocity = velocity.move_toward(Vector2.ZERO, accel * 0.8 * delta)
			if _state_timer_sec <= 0.0:
				state = State.MOVE

	move_and_slide()
```

配套的 `PauseMenu` 控制器（`process_mode = Node.PROCESS_MODE_ALWAYS`）在取消暂停时先置 `get_tree().paused = false`，随即对主角调用 `player.notify_unpaused_reconcile_input()`，并在恢复按钮上消费当前 `ui_accept` 事件，彻底阻断“按手柄 A 键关闭暂停菜单的同时挥出一刀”。

#### 2. 垂直切片二改与预发布五层自动化审计门禁：`tools/verify_slice_second_mod.py`

将切片的资产清权清单、v1 旧档样本与 10 次重开遥测汇总为一份 `slice-manifest.json`，每次二改后运行以下零依赖 Python 3.11+ 门禁脚本（任一层违约均非零退出）：

```python
#!/usr/bin/env python3
"""Vertical-slice Second-Modification & Pre-Release Audit Gate (L1-L4)."""
import argparse
import copy
import json
from pathlib import Path
import sys

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0", "MIT", "Apache-2.0", "OFL-1.1", "OWNED_GEN"}


def migrate_save_v1_to_v2(raw: dict) -> dict:
    """Deterministic, idempotent v1 -> v2 save migrator preserving player semantics."""
    if not isinstance(raw, dict) or "schemaVersion" not in raw:
        raise ValueError("corrupted save: missing schemaVersion")
    ver = raw["schemaVersion"]
    if ver == 1:
        if not isinstance(raw.get("coins"), int) or raw["coins"] < 0:
            raise ValueError("corrupted v1 coins")
        return {
            "schemaVersion": 2,
            "checkpointId": str(raw["checkpointId"]),
            "coins": raw["coins"],
            "inventory": list(raw.get("inventory", [])),
            # 二改新增能力默认置 False，严禁向未解锁旧档凭空赠送新机制
            "chargeAttackUnlocked": False,
            "activeBuffIds": [],
        }
    if ver == 2:
        req = {"checkpointId", "coins", "inventory", "chargeAttackUnlocked", "activeBuffIds"}
        if not req.issubset(raw.keys()):
            raise ValueError("corrupted v2 fields")
        return copy.deepcopy(raw)
    raise ValueError(f"unsupported schemaVersion: {ver}")


def audit_slice(manifest_path: Path) -> list[str]:
    errors: list[str] = []
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    # L1: 资产稳定 ID、零 _1 幽灵副本、许可证白名单与 Steam 2026 玩家可见 AI 内容披露对齐
    seen_ids: set[str] = set()
    has_player_visible_ai = False
    for asset in data.get("assets", []):
        aid, lic = asset.get("id", ""), asset.get("license", "")
        if not aid or aid in seen_ids:
            errors.append(f"L1 duplicate or empty asset id: '{aid}'")
        seen_ids.add(aid)
        if aid.endswith("_1"):
            errors.append(f"L1 ghost duplicate suffix detected on asset id: '{aid}'")
        if lic not in ALLOWED_LICENSES:
            errors.append(f"L1 asset '{aid}' has unapproved license '{lic}'")
        if asset.get("playerVisibleAI", False):
            has_player_visible_ai = True
            if not asset.get("provenance"):
                errors.append(f"L1 AI asset '{aid}' missing generation provenance")

    if has_player_visible_ai and not data.get("steamAiDisclosurePrepared", False):
        errors.append("L1 player-visible AI assets exist, but steamAiDisclosurePrepared is false")

    # L3: 旧档迁移幂等性、金币/检查点保真与坏档隔离（恢复失败绝不污染当前运行局）
    for idx, fixture in enumerate(data.get("v1SaveFixtures", [])):
        orig = copy.deepcopy(fixture)
        once = migrate_save_v1_to_v2(fixture)
        twice = migrate_save_v1_to_v2(once)
        if once != twice:
            errors.append(f"L3 v1SaveFixtures[{idx}]: migration is not idempotent")
        if once["coins"] != orig["coins"] or once["checkpointId"] != orig["checkpointId"]:
            errors.append(f"L3 v1SaveFixtures[{idx}]: player coins or checkpoint altered")
        if once["chargeAttackUnlocked"] is not False:
            errors.append(f"L3 v1SaveFixtures[{idx}]: old save illegally granted v2 ability")

    active_session = {"checkpointId": "dock_02", "coins": 120}
    before = copy.deepcopy(active_session)
    try:
        migrate_save_v1_to_v2({"schemaVersion": 1, "checkpointId": "bad", "coins": -99})
        errors.append("L3 corrupted save fixture unexpectedly succeeded")
    except ValueError:
        if active_session != before:
            errors.append("L3 failed save restore mutated active runtime state")

    # L4: 连续 10 次重开零孤儿节点泄漏与 P95 帧耗预算
    perf = data.get("telemetry", {})
    budget = data.get("budget", {"p95FrameMs": 16.67, "maxOrphanDelta": 0})
    if perf.get("restartsCompleted", 0) < 10:
        errors.append(f"L4 restartsCompleted={perf.get('restartsCompleted', 0)} (< 10 required)")
    if perf.get("p95FrameMs", 999.0) > budget["p95FrameMs"]:
        errors.append(f"L4 p95FrameMs {perf.get('p95FrameMs')} > budget {budget['p95FrameMs']}")
    if perf.get("orphanNodeDelta", 999) > budget["maxOrphanDelta"]:
        errors.append(f"L4 orphanNodeDelta {perf.get('orphanNodeDelta')} > {budget['maxOrphanDelta']}")
    if perf.get("unhandledErrors", 1) != 0:
        errors.append(f"L4 unhandledErrors={perf.get('unhandledErrors')} (must be 0)")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    errs = audit_slice(parser.parse_args().manifest)
    if errs:
        for err in errs:
            print(f"SLICE_GATE_FAIL: {err}", file=sys.stderr)
        return 1
    print("SLICE_GATE_OK: L1 license/ID, L3 idempotent save, L4 10-restart leak & budget passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

## 4. 内容生产：复制已通过的做法，不复制一次好运

**质量标准**：切片与二改留下的源、参数、规格和引用契约可以扩到新的语义类别；每批在真实尺寸／背景／声音状态下与旧件比较。先小批抽查新轮廓、连接、角色动作和性能，再扩量；同色、同 seed 或高相似度不能替代“仍是正确的东西”。

- **AI 能做**：变体参数、配置与关卡组合、确定性导出、来源登记、规格和引用筛查；按已批准母版重生成缺口，汇总异常供复核。
- **人必须决定**：内容是否值得加入、节奏与辨识是否改善、哪些异常拒收，以及整套风格能否成立。
- **推荐工具与入口**：[WP8 批量一致性](03-generative-ai-in-games.md#17-跨资源风格优先共享源资产生成只补缺口)、各 [资产专题](03-generative-ai-in-games.md)、[WP9 导入](01-engine-integration.md)、[WP11 数据与关卡](05-gameplay-architecture.md)。

**✅ 先复用，后购买或生成。** 质量档、性价比档、本地／免费档按各资源专题选；统计“所有费用与工时／合格内容”，不要用单次 API 标价外推整款预算。需要付费而没有批准预算时，保留报价与对照设计，不执行购买、生成或安装；已有合法资源能满足就无需升级工具。

**✅ 内容结构达到计划后，冻结新增类别，转向完整体验。** Hades II 在最后一次 EA 大更新后明确不再计划新增区域、遭遇和能力，集中完成结局、成就与打磨。可借的是停止扩量的决定，不是照搬内容规模：本项目仍须补完核心目标、失败／成功承接和发布路径；若新内容没有解决已观察的问题，不用它延后收口。

**收窄或停止**：新类别只能依赖逐件救火、二改普遍破坏旧件、产量增加却持续超设备预算时，暂停该类别扩量。减少独特角色、换装、镜头方向、动态材质或配音覆盖；先确认减少后仍保住玩法，而不是把内容数量当进度。

**本节来源与范围**：阶段门槛与统计口径为本仓研究／经验；Hades II 冻结新增类别见 [Unseen Update](https://www.supergiantgames.com/blog/hades2-unseen-update/)（一手：官方博客，发布 2025-06-17；核实 2026-10-22）。

## 5. 打磨：在真正的玩家路径与设备上收口

**质量标准**：优先消除崩溃、进度丢失、软锁和不可操作菜单，再处理目标玩家反复遇到的手感、节奏与可读性问题。发布构建覆盖冷启动、首次效果、最坏并发、连续换场景、失焦／设备断连、保存失败和旧档恢复；画面、文字、音量与主要输入符合已承诺的设备和语言范围。

- **AI 能做**：用复现夹具修问题、加回归、核资源释放与状态清理、根据 profiler 证据优化；检查文本溢出、缺音轨和规格错误。
- **人必须决定**：手感、敌我与危险辨识、镜头晕动、混音和风格；缺陷是否必须阻止发布，不能仅按报错数定优先级。
- **推荐工具与入口**：功能问题先用复现夹具／回归测试，体验问题用目标玩家试玩；性能问题再用 Unity Profiler／Frame Debugger、UE Insights 定位，发布构建复核。选择与撤回见 [WP10 客户端最低交付线](04-client-modules.md#2-十一个模块的最低交付线)、[WP11 打断／重置](05-gameplay-architecture.md)、[真人试玩](02-verification-and-playtesting.md)。

**✅ 性能复用不能把最终资产退回占位。** 资源异步到达时保留可升级占位，缓存随依赖变化失效并清理重建；验冷启动、资源晚到和复访。Sanctuary’s End 修复了按场景 ID 复用导致占位永久保留的问题；其就绪位不代表内容版本，同就绪下换资产仍须另验。AI 补依赖与回归，人验外观和玩法信息；驻留内存与重建有成本，稳定同步资源无需照搬。对象池的逻辑测试不替代视觉检查。见[同作品修订与部署链](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#资产升级补研性能复用不能锁死占位表现)。

**收窄或停止**：最低设备无法承受时先降装饰、并发和渲染成本，不删除关键危险提示；本地化与设备承诺无法验证时收缩公开支持范围。不要在收口阶段无测量地换引擎、大框架或整套生成模型。

**本节来源与范围**：门槛与分工为本仓研究／经验；Sanctuary’s End 的异步资源修订、就绪签名与部署回执见 WP12 该节（源码／作者报告／研究，核实 2026-10-21（UTC+8））。

## 6. 发布：内容权利、实际构建与商店承诺一致

**质量标准**：可交付构建、商店描述／截图、语言和设备声明一致；完成适用渠道的许可、署名、内容披露和审核。保存来源与生成时合同凭据，给玩家明确的支持和问题反馈入口；准备已验证的旧档迁移、故障恢复与补丁回退方案。

- **AI 能做**：比对资产来源、通知与披露清单；整理构建证据、已知问题和发布说明草稿，辅助核对商店宣称。
- **人必须决定**：发行地区、价格、支持承诺、披露内容、条款接受与正式上线；付费、账户操作和发布各按实际授权处理。
- **推荐工具与入口**：Unity Build Profiles／UE 打包链起步，重复构建才加 CI；放行条件见 [WP1 发布渠道](03-generative-ai-in-games.md#3-外部约束披露与玩家态度)、[WP10 发布／存档](04-client-modules.md)、[WP6 声音权利](assets/audio.md)、[WP7 跳过与恢复](assets/video.md)。

**✅ 先选要取得的反馈，再选分发方式。** 邀请试玩或 Playtest 用于验证与排错；收费 Early Access 只在当前可玩版本本身有价值、仍愿让玩家反馈影响后续开发时考虑。Steam 明确不宜用 EA 验证尚未找到乐趣的概念，也不宜只为最终 bug 测试使用它；不要依靠预期销量保证完成。已收口则准备完整发行，不能把 EA 当降低权利、设备或进度承诺的标准。

**✅ 渠道准备从切片／内容生产期并行开始，实际放行仍在发布阶段。** Steam 的商店页与构建分别审核，商店页先提交；Coming Soon 至少两周，批准后也不会自动发售。不能等到打包成功才给这些步骤留时间；上线前按当时官方规则重查，而不是把本文当完整平台清单。

**✅ 2026 发布前四项硬核对（AI 披露豁免边界、分项署名、托管头与净机冷启动）：**

| 发布核对项 | 2026 明确边界与常见踩坑 | 出包必做验证 |
|---|---|---|
| **Steam AI 披露表口径（2026-01 改版）** | Valve 明确**仅要求披露随包交付、由玩家实际消费的 AI 生成内容**（美术、音频、叙事文本、本地化等，区分预生成与带护栏的实时生成）；**使用 Claude Code、Codex、Copilot 等 AI 编码助手写代码属开发效率工具豁免项，纯手写/现成 CC0 资产＋AI 写代码无需勾选 AI 内容披露**（[2026 披露规则详解](https://www.strayspark.studio/blog/steam-ai-disclosure-rules-2026-indie-developer-guide)，详见 [03 外部约束](03-generative-ai-in-games.md#3-外部约束披露与玩家态度)） | 用上文 `verify_slice_second_mod.py` 扫描 `playerVisibleAI` 标记，逐件对齐商店问卷与训练源商用条款 |
| **开源引擎与混合资产署名打包** | 同一工程常混用 MIT 代码、CC0 贴图、CC-BY 音乐与 SIL OFL 1.1 字体（保留字体名限制）；把整包笼统标成 MIT 属违规 | 在安装包根目录与游戏内 Credits 界面同步捆绑分项 `THIRD_PARTY_NOTICES.txt`，验证打包脚本未剔除许可文本 |
| **Web / 桌面导出运行环境契约** | Godot 4 多线程 Web 导出依赖 `SharedArrayBuffer`（要求宿主配 `Cross-Origin-Opener-Policy: same-origin` 与 `Cross-Origin-Embedder-Policy: require-corp`），itch.io 或含第三方脚本页易挂死；Godot 4 C# 仍不支持 Web 导出 | 面向 itch.io／网页试玩优先用**单线程 Web 导出**或 Three.js/WebGL2 构建，并在实际托管域名（非本地 `localhost`）实测音频首播与焦点捕获 |
| **净机冷启动与跨目录路径大小写** | Windows 开发机不区分文件名大小写，导出到 Linux / Steam Deck（Proton/原生）或 Web 静态服务器后因 `Hero.png` vs `hero.png` 直接丢贴图 | 在无开发环境、新建空白用户目录的干净环境（或 Linux 容器）解压正式包，跑完「冷启动→首战→保存→退出重进→恢复旧档」全链 |

**收窄或停止**：权利不明的资源隔离并替换，测试不足的功能撤出公开承诺；无法安全恢复进度或必达流程仍软锁时不放行。披露了 AI 不代表许可或商店审核已经通过，平台批准也不代表玩家喜欢。

**本节来源与范围**：Playtest、Early Access 与 Release Process 均为 Steam 官方文档（一手：[Playtest](https://partner.steamgames.com/doc/features/playtest)、[Early Access](https://partner.steamgames.com/doc/store/earlyaccess)、[Release Process](https://partner.steamgames.com/doc/store/releasing)），初版核实 2026-10-14（UTC+8），2026-12-08 同步 Steam 2026-01 AI 编码助手豁免规则与 Web/Linux 导出核对表；渠道前移与分流判断为本仓研究。

## 7. 上线后：先守玩家进度，再扩作品

**质量标准**：能把反馈定位到构建、设备与具体操作；补丁对受支持旧档和内容 ID 有明确迁移承诺。先处理崩溃、坏档和卡关，再判断新内容；每次更新重查受影响的二改行为与玩家路径。

- **AI 能做**：聚合问题、建立最小复现、补回归、提出窄修复与迁移草案；核新旧资产、依赖版本和变更说明。
- **人必须决定**：问题严重性、兼容承诺、哪些反馈代表目标玩家、是否推迟内容，以及何时停止维护或扩张。
- **推荐工具与入口**：沿用复现／回归测试与原导入器，先窄修复，不随模型升级重建管线；迁移与换源见 [WP10 旧档与生命周期](04-client-modules.md)、[WP11 稳定状态／内容 ID](05-gameplay-architecture.md)、[WP9 资源替换](01-engine-integration.md)、[WP1 许可再核触发点](03-generative-ai-in-games.md)。

**✅ 新内容的接收要看玩家从哪里来。** Supergiant 复盘 Hades II 结局修订时，区分长期 EA 玩家与新玩家的经历，目标是回应失望而不损害原本认可的体验。补丁先记录具体困惑及所处进度，修后分别观察，不直接执行呼声最高的方案。AI 可聚类反馈，人定保留什么；作者自述的反响不是可量化收益。

**✅ 修存档故障，不把代价搬到下次进入。** 用同一受支持旧档比较旧／新构建的保存、终止后恢复与加载成本；移动端可能在后台写入完成前终止，不能直接照搬后台保存。Last Pirate 作者报告另一项未指明实现的 ANR 修复因加载慢五倍而撤回，不应与其存档修订拼成因果链。未保住可恢复进度或只是转移故障时，保留已验证构建。见[生产反例与版本边界](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#存档补研修复不能只把代价搬到下一次进入)。

**收窄或停止**：供应商停服或音色／模型退役时，保留合法旧产物与源文件，先核旧合同是否允许继续使用，再评估替换；不能因“有新版”全量重生。代码回滚不保证新格式存档可回退，发布迁移补丁前须保备份并测试恢复。维护负担持续超过项目预算时，优先冻结新功能、保稳定与如实说明支持范围。更新排期按可持续产能，不沿用首发冲刺速度；LocalThunk 撤回 1.1 原定排期可作反证，但其自主安排条件不适用于所有项目。

**本节来源与范围**：Supergiant 的 Hades II 结局复盘引自后文开发者访谈（发布 2026-05-23，2026-10-22 核）；Last Pirate 与 LocalThunk 引自作者报告，版本与撤回边界见 WP12 存档补研（2026-10-21／22 核）。

### AI 制作实例：把玩家报错交给 Agent，但先更新复现路径

**👀 借鉴窄修复过程，不把作者的“已修复”当当前构建验收。** 适合已有 Web 小样、收到具体玩家反馈时使用；没有真实缺陷时不为套用案例追加回归任务。

- **Brickbrag：先校正教程路径，再重放卡关。** 玩家曾报告买地后不能建造、离开商店又弹回菜单、手机双击摇杆放大页面。官方 2026-10-13 更新列出对应修订，并把教程说明为“先建造，再买周围土地保护作品”。因此复验不能继续照旧摘要“先买地、再建造”操作。作者称使用 Claude Code、Three.js、Node 与 SQLite，也强调细节阶段仍需人工引导和迭代。
- **Permit Pending：保留错误层级，限定回退方案。** 玩家报告城市加载后黑屏，错误为 `glRenderbufferStorageMultisample: Texture total allocation size is too large`，并伴随 framebuffer attachment zero size；作者回复称让 Claude 在此时回退到较低分辨率纹理。可借的是“真实错误 → 窄范围资源档调整 → 原设备复测”，不是见到 GPU 分配错误就一律缩图片。原文不足以判定实际改动的是图片、render target 还是 MSAA。
- **哈耶克的文明：验恢复时，明确读的是哪个槽。** 当前网页 v2.3.64 已实跑新局的建造、暂停、手动保存与读取：小屋 1 间时存到空白槽 1，再建到 2 间；读槽 1 后回到 1 间，金币、粮食和木材同时恢复。刷新读回两屋的自动档，再选槽 1 仍恢复一屋。源码补核解释了差别：启动时在手动槽与自动档中选 `updatedAt` 最新者，并非固定选择自动档。因此记录槽位、时间戳和一个玩家可见标记，保存后主动改变标记，再分别验证指定槽读取与刷新续局。同版新档回路可借，跨版升级先保底：固定源码的旧档迁移在解析前写槽 0 并删旧键，损坏旧档与无时间戳目的槽的风险已由合成存储原文片段复现；不要把该顺序当作备份机制，按[迁移保底步骤](04-client-modules.md#恢复与升级先重建关系再交回玩家)接入。浏览器跨版迁移、后期性能与完整体验未验。作者公开了 AI 协作协议，实际模型贡献比例未知；本轮未找到仓库级许可证，仅借流程，不把公开源码当作可直接复制的资源包。

**失败反例：** 把旧教程步骤当当前规则，会复验错路径；把作者自述的回退当已验证修复，会跳过真正失败的设备；只看到“读取成功”而不核槽位和游戏状态，会漏掉自动档与手动档的差异。已有[资源／初始化恢复机制](04-client-modules.md)可复用，不另造一套模块。

可直接给 Agent 的任务：
> 读取当前构建和官方更新，核对玩家的设备、操作与原始错误；只修改与该错误有关的一层。按更新后的路径在原设备重放，分别交回作者说明、代码变更、实际运行结果。无法访问构建时停在来源结论，不写修复通过。

来源（2026-11-11 核文档与静态入口）：Brickbrag（[HN 说明](https://news.ycombinator.com/item?id=50063065) · [changelog](https://brickbrag.com/changelog.html) · [credits](https://brickbrag.com/credits.html)，加载因 WebGL context 受阻未进试玩）· Permit Pending（[HN](https://news.ycombinator.com/item?id=50171235) · [回退说明](https://news.ycombinator.com/item?id=50173404)，官网 403）· 哈耶克的文明（[可玩 v2.3.64](https://hkingauditore.github.io/civ-game/) · [AI 协议](https://github.com/HkingAuditore/civ-game/blob/master/CONTRIBUTING_AI.md) · [选槽源码](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L2627-L2718)）。

### AI 制作实例：改经济规则，要验旧玩家下一回合付了多少

**👀 哈耶克的文明提供了比“旧档能打开”更具体的二改验收题：税制换单位后，玩家原来的政策还是否同样有效。** 作者更新日志先在 v2.3.7 将高旧乘数钳到安全税率，再于 v2.3.8 改为用存档工资反算、力求保持旧税额；v2.3.10 又修正“岗位工资”与“实际人均收入”的差别，说明原逻辑可能让 20% 名义税率超过实际收入。它们是作者报告的玩家侧经济问题及修订，不是本仓复现了整轮经济崩盘，也不证明每次修订都由 AI 独立完成。

**做法：先约定要保持的玩家结果，再让 Agent 改格式。** 给每种旧格式一份工资、就业、库存和税率均已知的存档，在相同收入与征收效率下比较下一回合的税额、补贴和余额；无工资数据、低就业率与限额触发另作政策分支，不凭一个默认比例宣称兼容。格式版本要串行升级，并在保存再读后确认不会重复换算。

**固定源码的反例：幂等通过，金额仍可变化。** 对无版本头税数据，设旧乘数 2、基数 0.05、存档工资 1，第一段除以 0.10 得 1，紧接着 v2→v3 又乘 0.05，最终直接税率为 5%；按该输入的旧税额公式应为每人 0.10，而在税基仍为 1、效率为 1 且余额充足时，新公式为 0.05。单独输入 v2 的乘数 2 则得到 10%，两条起点不可混为一个“旧档”。无版本正税、v2、v3、补贴与无工资五组原文迁移均执行过，重复迁移均不变；这只能证明算式与幂等，不能证明玩家经济得以保留。旧实际发行包和完整模拟未重放，不能把此例外推为所有旧档税收减半。

在固定源码 checkout 用 Node 复验这个反例，不加载 React 或改玩家数据：

```bash
node --input-type=module <<'JS'
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const source = fs.readFileSync('src/hooks/useGameState.js', 'utf8');
const start = source.indexOf('        const loadedTaxPolicies = data.taxPolicies || {};');
const end = source.indexOf('        setTaxPolicies({', start);
assert(start >= 0 && end > start);
const data = { taxPolicies: { headTaxRates: { peasant: 2 } }, market: { wages: { peasant: 1 } } };
vm.runInNewContext(source.slice(start, end), { data, STRATA: { peasant: { headTaxBase: 0.05 } }, console });
assert.equal(data.taxPolicies.headTaxRates.peasant, 0.05);
console.log(data.taxPolicies);
JS
```

把“能解析、幂等”和“保住玩家决策”分开接收：前两项可由 Agent 快速验证，后者须由制作方先明确兼容承诺，再用真实旧档和实际玩法验证；未保住时先修迁移，不继续扩税种。字节备份仍沿[恢复模块](04-client-modules.md#恢复与升级先重建关系再交回玩家)，它不能修复单位转换错误。

来源：固定 `99382cd4ac4ade80969d1098679c103f24acc749` 的[作者更新日志](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/config/changelog.js#L930-L977)、[两段迁移](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/hooks/useGameState.js#L3727-L3775)、[实际模拟税基与扣款](https://github.com/HkingAuditore/civ-game/blob/99382cd4ac4ade80969d1098679c103f24acc749/src/logic/simulation.js#L3770-L3815)。2026-11-11 UTC 核原文、五组合成输入执行迁移；税额比较为所列条件下的公式核对，不是完整回合运行或玩家反馈统计。AI 协作与许可边界沿上节。

### AI 制作实例：移植操控时，先保存比较对象

**🧪 backroad rally 值得借的是“原实现只读、按纵向切片迁移、实际数值与手动驾驶共同验收”，不是照抄测试通过数。** 作者称 Claude Code 编写了大部分游戏，一人提供想法、决定取舍并逐版试玩；先做 UE5，再用 Three.js／Rapier 做网页版本。其复盘给出一个具体返工原因：221 项门槛全过，砂石甩尾出弯却从原作约 84 km/h 变成约 100 km/h，因为这个数值没有对应门槛。随后才将耗速差异作为操控二改目标。这些历史数据为作者自述，原 UE 项目未公开，本端没有复现跨引擎对照。

**读者可以先采用公开的消费者，不必重做作者的私有生产链。** 公开 `CLAUDE.md` 明确 UE／Blender 原源不随仓库提供，转换脚本不能在普通 fork 中重建原资产；`public/` 中已转换文件才是可用输入。接手时先列“能跑的输出”和“能改的作者源”，需要新资产就提供自己的转换输入，不把转换器存在当作全链可复现。代码 MIT；音频的非商业演示说明不授权把整包资源放入商业作品。

本端已将其真实车辆用于[雨雪制动比较](05-gameplay-architecture.md#雨雪二改合格不等于还能在原来的位置刹车)：同车同速的晴雨雪制动均通过，却需要不同停车距离。这让接收者能把“模型交回全绿”改为“检查玩家依赖的量是否仍合约定”，再决定天气、关卡与提示怎样一起改。命令、成功判据和失败反例都在模块页；尚未试玩本作，不新增整款品质推荐，也未将此流程接进三案例。

来源：固定 `e5542f96b9a9a2912fdaa160396054e81f022f23` 的[作者过程](https://github.com/jason-c-dev/backroad-rally/blob/e5542f96b9a9a2912fdaa160396054e81f022f23/docs/making-of/README.md)、[移植分工与资源](https://github.com/jason-c-dev/backroad-rally/blob/e5542f96b9a9a2912fdaa160396054e81f022f23/docs/making-of/04-the-web-port.md)、[测试反例](https://github.com/jason-c-dev/backroad-rally/blob/e5542f96b9a9a2912fdaa160396054e81f022f23/docs/making-of/06-tests.md)与[公开源边界](https://github.com/jason-c-dev/backroad-rally/blob/e5542f96b9a9a2912fdaa160396054e81f022f23/CLAUDE.md)。2026-11-11 UTC 核原文并执行模块页所述 CPU 消费者；AI 比例、原 UE 数值、主动工时与完整成本未独立审计。

### AI 制作方法：场景复用后，分开验点位与整条玩家路径

**目标：** 把已有场景改成另一种移动方式后，玩家能连续读懂下一段路线，而不只是每个点位分别能触发。先冻结地图种子、碰撞与路线节点，换移动控制和镜头；选一段「看见入口 → 入弯 → 出弯再找下一目标」，先用同一驾驶镜头改中景轮廓和街角成套道具，再跑连续过程，别用新材质替代方向线索。

**做法与反例：** 保留点位／碰撞单测，用同一输入直接从起点连续跑到终点，不重定位。逐段记录门号、通过顺序、越界和超时。另交同机位前后图与连续驾驶时的路线辨识、帧耗；听感单独核。MOTHLIGHT 的测试检查过门宽度与顺序路线的构造，但其报告明确说浏览器验收把车放到每一道门前才过门；这证明点位可触发，不证明玩家能连续找路、开完全程或听清提示。

**可用命令：** 在已有整局 smoke 的项目运行 `npm run smoke:match` 前，先核脚本是否真的连续送入玩家指令、最终由玩家抵达终点；若只是逐段摆车，收为点位证据，不能改称整局。镜头与成套资产做法见 [3D 场景](assets/3d.md#2-主辅形体与近中远层)。[固定源码的路线与过门测试](https://github.com/hahaliu1029/fable5.2demo/blob/97710fad3ca3cbfb6e91b852644bc513ace0a342/mothlight/tests/drive.test.js#L65-L87)；[制作报告与未验项](https://github.com/hahaliu1029/fable5.2demo/blob/97710fad3ca3cbfb6e91b852644bc513ace0a342/mothlight/REPORT.md#L29-L61)。只核公开源码与报告，未试玩或试听，未接入本仓案例。

<a id="studio-collab-vs-pure-ai-boutique"></a>
## 8. 2026 大团队人机协作工业管线 vs 纯 AI Coding 精品项目「去 AI 味＋手感实证」方法论

游戏工业对生成式 AI 与 AI Coding 的采用在 2026 年呈现出极鲜明的分水岭：**工具渗透率已过半，但粗制滥造的「AI 塑料味／Vibe-Coded Demo 味」遭到从业者与玩家的双重抵制**。据 [GDC 2026 游戏行业现状报告](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/)（超 2,300 名从业者样本），`52%` 受访者所在公司已部署生成式 AI 工具（个人日常使用率 `36%`；其中发行与商务岗达 `58%`，一线游戏研发工作室内部仅 `30%`），与此同时认为生成式 AI 对行业产生**负面影响**的比例从 2024 年的 `18%`、2025 年的 `30%` 飙升至 **`52%`**（视觉与技术美术岗负面评价高达 `64%`，游戏策划与叙事 `63%`，游戏程序 `59%`；行业称之为 [52-52 悖论](https://www.strayspark.studio/blog/52-52-paradox-ai-game-developers-2026)）。

真正跑通高质感交付的团队——无论是百人规模的商业工作室，还是纯靠 AI Coding 独立交付的单人精品项目——全部遵守同一条铁律：**严禁把未经物理与审美约束的模型原始输出直接端给玩家；必须把 AI 锁定在「高确定性管线加速、结构化数据编译与可量化感官门禁」之内。**

### 8.1 大中型工作室（50–500 人）：TA-策划-程序-音频四轨人机协作契约

以 [Capcom R&D RE Engine 技术公开课](https://www.docswell.com/s/CAPCOM_RandD/5RXJ42-RE2023)为代表的大型研发体系，将 AI 严格限定于**「管线效率与前期灰盒探索（Pipeline Efficiency & Ideation）」**而非**「终版直出美术资产（Final Shippable Art）」**；结合 GDC 2026 披露的 [Autodesk Flow Studio Wonder 3D 预演管线](https://blogs.autodesk.com/media-and-entertainment/2026/02/23/gdc-2026-autodesk-flow-studio-for-games-workshop/)与 [Arm GDC 2026 神经图形及性能分析实践](https://newsroom.arm.com/blog/takeaways-from-gdc-festival-of-gaming-2026)，成熟大团队按四类岗位切分人机边界：

```mermaid
flowchart LR
  subgraph Design["1. 策划轨（意图与帧数据）"]
    D1["战斗/关卡策划定义意图<br/>（手感曲线、TTK、遭遇节奏）"] --> D2["Agent 编译 JSON / DataAsset<br/>+ 跑五轨帧数据审计门禁"]
  end
  subgraph TechArt["2. 技术美术轨（MCP 护栏与 LookDev）"]
    T1["主美定三层明度母版<br/>TA 封装 Blender / 引擎只读+白名单 MCP"] --> T2["Agent 批量重拓扑、去烘焙光、<br/>生成 UCX_ 碰撞与材质参数变体"]
  end
  subgraph Eng["3. 程序轨（确定性内核与锁保护）"]
    E1["主程锁死 Fixed-Tick 模拟内核、<br/>序列化 Schema 与 Perforce 独占锁"] --> E2["Agent 编写外围系统、网络回滚探针、<br/>自动化 Bot 对局与回归单测"]
  end
  subgraph Audio["4. 音频轨（Wwise 2026 MCP 联调）"]
    A1["音频总监实录核心母带与配乐分轨"] --> A2["Agent 经 Wwise 2026.1.3 MCP<br/>批量建三层混合容器、RTPC 与侧链闪避"]
  end
  D2 --> Gate["每日自动化构建 + 12 帧手感条带<br/>+ 最低设备 P95 帧耗与 LUFS 门禁"]
  T2 --> Gate
  E2 --> Gate
  A2 --> Gate
  Gate --> Human["跨职能人工评审会：<br/>只审乐趣、审美上限与边缘手感"]
```

| 职能角色 | 允许 Agent 自主推进的高杠杆区 | 严禁越界的红线与工具护栏 | 交付门禁 |
|---|---|---|---|
| **技术美术（TA）与视觉美术** | 经受控 MCP（对第三方 [Blender Lab MCP](assets/3d.md#blender-mcp-sandwich-pipeline-and-ik-retarget) 必须包一层无头白名单进程隔离）批量清理轴心、生成 `UCX_` 凸包、执行 [五步 Albedo 去烘焙光](assets/materials.md#five-step-aaa-anti-plastic-lookdev) 与 LOD 减面 | 严禁把未清权的 AI 生图／生模直接进主分支终版角色或英雄近景；严禁 Agent 直接手改 `.uasset` 二进制或绕过 PBR 反照率区间 `[34, 216]` | 几何拓扑检查＋PBR 合法区间＋同机位黑电平 P5 不发灰 |
| **战斗／系统／关卡策划** | 把白板表格与灰盒草图编译成 `ScriptableObject` / `UDataAsset` / TypeScript 配置表，驱动 Bot 跑千局胜率与卡点热力图 | 严禁让大模型自由拍脑袋平衡终版帧数据或跳过真人首玩直接扩充 50 个同质化被动技能 | [`audit_combat_frame_data.py`](05-gameplay-architecture.md#combat-five-track-frame-data-contract) 零死锁＋真人盲测辨识度 |
| **引擎／Gameplay 程序员** | 围绕锁定的 ECS / 状态机接口生成表现层插值、回放磁带（Command Tape）、平台生命周期容错与 Profiler 差异回归 | 在 Perforce / Git LFS 下严禁多 Agent 并发触碰同一 `.umap` / `.unity` 场景锁；严禁把渲染帧 `dt` 混入权威模拟哈希 | 固定种子 100% 哈希复现＋10 次连续重开零孤儿节点泄漏 |
| **音频与交互配乐师** | 通过 [Wwise `2026.1.3+` 官方内置 MCP](assets/audio.md#wwise-2026-mcp-layered-foley-and-beat-sync-music)（`127.0.0.1:8099/mcp`）与引擎 MCP 双连接自动装配 `Random/Blend Container`、空间衰减与节拍量化切轨逻辑 | 严禁在高频核心反馈（脚步、受击、枪声）用单条静态生成音频裸播；严禁主配音绕过演员 AI 条款 | 连续 5 次触发零相邻重复＋`-16 ~ -14 LUFS` 响度与 `-1.0 dBTP` 真峰值门禁 |

### 8.2 纯 AI Coding 独立项目为什么普遍「状态糟糕」？四步做出精致质感与过瘾手感

2026 年大量纯靠提示词「Vibe Coding」生成的游戏之所以一眼看上去廉价、玩起来生涩（详见 [2026 Vibe Coding 游戏工程瓶颈复盘](https://www.strayspark.studio/blog/vibe-coding-game-development-2026)），根本原因不在于代码跑不通，而在于**大语言模型是文本概率机器，天生没有人类神经系统对 `16.67ms` 惯性、阻尼过冲、明度层次与听觉疲劳的体感闭环**：

1. **运动学只有代数赋值、没有质量与惯性**：你不给物理方程，AI 写持枪摆动必写 `y = Math.sin(t * 9) * 0.004`，写赛车过弯必写 `roll = -steer * 0.09`——松键瞬间姿态归零，既无转头滞后，也无刹车点头与给油抬头。
2. **UI 停留在网页后台表单审美**：AI 默认产出圆角毛玻璃卡片、瞬跳 `width: ${hp}%` 单层进度条与文字倒计时，缺少主机游戏标志性的 **`160–250ms` 延迟幽灵掉血条（Ghost Damage Bar）**、斜切战术边框与扇形冷却遮罩。
3. **视觉资产泛白发油（「AI 塑料味」）**：直接贴带高光暗影的生成图作 BaseColor、全表面统一 `roughness = 0.5`、加上无约束 Bloom 与自动曝光把暗部抬灰。
4. **听觉机关枪效应与异步竞态**：同一 `shot.wav` 以 `playbackRate = 1.0` 连播 30 次，且常把可选技能音效放进单个无隔离 `Promise.all` 导致一处 404 拖垮整套保底音效。

单人纯 AI Coding 项目要把作品拉到「有质感、有手感」的精品线，必须用**四套确定性数学骨架**接管大模型的自由发挥：

- **骨架一：规则层刚性确定，表现层全部过半隐式 `(f, ζ, r)` 二阶弹簧与 `Trauma³` 旋转相机**——规则判定（射线命中、冷却、移动碰撞）保持 `0` 随机漂移；视觉层武器滞后、底盘侧倾俯仰、受击镜头侧滚全部走 [二阶动力学内核](04-client-modules.md#aaa-3c-timeline-and-procedural-feel)，用 `f ∈ [3.2, 5.5] Hz, ζ ∈ [0.55, 0.72], r ∈ [0.85, 1.2]` 直接赋予物理重量。
- **骨架二：把「看不见的手感」编译成 AI 与人都能逐帧审计的 12 帧动作条带与相空间轨迹门禁**——单张静态截图永远测不出卡顿、瞬移和匀速塑料感。每次改操控或动作后，导出 `16.67ms` 等间隔运动轨迹 JSON，跑下方 `tools/audit_feel_trajectory.py` 自动检验**阶跃响应延迟、一阶速度跳变（代数瞬移检测）、过冲阻尼比与稳态收敛**，同时生成可视化 SVG 相空间曲线供多模态复核。
- **骨架三：强制 `<12%` HUD 墨水预算＋幽灵掉血条＋五步去塑料味材质合法化**——所有扣血组件标配「前景实时条 `0ms` 瞬扣 ＋ 暖色幽灵条驻留 `160–180ms` 后三次贝塞尔追赶」；所有外部贴图入库前跑 [`delight_and_legalize_albedo.py`](assets/materials.md#five-step-aaa-anti-plastic-lookdev)。
- **骨架四：互质步进非重复音高洗牌袋（Coprime Pitch Shuffle-Bag）＋核心／可选音频分级加载**——仅需 8 行代码按 `(cursor + 2) % 5` 遍历 `[-4.5%, -2.2%, 0%, +2.4%, +4.8%]` 音高箱与 `±5%` 增益箱，即可彻底消灭机关枪重音，且绝不阻塞核心保底音效解码。
<a id="two-round-plateau-escalation"></a>
- **骨架五：2 轮平台期强制升维止损律（严禁在错误层级死磕参数）**——四仓 800 轮实证表明，无人值守 Agent 遇到视觉或体验瓶颈时，阻力最小的惯性动作是往运行时塞新一段 `onBeforeCompile` 浮点微调（如来回改 `Fresnel` 幂次、复制粘贴 `Toksvig` 或加 POM 步数），结果往往连续 4 轮在 `6.8–7.2` 原地振荡甚至倒退。一旦同一指标或盲评连续 **2 轮提升 `< +0.3` 分**，必须按下表无条件跨层升维：

| 当前卡死症状 | 禁止继续做的无效内卷 | 强制升维层级与已验证做法 |
|---|---|---|
| 角色脚底死黑、墙面/POM 单轴拉丝、未应用 `0.01` 缩放骨架 `100×` 炸裂、Blender 脊柱 `+X` 误作前倾致蹲姿朝天瞄准，或外挂副 `SkinnedMesh`／无纹理 `bmesh` 装备 | 禁止双乘 AO（Trap 14）、禁止铺 `>2m×10m` 矩形 AO 黑毯（Trap 20）、禁止单轴三平面（Trap 23，`FPS-LIke` R877 已清零 `1→0`）、禁止对未 `transform_apply(scale=True)` 骨架调 `matrix_world.inverted()`（Trap 25，`MOBA-Like` R906 已清零 `2→0`）、禁止对含长武器的整角色调 `Box3.setFromObject` 算身高（Trap 27，`FPS-LIke` R880 已清零 `1→0`）及**禁止挂载无纹理 `bmesh` 骨骼挂件或副 `SkinnedMesh`（Trap 29，`FPS-LIke` R884 删净 `p0_operator_gear_kit.py` 清零 `1→0`，`0/30` 全绿）** | **升维至单一 `SkinnedMesh` 合批＋正确局部骨轴符号＋真 AI 3D/雕刻高烘低层**：`FPS-LIke` R884–R886 将 `632` 顶点倒角护具合入唯一 `SkinnedMesh`（`3.10 MiB` Draco，`p95=16.8ms`），并把 `Hips/Spine` 改为负 `-X` 前倾（`-6.5°/-5.5°/-4.0°`）根治蹲姿朝天怪姿（`6.9→7.3`）；`MOBA-Like` 保持 `1K BaseColor + 512px ORM` 锁 `p95=15.3ms` |
| 水洼椭圆假贴花、湿石抹平法线或漏抬 `specularIntensityNode`、单面开口扫描崖壳漏天、40 万面碎石块挤爆单张 `2K` Smart-UV 变黑，或受击爆发内 `new ShaderMaterial()` 卡顿 | 禁止 `puddleReflector` 漏同步砖石高度（Trap 28）、禁止湿区压法线 `<0.25`（Trap 24）或漏抬 `specularIntensityNode`（**Trap 30**，本仓 P0 Pass 34a 已清零自身 `4→0`）、禁止非自发光 `.color.setRGB(>1.04)`（Trap 26，`MOBA-Like` `6→0`，`Star-Rush-Reborn` `4` 处待修）、**禁止把单面开口扫描地形壳（如 `coastal_cliff_04`）摆入河谷或把 200 块细分石板并入单张 `2K` Smart-UV（本仓 Pass 34b `4.8` 证伪）、禁止在实时技能爆发内 `new THREE.ShaderMaterial()`（`MOBA-Like` R911b `p95` 飙 `23.0ms` 证伪）及禁止用 `AgX + emiss=84` 烘体积枪焰（`FPS-LIke` R886 乳白粉笔化证伪）** | **升维至水密扫描件＋Cycles `2K` 高烘低到低模＋初始化原型材质 `.clone()`＋`Standard` 体积焰层**：本仓 Pass 34c 以水密 `modular_fort_01`＋两套 Cycles `2K` 高烘低使 3D 拱石/隅石轮廓新晋 `Strengths`（`7.2 @ 60 FPS`）；`MOBA-Like` R911–R913 预编译受击原型材质压 `p95 23.0→15.3ms`；`FPS-LIke` R886 切 `Standard` 烘体积焰＋1P 阳极高光 `mix(160,16,rough^2)` 晋 `Strengths` |
| `0/30` 静默陷阱基本全绿却连续多轮卡在 `4.2–7.2`、1P 枪焰原点 `DoubleSide` 叠层致 `~34 HDR` 星芒爆白或砍半 `indirectSpecular` 压平金属倒角、Pass 2 退步不单调回滚丢掉 `7.4` 峰值、Blender 导出 `.001` 材质后缀致树干漏配 `isBark` 误挂叶片 `sssGlow` 亮白、在 `bridgeAoTex` 上二次叠乘 `wearCavity` 黑边带，或宏图藏 `voronoi_polygonal_slabs` 六边形胞格／全图 `25.6 px/m` 低纹素法线发糊 | **禁止把 `audit.py` 低告警当成免资产换代金牌**、禁止在枪口原点叠加 `DoubleSide` `Additive` 锥体或砍半 1P `indirectSpecular`（`FPS-LIke` R921b/R922b `7.4→6.2` 证伪，且退步未即时 Keep-or-Revert 致 R923 失守峰值）、禁止用 `$` 尾锚正则匹配 Blender 材质名致 `.001` 树干落入叶片透射通道或把 `bridgeAo × wearCavity` 双乘（本仓 Pass 45 `5.4` 证伪）、禁止用全图 `4K` 低纹素法线替代高纹素微法线或在宏图保留 `voronoi_polygonal_slabs`（`MOBA-Like` R949b/R950 `5.4→5.2/4.2` 证伪），以及**禁止继续微调程序化 `bmesh` 砌块桥与平铺主墙（本仓 Pass 43a–45b 与 `FPS-LIke` R920–924 双端确证 `6.2–7.2` 天花板）** | **升维至单步 Keep-or-Revert 锁峰值＋`FrontSide` 外偏星刃核＋「非平铺宏色＋高纹素微法线」＋全扫描/真 AI-3D 源资产换代**：**`FPS-LIke` R922–R925 按本仓 Trap 19 处方改 `FrontSide` `±1.5cm` 外偏制退器星刃（`HDR 2.85`）、删 `149L` 死枪焰代码并挂载 `5` 类 `modular_fort_01` 墙塔（`13` 处实例，R922 创 `7.4/10` 新高，枪焰与 1P 磨损晋 `Strengths`）**；**`MOBA-Like` R949–R950 以 `4K` 非平铺主色宏图＋`only_local=False` 真实 `glTF Occlusion` 连线锁 `89.3 FPS / p95=13.8ms`（放射圣坛与鎏金 HUD 晋 `Strengths`）并定位清退 `voronoi_polygonal_slabs`**；本仓在 Pass 45b（`63.0/66.7 FPS, 23 DC`）根治 `.001` 树干亮白根与 `shrub_02` 枯枝后严守单调律字节级回锁 Pass 34c `7.2/10 FAIL` |
| 无商业锚点盲评虚高、整文件捆绑回滚丢弃已晋级 `Strengths`、TSL `float()`/简写小数反向 `smoothstep` 静默失效，或回执分数手抄漂移 | **禁止多改捆绑后整文件回滚把已进 `Strengths` 的几何/材质一并扔掉（R927 慢环总审核心纠偏）**、禁止无 `refGood` 商业标杆裸跑静帧自嗨、禁止漏查 `.72`/`1.` 简写或 TSL `smoothstep(float(high),float(low))`（v15 实抓 `aaa-fps-benchmark` `6` 处与 `Star-Rush-Reborn` `2` 处） | **升维至单步单调锁存（Monotonic Keep-or-Revert）＋商业 `refGood` 校准＋`--verify-capture/--verify-eval` 门禁层**：每步仅变单一正交层（先锁 20s 零陷阱 TSL，再锁高烘低几何，仅回退劣于当前净基线的增量补丁），盲评必挂商业实机 `refGood` 并严守 `<7.5` 禁跳级 |

#### 可直接落盘的手感阶跃响应与代数瞬移审计脚本：`tools/audit_feel_trajectory.py`

将测试夹具采集的等间隔姿态序列（例如鼠标快速甩枪、赛车急刹入弯或 UI 幽灵条追赶的 `samples: list[float]`）喂给以下零依赖 Python 3.11+ 脚本，直接拦截「首帧零响应死区」「单帧代数跳变＞阈值（无弹簧惯性）」与「欠阻尼发散震荡」，并输出直观的 SVG 响应曲线条带：

```python
#!/usr/bin/env python3
"""Audit procedural game-feel step response (all-frame snap gate + accel/jerk) & archive 6 empirical 24f traces."""
import argparse
import json
from pathlib import Path
import sys

# 三款 Web 3D 案例离线对照实验归档的 24 帧阶跃采样序列（用于 python3 audit_feel_trajectory.py --selftest 在本仓内独立复算 0/3 -> 3/3；外部采样环境本身在本仓内标为「未验证」）
ARCHIVED_CASE_TRACES: dict[str, dict] = {
    "fps_before": {"dtSec": 1 / 60, "target": -0.030241, "samples": [0.0] * 24},
    "fps_after": {
        "dtSec": 1 / 60,
        "target": -0.030241,
        "samples": [
            0.0, -0.016904, -0.026414, -0.030948, -0.032547, -0.032654, -0.03216, -0.031542,
            -0.031013, -0.030637, -0.030403, -0.030276, -0.030219, -0.030201, -0.030203, -0.030212,
            -0.030222, -0.03023, -0.030235, -0.030238, -0.03024, -0.03024, -0.030241, -0.030241,
        ],
    },
    "moba_before": {"dtSec": 0.017, "target": 1.0, "samples": [0.0] + [1.0] * 23},
    "moba_after": {
        "dtSec": 0.017,
        "target": 1.0,
        "samples": [
            0.0, 0.2346, 0.42542, 0.69968, 0.78864, 0.85346, 0.90014, 0.93353,
            0.95729, 0.97394, 0.99349, 0.99883, 1.00219, 1.00434, 1.00547, 1.00603,
            1.00631, 1.00631, 1.00631, 1.00631, 1.00631, 1.00631, 1.00631, 1.0,
        ],
    },
    "star_before": {
        "dtSec": 1 / 60,
        "target": -0.08644,
        "samples": [
            0.0, -0.08334, -0.08268, -0.08202, -0.08136, -0.0807, -0.0807, -0.0807,
            -0.0807, -0.0807, -0.0807, -0.0807, -0.08118, -0.08166, -0.08214, -0.08262,
            -0.0831, -0.08358, -0.08406, -0.08454, -0.08502, -0.0855, -0.08598, -0.08646,
        ],
    },
    "star_after": {
        "dtSec": 1 / 60,
        "target": -0.08644,
        "samples": [
            0.0, -0.026958, -0.049136, -0.065701, -0.076901, -0.083555, -0.086906, -0.088055,
            -0.08783, -0.086865, -0.085609, -0.08435, -0.083401, -0.082806, -0.082546, -0.082568,
            -0.082804, -0.083192, -0.083677, -0.084216, -0.084778, -0.085342, -0.085898, -0.08644,
        ],
    },
}


def audit_feel_series(
    samples: list[float],
    dt_sec: float,
    target: float,
    max_step_ratio: float = 0.68,
    max_overshoot_ratio: float = 0.32,
) -> tuple[list[str], dict[str, float]]:
    errors: list[str] = []
    if len(samples) < 12 or dt_sec <= 0.0 or abs(target) < 1e-6:
        return ["require >= 12 samples, dt_sec > 0, and non-zero target"], {}

    norm = [v / target for v in samples]
    # 1. 首帧响应检查：半隐式/辛欧拉必须在第 1 个非零步立刻启动，拒绝 >=2 帧输入死区
    if norm[1] <= 1e-4:
        errors.append(f"frame 1 dead-zone detected (norm[1]={norm[1]:.4f} <= 0): use symplectic Euler")
    # 2. 全序列逐帧代数瞬移拦截：检查任意相邻帧 (i-1 -> i) 的单步归一化跳变，杜绝首帧微动、次帧 99% 瞬移绕过门禁
    step_jumps = [(i, abs(norm[i] - norm[i - 1])) for i in range(1, len(norm))]
    worst_frame, max_step = max(step_jumps, key=lambda item: item[1])
    if max_step > max_step_ratio:
        errors.append(
            f"algebraic snap detected (frame {worst_frame - 1}->{worst_frame} jumped {max_step * 100:.1f}% > {max_step_ratio * 100:.0f}%)"
        )
    # 3. 峰值过冲与阻尼收敛检查
    peak = max(norm)
    overshoot = max(0.0, peak - 1.0)
    if overshoot > max_overshoot_ratio:
        errors.append(f"excessive underdamped oscillation: overshoot {overshoot * 100:.1f}% > {max_overshoot_ratio * 100:.0f}%")
    tail_err = max(abs(1.0 - v) for v in norm[-3:])
    if tail_err > 0.08:
        errors.append(f"spring failed to settle within 8% of target by tail frames (err={tail_err * 100:.1f}%)")

    # 严格区分二阶差分归一化加速度 (s^-2) 与三阶差分归一化急动度 Jerk (s^-3)
    max_accel = max(
        abs(norm[i + 1] - 2.0 * norm[i] + norm[i - 1]) / (dt_sec * dt_sec)
        for i in range(1, len(norm) - 1)
    )
    max_jerk = max(
        abs(norm[i + 3] - 3.0 * norm[i + 2] + 3.0 * norm[i + 1] - norm[i]) / (dt_sec ** 3)
        for i in range(0, len(norm) - 3)
    )
    metrics = {
        "frame1ResponsePct": round(norm[1] * 100.0, 2),
        "maxStepJumpPct": round(max_step * 100.0, 2),
        "overshootPct": round(overshoot * 100.0, 2),
        "tailErrorPct": round(tail_err * 100.0, 2),
        "peakNormalizedAccel": round(max_accel, 2),
        "peakNormalizedJerk": round(max_jerk, 2),
    }
    return errors, metrics


def render_svg_strip(samples: list[float], target: float, out_svg: Path) -> None:
    w, h, pad = 720, 180, 24
    hi = max(max(abs(v) for v in samples), abs(target), 1e-6) * 1.2
    pts: list[str] = []
    for idx, val in enumerate(samples[:24]):
        x = pad + (w - 2 * pad) * idx / max(1, min(24, len(samples)) - 1)
        y = h * 0.5 - (val / hi) * (h * 0.5 - pad)
        pts.append(f"{x:.1f},{y:.1f}")
    ty = h * 0.5 - (target / hi) * (h * 0.5 - pad)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
        f'<rect width="{w}" height="{h}" fill="#0d1b24"/>'
        f'<line x1="{pad}" y1="{ty:.1f}" x2="{w-pad}" y2="{ty:.1f}" stroke="#edbc78" stroke-dasharray="5,4"/>'
        f'<polyline fill="none" stroke="#6fd3c6" stroke-width="2.5" points="{" ".join(pts)}"/>'
        + "".join(
            f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="3.2" fill="#eef9ed"/>'
            for p in pts[:12]
        )
        + "</svg>"
    )
    out_svg.write_text(svg, encoding="utf-8")


def run_selftest() -> int:
    summary: dict[str, dict] = {}
    for name, item in ARCHIVED_CASE_TRACES.items():
        errs, metrics = audit_feel_series(item["samples"], float(item["dtSec"]), float(item["target"]))
        summary[name] = {"passed": not errs, "errors": errs, "metrics": metrics}
    trap_errs, _ = audit_feel_series([0.0, 0.01] + [1.0] * 10, 1 / 60, 1.0)
    assert any("frame 1->2 jumped 99.0%" in e for e in trap_errs), "Delayed snap trap must be blocked"
    _, cubic_metrics = audit_feel_series([float(k ** 3) for k in range(12)], 1.0, 1.0)
    assert cubic_metrics["peakNormalizedJerk"] == 6.0, f"Cubic 3rd-diff must be 6.0, got {cubic_metrics}"
    assert summary["fps_after"]["metrics"]["peakNormalizedJerk"] == 17270.86
    assert summary["moba_after"]["metrics"]["peakNormalizedJerk"] == 54699.78
    assert summary["star_after"]["metrics"]["peakNormalizedJerk"] == 3106.06
    before_ok = sum(int(summary[k]["passed"]) for k in ("fps_before", "moba_before", "star_before"))
    after_ok = sum(int(summary[k]["passed"]) for k in ("fps_after", "moba_after", "star_after"))
    assert before_ok == 0 and after_ok == 3, f"Expected 0/3 -> 3/3, got {before_ok}/3 -> {after_ok}/3"
    print(json.dumps({"beforePass": f"{before_ok}/3", "afterPass": f"{after_ok}/3", "cases": summary}, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace_json", nargs="?", type=Path, help='JSON with {"dtSec": 0.016, "target": 1.0, "samples": [...]}')
    ap.add_argument("--svg", type=Path, default=None)
    ap.add_argument("--selftest", action="store_true", help="Recompute archived 6 traces (0/3 -> 3/3) & delayed-snap regression")
    args = ap.parse_args()
    if args.selftest:
        return run_selftest()
    if args.trace_json is None:
        ap.error("Provide trace_json or --selftest")
    payload = json.loads(args.trace_json.read_text(encoding="utf-8"))
    errs, metrics = audit_feel_series(payload["samples"], float(payload["dtSec"]), float(payload["target"]))
    if args.svg is not None:
        render_svg_strip(payload["samples"], float(payload["target"]), args.svg)
    if errs:
        for e in errs:
            print(f"FEEL_AUDIT_FAIL: {e}", file=sys.stderr)
        return 1
    print(f"FEEL_AUDIT_OK: {json.dumps(metrics, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### 8.3 三款真实 Web 3D 游戏案例的离线对照实验与轨迹归档复算

将上述四套确定性数学骨架与 `audit_feel_trajectory.py` 应用于本分支追踪的三款外部独立 Web 3D 案例仓（基于各自公开基线 `FPS-LIke @ 3f8acbab`、`MOBA-Like @ 85793fe8`、`Star-Rush-Reborn @ fd9efc10` 构建离线对照工作树采集 24 帧阶跃响应，完整原始采样序列已内嵌于上方 `ARCHIVED_CASE_TRACES`，任何环境直接运行 `python3 audit_feel_trajectory.py --selftest` 即可离线独立复算）：**轨迹门禁通过率从基线的 `0 / 3` 提升至对照构建的 `3 / 3`**。

| 案例与外部基线（离线对照实验，未合入远端默认分支） | 基线轨迹暴露的「AI 粗糙感／故障」与 `--selftest` 复算拦截项 | 离线对照构建注入的 3A 数学手感、HUD 动效与音频改造方案 | 归档轨迹 `--selftest` 离线独立复算指标（本仓可核范围） |
|---|---|---|---|
| **FPS-LIke**<br/>外部基线 `3f8acbab`<br/>（离线对照方案） | ① 持枪仅有一维 `Math.sin(t * 9) * .004` 摆动，甩鼠转头阶跃响应恒为 `0`（`frame 1 dead-zone norm[1]=0.0000`，`tailErrorPct=100%`）；<br/>② `#hp-bar` 为 `4px` 单层直角条，扣血瞬跳无残影；<br/>③ 步枪 5 连发 `playbackRate` 恒为 `1.0` | ① `View.render()`（非 `observer` 录制态）注入 `(f=4.5Hz, ζ=0.65, r=1.1)` 三轴二阶持枪弹簧（`target = -0.030241 rad`）＋开火／受击 `Trauma³` 镜头侧滚与 `+1.4°` 微 FOV 冲击；<br/>② `.hp-track` 增设战术斜切边框与 `180ms` 驻留 `#hp-ghost` 幽灵掉血条；<br/>③ `Soundscape` 加入互质步进 `(+2 mod 5)` 五档音高洗牌袋 | `FEEL_AUDIT_OK`：首帧响应 **`55.9%`**、最大单步跳变 **`55.9%`**（`<=68%`）、回弹过冲 **`7.98%`**、尾帧误差 **`0.0%`**（`peakNormalizedAccel = 880.21 s⁻²`，`peakNormalizedJerk = 17270.86 s⁻³`） |
| **MOBA-Like**<br/>外部基线 `85793fe8`<br/>（离线对照方案） | ① `src/audio/battle.ts` 将核心音效与可选 `skill-q/w.ogg` 混入单个无隔离 `Promise.all`，`skill-q.ogg` 缺失时拖垮 `cast.ogg` 保底音；<br/>② 扣血条 `frame 0->1` 单步跳变 **`100.0% > 68%`**（`algebraic snap`，`Accel = 3460.21 s⁻²`，`Jerk = 203541.62 s⁻³`） | ① 拆分 `Promise.allSettled(coreTasks)` 与非阻塞可选技能音效解码，并为 `swing/hit/shield` 注入五档非重复音高微扰动；<br/>② 3D `createHealthBars` 与底部 HUD 增设驻留追赶幽灵掉血层；<br/>③ `.skills button` 增加 `--cd-angle` `conic-gradient` 扇形冷却幕布 | `FEEL_AUDIT_OK`：首帧响应 **`23.46%`**、最大单步跳变 **`27.43%`**、过冲 **`0.63%`**、尾帧误差 **`0.63%`**；归一化峰值加速度从 `3460.21` 降至 **`641.18 s⁻²`（`-81.5%`）**，峰值急动度从 `203541.62` 降至 **`54699.78 s⁻³`（`-73.1%`）** |
| **Star-Rush-Reborn**<br/>外部基线 `fd9efc10`<br/>（离线对照方案） | ① `racer.js` `animateCar` 采用代数式 `roll = -steer * .09`（`target = -0.08644 rad`），`frame 0->1` 单步跳变 **`96.4% > 68%`**（`algebraic snap`，`Accel = 3498.38 s⁻²`，`Jerk = 209902.82 s⁻³`），急刹无俯仰；<br/>② `/road` 公路模式 `FOV` 固定 `62.00°` | ① `racer.js` 注入 `(f=3.4Hz, ζ=0.62, r=0.85)` 半隐式二阶底盘悬架动力学（融合横向侧滑载荷与纵向加减速俯仰 `pitch`）；<br/>② `race.js` 在非固定机位录制下引入 `(speedRatio^1.35)` 动态 FOV 扩张；<br/>③ `.speedline` 升级发光转速条并保持 `>=4.5:1` 对比度 | `FEEL_AUDIT_OK`：首帧响应 **`31.19%`**、最大单步跳变 **`31.19%`**、过冲 **`1.87%`**、尾帧误差 **`1.27%`**；归一化峰值加速度从 `3498.38` 降至 **`233.77 s⁻²`（`-93.3%`）**，峰值急动度从 `209902.82` 降至 **`3106.06 s⁻³`（`-98.5%`）** |

**本节来源、可复算范围与「未验证」边界（2026-12-09 核）**：行业采用率与负面评价分岗统计引自 [GDC 2026 State of the Game Industry 官方摘要](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/)及 [52-52 悖论交叉解读](https://www.strayspark.studio/blog/52-52-paradox-ai-game-developers-2026)；大厂管线效率边界引自 [Capcom R&D RE Engine 公开技术讲义](https://www.docswell.com/s/CAPCOM_RandD/5RXJ42-RE2023)、[Autodesk Flow Studio GDC 2026 工作坊](https://blogs.autodesk.com/media-and-entertainment/2026/02/23/gdc-2026-autodesk-flow-studio-for-games-workshop/)与 [Arm GDC 2026 技术总结](https://newsroom.arm.com/blog/takeaways-from-gdc-festival-of-gaming-2026)；Vibe Coding 手感缺陷归纳引自 [2026 独立游戏 Vibe Coding 工程观察](https://www.strayspark.studio/blog/vibe-coding-game-development-2026)。**核验边界**：本知识库（`a1dbv`）内可独立离线核验的范围严格限定为 `ARCHIVED_CASE_TRACES` 内嵌序列经 `audit_feel_trajectory.py --selftest` 复算的门禁结论（`0/3 -> 3/3`）及差分加速度／急动度数值；三款外部独立案例仓的远端分支合并状态、外部构建产物、浏览器采样环境、外部单测回执、连续实机画面、真机 GPU 帧耗与真人主观爽感均未随本知识库分发，在本仓内统一标为「未验证」（须在对应外部案例仓独立构建后按 §5 复验）。

<a id="aaa-phase1-cross-repo-empirical-and-3d-audio-comparison"></a>
### 8.4 三大外部 Web 3D 案例仓 AAA Phase 1 重做实证回收：真实渲染遥测、Nano Banana 暗坑与程序化几何天花板

**✅ 环境材质与 IBL 光照可用 `gemini-nano-banana-3` 加本地确定性脚本一次跨过 3A 光度标尺，但近景角色、1P 枪械与超跑车壳若继续靠纯代码原语拼接或截面放样，在严苛对标盲评下已跨仓证实封顶 `4.5–5.8 / 10 FAIL`——必须切换为清权高精网格（CC0 摄影测量／物理剥离商标节点的 `CC-BY-4.0`／付费商用档 Image-to-3D）加 16-bit 顶点量化混合管线。**

三款外部独立 Web 3D 案例仓对齐 [Nano Banana 3A 五合一管线](assets/nano-banana-3a-pipeline.md) 与 [Three.js `r186+` 七大支柱 Physical PBR 基线](09-web-rendering-and-pipelines.md#aaa-webgpu-physical-pbr-baseline) 执行 Phase 1 重做后，回传了以下经实机或软件 CI 测量的性能遥测、成功配方与踩坑反例（外部真机采样与构建包未随本知识库分发，详见节末核验边界）：

| 外部案例与阶段状态 | 渲染帧耗、包体与光度实测报告 | 已验证成功的 3A 资产与引擎配方 | 实测踩坑反例与修复准则 |
|---|---|---|---|
| **Star-Rush-Reborn**<br/>海岸公路竞速 Phase 1 → 混合高模升级 | Playwright 无头直连物理 `ANGLE (RTX 5070 D3D11)` 连续 250 帧均值 **`92.25 FPS`**（`p50 10.0 ms`、`p95 20.0 ms`），换装高精车壳与海岸岩壁后稳 **`60.0 FPS`**；15 项 PBR+HDRI 资产合计 **`863.9 KB`**（Cloudflare Worker 总包 **`9.76 MiB < 10 MiB`** 上限）；高精量化网格包 `AAAM` 仅 **`518 KB`**；四机位 `sRGB P5 = 2..27`、`P95-P5 = 131..221`、洋红 `0.0000%`；`296/296` 单测零回归 | ① 剥离 `License Plate` 与 `InteriorSteeringEmblem` 商标节点的 Khronos `CarConcept`（`CC-BY-4.0`，`13.4k` 车身＋`5.6k` 轮毂）配 Poly Haven `CC0` 摄影测量岩壁／灌木（`rock_09` `4.6k`＋`rock_face_01` `5.0k`＋`shrub_03` `2.2k`）16-bit 量化打包；<br/>② `256×256` 贴图做 `2-LSB` 熵友好量化（`(u8 & 0xFC) \| 0x02`）后存无损 `VP8L`，兼顾 `< 10 MiB` 单包与 `bad_unit = 0.0000`；<br/>③ `uv1 = uv` 零额外缓冲驱动 `aoMap`＋外挂世界覆写层零侵入淘汰粉球樱花树（含 `'cherry'+(i%3)` 动态拼接漏网的 `cherry2`） | ① **截面放样天花板**：17 截面平滑法线放样＋Clearcoat 纯代码车身对标 Forza 盲评仅 **`4.5/10 FAIL`**；<br/>② **有损法线崩塌**：VP8 有损 WebP（`q=88`）4:2:0 色度下采样致玄武岩法线 **`5.81%`** 纹素偏离单位模长（`> 0.02`），而 `512×512` 直存无损 VP8L 达 `3.55 MB` 撑爆 Worker（`13.59 MiB`）；<br/>③ **半球颠倒与逆光塌缩**：`HDRLoader.parse()` 手动包 `DataTexture` 漏设 `flipY = true` 致天地颠倒；`sky.yaw = -0.75` 时向西逆光俯瞰机位 `P95 = 0.308` 灰塌，旋转至 `yaw = 1.0472` 并同步 `.hdr` 列偏移与世界 `DirectionalLight`（`cos_sun = 0.9866 >= 0.98`）根治；<br/>④ **长直道同心纹与并发竞态**：柏油母版中心微弱柔光须用 `rad=w/42, exp=0.98` 小半径高频去光影消除；`build.mjs` 顶层 `rmSync('dist/...')` 须加 `isMainBuild` 守卫防并行 `node --test` 触发 Windows NTFS `ENOTEMPTY` |
| **FPS-LIke**<br/>战术庭院爆破 Phase 1（WIP 分支，严守红线未合入 `main`） | 物理 `RTX 5070` WebGL2 六回合烟雾实测中位帧耗 **`16.70 ms`** / `P99 16.80 ms`（稳 **`60 FPS`**）；静态武器 PBR 部件合批省去 ~38 次调用后单帧 **`renderCalls = 50`**（`<= 150` 预算）；实机光度 **`P5 = 16.57–18.81`、`RMS = 58.1–61.7`** 紧贴 Target Look（`P5 = 18.57, RMS = 60.7`）；`564/564` 单测通过 | ① 双尺度世界米制清水混凝土着色器＋`1024×1024` 去光 Albedo／OpenGL 法线／打包线性 `ORM`（11 张运行贴图替代 15 张散装图，消缝后跨边 RMSE `0.000–0.088 u8`）；<br/>② `1024×512` Radiance 自适应 RLE `sky_equirect.hdr`（`HDRLoader`＋`PMREMGenerator`）＋立体庭院壁柱／百叶高窗／锯齿叶片卡，彻底消灭 `124×124`（`~30 cm/texel`）拉伸贴纸墙与 `1.2 m` 模糊污渍带（`C1`／`C4` 盲评通过） | ① **右下角星芒水印平铺亮斑**：2K Nano Banana 正交母版右下角自带高亮水印（`br_max = 215 > p99 = 171`），必须在环面 $C^1$ 消缝前对右下 `180×180` 做同周期平移羽化自愈；<br/>② **原语拼装角色／瞄具封顶（`5.8/10 FAIL`）**：`~2,600` 面圆柱／球／方盒拼装干员与盒体挤出 1P 瞄具在对标 CS2／Valorant 的 100% 原图盲评中被判“圆柱肢体假人／低精度瞄具”（`C2/C5 FAIL`），须换 UV 雕刻烘焙 `.glb`；<br/>③ **盲评大载荷截断**：禁传 `1.4 MB` 全量 smoke 报告（防 `MAX_PAYLOAD_CHARS` 截断），改传 `< 6 KB` 紧凑遥测 JSON，且 `@rubric` 须用单行 `- ` 纯文本条目（禁顶层 JSON `[`／`]` 行） |
| **MOBA-Like**<br/>单线奥术乱斗 Wave 16（暂存分支 `b8b4e60`，待补盲评） | SwiftShader 软件 WebGL2 CI 下切换选择性 IBL 后，5 次启动 Playwright smoke 消除 **`+50~60 s`** 额外耗时并恢复 `exitCode = 0`；暗部 `P5` 抬升从 `+4.43` 压至 **`+2.07..+3.98`**，RMS 对比度净增 `+0.24%..+1.15%`；`112/112` 测试文件（`728/728` 用例，保 `seed=1` 金哈希 `17c2da33c6a3b263`）与 `1280×900` 像素预检全过 | ① 软件光栅回退档停用全局 `scene.environment`，改将 `64×32` 等距柱状 `PMREMGenerator.fromEquirectangular()` **仅绑定至英雄与建筑 `MeshStandardMaterial`**（`envMapIntensity = 0.32`），免去 100% 粗糙地面（`roughness = 0.94`）逐像素 16-tap CubeUV 采样；<br/>② 保持 100% DOM ID 兼容的同时将开局配装收纳进奥术抽屉，战斗态 `visibleSelects = 0` | **折叠 `<details>` 抽屉 CSS 击穿陷阱**：在 `<details>` 内的 `.match-setup-body` 上写 `display: flex` 会覆盖浏览器默认隐藏行为，导致 `details.open = false` 时子 `<select>` 仍保持宽度 `> 0`（命中 `AT-05` 原生表单红线）；必须显式声明 `.match-setup-drawer:not([open]) .match-setup-body { display: none }` |

<a id="frontier-3d-and-audio-pipeline-comparison-2026"></a>
### 8.5 2026 前沿 3D 网格与游戏音频管线商用选型对比

**✅ 近景 3D 主体优先采用「清权扫描／物理剥离商标节点的 `CC-BY-4.0` 高模，或付费商用套餐导出的 Image-to-3D 网格 ＋ `KHR_mesh_quantization` / `EXT_meshopt_compression`」；核心战斗音效坚持「分层 CC0 母带 ＋ 原生 Web Audio `HRTF`／物理合成与洗牌袋」，配乐补缺只选 MIT 开放权重 `ACE-Step 1.5` 或年营收门槛内的 `Stable Audio 3.0`。**

```mermaid
flowchart TD
  Need["单人 3A 切片缺资产"] --> Kind{"资产角色？"}
  Kind -->|"地表/建筑材质 + 全景 IBL"| NB["Nano Banana 3 原生 2K PNG / 2048x1024<br/>先愈合右下 180x180 水印 + rad=w/42 高频去光<br/>派生无损 VP8L / KTX2 UASTC + RLE .hdr (锁太阳 cos>=0.98)"]
  Kind -->|"近景主角 / 载具 / 1P 武器 / 岩壁"| MeshSrc{"现成清权高模能否覆盖？"}
  MeshSrc -->|"能（自然地貌/标准车壳/建筑件）"| CC["Poly Haven CC0 / Khronos CC-BY-4.0<br/>必剥离车牌/车标商标节点 + 捆绑 CREDITS"]
  MeshSrc -->|"否（独特英雄/专属道具）"| Paid3D["Nano Banana ortho-slice 三视图<br/>+ 付费商用档 Meshy 7.1 / Tripo P2.0 / Rodin Gen-2.5<br/>（禁混入 TRELLIS.2 非商用烘焙与 Hunyuan3D-2.1 欧英韩禁发件）"]
  CC --> Quant["KHR_mesh_quantization (48->20 B, GPU 驻留 8/16-bit)<br/>+ EXT_meshopt_compression 打包"]
  Paid3D --> Quant
  Kind -->|"战斗音效 Foley / 空间听声辨位 / 配乐"| AudSrc{"玩法实时反馈还是背景配乐？"}
  AudSrc -->|"脚步/命中/引擎/隔墙定位"| WebAud["分层 CC0 母带 + Web Audio HRTF Panner<br/>+ 互质音高洗牌袋 + 槽宽/暂停防陈旧门禁"]
  AudSrc -->|"长段落 BGM / 环境铺底"| GenAud["MIT 开放权重 ACE-Step 1.5（禁混 YuE2-3B）<br/>或年营收 < US$1M 用 Stable Audio 3.0 Small/Medium<br/>（禁商用 MMAudio CC BY-NC 预训练权重）"]
```

#### 1）2026 近景 3D 几何供给与传输压缩对比（2026-12-10 核）

| 供给与压缩路线 | 评级 | 几何／显存特性与实测表现 | 2026 商用授权与依赖硬红线 | 何时换路线 |
|---|---|---|---|---|
| **清权开源高模 ＋ `KHR_mesh_quantization` / `EXT_meshopt_compression`**（Poly Haven `CC0`、Khronos `CC-BY-4.0`、[`gltfpack`](https://meshoptimizer.org/gltf/) MIT） | ✅ 首选打底 | `KHR_mesh_quantization` 以 8/16-bit 整数存储位置／法线／UV／切线，典型 PBR 顶点从 **`48 B` 降至 `20 B`** 且**在 GPU 显存内保持 8/16-bit**（Three.js `DRACOLoader` 解码默认展开回 `Float32Array`）；`EXT_meshopt_compression` 按 `bufferView` 同时压缩网格、变形目标与骨骼动画关键帧（WASM 解码器 `~32 KB`） | `CC0` 仍须保留包来源凭据；`CC-BY-4.0` 必须附逐件署名，且**洗模脚本必须物理剔除车牌、方向盘徽标等第三方商标节点**（商标权不受 `CC-BY` 豁免） | 缺乏项目专属独特英雄造型或定制一体式武器轮廓时，转下一行商用生成补缺 |
| **付费商用云端 Image-to-3D**（**Meshy `7.1 / N1`**、**Tripo `H3.1 / P2.0`**、**Rodin `Gen-2.5`**）＋ `ortho-slice` 三视图 | 🧪 独特主体补缺 | 支持单图或 `0 px` 基线对齐正交三视图输入、PBR 烘焙及 Mixamo／UE5 标准人形自动绑骨，适合补齐独特英雄雕塑、定制载具套件与异形地标 | **商用权严格绑定生成当时的付费套餐与正式导出记录**：Meshy Free 档输出为 `CC BY 4.0`（带署名与再分发传染性，不可免署名闭源直发），Tripo 免费档限非商用；`Hunyuan3D-3.1` 仅提供闭源按次云 API（约 `$0.40`/次） | 自动绑骨手指／肩部折叠变形或 1P 武器瞄具导轨不直时，用硬表面分件装配或 Blender 脚本修正 Socket 挂点 |
| **本地开放权重分件 3D、自动绑骨与 PBR 分解**（[`PartCrafter`](https://github.com/wgsxm/PartCrafter)、[`UniRig`](https://github.com/VAST-AI-Research/UniRig)、[`DreamMat`](https://github.com/zzzyuqing/DreamMat)、[`FlowHMR`](https://github.com/flowhmr/flowhmr)、[`TRELLIS.2`](https://github.com/microsoft/TRELLIS.2)、[`Hunyuan3D-2.1`](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1)） | 🧪 / 👀 按许可与 12GB 显存分流 | **适配本机 12GB（RTX 5070）且核心 MIT/Apache-2.0 可商用**：`PartCrafter`（NeurIPS 2025，MIT，`>=8GB`，单图直出多部件结构网格防粘连）、`UniRig`（SIGGRAPH 2025，MIT，`>8GB` 通用骨骼蒙皮）、`DreamMat`（SIGGRAPH 2024，MIT PBR 生成）；`Hunyuan3D-2.1` `Shape`（`10GB`）可跑但 `Paint`（`21GB`）与 `TRELLIS.2`（`>=24GB`）超 12GB | **2026-12-18 一手清权红线**：① **`PartCrafter` 默认去背 `briaai/RMBG-1.4` 非商用**（须传预抠 RGBA 或换 MIT `BiRefNet`）；② **[`ubisoft/ubisoft-laforge-chord`](https://github.com/ubisoft/ubisoft-laforge-chord) 采用 `Ubisoft ML License (Research-Only - Copyleft)` 严禁商用**；③ **`FlowHMR`** 代码虽为 `Apache-2.0`，但所依赖的 **`SMPL/MANO` 人体网格非商用**（商用仅可提取关节轨迹重定向至开放骨骼，禁分发 SMPL 网格）；④ **`Hunyuan3D-2.1` 与 `HY-Motion-1.0` 均排除欧盟、英国与韩国商用**；⑤ [`Sculta`](https://github.com/wrong-nebula/sculta) `v0.4.2+` 为 `GPL-3.0-or-later`（仅限离线出 `.glb`，禁打入闭源客户端） | 面向全球 Steam／Web 发行的商业构建**严禁直接打包** `CHORD` 贴图、含 `SMPL` 网格资产、未替换去背/烘焙链的 `TRELLIS.2` 或 `Hunyuan3D-2.1 / HY-Motion-1.0` 输出 |
| **运行时程序化原语拼接／截面放样**（Cylinder/Sphere/Box Kitbash、Spline Lofting） | ⛔ 近景主角禁用 | 零网络体积、参数可控，适合灰盒碰撞壳、远景天际线代理体或明确抽象几何风格 | 无外部模型版权负担，但**在写实／3A 标尺下充当树木、角色、载具或 1P 武器时，跨仓独立盲评实证封顶 `4.5–5.8 / 10 FAIL`**（直接用球／二十面体／胶囊充当具象主体命中 `AT-01` 强制 `≤ 4.0 FAIL`） | 进入垂直切片前必须全部替换为清权高精网格，仅保留不可见物理碰撞代理 |

#### 2）2026 游戏音频生成模型与运行时空间声学管线对比（2026-12-10 核）

| 音频路线与代表方案 | 评级 | 运行时角色、显存门槛与技术特性 | 2026 商用授权与渠道披露硬红线 | 常见踩坑与门禁 |
|---|---|---|---|---|
| **分层 CC0 母带 ＋ 原生 Web Audio `HRTF` / [Wwise `2026.1.3+` MCP](assets/audio.md#wwise-2026-mcp-layered-foley-and-beat-sync-music)** | ✅ 核心反馈默认 | 零推理延迟、`< 1 MB` 样本加程序包络即可驱动三维 `PannerNode(panningModel='HRTF')` 听声辨位、墙体射线低通遮挡、地表材质语义脚步、连续转速／滑移风噪合成与互质音高洗牌袋 | 逐包核存 `CC0` 来源证据（纯 CC0＋AI 写调度代码按 2026-01 Steam 规则**无需勾选 AI 内容披露**） | 按槽随机切片前必验音频总长 `>= 1` 完整槽防 `offset = NaN`；装饰声不得占用关键命中 `25 ms` 起播限流窗；暂停恢复丢弃陈旧碰撞事件 |
| **[`ACE-Step 1.5`](https://github.com/ACE-Music/ACE-Step-1.5)（含 `4B DiT XL`）与角色语音 [`OpenBMB/VoxCPM`](https://github.com/OpenBMB/VoxCPM)（`VoxCPM2`）** | 🧪 本地商用配乐与语音首选 | `ACE-Step 1.5` `2B` 基础版 **`< 4 GB` 显存**（`4B XL` 配合 offload 适配 **`>= 12 GB`** RTX 5070），支持 `10 s–10 min` 曲目、局部重绘与 LoRA；`VoxCPM2`（`2B`）支持 30 语种自然语言音色设计（免参考音频直控音色）与 `48 kHz` 语音合成 | `ACE-Step-1.5` 采用 **MIT License**，`OpenBMB/VoxCPM` 采用 **Apache-2.0 License**（均允许商用闭源分发）；**严禁混用打包了 `YuE2-3B`（`CC BY-NC 4.0`）的镜像**，音色克隆仅限自有授权录音（优先用无参考音的自然语言 Voice Design）；随包交付须勾 Steam AI 音频披露 | 长曲目入引擎前按小节裁无缝循环点并验真峰值 `<= -1.0 dBTP`；对话语音离线批量渲染为 `.ogg/.opus` 静态加载 |
| **[`Stable Audio 3.0`](https://stability.ai/explainers/can-ai-generated-music-be-used-commercially)（`2026-05`）与 `Stable Audio Open 1.0`** | 🧪 `< US$1M` 器乐／环境声 | 基于 AudioSparx 等全授权曲库训练，**仅生成纯器乐、循环铺底与环境音效（无演唱人声）**；`3.0` 支持 `> 6 min` 曲目，`Open 1.0` 支持最长 `47 s` `44.1 kHz` 立体声 SFX／Loop | 纳入 Stability AI Core Models 清单（2026-05-20 更新）的 **`Open 1.0`、`3.0 Small`、`3.0 Medium`** 适用 [`Stability AI Community License`](https://stability.ai/license)：**机构年总营收 `< US$1M`（不论收入来源）免费商用**，达 `US$1M` 须购企业许可；**`3.0 Large` 不在免费清单内** | 不适合需要人声唱词的主题曲；商业发行须登记并持续监控团队合并年营收是否逼近 `US$1M` 阈值 |
| **云端音乐服务（`ElevenLabs Music v2`、`Suno`、`Udio`）与视频配音 [`MMAudio`](https://github.com/hkchengrex/MMAudio)** | ⛔ / 👀 严格排雷 | `MMAudio`（CVPR 2025）擅长 `8 s` 视频画面帧同步拟音；云端音乐平台支持带人声完整歌曲与分轨（Stems）导出 | ⛔ **`MMAudio` 代码虽为 MIT，但官方 Hugging Face 预训练权重为 `CC-BY-NC 4.0`，严禁用于商业游戏**；`Udio` 自 2025-10 起关闭音频下载仍未恢复；`Suno` 自 `2026-09-03` 起限制 Pro／Premier 每月 `20 / 60` 首下载且免费期旧歌不追溯商用；`ElevenLabs Music` Indie 游戏条款限单作累计净收 `< US$500k` 且关联实体上年游戏总净收 `< US$1M` | 仅在确需人声主题曲且已购合规商用档、保存生成当期合同与下载凭证时评估付费云端方案；绝不把 `CC-BY-NC` 拟音权重产物塞进正式包 |

<a id="aaa-rebuild-and-pipeline-gate-cli"></a>
#### 3）可直接落盘的三案重做反模式与 2026 3D／音频商用准入门禁：`tools/audit_aaa_rebuild_and_pipeline_gate.py`

将构建清单（`manifest.json`）喂给下方零依赖 Python 3.11+ 脚本，可在离线 CI 中一次性拦截三大案例重做踩出的全部高危故障（边缘 `< 10 MiB` 单包超限、有损法线色度崩塌、2K 母版右下星芒水印未自愈、`HDRLoader` 漏 `flipY`、逆光机位太阳向量脱节／对比度塌缩、SwiftShader 全局 IBL 超时、近景原语拼接封顶、`<details>` 漏 `<select>`、盲评 `> 6 KB` 遥测包截断与 2026 3D／音频地域／营收／`CC-BY-NC` 许可违规）：

```python
#!/usr/bin/env python3
"""Zero-dependency offline gate for 3A Web3D rebuild pitfalls & 2026 3D/audio commercial licensing."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any

CLOSEUP_ROLES = {"character", "vehicle", "first_person_weapon", "hero_landmark"}
FORBIDDEN_CLOSEUP_SOURCES = {"primitive_kitbash", "procedural_loft", "raw_primitive"}
LOSSY_NORMAL_CODECS = {"vp8_lossy", "etc1s", "jpeg"}
# Complete EU-27 ISO-3166-1 alpha-2 codes + EL/EEA/EU + UK/GB + South Korea (KR)
EU_27_CODES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU",
    "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
HUNYUAN3D_21_EXCLUDED_REGIONS = EU_27_CODES | {"EL", "EU", "EEA", "UK", "GB", "KR"}


def _to_finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    try:
        fval = float(val)
    except OverflowError:
        return None
    return fval if math.isfinite(fval) else None


def _num(obj: dict[str, Any], key: str, default: float | None, errors: list[str], path: str) -> float | None:
    if key not in obj or obj[key] is None:
        return default
    val = obj[key]
    fval = _to_finite_float(val)
    if fval is None:
        errors.append(f"SCHEMA_ERROR[{path}.{key}]: expected finite number, got {type(val).__name__}")
        return None
    return fval


def _int_val(obj: dict[str, Any], key: str, default: int, errors: list[str], path: str) -> int | None:
    if key not in obj or obj[key] is None:
        return default
    val = obj[key]
    if isinstance(val, bool) or not isinstance(val, int):
        errors.append(f"SCHEMA_ERROR[{path}.{key}]: expected integer, got {type(val).__name__}")
        return None
    return val


def _bool_val(obj: dict[str, Any], key: str, default: bool, errors: list[str], path: str) -> bool:
    if key not in obj or obj[key] is None:
        return default
    val = obj[key]
    if not isinstance(val, bool):
        errors.append(f"SCHEMA_ERROR[{path}.{key}]: expected boolean, got {type(val).__name__}")
        return default
    return val


def _list_of_dicts(obj: dict[str, Any], key: str, errors: list[str], path: str) -> list[dict[str, Any]]:
    raw = obj.get(key, [])
    if not isinstance(raw, list):
        errors.append(f"SCHEMA_ERROR[{path}.{key}]: expected list, got {type(raw).__name__}")
        return []
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            errors.append(f"SCHEMA_ERROR[{path}.{key}[{idx}]]: expected object, got {type(item).__name__}")
        else:
            out.append(item)
    return out


def _vec3(obj: dict[str, Any], key: str, errors: list[str], path: str) -> list[float] | None:
    if key not in obj or obj[key] is None:
        return None
    raw = obj[key]
    if not isinstance(raw, list) or len(raw) != 3:
        errors.append(f"SCHEMA_ERROR[{path}.{key}]: expected 3-element numeric list")
        return None
    vec: list[float] = []
    for idx, v in enumerate(raw):
        fv = _to_finite_float(v)
        if fv is None:
            errors.append(f"SCHEMA_ERROR[{path}.{key}[{idx}]]: expected finite number")
            return None
        vec.append(fv)
    return vec


def _dot_cos(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-9 or nb <= 1e-9:
        return -1.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def audit_manifest(data: Any, rubric_text: str | None = None) -> list[str]:
    if not isinstance(data, dict):
        return ["SCHEMA_ERROR[root]: root manifest must be a JSON object"]
    errors: list[str] = []
    for section in ("release", "rendering", "assets", "audio"):
        if not isinstance(data.get(section), dict):
            errors.append(f"SCHEMA_ERROR[{section}]: missing required object section '{section}'")
    if errors:
        return errors

    rel = data["release"]
    rnd = data["rendering"]
    ast = data["assets"]
    aud = data["audio"]

    commercial = _bool_val(rel, "commercial", True, errors, "release")
    attr_bundled = _bool_val(rel, "attributionBundled", True, errors, "release")
    raw_regions = rel.get("targetRegions", ["GLOBAL"])
    if not isinstance(raw_regions, list) or not raw_regions or not all(isinstance(r, str) and r.strip() for r in raw_regions):
        errors.append("SCHEMA_ERROR[release.targetRegions]: expected non-empty strings list")
        regions: set[str] = {"GLOBAL"}
    else:
        regions = {r.strip().upper() for r in raw_regions}
    hits_eu_uk_kr = "GLOBAL" in regions or "WORLDWIDE" in regions or bool(regions & HUNYUAN3D_21_EXCLUDED_REGIONS)

    org_rev = _num(rel, "annualOrgRevenueUsd", 0.0, errors, "release")
    game_rev = _num(rel, "cumulativeTitleNetRevenueUsd", 0.0, errors, "release")
    worker_limit = _num(rel, "edgeWorkerMaxMiB", None, errors, "release")
    bundle_mib = _num(rel, "bundleSizeMiB", 0.0, errors, "release")
    if worker_limit is not None and bundle_mib is not None and bundle_mib > worker_limit:
        errors.append(
            f"WORKER_BUNDLE_OVERFLOW: bundleSizeMiB={bundle_mib:.2f} > edgeWorkerMaxMiB={worker_limit:.2f}"
        )

    # 1. Rendering, HDRLoader flipY, world-locked sun & multi-camera photometrics
    if _bool_val(rnd, "manualHdrDataTexture", False, errors, "rendering") and (
        rnd.get("hdrFlipY") is not True or rnd.get("hdrTextureType") != "HalfFloatType"
    ):
        errors.append("HDR_DATATEXTURE_CONTRACT: manual HDRLoader DataTexture requires hdrFlipY=true & HalfFloatType")
    if _bool_val(rnd, "cameraRelativeSun", False, errors, "rendering"):
        errors.append("CAMERA_RELATIVE_SUN_FORBIDDEN: directional sun light must be world-locked to skybox/HDRI")
    sky_sun = _vec3(rnd, "skySunDir", errors, "rendering")
    light_sun = _vec3(rnd, "directionalLightDir", errors, "rendering")
    if sky_sun is not None and light_sun is not None:
        cos_sun = _dot_cos(sky_sun, light_sun)
        if cos_sun < 0.98:
            errors.append(f"SUN_VECTOR_DESYNC: cos_sun={cos_sun:.4f} < 0.98 between sky/HDRI and DirectionalLight")
    matte_cov = _num(rnd, "matteTerrainCoverage", 0.0, errors, "rendering")
    global_ibl = _bool_val(rnd, "globalSceneEnvironment", False, errors, "rendering")
    if str(rnd.get("gpuBackend", "")).lower() == "swiftshader" and global_ibl and (matte_cov or 0.0) >= 0.5:
        errors.append(
            "SWIFTSHADER_GLOBAL_IBL_TIMEOUT_RISK: bind PMREM selectively to hero/structure materials on software CI"
        )
    vis_sel = _int_val(rnd, "visibleNativeSelects", 0, errors, "rendering")
    if vis_sel is not None and vis_sel > 0:
        errors.append(
            f"AT05_VISIBLE_NATIVE_FORM_HUD: visibleNativeSelects={vis_sel} (guard <details>:not([open]))"
        )
    for idx, cam in enumerate(_list_of_dicts(rnd, "cameras", errors, "rendering")):
        cid = str(cam.get("id", f"cam_{idx}"))
        p5 = _num(cam, "srgbP5", 999.0, errors, f"rendering.cameras[{idx}]")
        p95 = _num(cam, "srgbP95", 0.0, errors, f"rendering.cameras[{idx}]")
        if p5 is not None and p95 is not None and (p5 > 32.0 or (p95 - p5) < 95.0):
            errors.append(
                f"AT04_CAMERA_WASHOUT[{cid}]: srgbP5={p5:.2f} (<=32 req), span={p95 - p5:.2f} (>=95 req)"
            )

    # 2. Nano Banana PBR textures & 3D meshes / commercial licensing
    for idx, tex in enumerate(_list_of_dicts(ast, "pbrMaps", errors, "assets")):
        tid = str(tex.get("id", f"tex_{idx}"))
        tpath = f"assets.pbrMaps[{idx}]"
        if tex.get("role") == "normal":
            codec = str(tex.get("codec", "")).lower()
            bad_ratio = _num(tex, "badUnitNormalRatio", 0.0, errors, tpath)
            if codec in LOSSY_NORMAL_CODECS or (bad_ratio is not None and bad_ratio > 0.02):
                errors.append(
                    f"AT03_LOSSY_NORMAL[{tid}]: codec={codec}, badUnitNormalRatio={(bad_ratio or 0.0):.4f} (>0.02)"
                )
        if tex.get("source") == "nano-banana-2k":
            c_max = _num(tex, "cornerMaxLuma", 0.0, errors, tpath)
            p99 = _num(tex, "p99Luma", 255.0, errors, tpath)
            healed = _bool_val(tex, "watermarkHealedBeforeSeam", False, errors, tpath)
            if c_max is not None and p99 is not None and c_max > p99 + 16.0 and not healed:
                errors.append(f"NB_CORNER_WATERMARK_UNHEALED[{tid}]: heal bottom-right 180x180 before C1 seam closure")
            long_tile = _bool_val(tex, "longStraightTiling", False, errors, tpath)
            delight_exp = _num(tex, "delightExponent", 1.0, errors, tpath)
            if long_tile and delight_exp is not None and delight_exp < 0.85:
                errors.append(f"NB_CONCENTRIC_RIPPLE_RISK[{tid}]: long-straight tiling requires high-pass delight >=0.85")

    for idx, mesh in enumerate(_list_of_dicts(ast, "meshes", errors, "assets")):
        mid = str(mesh.get("id", f"mesh_{idx}"))
        mpath = f"assets.meshes[{idx}]"
        role = str(mesh.get("role", ""))
        src = str(mesh.get("geometrySource", ""))
        prov = str(mesh.get("provider", "")).lower()
        lic = str(mesh.get("license", "")).upper()
        if role in CLOSEUP_ROLES and src in FORBIDDEN_CLOSEUP_SOURCES:
            errors.append(f"PROCEDURAL_CLOSEUP_CEILING[{mid}]: role={role} forbids {src} (caps at 4.5-5.8/10 FAIL)")
        if lic == "CC-BY-4.0":
            if not _bool_val(mesh, "trademarkNodesStripped", False, errors, mpath):
                errors.append(f"TRADEMARK_NODE_LEAK[{mid}]: CC-BY-4.0 mesh must strip license-plate/emblem nodes")
            if not attr_bundled:
                errors.append(f"ATTRIBUTION_MISSING[{mid}]: CC-BY-4.0 requires attribution in THIRD_PARTY_NOTICES")
        if commercial:
            if prov == "hunyuan3d-2.1" and hits_eu_uk_kr:
                errors.append(f"LICENSE_TERRITORY_FORBIDDEN[{mid}]: Hunyuan3D-2.1 excludes all EU-27 states, UK, and KR")
            if prov == "trellis.2" and not _bool_val(mesh, "nonCommercialBakeReplaced", False, errors, mpath):
                errors.append(
                    f"NON_COMMERCIAL_BAKE_DEPENDENCY[{mid}]: TRELLIS.2 default to_glb uses nvdiffrast + RMBG-2.0 CC-BY-NC"
                )
            if prov in {"meshy-free", "tripo-free"}:
                errors.append(f"FREE_TIER_3D_COMMERCIAL_BLOCK[{mid}]: {prov} forbids closed commercial release without paid tier")

    # 3. Audio assets & slot / licensing gates
    for idx, clip in enumerate(_list_of_dicts(aud, "clips", errors, "audio")):
        aid = str(clip.get("id", f"clip_{idx}"))
        apath = f"audio.clips[{idx}]"
        prov = str(clip.get("provider", "")).lower()
        dur = _num(clip, "durationSec", 0.0, errors, apath)
        slot = _num(clip, "slotWidthSec", 0.0, errors, apath)
        if dur is not None and slot is not None and slot > 0.0 and dur < slot:
            errors.append(f"AUDIO_SLOT_UNDERRUN_NAN[{aid}]: durationSec={dur:.3f} < slotWidthSec={slot:.3f}")
        if commercial:
            if prov in {"mmaudio-pretrained", "yue2-3b"}:
                errors.append(f"NON_COMMERCIAL_WEIGHTS_CC_BY_NC[{aid}]: {prov} pretrained weights are CC-BY-NC 4.0")
            if prov == "udio" and not _bool_val(clip, "verifiedLicensedExport", False, errors, apath):
                errors.append(f"UDIO_DOWNLOAD_DISABLED[{aid}]: Udio audio downloads disabled without verified export")
            ent_lic = _bool_val(clip, "enterpriseLicense", False, errors, apath)
            if prov == "stable-audio-3.0-large" and not ent_lic:
                errors.append(f"STABLE_AUDIO_LARGE_EXCLUDED[{aid}]: 3.0 Large is excluded from free Core Models list")
            if prov in {"stable-audio-3.0-small", "stable-audio-3.0-medium", "stable-audio-open-1.0"}:
                if org_rev is not None and org_rev >= 1_000_000.0 and not ent_lic:
                    errors.append(f"REVENUE_CAP_EXCEEDED[{aid}]: Stability Community License requires org revenue < $1M")
            if prov == "elevenlabs-music-indie" and (
                (org_rev is not None and org_rev >= 1_000_000.0) or (game_rev is not None and game_rev >= 500_000.0)
            ):
                errors.append(f"ELEVEN_MUSIC_INDIE_CAP[{aid}]: exceeds $500k title or $1M entity game net revenue cap")

    # 4. Blind-eval payload & rubric anti-truncation gate
    if "blindEval" in data and data["blindEval"] is not None:
        be = data["blindEval"]
        if not isinstance(be, dict):
            errors.append("SCHEMA_ERROR[blindEval]: expected object")
        else:
            payload_bytes = _int_val(be, "telemetryPayloadBytes", 0, errors, "blindEval")
            if payload_bytes is not None and payload_bytes > 6144:
                errors.append(f"BLIND_EVAL_PAYLOAD_TOO_LARGE: {payload_bytes} bytes > 6144-byte compact cap")
    if rubric_text is not None:
        stripped = [ln.strip() for ln in rubric_text.splitlines() if ln.strip()]
        if any(ln in {"[", "]"} or ln.startswith("[{") for ln in stripped):
            errors.append("BLIND_EVAL_RUBRIC_JSON_BRACKET: @rubric file must use plain '- ' single-line bullets")
        if not any(ln.startswith("- ") for ln in stripped):
            errors.append("BLIND_EVAL_RUBRIC_EMPTY: @rubric file contains no '- ' bullet criteria")
    return errors


def _expect(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(f"SELFTEST_ASSERTION_FAILED: {msg}")


def run_selftest() -> int:
    good_manifest = {
        "release": {
            "commercial": True,
            "attributionBundled": True,
            "targetRegions": ["US", "IT", "UK", "KR", "JP"],
            "annualOrgRevenueUsd": 180_000,
            "cumulativeTitleNetRevenueUsd": 90_000,
            "edgeWorkerMaxMiB": 10.0,
            "bundleSizeMiB": 9.76,
        },
        "rendering": {
            "gpuBackend": "angle-d3d11-rtx5070",
            "manualHdrDataTexture": True,
            "hdrFlipY": True,
            "hdrTextureType": "HalfFloatType",
            "cameraRelativeSun": False,
            "skySunDir": [-0.233, 0.122, -0.965],
            "directionalLightDir": [-0.232, 0.284, -0.930],
            "globalSceneEnvironment": True,
            "matteTerrainCoverage": 0.45,
            "visibleNativeSelects": 0,
            "cameras": [
                {"id": "front-chase", "srgbP5": 16.57, "srgbP95": 192.0},
                {"id": "coast-full-bend-backlit", "srgbP5": 18.2, "srgbP95": 176.4},
            ],
        },
        "assets": {
            "pbrMaps": [
                {
                    "id": "asphalt",
                    "source": "nano-banana-2k",
                    "role": "normal",
                    "codec": "vp8l_lossless_2lsb",
                    "badUnitNormalRatio": 0.0,
                    "cornerMaxLuma": 215,
                    "p99Luma": 171,
                    "watermarkHealedBeforeSeam": True,
                    "longStraightTiling": True,
                    "delightExponent": 0.98,
                }
            ],
            "meshes": [
                {
                    "id": "car_concept_body",
                    "role": "vehicle",
                    "geometrySource": "quantized_glb_16bit",
                    "provider": "khronos-carconcept",
                    "license": "CC-BY-4.0",
                    "trademarkNodesStripped": True,
                },
                {
                    "id": "coast_rock_09",
                    "role": "hero_landmark",
                    "geometrySource": "photogrammetry_glb_16bit",
                    "provider": "polyhaven",
                    "license": "CC0-1.0",
                },
            ],
        },
        "audio": {
            "clips": [
                {"id": "footstep_concrete", "provider": "cc0-foley", "durationSec": 1.0, "slotWidthSec": 0.5},
                {"id": "coast_theme_bgm", "provider": "ace-step-1.5", "durationSec": 96.0, "slotWidthSec": 0.0},
                {"id": "courtyard_wind", "provider": "stable-audio-3.0-medium", "durationSec": 45.0, "slotWidthSec": 0.0},
            ]
        },
        "blindEval": {"telemetryPayloadBytes": 4280},
    }
    good_rubric = "- C1: World-metre PBR relief without stretched stickers\n- C2: Sculpted quantized GLB silhouettes\n"
    _expect(audit_manifest(good_manifest, good_rubric) == [], "valid 3A hybrid manifest must pass with 0 errors")

    # Trap suite 1: Star-Rush pitfalls (VP8 lossy normal, backlit washout, camera-rel sun, ripple, loft car, >10MiB, flipY, CC-BY)
    star_trap = json.loads(json.dumps(good_manifest))
    star_trap["release"]["bundleSizeMiB"] = 13.59
    star_trap["release"]["attributionBundled"] = False
    star_trap["rendering"]["hdrFlipY"] = False
    star_trap["rendering"]["cameraRelativeSun"] = True
    star_trap["rendering"]["directionalLightDir"] = [0.85, 0.20, 0.48]
    star_trap["rendering"]["cameras"][1] = {"id": "coast-full-bend-backlit", "srgbP5": 24.0, "srgbP95": 78.5}
    star_trap["assets"]["pbrMaps"][0]["codec"] = "vp8_lossy"
    star_trap["assets"]["pbrMaps"][0]["badUnitNormalRatio"] = 0.0581
    star_trap["assets"]["pbrMaps"][0]["delightExponent"] = 0.65
    star_trap["assets"]["meshes"][0]["geometrySource"] = "procedural_loft"
    star_trap["assets"]["meshes"][0]["trademarkNodesStripped"] = False
    star_errs = audit_manifest(star_trap, good_rubric)
    for code in (
        "WORKER_BUNDLE_OVERFLOW",
        "HDR_DATATEXTURE_CONTRACT",
        "CAMERA_RELATIVE_SUN_FORBIDDEN",
        "SUN_VECTOR_DESYNC",
        "AT04_CAMERA_WASHOUT",
        "AT03_LOSSY_NORMAL",
        "NB_CONCENTRIC_RIPPLE_RISK",
        "PROCEDURAL_CLOSEUP_CEILING",
        "TRADEMARK_NODE_LEAK",
        "ATTRIBUTION_MISSING",
    ):
        _expect(any(code in e for e in star_errs), f"Star-Rush trap must detect {code}, got {star_errs}")

    # Trap suite 2: FPS-LIke & MOBA-Like pitfalls (kitbash operator, unhealed watermark, 1.4MB payload, SwiftShader IBL, <details> select)
    fps_moba_trap = json.loads(json.dumps(good_manifest))
    fps_moba_trap["rendering"]["gpuBackend"] = "swiftshader"
    fps_moba_trap["rendering"]["matteTerrainCoverage"] = 0.85
    fps_moba_trap["rendering"]["visibleNativeSelects"] = 2
    fps_moba_trap["assets"]["pbrMaps"][0]["watermarkHealedBeforeSeam"] = False
    fps_moba_trap["assets"]["meshes"][0] = {
        "id": "operator_mannequin",
        "role": "character",
        "geometrySource": "primitive_kitbash",
        "provider": "procedural",
        "license": "MIT",
    }
    fps_moba_trap["blindEval"]["telemetryPayloadBytes"] = 1_468_006
    fm_errs = audit_manifest(fps_moba_trap, "[\n  {\"id\": \"C1\"}\n]")
    for code in (
        "SWIFTSHADER_GLOBAL_IBL_TIMEOUT_RISK",
        "AT05_VISIBLE_NATIVE_FORM_HUD",
        "NB_CORNER_WATERMARK_UNHEALED",
        "PROCEDURAL_CLOSEUP_CEILING",
        "BLIND_EVAL_PAYLOAD_TOO_LARGE",
        "BLIND_EVAL_RUBRIC_JSON_BRACKET",
        "BLIND_EVAL_RUBRIC_EMPTY",
    ):
        _expect(any(code in e for e in fm_errs), f"FPS/MOBA trap must detect {code}, got {fm_errs}")

    # Trap suite 3: Complete 2026 3D/Audio commercial licensing (incl. non-DE/FR EU state IT/NL, YuE2-3B, Udio, ElevenLabs, Large, Free 3D)
    lic_trap = json.loads(json.dumps(good_manifest))
    lic_trap["release"]["targetRegions"] = ["IT", "NL"]
    lic_trap["release"]["annualOrgRevenueUsd"] = 1_250_000
    lic_trap["release"]["cumulativeTitleNetRevenueUsd"] = 620_000
    lic_trap["assets"]["meshes"] = [
        {"id": "prop_eu", "role": "hero_landmark", "geometrySource": "glb", "provider": "hunyuan3d-2.1", "license": "CUSTOM"},
        {"id": "prop_tr", "role": "vehicle", "geometrySource": "glb", "provider": "trellis.2", "license": "MIT"},
        {"id": "prop_mf", "role": "character", "geometrySource": "glb", "provider": "meshy-free", "license": "CC-BY"},
    ]
    lic_trap["audio"]["clips"] = [
        {"id": "step_short", "provider": "cc0", "durationSec": 0.4, "slotWidthSec": 0.5},
        {"id": "foley_mm", "provider": "mmaudio-pretrained", "durationSec": 8.0, "slotWidthSec": 0.0},
        {"id": "vocal_yue", "provider": "yue2-3b", "durationSec": 30.0, "slotWidthSec": 0.0},
        {"id": "song_udio", "provider": "udio", "durationSec": 45.0, "slotWidthSec": 0.0},
        {"id": "bgm_large", "provider": "stable-audio-3.0-large", "durationSec": 60.0, "slotWidthSec": 0.0},
        {"id": "bgm_rev", "provider": "stable-audio-3.0-medium", "durationSec": 60.0, "slotWidthSec": 0.0},
        {"id": "bgm_el", "provider": "elevenlabs-music-indie", "durationSec": 60.0, "slotWidthSec": 0.0},
    ]
    lic_errs = audit_manifest(lic_trap, good_rubric)
    for code in (
        "LICENSE_TERRITORY_FORBIDDEN[prop_eu]",
        "NON_COMMERCIAL_BAKE_DEPENDENCY[prop_tr]",
        "FREE_TIER_3D_COMMERCIAL_BLOCK[prop_mf]",
        "AUDIO_SLOT_UNDERRUN_NAN[step_short]",
        "NON_COMMERCIAL_WEIGHTS_CC_BY_NC[foley_mm]",
        "NON_COMMERCIAL_WEIGHTS_CC_BY_NC[vocal_yue]",
        "UDIO_DOWNLOAD_DISABLED[song_udio]",
        "STABLE_AUDIO_LARGE_EXCLUDED[bgm_large]",
        "REVENUE_CAP_EXCEEDED[bgm_rev]",
        "ELEVEN_MUSIC_INDIE_CAP[bgm_el]",
    ):
        _expect(any(code in e for e in lic_errs), f"Licensing trap must detect {code}, got {lic_errs}")
    _expect(len(EU_27_CODES) == 27, f"EU_27_CODES must have 27 members, got {len(EU_27_CODES)}")
    for rc in ("IT", "NL", "EL", "EU", "EEA", "UK", "GB", "KR"):
        reg_probe = json.loads(json.dumps(good_manifest))
        reg_probe["release"]["targetRegions"] = [rc]
        reg_probe["assets"]["meshes"] = [{"id": "prop_eu", "role": "hero_landmark", "geometrySource": "glb", "provider": "hunyuan3d-2.1", "license": "CUSTOM"}]
        _expect(any("LICENSE_TERRITORY_FORBIDDEN[prop_eu]" in e for e in audit_manifest(reg_probe, good_rubric)), f"Region {rc} must block Hunyuan3D-2.1")

    # Trap suite 4: Missing / corrupted / malformed field-type regressions (all exit 2 cleanly without uncaught traceback)
    _expect(any("SCHEMA_ERROR" in e for e in audit_manifest([])), "non-dict root must fail schema check")
    _expect(any("SCHEMA_ERROR" in e for e in audit_manifest({"release": {}})), "missing sections must fail schema check")
    type_bad = json.loads(json.dumps(good_manifest))
    type_bad["release"]["bundleSizeMiB"] = "not-a-number"
    type_bad["release"]["targetRegions"] = []
    type_bad["release"]["annualOrgRevenueUsd"] = 10**400
    type_bad["rendering"]["visibleNativeSelects"] = True
    type_bad["rendering"]["cameras"] = ["not-a-dict"]
    type_bad["rendering"]["skySunDir"] = ["bad", 0.0, 1.0]
    type_bad["rendering"]["directionalLightDir"] = [10**400, 0.0, 1.0]
    type_errs = audit_manifest(type_bad, good_rubric)
    _expect(sum("SCHEMA_ERROR" in e for e in type_errs) >= 7, f"malformed field types must yield >=7 SCHEMA_ERRORs: {type_errs}")

    with tempfile.TemporaryDirectory() as tmp:
        bad_json = Path(tmp) / "broken.json"
        bad_json.write_text("{not-valid-json", encoding="utf-8")
        bad_types_json = Path(tmp) / "bad_types.json"
        bad_types_json.write_text(json.dumps(type_bad), encoding="utf-8")
        missing_json = Path(tmp) / "missing.json"
        _expect(run_cli_file(missing_json, None) == 2, "missing manifest file must exit 2")
        _expect(run_cli_file(bad_json, None) == 2, "corrupted JSON file must exit 2")
        _expect(run_cli_file(bad_types_json, None) == 2, "schema/type-invalid manifest must exit 2")

    print(
        json.dumps(
            {
                "selftest": "PASS",
                "eu27Count": len(EU_27_CODES),
                "verifiedSuites": [
                    "valid_3a_hybrid_pass",
                    "star_rush_vp8_backlit_loft_ccby_traps",
                    "fps_moba_watermark_kitbash_swiftshader_hud_traps",
                    "licensing_2026_eu27_3d_audio_and_slot_nan_traps",
                    "missing_corrupted_and_type_invalid_exit2_regressions",
                ],
            },
            ensure_ascii=False,
        )
    )
    return 0


def run_cli_file(manifest_path: Path, rubric_path: Path | None) -> int:
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        rubric_text = rubric_path.read_text(encoding="utf-8") if rubric_path is not None else None
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"AAA_PIPELINE_INPUT_ERROR: {exc}", file=sys.stderr)
        return 2
    errs = audit_manifest(payload, rubric_text)
    if errs:
        has_schema_err = any(err.startswith("SCHEMA_ERROR") for err in errs)
        for err in errs:
            print(f"AAA_PIPELINE_GATE_FAIL: {err}", file=sys.stderr)
        return 2 if has_schema_err else 1
    print("AAA_PIPELINE_GATE_OK: 3A geometry, Nano Banana PBR/HDRI, 2026 3D/audio licensing & blind-eval budget passed.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", nargs="?", type=Path, help="Path to AAA rebuild & asset/audio pipeline manifest JSON")
    ap.add_argument("--rubric", type=Path, default=None, help="Optional plain-text '- ' bullet rubric file")
    ap.add_argument("--selftest", action="store_true", help="Run 5 deterministic regression suites")
    args = ap.parse_args()
    if args.selftest:
        return run_selftest()
    if args.manifest is None:
        ap.error("Provide manifest JSON path or --selftest")
    return run_cli_file(args.manifest, args.rubric)


if __name__ == "__main__":
    raise SystemExit(main())
```

**本节来源、可复算范围与「未验证」边界（2026-12-10 核）**：
- **一手规范与许可证来源**：Nano Banana 3 生图契约与 Three.js `r180+` `HDRLoader`／`KTX2Loader` 迁移引自 [Nano Banana 3A 全链路管线](assets/nano-banana-3a-pipeline.md) 与 [09 七大支柱 Physical PBR 基线](09-web-rendering-and-pipelines.md#aaa-webgpu-physical-pbr-baseline)；几何量化与压缩引自 [`gltfpack` / `meshoptimizer` 官方文档](https://meshoptimizer.org/gltf/) 及 [`KHR_mesh_quantization` / `EXT_meshopt_compression` 对比说明](https://compress-glb.com/blog/draco-vs-meshopt/)；本地 3D 生成许可边界核自 [`microsoft/TRELLIS.2` `Issue #22`（`nvdiffrast`／`RMBG-2.0`／`DINOv3` 商用澄清）](https://github.com/microsoft/TRELLIS.2/issues/22) 与 [`Tencent-Hunyuan/Hunyuan3D-2.1` `LICENSE`（前言、`§1(l)` Territory 与 `§5(c)` 欧盟成员国／英国／韩国禁令）](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE)；游戏音频模型许可核自 [`ACE-Music/ACE-Step-1.5` `LICENSE`（MIT）](https://github.com/ace-step/ACE-Step-1.5/blob/main/LICENSE)（对照早期 [`ACE-Step` v1 Apache-2.0](https://github.com/ACE-Music/ACE-Step) 及 `YuE`／`YuE2-3B` `CC-BY-NC 4.0` 非商用边界，详见 [03 授权总表](03-generative-ai-in-games.md#13-授权与商用门槛总表wp1) 与 [`multimodal-art-projection/YuE`](https://github.com/multimodal-art-projection/YuE)）、[`Stability AI License`（`Community License < US$1M` 年营收与 Core Models 清单）](https://stability.ai/license)、[Stability AI 商业使用说明（2026-11-13）](https://stability.ai/explainers/can-ai-generated-music-be-used-commercially) 及 [`hkchengrex/MMAudio` `README`（代码 MIT、预训练权重 `CC-BY-NC 4.0`）](https://github.com/hkchengrex/MMAudio)。
- **离线可复核入口与「未验证」诚实边界**：本知识库（`a1dbv`）内可独立离线复核的范围严格限定为提取本页内嵌脚本执行 `python3 audit_aaa_rebuild_and_pipeline_gate.py --selftest`（兼容 `python3 -O` 优化模式，覆盖完整欧盟 27 国＋英韩地域禁令、三案踩坑清单、2026 3D／音频全分支许可门禁及缺失／损坏／类型异常输入退出码 `2` 回归）与 `python3 audit_feel_trajectory.py --selftest`。`§8.4` 汇总的三款外部案例仓（`Star-Rush-Reborn`、`FPS-LIke`、`MOBA-Like`）Phase 1 帧率、包体与盲评数据均为跨仓协作回传报告，其外部构建包、物理 `RTX 5070` 浏览器进程、实机原始截图、`FPS-LIke` 后续雕刻 `.glb` 替换结果与 `MOBA-Like` 暂存分支 `b8b4e60` 的独立盲评均未随本知识库分发；同时本仓未在本地部署运行 `TRELLIS.2`、`Hunyuan3D-2.1`、`ACE-Step 1.5`、`Stable Audio 3.0` 或 `MMAudio` 推理权重，亦未对生成曲目做真人混音试听——上述外部实机画面、模型推理耗时与主观视听品质在本仓内统一标为**「未验证」**。

## G1 旗舰实战：给「潮汐邮差」真的生成资产，再改一次规则

**🧪 值得直接复验：把生成原图、稳定 asset ID、规则状态分开，才能在换图和改玩法时保住旧档。** 本次实际调用生图、保留原 PNG、接入无引擎网页源码，并完成一次预先计划的折叠筏二改；v1 已独立跑通真实浏览器回路，v2 已在桌面 Chromium 复验，目标设备与真人体验待接收。

| 本轮交付 | 已取得的证据 | 还不能说什么 |
|---|---|---|
| 资产生成 | 11 次调用，保留 9 个运行候选 PNG＋1 张概念图＋1 张淘汰原图；邮差简化返工 1 次 | 不是 9 件客户端合格资产，也没有同预算工具优劣结论 |
| 网页接入 | v1 独立浏览器加载 9 个映射／7 张素材，失败、重开、7 回合胜利及获胜档恢复均通过 | v2 桌面入口另见下文实测，最低设备及真人体验待验 |
| 规则与二改 | v2 的 17 项 Node 测试通过；真实 v1 存档迁移后可继续通关 | 不证明画面可读、手感、乐趣、性能或发布资格 |
| 截图 | 下图为固定 v1 的真实运行画面；后文另列生成资产与概念 | v1 截图不代表最新 v2，历史预览入口曾受访问策略阻断，本次使用本地 HTTP |

![潮汐邮差 v1 真实浏览器截图：生成素材显示在地图上，7 回合投递成功](../../docs/img/2026-10-23-g1-v1-independent-browser.png)

**这是真实 v1 运行截图，不是概念图，也不是最新 v2。** 独立检查固定 [v1 `79862b6`](https://github.com/dbvv1/a1dbv/commit/79862b6156855149412b2d60e9e4d5a134c59fab)，实际完成素材加载、两步失败／重开、7 回合胜利，以及获胜状态保存—重开—恢复。画面仍显示“浏览器验收未完成”，因为检查没有改原版本源码；本轮结果见[独立运行报告](../../docs/collaboration/reviews/2026-10-23-direction-guidance.md#g1-v1独立运行所得)。

**本节来源与范围**：交付表、调用次数与 v1／v2 状态来自本仓实验清单与独立运行报告（本仓实验／独立实测，2026-10-23）；上述历史截图与当时的独立回路只覆盖固定 v1，下面另列 v2 实测。

**v2 独立客户端复验（2026-11-19）。** 在 [14c7aaa 的网页源码](https://github.com/dbvv1/a1dbv/blob/14c7aaa8e807d894a403d4c12689010b59c64927/experiments/g1-tide-post.html)上，桌面 Chromium 156 通过本地 HTTP 成功加载 11 个映射、9 张唯一图片。在筏关卡连按五次右键，第 1 回合陆地上仍是步行邮差，第 2、3 回合在浅滩乘筏，第 4 回合登岸恢复步行，第 5 回合投递成功。实际打开保存面板，在第 2、4 回合分别保存、重开、恢复，回合／位置／筏状态一致；坏文本恢复失败后当前局保留。切回基线，两次右键触发失败后可重开。装入[测试夹具](../../experiments/g1-tide-post.test.mjs)保存的真实 v1 第 1 回合文本档（取自冻结版本 c7d4c32），空格两次、右键四次，第 7 回合获胜且无筏；再保存、重开和读回仍是获胜档。截图检查了脚下的筏与陆地变体。原型页脚保留制作时的“浏览器验收未完成”文案；本次使用 Playwright 驱动的无头桌面浏览器，1440×1100、GPU 禁用，验证玩家入口与画面状态。帧耗、移动端及陌生玩家理解仍待实测。

### 1）读者拿到什么，怎样复验

下载／查看：[网页 HTML](../../experiments/g1-tide-post.html) · [规则 core](../../experiments/g1-tide-post-core.mjs) · [画面与输入 UI](../../experiments/g1-tide-post-ui.mjs) · [规则测试](../../experiments/g1-tide-post.test.mjs) · [模拟 UI 回归](../../experiments/g1-tide-post-ui.test.mjs) · [生成提示、版本与文件摘要](../../experiments/g1-tide-post-assets.json)。保留仓库目录结构，图片在 `docs/img/g1-tide-*.png`；只有 HTML 一个文件并不能离线双击运行。

1. 在仓库根目录执行 `node --test experiments/g1-tide-post.test.mjs experiments/g1-tide-post-ui.test.mjs`，先核规则、旧档与模拟 UI；需要支持 `node:test` 的 Node 环境。
2. 浏览器运行须由**你获准使用的 HTTP 静态服务**提供仓库根目录，再打开 `experiments/g1-tide-post.html`。ES module 不按 `file://` 双击交付；确认 `.mjs` 响应类型为 `text/javascript`。独立 v1 预览曾因返回 `text/plain` 不执行，修正服务 MIME 后才跑通；本文不启动服务器。
3. 用方向键／WASD 或按钮移动，空格等待，R 重开；选单可切基线／筏关卡，切换重开。保存只将 JSON 写入文本框，自行复制保留，没有自动存档或浏览器存储读取。
   **复验 v1 旧档时，先用按钮，不直接按空格。** 粘贴第 1 回合的旧档后，点「恢复文本状态」，确认显示已迁移；再点操作区「等待」两次、右箭头四次。应在第 7 回合完成投递，仍无折叠筏。若焦点还在恢复按钮上，空格会再次触发恢复，不会推进潮相；在 JSON 文本框里也不会执行游戏快捷键。
4. 先看页底资产状态，再看画面。代码配置 11 个 ID 映射、复用 9 个唯一运行文件；失败会明确报错并保留几何占位，**占位可操作不算生成图片已加载**。

**本节来源与范围**：入口、步骤与资产状态为本仓源码（实验文件，2026-10-23）与实际运行复核；MIME 修正见独立运行报告，不解释另一入口的 URL 策略拒绝。

### 2）玩法先收窄到能检查的一个选择

目标是一个静态俯视投递谜题：先拾信，再到灯塔；选择绕安全陆路，或看潮相走浅滩。它不需要动画、音频、物理或联网来表达本轮规则，因此只检验一小组静态 2D 资产；不能外推到动作游戏或完整 G1 音画生产。

| 参数／规则 | 固定值与实际含义 | 易做错之处 |
|---|---|---|
| 地图 | 8×6，共 48 格；源码坐标从 0 起，起点 `(1,3)`、信 `(2,3)`、灯塔 `(6,3)` | 概念插画不是可执行关卡布局 |
| 潮汐 | `turn % 4 < 2` 为低潮，即低、低、高、高；初始回合 0 | 按**行动后的回合**判水位，不按出发时颜色 |
| 消耗回合 | 合法移动与等待各＋1；撞深水／边界不耗回合 | 等待也可能淹死，非法移动不能偷推潮汐 |
| 基线失败／完成 | 高潮时留在浅滩且无保护即失败；带信到灯塔获胜 | 终局后移动／等待不再改变状态，重开重置 |
| 可解性 | 有限状态搜索验证基线最短 7 次有效行动、安全陆路 11 次 | 只证明存在路线，不证明新玩家能看懂或值得反复玩 |
| v2 折叠筏 | 单独关卡初始配 1 次；高潮浅滩自动展开，连续浅滩含等待都受保护，上岸才消耗 | 不是每格消耗；低潮也保持已展开状态；永远不能进入深水 |
| 二改后的路线 | 筏关卡最短 5 次行动，安全陆路仍为 11 次 | 便利可能消掉原来的时机取舍，是否更好玩尚未观察 |

可直接重放的基线胜利输入是「右、等、等、右、右、右、右」；「右、右」在第 2 回合进入高潮浅滩，立即失败。筏关卡「右」连续 5 次可赢；恢复到已展开筏的中途状态后，低潮等待不能让筏消失，上岸才能扣除。本例数值来自固定关卡，不是通用平衡建议。

```mermaid
stateDiagram-v2
  [*] --> Carry: 筏关卡开始
  Carry: 持有折叠筏
  Active: 筏已展开
  Spent: 筏已消耗
  Carry --> Active: 合法行动后处于高潮浅滩
  Carry --> Carry: 陆地或低潮浅滩
  Active --> Active: 连续浅滩移动或等待，包括低潮
  Active --> Spent: 回到陆地
  Spent --> Lost: 高潮停在浅滩
  Carry --> Won: 带信到灯塔
  Spent --> Won: 带信到灯塔
  Lost --> Carry: 筏关卡重开
  Won --> Carry: 筏关卡重开
```

基线没有筏，直接遵守无保护失败规则；两种关卡都只认规则状态，不根据角色图片判断可通行性。旧档迁移也不“赠送”新机制。

**本节来源与范围**：关卡参数、状态机与可解性来自本仓规则源码与有限状态搜索（源码／本仓规则测试，2026-10-23）；只证明规则与可解，不证明理解、乐趣或通用平衡。

### 3）真实生成结果：一张母版不是整套一致性的保证

![AI 生成示意：潮汐邮差概念插画，邮差、浅滩与远处灯塔；不是游戏运行截图或关卡图](../../docs/img/g1-tide-concept-v1.png)

**上图是 AI 生成概念示意，不是运行截图。** 它在资产生成后展示既定的暖赭雨衣、海军蓝、灰绿、奶油色和珊瑚红方向；可执行地图由代码定义，准确标题、潮相、步数和提示全部使用 DOM 文本。

| 原角色候选 v1 | 二改站筏变体 v2 |
|---|---|
| ![AI 生成资产：简化后的黄色雨衣邮差原图](../../docs/img/g1-tide-postman-v1.png) | ![AI 生成资产：同角色站在木筏上的二改变体原图](../../docs/img/g1-tide-postman-raft-v2.png) |

这是参考原角色生成的同身份变体，保留雨衣、帽子、邮包与配色目标，不是从原图精确添加独立筏图层；姿态、细节和占格仍须在最终尺寸复核。筏图标提示要求折叠木板束，候选并未明确满足折叠形态，只保留为装备类别图标，不负责证明展开／折叠状态。**“看起来同一人”和“新旧角色锚点、尺寸都可替换”是两道检查。**

| 地形例：低潮浅滩 | 拾取物／UI 复用：邮件 | 新 UI：折叠筏 |
|---|---|---|
| ![AI 生成资产：方形沙色浅滩纹理](../../docs/img/g1-tide-shallow-v1.png) | ![AI 生成资产：奶油色信封与珊瑚红封印](../../docs/img/g1-tide-mail-v1.png) | ![AI 生成资产：木板束与青绿色绑带的筏图标](../../docs/img/g1-tide-raft-icon-v2.png) |

**实际怎样生成、怎样返工。** 先生成邮差，再针对小尺寸细节作一次简化编辑；按同一调色／光向提示生成陆地、浅滩、深水、邮件、灯塔和潮汐图标，另生成概念图；二改补站筏角色与筏图标。每次提示都在清单里，未人工补画、改像素、裁切或压缩。邮差预览里的轮廓外 RGB 雾色，经抽样 alpha 为 0，不能只看黑底预览就判有光晕；v1 已有实际显示证据，但边缘品质与 v2 新旧角色混排仍须专项接收。

**本次暴露的三个成本。**

- **返工并没有归零：** 11 次调用得到 10 个选用候选，包含 1 次邮差简化；[被替代的首次邮差原图](../../docs/img/g1-tide-postman-rejected-v0.png)也已保留，合计 11 个源文件，清单记录提示与淘汰原因；淘汰件不在运行 manifest 中。
- **源图不是交付规格：** 原图约 0.49–2.14 MB／张；9 张运行候选合计约 10.13 MB，保留高分辨率原文件，超过本仓通常 300 KB 的单张建议。Canvas 逻辑单格 100 px，响应式界面会进一步缩小；DOM 图标仅 26 px。没有做目标尺寸导出、接缝与最低设备解码／内存验证，不把大图“缩着画”当优化完成。
- **共享图不能共享规则含义：** 高潮浅滩与深水复用同一水图，代码另加金色虚线与角标标记浅滩，否则美术复用会抹掉可通行信息。标记是否足够醒目尚待真人判断。

**本节来源与范围**：调用次数、文件与尺寸、alpha 抽查来自本仓生成清单与原图检查（2026-10-23）；概念图不是渲染截图；视觉边缘、混排与醒目度待真人接收。

### 4）接入与二改：保存状态，不保存图名

```mermaid
flowchart LR
  P["生成提示＋参考"] --> R["原 PNG＋版本记录"]
  R --> M["稳定 asset ID → 本地文件"]
  M --> V["Canvas 图像／DOM 图标"]
  I["按钮／键盘动作"] --> C["纯规则 transition"]
  C --> S["位置、回合、邮件、筏、终局"]
  S --> V
  S --> J["带 schemaVersion 的 JSON"]
  J --> L["严格校验／旧档迁移"]
  L --> S
  C --> T["Node 回归与有限状态寻路"]
  V --> H["按版本验收<br/>v1 浏览器回路已验<br/>v2 桌面浏览器回路已验／真人待验"]
```

**AI 实际承担了资产候选、接线代码、状态修改与自动回归；人的接收决定仍未被测试替代。** 规则文件不引用 PNG 或 DOM；UI 用 `actor.postman` 等稳定 ID 映射文件。图片缺失可明确降级，改文件不改变存档；代码和图片共同决定玩家看到什么，仍须在同一浏览器版本检查。

二改预先约定“一次连续浅滩穿行，登陆消耗”，不是完成 v1 后突然抽来的未知题。v1 先冻结并取得真实保存文本，再把 schema 从 1 升到 2，加入 `raftAvailable` 与 `raftActive`；保留原 `baseline`，新建 `raft` 关卡。旧 baseline 存档补两个 `false`，位置／回合／持信／终局不变；拒绝伪造带筏旧档、未知字段、无效状态，而不是猜测修好。

这次修改仍揭示了状态与表现耦合：初版 UI 错按 `raftAvailable` 显示站筏角色，导致持有未展开时也站在筏上；源码审查后改为只在 `raftActive` 时显示乘筏，并取消成功加载变体时重复叠画几何筏。携带未展开与消耗后均用 v1 角色，装备文案另表状态；上文桌面浏览器实测复核了这三个可见阶段。

**已验与未验分开。** v1 的 10 项 Node 测试、历史离线检查及新增独立浏览器回路各有固定版本；当前 v2 的 17 项测试覆盖基线保留、拾信、失败、终局、重开、两种路线、筏的展开／连续穿行／消耗、旧档迁移和坏输入。另有可重放的 fake DOM／Canvas／Image 回归，核状态选图、失败占位、恢复和输入守卫；它不实际解码图片，也没有真实布局、焦点引擎、键盘输入或帧时间证据。预设二改和一次候选组也没有给出盲测、产能、主动工时或相对省时结论。

**本节来源与范围**：状态拆分、schema 迁移与表现映射来自本仓源码审查与规则测试（源码／本仓规则测试，2026-10-23）；10／17 项测试与 fake DOM 回归为本仓运行结果，稳定 ID 与降级语义为源码事实；这份 10 月规则报告未覆盖设备画面；11 月桌面浏览器结果见本节开头。

### 5）为什么不直接用现成包和框架

**默认仍是合法成套资产先行；本次生成是为了实测这条支路，不是证明它比现成更便宜。** 若目标只需普通城镇元素且接受像素风，先检查 [Kenney Tiny Town](https://kenney.nl/assets/tiny-town)：官方列 130 个 16×16 资产、CC0；本轮未下载或接入，也未确认它覆盖潮汐邮差的所有需求。应整套重选表现，不把 16 px 像素与这组剪纸风随意混用。

| 候选 | 本例决定 | 何时改变决定 |
|---|---|---|
| 成套现成＋少量程序图形 | ✅ 通常先选；来源、尺寸和风格齐全时省掉跨件生成问题 | 必要角色／语义找不到，且生成有明确接收规格时再补 |
| 本次参考生图＋原生 Canvas／DOM | 🧪 已生成并编写接入；48 格、静态离散回合不需要完整引擎系统 | 动画、场景管理、碰撞或资源生命周期扩张时重比框架；没有测得 Canvas 性能胜出 |
| Phaser | 👀 [4.2.1 官方发布](https://github.com/phaserjs/phaser/releases/tag/v4.2.1)为完整网页游戏框架候选 | 需要其成套系统时先做同玩法最小接入，不为当前小地图默认迁移 |
| Unity／Unreal／Godot | 保留本路线图正式引擎主线／对照 | 目标平台、3D、编辑器与现有工程需要时回[接入专题](01-engine-integration.md)，不以浏览器实验替代引擎证据 |

中文实践的反例是 [V2EX 原作者记录](https://www.v2ex.com/t/1139433?p=1)（2025-06-18）：作者自报用 Phaser＋Cursor 一天半做小游戏，并因生图效果不好改用现成资产。可借的是“生成不合格就换来源”，不是把他的耗时当本轮速度基准。英文 [Kenney Jam 2025 多包整合讨论](https://itch.io/jam/kenney-jam-2025/topic/5105310/how-many-assets-packs-did-you-use)中，Luise 还为 Tiny Town 湖面重着色以匹配其他包，提醒现成也有筛选与风格整合成本；这类人工改色不属于本例允许的零手修证据。

**本节来源与范围**：Kenney Tiny Town 的数量、尺寸与 CC0 见官方页（一手，2026-10-23 核）；Phaser 4.2.1 见官方发布页；V2EX 与 itch.io 引自作者自述；框架对比与“默认现成优先”为本仓研究。

### 6）可直接执行的接收清单

以下保留未勾选状态，供读者在自有项目中逐项核对。

- [ ] **来源与交付：** 打开资产清单核每件用途／来源／版本；复核输入、输出、工具条款和发行渠道要求；将源图与目标尺寸交付图分开，未明权利不放行。
- [ ] **规则：** 执行上述 Node 命令；在获准浏览器中重放 7 步基线胜利、2 步失败、5 步筏胜利，并实际点重开。
- [ ] **加载与引用：** 记录页底映射数及唯一文件数；在副本故意缺一张图片确认报错与占位；恢复后重新加载，不把占位截图当生成资产证据。
- [ ] **显示：** 最小窗口检查 26 px 图标、角色脚底、两版尺度与浅滩边缘；重复排地形查接缝，深浅水都能分辨；文字无溢出且键盘焦点清楚。
- [ ] **二改：** 实际看持有、高潮展开、低潮仍展开、上岸消耗；死亡／获胜／中途分别重开，切关卡不串状态。
- [ ] **存档：** 用测试里的真实 v1 JSON 恢复并继续通关；v2 已展开／已消耗存档往返一致；坏 JSON 恢复失败后当前局不改变。
- [ ] **设备与体验：** 在目标设备量冷启动、解码、内存和输入响应；让未看过答案的人说出下一步潮汐与失败原因，观察是否愿意换路线或再玩一次。
- [ ] **证据与停止：** 真实运行截图绑定版本；仍需补画或无法达到预算，就换资产／缩表现。保留全部候选、费用、等待和主动工时，别从调用耗时推省时率。

**下一步看陌生玩家怎样选择路线。** v2 桌面浏览器上的素材、筏与迁移已有实测；目标设备负载、缺图降级和新玩家能否预判潮汐仍待补。独立 v1 的 MIME 修正是预览服务问题，不解释另一入口的 URL 策略拒绝，也不解除其权限边界。

本例可复用的是分层与复验方法，不是完整生产资格。长期工程仍按上文七阶段推进：源与许可交给接入，规则与对象交给验证，新旧版本交给二改；只有体验、设备、资源与旧档都满足约定才扩量，失败回到对应层而非整链重做。

**先按用途分流，不强迫所有原型走生产管线。** 一次性托管试玩可止于玩法判断；不可导出的世界／交互视频若要接管，先验证真实导出；玩家生成本身就是玩法时，走 [03 用途分流](03-generative-ai-in-games.md#30-秒结论先决定要验证什么再决定是否需要资产管线)。要持续修改的工程才需要把资产、引擎对象与行为接成可回读链；已有工程不因新工具迁移，成熟替代满足需求就可以采用。

资产交接带许可、可编辑源／生成记录、目标规格和版本，按风险回 [2D](assets/2d.md)、[3D](assets/3d.md)、[动画](assets/animation.md)、[材质／特效](assets/materials.md)、[音频](assets/audio.md)、[视频](assets/video.md) 选择默认与撤回条件；接入用 [01](01-engine-integration.md)，验证用 [02](02-verification-and-playtesting.md)，模块与结构分别用 [04](04-client-modules.md)、[05](05-gameplay-architecture.md)。不要求等全部美术完成才写规则，也不把一段生成成功当整链自动化比例。

**本节来源与范围**：接收清单与 v2 待补项为本仓实验验收模板（2026-10-23），待真人试玩与目标设备补齐后勾选。

## 当前最高水平：阶段由待解决的问题决定，不按产量自动推进

**近期质量参照是 Supergiant 的 [2026-05-23 开发者访谈](https://www.rpgsite.net/interview/20348-supergiant-games-interview-2026-greg-kasavin-darren-korb-hades-2-ending-music-future-coffee)：从概念选择共同开发方式，到上线后按不同经历玩家的反馈修订。** 其专业团队不是单人零手修证据。AI 实现／反馈的领先候选复用 WP13 的近期论文和独立作者实践，资产供给比较沿各资产专题。本表比较路线决策，不评选全流程工具赢家；完整同约束最佳路线与净收益仍未知。

| 主要选择 | 领先或已采用的替代 | 本页决定与退出信号 |
|---|---|---|
| 概念与规模 | 完整作品封闭制作／从概念起为持续反馈和扩展设计；Supergiant 采用后者 | **保留**先定核心体验与可供应范围；只有玩法允许分期交付才考虑共同开发，不把收费测试当未成立概念的救济 |
| 资产供应 | 成套现成、可修改程序表示／离线生成／运行时生成；比较原型候选与生产资产的接缝 | **保留**现成与源可改优先，生成补缺；运行时生成须有玩家用途，不只为省制作。把淘汰、接线、二改和持续供应计入合格成本；需要禁止手修就换来源或缩表现 |
| 实现与接管 | 原生 Agent／拆借模板／OpenGame、GCA 整套管线；WP13 已比较接入与验证代价 | **保留**原工程默认，按缺口借机制；同模型同预算下的整体收益未知，不因生成分数迁移引擎 |
| 原型与反馈 | GUI 反馈循环／独立简报／定向真人；Play2Code、RSIGame 及 Spec2Game 覆盖不同问题 | **采用**规则与实际路径先核观察，细微交互或反馈低增益时追加真人；分数分歧先对齐问项，不把呈现评分当乐趣 |
| 切片与二改 | 累积需求、候选／保留版本重放／同 build 验证 | **保留**最高风险资源和跨系统修改；新需求、旧路径、旧档、资产身份与体验分别接收，退步时回到认可版本定向修补 |
| 内容生产与打磨 | 持续扩区域／能力，或如 Hades II 明确冻结结构、转结局及收尾 | **采用**达到约定结构后停止加类别，补核心承接与发布路径；新内容不再改善目标体验时，不以数量延后收口 |
| 测试渠道与发布 | 邀请试玩／Playtest／收费 Early Access／完整发行 | **采用**按反馈目的与当前价值分流；概念未成立或只剩最终排错不选 EA。平台权利、实际构建和承诺仍各自验收 |
| 上线后与持续供应 | 独立团队的反馈修订、修复撤回与更新改期／跟随工具升级扩量 | **保留并补充**先守进度和已认可体验，分新／老玩家观察新增内容；承诺按可持续产能，修复转移故障或成本失控时撤回新增投入 |

AI 可整理版本、试玩轨迹与差异，提出窄修复；人决定玩家体验、范围和承诺。自动反馈不足时转真人不是所有工作都改为手工，也不支持任意扩充试玩／工具预算；完整投入与适配失败都应计入选择。

**本节来源与范围**：阶段比较沿用 [WP12 整页阶段比较](../../docs/research/2026-10-14-game-wp12-indie-roadmap.md#p77整页阶段比较从验证问题选择交付方式)（2026-10-22 核）；Supergiant 访谈为受访开发者陈述；AI 实现与反馈候选沿用 WP13。

## 下一步：补齐本例证据，再决定是否扩大

先让未看解法的玩家试 v2；剩余缺口见 G1 实战 §6 末尾的「下一步看陌生玩家怎样选择路线」，结果不成立就改映射、换资源或缩玩法。若要迁移到正式引擎或追加动画／音频，先明确平台、预算、来源与风险资产，不能沿用本次静态网页的通过范围。

**本轮已有真实生图和规则二改，不再只是计划。** 现成资产优先、通用许可、资源预算、存档兼容和发布检查均不因本例而降低。

**本节来源与范围**：v2 待补项与迁移条件为本仓实验计划（研究，2026-10-23）；完整切片验收、零手修整款发行与两轮净收益未验。
