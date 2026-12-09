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
- **OAuth 混用防护（`SEP-2468` / RFC 9207）**：[HTTP 授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)要求授权服务器返回 `iss` 且客户端在兑现授权码前强制校验（CIMD 推荐、DCR 兼容；stdio 仍从隔离环境变量取窄凭证，见[固定规范](research/2026-10-10-audit.md#s5--mcp-2026-07-28-规范)与 [GA 发布说明](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md)）。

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
- 🧪 当前接口拿不到状态，或只该暴露窄操作时，试仍在维护的兼容接口；已有 typed 工具有效就保留。小模型／本地模型也要验证实际调用。MCP 不是沙箱；Claude Code 的本地 MCP 进程在 Bash 沙箱外运行（[官方沙箱范围](https://code.claude.com/docs/en/sandboxing#what-runs-outside-the-sandbox)），需要进程级隔离时按[客户端安全边界](01-agents/claude-code.md)选宿主。

### 只有 shell 时，临时使用一个公开 MCP 动作

**🧪 没有原生 MCP 入口但要用已授权的公开资料工具时，可试 MCPorter 一次性调用；已有有效入口就不加这层。** 本仓用 0.16.0 匿名读取 DeepWiki 目录与正文，落盘后只提取 Search Parameters 章；[可复制命令与条件](../experiments/mcporter-public-read.md)。

临时配置关闭自动导入、隔离 HOME／XDG 并禁用 OAuth，只点名只读工具，不带入日常配置。正文近 893KB，先在代码侧选目标章；wiki 仍须回源码核实。

### 应用状态在浏览器里，不必先造后端

**✅ 先接已有状态与执行入口；🧪 当前浏览器／宿主支持时才试浏览器侧接口。** OpenAI 的 Runme 案例用 [WebMCP](https://github.com/runmedev/web/blob/4a74e79efa18d78d63930112818b560bb10a0bb3/app/src/components/WebMcp/WebMcpToolRegistrationHost.tsx) 让 Agent 操作现有 notebook，避免给静态客户端加后端；人仍审核系统与已批准资源。注册实现先查宿主入口，ExecuteCode 非只读。

入口不存在、状态回读不准或执行边界不清，就保留原应用／CLI 路径；sandbox 选项不证明隔离全链成立。Agent 可整理和执行已授权步骤，人保留资源与高后果动作的决定权。

### 成本下降，不等于多获得一种能力

**接口成本下降不等于多获得能力；原生查询已够短且成功，就不加新层。** [onlycodes 的历史对照](research/2026-10-13-context-tool-choice.md#工具接口先缩小原生查询再判断是否补接口)比较 Codex CLI 0.130.0 / GPT-5.5 的原生、受限 shell 与单一代码接口：代码接口臂的缓存调整估算成本低 19.91%、通过 140 对 139 次，但墙钟多 1.62%；只减少原生工具的 shell 臂更贵。

不用“CLI 最低、Code Mode 固定更慢／更贵”的通用排名；增加等待、失败或人工处理就缩减或撤回。研究替换工具面，成本为缓存调整估算，不能外推当前版本；权限、凭证隔离与沙箱要求不随成本结论放宽。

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

**组合服务还要实际跟随工具返回的资源链接。** [FastMCP 当前主干对照](../experiments/fastmcp-resource-receipt/README.md)中，两个 namespace 的资源目录可读，工具却返回旧 URI，客户端跟链均失败；本地整合候选才读回配置并完成两个真实代码消费。首版虽有 157 项相关测试通过，独审仍发现 raw 结果类型及子类字段丢失，补修后再验为 158 项通过并重新完成候选消费。范围是外层 stdio、内层 in-process mount；原 PR 仍 Draft、历史 CI 失败，本地候选没有托管 CI，不升级默认或读者状态。依据：[用户与维护者 #4154](https://github.com/PrefectHQ/fastmcp/issues/4154)、[既有 #4845](https://github.com/PrefectHQ/fastmcp/pull/4845)及上述实测；核实 2026-11-02。

### 升级自己维护的服务：先比较实际公布的接口

**要升级自维护的 MCP 服务时，分别启动固定基线与候选构建，比较两者公布的工具、能力和资源；再用目标客户端跑受影响的一个真实只读任务。** 不拿源码 diff、工具数量或连接成功当作兼容。Reference Servers 将 `npm run interface-diff -- --base <已核定的SHA> --server <服务名>` 接入本地和 CI；在该仓库按既有安装与验证步骤运行。差异用来选验收范围，不自动等于破坏；探测没跑成不能写“无差异”。没有自己的发布流程时，不为一次临时读任务搭门禁。

**接报告先查探测错误，再看接口差异。** 正式 `mcp-server-diff@3.0.0` 实跑官方 Memory `2.2.1` 与 `2026.7.4`：两边都公布 9 个工具、1 个资源，但有输入 schema 版本与工具注解差异；正常差异和目标进程不存在两次都退出 1，且都标 `results[].hasDifferences`。先用 `results[].error` 区分端点探测失败；同版本对照退出 0。参考仓库的包装器提示普通差异，只对端点探测错误报失败。

**退出 0 也要核目录覆盖与关键参数。** 用原比较器去掉 `-q` 看是否有列表报错，并核对两版应公布的目录；遇到 `nextCursor`，用客户端把两边都翻到末页再比较。两种 stdio 握手路径的合成对照都复现：只改第二页工具 schema，或两边的 `tools/list` 都报错，3.0.0 均退出 0，且没有 `results[].error`；同一改动放在首页才报差异。目录缺失或没读全时，验收仍未完成。若输入用 `prefixItems` 按位置约束，直接核客户端拿到的原始 schema（保留数组顺序），再验旧输入：合成对照中，比较器漏报两项换位，但旧输入在新 schema 下已不通过。

依据：[固定 CI 检查](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/.github/workflows/everything-mcp-diff.yml#L9-L40)、[本地命令与范围](https://github.com/modelcontextprotocol/servers/blob/c799c8552b0f27b7a33a7b9233773da144dddcf5/docs/quality-gate.md#L115-L135)、[维护者的实际接收记录](https://github.com/modelcontextprotocol/servers/issues/5218)、[比较器 v3.0.0 探测源码](https://github.com/SamMorrowDrums/mcp-server-diff/blob/v3.0.0/src/probe.ts)、[MCP 分页规范](https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination)、[JSON Schema 位置约束](https://json-schema.org/draft/2020-12/json-schema-core#section-10.3.1.1)。2026-11-21 在 Linux 实跑已发布接口及合成分页／列表错误／位置约束对照，未调用工具或跑整个 CI。

## 5. 在 Claude Code 中接入与撤回

**✅ 先在 `/mcp` 看已有连接；已有插件提供同一服务时不要再手工加一份。** 确有缺口再按[官方 MCP 配置](https://code.claude.com/docs/en/mcp)选择远程 HTTP 或本地 stdio。项目级 `.mcp.json` 可入库共享，但**只提交环境变量占位引用、绝不硬编码凭据**，并固定可审计的包版本（参考 [`templates/generic/.mcp.json.example`](../templates/generic/.mcp.json.example)）：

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

**撤回条件**：后续反复越权、结果不完整，或维护负担超过省下的查找，就在 `/mcp` 禁用连接，回到已有 CLI／资料。

**依据**： [官方 MCP 配置](https://code.claude.com/docs/en/mcp)、[项目审批与托管配置](https://code.claude.com/docs/en/mcp#project-server-approvals-and-workspace-trust)； 接入与撤回条件；核实 2026-10-21。

### Streamable HTTP（`2026-07-28` GA）端到端契约自检脚本

**自维护或新接入远端 HTTP MCP 服务前，先用确定性探针跑完「全分页拉取 + Schema 省略契约 + MRTR `input_required` 区分 + 53 位大整数往返」四项检查，不靠人工交互点两次算验收通过。** 依据 [MCP 2026-07-28 工具与分页规范](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#tool)与 [SEP-2243 / SEP-2322 GA 公告](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md)，下述零依赖 Python 探针可直接放入仓库 `scripts/` 或 CI 预检：

```python
#!/usr/bin/env python3
"""MCP 2026-07-28 Streamable HTTP 端到端契约探针（无第三方依赖）。"""
import json
import sys
import urllib.request

MAX_SAFE_JS_INT = (1 << 53) - 1  # 9007199254740991


def mcp_post(endpoint: str, method: str, params: dict, name: str = "", token: str = "") -> dict:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Mcp-Protocol-Version": "2026-07-28",
        "Mcp-Method": method,
    }
    if name:
        headers["Mcp-Name"] = name
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def drain_tools_list(endpoint: str, token: str = "") -> list[dict]:
    tools, cursor = [], None
    seen_cursors = set()
    while True:
        params = {"cursor": cursor} if cursor else {}
        res = mcp_post(endpoint, "tools/list", params, token=token)
        if "error" in res:
            raise RuntimeError(f"tools/list failed: {res['error']}")
        result = res.get("result", {})
        tools.extend(result.get("tools", []))
        cursor = result.get("nextCursor")
        if not cursor:
            break
        if cursor in seen_cursors:
            raise RuntimeError(f"Infinite pagination loop on cursor={cursor}")
        seen_cursors.add(cursor)
    return tools


def audit_schema_nullable_vs_required(tools: list[dict]) -> list[str]:
    findings = []
    for tool in tools:
        schema = tool.get("inputSchema") or {}
        req = set(schema.get("required") or [])
        props = schema.get("properties") or {}
        for field_name in req:
            prop = props.get(field_name) or {}
            types = prop.get("type")
            has_null = (types == "null") or (isinstance(types, list) and "null" in types)
            any_of_null = any((x.get("type") == "null") for x in (prop.get("anyOf") or []))
            if has_null or any_of_null or "default" in prop:
                findings.append(
                    f"{tool.get('name')}.{field_name}: listed in required[] despite nullable/default (triggers client omission rejection)"
                )
    return findings


def classify_tool_outcome(rpc_response: dict) -> str:
    if "error" in rpc_response:
        return "PROTOCOL_ERROR"
    result = rpc_response.get("result") or {}
    if result.get("resultType") == "input_required":
        # SEP-2322 MRTR: 服务端显式请求补充缺失字段，绝不能记为工具崩溃或盲目重试原参数
        return "INPUT_REQUIRED"
    if result.get("isError") is True:
        return "TOOL_EXECUTION_ERROR"
    return "OK"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 mcp_contract_probe.py <https://mcp.example.com/mcp>", file=sys.stderr)
        sys.exit(2)
    all_tools = drain_tools_list(sys.argv[1])
    issues = audit_schema_nullable_vs_required(all_tools)
    print(json.dumps({"tool_count": len(all_tools), "schema_findings": issues}, ensure_ascii=False, indent=2))
    sys.exit(1 if issues else 0)
```

**服务端输出防撑爆红线**：工具单次返回超过 `16–32 KB` 的未过滤 JSON（如完整 Issue 评论流或全表查询）会直接击穿主上下文缓存并挤占推理窗口。写工具时应在服务端强制默认 `limit`（如 `20` 条）、返回结构化 `has_more` + `next_cursor` 及精简字段投影，并在报错文本中直接给出下一步合法参数示例。

### 裸 stdio 可用，客户端却拒绝参数

**先查 `tools/list` 的 `inputSchema`，再决定是否换接入方式。** anymd 8.5.1 的 `read`／`search` 曾把可省略字段列入 `required`：用户在 OpenCode 省略它们会被拒，补齐这些 nullable 字段或直接经 stdio 调服务端却成功。**允许 `null` 是值的约束，允许省略是键的约束**；字段即使接受 `null`，列在 `required` 中仍须带键。

用同一个低风险读任务，对照目标客户端的省略调用与显式 `null` 调用（仅对确实接受 `null` 的字段）。若与裸调用结果不同，回查实际发布的 schema 与参数解码，确认省略规则不一致后再修 schema 生成源，而不是清空 `required`、放宽类型、枚举或数值边界。anymd 8.5.3 是这项 schema 的历史修复点；实际升级按当前安全公告选版本，还须包含 8.5.5 的后续安全修复，再在目标客户端重新发现工具并验最小调用和返回内容。显式 `null` 只作定位线索；仍不兼容就停用这条连接，保留原有 CLI／资料入口。

**依据**： [anymd #881](https://github.com/SylphxAI/anymd/issues/881)； [8.5.3 发布](https://github.com/SylphxAI/anymd/releases/tag/v8.5.3)、[后续安全公告](https://github.com/SylphxAI/anymd/security/advisories/GHSA-xrc8-gj3q-m8vm)、[MCP 工具契约](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#tool)、[JSON Schema required](https://json-schema.org/understanding-json-schema/reference/object#required-properties)；[固定源码与回归定义](research/2026-10-13-context-tool-choice.md#接入验收nullable与optional分开核对)；核实 2026-10-26。

**MCP 参数反序列化必须保住原始类型与大整数精度：**
- **真实精度丢失反例**：[Continue 三版真实 stdio 对照](../experiments/continue-mcp-args/README.md)中，两个候选补丁虽跑通字符串化数组／布尔修复，但宽泛转换会误改合法 `string | array` 联合类型，并将数组内的 `9007199254740993` 静默舍入为 `9007199254740992`。
- **安全边界**：优先保留原生类型入口，切勿把顶层整数保护误当嵌套数组／对象安全（依据：[Continue #13350](https://github.com/continuedev/continue/issues/13350) · [#13416](https://github.com/continuedev/continue/pull/13416) · [#13386](https://github.com/continuedev/continue/pull/13386)，2026-11-02 核实）。

## 来源

- [能力接入、纠偏与授权同题比较](research/2026-10-13-context-tool-choice.md#p55能力接入纠偏与授权边界)
- [服务权限与注入反例](research/2026-10-13-context-tool-choice.md#服务接入工具面凭证与外部内容)
- [MCP 固定规范](research/2026-10-10-audit.md#s5--mcp-2026-07-28-规范)、[授权规范](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Anthropic：[Code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp)、[Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
- [Epic 官方插件](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin)；[引擎侧核实与局限](../domains/game-dev/01-engine-integration.md#22-unreal几百个工具藏在工具搜索后面)
