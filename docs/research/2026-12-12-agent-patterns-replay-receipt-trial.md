# 21 页跨模块主干滑动预检与树哈希收据校验实测记录（2026-12-12）

**结论**：从 [`docs/21-agent-patterns.md`](../21-agent-patterns.md) 直接提取 `precheck_sliding_replay` 与 `current_worktree_sha`/`validate_receipt` 原样代码并在真实临时 Git 仓库执行前后对照实测，原样指引仅通过 **2/6（主套件）+ 1/4（跨模块边界套件）= 3/10**（`8.31s`），暴露冲突文件清单被 `Auto-merging`/`CONFLICT (...)` 与八进制转义污染、`bool` 冒充 `int` 假绿、重复检查 `id` 掩盖失败以及非法引用/无共同祖先未受控崩溃 7 项缺陷。将 4 项修复写回 `docs/21-agent-patterns.md` 后复测达到 **6/6 + 4/4 = 10/10**（`8.82s`，0 返工，`python -O` 同过）。

**证据分层与适用边界**：本记录属于**本地临时 Git 仓库前后对照实测**；**外部仓库采用次数 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**（盲评后端处于配额冷却，未计分）。不代表在真实线上 CI/CD 或多团队仓库中已统计出返工节省率或误报率。

---

## 1. 实测入口与基线设计

- **实际读者入口**：[`docs/21-agent-patterns.md`](../21-agent-patterns.md) §2 机制 ①（`precheck_sliding_replay`）与机制 ②（`current_worktree_sha`、`validate_receipt`）。
- **执行方式**：不新增仓内合成检查脚本，直接从 `docs/21-agent-patterns.md` 正则提取两段 Python 代码块并在隔离 `tempfile.TemporaryDirectory()` 内初始化多模块 Git 仓库（`pkg/auth/`、`pkg/billing/`、`pkg/shared/` 及第二仓库的 `services/api v2/`、`docs/中文指南.md`、孤立分支 `agent/orphan`）执行。
- **对照指标**：修改前（原样提取）与修改后（写回入口后重新提取）跑完全一致的 Suite A（6 项核心任务）+ Suite B（4 项第二仓库边界任务），并额外验证 `python -O` 模式不依赖 `assert`。

## 2. 修改前 vs 修改后对照结果

| 编号 | 场景 | 修改前（原样指引） | 修改后（写回 `docs/21-agent-patterns.md`） |
|---|---|---|---|
| `T1` | 含已追踪、未追踪与 `.gitignore` 文件的工作树哈希 | PASS（`sha=f0a1ef1de6`，本机 Git 容忍了 0 字节临时文件，未如预期报 `fatal`，仍改为隔离临时目录防跨版本/锁残留风险） | PASS（`sha=f0a1ef1de6`，`TemporaryDirectory` 隔离索引） |
| `T2` | 主干改 `pkg/billing/`、Agent 改 `pkg/auth/` 无冲突滑动预检 | PASS（`clean=True, requires_reverify=True`） | PASS（`clean=True, requires_reverify=True`） |
| `T3` | 双方共改 `pkg/shared/schema.py` 冲突文件提取 | **FAIL**：`conflicted_files` 混入 `Auto-merging pkg/shared/schema.py` 与 `CONFLICT (content): Merge conflict in pkg/shared/schema.py` | **PASS**：精确返回 `['pkg/shared/schema.py']` |
| `T4` | 传入不存在引用 `refs/heads/does-not-exist` | **FAIL**：未捕获 `CalledProcessError(rc=128)` 直接崩溃 | **PASS**：抛出受控 `ValueError: invalid commit ref ...` |
| `T5` | 伪造回执 `exit_code=False, tests_ran=True, tests_skipped=False` | **FAIL（静默假绿）**：返回 `(True, [])` | **PASS**：拒绝并返回 `gate_not_passed:pytest(passed,rc=False)` |
| `T6` | 重复检查 `id`（先 `failed` 后 `passed`）覆写掩盖 | **FAIL（静默假绿）**：字典推导后项覆盖前项，返回 `(True, [])` | **PASS**：拒绝并返回 `duplicate_check_id:pytest` + 原失败项 |
| `B1` | 第二仓库含空格路径 `services/api v2/handler.py` 与中文路径 `docs/中文指南.md` 冲突 | **FAIL**：中文路径被八进制转义为 `"docs/\344\270\255..."`，且混入 4 行 `Auto-merging`/`CONFLICT` 文本 | **PASS**：精确返回 `['docs/中文指南.md', 'services/api v2/handler.py']` |
| `B2` | 空 `required_gates`、非 bool `human_takeover="yes"`、负 `tests_skipped=-1`、非列表 `checks="oops"` | **FAIL（两项静默假绿）**：空门禁+字符串接管返回 `(True, [])`，负跳过数返回 `(True, [])` | **PASS**：全部拒绝并返回对应原因码 |
| `B3` | 无共同祖先的孤立分支 `agent/orphan` | **FAIL**：`git merge-base` 未捕获 `CalledProcessError(rc=1)` | **PASS**：抛出受控 `ValueError: no common merge-base ...` |
| `B4` | 真实工作区暂存隔离 + `python -O` 校验 | PASS（`status_unchanged=True`） | PASS（`status_unchanged=True, pyO_rc=0`） |
| **汇总** | **Suite A + Suite B** | **2/6 + 1/4 = 3/10（`8.31s`）** | **6/6 + 4/4 = 10/10（`8.82s`，0 返工）** |

## 3. 写回入口的关键改法

1. **`precheck_sliding_replay` 改用 `git merge-tree --write-tree --name-only -z`**：以 NUL 分隔并截断至首个空 token（`\0\0` 边界），根治 `Auto-merging`/`CONFLICT (...)` 提示文本混入与非 ASCII 路径八进制转义；前置 `rev-parse --verify <ref>^{commit}` 与 `merge-base` 显式校验，并对 `merge-tree` 非 `0/1` 退出码抛 `ValueError`，防止 `rc=128` 被误判为普通合并冲突。
2. **`current_worktree_sha` 改用 `tempfile.TemporaryDirectory()` 下未创建的 `index` 路径**：避免预先创建 0 字节索引文件在不同 Git 版本上的兼容性隐患及临时 `.lock` 残留。
3. **`validate_receipt` 封堵三类静默假绿**：增加 `_is_strict_int` 拒绝 Python `bool` 冒充整数；禁止 `checks` 中重复 `id` 静默覆盖先前的失败记录；显式校验 `required_gates` 非空、`human_takeover` 必须为 `bool`、`checks` 必须为 `list`、`tests_skipped == 0`（拦负数）且不依赖 `assert`（`python -O` 生效）。

## 4. 未验证边界

- **Git 版本下限**：`git merge-tree --write-tree --name-only -z` 依赖 Git 2.38+；低于 2.38 的宿主机未测。
- **超大规模仓库与并发索引性能**：未在十万文件级仓库或 CI 并发写场景下测 `current_worktree_sha` 耗时。
- **真实外部项目采纳与独立盲评**：尚未在外部仓库落地采用（`他仓采用=0`），独立盲评当前为**未评（`UNREVIEWED`）**。
