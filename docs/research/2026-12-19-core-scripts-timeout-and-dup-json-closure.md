# 核心门禁与契约脚本超时与重复键清零（5 个 `scripts/*.py`）

- 日期：2026-12-19
- 范围：继 R420 完成全仓 `docs/` 子进程超时清零后，将 AST 扫描扩展到仓库自身可执行的核心门禁与契约脚本（`scripts/check_execution_snapshot.py`、`scripts/check_public.py`、`scripts/check_repo.py`、`scripts/validate_relay.py`、`scripts/validate_task.py`），清零 **23 处**缺少 `timeout=` 的 Git `subprocess.run` 调用与 **1 处**裸 `json.loads()`。
- 关联规则：`AGENTS.md`（在问题的正确层级整体改对、每阶段限时 120 秒、公开仓库零本机路径）。

## 根因与改动

1. **`scripts/check_execution_snapshot.py`（3 处）**：为 `git_object_exists`、`git_object_has_type`、`_resolve_git_repo_root` 的 `subprocess.run` 补齐 `timeout=60` 并捕获 `subprocess.TimeoutExpired`（前者返回 `False`，后者抛出 `ValueError`）。
2. **`scripts/check_public.py`（4 处）**：为 `allow_is_tracked_symlink`、`tracked_files`、`scan_files`、`scan_commits` 的 `subprocess.run` 补齐 `timeout=60`（超时 fail-closed）。
3. **`scripts/validate_relay.py`（8 处）**：为 `git_repo_toplevel`、`git_head_sha`、`git_worktree_tree_sha`（2 处）、`_scan_git_hooks_and_info`（2 处）、`git_out_of_scope_changes`（2 处）补齐 `timeout=60` 并捕获 `subprocess.TimeoutExpired` 抛出 `InvalidInput`。
4. **`scripts/validate_task.py`（8 处）**：为 `worktree_control_plane_state`（4 处）、`_git_worktree_head_tree_root`（4 处）补齐 `timeout=60` 并捕获 `subprocess.TimeoutExpired` 抛出 `InvalidInput`。
5. **`scripts/check_repo.py`（1 处）**：新增 `reject_duplicate_json_keys` 作为 `object_pairs_hook` 接入 `json.loads`，与仓库其余严格 RFC 8259 JSON 校验保持一致，拦截 `.json`/`.jsonc` 配置中的重复键。

## 实证与离线门禁

- **核心脚本 AST 扫描**：`CORE_HITS=0`（无缺 `timeout=`、无 `shell=True`、无缺 `object_pairs_hook`/`parse_constant` 的 `json.loads`）。
- **行为回归测试**：
  - `check_repo.check(tmp)` 对 `{"a": 1, "a": 2}` 报 `duplicate JSON key`（`CHECK_REPO_DUP_KEY=PASS`）。
  - mock `subprocess.TimeoutExpired` 验证 `check_execution_snapshot` 返回 `False`、`validate_relay` 与 `validate_task` 抛出 `InvalidInput`（`TIMEOUT_EXPIRED_HANDLING=PASS`）。
- **既有单测套件**：
  - `tests/test_check_repo.py`：`32/32 OK`（`2.21s`）
  - `tests/test_validate_task.py`：`27/27 OK`（`27.29s`）
  - `tests/test_validate_relay.py`：`31/31 OK`（`skipped=1`，`80.87s`）
  - `tests/test_check_public.py`：`65/65 OK`（`144.95s`）
  - 合计：`155` 项运行、`154` 通过、`1` 跳过、`0` 失败。
- **仓库静态门禁**：`scripts/check_repo.py` `1401` 文件 `0` 错误；`scripts/check_public.py` `1803` 文件 `0` 命中；`git diff --check` 零问题。

## 未验证边界与说明

- 本轮 `scripts/research/*.py` 下的 21 处历史调研脚本命中未纳入修改范围（仅聚焦仓库自身 5 个核心门禁/契约脚本）。
- 超时分支使用 `unittest.mock.patch` 触发 `subprocess.TimeoutExpired` 验证，未在真实慢速/挂起 Git 进程上做墙钟超时压测。
- 独立换序盲评：待 `agy`/`codex` 429 配额冷却恢复后补评，本轮记 `UNREVIEWED`；`他仓采用 = 0`。
