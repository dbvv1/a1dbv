# 01 · Coding Agent 对比与选型

## 30 秒结论

**🟡 已有入口能完成任务就保留；只有缺少必要能力或验收反馈时才换。** 把一个正在发生的小修复交给它，从复现做到检查通过，再决定是否需要别的 Agent。新项目没有既有入口时，按下表选择 Codex／Claude Code 与执行环境。

**这张表只选入口和验收，不另设模型默认。** 保留已能验收的配置；新任务没有可靠配置时，按[模型、effort 与速度选路](../decisions/model-roles.md#第一步只改这一次任务)核当前账号与客户端，不为照抄命令换掉已有配置。

| 任务 | 入口与环境 | 交给 Agent 的完成目标 |
|---|---|---|
| 本机仓库里的日常功能、补测试、小改动 | 在项目目录用已有 **Codex CLI／Claude Code**；需要新入口时，先确认能读项目规则、改文件、运行检查 | 实现目标、跑相关检查、交回 diff 和真实结果；补一个失败路径或边界用例 |
| 困难跨模块重构、疑难 bug，或明确要求旧调用方兼容、边界覆盖 | 保留能跑原验收的本机入口；当前配置不能满足推理或验证深度时，按[任务角色](../decisions/model-roles.md#按任务分配而不是全员一起升档)换档或选更强模型 | 复现问题、查受影响调用方、保持旧契约；再做一次代表性的后续修改，检查改动是否仍局部可控 |
| 不依赖本机资源，希望关机后继续的仓库任务 | **Codex Cloud**：选择已发布环境；没有就先准备仓库、依赖和检查并核结果后发布。模型可用性取决于托管工作流与登录身份；官方不支持更改 Cloud 的默认模型，本机 CLI 的单次参数不适用于 Cloud | 在云环境实际跑同一验收，再交回可审改动；本机 VPN、浏览器登录或设备是必要条件时，留本机入口 |

**依据**：[Cloud 默认与可用性](https://learn.chatgpt.com/docs/enterprise/workspace-model-availability)、[环境边界](https://learn.chatgpt.com/docs/environments/modes)。环境分流沿用 2026-10-20 的研究判断；Cloud 可用性原核实 2026-11-03（UTC+8），未核账号权限。已有 IDE、桌面或 Claude 云端路径能完整验收，就继续用。

### 第一步：在已有入口里交付一项真实修改

**已经处于能读仓库、改文件和运行检查的会话，就直接继续；不必另启动一个 CLI。** Claude Code 接第三方后端、云端任务或 IDE 中的现成 Agent 同样先走这条。记录当前可见的客户端、模型与 effort，未显示的项记未知；不要为照抄型号而改账户或配置。

先读项目规则，确认工作树差量与写者。**已有未提交候选但写者不明时，保留原树，不切基线、覆盖文件或清缓存；先核归属与允许范围，再在独立副本验证候选，别另造同题实现。** 然后把下面这段和真实 issue／需求交给 Agent：

```text
在当前仓库完成这项需求：<原问题、预期行为和触发输入>。
保留：<已有调用方式、合法输入和其他必须兼容的行为>。
先用真实入口复现，再做最小修改并添加会失败的回归，运行项目相关检查。
交回实际 diff、原问题重放结果、检查结果与尚未完成项；发现失败继续修复。
只在本任务隔离目录处理测试数据，不改其他人的差量或扩大既有权限。
```

**按任务结果决定去留。** 自己核 diff、重放原触发路径，确认合法输入仍可用；`--version`、模型回复或“已完成”标签只说明局部步骤。缺依赖且不能安装时保留未跑项，不能归因为模型弱；页面／交互任务还需实际运行反馈。只有当前入口无法完成必要操作，才按[缺口表](#当前最高水平补齐反馈再决定换哪一层)换环境、补工具或换 harness。

**编辑器与执行 Agent 可以分开选。** 已在 Cursor 看代码、审 diff，就保留编辑器，在集成终端沿用原有 Codex／Claude Code。确需另一入口时，先让它读取同一份项目规则、跑同一验收，再比较结果与总投入。

- **Claude 面板与终端表现不同**：扩展列表中的版本即面板内置 CLI 版本；终端已有独立 CLI 时，再用 `claude --version` 核终端版本。只装扩展不会把 `claude` 加到 PATH，不能把命令不存在当成模型不可用；缺 CLI 专属功能时先核独立 CLI、实际模型与权限。
- **云端构建失败**：先核实际环境 build、配置与依赖，再重跑原验收。Cursor Cloud 10-19 当周变更：单仓库任务无环境时，新建环境读取仓库已提交的 `.cursor/environment.json`；指定 build 时用该 build 记录的配置，而非仓库当前文件或父 Agent 的更新配置。先查这一层，再决定是否换 Agent。

**依据**：[官方：Claude 的两种入口与版本](https://code.claude.com/docs/en/vs-code#vs-code-extension-vs-claude-code-cli)、[Cursor Cloud 10-19 当周环境变更](https://prod.cursor.com/docs/release-notes)；[实际配置：Sentry 共享项目规则](https://github.com/getsentry/sentry/blob/65d8ecc0bd1b4825afbde7bd05e5fd52e3511c4d/AGENTS.md)。[三工具采用讨论](https://www.reddit.com/r/cursor/comments/1wfeim1/claude_code_vs_codex_vs_cursorwhat_are_you/)同时包含偏好 IDE 交互与额度不足的使用者自报，供识别个人缺口；跨入口效果仍待真实任务验证。2026-11-03 复核。

**一个目标先在原生入口内完成。** 修复检查中发现的问题并复验，不以交回首版代替完成；多个独立目标的排队、归属和接续成为瓶颈时，再考虑外层派发。缺必要用户决定、授权或资源时暂停依赖动作，不自行放宽边界。见[Codex持续责任](codex.md#长时运行与-dots按能力缺口增加任务)及[Claude Code](claude-code.md)。

**人检查目标、兼容行为和验收覆盖，UI／手感亲自体验。** Agent 可能漏调用方、只满足现有测试，或在资源不可达时给出完成自报。必要资源／数据边界不满足就撤回该入口；更强配置未改善质量，或等待、费用与返工抵消收益，就退回原配置。质量目标明确时可预先升档，不必等一次失败（风险与撤回见 [09](../09-review-and-quality.md)、[22](../22-agent-evaluation.md)）。

## 当前最高水平：补齐反馈，再决定换哪一层

**🟡 默认沿用能完成当前质量目标的原生入口，缺哪层就先改哪层。** 对同一已有 Web 仓库的可见问题与后续改稿，近期领先实践把实际运行反馈接回 Agent，而不是靠更换界面保证质量；Google 的[生产 profile 改稿](gemini-cli.md#当前最高水平)、Anthropic 的[真实客户端验证](ide-and-others.md#当前最高水平)与 Shopify 的[行为和同状态画面对照](https://shopify.engineering/helix)提供不同团队的参照。

**三层可以组合。** IDE 可承载原 CLI，浏览工具可接现有 harness，独立环境也可运行这些组合；核心在于补齐缺失的那一层（参见 [Zed 两条路径](https://zed.dev/docs/ai/terminal-threads)与 [Nous 采用](https://github.com/NousResearch/hermes-agent/pull/81958)）：

```mermaid
flowchart TD
  Start["现有 CLI / IDE 入口能跑通原验收吗？"] -->|"能，仅缺多会话整理或审阅视图"| UI["保留原 CLI，叠加 Zed Terminal Threads 或 IDE 集成终端"]
  Start -->|"缺页面渲染、DOM 交互或性能反馈"| Browser["保留原 harness，按需接入 Playwright / Chrome DevTools MCP（见 23）"]
  Start -->|"需要关机续跑或批量异步仓库任务"| Cloud["切 Codex Cloud（codex exec --cloud）或 Claude Projects 云端线程"]
  Start -->|"必须自选模型端点、内网部署或改工具循环"| OSS["对比 OpenCode v2.4 / OpenHands v1.51 / Goose v1.62（先跑同题连续修改验收）"]
```

| 同一修改缺什么 | 当前选择 | 比较理由、验收与撤回 |
|---|---|---|
| 只缺会话整理、通知；代码与检查已可完成 | 🟡 原 CLI，必要时放进 Terminal Threads；需要逐段审查、编辑器上下文才试原生 IDE／ACP | Zed区分界面与CLI配置，用户曾因审批摩擦退回终端。Agent须实际加载原指令并走完必要审批，人核可审diff；审批／恢复失效就撤回集成，不用关闭保护换成功 |
| 缺目标页面、性能或交互反馈 | 🟡 宿主兼容时先补浏览工具与目标环境，保留原 harness | Browser Use撤下自建循环，复用Pi／Codex／OpenCode；Nous实际采用后又修复了浏览目标切换。Agent须回读实际页面，切换后不再操作旧目标；观察不到必要状态或连接切错，就暂停新连接而保留原验收 |
| 现有工具接口／循环无法表达持续质量目标，或必须自选模型 | 🧪 先扩展现有 harness，仍不足再迁 Pi／OpenCode 等；不为“可定制”本身迁移 | Browser Use的撤自建与Pi工具契约的维护链给出两面：少维护循环，但新模型仍可能不适配工具。Agent交回全部预期修改及后续改稿，人核漏改与兼容；新接口吞改动、隔离或配置不能接续，就撤回该组合 |
| 关项目窗口后继续，或离开／关闭当前主机 | 🧪 只关窗口先比较持久host；关主机才选独立远端或托管环境 | VS Code Agent Host与Cursor目标环境解决不同缺口；客户端贡献工具可能仍依赖原窗口。Agent在目标环境走同一验收，人核执行位置、批准与恢复，见[IDE迁移验收](ide-and-others.md#迁移前验四件事)；必要路径不成立就保留原环境 |

**补工具足够，就不自建循环；需要强制质量门时，再定制工作流。** [Browser Use](https://browser-use.com/posts/bitter-lesson-browser-agents)需要的是可编程观察，现成coding harness已经承担循环；[Shopify Helix](https://shopify.engineering/helix)则发现通用LLM的开箱输出难以稳定满足其迁移质量，让每个checkpoint通过行为、同状态画面与代码审查再继续，默认再由人批准。应用到本页Web修改：只缺看见页面先补工具；持续漏旧行为、架构或视觉验收时，把这些要求做成可执行门，而不是再加一段提醒。只有现有入口承载不了这些操作与接续时才换 harness；复审无新增有效发现时及时[收敛](../09-review-and-quality.md)。

- **核实际控制对象**：Nous 的 [10-02 修复](https://github.com/NousResearch/hermes-agent/pull/131623)处理了状态已换、常驻 daemon 仍驱动旧浏览器的问题；换环境后须确认新页面已接管且旧目标不再被触及。
- **综合质量与等待选浏览工具**：Browser Use 的 [10-14 同模型浏览工具比较](https://browser-use.com/posts/best-mcp-servers-to-control-a-browser)中，较低 token 成本与较短等待不在同一方案上，仍需在自身页面验收。

<a id="能力趋同之后真正的差异在哪"></a>

**迁移后用一项代表性的后续修改再验一次。** 核对实际加载的项目规则、可审补丁、兼容行为与体验结果，计入适配与维护成本后[按总投入决定去留](../decisions/tool-adoption.md#怎么决定留还是退)（历史开销定位见 [Claude 开销边界](claude-code.md#6-已知问题与社区反馈)与[历史计量](../research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)，扩展选择见[按缺口选 Skill／插件](../decisions/skills-and-plugins.md)）。

**依据**： Browser Use、Shopify Helix、Zed 文档与 Nous 维护记录； [公开证据比较](../research/2026-10-12-community-source-records.md#p54续补缺浏览反馈先补工具迁移后验实际对象)；核实 2026-10-22。

## 选型建议

| 你的任务或约束 | 起点 | 何时增加或换路 |
|---|---|---|
| 复杂、长程、跨模块修改 | 🟡 沿用可验收的 **Codex／Claude Code** 入口；困难任务按[模型与推理档位选路](../decisions/model-roles.md#按任务分配而不是全员一起升档)，保项目检查 | 当前入口无法完成必要操作，或同题比较显示质量／后续修改／总投入有明确收益时再换；见 [15](../15-task-playbooks.md)与[22](../22-agent-evaluation.md) |
| 已有 JetBrains 工程，需要 IDE 上下文 | 🧪 先核 AI Chat／ACP 能否覆盖必要操作 | 平台、认证或工具路径不兼容时再退回 CLI；CLI 能运行不保证 IDE 集成同配置可用，见 [JetBrains 边界](ide-and-others.md#jetbrainsintellij--rider--pycharm) |
| 任务可脱离本机，想减少占用与等待 | 🧪 评估 Codex 云端任务／Claude 云端入口 | 先确认依赖和验收能在该环境运行；需要本机资源时按下方[环境表](#对比矩阵终端--通用-agent)选择 |
| 等待或预算已成为瓶颈 | 🧪 在当前入口对比候选模型 | 按同一验收分别记录质量、等待、费用与主动工时，再决定是否连 Agent 一起换，见 [02](../02-models-and-cost.md) |
| 高风险改动，需要第二意见 | 🧪 增加针对明确风险的新上下文评审 | 用新增有效发现与误报核查成本决定保留；同模型与跨模型均可能共享盲点，见 [09](../09-review-and-quality.md#2-评审手段) |
| 需要自选服务商或本地模型 | 🧪 从 **OpenCode／Qwen Code／Goose** 中选能接所需协议的入口 | 先核工具调用与任务质量，再承担模型服务、适配和升级维护，见 [开源 Agent](open-source-agents.md)与[本地模型](../02-models-and-cost.md#5-本地--开源权重模型) |
| 代码或任务数据必须留在内网 | 👀 先核模型端点、联网工具与扩展的数据路径 | 只有可部署、可约束且能验收的组合才进入试用；OpenCode 的具体反例见[下文](#本地模型与数据边界) |
| 考虑 Google 编码入口 | 🧪 先核 **Gemini CLI** 认证／合同；个人入口另评估 **Antigravity CLI** | 迁移需验真实宿主、返回语义与续接，不只看配置导入；API／旧企业合同与迁移条件见 [接入选择](gemini-cli.md#1-基本情况)及[深页](gemini-cli.md) |
| 愿意自己定制 harness 并维护隔离 | 🧪 **Pi** | 默认启用 4 个工具，可扩展 MCP／codemode；按进程权限运行，隔离需另设，见 [固定来源](../research/2026-10-12-community-source-records.md#2026-10-15-选型补核默认工具不是成本或隔离边界) |
| 新项目需要持续的模型／接口适配 | ⛔ 暂缓新采用 **Aider** | 既有核查中 main 末次提交为 2026-05-22；较新模型配置不等于稳定版发布。已有稳定工作流可继续用，见 [维护边界](../research/2026-10-12-community-source-records.md#2026-10-15-aider维护节奏与模型兼容分开判断) |

### 团队要统一哪一层？

**🟡 先分清团队瓶颈，再决定是否统一执行入口。** 以下条件候选提炼自团队自报：

| 团队当前卡在哪里 | 可试的选择 | 真实取舍 |
|---|---|---|
| 许可／付款管理分散，共同学习难沉淀 | 试统一编码 Agent 执行入口，保留编辑器选择 | MarsBased 选择 Claude Code，重视统一管理与共享工作方法；CTO 同时承认 Cursor 也能做 agent-centric 工作，差别是其团队的使用摩擦 |
| 成员已有有效的不同工作流，但 PR 中实现惯例漂移 | 保留多个入口，统一工程标准与验收 | Rootly 自报 Cursor／Claude Code／Codex 并用，选择保留个人工作流；标准整合仍在进行，工具与 Skill 的后续维护仍未解决 |

**统一客户端不等于统一做法。** MarsBased 7 月文章回顾口头传授 RPI 曾出现做法差异，后来写入手册来收敛。迁移时间也有矛盾：5 月 7 日 CTO 称仍在转型中，6 月 14 日 COO 却称已独用 Claude Code 超过半年；范围与时间口径未厘清，不据此认定迁移完成。上述文章未公开可复核的量化净收益或跨入口对照结果。试用时保留现有验收，在正在发生的团队任务中比较管理、返工与维护投入；规则如何分层见[团队落地](../18-team-adoption.md)。

**依据**：作者一手复盘 [MarsBased 5 月决策](https://marsbased.com/blog/2026/05/07/the-strategy-behind-the-shift-why-marsbased-left-cursor-for-claude-code)、[6 月管理取舍](https://marsbased.com/blog/2026/06/14/how-marsbased-integrates-ai-across-development-and-operations)、[7 月做法漂移](https://marsbased.com/blog/2026/07/16/how-we-actually-use-ai-to-build-software)、[Rootly 多入口与维护](https://rootly.com/blog/what-broke-when-engineering-went-fully-agent-based)（5 月 13 日，更新 6 月 23 日）；研究：按瓶颈迁移为本页推论。2026-10-28 核。

## 对比矩阵（终端 / 通用 Agent）

下表只对照**会改变入口选择的条件**；模型名、订阅资格与插件细节见各深度页。

| 必须满足什么 | Codex | Claude Code | Gemini CLI／开源入口 |
|---|---|---|---|
| 使用本机文件、应用与设备 | 先核 CLI／桌面入口及当前连接，见 [形态与入口](codex.md#1-形态与入口) | 本机 CLI／Remote Control；Projects 的本机资源另选相应线程，见 [深页](claude-code.md) | 按本机进程、IDE 宿主或扩展实际可见资源核查 |
| 在独立环境中执行 | 云端任务可用复用环境；模型并行条件见 [模型选择](codex.md#2-模型按任务与实际用量选择) | Web／Projects 等云端入口，先确认依赖和必要工具可用 | 自行搭环境会增加运维责任，先核产品支持路径 |
| 限制文件与网络访问 | 按实际平台核沙箱与审批 | 按实际平台核沙箱与审批；auto 边界见 [06](../06-hooks-and-guardrails.md#4-auto-mode实测数据) | Gemini CLI 需[显式启用并核隔离范围](gemini-cli.md#沙箱启用与隔离范围)；其他工具逐项核查 |
| 出错后恢复改动 | 按实际入口留检查点，见 [恢复边界](codex.md#4-优势与短板) | checkpoint／`/rewind`，范围见 [深页](claude-code.md) | Gemini 的 [rewind／restore](gemini-cli.md#恢复范围)不同；OpenCode 的 [undo／redo](open-source-agents.md#opencode规划与撤回边界)依赖 Git 与快照 |
| 任务确实需要语义导航 | [LSP 边界](codex.md#lsp修复反馈与语义操作不能混为一谈)按客户端／扩展核查 | 官方插件需要服务器二进制，官方云会话不启动，见 [05](../05-skills-and-plugins.md#3-插件与市场) | 回对应深页核必要操作与版本，不仅看“支持 LSP” |

注：表中“恢复”仅覆盖本地已核范围，例如 OpenCode 文件快照不会撤销外部服务副作用（见[固定实现反例](../research/2026-10-12-community-source-records.md#opencode规划权限与文件恢复分开选择)）。

同一桌面 App 的 Work／Codex，先按是否需要开发视图选择，再核环境、记忆与 Hook 承接；上下文与自动检查按入口分别核对，见 [Codex 入口](codex.md#1-形态与入口)。

### 本地模型与数据边界

**需要内网处理时，把模型端点、联网工具和外部扩展分开约束。**

- **模型在本机不等于离线**：OpenCode 支持[本地模型](https://opencode.ai/docs/models/)与[企业内部网关](https://opencode.ai/docs/enterprise/)，但其内置 [`webfetch`](https://opencode.ai/docs/tools/#webfetch)（[固定源码 `f40dc433`](https://github.com/anomalyco/opencode/blob/f40dc433cb52eeb3ff5ec7a755f0ba0162216a51/packages/core/src/tool/plugin/webfetch.ts)）仍可按工具权限独立发起外部 HTTP 请求。
- **三层同时收敛**：用 [`enabled_providers`](https://opencode.ai/docs/config/#enabled-providers) 限定模型服务商，用[工具权限](https://opencode.ai/docs/tools/#configure)关闭未获准外联工具，并在部署层加网络出口控制；Qwen Code、Goose 等其他开源入口须各自单核离线与策略边界。

**依据**：OpenCode 官方文档与固定源码 `f40dc433`；内网数据边界；核实 2026-10-17。

### 跨客户端混用先核指令加载与插件遮蔽

- **多客户端共用指令，先验实际装载。** 不默认两端会合并 `AGENTS.md` 与 `CLAUDE.md`。Codex 同目录最多取一份，默认合计 32 KiB；写法、覆盖和加载检查统一见[指令文件决策页](../decisions/instruction-files.md)。
- **Claude Code 内跨派 Codex**：官方 [`openai/codex-plugin-cc`](https://github.com/openai/codex-plugin-cc) 提供 `/codex:review`、`/codex:adversarial-review` 与 `/codex:rescue`；迁移插件须避开在根目录与 `.codex-plugin/plugin.json` 并放旧 `plugin.json`，否则 Codex 0.162.1 静默不跑 Hook，且冷启动外部审阅循环曾因每轮重建前缀出现 2,904 次调用耗 79.4M 输入 token（[2026-11-24 复盘](https://dev.to/iliaa/porting-claude-codes-you-should-know-to-codex-and-the-hooks-that-never-ran-2m35)）。

## 照做证据：保留已有入口

**本次采用**：沿用已有云端 Agent 修复公开 [git-filter-repo #739](https://github.com/newren/git-filter-repo/issues/739)，修后真实 CLI 完成目录过滤，并保住空值、多行值与重复键的原语义。2026-11-08 的[独立云端复验与补丁](../../experiments/git-filter-repo-config/README.md)补齐缺失依赖，项目原生 `make test` 134 项全过，生产脚本语句覆盖率 100%；2026-12-12 并在原生 Windows（`Git 2.56.0` / `Python 3.13.5`）复验改前 `ValueError`（退出 `1`）与改后 CLI/API/失败路径通过，同时暴露默认 `core.symlinks=false` 下 `t9391` 因符号链接存根 `git_filter_repo.py` 报 `NameError` 的 Windows 边界；未更换客户端或模型。作者实作 2026-11-02。

**新读者照做**：另一新上下文云端读者只读本页和目标项目，沿同一路线修复 [BMAD #3143](https://github.com/bmad-code-org/BMAD-METHOD/issues/3143) 的独立故事日志混合与同名附件冲突。真实 CLI 先复现，两个文件的候选保留原 ticket 路径；非读者另用三个故事核日志隔离、引用、后续读写和失败保旧，31 项迁移测试通过。读者没有选型卡点；依赖缓存问题在当前环境解决，没有因此换 Agent。详见[可重放补丁与验收边界](../../experiments/bmad-migration-receipt/README.md#loose-story-reader)（实做与独立接收 2026-11-08）。

## 深度页

| 你下一步需要决定什么 | 页面 |
|---|---|
| Codex 的入口、模型与当前任务用法 | [codex.md](codex.md) |
| Claude Code 的任务用法、扩展与已知问题 | [claude-code.md](claude-code.md) |
| Google 入口的认证、迁移与执行边界 | [gemini-cli.md](gemini-cli.md) |
| 自选模型、定制或维护开源 harness | [open-source-agents.md](open-source-agents.md) |
| 保留 IDE 工作流或选择其他集成 | [ide-and-others.md](ide-and-others.md) |
| 嵌入产品或自动化流水线，选择程序化调用方式 | [16 自建 Agent](../16-building-agents.md) |

来源与分项核实日期见各深度页及[选型证据记录](../research/2026-10-12-community-source-records.md)；近期更新见 [13 前沿雷达](../13-frontier-radar.md)。
