# Stop Hook 收据、评审风险分流与双向 A/B 评测跨模块三仓实测（2026-12-17）

- **结论 1（`docs/06` Stop Hook 收据 Schema 与多套件计数对齐下游门禁）**：旧版 `docs/06-hooks-and-guardrails.md` `Stop` Hook 默认输出 6 字符 `env_fingerprint`（`py3.13`）及额外顶层键 `digest`/`exit_code`，被未修改的 `docs/21` 收据校验器（`invalid_env_fingerprint`）与 `scripts/validate_task.py --tree-receipt`（`unknown fields`）100% 拒收，且 `_parse_test_counts` 漏计第二测试套件并放行 `todo` 与前置 `0 skipped` 掩盖的上游跳过；统一 Schema、ANSI 剥离与全套件累加后 8 项主测与 3 项 Node 复用全通。
- **结论 2（`docs/09` 评审风险分流对齐工作树自定义队列、必需门禁与新抑制模式）**：旧版 `docs/09-review-and-quality.md` `score_diff_review_risk.py` 写死根目录 `pending_approvals.jsonl`、不支持 `--queue`/`--require-gate`、允许空 `checks: []` 收据冒充 `verified`，且漏扫测试体内 `pytest.skip()`/`self.skipTest()` 与 `with contextlib.suppress()` 静默吞错；修齐后与未修改的 `docs/20` 波次输出无缝衔接（主测 10/10 + 复用 3/3 通过）。
- **结论 3（`docs/22` 双向 A/B 评测保留隔离 Git Worktree 与跨套件累加）**：旧版 `docs/22-agent-evaluation.md` 在复制仓库时剥离 `.git`（导致依赖 `git diff` 或 `docs/09` 的复合验证器报 `not a git repository` 崩溃）且 `_parse_verifier_counts` 仅取单个匹配末尾值；改为自动挂载并强制回收分离 `git worktree`、跨套件累加计数后，三座外部开源仓总通过率由 **`3/32`** 升至 **`32/32`**。

## 1. 复现场景、未修改检验入口与受测仓库

围绕读者将 [06 Hooks 与护栏](../06-hooks-and-guardrails.md) 的完成门禁、[20 长程波次运行器](../20-codex-long-horizon.md) §7.3、[09 评审风险分流](../09-review-and-quality.md) §3.3 与 [22 Agent 离线双向 A/B 评测](../22-agent-evaluation.md) 串联使用时的真实路径，以**未参与本轮修改**的三套现有入口（`scripts/validate_task.py --tree-receipt`、`docs/20` `unattended_wave_runner.py`、`docs/21` `validate_receipt.py`）作为外部对账锚点，在原生 Windows（Python `3.13.5`、Node.js `v22.23.2`、Git `2.56.0.windows.1`）对三座外部公开仓库固定提交做前后实测：

