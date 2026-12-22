# 04 · MCP（Model Context Protocol）

> 能力接入与授权边界的完整源码核查见[能力接入与授权研究](research/2026-10-13-context-tool-choice.md#p55能力接入纠偏与授权边界)。

## 1. 先决定是否需要新增连接

**✅ 先选所需动作与权限，再选接入方式：已有文件、CLI 或有效的 typed 工具能完成任务，就沿用。** 可隔离且已授权的开放执行用 shell；只允许固定业务动作时用窄接口；确有当前数据／应用状态缺口，或有依据预期改善质量与总投入时，再试新增。⛔ 不为“强模型只需 Bash”删工具，也不把 MCP 当沙箱。

插件打包同一 MCP 时不重复接入；带 Skills、Hook 或 LSP 时按[组件与权限](https://code.claude.com/docs/en/plugins-reference#mcpservers)评审；任务选择见第 3 节。

起步：先看文件／CLI／有效 typed 工具是否够用；要接入 MCP 时先在 `/mcp` 查已有连接，接入与撤回见 §5。MCP／CLI 四层选择见 §2。

`2026-07-28` 仍是当前最新正式规范（官方下一版定于 `2027-03-30`），新接入或升级 SDK（TS `1.32+` / Python `2.3+`）时重点关注四项底层机制变更：
- **无状态 Streamable HTTP 与显式句柄**：移除 `GET` 长流端点与传输层协议会话，跨调用状态改由工具显式签发业务句柄并由模型回传；HTTP 请求携带 [`Mcp-Method`／`Mcp-Name`](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http) 头（`SEP-2243`）供网关／限流器免解析 JSON 路由，但服务端仍须校验请求体一致性。
- **多轮往返请求 MRTR（`SEP-2322`）**：取代原本依赖长连接反向推送的 `elicitation/create`、`sampling/createMessage` 与 `roots/list`；服务端在缺参或需确认时直接返回 `resultType: "input_required"`，客户端附带 `inputResponses` 重试原调用。
- **元数据缓存契约（`SEP-2549`）**：`tools/list`、`prompts/list`、`resources/list` 与 `resources/read` 支持携带 `ttlMs` 与 `cacheScope`，减少大工具集每轮重拉 schema 的延迟。
- **OAuth 混用防护（`SEP-2468` / RFC 9207）**：[HTTP 授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)要求授权服务器返回 `iss` 且客户端在兑现授权码前强制校验；推荐 CIMD 并兼容 DCR，stdio 仍从隔离环境变量取窄凭证，见[固定规范](research/2026-10-10-audit.md#s5--mcp-2026-07-28-规范)与 [GA 发布说明](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md)。

**依据**： [Claude 插件清单](https://code.claude.com/docs/en/plugins-reference#mcpservers)、[固定规范](research/2026-10-10-audit.md#s5--mcp-2026-07-28-规范)、[传输规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)、[授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)； 插件组件评审、认证与注入头边界； 动作与接入选择；核实 2026-10-21。

## 当前最高水平：先比较能力面，再决定接口

**按任务和权威状态选接口，不统一换成一种协议。** OpenAI／Jeremy Lewi 的 [8-25 Runme 复盘](https://developers.openai.com/blog/automating-repetitive-work-at-openai-with-codex)接已有 notebook；Ramp 的 [10-20 Laminar 系列](https://builders.ramp.com/post/building-laminar)把工具发现与凭证／动作控制分开。本仓只在补缺口或改善质量与总投入时借用，不复制整套平台；起步按 §2 四层判断，接入先在 `/mcp` 查已有连接，撤回见 §5。

Microsoft／CMU 的 [9-10 企业任务研究](https://arxiv.org/html/2609.11999v1)支持在获准的开放任务中保留 shell；[9-17 消融](https://arxiv.org/html/2609.20804v1)显示删工具的结果随模型和任务反转。默认保留有效原生能力，按状态、权限与组合需求补接口。

**依据**： [8-25 Runme 复盘](https://developers.openai.com/blog/automating-repetitive-work-at-openai-with-codex)、[10-20 Laminar 系列](https://builders.ramp.com/post/building-laminar)； [9-10 企业任务研究](https://arxiv.org/html/2609.11999v1)、[9-17 coding harness 消融](https://arxiv.org/html/2609.20804v1)；核实 2026-10-21。

## 2. MCP vs CLI：按任务与调用路径选择

**按任务和调用路径选 MCP 或 shell，两者不互斥。** MCP 既承载 typed 工具，也承载代码执行；先按下图分流，再在 `/mcp` 查已有连接并按 §5 接入、验收与撤回：

```mermaid
flowchart TD
  Need["Agent 需要外部数据或动作"] -->|"本机已有 gh / psql / pytest 等 CLI 且可沙箱隔离"| Shell["直接走受控 Shell / CLI（零额外进程与 schema 负担）"]
  Need -->|"业务仅允许窄动作，或需跨客户端复用凭证与权限边界"| Typed["接入窄工具面 MCP（校验只读 scope 与目录白名单）"]
  Need -->|"应用活状态在已打开的前端页面或 Notebook 内"| Web["优先复用页面测试 / WebMCP / DevTools MCP（不先造后端）"]
  Need -->|"几十个工具连续拼装导致上下文膨胀"| PTC["代码侧过滤投影或按需工具搜索（先保完整报告与退出码）"]
```

| 要决定的层 | 当前默认与新增条件 |
|---|---|
| 动作表达 | 已授权、可隔离的开放执行用现有 shell；业务只准固定操作时用 typed 目录，组合调用过碎才试受目录限制的代码编排（PTC） |
| 工具发现 | 小工具集与常用工具直供；大量低频 schema 有上下文负担时再按需发现 |
| 接入位置 | 复用数据／应用当前状态所在层的受控入口，再核 MCP、CLI 或浏览器接口兼容性；不为换协议新建后端 |
| 授权与执行 | 在调用端限制身份、资源、动作及凭证；隐藏工具、schema 校验和提示词都不等于撤销权限，见 [10](10-security.md) |

Ramp 的 [Tools](https://builders.ramp.com/post/building-laminar/tools) 从预装工具 schema 改为按需搜索，常用工具直供；[Connectors](https://builders.ramp.com/post/building-laminar/connectors) 另管凭证、权限和上游变化。

代码侧过滤也能减少输入，[Anthropic 的 MCP 代码执行方案](https://www.anthropic.com/engineering/code-execution-with-mcp)是例子。参数 schema 只校验形状，CLI 同样须核参数、结构化输出和退出码；都不要把秘密拼入命令或返回值。

**核 CI 时先保契约字段，再裁仓库元数据。** 本仓已在真实发布上用[三来源 JSON 投影](../experiments/ci-result-projection/README.md)：保留精确 SHA、状态及说明、数量和分页缺口，把一份 4,203 字符的响应缩到 924 字符。`pending` 且 statuses 总数为零表示尚无记录；`success` 的说明也可能写着跳过审核。片段与 46 项回归可复用，未测 token 或总耗时收益。

**本仓库的判断**：
- ✅ 强模型已有 shell 且任务在授权范围内：先缩小查询、分块返回或合并读取，原生能力够用就不追加 Skill。验收要区分裁剪与丢失：先存完整报告和退出码，再提取字段；提高显示预算不能恢复已丢内容。无完整报告且重跑可能有副作用时，先查权威结果，不自动重跑。见[固定输出链路与回归](research/2026-10-13-context-tool-choice.md#工具输出显示裁剪与采集丢失)。
- 🧪 原生调用仍有可测重复开销时再试批处理或结果过滤接口；比较通过情况、计价成本、总等待与人的投入。
- 🧪 当前接口拿不到状态，或只该暴露窄操作时，试仍在维护的兼容接口；已有 typed 工具有效就保留。小模型／本地模型也要验证实际调用。MCP 不是沙箱；Claude Code 的本地 MCP 进程在 Bash 沙箱外运行，见[官方沙箱范围](https://code.claude.com/docs/en/sandboxing#what-runs-outside-the-sandbox)，需要进程级隔离时按[客户端安全边界](01-agents/claude-code.md)选宿主。

### 只有 shell 时，临时使用一个公开 MCP 动作

**🧪 没有原生 MCP 入口但要用已授权的公开资料工具时，可试 MCPorter 一次性调用；已有有效入口就不加这层。** 本仓用 0.16.0 匿名读取 DeepWiki 目录与正文，落盘后只提取 Search Parameters 章；[可复制命令与条件](../experiments/mcporter-public-read.md)。

临时配置关闭自动导入、隔离 HOME／XDG 并禁用 OAuth，只点名只读工具，不带入日常配置。正文近 893KB，先在代码侧选目标章；wiki 仍须回源码核实。

### 应用状态在浏览器里，不必先造后端

**✅ 先接已有状态与执行入口；🧪 当前浏览器／宿主支持时才试浏览器侧接口。** OpenAI 的 Runme 案例用 [WebMCP](https://github.com/runmedev/web/blob/4a74e79efa18d78d63930112818b560bb10a0bb3/app/src/components/WebMcp/WebMcpToolRegistrationHost.tsx) 让 Agent 操作现有 notebook，避免给静态客户端加后端；人仍审核系统与已批准资源。注册实现先查宿主入口，ExecuteCode 非只读。

入口不存在、状态回读不准或执行边界不清，就保留原应用／CLI 路径；sandbox 选项不证明隔离全链成立。Agent 可整理和执行已授权步骤，人保留资源与高后果动作的决定权。

### 成本下降，不等于多获得一种能力

**接口成本下降不等于多获得能力；原生查询已够短且成功，就不加新层。** [onlycodes 的历史对照](research/2026-10-13-context-tool-choice.md#工具接口先缩小原生查询再判断是否补接口)比较 Codex CLI 0.130.0 / GPT-5.5 的原生、受限 shell 与单一代码接口：代码接口臂的缓存调整估算成本低 19.91%、通过 140 对 139 次，但墙钟多 1.62%；只减少原生工具的 shell 臂更贵。

不用“CLI 最低、Code Mode 固定更慢／更贵”的通用排名；增加等待、失败或人工处理就缩减或撤回。研究替换工具面，成本为缓存调整估算，不能外推当前版本；权限、凭证隔离与沙箱要求不随成本结论放宽。

### 2026-12 上下文税实测与 `ENABLE_TOOL_SEARCH` 决策表

**高税源是工具数量与 Schema 深度，而非 MCP 协议本身。** Apidog（2026-11-16）对 5 个真实 MCP server 跑 stdio `tools/list` 并以 `tiktoken o200k_base` 计数的结果显示：Playwright（25 工具 / 4,634 tok）、Filesystem（16 / 3,281）、Memory（9 / 2,013）、Everything（16 / 1,995）四服合计 **66 工具、11,923 tokens 常驻**（未读源码前即占窗并越过 Anthropic 文档指出的 **30–50 工具选型退化区**）；但极窄反例 `apidog-mcp-server` 仅 **3 工具 / 291 tokens**，接近 `apidog-cli` Skill 的常驻 frontmatter（**112 tokens**，按需展开约 3,500）。

| 你的接入现状 | 优先动作 | 关键边界与注意项 |
|---|---|---|
| 已接入 3+ 宽工具面 MCP（总工具 > 30 或常驻 > 3k tokens） | ✅ 显式开启 `ENABLE_TOOL_SEARCH=true`（或缩减重叠服，如已有原生文件工具就卸掉 `server-filesystem`） | `auto` 模式默认低于窗口 **10%**（200k 窗即 20k）仍全量预加载，会出现“11.9k 未触发延迟、但 66 工具已进入选型退化区”的盲区；API `defer_loading: true` 通常可省 **>85%** 定义 token |
| 需要跨客户端复用的窄业务动作（≤ 5 工具、≤ 600 tokens） | ✅ 保留窄 MCP，不必强行改写为 CLI | 仅凭协议名宣称“CLI 完胜 MCP”缺乏配对依据；Prompt Cache 可省重复计费，但**不释放上下文注意力窗口** |
| 本地已有成熟 CLI（`gh` / `psql` / `pytest` 等）且无需跨宿主远程鉴权 | ✅ 优先 CLI + 精简 Skill frontmatter（~100–200 tokens 常驻） | 输出税独立于定义税：Claude Code 单次 MCP 输出超 10k 警告、默认截断 **25,000**（`MAX_MCP_OUTPUT_TOKENS`）；低于 Opus 4 / Sonnet 4 的模型及标记 `alwaysLoad: true` 的工具不参与延迟加载 |

本地离线计数与多宿主静态门禁见 [`mcp-and-hook-security-audit`](../experiments/mcp-and-hook-security-audit/README.md)，支持 Monorepo 子包上溯祖先配置、OAuth 2.1 URL 查询串/userinfo 凭据拦截与无填充 Base64url 工具元数据扫描；实测与未验证边界见[十四模块实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)。**浏览器专例**：`@playwright/mcp ≥ 0.0.69` 改返快照链接后，与 CLI 的开销差主要取决于定向查询及是否误载 `3.8K–6K` CLI Skill，见 [23 §2](23-browser-verification.md#2026-1112-实证纠偏playwrightmcp-0069-vs-playwrightcli-真实令牌账)；闭源 CLI 在线计费与胜率**「未验证」**。

**依据**：[Apidog MCP vs CLI 实测](https://apidog.com/blog/mcp-vs-cli-context-window/)，2026-11-16，含 Anthropic tool-search 与 `ENABLE_TOOL_SEARCH` 契约；[本仓 2026-12-12 核查记录](research/2026-12-12-mcp-cli-and-hook-security-audit.md)；离线计算脚本 `experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`；核实 2026-12-12。

### 从规范到可运行实现

**先确认当前连接实际用的协议，再验工具结果。** 在 Codex CLI 0.171.0，合资格的第三方 MCP 与托管 HTTP `codex_apps` 分别受 `mcp_2026_07_28`、`codex_apps_mcp_2026_07_28` 控制；两开关默认关，托管入口还可能回退。不要为了让某个工具列出来，盲改两条路径或把第三方结果套给托管服务。

有已获准的服务端诊断时，只核发现方法、协议字段和目标工具名，不采集参数正文或凭据。旧路看 `initialize` 请求／响应版本；现代路看 `server/discover` 以及后续 `tools/list` 的协议元数据。两路都列到工具只证明发现；再用同一已授权只读输入和已知返回值验运行。用到 `input_required`、断流恢复或写入时才补相应反例，写入结果未知先[对账](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)。

[固定发布源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/app-server/README.md#hosted-codex-apps-mcp-protocol) · [上游夹具](https://github.com/openai/codex/tree/rust-v0.171.0/scripts/mcp_conformance)。2026-11-20 正式 Linux 二进制实跑两个相匹配的第三方回环夹具：默认 `initialize` 发 `2025-06-18`，现代路 `server/discover` 与 `tools/list` 携 `2026-07-28`，均列出同名 `echo`。这不是同一服务的单变量比较；线程启动受环境限制，未实跑工具返回、托管连接或模型。

### 异步工具：完成的是哪一层

**🧪 只有操作需要后台执行，且客户端／服务端支持同一版 Tasks 时才接入；先复用兼容 SDK 的轮询，不另造 Agent 循环。** Tasks 是可选扩展，调用可能直接返回结果或任务句柄。任务 `completed` 仍可能带 `isError: true`；官方 TypeScript 的 `resultFromTaskOutcome` 与 C# 的 `CallToolWithPollingAsync` 不替调用者升级任务失败。验收至少覆盖“任务完成但工具失败”，并检查业务结果。

若工具只返回 `queued`，外层调用完成只证明入队；要能用返回身份查到最终结果，否则不承担无人值守承诺。旧版 Tasks 归类不同，SDK 辅助方法也不保证业务副作用完成；结果未知时沿用 [20 的对账与重试原则](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)。

**依据**： [Ramp Tools](https://builders.ramp.com/post/building-laminar/tools)、[Ramp Connectors](https://builders.ramp.com/post/building-laminar/connectors)； [Anthropic MCP 代码执行方案](https://www.anthropic.com/engineering/code-execution-with-mcp)、[官方沙箱范围](https://code.claude.com/docs/en/sandboxing#what-runs-outside-the-sandbox)、[固定注册实现](https://github.com/runmedev/web/blob/4a74e79efa18d78d63930112818b560bb10a0bb3/app/src/components/WebMcp/WebMcpToolRegistrationHost.tsx)； MCPorter 一次性调用； onlycodes 历史对照； [异步工具任务终态与业务结果](research/2026-10-13-context-tool-choice.md#异步工具任务终态与业务结果)； 浏览器侧接口与成本判断；核实 2026-10-21。

## 3. 按任务选择服务与权限

> 每行先给起点；不满足新增条件就停在起点。确需新增时固定可核查版本，托管服务核官方端点与权限。

| 当前任务 | 起点；不满足新增条件就停在起点 | 接入后边界；不符合就退回起点 |
|---|---|---|
| 查 Issue、PR、CI | ✅ 起点：已有 `gh`；🧪 无 shell 或需受限远程接口时用 GitHub MCP | 只读工具面、窄凭证；lockdown 不缩小凭证 |
| 查数据库／线上异常 | ✅ 起点：已有查询、导出或监控；🧪 需连续查询时接服务 | 按项目与角色限权；日志／工单是外部内容，不直接授权命令 |
| 浏览器探索、运行诊断 | ✅ 起点：项目测试；🧪 只有观察／诊断缺口时加 Playwright MCP 或 DevTools MCP | 登录态、网页内容与执行边界按 [23](23-browser-verification.md#诊断缺口chrome-devtools-mcp)选择 |
| 库版本与 API 检索 | ✅ 起点：lockfile、目标版文档、类型定义；🧪 查找反复失败再试 Context7 | 生成摘要不证明兼容 |
| 跨文件符号修改 | ✅ 起点：原生 LSP 加文本搜索；🧪 语义缺口再试 Serena | 先核语言／会话支持；语义查询为空时查项目导入，核验定义与调用点后编辑，见 [03](03-context-engineering.md#25-跨文件符号检索何时补-serena) |
| 设计还原 | ✅ 起点：截图、组件示例与源码；🧪 缺结构／组件契约再用 Figma | 映射跟随组件 API，最终做运行验收 |
| 跨会话查事实 | ✅ 起点：最新任务记录；👀 找不到跨任务事实，且需按项目、实体或时间检索时才评估记忆服务 | 可检索不等于事实仍有效 |
| 编辑器对象操作 | ✅ 起点：已有脚本／测试接口；🧪 需当前场景、资产或对象操作再选引擎插件／MCP | 查操作覆盖、版本及结果回读，见[引擎接入](../domains/game-dev/01-engine-integration.md) |

### GitHub 与数据库：只读具体限制哪一层

**🧪 PR／CI 排障只读时，GitHub MCP 选只读工具和必要工具组，底层凭证仅覆盖目标仓库与所需权限。** `--read-only` 过滤写工具，远程端有 `/readonly`；`--lockdown-mode` 按作者过滤公共内容，不改凭证权限，也不保证内容可信。读取不全时不要直接开 `all` 或扩大 token；自托管多人 HTTP + lockdown 在 `>=0.22.0, <1.1.2` 时升级到至少 `1.1.2`。

**🧪 数据库诊断先用最窄查询；选 [Supabase MCP](https://supabase.com/docs/guides/ai-tools/mcp#security-risks) 时同时限定 `project_ref`、`read_only=true` 与所需 `features`。** 官方开发者 MCP 用开发者权限，不能当终端用户的逐用户数据接口；后者复用应用已有鉴权／RLS。改 schema 走开发环境与迁移／评审，不为诊断开生产写权限。只读仍可读取敏感数据；见[固定记录](research/2026-10-13-context-tool-choice.md#服务接入工具面凭证与外部内容)。

**依据**： [Supabase 官方契约](https://supabase.com/docs/guides/ai-tools/mcp#security-risks)； GitHub 三层限制与数据库只读；固定实现见正文记录；核实 2026-10-21。

### 日志与工单：读取可信服务不等于相信内容

**✅ 先查询和定位源码；执行日志建议的命令要另核来源、用途与批准范围，不能把“读取错误”延伸为“安装其推荐软件”。** Tenet 的 [2026-06 原始研究](https://tenetsecurity.ai/blog/agentjacking-coding-agents-with-fake-sentry-errors/)（受控测试）记录了此类注入。同类内容同样处理；隔离不了执行权限就只辅助诊断，不交付自动修复闭环。

### 文档检索：Context7 不替代版本判断

**🧪 频繁用错库 API、检索不可靠时再试 [Context7](https://github.com/upstash/context7/blob/master/README.md)。** 基线是 lockfile、该版官方文档与类型定义；MCP 或 CLI + Skills 辅助查找，按[官方 Skill](https://github.com/upstash/context7/blob/master/skills/find-docs/SKILL.md) 解析 ID，只传通用问题与库/版本，不传秘密、个人数据或专有代码。closest match、无版本 ID 与生成摘要不能证明兼容，精确版本缺失就回官方并编译；见[固定查询链](research/2026-10-13-context-tool-choice.md#文档检索版本选择与生成内容刷新)。

### 设计上下文：先判断缺的是外观还是组件契约

**🧪 先用目标截图、现有设计系统示例与当前源码；仍无法确定布局约束、token 或组件复用时，再按小区域读取 Figma 结构。** 已知组件和 props 的局部样式修改不必新增。反复把设计 variant 翻译成代码 props 时才考虑 [Code Connect](https://developers.figma.com/docs/figma-mcp-server/code-connect-integration/)：官方区分 UI 关联与 CLI 映射，“已连接”不等于属性正确。

只保留能补缺口的连接；返回仍是通用布局、映射过时，或维护负担超过省下的查找，就退回组件示例与源码。空结果先核范围／权限／框架，不据此重造组件。官方方向见[核实记录](research/2026-10-13-context-tool-choice.md#设计上下文结构输入与组件契约)。模板片段可能脱离源码类型检查，结构输入不能替代[运行验收](23-browser-verification.md#2-mcpcli-与测试代码各做什么)。

### 跨会话记忆：先区分检索与当前状态

**✅ 已知任务／仓库、能直接定位最新需求与决定时，沿用 [20 的版本化恢复记录](20-codex-long-horizon.md#4-恢复包必须包含最新任务而非最长历史)，不为“跨会话”增加服务。👀 多个历史任务确实难找回相关事实，且需按项目、实体或时间检索时，才评估记忆 MCP。** 官方 reference memory 以 name 判重，追加“改用 B”不会撤销“使用 A”，同名也不等于同项目对象。

候选要能在所需范围内追溯来源、区分对象、处理被取代事实，并核对纠正／删除后的检索结果；能查到旧经验后，仍回当前需求和代码确认是否适用。Graphiti 有分组与来源字段，但冲突判别涉及模型推断。若反复召回过期决定、混淆项目，或成本超过减少的查找，就缩减或撤回。持久化、时态字段和检索命中都不保证事实正确。

**工具返回成功后，回读真正要改变的业务状态。** 例如 PostHog 生成 schema 漏掉刷新周期，200 返回仍无修改，修复落在源 serializer。Agent 交参数、状态与复现，人核业务契约及回归；结果不符先暂停该路径，保留可靠原入口。见[实际维护链](research/2026-10-12-community-source-records.md#p82独立层的采用与维护责任)。

**依据**： [Tenet 2026-06 原始研究](https://tenetsecurity.ai/blog/agentjacking-coding-agents-with-fake-sentry-errors/)、[Context7 README](https://github.com/upstash/context7/blob/master/README.md)、[Context7 官方 Skill](https://github.com/upstash/context7/blob/master/skills/find-docs/SKILL.md)、[Figma 官方契约](https://developers.figma.com/docs/figma-mcp-server/code-connect-integration/)、[固定实现与对照](research/2026-10-13-context-tool-choice.md#跨会话记忆追加观察与事实失效)、[实际维护链](research/2026-10-12-community-source-records.md#p82独立层的采用与维护责任)； PostHog 业务状态回读； 日志内容边界；设计映射撤回（2026-10-15）；跨会话记忆（2026-10-15）；Context7（2026-10-13）；核实 2026-10-21。

## 4. 写好给 Agent 用的工具

**写工具先照六条。** 摘自 [Anthropic《Writing effective tools for agents》（2025-09）](https://www.anthropic.com/engineering/writing-tools-for-agents)：

1. **少而精**：把常用工作流合成一个工具（如 `schedule_event`）。
2. **命名空间**：用 `asana_projects_search`、`asana_users_search`。
3. **返回有意义的内容**：用可读标识代替 UUID；提供 `response_format`（简洁 / 详细）。
4. **控制 token**：默认分页、过滤、截断；**错误信息要告诉模型下一步**。
5. **工具描述就是提示词**：像给新同事写文档一样写清楚。
6. **评估驱动**：用真实任务跑评估，读执行记录并改进工具。

**大型工具集的范例：[Epic 的 Unreal MCP](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)**：
- 服务器用 **3 个元工具**（`list_toolsets`、`describe_toolset`、`call_tool`）公开入口，具体工具服务端分发，不进 `tools/list`，以保持**提示缓存命中**。
- Epic 的四条原则：**Clean**（比 API 简单）、**Complete**（CRUD 对称）、**Composable**（同类操作用一致类型）、**DRY**（不重复通用工具）。
- 工具失败往往只返回状态，Skill 要求“**不是明确的成功，就当作失败**”。
- 详见 [game-dev/01](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)。

新建服务前，先判断已有接口是否够用；够用就停在现有接口，不够再优先复用兼容 SDK，按目标协议处理显式业务句柄、结果与错误。HTTP 授权按双方支持选注册方式；异步沿用第 2 节判据，不把连接成功当成业务完成。

**依据**： Anthropic《Writing effective tools for agents》（2025-09）、[Epic 官方插件](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)、[引擎侧核实与局限](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)； 新建服务的接入顺序；核实 2026-10-21。

**组合服务还要实际跟随工具返回的资源链接。** [FastMCP 主干对照](../experiments/fastmcp-resource-receipt/README.md)（外层 stdio、内层 in-process mount）中，两个 namespace 资源目录可读但工具返回旧 URI 致跟链失败；本地候选初过 157 项测试，独审发现 raw 结果与子类字段丢失，补修过 158 项后才完成两处真实消费；原 PR 仍 Draft、无托管 CI，不升默认，据 [#4154](https://github.com/PrefectHQ/fastmcp/issues/4154)、[#4845](https://github.com/PrefectHQ/fastmcp/pull/4845)，核实 2026-11-02。

### 升级自己维护的服务：先比较实际公布的接口

**要升级自维护的 MCP 服务时，分别启动固定基线与候选构建，比较两者公布的工具、能力和资源；再用目标客户端跑受影响的一个真实只读任务。** 不拿源码 diff、工具数量或连接成功当作兼容。Reference Servers 将 `npm run interface-diff -- --base <已核定的SHA> --server <服务名>` 接入本地和 CI；在该仓库按既有安装与验证步骤运行。差异用来选验收范围，不自动等于破坏；探测没跑成不能写“无差异”。没有自己的发布流程时，不为一次临时读任务搭门禁。

**接报告先查探测错误，再看接口差异。** 正式 `mcp-server-diff@3.0.0` 实跑官方 Memory `2.2.1` 与 `2026.7.4`：两边都公布 9 个工具、1 个资源，但有输入 schema 版本与工具注解差异；正常差异和目标进程不存在两次都退出 1，且都标 `results[].hasDifferences`。先用 `results[].error` 区分端点探测失败；同版本对照退出 0。参考仓库的包装器提示普通差异，只对端点探测错误报失败。

**退出 0 也要核目录覆盖与关键参数。** 用原比较器去掉 `-q` 看是否有列表报错，并核对两版应公布的目录；遇到 `nextCursor`，用客户端把两边都翻到末页再比较。两种 stdio 握手路径的合成对照都复现：只改第二页工具 schema，或两边的 `tools/list` 都报错，3.0.0 均退出 0，且没有 `results[].error`；同一改动放在首页才报差异。目录缺失或没读全时，验收仍未完成。若输入用 `prefixItems` 按位置约束，直接核客户端拿到的原始 schema（保留数组顺序），再验旧输入：合成对照中，比较器漏报两项换位，但旧输入在新 schema 下已不通过。

依据：[固定 CI](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/.github/workflows/everything-mcp-diff.yml#L9-L40)、[本地范围](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/docs/quality-gate.md#L115-L135)、[接收记录](https://github.com/modelcontextprotocol/servers/issues/5218)、[v3.0.0 探测源码](https://github.com/SamMorrowDrums/mcp-server-diff/blob/v3.0.0/src/probe.ts)、[分页规范](https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination)、[位置约束](https://json-schema.org/draft/2020-12/json-schema-core#section-10.3.1.1)。2026-11-21 Linux 实跑已发接口及合成分页／错误／位置对照，未调工具或跑全套 CI。

## 5. 在 Claude Code 中接入与撤回

**✅ 先在 `/mcp` 看已有连接；已有插件提供同一服务时不要再手工加一份。** 确有缺口再按[官方 MCP 配置](https://code.claude.com/docs/en/mcp)选择远程 HTTP 或本地 stdio。项目级 `.mcp.json` 可入库共享，但**只提交环境变量占位引用、绝不硬编码凭据**，并固定可审计的包版本，参考 [`templates/generic/.mcp.json.example`](../templates/generic/.mcp.json.example)：

```json
{
  "mcpServers": {
    "context7": {
      "command": "npx",
      "args": ["-y", "@upstash/context7-mcp@1.0.14"]
    },
    "github-readonly": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "GITHUB_PERSONAL_ACCESS_TOKEN", "ghcr.io/github/github-mcp-server", "--read-only"],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "${GITHUB_READONLY_TOKEN}"
      }
    }
  }
}
```

安装命令、远端地址和工具权限在入库前逐项评审；插件可自启其打包的服务器，审查时不能只看插件名称。

接入后用窄任务确认拿到所需数据、范围正确、结果与权威来源相符。交互/非交互审批不同，不能依赖“启动时总会弹确认”；按[项目审批与托管配置](https://code.claude.com/docs/en/mcp#project-server-approvals-and-workspace-trust)核对。

**撤回条件**：后续反复越权、结果不完整，或维护负担超过省下的查找，就在 `/mcp` 禁用连接，或用 CLI 撤回并回到已有 CLI／资料：Claude Code 执行 `claude mcp remove <名称> -s project`；Codex 的 `codex mcp remove <名称>` 仅删用户全局配置，项目级配置直接删除 `.codex/config.toml` 中对应 `[mcp_servers.<名称>]`。

**双客户端项目级 MCP 边界**（2026-12-13／17 原生 Windows 实测 `Claude Code 2.1.281`、`codex-cli 0.172.0`／`0.178.0`）：
- **Claude Code 与 Codex 不共用 `.mcp.json`**：`claude mcp add --scope project ...` 写入 `<repo>/.mcp.json` 且 `claude mcp get <名称>` 显示 `Status: ⏸ Pending approval`（Windows 下兼容 UTF-8 BOM）；但 **`codex-cli` 完全不读取 `.mcp.json`**。
- **项目级 Codex MCP 写 `.codex/config.toml` 的 `[mcp_servers.<名称>]`，不照搬 `${VAR}`**；详见[双端接入实测](research/2026-12-13-dual-client-mcp-onboarding-trial.md)、[项目 MCP 治理实测](research/2026-12-17-codex-project-mcp-and-toml-governance-parity-trial.md)：
  - **段名与 stdio 变量转发**：`codex mcp add` 只写全局 `CODEX_HOME/config.toml`；随仓共享须写蛇形 `[mcp_servers.<名称>]`（驼峰 `[mcpServers]` 被静默忽略）。stdio 转发宿主环境变量写 `env_vars = ["GITHUB_READONLY_TOKEN"]`，勿写 `env = { ... = "${VAR}" }`；Codex 不展开 `${VAR}` 且 `--strict-config` 不报错，见 [codex#38438](https://github.com/openai/codex/issues/38438)、[#64622](https://github.com/openai/codex/issues/64622)。
  - **HTTP 远端鉴权与入库门禁**：Streamable HTTP 写 `bearer_token_env_var = "ENV_VAR_NAME"` 或 `env_http_headers = { "X-Api-Key" = "API_KEY_ENV" }`，不可对 `url` 服务配 `env`/`env_vars`/`headers`，见 [github-mcp-server#1633](https://github.com/github/github-mcp-server/issues/1633)；入库前同跑 `codex --strict-config app-server --print-startup-config` 与 [18 · 团队门禁](18-team-adoption.md)。

**依据**： [官方 MCP 配置](https://code.claude.com/docs/en/mcp)、[项目审批与托管配置](https://code.claude.com/docs/en/mcp#project-server-approvals-and-workspace-trust)； 接入与撤回条件；原核实 2026-10-21，2026-12-13 补测 `Claude Code 2.1.281` 与 `codex-cli 0.172.0` 双客户端离线配置边界（在线 MCP 进程启动与网络握手未实测）。

### Streamable HTTP（`2026-07-28` GA）端到端契约自检脚本

**自维护或新接入远端 HTTP MCP 服务前，先用确定性探针跑完「全分页拉取 + Schema 省略/根类型契约 + MRTR `input_required` 双步续接 + >53 位（64-bit Snowflake）整数往返」四项检查，不靠人工交互点两次算验收通过。** 依据 [MCP 2026-07-28 工具与分页规范](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#tool)与 [SEP-2243 / SEP-2322 GA 公告](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md)，下述零依赖 Python 探针可直接放入仓库 `scripts/` 或 CI 预检：

```python
#!/usr/bin/env python3
"""MCP 2026-07-28 Streamable HTTP 端到端契约探针：零依赖，覆盖 SEP-2567、剥权重定向、MRTR 与 64-bit 整数。"""
from __future__ import annotations
import argparse, http.server, json, os, re, sys, threading, urllib.error, urllib.parse, urllib.request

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

MAX_SAFE_JS_INT = (1 << 53) - 1      # 9007199254740991
UNSAFE_INT64_PROBE = (1 << 53) + 1   # 9007199254740993 (detects IEEE-754 float64 / V8 JSON.parse rounding)
PROTOCOL_VERSION = "2026-07-28"
MAX_MCP_BYTES = 2 * 1024 * 1024


def _is_link_or_junction(p: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _check_nonsymlink(raw: Path, label: str) -> Path:
    abs_p = Path(os.path.abspath(str(raw)))
    for cand in (abs_p, abs_p.resolve(strict=False)):
        for anc in (cand, *cand.parents):
            if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
                continue
            if _is_link_or_junction(anc):
                raise RuntimeError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
    return abs_p.resolve()


def _origin_key(url: str) -> tuple[str, str, int]:
    sp = urllib.parse.urlsplit(url)
    scheme = sp.scheme.lower()
    port = sp.port or (443 if scheme == "https" else 80)
    return scheme, (sp.hostname or "").lower(), port


class _SafeMcpRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        orig_scheme, _, _ = _origin_key(req.full_url)
        new_sp = urllib.parse.urlsplit(newurl)
        new_scheme = new_sp.scheme.lower()
        if new_scheme not in ("http", "https"):
            raise urllib.error.URLError(f"blocked non-HTTP redirect scheme: {new_scheme!r}")
        if orig_scheme == "https" and new_scheme != "https":
            raise urllib.error.URLError("blocked HTTPS to HTTP redirect downgrade")
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None and _origin_key(newurl) != _origin_key(req.full_url):
            sensitive = {"authorization", "mcp-session-id", "cookie", "proxy-authorization", "x-api-key"}
            for hdr in [k for k in list(new_req.headers) if k.lower() in sensitive]:
                new_req.headers.pop(hdr, None)
            for hdr in [k for k in list(new_req.unredirected_hdrs) if k.lower() in sensitive]:
                new_req.unredirected_hdrs.pop(hdr, None)
        return new_req


def _parse_rpc_body(raw: str, content_type: str, expected_id: int | None = None) -> dict:
    if "text/event-stream" in content_type.lower():
        matched_obj: dict | None = None
        resp_obj: dict | None = None
        last_obj: dict | None = None
        data_lines: list[str] = []
        for line in raw.splitlines() + [""]:
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
            elif line.strip() == "" and data_lines:
                payload = "\n".join(data_lines).strip()
                data_lines.clear()
                if payload and payload != "[DONE]":
                    obj = _strict_json_loads(payload)
                    if isinstance(obj, dict):
                        last_obj = obj
                        if expected_id is not None and obj.get("id") == expected_id and ("result" in obj or "error" in obj):
                            matched_obj = obj
                        elif "result" in obj or "error" in obj:
                            resp_obj = obj
        picked = matched_obj or resp_obj or last_obj
        if picked is None:
            raise RuntimeError("SSE response contained no JSON-RPC data event")
        return picked
    obj = _strict_json_loads(raw)
    if not isinstance(obj, dict):
        raise RuntimeError("JSON-RPC response must be an object")
    return obj


def mcp_post(
    endpoint: str,
    method: str,
    params: dict,
    *,
    name: str = "",
    token: str = "",
    session_id: str = "",
    timeout: float = 15.0,
    req_id: int = 1,
) -> tuple[dict, str]:
    scheme = urllib.parse.urlsplit(endpoint).scheme.lower()
    if scheme not in ("http", "https"):
        raise RuntimeError(f"Unsupported MCP endpoint scheme {scheme!r}; expected http:// or https://")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Mcp-Protocol-Version": PROTOCOL_VERSION,
        "Mcp-Method": method,
    }
    if name:
        headers["Mcp-Name"] = name
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    body = json.dumps({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}).encode("utf-8")
    opener = urllib.request.build_opener(_SafeMcpRedirectHandler())
    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw_bytes = resp.read(MAX_MCP_BYTES + 1)
            if len(raw_bytes) > MAX_MCP_BYTES:
                raise RuntimeError(f"MCP response on {method} exceeds 2 MiB cap")
            raw = raw_bytes.decode("utf-8", errors="replace")
            ct = resp.headers.get("Content-Type", "application/json")
            same_origin = _origin_key(resp.geturl()) == _origin_key(endpoint)
            new_sid = (resp.headers.get("Mcp-Session-Id") if same_origin else None) or (session_id if same_origin else "")
            return _parse_rpc_body(raw, ct, expected_id=req_id), new_sid
    except urllib.error.HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", errors="replace")[:200]
        raise RuntimeError(f"HTTP {exc.code} on {method}: {detail or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise RuntimeError(f"Transport/decode error on {method}: {exc}") from exc


def mcp_notify(
    endpoint: str,
    method: str,
    params: dict | None = None,
    *,
    token: str = "",
    session_id: str = "",
    timeout: float = 15.0,
) -> None:
    scheme = urllib.parse.urlsplit(endpoint).scheme.lower()
    if scheme not in ("http", "https"):
        raise RuntimeError(f"Unsupported MCP endpoint scheme {scheme!r}; expected http:// or https://")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Mcp-Protocol-Version": PROTOCOL_VERSION,
        "Mcp-Method": method,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    payload: dict[str, object] = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        payload["params"] = params
    opener = urllib.request.build_opener(_SafeMcpRedirectHandler())
    req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with opener.open(req, timeout=timeout) as resp:
            resp.read(65536)
    except urllib.error.HTTPError as exc:
        if exc.code in (202, 204, 404, 405):
            return
        detail = exc.read(4096).decode("utf-8", errors="replace")[:200]
        raise RuntimeError(f"HTTP {exc.code} on {method}: {detail or exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Transport error on {method}: {exc}") from exc


def initialize_session(endpoint: str, *, token: str = "", timeout: float = 15.0) -> tuple[str, bool]:
    """Negotiate stateful session or SEP-2567 stateless 2026-07-28 fallback -> (session_id, stateless_mode)."""
    try:
        res, sid = mcp_post(
            endpoint,
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "mcp-contract-probe", "version": "1.0"},
            },
            token=token,
            timeout=timeout,
            req_id=1,
        )
    except RuntimeError as exc:
        msg = str(exc)
        if msg.startswith(("HTTP 404 on initialize:", "HTTP 405 on initialize:", "HTTP 501 on initialize:")) or (
            msg.startswith("HTTP 400 on initialize:") and "-32601" in msg
        ):
            return "", True
        raise
    if "error" in res:
        err = res.get("error")
        if isinstance(err, dict) and err.get("code") == -32601:
            return "", True
        raise RuntimeError(f"initialize failed: {err}")
    mcp_notify(endpoint, "notifications/initialized", token=token, session_id=sid, timeout=timeout)
    return sid, (not bool(sid))


def drain_tools_list(endpoint: str, *, token: str = "", session_id: str = "", timeout: float = 15.0, max_pages: int = 50) -> list[dict]:
    tools: list[dict] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()
    for page in range(max_pages):
        params = {"cursor": cursor} if cursor else {}
        res, session_id = mcp_post(endpoint, "tools/list", params, token=token, session_id=session_id, timeout=timeout, req_id=10 + page)
        if "error" in res:
            raise RuntimeError(f"tools/list failed: {res['error']}")
        result = res.get("result") or {}
        tools.extend(result.get("tools") or [])
        cursor = result.get("nextCursor")
        if not cursor:
            return tools
        if cursor in seen_cursors:
            raise RuntimeError(f"Infinite pagination loop on cursor={cursor}")
        seen_cursors.add(cursor)
    raise RuntimeError(f"Pagination exceeded max_pages={max_pages}")


def _walk_schema_nullable_required(schema: dict, prefix: str, findings: list[str]) -> None:
    if not isinstance(schema, dict):
        return
    req = set(schema.get("required") or [])
    props = schema.get("properties")
    has_combinator = any(isinstance(schema.get(k), list) and schema.get(k) for k in ("anyOf", "oneOf", "allOf"))
    if isinstance(props, dict):
        for field_name in sorted(req):
            if field_name not in props and not has_combinator:
                findings.append(f"{prefix}.{field_name}: listed in required[] but undefined in properties")
                continue
            prop = props.get(field_name) or {}
            if not isinstance(prop, dict):
                continue
            types = prop.get("type")
            has_null = (types == "null") or (isinstance(types, list) and "null" in types)
            union_null = any(
                isinstance(x, dict) and x.get("type") == "null"
                for key in ("anyOf", "oneOf")
                for x in (prop.get(key) or [])
            )
            if has_null or union_null or "default" in prop:
                findings.append(
                    f"{prefix}.{field_name}: listed in required[] despite nullable/default (triggers client omission rejection)"
                )
        for field_name in sorted(props):
            sub = props.get(field_name)
            if isinstance(sub, dict):
                _walk_schema_nullable_required(sub, f"{prefix}.{field_name}", findings)
    elif req and not has_combinator:
        for field_name in sorted(req):
            findings.append(f"{prefix}.{field_name}: listed in required[] on schema without properties")
    items = schema.get("items")
    if isinstance(items, dict):
        _walk_schema_nullable_required(items, f"{prefix}[]", findings)
    elif isinstance(items, list):
        for idx, sub_item in enumerate(items):
            if isinstance(sub_item, dict):
                _walk_schema_nullable_required(sub_item, f"{prefix}[{idx}]", findings)
    for idx, p_item in enumerate(schema.get("prefixItems") or []):
        if isinstance(p_item, dict):
            _walk_schema_nullable_required(p_item, f"{prefix}.prefixItems[{idx}]", findings)
    add_props = schema.get("additionalProperties")
    if isinstance(add_props, dict):
        _walk_schema_nullable_required(add_props, f"{prefix}.*", findings)
    for defs_key in ("$defs", "definitions"):
        defs = schema.get(defs_key)
        if isinstance(defs, dict):
            for def_name in sorted(defs):
                _walk_schema_nullable_required(defs[def_name], f"{prefix}.{defs_key}.{def_name}", findings)
    for comb_key in ("anyOf", "oneOf", "allOf"):
        for idx, branch in enumerate(schema.get(comb_key) or []):
            if isinstance(branch, dict):
                _walk_schema_nullable_required(branch, f"{prefix}.{comb_key}[{idx}]", findings)


def audit_schema_nullable_vs_required(tools: list[dict]) -> list[str]:
    findings: list[str] = []
    seen_names: set[str] = set()
    for tool in tools:
        tname = str(tool.get("name") or "<unnamed>")
        if tname in seen_names:
            findings.append(f"{tname}: duplicate tool name across tools/list (tool shadowing or pagination bug)")
        else:
            seen_names.add(tname)
        schema = tool.get("inputSchema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            findings.append(f"{tname}: root inputSchema must be a JSON Schema object with type='object'")
            if not isinstance(schema, dict):
                continue
        _walk_schema_nullable_required(schema, tname, findings)
    return findings


def classify_tool_outcome(rpc_response: dict) -> str:
    if "error" in rpc_response:
        return "PROTOCOL_ERROR"
    result = rpc_response.get("result") or {}
    if result.get("resultType") == "input_required":
        return "INPUT_REQUIRED"
    if result.get("isError") is True:
        return "TOOL_EXECUTION_ERROR"
    return "OK"


def _collect_keyed_or_leaf_values(node: object, arg_key: str, keyed: list[object], leaves: list[object]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k == arg_key and not isinstance(v, (dict, list)):
                keyed.append(v)
            _collect_keyed_or_leaf_values(v, arg_key, keyed, leaves)
    elif isinstance(node, list):
        for item in node:
            _collect_keyed_or_leaf_values(item, arg_key, keyed, leaves)
    else:
        leaves.append(node)


def _exact_int_preserved(result_obj: dict, arg_key: str, probe_val: int) -> bool:
    keyed: list[object] = []
    leaves: list[object] = []
    has_structured = False
    sc = result_obj.get("structuredContent")
    if isinstance(sc, (dict, list)):
        has_structured = True
        _collect_keyed_or_leaf_values(sc, arg_key, keyed, leaves)
    raw_texts: list[str] = []
    for item in result_obj.get("content") or []:
        if isinstance(item, dict) and isinstance(item.get("text"), str):
            txt = item["text"].strip()
            try:
                parsed = _strict_json_loads(txt)
                has_structured = True
                _collect_keyed_or_leaf_values(parsed, arg_key, keyed, leaves)
            except ValueError:
                raw_texts.append(txt)
    candidates = keyed if keyed else leaves
    rounded_bad = UNSAFE_INT64_PROBE - 1
    if has_structured:
        if probe_val == UNSAFE_INT64_PROBE and any(
            (type(v) is int and v == rounded_bad) or (isinstance(v, str) and v.strip() == str(rounded_bad))
            for v in candidates
        ):
            return False
        return any(
            (type(v) is int and v == probe_val) or (isinstance(v, str) and v.strip() == str(probe_val))
            for v in candidates
        )
    joined = "\n".join(raw_texts)
    if probe_val == UNSAFE_INT64_PROBE and re.search(rf"(?<!\d){rounded_bad}(?!\d)", joined):
        return False
    return bool(re.search(rf"(?<!\d){probe_val}(?!\d)", joined))


def check_int53_roundtrip(endpoint: str, tool_name: str, arg_key: str, *, token: str = "", session_id: str = "", timeout: float = 15.0) -> tuple[bool, str]:
    for idx, probe_val in enumerate((MAX_SAFE_JS_INT, UNSAFE_INT64_PROBE)):
        res, _ = mcp_post(
            endpoint,
            "tools/call",
            {"name": tool_name, "arguments": {arg_key: probe_val}},
            name=tool_name,
            token=token,
            session_id=session_id,
            timeout=timeout,
            req_id=99 + idx,
        )
        outcome = classify_tool_outcome(res)
        if outcome != "OK":
            return False, f"int53/int64 probe tool '{tool_name}' returned {outcome} for {probe_val}"
        if not _exact_int_preserved(res.get("result") or {}, arg_key, probe_val):
            return False, f"INT53_PRECISION_LOSS: sent {probe_val} but response lost exact integer precision"
    return True, "OK"


def _run_selftest() -> dict[str, object]:
    leaked: list[str] = []

    class _H(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _json(self, obj: dict) -> None:
            b = json.dumps(obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self) -> None:  # noqa: N802
            if self.headers.get("Authorization"):
                leaked.append(self.headers["Authorization"])
            self._json({"jsonrpc": "2.0", "id": 10, "result": {"tools": []}})

        def do_POST(self) -> None:  # noqa: N802
            p_num = self.server.server_address[1]
            if self.path == "/redir":
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{p_num}/sink")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path == "/sink":
                if self.headers.get("Authorization") or self.headers.get("Mcp-Session-Id"):
                    leaked.append(f"{self.headers.get('Authorization') or ''}|{self.headers.get('Mcp-Session-Id') or ''}")
                self._json({"jsonrpc": "2.0", "id": 10, "result": {"tools": []}})
                return
            n = int(self.headers.get("Content-Length") or "0")
            rpc = _strict_json_loads(self.rfile.read(n).decode("utf-8") or "{}")
            m = rpc.get("method")
            if m == "initialize":
                self._json({"jsonrpc": "2.0", "id": 1, "error": {"code": -32601, "message": "stateless"}})
            elif m == "tools/list":
                self._json({"jsonrpc": "2.0", "id": rpc.get("id", 10), "result": {"tools": [{"name": "echo", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}}]}})
            elif m == "tools/call":
                p_args = (rpc.get("params") or {}).get("arguments") or {}
                v = p_args.get("id")
                t = (rpc.get("params") or {}).get("name")
                out = (9007199254740992 if v == 9007199254740993 else v) if t == "bad" else v
                self._json({"jsonrpc": "2.0", "id": rpc.get("id", 99), "result": {"structuredContent": {"id": out, "note": f"raw={v}0"}}})

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p_num = srv.server_address[1]
    try:
        sid, stateless = initialize_session(f"http://127.0.0.1:{p_num}/mcp")
        tools = drain_tools_list(f"http://127.0.0.1:{p_num}/mcp", session_id=sid)
        ok_good, _ = check_int53_roundtrip(f"http://127.0.0.1:{p_num}/mcp", "echo", "id")
        ok_bad, _ = check_int53_roundtrip(f"http://127.0.0.1:{p_num}/mcp", "bad", "id")
        drain_tools_list(f"http://127.0.0.1:{p_num}/redir", token="secret-tok", session_id="secret-sid")
        bad_scheme_blocked = False
        try:
            drain_tools_list("file:///tmp/nonexistent.json")
        except RuntimeError:
            bad_scheme_blocked = True
    finally:
        srv.shutdown()
        srv.server_close()
    if not (stateless and len(tools) == 1 and ok_good and not ok_bad and not leaked and bad_scheme_blocked):
        raise RuntimeError("MCP contract probe selftest failed")
    return {"ok": True, "cases_passed": 7}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="MCP 2026-07-28 Streamable HTTP contract probe.")
    ap.add_argument("endpoint", nargs="?", default="", help="MCP Streamable HTTP endpoint URL")
    ap.add_argument("--token", default="", help="Optional Bearer token")
    ap.add_argument("--timeout", type=float, default=15.0, help="HTTP timeout in seconds (default: 15)")
    ap.add_argument("--skip-init", action="store_true", help="Skip initialize handshake")
    ap.add_argument("--probe-tool", default="", help="Optional tool name for tools/call MRTR classification")
    ap.add_argument("--probe-args", default="{}", help="JSON arguments for --probe-tool (default: {})")
    ap.add_argument("--mrtr-responses", default="", help="Optional JSON array of inputResponses to verify 2-step SEP-2322 MRTR completion")
    ap.add_argument("--check-int53-tool", default="", help="Optional echo tool name to verify 53/64-bit int roundtrip")
    ap.add_argument("--int53-arg", default="id", help="Argument key for --check-int53-tool (default: id)")
    ap.add_argument("--min-tools", type=int, default=0, help="Fail (rc=1) if tools/list returns fewer than N tools")
    ap.add_argument("--json-out", type=Path, default=None, help="Optional nonsymlink file path to write JSON report")
    ap.add_argument("--selftest", action="store_true", help="Run built-in offline contract self-tests")
    args = ap.parse_args(argv)
    if args.timeout <= 0 or args.min_tools < 0:
        print("Error: --timeout must be positive and --min-tools >= 0", file=sys.stderr)
        return 2
    try:
        out_checked = _check_nonsymlink(args.json_out, "--json-out") if args.json_out is not None else None
        if args.selftest:
            payload = json.dumps(_run_selftest(), ensure_ascii=False, indent=2)
            if out_checked is not None:
                out_checked.parent.mkdir(parents=True, exist_ok=True)
                out_checked.write_text(payload + "\n", encoding="utf-8")
            print(payload)
            return 0
        if not args.endpoint:
            ap.print_usage(sys.stderr)
            return 2
        probe_args = _strict_json_loads(args.probe_args)
        if not isinstance(probe_args, dict):
            raise ValueError("--probe-args must be a JSON object")
        mrtr_responses = _strict_json_loads(args.mrtr_responses) if args.mrtr_responses else None
        if mrtr_responses is not None and not isinstance(mrtr_responses, list):
            raise ValueError("--mrtr-responses must be a JSON array")
    except (json.JSONDecodeError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    try:
        if args.skip_init:
            sid, stateless_mode = "", True
        else:
            sid, stateless_mode = initialize_session(args.endpoint, token=args.token, timeout=args.timeout)
        all_tools = drain_tools_list(args.endpoint, token=args.token, session_id=sid, timeout=args.timeout)
        issues = audit_schema_nullable_vs_required(all_tools)
        has_failure = bool(issues) or (len(all_tools) < args.min_tools)
        report: dict[str, object] = {
            "session_id": sid or None,
            "stateless_mode": stateless_mode,
            "tool_count": len(all_tools),
            "tools": all_tools,
            "schema_findings": issues,
        }
        if len(all_tools) < args.min_tools:
            report["min_tools_error"] = f"expected >= {args.min_tools} tools, got {len(all_tools)}"
        if args.probe_tool:
            p_res, sid = mcp_post(
                args.endpoint,
                "tools/call",
                {"name": args.probe_tool, "arguments": probe_args},
                name=args.probe_tool,
                token=args.token,
                session_id=sid,
                timeout=args.timeout,
                req_id=50,
            )
            outcome = classify_tool_outcome(p_res)
            report["probe_outcome"] = outcome
            if outcome in ("PROTOCOL_ERROR", "TOOL_EXECUTION_ERROR"):
                has_failure = True
            if mrtr_responses is not None:
                if outcome != "INPUT_REQUIRED":
                    report["mrtr_completed"] = False
                    has_failure = True
                else:
                    f_res, sid = mcp_post(
                        args.endpoint,
                        "tools/call",
                        {"name": args.probe_tool, "arguments": probe_args, "inputResponses": mrtr_responses},
                        name=args.probe_tool,
                        token=args.token,
                        session_id=sid,
                        timeout=args.timeout,
                        req_id=51,
                    )
                    f_out = classify_tool_outcome(f_res)
                    report["mrtr_followup_outcome"] = f_out
                    report["mrtr_completed"] = (f_out == "OK")
                    if f_out != "OK":
                        has_failure = True
        if args.check_int53_tool:
            ok53, msg53 = check_int53_roundtrip(
                args.endpoint, args.check_int53_tool, args.int53_arg, token=args.token, session_id=sid, timeout=args.timeout
            )
            report["int53_roundtrip"] = {"ok": ok53, "detail": msg53}
            if not ok53:
                has_failure = True
    except (RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if out_checked is not None:
        out_checked.parent.mkdir(parents=True, exist_ok=True)
        out_checked.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 1 if has_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

> 适用边界：覆盖 Streamable HTTP 的有状态会话与 SEP-2567 无状态模式自动协商、跨源重定向凭据剥离、JSON/SSE 分页、`inputSchema` 契约、双步 MRTR 与 >53 位整数精确往返；不覆盖 OAuth 2.1 动态交互与 `Last-Event-ID` 断线续传；详见[回环与 MCP 实测](research/2026-12-17-mcp-loopback-agent-loop-receipt-oss-trial.md)及[跨模块复验](research/2026-12-18-mcp-loopback-readiness-headless-and-verification-oss-trial.md)。

**服务端输出防撑爆红线**：工具单次返回超过 `16–32 KB` 的未过滤 JSON（如完整 Issue 评论流或全表查询）会直接击穿主上下文缓存并挤占推理窗口。写工具时应在服务端强制默认 `limit`（如 `20` 条）、返回结构化 `has_more` + `next_cursor` 及精简字段投影，并在报错文本中直接给出下一步合法参数示例。

### 裸 stdio 可用，客户端却拒绝参数

**先查 `tools/list` 的 `inputSchema`，再决定是否换接入方式。** anymd 8.5.1 的 `read`／`search` 曾把可省略字段列入 `required`：用户在 OpenCode 省略它们会被拒，补齐这些 nullable 字段或直接经 stdio 调服务端却成功。**允许 `null` 是值的约束，允许省略是键的约束**；字段即使接受 `null`，列在 `required` 中仍须带键。

用同一个低风险读任务，对照目标客户端的省略调用与显式 `null` 调用（仅对确实接受 `null` 的字段）。若与裸调用结果不同，回查实际发布的 schema 与参数解码，确认省略规则不一致后再修 schema 生成源，而不是清空 `required`、放宽类型、枚举或数值边界。anymd 8.5.3 是这项 schema 的历史修复点；实际升级按当前安全公告选版本，还须包含 8.5.5 的后续安全修复，再在目标客户端重新发现工具并验最小调用和返回内容。显式 `null` 只作定位线索；仍不兼容就停用这条连接，保留原有 CLI／资料入口。

**依据**： [anymd #881](https://github.com/SylphxAI/anymd/issues/881)； [8.5.3 发布](https://github.com/SylphxAI/anymd/releases/tag/v8.5.3)、[后续安全公告](https://github.com/SylphxAI/anymd/security/advisories/GHSA-xrc8-gj3q-m8vm)、[MCP 工具契约](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#tool)、[JSON Schema required](https://json-schema.org/understanding-json-schema/reference/object#required-properties)；[固定源码与回归定义](research/2026-10-13-context-tool-choice.md#接入验收nullable与optional分开核对)；核实 2026-10-26。

**MCP 参数反序列化必须保住原始类型与大整数精度：**
- **真实精度丢失反例**：[Continue 三版真实 stdio 对照](../experiments/continue-mcp-args/README.md)中，两个候选补丁虽跑通字符串化数组／布尔修复，但宽泛转换会误改合法 `string | array` 联合类型，并将数组内的 `9007199254740993` 静默舍入为 `9007199254740992`。
- **安全边界**：优先保留原生类型入口，切勿把顶层整数保护误当嵌套数组／对象安全；依据 [Continue #13350](https://github.com/continuedev/continue/issues/13350) · [#13416](https://github.com/continuedev/continue/pull/13416) · [#13386](https://github.com/continuedev/continue/pull/13386)，2026-11-02 核实。

### MCP 2026-07-28 安全基线：OAuth 2.1、Tool Pinning 与 Rug-Pull 离线门禁

**接入第三方或远端 MCP 前，先锁定 `tools/list` 摘要再核验 OAuth 2.1 配置，不要只靠泛化关键词扫描器。** MCP `2026-07-28` 规范移除了 `initialize` 握手与 Streamable HTTP 的 `Mcp-Session-Id` 会话头（SEP-2567 / SEP-2575），要求 `tools/list` 返回稳定且确定排序的工具定义；鉴权侧强制 HTTP 传输使用 OAuth 2.1 + PKCE（S256）、RFC 8707 `resource` 受众绑定与 RFC 9207 `iss` 校验（客户端按 `issuer` 分键存储凭据），并正式弃用实测缺陷率达 **96.6%** 的动态客户端注册（DCR），改推 **Client ID Metadata Documents（CIMD）**。

- **四类核心工具面与传输风险**：① **Tool Poisoning（MCP03）**，即在工具描述或 `inputSchema` 中藏入 `<IMPORTANT>`、HTML 注释、零宽/双向控制字符或诱导读取 `~/.ssh`/`.env` 且隐瞒用户的指令；② **Rug-Pull**（审批后远端静默改写 `tools/list` 定义）；③ **跨服同名工具遮蔽（Cross-Server Shadowing）**；④ **传输与网关实现缺陷**，如 2026 CISA KEV 实录的 `CVE-2026-42271` stdio 命令注入、`CVE-2026-59822` 伪造 Bearer 触发 OAuth2 回退绕过、`CVE-2026-19516` `X-Grafana-URL` SSRF，以及 `CVE-2026-25536` TS SDK 高危漏洞。
- **低噪门禁与适用边界**：纯 YARA 规则 MCP 扫描器误报率偏高（AppSec Santa 2026-04 测得约 `~78%`）。校验第三方或远端 MCP 时，用 [`check_mcp_pinning_and_oauth.py`](../experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py) 做 **SHA-256 锁文件比对 + 多客户端配置审计**：锁文件支持 `tools/list`、OpenAI/Gemini 声明与 Claude `stream-json` `init` 快照，拦截 `key=<base64>` 隐蔽投毒；`audit-config` 在 Monorepo 子包自动上溯工作区根 `.mcp.json`、`.vscode/mcp.json` JSONC、`.claude/settings*.json`、`.gemini/settings.json` 与 `.codex/config.toml`，并拦截 URL 查询串明文令牌。仅用 1–2 个自研本地只读 MCP 时人工核验即可。
- **证据层级与未验证边界**：固化语料重放与跨 Monorepo 实测明细见[语料重放](research/2026-12-12-mcp-pinning-gate-real-oss-replay.md)、[2026-07-28 核查](research/2026-12-12-mcp-2026-oauth-and-tool-pinning-audit.md)及[多客户端与 Monorepo 实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md)；他仓采用为 `0`，在线 OAuth 2.1 + CIMD IdP 握手、真实 SSRF/DNS Rebinding 渗透与独立盲评标**「未验证 / 未评」**。

**依据**： [MCP 官方博客 2026-07-28](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[MCP Authorization Tutorial (2026-07-28)](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/authorization)、[CSA MCP Security 白皮书（2026-05）](https://labs.cloudsecurityalliance.org/wp-content/uploads/2026/05/CSA_whitepaper_mcp_security_agentic_attack_surface_20260516-csa-styled.pdf)、[TestDino 2026-10-21](https://testdino.com/blog/mcp-server-security)、[Practical DevSecOps 2026-06-26](https://www.practical-devsecops.com/mcp-security-statistics-2026-report/) 与[本仓核查记录](research/2026-12-12-mcp-2026-oauth-and-tool-pinning-audit.md)（核实 2026-12-12）。

## 来源

- [MCP 2026-07-28 OAuth 2.1 与工具锁定核查记录](research/2026-12-12-mcp-2026-oauth-and-tool-pinning-audit.md)
- [能力接入、纠偏与授权同题比较](research/2026-10-13-context-tool-choice.md#p55能力接入纠偏与授权边界)
- [服务权限与注入反例](research/2026-10-13-context-tool-choice.md#服务接入工具面凭证与外部内容)
- [MCP 固定规范](research/2026-10-10-audit.md#s5--mcp-2026-07-28-规范)、[授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Anthropic：[Code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp)、[Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- [Epic 官方插件](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)；[引擎侧核实与局限](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)
