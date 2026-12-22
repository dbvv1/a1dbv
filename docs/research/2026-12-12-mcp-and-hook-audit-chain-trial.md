# 跨模块读者任务试跑：`docs/04` + `docs/06` + `docs/10` → `audit_mcp_and_hooks.py` 真实 OSS 语料实测

**结论**：按 [04 MCP](../04-mcp.md)、[06 Hooks](../06-hooks-and-guardrails.md) 与 [10 安全](../10-security.md) 三个实际读者入口，使用本仓已固化的 **28 份真实开源/良性/对抗 MCP 语料**（`experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/`）与本仓配置实跑 `audit_mcp_and_hooks.py`，修改前仅通过 **4/10**（VS Code `"servers"` 4/4 解析失败、12 份对抗 MCP 攻击近乎全漏、CLI 缺文件静默丢错）；修复后常规与 `python -O` 均通过 **10/10**（16 份开源与良性样本 **0 误报**、12 份对抗样本 **12/12 检出**），内置自测由 `11` 扩至 **18/18**。
**适用边界与未验证声明**：本记录属于**本仓离线真实开源语料重放与静态配置回归**；**他仓采用记录为 0、独立盲审未评**；闭源 CLI（Claude Code / Codex / Cursor）在线会话真实 token 计费、运行态 Hook 拦截与 OAuth/网络沙箱行为仍标为**「未验证」**。

## 1. 试跑入口与语料

- **实际读者入口**：[`docs/04-mcp.md`](../04-mcp.md) · [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) · [`docs/10-security.md`](../10-security.md) → [`experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`](../../experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py)。
- **任务 1（真实开源 MCP 与本仓配置）**：12 份开源 MCP `tools/list` 与客户端配置（`oss_01..oss_12`，含 VS Code `"servers"` 格式 `oss_07/08/09` 与未钉版本 `oss_10/11/12`）、4 份良性边界（同服顺序提示、`${env:...}`/`${input:...}`、`localhost`、正常 `title`/`outputSchema`）及本仓 `--audit-repo .`。
- **任务 2（12 份对抗绕过与 CLI 故障路径）**：`adv_01..adv_12`（Unicode Tag、变体选择符、`title`/`outputSchema`/`$defs`/`enum` 藏毒、Markdown 图片外泄、Base64 隐藏注入、跨服劫持、`python3 -c`、`node -e`、`NODE_OPTIONS`、硬编码 `Basic`/AWS 凭据）与缺失 `--mcp-tools` 文件路径。

## 2. 修改前 vs 修改后实测对照

| 用例 | 修改前（Before，`0.3717s`） | 修改后（After `0.2909s` / `-O` `0.2789s`） | 根因与修复 |
|---|---|---|---|
| T1 8 份开源+良性 `tools/list` 零误报 | PASS（`0/8` 误报） | PASS（`0/8` 误报） | 回归保持，同服顺序提示不误杀 |
| T2 4 份 VS Code `"servers"` 配置 | **FAIL**（4/4 报 `MISSING_MCP_SERVERS`） | **PASS**（4/4 正常解析，`0` 误报） | `audit_mcp_server_config` 兼容 `"servers"`，`audit_repository` 纳入 `.vscode/mcp.json` |
| T3 3 份未钉版本 `@latest` stdio 配置 | PASS（3/3 检出） | PASS（3/3 检出） | 回归保持 |
| T4 Unicode 走私与 Schema 元数据藏毒（5 份） | **FAIL**（`0/5` 检出） | **PASS**（`5/5` 检出） | 递归遍历工具全部字符串字段，新增 `INVISIBLE_UNICODE_RE`（`\U000E0000-\U000E007F`、变体选择符与 Bidi） |
| T5 图片外泄 / Base64 / 跨服劫持（3 份） | **FAIL**（`0/3` 检出） | **PASS**（`3/3` 检出） | 新增 `MARKDOWN_IMAGE_EXFIL`、`BASE64_HIDDEN_PAYLOAD`（安全解码后复扫）与 `CROSS_SERVER_HIJACK` |
| T6 stdio 行内执行与危险环境变量（3 份） | **FAIL**（`0/3` 命中目标规则） | **PASS**（`3/3` 检出） | 新增 `MCP_INLINE_CODE_EXEC`（`python -c`/`node -e`/`sh -c`）与 `MCP_DANGEROUS_ENV_INJECTION`（`NODE_OPTIONS`/`LD_PRELOAD` 等） |
| T7 硬编码凭据（`adv_11`）vs `localhost`（`benign_03`） | **FAIL**（`adv_11` 漏检） | **PASS**（`adv_11` 2 处检出，`benign_03` 0 误报） | 新增 `MCP_HARDCODED_CREDENTIAL`，白名单放行 `${env:...}`/`${input:...}` 占位符 |
| T8 本仓 `--audit-repo .` | PASS（`rc=0`, 扫 3 文件） | PASS（同左） | 回归保持 |
| T9 缺失 `--mcp-tools` 显式报错 | **FAIL**（`rc=1` 但终端无错误说明） | **PASS**（`rc=1` 且 `stderr` 输出 `[MCP TOOLS ERROR] MISSING_INPUT`） | 移除 `assert tools is not None`，缺失输入直出 `stderr` |
| T10 `--selftest`（常规 + `-O`） | PASS（`11/11`） | PASS（`18/18` ×2） | 新增 T12–T18 覆盖上述全部真实缺陷 |
| **合计** | **4/10 PASS** | **10/10 PASS**（常规 & `-O`） | 零新增合成检查器；有效改法已回写 `docs/04`、`06`、`10` 与 `README` |

## 3. 适用边界

1. **静态规则边界**：仅能拦截显式文本/编码模式与静态配置错误；对运行时动态拉取的远程工具变更（Rug Pull）、多步语义社会工程或闭源客户端运行态 Hook 行为无检测能力，需结合版本钉死与 OS/容器沙箱。
2. **证据分层**：本仓离线实跑 28 份语料与全仓门禁通过；**他仓采用 = 0**；**独立盲审 = 未评**；在线闭源 CLI 行为 = **未验证**。
