# 2026-12-12 并行派发前置门禁（`docs/08-multi-agent.md` §12）实测与修复记录

**结论**：原样提取 `docs/08-multi-agent.md` §12 的 `verify_multi_agent_dispatch.py` 在 6 项真实 CLI 与路径隔离回归中仅通过 **1/6**（`0.522s`），最严重缺陷是开发者写成 `src/auth/*` 或 `.github/**` 时门禁将通配符当作字面路径段，导致写-写冲突与保护路径越界双双**静默误放行（`ok: true`, `rc=0`）**；按 `AGENTS.md:L15/L55` 写回修复后，**Suite A 升至 6/6，跨模块边界 Suite B 通过 4/4（总 10/10，`0.885s`，0 返工）**。
**证据分层**：本记录属于**文档直提脚本的本地子进程 CLI 实测（双套件 10 场景，含常规与 `-O` 双模式 `--selftest`）**；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 实测入口与修改前基线（Before：`1/6`，`0.522s`）

直接从 `docs/08-multi-agent.md` §12 提取 `verify_multi_agent_dispatch.py` 完整代码块，以真实子进程调用方式验证：

| 用例 | 场景 | 修改前（Before） | 修改后（After） |
|---|---|---|---|
| T1 | 内置 `--selftest`（常规 + `python -O`） | PASS | **PASS**（已新增 `src/auth/*` 与 `.github/**` 通配符拦截自测） |
| T2 | Windows PowerShell 生成的 UTF-8 BOM `plan.json` | **FAIL**：`JSONDecodeError: Unexpected UTF-8 BOM`（`rc=1`） | **PASS**：`utf-8-sig` 正常解码返回 `ok: true`（`rc=0`） |
| T3 | `protected_paths: [".github/**"]` + `write_paths: ["src/auth/*"]` 对撞 `src/auth/login.ts` 与 `.github/workflows/ci.yml` | **FAIL（静默误放行）**：`rc=0`, `{"ok": true, "violations": []}` | **PASS**：拒绝通配符并提示改用目录前缀（`GLOB_PATTERN_FORBIDDEN_USE_DIR_PREFIX`, `rc=2`） |
| T4 | 缺失计划文件 | **FAIL**：`rc=1` 吐出原始 Python `Traceback`（与派发违规 `rc=1` 混淆） | **PASS**：输出单行 `ERROR:` 至 stderr 并退出 `rc=2`，无 Traceback |
| T5 | 无参数调用 | **FAIL**：`raise SystemExit("用法: ...")` 返回 `rc=1` | **PASS**：退出 `rc=2` |
| T6 | `--help` / `-h` | **FAIL**：将 `--help` 当作文件名抛 `FileNotFoundError`（`rc=1`） | **PASS**：打印退出码说明并退出 `rc=0` |

## 2. 写回读者入口的有效改法（`docs/08-multi-agent.md` §12）

1. **`_norm_rel_path` 显式禁用通配符**：检测到 `*`、`?`、`[`、`]` 立即抛出 `GLOB_PATTERN_FORBIDDEN_USE_DIR_PREFIX`，杜绝开发者误写 `src/auth/*` 或 `.github/**` 时绕过路径段前缀匹配产生假绿。
2. **CLI 退出码三态契约与 UTF-8 BOM 兼容**：`utf-8-sig` 读取计划文件；`sys.stdout`/`sys.stderr` 重配 UTF-8；支持 `-h`/`--help`（`rc=0`）；捕获 `OSError`/`UnicodeDecodeError`/`JSONDecodeError`/`ValueError` 统一输出单行 `ERROR:` 并返回 `rc=2`（与合法计划派发违规 `rc=1`、通过 `rc=0` 严格区分）。
3. **同步加固 `--selftest`**：在原自测集中追加 `src/auth/*` 与 `.github/**` 负例，常规与 `python -O` 均执行。

## 3. 第二组跨模块边界任务复验（Suite B：`4/4`，与 Suite A 合计 `0.885s`，0 返工）

| 用例 | 跨模块边界场景 | 结果 |
|---|---|---|
| B1 | 3 波次跨模块计划（`src/auth/` + `src/billing/` -> `tests/e2e/` -> `docs/changelog.md`，共享只读 `src/shared/`，保护 `AGENTS.md`/`.github/`） | **PASS**（`rc=0`, `max_wave_width=2`, `total_budget_ratio=3/2`） |
| B2 | 改用目录前缀 `.github/` 与 `src/auth/` 后重跑冲突计划 | **PASS**（`rc=1`，同时捕获 `PROTECTED_PATH_VIOLATION` 与 `WRITE_WRITE_CONFLICT`） |
| B3 | 畸形 JSON 文件 | **PASS**（`rc=2`，单行 `ERROR:`，零 Traceback） |
| B4 | `?` / `[a-z]` 单字符通配符（`src/file_?.ts`） | **PASS**（`rc=2`，`GLOB_PATTERN_FORBIDDEN_USE_DIR_PREFIX`） |

## 4. 适用边界与未验证项

- **适用**：多子 Agent / 多 worktree 并行派发前的静态 DAG、写集隔离、保护路径、并发度与预算校验（可接入 CI 区分 `0=通过 / 1=违规 / 2=输入错误`）。
- **不适用 / 未验证**：不支持通配符语义展开（须写显式目录前缀）；**不替代**运行期容器/worktree 沙箱隔离、动态生成文件追踪、符号链接穿透防护与真实模型账单核对；**他仓采用 = 0**；独立盲评标记为 **未评（`UNREVIEWED`）**。
