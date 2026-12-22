# 跨模块真实开源仓实测：TypeScript/ESM 遗留爆炸半径与表征门禁、JS/TS 词法断言与变异测试门禁及浅克隆交付遥测防假绿（2026-12-18）

**结论（3 行摘要）**：在 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1` 与 `bottlepy/bottle@4bf4816` 四座开源仓隔离工作树上，沿读者实际路径串联 [15 任务打法 §4.2](../15-task-playbooks.md#42-遗留代码库brownfieldai-改写爆炸半径分级与表征测试前置门禁)、[09 代码评审与质量](../09-review-and-quality.md#ai-生成测试的覆盖率幻觉断言强度审计与增量变异测试门禁)、[18 团队落地 §6.1](../18-team-adoption.md#61-效能可靠性悖论与反虚荣交付遥测) 与 **7 个未修改下游验收入口**（`docs/07` `run_isolated_slice.sh`、`scripts/{check_repo,validate_relay,validate_task,check_execution_snapshot,check_public,prepare_git_delivery}.py`），原样实现仅通过 **`3/32`**（暴露出 JS/TS 模块 `SyntaxError`、`floating-ui` `67` 份测试文件误报 `445` 条 `NO_ASSERTIONS`、目录级 `audit-tests` 拒跑及 CI `fetch-depth: 1` 浅克隆 `0` 提交静默 `PASS` 假绿）；升级后同脚本同预算复验达 **`32/32` 全绿**，三门禁 `95/95` 双模式（`python -B` 与 `python -B -O`）自测通过。**证据分级**：本仓自测与四座外部开源仓隔离重放已通过；**他仓采用 = `0`**，**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 被测十模块链路与改动范围

| 模块角色 | 脚本 / 指南路径 | 本轮是否修改 | 根因修复与实测行为 |
|---|---|---|---|
| Brownfield 爆炸半径与表征门禁 | [`experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py`](../../experiments/brownfield-characterization-gate/check_brownfield_characterization_gate.py) | **是**（`32/32` 双模式自测） | 新增 JS/TS/ESM 静态扇入分析（剥离 JSDoc/字符串、忽略 `import type`、解析 `package.json` `@scope/pkg` 与多跳 `index.ts` 桶重导出、隔离跨目录同名 `utils.js`）及 Node `v22+`（含 `--experimental-strip-types`）子进程 Golden-Master `characterize`（捕获返回值、`-0`/`NaN`、异常与入参原地变异） |
| AI 测试坏味与变异门禁 | [`experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py`](../../experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py) | **是**（`32/32` 双模式自测） | 词法状态机保留引号内 `https://` 与正则、括号平衡解析嵌套/跨行 `expect(fn()).to*()` 与 `.runIf().each()`、同文件辅助断言委托、裸回调 spy 与依赖 stub 分离、目录级 `audit-tests`（`0` 文件与联接点逃逸 `fail-closed`）、`audit-git` 范围扫描及 Node/TS 隔离沙箱 `mutate-files` 变异引擎 |
| 只读 Git 交付遥测审计 | [`experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py`](../../experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py) | **是**（`31/31` 双模式自测） | 新增 `--enforce-gate`（拦截浅克隆 `SHALLOW_HISTORY_INSUFFICIENT` 与空窗口 `NO_COMMITS_ANALYZED` 的 `0` 提交假绿）、Monorepo 可重复 `--scope` 子包切片、`--json-out` 及 `--repo`/`--scope` 联接点逃逸阻断（`rc=2`） |
| 7 个未修改下游验收入口 | `docs/07` `run_isolated_slice.sh` + `scripts/{check_repo,validate_relay,validate_task,check_execution_snapshot,check_public,prepare_git_delivery}.py` | **否**（原样复用） | Git Bash 隔离工作树切片产出 `TreeBoundVerificationReceipt`，经 `--scope` 交接Manifest冻结、越界写篡改阻断、树收据核验、快照源校验、公开脱敏与对象投递全链路零回归通过 |

## 2. 修改前失败基线（`3/32`）与修改后复验（`32/32`）关键实证

1. **JS/TS 存量爆炸半径与表征回归（`P01`–`P08`、`R01`–`R02`）**：
   - 修改前：`blast-radius` 与 `characterize` 硬编码 `ast.parse` / Python `exec`，对 `svelte@10fdca7` `packages/svelte/src/utils.js`、`xyflow@a50bf03` `packages/system/src/utils/edges/general.ts` 与 `floating-ui@c3042f1` `packages/utils/src/index.ts` 全部报 `SyntaxError`（`rc=1`）。
   - 修改后：`svelte` 根级 `utils.js` 精确识别 **`33` 个运行期调用方**（与仓内其余 10 个子目录同名 `utils.js` 严格隔离，判 `HUMAN_GATE`），`is_capture_event` 表征对比精准放行等价 `Set` 重构（`rc=0`）并阻断漏掉 `gotpointercapture`/`lostpointercapture` 历史特例的 AI 改写（`rc=2`）；`floating-ui` `packages/utils/src/index.ts` 解析出 **`34` 个跨包 `@floating-ui/utils` 运行期调用方**（自动剔除 `import type` 与 `@floating-ui/utils/dom` 子路径），原生 TS `characterize` 拦下 `clamp(50, 25, 10)` 反转上下界历史契约漂移（`rc=2`）；`xyflow` `getEdgeCenter` 原生 TS 表征同时拦下返回值舍入与入参对象原地篡改（`input_mutation`）。
