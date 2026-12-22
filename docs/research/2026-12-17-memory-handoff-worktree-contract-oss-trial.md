# 跨会话记忆门禁、交接包审计与并行 Worktree 写契约十模块三仓实测（2026-12-17）

> **结论 1（跨模块失败基线）**：在 `Python-Markdown/markdown@748c156`、`bottlepy/bottle@4bf4816` 与 `oil-oil/oil-ui@6abfc51` 隔离工作树上原样串联跨会话记忆门禁（`check_memory_rot_gate.py`）、通用交接模板（`templates/generic/.claude/skills/handoff/SKILL.md`）→ 压缩交接审计（`audit_compaction_handoff.py`）、并行切片与写契约合并预检（`docs/07` `run_isolated_slice.sh` → `check_worktree_contract.py`）及 6 个下游验收脚本，修复前仅 **`12/32`**（主试验 `8/24`、第二独立复用 `4/8`）通过。
> **结论 2（根因收敛与复验）**：收敛三类跨模块契约断层（记忆包目录穿越/软链联接逃逸与单层根文件及 `:line#symbol` 锚点漏检、`handoff/SKILL.md` 标题/加粗中文字段/版本号前缀/JS `$` 符号不兼容、未提交收据绑定切片被误判 `DIRTY_WORKTREE` 且伪造独立 `git init` 目录与 `alembic/versions/` 迁移撞号假绿放行，外加 Python `str.lstrip("./")` 误剥点目录前缀）后，同一 32 项端到端断言 **`32/32`** 全通，三脚本自测分别扩至 **`24/24`、`23/23`、`24/24`**（常规与 `python -O` 一致）。
> **结论 3（证据分层与未验证边界）**：本记录区分**本仓样板自测**（三脚本共 `71/71`）与**他仓隔离工作树实做**（三座外部仓库 `12/32 → 32/32`，下游 6 套脚本与 `handoff/SKILL.md` 均零改动验证）；**他仓采用 = 0**，跨多小时在线自动压缩连续会话、云端并发合并吞吐仍属**未验证**，独立盲评因本地评审后端配额冷却记为**未评**。

## 1. 读者真实路径与受测十模块链路

1. **跨会话记忆预检**：[`docs/03-context-engineering.md`](../03-context-engineering.md) 与 [`docs/17-troubleshooting.md`](../17-troubleshooting.md) 推荐的 [`experiments/agent-memory-rot-gate/check_memory_rot_gate.py`](../../experiments/agent-memory-rot-gate/check_memory_rot_gate.py)。
2. **并行写契约派发预检**：[`docs/07-workflows.md`](../07-workflows.md) 与 [`docs/08-multi-agent.md`](../08-multi-agent.md) 推荐的 [`experiments/worktree-write-contract/check_worktree_contract.py`](../../experiments/worktree-write-contract/check_worktree_contract.py)（`--check-contract`）。
3. **隔离切片执行与树绑定收据签发（零改动消费者）**：[`docs/07-workflows.md`](../07-workflows.md) §3.2 的 `run_isolated_slice.sh`（真实 Git Bash 执行并发出 `TreeBoundVerificationReceipt`）。
4. **会话交接记录与压缩失真审计**：按**零改动** [`templates/generic/.claude/skills/handoff/SKILL.md`](../../templates/generic/.claude/skills/handoff/SKILL.md) 模板编写 `PROGRESS.md`，交给 [`experiments/compaction-handoff-audit/audit_compaction_handoff.py`](../../experiments/compaction-handoff-audit/audit_compaction_handoff.py) 审计。
5. **跨切片干跑三路合并与越界审计**：`check_worktree_contract.py --verify-worktrees`（覆盖提交前带收据切片与提交后分支）。
6. **波次状态、收据风险与对象备料验收（5 套零改动消费者）**：[`scripts/check_execution_snapshot.py`](../../scripts/check_execution_snapshot.py)、[`docs/21-agent-patterns.md`](../21-agent-patterns.md)（`validate_receipt.py` 与 `precheck_sliding_replay.py --receipt`）、[`docs/09-review-and-quality.md`](../09-review-and-quality.md)（`score_diff_review_risk.py --receipt`）、[`scripts/validate_task.py`](../../scripts/validate_task.py)（`--tree-receipt`）、[`scripts/validate_relay.py`](../../scripts/validate_relay.py) 与 [`scripts/prepare_git_delivery.py`](../../scripts/prepare_git_delivery.py)。

