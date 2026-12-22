# 2026-12-12 最小生产级 Coding Agent 循环（`docs/16-building-agents.md` §4.6）实测与修复记录

**结论**：原样提取 `docs/16-building-agents.md` §4.6 参考循环在 6 项真实失败回归中仅通过 **1/6**（`4.351s`，5 项直接抛出未捕获异常并中断整轮循环或泄漏临时文件）；按 `AGENTS.md:L15/L55` 补齐超时/系统错误回传、二进制保留 BOM 与 LF/CRLF 及失败清理、MCP Streamable HTTP `Accept` 头与 SSE 解析、参数与 `mcp_url` 校验后，**Suite A 升至 6/6，跨模块边界 Suite B 通过 4/4（总 10/10，`3.118s`）**。
**证据分层**：本记录属于**文档直提代码的本地实测 + 本地真实 HTTP/SSE 桩与 `unittest` 跨模块验真**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 实测入口与修改前基线（Before：`1/6`，`4.351s`）

直接从 `docs/16-building-agents.md` §4.6 提取两段 Python 代码块（参考循环 + 离线自检示例），在 Windows Python 3.13 + 本地真实 `ThreadingTCPServer` Streamable HTTP/SSE 服务端（强制校验 `Accept: application/json, text/event-stream` 并返回 `event: message / data: {...}`）上原样运行：

| 用例 | 场景 | 修改前（Before） | 修改后（After） |
|---|---|---|---|
| T1 | 文档离线自检示例原样执行 | PASS（本机 PATH 恰有 `python3`，仍改为 `sys.executable` 防跨平台失败） | PASS（`sys.executable`） |
| T2 | `run_bash` 子进程超时（`timeout_s=1`） | **FAIL**：未捕获 `subprocess.TimeoutExpired`，整轮循环崩溃 | **PASS**：返回 `ERROR: bash timeout after 1s` 观测 |
| T3 | `atomic_edit` UTF-8 BOM+CRLF 编辑与 `os.replace` 抛 `PermissionError` | **FAIL**：未捕获 `PermissionError` 且在工作区泄漏临时文件 `tmp0ol0b6bd` | **PASS**：保留 BOM+CRLF，异常时返回 `ERROR:` 且自动 `unlink` 零残留 |
| T4 | `call_mcp_2026` 对接本地 Streamable HTTP SSE 服务端（含 `input_required` MRTR） | **FAIL**：缺 `Accept: text/event-stream` 触发 `HTTPError: 406 Not Acceptable` | **PASS**：完整协商 SSE + MRTR 返回 `approved-via-sse` |
| T5 | `mcp_url=""` 时模型调用未知工具 `read_file` | **FAIL**：`urllib.request.Request("")` 崩溃 `ValueError: unknown url type: ''` | **PASS**：返回 `ERROR: unknown tool 'read_file' (no mcp_url configured)` |
| T6 | 工具缺失必填参数（`atomic_edit` 缺 `old`/`new`）+ `verifier_cmd` 不存在 | **FAIL**：直接 `KeyError: 'old'` 崩溃（修复参数后缺失验证器亦会抛 `FileNotFoundError`） | **PASS**：缺参返回 `ERROR: atomic_edit missing ['old', 'new']`，验证器异常转 `VERIFIER_FAILED` |

## 2. 写回读者入口的有效改法（`docs/16-building-agents.md` §4.6）

1. **`run_bash`**：剥离 `BASH_ENV`/`ENV`，显式指定 `encoding="utf-8", errors="replace"`，捕获 `subprocess.TimeoutExpired` 与 `OSError` 并以字符串观测回传模型。
2. **`atomic_edit`**：以原始字节读取并保留 UTF-8 BOM 与原始 LF/CRLF 行尾（仅当目标为 CRLF 且 `old` 含 LF 时自动对齐，杜绝 Windows `NamedTemporaryFile("w")` 将 Unix `.sh` 静默转为 CRLF），写入 `wb` 临时文件并在 `try/except OSError/finally` 中确保失败不泄漏临时文件。
3. **`call_mcp_2026` 与 `_decode_mcp_response`**：空 `mcp_url` 且无自定义 `transport` 时直接返回未知工具错误；补齐 `Accept: application/json, text/event-stream` 与 SSE `data:` 帧解析；分流 `MCP_HTTP_ERROR`、`MCP_TRANSPORT_ERROR`、`MCP_PROTOCOL_ERROR`、`MCP_RPC_ERROR` 与 `MCP_TOOL_IS_ERROR`。
4. **`run_agent_loop` 与离线自检**：为 `verifier_cmd` 补充 `TimeoutExpired`/`OSError` 捕获与 `verifier_timeout_s` 参数；校验工具 `args` 类型与必填键；离线自检改用 `sys.executable`。

## 3. 第二组跨模块边界任务复验（Suite B：`4/4`，与 Suite A 合计 `3.118s`，0 返工）

| 用例 | 跨模块边界场景 | 结果 |
|---|---|---|
| B1 | Windows 下编辑纯 LF 脚本 `run.sh` 保持 `\n` 不变，同时拦截 `../outside.txt` 越界路径 | **PASS**（零 `\r` 污染，越界返回 `ERROR: invalid or out-of-workspace path`） |
| B2 | 注入 `BASH_ENV`/`ENV` 环境变量验证 `run_bash` 剥离生效 | **PASS**（子进程读到 `None None`） |
| B3 | MCP 四路错误分流（HTTP 500、畸形 JSON、JSON-RPC `-32602`、`isError: true`） | **PASS**（四类前缀互不混淆、零崩溃） |
| B4 | 跨模块修复闭环：`pkg/calc.py` + `tests/test_calc.py` + 真实 `unittest` 验证器 + 本地真实 SSE MCP MRTR 审批门禁（第 1 轮早停打回 -> 第 2 轮 MCP 补参 + 原子修复 -> 第 3 轮放行） | **PASS**（`status=satisfied, turns=3, verifier_exit=0`，`calc.py` 保持 LF） |

## 4. 适用边界与未验证项

- **适用**：需要自建或审查最小 Coding Agent 循环控制面（Prompt Cache 稳定前缀、原子编辑、Streamable HTTP/SSE + MRTR、独立退出码门禁）的开发者。
- **不适用 / 未验证**：不包含 OS 级容器/沙箱隔离、并发工具调用、上下文压缩、真实线上 LLM API 抖动及远程 MCP 服务端长连接重连压测；尚未在外部仓库落地采用（他仓采用 = 0）；独立盲评因后端配额冷却标记为 **未评（`UNREVIEWED`）**。
