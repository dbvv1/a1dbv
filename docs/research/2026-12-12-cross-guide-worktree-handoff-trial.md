# 跨指引隔离工作树端到端交接实测（07 + 17 + 09）

**结论**：把本仓三篇高频读者指引——[07 · 隔离 Worktree 切片脚本](../07-workflows.md#端到端闭环图谱与隔离-worktree-垂直切片验证脚本)、[17 · 一键离线排障](../17-troubleshooting.md#一键离线排障60-秒揪出静默截断超限头部与通配符权限漏洞)与[09 · Diff 风险分级](../09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手)——串联在多模块真实 Git worktree 任务上时，原样指引仅通过 **2/10**（Task 1 `0/6`、Task 2 `2/4`，耗时 `9.70s`），暴露 6 类跨文档交接断层。
**改法**：不新增独立检查器，直接把机读交接键与失败快照、嵌套子模块预算/相对 `@import`/worktree 本地配置告警，以及 `--repo` / `--worktree` 未跟踪新文件扫描回写到三篇实际读者入口；修改后两项跨模块任务在常规与 `python -O` 模式下均达到 **10/10**（`8.74s` / `8.24s`，0 返工）。
**证据口径**：本地临时多模块 Git worktree + 原生 Windows Git Bash / Python 3 实测；**真实外部 CLI 宿主（Claude Code / Codex）在线多轮会话未验证，他仓采用 = 0，独立盲评未评（`UNREVIEWED`）**。

## 1. 为什么单点通过仍会在跨指引交接时失败

此前 24 个读者入口均已完成单脚本隔离验证，但真实开发者执行长程跨模块任务时，会按顺序把三篇指南串成一条链路：先按 `07` 开隔离 worktree 跑基线与 Agent 改动，再按 `17` 排查 worktree 配置异常，最后按 `09` 在合入前做 Diff 风险分流。实跑后暴露了单点测试覆盖不到的交接断层：

| 交接环节 | 原样指引失败路径（Before） | 根因 | 回写修复（After） |
| --- | --- | --- | --- |
| `07` → 下游脚本 | 仅输出人读字符串与 10 位截断 SHA；`verify` 失败时 `set -e` 立即中断，跳过 `diff --stat` 与 `status --short` | `cleanup_on_exit` 未在非零退出时输出改动快照，且缺机读键值 | 在保留 worktree 时统一输出 `SLICE_WT_DIR` / `SLICE_BRANCH` / `SLICE_BASE_SHA` / `SLICE_PHASE` / `SLICE_RC`，`agent`/`verify` 失败时补打 `diff --stat` 与 `status --short` |
| `07` → `17`（多模块与 worktree） | 漏报 `packages/auth/AGENTS.md`（>32 KiB）及其 `@missing-policy.md`；对 `.claude/CLAUDE.md` 中有效相对引用 `@local-guide.md` 误报断链；未提醒主仓 gitignored `.claude/settings.local.json` 未随 worktree 带入 | 只查根部 5 个固定路径、仅按 `root / imp` 解析 `@import`、未解析 `.git` worktree 指针 | 递归扫描子模块 `AGENTS*.md` / `CLAUDE.md` / `GEMINI.md` 并按目录链累计 Codex 32 KiB 预算；同时按 `p.parent / imp` 与 `root / imp` 核验；识别 linked worktree 的 `commondir` 并提示缺失的本地 gitignored 配置 |
| `07` → `09`（未提交与未跟踪新文件） | 在单提交脏 worktree 无参运行报 `fatal: ambiguous argument 'HEAD~1..HEAD'`（`rc=2`）；无法从主仓传 `--repo <wt>` 评分；未跟踪新文件 `packages/auth/BypassToken.py`（高危路径 + 多行 `except Exception:\n pass`）完全漏检 | 无 `-C`/`--repo` 参数；默认硬编码 `HEAD~1..HEAD`；仅跑 `git diff` 未扫 `git ls-files --others --exclude-standard` | 新增 `--repo`/`-C` 与 `--worktree`；无参且工作树脏时默认评 `HEAD` 差量 + 未跟踪非忽略文件（跳过二进制 NUL 文件），并保留显式范围（如 `HEAD~1..HEAD`）与缺参报错 `rc=2` |

## 2. 双任务对照实测结果（2026-12-12）

实验直接从三篇 Markdown 原文动态抽取代码块落地到仓库外临时目录执行（不修改本仓代码，不引入新检查器），以原生 Git Bash 与 Python 3 独立子进程驱动：

- **Task 1（多模块单提交 monorepo `develop` 分支）**：含 `packages/auth`（34 KB 嵌套 `AGENTS.md` + 断裂 `@missing-policy.md`）、`packages/api`、`.claude/CLAUDE.md` 相对 `@local-guide.md`、主仓 gitignored `.claude/settings.local.json`；Agent 修改 `packages/api/handler.py` 并新建未跟踪高危文件 `packages/auth/BypassToken.py`（内含两行 `except Exception:\n    pass`）。
  - Before：`0/6`（`T1_1`–`T1_6` 全部失败）。
  - After：`6/6` 通过（常规与 `-O` 均通过，下游直接消费 `SLICE_WT_DIR` 与 40 位 `SLICE_BASE_SHA`）。
- **Task 2（边界验证：多提交 `billing-svc` 验证失败 + 干净嵌套仓 + 修改既有测试）**：Agent 改坏 `services/billing/calc.py` 并改动 `tests/test_billing.py` 导致 `verify` 阶段失败退出；同时核对合法相对引用 `services/billing/CLAUDE.md -> @rates.md` 零误报、主仓无本地配置时零 worktree 误报、显式 `HEAD~1..HEAD` 向后兼容以及 `--repo` 缺参返回 `rc=2`。
  - Before：`2/4`（`T2_1` 失败丢改动快照、`T2_3` 不支持 `--repo`/`--worktree`；仅 `T2_2`、`T2_4` 通过）。
  - After：`4/4` 通过（常规与 `-O` 均通过）。
- **总计与耗时**：
  - Before：`2/10`（`9.697s`）
  - After（常规）：`10/10`（`8.735s`，0 返工）
  - After（`python -O`）：`10/10`（`8.236s`，0 返工）

## 3. 适用边界与未验证声明

- **何时适用**：个人或中小团队在本地使用原生 Git worktree 并串接本仓三篇轻量脚本完成隔离开发、配置自检与人工评审分流。
- **何时不适用**：已使用成熟工作流编排器或 Semgrep/CodeQL/Danger 托管门禁的仓库应优先复用既有链路；`diagnose` 跳过了 `node_modules`/`.venv` 等常见目录，若自定义忽略目录名需自行补充；`score_diff_review_risk.py` 仍属轻量正则，不替代 AST/SAST 污点分析。
- **明确未验证**：真实 Claude Code / Codex / Gemini CLI 在线多轮会话对上述交接输出的主动消费率、真实外部业务仓库 CI 采用（当前**他仓采用 = 0**）与独立模型盲评（当前**未评 `UNREVIEWED`**）。
