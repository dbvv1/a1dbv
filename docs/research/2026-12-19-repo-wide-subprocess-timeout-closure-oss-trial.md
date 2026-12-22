# 全仓 `docs/` 子进程超时清零收官（`docs/21-agent-patterns.md` 与 `docs/decisions/long-tasks.md`）

- 日期：2026-12-19
- 范围：补齐全仓 `docs/`（排除 `/research/`、`/collaboration/`、`05-skills-and-plugins.md`、`14-synthesis.md`）最后 **33 处**缺少 `timeout=` 的 `subprocess.run` / `subprocess.check_output` 调用，完成全仓 `subprocess` 超时与 `shell=True` 治理清零。
- 关联规则：`AGENTS.md`（在问题的正确层级整体改对、每阶段限时 120 秒、公开仓库零本机路径）。

## 根因与改动

前序轮次已清除全仓 `docs/` 中全部 `shell=True`（降为 `0`），并将缺少 `timeout=` 的调用从 `59` 处收敛至 `33` 处。本轮收敛最后两份文档中的 3 个内联 Python 代码块：

1. **`docs/21-agent-patterns.md`（22 处调用）**
   - `#py1`（`precheck_sliding_replay.py`，13 处）：`_current_worktree_sha`（`read-tree`、`add`、`write-tree`）、`_worktree_control_plane_state`（`rev-parse --git-dir`、`--git-common-dir`、`ls-files -z`、`ls-files -z --others --exclude-standard`）、`_rev_parse_obj`、`precheck_sliding_replay`（`merge-base`、`merge-tree`）、`main`（`rev-parse --show-toplevel` ×2、`--is-inside-work-tree`），全部显式设置 `timeout=60`。
   - `#py2`（`verify_receipt.py`，9 处）：`current_worktree_sha`（3 处）、`worktree_control_plane_state`（4 处）、`main`（`rev-parse --show-toplevel`、`rev-parse --verify HEAD^{commit}`），全部显式设置 `timeout=60`，并在两处 CLI 入口 `except` 块补充捕获 `subprocess.TimeoutExpired` 返回退出码 `2`。
2. **`docs/decisions/long-tasks.md`（11 处调用）**
   - `#py1`（交接包与树收据校验脚本，11 处）：`_diff_against_base_tree`（3 处）、`_worktree_cp_digest_and_ignored_sensitive`（4 处）、`_verify_linked_tree_receipt`（`HEAD^{commit}` 1 处）、`main`（`rev-parse --show-toplevel`、`HEAD^{tree}`、`status --porcelain=v1 -z` 3 处），全部显式设置 `timeout=60`，并在 `main` 的 `except` 块补充捕获 `subprocess.TimeoutExpired` 返回退出码 `1`。

## 实证与离线门禁

- **全仓 AST 扫描**：`TOTAL_HITS: 33 -> 0`，`shell=True = 0`。
- **内联代码编译与自检**：`COMPILED_OK=3`：
  - `docs/21-agent-patterns.md#py1 --selftest`：`{"selftest": "passed", "checks": 4}`（`rc=0`）
  - `docs/21-agent-patterns.md#py2 --selftest`：`{"selftest": "passed", "checks": 4}`（`rc=0`）
  - `docs/decisions/long-tasks.md#py1 --selftest`：`{"selftest": "passed", "checks": 7}`（`rc=0`）
- **仓库门禁**：`scripts/check_repo.py` `1400` 文件 `0` 错误；`scripts/check_public.py` `1803` 文件 `0` 命中；`git diff --check` 零问题。

## 未验证边界与说明

- 本轮仅执行确定性 AST 检查、内联脚本 `--selftest` 与仓库静态门禁；未在挂起/慢速 Git 远端场景下注入真实 `TimeoutExpired` 故障演练。
- POSIX `os.killpg(..., SIGKILL)` 进程组清理分支未在 Windows 主机实测。
- 外部仓库采用数：`他仓采用 = 0`。
- 独立换序盲评：待 `agy`/`codex` 429 配额冷却恢复后补评，本轮记 `UNREVIEWED`。
