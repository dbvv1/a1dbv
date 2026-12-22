# `open-source-agents` 去 `shell=True` 与 `11-community-pulse` 超时闭锁实测（2026-12-19）

本轮清除主干 `docs/` 树中最后一处 `shell=True`（`docs/01-agents/open-source-agents.md#py1` `_run_step()`），修复该函数在 Windows 下超时后因孙进程占用管道而挂起的缺陷，并为两篇指南共 **25 处** Git 子进程补齐 `timeout=60`。

## 改动范围与机制

- `docs/01-agents/open-source-agents.md`（`#py1`）：
  - 补充 `import signal`，将 `_run_step()` 无 Bash 回退分支改为 `cmd.exe /d /s /c`（Windows）或 `["/bin/sh", "-c", cmd]`（POSIX），移除 `shell=True`。
  - 将 `_run_step()` 切换为 `subprocess.Popen`（POSIX 启用 `start_new_session=True`）+ `proc.communicate(timeout=timeout_s)`，超时后终止整棵进程树（Windows 调用 `taskkill /PID <pid> /T /F` 并附 `timeout=15`，POSIX 调用 `os.killpg(proc.pid, signal.SIGKILL)`）。
  - 为 `_git_context`、`_worktree_tree_sha`、`_write_receipt` 及自测用例共 **14 处** Git 调用补齐 `timeout=60`。
- `docs/11-community-pulse.md`（`#py1`）：
  - 为 `measure_14d_rework` 与自测用例共 **11 处** Git 调用补齐 `timeout=60`。

## 双仓隔离对照结果（`bottle` 与 `oil-ui` detached worktree）

| 用例 | 覆盖文件与检查项 | 修复前 | 修复后 | 实测细节 |
|---|---|---|---|---|
| `C01` | `open-source-agents#py1` `shell=True` 清零 | FAIL | PASS | `[81] -> []` |
| `C02` | `open-source-agents#py1` 缺失 `timeout=` 统计 | FAIL | PASS | `14 -> 0` |
| `C03` | `open-source-agents#py1` `_run_step` 挂起命令（`sleep(10)`，`timeout_s=1`） | FAIL | PASS | 修复前超过 `6s` 挂起；修复后 `RC=124`、`DT=2.02s`，返回 `ERROR: command timed out after 1s` |
| `C04` | `docs/11#py1` 缺失 `timeout=` 统计 | FAIL | PASS | `11 -> 0` |
| `C05` | `open-source-agents#py1` `oil-ui` 正常快速命令回归 | PASS | PASS | `RC=0`，输出 `42` |

- 全仓 `docs/` AST 扫描（覆盖 `subprocess.run` 与 `subprocess.check_output`）：`TOTAL_HITS` **`59 -> 33`**，`shell=True` 归零。
- 离线门禁：`scripts/check_repo.py` 1399 文件 0 错误、`scripts/check_public.py` 1803 文件 0 命中、`git diff --check` 0 问题。

## 适用边界与未验证项

- **他仓采用**：`0`（仅本仓指南代码与两座真实开源仓 detached worktree 隔离回归）。
- **独立盲评**：`UNREVIEWED`（独立评审配额冷却中，待恢复后补评）。
- **平台边界**：本机实测 Windows `taskkill /T /F` 路径；POSIX `os.killpg` 分支尚未在 Linux/macOS 环境实测。
- **残留范围**：全仓仅余 `docs/21-agent-patterns.md`（22 处）与 `docs/decisions/long-tasks.md#py1`（11 处）共 33 处无超时 Git 调用，留待下一轮彻底清零。
