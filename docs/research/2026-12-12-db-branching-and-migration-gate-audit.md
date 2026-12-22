# AI 编码 Agent 数据库分支与 Expand-Contract 零停机迁移核查记录（2026-12-12）

> 核查日期：2026-12-12 · 目标：厘清 2026 年主流「数据库分支」五类底层机制的真实边界与计费陷阱，结合 `pgroll` Expand-Contract 零停机迁移契约，落地零依赖离线静态审查 + 本地 SQLite 沙箱演练门禁（`experiments/db-migration-agent-gate/`）。

## 1. 一手资料核查结论：五类「数据库分支」并非同一种能力

2026-12 的行业实证与厂商官方文档一致指出，「数据库分支（Database Branching）」在营销术语下实际对应 **5 种截然不同的底层机制**。给自主编码或数据 Agent 分配分支前，必须先核对：**是否含数据、能否反向合并数据、是否有 TTL 自动过期、空闲时是否 scale-to-zero**。

| 底层机制 | 代表产品 | 分支是否含数据 | 能否把分支数据合并回生产 | 自动过期（TTL）与 Scale-to-Zero | Agent 工作流关键陷阱 |
|---|---|---|---|---|---|
| **存储层写时复制（CoW）克隆** | Neon / Databricks Lakebase、AWS Aurora Postgres Preview（2026-12-02 预览） | 是（秒级元数据克隆） | **否**（仅隔离验证/预览，不可合并行数据） | Neon 支持 `--expires-at`（最长 **30 天**，RFC 3339）与 **5 分钟空闲缩容至 0** | ① 保护分支/默认分支/父分支不可设 TTL；② Scale-to-Zero 仅限 **<=16 CU**，且**逻辑复制订阅者会阻止缩容至 0**；③ 误以为能像 Git 一样把分支写入合并回主库 |
| **Merkle 树版本化 SQL** | Dolt / Doltgres | 是（Git 风格提交树） | **是**（唯一支持 schema + 单元格级三路合并与冲突表） | 本地/自托管按实例计费，无云端统一自动缩零保证 | 需按 Git 提交/合并流审阅 `dolt_conflicts`；高吞吐 OLTP 延迟与生态兼容性需单独压测 |
| **每 Agent 独立 SQLite 文件** | Turso / AgentFS | 是（Rust 重写 SQLite，元数据 CoW 分支） | **否**（独立隔离状态，不向共享主库三路合并） | 轻量文件/按需拉取，支持 MVCC `BEGIN CONCURRENT` | 适合每会话/每租户隔离状态，不替代共享关系型主库的在线 DDL 演进 |
| **Vitess Schema Deploy Requests vs Postgres** | PlanetScale（MySQL Vitess / Postgres） | MySQL Vitess 开发分支默认仅 schema；**Postgres 分支为空** | MySQL Vitess 仅合并 **schema**（在线 Deploy Request + 回滚窗，不搬行数据）；**Postgres 无 Deploy Requests** | **无免费套餐，无 scale-to-zero**，按活跃时长计费直到手动删除 | **最高频误区**：PlanetScale Postgres 没有 Vitess 的 Deploy Requests，直接对分支改 schema，且从 Branches 页新建默认既不拷 schema 也不拷数据（须从备份恢复）；Agent 循环建分支不删将持续扣费 |
| **全栈预览环境分支** | Supabase Preview Branching | 每个分支为独立实例，**默认无生产数据**（按迁移重放） | **否**（仅通过 Git PR 触发迁移验证） | 付费计划（Pro/Team）**无 scale-to-zero**，约 **$0.01344/branch-hour**（整月约 $9.81/分支） | 适合连同 Auth/Storage/Edge Functions 整套预览；但若 Agent 在重试循环中反复开分支且缺配额上限/自动清理，将产生持续计费泄漏 |

> 补充观察（AgentsCamp 2026-12-04）：TigerData 的零拷贝服务分叉（约 30–90 秒）截至 2026-12 仅适用于 Free 服务，Standard 服务会退化为备份恢复 + WAL 重放；但其 Tiger MCP 在面对破坏性生产调用时默认 fail-closed，值得作为工具权限参考。

