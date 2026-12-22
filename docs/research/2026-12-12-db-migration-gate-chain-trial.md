# 跨模块真实任务前后对照试跑：数据库迁移与分支防线门禁（`docs/10` + `docs/15` → `check_db_migration_gate.py`）

> **结论（先看这 3 行）**：
> 1. 沿真实读者入口 `docs/10-security.md` 与 `docs/15-task-playbooks.md` 串联既有门禁 `experiments/db-migration-agent-gate/check_db_migration_gate.py`，按真实 Expand-Contract 迁移、本地 `sqlite3` 沙箱演练、云端分支 JSON 配置与边界负例执行前后对照，**改前基线仅 `3/10` 通过（0.957s）**，暴露 5 项真实缺口（SQL 字符串字面量含 `--` 被误裁断导致 `UNFILTERED_DML` 误报、JSON 布尔值 `true` 利用 Python `isinstance(True, int)` 绕过 `ttl_hours`/`max_branches` 校验、畸形 JSON 静默 fail-open 放行、缺失文件与坏 `--seed-sql` 抛原始 Traceback 未收敛、读者入口缺试跑回链）。
> 2. 针对上述缺口原地修补门禁并将证据写回 `docs/10` 与 `docs/15` 后，**改后同一 10 项测试集 `10/10` 通过（普通模式 0.949s，`python -O` 模式 0.994s）**，内置 `--selftest` 由 `14/14` 扩充至 `19/19`（普通与 `-O` 双通），且未新增任何合成检查器。
> 3. **适用边界与诚实分层**：本试跑为**本地离线静态规则 + 内存 `sqlite3` 沙箱实测**；线上 Postgres 14+ 锁争用、PgBouncer `-pooler` 实测、云端真实分支计费与大表双写触发器开销均**未验证**，外部仓库采用计数为 **0**，独立盲评因外部配额冷却处于**未评（`UNREVIEWED`）**。

---

## 1. 实际读者入口与验证链路

- **入口 1（安全防线）**：`docs/10-security.md`（`§3.6 数据库迁移与云端分支防线：破坏性 DDL 与分支计费泄漏门禁`）
- **入口 2（任务手册）**：`docs/15-task-playbooks.md`（`§5 大规模迁移与升级` 中数据库分支与 Expand-Contract 小节）
- **被测既有门禁**：`experiments/db-migration-agent-gate/check_db_migration_gate.py`

---

## 2. 改前 / 改后对照表（10 项真实任务 + 边界验证）

