# Claude Code 与 Codex 双客户端项目级 MCP 接入与撤回跨模块实测

> **结论**：
> 1. 使用未参与文档编写的真实 **`Claude Code 2.1.281`** 与 **`codex-cli 0.172.0`**（各自隔离 `CLAUDE_CONFIG_DIR` / `CODEX_HOME`，零全局配置改动）按原样指引 [`docs/04-mcp.md`](../04-mcp.md) §5 与 [`templates/generic/.mcp.json.example`](../../templates/generic/.mcp.json.example) 实跑双客户端项目级 MCP 接入与撤回，改前仅通过 **4/7**（3.11s），暴露 **3 项真实配置与跨客户端错配**：① `templates/generic/.mcp.json.example` 自身未固定包版本（`@upstash/context7-mcp` 与 `@playwright/mcp@latest`），与 `docs/04-mcp.md` §5 固定版本要求自相矛盾；② `codex-cli 0.172.0` 完全不读取项目根目录 `.mcp.json`；③ `codex mcp add` 始终写入全局 `CODEX_HOME/config.toml`，不会创建或更新项目级 `.codex/config.toml`。
> 2. 修正 `templates/generic/.mcp.json.example` 并把双客户端分工与撤回边界回写 `docs/04-mcp.md` §5 与 [`templates/codex/README.md`](../../templates/codex/README.md) 后复跑，主任务与第二边界任务（`claude mcp remove -s project` 精准撤回 + Codex 未信任 vs 信任目录 `[mcp_servers]` 隔离）全部通过（**7/7**，3.53s）。
> 3. **证据层级与未验证边界**：本轮实测覆盖双客户端真实 CLI 离线配置读写、作用域隔离、UTF-8 BOM 容忍度（`Claude Code 2.1.281` 容忍 `.mcp.json` UTF-8 BOM）与项目信任门禁；**在线 MCP 进程启动、远端 Streamable HTTP OAuth 握手、macOS／Linux 实机、他仓采用（0）均标为未验证，独立盲评状态为未评（`UNREVIEWED`）**。

## 1. 实测入口与环境

- **日期与环境**：2026-12-13，Windows 11 Enterprise x64，`Claude Code 2.1.281` + `codex-cli 0.172.0`，在全新临时 Git 仓库及隔离 `CLAUDE_CONFIG_DIR` / `CODEX_HOME` 中运行，0 新增合成检查器。
- **实际读者入口（跨 3 个模块）**：
  1. [`docs/04-mcp.md`](../04-mcp.md) §5（项目级 `.mcp.json` 接入与撤回）
  2. [`templates/generic/.mcp.json.example`](../../templates/generic/.mcp.json.example)（通用项目 MCP 示例）
  3. [`templates/codex/README.md`](../../templates/codex/README.md)（Codex 项目级 `.codex/config.toml` 与信任边界）

## 2. 修改前后实测对照（Task 1 主任务 + Task 2 边界任务）

| 用例 | 任务模块 | 改前（原样指引） | 改后（修正模板并回写入口） | 实测耗时（前 / 后） | 暴露根因与返工点 |
|---|---|---|---|---|---|
| T1-1 模板包版本锁定一致性 | `04-mcp.md` + `templates/generic/.mcp.json.example` | **FAIL**（`@upstash/context7-mcp` 无版本，`@playwright/mcp@latest` 为浮动标签） | **PASS**（固定 `@upstash/context7-mcp@1.0.14` 与 `@playwright/mcp@0.0.86 --isolated --headless`） | 0.5ms / 0.5ms | `04-mcp.md` §5 要求固定版本并指向该模板，但模板自身残留未锁定包名 |
| T1-2 Codex 发现项目级 MCP | `04-mcp.md` + `templates/codex` | **FAIL**（放 `.mcp.json` 后 `codex mcp list --json` 返回 `[]`） | **PASS**（写入 `.codex/config.toml` `[mcp_servers.*]` 并信任目录后返回 `['context7', 'proj_http']`） | 45.9ms / 60.6ms | `codex-cli 0.172.0` 不读取 `.mcp.json`；原 §5 未提示双客户端隔离 |
| T1-3 Codex 项目作用域不污染全局 | `04-mcp.md` + `templates/codex` | **FAIL**（`codex mcp add` 仅写 `CODEX_HOME/config.toml`，`proj/.codex/config.toml` 不存在） | **PASS**（项目级条目留存在 `.codex/config.toml`，全局 `CODEX_HOME/config.toml` 零 `[mcp_servers.*]` 污染） | 48.0ms / 0.2ms | `codex mcp add` 无项目级作用域参数，始终写入用户全局配置 |
| T1-4 Claude Code 读取项目 `.mcp.json` | `04-mcp.md` + `Claude Code 2.1.281` | **PASS**（`claude mcp get context7` 显示 `Project config` + `Pending approval`） | **PASS**（保持一致） | 991.9ms / 1110.3ms | 确认项目级配置默认待交互审批 |
| T1-5 Windows UTF-8 BOM `.mcp.json` 边界 | `Claude Code 2.1.281` | **PASS**（带 BOM 仍 `rc=0` 读出 `context7`） | **PASS**（保持一致） | 980.1ms / 1122.9ms | 反证对照：Claude Code 容忍 `.mcp.json` UTF-8 BOM（与 Codex `SKILL.md` 遇 BOM 报错不同） |
| T2-6 Claude Code 项目级精准撤回（第二任务） | `04-mcp.md` + `Claude Code 2.1.281` | **PASS**（`claude mcp remove context7 -s project` 仅移除 `context7`，保留 `playwright`） | **PASS**（保持一致） | 912.4ms / 1129.9ms | 确认 CLI 撤回不破坏同文件其余服务 |
| T2-7 Codex 项目级 MCP 信任门禁（第二任务） | `templates/codex` + `codex-cli 0.172.0` | **PASS**（未信任目录 `[]` → 信任后返回 `proj_http`） | **PASS**（未信任 `[]` → 信任后返回 `['context7', 'proj_http']`） | 87.8ms / 99.9ms | 确认 Codex 项目级 `[mcp_servers]` 受信任门禁拦截（与未信任仍加载 `.agents/skills/` 不同） |
| **合计** | **跨 3 模块（双客户端 7 项）** | **4/7（3.110s）** | **7/7（3.529s）** | **3.110s / 3.529s** | **0 新增合成检查器；模板已锁定版本，双客户端边界已回写** |

## 3. 适用边界与未验证声明

- **谁应采用**：同时使用 Claude Code 与 Codex、希望通过 Git 共享项目级 MCP 服务器的团队与个人开发者。
- **何时不适用**：仅单人单客户端使用个人全局 MCP 时，直接用 `claude mcp add`（默认 local/user scope）或 `codex mcp add` 即可，无需维护仓库级 `.mcp.json` 或 `.codex/config.toml`。
- **明确未验证项**：实际 `npx` 拉起 MCP 子进程、远端 HTTP OAuth 2.1 实时握手、macOS／Linux 实机、外部他仓实际采用（当前 `0`）、独立盲评（当前 `未评 / UNREVIEWED`）。
