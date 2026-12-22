# 实测：编译型 TS/ESM 仓在 detached worktree 旧／新回归中的 `dist/` 缺失与陈旧产物陷阱（2026-12-13）

**结论**：在未改上游源码的 `eemeli/yaml`（`2a50329` vs `528ef30` `#726` 18 文件跨模块提交）与 `pillarjs/path-to-regexp`（`32292b9` vs `fa86f57`）上按旧版 `planning-and-tests.md` L66 直接拉 detached worktree 复跑真实 `package.json` `exports`（`./dist/index.js`）消费者入口时，4 组均因 gitignored `dist/` 缺失直接触发 `ERR_MODULE_NOT_FOUND`（假复现），另 1 组出现“`vitest` 测 `src/` 返回 `0` 但未重编的旧 `dist/index.js` 仍复现旧行为”的静默错位（修改前 `0/5`）。补齐 worktree 依赖链接、在每棵 worktree 内先执行 `npm run build` 并校验 `realpath` 归属当前 worktree 后，`5/5` 全部还原真实旧红／新绿与原生测试结果（他仓采用：0；独立盲评：未评）。

## 证据分类（严格区分）

- **他仓实做（未改上游源码，使用上游真实历史提交与原生构建／Vitest 套件）**：
  - `eemeli/yaml`：`2a50329`（`#726` 之前）vs `528ef30`（`feat: Include context arg in reviver calls + serialize raw JSON values (#726)`，跨 `src/doc/`、`src/nodes/`、`src/schema/`、`src/stringify/` 共 18 文件；`exports["."]` 指向 `./dist/index.js`，`build` 为 `rolldown -c`，`test` 为 `vitest run`）。
  - `pillarjs/path-to-regexp`：`32292b9`（`9.0.0`）vs `fa86f57`（`9.0.1`；`exports` 指向 `./dist/index.js`，`build` 为 `ts-scripts build`，原生 `src/index.spec.ts` 425 项 Vitest 用例）。
- **样板自测**：无新增合成检查器；所有验证均在临时 detached worktree 中直接运行上游 `npm run build`、`vitest run` 与 Node ESM `import()`，运行结束自动清理并确认两座主仓 `git status --porcelain` 为空。
- **他仓采用**：`0`（本轮未向外部仓库提交改动或 PR）。
- **独立盲评**：`未评`（当前会话无独立外部评审通道）。

## 修改前后对照结果（Before `0/5` → After `5/5`）

环境：Windows 原生环境、Node `v22.23.2`、npm `10.9.8`、Git `2.56.0`。实际读者入口：`docs/decisions/planning-and-tests.md`（“先测试”第 4 步）。

| 用例 | 实测仓库 / 提交（detached worktree） | 预期 | 修改前（未在 worktree 内 `build` 或沿用旧 `dist/`） | 修改后（worktree 备依赖 + `npm run build` + `realpath` 归属校验） | 用时（前 → 后） |
| --- | --- | --- | --- | --- | --- |
| `C1` | `eemeli/yaml@2a50329`（`#726` 前） | 真正加载旧 `dist/index.js` 并因目标行为失败（退 `20`），非缺文件（退 `10`） | 退 **`10`**（FAIL：`ERR_MODULE_NOT_FOUND` 缺 `dist/index.js`） | `build` `0.74s` 退 `0` → 行为失败退 **`20`**（PASS：`seenContext: false`, `rawOut: "n:\n  rawJSON: \"123.45\""`） | `0.05s` → `0.81s` |
| `C2` | `eemeli/yaml@528ef30`（`#726` 后） | `dist/index.js` 通过（退 `0`）且原生 `vitest run tests/rawJSON.ts` 通过 | 退 **`10`**（FAIL：`ERR_MODULE_NOT_FOUND` 缺 `dist/index.js`） | `build` `0.69s` → `dist` 退 **`0`**（`seenContext: true`, `rawOut: "n: 123.45"`）+ `vitest` `4/4` 退 **`0`** | `0.05s` → `2.61s` |
| `C3` | `eemeli/yaml@528ef30`（`src/` 已改但 `dist/` 仍为 `2a50329` 旧产物） | 识别 `src/` 绿而 `dist/` 错位，重编后 `dist/` 转绿 | `vitest` 测 `src/` 退 **`0`**，但 `dist/index.js` 仍退 **`20`**（FAIL：陈旧产物陷阱） | `npm run build` 重编后 `dist/index.js` 退 **`0`**（PASS：`seenContext: true`, `rawOut: "n: 123.45"`） | `2.08s` → `0.76s` |
| `C4` | `pillarjs/path-to-regexp@32292b9`（`9.0.0`） | `dist/index.js` 消费者冒烟 + 原生 `vitest` `425/425` 均退 `0` | 退 **`10`**（FAIL：`ERR_MODULE_NOT_FOUND` 缺 `dist/index.js`） | `build` `0.72s` → `dist` 退 **`0`**（`matched: true, id: "42"`）+ `vitest` `425/425` 退 **`0`** | `0.05s` → `2.19s` |
| `C5` | `pillarjs/path-to-regexp@fa86f57`（`9.0.1`） | `dist/index.js` 消费者冒烟 + 原生 `vitest` `425/425` 均退 `0` | 退 **`10`**（FAIL：`ERR_MODULE_NOT_FOUND` 缺 `dist/index.js`） | `build` `0.67s` → `dist` 退 **`0`**（`matched: true, id: "42"`）+ `vitest` `425/425` 退 **`0`** | `0.05s` → `2.03s` |

## 写回实际入口的改法与适用边界

- **写回入口**：`docs/decisions/planning-and-tests.md`（“先测试”第 4 步）补充编译型 TypeScript／打包仓库的 detached worktree 必经步骤——备妥 worktree 依赖 → 在当前 worktree 执行项目 `build` → 校验导入路径 `realpath` 归属当前 worktree → 同时验 `dist/` 消费者入口与原生测试套件。
- **适用**：`package.json` 的 `main`/`module`/`exports` 指向 gitignored 构建产物（`dist/`、`build/`、`lib/`）的 TypeScript / bundler 仓库（如 `rolldown`、`tsdown`、`tsc`、`ts-scripts`）。
- **不适用／未验证边界**：
  - 纯源码直跑且无构建步骤的 JS/Python 仓库无需额外 `build` 步骤。
  - 若新旧两提交之间 `package-lock.json` / `pnpm-lock.yaml` 依赖版本已变化，直接 junction 共享主仓 `node_modules` 会引入依赖漂移，须在对应 worktree 单独执行离线安装（如 `npm ci --offline` / `pnpm install --offline`）；本轮两仓旧／新提交间依赖锁未破坏性变更，未测试跨 lockfile 大版本差异的冷安装场景。
  - 本轮未获得外部独立盲评，结论仅以本地双仓实测回执为准。
