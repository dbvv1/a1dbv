# 编码 Agent 失控循环（Tokenmaxxing）与三层机械预算熔断审计（2026-12-12）

> 归属主题：通用 AI Coding（成本治理与长程护栏）  
> 对应文档：[02 模型与成本](../02-models-and-cost.md)、[06 Hooks 与护栏](../06-hooks-and-guardrails.md)  
> 配套离线门禁：`experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py`

## 1. 一手实证汇总

| 来源与日期 | 核心事实 / 实证数据 | 对工程落地的直接含义 |
|---|---|---|
| [Zylos Research — AI Agent Cost Engineering](https://zylos.ai/research/2026-05-02-ai-agent-cost-engineering-token-economics/)（2026-05-02） | 记录一起双 Agent 均未设预算上限的失控循环：**告警触发了但无人及时处理，循环持续运行 264 小时**才被人工停止。提出「告警依赖人工，熔断器不依赖人工；预算执行必须机械化」及三层防线（Session 上限、单 Agent 日限额、账户全局速率断路）与优雅断路语义。 | 不能把邮件/Slack 账单告警当成本安全边界；必须在调用层强制机械断路，且断路时保留会话现场供事后排障，而非简单 `kill -9`。 |
| [Guild — What Is an AI Agent Control Plane?](https://www.guild.ai/blog/product/what-is-an-ai-agent-control-plane)（2026-05-01） | 披露 Uber CTO Praveen Neppalli Naga 于 **2026 年 4 月**确认公司全年 AI 编程工具预算已在 4 月告罄（约 95% 工程师月度使用、70% 提交代码由 AI 生成，人均 API 费用达 **\$500–\$2,000/月**），称此为 **tokenmaxxing**。 | 没有按 Agent/会话分配硬预算与控制面拦截层时，高采纳率会直接转化为不可预测的组织级预算击穿。 |
| [OCP — AI Fabric for Agentic AI Whitepaper 2026-v1.0](https://www.opencompute.org/wp-content/uploads/2026/10/AI-Fabric-for-Agentic-AI-Whitepaper-2026-v1.0-Final.pdf)（2026-10） | 将**分层检查点（Hierarchical Agent Checkpointing, HAC）**与架构级 **Circuit Breaker** 结合，既控制失控 Agent 安全终止，又压低恢复延迟；同时指出多轮上下文堆积会带来二次方级预填充开销。 | 熔断器必须与结构化检查点配对：截断失控循环的同时保留最近一次有效状态，避免重试从零重跑再次烧钱。 |
| [Claude Code Changelog](https://code.claude.com/docs/en/changelog)（2026-12-11）、[Trigger.dev](https://trigger.dev/blog/10-claude-code-tips-you-did-not-know)（2026-03-12）、[claude-code-ultimate-guide](https://github.com/FlorianBruniaux/claude-code-ultimate-guide/blob/main/guide/core/ai-design-patterns.md)（2026-10-28） | 无头模式提供 `-p`、`--max-turns`、`--max-budget-usd` 及子 Agent `maxTurns`；但实证与文档明确指出：**它们属于固定有界执行上限，并非完整熔断器**——不检测重复同错或零进展空转，`--max-turns` 无默认值且不计费，`--max-budget-usd` 基于客户端估算，官方提示实际费用可能超过设定上限。 | 仅配置 `--max-turns` / `--max-budget-usd` 只能兜底单次极端账单，无法阻止「在预算内反复撞同一错误」或「脚本重启绕过单次上限」；必须叠加行为异常与跨会话日配额。 |
| [Micheal Lanham — AGI is a Billing Event](https://medium.com/@Micheal-Lanham/agi-is-a-billing-event-4e2f365c7e86)（2026-09-17）、[Waxell Circuit Breaker Pattern](https://www.waxell.ai/blog/ai-agent-circuit-breaker-pattern) | 指出长上下文阶梯定价悬崖（如部分模型超过 **272K input tokens** 后，整次请求从第 1 个 token 起输入/缓存按 2×、输出按 1.5× 计费）及真实隔夜失控循环单夜烧掉 **\$437** 的案例。 | 预算门禁除了累计金额，还应对单步上下文跨过阶梯阈值（如 272K）发出预警，防止单轮费用非线性跳涨。 |
| [Stingrai — Agentic AI Pentesting 2026](https://www.stingrai.io/blog/agentic-ai-pentesting-2026)（2026-05-26）、[Apart Research Incident Response Sprint](https://apartresearch.com/sprints/ai-incident-response-sprint-2026-09-11-to-2026-09-13)（2026-09-11） | OWASP Top 10 for LLM Applications 2026 将失控循环与资源耗尽列为 **LLM06:2026 Unbounded Consumption**；同时提醒**暂停 Agent 并不自动撤销已授权的在途工具调用**，需接收端 epoch 校验与共享暴露预算。 | 优雅检查点必须显式记录断路时刻是否存在在途工具调用（`in_flight_revocation_required`），提示编排器执行接收端撤销。 |

## 2. 三层机械防线与反例边界

1. **Layer 1 · 单会话硬上限（Session Ceiling）**：按任务预期正常成本的 **2–5×** 设定单会话美元与 token 硬顶（例如日常编码会话 `$10` / `1.5M tokens`），在客户端估算基础上留出 15%–25% 缓冲以吸收计费误差。
2. **Layer 2 · 单 Agent 日配额（Per-Agent Daily Cap）**：按 `(agent_id, day)` 聚合跨会话累计费用（例如 `$25/日`），专门拦截「单个会话触发 L1 退出后，外层守护脚本自动重启继续烧钱」的绕过路径。
3. **Layer 3 · 零进展与死循环异常熔断（Spend-Rate & Loop Anomaly）**：
   - **重复同错**：连续 `K >= 3` 步出现相同 `(tool_name, error_sig)` 且工具失败；
   - **重试放大**：单步 `retry_count >= 5` 或连续零进展重试累计 `>= 8`；
   - **高耗零进展**：连续 `W >= 4` 步无文件修改且无任务进度增量，同时窗口内烧掉 `>= 40,000 tokens` 且 `>= $0.50`（加设最低消耗门槛可避免对轻量只读探查误熔断）。
4. **优雅断路语义（Graceful Trip）**：断路时只停止继续发起 LLM/工具调用，保留 `preserved_last_good_step`（最近一次成功且有产出的步骤）、估算省费与 `in_flight_revocation_required` 标记，写入结构化检查点 JSON 交由编排器或人类升级。

## 3. 离线门禁与合成对比验收

`experiments/agent-budget-circuit-breaker/check_agent_budget_circuit_breaker.py` 使用纯 Python 3 标准库实现了上述三层规则与 14 项无 `assert` 自测（兼容 `python -O`）。

- **合成失控循环（`runaway_tokenmaxxing_loop`）**：18 步会话（前 2 步正常编码，第 3 步起陷入 `run_migration:E_SCHEMA_LOCK_TIMEOUT` 死循环且上下文持续膨胀，无熔断总开销 `$48.60` / `2,803,900 tokens`）在第 **5** 步被 `L3_REPEAT_ERROR_LOOP` 机械拦截，保留 `preserved_last_good_step = 2`，标记 `in_flight_revocation_required = true`，拦截后仅花费 `$3.36`，估算止损 **`$45.24`（93.1%）** / `2,592,200 tokens`。
- **健康长程会话（`healthy_long_horizon_session`）**：14 步真实节奏会话（含 2 次单步测试/类型失败但下一步即修复推进，总开销 `$5.65`）完整跑通，**`0` 次误熔断**。

## 4. 适用边界与「未验证」声明

- **已验证（本地离线）**：三层预算与死循环判据逻辑、跨重启日配额聚合、结构化检查点落盘、合成失控与健康会话的零误报对比（常规与 `python -O` 自测全过）。
- **未验证**：
  1. 云端 API 网关（如企业代理/LLM Gateway）实时计费拦截延迟与精确账单对账误差；
  2. 多租户并发场景下接收端在途工具调用（in-flight tool call）的真实撤销协议；
  3. 独立多模型盲评（当前本地盲评后端额度受限，本轮未产出盲评分数）。
