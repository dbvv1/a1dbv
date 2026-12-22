# 跨模块真实任务前后对照试跑：架构漂移与克隆门禁（`docs/09` + `docs/18` → `check_arch_drift_and_clones.py`）

> **结论（先看这 3 行）**：
> 1. 沿真实读者入口 `docs/09-review-and-quality.md` 与 `docs/18-team-adoption.md` 串联既有脚本 `experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py` 扫描本仓真实目录 `tests/` 与 `scripts/` 及边界用例，**改前基线仅 `5/10` 通过（2.176s）**，暴露出 5 项真实缺口（缺少 `--exclude` 存量隔离、`if TYPE_CHECKING:` 误报循环/越层、`ExceptHandler` 变量改名克隆漏检、嵌套块内语句数漏算、非法阈值未 fail-closed）。
> 2. 针对上述 5 项真实缺口原地修补门禁并将证据写回 `docs/09` 与 `docs/18` 后，**改后同一 10 项测试集 `10/10` 通过（普通模式 2.067s，`python -O` 模式 2.043s）**，脚本内置 `--selftest` 由 `16/16` 扩充至 `20/20`（普通与 `-O` 双通），且未新增任何合成检查器。
> 3. **适用边界与诚实分层**：本试跑为**本地离线 Python AST 单仓实测**；跨语言（TS/Go/Rust）AST 克隆、语义等价重构、团队 CI 长期采用率均**未验证**，外部仓库采用计数为 **0**，独立盲评因外部配额冷却处于**未评（`UNREVIEWED`）**。

---

## 1. 实际读者入口与验证链路

- **入口 1（质量与评审）**：`docs/09-review-and-quality.md`（“AI 架构漂移与克隆门禁”小节）
- **入口 2（团队落地与存量治理）**：`docs/18-team-adoption.md`（团队 CI 渐进引入与分层约束小节）
- **被测既有门禁**：`experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py`
- **真实扫描对象**：
  - `tests/`（27 个真实测试文件、672 个函数，最大圈复杂度 `max_cc=15`，`0` 违规）
  - `scripts/`（未排除时检出真实存量高复杂度热点：`check_execution_snapshot.py:44` `inspect` `cc=79`、`check_repo.py:40` `check` `cc=26`；配合 `--exclude research --exclude check_execution_snapshot.py --exclude check_repo.py --max-complexity 25` 扫描其余 8 个脚本 `0` 违规）

---

## 2. 改前 / 改后对照表（10 项真实任务 + 边界验证）

