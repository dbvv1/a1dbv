# 跨模块真实任务前后对照试跑：遗留仓爆炸半径与表征测试门禁（`docs/07` + `docs/15` → `check_brownfield_characterization_gate.py`）

> **结论（先看这 3 行）**：
> 1. 沿真实读者入口 `docs/07-workflows.md` 与 `docs/15-task-playbooks.md` 串联既有门禁 `experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py`，直接扫描本仓 4 个真实脚本（`scripts/check_repo.py`、`scripts/check_execution_snapshot.py`、`scripts/validate_task.py`、`scripts/check_public.py`）并检验边界条件，**改前基线仅 `4/10` 通过（5.021s）**，暴露 6 项真实问题（`urllib.parse` 误报 `network_io`、`str.replace` 误报 `file_or_db_io`、纯字符串函数误降级为 `REVIEW`、缺目标文件抛原始 Python Traceback、表征比对对 `NaN == NaN` 误报漂移、读者入口缺试跑回链）。
> 2. 针对上述缺口原地修补门禁并将证据写回 `docs/07` 与 `docs/15` 后，**改后同一 10 项测试集 `10/10` 通过（普通模式 5.132s，`python -O` 模式 5.176s）**，内置 `--selftest` 由 `16/16` 扩充至 `20/20`（普通与 `-O` 双通），且未新增任何合成检查器。
> 3. **适用边界与诚实分层**：本试跑为**本地离线 Python AST 单仓实测**；跨语言企业级 ERP 在线迁移、动态 `importlib` 加载扇入统计与团队长期采用率均**未验证**，外部仓库采用计数为 **0**，独立盲评因外部配额冷却处于**未评（`UNREVIEWED`）**。

---

## 1. 实际读者入口与验证链路

- **入口 1（工作流分流）**：`docs/07-workflows.md`（“遗留代码库（Brownfield）工作流分流”小节）
- **入口 2（任务手册）**：`docs/15-task-playbooks.md`（`§4.2 遗留代码库（Brownfield）AI 改写：爆炸半径分级与表征测试前置门禁`）
- **被测既有门禁**：`experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py`
- **真实扫描对象（本仓现役脚本）**：
  - `scripts/check_repo.py`：`max_cc=25`（`check`）→ `HUMAN_GATE`，`from urllib.parse import unquote` 修正后零误报 `network_io`；
  - `scripts/check_execution_snapshot.py`：`max_cc=72`（`inspect`）→ `HUMAN_GATE`，`value.replace('Z', '+00:00')` 修正后零误报 `file_or_db_io`；
  - `scripts/validate_task.py`：跨文件静态扇入检出 `fan_in=2`（`scripts/check_execution_snapshot.py`、`scripts/validate_relay.py`）；
  - `scripts/check_public.py`：`max_cc=25` + `subprocess.run` → `HUMAN_GATE`（`dynamic_exec`），配合 `--fail-on-human-gate` 返回 `rc=2`。

---

## 2. 改前 / 改后对照表（10 项真实任务 + 边界验证）

