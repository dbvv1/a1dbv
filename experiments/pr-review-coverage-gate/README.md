# PR Diff Coverage & Review Evidence Gate

纯 Python 3 标准库（零第三方依赖）可重跑门禁脚本，用于在 AI 评审或人工签收前拦截三类高频漏审缺陷：

1. **未跟踪文件与重命名对账**：`git diff HEAD` 默认不包含未跟踪的新增测试或脚本文件；脚本通过单趟 `git -c core.quotepath=false status --porcelain=v1 -z -uall` + `git diff -M`（或 `BASE...HEAD` / 离线 `--patch`）对账 `staged + unstaged + untracked` 全量变更，避免逐文件子进程开销与重命名整文件字节虚增。
2. **大 Diff 与超大单文件静默截断**：当总评审包超过阈值（默认 `32,768` 字节 / `32 KiB`）时，自动标出尾部会被静默裁掉的文件并输出确定性分片计划；总包超限须声明 `sharded_review: true` 且 `shards_reviewed` 达标，单文件超限须显式声明 `hunk_split_reviewed: true`。
3. **空洞 LGTM 与非法裁决拦截**：拒绝空/`FAIL`/未知 `verdict`、缺少 `exit_code == 0` 实跑命令、忽略非零退出码、修改代码未核对调用方（`caller_impact_checked`），或大小写不敏感的 Agent/AI/Bot PR 缺少 `human_owner` 的回执。

## 快速运行

```sh
# 1) 运行 32 项正反 + 边界 + 缺输入回归自测，并对当前仓库或 Monorepo 子包（--scope）执行覆盖与截断审计
python experiments/pr-review-coverage-gate/check_pr_review_gate.py \
  --selftest --json \
  --json-out experiments/pr-review-coverage-gate/results.json

# 2) 对离线下载的 PR .patch/.diff 文件执行覆盖与截断分片审计
python experiments/pr-review-coverage-gate/check_pr_review_gate.py \
  --patch path/to/pr.patch

# 3) 对指定回执 JSON 执行完整门禁校验（校验失败返回退出码 1）
python experiments/pr-review-coverage-gate/check_pr_review_gate.py \
  --audit-repo . \
  --receipt path/to/review-receipt.json
```

## 评审回执最小 Schema

```json
{
  "verdict": "PASS",
  "author_type": "agent",
  "human_owner": "maintainer-name",
  "reviewed_files": ["src/app.py", "tests/test_app.py"],
  "explicitly_excluded": [],
  "sharded_review": false,
  "shards_reviewed": 1,
  "hunk_split_reviewed": false,
  "caller_impact_checked": true,
  "verification_commands": [
    {"command": "pytest tests/test_app.py", "exit_code": 0}
  ]
}
```

## 边界说明

- 本脚本只验证**覆盖范围、截断分片与实跑回执完整性**，不替代模型语义审查或人工架构判断，也不调用任何闭源评审 SaaS API。
- 输出 JSON 仅记录仓库名与相对 POSIX 路径，不写入本地绝对路径或敏感凭据。
- 一手基准核查与跨模块真实任务实测见 [`docs/research/2026-12-12-ai-pr-review-bottleneck-and-coverage-gate.md`](../../docs/research/2026-12-12-ai-pr-review-bottleneck-and-coverage-gate.md) 与 [`docs/research/2026-12-12-pr-review-coverage-gate-chain-trial.md`](../../docs/research/2026-12-12-pr-review-coverage-gate-chain-trial.md)。
