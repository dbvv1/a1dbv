# MCP Streamable HTTP 契约探针实测记录（`docs/04-mcp.md`）

**结论**：针对本地真实 `127.0.0.1:0` Streamable HTTP（严格 `Accept: application/json, text/event-stream` + `Mcp-Session-Id` + SSE 分页 + Bearer 鉴权 + MRTR `input_required` + 53 位大整数往返）双服务端，旧版 `mcp_contract_probe.py` 存在 6 类实错（缺 `text/event-stream` 协商头直接 HTTP 406、无 `initialize`/`Mcp-Session-Id` 与 `--token`、不解析 SSE、MRTR 与 53 位大整数在 CLI 中为死代码、传输/死循环异常未捕获导致退码与契约失败混淆），修改前后从 **0/6 提升至 6/6**。有效改法已直接写回读者入口 [docs/04-mcp.md](../04-mcp.md#streamable-http2026-07-28-ga端到端契约自检脚本)。

- **证据口径分层**：真实本地 HTTP/SSE 服务实测 = 2 组端点（合规端 `/mcp-a` + 缺陷端 `/mcp-b` & `/mcp-loop`，Python `ThreadingHTTPServer` on `127.0.0.1:0`）；样板自测 = 文档代码块直接提取回归（0 新增合成检查器）；他仓采用 = **0**；独立盲评 = **未评（`UNREVIEWED`）**（外部评审后端配额冷却，未补伪分）。

---

## 1. 修改前后 6 场景实测对比

| 场景 | 服务端行为 | 修改前（旧版入口） | 修改后（新版入口） | 用时（旧 → 新） |
|---|---|---|---|---|
| **S1 合规 SSE + Session + Bearer + 2 页分页（`/mcp-a`）** | 要求 `Accept` 同时含 JSON 与 SSE、`initialize` 签发 `Mcp-Session-Id`、`Bearer` 鉴权、SSE 返回 2 页工具 | 失败：`rc=1`，`HTTP Error 406: Not Acceptable`（缺 `text/event-stream`、`--token` 与 `Mcp-Session-Id`） | 通过：`rc=0`，拿到 `session_id="sess-r143-alpha"` 并通过 SSE 完整拉取 `tool_count=2`、`schema_findings=[]` | `0.161s → 0.152s` |
| **S2 缺陷 SSE 端 `required[]` 混入 nullable/default（`/mcp-b`）** | SSE 返回 `query_issues.limit` 列入 `required[]` 且带 `anyOf:[integer,null]` 与 `default:20` | 失败：`rc=1`，`HTTP Error 406: Not Acceptable` | 通过：`rc=1`，解析 SSE 并精确报出 `query_issues.limit` 违约 | `0.144s → 0.150s` |
| **S3 SEP-2322 MRTR `input_required` CLI 探测** | `tools/call search_docs` 返回 `resultType="input_required"` | 失败：406 且 CLI 未接线 `classify_tool_outcome()`（死代码） | 通过：`rc=0`，`--probe-tool search_docs --probe-args "{}"` 输出 `"probe_outcome": "INPUT_REQUIRED"` | `0.148s → 0.190s` |
| **S4 53 位安全整数往返（`9007199254740991`）** | `/mcp-a` 原样回显，`/mcp-b` 精度丢失返回 `9007199254740992` | 失败：`MAX_SAFE_JS_INT` 为死代码，未做任何往返校验 | 通过：`/mcp-a` 返回 `rc=0`；`/mcp-b` 返回 `rc=1` 且 `int53_roundtrip.ok=false`（`INT53_PRECISION_LOSS`） | `0.150s → 0.352s`（双端合计） |
| **S5 分页游标死循环（`/mcp-loop`）** | 持续返回相同 `nextCursor="loop-1"` | 失败：`rc=1`（406 / 未捕获 `RuntimeError` Traceback，与契约失败 `rc=1` 混淆） | 通过：`rc=2`，无 Traceback，stderr 输出 `Error: Infinite pagination loop on cursor=loop-1` | `0.167s → 0.142s` |
| **S6 不可达回环端口（`http://127.0.0.1:1/mcp`）** | 连接被拒/超时 | 失败：`rc=1` 抛出未捕获 `URLError` Traceback | 通过：`rc=2`，无 Traceback，stderr 输出 `Error: Transport/decode error...` | `2.172s → 1.159s` |

---

## 2. 写回读者入口的 5 项有效改法

1. **补齐 Streamable HTTP 协商与 SSE 解析**：发送 `Accept: application/json, text/event-stream`，支持解析 `Content-Type: text/event-stream` 中的 `data:` JSON-RPC 事件，并增加 `initialize` 握手与 `Mcp-Session-Id` 透传（可用 `--skip-init` 跳过）。
2. **把死代码接入真实 CLI 参数**：新增 `--token`、`--timeout`、`--probe-tool` / `--probe-args`（调用 `classify_tool_outcome` 区分 `INPUT_REQUIRED`）及 `--check-int53-tool` / `--int53-arg`（实测 `9007199254740991` 往返保真）。
3. **扩展 Schema 联合类型检查**：`audit_schema_nullable_vs_required` 同时覆盖 `anyOf` 与 `oneOf` 中的 `null` 分支。
4. **分离退出码语义**：`0` 全部通过、`1` 发现 Schema 或 53 位精度契约违约、`2` 参数非法或网络/HTTP/分页死循环传输错误（无裸 Traceback）。
5. **Windows UTF-8 输出加固**：对 `stdout`/`stderr` 调用 `reconfigure(encoding="utf-8", errors="replace")`。

---

## 3. 适用边界与未验证项

- **未覆盖协议面**：尚未验证 OAuth 2.1 动态客户端注册 / PKCE 浏览器授权流、远端 TLS 证书链与代理穿透、以及 SSE 断线后 `Last-Event-ID` 断点续传。
- **采用与评审状态**：目前仅在本地真实 HTTP/SSE 双服务端完成实测，尚无外部生产远端 MCP 服务端长期采用（他仓采用 = 0）；独立盲评因外部评审后端配额冷却标记为 `UNREVIEWED`。
