# 2026-12-12 编码 Agent 多模型级联与路由：40 题真实跨模型配对 SWE-bench 轨迹实测与静默错改边界纠偏

**结论 1**：在 40 道完全相同的 MIT 公开 SWE-bench Verified 真题（4 模型共 160 条真实轨迹，均匀步长抽样无挑题）上，**无确定性测试预言机的朴素级联（仅看 `exit_status != Submitted` 升级）触发率为 0/40**，廉价模型静默提交错补丁率高达 **30.0%（Haiku 4.5）与 45.0%（GPT-5 Mini）**，通过率相对直跑前沿分别塌缩 **-10.0pp 与 -17.5pp**。
**结论 2**：纠偏 R44 仅凭均值算术的盈亏平衡公式——即使真实升级率 $p_{\text{real}}$ 低于均值盈亏点 $p^*_{\text{avg}}$，级联仍可能**反亏**：`Haiku 4.5 (high) → Opus 4.6` 实测 $p_{\text{real}}=30.0\% < p^*_{\text{avg}}=43.5\%$，但因难易度-费用正相关（升级题在 Opus 上单题均价是未升级题的 **2.75×**），按费用加权的升级占比 $w_{\text{esc}}=54.1\% > 43.5\%$，有预言机级联总费用反超直跑前沿 **+10.6%**（`$27.6558` vs `$25.0113`），仅换来通过率 `+5.0pp`（`85.0%` vs `80.0%`）。
**结论 3**：只有当**同时满足**「强本地确定性测试预言机」＋「前沿/廉价单任务实付价差足够大（不仅看标称单价，还须计入廉价模型步数膨胀）」时，级联才真省钱：`GPT-5 Mini → GPT-5.2 Codex` 实付价差 **11.72×**（`$0.0460` vs `$0.5394`），虽仍有 `+13.9pp` 难易度选择偏差税（$p_{\text{real}}=45.0\% \to w_{\text{esc}}=58.9\%$），有预言机级联仍实省 **32.5%**（`$14.5528` vs `$21.5763`）且通过率由 `72.5%` 升至 `77.5%`（`+5.0pp`）。

## 1. 复验动机与语料来源

R44 核查（[`2026-12-12-model-routing-vs-cascading-audit.md`](2026-12-12-model-routing-vs-cascading-audit.md)）虽推导了多步缓存惩罚与级联盈亏平衡点 $p^*$，但离线仿真器此前仅跑过 4 组合成场景算术，尚未检验真实编码 Agent 轨迹上的两项决定性变量：
1. **跨模型同题真实升级率与费用相关性**：廉价模型答错而升级的那批题，是否正好也是前沿模型最烧钱的难题？
2. **静默错改（Silent Wrong-Patch）失效模式**：廉价模型跑完自称 `exit_status == "Submitted"` 却实际 `resolved == False` 时，没有外部测试预言机根本不会触发升级。

本轮从 MIT 开源数据集 [tarsur385/swebench-verified-trajectories](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories) 按排序后的全部 500 道 SWE-bench Verified 题目**等步长均匀抽取 40 道真题**（首题 `astropy__astropy-12907`、末题 `sympy__sympy-22714`，覆盖 `astropy`/`django`/`matplotlib`/`pytest`/`scikit-learn`/`sphinx`/`sympy` 等仓，无按结果挑题），为每道题拉取 4 个模型的完整原始 `.traj.json`（共 160 条真实轨迹），提取真实 `resolved` 真值、`exit_status`、`api_calls`、`instance_cost_usd` 及原始文件 SHA-256 与上游直链，固化为离线配对语料 [`experiments/model-routing-cascade-sim/public_paired_traces/paired_manifest.json`](../../experiments/model-routing-cascade-sim/public_paired_traces/paired_manifest.json)。

## 2. 40 题真实跨模型配对实测结果

在 [`experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py`](../../experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py) 中新增 `replay-paired` 子命令，在同一批 40 道真题上对比三种策略：
- **Always-Frontier**：全量直跑前沿模型；
- **Oracle-Verified Cascade**：先跑廉价模型；若 `resolved == False`（被确定性测试预言机拦截），则升级补跑前沿模型（升级题双付 `cheap_cost + frontier_cost`）；
- **No-Oracle Cascade（仅按 `exit_status` 升级）**：先跑廉价模型；仅当 `exit_status != "Submitted"`（如 `LimitsExceeded`/崩溃）时才升级前沿。

### 2.1 模型对 A：`claude-4.5-haiku-high` → `claude-opus-4.6`（实付单题价差仅 1.77×）

