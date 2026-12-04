# 12 · 资源索引

> 按要做的决定查找原始资料；采用条件回对应主专题，历史核查范围见第 6 节。

## 30 秒结论：从问题进入，不从名单安装

**✅ 先在主专题选做法，再用本页找到原始资料，核对自己的版本与任务。** 使用顺序是：**当前问题 → 主专题的条件判断 → 对应原文／源码 → 决定是否采用**。本页是查证索引，收录、官方身份和社区热度不代表评级或效果。

| 现在要决定什么 | 先读哪里 | 接着查什么 |
|---|---|---|
| 答案不在代码库里，要找现成方案或设计参照 | [25 AI 探索](25-ai-exploration.md) | 先用已有 Agent 定向检索，核官方文档、固定源码或原作品；资料分散才考虑已有权限的 Research 产品，候选或维护证据有缺口才扩渠道 |
| 指令没加载、上下文该增还是减 | [03 上下文](03-context-engineering.md) | 查目标客户端加载文档、项目指令与研究原文；文件名和篇幅不能说明实际效果 |
| 是否新增服务连接 | [04 MCP](04-mcp.md) | 核客户端与服务端契约、源码和权限；已有 CLI／资料够用就沿用 |
| 是否加 Skill、插件或完整流程 | [05 Skills](05-skills-and-plugins.md)、[24 社区工作流](24-community-workflows.md) | 核固定配置、作者实际改动与反例，针对能力缺口或有依据的质量目标补最小环节 |
| 是否增加评审或配置诊断 | [09 评审](09-review-and-quality.md) | 对照官方入口、实际报告与独立比较，确认现有检查漏了什么再补 |
| 热帖是否足以支持换工具 | [11 社区](11-community-pulse.md) | 追原帖、发布实现与实际任务结果；点赞和 issue 关闭不能代替采用证据 |

**证据不足就保留为线索；新增环节没有净收益就缩减或撤回。** 采用前核清适用版本、任务结果与可查工件；等待、失败与人工处理超过收益时，回主专题调整。历史实测只支持原记录的范围，历史读取与待验证项集中放在页末的折叠区。

