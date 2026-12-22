# 实测记录：`node --test --test-name-pattern` 0 命中假绿门禁跨仓复验（2026-12-13）

- **结论**：`docs/decisions/instruction-files.md` 原文仅指出 `node --test --test-name-pattern` 0 命中会输出 `# tests 1 / # pass 1` 且未提供可执行门禁；补入内置 `data:` URL 自定义 reporter 门禁后，在 3 份未改上游源码的开源 Node 仓库（12 组对照，Node `v22.23.2`）上，准确拦截/放行率从修改前 **`6/12`** 提升至修改后 **`12/12`**。
- **失败路径与返工**：首次尝试用 `node -e "... require('node:test').run(...) ..."` 包装时，默认进程隔离会把 `-e` 继承到 worker 进程触发递归 `run()` 警告（即使传 `execArgv: []` 仍复现，导致正常用例全挂）；切为 `isolation: 'none'` 则导致 `testNamePatterns` 对 0 命中失效（误跑全部 7 项）；改用 `node --test --test-reporter="data:text/javascript,..."` 后，又发现 CLI 模式下文件壳事件的 `data.name` 为相对路径而 `data.file` 为绝对路径（`name !== file` 失效），最终用 `!(d.nesting===0 && d.line===1 && d.column===1 && d.file?.endsWith(d.name))` 精准剔除文件空壳事件。
- **验收与边界**：3 份对照仓库全程未修改源码（`dirty=0`）；本次为作者侧实跑自测与他仓实做，**未经过独立盲评（未评）**，**他仓采用为 `0`**。

## 1. 被测入口与环境

- **实际读者入口**：`docs/decisions/instruction-files.md`（“试跑指令里的选测命令，同时核测试进程原退出码和实际命中的用例数”小节）
- **运行环境**：Windows 11（`win32`），Node.js `v22.23.2`
- **对照仓库**（均保持 `git status --porcelain` 为空，`dirty=0`）：
  1. `tj/commander.js@967d59d`：`"type": "module"`，原生 `node --test`（含 `describe()+test()` 与顶层 `test()` 两类写法）
  2. `nodeca/js-yaml@0f55ac6`：`"type": "cjs"`，原生 `node --test` 运行 ESM `.test.mjs`（含正常通过用例与未构建 `dist` 时的真实失败用例）
  3. `fastify/fast-uri@e1f3ccc`：使用 `tape` 的非 `node:test` 仓库，用作“错用 `node --test` 运行器”边界对照

## 2. 修改前后 12 组对照结果（`6/12` → `12/12`）

| # | 仓库 | 测试文件 | 过滤模式 | 场景类别 | 预期退出码 | 修改前（裸 `node --test`） | 修改后（`data:` reporter 门禁） | 门禁计数 `{pass, fail}` |
|---|---|---|---|---|---:|---|---|---|
| 1 | `commander@967d59d` | `tests/args.variadic.test.js` | `__NO_SUCH_TEST__` | `describe()+test()` 0 命中 | `5` | `0`（假绿，`# pass 1`） | **`5`（拦截）** | `{pass: 0, fail: 0}` |
| 2 | `commander@967d59d` | `tests/args.variadic.test.js` | `variadic argument` | `describe()+test()` 正常命中 | `0` | `0`（通过） | **`0`（通过）** | `{pass: 7, fail: 0}` |
| 3 | `commander@967d59d` | `tests/command.allowExcessArguments.test.js` | `__NO_SUCH_TEST__` | 顶层 `test()` 0 命中 | `5` | `0`（假绿，`# pass 1`） | **`5`（拦截）** | `{pass: 0, fail: 0}` |
| 4 | `commander@967d59d` | `tests/command.allowExcessArguments.test.js` | `allowExcessArguments` | 顶层 `test()` 正常命中 | `0` | `0`（通过） | **`0`（通过）** | `{pass: 23, fail: 0}` |
| 5 | `commander@967d59d` | `tests/__nonexistent__.test.js` | `.` | 缺失测试文件 | `1` | `1`（报错） | **`1`（报错）** | `null`（文件未找到） |
| 6 | `commander@967d59d` | `tests/args.variadic.test.js` | `extra` | 子集正则命中 | `0` | `0`（通过） | **`0`（通过）** | `{pass: 4, fail: 0}` |
| 7 | `js-yaml@0f55ac6` | `test/core/common/object.test.mjs` | `__NO_SUCH_TEST__` | ESM `.test.mjs` 0 命中 | `5` | `0`（假绿，`# pass 1`） | **`5`（拦截）** | `{pass: 0, fail: 0}` |
| 8 | `js-yaml@0f55ac6` | `test/core/common/object.test.mjs` | `.` | ESM `.test.mjs` 正常命中 | `0` | `0`（通过） | **`0`（通过）** | `{pass: 4, fail: 0}` |
| 9 | `js-yaml@0f55ac6` | `test/core/dist.test.mjs` | `CommonJS` | ESM `.test.mjs` 真实失败 | `1` | `1`（失败） | **`1`（失败）** | `{pass: 0, fail: 3}` |
| 10 | `js-yaml@0f55ac6` | `test/core/dist.test.mjs` | `__NO_SUCH_TEST__` | 失败文件上 0 命中 | `5` | `0`（假绿，`# pass 1`） | **`5`（拦截）** | `{pass: 0, fail: 0}` |
| 11 | `fast-uri@e1f3ccc` | `test/resolve.test.js` | `__NO_SUCH_TEST__` | 非 `node:test`（`tape`）0 命中 | `5` | `0`（假绿，`# pass 1`） | **`5`（拦截）** | `{pass: 0, fail: 0}` |
| 12 | `fast-uri@e1f3ccc` | `test/resolve.test.js` | `resolve` | 非 `node:test`（`tape`）错用运行器 | `5` | `0`（假绿，忽略过滤） | **`5`（拦截）** | `{pass: 0, fail: 0}` |

- **PowerShell 5.1 烟测**（`commander@967d59d`）：用单引号包住 `--test-reporter='...'`（内部单引号转义为 `''`）实跑，`__NO_SUCH_TEST__` 输出 `{"pass":0,"fail":0}` 并以非零退出，`variadic argument` 输出 `{"pass":7,"fail":0}` 并返回 `0`（注：`powershell.exe -Command` 进程外壳默认把非零 `$LASTEXITCODE` 归为 `1`，需透传精确退出码 `5` 时应按同节 PowerShell 5.1 规则显式 `exit $LASTEXITCODE`）。

## 3. 适用边界与未验证范围

- **版本边界**：依赖 `node --test --test-reporter` 对 `data:text/javascript,...` ESM 模块 URL 的支持，实测于 Node `v22.23.2`（需 Node 20+；Node 18 早期版本与 Node 24 尚未实测）。
- **运行器边界**：仅适用于真正调用 `node:test` API 的测试文件；对 `tape`/`mocha`/裸 `node:assert` 脚本使用 `node --test` 会因为只产生文件壳事件而被拦为 `pass: 0`（退出 `5`），这能防止误以为 `--test-name-pattern` 生效，实际执行仍应使用仓库自身的测试运行器。
- **平台边界**：本轮仅在原生 Windows 11 实跑，Linux / macOS Shell 引号转义未在本轮复跑。
