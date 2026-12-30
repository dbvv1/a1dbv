# 开源 Coding Agent

## 30 秒结论

**已有 Codex、Claude Code 或其他入口能够达到目标时保留；确需自主模型路由、运行器集成或工作流定制，再试开源 Agent。** 开源、可自托管、支持本地模型、实际数据留在本机是四个不同的条件。下面是有明确能力差异的候选，不是本仓已完成同题排名。

| 缺口 | 选择一个候选 | 动手前核 |
|---|---|---|
| 自选模型或自有网关 | [OpenCode](#opencode) · [Qwen Code](#mini-qwen) | 账号/端点、实际每次模型与工具调用、本地控制边界 |
| 需要可接多个 Agent 的工作空间、托管执行或 SDK | [OpenHands Agent Canvas / Software Agent SDK](#openhands) | 目标后端、真实运行环境、旧 CLI 维护状态、恢复/接收 |
| IDE 交互逐项审阅或已有 Cline 资产 | [Cline](#cline-goose) | IDE、CLI、SDK、ACP 的权限和工具是否实际一致 |
| 反复执行的可复用作业 | [Goose Recipe](#cline-goose) | 已有脚本够不够、检查是否真触发、失败重试是否可恢复 |
| 自建薄运行器、研究模型与工具反馈 | [Pi 或 mini-swe-agent](#mini-qwen) | 自己承担运行隔离、版本适配、恢复/消费验证 |
| 旧 Roo Code 或 Aider 用户 | [维护与迁移](#legacy-agents) | 当前受支持入口、旧资产与真实消费者，不能仅按品牌或 star 决定 |

<a id="当前最高水平轻量循环--环境隔离与宿主界面解耦"></a>
<a id="迁移验收工具调用返回-success-不等于预期修改全部落盘"></a>

<a id="1-2026-12-主流开源-coding-agent-全景横评"></a>

## 迁移先验真实消费者，而非看工具成功回执

Pi 曾记录一次多处替换仅首处落盘、整体仍返回成功（[社区 #6278](https://github.com/earendil-works/pi/issues/6278)）；另 [#7250](https://github.com/earendil-works/pi/issues/7250) 自定义供应商兼容问题未按原请求解决。迁移前后用同一真实任务及一次基于结果的修改验实际 diff 和原验收；不因 PR/issue 关闭认定当前发布包可用。原核实2026-10-12～12-08，详见[维护链](../research/2026-10-12-community-source-records.md#p54后续从迁移理由到可核结果)。各产品当前官方契约在下方独立核实，未安装、未重跑模型；不以列出的功能当净收益。

<a id="opencode"></a>
<a id="opencode规划与撤回边界"></a>

<a id="2-opencodev246rust-原生-tui多供应商路由与内网锁死配方"></a>
<a id="21-opencode-native-架构与-v246-超大媒体载荷自愈机理"></a>
<a id="22-多供应商分流与内网零外泄-opencodejson-完整配方"></a>

## 1. OpenCode：模型可替换，策略还需要明确作用域

OpenCode V2 官方安装入口为 [@opencode/cli](https://opencode.ai/docs/)，项目配置可用 `opencode.jsonc`。迁自 V1，要先核实际版本、配置迁移与当前生效字段，避免照搬旧示例。官方 [Config](https://opencode.ai/docs/config) 与 [Providers](https://opencode.ai/docs/providers/)区分可见模型、运行配置及认证；第三方服务选择以实际账号资格、端点与提供方条款为准。

**旧页的“内网零外泄完整配方”撤回。** V2 当前 [Policies](https://opencode.ai/docs/policies)明确：同一动作匹配多条规则时最后一条胜出，未匹配默认允许；旧示例先放行特定网关再拒绝全部，按这一语义会拒全部，并非成功的网关白名单。当前文档以顶层 `policies` 与 `provider.use` 表达策略，兼容旧 `experimental.policies` 和 V1 配置不等于推荐旧格式。普通模型列表设置不能禁止用户添加供应商、MCP 或插件；组织约束需[受管理配置](https://opencode.ai/docs/enterprise)，网络出口由实际环境独立管理。只核供应商策略不足以隔离 shell、外部 MCP 等联网入口。

- 模型跑在本机并不等于所有工具离线；[旧固定 webfetch 实现](https://github.com/anomalyco/opencode/blob/f40dc433cb52eeb3ff5ec7a755f0ba0162216a51/packages/core/src/tool/plugin/webfetch.ts)可独立请求网络。配置本地端点后核实际工具与其他数据路径。
- Plan 模式不是 OS 只读，undo/redo 的文件快照不撤销外部业务动作；[固定证据](../research/2026-10-12-community-source-records.md#opencode规划权限与文件恢复分开选择)（原核实2026-10-17）。
- 需要真正策略约束时，先在授权的合成仓库分别核正常入口与应被拒的入口；验证自己的配置/环境，不靠模型自报或工具目录中某字段存在。

官方当日契约核实2026-12-30。不提供未经运行验证的完整生产配置。接口适配问题见[模型角色和第三方排障](../decisions/model-roles.md)。

<a id="openhands"></a>

<a id="3-openhandsv1510docker-安全基线回环攻击防御与-cve-自动修复工厂"></a>
<a id="31-本地回环绑定铁律从-ghsa-rp7h-crm7-h5qj-到-dns-rebinding--cswsh-防御"></a>
<a id="32-openhands-teamstrivy--grype-容器-cve-自动修复-pr-工厂"></a>
<a id="先提取存在上游修复版本的高危-cve-清单非空时驱动无头容器修补并强制复扫归零"></a>

## 2. OpenHands：现在选 Agent Canvas，而不是新装旧 CLI

[OpenHands 官方当前产品地图](https://docs.openhands.dev/overview/introduction)把 Agent Canvas（本地/连接后端工作区）、Cloud、Enterprise 和 Software Agent SDK 分开。Canvas 可以接 ACP 外部 Agent；默认本地后端和远程服务器是不同执行位置，不能把本地会话当独立云任务。SDK 或 Agent Server 是给产品嵌入运行器的路径，不必为了日常聊天自行写 SDK。

**维护状态实质变化：官方明确旧 OpenHands CLI 不再主动维护，旧 `openhands serve` 本地 GUI 已 deprecated，维护中的本地入口为 Agent Canvas。** 原有 v1.51 记录不可当当前独立 CLI 安装指南。当前版本能力参考[Agent Canvas 1.55.0 发布说明](https://docs.openhands.dev/openhands/usage/agent-canvas/release-notes/v1.55.0)。公开各组件许可分别核，不把主仓许可自动套给整套 Enterprise。Cloud、Enterprise 与本地运行的账号及后端状态也分别核。

原报告 [OpenHands Teams 批量修复](https://www.openhands.dev/blog/automating-cve-remediation-with-openhands)是实际企业场景参考，不等于本机安装容器就得到该流程；只在确需此类自动化时核版本、任务授权、真实运行边界和发布接收。旧容器配置、隔离警告与版本事故见固定原版 §3；不再复制暴露服务、凭据或整仓写入的未经实测命令。官方契约2026-12-30核；未安装或运行。

<a id="cline-goose"></a>

<a id="4-clinev4128与-goosev1620宿主审批鸿沟与-aaif-标准-recipe"></a>
<a id="41-cline-v4128切勿将-ide-审批心智套用到无头-cli"></a>
<a id="将默认自动批准工具的-cline-cli-关进非-root只读根文件系统的临时容器内执行"></a>
<a id="42-goose-v1620linux-基金会-aaif带自验证闭环的-recipe-yaml"></a>

## 3. Cline 与 Goose：分别解决宿主审阅和重复作业

**Cline** 的 [IDE 指引](https://docs.cline.bot/usage/ide)、[Auto Approve](https://docs.cline.bot/features/auto-approve)说明逐类批准；CLI/SDK 亦有自己的策略与有效设置，[工具文档](https://docs.cline.bot/tools-reference/all-cline-tools)。不能把 IDE 的逐项审阅默认外推到 CLI、ACP 或 SDK。旧 [固定 Cline 宿主审批核查](../research/2026-10-12-community-source-records.md#cline审批按宿主与有效设置判断)记录普通 CLI 默认行为与覆盖路径；真实使用前先核当前版本和实际审批，不复制带账号凭据和真实工作树的容器执行示例。许可按具体客户端核。当前官方契约2026-12-30核。

**Goose Recipes** 可将工作说明、参数、扩展和输出/检查作为版本化配方。只有同类工作确实重复且普通脚本或已有任务入口不足时才试。当前 [Recipe Reference](https://goose-docs.ai/docs/guides/recipes/recipe-reference/)说明 `retry.checks` 是检查数组，`on_failure` 在 `retry` 对象上；前版示例把 `on_failure` 放进单条 check 中不符合文档，且所写恢复动作一旦执行会覆盖测试目录，不能作为通用重试。先核真实检查和当前状态，把失败留给当前持有者诊断；重复执行外部写入前须确认副作用。[配方的重试参考](https://goose-docs.ai/docs/guides/recipes/session-recipes/)说明重试会重新开始 Agent 活动，而不保证业务状态回滚。当前配方契约2026-12-30核。没有实际同题节省人工或总费用证据，不称“首选”。

<a id="mini-qwen"></a>

<a id="5-mini-swe-agent-与-qwen-code百行纯-bash-击败重框架的工程启示"></a>
<a id="51-为什么-100-行纯-bash-循环能打赢万行抽象框架"></a>
<a id="52-qwen-code0261--sdk-ts-v0148国内栈与长会话热控制"></a>

## 4. Pi、mini-swe-agent 和 Qwen Code：看怎样用，不按代码行数排名

- [Pi](https://pi.dev)提供可扩展薄循环。旧版本的默认工具数量有限，不能据此推总 token、质量与隔离更优；真实编辑消费者见上面的两次修改与已知失败。
- [mini-swe-agent](https://github.com/swe-agent/mini-swe-agent)是便于做研究对照的薄工具循环；模型、环境、工具、任务与验收共同决定结果，不能把某个模型在 SWE-bench Verified 上的成绩归因于代码只有百行。需要评估工具/流程时做[同题对照](../research/frontier/models-and-evals.md#process-package-comparison)，现有开源 Agent 足够就不用维护自建循环。
- [Qwen Code](https://github.com/QwenLM/qwen-code)有终端与各宿主/SDK 入口。选择国内模型服务时核真实供应商的账号、合规访问、实际模型及工具支持。[QwenCloud 官方客户端指引](https://docs.qwencloud.com/developer-guides/clients-and-developer-tools/qwen-code)区分 Token Plan 和按用量 API key，不能把终端登录或同一模型标签等同于同计费、同权限。实验开关不能凭内置能力名判已启用，[旧实际核查](../research/2026-10-12-community-source-records.md#qwen-code内置不等于默认启用)原核实2026-10-12～12-08；当前不保留默认开启未实测实验功能的配置。

<a id="legacy-agents"></a>

<a id="6-roo-code-v3540-归档下架后的安全清退与迁移指南"></a>
<a id="三步安全清退与平滑接替操作手册"></a>
<a id="盘点是否仍残留停更的-roo-code-扩展命中即卸载"></a>
<a id="共同注意事项"></a>
<a id="来源"></a>

## 5. Roo Code 已归档，Aider 的维护要核发布

[Roo Code 仓库](https://github.com/RooCodeInc/Roo-Code)和[官方 sunset](https://github.com/RooCodeInc/Roo-Code-Docs/blob/main/docs/sunset.md)确认2026-05-15归档；官方推荐的候选包括 Cline，项目 README 也提及社区 ZooCode。新项目不采用已停更的 Roo Code，存量用户应核实际版本、数据和配置，计划转到仍维护且符合授权的入口；先保留有用规则并经真实任务验证新的消费者，不自动卸载/删除已有配置。没有独立验证三方的兼容、遥测或安全程度，不将社区 fork 宣称官方替代或零成本迁移。

Aider 的 [旧维护核查](../research/2026-10-12-community-source-records.md#2026-10-15-aider维护节奏与模型兼容分开判断)记录稳定发布节奏和模型适配风险。新项目确需最新接口时仍暂缓没有足够维护证据的版本；用现有可靠版本的用户不必只因新榜单迁移。检查 [官方 releases](https://github.com/Aider-AI/aider/releases/)和实际版本，而非 issue 数量。当前未重跑新模型适配。

## 来源与历史入口

当前变化依据各节官方页面（2026-12-30核），实际任务与固定源码原核实日期随证据保存。[2026-12-08 旧文固定版](https://github.com/dbvv1/a1dbv/blob/9ecac6ecd7f001879e886213d2d3d841dfbb281f/docs/01-agents/open-source-agents.md)保留旧的版本表、部署/配方/迁移命令、维护记录及出处；其未验证的生产配置与强比较不再作为当前操作指导。如何验收新入口参考[工具采用答案](../decisions/tool-adoption.md)。
