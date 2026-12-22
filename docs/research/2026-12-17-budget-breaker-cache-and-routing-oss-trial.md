# 预算机械熔断、Prompt Cache 审计与多模型路由/级联十模块跨三仓实测（2026-12-17）

**结论摘要（三行）**：
1. 按本仓指南将成本/缓存/路由 3 套离线门禁（`check_agent_budget_circuit_breaker.py`、`audit_prompt_cache.py`、`simulate_routing_and_cascade.py`）与 7 套未修改上下游工具串联用于 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓 `oil-oil/oil-ui@6abfc51`（Node.js ESM + Python）及 16+40 条公开 SWE-bench Verified 轨迹时，原实现仅 **0/32** 通过（主验证 `0/24`、第二独立复用 `0/8`）。
2. 暴露出的真实断链均在跨模块协议与故障闭锁层：三脚本遇 UTF-8 BOM 全部崩溃；预算熔断遇空轨迹返回 `OK` 假绿、遇 `cost_usd: null` 抛原始 `Traceback` 且不消费 OTel `{spans:[...]}` / `.traj.json` / `run_ab_eval.py` 导出臂；缓存审计将 Gemini `tools[*].functionDeclarations` 折叠为单项 `tool_0`（把工具顺序抖动误判为定义篡改、漏检 MCP schema 键序抖动与 `generationConfig.thinkingConfig` 变更）且对 `usage` 连续 `0` 缓存读盲通；路由仿真拒绝无手工合成 `role` 的真实轨迹且无法直接回放 [22 · A/B 评测](../22-agent-evaluation.md) `--export-jsonl-dir` 配对臂。
3. 在解析适配层统一兼容 OTel GenAI、`mini-swe-agent` `.traj.json`、[02 前缀诊断](../02-models-and-cost.md) `usage` 请求流与 [22 · A/B 评测](../22-agent-evaluation.md) 导出臂并补齐空轨迹/`cost_usd: null` 闭锁后，**32/32** 跨模块检查一次全绿（`24/24` + `8/8`），三门禁无 `assert` 自测均扩至 **28/28**（常规与 `python -O` 双模式通过），16 条公开 SWE-bench 重放保持 `0/9`（`0.0%`）已解决误杀率与 `2/2`（`100%`）死循环拦截率。

## 1. 实测范围与十模块链路

本次实测严格只修改 3 套上游成本门禁脚本，其余 7 套上下游提取、评测、隔离切片与交付核验脚本保持**零改动**直接串联：

| 模块角色 | 脚本／章节入口 | 实测职责 |
|---|---|---|
| 上游门禁 ①（升级） | [`check_agent_budget_circuit_breaker.py`](../../experiments/agent-budget-circuit-breaker/README.md)（[02](../02-models-and-cost.md) / [06](../06-hooks-and-guardrails.md)） | 三层机械预算与探索感知死循环熔断，输出保留 `preserved_last_good_step` 的检查点 |
| 上游门禁 ②（升级） | [`audit_prompt_cache.py`](../../experiments/prompt-cache-cost-audit/README.md)（[02](../02-models-and-cost.md) / [19](../19-experiments.md)） | 多厂商前缀失效反模式静态审计、`usage` 零缓存读核验与跨厂商成本矩阵 |
| 上游门禁 ③（升级） | [`simulate_routing_and_cascade.py`](../../experiments/model-routing-cascade-sim/README.md)（[02](../02-models-and-cost.md) / [08](../08-multi-agent.md)） | 四策略多步路由/缓存惩罚仿真与跨模型配对级联离线回放 |
| 上游/同级未修改工具 | [`analyze_agent_trace.py`](../../experiments/agent-trace-debugger-gate/README.md)、[02](../02-models-and-cost.md) `diagnose_cache_prefix.py`、[22](../22-agent-evaluation.md) `run_ab_eval.py` | OTel 静默故障诊断、请求体字节前缀定位与双向坏版校准 A/B 配对 JSONL 导出 |
| 下游未修改验收工具 | [07](../07-workflows.md) `run_isolated_slice.sh`、[21](../21-agent-patterns.md) 双收据脚本、[09](../09-review-and-quality.md) 风险评分、`validate_task.py`、`prepare_git_delivery.py` | 独立 Git Worktree 切片执行、`tree_sha` 绑定校验、滑动主干预检、改动风险分级与净交付检查 |

