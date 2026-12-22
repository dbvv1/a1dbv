# 十九模块读者内联脚本与仓库验收器五仓全链路实测（2026-12-18）

**结论**：直接提取并运行主干指南与决策页（`docs/03`、`06`、`08`、`09`、`17`、`18`、`20`、`21`、`24` 与 `docs/decisions/long-tasks.md`）中的 12 段读者内联参考脚本，串联 `scripts/validate_relay.py` 及 6 个未修改的仓库入口与跨模块门禁（`docs/07` `run_isolated_slice.sh`、`scripts/{validate_task,check_execution_snapshot,check_repo,check_public,prepare_git_delivery}.py` 与 `experiments/compaction-handoff-audit`），在五座固定 SHA 外部开源仓上暴露并修复了 **Monorepo 子包控制面 0 字节失明与 JSONC 解析中断、`tree_sha` 跨模块分裂（含 `scripts/validate_relay.py` 漏排 `.claude_review_state.json`）、Vitest 套件头双计／零测假绿、以及 `.svelte`／`.vue` UI 层漏扫**四类系统断层。
**实测变化**：原样指引跨五仓 32 项端到端断言 **`0/32` 通过**（主链路 `0/24`、独立二轮复用 `0/8`）；在根层统一祖先 Git／Monorepo 发现、11 项 `:(glob,exclude)` 规范树哈希、Vitest `Test Files` 剥离与零测阻断、`.kiro`／锁文件四端防护及 SFC 行对齐脚本扫描后，32 项断言 **`32/32` 全绿**。
**证据分层与边界**：本轮包含 **12 个内联脚本 `-B`／`-B -O` 双模式与契约核验（样板自测）** 与 **五座外部开源仓隔离工作树端到端串联（他仓做过）**；**他仓采用 = 0**，独立盲评**未评**（本地盲评后端处于 429 配额冷却），跨多小时在线 LLM 净收益与托管服务端策略覆盖仍标**「未验证」**。

## 1. 被测开源基线与跨模块读者路径

| 角色 | 外部开源仓库与固定版本 | 真实读者任务与串联入口 |
|---|---|---|
| 主实测仓 1 | `sveltejs/svelte@10fdca7`（含 `packages/svelte` 与关联 `git worktree`） | 子包启动 `03`/`17`/`18` 控制面自检 → `06` `stop_verify.py` 实跑 `npx vitest run packages/svelte/src/utils.test.ts` → `21` → `09 --scope` → `decisions/long-tasks.md` → 未修改 `validate_task.py`／`check_public.py`／`prepare_git_delivery.py` |
| 主实测仓 2 | `xyflow/xyflow@a50bf03`（`1,121` 文件 TS/Svelte Flow Monorepo） | `03`/`18` 子包 `packages/system` JSONC `.vscode/mcp.json` 与累计 `>32 KiB` 预算 → `06` `guard_paths.py` 子包相对路径拦截 → 未修改 `07` `run_isolated_slice.sh` → `21`／`09 --scope`／`long-tasks`／`audit_compaction_handoff.py` → `24` 扫描 `examples/svelte/src/routes`（`83` 个 `.ts`+`.svelte` 文件） |
| 主实测仓 3 | `bottlepy/bottle@4bf4816`（Python Web 框架） | `06` `guard_paths.py`（`test/` 子目录拦 `../.kiro` 与 `../uv.lock`）+ 零测假绿阻断 → `20` `wave_runner.py` 实跑 `unittest`（`>70` 项 0 跳过，含 `.venv` 与 `.claude_review_state.json`） → 未修改 `validate_relay.py`／`validate_task.py`／`check_execution_snapshot.py` |
| 第二独立复用 1 | `floating-ui/floating-ui@c3042f1`（`1,705` 文件 TS/Vue Monorepo） | `packages/core` 子包 `03`/`17`/`18` 上溯 + `packages/vue/test/visual/App.vue` 架构分层扫描 + 未修改 `07` `run_isolated_slice.sh` → `06`（`49` 项无 `4+49=53` 双计）→ `21`（含滑动主干 `merge-tree` 冲突预检）→ `09 --scope` → `long-tasks` → 未修改 `validate_relay.py`／`validate_task.py`／`check_execution_snapshot.py` |
| 第二独立复用 2 | `oil-oil/oil-ui@6abfc51`（Node ESM + Python 多语言仓） | 子目录 `skills/oil-motion-effect` 控制面上溯 + `20` `wave_runner.py` 双门禁（Python + Node `curate-media.mjs` 单测，含 `.cache` 与 `.claude_review_state.json`）→ `21` → `09 --enforce-receipt` → 未修改 `validate_task.py`／`check_public.py`／`prepare_git_delivery.py` |

