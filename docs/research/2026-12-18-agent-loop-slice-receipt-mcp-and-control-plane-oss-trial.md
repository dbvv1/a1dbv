# 自建／纯 Shell Agent 循环、隔离 Worktree 切片收据、MCP 无状态协商与全链路 `CLAUDE.local.md` 控制面五仓实测（2026-12-18）

1. **结论**：按读者从「自建或纯 Shell 执行循环／隔离 Worktree 切片 → 远端 `2026-07-28` MCP 工具调用 → 绑定 Git Tree 收据 → 下游任务验收与评审分流」的跨模块路径实跑，原样指南在五座真实开源仓上 **`0/32` 通过**（主测四仓 `0/24`、第二独立仓复用 `0/8`）；在根层统一修复四簇接缝缺陷后，同输入复测 **`32/32` 全部通过**，且直连未修改的 `scripts/validate_task.py --tree-receipt --worktree`、`docs/21-agent-patterns.md`（`verify_receipt.py`）与 `scripts/check_execution_snapshot.py --verify-sources --git-repo` 零改动跑通。
2. **核心增量**：封堵了 `docs/16` 与 `docs/01-agents/open-source-agents` 中 Shell 工具改写 `.git/hooks`／`config.worktree`／`CLAUDE.local.md` 仍签发绿灯收据、幂等脏验证器在第二轮重采样 `pre_tree` 后绕过防脏校验、非测试日志 `"Step 1 passed"` 绕过 `collected 0 items` 零测守卫、MCP `2026-07-28` 客户端在 `SEP-2567` 无状态服务（`initialize -> -32601`）上中断与跨源 `302` 重定向泄漏 `Bearer`／`Mcp-Session-Id`（含 Python `urllib` `.capitalize()` 生成 `Mcp-session-id` 键名陷阱），以及 `docs/07` 相对 `SLICE_RECEIPT_PATH` 落入主工作区／切片树自毁 `tree_sha`、漏挂 `skills/*` 与 `apps/*` `node_modules`，并补齐 `08`/`09`/`20`/`24`/`decisions/long-tasks` 对被真实开源仓 `.gitignore` 忽略的 `CLAUDE.local.md` 与 `.env*` 的全链路治理闭环。
3. **证据分层与未验证边界**：本仓离线单测（15 套 `361` 项 + 3 套实验夹具 `57/57` + 9 个内联脚本 `-B`/`-B -O` 双模式自测）、五座外部开源仓隔离实测（`32` 项）与**他仓采用 = `0`**、**独立盲评 = `未评`**（本地评审端处于 429 配额冷却期，未重刷）分开记录；POSIX `jq` 分支、浅克隆历史包与在线多模型实扣净收益未在本次离线环境复跑。

## 1. 测试对象与跨模块链路

