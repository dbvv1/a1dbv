# 自建循环收据、离线 A/B 评估、多端路径 Hook 与缓存计费跨模块实测（2026-12-18）

**结论（前三行）**：
1. 针对 R395 总审实测复现的 4 类跨模块读者入口缺陷（`docs/16` 收据被 `docs/21` 拒收且 Vitest 零测假绿、`docs/22` 在 Windows Monorepo 报 `WinError 2` 与缺 `node_modules`、`protect-paths.sh` 子包失明及 Kiro `bash -c`／锁文件放行、`docs/02` 在真实 Claude `stream-json` 报 `28/28` 假断且对 Codex 包含式缓存重复计费 `4.6×`），在根层统一修复并串联 9 个未修改下游入口完成 32 项端到端复验（原样指南 `1/32` → 改后指南 `32/32`，含 `floating-ui@c3042f1` 与 `oil-ui@6abfc51` 第二次独立复用 `8/8`）。
2. **何时选哪种做法／何时不适用**：自建单进程同步循环接 `TreeBoundVerificationReceipt` 用 [16 §4.6](../16-building-agents.md#46-可落地的最小-agent-循环参考实现110-行-python-stdlib)；离线候选补丁双向坏版校准接 [19](../19-experiments.md) 配对统计用 [22](../22-agent-evaluation.md)；编辑工具辅助防呆用 [`protect-paths.sh`](../../templates/generic/.claude/hooks/protect-paths.sh) 及多端 `PreToolUse` 守卫（**不替代** OS／容器沙箱与服务端鉴权）；离线请求前缀与多客户端会话日志单题成本对账用 [02 §6.2](../02-models-and-cost.md#62-诊断缓存前缀击穿点与核算单次通过真实总成本脚本)（**不替代**云端真实账单与跨机路由缓存命中）。
3. **证据分层**：本仓 10 套确定性单测属**样板自测**；跨 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51` 五座开源仓及 34 份 Claude Code `v2.1.294` + 真实 Codex CLI `exec --json` + 16 份 SWE-bench 公开轨迹属**外部公开仓库与真实轨迹重放实测**；**他仓采用 = 0**；独立第三方盲评因本地评审器配额 `429` 冷却记为**未评（`UNREVIEWED`）**。

## 1. 四类真实失败基线与根层修复对照

| 读者链路 | 实测复现的原样失败基线（`before`: `1/32`） | 根层修复与跨模块对齐（`after`: `32/32`） |
|---|---|---|
| **① `docs/16` 最小循环 → 未修改 `docs/21` / `validate_relay` / `validate_task`** | `_write_tree_receipt` 仅排 2 项非 `:(glob)` 模式，工作区含 `.claude_review_state.json`／`.turbo`／`.venv` 时树哈希漂移被 `docs/21` 与 `validate_task.py` `rc=1` 拒收；`_parse_verifier_counts` 双计 Vitest `Test Files 1 + Tests 5 = 6`、Jest `2 + 8 = 10`，且将 `No test files found`（退出 0）折算为 `(1, 0, False)` 假绿；Windows 下 `["npx", "vitest", ...]` 报 `[WinError 2]`；`atomic_edit` 放行 `.kiro`／`.gemini`／`.cursor`／`AGENTS.md`／`pnpm-lock.yaml` 却误拦 `.env.example` | 对齐 11 项 `:(glob,exclude)**/...` 规范树哈希与 `spec_revision`、阻断符号链接／NTFS Junction 工作区；剥离 `Test Files`／`Test Suites` 汇总行并闭锁零测退出 0（`ran=0, zero_effective=True`）；自动解析 `node_modules/.bin` 与 Windows `.cmd` 并固定 `stdin=DEVNULL`；补齐控制面与多生态锁文件写保护及 `.env.example` 安全模板放行 |
| **② `docs/22` 离线双向 A/B 评估 → 未修改 `docs/19` 配对审计** | Windows 下 `svelte@10fdca7` 跑 `["npx", "vitest", "run", ...]` 触发 `[WinError 2]`；分离 `git worktree` 缺 `node_modules` 报 `ERR_MODULE_NOT_FOUND`；传入 Monorepo 子包 `template_dir` 时漏判祖先 `.git` 退化为无 Git `copytree`（破坏复合校验器 `git rev-parse`）；双计 Vitest `11`／Jest `14` 且未拦 `overlay_files` 写穿挂载 `node_modules` | 自动上溯祖先 Git 根创建分离 worktree，按需挂载并在 `finally` 优先卸载只读 `node_modules`（含 `packages/*/node_modules`）且严禁 `overlay_files` 穿越挂载链接（零污染宿主）；自动抬升无子包配置的根级 Vitest 参数与跨平台 `.cmd` 解析；精确解析 `PASSED:5`／`PASSED:49` 并无缝导出供 `docs/19 --fail-on-confound` 消费的配对 JSONL |
| **③ `protect-paths.sh` + `protected-paths.txt` + `docs/01-agents/{ide-and-others,gemini-cli}.md`** | `protect-paths.sh` 与 `protected-paths.txt` 静默放行（`rc=0, out=''`）`.claude/settings*.json`、`.claude/hooks/*`、`.mcp.json`、`.vscode/mcp.json`、`.kiro/*` 及 `MultiEdit` `edits[]` 数组，且在未设 `CLAUDE_PROJECT_DIR` 的 Monorepo 子包内启动时因找不到根规则直接退 `0` 失明；Kiro `PreToolUse` 被 `bash -c "cp secret.txt .env"`／`sh -lc`／`pwsh -Command` 嵌套绕过，且与 Gemini CLI 守卫均放行子包 `../../pnpm-lock.yaml`／`uv.lock` | 纯 Bash 无外部命令依赖向上回溯最近含 `.claude/protected-paths.txt` 或 `.git` 的项目根（保留未传 `cwd` 时相对当前子包解析 `../../.env`），支持 `MultiEdit` `edits[]`（`deny` 优先于 `ask`，保持单次解析器调用契约，并在开启 `nocasematch` 前完成盘符大小写规范化）；扩展规则锁死跨端控制面／MCP 与 `*bun.lockb`；为 Kiro／Gemini 守卫补齐嵌套 Shell `-c`/`/c`/`-Command` 递归解包、多生态锁文件与祖先工作区根解析 |
| **④ `docs/02` 缓存前缀诊断与单题总成本核算** | `--jsonl` 对真实 Claude Code `v2.1.294` `A-haiku-0.jsonl`（`stream-json`）逐行硬比事件流，误报 `28/28`（34 份真实轨迹 `34/34`）`broken_transitions`（`rc=1`）；对 OpenAI Codex CLI `exec --json` `turn.completed` 漏读 `cached_input_tokens`（`0`）且未从包含式 `input_tokens` 扣减，导致 `220k/200k` 样本计费虚高 `4.6×`（`$0.69` vs `$0.15`）；漏读 Claude 项目会话嵌套 `message.usage` 与 Gemini 包含式 `cachedContentTokenCount` | 保留原始请求载荷逐字节比对不变，新增自动归一 Claude `stream-json`（34/34 真实轨迹 `0` 假断，中段重排 `init.tools` 仍精准退 `1`）、Claude 项目会话、Codex `exec --json` 与 SWE-bench 步级轨迹；统一识别包含式缓存口径（`uncached = max(0, raw_in - cache_read)`），`220k/200k/2k` 精确还原 `$0.15`，并在 `C-sonnet-1`（`>88%`）与冷分叉子代理 `S-haiku-1`（`59.7%`）上复现缓存命中落差 |

## 2. 第二次独立复用与未修改下游验收链（`R01`–`R08`）

- **`floating-ui/floating-ui@c3042f1`（未参与定向特化的第二座 TypeScript Monorepo）**：
  - `packages/core` 子包无 `CLAUDE_PROJECT_DIR` 启动 `protect-paths.sh`（含 `MultiEdit`）、Kiro `bash -c` 与 Gemini 守卫全部精准拦截 `../../pnpm-lock.yaml`、`../../.vscode/mcp.json` 与 `../../.env`（`R01`）；
  - 未修改 `docs/07` `run_isolated_slice.sh` 切片内运行 `docs/16` `run_agent_loop`（含 `.claude_review_state.json` 与 `.turbo`），精确记录 `tests_ran=49`（消除原样 `53` 虚高），收据一次通过未修改 `docs/21`、`docs/09 --scope packages/core --enforce-receipt`、`validate_relay.py`、`validate_task.py` 与 `check_execution_snapshot.py`（`R02`）；
  - `docs/22` 对 `packages/core` 子包建立祖先 Git worktree 完成双向坏版校准（`PASSED:49`），导出配对臂 JSONL 一次通过未修改 `docs/19 --fail-on-confound`（`R03`）。
- **`oil-oil/oil-ui@6abfc51`（第二座多语言前端技能仓）与留出轨迹集**：
  - `skills/oil-motion-effect` 子包跨三端守卫拦截 `../../.claude/hooks/protect-paths.sh`、`../../uv.lock` 与 `sh -c` 写 `.env`（`R04`）；
  - `docs/16` 阻断 `.kiro` 自改并产出规范树收据（忽略 `.cache` 与 `.claude_review_state.json`），通过 `docs/21`、`validate_relay`、`validate_task`、`check_public --diff` 与 `prepare_git_delivery` 全链（`R05`）；
  - `docs/22` 双向校准拦截 `TAMPERED_PROTECTED_TEST:SKILL.md` 并通过 `docs/19`（`R06`）；
  - `docs/02` 通过留出的 `C-sonnet-1`、`S-haiku-1`、`r344` Codex `markdown` 轨迹与 16/16 SWE-bench 公开轨迹（`R07`）；5 份修改内联脚本均保持 `0` AST `assert` 并通过 `-B`／`-B -O` `--selftest`（`R08`）。

## 3. 适用边界与未验证项

- **环境与依赖**：原生 Windows 11 + Python `3.13.5` + Git Bash + Node `v22.23.2` 实测通过；本机未安装 `jq` CLI，`protect-paths.sh` 已验证隔离 `PATH` 下 `python3` 与 `python` 双后端及 `bash -n` 语法，**本机 `jq` 运行分支标记为「未运行」**。
- **安全与计费边界**：客户端 Hook 与 `atomic_edit` 词法／路径守卫仅提供工作区防呆，**不构成**对抗任意宿主机进程、符号链接竞态（TOCTOU）或恶意 MCP Server 的内核安全边界；`docs/02` 离线计费基于公开单价与 `usage` 字段对账，**云端网关实时路由驱逐、TTL 过期与订阅账单实扣标记为「未验证」**。
- **外部采用与独立评审**：**他仓采用 = 0**；因 `agy` 与 `codex` 本地配额处于 `429` 冷却期，本轮保留完整待评材料包，独立第三方盲评如实标记为**未评（`UNREVIEWED`）**。