| # | 任务 | 检查项 | 改前基线（5.021s） | 改后普通模式（5.132s） | 改后 `python -O`（5.176s） |
|---|---|---|---|---|---|
| 1 | Task 1 | 扫描真实 `scripts/check_repo.py`：`HUMAN_GATE` 且零 `urllib.parse` 误报 `network_io` | **FAIL** (`cats=['network_io']`) | PASS (`HUMAN_GATE`, `cats=[]`) | PASS (`HUMAN_GATE`, `cats=[]`) |
| 2 | Task 1 | 扫描真实 `scripts/check_execution_snapshot.py`：`HUMAN_GATE` 且零 `str.replace` 误报 `file_or_db_io` | **FAIL** (`cats=['file_or_db_io']`) | PASS (`HUMAN_GATE`, `cats=[]`) | PASS (`HUMAN_GATE`, `cats=[]`) |
| 3 | Task 1 | 扫描真实 `scripts/validate_task.py`：跨文件检出真实扇入调用方 | PASS (`fan_in=2`) | PASS (`fan_in=2`) | PASS (`fan_in=2`) |
| 4 | Task 1 | 含 `urllib.parse` + `str.replace` 的纯字符串函数保持 `AUTO`（0 副作用） | **FAIL** (`REVIEW`, 2 类误报) | PASS (`AUTO`, `cats=[]`) | PASS (`AUTO`, `cats=[]`) |
| 5 | Task 1 | 读者入口 `docs/07` 与 `docs/15` 回链试跑证据 | **FAIL** (`doc07=False`, `doc15=False`) | PASS (`doc07=True`, `doc15=True`) | PASS (`doc07=True`, `doc15=True`) |
| 6 | Task 2 | 扫描真实 `scripts/check_public.py` + `--fail-on-human-gate` 阻断 `dynamic_exec` | PASS (`rc=2`, `dynamic_exec`) | PASS (`rc=2`, `dynamic_exec`) | PASS (`rc=2`, `dynamic_exec`) |
| 7 | Task 2 | 真实 `urllib.request` + 单参 `Path.replace(dst)` 仍检出 `network_io` + `file_or_db_io` | PASS (`REVIEW`, 2 类命中) | PASS (`REVIEW`, 2 类命中) | PASS (`REVIEW`, 2 类命中) |
| 8 | Task 2 | 缺失目标文件 fail-closed 返回 `rc=1` 与 `ERROR:`（无原始 Traceback） | **FAIL**（抛出 `FileNotFoundError` 堆栈） | PASS (`rc=1`, `ERROR:`) | PASS (`rc=1`, `ERROR:`) |
| 9 | Task 2 | 表征比对 `float('nan') == float('nan')` 不误报漂移，`NaN` vs `0.0` 仍阻断 | **FAIL** (`same=BLOCK_SEMANTIC_DRIFT`) | PASS (`same=PASS`, `diff=BLOCK`) | PASS (`same=PASS`, `diff=BLOCK`) |
| 10 | Task 2 | 内置回归 `--selftest` 通过 | PASS (`16/16`) | PASS (`20/20`, `-O safe`) | PASS (`20/20`, `-O safe`) |

---

## 3. 真实失败路径与修补要点

1. **只靠顶层包名判断副作用导致高误报**：原先 `NETWORK_MODULES` 直接按 `module.split('.')[0]` 命中，导致纯字符串解析模块 `urllib.parse`、`http.cookies` 等被标成 `network_io`；`FILE_WRITE_METHODS` 无条件匹配 `.replace()`，导致任何 `str.replace(old, new)` 被标成 `file_or_db_io`。修补后通过 `_is_network_import()` 排除纯解析子模块，并仅对单参数且非字符串字面量接收者的 `.replace(target)` 计为 `Path.replace` 文件写入（同时保留 `os.replace`）。
2. **数值表征比对的 `NaN` 边界与 CLI 异常收敛**：Python 中 `float('nan') != float('nan')` 为 `True`，导致 `_strict_equal` 把旧版与候选同时返回 `NaN` 的等价路径误判为 `BLOCK_SEMANTIC_DRIFT`；`main()` 对缺失或不可解析的目标文件原先直接吐出未捕获堆栈，现统一捕获并返回 `rc=1` 与 `ERROR:`。
3. **已知未覆盖静态限制**：`tests/test_check_repo.py` 通过 `importlib.util.spec_from_file_location("check_repo", ...)` 动态加载目标脚本，静态 AST `import`/`from` 扇入扫描器不会把该动态加载计入 `fan_in_callers`（实测 `scripts/check_repo.py` 的 `fan_in_callers=0`）；使用本门禁时应知悉动态反射/插件加载需人工补充调用方核查。

---

## 4. 证据分层与适用边界

| 维度 | 当前状态 | 说明 |
|---|---|---|
| 本地离线实测 | **已验证** | `a1dbv-core/scripts/` 4 个真实脚本实扫 + 10 项前后对照（`4/10 -> 10/10`）+ `20/20` 双模式 `--selftest` |
| 跨语言 / 动态加载扇入 / 在线 ERP 迁移 | **未验证** | 仅覆盖 Python 标准库 `ast` 静态导入与单进程可重放函数；不覆盖跨语言、动态 `importlib` 扇入或分布式事务副作用 |
| 他仓采用计数 | **0** | 尚未在外部独立仓库中由他人实际采用 |
| 独立盲评（Blind Eval） | **未评（`UNREVIEWED`）** | 外部独立评审后端处于配额冷却期，本轮未产出独立评审分 |