- **上游与中游被测入口（8 篇指南／决策页）**：
  - [`docs/16-building-agents.md`](../16-building-agents.md) §4.6（`run_agent_loop`、`run_bash`、`atomic_edit`、`_init_mcp_http_session`、`_call_mcp_with_session`、`_parse_verifier_counts`、`_write_tree_receipt`）
  - [`docs/01-agents/open-source-agents.md`](../01-agents/open-source-agents.md) §5.1（`run_minimal_bash_loop`、宽限轮收据与工作树控制面摘要）
  - [`docs/07-workflows.md`](../07-workflows.md) §7（`scripts/run_isolated_slice.sh` 隔离切片执行与收据生成）
  - [`docs/08-multi-agent.md`](../08-multi-agent.md)（`verify_multi_agent_dispatch.py`）、[`docs/09-review-and-quality.md`](../09-review-and-quality.md) §3.3（`triage_diff.py`）、[`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md) §7.3（`unattended_wave_runner.py`）、[`docs/24-community-workflows.md`](../24-community-workflows.md) §7（5 分钟就绪度体检）、[`docs/decisions/long-tasks.md`](../decisions/long-tasks.md)（`verify_handover_receipt`）
- **未修改的实际下游验收入口（3 项）**：
  - [`scripts/validate_task.py`](../../scripts/validate_task.py)（`--tree-receipt --worktree`）
  - [`docs/21-agent-patterns.md`](../21-agent-patterns.md) §2（`verify_receipt.py --repo --receipt --require-gate`）
  - [`scripts/check_execution_snapshot.py`](../../scripts/check_execution_snapshot.py)（`--verify-sources --git-repo`）
- **受检外部开源仓库（固定提交隔离 `git worktree`）**：
  - 主测四仓（`P01–P24`）：`sveltejs/svelte@10fdca7`（`packages/svelte`）、`xyflow/xyflow@1bc405c`（`packages/system`）、`oil-oil/oil-ui@6abfc51`（仓根、`skills/oil-motion-effect`、`apps/demo`）、`bottlepy/bottle@4bf4816`
  - 第二独立仓复用（`R01–R08`）：`floating-ui/floating-ui@c3042f1`（`packages/utils`、`packages/core`）

## 2. 四簇实测失败基线与根因修复对照

| 缺陷簇与探针编号 | 原样指南实测失败现象（`before`：`0/32` 通过，`304.55s`） | 根因定位、首轮返工与修复动作 | 改后复测与下游连测结果（`after`：`32/32` 通过） |
|---|---|---|---|
| **C1. 自建生产循环 Shell／控制面／脏验证器与 MCP `2026-07-28` 协商剥权**（`P01–P06`、`R01–R02`） | ① Windows 下 `run_bash` 调 `cmd.exe`，POSIX 管道探查失败（`P01`/`R01`）；② `atomic_edit` 放行 `CLAUDE.local.md` 与 `.github/copilot-instructions.md`（`P02`/`R02`），且 `bash` 工具改写 `.git/hooks` 或 `CLAUDE.local.md`、脏验证器改写 `README.md` 与 NTFS Junction `receipt_out` 均签发 `satisfied` 收据（`P03`/`P04`）；③ 遇 `SEP-2567` 无状态 MCP（`initialize -> -32601`）报 `MCP_RPC_ERROR(-32601)` 中断（`P05`），跨源 `302` 泄漏 `Authorization: Bearer` 与 `Mcp-session-id`（`P06`）。 | `run_bash` 优先定位 Git Bash 并注入祖先 `node_modules/.bin`；对 `.git`（含 `config.worktree`）与剪枝工作树控制面做前后 SHA-256 摘要守卫；**首轮复测返工**：发现幂等脏验证器在第 1 轮污染 `README.md` 后，第 2 轮无工具调用时重采样 `pre_tree` 会误判树未变，遂固定 `agent_tree` 与 `dirty_tainted` 标记（仅在 Agent 工具合法写入且未染脏时推进）；补齐 `_check_nonsymlink(receipt_out)`、`_SafeMcpRedirectHandler` 与 `-32601`/`404`/`405` 无状态回退。 | `8/8` 通过：Svelte Vitest、Bottle `unittest`、Oil-UI 实测与无状态 MCP 双步 `input_required` 续接产出的收据全部通过未修改的 `validate_task.py` 与 `docs/21` `verify_receipt.py`。 |
| **C2. 纯 Shell 循环工作树控制面篡改与验证器非测试短语假绿**（`P07–P12`、`R03–R04`） | ① `open-source-agents.md` 仅哈希 `git-common-dir`，漏拦子包 `CLAUDE.local.md`、宽限轮 `.env.production` 与链接工作树 `config.worktree` 篡改及 Junction `receipt_out`（`P07`/`P08`/`P10`/`R03`）；② `_parse_verifier_counts` 用非锚定 `\b(\d+)\s+passed\b` 把 `"Preflight step 1 passed"` 计为通过用例，在后接 `collected 0 items` 或 `oil-ui` `32/32` 全跳过套件时触发假绿，且漏计 TAP `# skip 1`（`P09`/`P11`/`P12`/`R04`）。 | 联合哈希 `(common_dir, git_dir)` 与剪枝工作树控制面（覆盖正常提交与宽限轮收据落盘前），同步接入 `dirty_tainted` 防脏锁与 `_check_nonsymlink(receipt_out)`；在 `open-source-agents.md` 与 `docs/16` 统一优先阻断 `ZERO_TEST_RE`、补齐 TAP `# skip N`，并收敛为结构化运行器摘要解析。 | `8/8` 通过：控制面与 `.env*` 篡改均返回 `control_plane_tampered` 且零收据泄露；全跳过与零测混合日志全部拒止，干净宽限轮补丁直通 `validate_task.py`。 |
| **C3. 隔离切片运行器收据越界／自污染、多目录依赖挂载与控制面守卫**（`P13–P18`、`R05–R06`） | `docs/07` `run_isolated_slice.sh` 允许相对 `SLICE_RECEIPT_PATH="./..."` 写入主工作区或切片工作树（`P13`/`P14`/`R05`/`R06`，`rc=0`）并放行 NTFS Junction 仓库／收据路径（`P14`/`P18`）；仅挂载 `packages/*/node_modules` 导致 `oil-ui/skills/*` 与 `apps/*` 工具报 `rc=127`（`P16`/`P24`）；`SLICE_AGENT_CMD` 篡改 `CLAUDE.local.md` 或 `WT_GIT_DIR/config.worktree` 及混合 `collected 0 items` 均静默退 `0`（`P15`/`P17`/`R06`）。 | 在 `git worktree add` 前基于调用目录解析并校验无符号链接／联接点且强制 `SLICE_RECEIPT_PATH` 落在主工作区与切片树之外；扩展挂载／回滚卸载至 `packages`/`skills`/`apps` 并上溯注入 `node_modules/.bin`；联合摘要 `GIT_COMMON_DIR`、`WT_GIT_DIR` 与工作树控制面（篡改退 `3`），门禁新增 `ZERO_TEST_RE` 与 `# skip` 拦截（退 `5`）。 | `8/8` 通过：非法／越界收据路径稳定退 `2`、控制面篡改退 `3`、混合零测退 `5`；合法外部相对收据全部通过 `validate_task.py` 与 `docs/21`。 |
| **C4. 全链路 `CLAUDE.local.md`、`.env*`（含 `.gitignore` 忽略项）与宿主指令链预算一致性**（`P19–P24`、`R07–R08`） | `docs/08`（`rc=0`）、`docs/20`（`rc=0`）与 `decisions/long-tasks`（落入 `rc=6` 而非保护码 `rc=5`）均漏锁 `CLAUDE.local.md`（`P19`/`P20`/`P21`/`R07`）；`docs/09` 漏将 `CLAUDE.local.md`、`.github/copilot-instructions.md`、`.cursor/mcp.json` 与 `.env.production` 标为 `HIGH_HUMAN_SCRUTINY`（`P22`/`R08`）；`docs/24` 忽略 `CLAUDE.local.md` 对原生 `AGENTS.md` 回退的抑制规则（`P23`/`R08`）。 | 在 `08`、`20`、`decisions/long-tasks` 补齐根与子包 `CLAUDE.local.md` 控制面锁；**首轮复测返工**：发现 `svelte`、`xyflow`、`floating-ui` 的 `.gitignore` 默认忽略 `CLAUDE.local.md`，使 `docs/20` `git add -A` 与 `docs/09` `git ls-files --others --exclude-standard` 漏检磁盘新建控制面文件（宿主仍照常加载），遂在 `20` 补充 `_worktree_locked_digest` 磁盘锁摘要、在 `09` `--worktree` 补充剪枝磁盘未跟踪控制面／`.env*` 扫描；在 `24` 修正 `@AGENTS.md` 导入抑制；串联 `P24` 四阶闭环。 | `8/8` 通过：三处编排／交接门禁（含 `.gitignore` 忽略路径）均阻断 `CLAUDE.local.md`，`09` 与 `24` 字节级精确分流，`oil-ui` 四阶端到端流水线产出 `execution_evidence_status="verified"`。 |

## 3. 仓库门禁与适用边界

- **本仓回归与门禁**：9 个内联 Python 脚本（`0` AST `assert`）通过 `python -B` 与 `python -B -O` `--selftest`；已改章节内联 Bash 与全仓 `16` 个 `.sh` 脚本通过 `bash -n`；`15` 套离线 Python 单测 `361` 项（`357` 通过、`4` 项平台 POSIX FIFO 跳过）与 `3` 套离线实验套件 `57/57` 全绿；`scripts/check_repo.py` `0` 错误、`scripts/check_public.py` `0` 命中、`git diff --check` `0` 错误。
- **何时适用 vs 何时不适用**：
  - **适用**：自建或嵌入单进程同步 Coding Agent 循环、使用 `git worktree` 跑隔离重构切片、接入有状态或 `SEP-2567` 无状态 `2026-07-28` HTTP MCP 端点，以及在多客户端共用 Monorepo 中防范控制面自改与零测假绿。
  - **不适用／未验证**：进程内路径与摘要检查不能替代不可信代码所需的容器／MicroVM 内核级只读挂载（见 [`docs/10-security.md`](../10-security.md) §3.7）；跨模型在线长程任务实扣费用净收益尚未在配额恢复后做同模型双臂重放，外部项目真实采用数仍为 `0`。
