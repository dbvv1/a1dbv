# 08 · 多 Agent 与并行

## 30 秒选择

**主 Agent 持有共享决定、整合和最终验收。** 自己能做完就不拆；只委派能独立调查或验收的工作。要判断并行是否值得，算到最后一次整合和验收，而不是子 Agent 生成结束。

| 现在的任务 | 先怎么做 |
|---|---|
| 目标紧耦合，或一个 Agent 能保留上下文做完 | **保持单会话**；只读支线确有独立问题时再委派 |
| 有可独立调查或可独立验收的目标 | **✅ 原生按需委派**；多个目标要同时写时才开独立 worktree。先定共享主干只读契约与唯一写者，派发前过[写边界契约门禁](../experiments/worktree-write-contract/check_worktree_contract.py)，收回后过越界 diff + `git merge-tree` 干跑合并与合并态验收 |
| 原生委派缺共享任务状态，或流程必须可重放 | **🧪 再试 Teams／Workflow**；比较质量、总费用和验收完成时间 |
| 审批未决、结果缺失，或不知道已有任务写了哪里 | **⛔ 先核已有动作，不加并发**；硬性只读用实际受限环境 |

**确认可以并行后，把这段给主 Agent：**

```text
在同一个仓库里并行完成这些独立目标：[目标 A]、[目标 B]。
共享决定由主线先定，子任务不得改：[接口／数据契约／权限／验收入口]。
每个目标只写：[文件或模块]；同一共享面只有一个写者。
交回：固定 base SHA、完整 commit／可应用 patch、验证命令与结果、未验证项。
读为主的调查交回压缩结论和 file:line 证据；大段输出写文件只回路径。
完成后由主线逐个核对证据，再按实际文件重叠串行整合，保留原提交；冲突交给最了解上下文的执行者。
代码或契约变化后重验受影响消费者；无关文档合入不用重跑。
```

