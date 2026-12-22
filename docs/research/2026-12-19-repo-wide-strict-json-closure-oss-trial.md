# 全仓内联 Python 严格 RFC 8259 JSON 收尾（其余十篇指南）双仓实测

结论：继上一轮统一 `docs/{02,06,09,20,21,22}.md` 后，本轮清理全仓其余 10 篇指南（11 个内联 Python 代码块）中全部裸 `json.loads()` 调用，统一接入 `_strict_json_loads`（`object_pairs_hook` 拒绝任意层级重复键、`parse_constant` 拒绝 `NaN`／`Infinity`／`-Infinity`），并放宽仅捕获 `json.JSONDecodeError` 的 `except` 以捕获 `ValueError`。至此，主干 `docs/`（排除 `docs/05`、`docs/14`、`docs/research/`、`docs/collaboration/`）实现裸 `json.loads()` 零残留（`11 -> 0`），`bottle` 与 `oil-ui` 隔离 detached worktree 14 项对照由 `1/14` 升至 `14/14` 通过。

验证范围：本轮为纯 CPU 离线确定性双仓实测（无在线 LLM 调用），他仓采用 `0`，独立盲评因评审端配额冷却未运行（标「未评」）。

## 修复范围（10 篇指南 / 11 个代码块）

- PreToolUse Hook：`docs/01-agents/gemini-cli.md`、`docs/01-agents/ide-and-others.md`（Kiro v1）
- 三端治理体检：`docs/03-context-engineering.md`、`docs/17-troubleshooting.md`、`docs/18-team-adoption.md`
- MCP／SSE／JSON-RPC 与安全回环：`docs/04-mcp.md`、`docs/10-security.md`、`docs/16-building-agents.md`（2 个代码块）
- 实验与探索：`docs/19-experiments.md`、`docs/25-ai-exploration.md`

## 双仓实测对照

| 用例 | 指南与入口 | 注入输入 | 改前 | 改后 |
|---|---|---|---|---|
| C01 | `gemini-cli.md` PreToolUse | 重复键 `command`（`cat .env` → `echo hi`） | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C02 | `gemini-cli.md` PreToolUse | `tool_input` 含 `NaN` | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C03 | `ide-and-others.md` Kiro v1 | 重复键 `command`（`cat .env` → `echo ok`） | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C04 | `ide-and-others.md` Kiro v1 | `tool_input` 含 `Infinity` | `rc=0` 放行（FAIL） | `rc=2` 阻断（PASS） |
| C05 | `docs/03` 治理体检 | `bottle` `.mcp.json` 重复键 `mcpServers` | `rc=0` 未报重复键（FAIL） | 报告重复键（PASS） |
| C06 | `docs/17` 诊断体检 | `bottle` `.mcp.json` 重复键 `mcpServers` | `rc=0` 未报重复键（FAIL） | `rc=1` 报告重复键（PASS） |
| C07 | `docs/18` CI 治理体检 | `oil-ui` `.mcp.json` 重复键 `mcpServers` | `rc=0` `status=ok`（FAIL） | `rc=1` `status=fail`（PASS） |
| C08 | `docs/19` `runs.jsonl` | 重复键 `status` | 参数名未对齐（FAIL） | `rc=1` 报重复键（PASS，抛出未捕获异常待后续可选收敛） |
| C09 | `docs/04` MCP 工具 | 6 处 `json.loads` 接线检查 | 未接线（FAIL） | 全部经 `_strict_json_loads`（PASS） |
| C10 | `docs/16` SSE/JSON-RPC | 2 处 `json.loads` 接线检查 | 未接线（FAIL） | 全部经 `_strict_json_loads`（PASS） |
| C11 | `docs/10` 回环探针 | 1 处 `json.loads` 接线检查 | 未接线（FAIL） | 经 `_strict_json_loads`（PASS） |
| C12 | `docs/25` GitHub API 解析 | 1 处 `json.loads` 接线检查 | 未接线（FAIL） | 经 `_strict_json_loads`（PASS） |
| C13 | 全仓扫描 | 裸 `json.loads()` 残留数 | `11` 处（FAIL） | `0` 处（PASS） |
| C14 | `gemini-cli.md` 正常回归 | 合法 stdin | `rc=0`（PASS） | `rc=0`（PASS） |

汇总：改前 `1/14` 通过（目标检查 `0/13`），改后 `14/14` 通过；10 篇指南共 `12` 个内联 Python 代码块字节码编译全过。

## 适用边界与未验证项

- 本次仅收尾 Python `json.loads` 入口；`docs/05` 与 `docs/14` 依本轮约束未改动。
- `docs/19-experiments.md` 拒绝重复键时当前通过未捕获 `ValueError` 返回 `rc=1`，后续可按需改为结构化错误输出。
- 非 Python 解析器（Node.js `JSON.parse`、`jq`）、在线 LLM 跨模型按需 `SKILL.md` vs `AGENTS.md` 配对及他仓采用（`0`）仍未验证；独立盲评因评审端配额冷却未执行。

核实日期：2026-12-19。
