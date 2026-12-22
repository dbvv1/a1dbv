# MCP 契约与回环安全双仓活体服务实测（docs/04 + docs/10）

**结论**：基于 `ai/nanoid@ca08cb0`（Node.js 22 HTTP + `nanoid` 会话 ID）与 `bottlepy/bottle@4bf4816`（Python 3.13 Bottle WSGI）分别拉起真实本地回环 MCP Streamable HTTP 活体服务，逐字运行 `docs/04-mcp.md` 与 `docs/10-security.md` 两个探针脚本，修改前在 5 项真实安全/协议边界场景 × 2 栈中仅通过 **`0/10`**（用时 `5.21s`）；回写两处实际读者入口后，在 `python -O` 与无 `PYTHONUTF8` 原生 Windows 环境下通过率升至 **`10/10`**，双栈加固对照组均保持 `2/2` 全通过。

## 1. 证据口径与范围边界

- **他仓实做**：直接导入 `bottlepy/bottle@4bf4816`（`bottle.py`）与 `ai/nanoid@ca08cb0`（`index.js`）运行本地回环活体 MCP 服务，不修改两座源仓，不新增合成检查器。
- **样板自测**：同步通过本仓 `tests/test_check_repo.py`、`scripts/check_repo.py`、`scripts/check_public.py` 与 `git diff --check`。
- **他仓采用**：`0`（两座外部公开仓未合并或采纳本指引）。
- **独立盲评**：**未评**（本轮无未参与编写的第三方审查员）。
- **未验证边界**：探针仅校验本地纯 `http://` 回环服务的 `Host`/`Origin`/CSWSH 响应与 MCP `initialize`/`tools/list`/`tools/call` 静态协议契约，不覆盖 HTTPS TLS 双向认证、真实浏览器同源策略差异、OAuth 2.1/PKCE 交互与断线 `Last-Event-ID` 续传。

## 2. 实际读者入口与失败路径（修改前 vs 修改后）

| 场景 | 实际读者入口 | 修改前失败路径（双栈活体复现） | 修改后行为（双栈 `python -O` 实测） |
|---|---|---|---|
| C1 `Origin` 前缀伪造绕过 | `docs/10-security.md` | 服务端用 `origin.startswith("http://127.0.0.1")` 校验时，探针只发 `https://evil.example.org` 导致假绿（`vulnerable=false`, `rc=0`） | 新增 `Origin: http://127.0.0.1.evil.example.org` POST 探针，双栈准确检出（`rc=1`） |
| C2 `Origin: null` 绕过 | `docs/10-security.md` | 服务端放行沙盒 iframe / `file://` 的 `Origin: null` 时，探针漏测导致假绿（`rc=0`） | 新增 `Origin: null` POST 与 WebSocket Upgrade（CSWSH）双探针，双栈准确检出（`rc=1`） |
| C3 `https://` 误降级与非 ASCII 路径/CP936 崩溃 | `docs/10-security.md` | `_parse_target` 接受 `https://` 却用明文 `HTTPConnection` 发送；非 ASCII/非 GBK 路径 `/mcp-🚀` 在 `http.client`（`latin-1`）与无 `PYTHONUTF8` 原生控制台抛 `UnicodeEncodeError` | `_parse_target` 显式拒绝非 `http://` 返回 `rc=2`；`_send` 对路径执行 percent-encoding 且 `__main__` 重配 UTF-8 输出流，双栈合法 JSON 输出 |
| C4 SSE 尾部通知覆盖响应 | `docs/04-mcp.md` | `text/event-stream` 中 `tools/list` 响应后附带 `notifications/progress` 时，`_parse_rpc_body` 用末条通知覆盖响应致 `tool_count=0` | 优先匹配 `obj.get("id") == expected_id` 且含 `result`/`error` 的 JSON-RPC 响应，双栈准确读出 `tool_count=1`（`rc=0`） |
| C5 分页同名工具遮蔽 | `docs/04-mcp.md` | 分页 `tools/list` 跨页返回同名工具 `search_docs` 时，`schema_findings=[]` 静默放行（`rc=0`） | `audit_schema_nullable_vs_required` 检测并报告 `duplicate tool name across tools/list`（`rc=1`） |
| C0 加固活体服务对照 | `docs/10` + `docs/04` | 严格白名单校验 + 正常两页 `tools/list` + `int53` 回环均返回 `rc=0` | 双栈均保持 `2/2` 全通过 |
