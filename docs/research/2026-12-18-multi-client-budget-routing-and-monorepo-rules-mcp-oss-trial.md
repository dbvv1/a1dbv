# 多客户端真实轨迹预算熔断／模型路由仿真与 Monorepo 子包规则后门／MCP 锁定十三模块实测（2026-12-18）

> **三行结论**
> 1. **真实失败基线（`0/32` → `32/32`）**：用真实客户端会话轨迹（34 条 Claude Code `v2.1.294` `stream-json`、28 条 OpenAI Codex CLI `exec --json`、16 条 SWE-bench 公开轨迹，共 78 条）与 5 座外部开源仓（`sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、独立复用 `floating-ui/floating-ui@c3042f1`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51`）按读者实际入口串联测试时，4 套门禁暴露两类根层失配：`check_agent_budget_circuit_breaker.py` 与 `simulate_routing_and_cascade.py` 在 Claude `stream-json`／项目会话日志及 Codex `exec --json` 首行即报 `unrecognized trace record schema`（`0/62` 通过）；`check_rules_file_backdoor.py` 与 `check_mcp_pinning_and_oauth.py` 在 Monorepo 子包目录漏扫工作区根 `AGENTS.md`／`SKILL.md`／`.claude/settings*.json`／`.gemini/settings.json`，且子解析器重复定义 `--json` 覆盖顶层开关导致 JSON 管道输出退化为纯文本／Markdown，同时 `check_mcp_pinning_and_oauth.py` 漏检 `key=<base64>` 赋值载荷与 OAuth 2.1 §5.3.2 URL 查询串明文令牌。
> 2. **根层修复与实测发现**：在轨迹归一化层对齐 Claude `stream-json`（含 `subagent=true`／`parent_tool_use_id` 隔离派遣与 `result.total_cost_usd` 微美元级对账）、Claude 会话嵌套 `message.usage` 与 Codex `exec --json` 单轮多 `item.completed` 步骤拆解及 `cached_input_tokens` 含税口径，新增 `replay-paired --cheap-traces-dir/--frontier-traces-dir` 直接配对 9 组 Claude E3 `Haiku` vs `Sonnet` 同题真实轨迹（实付价差 `10.01×`，检出 `C-haiku-3.jsonl` 末尾吞掉 `flake8` `Exit code 127` 的无预言机静默隐患）；在 Monorepo 子包安全层补齐祖先 Git／链接工作树根回溯、`key=<base64>` 与 URL 查询串令牌拦截及 `--json` 参数统一，串联 9 个未修改协同/下游模块达到 **`32/32` 全绿**（`128×2=256` 项 `-B`／`-B -O` 双模式自测、`0` AST `assert`）。
> 3. **证据分层与未验证边界**：`256` 项双模式自测属**样板自测**；5 座外部开源仓与 78 条真实轨迹串联属**本仓对外部开源仓及真实公开/历史轨迹的本地离线实测**；**他仓采用 = 0**；云端 API 网关实时熔断延迟、在线远端 MCP OAuth 2.1 + CIMD IdP 握手及跨模型在线新跑净收益标为**「未验证」**；本轮因本地独立评审后端处于 429 配额冷却标为**「未评」**。

- **对应专题**：[02 模型与成本](../02-models-and-cost.md)、[03 上下文工程](../03-context-engineering.md)、[04 MCP](../04-mcp.md)、[06 Hooks 与护栏](../06-hooks-and-guardrails.md)、[08 多 Agent 编排](../08-multi-agent.md)、[10 安全与权限](../10-security.md)、[模型角色决策页](../decisions/model-roles.md)
- **串联模块（4 个升级门禁 + 9 个未修改协同/下游验证器）**：
  - 升级门禁：`experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py`、`experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py`、`experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py`、`experiments/mcp-tool-pinning-and-oauth-gate/check_mcp_pinning_and_oauth.py`
  - 未修改协同与下游入口：`experiments/prompt-cache-cost-audit/audit_prompt_cache.py`、`experiments/agent-trace-debugger-gate/analyze_agent_trace.py`、`docs/07-workflows.md`（`run_isolated_slice.sh`）、`scripts/check_repo.py`、`scripts/validate_relay.py`、`scripts/validate_task.py`、`scripts/check_execution_snapshot.py`、`scripts/check_public.py`、`scripts/prepare_git_delivery.py`