| 策略 | 通过数 / 40 | 通过率 | 实付总费用 | 相对 Always-Frontier | 关键实测指标 |
|---|---|---|---|---|---|
| Always-Cheap (`haiku-4.5-high`) | 28 / 40 | 70.0% | `$14.1215` | +43.5%（省） | 均调用 **67.8** 次/题（Opus 的 2.27× 步数膨胀） |
| **Always-Frontier (`opus-4.6`)** | **32 / 40** | **80.0%** | **`$25.0113`** | **基线** | 均调用 **29.9** 次/题，单题均价 `$0.6253` |
| **Oracle-Verified Cascade** | **34 / 40** | **85.0%** | **`$27.6558`** | **-10.6%（反贵）** | $p_{\text{real}}=30.0\%$、$p^*_{\text{avg}}=43.5\%$、**$w_{\text{esc}}=54.1\%$** |
| **No-Oracle Cascade（仅退出码）** | **28 / 40** | **70.0%** | **`$14.1215`** | **+43.5%（省钱但崩质）** | 升级 **0/40**，静默错改 **12/40（30.0%）**，通过率 **-10.0pp** |

- **互补性拆分**：双方都对 `26`、仅 Haiku 对 `2`、仅 Opus 对 `6`、双方都错 `6`。
- **关键反直觉发现（选择偏差税 `+24.1pp`）**：
  - Haiku 虽标称单价低，但 `high` 推理档平均跑了 `67.8` 次 API 调用（Opus 仅 `29.9` 次），导致实付单题均价达到 `$0.3530`，与 Opus（`$0.6253`）只拉开 **1.77×** 价差，$p^*_{\text{avg}} = 1 - 14.1215/25.0113 = 43.5\%$。
  - 更致命的是，Haiku 答错需要升级的 12 道题（占题量 `30.0%`），在 Opus 上单题均价高达 **`$1.1279`**，而 Haiku 答对的 28 道题在 Opus 上仅 **`$0.4099`**（**2.75×** 差距）。于是 30% 的题量吃掉了 Opus 总费用的 **`54.1%`**（$w_{\text{esc}}$）。
  - R44 的均值独立公式预测可省 `43.5% - 30.0% = +13.5%`，但真实结果是 **反亏 `-10.6%`**（偏差税 `24.1pp`）。

### 2.2 模型对 B：`gpt-5-mini` → `gpt-5.2-codex`（实付单题价差 11.72×）

| 策略 | 通过数 / 40 | 通过率 | 实付总费用 | 相对 Always-Frontier | 关键实测指标 |
|---|---|---|---|---|---|
| Always-Cheap (`gpt-5-mini`) | 22 / 40 | 55.0% | `$1.8417` | +91.5%（省） | 均调用 **19.6** 次/题，单题均价 `$0.0460` |
| **Always-Frontier (`gpt-5.2-codex`)** | **29 / 40** | **72.5%** | **`$21.5763`** | **基线** | 均调用 **35.5** 次/题，单题均价 `$0.5394` |
| **Oracle-Verified Cascade** | **31 / 40** | **77.5%** | **`$14.5528`** | **+32.5%（真省且提质）** | $p_{\text{real}}=45.0\%$、$p^*_{\text{avg}}=91.5\%$、**$w_{\text{esc}}=58.9\%$** |
| **No-Oracle Cascade（仅退出码）** | **22 / 40** | **55.0%** | **`$1.8417`** | **+91.5%（省钱但崩质）** | 升级 **0/40**，静默错改 **18/40（45.0%）**，通过率 **-17.5pp** |

- **互补性拆分**：双方都对 `20`、仅 Mini 对 `2`、仅 Codex 对 `9`、双方都错 `9`。
- **为何这组真省钱**：同样存在难易度-费用正相关——升级的 18 题在 Codex 上单题均价 `$0.7062`，未升级的 22 题仅 `$0.4030`（**1.75×**），带来 `+13.9pp` 选择偏差税（均值预测省 `+46.5%`，实际省 `+32.5%`）。但由于实付价差高达 **11.72×**（$p^*_{\text{avg}}=91.5\%$），扣除选择偏差后 $w_{\text{esc}}=58.9\%$ 仍远低于 `91.5%`，因此有预言机级联实现**成本省 32.5%＋通过率反超 +5.0pp**的双赢。

## 3. 对 R44 公式的正式纠偏与官方实现交叉核查

