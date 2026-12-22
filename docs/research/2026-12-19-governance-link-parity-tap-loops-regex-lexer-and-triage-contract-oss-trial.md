# 控制面软链体检对齐、最小循环 TAP 计量、正则词法防吞注释与评审收据契约闭锁五仓实测（2026-12-19）

**结论先行**：
1. 在五座真实开源仓库（`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51`、`xyflow/xyflow@1bc405c`、`sveltejs/svelte@10fdca7` 及独立第二复用仓 `floating-ui/floating-ui@c3042f1`）的隔离临时 `git worktree` 上，按「原样指南（`before`）vs 改后指南（`after`）」串联未参与修改的下游消费入口（`scripts/validate_task.py`、`scripts/validate_relay.py`、`scripts/check_execution_snapshot.py`、`docs/21-agent-patterns.md` 与 `docs/decisions/long-tasks.md`），跨模块读者任务从 **`0/32`（主集 `0/24` + 第二仓独立复用 `0/8`）** 提升至 **`32/32`**。
2. 四组跨模块断层均在同一架构层闭合：三端上下文／排障／团队治理控制面软链与 NTFS Junction 漏检（`docs/03`、`docs/17`、`docs/18`）、自建最小 Agent 循环标准 TAP `ok N`／`# SKIP`／`# TODO` 漏计与跨源 `302` 头部残留（`docs/16`、`docs/01-agents/open-source-agents.md`）、UI 架构分层扫描器正则字面量 `/\/*/g` 误吞后续非法导入及 5 分钟就绪度体检 `GEMINI.md`／软链缺口（`docs/24`）、以及评审分流器未跟踪控制面 Junction 漏报与 `--task-id`／`--spec-revision`／`--max-steps` 交接闭锁缺口（`docs/09`、`docs/08`）。
3. **证据边界**：本记录属于本仓离线单测（15 套共 371 项）+ 五座真实外部开源仓隔离临时 worktree 实测；**他仓在自身 CI／生产流中采用本仓脚本的样本数 = `0`**，独立盲评因外部评审通道配额冷却标**「未评」**。

## 1. 跨模块根因矩阵与修复位置（C1–C4）

