# Monorepo 子包沙箱／Hook 审计、Postgres `DO $$` 迁移门禁、Svelte/Vue 编辑基准与 150 份真实盲评回执校准十四模块实测（2026-12-18）

> **三行结论**
> 1. **真实失败基线（`0/32` → `32/32`）**：用 5 座外部开源仓（`sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、二次独立复用 `floating-ui/floating-ui@c3042f1`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51`）、本仓真实 Postgres 迁移（`experiments/constraint-scope-consumer/reader-migration/corrected.sql`）及 150 份历史真实 `universal_blind_eval` 回执串联测试 5 套剩余门禁时，全部暴露根层失配：`check_sandbox_egress_gate.py` 与 `audit_mcp_and_hooks.py` 在 Monorepo 子包目录漏扫工作区根 `.git/hooks`、`.vscode/{tasks,settings,mcp}.json`、根 `package.json` `postinstall`、`.devcontainer` 与 `.claude/.codex/.gemini` 配置；`check_db_migration_gate.py` 按裸 `;` 劈裂 Postgres `DO $$ BEGIN ... END $$;` 块导致块内无条件 `DELETE FROM users;` 静默绕过、漏报无 `NOT VALID` 的外键锁表且 `sqlite3` 沙箱遇 `DO $$` 即崩溃；`bench_edit_formats.py` 遇前置 `--json` 参数崩溃、漏扫 `.svelte`/`.vue`/`.mts` 且未拦截跨文件 `--session` 错绑；`calibrate_llm_judge.py` 仅认扁平 `.jsonl` 而对 150 份真实 `.json` 盲评回执 `0/150` 解析失败。
> 2. **根层修复与实测发现**：在 Monorepo 安全层补齐祖先 Git／`pnpm-workspace`／linked worktree `commondir` 回溯、OAuth 2.1 §5.3.2 URL 查询串／userinfo 明文凭据拦截、无填充 RFC 4648 Base64url 工具元数据投毒解码及根联接点越界 `rc=2`；在 SQL 词法层支持 `$tag$...$tag$` dollar-quote 切分与 `DO $$` 递归展开、拦截无 `NOT VALID` 的 `ADD CONSTRAINT (FOREIGN KEY/CHECK)` 并适配 `public.` 模式在 `sqlite3` 沙箱完成演练；在编辑基准层统一前置 `--json` 子命令解析、原生支持 `.svelte`/`.vue` SFC 并强制校验 `--session` 绑定文件一致性（`E_SESSION_FILE_MISMATCH`）；在评审校准层原生解析 150 份真实盲评回执，量化出 **53 份单点盲审中裸 LLM 对 33 份缺陷样本误放行 27 次（裸 `TNR = 18.18%`、`agreeableness_gap = +81.82%`，确定性证据回执门禁全部否决）** 与 **97 对换序 `ab-compare` 位置一致性 `91.75%`（翻转 `8` 对、双平局 `13` 对）**，串联 9 个未修改模块达 **`32/32` 全绿**（`160×2=320` 项双模式自测、`0` AST `assert`）。
> 3. **证据分层与未验证边界**：`320` 项双模式自测属**样板自测**；5 座外部开源仓、真实 Postgres 迁移与 150 份历史盲评回执串联属**本仓对外部开源仓及真实历史回执的本地离线实测**；**他仓采用 = 0**；云端 MicroVM 逃逸抗性、真实云端 Postgres 大表锁争用、多模型在线编辑成功率及多模型实时盲评账单标为**「未验证」**；本轮因本地独立评审后端处于 429 配额冷却标为**「未评」**。

