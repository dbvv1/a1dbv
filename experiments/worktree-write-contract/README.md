# Multi-Agent Worktree Write Contract & Dry-Run Merge Gate

纯 Python 3 标准库离线门禁脚本，用于在多 Agent 并行 Worktree 编码的**派发前**校验写边界契约，并在**合入前**执行越界 diff 核验与无副作用三路合并检测（`git merge-tree --write-tree`）。

## 拦截规则一览

| 阶段 | 规则码 | 拦截内容 |
|---|---|---|
| 派发前静态校验 | `GLOB_WRITE_OVERLAP` | 同波次并行 Agent 的 `allow_write` 路径/glob 存在交集 |
| 派发前静态校验 | `SHARED_HOTSPOT_CONTESTED` | `package.json`/`go.mod`/`schema`/路由/锁文件未声明唯一 `hotspot_owners` |
| 派发前静态校验 | `READONLY_SPINE_VIOLATION` | 任务写边界侵入 `shared_spine_readonly` 共享主干 |
| 派发前静态校验 | `DEPENDENCY_CYCLE` | 任务 `depends_on` 存在环路 |
| 派发前静态校验 | `WAVE_DEPENDENCY_VIOLATION` | 下游任务与所依赖上游排在同一波次（必须延后波次串行） |
| 执行后合前校验 | `WORKTREE_BRANCH_MISMATCH` | Worktree 当前检出分支（`HEAD`）与契约声明的 `branch` 不一致 |
| 执行后合前校验 | `OUT_OF_BOUNDS_WRITE` | Worktree 实际 `git diff base_ref...branch`（三点分叉差量）或未提交改动越出 `allow_write` / 触碰禁写区 |
| 执行后合前校验 | `DIRTY_WORKTREE` | 合并前 Worktree 残留未提交或未跟踪文件 |
| 执行后合前校验 | `MERGE_TREE_CONFLICT` | 真实无副作用三路合并（`git merge-tree --write-tree`）检出隐性冲突 |
| 执行后合前校验 | `NUMBERED_MIGRATION_COLLISION` | 两并行分支各自新增同编号迁移文件（`git merge-tree` 返回 0 但运行时必炸） |

## 运行方式

```bash
# 1. 运行 32 项真实多 Worktree Git 仓正反/边界自测并输出 results.json（支持 --json 与 python -O）
python experiments/worktree-write-contract/check_worktree_contract.py \
  --selftest --json \
  --json-out experiments/worktree-write-contract/results.json

# 2. 派发前静态校验写边界契约（返回码：0=通过，1=违规，2=参数/文件缺失）
python experiments/worktree-write-contract/check_worktree_contract.py \
  --check-contract path/to/contract.json \
  --repo .

# 3. 执行后校验多 Worktree 越界改动 + 无副作用三路合并检测
python experiments/worktree-write-contract/check_worktree_contract.py \
  --verify-worktrees path/to/contract.json \
  --repo .
```

## 边界说明

- 本门禁覆盖文件级写边界、热点归属、编号迁移碰撞与无副作用三路合并检测；跨文件语义契约漂移（如 `formatPrice` 签名/单位变更）仍须在合并态临时工作树中运行类型检查与集成测试拦截。
- **外部公开仓实测**：2026-12-13 在 `pallets/click` 与 `pallets/itsdangerous` 两座公开仓前后实跑 8 组真实并行场景（2/8 → 8/8），2026-12-18 扩展至 `xyflow` 与 `floating-ui` Monorepo 不相交子包 `package.json`/`index.ts` 与分离头指针 `slice_receipt` 合并核验，详见 [`docs/research/2026-12-13-worktree-write-contract-oss-trial.md`](../../docs/research/2026-12-13-worktree-write-contract-oss-trial.md) 与 [`docs/research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md`](../../docs/research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)；**他仓采用 = 0，独立盲评未评，在线多 Agent 真实耗时加速比未验证**。
- 早期调研背景见 [`docs/research/2026-12-12-multi-agent-worktree-write-contract-audit.md`](../../docs/research/2026-12-12-multi-agent-worktree-write-contract-audit.md)。
