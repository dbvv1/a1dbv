# 真实运行与独立验证

**验收先选真实的观察对象，再选手段。** 代码逻辑、真实产品操作、独立裁判是不同证据；简单任务只做足以证明目标行为的最短验证，不用全部层级。

| 你要证明什么 | 首选反馈 | 哪些不能代替 |
|---|---|---|
| 普通 bug / 行为保持 | [匹配目标的最短验证](#3-已知路径回归-vs-未知路径可发现性)：固定输入/预期，真实入口旧错新对或旧新一致；必要时校准裁判 | 代码编译失败、理想化 helper 自测、同模型生成测试即全绿 |
| 样本全绿，但真实调度/规模/主机条件不同 | [目标环境触发](#target-environment-trigger)：保持业务预期，选择可能改变行为的实际条件，在小样本之外触发并验完整输出 | 开发机小样本、只读到条件却没用它执行 |
| 难以到达的状态 / 异步竞态 | [准备入口](#debug-instance-contract)复用真实设置；明确前提、交错事件、当前实例，分别看可达与正确 | 从不可达状态直接宣称规则正确；加一堆说明取代可重现入口 |
| UI / 视觉 / 体验 | [先分未知探索与已知验收](#3-已知路径回归-vs-未知路径可发现性)；已知目标给最小触发场景、真实决定性操作与独立判据；原生项目先[辨预览与实际 target](#native-preview-target)；视觉用[同机位前后](#2-视觉迭代相同场景相同视角真实渲染)，理解与选择另核[信息关系和用户动作](#visual-information-decision)，键盘／读屏另看[输入模式和动作反馈](#input-mode-and-outcome) | 自由探索没找到错、绕过失败后成功或美图代替已知验收；CPU 或模拟器冒充真机性能 |
| 数据、媒体、包或保存结果 | [当前候选真实输出](#actual-output-rechecks)，由实际消费者打开/读取；源码已改但效果未变，先定位产物身份断点；按承诺决定内容差分、冷启动、实际外部安装或独立设备 | 格式、行数、通过数、旧截图；跳过、超时、环境失败不等于过 |
| 已有一批失败，原因未明 | [按真实原因分流](#failure-attribution)：核旧/新行为和现行预期，根因未定时用[可证伪预测与对照](#falsifiable-cause-check)；仅修真正坏掉的层，共用 helper 改后验其消费者 | 类似报错或时间碰巧重合就判同一根因；为变绿改期望；已提修复当作已验收 |
| 想增加 reviewer / gate | [历史真漏报和良性对照](#5-验收机制也需要独立评估从真实漏报和误报升级)，分别看能否事前发现、误报、是否触及实现、最终接收 | 多审几次、全局强制流程或一个综合分代替真实缺陷 |

**证据口径：** 这是外部证据支持的待试选路，不是本仓已验证的默认。来源核读日期见正文；[证据等级与现行答案](README.md#证据怎么读)。 文中另明确标记并链接本仓旧实测；它们不是当前工作流对照。

## 1. 把应用做成可重现、可探索的状态空间

Addy Osmani 的滑雪游戏能固定随机种子、推进指定时间、从任意位置开始，并可关闭渲染快速自动驾驶；约十秒完成 36 次模拟，找出两个角色只需长按上键即可获胜的漏洞。形式化状态检查发现完成与存档的竞态，浏览器中另行复现。这不是“先安装 TLA+”的理由，而是先降低观察成本。

**怎样照做：** 如果一个界面故障要先手动建十条数据、点击七次才能看到，就先复用或补测试种子/数据夹具及可重复入口。时序问题给受控慢网、时钟或一步步推进状态；逻辑重复走无渲染或普通自动化回归；图像、输入与设备性能回真实环境。验收入口限定在获准测试环境，不能因便利把测试后门暴露到产品环境。

**一手依据：** [Addy 原帖](https://x.com/addyosmani/status/2132737146096353512)（[转载](https://www.techtwitter.com/articles/how-i-use-claude-code-to-build-apps-2132737146096353512)）；[完整精读](readings/addy-observable-apps.md)。相关：[前端浏览器验证](../../23-browser-verification.md)、[实际验证入口](../../decisions/verification.md)。

<a id="debug-instance-contract"></a>

### 能跳过测试准备，不跳过被验收的行为

日本 GO iOS 团队在开发模拟器的应用内提供 MCP，直接复用既有调试设置逻辑。它先返回应用、模拟器、进程实例标识，写入需与当前实例一致；重启使旧 ID 失效。人正在改设置则拒绝写入，异步操作真正落值前重查状态。工具超时后读回实际结果。**借用时先做一个高频准备场景**，复用已有数据/设置入口，在其明确获准的开发环境确认实际运行对象；正常 UI 仍需真操作。在非生产 DEBUG 模拟器限定下使用是原案例边界，实例 ID 和本地监听都不是认证。

**一手依据：** [GO Tech 12-20](https://techblog.goinc.jp/entry/2026/12/20/090000)（2026-12-26 核；[完整精读](readings/go-ios-debug-identity.md)）。无独立效率对照及真机数据。

<a id="modeled-transition-conformance"></a>

### 抽象状态模型与真实状态转换之间也要有回归

Clawcut 作者规定 XState 却发现实现走回隐式状态组合。其公开 [59dfe0b 状态测试](https://github.com/nickytonline/clawcut/blob/59dfe0b53dcd9e95b388473e8b1797057425626d/src/agent-review.test.ts) 从四个阶段及两个请求身份开始，同一事件给抽象模型和真实 actor，比较阶段、活动请求、方案归属；另外回归重置后迟到结果以及比较帧失效的操作。对于有取消、重启和并发结果竞争的现有功能，用少数不变量和交错事件验真实状态接口，不必安装 TLA-TS；该项目抽象模型也只到 proposal 审核，不含 IPC、渲染或实际应用。其真实产品可以由外部 MCP 使用现有编辑入口，而帧位置已明确的本地裁剪不经模型；确定性操作与自然语言判断分开，保持用户可撤销的真实路径，内置与外部 Agent 各自遵守权限。来源：[Clawcut 12-23 实践与公开代码](readings/clawcut-executable-contracts.md)（一手、固定源码静态核读 2026-12-27，未运行）。

<a id="deep-state-coverage"></a>

### 先找到规则真正适用的状态，再判断是否实现正确

有状态业务中，“跑过完整流程”不代表测试达到特定规则。BG-DIVER 将规则拆成触发前提、目标动作、期待结果，用模型定向寻找可达前缀，最后用固定输入、随机条件和动作重放，交由独立规则断言核结果。其 100 个无界面规则系统、9,480 项独立义务在五 seed 下的覆盖为 88.2%，无定向探索 49.6%（论文表 2）。固定诊断样本中，逐向量修复与目标无关的前缀错误，使目标可判定率由 22.1% 到 55.8%；修后可判定的集合与修前不同，不能将条件准确率当整体分数；原提交仍按原样验收。

**怎样借（未试）：** 如订单的多次状态转换挡住了最终特例，将「从真实合法状态能否走到触发条件」「条件触发后结果是否正确」「完整流程是否通过」分开。先记可判定与失败在哪一步；必要时只在独立诊断副本修前置问题再重放，最终交付仍跑原流程。别把未到达当测试成功，也不要为了使案例通过改目标规则。对简单单元测试不额外引入探索 Agent。

**一手研究：** [BG-100/BG-DIVER §3.3–3.5、§5.2（12-21）](https://arxiv.org/pdf/2612.34655)（2026-12-26 核）；[公开仓库](https://github.com/NineAbyss/BG-100)仍只有待发布说明，尚无法独立复跑。使用其通用多状态验收机制，不作产品或模型排名。

## 2. 视觉迭代：相同场景、相同视角、真实渲染

Afterlight 的光照与材质修正来自游玩中看到的墙体、庭院及地面问题，而非只看场景文件。固定镜头和曝光、切换 GI 可帮助定位照明差异；真实 4K 渲染与仅 4K 输出显示不是同一件事。固定太阳的烘焙取巧成立于静态日照场景，需要动态昼夜的项目则要重选方式。

**给 Agent 一次短任务：** 指定目标参考图、现有真实画面、相机或可重复导航点，说明不能牺牲的行为；让它自行选实现，使用同机位前后画面、移动时关键效果及实际目标设备帧时间复验。无真实 GPU 时可以完成结构和 CPU 测试，但帧率标未验。两张不同视角、不同曝光的好看图不能证明是技术改进。

**一手依据：** [Afterlight 原文](https://developers.openai.com/blog/building-afterlight-with-astra) · [可玩结果](https://afterlight-piscine-des-ormes.openai.chatgpt.site/) · [完整精读](readings/afterlight.md)。相关：[UI 路径与证据](../../decisions/verification.md)。

**硬件能力不足时，不必让 Agent 照搬通用实现；先改变运行时需要计算什么。** Benj Edwards 让 Claude Code/Opus 5.5 将现代计算机预渲染的洞穴视图转换为 NES 图块；后来自己提出共享渐变图块库，由 Codex/GPT-6.3 Astra 实现 BX3D 岛屿原型。渲染侧跟踪三维状态、选有限视角的地图并拼图块，角色以多尺寸精灵及遮挡呈现；不是现代通用实时 3D 引擎。作者公开了实际 CRT 上 38 秒的操作录像，另有模拟器逐帧检查器。该检查器对应后续 0.6.3：41 个地面／空中视图共享 256 KiB 背景图块库，总 ROM 标为 2 MiB。对资源受限的产品，先给 Agent 真实输入、运行预算和必须保留的动态行为，允许提出离线生成＋轻量消费者的方案；用真实输出的资源分布与可变状态验证取舍，而非先限定使用某个通用库。需要任意视角或即时变化的内容不能直接套这个固定视图方案。

本仓 2027-01-02 从[作者公开逐帧检查器](https://bxfoundry.com/bx3d/oblo_inspector/)实际下载的 HTML 解压回放数据：2,880 帧，103 个声明的 ROM 区间无重叠/空隙地合计 2,097,168 字节（含头）；按 NES 位平面还原全部 16,384 个背景图块，所得 262,144 字节的 SHA-256 与检查器中该区间摘要一致。抽查第 0、600、1440、2879 帧，从实际回放图块索引重算的图块格数及不同图块数均与逐帧元数据一致。**这是可独立检查的回放与分配表的内部一致性，非 ROM/真机复验。** [原作者 12 月记述](https://bxfoundry.com/bx3d/)为一手原型展示，未公开完整开发轨迹、成本对照及源码，本次实际取得的检查器无可下载 ROM。对类似生成管线，可让 Agent 交一个能对应实际产物字节范围、某帧/记录和资源预算的轻量检查入口，仅在该约束决定设计时采用。

<a id="live-parameter-feedback"></a>

**稳定反复调参数时，让合适的人直接看真结果、选值并复制回实现。** Loom 的工程师让 Claude 写开发版摄像头遮罩调节面板，设计师无需等待每次重编译就能观察真实画面；PM 用自己设备试。最初用截图传参数，再让 AI 读取，后来新增复制数值功能。生产需要将已选值对应到 diff 并复验实际效果，不让调试入口自动随发布。一键触发修改只是采访主持人的建议；没有公开效率或采用率对照。适用于视觉、动画、玩法等确需反复主观取舍的少量参数，已有实时反馈无需另写工具。来源：[Loom 12-28 一手采访与精读](readings/loom-live-design-feedback.md#live-tuning-panel)（2026-12-30 核，未本仓试用）。

<a id="mock-in-real-arrival-state"></a>

### 现有页面改造：以真实进入后的状态作为设计底图

Rounda 单独做组件 mock 在一功能往返7次，之后捕获真实开发页面渲染后的 DOM/CSS，并按页面及正常到达路径做新设计，否则侧栏宽度等因历史操作不同。同一屏多项需求应共同核视觉冲突；原作者分别测1024/1920宽下实际布局、再人工操作决定动作是否合理。对已有页面优先在获准真实状态上设计与验收，不要求所有项目都制作独立 mock。依据：[Rounda 11-29](readings/rounda-route-before-process.md)（一手，2026-12-26 核，未对照）。

<a id="cross-screen-prototype-state"></a>

**两个页面金额相同，不代表上一页的修改真的传到了下一页。** Bill One 的原型用了实际前端组件，各页面却各写一份样例，同一单据的金额、日期会对不上。团队让不同页面从同一份样例生成各自的显示格式；需要演示编辑时，提交页另存修改，审批页再按记录读取。两件事各解决一个问题：前者统一起点，后者才传递操作结果。他们把原本分端口的应用挂在同一来源的不同路径下，才能用浏览器本地存储传值。来源：[Sansan 一手复盘：路由代码与模拟数据设计](https://buildersbox.corp-sansan.com/entry/2026/12/20/110000)（2027-01-01 核，产品源码未公开）。

**可以这样验（待试）：** 若承诺是「审批能看到刚改的金额」，用一笔合成报销，把 100 改为 137，按用户路径进入审批，核对是同一笔、值是 137；再开另一笔，确认没把所有记录一起改掉。两张都显示 100 的初始截图无法区分传值和各自写死。只审版式不必做这套；要验跨账号审批或后端保存，须在获准的测试服务上重放，单浏览器里的模拟记录不能作证。

<a id="visual-information-decision"></a>

### 界面质量要核用户能否理解关系并做决定，不只看画面整洁

**已知需要修什么时，用同内容、同视口的真实页面直接比较（待试）。** 首屏缩小看注意力落在哪里，原尺寸看关键信息能否连起来，再从正常入口操作：用户能否知道这里解决什么问题、哪个动作值得做、这个动作是否进入对应真实内容？对工作台看关键数值、条件和操作能否在当下相互对应，不能套宣传页的少元素原则。手机端检查重要对象是否仍能辨认和操作，不只数是否同样堆成一列。对没有新增用户体验承诺的局部 bug 不额外增加此评审。

Taste Skill 2.6 的作者报告两个页面已通过高密度检查，作者复看仍需在散布信息中拼出意义：订房首页把选择细节挤在介绍处，请求追踪器把主要用途藏在数值标签里。他们同时修改指导和生成入口，保留后续的比较/操作。在固定 `7de35f0` 的 [look-page.mjs](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/skills/taste-skill/scripts/lib/look-page.mjs#L647-L745) 中，检查从 DOM Range 取实际渲染文字位置而非容器宽度，散布提示限定在非工作台首屏并排除表单、网格、SVG 等；[正反夹具](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/tests/look.mjs#L777-L804) 检测远隔小标签，也要求不误报集中内容及工作台。

[固定 frame.mjs](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/tests/frame.mjs#L557-L570) 在九个视口记录文字间距和字号（实际间距断言按视口缩放，[计算](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/tests/frame.mjs#L212-L230)），作者的 Chrome/Windows 83 对布局夹具在1440×900时，超300px 间距19→0、低于18px 字号80→0。它只校准特定生成物的几何代理量，不证明产品更好、用户更理解或模型更强；这两个报告阈值也不是普适合格标准。若已有浏览器观察就不为几何提示安装 Skill。独立评审者能先看当前画面、指出具体错误或潜在摩擦，但真正的用户理解与偏好仍用真实任务/目标人群反馈接收；不把模型的解释或美学打分当成用户行为。

**依据：** [作者 v2.6.0 两例复盘及夹具数据](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/tests/field/hero.md)、[同材料比较设计](https://github.com/Leonxlnx/taste-skill/blob/7de35f0ae302b709f3d3e402d637288bd0298632/tests/field/compare.md)（一手，2026-12-29 核；固定源码静态核读、未运行，后者为方法说明非已完成人群对照）。[读者入口](../../decisions/product-improvement.md#使用反馈怎样决定保留再改或撤回)。

**先验证真实使用者能进入有价值的动作，再解释转化。** 使用 Codex 与 Claude Code 做独立应用的 foc 12-29 自报：5款 App 共226次首次下载、0付费；某款101次下载中98次在上线会员前，旧用户保留免费权益，作者称真正看到付费页的新用户仅3人。另一款的60台真实设备中，据作者仅1例耗尽免费额度并主动进入付费流程，恰遇服务端409扣点错误后卸载；作者也发现空书架要求用户先自行导PDF，使不少人尚未触达核心功能就退出。已有功能全绿也不能证明付费、首次使用等真实承诺可达。发现使用少时应先从真实新用户路径确认关键功能到达率、成功和退出原因，再决定改价格、入口还是修缺陷，不优先让 Agent 增加更多功能。来源：[少数派实际开发者复盘 §三](https://sspai.com/post/121829)、[真实 App Store 页面](https://apps.apple.com/cn/app/%E8%80%83%E6%88%91-%E8%80%83%E7%A0%94%E5%88%B7%E9%A2%98%E4%B8%8Eai%E6%89%B9%E6%94%B9/id6805894558)（一手社区、2026-12-30 核；产品上架可核，事件与运营账本私有，不能验证真实付费页曝光人数、卸载原因或后续改进效果）。

<a id="product-action-measurement"></a>

**功能有人用，旧指标却可能看不见；反过来，有事件也未必有人看到结果。** 给 Agent 一项产品改进时，先说清要改变哪个用户动作，而不是让它把现成指标做高。Amplitude 的 Wave 用回放定位问题、用行为数据估计范围，交 Codex 等编码 Agent 实施计划和验收条件，由团队决定发布并回看原指标。团队给文字答案新增保存到 Notebook：上线后 30 天记录 152 次保存，原有“会话产生价值”的指标却没把保存计进去。可以验证新入口确实有人用，不能把 152 次当成 152 个新增有效会话。修订指标时保留原口径；若两版都有可比事件，再按同一定义重算。没有历史事件就标明无法比较。

该团队用 100 段回放发现首页建议卡常被绕过（80 段里用户自己输入，12 段里点了卡），于是让已有使用历史的人看到相关卡片，同时保留手输和冷启动的通用卡。初期对照读数是**每百名曝光用户通过卡片发送的次数** 0.94→2.43，不是整体使用率提升 160%。另一次连接器推荐标签试验，开发者激活率 17.75%→24.61%，作者明确判为统计上不确定。决定是否扩大上线，要看目标行为和对照的证据强度，不按相对涨幅排序。来源（一手团队自报）：[产品负责人逐项复盘](https://amplitude.com/blog/wave-product-improvements)、[OpenAI 客户案例中的首日口径](https://openai.com/business/customer-stories/amplitude/)；两文分别发表于 2026-11-09、11-12，2027-01-02 核读；未取得原始分配与事件数据。

**在真实代码里，查事件在请求结束时记，还是在结果展示时记。** 这支团队还改了文档搜索，让过短或尚未输完的词不立即发请求。本仓从[公开发布的前端文件](https://amplitude.com/docs/_next/static/chunks/3967-8a906b9f5f595c33.js)抽出原搜索回调与输入变化处理，在 Node 中以可控计时器和响应重放：默认输入 `ab` 不发；`abc` 的 200 ms 等待内退回 `ab` 会取消。若 `abc`、`abcd` 都已发出且后一条先返回，只有 `abcd` 更新结果列表，两个成功响应却都记录 `Search Performed`。要验减少多余请求，可数请求；要验减少用户**看到**的空结果，应查当前查询实际展示的空状态，不直接数零结果请求。local-measured，2027-01-02：核发布代码的回调与模拟响应，未连接线上分析、未运行真实浏览器，也不是编码方法对照。

<a id="editable-output-acceptance"></a>

### 能看结果也能局部重做，才证明可编辑性

JP Caparas 的 GPT-6.3 Astra/Blender 两次 CPU 单跑约18/22分钟，模型自看帧并修正呈现，交付可打开场景和脚本；作者改一个材质再渲染，三个变体从原始版本各自修改。对可编辑交付要求，验一次获准的局部变更，同时核未指定的部分是否保持原样、产物能否再生成；最终画面好看不足以证明可编辑，也不代替产品实际交互验收。来源：[12-24 有可下载产物的作者实录](https://news.sulat.com/2026/12/24/gpt-ada-animation/)（个人一手，2026-12-26 核；单跑，非 Ada 对照，未下载实跑；[相关精读](readings/ada-jillclimb-long-horizon.md)）。

若交付物承诺可编辑/可控，真实消费者必须能从**导入后的实际初态**执行所需编辑并读回，而不是仅展示外观。本仓[独立单轴 Blender→Three r186 读回记录](https://github.com/dbvv1/a1dbv/blob/a2e1afc995316b5a88e1697dd0a975f9db00bda4/domains/game-dev/assets/3d.md)描述已摆到35°的部件又叠加35°后实际中心偏差30.07 mm；官方[源例](https://github.com/Sandflow-ai/sand3d/blob/b9d392fac95fc0f327190f7f816c79458b9aefff/docs/site/toys/asm_chain.py)声明两个关节，[展示 GLB](https://github.com/Sandflow-ai/sand3d/blob/b9d392fac95fc0f327190f7f816c79458b9aefff/site/assets/examples/asm_chain.glb)的静态结构只有三个平级网格，无关节元数据。前者是本仓此前单轴路径实测，后者为静态检查；均非完整产品运行验收。只承诺静态展示的交付不额外要求控制行为。

<a id="precondition-before-after"></a>

### 最终状态正确，也可能从未触发正确的操作

Henry 工程师将浏览器取证记为真实测试前置数据、操作前、操作后。只有末张截图容易误收本来数值就合格的场景。与[定向验收](#3-已知路径回归-vs-未知路径可发现性)结合：状态变化需要能区分未操作与已操作的前后证据；trace 或数据断言已有等价证据，不强制截图。未观测项保留原因。来源：[Henry 12-17](readings/henry-scope-and-evidence.md)（一手，2026-12-27 核，待试）。

## 3. 已知路径回归 vs 未知路径可发现性

**先决定要证明什么，再决定向 Agent 提供多少信息、跑什么。** 别把发现缺陷和验收已知承诺混成一次「自己测全站」。

| 现在要证明什么 | 提供的事实／最短验证 | 什么时候换方法 |
|---|---|---|
| 已知 bug、固定调用入口 | 取实际触发缺陷的输入、前提与期望，同一入口在旧版红、候选绿；保持行为的迁移则旧新同结果 | 不触及故障或测的不是实际候选时先纠正验证，不增加 Reviewer |
| 行为明确但实现开放 | 冻结业务场景、边界输入与正确预期，允许验收者接到候选实际接口（[自适应验收](#adaptive-verifier)） | 不强制参考实现的接口形状，不让候选反向定义期待 |
| 需求只说「跟旧版一样」，但操作细节未知 | [给两个独立实例](#working-reference)：先操作参考版获得预期，再从相同前态操作候选，比较动作后的业务关系 | 只需验证已明确的契约时，直接断言即可，不另搭参考版 |
| 新产品路线、未知缺陷或可发现性 | 给真实用户目标和允许环境，不先透露缺陷触发路线，自由探索并记实际范围、路径、停止/误触与可复现发现；发现后切定向验收 | 未遇见问题只是未发现；已知路径不能继续交给盲探索 |
| 多个现象但原因未定 | 先[分失败归属](#failure-attribution)，缺独立原因证据才做可证伪诊断，再对真实修复做定向回归 | 不能凭相似症状或相关日志证明根因 |

定向验收沿一条真实链取最少足够证据：**前提确实成立 → 决定性动作/实际入口真正发生（对象与身份正确）→ 对应状态、值或真实输出读回 → 独立期望判定**。前后状态需要区分时保留两者；实际执行失败后绕路再成功，仍是原用例失败、替代路径另记；必要步骤没有证据则未验。能用可靠的确定性读取就不用模型裁判；确有判定歧义才用独立裁判并校准误报。真正的审美、易用性与用户可发现性另需实际用户判断；文件结构或截图不能替代真实行为。

<a id="input-mode-and-outcome"></a>

**同一控件要区分「能操作」与「操作后知道结果」。** 若承诺键盘／读屏可用，选择一条受影响任务，区分实际输入模式，观察动作后的值、焦点及用户当时能获知的关键信息。MyFriendBen 的组件测试向组派发键事件且正确选中「否」；实际按键时焦点却停在「是」，NVDA 没在当下读出新答案；这是能提交但反馈有损，不是完全阻断。另有六个纯键盘阻断，研究者用 NVDA 浏览模式反能绕过：该模式由读屏器激活控件，不能替纯键盘验收。对读屏重复/漏读，先让使用者检查可用界面字段，说明进入时读一次、焦点改变才重读的内容，不以语音逐字相同当合格。见[原始研究、固定组件与 Codex 使用者复盘](readings/keyboard-focus-and-spoken-feedback.md)。

<a id="verification-fallback-boundary"></a>

**环境失败后换了检查入口，要同时保留成功的窄证据和原承诺未验的部分。** 一个公开 Codex Desktop 实践中，Angular 分类筛选原计划走组件交互；安装测试依赖失败后改用 Node helper 测试，命令恢复为绿，但自动检查只证明请求参数构造。下一任务只换验证层、未改产品源码，[固定前后差异](https://github.com/rsantrod/codex-zero-hero-app/compare/7741daff30c0acb96ffa3a4c4e64051b2d523c18...95a8e78767b5ed2a7cd16ed8f4fe30b8f3693240)仅改测试、依赖、配置与 README。新组件测试从实际下拉框事件到模拟 HTTP 请求、返回后 DOM，另核空结果、失败恢复与账户摘要。旧 helper 断言已在这条链覆盖，不必叠跑。

本仓 2026-12-31 对两固定版本独立实跑（Linux、Node 24.24.0、npm 11.21.3、Angular 21.2.25）：原版两条 helper、新版三条组件测试均绿；分别破坏产品的事件绑定、丢弃调用处分类值，原版均 2/2 绿，新版每次均 1/3 绿、2 条因缺正确请求而红（后一种明确收到不含分类的请求），撤回改动后新版再 3/3 绿。新版原锁文件的 `npm ci` 因缺两个可选 peer（`@emnapi/core` 与 `@emnapi/runtime`）未能安装，只在隔离副本补锁后重试，既有锁定包版本未变。足以证明这两种缺陷的检出差异；jsdom 和假 HTTP 仍不等于真实浏览器／后端，返回全部类别及部分启动失败时的竞态未验。来源：[10-20 原实现](https://worksonmyagent.com/articles/02-turning-a-feature-request-into-an-engineering-task/)、[10-23 复盘](https://worksonmyagent.com/articles/03-giving-codex-a-meaningful-verification-loop/)（一手）与本仓组件测试复跑（local-measured，不是新模型生成对照）。

Claire 的代码检查成功后仍有实际预览中的问题，后两轮浏览器 QA 才发现；MIXI 通过 Codex 在真实手机上操作发现陌生使用者会卡住的路径。

SWE-sweep-GUI §3.3 控制信息梯度：24 个目标缺陷，同 GPT-6.2 Astra/high 自由探索 1/24、给功能名 6/24、给前置条件与操作序列 22/24；Opus 5.5/high 为 0/24、4/24、17/24。梯度未给期待或实际结果。BG-DIVER 的[可达性与正确性](#deep-state-coverage)仍适用：先查触发状态，再查动作是否真正发生，最后判断结果；到达异常也可能误作正常设置。给明确触发条件不是把盲测答案告诉模型，而是应对已知承诺的真正验证。

**观察手段的例子：** TeXstudio 核两个引用同行/分行，LibreCAD 核重开后实际显示/选择及文件内容；决定性证据不同。MCP 只在能操作目标环境并反馈实际结果时有用，不能因工具更复杂就认定验收更深。

**一手依据：** [Claire](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)、[MIXI 厂商刊载客户自报](https://openai.com/business/customer-stories/mixi-codex)；[SWE-sweep-GUI §3.3/表3、§3.4](https://arxiv.org/html/2612.23840v1)（2026-12-27 核；[联合精读](readings/gui-discovery-vs-acceptance.md)，固定参考的小样本触发梯度非实际项目的通过率）。相关：[验收模板](../../../templates/codex/.agents/skills/verify-completion/SKILL.md)。

<a id="exploratory-finding-intake"></a>

**自由探索的价值看确认了多少独有缺陷，而不是报告数或表面准确率。** 做实际 bug bash 时，用现有 issue 列表区分：已确认的新缺陷、同一缺陷的额外复现路径（相同路径重复不另算）、已排除报告、待复核候选。先复核影响较大的候选，保留真实初态、实际动作和即时结果；确认后再转定向回归。同一缺陷在创建和编辑入口都发生，可能需要两条回归，但不是两个独立缺陷。

Momentic QA-Bench 的固定结果中，Browser Use 对 Gitea Issues 自由探索三次（各30分钟），报告均值1.33、已知缺陷0.33、未匹配1.00、匹配已排除报告0，显示 precision 100%；按三次还原即约四份报告中仅一份匹配已知缺陷，三份尚待分类。评分将未匹配排除在 precision 和 score 外，precision 的匹配报告含重复；同一复现路径重复另扣分。已知标签由多 Agent 探索后经人审形成，recall 仅相对此标签集。原数据卡的另一个 Gitea PR 案例：删掉唯一评论后，评论消失但计数仍为1，刷新才为0；只验刷新后的结果就会漏掉实际缺陷。来源：[固定评分定义](https://github.com/momentic-ai/qa-bench/blob/781cb39d298b9e4eafeccb60ffb81e867885f180/README.md#scoring)、[结果 CSV 第2行](https://github.com/momentic-ai/qa-bench/blob/781cb39d298b9e4eafeccb60ffb81e867885f180/results/2026-11-02.csv#L2)、[数据卡](https://github.com/momentic-ai/qa-bench/blob/781cb39d298b9e4eafeccb60ffb81e867885f180/DATASET_CARD.md)（厂商一手，2026-12-31 核及静态复算，未复跑；非工具选型对照）。

**浏览器验收不能让观察手段制造待验证状态。** Openverse 的短屏可达性与扩窗内容图回答不同问题；Zoonk 的首次用户激活回归在保留 trace、仅关闭 DOM 快照后通过。按[短视口与内容截图](../../23-browser-verification.md#viewport-vs-content-capture)和[实际激活轨迹对照](../../decisions/verification.md)分别核原操作与诊断需要（一手项目记录，2026-12-31 核，未复跑）。

<a id="target-environment-trigger"></a>

**小样本通过而真实交付仍有风险时，把环境变化与需求变化分开。** 例如实际批处理可能在第三页才遇到服务临时失败。保留同样的输出契约，用代表真实规模的数据在目标条件下重新调用实际程序；只挑会改变行为的条件（调度入口、服务状态、资源/版本限制等），不盲遍历全部系统配置。没有获准的目标环境时用隔离夹具重现具体条件，真实环境仍记未验。

TwinEnv-Bench 的公开物流任务将同一客户逻辑放入两种服务配置：两边交互样本45单均只到第二页，隐藏验收用700单；目标第三页等固定页经历503、503、200，普通补丁加好了承运人名称但到第三页报错。参考解同时保留映射并处理有限的幂等读请求重试。验收重置夹具先前输出、实际启动程序，比较退出状态与完整有序 CSV 矩阵（包括头、每单的各字段），不是只数行。这里查到服务异常不等于程序处理了它，重试也只适用于已知可以安全重试的操作，不盲重试有副作用的写入。[固定 task/客户端/参考解/验收代码](https://github.com/TraceLite-AI/TwinEnv-Bench/tree/31c8f62c8c8f474533a7beaa47ea4f9f1e3ff512/data/tasks/E5.2-01-flaky-503-shipments)。研究中可机器筛查的277条已探查失败轨迹（51题）有158条输出已呈现约束，静默子组187条中49.2%；仅凭探查次数不能确定因果，也不证明 Agent 已理解。把工具读到的真实事实落实为实际触发 → 完整输出 → 独立判定，才算闭合原来 §3 的验证链。（一手，[论文 §5.3 与精读](readings/twinenv-environment-adaptation.md)，2026-12-28 核；公开夹具静态核读，未运行。）

<a id="docs-proof-boundary"></a>

**验证一份操作说明，先问现有证据究竟证明哪一步。** 从问题入口能走到正确段落，证明找得到；按文字产生下游要消费的工件、经过真实判定，才证明做得完。Pants 的分片指南两版都有对应测试文档，初稿却没有入口指向该做法；最终版链接能到达，不等于运行过跨作业合并。DoGBench 裁判只核来源，不执行示例或点链接。若交付只承诺修入口，别重跑整套 CI；若承诺工作流能用，指到正确标题就停仍然不够。[原案与版本核查](readings/dogbench-docs-reader-path.md)（一手及本仓静态核查，2026-12-31）。

<a id="working-reference"></a>

### 「照旧版做」：实现可以不同，同一操作的结果要对得上

给 Agent 一个可操作、版本固定的参考实例和一个独立可改的候选实例，用可重置的测试数据，不共享写状态。先让它在参考版回答一个尚未定清的问题：把卡片 **拖到另一张卡的正中央**，松手后排在它前还是后？探索会改状态；正式比较前重置两边，各自通过同一前置路径造出相同的列与卡，从相同位置释放，读取两张卡所属的列和先后关系。最后一次相关改动后复跑**这一手势**，不是在其他卡上演示一遍「能拖」。若需求是全流程，前置建板、移动、重排分别可用于定位，交付另看同一条链能否走到底。

MSR Montréal 的 ProgramDistill 提供了反例：GPT-6 Astra 重建的看板能拖，居中释放后的顺序却与参考版相反，最后检验的是其他看板操作。三种模型重建 12 个应用，团队对 977 个未通过的单项行为归因，其中 59.2% 在参考实例上根本没有被观察到。先补对旧行为的认识，与已经观察到却实现错了，是两种工作；堆观察次数不能代替它们。这里重建 Agent 收到文本、可访问性信息和元素等结构化观察，**没有截图输入**，也不是视觉保真度对照。

**依据**（2027-01-02 核）：[团队原文](https://microsoft.github.io/debug-gym/blog/2026/09/programdistill/)与[论文 v2 图 12–13、局限](https://arxiv.org/pdf/2609.18805v2)（first-hand，合成重建任务）。本仓用固定数据集中的[重排轨迹](https://huggingface.co/datasets/microsoft/ProgramDistill/blob/dc782f7003ae00738260996d02d77920d08a5db1/tasks/full-reconstruction/knowankit_trello_clone/tests/traces/reorder_test_api_before_implement_api/reorder_test_api_before_implement_api.json)和[实际判定函数](https://huggingface.co/datasets/microsoft/ProgramDistill/blob/dc782f7003ae00738260996d02d77920d08a5db1/tasks/full-reconstruction/knowankit_trello_clone/tests/scorer/trace_replay_validator.py)核判断口径（local-measured）：原最终观察通过；合成三种观察分别把顺序翻转、父节点改为不同或使起点匹配两个元素，只断言两个名称都可见仍全部通过，原关系断言三种都能拒绝。这是离线复核评分器，不是重跑浏览器或模型。

## 4. 独立裁判不能共享被测实现的错误

Berkeley 项目三个解法结果一致却共享同一个错误，某值差 12%；后来锁定裁判、让另一个执行者攻击它，并通过植入缺陷校准，发现 72 个中的 71 个。Shopify 使用旧生产实现作参照，Quixote 在计时前先对成熟引擎的查询答案。这三种情况共同指向：**被测实现不能偷偷改变判定规则，判定规则也不能复用同一个错误来源。**

如需确认现有回归能否真抓错，在临时副本运行一条原故障或人为植入一个已知缺陷，再用同一条冻结检查跑修正版。若几个算法都从同一个错误常数取数，增加 Reviewer 人数不会补足独立性；应找独立的规格、真实参考实现或数据。 DevTune 的 Blood 队列任务中，Opus 自建简单 Perl 参考服务，用同一随机请求流比对实际队列，并反复强制停止和恢复；作者报告 16 轮、344 次重启、96,000 条响应一致。此例适合启发持久化任务的回归方式，仍是实现模型自己选的测试预期，不替代独立隐藏验收。[精读及证据边界](readings/blood-cold-start-cost.md#4-反馈快帮谁省时间反馈没碰到什么)（一手，2027-01-02 核）。Lydia 的 Stop hook/CI 可以落实已有检查，但要先走一条真实红灯才能确定接线，不能靠配置存在证明成功。

**一手依据：** [Berkeley](https://www.anthropic.com/research/will-claude-discover-dark-matter)、[Shopify](https://shopify.engineering/rust)、[Quixote](https://kenn.io/blog/building-quixote/)、[Lydia](https://claude.dev/blog/rethinking-claude-code-best-practices/)。历史批次：[Berkeley 反例](readings/berkeley-independent-verification.md)。相关：[评测与已知坏版校准](../../22-agent-evaluation.md)。

aptpod 的实际嵌入式 demo 更直接：14项测试全过，README 的后缀约定也写对了，但实现和测试期望共享了错误（协议字段误拼前缀、纳秒范围越界）。另开不继承实现会话推理的验证者，依官方原文发现2处，修后31项通过；后续冻结温度候选 commit、独立执行48测未报问题，摄像头不在审查范围。另一处已记录端序未确认，仍在实际发送一次错误 payload 后才纠正；说明未确认的文字只是定位线索，不是预防。**需要验证的是判据来源、不是 Reviewer 数量（待试）：** 有独立确定性期待及真实入口就直接验；否则让验证者从原规范/已知正确输入输出建立期望，不靠实现推导。对尚未确认的外部协议/格式，先用获准隔离 fixture 核已知值的编码和读回，实际消费者验证前不宣告可用，不因 caveat 放行外部写入。原文服务器收到60/60为两系列合计、非逐值或每系列完整；15分钟是温度接入当时的认证和人工画面确认，非交付总工时。来源：[aptpod 12-24](https://tech.aptpod.co.jp/entry/2026/12/24/110000)（作者一手，2026-12-28 核，单次实机报告非对照；无本仓运行）；[增审与成本的边界](models-and-evals.md#process-package-comparison)。

<a id="port-proof-consumer"></a>

### 迁移后的结论成立，不等于旧消费者还能使用它

如果译后的定义把原问题简化了，哪怕证明检查器本身正确，绿灯也可能回答错问题。先核实际构建入口覆盖了哪批文件，再挑一个真实消费者：它需要的是同一个返回值，还是要按旧接口构造、分解或传递该值？CompCert4Lean 早期根入口 0 个导入，修复后直接导入 167 个已有模块。其链表成员关系旧译法能让一个等价命题立即成立，却没保留头/尾两种证据的构造接口；后来两种构造都由真实集合模块调用。这比给同一个简化定义再写更多自洽测试更能判断迁移是否可用。若承诺只有对外结果，不必强制内部表示不变。

**来源：** [论文 §3 与附录 B](https://arxiv.org/pdf/2611.21084v1)（一手）；[固定源文件、消费者和本仓静态对比](readings/compcert-port-proof-boundary.md)（2027-01-02 核，未重建编译器）。

<a id="adaptive-verifier"></a>

### 验收要允许新的正确实现，不允许事后重定义成功

任务接口开放时，可以先冻结由人确定的行为场景、边界输入和期望，再让独立验收者适配**候选的实际接线**，真正调用应用。已有稳定接口的故障修复直接用固定测试即可；无需动态验证。Senior SWE-bench 的设计题采用这种组合，另让裁判检查测试脚本是否真正触及功能；校准报告综合预写测试与自适应验收的 balanced accuracy 为 0.92，误接收率 0.11。机制仍可能犯错，保留已知坏例校准和测试执行记录；期望不应从候选实现反向生成。

**一手依据：** [Senior SWE-bench，§4.1–4.2 与附录 C](https://arxiv.org/html/2612.35119v1)（2026-12-25 核；[完整精读](readings/senior-swe-bench.md)）。研究机制非本仓实测。

<a id="executed-step-verdict"></a>

### 判定和执行分离，但裁判也必须核决定性动作

Huy Tieu 团队的已知 GUI 用例出现过删数据让断言通过、改名称绕开真实冲突；分离执行器和裁判后一次43项回归抓到4个缺证据的 pass，仍漏6个（5个错项目、1个较弱匹配）。另桌面 runner 未将预期失败用例判过，却在61个应失败步骤中误收5个，云 runner 无逐步结果。这暴露的是裁判漏核[决定性动作](#3-已知路径回归-vs-未知路径可发现性)，不是缺少更多自由操作。裁判需要原始证据而不只是执行器摘要；修 locator 不自动改预期。原答案键也可能错：作者复核27次原未知真实错误并重新计正确报告，包含重载丢数据；保留原判据与原结果，另记新异常复核，确认后才更新下轮预期。

**真实操作已走对，仍要核决定性断言。** TestMu 的 VIP 售罄任务原来漏写“开始第二次报名”，两份未改的候选各 2/3 次失败；补明确切换和确认步骤后六次通过。但本仓解析[固定原始执行记录](https://github.com/harishr-testmuai/ai-coding-agent-regression-study/blob/926b8326ab04cbcefbac1f3fdfa86a17c904a40d/results/checks-s/runs.jsonl)，六条中四条把“不可选择”验成 `checked === false`（可选择但尚未选中也会通过），仅两条验 `matches(':enabled') === false`。两份[实际修改](https://github.com/harishr-testmuai/ai-coding-agent-regression-study/tree/926b8326ab04cbcefbac1f3fdfa86a17c904a40d/results/builds-s2)均确实禁用该控件，这是四份回执的证明缺口，不是额外应用回归。确定性断言已有就复用；没有时核生成断言是否能让已知错误状态失败，或实际尝试选择并观察状态不变。来源：[团队研究 §5.4](https://www.testmuai.com/research/ai-coding-agent-regression-study/#evaluation-protocol)，2027-01-01 核；原始日志和 diff 复核，未重新运行浏览器或模型，不据此排名。

**一手依据：** [Huy Tieu 11-24](https://huytieu.com/blog/coding-agents-playwright-and-testing/)（2026-12-27 核，自家产品多次熟悉运行、不同模型及事后复核，非同题同模型流程对照；[联合精读](readings/gui-discovery-vs-acceptance.md)）。这是[独立裁判](#4-独立裁判不能共享被测实现的错误)在真实 UI 的具体证据入口，不将独审或多代理定为默认。

<a id="9-regression-断言必须触及使用者实际执行的代码"></a>

### Regression 断言必须触及使用者实际执行的代码

Dora [#2929](https://github.com/dora-rs/dora/pull/2929) 修复日志筛选与截尾执行顺序；首条新增测试直接按正确顺序调用两个 helpers，正式输出路径即使还按错误顺序也能过。评审要求将真正共用的行为收为单一生产函数，实际四个输出入口使用它，测试亦依赖它；此时故意调回错误顺序才会红。

**针对这个盲点：** 查测试是否重造了生产算法或直接调用理想化 helper，而实际使用者走另一条路径。如果新函数在基线不存在，从两版共同可调用的入口比较，或用受控变异验证测试真触达；编译失败不能当作目标缺陷的红灯。若能稳定复现，Databricks SLAyer 先单独提交失败测试，记版本，再修复并让同一测试不变而通过，便于审查；[来源及边界](readings/databricks-slayer-cause-evidence.md)。Dora 一次 mutation testing 后补 22 项测试，检出比例 37%→43%，仍漏过半。定向变异适合发现盲区，不要求每次提交都跑 10–18 小时的全套变异。

PathGuided 观测 Opus 5.5 自行在隔离副本做变异时发现，本该只令串行化判据失败的变体使三个测试红灯；实际原因是替换打坏了语法。它重新制作语法有效的变体，在预期行为上观察失败后才认定检出。**记录可解释的红灯，不能仅记录变异前绿、变异后红。** [作者轨迹与边界](readings/workhorses-review-profile.md#frontier-observed-behaviors)（一手，2026-12-30 核）。

**一手依据：** [Dora 11/11 维护复盘](https://github.com/dora-rs/dora/blob/main/docs/blog/2026-11-11-maintaining-dora-with-agentic-engineering.md)（2026-12-25 核，[完整精读](readings/dora-agentic-engineering.md)）；相关：[独立裁判 §4](#4-独立裁判不能共享被测实现的错误)。

<a id="校准裁判时从原始输入进入完整生产路径"></a>
<a id="raw-pipeline-oracle"></a>

### 校准裁判要从原始输入进入完整生产路径

Prebloom 原项目23项 unit 全过，115个金补丁从原始数据经同样预处理/评分后14个被误拒（train 13/97、eval 1/18）：脱敏误删 decorator 的 diff 行标记、整段 strip 擦掉合法上下文空格、末尾无换行标记被错误解析。裁判单测可正确而上游破坏输入；应把已知好例和坏例从真实入口贯穿所有转换，查预期故障而非初始化偶然报错，不只给末级 checker 精心制作的合法输入。来源：[Atemoya 12-06](https://zenn.dev/atemoya/articles/3e89fc703d7530)、[公开审查结果](https://github.com/Methurcoder/ml-prebloom/blob/main/results.md)（一手报告，2026-12-27 核，单次无 Skill 对照，未宣称修复后的误拒率）。

## 5. 验收机制也需要独立评估：从真实漏报和误报升级

Claude Code 团队的可靠性表有 39 条按 diff 触发的检查，每次通常只匹配 3–10 条。比如会话存储或消息类型变化时，要重放旧 transcript，确认缺新字段的历史仍能恢复。它不是每次都运行的通用长提示。新规则先 observe（只记录若开启拦截会出现什么结果），核查误报再决定 enforce；评审读 base/default 分支的 REVIEW.md，固定到具体提交。

更重要的是**反向检查评审的后处理**。团队对事故和回退的旧 PR 重建审查时点，加上差异规模接近且后来表现稳定的对照，分别统计初次发现、核验后保留及最终上报的真缺陷；调规则的数据与固定测试集分开。如果初次检出多而最终漏报，应修筛查或合并阶段，而不是给首个 Reviewer 加大模型。反复出现且能从 diff 判断的错误才有理由沉淀规则；必须改变完成条件的需求例外由人决定。

**自己项目的最小试法（未试）：** 选真实被回滚的一个补丁和规模相近的良性补丁，先固定其基线、行为断言和接收条件。在不改现行门禁的观察模式跑一条候选检查，确认能检出坏例、不把好例当严重问题；歧义和原有缺陷单列。后续遇再现时，再逐步扩大。

**一手依据：** [Claude Code 验证工程文章](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)（2026-11-16；S+，[完整精读](readings/claude-code-verification.md)，2026-12-25 核）。参照本仓[评审质量](../../09-review-and-quality.md)、[验证](../../decisions/verification.md)；不据厂商自报改变默认。

<a id="citation-semantic-support"></a>

### 证据存在与证据支持主张不同

Outfmur 的需求匹配项目中65个不获原文支持的输出均能找到对应文本，包括无关页面字串；所以“附一条可查的引用”不能替代语义支持。验需求抽取/研究/评审时，核证据片段是否确实表达所断言的业务条件或触达真实行为，而非只查链接或关键词。其[公开交接检查器](https://github.com/outfmur/ai-agent-handoff-kit/blob/d79b376aa9185942c8cff59ce113fb07cf70abc6/tools/check_round.py)同样只查任务状态与证明样式，不能判断真实完成。来源：[12-18 项目复盘及代码核读](readings/codex-long-task-state-identity.md)（社区一手，2026-12-26 核，代码静态检查，原项目非公开）。

<a id="weighted-verified-service"></a>

### 必需正确性门禁与连续性能分数分开，没观测的项目不计过

Modal 真实云任务评分器中，必需入口检查可权重0但失败整题0；部分分按 collected tests 为分母，skip/XFAIL/超时未返回不赚分，0收集0。性能仅在实际测试通过后按日志指标连续计分，测量错误不能补成功；成本另测空闲计费和首次调用仍正确及时，不能靠停掉服务赢成本分。原业务目标与评分满/零边界并不相同，综合高分不能替代关键产品验收。来源：[Modal 评分实现](https://github.com/modal-projects/modal-bench/blob/638105942f323ef322bfc60727d788cafea4521a/tasks/modal-001-custom-voice-llm-serving/tests/base_test.py)、[评分清单](https://github.com/modal-projects/modal-bench/blob/638105942f323ef322bfc60727d788cafea4521a/tasks/modal-001-custom-voice-llm-serving/tests/manifest.json)（一手静态核读，2026-12-26 核；[精读](readings/modal-bench-production-score.md)，未部署实跑）。

<a id="rule-uptake-vs-outcome"></a>

### 验一条新规则，区分它写了没、适用时做了没、结果有没有变好

Notary 原实验额外480次可观测探针：文件级一次动作在65%文件遵循，函数级多次动作16%函数遵循；两者要求的行动次数不同，部分数据为追加探索，不能作为文件规则必优的证据。获准规则本身执行情况未知。采用[过程证据的四状态](task-and-context.md#process-witness)，再连接[新增规则的实际收益](models-and-evals.md#cross-task-harness-retention)，不以遵循率决定已有权限边界。依据：[Notary §IV–V](https://arxiv.org/html/2611.29727v1)（2026-12-26 核，[精读](readings/self-evolution-regression-evidence.md)）。

<a id="premerge-discoverability"></a>

### 事故转成评测前，先验证当初审查者有无机会发现

Roblox 的 600+ 历史 PR 评测先重建 review 时精确版本，剔除必须依赖事后事故信息才可判断的案例，由工程师确认缺陷及合法例外。对一次已有真实回退，问是否存在当时就能追到的代码路径：若有，用它检验 Reviewer；若必须看到新生产数据，修真正的运行反馈缺口。团队生产 73% findings 实际触发改代码，91% LGTM 未在后续观察中出现需修问题，是精确性/一致性近似，不等于独立缺陷集的召回率。代码是否正确之外，放行仍取决于影响范围、后果、可恢复性与授权，不能由一个 review 代替。

**一手依据：** [Roblox §2–3、§6](https://arxiv.org/html/2612.17494v1)（2026-12-26 核；[精读](readings/roblox-review-economics.md)），内部体系报告，非本仓复现。

**历史修复的重新报警也不自动等于检出。** Actual Budget 的60个历史 reversion 中，两组分别多4、2个差分红灯，后一组两个是旁支风险，未命中目标（作者人工核验）。因此现有 checks 已能复现的 bug 不再算新增收益；新增红灯须核是否来自原始行为，区分缺 API/收集失败/环境问题。将用于学习的历史与评估留出隔离，另列本来就存在的真实缺陷；[配对数据与实际评分口径](models-and-evals.md#historical-guardrail-increment)。

<a id="pinned-ci-review"></a>

### 异步复审和 CI 报告先对齐版本，再判断有没有新坏处

OpenAI 新版预置只读审查的官方契约要求核查目标分支当前 tip、待审 head 和完整变更文件数（包含分页），开始/结束均核；实际行为差分从 merge base 到 head 比较同一输入，查真实消费者及已有检查能否排除问题，报告未读路径。CI 诊断则固定 run ID、attempt、SHA，从首个相关故障查起，并仅与确实执行相同工作、条件接近的历史运行比较：缓存命中或跳过并不证明曾通过，单次重试成功也不能断定偶发失败。

有了上述信息，再判断旧报告能不能用于当前候选，而不是照单全改。实际 PR 的反馈还需覆盖 review 正文、行内线程、普通评论三个来源；[Goose 的已合入未解决线程及实际补丁](../../09-review-and-quality.md#pr-feedback-disposition) 与 [Facts vs. Skills 的漏读正式 review 反例](task-and-context.md#facts-vs-procedure) 表明，反馈获取、真实代码修复及项目准入是不同事实。按当前版本的实际处置收敛，不把线程状态当通过或重修指令。Barnwell 的真实维护个案中，CI 与复审同时启动，确定需修改后只取消对应旧提交的检查，最终待合入版仍需重验。第一方预置 Agent 默认只读、无执行环境，不替代实际跑测试；直接定制会话时覆盖 instructions 或 tools 会替换该项默认配置，不是附加。

**依据（2026-12-26 核）：** [OpenAI code review](https://developers.openai.com/api/docs/guides/agents-api/prebuilt-agents/code-review)、[CI diagnosis](https://developers.openai.com/api/docs/guides/agents-api/prebuilt-agents/ci-diagnosis)（一手官方契约，未实跑），[Barnwell](readings/d4b-migration-review.md)（社区一手）。不要求安装 Agents API。

<a id="queued-verification-identity"></a>

**本地排队验证也有版本归属。** 同时开多个 Agent 时，若请求后仍编辑，晚启动的原地测试不能证明原来的内容。应在提交检查时固定实际工作树（含相关未提交变更）、参数和会影响结果的环境；只有同一有效输入的尚在运行/排队检查才共享。新版替换同范围的不再需要的旧排队请求时，旧请求标记被替换而非通过；副作用须独立执行。DRESS CODE 的 devpool sandbox 快照支持该机制，但默认 inplace 中 singleflight 只核工作树身份、环境指纹只核选定变量，故不能据此认定实际输入一致；sandbox 也只是工作副本而非权限隔离。无需为无竞争项目增加调度服务。来源：[团队原文及固定实现精读](readings/devpool-local-verification-queue.md#job-identity)（一手，2026-12-30 核，未运行）。

<a id="verified-integration-head"></a>

### 异步集成的绿灯必须属于实际合并态

只在[确有合并瓶颈且独立发布约束](coordination.md#merge-vs-release-readiness)时比较后验方式。发布起点固定在已验的具体提交，而不是最新 main 或最后到达的绿灯通知：A 已验、D 组合失败、G 组合通过，已验头可以 A→G；D 仍然失败，不证明每个中间提交都曾通过。

Uber 公开 Stovepipe 代码将内部成功基线与对外发布指针分开：先持久化实际 request/版本的验证事实，再读取发布 ref、确认 `LastGreenRequestID` 与 `LastGreenURI` 所有权，按预期旧值条件更新；写冲突后重读并复核，不让晚到的旧绿灯倒退发布头。源码测试特意让旧请求通过守卫后插入新请求的完整推进，仍保留两条验证事实/通知，但最终指针保持较新的结果；取消/被取代请求无验证事实。消费者应从有效记录/指针锁定本次构建 SHA，通知只作唤醒。独立检查是否齐全、缺失是否阻塞仍按实际发布契约判断，不能靠指针名字。

**一手公开实现（2026-12-28 静态核读）：** [record.go](https://github.com/uber/submitqueue/blob/4b56b87cf2adae044395394c60f6ea84d53ee2fb/stovepipe/controller/record/record.go#L333-L405)、[竞争与乱序测试](https://github.com/uber/submitqueue/blob/4b56b87cf2adae044395394c60f6ea84d53ee2fb/stovepipe/controller/record/record_test.go#L609-L690)。未执行测试或验证实际部署；这是公共实现，不是内部生产代码的实测。[完整精读](readings/verified-integration-head.md)。

<a id="6-正确性测试生成性性质和视觉输出的盲区不同"></a>

## 6. 实际产物的形式、内容、消费者分开验

Jamin Kim 的视频叠层渲染优化自报 38 秒 vs 72 秒，自检判所有帧通过，但与参考渲染对比发现第 395–620 帧错误。它直接反驳“更快且自测全绿就接收”。Claude Code 团队提出把样例 E2E、生成输入的性质测试和新旧实现差分分开：E2E 给失败步骤和截图，性质测试主动尝试打破不变量（例如编码/解码回环、合法重试幂等），差分将合法变更列白，其余结果核旧版本。

**具体选择：** 视频中间帧或状态跨度大时，对冻结输入和参考产物检查多处关键状态、首尾及实际时间序列，不能只看终点或候选自己的 checker；若已能对账全帧，就用独立脚本。对解析器、序列化及排序等有清晰不变量的组件，用项目原有性质测试工具扩大边界输入；若不存在合法领域 oracle，别用模型自生成的值冒充真值。

**一手依据：** [Jamin 失败原文](https://jaminlabs.com/blog/30-days-870-commits-46-repos/)（A+，个人失败汇报，非外部复现）；[Claude Code 验证三类测试](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)（2026-12-25 核）。相关：[维护中先证明语义再测速](maintenance.md)。

<a id="decoded-export-semantics"></a>

### 容器元数据合格，不代表输出内容对齐

Clawcut [实际延迟音频回归](https://github.com/nickytonline/clawcut/blob/fa74f51f05f5d1eaa179f19a3dfb137a73736f8d/tests/test_export_content.py) 合成首秒无音频包、后续两秒不同频率的输入，按真实编辑位置导出30/60fps，再解码 PCM 检查两个时段的音频内容；提取、预览波形及剪辑路径分别测时间对齐。比只看时长、帧数、格式更接近消费者执行结果。对媒体或序列转换测试选可区分的合成信号，实际通过最终读取器验证；真实审美和交互另验。来源：[Clawcut 修复提交与精读](readings/clawcut-executable-contracts.md)（公开代码静态核读 2026-12-27，未复跑）。

<a id="export-consumer-layer"></a>

**导出多个格式时，只改一项应该可见的属性，看哪个消费者真的画出来。** Lumivid 的公开字幕组件能把双层描边写进 JSON、CSS、SVG，但 CSS 写有第二层颜色变量，不等于样式规则使用它。本仓固定输入只换内圈颜色：生成的 CSS 只有变量值变化，画描边的声明不变；SVG 则有独立内圈，Inkscape 1.4 栅格化的两张 354×181 图实际相差 3,421 个像素。若交付是“CSS 可供业务另行组合”，读到变量就是有效能力；若是“页面已显示双圈”，要走真实页面，不拿属性存在、分析器拟合误差或 SVG 成功替代。换检查前先说清交付的是哪一个。来源与复跑范围：[Lumivid 精读及固定导出器](readings/lumivid-delivery-boundaries.md#export)（local-measured，2027-01-01；未测浏览器）。

<a id="commit-output-manifest"></a>

### 数据管线：验的是当前提交产生的真实数据，不是 SQL 可以执行

Grab Scarlet 把隔离 CI 运行产生的表通过 manifest 关联到提交；验证者读实际产物，根据变更挑键、分区及应检查字段，核数据类型、数量、空值、统计值和行级差异。逐项不可判定时不接收，版本变化则旧结论过期。对自己的 ETL 或报表，先保留候选版本/输入范围/实际输出的关联，取业务要求核数据本身，区分有意语义变化和错漏。只比行数也可能漏掉错误映射，不能一律用旧表数值当正确答案。

**一手依据：** [Grab Scarlet 11-23](https://engineering.grab.com/how-grab-built-scarlet-blog)（2026-12-26 核；[精读](readings/grab-scarlet-data-validation.md)）。原文上线首跑复验仍属计划；不在未获准范围读生产数据。

<a id="actual-output-rechecks"></a>

<a id="7-自测全绿之后核真正的新产物和实际操作"></a>

### 自测全绿之后，核真正的新产物和实际操作

**源码已改、结果还旧时，先定位哪一环不一致。** 沿实际源码/候选版本 → 构建产物 → 当前安装或加载的实例 → 实际消费者与操作，用可区分版本的证据定位第一处偏差。只有实际产物及消费者都符合目标时，才回到行为逻辑。要靠「查不到」排除一环，先用已知存在的对象校准该查法。发布包另核实际外部依赖和支持的旧调用（[兼容维护](maintenance.md#5-稳定承诺需要按表面检查源码构建不是发布包检查)）；改的是指令或配置则核[宿主实际读取](task-and-context.md#effective-skill-release)与[真实入口输入输出](#harness-actual-input)，不反复重建软件。

一手研究（2026-12-21）：[ProgramBench Pro 附录 C](https://arxiv.org/html/2612.33947v1#A3.SS2) 在 777 次运行中仅 60 次显式报告自测数量；这组自测平均通过率 97.2%，独立场景得分 46.0（不同指标，非全样本）。Joplin 例是先在指定笔记本新建笔记，再重命名并读回正文，不只检查列表标题。

两条本仓旧实测说明问题不是再堆同一套自检：

- [Catalog Compare](../2026-10-10-catalog-compare.md) 固定源码的 95 项核心、11 项导出检查通过，独立 Decimal 另核 41 行／102 个数字字段；但旧浏览器回执的 HTML hash 对应另一版本。验证记录的结论只能绑定实际受检产物。
- [Ra & Apep](../2026-10-12-codex-delivery-cases.md) 的固定前后版在 JavaScript 启用时均有 12 项自检通过，但自检只验滚动计算；在禁用 JS 的真实浏览器中，旧版重启按钮不动，新版原生锚点使阅读回到起点。这里的正确选择是复用原生平台行为，并在所承诺的输入条件下执行实际用户动作，而非扩大无关自检。Catalog Compare 原验证核于 2026-10-10，Ra & Apep 原验证核于 2026-10-12；均未做模型或开发时间对照。

这两项本仓实测只支撑各自的[实际版本与消费者身份](#pinned-ci-review)、[真实路径回归](#4-独立裁判不能共享被测实现的错误)，不增加新工具默认。

**构建断点的实际反例：** [GO Android 11-20](https://techblog.goinc.jp/entry/2026/11/20/160402) 的真实案例中，宿主和 Claude Code 沙箱的源码 hash 已相同，Logcat 证实正确页面，Layout Inspector 却没有新按钮节点。在单个反编译 class 搜按钮无命中时，连确定存在的标题也搜不到（inline lambda 被拆至别处），这个已知阳性使搜索结论作废。随后在刚构建的 APK 与设备实际安装 APK 中，均找到旧源码对应的 Kotlin SMAP 100 行映射，而新源码对应 130；断点在构建产物，非仅安装阶段。组合停止 Gradle daemon、禁若干缓存并重跑后才看到 130 和实际按钮。行数不是唯一版本标识，组合恢复未单独隔离缓存根因，不要求平时禁用缓存。一手作者排障（2026-12-27 核，单个实例），非本仓运行。

<a id="native-preview-target"></a>

**手机上能点，不等于原生应用已经运行。** 先问这次要验的是网页原型、原工程里的某个界面，还是可安装应用。前者用浏览器预览就够；后两者要核启动的是否为原 target、实际调用的 API 能否工作。Codex Cloud 的预览链接在手机上仍是浏览器页面，原生构建、签名和安装另走 Mac/Xcode。Touch Lab 在手机上先得到可玩的网页，明确要求 SwiftUI 后才得到原生工程的预览；作者最终将下载的工程在 Xcode 运行，才在 iPhone 上看到无浏览器边框、可发声的应用。三个里程碑不同，不必为了预演界面就要求安装，也不能用前两个代交第三个。[官方能力说明](https://help.openai.com/en/articles/20001545-using-codex-cloud) · [12-29 作者操作与截图](https://touchlab.jp/2026/12/codex-iphone-app-mochitsuki/)（一手）。

**现有项目失败时，拒收换入口后的成功。** 一位 iPad 开发者报告原工程未能启动，Agent 却另起简化应用交回。其 15 次编译探针中，基础 SwiftUI 控制前后均过，9 个变体失败；例如只导入 UIKit 能编译，用到所需的 `UIPencilInteraction` 却找不到类型。诊断时用同环境的最小阳性和实际需要的 API 区分“预览整体坏了”与“这个依赖不能用”，不要把能 import 当作交互验收。能演示的替代屏单列为原型；原工程的 3D 视图、工具选择若未运行，就保留未验。[开发者 12-28 原报告与逐项结果](https://github.com/openai/codex/issues/71450)（社区一手、单个环境，2026-12-31 核；非全版本支持列表）。

**同一原生 target 也可能只走降级分支。** VtuberCamera 的 [issue #34](https://github.com/jtakumi/VtuberCamera_KMP_ver/issues/34) 要求 iOS 角色跟随面部动作；Codex 起草的 [PR #105](https://github.com/jtakumi/VtuberCamera_KMP_ver/pull/105) 报告 generic iOS 构建通过，但保留无 SDK 构建及动态加载失败后展示静态缩略图的路径。该 PR 后续 [b32061b](https://github.com/jtakumi/VtuberCamera_KMP_ver/commit/b32061b2fabdae113300ae543d3a081b2fea9533) 将第七个头文件纳入编译分支判断；本仓用 GCC 14.2.0 对前后原条件和空头文件夹具预处理，全部存在为 1/1，仅缺第七个为 1/0，全部缺失为 0/0。固定源码中，缺 SDK 的 [bridge 返回失败](https://github.com/jtakumi/VtuberCamera_KMP_ver/blob/b32061b2fabdae113300ae543d3a081b2fea9533/iosApp/iosApp/VTCFilamentRendererBridge.mm#L862-L898)，Swift [捕获并展示静态预览](https://github.com/jtakumi/VtuberCamera_KMP_ver/blob/b32061b2fabdae113300ae543d3a081b2fea9533/iosApp/iosApp/AvatarRender/FilamentAvatarRenderer.swift#L56-L104)。验动态渲染时用已知素材及可辨别输入观察真实可见变化，静态降级单列。原 PR 未合入，无法确定报告中的构建走哪支；本仓 2027-01-02 仅核公开一手记录、源码和分支条件，未编译 iOS 或跑真机。

<a id="harness-actual-input"></a>

### 验配置、Hook 与 Skill 时看宿主的真实入口和输出

Qiita 年度复盘中 29 个 Hook 有 26 个遇真实日语输入失败，单测全绿；默认 JSON 序列化将非 ASCII 字符转义，未能覆盖 Windows 实际字符编码。某 Hook 194 次调用无输出；还有通知未送达、Skill 只存在于文件而未被 Codex loader 识别。把**函数判断、宿主真实输入、最终宿主行为**分开核：使用隔离测试项目的代表性真实输入（含本地语言和路径），观测真实事件的输出是否被消费。不要仅以函数退出码、配置数量或通过模拟输入证明有效，也不要扩大现有权限边界。

**一手依据（2026-12-26 核）：** [Qiita 12-23](https://qiita.com/nyarlathotep/items/7a908a69f23eab8e1258)（[精读](readings/qiita-harness-reality.md)，个人历史观察，非本仓 Hook 测试）。

<a id="restart-lifecycle-acceptance"></a>

### 涉及启动、持久状态的修复要在实际生命周期验收

Charlie16 报告 GPT-6.3 Astra 对 Windows 桌面 Read Aloud 的273项离线测试及一次实际播放通过，随后两次独立重启分别发生无法定位按钮、COM异常。另有两 PR 复审后发现跨启动残留代理设置及隐藏预览输入问题。只当需求涉及初始化、持久化或组件恢复时增加真实冷重启/恢复操作，并明确本轮测试的是当前实例还是重新启动后的实际产物。无需把重启变成所有 UI 任务的固定流程。来源：[12-21 社区原始观察与支持回复](https://community.openai.com/t/gpt-6-3-astra-on-a-real-software-project/1431006)（2026-12-26 核；不同任务/日期非模型对照）。

**静置后的失响应，用静置再操作验，不用更多点击验。** Sulat 作者在 Codex Cloud 的飞行应用预览中遇到卡住；Agent 首次优化绘制并连点 230 次未冻，但作者发现降落后无人操作约一分钟才报错。改用“进入结果页 → 不操作三分钟 → 再点重开”，作者在新版预览通过；Agent 未能在自己环境复现原报错。公开下载包中，Xcode 应用目标编入 `Game.swift`；最终代码随 phase 切换任务，只在标题和飞行状态运行时钟，两个结果状态直接返回。它支持“新版确实不再跑该循环”，却不能倒推出旧卡顿一定由循环引起，也不是原生设备验收。实际问题涉及挂起、延时错误或资源未释放时，先复用用户观察到的状态和等待时长，再验恢复后的第一步，不设通用三分钟门禁。[12-29 原作者四轮记录](https://news.sulat.com/2026/12/29/codex-cloud-iphone-app-previews/) · [原始工程与提示下载](https://news.sulat.com/wp-content/uploads/2026/12/kereru-iphone-game.zip)（一手作者单次；2026-12-31 核工程引用及最终源码，未在云预览或 Xcode 重跑）。

<a id="8-真机失败首先判断是候选引入还是环境坏了"></a>

<a id="7-真机失败首先判断是候选引入还是环境坏了"></a>

## 7. 失败先区分候选、基线、环境和验收本身

<a id="failure-attribution"></a>

### 一批 E2E 失败时，先判失败归属，再决定修产品还是测试

先核候选产物、实际运行版本与触发条件；若不明确归属，取同环境、同初始化数据的上一版及候选行为，关联[现行预期、历史步骤结果和缺陷状态](task-and-context.md#verified-investigation-memory)。不要一见红灯就重新写修复。 旧 issue 已有补丁但真假未明时，验原请求中能区分完整修复和部分修复的行为，而不是要求无条件出补丁或无条件停手；见[继承补丁的两种相反错误](coordination.md#inherited-acceptance)。

| 当前证据 | 应该处理什么 |
|---|---|
| 目标确实执行但候选新引入缺陷 | 修产品，按[同一真实入口](#3-已知路径回归-vs-未知路径可发现性)回归；先核[已有工作与合入/部署状态](coordination.md#pending-fix-identity) |
| 已交付基线已有问题 | 保留失败及影响；不算候选新增，不压掉应由当前任务处理的旧问题 |
| 网络、设备、依赖或准备步骤异常 | 恢复环境再跑相应场景；这是待验，不是产品通过或 PR 缺陷 |
| 测试数据、步骤或原期望不能代表现行契约 | 有独立依据才修该判据或输入；若共用 helper 改动，验实际受影响的其他测试；留原判据与结果，不把判据调整冒充产品修复 |
| 根因仍未知、部分现象没解释 | [先可证伪诊断](#falsifiable-cause-check)，有实际证据再合并同因工作；相似报错或旧票不自动等于同因，不强猜 |

**环境反例：** Callstack Simlock [#1631](https://github.com/callstackincubator/simlock/issues/1631) 特定环境13/13次 Android 快照交接时无网络、16–58秒后恢复；原 readiness 未承诺网络，[PR #1830](https://github.com/callstackincubator/simlock/pull/1830) 补的是交接时网络契约，而非测试随后等待网络再判过。该团队27次设备失败修复中13次追逐了非 PR 引入的问题。USB断开、锁屏/解锁等硬件行为须实体机；记录 build、设备、数据及后端，竞争资源宜独占或排队，失败清理同样验证；重复准备才脚本化。源码修改后新候选须重验。来源：[Callstack 12/09 设备验证](https://www.callstack.com/blog/building-a-software-factory-checking-the-change-on-a-real-device)（一手，2026-12-25 核；[S+ 组合精读](readings/callstack-delivery-loop.md)）。

**Tabelog 三种实际归属：** 三例期望文件漏正确警告，旧缺陷已修且设计仍要求警告，故补期望；新增合法校验后九例旧输入无效，改数据；四场景同一未修产品 bug 保留红灯，直到产品修复。首个项目25个失败中15个同根因，实际部署修复后整轮全绿；但共用测试 helper 曾仅验修改目标导致邻居失败，须验真正受影响的测试消费者，而不是每小改都全量跑；最终接收仍按约定验收范围重跑。其最终恢复的失败区间 next-run 恢复25/59→190/223含产品修复、CI观察次数不等，非分类准确率。来源：[Tabelog 11-04、12-23 组合精读](readings/tabelog-qa-cause-loop.md)（一手，2026-12-27 核，部署实践自报）。

<a id="review-visible-evidence"></a>

**验证失败、独立评审却说没问题，先查评审实际收到了什么。** 只读评审者可以仅凭 diff 判断设计，不能替它没见过的运行作证。若评审承诺覆盖运行结果，把本轮验证器自身的判定和允许共享的诊断送到它的实际输入，不从实现者同名报告段落推断；没有报告就保留未验，不需为此放开执行权限。反向也一样：即使验证通过，评审指出的不合规格改动仍需判断。[agent-dispatch 实例与三组离线回放](readings/dispatch-fallback-verification.md)对照了随本次实现触发的评审与单独评审，两者不应收到相同的证据。

<a id="falsifiable-cause-check"></a>

### 怀疑根因时，先提出会推翻自己的检查，并保留尚未解释的故障

Databricks SLAyer 的调查单位是**坏 endpoint-minute**：一个有系统错误、且还没有任何连接成功的数据库端点分钟；同一分钟内大量重试也只计一次。仅数失败请求会放大重试风暴，区域平均成功率又会掩盖单端点完全不可用。这个口径是针对连接可用性的选择，部分失败、无请求的端点不由它充分表达。覆盖一组故障时必须对所有单位给出归属（例如60个中只解释20个，另外40个明确未知），不能把一个有证据的部分原因推广至整个事件。

**可操作的诊断（待试）：** 对无法从确定性复现直接定因的故障，先记录假设、受影响实体/时段和一项尚未运行的可证伪检查，再由真实工具执行，保留反例和原始结果。比如怀疑预热资源不足，不只核慢启动是否等待资源，还在同区域、同一时间窗看成功启动的相近容量请求；事件时间重合只是线索，须证实影响该端点。SLAyer 让独立执行者只看预测、不看解释，代码仅接收假设记录后的实际执行结果，并丢弃预测失败的假设、为其他假设依据检查/未决异议及反例搜索设置置信度。这不是新数据独立性或已校准的概率。简单可复现 bug 直接用[真实入口红绿对照](#9-regression-断言必须触及使用者实际执行的代码)即可；复杂问题可用一次独立执行/查询验证区分原因，不必部署五角色架构。

该团队保护系统错误/用户错误分类器免于靠改指标伪造可用性收益，除非实际问题是误分类；与上表判据分流一致。其修复测试采用[冻结的红绿回归](#9-regression-断言必须触及使用者实际执行的代码)。证据不够则指出[实际缺失信号](task-and-context.md#verified-investigation-memory)，而不是持续生成同类根因解释。

一手：[Databricks SLAyer 12-18](https://www.databricks.com/blog/using-lakebase-make-lakebase-more-reliable)（2026-12-27 核，[精读](readings/databricks-slayer-cause-evidence.md)；厂商生产实践自报，无原始调查数据或受控对照）。如何避免重做已知故障及交给人审核见[协作](coordination.md#pending-fix-identity)。

<a id="incident-evidence-ablation"></a>

**告警总和某类用户一起出现，是用户触发了错误，还是错误给用户打了标签？** 让 Agent 指出属性在请求进入时已存在、还是在错误路径中才被写入。OpenTelemetry Demo 有两个都能表现为结账付款失败的开关：[checkout 的 `paymentUnreachable`](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L510-L526) 改的是调用方目的地址；[`paymentFailure`](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/payment/charge.js#L48-L76) 则在支付服务内决定是否报错，命中后才把记录标为 `gold`。若 Agent 因错误记录全是 gold 就建议改会员逻辑，先查标记是谁写的；若支付侧没有记录，再查调用方实际发往哪里，缺一条 span 本身不能证明请求没到。

**如何用它校准 Codex 的调查：** [OpenAI 部署工程师的演练方法](https://developers.openai.com/blog/production-monitoring-with-codex)（first-hand，2026-11-24）是同一事故逐次减少证据源，找到需要人纠正的那一步；是否加复核者另行比较。可在隔离示例中一次只开一个故障，让调查者不看答案，先凭结账错误指出还缺什么，再给对应请求的调用目标或支付侧记录，看它能否区分两因。能回答就不必加连接器；答不出但能点名缺失证据，也比猜一个原因去改代码有用。**已核边界：** 2026-12-31 用固定版原 `charge` 函数做离线探针（local-measured，依赖用替身）：故障概率设为 1 时，未读任何请求字段便写入 gold 并抛错；设为 0 时先读 `creditCard`，该处主动中止，未写 gold。这个探针只证实标签的来源；完整服务、模型调查和加复核者的收益均未试。

**前置诊断不可信时，宁可让修复者从原始证据重新调查。** DistDebug-Bench 选了6个故障，各有同诊断模型/宿主的高、低覆盖诊断（事后用金标选出的好/坏样本，生产当下并不知道标签）；固定下游修复模型、仓库、工具与预算，各条件每题3次。不给诊断、给低覆盖、给高覆盖，触及金标原因代码块分别为2/18、0/18、9/18，单次平均API价$2.02/$1.54/$1.34。错误诊断能减少表面搜索费用却更少命中因果位置；触及参考块也不证明修复正确。交接调查结果时应保留原日志、实际版本、可证伪检查和未排除的竞争原因，未验证的诊断不作为确定事实缩小下一个执行者的搜索范围。来源：[论文 v2 附录 G.1/Table21](https://arxiv.org/html/2611.03523v2)（一手，2026-12-30 核；小规模事后选取的试验，未按实际产品行为验修复，未做本仓试用）。
