# IDE、终端与 Agent 宿主怎么选

<a id="ide-类工具与其他"></a>

## 30 秒结论

**现有 CLI 质量可靠，只缺多会话管理或 diff 审阅时，先保留执行 Agent，补一个合适的交互界面。** 已有 IDE Agent 足够就不改；真的需要关机续跑、配置复用或独立执行环境才选相应宿主。品牌、协议或新 UI 不保证权限、用量、历史和工具能力迁移一致。

| 你的需要 | 候选入口 |
|---|---|
| 保留已有 CLI/TUI、补终端会话管理 | Zed Terminal Threads / 熟悉的 IDE 终端 |
| 需要编辑器内结构化 diff 与 Agent 工作状态 | Zed ACP、VS Code Agent Host、JetBrains 集成 |
| 需要已有工作区/云端 Agent 的统一管理 | Grok Build（原 Cursor）、Devin Desktop（原 Windsurf）、已有云入口 |
| 现成规格与工作区自动化 | Kiro；只在所需规格/Hook 契约确能工作时试 |
| 自选服务商、国内开发入口 | [开源 Agent](open-source-agents.md)、合法实际可用的国内产品及[计费专题](../02-models-and-cost.md#4-国内-coding-plan) |

下面核到的是官方能力和具体例外，不是统一性能排行榜。

<a id="当前最高水平"></a>

<a id="当前最高水平四层解耦与可接收的工作状态"></a>

## 1. 交互界面、会话宿主、Harness 和运行环境分开判断

[VS Code Agent Host](https://code.visualstudio.com/docs/agents/concepts/agent-host)说明专门进程承载会话，窗口是客户端；[Zed External Agents](https://zed.dev/docs/ai/external-agents)说明外部 Agent 自有模型、认证、配置和实际工具。这种结构允许同一个任务在不同界面接收，却不保证所有宿主都支持或每项工具能继续工作。

[Cursor 7-30 云环境](https://cursor.com/blog/cloud-agent-environment)和[Anthropic 9-23 Chrome 性能复盘](https://claude.dev/blog/how-we-made-claude-ai-faster/)展示真正可运行环境与实测反馈的价值；[Spotify Xirp](https://portal.spotify.com/blog/introducing-xirp)是团队多入口协调的案例。原核实2026-12-08；不是技术框架越重就越好的对照。2026-12-30新核宿主契约。

<a id="迁移前验四件事"></a>

<a id="迁移前验四件事跨宿主四项对等性实测清单"></a>

## 2. 只核此次迁移真正会用到的能力

固定小型真实任务、依赖和验收，确认相同交付及实际状态：

| 需要的能力 | 实际检查 |
|---|---|
| 在另一界面接回或关窗口继续 | 先确认实际 host、原工作目录及有效会话，再以本次任务的必要操作核接续；关闭一个窗口不等于退出应用、停止主机 |
| 现有权限不能退步 | 在授权的合成目录核实际权限、正常/应拒动作，检查工具是否由窗口、外部 Agent 或远端宿主执行 |
| 指令、Skill、插件/MCP 复用 | 实际宿主读到哪份文件、需哪种 MCP、是否转发重复；只核必要入口，脱离授权不继续 |
| 接收结果 | 打开当前工作树与实际运行物，以同一验收核初改及下次相关改动 |

不是每次都要关机、构造四套实验或加入监听器。未改变的已验证能力直接复用；实际不满足才回退。见[上下文](../decisions/context-management.md)、[长任务](../decisions/long-tasks.md)。

<a id="zed"></a>

<a id="zedv131与-acpagent-client-protocol完整接入契约"></a>
<a id="1-编辑器-ui-与外部-agent-进程解耦边界"></a>
<a id="2-configzedsettingsjson-完整-acp-接入配置"></a>

## 3. Zed：原生终端与 ACP 是两条路径

只缺终端会话管理时，用 [Terminal Threads](https://zed.dev/docs/ai/terminal-threads)运行原 CLI；需要 Agent Panel 结构化界面时，可从 [ACP Registry / External Agents](https://zed.dev/docs/ai/external-agents)选支持的入口。官方明确 Zed 的原生 Skills 不自动应用到外部 Agent；原生认证、模型与工具配置通常由该 Agent 自己负责。移除 Zed 中 registry 项并不自动卸载底层工具或注销账号。Zed 配置的账号也不自动成为 Codex/Claude 的账号；Gemini 路径存在特定的 API key 转发条件，不能推广到全部 Agent。把计费和权限按实际 Agent/模式核查，不因 ACP 支持使两者无条件等价。2026-12-30核官方文档，未运行。

<a id="vs-code1148-agent-host-github-copilot-cliv10121"></a>
<a id="1-agent-host-持久进程架构与-worktree-三大权限陷阱"></a>
<a id="2-copilot-cliv10121沙箱网络与多模型治理"></a>

## 4. VS Code：确认会话属于哪个 Host

[Agent Host 12-15 文档](https://code.visualstudio.com/docs/agents/concepts/agent-host)明确：
- Host-backed 会话在 Host 与执行环境保持运行时可不连原窗口；窗口扩展贡献的工具仍需要其窗口。
- 本机 VS Code 托管的会话需保应用运行。Standalone Host 的默认策略是在最后客户端断离后约五分钟退出；仅为断开界面就不能假定整晚运行。
- 旧 Local/extension-host 会话关闭窗口会停；官方声明 Local harness 计划于2027-02移除，存量迁移查看 [官方路径](https://code.visualstudio.com/docs/agents/concepts/agent-host#local-and-existing-extension-host-sessions)。
- Enterprise-managed 设置下，Claude/Codex harness 需 administrator 明确允许。能看见 UI 说明不代表本账号有权限。

<a id="copilot接入与治理边界"></a>

[当前 worktree 文档](https://code.visualstudio.com/docs/agents/run/worktrees)的工作区隔离不改变审批责任。旧文以某稳定版报告的 Allow all 默认为全球永久契约，实际需要在当前所选 harness 查权限配置和工具，不能因创建新 worktree 就默认安全。2026-12-30核官方契约。Copilot CLI、IDE 的安装、版本、沙箱与组织路由使用各自官方入口；旧精确版本/配置详见固定历史版，不作为当前完整部署配方。

<a id="cursor"></a>

<a id="grok-build原-cursor2026-11-30-更名"></a>

## 5. Grok Build（原 Cursor）：品牌变化不是新配置迁移

[2026-11-30 官方公告](https://forum.cursor.com/t/cursor-is-now-grok-build/179623)明确原 Cursor app 延续为 Grok Build 桌面，TUI 是配套终端产品。官方 [12-01 项目配置说明](https://forum.cursor.com/t/grok-build-cursor-folder/179689)确认仍读 `.cursor/`；不要机械搬动或删除旧目录。另 [实际安装路径反馈](https://forum.cursor.com/t/grok-build-3-33-38-install-directory-and-config-paths-still-shared-with-cursor-blocking-cleanup-and-causing-confusion/180404)中维护方说明保留旧路径以避免丢数据或登录状态；这不是所有 OS 的路径清单，更不授予删除配置。Cloud 环境仍核本次实际构建及镜像，复用指定旧 build 不等于自动读取本次仓库的最新配置（[10-19 环境记录](https://prod.cursor.com/docs/release-notes)，历史核实2026-11-03）。实际模型、账户权益及环境通过已授权的客户端确认。2026-12-30复核更名和配置。

<a id="devin-desktop合并原-windsurfv31514"></a>

## 6. Devin Desktop（原 Windsurf）：不因改名换工作流

[Cognition 6-02 官方公告](https://devin.ai/blog/windsurf-is-now-devin-desktop)确认 Windsurf 改名为 Devin Desktop，统一本机和云 Agent 管理；[当前产品](https://devin.ai/desktop)说明存量更新保留套餐、扩展和设置，JetBrains 的 Windsurf 插件仍另有入口。是否能迁移、当地资源是否可访问与当前账户实际有关。以前在独立 Windsurf、CLI 或 IDE 的有效验收不要因名字变化丢弃。新能力按 [当前发行说明](https://docs.devin.ai/desktop/changelog)与系统实际可见入口核查。2026-12-30核官方产品。

<a id="jetbrainsintellij--rider--pycharm"></a>

<a id="jetbrainsintellij--rider--pycharm-air--junie--acp"></a>
<a id="以-acp-协议启动-junie-cli-并验证当前版本与-ide-桥接状态"></a>

## 7. JetBrains：API、上下文、权限是集成自己的能力

[AI Assistant 2026.3 Codex 文档](https://www.jetbrains.com/help/ai-assistant/codex-agent.html)说明 JetBrains BYOK 当前要求直接由 OpenAI 发出的 API key，第三方兼容端点不是同一支持路径；当前活跃文件/选区能自动附带，但不会自动附其他打开的文件；明确不遵循 `.aiignore`。 [Claude Agent](https://www.jetbrains.com/help/ai-assistant/claude-agent.html)同样明确不遵循 `.aiignore`，且 AI Assistant 内的 Claude Agent 与独立 Claude Code 插件非同一个入口。需要真正不读取的文件，要用实际任务权限和宿主隔离实现；忽略文件不作秘密保护。外部 Junie/ACP 和 AI Chat 是不同消费路径，查看 [官方 ACP](https://www.jetbrains.com/help/ai-assistant/acp.html)及 [Junie ACP](https://junie.jetbrains.com/docs/junie-cli-acp.html)后再验使用中的编译/诊断或 WSL 支持；旧版本修复不自动适用于所有 Agent。Codex 官方契约2026-12-30核，未运行 IDE。

<a id="aws-kiro1x-spec-driven-hooks-与沙箱边界"></a>

## 8. Kiro：只在需要规格或事件 Hook 时添加相应机制

[Kiro Hooks 官方当前说明](https://kiro.dev/docs/hooks/)列出 IDE/CLI/Web 能力与移动端差异；IDE 1.0 / CLI V3 使用 `.kiro/hooks/*.json`，CLI V3 也支持全局 `~/.kiro/hooks/`，两处共同触发。迁移旧版不要照抄旧事件/schema；先从当前所用入口查实际事件与命令/提示职责。对于必要检查，验证实际失败能命中并由指定边界处理，不用“事件配置存在”证明能阻断；需要真实授权的操作仍按宿主契约。规格只在持续约束跨步骤工作时保留，见[计划与测试答案](../decisions/planning-and-tests.md)。当前官方文档2026-12-30核。

<a id="国内工具面向中文开发者"></a>

## 9. 国内工具

Trae、Qoder/通义灵码、Kimi Code、CodeBuddy、Qwen Code等具体入口的账号资格、计费规则、数据路径与工具按实际使用服务核；不要以促销、同名额度或模型营销宣传推断长期成本。旧 [CodeBuddy 计划权限反例](../research/2026-10-12-community-source-records.md#codebuddy入口与计划权限)表明 CLI Plan 并不天然意味着系统级只读。若确需国内模型网关，从实际支持的合法入口试单任务，再按总投入与验收决定。[02 国内 Coding Plan](../02-models-and-cost.md#4-国内-coding-plan)负责价表，当前本页不重复型号、充值方案或替代供应商推荐。旧订阅核查原核实日期见[研究记录](../research/2026-10-12-community-source-records.md#国内工具订阅入口与持续成本)。

<a id="来源"></a>

## 来源与历史

以上新核仅官方当前公开契约，不表示已安装、已登录或同题试用；历史资料原核实日期均保留。旧版本具体 CLI、配置、表格与出处见[固定历史版](https://github.com/dbvv1/a1dbv/blob/9ecac6ecd7f001879e886213d2d3d841dfbb281f/docs/01-agents/ide-and-others.md)，原 P86 [证据记录](../research/2026-10-12-community-source-records.md#p86ide入口从功能清单到执行与接收)仍用于产品采用条件。当前真实入口以实际宿主为准。
