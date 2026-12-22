# 24 页架构分层 AST 检查器前后对照实测记录（2026-12-12）

**结论**：从 [`docs/24-community-workflows.md`](../24-community-workflows.md) 提取 `scripts/check_arch_invariants.py` 原样代码并在多模块临时项目以子进程执行前后对照实测，原样脚本仅通过 **2/6（主套件）+ 1/4（第二项目边界套件）= 3/10**（`0.94s`），存在缺失 `src/ui` 目录静默返回 `rc=0` 假绿、放过 `importlib.import_module`/`__import__` 动态导入绕过、单文件语法错误或 UTF-8 BOM 触发原始 `Traceback` 中断全仓扫描、忽略 `--help`/`--root`/`--ui-dir` 及误扫 `.venv` 7 项缺陷。写回修复至 `docs/24-community-workflows.md` 后复测达到 **6/6 + 4/4 = 10/10**（`0.98s`，0 返工，`python -O` 同过）。

**证据分层与适用边界**：本记录属于**本地临时多模块项目前后对照实测**；**外部仓库采用次数 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**（盲评后端处于配额冷却，未计分）。不代表已在真实外部业务仓 CI 中验证过长期误报率或架构治理效果。

---

## 1. 实测入口与对照设计

- **实际读者入口**：[`docs/24-community-workflows.md`](../24-community-workflows.md) §7「可直接拷入新项目的三件最小就绪度脚手架」第 2 项（`scripts/check_arch_invariants.py`）。
- **执行方式**：不新增仓内合成检查脚本，直接从 `docs/24-community-workflows.md` 提取 Python 代码块写入临时目录，分别在含 `src/ui/`、`app/frontend/`、`.venv/`、UTF-8 BOM、语法错文件与缺失目录的多个临时项目中运行子进程对照。

## 2. 修改前 vs 修改后对照结果

| 编号 | 场景 | 修改前（原样脚本） | 修改后（写回 `docs/24-community-workflows.md`） |
|---|---|---|---|
| `T1` | `src/ui/dashboard.py` 含 `import sqlite3` 与 `from sqlalchemy.orm import Session` | PASS（`rc=1`，输出两条违规与 `FIX:`） | PASS（`rc=1`，按路径与行号排序输出） |
| `T2` | 在无 `src/ui` 目录的空仓/错工作目录执行 | **FAIL（静默假绿）**：打印 `Architecture invariants passed.` 且 `rc=0` | **PASS**：输出 `CONFIG_ERROR:` 且 `rc=2` |
| `T3` | `importlib.import_module("sqlite3")` 与 `__import__("psycopg2.extras")` 动态导入 | **FAIL（静默假绿）**：返回 `rc=0` | **PASS**：双项拦截并输出 `rc=1` 与 `FIX:` |
| `T4` | `a_broken.py` 语法错 + 同目录 `b_other.py` 含 `import pymongo` | **FAIL**：在 `a_broken.py` 抛原始 `Traceback` 崩溃，漏扫 `b_other.py` | **PASS**：无 `Traceback`，同时报告 `PARSE_ERROR` 与 `b_other.py` 违规（`rc=1`） |
| `T5` | UTF-8 BOM 文件 `\ufeffimport sqlite3` | **FAIL**：抛 `SyntaxError: invalid non-printable character U+FEFF` | **PASS**：`utf-8-sig` 正常解析并拦截 `sqlite3`（`rc=1`） |
| `T6` | 干净 `src/ui/home.py` 仅调用 `src.services.user_svc` | PASS（`rc=0`） | PASS（`rc=0`） |
| `B1` | `--help` 与 `--root <repo2> --ui-dir app/frontend` | **FAIL**：忽略全部参数，静默返回 `rc=0` | **PASS**：`--help` 输出用法（`rc=0`），自定义目录正确拦截 `psycopg`（`rc=1`） |
| `B2` | `src/ui/.venv/lib/helper.py` 含 `import sqlite3` | **FAIL（误报）**：扫入 `.venv` 报 `rc=1` | **PASS**：跳过 `.venv` 返回 `rc=0` |
| `B3` | 注释与字符串常量含 `sqlite3`/`sqlalchemy` | PASS（`rc=0`，零误报） | PASS（`rc=0`，零误报） |
| `B4` | `python -O` 模式执行 `T3`（违规）与 `T2`（缺目录） | **FAIL**：均返回 `rc=0` | **PASS**：分别返回 `rc=1` 与 `rc=2` |
| **汇总** | **Suite A + Suite B** | **2/6 + 1/4 = 3/10（`0.94s`）** | **6/6 + 4/4 = 10/10（`0.98s`，0 返工）** |

## 3. 写回入口的关键改法

1. **缺失目标目录显式失败（`rc=2`）与 CLI 参数化**：`check_ui_layer` 在目录不存在时抛出 `FileNotFoundError`，CLI 捕获后打印 `CONFIG_ERROR:` 并返回 `rc=2`；通过 `argparse` 支持 `--root`、`--ui-dir` 与 `--help`。
2. **动态导入字面量拦截与忽略目录**：补充 `_dynamic_import_target` 识别 `importlib.import_module("...")`/`import_module("...")`/`__import__("...")`；跳过 `.venv`/`venv`/`__pycache__`/`.git`/`node_modules` 避免第三方依赖误报。
3. **UTF-8 BOM 兼容与单文件容错续扫**：改用 `utf-8-sig` 读取并捕获 `SyntaxError`/`UnicodeDecodeError` 转为 `PARSE_ERROR` 记录，继续扫描同目录其余文件，最后按 `(rel, lineno, msg)` 确定性排序输出。

## 4. 未验证边界

- **非字面量动态导入与间接重导出**：如 `importlib.import_module(var)` 或通过中间模块 `src/utils/db_wrap.py` 间接暴露 DB 驱动，不在单层静态 AST 规则覆盖范围内（需跨文件依赖图工具如 `import-linter`）。
- **外部仓库采用与独立盲评**：**外部仓库采用次数 = 0**，独立盲评为**未评（`UNREVIEWED`）**。
