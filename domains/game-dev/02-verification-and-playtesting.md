# 游戏验证：按缺少的证据选择试玩方式

## 1. 30 秒结论：这次改动，什么结果还没有证据？

**✅ 先用项目已有入口回答具体问题，再补缺少的观察；不按“单测→接口→像素→人工”的阶梯建设。** 编译通过只说明代码入口成立；状态正确、输入可用、画面清楚和玩家愿意继续玩，是四种不同的待证事实。真人反馈从核心玩法原型就开始，不排在自动化全部完成之后。

**第一步：把这次改动要证明的结果写成一句可观察的话**（例如“暂停后松键不会释放攻击”），在下表找到对应的行，用现有入口验证；现有入口答不了，才补最小观察手段。

| 现在要决定什么 | 优先采用的观察 | 什么情况下换／补手段 |
|---|---|---|
| 规则、费用、奖励次数、状态转移是否正确 | 现有纯逻辑测试；保留触发错误的动作序列与预期结果 | 错误依赖场景对象、物理、异步或引擎生命周期时，补真实运行路径，别继续扩大 mock |
| 角色、场景和物理是否真的在运行 | 现有 PlayMode／Functional Test 或可调用的运行时入口；观察相关对象、时钟和动作结果 | 编辑器通过但目标构建不同，就查目标构建；工具连接成功、进入 Play 都不足以证明玩法推进 |
| 长链交互能否走通，哪些状态不可达 | 已有状态快照＋玩家动作入口；需要时保存最小复现场景 | 文本／回合制通常适合；实时画面、设备绑定或呈现时序是问题时，补对应输入与画面，不另写一份游戏逻辑 |
| 改键、焦点、暂停菜单是否可用 | 经过实际输入系统与 UI 路由的测试；目标设备实际操作 | 调用按钮业务函数绕过绑定／焦点；引擎合成输入也不能证明 OS 与外设路径，设备问题须在目标设备复核 |
| 画面、动画、音频是否退化 | 固定场景的截图差异、动作录像／听验和目标设备帧时间；与已认可版本比较 | 静态差异适合找变化；拖影、遮挡、节奏、声音竞争要看连续过程，不能靠一张“漂亮截图”验收 |
| GUI 试玩没进展，是否继续自动改 | 核关键动作是否送达、玩家是否到达待验情境，再看反馈是否提供新信息 | 操作器漏控件先修测试器；后期细微交互或反馈重复时，保留旧版并追加独立试玩简报，不盲加轮数 |
| 自动分数与试玩感受冲突 | 分开可执行、规格符合、下一动作可理解与乐趣，先对齐评价问项 | 规格失败先修；可读性分数不测乐趣。问项已一致仍冲突时，再查裁判与目标玩家差异 |
| 动作是否有力、挑战是否公平、玩家是否想继续 | 让目标玩家完成具体情境，观察误解与操作，再比较候选 | 指标定位问题，人决定目标和取舍；自动通过、Agent 自评或短时玩通都不能证明长期乐趣 |

若改动只影响一个公式，无须为此建设整套试玩接口；若问题是第一分钟不好理解，也不应先把模拟对局跑到上千场。批量模拟适合已有可执行规则与明确统计目标；代理策略的胜率不直接代表真实玩家平衡。

**🧪 首次进入的提示可见性、系统引导与玩家自行发现要分开验。** 先从拟分发版本的默认入口进入，记录系统是否主动摆放目标、转镜或选中目标，玩家接管后的第一次选择及其可见结果；测试脚本已知目标的真实按键通过，只说明操作路径可执行。要验证目标能否自行发现，让没看过答案的人按正常提示先试，并把系统引导状态单列；不要误把“关闭弹窗”当成无辅助探索，也不为此另写一套游戏逻辑。

