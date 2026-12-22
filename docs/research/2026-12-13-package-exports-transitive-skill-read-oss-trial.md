# 2026-12-13：已安装包内只读配方解析在 `exports` 受限与 pnpm Monorepo 的外部开源仓对照

**结论**：`docs/decisions/skills-and-plugins.md` 原先给出的 `require.resolve('<pkg>/package.json')` 模式在现代 ESM 包的 `"exports"` 未导出 `./package.json` 时会抛 `ERR_PACKAGE_PATH_NOT_EXPORTED`，把已安装包误报为缺依赖（退出 `2`/`3`）；在 `xyflow/xyflow@a50bf03`（pnpm 严格隔离 monorepo）与 `eemeli/yaml@528ef30`（npm 单包仓）加 TanStack pnpm 回归集的 12 组真实对照中，旧指引仅通过 **5/12**，改用 `resolvePkgJson`（快路径 `realpathSync` → 主入口上溯 → 按消费包作用域遍历 `req.resolve.paths`）后 **12/12** 全部通过。
**证据归类**：他仓实做（本仓作者在本地公开开源仓副本复跑，2 座开源仓 + 1 组既有 pnpm 回归）；他仓采用 **0**；独立盲评 **未评**。

## 测试入口与环境

- **实际读者入口**：[`docs/decisions/skills-and-plugins.md`](../decisions/skills-and-plugins.md#领域配方先读安装包不为一项知识装整套流程)（L89–145，只读解析直接依赖与传递依赖 `package.json` 及包内 Skill）。
- **本地环境**：Windows 原生环境，Node `v22.23.2`，`pnpm 11.21.0` / `pnpm 12.21.0`（workspace），`npm 10.9.8`。
- **任务 1（pnpm 严格隔离 monorepo）**：[`xyflow/xyflow`](https://github.com/xyflow/xyflow) `@a50bf03`，消费子包 `packages/system`（`@xyflow/system@1.0.2`）。
- **任务 2（npm 单包仓边界验证）**：[`eemeli/yaml`](https://github.com/eemeli/yaml) `@528ef30`。
- **回归核对**：既有 `@tanstack/react-router@1.171.0` → `@tanstack/router-core@1.172.0` pnpm 严格隔离安装（核对 `skills/router-core/search-params/SKILL.md`，9,210 B）。

## 失败路径与修改前后对照（12 组实测）

| 场景 | 仓库 | 直接依赖 → 传递依赖 | 预期退出码 | 修改前（旧指引） | 修改后（`resolvePkgJson`） |
|---|---|---|---|---|---|
| 双向隐藏 `./package.json` | `xyflow/xyflow@a50bf03` | `d3-zoom` → `d3-dispatch` | `0` | 失败：`2`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`3.0.0` → `3.0.1`） |
| 传递依赖隐藏 `./package.json` | `xyflow/xyflow@a50bf03` | `tsdown` → `defu` | `0` | 失败：`3`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`0.23.7` → `6.1.7`） |
| 传递依赖无根入口 `.` 但导出 `./package.json` | `xyflow/xyflow@a50bf03` | `tsdown` → `empathic` | `0` | 通过：`0`（`0.23.7` → `2.1.0`） | 通过：`0`（`0.23.7` → `2.1.0`） |
| 传递依赖隐藏 `./package.json` | `xyflow/xyflow@a50bf03` | `vitest` → `es-module-lexer` | `0` | 失败：`3`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`4.1.12` → `2.1.0`） |
| 仅导出子路径（无 `.` 且无 `./package.json`） | `xyflow/xyflow@a50bf03` | `@xyflow/eslint` → `@eslint/compat` | `0` | 失败：`2`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`0.0.1` → `2.1.0`） |
| Monorepo 根目录误执行（反例） | `xyflow/xyflow@a50bf03` | `d3-zoom` → `d3-dispatch`（root cwd） | `2` | 通过：`2`（`MODULE_NOT_FOUND`） | 通过：`2`（`MODULE_NOT_FOUND`） |
| 真正缺失直接依赖（反例） | `xyflow/xyflow@a50bf03` | `@nonexistent/ghost-pkg` → `d3-dispatch` | `2` | 通过：`2`（`MODULE_NOT_FOUND`） | 通过：`2`（`MODULE_NOT_FOUND`） |
| 直接依赖存在但传递依赖缺失（反例） | `xyflow/xyflow@a50bf03` | `d3-zoom` → `@nonexistent/ghost-trans` | `3` | 失败：`2`（直接依赖已装却先报 `ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`3`（`MODULE_NOT_FOUND`） |
| npm 仓直接依赖隐藏 `./package.json` | `eemeli/yaml@528ef30` | `fast-check` → `pure-rand` | `0` | 失败：`2`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`2.25.0` → `5.0.5`） |
| npm 仓传递依赖隐藏 `./package.json` | `eemeli/yaml@528ef30` | `eslint` → `@eslint/config-array` | `0` | 失败：`3`（`ERR_PACKAGE_PATH_NOT_EXPORTED`） | 通过：`0`（`10.10.0` → `0.23.5`） |
| npm 仓真正缺失直接依赖（反例） | `eemeli/yaml@528ef30` | `@nonexistent/ghost-pkg` → `pure-rand` | `2` | 通过：`2`（`MODULE_NOT_FOUND`） | 通过：`2`（`MODULE_NOT_FOUND`） |
| 原 TanStack pnpm 严格隔离回归 | `tanstack` pnpm 安装 | `@tanstack/react-router` → `@tanstack/router-core` | `0` | 通过：`0`（`1.171.0` → `1.172.0`） | 通过：`0`（`1.171.0` → `1.172.0`，`SKILL.md` 9,210 B） |

## `pnpm list` Monorepo 实测补充

在 `xyflow/xyflow@a50bf03` 实测 4 条 `pnpm list` 命令（耗时均 606–657 ms）：

1. 根目录 `pnpm list --depth Infinity d3-zoom d3-dispatch`：输出全仓 13 个 workspace 项目中的匹配项（含 `@xyflow/system` 的 `d3-zoom@3.0.0` 与 `d3-dispatch@3.0.1`），容易让读者误以为直接在根目录执行 Node 读取脚本即可，实际根目录执行会退出 `2`（`MODULE_NOT_FOUND`）。
2. 根目录 `pnpm --filter @xyflow/system list --depth Infinity d3-zoom d3-dispatch`：输出收窄至单个消费子包（7 packages）。
3. 子包目录 `pnpm list d3-zoom d3-dispatch`（默认 depth 0）：仅显示直接依赖 `d3-zoom@3.0.0`，隐藏传递依赖 `d3-dispatch@3.0.1`。
4. 子包目录 `pnpm list --depth Infinity d3-zoom d3-dispatch`：同时列出直接依赖与传递依赖。

## 写回改动与未验证边界

- **写回实际读者入口**：已更新 [`docs/decisions/skills-and-plugins.md`](../decisions/skills-and-plugins.md#领域配方先读安装包不为一项知识装整套流程)，补齐 `resolvePkgJson`（保留 `pnpm` 严格依赖作用域与 `realpathSync`，不吞 `MODULE_NOT_FOUND`）、monorepo 子包目录要求与 `--filter` 提示。
- **未验证边界**：
  - Yarn PnP（`.zip` 虚拟文件系统，无物理 `node_modules` 目录）未测，`resolve.paths` 物理路径扫描不适用 PnP。
  - 仅核实只读解析与文件读取，未测不同 AI 编码客户端在会话内自动加载或遵循该配方正文的效果。
  - 无外部团队采用反馈（他仓采用 `0`），未执行独立盲评（`未评`）。