1. **主测仓 A**：[`bottlepy/bottle@4bf4816`](https://github.com/bottlepy/bottle)（上游 `test.test_environ` 75 例 + 路由回归 2 例 = 77 例）。
2. **主测仓 B**：[`Python-Markdown/markdown@748c156`](https://github.com/Python-Markdown/markdown)（上游 `test_html_blocks` 134 例 + `test_emphasis` 49 例 = 183 例，及含上游跳过的 `test_headers` `skipped=2`）。
3. **二次独立复用仓 C**：`oil-ui@6abfc51`（Node.js `v22` 原生 `node --test` 多套件、`.todo` 用例与非 ASCII 新增文件审查）。

## 2. 修改前基线失败归因（`3/32`：主测 `3/24` + 二次复用 `0/8`，耗时 `33.16s`）

| 检查分组 | 旧版通过率 | 真实报错与根因 |
|---|---|---|
| **Group A / R1–R3：`docs/06` Stop Hook → 未修改 `docs/21` & `validate_task.py`**（11 项） | `0/11` | ① 默认 `env_fingerprint="py3.13"` 仅 6 字符（`<8`），`docs/21` 报 `invalid_env_fingerprint`（`rc=1`）；② 顶层多出 `digest`/`exit_code`，未修改的 `scripts/validate_task.py --tree-receipt` 报 `unknown fields`（`rc=2`）；③ 工作树内 `.wave/approvals.jsonl` 未纳入排除致 `stale_tree_sha`；④ `re.search` 丢弃第二套件（`77→75`、`183→134`、`5→2`）并放行 `todo` 与前置 `# skipped 0` 掩盖的上游 `skipped=2` |
| **Group B / R4–R6：未修改 `docs/20` 波次 → `docs/09` 评审风险分流**（13 项） | `1/13` | ① `_parse_cli` 不识别 `--queue` 与 `--require-gate` 并误传给 `git diff` 致 `rc=2`；子目录 `sub/pending_approvals.jsonl` 未排除致 `stale_tree_sha`；② 空 `checks: []` 仅凭 `exit_code: 0` 获 `verified`；③ `INLINE_SUPPRESS_RE` 漏配函数体内 `pytest.skip()`、`self.skipTest()` 与 `with contextlib.suppress()` |
| **Group C / R7–R8：`docs/22` 双向校准与多套件/Git 验证器**（8 项） | `2/8` | ① `shutil.copytree` 忽略 `.git`，导致调用 `git rev-parse`/`git diff`/`docs/09` 的复合验证器全部报 `exit status 128`；② `_parse_verifier_counts` 仅取 `matches[-1]` 后 `break`（`77→2`） |

## 3. 修复后复验与二次复用结果（`32/32` 全绿）

1. **`docs/06` Stop Hook 收据对齐**：默认 `env_fingerprint` 补齐平台后缀（如 `py3.13-win32`），导出标准 `TreeBoundVerificationReceipt` 字段并兼容历史缓存读取，支持 `STOP_QUEUE_PATH` 排除工作树内自定义队列文件，跨套件累加计数并拦截 `skipped/todo/cancelled`（`11/11` 通过）。
2. **`docs/09` 评审风险分流升级**：新增 `--queue <path>` 与可重复 `--require-gate <id>`，改用 `git ls-files -z` 无转义遍历未跟踪文件，拒绝空 `checks` 收据，并把测试体内动态 `pytest.skip`/`self.skipTest`/`t.skip` 与 `contextlib.suppress` 纳入高风险人工审查信号（`13/13` 通过）。
3. **`docs/22` Git Worktree 双向评测**：检测到带 `HEAD` 的 Git 仓库时自动采用 `git worktree add --detach` 并在 `finally` 中强制移除（`0` 残留 worktree，非 Git 目录保持 `copytree` 回退），同时跨套件累加 `pytest`/`unittest`/Jest/`node --test` 计数（`8/8` 通过）。

## 4. 证据分栏与未验证边界

- **样板自测**：`docs/22` 内置非 Git 双向校准自检演示（`C6`）及仓库既有 `tests/test_validate_task.py`、`tests/test_protect_paths.py`、`tests/test_template_portability.py`、`tests/test_check_repo.py` 全量回归。
- **他仓实做**：3 座外部开源仓库（`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-ui@6abfc51`）端到端跨模块对照 `3/32` → **`32/32`**，并回跑上一轮 Linked Worktree 波次套件保持 **`33/33`** 不退步。
- **他仓采用**：`0`（本仓知识库与门禁验证，未向上游仓库提交采用记录）。
- **独立盲评**：**未评**（本机评审后端仍处配额冷却窗口，仅报告已通过的机械与跨仓实测结果）。
- **适用与未验证边界**：轻量正则抑制扫描不覆盖跨行 AST 宏或 Go/Java/Rust 专属吞错语法；`docs/22` 分离 Worktree 模式不复制未纳入 Git 的本地 `node_modules` 二进制依赖；在线实时宿主多小时会话挂载仍待配额恢复后另核。
