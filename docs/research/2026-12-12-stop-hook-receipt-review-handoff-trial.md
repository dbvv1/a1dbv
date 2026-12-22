# Stop Hook、收据校验与 PR Diff 评审分流串联实测（`docs/06` × `docs/21` × `docs/09`）

- **结论**：将 [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) 的 `Stop Hook`、[`docs/21-agent-patterns.md`](../21-agent-patterns.md) 的 `validate_receipt` 与 [`docs/09-review-and-quality.md`](../09-review-and-quality.md) 的 `analyze_diff` 串联在真实临时 Git 仓执行后，改前基线仅 **1/10** 通过（暴露 `docs/06` 64 位自定义 SHA-256 与 `docs/20+21` 40 位 `git write-tree` SHA 不互通、`__pycache__` 破坏 `Stop Hook` 缓存与循环守卫导致死循环、以及 `docs/09` 缺少 `--receipt` 校验放行过期收据）；将修复写回 `docs/06` 与 `docs/09` 读者入口后，改后 **10/10** 在常规与 `python -O` 双模式通过（含 1 次针对 `.pyc` 误入 `newly_added_tests` 的小修返工）。
- **验证层级**：**本地离线跨指引实测（真实临时 Git 仓 + `unittest` 子进程）**；真实 Claude Code / Codex 宿主实时进程调用与生产 CI 接入未验证；他仓采用：**0**；未参与编写的独立盲评：**未评（`UNREVIEWED`）**。
- **读者入口**：已回写至 [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md) 与 [`docs/09-review-and-quality.md`](../09-review-and-quality.md)。

## 1. 任务设计与实测入口

本轮依据总审定位的 `docs/06` → `docs/20+21` → `docs/09` 哈希与收据断链，直接提取三篇文档中的 Python 代码块在真实临时 Git 仓库执行两个任务，不新增合成检查器：

1. **任务 1（端到端收据交接，6 项）**：在含真实提交与 `unittest` 套件的临时 Git 仓做低风险改动 → 触发 `docs/06` `Stop Hook` 运行真实单测（顺带产生 `__pycache__/*.pyc`）→ 用 `docs/21` 校验 `git-dir/ai_stop_receipt.json` 的 40 位 `tree_sha` 与 `checks` → 核验二次停止命中缓存不被 `__pycache__` 打穿 → 用 `docs/09 --worktree --receipt` 确认新鲜有效收据归入 `STANDARD_RECEIPT_REVIEW` → 验后再改一行代码，确认 `docs/21` 返回退出码 `1` 且 `docs/09` 自动升级为 `HIGH_HUMAN_SCRUTINY`。
2. **任务 2（失败与高危边界，4 项）**：在第二个临时 Git 仓破坏逻辑使单测失败，验证 `STOP_RECEIPT_OUT` 导出失败收据且 `docs/09` 升级审查、验证 `stop_hook_active=True` 在未改工作树时稳定触发循环守卫放行（不再被 `__pycache__` 拖入死循环）、验证缺失收据升级与“有效收据不得压制高危路径 `auth/token_helper.py` + 多行空 `except` 升级”、以及非 Git 目录 `rc=2` 失败闭合。

## 2. 修改前后实测对照