## 1. 修复前真实失败基线 vs 修复后复验对照

| 检查组 | 样本与目标仓库 | 修复前基线 (`before`) | 修复后复验 (`after`) | 根因与架构层修复 |
|---|---|---:|---:|---|
| **Block A (`P01–P06`)**：多客户端预算与死循环熔断 | 34 条 Claude `stream-json` + 16 条 Codex `bottle`/`markdown` `exec --json` + 会话循环与越界软链 | `0/6` | **`6/6`** | 原解析器仅认扁平步骤键，遇 `type="init"` 或 `thread.started` 首行即退出 `1`；且 `L3_ACTION_OBS_LOOP` 未限定 `tool_status=="ok"` 会抢占 `L3_REPEAT_ERROR_LOOP` 的第 3 次提醒。统一归一化三类客户端日志并对账 `total_cost_usd` 与含税 `cached_input_tokens` |
| **Block B (`P07–P12`)**：多模型路由仿真与原始轨迹配对回放 | 34 条 Claude 轨迹（含 `S-haiku-1..3` 子 Agent 与 9 对 E3 `Haiku`/`Sonnet` 同题运行）+ 16 条 Codex 轨迹 + 40 题 SWE-bench | `0/6` | **`6/6`** | 新增 Claude `subagent`／`parent_tool_use_id` → `isolated_subagent` 映射、Codex 单轮多 `item.completed` 步骤角色拆解（`navigate`/`implement`/`review`）及 `--cheap-traces-dir`／`--frontier-traces-dir` 原始目录配对回放 |
| **Block C (`P13–P18`)**：Monorepo 子包规则文件后门门禁与隔离切片 | `svelte@10fdca7` (`packages/svelte`)、`xyflow@a50bf03` (`packages/system`) | `0/6` | **`6/6`** | 子命令重复注册 `--json` 覆盖顶层参数；子包扫描未上溯工作区根导致漏检根 `AGENTS.md`／`.agents/skills/*/SKILL.md` 及根 `.claude` 越界联接点。补齐祖先根（含 linked worktree `.git` 文件）回溯、`--no-git-root` 与 `--git-range` |
| **Block D (`P19–P24`)**：Monorepo 子包 MCP 锁定／OAuth 审计与 11 模块串联 | `svelte@10fdca7`、`xyflow@a50bf03`、`bottle@4bf4816` + Claude `init` 工具快照 | `0/6` | **`6/6`** | 修复顶层 `--json` 覆盖并新增 `--json-out`；补齐子包上溯 `.claude/settings*.json` 与 `.gemini/settings.json`、Claude `init` 字符串工具数组锁定、OAuth 2.1 §5.3.2 URL 查询串明文令牌拦截 |
| **Block E (`R01–R08`)**：独立外部仓与第二批 Codex 轨迹二次复用 | `floating-ui@c3042f1` (`packages/core`)、`oil-ui@6abfc51` + 12 条 Codex `oil-ui` 轨迹 + 78 轨迹确定性哈希 | `0/8` | **`8/8`** | 零额外特判直接通过 `floating-ui` JSONC `.vscode/mcp.json`／根 `copilot-instructions.md` 双向字符阻断、`key=<base64>` 隐蔽投毒阻断（修复 `BASE64_CANDIDATE_RE` `=` 负向后顾绕过）与 11 模块作用域切片交付 |
| **总计** | **5 座外部开源仓 + 78 条真实多客户端轨迹** | **`0/32`** | **`32/32`** | 4 套门禁 `32/32 × 2 = 256` 项双模式自测全绿，`0` AST `assert` |

## 2. 真实轨迹实测关键量化发现

