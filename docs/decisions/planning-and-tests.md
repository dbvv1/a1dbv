# 测试驱动、规格驱动、计划模式怎么选

**🟡 需求、必须保留的行为和验收方式已清楚，就让原生 Agent 直接实现；缺决定才澄清，缺判错检查才补测试，需要跨次共享契约才留规格。** Plan 帮你先审做法，Spec 保存系统应有的行为，测试负责执行检查；三者可以组合，但不用每次从头走一遍。

| 眼前缺什么 | 当前推荐 | 最小交付与完成信号 |
|---|---|---|
| 没缺关键决定，项目已有实现模式和相关检查 | **直接编码**，边读相关代码边实施 | 按既有要求实现、跑检查、接到实际入口 |
| 不熟悉影响范围，或还有会改变实现的取舍 | **只读调查／短计划**；资料答不了的业务决定才问人 | 能说清改哪里、为什么、保留什么、怎么验 |
| 收到 bug 报告，当前版本是否仍受影响不明 | **走报告中的真实入口**，不是先设法把测试跑红 | 已满足就交版本与行为证据；仍失败才修；不能复现且条件不全，列明差在哪 |
| 已确认当前版本有 bug，但缺能抓住它的检查 | **补最小复现**：复现 → 修复 → 同输入重跑 | 修前因目标行为失败，修后通过，邻近旧行为保住 |
| 重构承诺保留旧行为，但缺少覆盖 | **补特征测试**：先在现有实现上锁住要保留的行为 | 同一检查前后都通过；不必人为制造失败 |
| 需求要跨会话、角色或并行任务继续使用 | **短规格**；已有 OpenSpec 等工具就沿用当前规格＋差量 | 接手者能找到当前契约、变化理由和验收，不用重拼聊天 |

