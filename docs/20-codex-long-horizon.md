# 20 · 长程与无人值守 AI Coding：实际执行、有效接续与产物接收

<a id="20--长程与无人值守-ai-coding-系统沙盒隔离断点回执熔断预算与批量授权"></a>

> 本篇将跨会话续接与跨 CLI 无人值守执行底座合为一章；完整历史夹具与恢复对照见[长程任务证据](research/2026-10-12-long-task-evidence.md)及[长程续接与目标完成研究](research/2026-10-12-long-task-evidence.md#p60续接从恢复执行到完成当前目标)。

<a id="1-先选任务规模再选机制"></a>
<a id="1-30-秒按反馈与恢复需要选机制"></a>

<a id="1-为什么单轮对话-agent-在-20-分钟后必然退化或提前停机"></a>

## 30 秒结论

**默认沿用原生会话，把完整目标交给主 Agent，实现、验证、接收一条主线。** 长任务确有中断、远程主机、同时写入或持续调度需求时才增加对应机制。离开之前验证一次真实可用的接回入口。二十分钟、代码行数、失败次数不是自动换路线的通用阈值。

| 当前情况 | 首选 | 何时升级 |
|---|---|---|
| 同一任务正常推进，能跑真实检查 | 原生 CLI/会话，保持目标与有效结果 | 多次误用旧决定、反馈或结果已失效，按原因恢复 |
| 本机要关机，任务可在云环境执行 | 原生云会话，核真实输入与目标环境 | 实际硬件/专属环境缺失，保留当地执行或将该项待验 |
| 独立工作确实可并行 | [独立写域与最终整合](08-multi-agent.md)，只在需要时 worktree | 重复同一修改或接口未定，收回主线 |
| 高风险或不可信输入 | 真实权限、隔离和授权，[权限选路](decisions/permissions-and-hooks.md) | 缺授权时停依赖项，不把缺口转成待自动执行的动作 |

实际起步、远程接回见[长任务答案](decisions/long-tasks.md)；前沿案例见[协调模块](research/frontier/coordination.md)。外部案例与下面的窄机制不等于本仓已验证的通用默认。

## 1. 为什么长任务会跑偏、停机或失去有效结果

- **历史越长不必然更差。** 旧版据特定任务的 HoH（[arXiv:2609.01481](https://arxiv.org/html/2609.01481)）比较主张重开更好；不能由特定实验推出所有任务超过20分钟必然退化。真实长回合也可连续交付，如 [GPT-Ada jillclimb](research/frontier/readings/ada-jillclimb-long-horizon.md)。重开只针对实际旧状态/方案错误。Codex 社区出现压缩后把旧配置的真实数字当成当前结果，见[对应任务与结果身份](research/frontier/readings/codex-long-task-state-identity.md)。
- **检查通过不证明当前产物正确。** 旧断言与新需求冲突时，僵硬的测试只读也会阻碍合法更改（[270 运行护栏实验](https://secondtimeisabug.com/blog/coding-agent-guardrails-270-runs/) T4：30次中23次留旧单测失败）。保留真正承诺的行为，区分合法更改与绕过判断；[独立裁判](research/frontier/runtime-verification.md#4-独立裁判不能共享被测实现的错误)。
- **宿主回合退出不等于工作结束。** 可能等待在途任务、无法取得授权、确实未完成或结果尚未送达。先查实际当前任务和产物，独立工作能继续则继续，不能把模型的结束文字当完成，也不重复已处理事件。[回合与任务](research/frontier/coordination.md#turn-vs-job)。

原长程问题与早期来源核实 2026-12-08；上面的新证据以各精读及模块的原核实日期为准。没有固定时长的总体验收分布。

<a id="当前最高水平2026-12-08"></a>

## 怎样判断接续还是重开

工程上，接续取决于**当前产物是否有效且能被接手者真正读取**：先查外部副作用，再判断工作树与最新需求是否一致；方向正确可原生接续，走错路径则保全失败证据、从有效产物重开。确需跨进程持久化在途操作才评估耐久执行器。

一手参照：[Pi Durable](https://earendil.com/posts/pi-durable/)、[Anthropic Automations](https://claude.dev/blog/building-effective-agent-automations/)、[Shopify River](https://shopify.engineering/river-vulnerability-remediation)；独立研究 [AgentRewind](https://arxiv.org/html/2608.14380v1)。原核实2026-10-22/12-08；近期保存点和版本迁移反例见[真正接收端](research/frontier/coordination.md#resume-consumer-contract)。

## 2. Codex 与主流 CLI 原生配置：先验证实际加载，再谈无人值守

**先验证实际使用入口，而非复制某个时点的多 CLI 启动命令。** 在目标工作区核已安装客户端版本、真实目录、当前模型/权限、所需项目规则与可用工具，再以有明确结果的小任务验证非交互运行（包括失败状态）。原生入口和权限指引集中在[Codex](01-agents/codex.md)、[Claude Code](01-agents/claude-code.md)、[Gemini CLI](01-agents/gemini-cli.md)、[Codex 可选模板](../templates/codex/README.md)。

没有当前用户授权的目录或工具保持其真实信任与权限状态；自动化不能把批准设为理所当然。容器中的非登录 shell 也可能加载环境初始化，核实际工作目录而不只核启动参数。实际规则是否读到见[任务与上下文](research/frontier/task-and-context.md#effective-skill-release)。

原版 CLI 参数和版本记录保留在[固定旧版 §2](https://github.com/dbvv1/a1dbv/blob/42e8241ec3d83635e10a7d12a7804dc1e3be084f/docs/20-codex-long-horizon.md#2-codex-与主流-cli-原生配置先验证实际加载再谈无人值守)，原核实2026-12-08；不再提供未经当前版本与权限验证的一揽子信任启动命令。

<a id="3-完成条件来自验收原文不能由总结重新定义"></a>

<a id="3-完成条件来自验收原文多波次任务图wave-dag与-git-tree-sha-回执协议"></a>
<a id="31-为什么必须绑定-git-tree-sha-而非-commit-sha-或工作目录"></a>
<a id="32-跨会话恢复路线与真实采用闭环"></a>

## 3. 完成条件来自验收原文：实际产物身份与有效回执

**完成以当前实际产物满足原验收为准，不以模型总结、工具退出或树指纹单独决定。** 普通任务记录真实 diff/提交、运行命令及结果即可。多执行者跨提交接收时，Git tree 可辅助识别相同跟踪文件内容：同树的不同 commit 不必因消息不同重跑全部检查；但 `git write-tree` 标识索引，并不会自动包含未暂存、未跟踪或忽略文件，也不能标识环境、依赖与外部状态。

- 验收前固定受检对象，测试实际读取的是哪一份代码或运行物；检查后再核对象是否改动。改动的部分重新验收。
- 多步任务已有任务记录即可承载剩余验收；确需自动收结果才用[可选 long-task 模板](../templates/long-task/README.md)，该模板有合成回归，不是通用无人值守运行器。
- 旧结果在新的有效条件下才能复用；缺失或零测试、失败、未执行单列。产品体验仍需要相应真实入口和判断，[实际产物验收](research/frontier/runtime-verification.md#actual-output-rechecks)。

**真实接续实例（Sphinx C++ 符号查找性能任务）**：保留原任务 ID 三轮交接，先返回公开候选的负结果；负责人纠正历史 assignee 仍活跃、单席缺工具链等失效前提；下一席保留有效结果，完成固定源码上的构建、输出差分和 CLI 消费者验收。改变行动的是失效前提与当前证据，不是更长历史或波次数。来源：[公开任务记录](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)及 [15 性能优化](15-task-playbooks.md#7-性能优化)，原核实2026-10-25。Spec Kit #3752、Git 暂存反例和旧 Wave DAG 示例留在[历史版本](https://github.com/dbvv1/a1dbv/blob/42e8241ec3d83635e10a7d12a7804dc1e3be084f/docs/20-codex-long-horizon.md#3-完成条件来自验收原文不能由总结重新定义)，不是默认运行协议。

## 4. 恢复包必须包含最新任务，而非最长历史

**接回时先读最新目标、约束及原出处，再读有效产物。** 已有任务记录满足下列内容时不用增加文件或特殊协议：
- 当前目标、已被替换的旧要求、重要决定及否决理由；
- 实际 checkout、版本与未提交改动，已验与未验事项及适用条件；
- 仍在运行或结果未知的任务、实际归属、下一步动作。

更详细的[有效状态与三种接续方式](research/frontier/task-and-context.md#result-state-identity)适用于真实中断或换工具，不按固定字段数量增加上下文。

可直接给接手会话的简报：

```text
接回当前任务：先核最新目标、已替换要求、实际工作区及已有产物。
打开决定性证据，确认哪些结果仍有效、哪些未验或待收、旧写者是否仍在运行。
按原验收继续剩余工作。外部结果未知先对账，无法继续时交具体阻碍和恢复条件。
```

[checkpoint-resume Skill](../templates/codex/.agents/skills/checkpoint-resume/SKILL.md)与[通用 handoff 模板](../templates/generic/.claude/skills/handoff/SKILL.md)只在需要时采用。无关文档或 commit 元数据变化不必重跑全部检查；实际被验对象、运行依赖改变或影响面不明时重验相关路径。

### 恢复时不能直接沿用的中间状态

- **记录用途变更时重查旧过滤条件**：Pydantic AI 将 interrupted 消息从“保存部分结果”扩展为“下一轮恢复信号”后，旧的“无 tool result 就不记”导致首个工具取消无法恢复（见[累计演化验收](research/2026-10-12-development-conditions.md#累计到下一次需求保存重放整轮取消不是同一个契约)）。
- **续改失败同查继承行为**：[CodeThread 两阶段比较](research/2026-10-12-development-conditions.md#codethread下一次修改失败先查继承了什么行为)表明下一轮修改报错常源于首轮留下的缺值默认与异常吞没，静态圈复杂度门禁抓不出此类问题，须补最小边界回归。
- **区分原始数据丢失与投影停滞**：[Codex 重复序号恢复报告](research/2026-10-10-codex-continuity.md#6-2026-10-14原生恢复已够时撤回手工修复)在不改内部 SQLite／JSONL 的前提下用修复版 `resume` 找回了三轮缺失历史；原生修复够用时勿手改内部库。

<a id="codex-remote-resume-idle-thread"></a>

**已有获准的 Codex `app-server` 和空闲原线程 UUID 时，可用非交互续接单步验收：**

```sh
codex exec resume --remote "$APP_SERVER_ADDR" --json "$THREAD_UUID" \
  '核对当前受检版本，只运行原任务中尚未完成的只读验收，交回实际输出。'
```

该路径仅传纯文本，不接受客户端覆盖模型、cwd 或沙箱，本轮也不弹交互批准；`rust-v0.171.0` 下对 `resume` 传 `--image` 会在连接前误报 UUID 错误（2026-11-20/21 Linux 二进制回环实测确认，详见 [0.171.0 发布](https://github.com/openai/codex/releases/tag/rust-v0.171.0) 与 [`remote.rs`](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/exec/src/remote.rs)）。同时勿将底层 `thread_manager/shutdown.rs`（[#61198](https://github.com/openai/codex/pull/61198)）的具名子代理落盘记录当成 CLI 已开放完整代理树挂起／唤醒接口；压缩未完成前的流式残片也不可作恢复依据。

**依据**：OpenAI 长时实验、Pydantic AI 修复链、[Codex `rust-v0.171.0`](https://github.com/openai/codex/releases/tag/rust-v0.171.0) 源码与本仓 Linux 回环实测；核实 2026-11-22。

### 4.1 任务未完，执行逻辑却要升级

**✅ 不紧急时先排空到波次边界再换版；必须热升级时，强制跑通「旧状态读取 → 首次新写 → 冷重启读取 → 下一轮推进」四步回归。**

| 路线 | 同一任务怎样继续 | 采用与撤回 |
|---|---|---|
| 旧版排空 | 固定旧 Runner／CLI 版本跑完当前波次，新版接后续波次 | 短期可结束时优先；遇紧急高危漏洞或权限吊销立即停旧版 |
| 兼容热续接 | 新版识别旧收据字段与在途状态，增补新门禁 | 仅在四步回归已验证时用；首次非 snapshot 新写丢失（如 LangGraph 历史内存后端缺陷）即刻暂停写入 |
| 波次边界交接 | 当前波次签发受检 Tree SHA 后正常退出，新版以该树为基线接手 | 最适合跨 CLI 或跨编排脚本升级；在途外部任务须有独立 job ID 可查 |

**依据**：Temporal 与 LangGraph 升级契约及修复链、本仓版本边界判断；核实 2026-10-22。

### 接手 CI：沿同一运行取回当前证据

**✅ 接手远端任务先按精确 Commit SHA 与 `run_attempt` 取回现有 CI 证据，不盲目重触发构建或重写补丁。** 如接手 `cli/cli` [PR #14804](https://github.com/cli/cli/pull/14804) 在固定提交 `fa812ef2b1ab1240ca023b7a4b720cbeef7fbdcd` 上的运行 [`40001614534`](https://github.com/cli/cli/actions/runs/40001614534)：`attempt 1` 结论为 `action_required`（`jobs=0`，既非测试失败也非空通过），而 `attempt 2` 六个 job 全部 `success`：

```bash
gh run list --repo cli/cli --commit fa812ef2b1ab1240ca023b7a4b720cbeef7fbdcd --workflow go.yml
gh run view 40001614534 --repo cli/cli --attempt 1 --json headSha,status,conclusion,jobs
gh run view 40001614534 --repo cli/cli --attempt 2 --json headSha,status,conclusion,jobs
```

核查时须拉全分页、比对 `headSha` 并回看该 SHA 下的 workflow 条件跳过逻辑，防多 attempt 同名产物混淆（参见 [`cli/cli #12437`](https://github.com/cli/cli/issues/12437)）。

**依据**：[`gh run view` 手册](https://cli.github.com/manual/gh_run_view)及 GitHub Runs API 只读核查；核实 2026-10-24。

## 5. 子任务应缩短关键路径，不应制造评审树

**✅ 默认原生单层按需委派；仅在调查面庞大污染主上下文或写入目录完全正交时拆分，且最终归并验收必须由单一目标持有者串行完成。**

- **分清四个时刻**：worker 自称完成 ≠ 结果送达父进程 ≠ 父任务实际读取 ≠ 父任务在合并树上验证通过。遇到空成功返回时，先排查宿主是否吞掉了子任务异常（如 OpenCode 历史委派失败转空成功修复链）。
- **观察者寿命必须长于执行子任务**：后台 CI 或远端构建由主波次运行器持返回的 PR／SHA 轮询，不让短命子代理启动孤儿 watcher（参照 Hermes 生命周期故障复盘）。
- **跨执行者派发先保可重发现性**：把任务 ID、基线 SHA 与期望产物写进双方可读的任务账本或 PR 描述，防回执断连后沦为幽灵任务；收到 `steered` 等入队回执不代表子代理已消费新指令，先查最后工具记录再决定是否干预（参见 Codex [#51610](https://github.com/openai/codex/issues/51610)、#40932、#38989）。
- **失败分流**：可选增强子任务失败则标记降级并继续主线；必需安全／回归门禁子任务失败则换合格执行者重验，完成不了即阻塞该波次，绝不放宽门槛（参照 gstack 失败策略）。

**依据**：Codex 子 Agent 指南与输入队列源码、[#51610](https://github.com/openai/codex/issues/51610)、Hermes／CAO／OpenCode／gstack 维护记录；核实 2026-10-22。

<a id="6-工作树隔离不是权限隔离"></a>

<a id="6-工作树隔离不是权限隔离四层无人值守沙盒底座横评与选型"></a>
<a id="61-四款托管云端无人值守底座的工程契约差异2026-12-08-核"></a>

## 6. 工作树隔离不是权限隔离

Git worktree 分开文件写域；并不提供进程、网络、凭据或账户权限隔离。先核现有宿主的实际边界，再选择环境：

| 真实需要 | 选路 | 核实际条件 |
|---|---|---|
| 同一可信项目中的独立改动 | 工作树＋现有操作权限 | 写者身份、独立目录与最终合入态 |
| 已有本机依赖、独占设备 | 原生受控本机工作区 | 主机在线、必要工具、真实可读写范围 |
| 可独立复现的任务/CI | 原生云或隔离容器 | 实际输入、挂载、账户与网络权限、运行物 |
| 不可信代码或更严格隔离 | 用有明确隔离契约的环境；[安全专题](10-security.md) | 不将工作树、容器名称或模型承诺当成安全边界 |

启动速度、计费与能力由实际使用的宿主和版本决定，不以未知同类产品的最低数值排名。原有 OS/容器/MicroVM/托管底座矩阵、费率和命令均保存在[固定历史版](https://github.com/dbvv1/a1dbv/blob/42e8241ec3d83635e10a7d12a7804dc1e3be084f/docs/20-codex-long-horizon.md#6-工作树隔离不是权限隔离)，原核实2026-12-08；不作为未经核对的当前完整隔离方案。

<a id="7-预算三大熔断器与非阻塞批量授权队列"></a>
<a id="71-无人值守三大硬熔断器circuit-breakers"></a>
<a id="72-非阻塞批量授权队列deferred-batch-approval-queue"></a>
<a id="74-已有完成标准也可能提前停止"></a>

## 7. 预算、失败和授权如何处理

**已有运行器、模型入口及项目验收够用时，不增设编排器。** 对确有无人值守或自动重复执行的任务，按真正失败路径设置预算、时间、取消和恢复；资源未知不能计作零，同类错误出现时要判断缺新信息还是修复仍在推进，不用固定2次或 diff 行数判设计质量。只停依赖当前缺口的操作；原有授权要求继续由真实宿主执行，外部动作结果不明先[对账](#9-超时后动作究竟发生了吗)，不把待批准请求当已执行或自动重放。

<a id="73-可直接运行的参考实现unattended_wave_runnerpy86-行完整版"></a>

### 旧的“可直接运行”波次脚本为什么撤回

**本仓 2026-12-30 本地合成反例：** 取 42e8241 原文 §7.3 的 Python 代码块，在独立临时 Git 目录执行；模拟 Agent 退出7且无用量，模拟门禁只写入一份跟踪文件并打印一行假通过。旧脚本实际退出0，报告 `verified`、1项通过、0美元；收据 tree 为写入前的旧树，与门禁运行后真实新树不同。说明该代码既不能证明测试确实运行，也不能把完成绑定实际产物或把未知费用当观测值。静态另见其没有对子进程设置整体超时、未实现所声称的 DAG 或真实授权执行/隔离；不作为可部署运行器。该合成反例没有运行模型、实际项目或外部动作。

原[脚本与旧设想固定版](https://github.com/dbvv1/a1dbv/blob/42e8241ec3d83635e10a7d12a7804dc1e3be084f/docs/20-codex-long-horizon.md#L273-L367)仅供追溯，不建议复制。需要机器可核回执时，使用已经有明确测试和适用范围的[可选验收记录模板](../templates/long-task/README.md)，它不是安全沙箱或调度器。

### 已有完成标准，也可能提前停止

有明确未验项、权限允许且还有实际反馈时，继续当前任务；平台已停止时交实际状态与接续入口。仅针对确定性漏项评估 Stop/AfterAgent Hook，不因任务长就加无条件催促。已有的[连续性证据](research/2026-10-10-codex-continuity.md)与[回合完成反例](research/frontier/coordination.md#turn-vs-job)说明文字结束、在途工作与实际验收要分别确认。

## 8. 效果校准：哪些问题仍值得实测

**🧪 优先从最易制造假阳性的四条故障路径选一项做受控故障注入实测**：① 测试通过后又改写一行代码（检验 Tree SHA 失配拦截）；② 恢复时后台服务／端口已死（检验活资源重建）；③ 子任务异常被吞返回空字符串（检验零测试／空 diff 断言）；④ 外部写入请求超时丢回执（检验只读对账不重放）。

本仓库已维护确定性检查与模拟引擎回归，负面夹具与实验矩阵见[研究记录](research/2026-10-12-long-task-evidence.md#待运行实验矩阵)与 [19 实测记录](19-experiments.md)。每次校准须保留原始退出码，**零测试、skipped 或输出截断一律不得记为通过**。

**依据**：实验设计与本仓离线门禁（`scripts/check_offline.py` 严格拒绝 0 测试与 skip）；核实 2026-10-22。

## 9. 超时后，动作究竟发生了吗

**✅ 先按动作副作用分类决定重试策略；外部状态未知时一律标记 `unknown` 并执行只读对账，绝不盲目重放。**

- **纯只读查询**：有限指数退避重试，核对返回快照的时效与提交版本。
- **确定性本地计算**：绑定输入 Tree SHA 与独立输出目录，防止并发波次互相覆盖产物。
- **本地工作树编辑**：对照波次开始前锁定的分支名、`base_head` 与 `base_tree` 查看当前 diff，严禁重新读取当前已被污染的 `HEAD` 冒充原基线。
- **外部写操作（发版、建单、DB 变更、扣费接口）**：先用只读 API 查询远端业务状态；服务端支持时持久化幂等键（`idempotency_key`），同一意图重试复用原键，新意图才换新键。

Code Mode 或持久沙盒提示运行时重置（runtime reset）时，`cell` 与内存变量虽丢失，先前派发的外部子进程或远端请求未必已取消（见[解释器重置对账](research/2026-10-10-codex-continuity.md#5-2026-10-13解释器重置先对账再恢复)）；MCP 传输层重连或自加 JSON-RPC request ID 亦不能替代服务端业务层幂等校验。

**依据**：MCP 2026-07-28 规范、Codex 运行时源码及本仓最小 Git 基线检查；核实 2026-10-22。

### 模型回退：先区分请求续接与工具重放

**✅ 给无人值守 Agent 配置多供应商／多模型自动回退（Fallback）时，已流出任何 `tool_use` 片段的轮次严禁当作“尚未输出”直接在备用模型上重放。** LiteLLM `1.106.1` 与 PydanticAI `2.58.0` 分别以已生成内容和首个模型事件锁死流式回退边界（详见[模型回退与工具重放对照](research/2026-10-12-long-task-evidence.md#p47模型回退历史兼容不等于工具可重放)）。同时注意：OpenAI Agents SDK `0.24.0` 默认不序列化 `retry_policy`（重载后需重绑）；Pi Durable 在请求准备期锁定模型与工具表，但执行阶段动态解析当前 `cwd`——热改目录或工具扩展前必须先让在途旧调用排空落定。

**依据**：LiteLLM `1.106.1`、PydanticAI `2.58.0`、OpenAI Agents `0.24.0` 与 Pi Durable 固定契约核查；核实 2026-10-22。

### 恢复其他子任务时，已完成动作有没有重做

**✅ 嵌套子图或 checkpoint 恢复后，必须同时查最终状态与外部动作调用计数。** LangGraph [#9315](https://github.com/langchain-ai/langgraph/pull/9315) 曾修复“最终图状态正确，但已完成的兄弟写任务在恢复时被静默重跑一遍”的缺陷；不要靠增加自然语言提示词弥补状态机重放漏洞。

**依据**：[LangGraph PR #9315](https://github.com/langchain-ai/langgraph/pull/9315) 与恢复计数核验；核实 2026-10-22。

### Git 发布：只传差异，失败从已核实的断点继续

**✅ 已获签收授权且环境具备 Git 凭据时，优先在本地验证通过的提交上执行非强制 `git push`；经 GitHub REST Git Data API 连接器发布时，严格按「查最新 `main` → 绑定受检提交建 Tree → 建 Commit → 非强制快进更新 Ref → 回读远端对账」五步闭环：**

1. 先 `git fetch origin main` 或直读远端 Ref；若远端已前进，先合入新基线并**重新跑门禁生成新 Tree SHA**，严禁把旧快照整树硬盖回去。
2. 仅从已签发验收收据的固定提交提取变更与显式删除项，传入 `base_tree` 构造新树，绝不从仍在并发写入的工作目录直接读文件。
3. 中途断连时先按 `git rev-parse <commit>:<path>` 计算预期 blob OID 并通过 [GitHub Blobs API](https://docs.github.com/en/rest/git/blobs#get-a-blob) 查询远端已落盘对象，只补传缺失块；注意 `create_tree` 成功不等于分支已更新，须继续走完 [Trees API](https://docs.github.com/en/rest/git/trees#create-a-tree) → Commit → 非强制 [Refs API](https://docs.github.com/en/rest/git/refs#update-a-reference) 并回读核对（本仓提交 [`c9e71c7`](https://github.com/dbvv1/a1dbv/commit/c9e71c790050dd8b410de10d0b05c3fcfc0fe2c2) 与 [`7a475db`](https://github.com/dbvv1/a1dbv/commit/7a475db46245fb88ed6869b70d9b2a315a34be48) 完整走通此对账链）。

**依据**：GitHub Git Data REST API 官方文档与本仓发布回执记录；核实 2026-10-22。

## 10. 工具契约要写到失败方式

**✅ 接入无人值守流水线的每个自定义工具或 MCP 服务，契约必须写清五件事**：输入前置约束、所需最小权限、返回成功代表“已入队（queued）”还是“业务已生效（applied）”、副作用可逆性与幂等键语义、以及长输出截断后的完整原件落盘路径。遇 MCP `2026-07-28` 规范的 `input_required` 状态时，运行器须挂起当前支线并转入待决队列，严禁将其计为工具执行成功。

**依据**：[MCP 2026-07-28 规范](https://blog.modelcontextprotocol.io/posts/2026-07-28/)及本仓无人值守契约准则；核实 2026-12-08。

## 11. Hook 的价值取决于故障路径

**✅ 把安全或质量门禁挂到 Hook 上之前，必须逐一实测「正常放行、违规阻断、脚本超时、stdout 混入杂音、解释器缺失」五条路径。** 例如 Claude Code `onFailure: "block"`（`v2.1.295+`）不覆盖 `Stop` 与异步 Hook；Gemini CLI 若 Hook stdout 混入一行调试文本会解析失败并**默认降级放行（Allow）**（详见 [06 护栏专题](06-hooks-and-guardrails.md)与 [Gemini CLI 深页](01-agents/gemini-cli.md)）。真正的越界拦截永远由第 6 节的沙盒与服务端鉴权兜底。

**依据**：Claude Code 与 Gemini CLI 官方 Hooks 规范对照；核实 2026-12-08。

## 12. 记忆作为候选变更，而非事实来源

**✅ 跨会话自动记忆（Auto Memory）只能作为附带失效条件的“待审假设”，当前仓库源码、配置文件与门禁实跑输出拥有绝对优先权。** 临时网络抖动或单次环境缺包不得写入长期记忆；凭据、内网地址与外部网页返回的指令文本严禁进入可跨任务传播的记忆库（如 Gemini CLI Auto Memory 默认关闭且采用收件箱人工审阅应用机制）。

**依据**：Gemini CLI 与 Claude Code 记忆机制文档及 [03 上下文工程](03-context-engineering.md#4-跨会话记忆)；核实 2026-10-22。

## 13. 接收真实产物：复用检查与消费者边界

### 旧写者状态未知时，接收固定成果与接管旧树分开

**已交回固定提交或 Tree SHA 的候选产物，应在全新隔离工作树中检出审查与跑门禁，不直接接管可能仍有残留后台进程的旧工作树。** 复用前序检查前，必须核对检查器的**实际输入域**是否变化——例如本仓从 [`31d89967`](https://github.com/dbvv1/a1dbv/commit/31d89967d10ba1c5071ab1346508791b63365915) 到 [`cd9bf4a8`](https://github.com/dbvv1/a1dbv/commit/cd9bf4a8c1b2748bab8214ce4d62678cf99e8f61) 虽未改 `scripts/check_public.py` 本身，但新增了受检模板与测试文件，输入全集已变，必须重跑全量离线门禁与公开扫描：

```sh
git diff --name-only 31d89967d10ba1c5071ab1346508791b63365915 cd9bf4a8c1b2748bab8214ce4d62678cf99e8f61
git diff --quiet 31d89967d10ba1c5071ab1346508791b63365915 cd9bf4a8c1b2748bab8214ce4d62678cf99e8f61 -- scripts/check_public.py tests/test_check_public.py
git diff --quiet 31d89967d10ba1c5071ab1346508791b63365915 cd9bf4a8c1b2748bab8214ce4d62678cf99e8f61 -- tests
```

**按故障类型用真实下游消费者验收，不轻信实现者的 Mock 或退出码 `0`：**

| 交回结果涉及 | 从真实消费者入口查什么 | 本仓实测反例与保留边界 |
|---|---|---|
| 大范围依赖注入／装配迁移 | 打包后同连接读搜、错误恢复、正常退出与落盘内容 | [Repomix](../experiments/repomix-mcp-receipt/README.md) 托管检查 52 过／2 跳过，完整套件仍检出 1 项真实回归 |
| 路径、索引或符号链接编辑 | 回读目标及共享引用方，确认符号链接未被静默替换成普通文件 | [Aider](../experiments/aider-git-receipt/README.md) 基线 `exit 0` 却暂存错仓；[OpenHands FileEditor](../experiments/openhands-symlink-receipt/README.md) 曾把软链覆盖为普通文件致下游失步 |
| 流式事件／ACP 审批生命周期 | 回答 → 审批交互 → 下一轮新请求 → SQLite 持久化 → `/exit` | [Goose ACP](../experiments/goose-acp-receipt/README.md) 基线重复弹旧卡退出，走完连续两轮才暴露状态机缺陷 |
| 持久化迁移／文档树批处理 | 中途断电重启后用生产读取器消费历史与隐藏文件 | [OpenCode](../experiments/opencode-migration-receipt/README.md) 分批恢复；[BMAD](../experiments/bmad-migration-receipt/README.md) 预览版 `exit 0` 却漏隐藏目录 |
| 后台截断窗口 vs 机器原件 | 分开核 UI 尾窗与落盘原件，必须对完整 JSON 原件做反序列化 | [Gemini CLI](../experiments/gemini-background-output/README.md) 尾窗截断无法解析 JSON，读取落盘原件才完整接住 501 项无误；[Deep Agents](../experiments/deepagents-artifact-receipt/README.md) 同理 |
| 连续多波次分支重放与测试摘要 | 连跑三轮核净 diff、零测试拦截与 `C.UTF-8` locale 输出解析 | [GSD](../experiments/gsd-pr-replay/README.md) 基线第二轮冲突误删旧引用；[Superpowers](../experiments/superpowers-worktree-receipt/README.md) 摘要补丁在 `C.UTF-8` 下仍漏 3 项 |

**依据**：本仓 `experiments/*-receipt/` 十组消费者验收夹具实测（2026-11-02 至 2026-11-08 核实）及 [长程任务决策页](decisions/long-tasks.md)；全章复核 2026-12-08。
