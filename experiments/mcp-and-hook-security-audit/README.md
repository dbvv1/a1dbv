# MCP 上下文税与 Hook／沙箱安全边界离线审计实验

> 纯 Python 3 标准库、零外部依赖、不发起网络请求、不执行真实攻击。对应一手研究记录：[`docs/research/2026-12-12-mcp-cli-and-hook-security-audit.md`](../../docs/research/2026-12-12-mcp-cli-and-hook-security-audit.md) 与三仓跨模块实测 [`docs/research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md`](../../docs/research/2026-12-17-mcp-hook-wave-recovery-and-reconcile-oss-trial.md)。

## 解决什么问题

1. **量化 MCP 常驻上下文税与 `ENABLE_TOOL_SEARCH` 盲区**：复算 Apidog 2026-11-16 实测的 4 个常用 MCP（66 工具 / 11,923 tokens）vs 窄 MCP（3 工具 / 291 tokens）vs CLI Skill frontmatter（112 tokens），并检验“200k 窗口下 11,923 tokens 低于 `auto` 10% 阈值（20k）导致未触发延迟加载、却已越过 30–50 工具选型退化线”的真实盲区，以及 `alwaysLoad: true` 绕过延迟的影响；同时兼容 MCP `tools/list`、OpenAI `tools[*].function` 与 Gemini `tools[*].functionDeclarations`（含 UTF-8 BOM / JSONC）。
2. **离线静态审计多宿主 Hook、权限、MCP 配置与第三方沙箱 Kit（`--enforce` fail-closed 退出码契约）**：
   - 多宿主配置扫描：覆盖 `.mcp.json`、`.vscode/mcp.json`（JSONC 注释与尾逗号）、`.claude/settings*.json`、`.cursor/hooks.json`、`.codex/config.toml`、`.codex/hooks.json` 与 `.gemini/settings*.json`，并对越界符号链接／Windows NTFS 目录联接返回 `PATH_ESCAPE`（退出码 `2`）；
   - Hook fail-open：检出 `failClosed: false`、同步安全类 `PreToolUse` / `PermissionRequest` / `BeforeTool` 缺失 `onFailure: "block"` 与 `timeout`；
   - 状态与权限泄露：检出误入仓库的 `settings.local.json`、`Bash(*)`、`vsce publish`/`npm publish` 放行、子命令前通配符与内联凭据参数；
   - Codex 沙箱缺口：检出 `.codex/config.toml` 中 `danger-full-access` / `approval_policy = "never"` 及未钉版本的 stdio `mcp_servers`；
   - Docker Sandboxes `CVE-2026-136998` 模式（`--audit-kit` + `--approved-domains`）：检出未钉死 40 位 commit SHA 的可变 ref、全局凭据作用域、`inject` 域名漂移与未批准的 `permissions.network.allow` 扩张；
   - MCP 元数据与启动链投毒：检出 `npx`/`uvx` 未钉版本、`python -c`/`node -e` 行内执行、`NODE_OPTIONS`/`LD_PRELOAD` 等危险环境注入、硬编码凭据（`${env:...}`/`${input:...}` 零误报），并递归扫描工具 Schema 检出隐形 Unicode、Markdown 图片外泄、Base64 隐藏注入、跨服劫持与免确认窃取令牌诱导。

## 如何复跑

```bash
python -B experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py \
  --selftest \
  --audit-repo . \
  --json-out experiments/mcp-and-hook-security-audit/results.json
```

作为切片或提交前阻断门禁运行（检出违规退 `1`，输入／越界错误退 `2`，全绿退 `0`）：

```bash
python -B experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py \
  --audit-repo . \
  --enforce \
  --json

python -B experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py \
  --audit-kit path/to/kit.json \
  --approved-domains api.anthropic.com \
  --enforce \
  --json
```

## 回归自测覆盖（32 项，零 `assert`，常规与 `python -B -O` 均全量执行）

- `T01–T18`：4 服 66 工具 `auto` 10% 盲区、`alwaysLoad`、Hook fail-open / `async`、`settings.local.json`、`CVE-2026-136998`、VS Code JSONC `servers`、Unicode Tag 走私、Schema 元数据藏毒、图片外泄／Base64／跨服劫持、`python -c`／`NODE_OPTIONS`、硬编码凭据与缺失输入非零退出。
- `T19–T32`：UTF-8 BOM + JSONC 注释／尾逗号解析、`.codex/config.toml` 与 `.codex/hooks.json` 审计、`.gemini/settings.json` `BeforeTool` 与 MCP 扫描、OpenAI `tools[*].function` 与 Gemini `functionDeclarations` 解包、`--audit-kit` + `--approved-domains` CLI 阻断、Monorepo 子包上溯祖先根配置（`--no-git-root` 局部隔离）、OAuth 2.1 URL 查询串/userinfo 明文凭据（`MCP_URL_CREDENTIAL_EXPOSURE`）、无填充 RFC 4648 Base64url 工具元数据注入及根/子目录越界联接 `PATH_ESCAPE`（退出码 `2`）。

## 边界说明（未验证项）

- 已完成 28 份真实开源／对抗 MCP 语料校准，并在 `svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1`、`bottle@4bf4816`、`Python-Markdown@748c156` 与 `oil-ui@6abfc51` 隔离工作树串接 `docs/07` `run_isolated_slice.sh` 等未改下游门禁完成端到端实测（见 [`docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md`](../../docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)）；**他仓采用 = 0，独立盲评未评**。
- 本脚本为**离线静态审计与确定性计算**；闭源 CLI（Claude Code / Codex / Cursor）在真实在线会话中的实际 token 计费、Hook 运行态拦截与沙箱行为均标为 **「未验证」**，请读者在目标版本与无秘密隔离目录内另行实测。
