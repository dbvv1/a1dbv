# 并行 worktree 语义整合：pnpm Workspace Monorepo 双仓边界实测

**结论**：单包 TS 的“挂接根 `node_modules` 目录联接”在 pnpm Monorepo（`floating-ui/floating-ui@c3042f1`、`xyflow/xyflow@a50bf03`）上失效——仅联接根 `node_modules` 两仓子包均报 `ERR_MODULE_NOT_FOUND`（`rc=1`）；若直接把含 `workspace:*` 依赖的子包 `packages/core/node_modules` 整目录联接到主仓，Windows 下 pnpm 生成的 NTFS Junction 写死绝对路径，会使 `@floating-ui/utils/package.json` 静默逃逸回主仓旧代码（`naiveLeakedOutsideIntDir: true`）。
**改法**：在 `<int-dir>` 执行 `pnpm install --offline --frozen-lockfile`，或为含 `workspace:*` 的子包新建 `packages/<pkg>/node_modules` 并将 `workspace:*` 项联接到 `<int-dir>/packages/<dep>`，同时以 `fs.realpathSync(fileURLToPath(import.meta.resolve('<workspace-pkg>/package.json')))` 断言真实路径落在 `<int-dir>` 内；仅当子包核对不含指向主仓子包的 `workspace:*` 链接（如 `xyflow/packages/system`）时，才可直接联接子包 `node_modules`，清理前先 `unlink` 再 `git worktree remove --force`。
**验收状态**：本实测属**他仓实做**（2 座外部公开 pnpm Monorepo 本地离线实跑，主仓源码与依赖零污染）；**他仓采用 = 0**；**独立盲评 = 未评**（`UNREVIEWED`）。

---

## 1. 背景与待检验指引

- **目标入口**：`docs/decisions/long-tasks.md#parallel-worktree-semantic-integration`（第 3–4 步）。
- **测试环境**：原生 Windows、Node `v22.23.2`、Git `2.56.0.windows.1`（全离线、纯 CPU、零网络请求）。
- **两座真实外部公开 pnpm Monorepo**：
  1. **跨子包 `workspace:^` 主验证仓**：[`floating-ui/floating-ui@c3042f1`](https://github.com/floating-ui/floating-ui)（`packages/utils` → `packages/core`，`package.json` 声明 `"@floating-ui/utils": "workspace:^"`）。
  2. **非提升子包第二边界仓**：[`xyflow/xyflow@a50bf03`](https://github.com/xyflow/xyflow)（`packages/system`，依赖非提升的 `d3-zoom`/`vitest`，但自身 `packages/system/node_modules` 无指向主仓子包的 `workspace:*` 运行时链接）。

---

## 2. 跨模块零重叠双 worktree 任务与对照结果

| 仓库与拓扑 | 合并前假绿信号 | 旧指引（根联接 / 盲目子包联接） | 新指引（`<int-dir>` 重连 `workspace:*` + `realpathSync` 归属断言） |
|---|---|---|---|
| `floating-ui/floating-ui@c3042f1`<br>（`packages/utils` → `packages/core`） | `agent-a` 在 `packages/utils/src/index.ts` 将 `alignments` 改为 `alignmentValues`；`agent-b` 在 `packages/core/src/align-helper.ts` 引入 `alignments`；`git merge-tree` `rc=0`（124ms） | ① 仅联接根 `node_modules`：解析 `@floating-ui/utils/package.json` 报 `ERR_MODULE_NOT_FOUND`（`rc=1`）；<br>② 盲目整目录联接 `packages/core/node_modules`：解析 `@floating-ui/utils/package.json` **逃逸回主仓旧路径**（`naiveLeakedOutsideIntDir: true`） | ① 为 `<int-dir>/packages/core/node_modules` 将 `@floating-ui/utils` 联接到 `<int-dir>/packages/utils`（并挂 `<int-dir>/config`），`realpathSync` 断言归属 `<int-dir>/packages/utils/package.json`（`rc=0`）；<br>② `tsc -b tsconfig.lib.json` 在 `2.216s` 截获 `TS2724: '"@floating-ui/utils"' has no exported member named 'alignments'`（`rc=2`）；<br>③ 修齐 `align-helper.ts` 后 `tsc -b tsconfig.lib.json` `rc=0`（`817ms`）；解联接后 `git worktree remove --force` 全 `rc=0`，主仓 `packages/utils` 完好 |
| `xyflow/xyflow@a50bf03`<br>（`packages/system`，0 `workspace:*` 运行时链接） | `agent-a` 重命名 `general.ts` 导出 `isMacOs` → `isMacOsPlatform`；`agent-b` 新增 `platform-helper.ts` 引用 `isMacOs`；`git merge-tree` `rc=0`（122ms） | 仅联接根 `node_modules`：解析非提升依赖 `d3-zoom` 报 `ERR_MODULE_NOT_FOUND`（`rc=1`） | ① 核对 `packages/system/node_modules` 无指向主仓子包的 `workspace:*` 链接（`hasWorkspaceLinkToMainPkg: false`）后挂接子包 `node_modules`；<br>② `realpathSync` 断言 `general.ts` 归属 `<int-dir>`（`rc=0`），`vitest run` 在 `742ms` 截获 `TypeError: isMacOs is not a function`（`rc=1`）；<br>③ 修齐 `platform-helper.ts` 后未修改上游 `@xyflow/system` 全量 `6` 个测试文件 **`44/44` 用例全绿**（`rc=0`，`1.283s`）；解联接后清理全 `rc=0` |

---

## 3. 适用边界与未验证范围

- **适用**：
  - 含 `workspace:*` 跨包依赖的 pnpm Monorepo（如 `floating-ui`）：禁止盲目整目录联接子包 `node_modules`，必须重连 `<int-dir>` 内子包或运行离线 `pnpm install --offline --frozen-lockfile`，并以 `realpathSync` 验证跨包导入未逃逸回主仓。
  - 无 `workspace:*` 运行时链接的独立子包（如 `xyflow/packages/system`）：核对后可直接联接子包 `node_modules` 省去重装开销，但仍须在清理 worktree 前先 `unlink`。
- **不适用 / 未验证**：
  - 并行分支修改了 `package.json` 或 `pnpm-lock.yaml`（必须独立安装，不能复用主仓依赖）。
  - 含原生 C++ 插件重建、3+ 分支多路 octopus 合并、并发数据库 schema 迁移，以及 `floating-ui` 在 Node 22 下 `vitest@4.1.9` 的 `#module-evaluator` 子路径导入兼容性（本轮 `floating-ui` 用上游 `tsc -b tsconfig.lib.json` 完成跨包类型验收）。
  - **独立盲评**：当前不可用（标**未评**）；**他仓采用 = 0**。

---

## 4. 证据分类与回写清单

- **他仓实做**：`floating-ui/floating-ui@c3042f1`、`xyflow/xyflow@a50bf03`（原生 Windows 离线实跑，完整 JSON 回执留存于外部状态目录 `r247-trial/r247_pnpm_monorepo_worktree.json`）。
- **样板自测**：本仓 4 项 CPU 门禁（`unittest`、`check_repo.py`、`check_public.py`、`git diff --check`）于本轮统一核验。
- **他仓采用**：`0`。
- **回写入口**：`docs/decisions/long-tasks.md#parallel-worktree-semantic-integration`（第 3 步与实测注记 ④）。
