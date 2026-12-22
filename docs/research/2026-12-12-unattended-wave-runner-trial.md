# 2026-12-12 `docs/20-codex-long-horizon.md` §7.3 无人值守波次运行器实测与跨平台加固

**结论（前三行）**：
- 直接提取 `docs/20-codex-long-horizon.md` §7.3 原样脚本 `unattended_wave_runner.py` 在原生 Windows 隔离真实 Git 仓库实测 6 组场景为 **0/6 通过**（硬编码 `["/bin/bash", "-c", ...]` 致全量波次直接抛出 `FileNotFoundError: [WinError 2]`，非 Git 目录抛未捕获 `CalledProcessError` 返回 `rc=1`；代码审计同时暴露 `Ran 1 test` 单数漏匹配、`skipped` 伪绿放行、测后 `tree_sha` 未复核及越权波次污染 `pending_approvals.jsonl`）。
- 改写并写回实际读者入口 `docs/20-codex-long-horizon.md` §7.3 后，直提脚本在隔离 Git 仓库实测 **套件 A 6/6 + 套件 B 4/4（含 `python -O`）全通**；首轮复测还真实捕获了无 `.gitignore` 仓库运行 `unittest` 写入 `__pycache__` 触发误报 `halted_post_gate_mutation` 的现场问题，并通过注入 `PYTHONDONTWRITEBYTECODE=1` 与排除 `*__pycache__*` 完成返工闭环。
- **证据分层与未验证边界**：本轮为**原生 Windows 隔离真实 Git 仓库直提实测**，**他仓采用 = 0**，**独立第三方盲评未评（`UNREVIEWED`）**；真实在线 LLM 多波次长跑与 Linux 容器实跑标为**未验证**。

## 1. 实际读者入口与验证方法

- **读者入口**：[`docs/20-codex-long-horizon.md`](../20-codex-long-horizon.md#73-可直接运行的参考实现unattended_wave_runnerpy跨平台加固版) §7.3。
- **遵循条款**：`AGENTS.md:L15`（默认先装、先试，再写）与 `AGENTS.md:L55`（正常情况、失败和缺失输入都要测）。
- **复现方式**：不新建合成检查器，直接正则提取 §7.3 代码块，在 `tempfile.TemporaryDirectory` 下初始化真实 Git 仓库并运行真实 `git` 与 `python -m unittest` 子进程，记录修改前后结果、返工与耗时。

## 2. 修改前 vs 修改后实测对照（套件 A：6 场景）

| 场景 | 输入与真实 Git 仓状态 | 修改前（原样提取） | 修改后（写回 §7.3 重提） | 改后耗时 |
| --- | --- | --- | --- | --- |
| S1 正常 2 测波次 + 延迟队列 | 代理改 `app.py` 并输出 `cost_usd=0.15` 与 `deferred_actions`，`unittest` 2 测通过 | **FAIL**（`rc=1`，`FileNotFoundError: [WinError 2]`，658.2ms） | **PASS**（`rc=0`，`status="verified"`，`passed_tests=2`，`skipped_tests=0`，签发 `verified_tree_sha` 且写入 `pending_approvals.jsonl`） | 1706.3ms |
| S2 单数 1 测 `unittest`（`-O`） | `unittest` 输出 `Ran 1 test`（单数无 `s`） | **FAIL**（Windows 崩 `/bin/bash`；且原正则 `Ran\s+(\d+)\s+tests` 漏匹配单数） | **PASS**（`python -O` 下 `rc=0`，`passed_tests=1`） | 1768.2ms |
| S3 `skipped` 伪绿拦截 | 含 `@unittest.skip` 的测试套件返回 `exit 0` | **FAIL**（Windows 崩 `/bin/bash`；且原逻辑未检 `skipped`） | **PASS**（`rc=1`，`skipped_tests=1`，触发 `halted_same_error` 且 `verified_tree_sha=null`） | 1949.8ms |
| S4 改锁面 + 延迟动作防污染 | 代理修改 `tests/locked/test_core.py` 并带 `deferred_actions` | **FAIL**（Windows 崩 `/bin/bash`；且原代码先写队列再查锁面） | **PASS**（`rc=1`，`halted_diff_or_locked_surface` 且 `pending_approvals.jsonl` 未生成） | 1213.1ms |
| S5 同错指纹熔断 | 连续 2 次相同 `AssertionError` 门禁失败 | **FAIL**（Windows 崩 `/bin/bash`） | **PASS**（`rc=1`，`halted_same_error:764ae44471ad6f15`，`spent_usd=0.1` 仅跑 2 次即熔断） | 1903.1ms |
| S6 非 Git 目录 | 传入未初始化 Git 的空目录 | **FAIL**（`rc=1`，未捕获 `CalledProcessError` Traceback，202.5ms） | **PASS**（`rc=2`，清晰 `Error: Not a valid Git repo with HEAD commit`，无 Traceback） | 188.5ms |

## 3. 第二任务边界验证（套件 B：4 场景）

1. **B1 测后文件篡改（TOCTOU 拦截）**：`gate_cmd` 运行期间写入 `stray.txt` 并打印 `Ran 1 test / OK` -> `rc=1`，`status="halted_post_gate_mutation"`，`verified_tree_sha=null`（1676.2ms）。
2. **B2 畸形 `{not valid json` 代理输出容错**：代理打印非 JSON `{` 开头日志 -> 安全回退 `{}` 不崩溃，正常验证通过（`rc=0`，1846.9ms）。
3. **B3 超预算熔断**：单次 `cost_usd=2.5 > --max-usd 1.0` -> 立即 `rc=1`，`status="halted_budget"`（1895.8ms）。
4. **B4 非法 CLI 参数**：`--max-usd -1` 与 `--min-tests 0` -> 均返回 `rc=2` 且无 Traceback。

## 4. 返工记录与适用边界

- **返工**：首次改写后在无 `.gitignore` 的隔离 Git 仓跑 S1 时，`unittest` 生成 `__pycache__/*.pyc` 导致 `post_tree != cand_tree` 误触 `halted_post_gate_mutation`（`9ef0d390 -> c8b25806`）。已在 `CLEAN_ENV` 注入 `PYTHONDONTWRITEBYTECODE=1` 并在 `git add -A` 排除 `:(exclude)*__pycache__*`，复测 S1 通过且 B1 真实 `stray.txt` 篡改仍 100% 拦截。
- **适用边界**：要求 `gate_cmd` 输出包含 `N passed` 或 `Ran N test(s)` 测试计数；不含此类格式的自定义构建脚本需自行扩展 `parse_gate_counts`。
- **未验证项**：真实在线 LLM 多波次运行、Linux/macOS 实机复跑、外部第三方仓库直接采纳（当前为 `0`）与独立盲评（外部通道额度冷却，标为**未评 `UNREVIEWED`**）。
