# 隔离工作树切片收据闭环与跨端指令加载六模块跨仓实测（2026-12-17）

**结论（前三行）**：串联 `experiments/harness-tax-and-loading-audit/check_harness_and_loading.py`（`docs/03` §2.1）、未修改 `docs/03`／`docs/17`、`docs/07` `run_isolated_slice.sh`、未修改 `docs/21`（`validate_receipt.py` 与 `precheck_sliding_replay.py --receipt`）、未修改 `docs/09` `score_diff_review_risk.py --receipt` 与未修改 `scripts/validate_task.py --tree-receipt` 在三座外部开源仓实测中，原版通过率仅 **`6/32`**（主验证 `5/24`、独立复用 `1/8`）。根因在于两处契约断层：① `docs/07` `run_isolated_slice.sh` 虽在正文承诺“产出绑定 Git Tree 的验证收据”，实际却未生成 `TreeBoundVerificationReceipt` JSON、漏传 `-c core.autocrlf=false` 破坏 Windows LF 夹具、漏检 `--git-common-dir` 控制面篡改并放行 0 用例／含 `skipped` 假绿；② `check_harness_and_loading.py` 缺少 `--exclude`、把越界 `@../AGENTS.md` 与外部 NTFS 联接静默加载为 `0` 错误且漏检 2 跳 `@import` 断链。修复后 **`32/32`（主验证 `24/24`、独立复用 `8/8`）全绿**，21 项常规与 `-O` 自测全过。

## 1. 被测六模块读者链路与外部开源仓库

真实读者在配置多客户端指令链并执行隔离 `git worktree` 切片开发与验收时，依次穿过以下 6 个模块入口：

1. **跨端指令加载边界核查**：[`check_harness_and_loading.py`](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)（由 [`docs/03-context-engineering.md`](../03-context-engineering.md) §2.1 引导）
2. **常驻上下文与离线工作区排障对账**：未修改 `docs/03` `measure_context_footprint.py` 与未修改 `docs/17` `diagnose_workspace.py`
3. **隔离 `git worktree` 切片执行与收据产出**：[`docs/07-workflows.md`](../07-workflows.md) §7 `run_isolated_slice.sh`（真实 Git Bash 执行）
4. **结构化收据校验与零工作树滑动重放预检**：未修改 [`docs/21-agent-patterns.md`](../21-agent-patterns.md) `validate_receipt.py` 与 `precheck_sliding_replay.py --receipt`
5. **Diff 风险自动分级与改测试／加抑制升级**：未修改 [`docs/09-review-and-quality.md`](../09-review-and-quality.md) `score_diff_review_risk.py --receipt`
6. **任务规格书与树收据一致性验收**：未修改 [`scripts/validate_task.py`](../../scripts/validate_task.py) `--tree-receipt`

受测外部开源仓库（隔离克隆 + 真实 `git worktree`，零删改上游测试断言）：

