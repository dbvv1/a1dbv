# 代码检索契约、Hashline 行锚点编辑与数据库迁移门禁三仓八模块实测（2026-12-17）

**结论（开头三行）**：
1. 在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51`（Node.js ESM + Python）隔离工作树串联 3 套自建工具循环/数据库门禁与 5 套未修改下游验收工具，32 项端到端校验从改前 **`0/32`**（主验证 `0/24`、独立二次复用 `0/8`）提升至改后 **`32/32`**（`65.27s`），三脚本 `python -B -O` 无 `assert` 自测均达 **`28/28`（共 `84/84`）**，跨三仓 `90` 个真实源文件无损编辑重放实现 **`0` 例 Hashline 静默错改**。
2. 真实开源语料暴露并根治 8 类仅靠合成样板无法检出的失效：`--search` 误扫 `.git/HEAD` 与软链/NTFS 目录联接点越界、旁观 `import mod` 造成符号调用方假阳性、**连续空行上游移位导致单行哈希碰撞静默覆写**（`bottle.py` 头部空行）、关联 `git worktree` 中 `.git` 指针文件导致 `--session` 落盘崩溃、SQL 字面量内分号误报与表别名/`OR 1=1`/双引号 `TRUNCATE` 漏报、Postgres Expand DDL（`ADD COLUMN IF NOT EXISTS` / `NOW()` / `gen_random_uuid()` / `'{}'::jsonb`）在本地 `sqlite3` 沙箱报错，以及普通 `package.json` 被误判为数据库分支策略。
3. **证据分层与适用边界**：本记录属于**他仓隔离工作树实做**（3 座外部开源仓 + 5 套未修改下游工具二次复用）与**本仓确定性自测**（`84/84`）；**他仓采用 = 0**，**独立盲评 = 未评**；在线多模型真实检索/编辑账单、大型守护进程 LSP 冷启动延迟、真实云端 Postgres/Neon/Supabase/PlanetScale 分支计费与高并发锁争用均标为 **「未验证」**。

## 1. 被测八模块链路与固定外部仓库

- **固定外部开源仓库（全部克隆于仓外隔离临时目录，不触碰上游远端）**：
  - 主验证仓 A：[`bottlepy/bottle`](https://github.com/bottlepy/bottle) `@ 4bf4816ab20852a333c72a535b8b8579b4043522`（单文件 4,500+ 行核心框架 + `test/` 套件）
  - 主验证仓 B：[`Python-Markdown/markdown`](https://github.com/Python-Markdown/markdown) `@ 748c156fb811dea9da50731323959c139931e62a`（多子包相对导入层级；`markdown/blockprocessors.py` 含连续 8 处字节完全一致的 `        block = blocks.pop(0)`）
  - 独立二次复用仓 C（多语言 Node.js ESM + Python）：[`oil-oil/oil-ui`](https://github.com/oil-oil/oil-ui) `@ 6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（`skills/oil-motion-effect/scripts/spring.mjs` 391 行 ESM 物理动画引擎 + Python `tests/test_build_explorer.py`）