| 簇 | 涉及指南入口 | 串联的未修改下游消费者 | 原样指南真实失败现象（`before`） | 架构层收敛方案（`after`） |
|---|---|---|---|---|
| `C1` | `docs/03-context-engineering.md`<br>`docs/17-troubleshooting.md`<br>`docs/18-team-adoption.md` | 与 `docs/06`／`docs/20` 10 引擎 `control_plane_digest` 敏感面同构 | `03` 仅扫 `.claude`／`.codex`／`.agents`，放行 `.hooks`／`.github`／`.cursor`／`.gemini`／`.kiro`／`.vscode/mcp.json`／`.mcp.json`／`.cursorrules` 软链与 NTFS Junction；`17` 未拦 `.hooks`／`.cursor`／`.vscode/mcp.json`／`.github/workflows` 软链且根 `GEMINI.md` >32 KiB 重复告警 2 次；`18` 未覆盖工作树 `AGENTS.md`／`AGENTS.override.md`／`.hooks`／`.github/copilot-instructions.md` 软链与伪装为指令文件名的目录 Junction | 三端统一覆盖 7 类控制面点目录（`.claude`、`.codex`、`.gemini`、`.kiro`、`.agents`、`.cursor`、`.hooks`）、`.github/{workflows,copilot-instructions.md}`、`.vscode/mcp.json`、`.mcp.json`、`.cursorrules` 及 5 类指令文件名软链／目录 Junction，并去重 `17` 根 `GEMINI.md` 预算告警 |
| `C2` | `docs/16-building-agents.md`<br>`docs/01-agents/open-source-agents.md` | `scripts/validate_task.py`<br>`scripts/validate_relay.py`<br>`scripts/check_execution_snapshot.py`<br>`docs/21-agent-patterns.md`<br>`docs/decisions/long-tasks.md` | `_parse_verifier_counts` 仅识别 `node --test` 的 `# pass N`／`# skip N` 汇总行，对标准 TAP（`1..N` + `ok 1 - ...` + `# SKIP`／`# TODO`）恒算 `ran=0` 导致循环耗尽退出，无法产出供 `validate_task`／`validate_relay`／`check_execution_snapshot` 验签的收据；`16` 跨源 `302` 重定向未剥离 `Proxy-Authorization` 与 `X-Api-Key` | 在不重复计入 `# pass N`／`# skip N` 的前提下解析行首 `ok N`、行内 `# SKIP`／`# TODO` 与 `not ok N`，默认阻断含跳过项的假绿；`_SafeMcpRedirectHandler` 跨源跳转同步剥离 `headers` 与 `unredirected_hdrs` 中的 `proxy-authorization` 与 `x-api-key` |
| `C3` | `docs/24-community-workflows.md` | Monorepo 子包 UI 分层门禁与 5 分钟只读就绪度体检 | `_scrub_js_comments` 未识别单行正则字面量 `/\/*/g` 与模板字面量 `${...}` 嵌套大括号，把 `/\/*/` 内的 `/*` 误判为未闭合块注释并抹空后续 `pg`／`better-sqlite3`／`@libsql/client`／`drizzle-orm` 非法导入，且漏拦 Node.js 22+ `getBuiltinModule("sqlite" \| "node:sqlite")`；5 分钟 Bash 体检未统计层级 `GEMINI_INSTRUCTION_BYTES` 且未对软链／NTFS Junction 控制面失败关闭 | 增加单行 JS 正则字面量扫描（含 `[...]` 字符类与转义斜杠处理，排除 `<`/`>` 避免 JSX 闭合标签误判）与模板 `${...}` 栈，补充 `"sqlite"` 与 `(?:process.)?getBuiltinModule(...)` 拦截；5 分钟体检增加链式软链／NTFS Junction `exit 2` 阻断与 `GEMINI_INSTRUCTION_BYTES` 累计 |
| `C4` | `docs/09-review-and-quality.md`<br>`docs/08-multi-agent.md` | `docs/06` `stop_verify.py`<br>`docs/21` `verify_receipt.py`<br>`docs/decisions/long-tasks.md` | `09` `analyze_diff --worktree` 在 `os.walk` 剪枝阶段直接丢弃未跟踪 `.claude`／`.github` 目录 Junction，导致 `review_tier` 误判为 `STANDARD_RECEIPT_REVIEW`；`09` 缺少 `--task-id`／`--spec-revision`／`--max-steps` 收据契约校验且 `08` 标准四步交接未传递上述三项约束，跨任务冒用收据或超步数收据在评审分流阶段漏放行 | `09` 在 `os.walk` 剪枝前识别控制面目录软链／NTFS Junction 并升为 `HIGH_HUMAN_SCRUTINY`，新增 `--task-id`、`--spec-revision` 与 `--max-steps`（非法参数 `exit 2`，契约失配在 `--enforce-receipt` 下 `exit 1`）；`08` 标准四步交接透传 `TASK_ID`／`SPEC_REV`／`STEPS_USED`／`MAX_STEPS` |

## 2. 五座真实开源仓隔离 Worktree 对照明细（`0/32 -> 32/32`）

所有测试均在目标开源仓真实 Git 历史的隔离 `git worktree add --detach` 临时副本上执行，测试结束后自动 `git worktree remove --force` 清理，零污染源仓。

