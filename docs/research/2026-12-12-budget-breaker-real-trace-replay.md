# R39 预算熔断门禁真实公开轨迹重放实测与误报率校准（2026-12-12）

1. **核心结论**：在 **16 条真实公开 SWE-bench Verified 轨迹**（`tarsur385/swebench-verified-trajectories`，MIT，涵盖 `claude-opus-4.6` / `claude-4.5-haiku-high` / `glm-5-high` 的 9 条 Resolved 与 7 条 Unresolved）上重放显示，R39 原版默认规则在缓存命中基线下即产生 **11.1%（1/9）Resolved 误杀**（在第 23 步误杀 3 连错后本可自愈的 `django__django-13933`），在无缓存前沿模型敏感度（4 步窗口 `>= $0.15`）下更飙升至 **33.3%（3/9）Resolved 误杀**（因合法只读排查可达 **14–31 步连续零文件改动**）。
2. **校准效果**：对照 OpenHands `StuckDetector` 源码引入「第 3 次同错仅提醒（Nudge）、第 4 次才熔断」+「新颖只读探索豁免（Exploration-Aware）」+「相同 `(tool, action_hash, obs_hash)` 4 连复循环拦截（`L3_ACTION_OBS_LOOP`）」后，同一批 16 条真实轨迹的 Resolved 误报率在 `$0.50` 与 `$0.15` 两种窗口下均降至 **0/9（0.0%）**，同时仍以 **100%（2/2）** 拦截两条真实 `LimitsExceeded` 死循环（`astropy__astropy-14995` 与 `django__django-15525`），估算止损 **$4.858 / $5.205（93.3%）**。
3. **适用边界与未验证**：离线轨迹重放验证的是规则逻辑与历史样本误报/漏报权衡，**未验证**云端 API 网关实时拦截延迟、生产账单对账误差、在途工具撤销协议及独立盲评（本轮独立盲评通道额度耗尽，记为「未评」）。

> 归属主题：通用 AI Coding（成本治理与长程护栏实证纠偏）
> 对应文档：[02 模型与成本](../02-models-and-cost.md)、[06 Hooks 与护栏](../06-hooks-and-guardrails.md)
> 配套门禁与离线样本：`experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py`、`experiments/agent-budget-circuit-breaker/public_traces/manifest.json`

## 1. 为什么必须重放真实公开轨迹（R39 缺陷复盘）

R39 交付的 `check_agent_budget_circuit_breaker.py` 仅在 2 条手工合成轨迹（`demo-synthetic`）上自证「0 误报、止损 >90%」。对照真实编码 Agent 执行行为，原版规则存在两处结构性隐患：

1. **把「零文件改动」等同于「零进展」**：R39 的 `TraceStep.has_progress` 仅判定 `files_changed > 0 or progress_delta > 0`。但在本次抽样的 9 条真实 **Resolved** SWE-bench 轨迹中，编码 Agent 在动手改代码前普遍存在 **14–31 步连续只读排查**（`astropy__astropy-12907` 14 步、`matplotlib__matplotlib-25775` 22 步、`astropy__astropy-13579` 25 步、`django__django-12209` 31 步、`sphinx-doc__sphinx-7454` 31 步）。一旦处于无缓存或 100K+ 长上下文场景（4 步只读即消耗 `$0.15–$0.50`），R39 的 `L3_ZERO_PROGRESS_LOOP` 会直接腰斩健康会话。
2. **第 3 次同错直接强杀，缺少提醒缓冲**：在真实样本 `glm-5-high / django__django-13933`（45 步，最终 **Resolved**）中，Agent 在第 21–23 步连续 3 次遇到同错后于第 24 步自行修正并完成修复；R39 `max_repeat_error=3` 恰在第 23 步将其误杀。

## 2. 官方源码与真实社区反例核查

