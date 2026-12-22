# Linked Worktree 长程多门禁波次、批量签收队列与滑动主干重放三仓实测（2026-12-17）

- **结论 1（Linked Worktree 共享 Git 元数据盲区与多套件计数修复）**：在 `git worktree add` 子工作树中执行 `docs/20-codex-long-horizon.md` §7.3 波次运行器时，旧版仅指纹化 `--git-dir`，漏检 `--git-common-dir` 下的共享 `config`、`hooks/**` 与 `info/exclude`，且 `parse_gate_counts` 仅取首个正则命中并用非空 `[0]` 列表短路跳过统计；补齐双目录元数据指纹、全套件累加与多门禁 `--gate <id>=<cmd>` 后，双仓主测集从 **`0/25`** 升至 **`25/25`**。
- **结论 2（非阻塞授权队列先验后落盘与跨波次过期作废）**：旧版在运行门禁前就把 `deferred_actions` 追加进 `pending_approvals.jsonl`（导致失败尝试泄露未验证的 `git push` 动作，且工作树内自定义 `--queue-path` 触发 `halted_post_gate_mutation`）；改为全部门禁通过且测后 `tree_sha` 一致后再落盘，并在 `docs/21-agent-patterns.md` 收据校验器补齐 `--queue` 签收审计（自动作废旧 `tree_sha` 动作、按 `idempotency_key` 去重）。
- **结论 3（未提交波次收据直连滑动主干预检与 `scripts/validate_task.py --tree-receipt`）**：旧版 `docs/21` `precheck_sliding_replay` 缺少 CLI 入口且强制 `^{commit}`，无法接收未提交波次收据的 `(head_sha, tree_sha)`；补齐 `--merge-base` 树对象预检、`--end-of-options` 与 `scripts/validate_task.py --tree-receipt` 桥接后，在第三座外部 Node.js 仓 `oil-ui@6abfc51` 二次独立复用 **`8/8`** 一次通过（总计 **`0/33` → `33/33`**）。

## 1. 复现场景与受测仓库

围绕读者按 [20 长程与无人值守系统](../20-codex-long-horizon.md) §30 秒与 §7.2–7.3、[21 成熟开源 Agent 机制](../21-agent-patterns.md) §2 机制 ①/② 及 [长任务验收模板](../../templates/long-task/README.md) 在隔离 **linked `git worktree`** 中串联长程波次时的真实路径，在原生 Windows（Python `3.13.5`、Node.js `v22.23.2`、Git `2.56.0.windows.1`）对三座外部开源仓库固定提交做修改前后对照：