## 2. 零停机迁移契约：`pgroll` 与 Expand-Contract 两阶段演进

数据库分支解决的是「Agent 在合并前如何安全试错」，而**把变更安全推向在线生产库**必须靠 **Expand-Contract（扩展-收缩）** 模式，避免单条 `ALTER TABLE` / `DROP COLUMN` 触发长时 `ACCESS EXCLUSIVE LOCK` 或打断旧版本应用读取。

### 2.1 `pgroll` 核心机制与操作硬边界
- **双阶段生命周期**：
  1. **Expand（`pgroll start`）**：仅做向后兼容的增量变更（新增可空列/影子列、建双写回填触发器、批量回填、用 Postgres View 同时对外暴露旧/新两套 schema 版本），不阻塞线上旧应用；
  2. **Deploy & Verify**：灰度和全量发布新应用，切换到新 schema 视图，确认旧版本读取与写入归零；
  3. **Contract（`pgroll complete`）**：清理旧视图、旧列与过渡触发器；在 `complete` 之前随时支持 **`pgroll rollback`** 即时回退。
- **关键实操陷阱（Neon 官方指南 2026-09-24 明确警告）**：
  - 要求 PostgreSQL **14.0+**；
  - `pgroll init` / `start` / `complete` **必须使用直连（non-pooled）连接串**，严禁使用含 `-pooler` 的 PgBouncer transaction-mode 连接池，否则会话级迁移操作会失败。
- **手工 SQL / ORM（Prisma / Drizzle）同理底线**：
  - 任何涉及 `ALTER TABLE` / `CREATE INDEX` / `DROP` 的迁移脚本都应显式声明 **`SET lock_timeout`**（如 `3s`–`5s`）与 **`SET statement_timeout`**，防止等锁队列拖垮全站连接池；
  - Postgres 建索引必须使用 **`CREATE INDEX CONCURRENTLY`**（非阻塞）；
  - 严禁在 Agent 自动化脚本中携带 `prisma migrate reset --force`、`prisma db push --accept-data-loss`、`drizzle-kit push --force` 等清库/静默丢数开关；
  - 严禁无 `WHERE` 条件（或恒真条件 `WHERE 1=1` / `WHERE true`）的 `DELETE` / `UPDATE`。

## 3. 离线门禁设计（`experiments/db-migration-agent-gate/`）

为让团队在合入 PR 或放行 Agent 执行数据库任务前即可零成本拦下高危改动，本仓库落地了纯 Python 3 标准库离线门禁 `check_db_migration_gate.py`（零第三方依赖），包含两部分校验：

1. **静态规则审查（SQL / Prisma / Drizzle / 分支配置 JSON·YAML·Shell）**：
   - `DESTRUCTIVE_DDL_NO_EXPAND_CONTRACT`：拦截未经 `-- phase: contract` 显式声明且无回滚/备份注释的 `DROP TABLE`、`DROP COLUMN`、`TRUNCATE`、`ALTER COLUMN ... TYPE`、`RENAME COLUMN`、`ADD COLUMN ... NOT NULL`（缺 `DEFAULT`）；
   - `UNFILTERED_DML`：拦截无 `WHERE` 或恒真 `WHERE` 的 `DELETE` / `UPDATE`；
   - `MISSING_LOCK_OR_STATEMENT_TIMEOUT`：拦截未声明 `lock_timeout` / `statement_timeout` 的 DDL 脚本，以及未使用 `CONCURRENTLY` 的 `CREATE INDEX`；
   - `ORM_DESTRUCTIVE_OR_POOLER_TRAP`：拦截 Prisma/Drizzle 破坏性重置参数（`--force-reset`、`--accept-data-loss`、`migrate reset`、`push --force`）以及 `pgroll` 配置指向 `-pooler` 事务连接池；
   - `BRANCH_CONFIG_MISSING_TTL_OR_CAP`：审查云端分支配置/脚本是否缺 TTL 过期时间（或超 30 天 / 720 小时）、缺 `max_branches` 并发配额上限、或在无 scale-to-zero 平台（Supabase Preview / PlanetScale Postgres）未开启强制自动清理；
   - `COW_MERGE_OR_PROD_TARGET`：拦截 Agent 直写 `main` / `prod` / `production` 生产分支，或在非 Dolt 引擎（Neon/Supabase/Turso/PlanetScale）上声明 `merge_data_to_prod: true`。