| # | 任务 | 检查项 | 改前基线（2.176s） | 改后普通模式（2.067s） | 改后 `python -O`（2.043s） |
|---|---|---|---|---|---|
| 1 | Task 1 | 扫描真实 `tests/` 目录零误报通过 | PASS (`rc=0`, 27 文件, 0 违规) | PASS (`rc=0`, 27 文件, 0 违规) | PASS (`rc=0`, 27 文件, 0 违规) |
| 2 | Task 1 | 扫描真实 `scripts/` 配合 `--exclude` 渐进隔离存量热点 | **FAIL** (`rc=2`, 不支持 `--exclude`) | PASS (`rc=0`, 8 文件, 0 违规) | PASS (`rc=0`, 8 文件, 0 违规) |
| 3 | Task 1 | 标准 Python `if TYPE_CHECKING:` 类型注解导入零误报 | **FAIL** (`rc=2`, 误报 `CIRCULAR_DEPENDENCY` + `ILLEGAL_LAYER_IMPORT`) | PASS (`rc=0`, 0 违规) | PASS (`rc=0`, 0 违规) |
| 4 | Task 1 | 读者入口 `docs/09` 与 `docs/18` 回链试跑证据 | **FAIL** (`doc09=False`, `doc18=False`) | PASS (`doc09=True`, `doc18=True`) | PASS (`doc09=True`, `doc18=True`) |
| 5 | Task 2 | 真实运行期模块循环依赖仍被阻断 | PASS (`rc=2`, `CIRCULAR_DEPENDENCY`) | PASS (`rc=2`, `CIRCULAR_DEPENDENCY`) | PASS (`rc=2`, `CIRCULAR_DEPENDENCY`) |
| 6 | Task 2 | `except ValueError as err_a/err_b:` 异常变量改名克隆被捕获 | **FAIL** (`rc=0`, 漏检) | PASS (`rc=2`, `LOGIC_CLONE_BLOCK`) | PASS (`rc=2`, `LOGIC_CLONE_BLOCK`) |
| 7 | Task 2 | 真实运行期跨层导入违规仍被阻断 | PASS (`rc=2`, `ILLEGAL_LAYER_IMPORT`) | PASS (`rc=2`, `ILLEGAL_LAYER_IMPORT`) | PASS (`rc=2`, `ILLEGAL_LAYER_IMPORT`) |
| 8 | Task 2 | 非法阈值 `--max-complexity 0` fail-closed 返回 `rc=1` | **FAIL** (`rc=2`, 未校验正整数阈值) | PASS (`rc=1`, `ERROR:`) | PASS (`rc=1`, `ERROR:`) |
| 9 | Task 2 | 内置回归 `--selftest` 通过 | PASS (`16/16`) | PASS (`20/20`, `optimize=0`) | PASS (`20/20`, `optimize=1`) |
| 10 | Task 2 | 不带 `--exclude` 扫描 `scripts/` 检出真实高复杂度热点 | PASS (`rc=2`, `max_cc=79`) | PASS (`rc=2`, `max_cc=79`) | PASS (`rc=2`, `max_cc=79`) |

---

## 3. 真实失败路径与返工记录

1. **首次改后试跑暴露隐藏深层缺陷（返工 1 次）**：
   - 初次补上 `_AstNormalizer.visit_ExceptHandler` 后，检查项 #6 与内置自测第 18 条仍然未触发 `LOGIC_CLONE_BLOCK`（`19/20`）。
   - 根因定位：`normalized_func_fingerprint()` 原先用 `stmt_count = len(stripped_body)` 只统计**顶层语句数**；当函数主体包在 `for` / `try-except` / `if-else` 块中时，即便块内有 8 条以上语句，顶层计数仍只有 3（小于默认 `--min-clone-stmts 5`），导致带控制流包裹的克隆函数集体逃逸。
   - 修复：改为递归统计函数体内全部 `ast.stmt` 节点数，并将 `visit_ExceptHandler` 改为先规范化 `node.name` 再 `generic_visit(node)`；同时将 `normalized_func_fingerprint` 中的 `assert` 替换为显式 `TypeError`，确保 `python -O` 下行为一致。
2. **扫描真实 `scripts/` 目录发现的存量热点（返工 1 次）**：
   - 最初仅排除 `research` 子目录时，门禁在 `scripts/` 顶层真实检出 `check_execution_snapshot.py:44`（`cc=79`）与 `check_repo.py:40`（`cc=26`）。
   - 团队落地启示：存量仓库引入复杂度门禁时，不应直接把全局阈值放宽到 80，而应通过可重复 `--exclude` 精确豁免已登记存量热点文件，对新增/其余脚本保持严格阈值。

---

## 4. 证据分层与适用边界

| 维度 | 当前状态 | 说明 |
|---|---|---|
| 本地离线实测 | **已验证** | `a1dbv-core/tests/`（27 文件）与 `a1dbv-core/scripts/`（10 文件，排除 2 热点+`research` 后 8 文件零违规）+ 10 项前后对照 + `20/20` 双模式 `--selftest` |
| 跨语言 / 语义克隆 / 在线 CI | **未验证** | 脚本仅解析 Python 标准库 `ast`，不覆盖 TypeScript/Go/Rust、跨文件局部片段克隆或等价算法改写 |
| 他仓采用计数 | **0** | 尚未在外部独立仓库中由他人实际采用 |
| 独立盲评（Blind Eval） | **未评（`UNREVIEWED`）** | 外部独立评审后端处于配额冷却期，本轮未产出独立评审分 |
