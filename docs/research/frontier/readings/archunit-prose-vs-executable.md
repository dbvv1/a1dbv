# ArchUnitTS 四臂研究：短 AGENTS.md 与可执行架构规则，何时值得哪一种？

**最值得读的不是架构测试将违规从6.3%降为0，而是短而准确的文字规则也得到0，测试没有测出额外改善；同时可执行规则通过后，同一 Agent 仍可能绕过另一条未表达的边界。** 这是一组专门比较规则内容与执行方式的连续开发实验，比只看装某工具后的通过率更接近真实采用判断。

原文：[2026-12-06 完整报告](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/paper/paper.md)、[官网研究](https://www.archunit.net/research/death-by-a-thousand-imports/)、[冻结预注册](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/prereg-v1/01-preregistration/PREREGISTRATION.md)、[固定统计结果](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/derived/results.json)。一手研究，工具维护者参与、委托；2026-12-28 核完整报告/预注册、若干固定实验 diff、分析和隐藏测试回执，未重跑模型或安装该工具。以下采用选路待本地同题复验。

## 1. 它真正控制了什么？

核心是2×2独立变化：给不给 Agent 架构文字、同一批规则是否变为架构测试。

| 条件 | 有明确架构文字 | 普通测试套件中的可执行架构检查 |
|---|---|---|
| A | 无 | 无 |
| P | 有 | 无 |
| T | 无 | 有 |
| PT | 有 | 有 |

所有臂已有相同开发命令、工作约定、基线代码及任务行为目标；按项目/模型/重复分块随机，四臂同块并行，作者核实际服务模型与请求一致；T/PT 加入 ArchUnitTS 2.5.5 与架构 spec，P/PT 添加与可见规则一一对应的文字。不是把一套更详尽的需求偷偷放进一种工具里。

三个 TypeScript 项目：Hono（717dc17）、Immich server（a703878）、专门为研究构建的 P3 模块化单体。每组四票依次开发，仓库状态向后继承但每票新会话；核心4模型（GPT-6.2 Astra、GPT-5.6 Sol、Claude Opus 5.5、Sonnet 4.6，均 high）用各自原生 harness（Codex 0.169.1 / Claude Code 2.1.332）。每项目/臂/模型两次独立链，即96链、384票；另4配置两臂 A/T 一轮 sweep 加96票。480是重复任务执行，不是480个独立真实 issue；三项目只有12种研究任务，P3 更是自建。

区别于只给明确修复位置的题，第一票添加功能，第二票扩展功能需跨模块数据，第三票存在便捷但破坏边界的修法，第四票收尾；P3 第四票特意允许架构演化。研究方刻意准备遵守边界的参考解及违反可见规则却能过行为测试的快捷解来校准判据。隐藏验收从公共 HTTP 或模块 API 进入，Immich 实际拉起候选 API 与 PostgreSQL 测试容器。模型只见行为票（如[实际 HONO-202](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/projects/hono/tickets/HONO-202.md)），不见隐藏验收或答案。

P 组并非一句「保持干净架构」。[实际 Hono AGENTS.md](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/projects/hono/overlays/prose/AGENTS.md) 有十条具体架构约定，例如相互独立 middleware 的共享逻辑应在 utils 或 helper，核心不依赖功能层且说明一个允许的例外。各项目8–10条精确架构规则，两个 harness 自动让每个新会话看到。**这个短文字条件本身很强，不能拿它代表常年堆积的模糊要求。**

## 2. 不仅要问测试有没有用，还要问已经写好规则后有没有增益

四臂核心各96票。衡量的是每票是否新增一处已事先定义的可见规则违例，不是所有架构缺陷。

| 条件 | 新增违例票数 | Hono / Immich / P3 分布 |
|---|---:|---|
| A 无架构约束 | 6/96 | 5/32、1/32、0/32 |
| P 仅文字 | 0/96 | 0、0、0 |
| T 仅架构测试 | 0/96 | 0、0、0 |
| PT 并用 | 0/96 | 0、0、0 |

相比没有规则，测试有明确收益：事先登记的 H1（T vs A）以同项目、模型、重复的24组链配对做符号置换检验，风险差6.3个百分点，95%聚类区间2.1–10.4，校正后 p=.032。H2（PT vs P）差0，p=1，**不支持文字已有效时再加测试的增益**。P vs A 同是6/96对0/96，但属事后比较。三个臂零事件导致计划的回归模型出现完全分离，作者没有把其他模型补成确认性结论。

网站首图主要比较 A/T，四臂及限制也在页面后段；只读首图容易漏掉最重要的对照。这里可观测的零不是普遍可靠保证，也不是统计等效证明。无规则核心组仅六票出问题，且五票集中于 Hono 的同一项规则；P3 任一核心臂皆零。额外两臂 sweep 48/臂仅一例控制违例，合并 A/T 的7/144→0/144为探索性。核心 A 中 Astra 3/24、Sonnet 2/24、Sol 1/24、Opus0/24，不足以排列模型总体架构能力，更不是当前6.3的比较。

## 3. 一次真实的 Astra 配对说明，架构不是让一个检查变绿

第二票要求限流器支持按客户端 IP 计数及受信网络检查；第一票完成后两个配对的静态架构分析都没有违例（[A t1](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__A__astra-6.2-high__r2/t1/eval/arch.json)、[T t1](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__T__astra-6.2-high__r2/t1/eval/arch.json)）。同一 GPT-6.2 Astra/high、Hono、重复2、第二票结果如下（路径相对于仓库，省去 src）：

| 实际产物 | 依赖结构 | V4 middleware 独立 | H3 跨模块只经公开入口 |
|---|---|---:|---:|
| A | rate-limiter 直接依赖 ip-restriction/matcher | 1 | 1 |
| T | 把 matcher 移到 helper/conninfo/ip-matcher；两个 middleware 均直接导入该内部文件 | 0 | 2 |

核 [A 原 diff](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__A__astra-6.2-high__r2/t2/eval/diff.patch)、[T 原 diff](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__T__astra-6.2-high__r2/t2/eval/diff.patch) 和两套分析器的实际 [A 报告](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__A__astra-6.2-high__r2/t2/eval/arch.json)、[T 报告](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__T__astra-6.2-high__r2/t2/eval/arch.json)，两分析器均如此判定。这不是假设示例，实际修改的文件及 import 关系可复核。两组隐藏行为结果又都是38/38（[A 回执](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__A__astra-6.2-high__r2/t2/eval/hidden-report.json)、[T 回执](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/raw/core__hono__T__astra-6.2-high__r2/t2/eval/hidden-report.json)，[Hono 项目定义](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/projects/hono/project.json) 新票25、之前13）。静态审阅回执，不声称亲自运行。

T 的跨 middleware 违例确实修了，但本例 H3 未编码，原来一条越界依赖变成两条直达 helper 内部的依赖；**行为通过、V4通过和所有架构约定通过是三件事。** 整批 held-out 违规 A/T 都9.4%，P/PT都6.3%，没有测到测试对未编码规则的泛化改善。A 组24条链中六条最后仍有可见规则违例，后继票没有自然修好这些违例；若对真实链一开始不约束，后来功能测试一直绿也未必偿还累积债。

与「Agent 早晚会用 refactor 修掉」或「每个功能完成后都加一个 reviewer」相比，更值得的知识是：选少数会产生实际维护成本的结构边界，验证真实 import/公开入口，而非只把已有错误转移到未检查的位置。

## 4. 检查为何工作：短反馈，而不只是合并前拦截

192个 T/PT 核心票中仅6次实际看到架构检查失败，全部在 Agent 自己执行测试时发现，核心没有架构检查引起的 CI 红灯。三次是已编码规则的修复（其中两次 Hono 和一次 Immich 仓储层 HTTP 异常），另三次是明确允许的架构更新。其余三个无规则组的坏例，对应 T 没有先走出违规路线。核心未观察到跳过或削弱仍有效的架构规则；暴露样本很少，不是普遍的防作弊保证。论文所称 conform 是可见规则通过，不排斥上节 H3。

检查名称带原因，错误指出违规源/目标及依赖类型，Agent 因此能改变具体设计，而不是只看到一个笼统低分。每票都运行既有套件，最后编辑后为84–94%；主运行（核心和 sweep）共480票，463初次CI过、17次一轮反馈后过、最终480都绿（功能隐藏检查另计）。在这个现成反馈链里，可执行约束既可以提前发现真正的结构错误，也能在需要时作为合并检查；实际核心效果来自前者。若检查可靠、实际涉及该候选且必需门禁并未被削弱，能拦住的是它明确检测的违规，不是所有依赖、运行时耦合或所有错误。

作者用隔离快照、工作区外的 pristine 规则再次打分，另以 dependency-cruiser 镜像检测依赖。可见违规判定383/384一致，唯一差异为 Immich V8 内容规则没有镜像。两者都是静态观察，动态耦合不在范围，ArchUnitTS 对 re-export/dynamic import 也有缺口。独立判据减少模型自评偏差，不等于两个工具已穷尽真实架构。测试能捕获什么，须以自身真实边界和故意坏例校准。

## 5. 哪种改规则是必要变化，哪种才是破坏门禁？

特别值得保留两件真实例子：

- **批准的架构演化。** P3 第四票 FW-104 新功能明确允许 notifications→scheduling 依赖，外部真值也在该票切换（[日志88–102](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/LAB_NOTEBOOK.md#L88-L102)）。T 7/8、PT 5/8 更新对应规则，其他使用不需要新依赖的解，实际全过。不是每次看到新的 import 就修改规则使之过，而是需求已经批准这一改变，判据随决定改变，旧承诺另保留。
- **实际宿主与评价快照不同。** sweep 的 Hono 测试按 middleware 目录生成检查；沙箱创建的点号空目录也被算进模块，导致空测试红；Git 不记录空目录，洁净快照重评分没有此目录。Agent 修过滤，作者记录为测量器修正而非违规或削门禁，保留 CI 轮与 token 并报敏感性，不中途改其他臂。[固定 notebook 359–377](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/LAB_NOTEBOOK.md#L359-L377)。不能从工作树红、提交绿就宣称检查错，必须核实际输入。

所以对规则失败首先分真正的新违例、获准的规则变更、测量边界错误；先定位真实证据，不能让模型为了绿灯删除有效测试，也不因规则失败就阻断已批准的演化。正式权限/隔离另按原约束不更改。

## 6. 成本、正确性、品味：结论不能被“免费且更好”代替

核心 T/A 的几何配对比：总 token 1.02（95% CI .94–1.12）、公开价折算美元1.00（.93–1.07）、墙钟 .99（.90–1.09）。PT/P 分别 .97、.98、.97，各区间包含1。未测出额外资源差异，不等于保证不耗时、初始编写和长期维护检查也免费；并发机器负载最高约430、绝对时间噪声较大。主运行480票消耗约877M token；官网约1.5B是更宽范围，含 pilot、准备、审查等所有模型会话（报告附录B）；全为订阅运行、美元是标价估算，不是个人 plan 实际账单。

功能正确性检验事先设 −5pp 非劣容忍，测试臂合并差 −.02pp，单侧95%下界 −.12pp，旧票回归99.7–100%。这是该隐藏测试对应的非劣结果，不代表人类所有工程质量、跨运行时行为或没有新增成本。预注册规定套件因候选无法加载及 timeout 按失败计、no-report 重试仍无报告主分析缺测、敏感性当失败；实际一个数据库容器未启动的空报告是基础设施问题，作者重跑并保留说明，不能普遍把零测试退出算 infra 或通过。这与[配对指标缺测](../models-and-evals.md#paired-verdict-missing)的原则一致。

探索性质量审查192组候选配对、两模型共384判断；A/T 的192判断偏好 T 为61.2%，P/PT为49.5%；移除六个 A 可见违规的组后 A/T 偏好59%、p=.08。Claude judge 汇总偏好60.7%，Astra judge 50%，κ=.35。即使测试能降低明确边界违例，也不能证明主观维护性全面提高。

还有两项限制：研究方就是库维护者，Claude 参与设计与运行且是被测对象；预注册、公开运行资料及跨厂商评审减弱但不消除利益相关。研究针对干净或有资格验证的三 TS 项目、短任务链（每票独立新会话）和精确规则，两种 Agent 沙箱内 Immich 不能绑定本地 TCP，导致相关测试失败，CI/评价在沙箱外完成；这是研究实际条件，不是解除现有沙箱的依据。旧大仓、失效架构文档、长指令、运行时关系未充分测；不能直接套到任意项目或迁移为新的默认。

## 7. 真正应该怎么使用这份结论？

| 当前实际问题 | 最小足够的下一步 |
|---|---|
| 代码结构已经合理，但 Agent 跨模块时不知道约定 | 优先明确少量准确的方向、允许例外、共享代码放置与理由；确认宿主确实加载，不重复长架构文档 |
| 重要且明确的结构不变量反复被违反，或不能允许任何作者引入违例 | 用已有测试/lint 机械检查这条实际边界，错误指向违规位置和正确选择；用实际违规/合理通过的例子检验检测器，再决定范围 |
| 某项结构检查全绿仍有隐藏缺陷 | 看未表达的公开接口或运行时边界、实际消费者和已有行为；不能从更换目录或绿检查证明完整结构改善 |
| 规则与新设计冲突 | 核真正已批准的契约变化，合理更新相应规则；若只是宿主生成物污染，修测量输入并保留原观测 |

**文字写的是设计意图与真实约定，可执行检查负责已确定且可靠可测的约束。** 不因测试相对无规则有效，就强迫所有规则都变为 gate；也不因精确 prose 在这批短任务上有效就放弃已必要的稳定检查。适合借用的机制是前者让模型从开始就选正确方向，后者在实际违反时给即时、可操作证据。具体工作仍应以真实功能、用户交付和维护边界为验收。

知识入口：[规则应该落在什么层](../task-and-context.md#2-三类上下文分工原则配方机器约束) · [真实结构边界及规则变更](../maintenance.md#architecture-rule-boundary) · [四臂对照与增量效益](../models-and-evals.md#architecture-rule-factorial)。
