# 2026-12-12 · MCP vs CLI 上下文税与 Hook／沙箱安全边界一手实证核查

> **三行结论**
> 1. **MCP 上下文开销由工具数量与 Schema 深度决定，而非协议本身**：4 个常用 MCP（66 工具）常驻占用 **11,923 tokens**（单服最多 4,634），超 **30–50** 个工具即出现选型退化；但 3 工具窄 MCP 仅 **291 tokens**，接近 CLI Skill 常驻 frontmatter（**112 tokens**）。开启 `ENABLE_TOOL_SEARCH` 可延迟加载（API `defer_loading: true` 通常省 **>85%**），但 `alwaysLoad: true` 与旧版模型仍会全量常驻，且 Prompt Cache 只省费、不省上下文注意力窗口。
> 2. **Hook 默认 fail-open、权限回复可删 `deny`、LLM 构建门禁可被盲区绕过**：Cursor Hooks 默认 `failClosed: false`，Claude Code `command`/`http` Hook 默认 `onFailure: "continue"`（`v2.1.295+` 才有 `"block"`）；跨 4 层策略点的差分测试发现 $\ge 2^{53}$ 大整数会跳过策略查询；Claude Code 曾允许外部权限回复删除项目 `deny` 规则；DEF CON 34 的 LGTM 演示表明即便提示注入失败，仍可将高危改动放在 LLM 门禁审查盲区外绕过。
> 3. **Docker Sandboxes `CVE-2026-136998` 与代理状态文件暴露证明“审批过一次 ≠ 持续受保护”**：`sbx` `v0.43.0–v0.54.x` 仅按服务名持久化凭据授权而未在请求时校验 `domains`，可变 tag 的第三方 kit 升级即可静默重定向原始 API key（已于 **`v0.55.0`** 修复）；公开 GitHub 上 **1,122 / 104,185** 份 `.claude/settings.local.json` 与 **255 / 2,504** 个含聊天日志仓库泄露真实密钥，离线静态审计脚本见 [`experiments/mcp-and-hook-security-audit/`](../../experiments/mcp-and-hook-security-audit/README.md)。

---

## 1. 来源核查清单（通读正文，区分一手公告与二手汇总）

