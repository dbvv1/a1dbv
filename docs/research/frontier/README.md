# AI Coding 前沿探索

**这是按开发问题组织的知识库，不是文章收藏夹。** 各模块先给实用选路与适用边界，再给具体证据、反例和来源。整篇特别值得深读的材料另有中文精读；所有高价值知识（包括 S/S+）必须进入对应模块。

## 按开发问题找知识

先找眼前的瓶颈，不必按照表格走完整流程。

| 正在决定什么 | 最有用的取舍 | 进入知识模块 |
|---|---|---|
| 怎样把任务交给强模型？ | 明确结果与真实事实就直接做；重要歧义补决定，运行才能选设计则先试做。 | [任务、提示和上下文](task-and-context.md) |
| 搜很多代码仍找不到实际定义或漏改消费者？ | 先看原生搜索能否直接定位，重复定位时用符号查询替代；跨包/仓按实际依赖与并行实现核范围，再验真实消费者。 | [代码定位与范围](task-and-context.md#symbol-navigation-fit) · [实际编辑验收](maintenance.md#semantic-edit-consumer) |
| 怎么判断实现真的完成了？ | 已知目标走真实触发、决定性动作、观察与独立判定；未知问题先探索，找到后再做定向验收。 | [最小足够验证](runtime-verification.md#3-已知路径回归-vs-未知路径可发现性) |
| 样本全绿，但真正的部署条件不同？ | 给真实执行身份、入口/规模与契约；只查会改变行为的环境条件，用对应触发和完整输出验收，而不是全局增加清单。 | [任务线索](task-and-context.md#deployment-context-guidance) · [目标环境](runtime-verification.md#target-environment-trigger) |
| 中途额度用完或要切换 Codex/Claude？ | 有效原生恢复优先；否则在工作中把重要决定/已否决原因、真实 patch、有效验收、下一步留在原任务，接收者先打开实际工件。 | [最小有效状态](task-and-context.md#result-state-identity) · [三种接续方式](coordination.md#resume-consumer-contract) |
| 改了却没生效，接续后事实又变了？ | 规则/配置查宿主实际读取的版本；续做查实际工作树路径、分支、HEAD 和仍有效的结果（仅 SHA 相同不够）；界面没变查本次 build 与实际加载的包。先修第一处不符。 | [知识/配置](task-and-context.md#effective-skill-release) · [工作树](task-and-context.md#result-state-identity) · [运行物](runtime-verification.md#actual-output-rechecks) |
| 测试红了，Agent 该继续改哪里？ | 先分候选、基线、环境、判据及待合修复。只有根因未明才增加假设验证；同一修复不重做，不把等待当成通过。 | [失败归属](runtime-verification.md#failure-attribution) · [修复接续](coordination.md#pending-fix-identity) |
| 要新增/删除 Skill、插件或规则，还是换模型/effort？ | 工具先定位真正缺口与是否实际加载、执行；已有能力够用不叠加。不同做法在同题真实验收下看额外成功及总成本，不以使用次数或小分差决定。 | [工具选路](../../decisions/skills-and-plugins.md) · [实际断点](task-and-context.md#effective-skill-release) · [统一采用对照](models-and-evals.md#process-package-comparison) |
| 长任务为何停、何时值得并行？ | 先收敛共享接口；以产物和未验项推进，只在确有独立工作或异步交接时加协调能力。 | [长任务、并行与持续闭环](coordination.md) |
| 旧系统怎么安全演进？ | 保留有效外部行为和上一版的验收；发布包由承诺版本的真实外部消费者验证，性能同语义同负载比较。 | [维护、迁移、性能与兼容](maintenance.md) |

## 证据怎么读

- **一手**：作者的实践、官方契约或研究；公开可重放代码比仅有结果自述更便于核实，厂商刊载的客户案例仍非独立对照。
- **社区**：实际用户或维护者观察，含单次真实失败；不由此推模型普遍效果或官方内部根因。
- **本仓实测**：明确任务、版本和环境的实际运行；**离线复算/静态核读**不是重跑模型或运行产品。具体证据范围、日期见正文。
- **🧪 未试**：模块综合出的采用候选，外部受控试验也不自动升级本仓默认。同一任务同模型方法对照并经实际接收后，才择优回流答案、模板。[现行答案地图](../../../README.md#按目标开始阅读)。

多篇文章表面相反时，先核是不是比较同一对象：短提示与必要事实、独立验证与重复复审、墙钟与总资源、能否做完与是否值得自动化都不是同一指标。

<a id="首批精选2026-12-25-已核读"></a>
<a id="新增精选2026-12-25-增量"></a>
<a id="新增精选--产品决定与真实交付2026-12-25"></a>

## 额外精读：特别值得全文深入读的文章

评级仅表示整篇阅读价值，不是正确性等级、跑分或硬性收录线。S+ 有独特工程机制、可核产物/结果及清楚边界，可支撑多个决定；S 有可迁移做法、真实过程或重要反例。A+/A 独有知识直接进模块，不必附全文精读。原文入口、上下文和局限保留在精读，不复制原文。以下按主要问题归类，每篇只列一次，跨主题知识以模块为准。

### 任务选择、上下文和规则自优化

| 推荐度 | 中文精读 | 独有阅读价值／对应知识 |
|---|---|---|
| S | [Claire Vo：Persistent 的工程成果和产品偏航](readings/claire-vo-persistent.md) | 大任务之外的真实失败与人如何接手 |
| S | [Lydia Hallie：从 prompt 转向真实执行设置](readings/lydia-claude-code-practices.md) | 近期官方实用指导，覆盖指令、执行、权限、验收与审查 |
| S | [Boris Cherny：新的日常使用方式](readings/boris-workflow.md) | 工具使用变化与按结果组织工作的完整个人经验 |
| S | [JAPAN AI：设计瓶颈前移与可交互产品原型](readings/japan-ai-prototype-decisions.md) | [任务](task-and-context.md)：范围选择、实际组件映射、原型与生产分离 |
| S | [AdhereBench：过程规则是否真的起作用](readings/adherebench-process-evidence.md) | [任务](task-and-context.md#process-witness)：补丁正确与指令触发、行为见证分开 |
| S | [GO Economy：把调查证据接回下一次开发](readings/go-investigation-memory.md) | [上下文](task-and-context.md#verified-investigation-memory)、[调查](coordination.md#investigation-evidence-routing)：核实与时效、规格偏差、证据选路 |
| S | [SDD：同题成本与长期规格腐化](readings/sdd-cost-and-spec-decay.md) | [任务](task-and-context.md#sdd-resolve-intent)、[评测](models-and-evals.md#sdd-unattended-cost)、[维护](maintenance.md#spec-scenario-drift)：信息/流程/决定分开，全轮耗时，真实场景与测试链接 |
| S | [微软 Compose：跨仓迁移怎样审重复和例外](readings/compose-migration-review.md) | [维护](maintenance.md#cross-repo-edit-acceptance)：按改法归组，按目标修订验行为，实际 2/4 不等于已交付一半 |
| S | [Asana：两次真实迁移为何采用相反的流程](readings/asana-migration-reviewability.md) | [任务说明](task-and-context.md#sdd-resolve-intent)与[迁移评审](maintenance.md#reviewable-migration)：已有可验证范例时缩短提示，产品规则难判断时先改评审对象 |
| S | [Rounda 半年真实开发：先挑路线](readings/rounda-route-before-process.md) | [任务](task-and-context.md#running-design-vs-direct)、评测、[维护](maintenance.md#architecture-size-reasons)、[验证](runtime-verification.md#mock-in-real-arrival-state)：运行限定的试做、前移成本、结构理由、真实到达状态 |
| S+ | [Agent 自我优化：规则增加不等于更好](readings/self-evolution-regression-evidence.md) | [任务](task-and-context.md#rule-admission-vs-effect)、[评测](models-and-evals.md#cross-task-harness-retention)：规则准入、实效和原能力保留 |
| S | [Henry：契约正确不代表值得扩大修改](readings/henry-scope-and-evidence.md) | [任务](task-and-context.md#scope-necessity-vs-correctness)、[维护](maintenance.md#nondefective-behavior-delta)、[验证](runtime-verification.md#precondition-before-after)：必要性、合法但非目标的变化、真实前后证据 |
| S | [Cloudinary：实际知识入口与源版本](readings/cloudinary-documentation-reach.md) | [上下文](task-and-context.md#effective-skill-release)、[评测](models-and-evals.md#effective-eval-input)：发现、获取版本、正文入输入与效果分离，包内版本文档实际核查 |
| S | [Facts vs. Skills：重复操作说明与专用工具的真实取舍](readings/facts-tools-vs-procedural-skills.md) | [任务](task-and-context.md#facts-vs-procedure)、[评测](models-and-evals.md#facts-tool-package-cost)：实际事实遗漏、机械/语义分开、四臂相对原生基线的代价 |
| S | [Pydantic：决定的真实来源与生效时序](readings/pydantic-source-and-state.md) | [上下文](task-and-context.md#source-and-effective-state)：委派者身份、追加普通变更与撤回失效状态、实际文件读取时效、历史检索回归 |

### 真实结果、验收设计与产品工具

| 推荐度 | 中文精读 | 独有阅读价值／对应知识 |
|---|---|---|
| S | [Lumivid：子任务成功、导出成功和产品成功是三件事](readings/lumivid-delivery-boundaries.md) | [验最终格式的可见差异](runtime-verification.md#export-consumer-layer)、[长任务接收](coordination.md#turn-vs-job)：错层加门禁、缺字、发布版与实际导出 |
| S | [公共福利表单：能提交，读屏却没说出所选答案](readings/keyboard-focus-and-spoken-feedback.md) | [验证](runtime-verification.md#input-mode-and-outcome)：选中与焦点、纯键盘与读屏浏览模式、扫描与实际交互的证据边界 |
| S+ | [Afterlight：让模型观察真实画面后继续改](readings/afterlight.md) | 可玩产物、精确的视觉反馈和光照技术取舍 |
| S+ | [Berkeley：三个方法都绿，仍共享错误](readings/berkeley-independent-verification.md) | 真错误、独立裁判、故意缺陷和未披露假设，直接改变验收策略 |
| S+ | [Addy Osmani：让 Agent 自己玩应用](readings/addy-observable-apps.md) | 可控制的真实产品状态、模拟发现、时序反例与真浏览器复验 |
| S | [Loom：让设计者在真实产品里自己调](readings/loom-live-design-feedback.md) | [反馈](runtime-verification.md#live-parameter-feedback)：可复制的实时参数、原型与生产接收分离、真实故障入口 |
| S+ | [Claude Code 团队：怎样验证代码和验证者本身](readings/claude-code-verification.md) | [验证](runtime-verification.md)：diff 触发、固定提交、独立裁判、观察模式、检出/核验/上报漏报定位 |
| S | [Senior SWE-bench：开放式任务的真实验收与设计质量](readings/senior-swe-bench.md) | [任务](task-and-context.md#useful-guidance)、[验证](runtime-verification.md#adaptive-verifier)、[评测](models-and-evals.md)：有效指导、允许多种正确设计、维护代价独立判断 |
| S | [Grab Scarlet：怎样验真正生成的数据](readings/grab-scarlet-data-validation.md) | [任务](task-and-context.md#effective-skill-release)、[验证](runtime-verification.md#commit-output-manifest)、维护、协调：不可变知识版本、实际产物身份、固定结构生成器、等待接续 |
| S | [GO：iOS 调试入口的实例与并发编辑边界](readings/go-ios-debug-identity.md) | [验证](runtime-verification.md#debug-instance-contract)：准备场景与真实 UI 验收、重启后的目标检查及真实写入状态 |
| S | [Qiita 年度复盘：全绿 Harness 的真实失效](readings/qiita-harness-reality.md) | [验证](runtime-verification.md#harness-actual-input)、[评测](models-and-evals.md#fixed-real-input-differential)、维护和上下文：宿主真实入口、固定真实输入差分、兼容目标与反思代价 |
| S | [Clawcut：少读代码如何保住工程意图](readings/clawcut-executable-contracts.md) | [验证](runtime-verification.md#modeled-transition-conformance)：实际状态机与抽象契约对照，[输出内容](runtime-verification.md#decoded-export-semantics)独立于格式、打包与人工验证边界 |
| S+ | [GUI 测试：自由发现与定向验收](readings/gui-discovery-vs-acceptance.md) | [验证](runtime-verification.md#3-已知路径回归-vs-未知路径可发现性)、[决定性动作的判定](runtime-verification.md#executed-step-verdict)：触发场景、真实操作、判据隔离及误收修正 |
| S | [Tabelog：失败归属、共享测试消费者与待合入修复](readings/tabelog-qa-cause-loop.md) | [验证](runtime-verification.md#failure-attribution)、[协作](coordination.md#pending-fix-identity)：连接真实决定证据、修正确的层、避免重复修复而不误放行 |
| S+ | [TwinEnv-Bench：样本通过却不能部署](readings/twinenv-environment-adaptation.md) | [验证](runtime-verification.md#target-environment-trigger)、[评测](models-and-evals.md#deployment-prompt-ablation)、[任务](task-and-context.md#deployment-context-guidance)：同任务改一个环境因素、真实触发/输出、短提醒与完整检查的成本与边界 |
| S | [Databricks SLAyer：让 Agent 提出能被推翻的根因](readings/databricks-slayer-cause-evidence.md) | [验证](runtime-verification.md#falsifiable-cause-check)、[协作](coordination.md#pending-fix-identity)：故障计量单位、未知余量、预测后独立执行、真实复发与待修复 |

### 模型选择、代价与真实对照

| 推荐度 | 中文精读 | 独有阅读价值／对应知识 |
|---|---|---|
| S | [DevTune：用刚公开的语言交付三个程序](readings/blood-cold-start-cost.md) | [评测](models-and-evals.md#cold-start-build-tax)与[上下文](task-and-context.md#effective-skill-release)：同成品不同成本、断言数与整项交付、工具内的版本化知识；[验证](runtime-verification.md#4-独立裁判不能共享被测实现的错误)：实际重启参考 |
| S+ | [Uber：在真实合入 PR 上选择模型](readings/uber-swe-benchmark.md) | 真实任务重建、另类正确实现、成本及统计不确定性 |
| S | [Anthropic：去掉过期 Harness 约束](readings/anthropic-unhobbling-harnesses.md) | 有受控反例和代价，适合讨论减流程；基准并非编码 |
| S（专题） | [简约 Harness：Freehand 研究与后续更正、反例](readings/harness-eval-corrections.md) | [真实评测](models-and-evals.md)：固定模型/有效配置、窄题与多文件分层、单因素对照 |
| S | [Workhorses：先测模型缺什么，别重造 Harness](readings/workhorses-review-profile.md) | [评测](models-and-evals.md#process-package-comparison)：通用与个性化规则三臂、未交付、原能力回归、非等预算大仓反例 |
| S | [Code Mode 成本：两套题、真实账本与作者自己的反例](readings/tool-mode-cost-evidence.md) | [评测](models-and-evals.md#cost-counterbalance)：外部对账、顺序反平衡、每成功任务成本、A/A 波动 |
| S | [Asana：同一任务的历史、缓存与缺交付](readings/asana-browser-history-cost.md) | [评测](models-and-evals.md#mutable-history-cost)、[上下文](task-and-context.md#3-保存决定的来源不把历史塞进常驻文件)：重复读取与重复付费分开，事实留到末轮仍不一定交齐 |
| S | [DoGBench：文档该不该改，写对了读者能否做完？](readings/dogbench-docs-reader-path.md) | [任务边界](task-and-context.md#docs-reader-trigger)、[实际入口](maintenance.md#docs-canonical-route)、[验收](runtime-verification.md#docs-proof-boundary)、[双向误判](models-and-evals.md#docs-delivered-abstention)：用 Pants 已合入评审区分提醒与可完成的操作 |
| S+ | [Roblox：把审查做深而不堵交付](readings/roblox-review-economics.md) | [验证](runtime-verification.md#premerge-discoverability)、[评测](models-and-evals.md#shared-review-prefix)：事前可发现性、放行风险与正确性、共享前缀和预热条件 |
| S | [Cognition：模型完成方式怎样影响实际交付](readings/cognition-working-style.md) | [评测](models-and-evals.md#working-style-eval)、任务、协调：允许范围内续做、权限含义、异步事件、独立验证 |
| S+ | [历史 bug guardrail：90% 目标与真实新增检出](readings/past-bugs-guardrail-increment.md) | [评测](models-and-evals.md#historical-guardrail-increment)、[维护](maintenance.md#ratchet-existing-defects)：同 bug 三版基线、差分红灯语义、留出泛化与类型旧债遮蔽真缺陷 |
| S | [Modal-Bench：开发与产物运行的不同验收](readings/modal-bench-production-score.md) | [评测](models-and-evals.md#production-score-and-dev-cost)、[验证](runtime-verification.md#weighted-verified-service)：开发与运行成本、真实行为计分、缺失证据不获分 |

### 长任务、协作、恢复与持续交付

| 推荐度 | 中文精读 | 独有阅读价值／对应知识 |
|---|---|---|
| S | [CompCert4Lean：迁移后的证明全绿，究竟证明了什么？](readings/compcert-port-proof-boundary.md) | [验证](runtime-verification.md#port-proof-consumer)、[长任务](coordination.md#tail-work-vs-acceptance)、[评测](models-and-evals.md#search-budget-vs-workload)：真实消费者、收尾反例、同预算却不同输入 |
| S | [CCF：Codex 审查从太快变成太慢](readings/codex-review-coverage-and-convergence.md) | [复审与恢复](coordination.md#review-coverage-and-convergence)：用有效读取判断覆盖，区分验证修复和重新普查，只补缺证据的历史变化 |
| S | [OpenAI Performance Factory](readings/openai-performance-factory.md) | 从人工实践到可测、可持续的生产闭环 |
| S+ | [Callstack：真机验收和长任务卡点的实战闭环](readings/callstack-delivery-loop.md) | [验证](runtime-verification.md)、[协调](coordination.md)：设备资源隔离、旧新比较定位非 PR 缺陷、历史规则回放与真实进展 |
| S | [agent-dispatch：切换后仍有 PR，却丢了验证反馈](readings/dispatch-fallback-verification.md) | [协调](coordination.md#fallback-feedback-path)、[验证](runtime-verification.md#review-visible-evidence)：实际执行者的返修机会、只读评审收到的证据与三组旧／新回放 |
| S | [Salesforce：多 Agent 的保留贡献与组织成本](readings/swarm-retained-contributions.md) | [协调](coordination.md#swarm-retained-work)、[评测](models-and-evals.md#swarm-adjusted-horizon)：真实独立交付、共享环境内的独立 worktree、投票失败反例、参考时间与真实支出 |
| S | [GPT-Ada jillclimb：短指导和真实长任务](readings/ada-jillclimb-long-horizon.md) | 任务、[评测](models-and-evals.md#long-horizon-resource-accounting)、[协调](coordination.md#fixed-goal-progress)、[验证](runtime-verification.md#editable-output-acceptance)：工程约束与消息数分开，墙钟/累积资源，固定验收，可编辑真实产物 |
| S | [Codex 长任务：旧事实导致错误接续](readings/codex-long-task-state-identity.md) | [上下文](task-and-context.md#result-state-identity)、[协调](coordination.md#separate-evaluation-budget)：结果身份、评估预算、证据支持 |
| S | [FixedBench × SWE-Residual：该停手还是继续修](readings/inherited-patch-or-no-change.md) | [接手续写](coordination.md#inherited-acceptance)：已修状态的多余改动、半成品的错误停手与[干净基线对照](models-and-evals.md#starting-state-robustness) |
| S | [DRESS CODE：多个 Agent 共享本机验证资源](readings/devpool-local-verification-queue.md) | [验证](runtime-verification.md#queued-verification-identity)、[评测](models-and-evals.md#local-verify-feedback-latency)：真实候选身份、重检查调度、旧请求替换与异步反馈、浏览器生命周期 |
| S+ | [Uber / BizReach：合入更快，仍只发布已验证结果](readings/verified-integration-head.md) | [协调](coordination.md#merge-vs-release-readiness)、[验证](runtime-verification.md#verified-integration-head)：共享 CI 瓶颈、两种合入策略、真实集成态、晚到绿灯竞态与实际可发布吞吐 |

### 旧系统维护、迁移与真实发布

| 推荐度 | 中文精读 | 独有阅读价值／对应知识 |
|---|---|---|
| S+ | [Quixote：长回合构建高性能引擎](readings/quixote.md) | 公开源码、成本与失败优化；12-28 撤回原比测，校准实际入口和会话冷热 |
| S | [Bloomberg：谁能验证生成的迁移包](readings/bloomberg-migration-handoff.md) | [维护](maintenance.md#migration-receiver-evidence)：结构化提取与自由改写的边界、动态插件与帮助假绿、替代 PR 的实际复用 |
| S | [AMD MOAT：127 次移植，哪些验证和经验能复用？](readings/amd-moat-evidence-reuse.md) | [迁移验收](maintenance.md#port-evidence-reuse)与[共享知识](task-and-context.md#skill-claim-scope)：用实际差异撤销豁免，用相邻 API 的反例收窄通用规则 |
| S | [NICAM：代理迁移气候模型，谁来判新旧哪边错？](readings/nicam-coupled-port.md) | [维护](maintenance.md#coupled-port-oracle)：区分夹具给的输入与真实初始化；用等义进程划分发现旧版自身的错误 |
| S+ | [Shopify：90 天重写生产渲染器](readings/shopify-renderer.md) | 旧系统定契约、低延迟反馈、线上镜像与回滚，贯穿整场迁移 |
| S | [Anthropic：迁移 Messages API 的真实反馈闭环](readings/anthropic-api-migration-oracle.md) | [维护](maintenance.md#live-oracle-boundary)、[调查上下文](task-and-context.md#verified-investigation-memory)：同一模型输出回放、差分指纹与根因分离、旧契约演进 |
| S | [Code Puppy → Pax：真实插件消费与 runtime 迁移](readings/code-puppy-runtime-migration.md) | [维护](maintenance.md#runtime-distribution-consumer)：旧 import 对象身份、hook 注册与触发、实际发布包与依赖、可恢复迁移 |
| S | [Grok Android：真实跨平台契约与并行缺口](readings/grok-android-parity-gap.md) | [维护](maintenance.md#target-platform-parity)、[协调](coordination.md#parity-gap-ownership)：目标端行为、占位与发布、共享任务状态纠偏、构建等待 |
| S | [OpenAI：维护任务的真实收益与代价](readings/openai-maintenance.md) | 有实际工程结果、同题模型差异和具体优化方法 |
| S+ | [Dora：持续合入 Agent 代码仍保实际用户契约](readings/dora-agentic-engineering.md) | [验证](runtime-verification.md)、[维护](maintenance.md)、[评测](models-and-evals.md)、[协调](coordination.md)：组合冲突、无效回归、评审误报、实际发布包 |
| S | [Codex/Copilot：开发与发布依赖](readings/d4b-migration-review.md) | [维护](maintenance.md#deploy-state-dependency)、[验证](runtime-verification.md#pinned-ci-review)：真实数据迁移、版本复审 |
| S | [RepoDiet：发现旧代码之后怎样正确停止](readings/repodiet-selective-deletion.md) | [维护](maintenance.md#2-删除代码先验证确实不再需要)：必删/可删/仍受支持的区分、绿灯旧调用失败、重复搜索的边界 |
| S+ | [代码导航：从符号检索到真实跨仓消费者](readings/symbol-navigation-and-cross-repo-scope.md) | [任务](task-and-context.md#symbol-navigation-fit)、[评测](models-and-evals.md#navigation-substitution-evals)、[维护](maintenance.md#semantic-edit-consumer)：四臂工具反例、实际上下文节省、跨仓语义覆盖与真实测试 |
| S+ | [ArchUnitTS：短指令与可执行架构规则四臂对照](readings/archunit-prose-vs-executable.md) | [评测](models-and-evals.md#architecture-rule-factorial)、[维护](maintenance.md#architecture-rule-boundary)：prose 对照的真实 null、运行中的架构反馈、未编码边界依旧失败 |

[首批 16 篇历史批次](../2026-12-25-frontier-practice.md)保留旧记录和入口。没有独立精读的来源不意味着价值较低，例如 [Databricks 成本交叉](models-and-evals.md#routing-crossover)、[BG-DIVER 深状态探查](runtime-verification.md#deep-state-coverage)、[Prebloom 原始输入校准](runtime-verification.md#raw-pipeline-oracle)均已进入对应模块。

## 怎么继续维护

每轮先查模块缺口，读公开原文，判定是否增加独有机制、可核数据、反例、重要纠正或改变适用边界。并入最相关的既有主题，同类来源补证据或反例，不按批次再开重复知识小节。整篇阅读价值足够才额外留精读。如果新发现改变选路，需同步改模块首屏的结论与条件；如果只增加同义案例，不改首屏、不扩页。

发生冲突先区分任务、模型、有效配置、目标指标与证据范围，再用可控真实对照验证。无可靠新知识可以不新增文章；有共识、交叉矛盾或冗余时优先整理现有内容。采用仍遵循[现有证据与采用规则](../../README.md)，不制造通过记录或以篇数衡量进度。
