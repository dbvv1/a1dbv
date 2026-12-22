# Agent 工具链去 `shell=True` 与子进程超时闭锁双仓实测（2026-12-19）

本轮根据慢环总审发现的高危缺陷，清理三篇核心指南中的 `shell=True` 与全部 26 处未设 `timeout=` 的 Git 子进程调用，并修复 `docs/16-building-agents.md` `run_bash()` 在 Windows 下超时后仍因孙进程占用管道而挂起的实测缺陷。

## 改动范围与机制

- `docs/16-building-agents.md`（`#py2` 最小 Agent 循环）
  - 补充 `import signal`，将 `run_bash()` 的无 Bash 回退分支改为 `cmd.exe /d /s /c`（Windows）或 `["/bin/sh", "-c", cmd]`（POSIX），全面移除 `shell=True`。
  - 将 `run_bash()` 切换为 `subprocess.Popen`（POSIX 启用 `start_new_session=True`）+ `proc.communicate(timeout=timeout_s)`；超时后按平台终止整棵进程树（Windows 调用 `taskkill /PID <pid> /T /F` 并附 `timeout=15`，POSIX 调用 `os.killpg(proc.pid, signal.SIGKILL)`）。
  - 为 `_git_context`、`_worktree_tree_sha`、`write_tree_receipt` 及自测用例中全部 15 处 Git 调用补齐 `timeout=60`。
- `docs/09-review-and-quality.md`（`#py1` `triage_diff.py`）
  - 为 `_run_git` 及自测用例共 6 处 Git 调用补齐 `timeout=60`。
- `docs/22-agent-evaluation.md`（`#py1` 隔离评测运行器）
  - 为 `_find_git_root`、`_run_verifier_with_counts` 与 `worktree remove` 共 5 处 Git 调用补齐 `timeout=60`。

## 双仓隔离对照结果（`bottle` 与 `oil-ui` detached worktree）

| 用例 | 覆盖文件与检查项 | 修复前 | 修复后 | 实测细节 |
|---|---|---|---|---|
| `C01` | `docs/16#py2` `shell=True` 清零 | FAIL | PASS | 修复前 L415 含 `shell=True`；修复后 `shell_true=[]` |
| `C02` | `docs/16#py2` 缺失 `timeout=` 统计 | FAIL | PASS | `15 -> 0` |
| `C03` | `docs/16#py2` `run_bash` 挂起命令（`sleep(10)`，`timeout_s=1`） | FAIL | PASS | 修复前因孙进程占用管道超过 6s 外层上限挂起；修复后 `DT=2.05s`，返回 `ERROR: bash timeout after 1s` |
| `C04` | `docs/09#py1` 缺失 `timeout=` 统计 | FAIL | PASS | `6 -> 0` |
| `C05` | `docs/22#py1` 缺失 `timeout=` 统计 | FAIL | PASS | `5 -> 0` |
| `C06` | `docs/16#py2` `oil-ui` 正常快速命令回归 | PASS | PASS | `exit_code=0`，输出 `42` |

- 汇总：`1/6` → `6/6` 通过；5 个内联 Python 代码块字节码编译全过。
- 离线门禁：`scripts/check_repo.py` 1397 文件 0 错误、`scripts/check_public.py` 1803 文件 0 命中、`git diff --check` 0 问题。

## 适用边界与未验证项

- **他仓采用**：`0`（仅本仓指南代码与两座真实开源仓 detached worktree 隔离回归）。
- **独立盲评**：`UNREVIEWED`（独立评审配额冷却中，待恢复后补评）。
- **平台边界**：本机实测 Windows `taskkill /T /F` 路径；POSIX `start_new_session=True` + `os.killpg(..., signal.SIGKILL)` 分支尚未在 Linux/macOS 环境实测。
- **残留范围**：AST 扫描仍余 `docs/02#py1`、`docs/06#py1/#py2`、`docs/11#py1`、`docs/20#py1`、`docs/21#py1/#py2` 存在未设 `timeout=` 的 `subprocess` 调用，留待后续轮次收敛。
- **在途里程碑边界**：`docs/05-skills-and-plugins.md` §0 的在线 `SKILL.md` vs `AGENTS.md` 触发率盲评仍待配额恢复。
