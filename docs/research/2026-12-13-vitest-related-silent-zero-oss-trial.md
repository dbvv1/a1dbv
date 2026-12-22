# 2026-12-13：`vitest related` 在 Monorepo 路径前缀与配置变更下静默退出 `0` 的双开源仓实测

**结论**：`vitest related <file> --run` 在 Vitest `4.1.12` 与 `5.0.5` 上默认开启 `passWithNoTests`——当 monorepo 子包内直接传入 `git diff --name-only` 返回的仓库根相对路径，或传入 `tsconfig.json`（以及 Vitest 4.1.12 下的 `package.json`）时，命令会实跑 **0 项测试却静默退出 `0`**。在 `xyflow/xyflow@a50bf03`（`packages/system`，Vitest `4.1.12`）与 `pillarjs/path-to-regexp@fa86f57`（Vitest `5.0.5`）的 7 组未修改上游测试对照中，改前仅 **2/7** 符合预期，显式加 `--passWithNoTests=false` 并配合子包内 `git diff --name-only --relative` 后 **7/7** 全部符合预期。
**证据归类**：他仓实做（本仓作者在两座本地公开开源仓直跑未修改上游 Vitest 套件）；他仓采用 **0**；独立盲评 **未评**。

## 测试入口与环境

- **实际读者入口**：[`docs/decisions/verification.md`](../decisions/verification.md#test-run-inclusion-evidence)（L46 表格与 L233 `vitest related` 条目）。
- **本地环境**：Windows 原生环境，Node `v22.23.2`，Git `2.56.0.windows.1`。
- **任务 1（pnpm monorepo 子包，Vitest `4.1.12`）**：[`xyflow/xyflow`](https://github.com/xyflow/xyflow) `@a50bf03`，消费子包 `packages/system`（上游原生 `vitest run` 共 5 文件 / 43 项通过）。
- **任务 2（单包 TS 仓，Vitest `5.0.5`）**：[`pillarjs/path-to-regexp`](https://github.com/pillarjs/path-to-regexp) `@fa86f57`（隔离排除上游非套件夹具 `cases.spec.ts` 与长耗时 `redos.spec.ts`，验证 `src/index.spec.ts` 425 项及错前缀／配置文件行为）。

## 失败路径与修改前后对照（7 组实测）

| 场景 | 仓库与 Vitest 版本 | 预期退出码 | 修改前（默认 `vitest related ... --run`） | 修改后（加 `--passWithNoTests=false`） |
|---|---|---|---|---|
| 子包内传根相对路径 `packages/system/src/utils/general.ts` | `xyflow@a50bf03` (`4.1.12`) | `1`（应报错） | 失败：退出 `0`，实跑 `0` 项（4.05 s） | 通过：退出 `1`（`No test files found`，1.54 s） |
| 子包内传 `package.json` | `xyflow@a50bf03` (`4.1.12`) | `1`（无关联测试应报错） | 失败：退出 `0`，实跑 `0` 项（1.50 s） | 通过：退出 `1`（1.47 s） |
| 子包内传 `tsconfig.json` | `xyflow@a50bf03` (`4.1.12`) | `1`（无关联测试应报错） | 失败：退出 `0`，实跑 `0` 项（1.35 s） | 通过：退出 `1`（1.41 s） |
| 子包内传子包相对路径 `src/utils/general.ts` | `xyflow@a50bf03` (`4.1.12`) | `0`（实跑关联测试） | 通过：退出 `0`，33 项通过（2.09 s） | 通过：退出 `0`，33 项通过（2.47 s） |
| 传错前缀路径 `packages/p2r/src/index.ts` | `path-to-regexp@fa86f57` (`5.0.5`) | `1`（应报错） | 失败：退出 `0`，实跑 `0` 项（0.61 s） | 通过：退出 `1`（`No affected test files found`，0.64 s） |
| 传 `tsconfig.json` | `path-to-regexp@fa86f57` (`5.0.5`) | `1`（无关联测试应报错） | 失败：退出 `0`，实跑 `0` 项（0.67 s） | 通过：退出 `1`（0.67 s） |
| 传有效源码 `src/index.ts` | `path-to-regexp@fa86f57` (`5.0.5`) | `0`（实跑关联测试） | 通过：退出 `0`，425 项通过（0.98 s） | 通过：退出 `0`，425 项通过（0.97 s） |

## 额外版本差异与未验证边界

- **Vitest 4 vs 5 对 `package.json` 的差异**：同一实测中，`xyflow` 的 Vitest `4.1.12` 将 `package.json` 判为 0 关联测试（不加 `--passWithNoTests=false` 时静默退出 `0`），而 `path-to-regexp` 的 Vitest `5.0.5` 将 `package.json` 判为影响全量 547 项（耗时 24.99 s）。两版均对 `tsconfig.json` 与错前缀路径默认静默退出 `0`。
- **写回实际读者入口**：已更新 [`docs/decisions/verification.md`](../decisions/verification.md#test-run-inclusion-evidence) 表格 L46 与 `vitest related` 实证条目，要求显式加 `--passWithNoTests=false` 并在 monorepo 子包中使用 `git diff --name-only --relative`。
- **未验证边界**：`--passWithNoTests=false` 只能拦住“0 项执行却退出 0”，不能替代检查“只跑了部分关联文件而漏掉 `?raw`/eager glob 或非静态导入测试”；Jest `--findRelatedTests`、Vitest workspace 多项目根配置与 CI 矩阵合并未在本次覆盖；他仓采用 `0`，独立盲评 `未评`。
