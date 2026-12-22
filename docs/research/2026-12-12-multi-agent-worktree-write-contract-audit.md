# 多 Agent 并行 Worktree 写边界契约与合并冲突核查记录

> **结论先行：裸 Git Worktree 只隔离文件系统与 `.git/index.lock`，解决不了共享热点争用与隐性语义冲突。** 2026 年一手研究与工程反例一致指出：把冲突留到合并期处理代价极高——在 STORM（2026-05）的高耦合仓库子集上，裸 `GitWorktree` 成功率从低耦合 82.1% 骤降至 **36.3%**；OpenReview `uFeEnUBabz`（2026-11-18）主张把**执行前写权限契约（Pre-Execution Write Contract）**前置为一等原语；Flavio Copes（2026-12-11）则给出了两分支各自全绿、`git merge` 退出码 `0` 零冲突、合并后却在 `main` 上静默输出 `$NaN` 的可复现反例。因此，多 Agent 并行必须先过**派发前写边界静态门禁**，完工后再过**越界 diff 核验 + 无副作用三路合并检测（`git merge-tree`）+ 合并态联合验收**。

## 1. 一手来源与核实范围

| 来源 | 发布/更新日期 | 核心范围 | 核实方式 |
|---|---|---|---|
| **OpenReview `uFeEnUBabz`**（*Conflicts Are Predictable: Stop Coordinating Multi-Agent Coding Only at Runtime*，NeurIPS 2026 Position Paper Track） | 2026-11-18 | 主张以执行前写权限契约替代运行时/合并期冲突补救；ACG 原型静态预测每任务写集、编译可提交锁文件与依赖分组并做合前校验 | 核实 OpenReview 官方公开页面摘要与元数据（[OpenReview](https://openreview.net/forum?id=uFeEnUBabz)；正文 PDF 未自动抓取，不引用正文未核数字） |
| **Flavio Copes**（*Parallel agent conflicts: semantic merges, shared state, and isolation*） | 2026-12-11 | 拆解 Git worktree 隔离与共享边界、4 类并发冲突矩阵、双 worktree 零冲突合并却产出 `$NaN` 的实操复现、槽位端口/DB 隔离与临时 worktree 串行合并队列 | [全文通读](https://flaviocopes.com/parallel-agent-conflicts/) |
| **STORM**（*Multi-agent Collaboration with State Management*，arXiv:2605.20563v1） | 2026-05-19 | 在 Commit0-Lite（16 仓）与 PaperBench Code-Dev（20 篇）上跨 3 款模型对照 Single-Agent、GitWorktree 与写时状态一致性（STORM） | [全文通读](https://arxiv.org/html/2605.20563v1)（含表 1–9 与附录 A–E） |

> **未验证边界**：本轮仅核实公开一手文献与工程复盘，并在真实本地隔离多 Worktree Git 仓落地静态契约 + 越界 diff + `git merge-tree` 离线门禁与 12 项自测；**在线多 Agent 真实耗时加速比（含真实 API 并发墙钟时间与端到端合并成本）标注为「未验证」**。

---

## 2. 为什么“开了 Worktree”依然会在合并期翻车

### 2.1 执行前写契约 vs 运行时补救（OpenReview `uFeEnUBabz`）

- 现有多数多 Agent 编码系统让多个 Agent 并行改代码，再靠消息通信、分支合并或 Manager 事后调解。
- 论文指出大量文件级冲突与写边界越界在**执行前就可静态预测**；留到运行时才处理会导致多 Agent 重复读重叠上下文、产出互不兼容的修改，并把大量推理 token 浪费在事后整合上。
- 对应工程原语是**执行前写权限契约（Pre-Execution Write Contract）**：明确每个 Agent 允许写的文件集合、必须串行化的预测冲突分组，以及合入前的写集合规校验。

### 2.2 四类并行冲突：Worktree 只拦住了最轻的一类（Flavio Copes 2026-12-11）

Git worktree 只隔离 4 样东西：工作目录文件、暂存区（`index.lock`）、`HEAD` 指向的分支、以及目录内本地构建产物；而 `.git/objects`、分支名、`hooks`、本机端口（`3000`/`4000`）、本地 DB/Redis 与**代码契约**仍然全局共享：

| 冲突类型 | 典型碰撞面 | Worktree 能拦住？ | `git merge` 能报错？ | 核心防线 |
|---|---|---:|---:|---|
| **1. 同目录竞争与文本行重叠** | 同文件覆盖、`.git/index.lock`、同行修改 | 目录竞争：能；行重叠：否 | 能（exit 1 冲突标记） | Worktree + 显式写边界契约 |
| **2. 热点账本与生成物** | `package-lock.json` / `go.mod`、编号迁移（`0014_a.sql` vs `0014_b.sql`）、barrel `index.ts`、codegen | 否 | 仅部分能（编号迁移不同名直接 exit 0） | 共享主干单写者、时间戳迁移名、合后重生成 |
| **3. 静默语义冲突（契约漂移）** | 函数签名、单位（分 vs 元）、返回空值约定跨文件失配 | 否 | **否（exit 0 零冲突）** | 先落共享主干契约 / 向后兼容过渡 + 合并态集成门禁 |
| **4. 共享本机运行时状态** | `localhost:3000`、本地 Postgres/SQLite、Redis DB 0、Playwright 目录 | 否 | 否 | 按 Worktree 槽位隔离端口/DB/临时目录（`strictPort: true`） |

- **静默 `$NaN` 复现案例**：Worktree A 把 `formatPrice(cents)` 重构为 `formatPrice({ cents, currency = '$' })` 并更新已知调用方（单测全绿）；Worktree B 在新文件 `src/receipt.js` 中按旧签名调用 `formatPrice(4900)`（单测全绿）。两分支**零重叠文件**，`git merge` 以 `0` 退出零冲突，但合并到 `main` 后 `node --test` 立刻输出 `'Total paid $NaN'`。

### 2.3 高耦合仓库下裸 Worktree 崩塌实证（STORM `arXiv:2605.20563v1`）

在 Commit0-Lite（4 名工程师并行）与 PaperBench Code-Dev（2 名工程师）的跨模型对照中：

| 模型（Commit0-Lite） | Single-Agent (`Score_w / Score`) | GitWorktree (`Score_w / Score`) | STORM (`Score_w / Score`) | 关键信号 |
|---|---|---|---|---|
| Claude Sonnet 4.6 | `20.7 / 66.4`（Cost eff 3.2） | `24.6 / 63.8`（Cost eff 8.6） | **`46.2 / 82.5`**（Cost eff 6.3） | GitWorktree 成本效率最差（2.7× 单体） |
| Qwen 3.6 Plus | `34.0 / 75.3` | **`16.7 / 57.4`** | **`61.4 / 70.5`** | 裸 GitWorktree 比单体低 **17.9 分** |
| DeepSeek V4 Pro | `26.8 / 65.2` | **`18.5 / 44.0`** | **`32.3 / 63.2`** | 裸 GitWorktree 比单体低 **21.2 分** |

- **耦合分层崩塌**：按跨文件耦合度分层（Sonnet 4.6），`GitWorktree` 在低/中耦合为 `82.1% / 89.0%`，但在**高耦合仓库骤降至 `36.3%`**（同期单 Agent `59.5%`，写时一致性 STORM `70.9%`）。
- **窄范围不等于独立范围**：即使 91.4%（`k=4`）或 85.1%（`k=8`）的子任务仅限单文件，首轮文件范围重叠率仍达 `21.7%`（`k=4`）与 `35.1%`（`k=8`），与评审打回率高度正相关（`k=8` 时 `r = 0.78`）。
- **单体反胜区**：小而自包含仓库（如 `chardet`：`99.7%` 单体 vs `0.3%` GitWorktree / `22.1%` STORM）强行拆并行反而显著倒退，且**所有模型上单体成本效率均为最优**。

---

## 3. 离线写边界契约与三路干跑合并门禁落地

本仓在 [`experiments/worktree-write-contract/check_worktree_contract.py`](../../experiments/worktree-write-contract/check_worktree_contract.py) 落地纯 Python 3 标准库离线门禁（含 12 项基于真实临时多 Worktree Git 仓的正反/边界自测），覆盖派发前与合入前两道硬关：

1. **派发前静态契约门禁（`--check-contract`）**：拦截同波次 Agent 写边界 glob 重叠（`GLOB_WRITE_OVERLAP`）、共享热点/锁文件/schema/路由入口无主争用（`SHARED_HOTSPOT_CONTESTED`）、写边界侵入只读共享主干（`READONLY_SPINE_VIOLATION`）、依赖环（`DEPENDENCY_CYCLE`）与同波次依赖倒挂（`WAVE_DEPENDENCY_VIOLATION`）。
2. **执行后 Worktree 越界与干跑合并门禁（`--verify-worktrees`）**：实跑各 Worktree `git diff` + `git status` 拦截越界写禁区（`OUT_OF_BOUNDS_WRITE`）与未提交脏状态（`DIRTY_WORKTREE`）；再对同波次分支两两执行**无副作用三路合并检测（`git merge-tree --write-tree`）**拦截隐性文本/重命名冲突（`MERGE_TREE_CONFLICT`），并额外拦截 `git merge-tree` 放行但运行时必炸的**同序号并发迁移文件冲突**（`NUMBERED_MIGRATION_COLLISION`）。

**依据**：[OpenReview uFeEnUBabz](https://openreview.net/forum?id=uFeEnUBabz)（2026-11-18）、[Flavio Copes Parallel Agent Conflicts](https://flaviocopes.com/parallel-agent-conflicts/)（2026-12-11）、[STORM arXiv:2605.20563v1](https://arxiv.org/html/2605.20563v1)（2026-05-19）及本仓离线多 Worktree 门禁自测 `experiments/worktree-write-contract/results.json`；**在线多 Agent 真实耗时加速比标「未验证」**；核实 2026-12-12。
