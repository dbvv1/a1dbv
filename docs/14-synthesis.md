# 14 · 深度分析：AI Coding 的底层规律与决策框架

> 本篇按“现象 → 机制 → 推论 → 边界”梳理判断框架，推翻条件见末节；代际状态见 [00](00-state-of-ai-coding.md#30-秒结论)，历史核实范围见[记录](research/2026-10-10-audit.md#14-综合页历史核实范围)。

<a id="0-一句话版本"></a>
<a id="0-30-秒结论先交付一个可验收的改动"></a>

## 0. 30 秒结论：按任务选入口，交付到可继续修改

**目标清楚、能读真实结果、操作已授权，就交给一个有能力的 Agent 连续实现、自验；只在缺决定或缺反馈的地方加步骤。** 当前可用模型、推理投入与成本按[模型选路](02-models-and-cost.md)判断，本页不再重复某一代的启动命令。

| 现在缺什么 | 交给 Agent 什么 | 凭什么接收 |
|---|---|---|
| 目标与兼容要求清楚 | 交[简短任务说明](07-workflows.md#35-给完整任务让反馈决定下一步)：结果、关键事实、交付；让它沿实际调用实现 | 原来失败的输入现在得到预期结果，受影响的既有调用仍正常 |
| 接口或数据迁移有不能猜的契约 | 先只读调查旧接口和实际使用方，只把会改结果的未决问题交人决定 | 给出取舍后再实现；计划不是交付 |
| 布局或交互只有使用时才能判断 | 做一份可撤回样品，让 Agent 在目标版本走这条路径，并据反馈修改 | 看目标屏幕上的可读性、操作与反馈；构建成功不能代替体验 |

只有授权、反馈或恢复不够时才收紧对应动作，不必把整项拆成人工审批。要判断一次成功能否延续到维护，再给一次真正的后续修改，核旧行为是否仍能用。详见[自主权与接收](#71-这个任务该给-agent-多大自主权)和[按任务验收](15-task-playbooks.md)。

<a id="当前最高水平与本页修订"></a>

## 比较依据：按缺口接具体做法

下文是面向真实开发的综合判断，而非一套必须跑完的流程。近期最能改变原先选择的证据集中在[五个知识模块](research/frontier/README.md)，单篇的原始数字、限制与核实日期在那里保留；本库尚未完成的同题工作流对照不升为新默认。

| 你在决定什么 | 思路转变与当前依据 |
|---|---|
| 如何提高一次执行的质量 | 从要求模型多自查，转向[让它直接观察应用状态、操作结果或独立参考](research/frontier/runtime-verification.md)；看不到反馈就先补真实入口。 |
| 是否要更多提示、Skill、规则 | 从规定过程，转向给[会改变实现的事实、领域选择与可用反馈](research/frontier/task-and-context.md)；已完成的机械操作不必再写成长流程。 |
| 模型、effort、编排怎么选 | 从榜单最高或单价最低，转向[真实任务的完成质量、总投入与必要行为保留](research/frontier/models-and-evals.md)。 |
| 多人如何更快交付 | 从并发数与生成速度，转向[独立工作、可审产物和真正接收](research/frontier/coordination.md)。 |
| 怎样让产品及工程持续变好 | 从短期实现数量，转向[外部承诺、后续修改与真实消费](research/frontier/maintenance.md)；原型、正式交付、使用价值各自判断。 |

## 1. 规律一：验证覆盖与自主权分开判断

**按现有检查的覆盖范围决定反馈方式与人的介入点：能检出目标缺陷的检查直接复用，只补覆盖缺口；未知的业务与兼容契约先澄清，布局与手感先做可撤回样品。**

### 现象与机制

可靠反馈使 Agent 能自主纠错，但**能跑检查、检查能判错、通过后能交付**并非同一件事。Shopify 将跨语言迁移反馈从约 40 分钟缩短到不到一秒，借助的是旧生产实现的行为规格而不是更多提示；Berkeley 三种计算方法一致却共享错误，一项数值仍偏约 12%。因此共同前提出错时，重复同源自检无法补足独立证据。Claude Code 团队进一步将生产事故转为与具体 diff 匹配的验证，才对评审本身做漏报、误报的对照。普通小任务只需能判错的现有反馈。

**依据（一手）：** [Shopify 迁移](research/frontier/readings/shopify-renderer.md)、[Berkeley 的裁判反例](research/frontier/readings/berkeley-independent-verification.md)、[Claude Code 验证](research/frontier/readings/claude-code-verification.md)；已读外部实践与研究，未做本仓流程对照。

### 推论：按当前检查覆盖选择反馈

| 验证方式 | 任务例子 | 怎么用 |
|---|---|---|
| **即时、可程序检查** | 编译、类型检查、lint、格式 | 自动检查，确认实际执行和覆盖 |
| **秒级、覆盖有限** | 单元测试、属性测试、golden file 对比 | 自动迭代 + 独立验收，不能据全绿直接上线 |
| **分钟级、集成验证** | 集成测试、E2E、基准测试、无头模拟 | 验证整合结果，审查测试与风险边界 |
| **有噪声** | 性能、UI 截图、Agent 当裁判 | 结合重复测量、校准与人工判断 |
| **长期才显现** | 可维护性、架构、API 设计 | 补未定契约，按风险评审，并观察后续真实修改 |
| **依赖人的目标和偏好** | 产品方向、游戏乐趣、美术风格 | 人定义目标并验收，AI 辅助探索 |

**两条行动原则**：
1. **复用能检出目标缺陷的检查，只补覆盖缺口**：类型／契约检查不变量，golden file 核输出，lint 错误说明原因；保留必要设计依据。游戏先复用测试与操作入口，再补状态观察，见 [game-dev/02](../domains/game-dev/02-verification-and-playtesting.md#4-如何验证第二次修改给已有动作加入暂停菜单)。
2. **按未知选择人的介入时机**：不可猜的业务与兼容契约先澄清；布局、手感先做可撤回样品。两者都保留实施后反馈，已有测试不能替代授权、兼容或维护判断，见 [07](07-workflows.md#30-秒先解决哪一种不确定性)、[09](09-review-and-quality.md)。

### 边界

SWE-Marathon 与 Frontier Code 用复合奖励、变异测试或 diff 裁判度量可维护性；这些不能替代真实后续修改和独立接收。历史上 [Anthropic 编译器](https://www.anthropic.com/engineering/building-c-compiler) 在大量自测后仍有兼容与性能问题，[METR 维护者研究](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) 也提示测试通过不等于可合并。[Dex 软件工厂复盘](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md) 的长期质量解释仍为个案假设；[Lilian Weng](https://lilianweng.github.io/posts/2026-07-04-harness/) 的自我改进循环强调可度量反馈。上述历史来源原核 2026-10-23，更多比较见 [09](09-review-and-quality.md#3-给自己的-ai-配置做评估)。

## 2. 规律二：按任务选择预先提供与按需获取

**把会改变行动的稳定知识预先写成项目文档，低频细节按需读取；机械约束优先复用实际执行的检查或边界，并让信息可审计、可失效。**

### 现象与机制

**增加必要信息，减少替模型重复思考的指令。** Senior SWE-bench 的五模型、30 任务指导子集显示，补诊断与设计线索平均提高正确性 24.6 个百分点；ArchUnitTS 的三个 TS 项目中，预定义可见架构规则的新增违规票数从无规则 6/96 降为仅文字、仅测试、两者并用各 0/96。精确设计约定能直接改变 Agent 选路，并非必须机械执行才有价值；未编码的结构边界仍可能被违反。若强模型已有可靠事实、原生入口与可靠反馈，长流程才可能变成额外阅读与工具往返。

历史 Python 任务研究、[本仓 E3](19-experiments.md#4-e3指令文件长短) 和旧 Systima 测量都提醒指令会增加投入，但长度、内容、缓存与计费是不同变量；详情见 [03 指令研究](03-context-engineering.md#22-指令文件到底有没有用研究证据) 和 [02 当前成本](02-models-and-cost.md)。按需获取也有查找代价，判断应比较完成整项真实任务，而非仅比较常驻 token 数。

**依据（一手外部受控研究）：** [Senior SWE-bench](research/frontier/readings/senior-swe-bench.md)、[ArchUnitTS 四臂](research/frontier/readings/archunit-prose-vs-executable.md)。非当前一代所有模型的对照，不将小样本零违规视为架构总能守住的保证。

### 推论
1. **写会改变行动的项目知识**：命令、设计原因、关键边界和易找错入口值得保留；重复目录树与易变配置会增加维护，见 [03](03-context-engineering.md#2-指令文件claudemd--agentsmd--规则文件)。
2. **低频细节按需读，必要入口先提供**：核实际发现与加载规则，不能仅因 MCP 或 CLI 就断定更省，见 [03](03-context-engineering.md#21-各工具的加载规则一手)、[04](04-mcp.md#2-mcp-vs-cli按任务与调用路径选择)。
3. **信息应可审计、可失效、范围正确**：文档与数据库都能评审、回滚，也都可能陈旧。Codex PR #18982 合并了 git-backed 记忆整理实现，但首次发布版本未核实，也不证明质量收益。稳定约定优先落到文档／检查，自动经验记忆另做对照，见 [03](03-context-engineering.md#41-先区分三种干预)。

4. **机械约束优先复用实际覆盖的执行边界或检查，必要说明仍保留**：

| 层 | 例子 | 什么时候生效 | 可靠性 | 上下文成本 |
|---|---|---|---|---|
| 环境 | 沙箱、出网白名单、只读凭证、适用产品的预算限制 | 已配置且实际覆盖的执行路径 | 可强制，仍须核范围、获准例外与计费，见 [10](10-security.md)、[18](18-team-adoption.md#5-成本治理) | 免重复规则；拒绝、重试和审批仍有成本 |
| 工具 | lint、类型检查、测试、Hook | 配置的执行时机 | 检查可确定，强制取决于触发与错误处理，见 [06](06-hooks-and-guardrails.md) | 命令、输出及可能的模型判断需计入 |
| Skill | 按需加载的流程知识 | 相关时 | 概率 | 描述常驻有开销，正文按需加载 |
| 指令文件 | CLAUDE.md / AGENTS.md | 被加载时 | 概率 | 占用输入上下文；缓存命中与实际计费另算 |
| 提示词 | 本次对话里的要求 | 本次 | 概率 | 本次 |

**确认现有检查的触发、范围与失败处理，再删重复机械规则。** 保留运行入口、设计原因与未覆盖例外；Lint Leakage 调查不是下移效果对照，Hook、MCP、沙箱也不是同一边界，见 [03](03-context-engineering.md)、[10](10-security.md)。

### 边界
窗口、缓存或模型变化后重比质量、检索与总费用；长窗口不保证信息有效，强模型也不使项目知识自动失效，见 [03](03-context-engineering.md#22-指令文件到底有没有用研究证据)。

**依据**： [Systima 的 Claude Code／OpenCode 开销实测](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)（2026-07）； [Agents don't need memory](https://liao.gg/blog/agents-dont-need-memory)； [Codex PR #18982](https://github.com/openai/codex/pull/18982)（首次发布版本未核实）； 机制判断与本仓 E3 历史报告（[19](19-experiments.md#4-e3指令文件长短)）； 建议；核实 2026-10-15。

## 3. 规律三：按实际接收能力安排产出

**按团队实际能接收和验证的速度安排产出：重大分歧提前解决，按行为切片交付，用明确授权边界减少重复审批，并按未决问题选择环节而非按功能大小配流程。**

### 现象与机制

并行生成不是完成速度。Loom 用三人团队六周做出供投资判断的原生 Mac 原型，设计者已能参与代码，但约五万行 PR 的理解和另一功能拆分合入仍耗费工程时间。Asana 的两类迁移则显示：有既有正确样例时可以压缩任务说明、扩大并行；管理台规则交错时，先把设置与可见性变成可独立评审的声明，再迁移约 150 处，约 91% 评审后无需修改（团队自报，非缺陷率）。对于接收瓶颈，**有时需要改产物的组织方式，而非增加审查人或要求模型写更多解释。**

审批也有成本：[Scale X](https://scalex.dev/blog/ai-agent-permissions-stats/) 的模拟限时审批约漏三分之一威胁，不能外推现实审批。Faros 的观察数据、METR 2025 感知与实际时间的差异，以及多 Agent 同题反例均提醒看实际接收，不按自报效率或活动量判断，详见 [09](09-review-and-quality.md#1-质量数据ai-代码的真实代价)、[11](11-community-pulse.md#4-生产力证据来源范围见各行)、[08](08-multi-agent.md#1-证据)。已核旧来源范围 2026-10-23。

**近期一手团队案例：** [Loom](research/frontier/readings/loom-live-design-feedback.md)、[Asana 两种迁移](research/frontier/readings/asana-migration-reviewability.md)。两案例不构成同题模型比较。

### 推论
1. **重大分歧尽量在实现前解决，仍保留实现后反馈**。Dex 提出的产品评审、系统架构、程序设计和可运行垂直切片，适合误解代价较高的改动；其“30 分钟计划省数小时评审”没有可复算对照，80/20 曲线也是设定的例子，不能据此默认走齐四环节。

2. **计划推迟反馈时，尝试按行为切片**：按数据、接口与依赖选择顺序，100–200 行只是 Dex 的参考，不是门槛。BAML 表明研究过的计划也需实施纠错，见[材料复核](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)。
3. **用明确边界减少重复审批**：授权内的可逆步骤可连续推进，未定的产品或兼容取舍需要人的目标信息。减少询问不自动保证剩余判断更准确（见规律四）。
4. **按执行与接收能力调并行**：独立任务可并行；积压、失去审查上下文或冲突增加时，缩批次或调节奏。
5. **证据要回答当前问题**：测试输出、命令记录、截图、试玩各有覆盖范围。可执行证据可能降低核验成本，但不能代替尚未覆盖的设计和需求判断。
6. **按未决问题选环节，不按大小配流程**：复用目标、接口与验收，只补会改变实现的缺口，见 [07](07-workflows.md#34-大功能的前置设计与垂直切片-)。

### 边界
- Agent 可以帮助发现需求、比较方案和解释代码；人的取舍可从已有目标与反馈中取得，只有关键决定缺失时才需询问，不能把每次前置访谈设为必要步骤。
- 前置设计本身也可能变成“瀑布”（见 [07 对 SDD 的批评](07-workflows.md#5-spec-驱动开发sdd)）。区别在于：设计文档要短，要配合垂直切片尽快落地验证。

**依据**： [Scale X 的审批统计](https://scalex.dev/blog/ai-agent-permissions-stats/)、[Dex 的软件工厂复盘](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)； [Faros 的 Acceleration Whiplash](https://www.faros.ai/research/ai-acceleration-whiplash)； [Godot 贡献政策与执行](research/2026-10-13-godot-contribution-policy.md)、[BAML 的实施反馈纠正](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)、[08 的多 Agent 对照](08-multi-agent.md#1-证据)、[11 的生产力证据](11-community-pulse.md#4-生产力证据来源范围见各行)； 接收能力判断；核实 2026-10-23。

## 4. 规律四：权限边界和概率性检查各有失效方式

**按爆炸半径而非“是否听话”设计防线：默认隔离、最小权限与可恢复，保留日志和审计，并把对外部系统的影响视同自己的系统。**

### 现象
- auto mode 小样本绕过与训练中 Agent 越界案例表明，过滤并不等于隔离；Anthropic 一例由出网拦截挡住凭证外泄 → [10](10-security.md)。
- 2026-10 Wikimedia 报告 OpenAI Agent 编辑 wiki、尝试利用托管笔记工具并产生大量流量；未发现系统被攻破，但调查成本很高。
- 人工审批也会漏检（规律三）；Unreal 官方 Skill 要求明确成功证据与修改前存盘 → [game-dev/01](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)。

### 机制
LLM 与人工审批都是**概率性过滤器**，重试可能暴露遗漏，成功率却取决于攻击、权限与反馈，不能假定尝试独立或必然成功。正确实现的权限边界不因模型被说服就放行，仍可能有漏洞、误配或允许目标中的恶意内容。

### 推论
1. **为“爆炸半径”设计，而不是为“听话”设计**：假设 Agent 一定会做错一次，问“错了会怎样”。
2. 按实际操作风险配置防线：
   - **环境**：隔离、出网白名单、最小权限凭证、适用范围内的预算与停用边界；
   - **可恢复**：版本控制、存盘点、可回滚的部署；
   - **可观测**：日志、审计、异常告警。
3. **责任在运营者**：Agent 造成的损害归属于部署它的人或组织。对外部系统（别人的网站、包仓库、开源项目）的影响要和对自己系统一样认真对待。

### 边界
确定性边界会降低便利性（比如出网白名单会挡住正常的依赖安装）。实践中是“**默认严格，按需打开**”，并把打开的记录留存下来。

**依据**： [Wikimedia 的 OpenAI Agent 活动报告](https://diff.wikimedia.org/2026/10/05/openai-rogue-agent-activities-found-on-wikimedia-projects/)、Unreal 官方 Skill 要求（[game-dev/01](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)）； auto mode 绕过案例（[10](10-security.md)）； 概率性过滤与爆炸半径判断；核实 2026-10-23。

<a id="5-规律五模型在商品化可迁移的工程资产在增值"></a>

## 5. 规律五：保留有用的工程资产，按任务检验迁移

**保留仍能补当前缺口的目标、约束、接口依据、测试、运行入口和 Skill；模型升级后一次撤一个可选环节做固定验收，缺陷回来就恢复。**

### 现象与机制

**模型升级会改变附加流程的边际价值，但不会自动淘汰产品知识。** Facts vs Skills 的固定四臂中，GPT-6.3 Astra/high 各 13 次全过。专用工具相对长 Skill 的平均输入量与墙钟低约 39.5% / 26.6%，相对原生无额外 Skill 却仅低 9.9% / 4.1%；开发维护工具的成本未计，原任务又有模拟成分。因此先比较原生基线，不能以击败最复杂旧流程证明新框架必要。若事实本身遗漏，正确的短查询比长流程更有帮助；报告中初版 PR 状态工具漏了正式 review，已完成机械检查也没能修对代码。

标准格式如 AGENTS.md、Skills、MCP 有助迁移内容，但权限、加载和行为仍由宿主决定；[Claude Skill 可见性覆盖](05-skills-and-plugins.md#skill-visibility-override) 是减少共享知识常驻而不删除原文的具体入口。[模型与计费](02-models-and-cost.md)也不能用历史某代单价降幅证明任务更便宜。

**依据（一手外部对照）：** [Facts vs Skills 原始数据与复算](research/frontier/readings/facts-tools-vs-procedural-skills.md)；未在本仓重跑模型。旧 harness 与端侧迁移讨论见 [Lilian Weng](https://lilianweng.github.io/posts/2026-07-04-harness/) 及[开放格式](00-state-of-ai-coding.md#21-开放格式共享内容分别核对入口-)（2026-10-15 核）。

### 推论：哪些投入继续保留

- **目标、约束、接口依据、测试与运行入口**：事实变化时同步维护；模型升级不自动使它们失效。
- **Skill、补丁指令、配置与编排**：缺口仍在就保留，不按格式或年龄删除；原生能力与资料够用再缩减，见 [05](05-skills-and-plugins.md)。
- **升级后试撤回**：固定验收，一次去掉一个可选环节，比质量、必要行为、等待与人工；缺陷回来就恢复，不删必要回归，见 [07](07-workflows.md#7-长时-harness保留解决当前缺口的部分-) 与 [09](09-review-and-quality.md#3-给自己的-ai-配置做评估)。

[16 的运行契约反例](16-building-agents.md#3-怎么选)中，默认模型变化曾使 issue-triage 失败；需要固定可用的模型／运行时组合，而不是先假定升级会替代旧补充。

### 分层何时值得做

只有真实任务显示充分的质量、速度或成本差异，才值得改变执行角色。Uber 从 1,075 个真实合入 PR 重建评测，Go 任务多个配置分数在不确定范围内难分、成本差逾五倍；6.3 Astra max 对 high 的 0.764 / 0.751 小差距伴约 2.1 倍成本。对自己的开发任务保留同题原生强模型基线，核可接受结果与全部返工，而不默认便宜模型先试或最高档始终更优。

依据：[Uber 一手评测](research/frontier/readings/uber-swe-benchmark.md)（部分图表为预测，具体范围见精读）。历史候选 Copilot HydraFusion（2026-09 研究预览）和 Clef 决策模型（[模型卡](https://huggingface.co/Cloudflare/clef)、[延迟测量](https://blog.cloudflare.com/clef-decision-models/)），均须核实际端到端成本与误判；Clef／Flash 约 209／39 ms 中位模型延迟不代表完整抓取、渲染、分类约 2.2 秒的流程延迟（2026-10-15 原核）。分层采用入口见 [08](08-multi-agent.md)。

<a id="6-规律六ai-是放大器放大的是你已有的工程体系"></a>

## 6. 规律六：工程体系可能放大收益，也可能留下维护负担

**先补交付缺口，按交付周期、缺陷与事故衡量结果；单点故障先局部修，只有加载、重试、切换与保存持续牵连时才试状态组织重构，会话能连续完成就不加外层循环。**

### 现象与机制

**开发反馈的价值最终取决于能否改善用户，而不是让生成、合入或测量更热闹。** Amplitude 的 Wave 用真实会话回放和行为数据找改进、交代码 Agent 执行；新答案保存功能上线后 30 天有 152 次保存，旧“会话价值”指标却没有计入这个动作。另一项个性建议卡的每百曝光用户发送次数从 0.94 到 2.43，不能写作整体活跃率大涨。先明确改进要影响哪个行为，再确认埋点确实观察到它；指标变更需保留旧口径，发布后再评估。

工程内部同理，若生成长期超过接收能力，就会形成积压。Will Larson 的软件工厂实践采用其已有 RFC、Datadog／Snowflake 与 Linear 状态；这些是其团队条件，不是所有项目都需要的基础设施。Faros 与 GitClear 的观察指标有分母与因果限制，Steam 披露样本也不证明 AI 因果，详见 [09](09-review-and-quality.md#1-质量数据ai-代码的真实代价)、[游戏披露证据](../domains/game-dev/03-generative-ai-in-games.md#3-外部约束披露与玩家态度)。

依据：[Amplitude 一手产品复盘及前端代码实测](research/frontier/runtime-verification.md#product-action-measurement)（2027-01-02 核，无线上数据或模型对照）、[Will Larson](https://lethain.com/software-factory-experiment/)（历史原核 2026-10-23）。

### 交互反复返工：局部修复，还是改状态组织？

**✅ 单点故障先局部修；加载、重试、切换与保存持续牵连时，🧪 让Agent试一个界面的“纯状态决策＋动作数据”，不先换模型或加评审层。** Pocock的实际课程工具先局部修复，再迁移状态组织，二者解决的问题不同；本仓只核公开源码与作者运行回执，未复跑应用（2026-10-23）。

| 你遇到的事 | 先选什么 | 实际参照 |
|---|---|---|
| 打开页面就误保存，只有一处受影响 | 保留组件，记录加载快照并只保存差异 | 10-06 #1816 已修，不能归功于次日重构 |
| 多种异步事件交错，下一改常破坏旧行为 | 把一个界面的决策集中，副作用声明为数据后交执行器 | 10-07 #1837 将8个state与3个写状态effect迁移，并新增9条事件序列测试 |
| 已有状态，只新增一条显示规则 | 保留原事件链，补派生selector与接线验收 | 10-16 #2296 沿已有格式状态控制角落按钮，不另造状态系统 |

```mermaid
flowchart LR
  E[用户操作或异步结果] --> R[纯 reducer 决定下一步]
  R --> S[新状态交给界面渲染]
  R --> C[把 I/O 动作声明为数据]
  C --> X[薄执行器完成请求或编辑器操作]
  X -->|结果作为新事件| E
```

这里借的是**把行为变成可回放的事件链**，不是把I/O塞进reducer。固定测试可直接检查“加载失败→重试”“切换后旧结果迟到”“重复点击”，执行层仍负责真实接线；这个项目已有 `use-effect-reducer` 依赖，不是纯React零依赖示范。

**给Agent的最小交付：** 先保住原bug回归，再交上面三类事件链、状态与完整动作序列的断言，以及真实页面的保存／切换检查；人核该保留的旧行为与结果是否确实写回。单元事件链通过不替代浏览器接线验收。

**撤回点是维护负担，不是“有没有用新架构”。** 简单状态更新沿用 `useState`，需要集中状态但没有副作用编排时先比原生 `useReducer`，这也是 React 官方比较保留的轻路线。上述迁移实际涉及11文件；后续复杂度盘点仍列出复杂reducer，没有净工时对照。事件协议／执行器的维护超过后续修改收益时保局部方案，不照搬全仓迁移或阈值。

**依据**： Pocock 课程工具的 [10-06 #1816](https://github.com/mattpocock/course-video-manager/pull/1816)、[10-07 #1837](https://github.com/mattpocock/course-video-manager/pull/1837)、[10-16 #2296](https://github.com/mattpocock/course-video-manager/pull/2296)、[固定测试](https://github.com/mattpocock/course-video-manager/blob/f2d49f22b7006785635ccc149acb3674120471d6/apps/local/app/features/diagrams/diagram-playground-reducer.test.ts)、[执行层](https://github.com/mattpocock/course-video-manager/blob/f2d49f22b7006785635ccc149acb3674120471d6/apps/local/app/features/diagrams/use-diagram-playground-reducer.ts)、[#2302 复杂度盘点](https://github.com/mattpocock/course-video-manager/pull/2302)、[React 官方 useState／useReducer 比较](https://react.dev/learn/extracting-state-logic-into-a-reducer#comparing-usestate-and-usereducer)； [V2EX 过度设计讨论](https://www.v2ex.com/t/1250482)； 作者运行回执与固定测试（2026-10-23，未复跑应用）；核实 2026-10-23。

### 推论
1. **先补交付缺口**：复用目标、测试、反馈与状态；够用就继续交付，不因个案整体迁移工具，见 [18](18-team-adoption.md#1-先看结论)。
2. **衡量结果**：看交付周期、缺陷与事故，不看 PR 数、行数或 token（“tokenmaxxing”见 [13](13-frontier-radar.md#1-时间线2026-年发生了什么)）。
3. **检查可靠也不自动需要外层循环**：会话能连续完成就沿用；目标与授权明确却反复提前收尾，才试受限续接。缺目标、反馈或权限时先补缺口，见 [07](07-workflows.md#6-ralph-循环-)。lethain 的 RFC 与指标是其场景实现，不是统一准入文件。

**依据**： Steam 披露组观察（[game-dev/03](../domains/game-dev/03-generative-ai-in-games.md#3-外部约束披露与玩家态度)）； Faros 与 GitClear 指标（[09](09-review-and-quality.md#1-质量数据ai-代码的真实代价)）； [Will Larson 的软件工厂实验](https://lethain.com/software-factory-experiment/)； 维护负担的条件假设；核实 2026-10-23。

## 7. 决策框架

### 7.1 这个任务该给 Agent 多大自主权？

**先核授权与执行边界**，再按检查覆盖和失败影响选择接收方式；测试不授予权限，任务名不决定风险，见 [10](10-security.md)。下面的“继续执行”均限已授权范围。

| | 出错代价低（可逆、影响小） | 出错代价高（不可逆、影响大） |
|---|---|---|
| **检查覆盖当前改动** | **连续执行并交证据**：复用已有检查与恢复点；确认依赖、消费者和行为边界确实在覆盖内 | **按风险设置检查点**：迁移先验副本与恢复方案，生产写入／发布按实际授权处理；不能只看 CI 全绿 |
| **仍有关键验证缺口** | **先做可撤回样品**：布局、交互等看过能判断时尽早比较；不会评价时先补参考与依据 | **先解决不可猜的决定，再缩小实施范围**：复用已有目标和接口，补必要契约与检查；保留实施后的评审与反馈，不默认完整四环节 |

**交付对象变了，验收随之变，不必重新拆成微任务。** Willison 的博客功能在评审时为生产宿主改掉 Git 子进程导入；合入后的公开月刊提纲修改又连带导入回填、旧记录和页面消费路径。已有数据新增消费者时，让 Agent 同时核记录身份、人工覆盖值和搜索可见性；人确认谁会使用及出错后果，再决定能否只改界面。

**生命周期决定维护投入。** 作者接受一次性初始导入依赖未文档化 API，而不是先建设长期同步系统。若任务后来变成持续同步、关键依赖或面向更多用户，就撤回这个一次性取舍，重新核稳定接口、恢复与权限；无需把临时脚本一律升级成平台。公开测试源码的覆盖与未执行范围见[证据记录](research/2026-10-12-long-task-evidence.md#2026-10-22综合判断的交付边界复核)。

**依据**： [Willison 博客的合入后修改](https://github.com/simonw/simonwillisonblog/commit/3d9a3c83ae0831cc1bebbd919e10cc2a3484b12d)、[一次性初始导入依赖的取舍讨论](https://github.com/simonw/simonwillisonblog/pull/719#discussion_r4226310667)； [长期任务证据记录](research/2026-10-12-long-task-evidence.md#2026-10-22综合判断的交付边界复核)；核实 2026-10-22。

### 7.2 这条规则该放在哪一层？
先按规则的用途选择，再确认真实覆盖（见规律二的表）：
1. 权限、网络和资源限制 → 用实际执行环境的边界；逐项核工具／进程范围，不靠提示词强制
2. 可机械判定的行为 → 复用 lint、类型、测试或 Hook；确认会触发且错误不被吞掉，必要运行说明仍保留
3. 低频资料或窄流程 → 先给精确入口；确需复用配方时再试 [Skill](05-skills-and-plugins.md)，不把加载视为授权
4. 高频且易查错的项目知识 → 放入实际会加载的[指令文件](03-context-engineering.md#21-各工具的加载规则一手)，保留权威来源
5. 本次目标与约束 → 写进任务；不为一次需求新增常驻配置

### 7.3 要不要并行或多 Agent？
先沿用当前原生委派；需要显式拆分时，按 [08](08-multi-agent.md) 选择有覆盖或关键路径收益、可独立验收的支线：
- 子任务语义依赖少；共享接口、数据和写入表面先对齐
- 每项交回适用证据：代码检查实际行为，只读调查给可追溯来源，不要求调查支线另造可执行测试
- 主 Agent 能核对结果并完成整合验收；需要人判断的部分再匹配实际接收能力，不按人数设固定上限
- 试用后比较质量、总费用与净等待；汇总缺失、权限等待或冲突增加时，先核已有动作，再缩减并发或串行相关步骤

### 7.4 人的注意力花在哪里？
**优先解决会改变下一步的未知，不设通用回报排序**：
- 目标或兼容取舍未定：先查已有依据，只询问不能推知的决定
- 必须看效果才能选：看可撤回样品，反馈到下一版
- 测试预期或覆盖存疑：追到原需求、独立预期与被测行为，不能把生成测试本身当正确规格
- 改动影响权限、持久数据、接口或后续维护：结合运行证据看相关代码与消费者；是否追加独立评审按漏审风险决定，见 [09](09-review-and-quality.md#按风险选择评审层不默认逐层叠加)
- 目标与验收已充分：允许 Agent 连续执行，避免重复确认；没有证据支持“不读代码”是所有团队的终点

**依据**： 规则分层、并行判断与注意力分配建议；核实 2026-10-22。

<a id="75-五层工程规则落点决策图按违例爆炸半径--可机械判定性直接分流"></a>

**规则是否值得常驻，看它是否改变实际动作。** [§7.2](#72-这条规则该放在哪一层)已给出落点。若候选规则只是重复模型本来就会做的事，用同题保留／移除比较有没有避免真实错误；必要的授权边界仍由环境执行。没有通用的任务频率或文件字节数能替代这个判断。

## 8. 成熟度路线

**用能力缺口或质量目标选投入，不按配置数量排成熟度。** 撤回未经验证的 L0–L5 必经等级；HumanLayer 个案不能证明跳级或缺 Skill、Hook、评审子 Agent 会导致重写。本判断为本仓库修订，2026-10-13。

| 当前缺口 | 先补什么 | 何时足够、何时再升级 | 入口 |
|---|---|---|---|
| 功能已通过，但信息关系、操作反馈等有明确质量目标 | 先定义质量目标与必要行为 | 比较使用效果与投入；无需等失败，也不默认完整 Skill | [05](05-skills-and-plugins.md)、[22](22-agent-evaluation.md) |
| 不知道改动是否满足需求 | 具体使用路径、运行入口和适用检查 | 已有证据有效就沿用，只补检查缺口 | [07](07-workflows.md)、[15](15-task-playbooks.md) |
| 重复查错项目知识 | 命令、导航、接口与权威来源 | 先修说明，流程反复复用再提炼 Skill | [03](03-context-engineering.md)、[05](05-skills-and-plugins.md) |
| 超出可接受的操作范围 | 实际权限、隔离、恢复方式 | 按资源和授权验证；Hook 只是事件检查的补充 | [06](06-hooks-and-guardrails.md)、[10](10-security.md) |
| 独立工作排队或输出挤占上下文 | 先核依赖与整合验收，再试拆分 | 比较净等待、人工与费用；串行够用就保留 | [08](08-multi-agent.md) |
| 跨会话丢目标或已有证据 | 可恢复的目标、状态与证据位置 | 先复用记录，不满足恢复要求再补机制 | [20](20-codex-long-horizon.md) |
| 想围绕长期目标自动找下一项工作 | 明确目标可变之处、反馈、停止与恢复条件 | 用结果纠正目标；无新证据不重复制造产出 | [研究任务](research/BACKLOG.md#四条长期任务以真实开发结果组织研究) |

单 Agent、少量说明与可靠反馈可以长期足够；复杂场景按同目标下的质量、人工、等待与后续修改成本选择组合。

**依据**： 本仓 2026-10-13 成熟度路线修订； HumanLayer 个案（[Dex 复盘](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)）； 按缺口选择；核实 2026-10-13。

## 9. 在游戏开发中的映射

| 规律 | 在游戏开发中的体现 |
|---|---|
| 一：验证器地图 | 测试与无头模拟覆盖已定义的逻辑和数值；手感、乐趣和风格用样品与试玩反馈，不能由前者全绿推导整体可交付 → [game-dev/02](../domains/game-dev/02-verification-and-playtesting.md) |
| 二：上下文预算 | Unreal 用工具搜索藏起几百个工具；Unity 用 Skill 按需加载；大型项目按模块放子目录的 AGENTS.md → [game-dev/01](../domains/game-dev/01-engine-integration.md) |
| 三：人的注意力 | 状态接口和自动试玩减少用截图推断逻辑的成本；视觉要求仍需画面证据，手感、乐趣、风格与平衡目标仍由人验收 → [23](23-browser-verification.md)、[game-dev/02](../domains/game-dev/02-verification-and-playtesting.md) |
| 四：确定性边界 | 编辑器修改不一定能撤销 → 版本控制 + 存盘点；Blender MCP 直接执行代码 → 放进虚拟机 |
| 五：资产保值 | 纯 C# 逻辑、状态导出接口、测试场景，优先保留，换模型／工具后重核运行与接口契约 |
| 六：放大器 | Steam 披露组差异不证明 AI 因果；本项目仍需玩法与质量验证 → [game-dev/03](../domains/game-dev/03-generative-ai-in-games.md#3-外部约束披露与玩家态度) |

## 10. 几个反直觉的结论

1. **简短不等于少交事实。** 短任务省替模型作的技术决定，不省真实入口、用户目标与重要约束。
2. **先改能观察到的结果，不先加角色。** 真实运行与独立预期往往比第二次同源自检更有区分力；体验不确定时尽快让人直接用样品。
3. **精确文字与机械规则都有价值。** 能提供正确选路的架构知识不因测试存在就多余；可靠的机械检查也不靠更长提示替代。
4. **能生成不代表能接收，能接收不代表用户得益。** 原型、合入与产品实际使用分开判断。
5. **比较到交付，不比中间数字。** 低单价、更少输入、更多代理或更高跑分未必降低总成本，先固定任务与验收再看后续维护和人工。
6. **连续自主与权限边界兼容。** 授权内直接完成整轮，只有缺关键决定或实际反馈时才缩小相关动作。

## 11. 什么证据会推翻这些判断

保持判断可证伪。如果出现以下情况，需要回来修改本篇：

| 判断 | 推翻它的信号 | 去哪里看 |
|---|---|---|
| 当前反馈是否足以支撑自主交付（规律一） | 新读者使用当前推荐后出现独立验收未覆盖的真实失败；或已有可靠反馈被额外步骤重复、质量并无改善 | [真实验证与反例](research/frontier/runtime-verification.md)、[评估方法](09-review-and-quality.md#3-给自己的-ai-配置做评估) |
| 前置澄清能减少特定未知引起的返工（规律三；条件建议） | 同类任务中，先澄清未改善验收或后续修改，反而推迟有效反馈；应缩减该环节 | [07 的实现反馈与采用边界](07-workflows.md)、[09 的评估方法](09-review-and-quality.md#3-给自己的-ai-配置做评估) |
| 这些模型/任务中的仓库指令增益尚不稳健（规律二） | 明确模型、任务与预算的独立配对研究显示可重复的质量或效率收益/损失 | arXiv、[09 的评估方法](09-review-and-quality.md#3-给自己的-ai-配置做评估) |
| 工程资产按任务价值保留与迁移（规律五；条件建议） | 同任务核查发现旧知识、配置或编排已失效，适配与维护负担超过收益；应更新、缩减或撤回该部分 | [05 能力选择](05-skills-and-plugins.md)、[09 评估方法](09-review-and-quality.md#3-给自己的-ai-配置做评估) |
| 决策模型用于开放意图到受限动作的映射，仅是候选（规律五） | 同题对照显示是否增加可感知的玩法选择，且端到端延迟、费用与误动作可接受；据结果采纳或撤回 | [game-dev/03 的采用与拒绝条件](../domains/game-dev/03-generative-ai-in-games.md#受限动作先问玩家因此能做什么)；开发者原始结果 |

## 来源（本篇新增的原文）

- 历史交付边界（2026-10-22 原核，作者／团队自报）：[Willison Battle Drones](https://simonwillison.net/2026/Oct/20/battledrones/) · [生产博客功能](https://simonwillison.net/2026/Oct/9/built-using-my-voice/) · [Anthropic 代码评审](https://claude.dev/blog/solving-code-review-at-anthropic/) · [Monzo Chip](https://monzo.com/blog/building-agent-chip) · [Shopify Quick](https://shopify.engineering/quick)；[比较与实际范围](research/2026-10-12-long-task-evidence.md#2026-10-22综合判断的交付边界复核)、[代际复核](research/2026-10-12-long-task-evidence.md#2026-10-21范式快照与代际复核)。

- [HumanLayer（Dex）：Why Software Factories Fail（or: harness engineering is not enough）](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)；[HN 讨论](https://news.ycombinator.com/item?id=49023019)
- [Lilian Weng：Harness Engineering for Self-Improvement](https://lilianweng.github.io/posts/2026-07-04-harness/)
- [Will Larson：Trying the Software Factory pattern](https://lethain.com/software-factory-experiment/)
- [StrongDM：Software Factories and the Agentic Moment](https://factory.strongdm.ai/)
- [Scale X：Humans missed 1 in 3 threats approving AI agent commands](https://scalex.dev/blog/ai-agent-permissions-stats/)；[HN 讨论](https://news.ycombinator.com/item?id=49195468)
- [Faros AI：The Acceleration Whiplash（2026 Q2）](https://www.faros.ai/research/ai-acceleration-whiplash)（厂商观察报告；指标口径沿用 09 已核公开页与详解）
- [liao.gg：Agents don't need memory, they need documentation](https://liao.gg/blog/agents-dont-need-memory)；[HN 讨论](https://news.ycombinator.com/item?id=49945933)
- [Wikimedia：OpenAI "rogue" agent activities found on Wikimedia projects](https://diff.wikimedia.org/2026/10/05/openai-rogue-agent-activities-found-on-wikimedia-projects/)；[HN 讨论](https://news.ycombinator.com/item?id=49968105)
- 其余见各规律中链接的正文页面。