| 检查项 | 改前（Before，`8.121s`） | 改后常规（After） | 改后 `-O` | 根因与写回改法 |
| --- | --- | --- | --- | --- |
| `T1_stop_hook_emits_tree_sha_matching_d21` | **FAIL**：`tree_sha=null`（仅写 64 位 `digest`） | PASS (`8f102db1...`) | PASS | `docs/06` 改用隔离 `GIT_INDEX_FILE` + `git write-tree` 生成 40 位 `tree_sha`（排除 `pending_approvals.jsonl` 与 `*__pycache__*`），与 `docs/20+21` 同源 |
| `T1_d21_validates_d06_stop_receipt` | **FAIL**：`rc=1`（8 项 schema/tree_sha 报错） | PASS (`ok=true`) | PASS | `docs/06` 补齐 `task_id`/`head_sha`/`tree_sha`/`human_takeover`/`env_fingerprint`/`checks` 完整收据字段并保留 `digest` 兼容键 |
| `T1_stop_hook_cache_hit_despite_pycache` | **FAIL**：`rc=2`（`__pycache__` 改变摘要击穿缓存） | PASS (`rc=0`) | PASS | 排除 `*__pycache__*` 后工作树哈希稳定，不再因测试产物重复重跑 |
| `T1_d09_accepts_fresh_d06_receipt_standard_tier` | **FAIL**：`git diff` 报错 `invalid option: --receipt` | PASS (`STANDARD_RECEIPT_REVIEW`, `verified`) | PASS | `docs/09` 新增 `--receipt <path>` 与 `_verify_receipt()` 校验 `tree_sha` 与门禁结果 |
| `T1_d09_escalates_stale_receipt_after_post_verify_edit` | **FAIL**：`d09_rc=2` | PASS (`d21_rc=1`, `HIGH_HUMAN_SCRUTINY`, `stale_tree_sha`) | PASS | 验后改代码导致 `tree_sha` 漂移，`docs/09` 拒绝归入标准评审并自动升级人工细审 |
| `T1_reader_entrypoint_cross_links` | **FAIL**：双入口缺回链 | PASS | PASS | 在 `docs/06` 与 `docs/09` 实测边界块补链本记录 |
| `T2_stop_hook_receipt_out_and_fail_blocks` | **FAIL**：未导出 `STOP_RECEIPT_OUT` | PASS (`d06_rc=2`, `HIGH_HUMAN_SCRUTINY`) | PASS | `docs/06` 支持 `STOP_RECEIPT_OUT` 镜像写出，失败收据触发 `docs/09` 升级 |
| `T2_stop_hook_loop_guard_releases_unchanged_failure` | **FAIL（循环守卫失效）**：`__pycache__` 致摘要漂移，`rc=2` 死循环 | PASS (`rc=0`, `Stop loop guard`) | PASS | 统一排除 `*__pycache__*` 后，未改工作树二次停止稳定触发循环守卫放行 |
| `T2_d09_missing_receipt_and_high_risk_surface` | **FAIL**：缺 `--receipt` | PASS（缺失升级；有效收据+`auth/token_helper.py` 仍升级；`newly_added_tests=[]` 零 `.pyc` 污染） | PASS | 缺失/损坏收据按 `stale_or_invalid` 升级；有效收据绝不压制高危路径/吞错升级；未跟踪扫描跳过 `__pycache__`/`.pyc` |
| `T2_non_git_dir_fail_closed` | PASS (`rc=2 / rc=2`) | PASS | PASS | 非 Git 目录保持 fail-closed |

- **汇总**：改前 **1/10**（9 项失败，含 `__pycache__` 击穿 Stop Hook 缓存与循环守卫的隐蔽缺陷）→ 改后 **10/10**（常规与 `python -O` 双模式全绿；返工 1 次以消除 `.pyc` 误入 `newly_added_tests`）。

## 3. 适用边界与未验证范围

- **已覆盖**：Python 3.11+ 标准库与真实本地 Git 仓下的 `docs/06` Stop Hook → `docs/21` 收据校验 → `docs/09` 评审风险分流闭环（`tree_sha` 同源校验、`__pycache__` 噪声隔离、验后改动拦截与高危路径不降级）。
- **未覆盖（不可外推）**：
  - 真实 Claude Code / Codex 宿主进程的实时 Hook 调度、超时与并发多会话写锁竞争；
  - 含超大未跟踪二进制产物或 Git LFS 指针仓下的 `git add -A` 临时索引耗时（大仓须在 `.gitignore` 忽略构建产物）；
  - 独立盲评（本轮外部盲评后端处于额度冷却期，状态严格记为 **未评 `UNREVIEWED`**，未计入完成验收）。