- **对应专题**：[04 MCP](../04-mcp.md)、[06 Hooks 与护栏](../06-hooks-and-guardrails.md)、[09 代码评审与质量](../09-review-and-quality.md)、[10 安全与权限](../10-security.md)、[15 常见任务剧本](../15-task-playbooks.md)、[16 自建编码 Agent](../16-building-agents.md)、[21 Agent 设计模式](../21-agent-patterns.md)、[22 Agent 效果评估](../22-agent-evaluation.md)
- **串联模块（5 个升级门禁 + 9 个未修改协同/下游验证器，共 14 模块）**：
  - 升级门禁：`experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py`、`experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`、`experiments/db-migration-agent-gate/check_db_migration_gate.py`、`experiments/edit-format-reliability-bench/bench_edit_formats.py`、`experiments/llm-judge-bias-calibrator/calibrate_llm_judge.py`
  - 未修改协同与下游入口：`experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py`、`experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py`、`docs/07-workflows.md`（`run_isolated_slice.sh`）、`scripts/check_repo.py`、`scripts/validate_relay.py`、`scripts/validate_task.py`、`scripts/check_execution_snapshot.py`、`scripts/check_public.py`、`scripts/prepare_git_delivery.py`

## 1. 修复前真实失败基线 vs 修复后复验对照

| 检查组 | 样本与目标仓库 | 修复前基线 (`before`) | 修复后复验 (`after`) | 根因与架构层修复 |
|---|---|---:|---:|---|
| **Block A (`P01–P05`)**：Monorepo 子包沙箱与挂载炸弹门禁 | `svelte@10fdca7` (`packages/svelte`)、`xyflow@a50bf03` (`packages/system`) + 30 例公开语料 | `0/5` | **`5/5`** | 子包缺少 `.git` 时未上溯工作区根或 linked worktree `commondir`，漏检根钩子、`.vscode/tasks.json`、根 `package.json` `postinstall` 与 `.devcontainer`；补齐祖先根回溯、`--no-git-root`、`--json`/`--json-out` 与根联接越界 `rc=2` |
| **Block B (`P06–P10`)**：Monorepo 子包 MCP／Hook 安全审计 | `svelte@10fdca7`、`xyflow@a50bf03` + OAuth URL 凭据与无填充 Base64url 工具集 | `0/5` | **`5/5`** | 子包扫描漏掉根 `.claude/settings*.json`、`.codex/config.toml`、`.vscode/mcp.json` 与 `.gemini/settings*.json`；远端 MCP 漏检 URL 查询串／userinfo 令牌，且 `% 4 != 0` 跳过无填充 Base64url 投毒。三处一并根治 |
| **Block C (`P11–P15`)**：Postgres `DO $$` 迁移门禁与 SQLite 演练 | `reader-migration/corrected.sql` + `DO $$` 删表/清表对抗样本 + Git 变更范围 | `0/5` | **`5/5`** | 裸 `;` 切分打碎 `$$...$$` 块致块内 `DELETE FROM users;` 漏检，且漏检缺 `NOT VALID` 的外键锁表；补齐 `$tag$` 词法切分、`DO $$` 递归展开、`UNVALIDATED_CONSTRAINT_TABLE_LOCK`、`public.` 沙箱适配与 `--git-range` |
| **Block D (`P16–P20`)**：Svelte/Vue Hashline 编辑与 11 模块切片交付 | `xyflow` `.svelte` 组件目录、`xyflow` `packages/system` 隔离切片 | `0/5` | **`5/5`** | `raw_argv[0]` 硬编码致前置 `--json` 报错，扩展名漏 `.svelte`/`.vue`/`.mts`/`.cts`，且 `--session` 未校验目标文件身份；补齐统一参数路由、SFC 注释探针与 `E_SESSION_FILE_MISMATCH` |
| **Block E (`P21–P24`)**：150 份真实历史独立盲评回执离线校准 | `53` 份单点 `blind-review` + `97` 对换序 `ab-compare` JSON 回执 | `0/4` | **`4/4`** | `audit-panel-dir` 原先仅扫 `.jsonl`；补齐 `universal_blind_eval` 双模式 `.json` 回执解析、分数差 `small`/`large` 自动分层与根目录联接越界 `rc=2` |
| **Block F (`R01–R08`)**：独立外部仓二次复用与确定性校验 | `floating-ui@c3042f1` (`packages/core` & `App.vue`)、`bottle@4bf4816`、`oil-ui@6abfc51`、Drizzle 工作区 | `0/8` | **`8/8`** | 零特判通过 `floating-ui` 纯 `.vue` 目录重放、JSONC `.vscode/mcp.json` URL 凭据阻断、`bottle` 无状态锚点编辑后单测全绿、Drizzle `DO $$ NOT VALID` 扫描与 11 模块切片交付 |
| **总计** | **5 座外部开源仓 + 真实 Postgres 迁移 + 150 份真实盲评回执** | **`0/32`** | **`32/32`** | 5 套门禁 `32/32 × 2 = 320` 项 `-B`／`-B -O` 双模式自测全绿，`0` AST `assert` |

