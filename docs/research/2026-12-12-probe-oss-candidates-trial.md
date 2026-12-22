# 2026-12-12 Search-as-Code 选型探针（`docs/25-ai-exploration.md`）实测与修复记录

**结论**：原样提取 `docs/25-ai-exploration.md` 的 `probe_oss_candidates.py` 在本地 GitHub REST 模拟服务端的 6 项失败回归中仅通过 **1/6**（`2.906s`，5 项失败：缺 `--api-base`、不带 `GITHUB_TOKEN` 鉴权、静默吞掉 `/releases/latest` 的 403 限流、单仓 404 打崩整批处理、非法 slug 未本地拦截直接打公网）；按 `AGENTS.md:L15/L55` 写回修复后，**Suite A 升至 6/6，边界 Suite B 通过 4/4（总 10/10，`2.102s`，0 返工）**。
**证据分层**：本记录属于**文档直提脚本的本地真实 HTTP REST 模拟服务端实测（双套件 10 场景）**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 实测入口与修改前基线（Before：`1/6`，`2.906s`）

直接从 `docs/25-ai-exploration.md` 提取 `probe_oss_candidates.py` 完整代码块，在本地 `TCPServer` GitHub REST v3 模拟服务端上运行子进程 CLI 与核心函数回归：

| 用例 | 场景 | 修改前（Before） | 修改后（After） |
|---|---|---|---|
| T1 | `--api-base` 指向本地/GHES 端点 + `utm_*` URL 清理 | **FAIL**：未解析 `--api-base`，将其当作 `owner/repo` 请求公网报错 `rc=1` | **PASS**：`rc=0`，`stars=4200`，清理 `utm_source`/`utm_custom` 保留 `tab=readme` |
| T2 | 环境变量 `GITHUB_TOKEN` Bearer 鉴权 | **FAIL**：请求头 `Authorization=[None, None]`，无鉴权易撞 60 req/hr 限流 | **PASS**：自动携带 `Authorization: Bearer <token>` 与 `X-GitHub-Api-Version` |
| T3 | `/releases/latest` 返回 HTTP 403 限流 | **FAIL**：`except HTTPError: pass` 静默吞掉 403，`risk_flags=[]` 伪装成无 release | **PASS**：仅忽略 404，非 404 记录 `RELEASE_PROBE_HTTP_403` |
| T4 | 批量混合输入（有效仓 + 404 缺失仓） | **FAIL**：直接抛 `HTTPError: 404` 中断整批，有效仓无输出 | **PASS**：`rc=1`，输出完整 2 条 JSON（有效仓 `ok` + 缺失仓 `PROBE_HTTP_404`） |
| T5 | 非法 `owner/repo` slug（如 `not-a-valid-slug`） | **FAIL**：`rc=1` Traceback 打公网而非本地参数拒绝 | **PASS**：本地正则校验拦截并退出 `rc=2` |
| T6 | 无参数调用 | PASS（`rc=2`） | **PASS**（`rc=2`） |

## 2. 写回读者入口的有效改法（`docs/25-ai-exploration.md`）

1. **`argparse` CLI 与参数校验**：新增 `--api-base`、`--timeout`、`--fail-on-risk`，校验 `owner/repo` 正则与无 `..` 路径段，非法输入或非法参数零网络直接返回 `rc=2`；自动按序去重重复目标。
2. **认证与版本头**：`fetch_json` 读取 `GITHUB_TOKEN` / `GH_TOKEN` 注入 `Authorization: Bearer`，并显式声明 `X-GitHub-Api-Version: 2022-11-28`。
3. **批处理容错与精准异常分流**：单仓元数据请求失败返回结构化 `status="error"` 条目与 `PROBE_HTTP_<code>` / `PROBE_TRANSPORT_ERROR`，不中断其余候选；`/releases/latest` 仅放行 `404`（确无发布），非 `404` 或网络/JSON 异常显式写入 `RELEASE_PROBE_HTTP_<code>` / `RELEASE_PROBE_ERROR`。
4. **退出码契约与 Windows UTF-8 输出**：`sys.stdout.reconfigure(encoding="utf-8", errors="replace")` 防 Windows 管道编码异常；全量成功返回 `rc=0`，单仓错误或 `--fail-on-risk` 命中返回 `rc=1`，CLI 误用返回 `rc=2`。

## 3. 第二组边界任务复验（Suite B：`4/4`，与 Suite A 合计 `2.102s`，0 返工）

| 用例 | 边界场景 | 结果 |
|---|---|---|
| B1 | 已归档 + `NOASSERTION` 仓配合 `--fail-on-risk` 与 `ref`/`utm_id` URL 清理 | **PASS**（`rc=1`，双风险标记齐全，URL 干净无跟踪参数） |
| B2 | 重复传入同一仓库 + 合法 `/releases/latest` HTTP 404（确无 Release） | **PASS**（自动去重为 1 条，`latest_release=None`，`risk_flags=[]`，`rc=0`） |
| B3 | 非法 `--api-base ftp://bad` 与 `--timeout 0` | **PASS**（均零网络拒绝并返回 `rc=2`） |
| B4 | 混合批次含畸形 JSON 响应（`org/good` + `org/badjson`） | **PASS**（`rc=1`，有效仓保留 `ok`，坏响应标记 `PROBE_TRANSPORT_ERROR`） |

## 4. 适用边界与未验证项

- **适用**：技术探索期按 Search-as-Code 批量核验 GitHub / GHES 候选仓库的归档状态、SPDX 许可证与最新 Release，并接入 CI `--fail-on-risk` 门禁。
- **不适用 / 未验证**：未在真实公网大规模（>100 仓）并发限流退避（`X-RateLimit-Remaining` / `Retry-After`）或 GitHub Enterprise 私有 TLS 证书环境实测；不替代人工审查 `LICENSE` 原文与传递依赖；**他仓采用 = 0**；独立盲评标记为 **未评（`UNREVIEWED`）**。
