# 维护、迁移、性能与兼容性

**改得更大不代表改得更好；先确定要保留的外部承诺和真实发布状态。** 当前主管理路径以真实旧版、现行规格、目标用户和消费者为裁判，而非代码形状或测试数量。

| 当前任务 | 最小足够证据 | 不要误判 |
|---|---|---|
| 修 bug / 重构 / 迁移 | 同一输入与状态比旧/新；[留意测试给出的成品输入和旧版本自身偏差](#coupled-port-oracle)；[非确定输出只生成一次、再回放](#live-oracle-boundary)，有意行为改动单列；跨文件改名核[真实调用者及动态绑定](#semantic-edit-consumer)。[旧契约](#1-旧系统是裁判不是待移植的代码模板)及[非目标变化](#nondefective-behavior-delta)；多仓重复编辑[按改法审、按仓验](#cross-repo-edit-acceptance)，交包时[验实际依赖入口](#migration-receiver-evidence) | 保留旧代码结构才叫兼容；只让新测试绿 |
| 新功能之后继续开发 | 用已交付的基线，[仍有效旧验收](#inherited-behavior)与当前目标分列，测试变化同时核[规格](#spec-scenario-drift) | 从干净老版重置隐藏累积失败；测试改对了就假定规格也对 |
| 删除代码 / 拆分组件 | 先分已失效、仍承诺、证据不足，查真实消费者、开关/回退、历史理由；仍承诺的旧调用直接验。[删与留](#2-删除代码先验证确实不再需要)、[拆分](#architecture-size-reasons) | 零引用、删多少行、分几个文件即质量 |
| 提速 / 优化开发反馈 | [同语义同负载同环境](#3-性能先证明计算正确再测真实工作负载)，流式界面另核[首个可用动作与下一次更新](#stream-interaction-cost)；CI 提速固定实际检查集合 | CI变快、指标局部下降但关键工作量或真实测试被削 |
| 发布、跨平台或数据迁移 | [阶段实际状态](#deploy-state-dependency)、[旧集成切换](#consumer-cutover)和[目标平台的差异](#port-evidence-reuse)分别验；[实际包](#5-稳定承诺需要按表面检查源码构建不是发布包检查)独立启动、安装及消费，[未覆盖入口](#unreached-release-consumer)另验 | 分支独立通过、dry-run、源码构建或最新包当旧包兼容；预期测试套件未实际收集 |

**证据口径：** 这是外部证据支持的待试选路，不是本仓已验证的默认。来源核读日期见正文；[证据等级与现行答案](README.md#证据怎么读)。

<a id="docs-canonical-route"></a>

### 文档去重：可以合并做法，别删掉读者的入口

同一方案可能服务从不同位置进入的读者。保留一处完整做法，在读者遇到问题的另一个入口留必要的风险提示和准确链接；如果已能到达，无须另加页面。Pants 维护者把分片覆盖率的一次性配置、每次运行要交接的文件、特定 CI 的示例分开。初稿和最终版测试页都有完整命令，最终分片页才真正连到这套做法。回收重复内容时，可比较改前改后**从原入口还能否找到并完成同一个任务**，不要只数删除或存活的页面。[原 PR 与核查](readings/dogbench-docs-reader-path.md)（一手，2026-12-31 核）。

## 1. 旧系统是裁判，不是待移植的代码模板

Shopify Storefront Renderer 从 Ruby 到 Rust 的迁移把旧实现转为可执行的跨语言 JSON 规格；离线反馈由约 40 分钟部署缩短到不到一秒。新增生产差异再转回本地 case。发布前报告超过 3.4 万通过规格、十亿级新旧线上比较，另有五千万以上只读镜像请求暴露负载和恢复方面的问题；回滚需要真实演练。

**怎样借：** 每次对照固定可调用的旧版本和状态；旧系统仍在迭代时，下次须核对新基线，不能冻结一次就当永久规格。从实际入口选代表性输入/边界条件（而非只看内部函数的当前写法）；两实现用同一输入对照可观察结果。只有事务副作用可安全隔离、只读数据获准时才用影子流量；一般项目用本地重放即可。需求确实有变化时单列变化的契约，不以不同旧行为一概判失败。连续发现新差异则补能重放的例子，而不是增加人工口头说明。

**一手依据：** [Shopify 原文](https://shopify.engineering/rust) · [完整精读](readings/shopify-renderer.md)。相关：[迁移和重构](../../decisions/migrations.md)、[规划与测试](../../decisions/planning-and-tests.md)。

<a id="live-oracle-boundary"></a>

**按承诺选比较边界，而不是把同一请求盲跑两遍。** 有随机或付费依赖时，把同一份合成或获准留存的返回流喂给两版，另比调用前真正发出的数据和调用后用户收到的事件；隔离写入和费用。Anthropic 移植测试时查到百余条断言被削弱；即使旧新提示一度字节一致，也曾是因为补丁把应从服务取得的说明写死，无法随真实来源更新。[一手原文、反例与可复用做法](readings/anthropic-api-migration-oracle.md)（2026-12-30 核）。输出应相同并不代表运行方式必须照搬：Shopify 从多 worker 改为一进程承载许多并发请求，原先每 worker 的固定错误次数已不能代表同等压力。旧新行为对照之外，按新服务实际并发和失败比例验保护动作；需要回滚的有状态服务，还要确认切回后用户能继续原会话。其只读镜像暴露断路器误开等问题，真正切回 Ruby 再切回 Rust 是另一次演练。两团队均非本仓受控实测。

<a id="coupled-port-oracle"></a>

**先问测试给的是原材料，还是上游已算好的成品。** NICAM 把旧版地表温度直接喂给新例程，单测通过；真实启动却漏掉了重建这份温度的步骤，直到耦合运行才看到辐射持续偏离。这时该用原始状态走一次新初始化直达消费者，不是继续增加成品样例。反过来，旧版自己在等义的一进程、两进程划分下也曾出现截然不同的海洋收支残差；修掉旧版进程交换后的同步遗漏，残差才回落。先用独立领域约束判断错在哪一边，而不是为贴合旧输出去放宽误差或复制缺陷。[NICAM 三种比较、源码片段与作者测量](readings/nicam-coupled-port.md)（团队一手，2027-01-02 核）。

<a id="target-platform-parity"></a>

**跨平台迁移以用户契约为准，不照搬源端局部优化。** Grok Build Android 将 iOS 的聊天预取照搬后，团队报告目标 Android 已有本地持久层，预取反让启动变慢；旧端的交互惯例也不总适合新端。明确给源端行为及目标端现有架构，允许经确认的目标端差异；优化用目标平台同语义工作负载比较简单基线。长迁移若必须允许未做完的部件先合入开发树，可借已有 issue/测试保留真实占位与需求一一对应的记录，发布时核必须交付路径及实际标记而非关闭数。该团队7,354稳定 ID、gap五态，CI核占位位置/记录一致、失效引用与开关差异，发布零占位且高中影响缺口阻断，低影响仍记录；不能据记录推完整功能验收，也不强制新规格系统。来源：[Grok 12-22 精读](readings/grok-android-parity-gap.md)（团队一手，2026-12-29核，代码/实际性能账本私有）；早期[Sora Android](https://openai.com/index/shipping-sora-for-android-with-codex/) 同样停止盲复制并以目标架构/源端语义结合（2025-12-12，GPT-5.1-Codex历史个案）。采用待试。

<a id="port-evidence-reuse"></a>

### 跨平台验证能复用到哪里？

**按会改变结果的属性选环境，而不是按机器数凑矩阵。** 一台机器能同时覆盖两个属性，不代表已经测了所有属性组合。记录实际修订、输入和属性；换修订时先看原检查能否看见这次变化。设备指令和导出符号相同，仍看不见主机端怎样调度、分配和传参；这些有变，就在真正受影响的平台重验，不把“复用旧结果”记成“跑过新版”。

先别把单平台红灯当作豁免理由。AMD 给棋力引擎 lc0 做移植时，Windows 独有的数值偏差曾被归给数学库；拆开中间结果才发现计算本身正确，是权重上传和第一次计算争用缓冲区。上游 PR 后续实测者只撤销修复就从 222/222 通过变成 0/222；取消的是豁免建议，不是这项验收。来源：[上游 PR 与回退对照](https://github.com/LeelaChessZero/lc0/pull/2454) · [AMD 精读、平台属性及本仓离线核验](readings/amd-moat-evidence-reuse.md)（团队与社区一手，2027-01-01 核）。

<a id="deploy-state-dependency"></a>

### 代码能并行开发，发布却要按真实状态切换

Dave Barnwell 的风速数据迁移拆成扩展、切换、收缩三个 PR。Codex 发现收缩版本删掉了回填脚本，而发布步骤还要求调用它核查迁移完成；此前评审也发现未知值误作零、混用两种单位比较的问题。

**可试的验收：** 分别核对各阶段需要的真实数据状态、运行版本与之后仍要使用的操作入口。兼容契约一旦稳定，后续代码可以提前开发；真实数据未迁完或旧消费者未退出，则不得提前切换发布。取未知、零和普通非零三个输入经过转换与用户可见汇总，核意义和单位，最后检查发布说明在对应版本上仍可执行。仅代码依赖满足，不代表实际迁移完成。

**社区一手依据：** [Barnwell 维护复盘，12-17 修订](https://www.d4b.dev/blog/2026-08-28-i-trusted-ai-agents-after-i-stopped-trusting-their-first-draft/)（2026-12-26 核；[精读](readings/d4b-migration-review.md)）。作者报告具体 PR，但未提供可直接核验的公开 PR 链接，非本仓对照。

<a id="consumer-cutover"></a>

**协议兼容，不等于依赖旧服务的工作都已迁完。** 让 Agent 改后端时，除了“已有客户端能连接”，还要说清哪个下游能用新结果。OpenAI 迁移单仓时，先让 Pando 向旧服务代理读写、合并重复请求，再按工作负载切换；Codex Skill 帮开发者迁现有 checkout，而依赖旧 API、webhook 和仓库下载的数百个集成需要另迁。可试的做法不是为每个项目加代理层，而是在退旧前，从一个已切换的真实入口发出变更，再到仍须支持的下游核对它实际收到的修订或数据。

**一个会让写端和读端给出不同答案的例子：** 写者为了不覆盖别人的工作，需要知道分支当前指向哪个提交；却不能因此假设下一位读者也拥有那个分支的旧历史。Pando 的 Git 客户端把“用于检查的旧分支位置”与“打包可省略的公共历史”分开：已有主干的读者无须先拿旧分支包。给 Agent 的验收应保留两个条件：旧位置不对要拒绝；位置对时写入成功，只持有约定基线的接收端也能还原结果。

**本地核验：** 从固定源码以 `NO_RUST` 构建同一客户端，把同一提交推入两个本地裸仓库。普通协商和显式声明共有历史（`explicit-haves`）都拒绝过期的分支位置、接受正确位置。把各自新生成的包单独交给仅含主干历史的新接收仓库，前者缺一个分支祖先提交，后者通过 `git fsck --full` 并能导出完整目标文件。前者并非 Git 推送故障：普通推送只需让原接收仓库完整，跨读者重用包才多了这个约束。

来源：[OpenAI 工程复盘](https://openai.com/index/scaling-git-at-openai/)（团队一手，2026-11-02）与[公开 Git 客户端回归](https://github.com/openai/git/blob/2b7bc8378a9ff5489ef7163a390fb32175551083/t/t5410-receive-pack.sh#L100-L159)（2027-01-02 核；未运行 Pando 服务或复测线上速度）。

<a id="nondefective-behavior-delta"></a>

### 不属于缺陷的行为变化，也可能不属于本次 PR

Henry 的实际维护在缺陷审查之外沿共享路径查调用者，列出主需求之外真实入口、输入条件、新旧结果，由有权决定的人确认范围。两处实现均正确也可能无意扩大另一页面的业务语义；已有行为差分能证明这一点时，不额外争论是否算 bug。PR 分割若只为阅读次序，保留一个 PR 分 commit 即可；若确需不同合入/发布时点，则单列依赖顺序与真实接收条件，不让堆叠分支反向决定产品发布。来源：[Henry 12-17](readings/henry-scope-and-evidence.md)（一手，2026-12-27 核，未对照）。

**开放需求允许选择实现，不等于许可改变原消费者的默认行为（待试）。** 给现有 CLI 增加查找能力时，先确认旧调用的顺序、输出结构、退出码及其他实际依赖是否要保留；仅让使用新选项的调用进入新路径。若默认行为本来就是目标，则单列有意变化、消费者影响和验收。先用同一代表性输入记录旧调用结果，再验目标新入口以及不使用新功能的旧入口。只保护真正承诺的语义，不冻结整屏装饰或所有内部细节。

AfterSWE 的 `basic-memory project list` 案例中，40/40 份候选均通过项目测试且改变无参数调用的行为；其中一次同时加过滤、JSON、排序和汇总。发布的 [1.0.0 参考补丁](https://github.com/Scalable-Worlds/afterswe/blob/4a65468d88a65c0fa546f54521deed2958e6be9a/tasks/basic-memory-list/solution/change.patch) 自身也将默认顺序改成按名称排序，只能证明一种设计选择，并未保护旧顺序。[实际 probe](https://github.com/Scalable-Worlds/afterswe/blob/4a65468d88a65c0fa546f54521deed2958e6be9a/tasks/basic-memory-list/tests/m/task/probes/probe.py) 用真实 CLI 入口、模拟 API 和无序十项目数据，能暴露这处行为差，但不是线上消费者验证。不假定原需求真的禁止排序，也不把多选项自动判过度工程。连续四次开放请求的研究即使全部256步测试通过，Haiku 5.5 与 GPT-6.1 Terra 仍平均分别每链新增4.7／5.7项接口（含之后移除项）；应从实际上一版检查新增长期承诺，而非每次只审本次 diff。来源：[AfterSWE §§2–3、附录 C](https://arxiv.org/html/2612.41689v1)（一手，2026-12-29 核；本仓静态核读，未重跑；[评分、对照与适用边界](models-and-evals.md#interface-surface-eval)）。

<a id="shared-finish-warning"></a>

**移动收尾检查，先分清「一个输入结束」和「整次操作结束」。** 让 Agent 从各输入入口追到原来的收尾位置：同一目标正常达到、同一目标因另一条件提前结束，用户分别应看到什么？多文件连续读取时，第一个文件结束还不能判整个请求未达目标。验最终输出中哪些警告该有、哪些不该有，不要求照抄原补丁的辅助函数。

- **一手：** [GoodCodeBench v7，MariaDB 案例](https://arxiv.org/html/2612.07307v7)报告三份 Agent 补丁把警告挪到本地文件 EOF，研究环境的测试通过，却漏了远程流和提前结束。[上游最终实现](https://github.com/MariaDB/server/blob/dbc966a15efd3feceb441e9df7b6cffe337fe90f/client/mysqlbinlog.cc#L3699-L3727)是在处理整组输入的循环之后调用过滤器的 `verify_final_state()`；[上游期望输出](https://github.com/MariaDB/server/blob/dbc966a15efd3feceb441e9df7b6cffe337fe90f/mysql-test/suite/binlog/r/binlog_mysqlbinlog_warn_stop_gtid.result)同时列出本地／远程、单文件／跨文件。研究用的待改版本不是最终合入的测试或实现。
- **本仓实跑（local-measured，2027-01-01）：** Debian 的 `mariadb-binlog` 11.8.9 读取同一份[公开事务日志](https://github.com/MariaDB/server/blob/dbc966a15efd3feceb441e9df7b6cffe337fe90f/mysql-test/std_data/rpl/master-bin-seq_10.3.36.000001)，`--no-defaults --stop-position=0-1-102` 正常达到目标，stderr 为空；仅加 `--stop-datetime="2023-04-17 00:00:00"`（UTC），提前结束，stderr 警告未到 0-1-102。不加时间限制而改为两个不可达目标 `0-1-103,9-1-1`，两条警告分别点名对应目标。三次均退出 0；只断言退出码，三种结果就没有区别。仅实跑本地 CLI，未运行远程数据库或论文章节中的模型补丁。

<a id="semantic-edit-consumer"></a>

### 符号编辑成功之后，核实际调用者与本版结果

原生已有符号能力就先用它；**重命名跨文件时，核实际 diff 是否覆盖已知的未打开调用者，以及保存后当前树的相关类型检查。** 若静态检查已足够，就不再增加 Reviewer；只有反射、序列化、模板等动态绑定可能受影响时，才跑该真实消费者的现有测试。

- **漏调用者：** Serena 2.1.0 在实际 TypeScript backend 首次 rename 只改定义，构建失败。作者的[固定复现](https://github.com/JH8459/serena-ts-rename-repro/blob/fcec4c654f279e4a94fb7159a9e133b20daee38b/README.md)（macOS arm64、typescript-language-server 5.1.3、TS 5.9.3）有定义＋12调用者：冷启动1/13、开一个调用者2/13、等15秒仍1/13、先查引用或打开全部调用者13/13；冷启动后类型检查12错误。[40911d1](https://github.com/oraios/serena/commit/40911d1ae0c94c23cdf0b45a9556dd4e8790e79b) 让 rename 沿用跨文件引用准备/等待，新增单测核 dummy 调用顺序；修复后13/13为作者实跑。截至核实时[最新稳定版](https://github.com/oraios/serena/releases/latest)仍v2.1.0，不含该修复；不能把一次先查引用当所有语言的保证。
- **诊断版本不符：** [agent-lsp #84](https://github.com/blackwell-systems/agent-lsp/pull/84) 曾在重新打开文件后将旧版本诊断当作当前无错误。[v0.24.6 回归测试](https://github.com/blackwell-systems/agent-lsp/blob/v0.24.6/internal/tools/diagnostics_freshness_test.go#L15-L74) 用模拟服务重开同一小文件（非真实编辑），旧版通知在三种输出模式均须标未确认，当前错误须被报告，未变且已核实的静默缓存仍可用。无新通知不一定过期，当前版本或分析范围存疑时用现有相关类型检查验证实际保存树。
- **静态全绿仍可能破坏动态契约：** [gopls 官方 rename 文档](https://github.com/golang/tools/blob/505531a880e04a94d70ff66774a4ddb40834e8db/gopls/doc/features/transformation.md#rename) 指出，具体类型方法改名经过 any 再做接口断言，仍可编译却运行失败；反射、JSON 与模板也有风险。核真正依赖该名称的动态消费者，不为每次重命名新建测试框架。

**跨仓不是在第一个找到的包修好就结束。** MUI 的 WideSWE 题实际同时明确 TextField 与 Field.Control 的 SSR autofocus 目标，作者对照所选原生会话只修 base-ui 且4,865测试过，隐藏目标仅1/4过；图辅助会话修两仓4/4，整题2/10 vs12/12。已给线索仍可能漏覆盖，不一定需要更复杂的检索器；先查任务涉及的各实际仓库/包、生产消费依赖和并行实现，回归每个承诺的入口。真实[两仓冻结验收](https://github.com/ZJU-ACES-ISE/WideSWE/tree/1ed82442bfde7d7ca25d3fab69e074d318c2b783/cases/mui/mui_base_ui_material_ui_87e16da977ce)还保留没有 autoFocus 时不应误同步的护栏，不能只验启用路径。[联合精读](readings/symbol-navigation-and-cross-repo-scope.md)区分报告数字与实际公开上游测试、工具成本。

来源2026-12-28核：前两为社区一手复现/固定变更和测试，第三为官方说明，MUI 为厂商报告与固定公开夹具静态核读；本仓未复跑。工具选择仍走[原生优先](../../decisions/skills-and-plugins.md#符号编辑与完整流程只为实际增量留下它们)。

**插件也可能是仓外的运行时调用者。** pytest 的测试断言全过，不代表下游 xdist 实际把要求同组的用例放到同一 worker；核插件是否被当前运行加载，再观察真正的分组结果，而不只是测试条目变绿。[固定版本的本仓实测、关闭自动发现的反证与复验入口](../../03-context-engineering.md#external-consumer-runtime)（local-measured，2026-12-31）。

<a id="inherited-behavior"></a>

### 连续开发：新功能通过时，旧承诺也应继续通过

SWE-Maintain 用 50 个真实 Python 仓库的 100 组连续三事件，固定同一后续任务、模型及环境，比从原开发者代码开始与从 Agent 自己的前次产物开始（新会话、只继承仓库）。1,996 配对中，后一组仅当期测试成功率低 5.6pp；同时要求先前测试通过，差距变为 −14.0pp。此前测试失败的起点很少在后续自行恢复；已通过早先测试且当前题未被提前解决的子组差异 +2.7pp（95% 区间 −0.5 至 +6.1）。子组经先前结果筛选，不能解释为修测试会因果提升这么多。

**怎样借（未试）：** 以实际上一版交付继续，区分开工时已失败的行为和这次引入的回归。新目标和仍有效的旧承诺分列；若这次已在同一产物上实际运行对应旧用例且通过，就复用这份结果。只见新用例全绿、旧用例未运行时，才补旧检查。有意废弃的行为换成当前验收，不强留旧断言。

**一个可核的反例：** 本仓用 [ChainSWE 固定版观察器](https://github.com/C-lister/SWE-Edit/blob/cdf49074401c801606e2203d5b1a96823643e1e9/evaluation/chainswe/test_reporter.py)与其[覆盖判断](https://github.com/C-lister/SWE-Edit/blob/cdf49074401c801606e2203d5b1a96823643e1e9/evaluation/chainswe/evaluate.py#L493-L515)跑了两个合成 pytest 用例：原有调用先通过；加入新调用、故意破坏原有调用后，单跑新用例退出 0，但记录里没有旧用例，补跑旧用例确实失败。修好后合跑，两条实际通过，可免重跑。这里核的是测试身份与结果，不是模型效果；若测试本身已改到不再表达旧承诺，同名通过也不能复用。

**一手研究：** [SWE-Maintain §2.5、§4.1–4.2、§6](https://arxiv.org/html/2610.14768v1)（10-10，2026-12-26 核；GPT-5.6 Luna、DeepSeek V4 Flash，非当前强模型）。此前[历史筛选](../../collaboration/archive/completed-through-2026-10-16.txt)未能获得可定位完整运行轨迹；本段只提炼研究设计与条件证据，不把它写成已复现或修复干预结论。

<a id="spec-scenario-drift"></a>

### 代码和测试一起改变时，另核长期有效的规格

OpenSpec 257公开仓库研究只筛后来有断言编辑的配对；Python/TS 标出228/2258测试矛盾，抽样60/98确认；截止仍可跑原测试的981场景中标76、抽样25/45确认。逐提交标记47中45同时改代码与测试却未改场景；能追踪的212配对中148到截止未变。真实 [Grid 代码/测试](https://github.com/epam/ai-dial-admin-frontend/commit/fb9b7457cea67562c811dd66bea079663fa09402) 移除 ID 列，后续 [固定规格](https://github.com/epam/ai-dial-admin-frontend/blob/2cdc51962f7a908f165dc418d0d9096d7c0ac0cc/openspec/specs/deployment-export/spec.md?plain=1) 仍要求该列。不能只以全绿或文件改过判规格与现状一致。研究既非全仓矛盾率，也不判原规格正确。

**待试：** 给真正会长期复用的场景留下现有可执行验收指针；当测试断言变更时查人决定的现行行为是否改变。已有 OpenSpec 沿用当前/差量/归档，已有效的 issue/测试无需另起系统；有意改变才同步修改场景，不自动让规格跟着新测试走。下一次实际接手是否正确重用，才检验文档价值。来源：[Spec Decay 12-24](https://arxiv.org/html/2612.40537v1)（作者一手研究、实际示例静态核读，2026-12-26 核；[组合精读](readings/sdd-cost-and-spec-decay.md)）。

<a id="reviewable-migration"></a>

### 每个新 PR 都要重新猜业务规则时，先改变评审对象

Asana 的管理台旧列表和弹窗分开计算同一设置是否可用；客户降级后仍可恢复默认值，不能用简单的允许/拒绝代替。转换成统一的控制项后，两处都读取同一规则，评审者核用户角色、产品状态、可选动作，而不是重建分散条件。**待试：** 找一个两个入口会得出不同结论的真实状态，让业务所有者先确定期望；如果评审同样的例外反复耗时，再把规则集中并用具名场景检查。共享规则只保证入口一致，不能证明其中的产品决定正确。来源：[图示、迁移结果与反例](readings/asana-migration-reviewability.md)（作者一手，2026-12-31 核）。

<a id="cross-repo-edit-acceptance"></a>

**多仓迁移把相同改法合在一起审，但按仓判能否交付。** 先看实际替换和检查结果是否相同，再将相关改法放在同一需求下读；有不同调用前提、控制流或所有权的实例，即便补丁同形也单看。每个目标保留当前修订上的关键检查，缺结果单列。两仓各两项检查，同样通过 2/4 项，可以是一仓全过，也可以两仓都不能交付。微软 350 个适配仓的案例中，四千余处编辑可归为 11 组，却有 65 仓首轮未同时通过构建与语料回归。分组省的是重复阅读，不免除逐仓验证；没有重复改法时不引入这层流程。[Compose 案例、漏检与实际面板核查](readings/compose-migration-review.md)（一手及本地展示函数核查，2026-12-31；做法待试）。


<a id="migration-receiver-evidence"></a>

**迁移包交给下游前，找第一个会因依赖选错而失败的实际调用。** 帮助命令不加载某个插件时，旧新帮助输出相同也证明不了插件保住了。若这项能力确属交付，先在隔离环境安装，再从原入口执行一条有可判结果的输入；不承诺的可选依赖不因此变为必装。源码里见到而运行未见的导入可能只在某配置下生效；仅运行时出现的模块既可能是传递依赖，也可能是用户点名的插件。按目标入口核提供方和版本，不照抄整个旧环境。

Bloomberg 的真实迁移中，C++ 交付前能编译并跑项目单测；Python 能打包、对齐帮助输出，接收团队仍须验证实际依赖。看采用也应沿真实结果：51 个原 PR 被拒的 Python 仓里，34 个后来完成迁移，论文进一步确认 14 个后续 PR 复用了大部分改动。分清直接合入、可证实复用与仅完成同一目标。[一手原文、两类迁移及真实 Pygments 插件反例](readings/bloomberg-migration-handoff.md)（2027-01-01 核；企业案例非同题对照）。

## 2. 删除代码先验证“确实不再需要”

OpenAI 的旧代码清理除静态引用还核发布开关、生产指标及历史原因，保留紧急备用方案。该团队报告 GPT-6 维护提议发起后合入超过 1,400 PR；大型删除量本身不能替代实际功能与风险检查。Claire 的结果也不是从净删行数验收，而是合并重复评分规则、保持相关测试和真实功能。

**按失效原因决定删与留（待试）：** 已不支持的版本分支，用项目声明的最低版本证明；宣布退役的接口，核实际生效的版本或日期；疑似内部死代码，查调用者之外还查注册表、动态发现、发布开关、回退路径。未定移除时间的 deprecated 公共接口仍按现有契约验证，不能仅凭标签或仓内零引用删除。对于跨文件的同类清理，沿同一个失效条件查同类路径；将真正有证据的额外清理与本次必删项区分，不为增删行数或一次完成所有目录而扩范围。删除一批后验仍受支持的输入与真实消费者，无法核外部依赖则明示缺口；真实用户数据或生产权限不因清理而开放。

RepoDiet 的 [164 个 Python 仓库清理任务研究](https://arxiv.org/html/2612.39207v1)（128 仓库、820 首轮补丁）中，466 删齐标定的必删单元，其中 412 通过 gate，336 还被标为多删（**不是** 336 个已证实回归）。尤其 13 个 OVOS 补丁 gate 全绿却都破坏显式传旧 keyword 的公共调用：普通分数解析仍返回 0.5，传入旧 `short_scale=True` 才失败。研究将未公告移除期限的 deprecated 参数列为可删；[真实官方文档](https://openvoiceos.github.io/beta-technical-manual/number-parser/#check-for-fractional-numbers) 仍保留该参数，[固定源码](https://github.com/OpenVoiceOS/ovos-number-parser/blob/8cbb0b2d718e31bad95fec010dd8029e89f08647/ovos_number_parser/__init__.py#L1117-L1123) 仍向下转发。清理目标本身也需核真实支持边界。相反，同类规则允许的额外删除也可能合理，不能单凭与历史 PR 不同判错。

**证据边界：** [RepoDiet 精读](readings/repodiet-selective-deletion.md)（一手研究及官方文档/固定源码，2026-12-27 核，未复跑补丁）。仅 30 个多删标记被抽评，其中 4 个来自上述 336 补丁，无法推其总体错误率；研究是已知清理机会的 Python 样本、不同 native harness，不能替当前模型作排名。

**合并重复实现时，先问两个调用者的取值范围是否相同。** Dora 的磁盘日志上限和内存 buffer 都解析「8GB」，但前者不受本机指针宽度限制。共用返回 `usize` 的解析器后，≥4 GiB 在 32 位被拒、在 64 位仍能通过。修复共用语法解析到 `u64`，只在表示内存大小的类型边界检查能否转成 `usize`。新回归用例在未修的 64 位主机也绿；PR 报告 i686 仅 `cargo check`，没有 32 位 linker 运行该测试。评审去重时要验共同语法和各自的业务边界，不能把交叉编译记为目标运行通过。[原问题](https://github.com/dora-rs/dora/issues/3604)与[修复及验证范围](https://github.com/dora-rs/dora/pull/3609)（开源一手，2026-12-30 核；未本仓复跑）。

**一手依据：** [OpenAI 软件维护复盘](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)（[精读](readings/openai-maintenance.md)），[Claire](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)。相关：[产品改进](../../decisions/product-improvement.md)、[验证](../../decisions/verification.md)。

<a id="architecture-size-reasons"></a>

### 大组件长期增长时保留真实边界理由，不把行数当质量

Rounda 一个主要页面随新增功能两个月膨胀逾十倍；作者把尺寸异常作为审结构的触发点，区分有理由一起维护与已决定待拆的组件，后者不再承担新职责；实际缩小后收回无用的上限余量。借鉴（待试）：维护真正已需的共用约束、为何分/不分和何时重审，优先用已有代码旁约定与检查；不要强行拆分导致调用者多读、引入空抽象，也不将作者的尺寸数值设为统一门禁。一手：[Rounda 11-29](readings/rounda-route-before-process.md)（2026-12-26 核，个案）。

Loom 团队12-28报告曾收到约50,000行探索性 PR；另一个 speaker notes 功能带入大量新代码及外部库，约30天后仍需拆分才得以合入。生成时间缩短无法抵消接收者理解、依赖决策与分支漂移成本。**先把探索版与生产候选分开，按真实可接收行为与既有抽象拆交付**，不是按行数机械切份。想保留原型时先看哪些部分依赖尚未批准、哪些是已有功能的重复实现。未披露实际 PR 或对照，不设统一 PR 大小上限。来源：[Loom 一手采访精读](readings/loom-live-design-feedback.md#reviewable-production)（2026-12-30 核）。

<a id="architecture-rule-boundary"></a>

### 结构契约只约束可观测边界，别用绿灯代替架构质量

同一 GPT-6.2 Astra/high、Hono 第二票的 ArchUnitTS 固定真实配对：两组上一票静态分析均无违例，未给结构规则的 A 组让 rate-limiter 直接导入另一个 middleware 的 matcher，同一边同时违反 V4（middleware 独立）与 H3（只经公共入口）；T 组把共享代码移到 helper/conninfo，V4 消失，但两个 middleware 仍直达 helper 内部、产生两条未编码的 H3。两者隐藏行为测试都38/38（新25、旧13）；两套静态分析结果一致。**待试：** 已批准且重要的层间方向、模块独立和公开入口分别确定，不把其中一条检查过当全架构正确；需要时补测试触达实际边及受影响消费者，运行时耦合另验。先核规则是否符合现状或是经决定的迁移目标（[架构意图](task-and-context.md#architecture-intent-vs-reality)），不照搬研究的 Hono 规则。

规则本身失败要分三种：实际违例修实现；真实需求已批准改变依赖（研究 FW-104），按新契约同时修规则；实际宿主产生无关目录被扫描（研究 sweep 的隐藏空目录在工作树中有、提交后无），核扫描输入与洁净树，再修检测器，保留原失败/成本。修规则不是自动绕过；不得借测量错误削弱尚有效的边界。

来源：[同题 A 分析](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__A__astra-6.2-high__r2/t2/eval/arch.json)、[T 分析](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__T__astra-6.2-high__r2/t2/eval/arch.json)、[实验日志与详细精读](readings/archunit-prose-vs-executable.md)（一手研究，2026-12-28 固定 diff、原结果静态核验，未重跑）。[全四臂结果](models-and-evals.md#architecture-rule-factorial)。

<a id="ratchet-existing-defects"></a>

### 启用新检查时，历史债务基线不等于已确认可接受

旧项目一次开启严格类型或 lint，若确有大量普通旧告警，可在不降低现行必要门禁的前提下比较逐步收紧方案。**先把与真实错误有关的告警挑出来修；只有明确暂缓的存量问题才允许进窄基线（待试）。** 计数式基线若只约束每文件每错误码数量，旧错误消失可抵销同组新错误。修改已豁免的文件时，用同版本、同配置看旧树和候选的未过滤诊断，区分真正解决、新引入与位置移动，再核实际消费者；原 CI/门禁照跑，不把诊断视图当放宽验收。

Caparas 公布的 Actual Budget Claude 候选补丁中四个 strict-baseline JSON 静态求和为3,488；其中实际后来修正的 API 缺 await、CAMT 缺金额两处所属文件和错误码在基线内。上游真实 [API 修复](https://github.com/actualbudget/actual/commit/6aa9dba614c8ea1799b926acfddd2245189e49b7)同时断言真实删除完成、双侧转账状态以及异常传播；[CAMT 修复](https://github.com/actualbudget/actual/commit/5be73c400d6d9ee8df6734abfdb07aa0b6057e0d)在缺明细金额时保整笔、全有才分拆，保留合法导入行为。类型报警提供定位，不决定上述业务结果。[精读含基线真实实现和实验边界](readings/past-bugs-guardrail-increment.md)（2026-12-29一手包/源码静态核读及计数复算，不宣称执行或通用门禁策略有效）。

**本仓实测：计数相同仍会藏掉新问题。** [ESLint #21226](https://github.com/eslint/eslint/issues/21226) 报告 v10.9.1 的同文件、同规则交换；在云端临时合成夹具用 npm 官方 ESLint 10.17.0、Node 24.24.0 重现。在 `eslint.config.js` 启用 `no-unused-vars: "error"`（规则名加引号），一个文件有两个未用变量 alpha、beta，用 `eslint app.js --suppress-rule no-unused-vars` 建 count=2；修掉 alpha、引入 gamma，普通检查和 `--prune-suppressions` 均退出0、基线文件字节不变。增加至3个则全部3个报告、退出1；减少至1个则 prune 退出0、基线缩至1。对交换候选，读取 `eslint app.js --format json` 的 `messages` 与 `suppressedMessages` 能看到 beta、gamma；另指定独立内容为 `{}` 的诊断用 suppression 文件（`--suppressions-location <诊断文件>`），两条都进入普通诊断、退出1，原豁免文件不变。对项目仅用同版本真实配置核差异，不需要重建豁免。

**依据（2026-12-29核）：** [官方 Bulk Suppressions](https://eslint.org/docs/latest/use/suppressions)、[v10.17.0 匹配代码](https://github.com/eslint/eslint/blob/v10.17.0/lib/services/suppressions-service.js#L151-L207)、[severity=2 计数](https://github.com/eslint/eslint/blob/v10.17.0/lib/services/suppressions-service.js#L277-L286)。这是合成 lint 文件的完整 CLI 实跑，证实计数机制的同类盲点；Actual Budget 原 ratchet 未重跑，未证明其真实项目出现同组抵销。不因提示误报增加任何豁免。

## 3. 性能：先证明计算正确，再测真实工作负载

**先审测量入口，而不只验答案正确。** Quixote 12-16 声称领先 DuckDB 的倍率已由作者于 12-28 撤回：末端正确且计时可重复，脚本却触发 DuckDB 两次规划；减少为一次从约30.2s到24.2s，开启 metadata cache 到18.6s、改 V2 文件到13.7s，后两步分别改变条件。原比测还只有 Quixote 得到主键信息。不要只固定 SQL/硬件，要核实际规划次数与各方信息；优先让熟悉另一方实现的维护者校对测量方法。新进程但页缓存已热与同进程反复执行分栏，ClickHouse Q9 甚至由首轮7.5s变为93.4s、88.0s。其后续 26.12 补测仍偶发慢会话，未记录计划的样本根因未知。Quixote 自身也遇到 JIT 编译代价和缓冲区复用降低分配却拖慢吞吐，不能当局部代理指标必然代表产品效果。

**先校准测量器，再据热点改产品。** Android 兼容层 Aether 作者用 Codex 与 Claude 等重构时，发现自家的历史 profiler 错归函数。其12-28离线分析在106份历史采样中发现，折叠堆栈权重和全部超过原线程树总数（1.75–11.76倍，中位6.83）。对比独立按字符位置重建树的裁判：只修已识别行的深度即可在106份里让总和全部正确，但只有41份保留了所有正确叶位置；仍漏掉大量叶子。本仓另以固定解析函数做窄复现：合成线程树根权重10、两子叶6与4，独立运行解析函数（名称解析和分类用替身），结果总数10而折叠列表求和20，父节点被误当成第三个叶。校准应同时验原始样本总量守恒、实际叶/调用身份、缺测与丢失数据，不能把总数能对上当归因已经正确。固定原始源还可见报告的冷/暖分组缺数据时会退回全集，因此应该标缺测而不是替换分母。不要据未经校准的排行榜指挥 Agent 批量优化。来源：[实际维护者自述](https://www.reddit.com/r/codex/comments/1ywu6is/instead_of_asking_codex_to_write_more_code_im/)、[106份诊断](https://github.com/DIMAAGR/Aether/blob/9be7b0c4d476e0801975b389b677db8bd3094ef6/docs/research/reconstrucao/coleta.md)、[采样解析器](https://github.com/DIMAAGR/Aether/blob/9be7b0c4d476e0801975b389b677db8bd3094ef6/tools/profile/collect.py#L340-L406)、[报告冷热选择](https://github.com/DIMAAGR/Aether/blob/9be7b0c4d476e0801975b389b677db8bd3094ef6/tools/profile/zephyr_z00.py#L539-L543)（社区一手、固定源码与合成输入窄实测，2026-12-30 核；历史原始样本未公开，未复跑真实 profiler 或重构，整体收益未知）。

本仓使用时先确定产品真正的负载。例如数据库固定 SQL、数据分布、缓存冷热和工作机，界面固定同机、同视口和真实动作。两版本先对外部参照获得同样正确结果，再记录墙钟时间、峰值资源和必要的分布。不能为了优化让原竞态消失的失败路径或工作量消失；更改任务语义应另作比较。CI 提速也要核保留的测试集合，OpenAI 曾将一个 63 项测试套件由 592.6 秒减至 29.8 秒而保留所有 63 项，这种可检查的等价性比绿灯时间缩短更有意义。

**一手依据：** [Quixote 12-28 更正、固定比测与反例](readings/quixote.md)（2026-12-30 核，未复跑） · [OpenAI CI 维护](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)。相关：[真实评测](models-and-evals.md)、[成本与工时](../../02-models-and-cost.md)。

<a id="stream-interaction-cost"></a>

### 流式界面：第一屏出来，不等于已经能用

让 Agent 优化流式结果时，先选一个读者真要做的动作，把「内容可见」「控件能用」「整段完成」分开。对需要边看边操作的界面，在流未结束时改一个控件，再送下一段内容：用户刚选的值应保留，模型确实修订的文字则要更新。两者缺一都可能造成“看起来很稳，实际不对”。只交付完成态文件时，不必测中途交互。

OpenAI 做 Intelligent UI 时，整段 HTML 可以做一次性小应用，但控制逻辑若在末尾才生成，先画出的控件只能看。团队让模型在控件之前给出最小交互逻辑，由组件提供默认布局，减少用户看得到的单次生成中必须写对的细节；需要专用能力时仍可使用 HTML。新链路初次压测，打开后所有受测负载的服务器 CPU 都超过原来的两倍。工程师让 Codex 并行剖析不同环节，几天内纳入数十处优化，上线时报告的是**新增** CPU 开销降至低个位数百分比；没有逐负载的前后原表、模型档位或串行对照，不能换算为 Agent 提速率。[团队一手复盘，2026-12-18](https://openai.com/index/how-we-built-intelligent-ui/)。

**一个能区分“保留状态”和“内容没刷”的反例。** Vercel Streamdown 是独立的开源 Markdown 渲染器，并非 ChatGPT 的实现。旧版把源文本位置当作渲染结果的等价条件，等长替换会留住旧字。本仓以真实 npm 包 2.5.0 / 2.6.0 在同一 React 19.3.1、jsdom 27.3.0 下更新组件：先点击自定义标题按钮把 0 变 1，再将相邻段落 `Revenue grew` 改为等长的 `Booking grew`，最后追加一段。两版都保留同一个按钮节点、数值 1，也都出现新增段落；只有 2.6.0 显示了修订文字。接收 Agent 的缓存优化时，用一个应保留的交互和一个应改变的输出判定，不用重绘次数代替正确性。[固定版比较器及理由](https://github.com/vercel/streamdown/blob/8a2ac221a878a0fc5839f2035c1e16575cfa3440/packages/streamdown/lib/components.tsx#L65-L110) · [上游正反回归](https://github.com/vercel/streamdown/blob/8a2ac221a878a0fc5839f2035c1e16575cfa3440/packages/streamdown/__tests__/memo-render-equivalence.test.tsx)（本仓 2027-01-02 窄实测；组件行为，不是真实浏览器计时）。

## 4. 快门禁和慢验收解耦，错误就近给出可操作的事实

开源跨平台框架 Expo Exact 的 README 公开了两种与 Agent 迭代相关的工程机制：编译器拒绝错误语法时提示正确惯用方式，CLI 可从当前 view 定位源码并观察操作；常驻仓库 gate 选择阻断性单元，目标 30 秒内，较长的跨平台及设备套件进 hourly。其他项目可借设计：已有快测试/构建失败时给出准确定位、预期契约和重跑入口；低成本真实回归先执行，耗时设备或全矩阵在对应最终接收前实际跑。慢门禁没有执行不能写成通过。**长回合还要测实际反馈等待。** Grok Android 自报大量 Agent 未察觉构建渐慢，人工小改才发现；团队改追构建与测试等待时间（未公布前后分布）。若这成为瓶颈，先测同一必要工作从发起到实际结果，分清排队、准备和执行，再改最慢环节；已有快反馈不增加额外量测流程。[原报告与适用范围](readings/grok-android-parity-gap.md)。

**试用候选边界：** [Exact 当前 README](https://github.com/expo/exact) 和 [官方起步文档](https://exact.expo.dev/docs)（一手源码/文档，A，2026-12-25 核）描述 Agent-native 能力，尚无本仓多平台运行或迁移收益结果，不因其定位换应用框架。已读到的 [长采访网页](https://newsletter.pragmaticengineer.com/p/exact-deepdive) 是付费文章，不能据部分内容作全文精读。Exact feedback 是可能外发的单独动作，未获准不要提交诊断或日记。

<a id="verification-noise-vs-contract"></a>

**反馈慢先删不证明产品行为的重复检查，再优化保留的检查。** Warp 12-29 分享其营销网站在 Agent 反复模仿现有测试的过程中产生大量绑定 JSX/样式实现、模拟第三方却不代表真实行为，以及低价值内部页面的断言；设计师因此不愿继续迭代。团队保留关键用户路径、用 Playwright 重写邮件注册等假浏览器检查，报告测试340→122、CI 102→17.5秒。另一最大代码库把常见 lint 交给 Oxlint、未覆盖的规则仍走 ESLint，冷运行74→50秒，有缓存的重复 lint 从一分钟以上到不足2秒。两例不是相同工作量的速度对照，也未给设计师恢复使用的量化数据。对自己的项目先逐项问断言保护哪个真实承诺，保留不可替代的行为覆盖，再同负载计时；不能因 Agent 爱写测试就按数量删除。预合并开发环境若模拟登录/模型服务，也不把它当集成闭环：该团队因成本在合并后、上线前才在独立 staging 实测这些边界，发现阻断可提回退 PR。来源：[Warp 工程复盘](https://www.warp.dev/blog/fix-your-agent-verification-loop)（一手，2026-12-31 核，团队自报，无同题模型或等覆盖对照）。

<a id="fast-gate-slow-regression"></a>

**快门禁和完整验证可分阶段，不能把行为证据一起删掉。** TenkaCloudSimulator 在 12-23 将多个必需 CI job 收为结构检查和实际二进制启动，作者报告旧 PR 等待至完成 5:04，新 ci 冷 1:51、暖 42–44s（范围也变了）；完整 race、覆盖、浏览器等留给发布/手动。五天后 #1210 发现 main 的既有 Go 测试已因 #1199 新增一个非默认分配的资源类型而失败，新测试明确该例外且保持其余约束；是契约与测试未同步，不是已证实的生产权限故障。#1211 遂新增八分片非必需 Go 检查，两次 CI 自报最慢 13:59→10:44（第二次改分片），同次必需 ci 79/74s；仍可在慢检查运行或失败时合入，需实际接收者看终态，不能以快门禁的绿灯放行必需行为。[真实改造 #1076](https://github.com/susumutomita/TenkaCloudSimulator/pull/1076)、[漏验 #1210](https://github.com/susumutomita/TenkaCloudSimulator/pull/1210)、[补回 #1211](https://github.com/susumutomita/TenkaCloudSimulator/pull/1211)（一手，2027-01-01 核，非等工作量对照）。

**若将草稿跳过的工作延迟到 ready，核必需检查的实际身份。** GitHub job 被 skip 仍可报告 success；#1079 用不同 job 显示名区分 draft 和 ready，订阅 ready/退回草稿及 synchronize、取消同 PR 老运行；固定 [CI 源](https://github.com/susumutomita/TenkaCloudSimulator/blob/a1349057781508aaa796b991dfedb4e5663f1b3e/.github/workflows/ci.yml) 和 [完整正式门禁源](https://github.com/susumutomita/TenkaCloudSimulator/blob/a1349057781508aaa796b991dfedb4e5663f1b3e/.github/workflows/formal.yml)。本仓在该 SHA 取实际 [release_pipeline.py](https://github.com/susumutomita/TenkaCloudSimulator/blob/a1349057781508aaa796b991dfedb4e5663f1b3e/test/ci/release_pipeline.py) 与 workflow，运行结构、draft 事件和整跑状态矩阵三项回归均过；将草稿 job 名改为固定 ci 时结构断言失败，恢复后通过。是配置校验及本地 shell 门禁，不是 hosted 分支保护实跑。已有平台 gate 若能区分所需证据就不改；若尝试延后 CI，独立核同 SHA 的 ready 事件后必需检查实际执行通过，区分旧运行、人工完整检查和已跳过；不足以安全合并时继续现有门禁。来源：[改造 #1079](https://github.com/susumutomita/TenkaCloudSimulator/pull/1079)、[GitHub job if 契约](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions)（2027-01-01 核，未改任何远端规则）。

<a id="property-generator-validity"></a>

**生成式测试先保证样本是合法的真实输入。** 同一作者公开 Hubble.md 的文件移动属性测试，先用实际编辑器解析生成的 Markdown，查链接是否能抵达旧目标并保留 query/hash，再移动并用同一消费者和独立 Node path 判据查新目标。现行测试对仅移动来源、目标、二者三种情况分别生成简单路径及六种空格、Unicode、标点与编码组合（固定种子）；这是生成域，不是全文件系统证明。

本仓窄复核：固定 Hubble 源码 `c08f9e4`，以锁定 micromark 4.0.2 和实际 `rewriteMovedLinks` / `resolveRelativeLinkPath` 跑三份输入（仅移动来源一层目录）。带空格和未配对括号的未转义写法原本只解析为普通文字，不能把未重写算迁移缺陷；URI 编码及尖括号两种合法写法原地址可达，真实重写后仍可达且保留锚点，不重写则均指向错误位置。这证明窄断言能区分无效样本、正确迁移与漏改，不是完整编辑器或原属性套件通过。给 Agent 新增 property test 时按真实输入类型先验生成器、给真实消费者和独立预期，再用固定种子复现最小反例，无须每项小功能都引入采样库。[固定测试](https://github.com/bholmesdev/hubble.md/blob/c08f9e40873a4d7a9e400a1f935f6f314e6efdbd/apps/desktop/src/lib/markdownLinkRewrite.test.ts) · [实际重写](https://github.com/bholmesdev/hubble.md/blob/c08f9e40873a4d7a9e400a1f935f6f314e6efdbd/apps/desktop/src/lib/markdownLinkRewrite.ts) · [路径消费者](https://github.com/bholmesdev/hubble.md/blob/c08f9e40873a4d7a9e400a1f935f6f314e6efdbd/apps/desktop/src/lib/relativeLinkPath.ts)（2026-12-31 核；固定函数在临时 Node 24 中运行，补 Vite DEV 环境默认值与扩展名解析，用 micromark HTML 观察，未运行整个 Tiptap/Electron 或作者的 fast-check 套件）。

Grab Scarlet 的一次迁移 MR 通过 CI 却运行失败，原因是模型猜测了 job 配置。团队随后将可预测结构交回平台生成器并做契约检查，只把实际需要判断的列映射、转换与排障留给模型。已有可靠 scaffold 时先复用；生成物仍需真实运行，缺失的业务配置不能猜。与上面的快检查原则结合，这能让反馈直接指向配置来源而非泛化成更多提示规则。

**一手依据：** [Grab 11-23](https://engineering.grab.com/how-grab-built-scarlet-blog)（2026-12-26 核，[精读](readings/grab-scarlet-data-validation.md)；未报告该单项改动的对照收益）。

## 5. 稳定承诺需要按表面检查，源码构建不是发布包检查

Dora 1.0 将稳定/实验/内部 API 分开，其中稳定表面由 semver 检查、C header、Python 公共名称、CLI 命令及 flag、配置 schema、消息定义对比来核变更。源码多语言、多平台、11 次 nightly 连绿仍未捕获 1.0 发布包读取相邻目录文件的问题；crates.io 只随包分发自己的内容，发布后 cargo install 失败，次日修复 1.0.1 并开启包检查。

**看实际承诺决定验证的对象（待试）：** 沿[源码、构建产物、实际运行物的身份检查](runtime-verification.md#actual-output-rechecks)，发布维护还须确定用户承诺的版本和入口，而不是只核「现在源码能用」。

- 对稳定接口，固定上一真实发布版的公共行为和声明的支持范围；实验/内部路径无需自动保护。旧调用仍受支持就用该调用验，不以新版客户端掩盖旧契约。
- 对包装/部署，用正式生成的归档、wheel 或包在独立目录从外部真实安装、消费，核依赖、副本与加载路径；多语言绑定验实际共用核心及各宿主公用接口。开发环境可用不等于真实发布物可用。查已发版本直取该包，验未发候选则沿实际发布的打包器；Nacre 同一构建产物只换 npm/pnpm 打包器就由仓外安装失败转为通过，[四份实际 tgz 复验](../../decisions/verification.md#npm-包交付安装实际-tarball再验调用方)（2027-01-01 核）。
- 对测试工具或依赖升级，先确认命名套件实际收集与执行、外部夹具版本与解出依赖符合真实声明；区分错误夹具和产品兼容破坏。已承诺的兼容范围改动须明确决定。

**一手依据：** [Dora 1.0 复盘与真实发布反例](https://github.com/dora-rs/dora/blob/main/docs/blog/2026-11-11-maintaining-dora-with-agentic-engineering.md)（2026-12-25 核，[S+ 精读](readings/dora-agentic-engineering.md)）。

OpenAI Agents JS 12-27 的 [#3163](https://github.com/openai/openai-agents-js/pull/3163) 显示这里还要验证两层真实身份：Vitest 5 去掉了原有顺序 suite 写法，需恢复 core/capability profile 的实际收集；独立 NodeNext fixture 原固定 OpenAI client 7.2.0，却低于 SDK 声明的最低 7.79.0，npm 因此安装两份 client，TypeScript 的 private members 导致类型不兼容。修复只恢复收集并将 fixture 固定到已声明的最低版本，不是删除类型断言或宣布支持所有旧版。这两处修复指向真实测试收集和依赖解析边界，不是产品行为改动。

该 SDK 的 [固定集成说明](https://github.com/openai/openai-agents-js/blob/3d03a885ebfbfa627d103b0b373c1b7ef22fe02d/integration-tests/README.md#released-package-api-contract) 有一项可迁移区分：以[实际基线清单 v0.14.3](https://github.com/openai/openai-agents-js/blob/3d03a885ebfbfa627d103b0b373c1b7ef22fe02d/scripts/released-api-contract.json) 固定已发布 API 版本、commit 与 npm integrity，先核源码、构建，再用 workspace 外的 Verdaccio 安装包检查有/无可选 peer、已支持 ESM/CJS 入口及类型；这种聚焦契约测试不需 API key，真实服务行为 suite 另验。基线只保护明确覆盖的表面（并非所有深层签名），新发布后才显式升级。普通项目沿用最小真实外部消费者即可，不必照搬 registry 和全矩阵。

**一手依据（2026-12-27 核）：** [合入的 3d03a88 两处修改](https://github.com/openai/openai-agents-js/commit/3d03a885ebfbfa627d103b0b373c1b7ef22fe02d)、[Vitest 迁移说明](https://vitest.dev/guide/migration/#removed-test-sequential-describe-sequential-and-sequential-options)。PR 原因来自维护者，实际源码静态核查，未运行 npm、测试或服务；不据此认定此前 CI 假绿。

<a id="runtime-distribution-consumer"></a>

**把自有 runtime 换成依赖分发时，按产品和真正的旧消费者验，而非只看删行数。** Code Puppy 的初版1.0.0／1.0.12 实际 wheel 分别35／48份 Python 文件与对应 tag 全部字节一致，METADATA 锁定 Pax0.75／1.0；同一产品主版本不代表底层能力一致。旧运行代码外移给依赖，不能据应用行数推全系统质量。实际 #1127 修掉旧 import 别名使 Pax 模块重复执行、插件基类身份不一致的故障；[固定测试](https://github.com/mpfaffenberger/code_puppy/blob/cade019b686a1619840f18dd7b3342c33a8715bb/tests/test_former_name.py) 用实际旧插件核同一对象身份，未知旧路径拒绝，非所有旧 API 均无损。

**待试：** 旧扩展仍在使用时，验注册后的实际事件和消费结果、关键身份以及失败路径；把保留、部分兼容（接受但未触发）、明确退役分开报。该产品初版77种 hook 名称仅15种支持、55种接受但不触发、7种移除；最新核1.0.12为16／54／7（源码分类计数，不是动态覆盖数）。无声失效的旧 `stream_event` 测试要求启动和管理列表可见警告；旧 CLI 测试模型的 hook 序列不是完整 turn 成功。涉及持久数据／会话，先核实际新 reader 读取、无破坏迁移与不覆盖新值，再接续工作。应用仍缺的能力不因底层 SDK 已有就宣布可用。重写 #1124 合入仍被发布守门拒绝，#1127修正发布版和依赖，11-27才有正式产物。适合真正换 runtime／兼容层，不为普通改动增矩阵。来源：[Code Puppy → Pax 原报告、公开包与固定测试精读](readings/code-puppy-runtime-migration.md)（2026-12-30 核，一手与本仓包字节/AST离线核查，未跑模型、未安装）。

Clawcut 的 [PR #47](https://github.com/nickytonline/clawcut/pull/47) 报告三平台从编译的 native helper 分别走开发版与打包版；后者在独立工作目录且开发服务关停时启动，真实完成导出、保存重开、退出。若只在开发目录运行打包版，很可能误用现有文件或进程；需验独立产物真正可以工作，分开未验的人工操作与发布渠道。来源：[作者 PR 及固定提交](readings/clawcut-executable-contracts.md)（一手，2026-12-27 核，未下载实跑）。

Qiita 作者的 309 扩展组件环境中，曾要求核旧安装包兼容性，Agent 却用最新版验证后报告通过；少数扩展的简化性能测试亦不能代表实际重度组合。兼容性验证的身份应是所承诺的安装包/输入与消费者组合，而非单纯最新代码；构建、完整组合运行与目标环境性能各有不同证据。来源：[Qiita 12-23](readings/qiita-harness-reality.md)（个人一手，2026-12-26 核）。

<a id="unreached-release-consumer"></a>

### Dry-run 没触及的发布消费者要用实际候选产物验证

Jaime Daza 的真实站点修复中，发布前复审发现新构建回执将令上传步骤失败，no-publish 验证根本未到该消费者。这要求把上述实际消费者检查扩到跨组件回执：在获准隔离环境让真实读取器消费候选回执（或等价真实输入），不必上线生产才发现。另一修复曾新增240测试中的233项却锁定错误行为，收窄回审计所证问题才接收。报告原调度成功66/119，改后无足够样本宣称恢复率提高；一次发布接收不等于长期改善。来源：[Daza 11-16–18](https://www.jaimedaza.com/case-studies/multi-agent-orchestration)（私人项目作者一手复盘；2026-12-26 核，不据此改变发布或安全门禁）。

同站点另一有价值的设计是把数据新鲜度明确到来源：在业主接受的业务规则下，5源至少3个新鲜才更新，失败源最多沿用72h内最后验证数据，页面明示降级；首晚有一个来源仍不可用，实际发布带降级状态。对于有类似部分可用需求的产品，应明示哪些来源是旧的、何时过期，而不是用全局绿灯伪装所有数据已更新。该选择仅限明确授权的产品容错语义，不是弱化安全阻断的理由。事实来源同上。