## 2. 真实工件实测关键量化发现

1. **150 份真实历史 `universal_blind_eval` 回执的迎合偏差与换序稳定性量化（`P21`、`P22` & `R08`）**：
   - **单点评审裸 LLM 的 `TNR` 塌缩与确定性证据门禁价值（`N = 53`）**：在 53 份真实历史 `blind-review` 回执中，经逐项确定性证据校验最终真值为 `20` 份通过、`33` 份不通过；但裸 LLM 首次上报的 `reportedVerdict` 对全部 `20` 份合格样本给出 `PASS`（`TPR = 100.0%`），却对 `33` 份存在缺回执、未验证声明或条款失败的样本**误给 `27` 次 `PASS`**（`overriddenToFail = true`），裸 **`TNR` 仅 `18.18%`（`6/33`）**，`agreeableness_gap` 高达 **`+81.82%`**。这在真实仓库评审日志上直接印证了 `arXiv:2510.11822v2` 报告的 `TPR > 96% / TNR < 25%` 迎合塌缩，证明把“逐条确定性证据回执缺失即硬否决”挡在 LLM 裁决外层，比单纯增加同质 LLM 多数投票更有效。
   - **成对 A/B vs B/A 换序位置一致性（`N = 97`）**：在 97 对真实 `trials=2` 换序 `ab-compare` 回执（`gemini-4-hydrogen-medium`）中，`89/97` 对在交换 Alpha/Beta 槽位后维持一致结论（**`position_consistency = 91.75%`**，`flipped = 8` 即翻转率 **`8.25%`**，双平局 `13` 对即 `13.40%`），满足 `>= 85%` 一致性门槛但证实约 `8%` 的单次成对比较仍会发生槽位翻转，印证关键方案对比必须保留 `trials=2` 换序双跑。
2. **Postgres `DO $$` 幂等迁移块的静态漏检与锁表盲区（`P11–P13`）**：
   - 社区与 Supabase 常见配方习惯把 `ALTER TABLE ... ADD CONSTRAINT` 包进 `DO $$ BEGIN IF NOT EXISTS (...) THEN ... END IF; END $$;`。只认单/双引号的简单 SQL 切分器既会被内部 `;` 切碎语法树导致本地沙箱演练失败，又会因外层语句以 `DO $$` 开头而漏放块内无 `WHERE` 的 `DELETE FROM` 以及未加 `NOT VALID` 的全表扫描外键锁。

## 3. 适用边界与未验证声明

- **证据分层**：① 样板自测：5 套门禁 `160 × 2 = 320` 项双模式自测与仓库 9 套 `239` 项单测；② 本仓对外部仓及历史真实回执实测：5 座固定 commit 开源仓、本仓真实 Postgres 迁移与 150 份真实盲评回执 `0/32 → 32/32`；③ 他仓采用：`0`；④ 未验证／未评：云端沙箱内核逃逸、真实云端 Postgres 锁等待、跨模型在线编辑胜率与本轮独立盲评（`codex`／`agy` 处于 429 配额冷却，保留待评包标「未评」）。
