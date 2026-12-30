# 12 · 资源索引

> 按要做的决定查找原始资料；采用条件回对应主专题，历史核查范围见第 6 节。

## 30 秒结论：从问题进入，不从名单安装

**要直接读当代高质量 AI Coding 知识，进入[前沿知识库](research/frontier/README.md)，而不是从外部链接列表逐篇找。** 五个模块包含真实团队做法、实证、反例和适用条件；值得全文读的原文另有精读入口。要照做则先进入[任务答案](../README.md#按目标开始阅读)，需要核当前产品/源码或继续找新方法时才用本页。

| 眼前问题 | 进入 |
|---|---|
| 应当给模型什么事实、指令、工具 | [任务与上下文](research/frontier/task-and-context.md) |
| 候选真正完成了吗；如何定位失败 | [运行验收](research/frontier/runtime-verification.md) |
| 模型、effort、流程或资源是否值得 | [模型与评测](research/frontier/models-and-evals.md) |
| 多轮、并行、切换账号/宿主如何接续 | [协调](research/frontier/coordination.md) |
| 如何演进旧系统、迁移、保持兼容 | [维护](research/frontier/maintenance.md) |

寻找新资料的方法见[25](25-ai-exploration.md)及[来源名册](research/2026-10-15-exploration-evidence.md#p46按团队追踪来源与漏检校准)。

## 1. 官方来源：核对用法与实现

**实际使用哪个宿主，就核哪个宿主的文档、真实安装版本与发布实现；不要把 API、CLI 和订阅当作同一个契约。** 以下是一手核查入口（2026-12-30 核关键当前入口；不表示安装或正式采用）。

| 产品／机制 | 一手入口 |
|---|---|
| Codex / ChatGPT | [产品文档](https://learn.chatgpt.com/docs/models) · [具体 CLI 版本](https://github.com/openai/codex/releases) · [SDK](https://learn.chatgpt.com/docs/codex-sdk) / [app-server](https://learn.chatgpt.com/docs/app-server) · [配置目录](https://learn.chatgpt.com/docs/config-file/config-reference) |
| OpenAI 模型 API | [API Docs](https://developers.openai.com/api/docs) · [价格](https://developers.openai.com/api/docs/pricing) · [工程案例](https://openai.com/index/harness-engineering/) |
| Claude Code | [官方文档](https://code.claude.com/docs)（[索引](https://code.claude.com/docs/llms.txt)） · [changelog](https://code.claude.com/docs/en/changelog) · [Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview) · [Anthropic Engineering](https://www.anthropic.com/engineering) |
| Claude API | [平台文档](https://platform.claude.com/docs) · [价格](https://platform.claude.com/docs/en/about-claude/pricing) |
| Google / Gemini | [Antigravity CLI 迁移](https://antigravity.google/docs/cli/gcli-migration/) · [Gemini API](https://aistudio.google.com/docs) · [历史 Gemini CLI](https://geminicli.com/)（旧 CLI 停用/过渡条件见[01](01-agents/gemini-cli.md)） |
| MCP / Skills / 插件 | [MCP 规范](https://github.com/modelcontextprotocol/modelcontextprotocol) · [Agent Skills](https://github.com/agentskills/agentskills) · [Claude 插件](https://github.com/anthropics/claude-plugins-official)，实际加载与行为另核 |

### Anthropic 工程文章：按问题选读

Anthropic [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)、[Context Engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)、[Evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)是有用的基础；近月更值得把 Anthropic、OpenAI 和实际工程案例放在一起比较，见[精读索引](research/frontier/README.md#额外精读特别值得全文深入读的文章)。[早期10组官方阅读入口](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/12-resources.md#anthropic-工程文章按问题选读)留作历史背景，不是最新实践排名。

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

先由[工具选路](decisions/skills-and-plugins.md)、[真实加载](research/frontier/task-and-context.md#effective-skill-release)及[用户症状](17-troubleshooting.md)定位缺口；有独立能力缺口再考虑工具，已有入口够用不添加。历史资源或作者教程不作为安装授权。

## 5. 什么变化值得继续跟进

仅在真实失败、独有新机制、公开原始数据或重要纠正改变工程决定时，核实际版本和完整原文，提炼进对应模块；值得阅读全文才保留精读。方案未试与产品/模型实际表现分开。[探索方法](25-ai-exploration.md) · [雷达](13-frontier-radar.md)。[旧研究队列](research/BACKLOG.md)仅历史候选，不是当前承诺。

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
