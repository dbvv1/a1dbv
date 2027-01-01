# 子代理怎么组织，长任务怎样无人值守

**🟡 一位主 Agent 持有完整目标，独立工作按需委派；结果回来就核产物、整合并继续剩余工作。** 先用已有会话、Git 和项目检查。无人值守要有实际可用的接回入口，写下“下一步”不会自动唤醒 Agent。

<a id="从当前任务开始不重新搭工作流"></a>

**🧪 开始长回合前只在确有歧义时复述产品承诺：** 给模型调查来源与完成条件；当资料中的示例可能被当成需求时，先确认用户、目标与不变项再实施。涉及预览部署的任务明确要求在目标版本走受影响用户路径，而非假定测试已覆盖浏览器。使用 Side chat 仅讨论或提炼经验，不替代新的独立复审。[Claire 的现场失败](../research/frontier/readings/claire-vo-persistent.md)说明这些是不同的问题；尚未做本仓同题对照（2026-12-25）。

## 1. 用当前需求起步

**先准备目标、项目入口和最终验收，再交给主 Agent。** 没有原生委派工具时，按同样验收串行做。

```text
目标：完成 <需求或 issue>，让 <用户> 能 <可观察结果>。
已知：保留 <必要行为与边界>；项目入口 <源码／规则／已有结果>；验收 <真实命令或用户路径>。
交回：有前手补丁时，按原需求在当前版本验，不把前手改过的文件当作范围。已满足就交证据，不另改实现；还有差距只修余项。你负责最终验收，交版本、证据和未验项；卡住时注明接回入口。
```

### 离开键盘之前：下一步究竟在哪里执行？

| 你的需要 | 怎么选 | 开跑前核什么 |
|---|---|---|
| 换到手机指导，编译、设备或未提交改动仍在原电脑 | Claude Code 的 Remote Control 接回本机会话；Codex 也可连接原执行主机。换屏不等于任务已搬走 | 原主机保持在线且不休眠；确认打开的是原任务、同一工作区，不再启动第二个写者 |
| 本机要关机，任务只依赖可在云端取得的仓库和工具 | 直接把任务交给 Claude Code 云会话或 Codex Cloud 的执行环境 | 在目标环境核具体版本及必需输入，并实际走一次所需工具入口；缺本机专用设备就拆出该项待验 |
| 宿主已选好，但同一多步难题需要更长的一次请求 | 当前 Codex 入口提供时，可试 GPT-6.3 Astra Persistent；不因为要离开就换模式 | 给最终验收和成果位置。长回合不是定时器，也不证明主机断电后旧进程会恢复 |