外部真实开源仓库与公开轨迹固定版本：
- **主验证仓 A**：`bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522`（MIT，Python 单文件微框架，`html_escape` 数字实体契约与 `MultiDict` 套件）
- **主验证仓 B**：`Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a`（BSD-3，多模块 Python 包，`parseBoolValue` `preserve_none` 兼容边界与 `TestBlockParser`）
- **第二独立复用仓 C**：`oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`（Node.js `node:test` ESM `spring.mjs` + Python `build_explorer.py` 多语言仓库）
- **公开真实轨迹语料**：[`tarsur385/swebench-verified-trajectories`](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories)（MIT）16 条完整轨迹与 40 题 4 模型配对清单

## 2. 修复前真实断链与根因定位（Before：`0/32`）

| 编号与门禁 | 复现输入（来自未修改上下游真实产物） | Before 实际表现 | 架构层修复方案 |
|---|---|---|---|
| **F1 · 三门禁 UTF-8 BOM 与空输入闭锁**（`P01–P03`） | Windows PowerShell 导出的带 BOM JSONL/JSON、空轨迹文件、无参数调用 | 三脚本均报 `Unexpected UTF-8 BOM`；`check-trace empty.jsonl` 返回 `rc=0 status=OK` 假绿；`simulate_routing_and_cascade.py` 空参数返回 `rc=0`；缺文件抛原始 `Traceback` | 统一改用 `utf-8-sig`；`check-trace` 与 `evaluate_trace([])` 对 `0` 步轨迹强制 `rc=1` 拒绝并捕获异常输出干净错误；路由脚本空参数返回 `rc=2` |
| **F2 · 预算熔断跨协议脱节与未知成本假绿风险**（`P04–P08`, `R01`, `R05`） | 原生 `.traj.json`、`analyze_agent_trace.py` OTel `{spans:[...]}`、`diagnose_cache_prefix.py` `usage` 请求流、`run_ab_eval.py` `"cost_usd": null` 行 | `load_jsonl_trace` 未接通文件内已有的 `adapt_mini_swe_agent_traj`，遇 OTel 容器 span、`usage` 请求行或 `cost_usd: null` 均报 `KeyError: 'step'` / `Traceback` | 在加载层自动识别 `.traj.json` 与 OTel 容器结构（剥离无工具执行的 `session`/`invoke_agent` 根 span 防重复计费），支持由 `usage` 核算单步成本，并对显式 `cost_usd: null` 闭锁报错（`rc=1`） |
| **F3 · Gemini `functionDeclarations` 折叠与零缓存读盲通**（`P09–P13`, `P17`, `R02`） | Gemini `tools: [{"functionDeclarations": [...]}]`、`generationConfig.thinkingConfig.thinkingLevel`、OpenAI `reasoning_effort`、连续多轮 `cache_read == 0` 的 `usage` / A-B 评测臂 | `diagnose_cache_prefix.py` 检出 `tools` 断裂（`rc=1`），但 `audit_prompt_cache.py` 将整组 `functionDeclarations` 折叠为 `tool_0`，漏报 `TOOL_ORDER_JITTER` / `MCP_SCHEMA_KEY_JITTER` / `THINKING_LEVEL_CHANGED`，且对 `cache_write > 0, cache_read == 0` 轨迹报 `PASS` | `_iter_tool_entries` 展开 `functionDeclarations` 逐工具比对顺序、MCP `properties` 键序与定义指纹；提取 `thinkingConfig` 与 `reasoning_effort`；新增 `OBSERVED_ZERO_CACHE_READ`（区分低于最小阈值的 `MEDIUM` 与达到阈值仍零命中的 `HIGH`） |
| **F4 · 路由/级联仿真仅收合成标签且缺 `docs/22` 配对桥**（`P14–P19`, `R03`） | 16 条真实 SWE-bench Verified 轨迹、`.traj.json`、OTel 轨迹，以及 `run_ab_eval.py --export-jsonl-dir` 导出的两臂实测 JSONL | 16 条公开轨迹在 `simulate` 中 `0/16` 通过（强制要求手工合成 `role`）；`replay-paired` 无法直接读取 `run_ab_eval.py` 导出臂 | 未显式给合成 `role` 时按工具与文件改动语义确定性映射 `plan/navigate/implement/review` 并拆分共享前缀与增量输入（保留非法显式 `role` 拒绝）；`replay-paired` 新增 `--cheap-jsonl` / `--frontier-jsonl` 并拦截 `task_id` 失配、`cost_usd: null` 与 `known_bad_rejected: false` |

## 3. 前后对照汇总（Before `0/32` → After `32/32`）