2. **本地 `sqlite3` 沙箱演练（`--sandbox-sql` + 可选 `--seed-sql`）**：
   - 使用 Python 内置 `sqlite3` 在内存/临时库真实执行建表种子与迁移 SQL，核查：① SQL 语法与执行不报错；② 非 `contract` 阶段不发生未声明的表丢失或既有行丢失；③ `expand` 阶段原有列仍可被旧版只读查询消费（向后兼容探针）。

## 4. 未验证边界（明确声明）

以下项目因离线本地验证环境限制，标记为 **「未验证」**，切勿当作已完成实测：
- **云端真实计费账单与分支创建/销毁延迟**：Neon、Supabase Preview、PlanetScale Postgres、Dolt/Doltgres、Turso、AWS Aurora Postgres Preview 的真实账单消耗与 API 延迟均为 **「未验证」**，文中单价与上限仅引自 2026-09 至 2026-12 官方文档与公开对比报告；
- **真实 PostgreSQL 14+ / `pgroll` / PgBouncer `-pooler` 在线复现**：本仓库离线门禁使用 Python 内置 `sqlite3` 做本地沙箱演练，未连接真实 PostgreSQL 实例复现 `ACCESS EXCLUSIVE LOCK` 争用、`CREATE INDEX CONCURRENTLY` 或 PgBouncer `-pooler` 会话报错，标记为 **「未验证」**；
- **高并发生产切换与双写触发器开销**：`pgroll` 批量回填触发器在大表（千万行级）上的 IOPS/复制延迟影响标记为 **「未验证」**。

## 5. 一手来源索引

- AgentsCamp（2026-12-04）：[Best Branching Databases for AI Agents (2026): Neon vs Dolt](https://agentscamp.com/guides/comparisons/best-branching-databases-for-ai-agents-2026)
- Neon 官方文档（2026-11-10 / 2026-11-04 / 2026-12-08 / 2026-09-24）：[Branch Expiration (TTL)](https://neon.com/docs/guides/branch-expiration) · [Scale to Zero](https://neon.com/docs/introduction/scale-to-zero) · [Branching with Neon CLI](https://neon.com/docs/guides/branching-neon-cli) · [Zero-downtime migrations with pgroll](https://neon.com/guides/pgroll)
- PlanetScale 官方文档：[PlanetScale Postgres Branching](https://planetscale.com/docs/postgres/branching)
- Layerbase（2026-12-09）：[Aurora branching (preview) vs Neon, PlanetScale, Layerbase](https://layerbase.com/blog/aurora-branching)
- Encore.dev（2026-12-01）& Draxlr（2026-10-08）& Jet Admin（2026-09-29）：[Supabase vs Neon (2026)](https://encore.dev/articles/supabase-vs-neon) · [Draxlr 价格与分支对比](https://www.draxlr.com/blogs/supabase-vs-neon/) · [Jet Admin 计费核对](https://www.jetadmin.io/blog/neon-vs-supabase/)
- Dolt 官方主页：[Dolt | Git for Data](https://www.doltdb.com/)
- Turso 官方文档与博客（2026-05-27）：[What is Turso?](https://turso.tech/what-is-turso) · [Turso Partner Program](https://turso.tech/blog/turso-partner-program)
- `pgroll` 官方仓库与站点：[xataio/pgroll](https://github.com/xataio/pgroll) · [pgroll.com](https://pgroll.com/) · [Xata Blog: pgroll 5k stars (2026-08-03)](https://xata.io/blog/pgroll-5k-stars-on-github)
- Ankur Yadav（2026-08-03）：[Zero-Downtime Database Migrations (Expand-Contract)](https://thebackenddevelopers.substack.com/p/zero-downtime-database-migrations)
