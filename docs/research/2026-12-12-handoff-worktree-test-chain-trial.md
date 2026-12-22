# 跨模块真实任务实测：`03` 磁盘交接 + `07` 多 Worktree 写契约 + `15` 本地测试交接

> **结论 1**：在真实多模块 Git 仓库（双 Worktree `wt_auth`/`wt_billing` + 共享只读模块 `src/shared/currency.py`）上按 `docs/03`、`docs/07` 与 `docs/15` 串跑修改前基线仅 **2/10** 通过，暴露 6 处真实跨模块故障（单测生成的 `__pycache__` 触发误报、`"0 failed, 0 errors"` 被误判为失败、新目录未跟踪文件被 `git status` 折叠、单星 `*` 跨目录放行、无效 `branch` 静默放行、锚点路径越界与过期行号未拦截）。
> **结论 2**：修复 `audit_compaction_handoff.py`（自测 12→16）与 `check_worktree_contract.py`（自测 12→15）并回写 `docs/03`、`docs/07`、`docs/15` 实际读者入口后，同一跨模块与边界套件常规及 `python -O` 双模式均 **10/10** 通过（常规/优化模式复跑全绿，仓内 4/4 快检全绿）。
> **结论 3**：本实测属于**本地离线多 Worktree 真实 Git 仓库验证**；线上多 Agent 并发真实 LLM 会话耗时、云端 CI 合并吞吐与外部仓库真实采纳仍标为**「未验证」**，他仓采用数为 **`0`**，独立盲评状态为**「未评（`UNREVIEWED`）」**。

## 1. 读者入口与真实跨模块任务

- **实际读者入口**：
  1. [`docs/03-context-engineering.md`](../03-context-engineering.md)（§1.1 磁盘交接包与 `audit_compaction_handoff.py`）
  2. [`docs/07-workflows.md`](../07-workflows.md)（30 秒分流表与 `check_worktree_contract.py`）
  3. [`docs/15-task-playbooks.md`](../15-task-playbooks.md)（§6 补测试与本地单测验证）
- **任务 1（主链串联）**：在真实临时多模块 Git 仓建立 `agent/auth` 与 `agent/billing` 两个 Worktree，共享 `src/shared/currency.py` 为只读主干；先过 `check_worktree_contract.py --check-contract`，再在双 Worktree 分别改代码并实跑 `python -m unittest`（真实产生 `src/shared/__pycache__` 等运行缓存），接着在 `wt_billing` 仓内写入含 `"2 passed, 0 failed, 0 errors, 0 skipped"` 与新增未跟踪测试文件的 `HANDOFF.md` 过 `audit_compaction_handoff.py`，最后跑 `--verify-worktrees` 做写边界与三路 `git merge-tree` 预检。
- **任务 2（边界与 fail-closed 验证）**：验证 `../outside_secret.py` 锚点路径穿越被拒（`ANCHOR_PATH_ESCAPE`）、超出文件总行数的过期行号（`line: 9999`）被拦截、真实非零失败（`"1 passed, 1 failed"`）仍触发 `PREMATURE_COMMITMENT_UNVERIFIED`、拼错的 `branch` 触发 `INVALID_GIT_REF`（不静默 `PASS`）、单层通配符 `src/auth/*` 拦截深层写入 `src/auth/nested/secret.py`。

## 2. 修改前后失败路径与修复对照

| 检查项 | 修改前（基线 2/10） | 真实根因 | 修改后（10/10，常规 & `-O`） |
|---|---|---|---|
| `T1_verify_worktrees_ignores_pycache_after_unittest` | **FAIL**（`DIRTY_WORKTREE` + `OUT_OF_BOUNDS_WRITE: src/__pycache__/`） | 跑 `unittest` 导入 `src/shared/currency.py` 生成 `__pycache__`，被当成越界改动 | **PASS**（仅忽略未跟踪运行缓存，保留真实脏文件拦截） |
| `T1_handoff_in_repo_zero_failed_and_untracked_subdir_pass` | **FAIL**（`PREMATURE_COMMITMENT_UNVERIFIED` + `GIT_STATE_DRIFT`） | 正则误把 `"0 failed, 0 errors"` 判失败；`git status` 未加 `-uall` 且把仓内 `HANDOFF.md` 与 `__pycache__` 算作漂移 | **PASS**（先剥离零计数绿灯短语；`-uall` + `-c core.quotepath=false` + 排除自身交接文件与运行缓存） |
| `T1_handoff_accepts_full_40char_head_sha` | **FAIL**（同上误报 + 仅比前 7 位） | 40 位完整 SHA 与短 SHA 校验不统一 | **PASS**（校验 `len >= 7` 且匹配 `git rev-parse HEAD` 前缀） |
| `T2_handoff_blocks_anchor_path_traversal` | **FAIL**（未报 `ANCHOR_PATH_ESCAPE`） | `resolve()` 后未校验 `is_relative_to(repo_root)` | **PASS**（显式报 `ANCHOR_PATH_ESCAPE`） |
| `T2_handoff_catches_stale_oob_line_anchor` | **FAIL**（过期行号静默通过） | 未核对 `1 <= line_no <= total_lines` | **PASS**（报 `MISSING_SYMBOL_OR_FILE_ANCHOR`） |
| `T2_worktree_invalid_branch_fails_closed` | **FAIL**（未报 `INVALID_GIT_REF`） | `git diff --name-only` 返回非零时被静默视作空改动 | **PASS**（非零退出即报 `INVALID_GIT_REF`） |
| `T2_worktree_single_star_glob_blocks_nested_subdir` | **FAIL**（`src/auth/nested/secret.py` 绕过 `src/auth/*`） | Python `fnmatch` 中 `*` 会跨 `/` 匹配子目录 | **PASS**（改为段级正则，`*` 映射 `[^/]*`，精准拦下嵌套写入） |

## 3. 实测用时、返工与验收证据

- **基线运行（修改前）**：`2/10`（`6.94s`），仅 `T1_pre_dispatch_contract_pass` 与 `T2_handoff_still_blocks_real_nonzero_failures` 通过。
- **返工次数**：试用脚本 CLI 参数名对齐返工 1 次（`--audit-handoff` / `--check-contract` / `--verify-worktrees`）；仓内 2 份工具脚本与 3 份文档一次修复通过，**0 次返工**。
- **修改后复验（常规 & `python -O`）**：
  - 跨模块实测：`10/10` PASS（常规与 `-O` 双模式通过）；
  - 既有脚本回归自测（按 `AGENTS.md:L55`）：`audit_compaction_handoff.py --selftest` **16/16**（常规 & `-O`）、`check_worktree_contract.py --selftest` **15/15**（常规 & `-O`）；
  - 仓库离线门禁：`check_repo.py`、`check_public.py`、`unittest`（常规 & `-O`）全绿。

## 4. 适用边界与未验证声明

- **已验证范围**：单机 Windows/Python 3.13 + 本地 Git `worktree`/`merge-tree` 离线多模块串联与边界故障注入。
- **未验证范围**：多 Agent 真实线上 LLM 并发编写、CI 远端分支并发合并、非 Python 生态构建缓存（如 `node_modules`/`.next`）默认排除策略。
- **采纳与评审状态**：他仓采用数 **`0`**；独立盲评 **未评（`UNREVIEWED`，外部评审后端额度冷却中）**。
- **核实日期**：2026-12-12。