1. **盈亏平衡判据纠偏（计入难易度-费用协方差）**：
   多题批处理下，廉价→前沿级联真正省钱的充要条件不是题数升级率 $p_{\text{real}} < p^*_{\text{avg}}$，而是**按前沿费用加权的升级占比 $w_{\text{esc}}$ 小于均值盈亏点**：
   $$w_{\text{esc}} = \frac{\sum_{i \in \text{esc}} C_{\text{frontier}, i}}{\sum_{i} C_{\text{frontier}, i}} < 1 - \frac{\sum_{i} C_{\text{cheap}, i}}{\sum_{i} C_{\text{frontier}, i}} = p^*_{\text{avg}}$$
   因 $\text{Cov}(\mathbf{1}_{\text{cheap fails}}, C_{\text{frontier}}) > 0$，真实场景下普遍有 $w_{\text{esc}} > p_{\text{real}}$（本轮两组分别高出 `+24.1pp` 与 `+13.9pp`）。**若前沿/廉价实付单任务价差不足 3×–5×，级联大概率不省钱**。
2. **官方实现与社区反例核查（2026）**：
   - **Claude Code 官方 Prompt Caching 文档**（[`code.claude.com/docs/en/prompt-caching`](https://code.claude.com/docs/en/prompt-caching)）：将「切换模型（`/model`）」与「指定模型的 Skill/命令」直接列在 **Actions that invalidate the cache** 下；每个模型维护独立缓存，`opusplan` 每次在 Plan 与执行模式间切换模型都会令缓存失效，官方因此在 v2.1.238 起在热缓存期内切模型前主动告警并提供 `PreModelSwitch` hook。
   - **LiteLLM `#50482`**（[`BerriAI/litellm#50482`](https://github.com/BerriAI/litellm/issues/50482)，2026-11-06，`litellm 1.108.1`）：反映网关层缺乏原生 `cascade_router` 时，用户手动串联便宜模型/裁判/前沿模型会把单次任务拆成 2–3 条孤立账单，导致预算与归因失真。
   - **RouteLLM 2025-02 修订与 AI Engineer 路由综述**（[`ai.engineer/topics/model-routing-and-llm-gateways`](https://ai.engineer/topics/model-routing-and-llm-gateways)）：仅靠 Chatbot Arena 偏好训练的分类路由器在 MMLU/GSM8K 等硬任务上可退化至接近随机；且客户端/网关/SDK 多层未协调重试会把调用次数相乘（`3 × 3 = 9`）。
   - **Khimananda Oli（2026-10-30）**（[`khimananda.com/blog/llm-model-routing-and-cascading-cut-cost-without-cutting-quality`](https://khimananda.com/blog/llm-model-routing-and-cascading-cut-cost-without-cutting-quality)）：明确指出级联只能拦截「它检测得出的坏答案」，且每次升级都要白付已被丢弃的廉价尝试费。

## 4. 读者决策矩阵：谁该直跑前沿、谁可用级联

| 读者场景 | 推荐策略 | 硬前提 / 撤回门槛 |
|---|---|---|
| 缺少自动化单测/复现脚本（开放式重构、探索性需求、文档/架构设计） | **直跑前沿（Always-Frontier）** | 禁止无预言机级联：实测 `Submitted` 静默错改率 30%–45%，会无声吞掉通过率 |
| 廉价模型开了高推理档/多步循环，实付单任务价差 `< 3×`（如 `haiku-4.5-high` vs `opus-4.6` 的 1.77×） | **直跑前沿**（或改用隔离短前缀子 Agent 做只读检索） | 实测即便有完美测试预言机仍反贵 `+10.6%`；除非你明确愿意多花钱换互补性 `+5pp` 通过率 |
| 有强本地确定性验收（单测 + 类型检查 + 复现用例）**且**前沿/廉价实付单任务价差 `>= 5×–10×`（如 `gpt-5-mini` vs `gpt-5.2-codex` 的 11.72×） | **有预言机级联（Oracle-Verified Cascade）** | 必须先抽样 20–40 题核验 $w_{\text{esc}} < p^*_{\text{avg}}$，不可只看题数升级率 $p_{\text{real}}$ |

## 5. 可复验命令与未验证边界

```bash
# 1) 离线复跑 40 题真实跨模型配对回放
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py replay-paired

# 2) 运行 22 项无 assert 回归自测（常规与 python -O 均可）
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py --selftest
python -O experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py --selftest
```

- **未验证边界**：① 本次配对回放复用了上游已完成的独立单题轨迹实付费用，未在线实测端到端路由延迟、串行级联墙钟等待时间或实时 Prompt Cache TTL 命中波动；② 未训练或在线评测自建机器学习路由分类器（如 RouteLLM / 矩阵分解路由器）；③ 本轮外部独立盲评后端额度耗尽，独立盲评标为**「未评」**。
