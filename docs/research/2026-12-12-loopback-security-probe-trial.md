# 本地回环安全探针（`docs/10-security.md` §3.5 `probe_loopback_security.py`）双态实测记录

**结论**：`docs/10-security.md` §3.5 原稿回环安全探针在 6 项真实本地 TCP/HTTP/WebSocket 回环测试场景中仅通过 **2/6**：原稿未发真实 `Upgrade: websocket` 握手且未测 `Host: 127.0.0.1.evil.example.com` 前缀绕过与跨站 `POST` JSON-RPC（对常见半加固服务与 MCP Streamable HTTP 端点均出现**漏报** `rc=0`），且在端口不可达或端口参数非法时直接抛未捕获异常退出码 `1`（与“检出漏洞 `rc=1`”混为一谈）。修复并回写 `docs/10-security.md` §3.5 后提升至 **6/6**，且从正文实抽脚本在常规与 `python -O` 模式下复检全绿。

## 1. 实测对象与环境

- **实际读者入口**：[`docs/10-security.md`](../10-security.md)（§3.5 第 2 项 `probe_loopback_security.py`）
- **实测目标**：在 `127.0.0.1:0` 临时端口启动 4 类真实本地 TCP/HTTP/WebSocket 服务端（无防护服务、半加固 `startswith("127.0.0.1")` + WS 漏检 `Origin` 服务、仅放行跨站 `POST` 的 MCP/RPC 服务、严格白名单加固服务），另测关闭端口与非法参数输入。
- **运行环境与日期**：Windows + Python 3.13（纯标准库 `http.server` / `http.client` / `socket`），核实日期 `2026-12-12`。

## 2. 修改前后 6 场景实证对照

| 场景 | 服务端 / 输入条件 | 修改前（原稿） | 修改后（已回写） |
| :--- | :--- | :--- | :--- |
| **S1** | 无防护回环服务（任意 `Host` / `Origin` / `WS Upgrade` 均放行） | **PASS**（`rc=1`, `2` 项发现, `0.112s`） | **PASS**（`rc=1`, `4` 项发现含前缀绕过与 `HTTP 101` CSWSH, `0.113s`） |
| **S2** | 半加固服务（`host.startswith("127.0.0.1")` 绕过 + `Upgrade: websocket` 漏检 `Origin`） | **FAIL 漏报**（`rc=0`, `vulnerable=false`, `0` 发现, `0.111s`） | **PASS**（`rc=1`, 检出前缀绕过 `HTTP 200` + CSWSH `HTTP 101`, `0.148s`） |
| **S3** | MCP/RPC 仅 `POST` 端点（`GET` 返 `405`，跨站 `POST` 返 `200`） | **FAIL 漏报**（`rc=0`, `vulnerable=false`, `0` 发现, `0.110s`） | **PASS**（`rc=1`, 检出跨站 `POST` CSRF `HTTP 200`, `0.103s`） |
| **S4** | 严格加固服务（精确 `Host` 白名单 + 拒跨站 `GET`/`POST`/`WS` 返 `403`） | **PASS**（`rc=0`, `0` 误报, `0.099s`） | **PASS**（`rc=0`, `0` 误报, `0.124s`） |
| **S5** | 端口不可达（已关闭临时端口） | **FAIL 崩溃**（`rc=1` 抛 `ConnectionRefusedError` 堆栈，与检出漏洞退出码冲突, `2.153s`） | **PASS**（`rc=2`, `stderr` 清晰报错, `2.140s`） |
| **S6** | 非法端口参数（`notaport`） | **FAIL 崩溃**（`rc=1` 抛 `ValueError` 堆栈, `0.092s`） | **PASS**（`rc=2`, `stderr` 报错并退出, `0.087s`） |
| **总计** | 6 项真实本地回环与异常输入场景 | **2/6** | **6/6** |

## 3. 适用边界与证据分级

- **证据分级**：
  - **本地真实 TCP/HTTP/WS 回环实测**：已完成（`2/6 -> 6/6`）；本轮未引入外部公网服务依赖，亦未新增合成检查器脚本。
  - **他仓采用**：**0**。
  - **独立评审**：**未评（`UNREVIEWED`）**（本地盲评后端处于配额冷却中，保留待评材料）。
- **未验证与不适用边界**：
  - 探针仅探测 `127.0.0.1`（IPv4）明文 HTTP/WS 握手，未覆盖 IPv6 `[::1]`、TLS（`https`/`wss`）自签证书、真实浏览器 DNS 重绑定 TTL 切换以及带 `Authorization`/`Cookie` 认证后的会话劫持场景。
  - 若目标服务对任意路径返回 `200` 的静态前端兜底页（SPA fallback），需传入真实 API/WS 路径（如 `/mcp` 或 `/ws`）以免把静态页 `200` 误判为接口暴露。
