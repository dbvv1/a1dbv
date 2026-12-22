# 多 Agent 派发写域导出、路径守卫只读拦截与子分支交接回执跨模块三仓实测（2026-12-17）

**结论 1（`docs/08` 派发门禁补齐控制面默认拦截与 `--task-scope` 写集导出）**：旧版 `docs/08-multi-agent.md` `verify_multi_agent_dispatch.py` 在计划省略 `protected_paths` 时默认为空数组，误放行 `.codex/config.toml`、`.claude/settings.json`、`.github/workflows/ci.yml`、`.env.production` 与 `AGENTS.md`，且缺少向 `docs/06` 导出单任务写集与只读哨兵的 CLI 入口；补齐内置控制面保护与 `--task-scope <task_id>`（空写集输出 `__READ_ONLY__`）后全数阻断越权计划并零手工拼接下传。
**结论 2（`docs/06` 路径守卫封堵只读子代理写入、`MultiEdit`/控制面新入口与 Unicode NFC/NFD 失配）**：旧版 `docs/06-hooks-and-guardrails.md` `guard_paths.py` 未识别只读哨兵与 `GUARD_READ_ONLY=1`（导致只读子代理可写入 `__read_only__/*` 或在空环境变量下改任意文件），漏提取 `MultiEdit` 的 `edits[]` 与 `target_file`，漏拦 `.claude/commands/*`、`.cursorrules`、`.cursor/*`、`.gemini/*`、`.github/copilot-instructions.md` 与仓内目录联接点，且未做 NFC/NFD 规范化导致与 `docs/08` 写域失配；逐项对齐后 `8/8`（含 Node.js `oil-ui` 复用）全通。
**结论 3（`docs/decisions/long-tasks.md` 交接回执打通已提交子分支、`--plan` 写域锚定与 `--tree-receipt` 防跳测核验）**：旧版 `verify_handover_receipt.py` 仅比对未提交工作树与 `HEAD^{tree}`（子分支提交后报 `rc=3`，或用 `--allow-unchanged` 时漏检未改动冒充产物与夹带提交），未按父级 `--plan` 校验子代理自报 `deliverables`，放过 `.claude/settings.json` 与 NTFS 联接点，且无法绑定 `TreeBoundVerificationReceipt` 拦截跳测/过期收据；修复后经**未修改**的 `docs/06` `stop_verify.py`、`scripts/check_execution_snapshot.py`、`scripts/validate_task.py --tree-receipt` 与 `docs/09` 在三座开源仓对账达 **`9/32` → `32/32` 通过**。

## 1. 跨模块读者任务与三仓实验对象