[交回与整合步骤](#6-操作手册从一个大任务到并行执行) · [工具与权限边界](#21-启动与撤回后台不等于无人值守) · [证据及适用范围](#1-证据)

### 何时提高推理档位 vs 何时加套壳／子 Agent（2026-12 决策表）

**遇到难解或欠定义的单仓问题，优先提高原生推理档位，不要先堆多子 Agent 或重型套壳；子 Agent 仅留给真正独立且能隔离输出／验收的工作。** 下列结论来自 2026-11/12 一手基准与官方复盘，均未做跨模型等美元配对，不宣称某一工具在所有任务下绝对胜出（完整核查见[2026-12-12 实证核查记录](research/2026-12-12-harness-tax-and-effort-audit.md)）。

| 任务特征 | 直接照做的选择 | 实证依据与失败边界 |
|---|---|---|
| **欠定义需求、隐蔽回退分支、复杂单点缺陷排查** | ✅ **先提高单 Agent 推理档位（如 `xhigh`）**；需要轻量结构时再试内置 `/goal`＋`/code-review` | Surge 2026-11（Opus 5.5，100 题 `sudo L7`）：原生 `xhigh` **+11.3 分／3.5× 成本**（追出二次崩溃）；`/goal`+`/code-review` **+3.3 分／1.8×**；Compound Engineering（37 技能／17 Agent）花 **8× 成本**无清晰增益且集体漏掉未付款提前发 Zoom 密码的业务漏洞。局限：单模型、未做等预算匹配 |
| **常规单仓修补、明确边界的日常功能实现** | ✅ **精简工具的单 Agent 直跑，不开子 Agent、不套重编排** | HarnessTax（arXiv:2612.05657v1）：同模型换重套壳中位成本税 **1.33×**、最高 **5.1×**，其中子 Agent 占 Luna 额外成本 72%；Codex 子 Agent 消融在 High 档贵 **3.0×**、耗时 **1.24×**，Max 档贵 **10×–24×**，24 组比较成功率 0/24 统计可检出增益；TB4 上 73% 子 Agent 读文件重复读取已读内容 |
| **独立只读调研、多文件并行审计，或超出单体稳定边界的端到端验收** | ✅ **按需派窄工具子 Agent 或后置独立 Evaluator**，并在每个子 Agent 提示词中**显式复述全部红线与禁令** | Anthropic 2026-03：复古游戏单体 20m/$9 失败 vs 完整套壳 6h/$200 可玩，但明确提示独立 Evaluator 仅在超出单体稳定边界时划算。HarnessTax RQ4 反例：主 Agent 仅在 **24%** 的子 Agent 提示词中复述“禁止联网”，导致未收复述组 26/680 越界抓题（收到复述组 0/187） |
| **模型刚完成跨代升级（如从旧代升到当前主力强模型）** | 🧪 **逐层拆除不再承重的重置／sprint／固定规划链**，保留最终机械验收 | Anthropic 2026-03：Sonnet 4.5 需 context reset → Opus 4.5 撤 reset 改自动压缩 → Opus 4.6 撤 sprint 并把 Evaluator 后移至收尾。本仓未在闭源 CLI 上做等预算在线配对复测（标**未验证**） |

**本仓双仓双臂对照（2026-12-13）：契约明确时不要预升 `high` 档——`high` 增耗 `1.64×–2.19×` token 与 `1.71×–2.36×` 耗时，零正确性增量。** 同模型 `codex-cli 0.172.0` + `gpt-6.2-sol` 交替顺序在两座开源仓隔离 worktree 实测 `low` vs `high`：

| 场景与仓库 | `low` 档 | `high` 档 | 探针与换序盲评 |
|---|---|---|---|
| `bottlepy/bottle@4bf4816` `match_accept_header`（6 项 RFC 9110 不变量） | `97.15s` / `221,178` tok（出 `2,529`）/ `6` 命令（diff `+86`） | `166.18s`（`1.71×`）/ `362,608` tok（`1.64×`，出 `5,757`）/ `12` 命令（diff `+129`） | 均 `10/10`、单测全绿；`low` 档 `2:0` 胜 |
| `oil-oil/oil-ui@6abfc51` `palette`（单点大小写去重常规修补） | `80.64s` / `285,682` tok（出 `1,231`）/ `8` 命令 | `190.62s`（`2.36×`）/ `626,460` tok（`2.19×`，出 `3,940`）/ `21` 命令 | 均 `6/6`、单测全绿；`low` 档 `2:0` 胜 |

- **升档阈值**：不要把“多条显式不变量”误判为“需要预升 `high`”——规则写清时从 `low`/默认档起步，仅在需求欠定义、跨模块隐蔽回退排查或 `low` 实跑未过验收后再升档。
- **证据与未验证范围**：属**本仓双仓双臂对照**（**他仓采用 0**）；仅测 `gpt-6.2-sol` 单模型两档与契约明确任务，`xhigh`、真正欠定义故障排查及跨模型实扣账单**尚未验证**。

**依据**：[HarnessTax (arXiv:2612.05657v1)](https://arxiv.org/html/2612.05657v1)、[Surge AI Harness Benchmark (2026-11)](https://surgehq.ai/blog/benchmarking-coding-agent-harnesses)、[Anthropic Harness Design (2026-03)](https://www.anthropic.com/research/harness-design-long-running-apps)、[本轮核查记录](research/2026-12-12-harness-tax-and-effort-audit.md)、本仓双仓双臂对照（2026-12-13，他仓采用 0）；核实 2026-12-13。

### 何时可并行 Worktree vs 何时必串行（2026-12 写契约门槛）

**裸 Git Worktree 只隔离工作目录与 `.git/index.lock`，挡不住共享热点争用、编号迁移碰撞与零冲突静默语义回归；能否并行不看“能不能开分支”，看“能否在派发前签出互不相交的写边界契约”。** 完整核查见[多 Agent Worktree 写边界契约核查记录](research/2026-12-12-multi-agent-worktree-write-contract-audit.md)。

| 场景特征 | 门槛判断 | 必须配套动作与失败反例 |
|---|---|---|
| **共享主干改动**：公共类型/工具函数签名、DB schema、路由注册表及 `package.json`/`go.mod` 锁文件 | ⛔ **必串行**（先落主干再扇出） | 并发分支一方改公共函数必填参数、另一方沿旧签名新增调用时，两支各自单测全绿且 `git merge` 零冲突，合入后集成才报运行时异常；先在主干定好共享签名再推进，既避免静默语义破坏又省去合并返工与约三成并行 token 开销（完整配对数据见节末实测记录） |
| **高耦合跨文件模块 / 小型自包含单仓 / 1–3 分钟级短小叶节点改动** | ⛔ **默认单 Agent 串行**（仅在快冷启动 CLI 且愿付并行 token 税换墙钟时考虑拆树） | STORM（arXiv:2605.20563v1）实测高耦合仓裸 `GitWorktree` 通过率骤降至 **36.3%**（低耦合 82.1%）；1–3 分钟短改动拆双 Worktree 在高冷启动宿主上端到端反慢，即便在快冷启动 CLI 下省约 20% 墙钟耗时，总 token 也会增加约 **1.36×** |
| **2–3 个真正不相交且单支增量耗时明显高于会话冷启动开销的叶节点模块**（独立重型页面、独立长程子命令、独立多文件重构/审计） | ✅ **可并行 Worktree**（上限 2–3 写者） | 派发前明确独占写路径；复杂多树并行可用[离线写契约与三路干跑合并门禁](../experiments/worktree-write-contract/check_worktree_contract.py)拦截 glob 重叠、无主热点与依赖环。收子 worktree 回执时按[长任务回执校验](decisions/long-tasks.md#子代理分派决策树与落盘回执完整性校验)绑定目标树（见[跨 worktree 实测](research/2026-12-13-long-tasks-worktree-handover-oss-trial.md)），验完越界 diff、带收据或已提交分支 `git merge-tree --write-tree` 与迁移序号碰撞后，**必须跑合并态集成测试** |

**依据**：[OpenReview uFeEnUBabz](https://openreview.net/forum?id=uFeEnUBabz)（2026-11-18）、[Flavio Copes](https://flaviocopes.com/parallel-agent-conflicts/)（2026-12-11）、[STORM arXiv:2605.20563v1](https://arxiv.org/html/2605.20563v1)（2026-05-19）、[两仓写契约](research/2026-12-13-worktree-write-contract-oss-trial.md)、[三仓派发](research/2026-12-17-multi-agent-dispatch-guard-and-handover-oss-trial.md)与 [Monorepo 四仓实测](research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)；他仓采用 0，重型双 Worktree 加速比、Claude 并发配对与账单**未验证**。核实 2026-12-13。

### 多模型分工路由 vs 廉价级联：角色边界、缓存黏性与静默错改实测（2026-12）

**多 Agent 降本不等于“主会话中途切小模型”或“无测试预言机盲目级联”：只读导航用独立短前缀轻量子 Agent 才稳妥省钱，主会话内保持热缓存模型黏性，级联仅在「强本地确定性测试预言机」且「实付单任务价差 ≥ 5×」时成立。** 完整实证与 40 题真实配对回放见[02 §2.2](02-models-and-cost.md#22-多模型分级路由与级联门槛)与[2026-12-12 真实配对级联实测](research/2026-12-12-model-cascade-real-paired-replay.md)。

- **✅ 独立短前缀子 Agent 承接只读检索（`navigate`）**：只传 2K–6K token 局部检索目标，不把主会话 100K 历史带给轻量模型，从而避免击穿主线 Prompt Cache；
- **⛔ 主会话热缓存期内不中途降级切模型**：Claude Code 官方 Prompt Caching 文档将 `/model` 与 `opusplan` 模式切换列为缓存失效动作，OpenChamber（2026-11-11）亦指出冷启动重算整段前缀可能反超留在热前沿（同模型只调 effort 见 [02 换档保留缓存](02-models-and-cost.md#同模型换推理档保留缓存前缀)）；
- **⛔ 规划（`plan`）不降级、无预言机或低价差不级联**：无测试预言机仅按退出码级联易放过静默错改，实付价差不足也会因难题选择偏差反贵（对照表见 [02 §2.2](02-models-and-cost.md#22-多模型分级路由与级联门槛)）。派发前可用[离线路由/级联仿真与配对回放器](../experiments/model-routing-cascade-sim/README.md)直接回放 Claude Code／Codex 原始轨迹目录或 [22 · A/B 导出臂](22-agent-evaluation.md) 核验 $w_{\text{esc}} < p^*_{\text{avg}}$；见[多客户端轨迹实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md)，他仓采用 `0`，在线路由延迟与分类器训练**未验证**。

## 1. 证据

**这些证据共同支持的默认是：先减少共享写入与语义依赖，再按任务的整合与质量代价决定并行程度。**

| 来源 | 发现 |
|---|---|
| Anthropic C 编译器项目 | 2026-02-05，Opus 4.6 多实例、跨会话编译器压力实验展示专业分工；兼容、性能与修改回归仍有缺口，同一瓶颈会引起互相覆盖。项目日历跨度不是单次自主时长，产出规模不是质量证明 |
| **AI Agent PR 的合并冲突**（论文 v2） | 抽样 747 对、可评估 716 对：同类 Agent 为 119/601，不同 Agent 为 48/115。历史同时开放 PR 的文本合并观察不能支持同厂／异厂团队配对选择；先减少共享修改与语义依赖 |
| **CodeCRDT**（论文 v1） | 六项小型 UI 任务、两模式、各 50 次；有任务加速 21.1%，有任务慢 39.4%。终点为模型评估完成，不是交付验收；语义冲突仅 60/600 初步人工抽查，不能当完整冲突率。按具体任务的整合与质量代价选择 |
| **Co-Coder**（论文 v1，§4.2/表2） | 按依赖切分后，CodeProjectEval 平均单元测试通过比例由 20.1% 到 34.1%，生成阶段用时 2756→1315 秒；**计时排除测试**，不是完整交付提速。此处18项目、各3次，均用 gpt-5-mini；不能当当前 Claude 原生团队效果 |
| **Coding agent teams**（论文 v1，2026-10-12，表4） | ProgramBench 的 Sol 单体 PIV：reward .58、$0.38、2.5分钟；仅规划异步团队：.64、$1.24、5.1分钟。**质量提高但更贵、更慢**；各配置未匹配预算。详细口径与正反例见[研究记录](research/2026-10-12-experiment-records.md#外部并行研究预算与交付口径) |
| Systima 历史报告，2026-07-12 | Claude Code 2.1.207 的单次小任务，直接做与双子 Agent 的累计输入量为 12.1 万／51.3 万（含缓存）；旧版本、网关和小样本限制见 [S1c](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)，不是当前费用或额度的固定倍率 |
| HN 与 Lobsters 实践者 | 对正确性要求高的工作上，2–3 个专注的 Agent 比 6–8 个互相竞争的更可靠；“瓶颈在**理解**而不在生成，Agent 集群只加快生成”；有人一下开了 7 个子 Agent，还没完成就把额度烧光了 |
| Anthropic 对 Opus 5.5 的建议 | 审计、迁移、跨大代码库的评审适合拆给子 Agent 并行，**但主 Agent 要逐个检查子 Agent 交回的证据**，最后汇总成一张表 |
| Anthropic 多 Agent 研究系统（2025-06） | Opus 4 主 Agent 加 Sonnet 4 子 Agent，在内部研究评测上比单 Agent 的 Opus 4 **高 90.2%**；BrowseComp 上 95% 的表现差异由三个因素解释，**仅 token 用量就占 80%**；Agent 的 token 消耗约是聊天的 4 倍，多 Agent 约 **15 倍**。早期失败：简单问题也开 50 个子 Agent、子 Agent 之间重复劳动、互相发太多消息 |
| Cognition，2025-06 原文与 2026-04 修订 | 对并行写入的冲突警告仍保留；已采用单一写入者配合其他 Agent 提供分析。评审不预载编码会话，由 diff 重查依据；咨询则需要当前任务上下文。不能把旧文的完整轨迹共享当统一规则；未公开同任务对照产物，见[核查范围](research/2026-10-12-experiment-records.md#cognition上下文按角色选择) |
| Claude Code Agent Teams 文档 | 建议起步 3–5 个队员，每人 5–6 个任务；“3 个专注的队员常常胜过 5 个分散的”；token 成本随队员数**线性增长**；新手先从**研究和评审**开始，不要一上来就并行写代码 |
| 本仓早期实测（E2） | 同一道单文件定位反复跑，不是跨任务结论。直接做与拆给 2 个子 Agent 都找全；该题直接做更快、更便宜。见 [19 实测记录](19-experiments.md#5-e2子-agent-的成本) |

**依据**： Anthropic [C 编译器项目](https://www.anthropic.com/engineering/building-c-compiler)、[多 Agent 研究系统](https://www.anthropic.com/engineering/multi-agent-research-system)、Claude Code Agent Teams 文档、Opus 5.5 指南； [AI Agent PR 合并冲突论文 v2](https://arxiv.org/html/2607.04697v2)、[CodeCRDT 论文 v1](https://arxiv.org/html/2510.18893v1)、[Co-Coder 论文 v1](https://arxiv.org/html/2606.00953v1)、[Coding agent teams 论文 v1](https://arxiv.org/html/2610.17471v1)； [Systima 历史报告](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)； HN 与 Lobsters 实践者； Cognition [2026-04 修订](https://cognition.com/blog/multi-agents-working)； E2；核实 2026-10-18。

<a id="当前最高水平与默认的变化"></a>

### 公开案例支持什么

**原生主 Agent 可按需协调完整任务。** Cursor 团队的 2026-09-23 实践：撤掉强制鼓励探索委派的提示，由已学会该能力的模型选择；不是取消子 Agent。

**独立实践支持保留自主大轮次。** Willison 的 Battle Drones（10-20）用 Opus 5.5／Ultracode 协调多 Agent 过夜修改，作者之后试玩；这支持“人审结果、需要时改目标”，不证明多 Agent 比单体更快。

| 同题选择 | 比较后的默认与撤回 | 第二来源及边界 |
|---|---|---|
| 原生按需，还是显式固定分工 | 原生能覆盖问题就沿用；漏掉独立证据或关键路径等待时才明确拆分 | Willison 的实际采用与 Cursor 的提示删减相互补充 |
| 为质量加队员，还是为速度加队员 | 先找任务瓶颈；费用、质量、整合后等待分别验 | Cohere Labs 的 10-12 评测出现质量提高但更慢、更贵的团队；独立于被评厂商，但自身也是模型厂商，且所测为较早代模型 |
| 让人转发每次交接，还是由 lead 汇总 | ✅ 由 lead 收集证据、处理矛盾；确需逐次人判断才试人工中转 | APM 作者的配对研究中控制感与客观结果并不同步；五月至六月的整框架比较不是当前原生团队的单因素实验 |

权限、恢复与隔离仍按下文各客户端入口契约核实（协调方式对照见[原生协调与人工中转](research/2026-10-12-experiment-records.md#p70原生协调与人工中转)）。

**依据**： Cursor 团队 [9-23 原文](https://cursor.com/blog/improved-token-efficiency)； Willison [Battle Drones（10-20）](https://simonwillison.net/2026/Oct/20/battledrones/)； [Cohere Labs 的 10-12 评测](https://arxiv.org/html/2610.17471v1)、[APM 作者的配对研究](https://agentic-project-management.dev/research/)、[原生协调与人工中转的独立来源比较](research/2026-10-12-experiment-records.md#p70原生协调与人工中转)；核实 2026-10-22。

### 旧角色链要不要改成 Skill？

**🧪 先试合并共享同一任务状态的串行角色，不把每个子 Agent 原样改名为 Skill。** 适合自建的“规划→领域判断→执行”链；独立评审、可并行调查和确需权限隔离的执行者仍有单独上下文的理由。Anthropic 10-22 迁移指南讨论企业 Agent 架构，不能直接证明编码任务的最优拓扑。

1. **先保知识与行为，再去角色包装。** 原领域规则、工具和验收不变，比较原链与主循环＋按需知识；权限与硬前提由实际工具执行，不随提示删减撤掉。
2. **分清少交接的收益与 Skill 的收益。** 替代路线成立后，若要判断知识包是否必要，再保持工具、去掉候选 Skill 比较；没有独有知识就可只留工具，不强制造一个包。
3. **检查旁路，不只看总分。** 主循环新拿到工具后，可能绕过仍需其他知识的邻接任务；看原来跨角色的数据是否真的传到最终结果。发现必要行为退化，就修路由／知识或恢复原分工。

该套件官方标明为不维护的参考实现，仅借用其拆合判断步骤，不作生产依赖。

Kim Olsen 的 10-23 报价 Agent 试验恰好说明归因问题：单循环每次加载全部 Skill，观察到的差异不能归给按需加载；多体组又只转发问题、不传原邮件且用自由文本交接。它支持检查交接丢失，不证明单循环普遍胜过良好分工。

以上是官方指南、固定开源步骤、作者试验与 Reddit 原讨论的核查；中文检索仅找到转述，未作独立采用证据。

**依据**： Anthropic [10-22 迁移指南](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop)； [固定迁移步骤](https://github.com/anthropics/single-agent-loop-kit/blob/c43796287b83bec847db923f07131d1cc8de750d/skill/steps/03-fold.md)源码； [Kim Olsen 的 10-23 报价 Agent 试验](https://dev.to/kimolsen/ai-sales-agent-test-four-subagents-vs-one-loop-with-skills-58eg)； [Reddit 原讨论](https://www.reddit.com/r/ClaudeAI/comments/1xdwquj/anthropics_new_guide_oct_22_argues_most_agents/)； 采用范围；核实 2026-10-24。

### 两种立场怎么调和

**先判断子任务是否独立，再决定并行方式：读为主的任务可按需委派并行，写为主的任务保持单线程，或先定接口再按模块并行。** Anthropic 的研究系统与 Cognition 的编码实践面对不同任务；Cognition 已在 2026 年明确修订早期立场：

```mermaid
flowchart TD
  Task["准备拆分一项多步骤任务"] --> Q1{"主要是只读调查 / 评审，还是修改代码？"}
  Q1 -->|"只读检索、多渠道调研、独立风险审查"| ReadPar["按需并行派只读子 Agent（交回压缩结论 + 文件行号，主线统一裁决）"]
  Q1 -->|"需要写入代码与状态"| Q2{"子模块间的共享接口与数据契约是否已冻结？"}
  Q2 -->|"未冻结，每步修改互相牵连"| Single["保持单主线连续实现（避免合并冲突与 2–4 倍 token 膨胀）"]
  Q2 -->|"接口已冻结，可独立编译与单测"| WT["按独立 Git worktree 分派实施 → 最终在集成树跑全量共同验收"]
```

| | 读为主（研究、调查、评审、审计） | 写为主（实现功能、重构） |
|---|---|---|
| 子任务之间 | 可拆成相对独立的问题（需确认） | 每个动作都隐含设计决策，彼此会冲突 |
| 并行的收益 | 可能扩大覆盖；Anthropic 的 token 用量关联表现方差，不是等预算提速或因果分解 | 风格、接口、假设不一致，合并时要返工 |
| 推荐 | 原生按需；确有覆盖／关键路径收益时委派，**交回压缩后的结论和证据** | 单线程 Agent；或者先由一个 Agent（或人）定好接口，再按模块并行 |

**上下文按角色给**：独立评审先给变更与必要验收依据，不默认附上编码者的整段过程；由主 Agent 结合原需求核对发现。需要针对当前难点给建议的咨询 Agent，则带上相关状态、约束与已试路径，缺关键文件先补查。两者都不是空白上下文或全量轨迹的固定配方；沿用 [09 的评审输入](09-review-and-quality.md)。

**Claude Code：一次性缩小文件评审的启动输入。** 若任务所需规则已能写进委派，可用原生 `--agents` 定义临时子 Agent，无需安装评审框架；先用 `claude --version` 确认 **v2.1.271+**。在仓库目录启动（以下为 Bash／zsh）：

```sh
claude --agents '{"focused-reviewer":{"description":"核对指定文件与验收要求","prompt":"只核对委派中的工件、验收和必要项目规则；缺规则先报告，不猜测。指出具体文件证据；不能执行的验收标未验。","tools":["Read","Glob","Grep"],"omitClaudeMd":true}}'
```

随后明确要求使用 `focused-reviewer`，给实际变更文件、验收条件及必须遵守的项目规则；在委派记录核对确实调用了它。该定义只在本次会话存在，不固定模型；实际选择还受调用参数与子 Agent 模型配置影响。这里只适合文件核对，不能运行测试或接收浏览器页面；这些验收仍交给具备对应工具的执行者，不用“只读评审”替代实际接收。

`omitClaudeMd` 仅省略启动时的用户／项目／本地 CLAUDE.md 注入，不保证盲审；工作于子目录时仍会加载适用规则，也不适用于 `--agent` 主会话入口。依赖大量项目约定而无法完整交接时保留默认加载。结论来自官方子 Agent 入口与[源码／社区反例](research/2026-10-12-experiment-records.md#窄评审按任务缩小启动输入)。

审计和评审中的独立调查较容易并行；迁移要分开看：调查可读并行，实际修改必须先对齐共享接口、数据契约和依赖顺序，再验证整合结果。**文件不同不代表语义独立**。这与 Anthropic 研究系统及 Agent Teams 对依赖与协调成本的限制一致。

并行加速 11–52%、耦合任务慢 5.8% 两个数字没有可核查出处，不采用。

**依据**： [Anthropic 多 Agent 研究系统](https://www.anthropic.com/engineering/multi-agent-research-system)、[Agent Teams 对依赖与协调成本的限制](https://code.claude.com/docs/en/agent-teams#when-to-use-agent-teams)、[子 Agent 官方入口](https://code.claude.com/docs/en/sub-agents#what-loads-at-startup)； Cognition [2026-04 修订](https://cognition.com/blog/multi-agents-working)； 选择与采用建议；核实 2026-10-18。

<a id="2-claude-code-的-5-种并行方式官方文档-一手"></a>

## 2. Claude Code 的 5 种并行方式

**默认先用原生 Subagent 按需委派；需要独立派发、持续协作或可重放编排时，再按协调者、通信与隔离条件选 Agent View、Agent Teams、Dynamic Workflow 或 Projects。**

| 方式 | 谁来协调 | Agent 之间通信 | 文件隔离 | 状态 |
|---|---|---|---|---|
| **Subagents** | Claude 在一个会话内委派、收集结果 | 主会话收集结果；具名 Agent 可传消息 | 可以给每个子 Agent 配 worktree | 会话内委派 |
| **Agent View**（`claude agents`） | 你派发独立任务，回头再看 | 只向你汇报（可用跨会话消息） | 派发后的会话会自动进入独立 worktree | 研究预览 |
| **Agent Teams** | 由 Claude 担任 lead，负责计划、分配和监督 | 队员之间直接发消息，共享任务列表 | **不自动隔离**，需要按文件划分任务 | 实验，默认关闭 |
| **Dynamic Workflows** | 由一个**脚本**持有计划，而不是靠 Claude 一轮轮判断 | 脚本组织结果与交叉验证 | 需另选隔离方式 | 按账户／入口启用 |
| **Projects** | 长期对话协调线程；云端可离机继续，需本地资源时另选 Remote Control | 云端共享项目上下文；本机线程不预载项目 memory | 按云端／本机路径核环境，本机须唤醒且连接运行 | 公测；[入口及版本条件](01-agents/claude-code.md#33-并行与自动化5-种并行方式) |

辅助：`--worktree`、`.worktreeinclude`（复制匹配的忽略文件）、`worktree.sparsePaths`、跨会话消息、`/batch`（拆成 5–30 个 worktree 子 Agent）。

**怎么选**：
- 支线调查会把主对话塞满 → **Subagent**
- 手上有几个独立任务，想交出去、只在需要时介入 → **Agent View**
- 迁移先按 [15 §5](15-task-playbooks.md#5-大规模迁移与升级)选改法并试点，再选调度；迁移或审计确需可重放编排时试 **Dynamic Workflow**，脚本调度可用 `claude -p`，独立单元可选 `/batch`，不只按文件数量决定
- 需要多个 Agent 持续协作讨论 → **Agent Teams**（实验功能，token 消耗大）

**依据**： Claude Code 官方并行入口文档与版本条件（见文末来源）；核实 2026-10-08。

### 2.1 启动与撤回：后台不等于无人值守

- **普通子 Agent**：审批提示应回主会话；无人值守任务若会需要新审批，先拆出该步骤，别靠扩大权限消除等待。`/tasks` 查看并停止当前会话后台任务，不能把“已派发”当完成。
- **Agent Teams**：仍为实验；开启后，主会话给调用加 `name` 可将子 Agent 转成队员，frontmatter 的 worktree 隔离不能阻止转换。需隔离时让本次调用显式传 `isolation` 并核实际目录，或关闭 Teams。in-process 队员不能由 `/resume`／`/rewind` 恢复。需要可靠续接时先用单层委派；恢复后核实队员与产物再派发，不对旧名单继续发任务。
- **Dynamic Workflow**：适合可重复的批量调查／迁移；需要阶段间人工签字就拆成多个 run。重启可能重跑失败 Agent 之后已完成的 Agent，涉及提交、上传等写入时先按 [20 的对账建议](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)核实际结果，再决定恢复。

不同宿主的提示与结果投递仍有[公开失败报告](research/2026-10-12-experiment-records.md#子agent宿主契约并发权限与恢复)。

**依据**： [Subagents](https://code.claude.com/docs/en/sub-agents#run-subagents-in-foreground-or-background)、[Teams 限制](https://code.claude.com/docs/en/agent-teams#limitations)、[Workflow 恢复](https://code.claude.com/docs/en/workflows#which-agents-run-again)； 选择；核实 2026-10-15（UTC+8）。

## 3. 第三方编排工具

**先用厂商内置的并行能力，确实不够再考虑第三方编排。** 厂商内置的并行能力越来越强，第三方编排工具的生存空间在缩小。

| 工具 | 形态 | 评级 |
|---|---|---|
| Claude Squad | tmux + worktree 的终端 TUI，支持 Claude Code、Codex、Gemini、Aider | 🧪 |
| Conductor | 本地 worktree／Cloud microVM；[已撤回停运计划](#服务状态不要照旧停运新闻搬家)，桌面、iOS 与 API 入口仍分别核对 | 🧪 核实际环境、权限与套餐；厂商隔离声明不代替项目验收 |
| container-use（Dagger） | 每个 Agent 一个容器加 git 分支 | 🧪（需要隔离运行环境时） |
| Happy Coder | 在手机或桌面上并行控制多个 Claude Code | 👀 |
| Vibe Kanban | 原公司与托管服务终止；官方称本地 workspaces 可继续用、项目转社区维护 | 👀 按维护承受能力选择本地版，暂缓依赖原托管协作；不据公告保证当前社区活跃 |
| Cursor 3 Agents Window、Codex 指挥中心 | 厂商内置 | 🧪 |

**依据**： [Claude Squad](https://github.com/smtg-ai/claude-squad)、[Conductor](https://www.conductor.build/)、[Cloud FAQ](https://www.conductor.build/docs/cloud/faq)、[container-use](https://github.com/dagger/container-use)、[Happy Coder](https://github.com/slopus/happy)、[Vibe Kanban](https://github.com/BloopAI/vibe-kanban)、[停运范围](https://www.vibekanban.com/blog/shutdown)；核实 2026-10-08。

### 服务状态：不要照旧停运新闻搬家

**Conductor 已撤回停运计划；Jules 则按官方时间表已进入只读期，两者不要混用迁移时间表。** Conductor 0.93.0 更新记录中 Cloud 的 11 月 13 日只读、11 月 20 日关闭安排已划去，11 月 13 日的 0.94.2 明确继续开发。既有用户不必因旧日期强制换工具；仍需核自己工作区的访问与任务结果。HN 原帖既有对撤回决定和信任的质疑，也有迁往 T3 Code 后仍认可 Conductor 工作树清理与标签体验的反馈，公告不等于可靠性实测。

Google 10 月 29 日公告则明确：Jules 在 11 月 11 日后只读，12 月 31 日结束服务，不再作为新异步任务入口。GitHub 上已有代码、分支和 PR 留在原处；仅保存在 Jules 的配置与历史按官方导出说明另存。导出包含环境变量值，不能直接提交公开仓库。本仓只核公开状态与导出说明，未登录或执行导出。

**依据**：[Conductor 已修订公告](https://www.conductor.build/announcement)、[0.93.0 的修订](https://www.conductor.build/changelog/0.93.0-conductor-is-joining-meta)、[0.94.2](https://www.conductor.build/changelog/0.94.2-conductor-is-back)及[发布日期](https://www.conductor.build/)、[HN 原帖与正反评论](https://news.ycombinator.com/item?id=50473888)、[Jules 官方结束服务与导出说明](https://jules.google/docs/changelog/2026-10-29)；核实 2026-11-15。其他工具的上方核实日不变。

### 工作树管理：何时补 Worktrunk

**🧪 新工作树总要重新准备依赖时，可试 Worktrunk 的同步创建 hook。** 在 `.worktreeinclude` 只列 `node_modules/`，将 `.config/wt.toml` 的 `[pre-start]` 配成 `copy = "wt step copy-ignored --require-include"`；把配置提交到创建基线后，执行 `wt switch --create task-a --base main --no-cd --execute npm -- test`，复制完成才启动现有测试。[配置与重放](../experiments/worktrunk-ready.md)给出完整入口；缺少清单时该复制命令只跳过、不报错，就绪仍须由测试验收。已有 Git＋准备脚本或 Agent 客户端入口够用时不必换；管理器不额外隔离数据库、端口等外部资源。

**本仓 v0.81.0 实试跑通“两树准备后可测试，一树改坏依赖不影响另一树”。** 使用真实 semver 依赖与自编消费断言，实际是完整文件复制；不是生产应用、模型提效或复制速度评测。准备失败会阻断启动但保留已建树，修复后应显式运行 `wt hook pre-start` 再启动，而不是直接跳过 hook。使用者反馈见[结果与使用者反馈](../experiments/worktrunk-ready.md)。

**依据**： [Worktrunk](https://github.com/max-sixty/worktrunk) 官方配置； 适用条件； v0.81.0 结果与使用者反馈；核实 2026-10-24。

### 有依赖的分支：更新父层，再接续消费者

🧪 **独立任务仍用普通 worktree；子任务要接着尚未合入的父层修改时，可试官方 `github/gh-stack`。** 它管理分支依赖与重新基于父层的接续，不替 Agent 判断冲突该保留哪种业务语义。不是同名的 `boneskull/gh-stack`，也不要求为已有简单流程引入整套编排器。

最短操作：在已建立、各自提交的父层 `contract` 与子层 `consumer` 上，用 `gh stack init --base main contract consumer` 登记依赖；父层修订后，在栈内工作树执行 `gh stack rebase --no-trunk`，只传播栈内父层变化，不更新 trunk。发生冲突时，**按输出到真正持有冲突的工作树处理并暂存**，再 `gh stack rebase --continue`；不要为了恢复而清空另一位 Agent 的目录。

**本仓实试跑通了“父契约更新→子层冲突→换目录恢复→消费者检查”。** 0.2.1 在子层所属树产生冲突；从另一个有在制文件的目录过早 continue 仍失败并保留恢复状态，解决所属树冲突后再从该目录 continue 成功。最终消费者接受新契约、父层成为其祖先，另一目录的已跟踪改动和未跟踪文件均逐字保留。[重放与记录](research/2026-10-22-frontier-trials.md#gh-stack依赖分支与跨目录恢复)是隔离合成试用，未验证远端 PR／合并队列或模型提效。

**带子模块时，不要用 `ignore=all` 压掉 dirty 检查。** [0.3.0 实试与恢复入口](../experiments/gh-stack-submodule/README.md)复现 trunk 更新 pin 后第一层已改写、第二层失败，abort 也可能失败却已恢复部分 refs。先核 journal、实际 refs、index 与子模块 HEAD；仅确认纯 checkout 偏差且无本地工作时，按当前 index 窄路径对齐，再单次 abort 并复查。独立 Git 对照中 `ignore=all` 虽 exit 0，却跳过 pin-only 提交；不能用成功退出替代最终 gitlink 验收。依据为使用者 [#556](https://github.com/github/gh-stack/issues/556)、固定源码和本仓隔离 CLI/Git 实试；核实 2026-10-31。

**先暂停受影响分支的写入者，再重排依赖。** 栈状态与恢复日志在同一 clone 共享；worktree 不是各自独立的栈管理器。若只是独立成果汇总或只有一次小合并，普通 Git 和明确交接通常足够；恢复目录不存在、状态不明时保留现场，不用自动 stash/reset 掩盖问题。

**依据**： [gh-stack 固定版本命令与实现](https://github.com/github/gh-stack/tree/29a36d314be664583705f18e41cebdf2b61ad514)、[GitHub 工作树契约](https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands#worktree-support)； 依赖分支接续； [重放与记录](research/2026-10-22-frontier-trials.md#gh-stack依赖分支与跨目录恢复)； 采用与撤回；核实 2026-10-24。

## 4. 实操建议

**✅ 让主 Agent 汇总与处理矛盾，不默认让人搬运每次交接。** 人介入会改变目标、风险或验收的决定；若逐次审阅本身就是任务要求，再试人工中转。APM 研究的参与者更有信心，却没有明确的总体功能优势；这是旧模型上的整框架比较，不能把差异单独归因于人工中转。

收尾前处理会影响结论的支线结果，明确未返回、已取消及不再相关的工作；不能让主 Agent 先报完成，再把关键反例留在队员会话里。已有充分依据时不机械等待无关支线。

拆分、交回与整合的主路线见 [§6](#6-操作手册从一个大任务到并行执行)；这里保留几条跨任务判断。

1. **分支通过后，还要验生产者与消费者在同一集成树上的契约。** 把变更的字段、单位和失败语义交给依赖方，并在既有验收中检查它实际消费了新行为；干净合并或较高的测试通过比例不能替代这一项。原生测试已覆盖就复用，不另造协调平台。整合失败先[排除测试条件不同和单支已有问题](22-agent-evaluation.md#并行配置按集成依赖接收不只看测试总分)，再归因交接。两项独立研究的限定比较见[依赖接收](research/2026-10-12-experiment-records.md#p72审计补强并行结果按依赖接收)。
2. **按遗漏风险选择独立评审。** 复用原请求、现有验收或已确认规格作为判据，别只交同一份计划摘要；接口或行为约束改变时，先更新受影响的后续任务再派发。简单修改已有充分独立检查时不另开评审会话（见 §6 与[输入交接反证](research/2026-10-12-baml-and-review.md#后续任务相同-brief-与过期接口)）。
3. **按实际状态决定隔离，不把 worktree 当独立运行环境**：Git 配置默认共享；端口、测试数据库与外置输出目录也不会因换分支自动分开。先核对这些资源的实际目标，再决定拆开运行、只串行相关验证，或复用已有隔离环境。`.worktreeinclude` 只复制匹配的忽略文件，复制配置仍可能指向同一服务；稀疏检出减少检出范围，不隔离服务。缓存能按工具契约共享就保留，别把共享编译缓存和可被另一任务替换的最终产物混为一谈。见[状态边界与反证](research/2026-10-12-experiment-records.md#worktree隔离到哪里配置缓存与被测产物)。
4. **监控成本**：先用原生 `/usage`；需要历史诊断时再按 [02](02-models-and-cost.md#31-查异常消耗ccusage-只补历史诊断)试用 ccusage，区分日志估算与账户额度。

**依据**： [APM 研究](https://agentic-project-management.dev/research/thesis/evaluation-results/)； [并行结果按依赖接收](research/2026-10-12-experiment-records.md#p72审计补强并行结果按依赖接收)； 采用建议与收尾条件；核实 2026-10-14。

### 接收已有产物：先核退出条件，再核目标结果

**✅ 保留原生产者单写者，让独立接收者用固定产物和原需求核对实际结果。** 从[固定交付接收模板](../templates/generic/fixed-delivery-review.md#交给审查者的输入)交入版本、当前适用需求与可重放命令；先复用已有检查，再把结果分成硬断言、校准指标和阶段接收决定。权限、数据契约与新增异常等按项目的硬断言检查；胜率、时长等渐进目标报出差距，是否合入按当前 brief 判断。退出码只说明命令覆盖的检查，不直接代替这三个结论。

2026-10-25 的 MOBA-Like 固定模拟产物独立接收中，32 项测试通过；源码核对表明 CLI 仅在异常或回放哈希不符时失败，卡死、超时、时长和难度仍需读输出。回放测试虽核了 hash／status／winner，但限 120 秒且不要求分出胜负，不能证明完整胜局可重放；生产者随后按[既有 reviewer](https://github.com/dbvv1/a1dbv/commit/46a55ea9cf6b57cd683d791d1268de04b640b457) 要求补齐 v1 超时样例重放证据，未用同 seed 的 v2 胜局替代。接手时须按同版本、同种子与完整命令核终局或超时，而非只重跑单测。

**修复改变哈希覆盖的状态时，分开接收输入兼容与终局哈希兼容。** 同一命令仍得到相同胜负和时长，也可能与旧 hash 不兼容；记录变化原因、旧／新 hash 及仍可读取的输入。同一固定版本重放不一致仍须修复。

**这个历史案例把校准差距与阶段合入分开。** 当时 MOBA-Like 的 `--verify-targets normal|mirror|difficulty` 仍逐项保留报告、目标失败退出 1；各 profile 分别检查，不能互相替代。2026-10-26 的 brief 已把这些目标改为渐进校准：能玩、`npm test` 和构建通过、没有新增异常，就合入 `main`，指标差距留在主干继续改。实际可玩证据由产品负责人提供，构建绿不能代替；新增异常或契约破坏也不能归为普通调参差距。该次只改 brief，仍记录 seed136 超时和高难胜率 74%（目标 80%），不是修复超时。

**复查固定历史 JSON 时，在本知识库根目录用下列命令；不接到现行合入门禁。** 正式入口实际运行的 200 局中，CLI 退出 0，报告为 199 终局／1 超时；报告检查退出 1。它核分母、终局、异常、卡死、时长与报告中的抽查重放字段，不执行独立引擎重放，也不评估对称、胜率和技能统计。

```bash
python3 scripts/check_moba_batch.py \
  docs/collaboration/local-jobs/artifacts/B-MOBA-SIMULATION-001/v2-200-seed1.json \
  --games 200 --seed 1 --content-version 2
```

[首轮接入、旧门槛与检查器证据（固定历史版）](https://github.com/dbvv1/a1dbv/blob/123b345b428b2d7c74f9ad08bac277c344c14219/templates/generic/fixed-delivery-review.md#对真实批量-json-加一个接收检查)。

**依据**：
- [固定 CLI 退出条件](https://github.com/dbvv1/MOBA-Like/blob/d5f465ce55e2f2280ba4cfe06ce0bcfad7843ce8/tools/sim.ts#L537-L539)、[回放测试](https://github.com/dbvv1/MOBA-Like/blob/d5f465ce55e2f2280ba4cfe06ce0bcfad7843ce8/tests/replay.test.ts#L7-L28)、[需求目标](https://github.com/dbvv1/MOBA-Like/blob/d5f465ce55e2f2280ba4cfe06ce0bcfad7843ce8/docs/brief.md#自动验收目标)与[生产者回传](collaboration/local-jobs/B-MOBA-SIMULATION-001.md#当前结果)（属生产者回传，非首轮独立接收端运行，未测提效）；
- [8137894 仅改 brief](https://github.com/dbvv1/MOBA-Like/commit/81378940a56ea9e2e9a541b7eeac0a03efaf4377)、[阶段合入要求](https://github.com/dbvv1/MOBA-Like/blob/81378940a56ea9e2e9a541b7eeac0a03efaf4377/docs/brief.md#L37-L62)（核实 2026-10-26）。

## 5. 其他厂商的并行与多 Agent 方式（2026-10）

**需要跨云端任务或 API 层编排时，先核各厂商当前的隔离环境与多 Agent 入口，再决定是否引入。**

| 方式 | 说明 | 来源 |
|---|---|---|
| Codex 云端任务 + **可复用的云端环境** | 准备一次开发环境，之后每个新任务在独立的隔离工作区里启动；适合同时派出多个云端任务 | learn.chatgpt.com |
| OpenAI **Dots** | 常驻 Agent 可以在后台开多个 Agent 并行处理几件事，你继续和它对话 | 同上 |
| OpenAI Responses **多 Agent beta**、Agents API 的多 Agent 编排 | API 层的多 Agent | developers.openai.com |
| Claude **Managed Agents 多 Agent 会话** | 协调者 + 子 Agent 的“名册”；官方建议先只放 `self`（让 Agent 委派给自己的副本），再把读大量资料的子任务交给更便宜的 worker 模型（如 Haiku 5.5）；一个预算由所有线程共享 | Claude API 官方 Skill |

**依据**： learn.chatgpt.com、developers.openai.com、Claude API 官方 Skill；核实 2026-10-08。

### 5.1 Codex 子 Agent：配置作用域先于人数

✅ 当前会话内独立调查可直接委派；自定义角色只在确需复用模型、指令或缩减能力时配置。现行文档与 **Codex 0.162.1 固定源码**均支持 `[agents].max_concurrent_threads_per_session`，旧 `max_threads` 是别名；该字段数的是子线程，不含主线程。默认值随执行后端而异，不把历史“6 个”写成跨宿主保证，也不把并发上限当总费用上限。

**权限在父会话选择。** 角色文件里的 `sandbox_mode`／`approval_policy` 不替换父会话权限；“只读 reviewer”的提示词不构成独立只读沙箱。需要硬性只读时，使用实际只读权限的父会话；交互 CLI 可处理子线程审批，不能展示新审批的非交互入口则会失败。具体有效配置沿 [01](01-agents/codex.md)／[10](10-security.md)核对，不能把 CLI 配置直接套给 ChatGPT Work。

**`.codex/agents/*.toml` 角色校验、内嵌 MCP 与 V2 继承边界**：
- **三必填键与未知键拒载**：`codex --strict-config app-server --print-startup-config` 不解析 `.codex/agents/*.toml`，须走 `app-server` 的 `config/read` 或 [18 · 团队门禁](18-team-adoption.md) 核验 `name`、`description`、`developer_instructions` 均非空且无多文件重名；照搬 Claude 的 `instructions`、`prompt`、`effort`、`maxTurns`、`disallowedTools` 或数组 `tools = ["Read"]` 会整份静默丢弃（[#14451](https://github.com/openai/codex/issues/14451)、[#19399](https://github.com/openai/codex/issues/19399)）。
- **角色内嵌 `[mcp_servers]` 同标扫描**：角色 TOML 平铺主配置 schema，入库前须随 `.codex/config.toml` 一并检查明文密钥、未展开 `${VAR}` 与 `danger-full-access`（详见[子 Agent 角色治理实测](research/2026-12-17-cross-host-subagent-role-schema-and-smuggling-parity-trial.md)）。
- **V2 回退继承核对**：`0.178.0` 中 `multi_agent_v2` 标 `stable`（[#67387](https://github.com/openai/codex/issues/67387)），但 `codex exec` 与工具化 V2 会话中角色的 `sandbox_mode = "read-only"`（[#45482](https://github.com/openai/codex/issues/45482)）与自定义 `model`／`model_reasoning_effort`（[#33881](https://github.com/openai/codex/issues/33881)、[#32587](https://github.com/openai/codex/issues/32587)）仍可能回退继承父会话，验收时须核子线程实际 rollout 元数据。

各宿主配置与反证详见[固定实现／反证](research/2026-10-12-experiment-records.md#子agent宿主契约并发权限与恢复)。

**依据**： [Codex 子 Agent 现行指南](https://learn.chatgpt.com/docs/agent-configuration/subagents#approvals-and-sandbox-controls)、Codex 0.162.1 固定源码； 建议；核实 2026-10-15（UTC+8）。

## 6. 操作手册：从一个大任务到并行执行

按[页首选路和起手提示](#30-秒选择)拆任务。启动前确认审批由谁处理、结果交回哪里；分支可同时写，主干按依赖顺序接收。

| 路线 | 什么时候值得 | 交回与边界 |
|---|---|---|
| **原生按需委派（默认）** | 一个主上下文能说清目标；子任务以读为主，或写入面已经切开；只需短交接 | 子 Agent 通常沿用父会话的权限、账户和计费；读为主交压缩结论与 `file:line` 证据，写为主交完整产物与验证；不同文件不等于语义独立 |
| **独立 worktree** | 多个目标要同时写、互不覆盖；或长任务需要独立检出继续 | 每个树要能独立准备依赖和验证；worktree 只隔离写入，不隔离端口、测试数据库、缓存、服务或账户 |
| **额外编排（Agent Teams／Dynamic Workflow／第三方）** | 需要队员共享任务状态、脚本可重放、跨会话派发，或需要把不同模型／账户显式分开；原生入口覆盖不了 | 协调、审查和 token 成本随规模增长；实验功能按当前版本核恢复与审批；不按人数判断收益 |

工作树的依赖准备与父层接续见 §3 的 Worktrunk／gh-stack 实试；它们减少准备和重放成本，不替 Agent 判断业务语义。

**一个主 Agent 已经能保留必要上下文并完成时，不拆。** 需要频繁来回沟通、多个阶段共享大量上下文、改动很小或对延迟敏感时，子 Agent 的启动与交接成本通常超过收益；官方清单与撤回条件见 §7，强 Agent 下的判断见 §10。只有仍有可独立验收的工作、汇总与评审跟得上时才加并发；2–3 个是起步经验，不是最优数量或可靠性保证，也不按论文的 45% 阈值或 87% 选择准确率给新任务硬路由；[完整候选组评估](research/2026-10-12-experiment-records.md#架构阈值与完整候选组不能按45或87硬路由)显示评价单位与已测输入条件会改变结论。

**先定共享决定，再拆独立写入。** 只读调查可并行，代码写入按依赖而非文件数或固定行数拆分：
- **先收敛共享契约**：开工前由主线固定共享接口、数据 schema、权限／失败语义、验收入口（文档任务固定标题／锚点与格式）及各写入面唯一负责人；两个改动依赖同一未决设计时先收敛再动工。
- **明确交接前置条件**：写清下游等待的是语义决定、类型桩还是完整实现，以及满足哪条断言即可开工；评审积压时立即缩减并发写入数。
- **暂未定稿先交窄桩**：共享契约暂难敲定时先交可用桩与延期验收条件，紧耦合逻辑保持同一执行者完成，不靠删减需求硬拆并发。

**同一文件的不同区段也属于一个写入面。** [Cline 的真实并发编辑](../experiments/cline-parallel-edits/README.md)中，基线两工具都报成功，磁盘却丢掉一项修改；既有候选只在同一已加载 SDK 运行时用路径队列修正，不覆盖其他进程、重复包实例或外部编辑器。仍按单写者组织，最终核磁盘与业务消费者，不能用工具成功回复代替整合验收。实测核实于 2026-11-02，未提升长程路线评级。

**子任务交回必须具备四项可复验要素，才能进入主线合入：**
1. **固定基线与完整产物**：明确 base SHA，附上 commit／branch、可直接应用的 patch 或完整文件正文（不收纯摘要）。
2. **指向自身产物的实跑回执**：给出验证命令、退出码与关键输出，核对启动目录、服务唯一端点、隔离测试库及产物哈希，严禁拿共享开发服或旧工作区残留文件充当绿灯。
3. **显式缺口清单**：单列未跑检查与缺失权限／环境。
4. **契约对齐确认**：说明共享接口遵守情况；协调器在合入目标分支后须基于最终树重跑验收，不把子分支绿灯直接视为合入通过。

**跨模块可复验交接最小串联**：`08 worktree` → `06 Hook` → `21 收据校验` → `09 评审分流`。在独立 worktree 中用 `GUARD_ALLOWED_WRITE_PREFIXES` 约束写入面，并把 `STOP_RECEIPT_OUT` 显式指向该 worktree 专属 `git-dir`——切勿落在工作树内部，否则写入收据本身会改变 `tree_sha` 导致下游 `docs/21` 报 `stale_tree_sha`：

```bash
RECEIPT="$(git -C "$WT_DIR" rev-parse --path-format=absolute --git-dir)/handoff_receipt.json"
TASK_ID="${TASK_ID:-task-01}" SPEC_REV="${SPEC_REV:-r1}" STEPS_USED="${STEPS_USED:-1}" MAX_STEPS="${MAX_STEPS:-12}"
GUARD_ALLOWED_WRITE_PREFIXES="src/,test/" STOP_TASK_ID="$TASK_ID" STOP_SPEC_REVISION="$SPEC_REV" \
  STOP_STEPS_USED="$STEPS_USED" STOP_VERIFY_CMD="<测试命令>" STOP_RECEIPT_OUT="$RECEIPT" \
  python3 .hooks/stop_verify.py < stop_payload.json
python3 scripts/verify_receipt.py --repo "$WT_DIR" --receipt "$RECEIPT" --require-gate stop-verify \
  --spec-revision "$SPEC_REV" --max-steps "$MAX_STEPS"
python3 scripts/triage_diff.py --repo "$WT_DIR" --worktree --receipt "$RECEIPT" --require-gate stop-verify \
  --task-id "$TASK_ID" --spec-revision "$SPEC_REV" --max-steps "$MAX_STEPS" --enforce-receipt
```

> 实测校准（2026-12-13）：上述四步串联已通过独立 worktree、独立克隆与 Monorepo 子包复验，详见[四模块交接双仓实测](research/2026-12-13-cross-module-worktree-stop-receipt-triage-oss-trial.md)、[子包写域及单入口门禁五仓实测](research/2026-12-18-hook-stub-subpackage-scope-and-single-entry-gate-oss-trial.md)、[Stop 步数及收据闭锁五仓实测](research/2026-12-19-stop-steps-receipt-verifiers-loop-preflight-and-posix-ancestors-oss-trial.md)与[治理软链、TAP 循环与评审契约五仓实测](research/2026-12-19-governance-link-parity-tap-loops-regex-lexer-and-triage-contract-oss-trial.md)。

**收回来的顺序是先核证据，再做一次有效独审。** 主线逐个核对子任务交回的证据，不只看摘要；矛盾处回到原需求、验收或真实消费者判断。需要独立审查时，一次全新上下文覆盖本次 delta、推荐与证据即可；已有可信审查可直接复用，修订只复查变化，不例行叠加第二轮同题审查。代码或契约变化后重验受影响路径；无关文档合入不使既有消费者验证失效。判断不了新审查是否补上缺口时，按 [09 的评审层](09-review-and-quality.md#按风险选择评审层不默认逐层叠加)选最小一层。

**整合按实际重叠串行，保留双方历史。** 发布前 fetch 最新 main；目标文件在分支期间被改过，就以最新 main 为基线整合，不覆盖别人的成果。按实际文件与接口重叠排序：先合共享契约和底层，再合依赖它的上层；同一文件的两个分支不并发合入，冲突交给最了解上下文的执行者。合并后核实际树：产物、补丁、正文都在，冲突解决没有丢掉任一方的有效改动；保留结果分支和原提交，不用压缩或改写历史掩盖来源。代码或契约变化后在集成树上重跑受影响消费者；干净合并或子分支绿灯不能替代这一项，合并后要重新构建并验收整合产物，发布前执行目标项目要求的完整检查。

**接收不等于验收。** 部分真实消费者还没验时，把可接收的工程产物和仍缺的目标分开写：例如补丁、固定版本、组件测试和构建可接收，但真实浏览器交互、刷新和焦点仍待验。验收项要保留；工程接收只说明产物可用，不等于产品成品或方法收益。

**是否值得并行，算到验收结束。** 同一需求、相同验收下看正确性、总等待、总费用和人的评审／返工；区分固定总计算预算与多花计算换覆盖，不把 worker 用时之和当交付等待。只更快生成、却把时间移到整合修复时，不算交付提速。

**下一次自然变化从真实反馈来。** 功能继续维护时，从真实待办、消费者故障或新需求取一个触及旧边界的变化（阈值、新状态、新消费者、旧数据），保留旧要求并回归受影响路径；不再演进就停下，不为验证流程硬造第二轮需求。依赖卡住时，先核本次承诺能否独立交付：能就把可用能力收在共享边界内，写明延期目标与验收，例如只查已安装来源时先交包内查询、共享 resolver 不动，而需跨机器稳定 ID 时原任务仍未完成；不能就继续对齐契约。由 Agent 提切片与断言、人确认是否达标，不必等上游全部完工才开工。

**本仓 10 月的一次交回与整合（本端实测，单次）。** Claude Code＋DeepSeek 的原生 Workflow 并行交回了 [07 的完整功能路线](07-workflows.md)、08 的改稿和 [Memos 可应用补丁](../experiments/memos-reading-adoption.md)。各项独立实施和复核，主负责人按文件重叠串行整合，保留主干与两个结果分支的父链。这次验证了交回和接续，未比较并行的速度、费用或质量；Memos 仍缺真实浏览器验收。

**依据**（2026-10-25）：
- 官方与业界：Claude Code [子 Agent](https://code.claude.com/docs/en/sub-agents) / [worktree](https://code.claude.com/docs/en/worktrees) / [Agent Teams](https://code.claude.com/docs/en/agent-teams) / [Dynamic Workflow](https://code.claude.com/docs/en/workflows) · [Anthropic 研究系统](https://www.anthropic.com/engineering/multi-agent-research-system) · [Cursor 9-23](https://cursor.com/blog/improved-token-efficiency) · [Cognition 2026-04](https://cognition.com/blog/multi-agents-working)；
- 评测与本仓记录：[Spec Kit 改稿链](research/2026-10-12-experiment-records.md#p81任务依赖按当前承诺重划边界) · [Agent teams 10-12 评测](https://arxiv.org/html/2610.17471v1) · [评审层选择](09-review-and-quality.md#按风险选择评审层不默认逐层叠加) · [本仓整合提交 `795c8f6`](https://github.com/dbvv1/a1dbv/commit/795c8f6c06607b6931ae19b45451b949825c77ec)。

### 旧分支冲突：接收意图，不把旧文件搬回来

**先读共同基线到双方的变化，再把仍需要的功能接到当前入口。** 对已有 PR，先核原需求和评审是否仍支持这个目标；“能解决冲突”不代表该设计已获接收。给 Agent 的任务可直接这样写：

```text
将 [现有分支/PR] 的 [已确认目标] 接到 [目标分支]，保留双方仍有效的行为。
先核当前工作树、在途操作与原需求，记录目标和候选 SHA、共同基线；
有未归属改动或未结束的操作时先保全，不自行 reset、清理或重开。
分别读基线到候选、基线到目标的差异，说明功能意图、主干新增契约和搬迁后的入口。
按项目原有合并方式接续；不要整文件选 ours/theirs 来消掉标记。
被主干删除或拆分的文件，先找当前消费者，再迁必要增量；不默认恢复旧路径。
核所有实际调用入口，包括类型声明/重载、默认参数、文档和测试位置。
在整合树中运行候选目标与主干受影响行为，另走一次真实用户入口；
检查本次暂存差异和未解决项，区分原有失败、此次回归和未运行检查。
交回可接收差量、双方保留行为的结果、未决设计与未验范围；不自行改写已发布历史或发布。
```

**文本版本是定位依据，行为结果才决定怎么合。** 普通 merge 冲突中，`git ls-files -u` 列出未解决路径；`git show :1:路径`、`:2:路径`、`:3:路径` 分别读取共同基线、当前 HEAD 与待合入版本（删除一侧可能没有对应阶段）。这是普通 merge 的含义，不能原样套到 rebase 的 ours/theirs。文件搬迁后同时读新入口和调用方，不只盯着冲突标记。

Click 的旧 PromptBuilder 候选给出实际反例：主干已经拆分测试、把 RST 换成 Markdown，并增加字符串默认标签及泛型重载。整文件取旧会恢复废弃文件并丢掉新行为；只迁格式定制仍须接到当前重载和默认标签处理。接收候选后，真实 CLI 能定制格式、拒绝错误选项、重问并完成二次确认，当前默认标签仍保留。

**依据与实做范围**：[Git 官方冲突阶段与检查入口](https://git-scm.com/docs/git-merge#_how_to_resolve_conflicts)、[真实需求 #2875](https://github.com/pallets/click/issues/2875)与[候选 #2880](https://github.com/pallets/click/pull/2880)。本仓以 `08b803cf` 主干接 `bf5f10ae` 候选，六文件冲突收为五文件差量；相关检查 990 通过、23 跳过，真实 subprocess CLI 通过。完整套件在原主干与候选均因缺安装 metadata 收集失败；类型、文档构建和 Windows 未验，未提交上游。仅证明局部整合可用，未比较模型或自动解冲突工具；核实 2026-11-17。

## 7. 子 Agent 配置手册（Claude Code）

**按任务只给必要工具与上下文：模型可从 `inherit` 起步，会改文件的子 Agent 加 worktree 隔离，重型 MCP 只挂给需要的子 Agent。** frontmatter 里最有用的字段如下，写在 `.claude/agents/<name>.md`；只有 `name` 和 `description` 必填。

| 字段 | 用途 | 建议 |
|---|---|---|
| `tools` / `disallowedTools` | 工具白名单 / 黑名单 | 按任务只给必要工具；只读调查须同时限制编辑、Bash／MCP 等写入路径；不需要再委派的去掉 `Agent` |
| `model` | `haiku`、`sonnet`、`opus` 或 `inherit` | 可从 `inherit` 起步；目标明确、结果易检查且有成本或等待负担时试轻量模型，复杂评审保留足够判断能力，见 [02](02-models-and-cost.md#1-原则按任务分档而不是追榜单) |
| `maxTurns` | 最多轮数 | 防止子 Agent “找不存在的东西”一直找下去（Anthropic 研究系统的失败模式之一） |
| `isolation: worktree` | 在临时 worktree 里运行 | 会改文件的子 Agent 用它，避免和主会话互相覆盖 |
| `effort` | 推理强度 | 从适用模型／客户端的推荐值起步；等待或预算受限时试降档，质量变差或返工抵消节省就撤回，见 [02](02-models-and-cost.md#1-原则按任务分档而不是追榜单) |
| `permissionMode` | 权限模式 | 规划可用 `plan`；真正只读另靠工具权限与执行环境限制，**入库共享角色严禁写 `bypassPermissions`**，见 [06](06-hooks-and-guardrails.md#3-权限模式) |
| `skills` / `mcpServers` | 预加载 Skill、只给这个子 Agent 的 MCP | 把重型 MCP 限定在需要它的子 Agent 上，主会话就不必加载它的工具定义；切勿在 frontmatter 硬编码密钥，也勿混贴 Codex 的 `developer_instructions`／`model_reasoning_effort` |

**会话控制（2026-10-15 UTC+8 文档复核）**：
- `CLAUDE_CODE_SUBAGENT_MODEL` 统一指定子 Agent 的模型；再加上 `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` 会强制所有子 Agent 使用它；
- 默认嵌套 3 层，`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` 禁止继续嵌套；普通 `Agent` 启动在已有 20 个运行时拒绝，可用 `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` 调整。**这不是全局硬上限**：手动 `/subtask` 与 resume 可越过，Teams／Workflow 另计，ultracode 不受此限；遇限额先收结果，不自动加大值。
- **fork** 继承当前对话与缓存，适合需要相同上下文的支线；缓存复用不证明整个任务更便宜。Agent View 开启时 `/subtask` 是会话内 fork，`/fork` 是独立后台会话，别混用恢复与生命周期假设。

**什么时候用子 Agent**（官方文档）：
- 任务会产生大量你不会再看的输出（测试日志、大段文件内容），只需要摘要回到主上下文；
- 需要限制工具或权限；
- 任务自成一体，能用一段摘要交差。

**什么时候不用**：
- 需要反复来回沟通；
- 多个阶段共享大量上下文；
- 改动很小；
- 对延迟敏感（非 fork 的子 Agent 要从零收集上下文）。

**依据**： Claude Code 子 Agent 官方文档，涵盖 frontmatter、嵌套与并发上限，2026-10-15 UTC+8 复核； 采用建议；核实 2026-10-15。

## 8. 委派提示的写法

**委派写清目标、输出格式、工具与方法和边界四件事，子 Agent 才不会重复劳动或漏掉内容。**

```text
目标：找出 src/payments/ 中所有直接拼接 SQL 的位置。
输出格式：表格，列为 file:line、拼接的变量、变量是否来自用户输入（是/否/不确定）。
工具和方法：先 Grep "execute(" 和 "f\"SELECT"，再逐个 Read 上下文；不要运行任何命令。
边界：只看 src/payments/，不看 tests/；不要修改任何文件；最多 15 次工具调用。
```

**按缺失证据与总预算给配额**：先说明这条支线要补什么、何时已有足够证据，给出调用或费用上限；只在仍有可独立验收的工作时增加并发。Anthropic 的人数／调用套餐来自 2025 年 Research 搜索系统的提示启发式，不是编码任务的通用配额，也不是最优人数的实测结论；范围核对见[范围核对](research/2026-10-12-experiment-records.md#人数配额与角色示例的适用范围)。

**汇总时**：要求子 Agent 交回**证据**（`file:line`、命令输出），主 Agent 逐条核对后再采纳；大段输出写进文件，只把路径交回来。完整的交回契约、独审复用与整合见 [§6](#6-操作手册从一个大任务到并行执行)。

**依据**： [Anthropic 多 Agent 研究系统](https://www.anthropic.com/engineering/multi-agent-research-system)、人数／调用套餐的原文范围； 采用判断；核实 2026-10-15。

## 9. 两个按需试用的并行模式

**只在确有独立风险或可竞争的假设时才拆并行调查；没有独立工作就保持串行。**

1. **按遗漏风险分评审视角**：安全、性能、测试覆盖中确有独立风险时，再分给不同调查者并由主 Agent 汇总；沿 §4 的判据检查新增发现，不为凑齐角色固定开三个会话。
2. **调查可竞争的假设**：根因不明且已有不同的可检验解释时，可以分别调查、互相找反证；最终用复现或检查结果排除假设，不以讨论共识代替验证。只有一个有效调查方向时先串行，不为凑人数制造假设。

🧪 以上借鉴 Agent Teams 的用例示例；文档中的三人评审、五人调查是示例提示，未给出同任务同预算的优势对照。若只重复发现或增加协调负担，就缩回单会话。

用 Agent Teams 时，可以用 Hook 做质量闸门：
- `TaskCompleted` 以退出码 2 退出，可以阻止任务被标记完成，比如测试没过；
- `TeammateIdle` 以退出码 2 退出，可以让队员继续工作。

**依据**： [Agent Teams 的用例示例](https://code.claude.com/docs/en/agent-teams#use-case-examples)与 Hook 契约； 采用与撤回判断；核实 2026-10-08。

## 10. 强 Agent 上何时不拆分

**单个 Agent 已能保留必要上下文并完成任务时，不拆分；拆分可能只增加交接和审查成本。** 不要按模型角色名称预设多 Agent 更可靠；同一计划派生的实现与评审也可能共享盲点。Superpowers 的真实配置、使用者失败反馈及 Codex + GPT-6 Astra 下的条件判断见 [24](24-community-workflows.md)。

**依据**： 采用判断；未做该组合对照；核实 2026-10-08。

## 11. Python worktree：确认测试实际导入哪份代码

**每个开发 worktree 用自己的 Python 环境，并用运行测试的同一解释器核对受测模块的来源。** uv 项目按 worktree 各建环境：根目录有 `pyproject.toml` 和 `uv.lock` 时运行 `uv sync --locked --project <worktree>`；默认 `.venv` 相对 workspace root 解析，跨项目共用一个绝对 `UV_PROJECT_ENVIRONMENT` 会互相覆盖；不要把 `.venv` 软链回主检出。共享环境里的 editable 安装可能通过 `.pth` 或构建后端生成的导入映射指向另一个 checkout，所以从正确 cwd 跑绿测试仍可能导入主检出，缺陷被掩盖。`uv sync` 成功或切对 cwd 都不等于来源正确，装完先核解释器与模块路径归属，再跑行为验收。

```python
# check_import.py：模块名与源码根换成读者自己的
import importlib
import pathlib
import sys

root = pathlib.Path("path/to/worktree/src").resolve()
module = importlib.import_module("your_package.your_module")
origin = pathlib.Path(module.__file__).resolve() if module.__file__ else None
print(sys.executable, origin)
sys.exit(0 if origin and root in origin.parents else 1)
```

该示例会实际导入所选模块并执行其初始化代码；只用于你正要测试的可信项目模块。用运行测试的同一解释器执行，先看 `sys.executable` 是否为本项目环境，再按 `resolve()` 后的路径归属判断模块来源，不看字符串前缀、cwd 或上一条命令是否成功。来源检查只证明测对对象，之后仍要跑项目的行为验收。namespace package 顶层可能没有 `__file__`、`__path__` 又含多个位置，改核实际受测的子模块及顶层 `__path__`／`__spec__.submodule_search_locations`；哪些来源合法由项目契约决定，不能套单文件断言。

**这只适用于 editable 源码开发／测试。** 验收发布 wheel 应在干净环境安装指定构建产物并核其身份；此时导入 `site-packages` 是正常结果，不能要求路径落回源码树，也不能用 `PYTHONPATH` 把 wheel 验收改回源码验收。已安装 distribution 的版本正确，也可能被当前目录的同名源码遮住；核实际模块与指定产物的安装位置、内容及行为。

**依据**（2026-11-04 核源码与 Linux PEP 660 窄复现）：[uv 项目环境](https://docs.astral.sh/uv/concepts/projects/config/#project-environment-path) · [y-agent `12d893fa`](https://github.com/luohy15/y-agent/commit/12d893faa7a9b1c6f3558a5a302fbf9bcc5d2827) · [gflow-cli #760](https://github.com/ffroliva/gflow-cli/issues/760)，记录共享 editable `.pth` 导致 worktree 误导入主检出。

[wheel／namespace 可复跑检查](https://github.com/dbvv1/a1dbv/blob/59e2aac70221c2c23d4b4ae611fbf2c946b55da9/experiments/python-import-provenance/README.md)：2026-11-04 Linux/Python 3.12.14 与 2026-12-12 原生 Windows/Python 3.13.5 常规及 `-O` 均四项消费者检查通过。

**运行时导入正确，还要另核静态工具检查了哪份包。** 上面的模块路径只证明 Python 的实际导入。项目已有 tox／nox 类型任务就沿用；做库的 `pyright --verifytypes` 时，核报告里的 `Package directory`、`Module directory` 和 `py.typed` 路径，再确认安装内容包含本次修改。100% 类型完整度只说明所分析的公开符号类型已知，不证明检查对象正确，也不替代行为验收。

下面是 Click 的实际 Bash 入口，须已按该项目的锁文件准备含 tox 的开发环境；换项目时沿用自己的任务，不照搬 `typing` 名称：

```sh
# 在 Click 工作树根运行项目完整类型任务，安装并检查本次 wheel
UV_CACHE_DIR="$PWD/.uv-cache" .venv/bin/tox run -e typing

# 只复核上一步已创建的隔离环境，不重新安装
PATH="$PWD/.tox/typing/bin:$PATH" \
  .tox/typing/bin/pyright --ignoreexternal --verifytypes click
```

两次报告都应指向本项目 `.tox/typing` 中的 Click，而不是全局安装或另一个 worktree；再对照所分析包的内容与本次构建，不能只看目录名。wheel 的 `site-packages` 路径是正常结果，不用 `PYTHONPATH` 把检查改回源码。在本次真实修复中，运行时已导入候选源码，直接调用 `.venv/bin/pyright` 却检查了全局旧包；两份包都返回 100%，只有路径与内容对照揭示了失配。

**不要把常规分析的环境参数直接套给库完整度模式。** 实测 Pyright 1.1.408 的 `--verifytypes` 即使带相对或绝对 `--pythonpath`，仍检查默认环境；该版本有独立的包验证入口，不转入这一设置。上面的项目任务／本次调用 PATH 已定位到候选包。不同版本重核其报告，无法确认对象就保留未验；这里不改全局环境，也不把 `--ignoreexternal` 的结果扩成外部依赖或功能通过。

**依据**：[Pyright 类型完整度指南](https://github.com/microsoft/pyright/blob/ad444cc7a0923cb6127279fb95fe0b576d96d0d7/docs/typed-libraries.md#verifying-type-completeness)、[1.1.408 包验证入口](https://github.com/microsoft/pyright/blob/ad444cc7a0923cb6127279fb95fe0b576d96d0d7/packages/pyright-internal/src/analyzer/packageTypeVerifier.ts#L80-L111)、[Click 类型任务](https://github.com/pallets/click/blob/1077444068ebd88628128f7b4c0803296668ab79/pyproject.toml#L145-L199)、[终端 PATH 差异反馈](https://github.com/microsoft/pyright/issues/7555#issuecomment-2017449893)（2024 机制说明）与 [Click 本地补丁](../experiments/click-auto-envvar-error/README.md)（2026-11-11 Linux/Python 3.12 实跑）。

### uv 脚本：先选项目环境还是独立脚本环境

**让 Agent 先确认这次验收的是项目，还是独立分发的脚本，再选入口。** 多个 worktree 各自隔离还不够：带 PEP 723 元数据的 `uv run script.py` 会按脚本声明准备独立环境，不使用项目依赖；`uv run python script.py` 则把文件交给项目 Python，不自动安装脚本头的依赖。先读仓库运行说明、`pyproject.toml`、已有锁文件与脚本声明，再沿用项目已选的测试命令，或脚本原本的分发入口。

BMAD 就把项目开发依赖与独立脚本依赖分开。在仓库根，下面两项任务应选不同入口：

```sh
# 沿项目锁复核 recon_kit 的实现，与项目测试使用同一环境
uv run --frozen python -B skills/bmad-deep-recon/scripts/recon_kit.py citations path/to/report.md

# 独立使用 token 计数工具，让 uv 读取它声明的 tiktoken 依赖
uv run -v skills/bmad-toolsmith/scripts/count_tokens.py skills/bmad-deep-recon/SKILL.md
```

**缺脚本锁时，先核选路。** uv 0.13.6 中，去掉第一条的 `python -B` 会在 Python 启动前退出 2，因为它需要脚本自己的锁，根目录的 `uv.lock` 不适用。若本来就是独立脚本且需要固定依赖，在维护该脚本的范围内运行 `uv lock --script path/to/script.py`，审查并保存生成的 `script.py.lock`，再用 `uv run --locked path/to/script.py …`。`--locked` 检查声明与锁是否一致；`--frozen` 直接使用现有锁，不做一致性检查。不要为消掉错误就删锁检查、强改成项目 Python，或向共享 `.venv` 补包。

**接收实际输出，尤其核是否降级。** 同一份 BMAD Skill 文本，在按项目锁精确同步的环境中运行计数脚本，得到 `method=fallback`、2653；独立脚本入口使用 tiktoken 0.14.0，得到 `method=tiktoken`、2472。两条都退出 0，前者却只是字符估算。粗估任务可以接受明确标出的 fallback，同口径比较 Skill 长度则应确认实际 tokenizer。已有环境若额外装过 tiktoken，项目入口也可能用上它；`uv run` 默认保留额外包，成功不证明依赖写进了项目锁。临时 `--with` 也只是叠加依赖。

交回结果时，写明所用锁、解释器／依赖版本与实际方法。用当次命令的 `-v` 日志核解释器，再核该环境的包版本与模块来源；不要拿另一条 `uv run python -c …` 的项目环境替独立脚本作证。修改运行依赖后分别验脚本入口和项目测试：BMAD 的测试直接导入模块或用测试解释器起子进程，不会读取脚本的 PEP 723 依赖。

**依据**：[官方脚本依赖与锁](https://docs.astral.sh/uv/guides/scripts/#declaring-script-dependencies)、[锁检查与同步](https://docs.astral.sh/uv/concepts/projects/sync/)、[临时依赖](https://docs.astral.sh/uv/concepts/projects/run/#requesting-additional-dependencies)；[BMAD 配置](https://github.com/bmad-code-org/BMAD-METHOD/blob/e9cbe2b2962eb7ee544b1512b0e3fada7ed0144e/pyproject.toml)与[计数脚本](https://github.com/bmad-code-org/BMAD-METHOD/blob/e9cbe2b2962eb7ee544b1512b0e3fada7ed0144e/skills/bmad-toolsmith/scripts/count_tokens.py)；[缺锁仍安装报告](https://github.com/astral-sh/uv/issues/18826)。2026-11-11 于 Linux、uv 0.13.6、Python 3.11.18 独立副本实跑；其他平台与提效未验证。

<a id="multi-agent-dispatch-gate"></a>
## 12. 并行派发前置门禁：写集隔离、DAG 无环与预算硬校验

**并行派发多子 Agent 或多 worktree 前，先用静态门禁拦截写集重叠、读-写竞争、依赖成环、嵌套/预算超限与保护路径越界，再启动执行器。** 仅靠提示词嘱咐“不要改别人的文件”无法防止路径前缀包含，如 `src/auth/` 与 `src/auth/login.py`，以及递归派生失控或无序并发读到半成品文件。

下方零依赖参考脚本 `tools/verify_multi_agent_dispatch.py` 用有界 `Decimal` 与 `fractions.Fraction` 精确核验预算，以**路径段前缀匹配**检测——默认 `case_sensitive_paths: false` 覆盖 Windows/macOS，避免字符串 `startswith` 把 `src/auth` 与 `src/auth_v2` 误判重叠，Linux 严格大小写仓可设 `true`——覆盖保护路径越界及并发任务间的写-写冲突与读-写竞争，并按拓扑波次屏障核验并发上限。脚本含 `--selftest` 与 JSON 计划校验入口；动态文件生成、符号链接穿透与真实模型 token 消耗仍须结合沙箱与账单复核（未验证）：

```python
#!/usr/bin/env python3
"""Exact static dispatch gate for multi-agent DAG acyclicity, write-scope isolation & budgets."""
from collections import deque
from decimal import Decimal
from fractions import Fraction
import json
import os
import pathlib
import re
import sys
import unicodedata

PathSegs = tuple[str, ...]
_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_MAX_NUM = 10**12
_MAX_DEC = Decimal(_MAX_NUM)


def _reject_constant(token: str) -> None:
    raise ValueError(f"NON_FINITE_JSON_CONSTANT: {token}")


def _parse_int(raw: str) -> int:
    if len(raw) > 32:
        raise ValueError(f"INT_TOKEN_TOO_LONG: {raw[:32]}")
    val = int(raw)
    if abs(val) > _MAX_NUM:
        raise ValueError(f"INT_OUT_OF_RANGE: {raw}")
    return val


def _parse_decimal(raw: str) -> Decimal:
    if len(raw) > 32:
        raise ValueError(f"DECIMAL_TOKEN_TOO_LONG: {raw[:32]}")
    mant = raw.split("e", 1)[0].split("E", 1)[0]
    if not any(ch in "123456789" for ch in mant):
        return Decimal(0)
    val = Decimal(raw)
    _to_frac(val, "json_decimal")
    return val


def _to_int(val: object, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"INVALID_INT: {name}")
    if abs(val) > _MAX_NUM:
        raise ValueError(f"INT_OUT_OF_RANGE: {name}")
    return val


def _to_bool(val: object, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"INVALID_BOOL: {name}")
    return val


def _no_dup_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError(f"DUPLICATE_JSON_KEY: {k}")
        obj[k] = v
    return obj


def _to_frac(val: object, name: str) -> Fraction:
    if isinstance(val, bool):
        raise ValueError(f"INVALID_NUMBER_BOOL: {name}")
    if isinstance(val, int):
        if abs(val) > _MAX_NUM:
            raise ValueError(f"NUMBER_OUT_OF_RANGE: {name}")
        return Fraction(val)
    if isinstance(val, Decimal):
        if not val.is_finite():
            raise ValueError(f"NON_FINITE_DECIMAL: {name}")
        tup = val.as_tuple()
        if not isinstance(tup.exponent, int):
            raise ValueError(f"NON_FINITE_DECIMAL: {name}")
        if not any(tup.digits):
            return Fraction(0)
        digits = list(tup.digits)
        exp = tup.exponent
        while digits and digits[-1] == 0:
            digits.pop()
            exp += 1
        if len(digits) > 18 or abs(exp) > 12 or abs(val.adjusted()) > 12 or val.copy_abs() > _MAX_DEC:
            raise ValueError(f"DECIMAL_OUT_OF_RANGE: {name}")
        return Fraction(val)
    raise ValueError(f"INVALID_NUMBER: {name}")


def _norm_rel_path(raw: object, name: str) -> PathSegs:
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        raise ValueError(f"INVALID_PATH: {name}")
    s = raw.replace("\\", "/")
    if s.startswith("/") or _DRIVE_RE.match(s):
        raise ValueError(f"ABSOLUTE_PATH_FORBIDDEN: {name}={raw}")
    segs: list[str] = []
    for part in s.split("/"):
        if part == "" or part == ".":
            continue
        if part == "..":
            raise ValueError(f"PATH_TRAVERSAL_FORBIDDEN: {name}={raw}")
        if any(ch in part for ch in ("*", "?", "[", "]")):
            raise ValueError(f"GLOB_PATTERN_FORBIDDEN_USE_DIR_PREFIX: {name}={raw}")
        if ":" in part or part.endswith((".", " ")) or any(unicodedata.category(ch) == "Cc" for ch in part):
            raise ValueError(f"AMBIGUOUS_PATH_SEGMENT: {name}={raw}")
        segs.append(part)
    if not segs:
        raise ValueError(f"EMPTY_RELATIVE_PATH: {name}={raw}")
    return tuple(segs)


def _fold_seg(seg: str) -> str:
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg).casefold())


def _paths_overlap(a: PathSegs, b: PathSegs, *, case_sensitive: bool = False) -> bool:
    n = min(len(a), len(b))
    if case_sensitive:
        return a[:n] == b[:n]
    return tuple(_fold_seg(seg) for seg in a[:n]) == tuple(_fold_seg(seg) for seg in b[:n])


ALWAYS_PROTECTED_PREFIXES: tuple[PathSegs, ...] = (
    (".git",), (".claude",), (".codex",), (".agents",), (".hooks",),
    (".github", "workflows"), (".cursor",), (".gemini",), (".kiro",),
    (".mcp.json",), (".vscode", "mcp.json"), (".cursorrules",),
    (".github", "copilot-instructions.md"),
)
NESTED_CONTROL_SEGMENTS = {
    ".git", ".claude", ".codex", ".agents", ".hooks",
    ".cursor", ".gemini", ".kiro", ".mcp.json", ".cursorrules",
}
NESTED_CONTROL_PAIRS = {
    (".github", "workflows"),
    (".vscode", "mcp.json"),
    (".github", "copilot-instructions.md"),
}
DEFAULT_DOC_PROTECTED: tuple[PathSegs, ...] = (
    ("AGENTS.md",), ("AGENTS.override.md",), ("CLAUDE.md",), ("CLAUDE.local.md",), ("GEMINI.md",),
)
DEFAULT_DOC_LEAVES_EXACT = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md"}
DEFAULT_DOC_LEAVES_FOLDED = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md"}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}


POSIX_OS_SYMLINK_ANCESTORS = {pathlib.Path("/var"), pathlib.Path("/tmp"), pathlib.Path("/etc")}


def _is_link_or_junction(p: pathlib.Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


def _check_nonsymlink_file(raw_path: str) -> pathlib.Path:
    abs_p = pathlib.Path(os.path.abspath(raw_path))
    for anc in (abs_p, *abs_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise ValueError(f"SYMLINK_OR_JUNCTION_FORBIDDEN: {raw_path}")
    resolved = abs_p.resolve()
    for anc in (resolved, *resolved.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise ValueError(f"SYMLINK_OR_JUNCTION_FORBIDDEN: {raw_path}")
    return resolved


def _parse_path_list(val: object, name: str) -> list[PathSegs]:
    if not isinstance(val, list):
        raise ValueError(f"INVALID_PATH_LIST: {name}")
    return [_norm_rel_path(item, f"{name}[{i}]") for i, item in enumerate(val)]


def _builtin_protected_hit(w: PathSegs) -> str | None:
    for p in ALWAYS_PROTECTED_PREFIXES:
        if _paths_overlap(w, p, case_sensitive=False):
            return "/".join(p)
    folded = tuple(_fold_seg(seg) for seg in w)
    for seg in folded:
        if seg in NESTED_CONTROL_SEGMENTS:
            return seg
    for idx in range(len(folded) - 1):
        pair = (folded[idx], folded[idx + 1])
        if pair in NESTED_CONTROL_PAIRS:
            return f"{pair[0]}/{pair[1]}"
    leaf = w[-1].lower()
    if leaf not in SAFE_ENV_TEMPLATES and (leaf == ".env" or leaf.startswith(".env.")):
        return ".env*"
    return None


def validate_dispatch_plan(plan: dict) -> dict[str, object]:
    if not isinstance(plan, dict):
        raise ValueError("PLAN_MUST_BE_OBJECT")
    max_conc = _to_int(plan.get("max_concurrent_agents"), "max_concurrent_agents")
    max_depth = _to_int(plan.get("max_spawn_depth"), "max_spawn_depth")
    if max_conc < 1 or max_depth < 1:
        raise ValueError("LIMITS_MUST_BE_POSITIVE")
    max_budget = _to_frac(plan.get("max_total_budget_usd"), "max_total_budget_usd")
    if max_budget < 0:
        raise ValueError("NEGATIVE_MAX_BUDGET")
    case_sensitive = _to_bool(plan.get("case_sensitive_paths", False), "case_sensitive_paths")
    allow_cp = _to_bool(plan.get("allow_control_plane_writes", False), "allow_control_plane_writes")
    if "protected_paths" in plan:
        protected = _parse_path_list(plan["protected_paths"], "protected_paths")
    else:
        protected = [] if allow_cp else list(DEFAULT_DOC_PROTECTED)

    raw_tasks = plan.get("tasks")
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise ValueError("EMPTY_TASKS")

    tasks: dict[str, dict[str, object]] = {}
    for idx, item in enumerate(raw_tasks):
        if not isinstance(item, dict):
            raise ValueError(f"INVALID_TASK[{idx}]")
        tid = item.get("id")
        if not isinstance(tid, str) or not tid.strip():
            raise ValueError(f"INVALID_TASK_ID[{idx}]")
        if tid in tasks:
            raise ValueError(f"DUPLICATE_TASK_ID: {tid}")
        depth = _to_int(item.get("spawn_depth", 1), f"tasks[{tid}].spawn_depth")
        if depth < 1:
            raise ValueError(f"INVALID_SPAWN_DEPTH: {tid}")
        budget = _to_frac(item.get("budget_usd", 0), f"tasks[{tid}].budget_usd")
        if budget < 0:
            raise ValueError(f"NEGATIVE_TASK_BUDGET: {tid}")
        raw_deps = item.get("depends_on", [])
        if not isinstance(raw_deps, list) or any(not isinstance(d, str) or not d.strip() for d in raw_deps):
            raise ValueError(f"INVALID_DEPENDS_ON: {tid}")
        if "max_steps" in item:
            ms = _to_int(item["max_steps"], f"tasks[{tid}].max_steps")
            if ms < 1:
                raise ValueError(f"INVALID_MAX_STEPS: {tid}")
        if "spec_revision" in item:
            sr = item["spec_revision"]
            if not isinstance(sr, str) or not sr.strip():
                raise ValueError(f"INVALID_SPEC_REVISION: {tid}")
        for grp in ("checkpoints", "workers"):
            if grp in item:
                glist = item[grp]
                if not isinstance(glist, list):
                    raise ValueError(f"INVALID_{grp.upper()}: {tid}")
                seen_g: set[str] = set()
                for g_raw in glist:
                    if not isinstance(g_raw, str) or not g_raw.strip():
                        raise ValueError(f"INVALID_{grp.upper()}_ID: {tid}")
                    gid = g_raw.strip()
                    if gid in seen_g:
                        raise ValueError(f"DUPLICATE_{grp.upper()}_ID: {tid}:{gid}")
                    seen_g.add(gid)
        tasks[tid] = {
            "id": tid,
            "spawn_depth": depth,
            "budget_usd": budget,
            "depends_on": list(dict.fromkeys(raw_deps)),
            "read_paths": _parse_path_list(item.get("read_paths", []), f"tasks[{tid}].read_paths"),
            "write_paths": _parse_path_list(item.get("write_paths", []), f"tasks[{tid}].write_paths"),
        }

    violations: list[dict[str, object]] = []
    children: dict[str, list[str]] = {tid: [] for tid in tasks}
    in_deg: dict[str, int] = {tid: 0 for tid in tasks}

    for tid in sorted(tasks):
        t = tasks[tid]
        if t["spawn_depth"] > max_depth:
            violations.append({"code": "SPAWN_DEPTH_EXCEEDED", "task": tid, "depth": t["spawn_depth"], "limit": max_depth})
        for w in t["write_paths"]:
            matched_prot = False
            if not allow_cp:
                hit_cp = _builtin_protected_hit(w)
                if hit_cp is not None:
                    violations.append({"code": "PROTECTED_PATH_VIOLATION", "task": tid, "path": "/".join(w), "protected": hit_cp})
                    matched_prot = True
            if not matched_prot:
                for p in protected:
                    if _paths_overlap(w, p, case_sensitive=case_sensitive):
                        violations.append({"code": "PROTECTED_PATH_VIOLATION", "task": tid, "path": "/".join(w), "protected": "/".join(p)})
                        matched_prot = True
                        break
            if not matched_prot and not allow_cp and "protected_paths" not in plan:
                leaf_hit = (w[-1] in DEFAULT_DOC_LEAVES_EXACT) if case_sensitive else (_fold_seg(w[-1]) in DEFAULT_DOC_LEAVES_FOLDED)
                if leaf_hit:
                    violations.append({"code": "PROTECTED_PATH_VIOLATION", "task": tid, "path": "/".join(w), "protected": w[-1]})
        for dep in t["depends_on"]:
            if dep not in tasks:
                violations.append({"code": "MISSING_DEPENDENCY", "task": tid, "dependency": dep})
            else:
                if dep == tid:
                    violations.append({"code": "SELF_DEPENDENCY", "task": tid})
                children[dep].append(tid)
                in_deg[tid] += 1

    total_budget = sum((t["budget_usd"] for t in tasks.values()), Fraction(0))
    if total_budget > max_budget:
        violations.append({"code": "BUDGET_EXCEEDED", "total_ratio": f"{total_budget.numerator}/{total_budget.denominator}"})

    # Kahn topological sort + earliest-start wave levels + transitive ancestor sets
    has_missing_dep = any(v["code"] == "MISSING_DEPENDENCY" for v in violations)
    max_wave_width = 0
    q = deque(sorted(tid for tid, d in in_deg.items() if d == 0))
    topo: list[str] = []
    level: dict[str, int] = {}
    ancestors: dict[str, set[str]] = {}
    while q:
        u = q.popleft()
        topo.append(u)
        valid_deps = [d for d in tasks[u]["depends_on"] if d in tasks]
        level[u] = 0 if not valid_deps else 1 + max(level[d] for d in valid_deps)
        anc: set[str] = set(valid_deps)
        for d in valid_deps:
            anc.update(ancestors[d])
        ancestors[u] = anc
        for nxt in sorted(children[u]):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                q.append(nxt)

    if len(topo) != len(tasks):
        violations.append({"code": "DEPENDENCY_CYCLE", "blocked_tasks": sorted(set(tasks) - set(topo))})
    elif not has_missing_dep:
        wave_counts: dict[int, int] = {}
        for tid, lv in level.items():
            wave_counts[lv] = wave_counts.get(lv, 0) + 1
        max_wave_width = max(wave_counts.values(), default=0)
        if max_wave_width > max_conc:
            violations.append({"code": "CONCURRENCY_LIMIT_EXCEEDED", "max_wave_width": max_wave_width, "limit": max_conc})

        sorted_ids = sorted(tasks)
        for i in range(len(sorted_ids)):
            u = sorted_ids[i]
            for j in range(i + 1, len(sorted_ids)):
                v = sorted_ids[j]
                if u in ancestors[v] or v in ancestors[u]:
                    continue
                wu, ru = tasks[u]["write_paths"], tasks[u]["read_paths"]
                wv, rv = tasks[v]["write_paths"], tasks[v]["read_paths"]
                if any(_paths_overlap(a, b, case_sensitive=case_sensitive) for a in wu for b in wv):
                    violations.append({"code": "WRITE_WRITE_CONFLICT", "tasks": [u, v]})
                if (
                    any(_paths_overlap(a, b, case_sensitive=case_sensitive) for a in wu for b in rv)
                    or any(_paths_overlap(a, b, case_sensitive=case_sensitive) for a in wv for b in ru)
                ):
                    violations.append({"code": "READ_WRITE_HAZARD", "tasks": [u, v]})

    return {
        "ok": len(violations) == 0,
        "max_wave_width": max_wave_width,
        "total_budget_ratio": f"{total_budget.numerator}/{total_budget.denominator}",
        "violations": violations,
    }


def load_and_validate(raw_json: str) -> dict[str, object]:
    data = json.loads(
        raw_json,
        parse_float=_parse_decimal,
        parse_int=_parse_int,
        parse_constant=_reject_constant,
        object_pairs_hook=_no_dup_pairs,
    )
    return validate_dispatch_plan(data)


def _check(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def run_selftest() -> None:
    # 1. Valid 2-wave DAG (disjoint sibling dirs src/auth vs src/auth_v2) + transitive chain A->B->C sharing path
    ok_res = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 2, "max_total_budget_usd": 0.6,
        "protected_paths": ["AGENTS.md", "docs/collaboration/"],
        "tasks": [
            {"id": "A", "spawn_depth": 1, "budget_usd": 0.1, "read_paths": ["src/shared/types.ts"], "write_paths": ["src/auth/login.ts"]},
            {"id": "B", "spawn_depth": 1, "budget_usd": 0.2, "read_paths": ["src/shared/types.ts"], "write_paths": ["src/auth_v2/token.ts"]},
            {"id": "C", "spawn_depth": 2, "budget_usd": 0.3, "depends_on": ["A", "B"], "read_paths": ["src/auth/", "src/auth_v2/"], "write_paths": ["tests/auth.spec.ts"]},
        ],
    }))
    _check(ok_res["ok"] is True and ok_res["max_wave_width"] == 2, f"valid plan failed: {ok_res}")

    chain_res = load_and_validate(json.dumps({
        "max_concurrent_agents": 1, "max_spawn_depth": 2, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "A", "write_paths": ["src/core/state.ts"]},
            {"id": "B", "depends_on": ["A"], "write_paths": ["src/core/helper.ts"]},
            {"id": "C", "depends_on": ["B"], "read_paths": ["src/core/"], "write_paths": ["src/core/state.ts"]},
        ],
    }))
    _check(chain_res["ok"] is True and chain_res["max_wave_width"] == 1, f"transitive chain failed: {chain_res}")

    # 2. Directory-prefix write-write conflict & read-write hazard on concurrent tasks
    ww = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 2, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "A", "write_paths": ["src/auth/"]},
            {"id": "B", "write_paths": ["src/auth/login.ts"]},
        ],
    }))
    _check(any(v["code"] == "WRITE_WRITE_CONFLICT" for v in ww["violations"]), f"missed write-write: {ww}")

    rw = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 2, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "A", "write_paths": ["src/api/schema.json"]},
            {"id": "B", "read_paths": ["src/api/"], "write_paths": ["src/ui/form.ts"]},
        ],
    }))
    _check(any(v["code"] == "READ_WRITE_HAZARD" for v in rw["violations"]), f"missed read-write: {rw}")

    # 3. Case-insensitive protected path vs case_sensitive_paths=true, cycle blocked_tasks, depth & budget overflow
    bad = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 1, "max_total_budget_usd": 0.3,
        "protected_paths": ["AGENTS.md"],
        "tasks": [
            {"id": "W", "spawn_depth": 1, "budget_usd": 0, "write_paths": ["docs/ok.md"]},
            {"id": "X", "spawn_depth": 2, "budget_usd": 0.11, "depends_on": ["Y"], "write_paths": ["agents.md"]},
            {"id": "Y", "spawn_depth": 1, "budget_usd": 0.20, "depends_on": ["X"], "write_paths": ["docs/08-multi-agent.md"]},
            {"id": "Z", "spawn_depth": 1, "budget_usd": 0, "depends_on": ["Y"], "write_paths": ["docs/downstream.md"]},
        ],
    }))
    codes = {v["code"] for v in bad["violations"]}
    _check({"SPAWN_DEPTH_EXCEEDED", "PROTECTED_PATH_VIOLATION", "BUDGET_EXCEEDED", "DEPENDENCY_CYCLE"} <= codes, f"missed codes: {codes}")
    cyc = next(v for v in bad["violations"] if v["code"] == "DEPENDENCY_CYCLE")
    _check(cyc["blocked_tasks"] == ["X", "Y", "Z"], f"wrong blocked_tasks: {cyc}")

    cs_ok = load_and_validate(json.dumps({
        "max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "case_sensitive_paths": True, "protected_paths": ["AGENTS.md"],
        "tasks": [{"id": "A", "write_paths": ["agents.md"]}],
    }))
    _check(cs_ok["ok"] is True, f"case_sensitive_paths=True should allow distinct case: {cs_ok}")

    nfc_nfd = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "protected_paths": ["docs/caf\u00e9.md", "docs/\u1f88/"],
        "tasks": [
            {"id": "A", "write_paths": ["docs/cafe\u0301.md"]},
            {"id": "B", "write_paths": ["docs/\u0391\u0313\u0345/out.md"]},
        ],
    }))
    prot_tasks = {v["task"] for v in nfc_nfd["violations"] if v["code"] == "PROTECTED_PATH_VIOLATION"}
    _check(prot_tasks == {"A", "B"}, f"missed canonical caseless match: {nfc_nfd}")
    kiro_blk = load_and_validate(json.dumps({
        "max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "K", "write_paths": [
                ".kiro/hooks/pwn.kiro.hook",
                "packages/svelte/AGENTS.override.md",
                "packages/svelte/CLAUDE.local.md",
                "packages/system/.claude/settings.json",
                "packages/core/.vscode/mcp.json",
            ]},
        ],
    }))
    _check(len([v for v in kiro_blk["violations"] if v["code"] == "PROTECTED_PATH_VIOLATION"]) == 5, f"missed nested control plane: {kiro_blk}")
    mono_ok = load_and_validate(json.dumps({
        "max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "tasks": [{"id": "M", "write_paths": ["packages/svelte/src/compiler"]}],
    }))
    _check(mono_ok["ok"] is True, f"monorepo subpackage src blocked unexpectedly: {mono_ok}")

    # 4. Acyclic DAG exceeding max_concurrent_agents
    wide = load_and_validate(json.dumps({
        "max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "P1", "write_paths": ["src/a.ts"]},
            {"id": "P2", "write_paths": ["src/b.ts"]},
        ],
    }))
    _check(any(v["code"] == "CONCURRENCY_LIMIT_EXCEEDED" for v in wide["violations"]), f"missed concurrency limit: {wide}")

    # 5. Self-dependency + unrelated missing dependency still surfaces blocked_tasks; malformed inputs rejected
    self_dep = load_and_validate(json.dumps({
        "max_concurrent_agents": 2, "max_spawn_depth": 1, "max_total_budget_usd": 1,
        "tasks": [
            {"id": "A", "depends_on": ["A"]},
            {"id": "B", "depends_on": ["A"]},
            {"id": "C", "depends_on": ["MISSING_X"]},
        ],
    }))
    self_codes = {v["code"] for v in self_dep["violations"]}
    _check({"SELF_DEPENDENCY", "MISSING_DEPENDENCY", "DEPENDENCY_CYCLE"} <= self_codes, f"missed self/missing/cycle: {self_dep}")
    self_cyc = next(v for v in self_dep["violations"] if v["code"] == "DEPENDENCY_CYCLE")
    _check(self_cyc["blocked_tasks"] == ["A", "B"], f"wrong self-dep blocked_tasks: {self_dep}")

    for boundary_raw in (
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 0.0000000000000, "tasks": [{"id": "A", "budget_usd": 0e1000000000000000000}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1000000000000, "tasks": [{"id": "A", "budget_usd": 1000000000000}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1000000000000.000000, "tasks": [{"id": "A", "budget_usd": 1000000000000.000000}]}',
    ):
        _check(load_and_validate(boundary_raw)["ok"] is True, f"exact max boundary failed: {boundary_raw}")

    for raw in (
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "protected_paths": ["AGENTS.md"], "protected_paths": [], "tasks": [{"id": "A", "write_paths": ["AGENTS.md"]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "budget_usd": 1.00000000000000000000000000001}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": NaN, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": true, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1000000000001, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": ' + "9" * 40 + ', "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1e1000000, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 9e12, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 9000000000000, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 0.' + "1" * 40 + ', "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "extra_int": 1000000000001, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "extra_dec": 9e12, "tasks": [{"id": "A"}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["../outside.txt"]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["/etc/hosts"]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["./C:/work/file.ts"]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["AGENTS.md."]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["AGENTS.md:stream"]}]}',
        '{"max_concurrent_agents": 1, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["docs/bad\\u007fname.md"]}]}',
        '{"max_concurrent_agents": 2, "max_spawn_depth": 1, "max_total_budget_usd": 1, "tasks": [{"id": "A", "write_paths": ["src/auth/*"]}]}',
        '{"max_concurrent_agents": 2, "max_spawn_depth": 1, "max_total_budget_usd": 1, "protected_paths": [".github/**"], "tasks": [{"id": "A", "write_paths": ["src/a.py"]}]}',
    ):
        try:
            load_and_validate(raw)
            raise AssertionError("expected ValueError for malformed plan")
        except ValueError:
            pass


def export_task_guard_scope(raw_json: str, task_id: str) -> str:
    data = json.loads(
        raw_json,
        parse_float=_parse_decimal,
        parse_int=_parse_int,
        parse_constant=_reject_constant,
        object_pairs_hook=_no_dup_pairs,
    )
    res = validate_dispatch_plan(data)
    if not res["ok"]:
        raise RuntimeError(f"dispatch plan failed validation: {res['violations']}")
    for item in data.get("tasks") or []:
        if isinstance(item, dict) and item.get("id") == task_id:
            w_segs = _parse_path_list(item.get("write_paths", []), f"tasks[{task_id}].write_paths")
            return "__READ_ONLY__" if not w_segs else ",".join("/".join(s) for s in w_segs)
    raise KeyError(f"UNKNOWN_TASK_ID: {task_id}")


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    usage = "用法: verify_multi_agent_dispatch.py --selftest | [--task-scope <task_id>] <plan.json>  (退出码: 0=通过, 1=派发违规, 2=输入/参数错误)"
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print(usage)
        raise SystemExit(0)
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        run_selftest()
        print("MULTI_AGENT_DISPATCH_OK: all DAG, write-isolation, depth, concurrency & budget gates passed.")
        raise SystemExit(0)
    if len(sys.argv) == 4 and sys.argv[1] == "--task-scope":
        try:
            checked_p = _check_nonsymlink_file(sys.argv[3])
            raw_text = checked_p.read_text(encoding="utf-8-sig")
            print(export_task_guard_scope(raw_text, sys.argv[2]))
            raise SystemExit(0)
        except RuntimeError as exc:
            print(f"PLAN_VIOLATION: {exc}", file=sys.stderr)
            raise SystemExit(1)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, KeyError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            raise SystemExit(2)
    if len(sys.argv) != 2:
        print(usage, file=sys.stderr)
        raise SystemExit(2)
    try:
        checked_p = _check_nonsymlink_file(sys.argv[1])
        raw_text = checked_p.read_text(encoding="utf-8-sig")
        res = load_and_validate(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps(res, ensure_ascii=False))
    raise SystemExit(0 if res["ok"] else 1)
```

> **适用边界**：默认保护根层与 `packages/*` 嵌套控制面及 `.env*`，支持 `--task-scope <task_id> <plan.json>` 导出 `GUARD_ALLOWED_WRITE_PREFIXES`（只读输出 `__READ_ONLY__`）直连 [06 · 路径守卫](06-hooks-and-guardrails.md#跨宿主路径保护与防伪完成-hook-实战脚本兼容-claude-editwrite-与-codex-apply_patch) 与[交接校验](decisions/long-tasks.md#子代理分派决策树与落盘回执完整性校验)（见[三仓实测](research/2026-12-17-multi-agent-dispatch-guard-and-handover-oss-trial.md)、[五仓实测](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)）。**不替代**容器沙箱与账单核对。

## 来源

- [Run agents in parallel](https://code.claude.com/docs/en/agents)、[Agent teams](https://code.claude.com/docs/en/agent-teams)、[Dynamic workflows](https://code.claude.com/docs/en/workflows)、[Worktrees](https://code.claude.com/docs/en/worktrees)
- [Building a C compiler with parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler)
- [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)（Anthropic，2025-06）、[Don't Build Multi-Agents](https://cognition.com/blog/dont-build-multi-agents)（Cognition，2025-06）及其 [Multi-Agents: What's Actually Working](https://cognition.com/blog/multi-agents-working)（2026-04-22）
- [Subagents](https://code.claude.com/docs/en/sub-agents)（frontmatter、嵌套与并发上限）
- HN：[Parallel coding agents with tmux and Markdown specs](https://news.ycombinator.com/item?id=47218318)、[Embracing the parallel coding agent lifestyle](https://news.ycombinator.com/item?id=45489884)、[Multi-agentic software development is a distributed systems problem](https://news.ycombinator.com/item?id=47761625)（摘要）
- 论文：[arXiv 2607.04697](https://arxiv.org/abs/2607.04697)、[arXiv 2510.18893](https://arxiv.org/abs/2510.18893)、[arXiv 2606.00953](https://arxiv.org/abs/2606.00953)
- [Systima token 开销实测](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)
