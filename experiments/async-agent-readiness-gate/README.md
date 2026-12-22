# 异步编码 Agent 仓库就绪度与证据先导 PR 交接门禁

零第三方依赖（纯 Python 3 标准库）双阶段离线门禁脚本，用于在接入云端后台/异步编码 Agent（Devin、Claude Code Cloud、Codex Cloud、Cursor/Grok Build、Copilot in the cloud、Factory、OpenHands、Amp Orbs 等）前体检仓库就绪度，并在合入异步 PR 前强制验证交接证据与防自批规则。

对应核查记录：[`docs/research/2026-12-12-async-coding-agent-readiness-and-pr-handoff-audit.md`](../../docs/research/2026-12-12-async-coding-agent-readiness-and-pr-handoff-audit.md)。

## 规则一览（9 项硬阻断）

### 阶段 A：仓库就绪度体检（`--check-repo <dir>`）
| 规则 ID | 拦截场景 |
|---|---|
| `REPO_MISSING_DETERMINISTIC_LOCKFILE` | 存在依赖清单（`package.json` / `pyproject.toml` 等）但缺失锁文件或确定性环境快照配置 |
| `REPO_MISSING_NONINTERACTIVE_TEST_ENTRY` | 缺失非交互测试/验证入口，或 `scripts.test` 含 `--watch` / 交互式阻塞命令 |
| `REPO_AGENTS_MD_BLOAT` | `AGENTS.md` / `CLAUDE.md` 超过 **16 KiB**（Devin 自动注入截断线；Codex 默认 32 KiB） |
| `REPO_CREDENTIAL_EXPOSURE` | 仓库 `.env` / `.mcp.json` / `.cursor/environment.json` 含明文密钥或字面量凭据 |

### 阶段 B：证据先导 PR 交接包审计（`--check-handoff <json>`）
| 规则 ID | 拦截场景 |
|---|---|
| `HANDOFF_MISSING_PRE_FIX_REPRO` | 缺失改前复现命令或改前退出码为 `0` |
| `HANDOFF_INVALID_TEST_EVIDENCE` | 改后验证缺失命令、非零退出码或 `tests_run <= 0`（0 用例假绿） |
| `HANDOFF_PR_SIZE_BLOAT` | 改动超 `400` 行或 `15` 文件且无 `stack_split_ref` 拆分计划（对抗 Faros AI +154% PR 膨胀） |
| `HANDOFF_MISSING_UNTOUCHED_BOUNDARY` | 缺失 `non_goals_or_untouched` 边界声明，或改动越界触及 `protected_paths` |
| `HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE` | 未声明 `human_review_required: true`（或 `independent_review_passed: true` + `human_reviewer`）、`requester == approver`，或 bot 署名 PR 在 `required_approvals < 2` 下存在单人自批漏洞 |
| `HANDOFF_OUT_OF_SCOPE_WRITE` | 在 `--scope <subpkg>` 约束下，`changed_files` 或实时工作树改动越出允许子包范围 |
| `REPO_SYMLINK_ESCAPE` | `--check-repo` / `--repo` / `--scope` 或受检配置文件存在越界符号链接或 NTFS 联接（`rc=2` `PATH_ESCAPE`） |

## 运行命令

```bash
# 运行 32 项确定性正反/边界自测（兼容 python -B -O）并输出 results.json
python experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --selftest --json-out experiments/async-agent-readiness-gate/results.json

# 体检本地仓库或 Monorepo 子包就绪度（自动发现祖先 pnpm/workspace 锁文件与根测试入口，累计校验根+子包 16 KiB 指令预算与根凭据）
python experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --check-repo packages/core

# 结合实时工作树、TreeBoundVerificationReceipt（自动排除 .claude_review_state.json / .turbo 等瞬态项并回填 checks[]）与子包 --scope 审计交接包
python experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --check-handoff handoff.json --repo /path/to/worktree --receipt slice.receipt.json --scope packages/core
```

退出码约定：`0` = 通过，`1` = 检出阻断违规或自测失败，`2` = CLI 参数缺失/冲突或路径无效。

## 局限与未验证范围

- 仅做本地仓库结构与交接包 JSON 静态门禁校验；
- **各家云端 VM（Devin / Claude Code Cloud / Codex Cloud / Cursor / Copilot / Factory / OpenHands / Amp Orbs）在线实跑合并率与真实冷启动耗时**标记为「未验证」。