1. **Claude E3 同题 9 对 `Haiku` vs `Sonnet` 原始轨迹配对回放（`P09` & `P12`）**：
   - 在 `tomli` 十六进制转义修复任务（`{A,B,C}-{1,2,3}` 共 9 对同题运行）上，Sonnet 9 轮总实付费是 Haiku 的 **`10.01×`**；同时 `C-sonnet-1..3`（72 KB 长 `CLAUDE.md`）的平均实付费是 `A-sonnet-1..3`（无额外 `CLAUDE.md`）的 **`~2.6×`**，与路由仿真器按累计缓存前缀还原的成本膨胀方向一致。
   - **无预言机退出码级联的真实漏检**：`C-haiku-3.jsonl` 在验证步骤串接 `...; flake8 src tests` 触发 `Exit code 127`（`is_error: true`），随后仅运行 `git status --short && python -m flake8 --version`（退出 `0`）便直接结束会话（`result.is_error == false`，即 `Submitted`）。无测试/轨迹预言机时该轮被静默放行，印证级联升级不能只看顶层进程退出状态。
2. **单会话热前缀 vs 子 Agent 冷分叉的三门禁交叉印证（`P06` & `P07`）**：
   - `S-haiku-1..3.jsonl` 中 `subagent=true` 的探索步骤被 `simulate_routing_and_cascade.py` 自动识别为 `isolated_subagent=True`（触发 `isolated_dispatches >= 1`），与未修改 `audit_prompt_cache.py` 测得的 `S-haiku-1` 冷分叉缓存读占比 `59.7%`（对比单会话 `A/B/C` 均值 `91.1%`）及 `check_agent_budget_circuit_breaker.py` 的 `$0.012435` 精确账单对账完全吻合。
3. **两个在交叉检验中新捕获的静态门禁绕过（`P20` & `R07`）**：
   - `BASE64_CANDIDATE_RE` 原负向后顾 `(?<![A-Za-z0-9+/=])` 把赋值号 `=` 排除在外，导致形如 `token=<base64>` 或 `?payload=<base64>` 的编码隐藏指令被静默漏放；收紧为 `(?<![A-Za-z0-9+/])` 后在不增加正常文本误报（28 份公开语料良性误报仍为 `0/16`）的前提下拦截了赋值态 Base64 投毒。
   - `audit_mcp_config` 原先只扫 headers／env／oauth 字段，漏扫远端 MCP URL 查询参数中的 `?access_token=...`／`?api_key=...`（违反 OAuth 2.1 §5.3.2 禁止 URI 查询参数携带访问令牌的条款），现已统一纳入 `PLAINTEXT_BEARER_TOKEN` 高危阻断。

## 3. 适用边界（谁该用、何时不适用）与未验证声明

- **谁该采用**：
  - 使用 Claude Code（`--output-format stream-json` 或 `~/.claude/projects/*.jsonl`）或 Codex CLI（`codex exec --json`）跑无人值守批处理、希望离线复盘预算熔断阈值与多模型路由/级联盈亏点的团队；
  - 在 `pnpm`/TypeScript Monorepo 子包目录内运行隔离工作树切片（`run_isolated_slice.sh`），需要确保子包任务同样校验工作区根级 `AGENTS.md`／`SKILL.md`／MCP 配置文件的仓库。
- **何时不适用**：
  - 短交互单轮问答（`< 5` 步）无需额外部署三层预算断路器；
  - 仓库无外部协作者 PR 且仅挂载 1–2 个自研本地只读 stdio MCP 时，CODEOWNERS + 人工审阅即可，不必在每次子包测试中串跑完整静态安全门禁。
- **未验证 / 未评项**：
  - 线上 API 网关实时流式熔断的在途工具撤销延迟、远端 MCP OAuth 2.1 + CIMD 真实 IdP 在线握手、以及跨模型实时新跑净收益均标为**「未验证」**；
  - **他仓采用 = 0**；本轮独立外部盲评因本地评审后端（`codex` / `agy`）处于 429 配额冷却记为**「未评」**。