| 用例 | 目标开源仓与路径 | 检验链路（含未修改下游入口） | `before` | `after` |
|---|---|---|---|---|
| `P01` | `bottlepy/bottle@4bf4816`（仓根） | `.hooks` 目录 Junction 与 `.github/copilot-instructions.md` 软链跨 `03`/`17`/`18` 联合阻断 + 清理后复验 | FAIL（`[0,0,0,1,0,0]`） | PASS（`6/6` 阻断，清理后 `rc=0`） |
| `P02` | `bottlepy/bottle@4bf4816`（仓根） | `.vscode/mcp.json`、`.cursor/rules/pwn.mdc` 与仓根 `AGENTS.md` 软链跨 `03`/`17`/`18` 阻断 | FAIL（`[0,0,0,0,0]`） | PASS（`5/5` `rc=1`） |
| `P03` | `bottlepy/bottle@4bf4816`（仓根） | `16` `run_agent_loop` 标准 TAP `# SKIP` 阻断 + 全绿收据直连未修改 `validate_task.py` 与 `check_execution_snapshot.py` | FAIL（`exhausted`） | PASS（`satisfied`, `vt=0`, `snap=0`） |
| `P04` | `bottlepy/bottle@4bf4816`（仓根） | `open-source-agents` 标准 TAP 循环收据直连未修改 `21` 与 `long-tasks.md` + `16` 跨源 `302` 剥离 `Proxy-Authorization`/`X-Api-Key` | FAIL（漏计 + 泄露 2 头） | PASS（`submitted`, `v21=0`, `lt=0`, `leaked=[]`） |
| `P05` | `bottlepy/bottle@4bf4816`（仓根） | `24` 5 分钟就绪度体检累计 `GEMINI.md` + `.gemini/GEMINI.md`（`12,000 B` 覆盖仓根既有 `AGENTS.md`）并阻断 `AGENTS.md` 软链（`rc=2`） | FAIL（`has_gem=False, sym=0`） | PASS（`GEMINI=12000`, `TOTAL=12000`, `sym=2`） |
| `P06` | `bottlepy/bottle@4bf4816`（仓根） | 未修改 `06` `stop_verify.py` 产出收据 -> `09` `--task-id`／`--spec-revision`／`--max-steps` 失配阻断与匹配放行 | FAIL（全部 `rc=2`） | PASS（3 项失配 `rc=1`，匹配 `rc=0`） |
| `P07` | `oil-oil/oil-ui@6abfc51`（仓根） | `.cursorrules` 软链与 `.github/workflows` 目录 Junction 跨 `03`/`17`/`18` 阻断 | FAIL（`[1,0,0,0,0,0]`） | PASS（`6/6` `rc=1`） |
| `P08` | `oil-oil/oil-ui@6abfc51`（`src/`） | `17` 根 `GEMINI.md` >32 KiB 告警去重（`1` 条而非 `2` 条）+ `src/GEMINI.md` 软链阻断 | FAIL（`warns=2`） | PASS（`warns=1, sub_link=1`） |
| `P09` | `oil-oil/oil-ui@6abfc51`（仓根） | `16` 与 `open-source-agents` 标准 TAP 行内 `# TODO` 精准记 `(1, 1, False)`、纯 `ok 1..3` 记 `(3, 0, False)` | FAIL（`(0, 0, True)`） | PASS |
| `P10` | `oil-oil/oil-ui@6abfc51`（`src/`） | `24` `check_arch_invariants` 防 `/\/*/g` 与模板 `${"/*...*/"}` 吞注释，检出 `better-sqlite3` 与 `process.getBuiltinModule("node:sqlite")` 且放行 `import type` | FAIL（全被吞或漏检） | PASS（干净 `0` 误报，注入 `2` 处行号精准 `:3:`/`:4:`） |
| `P11` | `oil-oil/oil-ui@6abfc51`（仓根） | `09` `triage_diff --worktree` 检出未跟踪 `.claude` 与 `.github` 目录 Junction 并升为 `HIGH_HUMAN_SCRUTINY` | FAIL（漏检 `.claude`/`.github`） | PASS |
| `P12` | `oil-oil/oil-ui@6abfc51`（仓根） | `08` 标准四步交接（`06 -> 21 -> 09`）透传 `TASK_ID`/`SPEC_REV`/`STEPS_USED`/`MAX_STEPS`，合规放行且超步数阻断 | FAIL（`flags=False`） | PASS（`ok=0, over!=0`） |
| `P13` | `xyflow/xyflow@1bc405c`（`packages/system`） | Monorepo 子包 `.vscode/mcp.json` 软链与 `.hooks` 目录 Junction 跨 `03`/`17`/`18` 阻断 | FAIL（`[0,0,1,0,0,0]`） | PASS（`6/6` `rc=1`） |
| `P14` | `xyflow/xyflow@1bc405c`（`packages/system`） | 子包 `AGENTS.md`、`.github/copilot-instructions.md` 与 `GEMINI.md` 软链跨 `18` 与 `17` 阻断 | FAIL（`[0,0,0,1]`） | PASS（`4/4` `rc=1`） |
| `P15` | `xyflow/xyflow@1bc405c`（`packages/system`） | 子包 `16` TAP 循环修改 `src/index.ts` -> 直连未修改 `validate_relay.py` 与 `check_execution_snapshot.py` | FAIL（`exhausted`） | PASS（`satisfied`, `rel=0`, `snap=0`） |
| `P16` | `xyflow/xyflow@1bc405c`（`packages/system/src`） | `24` 扫描真实 45 份 TS 源码 `0` 误报，并检出 `/\/\*[\s\S]*?\*\//g` 后的 `pg` 与裸 `getBuiltinModule("sqlite")` | FAIL（漏检 `sqlite`） | PASS（`45` 文件 `0` 误报，注入 `2/2` 命中） |
| `P17` | `xyflow/xyflow@1bc405c`（`packages/system`） | `24` 5 分钟体检跨仓根 `GEMINI.md`（100 B）+ 子包 `.gemini/GEMINI.md`（55 B）累计 `155 B`，并阻断子包 `CLAUDE.local.md` 软链 | FAIL（`gem155=False, sym=0`） | PASS（`155 B`, `sym=2`） |
| `P18` | `xyflow/xyflow@1bc405c`（`packages/system`） | `09` 检出子包未跟踪 `packages/system/.claude` Junction、`--max-steps 0` 报 `rc=2`、缺 `steps_used` 报 `rc=1`、合规收据 `rc=0` | FAIL（`hr=[], bad_arg=2`） | PASS |
| `P19` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | 子包 `.cursor/rules/evil.mdc` 软链与 `.github` Junction 跨 `03`/`17`/`18` 阻断，且 `18 --exclude` 子包相对排除正常放行 | FAIL（`[0,0,0]`） | PASS（`[1,1,1]`, `ex=0`） |
| `P20` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | 子包 `.gemini/GEMINI.md` 与 `AGENTS.override.md` 软链跨 `03`/`17`/`18` 全阻断 | FAIL（`18` 放行 `AGENTS.override.md`） | PASS（`6/6` `rc=1`） |
| `P21` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | 子包 `open-source-agents` 标准 TAP 循环 -> 直连未修改 `21` `sliding_window_precheck.py` 与 `validate_task.py` | FAIL（`step_cap_with_patch`） | PASS（`submitted`, `rep=0`, `vt=0`） |
| `P22` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | `.svelte` SFC 含 `const globRe = /\/*/g;` 后接 `@libsql/client` 导入，`24` 精准定位原始 SFC 第 `:4:` 行 | FAIL（`errs=[]`） | PASS（`:4:` 精准命中） |
| `P23` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | `24` 5 分钟体检阻断子包 `.gemini` NTFS 目录 Junction（`rc=2`），移除后精准统计 `GEMINI_INSTRUCTION_BYTES=90` | FAIL（`junc=0`） | PASS（`junc=2, ok=0`） |
| `P24` | `sveltejs/svelte@10fdca7`（`packages/svelte`） | 五步全链路（`16` TAP -> `09` 任务／版本／步数闭锁 -> 未修改 `21` -> `long-tasks` -> `check_execution_snapshot.py`） | FAIL（`exhausted`） | PASS（错 `task_id` `rc=1`，全链路 `0`） |
| `R01` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：子包 `.vscode/mcp.json` 软链与 `.hooks` Junction 跨 `03`/`17`/`18` 阻断 | FAIL（`[0,0,1,0,0,0]`） | PASS（`6/6` `rc=1`） |
| `R02` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：根 `GEMINI.md` 告警去重（`1` 条）+ 子包 `AGENTS.md`/`GEMINI.md`/`copilot-instructions.md` 软链阻断 | FAIL（`n_gem=2` 且漏拦） | PASS |
| `R03` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：`16` TAP 循环直连未修改 `validate_relay.py` + 跨源 `302` 剥离 `X-Api-Key`/`Proxy-Authorization` | FAIL（`exhausted` + 泄露） | PASS |
| `R04` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：`open-source-agents` TAP `# SKIP` 阻断与全绿收据直连未修改 `validate_task.py` | FAIL（`step_cap_with_patch`） | PASS |
| `R05` | `floating-ui/floating-ui@c3042f1`（`packages/core/src`） | **第二仓独立复用**：`24` 扫描真实 15 份 TS 源码 `0` 误报，检出 `/\/*/` 后的 `drizzle-orm` 与 `process.getBuiltinModule("node:sqlite")` | FAIL（`inj=0`） | PASS（`15` 文件 `0` 误报，注入 `2/2`） |
| `R06` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：`24` 5 分钟体检跨根+子包累计 `GEMINI_INSTRUCTION_BYTES=110` 并阻断 `AGENTS.override.md` 软链 | FAIL（`sym=0`） | PASS（`110 B`, `sym=2`） |
| `R07` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：`09` `triage_diff --worktree` 检出子包未跟踪 `.claude` 与 `.github` 目录 Junction | FAIL（`STANDARD_RECEIPT_REVIEW`） | PASS（`HIGH_HUMAN_SCRUTINY`） |
| `R08` | `floating-ui/floating-ui@c3042f1`（`packages/core`） | **第二仓独立复用**：`08` 契约标志核验 + `06 -> 09 -> 21 -> long-tasks` 四模块任务 ID／规格版本／步数预算闭锁 | FAIL（`flags=False`） | PASS |

