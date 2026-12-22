# 2026-12-12 跨指引实测：无人值守波次运行器与 Worktree / Diff 评审串联交接

> **证据层级与诚实边界声明**
> - **已实测**：从实际读者入口 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)（§7.3 `unattended_wave_runner.py`）与 [`docs/09-review-and-quality.md`](../09-review-and-quality.md)（`score_diff_review_risk.py --worktree`）逐字提取脚本，在本地隔离多 Worktree 真实 Git 仓库（串联 [`docs/07-workflows.md`](../07-workflows.md) 的并行 `git worktree` 切片流程）执行修改前/后两套跨指引任务与边界校验（含常规 Python 与 `python -O` 双模式）。
> - **未验证**：未在真实在线 LLM 多波次长跑、真实远程 `git push`/`gh pr create` 审批重放或 Linux/macOS 容器中重复验证（标为**未验证**）。
> - **独立盲评状态**：**未评（`UNREVIEWED`）**（本地独立盲评后端处于配额冷却，未给主观分数）。
> - **他仓采用**：`0`（仅本仓本地跨指引实测与文档回写，不以新增合成检查器计为成功）。

## 1. 实际读者任务与入口

开发者按以下三条主线指引串联执行无人值守长程切片：
1. 按 [`docs/07-workflows.md`](../07-workflows.md) 创建两个并行 `git worktree`（`slice/wave-1`、`slice/wave-2`）；
2. 在每个 Worktree 内按 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md) §7.3 运行 `unattended_wave_runner.py`，由代理执行变更与测试门禁并签发 `verified_tree_sha`；
3. 波次通过后交由 [`docs/09-review-and-quality.md`](../09-review-and-quality.md) 的 `score_diff_review_risk.py --worktree` 扫描该 Worktree 的 diff 与未跟踪文件并输出评审分层。

## 2. 修改前基线失败路径（`2/10` 通过，耗时 `17.833s`）

直接逐字提取修改前的 `unattended_wave_runner.py` 与 `score_diff_review_risk.py` 运行任务一（6 项跨指引交接校验）与任务二（4 项边界校验），仅通过 **`2/10`**（任务一 `1/6`，任务二 `1/4`），暴露 5 类真实失败路径：

| 编号 | 场景 | 修改前结果 | 真实失败根因 |
|---|---|---|---|
| `T1.1` | 代理输出 `deferred_actions` 后交接 `09` 风险评分器 | **FAIL**（`?? pending_approvals.jsonl` 污染 `wt1`） | `deferred_path` 硬编码为 `repo / "pending_approvals.jsonl"`，直接污染 Worktree 工作区与下游 `git status` / `09` 未跟踪文件扫描 |
| `T1.2` | `agent_cmd` 异常崩溃（`exit 1`，未改文件，基线单测仍绿） | **FAIL**（返回 `rc=0`, `status="verified"`） | `run_wave` 未检查 `ag.returncode`，将代理崩溃静默误判为绿灯通过 |
| `T1.3` | Windows 下新建大写路径 `.GitHub/workflows/ci.yml` | **FAIL**（返回 `rc=0`, `status="verified"`） | `p.startswith(locked_prefixes)` 区分大小写，在大小写不敏感文件系统上被新未跟踪大写路径绕过 |
| `T1.4` | 挂起 `agent_cmd`（`sleep 5`）配合 `--step-timeout 1.5` | **FAIL**（`rc=2` 未知参数） | `subprocess.run` 无超时保护且 CLI 缺少 `--step-timeout` |
| `T1.5` | 失败 `unittest`（`Ran 5 tests ... FAILED`）与成功 `node --test`（`# pass 4`） | **FAIL**（失败 `unittest` 误报 `passed_tests=5`；`node --test` 误报 `0` 并熔断） | `parse_gate_counts` 未按 `returncode != 0` 清零通过数，且未识别 `node --test` 的 `# pass N` / `# skipped N` |
| `T1.6` | 正常功能波次签发 `verified_tree_sha` 并交接 `09` 评分器 | PASS | 基线正常路径通过（`STANDARD_RECEIPT_REVIEW`） |
| `T2.1` | CLI 传入自定义 `--locked-prefix src/protected/` | **FAIL**（`rc=2` 未知参数） | 锁路径前缀仅支持函数默认参数，无法从 CLI 注入 |
| `T2.2` | `wt1`/`wt2` 双并行 Worktree 各自入队 `deferred_actions` | **FAIL**（两 Worktree 均被污染且未落入独立 `git-dir`） | 未解析 `git rev-parse --git-dir` 实现按 Worktree 隔离的队列落盘 |
| `T2.3` | 非法参数 `--step-timeout 0` | **FAIL**（报未知参数而非显式参数校验） | 缺少 `--step-timeout > 0` 入口校验 |
| `T2.4` | 门禁阶段篡改源码文件触发测后树校验 | PASS | 既有 `halted_post_gate_mutation` 守卫生效 |

