# TypeScript / pnpm v9 Monorepo 供应链门禁、CI 复合 Action 审计与跨子包符号检索十模块四仓实测（2026-12-17）

## 1. 实测背景与读者任务链路

此前本仓离线供应链依赖门禁（[`check_slopsquatting_gate.py`](../../experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py)）、GitHub Actions 无头 Agent 工作流门禁（[`check_ci_agent_workflow.py`](../../experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py)）与代码检索/语义引用探针（[`audit_retrieval_and_shape.py`](../../experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py)）已在单包 Python 与轻量 Node ESM（`.mjs`）仓库完成验证。当读者按 [10 · 安全](../10-security.md)、[09 · 评审与质量](../09-review-and-quality.md)、[18 · 团队采用](../18-team-adoption.md)、[03 · 上下文工程](../03-context-engineering.md)、[16 · 自建 Agent](../16-building-agents.md) 与 [07 · 开发工作流](../07-workflows.md) 在真实 **TypeScript + pnpm v9 Workspace Monorepo** 执行“跨子包符号影响定位 → 隔离工作树切片修改 → 依赖幻觉与 CI 复合 Action 预检 → 树绑定收据与中转清单验收”十模块全链路任务时，暴露出三类真实阻断性缺陷。

本轮在四座外部开源仓库隔离游离工作树（`git worktree add --detach` / 独立克隆副本，零污染原始缓存）完成修复前后同条件配对（`3/32` → `32/32` PASS）与第二独立 Monorepo 端到端复用验证：