围绕主线 Agent 按 [08 · 多 Agent §12](../08-multi-agent.md#multi-agent-dispatch-gate) 静态校验并行 DAG 并向子工作树下发写域 → 运行时由 [06 · 路径守卫与 Stop Hook](../06-hooks-and-guardrails.md#跨宿主路径保护与防伪完成-hook-实战脚本兼容-claude-editwrite-与-codex-apply_patch) 强约束写入并产出树绑定测试收据 → 主线用 [长任务决策页 · 交接回执校验](../decisions/long-tasks.md#子代理分派决策树与落盘回执完整性校验) 接收各子分支产物 → 交由**未参与修改**的 `scripts/check_execution_snapshot.py`、`scripts/validate_task.py --tree-receipt` 与 [09 §3.3 评审风险分流器](../09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 完成游离整合树验收的完整链路，在三座外部开源仓隔离 `git worktree` 上执行改前/改后对照：

- **主测组（24 项）**：[`Python-Markdown/markdown@748c156`](https://github.com/Python-Markdown/markdown)（多套件 `test_html_blocks` + `test_emphasis` `183` 项有效测试 vs `test_headers` `OK (skipped=2)` 假绿陷阱、NFC/NFD 路径与越域自报 `markdown/core.py`）与 [`bottlepy/bottle@4bf4816`](https://github.com/bottlepy/bottle)（只读侦察单元 + 双并行已提交子分支 `77` 项单测 → 游离整合树合入 `79` 项单测）。
- **跨语言独立复用组（8 项）**：`oil-ui@6abfc51`（Node.js `v22.23.2` 双并行 ESM 子分支 + `import.meta.resolve` 归属核验 + `node --test` `2 + 3 = 5` 项测试）。

## 2. 改前失败基线与改后复验对照（`9/32` → `32/32`）

| 检查分组 | 改前通过率 | 改前按原指南运行的真实失效根因 | 改后通过率 |
| :--- | :---: | :--- | :---: |
| **Group A：`docs/08` 派发计划 → `docs/06` `guard_paths.py`**（`A1`–`A8`） | `2/8` | ① `docs/08` 省略 `protected_paths` 时对 `.codex/config.toml`、`.claude/settings.json`、`.github/workflows/ci.yml`、`.env.production`、`AGENTS.md` 全部返回 `rc=0`，且无 `--task-scope` 导出入口；② `guard_paths.py` 未实现 `__READ_ONLY__` / `GUARD_READ_ONLY=1` 零写硬拦截，漏检 `MultiEdit` `edits[]` / `target_file` 及 `.claude/commands/*`、`.cursorrules`、`.cursor/*`、`.gemini/*`、`.github/copilot-instructions.md`，且未做 Unicode NFC/NFD 折叠导致 `cafe\u0301.md` 被误拦 | **`8/8`** |
| **Group B：`docs/decisions/long-tasks.md` 交接回执校验**（`B1`–`B10`） | `1/10` | ① 子工作树按 §4 提交到独立分支后相对派发 `base_tree` 报 `rc=3`（或改用 `--allow-unchanged` 后漏检未改动冒充文件与夹带提交）；② 未绑定 `--plan` 校验分配写域，子代理将越界修改写入 `deliverables` 即可自授权过关；③ 放行 `.claude/settings.json` 控制面夹带与 NTFS 联接点路径（`rc=0`）；④ 缺 `--tree-receipt` 校验，无法拦截 `skipped=2` 或测后二次改文件的过期收据，且把 `pending_approvals.jsonl` 误判为脏改动 | **`10/10`** |
| **Group C：`bottle@4bf4816` 双分支并行整合 → 未修改下游三门禁**（`C1`–`C6`） | `3/6` | 因上游缺少 `--task-scope` 只读哨兵与已提交分支 `--allow-committed` / `--plan` / `--tree-receipt` 交接校验，在派发导出、运行时只读阻断与子分支回执签收三步中断；游离整合树经未改 `stop_verify.py`、`check_execution_snapshot.py`、`validate_task.py --tree-receipt`（`79` 项测试）与 `docs/09` 在改后全链贯通 | **`6/6`** |
| **Reuse Group：`oil-ui@6abfc51` Node.js ESM 双分支并行整合**（`R1`–`R8`） | `3/8` | 同步复现 `.claude/commands/*` 与 `.cursorrules` 漏拦、`MultiEdit` 越域绕过、自报 `scripts/build_explorer.py` 越权交付、测后二次修改 `stale_tree_sha` 漏检及已提交 ESM 分支回执拒收；修复后双分支合入通过 `import.meta.resolve` 归属断言与 `5` 项 `node --test` | **`8/8`** |
| **总计** | **`9/32`**（`40.216s`） | — | **`32/32`** |

## 3. 证据分级与未验证边界

- **样板自测**：`docs/08` 内置 `--selftest` 全部 DAG/预算/NFC-NFD/大小写回归（`A1`）及仓库既有 `tests/test_execution_snapshot.py`、`tests/test_validate_task.py`、`tests/test_validate_relay.py`、`tests/test_protect_paths.py`、`tests/test_template_portability.py`、`tests/test_check_repo.py` 全量单测。
- **他仓实做**：在 `Python-Markdown/markdown@748c156`、`bottlepy/bottle@4bf4816` 与 `oil-ui@6abfc51` 隔离关联工作树上完成改前 `9/32` → 改后 `32/32` 跨模块实跑（下游 `docs/06` `stop_verify.py`、`scripts/check_execution_snapshot.py`、`scripts/validate_task.py`、`docs/09` 全程零修改）。
- **他仓采用**：`0`。
- **独立盲评与未验证边界**：受本地 CLI 每周 `429` 配额冷却限制，独立盲评标为**未评**；3+ 分支并发合并冲突自动消解、真实多模型在线并发会话墙钟加速比与容器/MicroVM 级文件系统硬隔离标为**未验证**。
