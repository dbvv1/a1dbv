# MCP Tool Pinning & OAuth 2.1 (2026-07-28) Offline Gate

零依赖 Python 3 标准库离线安全门禁，用于落实现代 MCP（`2026-07-28` 规范）的两道本地/CI 前置防线：

1. **Tool Pinning / Rug-Pull / Tool Poisoning（MCP03）/ 跨服同名遮蔽核查**：对 `tools/list` JSON 快照生成规范化 SHA-256 锁文件，精确拦截批准后静默改写描述或 Schema 的 Rug-Pull 变更、隐藏指令标签/零宽与双向控制字符/机密外泄诱导，以及多 MCP 服务器间的同名工具遮蔽；同时刻意避免宽泛 YARA 关键词导致的 ~78% 高误报噪声。
2. **OAuth 2.1 与传输配置静态审计**：对照 MCP `2026-07-28` 规范与 2026 年真实高危漏洞（`CVE-2026-42271`、`CVE-2026-59822`、`CVE-2026-19516`），静态拦除非 `localhost` HTTP 绑定、缺失 `Host` 头校验、遗留 `Mcp-Session-Id`、已弃用的动态客户端注册（DCR）、缺失 PKCE / RFC 8707 `resource` / RFC 9207 `iss` 校验、明文 Bearer 令牌、无白名单动态上游 URL 头与裸 Shell stdio 调用。

完整一手规范与漏洞研究见 [`docs/research/2026-12-12-mcp-2026-oauth-and-tool-pinning-audit.md`](../../docs/research/2026-12-12-mcp-2026-oauth-and-tool-pinning-audit.md)，真实开源语料改前/改后重放与校准证据见 [`docs/research/2026-12-12-mcp-pinning-gate-real-oss-replay.md`](../../docs/research/2026-12-12-mcp-pinning-gate-real-oss-replay.md)，跨三座开源仓工作树与 Codex TOML／OpenAI／Gemini 工具声明联动实测见 [`docs/research/2026-12-17-sandbox-egress-mcp-pinning-and-rules-backdoor-oss-trial.md`](../../docs/research/2026-12-17-sandbox-egress-mcp-pinning-and-rules-backdoor-oss-trial.md)。

## 快速命令

```bash
# 1. 运行内置 32 项无 assert 自测（常规与 python -O 均可，支持 --json）
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --selftest --json
python3 -O experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --selftest --json

# 2. 重放 28 份固化开源 MCP 语料与对抗用例（对照 baseline_r35 vs calibrated）
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --replay-oss

# 3. 运行离线合成演练（干净快照 vs 投毒/Rug-Pull/遮蔽快照，合规 vs 违规 OAuth 配置）
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --demo-synthetic

# 4. 为 tools/list、OpenAI/Gemini 工具声明或 Claude Code stream-json init 快照生成 SHA-256 锁文件
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py pin tools_snapshot.json --out mcp-tools.lock.json

# 5. 校验当前快照（锁定比对 + 投毒/遮蔽/key=<base64> 隐蔽载荷扫描，支持前置或后置 --json / --json-out）
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --json verify current_snapshot.json --lock mcp-tools.lock.json

# 6. 静态审计单份 MCP 配置或 Monorepo 子包目录（默认自动回溯祖先根 .mcp.json / .vscode / .claude/settings*.json / .gemini/settings.json / .codex）
python3 experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py --json audit-config packages/core
```

## 适用边界（含「未验证」说明）

- **已覆盖**：离线 `tools/list` 及 OpenAI `tools[*].function`／Gemini `tools[*].functionDeclarations`（含 `title`/`outputSchema`/`$defs`/`enum`/`examples` 与 UTF-8 BOM）SHA-256 锁定与漂移比对、高精度 Tool Poisoning 与跨服同名遮蔽检测、MCP 客户端/服务端配置静态审计（含 `.vscode/mcp.json` JSONC、Codex `.codex/config.toml` `[mcp_servers.*]`、目录级自动发现与软链／NTFS 联接点越界阻断），以及 28 份离线固化语料重放与 3 座外部开源仓工作树串联实测（**他仓采用 = 0**；2026-12-17 扩展未经新独立盲评，标**未评**）。
- **未验证**：真实远端 MCP 服务器的在线 OAuth 2.1 + CIMD + RFC 8707/9207 握手与令牌自省流程、线上环境的真实 SSRF/DNS Rebinding 渗透测试、以及外部仓库真实采纳（**他仓采用 = 0**）。
