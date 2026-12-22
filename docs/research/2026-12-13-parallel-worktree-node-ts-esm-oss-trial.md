# 并行 worktree 语义整合：Node ESM 与 TypeScript（`src/` → `dist/`）双仓边界实测

**结论**：`docs/decisions/long-tasks.md` 旧版第 3 步统一写 `require.resolve('./<entry>')` 在现代 Node ESM（`"type": "module"`）与 TypeScript（`src/` → `dist/`）仓库的隔离整合 worktree 中全部失效——在 `pillarjs/path-to-regexp@fa86f57` 与 `ai/nanoid@ca08cb0` 上均报 `ReferenceError: require is not defined`（`rc=1`），且 `path-to-regexp` 额外触发 gitignored `dist/` 缺失（`MODULE_NOT_FOUND`）与 ESM 忽略 `NODE_PATH`（`ERR_MODULE_NOT_FOUND`）。
**改法**：TS／外部运行器仓在 `<int-dir>` 挂接指向主仓 `node_modules` 的目录联接（Windows `junction` / POSIX `symlink`），先跑 `tsc --noEmit` 与构建（`tsc -p tsconfig.build.json`），再以 `node --input-type=module` 校验 `fileURLToPath(import.meta.resolve('./<entry>'))` 落在 `<int-dir>` 内并运行测试，清理前先解联接再 `git worktree remove --force`；零构建纯 ESM 仓（如 `ai/nanoid`）无需挂 `node_modules`，直接 `import.meta.resolve`＋原生 `node --test` 即可。
**验收状态**：本实测属**他仓实做**（2 座外部公开仓本地离线复跑，未修改主仓 `node_modules`）；**他仓采用 = 0**；**独立盲评 = 未评**（`UNREVIEWED`）。

---

## 1. 背景与待检验指引

- **目标入口**：`docs/decisions/long-tasks.md#parallel-worktree-semantic-integration`（第 3–4 步）。
- **测试环境**：原生 Windows、Node `v22.23.2`、Git `2.56.0.windows.1`（全离线、纯 CPU、零网络请求）。
- **两座真实外部公开仓**：
  1. **主验证仓（TypeScript ESM + gitignored `dist/` + `vitest`）**：[`pillarjs/path-to-regexp@fa86f57`](https://github.com/pillarjs/path-to-regexp)（`"type": "module"`, `"exports": "./dist/index.js"`, `typescript@7.0.2`, `vitest@5.0.5`）。
  2. **第二边界仓（纯 Node ESM + 多入口 `exports` + 零构建 + 原生 `node --test`）**：[`ai/nanoid@ca08cb0`](https://github.com/ai/nanoid)（`"type": "module"`, `"exports": { ".": "./index.js", "./non-secure": "./non-secure/index.js" }`）。

---

## 2. 跨模块零重叠双 worktree 任务与对照结果

两仓均构造**写域零重叠**的两个并行分支（`agent-a` 重命名导出函数并更新其自身调用/单测；`agent-b` 在新文件中引用旧导出名并通过自身单测），先确认合并前三条信号全绿：

| 仓库与制式 | 合并前假绿信号 | 旧指引（`require.resolve` / `NODE_PATH`） | 新指引（目录联接 / `import.meta.resolve` / 轻量分流） |
|---|---|---|---|
| `pillarjs/path-to-regexp@fa86f57`<br>（TS ESM + `dist/` + `vitest`） | `wtA` `tsc --noEmit` `rc=0` + 单测 `rc=0`（774ms）；`wtB` `tsc --noEmit` `rc=0` + 单测 `rc=0`（515ms）；`git merge-tree` `rc=0`（114ms） | ① CJS `require.resolve('./dist/index.js')` `rc=1`（`Cannot find module './dist/index.js'`）；<br>② ESM `require.resolve` `rc=1`（`ReferenceError: require is not defined`）；<br>③ `NODE_PATH=<main>/node_modules` 下 `import 'vitest'` `rc=1`（`ERR_MODULE_NOT_FOUND`）；无 `node_modules` 跑 `vitest` `rc=1` | ① 目录联接 `node_modules` 后 `tsc --noEmit` `226ms` 截获 `TS2305: Module '"./index.js"' has no exported member 'stringify'`，`vitest` `595ms` 同步截获 `rc=1`；<br>② 修齐 `src/route-helper.ts` 后 `tsc -p tsconfig.build.json` `rc=0`（116ms）、`tsc --noEmit` `rc=0`（204ms）、`import.meta.resolve('./dist/index.js')` 归属 `<int-dir>/dist/index.js` `rc=0`、`vitest run` 跑过 `548/548` 用例（22.75s，另有 1 个非单测文件加载告警）；<br>③ 先 `unlink` 联接再 `git worktree remove --force` 全 `rc=0`，主仓 `node_modules` 完好 |
| `ai/nanoid@ca08cb0`<br>（纯 Node ESM + 原生 `node --test`） | `wtA` `node --test` `rc=0`（129ms）；`wtB` `node --test` `rc=0`（126ms）；`git merge-tree` `rc=0`（100ms） | ESM `require.resolve('./index.js')` `rc=1`（`ReferenceError: require is not defined in ES module scope`） | ① **无需挂接 `node_modules`、无需构建**：`import.meta.resolve('./index.js')` 归属 `<int-dir>/index.js` `rc=0`；<br>② 原生 `node --test` `116ms` 截获 `SyntaxError: The requested module './index.js' does not provide an export named 'random'`；<br>③ 修齐 `token-helper.js` 后 4 个测试文件（含未修改上游 `non-secure.test.js`/`pool.test.js`）`16/16` 全绿（`rc=0`，334ms）；清理全 `rc=0` |

---

## 3. 适用边界与未验证范围

- **适用**：
  - 单包 TypeScript ESM（`src/` → gitignored `dist/`，测试依赖 `vitest`/`tsc` 等 `node_modules` 工具）：用目录联接复用主仓 `node_modules` + 先 `tsc` 构建再 `import.meta.resolve` 验归属 + 清理前先解联接。
  - 零构建、采用 Node 内置 `node --test` 的纯 ESM 包（如 `ai/nanoid`）：走轻量分支，省去目录联接与构建步骤。
- **不适用 / 未验证**：
  - `package.json` 或 lockfile 在并行分支发生变更的场景（此时不能共享主仓旧 `node_modules`，必须在 `<int-dir>` 独立执行离线/隔离安装）。
  - `pnpm` 严格隔离 monorepo（多子包 `workspace:*` 符号链接跨仓解析）、含原生 C++ 插件重建、3+ 分支多路 octopus 合并与并发数据库 schema 迁移。
  - **独立盲评**：当前不可用（标**未评**）；**他仓采用 = 0**。

---

## 4. 证据分类与回写清单

- **他仓实做**：`pillarjs/path-to-regexp@fa86f57`、`ai/nanoid@ca08cb0`（原生 Windows 离线实跑，完整 JSON 回执留存于外部状态目录 `r246-trial/r246_node_ts_esm_worktree.json`）。
- **样板自测**：本仓 4 项 CPU 门禁（`check_repo.py`、`check_public.py`、`unittest` 等）待本轮统一跑通核验。
- **他仓采用**：`0`。
- **回写入口**：`docs/decisions/long-tasks.md#parallel-worktree-semantic-integration`（第 3–4 步与实测注记）。