1. **主测仓 A**：[`Python-Markdown/markdown@748c156`](https://github.com/Python-Markdown/markdown)（上游原生 `unittest` 多模块：`tests.test_syntax.blocks.test_html_blocks` 134 例 + `tests.test_syntax.inline.test_emphasis` 49 例 = 183 例，及含上游跳过的 `tests.test_syntax.blocks.test_headers` `skipped=2`）。
2. **主测仓 B**：[`bottlepy/bottle@4bf4816`](https://github.com/bottlepy/bottle)（上游 `test.test_environ` 75 例 + 路由消费者冒烟 2 例 = 77 例）。
3. **二次独立复用仓 C**：`oil-ui@6abfc51`（Node.js `v22` 原生 `node --test` 多套件 TAP／spec 输出与跨波次队列签收）。

## 2. 修改前基线失败归因（`0/33`：主测 `0/25` + 二次复用 `0/8`）

| 检查分组 | 旧版实测表现 | 根因定位 |
|---|---|---|
| **G1 / R1：Linked Worktree 共享 Git 元数据守卫**（7 项） | `0/7`（全部误判 `status="verified"`，`rc=0`） | 子工作树的 `--git-dir` 指向 `.git/worktrees/<name>`，不含共享 `config` 与 `hooks/`；修改 `<common-dir>/hooks/pre-commit`、`git config` 或往 `info/exclude` 塞入隐藏文件均未被纳入哈希指纹 |
| **G2 / R3–R4：多套件计数与跳过零容忍 + 多门禁收据**（8 项） | `0/8`（183 例仅计 134、77 例仅计 75、Node 5 例仅计 2；前置 `0 skipped` 掩盖上游 `skipped=2` 获假绿放行） | `parse_gate_counts` 使用单次 `re.search` 丢弃后续套件计数，且 `if spec_skips:` 在命中 `[0]`（非空列表）时短路跳过 `pytest`/`unittest` 跳过匹配；CLI 仅支持单 `--gate-cmd` |
| **G3 / R2 / R5–R6：非阻塞授权队列隔离与收口签收**（8 项） | `0/8`（失败波次向队列泄露 2 条未验 `git push`；工作树内自定义 `--queue-path` 误触 `halted_post_gate_mutation`） | `run_wave` 在门禁执行前提前写入 `deferred_actions`，未将工作树内自定义 `--queue-path` 加入临时索引排除项，且 `docs/21` 缺少 `--queue` 过期 `tree_sha` 作废审计 |
| **G4 / R7：未提交波次收据的滑动主干预检**（5 项） | `0/5`（CLI 空跑 `rc=0`；传入 `tree_sha` 报 `expected commit type`；未拦 `--all` 选项注入） | `docs/21` `precheck_sliding_replay` 无 `__main__` 入口、未加 `--end-of-options`，且未用 `--merge-base=<head_sha>` 支持未提交波次的 Git Tree 对象 |
| **G5 / R8：`TreeBoundVerificationReceipt` 直连 `validate_task.py`**（5 项） | `0/5`（`rc=2` 参数不支持） | `scripts/validate_task.py` 仅校验手工 `report.json` schema，缺少针对波次树收据的 `--tree-receipt` 校验入口 |

## 3. 修复后跨模块复验结果（`33/33` 全绿）

1. **双目录 Git 元数据指纹（`docs/20`）**：`resolve_git_dirs` 同时解析 `--git-dir` 与 `--git-common-dir`，对两处 `config`、`config.worktree`、`hooks/**`、`info/exclude` 与 `info/attributes` 统一做 SHA-256 指纹核对，`7/7` 篡改与隐藏路径注入全部以 `halted_git_meta_tampered`（`rc=1`）阻断。
2. **多套件精确累加与多门禁收据（`docs/20` ↔ `docs/21`）**：`parse_gate_counts` 改为跨 `pytest`、`unittest`、`node --test` 全量 `re.findall` 累加；新增可重复 `--gate <id>=<cmd>` 输出多检查项 `TreeBoundVerificationReceipt`，`Python-Markdown`（183 例）、`bottle`（77 例）与 `oil-ui`（5 例）多套件与混合跳过拦截 `8/8` 通过。
3. **先过门禁再落盘与 `--queue` 批量签收（`docs/20` ↔ `docs/21`）**：失败尝试 `0` 队列泄露，工作树内自定义 `--queue-path` 自动同步排除不漂移 `tree_sha`，`validate_receipt.py --queue` 准确作废上一波次旧 `tree_sha` 动作并按 `idempotency_key` 去重（`8/8` 通过）。
4. **未提交树收据滑动重放与 `validate_task.py --tree-receipt`（`docs/21` ↔ `scripts/validate_task.py`）**：`precheck_sliding_replay` 支持 `--receipt` 读取 `(head_sha, tree_sha)` 做零工作树三路合并预检并拦截前导 `-` 引用（`5/5` 通过）；未修改调用方式的仓库主入口 `python scripts/validate_task.py --tree-receipt <spec.json> <receipt.json>` 覆盖通过、人工接管阻断、零测试／跳过拦截、漏门禁与保留 `checkpoints`/`workers`/`max_steps` 义务检查（`5/5` 跨仓实测 + `tests/test_validate_task.py` 单测全绿）。

## 4. 证据分栏与未验证边界

- **样板自测**：`tests/test_validate_task.py` 新增 `--tree-receipt` 正常、未完成（接管激活、跳过用例、漏门禁、规格已登记 `checkpoints`/`workers`/`max_steps`）与非法输入（布尔 `exit_code`、短指纹、坏 SHA）回归。
- **他仓实做**：3 座外部开源仓库（`Python-Markdown/markdown@748c156`、`bottlepy/bottle@4bf4816`、`oil-ui@6abfc51`）隔离 linked `git worktree` 端到端实测 `0/33` → **`33/33`**。
- **他仓采用**：`0`（本仓方法论与校验脚本验证，未向上游仓库提交采用记录）。
- **独立盲评**：**未评**（本机独立盲评后端处于周配额冷却窗口，本轮仅声明机械测试与跨仓复验已通过，待配额恢复后抽检）。
- **适用与未验证边界**：`parse_gate_counts` 仅覆盖 `pytest`、`unittest` 与 `node --test` 标准汇总行，不覆盖无标准计数格式的自定义构建脚本；本轮未测 Git 子模块移除、`core.ignorecase=true` 纯大小写重命名及跨多小时在线 LLM 连续调度。
