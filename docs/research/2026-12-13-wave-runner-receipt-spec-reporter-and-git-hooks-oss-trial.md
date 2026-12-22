# 无人值守波次运行器（`docs/20`）仓内收据自毁、`.git/hooks` 篡改与 Node spec 误报双仓实测

> **日期**：2026-12-13 · **回写入口**：[`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)（§7.3 `unattended_wave_runner.py` 与实测修正说明）
> **证据分层**：**他仓实做**（`ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 原样抽取脚本前后对照，`2/7 → 7/7`）；**样板自测**（本仓 `test_check_repo.py` / `check_repo.py` / `check_public.py`）；**他仓采用 = 0**；**独立盲评 = 未评**。

## 1. 暴露的三类真实缺陷

直接从 [`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md) §7.3 原样抽取 `unattended_wave_runner.py`，在 `ai/nanoid@ca08cb0`（Node 22 `node --test`）与 `bottlepy/bottle@4bf4816`（Python `unittest`）上联动 [`docs/21-agent-patterns.md`](../21-agent-patterns.md) `validate_receipt` 实跑，发现三类真实缺陷：

1. **仓内 `--receipt-out` 自毁 `tree_sha`**：旧版仅在文档用文字“建议”放在仓外，未在代码层拒绝。将 `--receipt-out` 指向 `<repo>/wave_receipt.json` 时，运行器跑完测试返回 `rc=0`（`verified`），随即把收据写入工作树，导致下游 `docs/21` `validate_receipt` 在双仓 100% 报 `stale_tree_sha`（`rc=1`）。
2. **`.git/hooks/*` 与 `.git/config` 篡改静默放行**：`git write-tree` 只哈希工作树，不覆盖 `.git/` 内部文件。无人值守 `agent_cmd` 写入 `.git/hooks/pre-commit` 后，旧版波次运行器在双仓均返回 `rc=0`（`verified`）。
3. **Node 22 `--test-reporter=spec` 100% 误判失败**：旧版 `parse_gate_counts()` 仅匹配 TAP 风格 `^#\s*pass`，而 Node 22 spec 报告器输出 `ℹ pass 63` / `ℹ skipped 1`，导致 `ai/nanoid` 63 项全绿的真实测试被压成 `passed_tests=0` 并触发 `halted_same_error`（`rc=1`，耗时 `5.04s`）。

## 2. 双公开仓前后对照实测（`2/7` → `7/7`）

在原生 Windows（Python `3.13.5` / Git `2.56` / Node 22）隔离克隆副本上执行 7 项对照：

| 场景 | 预期 | 修改前 | 修改后 | 耗时（改前 → 改后） |
|---|---|---|---|---|
| `nanoid::S1` 仓内 `--receipt-out` | 启动前阻断 `rc=2` 且零污染 | `rc=0` 后下游 `21` 报 `stale_tree_sha`（`rc=1`） | 启动前阻断 `rc=2`，无残留文件 | `3.08s → 1.09s` |
| `nanoid::S2` 篡改 `.git/hooks/pre-commit` | 阻断 `halted_git_meta_tampered`（`rc=1`） | `rc=0` 放行 | `rc=1` 阻断 `halted_git_meta_tampered` | `3.46s → 1.15s` |
| `nanoid::S3` `<git-dir>` 收据 + `docs/21` 联检 | `rc=0` 且 `docs/21` `ok: true` | 通过 | 通过 | `3.73s → 3.43s` |
| `nanoid::S4` `node --test --test-reporter=spec` | `rc=0` 且 `passed_tests: 63` | `rc=1` 误杀（`passed_tests=0`） | `rc=0`（`passed_tests: 63`） | `5.04s → 2.77s` |
| `bottle::S1` 仓内 `--receipt-out` | 启动前阻断 `rc=2` 且零污染 | `rc=0` 后下游 `21` 报 `stale_tree_sha`（`rc=1`） | 启动前阻断 `rc=2`，无残留文件 | `2.60s → 1.01s` |
| `bottle::S2` 篡改 `.git/hooks/pre-commit` | 阻断 `halted_git_meta_tampered`（`rc=1`） | `rc=0` 放行 | `rc=1` 阻断 `halted_git_meta_tampered` | `2.59s → 1.13s` |
| `bottle::S3` `<git-dir>` 收据 + `docs/21` 联检 | `rc=0` 且 `docs/21` `ok: true` | 通过 | 通过 | `3.10s → 2.98s` |

## 3. 写回改法与适用边界

- **回写改法（[`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md)）**：
  1. `run_wave()` 启动前即检查 `--receipt-out`：若落在 `repo` 工作树内且不在 `git-dir` 下，立即抛 `ValueError`（`rc=2`），零浪费执行算力与工作树污染。
  2. 新增 `_git_meta_fingerprint(git_dir)`，在波次前后对 `<git-dir>/config` 与 `<git-dir>/hooks/*` 计算 SHA-256 指纹，任一变更立即触发 `halted_git_meta_tampered`。
  3. `parse_gate_counts()` 将 `^#` 放宽为 `^[ℹ#]`，同时兼容 TAP 与 Node 22 spec 报告器。
- **适用边界与未验证范围**：
  - `_git_meta_fingerprint` 覆盖当前 `git-dir` 的 `config` 与 `hooks/*`；若使用共享 `core.hooksPath` 指向仓外目录，仍须配合 OS 沙箱或只读权限保护。
  - 本次为本地离线隔离克隆实测；**他仓采用 = 0**，真实在线 LLM 多波次长跑与**独立盲评 = 未评**。
