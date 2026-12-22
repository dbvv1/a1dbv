# 跨会话记忆腐化门禁跨模块真实任务对照试跑（2026-12-12）

**结论**：沿着读者实际入口 [`docs/03-context-engineering.md`](../03-context-engineering.md) 与 [`docs/17-troubleshooting.md`](../17-troubleshooting.md) 串联既有门禁 [`experiments/agent-memory-rot-gate/check_memory_rot_gate.py`](../../experiments/agent-memory-rot-gate/check_memory_rot_gate.py) 执行两项本地真实任务，改前实测 **4/10 通过（1.093s）**，暴露 5 处真实误报/漏报与 1 处读者入口未写回缺口；定向修复并写回两处读者入口后，改后实测 **10/10 通过（normal 1.115s / `-O` 1.019s，0 次额外返工）**，内置自测扩至 **19/19（normal 与 `-O` 双绿）**。

**诚实边界（分开记录）**：本记录仅构成**本仓跨模块离线实测 + 样板回归**；**长周期多模型线上自动记忆准确率与真实团队会话回归成本仍为「未验证」**，**外部他仓采用数 = 0**，**未参与编写的独立盲审状态 = 未评（`UNREVIEWED`，外部盲审后端配额冷却中）**。

## 1. 读者实际入口与两项对照任务

- **实际读者入口链路**：
  1. 上下文工程入口：[`docs/03-context-engineering.md`](../03-context-engineering.md) 第 4.8 节（跨会话记忆腐化、200 行/25KB 静默截断与三层分工）
  2. 排错入口：[`docs/17-troubleshooting.md`](../17-troubleshooting.md) 第 2.15 节（跨会话记忆静默截断与规则污染排查）
  3. 对应可执行脚本：[`experiments/agent-memory-rot-gate/check_memory_rot_gate.py`](../../experiments/agent-memory-rot-gate/check_memory_rot_gate.py)（纯 Python 3 标准库，无新增合成检查器）
- **任务 1（主跨模块真实链路）**：运行门禁自检，并构造锚定本仓真实文件（`docs/03-context-engineering.md`、`docs/17-troubleshooting.md`、`scripts/check_repo.py`）的多文件记忆目录（含围栏 Markdown 示例块与同一路径上的不同工具约定），验证真实存在路径零误报、已删除路径 `scripts/deleted_legacy_checker.py` 命中 `MEMORY_STALE_WORKSPACE_PATH`，以及两处读者入口写回完整。
- **任务 2（第二个真实边界验证 · 安全与误报矩阵）**：验证带 `Example` / `<team>` 字样行上的真实 GitHub Token 不被整行跳过、围栏代码块内的真实 Anthropic Key 仍被拦截、主题 `.md` 文件内部的死链被捕获、共享路径 token 不触发假冲突、真实中英文规则冲突仍被拦截，以及 `--max-lines 0` 返回退出码 `2`。

## 2. 改前 vs 改后实测对照

| 检验项 | 所属任务 | 改前结果 | 改前失败路径（真实根因） | 改后结果（normal / `-O`） |
|---|---|---|---|---|
| `t1_gate_selftest_passes` | 任务 1 | PASS | 原 14/14 样板自测通过 | PASS（19/19）/ PASS（19/19） |
| `t1_real_a1dbv_memory_pack_zero_fp` | 任务 1 | **FAIL** | 围栏代码块示例与共享路径 token 同时触发 `MEMORY_RULE_CONTRADICTION` 与 `MEMORY_STALE_WORKSPACE_PATH` 误报 | PASS / PASS |
| `t1_real_a1dbv_stale_path_caught` | 任务 1 | PASS | 已删除路径正常触发 `MEMORY_STALE_WORKSPACE_PATH` | PASS / PASS |
| `t1_reader_docs_cross_linked` | 任务 1 | **FAIL** | `docs/03` 与 `docs/17` 尚未写回实测边界与试跑链接 | PASS / PASS |
| `t2_secret_on_example_line_caught` | 任务 2 | **FAIL** | `PLACEHOLDER_IGNORE_RE.search(line)` 整行豁免，含 `Example`/`<team>` 的行直接绕过真实 `ghp_` Token 检测 | PASS / PASS |
| `t2_secret_inside_code_fence_caught` | 任务 2 | PASS | 围栏代码块内真实密钥正常拦截 | PASS / PASS |
| `t2_dead_link_in_topic_file_caught` | 任务 2 | **FAIL** | 死链检查只扫描 `MEMORY.md`，主题文件 `topic.md` 内死链完全漏检 | PASS / PASS |
| `t2_shared_context_token_no_fp_contradiction` | 任务 2 | **FAIL** | 规则冲突把整行所有反引号 token 绑定极性，导致 `scripts/check_repo.py` 被误判冲突 | PASS / PASS |
| `t2_real_rule_contradiction_caught` | 任务 2 | PASS | 真实 `pnpm` 正反指令冲突正常捕获 | PASS / PASS |
| `t2_invalid_max_lines_cli_exit2` | 任务 2 | **FAIL** | 未校验 `--max-lines <= 0`，返回退出码 `1` 而非参数错误 `2` | PASS / PASS（`rc=2`） |

## 3. 返工、用时与回归统计

- **改前基线**：`4/10 PASS`（`1.093s`），复现 5 处真实代码缺陷。
- **返工次数**：脚本单次原子修复 + 两处读者入口同步写回，改后一次通过，**0 次额外返工**。
- **改后实测**：normal 模式 `10/10 PASS`（`1.115s`），`-O` 模式 `10/10 PASS`（`1.019s`）。
- **脚本回归自测**：`experiments/agent-memory-rot-gate/check_memory_rot_gate.py --selftest` 由 `14/14` 扩至 **`19/19 PASS`**（新增 `T15`–`T19`；normal `476ms`、`-O` `491ms`，零 `assert` 依赖）。

## 4. 适用边界与仍未验证项

- **适用**：维护多主题 `.md` 自动记忆目录（含围栏代码片段与工作区路径引用）且希望定期自动生成修剪清单的开发者。
- **不适用**：仅维护单份 `<50` 行 `MEMORY.md` 时直接人工修剪即可；不带反引号的自然语言隐含语义冲突（如不写 `` `pnpm` `` 而写“用更快的那个包管理器”）不在离线正则门禁覆盖范围内。
- **未验证与未评说明**：
  - 长周期多模型线上自动记忆准确率与向量库/Markdown 索引同题配对胜负：**未验证**。
  - 外部他仓采用与反馈：**0**（仅本仓验证）。
  - 未参与编写的独立盲审：**未评（`UNREVIEWED`）**，待外部盲审后端配额恢复后补验。
