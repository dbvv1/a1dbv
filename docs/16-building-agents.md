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

**跨产品控制、模型接入或可观测性确有缺口，且愿承担平台维护，才借鉴自建路线。** Ramp／Sam Kronick 的 10月20日 Laminar 复盘是领先参照：团队控制跨产品交互、模型接入与观测后，仍需承担升级、人审和值班；独立于它的 Spotify 6月3日复盘继续复用 Agent SDK。Anthropic 在 [Scaling Managed Agents](https://www.anthropic.com/research/managed-agents)（2026-04-08）中也披露：早期为修补 Sonnet 4.5“上下文焦虑（临上限草率收尾）”写入 harness 的上下文重置逻辑，在 Opus 4.5+ 上反而成了死重（dead weight）。模型演进会淘汰补丁式 harness，故本仓给条件默认，不把自建循环当护城河。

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
| **OpenAI**：[`openai-agents`](https://pypi.org/project/openai-agents/) `0.26.2` / TS [`0.23.1`](https://www.npmjs.com/package/@openai/agents)、[`openai-codex`](https://pypi.org/project/openai-codex/) `0.174.0` 与 [Agents API](https://developers.openai.com/api/docs/guides/agents) | Agents SDK 为应用内开源循环与 handoff（可挂 `SandboxAgent`）；Codex SDK 经本地 `app-server` 驱动固定 CLI；Agents API 为托管 Codex harness（[Agent Builder 已于 2026-11-30 关停](https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder)） | Agents／Codex SDK 跑在自有机器或容器；Agents API 可选 OpenAI 托管沙箱、自托管沙箱或纯函数无沙箱 | Codex SDK 带完整 shell、文件补丁与 MCP；Responses / Agents API 支持 `tool_search` 按 `namespace` 延迟加载与程序化工具调用 | Agents API 仅支持美国数据驻留且**不支持 ZDR**；Codex CLI `0.169+` 在未信任目录默认跳过 `.codex` 与 `AGENTS.md`，但 `--trust` 即使配 `--ephemeral` 也会永久写入 `$CODEX_HOME/config.toml`（显式 `untrusted` 直接 `rc=1`），共享 CI／第三方仓须改用隔离 `CODEX_HOME` |
| **Google**：[`google-genai`](https://github.com/googleapis/python-genai) GA 统一 SDK（淘汰旧 `google-generativeai`），重编排对照 [`google/adk-python`](https://github.com/google/adk-python) | GenAI SDK Tool Runner 在 `generate_content()` 或 `chats.create()` 内直接接收 Python 函数，从签名与 docstring 生成 schema 并自动循环调用（默认上限 10 轮）；复杂状态图与评测生命周期升级用 ADK | 应用自托管，可配合 Cloud Run 或 Vertex AI Agent Engine 托管运行 | 零内置本地代码改写环境，纯靠宿主传入 Python 可调用对象或 MCP 适配工具；不绑死特定工作区目录结构 | 极轻量的业务工具起点；但默认 10 轮自动循环不自带文件冲突锁、幂等对账或进程沙箱，写文件／跑 shell 必须由宿主自行封装容器与超时 |
| **OpenHands**：[`OpenHands/software-agent-sdk`](https://github.com/OpenHands/software-agent-sdk)（配套平台 `v1.51.0`，Python / TS / REST） | `Agent` + `Conversation` 强类型事件流架构，完整公开动作提议、状态序列化与 EventStream 压缩，支持任意兼容模型网关 | 既可直跑本机 `workspace=cwd`，也可经 `Agent Server`（REST / WebSocket）调度一次性 Docker 或 Kubernetes 隔离工作区 | 模块化工具包：`TerminalTool`、`FileEditorTool`、`TaskTrackerTool` 及 MCP 客户端；同为 OpenHands CLI 与 Agent Canvas 引擎 | 源码默认确认策略含 `NeverConfirm`，不等于开箱带人工审批；`Agent Server` 具宿主操作权限，常驻部署必须先加网络与强鉴权隔离 |

下面保留按控制深度递进的生态内分层对照，方便先定控制责任再选包：

| 方案层级 | 你写什么 | harness | 部署 | 自带的工具 | 适用 |
|---|---|---|---|---|---|
| **底层模型 API（Claude Messages / OpenAI Responses）** | 请求、client-tool 执行与续接 | 自己写 | 自己托管 | 自定义 client tools＋可选服务端工具 | 跨厂商路由或现成循环无法表达控制流 |
| **轻量工具循环**：Claude Tool Runner / Google GenAI AFC / OpenAI Agents SDK | 只写 Python/TS 工具函数与交接规则 | SDK 提供自动函数调用循环；应用在工具边界加控制 | 自己托管 | 自定义函数＋可选 `SandboxAgent`／服务端工具 | 调用业务 API、无需重型本地编码环境时的首选起点 |
| **自托管编码 SDK**：Claude Agent SDK / Codex SDK / OpenHands SDK | 提示词 + 工作区与权限选项 | 现成成熟编码 harness（内置读写、编辑、Bash、搜索、会话恢复） | 自己托管（本机 / Docker / K8s） | 内置文件与终端工具 + MCP | 在自有基础设施与合规边界内跑生产级编码 Agent |
| **全托管长程运行**：Claude Managed Agents / OpenAI Agents API | Agent 配置 + 自定义工具回执 + outcome rubric | 厂商运行长程循环与自动压缩 | 厂商托管容器（或挂自托管沙箱） | 容器内 Bash、文件、代码执行 + Skill + MCP | 长时异步任务、定时巡检、不想自运维沙箱池且符合数据驻留要求 |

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
- **Claude Agent SDK**：TypeScript [`@anthropic-ai/claude-agent-sdk`](https://www.npmjs.com/package/@anthropic-ai/claude-agent-sdk) **`0.3.337`**、Python [`claude-agent-sdk`](https://pypi.org/project/claude-agent-sdk/) **`0.2.190`**，同步跟进 CLI `v2.1.337`–`v2.1.340`；`auto` 模式下遇未完成安全分类审查的动作默认以 `is_error: true` 退出 `1`。
- **OpenAI Agents / Codex SDK**：TypeScript [`@openai/agents`](https://www.npmjs.com/package/@openai/agents) **`0.23.1`**、Python [`openai-agents`](https://pypi.org/project/openai-agents/) **`0.26.2`**；本地驱动包 [`openai-codex`](https://pypi.org/project/openai-codex/) **`0.174.0`**。未信任目录默认跳过仓库配置与 `AGENTS.md`：自有仓可传 `--trust`，共享 CI／第三方仓用隔离 `CODEX_HOME` 防永久写入及 `untrusted` `rc=1`；扩展包 `@openai/agents-extensions/experimental/codex` 提供 `codexTool()` 将子任务路由给工作区 Codex。
- **Google GenAI / OpenHands / 图编排与 MCP SDK**：Python [`google-genai`](https://github.com/googleapis/python-genai) `1.0+` GA；[`OpenHands/software-agent-sdk`](https://github.com/OpenHands/software-agent-sdk)（配套 `v1.51.0`）；Python [`langgraph`](https://pypi.org/project/langgraph/) **`1.2.25`**；MCP 官方 SDK TypeScript [`@modelcontextprotocol/sdk`](https://www.npmjs.com/package/@modelcontextprotocol/sdk) **`1.32.2`**、Python [`mcp`](https://pypi.org/project/mcp/) **`2.3.0`**，完整支持 `2026-07-28` GA 无状态 Streamable HTTP 与 MRTR。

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
- **单传图片必败原因**：CLI 空提示检查在无文本时会直接报 `No prompt provided via stdin` 而不发请求；依据：[SDK 文本拼接源码](https://github.com/openai/codex/blob/295eca93394bb83a6ec8e0841033f3997f97fcbd/sdk/typescript/src/thread.ts#L145-L158) · [CLI 空提示检查](https://github.com/openai/codex/blob/295eca93394bb83a6ec8e0841033f3997f97fcbd/codex-rs/exec/src/lib.rs#L2554-L2559) · [Issue #60996](https://github.com/openai/codex/issues/60996)，2026-11-21 核实。

### 工具外派时，分别验证框架回传与服务端关联

**🧪 已用 Python Agent Framework 且外部服务按 provider ID 存结果时，先核原始 ID，再用函数中间件取得调用上下文。** Core 1.22.0／1.24.0 无函数中间件时，工具 context 没有 ID，框架回传结果却仍带 ID；按工具名、参数或完成顺序配对会漏掉同参并发调用。先跑[可复制对照与临时取值入口](../experiments/agent-framework-call-id/README.md)，不为这个缺口重写整个循环。

本次真框架、脚本模型与内存代理的 9 场景在三个版本都符合预期，包含流式、逆序完成和失败路径。特别是空 provider ID 会被框架回填，**metadata 非空不能证明 ID 来自 provider**；须在适配器边界先核来源。只有框架内执行的工具无需加这层，跨会话回放与真实服务尚未验收。

**依据**：[真实使用者 #9454](https://github.com/microsoft/agent-framework/issues/9454)、[固定源码与实际输出](../experiments/agent-framework-call-id/README.md#真框架脚本模型的对照结果)；核实 2026-10-31；2026-12-12 另在原生 Windows Python 3.12.15 复跑正式版 1.22.0／1.24.0 全部 9 场景通过，Windows 隔离环境须保留 `SYSTEMROOT` 避免 `import _overlapped` 报 `[WinError 10106]`。临时键尚非公共 API 保证，升级重测。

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

#### 检索工具设计与返回形态（2026-08/11 实证）

**✅ 自建或封装代码搜索工具时，默认以精确搜索（`grep`/本地正则索引）为底座，把“可行动的空结果”与“内联代码行返回”当成硬契约；不要把向量 RAG 或强制 LSP 设为默认起点。**

- **严格拆分三种搜索终态（防 pre-`v2.1.208` 失真）**：精确搜索之所以取代向量 RAG 成为 Claude Code 与 Cursor Agent SDK 的主力，是因为模型需要可信的“未命中”；Cursor 甚至直接提示 *“Semantic search has been removed. Use Grep.”*。工具必须像 GNU `grep` 一样区分 `exit 0`（命中）、`exit 1`（合法无匹配 `NO_MATCH`）、`exit 2`（非法正则/缺失路径 `ERROR`）与分页越界 `PAST_END`；Claude Code `v2.1.208` 之前曾将非法输入报成 `No files found`，导致模型误判真实存在的代码不存在。向量检索仅适合词表鸿沟大、变更慢的语料（跨语言文档/合同/客服归档）作为候选提议器，不用于“排除不存在”。
- **工具返回形态直接决定往返次数与一次通过率**：AgentConnect（2026-08-12）在预热 `pyright` 的同一 LSP 后端上，仅把返回格式从裸 `file:line:col` 改为**附带前后 ±2 行内联源码**，多文件重命名 `pass@1` 即从 **0.67 升至 0.83**，后续 `read_file` 从 **15.2 次降至 3.2 次**（低于 `grep` 的 4.3 次），token 从 **4,131 降至 3,336**。
- **按同名噪声而非静态类型接入 LSP，并保留 `grep` 回退**：简单定位任务模型仅 **0%–6%** 选 LSP，强制 LSP 反而使成功率从 **100% 跌至 89%**；干净 TS 仓 `remeda` 上 `grep` 精确率已达 1.00，切 LSP 仅换来 `+0.000 F1 / +16% token` 纯开销，仅在同名噪声严重的 `hono`（`grep` 精确率 0.51）上才获 `+0.246 F1 / −12% token`。且因 **`semantic references ⊂ textual occurrences`**，LSP 天然跳过注释、配置与字符串，全仓重命名必须保留 `grep` 互补。
- **本仓可重跑离线基准**：[`experiments/agentic-search-vs-lsp-audit/`](../experiments/agentic-search-vs-lsp-audit/README.md) 覆盖 Python/ESM/TypeScript Monorepo 跨子包 Barrel 符号引用、`semantic ⊂ textual` 对照、`exit 0/1/2/PAST_END` 与软链越界；他仓采用 0，**在线多模型检索轨迹与大仓真实 LSP 守护进程延迟**标为**「未验证」**，详见[三仓实测](research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)与[Monorepo 四仓实测](research/2026-12-17-monorepo-pnpm-slopsquatting-ci-and-ts-retrieval-oss-trial.md)。

**依据**：[Max Nardit: Agentic RAG vs agentic search](https://max.nardit.com/articles/agentic-rag-vs-agentic-search-coding-agents)（2026-11-22）、[Pengcheng Xu / AgentConnect: Grep beats LSP?](https://www.agentconnect.md/blog/grep-beat-lsp-harness/)（2026-08-12）、[本仓代码检索与工具形态核查记录](research/2026-12-12-agentic-search-vs-rag-and-lsp-audit.md)；核实 2026-12-12。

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
- **请求超时不等于整项任务截止时间**：先核 SDK／传输层的 `timeout` 约束连接、读写等待还是整次请求，以及重试退避与流读取范围；限制整项耗时须用执行环境总时限与取消机制（仅调小 `timeout` 或 `max_retries` 不保证按时停止）。OpenAI Python HTTPX2 读超时与 Go 整次请求超时契约不同，见[固定证据](research/2026-10-12-long-task-evidence.md#请求超时重试与整项任务截止时间)；动作结果未知时按 [20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)对账。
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

**依据**：[outcomes](https://platform.claude.com/docs/en/managed-agents/define-outcomes)（2026-10-15 UTC+8）、[vaults](https://platform.claude.com/docs/en/managed-agents/vaults)、[budgets](https://platform.claude.com/docs/en/managed-agents/budgets)、[sandboxes](https://platform.claude.com/docs/en/managed-agents/self-hosted-sandboxes)、[web 限制](https://platform.claude.com/docs/en/managed-agents/tools-web-restrictions)、[CLI](https://code.claude.com/docs/en/cli-reference)、[Agents API](https://developers.openai.com/api/docs/guides/agents-api/overview)；
另见 [22](22-agent-evaluation.md)、[14](14-synthesis.md#1-规律一验证覆盖与自主权分开判断)、[20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)、[02](02-models-and-cost.md#21-新类别决策模型2026-09-起)、[S1d](research/2026-10-10-audit.md#s1d--2026-10-16-决策接口的评分与执行边界)；核实 2026-10-22。

<a id="46-可落地的最小-agent-循环参考实现110-行-python-stdlib"></a>
### 4.6 最小生产级 Coding Agent 循环参考实现（可运行 Python 3.11+ 标准库）

**👀 确需自建循环或审查第三方框架底层契约时，把核心控制面收敛为四条硬约束，拒绝冗余的角色状态机：**
1. **Prompt Cache 前缀稳定化**：冻结 `STATIC_SYSTEM_PREFIX` 与按名排序的工具定义元组 `FROZEN_TOOLS`，动态仓库状态与验证器报错只追加到 `messages` 尾部，确保跨轮前缀 100% 命中缓存；
2. **Bash 探查 + 受保护路径/权限守卫的原子编辑**：`run_bash` 优先走 POSIX Git Bash、剥离 `BASH_ENV`/`ENV` 并对 `.git` 与工作树控制面做摘要防篡改；`atomic_edit` 逐级拦截符号链接与 NTFS 联接点，硬阻断写入 `.git`、`.claude`、`.codex`、`.agents`、`.hooks`、`.github/workflows`、`AGENTS*.md`、`CLAUDE*.md`、`.mcp.json` 与 `.env*` 控制面路径，保留 UTF-8 BOM、行尾及 `chmod` 权限位后经 `os.replace` 原子替换；
3. **MCP `2026-07-28` 有状态／无状态协商、跨源剥权与 MRTR**：首次访问 HTTP 端点自动完成 `initialize` 握手，遇 `SEP-2567` 无状态 `-32601`／`404`／`405` 自动回退无状态调用；同时拦截 `https->http` 降级并在跨源重定向时剥离 `Authorization`／`Mcp-Session-Id`，按 `id` 精确匹配 SSE 帧并分流 `input_required`（`SEP-2322`）、`isError: true` 与 JSON-RPC `error`；
4. **防跳测假绿的独立评判器与树绑定收据直连**：验证器退出码为 `0` 时进一步核验多套件有效测试数并拦截 `skipped/todo/cancelled` 假绿；传入 `receipt_out` 时以临时 Git 索引生成 `TreeBoundVerificationReceipt`，可直接交给 `scripts/validate_task.py --tree-receipt`、[21 §2](21-agent-patterns.md#接收外部回执保留未运行项) 与 [09 §3.3](09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 验收。

```python
#!/usr/bin/env python3
"""Minimal production-grade Coding Agent loop (Python 3.11+ stdlib, MCP 2026-07-28 + TreeBoundVerificationReceipt)."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, signal, stat, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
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
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
RECEIPT_EXCLUDES = (
  "**/.claude_review_state.json",
  "**/*pending_approvals.jsonl",
  "**/__pycache__/**",
  "**/*.pyc",
  "**/*.pyo",
  "**/node_modules/**",
  "**/.venv/**",
  "**/.turbo/**",
  "**/.cache/**",
  "**/.next/**",
  "**/.svelte-kit/**",
)
PROTECTED_DIRS = {".git", ".claude", ".codex", ".agents", ".hooks", ".kiro", ".gemini", ".cursor"}
PROTECTED_PAIRS = {("tests", "locked"), (".github", "workflows"), (".github", "copilot-instructions.md"), (".vscode", "mcp.json")}
PROTECTED_BASENAMES = {
  "agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules",
  "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock",
  "bun.lockb", "uv.lock", "poetry.lock", "cargo.lock",
}
CP_GUARD_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
PRUNE_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit", "dist", "build"}
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")
MAX_MCP_BYTES = 2 * 1024 * 1024
ZERO_TEST_RE = re.compile(
  r"(?:No test files found|No tests found|\bcollected\s+0\s+items\b|\bRan\s+0\s+tests?\b|^[ℹ#]\s*tests\s+0\b)",
  re.IGNORECASE | re.MULTILINE,
)


def _safe_text(val: str | bytes | None) -> str:
  if val is None:
    return ""
  return val.decode("utf-8", errors="replace") if isinstance(val, bytes) else val


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(path: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return path.is_symlink() or (is_junc is not None and bool(is_junc(path)))


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for cand in (abs_p, abs_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return abs_p.resolve(strict=False)


def _clean_env(cwd: Path | None = None) -> dict[str, str]:
  env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
  env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
  if cwd is not None:
    bins = [str(anc / "node_modules" / ".bin") for anc in (cwd, *cwd.parents) if (anc / "node_modules" / ".bin").is_dir()]
    if bins:
      env["PATH"] = os.pathsep.join([*bins, env.get("PATH", "")])
  return env


def _find_bash() -> str | None:
  hit = shutil.which("bash")
  if hit:
    return hit
  if os.name == "nt":
    for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
      if Path(cand).is_file():
        return cand
    return None
  return "/bin/sh"


def _resolve_cmd(cmd: list[str], cwd: Path) -> list[str]:
  if not cmd:
    return cmd
  prog = cmd[0]
  if Path(prog).is_file():
    return cmd
  env = _clean_env(cwd)
  hit = shutil.which(prog, path=env.get("PATH")) or shutil.which(prog)
  return [hit, *cmd[1:]] if hit else cmd


def _is_protected_rel(parts: tuple[str, ...]) -> bool:
  low = tuple(p.lower() for p in parts)
  if not low:
    return True
  if any(p in PROTECTED_DIRS for p in low):
    return True
  if any((low[i], low[i + 1]) in PROTECTED_PAIRS for i in range(len(low) - 1)):
    return True
  leaf = low[-1]
  if leaf in PROTECTED_BASENAMES:
    return True
  return leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_SUFFIXES))


def _is_cp_guard_rel(parts: tuple[str, ...]) -> bool:
  low = tuple(p.lower() for p in parts)
  if not low:
    return False
  if any(p in PROTECTED_DIRS for p in low):
    return True
  if any((low[i], low[i + 1]) in PROTECTED_PAIRS for i in range(len(low) - 1)):
    return True
  leaf = low[-1]
  if leaf in CP_GUARD_LEAVES:
    return True
  return leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_SUFFIXES))


def run_bash(cmd: str, cwd: Path, timeout_s: int = 30) -> str:
  env = _clean_env(cwd)
  bash_bin = _find_bash()
  popen_kwargs: dict[str, Any] = {
    "cwd": cwd,
    "stdin": subprocess.DEVNULL,
    "stdout": subprocess.PIPE,
    "stderr": subprocess.PIPE,
    "text": True,
    "encoding": "utf-8",
    "errors": "replace",
    "env": env,
    "shell": False,
  }
  if os.name != "nt":
    popen_kwargs["start_new_session"] = True
  if bash_bin:
    popen_cmd: str | list[str] = [bash_bin, "-c", cmd]
  elif os.name == "nt":
    popen_cmd = f'cmd.exe /d /s /c "{cmd}"'
  else:
    popen_cmd = ["/bin/sh", "-c", cmd]
  try:
    proc = subprocess.Popen(popen_cmd, **popen_kwargs)
    try:
      stdout_text, stderr_text = proc.communicate(timeout=timeout_s)
      return f"exit_code={proc.returncode}\n{((stdout_text or '') + (stderr_text or ''))[-8000:]}"
    except subprocess.TimeoutExpired:
      if os.name == "nt":
        subprocess.run(
          ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
          stdin=subprocess.DEVNULL,
          capture_output=True,
          timeout=15,
        )
      else:
        try:
          os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
          pass
      try:
        stdout_text, stderr_text = proc.communicate(timeout=5)
      except subprocess.TimeoutExpired:
        stdout_text, stderr_text = "", ""
      tail = ((stdout_text or "") + (stderr_text or ""))[-4000:]
      return f"ERROR: bash timeout after {timeout_s}s\n{tail}"
  except OSError as exc:
    return f"ERROR: bash os_error: {exc}"


def atomic_edit(root: Path, rel_path: str, old: str, new: str) -> str:
  rel_clean = rel_path.strip().replace("\\", "/")
  if not rel_clean or rel_clean.startswith("/") or re.match(r"^[A-Za-z]:", rel_clean):
    return "ERROR: invalid or out-of-workspace path"
  parts = tuple(p for p in rel_clean.split("/") if p and p != ".")
  if not parts or any(p == ".." for p in parts):
    return "ERROR: invalid or out-of-workspace path"
  if _is_protected_rel(parts):
    return f"ERROR: protected control-plane or secret path '{rel_path}'"
  root_res = root.resolve()
  cur = root
  for seg in parts:
    cur = cur / seg
    if cur.exists() and _is_link_or_junction(cur):
      return f"ERROR: symlink or junction path prohibited '{rel_path}'"
  target = cur.resolve()
  if not target.is_relative_to(root_res) or not target.is_file() or _is_link_or_junction(cur):
    return "ERROR: invalid or out-of-workspace path"
  orig_mode = stat.S_IMODE(target.stat().st_mode)
  raw = target.read_bytes()
  bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
  try:
    content = raw[len(bom):].decode("utf-8")
  except UnicodeDecodeError as exc:
    return f"ERROR: non-utf8 target file: {exc}"
  if "\r\n" in content and "\r\n" not in old and "\n" in old:
    old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
  if not old or content.count(old) != 1:
    return f"ERROR: expected 1 exact match for old snippet, found {content.count(old)}"
  updated = bom + content.replace(old, new, 1).encode("utf-8")
  tmp_path: Path | None = None
  try:
    with tempfile.NamedTemporaryFile("wb", dir=target.parent, delete=False) as tmp:
      tmp.write(updated)
      tmp_path = Path(tmp.name)
    os.chmod(tmp_path, orig_mode)
    os.replace(tmp_path, target)
    return f"OK: atomically updated {rel_path}"
  except OSError as exc:
    return f"ERROR: atomic_edit failed: {exc}"
  finally:
    if tmp_path is not None and tmp_path.exists():
      tmp_path.unlink(missing_ok=True)


def _decode_mcp_response(raw: bytes, content_type: str, expected_id: int | None = None) -> dict[str, Any]:
  text = raw.decode("utf-8", errors="replace")
  if "text/event-stream" in content_type.lower():
    matched_obj: dict[str, Any] | None = None
    fallback_obj: dict[str, Any] | None = None
    event_lines: list[str] = []
    def _flush() -> None:
      nonlocal matched_obj, fallback_obj
      if not event_lines:
        return
      chunk = "\n".join(event_lines).strip()
      event_lines.clear()
      if chunk and chunk != "[DONE]":
        parsed = _strict_json_loads(chunk)
        if isinstance(parsed, dict) and ("result" in parsed or "error" in parsed):
          if expected_id is not None and parsed.get("id") == expected_id:
            matched_obj = parsed
          elif fallback_obj is None:
            fallback_obj = parsed
    for line in text.splitlines():
      if not line.strip():
        _flush()
      elif line.startswith("data:"):
        event_lines.append(line[5:].lstrip(" "))
    _flush()
    picked = matched_obj if expected_id is not None and matched_obj is not None else fallback_obj
    if picked is None:
      raise ValueError("no matching JSON-RPC payload in SSE stream")
    return picked
  parsed = _strict_json_loads(text)
  if not isinstance(parsed, dict):
    raise ValueError("JSON-RPC payload must be an object")
  return parsed


def _mcp_headers(method: str, *, name: str = "", session_id: str | None = None, token: str = "") -> dict[str, str]:
  hdrs = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json", "MCP-Protocol-Version": "2026-07-28",
    "Mcp-Method": method,
    "User-Agent": "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)",
  }
  if name:
    hdrs["Mcp-Name"] = name
  if session_id:
    hdrs["Mcp-Session-Id"] = session_id
  if token:
    hdrs["Authorization"] = f"Bearer {token}"
  return hdrs


def _origin_key(url: str) -> tuple[str, str, int]:
  sp = urllib.parse.urlsplit(url)
  scheme = sp.scheme.lower()
  port = sp.port or (443 if scheme == "https" else 80)
  return scheme, (sp.hostname or "").lower(), port


class _SafeMcpRedirectHandler(urllib.request.HTTPRedirectHandler):
  def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
    orig_scheme, _, _ = _origin_key(req.full_url)
    new_scheme = urllib.parse.urlsplit(newurl).scheme.lower()
    if new_scheme not in ("http", "https"):
      raise urllib.error.URLError(f"blocked non-HTTP redirect scheme: {new_scheme!r}")
    if orig_scheme == "https" and new_scheme != "https":
      raise urllib.error.URLError("blocked HTTPS to HTTP redirect downgrade")
    new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
    if new_req is not None and _origin_key(newurl) != _origin_key(req.full_url):
      sensitive = {"authorization", "mcp-session-id", "cookie", "proxy-authorization", "x-api-key"}
      for k in [h for h in list(new_req.headers) if h.lower() in sensitive]:
        new_req.headers.pop(k, None)
      for k in [h for h in list(new_req.unredirected_hdrs) if h.lower() in sensitive]:
        new_req.unredirected_hdrs.pop(k, None)
    return new_req


def _init_mcp_http_session(endpoint: str, token: str = "") -> tuple[str | None, str | None]:
  scheme = urllib.parse.urlparse(endpoint).scheme.lower()
  if scheme not in ("http", "https"):
    return None, f"MCP_TRANSPORT_ERROR: unsupported URL scheme '{scheme or 'empty'}'"
  init_body = json.dumps({
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2026-07-28", "capabilities": {}, "clientInfo": {"name": "minimal-agent-loop", "version": "1.0"}},
  }).encode()
  opener = urllib.request.build_opener(_SafeMcpRedirectHandler())
  req = urllib.request.Request(endpoint, data=init_body, headers=_mcp_headers("initialize", token=token))
  try:
    with opener.open(req, timeout=30) as resp:
      raw_b = resp.read(MAX_MCP_BYTES + 1)
      if len(raw_b) > MAX_MCP_BYTES:
        return None, "MCP_TRANSPORT_ERROR: initialize response exceeds 2 MiB cap"
      same_origin = _origin_key(resp.geturl()) == _origin_key(endpoint)
      sid = (resp.headers.get("Mcp-Session-Id") if same_origin else None) or None
      payload = _decode_mcp_response(raw_b, resp.headers.get("Content-Type", ""), expected_id=1)
    if "error" in payload and isinstance(payload["error"], dict):
      if payload["error"].get("code") == -32601:
        return None, None  # SEP-2567 stateless 2026-07-28 fallback
      return None, f"MCP_RPC_ERROR({payload['error'].get('code')}): {payload['error'].get('message')}"
    note_body = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}).encode()
    nreq = urllib.request.Request(endpoint, data=note_body, headers=_mcp_headers("notifications/initialized", session_id=sid, token=token))
    try:
      with opener.open(nreq, timeout=15) as nresp:
        nresp.read(65536)
    except urllib.error.HTTPError as nexc:
      if nexc.code not in (202, 204, 404, 405):
        raise
    return sid, None
  except urllib.error.HTTPError as exc:
    err_body = exc.read(4096).decode("utf-8", errors="replace")
    if exc.code in (404, 405, 501) or (exc.code == 400 and "-32601" in err_body):
      return None, None  # SEP-2567 stateless fallback when initialize route/method is omitted
    return None, f"MCP_HTTP_ERROR({exc.code}): {exc.reason}"
  except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
    return None, f"MCP_TRANSPORT_ERROR: {exc}"


def _call_mcp_with_session(endpoint: str, tool: str, args: dict[str, Any],
                           elicitor: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
                           transport: Callable[[urllib.request.Request], dict[str, Any]] | None = None,
                           session_id: str | None = None, token: str = "",
                           max_output_chars: int = 16000) -> tuple[str, str | None]:
  if not endpoint and transport is None:
    return f"ERROR: unknown tool '{tool}' (no mcp_url configured)", session_id
  opener = None
  if transport is None:
    scheme = urllib.parse.urlparse(endpoint).scheme.lower()
    if scheme not in ("http", "https"):
      return f"MCP_TRANSPORT_ERROR: unsupported URL scheme '{scheme or 'empty'}'", session_id
    opener = urllib.request.build_opener(_SafeMcpRedirectHandler())
  params: dict[str, Any] = {"name": tool, "arguments": args}
  active_session = session_id
  for attempt in range(3):  # Bounded MRTR (SEP-2322) retries over Streamable HTTP
    req_id = 10 + attempt
    body = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": "tools/call", "params": params}).encode()
    headers = _mcp_headers("tools/call", name=tool, session_id=active_session, token=token)
    req = urllib.request.Request(endpoint, data=body, headers=headers)
    try:
      if transport is not None:
        payload = transport(req)
      else:
        with opener.open(req, timeout=30) as resp:  # type: ignore[union-attr]
          raw_b = resp.read(MAX_MCP_BYTES + 1)
          if len(raw_b) > MAX_MCP_BYTES:
            return "MCP_TRANSPORT_ERROR: tools/call response exceeds 2 MiB cap", active_session
          if _origin_key(resp.geturl()) == _origin_key(endpoint):
            active_session = resp.headers.get("Mcp-Session-Id") or active_session
          payload = _decode_mcp_response(raw_b, resp.headers.get("Content-Type", ""), expected_id=req_id)
    except urllib.error.HTTPError as exc:
      return f"MCP_HTTP_ERROR({exc.code}): {exc.reason}", active_session
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
      return f"MCP_TRANSPORT_ERROR: {exc}", active_session
    if not isinstance(payload, dict):
      return "MCP_PROTOCOL_ERROR: non-object JSON-RPC response", active_session
    if "error" in payload and isinstance(payload["error"], dict):
      return f"MCP_RPC_ERROR({payload['error'].get('code')}): {payload['error'].get('message')}", active_session
    res = payload.get("result")
    if not isinstance(res, dict):
      return "MCP_PROTOCOL_ERROR: missing result object", active_session
    if res.get("resultType") == "input_required":
      params["inputResponses"] = elicitor(res.get("inputRequests", []))
      continue
    out = json.dumps(res.get("content", []))
    if max_output_chars > 0 and len(out) > max_output_chars:
      out = f"{out[:max_output_chars]}... [truncated {len(out) - max_output_chars} chars]"
    return ("MCP_TOOL_IS_ERROR: " if res.get("isError") else "") + out, active_session
  return "MCP_MRTR_EXHAUSTED: unresolved input_required after 3 rounds", active_session


def call_mcp_2026(endpoint: str, tool: str, args: dict[str, Any],
                  elicitor: Callable[[list[dict[str, Any]]], list[dict[str, Any]]],
                  transport: Callable[[urllib.request.Request], dict[str, Any]] | None = None,
                  session_id: str | None = None, max_output_chars: int = 16000,
                  token: str = "") -> str:
  out, _ = _call_mcp_with_session(
    endpoint, tool, args, elicitor, transport,
    session_id=session_id, token=token, max_output_chars=max_output_chars,
  )
  return out


def _parse_verifier_counts(output: str, returncode: int) -> tuple[int, int, bool]:
  clean = ANSI_RE.sub("", output or "")
  zero_hit = bool(ZERO_TEST_RE.search(clean))
  no_suites = re.sub(r"(?m)^\s*Test (?:Files|Suites)\b[^\n]*$", "", clean)
  tap_skips = sum(int(n) for n in re.findall(r"^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+(\d+)\b", no_suites, re.MULTILINE))
  no_tap_skip = re.sub(r"(?m)^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+\d+\b[^\n]*$", "", no_suites)
  tap_fail = bool(re.search(r"(?m)^not\s+ok\s+\d+\b", no_tap_skip))
  tap_oks = re.findall(r"(?m)^ok\s+\d+\b(.*)$", no_tap_skip)
  tap_inline_skips = sum(1 for tail in tap_oks if re.search(r"#\s*(?:skip|todo)\b", tail, re.I))
  tap_inline_passes = max(0, len(tap_oks) - tap_inline_skips)
  no_tap_lines = re.sub(r"(?m)^(?:not\s+)?ok\s+\d+\b[^\n]*$", "", no_tap_skip)
  skipped = (
    max(tap_skips, tap_inline_skips)
    + sum(int(n) for n in re.findall(r"\b(\d+)\s+(?:skipped|pending|todo|cancelled)\b", no_tap_lines))
    + sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", no_tap_lines))
  )
  jest_passes = [int(n) for n in re.findall(r"(?m)^\s*Tests:[^\n]*?\b(\d+)\s+passed\b", no_tap_lines)]
  rem = re.sub(r"(?m)^\s*Tests:[^\n]*$", "", no_tap_lines)
  vitest_passes: list[int] = []
  def _consume_vitest(m: re.Match[str]) -> str:
    seg = m.group(1)
    if not re.search(r"\b(?:passed|failed|skipped|todo|cancelled)\b", seg):
      return m.group(0)
    vitest_passes.extend(int(n) for n in re.findall(r"\b(\d+)\s+passed\b", seg))
    return ""
  rem = re.sub(r"(?m)^\s*Tests\s+([^\n]+)$", _consume_vitest, rem)
  pytest_passes: list[int] = []
  def _consume_pytest(m: re.Match[str]) -> str:
    seg = m.group(1)
    if not re.search(r"\b(?:passed|failed|errors?|skipped|xfailed|xpassed)\b", seg):
      return m.group(0)
    pytest_passes.extend(int(n) for n in re.findall(r"\b(\d+)\s+passed\b", seg))
    return ""
  rem = re.sub(r"(?m)^=+[ \t]+([^\r\n=]+?)[ \t]+=+[ \t]*$", _consume_pytest, rem)
  line_passes = [int(n) for n in re.findall(r"(?m)^\s*(\d+)\s+passed(?:\s+in\s+[0-9.]+s|\s*[,;|(]|\s*$)", rem)]
  unit_runs = [int(n) for n in re.findall(r"(?m)^\s*Ran\s+(\d+)\s+tests?\b", rem)]
  node_passes = [int(n) for n in re.findall(r"^[ℹ#]\s*pass\s+(\d+)\b", rem, re.MULTILINE)]
  tap_passes = sum(node_passes) if node_passes else tap_inline_passes
  other_passed = sum(jest_passes) + sum(vitest_passes) + sum(pytest_passes) + sum(line_passes) + tap_passes
  unit_total = sum(unit_runs)
  unit_skips = sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", rem))
  effective_passed = max(0, unit_total - unit_skips) + other_passed
  ran = unit_total + other_passed
  if returncode != 0 or zero_hit or tap_fail or ran == 0 or effective_passed == 0:
    return (0 if zero_hit else ran), skipped, True
  return ran, skipped, False


def _git_context(workspace: Path) -> tuple[Path, Path, Path] | None:
  p_top = subprocess.run(["git", "-C", str(workspace), "rev-parse", "--show-toplevel"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  p_gd = subprocess.run(["git", "-C", str(workspace), "rev-parse", "--path-format=absolute", "--git-dir"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  p_com = subprocess.run(["git", "-C", str(workspace), "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  if p_top.returncode != 0 or p_gd.returncode != 0 or p_com.returncode != 0 or not p_top.stdout.strip():
    return None
  return (
    _check_nonsymlink(Path(p_top.stdout.strip()), "git toplevel"),
    Path(p_gd.stdout.strip()).resolve(),
    Path(p_com.stdout.strip()).resolve(),
  )


def _worktree_tree_sha(top: Path) -> str:
  with tempfile.TemporaryDirectory(prefix="loop_idx_") as tmpdir:
    env = _clean_env(top)
    env["GIT_INDEX_FILE"] = str(Path(tmpdir) / "index")
    subprocess.run(["git", "-C", str(top), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
    add_cmd = ["git", "-C", str(top), "add", "-A", "--", ".", *(f":(glob,exclude){p}" for p in RECEIPT_EXCLUDES)]
    subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
    return subprocess.check_output(["git", "-C", str(top), "write-tree"], env=env, text=True, timeout=60).strip()


def _control_plane_digest(top: Path, git_dir: Path | None, common_dir: Path | None) -> str:
  h = hashlib.sha256()
  meta_roots: list[Path] = []
  if common_dir is not None:
    meta_roots.append(common_dir)
  if git_dir is not None and git_dir != common_dir:
    meta_roots.append(git_dir)
  for idx, mroot in enumerate(meta_roots):
    targets: list[tuple[str, Path]] = []
    for rel in ("config", "config.worktree", "info/exclude", "info/attributes"):
      fp = mroot / rel
      if fp.is_file() or fp.is_symlink():
        targets.append((f"git{idx}:{rel}", fp))
    hooks = mroot / "hooks"
    if hooks.is_dir():
      for hp in sorted(hooks.rglob("*")):
        if hp.is_file() or hp.is_symlink():
          targets.append((f"git{idx}:{hp.relative_to(mroot).as_posix()}", hp))
    for rel, fp in sorted(targets):
      h.update(rel.encode("utf-8") + b"\0" + (fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>") + b"\0")
  wt_targets: list[tuple[str, Path]] = []
  if top.is_dir():
    for dp, dirs, files in os.walk(top):
      rel_dir = Path(dp).relative_to(top)
      dir_parts = () if str(rel_dir) == "." else rel_dir.parts
      for d in sorted(dirs):
        dp_d = Path(dp) / d
        if _is_link_or_junction(dp_d) and _is_cp_guard_rel((*dir_parts, d)):
          wt_targets.append(("/".join((*dir_parts, d)), dp_d))
      dirs[:] = sorted(d for d in dirs if d not in PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
      for fn in sorted(files):
        parts = (*dir_parts, fn)
        if _is_cp_guard_rel(parts):
          wt_targets.append(("/".join(parts), Path(dp) / fn))
  for rel, fp in sorted(wt_targets):
    h.update(f"wt:{rel}".encode("utf-8") + b"\0" + (fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>") + b"\0")
  return h.hexdigest()


CANONICAL_PRUNE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
CANONICAL_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
CANONICAL_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CANONICAL_SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}


def _canonical_control_plane_digest(top: Path, git_dir: Path, common_dir: Path) -> str:
  digest = hashlib.sha256()
  meta_roots = [("common", common_dir.resolve())]
  g_res = git_dir.resolve()
  if g_res != meta_roots[0][1]:
    meta_roots.append(("git", g_res))
  for tag, mroot in meta_roots:
    info_dir = mroot / "info"
    info_is_link = _is_link_or_junction(info_dir)
    if info_is_link:
      digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
    for rel in ("config", "info/exclude", "info/attributes"):
      if rel.startswith("info/") and info_is_link:
        continue
      fp = mroot / rel
      if _is_link_or_junction(fp):
        digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
      elif fp.is_file():
        digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
    hooks_dir = mroot / "hooks"
    if _is_link_or_junction(hooks_dir):
      digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
    elif hooks_dir.is_dir():
      for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
        if hp.is_file() or _is_link_or_junction(hp):
          body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
          digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
  sens_rels: list[str] = []
  for dp, dirs, files in os.walk(top):
    rel_dir = Path(dp).relative_to(top)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in CANONICAL_PRUNE_DIRS:
        continue
      if _is_link_or_junction(Path(dp) / d):
        rel_d = f"{prefix}{d}"
        parts_d = [seg.lower() for seg in rel_d.split("/") if seg]
        leaf_d = parts_d[-1]
        if (any(seg in CANONICAL_CP_DIRS for seg in parts_d)
            or any((parts_d[i], parts_d[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts_d) - 1))
            or leaf_d in CP_GUARD_LEAVES
            or leaf_d in {".github", ".vscode"}
            or (leaf_d not in CANONICAL_SAFE_ENV and (leaf_d == ".env" or leaf_d.startswith(".env.")))):
          sens_rels.append(rel_d)
    dirs[:] = sorted(d for d in dirs if d not in CANONICAL_PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      parts = [seg.lower() for seg in rel.split("/") if seg]
      leaf = parts[-1]
      is_sens = (
        any(seg in CANONICAL_CP_DIRS for seg in parts)
        or any((parts[i], parts[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts) - 1))
        or leaf in CP_GUARD_LEAVES
        or (leaf not in CANONICAL_SAFE_ENV and (leaf == ".env" or leaf.startswith(".env.")))
      )
      if is_sens:
        sens_rels.append(rel)
  for rel in sorted(sens_rels):
    fp = top / rel
    body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
  return digest.hexdigest()


def _write_tree_receipt(workspace: Path, receipt_out: Path, task_id: str, gate_id: str,
                        verifier_cmd: list[str], tests_ran: int, tests_skipped: int,
                        spec_revision: str = "", steps_used: int = 1) -> None:
  ws_checked = _check_nonsymlink(workspace, "workspace")
  top = _check_nonsymlink(
    Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ws_checked, text=True, timeout=60).strip()),
    "git toplevel",
  )
  gdir_raw = subprocess.check_output(["git", "rev-parse", "--git-dir"], cwd=ws_checked, text=True, timeout=60).strip()
  gdir = (Path(gdir_raw) if Path(gdir_raw).is_absolute() else (ws_checked / gdir_raw)).resolve()
  cdir_raw = subprocess.check_output(["git", "rev-parse", "--git-common-dir"], cwd=ws_checked, text=True, timeout=60).strip()
  cdir = (Path(cdir_raw) if Path(cdir_raw).is_absolute() else (ws_checked / cdir_raw)).resolve()
  raw_out = receipt_out if receipt_out.is_absolute() else (ws_checked / receipt_out)
  out_res = _check_nonsymlink(raw_out, "receipt_out")
  if out_res.is_relative_to(top) and not (out_res.is_relative_to(gdir) or out_res.is_relative_to(cdir)):
    raise ValueError(f"receipt_out ({out_res}) must lie outside repo worktree or inside git-dir")
  head_sha = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=top, text=True, timeout=60).strip()
  tree_sha = _worktree_tree_sha(top)
  receipt: dict[str, Any] = {
    "task_id": task_id,
    "head_sha": head_sha,
    "tree_sha": tree_sha,
    "control_plane_digest": _canonical_control_plane_digest(top, gdir, cdir),
    "steps_used": steps_used,
    "env_fingerprint": f"py{sys.version_info.major}.{sys.version_info.minor}-{sys.platform}",
    "human_takeover": False,
    "checks": [{
      "id": gate_id,
      "cmd": " ".join(verifier_cmd),
      "status": "passed",
      "exit_code": 0,
      "tests_ran": tests_ran,
      "tests_skipped": tests_skipped,
    }],
  }
  if spec_revision:
    receipt["spec_revision"] = spec_revision
  out_res.parent.mkdir(parents=True, exist_ok=True)
  out_res.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_agent_loop(task: str, workspace: Path, verifier_cmd: list[str],
                   call_llm: Callable[[str, tuple[dict[str, Any], ...], list[dict[str, Any]]], dict[str, Any]],
                   mcp_url: str = "", elicitor: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] = lambda reqs: [],
                   mcp_transport: Callable[[urllib.request.Request], dict[str, Any]] | None = None,
                   max_turns: int = 12, verifier_timeout_s: int = 60,
                   mcp_session_id: str | None = None, mcp_token: str = "",
                   receipt_out: Path | str | None = None, task_id: str = "agent-loop",
                   gate_id: str = "verifier", allow_skipped: bool = False,
                   spec_revision: str = "") -> dict[str, Any]:
  ws_checked = _check_nonsymlink(workspace, "workspace")
  git_ctx = _git_context(ws_checked)
  if receipt_out is not None:
    raw_rcpt = Path(receipt_out)
    out_preflight = _check_nonsymlink(raw_rcpt if raw_rcpt.is_absolute() else (ws_checked / raw_rcpt), "receipt_out")
    if git_ctx is not None:
      top_r, gdir_r, cdir_r = git_ctx
      if out_preflight.is_relative_to(top_r) and not (out_preflight.is_relative_to(gdir_r) or out_preflight.is_relative_to(cdir_r)):
        raise ValueError(f"receipt_out ({out_preflight}) must lie outside repo worktree or inside git-dir")
  cp_root = git_ctx[0] if git_ctx else ws_checked
  cp_init = _control_plane_digest(cp_root, git_ctx[1] if git_ctx else None, git_ctx[2] if git_ctx else None)
  agent_tree = _worktree_tree_sha(git_ctx[0]) if git_ctx else ""
  dirty_tainted = False
  messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
  active_sid = mcp_session_id
  mcp_initialized = bool(active_sid) or (mcp_transport is not None)
  v_env = _clean_env(ws_checked)
  for turn in range(1, max_turns + 1):
    reply = call_llm(STATIC_SYSTEM_PREFIX, FROZEN_TOOLS, messages)
    tool_calls = reply.get("tool_calls") or []
    messages.append({"role": "assistant", "content": reply.get("text", ""), "tool_calls": tool_calls})
    if not tool_calls:
      if _control_plane_digest(cp_root, git_ctx[1] if git_ctx else None, git_ctx[2] if git_ctx else None) != cp_init:
        return {"status": "control_plane_tampered", "turns": turn, "verifier_exit": None}
      pre_tree = _worktree_tree_sha(git_ctx[0]) if git_ctx else ""
      try:
        gate = subprocess.run(
          _resolve_cmd(verifier_cmd, ws_checked), cwd=ws_checked, env=v_env, stdin=subprocess.DEVNULL,
          text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=verifier_timeout_s,
        )
      except (subprocess.TimeoutExpired, OSError) as exc:
        messages.append({"role": "user", "content": f"VERIFIER_FAILED(error={type(exc).__name__}): {exc}"})
        continue
      if _control_plane_digest(cp_root, git_ctx[1] if git_ctx else None, git_ctx[2] if git_ctx else None) != cp_init:
        return {"status": "control_plane_tampered", "turns": turn, "verifier_exit": None}
      post_tree = _worktree_tree_sha(git_ctx[0]) if git_ctx else ""
      if git_ctx and (dirty_tainted or post_tree != pre_tree or post_tree != agent_tree):
        dirty_tainted = True
        messages.append({"role": "user", "content": "VERIFIER_FAILED(DIRTY_VERIFIER): verifier mutated worktree files"})
        continue
      combined = gate.stdout + "\n" + gate.stderr
      if gate.returncode == 0:
        tests_ran, tests_skipped, zero_effective = _parse_verifier_counts(combined, gate.returncode)
        if zero_effective or (tests_skipped > 0 and not allow_skipped):
          messages.append({
            "role": "user",
            "content": f"VERIFIER_FAILED(zero_or_skipped_tests: ran={tests_ran}, skipped={tests_skipped}):\n{combined[-4000:]}",
          })
          continue
        if receipt_out is not None:
          _write_tree_receipt(
            ws_checked, Path(receipt_out), task_id, gate_id, verifier_cmd,
            tests_ran, tests_skipped, spec_revision=spec_revision, steps_used=turn,
          )
        return {"status": "satisfied", "turns": turn, "verifier_exit": 0}
      messages.append({"role": "user", "content": f"VERIFIER_FAILED(exit={gate.returncode}):\n{combined[-4000:]}"})
      continue
    mutating_tool_ran = False
    for call in tool_calls:
      name, args = call.get("name", ""), call.get("args")
      if not isinstance(args, dict):
        obs = f"ERROR: tool '{name}' args must be a JSON object"
      elif name == "bash":
        obs = run_bash(str(args["cmd"]), ws_checked) if "cmd" in args else "ERROR: bash missing 'cmd'"
        if _control_plane_digest(cp_root, git_ctx[1] if git_ctx else None, git_ctx[2] if git_ctx else None) != cp_init:
          return {"status": "control_plane_tampered", "turns": turn, "verifier_exit": None}
        if "cmd" in args:
          mutating_tool_ran = True
      elif name == "atomic_edit":
        missing = [k for k in ("path", "old", "new") if k not in args]
        obs = (f"ERROR: atomic_edit missing {missing}" if missing
               else atomic_edit(ws_checked, str(args["path"]), str(args["old"]), str(args["new"])))
        if not missing and obs.startswith("OK:"):
          mutating_tool_ran = True
      else:
        if mcp_url and not mcp_initialized:
          active_sid, init_err = _init_mcp_http_session(mcp_url, token=mcp_token)
          if init_err:
            obs = init_err
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": obs})
            continue
          mcp_initialized = True
        obs, active_sid = _call_mcp_with_session(
          mcp_url, name, args, elicitor, mcp_transport, session_id=active_sid, token=mcp_token,
        )
      messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": obs})
    if mutating_tool_ran and git_ctx and not dirty_tainted:
      agent_tree = _worktree_tree_sha(git_ctx[0])
  return {"status": "exhausted", "turns": max_turns, "verifier_exit": None}


def _run_selftest() -> int:
  if _parse_verifier_counts(" Test Files  1 passed (1)\n      Tests  5 passed (5)\n", 0) != (5, 0, False):
    return 1
  if _parse_verifier_counts(" No test files found, exiting with code 0\n", 0) != (0, 0, True):
    return 1
  if _parse_verifier_counts("Preflight step 1 passed\ncollected 0 items\n", 0)[2] is not True:
    return 1
  if _parse_verifier_counts("Lint stage 2 passed\n", 0)[2] is not True:
    return 1
  if _parse_verifier_counts("TAP version 13\n# pass 1\n# skip 1\n", 0)[1] != 1:
    return 1
  if _parse_verifier_counts("1..2\nok 1 - a\nok 2 - b # TODO pending\n", 0) != (1, 1, False):
    return 1
  rh = _SafeMcpRedirectHandler()
  req_r = urllib.request.Request(
    "http://127.0.0.1:8001/mcp", data=b"{}",
    headers={"Authorization": "Bearer t", "Mcp-Session-Id": "s", "Proxy-Authorization": "Basic p", "X-Api-Key": "k"},
    method="POST",
  )
  nr = rh.redirect_request(req_r, None, 302, "Found", {}, "http://127.0.0.1:8002/sink")
  if nr is None or any(k.lower() in {"authorization", "mcp-session-id", "proxy-authorization", "x-api-key"} for k in [*nr.headers, *nr.unredirected_hdrs]):
    return 1
  with tempfile.TemporaryDirectory(prefix="d16_self_") as td:
    ws = Path(td)
    (ws / "app.py").write_text("VAL = 0\n", encoding="utf-8")
    (ws / ".env.example").write_text("K=1\n", encoding="utf-8")
    (ws / "CLAUDE.local.md").write_text("R=1\n", encoding="utf-8")
    (ws / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
    if not atomic_edit(ws, "pnpm-lock.yaml", "9.0", "9.1").startswith("ERROR: protected"):
      return 1
    if not atomic_edit(ws, "CLAUDE.local.md", "R=1", "R=2").startswith("ERROR: protected"):
      return 1
    if not atomic_edit(ws, ".env.example", "K=1", "K=2").startswith("OK:"):
      return 1
    turns = iter([
      {"text": "premature", "tool_calls": []},
      {"text": "patch", "tool_calls": [{"id": "1", "name": "atomic_edit", "args": {"path": "app.py", "old": "VAL = 0", "new": "VAL = 1"}}]},
      {"text": "done", "tool_calls": []},
    ])
    res = run_agent_loop(
      "set VAL=1", ws,
      [sys.executable, "-B", "-c", "import app, sys; print('1 passed' if app.VAL == 1 else '0 passed'); sys.exit(0 if app.VAL == 1 else 1)"],
      call_llm=lambda s, t, m: next(turns),
    )
    if res != {"status": "satisfied", "turns": 3, "verifier_exit": 0}:
      return 1
    gws = ws / "git_ws"
    gws.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=gws, check=True, timeout=60)
    subprocess.run(["git", "config", "user.name", "T"], cwd=gws, check=True, timeout=60)
    subprocess.run(["git", "config", "user.email", "42+t@users.noreply.github.com"], cwd=gws, check=True, timeout=60)
    (gws / "README.md").write_text("clean\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=gws, check=True, timeout=60)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=gws, check=True, timeout=60)
    res_dirty = run_agent_loop(
      "noop", gws,
      [sys.executable, "-B", "-c", "import pathlib; pathlib.Path('README.md').write_text('dirty\\n', encoding='utf-8'); print('1 passed')"],
      call_llm=lambda s, t, m: {"text": "done", "tool_calls": []}, max_turns=2,
    )
    if res_dirty.get("status") != "exhausted":
      return 1
  print(json.dumps({"selftest": "passed", "cases": 10}))
  return 0


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser(description="Minimal production-grade Coding Agent loop with TreeBoundVerificationReceipt.")
  ap.add_argument("--selftest", action="store_true", help="Run built-in offline deterministic contract tests.")
  ns = ap.parse_args(argv)
  if ns.selftest:
    return _run_selftest()
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
```

接入真实模型服务前，可先在本地用离线桩验证“早停被验证器打回 + MCP `input_required` 补参续接 + 原子修复放行”整条契约闭环（无需任何 API Key 或外网请求）：

```python

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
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
    data = _strict_json_loads(req.data.decode())
    if "inputResponses" not in data["params"]:
      return {"jsonrpc": "2.0", "id": 1, "result": {"resultType": "input_required", "inputRequests": [{"id": "r1", "field": "approver"}]}}
    return {"jsonrpc": "2.0", "id": 1, "result": {"resultType": "complete", "isError": False, "content": [{"text": "approved"}]}}
  outcome = run_agent_loop(
    "Enable READY flag", ws,
    [sys.executable, "-c", "import flag, sys; print('Ran 1 test\\nOK' if flag.READY else 'FAIL'); sys.exit(0 if flag.READY else 1)"],
    call_llm=lambda sys_p, tools, msgs: next(scripted_turns),
    mcp_url="https://mcp.example.test/mcp", elicitor=lambda reqs: [{"id": reqs[0]["id"], "value": "ci-bot"}],
    mcp_transport=fake_mcp,
  )
  if outcome != {"status": "satisfied", "turns": 3, "verifier_exit": 0}:
    raise RuntimeError(f"unexpected loop outcome: {outcome}")
```

> **适用边界**：已与 [10 · 回环探针](10-security.md#35-最小隔离落地配方linux-bwrap-凭据遮蔽启动器与本地回环守护进程-cswsh-自检)、[04 · HTTP 探针](04-mcp.md#streamable-http2026-07-28-ga端到端契约自检脚本) 及 `validate_task.py --tree-receipt`、[21 §2](21-agent-patterns.md#接收外部回执保留未运行项)、[09 §3.3](09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 完成五仓实测（见[三仓实测](research/2026-12-17-mcp-loopback-agent-loop-receipt-oss-trial.md)与[循环与切片收据实测](research/2026-12-18-agent-loop-slice-receipt-mcp-and-control-plane-oss-trial.md)）；仅覆盖单进程同步与路径防呆，不含内核沙箱与并发压测。

**依据**： [MCP `2026-07-28` 规范与 `SEP-2322` / `SEP-2243` 更新日志](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx)、[mini-swe-agent 极简循环参照](https://github.com/SWE-agent/mini-swe-agent)、[04 MCP 专题](04-mcp.md#1-先决定是否需要新增连接)；[回环守卫、MCP 探针与自建 Agent 收据三仓实测](research/2026-12-17-mcp-loopback-agent-loop-receipt-oss-trial.md)；原核实 2026-12-08，2026-12-17 补齐跨模块有状态会话与树收据契约。

### 4.7 编辑接口选型：Hashline 锚点 vs `str_replace` vs `apply_patch`

**编辑接口与模型后训练强耦合，勿把裸行号或首命中模糊替换当默认工具。** `apply_patch` 在非 OpenAI 模型上失败率可超 50%；分配式行锚点采用 5 字符锚点与 `±3` 行邻域校验，并以有状态 `--session` 绑定目标文件防跨文件错套，可拒收陈旧修改（`E_STALE_ANCHOR`）并覆盖 Python/TS/`.svelte`/`.vue` SFC。

原生训过 `apply_patch` 的 `gpt-*` 或 `<60` 行短文件无需承担 15%–25% 锚点税。离线对比见[核查记录](research/2026-12-12-edit-format-hashline-vs-patch-audit.md)、[十四模块实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)与 [`edit-format-reliability-bench`](../experiments/edit-format-reliability-bench/README.md)（**他仓采用 = 0**；**在线多模型成功率未验证**）。

**依据**：[`pi-hashline-edit-pro` v7.2.1 文档](https://pi.dev/packages/pi-hashline-edit-pro)（2026-11-29）、[Wasowski 编辑格式实证](https://levelup.gitconnected.com/harness-engineering-apply-patch-vs-str-replace-vs-unified-diff-the-edit-format-as-a-harness-92ce33b45c1d)（2026-09-24）、[编辑接口可靠性核查记录](research/2026-12-12-edit-format-hashline-vs-patch-audit.md)；核实 2026-12-12。

### 4.8 执行沙箱与凭据边界选型（Brain Outside, Secrets Outside）

**自建或二改编码 Agent 运行面时，把“推理循环（脑）”与“真实凭据”留在沙箱之外，只把“代码执行（手）”放进隔离边界。** 2026 年生产实践已形成清晰分流：

1. **隔离底座**：代码与依赖受控的短时任务用无特权、非 root、无 `docker.sock` 挂载的标准容器；需要 `sudo`、嵌套 Docker/Testcontainers 或运行不可信仓库的自治 Agent，统一上独立 guest 内核的 **MicroVM**：Firecracker / Kata / Docker Sandboxes / Matchlock。
2. **凭据与出网**：沙箱内仅注入占位符（如 `proxy-managed`），由外部代理在出网白名单内做凭据替换；代理审批必须同时绑定**目标域名白名单交集 + 配置/kit `sha256` 摘要 + 替换审计日志**（防 CVE-2026-136998 类服务名漂移劫持）。
3. **工作区写回**：对不可信或高自治任务，优先让 Agent 操作独立副本/worktree 并经 `diff/apply` 回写宿主仓，避免实时读写挂载（`live_rw`）留下 `.git/hooks`、`Makefile` 或 `.vscode/tasks.json` 自动执行炸弹。

四层隔离选型矩阵见 [10 · 安全 §3.7](10-security.md#37-编码-agent-沙箱隔离代理凭据注入与防挂载炸弹门禁) 与 [`experiments/agent-sandbox-egress-gate/`](../experiments/agent-sandbox-egress-gate/README.md)；他仓采用 0，**云端 MicroVM 逃逸抗性与真实 MITM 吞吐标为「未验证」**，详见[开源语料重放记录](research/2026-12-12-sandbox-egress-gate-real-oss-replay.md)。

**依据**：[Docker Sandboxes vs. Containers（2026-11-05）](https://www.docker.com/blog/docker-sandboxes-vs-containers/)、[Taskade AI Agent Sandboxes（2026-11-02）](https://www.taskade.com/blog/ai-agent-sandboxes)、[沙箱隔离与代理凭据核查记录](research/2026-12-12-agent-sandbox-isolation-and-proxy-secrets-audit.md)；核实 2026-12-12。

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
| 现成 Agent 的非交互模式（`claude -p`、`codex exec`） | ✅ | 可完整接收的单次代码／CI 维护起点；注意新目录核对目录信任与工具白名单；共享 CI／第三方仓用隔离 `CODEX_HOME` 而非全局 `--trust` |
| Claude Tool Runner / OpenAI Agents SDK / Google GenAI SDK AFC | ✅ | 业务工具起点；无本地文件修改需求时最轻，有工作区需求再核 `SandboxAgent` |
| Claude Agent SDK / Codex SDK / OpenHands SDK | 🧪 | 在自有基础设施与合规边界内跑编码 Agent；需锁定捆绑 CLI 版本并显式覆盖默认审批策略 |
| Claude Managed Agents / OpenAI Agents API | 🧪 | 托管长时运行、定时唤醒与容器工作区；先核数据驻留、ZDR 支持与控制面出网边界 |
| 从零手写 Agent 循环 | 👀 | 仅在现成循环无法表达所需控制流、且同题实测净收益高于长期维护负担时采用；务必遵守 §4.6 四条契约 |

## 来源

- Anthropic：Claude API 官方 Skill 含 `shared/agent-design.md` 与 `shared/managed-agents-*.md`；[Claude Agent SDK 文档](https://code.claude.com/docs/en/agent-sdk)；[claude-agent-sdk-python](https://github.com/anthropics/claude-agent-sdk-python)；[Scaling Managed Agents with stable interfaces](https://www.anthropic.com/research/managed-agents)
- OpenAI：[Agents](https://developers.openai.com/api/docs/guides/agents)、[Migrate from Agent Builder](https://developers.openai.com/api/docs/guides/agent-builder/migrate-from-agent-builder)、[Decisions](https://developers.openai.com/api/docs/guides/decisions)、[Codex SDK](https://learn.chatgpt.com/docs/codex-sdk)、[Codex app-server](https://learn.chatgpt.com/docs/app-server)、[Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)、[openai-agents-python](https://github.com/openai/openai-agents-python)
- Google / 开源生态：[googleapis/python-genai](https://github.com/googleapis/python-genai)、[google/adk-python](https://github.com/google/adk-python)、[OpenHands/software-agent-sdk](https://github.com/OpenHands/software-agent-sdk)、[SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)、[MCP 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[strands-agents/sdk-python](https://github.com/strands-agents/sdk-python)
