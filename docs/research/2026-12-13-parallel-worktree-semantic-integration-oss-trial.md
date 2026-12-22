# 并行 worktree 跨模块语义整合两仓实测（Node.js + Python）

> **结论**：在两座异构外部公开仓的真实零重叠双 worktree 并行改动中，仅凭各 worktree 各自测试全绿加上 `git merge-tree --write-tree` 退出 `0`，**0/2** 检出跨模块契约破坏（`8.660s`）；改用独立游离整合 worktree（`git worktree add --detach`＋`git merge --no-commit --no-ff`）＋导入来源归属断言＋整合后全量原生测试后，**5/5** 全部通过（`10.289s`），在不污染主工作树的前提下准确拦截运行时／导入崩溃并在修复后跑通全部未修改上游测试。
> **实际读者入口回写**：[`docs/decisions/long-tasks.md#parallel-worktree-semantic-integration`](../decisions/long-tasks.md#parallel-worktree-semantic-integration) 与 [`docs/decisions/upstream-contributions.md`](../decisions/upstream-contributions.md)。
> **独立评价与采用状态**：他仓实做 = 2 座公开仓；样板自测 = 本仓静态门禁；**他仓采用 = 0**；**独立盲评 = 未评（UNREVIEWED）**。

## 1. 受测真实跨模块任务与环境

- **环境**：原生 Windows，Node `v22.23.2`，Python `3.13.5`，Git `2.56.0.windows.1`（`tape` 与 `pytest`/`pretend` 均装在仓外独立运行目录，不改动目标仓源码与测试）。
- **任务 1（Node.js CJS）**：[`fastify/fast-uri`](https://github.com/fastify/fast-uri)（commit `e1f3ccc5`，BSD-3-Clause）。写者 A（`agent-a`）在 `lib/utils.js`、`lib/schemes.js`、`test/util.test.js` 将导出辅助函数 `isUUID` 重命名为 `isValidUuid`；写者 B（`agent-b`，文件零重叠）新增 `lib/uuid-helper.js` 与 `test/uuid-helper.test.js` 引用基线 `isUUID`。
- **任务 2（Python `src/` 布局）**：[`pypa/packaging`](https://github.com/pypa/packaging)（commit `a1527f8b`，Apache-2.0 OR BSD-2-Clause）。写者 A（`agent-a`）在 `src/packaging/utils.py` 将内部正则 `_normalized_regex` 重命名为 `_NORMALIZED_NAME_RE`；写者 B（`agent-b`，文件零重叠）新增 `src/packaging/_extra_norm.py` 与 `tests/test_extra_norm.py` 引用基线 `_normalized_regex`。

## 2. 改前 vs 改后对照结果

| 阶段 | 用例 | 目标仓库 | 结果 | 耗时 | 实测现象 / 诊断 |
|---|---|---|---|---:|---|
| 改前 | `B1` | `fastify/fast-uri@e1f3ccc5` | 漏检（假绿） | `1.050s` | `wt-a` 3,669 过、`wt-b` 3,671 过、`git merge-tree` 退 `0`（0 文本冲突） |
| 改前 | `B2` | `pypa/packaging@a1527f8b` | 漏检（假绿） | `7.606s` | `wt-a` 8,005 过、`wt-b` 8,006 过、`git merge-tree` 退 `0`（0 文本冲突） |
| 改后 | `A1` | `fastify/fast-uri@e1f3ccc5`（整合树未修） | **通过（截获缺陷）** | `0.640s` | `merge` 退 `0` 且来源归属整合树，原生 `tape` 立刻报 `TypeError: isUUID is not a function`（`rc=1`） |
| 改后 | `A2` | `fastify/fast-uri@e1f3ccc5`（整合树修复） | **通过** | `0.399s` | 统一契约后原生 `tape` `3,671 passed, 1 skipped, 0 failed`，主工作树 `git status` 保持干净 |
| 改后 | `A3` | `pypa/packaging@a1527f8b`（整合树未修） | **通过（截获缺陷）** | `1.216s` | `merge` 退 `0` 且来源归属整合树，原生 `pytest` 立刻报 `ImportError: cannot import name '_normalized_regex'`（`rc=2`） |
| 改后 | `A4` | `pypa/packaging@a1527f8b`（负控：残留 `wt-b` `PYTHONPATH`） | **通过（拦截泄漏）** | `3.745s` | 残留 `wt-b/src` 会让整合树 `pytest` 报 `rc=0` 假绿；来源守卫抛出 `AssertionError: PROVENANCE_FAIL`（`rc=1`） |
| 改后 | `A5` | `pypa/packaging@a1527f8b`（整合树修复） | **通过** | `3.629s` | 统一契约后原生 `pytest`（`test_utils`/`test_requirements`/`test_markers`/`test_extra_norm`）`8,006 passed, 0 failed`，主树干净 |

## 3. 返工与实测踩坑

- **隔离测试运行器避免拉取重型 devDependencies**：在 `fastify/fast-uri` 仓内直接执行 `npm install --no-save tape` 会连带解析含 `playwright` 的 `devDependencies` 致超时；改在仓外空目录单独装 `tape` 并通过 `NODE_PATH` 运行后，安装 `3.32s`、全量 3,669 项单测 `0.492s`。
- **上游版本符号核对**：`pypa/packaging` 26.x 已用 `_normalized_regex` 取代旧版 `_canonicalize_regex`，按实读源码调整目标符号后一次跑通（返工 1 次）。

## 4. 适用与未验证边界

- **已验证适用**：2 个零重叠写域并行 `git worktree` 在 Node.js CJS 与 Python `src/` 项目中的跨模块符号／契约语义整合验收，以及防止父壳 `PYTHONPATH` 泄漏导致整合树假绿。
- **尚未验证**：3 个及以上并行分支的多路 octopus 合并、带持久状态的数据库 schema 并发迁移、以及双方同时修改 `package-lock.json`／`uv.lock` 触发依赖树重算的场景；均不外推结论。
