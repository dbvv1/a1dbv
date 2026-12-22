# 回环安全探针、MCP 无状态协商、仓库转移与 Monorepo 就绪度／无头回执跨模块实测（2026-12-18）

**结论（前三行）**：
1. 针对七份核心指南与决策页实测复现的 5 类跨模块失败基线（`docs/10` 回环探针在死路由与有状态 MCP 会话门禁上返回 `rc=0` 假绿且 `--help` 崩溃；`docs/04` Streamable HTTP 探针在纯 SEP-2567 无状态服务端默认崩溃、跨源 `302` 重定向泄漏 `Authorization` 且 `int53` 子串匹配漏判浮点数舍入；`docs/25` 选型探针漏检 GitHub 仓库所有权转移／改名；`docs/24` 就绪度体检在 Monorepo 子包漏计祖先指令预算、`\b@` 正则与路径模式漏检 Python／子包 `skip` 及暂存空白／未跟踪冲突标记；`docs/01-agents/gemini-cli` 与 `docs/22` 在缺 `jq` 的 Windows Git Bash 报 `rc=127` 且 `docs/decisions/verification.md` 浅检出 `&&` 在 `set -e` 下穿透及 `*.py` 非递归漏搜），在根层统一修复并串联 9 个未修改下游验收入口完成 32 项端到端复验（原样指南 **`1/32`** → 改后指南 **`32/32`**，含 `floating-ui@c3042f1` 与 `oil-ui@6abfc51` 第二次独立复用 `8/8`）。
2. **谁应选哪种做法／何时不适用**：本地启动带 HTTP／SSE／WebSocket 控制面的 Agent 或 MCP 服务前用 [10 §3.5](../10-security.md#35-最小隔离落地配方linux-bwrap-凭据遮蔽启动器与本地回环守护进程-cswsh-自检) 核基线可达与 `Host`／`Origin` 拒绝（**不替代**鉴权令牌与 OS 网络隔离）；接入或自维护 Streamable HTTP MCP 用 [04](../04-mcp.md#streamable-http2026-07-28-ga端到端契约自检脚本) 自动协商有状态／SEP-2567 无状态契约并衔接 `check_mcp_pinning_and_oauth.py` 锁摘要；技术选型与仓前体检分别用 [25](../25-ai-exploration.md) 与 [24](../24-community-workflows.md)；无头 CLI 回执与跨提交回归核验分别用 [01-agents/gemini-cli §4](../01-agents/gemini-cli.md#4-无头-json-流水线集成headless-ci--波次调用)、[22](../22-agent-evaluation.md) 与 [verification](../decisions/verification.md#已有补丁同一条回归要真正跑到旧新两份实现)。
3. **证据分层**：本仓 10 套确定性单测（`283` 项）与 3 份内联 Python 脚本 `-B`／`-B -O` `--selftest` 属**样板自测**；跨 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51` 五座公开仓库与本地 HTTP／MCP 回环服务的 32 项前后对照属**外部公开仓库跨模块实测**；**他仓采用 = 0**；独立第三方盲评按实时评审回执如实标注。

## 1. 五类真实失败基线与根层修复对照

| 读者链路 | 实测复现的原样失败基线（`before`: `1/32`） | 根层修复与跨模块对齐（`after`: `32/32`） |
|---|---|---|
| **① `docs/10` 回环安全探针 × `docs/04` Streamable HTTP `2026-07-28` 探针 → 未修改 `check_mcp_pinning_and_oauth.py`** | `docs/10` 对 `404` 错误路径或需会话初始化的 `POST`-only MCP 服务（`GET` 返 `405`、未初始化 `ping` 返 `400`、但 `initialize` 完全敞开无 `Host`/`Origin` 校验）全部判 `accepted=False` 并误报 `rc=0` 假绿，`--help` 抛 `int('--help')` 异常且缺 `--token`；`docs/04` 对纯 SEP-2567 无状态服务端（`initialize` 返 `-32601`）直接报 `rc=2`，跨源 `302` 重定向把 `Authorization: Bearer` 泄漏给异源主机，且 `str(9007199254740993) in serialized` 在结构化字段已被舍入为 `9007199254740992` 而日志回显原串时误判通过 | `docs/10` 增加合法回环基线预检（`GET` 与 `POST initialize` 均不可达时 `rc=2` 闭锁）、改用 `initialize` 与会话绑定 `ping` 探测有状态 MCP、支持 `--token`/`--json-out`/`--selftest`；`docs/04` 自动协商 SEP-2567 无状态回退、内置 `_SafeMcpRedirectHandler` 跨源剥离 `Authorization` 与 `Mcp-Session-Id` 并阻断 HTTPS→HTTP 降级、递归核验 `structuredContent` 与 JSON `content[].text` 精确 64 位整数并输出 `tools` 列表直连 `check_mcp_pinning_and_oauth.py pin/verify` |
| **② `docs/25` Search-as-Code 选型探针** | GitHub 仓库发生所有权转移或改名后 API 返回 `200` 与新 `full_name`，原脚本仍盖章请求 `slug` 且 `risk_flags=[]`（`rc=0` 漏检供应链转移风险），缺 `--json-out` 与 `--selftest` | 对比 `meta["full_name"]` 与请求 `owner/repo`（忽略大小写），不一致时记录 `actual_full_name` 并追加 `REPO_TRANSFERRED_OR_RENAMED:<full_name>`（`--fail-on-risk` 触发 `rc=1`），补齐防符号链接／Junction 的 `--json-out` 与双模式 `--selftest` |
| **③ `docs/24` 5 分钟仓库就绪度体检** | 在 Monorepo 子包执行时漏计仓根 `AGENTS.md`／`CLAUDE.md`（报 `0` 字节）；漏检暂存区行尾空白与未跟踪新文件 `<<<<<<<` 冲突标记；ERE `\b@unittest\.skip` 词边界恒假导致 `bottle@4bf4816` 检出 `0` 条，且缺 `:(glob)` 递归路径在 `xyflow`（18 处）、`floating-ui`（4 处）、`oil-ui`（32 处 skip + 5 处端口）全部漏报 | 自动上溯 `git rev-parse --show-toplevel` 累加仓根到当前子包指令链字节（输出 `TOTAL_INSTRUCTION_BYTES`）；同检工作树／暂存区 `--check` 与未跟踪冲突标记；改用无 `\b@` 缺陷的跨语言 `skip/fixme/todo/xit` 正则、纳入 `127.0.0.1` 与 `4173` 端口并以 `:(glob)` 全树扫描 |
| **④ `docs/01-agents/gemini-cli` §4 无头 JSON 包装与 `docs/22` Porcupine 跳测复核** | 在未预装 `jq` 的 Windows Git Bash 执行均报 `rc=127`（`jq: command not found`）；`gemini-cli.md` 正文推荐 `json` 与 `stream-json` 双格式但脚本仅支持单对象 `.response`，遇后台尾窗截断 JSON 无专用诊断码；`docs/22` 未清理 `mktemp -d` 临时目录 | `gemini-cli.md` 优先用 Python 3（无 Python 时回退 `jq`）同时解析单对象 `json` 与 `stream-json` JSONL 事件流，拦截空输出、错误事件与残缺 JSON 尾窗（返回 `exit 65`）并保留 `42`/`53` 退出码；`docs/22` 补 `trap 'rm -rf "$work"' EXIT` 与 Python 3 无缝回退，原样产出 `49 / 49 / 36` 汇总与 3 条跳测 TSV |
| **⑤ `docs/decisions/verification.md` 旧／新双版本回归与跨提交子树检索** | 浅检出缺历史 SHA 时，`git cat-file -e "$old^{commit}" && ...` 因位于 `&&` 左侧被 POSIX `set -e` 静默放行，继续执行 `mktemp` 与 `git show` 写出空文件后报错，且硬编码 `python3` 未避开 Windows 商店占位符；第 114 行写明递归用 `**/*.py`，第 120／128 行代码却写成单星号 `:(top,glob)path/to/scope/*.py`（在 `svelte/packages/svelte` 漏搜嵌套源码） | 改为显式 `for rev in "$old" "$new"` 预检并在缺对象时输出 `git fetch --depth 1` 指引立即 `exit 2`，探测可用 `python3`/`python` 并把 `9009` 纳入解释器启动失败守卫；同步将 Bash 与 PowerShell 5.1 跨提交 `git grep` 路径修正为 `:(top,glob)path/to/scope/**/*.py` |

## 2. 第二次独立复用与未修改下游验收链（`R01`–`R08`）

- **`floating-ui/floating-ui@c3042f1`（第二座 TypeScript Monorepo 独立复用）**：
  - 在 `packages/core` 子包目录运行 `docs/24` 就绪度体检，准确上溯仓根 `AGENTS.md` 预算并检出 4 处潜藏跳过标记（`R01`）；Bash 与 PowerShell 5.1 跨提交子树 `git grep` 递归命中 `packages/core/src/**/*.ts` 且双端结果完全一致（`R02`）；
  - `docs/10 --token` 对开启静态 Bearer 鉴权但漏验 `Host`/`Origin` 的回环端点精准检出 DNS 重绑定与跨源风险（`rc=1`，`R03`）；
  - 从 `packages/core` 子包串联未修改 `docs/07` `run_isolated_slice.sh`、`docs/24`、`docs/21` `precheck_sliding_replay`、`validate_relay.py`（含 `packages/dom` 越界写阻断）、`validate_task.py`、`check_execution_snapshot.py`、`check_repo.py`、`check_public.py --diff` 与 `prepare_git_delivery.py` 全链路通过（`R04`）。
- **`oil-oil/oil-ui@6abfc51`（多技能开源仓第二次独立复用）**：
  - 在 `skills/oil-motion-effect` 子目录运行 `docs/24` 就绪度体检，同时检出全仓跳测温床、固定回环端口与未跟踪 `<<<<<<<` 冲突标记（`R05`、`R06`）；
  - `docs/25 --json-out --fail-on-risk` 落盘双仓选型台账，放行干净 MIT 仓并拦截所有权转移仓 `REPO_TRANSFERRED_OR_RENAMED`（`R07`）；
  - 从 `skills/oil-motion-effect` 串联隔离切片、无头 CLI JSON 回执校验与全套未修改下游交付门禁一次通过（`R08`）。

## 3. 适用边界与未验证项

- **环境与依赖**：原生 Windows 11 + Python `3.13.5` + Git Bash + PowerShell `5.1` + Node `v22.23.2` 实测通过；本机未装 `jq` CLI（`protect-paths.sh`、`gemini-cli.md` 与 `docs/22` 的 `jq` 分支标**未运行**，Python 3 分支已实测），浅克隆冻结对象套件 `test_absorption_batch` 维持**未运行**。
- **安全与协议边界**：`docs/10` 回环探针与 `docs/04` Streamable HTTP 探针仅在授权本地回环／受控测试端点做确定性协议与头部契约核验，**不覆盖**在线 OAuth 2.1 + CIMD 动态身份提供商交互、`Last-Event-ID` 断线重连及真实浏览器 DNS 重绑定攻击链；`docs/25` REST API 元数据核验**不替代** `LICENSE` 全文法务审查；**他仓采用 = 0**。