一手（2026-12-25 核）：[Claude 本机遥控与云会话的区别](https://code.claude.com/docs/en/remote-control#remote-control-vs-cloud-sessions) · [Codex Cloud 工作环境](https://developers.openai.com/codex/cloud) · [Codex 留原主机或转移](../01-agents/codex.md#codex-remote-keep-or-transfer-host) · [Persistent 延长的是单次请求](https://openai.com/index/introducing-gpt-6-3-astra/)。这里区分能力，不是同题成本或质量排名；上述跨端组合本仓未试。

**在 Codex 先确认 `/goal` 实际开启的模式，再发长任务。** 桌面端可从模型选择器确认 GPT-6.3 Astra 的 Persistent（∞）；在 Codex CLI 0.180.0，当前会话提供 Persistent 时，先单独执行 `/goal`，必要时选择支持的模型，确认页脚显示 Persistent 后再发任务；`/persistent` 可切回固定推理档。直接输入 `/goal <目标>` 可能只作为普通消息发送，并没有新建可编辑的 Goal。对新输入，Persistent 不可用而旧 Goals 功能启用时，才走有独立 Objective、Status 等字段的旧目标菜单或创建目标的路径。不要按斜杠命令名称推定已设置跨回合持续执行。

一手（2027-01-01 核）：[桌面端两种模式](https://learn.chatgpt.com/docs/long-running-work?surface=app#persistent-vs-goal) · [CLI 0.180.0 模式选择源码](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/tui/src/chatwidget/model_command.rs#L146-L215)及[上游消息／Goal 分流用例](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/tui/src/chatwidget/tests/slash_commands.rs#L1109-L1170)。已读固定源码与测试，未运行客户端或模型。

**方案依赖某个工具才成立，就用 Agent 将要使用的入口做一次最小真实操作。** 例如在实际执行环境导出一件临时资产，再用目标应用读回；只看版本、配置或“已授权”不算跑通。失败时先补工具，或明确改走哪条路线、哪些验收仍未覆盖；不让 Agent 悄悄换回旧办法，再把结果算给新路线。现有验证已经覆盖该入口就直接复用，不给每项普通任务加预检。

[《雪线回波》的本机记录](../collaboration/demo-trial-20261117.md#第六批11-24换生产手段用-blender-重做枪手和雪山)里，任务说明写了 Blender 可用，但执行环境实际没有它，旧阶段只能沿用代码生成。后来装好 Blender，从封存版另开一轮：方向会话在同机位确认雪山更细，这一轮共约 39 分钟，改后整关帧时 P95 却从 16.8 ms 到 33.3 ms。这个单例说明要核**工具真的运行**，产物再同时验质量与性能（2026-11-24 核公开实测记录）。

**只有确实要委派时，再核任务与当前写者。** 主 Agent 保有共享决定和最终验收；实施者按交接的写域工作。从项目已有记录、原调用和实际工作区核对；本仓用 [TASKS](../collaboration/TASKS.md) 与 [local-jobs](../collaboration/local-jobs/README.md)，其他项目用自己的入口。表上没登记不能证明没有写者；归属不清先交回负责人确认。短任务保留交接消息即可，跨会话沿用[现有交接模板](../../templates/generic/.claude/skills/handoff/SKILL.md)，无需另造台账。

<a id="按依赖决定怎么拆"></a>

## 2. 拆工作，不拆掉主线责任

| 当前需要 | 先选 | 交回后谁继续 |
|---|---|---|
| 小改动、步骤共享大量状态 | 一位 Agent 连续实现 | 原主线完成检查与交付 |
| 独立查代码、日志或风险 | 一处小定位由主线直接查；独立调查可委派，只收结论和证据入口。必须禁止写入时，用实际只读的执行入口 | 主线核事实，再作共享决定 |
| 几项可独立写入的实现 | 每个写入面一个写者，需要隔离时用 worktree | 主线按依赖整合并验最终版本 |
| 持续互相协调、自主认领共享任务 | 原生能力不够时再试 Teams 等编排 | 仍指定完整目标的负责人 |
| 跨进程保存在途工具调用 | 确有缺口才评估耐久宿主 | 先核调用是否完成，再决定续跑 |

**“只读调查”不是权限设置。** 原生 Codex 子 Agent 沿用父回合沙箱；父回合要写而调查者必须不能写时，用另一个受限入口，先核其能读、不能写。不靠角色名或提示词做隔离。见[原生子 Agent 的权限边界](../08-multi-agent.md#51-codex-子-agent配置作用域先于人数)。

**先对齐接口、数据含义和失败行为，再并行写。** 交接只给目标、必要输入、写域、验收、结果位置与停点；指定基线时交已核 SHA，请实施者在首次判断或写入前核对。文件不同不代表决定独立；worktree 也不隔离端口、数据库、依赖或服务。若故障依赖原树尚未提交的修改或被忽略的样本，即使新树 SHA 相同，也要用原复现命令核它读到的输入；[Codex CLI 与 Claude Code 的建树差异及反例](../08-multi-agent.md#worktree-task-inputs)。Python editable 开发尤其要用测试的同一解释器核实际模块来源，避免在新树测到主检出；[命令、wheel 与 namespace 边界](../08-multi-agent.md#11-python-worktree确认测试实际导入哪份代码)按需读。

**后续任务真被依赖卡住时，先交能开工的最小产物，不等整个子任务完成。** 例如先交固定接口、样例数据和一个已过的最小测试，带上版本、已有检查和仍会变的部分；消费方核完就开工，替换时通知对方，主线仍按同一最终验收规则收口。只在已有职责和写域内试，按首个可用产物、消费方开工、最终通过三个时点看等待是否减少，费用记整个任务。

依据：[DeLM v3 作者对照](https://arxiv.org/html/2606.10662v3#S3.SS5)在 10 项选定长任务固定两代理实现，撤掉提前交付后，相对单代理的提速从 Astra 的 1.54 倍和 Opus 的 2.02 倍降为 0.98 倍和 0.93 倍；[Astra 整题费用](https://arxiv.org/html/2606.10662v3#S3.SS1)则从单代理 $9.01 升至两代理 $13.65。论文按模型运行时间统计且每个代理各交完整解；仅借先交可用依赖的做法，不能预计项目的实际验收时间或成本，2026-11-22 核原文，未在本仓采用。

**启用 worktree 后，先核它从哪一个提交开始。** 有指定基线时，首次回执用 `git rev-parse HEAD` 核起点；任务只要求包含某个上游提交时，用 `git merge-base --is-ancestor <必需SHA> HEAD`。若祖先检查返回 1，先用 `git rev-parse --is-shallow-repository` 确认是否浅克隆：即使两个 SHA 都能读到，必要父链未取全也只能记未证实，先在已有足够历史的审查检出核同一对 SHA。确认实际基线不符后，再保留现有改动、停相关写入并另建隔离树；不一律改用最新 main。不要根据错误树里没找到文件就改实现。

依据：[Hermes 使用者遇到旧锚点](https://github.com/NousResearch/hermes-agent/issues/146056)与[固定版的创建代码](https://github.com/NousResearch/hermes-agent/blob/aeb5a071069dbd85d85f2c8d44337f16df29d475/hermes_cli/kanban_db_workspace.py#L689-L704)。2026-11-21 在真实源码中调用创建函数：旧锚点创建成功但落后两提交，不包含指定的 [回归提交](https://github.com/NousResearch/hermes-agent/commit/26264afd174206eb3b2c5be3f4ea976a554c7a18)；按已获取的基线 SHA 另建时，祖先检查通过且找到该测试。验证的是起点与测试文件，不是测试运行或守护进程的接续。 另用本仓相隔两提交实跑 [Git 浅历史](https://git-scm.com/docs/shallow)边界：只取两端时关系检查退出 1，补齐中间历史后同一对 SHA 退出 0，实际 HEAD 未变。

已有 Git 和准备脚本够用就沿用。具体缺口才试 [Worktrunk 的依赖准备](../../experiments/worktrunk-ready.md)、[Portless 的端口与状态隔离](../../experiments/portless-state-isolation/README.md)或 [gh-stack 的依赖分支](../../experiments/gh-stack-submodule/README.md)。Teams 仍属实验功能，`/resume`／`/rewind` 不恢复 in-process 队员；普通具名子代理也可能互发消息，不能仅凭这一点选 Teams。

**依据**：[官方能力] [子代理与主循环](https://code.claude.com/docs/en/sub-agents#choose-between-subagents-and-main-conversation)、[Teams 比较与限制](https://code.claude.com/docs/en/agent-teams#compare-with-subagents)、[Pi Durable](https://earendil.com/posts/pi-durable/)，复核 2026-11-01；[使用反馈] [worktree 资料缺失](https://v2ex.com/t/1243449)，原核实 2026-10-26。工具试用范围与日期保留在对应入口，未比较整套编排的同任务收益。

## 3. 离开前，先看一次真实结果能否接回

**拿当前任务的第一个独立单元检查交接，不为测试制造中断或新建调度。** 用宿主已有且获准的运行入口，核以下三件事：

1. **工作确实执行。** 有本次工具返回、实际进程或新产物；只有 ready／running 标签不算。
2. **主线确实接收。** 结果回来后，主线实际读取产物和检查结果，作接收或返工决定；不是只看到通知、输入已送达或一句完成摘要。
3. **下一步确实开始。** 原目标还有剩余时，主线实际启动下一项实施或验收。保留原任务入口、版本和这一动作的证据，别把写下计划当已经续接。

只有前两项时，可把它当“一次后台任务已接回”；第三项尚无证据，就保留“持续自动续接未验”。本机需跨回合运行时，另核现有接收器／调度器是否保持工作、结果由谁接收；没有配置可用的触发入口就先按有人接回使用。不要靠不断发“继续”、重复派任务或增加权限补出一次伪无人值守测试。

恢复时按原入口查结果：

| 看到什么 | 先核什么 |
|---|---|
| 主会话退了，完成通知没回来 | 先查约定位置的固定产物和原写者，不凭成功恢复就重派 |
| 子代理列表只显示计时 | 打开原子代理详情，区分仍在运行、等待重试和已经失败 |
| 命令转入后台 | 留原 shell ID，等同一个进程的终态和退出码，不看外层 CLI 的退出码 |
| CLI 输出重定向到文件 | 留 stderr，核这是本轮新文件且内容完整；退出 0 不替代读回 |

[各工具的版本和复现场景](#接回故障的工具证据)按需查。Codex 侧聊不当作默认接回入口，关键结论和产物回原任务记录。

从另一台设备继续指导时，先区分[留在原主机与转移执行主机](../01-agents/codex.md#codex-remote-keep-or-transfer-host)。已有获准的 Codex app-server 和空闲原任务时，可用[原 UUID 非交互续接](../20-codex-long-horizon.md#codex-remote-resume-idle-thread)核一个剩余验收；不把这个入口当成关机恢复或自动唤醒。

<a id="旧写者状态未知时接收固定成果与接管旧树分开"></a>

需要换执行者时确认旧写者停止，再交同一写域。已正式交回的固定成果若允许独立接收，可以在新树审查整合；这不等于旧进程已退出，也不能跳过原任务明确规定的退出条件。跨宿主恢复用 [checkpoint-resume](../../templates/codex/.agents/skills/checkpoint-resume/SKILL.md)：在**接下来真正执行任务的工具**中读回目标 checkout、HEAD、未提交改动和最近一个有效产物。相同线程号或相同 HEAD 不保证未提交文件跟着过来。只有记录、没有新主机所需资料时，可先继续独立工作，缺资料的部分仍待恢复。[原会话、可移交工件和仅剩部分文件怎样分别接手](../research/frontier/coordination.md#resume-consumer-contract)。

**依据**：[宿主能力与边界](../08-multi-agent.md#21-启动与撤回后台不等于无人值守)，原核实 2026-10-15；[本仓状态实试](../../experiments/deepseek-superagent-receipt/README.md)，核实 2026-11-02：输入 delivered／read、assignment 与原任务完成分别处理（单轮接续案例见 §5）。

<a id="交出去什么收到后核什么"></a>

## 4. 接回产物，跑到真正的消费者

**接手的是已修好、只修了一部分，还是暂时验不了？** 先确认任务、版本，复用能判别原需求的结果。要求的行为已验证满足，就不另造补丁；前手只验证一条路径，就追原需求尚缺的路径；入口不可用则保留未验项。见[已有补丁上错改和错停的两组对照](../research/frontier/coordination.md#inherited-acceptance)。

1. 对原目标、保留行为和撤回项，核实际 diff、基线、结果提交及其他在途写域。跨目录补丁从[固定接收副本根目录应用](../08-multi-agent.md#patch-receiver-root)，别漏掉当前子包外的实现或测试。检查要求改动写域外的副本时，实施者交回失败输出和所需差量，由负责人确认归属，再同步或调整写域后返工，不删检查。
2. 看实际命令、退出码、原始输出、受检版本和环境；失败、跳过、零测试和未运行分开记。再按[产品承诺选最终入口与证据](verification.md#按产品承诺选证据)。要判断旧检查能否复用，或验交互下一轮、重启后读回，跟[实际消费者与差量检查](../20-codex-long-horizon.md#13-接收真实产物复用检查与消费者边界)，不只比检查器有没有改。
3. 当前宿主不能执行必需检查时，保留已验结果和未跑部分，把同一固定产物交给已有权限的合适环境补验；没有可用执行者就不算通过。只有实际观察到资源争用才错峰，不默认减并行或放宽超时。

<a id="接回之后走到当前目标的终点"></a>

## 5. 按原验收收口，不按回合收口

- **已回但未验收：** 当轮接收；有缺陷就向同任务给具体返工要求，不另派一份。
- **一个动作阻塞：** 留目标、原因和恢复条件，继续不依赖它的工作。
- **外部操作结果未知：** 按原请求查实际文件、提交或服务回执；已生效就只收结果，未知不重放；明确拒绝只停该动作，不换入口。
- **还有已授权的实施或验收：** 继续原目标；子任务结束不等于任务完成。
- **已满足全部验收：** 按授权交付。发布另回读实际目标与内容，CI 按该提交的真实运行报告；未查到运行记未确认，不用发布成功替代消费者验收。

**以下为按旧版步骤完成的真实接回与连续交付回执：**

| 旧版与实做 | 接回后验证了什么 |
|---|---|
| `b05cb560`：[Windows Bash 读者与云端接回](../../reader-tests/A-LONG-ROUTE-BASH-READER-20261113-u1.md)、[本机最终补验](../../reader-tests/A-LONG-ROUTE-BASH-READER-20261113-windows-final.md) | 原 108 个启动错误、8 项跳过；接回后修正相对 Bash 路径，最终同机四文件哈希与 `4564ed0c` 一致、Python 42 项和跨目录启动通过，缺 jq 的 1 项仍跳过。云端 POSIX 另验，不算 Windows 结果。[前置盘符任务](../../reader-tests/A-LONG-ROUTE-DRIVE-READER-20261112-u1.md#云端接回与实际采用2026-11-12-utc)范围不变。 |
| `fff2ea93`：[BMAD 组合补丁与消费者](../../experiments/bmad-migration-receipt/README.md#当前组合候选迁移后还要接着工作)，2026-11-11 | 按旧说明执行的两次 `memlog.py append` 都退出 0，却写回共享目录。主线补了从 `find.story_file` 定位各故事目录的指引，独立核读回；所测是合成迁移输入。 |
| `8b76f7db`：[离线门禁读者与接收](../../reader-tests/A-LONG-ROUTE-OFFLINE-READER-20261106-u1.md)，2026-11-06 | [03:33:12 UTC 回传](https://github.com/dbvv1/a1dbv/commit/f7ba71fca8d8461f889bca6cf685f8e2e17a38b5)，负责人 03:43 经既有定时检查启动接收，约十分钟（运行观察，非 Git 推断）。真实 npm 包的 Shell 阶段 10→8，自写脚本仍在；本机未跑完整 POSIX，云端定向 21/21、完整 20 阶段 551 例。[已采用](https://github.com/dbvv1/a1dbv/commit/39032d410abda40deeb8b162e9b01e28af54b9d0)，[当时托管运行查询](https://api.github.com/repos/dbvv1/a1dbv/actions/runs?head_sha=39032d410abda40deeb8b162e9b01e28af54b9d0&per_page=100)为 0。 |

其他只保留各自验收范围：[Memos](../../experiments/memos-reading-adoption.md)补了 raw Markdown 消费者，匿名路径部分验收、剩余产品 QA 取消（2026-10-25／31）；[Sphinx](../collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)负结果后纠正前提并继续 CLI 构建对比；[Foremerge 原任务](../collaboration/local-jobs/A-LONG-ROUTE-FOREMERGE-READER-20261101.md)的[读者](../../reader-tests/A-LONG-ROUTE-FOREMERGE-READER-20261101-u1.md)只验已返回结果的接收（2026-11-01），[两个文件已发布](https://github.com/dbvv1/a1dbv/commit/c735c8ed27334f2d4cc9218fece214fa8f83c41b)，托管 CI 未确认。更强恢复机制见 [20 §3–4](../20-codex-long-horizon.md#3-完成条件来自验收原文不能由总结重新定义)。

<a id="什么情况不值得继续拆"></a>

**不值得继续拆时就合回主线。** 共享状态多、交接反复或主线已接不完时，用一位 Agent 连续完成。看遗漏、返工和最终结果，不用代理数、调用数或运行时长算收益。

<a id="子代理分派决策树与落盘回执完整性校验"></a>

**反例：回执字段齐全，也可能什么都没交。** 本仓实测（2026-12-25）：给[旧页的 Python 验收器](https://github.com/dbvv1/a1dbv/blob/0043240048adfc4687f396b9080f522f343ca434/docs/decisions/long-tasks.md#子代理分派决策树与落盘回执完整性校验)传入空产物、空检查、错误基线且列明验收未跑，它仍输出 `accepted: true`、退出 0。因此不再把它当验收入口。原任务明确要求的产物缺失，就记“未交付”；不要与已有版本满足原需求、因此无需再改实现混淆。两者都按[第 4 节](#4-接回产物跑到真正的消费者)验实际入口，不验回执格式。

## 接回故障的工具证据

- **Claude Code 后台通知未写入历史前退出会丢失**：不可丢的子任务结果必须直接落盘到约定路径，通知只传路径与版本。Linux 下复跑 Claude Code 2.1.329 [公开四组对照](https://github.com/anthropics/claude-code/issues/111391)：主进程在后台 `SendMessage` 或完成通知仅入队时被强杀，恢复会话后两条入队消息均未重放，仅终止前已写入历史的记录得以保留（2026-11-21 复跑）。
- **Claude Code 父列表只显示计时不代表子代理卡死**：重派前先点进子代理详情核状态。[使用者对照](https://github.com/anthropics/claude-code/issues/96231#issuecomment-7054371849)显示 2.1.330 子代理遇 429 等待重试时，详情页有倒计时而父列表仅显示计时（2.1.301 详情也只转圈）。
- **`claude -p > file` 重定向必须核新文件完整性，不能只看退出码 0**：保留 `stderr` 并校验输出非空且对应本轮请求。Linux 复跑将 `stdout` 指向 `/dev/full`（模拟 `ENOSPC`）时，2.1.329 静默退出 `0`，2.1.330 才报错退出 `1`（见 [2.1.330 发布说明](https://github.com/anthropics/claude-code/releases/tag/v2.1.330#whats-changed)，满 NFS 除外）。
- **OpenCode 前台等待超时转后台后，按原 shell ID 收子进程退出码**：OpenCode 2.3.1 前台超时后外层工具状态可标为 `completed`、外层 CLI 也可退出 `0`，而原 PID 仍在运行或最终退出 `7`；必须跟踪原 shell ID 的终态（见 [2.3.1 发布](https://opencode.ai/changelog/v2.3.1)与[上游用例](https://github.com/anomalyco/opencode/blob/v2.3.1/packages/core/test/tool-shell.test.ts#L1442-L1545)，2026-11-21 实跑）。
- **Codex CLI `/side` 仅作临时支线，不充当恢复入口**：回主线前把结论与产物路径写回主任务记录。0.167.0 侧聊为临时态；0.171.0 虽默认开启 TUI workspace，但不满足本机全屏与已存历史条件时仍退回临时侧聊（见[旧版回放案例](https://github.com/openai/codex/issues/62649)、[0.171.0 发布](https://github.com/openai/codex/releases/tag/rust-v0.171.0)与[存储选择源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/tui/src/app_server_session.rs#L1372-L1394)）。
