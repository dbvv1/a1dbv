# IDE 类工具与其他

## 30 秒结论

- **✅ 默认做法**：将**编辑器审阅界面**与**底层 Agent 执行架构（Harness）**解耦选型——已有顺手的 CLI（Codex / Claude Code / OpenCode）时，只缺多会话管理就用 Zed Terminal Threads，需要内联 Diff 审阅就走 **Zed ACP（`v1.31+`）** 或 **VS Code Agent Host（`1.148`）**；需要“独立云环境 + 实时浏览器可视化验证”再按需启用 **Grok Build（原 Cursor）Cloud Agents** 或 **Devin Desktop（原 Windsurf，`v3.15.14+`）**。
- **⛔ 反模式与撤回条件**：严禁因品牌改名、侧栏花哨功能或“支持 ACP / Worktree / 规格文档”就整套推翻已能稳定验收的工作流；严禁在不知晓 **VS Code Copilot Worktree 默认开启 `Allow all`** 或 **JetBrains 内置集成忽略 `.aiignore`** 的前提下直接跑含敏感配置的任务。迁移后只要在「执行位置、审批拦截、上下文装载、当前树接收」任一环退步，立即退回原 CLI。

| 你当前的核心缺口 | 2026-12 默认组合 | 关键边界与撤回条件 |
|---|---|---|
| 保留原生 CLI 能力与计费，仅补多会话并排与结构化 Diff 审阅 | **Zed `v1.31+`**（Terminal Threads 或 `agent_servers` ACP 接入） | ACP 历史加载与工具审批卡取决于双端协商（先测拒绝与取消）；Zed Skills 不向外部 ACP 进程生效 |
| 关掉单个编辑器窗口后会话不断，或跨 DevContainer / SSH 续跑 | **VS Code `1.148` Agent Host** + `@github/copilot` CLI `v1.0.121`（或 Claude/Codex 宿主） | Worktree 模式须手工收紧默认 `Allow all`；关宿主机仍会中断本地 Agent Host 及窗口扩展贡献工具 |
| 需要预置全栈环境、内嵌持久态浏览器点选 DOM 或远程异步出 PR | **Grok Build**（`.cursor/environment.json`）或 **Devin Desktop `v3.15.14+`**（Browser tab + Devin Bots） | Grok Build 自托管 Runtime 推理仍在云端（非全离线）；指定云 build 时锁定旧环境快照，改配置后须重建 |