**只有看到运行样品才能决定时，先说清样品交回什么。** 比较两种界面哪种好用：交回实际画面、操作及确认的行为，原型代码可以丢。调查现有实现能否满足已定需求：在隔离改动中试做，有可应用的补丁才回真实入口复测。短计划不能代替运行，跑过的原型也不因此可发布。见[Rounda 的三条路线](../research/frontier/task-and-context.md#running-design-vs-direct)及[产品原型怎样移交](../research/frontier/task-and-context.md#原型移交的是被观察到的行为而不是已经写好的实现)（一手案例，未作本仓同题对照）。

**“不知道怎么实现”和“不知道要什么”分开处理。** API、目录、调用链和现有默认值先让 Agent 查；默认是否开启、是否修改原数据、兼容到哪一版等缺少依据的产品取舍，才需要澄清。跨多个文件会增加规划收益，但文件数不是流程开关。

**依据**： [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices)，原核实 2026-10-26、现行入口复核 2026-11-03；[既有选择与实证](../07-workflows.md#2-标准节奏探索--计划--实现--提交-)，原核实 2026-10-25。

## 第一步：在现有任务里补这几句话

**已经授权实现的任务，直接把下面这段交给正在用的 Agent，不必先安装框架。** 方括号替换成任务事实；已有工单或测试能表达的，给链接／路径即可。

```text
目标：[用户可见的结果]。
已确认：[行为要求或权威需求路径]；必须保留：[旧行为／消费者及原因]。
先读相关实现、项目约定和测试，沿用现有模式完成，不做无关重构。
已有检查：[命令或测试路径；不知道时先从项目配置查]。
修 bug 先核当前版本和报告里的触发条件，缺覆盖才补复现；做行为保持的重构时，用原本应通过的检查锁住旧行为。
仅把现有资料答不了、且会改变实现的决定交给我；其余在授权范围内继续。
交回实际结果、相关检查和仍未验证的用户路径。
```

例如“隐藏已完成任务”，**默认关闭、本机阅读偏好、不改原文、保留未完成子项的父级上下文**一旦明确，Agent 就能沿现有偏好与渲染链实现。Memos 的本仓采用正是这条路线；真实组件反馈又发现结构化列表和 raw Markdown 两种展示路径，促使修补遗漏。工程检查与浏览器体验分别接收，不能由“功能做过了”推断所有交互都通过。

**依据**： [Memos 阅读偏好与保留契约](../../experiments/memos-reading-adoption.md)，原核实 2026-10-25／26；[任务起点](../15-task-playbooks.md#3-新功能)，原核实 2026-10-25。

## 先 Plan：让下一步少猜，而不是先写一遍代码

**需要先审方案、摸清陌生模块或澄清关键取舍时，先用 Plan；已经明确的局部修改直接做。** 在 Claude Code 中可用以下入口，再给它一个有终点的调查请求：

```sh
claude --permission-mode plan
```

```text
先调查 [目标路径]，本轮不实现。
交回：现有行为依据、受影响入口、必须保留的契约、建议改法和验收命令。
把“代码里能查到的事实”和“仍需我决定的取舍”分开；只问后者。
```

**Plan 用来先审方案，不是只读隔离。** 它会写计划文件（默认 `~/.claude/plans`），shell 和编辑例外见[权限模式](../06-hooks-and-guardrails.md#3-权限模式)。严格只读时同时核项目和实际计划目录的挂载、MCP 写工具、可执行 Hook 与外部服务写凭据；`--tools` 只管内置工具。批准后退出 Plan 并切到所选权限模式，仍按本次任务授权执行。

**计划只记录实施者不能自行决定的内容。** Superpowers 固定修订的 `writing-plans` 的原句是：

> A plan is the set of decisions the implementer cannot make alone.

值得借的是具体文件、接口、需求值、测试断言和验证命令；函数体留给实现者，确有歧义的算法再展开。若修改了接口，同次更新尚未执行的计划与调用方。该修订已提供 Native 与逐任务子 Agent 两种执行选择；无需把整包的审批、拆分和评审节奏复制到每个小改。

**依据**： [Plan 行为、批准与权限例外](https://code.claude.com/docs/en/permission-modes#analyze-before-you-edit-with-plan-mode)、[工具范围](https://code.claude.com/docs/en/cli-reference)、[计划目录](https://code.claude.com/docs/en/settings-reference#plansdirectory)与[非交互配置加载](https://code.claude.com/docs/en/headless#start-faster-with-bare-mode)，文档重核 2026-11-03。 [Superpowers writing-plans 固定版本](https://github.com/obra/superpowers/blob/2ce8aa15d05bd57213e6f746f953aafb7ded7a8b/skills/writing-plans/SKILL.md)； [接口已改、后续计划仍用旧调用的报告](https://github.com/obra/superpowers/issues/2450)；核实 2026-10-26。[既有计划产物比较](../07-workflows.md#2-标准节奏探索--计划--实现--提交-)保留原实测范围。

## 先测试：正确行为已知，才把它锁成断言

**修明确 bug，先复用已有失败用例；缺覆盖时只补能区分对错的最小用例。** 需求尚未决定时先澄清；重构要保护既有行为时，先补特征测试，起点可以是绿的，不必为了“红灯”制造新缺陷。

1. **从需求、规范或已确认复现取预期**，不要照着待修实现重算答案。
2. **修改前先跑检查。** 修 bug 要看到目标行为失败；保留旧行为则先确认这些断言通过。看实际失败原因；与目标缺陷无关的语法、导入、环境错误或测试没加载时先修检查，不算复现。若目标本身就是修复导入错误，应核实际导入行为。若用变异检查测试能否判错，先确保变异仍能正常解析、运行到目标断言。[强模型主动校准红灯的真实案例](../research/frontier/readings/workhorses-review-profile.md#frontier-observed-behaviors)（一手观察，2026-12-30 核）。
3. **修实现，保持断言含义**，重跑同一用例及受影响检查；测试预期确有独立错误时，说明依据后修正。
4. **沿真实入口看结果**，保留邻近正常行为、兼容要求和失败保护。完整验收设计见 [15 调试](../15-task-playbooks.md#2-调试)与[强验证](../22-agent-evaluation.md#修-bug-的强验证)。

**相同退出码不一定能分出旧版和修复版。** [Click #3914](https://github.com/pallets/click/issues/3914) 报的是自动推导的环境变量名在**错误消息**里消失。实跑固定原版 `10774440`、同基线[本仓既有补丁](../../experiments/click-auto-envvar-error/README.md)与现行源码 `fb0a8e1`：三者的 `--help` 都显示 `MYAPP_PORT`，缺参、非法 CLI 值和非法环境值均退出 2，只有补丁版的三条报错都给出变量名；正常环境值和 CLI 优先行为三者均正确。只看帮助或退出码会错收原版；同一输入已在补丁版得到要求的提示，就不为重现旧红灯再改正确代码（local-measured，2026-12-31，Linux 真实 CLI；非模型对照）。

**本仓可重放的例子：Oil UI 合法 CSS 字符串续行打包失败。** 三个行为回归在旧实现上暴露问题；局部修复后，58 个非浏览器测试通过，真实 CLI 生成内嵌资源的 HTML，缺资源时仍保留旧产物。新增参数的 `TypeError` 单独只能说明 API 尚未实现，证明原 bug 要看行为回归与 CLI。这比只写“tests failed → passed”多一个关键判断。

已有 Python 3.10+、Git、Node 时，从本仓根目录运行。下面在 Git 仓库之外准备一个新临时检出，不改变日常工作的检出：

```sh
upstream="$(mktemp -d)"
pin=7002e1a3b3e3bc19d4159e2a37917456dafd5ad4
git clone --depth=1 --no-checkout https://github.com/oil-oil/oil-ui "$upstream" &&
git -C "$upstream" fetch --depth=1 origin "$pin" &&
git -C "$upstream" checkout --detach "$pin" &&
python3 experiments/replay_oil_ui_css.py "$upstream"
```

**要实际检出固定 SHA，不只 fetch 到 FETCH_HEAD。** 回放会再次 clone 输入；旧提交仅在 FETCH_HEAD 可读而当前浅检出仍指向新 main 时，实际回放报 `Pinned upstream commit unavailable`（底层 `unable to read tree`）。本次换到固定 HEAD 后重放通过：旧版三个行为用例及一个新参数用例失败，保护裸 URL 的用例已通过；修后 58 个非浏览器测试通过、真实 CLI 5 项验收成立。仍未运行 3 个浏览器和 1 个 Windows 测试，不代表已完成上游采用。

**依据（local-measured）**：[固定版本、原补丁和真实产物](../research/2026-10-23-real-coding-demo.md#可复制入口与实际产物)，原采用 2026-10-23、重放 2026-10-26；2026-12-30 独立重放上述旧补丁（Linux / Python 3.12.16 / Node 24.24.0，含输入准备故障及修正），不是新读者在另一项真实需求上实施方法。旧采用边界见 [07](../07-workflows.md#4-测试驱动tdd)。修复前后回归要求亦见 [Spec Kit 固定项目规则](https://github.com/github/spec-kit/blob/9783b49ed66c26935cf7ef5ccc6ae5a296316eb7/AGENTS.md)（2026-10-26 核）。

## 留 Spec：下一次修改还需要这份契约

**把规格留给会被继续使用的行为与取舍，计划留给这次怎么做。** 已有工单、ADR、API 契约或测试足够，就更新原位置；需要跨角色共享、长期审计或维护规格资产时，再试完整 SDD。🧪 已有 OpenSpec 的存量项目适合先做一个增量变更，[归档后核当前规格和消费者](../07-workflows.md#openspec让下一位接手当前约定而不只是旧计划)；Spec Kit 的 existing-project 入口也不要求先逆向重写全系统。

短规格先保留这些内容，删掉不适用项：

```markdown
# [变更目标]
- 已确认：[需求、来源及选择原因]；待决定：[会改变实现的问题]。
- 本次改变：[输入／场景 → 新行为]。
- 必须保留：[旧行为、数据或消费者]；不做：[明确排除项]。
- AC-01：[输入／操作 → 可观察结果]；验证：[命令或实际用户路径]。
- AC-02：[相关失败或边界 → 应有结果]；验证：[检查入口]。
- 后续变更：更新当前契约，说明改变了哪条决定以及为什么。
```

验收 ID 用于后续引用；数量由真实需求决定。**不要让已勾选的任务替代验收，也别为让实现通过而悄悄删除旧条件。** 本仓 OpenSpec／MDX 采用中，第二次只把运费阈值从 50 改到 75，三工作日送达要求和组件依赖继续保留；两轮归档后都交给真实 MDX 编译器与 React 消费者检查。验证范围是 CLI、模块执行与静态渲染，浏览器交互另验。

**规格与运行结果相反时，别让下一位 Agent 直接照旧文修回去。** EPAM 的一处产品变更同时删除了 ID 列及旧测试预期，后续版本的规格却还要求展示该列。先找最近一次明确改变该行为的决定、当前消费者和对应检查；决定可证实，就在保存当前契约的地方改正，留历史链接。无法确认应保留哪种行为，就列为待定，不靠“多数文件一致”猜。[固定补丁、旧规格与研究抽样边界](../research/frontier/readings/sdd-cost-and-spec-decay.md)（一手材料，未运行该产品）。

**依据**： [Spec Kit existing-project 指南](https://github.github.com/spec-kit/guides/existing-projects.html)、[OpenSpec 工作流](https://github.com/Fission-AI/OpenSpec/blob/main/docs/workflows.md)，核实 2026-10-26；[本仓实际采用](../../experiments/openspec-mdx-adoption.md)，沿用 [07 的 2026-10-25 核查](../07-workflows.md#从规格到实际消费者原生-agent-完成一次扩展及二改)；[社区原帖](https://linux.do/t/topic/2099475)，2026-05 使用经验、2026-10-26 重读。更多可借机制见 [21](../21-agent-patterns.md#1-选择依据)。

### Spec Kit 的真实反例：解析链已变，Skill 仍旧

**撤掉 preset 后，从实际安装目录核两件事：`SKILL.md` 里不再残留已撤规则，自己的 `references/` 等附带文件仍在。** 历史 Claude／Codex 三层 preset 对照中，resolver 和命令成功并未让已撤规则离开文件；Gemini 的非 Skill 输出没有同样问题。需保留的手改不要赌生成器会合并，把它和生成正文分开，再核读回的内容。

**不要沿用“撤层会删整个 Skill 目录”的旧结论。** 对 Copilot scaffold 分别实跑 `preset remove` 和 `integration switch`：v1.3.2 两个命令都返回 0，却删除了用户参考文件；v1.3.3 和 v1.4.3 删除生成的 `SKILL.md`，逐字保留参考文件，无附带文件时仍清理空目录。切回 Copilot 时，新版生成的 Skill 和参考文件都在。涉及叠加规则重组时仍须核实际规则，保留附带文件不能证明重组已修。

**依据**：[历史多层重组 CLI 对照](../../experiments/speckit-preset-recomposition/README.md)（2026-11-02）；[官方清理修复 #5233](https://github.com/github/spec-kit/pull/5233)及 [v1.3.3 发行记录](https://github.com/github/spec-kit/releases/tag/v1.3.3)（2026-11-22，Linux／Python 3.12.14，合成项目；未测试 extension remove、Windows 或新版多层重组）。

## 何时不适用：看补上的能力，不看流程是否齐全

- **已有可靠测试、范围和行为都明确**：直接实施；计划和规格若不增加决定，就省去。
- **效果必须看样品才能判断**：先做可撤回的垂直样品，让人比较；确认后的约束再进规格与测试。
- **原生 Agent 总漏回归**：先加上面的窄要求，再考虑 TDD Skill；验收看留下的测试能否抓错，而非是否严格执行仪式。
- **完整 Skill 包让小任务等待、文档或评审膨胀**：保留有效的缺口补充，撤掉重复层；已有团队流程仍按其约定执行。

一个小任务对照能说明的范围是：Krupa 用 Sonnet 5.5／Superpowers v6.4.2 对照 12 个小任务，bug 修复附带回归测试为 8/8 对 4/8；新函数两组都正确，差别主要是测试顺序。12 个任务各自费用比的均值为 1.33 倍，长程工作未测。V2EX 的同一讨论也同时出现“一次做对”的正面自述与慢、耗 token 的抱怨。

**依据**：[Superpowers 与无插件对照](https://bartlomiejkrupa.dev/articles/does-superpowers-beat-no-plugin/)，2026-09-29 发布，单模型、小样本、包含过程评分；[中文社区正反反馈](https://www.v2ex.com/t/1210981)，2026-05 原帖，非当前版本复测；均于 2026-10-26 重读。
