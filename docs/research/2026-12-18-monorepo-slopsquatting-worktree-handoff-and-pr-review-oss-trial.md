# 跨模块真实开源仓实测：Monorepo 子包供应链依赖门禁、并行 Worktree 写契约、压缩交接包与 PR 评审回执全链路（2026-12-18）

**结论（3 行摘要）**：在 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1` 与 `bottlepy/bottle@4bf4816` 四座开源仓隔离工作树上，沿读者实际路径串联 [10 安全](../10-security.md)（`check_slopsquatting_gate.py`）、[07 工作流](../07-workflows.md) / [08 多 Agent](../08-multi-agent.md)（`check_worktree_contract.py` + `run_isolated_slice.sh`）、[03 上下文](../03-context-engineering.md) / [17 排错](../17-troubleshooting.md)（`audit_compaction_handoff.py`）、[09 评审](../09-review-and-quality.md) / [18 团队治理](../18-team-adoption.md)（`check_pr_review_gate.py`）、`scripts/validate_task.py` 及 **5 个未修改下游验收入口**（`scripts/{check_repo,validate_relay,check_execution_snapshot,check_public,prepare_git_delivery}.py`），原样实现仅通过 **`0/32`**（`primary=0/24`，`reuse=0/8`）；根因修复后同脚本同预算复验达 **`32/32` 全绿**，四款门禁双模式（`python -B` 与 `python -B -O`）无 `assert` 自测合计 **`128/128`（×2 模式 = `256/256`）** 全过。**证据分级**：本仓样板自测与四座外部开源仓隔离重放已通过；**他仓采用 = `0`**，**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 被测十一模块链路与根因修复范围

| 模块角色 | 脚本 / 指南路径 | 本轮是否修改 | 根因修复与实测行为 |
|---|---|---|---|
| 多生态供应链与依赖幻觉门禁 | [`experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py`](../../experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py) | **是**（`32/32` 双模式自测 + 10 仓重放） | `--scan-dir` 接入 `--repo` 上层锁文件与工作区 `package.json` 包名映射（`PATH_ESCAPE` `rc=2`）；支持 DefinitelyTyped `@types/<pkg>` 满足 `import type` 与 `.d.ts` 类型导入（仍阻断 `.js` 运行时值导入）；词法跳过 JS `/.../` 正则字面量、`$lib`/`~/`/`@/` 框架别名、打包器 `__UPPER__` 占位符、编译器 `samples/` 夹具与共置测试桩；补齐 `.svelte`、`.vue` `<script>` 与 `.mts`/`.cts` 依赖扫描 |
| 并行 Worktree 写边界与干跑合并门禁 | [`experiments/worktree-write-contract/check_worktree_contract.py`](../../experiments/worktree-write-contract/check_worktree_contract.py) | **是**（`32/32` 双模式自测） | 区分全局根锁文件/通配热点与 Monorepo 不相交子包清单/桶入口（`packages/<pkg>/{package.json,**/index.ts}`）；兼容 `slice_receipt` 别名、`.claude_review_state.json` 运行态过滤及 `validate_task.py` `:(glob,exclude)` 树哈希；修复分离头指针已提交工作树 `HEAD...HEAD` 零差量盲区（改按 `wt_head_sha` 对账并执行三路 `git merge-tree`）与软链 `--repo` `rc=2` |
| 上下文压缩与磁盘交接包审计门禁 | [`experiments/compaction-handoff-audit/audit_compaction_handoff.py`](../../experiments/compaction-handoff-audit/audit_compaction_handoff.py) | **是**（`32/32` 双模式自测） | 原生解析 `TreeBoundVerificationReceipt`（`checks[]` 零测试/skip 假绿拦截 + `--verify-tree-receipt` 实时工作树 `head_sha`/`tree_sha` 对账）；锚点正则支持 `.mts`/`.cts` 与 SvelteKit/Next.js `(app)/[slug]/+page.svelte` 路由路径；新增可重复 `--scope` 子包切片与 `PATH_ESCAPE` `rc=2` |
| PR 差异覆盖率与评审证据门禁 | [`experiments/pr-review-coverage-gate/check_pr_review_gate.py`](../../experiments/pr-review-coverage-gate/check_pr_review_gate.py) | **是**（`32/32` 双模式自测） | `CODE_EXTENSIONS` 补入 `.svelte`/`.vue`/`.mts`/`.cts` 强制核查调用方影响；过滤 `.claude_review_state.json`/`.svelte-kit` 并对齐 `validate_task.py` `:(glob,exclude)` `tree_sha`；新增 Monorepo `--scope`、`--json` 纯净单文档标准输出及缺失/软链越界 `rc=2` |
| 切片签发与任务回执树哈希对齐 | `docs/07` `run_isolated_slice.sh` + [`scripts/validate_task.py`](../../scripts/validate_task.py) | **是**（`25/25` 单测） | `worktree_tree_sha` 与 `git_worktree_head_and_tree` 同步排除 `:(glob,exclude)**/.claude_review_state.json` 运行态缓存，使 6 款工具对同一分离工作树的 `tree_sha` 1:1 一致 |
| 5 个未修改下游验收入口 | `scripts/{check_repo,validate_relay,check_execution_snapshot,check_public,prepare_git_delivery}.py` | **否**（原样复用） | 接力交接（`freeze-manifest` / `dispatch-check` / `return-check`）、来源快照、公开卫生与交付准备在主测仓 `xyflow`（`packages/system`）与第二次独立复用仓 `floating-ui`（`packages/core`）全链路零修改通过 |

## 2. 修改前失败基线（`0/32`）与修改后复验（`32/32`）关键实证

1. **Monorepo 子包依赖扫描、`@types/` 类型契约与 SFC 漏检闭环（`P01`–`P06`、`R01`）**：
   - 修改前：`svelte@10fdca7` 整仓扫描报 **`15` 条误报**（`pnpm-lock.yaml` 已锁 `@types/estree`，但 `8` 份 `.d.ts` 中 `import type ... from 'estree'` 被判未锁；`_config.js:8` 中 `content.replace(/@import '(.+)';/g, ...)` 因词法器未识别正则字面量被误抽为包名 `'(.+)'`）；子包切片 `--scan-dir packages/... --repo .` 因忽略 `--repo` 在 `svelte`、`xyflow`、`floating-ui` 分别爆发 **`139`、`27`、`21` 条误报**（`lockfiles_loaded=[]`）；且 `.svelte`/`.vue`/`.mts` 中的幻觉导入完全漏检。
   - 修改后：三座 Monorepo 整仓与子包切片均 `0` 误报通过，向 `.svelte`、`.vue`、`.mts` 注入的 `unused-imports`/`react-codeshift`/未锁包在 `--scan-dir` 与 `--git-range` 双路径均 `100%` 阻断（`rc=1`），在 `.js` 中对仅锁了 `@types/estree` 的包做运行时值导入仍被精准拦截（`rc=1`），越根联接点统一返回 `rc=2`。
2. **并行 Worktree 子包热点解耦与分离头指针切片三路合并（`P07`–`P11`、`R02`–`R03`）**：
   - 修改前：`xyflow`（`packages/react` vs `packages/svelte`）与 `floating-ui`（`packages/core` vs `packages/dom`）各自修改本子包 `package.json` 与 `index.ts` 时被误报 `4` 条 `SHARED_HOTSPOT_CONTESTED`；带 `slice_receipt` 与 `.claude_review_state.json` 的分离工作树被误报 `DIRTY_WORKTREE` + `OUT_OF_BOUNDS_WRITE`；分离工作树直接提交冲突改动时因在父仓对 `"HEAD"` 跑 `merge-tree` 漏报 `MERGE_TREE_CONFLICT`。
   - 修改后：不相交子包清单/桶入口静态契约与分离工作树 `TreeBoundVerificationReceipt` 干跑合并全部 `0` 误报通过，而无主根 `package.json`、`packages/*/package.json` 通配扫射、同子包重叠写、签收后篡改以及分离工作树主干冲突提交仍 `100%` 拦截。
3. **压缩交接包 `TreeBoundVerificationReceipt` 直通、SvelteKit 路由锚点与 PR 评审 SFC 覆盖（`P12`–`P24`、`R04`–`R08`）**：
   - 修改前：`audit_compaction_handoff.py` 不识别 `TreeBoundVerificationReceipt` 的 `checks[]` 字段（误报 `PREMATURE_COMMITMENT_UNVERIFIED`），且将 `packages/svelte/src/routes/(app)/[slug]/+page.svelte:L2#load` 截断并漏扫 `.mts`；`check_pr_review_gate.py` 对 `.svelte`/`.vue`/`.mts` 跳过 `CALLER_IMPACT_UNCHECKED`（假绿 `rc=0`），并把 Stop Hook 生成的 `.claude_review_state.json` 误判为漏审未跟踪文件与 `STALE_TREE_RECEIPT`。
   - 修改后：`xyflow`（`packages/system`）与第二次独立复用仓 `floating-ui`（`packages/core`）从 `run_isolated_slice.sh` 产出的同一份 `TreeBoundVerificationReceipt` 同时直通 `audit_compaction_handoff.py --verify-tree-receipt`、`check_worktree_contract.py --verify-worktrees`、`check_pr_review_gate.py --tree-receipt --json`、`scripts/validate_task.py` 与 5 个未修改 `scripts/*.py` 下游校验器，零测试回执、签收后偷改源码、未审新增 `.ts` 文件与 `bottle` `>32 KiB` 未分片大补丁均稳定拦截。

## 3. 适用边界与未验证项

- **离线门禁与工程语义边界**：`check_slopsquatting_gate.py` 为纯离线锁文件/词法核验，**未覆盖**在线 PyPI / npm 注册表实时包龄、维护者信誉与 Sigstore Provenance 联网验签；`check_worktree_contract.py` 与 `check_pr_review_gate.py` 保证写集隔离、无冲突三路合并与评审覆盖回执，跨包 TypeScript 类型签名语义兼容性仍须在合并态运行项目 `tsc` / Vitest 集成验收。
- **外部采用与独立评审状态**：本记录严格区分「本仓 `128/128` 双模式自测」「四座外部开源仓隔离工作树 `0/32 -> 32/32` 实做重放」与「外部项目真实采纳」——当前 **他仓采用 = `0`**，本地独立盲评后端处于配额冷却期，本轮状态记为 **未评（`UNREVIEWED`）**。