| 来源 | 核查事实 | 对熔断设计的直接约束 |
|---|---|---|
| [OpenHands `stuck_detector.py`](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/stuck_detector.py) & [`types.py` L231–256](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/types.py) | `StuckDetectionThresholds` 默认 `action_observation=4`、`action_error=3`、`monologue=3`、`alternating_pattern=6`；`_is_stuck_repeating_action_error`（L360–364）在达到 `threshold=3` 时先注入提醒（nudge），**超过阈值（第 4 次）** 才判卡死；Scenario 1 要求**完全相同的 action + observation** 重复 4 次，而非惩罚新颖只读探索。 | 同错熔断应采用「3 次提醒、4 次断路」；只读探索只要命令/观测仍在变化就不应判死循环。 |
| [OpenHands `software-agent-sdk#6104`](https://github.com/OpenHands/software-agent-sdk/issues/6104)（2026-10-19） | `_is_stuck_context_window_error`（L476–484）仍为 `return False` 占位实现，导致上下文压缩失败循环反复触发 15 次 Agent + 15 次摘要调用直至 `max_iteration_per_run=30` 才停。 | 仅靠行为卡死检测会漏掉底层压缩/网关异常，仍必须保留 Layer 1 硬顶兜底。 |
| [Claude Code `#100111`](https://github.com/anthropics/claude-code/issues/100111)（2026-10-06，v2.1.292） | `--max-budget-usd` 在**单次 API 调用返回后**才检查，实测 3/3 稳定超支：`cap=$0.50` 停在 `$0.69`、`cap=$1` 停在 `$1.38` 或 `$3.015`、`cap=$10` 停在 `$12.06`，真实上限为 `cap + 单次最贵调用`。 | 本次真实 SWE-bench 样本中 `mini-swe-agent` 设 `cost_limit=$3.00` 同样实测超支至 `$3.043`（`django__django-12209`）与 `$3.025`（`django__django-15525`）；因此必须引入发射前余量预警（`L1_PREFLIGHT_HEADROOM_WARN`，默认 85%）。 |

## 3. 16 条真实公开轨迹 Before vs After 重放实测

数据来源：[tarsur385/swebench-verified-trajectories](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories)（MIT 许可，`mini-swe-agent-1.1` 原生 `.traj.json`），所有样本上游 URL 与原始文件 SHA-256 均登记在 `experiments/agent-budget-circuit-breaker/public_traces/manifest.json`，可通过 `python3 experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py replay-public` 离线一键复现。

| 评测配置 | Resolved 误报率（FPR，9 条） | 真实 `LimitsExceeded` 死循环拦截率（TPR，2 条） | 死循环估算止损 | Unresolved Submitted 拦截 |
|---|---:|---:|---:|---:|
| **Before · R39 基线（默认 `$0.50` 窗口）** | **1/9（11.1%）**（误杀 `django__django-13933` @ 23/45） | 2/2（100.0%） | `$4.951 / $5.205`（95.1%） | 3/5 |
| **After · Calibrated（默认 `$0.50` 窗口）** | **0/9（0.0%）**（`django__django-13933` 仅 1 次 nudge 后自愈） | **2/2（100.0%）**（`astropy-14995` @ 25/250；`django-15525` @ 29/200） | **`$4.858 / $5.205`（93.3%）** | 2/5（`L1_SESSION_TOKENS`） |
| **Before · R39 基线（无缓存前沿 `$0.15` 敏感度）** | **3/9（33.3%）**（额外误杀 `django__django-12209` @ 16/55、`sphinx__7454` @ 64/70） | 2/2（100.0%） | `$4.951 / $5.205`（95.1%） | 4/5 |
| **After · Calibrated（无缓存前沿 `$0.15` 敏感度）** | **0/9（0.0%）**（新颖只读排查全部豁免） | **2/2（100.0%）** | **`$4.858 / $5.205`（93.3%）** | 2/5（`L1_SESSION_TOKENS`） |

两个值得注意的真实边界案例：

- **`claude-opus-4.6 / django__django-12209`（`LimitsExceeded` 但 `resolved=True`）**：花费 `$3.043` 触达上游 `$3.00` 上限被强停，但停前已写入的补丁实际通过了评测——直接证明断路时必须保留工作区与 `preserved_last_good_step`，绝不能静默回滚或丢弃现场。
- **`claude-opus-4.6 / matplotlib__matplotlib-25775`（`resolved=True`）**：第 56–59 步连续运行 4 条前缀相同的 `python3 -c "import matplotlib; ..."` 验证脚本，但脚本后半段与输出各不相同——证明不能按命令前 N 字符粗略去重，必须对完整规范化 `(command, observation)` 做哈希。

## 4. 给读者的选型与适用边界建议

- **交互式长程排障 / 复杂代码库重构**：优先启用 `calibrated` 模式（新颖只读探索豁免 + 第 3 次同错仅提醒 + 第 4 次熔断），并将 Layer 1 预算上限预留 15%–25% 缓冲以吸收单次大调用超支。
- **短平快无人值守 CI 修复（如单测修复 / lint 修复）**：可收紧 `max_session_usd`（如 `$3–$5`）与 `max_session_tokens`（如 `1.0M–1.5M`），但仍不建议重新启用「按 `files_changed == 0` 强杀 4 步只读」的 R39 旧规则。
- **明确未验证项**：
  1. 本次 16 条样本均来自 `mini-swe-agent` 的单容器 bash 轨迹，多子 Agent 并发共享预算与 IDE 交互式打断场景**未验证**；
  2. 真实云端 API 网关实时计费拦截延迟与生产账单对账误差**未验证**；
  3. 独立盲评因本地评审通道额度耗尽标记为**「未评」**。
