# 团队 AI 配置治理 CI 门禁跨仓实测记录（`docs/18-team-adoption.md`）

**结论**：在 `pallets/click`（Python CLI）与 `ai/nanoid`（JS/TS 库）两座公开仓的 6 项真实 CI 场景中，旧版 `check_team_ai_governance.py` 存在 6 类必现失效（硬编码 `Path(".")` 忽略目标路径、混算 `AGENTS.md + CLAUDE.md` 误杀合法双工具仓、正则误杀 `${VAR:-default}` 与 `${input:...}`、完全漏检 `headers` 明文 Bearer 与 `.claude/settings.json` 的 `Bash(*)`、畸形 JSON 未捕获崩溃、缺失目录静默退 0），两仓均从 **0/6 提升至 6/6**。有效改法已直接写回读者入口 [docs/18-team-adoption.md](../18-team-adoption.md#仓库级-ai-配置准入-ci-门禁防规则超预算截断与明文凭据入库)。

- **证据口径分层**：外部公开仓实测 = 2 仓（`pallets/click @ 656c391b60`、`ai/nanoid @ ca08cb09b1`，Windows + Python 3.13）；样板自测 = 文档代码块直接提取回归（0 新增合成检查器）；他仓采用 = **0**；独立盲评 = **未评（`UNREVIEWED`）**（外部评审后端配额冷却，未补伪分）。

---

## 1. 实测对象与读者入口

- **实际读者入口**：[docs/18-team-adoption.md](../18-team-adoption.md) 第 4 节末尾的 `scripts/check_team_ai_governance.py`。
- **被测真实外部公开仓**（只读临时浅克隆 `--depth 1`，测试后清理）：
  1. [`pallets/click`](https://github.com/pallets/click)（HEAD `656c391b60`，Python）
  2. [`ai/nanoid`](https://github.com/ai/nanoid)（HEAD `ca08cb09b1`，JavaScript / TypeScript）

---

## 2. 修改前后 6 场景实测对比

| 场景 | 仓库 | 修改前（旧版入口） | 修改后（新版入口） | 用时（旧 → 新） |
|---|---|---|---|---|
| **S1 外部目录传参扫描超限 `AGENTS.md`（35,000 B）** | `pallets/click` / `ai/nanoid` | 失败：忽略命令行路径参数，扫描空工作目录返回 `rc=0 status=ok` | 通过：解析 `repo` 位置参数并命中 `Codex AGENTS chain = 35000 B > 32768 B`，返回 `rc=1` | `0.070s → 0.100s` / `0.071s → 0.087s` |
| **S2 双工具分算预算（18 KB `AGENTS.md` + 18 KB `CLAUDE.md`）** | `pallets/click` / `ai/nanoid` | 失败：错误相加 `36000 B > 32 KiB`，两仓均误报 `rc=1` | 通过：Codex 链与 `CLAUDE.md` 分算各 `18000 B`，返回 `rc=0 status=ok` | `0.112s → 0.112s` / `0.068s → 0.086s` |
| **S3 官方合法占位符（`${GITHUB_TOKEN:-}` 与 `.vscode/mcp.json` `${input:gh_pat}`）** | `pallets/click` / `ai/nanoid` | 失败：严格正则 `^\$\{[A-Z0-9_]+\}$` 误杀 `${GITHUB_TOKEN:-}`（`rc=1`），且未扫 `.vscode/mcp.json` | 通过：放行 `${VAR:-default}`、`${env:...}`、`${input:...}` 及 `Bearer ${...}`，返回 `rc=0` | `0.067s → 0.082s` / `0.069s → 0.087s` |
| **S4 `headers` 明文 Bearer 凭据 + `.claude/settings.json` `Bash(*)`** | `pallets/click` / `ai/nanoid` | 失败：两仓均漏报返回 `rc=0 status=ok`（只扫 `mcpServers.*.env`，未检 `headers` 与 `permissions.allow`） | 通过：同时拦截 `gh.headers.Authorization` 明文 `ghp_...` 与 `Bash(*)` 宽通配权限，返回 `rc=1` | `0.069s → 0.088s` / `0.071s → 0.084s` |
| **S5 畸形 `.mcp.json`（`{bad json`）** | `pallets/click` / `ai/nanoid` | 失败：抛出未捕获 `json.decoder.JSONDecodeError` Traceback | 通过：无 Traceback，输出结构化 JSON 错误（`invalid JSON`）并返回 `rc=1` | `0.075s → 0.090s` / `0.076s → 0.084s` |
| **S6 传入不存在的仓库目录** | 两仓 | 失败：忽略参数静默返回 `rc=0` | 通过：输出 `Error: repository directory not found` 并返回 `rc=2` | `0.073s → 0.077s` / `0.064s → 0.074s` |

---

## 3. 写回读者入口的 5 项有效改法

1. **按工具分算规则链预算**：Codex 沿目录树计算最深 `AGENTS.override.md`/`AGENTS.md` 累加字节数（默认 32 KiB），`CLAUDE.md` 独立核算，并允许通过 `--max-codex-bytes` / `--max-claude-bytes` 覆盖。
2. **覆盖真实 MCP 与 Claude 配置面**：同时检查 `.mcp.json`（`mcpServers`）与 `.vscode/mcp.json`（`servers`）的 `env`/`headers`/`args`，并对 `.claude/settings.json` 检查 `env` 与 `permissions.allow` 中的 `Bash` / `Bash(*)` 宽通配规则。
3. **对齐官方占位符语法**：放行 `${VAR}`、`${VAR:-default}`、`${env:VAR}`、`${input:id}` 与 `Bearer ${...}`，消除误杀。
4. **容错 UTF-8 BOM 与畸形 JSON**：使用 `utf-8-sig` 读取并捕获 `JSONDecodeError`，统一输出结构化 JSON 与退出码（`0` 通过 / `1` 治理失败 / `2` 参数或目录错误）。
5. **CLI 参数化与 Windows UTF-8 输出**：补齐 `argparse` 位置参数 `repo` 及 `stdout`/`stderr` 的 UTF-8 `reconfigure`。

---

## 4. 适用边界与未验证项

- **静态启发式边界**：该脚本仅对常见凭据前缀（`ghp_`、`github_pat_`、`sk-`、`AKIA`、非占位符 `Bearer`）和敏感键名做静态拦截，不能替代全仓历史密钥扫描器（如 `gitleaks`/`trufflehog`）或企业级 Managed Settings 服务端强制策略。
- **未验证项**：尚未覆盖动态 `@import` 展开后的多层 Claude 规则体积叠加、非标准自定义 MCP 配置文件路径，也尚无他仓团队在真实 GitHub Actions / GitLab CI 中长期采用（他仓采用 = 0）；独立盲评因外部评审后端配额冷却标记为 `UNREVIEWED`。
