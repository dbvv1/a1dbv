# 回环安全探针、MCP 2026-07-28 契约预检与自建 Agent 树收据跨模块三仓实测（2026-12-17）

**结论 1（`docs/10` 回环探针补齐 `localhost` / IPv6 `[::1]` 与 MCP SSE 跨源监听检测）**：旧版 `docs/10-security.md` 回环探针将 `localhost` 与 `[::1]` 目标硬编码改连 `127.0.0.1` 且在 `GET` 探针漏带 `Accept: text/event-stream`，在 IPv6 服务上报 `rc=2` 连接拒绝、在仅校验 `Host: localhost` 却漏验 `Origin` 的服务与 MCP SSE 流上出现假绿（`rc=0`）；保留目标主机与括号权威格式并补齐 `cross_origin_get_sse` 后 `8/8`（含 Node.js `v22.23.2` `[::1]` 复用）全通。
**结论 2（`docs/04` 契约探针检出 >53 位 Snowflake 整数 V8 精度丢失与双步 MRTR 闭环）**：旧版 `docs/04-mcp.md` 仅测试 `2^53 - 1`（`9007199254740991`，IEEE-754 `float64` 可精确表示），无法检出真实 Node.js V8 `JSON.parse` 将 `2^53 + 1`（`9007199254740993`）静默舍入为 `9007199254740992`，且对 `--probe-tool` 返回 `PROTOCOL_ERROR`、未定义 `required[]` 字段与非对象根 `inputSchema` 误返 `rc=0`；补齐 `9007199254740993` 探针、`--mrtr-responses` 双步续接与 Schema 校验后 `8/8` 全通。
**结论 3（`docs/16` 最小 Agent 循环打通有状态 MCP 会话、控制面写保护与未修改下游树收据验收）**：旧版 `docs/16-building-agents.md` 未执行 `initialize` 握手、跨轮丢失 `Mcp-Session-Id`、`atomic_edit` 可直接覆写 `.git`/`.claude`/`.codex`/`.env*` 并穿透 NTFS 联接点且抹除 `100755` 可执行权限位，同时将 `skipped=2` / `node --test` `todo` 误判为完成；修复并输出 `TreeBoundVerificationReceipt` 后，经**未修改**的 `scripts/validate_task.py --tree-receipt`、`docs/21` 与 `docs/09` 在三座开源仓对账达 **`7/32` → `32/32` 通过**。

## 1. 读者跨模块任务与测试基线