《Spider Simulator》首版合入耗时 80 分钟是作者自报，并非完成品质验收。默认 Play 改为开放厨房后丢失了原计时模式的新手引导；维护者在 [PR #76](https://github.com/marginsystems/spider-simulator/pull/76) 报告首次捕获的 50% 分位时间 8.8→2.8 秒（每组 24 次模拟）。[固定模拟源码](https://github.com/marginsystems/spider-simulator/blob/309bc393b682ad210d5eb6a802158362b9e1d450/tools/beginner.mjs#L34-L64)直接读目标世界坐标转向，`--old` 仅关闭引导参数，不是旧版真人复测。随后 [PR #91](https://github.com/marginsystems/spider-simulator/pull/91) 的[公开 v1.18.1 游戏包](https://github.com/marginsystems/spider-simulator/releases/tag/v1.18.1)增加关闭 Tips 的设置；[浏览器回归](https://github.com/marginsystems/spider-simulator/blob/8387a899f212654e006aeb7038509c4c70d5c152/tools/check.mjs#L65-L89)检查刷新保留设置、浏览器按下／松开空格、瞄准标和笔记解锁，弹窗不显示；[同版镜头引导](https://github.com/marginsystems/spider-simulator/blob/8387a899f212654e006aeb7038509c4c70d5c152/src/main.js#L101-L105)仍自动朝向目标至玩家接管，且[每帧入口](https://github.com/marginsystems/spider-simulator/blob/8387a899f212654e006aeb7038509c4c70d5c152/src/main.js#L372-L374)不因 Tips 关闭而停止。因此可确认源码中的两件事并不等价，不能从回归结果推断玩家自己发现了目标。来源：[开发者复盘](https://mergestorm.ai/blog/threejs-game-built-with-agent-skills)、上述 PR 与固定源码／[发布物清单](https://github.com/marginsystems/spider-simulator/releases/expanded_assets/v1.18.1)（2026-12-28 核；作者报告及静态源码核读，本端未运行或真人试玩）。

**🧪 场景美术承诺的是某个具体动作可用，而不只是目标好看。** 对可操作设施，先从真实玩家视点辨认部件及状态，沿正常输入入口确认可见区域确实接受对应操作；在相邻不可操作区与交界处也检查反馈。有边界容错时，要确认它实际选中了哪个有效部位，不用无条件放宽整个区域来掩盖美术与规则错位。离散设施优先复用同一功能状态与区域描述，不必为此引入体纹理或计算着色器。

《Cairn》（2026-01 发售）把能否放置普通岩钉融入岩面外观。着色器为隐藏低分辨率 3D 遮罩的体素边缘而扰动坐标后，CPU 按原始体积判断与玩家所见边界错位；团队让实际接触点的计算着色器查询复用岩面着色器同一取样代码，再在有限邻域寻找有效位置，解决精确边界在体验上反而不公平的问题。光滑棕岩仍可攀爬，特殊岩钉也不受普通岩钉限制，因而视觉规则不应被理解成整体禁入。另一个生产陷阱是同一岩石模块任意缩放会改变抓点尺度：14 个基础岩石各增加小／大尺寸变体，由 Unity 按实际尺寸切换以保留可用抓点，而非只验几何和外观相似。其早期试玩中熟练攀岩者倾向先看岩面规划路线，普通游戏玩家倾向直接上墙；未公开样本数，不能外推新手成功率。来源：[技术美术总监复盘（4 月 17 日）](https://unity.com/blog/cairn-technical-art-rendering-gameplay-rock-materials)、[实际发售玩法说明](https://blog.playstation.com/2026/01/29/cairn-8-advanced-climbing-tips-to-make-it-to-the-summit/)、[美术与动画负责人制作访谈（12 月 1 日）](https://www.autodesk.com/blogs/media-and-entertainment/cairn-autodesk-maya/)、[开发者试玩观察](https://www.thegamebakers.com/cairn-in-depth-gameplay-presentation/)（2026-12-28 核；商业项目作者经验及独立平台攻略，本端未运行）。

**专用管线的“可交付”状态也要看降级项：** GCA 固定版本默认允许视觉供应商失败转警告；同 build／URL／运行回执能防陈旧证据，却不能证明未执行的视觉、压力或真人检查已通过。采用时核真实报告和覆盖，不撤掉上表仍适用的通用检查。

**本节来源与范围**：观察选择归纳自公开文档、作者案例与既有源码研究；GCA 降级与证据绑定见 [源码边界](../../docs/research/2026-10-14-game-wp13-agent-config.md#53-gca采用证据绑定机制不把配置通过当全面放行)，2026-10-20 复核；其余判断核实 2026-10-22（UTC+8）。

## 2. 工具到底观察了哪一段

**同帧多次rAF回调不是多帧，也不是时间倒退。** 全局包装`requestAnimationFrame`会同时观察游戏与测试器的回调；同一渲染时刻可以共享时间戳。保留所有原始回调，把相同时间戳的CPU耗时合计成帧CPU，另报每回调分布、回调数、独立帧数及独立帧间隔；不得删除零间隔样本来伪造流畅，倒序、缺值、负值仍拒绝。测试器的就绪等待用定时轮询，减少自我污染，但未记录回调身份时不能认定额外回调来自谁。CPU耗时与rAF间隔均不是GPU计时。

在 [MOBA-Like 固定检出 `c903a4e`](https://github.com/dbvv1/MOBA-Like/tree/c903a4e738b9224a3e5f677894cd1d3fece7eb63) 的根目录先运行 `npm ci`，再运行 `npm test -- tests/client/browser-smoke/full-match.test.ts`。这是 Vitest 单测，不启动浏览器；覆盖同帧双回调、全部同时间戳、倒序和非法值等情形（Node 24.22.3 实跑 9/9）。[原观察器修复](https://github.com/dbvv1/MOBA-Like/commit/b8a377078e15c0dd2fb7c367b0bf24adbee09468)核实于 2026-11-12。旧证据离线重算只能验证统计口径，不能补齐未执行的整局、交互或对照性能。

**✅ 复用现有测试／调试入口；发现观测缺口才加一个窄接口。** 项目没有 MCP 不意味着不能测试，也不因此要求安装。下表只列会改变选择的差别；具体接入见 [Unity](unity/01-toolchain.md)／[Unreal](unreal/01-toolchain.md)。

| 已有入口 | 能得到的证据；选择边界 |
|---|---|
| Unity CLI／Pipeline | 当前 Pipeline 提供时，`status --format json` 的 `frameCount`、`playerLoopTicking` 可帮助确认 PlayerLoop 推进；字段缺失改用既有进度观测，否则标明未验证，不能判为停帧；还要读本次涉及的玩法状态，不能把帧数增长当作伤害／物理已执行。 |
| Unity Input System 1.19 | `InputTestFixture` 用隔离的输入系统与合成设备测试绑定、交互和输入处理；不依赖真实平台后端／硬件。适合可重复的输入回归，外设与 OS 问题仍需实机。 |
| Unreal 5.8 | 原生 Functional Testing 可测关卡，Automation Driver 模拟应用收到的键鼠输入，现成定位器面向 Slate；当前文档未提供手柄／触摸支持。别把它写成通用真实设备试玩，也不因有 MCP 就假定所需测试工具已暴露。 |
| Roblox Studio MCP | 官方提供 `playtest` 子 Agent、状态／日志／截图与键鼠模拟；`character_navigation` 是另一个移动入口。导航到位置并不能证明玩家按键、UI 焦点与操作提示正确；回读应选对 Studio 实例及 Client／Server 状态。 |

缺少覆盖时直接报告具体缺口（如“逻辑序列通过，手柄返回菜单未验证”），不把单一入口通过扩写为全量验收。

**开跑前先检查自动化能否完成配置。** 定位到控件不代表能操作它，隐藏面板中的下拉框仍会等待可见。验菜单时走正常展开路径；固定画质的测试预设可以明确跳过这项可见性检查，但仍须触发原设置事件并核保存值，不能把预设当菜单可用的证据。

<a id="handling-regression"></a>

### 手感回归：数值规格、真实按键探针、类人合成玩家

**先沿玩家实际按键入口验方向、短拨和松开，再用合成玩家批量找回归。** 固定初速、初态与帧步，记录键的按下／松开、首次响应、带符号角度／位移、峰值与松键恢复；探针须走真实按键绑定与输入处理，不能直塞物理输入轴（否则会漏检绑定反向或短按满舵）。

- **同变量对照**：比较两套操控时复用同一路段、初速、相机与渲染配置（如 [Star 预览脚本](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/tests/road-driving-preview.mjs#L7-L23) 切入口会同时改变多变量，只回退外观不够）。
- **先验绑定与消费**：分别轻拨左右键，记录带符号的转向请求；同方向有两个绑定时，按住两键后只松一个，转向应持续到两键都松开。记录实际消费的模拟步数。若按下和松开落在同两次采样之间，零响应只记漏采，不判灵敏度低；长帧补步也可能让标称短按多消费几步（[《余潮》探针](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-aftertide-race/tools/check-keyboard.mjs#L143-L159)）。
- **分别校准反向和过敏**：在测试副本里，交换左右绑定，确认同一输入的转向请求反号；再只让按下时直接到目标舵角、保留正常松键回正。后一个反例须在相同的非零消费步数下拉开实际舵角与车身偏航，才能证明探针能抓住轻拨过敏。别用长按替代短拨，也别用坏夹具的数值当产品阈值。
- **跨步渲染另测**：在两个模拟步之间插入渲染，分别查可见角度和模拟角度，不用平滑后的画面代替权威状态（[FPS 固定步长测试](https://github.com/dbvv1/FPS-Like/blob/720450c790d4e2ae84bab6b4c8feabbe39c809c5/tests/offline-training-v1/client-squads.test.ts)，需 Node 22.13+）。

**失败反例：灵敏度翻倍不一定造得出坏版。** Star 的键盘已经给出 ±1；灵敏度乘上去后又限幅，调高也不会增加数字键请求。把原按键处理接到固定版 [Road 模型的限幅和舵角速率](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/road-vehicle-core.js#L29-L52)，灵敏度 1 和 2 的短拨轨迹相同；交换绑定能反转请求，只去掉按下时的舵角速率限制则能放大短拨的舵角和车身偏航。[本端隔离实测，2026-11-29；未跑整车客户端或浏览器]

**坡面吞跳：先重放失败的按键，不要先加离地宽限。** 在按下跳键的物理帧，对照接地标记、前一支撑体、脚底多点到碰撞面的净距与速度。一次 Godot 原生试验中，角色距原静态坡面仅 0.108 mm，按键却因未接地被拒。每帧在 4 mm 内吸附，虽把 99 帧内的微小落地从 10 次降到 0，却让原本会被下层接住的跌落变成越界。可回退的修复只在跳键被拒的当帧、足底仍由同一静态坡支撑时，调用 [`apply_floor_snap()`](https://docs.godotengine.org/en/4.8/classes/class_characterbody3d.html#class-characterbody3d-method-apply-floor-snap) 重新确认接地，再走原起跳逻辑；该方法不考虑速度，不能把它当作可跳判定。本例取 1.5 mm 上限，0.108 和 0.438 mm 时恢复起跳，1.794 mm、越过坡沿及从转台起跳后的空中二次按键均不补跳。同入口重放主路、转台和失足重攀，原本合法的输入、事件、支撑与采样姿态均未变。此阈值不跨角色照搬，候选默认关闭，真人手感未验。（Godot 4.8 原生实测，2026-12-31。）

**用有限反应与误动作的合成玩家跑整圈，分看成绩与驾驶行为。** 代理经同一键盘入口并加感知噪声与反应延迟（如 0.2 s 级别，覆盖多档种子），除完赛率外单记碰墙次数、持续接触秒数与录像回看（[Solid Rally](https://arxiv.org/html/2209.00459v1#S5.SS1) 显示同分下碰撞/出路时间窗仍可差 3–4 倍）。最终舒适度、抓地感、声音与乐趣仍由目标玩家实玩裁决（[赛车样本记录](../../docs/collaboration/demo-trial-20261117.md#赛车类人合成玩家能否替代部分人工试玩)）。

**主动观察镜头必须验移动中回追踪。** 通过实际入口走「按住观察键、环视、松键后立即移动／起跳」，与停稳松键分测。独立重放正常追踪镜头作逐帧参考，若角色权威轨迹分叉则先查输入或状态污染；记录松键后的连续位置／最短旋转角残差、最大单帧位移／转角和稳定恢复时间。在实际起跳帧检查拟落台前沿与有效落脚面的视锥投影、实体／纯视觉遮挡，不只看角色中心和通关；投影和射线通过仅证明几何可见性。

**校准瞬切负例。** 在同一冻结物理轨迹上，选远离追踪位姿的松键帧，从该帧起直接采用逐帧正常追踪参考（取消过渡），保持物理、输入及帧步不变。若残差立即归零而单帧位移／转角探针未检出瞬切，就修探针；阈值依据认可的基线与目标设备。

**整局、帧耗与长帧定位按同一口径采集：**
- **自然终局与整局录制分离**：从开局按真实玩家入口推进到自然终局（超时记未完成，不截断凑数）。帧耗采集与视频录制必须分开跑：同一输入先关截图/录屏采连续帧耗时，再开录制排查遮挡/闪烁（同开截图与录屏曾将最长帧从 33.4 ms 拖至 283.4 ms）。
- **原始帧时间戳与统一 p95**：采连续前台 rAF 原始帧间隔，不过滤长停顿，按同一最近秩算法（`ceil(0.95 × n)`）算 p95、最长帧与超 50 ms 次数；单用 p95 会掩盖连续慢段与稀疏卡顿的差别（详见[《雪线回波》实测记录](../../docs/collaboration/demo-trial-20261117.md#第六批11-24换生产手段用-blender-重做枪手和雪山)）。
- **定位与自动画质**：定位局部卡顿按「旧件 → 只开新件 → 旧件」对照并记路标和连续慢段时长；评测自动画质严格区分冷首局与热重开（结算与倒计时渲染会污染降档控制器初态，见 [Star `auto-quality.mjs`](https://github.com/dbvv1/Star-Rush-Reborn/blob/1bfd8fd803de232ca66043b8009d8bef7ee34fec/auto-quality.mjs#L16-L65)）。

**短命效果在交付时留快照，不在整局末尾查存活。** 接受指令不等于效果已交付。用只读快照在效果存续窗口内同时记录实际生成的对象、位置、到期 tick 和匹配的表现对象；后续检查界面与重开时复用这份快照，别要求效果一直存活。没生成、没接入表现层、错位置或观察时已经过期都不算通过。

MOBA-Like 的原检查在 R 技能及多轮 HUD 改尺寸后才问 E 区域是否还在。在原版的固定步长 CPU 复现中，Morrow E 于 tick 11 生成区域并挂接两个网格，147 按期移除；到 191，旧断言会报失败。用项目的固定步长入口核交付与到期两个点，可以检验断言时序；网格记录不是屏幕像素，也不能据此确定历史浏览器失败原因。[原浏览器断言](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/tests/client/browser-smoke/run.mjs#L208-L217) · [技能时长配置](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/content/catalog.ts#L483-L501)（本端 CPU 实测，2026-11-17）。

**只闪一瞬的画面异常，按实际动作对齐连续原分辨率画面：**
- **双组同窗采样**：从普通入口固定初始站位、视角、武器与画质，用真实输入触发动作（如腰射一发），保留含 HUD 的连续原分辨率帧，标记出枪后首个完成合成帧并核查前后是否漏帧；再从同一初态不触发动作采集对照时间窗。
- **先抓旧版再验修复**：验修复必须先用同一采法在旧版稳定抓到异常，再比新版；旧版未复现或关键时间窗掉帧，只能记“本次未复现”。
- **隔帧采样漏检反例**：60 fps 序列仅在第 11 帧出现异常时，隔帧采样从偶数帧起采会 100% 漏检，录像标称帧率也不证明逐帧采齐（玩家单帧闪烁反馈案例见[《雪线回波》实测记录](https://github.com/dbvv1/a1dbv/blob/0696361e90c4c0893dbd08cdc46f6754f9d93210/docs/collaboration/demo-trial-20261117.md#L194-L204)）。

**第一次看危险预警，要有交战上下文，但不给命中结果。** 从预警前一小段开始，以正常速度播放整个玩家视野；保留单位、地面特效及其它提示，不先圈出目标。到命中前即停，请没见过技能的人先答「哪里危险、往哪退」，再播放命中并看定位图。不用已知答案的反复看图替代第一次判断。这个试验看提示能否被发现与理解；要测实际逃脱，还要让玩家操作并核碰撞外沿已离开伤害区，不能只看角色中心。

**直接试用：取 MOBA-Like v24 的同一段交战。** 以 [固定版 `fa3076f` 的拍摄入口](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/docs/capture.md#请求与逐帧合同)为例，打开：

```text
capture.html?shot=gameplay&seed=1&input=march&t=18.8&frames=109&lighting=forest-light-v1&materials=quiet-family-v1&scene=forest-lane-v1
```

1. 以 60 帧／秒播放第 0–103 帧，不给读者看后面的判定或图注。此样例从第 64 帧开始出现 Veyra R 预警，第 104 帧才命中；前导时间不算进反应窗口。
2. 记录第一次回答后，播放第 104–108 帧并核实际伤害。加长窗口比只从 19.8 秒开始多 1 秒交战上下文；在原 `CaptureSession` 和 `createEffects` 的 CPU 复跑中，新增 60 帧没有目标预警，后 49 帧状态与特效逐帧相同，仍在 tick 596–615 预警，616 结算（0.67 秒）。[伤害范围按目标半径扩展](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/sim/simulation.ts#L1140-L1170)。
3. **只在首次回答之后区分「看见施法」和「找到危险」。** 若读者只说看见角色抬手，回看第 50–63 帧；若指出了圈却以为它是持续区域，就单独记为误读生效时机。固定版的 `CaptureSession` CPU 复跑在第 50 帧（tick 589）收到施法开始事件，第 64 帧才出现地面预警；[共享施法动作](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/asset-pipeline/presentation/motion-state.js#L8-L51)不标出地面落点，[虚线轮廓](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/render/effects.ts#L131-L158)没有倒计时。别把早到的动作算成额外的地面预警时间。
4. 保留三个画面参数：[普通首页](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/index.html#L1-L2)默认是森林场景、森林照明和 quiet 材质，[独立拍摄页](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/capture/client.ts#L60-L76)不继承，不带参数三项都回到 baseline。它不含玩家 HUD，只用于场内提示。上述定位是 CPU 实测，GPU 画面、新玩家的读图与反应仍待验（CPU 定位核实：2026-11-18、2026-11-22）。

**预警持续时间不是可反应时间。** 要核能否走出伤害区，复制预警前的输入，沿测定路线把同一移动指令延后几个 tick，读结算时的角色碰撞外沿和实际受伤事件，不用圈宽与最高移速代算。上例保持原导航、单位和 AI，沿离开圆心的方向下达移动：预警出现后最早下一 tick 生效；额外等待 2 tick 时成功，碰撞外沿仅多出约 2 cm；等待 3 tick 时仍在范围内并受伤。0.67 秒预警在这条路线只留出约 67 ms 的额外输入余量，不代表玩家反应时间，也不代表别的路线。盲看片仍只判读图，不把看到圈就当成能躲。依据：[命令、伤害与移动的执行顺序](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/sim/simulation.ts#L264-L291)（本端 CPU 实测，2026-11-19）。

**本节来源与范围**：Unity CLI 帧字段见 [CLI release notes](https://docs.unity.com/en-us/unity-cli/release-notes)，Input System 合成输入见 [Input testing](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.19/manual/Testing.html)，UE 自动化与输入模拟见 [Automation Framework](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine)、[Automation Driver](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-driver-in-unreal-engine)，Roblox 试玩入口见 [Studio MCP](https://create.roblox.com/docs/studio/mcp)。引擎契约原核实 2026-10-15（UTC+8）。

<a id="deterministic-sim-and-bot-contracts"></a>

### 纯确定性 `src/sim` 门禁、类人受限代理与反透视契约

**✅ 把权威规则做成零 DOM／零 Three.js 依赖的纯确定性 `src/sim/`，先在单进程几秒跑完多 seed 百场对局，再用受生理约束与视线遮挡约束的合成 Bot 验战术平衡。** `MOBA-Like`（30 Hz，`SeededRng` 状态纳入终局哈希，[`src/sim/runner.ts`](https://github.com/dbvv1/MOBA-Like/blob/85793fe872c98ec9e2343cd6e0d1cf43b8fcede3/src/sim/runner.ts#L25-L78) 单次跑通 200 局 0 异常、3 次回放一致 `a1afe49381f7dfa4`）与 `FPS-Like`（60 Hz 整数子步 `[0, 999]`，[`src/candidates/offline-training-v1/sim/game.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/sim/game.ts#L93-L164)）共享同一条架构铁律：**表现层只消费只读快照与按 `tick + ordinal` 去重的单步事件批，绝不反写模拟状态**。

AI 编写射击或竞技试玩 Bot 时极易写出两类“假通过”作弊代码：① **全知零延迟转头**（直接读取 `GameState` 隐藏敌方坐标，单帧瞬转 180° 锁头，掩盖侧翼绕后与拉枪时间窗口）；② **贴图假烟雾与永久侦察**（烟雾只在 `src/render/` 画粒子贴图，`src/sim/` 射线未穿过烟幕球体，导致 AI 隔烟锁头；或侦察技能直接传敌方对象引用而非按 tick 过期的坐标快照）。以下 TypeScript 契约同时守住真烟幕遮挡、侦察过期、类人反应角速度限幅与热循环堆分配预算：

```ts
export interface Vec3 { x: number; y: number; z: number; }
export interface SmokeSphere { center: Vec3; radius: number; spawnTick: number; expiresAtTick: number; }
export interface ReconClue { targetId: string; lastKnownPos: Vec3; revealedAtTick: number; expiresAtTick: number; }

/** 1. src/sim/ 线段-球体真烟幕视线阻断（防止“只有客户端粒子贴图”导致 AI 隔烟透视锁头） */
export function isBlockedByActiveSmoke(
  eyePos: Vec3, targetPos: Vec3, smokes: readonly SmokeSphere[], tick: number
): boolean {
  const dx = targetPos.x - eyePos.x, dy = targetPos.y - eyePos.y, dz = targetPos.z - eyePos.z;
  const lenSq = dx * dx + dy * dy + dz * dz;
  if (lenSq < 1e-9) return false;
  for (const s of smokes) {
    if (tick < s.spawnTick || tick >= s.expiresAtTick) continue;
    const t = Math.max(0, Math.min(1, ((s.center.x - eyePos.x) * dx + (s.center.y - eyePos.y) * dy + (s.center.z - eyePos.z) * dz) / lenSq));
    const cx = eyePos.x + t * dx - s.center.x, cy = eyePos.y + t * dy - s.center.y, cz = eyePos.z + t * dz - s.center.z;
    if (cx * cx + cy * cy + cz * cz <= s.radius * s.radius) return true;
  }
  return false;
}

/** 2. 侦察线索按 tick 精确过期并深拷贝坐标，严禁向 Bot 暴露实时 Actor 引用 */
export function getValidReconClues(clues: readonly ReconClue[], tick: number): ReconClue[] {
  return clues
    .filter(c => tick >= c.revealedAtTick && tick < c.expiresAtTick)
    .map(c => ({ ...c, lastKnownPos: { ...c.lastKnownPos } }));
}

/** 3. 受人类生理约束的合成试玩 Bot（对比零延迟全知作弊 Bot：延迟环形缓冲 + 最大角速度限幅） */
export class HumanConstrainedBot {
  private readonly delayQueue: Array<number | null> = [];
  currentYaw = 0;
  constructor(
    private readonly reactionTicks = 12,         // 60 Hz 下 200 ms 视觉反应延迟
    private readonly maxTurnRadPerSec = 5.2,     // 人类手腕拉枪角速度上限 ~300°/s
    private readonly aimJitterRad = 0.018
  ) {}

  step(dtSec: number, visibleTargetYaw: number | null, rng01: () => number): { yaw: number; fire: boolean } {
    this.delayQueue.push(visibleTargetYaw);
    const perceivedYaw = this.delayQueue.length > this.reactionTicks ? this.delayQueue.shift()! : null;
    if (perceivedYaw === null) return { yaw: this.currentYaw, fire: false };

    const desired = perceivedYaw + (rng01() * 2 - 1) * this.aimJitterRad;
    let delta = Math.atan2(Math.sin(desired - this.currentYaw), Math.cos(desired - this.currentYaw));
    const maxStep = this.maxTurnRadPerSec * dtSec;
    delta = Math.max(-maxStep, Math.min(maxStep, delta));
    this.currentYaw = Math.atan2(Math.sin(this.currentYaw + delta), Math.cos(this.currentYaw + delta));

    const err = Math.abs(Math.atan2(Math.sin(perceivedYaw - this.currentYaw), Math.cos(perceivedYaw - this.currentYaw)));
    return { yaw: this.currentYaw, fire: err < 0.045 };
  }
}

/** 4. 主循环尾部帧耗（最近秩 P95/P99）与单步堆分配回归断言（抓出每帧 new Vector3 引起的 GC 毛刺） */
export function assertSimLoopBudget(stepFn: (tick: number) => void, ticks = 3000, maxBytesPerTick = 256) {
  for (let i = 0; i < 60; i++) stepFn(i); // JIT 预热
  const durations: number[] = [];
  const heap0 = process.memoryUsage().heapUsed;
  for (let i = 0; i < ticks; i++) {
    const t0 = performance.now();
    stepFn(i + 60);
    durations.push(performance.now() - t0);
  }
  const bytesPerTick = Math.max(0, process.memoryUsage().heapUsed - heap0) / ticks;
  const sorted = [...durations].sort((a, b) => a - b);
  const p95 = sorted[Math.ceil(0.95 * sorted.length) - 1]!;
  const p99 = sorted[Math.ceil(0.99 * sorted.length) - 1]!;
  if (bytesPerTick > maxBytesPerTick) {
    throw new Error(`Hot-loop GC regression: ${bytesPerTick.toFixed(1)} B/tick > ${maxBytesPerTick} B/tick`);
  }
  return { p95Ms: p95, p99Ms: p99, bytesPerTick };
}
```

## 3. 一个真实案例：答对了，为什么还走不出去？

Jeff Schomay 的 Crossword Dungeon 开发记录展示了适合状态接口的情境：网页、文字为主、回合制。他为现有游戏加 Node.js 外层，以文本呈现状态并发送合成事件，再让 Agent 建立指定情境的 fixture。正文保留的是作者公布的运行记录，不是本仓库复现。

“笼子陷阱”的关键路径是：答错被困→移动被拒绝→答对显示解脱→关闭提示→再次尝试移动。Agent 观察到房间完成而移动仍被拒绝，定位到 `state.caged` 未清除；修正后记录了坐标变化。作者随后仍人工发现其他 bug 和手感问题。

**✅ 借用的是“验证退出后的下一步”，不是“单元测试发现不了状态 bug”。** 若规则能独立调用，这条状态序列也能写成确定性测试；依赖实际事件分发时则保留运行时回归。只断言“房间完成”会漏掉“恢复移动”，换成更多截图也未必弥补错误的验收条件。这个案例支持给已有游戏补合适的观察入口，不支持所有新项目第一天先建 HTTP、文本渲染器和时间控制层。

**本节来源与范围**：案例来自 Jeff Schomay 的 [Crossword Dungeon 开发记录](https://blog.jeffschomay.com/letting-ai-play-my-game)（一手：作者报告与公开运行记录）；案例复核与采用判断为本仓研究，沿用 2026-10-15（UTC+8）。

## 4. 如何验证第二次修改：给已有动作加入暂停菜单

**✅ 先决定暂停时蓄力、输入缓冲和恢复后的释放规则，再选择能观察这些规则的现有入口。** 假设原先“按住蓄力、松开释放”已可用，现在加入暂停与设置菜单；下面是按风险组合的例子，不是每项功能固定跑几个异常场景。

- **规则回归**：用原有测试走蓄力→暂停→松键→恢复，按设计检查是否取消／保留、费用与释放次数。不是让测试自行决定“恢复后应该攻击”。
- **真实运行**：确认暂停前后相关对象与计时的变化。Unity `timeScale=0` 停止 `FixedUpdate` 和 `WaitForSeconds` 的继续执行，但 `unscaledDeltaTime` 不受它缩放；UE 的 Tick 可设置 `bTickEvenWhenPaused`。因此菜单能动、帧数增长、世界冻结可以同时成立，要检查玩法自己的时钟。
- **输入与 UI**：通过项目实际输入路径走暂停→设置→弹窗→返回，检查焦点、按键提示以及恢复后角色是否误释放；涉及改键／设备切换就加入该路径。Unity UI Toolkit `Button` 的 `ClickEvent` 与手柄 `NavigationSubmitEvent` 不同，`Button.clicked` 覆盖两者，仅调用业务回调会漏过这个差别。
- **玩家体验**：让人实际操作这段切换，确认按键释放是否符合预期、菜单是否可理解、恢复是否突兀；日志用来定位被拒绝／延迟的动作，不能替人决定操作是否自然。

**何时补接口？** 只有当前无法回答关键问题时，例如看得见“没有攻击”，却分不清输入未到、状态拒绝还是动画延迟，才在已有入口增加对应状态或时间戳。复现场景保留版本、输入序列与预期结果；不要为了自动试玩复制规则实现或改造全部架构。

### 多轮需求：先更新规则，再验收仍有效的旧行为

**✅ 每轮只维护少量会影响放行的需求状态：新增、仍有效、已替代／撤销。** 写清新期望、对应旧规则和可观察结果；旧测试用旧版留档，不再要求撤销的行为通过。仍有效的行为在新版沿原入口复验。若新规则改变了旧测试的进入路线，只改达到情境的动作序列，不偷偷放宽保留条件。

例如滚轮载具把独立重心键改成转向与倾侧耦合，随后只换场景表现。一次匿名化实际引擎回归可直接用下表分账：

| 需求状态 | 验收动作与观察 | 本次证据 |
|---|---|---|
| 已替代：独立 Q/E 调重心；有效：A/D 同时转向、倾侧 | 不再用旧 Q/E 正向断言；仅用 W/S、A/D 完成起步、短拨、松键回摆和窄路 | 新旧表现版走同一实际 InputMap，窄路约 22 s 完成，倾角与路径偏差一致；自然手感待真人 |
| 仍有效：原路线接触、跳起落地 | 同初态、同输入、核实际碰撞和速度；不直接写角色姿态 | 原碰撞面不变，原生无头运行跳跃 84 物理帧、顶点约 1.416 m、落地速度约 2.56 m/s，两版一致 |
| 仍有效：真实跌落后 R 复位 | 按实际输入走出边界，再复位并核初态，不能只调用重置函数 | 底版有该证据；新版未取得明确复验记录，待验 |
| 仍有效：玩家镜头读得到角色、路与落点 | 固定真实机位对画面；另从普通入口连续按键走过弯、跳落，最后真人试玩 | 同机位画面可读；普通 Web 首帧出现，但两种材质版连续输入观察均超时，连续呈现未知，不能归因于某一材质 |

按版本、需求版本、初态、输入、结果与证据层留一行即可；用“通过／失败／未知”记录，撤销项不计入有效项。无头、冻结姿态、普通首帧、连续实际键鼠与真人反馈各回答不同问题，不能互相补算。只有确认同一有效规则曾通过且新版确实失败，才叫回归。

**来源与范围（2026-12-28 核实）**：[3DGameAgentBench §3–4、Table 5、§6.3–6.4](https://arxiv.org/html/2612.41291v1) 与[作者开源 runner／评估器](https://github.com/suyoumo/3DGameAgentBench)（论文 2026-12-24）：65 个浏览器 3D 游戏、529 次需求，1,525 个交付接受新旧两套测试；53 个通过全部末轮测试，其中 25 个未满足至少一项仍有效旧要求，并非全是已证明的回归。仅末轮模块分 GPT-6.2-Astra／6.3-Astra（均 Codex）为 55.13／53.28；覆盖有效旧项后综合分 67.75／68.27（各套分别拟合，表内未标推理档，不能推出显著优势）。19 项规则修改的另一次研究中，76 次运行有 72 次在修改生效时通过，这 72 次随后保持通过。开源仓含示例而非完整题包；浏览器任务排名不代表原生引擎的手感、画质或商业品质。上表为现有实际开发的脱敏证据与门槛示例，非复跑论文排行榜。

### 重复 Play 与新进程：先核实这次从什么状态开始

**✅ 第二次改动触及启动、静态订阅／缓存或编辑器热更新时，保留“刚编译后的首次进入”和“不改源码的退出→再进入”两个观察；需要判断首次启动时，再用新进程走同一动作。** 复用项目已有 PlayMode／Functional Test、日志与操作入口，不新建一层试玩服务。只改无共享状态的公式、已有测试已覆盖输入输出时，无须强制双 Play。

- **Unity 使用关闭 Domain Reload 的迭代设置时**：记录 Domain／Scene Reload 开关；第一次完成动作后退出，不修改脚本、不主动刷新，再进入并核对动作结果、回调次数与本局初始状态。脚本变化触发的刷新仍会重载域，所以“每改一次代码就 Play 一次”可能一直看不到残留订阅；另一方面，关闭 Scene Reload 的历史缺陷也曾表现为首次失败、第二次成功，不能只保留较好的那次；维护反例见本节末来源。
- **UE 只改 `.cpp` 也要看改了什么**：Live Coding 后已有对象不自动获得 `.cpp` 构造函数里的新默认值。若改动涉及初始化，回读旧实例及重新完整构建、启动后的实例，并区分蓝图／关卡保存的覆盖值；不要因为热会话仍显示旧值就反复补业务逻辑。涉及 Object Reinstancing 时，另查缓存引用是否失效重建、退出是否正常。

Realm 第二次启动挂起与 NGO 首次进入漏回调的具体版本及修订见本节末来源。

**本节来源与范围**：暂停时钟见 Unity [timeScale](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Time-timeScale.html)、[unscaledDeltaTime](https://docs.unity3d.com/6000.3/Documentation/ScriptReference/Time-unscaledDeltaTime.html) 与 UE [FTickFunction](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/FTickFunction)，输入路由见 Unity [UI support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.19/manual/UISupport.html)。重复进入部分含 Unity 6.3 [Domain Reloading](https://docs.unity3d.com/6000.3/Documentation/Manual/domain-reloading.html)／UE 5.8 [Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime) 官方契约及 Realm／NGO 维护记录，具体版本与修订见 [WP10 重复进入补研](../../docs/research/2026-10-14-game-wp10-client-modules.md#重复进入补研不要让编译刷新替你重置验收状态)。引擎契约原核实 2026-10-15（UTC+8）。

<a id="viewmodel-pointerlock-and-ghost-isolation"></a>

### 跨层状态污染回归：枪模摆动解耦、指针锁重入防走火与演示存档隔离

**✅ 表现动画绝不参与弹道射线，异步焦点切换必须代数作废并清队列，自动演示局必须用单向粘滞来源位（Sticky `RunOrigin`）与玩家最佳存档硬隔离。** 三大网页 3D 案例在二改阶段暴露过三起极具代表性的跨层状态污染事故：

1. **第一人称四段换弹与枪模摆动污染准星射线（`FPS-Like`）**：若把弹道射线绑在 1P Viewmodel 的枪口骨骼节点上，移动呼吸摆动（`sway`）或四阶段换弹（`lower` 压枪 → `magazine` 退装匣 → `grasp` 托护木 → `bolt` 拉栓归位）刚结束那一帧的插值残余就会偷偷掰歪玩家准星。[`FPS-Like` `render/weapon.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/render/weapon.ts#L39-L66) 将 `weaponMuzzle` 严格限定为曳光弹与枪口焰的视觉起点，权威命中射线在 [`sim/game.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/sim/game.ts#L135-L154) 始终从 `eye(actor)` 沿 `(shotYaw, shotPitch)` 发射；且回合进入 `phase === 'over'` 的首个 700 ms 结算尾窗必须立即将 `kick/flash` 归零并撤下 HUD `#reload` 进度条（见 [`B-FPS-TERMINAL-RELOAD-BROWSER-20261119`](../../docs/collaboration/local-jobs/B-FPS-TERMINAL-RELOAD-BROWSER-20261119.md)）。
2. **Pointer Lock 异步竞态与失焦重入走火（`FPS-Like`）**：玩家按住左键连射时按 `Esc` 或切出窗口（`blur`/`visibilitychange`），浏览器释放鼠标锁与未决 `requestPointerLock()` Promise 的完成回调存在异步交错。[`input/controls.ts`](https://github.com/dbvv1/FPS-LIke/blob/3f8acbabf4ad0b0fba5a42c9dc585d95e59b3bde/src/candidates/offline-training-v1/input/controls.ts#L17-L95) 用递增 `lockGeneration` 拒绝迟到锁定，并在解锁瞬间调 `clear()` 清空 `held`、`triggerHeld` 与 `queue`，同时压入零移动与停止交互命令，杜绝重回靶场第一帧自动走火或卡死平移。
3. **竞速自动演示圈（`demoDriving`）污染玩家手跑最佳幽灵（`Star-Rush-Reborn`）**：在 [`race.js` 与 `ranking.js`](https://github.com/dbvv1/Star-Rush-Reborn/blob/fd9efc1069a89ce76a6ba4b817aae2ce4c2263ef/ranking.js#L6-L12) 原路径中，`saveFinishedRun()` 先于 `completeRaceFeatures()` 执行，且若仅在冲线那一刻检查 `!demoDriving`，玩家或自动化脚本只要在半圈开过自动演示、冲线前切回手跑，就会把机器跑出的高速圈覆盖进 `star-rush-best-reborn-road-v2-<track>`。正确做法是在起跑重置时绑定**单向粘滞 `RunOrigin` 锁存器**，并与指针锁重入清队一起固化为可离线执行的回归单测：

```ts
import assert from 'node:assert/strict';

export type RunOrigin = 'manual' | 'attract_demo' | 'assisted_test';

/** 1. 单向粘滞存档资格守卫：中途开过 1 帧自动演示再关掉，冲线时仍拒绝覆盖玩家最佳 Ghost */
export class RunOriginSaveGuard {
  private latchedOrigin: RunOrigin = 'manual';

  startNewRun(initial: RunOrigin = 'manual'): void { this.latchedOrigin = initial; }

  observeStep(state: { demoDriving: boolean; assistedHarness: boolean }): RunOrigin {
    if (this.latchedOrigin === 'manual') {
      if (state.demoDriving) this.latchedOrigin = 'attract_demo';
      else if (state.assistedHarness) this.latchedOrigin = 'assisted_test';
    }
    return this.latchedOrigin;
  }

  finishGate(dnf: boolean): { persistRecord: boolean; persistGhost: boolean; status: string } {
    if (dnf) return { persistRecord: false, persistGhost: false, status: 'skipped-dnf' };
    if (this.latchedOrigin !== 'manual') {
      return { persistRecord: false, persistGhost: false, status: `skipped-${this.latchedOrigin}` };
    }
    return { persistRecord: true, persistGhost: true, status: 'eligible-manual' };
  }
}

/** 2. Pointer Lock 代数锁与失焦清队守卫（防止按住左键切出窗口再重入时自动走火） */
export class PointerLockQueueGuard {
  locked = false;
  triggerHeld = false;
  readonly heldKeys = new Set<string>();
  readonly queue: Array<{ type: 'shoot' | 'move_zero' | 'interact_stop' }> = [];
  private pending = false;
  private generation = 0;

  beginLockRequest(): number { this.clear(); this.pending = true; return ++this.generation; }

  onPointerLockChange(canvasLocked: boolean, reqGen: number): 'locked' | 'rejected-stale' | 'unlocked' {
    if (canvasLocked && (!this.pending || reqGen !== this.generation)) {
      this.locked = false; this.clear(); return 'rejected-stale';
    }
    this.locked = canvasLocked;
    if (!canvasLocked) { this.pending = false; this.clear(); return 'unlocked'; }
    this.pending = false;
    return 'locked';
  }

  pauseOrBlur(): void { this.pending = false; this.generation++; this.locked = false; this.clear(); }

  private clear(): void {
    this.heldKeys.clear(); this.triggerHeld = false; this.queue.length = 0;
    this.queue.push({ type: 'move_zero' }, { type: 'interact_stop' });
  }
}

/** 3. 回归单测契约：验证半程演示关停不写档、迟到锁被拒且扳机零残留 */
export function verifyCrossLayerIsolationContracts(): void {
  const saveGuard = new RunOriginSaveGuard();
  saveGuard.startNewRun('manual');
  saveGuard.observeStep({ demoDriving: true, assistedHarness: false });  // 前半圈开启自动试驾
  saveGuard.observeStep({ demoDriving: false, assistedHarness: false }); // 冲线前切回手跑
  assert.equal(saveGuard.finishGate(false).persistGhost, false);         // 必须拦截幽灵覆写
  saveGuard.startNewRun('manual');
  assert.equal(saveGuard.finishGate(false).persistGhost, true);          // 下一局纯手跑恢复可写

  const lockGuard = new PointerLockQueueGuard();
  const staleGen = lockGuard.beginLockRequest();
  lockGuard.triggerHeld = true;
  lockGuard.pauseOrBlur(); // 异步锁定返回前玩家按 Esc 或切走窗口
  assert.equal(lockGuard.onPointerLockChange(true, staleGen), 'rejected-stale');
  assert.equal(lockGuard.triggerHeld, false);
  assert.equal(lockGuard.queue.some(cmd => cmd.type === 'shoot'), false);
}
```

## 5. 质量上限：可测的部分交给工具，体验取舍交给人

**✅ 把“手感不好”拆成能修改的假设，而不是写成“没有可计算标准”。** [04 客户端质量](04-client-modules.md)已结合 Celeste、Celeste 64 和 Deepnight 的公开实现，区分输入容错、运动、反馈与呈现。借用其机制时，应保持纯呈现对照与规则变化分开：视觉后坐力与实际位移不是同一改动，顿帧／缓冲也会改变操作时序。

| 具体问题 | Agent 可以推进什么 | 人保留什么决定 |
|---|---|---|
| 按了没反应／恢复后误操作 | 对照输入、动作接受、首次反馈的程序时刻；检查缓冲消费和状态退出 | 容错窗口、动作承诺是否适合玩法；程序日志不等于外设到显示器的完整延迟 |
| 攻击看不清／画面不顺 | 对比同场景运动录像、帧时间和命中反馈，找长帧、遮挡与信号冲突 | 哪个威胁应优先被看见，效果是有力还是干扰；用目标设备连续试玩判断 |
| 换素材后风格或清晰度退化 | 自动检查规格、引用、布局与基准截图，生成候选对照 | 选择认可的基准、判断风格与信息层次；不是把全部美术检查留给人 |
| 玩通却无聊／策略单一 | 汇总行为与失败位置，比较候选规则，按已定目标模拟 | 目标玩家、挑战、节奏与公平性的取舍；Agent 能帮助迭代，不能自证好玩 |

**✅ 反馈重复时，换一个明确的问题，不先换整套工具。** GUI 没玩过去先核输入与观察；已经玩通但改了几轮仍说不清改善在哪里，就保留当前可用版，请独立试玩者描述目标、卡住的位置和必须保住的体验。程序员把简报转成候选修改，再沿原路径对照。

**真人参与不等于自动获得正确答案。** 先统一情境和评价问项，再比较分歧；用目标玩家回答可理解性、挑战与继续玩的意愿。若新增简报没有可执行信息，或维护／试玩投入超过所解决问题的价值，就停止扩展反馈回路，保留有效回归与原型真人试玩。

**截图差异不是审美评分。** UE 截图比较支持容差，也可关闭 TAA、运动模糊等噪声来源；这有助于稳定回归，但若正在检查拖影／动态清晰度，就必须另外观察保留实际渲染特性的运动过程，不能用“关掉后通过”代替问题解决。

**同一机位和 tick 不够：镜头有记忆时，A、B 各自重放。** 从遮挡前同一初态与输入开始，分别跑完两版，再对齐相同 tick；只想比较定格开关时，则每次先恢复同一份完整的镜头状态。记录理想机位、实际机位与碰撞缩距，交换 A、B 执行顺序再跑一次：同一版的机位如果变了，先查上一轮留下的状态，别把差值判成画面改进。

反例：Redrock 的[固定机位脚本](https://github.com/StarKnightt/redrock/blob/028846ab4adf44358ce389f7f3a48738fc574f0b/tools/campair.mjs#L29-L65)适合在同一暂停帧看「有无整套防穿墙修正」。但[关碰撞会清除缩距、抬升和侧移](https://github.com/StarKnightt/redrock/blob/028846ab4adf44358ce389f7f3a48738fc574f0b/src/car/camera.js#L280-L354)，即使 `dt=0`。用固定版 `ChaseCamera`、同一车位和合成射线结果，有历史的开／关／再开镜头 x 坐标为 6／10／9 米；另建镜头实例并从同一初态开启，回到 6 米。（本端函数对照，2026-11-23；未用真实场景渲染或评估舒适度。）

**同名镜头也要记入口，以及修正后的实际位姿和 FOV。** 《Storm Run》在 13.72 秒直接指定 `wide` 和由 `film` 切到 `wide`，船的状态相同、视角都是 39°；后者先启用了避浪抬升。按原模拟与镜头函数在 CPU 重放，相机高度分别是 5.07 和 7.70 米。作者第四轮固定图里，前景浪遮住了大半船身；六机位没有重大缺陷是对那组图的评语，不是玩家视角验收。默认游玩这时已用 49° 追踪镜头。验 FPS 检修站时，固定图只比较美术改动；「转过墙角多早能看见操作面」须走玩家入口，按实际镜头判定。未实玩本例。[镜头分派与避浪](https://github.com/StarKnightt/storm-run/blob/d97393dfd6e2b62a3cdffcc968c4dc28437804b6/src/director.js#L18-L92) · [默认游玩入口](https://github.com/StarKnightt/storm-run/blob/d97393dfd6e2b62a3cdffcc968c4dc28437804b6/src/main.js#L119-L129) · [作者第四轮原图](https://github.com/StarKnightt/storm-run/blob/d97393dfd6e2b62a3cdffcc968c4dc28437804b6/checks/round-4/wide.jpg)和[评审记录](https://github.com/StarKnightt/storm-run/blob/d97393dfd6e2b62a3cdffcc968c4dc28437804b6/PROGRESS.md#round-4)，2026-12-27 核实。

**验某个视觉线索，先让评审指出线索位置，再回答它的含义：**
- **隔离猜测与 HUD 干扰**：例如验证赛车弯道路牌能否提前指明方向，先向非作者匿名展示同机位、同 tick 的无 HUD 场景连续帧，要求同时答对「三连箭头路牌在哪」与「指向哪」，两题全对才记首次可辨的 tick 与车位；单验通过后，再放回完整 HUD 检查是否被其他提示抢读。
- **核查截图产物是否真隔离了图层**：Star 固定版本的普通 PNG 与 `-scene.png` 实际写入同一份画布字节，不能误当「有 HUD／无 HUD」对照（[HUD 指向](https://github.com/dbvv1/Star-Rush-Reborn/blob/1796e9fc65c1af64415ecbf151432f0e273c1c3c/race.js#L192) · [截图写入](https://github.com/dbvv1/Star-Rush-Reborn/blob/1796e9fc65c1af64415ecbf151432f0e273c1c3c/tests/capture.mjs#L70-L82)，2026-11-18 核）。后续[本机同机位盲评](../../docs/collaboration/local-jobs/B-STAR-COAST-READ-TURN-20261117.md#当前结果)中，粉色与深蓝原图均在 21.50 秒首次判对（320px 缩图均在 23.00 秒），未证实读向提前，故保留默认配色。

**🧪 验交互反馈时，区分「可以尝试」「过程尚未完成」「结果已确定」「中断后可恢复」。** 在既有取消／重试用例上，让没读过源码、题解或隐藏状态的非作者，只凭正常入口的画面与声音回答这些状态；先记录判断及依据（哪条可见提示、轮廓或实际声响），再用状态日志核对，保留第一次误判的时点。比如检修站：分别让评审说出何时可按 E、按住时是否已完成、提前松开后下一步是什么、何时确实完成。只有需要时才改现有反馈，不为四种判断增设四个界面元素。

**实玩依据（2026-12-25）：** [Lampspot 作者页面](https://shipitfrog.itch.io/lampspot)的[上传版本 20486652](https://html-classic.itch.zone/html/20486652/index.html?v=1794569328)，实际浏览器教程 L1 初选缺口格时显示阻挡线与可侦察提示，确认后才耗一火并揭开区域；第二次选择显示明确可成功的提示，确认后两火通关。作者披露 AI 生成规则、证明机器人与程序美术音效；本次未测每日谜题、源代码或声音，开发流程未独证。方法拟用于检修站玩家 A/B；尚未完成实景复验。

**重试可以保留经验，不能拼接通关证据。** 按每次尝试和撤销前的父状态核对里程碑：开局已有的事实不算新进展，撤销或重开后不能把已作废的步骤带到另一条分支。分别记录单条合法路径的最高进度、是否真的到达终点，以及各次尝试的结果。例如，第一次操作被中断，第二次看见完成提示，不足以证明同一次操作从开始走到了完成。

[GameStation 的状态采集](https://github.com/xrose3159/GameStation/blob/9c23230094a64f6173054f805bb1dfd6e24abd87/integrations/native_baba/gradient.py)与[评分函数](https://github.com/xrose3159/GameStation/blob/9c23230094a64f6173054f805bb1dfd6e24abd87/integrations/designed_scoring.py)将这两步分开。2026-12-26 用 [Off Limits 任务定义](https://github.com/xrose3159/GameStation/blob/9c23230094a64f6173054f805bb1dfd6e24abd87/tasks/baba/gradient-puzzles-v1.json)的三个依赖阶段（25、45、10 分）运行原评分函数：给两次合成尝试分别标记第一项和后两项，最高只得 25 分；错误地先合并事实就得到 80 分；同一状态确有前两项则为 70 分。这是 CPU 评分反例，80 是部分进度上限，不是通关或玩家成功率，未运行原游戏。

**先分清源码、构建与实际加载的脚本。** 固定源码 SHA，在隔离目录重建并保存构建退出；从最终入口的实际脚本响应取字节，按路由与该次新构建的对应文件比 SHA256。客户端文件和服务端内嵌脚本即使互相匹配，也可能一起是旧生成物；不能只核 checkout 或 URL。默认与候选用同一口径，构建字节一致仍不证明候选已画出或没有回退。[^fresh-served-build]

**拍候选前，先确认当前帧确实在运行候选。** URL 带了开关、PNG 存在或渲染器可用，仍可能是在拍初始化失败后的默认回退。沿现有捕获入口同次读取画面元数据与实际运行状态，按本次入口校验开关、警告、后端和模拟时钟；默认入口应有自己的预期，不一律要求开启候选。先保存该帧的错误与 renderer，再让校验失败，避免报告沿用上一帧信息。Star 原硬件档入口曾缺这道检查，现沿原捕获脚本修正；正常、缺状态、回退与错配的 CPU 契约已过，真实硬件与新图仍未验。依据：[捕获接受契约](https://github.com/dbvv1/Star-Rush-Reborn/commit/ce68aa13fc958a9331b81edfdca7a62a5efa4cad)，2026-11-11；工具检查不替代同机位盲评，也不证明原拍摄调用已退出。

**场景先就绪，也不能漏掉稍后加载的角色与武器。** 固定拍摄应等待这张图实际使用的生产消费者就绪，失败或缺少状态就停止，别用固定延迟碰运气。FPS 训练候选原先只等环境标准件与材质，角色、RX24和命中源还在加载或已经回退时也会报告可拍；[原捕获入口修复](https://github.com/dbvv1/FPS-Like/commit/f3ddecdd26cd4a702e2d81515f6fb85d06f734f0)直接等现有三项状态，没有另造加载层。这是生产控制流的 CPU 复现与回归，未验真实网络、素材画面或浏览器；不依赖这组训练资源的材质对照继续用原入口。核实：2026-11-11。

**首帧卡顿先分清着色器编译、纹理上传与实际绘制，再决定是否预热：**
- **认清 `compileAsync` 的覆盖边界**：Three.js WebGL 的 `compileAsync` 仅准备当时挂在对象树中的材质组合，不上传纹理，也不触发实际阴影与后处理链；缺少并行编译扩展时更不能把 Promise 返回当成编译完成。
- **按真实首用对照前后收益**：先从冷启动记录首次可见绘制与首次普攻／施法的帧间隔；确有编译尖峰时，在首个状态同步挂载对象后按真实灯光／渲染目标预热，并同时对照加载时长与首动作帧耗（动态生成的战斗特效与独立后处理仍需走真实绘制预热）。源码依据：[Three 编译入口](https://github.com/mrdoob/three.js/blob/acf77e4c7ea413a0a9638baacef3d78e254b2cac/src/renderers/WebGLRenderer.js#L1519-L1577)、[MOBA 首绘](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/client.ts#L121-L129)、[真实渲染链](https://github.com/dbvv1/MOBA-Like/blob/fa3076ffc8d1304bd64e74f8dc1a6f2a5167d939/src/render/world.ts#L70-L87)（2026-11-18 核）。

**重开或读档后，再核一次实际入口。** 它们会重新装配资源，中途退回默认可能被下一次成功重开掩盖。MOBA 的[既有交互 smoke](https://github.com/dbvv1/MOBA-Like/commit/18b2634b88d6b51fcc5adb508db9a404c90dd82c)已把当前默认／quiet 选项贯穿原操作链，并在每次重建后核 URL、版本、后端和回退提示；已退役的灯光改验可见恢复。CPU 回归通过，普通诊断没有材质激活字段，不能据此宣称材质已上屏；这条交互链也没有覆盖自然整局或帧耗。核实：2026-11-11。

下一轮只改变明确的问题：先确认动作／画面是否改善，再看第二次需求修改会不会破坏它。人的判断与自动回归相互补充，不需要宣称 AI 不可能做出好游戏，也不把测试通过当作品质保证。

**本节来源与范围**：手感拆解与 04 的公开实现证据见 [WP10 体验质量补研](../../docs/research/wp10-motion.md#体验质量深化响应与顺滑让同一个动作值得反复玩)，机制判断为本仓研究，原核实 2026-10-14（UTC）；UE 截图比较来自 [Screenshot Comparison](https://dev.epicgames.com/documentation/en-us/unreal-engine/screenshot-comparison-tool-in-unreal-engine)（官方文档，一手），记录见 [WP10 验证选择深化](../../docs/research/2026-10-14-game-wp10-client-modules.md#验证选择深化状态输入与体验各自需要什么证据)，原核实 2026-10-15（UTC+8）。

### 从参考录像提取行为：补一条能让两种解释选出不同结果的输入

**🧪 先写下能同样解释画面的两种规则，再只改一个输入，让它们给出不同结果。** 例如，录像里按钮一按变色、队首却没变化，无法区分“只换皮肤”和“按年龄重排，只是队伍本来就有序”。让新单排在旧单前，再分别记录按钮前后的订单 ID。拿不到第二条参考轨迹或权威规则时，告诉下一位开发者哪条是观察、哪条是设计选择，不把猜测锁成回归标准。

**FPS 的结算建议可以直接这样验，不用重打三场。** 本次自建三份六回合记录：前三回合进攻、后三回合防守，只赢第 3、5 回合，最终都是 2:4。固定版的 `nextMatchPractice` 按可给建议的败因计数，并列取最近一次所在回合；`MatchPanel.update` 通过 `matchCopy` 把建议写进结算说明。下表 A＝进攻超时，B＝防守时信标引爆，普通歼灭败局不产生这两类建议。Z 是共同底稿，另两行各只改一个败因。

| 输入（只列 A/B 所在回合） | 实际结算函数 | 错法：只看最后一次 | 错法：同数总选 A |
|---|---|---|---|
| 参考轨迹：A①，B④⑥ | B | B | B |
| 频率反例：A①②，B⑥ | A | B | A |
| Z，并列反例：A①，B⑥ | B | B | A |

参考轨迹再录得清楚，也无法淘汰这两种错法。二改若只涉及结算文案，保留**类别随哪些历史变化而改变**，不必固定整句措辞；页面有没有展示出来仍要另验。

来源与范围（2026-12-26）：[Caparas 的 32 秒录屏复刻试验](https://news.sulat.com/2026/12/26/kimi-k3-2-flash-hands-on/)报告有两次实现漏掉 Rush 重排；这里没有重跑作者的 17 项检查。[FPS 结算函数及页面消费位置](https://github.com/dbvv1/FPS-Like/blob/e75255fd350145bb6eeb290bad83c81d5073c471/src/candidates/offline-training-v1/ui/match-panel.ts)采用固定源码，只去除导出与类型签名，在 Node 中运行原函数及两个对照规则；输入非实战，不证明 DOM、画面或玩家采用建议。

### 先找玩家实际操作的容错窗口，再扩大制作量

**🧪 对同一份体验简报，先保留一个“理想输入能通过，稍偏离可能失败”的试玩片段。** Wharton GAIL 2026-12-07 的开发复盘以 Fable 做同题建造游戏：WobbleWood 的拼接在模拟中可用，但真实鼠标难以到达拼接条件；GustHolm 分阶段检查真人试玩录像，降低拖拽速度、增加落点阴影，才将难点转回建筑稳定性。制作流程能被新版模型简化，保留真正改善玩家决策的反馈即可。两作不是受控多种子实验，不能据此给模型或整套流程排名。

- **输入**：固定游戏 SHA、起始状态、实际已通过的操作序列与本阶段体验选择。在同一片段逐个改变一个错误输入或时序边缘，记录该操作是否实际进入规则层、首次失败的状态与玩家提示，而不是用随机按键跑更多局。已允许玩家犯错并恢复的场景，比完美执行脚本更能暴露交接问题。
- **产物与决策**：理想轨迹 + 一项扰动后的成功/失败矩阵 + 对应真实输入录像。试玩者未知预期结果时，询问失败原因与下一步；先修意外的操作障碍，再做美术投入。二改后重跑同样片段，若所有有意义的风险选择都消失，不能只因完成率提高而接受；设计有意保留的难度必须仍可读、可学，失误可按设计重开或恢复。连续实时控制用真实世界时间与输入采样，回合制不要把真实鼠标延迟假称为额外回合。

**本仓小复验：「潮汐邮差」在一条已通关路径的每个动作前分别插入一次合法等待。** 不改游戏、不增加音画资源，仅直接调用现有规则；三个原路径均获胜。仓库根目录运行（Node 24.24.0，零新增依赖、零模型 API 调用）：

```bash
node --input-type=module <<'JS'
import { newGame, transition } from './experiments/g1-tide-post-core.mjs';
const R='right', W='wait', U='up', D='down', L='left';
const cases=[
  ['baseline', 'short', [R,W,W,R,R,R,R]],
  ['baseline', 'safe', [R,L,U,U,R,R,R,R,R,D,D]],
  ['raft', 'short', [R,R,R,R,R]],
];
for(const [level,route,moves] of cases){
  const run=xs=>xs.reduce(transition,newGame(level));
  const rows=moves.map((_,i)=>({before:i+1,status:run([...moves.slice(0,i),W,...moves.slice(i)]).status}));
  console.log(JSON.stringify({level,route,nominal:run(moves).status,rows}));
}
JS
```

| 已通过的操作序列 | 各位置恰插入 1 次等待后的获胜次数 | 观察 |
|---|---:|---|
| 原版浅滩捷径（7 步） | 1/7 | 前六个插入位置失败，仅最后一个仍通过 |
| 原版安全陆路（11 步） | 11/11 | 额外等待不破坏陆路 |
| v2 折叠筏捷径（5 步） | 5/5 | 这组扰动下捷径已经不依赖时机 |

筏关卡是二改后独立规则，非同规则图形 A/B。这些比例不是玩家失败概率，也不是“筏版更好玩”的结论：等待会主动推进潮相，单纯迟按键不会。结果提示二改可能改变原先短路快但有风险、长路慢但安全的取舍；下一步先让未见过题解的试玩者各走一局，通过页面潮相与提示读出何时安全，才决定是否保留新规则。CPU 规则已复现，网页真实输入、录像判读及真人体验本次未跑。

**来源与范围（2026-12-25 核）**：[Wharton GAIL 原始报告和两作录像](https://gail.wharton.upenn.edu/research-and-insights/pre-obsoleted-report-1/)、[开源 gamedev-skillset v1.0.0](https://github.com/wharton-generative-ai-labs/gamedev-skillset)（Claude Code，Unity/Web 与可选 Blender 工具，录像面板带人类/AI/影子评审；AI 视频及生图通常需独立 API，未在本轮安装或计费；作者对照未公开确切 Fable 推理档和成本）、[固定 G1 规则消费者](https://github.com/dbvv1/a1dbv/blob/002eedf9f98b24644aa2ea9880a17ef9969c0f06/experiments/g1-tide-post-core.mjs)。相应真实浏览器历史范围见[路线图 G1](06-indie-roadmap.md)。

**🧪 连续物理玩法的专项方法：先找会自动通过的反例、再分真实接触与修正状态，最后才扩内容。** 在同一实际输入入口比较无转向持续前进、低速主动修正与高速主动选择；路径应当因真实输入和物理条件产生可解释的不同结果，失败后也应有真实可操作的恢复路径，而不是把测试按键或美术遮挡当作规则。

- **先解释意外通过，避免用脚本硬封路径。** 原创滚轮鼠 Godot 4.8 V1 独立 WebGL2 试玩仅 W 加间歇滑行就以 10.53s 无失败通关：高速在 18° 上坡端自然弹出跨过 1.45m 间隙，并非脚本传送。V2 用同输入比较高低速转弯半径、重心与实际碰撞，把 S 弯、3m 净缝和慢速桥落地做成不同决策，W 失败而两条主动路线均可完成。
- **接触法线、真实支撑与运动状态分开。** V2 开放面边缘卡住，V3 查到求解器把 18.88° 边缘接触法线误作地面，而中心及轮宽左右探针均无真实支撑；修正后无支撑会真落与复位，部分接触能倒回，真正的 35° 倾斜面保留。移动配重板再以实际板角和同一可见物理几何/碰撞判断玩家支撑，用切向速度区分真实运动与贴地修正位移；V4 的不同速度无转向反例、主动控制两路以及浅沟倒车爬回分别验过，避免通过强制吸地或重置掩盖边界。
- **只有玩家实际能读到、能恢复才继续打磨。** V4 原生同入口 InputMap 自动两路 4 检查点通关（32.658s/28.433s、零失败，是自动验证而非真人手感）；独立 Web 实玩进入配重练习，发生失败后 R 恢复、实际改变板角，出板转向并结算，Esc 返回正式起点不污染成绩。水岸整层在 V3 已有实际画面增益，V4 仍先否决遮挡配重板的旧门/绿篱，清障仅改视觉，末端表现仍欠缺。模型动作、地表、美术、镜头与声音都应回同一实际场景观察，直到真实选择可读。

**范围（2026-12-28，原创私有候选 V1–V4 本端实际分阶段输入、接触反例及独立 WebGL2 画面/操作记录；未公开源码）**：原生 Windows x64 已构建，用户 Windows 实机、听感和真人手感尚未验证；Web 软件运行明显慢于实时（约 0.12 倍），不据此推断本机性能或舒适度。这一方法验证技术与规则因果关系，不把概念图、统计通过或软件画面当成完整产品。

### 短提示也要验被打断之后：可读时间与有效期分开

**🧪 在已有反馈入口试一条完整动作链，不先加统计面板或通用消息队列。** Firefly Lasso v86 的三次首夜实玩中，结算的大圈建议确实改变了下一局画圈动作；最大圈从 3 变为 8，但仍超时，不能把分数增加当成受控改善。作者连续两版先让动作结果与教学提示错开，再保住隐藏提示的剩余阅读时间，给出了可执行的二改目标。

- 教学提示刚出现→触发实际成功／失败反馈→反馈退场：仍有用的提示能继续读，而不在不可见时耗尽。
- 如果提示的成立条件已结束，就清除而不是补播。例如 MOBA 已解除眩晕，不应恢复旧的拒绝原因；赛车越过弯道，不应再提示该弯的动作。
- 完成本局→正常重开：用已有真实结果给一条下一局动作，再观察是否采用。FPS 已有攻守与结束原因，进攻超时落败和防守守时获胜应给不同结论，不需要先新增投掷训练。

来源与范围：本端实玩、作者 v85／v86 连续修订及三个项目固定入口，见 [Firefly Lasso 完整记录与迁移边界](../../docs/research/2026-10-23-game-worth-trying.md#firefly-lasso先让反馈读得到再看重开后是否改变动作)，2026-11-03 UTC。隐藏提示的精确计时未独立测量。2026-11-07，FPS 已将有依据的一条结算建议接入现有训练候选，并核双方换边、终局及重开首帧；同日 MOBA 候选补了取消瞄准时撤旧指令，并保留后来到达的真实拒绝原因；隐藏提示阅读时间与 Star 迁移仍待试。无画面回归不替代目标设备、玩家采用与长期体验验证。

### 3D 目标导视：先问「在哪个方向」，再问「看得见、走得到吗」

**✅ 为场景里的交互目标做导视时，用开口或操作面作锚点，不用整栋模型中心；分别检验屏幕方向、遮挡和操作是否成立。** Sheepdog Sim 用 Kiln 制作场景构件，玩家却要找羊圈的**开口**。其 v3.11.3 消费相机实时朝向和开口高度定位指针；投影决定开口是否在镜头前、是否落在屏幕边界内，另外才用地形高度抽样判断山脊遮挡。在场景里已有明显标识时，先验玩家转身、接近直至操作的这一路，不默认加一层 HUD。

**可重算的错例：地面方位没变，屏上方向却反了。** 按原版测试的两个相对目标：相机朝 −Z、下俯 30°，目标都比相机低 12 米；一个前方 10 米，另一个前方 100 米。取垂直视角 60°、画面高 720 像素。前距为 `d` 时，镜头坐标中的向上分量是 `d·sin(30°) − 12·cos(30°)`，深度是 `d·cos(30°) + 12·sin(30°)`。独立透视复算两者都在画面内，纵坐标却分别为 **589.35** 和 **93.30**（从顶向下，中心 360）。只按地面方位画箭头会都指上，近目标恰好错了 180°。这是相机几何结果，不是玩家读懂了标识的证据。

**移到第一人称检修站，借验法、不照搬牧场遮挡器。** 同一次接近分别记：操作面投到屏幕哪里；墙、柜或角色是否挡住它；在实际按键下玩法是否接受。牧场每 0.05 秒最多检查视线上的 11 个地形高度点，不检测墙柜。只过投影或地形检查，不能宣称面板可见，更不能宣称能操作。先用转身和绕过柜体的正反例判断是否真的需要离屏提示；不必为一次固定机位对照改 HUD。

来源与边界（2026-12-26）：[Kiln 作者说明实际游戏采用范围](https://github.com/instruktlabs/kiln#used-in-live-games)、[发布清单](https://sheepdogsim.com/release.json)所列 v3.11.3 源版的[运行接线](https://github.com/matthew-kissinger/sds/blob/0b65e8271a080985789a1d3df5e27fa4fdb8c47f/app/src/scene/GateGuidance.tsx)、[投影](https://github.com/matthew-kissinger/sds/blob/0b65e8271a080985789a1d3df5e27fa4fdb8c47f/app/src/ui/gateProjection.ts)及[测试](https://github.com/matthew-kissinger/sds/blob/0b65e8271a080985789a1d3df5e27fa4fdb8c47f/tests/gate-guidance.spec.ts)。该版[浏览器探针](https://github.com/matthew-kissinger/sds/blob/0b65e8271a080985789a1d3df5e27fa4fdb8c47f/tools/gate-guidance-probe.mjs)仍读数值距离，而[实际组件](https://github.com/matthew-kissinger/sds/blob/0b65e8271a080985789a1d3df5e27fa4fdb8c47f/app/src/ui/GateIndicator.tsx)已改为圆弧，不把探针存在算作同版通过。本次只读源及复算，没有实玩或判画质；只借方法，不引入游戏代码或资产。

<a id="visual-anti-regression-gates"></a>

### 同机位看画面，按实际渲染像素比帧耗

**🧪 把同一段游戏分两遍验：一遍留图看退步，一遍关录制量帧耗。** 对比指定构建和关键动作，不用高帧率给穿模或画面退步抵分。

1. **固定状态再拍。** 两版对齐相机位置、朝向、FOV、裁切及动作相位。人物从迎面、侧面、背面和手部近景看，开镜、蹲跑、换弹补连续帧；室内反射沿俯仰扫一遍再比。同机位才适合用 [`visual_pregate.py`](templates/.claude/skills/game-quality-pass/scripts/visual_pregate.py) 找暗部和亮度断层，再由非作者看未附实现说明及帧耗数据的原图；用 `--pitch-sweep` 找随相机移动的截断带，像素统计只负责指出可疑位置。
2. **先定比较口径，再开计时。** 如果要验证材质或着色器优化，固定设备、浏览器后端、入口和动作路线，并在初始化完成后核对两版实际画布缓冲、主要场景及 SSR／SSGI 的渲染目标宽高一致。Three.js 可用 `renderer.getDrawingBufferSize(new THREE.Vector2())` 读画布，再读各 pass 实际目标的宽高；动态分辨率变化也记下。若比较玩家可选的画质档，允许内部尺寸不同，但结论同时写画质差异和帧耗差异，不归功于单个着色器。
3. **计时保留动作和帧的先后。** 关闭截图和录制，从普通入口走同一动作路线。首次开火、切镜头或结算等容易卡顿的动作，单独保留它前后的连续帧间隔；不要只交平均 FPS、P95 或超过 50 ms 的帧数。无人值守回归可用虚拟 Pointer Lock 隔离桌面影响；它不验证玩家实际点击锁定、Esc 退出或恢复后的输入。整局以真实胜负和结算状态为准。
4. **按缺陷决定回退哪一层。** 若更换材质、道具和后处理后画面发灰，先保留候选的几何、角色和相机，只切回原灯光与后处理，重拍同一视角；反差恢复再逐项查曝光、补光、AO。人物穿模、道具堵路、持枪离手单独看片，不由帧耗、IK 两个端点对齐或色调恢复代签。见[第九批机位失配例](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)。

**整局帧耗要量到玩家看见结算之后。** 在同一条原始 `requestAnimationFrame` 时间线上保留每个回调间隔，标出进入撤离、开始演出、首次提交结算画面；再采一小段两版约定相同的尾窗，至少包含结算绘制后的下一次回调。先连续采集，再按阶段切统计。跨状态的间隔保留首尾两个状态，排查时从上一次回调提交的画面查起，不把跨界间隔丢掉或只归到新状态。回调间隔不是 GPU 耗时；另用录像确认结算确实呈现，计时那遍不录制。

**反例。** [《雪线回波》保留版采集器](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-pale-signal/src/main.js#L836-L886)按回调开始时的状态分开记对局与演出，长帧表只收对局。在隔离运行原帧循环、给各阶段注入同样回调间隔时，演出长间隔只进演出序列；结算首次绘制后的长间隔两边都不进。因此只查对局长帧表不能判整个结尾流畅。（2026-11-28 隔离复现）

**失败反例。** [《雪线回波》第 12／13 批](../../docs/collaboration/demo-trial-20261117.md#twelfth-batch-aaa-gates)中，只看静态后背漏过两套手臂重叠，单一俯仰漏过移动反射截断，首轮实机作战又遇到未预热的投射物。另一个可算的反例：同为 1920×1080 CSS 视口，即使浏览器报告 DPR 1.25，Three.js 渲染器内部倍率取 1 与 1.25 时，实际画布分别是 1920×1080 与 2400×1350，像素差 56.25%；导出同宽截图并不能排除这种差异。后处理又可单独缩放。源码依据：[Three.js r187 画布缓冲尺寸](https://github.com/mrdoob/three.js/blob/7e89746a687bb88271253698fa108b1dd59825d0/src/renderers/common/CanvasTarget.js#L102-L119)、[SSR 目标尺寸](https://github.com/mrdoob/three.js/blob/7e89746a687bb88271253698fa108b1dd59825d0/examples/jsm/tsl/display/SSRNode.js#L675-L683)。核实：2026-11-27。

<a id="first-render-evidence-gate"></a>

### 加载 settled 不是首帧就绪：画质采集与玩家可玩入口分开

**🧪 先让真实游戏进入，再用真实依赖就绪约束画质证据；保留降级，不拿降级画面当目标画质。** [13 Chains](https://darragi123.itch.io/13-chains) 是具体反例：作者在 [2026-12-01 制作复盘](https://www.reddit.com/r/aigamedev/comments/1ya1hzv/ive_been_making_a_game_with_claude_code_its/) 自述用 Claude Code 编排 HTML/WebGL、ChatGPT/Codex 生成精灵和特效图后裁剪对齐清理，因图像解码卡顿改打包加载。2026-12-25 本端云浏览器真实跑 12-06 更新版（iframe 作品版本 `20768470-2621327/index.html?v=1796599959`）：新档加载期间可翻移动、闪避、组合技能教学页，资源完成后进入 ORVEL；HUD 显示生命 140、体力 100、QWER 和同伴光。两次右键移动可见人物／同伴和场景滚动。加载插画精致，实景密纹岩地上的深色人物剪影却不如白衣同伴与青灯醒目。不要选加载页或单张预览评价游戏动作可读性。未打一场完整战斗，未试听，原资产许可、RIFE 版本及成本未知；未取得或再利用其资产。

**真实 FPS 消费者的假绿（固定 63172eb，非之后最终状态）：** [scene.ts L1024–1039](https://github.com/dbvv1/FPS-Like/blob/63172eb1e3b5ebdb961d1c4181ebb590f13f5ccb/src/candidates/offline-training-v1/render/scene.ts#L1024-L1039) 的 `pbrPresented` 只说明四类 pack settled；[pbr-courtyard.ts L49–57](https://github.com/dbvv1/FPS-Like/blob/63172eb1e3b5ebdb961d1c4181ebb590f13f5ccb/src/candidates/offline-training-v1/render/pbr-courtyard.ts#L49-L57) 把 fallback/disposed 也算 settled，[天空加载末段](https://github.com/dbvv1/FPS-Like/blob/63172eb1e3b5ebdb961d1c4181ebb590f13f5ccb/src/candidates/offline-training-v1/render/courtyard-sky.ts#L161-L207) 失败同样置 settled。异步 `compileAsync` 尚未完成时 `shadersWarmed` 先置 true、拒绝被吞掉；V3 面板 [relay-panel-assets.ts L81–108](https://github.com/dbvv1/FPS-Like/blob/63172eb1e3b5ebdb961d1c4181ebb590f13f5ccb/src/candidates/offline-training-v1/render/relay-panel-assets.ts#L81-L108) 的 ready 表示 GLB 接上并隐藏程序面板，不等于 GPU 真正画出。这里是固定源码的观察缺口，不能断言现行版本仍有、或玩家必然卡顿。

- **可玩证据**：原普通入口仍允许已设计的安全回退，记录渲染档和失败原因，完成实际状态、结算和重开，不为测画质强制等所有高档资产。旅程中保留冷启动、首次经过新资源的真实帧序列；若优化等待时间，单看稳态会漏掉主要成本。
- **采集证据**：锁同一构建和实际渲染档。对照所需 PBR／arch／sky／tactical／面板各项记录绑定后 ready 或明确的预期回退、模型节点与实际档；配套记录当前资源版本编译 resolved/rejected（不是已发起）和之后成功返回的真实渲染调用／首个画面。必要时下一次 rAF 核截图实际可见；编译一段场景也不保证以后新材质／纹理首用无卡顿。预期的软件降级单独成档，不与无回退的真 GPU 高档图混比；加载失败、超时和意外回退明确作未验/失败，不靠延迟固定毫秒或没有控制台异常证明就绪。
- **验证题目**：从普通入口进入同一目标区，两版同视向近、中距并保留横移转向连续帧，确认场景资源完整、互动边界与灯形读得到、角色剪影不被地表与遮挡淹没；冷启动和首次交互的间隔另量，不把素材阶段、画面胜出或候选开关通过当成整局／最终品质达标。

证据仅为公开 2D 游戏开局亲试与固定 FPS 源码阅读；本轮没有在 FPS 新候选浏览器复跑，也没有确认其新的首帧采集修复或目标 GPU 成绩。具体采集实现应复用现有记录入口，不另造一套后台或替换玩家加载状态机。

<a id="commercial-ref-10axis-blind-gate"></a>

### 先用已知坏版校准，再比较新旧与目标

**🧪 先让验收抓住玩家已经遇到的故障。** 找得到保留的构建或匹配录像时，用同一动作比较旧版和已知坏版。若检查仍放过坏版，先改输入、观察位置或问题，不用它给下一版打分。

1. **让操作走玩家入口，分别核对输入、游戏状态和画面。** 记录实际键鼠还是脚本输入、浏览器是否真的锁定鼠标；虚拟锁定能跑画面回归，不代替玩家入口。新旧保留同一装备、姿势和动作时点，保存故障前后的连续画面。
   - **第三人称：** 从平视分别上抬、下压，比较最终相机、头部和枪口的世界仰角变化；不比局部欧拉角的符号。
   - **第一人称：** 选不会触发交互或拾取的路段，备有弹药，边走边确认第一发已被游戏接受。松开开火键，以未满弹匣换弹，持续走到装填完成后再打一发。同一录像保留 HUD 和手／武器，能取读数时标出按下／松开、实际开火、换弹开始／完成、弹匣和备弹变化。扣弹与备弹转移判功能，弹匣离枪再装回、有没有挡住视线判画面，两项分开。
2. **把保住旧能力与接近目标分开问。** 旧版与候选用相同状态查有无退步，例如越肩视角能否防穿墙、换弹是否仍清楚。另选对应机位的商业参考来比较光照、材质或构图，别让候选胜过灰盒就算达到目标。已知控制或遮挡故障单独判，画面分数不能抵消。
3. **按问题选择评审材料。** 静态偏好可从两图一对开始，左右交换各问一次；换序就变的记「未决」，和胜／负／平一起按尝试总数报告。例如 20 对中 6 胜、14 未决，不能只报 6/6。动态问题用连续动作条或短录像，几何与实际输入交给可复验的检查；玩家试玩仍裁定操控与舒适度。

**没有游戏渲染器时，先还原现有场景，再决定是否加建筑。** 固定提交、场景开关和玩家机位，调用游戏自己的墙体、布景和建筑包装配函数；等原模型解码成功，按世界坐标导出静态网格。用同一份网格作 A，B 只叠加候选。先查新旧体块是否占了同一位置，再从原机位比较轮廓和遮挡。省去原建筑的灰盒可用来构思，不能用来证明游戏缺一栋楼。

FPS 庭院就是反例：新厂房在省去北塔和西侧深檐的灰盒里，局部构图盲评分从 2/5 到 3/5；回到原布局，两栋新厂房的世界包围盒与原塔后部实心墙体分别重叠约 **34.80 和 30.77 m³**，因此放弃直接叠加。这是包围盒交集，不是精确网格穿插体积。实际调用 `makeKitWall`、`addCourtyardDressing` 和 `CourtyardArchKit.start` 后，原建筑包已解码为 7 批、80,688 个三角形；Blender CPU 同机位图可辨原塔、深檐、门窗和管线。它能纠正「还要加什么」的判断，没有还原完整 PBR、HDR 和动态光照，不能判定游戏最终观感或 GPU 帧耗。[墙体与布景装配](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/render/scene.ts#L214-L245) · [建筑包装配](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/render/scene.ts#L366-L380) · [原深檐与塔身尺寸](https://github.com/dbvv1/FPS-Like/blob/7b7065bb935f9261a41e3b0d45f7988eb50d362d/src/candidates/offline-training-v1/render/courtyard-dressing.ts#L428-L546)。2026-12-26 核实。

**反例：弹匣没显示满，不等于换弹失败。** [旧版《雪线回波》](https://github.com/dbvv1/a1dbv/blob/49f1c2629b7e2e7d1869e62cc3368de7c7d26ebe/experiments/demo-pale-signal/src/main.js#L539-L562)可能在同一逻辑步先补弹再响应仍按住的开火键。本端隔离运行旧逻辑，松键时只补弹，按住时备弹同样减少，但刚装入的弹又少一发，开火计数同时增加。先用松键版本查转移；只有项目需要验证持续按住的行为，才另做对应一遍。[本端旧版逻辑对照；未验证新构建、真实输入或动画]

**失败反例与依据。** [《雪线回波》第 14 批](../../docs/collaboration/demo-trial-20261117.md#fourteenth-batch-plan-a-rebuild)的静态高分漏过三人称俯仰反向、第一人称移动／开火／换弹故障，真人试玩后撤回通过结论。[Judging to Improve §3–4](https://arxiv.org/html/2606.20364v1#S3)的 100% 换序翻转来自特定七图家具网格设置，不是通用两图上限；[3D-DefectBench](https://arxiv.org/html/2607.10826v2#S5.SS4)与 [BlenderWorld](https://arxiv.org/html/2610.23986v1#S4.SS1)按各自任务使用多视角或有序帧。（2026-11-27 核实）。

<a id="deterministic-replay-hash-drift-bisection"></a>

### 确定性回放前缀链二分定位与子系统哈希树取证契约

**✅ 终局单哈希不一致时，必须用「规范化子系统摘要树（`rng / physics / combat / status`）＋累积前缀哈希链（Cumulative Prefix Hash Chain）」做 $O(\log N)$ 二分取证，不能直接对单帧瞬态哈希做二分查找。**

在 `MOBA-Like` 与 `FPS-Like` 的无头确定性回放排障中，直接比较单帧瞬态快照存在两大盲区：
1. **瞬态重收敛或提前终局导致裸帧二分漏检首漂移点**：若第 `10` tick 某个持续 `3` tick 的护盾计时器多扣了 `1` 点，而第 `13` tick 护盾到期归零使两份回放的瞬态状态重新一致（甚至因早期漂移导致其中一局提前结束、检查点总长度不同），直接在瞬态 `frame_digest[mid]` 上二分查找若命中重收敛帧便会向右折半，彻底漏掉真正的根因第 `10` tick。将每帧摘要串入单向累积前缀链 $H_i = \operatorname{SHA256}(H_{i-1} \parallel t_i \parallel D_i)$ 后，先在两份轨迹对齐的公共 tick 前缀上检验前缀链末尾摘要：一旦 $i^*$ 处首次失配，所有 $i \ge i^*$ 必保持单调不等（碰撞抗性下零假重收敛），此时在 $H_i$ 上做 $\lceil \log_2 N \rceil$ 次二分比较即可严格锁定真正的最早漂移 tick $t_{i^*}$，再横向比对 $i^*$ 处的子系统分项摘要即可直接指认罪魁模块。
2. **跨语言／跨平台序列化伪漂移与隐式浮点混入**：字典键插入顺序抖动、布尔值与整数混同（Python `isinstance(True, int)`）、`1` 与 `1.0` 类型漂移、`-0.0`／`NaN`／`Inf` 会制造假阳性或掩盖真失配。下方离线取证脚本用 `Decimal` 精确解析日志小数，显式携带类型标签并按 UTF-8 字典序排列映射键，在 `strict_fixed_point=True` 模式下直接阻断任何未定点化小数混入权威模拟快照。「未验证」：本离线脚本仅针对导出的确定性回放检查点 JSON 轨迹做静态哈希对账，不替代跨 CPU 架构（x86_64 vs ARM64）或跨浏览器 WASM SIMD 指令集的实机双端联机一致性验收。

```python
#!/usr/bin/env python3
"""audit_replay_hash_drift.py —— 确定性回放前缀链 O(log N) 首漂移 Tick 二分定位与子系统摘要树对账器。"""
from __future__ import annotations

from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys


def canonicalize_sim_value(val: object, *, strict_fixed_point: bool = False) -> object:
    if val is None:
        return ["null"]
    if isinstance(val, bool):
        return ["bool", val]
    if isinstance(val, int):
        return ["int", str(val)]
    if isinstance(val, (Decimal, float)):
        if strict_fixed_point:
            raise ValueError(f"strict_fixed_point 模式禁止未定点化小数进入权威状态快照: {val!r}")
        d = val if isinstance(val, Decimal) else Decimal(str(val))
        if not d.is_finite():
            raise ValueError(f"状态快照包含非有限浮点值: {val!r}")
        exp = d.as_tuple().exponent
        if not isinstance(exp, int) or exp < -18 or d.adjusted() > 60:
            raise ValueError(f"状态快照小数指数或数量级越界 (exponent={exp}, adjusted={d.adjusted()}): {val!r}")
        norm_s = "0" if d == 0 else format(d.normalize(), "f")
        return ["dec", norm_s]
    if isinstance(val, str):
        return ["str", val]
    if isinstance(val, list):
        return ["list", [canonicalize_sim_value(item, strict_fixed_point=strict_fixed_point) for item in val]]
    if isinstance(val, dict):
        if not all(isinstance(k, str) for k in val.keys()):
            raise ValueError("状态映射键必须全部为字符串")
        return [
            "map",
            [
                [k, canonicalize_sim_value(val[k], strict_fixed_point=strict_fixed_point)]
                for k in sorted(val.keys())
            ],
        ]
    raise ValueError(f"不受支持的状态值类型: {type(val).__name__}")


def _sha16(obj: object) -> str:
    payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def build_trace_chain(
    checkpoints: list[dict[str, object]],
    *,
    strict_fixed_point: bool = False,
) -> list[dict[str, object]]:
    if not isinstance(checkpoints, list) or not checkpoints:
        raise ValueError("回放检查点序列必须为非空数组")
    records: list[dict[str, object]] = []
    prev_tick = -1
    prev_chain = "genesis"
    for idx, cp in enumerate(checkpoints):
        if not isinstance(cp, dict):
            raise ValueError(f"checkpoints[{idx}] 必须为对象")
        tick = cp.get("tick")
        subs = cp.get("subsystems")
        if not (isinstance(tick, int) and not isinstance(tick, bool)) or tick <= prev_tick or tick < 0:
            raise ValueError(f"checkpoints[{idx}].tick={tick!r} 必须为严格递增非负整数 (prev={prev_tick})")
        if not isinstance(subs, dict) or not subs or not all(isinstance(k, str) and k for k in subs.keys()):
            raise ValueError(f"checkpoints[{idx}].subsystems 必须为非空子系统字典")
        sub_digests: dict[str, str] = {}
        for s_name in sorted(subs.keys()):
            canon_sub = canonicalize_sim_value(subs[s_name], strict_fixed_point=strict_fixed_point)
            sub_digests[s_name] = _sha16(canon_sub)
        frame_digest = _sha16([tick, [[k, sub_digests[k]] for k in sorted(sub_digests.keys())]])
        chain_digest = _sha16([prev_chain, tick, frame_digest])
        records.append(
            {
                "tick": tick,
                "sub_digests": sub_digests,
                "frame_digest": frame_digest,
                "chain_digest": chain_digest,
            }
        )
        prev_tick = tick
        prev_chain = chain_digest
    return records


def audit_replay_pair(
    trace_a: list[dict[str, object]],
    trace_b: list[dict[str, object]],
    *,
    strict_fixed_point: bool = False,
) -> dict[str, object]:
    chain_a = build_trace_chain(trace_a, strict_fixed_point=strict_fixed_point)
    chain_b = build_trace_chain(trace_b, strict_fixed_point=strict_fixed_point)
    common_n = min(len(chain_a), len(chain_b))
    aligned_n = common_n
    for idx in range(common_n):
        if chain_a[idx]["tick"] != chain_b[idx]["tick"]:
            aligned_n = idx
            break

    # 若对齐的公共 tick 前缀内已发生状态漂移（含因状态漂移导致一局提前结束的情形），优先二分锁定最早状态分叉点
    if aligned_n > 0 and chain_a[aligned_n - 1]["chain_digest"] != chain_b[aligned_n - 1]["chain_digest"]:
        lo, hi = 0, aligned_n - 1
        probes = 0
        while lo < hi:
            mid = (lo + hi) // 2
            probes += 1
            if chain_a[mid]["chain_digest"] != chain_b[mid]["chain_digest"]:
                hi = mid
            else:
                lo = mid + 1

        first_a = chain_a[lo]
        first_b = chain_b[lo]
        all_subs = sorted(set(first_a["sub_digests"].keys()) | set(first_b["sub_digests"].keys()))
        culprits = [s for s in all_subs if first_a["sub_digests"].get(s) != first_b["sub_digests"].get(s)]
        return {
            "verdict": "FAIL",
            "reason": "state_hash_drift",
            "earliest_divergence_index": lo,
            "earliest_divergence_tick": first_a["tick"],
            "culprit_subsystems": culprits,
            "bisection_probes": probes,
            "digests_a": first_a["sub_digests"],
            "digests_b": first_b["sub_digests"],
        }

    if aligned_n < common_n:
        return {
            "verdict": "FAIL",
            "reason": "checkpoint_tick_grid_mismatch",
            "index": aligned_n,
            "tick_a": chain_a[aligned_n]["tick"],
            "tick_b": chain_b[aligned_n]["tick"],
        }

    if len(chain_a) != len(chain_b):
        return {
            "verdict": "FAIL",
            "reason": "checkpoint_length_mismatch",
            "len_a": len(chain_a),
            "len_b": len(chain_b),
        }

    return {
        "verdict": "PASS",
        "checked_checkpoints": len(chain_a),
        "final_tick": chain_a[-1]["tick"],
        "final_chain_digest": chain_a[-1]["chain_digest"],
        "bisection_probes": 0,
    }


def _run_selftest() -> None:
    a_ok = [
        {"tick": 0, "subsystems": {"rng": {"s": 42, "tag": True}, "physics": {"vx": Decimal("0.0"), "x": 100}}},
        {"tick": 1, "subsystems": {"physics": {"x": 105, "vx": Decimal("-0.0")}, "rng": {"tag": True, "s": 99}}},
    ]
    b_ok = [
        {"tick": 0, "subsystems": {"physics": {"x": 100, "vx": Decimal("-0.00")}, "rng": {"tag": True, "s": 42}}},
        {"tick": 1, "subsystems": {"rng": {"s": 99, "tag": True}, "physics": {"vx": Decimal("0"), "x": 105}}},
    ]
    assert audit_replay_pair(a_ok, b_ok)["verdict"] == "PASS"

    b_bool_drift = [
        {"tick": 0, "subsystems": {"rng": {"s": 42, "tag": 1}, "physics": {"vx": Decimal("0"), "x": 100}}},
        b_ok[1],
    ]
    rep_type = audit_replay_pair(a_ok, b_bool_drift)
    assert rep_type["verdict"] == "FAIL" and rep_type["earliest_divergence_tick"] == 0 and rep_type["culprit_subsystems"] == ["rng"]

    # 瞬态重收敛 + 候选提前终局（长度不等）复合反例：tick=2 在 combat 分叉，tick=3..5 重收敛，B 在 tick=6 提前结束
    trace_ref = [
        {"tick": t, "subsystems": {"rng": t * 7, "physics": t * 10, "combat": {"shield": 0}, "status": []}}
        for t in range(8)
    ]
    trace_reconv = json.loads(json.dumps(trace_ref[:6]))
    trace_reconv[2]["subsystems"]["combat"]["shield"] = 1
    rep_reconv = audit_replay_pair(trace_ref, trace_reconv, strict_fixed_point=True)
    assert (
        rep_reconv["verdict"] == "FAIL"
        and rep_reconv["earliest_divergence_tick"] == 2
        and rep_reconv["culprit_subsystems"] == ["combat"]
        and rep_reconv["bisection_probes"] <= 3
    ), f"Re-convergence/early-end bisection failed: {rep_reconv}"

    caught_fp = False
    try:
        build_trace_chain(a_ok, strict_fixed_point=True)
    except ValueError:
        caught_fp = True
    assert caught_fp, "strict_fixed_point should reject Decimal/float values"


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        _run_selftest()
        print(json.dumps({"selftest": "PASS"}))
        sys.exit(0)
    pos = [a for a in sys.argv[1:] if a != "--strict-fixed-point"]
    strict_fp = "--strict-fixed-point" in sys.argv[1:]
    if len(pos) != 2:
        print("Usage: python3 audit_replay_hash_drift.py [--strict-fixed-point] <trace_a.json> <trace_b.json>", file=sys.stderr)
        sys.exit(2)
    ta = json.loads(Path(pos[0]).read_text(encoding="utf-8"), parse_float=Decimal)
    tb = json.loads(Path(pos[1]).read_text(encoding="utf-8"), parse_float=Decimal)
    out = audit_replay_pair(ta, tb, strict_fixed_point=strict_fp)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if out["verdict"] == "PASS" else 1)
```

<a id="dual-stage-cloud-local-gpu-pipeline"></a>

### 无 GPU 云端容器与本机真 GPU 的双段式门禁边界

**✅ 把高频逻辑／构建／静态拓扑回归全量压在无 GPU 云端 Node 22 沙盒并发跑完，只把通过第一段的冻结 SHA 送进本机单槽硬件 GPU 做帧耗与同机位终审。** 在 `MOBA-Like`、`Star-Rush-Reborn` 与 `FPS-Like` 的长期无人值守迭代中，云端容器缺硬件 WebGPU／高吞吐光栅化（SwiftShader 软件 WebGL2 帧耗失真且曾报材质回退），而本机 Windows 桌面若并发拉起多个带窗口浏览器又会抢占显卡并触发 Win32 `requestPointerLock()` 锁死宿主机鼠标。双段式流水线彻底切清两者职责边界：

```mermaid
flowchart LR
  A["Stage 1: 云端无 GPU 沙盒 (Node 22+ 并发)<br/>1. tsc --noEmit + 构建产物 SHA256 对齐<br/>2. npm run sim 多 seed 200 局回放哈希一致<br/>3. 离线关卡拓扑/TTFC + happy-dom 存档/输入契约<br/>4. SwiftShader 功能接线 smoke (仅证不崩，禁报帧率)"] --> B{"Stage 1 全绿且<br/>冻结精确 Git SHA?"}
  B -->|否| X["云端直接打回修复<br/>不占本机 GPU 拍摄槽"]
  B -->|是| C["Stage 2: 本机单槽真 GPU (RTX 5070 串行)<br/>1. 核对服务端实际返回 bundle SHA256<br/>2. 关截图/录屏跑 perf-only 整局连续 rAF P95<br/>3. 锁同机位与就绪状态拍原图 -> visual_pregate.py<br/>4. 代码隔离双序盲评 -> 真人键鼠试玩终裁"]
```

| 验收维度 | Stage 1：云端无 GPU 容器（允许证明什么） | Stage 2：本机单槽硬件 GPU（不可替代的终审） | 严禁越界的伪证反例 |
|---|---|---|---|
| **玩法模拟与 AI** | `npm run sim -- --games 200 --seed 1` 零死锁、3 次回放哈希一致、视线/烟幕不透视 | 无需重复跑纯 CPU 百场模拟 | 把模拟胜率 `50%` 当成玩家第一分钟看得懂技能 |
| **前端接线与存档** | `happy-dom`/`jsdom` 验证 `RunOrigin` 隔离、改键持久化、服务路由字节 SHA256；SwiftShader 验页面零未捕获异常 | 真实浏览器点击锁定鼠标、`Esc` 退出恢复、真实材质槽激活上屏 | 拿 SwiftShader 或 Canvas2D 兼容回退截图宣称 PBR 质感或 60 FPS 达标 |
| **帧时间与自动画质** | 热循环每 tick 堆分配上限（`<= 256 B/tick`）与 `AutoQualityGovernor` 离线状态机 240 项回归 | 关闭截图与录屏，单进程跑自然整局至结算尾窗，采原始前台 `rAF` P95／最长帧 | 边截图录屏边测帧耗（曾把 `33.4 ms` 拖成 `283.4 ms`），或过滤 `>=1 s` 卡顿 |
| **画面与 3C 手感** | 离线贴图 KTX2 色彩空间检查、模型水密/材质槽预算检查、[`09 §13` 3A 渲染与反玩具清单门禁](09-web-rendering-and-pipelines.md#anti-toy-blind-eval-and-render-gate) | 锁机位过 `visual_pregate.py`（含 `--pitch-sweep`）→ 非作者双序盲评（**命中原始几何冒充树／人、无纹理纯色平面、8 位 LDR IBL 或原生 `<select>`/`<input>` HUD 等反玩具红线强制封顶 `≤ 4.0 / 10 FAIL`**）→ 真人实玩签收 | 用虚拟 Pointer Lock 垫片通过代替真人鼠标瞄准与急停手感验收，或拿高帧率抵消玩具级几何／原生表单 HUD 缺陷 |

依据：[`B-MOBA-COMMAND-ENVELOPE-SMOKE-20261029`](../../docs/collaboration/local-jobs/B-MOBA-COMMAND-ENVELOPE-SMOKE-20261029.md) · [`B-STAR-AUTO-PACING-20261120`](../../docs/collaboration/local-jobs/B-STAR-AUTO-PACING-20261120.md) · [`demo-trial` 第 8–14 批真机记录](../../docs/collaboration/demo-trial-20261117.md#ninth-batch-snowline-aaa)（2026-12-08 核实）。

<a id="deterministic-replay-hash-bisector"></a>

### 确定性回放分叉二分与未定点化浮点拦截门禁

**✅ 用「带类型标签的累积前缀哈希链」而非「单帧裸状态哈希」执行 $O(\log N)$ 分叉二分，并在严苛定点模式下直接阻断原始浮点数混入权威状态。** 在帧同步与确定性模拟（如 `MOBA-Like` 多种子回归或回滚网络代码）排查回放漂移时，若仅对比单帧裸状态快照 `hash(state[t])`，一旦早期随机数或瞬态计时器在 `tick = 12` 发生分叉、随后在 `tick = 40` 恰好归零重收敛，对帧区间做普通二分查找就会因中点 `state[40]` 偶然相等而彻底漏掉真正的首发漂移帧 `tick = 12`。将每一帧哈希定义为绑定前序链与逻辑帧号的单向累积前缀哈希：

$$H_i = \operatorname{SHA256}\!\left(H_{i-1} \,\|\, \text{tick}_i \,\|\, \operatorname{Canon}(\text{state}_i)\right), \quad H_{-1} = \text{GENESIS}$$

在标准 SHA-256 抗碰撞假设（所比较前缀未发生密码学哈希碰撞）下，「前缀相等谓词 $H_i^{(A)} = H_i^{(B)}$」在公共对齐前缀区间 $[0, \min(N_A, N_B))$ 上保持单调（一旦某帧分叉，后续前缀摘要不再重合并由分叉点逐键核验兜底），从而用 $\lceil \log_2 N \rceil$ 次二分探针定位首个分叉帧及具体失配子系统键（`rng`、`physics`、`combat` 等）；当启用 `--allow-float` 时，CLI 通过 `Decimal` 保留 JSON 原始十进制字面量精度（区分 `1.0` 与 `1.0000000000000001`），而 Python 内存态直接传入的 `float` 对象则按其 IEEE-754 `binary64` 精确有理值编码。

**适用边界与「未验证」声明**：下方 `audit_replay_hash_drift.py` 仅对导出的两份 JSON 状态轨迹日志（须通过标准 JSON 语法校验且不含重复字典键）做离线规范化序列化与前缀链二分归因（内置 `--selftest` 回归）；跨 CPU 架构（x86_64 vs ARM64）或 WebAssembly／SIMD 运行时的真实硬件指令集一致性不在本脚本离线证明范围内（未接入多平台实机导出轨迹前标为「未验证」）。

```python
#!/usr/bin/env python3
"""audit_replay_hash_drift.py —— 带类型标签与长度前缀编码的累积前缀哈希链确定性回放分叉二分器。"""
from decimal import Decimal
import hashlib
import json
import math
import struct
import sys
from pathlib import Path


def _load_strict_json(raw_text: str):
    def _no_dup_pairs(pairs: list[tuple[str, object]]) -> dict:
        out: dict[str, object] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"JSON 对象存在重复键: {k!r}")
            out[k] = v
        return out

    return json.loads(
        raw_text,
        parse_float=Decimal,
        object_pairs_hook=_no_dup_pairs,
        parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"非法非标准 JSON 常量: {c}")),
    )


def _canonical_encode(val: object, strict_fixed_point: bool = True) -> bytes:
    if val is None:
        return b"N;"
    if isinstance(val, bool):
        return b"B1;" if val else b"B0;"
    if isinstance(val, int):
        return f"I{val};".encode("ascii")
    if isinstance(val, (float, Decimal)):
        dec_v = Decimal.from_float(val) if isinstance(val, float) else val
        if not dec_v.is_finite():
            raise ValueError("权威回放状态包含非有限小数 NaN/Inf")
        if strict_fixed_point:
            raise ValueError(f"strict_fixed_point 模式下禁止未定点化的小数混入权威状态: {val!r}")
        if dec_v == 0:
            return b"F0;"
        sign, digits, exp = dec_v.as_tuple()
        assert isinstance(exp, int)
        end_d = len(digits)
        while end_d > 1 and digits[end_d - 1] == 0:
            end_d -= 1
            exp += 1
        digits_s = "".join(str(d) for d in digits[:end_d])
        return f"F{sign}:{digits_s}e{exp};".encode("ascii")
    if isinstance(val, str):
        raw = val.encode("utf-8")
        return f"S{len(raw)}:".encode("ascii") + raw + b";"
    if isinstance(val, list):
        body = b"".join(_canonical_encode(item, strict_fixed_point) for item in val)
        return f"L{len(val)}[".encode("ascii") + body + b"]"
    if isinstance(val, dict):
        if not all(isinstance(k, str) for k in val):
            raise ValueError("权威状态字典键必须全部为字符串")
        parts: list[bytes] = []
        for k in sorted(val.keys()):
            parts.append(_canonical_encode(k, strict_fixed_point))
            parts.append(_canonical_encode(val[k], strict_fixed_point))
        return f"D{len(val)}{{".encode("ascii") + b"".join(parts) + b"}"
    raise ValueError(f"不受支持的权威状态类型: {type(val).__name__}")


def _build_prefix_chain(frames: list[dict], strict_fixed_point: bool) -> list[bytes]:
    if not isinstance(frames, list) or not frames:
        raise ValueError("回放轨迹必须为非空帧数组")
    chain: list[bytes] = []
    prev_hash = b"GENESIS_REPLAY_V1"
    prev_tick: int | None = None
    for idx, frame in enumerate(frames):
        if not isinstance(frame, dict):
            raise ValueError(f"帧索引 {idx} 必须为对象")
        tick = frame.get("tick")
        state = frame.get("state")
        if not (isinstance(tick, int) and not isinstance(tick, bool)):
            raise ValueError(f"帧索引 {idx} 的 tick 必须为严格整数")
        if prev_tick is not None and tick <= prev_tick:
            raise ValueError(f"帧索引 {idx} 的 tick ({tick}) 未保持严格递增 (上一帧 {prev_tick})")
        if not isinstance(state, dict) or not all(isinstance(k, str) for k in state):
            raise ValueError(f"帧索引 {idx} 的 state 必须为以子系统名为键的字典")
        prev_tick = tick
        payload = prev_hash + b"|" + f"T{tick};".encode("ascii") + _canonical_encode(state, strict_fixed_point)
        prev_hash = hashlib.sha256(payload).digest()
        chain.append(prev_hash)
    return chain


def bisect_replay_divergence(trace_a: list[dict], trace_b: list[dict], strict_fixed_point: bool = True) -> dict:
    chain_a = _build_prefix_chain(trace_a, strict_fixed_point)
    chain_b = _build_prefix_chain(trace_b, strict_fixed_point)
    common = min(len(chain_a), len(chain_b))

    if chain_a[common - 1] == chain_b[common - 1]:
        if len(chain_a) == len(chain_b):
            return {"diverged": False, "checked_frames": common, "final_prefix_sha256": chain_a[-1].hex()}
        return {
            "diverged": True,
            "reason": "trace_length_mismatch",
            "first_diverged_index": common,
            "len_a": len(chain_a),
            "len_b": len(chain_b),
        }

    lo, hi = 0, common - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if chain_a[mid] == chain_b[mid]:
            lo = mid + 1
        else:
            hi = mid

    fa, fb = trace_a[lo], trace_b[lo]
    if fa["tick"] != fb["tick"]:
        return {
            "diverged": True,
            "reason": "tick_schedule_mismatch",
            "first_diverged_index": lo,
            "tick_a": fa["tick"],
            "tick_b": fb["tick"],
        }
    sa, sb = fa["state"], fb["state"]
    subsystems = [
        k for k in sorted(set(sa.keys()) | set(sb.keys()))
        if (k not in sa) or (k not in sb) or (_canonical_encode(sa[k], strict_fixed_point) != _canonical_encode(sb[k], strict_fixed_point))
    ]
    if not subsystems:
        raise RuntimeError(f"前缀摘要在索引 {lo} 不等但当前帧状态一致，疑似前序帧发生哈希异常")
    return {
        "diverged": True,
        "reason": "state_mismatch",
        "first_diverged_index": lo,
        "tick": fa["tick"],
        "diverged_subsystems": subsystems,
    }


def _selftest() -> None:
    base = [{"tick": i, "state": {"rng": 100, "physics": [i * 10, -5], "combat": {"hp": 80}}} for i in range(32)]
    fork = [_load_strict_json(json.dumps(f)) for f in base]
    fork[3]["state"]["rng"] = 101
    report = bisect_replay_divergence(base, fork, strict_fixed_point=True)
    assert report["diverged"] and report["first_diverged_index"] == 3 and report["diverged_subsystems"] == ["rng"]

    assert _canonical_encode(1) != _canonical_encode(True) and _canonical_encode(1) != _canonical_encode("1")
    p_f1 = _load_strict_json('[{"tick": 0, "state": {"x": 1.0}}]')
    p_f2 = _load_strict_json('[{"tick": 0, "state": {"x": 1.0000000000000000000000000000000000000001}}]')
    assert bisect_replay_divergence(p_f1, p_f2, strict_fixed_point=False)["diverged"]
    rejected_float = False
    try:
        bisect_replay_divergence([{"tick": 0, "state": {"physics": 0.1}}], [{"tick": 0, "state": {"physics": 0.1}}], strict_fixed_point=True)
    except ValueError:
        rejected_float = True
    assert rejected_float


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
        print("REPLAY_DRIFT_BISECTOR_SELFTEST_OK")
        sys.exit(0)
    ta = _load_strict_json(Path(sys.argv[1]).read_text("utf-8"))
    tb = _load_strict_json(Path(sys.argv[2]).read_text("utf-8"))
    strict = "--allow-float" not in sys.argv
    res = bisect_replay_divergence(ta, tb, strict_fixed_point=strict)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(1 if res["diverged"] else 0)
```

## 当前最高水平：保住旧体验，不能只看改进总分

**✅ 默认沿用已有工程，补“真实动作路径＋必须保留条件”，不为评分换整套管线。** 试玩者／director 提供修改线索，独立评分裁判核对结果；反馈生成者不能凭自己的简报宣布放行。可以装入合法起始情境，但不能直接设成待验结果；动作须经过实际输入或明确的玩家级入口，并核可见游戏的同一状态。Thomas Ricouard 的 2026-09 实践把命名场景与着陆→步行→存档重载→起飞的真实行程分验；场景出现不等于行程走通。新增／替换动作和音效后，仍须在新版本重验旧关卡、引用与玩家反馈，不能让画面总分补偿旧关无法重开。

| 主要选择 | 领先替代与对照 | 本仓决定 |
|---|---|---|
| 继续 GUI 反馈还是追加真人 | Play2Code H 中，真人反馈在筛选出的中等增益任务后期获得更高 rubric 成绩；C.3 又有测试器漏控件反例 | 基础交互继续自动复现；细微交互／低增益先核观察，再补真人，而非把失败一律归因于游戏 |
| 原循环停滞如何推进 | RSIGame F.2 把独立 director 简报与同检查点继续开发比较；也有对照自行追平的游戏 | 冻结可用版本，给独立观察者明确情境；仅采纳能解释问题的简报，不强制每轮换人 |
| 自动评价能否代人 | Spec2Game 区分可执行、规格与呈现；对齐问项后人机一致性提高 | 先修评价覆盖；可读性与乐趣分别验收，避免为错问的问题换整套判定器 |
| 旧需求与修复是否保住 | GameXpert 累积需求、RSIGame 候选／保留版与下文 RAID 修复反例 | 保原工程、旧动作与硬性保留条件；探索和修复验收分账 |
| 输入、状态、存档、视听、性能与真机 | 上述生成／评分研究未覆盖完整设备和生命周期链；现有原生契约与连续观察回答不同问题 | 保留 §2–5 的通用检查；用 GUI 补观察，不替代确定性规则或目标设备验收 |

**完整游戏品质闭环不存在单一自动化银弹；近期领先基准一致支持按反馈缺口换验证手段，而不是让模型无限自评。** Play2Code（Huang 等，2026-10 修订）、RSIGame（Wu 等，2026-09）与 Spec2Game（Cai 等，2026-10）分别提供真人反馈、外部观察与评价问项的对照。这是有证据支持的可行推荐，不是已证主流或最优：GUI Agent 适合找遗漏、留复现轨迹；没玩过去要区分游戏缺陷、操作能力与观察缺失。人继续判断可读性、节奏和手感；原有规则、输入、取消、存档、设备与性能检查仍适用。完整流程示例见本节末来源的两次需求继承设计；长期乐趣与目标设备表现仍需结合项目自身试玩验证。

### 当前生产实践：探索没再找到，不等于修好了

**✅ 保留现有回归，把 Agent 的探索发现转成可复验的旧策略／动作。** 先核输入是否送达、状态是否匹配，由人确认是游戏缺陷、测试器失败还是设计允许；修后专门重现原条件，再继续探索。不能用下一轮“零发现”替代修复验收。

**工业领先候选也保留这道人工判断。** EA 的 RAID（Fuchs 等，2026-07）在 NHL26 旧开发版用强化学习找不同进球策略；作者明确说重新搜索未发现旧漏洞、旧策略模型因动态变化失灵，都不足以证明修复。它不是 LLM coding Agent。较早的 TITAN（NetEase Fuxi 等，2025-09，GPT-4o）提供商业 MMORPG 的 LLM 测试参照，但报告仍须人工分诊；独立制作 Deckhand（2026-08，Godot＋Claude Code）则把误点造成的假阻塞修成测试器校验。条件与原文见本节末来源。

**完整生产闭环的最高水平仍未知，当前推荐属于可行层。** 主流参照仍是既有引擎测试、脚本回归与真人试玩，不据个案估采用率。Agent 可整理轨迹、写回归与寻找遗漏，人保留根因核验和体验取舍；重训、误报与接口维护的总成本超过收益时，撤回自动探索而保留有效回归。上文的视听、输入、存档与目标设备检查不变。

**本节来源与范围**：Play2Code／RSIGame／Spec2Game、EA RAID／TITAN／Deckhand 为作者报告，Thomas Ricouard 2026-09 为作者实践。详细任务、模型、样本和成本见 [WP13 §7](../../docs/research/2026-10-14-game-wp13-agent-config.md#7-自动反馈何时转真人整页验证选择校准)，二改保留条件见 [二改最高水平卡](../../docs/research/2026-10-14-game-wp13-agent-config.md#当前最高水平卡二改之后旧玩法与资产是否还成立)，完整例子见 [两次需求继承设计](../../docs/research/2026-10-14-game-wp13-agent-config.md#56-从同build证据推进到真实路径与旧需求保留)，生产链条件见 [探索发现与修复验收分账](../../docs/research/2026-10-14-game-wp13-agent-config.md#6-p53探索发现与修复验收分账)（2026-10-22 复核）。

[^complete-match-evidence]: 已落入原验收入口：[Star 完整圈与连续帧耗](https://github.com/dbvv1/Star-Rush-Reborn/commit/31111d244609c694ecd2a58009b12b0e6248ea30)、[FPS 当前首页／全场材质的六回合](https://github.com/dbvv1/FPS-Like/commit/276c80399e5386606fc226e54e90072a721c885b)、[MOBA 自然终局及实际材料状态](https://github.com/dbvv1/MOBA-Like/commit/b110172bb02e8687e679e810d1c4024057ab2051)。FPS 原完整链已存在，但验收器按原始 query 分类，漏掉首页及旧链接的实际重定向；现共享生产路由并拒绝固定输入带和未知入口。MOBA 用原纹理所有者、已提交帧与 context-loss 状态辨别材料是否实际激活，不只回显 URL。三项的 CPU／构建与非作者代码审查通过。Star 随后修复[隐藏画质控件阻塞赛前配置](https://github.com/dbvv1/Star-Rush-Reborn/commit/38b56bafc2d8bd0524d710a852f42c9f8bcf80968)：真实 HTML／设置事件的 CPU 回归证明原脚本无法通过可操作条件，新版预设会更新内存与保存值；这是配置合同检查，不是浏览器执行。Star 自动试驾、FPS 普通 UI 六回合及 MOBA 闲置玩家场景的真实浏览器运行和帧耗尚未验收。核实：2026-11-11。

[^fresh-served-build]: [Star 候选构建与路由](https://github.com/dbvv1/Star-Rush-Reborn/blob/0405af62c8d1a099fd710a852f42c9f8bcf80968/build.mjs#L70-L76) 有改动，但该提交与父基线保留相同的已跟踪 Worker 和客户端。用固定源隔离重建后，直接调用新旧 Worker 的实际路由：新响应与对应新文件一致，旧 Worker 即使收到候选入口也不匹配新文件。此反例未启动浏览器，不能代替原现场构建记录或实际渲染。
