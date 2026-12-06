# IDE 类工具与其他

## 30 秒结论

**✅ 保留已能完成任务的入口，缺哪层就补哪层。** 只缺多会话整理，先把原 CLI 放进终端工作台；需要审计划、看 diff 或交互调试，保留有效的 IDE 集成；只关项目窗口，先核现有宿主能否继续；要关闭本机后仍执行，才考虑另一台持续运行的主机或云端，并确认所需工具不依赖本机客户端。

**⛔ 不因“后台、worktree、自托管、支持 ACP”就整套迁移。** 先核实际执行主机、必要审批、失败恢复与最终验收；其中一项不满足，就保留原路或缩小委派。

Agent 负责在目标入口完成同一任务并交回改动、检查与未完成项；人核实际文件状态、必要权限和可体验结果。换面板不能补足缺失的运行环境，也不自动保留原 CLI 的全部能力。

## 当前最高水平

**近期领先机制是持久宿主、可运行环境和可接收的工作状态，而不是统一赢家。** VS Code [8-26 Agent Host](https://code.visualstudio.com/blogs/2026/08/26/agent-host-architecture)把会话生命周期移出单个窗口；Cursor [7-30 工程复盘](https://cursor.com/blog/cloud-agent-environment)先简化启动和长期进程，再接浏览验证。Spotify [8-10 Xirp](https://portal.spotify.com/blog/introducing-xirp)独立展示跨 harness 整理与上下文接续。

| 主要选择 | 近期领先替代与反例 | 本仓决定 |
|---|---|---|
| 原 CLI、IDE 原生还是 ACP | Zed 分离整理层；Spotify 跨 harness 工作台；Thoughtworks 保留 IDE 监督的采用观察 | 只缺整理不换 harness；需要编辑器监督才试集成，逐项验能力对等 |
| 本地窗口、持久宿主还是云端 | VS Code Agent Host；Cursor 运行环境；独立 Monzo 任务环境 | 先区分关窗口与关主机；必要工具仍依赖客户端时保留该客户端 |
| 并行副本与权限怎样组合 | VS Code 分聊天、worktree、权限与 sandbox；Copilot worktree 有自动批准边界 | 隔离代码与授权分开验；不能为并行便利丢掉任务要求的人工门禁 |
| 怎样减少确认而不失控 | Kiro 本地命令隔离与云端限制；作者 headless 修复后恢复受阻的反例 | 先核实际覆盖和正常／恢复路径；不靠全局跳过批准修集成问题 |
| 接续聊天还是回退实现 | ACP 协商恢复能力；Kiro rewind／checkpoint；Zed 不同历史路径 | 迁移前验内容与文件，不把侧栏条目当完整接续 |
| 何时接收与合入 | Cursor 可运行演示；Shopify River 当前 head、人工接管及撤回 | 接最终树和原验收；证据过期或已有人接管就停止对应自动动作 |
| 规格流程与中文入口值不值得换 | Kiro 规格修订；既有跨地区资格与权限核查 | 只为具体需求／能力缺口试用；中文入口同题最优与整体迁移收益仍未覆盖 |

Anthropic [9-23 真实 Chrome 复盘](https://claude.dev/blog/how-we-made-claude-ai-faster/)提示 headless 检查可能漏掉真实客户端变化；需要这类反馈时先补观察。详细证据与负结果见[P86研究](../research/2026-10-12-community-source-records.md#p86ide入口从功能清单到执行与接收)。

## 迁移前验四件事

1. **执行在哪里**：关闭项目窗口、退出应用、断开客户端和关闭主机分别会怎样；构建、浏览器、私网与设备是否仍可达。
2. **审批怎样生效**：核目标 harness、工作区和组织策略；既验正常修改，也验出错后的诊断与获准恢复。
3. **接续什么状态**：聊天内容、代码分支、未提交文件和外部动作分别确认；多个会话是否正在改同一份代码。
4. **接收什么结果**：看实际 diff、未跟踪文件、当前 head 的检查及真实体验；Agent 的完成自报只作线索。

同一任务小范围试换即可复用既有检查；必要能力缺失就退回原路，获准修复后再验。

<a id="cursor"></a>

## Grok Build（原 Cursor）

**🧪 需要独立执行环境与实时运行反馈时再启用 Cloud Agents，不为侧栏或品牌更名盲目迁移。** SpaceX 收购后 Cursor 已更名为 **Grok Build**（`cursor.com` 仍作为入口保留），2026 年 11–12 月关键进展如下：
- **OpenAI 供模恢复并扩至 Astra（2026-12-02）**：OpenAI 曾计划于 11-12 终止供模并作临时顺延，最终于 **2026-12-02** 与 SpaceX 签署[新供模协议](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)，保留 OpenAI 模型接入并向更多开发者与企业开放 **`gpt-6.2-astra`**。
- **Live Apps 与 Grok Voice（2026-11-05/06）**：[11 月更新](https://cursor.com/changelog)支持由 Cloud Agent 一键脚手架、建 Postgres、挂组织 SSO 并托管发布内部工具，同时上线基于 Grok Voice 的双向实时语音督导（开启 Privacy Mode 时零数据留存）。
- **CLI 安全与沙箱收紧**：[近期发行说明](https://cursor.com/docs/release-notes)将 Linux 登录凭据迁入系统 Keyring（Windows 可设 `CURSOR_CLI_WINDOWS_CREDENTIAL_MANAGER=1`）、强制校核安装包 SHA-256、默认禁止同用户进程附加 CLI 调试器（需显式 `CURSOR_AGENT_ALLOW_PROCESS_INSPECTION=1`），并在 Linux 沙箱支持 `"privateTmp": true` 隔离每工作区 `/tmp` 及 `CURSOR_LOGIN_SHELL=0` 跳过登录脚本污染 `PATH`。

### 远程执行与自托管边界

- **按执行缺口迁移**：[Navan 客户案例](https://cursor.com/pt-BR/blog/navan)从依赖桌面常开转向自托管执行；[Monzo Chip](https://monzo.com/blog/building-agent-chip) 同样围绕独立任务环境、受控访问与工程师接收建设入口。
- **自托管的数据边界**：[运行位置文档](https://cursor.com/docs/cloud-agent/self-hosted/choose-runtime)仅将 checkout 与工具执行放到自有硬件，agent loop 与推理仍在云端，不满足“全部数据不出域”要求。
- **机器池运维成本**：My Machines 与 Team Pools 需自行承担在线率、镜像与重置维护；托管环境够用时不自建机器池。

**依据**：[OpenAI × SpaceX 12-02 协议更新](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)、[Cursor Changelog](https://cursor.com/changelog)、[Cursor Release Notes](https://cursor.com/docs/release-notes)（2026-12-05 核实）；运行位置文档、Navan 与 Monzo 复盘（2026-10-22 核实）。

## Devin Desktop（合并原 Windsurf）

**🧪 需要“本地编辑器 + 多会话自主推进 + 内嵌浏览器核验”合一时可评估 Devin Desktop（`v3.15.14+`），已有稳定 CLI 工作流不必迁入。**

- **产品线合并**：Cognition 已将原 Windsurf IDE 整合进 [Devin Desktop](https://docs.devin.ai/desktop/changelog)（`v3.14`–`v3.15.14`，2026-11 至 12-03），统一承载 Devin Cloud、**Devin Local**、多工作树 Cascade Agent 与 Agent Command Center 多标签页。
- **Devin Bots 与内嵌浏览器门禁**：`v3.14`（11-17）上线按结果目标跨会话持续执行的 **Devin Bots**；`v3.15.14`（11-25）新增持久 Cookie 与 DOM 选区发送的内置 **Browser tab**，并于 12-02 支持团队管理员按域名白名单限制预览与访问范围；Devin Local 跨工作区挂载外部 git worktree 需经显式审批。

**依据**：[Devin Desktop Changelog](https://docs.devin.ai/desktop/changelog)（2026-12-05 核实）。

## JetBrains（IntelliJ / Rider / PyCharm…）

**🧪 需要 IDE 语义、调试和审查时先保留现有工程入口，分清 AI Chat 集成、ACP 与独立插件。**

- **接入路径差异**：[Claude Agent](https://www.jetbrains.com/help/ai-assistant/claude-agent.html) 与独立 Claude Code Beta 插件分属不同路径；[ACP 文档](https://www.jetbrains.com/help/ai-assistant/acp.html)仍列 WSL 不支持，其他入口按各自契约核对。
- **自动上下文与 `.aiignore`**：当前 [Codex](https://www.jetbrains.com/help/ai-assistant/codex-agent.html) 与 Claude 集成默认只传当前文件与选区（非全部打开文件），且均不遵循 `.aiignore`；依赖 `.aiignore` 隔离敏感文件时勿直接迁入。
- **运行时与引擎工程**：认证与命令边界见[既有接入核查](../research/2026-10-12-community-source-records.md#jetbrains同名-agent-不等于原-cli-环境)；C#／Unity 项目沿用已能编译验证的 IDE，详见 [Unity 条件起点](../../domains/game-dev/unity/README.md#一页纸推荐2026-12)。

**依据**： JetBrains AI Assistant／ACP 官方文档； 路径与数据边界核查；核实 2026-10-22。

## VS Code + GitHub Copilot（CLI / App / VS Code）

**✅ 已有 VS Code 工作流可先保留；是否用 Copilot、Claude 或 Codex 另核 harness 与有效策略。**

- **跨窗口与主机条件**：[Agent Host](https://code.visualstudio.com/docs/agents/concepts/agent-host) 支持跨窗口接续，但本地模式仍要求应用和主机运行，客户端贡献的工具会随断开失效。
- **Worktree 默认审批风险**：[审批文档](https://code.visualstudio.com/docs/agents/run/approvals)明确 Copilot harness 的 Worktree sessions 默认启用 Allow all；需人工门禁的任务勿直接选用，sandbox 也不覆盖全部工具。
- **多会话同树冲突**：[会话管理](https://code.visualstudio.com/docs/agents/run/sessions/manage-sessions)允许同一工作树开多个聊天，fork 对话也不自动隔离代码；并行修改前须先核分支与工作树。

<a id="copilot接入与治理边界"></a>

### Copilot CLI（`v1.0.121`）与治理边界

- **独立终端 Agent 与交互入口**：旧 `gh copilot` 扩展已退役，独立包 `@github/copilot`（截至 2026-12-04 达 **`v1.0.121`**，需 Node.js 22+）与云端 Coding Agent 共用同一套 harness 并内置 GitHub MCP；11–12 月新增 `/code`（在 VS Code 打开当前会话）、统一 `/settings` 搜索面板与托管仓库默认开启的 `tgrep` `/index`。
- **多模型选择器与 AI Credits 计费**：内置模型覆盖 **Claude Fable 5.2、GPT-6.2 Astra、GPT-6.1 Terra、Gemini 4 Hydrogen**，统一按 GitHub AI Credits（`$0.01/credit`，Pro `$10/月` 含 1,500 credits）扣减；其内部组合 Copilot Fusion 在 [Terminal-Bench 4.1](https://www.tbench.ai/) 录得 `71.2%`。
- **沙箱网络与子进程控制**：`v1.0.109`–`v1.0.121` 支持按 IPv4/IPv6 CIDR 配置主机允许／拒绝列表、`sandbox.userPolicy.network.extraCaCertificates` 信任企业 TLS 代理证书、`features.browserUse` 禁用内置浏览器操控，以及一键阻断派生子进程的开关。
- **资格、落盘与回退边界**：Free、BYOK 与企业托管资格不同（见[接入核查](../research/2026-10-12-community-source-records.md#copilot-cli接入与治理范围)）；VS Code [Review and revert](https://code.visualstudio.com/docs/agents/run/review-code-edits) 下编辑直接落盘，pending／Keep 仅为审阅标记，checkpoint 不撤销外部副作用。

**依据**：`@github/copilot` npm 发行记录（`v1.0.121`，2026-12-04）、[Terminal-Bench 4.1](https://www.tbench.ai/)（2026-12-05 核实）；VS Code Agent Host、审批与代码审阅文档（2026-10-22 核实）。

## Kiro（AWS）

**🧪 规格有助于跨步骤保留决定时采用，不把三份文档当目标。**

- **规格同步**：原生需求／设计／任务及 Sync Files 在实现出现新约束后仍须回核代码与检查；额外文档不改变决定时退回短说明（见[规格修订核查](../research/2026-10-12-community-source-records.md#kiro规格修订能力与采用边界)）。
- **云会话门禁**：[云会话](https://kiro.dev/docs/cloud-sessions/)由服务端克隆仓库、不上传本地副本，但当前不支持 Supervised 或逐修改批准；需人工逐改确认时保留本地路径。
- **本地沙箱范围**：[10-14 工程说明](https://kiro.dev/blog/local-sandboxing/)与[沙箱契约](https://kiro.dev/docs/sandbox/)仅覆盖 shell 子进程（stdio MCP 需另启包装，内建文件工具与远程 MCP 不在列），状态显示 Unavailable 时无隔离。
- **rewind 与 checkpoint**：[能力表](https://kiro.dev/docs/checkpoints/)中 IDE 提供 checkpoint（回文件与上下文，不跟踪 bash／MCP 改动且可能覆盖后续人工编辑），CLI 提供 rewind（仅分叉对话，checkpoint 为 v2 实验项），Web／Mobile 均不支持；异步任务另须预演故障恢复（参见[headless 实验反例](https://github.com/nobu-13/article06-kiro-agentic-cicd/tree/0148056517d95cb4dad354e93c26e6e67ab11403)）。

**依据**： Kiro 云会话、沙箱与 checkpoints 文档（10-21 更新）； 9 月 headless 实验； 门禁与回退边界；核实 2026-10-22。

<a id="zed"></a>

## Zed（`v1.31.0`）

**🧪 只缺会话整理，先试 Terminal Threads；需要结构化编辑／审查才试 ACP（截至 2026-12-02 稳定版 `v1.31.0`，GitHub `96.4k` stars）。**

- **Terminal Threads**：[终端线程](https://zed.dev/docs/ai/terminal-threads)仅由 Zed 整理窗口，认证、模型、工具和指令仍归原 CLI；关闭线程不进 Zed Thread History，需按原 CLI 方式恢复。
- **ACP 协商与审批**：[ACP v1 会话规范](https://agentclientprotocol.com/protocol/v1/session-setup)中历史加载为可选能力，[权限调用](https://agentclientprotocol.com/protocol/v1/tool-calls)亦依赖客户端实现（如 [#62788](https://github.com/zed-industries/zed/issues/62788) 在 1.15.0／macOS 12.3 报告审批卡缺失仍 Open）；接入后须先在测试任务跑通审批、取消与继续。
- **历史落盘分路**：native-agent 退出落盘与 Terminal Threads 的 CLI 历史互不互通，详见[采用与维护链](../research/2026-10-12-community-source-records.md#p82独立层的采用与维护责任)。

**依据**： Zed 文档与 ACP v1 规范； Zed #62788； 整理层与协议边界；核实 2026-10-22。

## 国内工具（面向中文开发者）

🧪 **先按地区、账号和必要功能核资格，再比较续费价与额度。** 免费额度、试用和首期优惠不代表持续工作成本；不满足目标功能或额度需求时，撤回仅凭低标价的选择。具体订阅边界与来源见[来源与未决范围](../research/2026-10-12-community-source-records.md#国内工具订阅入口与持续成本)。

| 入口 | 先核什么 | 不满足时怎么办 |
|---|---|---|
| Trae、Qoder／通义灵码、Kimi Code | 地区、账号类型、存量／新套餐及实际 Code 权益；资格和续费回[原核查](../research/2026-10-12-community-source-records.md#国内工具订阅入口与持续成本)及[02](../02-models-and-cost.md#4-国内-coding-plan) | 不把同名、相同 Credits 或首月价当跨区等价；先保留已有合格入口 |
| CodeBuddy | CN IDE 的 Ask／Plan、插件 Craft 和 CLI `plan` 分开核；CLI 计划模式不保证只读 | 需要只读规划时选确实符合边界的模式，见[原契约核查](../research/2026-10-12-community-source-records.md#codebuddy入口与计划权限) |
| Qwen Code | 自选服务商、工具协议及维护成本 | 回[开源 Agent](open-source-agents.md)比较，不因免费或同模型就换入口 |

> 国内另一条常见路线是：**Claude Code / OpenCode 这类 harness + 国产模型的 Coding Plan**（GLM、Kimi、MiniMax 等提供与 Anthropic 兼容的接口）。见 [02 模型与成本](../02-models-and-cost.md#4-国内-coding-plan)。

## 接收与长期维护

**把“可演示”接到当前代码上。** [Shopify River](https://shopify.engineering/river-vulnerability-remediation)（2026-09-02）在 rebase 后作废旧 head 绿灯、遇人工接管即交回维护者，并撤回前提不成立的补丁。迁移入口时保留原任务的测试、真实使用路径与后续二改要求，综合适配、等待、人工复核与返工决定去留；新入口未补足缺口或维护负担抵消收益即撤回。

## 来源

本页决定性原文、作者、时间、读取范围和被排除的评测，集中见[P86证据记录](../research/2026-10-12-community-source-records.md#p86ide入口从功能清单到执行与接收)。套餐、模型与一般工作流分别回[02](../02-models-and-cost.md)、[01总览](README.md)和[20](../20-codex-long-horizon.md)，避免在入口页维护第二份名单。
