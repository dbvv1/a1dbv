# Stop Hook 校验器超时与 Git 子进程超时闭锁双仓实测（2026-12-19）

本轮针对三篇核心指南中存在的无超时阻塞风险完成根层闭环：当 `STOP_VERIFY_CMD` 或底层 Git 工作树快照命令挂起时，Hook 进程此前会无限期阻塞并在被外层强杀时残留孤儿进程锁；修复后默认启用 fail-closed 超时并回收整棵进程树。

## 改动范围与机制

- `docs/06-hooks-and-guardrails.md`（`stop_verify.py`）
  - 新增 `STOP_TIMEOUT_SEC` 解析（默认 `120` 秒），对非整数或 `<= 0` 的值直接以退出码 `2` 拒绝并输出明确错误。
  - 将 `verify_cmd` 与默认 `scripts/check_repo.py` 的调用切换为 `subprocess.Popen` + `proc.communicate(timeout=timeout_sec)`；POSIX 分支启用 `start_new_session=True`，超时后按平台回收进程树（Windows 执行 `taskkill /PID <pid> /T /F` 并附 `timeout=15`，POSIX 调用 `os.killpg(proc.pid, signal.SIGKILL)`）。
  - 超时场景写入 `exit_code=2` 与 `reason="verifier_timeout"` 的收据并导出，避免 `false_green` 或未捕获异常绕过门禁。
- `docs/09-review-and-quality.md`（`current_worktree_sha`）
  - 为 `git read-tree HEAD`、`git add -A`、`git write-tree` 三处子进程补齐 `timeout=60`。
- `docs/decisions/long-tasks.md`（`_current_worktree_tree_sha`）
  - 为 `git read-tree HEAD`、`git add -A`、`git write-tree` 三处子进程补齐 `timeout=60`。

## 双仓隔离对照结果（`bottle` 与 `oil-ui` detached worktree）

| 用例 | 覆盖文件与场景 | 修复前 | 修复后 | 实测细节 |
|---|---|---|---|---|
| `C01` | `docs/06` `stop_verify.py` 挂起校验器（`sleep(10)`，`STOP_TIMEOUT_SEC=1`） | FAIL | PASS | 修复前超过 4s 外层上限挂起并遗留子进程占用；修复后 `rc=2`、`dt=4.51s`，输出 `Verification timeout after 1s on worktree (...); process tree terminated.` |
| `C02` | `docs/06` `stop_verify.py` 非法 `STOP_TIMEOUT_SEC=0` | FAIL | PASS | 修复前 `rc=0` 放行；修复后 `rc=2`，输出 `Blocked: invalid STOP_TIMEOUT_SEC='0' (expected positive integer).` |
| `C03` | `docs/06` `stop_verify.py` `main()` 无 `timeout=` 的 `subprocess.run`/`check_output` | FAIL | PASS | 缺失行清零 |
| `C04` | `docs/09` `current_worktree_sha` Git 调用 `timeout=` | FAIL | PASS | 缺失行清零 |
| `C05` | `docs/decisions/long-tasks.md` `_current_worktree_tree_sha` Git 调用 `timeout=` | FAIL | PASS | 缺失行清零 |
| `C06` | `docs/06` `oil-ui` 正常快速校验回归 | PASS | PASS | `rc=0` |

- 汇总：`1/6` → `6/6` 通过；4 个内联 Python 代码块字节码编译全过。
- 离线门禁：`scripts/check_repo.py` 1396 文件 0 错误、`scripts/check_public.py` 1803 文件 0 命中、`git diff --check` 0 问题。

## 适用边界与未验证项

- **他仓采用**：`0`（本轮仅为本仓指南代码与两座真实开源仓 detached worktree 的隔离回归测试）。
- **独立盲评**：`UNREVIEWED`（独立评审配额冷却中，待恢复后补评）。
- **平台边界**：本机实测覆盖 Windows `taskkill /T /F` 路径；POSIX `start_new_session=True` + `os.killpg(..., signal.SIGKILL)` 分支尚未在 Linux/macOS 环境实测。
- **残留范围**：AST 扫描仍发现 `docs/02`、`docs/06` 另一脚本段、`docs/11`、`docs/16`、`docs/20`、`docs/21`、`docs/22` 存在未设 `timeout=` 的 `subprocess.run` 调用，留待后续分批闭环。
- **在途里程碑边界**：`docs/05-skills-and-plugins.md` §0 的在线 LLM `SKILL.md` vs `AGENTS.md` 双仓双臂触发率对照仍未执行，不在本轮结论范围内。
