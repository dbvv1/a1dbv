# AI Coding 前沿探索

**模块知识是主交付。** 所有来源（包括 S/S+）中有价值的实践、技术配方、结果和反例都按开发问题合并到模块；整篇特别值得反复阅读的来源额外保留中文长篇精读。不追求抓全资讯、收录篇数或为每篇文章写摘要。已有可靠答案不因新文章而推翻。

## 按开发问题找知识

| 你正在决定什么 | 读哪个模块 |
|---|---|
| 怎么把一件大事交给模型、哪些指令留在上下文里？ | [任务、提示和上下文](task-and-context.md) |
| 怎么让 Agent 看见、操作、测量真实结果？怎样知道测试不是自证？ | [真实运行与独立验证](runtime-verification.md) |
| 模型和 effort 怎么选？两种做法怎么公平比较？ | [模型、投入与评测](models-and-evals.md) |
| 什么情况下值得并行、多会话协作、自动接续？ | [长任务、并行与持续闭环](coordination.md) |
| 怎样改旧系统而不破坏现有产品？怎样让真实性能提高？ | [维护、迁移、性能与兼容](maintenance.md) |

各模块按知识点合并多源证据，标出失败、反例、适用条件与可执行动作；有实质影响再回流到对应答案页和模板。模块中的新采用建议是 **🧪 未试**，除非明确标注本仓实测与范围。现行默认见[答案地图](../../../README.md#按目标开始阅读)。

## 额外精读：特别值得全文深入读的文章

评级是编辑对**整篇阅读价值**的参考判断，不是硬准入线、成功率、模型排名或证据可信度。新来源先把有用的独有知识提炼到模块；再按其整篇价值决定是否额外展开全文精读。

- **S+**：真实有难度的项目，公开独特机制和足够细的产物、对照或失败，能支撑多个开发决定。
- **S**：资深团队或实践者亲历，形成可迁移的做法，过程与局限有据；整篇读下来有价值。
- **A+ / A**：有独立价值且能追溯、核实的知识，但整篇未必值得精读；把具体知识写入相关模块即可。
- 其余不入库。发布、传闻、转述、链接清单与广告不自动获得高评级。没读到全文就留作候选，不按摘要判 S，也不补写没有见到的细节。

**证据独立标注：** 「一手」= 作者报告的实践、官方契约或研究；「社区」= 实际用户或维护者报告；「本仓实测」= 已在明确环境、任务和版本验证。厂商刊载的客户故事仍是一手自报，不是独立对照。报告形式、评级与新旧模型都不能替代采用验证。

### 首批精选（2026-12-25 已核读）

| 推荐度 | 文章·中文精读 | 整篇值得读的原因 |
|---|---|---|
| S+ | [Quixote：长回合构建高性能引擎](readings/quixote.md) | 公开源码、成本拆解、失败优化、外部裁判和同机性能结果 |
| S+ | [Afterlight：让模型观察真实画面后继续改](readings/afterlight.md) | 可玩产物、精确的视觉反馈和光照技术取舍 |
| S+ | [Shopify：90 天重写生产渲染器](readings/shopify-renderer.md) | 旧系统定契约、低延迟反馈、线上镜像与回滚，贯穿整场迁移 |
| S+ | [Berkeley：三个方法都绿，仍共享错误](readings/berkeley-independent-verification.md) | 真错误、独立裁判、故意缺陷和未披露假设，直接改变验收策略 |
| S+ | [Addy Osmani：让 Agent 自己玩应用](readings/addy-observable-apps.md) | 可控制的真实产品状态、模拟发现、时序反例与真浏览器复验 |
| S+ | [Uber：在真实合入 PR 上选择模型](readings/uber-swe-benchmark.md) | 真实任务重建、另类正确实现、成本及统计不确定性 |
| S | [Claire Vo：Persistent 的工程成果和产品偏航](readings/claire-vo-persistent.md) | 大任务之外的真实失败与人如何接手 |
| S | [Lydia Hallie：从 prompt 转向真实执行设置](readings/lydia-claude-code-practices.md) | 近期官方实用指导，覆盖指令、执行、权限、验收与审查 |
| S | [Boris Cherny：新的日常使用方式](readings/boris-workflow.md) | 工具使用变化与按结果组织工作的完整个人经验 |
| S | [OpenAI：维护任务的真实收益与代价](readings/openai-maintenance.md) | 有实际工程结果、同题模型差异和具体优化方法 |
| S | [Anthropic：去掉过期 Harness 约束](readings/anthropic-unhobbling-harnesses.md) | 有受控反例和代价，适合讨论减流程；基准并非编码 |
| S | [OpenAI Performance Factory](readings/openai-performance-factory.md) | 从人工实践到可测、可持续的生产闭环 |

上面链接已有完整中文分析，保留原始来源、上下文、结果/失败和适用范围，不复制原文。[年底 16 篇历史批次](../2026-12-25-frontier-practice.md)保留旧标题和锚点，完整历史可追溯。该批中以下来源暂评 A+，未列在额外精读推荐：OpenAI 9 月 Skills 指导（触发与撤旧规则）、Slack（任务身份和事件恢复）、MIXI（真机观察）、Sierra（复用 runtime、统一契约后的并行）。具体知识已进模块。

### 新增精选（2026-12-25 增量）

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S+ | [Claude Code 团队：怎样验证代码和验证者本身](readings/claude-code-verification.md) | [验证](runtime-verification.md)：diff 触发、固定提交、独立裁判、观察模式、检出/核验/上报漏报定位 |
| 专题（S 级研究价值） | [简约 Harness：Freehand 研究与后续更正、反例](readings/harness-eval-corrections.md) | [真实评测](models-and-evals.md)：固定模型/有效配置、窄题与多文件分层、单因素对照 |

同轮其他具体知识已归模块：Jamin 的错帧与决策原文，Careem 的固定工作流和开放任务 runtime 分工，Expo Exact 的诊断及快慢检查分流。没有足够整篇新价值的来源不另造精读页；付费长采访不以预览冒充读完。

### 新增精选 · 产品决定与真实交付（2026-12-25）

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S+ | [Callstack：真机验收和长任务卡点的实战闭环](readings/callstack-delivery-loop.md) | [验证](runtime-verification.md)、[协调](coordination.md)：设备资源隔离、旧新比较定位非 PR 缺陷、历史规则回放与真实进展 |
| S+ | [Dora：持续合入 Agent 代码仍保实际用户契约](readings/dora-agentic-engineering.md) | [验证](runtime-verification.md)、[维护](maintenance.md)、[评测](models-and-evals.md)、[协调](coordination.md)：组合冲突、无效回归、评审误报、实际发布包 |
| S | [JAPAN AI：设计瓶颈前移与可交互产品原型](readings/japan-ai-prototype-decisions.md) | [任务](task-and-context.md)：范围选择、实际组件映射、原型与生产分离 |

同批 A+ 独有知识：CodeRabbit 的真实展示约束，Comunica 历史真实性能/检查记录，Doximity 业务证据校正审查。均在对应模块，不另造完整精读或复制已有方法。

**过程规则是否真的起作用（S，研究精读）：** [AdhereBench：补丁正确与遵循指令怎样分开测](readings/adherebench-process-evidence.md)。具体的触发条件和分母判断已进[任务模块](task-and-context.md#process-witness)。同轮 Databricks 的真实团队交叉试验只补[模型模块：个人交叉与同题重跑的区别](models-and-evals.md#routing-crossover)，不另列产品报道为精选。

**开放式需求的真实验收与计量（研究精读）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [Senior SWE-bench：开放式任务的真实验收与设计质量](readings/senior-swe-bench.md) | [任务](task-and-context.md#useful-guidance)、[验证](runtime-verification.md#adaptive-verifier)、[评测](models-and-evals.md)：有效指导、允许多种正确设计、维护代价独立判断 |
| S | [Code Mode 成本：两套题、真实账本与作者自己的反例](readings/tool-mode-cost-evidence.md) | [评测](models-and-evals.md#cost-counterbalance)：外部对账、顺序反平衡、每成功任务成本、A/A 波动 |

**真实迁移与评审的交付边界（2026-12-26）**

- S：[Codex 与 Copilot 的维护经验：开发与发布依赖不是一回事](readings/d4b-migration-review.md)。关键知识进入[维护](maintenance.md#deploy-state-dependency)和[验证](runtime-verification.md#pinned-ci-review)。
- 同轮只提炼独有机制：[跨步骤深状态覆盖与实际可判定率](runtime-verification.md#deep-state-coverage)、[Skill 中事实与流程的比较混淆](task-and-context.md#skill-location-confound)、[对话结束、作业结束与时效](coordination.md#turn-vs-job)。不因官方产品更新、论文大样本或单方部署故事另造完整精读。

**开发工具的有效状态与真实产物（2026-12-26）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [Grab Scarlet：怎样验真正生成的数据](readings/grab-scarlet-data-validation.md) | [任务](task-and-context.md#effective-skill-release)、[验证](runtime-verification.md#commit-output-manifest)、维护、协调：不可变知识版本、实际产物身份、固定结构生成器、等待接续 |
| S | [GO：iOS 调试入口的实例与并发编辑边界](readings/go-ios-debug-identity.md) | [验证](runtime-verification.md#debug-instance-contract)：准备场景与真实 UI 验收、重启后的目标检查及真实写入状态 |

GMO 的三层送达证据和旧配置反例、Marsh 的原型行为抽取进入对应模块；不额外写完整精读。

**长任务工作方式和大规模审查（2026-12-26）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S+ | [Roblox：把审查做深而不堵交付](readings/roblox-review-economics.md) | [验证](runtime-verification.md#premerge-discoverability)、[评测](models-and-evals.md#shared-review-prefix)：事前可发现性、放行风险与正确性、共享前缀和预热条件 |
| S | [Cognition：模型完成方式怎样影响实际交付](readings/cognition-working-style.md) | [评测](models-and-evals.md#working-style-eval)、任务、协调：允许范围内续做、权限含义、异步事件、独立验证 |

[SWE-Maintain 的继承行为对照](maintenance.md#inherited-behavior)只吸收其有效实验机制，不改默认，也不恢复旧试验。

**从真实调查与 Harness 失效学习（2026-12-26）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [GO Economy：把调查证据接回下一次开发](readings/go-investigation-memory.md) | [上下文](task-and-context.md#verified-investigation-memory)、[调查](coordination.md#investigation-evidence-routing)：核实与时效、规格偏差、证据选路 |
| S | [Qiita 年度复盘：全绿 Harness 的真实失效](readings/qiita-harness-reality.md) | [验证](runtime-verification.md#harness-actual-input)、[评测](models-and-evals.md#fixed-real-input-differential)、维护和上下文：宿主真实入口、固定真实输入差分、兼容目标与反思代价 |

Google BugFixAgent 独有的[轨迹→候选→审查→按需知识](task-and-context.md#trace-to-approved-knowledge)进入上下文模块，不重复已有双向验证。

**长任务可验证目标与规格投入（2026-12-26）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [SDD：同题成本与长期规格腐化](readings/sdd-cost-and-spec-decay.md) | [任务](task-and-context.md#sdd-resolve-intent)、[评测](models-and-evals.md#sdd-unattended-cost)、[维护](maintenance.md#spec-scenario-drift)：信息/流程/决定分开，全轮耗时，真实场景与测试链接 |
| S | [GPT-Ada jillclimb：短指导和真实长任务](readings/ada-jillclimb-long-horizon.md) | 任务、[评测](models-and-evals.md#long-horizon-resource-accounting)、[协调](coordination.md#fixed-goal-progress)、[验证](runtime-verification.md#editable-output-acceptance)：工程约束与消息数分开，墙钟/累积资源，固定验收，可编辑真实产物 |

**Codex 真实长任务和连续性（2026-12-26）**

- S：[Codex 长任务：真实结果没丢，为什么仍然做错下一步？](readings/codex-long-task-state-identity.md)（Outfmur 与两个实际失败 issue 组合）：[当前结果身份](task-and-context.md#result-state-identity)、[区分评估与迭代预算](coordination.md#separate-evaluation-budget)、真实事件归属、[证据语义支持](runtime-verification.md#citation-semantic-support)。
- ruagent 固定源码的历史投影与独立工作状态、Charlie16 的[真重启验证](runtime-verification.md#restart-lifecycle-acceptance)、Daza 的[未触及发布消费者](maintenance.md#unreached-release-consumer)只作具体模块增量，不扩工具选型或另写精读。

**任务路线与生产运行验收（2026-12-26）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [Rounda 半年真实开发：先挑路线](readings/rounda-route-before-process.md) | [任务](task-and-context.md#running-design-vs-direct)、评测、[维护](maintenance.md#architecture-size-reasons)、[验证](runtime-verification.md#mock-in-real-arrival-state)：运行限定的试做、前移成本、结构理由、真实到达状态 |
| S | [Modal-Bench：开发与产物运行的不同验收](readings/modal-bench-production-score.md) | [评测](models-and-evals.md#production-score-and-dev-cost)、[验证](runtime-verification.md#weighted-verified-service)：开发与运行成本、真实行为计分、缺失证据不获分 |

Kaz.H 的[路由检查适用性漂移](coordination.md#route-policy-drift)及旧材料研究的[真实隔离](task-and-context.md#outdated-artifact-isolation)只提炼独立增量，不扩大工具配置。

**持续学习不等于规则持续增加（2026-12-26）**

- S+：[Agent 自我优化：规则越学越多，下一次却不一定更好](readings/self-evolution-regression-evidence.md)（清华跨任务进化 + Lund Notary 保留集研究）：[任务](task-and-context.md#rule-admission-vs-effect)、[评测](models-and-evals.md#cross-task-harness-retention)、[验证](runtime-verification.md#rule-uptake-vs-outcome)。真实证据不代替实效，原失败、新任务与旧能力保留须区分。
- Foresight-SWE 的[原生自审与原任务退化](models-and-evals.md#foresight-review-regressions)、架构上下文[目标不等于现状](task-and-context.md#architecture-intent-vs-reality)仅提炼独有机制，不推通用模型结果或新增全局门禁。

**真实 Codex 维护与可执行工程意图（2026-12-27）**

| 推荐度 | 精读 | 知识已入模块 |
|---|---|---|
| S | [Henry：契约正确不代表值得扩大修改](readings/henry-scope-and-evidence.md) | [任务](task-and-context.md#scope-necessity-vs-correctness)、[维护](maintenance.md#nondefective-behavior-delta)、[验证](runtime-verification.md#precondition-before-after)：必要性、合法但非目标的变化、真实前后证据 |
| S | [Clawcut：少读代码如何保住工程意图](readings/clawcut-executable-contracts.md) | [验证](runtime-verification.md#modeled-transition-conformance)：实际状态机与抽象契约对照，[输出内容](runtime-verification.md#decoded-export-semantics)独立于格式、打包与人工验证边界 |

Prebloom 的[原始输入端到端校准](runtime-verification.md#raw-pipeline-oracle)只提炼独有反例，不把审查一次的结果归因于 Skill。

## 怎么继续维护

在官方工程博客、真实 OSS、资深实践者原文及社区一手问题中寻找**现有模块缺失的机制**；先读全文，把所有可核实的独有知识合并到模块；整篇价值特别高才额外新增精读，不因高评级免除知识提炼。相同事实复用来源链接，不新开重复解释。每项留下原文链接、来源层级与核实日期；可复现时记录结果及失败。

发现与当前推荐冲突时，不选择听起来更新的一方，而是先提取两种做法各自适用的任务，并把可控差异交给同题比较，按[现有证据与采用规则](../../README.md)吸收。不能看见验收或真实结果，就保留待试，不制造通过记录。