## 2. 原样指引暴露的四类真实跨模块失败与根因修复

1. **Monorepo 子包控制面 0 字节失明、根联接点穿透与 `.vscode/mcp.json` JSONC 报错（`docs/03`、`docs/17`、`docs/18`）**：
   - **原样失败**：在 `svelte@10fdca7` 的 `packages/svelte` 子包启动时，三份脚本均未向上回溯外层 `.git`／`pnpm-workspace.yaml` 根目录，报告 `0 B` 指令与 `0` 项 Skill（漏计根 `AGENTS.md` Git LF blob `590 B`／CRLF `601 B` 与 `svelte-code-writer` Skill，且在 `xyflow`/`floating-ui` 子包漏拦累计 `36 KiB > 32 KiB` 指令链与根级 MCP 风险）；VS Code／Cursor 官方支持行尾逗号与 `//`、`/* */` 注释的 `.vscode/mcp.json`／`.cursor/mcp.json` 被裸 `json.loads` 判语法错误；传入 NTFS 联接点工作区时先 `.resolve()` 导致退出 `0` 放行。
   - **根层修复**：三脚本统一接入先验软链／NTFS 联接点祖先链（命中退 `2`）的 `_resolve_workspace_root(..., no_git_root=...)` 与字符串感知 `_strip_jsonc()`（仅对 `.vscode/mcp.json` 与 `.cursor/mcp.json` 启用，`.claude/settings*.json` 与 `.codex/hooks.json` 保持严格 RFC 8259），并将 `docs/18` `rglob` 改为剪枝 `.svelte-kit`/`.turbo`/`.cache`/`coverage` 的 `os.walk`。
2. **五处内联收据脚本与 `scripts/validate_relay.py` 的 `tree_sha` 跨模块分裂及 `.kiro`／锁文件缺口（`docs/06`、`docs/08`、`docs/09`、`docs/20`、`docs/21`、`docs/decisions/long-tasks.md`、`scripts/validate_relay.py`）**：
   - **原样失败**：`scripts/validate_task.py` 与 `docs/07` `run_isolated_slice.sh` 使用 11 项 `:(glob,exclude)**/...` 计算规范 `tree_sha`，而五处内联收据脚本仍只排除 `("*pending_approvals.jsonl", "*__pycache__*")`，且 `scripts/validate_relay.py` 在 `GIT_WORKTREE_SKIP_NAMES` 与 `git_worktree_tree_sha()` 中漏排 `.claude_review_state.json`——工作树一旦存在 `.claude_review_state.json`、`.venv/`（900 行）、`.turbo/`、`.svelte-kit/` 或 `.cache/`，`run_isolated_slice.sh` 产出的收据在 `long-tasks.md` 报 `rc=4 stale tree_sha`（如 `xyflow` `9e7c11702a63 != 0d20830ecace`）与 `rc=7` 未声明脏文件，反之 `06`/`20` 产出的收据被 `validate_task.py --tree-receipt --worktree`、`validate_relay.py return-check` 与 `audit_compaction_handoff.py` 全部拒收（`rc=1`），`20` 还把 `.venv/` 计入 `diff_lines` 误触发 `halted_diff_or_locked_surface`。同时 `06` `guard_paths.py` 仅锁 `package-lock.json` 而漏放 `pnpm-lock.yaml`/`uv.lock` 等锁文件，且 `06`/`08`/`20`/`long-tasks` 均漏护 `.kiro` 控制面目录；`21` 未核对 `head_sha == HEAD^{commit}`。
   - **根层修复**：五处内联收据脚本与 `scripts/validate_relay.py` 统一对齐 11 项 `:(glob,exclude)` 规范排除集（`tests/test_validate_relay.py` 同步补回归用例）及根联接点 `rc=2` 闭锁；`21` 与 `09` 增加实时 `HEAD^{commit}` 核验；`06` 补齐多生态锁文件、`..` 联接点祖先检查与 `STOP_SPEC_REVISION`；`06`/`08`/`09`/`20`/`long-tasks` 同步覆盖 `.kiro` 控制面。
