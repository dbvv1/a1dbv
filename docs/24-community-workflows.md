# 24 · 社区开发者怎样使用 AI：工作流、分歧与失败案例

## 当前最高水平

**按实际产物决定加减流程：清楚修复先原生，把工程精力花在“仓库级 Agent 就绪度（Harness & SDLC Legibility）”而非套叠流程提示词，交付一律保留回归保护。** 推进至 2026 年 12 月，一线工程师的高效工作流已形成清晰共识：
- **小改动做流程减法，留确定性回归**：Krupa 的 2026-09-29 小任务消融比较原生与整包，Huntley 的 10-13 实践与 Mitchell Hashimoto 的 [Engineer the Harness](https://mitchellh.com/writing/my-ai-adoption-journey)（02-05）都把重复违例直接转化为仓库内确定性脚本与测试反馈，而非堆砌全局指令（小修复对照见[小修复消融比较](research/2026-10-12-community-source-records.md#p59小修复的流程选择与回归交付)，`v7.0.1` 分流见 [§2](#2-superpowers重点看-skill-之间怎样衔接)）；
- **向 Agent 暴露完整开发生命周期（SDLC Legibility）并索要硬证据**：OpenAI [Harness Engineering](https://openai.com/index/harness-engineering/)（Ryan Lopopolo，02-11）、Thorsten Ball 的 [How I work with Agents（10-25）](https://www.swarm-ai.org/research/how-i-work-with-agents-lessons/) 与 Simon Willison 的 [Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/) 一致强调——“Agent 看不见的状态就会自己瞎编”，给它只读日志、本地复现夹具与单命令验证入口，再把人的审查算力集中到核心高爆炸半径文件与迁移脚本上。

**依据**： Krupa 2026-09-29 小任务消融、Huntley 10-13 实践、[OpenAI Harness Engineering](https://openai.com/index/harness-engineering/)、[Mitchell Hashimoto 采用复盘](https://mitchellh.com/writing/my-ai-adoption-journey)、[Thorsten Ball 10-25 实战对照](https://www.swarm-ai.org/research/how-i-work-with-agents-lessons/)、[Simon Willison 模式指南](https://simonwillison.net/guides/agentic-engineering-patterns/)；核实 2026-12-08。

## 1. 先看分歧：不存在一种适合所有人的工作流

**按可定位的能力缺口或有依据的质量目标选择最小有效补充，避免把几套完整流程同时放进全局指令。** 小修复可用轻量循环，复杂跨系统改动再补前置研究与关键接口验证；功能已满足也可补领域依据，不默认加 Skill。流程依据为代表项目的固定配置与一线维护者实战记录，详见[来源记录](research/2026-10-12-community-source-records.md#项目固定快照)；质量目标的选择详见 [05](05-skills-and-plugins.md#25-codexskill-应补什么又可能增加什么)。

| 路线 | 代表 | 人主要做什么 | 值得借鉴 | 代价与适用边界 | 评级 |
|---|---|---|---|---|---|
| 仓库 Harness 与 SDLC 可读化 | OpenAI Harness / Hashimoto / Thorsten Ball | 建架构单测、暴露只读日志、严审核心高风险文件 | 每次 Agent 犯错补一条环境护栏；只给目标与可验证度量 | 初期改造测试夹具需投入；未经坏版校准的幽灵门禁仍会假绿 | ✅ 2026 生产仓库首选基线 |
| 流程完整的开发方法 | Superpowers v7.0.1 | 选择直做／设计路径与评审粒度 | 清楚小任务直做；计划可 inline，或逐任务派发／评审 | 完整设计路径仍需批准；inline 不等于裸原生 | ⛔ 暂缓全局强制；🧪 按任务分流试用 |
| 小而可组合的 Skills | Matt Pocock Skills | 选择过程、定义领域语言与测试边界 | 访谈、术语表、ADR、公共接口测试 | 需要使用者判断何时调用，约定可能与现有团队冲突 | 🧪 按需试用 |
| 复杂仓库的上下文工程 | HumanLayer | 审研究、计划、架构与切片 | 先研究依赖再实现，有意识压缩和交接 | 前期阅读成本高；收益为作者案例，非普遍倍数 | ✅ 借鉴方法 |
| 可定制的轻量 harness | Pi / OpenCode v2.4 | 自己决定流程、切换 `plan`/`build` 与扩展 | 只读探索与主写隔离、可检查的会话与脚本组合 | 权限隔离、本地端口鉴权与扩展维护由使用者承担 | 🧪 适合愿意定制的人 |
| 人在循环中的结对 | Aider | 选择文件、讨论方案、审 diff | ask/code、repo map、测试反馈、脏文件隔离 | 需要主动引导，文档里的旧模型建议需另核实 | ✅ 借鉴结对与原子检查点 |
| 常驻任务控制台与巡检 | OpenHands Agent Canvas / Shopify River | 管后端、触发器、锁文件兼容与人工接管退让 | 事件驱动 CVE／依赖修复、主干滑动重验、有人接管即停 | 要负责服务运维、顺序 Verifier 隔离与确定性目标枚举 | 🧪 有高频重复维护再部署 |
| 规格驱动与过程模板 | Spec Kit / OpenSpec | 审规格、技术计划和验收 | 可追踪产物，区分新功能、修 bug、跨轮规格接力 | 文档同步成本；不能让形式上的一致代替功能验证 | 🧪 中大型或跨角色改动试用 |

**维护任务怎么选**：清楚的代码小修复先原生，并交回归与原有行为检查；需补问答、术语或测试边界时选单项 Skill；持续需要相连环节时再按项目试整包。撤掉多余文档或流程时保留这些验收要求，具体做法详见[默认基线](#本仓库判断强-agent-的默认基线应更轻)与文末[仓库级 Agent 就绪度改造清单](#仓库级-agent-就绪度改造清单repo-readiness-for-agents)。中文和 Reddit 同时有保留、迁入与退出，先看[八类覆盖与空白](research/2026-10-12-community-source-records.md#八类覆盖与明确空白)，取舍理由详见[三条评级理由](research/2026-10-12-community-source-records.md#三条条件评级的采用理由)。

**依据**： 选型判断、条件选择； 代表项目固定配置与 2026 下半年一线工程复盘；核实 2026-12-08。

## 2. Superpowers：重点看 Skill 之间怎样衔接

**🧪 已装 Superpowers 的人，先按任务选入口，不必在“全套流程”和“卸载”之间二选一。** Superpowers v7.0.1（10-21）针对 v7.0.0 问题公式化、令人厌烦的反馈，改为先读已有上下文再问；下面按固定源码选路径，不把修订声明当提效实测。

| 现在的任务 | 具体选择 | 留下什么 |
|---|---|---|
| 清楚的小改动，范围与验收已定 | 用直做路径；若自动开始访谈而你不需要，明确要求跳过问答并继续 | 仍交改动与验证，不把跳过访谈当免测试 |
| 需求未定，确实想一起设计 | 调用 brainstorming；它会先读项目，再比较方案，写短／完整设计并等待批准 | 已选方案与设计；别把无人回复的问答算成品 |
| 已有计划，不需要逐任务独立评审 | 在执行交接时选择 inline（executing-plans） | 当前会话实施／测试，有子 Agent 工具则整分支独审，否则标明自审并交用户决定 |
| 需要每个任务的独立接收门槛 | 选 subagent-driven-development；按可独立测试的交付拆任务，不把配置、文档各拆成一轮 | 逐任务实现与评审，计入重复读库／整合成本 |

需要跳过访谈时直接说明；直接请求 brainstorming 时，新版不再主动提供跳过邀请，完整设计路径也没有取消设计批准。未装插件且原生已能交付的小修复，仍先原生＋回归，不为获得直做路径另装整包。

**本仓检查**：已运行官方 Skill 尺寸检查和隔离 SessionStart JSON 检查；确认入口仍加载低触发阈值的 using-superpowers，因此“小任务可直做”不等于“插件完全不介入”。源码、检查范围与压缩边界详见[来源记录](research/2026-10-12-community-source-records.md#v701入口分流与加载检查2026-10-23)。

计划阶段反复构建并转抄整套实现时，先按 [07 的产物调整](07-workflows.md#2-标准节奏探索--计划--实现--提交-)保接口与测试断言代码、缩减实现正文，不默认加 reviewer；具体发布修订与反例详见[来源核查](research/2026-10-12-community-source-records.md#计划变成实现先改变产物)。

### 社区暴露的两个失败模式

**✅ 评审计划的假设，接口改变时同步剩余计划。** #2470 报告代码、测试和评审共用计划盲点；#2450 报告修好脚本参数后，待执行计划仍调用旧接口。因此针对权限、空值、异步与跨模块交界加反例，并把待派发 brief 当作接口消费者；完整报告见[两个失败模式](research/2026-10-12-community-source-records.md#社区暴露的两个失败模式)。

**依据**： Superpowers [v7.0.1 发布](https://github.com/obra/superpowers/releases/tag/v7.0.1)、固定 Skills 与配置； [#2470](https://github.com/obra/superpowers/issues/2470)／[#2450](https://github.com/obra/superpowers/issues/2450) 原帖；核实 2026-10-23。

## 3. Matt Pocock：控制权与领域语言

**🧪 先尝试短术语表或公共边界测试。** 给反复混淆的 5–10 个概念配代码位置/例子；测试独立预期，一次实现一个纵向行为。依据是 `grill-with-docs` 和 `tdd` 的实际配置，详见[来源与约定](research/2026-10-12-community-source-records.md#3-matt-pocock控制权与领域语言)。

注意其 TDD Skill 默认要求先由用户确认测试边界，已有明确验收与授权的任务无需重复等待。

**依据**： Matt Pocock Skills 固定配置； 采用建议；核实 2026-10-21。

## 4. HumanLayer：从研究与计划，到把人的评审重新放回来

**✅ 把调查对准会改变实现的决定。** 缺调用关系、兼容契约或架构边界时先研究，把结果压缩成实施所需材料；局部问题已清楚就直接做。HumanLayer 的 research → plan → implement 与切片复盘详见[原文与推理复核](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划--6-重读作者的后来复盘哪里值得借哪里不能跟随)。

### BAML 双 PR：研究帮助选位置，实施仍需纠正计划

**✅ 保存选择实现位置的理由，允许运行与代码反馈推翻计划。** #2259 在已有 test validator 只拒绝相关断言，被合并；#2258 在 visitor 额外禁止其他属性，被关闭。但有研究的原计划也把测试属性放错位置，实施中才经人工改正，且两 PR 自动评审均给了肯定意见；完整父提交与测试见[BAML 记录](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)。

### 前沿评估线索：连续需求比单题更接近日常维护

**✅ 评估连续需求时，分别看新增退化、持续遗漏与 Agent 得到的反馈。** SlopCodeBench 的固定默认路径保留代码、重置会话，只提供新规格且不自动回传隐藏评分；Regression 也不要求旧测试以前通过。对端局部探测还发现 meshctl 的错误顺序断言过窄、复制函数漏掉普通拆分模块；计数、反例与成本口径详见[专页](research/2026-10-13-slopcodebench.md)。

**依据**： HumanLayer 作者经验； BAML #2259／#2258 原始补丁与计划、SlopCodeBench 固定 runner； 采用判断； 对端局部执行；核实 2026-10-21。

## 5. Pi：少预设流程，开放可组合能力

**🧪 适合愿意维护扩展与隔离的人。** Pi 的 minimal/extensible 路线不内置子 Agent 或 plan mode，当前文档已有 MCP 与 codemode；脚本可组合工具、并行读取、过滤大结果，开发者需检查每项错误与截断。

注意 codemode 失败不会回滚已发生的副作用，Pi 也不内置文件、进程、网络或凭证权限隔离，部署边界须另设（见[机制记录](research/2026-10-12-community-source-records.md#5-pi少预设流程开放可组合能力)）。

### 三个近期使用者帖子

**借鉴可检验的运行条件。** Orbi 记录 reviewed head、attempt 与阻塞；网关硬预算帖子提出预留费用；pi-trim 的十题对照出现输入减少但估计费用增加，须同时核对缓存与定价；详见[原帖记录](research/2026-10-12-community-source-records.md#三个近期使用者帖子)与[离线复算](research/2026-10-10-pi-trim.md)。

**依据**： Pi 固定文档； 三个使用者首帖； 采用判断； 选型判断；核实 2026-10-21。

## 6. Aider、OpenHands、Spec Kit：三种不同的控制位置

**按人要控制的位置选择做法。** Aider 的 ask/code、repo map 与测试反馈适合短循环结对；OpenHands Agent Canvas 的后端/触发器适合有重复任务且能承担服务运维的人；Spec Kit 按新功能、bug、想法提供不同入口，小修复无需全套 SDD。

注意能访问 OpenHands agent server 的人可借它操作宿主机器，常驻部署须先锁访问边界（见[控制位置记录](research/2026-10-12-community-source-records.md#6-aideropenhandsspec-kit三种不同的控制位置)）。

**依据**： Aider／OpenHands／Spec Kit 固定配置； 选型建议；核实 2026-10-21。

## 7. 真实人类仍在承担的工作

**✅ 人负责架构不变量、高爆炸半径取舍和对外交付责任，Agent 用真实环境反馈推进。** 结合 2026 下半年四位一线工程作者的实战复盘，人的高杠杆动作高度收敛：
- **分六步渐进放权，把每次失误沉淀为永久护栏**：Mitchell Hashimoto 在 [My AI Adoption Journey](https://mitchellh.com/writing/my-ai-adoption-journey) 复盘了“关掉网页聊天框 → 用 Agent 重做刚手写完的任务摸边界 → 下班前派确定性后台任务 → 外包稳妥机械改动 → **改造 Harness（每次犯错必补自动检查）** → 保持后台常驻单任务”的六步法，提出 [OSC 7501 终端状态协议](https://mitchellh.com/writing/program-status-osc7501)，并在 Ghostty [`#8289`](https://github.com/ghostty-org/ghostty/issues/8289) 明确拒收提交者未亲自消化的 AI PR（见[原帖范围](research/2026-10-12-community-source-records.md#7-真实人类仍在承担的工作)）。
- **只给终态度量、开放全链路 SDLC 视野，把人工精审锁定在高爆炸半径层**：Thorsten Ball（Amp 核心开发）在 [2026-10-25 实战清单](https://www.swarm-ai.org/research/how-i-work-with-agents-lessons/)中总结：只提示“要达成什么结果与量化指标”而非手把手教步骤，把日志、部署、特性开关做成工具给 Agent 查看（看不见它就会捏造），强制索要不可辩驳的端到端运行证据，并用 5 路盲测对照检验 `AGENTS.md` 是否真起效；人的审查精力则聚焦在**约 5 个核心状态／鉴权入口文件及所有数据库／协议迁移脚本**。注意在多 Agent 共享仓库中必须先防住未经坏版校准的“幽灵门禁”。
- **网关级硬预算沙盒与可复核运行件**：Simon Willison 在 [NICAR 2026 数据分析工作坊](https://simonwillison.net/2026/Mar/16/coding-agents-for-data-analysis/)用绑死额度上限的临时 API Key（全班 3 小时仅花 `\$23`）配合 GitHub Codespaces 让学员安全驱动 Codex／Claude Code 探索 SQLite 与生成可视化，把成本失控挡在基础设施层而非靠提示词约束。

上线或收费前的权限、持久化与恢复验证见 [15](15-task-playbooks.md)。

### 反馈改变信息编码：CodexIsland

**✅ 先解决使用负担，保留为可读性付出的信息代价。** 用户要求完全隐藏不用的供应商；作者选择复用空出的半区展示模型明细，又报告视觉 QA 后改为逐行归一化的 5h/week 重叠条，尾列保留周绝对量。不对称轮廓被撤回，手写燃烧率被删除；Claude 审阅对应一处无障碍修正。需求、补丁与最终合并详见[完整记录](research/2026-10-13-product-feedback-contract.md#codexisland方案补丁与回滚)。

### 接收方如何接管：Immich 的删除同步补丁

**✅ 交接说明跟随最终接口，而非最早的审查回复。** Immich #26070 披露 Codex 辅助 SQL 核对与测试；维护者两轮审查后，补丁先移除查询 helper，再统一为 remote ID 输入。作者曾解释保留双方法更合理，但最终代码已变，接管者应以合并实现理解 Android、权限、选中备份相册与移入回收站的边界。来源与对应补丁详见[接管记录](research/2026-10-13-immich-handover.md)。

### 本仓库判断：强 Agent 的默认基线应更轻

**✅ 原生能规划、实现并验证就先用原生；有可定位的能力缺口或有依据的质量目标时，再选最小有效补充，不必等功能失败。**

**当前模型也先看产物，不把长指导当自动升级。** 10月22日Taktile的单题Claude 5.5实验中，Opus medium／high未显示明确的额外PBT指导优势，较低设置的变化主要是生成测试的变异检出；先核本任务缺什么再加方法。它没有测整套工作流包，不能拿来宣布Superpowers或OpenSpec无用；样本、图注与未复现范围详见[既有核查](research/2026-10-13-browser-healing-outcomes.md#当前代补证额外测试指导不自动变成更好实现)。

| 观察到的问题或目标 | 最小改变 |
|---|---|
| 清楚的小修复被流程拖慢 | 原生直接修，仍交会被旧错误触发的回归与原有行为检查 |
| 有明确的回归质量目标，或已出现漏测 | 先明确验收；需稳定复用时试窄 TDD，不因只缺测试就装整包 |
| 经常做错需求 | 短需求对齐 |
| 猜修复或误报完成 | 系统性调试或当前验证证据 |
| 跨系统错误假设代价高 | 前置研究、接口审查与独立验证 |
| 独立任务大、上下文拥挤 | 只读探索子 Agent 或独立 worktree，并计入整合成本 |
| 功能正确，希望改善信息关系或任务引导 | 先复用 brief／设计系统，补会改变选择的领域依据；需要跨任务复用时再试窄 Skill，保留原有操作并比较目标质量 |

流程选择依据是实际 Skill 入口：Superpowers 的低触发阈值与原生探索存在重叠，官方 Skill 也可能带额外确认关口；同时 Superpowers 允许简单任务直做，不能把所有版本概括成强制全套。详细来源与净收益口径详见[记录](research/2026-10-12-community-source-records.md#本仓库判断强-agent-的默认基线应更轻)；质量目标入口与设计依据、偏好、流程的区别详见[既有研究](research/2026-10-13-domain-skill-contract.md#质量提升领域依据目标与过程分开判断)。

**小修复也要留下下一次修改能用的保护。** Krupa 报告同一负金额格式修复两臂代码都正确，但整包 8/8、原生 4/8 留下测试；五条工具／结果轨迹抽核还显示只改代码、错误原因不对的“红测”和只询问即结束的不同产物。Agent 可补测试并执行；人要核断言对应需求、旧错误确会触发失败，且原有行为未被删弱。数字仍是作者汇总，细节与评分缺陷详见[小修复消融记录](research/2026-10-12-community-source-records.md#p59小修复的流程选择与回归交付)。

**撤回的是冗余流程，不是交付质量。** 无人值守任务先给清范围与验收；只有问答而无成品不能算交付，真实未决需求仍应澄清。额外步骤未改善目标质量，或等待、审查与维护负担不值得时，收缩到所需环节并保留回归。

**依据**： 条件建议、采用判断； 本仓 Skill 配置、Taktile 10-22 单题实验与小修复抽样轨迹； Krupa 消融结果；核实 2026-10-23。

### 完成记录也有维护成本

**原生检查能接收结果，就不只为生成回执再添一层；已有封装则连旧回归一起维护。** Superpowers 修过“测试成功、日志为空却让 helper 失败”的问题；后续同一行修改的作者又证明：只跑新测试仍绿，移除旧保护却会重现原故障。Agent 应保留原始结果、定位是测试失败还是摘要提取失败，人核合并时没有抹掉旧契约。后续补丁仍未合入，不能写成已完成的生产修复；固定链和新版本反例详见[记录](research/2026-10-12-community-source-records.md#p82流程减法与下一次修改)。

### 中文产品实践：先定观察面，再让 Agent 验收

**把用户实际使用的版本和状态写进验收，不只确认界面能用。** 宝玉的BaoCut复盘保留人对产品和黑盒体验的判断；Tw93的Mole维护则把扫描后变化、旧任务晚回和更新是否真正到达列为Agent检查目标。可见交互适合直接试用，不可见状态要有针对性断言；观察不到关键行为时，先补证据再扩大自动接收。

**发行声明、资产与修复效果分开核。** BaoCut一位使用者的两条报告区分了模型内建能力、节点能力和启动时缓存；作者声称1.1.2修复。发行文字仍留“待上传”，后续资产与一致版本清单却已提供DMG。Agent分别核发行现态和对应修复，人确认所需功能在实际获得的版本里成立；本次只核到声明和元数据，修复效果未核；中文原文、时序与未核边界详见[记录](research/2026-10-12-community-source-records.md#p82中文实践与真实交付)。

### 不同作者的实践补充：把新知识交给 Agent，再检查实际产物

**🧪 Skill 优先补版本知识；优化提示前先审评分器。** Starlette 1.0 案例给了领域知识、短需求与 demo；同仓库 DSPy/Datasette 报告出现训练分上升、留出集下降，并暴露“语义上的零”和并列排名误判；完整来源见[案例记录](research/2026-10-12-community-source-records.md#不同作者的实践补充把新知识交给-agent再检查实际产物)。

### Codex 实际开发：需求、纠正与本机验证是不同的工作

**✅ 给清楚的产物与范围，在使用环境验兼容性。** h3o 绑定案例中，人补充不提交上游源码与控制 PR 大小，并实际测试 Python 3.12 成功、3.14 失败；源码却声明 `>=3.8`，坐标注释约 100 米而断言允许约 1.1 公里；2025 年 Codex Cloud 过程表见[h3o 记录](research/2026-10-12-community-source-records.md#codex-实际开发需求纠正与本机验证是不同的工作)。

### 从原型到第二次修改：alchemy-utils 的真实 CSV 改变了什么

**✅ 把实际规模、运行命令与必须保留的语义一起交给 Agent。** 初始引擎边界后来用于 CSV 分批优化；作者报告导入从接近一小时到约 35 秒，但逐批字段并集也让稀疏输入在不同批大小下使用默认值/保留旧值或写 NULL。先确定缺失字段契约，再测跨批失败回滚、schema 推断与默认值并更新旧说明；详见[原研究页](research/2026-10-12-alchemy-utils-evolution.md)。

### 不同作者的后续维护：VibeTunnel 的内存所有权修复

**✅ 跨内存管理模型移植时沿“分配 → 返回 → 最后消费 → 清理”检查一条完整路径。** 公开快照返回已释放的字符串切片；外部贡献者修为 arena 后，还需绑定到真正负责清理的对象。无 upstream 仓库的失败条件成为回归，外部 session/IPC 契约仍可保留；注意精确 head CI 的 Node/Mac/iOS 均 skipped，完整时间线见[原研究页](research/2026-10-12-vibetunnel-maintenance.md)。

### 2026-10-12：当前 Codex 的交付与使用案例

**✅ 将产品承诺变成对应运行状态；🧪 交付失控时先恢复一个可追踪闭环。** Ra & Apep 用原生锚点替代按钮后，对端六场景记录显示无 JS 路径恢复导航；KPI 项目作者却自述做了三四个月仍无可靠应用、不清楚哪个版本权威，宜先核部署提交、走一条跨角色业务路径，再判断修复或平台选择；具体场景与 12 项自检见[案例研究](research/2026-10-12-codex-delivery-cases.md)。

**依据**： Ghostty #8289 维护者反馈、CodexIsland 用户反馈与作者报告、Immich #26070 作者披露、中文产品 BaoCut／Mole 用户与作者报告、DSPy／Datasette AI 生成研究报告、h3o 作者反馈、alchemy-utils 作者耗时、2026-10-12 Codex 项目自述；核实 2026-10-22。

## 仓库级 Agent 就绪度改造清单（Repo Readiness for Agents）

**✅ 把任何存量仓库交给 Coding Agent 提速前，先花 30–60 分钟按这 6 层清单做一次确定性改造——收益远高于反复微调个人系统提示词。** 清单综合自 OpenAI Harness Engineering、Shopify River、Mitchell Hashimoto、Thorsten Ball 与本仓 E1–E6 实证：

```mermaid
flowchart TD
  Repo["存量代码仓库准备大规模接入 Coding Agent"] --> G1["1. 指令与信任加载：AGENTS.md <= 8KB + 隔离 CODEX_HOME / 自有仓 --trust + 禁混放冲突清单"]
  G1 --> G2["2. 单命令离线门禁：零测试 / skip 必败 + 双向已知坏版校准"]
  G2 --> G3["3. 架构不变量即报错：把目录依赖禁令写进 Linter / 结构单测并给出修复提示"]
  G3 --> G4["4. 开发期 SDLC 可读化：暴露结构化日志、Schema 导出与 Playwright 四阶段脚本"]
  G4 --> G5["5. 并发隔离夹具：支持动态端口 / 独立 SQLite 或临时 DB 命名空间，兼容 git worktree"]
  G5 --> G6["6. 高爆炸半径围栏：PreToolUse Hook 锁死迁移与密钥路径 + 人工接管标记退让"]
```

| 改造层 | 立即可照做的仓库改造动作 | 验收判据（怎么确认改到位了） | 常见反例 |
|---|---|---|---|
| **1. 指令预算与客户端加载** | 根目录保留精简 `AGENTS.md`（建议 `<= 8 KiB`，远低于 Codex 默认 `32 KiB` 上限；`CLAUDE.md` 按需引用或写增量），**只写猜不到的构建／测试命令、目录边界与修 bug 必补回归**；CI 非交互运行 `codex exec` 时自有仓传 `--trust`，共享 Runner／第三方仓改用隔离 `CODEX_HOME`（防 `--trust` 永久持久化及 `untrusted` `rc=1`） | 新开无缓存会话跑 `/context` 或加载探针：确认尾部规则未截断，工具定义占比受控（headless 仅开必需工具可降 80% 固定输入，见 [19 §3](19-experiments.md#3-e1固定开销)） | `/init` 生成 30KB 泛泛架构介绍，每轮白烧 token 且挤掉尾部硬红线；插件根混放 `plugin.json` 遮蔽 `.codex-plugin/` |
| **2. 单命令确定性门禁** | 提供一条 60–120 秒内跑完的无外网依赖命令（如 `make check-agent` 或 `python3 scripts/check_offline.py`），**强制拦截 `testsRun == 0`、`skipped > 0` 与补丁空白错误（`git diff --check`）** | 故意注释掉一处核心边界或塞入 `test.skip`，门禁退出码**必须非 0**（防 Porcupine／Aider `#5898` 式假绿，见 [22 §5](22-agent-evaluation.md#passed-true也要读实际执行数)） | `pytest` 未收集到用例或 Jest 含 23 个 skip 仍返回 `0`，Agent 据此直接宣告修复完成 |
| **3. 架构不变量转可执行报错** | 把经常在 Code Review 里重复口头纠正的规范（如“UI 层不得直连 DB”“新接口必配 schema 校验”“禁止明文厂商 API 密钥或本机绝对路径”）写成 AST／正则单测，**报错文本直接打印修复指引** | Agent 违规引入跨层 import 时，首次自检即收到带修复指引的精确 `file:line` 退出码 `1`，无需等到人工 PR 评审才打回 | 把 50 条代码风格禁令全塞进 Markdown 文档，长会话压缩后模型忘得一干二净 |
| **4. 开发期 SDLC 状态可读化** | 提供一键导出当前 DB Schema、最近一次服务启动结构化错误日志（JSONL）、本地健康检查探针与 Playwright 四阶段回归脚本，让 Agent 看得见运行态真相 | Agent 排障时能直接通过只读命令读取精确栈帧、SQL 计划或水合前 DOM 状态，不再靠盲猜重写整个模块 | 日志藏在外部受限控制台或只有一张截屏，Agent 看不见真实报错就开始凭空捏造接口 |
| **5. 隔离夹具与并发 Worktree 就绪** | 消除测试里写死的固定端口号（改用 `:0` 动态分配或环境变量偏移）、写死的全局临时库路径与共享 Redis 库号；提供幂等种子脚本 | 同一机器同时开 2 个 `git worktree` 并行跑测试互不抢端口、不串脏数据；确实无法隔离的重型集成验证显式标明顺序锁（借 Shopify River 经验） | 并行开 3 个 Agent 共享同一本地端口与数据库，测试随机红绿导致 Agent 误删正确业务代码 |
| **6. 高爆炸半径围栏与接管契约** | 将生产部署配置、鉴权核心、计费逻辑、数据库破坏性迁移与评测基准目录放入确定性路径保护 Hook（见 [06](06-hooks-and-guardrails.md) 与 [19 §10](19-experiments.md#10-e6路径-hook-的确定性回归)）；后台自动维护遇到人工 push 接管或 `git merge-tree` 冲突立即停写交接 | 向保护路径管道灌入伪造编辑 JSON（含 `../` 别名与非法 JSON），Hook 稳定返回非 0 拒绝；主干滑动后旧 SHA 收据自动作废 | 仅在提示词里写“请勿修改测试和迁移文件”，结果模型为求全绿直接删改测试断言 |

### 可直接拷入新项目的三件最小就绪度脚手架

**1）高信噪比 `AGENTS.md` 黄金骨架（`<= 1.5 KiB`，只放模型自己猜不到的硬契约）**

```markdown
# Project Agent Contract

## Verification Gates (Run before claiming completion)
- Unit & architecture checks: `PYTHONPATH=src python3 -m unittest discover -s tests -v`
- Frontend multi-stage E2E (when `src/ui/` changes): `npx playwright test tests/e2e/`
- Patch hygiene: `git diff --check` (zero skipped tests and exit code 0 required)

## Bug-Fix & Regression Rule
- Every bug fix MUST include a regression test that fails on the unfixed code and passes after the fix.
- Never delete, weaken, or mark existing assertions `skip` / `fixme` to turn CI green.

## High-Blast-Radius Boundaries (Human approval required before editing)
- `migrations/**`, `src/auth/session_core.py`, `.github/workflows/**`, and `tests/eval_fixtures/**`.
- Preserve any pre-existing dirty files in the worktree; do not bundle unrelated formatting diffs.
```

**2）架构分层不变量 AST 检查器示例（`scripts/check_arch_invariants.py`，报错即教学）**

OpenAI Harness Engineering 的高杠杆技巧之一，是让失败断言的报错字符串**直接写出替代调用路径**，使 Agent 在一轮内自我纠正：

```python
#!/usr/bin/env python3
"""Enforce layered architecture invariants (Python AST + JS/TS ESM/CJS) with actionable remediation messages."""
from __future__ import annotations
import argparse, ast, json, os, re, sys, tempfile
from pathlib import Path

FORBIDDEN_UI_IMPORTS = {
  "psycopg", "psycopg2", "sqlalchemy", "sqlite", "sqlite3", "pymongo",
  "aiosqlite", "asyncpg", "aiomysql", "pymysql", "motor", "peewee", "tortoise",
  "pg", "mysql", "mysql2", "better-sqlite3", "node:sqlite", "bun:sqlite", "sql.js",
  "mongodb", "mongoose", "typeorm", "knex", "kysely", "drizzle-orm",
  "prisma", "@prisma/client", "@libsql/client", "@neondatabase/serverless",
}
IGNORED_DIRS = {
  ".venv", "venv", "__pycache__", ".git", "node_modules", "dist", "build",
  ".svelte-kit", ".turbo", ".next", ".cache", "coverage",
}
PY_EXTS = {".py"}
JS_EXTS = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".mts", ".cts"}
SFC_EXTS = {".svelte", ".vue"}
SFC_SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.I | re.S)
JS_STMT_IMPORT_RE = re.compile(
  r"""\b(?P<kw>import|export)\s+(?:(?P<clause>(?:type\s+(?!from\b))?(?:\*\s*(?:as\s+[A-Za-z_$][\w$]*)?|[A-Za-z_$][\w$]*(?:\s*,\s*(?:\{[^};'"]*\}|\*\s*as\s+[A-Za-z_$][\w$]*))?|\{[^};'"]*\}))\s+from\s*)?['"`](?P<spec>[^'"`${\r\n]+)['"`]""",
  re.S,
)
JS_DYN_IMPORT_RE = re.compile(
  r"""(?:(?<!\.)\b(?:require|import|getBuiltinModule)|(?<!\.)\bprocess\s*\.\s*getBuiltinModule)\s*\(\s*['"`](?P<spec>[^'"`${\r\n]+)['"`]\s*\)""",
  re.S,
)
REGEX_PREFIX_PUNCT = {"", "(", "[", "{", ",", ";", ":", "=", "?", "!", "&", "|", "^", "~", "+", "-", "*", "%"}
REGEX_PREFIX_KW = {"return", "throw", "case", "delete", "void", "typeof", "in", "instanceof", "new", "yield", "await", "of"}


def _try_scan_js_regex(source: str, start: int, prev_tok: str) -> int | None:
  if prev_tok not in REGEX_PREFIX_PUNCT and prev_tok not in REGEX_PREFIX_KW:
    return None
  n = len(source)
  j = start + 1
  in_class = False
  while j < n:
    c = source[j]
    if c in "\r\n":
      return None
    if c == "\\":
      if j + 1 >= n or source[j + 1] in "\r\n":
        return None
      j += 2
      continue
    if c == "[":
      in_class = True
    elif c == "]" and in_class:
      in_class = False
    elif c == "/" and not in_class:
      k = j + 1
      while k < n and source[k].isalpha():
        k += 1
      return k
    j += 1
  return None


def _scrub_js_comments(source: str) -> str:
  out: list[str] = []
  i, n = 0, len(source)
  quote = ""
  tpl_braces: list[int] = []
  prev_tok = ""
  while i < n:
    ch = source[i]
    if quote:
      if quote == "`" and ch == "$" and i + 1 < n and source[i + 1] == "{":
        out.append("${")
        tpl_braces.append(1)
        quote = ""
        prev_tok = "{"
        i += 2
        continue
      out.append(ch)
      if ch == "\\" and i + 1 < n:
        out.append(source[i + 1])
        i += 2
        continue
      if ch == quote:
        quote = ""
        prev_tok = '"'
      i += 1
      continue
    if tpl_braces:
      if ch == "{":
        tpl_braces[-1] += 1
      elif ch == "}":
        tpl_braces[-1] -= 1
        if tpl_braces[-1] == 0:
          tpl_braces.pop()
          out.append("}")
          quote = "`"
          i += 1
          continue
    if ch in ("'", '"', "`"):
      quote = ch
      out.append(ch)
      i += 1
      continue
    if ch == "/" and i + 1 < n and source[i + 1] == "/":
      i += 2
      while i < n and source[i] != "\n":
        i += 1
      continue
    if ch == "/" and i + 1 < n and source[i + 1] == "*":
      i += 2
      while i < n:
        if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
          out.append("  ")
          i += 2
          break
        out.append("\n" if source[i] == "\n" else " ")
        i += 1
      continue
    if ch == "/":
      re_end = _try_scan_js_regex(source, i, prev_tok)
      if re_end is not None:
        out.append(" " * (re_end - i))
        prev_tok = "/re/"
        i = re_end
        continue
    if ch.isalpha() or ch in ("_", "$"):
      j = i + 1
      while j < n and (source[j].isalnum() or source[j] in ("_", "$")):
        j += 1
      word = source[i:j]
      out.append(word)
      prev_tok = word
      i = j
      continue
    if not ch.isspace():
      prev_tok = ch
    out.append(ch)
    i += 1
  return "".join(out)


def _extract_sfc_scripts_aligned(source: str) -> str:
  chunks: list[str] = []
  last = 0
  for m in SFC_SCRIPT_RE.finditer(source):
    chunks.append("\n" * source[last : m.start(1)].count("\n"))
    chunks.append(m.group(1))
    last = m.end(1)
  chunks.append("\n" * source[last:].count("\n"))
  return "".join(chunks)


def _is_ts_type_only_clause(clause: str | None) -> bool:
  if not clause:
    return False
  c = clause.strip()
  if re.match(r"^type\s+(?:\*|\{|[A-Za-z_$][\w$]*\s*$)", c, re.S):
    return True
  m_brace = re.fullmatch(r"\{([^}]*)\}", c, re.S)
  if not m_brace:
    return False
  items = [it.strip() for it in m_brace.group(1).split(",") if it.strip()]
  return bool(items) and all(re.match(r"^type\s+\S+", it) for it in items)


def _is_link_or_junction(path: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return path.is_symlink() or bool(is_junc and is_junc(path))


def _const_str(node: ast.AST | None) -> str | None:
  if isinstance(node, ast.Constant) and isinstance(node.value, str):
    return node.value
  if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
    left, right = _const_str(node.left), _const_str(node.right)
    if left is not None and right is not None:
      return left + right
  return None


def _dynamic_import_target(node: ast.Call) -> str | None:
  func = node.func
  is_import_call = (
    (isinstance(func, ast.Name) and func.id in {"__import__", "import_module"})
    or (isinstance(func, ast.Attribute) and func.attr == "import_module")
  )
  if not is_import_call:
    return None
  if node.args:
    return _const_str(node.args[0])
  for kw in node.keywords:
    if kw.arg == "name":
      return _const_str(kw.value)
  return None


def _matches_forbidden(
  spec: str,
  base_forbidden: set[str],
  extra_forbidden: set[str],
  *,
  is_relative: bool = False,
) -> str | None:
  active = extra_forbidden if is_relative else (base_forbidden | extra_forbidden)
  if not active:
    return None
  raw = spec.strip()
  if not raw:
    return None
  if raw in active:
    return raw
  clean = raw.lstrip("./")
  if not clean:
    return None
  if clean in active:
    return clean
  if clean.startswith(("node:", "bun:")) and clean.split(":", 1)[1] in active:
    return clean
  parts = [p for p in re.split(r"[./]", clean) if p]
  if parts and parts[0] in active:
    return parts[0]
  if len(parts) >= 2 and f"{parts[0]}/{parts[1]}" in active:
    return f"{parts[0]}/{parts[1]}"
  return next((seg for seg in parts if seg in active), None)


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _has_link_ancestor(raw_p: Path) -> bool:
  for cand in (raw_p, raw_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        return True
  return False


def check_ui_layer(
  root: Path,
  ui_rel_dir: str = "src/ui",
  extra_forbidden: set[str] | None = None,
  service_dir: str = "src/services/",
  allow_empty: bool = False,
) -> tuple[list[str], int]:
  abs_root = Path(os.path.abspath(str(root)))
  if _has_link_ancestor(abs_root) or not abs_root.is_dir():
    raise FileNotFoundError(f"Repository root invalid or symlinked: {root}")
  root_res = abs_root.resolve()
  raw_ui = root / ui_rel_dir
  cur = root
  for part in Path(ui_rel_dir).parts:
    if part in ("", "."):
      continue
    if part == "..":
      raise ValueError(f"--ui-dir must stay inside --root without '..': {ui_rel_dir}")
    cur = cur / part
    if _is_link_or_junction(cur):
      raise ValueError(f"--ui-dir traverses symlink or junction: {cur}")
  if not raw_ui.is_dir():
    raise FileNotFoundError(f"UI directory not found: {raw_ui} (pass --root / --ui-dir)")
  if not raw_ui.resolve().is_relative_to(root_res):
    raise ValueError(f"UI directory escapes repository root: {raw_ui}")

  extra_set = {m.strip() for m in (extra_forbidden or set()) if m.strip()}
  base_set = set(FORBIDDEN_UI_IMPORTS)
  found: list[tuple[str, int, str]] = []
  source_files: list[Path] = []
  stack = [raw_ui]
  while stack:
    d = stack.pop()
    for entry in sorted(os.scandir(d), key=lambda e: e.name):
      p = Path(entry.path)
      if entry.name in IGNORED_DIRS:
        continue
      rel_p = p.relative_to(root).as_posix()
      if _is_link_or_junction(p):
        found.append((rel_p, 1, f"{rel_p}:1: SYMLINK_ESCAPE '{rel_p}' inside UI layer is prohibited."))
        continue
      if entry.is_dir(follow_symlinks=False):
        stack.append(p)
      elif entry.is_file(follow_symlinks=False) and p.suffix.lower() in (PY_EXTS | JS_EXTS | SFC_EXTS):
        source_files.append(p)

  for src_file in sorted(source_files):
    rel = src_file.relative_to(root).as_posix()
    try:
      source = src_file.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
      found.append((rel, 1, f"{rel}:1: PARSE_ERROR (UnicodeDecodeError): {exc}"))
      continue
    if src_file.suffix.lower() in PY_EXTS:
      try:
        tree = ast.parse(source, filename=rel)
      except SyntaxError as exc:
        lineno = getattr(exc, "lineno", None) or 1
        found.append((rel, lineno, f"{rel}:{lineno}: PARSE_ERROR (SyntaxError): {exc}"))
        continue
      for node in ast.walk(tree):
        mod_entries: list[tuple[str, bool]] = []
        if isinstance(node, ast.ImportFrom):
          is_rel = (node.level or 0) > 0
          if node.module:
            mod_entries.append((node.module, is_rel))
          if is_rel:
            mod_entries.extend((alias.name, True) for alias in node.names if alias.name != "*")
        elif isinstance(node, ast.Import):
          mod_entries = [(alias.name, False) for alias in node.names]
        elif isinstance(node, ast.Call):
          dyn = _dynamic_import_target(node)
          if dyn:
            mod_entries = [(dyn, dyn.startswith("."))]
        for mod, is_rel in mod_entries:
          hit = _matches_forbidden(mod, base_set, extra_set, is_relative=is_rel)
          if hit:
            found.append((
              rel,
              node.lineno,
              f"{rel}:{node.lineno}: FORBIDDEN_DIRECT_DB_IMPORT '{mod}' in UI layer. "
              f"FIX: call service interfaces in '{service_dir}' instead of importing '{hit}' directly.",
            ))
    else:
      js_body = _extract_sfc_scripts_aligned(source) if src_file.suffix.lower() in SFC_EXTS else source
      scrubbed = _scrub_js_comments(js_body)
      js_candidates: list[tuple[int, str]] = []
      for m in JS_STMT_IMPORT_RE.finditer(scrubbed):
        if m.group("kw") == "export" and not m.group("clause"):
          continue
        if _is_ts_type_only_clause(m.group("clause")):
          continue
        js_candidates.append((m.start(), m.group("spec").strip()))
      for m in JS_DYN_IMPORT_RE.finditer(scrubbed):
        js_candidates.append((m.start(), m.group("spec").strip()))
      for pos, spec in sorted(js_candidates, key=lambda it: it[0]):
        is_rel_js = spec.startswith(("./", "../", "/"))
        hit = _matches_forbidden(spec, base_set, extra_set, is_relative=is_rel_js)
        if hit:
          lineno = scrubbed.count("\n", 0, pos) + 1
          found.append((
            rel,
            lineno,
            f"{rel}:{lineno}: FORBIDDEN_DIRECT_DB_IMPORT '{spec}' in UI layer. "
            f"FIX: call service interfaces in '{service_dir}' instead of importing '{hit}' directly.",
          ))

  if not source_files and not found and not allow_empty:
    raise ValueError(f"ZERO_SOURCE_FILES_SCANNED under '{ui_rel_dir}' (pass --ui-dir to a non-empty Python/JS/TS directory)")
  found.sort(key=lambda item: (item[0], item[1], item[2]))
  return [msg for _, _, msg in found], len(source_files)


def _run_selftest() -> int:
  with tempfile.TemporaryDirectory(prefix="arch_inv_st_") as td:
    root = Path(td).resolve()
    ui = root / "src" / "ui"
    ui.mkdir(parents=True)
    (ui / "motor.svelte").write_text("<script>export let k = 1</script>\n", encoding="utf-8")
    (ui / "App.svelte").write_text(
      '<script lang="ts">\n'
      'import Motor from "./motor.svelte"\n'
      'export type UserId = string\n'
      'const G = "packages/*" && /\\/*/g.test("/*")\n'
      'import { DatabaseSync } from "node:sqlite"\n'
      'const E = "*/"\n'
      'const lazy = () => import(`drizzle-orm`)\n'
      'const bi = process.getBuiltinModule("sqlite")\n'
      'import type { InferSelectModel } from "drizzle-orm"\n'
      '</script>\n',
      encoding="utf-8",
    )
    errs, cnt = check_ui_layer(root, "src/ui")
    if cnt != 2 or len(errs) != 3 or ":5:" not in errs[0] or ":7:" not in errs[1] or ":8:" not in errs[2]:
      raise RuntimeError(f"arch selftest failed: cnt={cnt}, errs={errs}")
  print(json.dumps({"selftest": "passed", "checks": 4}))
  return 0


def main(argv: list[str] | None = None) -> int:
  parser = argparse.ArgumentParser(description="Check UI-layer architecture invariants.")
  parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory")
  parser.add_argument("--ui-dir", default="src/ui", help="Relative path to UI layer directory")
  parser.add_argument("--forbid", action="append", default=[], help="Additional forbidden DB/storage module names (repeatable or comma-separated)")
  parser.add_argument("--service-dir", default="src/services/", help="Service layer path shown in remediation hints")
  parser.add_argument("--allow-empty", action="store_true", help="Allow 0 source files without failing")
  parser.add_argument("--json", action="store_true", help="Emit single-document JSON report to stdout")
  parser.add_argument("--selftest", action="store_true", help="Run offline deterministic parser self-tests")
  args = parser.parse_args(argv)
  if args.selftest:
    return _run_selftest()
  extra = {part.strip() for item in args.forbid for part in item.split(",") if part.strip()}
  try:
    errs, count = check_ui_layer(args.root, args.ui_dir, extra_forbidden=extra, service_dir=args.service_dir, allow_empty=args.allow_empty)
  except (FileNotFoundError, ValueError) as exc:
    if args.json:
      print(json.dumps({"ok": False, "error": str(exc), "scanned_files": 0, "violations": []}, ensure_ascii=False))
    else:
      print(f"CONFIG_ERROR: {exc}", file=sys.stderr)
    return 2
  if args.json:
    print(json.dumps({"ok": not errs, "scanned_files": count, "violations": errs}, ensure_ascii=False, indent=2))
    return 1 if errs else 0
  if errs:
    print("\n".join(errs), file=sys.stderr)
    return 1
  print(f"Architecture invariants passed ({count} files scanned).")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
```

> **实测依据**：[`docs/research/2026-12-12-arch-invariants-checker-trial.md`](research/2026-12-12-arch-invariants-checker-trial.md)（核实 2026-12-12）、[多端准入跨模块实测](research/2026-12-17-multiclient-onboarding-hooks-and-governance-oss-trial.md)（核实 2026-12-17）、[内联脚本 `.svelte`/`.vue` SFC 五仓实测](research/2026-12-18-inline-guide-monorepo-control-plane-tree-receipt-and-sfc-oss-trial.md)与[无分号 `export type`／词法注释／相对路径五仓实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)。

**3）5 分钟本地仓库 Agent 就绪度只读体检命令（仓库根或任意 Monorepo 子包目录均可执行）**

```bash
set -eu
top="$(git rev-parse --show-toplevel)"
rel="$(git rev-parse --show-prefix)"

echo "1) 指令文件体积预算检查 (按宿主有效加载链去重累计，建议 < 16384 B，Codex 默认上限 32768 B):"
codex_bytes=0
claude_bytes=0
gemini_bytes=0
cur="$top"
chain=("$top")
if [ -n "$rel" ]; then
  IFS='/' read -r -a parts <<< "${rel%/}"
  for seg in "${parts[@]}"; do
    [ -n "$seg" ] || continue
    cur="$cur/$seg"
    chain+=("$cur")
  done
fi
py_bin=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
    py_bin="$cand"
    break
  fi
done
for d in "${chain[@]}"; do
  for cp in .claude .gemini .codex .cursor .hooks .github .agents .kiro AGENTS.override.md AGENTS.md CLAUDE.md .claude/CLAUDE.md CLAUDE.local.md GEMINI.md .gemini/GEMINI.md .github/copilot-instructions.md; do
    if [ -L "$d/$cp" ]; then
      echo "[ERROR] 拒绝软链指令或控制面路径: $d/$cp" >&2
      exit 2
    fi
  done
done
if [ -n "$py_bin" ]; then
  "$py_bin" -B - "${chain[@]}" <<'PY' || exit 2
import os, pathlib, sys
NAMES = (".claude", ".gemini", ".codex", ".cursor", ".hooks", ".github", ".agents", ".kiro",
         "AGENTS.override.md", "AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md",
         "GEMINI.md", ".gemini/GEMINI.md", ".github/copilot-instructions.md")
is_j = getattr(os.path, "isjunction", lambda _: False)
for raw_d in sys.argv[1:]:
  base = pathlib.Path(raw_d)
  for rel_p in NAMES:
    p = base / rel_p
    if p.is_symlink() or is_j(str(p)):
      print(f"[ERROR] 拒绝软链或 NTFS Junction 控制面路径: {p}", file=sys.stderr)
      sys.exit(2)
PY
fi
for d in "${chain[@]}"; do
  for f in AGENTS.override.md AGENTS.md CLAUDE.md .claude/CLAUDE.md CLAUDE.local.md GEMINI.md .gemini/GEMINI.md; do
    if [ -f "$d/$f" ]; then
      sz=$(wc -c < "$d/$f" | tr -d '[:space:]')
      printf "  %8s %s\n" "$sz" "${d#"$top"}/$f"
    fi
  done
  for cf in AGENTS.override.md AGENTS.md CLAUDE.md; do
    if [ -f "$d/$cf" ]; then
      csz=$(wc -c < "$d/$cf" | tr -d '[:space:]')
      codex_bytes=$((codex_bytes + csz))
      break
    fi
  done
  for gf in GEMINI.md .gemini/GEMINI.md; do
    if [ -f "$d/$gf" ]; then
      gsz=$(wc -c < "$d/$gf" | tr -d '[:space:]')
      gemini_bytes=$((gemini_bytes + gsz))
    fi
  done
  has_claude=0; imports_agents=0
  for lf in CLAUDE.md .claude/CLAUDE.md CLAUDE.local.md; do
    if [ -f "$d/$lf" ]; then
      has_claude=1
      lsz=$(wc -c < "$d/$lf" | tr -d '[:space:]')
      claude_bytes=$((claude_bytes + lsz))
      grep -Eq '^[[:space:]]*@(\./)?AGENTS\.md([[:space:]]|$)' "$d/$lf" 2>/dev/null && imports_agents=1 || true
    fi
  done
  if [ "$has_claude" -eq 0 ] && [ -f "$d/AGENTS.md" ]; then
    asz=$(wc -c < "$d/AGENTS.md" | tr -d '[:space:]')
    claude_bytes=$((claude_bytes + asz))
  elif [ "$imports_agents" -eq 1 ] && [ -f "$d/AGENTS.md" ]; then
    asz=$(wc -c < "$d/AGENTS.md" | tr -d '[:space:]')
    claude_bytes=$((claude_bytes + asz))
  fi
done
total_bytes=$(( codex_bytes > claude_bytes ? codex_bytes : claude_bytes ))
total_bytes=$(( gemini_bytes > total_bytes ? gemini_bytes : total_bytes ))
echo "CODEX_INSTRUCTION_BYTES=${codex_bytes}"
echo "CLAUDE_INSTRUCTION_BYTES=${claude_bytes}"
echo "GEMINI_INSTRUCTION_BYTES=${gemini_bytes}"
echo "TOTAL_INSTRUCTION_BYTES=${total_bytes}"

echo "2) Git 工作区／暂存区空白与未跟踪冲突标记干净度:"
check_ws() {
  local out line rel_f rest ln real_err="" skip_plus=0
  out="$("$@")" && return 0
  while IFS= read -r line; do
    line="${line%$'\r'}"
    if [ "$skip_plus" -eq 1 ]; then
      skip_plus=0
      case "$line" in +*) continue ;; esac
    fi
    case "$line" in
      *.md:*": leftover conflict marker"|*.rst:*": leftover conflict marker")
        rel_f="${line%%:*}"; rest="${line#*:}"; ln="${rest%%:*}"
        if sed -n "${ln}p" "$top/$rel_f" 2>/dev/null | tr -d '\r' | grep -Eq '^={7,}$' \
           && ! grep -Eq '^(<{7}( |$)|\|{7}( |$)|>{7}( |$))' "$top/$rel_f" 2>/dev/null; then
          skip_plus=1; continue
        fi ;;
    esac
    [ -n "$line" ] && real_err="${real_err}${line}"$'\n'
  done <<< "$out"
  [ -z "$real_err" ] || { printf '%s' "$real_err" >&2; exit 2; }
}
check_ws git -C "$top" diff --check
check_ws git -C "$top" diff --cached --check
conflict_hits=""
while IFS= read -r -d '' uf; do
  if [ -f "$top/$uf" ] && grep -Iq . "$top/$uf" 2>/dev/null && grep -nE '^(<{7}( |$)|\|{7}( |$)|>{7}( |$))' "$top/$uf" >/dev/null 2>&1; then
    conflict_hits="${conflict_hits}  conflict marker in untracked: ${uf}\n"
  fi
done < <(git -C "$top" ls-files --others --exclude-standard -z)
if [ -n "$conflict_hits" ]; then
  printf "%b" "$conflict_hits" >&2
  exit 1
fi

echo "3) 排查测试中潜藏的 skip / fixme / todo / xit 假绿温床:"
skip_out="$(git -C "$top" -c core.quotepath=false grep -nE '(@unittest\.skip(If|Unless)?|@pytest\.mark\.skip(if)?|\b(test|it|describe)\.(skip|fixme|todo)\b|\b(xit|xtest|xdescribe)\b)' -- ':(glob)**/*test*' ':(glob)**/*spec*' ':(glob)tests/**' ':(glob)test/**' 2>/dev/null || true)"
if [ -n "$skip_out" ]; then
  printf '%s\n' "$skip_out" | sed -n '1,20p'
else
  echo "未发现显式 skip 标记"
fi

echo "4) 排查写死固定回环端口导致多 worktree 并发互踩的高频位置:"
port_out="$(git -C "$top" -c core.quotepath=false grep -nE '(localhost|127\.0\.0\.1):(3000|4173|5173|5432|6379|8000|8080)\b' -- ':(glob)**/*test*' ':(glob)**/*spec*' ':(glob)**/scripts/**' ':(glob)**/playwright*' ':(glob)**/vite.config.*' 2>/dev/null || true)"
if [ -n "$port_out" ]; then
  printf '%s\n' "$port_out" | sed -n '1,15p'
else
  echo "未发现明显写死测试端口"
fi
```

## 8. 来源与阅读范围

### 项目固定快照

**代表性开源工作流项目的固定 SHA、README／Skill 原文与读取范围** 统一保存在[项目来源表](research/2026-10-12-community-source-records.md#项目固定快照)；单个案例的版本与运行归属在各自研究页。

### 技术社区原帖

**社区实践者提交的具体 issue、PR、工程博客和实战清单** 清单详见[原帖清单](research/2026-10-12-community-source-records.md#技术社区原帖)及 [11 社区脉搏](11-community-pulse.md#2026-下半年高信号工程共识与真实翻车反例)。

**依据**： 代表项目固定文件； 社区原帖与 2026 下半年工程复盘清单；核实 2026-12-08。

## 9. 下一轮怎么继续探索

**沿具体缺口或有依据的质量目标追下一次变更。** 比较原生、单项改造与完整流程时，保留必要行为，分别记录目标质量、总费用、实际等待与人工审查／返工；对新增 `AGENTS.md` 规则或门禁改造，按 [22 评估协议](22-agent-evaluation.md) 做同题对照，无净收益即撤回。已有 pi-trim 离线复算，其他候选和未覆盖范围详见[来源记录](research/2026-10-12-community-source-records.md#9-下一轮怎么继续探索)。

**依据**： 研究建议； pi-trim 离线复算；核实 2026-12-08。
