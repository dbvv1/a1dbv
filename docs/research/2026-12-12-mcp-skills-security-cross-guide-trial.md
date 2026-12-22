# 2026-12-12 跨指引实测：MCP Streamable HTTP、Agent Skills 与回环安全探针串联（04 + 05 + 10）

**结论**：将 [`docs/04-mcp.md`](../04-mcp.md)（`mcp_contract_probe.py`）、[`docs/05-skills-and-plugins.md`](../05-skills-and-plugins.md)（`check_skills.py`）与 [`docs/10-security.md`](../10-security.md)（`probe_loopback_security.py`）串联在真实本地 Streamable HTTP MCP 服务端与多目录项目 Skill 上时，原样指引仅通过 **1/10**（任务一 `0/6`、任务二 `1/4`，耗时 `2.275s`），暴露 6 类高危跨指引断层（最严重为 `GET /mcp` 返回 `405` 时 `10` 漏报 `POST /mcp` DNS 重绑定漏洞，以及 `04` 漏发 `notifications/initialized` 导致严格服务端 `-32002` 拒绝）。
**改法**：不新增独立检查器，直接将修复回写至三篇实际读者入口；修改后两项任务在常规 Python 与 `python -O` 模式下均达到 **10/10**（`2.696s` / `2.611s`，`0` 次返工）。
**证据口径**：本地真实 TCP 回环 `http.server` Streamable HTTP MCP 服务端 + 临时多目录项目 `.claude/skills` / `.agents/skills` 实测；**真实线上远程 OAuth 2.1/CIMD 服务端、外部宿主（Claude Code / Codex）实时加载与他仓采用（`0`）未验证，独立盲评未评（`UNREVIEWED`）**。

## 1. 修改前失败路径与根因（`1/10`）

直接逐字提取三篇文档的 Python 代码块到仓库外临时目录，由独立子进程执行任务一（未加固严格 MCP 服务端 + 跨宿主 Skill 目录，6 项）与任务二（已加固服务端 + 边界条件，4 项）：

| 编号 | 跨指引环节 | 修改前结果 | 真实失败根因 |
|---|---|---|---|
| `T1.1` | `04` 握手严格 MCP 服务端 | **FAIL**（`rc=2`, `-32002 Server not initialized`） | `initialize_session` 未发送 `notifications/initialized`，严格遵循 MCP 协议的服务端拒绝 `tools/list` |
| `T1.2` | `04` 嵌套 Schema 审计 | **FAIL**（未检出 `search_issues.filter.cursor`） | `audit_schema_nullable_vs_required` 仅检查顶层 `inputSchema.properties`，漏检嵌套对象/`$defs`/`items` |
| `T1.3` | `04` → `10` 复用端点 URL | **FAIL**（`rc=2`, `invalid port 'http://127.0.0.1:.../mcp'`） | `10` 仅接受 `<port> [path]`，无法直接消费 `04` 与 `.mcp.json` 中的回环端点 URL |
| `T1.4` | `10` 测 `POST /mcp` DNS 重绑定 | **FAIL**（误报 `vulnerable: false`, `rc=0`） | DNS 重绑定探针仅发 `GET`，真实 MCP 服务端禁 `GET` 返回 `405` 导致 `POST /mcp` 伪造 `Host` 漏洞被完全漏报 |
| `T1.5` | `10` 测跨站 `POST` RPC | **FAIL**（服务端返回 `HTTP 406` 掩盖缺失 `Origin` 校验） | `cross_origin_post_rpc` 未带 `Accept: application/json, text/event-stream` 与 `Mcp-Protocol-Version`，触发内容协商 `406` 假安全 |
| `T1.6` | `05` 校验多目录跨宿主 Skills | **FAIL**（不支持 `--repo`、行内反引号误报、漏报同名冲突） | 仅剥离围栏代码块未剥离行内 `` `...` ``，缺少 `--repo`，且未检测 `.claude/skills` 与 `.agents/skills` 同名 Skill 覆盖冲突 |
| `T2.1` | 已加固 MCP 服务端双探针 | **FAIL**（`04`/`10` 均 `rc=2`） | 受 `T1.1` 握手失败与 `T1.3` URL 不兼容连带失败 |
| `T2.2` | 非严格服务端 `405` 兼容 + 空工具门禁 | **FAIL**（`rc=2` 未知参数 `--min-tools`） | 缺少 `--min-tools` 防止空 `tools/list` 静默通过 |
| `T2.3` | `10` 拒绝非回环远程 URL | **FAIL**（仅报 `invalid port`） | 缺少显式回环主机白名单校验 |
| `T2.4` | `05` 真实断链与越界链接拦截 | PASS | 既有目录逃逸与缺失文件拦截有效 |

## 2. 回写实际读者入口的改法

- **`docs/04-mcp.md`**：新增 `mcp_notify` 在 `initialize` 后发送 `notifications/initialized`（并兼容 `202`/`204`/`404`/`405`）；将 `audit_schema_nullable_vs_required` 升级为递归遍历嵌套 `properties`/`items`/`$defs`/`definitions`/`anyOf`/`oneOf`/`allOf`；新增 `--min-tools`（校验 `>= 0`）。
- **`docs/05-skills-and-plugins.md`**：剥离行内反引号代码后再扫 Markdown 链接消除示例误报；新增 `--repo <dir>` 扫描 `<repo>/.claude/skills` 与 `<repo>/.agents/skills`；对跨目录同名 Skill 追加 `portability_notes` 覆盖冲突提示。
- **`docs/10-security.md`**：新增 `_parse_target` 同时支持 `<port> [path]` 与 `http://127.0.0.1|localhost|[::1]:<port>/path`（非回环主机 `rc=2` 失败闭合）；补齐 `POST` 方向 `dns_rebinding_post_forged_host` / `dns_rebinding_post_prefix_bypass` 并在 `POST` 探针中携带 `Accept: application/json, text/event-stream` 与 `Mcp-Protocol-Version: 2026-07-28`。

## 3. 修改后复测与适用边界

- **复测结果**：常规 Python `10/10`（`2.696s`）、`python -O` `10/10`（`2.611s`），`0` 次返工；已加固 MCP 服务端下 `04` 与 `10` 均返回 `rc=0`（零误报），未加固服务端下 `10` 检出全部 3 项 `POST` 漏洞（伪造 Host、前缀伪造 Host、跨站 Origin），非回环 URL `https://evil.example.com/mcp` 返回 `rc=2` 失败闭合。
- **适用边界**：适用于本地自建或调试中的 Streamable HTTP MCP 服务端与仓库内 `.claude/skills` / `.agents/skills` 离线验收；**不替代**线上 OAuth 2.1/CIMD 授权流审计、TLS 证书链验证、真实浏览器环境 CSRF/CSWSH 演练或外部宿主（Claude Code / Codex）运行时加载测试（上述各项均标为**未验证**，独立盲评 **未评**，他仓采用 `0`）。