| 仓库与固定提交 SHA | 规模与技术栈特征 | 在本轮链路中的角色 |
|---|---|---|
| `xyflow/xyflow@a50bf035631cc993177a5d93745363433bba71ab` | `1,121` 跟踪文件，`pnpm-lock.yaml` `lockfileVersion: '9.0'`，`@xyflow/{system,react,svelte,vue}`，4 份工作流 + 2 份 `.github/actions/*/action.yml` | 主试验 Monorepo（`P01..P10`、`P13..P23` 十模块全链路） |
| `floating-ui/floating-ui@c3042f1f37d96dfadff1d8894daa31e120d89ed4` | `1,705` 跟踪文件，`pnpm-lock.yaml` `lockfileVersion: '9.0'`，`@floating-ui/{core,dom,react,react-dom,utils,vue}`，4 份工作流 + 5 份复合 Action | 第二独立 Monorepo 复用验证（`R01..R08`） |
| `oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js 原生 ESM（`.mjs`）仓库 | 跨生态向后兼容回归对照（`P11`） |
| `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522` | 零运行时依赖 PEP 621 标准库 Python Web 框架 | Python AST 引用与惰性导入兼容对照（`P11`） |

## 2. 暴露的真实根因缺陷与最小修复

### 2.1 `check_slopsquatting_gate.py`：`pnpm-lock.yaml` v9 解析盲区、复合 Action 安装步骤与 JS Diff 重复计数

1. **`pnpm-lock.yaml` v9.0 键格式失配导致全仓误报爆炸**：旧正则仅匹配 2–4 空格缩进且不含版本号后缀的包名键，无法解析 pnpm v9 `packages:` / `snapshots:` 中带内联版本的单引号键（如 `'@changesets/cli@2.27.8':`、`rimraf@6.0.1:`、`npm@10.x:`）以及 `importers:` 下 6 空格缩进的子包依赖（`      '@babel/preset-env':`），同时还会将无前导斜杠的工作区目录路径（如 `  packages/react:`）误归一化为 `"packages"`。在干净基线上，`xyflow` 产生 **`220` 条 `HIGH` 误报**（`219` 条 `UNLOCKED_NEW_DEPENDENCY` + `1` 条复合 Action 安装误报），`floating-ui` 产生 **`550` 条 `HIGH` 误报**（`547` 条 `UNLOCKED_NEW_DEPENDENCY` + `3` 条安装误报）。
   - **修复**：新增 `parse_pnpm_lock_packages()`，分别精确提取 `@scope/pkg`（2–8 空格缩进，兼容 v5/v6 前导 `/` 与 v9 `@version` 后缀）、v5/v6 带前导 `/` 的非作用域包、以及 v9 无前导 `/` 且键名不含 `/` 的非作用域包（同时解析 `@npm:<target>@...` 别名目标，彻底排除 `packages/react:` 等目录路径污染）。
2. **`--lockfile-only` 只写锁文件标志与 `.github/actions/**/action.y*ml` 维护者环境初始化**：`floating-ui/.github/changeset-version.js:9` 使用 `execSync('pnpm install --lockfile-only')`（仅同步锁文件，不下载 tarball 也不执行生命周期钩子），而 `xyflow/.github/actions/ci-setup/action.yml` 与 `floating-ui/.github/actions/setup/action.yml` 将 CI 环境安装集中在本地复合 Action 中。
   - **修复**：将 `--lockfile-only`、`--package-lock-only`、`--immutable` 纳入 `SAFE_INSTALL_FLAGS_RE`；在 `scan_directory` 校准模式下将维护者 CI YAML 识别域从 `.github/workflows/*` 扩展至 `_is_github_ci_yaml()`（含 `.github/actions/**/action.y*ml` 与根 `action.y*ml`，仍严格扫描已知恶意指示器与未固定 `npx -y`；而 `scan_unified_diff` / `--git-range` 审查 AI 新增改动时继续拦截一切未固定自动安装）。
3. **JS/TS Diff 重复扫描与 `--git-range` 缺失**：修复 `scan_unified_diff` 中对 JS/TS 新增行重复调用两次 `scan_auto_install_lines()` 导致的双倍告警缺陷，并新增 `--git-range <BASE..HEAD> --repo <dir>` 原生分支切片审计入口。

### 2.2 `check_ci_agent_workflow.py`：仓根全量 YAML 误扫、复合 Action `runs.steps` 漏审与 `--git-range`

1. **仓根 `--scan` 误把 `pnpm-lock.yaml` 等非 Actions YAML 当工作流审计，且复合 Action 文件名冲突**：旧 `scan_path()` 对任意目录递归扫描全部 `*.yml`/`*.yaml` 并以 `f.name` 记录来源。在 `xyflow` 与 `floating-ui` 仓根执行时均扫描了 `13` 个文件（混入万行 `pnpm-lock.yaml`、`pnpm-workspace.yaml`、`FUNDING.yml`、`dependabot.yml`、`ISSUE_TEMPLATE/*.yml`），且多份 `.github/actions/*/action.yml` 在报告中全部重名为 `"action.yml"`。
2. **复合 Action（`runs: using: 'composite'`）步骤此前完全未解析**：旧 `parse_workflow()` 仅解析顶层 `jobs:`，对复合 Action 的 `runs.steps` 返回空作业列表，导致藏在 `.github/actions/**/action.yml` 内的未固定第三方 Action、`anthropics/claude-code-action@v1` 缺轮次上限、`${{ github.event.issue.title }}` 命令注入与 `NPM_TOKEN` 暴露均被静默漏放。
   - **修复**：当目标为仓库根目录（含 `.git` 或 `.github`）时，`scan_path()` 精确收敛至 `.github/workflows/*.{yml,yaml}`、`.github/actions/**/action.{yml,yaml}` 与根 `action.{yml,yaml}`（全程保留 `.github` / `actions` / `workflows` 越根软链与 Windows NTFS Junction 阻断，并输出相对仓根的 POSIX 路径）；抽取共用 `consume_steps_sequence()` 解析 `runs: using: composite` 步骤，在不误报复合 Action 不支持的顶层 `permissions:` / 作业 `timeout-minutes:` 前提下完整执行步骤级 4 项安全与预算规则；同步支持 `scan_diff_workflows` 复合 Action 路径识别与 `--git-range <BASE..HEAD> --repo <dir>`。

### 2.3 `audit_retrieval_and_shape.py`：TypeScript 类型导出、多行导入、Barrel 重导出链与 Workspace 包名解析

1. **TypeScript 语法与 Monorepo 跨包桶文件（Barrel）断链**：旧 `resolve_esm_symbol_refs()` 仅用单行正则匹配 `export function/const/let/var/class` 与单行相对路径 `import`，在 `xyflow` 上查 `FitViewParamsBase`（`export type`，经 `types/index.ts` `export *` 与 `@xyflow/system` 多行 `import type` 跨包引用）仅命中 `1/6` 处；查 `getBezierPath`（多跳 Barrel 重导出）仅命中 `1/29` 处；在 `floating-ui` 上查 `computePosition` 仅命中 `1/20` 处；直接按子包名 `--module @xyflow/system` 或 `--module @floating-ui/core` 查询更直接返回 `exit 1`（`0` 命中）。
   - **修复**：新增保留换行符的注释剥离器、工作区 `package.json` `"name"` → 源码入口映射、目录 `index.{ts,tsx,...}` 自动探测，以及**向下寻源 + 向上不动点传播**的双向 Barrel 解析器（覆盖 `export [declare] type/interface/enum/abstract class`、`export [type] * from`、`export [type] { a as b } from` 与跨行 `import [type] { type X as Y } from '@scope/pkg'`，精确落点至多行导入中标识符所在行号以对齐 `--compare-rename` 的 `semantic ⊂ textual` 集合关系）。

## 3. 十模块串联修复前后定量对比（`before` vs `after` + 第二仓独立复用）

| 核查阶段与指标 | 修复前 (`before`) | 修复后 (`after`) | 关键根因变化与下游验收表现 |
|---|---|---|---|
| **全链路总通过率（32 项）** | **`3 / 32`** (`49.249s`) | **`32 / 32`** (`74.840s`) | 仅存量单包 `oil-ui`/`bottle`、`PATH_ESCAPE` 与历史 `--replay-oss` 3 项原绿，其余 29 项 Monorepo 链路全部打通 |
| `xyflow@a50bf03` `check_slopsquatting_gate --scan-dir` (`P01`) | `FAIL`（**`220`** 误报） | `PASS`（**`0`** 误报） | 正确加载 `pnpm-lock.yaml` v9 与 `.github/actions/ci-setup/action.yml`，恶意/仿冒负例 `P03` 100% 拦截且消除 JS 双重计数 |
| `xyflow@a50bf03` `check_ci_agent_workflow --scan` & `--git-range` (`P04..P06`) | `13` 文件误扫 / 复合 Action `0` 步解析 / `--git-range` 缺失 | **`6`** 份 Actions 文件（`0` 违规，`ci-setup` `2` 条提示） | 剔除 `pnpm-lock.yaml`/`FUNDING.yml` 等非工作流文件；注入的缺陷复合 Action 4 类风险被 `--git-range` 全数阻断，加固后 `2/2` 通过 |
| `xyflow@a50bf03` TS 符号与跨包 Barrel 检索 (`P07..P10`) | `FitViewParamsBase` `1`（按包名/目录查 `0`）；`getBezierPath` `1` | `FitViewParamsBase` **`6`** 处；`getBezierPath` **`29`** 处（词法 `62`） | 打通 `@xyflow/system` → `@xyflow/react` 跨包与多跳 `export *`；`getBezierPath` 内联 `±2` 行形态估算 `4,249` vs 裸坐标 `5,636` tokens（省 **24.6%**） |
| `xyflow@a50bf03` 十模块隔离切片闭环 (`P13..P23`) | `0 / 11`（上游门禁误报致 `run_isolated_slice.sh` 失败回滚） | **`11 / 11` 全绿** | 真实 Git Bash 执行 `docs/07` `run_isolated_slice.sh` 生成树收据，串联未修改的 `check_repo`、`validate_relay --scope`（含 `packages/vue` 越界写阻断 `P18`）、`validate_task --tree-receipt`、`check_execution_snapshot --verify-sources`、`check_public --diff` 与 `prepare_git_delivery` 全绿 |
| **第二仓独立复用** `floating-ui@c3042f1` 供应链门禁 (`R01..R02`) | `FAIL`（**`550`** 误报） | `PASS`（**`0`** 误报） | 解析 `1,755` 个 pnpm v9 锁文件包（含 `website` 依赖的同名 `npm` 包）、放行 `--lockfile-only` 与复合 setup，拦截 `unused-imports` |
| **第二仓独立复用** `floating-ui@c3042f1` CI 门禁与真缺陷修复 (`R03..R04`) | `13` 文件混扫 + 5 份 `action.yml` 重名零步骤解析 | **`9`** 份 Actions 文件精准定界，检出 `release-popper.yml` `@master` 真缺陷 | 将 `CultureHQ/actions-yarn@master` 钉死 40 位 SHA 后，`9` 份存量文件全扫与 `--git-range` 增量复核双双 `0` 违规 `PASS` |
| **第二仓独立复用** `floating-ui@c3042f1` 跨包 TS 检索与下游收据 (`R05..R08`) | `computePosition` `1` 处；`@floating-ui/core` `Middleware` `0` 处；切片失败 | `computePosition` **`20`** 处；`Middleware` **`38`** 处；九模块复用全绿 | 精准追踪 `packages/core/src/index.ts` 重导出、`../src` 测试导入及 `packages/dom/src/index.ts` `as computePositionCore` 别名调用，并跑通隔离切片收据与执行快照核验 |

## 4. 本仓自测、回归与证据边界

- **本仓确定性自测（`-B` 与 `-B -O` 双模式一致，零 AST `assert`）**：
  - `check_slopsquatting_gate.py --selftest`：**`30 / 30` PASS**，历史 10 仓 `--replay-oss` 保持校准后开源误报率 `0%`、AI 负例召回率 `100%`；
  - `check_ci_agent_workflow.py --selftest`：**`32 / 32` PASS**，历史工作流语料 `--replay-oss` 保持非 Agent 误报率 `0.0%`、攻击负例召回率 `100.0%`；
  - `audit_retrieval_and_shape.py --selftest`：**`31 / 31` PASS**。
- **他仓隔离工作树实做**：如上表所示，在 `xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1`、`oil-oil/oil-ui@6abfc51` 与 `bottlepy/bottle@4bf4816` 隔离副本完成 `3/32` → `32/32` 端到端验证，未向任何上游仓库发起推送或 PR。
- **他仓采用**：**`0`**（无外部上游仓库合并或生产 CI 接入本仓实验脚本）。
- **未验证与适用边界**：
  - `audit_retrieval_and_shape.py` 为零外部依赖纯标准库静态导入/重导出解析器，**不覆盖** `tsconfig.json` 复杂通配 `paths` 虚拟路径映射、CommonJS 动态拼接 `require()`、TypeScript 重载签名类型消歧及 Vue/Svelte 单文件组件 `<script>` 内嵌块解析（此类场景仍须启用真实 `typescript-language-server` / `vtsls` 并保留 `rg` 互补）；
  - `check_slopsquatting_gate.py` 与 `check_ci_agent_workflow.py` 均为离线静态门禁，**未验证** PyPI/npm 在线包龄信誉、Sigstore Provenance 联网验签、GitHub Agentic Workflows 云端 micro-VM 防火墙及在线多模型检索轨迹收益；
  - **独立盲评状态**：本地独立评审后端配额冷却中，本轮标记为 **`UNREVIEWED`（未评）**。
