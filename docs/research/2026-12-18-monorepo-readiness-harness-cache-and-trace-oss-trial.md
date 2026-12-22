# 2026-12-18 Monorepo 子包异步就绪/加载链与 50 条真实轨迹缓存及静默失败审计实测

**结论 1（真实失败基线）**：在 `sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`floating-ui/floating-ui@c3042f1`、`hukkin/tomli` 与 `bottlepy/bottle@4bf4816` 隔离工作树及 34 条 Claude Code `v2.1.294` `stream-json` 真实轨迹、16 条 SWE-bench 公开轨迹上原样串联 4 套门禁与 7 套未修改下游校验器时，32 项跨模块检查仅过 **`0/32`**（`109.598s`）。
**结论 2（四大结构根因修复）**：在根因层补齐 Monorepo 祖先锁文件/测试编排器与 `.claude_review_state.json` 规范树哈希上溯、链接 `git worktree` 子包 `--cwd` 指令链模拟、Claude `stream-json`/项目会话与 Codex `exec --json` 遥测归一化，以及轨迹错误恢复分桶与 Vitest 文件汇总剥离后，同一 32 项端到端验证 **`32/32` 全绿**（主验证 `24/24` + `floating-ui` 独立二次复用 `8/8`，`197.706s`）。
**结论 3（反直觉实证与适用边界）**：34 条真实 Claude Code 轨迹中，单会话主代理缓存读占比达 **`87.5%–93.9%`**（`A/B/C` 均值 `91.1%`），而派生冷子 Agent（`S-haiku-1.jsonl`）跌至 **`59.7%`**；同时 `analyze_agent_trace.py` 零误报放行 33 条已恢复轨迹，精准检出 `C-haiku-3.jsonl` 末次单测复合命令尾部 `flake8` 返回 `Exit code 127` 后未重跑干净单测的真实静默风险。本轮属本仓样板自测 + 5 座外部开源仓与 50 条真实轨迹实跑，**他仓采用 = 0**，独立盲评因本地后端配额冷却标**未评（`UNREVIEWED`）**。

## 1. 读者跨模块路径与固定外部基线

1. **异步 Agent 仓库体检与证据先导交接**：[00 · AI Coding 全局现状](../00-state-of-ai-coding.md) / [18 · 团队落地](../18-team-adoption.md) → [`check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py)
2. **跨端指令链加载边界与 HarnessTax 算账**：[03 · 上下文工程](../03-context-engineering.md) → [`check_harness_and_loading.py`](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)
3. **Prompt Caching 前缀稳定性与真实遥测审计**：[02 · 模型与成本](../02-models-and-cost.md) / [19 · 实验与方法验证](../19-experiments.md) → [`audit_prompt_cache.py`](../../experiments/prompt-cache-cost-audit/audit_prompt_cache.py)
4. **OTel / CLI 轨迹静默失败定位与最小夹具导出**：[17 · 排障手册](../17-troubleshooting.md) / [22 · Agent 评估](../22-agent-evaluation.md) → [`analyze_agent_trace.py`](../../experiments/agent-trace-debugger-gate/analyze_agent_trace.py)
5. **7 套未修改下游链路**：[07 · 隔离切片脚本](../07-workflows.md) `run_isolated_slice.sh` → `scripts/{validate_relay,validate_task,check_execution_snapshot,check_repo,check_public,prepare_git_delivery}.py`

| 外部开源仓 / 真实轨迹集 | 固定版本 / 规模 | 实测检验焦点 |
|---|---|---|
| `sveltejs/svelte` | `10fdca7`（pnpm Monorepo） | `packages/svelte` 子包锁文件上溯、链接 worktree `.git` 指针指令链、隔离切片 11 模块全链路 |
| `xyflow/xyflow` | `a50bf03`（`1,121` 文件 TS Monorepo） | `packages/system` 累计 16/32 KiB 指令截断、`.turbo`/`.claude_review_state.json` 树哈希对齐、Vitest 0 用例假绿与 `FIXME` 重构 |
| `floating-ui/floating-ui` | `c3042f1`（`1,705` 文件 TS Monorepo，独立二次复用） | `packages/core` 就绪体检、子包加载链、Claude 会话缓存率、Vitest 路径/跳过门禁与 6 校验器交付 |
| `hukkin/tomli` + `claude-e1-e3` | 34 条 Claude Code `v2.1.294` `stream-json` 真实轨迹 | 单会话 vs 子 Agent 缓存命中率、`<repo>/` 与 `<tmp>` 路径、`Write` 新建后读取、探索报错恢复与 `C-haiku-3` 末次复合命令 `Exit 127` |
| `bottlepy/bottle` + SWE-bench `public_traces` | `4bf4816` + 16 条公开轨迹（Claude Opus 4.6 / Haiku 4.5 / GLM-5） | 分离头指针已提交 worktree 交接防篡改、扁平步骤遥测零误报与 `3/16` 真实循环/吞错检出保持 |

