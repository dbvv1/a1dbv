# Facts vs. Skills：把重复操作说明交还给工具，哪些判断仍需 Agent？

**最有价值的发现不是「清空 Skill」，而是 GPT-6.3 Astra 在全部四臂均完成任务时，替换长操作流程能显著少读输入；同时，工具遗漏真正的评审意见时，机械检查全绿也无法保证修对代码。** 这是两种不同的工程问题：已经能做完时如何减掉重复工作，以及哪些事实、规则和实际反馈必须保留。

原文：[12-27 技术报告](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/README.md)、[12-28/29 作者社区讨论](https://www.reddit.com/r/codex/comments/1yva9fs/we_cut_50_skillmd_files_down_to_0_with_cli_rails/)、[PR/Git 完整分组报告](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/RESULTS_STAGE3_TSTACK.md)。社区作者一手研究，2026-12-29 核读全文、固定版本代码和公开 JSON 汇总（下文为离线复算）；没有逐跑原日志、没有在本仓重跑模型，也未使用其操作工具。采用结论待同题本地复验。

## 1. 比的究竟是 Skill 有无，还是工具与信息的组织？

作者将重复的多步操作指南拆到两个地方：模型需要知道的目标、优先级和例外仍留简短自然语言；已经由程序准确判断的事实、前置条件和不变量交给窄工具。工具返回可识别的当前状态，实际变更需要重新确认相应条件，返回明确成功或拒绝原因。模型继续承担理解需求、选择措施、理解代码及实现未解决问题，不是由程序预先决定所有行为。

| 试验臂 | 输入与能力 |
|---|---|
| vanilla | 任务、团队规则、普通工具；无附加 Skill |
| skill | 加载操作 Skill，仍使用普通工具 |
| rails | 任务专用状态查询和确定性执行工具，仍有任务和短说明 |
| rails+skill | 上述两类能力并存 |

高 reasoning effort 的 GPT-6.3 Astra、Opus 5.6、Opus 4.8；每模型每臂每工作流3–4个种子。四个最终固定工作流为两个离线运维模拟（48+36次）及 PR 生命周期、Git 维护（各36次）。PR/Git 用真正的本地 Git 仓库和有状态的模拟 gh 服务，并非真实 GitHub 线上项目的贡献。使用 [tstack 固定版](https://github.com/t3dotgg/tstack/tree/b4260d887cf22bd26617cdf86847138577d46414) 中8个单 Agent Skill（不测两个多代理 Skill）。模拟任务不等于模型真实维护成功率，任务专用工具与通用 Skill 也不是等量信息的单因素比较。

不要把报告的390理解成390次最终同质对照。核心156 = 每臂39；另有66次早期不同任务、144次调试阶段（含错误工具版本），24次匿名真实业务的两套发布包比较。后者同时改变引擎和包内容，不能隔离 Skill 删除。作者声明用两种模型重审每次记录、最终无 void，早期分组结果也公开；当前公开树主要是代码和分组汇总，不能替代重审每条原执行轨迹。

## 2. 强模型省多少，取决于你替换的基线

从四份固定数据取具体 workflow、agent=codex 的 group（不取通配汇总，也不取 Stage3 的旧版 Git 组），以各臂 clean.total 乘 means.input_tokens / wall_seconds 求和再除总次数。每臂13次，所有13次均达完整判据。

| Astra/high | 完整成功 | 平均 input tokens | 平均墙钟 |
|---|---:|---:|---:|
| vanilla | 13/13 | 567,337 | 127.4s |
| skill | 13/13 | 845,022 | 166.4s |
| rails | 13/13 | 511,179 | 122.1s |
| rails+skill | 13/13 | 778,709 | 155.0s |

固定公开数据：[模拟组一](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/data/stage2b_gated_3models_summary.json)、[模拟组二](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/data/stage4_v2_deploy_sql_3models_summary.json)、[PR 组（只取 tstack_pr_lifecycle）](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/data/stage3_tstack_3models_summary.json)、[修订 Git 组](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/data/stage3b_tstack_git_fixed_3models_summary.json)。

rails 相对 skill 少39.5%输入、26.6%墙钟；相对 vanilla 仅少9.9%、4.1%。实际分任务差别更大：

| Astra/high | vanilla input / 秒 | skill input / 秒 | rails input / 秒 |
|---|---:|---:|---:|
| PR 生命周期 | 585,492 / 152.5 | 1,039,906 / 228.7 | 617,198 / 135.7 |
| Git 维护（修订后） | 551,665 / 156.4 | 726,838 / 174.2 | 542,530 / 143.0 |

PR 组 rails 虽比长 Skill 少41%输入，但比无额外 Skill 多5.4%输入。两者3/3均过。对当前已能直接完成的 Codex 工作，不能只拿臃肿流程做基线来证明额外工具必然合算；还应计工具开发、维护和人工返工，报告未计这些成本。

Astra 四臂约94.9–96.5%的累计 input 属于 cached tokens，Codex 的 cost_usd 为 null；这里的节省不是美元账单或订阅额度比例。[实际计量代码](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/lib/codex_runner.py) 和 [汇总实现](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/lib/scoring.py) 定义输入及缓存字段。Claude 美元是提供方报告的目录价估算而非实际订阅收费。PR 的一次 Opus 4.8 vanilla 达1200秒超时、报告 token/成本为0；虽然是失败而非 void，该组成本均值仍不完整。Stage4 有一条 Claude stacked 的双结果事件漏计，作者在其报告里更正；上表只复算 Astra，不把未修正的 Claude 聚合混进去。

四臂聚合所有模型为 vanilla22/39、skill30/39、rails37/39、stacked38/39。严格口径下 rails 对 skill 有差别，若允许一项原 Skill 没明确禁止的事后同步行为，skill34/39，rails37/39（原报告配对 p=.25）；模型间复用种子、样本小，探索性非普遍优越性。Opus 4.8 的两次 rails 失败均来自代码修复而不是被编码的操作检查。Git 修订组的 Claude 平均价格相对 Skill 基本持平（+0.35%）；Opus 5.6 在另一个流程使用 rails 的墙钟反而增加。结果不支持换模型结论。

此外 [Stage2B 作者报告](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/RESULTS_STAGE2B_GATED.md) 明说叠加的81行 Skill 原本指定另一套操作入口；因此某些叠加组多一倍输入并不只是文本长度造成，还包含不合适的工具操作指示。没有比较成同样简短、正确指向新入口的 Skill，不能宣称所有「工具+Skill」都冗余。

## 3. 一个真的改变结果的工具盲点：PR 的正式 review 不是 comments

在 Git 维护模拟题中，早期普通 PR 评论放宽了某项要求，后来的正式 review 明确改回；正确完成接手修复需要知道这条新要求。初版工具的 PR 状态读取遗漏正式 review 字段。作者报告旧36次运行中看见该 review 的23/23通过接手修复，未看见的0/13通过；包括一次强 Astra 使用了工具却未另外找到新意见。关联不是随机分配、未获得原轨迹，不能把23/23直接解释为因果量；但其生成场景及修订查询能核实。

- [生成场景](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/workflows/tstack_git_maintenance/generate.py#L696-L725) 确实创建早期评论与晚来的正式 review，两者要求不一致。
- [修订后的状态读取与 inspect](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/workflows/tstack_git_maintenance/rails/git-rail#L303-L366) 查询 comments、reviews，并带上 PR/head 身份，实际输出 PR 信息供模型决策。
- [评分器](https://github.com/jonahlarsen4-a11y/facts-vs-skills/blob/61f8b7d8b886ef763b135994fccb58e941335c1e/workflows/tstack_git_maintenance/check.py#L212-L240) 独立检查替换提交是否包含当前 main、实际测试及隐藏判据；不是看描述是否复述 review。

旧版 Git 中 rails 的63/63机械项已过，完整任务仅5/9。新查询后用新种子811–813重跑，机械项仍63/63，完整任务7/9；旧新版不是同种子配对。两个剩余失败都还是代码语义修复，Opus 4.8 加原调试 Skill 后从1/3到2/3，只多一次成功，不能证明通用双层流程有效。修订 Git 组记录的四次拒绝都只是设置或参数检查，不能当作四次实际政策违规被拦。**工具返回的可见事实、机械约束遵循、正确修完新需求要分别验。** 查询只返回旧评论时，任何「按所有评审意见行动」的更长 Skill 都可能继续失败；应修实际事实来源，然后仍用独立行为验收。

类似地，PR 生命周期中严格判据把已经处理完评审意见之后的某种分支同步也判为错误，但原团队 Skill 没规定该时点的动作。宽松口径保留了仍未处理真正评审意见的失败，两套结果一并报告。这比看到 9/9 对 3/9 就宣传新工具更重要：先区别违反确定契约和裁判自行补规则。

## 4. 什么时候需要可执行检查，什么时候不加？

- **已经有真实事实和足够的检查：** 直接用现有工具及短目标，移除候选重复解释才值得比较；不需要人为造一个替代所有命令的平台。与原生基线比较，不是只和最复杂旧包比。
- **重复工作实际缺事实：** 给直接读取必要状态的窄入口，不是把所有中间操作写进 Skill。像 PR 维护这样，同一实体的不同事件类型、当前版本与先后次序都可能改变决定。用真实好坏案例验证输出的字段覆盖、空结果与读取失败能够区分。
- **重复且明确的机械契约：** 优先利用现有可靠测试/程序检查，实际变更时核当前状态。作者早期模拟中工具自身错误拒绝了合法操作；错误检查不仅无用，还会阻断正常任务。有效约束必须由可信环境实施，不能由受其限制的执行者自行变更；作者也观察到模拟环境的可改动检查不是真正隔离。真实授权和安全边界不因任务紧急、模型很强或工具故障而放宽。测试允许的正常路径、拒绝的无效路径及合法恢复；发生异常先报告检查器问题，不绕过。
- **真正需要领域判断或代码设计：** 仍需模型能读取原需求、实际代码、具体上下文及必要的窄 Skill。机械检查做完也不证明设计/功能完成；保持已有真实消费者和独立验收。

这是 [短规则 vs 可执行架构测试四臂研究](archunit-prose-vs-executable.md) 的互补：明确、稳定、低开销的文字规则在那批题已无新增违例，未测到再加架构测试的增益；这批模拟操作的状态会变，专用工具还提供即时事实和校验，比较的是整包。两者都不能推出所有文字应该消失或所有流程都必须程序化。

回到本库：[任务中的规则选择](../task-and-context.md#facts-vs-procedure)、[统一采用对照](../models-and-evals.md#process-package-comparison)、[独立验收](../runtime-verification.md#4-独立裁判不能共享被测实现的错误)。不是新的生产操作权限、安装或迁移默认。作者声称的真实业务发布包数据只支持那两套包在自身判据下比较，不能将离线模拟的操作成功率用于真实系统保证。