2. **JS/TS 测试坏味误报清零与真实 Node/TS 变异杀伤率（`P09`–`P17`、`R03`–`R04`）**：
   - 修改前：旧单行正则 `expect\s*\([^)]*\)` 遇嵌套括号 `expect(fn(x)).toEqual(...)` 或跨行快照断言全部失明，且 `re.sub(r"//.*$", "")` 截断 `'http://localhost:1234/...'` 标题/URL 破坏花括号深度，导致 `xyflow` `packages/system/src` `5/5` 文件误报 `15` 条 `NO_ASSERTIONS`、`svelte` `packages/svelte/src` 误报 `12` 条、`signals/test.ts` 与 `compiler-errors/test.ts` 误报 `5` 条、`floating-ui` `67` 份测试文件误报 **`445` 条 `NO_ASSERTIONS`**；且目录级 `audit-tests` 直接报 `Test file not found`（`rc=2`），`mutate-files` 遇 `.mjs`/`.ts` 抛未捕获 Python `SyntaxError` 堆栈。
   - 修改后：`xyflow`（`5` 文件 `34` 用例）、`svelte/src`（`12` 文件 `113` 用例）、`svelte` `signals/test.ts`（`54` 用例）与 `compiler-errors/test.ts`、以及 `floating-ui` `core`/`utils`/`dom`（`44` 文件）误报**全部清零（`0` smells）**；`floating-ui` 全仓 `67` 份文件（`563` 用例）从 `445` 条降至 **`9` 条 100% 真实无断言历史烟雾/TODO 用例**（含 `useFocus.test.tsx:150` 空 `// TODO` 用例与 `vue/test/index.test.ts` 4 条 `"does not throw"` 烟雾测试），`audit-git` 在 PR 增量范围同时检出 `NO_ASSERTIONS`、`TAUTOLOGICAL_ASSERT`、`ASSERTION_LAUNDERING`、`WEAK_ASSERTION`、`OVER_MOCKING` 五类 AI 空心单测坏味；真实 `svelte` `utils.js` 与 `floating-ui` `utils/src/index.ts` 的 `mutate-files` 均阻断 `typeof` 空壳套件（`BLOCK_COVERAGE_ILLUSION`）并放行 `>= 80%` 杀伤率行为套件（`PASS`）。
3. **CI 浅克隆 `0` 提交假绿阻断与 Monorepo `--scope` 切片遥测（`P18`–`P24`、`R05`–`R08`）**：
   - 修改前：`svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1` 在 `depth=1` 浅克隆下排除嫁接根提交后剩 `0` 条可分析提交，却静默返回 `status="PASS"`（`rc=0`），且 `--repo` 未拦截 NTFS 目录联接点（`rc=0`）。
   - 修改后：`--enforce-gate` 对浅克隆 `0` 提交报 `SHALLOW_HISTORY_INSUFFICIENT`（`rc=1`）、对非浅克隆空区间报 `NO_COMMITS_ANALYZED`（`rc=1`）、对联接点与 `--scope ../outside` 报 `PATH_ESCAPE`（`rc=2`）；`--scope packages/system` 与 `--scope packages/utils` 精准隔离单包干净交付切片并与 7 个未修改下游门禁在 `xyflow` 与 `floating-ui` 双仓独立复验全绿。

## 3. 适用边界与未验证项

- **静态扇入与表征边界**：JS/TS 静态爆炸半径覆盖相对路径、`index.*` 多跳桶重导出与仓内 `package.json` `"name"` 工作区包，**未覆盖**复杂 `tsconfig.json` 正则路径别名、运行期字符串拼接动态 `import(expr)` 或跨仓 npm 远程消费者；`characterize` 与 JS/TS `mutate-files` 依赖本机 Node.js `v22.6+`（原生 TS 类型剥离 `--experimental-strip-types`），适用于纯逻辑/状态模块，涉及 DOM/浏览器布局或重型打包插件的测试仍用项目原生 Vitest / Playwright / Stryker。
- **外部采用与独立评审状态**：本记录区分「本仓 `95/95` 双模式自测」「四座外部开源仓隔离工作树重放 `3/32 -> 32/32`」与「外部项目真实采纳」——目前 **他仓采用 = `0`**，本地独立评审后端处于配额冷却期，本轮状态记为 **未评（`UNREVIEWED`）**。