## 3. 写回实际读者入口的改法

改动仅回写至 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md) §7.3（无新增合成检查器）：
1. **按 Worktree 隔离的非污染审批队列**：新增 `resolve_git_dir(repo)`（基于 `git rev-parse --git-dir`），默认将 `pending_approvals.jsonl` 写入 `<git-dir>/pending_approvals.jsonl`（同时支持 `--queue-path` 覆写），消除 Worktree 脏文件污染并天然隔离并行 Worktree。
2. **拦截代理非零退出伪绿**：在进入 `snapshot_tree_and_diff` 与 `gate_cmd` 前检查 `ag.returncode != 0`，将代理 stderr/stdout 纳入 `error_signature` 同错熔断（`halted_agent_error` / `halted_same_error:<sig>`），杜绝代理崩溃被基线绿灯掩盖。
3. **大小写不敏感锁路径 + CLI `--locked-prefix`**：统一按 `/` 与 `.lower()` 匹配锁路径前缀，并支持可重复 `--locked-prefix` CLI 参数追加保护目录。
4. **单步超时熔断 `--step-timeout`**：为 `agent_cmd` 与 `gate_cmd` 传入 `timeout=step_timeout`（默认 `120.0`，`<= 0` 时返回 `rc=2`），捕获 `subprocess.TimeoutExpired` 返回 `status="halted_timeout"` 与 `rc=1`。
5. **多测试框架与失败门禁计数修正**：`parse_gate_counts(gate_log, returncode)` 在 `returncode != 0` 时固定返回 `passed_tests=0`，并补充解析 `node --test` 的 `# pass N` 与 `# skipped N`。

## 4. 修改后复测结果（`10/10` 通过，0 次返工）

重新从修改后的 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md) 逐字提取脚本复跑同一套跨指引任务与边界校验：

| 运行模式 | 任务一（跨指引交接） | 任务二（边界校验） | 总通过率 | 用时 | 返工次数 |
|---|---|---|---|---|---|
| 修改前（常规 Python） | `1/6` | `1/4` | `2/10` | `17.833s` | — |
| 修改后（常规 Python） | **`6/6`** | **`4/4`** | **`10/10`** | `24.525s` | `0` |
| 修改后（`python -O`） | **`6/6`** | **`4/4`** | **`10/10`** | `24.717s` | `0` |

关键核验点：
- `T1.1` / `T2.2`：`git status --short` 仅显示业务改动 `M src/calc.py`（`worktree_file_exists=false`），审批队列写入各自 Worktree 独立 `git-dir`，下游 `score_diff_review_risk.py --worktree` 干净返回 `STANDARD_RECEIPT_REVIEW`。
- `T1.2`：`agent_cmd` 返回 `rc=1` 时触发 `halted_same_error:78c6b979bf9c1255`（`rc=1`），不再误判 `verified`。
- `T1.3` / `T2.1`：`.GitHub/workflows/ci.yml` 与自定义 `--locked-prefix src/protected/` 均被拦截为 `halted_diff_or_locked_surface`（`rc=1`）。
- `T1.4` / `T2.3`：`--step-timeout 1.5` 捕获挂起代理返回 `halted_timeout`（`rc=1`）；`--step-timeout 0` 立即返回 `rc=2`。
- `T1.5`：失败 `unittest` 返回 `passed_tests=0`（`rc=1`）；`node --test` 返回 `passed_tests=4` 与 `status="verified"`（`rc=0`）。

## 5. 适用边界与已知限制

- **Windows `shell=True` 子进程管道滞留边界**：在 `T1.4`（`--step-timeout 1.5` 对 `sleep 5`）实测中，虽然脚本正确捕获 `TimeoutExpired` 并输出 `halted_timeout`（`rc=1`），但实测总耗时 `5.856s`——因为 Windows 下 `subprocess.run(..., shell=True, timeout=...)` 仅终止顶层 `cmd.exe`，子进程释放 stdout/stderr 管道前仍会阻塞至子进程自然结束；若需对会派生孙进程的命令硬杀整棵进程树，需在生产封装中改用 Job Object（Windows）或 `start_new_session=True` + `os.killpg`（POSIX）。
- **测试框架覆盖边界**：当前 `parse_gate_counts` 覆盖 `pytest`、`unittest` 与 `node --test`；其他自定义测试输出格式仍需通过包装命令输出标准计数或扩展正则。
- **未验证范围**：真实在线 LLM 多波次运行、Linux/macOS 实机验证、真实外部宿主采用（当前 `0`）与独立盲评（当前 **未评 `UNREVIEWED`**）。
