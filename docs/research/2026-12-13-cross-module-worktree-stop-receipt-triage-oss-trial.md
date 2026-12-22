# 四模块端到端交接（`08 worktree` → `06 Hook` → `21 收据` → `09 分流`）双仓实测

> **日期**：2026-12-13 · **回写入口**：[`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md)（`Stop Hook` `_export_external_receipt`）、[`docs/08-multi-agent.md`](../08-multi-agent.md)（§6 跨模块交接最小串联命令）
> **证据分层**：**他仓实做**（`ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 真实 `git worktree` 端到端四模块串联前后对照）；**样板自测**（本仓 `test_check_repo.py` / `check_repo.py` / `check_public.py`）；**他仓采用 = 0**；**独立盲评 = 未评**。

## 1. 实测目标与暴露的跨模块断层

此前三轮（R250–R252）分别孤立验证了 `docs/06` 与 `docs/09` 的单个脚本，本轮按读者完整并行开发路径，从文档原样提取 `guard_paths.py`、`Stop Hook`、`validate_receipt` 与 `analyze_diff`，在两座公开仓的真实 `git worktree` 上完整串联 `08 → 06 → 21 → 09`，直接暴露两处单点测试从未发现的跨模块断层：

1. **断层 A（`STOP_RECEIPT_OUT` 落在 worktree 内导致 `tree_sha` 自毁）**：旧版 `docs/08` 未写明 `STOP_RECEIPT_OUT` 存放位置，读者自然写进 `<wt>/stop_receipt.json`。`Stop Hook` 先算 `tree_sha` 再写收据文件，导致该未跟踪收据立刻改变工作树哈希，下游 `docs/21` `validate_receipt` 在双仓 100% 失败（`rc=1`，`stale_tree_sha`）。
2. **断层 B（`Stop Hook` 缓存命中提前 `return 0` 静默漏写 `STOP_RECEIPT_OUT`）**：当同一 `tree_sha` 此前已通过一次 `Stop Hook`（命中 `git-dir/ai_stop_receipt.json` 缓存），协调者再次带 `STOP_RECEIPT_OUT` 导出交接收据时，旧版 `L389` 直接 `return 0` 跳过写出，导致下游 `docs/21` 直接报 `rc=2`（`missing --receipt`）。
3. **断层 C（`docs/08` 缺少跨模块串联命令与默认门禁 ID）**：`docs/06` 默认输出门禁 ID 为 `stop-verify`（连字符），且 `docs/09` 须传 `--repo "$WT_DIR" --worktree --receipt "$RECEIPT"` 才能对独立 worktree 与收据联合评分；`docs/08` §6 此前仅有自然语言清单。

## 2. 双公开仓端到端串联前后对照（`0/2` → `2/2` 全绿）

在原生 Windows（Python `3.13.5` / Git `2.56`）上，分别在 `ai/nanoid@ca08cb0`（改动 `index.js` + `test/index.test.js`，`node --test`）与 `bottlepy/bottle@4bf4816`（改动 `bottle.py` + `test/test_environ.py`，`unittest`）创建独立 `git worktree`，跑完 4 个阶段：

| 阶段 / 场景 | `ai/nanoid@ca08cb0`（修改前 → 修改后） | `bottlepy/bottle@4bf4816`（修改前 → 修改后） |
|---|---|---|
| `Stage 1` `guard_paths.py`（子目录白名单内放行 / 越界 `README` 阻断） | `rc=0` / `rc=2`（通过） | `rc=0` / `rc=2`（通过） |
| `Stage 2A` `STOP_RECEIPT_OUT` 误放 worktree 内 | 改前静默 `rc=0`，下游 `21` 报 `stale_tree_sha`（`rc=1`）→ 改后 `Stop Hook` 当场阻断 `rc=2` | 改前静默 `rc=0`，下游 `21` 报 `stale_tree_sha`（`rc=1`）→ 改后 `Stop Hook` 当场阻断 `rc=2` |
| `Stage 2B` 缓存命中后补设 `STOP_RECEIPT_OUT=<git-dir>/handoff_receipt.json` | 改前 `rc=0` 但未生成文件，下游 `21` 报 `rc=2` 缺文件 → 改后缓存命中自动补写，下游 `21` `rc=0` | 改前 `rc=0` 但未生成文件，下游 `21` 报 `rc=2` 缺文件 → 改后缓存命中自动补写，下游 `21` `rc=0` |
| `Stage 3` `docs/21` `validate_receipt --require-gate stop-verify` | 改前 `rc=2`（缺文件）→ 改后 `rc=0`（`ok: true`） | 改前 `rc=2`（缺文件）→ 改后 `rc=0`（`ok: true`） |
| `Stage 4` `docs/09` `analyze_diff --repo "$WT_DIR" --worktree --receipt "$RECEIPT"` | 改后 `rc=0`（`receipt_status: verified`，`HIGH_HUMAN_SCRUTINY` 命中改动现有测试） | 改后 `rc=0`（`receipt_status: verified`，`HIGH_HUMAN_SCRUTINY` 命中改动现有测试） |

## 3. 回写改动与适用边界

- **已写回实际入口**：
  1. [`docs/06-hooks-and-guardrails.md`](../06-hooks-and-guardrails.md)：在 `Stop Hook` 新增 `_export_external_receipt(repo_root, git_dir, encoded)`，拦截仓内（非 `git-dir`）`STOP_RECEIPT_OUT` 路径并在缓存命中时同步导出收据。
  2. [`docs/08-multi-agent.md`](../08-multi-agent.md)：在 §6 四项交回要素下补充可直接复制的 4 步串联命令，明确将 `STOP_RECEIPT_OUT` 放在 worktree 专属 `git-dir` 下。
- **适用边界与未验证范围**：
  - 适用于 Git `worktree` + 本地单测命令可确定性输出的 Python/JS/TS 仓库；若 `STOP_VERIFY_CMD` 依赖共享数据库/固定端口，仍须按 `docs/08` §4 串行或独立隔离。
  - 本次验证为本地离线隔离克隆与原样脚本串联；**他仓采用 = 0**，真实在线 Claude Code / Codex 宿主实时触发与**独立盲评 = 未评**。