| 检查组 | 覆盖检查项 | Before | After | 关键实测证据 |
|---|---|---:|---:|---|
| 主验证 `P01–P08`（预算熔断与 OTel/API/A-B 闭锁） | BOM、空轨迹闭锁、`.traj.json`、`bottle` OTel 正常/死循环、`02` `usage` 算账、`22` `cost_usd: null` 拒绝 | `0/8` | `8/8` | `bottle` OTel 重复检索死循环在 `analyze_agent_trace.py` 报 `TOOL_LOOP`（`rc=1`）同时由熔断器在 `step 5` 触发 `L3_ACTION_OBS_LOOP`（`rc=2`，保留 `last_good_step=1`） |
| 主验证 `P09–P13`（缓存前缀与 `usage` 遥测） | Gemini `functionDeclarations` 顺序/schema/定义抖动、`thinkingConfig`/`reasoning_effort`、`OBSERVED_ZERO_CACHE_READ`、OTel 包审计 | `0/5` | `5/5` | Gemini 工具重排与 `diagnose_cache_prefix.py` 一致检出 `TOOL_ORDER_JITTER`；300 token 短请求仅报 `PREFIX_BELOW_MIN_THRESHOLD`（`MEDIUM`）不误升 `HIGH` |
| 主验证 `P14–P19`（真实轨迹路由与 `Python-Markdown` 配对级联） | 16 条 SWE-bench 轨迹 + `.traj.json` + OTel 仿真、`Python-Markdown` `run_ab_eval.py` 双向坏版校准 → `replay-paired` | `0/6` | `6/6` | `16/16` 公开轨迹通过 `simulate`；`Python-Markdown` 廉价臂在 `preserve_none=False` 上的静默错改（`1/2`）被有预言机级联捕获并升级至 `2/2` 通过 |
| 主验证 `P20–P24`（`bottle` + `Python-Markdown` 全链切片交付） | `07` `run_isolated_slice.sh` → `21` 收据与滑动预检 → `09` 风险分级 → `validate_task.py` → 篡改阻断 → `prepare_git_delivery.py` | `0/5` | `5/5` | 双仓隔离 Worktree 切片均签发 `tree_sha` 收据并一次通过下游 `8/8` 校验，收据后追加单行注释即被 `validate_receipt.py` 拦截 |
| 第二独立复用 `R01–R08`（`oil-ui` Node.js ESM + Python） | 多语言 OTel 4 连错熔断、Gemini 复合失效、ESM `spring.mjs` `node --test` A/B 级联回放、隔离切片、跨重启 `L2_AGENT_DAILY_USD`、下游交付与 `-O` 自测 | `0/8` | `8/8` | `oil-ui` 跨重启会话第 3 次触发 `$25/日` `L2_AGENT_DAILY_USD`；三门禁 `python -B -O --selftest` 达 `28/28`、`28/28`、`28/28`（AST 裸 `assert` 数 `0`） |

## 4. 适用边界与证据分层

- **何时适用**：本地或 CI 离线复盘多轮 Agent 请求流、OTel GenAI 轨迹、`mini-swe-agent` `.traj.json` 或 [22 · A/B 评测](../22-agent-evaluation.md) `--export-jsonl-dir` 两臂结果，在合入前机械拦截失控循环、前缀缓存击穿与无测试预言机级联的静默错改。
- **何时不适用（反例与撤回条件）**：① 短平快单轮交互或人工盯盘的 1–2 步小改无需叠加三层预算熔断与显式写缓存断点（单轮显式写缓存必亏 `+25%` / `+100%`）；② 缺少确定性本地测试/类型检查预言机时，禁止用 `replay-paired` 的有预言机节省率指导生产级联；③ `OBSERVED_ZERO_CACHE_READ` 仅在日志包含 `usage` 或缓存 token 字段且输入达到厂商最小缓存门槛时生效，不能替代云端真实账单对账。
- **证据分层**：
  - **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 三座真实开源仓隔离克隆与 Worktree 切片实跑（`0/32 → 32/32`）。
  - **公开轨迹离线重放**：MIT `tarsur385/swebench-verified-trajectories` 16 条完整轨迹（`0/9` 误报、`2/2` 死循环拦截、`16/16` 路由仿真）与 40 题 4 模型配对级联回放。
  - **本仓样板自测**：三门禁共 `84` 项（`28 + 28 + 28`）无 `assert` 单元/边界/故障自测，常规与 `python -O` 双模式全绿。
  - **他仓采用**：`0`（上述门禁脚本暂无外部仓库生产采用记录）。
  - **未验证与独立盲评**：云端 API 网关实时扣费拦截延迟、跨机缓存路由分片驱逐、多租户并发共享配额、在线实时路由墙钟耗时均标为**「未验证」**；独立第三方盲评本轮记为**「未评」**。