- **被测与串联工具（3 套升级实验脚本 + 5 套未修改下游消费者）**：
  1. [`experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py`](../../experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py)（对应 [03 §1.2](../03-context-engineering.md#12-即时检索选路agentic-search-grep-vs-vector-rag-vs-lsp2026-实证) 与 [16 §4.1](../16-building-agents.md#检索工具设计与返回形态2026-0811-实证)）
  2. [`experiments/edit-format-reliability-bench/bench_edit_formats.py`](../../experiments/edit-format-reliability-bench/bench_edit_formats.py)（对应 [16 §4.7](../16-building-agents.md#47-编辑接口选型hashline-锚点-vs-str_replace-vs-apply_patch) 与 [21 §4](../21-agent-patterns.md#四条高频开源借用反模式速查)）
  3. [`experiments/db-migration-agent-gate/check_db_migration_gate.py`](../../experiments/db-migration-agent-gate/check_db_migration_gate.py)（对应 [10 §3.6](../10-security.md#36-数据库迁移与云端分支防线破坏性-ddl-与分支计费泄漏门禁) 与 [15 §5](../15-task-playbooks.md#5-迁移重构升级与退役)）
  4. **5 套零修改直连下游消费者**：[07](../07-workflows.md) `run_isolated_slice.sh`（Git Bash 隔离 `git worktree` 切片与全树收据生成）、[21](../21-agent-patterns.md) `validate_receipt.py` 与 `precheck_sliding_replay.py`、[09](../09-review-and-quality.md) `score_diff_review_risk.py`、`scripts/validate_task.py --tree-receipt`、`scripts/prepare_git_delivery.py`。

## 2. 真实开源仓暴露的 8 类核心失效与根因修复对照

| 模块 | 改前在真实开源仓上的实测失效（`before: 0/32`） | 根因级修复与改后结果（`after: 32/32`） |
|---|---|---|
| **检索与符号解析** `audit_retrieval_and_shape.py` | ① `--search "ref: refs/heads/"` 扫入 `.git/HEAD` 返回 `MATCH (rc=0)` 而非合法 `NO_MATCH (rc=1)`，且跨出工作区 NTFS 联接点泄漏外部文件；② UTF-8 BOM 首行破坏 `^` 锚点；③ 仅支持合成固定 fixture，且初版对含 `import bottle` 却未引用目标符号的 17 个测试文件产生假阳性 | 统一工作区遍历器排除 `.git`/`__pycache__`/`node_modules`，越界软链/NTFS 联接点立即报 `PATH_ESCAPE (rc=2)`；全链路 `utf-8-sig` 解码；新增 `--ast-refs` 与 `--compare-rename`，支持 Python 包相对导入（`Python-Markdown` `markdown.util:Registry` 跨 6 模块精准命中）、忽略未触达目标符号的旁观模块导入（`bottle:MultiDict` 实测 `7` 处 AST 代码引用 vs `180` 处文档/docstring/PO 文本位点）及 Node.js ESM `.mjs` 导入导出解析 |
| **行锚点编辑接口** `bench_edit_formats.py` | ① 仅能评测内置 20 行字符串，无真实文件 CLI；② **真实 `bottle.py` 头部连续空行发现单行哈希碰撞漏洞**：上游前插 2 行后旧空行移至目标空行索引，纯单行校验和相同而静默改错行；③ 关联 `git worktree` 中 `.git` 为 `gitdir:` 指针文件，`--session .git/...` 创建目录即崩溃 | 新增 `serve` / `apply-hashline` / `apply-str-replace` / `--replay-repo` 与 $O(1)$ 模逆元无状态令牌 `<5char>.<8hex>`（覆盖 >640 万行）；**将 8 位校验和绑定到 `±3` 行去尾空白邻域与文件总行数**，彻底消灭 `bottle` 空行移位静默错改（三仓 `29+40+21=90` 文件重放 `0` 静默错改）；自动穿透 `git worktree` `.git` 指针文件并原样保留 UTF-8 BOM + CRLF |
| **数据库迁移门禁** `check_db_migration_gate.py` | ① PowerShell `utf-8-sig` BOM + JSONC 分支策略直接报 `MALFORMED_BRANCH_CONFIG_JSON`；② `clean.split(";")` 切碎字符串字面量 `'/a;b'` 误报无 `WHERE`，却漏放表别名 `UPDATE routes r SET`、`OR 1=1` 恒真删除与双引号 `TRUNCATE "routes"`；③ 标准 Postgres Expand DDL 在 `sqlite3` 沙箱报语法与非常量 `DEFAULT` 错误；④ 普通 `package.json` 误报缺 `ttl_hours` | 引号感知分号切分器与顶层 `WHERE` 提取器同时消除 `'/a;b'` 误报并拦截别名 DML、`OR 1=1`/`'a'='a'` 与引号 `TRUNCATE`；按分支键集合区分 `db-branch.json` 与 `package.json`（保留 `prisma migrate reset` / `drizzle-kit push --force` 拦截，零假阳性）；内置 Postgres Expand DDL → `sqlite3` 干跑适配层与 `--scan-dir` + `PATH_ESCAPE` 联接点守卫 |

## 3. 前后对照与二次独立复用汇总（32 项检查 + 84 项 `-O` 自测）

| 检查分组 | 覆盖范围 | 改前（`before`） | 改后（`after`） |
|---|---|---|---|
| `P01–P08`（检索契约与 `bottle` 切片） | `.git` 隔离、UTF-8 BOM、NTFS 联接点 `rc=2`、`bottle` Python AST 引用与 `semantic ⊂ textual` 对照、`0/1/2/PAST_END` 四态契约、`28/28` `-O` 自测、`run_isolated_slice.sh` → 四套收据/风险校验器 | `0 / 8` | **`8 / 8` PASS** |
| `P09–P16`（Hashline 编辑与 `Python-Markdown` 切片） | BOM+CRLF 字节级保真、`bottle.py` 空行移位 `E_STALE_ANCHOR`、`blockprocessors.py` 8 处重复样板第 3 处精准修改 + `TestBlockParser` 单测、多 hunk 原子批处理与 `E_BATCH_OVERLAP`、`--repo-root` `E_PATH_ESCAPE`、`bottle`(29)+`markdown`(40) 无损重放、`28/28` `-O` 自测、无状态令牌切片全链路 | `0 / 8` | **`8 / 8` PASS** |
| `P17–P24`（DB 迁移门禁与红蓝修复闭环） | BOM+JSONC 分支配置、字符串分号零误报 vs 别名/`OR 1=1`/双引号 `TRUNCATE` 阻断、Postgres Expand DDL `sqlite3` 内存沙箱、`package.json` 去误报、`--scan-dir` + 联接点阻断、`28/28` `-O` 自测、Hashline 修复违规迁移闭环、`prepare_git_delivery.py` | `0 / 8` | **`8 / 8` PASS** |
| `R01–R08`（多语言仓 `oil-ui@6abfc51` 二次复用） | Node.js ESM `spring.mjs` 引用解析、`21` 文件重放 + 无状态锚点注入 `micro` 预设并通过 `node --test`、`package.json` + Postgres 遥测表 Expand 迁移扫描、Git Bash `run_isolated_slice.sh` 跑通 ESM+Python+DB 全套门禁并直连 `validate_receipt.py` / `precheck_sliding_replay.py` / `score_diff_review_risk.py` / `validate_task.py --tree-receipt` / `prepare_git_delivery.py`、三脚本 `0` AST `assert` | `0 / 8` | **`8 / 8` PASS** |

## 4. 明确边界与何时不必挂载上述脚本

- **何时直接复用既有基础设施**：日常小仓检索直接用宿主内置 `rg`（确认其已区分无匹配与报错退出码即可）；已原生针对 `apply_patch` 后训练的模型或 `<60` 行短文件直接用原生补丁/严格唯一 `str_replace`，不必强加行锚点读侧 token 税；仅持只读数据库账号或已有成熟 DBA + CI 迁移流水线（如 Flyway / Atlas / `pgroll` 直连预演库）时，优先落实隔离分支凭据与 TTL，不必重复串联本地 `sqlite3` 干跑脚本。
- **未验证项（保持诚实声明）**：本轮仅验证离线静态契约、本地 `sqlite3` 内存演练与三座开源仓隔离工作树自动化切片；**在线多模型检索与编辑 token 账单、真实 `pyright`/`tsserver` 大仓冷启动、真实云端 Postgres 锁队列争用及分支计费账单**均未连接外部付费服务实测，统一标为 **「未验证」**。
