# 07 · 工作流方法论

## 30 秒：先解决哪一种不确定性

**给已有项目加功能：目标和约束清楚时，让 Agent 读现有入口、测试和真实消费者，直接实现并用项目自己的反馈验收。** 要不要补流程，取决于缺什么；文件数不是门槛。

| 现在缺什么 | 下一步 |
|---|---|
| 会改变实现的业务决定或兼容边界 | 先查现有依据，只问无法从项目确认的问题；需要交接时写成[窄规格](#3-大功能访谈式-spec-) |
| 能区分对错的检查 | 复用可靠用例；没有就[先复现，再加定向检查](#4-测试驱动tdd) |
| 必须实际看到才知道的布局、交互或效果 | 先做[可撤回的样品](#35-给完整任务让反馈决定下一步)，让使用者比较；没有判断标准时先补参照，不先接无关后端 |
| 多角色、合规或长期维护所需的共享契约 | 再用[完整规格框架](#5-spec-驱动开发sdd)，优先走已有项目的轻入口；准备并行多 Worktree 前，先确认单支任务耗时显著高于会话冷启动与并行 token 开销、且不触碰共享接口签名，确需并行时先签写边界契约（见 [08 何时可并行 vs 必串行](08-multi-agent.md#何时可并行-worktree-vs-何时必串行2026-12-写契约门槛)与[写契约三路合并门禁](../experiments/worktree-write-contract/check_worktree_contract.py)） |

**能直接改给编码 Agent 的短起点：**

```
在现有项目里实现 [功能]，用户可见结果是 [结果]。
先读 [入口/相似实现/测试/运行命令]，沿用现有模式；不要改 [不能动的目录、接口、数据或依赖]。
必须保留：[旧 API/CLI/schema/数据/交互/鉴权/性能/旧消费者]。
验收：运行 [命令] 并通过；再从 [真实入口或消费者] 走一遍 [场景]，把输出或截图给我。
只有答案会改变实现、且现有资料回答不了时才问我；其余自行决定并继续。
```

**模板写法与适用边界**：跨文件或需参考同类实现并保留旧兼容时，5 行起手式能明显压缩盲搜；若需求已精确到单文件函数与现成单测，直接给文件行号和测试命令即可，无需额外包裹真实入口试跑。`验收` 行只写测试命令与兼容红线，不要硬塞具体的测试实例化代码，避免诱导模型大面积改写既有测试。**依据**：2026-12-13 `Python-Markdown` 与 `bottle` 双仓隔离配对及盲评核查（他仓实做，前端／UI 场景待另核）。

[路线细节、退出信号与真实案例 → §2](#2-标准节奏探索--计划--实现--提交-)

<a id="当前最高水平与比较范围"></a>

## 公开实践与比较边界

**公开实践支持让强 Agent 完成整轮工作，再按缺失的依据补约束、样品或实际路径验证。** 6–10 月收录的参照包括 Addy Osmani／Anthropic 的 [Opus 5.5 实践（9-22）](https://claude.dev/blog/getting-the-most-out-of-opus-5-5/)、Cursor 的[探索委派删减（9-23）](https://cursor.com/blog/improved-token-efficiency)与 John Phamous／Vercel 的[产品设计方法（6-25）](https://vercel.com/blog/teaching-agents-product-design-at-vercel)。本仓选择这一层的条件做法；跨任务最佳流程仍未知。

| 同一个选择 | 领先路线与本仓取舍 | 独立来源的支持与反例 |
|---|---|---|
| 直接实现、窄规格，还是完整框架 | 默认原生 Agent＋项目反馈；缺会改变实现的决定、可执行检查或共享契约时加窄规格／定向测试，多文件／多消费者只是收益信号；多角色、合规或长期规格资产才用完整框架。文件数是收益信号，不是自动关卡 | [Claude Code 官方](https://code.claude.com/docs/en/best-practices)明确小改直接做、较大功能先访谈写自包含 Spec，并给可运行的检查；[Willison 的 Battle Drones（10-20）](https://simonwillison.net/2026/Oct/20/battledrones/)支持随未知切换；Spec Kit／Kiro／BMAD 的 brownfield／quick 入口说明框架不必全流程；Marmelab 文章中引用的 1300 行 Markdown 例子是成本反例（单一例子，见 §2） |
| 原生流程，还是整包 Skill／外层循环 | 先保原生自主性；具体漏项才加窄反馈，已有反馈足够便撤去额外层 | [Krupa 的同题比较（9-29）](https://bartlomiejkrupa.dev/articles/does-superpowers-beat-no-plugin/)把补丁正确性、回归测试与整包投入分开；小题结果不能决定所有长任务或窄 TDD Skill 的价值 |
| 有了设计配方／测试结果，能否接收 UI 二改 | 设计依据交代方向；新消费者和新状态另核关键交互，机械检查直接对应目标 | Equinor 的 [10月公开评审与修复](https://github.com/equinor/design-system/pull/5584#discussion_r4193983965)发现短对话框遗漏的长内容滚动关闭问题；旧短实例检查没有覆盖新消费者的关键手势 |
| 把纠正沉淀为全局流程，还是局部依据 | 业务决定放任务／规格，行为回归放测试，真正通用的方法才固化 | 同一 Equinor 评审要求测试对照 ADR 的目标阈值，而非重算实现公式；基础层合入与后续页面可用也分开接收 |

10 月厂商基准仅涉单团队、单模型、50 张工单且未独立复现。2026-12-12 本仓在 `xyflow@1bc405c` 与 `svelte@10fdca7` 上做过**短说明（甲）vs 附 07/08 选路摘要（乙）**隔离配对初测（见[提案说明](../experiments/long-horizon-feedback-pair/README.md)；原始试跑草稿本次阶段性收尾暂未纳入公开 PR）：初测中两仓均收敛为单主线，未推翻不因跨模块自动加码重流程的默认；完整配对复核、实扣费用、异构 CLI 与真机 IME 仍**未验证**。
**依据**：[工作流比较与 UI 二改记录](research/2026-10-12-baml-and-review.md#p69工作流整页比较与ui二改)；2026-12-12 复核。

**样品与完整可验收轮次都可自主实现、自验，人看结果再改目标。** [Battle Drones（10-20）](https://simonwillison.net/2026/Oct/20/battledrones/)的过夜玩法修改与作者试玩支持这一选择；反馈不足或连续改不对时，再收紧范围，而非强制每步审批。GIF 优化器的[原任务与固定实现](research/2026-10-12-baml-and-review.md#工作流首选契约与可观察偏好)则显示作者保留参数选择空间，却在实施中补了源码与静态部署约束；Anthropic 的原型建议也区分“看过能选”和“尚不会评价”。

**依据**： Battle Drones； GIF 优化器原任务与固定实现、Anthropic 原型建议。

## 1. 核心：验证闭环 ✅

✅ **优先复用能检出目标错误的检查；需要人判断的体验仍保留试用反馈。** 续接机制可以减少反复催促，但不能补出缺失的验收依据。

> “给 Claude 一个它能运行的检查：测试、构建、截图对比。这是‘你得盯着的会话’和‘你可以走开的会话’的区别。”——Claude Code 官方最佳实践

| 当前缺口 | 做法 |
|---|---|
| 已有可靠检查，只需执行 | 要求运行检查并展示结果，不另加循环；增量检查须保留原生失效判断，不能被外层旧结果短路，见 [15 §6](15-task-playbooks.md#6-补测试) |
| 有明确验收，但仍提前收尾 | 🧪 Claude Code `/goal <完成条件>`：由另一个模型判断会话中已展示的证据，决定续接；不会独立读文件或跑检查 |
| 程序化检查（有条件） | **命令型 Stop hook** 按运行时协议阻止正常收尾；需测试缺文件、超时和连续阻止上限，不代替最终验收或权限边界，见 [06](06-hooks-and-guardrails.md) |
| 现有检查漏掉关键行为或假设 | 再用能取得独立依据的验证子 Agent；只换上下文不等于新增证据，按 [09](09-review-and-quality.md#按风险选择评审层不默认逐层叠加) 选择 |

还要让 Agent **出示证据**（测试输出、跑过的命令和结果、截图），而不是只说“已完成”。

**检查命令已有、Agent 仍不能验证时，先修可运行和可观察的入口，不先加催促。** OpenAI 的[自用复盘（2026-02-11）](https://openai.com/index/harness-engineering/)让每个 worktree 可启动应用，并让 Agent 直接读取界面、日志与指标，这比只要求“给证据”多一层实际能力。默认先打通一条目标行为的启动→观察→检查路径：已有入口足够就复用；搭建负担超过当前问题时缩回最小复现，不照搬整套基础设施。人核检查是否对应真实需求，Agent 负责执行与解释失败。

**`/goal` 会增加评估模型调用及可能的后续工作，已有会话能完成时不必加。** 目标被清除也可能是模型判为不可能或遇到需处理的错误，应核对停止原因与真实结果。提示中的时间／轮数条款仍由模型判断，不是硬预算；需硬限额时用已有执行环境的相应控制。没有新反馈、只是在重复说明时，清除目标并处理缺口。

**来自一线的证据**：
- Anthropic 用 16 个 Agent 写 C 编译器，作者总结：“它会自主解决你给它的任何问题，所以**任务的验证器必须近乎完美**。”项目用 GCC 作为“已知正确”的对照，并把测试输出设计成适合模型阅读（简洁，并按 1–10% 确定性采样）。
- 长时任务 harness：作者报告分离生成与评价后发现了交互缺口，支持针对性补反馈；这是其特定任务的观察，不证明当前任务加一个评判者就有净收益，采用与撤回见 §7。

**依据**：[Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices)、[/goal](https://code.claude.com/docs/en/goal)、[Anthropic effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)、[C 编译器](https://www.anthropic.com/engineering/building-c-compiler)；[OpenAI 自用复盘（2026-02-11）](https://openai.com/index/harness-engineering/)；`/goal` 的成本与撤回；[/goal 现有核查](research/2026-10-12-long-task-evidence.md#2026-10-15按故障选择压缩清空与停止检查)。`/goal` 与 harness 案例不是独立验收或净收益证明。

<a id="2-标准节奏探索--计划--实现--提交-"></a>

## 2. 默认直接实现，按缺口加计划或规格 ✅

**已有项目加一个完整功能，默认是“原生 Agent + 项目自己的反馈”，不是先选一套流程。** “完整功能”指用户可感知、接通真实入口且须运行验收的功能；跨多文件、多层或旧消费者只提高写契约的收益，文件数本身不是路线开关。项目已有入口、约定、测试和真实消费者时，让 Agent 先读这些并在执行中规划；只有缺改变实现的决定、缺区分错误的检查，或缺共享契约／交接／审计依据时，才补窄规格、定向测试或完整规格框架。**默认路线胜在少一层产物、反馈直接来自项目；它输给规格路线的原因是上述依据缺失，而非功能大或文件多。**

| 路线 | 什么时候选 | 第一步 | 什么情况不值得加 |
|---|---|---|---|
| **原生 Agent＋项目反馈（默认）** | 目标清楚，一句话能描述 diff，现有代码、测试和运行入口能回答大部分问题；改动落在已有模式上；跨多个文件／层／消费者但行为清楚且测试已覆盖；一个上下文能完成，或只需短交接 | 交底目标、入口、必须保留的行为和验收命令；让 Agent 先跑现有检查／启动应用，再实现并出示证据 | 缺的是产品决定、权限或真实消费者反馈；加流程不能补这些 |
| **窄规格／测试辅助** | 行为不能从代码推断，但一页以内能写清；需要交接、共享契约、审计依据或保持已有规格／组件消费者的当前约定；已知正确行为但缺能区分错误的检查（补定向测试，不必写规格） | 只写会改变实现的约束、必须保留的旧行为、一两个验收例或命令；已有 OpenSpec 等增量工具就写 delta，不重抄全量；缺检查时先红后绿 | 只是把实现步骤抄成文档；行为清楚且现有测试已覆盖；写规格比实现还费时 |
| **完整规格框架** | 缺共享契约、审计产物或长期维护依据：多人多角色、合规／审计、长期维护的规格要作为资产、多个并行 Agent 需要共享可审计的契约与产物，或组织已有流程；大型陌生子系统、需要从零建立规格的新模块 | 先按框架自己的 existing-project／brownfield 指南做一个有界变更；有 constitution／项目原则文件时只写已成立的事实；优先用 quick spec、bug entry 或 fast path，不默认全流程 | 小修、重构、写测试，或已有任务和测试足以表达时；为“大功能”自动上全套 |

窄规格的访谈写法见 [§3](#3-大功能访谈式-spec-)，前置设计与垂直切片见 [§3.4](#34-大功能的前置设计与垂直切片-)，完整工具对照见 [§5](#5-spec-驱动开发sdd)；TDD 的具体判断见 §4。

**优先复用现成的轻入口。** Claude Code 官方强调给 Agent 可运行的检查，小改直接做；较大功能可先访谈并写自包含 Spec。Anthropic 的长时 harness 从已有进度和端到端反馈接续工作；Spec Kit、Kiro、OpenSpec 和 BMAD 也有 existing-project、Quick Spec、增量 change 或直接 build 的入口，不必为使用框架而走全流程。**规格成本超过它补上的缺口，就收窄或撤回。** Marmelab 文章中引用的 Spec Kit 日期显示例子据称生成 8 个文件、约 1300 行 Markdown；Uvik 厂商自报只能作弱条件信号，不据其排名选择框架，也不据此声称本仓任务获得净收益。

**退出与加码看这些信号：**

| 信号 | 动作 |
|---|---|
| 规格文档比代码膨胀快、评审要看两遍、规格过期或被忽略 | 收窄或撤回规格，回到原生＋项目反馈 |
| 反复失败且没有新反馈，或缺权限、产品决定 | 先补缺失依据；权限未获准时停依赖动作，不换路绕过，也不加更多流程 |
| 高风险、明确漏审或跨路径契约变化 | 加一次独立审查；已有可信审查可复用，不例行叠加 |

**开工前要交底的内容：**

| 开工前要交底 | 具体内容 | 缺了怎么办 |
|---|---|---|
| 目标与用户结果 | 用户能看到什么变化，什么算完成 | 先问或做可撤回样品；不要猜业务规则 |
| 入口与相似实现 | 相关目录、命令、已有模式、运行方式 | Agent 先探索；范围过大时用子 Agent |
| 必须保留的行为 | 旧 API／CLI／schema／数据／交互／鉴权／性能／旧消费者 | 从测试、文档和调用方找；找不到就写成短契约 |
| 验收路径 | 测试、构建、启动应用、真实消费者 | 先补最小可运行入口；不能验证就明说 |
| 边界 | 不能改的目录、接口、数据、依赖 | 用权限或沙箱执行，不靠提示词保证 |

已有资料能回答的先让 Agent 自己查，不要求用户重述；只有答案会改变实现的才问。

**默认动作按缺口取，不是四道关卡。** 需要先审方案时，用下面的官方四步；目标、兼容要求和授权清楚时，Agent 可在执行中规划并连续完成，多文件本身不要求 Plan 或人工批准：

1. **探索**（Claude Code Plan 模式）：“阅读 src/auth，理解 session 和登录是怎么处理的。”
2. **计划**：“我要加 Google OAuth，需要改哪些文件？写个计划。”可以按 `Ctrl+G` 在编辑器里直接改计划。
3. **实现**：退出 Plan 模式，“按计划实现，给回调写测试，跑测试并修复失败”。
4. **提交**：让它写提交信息并开 PR。

Plan 是规划工作流，需真正只读时另设工具与执行环境限制，见 [06 权限模式](06-hooks-and-guardrails.md#3-权限模式)。

**把必须保留的行为变成可检查的东西，并让实际消费者反馈改变实现。** 已有测试、契约测试、快照、CLI 回执或真实消费者都能承担；没有时先补最小入口，不先加流程。

**按改动范围选最小充分检查，别把某一层当成全部验收。** 单测、类型检查、静态组件渲染只覆盖各自那层：CLI 要真跑命令，服务要发真实请求，组件要在实际加载路径里渲染，交互和视觉要在浏览器里操作；静态组件执行不是浏览器验收，Agent 写过代码也不是增益证据。目标行为已有用例就定向跑，不默认全量；只有共享契约、数据迁移或跨消费者变化才扩大。

反馈失败时改实现或改错误的需求／检查，不重复同一提示；旧契约冲突时先更新短规格或计划，再改代码。

向外部上游贡献时，先按[已验补丁到上游入口](15-task-playbooks.md#已验补丁怎样交给上游)选择讨论、提案或实现 PR。

**一次自然的下一次变化。** 功能会继续维护时，从真实待办或消费者需求里取一个会触及旧边界的变化（阈值、新状态、新消费者、旧数据），保留旧要求并回归受影响路径；功能不会继续演进就不做第二次修改，不为验证流程制造缺陷。本仓 MDX 采用就是这样：原生 Agent 完成限定扩展，第二次只改运费阈值，旧送达要求和组件依赖保留，两轮都由真实 OpenSpec CLI 与 MDX／React 消费者接收；模型身份未知，静态渲染不等于浏览器交互，也没有测得净速度或质量收益。详见[采用记录](../experiments/openspec-mdx-adoption.md)。

**已有项目加阅读功能：先保护原文和真实渲染链，不重写数据。** 本仓让 Claude Code＋DeepSeek 为 Memos 的真实“隐藏已完成清单”需求实现默认关闭的本机阅读偏好：保留未完成子项的父级上下文，编辑与分享图片仍用完整原文，不新增服务端字段。实际编辑器同时存在结构化列表和 raw Markdown 列表；只在一层过滤会漏项，独立审查据真实组件失败补齐两条展示路径，而不是替换整个编辑器或改写 Markdown。可应用补丁、固定版本与运行入口见[采用记录](../experiments/memos-reading-adoption.md)。

Node24 下首版通过全量测试；焦点续改后复验受影响组件及类型／lint／构建。真实匿名页面已接收两条渲染路径的过滤与父上下文、开关键盘操作、刷新及前进／后退偏好，实际分享 PNG 仍含完整原文；网络与 SQLite 核对未见 memo 内容写入。此前键盘反馈的焦点丢失用真实组件中聚焦后触发 `detail:0 click`，模拟键盘激活路径核对两版，只在已交补丁上复现，分出这是新增刷新退化；读勾选与视图重绘源码后，按稳定 block id 只恢复仍显示任务的焦点，未另建焦点框架。

可复制的接手起点是“固定产物→同输入区分既有行为与新增退化→只读窄源码→单一最小二改→失败→通过证据交回”；余下重点是 owner 登录／编辑、任务勾选写入后的焦点及 signed 分享路径；DOM 边界仍待维护者方向。匿名接收的[运行入口与范围](collaboration/local-jobs/A-MEMOS-BUILT-SMOKE-001.md#已完成范围)可直接复用，仅覆盖匿名只读范围。

**依据**： [Memos原始需求](https://github.com/usememos/memos/issues/6476)、固定上游与本仓实际模型实施／组件检查、同组件键盘激活路径模拟回归定位与修复； 采用选择。实际模型响应为 `deepseek-flash`，未进行正式方法对照；核实2026-10-25。

| 可并行 | 必须串行 |
|---|---|
| 读代码、查资料；文件不重叠的独立模块；消费者夹具与文档；互不依赖的候选样品 | 共享接口、数据模型、迁移顺序、权限边界；契约变更后的下游更新；最终集成与真实消费者验收 |

Worktree 和并行会话只隔离写入，不自动提供独立证据；主 Agent 要逐个检查子 Agent 交回的证据，再验证整合结果。

**✅ 计划开始反复构建整套实现、再转抄代码时，先改计划产物，不先加评审或继续细拆。** 让 Agent 留下文件、接口、规格值、测试名与断言代码和验证命令；实现者能自行决定的函数体不逐段复制，尚未确定的算法与确需探明的 API 仍可调查。人检查缩减后是否仍能明确实施与验收，以计划相对规格的膨胀和重复代码为信号，不设统一行数上限。Superpowers 的实际修订支持这一窄选择，见[计划产物核查](research/2026-10-12-community-source-records.md#计划变成实现先改变产物)。

**同会话内不抄代码、不设审批停顿的 8–10 行契约型短计划（只列文件、接口、不变量与验证命令）不构成额外仪式税，反而能收束盲目读文件与试探命令（省约 `20%–30%` token）；真正拖慢交付的是跨多文件规格膨胀与在计划里逐段抄代码**（双仓对照与未验证边界见[任务剧本与计划/测试选路双仓实测汇总](research/2026-12-13-playbooks-and-planning-paired-trials.md)，他仓采用 0）。

**模式名不构成通用安全边界**：CodeBuddy CLI 官方契约中，`plan` 期间普通文件编辑与命令仍委托进入前的权限模式，另受规则与目标保护约束；不能照搬上例认定只读，更不等于沙箱。客户端范围见[入口核查](research/2026-10-12-community-source-records.md#codebuddy入口与计划权限)，环境隔离原则见[10 §3](10-security.md#3-防护原则)。

**依据**：
- 官方与框架：[Claude Code best practices](https://code.claude.com/docs/en/best-practices)、[Anthropic harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)、[Spec Kit](https://github.github.com/spec-kit/guides/existing-projects.html)、[Kiro Quick Spec](https://kiro.dev/docs/specs/quick-spec/)、[OpenSpec](https://github.com/Fission-AI/OpenSpec/blob/main/docs/workflows.md)、[BMAD](https://github.com/bmad-code-org/BMAD-METHOD)；
- 反例与实测：[Marmelab](https://marmelab.com/blog/2025/11/12/spec-driven-development-waterfall-strikes-back.html)（非实跑）；[Uvik 基准](https://uvik.net/blog/spec-driven-development-benchmark/)（单模型 50 单 Python、缺 CSV，更新早于所称运行日，2026-10-22 未据其调级）；本仓计划核查（2026-10-21）及双仓对照（2026-12-13，他仓采用 0）；核实 2026-12-13。

<a id="3-大功能访谈式-spec-"></a>

## 3. 关键决定未定：访谈式 Spec ✅

**只有尚有会改变实现的关键取舍、且现有资料答不了时，才用访谈式 Spec；“大功能”三个字不自动触发。** §2 已给出何时选窄规格，这里展开写法：只补不可从现有资料取得的决定，视觉偏好先用样品澄清，再写已确认约束。

```
我想做 [简述]。用 AskUserQuestion 工具详细采访我。
优先问答案会改变行为、接口或交付方式的问题；已有资料能回答的先自行查。
把确认的约束、未决事项和验收方式写进短 SPEC.md；不要替我猜定尚需看样品的偏好。
```
需求明确后可直接继续实现；探索历史已成为负担或需要交接时，再开新会话并带上必要依据，不强制清空仍有用的上下文。好的 Spec 是自包含的：写明涉及的文件和接口，**写明不做什么**，最后有一个端到端的验证步骤。

**grill-with-docs 的词汇表与 ADR 不等于完整交接。** 固定上游只记录术语与同时满足条件的重要取舍，其余决定仍可能留在会话；使用它的后续规格流程时应保留原会话，并逐项核对规格是否保住约束。中文接手者另报告，生成 ADR 曾将建议、暂定与定案写成同样确定的结论，但未提供可复现产物或版本，不能归因为普遍缺陷。

交接前沿原需求保留影响实现的原因，说明哪些已确认须保持、哪些暂定可改、哪些尚未决定；已有短规格足够就不加流程。上游 ADR 本就要求背景和原因，状态只是可选，因此不能宣称工具故意丢背景；上述接收做法是工程判断，未测当前模型收益。

**连续升级先写预期行为与必须保留的约束，不默认写完整解法。** SWE-Chain 的同模型、同升级链对照支持先补这一层信息，更细规格并非始终更好。Agent 负责沿代码找歧义，人用真实需求和现有契约确认约束；只有具体歧义仍阻碍实现时再补 API 细节或验收例，无依据或过时的约束应撤回。这是参考差分辅助生成规格的单链证据，不是现实提示收益保证。

**依据**： 本节写法与需求明确后继续实现； 自包含 Spec 的端到端验证；(research/2026-10-22-frontier-trials.md#grill-with-docs选择性记录不是完整交接)，2026-10-23] grill-with-docs； 交接保留原因与暂定项； [同链证据与取舍](research/2026-10-13-slopcodebench.md#p44连续升级先补行为约束不自动补整套解法2026-10-21)。

## 3.4 大功能的前置设计与垂直切片 ✅

**只补尚未对齐的环节，不因“大任务”自动走完四环节。** 前置设计与垂直切片和访谈式 Spec 互补，下表来自 HumanLayer《Why Software Factories Fail》：

| 环节 | 对齐什么 | 形式 |
|---|---|---|
| 产品评审 | 解决什么问题、怎么算成功（最好是用户结果或可观测指标） | 短文档 + **粗糙的 HTML 原型**（“一个原型能结束三段文字吵不完的争论”） |
| 系统架构 | 服务、接口、数据如何交互 | 时序图、接口形状、表结构 |
| **程序设计** | 代码的形状：类型、函数签名、文件布局、调用栈 | **伪代码调用树**（可以用 diff 语法标出新增和删除）、文件树 diff |
| **垂直切片** | 实现顺序 | 每片都是能实际运行的端到端路径，做完马上评审 |

- 作者观察到按数据库、服务、API、前端顺序实施会推迟可运行反馈。若当前计划存在这个问题，可改成能尽早试用的切片，例如先定接口并返回假数据，再接前端、服务与持久化；底层迁移或接口约束可能要求不同顺序，不据单一作者经验称所有模型“天然偏好”某种计划。
- 作者建议每次评审 100–200 行；本仓库将其作为保持 diff 可评审的参考，按行为、接口和风险确定检查点，不作为必须等待人工批准的固定行数门槛。
- **按未决问题选环节**：作者按任务大小选择流程是其场景经验，不作为本仓通用门槛；已有产品目标或接口依据就复用，只补会改变实现的缺口，不因“大任务”自动走完四环节。
- 作者总结“30 分钟的计划能省几个小时的评审”，但已读材料没有可复算的时间对照，不能承诺稳定快 2–3 倍；配套 80/20 曲线也是假设示例。是否加前置研究，应看它能否解决会改变实现或验收的未知，而非先规定规划时长。

**🧪 选长期底座或准备扩大内容生产时，让同一切片经历一次真正的第二次需求修改。** 选择会触及原有边界的变化，如给异步任务加取消／重试、改变持久化字段后读取旧数据，或替换资源后保留原消费者；先写清哪些旧行为与身份必须保持，再用新旧数据和引用回归，记录返工、主动工时及重生成成本。游戏线的资产替换核查与玩法生命周期分析说明首次导入／运行成功仍不足以覆盖这些边界；沿用现有任务与测试，不给每个小修另造验收流程。

**依据**： HumanLayer《Why Software Factories Fail》； 实施顺序观察； 100–200 行评审参考； 按未决问题选环节； [BAML 对照与原文审查](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)； [资产替换核查](research/2026-10-14-game-wp9-engine-handoff.md#5-采用改造不用与最小验收)、[玩法生命周期分析](research/2026-10-14-game-wp11-gameplay-architecture.md#9-ai-第二次修改交付契约切片不强制再搭一层工具)。

### 流程也需要删减

强 Agent 已稳定完成规划、实现和验证时，小任务不必再套完整规格、逐任务子 Agent 和多轮评审。出现具体能力缺口或有依据的质量目标时，按 [05](05-skills-and-plugins.md) 补最小必要资料或方法；目标清楚时保持自主推进。删流程要保留目标反馈：已知用户反例须改变下一动作，局部测试通过不能替代全部范围；“知道尚未完成却停工”的反例与源码核对见 [续接研究](research/2026-10-10-codex-continuity.md)。对 Superpowers、组合式 Skills 与轻量结对的实际比较见 [24 社区工作流](24-community-workflows.md)。

<a id="35-fable-级模型时代的提示与收尾-"></a>

## 3.5 给完整任务，让反馈决定下一步

**目标清楚就交完整任务，不逐步遥控。** 用 [页首的起手提示](#30-秒先解决哪一种不确定性)交代目标、会改变实现的事实和可验收交付。已有测试能覆盖就复用，缺能区分对错的检查才补；运行反馈来自相关命令或真正的用户入口，不以截图张数或绿色构建代替结果。

必要权限缺失、关键决定无依据或有不可逆操作时，停相应动作，其他可独立推进的工作继续。交付先说阻塞，再交改动、实际证据和未验项，不强制三段标题；任务专有这次写在任务里，确需跨会话再用[现有接续记录](decisions/context-management.md#跨压缩或新会话保留下一步需要的事实)。

短说明与当前起手提示哪套在同题更好，仍待[有效对照](../experiments/strong-short-task-20261117/README.md)。不要用模型代际或一次 demo 宣布胜负。

## 4. 测试驱动（TDD）🧪

- **先定预期，再补只覆盖未覆盖行为的测试。** 从原需求、已确认复现或独立计算确定预期；已有测试能检出目标缺陷就复用，只为未覆盖行为补测试，再确认因目标缺陷失败、修复后通过，见 [22 的强验证](22-agent-evaluation.md#修-bug-的强验证)。
- 不为变绿削弱断言或删除用例；生成测试失败时先核对实现与预期，有独立依据证明预期错误时可以修正测试。
- 可选形式：一个会话写测试，另一个会话实现；分开上下文不自动获得独立预期，只有能补现有检查的缺口且值得交接成本时再用，见 [09 的按风险选择](09-review-and-quality.md#按风险选择评审层不默认逐层叠加)。
- 不默认增加强制工具；确有可机械检查的流程缺口时，按 [06 的条件与失败边界](06-hooks-and-guardrails.md#高价值的-hook-场景) 选用，不能把 TDD Skill 或编辑 Hook 当完整执行保障。
- **适用边界**：修未知缺陷时“先复现再修”可避免照错误实现补 mock 测试——例如在 `bottlepy/bottle@4bf4816` 跨函数 Range 缺陷中可减少无效返工并保留真实 `ResourceWarning` 回归；但对已有绿灯基线的**纯行为保持重构**（如 `oil-ui@6abfc51` 提取私有辅助函数），强求先造红灯反而增加耗时与私有符号耦合，应直接走绿灯特征测试重构。双仓对照数据与未验证边界见[先测试决策页](decisions/planning-and-tests.md#先测试正确行为已知才把它锁成断言)。

## 5. Spec 驱动开发（SDD）

**完整框架只在缺共享契约、审计产物或长期维护依据时选；这里保留工具对照、历史成本和采用边界。** §2 已给出选择条件。

| 工具 | 风格 | 评级 |
|---|---|---|
| [GitHub Spec Kit](https://github.com/github/spec-kit) | 功能流程含 Constitution → Specify → Clarify → Plan → Tasks → Implement → Converge；另有 existing-project 指南与 bug／想法独立入口 | 🧪 按未决约束与维护需要试用 |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | 用 delta 更新当前规格；Agent 的 `/opsx:archive` 与原生 `openspec archive` 是不同入口，见下节 | 🧪 |
| [Kiro](https://kiro.dev) | 原生需求／设计／任务与显式修订；[Quick Spec](https://kiro.dev/docs/specs/quick-spec/) 可无审批门生成三件套，见[采用边界](research/2026-10-12-community-source-records.md#kiro规格修订能力与采用边界) | 🧪 按审阅与维护需要试用 |
| [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) | 模拟敏捷团队的多个角色，产出物很多；小改也可直接 build，v7 仍为预览 | 👀 |

**历史批评（社区：Birgitta Böckeler、François Zaninotto 与 HN 讨论）**

下面是历史使用体验，不代表当前版本只有完整 SDD 一条路径；Spec Kit 的 2026-10-10 源码已提供独立 bug 流程；版本与原帖核对见本节依据。
- Marmelab 文章中引用的 Spec Kit 日期显示例子据称生成了 8 个文件、约 **1300 行 Markdown**；审阅大量生成的 Markdown 可能比审代码还累；
- Böckeler 在 2025-09 用 Kiro 修一个小 bug，却得到四个 user stories、十六条验收标准，认为过重；这支持按任务收窄规格，不证明当前没有修订通路；
- 有人报告写规格占了项目一半的时间；用完整 SDD 修 bug 显然是大材小用。
- 支持者的反驳：瀑布模型的问题在于反馈周期长达数月，而 SDD 的周期是几分钟。

**本仓库的判断**：选择条件见 §2；这里只补采用边界。规格的价值是固定容易猜错或丢失的约束，不是先写齐文档。已有任务与测试足以表达时直接做；只有跨步骤决策需要保存时才选轻量 Spec 或增量工具。实现发现约束冲突时更新规格，不能为服从旧计划继续做错。Kiro 的显式修订与任务同步仍需人确认新约束、核对受影响任务与实现；不把同步或任务勾选当验收通过。额外文档没有补上真实缺口，就收窄或撤回规格流程。上面的历史成本反例仍成立。

**依据**： Birgitta Böckeler、François Zaninotto 与 HN 讨论；Spec Kit 2026-10-10 源码，见 [21 的版本与原帖](21-agent-patterns.md)； 本仓库判断； [原文与修订边界](research/2026-10-12-community-source-records.md#kiro规格修订能力与采用边界)、[契约与可观察偏好](research/2026-10-12-baml-and-review.md#工作流首选契约与可观察偏好)。

### OpenSpec：让下一位接手当前约定，而不只是旧计划

**🧪 下一位先读当前规格，再读本次差量；归档成功不等于规格已同步。** 已有工作项和测试足够表达契约时沿用原位置。使用 OpenSpec 时按这条路接收：

1. **归档前确认实际 delta。** 用 `openspec status --change <change> --json` 找 artifact 和输出，`openspec instructions apply --change <change>` 看剩余任务；`status.isComplete` 只说明规划材料就绪。核实现和测试；`MODIFIED` 保留仍有效的旧场景，也要读内容，不能只比标题。
2. **Skill 查不到明明存在的 delta，就在副本验证原生 CLI。** 读当前规格和真实 delta，再跑 `openspec validate <change>`、`openspec archive <change>`，保留交互检查。不为迎合生成 Skill 改 artifact ID，不用 `--skip-specs` 留下旧规格；`--yes` 可跳过未完成任务确认。
3. **归档后拿文件和实际消费者作证。** 核新旧要求都在当前规格、归档原件完整、`openspec list --json` 不再列该 change，另验受影响的实现入口。

1.16.0 的公开夹具有自定义 `delta-specs`、标准 `specs/` 路径及单个 `ADDED`。相同输入下旧生成 Skill 安全停住；原生 CLI 增加一条，旧规格、五份归档文件均保留，规格验证 1/1、active 空。2026-11-21 又用正式 npm 版 1.16.0 复跑原生路线（隔离一次性夹具用了 `--yes`），结果相同；不代表复杂 `MODIFIED` 或新版生成 Skill。详见[实跑命令与文件验收](../experiments/openspec-apply-warning/README.md#可复用的窄接收步骤)、[旧场景遗漏反例与团队采用边界](research/2026-10-22-frontier-trials.md#openspec规格接力与协作落点)及[官方两条入口](https://github.com/Fission-AI/OpenSpec/blob/main/docs/workflows.md#workflow-at-a-glance)。

### 从规格到实际消费者：原生 Agent 完成一次扩展及二改

**已有组件化规格消费者时，可以让同一份规格直接成为可运行资产；只有文字约定则保留原生 Markdown。** 本仓以 [OpenSpec 使用者的真实需求 #2115](https://github.com/Fission-AI/OpenSpec/issues/2115)为起点，由当前原生编码 Agent 实现限定的 MDX 扩展：配置、发现、指令、验证、归档使用同一文件，模块与需求内 JSX 保留。

本轮组合不是再加一套流程：先查现成 spec-as-source，已有 Gherkin 实现就不重造；再复用 OpenSpec 的 delta 语法和官方 MDX AST，按独立文件拆实现，把验收交给实际 MDX／React 消费者。首次加入两项运费要求，二改只调整一项阈值；两轮归档后的规格都真正编译、加载和渲染，未改要求和组件依赖保留。独审再检查接手者路径，而非只看新入口是否通过。

**可借用的方法：先确定最终谁消费什么，再让 Agent 连续完成实现和下一次修改。** 普通功能仍原生直做；跨路径能力扩展可把共享契约与运行路径分开实施，并让独立消费者按原需求接收。这里得到的是一份可重放的工具扩展，不是“多 Agent 比单 Agent 更快”的对照结果。

🧪 有既存 MDX 用途、愿意维护补丁时再采用；普通用户不为此迁移。该补丁未获上游接收，只覆盖 MDX＋现有标记，不完成任意格式支持；实际接收覆盖模块执行与静态组件渲染，浏览器交互和视觉品质另验。

**依据**：(../experiments/openspec-mdx-adoption.md)]； 未获上游接收与浏览器交互未验。

### 已有界面能跑，但还不像可交付的产品

**🧪 先补能直接使用的设计参照，再用原生Agent改一轮。** 仓内修改优先给共享组件的导入／用法和已交付实例，不只描述外观让它重造；仓外独立产物确实无法用原组件时，再给短设计方向和可用的基础样式。目标使用者、当前差距与必须保留的行为仍要明确，不默认加完整评审循环。

**重复纠正落到能稳定执行它的位置。** 组件／CSS承担可复用机制，已有检查承担机械规则，产品判断留在短指导；单个模型一次失误不立即变成全局禁令。改共享指导后复核受影响的旧产物类型，某页变好而别类退步，就缩窄或撤回该规则。Anthropic九月配方仍按需参考，不把反模板偏好变成永久禁用清单。

人先核方向和关键操作；行为证据不足再补独立实际路径检查，方向还不清就先比样品。评分上涨但任务更难完成、后续维护更重，就撤回该轮；中间版可能比末版好。现有四条路线的当前同预算最优未知。

**✅ 二改新增消费者或状态时，沿新路径补检查，不重套整套设计流程。** 例如旧对话框很短，新页面加入长内容：让 Agent 验证滚动、拖选、关闭及旧实例行为，人核目标操作是否顺畅。Equinor 的共享 Dialog 在长内容状态把滚动条命中误判成背景点击；修复是把滚动移入内容容器，而非再换一份设计提示。

**基础层合入不等于完整功能交付。** 同链基础 PR 已接收，Theme Builder 及其他页面仍未合入；Agent 应分别报告基础修复、行为检查和剩余交付。若关键手势还没有实际回执，就保留该项待验，而不是靠测试总数放行。此链只有参与者运行自报及本仓源码核对，新增 jsdom 结构断言不证明真实滚动手势已回归通过。

**依据**：[一手：Vercel／独立Atlassian采用与反例；研究，见[环境分流](research/2026-10-12-baml-and-review.md#p81设计参照按实现是否可用分流)]；(research/2026-10-12-baml-and-review.md#p45功能能跑以后先改善哪种质量)]； 四条路线与撤回； Equinor [具体评论](https://github.com/equinor/design-system/pull/5584#discussion_r4193983965)与[固定修补](https://github.com/equinor/design-system/commit/aad58d728969600be0f01f659cb40752668f79e9)；以及 基础层合入与 jsdom 断言边界。

## 6. Ralph 循环 🧪

✅ **普通会话能连续实现并验证，就不加外层循环。** 🧪 已有明确目标与授权，仍反复在可继续的工作前收尾时，才试受限续接；若缺的是检查覆盖、需求决定或工具权限，重复原提示不能补上它们。先区分两种常被混称为 Ralph 的实现：

- **同一会话续接**：官方 Ralph Loop 插件用 Stop hook 重送提示，不等于清空上下文或启动新进程
- **新进程循环**：社区 shell 方案每轮重新启动 CLI，靠文件承接状态；只有已观察到上下文／恢复问题，且必要信息能可靠交接时才考虑

官方固定实现的 `completion-promise` 比较模型文字，不运行项目验收；上限退出也不是完成。只在保留真实验证结果、预算上限与可用取消路径的条件下试用。连续重复同一失败、缺少新反馈，或已需要人决定时应退出循环并处理原因；外部操作结果不明时按 [20](20-codex-long-horizon.md#9-超时后动作究竟发生了吗) 先对账，不能自动重放。

两位开发者的案例验证了 fresh-process 可用，官方终止回归测试仅检查控制逻辑；版本、具体任务与反例见本节依据。

**依据**：两种循环的区分与采用；Ralph Loop 的 `completion-promise` 与退出条件；两位开发者案例与官方终止回归测试，见[循环采用核查](research/2026-10-12-long-task-evidence.md#循环采用核查续接重置与新增反馈)。

## 7. 长时 harness：保留解决当前缺口的部分 🧪

✅ **按失效原因补机制，不照搬历史架构。** 跨会话丢状态时补可核对的交接；生成结果漏掉可观察行为时补针对性测试或独立评价；已有检查足够时继续用普通会话。评审放在哪里由风险与中间契约决定，不默认每功能一轮，也不默认全部拖到最后。

Anthropic 的两篇历史工程报告应连着读：2025-11 的方案逐功能执行并交接；2026-03 的作者已在 Opus 4.5 上撤去上下文重置、改用自动压缩，又在 4.6 上移除 sprint，转为整轮构建后的评价。不能再由早期 Sonnet 4.5 的问题推出“长任务重置总比压缩好”。保留评价的具体理由是它仍发现 DAW 的拖动、录音等核心交互缺口，而不是运行时间更长或功能更多。

**撤回方式**：模型或任务变化后，一次移除一个可选环节，看原缺陷是否回来、是否仍产生有用的新反馈，再决定保留；目标质量提高但投入也增加时，明确这一取舍。

**依据**： 按失效原因补机制； Anthropic 2025-11 与 2026-03 两篇历史工程报告； 撤回方式与范围限制，见[完整范围与不同作者案例](research/2026-10-12-long-task-evidence.md#循环采用核查续接重置与新增反馈)。

### 公网服务交付：验实际开放范围，不只验登录配置

**✅ Agent新增或修改公网服务时，先核实际部署目标，再按批准的公开范围接收；仓库测试与登录配置通过还不够。** 有现成平台检查就复用，不默认自建扫描器。这里只讨论已授权目标上的验收。

| 当前证据 | 允许的决定 | 后续修改如何保留 |
|---|---|---|
| 部署清单与实际入口一致，访问控制按预期阻止未授权访问 | 可按原受限范围接收，不外推所有路径和数据安全 | 改入口、代理或鉴权后重验受影响路径，不只重跑仓库单测 |
| 匿名可读，且对象、路径与数据范围均已获准公开 | 按明确公开范围接收；公开不是漏检，也不是免检 | 公开例外变化时重新核实际行为，移除过时例外 |
| 未获准的内容可被匿名取得，或访问范围超出预期 | 暂停该开放路径，收窄到批准范围；独立开发检查可继续 | 先修边界再接收，不靠更换状态标签放行 |
| 超时、错误响应、未知路径或目标覆盖不全 | 标未判定，补缺少的观察；不能按“未发现暴露”放行 | 保留待核对象与原因；403／404不能脱离实际入口语义判安全 |

**第二次修改同时复验保护与正常使用。** 固定一个需登录的数据服务，随后新增公开路径或更换部署入口：Agent对账实际目标、受影响访问方式及判据变化；人确认哪些数据可以公开。修改判定规则时复用有已知结果的案例，并比较旧结果为何改变，不以未判定比例下降当安全率提高。

若公网应用仍能接触不应公开的数据，先按[10的隔离边界](10-security.md#公网产物把数据边界留在查询过滤之外)收窄其能力，而非持续堆叠默认过滤。这里没有部署、探测第三方目标或自动修改云权限的授权，也没有本仓实测收益。

**依据**： [部署事实与匿名访问](research/2026-10-12-development-conditions.md#公网交付部署事实匿名访问与数据隔离)； 第二次修改复验； 能力收窄与授权范围。

### 端到端闭环图谱与隔离 Worktree 垂直切片验证脚本

**把「先解决哪种不确定性 → 隔离改动 → 已知坏版校准 → 验收收据」落成固定脚本，能把人为遗忘率压到最低。** 下图汇总本章从任务接收到沉淀复利的最小分流路径：

```mermaid
flowchart TD
    A["收到需求或缺陷"] --> B{"关键业务/接口契约清晰吗?"}
    B -- "否: 契约有歧义" --> C["访谈式短 Spec: 只问改变架构的 1-3 个问题"]
    B -- "是: 目标可观察" --> D{"当前有能击穿缺陷的确定性检查吗?"}
    C --> D
    D -- "否: 检查过弱或缺失" --> E["先在未修基线写失败断言 (确认必红)"]
    D -- "是: 已有可靠门禁" --> F["独立 Worktree 最小实现与自验"]
    E --> F
    F --> G{"同版本全量门禁 + 真实体验通过?"}
    G -- "未过且同错 >= 2 次" --> H["停止盲改: 核对诊断阶段或重置污染上下文"]
    H --> F
    G -- "通过" --> I["审查测试 Diff -> 原子提交 -> 按需沉淀窄规则/Hook"]
```

当你在既有生产仓库上让 Agent 跑一轮较大重构或二改切片时，建议在独立 `git worktree` 中执行并产出绑定 Git Tree 的验证收据，主工作区始终保持干净可随时切换（注意不要硬编码 `main` 或使用相对当前目录的 `../.worktrees`——子目录运行会把 `.worktrees/` 建进仓库内部，无 `main` 分支会退 `128`，未提交改动在 `main...HEAD` 中也不可见）：

```bash
#!/usr/bin/env bash
# scripts/run_isolated_slice.sh — 隔离工作树切片执行、控制面防篡改与绑定 Git Tree 收据闭环
set -euo pipefail

SLICE_NAME="${1:?用法: ./scripts/run_isolated_slice.sh <slice-name> <test-cmd>}"
TEST_CMD="${2:?请传入确定性验收命令，如 'pytest -q'}"

# 1. 校验切片名与可选步数计数，禁止路径穿越、非法分支名或负数/非整数 SLICE_STEPS_USED
if [[ ! "${SLICE_NAME}" =~ ^[A-Za-z0-9._-]+$ ]] || [[ "${SLICE_NAME}" == *..* ]]; then
  echo "拒绝：非法切片名 '${SLICE_NAME}'（仅允许字母、数字、._- 且不含 ..）。" >&2
  exit 2
fi
if [ -n "${SLICE_STEPS_USED:-}" ] && [[ ! "${SLICE_STEPS_USED}" =~ ^[0-9]+$ ]]; then
  echo "拒绝：非法 SLICE_STEPS_USED='${SLICE_STEPS_USED}'（须为非负整数）。" >&2
  exit 2
fi
BRANCH="slice/${SLICE_NAME}"
git check-ref-format --branch "${BRANCH}" >/dev/null 2>&1 || {
  echo "拒绝：无法构造合法分支名 '${BRANCH}'。" >&2; exit 2
}

to_host_path() {
  command -v cygpath >/dev/null 2>&1 && cygpath -m "$1" || printf '%s' "$1"
}

to_unix_path() {
  command -v cygpath >/dev/null 2>&1 && cygpath -u "$1" || printf '%s' "$1"
}

PY_BIN=""
for cand in python3 python; do
  if command -v "${cand}" >/dev/null 2>&1 && "${cand}" -c "import sys" >/dev/null 2>&1; then
    PY_BIN="${cand}"
    break
  fi
done
[ -n "${PY_BIN}" ] || { echo "拒绝：未找到可用 Python 3 解释器生成 TreeBoundVerificationReceipt。" >&2; exit 2; }

# 2. 锚定仓根、子包相对前缀、共享控制面目录与起始基线（阻断联接点越界与工作树内写收据自污染）
CALLER_PWD="$(to_host_path "$(pwd)")"
RAW_TOP="$(to_host_path "$(git rev-parse --show-toplevel)")"
RAW_GDIR="$(to_host_path "$(git rev-parse --path-format=absolute --git-dir)")"
RAW_COMMON="$(to_host_path "$(git rev-parse --path-format=absolute --git-common-dir)")"
SUBDIR_PREFIX="$(git rev-parse --show-prefix)"
BASE_SHA="$(git rev-parse --verify 'HEAD^{commit}')"
WT_DIR=""
WT_GIT_DIR=""
RECEIPT_PATH=""
TREE_SHA=""
GATE_LOG=""

ResolvedPaths="$("${PY_BIN}" - "${CALLER_PWD}" "${RAW_TOP}" "${RAW_GDIR}" "${RAW_COMMON}" "${SLICE_NAME}" "${SLICE_RECEIPT_PATH:-}" <<'PY'
import os, pathlib, sys

is_junc = getattr(os.path, "isjunction", None)
POSIX_SYS_LINKS = {pathlib.Path("/var"), pathlib.Path("/tmp"), pathlib.Path("/etc")}

def check_no_link(raw: str, label: str) -> pathlib.Path:
    abs_p = pathlib.Path(os.path.abspath(raw))
    for cand in (abs_p, abs_p.resolve(strict=False)):
        for anc in (cand, *cand.parents):
            if os.name != "nt" and anc in POSIX_SYS_LINKS:
                continue
            if anc.is_symlink() or bool(is_junc and is_junc(anc)):
                sys.stderr.write(f"拒绝：{label} 包含符号链接或 NTFS 联接点越界路径 ({raw})。\n")
                sys.exit(2)
    return abs_p.resolve(strict=False)

caller_p = check_no_link(sys.argv[1], "当前目录")
repo_root = check_no_link(sys.argv[2], "仓库根目录")
repo_gdir = pathlib.Path(os.path.abspath(sys.argv[3])).resolve(strict=False)
common_dir = pathlib.Path(os.path.abspath(sys.argv[4])).resolve(strict=False)
slice_name, raw_rcpt = sys.argv[5], sys.argv[6]
wt_dir = (repo_root.parent / ".worktrees" / f"{repo_root.name}-{slice_name}").resolve(strict=False)

if raw_rcpt:
    cand_rcpt = pathlib.Path(raw_rcpt) if os.path.isabs(raw_rcpt) else (caller_p / raw_rcpt)
    rcpt_path = check_no_link(str(cand_rcpt), "SLICE_RECEIPT_PATH")
else:
    rcpt_path = check_no_link(f"{wt_dir}.receipt.json", "SLICE_RECEIPT_PATH")

in_main_wt = (rcpt_path == repo_root or rcpt_path.is_relative_to(repo_root)) and not rcpt_path.is_relative_to(repo_gdir)
in_slice_wt = (rcpt_path == wt_dir or rcpt_path.is_relative_to(wt_dir))
if in_main_wt or in_slice_wt:
    sys.stderr.write(f"拒绝：SLICE_RECEIPT_PATH ({rcpt_path}) 不能落入主工作区或切片工作树内，以免污染状态与 tree_sha。\n")
    sys.exit(2)

for p in (repo_root, common_dir, wt_dir, rcpt_path):
    print(p.as_posix())
PY
)" || exit $?

{
  IFS= read -r REPO_ROOT
  IFS= read -r GIT_COMMON_DIR
  IFS= read -r WT_DIR
  IFS= read -r RECEIPT_PATH
} <<< "${ResolvedPaths}"
REPO_ROOT="${REPO_ROOT%$'\r'}"
GIT_COMMON_DIR="${GIT_COMMON_DIR%$'\r'}"
WT_DIR="${WT_DIR%$'\r'}"
RECEIPT_PATH="${RECEIPT_PATH%$'\r'}"

if [ -e "${WT_DIR}" ] || git show-ref --verify --quiet "refs/heads/${BRANCH}"; then
  echo "拒绝：目标工作树或分支已存在（${WT_DIR} / ${BRANCH}），请先清理或换名。" >&2
  exit 2
fi

mount_host_node_modules() {
  "${PY_BIN}" - "$1" "$2" <<'PY'
import os, pathlib, sys
src_root, wt_root = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
pairs = [(src_root / "node_modules", wt_root / "node_modules")]
for grp in ("packages", "skills", "apps"):
    if (src_root / grp).is_dir():
        for pkg in sorted((src_root / grp).iterdir()):
            if pkg.is_dir():
                pairs.append((pkg / "node_modules", wt_root / grp / pkg.name / "node_modules"))
for src_nm, dst_nm in pairs:
    if src_nm.is_dir() and dst_nm.parent.is_dir() and not dst_nm.exists():
        target = src_nm.resolve()
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(dst_nm))
        else:
            os.symlink(str(target), str(dst_nm), target_is_directory=True)
PY
}

unmount_wt_node_modules() {
  [ -d "$1" ] || return 0
  "${PY_BIN}" - "$1" <<'PY'
import os, pathlib, sys
wt_root = pathlib.Path(sys.argv[1])
is_junc = getattr(os.path, "isjunction", None)
cands = [wt_root / "node_modules"]
for grp in ("packages", "skills", "apps"):
    if (wt_root / grp).is_dir():
        for pkg in (wt_root / grp).iterdir():
            if pkg.is_dir():
                cands.append(pkg / "node_modules")
for p in cands:
    try:
        if os.name == "nt" and is_junc and is_junc(p):
            os.rmdir(p)
        elif p.is_symlink():
            p.unlink(missing_ok=True)
    except OSError:
        pass
PY
}

PHASE="init"
cleanup_on_exit() {
  local rc=$?
  [ -n "${GATE_LOG}" ] && rm -f "${GATE_LOG}" >/dev/null 2>&1 || true
  if [ "${rc}" -ne 0 ] && [ "${PHASE}" = "baseline" ]; then
    popd >/dev/null 2>&1 || true
    unmount_wt_node_modules "${WT_DIR}" || true
    git -C "${REPO_ROOT}" worktree remove --force "${WT_DIR}" >/dev/null 2>&1 || true
    git -C "${REPO_ROOT}" branch -D "${BRANCH}" >/dev/null 2>&1 || true
    echo "基线检查失败（rc=${rc}），已安全卸载依赖链接并自动回滚空工作树与分支 ${BRANCH}。" >&2
  elif [ -d "${WT_DIR}" ]; then
    if [ "${rc}" -ne 0 ]; then
      echo "--- 失败阶段 (${PHASE}, rc=${rc}) 改动快照 ---"
      git -C "${WT_DIR}" -c core.quotepath=false diff --stat "${BASE_SHA}..HEAD" || true
      git -C "${WT_DIR}" -c core.quotepath=false diff --stat || true
      git -C "${WT_DIR}" -c core.quotepath=false status --short || true
    fi
    echo "保留隔离工作树供审阅: ${WT_DIR} (branch=${BRANCH}, base=${BASE_SHA:0:10})"
    echo "SLICE_WT_DIR=${WT_DIR}"
    echo "SLICE_BRANCH=${BRANCH}"
    echo "SLICE_BASE_SHA=${BASE_SHA}"
    echo "SLICE_PHASE=${PHASE}"
    echo "SLICE_RC=${rc}"
    if [ -f "${RECEIPT_PATH}" ]; then
      echo "SLICE_RECEIPT_PATH=${RECEIPT_PATH}"
      [ -n "${TREE_SHA}" ] && echo "SLICE_TREE_SHA=${TREE_SHA}" || true
    fi
  fi
}
trap cleanup_on_exit EXIT

control_plane_digest() {
  "${PY_BIN}" - "$1" "$2" "$3" <<'PY'
import hashlib, os, pathlib, sys

common_dir = pathlib.Path(sys.argv[1]).resolve()
wt_git_dir = pathlib.Path(sys.argv[2]).resolve()
wt_root = pathlib.Path(sys.argv[3]).resolve()
is_junc = getattr(os.path, "isjunction", None)

def is_link(p: pathlib.Path) -> bool:
    return p.is_symlink() or bool(is_junc and is_junc(p))

h = hashlib.sha256()
meta_roots = [("common", common_dir)]
if wt_git_dir != common_dir:
    meta_roots.append(("git", wt_git_dir))
for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = is_link(info_dir)
    if info_is_link:
        h.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
        if rel.startswith("info/") and info_is_link:
            continue
        fp = mroot / rel
        if is_link(fp):
            h.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
        elif fp.is_file():
            h.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if is_link(hooks_dir):
        h.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
        for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
            if hp.is_file() or is_link(hp):
                body = hp.read_bytes() if (hp.is_file() and not is_link(hp)) else b"<link>"
                h.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")

PRUNE = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}

def is_cp_rel(rel_posix: str) -> bool:
    parts = [seg.lower() for seg in rel_posix.replace("\\", "/").split("/") if seg and seg != "."]
    if not parts:
        return False
    if any(seg in CP_DIRS for seg in parts):
        return True
    if any((parts[i], parts[i + 1]) in CP_PAIRS for i in range(len(parts) - 1)):
        return True
    leaf = parts[-1]
    if leaf in CP_LEAVES:
        return True
    return leaf not in SAFE_ENV and (leaf == ".env" or leaf.startswith(".env."))

wt_rels = []
if wt_root.is_dir():
    for dp, dirs, files in os.walk(wt_root):
        rel_dir = pathlib.Path(dp).relative_to(wt_root)
        prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
        for d in sorted(dirs):
            if d in PRUNE:
                continue
            if is_link(pathlib.Path(dp) / d):
                rel_d = f"{prefix}{d}"
                if is_cp_rel(rel_d) or d.lower() in {".github", ".vscode"}:
                    wt_rels.append(rel_d)
        dirs[:] = sorted(d for d in dirs if d not in PRUNE and not is_link(pathlib.Path(dp) / d))
        for fn in sorted(files):
            if fn == ".git":
                continue
            rel = f"{prefix}{fn}"
            if is_cp_rel(rel):
                wt_rels.append(rel)
for rel in sorted(wt_rels):
    fp = wt_root / rel
    body = fp.read_bytes() if (fp.is_file() and not is_link(fp)) else b"<link>"
    h.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
print(h.hexdigest())
PY
}

worktree_tree_sha() {
  "${PY_BIN}" - "$1" <<'PY'
import os, pathlib, subprocess, sys, tempfile
wt = pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix="slice_idx_") as td:
    env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
    env["GIT_INDEX_FILE"] = str(pathlib.Path(td) / "index")
    subprocess.run(["git", "-C", str(wt), "read-tree", "HEAD"], env=env, check=True, capture_output=True)
    subprocess.run(
        [
            "git", "-C", str(wt), "add", "-A", "--", ".",
            ":(glob,exclude)**/.claude_review_state.json",
            ":(glob,exclude)**/*pending_approvals.jsonl",
            ":(glob,exclude)**/__pycache__/**",
            ":(glob,exclude)**/*.pyc",
            ":(glob,exclude)**/*.pyo",
            ":(glob,exclude)**/node_modules/**",
            ":(glob,exclude)**/.venv/**",
            ":(glob,exclude)**/.turbo/**",
            ":(glob,exclude)**/.cache/**",
            ":(glob,exclude)**/.next/**",
            ":(glob,exclude)**/.svelte-kit/**",
        ],
        env=env, check=True, capture_output=True,
    )
    out = subprocess.run(["git", "-C", str(wt), "write-tree"], env=env, text=True, check=True, capture_output=True)
    print(out.stdout.strip())
PY
}

mkdir -p "$(dirname "${WT_DIR}")"
# 强制 core.autocrlf=false，防止 Windows 检出时把 LF 测试夹具静默改写为 CRLF
git -C "${REPO_ROOT}" -c core.autocrlf=false worktree add -b "${BRANCH}" "${WT_DIR}" "${BASE_SHA}"
WT_GIT_DIR="$(to_host_path "$(git -C "${WT_DIR}" rev-parse --path-format=absolute --git-dir)")"
mount_host_node_modules "${REPO_ROOT}" "${WT_DIR}"
EXEC_DIR="${WT_DIR}"
if [ -n "${SUBDIR_PREFIX}" ] && [ -d "${WT_DIR}/${SUBDIR_PREFIX%/}" ]; then
  EXEC_DIR="${WT_DIR}/${SUBDIR_PREFIX%/}"
fi
CUR_BIN_SEARCH="${EXEC_DIR}"
while :; do
  if [ -d "${CUR_BIN_SEARCH}/node_modules/.bin" ]; then
    PATH="$(to_unix_path "${CUR_BIN_SEARCH}/node_modules/.bin"):${PATH}"
  fi
  [ "${CUR_BIN_SEARCH}" = "${WT_DIR}" ] && break
  NEXT_PARENT="$(dirname "${CUR_BIN_SEARCH}")"
  [ "${NEXT_PARENT}" = "${CUR_BIN_SEARCH}" ] && break
  CUR_BIN_SEARCH="${NEXT_PARENT}"
done
export PATH
PHASE="baseline"

pushd "${EXEC_DIR}" >/dev/null
echo "[1/3] 基线健康快照 (Base=${BASE_SHA:0:10}, Cwd=${SUBDIR_PREFIX:-.}, Tree=$(git -C "${WT_DIR}" rev-parse 'HEAD^{tree}'))"
bash -c "${TEST_CMD}"

CP_BEFORE="$(control_plane_digest "${GIT_COMMON_DIR}" "${WT_GIT_DIR}" "${WT_DIR}")"
PHASE="agent"
echo "[2/3] 启动无头/受控 Agent 执行切片任务..."
if [ -n "${SLICE_AGENT_CMD:-}" ]; then
  bash -c "${SLICE_AGENT_CMD}"
fi

CP_AFTER="$(control_plane_digest "${GIT_COMMON_DIR}" "${WT_GIT_DIR}" "${WT_DIR}")"
if [ "${CP_AFTER}" != "${CP_BEFORE}" ]; then
  echo "拒绝：检测到 Git 元数据或工作树控制面／指令／密钥文件在切片执行期间被篡改。" >&2
  exit 3
fi

PHASE="verify"
echo "[3/3] 独立复跑最终门禁、生成绑定 Git Tree 收据与改动膨胀审计..."
PRE_VERIFY_TREE="$(worktree_tree_sha "${WT_DIR}")"
GATE_LOG="$(to_host_path "$(mktemp "${TMPDIR:-/tmp}/slice_gate_XXXXXX.log")")"
set +e
bash -c "${TEST_CMD}" >"${GATE_LOG}" 2>&1
GATE_RC=$?
set -e
cat "${GATE_LOG}"

CP_FINAL="$(control_plane_digest "${GIT_COMMON_DIR}" "${WT_GIT_DIR}" "${WT_DIR}")"
if [ "${CP_FINAL}" != "${CP_BEFORE}" ]; then
  echo "拒绝：验证阶段篡改了 Git 元数据或工作树控制面文件。" >&2
  exit 3
fi
TREE_SHA="$(worktree_tree_sha "${WT_DIR}")"
if [ "${TREE_SHA}" != "${PRE_VERIFY_TREE}" ]; then
  echo "拒绝：验证命令自身改写了工作树文件（pre=${PRE_VERIFY_TREE:0:10} != post=${TREE_SHA:0:10}）。" >&2
  exit 4
fi

VERIFY_HEAD="$(git -C "${WT_DIR}" rev-parse --verify 'HEAD^{commit}')"
set +e
"${PY_BIN}" - "${RECEIPT_PATH}" "${VERIFY_HEAD}" "${TREE_SHA}" "${GATE_RC}" "${GATE_LOG}" "${SLICE_NAME}" "${TEST_CMD}" "${CP_FINAL}" <<'PY'
import json, os, pathlib, re, sys

rcpt_path = pathlib.Path(sys.argv[1])
head_sha, tree_sha, gate_rc = sys.argv[2], sys.argv[3], int(sys.argv[4])
raw_log = pathlib.Path(sys.argv[5]).read_text(encoding="utf-8", errors="replace")
slice_name, test_cmd, cp_final = sys.argv[6], sys.argv[7], sys.argv[8]
clean_log = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw_log)
no_suites = re.sub(r"(?m)^\s*Test (?:Files|Suites)\b[^\n]*$", "", clean_log)

ran, skipped = 0, 0
for m in re.finditer(r"(?m)^\s*Tests:\s*(.+)$", no_suites):
    seg = m.group(1)
    ran += sum(int(x) for x in re.findall(r"(\d+)\s+(?:passed|failed)\b", seg))
    skipped += sum(int(x) for x in re.findall(r"(\d+)\s+(?:skipped|pending|todo)\b", seg))
rem_log = re.sub(r"(?m)^\s*Tests:\s*.+$", "", no_suites)

def _consume_vitest(match: re.Match[str]) -> str:
    global ran, skipped
    seg = match.group(1)
    if not re.search(r"\b(?:passed|failed|skipped|todo|cancelled)\b", seg):
        return match.group(0)
    ran += sum(int(x) for x in re.findall(r"(\d+)\s+(?:passed|failed)\b", seg))
    skipped += sum(int(x) for x in re.findall(r"(\d+)\s+(?:skipped|todo|cancelled)\b", seg))
    return ""

rem_log = re.sub(r"(?m)^\s*Tests\s+(.+)$", _consume_vitest, rem_log)
for m in re.finditer(r"(?m)^Ran\s+(\d+)\s+tests?\s+in\s+[0-9.]+s", rem_log):
    ran += int(m.group(1))
for m in re.finditer(r"(?m)^(?:OK|FAILED)\s*\(([^)]+)\)", rem_log):
    ms = re.search(r"skipped=(\d+)", m.group(1))
    if ms:
        skipped += int(ms.group(1))
for m in re.finditer(r"(?m)^=+[ \t]+([^\r\n=]+?)[ \t]+=+[ \t]*$", rem_log):
    seg = m.group(1)
    if re.search(r"\b(?:passed|failed|error|errors|skipped)\b", seg):
        for mp in re.finditer(r"(\d+)\s+(?:passed|failed|errors?)\b", seg):
            ran += int(mp.group(1))
        for ms in re.finditer(r"(\d+)\s+skipped\b", seg):
            skipped += int(ms.group(1))
for m in re.finditer(r"(?m)^(?:#|ℹ)\s+pass\s+(\d+)", rem_log):
    ran += int(m.group(1))
for m in re.finditer(r"(?m)^(?:#|ℹ)\s+fail\s+(\d+)", rem_log):
    ran += int(m.group(1))
for m in re.finditer(r"(?m)^(?:#|ℹ)\s+(?:skip|skipped|todo|cancelled)\s+(\d+)", rem_log):
    skipped += int(m.group(1))
for m in re.finditer(r'\{\s*"pass"\s*:\s*(\d+)\s*,\s*"fail"\s*:\s*(\d+)\s*\}', rem_log):
    ran += int(m.group(1)) + int(m.group(2))
tap_oks = re.findall(r"(?m)^ok\s+\d+\b(.*)$", rem_log)
if tap_oks:
    tap_skips = sum(1 for tail in tap_oks if re.search(r"#\s*(?:skip|todo)\b", tail, re.I))
    ran += max(0, len(tap_oks) - tap_skips)
    skipped += tap_skips

zero_hit = bool(re.search(
    r"(?:No test files found|No tests found|\bcollected\s+0\s+items\b|\bRan\s+0\s+tests?\b|^[ℹ#]\s*tests\s+0\b)",
    clean_log, re.IGNORECASE | re.MULTILINE,
))
passed = (gate_rc == 0 and ran > 0 and skipped == 0 and not zero_hit)
chk: dict[str, object] = {
    "id": os.environ.get("SLICE_CHECK_ID") or "primary_gate",
    "cmd": test_cmd,
    "status": "passed" if passed else "failed",
    "exit_code": gate_rc,
    "tests_ran": ran,
    "tests_skipped": skipped,
}
if gate_rc == 0 and not passed:
    chk["reason"] = "zero_tests_ran" if (ran == 0 or zero_hit) else f"unexpected_skipped_tests:{skipped}"

receipt: dict[str, object] = {
    "task_id": os.environ.get("SLICE_TASK_ID") or slice_name,
    "head_sha": head_sha,
    "tree_sha": tree_sha,
    "control_plane_digest": cp_final,
    "steps_used": int(os.environ.get("SLICE_STEPS_USED") or "1"),
    "env_fingerprint": os.environ.get("SLICE_ENV_FP") or f"py{sys.version_info.major}.{sys.version_info.minor}-{sys.platform}",
    "human_takeover": False,
    "checks": [chk],
}
spec_rev = (os.environ.get("SLICE_SPEC_REVISION") or "").strip()
if spec_rev:
    receipt["spec_revision"] = spec_rev

rcpt_path.parent.mkdir(parents=True, exist_ok=True)
rcpt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
sys.exit(0 if passed else (gate_rc if gate_rc != 0 else 5))
PY
RECEIPT_RC=$?
set -e
if [ "${RECEIPT_RC}" -ne 0 ]; then
  echo "拒绝：切片门禁未通过或存在 0 用例／跳过项（rc=${RECEIPT_RC}，收据已写至 ${RECEIPT_PATH}）。" >&2
  exit "${RECEIPT_RC}"
fi

echo "--- 已提交差量 (${BASE_SHA:0:10}..HEAD) ---"
git -C "${WT_DIR}" -c core.quotepath=false diff --stat "${BASE_SHA}..HEAD"
echo "--- 未提交工作树改动 ---"
git -C "${WT_DIR}" -c core.quotepath=false diff --stat
git -C "${WT_DIR}" -c core.quotepath=false status --short
popd >/dev/null
```

> **实测与边界**：默认在 `${WT_DIR}.receipt.json` 产出 `TreeBoundVerificationReceipt`（拒绝联接点越界、树内落盘与非法 `SLICE_STEPS_USED`），子包自动挂载只读 `node_modules`，兼容 TAP 并直连 `docs/21`、[09 §3.3](09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 与 `validate_task.py --tree-receipt`；详见[隔离切片实测](research/2026-12-17-worktree-slice-receipt-and-harness-loading-oss-trial.md)与[控制面联接点及计划闭锁五仓实测](research/2026-12-19-control-plane-link-parity-plan-contract-hook-containment-and-eval-bridge-oss-trial.md)。

## 8. 把纠错沉淀下来（复利工程）

**纠错先落到已有资料或检查上，只有确实缺一层时才新增；落点按性质选。**

| 纠正的是什么 | 写到哪里 |
|---|---|
| 已确认且会影响后续任务的项目事实或约定 | 更新已有资料；确需常驻时才放 CLAUDE.md / AGENTS.md |
| 需要复用的领域配方或可靠操作步骤 | 先用资料入口／已有脚本，仍有缺口再考虑窄 Skill |
| 可机械检查的流程约束 | 命令型 Hook，并测试失败路径；权限约束交给沙箱等运行时边界 |
| 有独立调查价值的某类审查 | 按风险与证据缺口选 Subagent |
| 多仓库确需共同分发多个组件 | 再考虑插件；仅共享文档不需要插件 |

不按犯错或粘贴次数自动增加配置；先确认缺的是资料、反馈还是执行边界。新增内容不再改变结果、已失效或维护成本超过价值时删减，具体采用条件由 [03](03-context-engineering.md)、[05](05-skills-and-plugins.md) 和 [06](06-hooks-and-guardrails.md) 维护。Every 的 [Compound Engineering](https://github.com/EveryInc/compound-engineering-plugin) 是一种实现参考，不是流程越多收益越大的证据。

## 9. 常见失败模式（结合官方建议按原因处理）

**失败先按原因分类，再选最小修复；不把“清空上下文”或“加 Hook”当通用答案。**

| 失败模式 | 修复 |
|---|---|
| 大杂烩会话：一会儿做 A 一会儿做 B | 不相关的任务之间 `/clear` |
| 反复纠正 | 先区分预期不清、缺反馈与错误思路累积；确需舍弃旧思路时保留已验结论再 `/clear`，不按次数清空 |
| CLAUDE.md 规则被忽略 | 先核加载、冲突与相关性，再删重复／失效信息；只有机械检查适合 Hook，不能把所有说明转成脚本 |
| 信任但不验证 | 一定要有测试、脚本或截图；无法验证就不要上线 |
| 无边界的探索 | 限定调查范围，或交给子 Agent |

### 目标与最终效果权威 vs 中途随意提议：提炼持久目标，不盲从非最优随口举例

**用户对持久目标、体验原则与最终可读／可玩标准拥有唯一权威；用户中途提出的工具名、技术名词、单样本局部微调或“试着用 X/Y”的设想，属于待验手段假设，绝不等于不可违背的技术规格。**

- **为什么按字面盲从常导致负优化**：当用户提示“能不能纯代码做出来”“用已有库套上试试”“先换这个渲染器”时，真实核心诉求始终是**达到该品类的真实交付质感与可靠性**，而非证明某个局部假设；若执行者把非最优随口提议当作硬规格机械叠加，往往持续叠床架屋、甚至越改越差。
- **执行准则**：
  1. 开工前先从历史上下文抽取出稳定的**持久目标与核心质量底线**；
  2. 对用户中途提到的实现手段、开源库或参数举例，先做最小代价探针验证或架构比对——若该路线已被实测证伪、或明显劣于更彻底的同目标路线（且在既有授权与预算内可逆），应**主动改用或推荐真正能达成最高质量的正解**，并客观汇报取舍依据；
 3. 仅当改动会改变外部成本承诺、推翻用户显式拍板项、或存在多种难以逆转的美术取向分歧时，才带着最小探针结果与明确推荐选项发起决策对齐，不做盲目硬做。

以上采用条件与 [03 的会话选择](03-context-engineering.md#3-会话层面的上下文管理)一致；官方的纠正次数是实践建议，不是错误根因或清空收益的证明。

### 遗留代码库（Brownfield）工作流分流：何时交 Agent，何时强制先锁表征测试与人工签收

- **高复杂度与隐式契约是单次 AI 改写的高危断崖**：在 [arXiv:2608.28972v1](https://arxiv.org/abs/2608.28972) 的企业 ERP 迁移实测中，低复杂度功能等价率达 **92%**（\$1.66），高复杂度功能则跌至 **47%** 且成本放大约 6 倍（\$10.28）。面对多年演化的遗留仓，工作流必须在“让 Agent 动手改代码”之前插入前置分流门禁：
  1. **只读摸底 + 爆炸半径分级**：先用 [Brownfield 离线门禁](../experiments/brownfield-characterization-gate/README.md) 评估扇入调用方、圈复杂度与隐式副作用，划分 `AUTO` / `REVIEW` / `HUMAN_GATE`；
  2. **先锁当前行为（含历史怪癖）**：`REVIEW` 及以上模块先由 Agent 生成文档初稿并经领域专家校验，再补齐覆盖正常、边界、异常与历史怪癖的 Golden-Master 表征测试（锁定返回值类型/精度、异常类型与入参副作用）；
  3. **两步法分离“保真迁移”与“架构重构”**：`HUMAN_GATE` 模块禁止单次会话同时翻译与重设计，须先过 `characterize` 表征门禁完成等价迁移，再独立重构。门面重导出与跨包同名隔离明细及未验证边界（跨语言企业 ERP 在线实跑未验证，他仓采用 0）见 [15 §4.2](15-task-playbooks.md#42-遗留代码库brownfieldai-改写爆炸半径分级与表征测试前置门禁)、[调研](research/2026-12-12-brownfield-modernization-and-characterization-gate-audit.md)与[三仓实测](research/2026-12-17-spec-pbt-arch-drift-and-brownfield-oss-trial.md)。

## 来源

- [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices)、[/goal](https://code.claude.com/docs/en/goal)、[Getting the most out of Opus 5.5](https://claude.dev/blog/getting-the-most-out-of-opus-5-5/)
- [HumanLayer：Why Software Factories Fail](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)
- [Simon Willison：Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/)、[Reducing the cognitive load of AI changes](https://amoffat.github.io/blog/cognitive-load.html)
- Anthropic：[Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)、[Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)、[Building a C compiler](https://www.anthropic.com/engineering/building-c-compiler)
- [Ralph Loop 插件](https://github.com/anthropics/claude-plugins-official/tree/c2bdb427efe8673f190ae862c273cfa368d2390f/plugins/ralph-loop)
- [Birgitta Böckeler：Understanding SDD（Martin Fowler 网站）](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)、[François Zaninotto：SDD: The Waterfall Strikes Back](https://marmelab.com/blog/2025/11/12/spec-driven-development-waterfall-strikes-back.html)、[HN 讨论](https://news.ycombinator.com/item?id=45935763)（Kiro 相关归因已核，其他概括沿用历史记录）
- [GitHub Spec Kit：Adopting in an Existing Project](https://github.github.com/spec-kit/guides/existing-projects.html)、[Kiro Specs](https://kiro.dev/docs/specs/)、[Kiro Quick Spec](https://kiro.dev/docs/specs/quick-spec/)、[OpenSpec workflows](https://github.com/Fission-AI/OpenSpec/blob/main/docs/workflows.md)、[BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD)（2026-10-25 核当前文档）
- [Uvik SDD benchmark](https://uvik.net/blog/spec-driven-development-benchmark/)（厂商自办；更新早于所称运行日且缺原始 CSV，单模型 50 单，未独立复现）
- 本仓核查与校准记录：[三篇校准](research/2026-10-15-exploration-evidence.md#p46按团队追踪来源与漏检校准)、[研究记录](research/2026-10-12-baml-and-review.md#工作流页历史页头)、[遗留代码库 AI 改写与表征测试门禁调研](research/2026-12-12-brownfield-modernization-and-characterization-gate-audit.md)，代际标签见 [00](00-state-of-ai-coding.md#30-秒结论)

## 官方示例也要匹配协作方式

✅ **先按当前授权和协作需要选择停止规则，再借鉴具体证据与恢复机制；不把两套相反的规则都复制进全局配置。** OpenAI Cookbook 同时有“里程碑后自主继续”的 ExecPlan 和“每阶段等待人工批准”的阶段式教程，它们并非对所有用户的统一指令。迭代修复教程的 staged 轮数也不能转为生产任务的固定返工次数。**(research/2026-10-11-codex-cookbook.md)**
