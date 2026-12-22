# 核心指南 Git 子进程 `timeout=60` 闭锁实测（2026-12-19）

本轮接续 R416–R417，清零 `docs/02-models-and-cost.md`、`docs/06-hooks-and-guardrails.md` 与 `docs/20-codex-long-horizon.md` 四个内联 Python 代码块中剩余的 **28 处**无超时 Git 子进程调用，并在 `docs/02` 与 `docs/06` 的异常边界中补齐 `subprocess.TimeoutExpired` 捕获。

## 改动范围

- `docs/02-models-and-cost.md`（`#py1`）：为 `rev-parse`（4 处）、`read-tree`/`add`/`write-tree`（3 处）与 `ls-files`（2 处）共 **9 处** Git 调用补齐 `timeout=60`，并捕获 `subprocess.TimeoutExpired`。
- `docs/06-hooks-and-guardrails.md`（`#py1` / `#py2`）：为 `_resolve_repo_root`（1 处）、`resolve_git_roots`（3 处）、`ls-files`（2 处）、`rev-parse HEAD` / `read-tree` / `add` / `write-tree`（4 处）共 **10 处** Git 调用补齐 `timeout=60`，并捕获 `subprocess.TimeoutExpired`。
- `docs/20-codex-long-horizon.md`（`#py1`）：为 `git_out`（1 处）、`snapshot_tree_and_diff`（3 处）与自测用例（5 处）共 **9 处** Git 调用补齐 `timeout=60`。

## 验证结果

- AST 核查（同时覆盖 `subprocess.run` 与 `subprocess.check_output`）：4 个代码块 `no_timeout=[]`、`shell_true=[]`（修复前合计 28 处缺失）。
- 回归复验：复用 `r416-trial/run_r416_trial.py --phase after` 在 `bottle` 与 `oil-ui` 隔离 worktree 上复跑 `docs/06` `stop_verify.py` 通过。
- 离线门禁：`scripts/check_repo.py`、`scripts/check_public.py`、`git diff --check` 均通过。

## 适用边界与未验证项

- **他仓采用**：`0`（仅本仓指南代码与隔离 worktree 回归）。
- **独立盲评**：`UNREVIEWED`（独立评审配额冷却中，待恢复后补评）。
- **残留范围**：`docs/11-community-pulse.md#py1` 与 `docs/21-agent-patterns.md#py1/#py2` 仍余无 `timeout=` 的 `subprocess` 调用，留待后续轮次闭环。
- **平台边界**：POSIX `os.killpg` 分支尚未在 Linux/macOS 环境实测。
