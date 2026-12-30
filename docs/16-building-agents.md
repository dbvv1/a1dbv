# 16 · 自建 Agent：什么时候值得、用什么搭

> 整页比较复用、改造与自建，详细证据见[比较证据](research/2026-10-12-long-task-evidence.md#p83整页构建agent的选择)与[既有核查范围](research/2026-10-12-long-task-evidence.md#16-页历史页头)。

> 前面的章节讲“怎么用现成的 Coding Agent”。这一篇讲**什么时候该自己搭**，以及各家的搭建方式。

## 1. 先问：真的需要自建吗？

**✅ 重复代码／CI／依赖维护，先复用现成 Agent 循环；产品化也可以复用，不必重写 harness。** 单次修改从 CLI／编码 SDK 起步，批量任务先用原生委派。按下面的路径选入口，再看第 2 节的 harness／部署对照。

```mermaid
flowchart TD
  Start["收到代码维护 / 产品化 Agent 需求"] --> FourQ{"通过四项前置检查？(多步复杂 / 价值够高 / 模型擅长 / 错误可恢复)"}
  FourQ -->|"任一项为否"| Simple["停在单次模型调用或确定性脚本工作流"]
  FourQ -->|"全部为是"| CLI{"现成 CLI 非交互模式 (claude -p / codex exec) 能否完整交付？"}
  CLI -->|"单次或批处理委派已覆盖"| UseCLI["直接复用现成 CLI + 仓库 CI 门禁"]
  CLI -->|"需嵌入自有服务或补跨次控制"| NeedCodeEnv{"任务是否需要完整代码工作区 (Bash / 文件原子编辑 / Git)？"}
  NeedCodeEnv -->|"仅调业务 API / 数据库工具"| ToolSDK["选业务工具循环 (Claude Tool Runner / OpenAI Agents SDK / Google GenAI AFC)"]
  NeedCodeEnv -->|"需要完整编码工作区"| DataBound{"工具输入输出与源码能否进入厂商托管控制面？"}
  DataBound -->|"合规允许，且需长程挂起 / 定时唤醒"| Hosted["选托管运行面 (Claude Managed Agents / OpenAI Agents API)"]
  DataBound -->|"要求自有基础设施 / 容器生命周期"| CodingSDK["选编码 SDK + 薄控制层 (Claude Agent SDK / Codex SDK / OpenHands SDK)"]
  CodingSDK --> CustomLoop{"现成 SDK 仍无法表达核心状态流或跨厂商路由？"}
  CustomLoop -->|"否"| KeepSDK["保留现成编码 SDK，仅外挂版本绑定与独立验收器"]
  CustomLoop -->|"是，且同题实测收益高于维护成本"| BuildOwn["手写最小 Agent 循环 (保缓存前缀 + MRTR + 独立退出码门禁)"]
```

**有明确质量、成本或时延目标时，比较成熟替代与自建；把环境、适配和人的接收一起计入。** 目标枚举、版本、审批、交付状态或领域验收缺什么，就只补对应薄层。额外层没有改善结果，或下一次修改的维护负担抵消收益时，撤掉该层、保留验收边界。

**任何一条答案为“否”，就停在更简单的方案（单次调用或固定工作流）；四条检查来自 Anthropic 官方 Skill**：

1. **复杂度**：任务是否多步骤、难以事先完全写清？
2. **价值**：结果是否值得更高的成本和延迟？
3. **可行性**：模型是否擅长这类任务？
4. **出错代价**：错误能否被发现和恢复（测试、评审、回滚）？

**依据**：四问来自 [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) 与 Anthropic 官方 Skill（入口见[页末来源](#来源)）；复用、改造与自建的比较见下节。核实 2026-10-22。

### 当前最高水平

**跨产品控制、模型接入或可观测性确有缺口，且愿承担平台维护，才借鉴自建路线。** Ramp／Sam Kronick 的 10月20日 Laminar 复盘是领先工程参照：团队尝试多种路线后，选择自己控制跨产品交互、模型选择／接入与观测，自建后仍承担升级、人审和值班。独立于它的 Spotify 6月3日复盘继续复用 Agent SDK；Anthropic 在 [Scaling Managed Agents with stable interfaces](https://www.anthropic.com/research/managed-agents)（2026-04-08）中也披露：早期为解决 Sonnet 4.5“上下文焦虑（临近窗口上限提前草率收尾）”而写进 harness 的上下文重置逻辑，在升级到 Opus 4.5+ 后反而成了死重（dead weight）。模型演进会不断淘汰硬编码的补丁式 harness，本仓据此给条件默认，不把自建循环当长期护城河。

| 主要选择 | 领先替代／反例 | 本仓决定 |
|---|---|---|
| 代码维护循环 | 现成原生／通用 harness、自建平台；Databricks同模型比较与9月独立研究并未确立通用冠军 | 先复用；明确质量／成本目标时先比较另一成熟实现，保审批、工具与历史契约 |
| 产品控制与二改 | Ramp统一平台、Spotify编码SDK、Shopify领域证明链 | 先保留现有循环，只补缺失的版本、权限、接收或产品行为；无独特收益或现成能力追上就删重复责任 |
| 业务工具与工作区 | 普通SDK runner＋服务端工具、编码SDK、应用内SandboxAgent | 按需要的工具／工作区选，不因需要文件就从零写循环 |
| 托管还是自运维 | Managed／Agents API、自托管执行面、应用内SDK | 先核控制面数据和运行责任，再选部署；自托管沙箱不等于数据不出网 |
| 工具、上下文与批量调用 | 当前工具搜索／压缩／程序化调用；受限窗口改造与宽窗反例 | 先复用已有机制，只有实际失败仍在才改该部分，按任务形状决定是否批处理 |
| 权限、凭证与外部写入 | 宿主审批／vault与应用执行的自定义函数 | 宿主覆盖的复用；应用保授权、结果记录和未知结果对账，不把隐藏密钥当授权限制 |
| 验收、结束与成本 | outcomes、测试／人审；正确补丁但运行超时的反例 | 同时报是否达标、是否结束、真实成本与下一次修改；不以循环返回或API成功判完成 |

当前工程取舍、旧代独立实验与当前接口契约的区分见[研究记录](research/2026-10-12-long-task-evidence.md#p83整页构建agent的选择)。

**依据**： [Ramp Laminar 复盘（10-20）](https://builders.ramp.com/post/building-laminar)、[Spotify 6月3日复盘](https://engineering.atspotify.com/2026/6/code-with-claude-coding-is-no-longer-the-constraint)、[Anthropic Managed Agents 架构演进（04-08）](https://www.anthropic.com/research/managed-agents)； [研究记录](research/2026-10-12-long-task-evidence.md#p83整页构建agent的选择)、本节同题比较；核实 2026-12-08。

### 同一个维护请求，三种实现怎么接收

**先复用现成 CLI／编码 SDK；只有跨次目标、版本或接收责任确有缺口，才在编码 SDK 上补薄控制层。** 比较固定题目：修复 CI 或升级依赖，审查期间主干又有改动，下一轮仍须保住新代码并交付。三条路线交同样的当前版本修改、全部目标处置和检查结果；不是用单次 CLI 对比整个平台的功能数量。

| 路线 | Agent 做什么 | 跨次责任由谁承担／何时采用 |
|---|---|---|
| 现成 CLI／编码 SDK | 找代码、修改、运行检查 | 人与已有 CI／任务系统核当前版本和接收；任务已可完整交付时保留 |
| 原生委派 | 拆分批量目标，回收子任务结果 | 先核原生接口能否列全目标、报告失败并保留人工接管；已覆盖就不另建调度层 |
| 编码 SDK＋自有薄控制层 | 同样的读改测，不重写模型推理步骤 | 程序只补缺失的目标清单、版本绑定、审批、交付记录与领域验收；这些责任确有缺口或有可验收益才加 |

**复用不等于绑定模型厂商的原生 harness。** Databricks 的生产代码库历史任务比较给另一成熟实现留下选择空间；独立原生／通用框架研究也未确立平均优势。换实现时，Agent 运行同类任务并交结果，人核质量、完成行为及维护投入；未保住所需契约就退回原组合。

**把准备和再改也算进去。** Spotify 的数据迁移复盘（Devon Edwards Joseph，2026-04-22）在当时不能外取 schema／文档的受限入口下，因全量提示难维护而放弃 Scio 分支。若新需求持续膨胀提示／映射，先收窄覆盖或改善接口。Agent 查当前代码并验证，人决定业务语义、风险和接收；继续的 dbt／BigQuery 路线因缺构建时单测，仍由下游团队手测。

**依据**： [Databricks 生产代码库历史任务比较](https://www.databricks.com/blog/benchmarking-coding-agents-databricks-multi-million-line-codebase)、[Spotify 数据迁移复盘（2026-04-22）](https://engineering.atspotify.com/2026/4/background-coding-agents-dataset-migrations-honk-part-4)、[Ramp Laminar 复盘（10-20）](https://builders.ramp.com/post/building-laminar)； [独立原生／通用框架研究](https://arxiv.org/html/2609.11987)、同题比较口径；核实 2026-10-22。

### 专用维护：先现成入口，再补领域证明链

**✅ 先核现成入口是否已经覆盖扫描与接收状态。** 当前 Claude Security 支持持续扫描、发现状态和修复跟踪；Codex Security 支持整仓／提交扫描、可编辑威胁模型、隔离验证及待人审补丁。满足组织验收时不重复自建平台；资格、数据和费用条件须分别核对，功能文档不证明哪家效果最好。

**保留任务自己的证明条件，而不是固定角色数。** Shopify 的生产实践要求验证经过真实应用入口，并因共享端口、数据库和 fixtures 而顺序运行 Verifier；Anthropic 参考方法则强调独立验证环境。Agent 可生成候选、测试和修补，人定实际部署边界与有效影响；能隔离目标资源再考虑并发，不能靠增加 reviewer 弥补共享状态污染。

**⛔ 不把官方参考仓当作有人维护的生产依赖。** Anthropic 固定参考版本已声明不再维护，其 C/C++ ASAN 验证也不能原样替代 Web 应用验收。值得借的是验证边界；源码的总 passed 仍允许部分检查缺测，接收必须消费分项。现成入口已满足要求就撤掉重复编排，确有领域缺口才保留适配，详见[固定源码与比较](research/2026-10-12-long-task-evidence.md#p57续补专用入口与领域证明链)。

内网工具优先接已有 MCP／CLI（见 [04](04-mcp.md)）；若工具输入输出也不得出网，先排除不符合数据边界的路线，细节见 §4.5。

**依据**： [Claude Security 文档](https://support.claude.com/en/articles/14661296-use-claude-security)、[Codex Security 文档](https://help.openai.com/en/articles/20001107-codex-security)、[Anthropic 固定参考版本](https://github.com/anthropics/defending-code-reference-harness/tree/d3bea6b5793b5f3d59a75ebe69a58efa88383145)、Shopify／Anthropic 团队原文； 团队分工取舍； [固定源码与比较](research/2026-10-12-long-task-evidence.md#p57续补专用入口与领域证明链)；核实 2026-10-22。

## 2. 两个关键问题：谁提供 harness，谁提供部署

**harness 管循环与上下文，部署管运行位置；先把“循环归谁、沙箱归谁、会话状态存哪”拆开对照，再定技术栈。** Anthropic 在 Managed Agents 中将 Agent 虚拟化为 `session`（只追加事件日志）、`harness`（调模型与路由工具循环）与 `sandbox`（执行环境）三层解耦接口；OpenAI、Google 与开源 OpenHands 在 2026 年底也收敛出清晰的对应分层。

### 2026-12 四大路线 SDK 与托管契约精细对照

| 路线与 2026-12 基线包 | Harness 与状态归属 | 部署与沙箱边界 | 内置工具与 MCP 契约 | 审批、数据驻留与关键踩坑 |
|---|---|---|---|---|
| **Anthropic**：[`claude-agent-sdk`](https://pypi.org/project/claude-agent-sdk/) `0.2.190` / TS [`0.3.337`](https://www.npmjs.com/package/@anthropic-ai/claude-agent-sdk) 与 [Managed Agents](https://platform.claude.com/docs/en/managed-agents/overview)（`2026-04-01`） | Agent SDK 复用本地捆绑 Claude Code CLI 循环与会话文件；Managed Agents 服务端持久化 `session` 事件流，支持断线恢复与独立 `outcomes` 评判 | Agent SDK 由应用自托管；Managed Agents 由 Anthropic 托管容器（`\$0.08`/h）或接入自托管沙箱（控制面仍过云端） | 内置读写、编辑、Bash、搜索、子 Agent、Hook；原生支持 MCP（Managed 内支持 MCP 隧道与 vault 出口凭证替换） | Managed 内置工具默认 `always_allow`、MCP 默认 `always_ask`；Agent SDK `auto` 模式下遇未过安全分类器的动作直接 `is_error: true` 退出 `1`；Tool Runner 已自动续接 `pause_turn` |
| **OpenAI**：[`openai-agents`](https://pypi.org/project/openai-agents/) `0.26.2` / TS [`0.23.1`](https://www.npmjs.com/package/@openai/agents)、[`openai-codex`](https://pypi.org/project/openai-codex/) `0.174.0` 与 [Agents API](https://developers.openai.com/api/docs/guides/agents) | Agents SDK 为应用内开源循环与 handoff（可挂 `SandboxAgent`）；Codex SDK 经本地 `app-server` 驱动固定 CLI；Agents API 为托管 Codex harness（[Agent Builder 已于 2026-11-30 关停](https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder)） | Agents／Codex SDK 跑在自有机器或容器；Agents API 可选 OpenAI 托管沙箱、自托管沙箱或纯函数无沙箱 | Codex SDK 带完整 shell、文件补丁与 MCP；Responses / Agents API 支持 `tool_search` 按 `namespace` 延迟加载与程序化工具调用 | Agents API 仅支持美国数据驻留且**不支持 ZDR**；Codex CLI `0.169+` 在未信任目录（含新 CI Runner）先核真实授信和加载，`--trust` 会持久保存项目授信，见 [Codex](01-agents/codex.md#36-从说明到可验证配置最小-configtoml-与非交互执行模板) |
| **Google**：[`google-genai`](https://github.com/googleapis/python-genai) GA 统一 SDK（淘汰旧 `google-generativeai`），重编排对照 [`google/adk-python`](https://github.com/google/adk-python) | GenAI SDK Tool Runner 在 `generate_content()` 或 `chats.create()` 内直接接收 Python 函数，从签名与 docstring 生成 schema 并自动循环调用（默认上限 10 轮）；复杂状态图与评测生命周期升级用 ADK | 应用自托管（可配合 Cloud Run 或 Vertex AI Agent Engine 托管运行） | 零内置本地代码改写环境，纯靠宿主传入 Python 可调用对象或 MCP 适配工具；不绑死特定工作区目录结构 | 极轻量的业务工具起点；但默认 10 轮自动循环不自带文件冲突锁、幂等对账或进程沙箱，写文件／跑 shell 必须由宿主自行封装容器与超时 |
| **OpenHands**：[`OpenHands/software-agent-sdk`](https://github.com/OpenHands/software-agent-sdk)（配套平台 `v1.51.0`，Python / TS / REST） | `Agent` + `Conversation` 强类型事件流架构，完整公开动作提议、状态序列化与 EventStream 压缩，支持任意兼容模型网关 | 既可直跑本机 `workspace=cwd`，也可经 `Agent Server`（REST / WebSocket）调度一次性 Docker 或 Kubernetes 隔离工作区 | 模块化工具包：`TerminalTool`、`FileEditorTool`、`TaskTrackerTool` 及 MCP 客户端；同为 OpenHands CLI 与 Agent Canvas 引擎 | 源码默认确认策略含 `NeverConfirm`，不等于开箱带人工审批；`Agent Server` 具宿主操作权限，常驻部署必须先加网络与强鉴权隔离 |

下面保留按控制深度递进的生态内分层对照，方便先定控制责任再选包：

| 方案层级 | 你写什么 | harness | 部署 | 自带的工具 | 适用 |
|---|---|---|---|---|---|
| **底层模型 API（Claude Messages / OpenAI Responses）** | 请求、client-tool 执行与续接 | 自己写 | 自己托管 | 自定义 client tools＋可选服务端工具 | 跨厂商路由或现成循环无法表达控制流 |
| **轻量工具循环（Claude Tool Runner / Google GenAI AFC / OpenAI Agents SDK）** | 只写 Python/TS 工具函数与交接规则 | SDK 提供自动函数调用循环；应用在工具边界加控制 | 自己托管 | 自定义函数＋可选 `SandboxAgent`／服务端工具 | 调用业务 API、无需重型本地编码环境时的首选起点 |
| **自托管编码 SDK（Claude Agent SDK / Codex SDK / OpenHands SDK）** | 提示词 + 工作区与权限选项 | 现成成熟编码 harness（内置读写、编辑、Bash、搜索、会话恢复） | 自己托管（本机 / Docker / K8s） | 内置文件与终端工具 + MCP | 在自有基础设施与合规边界内跑生产级编码 Agent |
| **全托管长程运行（Claude Managed Agents / OpenAI Agents API）** | Agent 配置 + 自定义工具回执 + outcome rubric | 厂商运行长程循环与自动压缩 | 厂商托管容器（或挂自托管沙箱） | 容器内 Bash、文件、代码执行 + Skill + MCP | 长时异步任务、定时巡检、不想自运维沙箱池且符合数据驻留要求 |

当任务只需挂几个受控业务函数或只读诊断工具时，**Google GenAI SDK 自动函数调用**与 **OpenHands SDK 容器化工作区**的最小启动心智差异如下（两段均为官方公开接口形状，按有无代码工作区需求二选一）：

```python
# 1) 仅调业务函数、无本地代码仓改写需求：Google GenAI SDK Automatic Function Calling (默认最多自动迭代 10 轮)
# from google import genai
# from google.genai import types
# def query_ci_status(commit_sha: str) -> dict[str, str]:
#   """Return deterministic CI status for a 40-char Git commit SHA."""
#   return {"sha": commit_sha, "status": "passed"}
# client = genai.Client()  # 自动读取环境变量 GEMINI_API_KEY
# resp = client.models.generate_content(
#   model="gemini-3.1-pro", contents="Check CI for 158f0a7f",
#   config=types.GenerateContentConfig(tools=[query_ci_status]),
# )

# 2) 需要完整终端 + 文件原子编辑 + Docker/K8s 工作区：OpenHands Software Agent SDK
# import os
# from openhands.sdk import LLM, Agent, Conversation, Tool
# from openhands.tools.file_editor import FileEditorTool
# from openhands.tools.terminal import TerminalTool
# agent = Agent(
#   llm=LLM(model="gpt-6.2-sol", api_key=os.environ["LLM_API_KEY"]),
#   tools=[Tool(name=TerminalTool.name), Tool(name=FileEditorTool.name)],
# )
# conv = Conversation(agent=agent, workspace=os.getcwd())  # 生产环境应显式配置确认策略与容器沙箱
```

**依据**： [Claude Managed Agents 文档](https://platform.claude.com/docs/en/managed-agents/overview)、[AWS Bedrock Managed Agents 事件参考](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-managed-agents-bedrock-reference.html)、[OpenAI Agents 指南](https://developers.openai.com/api/docs/guides/agents)、[Agent Builder 关停迁移公告](https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder)、[Google GenAI Python SDK](https://github.com/googleapis/python-genai)、[OpenHands Software Agent SDK](https://github.com/OpenHands/software-agent-sdk)；核实 2026-12-08。

<a id="3-怎么选"></a>

## 3. 选定 SDK 后，固定运行契约

**两个容易混淆的点**：
- **Tool Runner 不等于 Claude Agent SDK。** 前者（以及 Google GenAI SDK 的自动函数调用）不自带本地代码仓的读改测防护环境，但可接自定义工具和服务端搜索／代码执行；后者提供完整 Claude Code 编码 harness。截至 2026-10-10，Python 版 Agent SDK 的官方发行包已捆绑 Claude Code CLI，默认无需另外安装；可用 `ClaudeAgentOptions(cli_path=...)` 指定其他 CLI。见[官方 README 固定来源 S6](research/2026-10-10-audit.md)。
- **Agent Skills 不等于 Managed Agents。** 前者是给模型按需加载的知识包，后者是托管的会话、循环与容器运行环境。

**需要自管工作区，先核现成 SDK 的沙箱接口。** OpenAI `SandboxAgent` 与 OpenHands `Agent Server` 都把应用内编排与文件／命令执行环境分开；已有编码 SDK 足够时不换，仅缺计算面的提供方或容器生命周期控制时先比较这两条现成路径。

**应用仍负责自己执行的业务动作。** Agents API Functions 或 Managed Agents `agent.custom_tool_use` 不会因挂载了容器环境就自动在沙箱内执行你的外部业务函数。保留授权与执行结果，断线先查 pending actions、复用原调用结果；注意 Managed Agents 内置工具若 120 秒无 tool runner 认领，服务端会自动写入 `is_error: true`，而动作结果未知时必须先对账，细节归 [20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)。

**主流 Agent SDK 与协议包版本基线（2026-12-08 核实）**：
- **Claude Agent SDK**：TypeScript [`@anthropic-ai/claude-agent-sdk`](https://www.npmjs.com/package/@anthropic-ai/claude-agent-sdk) **`0.3.337`**、Python [`claude-agent-sdk`](https://pypi.org/project/claude-agent-sdk/) **`0.2.190`**（同步跟进 CLI `v2.1.337`–`v2.1.340`；`auto` 模式下遇未完成安全分类审查的动作默认以 `is_error: true` 退出 `1`）。
- **OpenAI Agents / Codex SDK**：TypeScript [`@openai/agents`](https://www.npmjs.com/package/@openai/agents) **`0.23.1`**、Python [`openai-agents`](https://pypi.org/project/openai-agents/) **`0.26.2`**；本地驱动包 [`openai-codex`](https://pypi.org/project/openai-codex/) **`0.174.0`**（未信任目录保持真实权限边界，核合法授信和实际加载；扩展包 `@openai/agents-extensions/experimental/codex` 提供 `codexTool()` 将子任务路由给工作区 Codex）。
- **Google GenAI / OpenHands / 图编排与 MCP SDK**：Python [`google-genai`](https://github.com/googleapis/python-genai) `1.0+` GA；[`OpenHands/software-agent-sdk`](https://github.com/OpenHands/software-agent-sdk)（配套 `v1.51.0`）；Python [`langgraph`](https://pypi.org/project/langgraph/) **`1.2.25`**；MCP 官方 SDK TypeScript [`@modelcontextprotocol/sdk`](https://www.npmjs.com/package/@modelcontextprotocol/sdk) **`1.32.2`**、Python [`mcp`](https://pypi.org/project/mcp/) **`2.3.0`**（完整支持 `2026-07-28` GA 无状态 Streamable HTTP 与 MRTR）。

**复用 SDK 时，先固定运行契约，不急着重写循环**：
- Claude Python SDK 优先使用捆绑 CLI；显式 `cli_path` 会改用另一套运行时。当前文档和固定源码支持省略 `setting_sources` 时继承文件配置，`[]` 关闭 user／project／local 来源；产品或 CI 应显式选择来源与 `cwd`，但空列表不关闭 managed policy、全局配置及独立的自动记忆。
- Codex Python SDK 的发行包带固定 CLI runtime，通过本地 `app-server` 通信；需要自定义客户端的认证、审批和事件交互时选 `app-server`，普通自动编码仍用 CLI／SDK。
- CLI／SDK 更新会带来默认模型和环境行为变化。Anthropic 自己的 issue-triage 因默认模型改变而失败，维护者用显式模型修正；这支持锁定可用的模型与运行时组合，不支持为了防升级就自建 harness。
- 先核所用版本，再保留教程兼容层。Python Tool Runner 当前固定源码已自动续接 `pause_turn`，旧官方 Skill 仍指导另套重启循环；迭代到上限仍可能返回暂停态。Agent 交停止原因与结果，人按任务接收，见[版本反例](research/2026-10-12-long-task-evidence.md#p83整页构建agent的选择)。
- `app-server` 是自定义客户端接口，不是现成公网托管服务；当前 WebSocket 仍实验性，非 loopback 默认可能无认证，不能直接暴露。普通自动编码保 CLI／SDK，远程产品另核受支持部署与认证。

固定实现、测试定义及维护者原帖见 [S6a 选型补核](research/2026-10-10-audit.md#s6a--2026-10-15-sdk托管选型补核)；源码和当前文档不证明读者已经安装对应版本。

**依据**： [OpenAI SandboxAgent](https://developers.openai.com/api/docs/guides/agents/sandboxes)、[Agents API Functions](https://developers.openai.com/api/docs/guides/agents-api/tools/functions)、[app-server 当前契约](https://learn.chatgpt.com/docs/app-server)、[OpenAI Agents JS 工具指南](https://openai.github.io/openai-agents-js/zh/guides/tools/)、Claude／Codex SDK 固定文档； [S6a 选型补核](research/2026-10-10-audit.md#s6a--2026-10-15-sdk托管选型补核)；核实 2026-12-08。

**用 Codex TypeScript SDK 交截图时，必须把问题文本与图片放在同一轮：**
- **调用写法**：向 `thread.run` 同时传入非空 `{ type: "text", text: "检查窄屏提交按钮是否被遮挡" }` 与 `{ type: "local_image", path: imagePath }`。
- **单传图片必败原因**：CLI 空提示检查在无文本时会直接报 `No prompt provided via stdin` 而不发请求（见 [SDK 文本拼接源码](https://github.com/openai/codex/blob/295eca93394bb83a6ec8e0841033f3997f97fcbd/sdk/typescript/src/thread.ts#L145-L158) · [CLI 空提示检查](https://github.com/openai/codex/blob/295eca93394bb83a6ec8e0841033f3997f97fcbd/codex-rs/exec/src/lib.rs#L2554-L2559) · [Issue #60996](https://github.com/openai/codex/issues/60996)，2026-11-21 核实）。

### 工具外派时，分别验证框架回传与服务端关联

**🧪 已用 Python Agent Framework 且外部服务按 provider ID 存结果时，先核原始 ID，再用函数中间件取得调用上下文。** Core 1.22.0／1.24.0 无函数中间件时，工具 context 没有 ID，框架回传结果却仍带 ID；按工具名、参数或完成顺序配对会漏掉同参并发调用。先跑[可复制对照与临时取值入口](../experiments/agent-framework-call-id/README.md)，不为这个缺口重写整个循环。

本次真框架、脚本模型与内存代理的 9 场景在三个版本都符合预期，包含流式、逆序完成和失败路径。特别是空 provider ID 会被框架回填，**metadata 非空不能证明 ID 来自 provider**；须在适配器边界先核来源。只有框架内执行的工具无需加这层，跨会话回放与真实服务尚未验收。

**依据**：[真实使用者 #9454](https://github.com/microsoft/agent-framework/issues/9454)、[固定源码与实际输出](../experiments/agent-framework-call-id/README.md#真框架脚本模型的对照结果)；核实 2026-10-31。临时键尚非公共 API 保证，升级重测。

## 4. 设计要点（不管用哪家）

**先按工具面、上下文、组合调用、质量评判、安全成本与最小循环契约的顺序补缺口，每一层都先复用现成机制。**

### 4.1 工具面：先用 Bash 求广度，再把关键动作提升为专用工具
**先核宿主与已有 CLI；缺少下列可识别、可执行的契约时，再把动作提升为专用工具。** Anthropic 的 Agent 设计指南强调专用工具便于表达操作契约。

| 情况 | 原因 |
|---|---|
| **需要把关** | 难以撤销的动作（调外部 API、发消息、删数据）适合放在确认之后。`send_email` 工具容易拦截，`bash -c "curl -X POST …"` 不容易 |
| **需要防过期** | 带唯一匹配检查与临时文件原子替换的 `atomic_edit` 工具可拒绝在过期上下文上静默写坏代码；裸 `sed` 或整文件覆盖不提供该契约 |
| **需要多轮补参或渲染** | MCP `2026-07-28` GA 的 `resultType: "input_required"`（MRTR，`SEP-2322`）允许无状态工具中途向宿主请求缺失参数或人工确认，与工具报错 `isError: true` 严格区分 |
| **需要并行** | `grep`、`glob` 等只读专用工具便于声明并发安全性；Bash 中独立读取也可并行，但须由宿主或调度方判断依赖与副作用，不能仅凭工具名决定 |

这和 [10 安全](10-security.md) 的结论一致：**关键动作要有明确的权限和执行边界，不能只审命令字符串**；相关审批案例和样本局限统一在 10 维护。

**先复用审批，但核清实际执行者。** Managed Agents 内置 toolset 默认 `always_allow`，MCP 默认 `always_ask`；必须人工把关的动作明确设为 `always_ask`，`auto` 不是固定人工检查点。应用自定义工具不归该策略管，在实际工具执行前做授权检查，不能把生成工具结果当审批。

**依据**： [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)、[Managed Agents 权限契约](https://platform.claude.com/docs/en/managed-agents/permission-policies)、[MCP 2026-07-28 正式版说明](https://blog.modelcontextprotocol.io/posts/2026-07-28/)； [10 安全](10-security.md)；核实 2026-12-08。

### 4.2 上下文：先复用按需加载，再按 API 契约保缓存
**先复用按需加载与缓存契约，再补自己的上下文逻辑。**
- 多工具先试宿主已有的工具搜索和 Skill，不手写发现循环。Claude 的 deferred tool search 用引用加载定义；自建 GPT‑6.2 Responses Agent 若工具目录固定，先用托管搜索：在 `tools` 加 `{"type":"tool_search"}`，按用途用 `namespace` 分组，只给不常用的组内 function 加 `"defer_loading":true`。常用的直接保留；工具集合要按运行时业务信息筛选、无法预先声明时，再用客户端搜索。
- **先验调度再比省了多少。** 托管搜索回来的 `tool_search_output` 是加载记录，不是要应用执行的工具；用随后 `function_call` 的 `namespace` 和 `name` 找处理器，以该调用的 `call_id` 回 `function_call_output`。例如同一个 PR 查测试状态，固定模型和工具目录，对照全部预载与按需加载，核调用是否正确、任务是否完成，再比整项用量与时间；只声明调用方获准的工具，调用前仍按参数核权限；延迟加载不是权限控制。
- 需要中途改变业务工具时，先查目标模型／平台支持的追加接口：Claude 支持的模型可追加 system 消息，inline-tools beta 可追加工具定义；**绝不在轮次中途拼接时间戳、Git 状态到顶层 `system` 或打乱 `tools` 列表顺序**，否则首字节起就会击穿整段 Prompt Cache；普通增删顶层 `tools` 不能当作保缓存的追加接口，也不要为保缓存拒绝必要的模型或权限调整。顶层工具、系统、消息与 effort 的分层规则统一见 [02 缓存边界](02-models-and-cost.md#2-价格快照api-美元百万-token)。
- 长任务先用现成 harness 的上下文编辑、压缩与跨会话记录；只有所需状态或控制流无法表达时，才补自己的逻辑。

**出现容量或停滞问题，先改对应机制，不直接换整套循环。** Lewis 的 8月同模型对照在紧窗口有效、宽窗不保持同样优势；对照是满窗即停的顺序记录，不是已有压缩的当前 CLI。Agent 保留原始记录并交接收结果，人核干预是否真的触发、是否改善任务；原缺陷消失就撤重复逻辑。

**依据**：[Claude 工具搜索](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool)与[中途变更](https://platform.claude.com/docs/en/build-with-claude/mid-conversation-system-messages)、[Lewis 8月同模型对照](https://arxiv.org/html/2608.26218)与[选型反例](research/2026-10-10-audit.md#s6a--2026-10-15-sdk托管选型补核)（核实 2026-10-22）；[Responses 工具搜索](https://developers.openai.com/api/docs/guides/tools-tool-search)（核实 2026-11-22）。Python SDK 3.53.0 捕获了预载／延迟加载的两种请求，并用模拟响应跑通同名函数分流和回传；未测线上发现、缓存或成本，不是 Codex 配置。

### 4.3 组合工具调用：程序化工具调用
**🧪 只在代码能替代中间判断时采用**：批量独立查询、大结果过滤／聚合，或后续参数可由代码直接算出的依赖调用，先试现成 API／harness 的程序化工具调用；每步都要模型重新判断、用户审批或保留原生引用／文件时，默认直接调用，不因“调用多”就改写循环。Anthropic 与 OpenAI 当前文档均按任务形状区分；前者还报告过顺序单调用评测成本上升、质量未变的反例。

**先验适配层，再启用**：API 支持不等于所用框架已支持。OpenAI Responses 路径须保留程序事件、原始调用来源 `caller` 和结果关联；缺失时留在直接调用或换已支持该契约的接口，不能只加一个开关。普通业务工具仍先用 Tool Runner／Agents SDK，不新增自建 harness。限制：节省与兼容性都依赖具体任务、版本和执行路径，真实失败及固定源码详见 [S6b](research/2026-10-10-audit.md#s6b--2026-10-15-程序化工具调用的采用边界)。

**依据**： [Claude 程序化工具调用](https://platform.claude.com/docs/en/agents-and-tools/tool-use/programmatic-tool-calling)、[OpenAI 程序化工具调用](https://developers.openai.com/api/docs/guides/tools-programmatic-tool-calling)、固定源码； [S6b 采用边界](research/2026-10-10-audit.md#s6b--2026-10-15-程序化工具调用的采用边界)、采用判断；核实 2026-10-22。

### 4.4 质量：把“完成标准”交给独立的评判者
**把完成标准交给独立评判者，并读取确定性退出码或 outcome result 判断是否达标。**
- Managed Agents 的 **outcomes** 用独立上下文的 grader，按明确 rubric 在迭代上限内反馈。应用应读取 outcome result：`satisfied` 才表示 rubric 满足，迭代耗尽、失败或中断须另行处理；转为 `idle` 不等于达标。模型评分不替代测试或人工验收，见 [22](22-agent-evaluation.md)。
- 自建或封装循环时，**模型不再发出 tool call 只代表“提议结束”，不代表“任务完成”**：必须由循环外层的确定性验证命令（测试、类型检查、门禁脚本）校验退出码为 `0` 后才放行，否则将标准错误输出注回下一轮继续修复。这正是 [14 规律一](14-synthesis.md#1-规律一验证覆盖与自主权分开判断) 的落地：干活的和评判的分开。

### 4.5 安全与成本

**先复用现成执行环境的安全、预算与停止机制，再补自己的控制；数据边界不合格的路线直接排除。**
- **请求超时不等于整项任务截止时间**：先核实际 SDK／传输版本的 `timeout` 限制连接、读写等待还是整次请求，再核 SDK 与应用各自的重试、退避及流读取范围。需要限制整项任务耗时时，优先用现有执行环境的总时限与取消机制，确认覆盖重试等待和工具步骤；仅调小 `timeout` 或设置 `max_retries` 不足以保证按时停止。OpenAI Python SDK 的 HTTPX2 读超时与 Go 的整次请求超时提供不同契约，详见[固定证据](research/2026-10-12-long-task-evidence.md#请求超时重试与整项任务截止时间)。普通 API SDK／HTTP 客户端契约不等同于 Codex／dot 的停止行为；动作结果未知时按 [20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)对账。
- **长期凭证尽量留在执行环境外**：Managed Agents 云沙箱 vault 可在出口替换占位符；限制目标 host，支持时优先只在请求 header 注入。隐藏密钥不等于限制其使用权限；自托管沙箱需自己的凭证处理。
- **先选预算范围**：Claude CLI／Agent SDK 的运行预算按客户端 API 费用估算，恢复历史费用不纳入本次上限；Managed Agents 则按会话累计公开标价，达到后暂停新增模型请求并保留历史与沙箱。托管仍允许执行中的请求及其工具完成并超额，不能当作总账绝不超支。跨任务额度需应用另行累计。
- **内网工具不必等于自建循环**：Managed Agents 可自托管沙箱，让执行、文件和网络出口留在己方；但工具输入输出仍发送到 Anthropic 控制面。若要求这些内容也不得出网，这条路径不合适，换 SDK 也不自动改变云模型的数据边界。
- **先按数据硬约束排除部署路线**：当前 OpenAI Agents API 仅支持美国数据驻留、不支持 ZDR，自托管沙箱也不改变；不符合要求就不采用该服务，换 SDK 仍须另核模型服务的数据边界。
- **只开启需要的联网工具**：Managed Agents 的 `limited` 云环境 `allowed_hosts` 也约束 `web_search`／`web_fetch`，工具与环境的域名名单须匹配；自托管沙箱的防火墙不限制这类服务端工具，仍需单独约束。
- **有限选项判断有缺口才试决策接口**：反复出现的语义路由、分类或检查项预筛，现有规则／模型在质量、等待或成本上不足时，再比较 OpenAI Decisions API 或开源决策模型；不把开放式规划整体改成选项打分。误报、漏报、复核和升级计入总成本，无净收益就撤回。阈值须按目标任务校准，回退与权限由程序守住，详见 [02](02-models-and-cost.md#21-新类别决策模型2026-09-起)及[原始契约与比较范围](research/2026-10-10-audit.md#s1d--2026-10-16-决策接口的评分与执行边界)。

**自建 GPT‑6.2 Sol／Astra 的后台代码审查：要续流，还是要折扣？** 需要看实时输出时，用 `background=True, stream=True`，窗口留默认 `soonest`；保存 response ID 和最后事件序号，断线后按 `starting_after` 接回。能等时，改用 Standard 的非流式 HTTP：`background=True, service_tier="default", stream=False, background_options={"completion_window": "2h"}`（也可选 `8h`）；记录 response ID，用 webhook 唤醒或查询终态，不能把非流式响应事后变成事件流。

- 窗口针对**每次模型响应**，不包应用调工具后的整条任务。工具返回后另发请求：保持同一 API 项目、模型、处理档和窗口，沿用仅用于关联排队的 `continuation_id`；历史要另用 `previous_response_id` 或显式重放，工具结果带原 `call_id`。整项任务仍须单独计时。
- **先核临时留存，再算全链路费用。** 支持折扣窗口的 ZDR 项目即使按 `store=false` 处理，也会[临时保存应用状态](https://developers.openai.com/api/docs/guides/your-data#responses-api)供执行和取回；官方约 10 分钟只指默认窗口。若不允许这类留存，不选后台窗口。次日改用普通 Standard 复审时，不能复用折扣窗口写入的提示缓存；用实得缓存与用量核算初审加复审成本。
- **已核版本**：用 `httpx.MockTransport` 测 Python SDK 3.52.0／3.53.0。前者拒绝 `background_options`，没发 HTTP；后者捕获了「新建 → 按 ID 读取 → 带工具结果续接」三步，确认队列 ID 与历史 ID 分开传。只验证 SDK 发出的请求，未测线上权限、排队、费用，不是 Codex／Work 的长任务设置。见[官方后台模式](https://developers.openai.com/api/docs/guides/background#use-discounted-completion-windows)。

**依据**： [outcomes 契约](https://platform.claude.com/docs/en/managed-agents/define-outcomes)（2026-10-15 UTC+8）、[vault 与适配范围](https://platform.claude.com/docs/en/managed-agents/vaults)、[CLI reference](https://code.claude.com/docs/en/cli-reference)、[Session budgets](https://platform.claude.com/docs/en/managed-agents/budgets)、[Self-hosted sandboxes](https://platform.claude.com/docs/en/managed-agents/self-hosted-sandboxes)、[Agents API 概览](https://developers.openai.com/api/docs/guides/agents-api/overview)、[web 工具限制](https://platform.claude.com/docs/en/managed-agents/tools-web-restrictions)、固定证据； [22 评估](22-agent-evaluation.md)、[14 规律一](14-synthesis.md#1-规律一验证覆盖与自主权分开判断)、[20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)、[02](02-models-and-cost.md#21-新类别决策模型2026-09-起)、[S1d](research/2026-10-10-audit.md#s1d--2026-10-16-决策接口的评分与执行边界)；核实 2026-10-22。

### 4.6 最小生产级 Coding Agent 循环参考实现（约 70 行可运行 Python）

**👀 确需自建循环或审查第三方框架底层契约时，把核心控制面收敛为四条硬约束，拒绝冗余的角色状态机：**
1. **Prompt Cache 前缀稳定化**：冻结 `STATIC_SYSTEM_PREFIX` 与按名排序的工具定义元组 `FROZEN_TOOLS`，动态仓库状态与验证器报错只追加到 `messages` 尾部，确保跨轮前缀 100% 命中缓存；
2. **Bash 探查 + 结构化文件原子编辑**：`atomic_edit` 强制校验目标路径不越出工作区且 `old` 片段精确唯一出现，写入同目录临时文件后通过 `os.replace` 原子替换，杜绝半截写坏或基于过期视图覆盖新代码；
3. **MCP `2026-07-28` GA 无状态 Streamable HTTP 与 MRTR**：请求头显式携带 `MCP-Protocol-Version: 2026-07-28`、`Mcp-Method: tools/call` 与 `Mcp-Name`（`SEP-2243`）；遇到 `resultType == "input_required"`（`SEP-2322` 多轮往返补参/确认）时向宿主收集 `inputResponses` 并重试原调用，与工具业务执行失败 `isError: true` 及协议层 JSON-RPC `error` 三路严格分流；
4. **独立评判器退出码门禁**：模型停止发出工具调用时自动在工作区运行独立 `verifier_cmd`，仅退出码为 `0` 才放行 `satisfied`，否则将报错尾部打回下一轮继续修复。

```python
#!/usr/bin/env python3
"""Minimal production-grade Coding Agent loop (~70 lines, Python 3.11+ stdlib)."""
from __future__ import annotations
import json, os, subprocess, tempfile, urllib.request
from pathlib import Path
from typing import Any, Callable

STATIC_SYSTEM_PREFIX = (
  "You are a coding agent. Inspect with bash, edit via atomic_edit, "
  "and ensure all verification gates pass before finishing."
)
FROZEN_TOOLS = tuple(sorted([
  {"name": "bash", "cache_control": {"type": "ephemeral"}, "parameters": {"cmd": "string"}},
  {"name": "atomic_edit", "parameters": {"path": "string", "old": "string", "new": "string"}},
], key=lambda item: item["name"]))


def run_bash(cmd: str, cwd: Path, timeout_s: int = 30) -> str:
  proc = subprocess.run(cmd, cwd=cwd, shell=True, text=True, capture_output=True, timeout=timeout_s)
  return f"exit_code={proc.returncode}\n{(proc.stdout + proc.stderr)[-8000:]}"


def atomic_edit(root: Path, rel_path: str, old: str, new: str) -> str:
  target = (root / rel_path).resolve()
  if not target.is_relative_to(root.resolve()) or not target.is_file():
    return "ERROR: invalid or out-of-workspace path"
  content = target.read_text(encoding="utf-8")
  if not old or content.count(old) != 1:
    return f"ERROR: expected 1 exact match for old snippet, found {content.count(old)}"
  with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as tmp:
    tmp.write(content.replace(old, new, 1))
    tmp_path = Path(tmp.name)
  os.replace(tmp_path, target)
  return f"OK: atomically updated {rel_path}"


def call_mcp_2026(endpoint: str, tool: str, args: dict[str, Any],
                  elicitor: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
                  transport: Callable[[urllib.request.Request], dict[str, Any]] | None = None) -> str:
  params: dict[str, Any] = {"name": tool, "arguments": args}
  for _ in range(3):  # Bounded MRTR (SEP-2322) retries over stateless Streamable HTTP
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params}).encode()
    req = urllib.request.Request(endpoint, data=body, headers={
      "Content-Type": "application/json", "MCP-Protocol-Version": "2026-07-28",
      "Mcp-Method": "tools/call", "Mcp-Name": tool,
      "User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
    })
    payload = transport(req) if transport else json.loads(urllib.request.urlopen(req, timeout=30).read())
    if "error" in payload:
      return f"MCP_RPC_ERROR({payload['error'].get('code')}): {payload['error'].get('message')}"
    res = payload["result"]
    if res.get("resultType") == "input_required":
      params["inputResponses"] = elicitor(res.get("inputRequests", []))
      continue
    return ("MCP_TOOL_IS_ERROR: " if res.get("isError") else "") + json.dumps(res.get("content", []))
  return "MCP_MRTR_EXHAUSTED: unresolved input_required after 3 rounds"


def run_agent_loop(task: str, workspace: Path, verifier_cmd: list[str],
                   call_llm: Callable[[str, tuple[dict[str, Any], ...], list[dict[str, Any]]], dict[str, Any]],
                   mcp_url: str = "", elicitor: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] = lambda reqs: [],
                   mcp_transport: Callable[[urllib.request.Request], dict[str, Any]] | None = None,
                   max_turns: int = 12) -> dict[str, Any]:
  messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
  for turn in range(1, max_turns + 1):
    reply = call_llm(STATIC_SYSTEM_PREFIX, FROZEN_TOOLS, messages)
    messages.append({"role": "assistant", "content": reply.get("text", ""), "tool_calls": reply.get("tool_calls", [])})
    if not reply.get("tool_calls"):
      gate = subprocess.run(verifier_cmd, cwd=workspace, text=True, capture_output=True, timeout=60)
      if gate.returncode == 0:
        return {"status": "satisfied", "turns": turn, "verifier_exit": 0}
      messages.append({"role": "user", "content": f"VERIFIER_FAILED(exit={gate.returncode}):\n{(gate.stdout + gate.stderr)[-4000:]}"})
      continue
    for call in reply["tool_calls"]:
      name, args = call["name"], call["args"]
      obs = (run_bash(args["cmd"], workspace) if name == "bash"
             else atomic_edit(workspace, args["path"], args["old"], args["new"]) if name == "atomic_edit"
             else call_mcp_2026(mcp_url, name, args, elicitor, mcp_transport))
      messages.append({"role": "tool", "tool_call_id": call["id"], "content": obs})
  return {"status": "exhausted", "turns": max_turns, "verifier_exit": None}
```

接入真实模型服务前，可先在本地用离线桩验证“早停被验证器打回 + MCP `input_required` 补参续接 + 原子修复放行”整条契约闭环（无需任何 API Key 或外网请求）：

```python
# 离线自检示例：第 1 轮早停被验证器退出码 1 拦截 -> 第 2 轮触发 MCP MRTR 补参与原子修改 -> 第 3 轮验证器退出码 0 放行
with tempfile.TemporaryDirectory(prefix="loop_smoke_") as tmp_dir:
  ws = Path(tmp_dir)
  (ws / "flag.py").write_text("READY = False\n", encoding="utf-8")
  scripted_turns = iter([
    {"text": "Claim done prematurely", "tool_calls": []},
    {"text": "Check policy via MCP & patch", "tool_calls": [
      {"id": "c1", "name": "deploy_gate", "args": {"env": "staging"}},
      {"id": "c2", "name": "atomic_edit", "args": {"path": "flag.py", "old": "READY = False", "new": "READY = True"}},
    ]},
    {"text": "Patched and verified", "tool_calls": []},
  ])
  def fake_mcp(req: urllib.request.Request) -> dict[str, Any]:
    data = json.loads(req.data.decode())
    if "inputResponses" not in data["params"]:
      return {"jsonrpc": "2.0", "id": 1, "result": {"resultType": "input_required", "inputRequests": [{"id": "r1", "field": "approver"}]}}
    return {"jsonrpc": "2.0", "id": 1, "result": {"resultType": "complete", "isError": False, "content": [{"text": "approved"}]}}
  outcome = run_agent_loop(
    "Enable READY flag", ws, ["python3", "-c", "import flag, sys; sys.exit(0 if flag.READY else 1)"],
    call_llm=lambda sys_p, tools, msgs: next(scripted_turns),
    mcp_url="https://mcp.example.test/mcp", elicitor=lambda reqs: [{"id": reqs[0]["id"], "value": "ci-bot"}],
    mcp_transport=fake_mcp,
  )
  assert outcome == {"status": "satisfied", "turns": 3, "verifier_exit": 0}, outcome
```

**依据**： [MCP `2026-07-28` 规范与 `SEP-2322` / `SEP-2243` 更新日志](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx)、[mini-swe-agent 极简循环参照](https://github.com/SWE-agent/mini-swe-agent)、[04 MCP 专题](04-mcp.md#1-先决定是否需要新增连接)；本仓 Python 3.11 离线沙盒实跑通过上述完整自检断言；核实 2026-12-08。

## 5. 成本参考

**按“完成一个任务的成本”衡量，而不是按单次请求；已有方案够用就保留。** 等待或预算受限时，按模型支持与任务需要试较低 effort 或轻量执行者，把检查与返工计入。质量变差或返工抵消节省就撤回，不统一规定先降 effort；采用条件见 [02](02-models-and-cost.md#1-原则按任务分档而不是追榜单)。

| 项目 | 价格 | 来源 |
|---|---|---|
| Managed Agents 会话运行时间 | $0.08 / 小时（另加模型 token 和工具费用） | [当前会话预算文档](https://platform.claude.com/docs/en/managed-agents/budgets)（公开标价，2026-10-15） |
| 网页搜索 | $10 / 1000 次 | 同上 |
| 子 Agent 的候选轻量模型 | 先核任务能力、长输入分档与缓存口径，不在这里重复维护模型价表 | [02 模型与成本](02-models-and-cost.md#2-价格快照api-美元百万-token) |

**依据**： [当前会话预算文档](https://platform.claude.com/docs/en/managed-agents/budgets)（公开标价，2026-10-15）； [02 模型与成本](02-models-and-cost.md#2-价格快照api-美元百万-token)、采用判断；核实 2026-10-22。

## 6. 评级

**按成熟度从高到低选：优先现成入口，自有基础设施与托管运行次之，从零手写循环最后。**

| 方案 | 评级 | 说明 |
|---|---|---|
| 现成 Agent 的非交互模式（`claude -p`、`codex exec`） | ✅ | 可完整接收的单次代码／CI 维护起点；注意新目录实际授信、工具可用范围与免提示规则分别核 |
| Claude Tool Runner / OpenAI Agents SDK / Google GenAI SDK AFC | ✅ | 业务工具起点；无本地文件修改需求时最轻，有工作区需求再核 `SandboxAgent` |
| Claude Agent SDK / Codex SDK / OpenHands SDK | 🧪 | 在自有基础设施与合规边界内跑编码 Agent；需锁定捆绑 CLI 版本并显式覆盖默认审批策略 |
| Claude Managed Agents / OpenAI Agents API | 🧪 | 托管长时运行、定时唤醒与容器工作区；先核数据驻留、ZDR 支持与控制面出网边界 |
| 从零手写 Agent 循环 | 👀 | 仅在现成循环无法表达所需控制流、且同题实测净收益高于长期维护负担时采用；务必遵守 §4.6 四条契约 |

## 来源

- Anthropic：Claude API 官方 Skill（`shared/agent-design.md`、`shared/managed-agents-*.md`）；[Claude Agent SDK 文档](https://code.claude.com/docs/en/agent-sdk)；[claude-agent-sdk-python](https://github.com/anthropics/claude-agent-sdk-python)；[Scaling Managed Agents with stable interfaces](https://www.anthropic.com/research/managed-agents)
- OpenAI：[Agents](https://developers.openai.com/api/docs/guides/agents)、[Migrate from Agent Builder](https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder)、[Decisions](https://developers.openai.com/api/docs/guides/decisions)、[Codex SDK](https://learn.chatgpt.com/docs/codex-sdk)、[Codex app-server](https://learn.chatgpt.com/docs/app-server)、[Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)、[openai-agents-python](https://github.com/openai/openai-agents-python)
- Google / 开源生态：[googleapis/python-genai](https://github.com/googleapis/python-genai)、[google/adk-python](https://github.com/google/adk-python)、[OpenHands/software-agent-sdk](https://github.com/OpenHands/software-agent-sdk)、[SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)、[MCP 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[strands-agents/sdk-python](https://github.com/strands-agents/sdk-python)
