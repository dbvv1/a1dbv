# 并行 Worktree 与双 Hook 串联实测（08 + 06）

**结论**：把[08 · 并行派发门禁](../08-multi-agent.md#6-操作手册从一个大任务到并行执行)的写范围计划与[06 · 跨宿主路径守卫与防伪 Stop Hook](../06-hooks-and-guardrails.md#跨宿主路径保护与防伪完成-hook-实战脚本兼容-claude-editwrite-与-codex-apply_patch)串联在多模块并行 `git worktree` 上时，原样指引仅通过 **2/10**（Task 1 `0/6`、Task 2 `2/4`，耗时 `4.30s`），暴露工作树越界写漏拦、运行时写范围断层、`.env.example` 误杀、`.cache/` 污染 `git status`、子目录 `cwd` 哈希与收据错位以及非 Git 目录 `rc=1` 失败放行 6 类问题。
**改法**：不新增独立检查器，直接回写 `docs/06-hooks-and-guardrails.md` 与 `docs/08-multi-agent.md` 实际读者入口；修改后两项任务在常规与 `python -O` 模式下均达到 **10/10**（`6.28s` / `6.04s`，0 返工）。
**证据口径**：本地临时多模块并行 `git worktree` + 独立 Python 3 子进程实测；**真实 Claude Code / Codex 实时宿主进程接入未验证，他仓采用 = 0，独立盲评未评（`UNREVIEWED`）**。

## 1. 串联实测暴露的 6 类跨指引缺陷与回写修复

| 缺陷类别 | 原样指引失败路径（Before） | 回写修复（After） |
| --- | --- | --- |
| 工作树越界写入 | Agent 在 `wt-api` 编辑 `../platform-repo/packages/auth/policy.py`，`guard_paths.py` 捕获 `ValueError` 后仍放行（`rc=0`） | 路径解析超出 `cwd` 工作树根目录直接阻断（`rc=2`，`outside workspace`） |
| `08` → `06` 写范围断层 | `08` 静态校验了 `api-slice` 仅可写 `packages/api/,tests/api/`，但运行时 `guard_paths.py` 放行 `apply_patch` 修改 `packages/auth/policy.py` | 支持可选环境变量 `GUARD_ALLOWED_WRITE_PREFIXES`，运行时按分配前缀拦截超范围写入 |
| `.env.example` 误杀 | `PROTECTED_BASENAMES` 的 `.env*` 把文档模板 `.env.example` 一并拦下（`rc=2`） | 显式豁免 `.env.example` / `.env.sample` / `.env.template`，仍严格阻断 `.env` / `.env.local` 等真实密钥文件 |
| `.cache/` 污染工作树 | `Stop Hook` 在工作树根写入 `.cache/last_verified_digest.json`，导致 `wt-api` 与 `wt-auth` 的 `git status --porcelain` 均出现 `?? .cache/` | 改由 `git rev-parse --git-dir` 定位每 worktree 专属 `.git/worktrees/<name>/ai_stop_receipt.json`，工作树零污染且并行天然隔离 |
| 子目录 `cwd` 错位 | 从 `packages/api` 子目录调用 `Stop Hook` 时，测试命令与 `ls-files` 未锚定仓根，既误报模块导入失败，又导致与仓根调用的 `stop_hook_active` 收据不同步 | 统一通过 `git rev-parse --show-toplevel` 锚定仓根计算全仓哈希并执行验证命令，所有子目录共享同一 worktree 收据 |
| 非 Git 目录失败放行 | 在非 Git 目录运行 `Stop Hook` 抛出未捕获 `CalledProcessError` Traceback（`rc=1`，Claude Code 视为非阻断放行） | 捕获 Git 异常输出简洁 stderr 并返回 `rc=2` 失败闭合 |

## 2. 双任务对照实测结果（2026-12-12）

实验直接从 `docs/06-hooks-and-guardrails.md` 与 `docs/08-multi-agent.md` 动态抽取代码块到仓库外临时目录，由独立子进程执行：

- **Task 1（多模块并行 `git worktree`：`wt-api` + `wt-auth`）**：先用 `verify_multi_agent_dispatch.py` 校验 2-Agent 派发计划，再在 `wt-api` / `wt-auth` 验证越界写阻断（`T1_1`）、`GUARD_ALLOWED_WRITE_PREFIXES` 运行时写范围（`T1_2`）、`.env.example` 放行 vs `.env.local` 阻断（`T1_3`）、`Stop Hook` 零 `git status` 污染（`T1_4`）、子目录 `packages/api` 检出兄弟目录未跟踪文件（`T1_5`）与双 worktree 收据隔离（`T1_6`）。
  - Before：`0/6`；After：`6/6`（常规与 `-O` 全通过）。
- **Task 2（边界验证）**：非 Git 目录失败闭合 `rc=2` 且无 Traceback（`T2_1`）、`stop_hook_active=true` 在相同失败哈希下防死循环放行（`T2_2`）、Windows 反斜杠路径穿越 `packages\api\..\..\secrets\prod.key` 阻断（`T2_3`）、畸形 JSON stdin 双 Hook 均返回 `rc=2`（`T2_4`）。
  - Before：`2/4`（`T2_1`、`T2_2` 失败）；After：`4/4`（常规与 `-O` 全通过）。
- **总计与耗时**：Before `2/10`（`4.295s`）→ After 常规 `10/10`（`6.283s`，0 返工）/ `-O` `10/10`（`6.035s`，0 返工）。

## 3. 适用边界与未验证声明

- **何时适用**：在多模块仓库使用并行 `git worktree` 并希望把 `08` 的静态 `write_paths` 分配真正落到运行时 PreToolUse 拦截与零污染 Stop 验收的团队。
- **何时不适用**：`guard_paths.py` 仅作路径层拦截，无法阻断 Bash 重定向或子进程隐蔽写文件，不能替代 OS/容器沙箱；符号链接穿透需由容器或操作系统权限兜底。
- **明确未验证**：真实 Claude Code / Codex 实时宿主进程调度、真实外部业务仓库采用（**他仓采用 = 0**）与独立模型盲评（**未评 `UNREVIEWED`**）。