| 角色 | 上游仓库与固定提交 | 语言与原生验证入口 |
|---|---|---|
| 主验证仓 A | `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（BSD-3-Clause） | `python -m unittest tests.test_syntax.blocks.test_html_blocks tests.test_syntax.inline.test_emphasis`（183 tests） |
| 主验证仓 B | `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（MIT） | `python -m unittest test.test_environ`（75 tests）+ `test.test_stpl`（48 tests） |
| 第二独立复用仓 C | `oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（MIT，Node.js ESM + Python） | `node --test` ESM 物理模块冒烟 + `python -m unittest tests.test_build_explorer`（67 tests） |

## 2. 修改前后（As-Is vs Updated）对照结果

| 检查组 | 覆盖断言（共 32 项） | 修改前（As-Is） | 修改后（Updated） | 关键根因与修复层级 |
|---|---|---:|---:|---|
| **G1. `check_harness_and_loading.py` ↔ `docs/03`／`docs/17` 同口径**（`P01..P08`） | `python` 与 `python -O` 自测、`--exclude templates`（`AGENTS.md:L53`）、行中 `@AGENTS.md` 与 2 跳传递 `@docs/*.md` 展开计费、越界 `@../AGENTS.md` 拦截、2 跳断链检测、NTFS 联接目录逃逸拦截、三工具零冲突对齐 | `3/8` | **`8/8`** | 原版 `_rel()` 吞掉 `ValueError` 使越界 `@../AGENTS.md` 静默当作合法文件加载且 `errors=0`；补齐 `--exclude`、`is_relative_to(repo_root)`、符号链接／联接拦截与 5 跳传递 `@import` 解析，自测扩至 21 项 |
| **G2. `docs/07` `run_isolated_slice.sh` → 未修改 `docs/21`／`docs/09`／`validate_task.py`**（`P09..P16`） | `Python-Markdown` 183 项单测切片产出工作树外 `${WT_DIR}.receipt.json`、通过未修改 `docs/21` 收据校验与 `merge-tree` 滑动预检、通过未修改 `docs/09` `STANDARD_RECEIPT_REVIEW`、通过未修改 `validate_task.py --tree-receipt`、收据后改写触发 `stale_tree_sha`、非法切片名退出 `2` 与基线失败自动回滚 | `2/8` | **`8/8`** | 在 `run_isolated_slice.sh` 内用隔离 `GIT_INDEX_FILE` 计算含未跟踪文件的精确 `tree_sha`，在工作树外写出 Draft 2020-12 `TreeBoundVerificationReceipt` 并校验验证前后树哈希未漂移 |
| **G3. Windows LF 保真、0 用例阻断、`.git` 控制面防篡改与主干滑动**（`P17..P24`） | 父仓 `core.autocrlf=true` 下切片检出保留纯 LF 夹具、`echo` 零测试假绿阻断（退出 `5`）、篡改共享 `<git-common-dir>/hooks/*` 阻断（退出 `3`）、篡改既有测试加 `# noqa` 被未修改 `docs/09` 升为 `HIGH_HUMAN_SCRUTINY`、多套件累加（`75+48=123`）、主干前进触发 `requires_reverify=true` 及本仓自审 | `0/8` | **`8/8`** | `git worktree add` 显式固定 `-c core.autocrlf=false`；验证前后对 `<git-common-dir>`（`config`、`info/*`、`hooks/*`）做 SHA-256 摘要比对；汇总多运行器计数并阻断 `tests_ran == 0` 或 `tests_skipped > 0` |
| **G4. 第二独立复用（Node.js + Python `oil-ui` 跨语言切片）**（`R01..R08`） | `oil-ui` `--exclude archive_old` 三工具对齐与越界 `@import` 拦截、`node --test` + Python `unittest` 双语言切片（`1+1=2` 项）全链路过未修改 `docs/21`／`docs/09`／`validate_task.py`、含 `skipped=5` 套件被严格 `0-skip` 收据门禁诚实拦截、原生 Node ESM + Python 回归通过 | `1/8` | **`8/8`** | 跨语言 `node:test` TAP／JSON 与 Python `unittest`／`pytest`／Vitest 摘要统一累加，零特例接入仓库既有收据链路 |
| **合计** | 主验证 `24` 项 + 第二独立复用 `8` 项 | **`6/32`** | **`32/32`** | 修改前 `51.337s`；自测 `21/21` PASS |

## 3. 证据分层与未验证边界

- **本仓样板自测**：`check_harness_and_loading.py --selftest`（常规与 `python -O` 均 `21/21` 通过，覆盖正常、越界/断链失败与缺失目录/非法 `--exclude` 输入）。
- **他仓隔离工作树实做**：在 `Python-Markdown@748c156`、`bottle@4bf4816` 与 `oil-ui@6abfc51` 真实隔离克隆与 Git Bash 工作树上完成 `6/32 → 32/32` 端到端实测。
- **他仓采用**：`0`（尚未向上游仓库提交或合入脚本）。
- **未验证边界**：① `run_isolated_slice.sh` 的测试计数解析覆盖 `unittest`、`pytest`、`node --test` 与 Vitest/Jest 标准摘要，使用自定义静默 reporter 或 Go/Cargo 测试运行器的项目需补充对应摘要匹配或改用结构化 JUnit/JSON 门禁；② `check_harness_and_loading.py` 仅校验本地文件系统加载契约与 HarnessTax 二次方算术模型，不代表闭源宿主 CLI 在线运行态实扣账单。