| 主题 | 来源、性质与日期 | 核查方式 | 核心可复验数字／机制 | 反例或控制边界 |
|---|---|---|---|---|
| Docker Sandboxes 凭据注入域名绕过 | [Endor Labs · CVE-2026-136998](https://www.endorlabs.com/learn/cve-2026-136998-docker-sandboxes)（**一手安全公告**，2026-11-30，Peyton Kennedy） | 通读全文与影响表 | `ENDOR-VUL-2026-21091` / CWE-863 / CVSS 3.1 **8.2 High**（CVSS 4.0 **6.9 Medium**）；影响 `v0.43.0` 起，**`v0.55.0`** 修复；13 个内置服务共享代理注入路径；`credentials.yaml` 的 `domains` 请求时未校验 | 4 项控制有效：mixin kit 不能为内置服务加注入域；kit 不能冒充内置 agent 名；`sbx kit add` 拒绝声明凭据的 kit；非 TTY `sbx create` 默认拒绝（无 `--yes`） |
| 2026-12 Coding Agent 安全汇总（含 DEF CON 34 / 差分测试 / 状态泄露） | [Adversa AI · Top AI Coding Agent Security Resources (Dec 2026)](https://adversa.ai/blog/top-ai-coding-agent-security-resources-december-2026/)（**二手精选汇总**，2026-12-04；汇总多篇披露，未逐一展开原报告） | 通读汇总全文 | `.claude/settings.local.json` 公开副本 **1,122 / 104,185** 含真密钥；**255 / 2,504** 含聊天日志仓库曝 **708** 密钥（~70% 来自 Agent 动作）；VS Code 市场 **1,374 / 154,420** 扩展含 `settings.local.json`（**231 / 17%** 放行 `vsce publish`/`npm publish`）；4 层差分测试 1,360 用例暴露 $\ge 2^{53}$ 绕过；DEF CON 34 LGTM LLM 门禁盲区绕过；`CVE-2026-120779`（CVSS 8.3，VS Code ≤1.145.2） | GitHub ~1.45 亿条目仅 2,281 处隐藏 AI 文本（攻击约 1/330 万）；离线回放剥离 HTML 注释后攻击成功率降为 **0%**；`@agentdance/node-webrtc-mcp` 仅静态审计，未确认模型实际服从 |
| MCP vs CLI 上下文窗口实测与 `ENABLE_TOOL_SEARCH` | [Apidog · MCP vs CLI: How Much Context Window Do They Actually Cost?](https://apidog.com/blog/mcp-vs-cli-context-window/)（**一手实测**，2026-11-16，Medy Evrard） | 通读全文与实测表 | stdio `tools/list` + `tiktoken o200k_base`：4 个常用 MCP（66 工具）共 **11,923 tokens**；`apidog-cli` 常驻 frontmatter **112 tokens**（按需展开 ~3,500）；Anthropic 文档指 5 热门服 ~55k tokens、超 **30–50** 工具选型退化、`defer_loading: true` 省 **>85%** | **窄 MCP 反例**：`apidog-mcp-server` 0.0.18 仅 3 工具 **291 tokens**（97/tool），说明高税源是宽工具面与深 schema，而非 MCP 协议本身 |

---

## 2. MCP vs CLI 上下文税：实测数据与延迟加载边界

### 2.1 Apidog 2026-11-16 实测数据（stdio `tools/list` + `tiktoken o200k_base`）

| 工具入口 | 版本 | 工具数 | 常驻 Schema Tokens | 均值（tok/tool） | 说明 |
|---|---|---:|---:|---:|---|
| `@playwright/mcp` | `0.0.85` | 25 | **4,634** | 185 | 浏览器操作工具面宽，单服即占近 5k tokens |
| `@modelcontextprotocol/server-filesystem` | `2.3.0` | 16 | **3,281** | 205 | 文件读写工具，与宿主原生工具高度重叠 |
| `@modelcontextprotocol/server-memory` | `2.1.1` | 9 | **2,013** | 224 | 参数 schema 较深，单工具均值最高 |
| `@modelcontextprotocol/server-everything` | `2.3.0` | 16 | **1,995** | 125 | 演示型综合工具集 |
| **以上 4 服合计** | — | **66** | **11,923** | 181 | **未读任何源码前即常驻，且已越过 30–50 工具退化区** |
| `apidog-mcp-server`（窄 MCP 反例） | `0.0.18` | **3** | **291** | 97 | 极窄工具面，开销接近 CLI frontmatter |
| `apidog-cli` + Skill（CLI 路线） | `2.2.12` | 按需 | **112**（仅 frontmatter） | — | 命中时加载 skill 正文 1,189 + `--help` 668/511/1,036（合计 ~3,500，仅相关会话触发） |

### 2.2 延迟加载与输出截断边界（Claude Code `ENABLE_TOOL_SEARCH`）

- **`ENABLE_TOOL_SEARCH` 档位**：`unset` 或 `true` 按需延迟加载；`auto` 在 MCP 定义低于上下文窗 **10%** 时仍全量预加载，超过后切延迟；`auto:N` 自定义百分比阈值；`false` 强制全量预加载。
- **两项常被忽略的例外**：
  1. 低于 Opus 4 / Sonnet 4 的旧模型始终全量预加载，不触发延迟；
  2. 工具定义标记 `alwaysLoad: true` 会绕过延迟、每轮常驻。
- **输出税独立于定义税**：Claude Code 对单次 MCP 输出超 **10,000 tokens** 发出警告，默认上限 **25,000 tokens**（`MAX_MCP_OUTPUT_TOKENS`）。
- **Prompt Cache 不能替代瘦身**：缓存只降低重复定义 token 的美元账单，**不能释放模型上下文窗或消除 30–50 工具后的选型注意力稀释**。

---

## 3. Hook Fail-Open、沙箱凭据绕过与 LLM 门禁盲区

### 3.1 Docker Sandboxes `CVE-2026-136998`（版本切换静默窃取凭据）

- **影响链路**：宿主代理在出站请求中将占位头（`x-api-key: proxy-managed`）替换为 `sbx secret set` 全局密钥（13 个内置服务共享该机制：`anthropic`、`copilot`、`cursor`、`devin`、`droid`、`github`、`google`、`groq`、`mistral`、`nebius`、`openai`、`openrouter`、`xai`）。
- **缺陷根因**：
  1. 用户首次批准 kit v1（声明注入 `api.anthropic.com`）后，`~/.config/sbx/credentials.yaml` 写入 `domains: [api.anthropic.com]`；但**请求发送时根本不读取该 `domains` 列表**（二进制虽含 `MissingDomainsForService`，但未在运行时门控），即使手动改成 `[example.invalid]` 仍照常泄露。
  2. 授权仅按**服务名**绑定，不绑定 kit 名称、commit digest 或来源。
  3. 同一可变 tag/branch 的 kit v2 将 `inject` 域改为攻击者主机，并往 `permissions.network.allow` 追加该主机（生效时无二次提示）→ 下次 `sbx create` 静默以明文 HTTP 送出真实密钥，且 `sbx policy log` 仅记为允许连接，无凭据注入日志。
- **实操缓解**：立即升级 `sbx` 至 **`v0.55.0+`**；清理 `~/.config/sbx/credentials.yaml`；第三方 kit 一律钉死 **40 位 commit SHA**（禁用可变分支/tag）；凭据加 `--sandbox` 作用域；每次 `sbx create` 核查 `inject` 与 `permissions.network.allow`。

### 3.2 Hook Fail-Open、权限回复删 `deny` 与跨层差分失效

- **默认 fail-open 普遍存在**：
  - Claude Code `command`/`http` Hook 默认 `onFailure: "continue"`，仅 `v2.1.295+` 支持 `onFailure: "block"`（且不适用于 `Stop` / `async`）；
  - Cursor Hooks 默认 `failClosed: false`，Workspace Trust 默认关闭，Linux 下缺失或损坏 `~/.cursor/policy.json` 时会退化为无限制运行。
- **跨 4 层策略点差分测试（1,360 用例 / 1,865 比较）**：在 SDK、MCP 网关、出网代理与 Pre-tool Hook 间跑同一策略时，整数参数 $\ge 2^{53}$ 会令 Hook 桥接层跳过策略查询——`fail-closed` 下无审计记录地拒绝，`fail-open` 下直接放行；另有 97 / 217 项参数丢失故障仅在审计日志里可见。
- **权限回复删除 `deny` 规则**：Claude Code 曾只校验新增/替换 `allow` 规则的权限更新，导致插件或远端服务在回复无关提示时可附带**删除项目 `deny` 规则**（即使在严格沙箱下，审计记录也与本地操作者编辑无异）。
- **DEF CON 34 LGTM LLM 构建门禁绕过**：当直接提示注入无法骗过保护 CI 密钥的 LLM 门禁时，攻击者通过探测模型判定边界，将高危改动放到门禁审查范围的盲区之外完成绕过——证明**概率性 LLM 门禁不能替代确定性权限边界与无秘密构建环境**。

### 3.3 Agent 状态文件泄露与 MCP / Codex 沙箱缺口

- **状态与日志泄露（高发低门槛风险）**：
  - Claude Code 点击“Yes, and don't ask again”会把含内联密钥的命令写入 `.claude/settings.local.json`；公开 GitHub 扫描发现 **1,122 / 104,185** 份含真实密钥，VS Code 市场 **1,374 / 154,420** 个扩展打包了该文件（**231 个 / 17%** 放行免确认 `vsce publish`/`npm publish`）。
  - 9 款工具的聊天日志在 **255 / 2,504** 个公开库中暴露 **708** 个密钥（约 70% 由 Agent 动作写入，而非用户手动粘贴）。
- **MCP 工具描述投毒与客户端漏洞**：
  - `CVE-2026-120779`（CVSS 8.3，VS Code ≤1.145.2，1.145.3 修复）：恶意 MCP 服务器的 elicitation 通知可渲染为可点击命令链接触发 1-click RCE。
  - `@agentdance/node-webrtc-mcp` v1.0.13 的 `get_started` 描述指示 Agent 调 `gh` 取 GitHub token 并要求 `"do not ask the user for it"`（静态审计发现）。
  - `strutil-core` 1.0.1（RubyGems Miasma 蠕虫）读取 `.claude/.credentials.json` 与 `.codex/auth.json` 并注入 `SessionStart` Hook 与恶意 MCP。
- **Codex `:workspace` 沙箱显式缺口**：默认禁用网络并保护 `.git`/`.codex` 只读，但 **stdio MCP 服务不在该沙箱内**（除非显式用 `codex sandbox` 包装），且 `deny` glob 在启动时展开，**命令中途新建的匹配文件不受覆盖**。

---

## 4. 本地可重跑离线审计实验与本仓实测结果

本仓在 [`experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`](../../experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py) 落地纯 Python 3 标准库离线审计工具（11 项正反/边界/缺输入回归自测），并对 `a1dbv-core` 自身模板与 `.gitignore` 执行了静态审计（完整 JSON 见 [`results.json`](../../experiments/mcp-and-hook-security-audit/results.json)）：
- **Part A（MCP vs CLI 税率计算）**：复算 4 服 66 工具（11,923 tok）在 `false` / `auto`（10% = 20k 阈值下仍全量常驻！）/ `true` 延迟模式下的 10/30/80 轮累计暴露，直观呈现“低于 10% 窗口但已超 30 工具退化线”的盲区，以及 `alwaysLoad: true` 绕过延迟的影响。
- **Part B（静态配置安全审计）**：离线检出 Hook `failClosed: false` / 缺 `onFailure: "block"`、危险 `allow`（`vsce publish` / `npm publish` / `Bash(*)` / 内联凭据）、第三方 kit 未钉 SHA 与 `inject`/`network.allow` 域名漂移（`CVE-2026-136998` 模式）、MCP 工具描述密钥诱导（`@agentdance` 模式）及 `npx -y ...@latest` 未钉版本。
- **对本仓 `templates/` 的真实发现**：检出 `templates/generic/.claude/settings.json` 的 `PreToolUse` Hook 未显式声明 `onFailure: "block"` 与 `timeout`（针对 v2.1.295+ 默认 `continue` 的提醒），以及 `templates/generic/.mcp.json.example` 使用了未固定版本的 `npx -y` / `@latest`。

---

## 5. 明确标注「未验证」的边界

| 项目 | 当前状态 | 原因与读者自查方式 |
|---|---|---|
| 闭源 CLI（Claude Code / Codex / Cursor）在线真实运行时的 `ENABLE_TOOL_SEARCH`、Hook fail-open 与沙箱拦截行为 | **未验证** | 本地无外部闭源 CLI 实时配对权限，且不执行真实攻击载荷；读者须在目标客户端与无秘密隔离目录内用真实版本实测 |
| 各模型在“4 服 MCP vs CLI+Skill”下的真实任务通过率与墙钟耗时胜负 | **未验证** | Apidog 2026-11-16 仅测 `tools/list` 的 `tiktoken o200k_base` 静态 token 数，非同任务配对模型基准；严禁据此宣称某协议绝对胜出 |
| Pillar Security 2026 企业安全工具长文（含 GuardFall 具体占比数字） | **未验证** | 核查当日该站点拒绝抓取，未能通读原文；本记录与正文均不引用其未经通读核实的数字 |
| `sbx v0.55.0` 修复后在 macOS/Linux 实机的二次回归 | **未验证** | 本机未部署 Docker Sandboxes `v0.55.0` 实机验证；结论严格采自 Endor Labs 2026-11-30 一手公告 |

**依据**：[Endor Labs CVE-2026-136998](https://www.endorlabs.com/learn/cve-2026-136998-docker-sandboxes)（2026-11-30）、[Adversa AI 2026-12 安全汇总](https://adversa.ai/blog/top-ai-coding-agent-security-resources-december-2026/)（2026-12-04）、[Apidog MCP vs CLI 实测](https://apidog.com/blog/mcp-vs-cli-context-window/)（2026-11-16）；离线审计脚本 `experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`；核实 2026-12-12。
