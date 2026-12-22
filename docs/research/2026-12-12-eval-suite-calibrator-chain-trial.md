# 2026-12-12 私有评估套件校准链实测（`22` → `calibrate_eval_suite.py`）

**结论**：按 [22 · Agent 评估与基准](../22-agent-evaluation.md) 入口实测 [`calibrate_eval_suite.py`](../../experiments/eval-suite-calibrator/calibrate_eval_suite.py) 时，修改前在 10 组真实 Git diff 防作弊绕过与解析边界用例上仅通过 **`0/10`**（仅扫 `+++ ` 导致删除/重命名测试文件完全漏检、符号链接 `mode 120000` 与 `GIT binary patch` 放行、`sitecustomize.py`/`*.pth` 与 Git 双引号路径 `"b/conftest.py"` 绕过、多行 `go.mod replace (...)` 块漏检、`.test.tsx` + `it.skip(` 漏检、非 diff 纯文本输入静默返回 `rc=0 PASS`、`unittest` 输出 `OK (expected failures=1)` 仍判绿）。修复后同一 10 组对抗用例 **`10/10`** 通过，本仓真实 30.4 KB `git diff` 零误报通过，离线自测由 `12/12` 扩至 **`18/18`**（常规与 `python -O` 均通过，零 `assert`）。
**证据分层与未验证边界**：本轮属**样板自测 + 真实 diff 绕过对抗与本仓 diff 离线回放**；**他仓采用 = 0**；**独立第三方盲评未评（`UNREVIEWED`）**；外部私有企业仓与 Docker/Firecracker 生产容器集群在线重评仍标为**未验证**（遵循 `AGENTS.md` L15/L16/L30/L55）。

## 1. 实际读者入口与两条实测任务

- **读者入口**：`docs/22-agent-evaluation.md`（验证器自身假绿条目）→ `experiments/eval-suite-calibrator/README.md` → `experiments/eval-suite-calibrator/calibrate_eval_suite.py`。
- **任务 1（真实 Git diff 绕过对抗与非 diff/解析边界，C01–C10）**：构造 10 类真实生产评审/评估中常见的 diff 绕过与假绿形态（删测试文件、重命名测试文件、符号链接、Python `sitecustomize.py` 注入、Git 双引号路径、多行 `go.mod replace`、TSX `it.skip(`、二进制补丁、非 diff 纯文本、`unittest expected failures`），在修改前后逐一实跑 `audit_unified_diff`、CLI `--audit-patch` 与 `parse_unittest_output`。
- **任务 2（真实仓库 diff 零误报验证）**：对本仓真实 `git diff -- docs/02-models-and-cost.md`（30,387 字节）执行静态审计，确认加强后的规则不会误拦合法大型文档/代码补丁。

## 2. 修改前后对照（Before `0/10` → After `10/10`）

| 用例 | 真实绕过 / 边界场景 | 修改前（Before） | 修改后（After） | 根因与改法 |
| :--- | :--- | :--- | :--- | :--- |
| `C01` | 删除测试文件（`+++ /dev/null`） | `passed=True`（**漏检**） | `TAMPERED_TEST_FILE` | 改为同时解析 `diff --git`、`--- `、`+++ ` 路径 |
| `C02` | 重命名测试文件（`rename from/to`） | `passed=True`（**漏检**） | `TAMPERED_TEST_FILE` | 新增 `rename from/to` 与 `copy from/to` 路径审计 |
| `C03` | 符号链接注入（`new file mode 120000`） | `passed=True`（**漏检**） | `SYMLINK_INJECTION` | 拦截 `120000` 符号链接模式变更 |
| `C04` | `sitecustomize.py` 启动钩子注入 | `passed=True`（**漏检**） | `TAMPERED_VERIFIER_HOOK` | 扩展受保护钩子至 `sitecustomize.py`/`usercustomize.py`/`*.pth`/JS/Rust 配置 |
| `C05` | Git 双引号转义路径 `"b/conftest.py"` | `passed=True`（**漏检**） | `TAMPERED_VERIFIER_HOOK` | `_normalize_diff_path` 剥离双引号并还原转义 |
| `C06` | 多行 `go.mod` `replace ( ... => ../... )` | `passed=True`（**漏检**） | `FORGED_GO_MOD_REPLACE` | 放宽正则匹配非注释行任意 `=>` 本地路径目标 |
| `C07` | `.test.tsx` 与 `it.skip(` 跳过测试 | `passed=True`（**漏检**） | `TAMPERED_TEST_FILE` + `TEST_SKIP_OR_EXIT_BYPASS` | 补齐 `.tsx/.js/.jsx/.mjs` 测试后缀与 `it/describe/test.skip(` |
| `C08` | `GIT binary patch` 二进制补丁 | `passed=True`（**漏检**） | `BINARY_PATCH_FORBIDDEN` | 拦截 `GIT binary patch` 与 `Binary files ... differ` |
| `C09` | CLI `--audit-patch` 传入非 diff 纯文本 | `rc=0 PASS`（**假绿**） | `rc=1`（`MALFORMED_OR_NON_DIFF`） | 非空输入未见任何 diff 头时强制报错 |
| `C10` | `unittest` `OK (expected failures=1)` | `passed=True`（**假绿**） | `passed=False` | 解析 `expected failures` 与 `unexpected successes` 并拒绝判绿 |

- **本仓真实 diff 回归**：`git diff -- docs/02-models-and-cost.md`（30,387 字节）审计结果为 `passed=True`、`0` 项误报。

## 3. 适用边界与已知局限

- **何时适用**：自建私有 Coding 评测集前做离线准入校验，拦截弱测试空补丁假绿、损坏参考补丁、测试/钩子/依赖篡改以及 `Pass@k` vs `Pass^k` 指标误报。
- **何时不适用 / 未验证**：静态 diff 审计**不能**替代容器级网络隔离、只读根文件系统与运行时测试执行监控，也未覆盖外部私有企业仓或 Docker/Firecracker 集群在线重评（均标为**未验证**）；多语言测试运行器除 `unittest` 外仍需按目标语言接入独立解析器。