| # | 任务 | 检查项 | 改前基线（0.957s） | 改后普通模式（0.949s） | 改后 `python -O`（0.994s） |
|---|---|---|---|---|---|
| 1 | Task 1 | 含 `--` 字符串字面量的安全 Expand SQL（`UPDATE ... SET slug='x--y' WHERE id=1;`）零误报通过 | **FAIL** (`BLOCK`, `UNFILTERED_DML`) | PASS (`rc=0`, `PASS`) | PASS (`rc=0`, `PASS`) |
| 2 | Task 1 | 端到端 `--sandbox-sql` + `--seed-sql` 在内存 `sqlite3` 保行保列演练通过 | **FAIL** (`BLOCK`) | PASS (`rc=0`, 2 行保留) | PASS (`rc=0`, 2 行保留) |
| 3 | Task 1 | 合法 Neon 分支 JSON 配置（`ttl_hours=24`, `max_branches=10`, `max_cu=4`）通过 | PASS (`rc=0`, `PASS`) | PASS (`rc=0`, `PASS`) | PASS (`rc=0`, `PASS`) |
| 4 | Task 1 | 带 `-- phase: contract`、`-- rollback:` 与超时守卫的收缩期 `DROP COLUMN` 通过 | PASS (`rc=0`, `PASS`) | PASS (`rc=0`, `PASS`) | PASS (`rc=0`, `PASS`) |
| 5 | Task 1 | 读者入口 `docs/10` 与 `docs/15` 回链试跑证据 | **FAIL** (`doc10=False`, `doc15=False`) | PASS (`doc10=True`, `doc15=True`) | PASS (`doc10=True`, `doc15=True`) |
| 6 | Task 2 | 布尔值 `"ttl_hours": true` / `"max_branches": true` 被拦截（堵死 `bool` 继承 `int` 绕过） | **FAIL** (`rc=0`, 0 命中放行) | PASS (`rc=1`, `INVALID_TTL`+`MISSING_CAP`) | PASS (`rc=1`, `INVALID_TTL`+`MISSING_CAP`) |
| 7 | Task 2 | 畸形 JSON 分支配置（尾逗号语法错）fail-closed 拦截 | **FAIL** (`rc=0`, 静默放行) | PASS (`rc=1`, `MALFORMED_BRANCH_CONFIG_JSON`) | PASS (`rc=1`, `MALFORMED_BRANCH_CONFIG_JSON`) |
| 8 | Task 2 | 缺失 `--sql` 文件 fail-closed 返回 `rc=1` 与 `ERROR:`（无原始 Traceback） | **FAIL**（抛出 `FileNotFoundError` 堆栈） | PASS (`rc=1`, `ERROR:`) | PASS (`rc=1`, `ERROR:`) |
| 9 | Task 2 | 畸形 `--seed-sql` 沙箱种子脚本返回 `SANDBOX_SEED_ERROR`（无原始 Traceback） | **FAIL**（抛出 `sqlite3.OperationalError` 堆栈） | PASS (`rc=1`, `SANDBOX_SEED_ERROR`) | PASS (`rc=1`, `SANDBOX_SEED_ERROR`) |
| 10 | Task 2 | 内置回归 `--selftest` 通过 | PASS (`14/14`) | PASS (`19/19`) | PASS (`19/19`) |

---

## 3. 真实失败路径与修补要点

1. **正则删注释误伤 SQL 字符串字面量**：原先 `_strip_sql_comments()` 用 `re.sub(r"--[^\n]*", "", ...)` 全局剥离，遇到 `UPDATE posts SET slug = 'x--y' WHERE id = 1;` 会把 `--y' WHERE id = 1;` 一并删掉，既会误报 `UNFILTERED_DML`，也会在上一条语句含 `'a--b';` 时吞掉分号导致两条语句粘连。修补后改为引号感知扫描器，完整保留单/双引号字面量与 `''` 转义。
2. **两处真实 fail-open 绕过**：
   - Python 中 `bool` 是 `int` 子类，`isinstance(True, int)` 为 `True` 且 `True == 1`，导致 `"ttl_hours": true` 与 `"max_branches": true` 同时绕过正整数/范围校验；现显式拒绝 `bool`。
   - 畸形 `.json` 或 `{...}` 配置原先被 `except json.JSONDecodeError: cfg = None` 静默跳过并返回 `PASS`；现改为 fail-closed 输出 `MALFORMED_BRANCH_CONFIG_JSON`。
3. **沙箱种子与 CLI 文件 I/O 异常收敛**：`run_sqlite_sandbox()` 为 `seed_sql` 增加 `try/except sqlite3.Error` 返回 `SANDBOX_SEED_ERROR`；`main()` 统一捕获 `OSError`/`UnicodeDecodeError` 并输出 `ERROR:` 与 `rc=1`。

---

## 4. 证据分层与适用边界

| 维度 | 当前状态 | 说明 |
|---|---|---|
| 本地离线实测 | **已验证** | 10 项前后对照（`3/10 -> 10/10`）、内存 `sqlite3` 端到端沙箱演练 + `19/19` 双模式 `--selftest` |
| 线上 Postgres / PgBouncer / 云端真实计费 | **未验证** | `sqlite3` 无法模拟 Postgres 锁队列、`CREATE INDEX CONCURRENTLY` 并发冲突或云端真实账单 |
| 他仓采用计数 | **0** | 尚未在外部独立仓库中由他人实际采用 |
| 独立盲评（Blind Eval） | **未评（`UNREVIEWED`）** | 外部独立评审后端处于配额冷却期，本轮未产出独立评审分 |