## 3. 适用决策门槛与未验证边界

- **谁应采用**：
  - 使用多端宿主（Claude Code、Codex CLI、Gemini CLI、Cursor、GitHub Copilot、VS Code MCP）共享同一代码库或 Monorepo 子包的团队，在 CI／预提交中运行 `docs/03`、`docs/17`、`docs/18` 或 `docs/24` 5 分钟就绪度体检，可防止软链或 Windows NTFS Junction 挂载外部指令／Hook 目录绕过审计；
  - 使用 `node --test`、Bats、Prove 或自定义 TAP 测试运行器的项目接入 `docs/16` 或 `docs/01-agents/open-source-agents.md` 最小循环时，无需额外包装 pytest／Jest 输出转换器即可生成下游 `validate_task.py`／`validate_relay.py` 可验签的树绑定收据；
  - 在多 Agent Worktree 交接（`docs/08 -> docs/06 -> docs/21 -> docs/09`）中显式传入 `--task-id`、`--spec-revision` 与 `--max-steps`，可防止子任务串号复用旧收据或超预算结果静默降入低审层。
- **何时不适用与未验证边界**：
  - `docs/24` 的 `_scrub_js_comments` 采用零外部依赖单行正则启发式词法扫描，适用于常规 JS／TS／SFC 模块级 `import`/`export`/`require`/`getBuiltinModule` 边界门禁；若项目存在复杂的宏展开、`eval` 动态拼接模块名或 `tsconfig.json` 多重路径别名重映射，仍应交由 TypeScript Compiler API、`eslint-plugin-boundaries` 或 `dependency-cruiser` 深度解析。
  - **证据三态区分**：本仓 23 份内联 Python 脚本（`-B` 与 `-B -O` 双模式、`0` AST `assert`）、16 份仓库 `.sh` 脚本 `bash -n`、15 套离线单测与 3 套离线实验回归、以及上述 5 座真实开源仓 `32/32` 对照均**已通过**；Windows 宿主缺少原生 `jq` 时的 `jq` 分支及未纳入快环的实验长测标**「未运行」**；**他仓真实生产采用 = `0`**，独立盲评因评审后端配额冷却标**「未评」**。
