# PR 评审覆盖与证据门禁跨模块真实任务实测（2026-12-12）

**结论**：从实际读者入口 [`docs/09-review-and-quality.md`](../09-review-and-quality.md) 与 [`experiments/pr-review-coverage-gate/README.md`](../../experiments/pr-review-coverage-gate/README.md) 按指引执行 [`check_pr_review_gate.py`](../../experiments/pr-review-coverage-gate/check_pr_review_gate.py)，修改前在 10 项真实仓库/真实补丁/回执绕过任务中仅 **1/10 通过**（9.62s N+1 子进程瓶颈、重命名 diff 字节虚增 5.5×、空/`FAIL`/未知 `verdict` 静默放行、大小写 `author_type` 绕过、单文件超 32 KiB 缺少 hunk 拆分门禁、不支持离线 `.patch`）。定向修复并补齐 18 条回归自测后，常规与 `python -O` 均达到 **10/10 通过**，`a1dbv-core` 412 个真实脏文件审计耗时由 **9.6226s 降至 0.6335s（15.2× 提速）**。

**验证范围与诚实边界**：本记录属于本地真实仓库、临时 Git 重命名场景与两份真实统一补丁文件（`memos-reading-adoption.patch` 74 KiB、`dotenv-upstream-717.patch` 5 KiB）的离线对照实测；**不代表**线上 PR 平台误报/漏报率或跨模型评审胜负，**他仓外部采用目前为 0**，**独立盲评当前为未评（UNREVIEWED）**。

## 1. 实际读者入口与实测任务

- **主读者入口**：[`docs/09-review-and-quality.md`](../09-review-and-quality.md)「AI PR 评审分层与证据接收表」L0 行、[`docs/18-team-adoption.md`](../18-team-adoption.md) 评审门禁索引、[`experiments/pr-review-coverage-gate/README.md`](../../experiments/pr-review-coverage-gate/README.md)。
- **主任务（真实脏工作树 + Git 重命名 + 回执绕过）**：
  1. 在 `a1dbv-core` 真实脏工作树（412 文件 / 5,395,099 B / 148 分片）执行 `--audit-repo .`。
  2. 在真实 Git 仓库执行 `git mv` 改名加 1 行修改及未跟踪 UTF-8 中文文件名，分别审计工作树与 `HEAD~1...HEAD`。
  3. 构造 4 类真实易出现的回执绕过：空/`FAIL`/`MAYBE` verdict、`author_type: "Agent"` 无 `human_owner`、45 KiB 单文件仅填 `shards_reviewed: 1` 未填 `hunk_split_reviewed`。
- **第二个真实任务（离线 PR 统一补丁边界验证）**：
  - 使用 `--patch` 审计仓内已有的两份真实上游/采用补丁：[`experiments/memos-reading-adoption.patch`](../../experiments/memos-reading-adoption.patch)（60 文件 / 74,118 B，超 32 KiB 上限需 3 分片）与 [`experiments/dotenv-upstream-717.patch`](../../experiments/dotenv-upstream-717.patch)（3 文件 / 4,989 B，单包覆盖）。

## 2. 修改前后对照结果

| 任务编号 | 实测场景 | 修改前（1/10） | 修改后（10/10，常规 & `-O`） | 根因与改法 |
|---|---|---|---|---|
| T1 | `a1dbv-core` 412 脏文件 `--audit-repo .` | FAIL（`9.6226s`） | PASS（`0.6335s`，`5,395,099 B` / `148` 分片） | 逐文件 `git diff -- <path>` N+1 子进程 → 单趟 `git -c core.quotepath=false diff -M` 解析 |
| T2 | 工作树 `git mv` + UTF-8 中文未跟踪文件 | FAIL（`2,131 B` 整文件虚增） | PASS（`388 B` 真实重命名增量） | 单趟 `-M` 统一 diff 解析 + 八进制转义路径还原 |
| T3 | `HEAD~1...HEAD` 重命名范围审计 | FAIL（`1,885 B` 整文件虚增） | PASS（`344 B` 真实重命名增量） | 同上，`diff -M BASE...HEAD` 一次解析 |
| T4 | 真实 74 KiB `.patch`（`memos-reading-adoption.patch`） | FAIL（CLI 不支持 `--patch`） | PASS（60 文件 / `74,118 B` / 3 分片） | 复用统一 diff 解析器新增 `--patch` 入口 |
| T5 | 空 verdict / `FAIL` verdict 回执 | FAIL（均误判 `passed=True`） | PASS（阻断 `MALFORMED_RECEIPT` / `REVIEW_VERDICT_NOT_PASSING`） | 显式区分 `PASSING_VERDICTS`、`NON_PASSING_VERDICTS` 与空值 |
| T6 | `author_type: "Agent"` 无 `human_owner` | FAIL（误判 `passed=True`） | PASS（阻断 `MISSING_HUMAN_OWNER`） | 大小写归一化匹配 `agent/ai/bot/copilot/automation` |
| T7 | 45 KiB 超大单文件未确认 hunk 拆分 | FAIL（仅 `shards_reviewed=1` 误过） | PASS（阻断 `OVERSIZED_FILE_NOT_HUNK_SPLIT`） | 单文件超 `max_packet_bytes` 强制校验 `hunk_split_reviewed: true` |
| T8 | 未知 `verdict: "MAYBE"` 与合法排除 | FAIL（`MAYBE` 误判 `passed=True`） | PASS（阻断 `INVALID_VERDICT`，合法排除通过） | 未知 verdict 不再静默放行 |
| T9 | 第二份真实 5 KiB `.patch`（`dotenv-upstream-717.patch`） | FAIL（不支持 `--patch`） | PASS（3 文件 / `4,989 B` / 单包通过） | 验证小体积单包离线补丁边界 |
| T10 | `--selftest`（常规 + `python -O`，无 `assert`） | PASS（12/12） | PASS（18/18，零 `assert`） | 补齐 6 条真实失败回归用例 |

## 3. 适用边界与未验证项

- **适用**：本地 Git 工作树、`BASE...HEAD` 分支差异及标准 `diff --git` 统一 `.patch` 文件的覆盖率、截断分片与回执完备性机检。
- **不适用 / 边界**：
  - 不解析非 Git 格式的纯 context diff 或二进制补丁内部语义；二进制文件仅按 Git diff 头部字节计入，超大二进制仍需人工在 `explicitly_excluded` 中说明原因。
  - 只核验“有没有覆盖、有没有分片、有没有实跑通过命令与人类 owner”，**不判定**代码逻辑是否正确、测试断言是否充分或安全边界是否完整。
  - 闭源评审 SaaS 在真实业务仓的线上误报率、多模型配对评审胜负仍为**未验证**；外部采用为 **0**；独立盲评当前为**未评（UNREVIEWED）**。
