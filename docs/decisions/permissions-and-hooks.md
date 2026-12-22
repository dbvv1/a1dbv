# 权限、沙箱与 Hooks 怎么配

**🟡 日常开发采用「工作区内自主编辑和测试，越界动作另审」；沙箱限制能碰什么，权限决定何时确认，Hook 只补及时反馈。** 先用工具原生能力和项目已有检查，遇到具体缺口再加一条规则，通常比一开始装满安全插件更好维护。 工作区可写也包含删除：先用可恢复的工作副本，不可替代的数据留在可写根之外。

## 第一步：先核现有权限，再划任务范围

**先查看客户端版本、当前权限模式、沙箱边界与审批来源，已有配置能完成任务就沿用。** 分清是 Agent 在聊天里追问、原生工具审批，还是组织／平台审核；下文配置是可自行管理的本机起点，不用来覆盖既有 permission profile 或托管规则。

| 可以连续完成的工作 | 需要单独确定的范围 |
|---|---|
| 已授权项目中的编辑、编译、测试、可恢复的工作区改动 | 写到哪些目录、使用哪些依赖源 |
| 研究、读取公开文档、安装任务需要的可信依赖 | 允许联系哪些服务、发送什么数据 |
| 提交或推送到明确获准的仓库和分支 | 生产发布、凭据与账号改动、不可恢复删除及其他尚未授权的动作 |

**常规工作一次说清范围即可，不必逐条追问。** 已有授权与平台确认分别处理：平台或组织要求确认的步骤仍走它的入口；被拒绝时只停该动作，报告具体目标、原因、已完成部分与恢复条件。结果不确定先查状态，避免把重试变成重复提交或重复发布。

**装依赖失败先读原始错误，别直接扩大权限。** 例如 pnpm 的 `ERR_PNPM_NO_MATURE_MATCHING_VERSION` 是发布冷却期约束：核包管理器版本与有效配置，选满足现有策略的版本或等待；确需例外按项目约定批准，并审查配置与锁文件差量。保留既有年龄和锁文件校验，不用删除锁文件或全局关门禁来掩盖原因。

**pnpm 12.15.0 要区分显式策略与内建默认。** 显式设置 `minimumReleaseAge` 时 strict 默认开启，内建 1440 分钟则默认非 strict；有效 `minimumReleaseAgeStrict:false` 下的新解析可能回退到新版本，并将例外写进 `minimumReleaseAgeExclude`。已有锁文件也可重新受策略检查，fresh install 成功后仍核项目的 frozen CI；这套版本契约不能直接套给其他包管理器。