**依据**：各 IDE 官方架构博客、ACP v1 规范、发行日志与本仓 [P86 证据记录](../research/2026-10-12-community-source-records.md#p86ide入口从功能清单到执行与接收)；核实 **2026-12-08**。

<a id="当前最高水平"></a>

## 当前最高水平：四层解耦与可接收的工作状态

**2026 下半年 IDE 演进的最大增量不是聊天框样式，而是编辑器 UI、持久会话宿主、Agent Harness 循环与隔离运行环境四层解耦。** VS Code [8-26 Agent Host](https://code.visualstudio.com/blogs/2026/08/26/agent-host-architecture) 用 AHP 把会话移出单窗口扩展进程；Zed 与 Junie 接入开放 [ACP 协议](https://agentclientprotocol.com/protocol/v1/session-setup)；Grok Build [7-30 云环境](https://cursor.com/blog/cloud-agent-environment)与 Anthropic [9-23 Chrome 复盘](https://claude.dev/blog/how-we-made-claude-ai-faster/)证明确定性进程底座远胜堆提示词；Spotify [8-10 Xirp](https://portal.spotify.com/blog/introducing-xirp) 则展示了跨多 Harness 的企业编排。

```mermaid
flowchart TB
  UI["1. 编辑器交互与审阅层: Zed UI / VS Code 窗口 / JetBrains Air / Devin Desktop"] -->|"ACP (stdio JSON-RPC) 或 AHP 状态同步"| Host["2. 会话宿主与路由层: Zed ACP Client / VS Code Agent Host 守护进程"]
  Host -->|"独立进程生命周期与自有认证"| Harness["3. Agent Harness 循环层: Claude Code / Codex CLI / OpenCode / Copilot SDK / Junie"]
  Harness -->|"受控工具调用与环境探针"| Env["4. 执行与验证环境层: 本地 Worktree + OS 沙盒 / DevContainer / 云端 VM + 真实浏览器"]
```

| 架构决策点 | 2026-12 领先参照与真实反例 | 本仓工程裁决 |
|---|---|---|
| 原生 CLI、Terminal 托管还是 ACP 协议接入 | Zed 区分 Terminal Threads 与 External Agents；部分早期客户端存在 ACP 审批卡漏弹（`#62788`） | 只缺窗口整理先用 Terminal Threads（100% 保原 CLI 行为）；需逐块审 Diff 再接 ACP 并实测审批阻断 |
| 关窗口续跑 vs 关本机续跑 | VS Code `1.129`–`1.148` Agent Host（支持防休眠与 SSH/DevContainer）；Grok Build / Monzo 独立云任务环境 | 只关项目窗口选本地持久 Agent Host；合盖关机必须推进选云端或远端 SSH 宿主，并剥离窗口端依赖工具 |
| 并行 Worktree 与权限如何叠加 | VS Code Copilot Worktree 会话默认 `Allow all`；同树多聊天／fork 不隔离落盘文件 | **代码隔离与权限放行必须拆开核验**；严禁为了并行开树顺带把人工安全门禁一并豁免 |
| 规格驱动（Spec-Driven）与跨表面回退 | AWS Kiro `1.x` 统一 `.kiro/hooks/*.json`，但 IDE checkpoint 不跟踪 bash/MCP 改动且云会话无逐改审批 | 规格文档仅在跨多步对齐契约时启用；回退一律以 Git 暂存／提交树为准，不轻信 IDE 侧栏撤回按钮 |

**依据**：[VS Code Agent Host 架构](https://code.visualstudio.com/blogs/2026/08/26/agent-host-architecture)、[Cursor 云环境复盘](https://cursor.com/blog/cloud-agent-environment)、[Spotify Xirp](https://portal.spotify.com/blog/introducing-xirp)、[Anthropic Chrome 复盘](https://claude.dev/blog/how-we-made-claude-ai-faster/)；核实 2026-12-08。

<a id="迁移前验四件事"></a>

## 迁移前验四件事（跨宿主四项对等性实测清单）

把日常工作从已验证 CLI 迁入任何 IDE 面板、ACP 宿主或云工作台前，**用同一个带负例的小真实任务逐项跑完下方四项对等性测试，任一不达标即退回**：

| 对等性维度 | 必做实测动作与探测方法 | 常见隐性退化（命中即判不合格） |
|---|---|---|
| **1. 执行位置与断连存续** | 启动一个 60 秒测试命令，依次测试：① 关闭当前项目窗口；② 退出 IDE 主程序；③ 断开内网／本机休眠 | 误把本地 Agent Host 或 Remote Control 当云端托管（关机即停）；或关窗口后客户端扩展注册的自定义工具直接报 `tool not found` |
| **2. 有效审批与自动放行暗门** | 让 Agent 尝试一次受控越界动作（如修改锁定配置、`mv` 文件或发起未授权外联），观察是否准确弹出审批卡或按退出码 `2` 硬阻断 | 迁入 VS Code Copilot Worktree 后静默变成 `Allow all`；Kiro 云会话无逐改 Supervised 模式；ACP 客户端漏渲染审批请求致会话假死 |
| **3. 指令、忽略规则与 MCP 装载** | 在 `AGENTS.md` 放一条独特口令、在 `.aiignore`／`.gitignore` 放一个哨兵假敏感文件，让 Agent 自报已读规则并尝试检索目录 | JetBrains 内置 Codex／Claude 集成无视 `.aiignore` 读取敏感文件；Zed Skills 未传入外部 ACP 进程，或 Zed 与原生 CLI 双重转发同一 MCP 造成工具重名冲突 |
| **4. 落盘语义、回退与结果接收** | 让 Agent 连续改两处文件并调一次 bash 生成产物，点面板的 Revert／Undo，再用 `git status --ignored` 与当前 HEAD 门禁复核 | VS Code 编辑早已直接落盘（Pending 只是 UI 标记）；IDE checkpoint 撤回了源文件却留下 bash 生成的脏产物与外部副作用；[Shopify River](https://shopify.engineering/river-vulnerability-remediation) 式 rebase 后旧 HEAD 绿灯未作废 |

<a id="zed"></a>

## Zed（`v1.31+`）与 ACP（Agent Client Protocol）完整接入契约

**🧪 只缺多终端会话排布先用 [Terminal Threads](https://zed.dev/docs/ai/terminal-threads)；需要编辑器内多文件 multibuffer 逐块审阅补丁且保留自有 Agent 订阅／API 时，采用 Zed `v1.31.0+`（2026-12-02 发布，`96.4k`★）的 ACP 外部 Agent 架构。**

### 1. 编辑器 UI 与外部 Agent 进程解耦边界

根据 [Zed External Agents 官方契约](https://zed.dev/docs/ai/external-agents)与 [ACP v1 规范](https://agentclientprotocol.com/protocol/v1/session-setup)（`v1.5.0` 起已废弃旧 ACP 扩展包，统一转向内置 **ACP Registry** 与 `agent_servers` 自定义进程）：
- **归属外部 Agent Harness 进程（Zed 不接管、不加收费用）**：模型与供应商路由、登录态／订阅扣额（如 ChatGPT Plus/Pro 登录、Claude 订阅、OpenCode Go 额度）、以及原生 `AGENTS.md`／`CLAUDE.md` 与原生 Agent Skills。
- **不跨 ACP 边界生效的 Zed 本地项**：Zed Agent Profiles 与 Zed Skills **不会**注入外部 ACP 线程；Terminal Threads 关闭后也不进 Zed Thread History，须按原 CLI `resume` 恢复。
- **MCP 转发与权限双重门**：Zed 配置的 MCP 服务器可通过 ACP 转发给外部 Agent，同时外部 Agent 也会读取自身原生 MCP 配置——若工具缺失或重复出现，需双端同时核查；工具审批由 ACP [`tool-calls` 权限协商](https://agentclientprotocol.com/protocol/v1/tool-calls)与原生权限共同决定（历史版本如 [#62788](https://github.com/zed-industries/zed/issues/62788) 曾报告特定系统下审批卡未渲染，首次接入务必跑一次拦截自检，并用命令面板 `dev: open acp logs` 查看双向 JSON-RPC 报文）。

| 接入模式（Zed `v1.31+`） | 认证与计费归属 | 原生 `AGENTS.md` / Skills | 结构化 multibuffer Diff 审阅 | 历史落盘与恢复方式 |
|---|---|---|---|---|
| **Terminal Threads** | 100% 原 CLI 自管 | 100% 原 CLI 原生加载 | 无（纯终端交互流） | 不进 Zed Thread History，回原 CLI `--resume` |
| **ACP External Agents** | 外部 Agent 子进程自管 | 外部 Agent 原生加载（Zed Skills 不生效） | ✅ 原生编辑器 Diff 审阅与行级拒绝 | 视外部 Agent 是否实现 ACP 历史可选能力及导入归档 |
| **Zed Native Agent** | Zed 托管计划或 BYOK | 读取 Zed Rules / Zed Skills | ✅ 原生编辑器 Diff 审阅 | 退出落盘至 Zed 本地 Thread History |

### 2. `~/.config/zed/settings.json` 完整 ACP 接入配置

除了一键从 ACP Registry 安装 Claude Agent、Codex CLI、Gemini CLI、Copilot 外，可在 `~/.config/zed/settings.json` 的 `agent_servers` 下精确声明自定义或固定参数的 ACP 进程（涵盖 OpenCode、JetBrains Junie CLI 及内网自定义 Harness）：

```json
{
  "agent_servers": {
    "opencode-local": {
      "type": "custom",
      "command": "opencode",
      "args": ["acp"],
      "env": {
        "OPENCODE_CONFIG_DIR": "./.opencode"
      }
    },
    "junie-acp": {
      "type": "custom",
      "command": "junie",
      "args": ["--acp", "true"],
      "env": {}
    },
    "enterprise-harness": {
      "type": "custom",
      "command": "node",
      "args": ["./tools/acp-bridge/index.mjs", "--acp", "--strict-approvals"],
      "env": {
        "LOG_LEVEL": "warn"
      }
    }
  }
}
```

**依据**：[Zed ACP Client](https://zed.dev/acp/editor/zed)、[Zed External Agents 文档](https://zed.dev/docs/ai/external-agents)、[Zed All Settings 参考](https://zed.dev/docs/reference/all-settings)、[ACP v1 规范](https://agentclientprotocol.com/protocol/v1/session-setup)及 [#62788](https://github.com/zed-industries/zed/issues/62788)；核实 2026-12-08。

## VS Code（`1.148` Agent Host）+ GitHub Copilot CLI（`v1.0.121`）

**✅ 已有 VS Code 工程可利用 Agent Host 获得跨窗口持久会话，但启用并行 Worktree 前必须先锁死审批与分支隔离。**

### 1. Agent Host 持久进程架构与 Worktree 三大权限陷阱

- **Agent Host（`1.129` 引入，`1.138`–`1.148` 扩至远端）**：[Agent Host](https://code.visualstudio.com/docs/agents/concepts/agent-host) 将 Copilot、Claude 与 Codex 置于独立于单窗口 Extension Host 的守护进程，窗口经 MIT 开源的 **Agent Host Protocol（AHP）** 订阅状态流；`1.138`/`1.139` 支持 Dev Container、SSH、Tunnel 与 WSL；**`1.148`（2026-12-02）**将首字延迟追平旧架构 5% 内并新增 `sessions.keepAwakeWhileWorking`（外接电源下防关窗休眠）。**边界**：退出整个 VS Code 或断电仍会终止运行，依赖原窗口注册的扩展工具会随关窗掉线。
- **陷阱一：Worktree 会话默认 `Allow all`**：[官方审批文档](https://code.visualstudio.com/docs/agents/run/approvals)明确记载，Copilot Harness 在新建 [Worktree 会话](https://code.visualstudio.com/docs/agents/run/worktrees)中**默认启用 `Allow all` 自动放行**，且内置 sandbox 不覆盖全部工具——必须包含人工门禁的高风险仓库切勿直接以默认配置放跑。
- **陷阱二：同树多会话与直接落盘**：[会话管理](https://code.visualstudio.com/docs/agents/run/sessions/manage-sessions)允许在同一工作目录开多条聊天（fork 对话亦不自动建新分支），并发写入会互相踩踏；同时 [Review and revert](https://code.visualstudio.com/docs/agents/run/review-code-edits) 下的编辑**直接写入磁盘真实文件**，界面上的 `Pending`／`Keep` 只是审阅标记，点撤回亦无法回滚已执行的终端命令或外部 API 副作用。

<a id="copilot接入与治理边界"></a>

### 2. Copilot CLI（`v1.0.121`）沙箱网络与多模型治理

旧 `gh copilot` 扩展已彻底退役，由独立包 `@github/copilot`（截至 2026-12-04 稳定版 **`v1.0.121`**，需 Node.js 22+）与云端 Coding Agent 共用同一 Harness（内置 GitHub MCP、`/code` 一键拉起 VS Code 当前会话、统一 `/settings` 与托管仓默认开启的 `tgrep` `/index`）：
- **模型矩阵与 AI Credits**：内置支持 **Claude Fable 5.2、GPT-6.2 Astra、GPT-6.1 Terra、Gemini 4 Hydrogen**，按 GitHub AI Credits（`$0.01/credit`，Pro `$10/月` 含 1,500 credits）统一扣减；内部编排模式 Copilot Fusion 在 [Terminal-Bench 4.1](https://www.tbench.ai/) 录得 `71.2%`。
- **企业网络 CIDR 与子进程封锁（`v1.0.109`–`v1.0.121`）**：支持基于微软 MXC 的跨平台 OS 本地沙箱（企业托管策略可强制锁死），可按 IPv4/IPv6 CIDR 配置出网允许／拒绝列表、信任企业 TLS 代理根证书并关闭内置浏览器操控：

```json
{
  "sessions.keepAwakeWhileWorking": "externalPower",
  "features": {
    "browserUse": false
  },
  "sandbox": {
    "enabled": true,
    "blockChildProcesses": true,
    "userPolicy": {
      "network": {
        "allowCidrs": ["10.20.0.0/16"],
        "denyCidrs": ["169.254.169.254/32", "10.0.0.0/8"],
        "extraCaCertificates": ["/etc/ssl/certs/corp-proxy-root-ca.pem"]
      }
    }
  }
}
```

**依据**：[VS Code Worktrees（12-02）](https://code.visualstudio.com/docs/agents/run/worktrees)、[VS Code 1.148 发行动态（12-02）](https://visualstudiomagazine.com/blogs/release-radar/2026/12/vs-code-1-148-speeds-up-agent-chat-and-expands-remote-workflows.aspx)、[Agent Host 与 AHP 剖析](https://dev.to/gabrielanhaia/vs-code-can-now-run-claude-and-codex-in-a-separate-agent-host-what-that-process-does-fod)、`@github/copilot` `v1.0.121` 发行记录与 [Terminal-Bench 4.1](https://www.tbench.ai/)；核实 2026-12-08。

<a id="cursor"></a>

## Grok Build（原 Cursor，2026-11-30 更名）

**🧪 需要“云端独立全栈容器 + 浏览器可视化自验”时启用 Cloud Agents，不为品牌更名或语音侧栏盲目切换主力工具。**

- **SpaceX 整合更名与 OpenAI `gpt-6.2-astra` 供模恢复**：继 2026 年 8 月完成收购后，SpaceX 于 **2026-11-30** 将 Cursor 正式更名为 **Grok Build**（含桌面 IDE 与内置原 Agent Harness 的终端产品 **Grok Build TUI**，`cursor.com` 仍保留跳转兼容，套餐 Free 至 Ultra `$200/月`，第三方模型按 API 目录价另计）。OpenAI 曾拟于 11-12 断供，最终于 **2026-12-02** 与 SpaceX 签署[新供模协议](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)，不仅保留既有接入，还向开发者与企业开放了 **`gpt-6.2-astra`**。
- **云端环境契约（`.cursor/environment.json`）与浏览器验证回路**：其云端底座围绕“一键拉起长进程 + 真实浏览器截图与交互验证”构建（11 月新增一键建 Postgres + 组织 SSO 托管内部工具的 Live Apps 及 Privacy Mode 零留存的 Grok Voice 实时语音督导）。**高频排障盲区**：自 10-19 环境变更起，无预设环境的新任务读取仓库已提交的 `.cursor/environment.json`；但**一旦任务指定了既有 build ID，将严格沿用该 build 冻结的旧快照配置**，修改仓库内的 `environment.json` 不会生效，必须显式触发新环境构建：

```json
{
  "install": "npm ci && npx playwright install --with-deps chromium",
  "start": "npm run dev -- --host 127.0.0.1 --port 3000",
  "ports": [3000],
  "terminals": [
    { "name": "dev-server", "command": "npm run dev -- --host 127.0.0.1 --port 3000" }
  ],
  "sandbox": {
    "privateTmp": true
  }
}
```

- **自托管 Runtime 数据边界与本机 CLI 加固**：[Self-Hosted Runtime](https://cursor.com/docs/cloud-agent/self-hosted/choose-runtime)（如 [Navan](https://cursor.com/pt-BR/blog/navan) 模式）仅把检出与工具执行留在自有机器池，**循环编排与推理仍在云端**，不满足“代码零出域”合规且需维护镜像重置。本地 CLI 已将 Linux 凭据迁入系统 Keyring（Windows 可设 `CURSOR_CLI_WINDOWS_CREDENTIAL_MANAGER=1`）、强校安装包 SHA-256、默认阻断同用户 `ptrace`（需 `CURSOR_AGENT_ALLOW_PROCESS_INSPECTION=1`），并支持 `"privateTmp": true` 与 `CURSOR_LOGIN_SHELL=0` 防登录脚本污染 `PATH`。

**依据**：[OpenAI × SpaceX 12-02 协议公告](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)、[Cursor → Grok Build 变更核查（12-06/07）](https://nimbalyst.com/blog/cursor-is-now-grok-build/)、[Cursor Changelog](https://cursor.com/changelog)、[Release Notes](https://cursor.com/docs/release-notes)及 [自托管运行位置文档](https://cursor.com/docs/cloud-agent/self-hosted/choose-runtime)；核实 2026-12-08。

## Devin Desktop（合并原 Windsurf，`v3.15.14+`）

**🧪 需要“本地编辑器 + 多工作树异步面板 + 带持久登录态的内嵌浏览器 DOM 选区投递”一体化体验时评估 Devin Desktop；纯终端重度用户无需迁入。**

- **Windsurf 并入与双模工作台**：Cognition 已将原 Windsurf IDE 彻底整合为 **[Devin Desktop](https://docs.devin.ai/desktop/changelog)**（2026-11 至 12-03 推进至 `v3.14`–`v3.15.14`，套餐 Free / Pro `$20/月` 起），在同一 Agent Command Center 看板内统一调度 **Devin Local**、**Devin Cloud** 与多工作树 Cascade Agent（注：其使用自有 Harness，不直接运行原生 Claude Code 或 Codex 循环）。
- **Devin Bots 与受控 Browser Tab**：`v3.14`（11-17）引入跨会话持续追踪结果目标的 **Devin Bots**；`v3.15.14`（11-25）内置支持持久 Cookie 与一键截取 DOM 选区发给 Agent 的 **Browser tab**，并于 12-02 补齐企业管理员**预览与访问域名白名单**策略；Devin Local 跨工作区挂载外部 Git Worktree 强制要求人工显式批准。

**依据**：[Devin Desktop Changelog](https://docs.devin.ai/desktop/changelog)（2026-12-05 核实）。

<a id="jetbrainsintellij--rider--pycharm"></a>

## JetBrains（IntelliJ / Rider / PyCharm…）+ Air / Junie / ACP

**🧪 重度依赖 C#／Java／Kotlin 强语义重构、断点调试与 Unity／Unreal 引擎联调的工程，保留 JetBrains IDE 主场，但必须分清 Air（Junie）、AI Chat 内置集成与 ACP 三条截然不同的数据边界：**

1. **Junie Legacy 退役与内置 Air 工作台**：独立 [Junie Legacy 插件](https://plugins.jetbrains.com/plugin/26104-junie-the-ai-coding-agent-by-jetbrains/)于 `2027-01-07` 在 2026.2／2026.3 停运并迁入内置多 Agent 窗口 **Air**。`.junie/` 规范与订阅原样继承；Air 支持多 Worktree 并行展示变更与成本，默认开启 **Eco mode**（前沿模型规划、轻量模型构建；跨模块构建走偏时手动关闭）。
2. **Junie CLI 的双向 ACP 能力与 WSL 补齐**：[Junie CLI（2026-11-27 文档）](https://junie.jetbrains.com/docs/junie-cli-acp.html)现支持作为标准 ACP Server 接入外部编辑器，同项目打开 JetBrains IDE 时还可在会话中执行 `/ide` 检查并调用 IDE 编译器与检查器诊断：

```bash
# 以 ACP 协议启动 Junie CLI 并验证当前版本与 IDE 桥接状态
junie --version
junie --acp true
```

`263.2144.30`（11-18）已补齐 **Junie ACP 对 WSL 项目的支持**，而通用 [AI Assistant ACP 客户端文档](https://www.jetbrains.com/help/ai-assistant/acp.html)中的其他外部 Agent 在 WSL 下仍列不支持，混用前须单测。
3. **致命数据边界：内置 Codex／Claude 集成忽略 `.aiignore`**：当前 AI Assistant 内置的 [Codex](https://www.jetbrains.com/help/ai-assistant/codex-agent.html) 与 [Claude Agent](https://www.jetbrains.com/help/ai-assistant/claude-agent.html) 集成默认仅自动附带当前活动文件与选区，且**二者均不遵循 `.aiignore` 过滤规则**——依靠 `.aiignore` 隔离密钥或专有代码的仓库切勿直接混用，应改走受控 CLI 或外层沙盒。Unity／C# 编译验证路线详见 [Unity 领域入口](../../domains/game-dev/unity/README.md#一页纸推荐2026-12)。

**依据**：[Junie for ACP Clients（11-27）](https://junie.jetbrains.com/docs/junie-cli-acp.html)、[Junie → Air 迁移说明（11-18）](https://plugins.jetbrains.com/plugin/26104-junie-the-ai-coding-agent-by-jetbrains/)、JetBrains AI Assistant Codex／Claude／ACP 官方文档；核实 2026-12-08。

## AWS Kiro（`1.x` Spec-Driven Hooks 与沙箱边界）

**🧪 仅当跨步骤特性确实受益于「需求 → 设计 → 任务列表」显式同步与事件触发护栏时采用 Kiro，不把凑齐三份 Markdown 规格当成交付目标。**

- **IDE `1.x` 与 CLI V3 统一的 `.kiro/hooks/*.json`（v1 Schema）**：Kiro `1.0+` 废弃了旧 `.kiro.hook` 表单格式，改为跨 IDE／CLI／Kiro Crew 通用的独立 JSON 文件（支持项目级 `.kiro/hooks/*.json` 与全局 `~/.kiro/hooks/*.json` 并行触发）。其中 `PreToolUse`、`UserPromptSubmit` 与 **`PreTaskExec`（规格子任务启动前）**三类 PascalCase 触发器支持**命令退出码 `2` 硬阻断**（其余非零退出码仅记为运行错误而不拦截）：

```json
{
  "version": "v1",
  "hooks": [
    {
      "name": "block-env-and-verify-spec-task",
      "trigger": "PreToolUse",
      "matcher": "write|edit|bash",
      "action": {
        "type": "command",
        "command": "python3 ./scripts/kiro_pre_tool_guard.py"
      }
    },
    {
      "name": "typecheck-after-ts-save",
      "trigger": "PostFileSave",
      "matcher": "\\.(ts|tsx)$",
      "action": {
        "type": "command",
        "command": "npx tsc --noEmit"
      }
    }
  ]
}
```

配套 `scripts/kiro_pre_tool_guard.py` 通过读取 `stdin` 结构化会话上下文（兼容 UTF-8 BOM、Windows 反斜杠、`../` 路径规范化与大小写不敏感匹配，仅检查路径与命令参数而不误杀正文提及或 `.env.example` 模板，遇畸形输入默认退出码 `2` 失败关闭）拦截 `.env` 密钥文件或 `tests/locked/` 锁定规格目录篡改：

```python
#!/usr/bin/env python3
"""Kiro v1 PreToolUse fail-closed guard for .env secrets, control-plane hooks, lockfiles, and tests/locked/."""
from __future__ import annotations
import argparse, json, os, posixpath, re, shlex, sys, unicodedata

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

SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")
NULL_SINKS = {"/dev/null", "nul"}
OUT_REDIR_RE = re.compile(r"^(?:\d*|&)>>?$")
INLINE_OUT_REDIR_RE = re.compile(r"^(?:\d*|&)>>?(.+)$")
WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:[/\\]")
LOCKED_SEGMENTS = {".kiro", ".git", ".claude", ".codex", ".gemini", ".agents", ".hooks", ".cursor"}
LOCKED_PAIRS = {("tests", "locked"), (".github", "workflows"), (".vscode", "mcp.json")}
LOCKED_BASENAMES = {
  ".mcp.json", ".cursorrules", "kiro_pre_tool_guard.py",
  "agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md",
  "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock",
  "bun.lockb", "uv.lock", "poetry.lock", "cargo.lock",
}
SHELL_WRAPPERS = {"sh", "bash", "dash", "zsh", "ash", "ksh", "cmd", "pwsh", "powershell"}
INLINE_CODE_RUNNERS = {"python", "python3", "py", "node", "bun", "deno", "ruby", "perl"}
FILE_WRITE_PROGS = {"cp", "mv", "install", "tee", "ln", "mklink"}
GIT_READONLY_CONFIG_FLAGS = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l"}
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*")
PATH_KEYS = ("path", "file_path", "filepath", "target_file", "target_path", "destination", "notebook_path", "paths")
CMD_KEYS = ("command", "cmd")
QUOTED_LITERAL_RE = re.compile(r"""['"]([^'"]+)['"]""")


def _fold(seg: str) -> str:
  return unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg)).casefold()


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _has_link_ancestor(p: Path) -> bool:
  abs_p = Path(os.path.abspath(str(p)))
  for cand in (abs_p, abs_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        return True
  return False


def _resolve_workspace_root(base_dir: Path) -> Path:
  cur = base_dir.resolve()
  for anc in (cur, *cur.parents):
    if (anc / ".git").exists() or (anc / "pnpm-workspace.yaml").is_file() or (anc / "turbo.json").is_file():
      return anc
  return cur


def _normalize_parts(raw: str) -> list[str]:
  cleaned = raw.strip().strip("\"'").replace("\\", "/")
  if not cleaned:
    return []
  norm = posixpath.normpath(cleaned)
  return [_fold(p) for p in norm.split("/") if p and p != "."]


def _parts_protected(parts: list[str]) -> bool:
  if not parts:
    return False
  if any(p in LOCKED_SEGMENTS for p in parts):
    return True
  if any((parts[i], parts[i + 1]) in LOCKED_PAIRS for i in range(len(parts) - 1)):
    return True
  base = parts[-1]
  if base in LOCKED_BASENAMES:
    return True
  if base == ".env" or (base.startswith(".env.") and not base.endswith(SAFE_ENV_SUFFIXES)):
    return True
  return False


def is_protected_path(raw: str, base_dir: Path | None = None, enforce_containment: bool = False) -> bool:
  cleaned = raw.strip().strip("\"'")
  if not cleaned:
    return False
  low_clean = cleaned.replace("\\", "/").lower()
  if not enforce_containment and (low_clean in NULL_SINKS or low_clean.startswith(("&", "http://", "https://"))):
    return False
  parts = _normalize_parts(raw)
  if _parts_protected(parts):
    return True
  raw_parts = [p for p in posixpath.normpath(cleaned.replace("\\", "/")).split("/") if p and p != "."]
  is_abs = Path(cleaned).is_absolute() or bool(WIN_DRIVE_RE.match(cleaned))
  if base_dir is None:
    return bool(enforce_containment and (is_abs or (".." in raw_parts)))
  try:
    if _has_link_ancestor(base_dir):
      return True
    ws_root = _resolve_workspace_root(base_dir)
    if is_abs:
      cand = Path(cleaned)
      if _has_link_ancestor(cand):
        return True
    else:
      probe = base_dir
      for seg in raw_parts:
        probe = probe.parent if seg == ".." else (probe / seg)
        if _is_link_or_junction(probe):
          target = probe.resolve()
          if not target.is_relative_to(ws_root) or _parts_protected([_fold(x) for x in target.relative_to(ws_root).parts]):
            return True
      cand = base_dir / cleaned
    resolved = cand.resolve()
    if not resolved.is_relative_to(ws_root):
      if enforce_containment or (".." in raw_parts):
        return True
      return False
    if _parts_protected([_fold(x) for x in resolved.relative_to(ws_root).parts]):
      return True
  except OSError:
    return True
  return False


def _strip_cmd_prefixes(tokens: list[str]) -> list[str]:
  idx = 0
  while idx < len(tokens):
    tok = tokens[idx]
    if ENV_ASSIGN_RE.match(tok):
      idx += 1
      continue
    base = tok.strip("\"'").rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    if base.endswith(".exe"):
      base = base[:-4]
    if base in {"env", "sudo", "command"}:
      idx += 1
      while idx < len(tokens) and (tokens[idx].startswith("-") or ENV_ASSIGN_RE.match(tokens[idx])):
        idx += 1
      continue
    break
  return tokens[idx:]


def find_blocked_command(cmd: str, base_dir: Path | None = None, depth: int = 0) -> str | None:
  if depth > 4:
    return "nested shell wrapper depth exceeded"
  try:
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    tokens = list(lex)
  except ValueError as exc:
    return f"unparseable shell syntax ({exc})"
  segments: list[list[str]] = []
  cur: list[str] = []
  for tok in tokens:
    if set(tok) <= set(";&|()"):
      if cur:
        segments.append(cur)
        cur = []
    else:
      cur.append(tok)
  if cur:
    segments.append(cur)
  for raw_seg in segments:
    seg = _strip_cmd_prefixes(raw_seg)
    if not seg:
      continue
    prog = seg[0].strip("\"'").rsplit("/", 1)[-1].rsplit("\\", 1)[-1].lower()
    if prog.endswith(".exe"):
      prog = prog[:-4]
    if prog in SHELL_WRAPPERS:
      for idx_a, arg in enumerate(seg[1:], start=1):
        low_a = arg.lower()
        if low_a == "--":
          break
        is_c_flag = (
          low_a in {"/c", "-command", "-c"}
          or (low_a.startswith("-") and not low_a.startswith("--") and "c" in low_a[1:])
        )
        if is_c_flag and idx_a + 1 < len(seg):
          inner_cmd = seg[idx_a + 1].replace("\\", "/") if prog in {"cmd", "pwsh", "powershell"} else seg[idx_a + 1]
          hit = find_blocked_command(inner_cmd, base_dir, depth + 1)
          if hit is not None:
            return hit
    if prog in INLINE_CODE_RUNNERS:
      code_blobs: list[str] = []
      for idx_a, arg in enumerate(seg[1:], start=1):
        if arg in {"-c", "-e", "--eval"} and idx_a + 1 < len(seg):
          code_blobs.append(seg[idx_a + 1])
        elif arg.startswith("--eval="):
          code_blobs.append(arg.split("=", 1)[1])
      for blob in code_blobs:
        for lit in QUOTED_LITERAL_RE.findall(blob):
          low_l = lit.strip().replace("\\", "/").lower()
          if low_l in NULL_SINKS or low_l.startswith(("http://", "https://")):
            continue
          must_c = Path(lit).is_absolute() or bool(WIN_DRIVE_RE.match(lit)) or (".." in low_l.split("/"))
          if is_protected_path(lit, base_dir, enforce_containment=must_c):
            return lit
    if prog == "git":
      g_sub: str | None = None
      g_idx = 1
      while g_idx < len(seg):
        gt = seg[g_idx]
        if gt in {"-C", "--git-dir", "--work-tree", "--namespace"}:
          g_idx += 2
          continue
        if gt == "-c" and g_idx + 1 < len(seg):
          ck = seg[g_idx + 1].split("=", 1)[0].strip().lower()
          if ck in {"core.hookspath", "core.sshcommand", "core.fsmonitor"} or ck.startswith("alias."):
            return f"git -c {ck}"
          g_idx += 2
          continue
        if gt.startswith("-"):
          g_idx += 1
          continue
        g_sub = gt.lower()
        break
      if g_sub == "config" and not any(a in GIT_READONLY_CONFIG_FLAGS for a in seg[g_idx + 1:]):
        return "mutating git config"
    if prog == "rm":
      has_r = has_f = False
      for arg in seg[1:]:
        if arg == "--":
          break
        if arg == "--recursive":
          has_r = True
        elif arg == "--force":
          has_f = True
        elif arg.startswith("-") and not arg.startswith("--"):
          fl = set(arg[1:])
          has_r = has_r or bool(fl & {"r", "R"})
          has_f = has_f or ("f" in fl)
      if has_r and has_f:
        return f"rm recursive+force: {cmd}"
    if prog in {"dd", "shutdown", "reboot", "poweroff", "mkfs"} or prog.startswith("mkfs."):
      return f"destructive binary {prog}"
    is_prose_echo = prog in {"echo", "printf"} and not any(">" in t for t in seg[1:])
    is_file_writer = prog in FILE_WRITE_PROGS
    skip_next = False
    next_is_out_redir = False
    for raw_tok in seg[1:]:
      if skip_next:
        skip_next = False
        continue
      if prog == "git" and raw_tok in {"-m", "--message"}:
        skip_next = True
        continue
      if is_prose_echo:
        continue
      if OUT_REDIR_RE.match(raw_tok):
        next_is_out_redir = True
        continue
      m_in_redir = INLINE_OUT_REDIR_RE.match(raw_tok)
      is_out_redir = next_is_out_redir or bool(m_in_redir)
      next_is_out_redir = False
      for lit in QUOTED_LITERAL_RE.findall(raw_tok):
        if is_protected_path(lit, base_dir):
          return lit
      cleaned = (m_in_redir.group(1) if m_in_redir else re.sub(r"^(?:\d*>>?|\d*<<?)", "", raw_tok)).strip("\"'").rstrip(";,)")
      cands = [cleaned] if cleaned else []
      if "=" in cleaned and not cleaned.startswith("="):
        cands.append(cleaned.split("=", 1)[1].strip("\"'"))
      for cand in cands:
        if not cand or cand.startswith("-"):
          continue
        must_contain = (is_out_redir or is_file_writer) and cand.replace("\\", "/").lower() not in NULL_SINKS and not cand.startswith("&")
        if is_protected_path(cand, base_dir, enforce_containment=must_contain):
          return cand
  return None


def _iter_input_paths(inp: dict) -> list[str]:
  found: list[str] = []
  for key in PATH_KEYS:
    val = inp.get(key)
    items = val if isinstance(val, list) else ([val] if isinstance(val, str) else [])
    found.extend(x for x in items if isinstance(x, str) and x.strip())
  for list_key in ("edits", "changes", "files"):
    arr = inp.get(list_key)
    if isinstance(arr, list):
      for entry in arr:
        if isinstance(entry, dict):
          found.extend(_iter_input_paths(entry))
        elif isinstance(entry, str) and entry.strip():
          found.append(entry)
  return found


def find_blocked_target(payload: dict, base_dir: Path | None = None) -> str | None:
  if "tool_input" in payload and payload["tool_input"] is not None and not isinstance(payload["tool_input"], dict):
    return "malformed non-object tool_input"
  inp = payload["tool_input"] if isinstance(payload.get("tool_input"), dict) else payload
  for item in _iter_input_paths(inp):
    if is_protected_path(item, base_dir, enforce_containment=True):
      return item
  for key in CMD_KEYS:
    val = inp.get(key)
    if isinstance(val, str):
      hit = find_blocked_command(val, base_dir)
      if hit is not None:
        return hit
  return None


def _run_selftest() -> int:
  cases = [
    ({"tool_input": {"command": 'bash -c "cp a .env"'}}, True),
    ({"tool_input": {"command": 'env X=1 sh -lc "cat a > .mcp.json"'}}, True),
    ({"tool_input": {"command": 'pwsh -Command "Copy-Item a .kiro/hooks/g.json"'}}, True),
    ({"tool_input": {"command": "rm -rf src"}}, True),
    ({"tool_input": {"command": 'bash -c "cp a .env'}}, True),
    ({"tool_input": {"file_path": "AGENTS.md"}}, True),
    ({"tool_input": {"file_path": "../../pnpm-lock.yaml"}}, True),
    ({"tool_input": {"file_path": "../../../outside.py"}}, True),
    ({"tool_input": "rm -rf .env"}, True),
    ({"tool_input": {"file_path": ".env.example"}}, False),
    ({"tool_input": {"command": 'git commit -m "document .env, AGENTS.md and .mcp.json"'}}, False),
  ]
  for payload, exp in cases:
    if (find_blocked_target(payload) is not None) != exp:
      sys.stderr.write(f"selftest failed on {payload}\n")
      return 1
  print(json.dumps({"selftest": "passed", "cases": len(cases)}))
  return 0


def main(argv: list[str] | None = None) -> int:
  args_list = sys.argv[1:] if argv is None else argv
  if args_list:
    ap = argparse.ArgumentParser(description="Kiro v1 PreToolUse path and shell guard.")
    ap.add_argument("--selftest", action="store_true", help="Run built-in deterministic self-tests.")
    ns = ap.parse_args(args_list)
    if ns.selftest:
      return _run_selftest()
    return 0
  try:
    raw = sys.stdin.buffer.read().decode("utf-8-sig")
    payload = _strict_json_loads(raw)
  except (UnicodeDecodeError, ValueError) as exc:
    sys.stderr.write(f"Blocked by Kiro v1 PreToolUse policy: invalid JSON input ({exc}).\n")
    return 2
  if not isinstance(payload, dict):
    sys.stderr.write("Blocked by Kiro v1 PreToolUse policy: payload must be a JSON object.\n")
    return 2
  cwd_val = payload.get("cwd")
  base_dir = Path(cwd_val) if isinstance(cwd_val, str) and cwd_val.strip() else Path.cwd()
  if _has_link_ancestor(base_dir):
    sys.stderr.write(f"Blocked by Kiro v1 PreToolUse policy: cwd traverses symlink or NTFS junction ({base_dir}).\n")
    return 2
  hit = find_blocked_target(payload, base_dir)
  if hit is not None:
    sys.stderr.write(f"Blocked by Kiro v1 PreToolUse policy: protected target '{hit}'.\n")
    return 2  # Exit code 2 enforces hard block in Kiro 1.x
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
```

- **三条隔离与回退短板**：① [本地沙箱](https://kiro.dev/docs/sandbox/)仅包裹 **shell 子进程**（内建文件工具与远程 MCP 在沙箱外，`Unavailable` 时零隔离）；② [云会话](https://kiro.dev/docs/cloud-sessions/)直克远端仓，**无 Supervised 逐改审批**；③ [Checkpoints](https://kiro.dev/docs/checkpoints/) 不追踪 bash／MCP 写入且会覆盖人工手改，CLI `rewind` 仅分叉聊天，CI 恢复须靠 Git（见[无头 CI 反例](https://github.com/nobu-13/article06-kiro-agentic-cicd/tree/0148056517d95cb4dad354e93c26e6e67ab11403)）。

**依据**：[Kiro Hooks v1 官方文档（11-15 更新）](https://kiro.dev/docs/hooks/)、[What's New in 1.0 Hooks](https://kiro.dev/docs/ide/whats-new-v1/hooks/)、[Local Sandboxing](https://kiro.dev/blog/local-sandboxing/)、[Cloud Sessions](https://kiro.dev/docs/cloud-sessions/)、[Checkpoints](https://kiro.dev/docs/checkpoints/)、[Kiro PreToolUse 守卫实测](../research/2026-12-12-kiro-pre-tool-guard-trial.md)（原核实 2026-12-12）、[多端准入实测](../research/2026-12-17-multiclient-onboarding-hooks-and-governance-oss-trial.md)、[嵌套 Shell／锁文件跨仓实测](../research/2026-12-18-agent-loop-ab-eval-hooks-and-cache-cost-oss-trial.md)与[多端越界与轨迹对账实测](../research/2026-12-18-multiclient-hook-containment-trace-cost-and-ab-eval-oss-trial.md)（本仓未装 Kiro 1.x 客户端，宿主线上调度未验证）。

## 国内工具（面向中文开发者）

**🧪 先核所在地区账号资格、续费实价与只读／沙箱契约真实性，不被首月促销价或同名模式误导；国内高性价比主力替代路线仍是「Claude Code / OpenCode 等成熟 Harness + 国产模型 Coding Plan API」（详见 [02 §4](../02-models-and-cost.md#4-国内-coding-plan)）。**

| 入口 | 动手前必核边界 | 不满足时的退路 |
|---|---|---|
| Trae、Qoder／通义灵码、Kimi Code | 国内外版本账号隔离、新老套餐实际前沿模型配额及超额降级策略（见[订阅核查](../research/2026-10-12-community-source-records.md#国内工具订阅入口与持续成本)） | 不将相同 Credits 面值跨区折算；保留已有能跑通验收的 CLI |
| CodeBuddy | 区分 CN IDE 的 Ask／Plan、插件 Craft 与 CLI `plan`——**其实测 CLI `plan` 模式并不保证系统级只读**（[契约核查](../research/2026-10-12-community-source-records.md#codebuddy入口与计划权限)） | 需严格只读调查时用受 OS 沙盒保护的只读工作树 |
| Qwen Code | 开源 Apache-2.0 多端入口，`auto skills` 与 `Agent Teams` 默认关闭需显式开启 | 详细配置与 SDK 边界回 [开源 Agent 深页](open-source-agents.md) 横评 |

## 来源

- 综合证据链与排除项：[本仓 P86 IDE 执行与接收证据记录](../research/2026-10-12-community-source-records.md#p86ide入口从功能清单到执行与接收)、[Shopify River 生产修复复盘](https://shopify.engineering/river-vulnerability-remediation)
- 各宿主一手文档：[Zed External Agents](https://zed.dev/docs/ai/external-agents) · [ACP v1 规范](https://agentclientprotocol.com/protocol/v1/session-setup) · [VS Code Agent Host](https://code.visualstudio.com/docs/agents/concepts/agent-host) & [Worktrees](https://code.visualstudio.com/docs/agents/run/worktrees) · [OpenAI × SpaceX Cursor/Grok Build 协议](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/) · [Devin Desktop Changelog](https://docs.devin.ai/desktop/changelog) · [Junie ACP](https://junie.jetbrains.com/docs/junie-cli-acp.html) · [Kiro Hooks v1](https://kiro.dev/docs/hooks/)
