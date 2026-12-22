# 异步就绪度与交接门禁跨模块真实任务对照试跑（2026-12-12）

**结论**：顺着读者实际入口 [`docs/18-team-adoption.md`](../18-team-adoption.md) 与 [`docs/00-state-of-ai-coding.md`](../00-state-of-ai-coding.md) 串联调用 [`experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py) 完成两项本地真实对照任务后，改前实测 **2/10 通过（1.186s）**，暴露 7 处真实误报/漏报缺陷；定向修补并将有效边界写回两处读者入口后，改后实测 **10/10 通过（normal 0.866s / `-O` 0.878s）**，脚本自测扩充至 **18/18（normal 与 `-O` 均通过）**。

**诚实边界（分开记录）**：本记录仅构成**本仓跨模块离线实测 + 样板回归**；**真实云端异步 Agent 在线 PR 合并率与团队长期评审耗时净降幅仍为「未验证」**，**外部他仓采用数 = 0**，**未参与编写的独立盲审状态 = 未评（`UNREVIEWED`，外部盲审后端配额冷却中）**。

## 1. 试跑设计与读者实际入口

- **实际读者入口链路**：
  1. 团队治理入口：[`docs/18-team-adoption.md`](../18-team-adoption.md) 第 7 节第 5 条（异步 Agent 证据先导交接与堵死 Bot 自批漏洞）
  2. 全景就绪度入口：[`docs/00-state-of-ai-coding.md`](../00-state-of-ai-coding.md) 第 5 节异步就绪度补核
  3. 对应可执行脚本：[`experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py)（纯 Python 3 标准库，无新增合成检查器）
- **任务 1（主跨模块真实链路）**：对本仓库根目录执行 `--check-repo`，对含官方 VS Code / Claude Code `.mcp.json`（`${input:github_token}` 与 `${env:OPENAI_API_KEY}`）的多文件工程执行 `--check-repo`，并结合 `docs/07` 风格 glob `protected_paths`（`auth/**`、`.github/workflows/**`、`*.lock`）执行 `--check-handoff`，同时核对两处读者入口是否写回边界与试跑链接。
- **任务 2（第二个真实边界验证 · 失败闭环绕过矩阵）**：验证 `auth/**` glob 越界、`src/../auth/login.py` 相对路径穿越绕过、Python `bool` 继承 `int`（`exit_code: true/false`、`tests_run: true`、`changed_lines: false`、`changed_files_count: false`）、静默跳过测试（`tests_run: 10, tests_skipped: 9` 且无 `allow_skipped_reason`）、交互式 `vitest --ui` 检测，以及 `requester == approver` 与 `required_approvals < 2` 同时违规时不互相遮蔽。

## 2. 改前 vs 改后实测对照

| 检验项 | 所属任务 | 改前结果 | 改前失败路径（真实根因） | 改后结果（normal / `-O`） |
|---|---|---|---|---|
| `t1_a1dbv_core_repo_readiness` | 任务 1 | PASS | 无（本仓根目录通过） | PASS / PASS |
| `t1_official_mcp_placeholders_pass` | 任务 1 | **FAIL** | `ENV_PLACEHOLDER_RE` 拒绝冒号，官方 `${input:...}`/`${env:...}` 误报 `REPO_CREDENTIAL_EXPOSURE` | PASS / PASS |
| `t1_glob_protected_paths_clean_handoff` | 任务 1 | PASS | 无（正常改动文件不命中保护边界） | PASS / PASS |
| `t1_reader_docs_cross_linked` | 任务 1 | **FAIL** | `docs/18` 与 `docs/00` 尚未写回实测边界与试跑链接 | PASS / PASS |
| `t2_glob_protected_paths_violation_blocked` | 任务 2 | **FAIL** | `_path_matches_protected` 仅做字面前缀匹配，`auth/oauth/token.py` 绕过 `auth/**` 误放行 | PASS / PASS |
| `t2_path_traversal_protected_bypass_blocked` | 任务 2 | **FAIL** | 未做 `posixpath.normpath` 规范化，`src/../auth/login.py` 绕过 `auth/` 误放行 | PASS / PASS |
| `t2_bool_is_int_bypass_blocked` | 任务 2 | **FAIL** | Python `isinstance(True, int)` 为真，`bool` 冒充 `exit_code`/`tests_run`/`changed_lines` 全线误放行 | PASS / PASS |
| `t2_tests_skipped_silent_bypass_blocked` | 任务 2 | **FAIL** | `post_fix_checks` 忽略 `tests_skipped`，10 跑 9 跳静默误放行 | PASS / PASS |
| `t2_vitest_ui_interactive_blocked` | 任务 2 | **FAIL** | `INTERACTIVE_TEST_RE` 仅匹配行尾 `vitest`，漏报 `vitest --ui` / `vitest --port` | PASS / PASS |
| `t2_dual_bot_approval_violations_reported` | 任务 2 | **FAIL** | `elif` 遮蔽导致自批与 `required_approvals < 2` 同发时仅报 1 条（`vcount=1`） | PASS / PASS（`vcount=2`） |

## 3. 返工、用时与回归统计

- **改前基线**：`2/10 PASS`，总耗时 `1.186s`；定位到 7 处真实代码/规则缺陷（另顺手补齐损坏 `package.json` 不再静默跳过）。
- **返工次数**：脚本单次原子修复 + 两处读者入口同步更新，改后一次跑绿，**0 次额外返工**。
- **改后实测**：normal 模式 `10/10 PASS`（`0.866s`），`-O` 模式 `10/10 PASS`（`0.878s`）。
- **脚本回归自测**：`experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --selftest` 由 `12/12` 扩至 **`18/18 PASS`**（新增 `t13`–`t18` 覆盖全部真实边界；normal `400ms`、`-O` `441ms`，零 `assert` 依赖；结果已同步写回 `experiments/async-agent-readiness-gate/results.json`）。

## 4. 适用边界与仍未验证项

- **适用**：需要批量检查多仓库异步 Agent 就绪度（锁文件/快照、非交互测试入口、`AGENTS.md <= 16 KiB`、`.mcp.json` 与 `.env` 凭据占位符）及结构化 PR 交接包的团队。
- **不适用**：已有成熟分支保护、CI 测试门禁与人工 PR 清单的小团队不必额外挂载离线脚本；跨仓库符号链接逃逸（`os.path.realpath` 级真实磁盘解析）不在纯 JSON 交接包静态字符串规范化范围内。
- **未验证与未评说明**：
  - 真实云端异步平台（Devin / Claude Code Cloud / Codex Cloud 等）在线实跑合并率与团队评审耗时净降幅：**未验证**。
  - 外部他仓采用与反馈：**0**（仅本仓验证）。
  - 未参与编写的独立盲审：**未评（`UNREVIEWED`）**，待外部盲审后端配额恢复后补验。
