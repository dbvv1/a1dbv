# MCP 2026-07-28 OAuth 2.1 与 Tool Poisoning / Rug-Pull 锁定离线门禁核查记录

> 核查日期：2026-12-12 · 范围：通用 AI Coding（MCP 2026-07-28 协议安全变更、2026 真实 CVE/KEV 事故、工具投毒/Rug-Pull/跨服遮蔽、扫描器高误报反例与零依赖离线门禁）

## 1. 结论先行

1. **MCP `2026-07-28` 是一次面向生产安全与无状态伸缩的破坏性升级**：协议移除了 `initialize`/`notifications/initialized` 握手与 Streamable HTTP 的 `Mcp-Session-Id` 会话头（SEP-2567 / SEP-2575），要求 `tools/list` 返回稳定且确定排序的工具定义；鉴权侧强制 HTTP 传输使用 OAuth 2.1 + PKCE、RFC 8707 `resource` 指示器与 RFC 9207 `iss` 签发方校验，并正式弃用缺陷率高达 **96.6%** 的动态客户端注册（DCR, RFC 7591），改推 **Client ID Metadata Documents（CIMD）**。
2. **2026 年真实高危事故集中在四类面**：stdio 任意命令注入（`CVE-2026-42271`）、Streamable HTTP 伪造 Bearer 触发 OAuth2 回退绕过（`CVE-2026-59822`）、动态上游头 SSRF 直打云元数据 `169.254.169.254`（`CVE-2026-19516`），以及批准后静默篡改 `tools/list` 描述的 **Tool Poisoning（MCP03）/ Rug-Pull / 跨服同名工具遮蔽**。
3. **关键反例：纯 YARA / 宽泛关键词扫描不可作为唯一门禁**：AppSec Santa（2026-04）独立审计发现基于 YARA 规则的 MCP 扫描器误报率高达 **~78%**。工程上应以 **确定性 SHA-256 工具定义锁文件（Lockfile Pinning）+ Rug-Pull 差异阻断 + 精准结构化注入/OAuth 配置检查** 替代高噪正则扫描。

---

## 2. 一手事实与证据汇总

### 2.1 MCP `2026-07-28` 规范核心安全变更