以上为经验性阅读与采用建议。按团队找作者和原文，可查[来源名册与漏检校准](research/2026-10-15-exploration-evidence.md#p46按团队追踪来源与漏检校准)。

## 1. 官方来源：核对用法与实现

**升级、排错或接入前，先定位具体版本的官方文档与实现。** 下列一手入口用于核对契约，使用范围是本页的经验建议。

| 来源 | 什么时候读 |
|---|---|
| [Claude Code CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)（[RSS](https://github.com/anthropics/claude-code/blob/main/feed.xml)） | 升级或排查版本差异，追到变更影响的官方文档 |
| [Claude Code 文档](https://code.claude.com/docs)（[llms.txt 索引](https://code.claude.com/docs/llms.txt)） | 核对加载、命令、权限与调用入口 |
| [Anthropic Engineering](https://www.anthropic.com/engineering) | 研究上下文、工具、长程任务、安全或评估机制；文章案例不直接证明自己的收益 |
| [openai/codex Releases](https://github.com/openai/codex/releases) 与源码 | 核对发行行为；文档不足时追对应版本实现 |
| [gemini-cli changelogs](https://github.com/google-gemini/gemini-cli/tree/main/docs/changelogs) | 使用 Gemini CLI 且遇到版本相关问题时 |
| [MCP 规范仓库](https://github.com/modelcontextprotocol/modelcontextprotocol) | 核对协议契约与提案；再确认目标客户端／服务端是否实现 |
| [Agent Skills 规范](https://github.com/agentskills/agentskills) | 核对格式；触发与权限另查目标宿主 |
| [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | 已有明确组件需求时核对插件来源与内容；官方收录不代替权限审查 |

### Anthropic 工程文章：按问题选读

按正在解决的问题选一篇；这些是一手设计说明与案例，适合借鉴机制，不用于排列通用效果名次。

1. 架构取舍：[Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
2. 上下文选择：[Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
3. 工具接口：[Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
4. Skill 配方：[Equipping agents with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
5. 工具调用与过滤：[Code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp) / [Advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use)
6. 长程任务：[Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) / [Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)
7. 并行案例：[Building a C compiler with parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler)
8. 权限与隔离：[Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode) / [How we contain Claude](https://www.anthropic.com/engineering/how-we-contain-claude)
9. 评估：[Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
10. 多 Agent 案例：[Multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)

## 1.5 社区与研究：找任务、结果和反例

**✅ 按问题找原帖，再看任务、结果和反例。** 分清作者自述、受控研究与用户评论；估计普遍程度还需要任务与用户分母。采用判断见 [11](11-community-pulse.md) 与 [24](24-community-workflows.md)，下表保留各类来源的读法。

| 来源 | 用途与读法 |
|---|---|
| [Simon Willison 的博客](https://simonwillison.net) | 查具体实践与可复核产物；[Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/) 和 [2026 年阶段回顾](https://simonwillison.net/2026/Sep/27/2026-in-llms-so-far/)作入口，结论追到项目与运行记录 |
| [Hacker News](https://news.ycombinator.com/) | 按工具、问题和版本找原帖及反例，不设点赞门槛；[Algolia 查询示例](https://hn.algolia.com/api/v1/search?query=claude%20code&tags=story)只用于定位，再读正文和评论 |
| [Lobsters](https://lobste.rs/t/ai) | 寻找具体技术讨论与不同意见，核对评论指向的原文 |
| [Latent Space](https://www.latent.space) | 访谈作为作者观点与项目线索；能力和价格回官方来源核对 |
| [Embrace The Red](https://embracethered.com) | 安全研究追攻击条件、版本和修复，单例不推总体发生率 |
| [METR](https://metr.org/blog/) | 读原始研究的方法、样本与局限；不同任务和模型不能直接外推，相关判断见 [09](09-review-and-quality.md) |
| V2EX、知乎、掘金、linux.do、Reddit | 发现额度、接入与协作问题；保存具体原帖和版本，不按用户量或热度判定共识。访问受限时记录缺口，不把摘要当原帖 |

## 2. 清单只用于定位候选

**👀 缺候选时查目录，选中后回原仓库核用途、许可、权限和维护。** 收录量、star 与市场身份适合帮助定位，不是安装整套配置的理由；按 [04](04-mcp.md)、[05](05-skills-and-plugins.md) 的条件选最小所需组件。此处为经验性筛选建议。

| 索引 | 用来找什么 |
|---|---|
| [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | Claude Code 的分类资源 |
| [VoltAgent/awesome-agent-skills](https://github.com/VoltAgent/awesome-agent-skills) | Skill 候选 |
| [VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents) | 子 Agent 定义示例 |
| [punkpeye/awesome-mcp-servers](https://github.com/punkpeye/awesome-mcp-servers) | MCP 服务候选 |
| [openai/codex Discussion #16329](https://github.com/openai/codex/discussions/16329) | Codex 社区工具线索 |

## 3. 入门与深入：阅读不等于采用

| 资源 | 什么时候值得读 |
|---|---|
| [Writing a good CLAUDE.md（HumanLayer）](https://www.humanlayer.dev/blog/writing-a-good-claude-md) | 需要整理项目指令时，结合 [03](03-context-engineering.md) 的加载和效果边界看 |
| [shareAI-lab/learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) | 想理解 Coding Agent 的组成时读实现；教学实现不等于生产配置 |
| [zebbern/claude-code-guide](https://github.com/zebbern/claude-code-guide) | 查用法线索；命令和版本回官方文档确认 |
| [obra/superpowers](https://github.com/obra/superpowers) | 研究 Skill 衔接；先读 [24](24-community-workflows.md#2-superpowers重点看-skill-之间怎样衔接) 的采用条件与失败案例，不默认全局强制 |
| [Martin Fowler：Exploring Gen AI 系列](https://martinfowler.com/articles/exploring-gen-ai.html) | 比较规格与开发流程的不同取舍，回自己的任务判断 |

## 4. 需要额外工具时，先回主专题

**先诊断缺口，再决定是否加工具。** 下表沿用主专题的条件判断；尚未形成判断的工具仍作线索，不在索引里另给推荐。

| 具体问题 | 条件入口 |
|---|---|
| 多种 Agent 的配置重复维护 | 先按 [03 §2.1](03-context-engineering.md#21-各工具的加载规则一手)确认实际加载；确需多工具生成配置时再评估 rulesync，生成成功不等于客户端已加载 |
| 指令冲突、上下文负担或 Skill 调用异常 | 先核实际加载内容，再用目标宿主可用的诊断入口，见 [09 检查清单](09-review-and-quality.md#4-实践清单)；诊断不证明效果，不默认安装额外 linter |
| 不清楚费用为何增加 | 先核计费口径、额度与任务成本，见 [02 成本控制](02-models-and-cost.md#3-订阅额度与成本控制)；本页不默认执行日志分析工具或增加观测栈 |
| 计划或评审没有暴露实现问题 | 先按 [09](09-review-and-quality.md) 和 [24](24-community-workflows.md#4-humanlayer从研究与计划到把人的评审重新放回来) 检查证据与接口假设；需要的是可验证反馈，不因存在图形工具就加一层 |

## 5. 什么变化值得继续跟进

**把新线索落到一个未决问题，只补会改变选择的证据。** 沿 [25 AI 探索](25-ai-exploration.md) 的路径处理：**决定什么 → 已有证据 → 还缺什么 → 下一次查证与停止条件 → 采用／改造／自建／放弃**。先复用同任务材料，每条线索无需另建完整报告、加独立核查者或比较三家产品。

| 触发变化 | 下一步 |
|---|---|
| 升级或遇到具体阻塞 | 核目标版本的 changelog、文档与实现；把改变采用、使用或撤回判断的变化写回主专题，动态入口见 [13 前沿雷达](13-frontier-radar.md) |
| 发现新文章、工具或帖子 | 先回答它改变哪项选择；有具体未解问题才保留待验证入口，只有名称、宣传或热度的材料不进入推荐 |
| 配置事实变化或出现失败反例 | 复核实际加载与结果，按 [03](03-context-engineering.md) 和 [09](09-review-and-quality.md#3-给自己的-ai-配置做评估) 决定保留、缩减或撤回；少用不等于无用，定期检查也不要求增加新闻或插件 |

**按实际回答的问题更新状态。** 读完原文／源码可关闭资料问题；净收益、真实质量或长期维护没测，就保留这些未决问题。抓取失败记未核实，工具结束后仍要核目标结果。

以上是经验性阅读维护方法（原方法记录 2026-10-15），不刷新历史研究的日期或验证范围。后续候选见[研究队列](research/BACKLOG.md)；页末记录保留原日期、来源与勾选，不作为当前推荐、最新状态或执行承诺。

<details>
<summary>历史读取与待验证线索（需要追溯早期底稿时展开）</summary>

## 5.5 历史调查入口（2026-10-10）

早期社区工作流快照（Superpowers、Matt Pocock Skills、HumanLayer、Pi、Aider、OpenHands、Spec Kit）统一归入 [24 社区工作流](24-community-workflows.md)；2026-10 初轮官方规范与运行时核查归入 [来源审计记录](research/2026-10-10-audit.md)，后续研究队列见 [BACKLOG](research/BACKLOG.md)。

## 6. 历史读取记录与待验证线索

### 6.1 新线索怎样进入判断（2026-10-15）

新线索筛选现统一按上方[第 5 节](#5-什么变化值得继续跟进)与 [25 AI 探索](25-ai-exploration.md) 执行；以下归档十月各批次专项记录入口：

- **探索与评估基线**：外部探索系统与评测调查见[探索证据记录](research/2026-10-15-exploration-evidence.md)，三题检索先导见[实验记录](research/2026-10-12-experiment-records.md#三题检索先导实际结果与采用决定)，多轮退化指标复核见 [SlopCodeBench 记录](research/2026-10-13-slopcodebench.md)，评估准则见 [22 Agent 评估](22-agent-evaluation.md)。
- **开源项目维护与演进案例**：VibeTunnel 移植后内存所有权维护见[维护记录](research/2026-10-12-vibetunnel-maintenance.md)；alchemy-utils 从原型到 CSV 批处理优化见[演进记录](research/2026-10-12-alchemy-utils-evolution.md)；[simonw/research](https://github.com/simonw/research/tree/4f5f23ed56019c498baabe9063a646f50a386a73) 样本与 [Catalog Compare 数值核查](research/2026-10-10-catalog-compare.md)已并入对应专题。
- **Codex 专项核查**：官方 Cookbook 流程分析见[核查记录](research/2026-10-11-codex-cookbook.md)；连续性故障、OpenAI [skills 仓库](https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431)、[KPI 求助 #52835](https://github.com/openai/codex/discussions/52835) 与[跨会话记忆 #52372](https://github.com/openai/codex/discussions/52372) 分别归入[连续性记录](research/2026-10-10-codex-continuity.md)、[05 Skills](05-skills-and-plugins.md) 与 [Codex 专题](01-agents/codex.md)；交付案例见 [Ra & Apep 与 KPI 分析](research/2026-10-12-codex-delivery-cases.md)。
- **主干与领域专题归档入口**：任务打法与自建选型见 [15 任务打法](15-task-playbooks.md)、[16 自建 Agent](16-building-agents.md)；排障、治理、实测与长程模式见 [17 故障排查](17-troubleshooting.md)、[18 团队落地](18-team-adoption.md)、[19 实测记录](19-experiments.md)、[20 长程执行](20-codex-long-horizon.md)、[21 开源机制](21-agent-patterns.md)；多代理、评审与安全见 [08 多 Agent](08-multi-agent.md)、[09 评审](09-review-and-quality.md)、[10 安全](10-security.md)；计划纠偏、开发条件、社区核查与 Unreal 工具链见 [BAML 复核](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)、[开发条件记录](research/2026-10-12-development-conditions.md)、[社区范围记录](research/2026-10-12-community-source-records.md#11-社区脉搏的核实范围) 与 [UE 工具链](../domains/game-dev/unreal/01-toolchain.md)。

</details>