围绕开发者按 [10 · 安全 §3.5](../10-security.md#35-最小隔离落地配方linux-bwrap-凭据遮蔽启动器与本地回环守护进程-cswsh-自检) 预检本地守护进程 → 按 [04 · MCP Streamable HTTP 探针](../04-mcp.md#streamable-http2026-07-28-ga端到端契约自检脚本) 核验工具契约 → 接入 [16 · 最小生产级 Coding Agent 循环](../16-building-agents.md#46-最小生产级-coding-agent-循环参考实现可运行-python-311-标准库) 修改开源仓代码 → 交由**未参与修改**的 `scripts/validate_task.py --tree-receipt`、[21 §2 收据校验器](../21-agent-patterns.md#接收外部回执保留未运行项) 与 [09 §3.3 评审风险分流器](../09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 签收的完整路径，在三座固定提交外部开源仓隔离 `git worktree` 与真实 HTTP/SSE 进程上执行改前/改后实测：

- **主测组（24 项）**：[`bottlepy/bottle@4bf4816`](https://github.com/bottlepy/bottle)（含 `100755` 可执行文件 `bottle.py`、`test_environ` + 新增用例共 `77` 项测试）、[`Python-Markdown/markdown@748c156`](https://github.com/Python-Markdown/markdown)（上游 `test_headers` 含 `OK (skipped=2)` 假绿陷阱；`test_html_blocks` `134` 项 + `test_emphasis` `49` 项 = `183` 项有效测试）及活体 Python IPv4/IPv6 HTTP/SSE MCP 服务。
- **跨语言独立复用组（8 项）**：`oil-ui@6abfc51`（Node.js `v22.23.2` 原生 `node --test` 多套件 `2 + 3 = 5` 项测试及 `test.todo` 假绿陷阱）直连真实 Node.js `http.createServer` IPv6 `[::1]` / `localhost` V8 MCP 服务。

## 2. 改前失败基线与改后复验对照（`7/32` → `32/32`）

| 检查分组 | 改前通过率 | 改前按原指南运行的真实失效根因 | 改后通过率 |
| :--- | :---: | :--- | :---: |
| **Group A：`docs/10` 回环 DNS-Rebinding / SSE / IPv6 CSWSH 探针**（`A1`–`A8`） | `3/8` | ① `_parse_target` 丢弃 `localhost`/`::1` 主机名并硬编码连 `127.0.0.1`，导致 IPv6 `http://[::1]:port/mcp` 直接报 `rc=2` 连接拒绝；② 对仅放行 `Host: localhost:port` 但漏检 `Origin` 或误用 `startswith("http://localhost")` 的服务发送 `Host: 127.0.0.1:port` 触发 `403`，产生假绿 `rc=0`；③ `GET` 未带 `Accept: text/event-stream`，漏检 MCP SSE `EventSource` 跨源监听 | **`8/8`** |
| **Group B：`docs/04` MCP `2026-07-28` 契约探针**（`B1`–`B8`） | `3/8` | ① `--check-int53-tool` 仅发送 `9007199254740991`（`2^53 - 1`），IEEE-754 `float64` 可无损表示该值，漏检 `9007199254740993`（`2^53 + 1`）被静默舍入为 `9007199254740992`；② `--probe-tool` 返回 `PROTOCOL_ERROR` 未置失败位（误返 `rc=0`）；③ 缺少 `--mrtr-responses` 双步续接核验；④ 漏检非对象根 `inputSchema`、`required[]` 引用未定义属性及 JSON Schema 2020-12 `prefixItems` 可空必填冲突 | **`8/8`** |
| **Group C：`docs/16` Agent 循环 → 未修改 `validate_task.py` / `docs/21` / `docs/09`**（`C1`–`C8`） | `1/8` | ① 直连通过 `docs/04` 预检的有状态 Bearer MCP 服务时未发 `initialize` 且跨调用丢弃 `Mcp-Session-Id`；② SSE 解码未校验响应 `id`，被尾随异 `id` 帧覆盖；③ `atomic_edit` 未调 `chmod` 保留原文件模式位，且直接覆写 `.git`、`.claude/settings.json`、`.codex/config.toml`、`.agents/...`、`.env.local` 及 NTFS 目录联接点目标；④ `Python-Markdown` `OK (skipped=2)` 在第 1 轮即被误判 `satisfied`，且无 `TreeBoundVerificationReceipt` 输出供下游校验 | **`8/8`** |
| **Reuse Group：Node.js `v22.23.2` IPv6 `[::1]` V8 服务 + `oil-ui@6abfc51`**（`R1`–`R8`） | `0/8` | 同时复现 IPv6 `[::1]` 拒绝连接、`localhost` 前缀绕过假绿、真实 Node.js V8 `JSON.parse` 将 `9007199254740993` 舍入为 `9007199254740992` 假绿、`node --test` `test.todo` 退出 `0` 早停假绿及下游三处未修改校验器无法接收收据 | **`8/8`** |
| **总计** | **`7/32`**（`27.746s`） | — | **`32/32`** |

## 3. 证据分级与未验证边界

- **样板自测**：`docs/16` 内置 `fake_mcp` 离线闭环自检（`C8`）及仓库既有 `tests/test_validate_task.py`、`tests/test_validate_relay.py`、`tests/test_protect_paths.py`、`tests/test_template_portability.py`、`tests/test_check_repo.py` 全量回归。
- **他仓实做**：在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-ui@6abfc51` 隔离工作树及活体 Python / Node.js `v22.23.2` HTTP/SSE 进程上完成改前 `7/32` → 改后 `32/32` 跨模块验证（下游 `scripts/validate_task.py`、`docs/21`、`docs/09` 全程零修改）。
- **他仓采用**：`0`（外部上游项目尚未采纳上述脚本）。
- **独立盲评与未验证边界**：受本地 CLI 每周 `429` 配额冷却限制，独立盲评标为**未评**；真实线上大模型驱动 `run_agent_loop` 的多轮 token 成本、OAuth 2.1 动态注册/PKCE 握手及 OS 内核级容器/MicroVM 逃逸防护标为**未验证**。
