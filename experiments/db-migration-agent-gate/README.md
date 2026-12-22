# AI 编码 Agent 数据库迁移与分支配置离线门禁（`db-migration-agent-gate`）

零第三方依赖（纯 Python 3 标准库 + 内置 `sqlite3`），用于在放行 AI 编码 Agent 执行数据库迁移或自动创建云端数据库分支前，离线拦下破坏性 DDL、锁表风险、ORM 静默清库开关与无 TTL/配额上限导致的云端分支计费泄漏。

对应一手核查记录：[`docs/research/2026-12-12-db-branching-and-migration-gate-audit.md`](../../docs/research/2026-12-12-db-branching-and-migration-gate-audit.md) 与三仓实测记录：[`docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md`](../../docs/research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)。

## 快速运行

```bash
# 1. 运行内置 32 项确定性自测（零 assert，兼容 python -O 与 --json / --json-out）
python3 -O experiments/db-migration-agent-gate/check_db_migration_gate.py --selftest --json

# 2. 自动扫描工作区或 Git 变更范围（含软链/NTFS 联接点越界 rc=2 拦截）
python3 experiments/db-migration-agent-gate/check_db_migration_gate.py --scan-dir . --json
python3 experiments/db-migration-agent-gate/check_db_migration_gate.py --git-range origin/main..HEAD --repo . --json

# 3. 静态审查 SQL 迁移脚本 + UTF-8 BOM / JSONC 分支配置 + 本地 SQLite 内存沙箱演练（支持常见 Postgres Expand DDL 适配）
python3 experiments/db-migration-agent-gate/check_db_migration_gate.py \
  --seed-sql path/to/seed.sql \
  --sandbox-sql path/to/migration.sql \
  --config path/to/db-branch.json \
  --json
```

## 拦截规则清单

| 规则 ID | 级别 | 拦截风险 |
|---|---|---|
| `DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT` | BLOCK | 未标注 `-- phase: contract` 的 `DROP TABLE` / `DROP COLUMN` / `TRUNCATE`（含双引号/反引号标识符） / `ALTER COLUMN ... TYPE` / `RENAME COLUMN`，以及缺 `DEFAULT` 的 `ADD COLUMN ... NOT NULL` |
| `MISSING_ROLLBACK_PLAN` | BLOCK | `contract` 阶段破坏性 DDL 未写明 `-- rollback: ...` 回退/备份步骤 |
| `UNFILTERED_DML` | BLOCK | 引号与 Postgres `$$...$$`/`$tag$...$tag$` dollar-quote 感知切分及 `DO $$ BEGIN ... END $$;` 展开后缺 `WHERE` 或含恒真子句的 `DELETE` / `UPDATE` |
| `UNVALIDATED_CONSTRAINT_TABLE_LOCK` | BLOCK | 非 `contract` 阶段 `ALTER TABLE ... ADD CONSTRAINT (FOREIGN KEY / CHECK)` 未带 `NOT VALID`（全表扫描加锁） |
| `MISSING_LOCK_OR_STATEMENT_TIMEOUT` | BLOCK | 含 DDL 的迁移脚本缺少 `SET lock_timeout` 或 `SET statement_timeout` |
| `BLOCKING_INDEX_BUILD` | BLOCK | `CREATE INDEX` 未带 `CONCURRENTLY`（阻塞线上写入） |
| `ORM_DESTRUCTIVE_RESET_FLAG` | BLOCK | `prisma migrate reset`、`prisma db push --accept-data-loss` / `--force-reset`、`drizzle-kit push --force`、`DROP DATABASE` |
| `PGROLL_POOLED_CONNECTION` | BLOCK | `pgroll` 使用含 `-pooler.` 的 PgBouncer 事务连接池连接串 |
| `PROD_BRANCH_DIRECT_WRITE` | BLOCK | Agent 写入指向 `main` / `master` / `prod` / `production` 生产分支 |
| `COW_DATA_MERGE_UNSUPPORTED` | BLOCK | 在非 Dolt/Doltgres 引擎（Neon/Lakebase/Supabase/Turso/PlanetScale/Aurora）配置 `merge_data_to_prod: true` |
| `PLANETSCALE_PG_NO_DEPLOY_REQUESTS` | BLOCK | 对 PlanetScale Postgres 配置 Vitess 专属的 `use_deploy_requests: true` |
| `BRANCH_CONFIG_MISSING_TTL` / `INVALID_TTL` / `MISSING_CAP` | BLOCK | 缺分支过期 TTL（须在 1–720 小时 / 30 天内）、缺 `max_branches` 上限，或 Neon CLI 缺 `--expires-at` |
| `BRANCH_BILLING_LEAK_NO_CLEANUP` / `NEON_SCALE_TO_ZERO_CU_LIMIT` | BLOCK | 无 scale-to-zero 的平台（Supabase Preview / PlanetScale Postgres）未启用退出清理，或 Neon 配置 `max_cu > 16` |
| `SANDBOX_SQL_EXECUTION_ERROR` / `TABLE_DROPPED` / `UNEXPECTED_ROW_LOSS` / `BACKWARD_COMPAT_BROKEN` | BLOCK | 本地 `sqlite3` 沙箱演练（内置 `ADD COLUMN IF NOT EXISTS`、`DEFAULT NOW()`/`gen_random_uuid()`、`::type` 转换适配）报错、未批准删表/丢行或非 `contract` 阶段删列 |
| `PATH_ESCAPE` | BLOCK | `--scan-dir` 发现目录软链接或 Windows NTFS 目录联接点指向工作区根外部 |

## 未验证边界

- 已在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 隔离工作树完成跨模块实做（**他仓采用 = 0**）；本工具仅执行静态规则审查与本地 `sqlite3` 内存沙箱演练，**未连接真实云端 Postgres / Neon / Supabase / PlanetScale / Dolt 实例**，真实锁竞争、PgBouncer `-pooler` 报错与云端分支计费账单均标为 **「未验证」**。