## 2. 外部开源仓基线与前后对照结果

- **主试验仓库 A**：[`Python-Markdown/markdown`](https://github.com/Python-Markdown/markdown)（固定提交 `748c156fb811dea9da50731323959c139931e62a`，双并行切片各跑 `183` 项标准库单测）。
- **主试验仓库 B**：[`bottlepy/bottle`](https://github.com/bottlepy/bottle)（固定提交 `4bf4816ab20852a333c72a535b8b8579b4043522`，`test.test_stpl` `48` 项单测 + 提交前同文件冲突与 Alembic 迁移撞号验证）。
- **第二独立复用仓库 C**：[`oil-oil/oil-ui`](https://github.com/oil-oil/oil-ui)（固定提交 `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`，Node.js `v22.23.2` `node --test` ESM + Python `unittest` 双语言切片）。

| 分组 | 断言范围 | 修复前 | 修复后 | 暴露并收敛的真实断层 |
|---|---|---:|---:|---|
| **G1 记忆门禁** | `P01`–`P08`（`Python-Markdown`） | `3/8` | **`8/8`** | 记忆链接 `../` 越界与目录内 NTFS Junction/软链静默放行（`rc=0`）；`BACKTICK_PATH_RE` 强制含 `/` 漏检仓库根单文件与 `:line#symbol` 过期锚点及越界行号；补齐 `glpat-`/`npm_`/`pypi-` 凭据与同一行多密钥去重扫描 |
| **G2 交接模板审计** | `P09`–`P16`（`Python-Markdown`） | `2/8` | **`8/8`** | 原样使用 `handoff/SKILL.md` 标题（`## 身份与恢复检查`、`## 验证完成的工作`、`## 关键决策与原因`）、Windows UTF-8 BOM、加粗中文 Git 键、句首 `[Python 3.13 / v3.7]` 版本号及 `:L55#Markdown` 锚点时全部误报失败；损坏 JSON 直接抛未捕获异常返回 `1`（修复为 `2`）；补齐分离头指针（`detached`）工作树与软链锚点越界拦截 |
| **G3 并行契约与下游合流** | `P17`–`P24`（`Python-Markdown` + `Bottle`） | `3/8` | **`8/8`** | `docs/07` 产出的未提交带收据切片被 `verify-worktrees` 一刀切判 `DIRTY_WORKTREE`，且两切片在提交前改同一文件因分支指针仍停在基线而漏报 `MERGE_TREE_CONFLICT`；伪造独立 `git init` 同名分支目录与 `alembic/versions/0015_*.py` 并行迁移撞号均假绿返回 `rc=0`；`str.lstrip("./")` 误剥 `.vitest`/`.pytest_cache` 前导点导致缓存目录被误判越界写入 |
| **G4 多语言第二独立复用** | `R01`–`R08`（`oil-ui` Node ESM + Python） | `4/8` | **`8/8`** | `[Node v22.23.2]` 前缀与 JS `$presetConfig` 符号锚点、`.vitest` 运行缓存兼容、`bun.lock`/`pnpm-workspace.yaml` 热点争用拦截，以及 `validate_relay.py` + `prepare_git_delivery.py` 全链合并交付 |
| **合计** | **32 项跨模块端到端断言** | **`12/32`** | **`32/32`** | 下游 6 套验收脚本与 `handoff/SKILL.md` 零修改直通 |

## 3. 适用边界

- **何时用这套组合**：任务跨会话换班或拆 2–3 个并行 `git worktree` 切片、且需要把未提交切片的测试收据与三路合并冲突在入库前一次性核清时使用。
- **何时不必全套启用**：单会话 30 分钟内可完成的单文件或紧耦合改动，直接跑目标测试与 `git diff --check` 即可，不必额外建立写契约 JSON 与薄中转包。
