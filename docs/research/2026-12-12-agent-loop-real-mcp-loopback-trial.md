# 真实本地 MCP/SSE 与回环守卫串联实测（`docs/16` × `docs/04` × `docs/10`）

- **结论**：将 [`docs/16-building-agents.md`](../16-building-agents.md) 最小 Agent 循环去掉 `fake_mcp` 桩，直连遵循 [`docs/04-mcp.md`](../04-mcp.md) Streamable HTTP/SSE/MRTR 与 [`docs/10-security.md`](../10-security.md) 回环 Host/Origin DNS-Rebinding 守卫的真实本地 `127.0.0.1` HTTP 服务后，改前基线在 **5/10** 项失败（多行 SSE 解析崩溃、缺 `Mcp-Session-Id` 透传、40 KB 工具返回无截断、**`file://` URL 直接触发本地文件读取泄漏**、入口缺交叉链接）；将 4 处修复写回 `docs/16-building-agents.md` 后，改后 10/10 通过（常规 `0.958s` / `python -O` `0.937s`，0 返工）。
- **验证层级**：**本地离线跨指引实测（自测样板 + 真实本地 `127.0.0.1` HTTP 协议栈）**；线上真实 LLM API / 生产 MCP 宿主 / 高并发多连接未验证；他仓采用：**0**；未参与编写的独立盲评：**未评（`UNREVIEWED`）**。
- **读者入口**：已回写至 [`docs/16-building-agents.md`](../16-building-agents.md#46-可落地的最小-agent-循环参考实现110-行-python-stdlib)。

## 1. 任务设计与实测入口

本轮依据总审定位的跨模块真实串联缺口，构造两个递进任务，直接从 `docs/16-building-agents.md`、`docs/04-mcp.md`、`docs/10-security.md` 提取代码运行，不新增合成检查器：

1. **任务 1（端到端真实本地 HTTP 串联）**：启动仅绑定 `127.0.0.1` 的真实 `http.server` MCP 端点，内置 `docs/10-security.md` 的 Host/Origin 白名单拦截（拒绝恶意 `Host`/`Origin` 返回 `403`）与 `docs/04-mcp.md` 的 Streamable HTTP/多行 SSE/MRTR（`SEP-2322` `input_required` → 签发 `Mcp-Session-Id` → 第 2 轮强制校验 `Mcp-Session-Id`）契约；先用 `docs/04` 与 `docs/10` 探针验证服务端，再以 `docs/16` `run_agent_loop` 跑通「早停拦截 → 真实 HTTP 多行 SSE MRTR 补参并回传 `Mcp-Session-Id` → `atomic_edit` 落盘 → 验证器退出码 0 放行」全链路，同时校验 40 KB 超大工具返回截断与多轮前缀稳定性。
2. **任务 2（安全与失败边界验证）**：针对 `call_mcp_2026` 与 `atomic_edit` 检验非 HTTP(S) Scheme（`file:///...`）阻断、`isError` vs JSON-RPC `error` vs HTTP `403` 错误分类、3 轮未解 `input_required` 终止（`MCP_MRTR_EXHAUSTED`）、以及 UTF-8 BOM + CRLF 保留与越界路径拒绝。

## 2. 修改前后实测对照

| 检查项 | 改前（Before，`1.033s`） | 改后常规（After，`0.958s`） | 改后 `-O`（`0.937s`） | 根因与写回改法 |
| --- | --- | --- | --- | --- |
| `T1_server_passes_d04_and_d10_probes` | PASS (`rc04=0, rc10=0`) | PASS | PASS | 真实 `127.0.0.1` 服务端同时通过 `docs/04` 与 `docs/10` 探针 |
| `T1_d16_multiline_sse_mrtr_with_session_id` | **FAIL**：`MCP_TRANSPORT_ERROR: Expecting property name...` | PASS (`turns=3, verifier_exit=0`) | PASS | `_decode_mcp_response` 改为按 W3C SSE 规范缓冲连续 `data:` 行直至空行/EOF；`call_mcp_2026` 在 MRTR 首轮捕获 `Mcp-Session-Id` 响应头并透传至后续轮次 |
| `T1_d16_explicit_session_id_header` | **FAIL**：`TypeError: unexpected keyword argument 'session_id'` | PASS (`session-ok`) | PASS | `call_mcp_2026` 新增 `session_id: str \| None = None`，`run_agent_loop` 新增 `mcp_session_id` 并向下透传 |
| `T1_d16_truncates_oversized_mcp_output` | **FAIL**：原样返回 `40014` 字符，无截断标记 | PASS (`16027` 字符，含 `truncated`) | PASS | `call_mcp_2026` 新增 `max_output_chars: int = 16000`，超出按 `docs/04` 16–32 KB 红线截断并附带截断计数 |
| `T1_d16_prefix_stability_across_turns` | PASS (`turns=3, unique_prefixes=1`) | PASS | PASS | 静态 `STATIC_SYSTEM_PREFIX` + 冻结 `FROZEN_TOOLS` 保持 100% 前缀稳定 |
| `T1_reader_entrypoint_cross_link` | **FAIL**：缺实测回链 | PASS | PASS | 在 `docs/16-building-agents.md` 实测边界提示块补链本记录 |
| `T2_reject_non_http_scheme_file_url` | **FAIL（安全缺陷）**：读取本地文件返回 `[{"text": "LEAK"}]` | PASS (`MCP_TRANSPORT_ERROR: unsupported URL scheme 'file'`) | PASS | `call_mcp_2026` 使用 `urllib.parse.urlparse` 白名单仅放行 `http`/`https`，阻断 `urllib.request.urlopen` 的 `file://` LFI |
| `T2_distinguish_is_error_vs_rpc_error_vs_http_403` | PASS | PASS | PASS | 正确区分 `MCP_TOOL_IS_ERROR` / `MCP_RPC_ERROR(-32602)` / `MCP_HTTP_ERROR(403)` |
| `T2_mrtr_exhausted_after_3_rounds` | PASS | PASS | PASS | 3 轮未满足 `input_required` 稳定返回 `MCP_MRTR_EXHAUSTED` |
| `T2_atomic_edit_preserves_utf8_bom_crlf_and_blocks_escape` | PASS | PASS | PASS | 保留 UTF-8 BOM + CRLF，拦截 `../` 越界写入 |

- **汇总**：改前 **5/10**（5 项失败，含 1 项 `file://` 本地文件读取漏洞）→ 改后 **10/10**（常规与 `python -O` 均一次通过，返工次数 `0`）。

## 3. 适用边界与未验证范围

- **已覆盖**：Python 3.11+ 标准库单进程同步循环、真实本地 `127.0.0.1` Streamable HTTP / 多行 SSE / MRTR (`SEP-2322`) / `Mcp-Session-Id` 透传、回环 Host/Origin DNS-Rebinding 防护、URL Scheme 白名单与 16 KB 工具输出截断。
- **未覆盖（不可外推）**：
  - 真实线上 LLM API（Prompt Cache 实际命中率、长上下文衰减、真实 tool-call 幻觉恢复）与生产多租户 MCP 服务器高并发/TLS 证书校验/OAuth 2.1 Token 刷新；
  - OS 级进程/网络沙箱隔离（参考实现仍为单进程本地子进程，生产环境须按 [`docs/10-security.md`](../10-security.md) 接入容器或微虚拟机）；
  - 独立盲评（本轮外部盲评后端处于额度冷却期，状态严格记为 **未评 `UNREVIEWED`**，未计入完成验收）。