## 2. 改前失败根因与改后实证对照（`0/32` → `32/32`）

| 故障簇（检查项） | 改前真实失败表现 | 根因层修复 | 改前 → 改后 |
|---|---|---|---:|
| **F1 · Monorepo 子包就绪误拦与树哈希失配**（`P01–P06`, `R01`, `R05`） | `svelte/packages/svelte`、`xyflow/packages/system`、`floating-ui/packages/core` 因 `pnpm-lock.yaml` 在仓根全报 `REPO_MISSING_DETERMINISTIC_LOCKFILE`（`rc=1`）；NTFS 联接根误放行 `rc=0`；含 `.claude_review_state.json` 或 `.turbo` 的工作树因树哈希口径不一致拒绝有效 `TreeBoundVerificationReceipt` | 上溯祖先 workspace/Git 根解析锁文件、根测试编排器、累计 16 KiB 指令链与根凭据；统一 `:(glob,exclude)` 规范树哈希、回填收据 `checks[]`、新增 `--scope` 越界拦截与联接根 `rc=2` | `0/8` → `8/8` |
| **F2 · 子包 `--cwd` / 链接工作树指令漏载**（`P07–P11`, `R02`） | `check_harness_and_loading.py --audit-repo svelte/packages/svelte` 将子包当仓根报 `AGENTS.md=0B`，漏载根 `AGENTS.md`（`601 B`），遍历 `.svelte-kit`/`dist`/`.turbo` 且无 `--cwd`/`--json` | 自动上溯 `.git` 目录及链接 worktree `.git` 指针文件还原 `[repo_root..cwd]` 加载链；支持 `--cwd` 子包作用域计错、剪枝构建缓存目录、联接逃逸 `rc=2` 与 `--json` | `0/6` → `6/6` |
| **F3 · 真实 Claude `stream-json` 100% 误报工具抖动**（`P12–P16`, `R03`） | 34 条真实 `claude-e1-e3` 轨迹仅首行 `init` 带 `tools`，后续消息行省略 `tools`，导致 `audit_prompt_cache.py` **34/34 全报 `TOOL_ORDER_JITTER`** | 原生归一化 Claude `stream-json`、现代 Claude 项目会话、Codex `exec --json`（修正 `cached_input_tokens` 包含式分母）与扁平步骤流，输出 `telemetry_summary` 命中率与联接 `rc=2` | `0/6` → `6/6` |
| **F4 · CLI 轨迹盲通、探索恢复误报与 Vitest 双计**（`P17–P24`, `R04`, `R06–R08`） | `analyze_agent_trace.py` 对 34 条 Claude 轨迹解析出 `0` 工具事件；旧恢复键绑死出错命令原串导致修正参数后的 `Grep`/`Bash` 误报；Vitest `Test Files 1 passed` 掩盖 `Tests 0 passed` 假绿；`\bFIXME\b` 误杀正常重构 | 原生配对 `tool_use`/`tool_result` 与 Codex `item.completed`；按测试运行器/文件写/探索工具三桶追踪恢复；剥离 `Test Files` 汇总行；移除裸 `FIXME` 误报；新增 `--workspace`/`--cwd` 并打通 3 座 Monorepo 11 模块切片交付 | `0/12` → `12/12` |

## 3. 证据分层与未验证边界

- **本仓样板自测**：4 套升级门禁在 `python -B` 与 `python -B -O` 双模式下各过 `32/32`（合计 `128 × 2 = 256/256` 无 `assert` 自测），仓库 9 套核心单测 `239` 项通过。
- **外部公开仓库与真实轨迹实跑**：5 座固定版本开源仓隔离工作树 + 34 条真实 Claude Code `v2.1.294` 轨迹 + 16 条公开 SWE-bench 轨迹 `0/32` → `32/32`。
- **他仓采用与未验证边界**：**他仓采用 = 0**；本地盲审后端（`codex` / `agy`）处于 429 配额冷却，本轮独立盲评标**未评（`UNREVIEWED`）**；闭源 CLI 云端 VM 在线合并率、生产 OTLP Collector 导出开销及云端实时账单扣费均标**「未验证」**。