**依据**：[固定默认值实现](https://github.com/pnpm/pnpm/blob/91774e72a04d52ce61db06339696a433d383c764/pnpm/crates/config/src/registry_options.rs#L194-L223)、[例外处理](https://github.com/pnpm/pnpm/blob/91774e72a04d52ce61db06339696a433d383c764/pnpm/crates/package-manager/src/minimum_release_age.rs)、[锁文件策略](https://pnpm.io/settings/dependency-resolution#trustlockfile)、[Sanity 的实际 Agent 约定](https://github.com/sanity-io/sanity/blob/a19012b7e77ee33888c3b5072e8486dc5997f367/AGENTS.md#L1286)、[用户报告及历史修复 #14409](https://github.com/pnpm/pnpm/issues/14409)（2026-10-27 核）。

## Codex：先用工作区写入，按需申请越界

**可信仓库的起点是 `workspace-write` + `on-request`。** 先核当前 profile、启动参数与 `approvals_reviewer`；需要配置且未使用 permission profiles 时，再将下例合并到个人 `~/.codex/config.toml`。工作区内允许的命令可直接运行，越界申请仍有审核入口。

```toml
approval_policy = "on-request"
sandbox_mode = "workspace-write"

[sandbox_workspace_write]
network_access = false
```

这是官方常用组合的显式写法；也可单次用 `codex --sandbox workspace-write --ask-for-approval on-request`。需要联网装依赖时，为所需动作申请访问，或在环境准备阶段先安装。读代码而不改文件时将沙箱改为 `read-only`。

**有秘密拒读或域名白名单需求，再选 Beta permission profiles。** 普通配置中它不与旧式沙箱组合；已加载的 `sandbox_mode`、`--sandbox` 或所选 config profile 中的 `sandbox_mode` 会使配置转用旧机制。托管 `allowed_permission_profiles` 是例外，排查前先核托管要求。

要允许联网并按域名过滤，需同时有 profile 的 `network.enabled = true` 与已启用的代理：本地看 `features.network_proxy`，托管环境看管理员配置的 `[experimental_network]`。仅填 domains 不过滤直连，只开代理也不自动放通网络。配置与平台范围见官方 [Permissions](https://learn.chatgpt.com/docs/permissions)。

**想减少越界审批，先看当前审核者与 Auto-review 是否适用。** `approvals_reviewer = "auto_review"` 把适用的请求交给独立审核者，仍保留沙箱边界；它要求 `on-request` 或会产生相应请求的 granular 审批策略。`approval_policy = "never"` 没有请求可审，超出边界的动作可能失败。托管要求优先于本地设置；日常开发不用 Full Access 来修复反复询问。

**离线配置校验与 Windows 信任路径**：改完 `config.toml` 后跑 `codex --strict-config app-server --print-startup-config`（或 `app-server` `config/read`）校验顶层与 `[mcp_servers]` 未知键；该命令不拦未展开 `${VAR}` 且启动期不解析 `.codex/agents/*.toml`，角色必填键与凭据须配合 `config/read` 或 [18 · 团队门禁](../18-team-adoption.md) 检查（见[项目 MCP 实测](../research/2026-12-17-codex-project-mcp-and-toml-governance-parity-trial.md)、[子 Agent 角色实测](../research/2026-12-17-cross-host-subagent-role-schema-and-smuggling-parity-trial.md)）。
原生 Windows 的 `[projects."..."]` 信任键须用双反斜线（如 `D:\\work\\repo`，正斜线静默失配）；`codex exec --trust` 即使加 `--ephemeral` 也会写回全局 `$CODEX_HOME/config.toml` 且不覆盖 `untrusted` 目录，一次性 CI 检查应指定独立临时 `CODEX_HOME`（见[`--trust` 边界实测](../research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)）。

**依据**： [Codex 审批与安全](https://learn.chatgpt.com/docs/agent-approvals-security)（原核实 2026-10-26）、[Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)（核实 2026-10-28）； 2026-10-26 用 Codex CLI 0.163.0 的 `--help` 核对上述启动参数（2026-11-03 补核 profiles 托管例外与网络前提）；2026-12-13 在原生 Windows `codex-cli 0.172.0` 隔离 `CODEX_HOME` 实测上述 TOML 片段与 `--strict-config`／信任路径边界，见[运行时实测记录](../research/2026-12-13-codex-templates-and-decisions-runtime-trial.md)。

## Claude Code：编辑自动通过，命令留在沙箱

**可信项目可从 `acceptEdits` 加沙箱 auto-allow 开始。** 先用 `/status` 看加载来源、`claude doctor` 看被拒绝的配置，再到 `/sandbox` 的 Config 页核有效设置；`/status` 只列来源，不逐键显示生效值。确需补配置时，才将下例合并到 `~/.claude/settings.json`；团队强制边界由管理员放到 managed settings。**下例用于 macOS、Linux 或 WSL2；原生 Windows 先进入受支持环境，否则 `failIfUnavailable: true` 会让客户端启动退出。**

```json
{
  "permissions": {
    "defaultMode": "acceptEdits"
  },
  "sandbox": {
    "enabled": true,
    "autoAllowBashIfSandboxed": true,
    "allowUnsandboxedCommands": false,
    "failIfUnavailable": true
  }
}
```

**注意 `v2.1.340`（2026-12-08）对 `acceptEdits` 与 `auto` 的两项收紧**：
- **`acceptEdits` 下 `mv` 改为每次询问**：旧版曾连带放行工作目录内的 `mv`，自 `v2.1.340` 起 `acceptEdits` 对每次 `mv` 默认弹窗确认；无头（`-p`）、后台与定时任务若在此模式下需要移动或重命名文件，必须在 `permissions.allow` 中显式加上 `"Bash(mv *)"`（写受保护路径或 `rm`／`rmdir` 关键路径删除同样继续询问）。
- **`auto` 模式下浏览器／模拟器 MCP 动作优先服从安全分类器**：即便权限规则已对 Playwright 等 MCP 工具写了 `allow`，被安全分类器标记的高危点击动作在 `v2.1.340+` 仍会被阻断。

上例在缺必需沙箱依赖时退出，并禁止 unsandboxed retry。**先检查已有 `excludedCommands` 及其设置层**：有效条目可让命令直接在沙箱外运行，新增上面四项不会清空它们；沙箱为 admin-required 时，仓库设置里的排除项会被忽略，不能据此推断用户或托管层也没有排除项。

**验 Agent 的沙箱，别用自己手输的命令替代。** 用当前会话的 `/sandbox` 查看有效配置，再让 Claude 通过它的 Bash 工具执行无害检查。从 v2.1.260 起，手输的 `!` shell-mode 命令通常不在这道边界内；严格后台会话和启用子进程环境清理的 Linux 会话例外。依据：[Claude Code 严格沙箱](https://code.claude.com/docs/en/sandboxing#turn-off-the-retry-with-strict-sandbox-mode)（2026-11-21 核）。

- **需要访问新服务**：按实际用途批准目标域名。要锁定列表，在用户级、托管配置或 `--settings` 设 `sandbox.network.strictAllowlist`（v2.1.219+）；项目／本地设置中的该键无效。文件工具与 WebFetch 另受工具权限约束。
- **环境里有秘密**：默认命令可读取多数宿主文件，也继承环境变量；同时限制文件工具读取与命令子进程的凭证。`sandbox.credentials` 的 deny 条目合并，其他设置层不能撤销已有 deny；默认没有内建凭证拒绝清单。需要把 Hook、MCP 一并限制时，改用整个 Agent 的容器／虚拟机边界。

**依据**： [权限模式](https://code.claude.com/docs/en/permission-modes)、[沙箱与凭证](https://code.claude.com/docs/en/sandboxing)、[设置来源](https://code.claude.com/docs/en/settings)； [Anthropic 仓库 settings](https://github.com/anthropics/claude-code/tree/main/examples/settings)（仓库注明为社区维护示例）（2026-11-03 复核）。

**常规命令仍反复询问，才补与本项目匹配的窄规则。** Anthropic 的 Python Agent SDK 实际允许 `Bash(python -m pytest tests/)` 等具体测试／检查命令，可借其粒度，不照抄为 `Bash(python *)`。测试仍会执行仓库代码；匹配的 `allow` 也会批准 unsandboxed retry，因此保留上面的严格沙箱并核 `excludedCommands`。用户级 `allowUnsandboxedCommands:false` 压过项目级 `true` 需 Claude Code v2.1.285+。

**把团队共享规则与个人审批偏好分开。** Pydantic AI 先从共享 `allow` 移除 `git push`、`gh pr create` 等动作，后来又撤回共享 `ask`；维护者倾向让用户在未提交的 `settings.local.json` 管个人选择。必须人工确认的动作，要核最终有效的具体 `ask`／托管规则；sandbox auto-allow 下裸 `Bash`／`Bash(*)` 的 `ask` 通常被跳过，而 `Bash(git push *)` 这类具体规则仍询问。已获准的日常提交推送沿用原授权，不因借用了他人的配置重新逐条询问。

**依据**：[实际配置] [Anthropic SDK 精确命令](https://github.com/anthropics/claude-agent-sdk-python/blob/2d485201617258867dd0f74b9e7307056f5938fe/.claude/settings.json)；[真实取舍] [Pydantic 收窄 allow #3860](https://github.com/pydantic/pydantic-ai/pull/3860)、[撤回 ask #4396 与维护者说明](https://github.com/pydantic/pydantic-ai/pull/4396#issuecomment-3939631046)；[官方匹配与版本条件](https://code.claude.com/docs/en/sandboxing#auto-allow-mode)。核实 2026-10-28，未在本仓客户端试用。

<a id="claude-settings-diagnostics"></a>
### 配置不生效：分开查错误、作用域与实际会话

**先查被拒的键和实际读取的设置源，保留原本需要的权限模式与作用范围。** 在出现问题的可信项目目录运行 `claude --version`、`claude doctor`，查看具体文件和设置诊断，再按下表继续。`doctor` 会读当前目录的配置而不弹工作区信任确认，不用它盲查陌生配置。

| 卡在哪里 | 下一步与成功判据 |
|---|---|
| 配置写进去了，却似乎被忽略 | 读 `doctor` 的 `Invalid settings` 等正文，按原意修正键名、枚举或类型；原意不明先确认，不为过诊断换成更宽的模式或 allow 规则。**退出 0 和 stderr 为空不是配置验收**。2.1.321（Linux）与 2.1.281（Windows）实测均复现：`permissions.defaultMode` 写成 `defualt` 或数字时 `doctor` 退出 0，但同文件合法的 `autoMode` 标记也被静默丢弃；JSON 尾逗号等语法错同样退出 0，仅在 `Invalid settings` 下报 `Expected object, but received undefined`（UTF-8 BOM 在 2.1.281 中容忍） |
| 没有设置诊断，规则仍没出现 | 核官方键名与允许的设置层。2.1.321 与 2.1.281 对 `defaultMod`、`hard_denyy` 这两种拼写均无设置诊断；编辑器 JSON Schema 可补查，但它可能滞后，不能单独裁决新键是否受支持 |
| 想确认或自定义 classifier 规则 | 运行 `claude auto-mode config`，对照输出的 `environment`、`allow`、`soft_deny`、`hard_deny`。它只显示 auto 分类器规则，不是全部 `permissions` 或沙箱的有效值；项目 `.claude/settings.json` 与 `.claude/settings.local.json` 中的 `autoMode` 不参与此配置，支持的是用户、managed 和 `--settings` 层。**重要：`autoMode` 下的 `allow`、`soft_deny`、`environment` 属于按段替换而非追加**——2.1.281 实测只写 1 条自定义 `soft_deny` 会直接把内置 70 条默认拦截规则清空为 1 条（`environment` 21→1、`allow` 17→1）；自定义前先用 `claude auto-mode defaults` 导出完整基线再追加合并（用户层与 `--settings` 并存时会合并两份自定义数组，但仍覆盖内置默认）。回退默认用 `claude auto-mode reset`（非交互终端／脚本须加 `--yes`，否则退出 1 `Aborted.`），它只移除 `autoMode` 段落并保留同文件 `permissions` 等兄弟键 |
| 诊断通过，实际操作仍不符合预期 | 回到发生问题的客户端与会话：用 `/status` 核加载源、原生权限界面核规则，再核原动作的批准／拒绝和产物。CLI 读取成功不能替桌面会话验收，分类器配置 JSON 也不证明审查服务可用；auto 通路故障按 [06](../06-hooks-and-guardrails.md#auto-review-unavailable)处理 |

诊断可能初始化本地配置状态与备份；本次没有改动输入 settings 文件，但不应把它描述成绝不写盘。

**依据**：[设置加载](https://code.claude.com/docs/en/settings#confirm-what-loaded)、[分类器来源](https://code.claude.com/docs/en/auto-mode-config#where-the-classifier-reads-configuration)与[输出范围](https://code.claude.com/docs/en/auto-mode-config#inspect-the-defaults-and-your-effective-config)；[SchemaStore](https://github.com/SchemaStore/schemastore/blob/bf7c6745505ccace5568dc0d7f4ae29647e9b41a/src/schemas/json/claude-code-settings.json)；[#94232](https://github.com/anthropics/claude-code/issues/94232)、[#102422](https://github.com/anthropics/claude-code/issues/102422)；Linux `2.1.321`（2026-11-11）与 Windows `2.1.281` 实测（2026-12-13，见[记录](../research/2026-12-13-claude-automode-and-doctor-runtime-trial.md)）。

## Copilot CLI：共享配置不能代替成员的批准

**团队或工作坊可共享命令说明，但不能把 Claude 的 `permissions.allow`／`ask`／`deny` 数组搬进 Copilot 的仓库设置。** 当前 `.github/copilot/settings.json` 不支持这些键，`settings.local.json` 也使用同一 schema；能读取部分 `.claude/settings.json`，不代表继承其中的权限规则。

**把项目测试、lint 等具体命令和用途入库，让成员按自己的原生权限入口审阅采用。** `~/.copilot/permissions-config.json` 是按本机绝对项目位置保存的批准记录，不支持 deny、ask 或仓库共享策略，不宜复制给全队；同一用户配置下，linked worktrees 按主仓位置共享批准，不是独立权限边界。需要统一强制规则时，由管理员配置 managed permissions，不能拿仓库文件或 `--allow-all` 补缺。

**依据**：[真实工作坊需求 #5297](https://github.com/github/copilot-cli/issues/5297)（仍开放）；[官方仓库设置](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference#repository-settings-githubcopilotsettingsjson)、[个人批准记录](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference#permissions-configjson)、[托管权限](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference#managed-permission-rules)。核实 2026-10-31。

## Hooks：先补一种反复出现的漏项

**✅ 已有测试、格式化和 CI 能覆盖，就继续用原入口；🧪 只有编辑期反馈确实有用时才加窄 Hook。**

| 你要解决的问题 | 选择与直接入口 |
|---|---|
| 编辑后立即获得格式化／lint 反馈 | `PostToolUse` 调用项目已有入口；先试一项，观察是否减少返工 |
| 经常误改生成文件 | 参考本仓 [Claude 配置](../../templates/generic/.claude/settings.json)、[规则清单](../../templates/generic/.claude/protected-paths.txt)与[路径 Hook](../../templates/generic/.claude/hooks/protect-paths.sh)，只复制需要的部分；规则已覆盖 monorepo（`*/dist/*`、`*/node_modules/*`、`*/.env*`、`*pnpm-lock.yaml`）、Python（`.venv/*`、`*/.venv/*`、`__pycache__/*`、`*/__pycache__/*`）及子模块 `*/.git`；Windows NTFS 下脚本已启用 `nocasematch` 并剥离 `\\?\C:\...` 与 `\\.\C:\...` 扩展长路径前缀防静默绕过；它仍只覆盖编辑工具，不覆盖 Bash 写入或符号链接 |
| 执行前必须阻止某一动作 | 优先原生权限；必要的同步 `PreToolUse` Hook 分别验正常输入、拒绝、缺脚本与超时；Claude 需故障阻止时核 `onFailure: "block"` 的版本要求 |
| 完成前总忘记测试 | 先把真实验证入口写进项目约定；确有漏检再试 `Stop`，不要每轮重跑整套检查 |

**Claude Code：只拒绝当前工具调用，用 `PreToolUse` 的 `hookSpecificOutput.permissionDecision: "deny"`，并将同一对象内的 `hookEventName` 设为 `PreToolUse`；顶层 `continue: false` 会停止本轮处理。** 本仓路径 Hook 已采用前者。自定义 Hook 拦下一次编辑后整轮停住时，先核这两个字段；接收时既看目标调用被拒，也看独立的后续任务能否继续。

**Codex 当前 `PreToolUse` 不支持 `continue: false` 或 `permissionDecision: "ask"`（返回它们仅报 Hook 失败并继续执行）：拦截统一用带 `hookEventName: "PreToolUse"` 的 `deny` 形状，强制审批走原生权限，`PostToolUse` 仅作事后反馈。**
`codex-cli 0.178.0` 的 `.codex/hooks.json` 另有三道门槛：① 禁带 UTF-8 BOM 或 Claude `"type": "http"`（否则解析为空 `hooks: []` 且 `--strict-config` 不报错），不支持 `${CLAUDE_PROJECT_DIR}`、`"if"` 与 `"onFailure"`；② `--trust` 仅解锁发现，须在 `/hooks` 审批 `trusted_hash` 才会执行（全新无头 CI 不自动跑）；③ `git worktree add` 关联工作树会回退读主检出 `.codex/hooks.json`（[#27133](https://github.com/openai/codex/issues/27133)，见[双仓实测](../research/2026-12-17-codex-hooks-trust-worktree-and-control-plane-parity-trial.md)）。

**依据**：[Claude 输出契约](https://code.claude.com/docs/en/hooks#json-output)、[Claude PreToolUse 决策](https://code.claude.com/docs/en/hooks#pretooluse-decision-control)、[Codex PreToolUse 契约](https://learn.chatgpt.com/docs/hooks#pretooluse)（核实 2026-10-28）；[真实撤换 agent-flow #10](https://github.com/josix/agent-flow/pull/10)与[固定修改](https://github.com/josix/agent-flow/commit/7f8b23ee0a1b2c248a4ab91ae1fd5dc27d9715c6)（原核实 2026-10-27）。维护者因整轮停顿改成单次拒绝，并移除执行后的重复路径拦截；未复跑客户端。

<a id="codex-plugin-hook-trust"></a>

**Codex 插件更新或重建缓存后，先确认关键 Hook 仍实际运行。** 普通配置 Hook 的定义哈希不替你核对引用脚本；0.171.0 中需人工信任的插件 Hook 还会校验已安装的插件内容。一个 macOS 用户报告：插件版本与脚本没变，但重建 Git 缓存后 Hook 报 `Failed`，没有执行。遇到这种情况，用 `/hooks` 核来源，再用无副作用的样例触发同一事件，查预期产物；确认前不把该 Hook 算作通过，保留独立的项目检查或原生权限，不跳过信任审查。

**依据**：[官方插件 Hook 文档](https://learn.chatgpt.com/docs/hooks#plugin-bundled-hooks)、0.171.0 [信任判定](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/hooks/src/engine/plugin_trust.rs#L28-L60)与[内容指纹](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/hooks/src/engine/plugin_fingerprint.rs#L32-L70)、[用户原报 #63133](https://github.com/openai/codex/issues/63133)。核实 2026-11-22，缓存案例未独立复跑。

**PostHog 把确定性检查留给仓库工具，Claude Hook 只做环境引导。** 它的实际 `AGENTS.md` 按 linters＋CI → lint-staged／husky → Skills → 指令的顺序选择自动化，因延迟和脆弱性不添加逐工具 Hook。下面摘取其 `SessionStart` 中的一项：

```json
{
  "hooks": {
    "SessionStart": [{
      "hooks": [{
        "type": "command",
        "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/setup-flox.sh",
        "timeout": 60
      }]
    }]
  }
}
```

这个脚本把已有 Flox 环境写入后续 Bash 的环境文件；缺少 Flox、`CLAUDE_ENV_FILE` 或运行在 Claude Web 时跳过。**会话反复缺运行环境时，才借这个形状接本项目已有的环境脚本；检查命令已经能跑就保持原配置。** 在项目 `.claude/settings.json` 合并已有 `hooks` 并替换脚本路径，保留权限与安全 Hook；新开该项目会话后，运行原先缺环境的命令验收。这里展示上游的环境准备，不要求安装 Flox。

环境脚本需把后续 Bash 所需的 `export` 语句追加到 `$CLAUDE_ENV_FILE`；只在 Hook 子进程里激活环境，退出后不会传给后续命令。

**依据**： PostHog 固定 [AGENTS 优先次序 L282–293](https://github.com/PostHog/posthog/blob/d141be2ccf9b2c49251570db47022e0230204064/AGENTS.md#L282-L293)、[SessionStart 配置 L3–21](https://github.com/PostHog/posthog/blob/d141be2ccf9b2c49251570db47022e0230204064/.claude/settings.json#L3-L21)、[环境脚本 L1–16、L51–66](https://github.com/PostHog/posthog/blob/d141be2ccf9b2c49251570db47022e0230204064/.claude/hooks/setup-flox.sh#L1-L66)（2026-10-27 核）。

本仓路径 Hook 已有[合成输入回归](../19-experiments.md#10-e6路径-hook-的确定性回归)（原核实 2026-10-11，非真实客户端验收）、[跨模块模板接入实测](../research/2026-12-12-hooks-template-cross-module-trial.md)、[Monorepo 与 Windows NTFS 大小写两仓实测](../research/2026-12-13-hooks-monorepo-and-ntfs-case-oss-trial.md)与[Windows `\\?\` 扩展路径前缀三仓实测](../research/2026-12-13-hooks-windows-verbatim-and-python-oss-trial.md)；覆盖、失败语义与 Claude → Codex 迁移差异见 [06](../06-hooks-and-guardrails.md)，不能只改目录便搬到 Codex。官方 [`onFailure: "block"`](https://code.claude.com/docs/en/hooks) 需 v2.1.295+，不适用于 Stop 或后台 Hook，核实 2026-10-26。

## 何时换一种做法

- **陌生仓库、无人值守任务、带真实数据的 CI**：先选不含无关秘密、受限挂载与网络的独立环境；审过配置来源后再运行代码。上面的本机起点适合可信工作副本。
- **原生 Windows 上用 Claude Code**：改用 WSL2 或合适的隔离环境；该 Bash 沙箱不支持原生 Windows。Codex 则按自己的 Windows 后端配置。
- **仍然频繁询问**：回到第一步核审批来源与具体失败原因。中文社区已有开启“帮我审批”仍频繁停顿的反馈，不能仅凭开关名判断原因。
- **想边做边理解代码**：保留人工审查关键修改，探索阶段再试自动审批。HN 使用者报告探索时逐条批准很烦、切到自动后更顺，但仍选择手审编辑；这是工作方式取舍，不应为了减少提示把所有阶段一并放开。
- **考虑审批插件**：Dippy 的用途是自动批准其判为安全的命令，方向是减少询问；CC-Monitor 作者则明确当前主要是拦截和告警。两者都不能替代环境隔离，现阶段不作为本页默认安装项。

**依据**： [V2EX 审批反馈与回复](https://v2ex.com/t/1249304)、[Dippy 作者说明](https://github.com/ldayton/Dippy)、[CC-Monitor 作者说明](https://v2ex.com/t/1241604)；核实 2026-10-26；完整边界与案例见 [10 安全](../10-security.md)。

**独立使用反馈**：[HN 用户为何手审](https://news.ycombinator.com/item?id=49241276)与[探索阶段改用自动审批的反馈](https://news.ycombinator.com/item?id=49243370)；首次试用自报，核实 2026-10-28。
