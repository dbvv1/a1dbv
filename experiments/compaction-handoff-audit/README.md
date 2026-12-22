# Compaction & Disk Handoff Offline Auditor

纯 Python 3 标准库离线审计脚本，用于在长程 AI Coding 会话触发自动压缩或跨会话交接前，把磁盘交接包（Markdown 或 JSON）与真实 Git 工作区状态逐项核对，拦截 CompAct-Bench（arXiv:2611.25673v1）与 HQ（2026-12-09）披露的 7 类高危压缩失真。

## 拦截规则一览

| 规则码 | 对应风险与一手依据 | 拦截条件 |
|---|---|---|
| `MISSING_GOAL_OR_DONE_CRITERIA` | CompAct-Bench CGD（25.4% 提前失败） | 缺失明确目标或至少 1 条可验证验收标准 |
| `DROPPED_RULED_OUT_HYPOTHESIS` | CompAct-Bench Case F / Lost Resolution | 缺失已排除假设区、排除项未标明终态（`RULED_OUT`/`已排除`），或相对上一份交接包丢失已排除项 |
| `PREMATURE_COMMITMENT_UNVERIFIED` | CompAct-Bench PC（56.7% 提前失败） | 宣称已修复/已验证/通过，但缺失实跑命令证据或测试结果含失败/未验证 |
| `MISSING_SYMBOL_OR_FILE_ANCHOR` | CompAct-Bench Case G（`dmp_diff_in` 遗漏） | 缺失文件/行号/符号锚点，或锚点符号在磁盘文件中不存在 |
| `OVERSIZED_REFERENCED_FILE` | Claude Code 自动压缩 >5,000 tokens 降级规则 | 引用超过 5,000 估算 tokens 的大文件却未同时给出行号、符号与紧凑摘要 |
| `HANDOFF_TOKEN_BLOAT` | HQ 15,000 tokens 交接红线 | 交接包自身超过 15,000 估算 tokens，易引发交接中途二次压缩死循环 |
| `GIT_STATE_DRIFT` | CompAct-Bench PSL（55.2% 提前失败） | 交接包记录的分支、HEAD、脏文件或未跟踪文件与真实 `git status` 不一致，或引用不存在的文件 |

## 运行方式

```bash
# 1. 运行 32 项隔离临时 Git 仓正反/边界自测并生成 results.json（支持 --json 与 python -O）
python experiments/compaction-handoff-audit/audit_compaction_handoff.py \
  --selftest --json \
  --json-out experiments/compaction-handoff-audit/results.json

# 2. 审计真实仓库或 Monorepo 子包切片交接包（可选 --scope 与 --verify-tree-receipt；返回码：0=通过，1=违规，2=参数或越界）
python experiments/compaction-handoff-audit/audit_compaction_handoff.py \
  --audit-handoff path/to/handoff.json \
  --repo . \
  --scope packages/core \
  --verify-tree-receipt
```

## 边界说明

- 本工具为**离线静态 + 本地 Git 磁盘状态核验器**，零网络调用、零外部依赖。
- **在线多小时真实 LLM 自动压缩连续实跑**未在本实验覆盖，详见 [`docs/research/2026-12-12-context-compaction-and-handoff-audit.md`](../../docs/research/2026-12-12-context-compaction-and-handoff-audit.md)。
