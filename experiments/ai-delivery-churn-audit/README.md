# AI Delivery Churn & Authorship-Collapse Offline Git Telemetry Audit

零依赖（纯 Python 3 标准库）只读 Git 遥测分析器，用于落地反虚荣指标（拒绝补全采纳率 / LoC / 裸 PR 数）的交付健康检查与分支切片对账。背景详见 [`docs/research/2026-12-12-ai-productivity-paradox-and-git-telemetry-audit.md`](../../docs/research/2026-12-12-ai-productivity-paradox-and-git-telemetry-audit.md)。

## 检测信号与失败关闭门禁

1. **`HIGH_14D_CHURN`（14 天代码返工率）**：按文件 FIFO 消耗窗口内未返工新增行，仅对删除/改写行（`del_n > 0`）计返工（纯追加计 `0%`），并跨 `git mv` 与 UTF-8 中文路径保持返工连续性（默认警告线 `>= 15%`）。
2. **`HIGH_REVERT_RATE`（显式回滚率）**：识别 `Revert "..."` / `revert(...):` / `This reverts commit` 提交占比（默认警告线 `>= 8%`）。
3. **`OVERSIZED_CHANGE_CONCENTRATION`（超大变更集中度）**：识别单次提交 `>= 400` 行或 `>= 15` 文件占比及行数份额。
4. **`SINGLE_AUTHOR_CONCENTRATION` 与 `AUTHORSHIP_COLLAPSE_RISK`**：统计头部作者集中度与 AI/bot 协作落款比例（`arXiv:2606.20882v1`）。
5. **浅克隆与空窗口防假绿（`--enforce-gate`）及 Monorepo 切片（`--scope`）**：启用 `--enforce-gate`（或 `--require-commits`）时，若 `fetch-depth: 1` 浅克隆剔除嫁接基底后剩 `0` 条提交则报 `SHALLOW_HISTORY_INSUFFICIENT`（`status="FAIL"`，退出码 `1`），非浅克隆空区间报 `NO_COMMITS_ANALYZED`（退出码 `1`）；支持可重复 `--scope <rel_path>` 隔离 Monorepo 子包遥测、`--json-out` 落盘收据，并对符号链接/NTFS 联接点与 `..` 越界严格返回退出码 `2`。

## 快速使用

```bash
# 1. 运行 31 项内置自测（常规与 python -O 模式均全量执行，0 assert）
python3 experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py --selftest
python3 -O experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py --selftest

# 2. 对仓库或 Monorepo 子包切片执行失败关闭交付遥测
python3 experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py --repo . --rev-range origin/main..HEAD --scope packages/core --enforce-gate --fail-on-warn --format json --json-out telemetry.json
```

## 边界与「未验证」说明

- 本工具仅读取本地 Git 历史，趋势诊断需 `>= 14` 天非浅克隆历史，严禁用于个人考核。
- 已完成本仓及四座外部开源仓隔离实测（见 [`docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md`](../../docs/research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md)），**他仓采用 = `0`、独立盲评未评**；Git 提交历史不能直接证明组织级因果关系、PR 等待时序或工程师真实代码理解度。