3. **Vitest `Test Files` 汇总行双计与零测退出 0 假绿（`docs/06` `stop_verify.py`、`docs/20` `wave_runner.py`）**：
   - **原样失败**：`svelte@10fdca7` 实跑 `utils.test.ts`（`Test Files 1 passed` + `Tests 5 passed`）在 `06` 被双计为 `tests_ran=6`（加 1 条测试后计为 `7`），`floating-ui` `4 + 49` 被双计为 `53`，且 1 文件 1 用例（`1 + 1 = 2`）在 `20` 绕过 `--min-tests 2`；当 Vitest 输出 `No test files found, exiting with code 0` 时，`06` 因未匹配通过数退回 `ran = 1` 放行零测假绿。
   - **根层修复**：计数前剥离 `Test Files`／`Test Suites` 汇总行，`06` 显式阻断 `No test files found`／`collected 0 items`／`Ran 0 tests`／`# tests 0` 零测输出（`rc=2, tests_ran=0`）并原生解析 `check_repo.py` 的 `"checked_files"`。
4. **Svelte／Vue SFC 架构分层漏扫与 Monorepo 评审分流缺口（`docs/24`、`docs/09`）**：
   - **原样失败**：`docs/24` 仅扫 `.py`/`.js`/`.ts`/`.tsx`/`.jsx`，在 `xyflow/examples/svelte/src/routes` 漏扫 **75/83（90.4%）** 个 `.svelte` 组件、在 28 个纯 `.svelte` 路由子目录报 `ZERO_SOURCE_FILES_SCANNED`（`rc=2`），对 `.svelte`/`.vue` `<script>` 直连 `pg`/`drizzle-orm`/`better-sqlite3` 报 `rc=0` 假绿，却对 TypeScript 纯类型 `import type { Pool } from 'pg'` 误报违规；`docs/09` `triage_diff.py` 跑 `--help` 直接传入 `git diff` 崩溃（`rc=2`），缺 Monorepo `--scope`、`--enforce-receipt` 及 `svelte-ignore`/`biome-ignore`/`test.fixme`/`it.todo` 识别。
   - **根层修复**：`docs/24` 增加 `.svelte`/`.vue` 行号对齐 `<script>` 提取、`.mts`/`.cts` 支持、TypeScript `import type`/`export type`/`{ type X }` 豁免与 `--json` 输出；`docs/09` 增加 `-h`/`--help`、可重复 `--scope`（带越界／联接点 `rc=2` 校验）、`--enforce-receipt` 与现代前端抑制信号识别。

## 3. 适用边界与未验证项

- **适用范围**：Python、Node.js、TypeScript、SvelteKit 与 Vue 单仓或 pnpm/npm/uv Monorepo（含关联 `git worktree`）下的本地控制面体检、无头波次收据交接、作用域评审分流与 UI 层静态导入不变量检查。
- **未验证边界**：跨多小时在线 LLM 双臂 token／墙钟净收益、服务端托管 Managed Settings 合并优先级、Go／Rust／Java 专属吞错 AST 识别及外部上游项目真实采纳（**他仓采用 = 0**，独立盲评**未评**）。
