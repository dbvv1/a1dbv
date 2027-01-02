# 长任务、并行与持续工作闭环

**只增加能推进真实交付的协作。** 一个长期自主会话、多个 Agent、原生工作区、编排器分别解决不同问题；先看实际瓶颈，不按代理数量或执行时长判断进度。

| 工作到了什么状态 | 下一步 | 哪些不值得加 |
|---|---|---|
| 产品目标、接口、共用写入尚未稳定 | 一个强模型持有上下文，先收敛并迭代；稳定后才拆独立交付。[并行取舍](#1-接口未定先收敛稳定后扩大并行) | 按文件数分代理、重复阅读同一代码并汇报 |
| 真的可独立查证/交付 | 分配边界及产物，唯一写者；[最终实际合并态](#6-并发验收不能只有分支独立绿灯)复验 | 只收各分支 CI 或通过数 |
| 中断或要换 Codex/Claude | 有效原生保存点优先；否则同一实际工作树，用[简短任务状态](task-and-context.md#result-state-identity)接续；前手称已完成时先[判断是否还要改](#inherited-acceptance)，自动换执行者时核[反馈是否仍送达](#fallback-feedback-path)。[接收端证据](#resume-consumer-contract) | 线程 ID、转换版本号或导出成功就当恢复，重开大量历史 |
| 异步通知、等待或交接 | 核[事件/所有者/真实产物](#turn-vs-job)，旧写者未结束不重复写；真正重开任务按当前授权接续 | 将已处理通知当新任务，或永久忽略同一 ID 后续的有效重开 |
| 重复的稳定交接阻塞人 | [先找人反复做的那一步](#handoff-human-cost)：已有 issue/PR 或原生入口能解决，就不加编排 | 自动分派后，仍需人逐个催进度、整理评审包 |
| 还未达验收 | [先分实际失败归属](runtime-verification.md#failure-attribution)及[待合入修复](#pending-fix-identity)，复审先分[有效覆盖与缺陷归属](#review-coverage-and-convergence)，再决定续修；授权、产品冲突由有权人决定。[收敛](#5-根据可解决性决定是否继续而非统一回合上限) | 回合数当进展，或为无间断活跃无意义扩任务 |

**证据口径：** 这是外部证据支持的待试选路，不是本仓已验证的默认。来源核读日期见正文；[证据等级与现行答案](README.md#证据怎么读)。

## 1. 接口未定先收敛，稳定后扩大并行

Quixote 前五周基本沿一条 Codex 主线程建立内存预算、生命周期和验证契约，后期才使用多工作树并行波次。Claire 的 12 小时任务用了七十个子代理，输出仍需拆九个 PR、独立模型挑战和人工复审。Sierra 角色体系涉及八十项权限，团队先规划再并行实施，用浏览器矩阵汇总验证。

大型任务不应由简单文件数量决定并行度。**同一关键接口、产品标准、共享分支尚未确定时，先由一个拥有上下文的执行者收敛；已有稳定行为与写入边界时，才拆独立交付。** 对代码改动重叠，设唯一写者；对研究审查可分别收集不共享答案的证据。最后检查合并后的实际消费者、版本与完整行为，而非聚合各组测试数。

Sierra 的两天百余 PR 对比的是团队估计的三个月，非同题对照；它说明可探索的做法，不表示每个小项目都要在执行前设计百个任务。 **人的接收速度也限制有用的并行。** NICAM 迁移在 23 个有代理工作的日子中，子代理承担约 848/1,213 万输出 token，集中早期实现与复审；后期试验、集合验证以主会话为主。作者说生成比人的审查快，部分中间确认本可省掉。若审查成为实际瓶颈，先让一组可核的完整工件进入接收，而非增加尚无力评判的并行产物。[一手精读](readings/nicam-coupled-port.md#5-性能账和人的账分开读)；纯人工工作日未计入，无人时或并行对照。

**一手依据：** [Quixote](https://kenn.io/blog/building-quixote/)、[Claire](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)、[Sierra 客户自报](https://openai.com/business/customer-stories/sierra-internal-ai-codex/)（本批 A+）。相关：[多 Agent 条件](../../08-multi-agent.md)、[长任务](../../decisions/long-tasks.md)。

### 两队各自拥有接口的一端，谁来判断已谈妥、能实施、可交付？

同一个人能定两端时，不必新开协调板。若两端已有不同负责人，真正的阻塞是人反复替各自的 Agent 传话，可以在现有 issue 里让提供方与使用方直接澄清。把三个问题分开：**双方同意的接口是什么？用它实际跑通了什么？谁有权承担后来发现的取舍？** 回复“同意”只回答第一问。无法按约定运行时，把第一处真实不符交回对端；即使有人批准过，也不等于不必重测。

AMD 的 Hyperloom 团队留下了一条能对时的[原始时间线](https://rocm.blogs.amd.com/_images/agentboard-contract-timeline.png)：13:32 提六问，14:26 双方称已谈妥；真正接上才发现启动脚本需要联网、工作目录也不同，20:46 才确认两项调整。故 **54 分钟是谈妥用时，不是集成通过用时**。其后真实沙箱服务通过的契约用例从 2/19 到 18/19，从联调测试开始约 37 小时才得到不依赖沙箱替代件的已签测量结果，仍不是全部契约通过。另一次，有人批准“提交已在分支头便免重新测量”；实现后 53 个测试失败 9 个，整合端仍缺自己的测量基线，双方撤回，改动未进主线。[团队原文与统计口径](https://rocm.blogs.amd.com/software-tools-optimization/agent-message-board/README.html#the-mode-at-work)（一手，2027-01-01 核；26 天、无对照，首例只确认 54 分钟内无人以本人账号在该话题发帖，不能排除人在各自会话指导）。这给的是可借用的协调方式，不是增加平台、轮询或代理的理由。

<a id="swarm-retained-work"></a>

### 并行的收益来自能被接收的剩余工作，不来自所有 worker 都活跃

**在交付时间或质量目标下，还有可独立推进的工作才加并行。** 对照要看原生单会话，而非只比同 framework 的一人组。竞争实现要在选中后真正汇入并继续未解部分，核贡献后的真实行为与最终组合。Salesforce 四模型实测，特定任务高达77%有竞争文件，败方正式采用胜方并有进一步保留工作的任务至多21%；与另一人保留进展重叠的核验最多8.3%（非一般评审频率）。PR/文件归属不是质量：有持久评分增益的源码 PR 中54%没有最终整文件 credit。

**按真实瓶颈选最少协作（待试）：** 单个问题与相互依赖写入由一个上下文持有；可独立交付者明确唯一写者和产物，现有 PR 足够就不加广播/板；待命者不必主动找事。在共享容器的独立 worktree 与各自容器间，按整合成本、真实资源争用及权限边界选择，而非共同编辑一份文件。§6.1 八人 Luna 程序复刻共享37.9 vs 隔离19.1，八人 GLM 终端题却共享61.5 vs 隔离69.8。对实际重复工作，先明确 owner，给其失败证据而不双重修复；终止要在当前真实合入态验收，不以群体同意放行。四位 Luna/medium 的委派组合有明显资源减少，但投票结束的 TB2.1 仍12/66、15/72失败；[量化对照和边界](models-and-evals.md#swarm-adjusted-horizon)。来源：[Salesforce 12-18研究精读](readings/swarm-retained-contributions.md)（一手，2026-12-30 核，未运行；非本仓默认，也不建议部署 swarm）。

<a id="unexpected-chat-forks"></a>

### 多出来的聊天，是预期的子 Agent 还是另一项独立工作？

**先别重派。** 面板多一行可能只是一个正常的子线程。按原工作项核已有产物，再从父线程的实际启动操作和返回 ID 判断：是委派给内部子 Agent，还是新建／分叉出独立聊天？只有担心重复或超限时才沿具体分支核对下一次启动、任务归属以及起止区间；缺失处留作未知。

[SB OAI Japan 的 Codex 开发复盘](https://zenn.dev/sboai_tech/articles/4400d9cf22f9ad)中，业务产物通过评审，但在同时支持两种操作的宿主里，父线程另开／分叉了独立聊天，子线程也发生分叉。**证实的是启动方式偏离预期，不是突破原生并发上限。** 作者改写委派说明后，另用十份虚构活动公告测试：答案均符合预设，累计十个审阅者，峰值仅三个子线程存活区间重叠。实时观察缺时间和人员列表，峰值是事后据父及十个子线程的保存历史重建，不是瞬时模型推理数。该环境本就只有含父线程的四个名额；这一次未隔离指令效果，也没测费用或重跑原业务。（团队成员一手，2026-12-31 核读；原始业务日志未公开，本仓未复跑。）

## 2. 工作身份和环境，比对话身份更重要

Slack 的 Speck 从单会话/单开发环境侧车遇到真实限制：跨仓任务和 PR 栈放不进去，启动环境导致首消息等待。后来分开 Agent 循环与实际环境，使模型能选择多个相关仓库；每项工作有统一频道，包含讨论、环境、diff、PR，方便协作者及时纠正。Sierra 直接复用 Codex app-server 的会话、工具、MCP 等能力；Boris 在日常改用 Projects 也因终端切换让人分神。

**选择方式：** 现有 issue/PR 已能表示唯一工作和真实产物，就继续用它，不为统一 Agent 另建任务系统。确因跨仓环境选择受限、人工传递 review 和重复登录返工，再评估原生 Projects、云执行或 Agent runtime；真正依赖本机设备、浏览器或专属数据时，保留本地执行边界。切换会话按下节选接续方式，既有任务记录承载[最小有效状态](task-and-context.md#result-state-identity)。

**一手依据：** [Slack Speck](https://slack.engineering/speck-we-moved-the-agent-not-the-work/)（A+，其架构描述不要求读者自行搭建企业系统）、[Sierra](https://openai.com/business/customer-stories/sierra-internal-ai-codex/)（A+）、[Boris 原帖](https://x.com/bcherny/status/2135821781680509089)（[转录](https://www.nitter.cf/bcherny/status/2135821781680509089)）。相关：[上下文与接手](../../decisions/context-management.md)；[历史批次 Slack 证据](https://github.com/dbvv1/a1dbv/blob/d34e69e03ac211d721e8d7ed44e3b5fbf7c691ec/docs/research/2026-12-25-frontier-practice.md#slack)。

<a id="inherited-acceptance"></a>

### 交接成功后，先判断还剩什么工作

**前手留下的 diff 说明它做过什么，不定义需求边界。** 对其声称已完成的工作，从原请求挑能区分「已修好」与「只修了一部分」的实际行为，尤其是前手测试未触及的消费路径。证据充分就不再改实现；能重现差距就保留有效部分、修剩余缺口；环境没跑通则保留未验项。无需重写或另造一套测试。FixedBench 的同模型换提示对照显示，允许不改能减少已修代码上的多余修改，却增加半成品上的错误停手；SWE-Residual 显示同一模型换为继承错误成果的起点，其搜索范围和解决率也会变化。[两项研究、对照条件与实际接手示例](readings/inherited-patch-or-no-change.md)（一手，2026-12-30 核；选路待试）。

**如果问题是“要不要把旧聊天也带上”，先固定接手的代码。** ChainSWE 给同一后续 issue 三种起点：前序人类参考修复＋新会话、Agent 前序补丁＋新会话、Agent 前序补丁＋旧对话。首两组比较继承的仓库状态，后两组才比较对话记忆。作者表 2 中 GPT-5.5 / SWE-Edit 原始历史配置的逐题解决率依次为 69.1%、49.0%、47.4%；换成摘要配置，后两项却从 42.4% 升至 49.7%。所以不能从换起点的分差推断“应多给上下文”，也不能用原始历史这一个配置断言“应清空历史”。要诊断自己的接手方式，保留同一实际补丁、预算和验收，再单独比较是否带旧对话（未试）。依据：[EMNLP 2026 定稿 §4–5](https://aclanthology.org/2026.emnlp-main.371.pdf)，作者实验，不是当前 Codex 实测；[公开新版的任务与评分口径](models-and-evals.md#chain-version-and-scoring)不同。

<a id="resume-consumer-contract"></a>

### 跨版本接续：让真实接收端读到新状态，而不只验普通保存

**先选择可恢复的工作，而不是选择最大历史量。** 三种情况（待试）：

| 实际情况 | 最短接续方式 |
|---|---|
| 同一工具、之前的有效原生状态可读取 | 恢复后检查实际 checkout、当前有效结果和剩余工作，继续原任务 |
| 跨工具或原生历史不可直接读，但有真实工件和任务记录 | 新会话接手同一 checkout（迁移则显式核实际新 checkout），打开[最小状态](task-and-context.md#result-state-identity)指向的 diff/决定/验收；确认旧写者已停或独立隔离，才重验必要行为并写入 |
| 没有有效保存点、只有部分文件或相互冲突的记录 | 查实际变化、原任务与已有测试，补回缺失的决定性事实；未知意图留未知，不重造上轮总结。若确实无法决定且会改变用户承诺，再取得实质决定 |

**恢复提示不是持久化证据。** Codex CLI 0.180.0 [#70935](https://github.com/openai/codex/issues/70935) 的空会话（无消息）退出后给 reconnect 命令，实际 resume 却无 rollout；[固定版本 exit_summary.rs](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/tui/src/app/exit_summary.rs) 的 daemon/remote disconnect 按 thread ID 生成提示，输出优先走此分支。单个空会话的社区报告及版本源码（2026-12-28 核），不是已证实丢失工作。真实接收端须能读取有效保存点。

**转换完整度也不等于当前工具可接续。** [T3 Code 固定 handoff 契约](https://github.com/pingdotgg/t3code/blob/f6b922e5383a8c98d84244bc12dee25e7f36d8cd/docs/user/portable-handoffs.md) 转移受预算约束的历史，旧消息可定向找回，原始工具状态、附件不复制，旧后台工作仍可能运行；[claude-codex-switch](https://github.com/redareda9/claude-codex-switch/blob/add5569577c555b7c20fd5d991297ecf5b26c5e2/README.md) 只生成当时快照，包装器测试使用假转换器；底层 [transession](https://github.com/inmzhang/transession/blob/45ae2353132a840286dc53a0f3320bb9aa21db04/README.md) 已归档，最近文档注明的实际双向 resume 验证是8-18的 Codex 0.147.0/Claude Code 2.1.234，子代理树/工具 sidecar、shell 快照、缓存和计量未转移。写入目标 CLI 的版本号不证明它能读入并用到关键状态。以上是固定项目文档静态核读（2026-12-28），无当前版本的实际接收对照，不推荐为交接安装转换器。 Code Puppy 换 runtime 的固定回归源码则校验选择旧会话后写入新 SQLite store、未答工具调用与已完成调用对的不同处理，但子 Agent 历史并未迁移；见[迁移实例](readings/code-puppy-runtime-migration.md#4-保存了旧状态不等于新-runtime-已经接管原工作)（2026-12-30核，未运行）。不能把选择会话当任务已恢复。

OpenAI Agents Python SDK [v0.30.0 发布审查 #6911](https://github.com/openai/openai-agents-python/pull/6911)（12-24，批准针对 a995c9e）明确指出旧 v0.29.0 reader 仅认至 schema 1.28；新 writer 常态仍保存1.26，只有实际状态含特定能力才用较新格式。其固定 [v0.30.0 保存约定](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/run_state.py#L2350-L2358) 与 [1.29 判定](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/run_state.py#L4790-L4829) 包括 provider items、已保存的 reasoning effort 更新/turn 决策、checkpoint reason、等待首次 session 写入的审批和嵌套1.29 run；部分失败的 opt-in response 所需的所有者与未完成结果仍不可序列化。旧版[验证器](https://github.com/openai/openai-agents-python/blob/v0.29.0/src/agents/run_state.py#L4728-L4746) 拒未知 schema；新 [packaging tests](https://github.com/openai/openai-agents-python/blob/v0.30.0/integration_tests/packaging/test_run_state_compatibility.py) 除历史 fixture round-trip，还恢复实际历史审批场景的后续行为。

**自建 SDK/运行器的版本迁移：** 若确实跨版本保存中间状态给另一 worker，挑含真实新状态的最小样本，在目标 reader 上读回并继续合法后续操作，不用普通文本/1.26 round-trip 代替。部署先使 reader 兼容，再允许 writer 产生新格式；回滚时保留能读已写新状态的 reader 直至相关任务结束，不篡改 schema 或删除关键信息使旧 reader 勉强接收。跨环境同时核[实际工作树与工具](task-and-context.md#result-state-identity)。这是官方发布审查+源码/测试静态核读（2026-12-27），非本仓升级或运行，不能推断 Codex/Dot 使用同一 RunState。

## 3. 按真实事件运行，让修复后观察成为接收条件

OpenAI 性能团队由人工调查到 Codex 协作，再提炼可用调查 Skill，利用历史故障评估，最终把告警变成任务。修复提出、工程师审查和部署后，接续同一个调查确认线上信号恢复。报告 1,700+ 调查，600+ 定位根因，两者均不等于已修复数。

**可迁移的最小闭环（不需要新编排器）：**

```text
出现真实告警或 issue → 建立唯一工作和复现/观测链接
→ 调查并交可审核修复 → 按原发布授权和检查流程接收
→ 确认新版本运行且实际业务指标恢复 → 关闭该工作
```

中途等待 CI/review 时休眠至事件，接到结果时继续核实际状态；缺失权限不通过另一个宿主重试绕行。没有事件时并不因为周期到达就新建修复。小团队可用已有 GitHub/CI 通知和 issue；高频稳定工作才值得复用 Skill 或自动订阅。

**一手依据：** [OpenAI Performance Factory](https://openai.com/index/how-openai-performance-factory-keeps-chatgpt-fast/)；[完整精读](readings/openai-performance-factory.md)。相关：[长任务验收与恢复](../../decisions/long-tasks.md)。

**对外贡献先确认谁、用什么工具可以提交，再决定是否并行实现。** T3 Code 对生成模型和仅评审模型的准入不同，实际 PR 处置还可能与书面规则不一致；不以另一个模型的复审抹除原实现来源。见[贡献准入、真实 PR 处置及来源](../../decisions/upstream-contributions.md)（一手，2026-12-31 核）。

<a id="pr-event-wake"></a>

**等待 PR 反馈时，事件只用于唤醒，当前 PR 状态才决定下一步。** GitHub Event Streams 已有原生 `gh event listen`（CLI 2.105.0+，预览且须账号已开通）。如现有授权和运行环境支持，可评估用于等待下一次 review、head 或 check suite 变化，不另造轮询器。流接通（stderr 出现 Listening 提示）后立即查当前 PR，重连也查：无历史重放，重复/乱序事件用对象身份去重，并读最新对象。每个 suite 的成功不代表全部 required checks 已完成，REST commit statuses 另核；普通 PR 对话评论的支持目前 CLI 手册列出、服务端限制说明却称尚未支持，不能假定事件覆盖全部反馈。继续使用已有通知或适当的读回，按[三个实际入口与处置](../../09-review-and-quality.md#pr-feedback-disposition)核意见；超时 exit 8 不表示 PR 无变化。监听退出不删除订阅，订阅会在24小时后过期；需要新增外部订阅仍按原授权。来源：[服务端官方契约](https://docs.github.com/en/integrations/how-tos/using-github-event-streams#known-limitations)、[CLI 手册](https://cli.github.com/manual/gh_event_listen)（一手，2026-12-29 核；两页普通评论契约不一致，未试用，不替换现有等待默认）。

<a id="parity-gap-ownership"></a>

**代码分开写，不等于同一个产品欠项不会重复做。** Grok Android 报告不同 lane 同时接手同一 gap，随后约定跨职责先协调；又曾在代码合入后紧跟一个基于旧事实的文档 PR，改为相关代码合入后按最新 main 重读该欠项。已有工单就保留清楚负责者和实际产物，更新状态以当前合入/验证事实为准，不把旧回执盖到新状态。只在确有并行工作碰撞时采用，非固定协调角色或按文件数拆分。来源：[Grok 12-22](readings/grok-android-parity-gap.md)（一手自报，2026-12-29核，未得原任务日志），[目标端规格和差异](maintenance.md#target-platform-parity)。

<a id="pending-fix-identity"></a>

### 不重复制作尚未合入的修复，但保留原失败

**接到同一失败或复发告警，先查既有工作，不直接再写补丁。** 按真实失败条件、实际 run/部署版本、issue/PR 和可区分原因的证据核是否已经有处理：

| 实际状态 | 下一步 |
|---|---|
| 已有明确覆盖的 issue 或待合入 PR | 新证据回到该工作，保留失败；已有待审补丁或实际执行者则接续，不重复开工；尚无人处理的已授权工作直接推进原 issue |
| 已合入，但失败环境还在旧版 | 确认实际部署后的候选再验原条件；旧结果仍失败，不将合入当恢复 |
| 新版确实运行且同条件仍失败 | 重新诊断原因、复查假设或修法，不因已有旧票停止 |
| 实际目标条件已复验通过 | 关该修复；继续独立新缺陷，不重复发事件或回执 |
| 只有相似旧原因，归属未确认 | 快速匹配只定位待核证据；不排除真实新问题，按[失败归属和未知根因](runtime-verification.md#failure-attribution)调查 |

**实际重复工作的两种机制：**

- Tabelog 每日共用回归与项目候选分开；早7点多 CI 仍旧版，昨日补丁待人工合，造成次日重复写同一修复。核实际 CI 版本后避免再做。人负责项目轮起跑、产品缺陷决定、测试补丁接收。单项目人工介入近一天→约半天，风险筛选/自动化同时改变。来源：[Tabelog 12-23](https://tech-blog.tabelog.com/entry/advent-calendar-20261223)（一手，2026-12-27 核；[组合精读](readings/tabelog-qa-cause-loop.md)，非同题对照）。
- Databricks SLAyer 先查 Jira 已有工作，有则合并此次故障量；3个同因未拒绝的 case 建 signature（未拒绝不等于人工确认），匹配只路由工程师复核。16个匹配被拒的故障经全量调查仍同因，才改进签名更新。报告节省约35%调查成本（模型公开价估计），无因果或生产效果对照。来源：[SLAyer 12-18](readings/databricks-slayer-cause-evidence.md)（一手，2026-12-27 核；工程师批准每 PR，自动部署尚未实现）。

**给人做决定，只提供需要核的证据。** SLAyer 将六个通用 dashboard 链接及长 Agent 文字换成服务负责人所需的根因、具体面板/时间窗、待确认决定，运行维护者另看阻塞和计量。已有 issue/PR 就能承载这些，不必新建仪表盘、调度、QA 角色或授权。证据不足不自动关闭，确有新缺陷继续，其他范围不扩大。

<a id="turn-vs-job"></a>

### 对话一轮结束不是后台工作结束；等待任务也可能过期

**先定位完成在哪一层：** 发送/送达、接单、实际 turn 终态、任务产物与验收可能分别成功或失败。核当前事件 ID/状态、实际所有者和可恢复产物；已合法等待且有唤醒路径才等待，已完成动作和已处理旧事件不重发；失败保留现有产物，任务时间敏感才检查重启时效。恢复工作状态见[上下文](task-and-context.md#result-state-identity)，产物接收按[实际候选](runtime-verification.md#actual-output-rechecks)，权限保留真实边界。

Rare Agent Work 12-11 报告七天内首轮检查失败的 35 项编码工作中，28 项没有新 commit；这 28 项中 16 项仍有未提交文件，16 项末条消息称等待测试/审查回调（两组交集未知）。其调度把 turn end 当 job end，原先简报要求结束前提交也没解决。12-10 开发团队合入同一会话最多两次续做提示和明确可重试失败状态。另一次调度重启把 17 项过期运行排队处理约 3.5 小时，耽误时效工作；他们增设起跑时的时间有效性检查。没有报告修改后的实际失败率。

**一手来源：** [Rare Agent Work 事件复盘，12-11](https://rareagent.work/updates/field-note-agents-stopping-short-and-stale-job-replays)（2026-12-26 核，厂商日志自报；修复仅报告测试和合入，不等于证实线上收益）。

GMO 工程师使用同一请求文件验证 cmux：空闲 Claude 送达并返回结果、运行中的 Codex 排队后自动恢复、完全等待输入的 Codex 约一分钟仍未送达。在实际交接中，一个不同 Codex 会话已接单，追加消息一时发送不了，查看原接单记录避免了重复派发。这说明即使传输失败也不能直接重派。Grab Scarlet 的登录等待从结束后全量重放改为保存暂停点、合法授权回调后接续同一任务，避免丢进度。仅实际需要跨会话或外部等待才借此，不因单个客户端样例改通用默认。

**一手依据（2026-12-26 核）：** [GMO 12-11](https://developers.gmo.jp/technology/88638/)（单环境观察），[Grab 11-23](readings/grab-scarlet-data-validation.md)（团队报告）。

Cognition 对一次多 PR Bot 任务的合并事件各重放六次：仍有一个子任务未交付时，Neon 6/6 更新工作项、5/6 查未完子任务；Opus 0/6 更新、1/6 查询。后续回报应包含真正剩余验收，不将子事件当整个任务完成；已有自动记录就复用。厂商 Bot 首月状态催促相对减少 12.3%，非通用模型效果。

**一手依据（2026-12-26 核）：** [Cognition 12-17](https://devin.ai/blog/neon-vs-opus)（[精读](readings/cognition-working-style.md)）。单事件重放与其自身产品流量，未比较当前 Codex。

Codex [#70037](https://github.com/openai/codex/issues/70037) 的四个迟到通知已被处理，当前未读为空仍产生重复答复；此前只读审计范围被错误延伸到后续任务，未先确认新工作的归属就等待7小时。另 [#70398](https://github.com/openai/codex/issues/70398) 同一已处理批注出现10次（6次压缩后首答）。这是同一恢复原则在过期通知和旧约束上的两个反例，不能从等待文字推定已启动。两起社区报告未证根因（2026-12-30 重核，公开待办，[精读](readings/codex-long-task-state-identity.md)）。按当前状态去重，不把同一批注 ID 永久禁用：明确重开属于新状态。最小反例矩阵见[结果与任务状态](task-and-context.md#result-state-identity)。

**SDK 的完成事件同样有边界：** Codex TypeScript SDK [#70271 12-23](https://github.com/openai/codex/pull/70271) 保留 run/runStreamed API，在该合入版本改为每次启动 app-server、按 thread 和实际 turn 识别事件；这是当时实现，并非所有发布包的现行行为。旧 [0.174.0 run](https://github.com/openai/codex/blob/rust-v0.174.0/sdk/typescript/src/thread.ts#L120-L141) 与 [exec EOF](https://github.com/openai/codex/blob/rust-v0.174.0/sdk/typescript/src/exec.ts#L230-L257) 允许子进程正常退出却未见 turn.completed 时返回 null usage；[12-07 社区 fake binary probe](https://github.com/conanjs/agent-knowledge/blob/main/knowledge/ai-agents/codex-usage-reference.md#driving-codex-exec-from-a-script)验证此窄情形，非正常生产行为。新 [be9cc5f 实现](https://github.com/openai/codex/blob/be9cc5f43a790b08b6fcc6cb6b96c09ca18fcb21/sdk/typescript/src/appServer.ts#L315-L353) 用请求匹配终态，缺完成的 stdout EOF/进程结束会拒绝；[测试](https://github.com/openai/codex/blob/be9cc5f43a790b08b6fcc6cb6b96c09ca18fcb21/sdk/typescript/tests/appServer.test.ts#L383-L447) 区分可重试 error、turn.failed 后抛错、提前关闭。自建调用端只有需要接续时才分清进程结束、实际目标 turn 终态、真实任务产物与验收三层；不能因 API 名相同就沿用旧约定，也不因工具完成事件推定已交付或把合法暂停当失败。源码静态核读2026-12-27，未升级运行；相关[计量边界](models-and-evals.md#resumed-usage-boundary)。

后续 [#70984](https://github.com/openai/codex/pull/70984) 与 [#70987](https://github.com/openai/codex/pull/70987) 补齐活命令跨轮接续；固定 [0.181.0-alpha.25 SDK 说明](https://github.com/openai/codex/blob/rust-v0.181.0-alpha.25/sdk/typescript/README.md#L36-L47)明确同一 Codex 实例、相同启动设置可保留后台进程或未读输出，新实例及改变启动设置只能恢复对话，不能恢复原进程；最后使用的 handle 需关闭。其[替身服务器回归](https://github.com/openai/codex/blob/rust-v0.181.0-alpha.25/sdk/typescript/tests/appServer.test.ts#L406-L444)覆盖命令已经退出但仍有未读输出、同线程失败后重试不另开服务器、关闭不影响另一个线程。**恢复会话、接续原进程、验收实际任务是三件事。** 这是预发布契约，2026-12-30静态核读，未实跑 SDK 或云端；不要按最新版 main 推断已安装稳定 SDK。

<a id="route-policy-drift"></a>

### 自建路由检查的适用范围也会随实际模型配置变化

[Kaz.H 的 30 天复盘](https://zenn.dev/kaz_hira/articles/subagent-failures-30days)中，四类外部 worker 共 214 次调用、72 次被标失败。52 次是作者的额度预检叫停，其中 20 次误停：中继已换成不依赖该额度的模型，旧规则仍按 worker 名称拦截，连续九天 20/20 误停；纠正后只观察到 2/2 通过。另一条获准入口使工作继续，掩盖了主路的问题。应核实本次实际配置和依赖再调整自己的诊断规则，不改变服务额度与权限。**未标失败不等于已经返回。** 用作者 12-29 版采集脚本和虚构记录复跑：独立返回的错误能计入；仅有启动、没有任何返回，与有正常返回一样，都是一次调用、零次失败。别据此把其余 142 次全算作完成，更不能算作有效交付。（社区一手；本仓 2026-12-31 仅复测计数逻辑，未取得作者日志。）

另一位[开发者的复盘](https://sspai.com/post/121829)中，工作目录错误被当成网络抖动，原样重试 98 次、停了 18 小时；之后也收窄了巡检衍生任务的授权范围（社区自报，2026-12-30 核读）。重试前先确认失败的是哪一环；若是子任务耗费异常或质量变差，还需核[实际委派的型号与 effort](models-and-evals.md#delegated-model-resolution)。

<a id="fallback-feedback-path"></a>

**备用执行者能创建 PR，不代表它接到了原来的工作闭环。** 若流程允许切换，查看实际实现者是否也收到失败证据、有机会返修，最后由原验收重新判定；已到时限或只有部分修改就如实交回，别只靠完成通知判断。八神翔大的一台机器有 90 项实现／修改都换了执行者，89 项有验证结果，其中 59 项失败且没走原先只为 Codex 编写的返修分支。项目按任务而非模型尝试次数识别连续不可用，避免备用持续产出掩盖主路异常；错误分类同时读实际返回的结构化错误和文字，未识别的原因保留未知。[原复盘及修前／修后脚本回放](readings/dispatch-fallback-verification.md)（作者一手；本仓只验证接线，不比较模型能力）。

<a id="investigation-evidence-routing"></a>

### 同样叫调查，证据入口随问题而变

GO Economy 将单次异常、统计趋势、算法输出偏差分开：分别以指定对象的事件状态、同口径聚合数据、与已确认预期比较的本地回放为起点。仅在获准数据能回答问题时展开；持续错误且难写的查询收成已验证函数，简单查询仍按实际 schema 执行。此处独有价值不在“三套 Skill”，而在避免用错证据和重复生成同一错误查询。团队自报同类调查半天→约半小时，无样本或因果对照。技术资料：[GO 12-11](readings/go-investigation-memory.md)（团队一手，2026-12-26 核）。

**任务已写出文件、但在最后检查前停了：续做缺的检查，不从头重做。** Lumivid 作者两次拿到 MP4 和退出码 0，子任务结果却报额度错误；另一次非交互父回合返回成功，仍运行的子任务被宿主收掉。把「父回合结束」「子作业是否到终态」「交付所需的检查是否完成」分开；记录缺失时先核原作业和产物，再决定接手哪一步。不把特定旧版的等待时限或无限等待开关做成通用配置。在途脚本也别被其他执行者原地重写；本仓[实际 Bash 反例](readings/lumivid-delivery-boundaries.md#running-script)中原 inode 重写导致语法失败，换 inode 则原进程完成。脚本后续会打开的依赖也应保持对应版本。[实际案例与范围](readings/lumivid-delivery-boundaries.md#jobs)（一手，2027-01-01 核）。

## 4. 稳定、多次重复的状态机和开放式工程任务用不同 runtime

Careem 的 ASDLC 不只把 Agent 放入原有聊天工具：团队将固定交接的长期状态流程与开放研究/开发分开使用 LangGraph 和 Claude SDK。当任务需要跨角色输出时，其团队报告最常见接口问题是缺字段、自由文本和未约定假设，因此给每个职责写必需输入、固定输出与明确失败状态。交互与事件触发运行的批准边界同源；团队仅把低风险层级的常规修复列为可自动合并的例外（须 AI reviewer 通过），始终由人执行部署。前置安全建议不具有正式安全评审的阻断权。

**不用复制企业流水线：** 对重复入队/审批/发出结果/待事件的工作，用既有可靠工作流承载状态；开放式代码问题保留原生模型的自主循环，由产物和真实验收结束。只有在两个角色之间的交接确有失败时，为该边界约定最小输入输出；对缺输入或不明状态返回明确失败，不能推测下游已接收。自动推送一项工作、评审意见、正式批准与部署是不同信号，只有既有授权定义的真实接收条件才可推进；常规任务的显式放行范围不能套给别处。该团队报告 AI 参与逾90% PR、同比每工程师部署逾80%增长，非独立对照。

<a id="handoff-human-cost"></a>

**派活已自动，但人还得启动会话、盯队列、打包评审材料？** 固定同一项交付和验收，比较直交一个 Agent 与保留分工时，人还要介入哪些步骤。如果主要在维护传递过程，先撤掉多余的交接，保留确实改变决定的评审。yamk 的[公开编排器](https://github.com/yamk12nfu/dark-part-time-job)能分派任务、隔离工作树，但报告覆盖冲突与启动时序仍需维护，作者逐渐停用。[8 月两天实作](https://zenn.dev/yamk/articles/hermes-agent-two-days-field-report)中，独立评审查出了 GitHub App 权限范围没写清，小改却也反复准备差异、文档、测试包。到 12 月，大功能仍分开实现与评审，简单改动改为直交云端 Claude、稍后集中复审。撤掉的是维护负担，不是第二视角。[4 月停用记录](https://zenn.dev/yamk/articles/dark-part-time-job-orchestrator) · [12 月回顾](https://zenn.dev/yamk/articles/ai-coding-2026-retrospective)（一手，2027-01-01 核；不同任务，未测同一交付的时间或质量）。

Loom 的原型阶段由小型建设组在聊天中分享运行录像和直接反馈，另一路收内部试用反馈；贡献者增加后才引入固定同步并接现有 Jira。[团队原访谈与边界](readings/loom-live-design-feedback.md#prototype-investment)（一手，2026-12-30 核，未对照沟通成本）。

**一手依据：** [Careem 2026-12-08 工程复盘](https://engineering.careem.com/tech/posts/agentic-sdlc-at-careem-running-the-software-life-cycle-with-ai-agents)（A+，2026-12-30 重核）；相关：[多 Agent 取舍](../../08-multi-agent.md)。

## 5. 根据可解决性决定是否继续，而非统一回合上限

Callstack 的长任务在一夜合入六个 PR，仍有三个任务开放，一次问题等待超过五小时。查原因后，对已有行为可决定、易撤回的小选择允许自行推进；两个 spec 的设备 ID 要求冲突且会破坏已有兼容性，仍由人决定。维护者还发现 23 次因复审上限停下的案例中 8 次没有需要人决定的事项；同一缺陷反复未关闭和修旧缺陷后发现一个新的缺陷，被次数上限当成同类。对 263 份历史 PR 报告回放规则，旧规则停 11 次，新规则停 2 次；未证明活跑额外收益。

**下一步怎么选：** 首先查当前任务具体停在哪。上一缺陷经重验关闭、出现新独立缺陷时，才在预算/风险允许下续做；同一失败反复、需要授权或兼容冲突就换修法/交决定。反过来，已达同一验收就收尾：Claire 误开持久模式做简单练习题，得到不需要的额外材料。Callstack 后来为节省费用缩短多数改动的审查序列，高风险留更多空间；没有公开最终最优次数。协调费用估占 1/4–1/3，把明确映射写脚本后一次启动均成功，但协调者每次启动工具调用量仍近似旧值。先查真实瓶颈，不把少停止或成功启动当省钱。

**一手依据：** [Callstack 12/21](https://www.callstack.com/blog/building-a-software-factory-what-to-fix-after-your-agents-ship)、[Claire 的短任务反例](readings/claire-vo-persistent.md)（2026-12-30 重核，[S+ 组合精读](readings/callstack-delivery-loop.md)）；相关：[长任务恢复](../../decisions/long-tasks.md)。

<a id="review-coverage-and-convergence"></a>

**复审越跑越久，先判断这一轮是在验证修复，还是又查了一遍全仓。** 只读到了传入的 diff，就保留差量意见；如果结论依赖另一处调用，核同一版本的读取结果，未读到不算已审。修复后的下一轮先验原缺陷及修复影响的行为；区分本 PR 新引入、后续修复引入、此前即有且未受影响的问题。后者可以另排负责人；达到时间预算是交人决定未决风险，不是绿灯。

CCF 的 Codex 一度无法读取仓库却能正常返回意见。恢复后，“最后版本零高、中意见”的条件又使一条 PR 达到 60 轮。回查时他们没把所有旧审查推倒重来，而是从 335 个已合入 PR 中先挑高风险且没有独立可读审查记录的 57 个，再对照现行 main；按 PR 计的 18 条高、中意见归并为 12 项。这个次序适合补缺证据，不是固定重审配额。[案例精读与原文](readings/codex-review-coverage-and-convergence.md)（一手，2027-01-01 核）；[相似的后续审查案例](https://github.com/openai/codex/issues/51247)（社区）。

<a id="review-evidence-owner"></a>

**评审者提出“请补证据”，这轮算发现问题了吗？** 能从当前版本和获准入口查到的证据，先由评审者查。仍缺关键数据时，说清风险、缺哪份证据、谁能取得；它可以是暂缓放行的理由，但不是已证实的缺陷。比较评审层时，把这类请求与证据支持的缺陷分开；整轮没审完也单列，不能当零发现。除模型费用外，核开发者花了多少时间取证。

Mailstep 让每三个新评审版本中的一个走 Codex CLI / GPT-6.1 Sol，其余走 Claude Code / Opus 5.5。Codex 单次成本是 Claude 的 35%；换成每条保留意见是 80%（95% 区间 55–135%），只计开发者处理过且指出具体破坏的讨论则是 115%（55–405%）。一半被记作“已修”的 Codex 讨论实际在索取证据。原规则要求无法测量有风险的查询时请开发者举证；团队把取证交还评审后，这类请求消失，未证明风险也消失。[工程负责人三周报告](https://medium.com/@miroslav.navratil/claude-code-said-what-breaks-codex-asked-my-team-for-homework-33aa027b722c)（一手，2027-01-01 核；不同版本、非随机，流程原为 Claude 调校，标题由单一模型分类；不能判定哪个评审器更划算）。

<a id="separate-evaluation-budget"></a>

### 封存评估的次数不是开发迭代上限

Outfmur 将 Claude 历史项目转交 Codex 的17个已审查轮次中，有一次把封存评估次数限制当整个研究的退出条件，结果仍改善就提前停止。确实需要独立保留集的任务，将本地研究预算、正式评估预算、接收/退出条件分开；用完正式评估次数不能继续看其答案调试，但不妨碍仍获准的本地迭代。作者复用旧200题评估，未达标仍明确失败；不要为简单编码任务照搬其完整多轮流程。来源：[12-18 一手项目复盘](https://dev.to/outfmur/handing-claudes-long-hard-tasks-to-codex-from-hard-to-constrain-to-following-instructions-2414)（2026-12-26 核，[精读](readings/codex-long-task-state-identity.md)，非同题对照）。

<a id="fixed-goal-progress"></a>

### 长任务的进展看固定验收还差什么

jillclimb 用工程师选定约99,162个 JS 测试观测进展；57分钟8%、9.5小时97%、45.5小时98%（早期估计、最终100%包含其他模型）。长任务先复用有真实消费者的验收目标，记录同一测试集合中的未通过项及回归，目标变更则单列，不以会话活跃或产码速度说明完成。不把一次大规模案例的70路并发设为默认，资源观察见[评测](models-and-evals.md#long-horizon-resource-accounting)。一手：[OpenAI Voyager](https://openai.com/index/voyager/)（2026-12-26 核，[精读](readings/ada-jillclimb-long-horizon.md)；未实跑）。

<a id="tail-work-vs-acceptance"></a>

**剩余集中于同一阻塞时，改协作方式，不先改验收。** CompCert4Lean 自动阶段结束时还剩 471 个冻结证明目标，难点集中在少数基础文件；后来只剩 176 个，团队用简单状态表继续逐项解决，并没有缩小目标集。一次浮点转换让四个证明目标为假，反例把问题定位到转换实现；另一处则是译后目标漏前提。要区分“继续做”和“允许改要求”，交回能复现的反例及原约定。另记阶段性豁免：此例在更早的目标盘点阶段有 25 个单元未获接收，两道复审门槛由专家明确豁免，并非通过。[一手过程与边界](readings/compcert-port-proof-boundary.md)（2027-01-02 核；这是长尾案例，不是通用并发配方）。

## 6. 并发验收不能只有分支独立绿灯

Dora [#3014](https://github.com/dora-rs/dora/pull/3014) 与 [#3012](https://github.com/dora-rs/dora/pull/3012) 单独可过、没有文本冲突：一个调整方法形参，另一个新增原签名调用，只有合并组合编译失败。该项目用 merge queue 将待接收变更叠到最新 main，组合验证，失败拆批定位。这个机制覆盖的是**语义组合变化**，并非只有同文件冲突才需要合测，也不意味着所有项目都需批量队列。

已有 CI 足够时，至少在最终候选合入的实际树运行适用的构建/消费者与关键生产行为，不凭各分支先前执行结果放行。对编译过但行为互相退化，Dora 另复核近期合入组合（例如重放模式和传输路径变化共同引起性能退步）；[真实案例 #3448](https://github.com/dora-rs/dora/issues/3448)说明接口独立还要看实际语义。

**一手依据：** [Dora 维护原文](https://github.com/dora-rs/dora/blob/main/docs/blog/2026-11-11-maintaining-dora-with-agentic-engineering.md)（2026-12-25 核，[S+ 精读](readings/dora-agentic-engineering.md)）。

<a id="local-shared-verification-resources"></a>

### 工作树独立不等于构建、测试资源也独立

同一台电脑上的多个 Codex/Claude Agent 都能继续写不同 worktree，却可能同时启动超出主机内存的重检查。**先分开实现并发与验证并发。** 量最重的实际命令、可用内存、CPU 和等待原因，优先复用已有队列、限制重检查并发或共用锁；已不够用、且确有重复或等待中编辑的任务，再试按输入固定的验证调度。DRESS CODE 的 devpool 将同输入的在途请求合流与同范围的旧排队请求替换分开，按实际资源防止大任务长期得不到执行；已运行任务保留独立结果。旧请求被替换不是绿灯，默认 inplace 也不能证明当时的输入内容相等。具体选路看[实际验证身份](runtime-verification.md#queued-verification-identity)，比较[从最新修改到相应反馈的时间](models-and-evals.md#local-verify-feedback-latency)，最终组合仍按上面的真实合入树验收。来源：[12-23 团队原文与固定源码精读](readings/devpool-local-verification-queue.md)（一手，2026-12-30 核；无日常提速对照，未本仓试用）。

<a id="parallel-runtime-identity"></a>

#### 两个 Agent 的代码独立，应用数据也要独立

**给并行运行实例分配独立且稳定的身份，不能只取分支名或起始提交。** 当前 Codex 工作树默认是 detached HEAD；同一基线上的两棵树可同时返回 `HEAD` 和相同 SHA。 Codex CLI 0.180.0 新树甚至可能缺了原树的在制修改与测试输入；[实际同 SHA、同消费者反例与 Claude 复制规则](../../08-multi-agent.md#worktree-task-inputs)。需开两套服务时，为各 worktree/run 分配唯一 ID、独立宿主端口和测试数据库；Compose 可用不同 project name，但固定名、external volume 或同源 bind mount 仍可能共用数据。核实际监听端口和挂载，而非只看生成的配置。

在一次性测试数据中，经两个应用入口各写一个不同标记并从各自入口读回，只能读到自己的标记才算隔离通过；有共享状态冲突时先修资源指向。不需要同时运行两套应用，就串行验证并恢复干净测试状态，不为并行写代码多启一套服务。

- **一手：** TOKIUM 工程师在 Rails/Next.js/Postgres 的并行开发中采用不同 Compose project name 与端口，只有任务需要时才启动 DB；三套环境有时接近 20 GB 内存。旧文按分支名分配资源，不直接移植到 detached 工作树。[原文](https://zenn.dev/tokium_dev/articles/daacefb3a02610)；[Codex Worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)、[Compose 项目名](https://docs.docker.com/compose/how-tos/project-name/)、[卷的实际命名及挂载](https://docs.docker.com/reference/compose-file/volumes/)。
- **本仓隔离实测（2026-12-30，合成单次）：** 两棵真实 Git detached 工作树分支名与 SHA 均相同。启动两个不同 localhost 端口的 HTTP 服务，经各自入口写入 A/B；指向同一 SQLite 文件时两端均读到 A、B，改为各自独立 SQLite 文件后分别只读到 A/B。未运行 Docker 或 TOKIUM 应用，不是模型效果或真实项目采用证据。

<a id="merge-vs-release-readiness"></a>

### 合并等待成了瓶颈，才考虑分离开发头与已验发布头

**先看资源卡在哪里（待试）：** 若 Agent 正在等待共享 CI，先保留必须在合前阻止不可逆问题、共享编译故障或其他工作停摆的检查，不因耗时转移；优化已有的适用目标、组合验收与排队。只有可撤回变更、确有持续集成验证与修复责任、发布消费固定已验提交时，才比较把某类慢检查移出合并路径。普通项目能维持合并前绿灯就不引入双指针。

- Uber 在高峰先按影响的构建目标排队，后自动保存等待请求，再按依赖重叠强度分组；入队时确定新请求的关系，避免反复重排使已开始的推测构建作废。放松弱依赖仍可能漏掉组合失败，因此持续验证真实落地的树，并另维护已验发布头。
- BizReach APS 有限 Agent 槽位原先等到 PR 合并才释放。每小时批验测试/架构、合前仍保密钥扫描/lint/类型；曾将 lint/类型后移，因阻断其他工作又恢复。合入量均值约330→650/周（并发量也增），合前20→2分钟，但主干红灯更久、检测迟1–2小时；发布仍从实际已验提交构建并经 staging 人审。二分自动归因尚未实现。

比较时不把释放槽位或合并数当成可发布吞吐：同时看待验积压/已验提交落后时间、检测和恢复时间、合格发布数量与总资源。须明确谁修后验失败、何时暂停进一步合并。版本乱序与已验指针的写入见[验收契约](runtime-verification.md#verified-integration-head)。[联合精读：两种集成策略、代价与公开实现](readings/verified-integration-head.md)（两团队一手报告，2026-12-28 核；非单因素实验）。
