# 00 · AI Coding 现状总览（2026-12）

## 30 秒结论

**强模型已经能连续完成相当复杂的工程任务。先交完整目标、真实事实与验收，使用原生工具运行；只在具体能力、反馈或恢复缺口出现时增加机制。** 人负责产品取舍、改变承诺与授权；Agent 负责实现、取得真实反馈及交回可接续成果。当前默认和真实采用状态以[首页答案地图](../README.md#按目标开始阅读)为准。

| 当前工程问题 | 怎么选 |
|---|---|
| 任务明确，可逆且验收已知 | [直接实现](decisions/planning-and-tests.md)，不按时长或文件数强制拆波次 |
| 模型不知道实际运行结果 | 让它走真实入口、观察结果并继续修改；[可观察的应用、独立裁判](research/frontier/runtime-verification.md) |
| 规格或设计决定尚未明确 | [补决定或先做可抛弃原型](research/frontier/task-and-context.md)，不是先装全套方法论 |
| 已交长任务，需要离开、恢复或并行 | [现成会话和主机选路](decisions/long-tasks.md)，必要时保存有效状态；不因 20 分钟强制切换 |
| 想提高模型、工具或工作流的质量 | [同类真实任务比较](decisions/tool-adoption.md)，验收先于成本；不以厂商榜单或凭空的成功率决定 |

这是当前库的阅读入口，不是通用成功率估计。新外部证据仍属待试候选，采用默认以本仓实际同题对照和接收为准。

<a id="1-代际跃迁从同步聊天改代码到harness-工程与异步沙盒舰队"></a>
<a id="11-历史代际坐标20232026-12"></a>
<a id="12-harness-engineering-的四条确定性反馈回路与仓库基线配置"></a>

<a id="1-格局从补全到agent-舰队"></a>

<a id="1-当前最高水平年初与-10-月到底变了什么"></a>

## 1. 三种真正改变开发者选择的进步

| 进步 | 可核证据与限制 | 对开发的含义 |
|---|---|---|
| 长回合能承担实际完整目标，而非逐行辅助 | [OpenAI GPT-Ada jillclimb](research/frontier/readings/ada-jillclimb-long-horizon.md)报告实作 JavaScript 解释器；计人类指导、并行 Agent、CPU 与墙钟，不能把少量人类提示等同总成本低 | 给真实可执行目标；按产物、可用资源与验收观察是否继续 |
| 模型能在真实产品运行反馈中发现、纠正自己的实现 | [Afterlight](research/frontier/readings/afterlight.md)、[Clawcut](research/frontier/readings/clawcut-executable-contracts.md)分别讨论视觉运行迭代与实际输出/状态机验收；不是所有自主交付都无需人工 | 用模型能真实消费的运行反馈代替反复人工转述，按产品承诺选择决定性检查 |
| 原生宿主开始承接并行、恢复及事件驱动，企业也有针对性的运行器 | [Sierra](research/frontier/coordination.md#2-工作身份和环境比对话身份更重要)、[OpenAI Performance Factory](research/frontier/readings/openai-performance-factory.md)、[Codex 长任务状态反例](research/frontier/readings/codex-long-task-state-identity.md)；真实接回仍会失败 | 先验证现有入口，只有缺在途任务恢复、跨环境工作或重复协调才加机制 |

这些例子不是统一代际阶梯。模型能力、工具调用、可观测性、授权和实际接收各自可能成为瓶颈。普通单会话直接完成仍是重要基线，不因团队规模案例改用一套统一架构。当前模型/价格与宿主支持看 [01 Agent 选型](01-agents/README.md)、[02 模型与成本](02-models-and-cost.md)，具体版本保持各专题核实日期。

<a id="整轮自主实现在哪一步接管"></a>

<a id="2-2026-12-任务自主度与人类接管边界矩阵"></a>
<a id="21-案例深剖整轮自主升级遇阻时接管契约裁决而非接管敲代码"></a>

## 2. 整轮任务怎样分工：接管决定，不接管敲代码

| 任务 | Agent 怎样推进 | 人工决定或另验 |
|---|---|---|
| 确定性缺陷与功能 | 原故障实际触发，修复后同一回归和旧行为 | 改公开契约或无法补齐的任务信息 |
| 跨模块重构、跨端/版本迁移 | 固定现行契约、允许差异和真实消费者，逐步接收 | 哪些行为可改变、发布范围与需要的授权 |
| UI、交互与产品设计 | 走真实用户路径，模型观察画面及状态、比较候选 | 真实使用的质量判断、未自动化的感受 |
| 权限、持久化数据、外部写入 | 在获准环境内调查、实现和演练 | 已有授权之外的副作用；未决结果先对账 |
| 陌生工具/架构选择 | 从需要解决的缺口找实际方法、原型或受控对照 | 价值、约束和接收，不能把模型提案当用户决定 |

旧版的 90%、80–90%、60–75% 等“自主水位”没有同任务、同口径的分母，不应作为成功率或选择依据。[新模型任务评测](research/frontier/models-and-evals.md#1-真题重建与多个正确实现)把任务达成、维护质量和成本分开。

**真实迁移反例：** VS Code 升级 Copilot SDK 的连续 PR 在权限回放差异处停止，之后由负责人确认哪些路径差异可归一化、哪些正文差异必须保留，然后交回 Agent 完成适配。Shopify 原生迁移也把可变值与行为关系分开验。关键是先裁决哪一个标准会改变用户承诺，再恢复执行；不是因出现失败就取消检查，也不是固定回合或按代码量接管。原核实 2026-10-21/22，来源与 PR 链见[整轮交付与争议接管](research/2026-10-12-long-task-evidence.md#p61整轮交付与争议接管)及[迁移答案](decisions/migrations.md)。

<a id="3-多模型协作经济学缓存命中率验证器-roi-与返工税核算"></a>
<a id="31-提示缓存命中率cache-hit-rate是第一成本生命线"></a>
<a id="32-执行器--顾问高档审查员executor--advisor的角色分档"></a>
<a id="33-验证器-roi-与返工税rework-tax定量对账表"></a>

## 3. 如何判断是否省时间和钱

用完全相同的验收比较实际成功率、等待、人工复核与返工、模型用量和运行资源。API token 估价、实际账单与订阅额度不是同一数字；未知成本留未知。缓存下降可提示查前缀、模型/宿主变化，不是通用失败判据。

- [Databricks 团队两周交叉报告](research/frontier/models-and-evals.md#routing-crossover)与[Roblox 评审缓存实践](research/frontier/readings/roblox-review-economics.md)提供具体工作负载中的成本机制，非所有调用模式的倍率。
- [Senior SWE-bench](research/frontier/readings/senior-swe-bench.md)用真实开放工程题区分行为和设计质量；升 effort 或给明确诊断能提升行为，taste 的变化并不相同。
- [四类流程对照](research/frontier/models-and-evals.md#process-package-comparison)和[Facts vs Skills](research/frontier/readings/facts-tools-vs-procedural-skills.md)展示额外流程可能无新增成功却耗费资源，亦有新机制补缺的条件。

不使用未实测的 A/B/C 账单模型、固定返工率或缓存命中率阈值作为推荐。现有实验和测量方法见 [22](22-agent-evaluation.md)、[模型选路](decisions/model-roles.md)。

<a id="21-开放格式共享内容分别核对入口-"></a>
<a id="22-插件化按新增能力采用-"></a>
<a id="25-上下文按需取回保留必要指导"></a>
<a id="26-官方接口先核覆盖再接入"></a>
<a id="23-自主性提升审批与隔离分别判断"></a>
<a id="27-不可信输入可信服务也会返回外部内容"></a>
<a id="24-长时任务与多-agent"></a>
<a id="28-从会话到常驻完成与恢复需要证据"></a>
<a id="29-模型分层与harness-engineering之争"></a>
<a id="4-从趋势到选型跨宿主迁移与九大工程核查点"></a>

<a id="2-九个关键趋势"></a>

## 4. 工具与生态：按实际能力而非品牌跟随

| 选择 | 应该先核什么 |
|---|---|
| 共享项目文件、Skill 或原生工具 | [加载入口、版本、实际内容与结果](research/frontier/task-and-context.md#effective-skill-release)，同格式不保证宿主执行契约相同 |
| 增加语义导航或跨仓索引 | [原生搜索的真实缺口](research/frontier/readings/symbol-navigation-and-cross-repo-scope.md)及实际消费者，不仅是工具调用次数 |
| 自主权限、沙箱与 Hooks | [真实授权边界](decisions/permissions-and-hooks.md)，检查只补明确失效 |
| 并行与持续执行 | [工作身份、宿主、真正产物与验收](research/frontier/coordination.md)；跨会话是否还能使用当前状态 |
| 平台升级、工具迁移 | [新旧版本真实消费者](research/frontier/maintenance.md#5-稳定承诺需要按表面检查源码构建不是发布包检查)，不把版本发布等同已安装可用 |

<a id="5-可直接采用的落地路线图与仓库自检表"></a>

<a id="5-对个人团队的建议"></a>

## 5. 继续阅读：知识、精读与可执行模板

- **现行答案**：[按实际问题进入](../README.md#按目标开始阅读)，不必读完编号百科。
- **前沿知识**：[五模块](research/frontier/README.md)，按工程问题融合一手、社区与外部对照；模块主结论先于文章清单，精读仅保留特别独特的完整来源。
- **当前证据雷达**：[13](13-frontier-radar.md)；**如何自己找更好的方法**：[25 M6](25-ai-exploration.md)；**实际采用**：[19 实测](19-experiments.md)、[22 比较](22-agent-evaluation.md)。
- **直接复用**：[按能力缺口选择模板](../templates/README.md)，已有配置足够时不全部安装。

<a id="6-核心争议看清证据边界再站队"></a>

## 6. 关键争议

- 更强模型与更详细流程哪个更有效？先核信息缺口，再比较同一任务；详见[任务与上下文](research/frontier/task-and-context.md)及[模型与评测](research/frontier/models-and-evals.md)。
- 自动检查是不是越多越安全？独立可见的新失败才有增量，检查命中不是已消除缺陷；[实际验证](research/frontier/runtime-verification.md)。
- AI 是否应该自动合入、部署？分清完整交付、真实集成态、发布授权；[已验证的集成版本](research/frontier/coordination.md#merge-vs-release-readiness)。工程团队生产数据不代替适用于自己仓库的接收条件。

## 来源

各现行主题保留原文、实际核读日期与证据边界。[2026-12-08 旧总览固定版](https://github.com/dbvv1/a1dbv/blob/42e8241ec3d83635e10a7d12a7804dc1e3be084f/docs/00-state-of-ai-coding.md)保存原代际表、版本、成本演示、原始出处与旧主张以供追溯；其中未经同题验证或欠分母的数值与固定流程不再作为当前指导。2026-12-30 按现有答案和已核资料重组；未刷新历史来源核实日。
