# 跨模块补丁旧/新回归验证：Node.js ESM 与 Python `src/` 两座异构公开仓前后对照（2026-12-13）

**结论**：照搬修改前 `docs/decisions/verification.md` 的单文件 `git show` 与 `{0, 126, 127, 49}` 退出码守卫去验跨模块改动，在两座异构公开仓（`tj/commander.js` Node ESM 与 `hukkin/tomli` Python `src/` 布局）上 **0/4 有效**（单文件拷贝与缺 `-t .` 的 `unittest discover` 触发 `ERR_MODULE_NOT_FOUND`／`ImportError` 退出 `1`，被旧守卫误判为“旧版复现成功”；直接开 detached worktree 但继承主树 `PYTHONPATH` 时，旧树静默导入新版并退出 `0` 形成假通过）。改为“detached worktree 完整树 + 导入来源归属校验 + 排除加载错且命中目标断言 + 目标仓未修改原生全量测试”四步后，两座异构公开仓 **10/10 全部通过**（`commander.js` 原生 `node --test` 1,419 项 0 失败，`tomli` 原生 `python -m unittest` 19 项 0 失败）。

**证据分层与限制**：本记录属于**外部公开仓实做**（两座浅克隆上游仓库的真实跨模块双文件改动 + 目标仓未修改原生全量测试套件验收）；**他仓采用 = 0**；独立盲评 = **未评（UNREVIEWED）**；未覆盖需 `npm ci`／原生扩展编译的多包 monorepo 依赖树隔离。

## 1. 实际读者入口与实验条件

- **读者入口**：[验收决策页 · 已有补丁旧/新复跑](../decisions/verification.md#已有补丁同一条回归要真正跑到旧新两份实现) 与 [测试与规格决策页 · 先测试](../decisions/planning-and-tests.md#先测试正确行为已知才把它锁成断言)。
- **测试环境**：原生 Windows，Node `v22.23.2`、Python `3.13.5`、`git version 2.56.0.windows.1`。
- **两座异构目标公开仓（浅克隆 `--depth 1`，各做真实跨 2 模块改动并用目标仓未修改原生测试验收）**：
  - **任务一（主验证 · Node.js ESM）**：[`tj/commander.js`](https://github.com/tj/commander.js) @ `1000d9999b5390900577a46f7fd51e9f8a1ec9b5` — 跨 `lib/option.js`（`Option.env()` 规范化空白）与 `lib/help.js`（`Help.optionDescription()` 过滤空白 env 显示）双模块改动，新增 `tests/option.env.whitespace.test.js`（仅用既有公开 API），以原生 `node --test` 全量验收。
  - **任务二（异构边界 · Python `src/` 布局）**：[`hukkin/tomli`](https://github.com/hukkin/tomli) @ `43a86ade8b795c6ef9b4ec53372a607cd1ed426f` — 跨 `src/tomli/_re.py`（定义 `BOM_ERR_MSG`）与 `src/tomli/_parser.py`（`loads()` 显式抛出带 BOM 诊断的 `TOMLDecodeError`）双模块改动，新增 `tests/test_bom_diagnostic.py`（仅用既有公开 API），以原生 `python -m unittest` 全量验收。

## 2. 修改前后对照结果（Before `0/4` vs After `10/10`）

### 修改前（按旧 `verification.md` 路径，总耗时 `1.743 s`，**0/4 有效**）

| # | 目标公开仓 | 执行路径 | 实测退出码 / 耗时 | 真实失败与误导机制 |
|---|---|---|---|---|
| B1 | `tj/commander.js` | 按旧指引单文件 `git show` 拷 `lib/option.js` + 新测试 | `rc=1` / `140.44 ms` | 报 `ERR_MODULE_NOT_FOUND`，但 `rc=1` **滑过旧守卫 `{0,126,127,49}` 被当成旧版复现成功** |
| B2 | `hukkin/tomli` | 按旧指引单文件 `git show` 拷 `src/tomli/_parser.py` + 新测试 | `rc=1` / `86.69 ms` | 报 `ModuleNotFoundError`/`ImportError`，同样**滑过旧守卫成假复现** |
| B3 | `hukkin/tomli` | 改用 detached worktree，但沿用主树 `PYTHONPATH` 且未核 `tomli.__file__` | `rc=0` / `90.94 ms` | 旧树**静默导入主树新版代码**，返回 `rc=0` 形成假通过（误以为回归无效） |
| B4 | `hukkin/tomli` | 在旧树运行 `python -m unittest discover -s tests`（缺 `-t .`） | `rc=1` / `116.77 ms` | 报 `ImportError: attempted relative import`，**滑过旧守卫成假复现** |

### 修改后（四步跨模块 worktree 协议，总耗时 `5.492 s`，**10/10 通过**）

| # | 目标公开仓 | 验收步骤 | 实测结果 / 耗时 | 关键证据 |
|---|---|---|---|---|
| A1a/b | `tj/commander.js` | old / new 树 `import.meta.resolve('./index.js')` 来源归属核验 | ✅ `0` / `65.19 ms`, `68.72 ms` | 分别解析到 `commander-old/index.js` 与 `commander-new/index.js` |
| A2 | `tj/commander.js` | 仅拷新回归至 old 树执行 | ✅ `rc=1` / `161.07 ms` | 0 加载错误，精准命中目标 `AssertionError`（输出 `(env:   APP_PORT  )`） |
| A3 | `tj/commander.js` | 同一回归在 new 树执行 | ✅ `rc=0` / `165.01 ms` | `# fail 0` |
| A4 | `tj/commander.js` | **未修改原生全量测试** `node --test` | ✅ `rc=0` / `2764.16 ms` | **1,419 项（1,415 pass, 0 fail, 4 skipped）** |
| A5a/b | `hukkin/tomli` | old / new 树隔离 `PYTHONPATH=<wt>/src` + `tomli.__file__` 归属核验 | ✅ `0` / `64.57 ms`, `65.63 ms` | 分别解析到 `tomli-old/src/tomli/__init__.py` 与 `tomli-new/src/tomli/__init__.py` |
| A6 | `hukkin/tomli` | 仅拷新回归至 old 树执行 | ✅ `rc=1` / `94.60 ms` | 0 导入错误，精准命中目标 `AssertionError`（缺少 `"UTF-8 BOM"` 诊断） |
| A7 | `hukkin/tomli` | 同一回归在 new 树执行 | ✅ `rc=0` / `88.29 ms` | `Ran 1 test ... OK` |
| A8 | `hukkin/tomli` | **未修改原生全量测试** `python -m unittest` | ✅ `rc=0` / `340.06 ms` | **Ran 19 tests in 0.168s, OK (skipped=1)** |

## 3. 适用边界与未验证项

- **适用条件**：本协议适用于任何含 2+ 互引模块、可直接从检出树运行的项目（零构建 ESM/JS、Python `src/` 或平铺包等）。
- **未验证（不外推）**：
  - 需要先执行 `npm ci`／`pnpm install`、TypeScript 编译或 C/Rust 扩展构建的多包 monorepo，在 detached worktree 下仍需额外处理 `node_modules` 或构建产物隔离（本轮未实测）。
  - 真实在线编码 Agent（Claude Code / Codex）会话自主按本页指引完成改码与验收的端到端墙钟耗时与成本，以及外部仓库采纳率仍为**未验证 / 0 采用**。
