# 跨模块发行产物隔离验收两仓实测（Node.js tarball + Python wheel）

> **结论**：在两座异构外部公开仓的真实跨模块重构中，只跑工作树测试或在残留 `PYTHONPATH`／仓内路径下抽检打包产物，**0/4** 检出清单漏打包缺陷（`4.203s`）；改用仓外独立安装＋导入来源归属断言后，**6/6** 全部通过（`6.790s`），既准确截获 `MODULE_NOT_FOUND` 与 `ModuleNotFoundError`，也在修复清单后通过隔离消费者与未修改上游测试。
> **实际读者入口回写**：[`docs/decisions/migrations.md#package-artifact-consumer-check`](../decisions/migrations.md#package-artifact-consumer-check) 与 [`docs/decisions/verification.md`](../decisions/verification.md)。
> **独立评价与采用状态**：他仓实做 = 2 座公开仓；样板自测 = 本仓静态门禁；**他仓采用 = 0**；**独立盲评 = 未评（UNREVIEWED）**。

## 1. 受测真实读者任务与环境

- **环境**：原生 Windows，Node `v22.23.2`，`npm 10.9.8`，Python `3.13.5`，`uv 0.11.7`，Git `2.56.0.windows.1`。
- **任务 1（Node.js CJS，`package.json` `"files"` 白名单）**：[`npm/node-semver`](https://github.com/npm/node-semver)（commit `b37b033b`，`semver@7.8.6`，ISC，零运行时依赖）。新增跨模块辅助文件 `helpers/strip-prefix.js`，并改写 `functions/clean.js` 引用 `../helpers/strip-prefix`（经 `index.js` 预加载）。对比漏改 `"files"` 与补齐 `"helpers/"` 两版 `.tgz`。
- **任务 2（Python `src/` 布局，`setuptools` 显式 `packages`）**：[`theskumar/python-dotenv`](https://github.com/theskumar/python-dotenv)（commit `4fbc6ff0`，`python-dotenv@1.2.4`，BSD-3-Clause）。新增子包 `src/dotenv/_compat/flags.py` 并改写 `src/dotenv/main.py` 引用 `._compat.flags.is_disabled_flag`。对比 `pyproject.toml` 维持 `packages = ["dotenv"]` 与补齐 `["dotenv", "dotenv._compat"]` 两版 `.whl`。

## 2. 改前 vs 改后对照结果

| 阶段 | 用例 | 目标仓库与产物 | 结果 | 耗时 | 实测现象 / 诊断 |
|---|---|---|---|---:|---|
| 改前 | `B1` | `npm/node-semver@b37b033b`（工作树） | 漏检（`rc=0`） | `0.075s` | `require('./index.js')` 从磁盘解析 `helpers/strip-prefix.js`，报假绿 |
| 改前 | `B2` | `npm/node-semver@b37b033b`（仓内 `require('.')`） | 漏检（`rc=0`） | `0.074s` | 即使已跑 `npm pack`，在仓根运行仍命中工作树 `index.js` |
| 改前 | `B3` | `theskumar/python-dotenv@4fbc6ff0`（`PYTHONPATH=src`） | 漏检（`rc=0`） | `1.139s` | 未修改上游 `pytest` 3 份核心测试 `173 passed, 47 skipped`，完全未发现 wheel 缺子包 |
| 改前 | `B4` | `theskumar/python-dotenv@4fbc6ff0`（已装坏 wheel＋残留 `PYTHONPATH`） | 漏检（`rc=0`） | `0.131s` | Python 静默导入 `src/dotenv/__init__.py` 而非 `site-packages`，报假绿 |
| 改后 | `A1` | `semver-7.8.6.tgz`（坏包，`48275afebda19eba`，54 文件） | **通过（截获缺陷）** | `1.468s` | 仓外隔离消费者 `rc=1`：`Error: Cannot find module '../helpers/strip-prefix'` |
| 改后 | `A2` | `semver-7.8.6.tgz`（修复包，`41226350d38575d9`，55 文件） | **通过** | `1.474s` | `require.resolve('semver')` 落入 `node_modules/semver/`，API 与 `bin/semver.js` 均 `rc=0`（输出 `1.2.3`） |
| 改后 | `A3` | `npm/node-semver@b37b033b`（负控：仓内解析） | **通过（拦截泄漏）** | `0.050s` | 来源守卫返回 `rc=42` 并输出 `PROVENANCE_FAIL` |
| 改后 | `A4` | `python_dotenv-1.2.4-py3-none-any.whl`（坏包，`112be9ee6de9cf52`，15 文件） | **通过（截获缺陷）** | `0.133s` | 独立 venv＋清 `PYTHONPATH`＋`PYTHONNOUSERSITE=1` 立即报 `ModuleNotFoundError: No module named 'dotenv._compat'` |
| 改后 | `A5` | `python_dotenv-1.2.4-py3-none-any.whl`（修复包，`f9fd5877b56cb57d`，17 文件） | **通过** | `3.394s` | `dotenv.__file__` 落入 `site-packages/dotenv/`；未修改上游 `pytest` 核心套件 `173 passed, 47 skipped, 0 failed` |
| 改后 | `A6` | `theskumar/python-dotenv@4fbc6ff0`（负控：残留 `PYTHONPATH`） | **通过（拦截泄漏）** | `0.148s` | 来源守卫抛出 `AssertionError: PROVENANCE_FAIL` |

## 3. 返工与实测踩坑

- **Windows 下 `uv venv` 瞬时文件锁**：清理旧临时目录后立刻连续创建 `uv venv` 时，偶发 `python.exe` 未就绪触发 `WinError 2`；加 1 次重试并在失败时回退标准库 `python -m venv` 后稳定复跑（总返工 1 次）。
- **Node 报错截断**：Node `MODULE_NOT_FOUND` 的核心报错位于 `stderr` 首行，长调用栈会导致只取末尾字符的采集脚本丢掉主错误行；检查输出时须保留首行或全量 `stderr`。
- **上游 Windows CLI 测试边界**：`theskumar/python-dotenv` 的 `tests/test_cli.py` 在原生 Windows 下即使对未修改上游 wheel 也有 5 项调用 POSIX `sh` 的子进程用例失败（总 234 通过／5 失败／50 跳过），因此未修改上游回归以与平台无关的 `test_main.py`＋`test_parser.py`＋`test_variables.py`（173 通过／47 跳过／0 失败）为准，并明确记录该边界。

## 4. 适用与未验证边界

- **已验证适用**：纯 JS／TS 构建前或单包 CJS 库的 `npm pack`＋仓外隔离安装、`package.json` `"files"` 白名单校验；纯 Python `src/` 布局与 `setuptools` 显式 `packages` 的 `uv build --wheel`＋独立 venv＋`sysconfig.get_paths()['purelib']` 来源断言。
- **尚未验证**：含 C/Rust 原生扩展编译的平台二进制 wheel、`package.json` `"exports"` 条件导出（`import`／`require`／`types`）矩阵、以及多包 monorepo 的 `workspace:*` 协议替换；均不外推结论。
