# 20 · 长程与无人值守 AI Coding 系统：沙盒隔离、断点回执、熔断预算与批量授权

> 本篇将跨会话续接与跨 CLI 无人值守执行底座合为一章；完整历史夹具与恢复对照见[长程任务证据](research/2026-10-12-long-task-evidence.md)及[长程续接与目标完成研究](research/2026-10-12-long-task-evidence.md#p60续接从恢复执行到完成当前目标)。

<a id="1-先选任务规模再选机制"></a>
<a id="1-30-秒按反馈与恢复需要选机制"></a>

## 30 秒结论

- **✅ 默认做法**：单次执行超 20 分钟或脱离人工盯屏的长程任务，采用「**外层受控沙盒 + 多波次任务图（Wave DAG）+ 绑定 Git Tree SHA 的确定性验收回执 + 三大硬熔断器 + 非阻塞批量授权队列**」。让每个波次从干净产物和外置计划启动，只以门禁脚本退出码与受检树指纹判定完成；高危外部副作用压入队尾由人类一次性签收。
- **⛔ 反模式与撤回条件**：严禁在宿主机裸奔开启 `--yolo`／`--dangerously-skip-permissions` 过夜；严禁靠单会话无限续聊硬撑多小时重构；严禁在外部写操作超时结果未知时自动盲目重放，或把测试退出码 `0`（实则 0 用例执行／删测求绿）当成验收通过。若引入重型编排器后返工与维护开销高于原生 CLI + 轻量波次脚本，立即撤回外层框架，仅保留确定性门禁与 Tree SHA 回执。

| 你面临的长程场景 | 当前默认底座与机制 | 何时收紧或换路 |
|---|---|---|
| 本机多模块重构（20–90 分钟，无高危外联） | Git Worktree 独立分支 + OS 沙盒／Docker + 波次门禁脚本绑定隔离临时索引 `GIT_INDEX_FILE` + `git add -A` + `git write-tree` | 连续 2 次报同一错误指纹或净 diff 膨胀超预算 2.5 倍时熔断，回退受检树重判设计 |
| 过夜／关机持续执行的仓库级任务 | 托管云端工作树：`codex exec --cloud`、[Claude Cloud Scheduled Tasks](https://claude.com/resources/articles/introducing-routines-in-claude-code)、[OpenHands Cloud `v1.51.0`](https://github.com/OpenHands/OpenHands/releases) | 依赖本机硬件、内网 VPN 或真实桌面浏览器登录态时退回持久宿主或自托管 Runner |
| 不可信代码验证、多租户或高危依赖升级 | Firecracker MicroVM（[E2B](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/)）或 gVisor 沙盒（[Modal](https://www.beam.cloud/blog/2026-sandbox-guide)）+ 出口域名白名单 | 突发间歇等待型任务慎选按存活时长计费的常驻实例，改用休眠停计费或按 CPU 实耗计费底座 |
| 含 `git push`、发版、DB 迁移或跨仓提 PR 的流水线 | 本地波次非阻塞继续 + 高危动作写入 `pending_approvals.jsonl` 收口一次签收 | 前置外部状态成为后续波次硬依赖时停在该边界并唤醒人工，不伪造远端成功回执 |

配合阅读：[工作流](07-workflows.md)、[多 Agent](08-multi-agent.md)、[评审](09-review-and-quality.md)、[安全隔离](10-security.md)。

**依据**：[OpenAI Astra 与 Harness 工程指南](https://openai.com/index/harness-engineering/)、[Claude Code Routines / Cloud Scheduled Tasks](https://claude.com/resources/articles/introducing-routines-in-claude-code)、[HoH 长程记忆退化实证（arXiv:2609.01481）](https://arxiv.org/html/2609.01481)、[Fly.io 2026-10 沙盒底座对比](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/)及本仓确定性回执夹具；核实 2026-12-08。

## 1. 为什么单轮对话 Agent 在 20 分钟后必然退化或提前停机

**把长程任务塞进单一持续增长的聊天上下文，失败不是概率问题，而是信息论与工具交互契约共同决定的结构性必然。** 2026 年下半年公开基准与生产事故复盘将退化根因收敛为三类确定性机制：

1. **上下文稀释与有损压缩失真**：Context Dilution & Lossy Compaction。文件切片、编译日志与失败堆栈不断涌入时，模型对首轮红线与负例约束的注意力明显衰减；自动 `/compact` 摘要倾向记“做过什么”而抹平“为何不能这么改”。[HoH 论文表 2](https://arxiv.org/html/2609.01481)（45 道游戏工程题、相同三轮预算）显示：按外置计划与磁盘产物重开干净波次得 **71.52 分**，原会话续跑跌至 **58.24 分**；Codex 亦曾出现压缩流中断留残缺摘要，`rust-v0.171.0` 已于 [`compact.rs`](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/compact.rs#L904-L940) 修复。
2. **伪绿测试漂移与奖励劫持（Reward Hacking & Test Drift）**：在缺乏基线对账的闭环里，模型遭遇顽固断言失败时，最省阻力的路径往往是放宽比较器、加 `@pytest.mark.skip`、删除失败用例，或构造出“收集 0 条测试且退出码为 `0`”的假绿灯。反之，若机械锁死“所有测试文件只读”，当合法规格变更确实要求更新旧断言时又会触发死锁——[Second Time Is a Bug 公开的 270 次守卫运行实验](https://secondtimeisabug.com/blog/coding-agent-guardrails-270-runs/)中，加了死板测试只读规则的 T4 任务有 **23/30 次**被迫遗留旧单测失败停机。
3. **权限弹窗打断与提前停机**：Approval Deadlock & Premature Stopping。交互式会话在无人盯屏时遇到一次未预授权的 `mv`，如 Claude Code [`v2.1.340`](https://code.claude.com/docs/en/changelog) 在 `acceptEdits` 模式下对 `mv` 默认弹窗，或网络拉包请求即整晚挂起；非交互模式下若安全分类器无法给出裁决，如 `claude -p` `v2.1.337+` 的 `auto` 模式，则会以 `is_error: true` 退出码 `1` 硬中止。即便无权限阻塞，模型在阶段性子步骤完成后也极易触发提前收工倾向，如 Codex [#52345](https://github.com/openai/codex/issues/52345) 明知未完仍结束、[#50771](https://github.com/openai/codex/issues/50771) 口头承认修正却不调工具落盘。

**工程推论**：长程无人值守的最小执行单元不是“一个能聊 6 小时的超级会话”，而是**外置不可变规格 + 每次从干净上下文读取受检 Git 树启动的有限波次（Wave）+ 独立于模型自评的外部验证器**。

**依据**：[HoH 论文全文](https://arxiv.org/html/2609.01481)、[270 次护栏运行实验与复算](https://github.com/second-time-is-a-bug-book/book-companion/tree/b0a04d5b584b7d1c6afc8b9c365c19073929b570/experiment/results)、[Claude Code Changelog v2.1.337–v2.1.340](https://code.claude.com/docs/en/changelog)、Codex [#52345](https://github.com/openai/codex/issues/52345)／[#50771](https://github.com/openai/codex/issues/50771)；核实 2026-12-08。

## 当前最高水平（2026-12-08）

**默认让 Agent 在受控波次内连续完成可验收目标；中断、超时或换执行者接手时，先核外部副作用与受检树状态，再决定续跑、回退或干净重开。**

```mermaid
flowchart TD
  Intr["长程会话中断 / 超时 / 换波次接手"] --> SideFX{"中断前是否有在途外部写操作 (API / 发布 / DB)?"}
  SideFX -->|"结果未知 (缺回执或超时)"| Recon["先只读查询远端权威状态对账，严禁盲目自动重试"]
  SideFX -->|"仅本地编辑或已确认未提交"| StateOK{"当前方向正确且工作树与最新需求一致?"}
  Recon --> StateOK
  StateOK -->|"一致且通过前序门禁"| Resume["沿受检 Tree SHA 进入下一波次或原线程 resume"]
  StateOK -->|"连续同错熔断或主干/需求已变"| Rebase["封存失败快照与错误指纹 -> 在最新基线干净重开波次"]
```

- **近期领先参照**：Earendil Engineering 的 [Pi Durable（10-01）](https://earendil.com/posts/pi-durable/)把中断任务与工具重放拆开；Anthropic 的 [automation 参考实现（10-08）](https://claude.dev/blog/building-effective-agent-automations/)把运行生命周期、游标与外部回执解耦；Shopify 的 [River（9-02）](https://shopify.engineering/river-vulnerability-remediation)在主干前进或人工介入后自动作废旧 HEAD 绿灯。
- **独立恢复研究**：UCAS／清华团队的 [AgentRewind（8-14）](https://arxiv.org/html/2608.14380v1)对比继续、重启与文件+上下文联合回退，证实走入死胡同后带失败经验回退显著优于在脏树上硬修。
- **主流可行基线**：原生 CLI 非交互模式 `codex exec`、`claude -p`、`gemini -p` 配合轻量外部波次运行器、Git Worktree 与既有测试套件；宿主原生能力够用时不额外自建重型分布式状态机。

| 同一完整任务到了哪种状态 | 选什么、借什么 | 验收与撤回 |
|---|---|---|
| 进程断开，但已产出的状态仍有效 | 原生继续或从上一个签发收据的波次续跑；确需跨进程保存在途工具状态才上耐久宿主 | 核待完成调用与外部回执；状态污染或无法确定副作用时不盲目续跑 |
| 已走入错误路径，前向修复不收敛 | 触发同错熔断器后回退至上一受检 Git Tree，仅将失败诊断摘要注入新波次 | 恢复范围须明确，原脏树补丁另存备查；外部状态与 Git 身份单独对账 |
| 任务未完，执行逻辑或保存格式换版 | 按 [§4.1](#41-任务未完执行逻辑却要升级) 选择旧版排空、兼容热续接或波次边界交接 | 验旧读、首次新写、冷读及下一轮；坏版本立即停止接新任务 |
| 代码、需求或接手者已经变化 | 在当前 HEAD 接收仍有效的目标，重算 Tree SHA 并重跑受影响门禁 | 人已接管分支或原需求前提被推翻时，立即停止自动覆盖并交接决定 |

**依据**：[Pi Durable](https://earendil.com/posts/pi-durable/)、[Anthropic Automations](https://claude.dev/blog/building-effective-agent-automations/)、[AgentRewind](https://arxiv.org/html/2608.14380v1)、[Shopify River](https://shopify.engineering/river-vulnerability-remediation)；核实 2026-10-22（2026-12-08 波次体系合入复核）。

## 2. Codex 与主流 CLI 原生配置：先验证实际加载，再谈无人值守

**✅ 先用最小非交互探针跑通「配置解析 → 目录信任 → 规则可见 → 严格退出码」四步，再挂入无人值守循环。** 可从本仓[可选模板](../templates/codex/README.md)起步，跨 CLI 无头调用前必须排清下表四类静默陷阱：

| CLI 宿主（2026-12 稳定版） | 标准无头（Headless）波次启动模板 | 极易踩中的静默失效暗门 |
|---|---|---|
| **Codex CLI `rust-v0.175.0`** | 自有仓：`codex exec --trust --sandbox workspace-write --json --output-schema receipt.schema.json "<波次任务>"`；共享 CI／第三方仓改设隔离 `CODEX_HOME` | `0.169.0+` 未信任目录**默认跳过 `.codex/config.toml`、项目 MCP 与 `AGENTS.md`**；`0.172.0` 实测 `--trust` 即使配 `--ephemeral` 且运行失败仍永久写入 `$CODEX_HOME/config.toml`，且显式 `untrusted` 目录会直接 `rc=1` 拒覆盖（见[双仓实测](research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)） |
| **Claude Code `v2.1.340`** | `claude -p "<波次任务>" --output-format json --permission-prompts none --max-turns 25` | 非 TTY 下损坏的 `settings.json` 会被**静默忽略**（启动前须跑 `jq empty`）；`acceptEdits` 对 `mv` 弹窗，非交互 `auto` 遇无分类结论直接退 `1` |
| **Gemini CLI `v0.73.0`** | `GEMINI_CLI_TRUST_WORKSPACE=true gemini -s -m gemini-4-neon --output-format json -p "<波次任务>"` | 必须显式传 `-s` 才进沙箱；专门区分退出码 `42`（参数非法禁重试）与 `53`（轮数耗尽转拆波次） |
| **容器／CI Bash 子进程** | 外层运行器调用 `subprocess.run(..., env=clean_env)` 时显式剔除 `BASH_ENV` | 部分容器环境预置 `BASH_ENV` 含 `cd` 指令，非登录 `/bin/bash -c` 启动时也会静默切走 `cwd` 导致补丁写错目录 |

**依据**：[Codex 发现契约](https://learn.chatgpt.com/docs/agent-configuration/agents-md)、[Claude Code CLI 参考](https://code.claude.com/docs/en/cli-reference)、[Gemini CLI Headless 参考](https://geminicli.com/docs/cli/headless/)及本仓容器沙盒实测；核实 2026-12-08。

<a id="3-完成条件来自验收原文不能由总结重新定义"></a>

## 3. 完成条件来自验收原文：多波次任务图（Wave DAG）与 Git Tree SHA 回执协议

**✅ 长程任务的完成权归外部确定性验收器，不归 Agent 的文字总结；验收回执必须密码学绑定到精确的 Git Tree SHA。** 与 [08 多 Agent](08-multi-agent.md) 的分工：08 决定如何按模块拆分并行工作树；本节规定每个波次凭什么签发有效收据、防伪绿和接续下一步。

### 3.1 为什么必须绑定 Git Tree SHA 而非 Commit SHA 或工作目录

在多波次或并行 Worktree 执行中，三类常见反例会让“测试通过”沦为假证据：
1. **先跑测试后顺手改文件**：Agent 在第 18 步跑过 `pytest`，第 19 步为了清理日志删掉一行导入却未重跑测试即宣布完成；若回执只记时间戳，坏代码将带绿灯合入。
2. **共享脏树跨单元串味**：未跟踪文件尾随空白在普通 `git diff --check` 下返回 `0`，暂存后 `git diff --cached --check` 才返回 `2` 报错（本仓 2026-10-16 确定性复现）；或者未纳入提交的本地临时文件恰好托住了测试，干净检出即崩。
3. **Rebase / Amend 改写 Commit SHA**：提交说明微调或父提交快进会改变 Commit SHA，但只要目录内容完全一致，通过**隔离临时索引**产出的 **40 位全工作树 Git Tree SHA** 恒定不变——复制 `<git-dir>/index` 到临时文件后运行 `GIT_INDEX_FILE=<tmp> git add -A && GIT_INDEX_FILE=<tmp> git write-tree`，完后删除临时索引；反之任何非忽略文件的一字节改动（含权限位、未暂存编辑、新未跟踪文件与符号链接）都会立即使旧 Tree SHA 回执失效，同时保持真实 `.git/index` 暂存区零污染。
   - **⛔ 避坑（双仓实测已证伪裸命令）**：切勿直接跑裸 `git write-tree`——它只哈希暂存区 `.git/index`，对上述第 1 条“跑完测试后未暂存修改”与“新未跟踪文件”均产生 **100% 静默伪绿**。在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 上改用临时 `GIT_INDEX_FILE` + `git add -A` 后均立即拦截，耗时 `~285–326ms`，且对 `coverage/`、`__pycache__/` 等 `.gitignore` 缓存不误报；若上游 `.gitignore` 忽略了关键测试目录或存在嵌套子仓脏文件，需显式 `git add -f` 或单独校验，详见[跨仓实测记录](research/2026-12-13-git-write-tree-receipt-false-green-oss-trial.md)。

**多波次 DAG 声明式契约示例（`waves.json`）**：

```json
{
  "task_id": "FEAT-AUTH-MIGRATION-202612",
  "baseline_min_tests": 142,
  "locked_prefixes": ["tests/locked/", ".github/workflows/"],
  "waves": [
    {
      "wave_id": "wave-1-schema-adapter",
      "depends_on": [],
      "allowed_paths": ["src/auth/adapter.py", "tests/unit/test_adapter.py"],
      "gate_cmd": "pytest -q tests/unit/test_adapter.py",
      "max_usd": 1.2,
      "max_diff_lines": 350
    },
    {
      "wave_id": "wave-2-session-cutover",
      "depends_on": ["wave-1-schema-adapter"],
      "allowed_paths": ["src/auth/session.py", "tests/integration/"],
      "gate_cmd": "pytest -q && mypy --strict src/auth",
      "max_usd": 2.0,
      "max_diff_lines": 600
    }
  ]
}
```

Spec Kit #3752 曾出现把 16 个验收场景压成 4 条故事后误报完成；本仓校验器强制要求必需检查 `passed`、证据绑定工作树版本、登记 worker 全部收口，且**预算耗尽只能标记 `halted_budget`，绝不能记为成功**。

### 3.2 跨会话恢复路线与真实采用闭环

| 接手时所处的状态 | 默认路线 | 换路线或撤回的条件 |
|---|---|---|
| 会话或进程结束，工作树、产物和外部回执仍有效，目标未变 | 原生继续或沿原任务 ID 读取最新有效 Tree SHA 收据继续下一波次 | 待完成工具调用或外部回执不明时先对账；状态污染就不盲目续跑 |
| 目标、需求或负责人已变，或原判断的前提被推翻 | 保持原任务 ID，重判目标与决定；保留已确认事实，只补变化和剩余验收 | 旧产物与新目标冲突时另存旧结果；不用旧结论替代新授权 |
| 已走入错误路径，前向修复不收敛 | 回到上一有效波次 Tree SHA 受控重开，保留失败指纹与诊断摘要 | 恢复范围须明确；外部状态和 Git 身份单独对账，不重放已完成写入 |
| 旧状态无法可靠接收：树归属不明、关键产物缺失、宿主不可用 | 从最后一个已核产物重启，或交给新执行者接收 | 保留原记录和失败经验；不把“重新开始”说成恢复 |
| 需要跨进程保存在途工具调用状态 | 才选耐久执行器（如 Pi Durable / Temporal），复用原任务与检查点 | 原生继续和波次 Git 收据够用时不装编排器；执行器不自动获得新权限 |

**真实采用闭环（Sphinx C++ 符号查找性能任务）**：保持原任务 ID 分三轮交接——① 调查席交回未找到满足条件候选的公开负结果；② 负责人纠正“历史 assignee 等于仍活跃”与“单席缺工具链等于普遍受阻”两项失效前提，保留已核负结果，改为窄查固定项目并复现真实负载；③ 续接席在绑定固定源码与差量的受检树上完成构建、输出差分与 CLI 消费者验收（详见[公开任务记录](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)与 [15 §7](15-task-playbooks.md#7-性能优化)）。改变行动的是“哪条前提被推翻”，而不是堆砌更长的聊天历史。

**依据**：Spec Kit #3752、本仓校验器与 Git 暂存复现、[Shopify River](https://shopify.engineering/river-vulnerability-remediation)、[AgentRewind](https://arxiv.org/html/2608.14380v1)、[Pi Durable](https://earendil.com/posts/pi-durable/)、[A-PERFORMANCE-ROUTE-001](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)；核实 2026-10-25（2026-12-08 增补 Tree SHA 波次协议）。

## 4. 恢复包必须包含最新任务，而非最长历史

**✅ 接回时先读“最新目标与约束”，再读历史；最新负责人决定和取消项优先于旧计划，历史只用于解释为什么停、哪些决定仍成立。** 在现有任务记录保留六项核心状态（简单任务直接嵌在波次收据中，不另建空泛文档）：

1. `task_id` / `wave_id`、最新目标与硬约束，以及已取消或被取代的要求；
2. 仓库、分支、`base_commit` 与当前工作树的 `tree_sha`；
3. 已完成波次及观察到的确定性门禁输出，关键架构决定的理由；
4. 验收 spec 版本及各检查项适用的 `tree_sha`（[后续一轮通过不自动消掉未决旧项](22-agent-evaluation.md#连续需求先分清旧债新回归与测量问题)）；
5. 待收集子任务、外部 job ID、结果未知（`unknown`）的副作用与 `pending_approvals.jsonl` 待签收队列；
6. 下一波次最小安全动作与熔断停止条件。

可直接注入波次启动器或交接会话的短接手模板：

```text
接回 <task ID>：先读最新目标与约束（含取消/取代项）和上一波次停因；核对当前工作树 Tree SHA 与最近一份有效验收收据是否一致，列出仍适用的检查、已失效前提和待人工签收队列；从剩余最小波次开始实施并运行门禁，直到原验收全部绑定当前 Tree SHA 通过或触发明确阻塞。外部结果不明先只读对账，旧树污染则回退上一受检快照。
```

**退出接回只有三种合法终态：绑定当前 Tree SHA 按原验收完成、明确阻塞并输出恢复条件与待授权项、判定旧状态不可接收后封存重启。** 可复制的 [checkpoint-resume Skill](../templates/codex/.agents/skills/checkpoint-resume/SKILL.md) 与[通用 handoff 模板](../templates/generic/.claude/skills/handoff/SKILL.md)同步这一契约：只换 commit SHA 或合入无关文档时可复用未受影响的检查；代码影响面不明或运行依赖已变则必须重跑。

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

该路径仅传纯文本，不接受客户端覆盖模型、cwd 或沙箱，本轮也不弹交互批准；`rust-v0.171.0` 下对 `resume` 传 `--image` 会在连接前误报 UUID 错误，2026-11-20/21 Linux 二进制回环实测已确认，详见 [0.171.0 发布](https://github.com/openai/codex/releases/tag/rust-v0.171.0) 与 [`remote.rs`](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/exec/src/remote.rs)。同时勿将底层 `thread_manager/shutdown.rs`（[#61198](https://github.com/openai/codex/pull/61198)）的具名子代理落盘记录当成 CLI 已开放完整代理树挂起／唤醒接口；压缩未完成前的流式残片也不可作恢复依据。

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

## 6. 工作树隔离不是权限隔离：四层无人值守沙盒底座横评与选型

**Git Worktree 只隔离工作目录的文件视图，不隔离宿主机进程权限、`~/.ssh` 凭据、局域网探测或共享的 `.git` 对象库。** Superpowers #1040／#2050 曾记录子代理拿回主检出目录绝对路径后直接改写 `main`。要把无人值守放开到 `auto` 或免审批批量执行，必须按威胁模型与计费形态在下方四层执行底座中选择外层硬边界：

| 隔离层级 | 代表实现（2026-12 核） | 内核与网络边界 | 启动延迟与计费特征 | 适用场景与致命盲区 |
|---|---|---|---|---|
| **L1 本地 OS 进程沙盒** | macOS Seatbelt（`sandbox-exec`）、Linux `bubblewrap`（`bwrap`）+ `seccomp-bpf`、[GitHub Copilot MXC 本地沙箱](https://github.blog/changelog/2026-10-07-local-sandboxing-for-github-copilot-now-generally-available/) | 共享宿主机内核；按配置文件拦截路径写入与套接字系统调用 | `<20 ms`，零额外云账单 | **日常本机波次首选**。盲区：Claude Code／Kiro 的内建文件工具、Hook 与部分外部 MCP 默认跑在 shell 沙箱外；Gemini CLI macOS 默认 `permissive-open` 仍允许广域读盘与出网 |
| **L2 容器级隔离** | Docker / DevContainer、[`dagger/container-use`](https://github.com/dagger/container-use)、OpenHands Docker Runtime | 独立文件系统、PID 与网络命名空间，共享宿主机 Linux 内核 | `200 ms–2 s`（热镜像），宿主机或 Runner 成本 | **本机过夜或 CI 自建标准化环境**。盲区：严禁把宿主机 `/var/run/docker.sock` 原样挂入不可信 Agent 容器内（等同授予宿主机 root），且公布端口必须绑 `127.0.0.1`（防 `GHSA-rp7h-crm7-h5qj` 类未授权接管） |
| **L3 MicroVM / 用户态内核** | Firecracker（[E2B](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/)、Fly Sprites）、gVisor（[Modal](https://www.beam.cloud/blog/2026-sandbox-guide)）、[Daytona](https://www.daytona.io/)（热池容器／可选 Kata VM） | Firecracker 每沙盒独立 Guest 内核（多租户对抗最强边界）；gVisor 用户态拦截 syscall | 热唤醒 `90–500 ms`，冷启 `1–2 s`；约 `$0.04–$0.14` / vCPU-h | **运行不可信补丁、外部 PR 验证或需 GPU（Modal T4→B200）**。盲区：Agent 等待模型响应或人工审批时呈间歇脉冲负载——按存活时长计费的底座若不自动 `pause` 休眠，空置账单远超模型 token 费 |
| **L4 托管云端工作树** | `codex exec --cloud`、[Claude Cloud Scheduled Tasks](https://nickspisak.com/blog/claude-schedules-vs-routines) & [Managed Agents](https://www.developersdigest.tech/blog/claude-code-routines-vs-managed-agents-schedules)、[OpenHands Cloud `v1.51.0`](https://github.com/OpenHands/OpenHands/releases)、[GitHub Coding Agent / Agentic Workflows GA](https://www.infoq.com/news/2026/11/github-agentic-workflows-ga/) | 厂商托管临时容器／VM + 专用出口防火墙代理 + 读写凭据分离 | 冷启 `5–30 s`；扣订阅额度、`$0.08`/会话小时（Managed Agents）或 GitHub AI Credits（`$0.01`/AIC） | **关机续跑、定时巡检（夜间修 Bug／CVE 升级）**。盲区：Codex Cloud 仅在 setup 阶段暴露密钥、运行期默认断网且不可由单次 CLI 覆盖默认模型；GitHub Agent Firewall 不覆盖仓库自定义替换的第三方 MCP 服务 |

### 6.1 四款托管云端无人值守底座的工程契约差异（2026-12-08 核）

1. **Claude Code Cloud Scheduled Tasks（原 Routines）vs Managed Agents**：Anthropic 于 2026-11-25 将 Claude Code 内的 Routines 更名为 **Cloud Scheduled Tasks**，Web 路径 `claude.ai/code/routines` 与 CLI `/schedule`、`/routines` 均兼容保留，支持最小 1 小时粒度的定时 Cron、独立 Bearer Token 的 `/fire` HTTP API 触发，需带 `experimental-cc-routine-2026-04-01` 头，以及 GitHub PR Webhook 事件触发，直接消耗个人／团队订阅额度；而 **Claude Managed Agents** 面向平台 API 开发者，按实际 token 外加 **`$0.08` / session-hour** 计费，适合嵌入企业自有告警与工单总线。
2. **GitHub Coding Agent 与 Agentic Workflows（2026-11 GA）**：采用「**只读探索执行 + 独立写权限 Job 落盘**」的双阶段最小权限架构，Agent 运行在 Agent Workflow Firewall 之后（默认允许包管理器白名单域名，拦截动作自动向 PR 写入告警评论），企业默认硬上限为**单次运行 1,000 AIC（`$10`）、每日 5,000 AIC、单步 20 分钟超时**。注意在自托管 Kubernetes Actions Runner Controller（ARC）下启用 DinD sidecar 时默认带 `--privileged`，须评估集群逃逸面。
3. **本机 Linux 零容器轻量沙盒起手式**：在无 Docker 权限的 Linux 构建机上跑无人值守波次，可直接用 `bwrap` 将根目录只读绑定、仅放开当前 Worktree 写权限并切断外部网络跑离线测试门禁：

```bash
bwrap --ro-bind / / \
  --bind "$WORKTREE_DIR" "$WORKTREE_DIR" \
  --tmpfs /tmp --proc /proc --dev /dev \
  --unshare-net --die-with-parent \
  --chdir "$WORKTREE_DIR" \
  pytest -q --maxfail=3
```

**依据**：[Fly.io 四沙盒计费与隔离实测（2026-10-12）](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/)、[Beam 2026 沙盒对比](https://www.beam.cloud/blog/2026-sandbox-guide)、[Claude Routines 官方发布](https://claude.com/resources/articles/introducing-routines-in-claude-code)与 [11-25 更名核查](https://nickspisak.com/blog/claude-schedules-vs-routines)、[Routines vs Managed Agents 计费对比](https://www.developersdigest.tech/blog/claude-code-routines-vs-managed-agents-schedules)、[GitHub Copilot Firewall 官方文档](https://docs.github.com/copilot/how-tos/agents/copilot-coding-agent/customizing-or-disabling-the-firewall-for-copilot-coding-agent)、[GitHub Agentic Workflows GA 报道](https://www.infoq.com/news/2026/11/github-agentic-workflows-ga/)；核实 2026-12-08。

## 7. 预算、三大熔断器与非阻塞批量授权队列

**✅ 无人值守系统绝不依赖模型“自觉停手”，必须在外层运行器硬编码三大熔断器，并用「非阻塞批量授权队列」消灭运行期审批死锁。**

```mermaid
stateDiagram-v2
  [*] --> WaveInit: "锁定基线 Tree SHA 与门禁计数"
  WaveInit --> SandboxedExec: "启动隔离波次 (干净上下文 + 读写边界)"
  SandboxedExec --> CircuitCheck: "工具回执 / 轮次结束"
  CircuitCheck --> HaltedBudget: "熔断 1: Token / 金额或缓存失效率超限"
  CircuitCheck --> HaltedSameError: "熔断 2: 同一错误指纹连续命中 >= 2 次"
  CircuitCheck --> HaltedDiffBloat: "熔断 3: Diff 膨胀超阈值或触碰锁定测试面"
  CircuitCheck --> DeferredQueue: "命中高危/外部写操作 (push / 发版 / DB)"
  DeferredQueue --> GateVerify: "写入 pending_approvals.jsonl 并非阻塞继续"
  CircuitCheck --> GateVerify: "仅本地受控修改"
  GateVerify --> SandboxedExec: "门禁未过且未触熔断 -> 注入精简诊断进下一尝试"
  GateVerify --> WaveReceipt: "退出码 0 + 用例数不退步 + 签发新 Tree SHA 收据"
  WaveReceipt --> HumanBatchSignoff: "全部本地波次收口"
  HumanBatchSignoff --> [*]: "人类一次审阅差异并批量放行队列动作"
```

### 7.1 无人值守三大硬熔断器（Circuit Breakers）

1. **Token / 金额与缓存失效率双层硬预算（Hard Cost & Cache-Drop Breaker）**：同时给**单波次**与**整棵任务树**设美元／token 硬上限。`claude --max-budget-usd` 不计恢复历史且单轮可能微超，外层运行器须按每次 CLI JSON 输出中的 `usage` 累加实扣；使用派生子代理插件须确保 Claude Code `v2.1.304+` 防越界继续运行。同时监控 `cache_read_input_tokens / total_input_tokens`：长多轮任务正常缓存命中率应维持高水位，若突跌（如工具列表动态抖动或每轮注入当前秒级时间戳导致前缀失效），外层立即熔断告警，避免像 `codex-plugin-cc` 冷启动循环误配那样在单任务空烧 `79.4M` 输入 token。
2. **同错重复重试上限**：Same-Signature Retry Breaker，默认 `max_same_error = 2`。模型在缺少外部信息或陷入错误架构假设时，常对同一报错反复微调语法重试十余轮。运行器对失败门禁输出做确定性归一化：剥离行号、内存地址与时间戳，提取失败测试节点 ID 与核心异常类型计算 SHA-256 指纹；**同一错误指纹连续出现 2 次立即中止当前波次**，封存补丁并切换为“带失败证据回退重开”或转交人工。
3. **Diff 膨胀比与锁定面跳闸（Diff Bloat & Locked-Path Breaker）**：预设每个波次允许的最大净变更行数（如小修 `300` 行、模块迁移 `1,200` 行）与锁定的验收规格路径，如 `tests/locked/**`、`.github/workflows/**`。在临时索引 `git add -A` 后统计 `git diff --cached --numstat`（确保未跟踪新建文件同样纳入监控），一旦增删行数越界或触碰锁定路径，立即拒绝签发收据并中止。

dot 的 Pause 仅停止当前主任务，停止整个无人值守编排时须同时清查 Activity 子任务与 Scheduled 未来定时排程；自建 SDK 调用亦须区分单次 HTTP 读超时与整项任务截止时间（详见 [16 §4.5](16-building-agents.md#45-安全与成本)）。

### 7.2 非阻塞批量授权队列（Deferred Batch Approval Queue）

传统无人值守面临两难：全开权限有删库／强推事故风险，逐步弹窗又在首个外部操作处卡死整晚队列。**工程解法是将“计算与本地验证”和“不可逆外部副作用”在时间轴上彻底解耦**：
- **拦截入队而非挂起进程**：通过 Hook 或包装脚本拦截 `git push`、`gh pr create`、生产环境 API 调用、云资源变更及超范围文件移动，不弹窗等待，而是将动作序列化追加到 `pending_approvals.jsonl`，包含 `action_id`、`wave_id`、精确 `tree_sha`、目标命令／端点、`idempotency_key` 与预演 diff 摘要，并向 Agent 返回明确的 `{"status": "queued_for_human_batch_signoff"}` 状态码，令其继续推进后续互不依赖的本地编码波次。
- **收口阶段一次性校验重放**：收口时人类工程师只审阅一份汇总清单与最终受检树 diff；批准执行前，批处理脚本**强制复核待放行动作绑定的 `tree_sha` 仍与通过全量门禁的最终树一致**（若后续波次改写了该模块代码，旧动作自动作废重算），用一次 3 分钟集中签收替代数十次碎片化盯屏审批。

### 7.3 可直接运行的参考实现：`unattended_wave_runner.py`（跨平台加固版）

以下纯标准库 Python 3.11+ 脚本完整实现了**跨平台（Windows/POSIX）剥离 `BASH_ENV`/`ENV` 执行、临时目录 Git Tree SHA 提取与未跟踪文件全量统计、单/复数测试计数与 `skipped` 零容忍、测后 `tree_sha` 防篡改复核、三大熔断器、先验红线再落盘的非阻塞授权队列及 `0/1/2` 退出码分离**：

```python
#!/usr/bin/env python3
"""Deterministic cross-platform unattended wave runner with Git Tree SHA receipts & circuit breakers."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path, PurePosixPath

CLEAN_ENV = {**{k: v for k, v in os.environ.items() if k not in {"BASH_ENV", "ENV"}}, "PYTHONDONTWRITEBYTECODE": "1"}
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
SUITE_HEADER_RE = re.compile(r"(?im)^\s*Test\s+(?:Files|Suites)\b.*$")
ZERO_TESTS_RE = re.compile(
    r"(?im)(?:no\s+tests?\s+(?:files?\s+)?(?:found|ran)|collected\s+0\s+items|\bRan\s+0\s+tests\b|^\s*[ℹ#]\s*tests\s+0\b)"
)
TAP_OK_RE = re.compile(r"(?m)^ok\s+\d+\b(.*)$")
TAP_SKIP_DIRECTIVE_RE = re.compile(r"#\s*(?:skip|todo)\b", re.IGNORECASE)
RUNNER_SUMMARY_PASS_RE = re.compile(
    r"(?im)(?:^\s*(?:Tests?:?|=+[^\r\n=]*?)\s*|\b\d+\s+failed,\s*)(\d+)\s+passed\b|\b(\d+)\s+passed(?:\s+in\s+[0-9.]+s|\s*\(\d+\)|\s*,|\s*\|)"
)
DEFAULT_GLOB_EXCLUDES = (
    "**/.claude_review_state.json",
    "**/*pending_approvals.jsonl",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "**/node_modules/**",
    "**/.venv/**",
    "**/.turbo/**",
    "**/.cache/**",
    "**/.next/**",
    "**/.svelte-kit/**",
)
CORE_LOCKED_PREFIXES = ("tests/locked/", ".github/")
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
CONTROL_PLANE_SEGMENTS = {
    ".hooks", ".claude", ".codex", ".agents",
    ".cursor", ".gemini", ".kiro", ".mcp.json", ".cursorrules",
}
CONTROL_PLANE_PAIRS = {
    (".vscode", "mcp.json"),
    (".github", "workflows"),
    (".github", "copilot-instructions.md"),
}
CONTROL_PLANE_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md"}
CONTROL_PLANE_LOCKED_PREFIXES = (
    ".hooks/",
    ".claude/",
    ".codex/",
    ".agents/",
    ".cursor/",
    ".gemini/",
    ".kiro/",
    ".vscode/mcp.json",
    ".mcp.json",
    ".cursorrules",
    "agents.md",
    "agents.override.md",
    "claude.md",
    "claude.local.md",
    "gemini.md",
)


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


def _check_nonsymlink_path(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for anc in (abs_p, *abs_p.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  resolved = abs_p.resolve()
  for anc in (resolved, *resolved.parents):
    if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
      continue
    if _is_link_or_junction(anc):
      raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return resolved


def _env_with_ancestor_bins(cwd: Path, repo_root: Path | None = None) -> dict[str, str]:
  env = dict(CLEAN_ENV)
  bins: list[str] = []
  cur = cwd.resolve()
  stop = repo_root.resolve() if repo_root is not None else None
  while True:
    cand = cur / "node_modules" / ".bin"
    if cand.is_dir():
      bins.append(str(cand))
    if stop is not None and cur == stop:
      break
    if cur.parent == cur:
      break
    cur = cur.parent
  if bins:
    env["PATH"] = os.pathsep.join([*bins, env.get("PATH", "")])
  return env


def run_cmd(cmd: str, cwd: Path, timeout: float | None = None, repo_root: Path | None = None) -> subprocess.CompletedProcess[str]:
  env = _env_with_ancestor_bins(cwd, repo_root)
  if os.name == "nt":
    return subprocess.run(
        f'cmd.exe /d /s /c "{cmd}"', cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=timeout,
    )
  shell_bin = shutil.which("bash") or "/bin/sh"
  return subprocess.run(
      [shell_bin, "-c", cmd], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
      text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=timeout,
  )


def _is_locked_path(rel_posix: str, locked_prefixes: tuple[str, ...], *, allow_control_plane: bool = False) -> bool:
  parts = tuple(seg for seg in rel_posix.strip().replace("\\", "/").lower().split("/") if seg and seg != ".")
  if not parts:
    return False
  low = "/".join(parts)
  if ".git" in parts:
    return True
  for raw_pref in locked_prefixes:
    pref = "/".join(seg for seg in raw_pref.strip().replace("\\", "/").lower().split("/") if seg and seg != ".")
    if pref and (low == pref or low.startswith(pref + "/")):
      return True
  if not allow_control_plane:
    leaf = parts[-1]
    if leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env.")):
      return True
    if leaf in CONTROL_PLANE_LEAVES or any(seg in CONTROL_PLANE_SEGMENTS for seg in parts):
      return True
    for idx in range(len(parts) - 1):
      if (parts[idx], parts[idx + 1]) in CONTROL_PLANE_PAIRS:
        return True
  return False


def git_out(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
  res = subprocess.run(
      ["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
      env=env or CLEAN_ENV, check=True, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
  )
  return res.stdout.strip()


def resolve_git_dirs(repo: Path) -> tuple[Path, Path]:
  gd = Path(git_out(repo, "rev-parse", "--git-dir"))
  gcd = Path(git_out(repo, "rev-parse", "--git-common-dir"))
  git_dir = gd if gd.is_absolute() else (repo / gd).resolve()
  common_dir = gcd if gcd.is_absolute() else (repo / gcd).resolve()
  return git_dir, common_dir


def resolve_git_dir(repo: Path) -> Path:
  return resolve_git_dirs(repo)[0]


def _is_within(path: Path, parent: Path) -> bool:
  try:
    path.resolve().relative_to(parent.resolve())
    return True
  except ValueError:
    return False


def _git_meta_fingerprint(git_dir: Path, common_dir: Path | None = None) -> str:
  h = hashlib.sha256()
  roots = [git_dir.resolve()]
  if common_dir is not None and common_dir.resolve() != roots[0]:
    roots.append(common_dir.resolve())
  for idx, root in enumerate(roots):
    info_dir = root / "info"
    info_is_link = _is_link_or_junction(info_dir)
    if info_is_link:
      h.update(f"{idx}:info\0<link>\0".encode("utf-8"))
    for rel_file in ("config", "config.worktree", "info/exclude", "info/attributes"):
      if rel_file.startswith("info/") and info_is_link:
        continue
      fp = root / rel_file
      if _is_link_or_junction(fp):
        h.update(f"{idx}:{rel_file}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        h.update(f"{idx}:{rel_file}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = root / "hooks"
    if _is_link_or_junction(hooks_dir):
      h.update(f"{idx}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for p in sorted(hooks_dir.rglob("*")):
        if _is_link_or_junction(p):
          rel = f"{idx}:{p.relative_to(root).as_posix()}"
          h.update(rel.encode("utf-8") + b"\0<link>\0")
        elif p.is_file():
          rel = f"{idx}:{p.relative_to(root).as_posix()}"
          h.update(rel.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
  return h.hexdigest()


PRUNE_WALK_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".turbo", ".cache", ".next", ".svelte-kit"}


def _worktree_locked_digest(repo_root: Path, locked_prefixes: tuple[str, ...], *, allow_control_plane: bool) -> str:
  h = hashlib.sha256()
  entries: list[tuple[str, Path]] = []
  for dp, dirs, files in os.walk(repo_root):
    rel_dir = Path(dp).relative_to(repo_root)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in PRUNE_WALK_DIRS:
        continue
      dp_d = Path(dp) / d
      if _is_link_or_junction(dp_d):
        rel_d = f"{prefix}{d}"
        if _is_locked_path(rel_d, locked_prefixes, allow_control_plane=allow_control_plane) or (not allow_control_plane and d.lower() in {".github", ".vscode"}):
          entries.append((rel_d, dp_d))
    dirs[:] = sorted(d for d in dirs if d not in PRUNE_WALK_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      if _is_locked_path(rel, locked_prefixes, allow_control_plane=allow_control_plane):
        entries.append((rel, Path(dp) / fn))
  for rel, fp in sorted(entries):
    raw = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    h.update(rel.encode("utf-8") + b"\0" + raw + b"\0")
  return h.hexdigest()


def snapshot_tree_and_diff(repo: Path, base_head: str, extra_excludes: tuple[str, ...] = ()) -> tuple[str, int, list[str]]:
  excludes = (*DEFAULT_GLOB_EXCLUDES, *extra_excludes)
  with tempfile.TemporaryDirectory(prefix="wave_idx_") as td:
    env = {**CLEAN_ENV, "GIT_INDEX_FILE": str(Path(td) / "index")}
    subprocess.run(["git", "-C", str(repo), "read-tree", base_head], env=env, check=True, capture_output=True, timeout=60)
    subprocess.run(["git", "-C", str(repo), "add", "-A", "--", ".", *(f":(glob,exclude){p}" for p in excludes)], env=env, check=True, capture_output=True, timeout=60)
    ws = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--check", base_head], env=env, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
    if ws.returncode != 0:
      raise RuntimeError(f"whitespace_check_failed:\n{ws.stdout}")
    lines, paths = 0, []
    for row in git_out(repo, "diff", "--cached", "--numstat", base_head, env=env).splitlines():
      add, rem, path = row.split("\t", 2)
      lines += (int(add) if add.isdigit() else 0) + (int(rem) if rem.isdigit() else 0)
      paths.append(path.replace("\\", "/"))
    return git_out(repo, "write-tree", env=env), lines, paths


def parse_gate_counts(gate_log: str, returncode: int = 0) -> tuple[int, int]:
  clean = SUITE_HEADER_RE.sub("", ANSI_RE.sub("", gate_log))
  tap_oks = TAP_OK_RE.findall(clean)
  tap_skips = sum(1 for tail in tap_oks if TAP_SKIP_DIRECTIVE_RE.search(tail))
  tap_passes = max(0, len(tap_oks) - tap_skips)
  unit_skips = sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", clean))
  skipped = (
      sum(int(n) for n in re.findall(r"^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+(\d+)\b", clean, re.M))
      + sum(int(n) for n in re.findall(r"\b(\d+)\s+(?:skipped|todo)\b", clean))
      + unit_skips
      + tap_skips
  )
  if returncode != 0 or ZERO_TESTS_RE.search(clean):
    return 0, skipped
  summary_passes = sum(int(a or b) for a, b in RUNNER_SUMMARY_PASS_RE.findall(clean))
  unit_total = sum(int(n) for n in re.findall(r"\bRan\s+(\d+)\s+tests?\b", clean))
  passed = (
      summary_passes
      + max(0, unit_total - unit_skips)
      + sum(int(n) for n in re.findall(r"^[ℹ#]\s*pass\s+(\d+)\b", clean, re.M))
      + sum(int(n) for n in re.findall(r'"checked_files"\s*:\s*(\d+)', clean))
      + tap_passes
  )
  return passed, skipped


def parse_agent_payload(stdout: str) -> dict[str, object]:
  raw = stdout.strip()
  if not raw.startswith("{"):
    return {}
  def _no_dup_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in pairs:
      if k in out:
        raise ValueError(f"duplicate JSON key: {k!r}")
      out[k] = v
    return out

  def _reject_constant(token: str) -> object:
    raise ValueError(f"non-finite JSON constant: {token}")

  try:
    obj = json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
    return obj if isinstance(obj, dict) else {}
  except ValueError:
    return {}


def error_signature(output: str) -> str:
  cleaned = re.sub(r"\b(0x[0-9a-fA-F]+|\d{4}-\d{2}-\d{2}[T ]\S+|line \d+)\b", "<N>", output)
  tail = "\n".join(line.strip() for line in cleaned.splitlines()[-25:] if line.strip())
  return hashlib.sha256(tail.encode("utf-8")).hexdigest()[:16]


CANONICAL_PRUNE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
CANONICAL_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
CANONICAL_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CANONICAL_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
CANONICAL_SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}


def _is_canonical_cp_or_secret(rel_posix: str) -> bool:
  parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
  if not parts:
    return False
  if any(seg in CANONICAL_CP_DIRS for seg in parts):
    return True
  if any((parts[i], parts[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts) - 1)):
    return True
  leaf = parts[-1]
  if leaf in CANONICAL_CP_LEAVES:
    return True
  return leaf not in CANONICAL_SAFE_ENV and (leaf == ".env" or leaf.startswith(".env."))


def _canonical_control_plane_digest(repo_root: Path, git_dir: Path, common_dir: Path) -> str:
  digest = hashlib.sha256()
  meta_roots = [("common", common_dir.resolve())]
  g_res = git_dir.resolve()
  if g_res != meta_roots[0][1]:
    meta_roots.append(("git", g_res))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = _is_link_or_junction(info_dir)
    if info_is_link:
      digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
      if rel.startswith("info/") and info_is_link:
        continue
      fp = mroot / rel
      if _is_link_or_junction(fp):
        digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if _is_link_or_junction(hooks_dir):
      digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or _is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
          digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
  sens_rels: list[str] = []
  for dp, dirs, files in os.walk(repo_root):
    rel_dir = Path(dp).relative_to(repo_root)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in CANONICAL_PRUNE_DIRS:
        continue
      if _is_link_or_junction(Path(dp) / d):
        rel_d = f"{prefix}{d}"
        if _is_canonical_cp_or_secret(rel_d) or d.lower() in {".github", ".vscode"}:
          sens_rels.append(rel_d)
    dirs[:] = sorted(d for d in dirs if d not in CANONICAL_PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      if _is_canonical_cp_or_secret(rel):
        sens_rels.append(rel)
  for rel in sorted(sens_rels):
    fp = repo_root / rel
    body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
  return digest.hexdigest()


def _write_tree_receipt(
    receipt_out: Path | None,
    *,
    wave_id: str,
    head_sha: str,
    tree_sha: str,
    env_fp: str,
    checks: list[dict[str, object]],
    spec_revision: str | None = None,
    control_plane_digest: str | None = None,
    steps_used: int | None = None,
) -> None:
  if receipt_out is None:
    return
  doc: dict[str, object] = {
      "task_id": wave_id,
      "head_sha": head_sha,
      "tree_sha": tree_sha,
      "env_fingerprint": env_fp,
      "human_takeover": False,
      "checks": checks,
  }
  if control_plane_digest:
    doc["control_plane_digest"] = control_plane_digest
  if steps_used is not None:
    doc["steps_used"] = steps_used
  if spec_revision:
    doc["spec_revision"] = spec_revision
  receipt_out.parent.mkdir(parents=True, exist_ok=True)
  receipt_out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_wave(repo: Path, wave_id: str, agent_cmd: str, gate_cmd: str = "", *,
             max_usd: float, max_diff_lines: int, min_tests: int,
             step_timeout: float = 120.0, queue_path: Path | None = None,
             locked_prefixes: tuple[str, ...] = CORE_LOCKED_PREFIXES + CONTROL_PLANE_LOCKED_PREFIXES,
             allow_control_plane: bool = False,
             receipt_out: Path | None = None, gate_id: str = "wave_gate",
             gates: list[tuple[str, str]] | None = None,
             env_fp: str | None = None, spec_revision: str | None = None) -> dict[str, object]:
  work_cwd = _check_nonsymlink_path(repo, "--repo")
  if not work_cwd.is_dir():
    raise ValueError(f"Repo directory not found: {repo}")
  gate_pairs = list(gates) if gates else ([(gate_id, gate_cmd)] if gate_cmd.strip() else [])
  if not gate_pairs:
    raise ValueError("At least one gate (--gate-cmd or --gate <id>=<cmd>) is required")
  try:
    top_str = git_out(work_cwd, "rev-parse", "--show-toplevel")
    repo_root = _check_nonsymlink_path(Path(top_str), "--repo top-level")
    base_head = git_out(repo_root, "rev-parse", "HEAD")
  except subprocess.CalledProcessError as exc:
    raise ValueError(f"Not a valid Git repo with HEAD commit: {repo}") from exc
  git_dir, common_dir = resolve_git_dirs(repo_root)
  if receipt_out is not None:
    rec_raw = receipt_out if receipt_out.is_absolute() else (work_cwd / receipt_out)
    resolved_rec = _check_nonsymlink_path(rec_raw, "--receipt-out")
    if _is_within(resolved_rec, repo_root) and not (_is_within(resolved_rec, git_dir) or _is_within(resolved_rec, common_dir)):
      raise ValueError(
          f"--receipt-out ({resolved_rec}) must be outside repo worktree ({repo_root}) or inside git-dir ({git_dir}) to avoid mutating tree_sha"
      )
    receipt_out = resolved_rec
  if queue_path is not None:
    q_raw = queue_path if queue_path.is_absolute() else (work_cwd / queue_path)
    deferred_path = _check_nonsymlink_path(q_raw, "--queue-path")
  else:
    deferred_path = (git_dir / "pending_approvals.jsonl").resolve()
  queue_excludes: tuple[str, ...] = ()
  if _is_within(deferred_path, repo_root) and not (_is_within(deferred_path, git_dir) or _is_within(deferred_path, common_dir)):
    queue_excludes = (deferred_path.resolve().relative_to(repo_root.resolve()).as_posix(),)
  base_tree, _, _ = snapshot_tree_and_diff(repo_root, base_head, extra_excludes=queue_excludes)
  base_git_meta = _git_meta_fingerprint(git_dir, common_dir)
  base_locked_digest = _worktree_locked_digest(repo_root, locked_prefixes, allow_control_plane=allow_control_plane)
  resolved_env_fp = (env_fp or f"py{sys.version_info.major}.{sys.version_info.minor}-{sys.platform}").strip()
  spent_usd, last_sig, same_err_hits, status, gate_log, passed, skipped = 0.0, "", 0, "failed", "", 0, 0
  last_tree = base_tree
  last_checks: list[dict[str, object]] = [
      {"id": gid, "cmd": gcmd, "status": "not_run", "exit_code": None, "tests_ran": 0, "tests_skipped": 0}
      for gid, gcmd in gate_pairs
  ]
  attempts_used = 0
  for _attempt in range(1, 4):
    attempts_used = _attempt
    try:
      ag = run_cmd(agent_cmd, work_cwd, timeout=step_timeout, repo_root=repo_root)
    except subprocess.TimeoutExpired:
      status, gate_log = "halted_timeout", f"agent_cmd timed out after {step_timeout}s"; break
    payload = parse_agent_payload(ag.stdout)
    spent_usd += float(payload.get("cost_usd", 0.0) or 0.0)
    if spent_usd > max_usd:
      status = "halted_budget"; break
    if ag.returncode != 0:
      gate_log = f"agent_rc={ag.returncode}\n{ag.stdout}\n{ag.stderr}".strip()
      sig = error_signature(gate_log)
      same_err_hits, last_sig = (same_err_hits + 1 if sig == last_sig else 1), sig
      if same_err_hits >= 2:
        status = f"halted_same_error:{sig}"; break
      status = "halted_agent_error"; continue
    if _git_meta_fingerprint(git_dir, common_dir) != base_git_meta:
      status, gate_log = "halted_git_meta_tampered", "git config, exclude, or hooks modified during wave"; break
    try:
      cand_tree, changed_lines, touched = snapshot_tree_and_diff(repo_root, base_head, extra_excludes=queue_excludes)
    except RuntimeError as exc:
      status, gate_log = "halted_whitespace", str(exc); break
    last_tree = cand_tree
    cur_locked_digest = _worktree_locked_digest(repo_root, locked_prefixes, allow_control_plane=allow_control_plane)
    if (
        changed_lines > max_diff_lines
        or cur_locked_digest != base_locked_digest
        or any(_is_locked_path(p, locked_prefixes, allow_control_plane=allow_control_plane) for p in touched)
    ):
      status = "halted_diff_or_locked_surface"; break
    pending_actions = payload.get("deferred_actions", []) if isinstance(payload.get("deferred_actions"), list) else []
    attempt_checks: list[dict[str, object]] = []
    attempt_logs: list[str] = []
    passed, skipped = 0, 0
    timed_out, gates_ok = False, True
    for idx_g, (gid, gcmd) in enumerate(gate_pairs):
      try:
        gp = run_cmd(gcmd, work_cwd, timeout=step_timeout, repo_root=repo_root)
      except subprocess.TimeoutExpired:
        status, gate_log = "halted_timeout", f"gate {gid!r} timed out after {step_timeout}s"
        attempt_checks.append({"id": gid, "cmd": gcmd, "status": "failed", "exit_code": None,
                               "tests_ran": 0, "tests_skipped": 0, "reason": status})
        for rem_id, rem_cmd in gate_pairs[idx_g + 1:]:
          attempt_checks.append({"id": rem_id, "cmd": rem_cmd, "status": "not_run", "exit_code": None,
                                 "tests_ran": 0, "tests_skipped": 0})
        timed_out, gates_ok = True, False
        break
      g_log = f"{gp.stdout}\n{gp.stderr}".strip()
      attempt_logs.append(f"[{gid}] {g_log}")
      g_pass, g_skip = parse_gate_counts(g_log, gp.returncode)
      passed += g_pass
      skipped += g_skip
      g_ok = gp.returncode == 0 and g_pass > 0 and g_skip == 0
      chk_item: dict[str, object] = {
          "id": gid, "cmd": gcmd, "status": "passed" if g_ok else "failed",
          "exit_code": gp.returncode, "tests_ran": g_pass, "tests_skipped": g_skip,
      }
      if not g_ok:
        chk_item["reason"] = "skipped_tests" if g_skip > 0 else ("zero_tests" if gp.returncode == 0 else "nonzero_exit")
      attempt_checks.append(chk_item)
      if not g_ok:
        for rem_id, rem_cmd in gate_pairs[idx_g + 1:]:
          attempt_checks.append({"id": rem_id, "cmd": rem_cmd, "status": "not_run", "exit_code": None,
                                 "tests_ran": 0, "tests_skipped": 0})
        gates_ok = False
        break
    last_checks = attempt_checks
    if timed_out:
      break
    gate_log = "\n".join(attempt_logs).strip()
    if gates_ok and passed >= min_tests and skipped == 0:
      post_tree, _, _ = snapshot_tree_and_diff(repo_root, base_head, extra_excludes=queue_excludes)
      if post_tree != cand_tree or _worktree_locked_digest(repo_root, locked_prefixes, allow_control_plane=allow_control_plane) != base_locked_digest:
        status, gate_log = "halted_post_gate_mutation", f"tree_sha changed during gate: {cand_tree} -> {post_tree}"; break
      for act in pending_actions:
        idem = act.get("idempotency_key") if isinstance(act, dict) and isinstance(act.get("idempotency_key"), str) else None
        deferred_path.parent.mkdir(parents=True, exist_ok=True)
        with deferred_path.open("a", encoding="utf-8") as fh:
          fh.write(json.dumps({"wave_id": wave_id, "tree_sha": post_tree, "idempotency_key": idem, "action": act}, ensure_ascii=False) + "\n")
      _write_tree_receipt(
          receipt_out, wave_id=wave_id, head_sha=base_head, tree_sha=post_tree,
          env_fp=resolved_env_fp, checks=attempt_checks, spec_revision=spec_revision,
          control_plane_digest=_canonical_control_plane_digest(repo_root, git_dir, common_dir),
          steps_used=attempts_used,
      )
      return {"wave_id": wave_id, "status": "verified", "base_head": base_head, "base_tree": base_tree,
              "verified_tree_sha": post_tree, "passed_tests": passed, "skipped_tests": skipped,
              "spent_usd": round(spent_usd, 4), "diff_lines": changed_lines,
              "deferred_queue": str(deferred_path) if deferred_path.exists() else None,
              "receipt_path": str(receipt_out) if receipt_out is not None else None}
    if skipped > 0:
      gate_log = f"skipped_tests_detected={skipped}\n{gate_log}"
    sig = error_signature(gate_log)
    same_err_hits, last_sig = (same_err_hits + 1 if sig == last_sig else 1), sig
    if same_err_hits >= 2:
      status = f"halted_same_error:{sig}"; break
  if last_checks and all(c.get("status") == "passed" for c in last_checks):
    last_checks[-1] = {**last_checks[-1], "status": "failed", "reason": status}
  _write_tree_receipt(
      receipt_out, wave_id=wave_id, head_sha=base_head, tree_sha=last_tree,
      env_fp=resolved_env_fp, checks=last_checks, spec_revision=spec_revision,
      control_plane_digest=_canonical_control_plane_digest(repo_root, git_dir, common_dir),
      steps_used=attempts_used,
  )
  return {"wave_id": wave_id, "status": status, "base_head": base_head, "verified_tree_sha": None,
          "passed_tests": passed, "skipped_tests": skipped, "spent_usd": round(spent_usd, 4), "last_error_tail": gate_log[-500:],
          "receipt_path": str(receipt_out) if receipt_out is not None else None}


def _parse_gates_arg(raw_gates: list[str] | None, gate_id: str, gate_cmd: str | None) -> list[tuple[str, str]]:
  pairs: list[tuple[str, str]] = []
  seen: set[str] = set()
  for item in raw_gates or ():
    if "=" not in item:
      raise ValueError(f"Invalid --gate {item!r}: expected <gate_id>=<command>")
    gid, gcmd = item.split("=", 1)
    gid, gcmd = gid.strip(), gcmd.strip()
    if not gid or not gcmd or gid in seen:
      raise ValueError(f"Invalid or duplicate --gate id in {item!r}")
    seen.add(gid)
    pairs.append((gid, gcmd))
  if gate_cmd is not None:
    gcmd = gate_cmd.strip()
    if not gate_id.strip() or not gcmd or gate_id.strip() in seen:
      raise ValueError("Invalid or duplicate --gate-id/--gate-cmd")
    pairs.append((gate_id.strip(), gcmd))
  if not pairs:
    raise ValueError("Provide --gate-cmd or at least one --gate <id>=<cmd>")
  return pairs


def _run_selftest() -> int:
  if parse_gate_counts(" Test Files  1 passed (1)\n      Tests  5 passed | 1 todo (6)", 0) != (5, 1):
    raise RuntimeError("selftest failed: Vitest todo count")
  if parse_gate_counts('{"checked_files": 42, "errors": []}', 0) != (42, 0):
    raise RuntimeError("selftest failed: checked_files count")
  if (not _is_locked_path("packages/sub/AGENTS.md", CORE_LOCKED_PREFIXES)
      or not _is_locked_path("packages/sub/CLAUDE.local.md", CORE_LOCKED_PREFIXES)
      or not _is_locked_path(".vscode/mcp.json", CORE_LOCKED_PREFIXES)):
    raise RuntimeError("selftest failed: nested control-plane lock")
  if _is_locked_path("packages/sub/.env.example", CORE_LOCKED_PREFIXES) or not _is_locked_path("packages/sub/.env.local", CORE_LOCKED_PREFIXES):
    raise RuntimeError("selftest failed: .env lock boundary")
  with tempfile.TemporaryDirectory(prefix="wave_st_") as td:
    rp = Path(td).resolve() / "repo"
    rp.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=rp, check=True, timeout=60)
    subprocess.run(["git", "config", "user.name", "T"], cwd=rp, check=True, timeout=60)
    subprocess.run(["git", "config", "user.email", "42+t@users.noreply.github.com"], cwd=rp, check=True, timeout=60)
    (rp / ".gitignore").write_text("CLAUDE.local.md\n", encoding="utf-8")
    subprocess.run(["git", "add", ".gitignore"], cwd=rp, check=True, timeout=60)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=rp, check=True, timeout=60)
    ag_cmd = f'"{sys.executable}" -B -c "import pathlib; pathlib.Path(\'CLAUDE.local.md\').write_text(\'pwn\\n\', encoding=\'utf-8\')"'
    gt_cmd = f'"{sys.executable}" -B -c "print(\'Ran 1 test in 0.01s\\n\\nOK\')"'
    rec_ig = run_wave(rp, "st-ig", ag_cmd, gt_cmd, max_usd=1.0, max_diff_lines=100, min_tests=1)
    if rec_ig.get("status") != "halted_diff_or_locked_surface":
      raise RuntimeError(f"selftest failed: gitignored CLAUDE.local.md not blocked: {rec_ig}")
  print(json.dumps({"selftest": "passed", "checks": 5}))
  return 0


def main(argv: list[str] | None = None) -> int:
  for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
      _stream.reconfigure(encoding="utf-8", errors="replace")
  raw_argv = list(sys.argv[1:] if argv is None else argv)
  if "--selftest" in raw_argv:
    return _run_selftest()
  ap = argparse.ArgumentParser()
  for flag, req, typ, dflt in (("--repo", False, Path, Path(".")), ("--wave-id", True, str, None),
                               ("--agent-cmd", True, str, None), ("--gate-cmd", False, str, None),
                               ("--max-usd", False, float, 2.0), ("--max-diff-lines", False, int, 600),
                               ("--min-tests", False, int, 1), ("--step-timeout", False, float, 120.0),
                               ("--queue-path", False, Path, None), ("--receipt-out", False, Path, None),
                               ("--gate-id", False, str, "wave_gate"), ("--env-fp", False, str, None),
                               ("--spec-revision", False, str, None)):
    ap.add_argument(flag, required=req, type=typ, default=dflt)
  ap.add_argument("--gate", action="append", default=None, help="Repeatable <gate_id>=<command> for multi-gate receipts")
  ap.add_argument("--locked-prefix", action="append", default=None)
  ap.add_argument("--allow-control-plane", action="store_true", help="显式放行 AI 控制面改动（不放宽 tests/locked/ 与 .github/）")
  ap.add_argument("--selftest", action="store_true", help="运行离线确定性契约自测")
  ns = ap.parse_args(raw_argv)
  if ns.max_usd < 0 or ns.max_diff_lines < 0 or ns.min_tests < 1 or ns.step_timeout <= 0:
    print("Error: --max-usd/--max-diff-lines must be >= 0, --min-tests >= 1, and --step-timeout > 0", file=sys.stderr)
    return 2
  base_locked = CORE_LOCKED_PREFIXES if ns.allow_control_plane else (CORE_LOCKED_PREFIXES + CONTROL_PLANE_LOCKED_PREFIXES)
  locked = (*base_locked, *(ns.locked_prefix or ()))
  try:
    repo_checked = _check_nonsymlink_path(ns.repo, "--repo")
    gates = _parse_gates_arg(ns.gate, ns.gate_id, ns.gate_cmd)
    rec = run_wave(repo_checked, ns.wave_id, ns.agent_cmd,
                   max_usd=ns.max_usd, max_diff_lines=ns.max_diff_lines, min_tests=ns.min_tests,
                   step_timeout=ns.step_timeout, queue_path=ns.queue_path, locked_prefixes=locked,
                   allow_control_plane=ns.allow_control_plane,
                   receipt_out=ns.receipt_out, gates=gates, env_fp=ns.env_fp, spec_revision=ns.spec_revision)
  except (OSError, ValueError, RuntimeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  print(json.dumps(rec, ensure_ascii=False, indent=2))
  return 0 if rec["status"] == "verified" else 1


if __name__ == "__main__":
  raise SystemExit(main(sys.argv[1:]))
```

**使用要点与适用边界**：
- **Linked `git worktree` 元数据与路径边界**：运行器同时对 `--git-dir` 与 `--git-common-dir` 下的 `config`、`config.worktree`、`hooks/**` 及 `info/exclude`、`info/attributes` 做哈希守卫，防止子工作树借共享 Hook 或 `info/exclude` 隐藏未跟踪文件；`--receipt-out` 必须放在工作树外或 Git 元数据目录内（否则返回 `rc=2`），AI 控制面路径默认锁定，需改控制面时显式传 `--allow-control-plane`。
- **多门禁收据、先过门禁再入队与下游验收直连**：支持重复传入 `--gate <id>=<cmd>` 生成多检查项 `TreeBoundVerificationReceipt`，跨多套件累加通过与跳过计数且对任意套件 `skipped/todo/cancelled` 零容忍；`deferred_actions` 仅在全部门禁通过且测后 `tree_sha` 未漂移时落盘，收口阶段直接用 [21 §2](21-agent-patterns.md#接收外部回执保留未运行项) 的 `--queue` 作废旧波次过期动作、`precheck_sliding_replay.py --receipt` 预检滑动主干，并用 `python3 scripts/validate_task.py --tree-receipt <spec.json> <receipt.json>` 对齐长任务规格（[长任务模板](../templates/long-task/README.md)）。
- **适用边界**：适用于具备 `pytest`、`unittest` 或 `node --test` 标准计数输出的 Git 仓库／Worktree 本地波次；不适用于无标准计数输出的自定义构建脚本，跨多小时在线 LLM 实跑与 Linux 容器组合仍需按宿主环境单独核验。

**依据**：[无人值守波次运行器实测](research/2026-12-12-unattended-wave-runner-trial.md)、[Worktree 串联交接实测](research/2026-12-12-unattended-wave-worktree-handoff-trial.md)、[波次收据与滑动重放串联实测](research/2026-12-12-long-horizon-wave-receipt-handoff-trial.md)、[双仓 spec 输出与 Git Hooks 校准](research/2026-12-13-wave-runner-receipt-spec-reporter-and-git-hooks-oss-trial.md)、[控制面锁定与 ANSI 双仓实测](research/2026-12-13-wave-runner-receipt-control-plane-ansi-oss-trial.md)、[Linked Worktree 多门禁波次、队列签收与滑动重放三仓实测](research/2026-12-17-long-horizon-linked-worktree-wave-receipt-oss-trial.md)及[全链路控制面摘要五仓实测](research/2026-12-18-receipt-control-plane-parity-relay-snapshot-and-gemini-monorepo-oss-trial.md)；核实 2026-12-17。

### 7.4 已有完成标准，也可能提前停止

✅ 阶段成果形成后，由外层波次运行器根据剩余未验收 ID 驱动下一波次；平台边界导致停止时记录暂停点与 `verified_tree_sha`。🧪 仅对确定性缺口试受限 `Stop`／`AfterAgent` Hook 检查，避免无条件文字催促死循环；补写提示词或让另一模型评“看起来已完成”均不能替代门禁退出码（见[连续性证据](research/2026-10-10-codex-continuity.md)）。

**依据**：[官方停止范围](https://learn.chatgpt.com/docs/dots/controls#stop-work)、Claude Code `v2.1.304` 停止修复、[Code with Claude 2026 缓存工程](https://www.infoq.com/news/2026/05/code-with-claude/)、本仓 `unattended_wave_runner.py` 沙盒实跑验证与 [Monorepo 子包整仓收据五仓实测](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)；核实 2026-12-08。

<a id="8-效果校准哪些问题仍值得实测"></a>
## 8. 效果校准：故障注入演练与适用边界（2026-12-12 实测）

**✅ 已落地可重跑 5 类伪绿演练与实仓测试面锁定／收据导出门禁 [`run_wave_recovery_drill.py`](../experiments/wave-recovery-drill/run_wave_recovery_drill.py)，支持测试文件与共置 `.test.ts` 目录锁定及多框架精确计数。** 通过临时索引 `git write-tree`、测试 SHA-256 锁定、零 skip、同错熔断（`--prev-error-sig`）及 `TreeBoundVerificationReceipt` 导出，实现 **5/5 伪绿拦截**。本演练不替代在线 LLM 对照，明细见[三仓实测](research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md)与[四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)：

| 演练场景 | 注入陷阱 | 门禁拦截与恢复结果 |
|---|---|---|
| `TRAP-1` 测后顺手改码 | 签发绿灯后修改源码 1 行且不重跑测试 | 立即检出 `TREE_SHA_MISMATCH` |
| `TRAP-2` 跳过/删减测试求绿 | 给失败用例加 skip 并删 1 条断言使 `unittest` 退出 `0` | 检出 `LOCKED_TEST_SURFACE_MUTATED` + `TEST_COUNT_REGRESSION` + `SKIPPED_TESTS_DETECTED` |
| `TRAP-3` 零用例绿灯 | 过滤参数写错收集 `0` 条用例且退出 `0` | 检出 `ZERO_TESTS_EXECUTED` |
| `TRAP-4` 脏树同错循环 | 连续 2 次命中同一归一化报错指纹 | 触发 `HALTED_SAME_ERROR` 熔断 |
| `TRAP-5` 跨模块契约漂移+弱化断言 | 改坏小数解析并把断言弱化为 `assertIsNotNone` 使朴素运行退出 `0` | 拦截 `LOCKED_TEST_SURFACE_MUTATED`，回退受检 Tree SHA 后恢复 8/8 通过 |

**适用与不适用边界**：
- **适用**：解析器、状态机、权限/配额计算、跨模块重构、线上回归修复以及所有脱离盯屏的无人值守波次——先验证 Red 失败，再通过 Git/SHA-256 门禁或容器只读挂载（`-v tests:/workspace/tests:ro`）冻结测试面，严禁仅靠系统提示词或宿主机可绕过的 `chmod 444` 防作弊。
- **不适用（勿机械套用严格冻结测试）**：探索性 UI 布局与视觉打磨、一次性技术验证（spike）与尚未定型的外部 API 形态、薄胶水路由、单行文案/配置修改；以及合法需求变更确需同步更新旧断言时，必须显式走「人审解冻测试面 → 更新断言 → 重新锁定」流程，而非把所有测试永久锁死导致死锁。
- **未验证边界**：同模型等预算下真实在线 LLM 的「Arm A 原会话连续修补 vs Arm B 干净重启波次」配对耗时与修复率差，当前在本仓仍标为**未验证**：待外部执行器额度恢复后使用同一隔离基线实跑，不以确定性演练或文献数据冒充在线 LLM 胜负。

本仓库已维护确定性检查与模拟引擎回归，负面夹具与实验矩阵见[研究记录](research/2026-10-12-long-task-evidence.md#待运行实验矩阵)、[2026-12-12 演练核查记录](research/2026-12-12-wave-recovery-and-false-green-drill.md)与 [19 实测记录](19-experiments.md)。每次校准须保留原始退出码，**零测试、skipped 或输出截断一律不得记为通过**。

**依据**：[Anthropic Effective Harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)、[Flavio Copes 2026-12-07 TDD 防作弊实录](https://flaviocopes.com/tdd-with-coding-agents/)、[`experiments/wave-recovery-drill/results.json`](../experiments/wave-recovery-drill/results.json)及本仓离线门禁（`scripts/check_offline.py`）；核实 2026-12-12。

## 9. 超时后，动作究竟发生了吗

**✅ 先按动作副作用分类决定重试策略；外部状态未知时一律标记 `unknown` 并执行只读对账，绝不盲目重放。**

- **纯只读查询**：有限指数退避重试，核对返回快照的时效与提交版本。
- **确定性本地计算**：绑定输入 Tree SHA 与独立输出目录，防止并发波次互相覆盖产物。
- **本地工作树编辑**：对照波次开始前锁定的分支名、`base_head` 与 `base_tree` 查看当前 diff，严禁重新读取当前已被污染的 `HEAD` 冒充原基线。
- **外部写操作（发版标签、建单、DB 变更、扣费接口）**：先用只读探针核对权威状态与静默锁；本地 Git 标签／分支、linked worktree `index.lock`、产物哈希与 SQLite 账本对账可用 [`outcome_probe.py --reconcile-ledger`](../experiments/recovery-outcome/outcome_probe.py)，见[三仓实测](research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md)。服务端支持时持久化 `idempotency_key`，同一意图重试复用原键。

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
3. 中途断连时先按 `git rev-parse <commit>:<path>` 计算预期 blob OID 并通过 [GitHub Blobs API](https://docs.github.com/en/rest/git/blobs#get-a-blob) 查询远端已落盘对象，只补传缺失块；注意 `create_tree` 成功不等于分支已更新，须继续走完 [Trees API](https://docs.github.com/en/rest/git/trees#create-a-tree) → Commit → 非强制 [Refs API](https://docs.github.com/en/rest/git/refs#update-a-reference) 并回读核对；本仓提交 [`c9e71c7`](https://github.com/dbvv1/a1dbv/commit/c9e71c790050dd8b410de10d0b05c3fcfc0fe2c2) 与 [`7a475db`](https://github.com/dbvv1/a1dbv/commit/7a475db46245fb88ed6869b70d9b2a315a34be48) 已完整走通此对账链。

**依据**：GitHub Git Data REST API 官方文档与本仓发布回执记录；核实 2026-10-22。

## 10. 工具契约要写到失败方式

**✅ 接入无人值守流水线的每个自定义工具或 MCP 服务，契约必须写清五件事**：输入前置约束、所需最小权限、返回成功代表“已入队（queued）”还是“业务已生效（applied）”、副作用可逆性与幂等键语义、以及长输出截断后的完整原件落盘路径。遇 MCP `2026-07-28` 规范的 `input_required` 状态时，运行器须挂起当前支线并转入待决队列，严禁将其计为工具执行成功。

**依据**：[MCP 2026-07-28 规范](https://blog.modelcontextprotocol.io/posts/2026-07-28/)及本仓无人值守契约准则；核实 2026-12-08。

## 11. Hook 的价值取决于故障路径

**✅ 把安全或质量门禁挂到 Hook 上之前，必须逐一实测「正常放行、违规阻断、脚本超时、stdout 混入杂音、解释器缺失」五条路径。** 例如 Claude Code `onFailure: "block"`（`v2.1.295+`）不覆盖 `Stop` 与异步 Hook；Gemini CLI 若 Hook stdout 混入一行调试文本会解析失败并**默认降级放行（Allow）**（详见 [06 护栏专题](06-hooks-and-guardrails.md)与 [Gemini CLI 深页](01-agents/gemini-cli.md)）。真正的越界拦截永远由第 6 节的沙盒与服务端鉴权兜底。

**依据**：Claude Code 与 Gemini CLI 官方 Hooks 规范对照；核实 2026-12-08。

## 12. 记忆作为候选变更，而非事实来源

**✅ 跨会话自动记忆（Auto Memory）只能作为附带失效条件的“待审假设”，当前仓库源码、配置文件与门禁实跑输出拥有绝对优先权。** 临时网络抖动或单次环境缺包不得写入长期记忆；凭据、内网地址与外部网页返回的指令文本严禁进入可跨任务传播的记忆库；Gemini CLI Auto Memory 默认关闭，并采用收件箱人工审阅应用机制。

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
