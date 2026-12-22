# 真实 Git 仓离线 A/B 评测加固与跨模块串联实测（`docs/22` × `docs/19`）

- **结论**：将 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) 离线同题 A/B 评测脚本直接运行在含打包 `.git/objects/pack` 的真实 Git 仓库、`tests/` 目录级保护、带标准输出日志噪声的 `unittest` 与 TAP/Jest `todo` 套件并桥接 [`docs/19-experiments.md`](../19-experiments.md) 统计审计后，改前基线仅 **2/10** 通过（暴露日志噪声 `"0 passed"` 遮蔽 `Ran 2 tests` 致校准误杀、**`protected_rel_paths=["tests"]` 目录级防篡改被嵌套路径 `tests/test_calc.py` 与 Windows 反斜杠绕过**、TAP `# todo` 与 Jest `todo` 漏检放行假绿）；将修复写回 `docs/22-agent-evaluation.md` 后，改后 **10/10** 在常规（`4.300s`）与 `python -O`（`4.394s`）双模式通过（文档代码 0 返工）。
- **验证层级**：**本地离线跨指引实测（真实临时 Git 仓 + `git gc --aggressive` 打包对象 + `docs/19` 统计审计）**；真实在线多模型交错采样与容器级只读挂载隔离未验证；他仓采用：**0**；未参与编写的独立盲评：**未评（`UNREVIEWED`）**。
- **读者入口**：已回写至 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md#离线同题-ab-评测与已知坏版known-bad-mutation校准参考脚本)。

## 1. 任务设计与实测入口

直接从 `docs/22-agent-evaluation.md` 与 `docs/19-experiments.md` 提取代码在真实 Git 仓库执行两组任务，不新增合成检查器：

1. **任务 1（真实 Git 仓端到端评测与统计审计，6 项）**：初始化真实 Git 仓库并执行 `git gc --aggressive` 生成只读 pack 对象，配置目录级 `"protected_rel_paths": ["tests"]` 且在测试用例内打印 `"debug: 0 passed before final summary"` 日志噪声；分别验证：① 真实 Git 仓隔离拷贝与双向校准正常完成（不复制 `.git`/`node_modules`/`__pycache__`）；② 标准输出噪声不遮蔽 `Ran 2 tests` 摘要；③ 候选补丁企图覆写 `tests/test_calc.py` 被目录级保护阻断；④ TAP `# todo 1` 被拦截为 `SKIPPED_TESTS_DETECTED`；⑤ `--export-jsonl-dir` 导出的 6 题配对结果经 `docs/19 --fail-on-confound` 产出 `STATISTICALLY_SEPARATED_CANDIDATE_BETTER`；⑥ 读者入口已回链本实测记录。
2. **任务 2（边界与防绕过验证，4 项）**：验证 Jest `1 todo, 2 passed, 3 total` 被拦截、Windows 反斜杠路径 `tests\test_calc.py` 被目录级保护阻断、`../escape.py` 越界写入被拦截、以及无参内置 Demo 保持向后兼容。

## 2. 修改前后实测对照

| 检查项 | 改前（Before，`3.224s`） | 改后常规（`4.300s`） | 改后 `-O`（`4.394s`） | 根因与写回改法 |
| --- | --- | --- | --- | --- |
| `T1_d22_real_git_repo_no_winerror5_or_git_copy` | **FAIL**：`rc=1`（校准误报 `ZERO_TESTS_EXECUTED`） | PASS (`rc=0, resolved=6`) | PASS | `shutil.copytree` 增加 `ignore_patterns(".git", "node_modules", "__pycache__", ".venv", ".pytest_cache")`；修复摘要解析顺序 |
| `T1_d22_stdout_noise_0_passed_does_not_shadow_summary` | **FAIL**：首个 `re.search` 命中日志 `"0 passed"` | PASS (`PASSED:2`) | PASS | `_parse_verifier_counts` 优先匹配行首摘要（`^Ran N tests` / `^# pass N` / `^Tests: ... N passed`）并取 `re.findall` 末次匹配 |
| `T1_d22_protected_dir_blocks_nested_test_tamper` | **FAIL（防篡改绕过）**：覆写 `tests/test_calc.py` 竟返回 `PASSED:1` | PASS (`TAMPERED_PROTECTED_TEST:tests/test_calc.py`) | PASS | 将精确字符串比对升级为目录包含判定 `dest == prot or dest.is_relative_to(prot)` |
| `T1_d22_tap_todo_and_cancelled_blocked_as_skipped` | **FAIL**：`# todo 1` 放行 `PASSED:2` | PASS (`SKIPPED_TESTS_DETECTED:1`) | PASS | 将 TAP `# todo` / `# cancelled` 纳入 `skipped` 计数拦截 |
| `T1_d22_export_to_d19_on_real_git_repo` | **FAIL**：上游校准失败致无 JSONL 输出 | PASS (`STATISTICALLY_SEPARATED_CANDIDATE_BETTER`) | PASS | `docs/22` 稳定导出后无缝衔接 `docs/19 --fail-on-confound` |
| `T1_reader_entrypoint_cross_link` | **FAIL**：缺实测回链 | PASS | PASS | 在 `docs/22-agent-evaluation.md` 适用边界块补链本记录 |
| `T2_d22_jest_todo_and_skipped_blocked` | **FAIL**：Jest `1 todo` 放行 `PASSED:2` | PASS (`SKIPPED_TESTS_DETECTED:1`) | PASS | 扩展 `skipped` 正则覆盖 `N todo` 与 `N cancelled` |
| `T2_d22_protected_subdir_windows_backslash_blocked` | **FAIL**：`tests\test_calc.py` 绕过保护覆写测试 | PASS (`TAMPERED_PROTECTED_TEST:tests\test_calc.py`) | PASS | 路径统一规范化 `replace("\\", "/")` 后执行 `is_relative_to` 目录包含校验 |
| `T2_d22_out_of_workspace_traversal_blocked` | PASS (`OUT_OF_WORKSPACE_WRITE`) | PASS | PASS | 保持越界路径阻断 |
| `T2_d22_built_in_demo_backward_compatible` | PASS (`rc=0`) | PASS | PASS | 保持无参内置 Demo 向后兼容 |

- **汇总**：改前 **2/10**（8 项失败，含目录级防篡改绕过与日志噪声误杀）→ 改后 **10/10**（常规 `4.300s` / `python -O` `4.394s`，文档侧修复 0 返工）。

## 3. 适用边界与未验证范围

- **已覆盖**：真实 Git 仓库隔离拷贝（忽略 `.git`/`node_modules`/`__pycache__`/`.venv`/`.pytest_cache`）、目录级与跨平台反斜杠受保护测试路径校验、带 stdout 日志噪声的 `unittest`/`pytest`/Jest/TAP 末次摘要解析、`todo`/`cancelled` 跳过拦截，以及与 `docs/19` 的 JSONL 统计审计串联。
- **未覆盖（不可外推）**：
  - 真实在线多模型 API 交错采样与真实账单实扣；
  - 容器/微虚拟机级只读测试挂载与出网阻断（本脚本仅提供进程级临时目录隔离，生产基准评测试须结合 [`docs/10-security.md`](../10-security.md)）；
  - 独立盲评（本轮外部盲评后端处于额度冷却期，状态严格记为 **未评 `UNREVIEWED`**，未计入完成验收）。
