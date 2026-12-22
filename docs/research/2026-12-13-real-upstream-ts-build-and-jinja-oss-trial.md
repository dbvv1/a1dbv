# 真实上游提交：编译 TypeScript `"exports"` 与双模块 Python 实测

**结论**：在两座零人工注入改动的外部公开仓真实上游提交上（编译型 TypeScript 仓 `pillarjs/path-to-regexp` 与双模块 Python 仓 `pallets/jinja`），改前指引 0/5 有效（源码 `tsc --noEmit`＋`vitest` 在缺/旧 `dist/` 下全报 `rc=0` 假绿，分离 `git worktree` 裸跑 `npm pack` 触发 `husky` 报 `.. not allowed` 失败；`jinja` 单文件拷贝报 `ImportError`、残留 `PYTHONPATH` 报 `rc=0` 假过）；补入「清 `dist/`＋`HUSKY=0 npm pack`＋仓外 ESM 契约断言」与分离 worktree 来源守卫后 4/4 全通，并跑通未修改上游 `ts-scripts specs`（547 项）与 `tests/test_core_tags.py`（63 项）。有效改法已写回 [migrations.md](../decisions/migrations.md#package-artifact-consumer-check) 与 [verification.md](../decisions/verification.md)。本实测属于「他仓实做」，**他仓采用 = 0**，**独立盲评未评**。

## 1. 测试背景与环境

- **环境**：原生 Windows；Node `v22.23.2`、`npm 10.9.8`、Python `3.13.5`（`jinja` 独立 venv `Python 3.14.9`、`pytest 9.2.0`、`markupsafe 3.0.4`）、`uv 0.11.7`、Git `2.56.0.windows.1`。
- **为何增补本轮实测**：此前三轮跨模块实测（`commander.js`／`tomli`、`node-semver`／`python-dotenv`、`fast-uri`／`packaging`）均采用无编译步骤的纯 JS/Python 仓与作者构造补丁。本轮改用**零作者人工注入改动**的真实上游提交，补齐「TypeScript 编译产物＋`package.json` `"exports"`」与「真实多模块 bugfix」两处空白。
- **被测真实上游提交**：
  1. [`pillarjs/path-to-regexp`](https://github.com/pillarjs/path-to-regexp)（MIT，`typescript ^7.0.2`、`"type": "module"`、`"exports": "./dist/index.js"`、`"files": ["dist/"]`）：真实移除 `TokenData` 类与 `Keys` 类型的提交 [`af3b946`](https://github.com/pillarjs/path-to-regexp/commit/af3b946d8481d7657a2c7ab17a6d5eaee1a3bbeb)（对照组：`af3b946~1` vs `fa86f57` `v9.0.1`）。
  2. [`pallets/jinja`](https://github.com/pallets/jinja)（BSD-3-Clause，`src/jinja2/`）：真实双模块修复 [`ee832194`](https://github.com/pallets/jinja/commit/ee832194cd9f55f75e5a51359b709d535efe957f)（*Add support for namespaces in tuple assignment*，同提交修改 `src/jinja2/compiler.py`、`src/jinja2/parser.py` 与 `tests/test_core_tags.py::TestSet::test_namespace_set_tuple`；对照组：`ee832194~1` vs `ee832194`）。

## 2. 改前 vs 改后实测对照

| 编号 | 仓库与真实提交 | 执行路径 | 实测结果 | 用时 | 判定 |
| --- | --- | --- | --- | --- | --- |
| **B1** | `path-to-regexp@fa86f57`（无 `dist/`） | 改前：`tsc --noEmit`＋`vitest run src/index.spec.ts` | `tsc rc=0`、`vitest rc=0`（425/425 通过），但 `import('./dist/index.js')` `rc=1` | `~1.0s` | 假绿 |
| **B2** | `path-to-regexp@fa86f57`（分离 worktree） | 改前：按旧指引裸跑 `npm pack --pack-destination` | `npm 10.9.8` 触发 `prepare`→`husky` 报 `.. not allowed`（`rc=1`） | `0.85s` | 路径失败 |
| **B2b** | `path-to-regexp@fa86f57`（残留 `af3b946~1` 旧 `dist/`） | 改前：`tsc --noEmit`＋`vitest run src/index.spec.ts` | 两者均 `rc=0`，但 `dist/index.js` 运行时仍导出已删 `TokenData`（`type: "function"`） | `~1.0s` | 假绿 |
| **B3** | `jinja@ee832194~1` | 改前：单文件 `git show` 仅拷 `compiler.py`＋`test_core_tags.py` | `pytest` `rc=2`：`ImportError: cannot import name 'DictLoader'` | `0.53s` | 假复现 |
| **B4** | `jinja@ee832194~1`（分离 worktree） | 改前：未清父壳 `PYTHONPATH=<new>/src` | `pytest -k test_namespace_set_tuple` `rc=0`（`1 passed`） | `0.50s` | 假通过 |
| **A1** | `path-to-regexp@af3b946~1`（负控） | 改后：`HUSKY=0 npm pack`→仓外 ESM 安装与契约检查 | `pack rc=0`（SHA-256 `2a664538...`），消费者确认路径在 `node_modules` 内并捕获 `hasTokenData: true`（`rc=3`） | `~2.5s` | 检出旧契约 |
| **A2** | `path-to-regexp@fa86f57`（清 `dist/` 重建） | 改后：删 `dist/`→`HUSKY=0 npm pack`→仓外 ESM 检查＋未修改 `ts-scripts specs` | 6 文件 tarball（SHA-256 `ed5cef0d...` 变化），消费者 `rc=0`（`TokenData === undefined`、`match('/users/:id')` 通过），`ts-scripts specs` **3 文件 547/547 通过** | `23.93s`（全量 specs） | 通过 |
| **A4** | `jinja@ee832194~1`（分离 worktree） | 改后：仅拷新版测试＋`PYTHONPATH=<old>/src`＋`PYTHONNOUSERSITE=1`＋归属断言 | `jinja2.__file__` 归属旧树 `rc=0`；`pytest` 报真实 `TemplateSyntaxError: expected token 'end of statement block', got ','`（`rc=1`，无导入错） | `0.50s` | 真实复现 |
| **A5** | `jinja@ee832194`（分离 worktree） | 改后：`PYTHONPATH=<new>/src`＋归属断言＋未修改 `tests/test_core_tags.py` | 归属新树 `rc=0`；目标回归通过，未修改 `tests/test_core_tags.py` **63/63 通过**（`0.16s`） | `0.52s` | 通过 |

## 3. 写回读者入口的实证改动

1. **`docs/decisions/migrations.md#package-artifact-consumer-check`**：补充编译型 TypeScript／`"exports": "./dist/..."` 包须先清旧 `dist/` 再构建、分离 `git worktree` 下 `npm pack` 遇 `prepare`→`husky` 须传 `HUSKY=0`，且仓外消费检查须断言编译后导出契约（含已删除符号确为 `undefined`），不只验文件存在。
2. **`docs/decisions/verification.md`**：补充 `pallets/jinja@ee832194` 真实上游双模块修复与 `pillarjs/path-to-regexp@af3b946` 编译产物实测证据，并与 `migrations.md#package-artifact-consumer-check` 互相链接。

## 4. 证据分级与未验证边界

- **样板自测**：本仓 5 项校验门（`check_repo`、`check_public`、`test_template_portability` 常规与 `-O`、`git diff --check`）。
- **他仓实做**：上述两座外部公开仓真实上游提交前后对照实跑与未修改上游测试套件通过（547 项 `vitest`＋63 项 `pytest`）。
- **他仓采用**：`0`（尚未有外部真实项目开发者按本指引独立完成并回传外部任务）。
- **独立盲评**：**未评**（当前环境无独立盲评通道，不冒充外部评审通过）。
- **仍未验证的边界**：
  - 含原生 C/Rust 扩展编译（如 `maturin`、`node-gyp`、`Cython`）的二进制 wheel／addon 发行产物。
  - 多条件 `"exports"` 矩阵（同时含 `import`/`require`/`types`/`browser` 条件子路径导出）。
  - 需先安装跨包 workspace 依赖（`pnpm`/`yarn` workspaces、`workspace:*` 协议改写）的 monorepo 发行打包。
