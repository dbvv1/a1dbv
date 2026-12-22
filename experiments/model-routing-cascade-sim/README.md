# Coding Agent 多模型分级路由 vs 级联离线仿真与真实配对回放器

零依赖 Python 3 标准库离线工具，包含两套可复验能力：

1. **多步轨迹仿真（`simulate` / `demo-synthetic`）**：对比多步编码任务轨迹（JSONL）在四种策略下的费用、延迟与 Prompt Cache 冷启动惩罚（`all_frontier`、`role_routing_naive`、`role_routing_cache_aware`、`cheap_to_frontier_cascade`）及弱规划返工放大；
2. **真实跨模型配对回放（`replay-paired`）**：基于 MIT 公开数据集 [`tarsur385/swebench-verified-trajectories`](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories) 均匀抽样的 **40 道完全相同 SWE-bench Verified 真题**（4 模型共 160 条真实轨迹，固化于 `public_paired_traces/paired_manifest.json` 含上游直链与原始 SHA-256），实测对比：
   - **Always-Frontier**：全量直跑前沿；
   - **Oracle-Verified Cascade**：有确定性测试预言机捕获失败并升级前沿，自动计算题数升级率 $p_{\text{real}}$、**按费用加权升级占比 $w_{\text{esc}}$**、均值盈亏点 $p^*_{\text{avg}}$ 与难易度选择偏差税；
   - **No-Oracle Cascade（仅按 `exit_status != Submitted` 升级）**：量化廉价模型「静默错改（`Submitted` 但 `resolved=False`）」造成的通过率塌缩。

## 快速使用

```bash
# 运行 32 项无 assert 回归自测（常规与 python -O 均可，支持 --json）
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py --selftest --json
python -O experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py --selftest --json

# 离线复跑 40 题真实跨模型配对回放，或直接配对两个目录的原始 Claude Code / Codex CLI 轨迹
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py replay-paired
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py replay-paired --cheap-traces-dir ./cheap_runs --frontier-traces-dir ./frontier_runs --json

# 运行 4 组典型合成场景对比（健康隔离路由 / 中途切模型缓存抖动 / 高升级率级联反亏 / 弱规划返工放大）
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py demo-synthetic

# 对 Claude Code stream-json / 会话 JSONL、Codex CLI exec --json、SWE-bench JSONL、.traj.json 或 OTel 轨迹运行仿真
python experiments/model-routing-cascade-sim/simulate_routing_and_cascade.py simulate path/to/trace.jsonl --ttl-sec 300
```

## 40 题真实配对回放摘要

- **`claude-4.5-haiku-high` → `claude-opus-4.6`**（实付单题价差仅 **1.77×**，因 Haiku 高推理档均调用 `67.8` 次 vs Opus `29.9` 次）：Always-Frontier `80.0%`（`$25.0113`）；Oracle-Verified Cascade 通过率 `85.0%` 但总费 `$27.6558`（**-10.6% 反贵**——虽 $p_{\text{real}}=30.0\% < p^*_{\text{avg}}=43.5\%$，但升级题在 Opus 上贵 `2.75×` 使 $w_{\text{esc}}=54.1\%$）；No-Oracle Cascade 升级 `0/40`，静默错改 `30.0%`，通过率跌至 `70.0%`。
- **`gpt-5-mini` → `gpt-5.2-codex`**（实付单题价差 **11.72×**）：Always-Frontier `72.5%`（`$21.5763`）；Oracle-Verified Cascade 通过率 `77.5%` 且总费 `$14.5528`（**+32.5% 真省**，$p_{\text{real}}=45.0\% \to w_{\text{esc}}=58.9\% < p^*_{\text{avg}}=91.5\%$）；No-Oracle Cascade 升级 `0/40`，静默错改 `45.0%`，通过率跌至 `55.0%`。

## 输入 JSONL 字段（`simulate`）

每行一个 JSON 对象：
- `step_id`（字符串）：步骤标识
- `role`（必填）：`navigate` | `plan` | `implement` | `review`
- `shared_prefix_tokens` / `new_input_tokens` / `output_tokens`（非负整数）
- `escalation_prob`（0.0–1.0，默认 0.2）：级联时廉价尝试失败需升级前沿的概率
- `isolated_subagent`（布尔，默认 `false`）与 `subagent_prefix_tokens`（默认 4000）：仅用于 `navigate` 独立短前缀子 Agent
- `weak_plan_defect_prob`（0.0–1.0）与 `rework_multiplier`（默认 1.0）：弱规划触发下游返工的概率与倍数
- `elapsed_since_prev_sec`（默认 25.0）：距上一步耗时，超过 `--ttl-sec` 时缓存失效

## 适用边界（未验证声明）

`simulate` 仅做离线单价与缓存算术；`replay-paired` 复用 MIT 公开独立轨迹或 `docs/22` 校准后两臂实测 JSONL。**在线实时路由延迟、串行级联墙钟等待时间、跨供应商实时缓存 TTL 命中率及自建路由分类器训练均标为「未验证」**。详尽分析见 [`docs/research/2026-12-12-model-cascade-real-paired-replay.md`](../../docs/research/2026-12-12-model-cascade-real-paired-replay.md)、[`docs/research/2026-12-12-model-routing-vs-cascading-audit.md`](../../docs/research/2026-12-12-model-routing-vs-cascading-audit.md) 与 [`docs/research/2026-12-17-budget-breaker-cache-and-routing-oss-trial.md`](../../docs/research/2026-12-17-budget-breaker-cache-and-routing-oss-trial.md)。
