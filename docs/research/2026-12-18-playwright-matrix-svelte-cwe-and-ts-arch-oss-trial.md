# Playwright 矩阵条件跳过、TypeScript 跨包架构适应度与 Svelte/Vue SFC 安全门禁四仓十模块实测（2026-12-18）

## 1. 实测目标与样本固定版本

前端多框架（React / Svelte / Vue）TypeScript Monorepo 在按本库浏览器验收（[23](../23-browser-verification.md#6-自修复测试的边界)）、架构腐蚀与克隆门禁（[09 §3.7](../09-review-and-quality.md#ai-编程架构腐蚀与克隆膨胀层级白名单tarjan-环检测与归一化-ast-克隆门禁)）及 Diff 级 CWE 安全门禁（[09 §3.4](../09-review-and-quality.md#语法与单测通过不等于安全可合入diff-级-cwe-拦截门禁)、[10 §3.9](../10-security.md)）落地无人值守切片时，旧离线门禁暴露出四处真实失真：

1. **Playwright 跨框架／跨浏览器矩阵条件守卫被误判为 Healer 假绿（`12/26` 规格误拦）**：`check_browser_verify_gate.py` 原 `--audit-spec` 仅收单文件（传入目录即报 `INPUT_FILE_NOT_FOUND`）且缺 `--git-range`；对 `xyflow` 的 `26` 份 `tests/playwright/e2e/*.spec.ts`，正则无差别把 `test.skip(FRAMEWORK === 'svelte', 'reason')`、`test.skip(browserName !== 'chromium', 'CDP touch input...')`（`18` 处）与参数化循环内 `test.fail(query === '?effect=layout', 'regression: ...')`（`1` 处）当成无条件跳过全部 `BLOCK`，而未与 `floating-ui` 中真正禁用整段用例的 `test.skip('title', fn)` 区分。
2. **纯 TypeScript 仓库 `scan-repo` 退化为 `files=0` 空扫假绿，且 Windows `core.autocrlf` 下 `scan-diff --head WORKTREE` 把未改动文件全量误计为 `touched`**：`check_arch_drift_and_clones.py` 原仅扫描 `.py`，在 `xyflow` 与 `floating-ui` 上返回 `files_scanned=0, passed=True`（违反零文件必败原则）；扩展 TS/TSX 后还发现两处真实坑——① `packages/system/src/utils/graph.ts` 的 JSDoc 注释示例含 `*import { getOutgoers } from '@xyflow/react'`，未剥离注释前会误报底层依赖上层；② Windows 下 `git archive` 导出 CRLF 而 `Path.read_text()` 归一化为 LF，导致 `scan-diff --head WORKTREE` 将 `380/380` 文件全标为已触碰，且 React Hook（如 `floating-ui` `useListNavigation.ts`）内 `useCallback`/`useEffectEvent` 包装回调若不独立拆作用域会把外层 `CC` 虚高叠到 `145`。
3. **多参数结构化日志误报 `CWE-117`，且 `.svelte` / `.vue` 单文件组件（SFC）完全漏扫**：`check_ai_cwe_diff_gate.py` 在 `xyflow/packages/vue/src/composables/useDebug.ts:39` 把 `console.log(\`[Vue Flow] ${name}\`, payload)` 的第二结构化参数 `payload` 与首参数 `${name}` 混拼误报 `CWE-117`；同时完全跳过 `xyflow` 的 `141` 份 `.svelte` 与 `118` 份 `.vue`（及 `floating-ui` 的 `.vue`），漏检 `examples/svelte/src/routes/tests/generic/[topic]/[example]/Flow.svelte:24` 的动态未转义 `{@html \`<style>${flowConfig.css}</style>\`}`（嵌套 `${...}` 模板字面量 `CWE-80`）。

本轮固定四座外部真实开源仓库提交并在临时隔离 `git worktree` 中完成改前冻结（`before`）与改后复验（`after`），串联 **3 个升级门禁 + 7 个零修改下游验收模块**（[07](../07-workflows.md) `run_isolated_slice.sh`、`scripts/check_repo.py`、`scripts/validate_relay.py`、`scripts/validate_task.py`、`scripts/check_execution_snapshot.py`、`scripts/check_public.py`、`scripts/prepare_git_delivery.py`）：

| 外部开源仓库 | 固定 Commit SHA | 真实工程形态与检验重点 |
|---|---|---|
| [`xyflow/xyflow`](https://github.com/xyflow/xyflow) | `a50bf035631cc993177a5d93745363433bba71ab` | pnpm Monorepo（`@xyflow/{system,react,svelte,vue}`，`369` 份非测试 TS/TSX、`141` 份 `.svelte`、`118` 份 `.vue`、`26` 份 Playwright `*.spec.ts`） |
| [`floating-ui/floating-ui`](https://github.com/floating-ui/floating-ui) | `c3042f1f37d96dfadff1d8894daa31e120d89ed4` | 第二独立复用验证：8 子包 `@floating-ui/*`（`143` 份非测试 TS/TSX、`651` 个函数/Hook 回调、`1` 份 `App.vue`、`27` 份 Playwright 功能测试 `*.test.ts`） |
| [`oil-oil/oil-ui`](https://github.com/oil-oil/oil-ui) | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | JS + Python 混合仓（`motion_check.mjs` 真实 `document.write`/`eval` 检出保持 + `curate_media.py` 媒体 MD5 `0` 误报回退验证） |
| [`bottlepy/bottle`](https://github.com/bottlepy/bottle) | `4bf4816ab20852a333c72a535b8b8579b4043522` | 纯 Python 历史债务仓（`30` 份 `.py`，`scan-diff` 遗留 `CC` 棘轮向后兼容验证） |

## 2. 根因修复机制

1. **[`check_browser_verify_gate.py`](../../experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py)**（`30/30` `-B` 与 `-B -O` 双模式自测，`0` `assert`）：
   - **区分矩阵条件守卫与假绿跳过**：新增括号与引号感知的参数切分器，仅当第 1 参数为引用运行态标识符（如 `FRAMEWORK === 'svelte'`、`browserName !== 'chromium'` 或夹具回调 `({ browserName }) => browserName === 'webkit'`）、非字面量重言式（`true`、`1 === 1`、`() => true`、`x === x`）且第 2 参数为说明字符串而非测试回调时，将规格内 `test.skip`/`test.fail` 记为 `WARN`（`conditional_matrix_guards` 计数）；无参 `test.skip()`、字符串/模板标题 `test.skip('title', fn)`、`test.fixme`/`test.todo`/`{ skip: true }`，以及 Healer 修补 diff 中新增的任意 `test.fail(...)` 仍严格 `BLOCK`。
   - **目录级 `--audit-spec` 与 `--git-range`**：支持递归扫描测试目录（`0` 规格文件默认 `NO_SPEC_FILES_FOUND` 失败关闭，越根软链／Windows NTFS Junction 报 `SYMLINK_OR_JUNCTION_ESCAPE`），并支持 `--git-range <BASE..HEAD> --repo <dir>` 直接审计提交区间。
2. **[`check_arch_drift_and_clones.py`](../../experiments/ai-arch-drift-and-clone-gate/check_arch_drift_and_clones.py)**（`31/31` 双模式自测，`demo-synthetic` 全绿）：
   - **零文件失败关闭与跨端行尾归一化**：`scan-repo` 在 `files_scanned == 0` 时默认报 `NO_SOURCE_FILES_SCANNED` 退出 `2`（仅显式 `--allow-empty` 放行空目录）；`scan-diff` 对 `git archive` 与 `WORKTREE` 统一做 CRLF→LF 归一化，根治 Windows `core.autocrlf` 下未改动文件全量误判 `touched` 的缺陷。
   - **TypeScript / Workspace 子包层级 DAG、Hook 回调拆解与归一化克隆哈希**：自动读取工作区 `package.json` `"name"` 映射（最长前缀 + `/` 边界匹配，防 `@floating-ui/react-dom` 误撞 `@floating-ui/react`），先剥离 `//`/`/* */` JSDoc 注释并忽略擦除型 `import type` / `export type` / `{ type X }`，再用 Tarjan SCC 与层级白名单校验运行态依赖；函数提取器覆盖 `function`、箭头函数、`useCallback`/`useMemo`/`useEffectEvent` 包装箭头函数及对象/类方法，对参数（剥离 TS `: Type` 注解）与局部变量做 `V0..Vn` 归一化结构哈希。
3. **[`check_ai_cwe_diff_gate.py`](../../experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py)**（`32/32` 双模式自测，`replay-oss` 20 份开源语料 `0` 阻塞误报、`12/12` 多行召回保持）：
   - **多参数结构化日志 `CWE-117` 校准**：在 `calibrated` 模式下按顶层逗号切分日志调用参数，仅当污点出现在被插值的 `${...}` 或 `+` 字符串拼接参数（或污点中转变量）且未清洗换行时才报 `CWE-117`，消除 `console.log(\`[Vue Flow] ${name}\`, payload)` 结构化对象参数误报。
   - **`.svelte` / `.vue` 单文件组件（SFC）模板与脚本双栈扫描 + `scan-git`**：先剥离 HTML 注释并保持行号对齐，平衡大括号解析 Svelte `{@html ...}`（支持 `{@html \`<style>${flowConfig.css}</style>\`}` 嵌套 `${...}`）与 Vue `v-html="..."`（放行纯静态字面量及 `DOMPurify.sanitize`/`sanitizeHtml`，动态未清洗报 `HIGH` `CWE-80` `SFC_UNESCAPED_HTML_DIRECTIVE`），再将 `<script>` / `<script setup lang="ts">` 按原文件行号投影进 `scan_jsts_source`，并新增 `scan-git <BASE..HEAD> --repo-root <dir>`。

## 3. 修改前后量化对照（`3/32` → `32/32` 全通过）

| 检验维度与检查项 | 修改前（`before`） | 修改后（`after`） | 结果变化 |
|---|---|---|---|
| `xyflow` Playwright 目录审计（`P01`–`P03`） | 目录报 `INPUT_FILE_NOT_FOUND`；逐文件扫误拦 `12/26` 规格；无 `--git-range` | 一次扫 `26` 份规格：`19` 处条件矩阵守卫归 `WARN`、`0` `BLOCK`；`--git-range` 拦下 4 类伪装 `skip`/`xfail`；空目录与越根联接均 `BLOCK` | `0/3` → `3/3` |
| `xyflow` + `bottle` 架构与克隆门禁（`P04`–`P07`） | 空目录与纯 TS 仓均 `files=0` 假绿（`rc=0`）；TS 4 类腐蚀 `0` 检出 | 0 文件目录失败关闭（`rc=2`）；扫 `xyflow/packages` `369` 份 TS/TSX（`0` 跨层违规，检出 `4` 组真实内部环）；`scan-diff` 拦齐 4 类 TS 腐蚀且兼容 `bottle` `30` 文件棘轮 | `1/4` → `4/4` |
| `xyflow` + `oil-ui` CWE 与 SFC 扫描（`P08`–`P12`） | `packages/` 漏扫 `.svelte`/`.vue`（仅 `380` 文件）且 `useDebug.ts:39` 误报 `CWE-117`；`examples/svelte` 漏检 `Flow.svelte:24` `{@html}` | `packages/` 扫 `433+` 文件（含 `53` 份 `.svelte`）`0 HIGH / 0 MEDIUM`；精准捕获 `Flow.svelte:24` 动态 `{@html}` `CWE-80` 与 `.vue` 行号对齐漏洞；`scan-git` 与 `oil-ui`/`replay-oss` 全绿 | `1/5` → `5/5` |
| `xyflow` 十模块端到端读者链路（`P13`–`P24`） | `run_isolated_slice.sh` 在 `[1/3] baseline` 即因目录 `--audit-spec` 失败中断（仅 `P24` 自测过） | `run_isolated_slice.sh` + 3 门禁（`27` 规格、`380` TS 文件 `touched=1`、`434+` 文件 CWE `0` 命中）+ 6 个未改 `scripts/*.py` 下游验收 + `93/93` 双模式自测全通过 | `1/12` → `12/12` |
| 第二独立仓 `floating-ui` 十模块复用（`R01`–`R08`） | 目录审计报错；架构门禁 `files=0`；CWE 漏扫 `App.vue`；回调谓词 `test.skip(({ browserName }) => ...)` 被拒 | `27` 份功能规格精准仅拦 `2` 份真禁用用例（`inline.test.ts:47`、`top-layer.test.ts:64,96`）；8 子包 `143` 份 TS/TSX（`651` 函数，峰值 `CC=41`）`0` 违规 `0` 环；`281` 文件（含 `App.vue`）CWE `0` 误报；切片与下游 7 模块全绿 | `0/8` → `8/8` |

## 4. 证据分层与适用边界

- **他仓隔离工作树实做**：在 `xyflow@a50bf03`、`floating-ui@c3042f1`、`oil-ui@6abfc51` 与 `bottle@4bf4816` 的临时 `git worktree`／本地隔离克隆上实跑 10 模块串联（`3/32` → `32/32` PASS），未修改上游远端，亦未向任何外部项目提交自动化 PR。
- **本仓确定性自测**：三份离线门禁共 **93 项无 `assert` 自测**（`30 + 31 + 32`）在 `python -B` 与 `python -B -O` 下 100% 通过，`replay-oss` 与 `demo-synthetic` 回放全绿。
- **他仓采用**：`0`（尚未被外部开源仓库纳入其生产 CI 门禁）。
- **未验证范围与适用边界**：① `check_browser_verify_gate.py` 静态区分条件矩阵守卫与假绿跳过，不替代真实 Chromium/WebKit/Firefox 渲染与水合交互执行；② `check_arch_drift_and_clone-gate` 的 JS/TS 解析面向标准 ESM `import`/`export`、`require` 与工作区 `package.json` 映射，未覆盖 `tsconfig.json` 复杂正则路径别名（如多级自定义 `@alias/*` 重写）或动态 `import(expr)`；③ `check_ai_cwe_diff_gate.py` 为单文件轻量 AST／结构化规则扫描，跨文件数据流污点传播（如父组件传入 props 经多层 store 流入 `{@html}`）仍须在 CI 叠加 Semgrep Taint Mode 或 CodeQL；④ **独立盲评：未评**（本地独立盲评后端处于配额冷却窗口，待恢复后补跑盲审）。