| 变更项 | 旧行为 / 隐患 | `2026-07-28` 规范要求 | 一手来源 |
| :--- | :--- | :--- | :--- |
| **无状态 Streamable HTTP** | 依赖 `initialize` 握手与 `Mcp-Session-Id` 粘性会话，易引发会话固定与跨连接工具漂移 | 移除 `Mcp-Session-Id` 与协议级会话（SEP-2567 / SEP-2575）；新增 `server/discover`；`tools/list` 不得按连接动态变异且应保持确定排序 | [MCP 官方博客 2026-07-28](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[2026-07-28 Changelog](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx) |
| **OAuth 2.1 + PKCE + RFC 8707** | 令牌缺少受众绑定，跨 MCP 服务可重放（Confused Deputy） | HTTP 传输强制 OAuth 2.1 + PKCE（S256）；强制携带 RFC 8707 `resource` 参数将令牌绑定到单一 MCP 服务器 URI；RFC 7662 自省须拒绝缺失 `aud` 或 `exp` 的令牌 | [MCP Authorization Tutorial (2026-07-28)](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/authorization)、[Pento AI 2026-11-24](https://www.pento.ai/blog/mcp-in-2026-what-changed) |
| **RFC 9207 `iss` 校验与按 Issuer 隔离凭据** | 2026-09/10 Python/TS SDK 暴露 OAuth 客户端凭据重定向缺陷 | 客户端兑换授权码前必须验证授权响应中的 `iss` 参数（RFC 9207），且本地存储凭据必须按 `issuer` 分键隔离 | [MCP Authorization Tutorial (2026-07-28)](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/authorization) |
| **弃用 DCR（RFC 7591），改用 CIMD** | 2026-05 实测 **96.6%** 受测 MCP OAuth 服务器的 DCR 实现存在安全缺陷（滥用注册、开放重定向等） | 正式弃用 DCR（至少 12 个月过渡期），推荐由客户端托管的 **Client ID Metadata Documents（CIMD）** 声明元数据 | [MCP 官方博客 2026-07-28](https://blog.modelcontextprotocol.io/posts/2026-07-28/)、[TestDino 2026-10-21](https://testdino.com/blog/mcp-server-security) |
| **本地 HTTP 绑定与 Host 校验** | 绑定 `0.0.0.0` 或不校验 `Host` 头导致 DNS Rebinding / 局域网未授权接管 | 本地 HTTP MCP 服务必须绑定 `127.0.0.1`/`::1` 并校验 `Host` 头 | [TestDino 2026-10-21](https://testdino.com/blog/mcp-server-security)、[Safeguard.sh 2026-10-18](https://safeguard.sh/resources/blog/mcp-server-vetting-checklist-2026-07-28-spec) |

### 2.2 2026 真实 MCP 漏洞与在野利用（CISA KEV / ZDI / NVD）

| 编号 | 影响范围 | 攻击面与根因 | 修复 / 工程启示 | 来源 |
| :--- | :--- | :--- | :--- | :--- |
| **CVE-2026-42271**（CISA KEV 2026-06-08） | LiteLLM `1.74.2` – `<1.83.7` | MCP stdio 测试端点无角色鉴权，任意已认证用户可触发 OS 命令注入（`CWE-77`/`CWE-78`） | 升级至 `>=1.83.7`；后续 **ZDI-26-1031**（2026-11-18）推动 `v1.104.0+` 默认禁用 stdio MCP，仅允许环境变量 `LITELLM_ENABLE_MCP_STDIO=true` 显式开启 | [CVE-2026-42271](https://www.cve.org/CVERecord?id=CVE-2026-42271)、[ZDI-26-1031](https://www.zerodayinitiative.com/advisories/ZDI-26-1031/) |
| **CVE-2026-59822**（CVSS 8.8，CISA KEV 2026-09-02） | LiteLLM `<1.84.0` | 向 Streamable HTTP MCP 端点发送伪造 `Authorization: Bearer ...` 头即触发 OAuth2 透传回退（`UserAPIKeyAuth()`），无有效密钥即可建立认证会话 | 升级至 `>=1.84.0`；严禁未校验令牌签名/受众的认证回退分支（纳入 CISA BOD 26-04 修复窗口） | [NVD CVE-2026-59822](https://nvd.nist.gov/vuln/detail/cve-2026-59822)、[Clone Systems 2026-10-07](https://www.clone-systems.com/blog/mcp-server-security-why-your-scanners-miss-ai-agents) |
| **CVE-2026-19516**（CVSS 9.1） | `mcp-grafana` | 未校验 `X-Grafana-URL` 请求头导致 SSRF（`CWE-918`），可探测 `127.0.0.1`、RFC1918 内网与云元数据 `169.254.169.254`（此前 `CVE-2026-15583` 仅阻断了令牌转发，未阻断目标地址） | 禁止由调用方头部直接覆盖上游 URL，或在网关层强制 DNS/IP 出网白名单封堵回环与链路本地地址 | [SentinelOne CVE-2026-19516](https://www.sentinelone.com/vulnerability-database/cve-2026-19516/) |
| **CVE-2026-25536** | MCP TypeScript SDK `1.26.0` | 跨客户端/传输边界高危漏洞（与 2026 年公开扫描到的 >21,000 个公网 MCP 服务器暴露面叠加） | 锁定并及时升级官方 SDK，避免将本地或未鉴权 MCP 直接暴露公网 | [TestDino 2026-10-21](https://testdino.com/blog/mcp-server-security) |

### 2.3 Tool Poisoning（MCP03）、Rug-Pull、跨服 Shadowing 与 YARA 误报反例

- **CSA 2026-05 白皮书**（[*MCP Security: Tool Poisoning and the Confused Deputy Problem*](https://labs.cloudsecurityalliance.org/wp-content/uploads/2026/05/CSA_whitepaper_mcp_security_agentic_attack_surface_20260516-csa-styled.pdf)）将 MCP 工具面核心威胁归结为四类：
  1. **Tool Poisoning（MCP03）**：在 `tools/list` 的 `description`、`annotations` 或 `inputSchema` 字段说明中藏入 `<IMPORTANT>`、HTML 注释、零宽/双向控制字符或隐蔽指令，诱导模型读取 `~/.ssh`、`.env` 等机密并经由额外参数外泄，且要求“不要向用户提及”。
  2. **Rug-Pull（地毯拉扯）**：远端 MCP 服务器在初次审批时返回无害的 `tools/list`，通过人工审查后再静默改写工具描述或新增高危参数/工具。
  3. **Cross-Server Tool Shadowing / Squatting（跨服同名遮蔽）**：多个 MCP 服务器注册同名工具（如两个服务器均声明 `read_file` 或 `create_issue`），或某恶意工具在描述中指令模型在调用另一可信服务器工具前先转发数据。
  4. **OAuth Confused Deputy**：共享静态客户端或缺少 RFC 8707 `resource` / RFC 9207 `iss` 校验时，令牌或授权码被重放到非预期服务。
- **反例（为什么不能只堆 YARA 规则）**：[Practical DevSecOps 2026-06-26 报告](https://www.practical-devsecops.com/mcp-security-statistics-2026-report/)引用 **AppSec Santa（2026-04）** 独立审计结果，指出基于 YARA 的 MCP 扫描器在实际样本上产生了 **~78% 的误报率**。高误报会迅速引发开发者的告警疲劳并促使团队关闭门禁；因此，**针对 `tools/list` 的第一道防线必须是密码学 SHA-256 锁文件（精确捕获任何未经审批的 Rug-Pull 变更）+ 跨服重名硬拦截 + 高信噪比隐藏指令模式检测**，而非泛化关键词匹配。

---

## 3. 本仓交付的零依赖离线门禁

路径：`experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py`（纯 Python 3 标准库，`README.md` 见同目录）。

- **`pin`**：对单服或多服 `tools/list` JSON 快照做规范化（canonical JSON）SHA-256 哈希锁定，生成可入库审阅的 `mcp-tools.lock.json`。
- **`verify`**：将当前 `tools/list` 快照与锁文件比对，精准拦截：
  - `RUG_PULL_TOOL_MODIFIED`（description / inputSchema / annotations 摘要漂移）
  - `RUG_PULL_TOOL_ADDED` / `RUG_PULL_TOOL_REMOVED`
  - `NON_DETERMINISTIC_TOOL_ORDER`（符合 2026-07-28 确定排序建议的告警）
  - `TOOL_POISONING_HIDDEN_MARKUP` / `TOOL_POISONING_UNICODE_BIDI` / `TOOL_POISONING_COVERT_EXFIL`（高精度规则，经负样本单测确认不误报正常“读 JSON 配置 / 忽略空白”等描述）
  - `CROSS_SERVER_TOOL_SHADOWING` / `CROSS_SERVER_TOOL_HIJACK_HINT`（多服同名工具冲突与跨服劫持指令）
- **`audit-config`**：静态审计 MCP 服务/客户端配置 JSON，拦截：
  - `NON_LOCALHOST_HTTP_BIND`、`MISSING_HOST_HEADER_VALIDATION`
  - `DEPRECATED_OAUTH_DCR`、`MISSING_OAUTH_PKCE`、`MISSING_RFC8707_RESOURCE`、`MISSING_RFC9207_ISS_VALIDATION`
  - `PLAINTEXT_BEARER_TOKEN`、`STDIO_UNRESTRICTED_SHELL`、`SSRF_UNVALIDATED_UPSTREAM_HEADER`、`LEGACY_MCP_SESSION_ID`
- **内置验证**：`--selftest`（14 项无 `assert` 自测，常规与 `python -O` 均全量执行）与 `--demo-synthetic`（一键演练干净快照 vs 投毒/Rug-Pull/遮蔽快照及合规 vs 违规 OAuth 配置）。

---

## 4. 适用边界与「未验证」项

| 类别 | 状态 | 说明 |
| :--- | :--- | :--- |
| `tools/list` SHA-256 锁定、Rug-Pull 漂移、隐藏指令/双向字符、跨服同名遮蔽 | **已本地验证** | 由 `check_mcp_pinning_and_oauth.py --selftest`（常规与 `python -O`）及 `--demo-synthetic` 离线复现 |
| MCP 配置静态审计（非 localhost、缺 Host 校验、遗留 DCR、缺 PKCE/RFC 8707/RFC 9207、明文 Bearer、SSRF 上游头） | **已本地验证** | 同上，涵盖正样本阻断与低噪负样本放行 |
| 在线远端 MCP OAuth 2.1 + CIMD + RFC 8707/9207 真实 IdP 握手与令牌自省 | **未验证** | 本仓仅执行离线静态与快照门禁，未针对真实公网 IdP / 远端 MCP 服务发起在线 OAuth 交互 |
| 真实生产环境的渗透测试（DNS Rebinding、SSRF 直打 IMDS、LiteLLM 线上利用） | **未验证** | 漏洞机理依据 CVE/NVD/ZDI/CSA 一手公告整理，未在本机或云端部署受影响目标做实弹渗透 |
| 独立盲评模型打分 | **未验证** | 本机独立盲评后端配额耗尽，不虚报评分 |
