# OpenTelemetry GenAI 追踪驱动调试与 MAST/TRAIL 静默失败回归闭环核查记录（2026-12-12）

> 核查日期：2026-12-12 · 目标：核查 2025–2026 年编码 Agent 追踪驱动调试、执行溯源（Execution Provenance）、MAST/TRAIL 失败分类与 OpenTelemetry GenAI 语义约定的一手文献，建立「HTTP 200 / 绿灯静默失败 → OTel Span 根因定位 → 最小确定性回归夹具」闭环，并落地零依赖离线轨迹分析器 `experiments/agent-trace-debugger-gate/`。

## 1. 一手研究与规范核查

### 1.1 为什么「最终结果绿灯 / HTTP 200」掩盖了大量 Agent 事故
- **执行溯源与证据追踪框架（`arXiv:2606.04990`，Yiqi Wang 等，2026-06-03 初版 / 2026-10-15 v6）**：提出把 Agent 运行过程建模为带类型的**执行溯源图（Execution Provenance Graph）**，并将**证据追踪（Evidence Tracing）**定义为其在证据支持关系上的投影。论文 §4.1 强调**工具调用、参数血缘与输出溯源（Tool-Call, Argument, and Output Provenance）**——仅检查「工具本身是否被授权」不够，合法工具若收到幻觉参数或陈旧/受污染上下文，仍会在 HTTP 200 下造成静默错改。
- **MAST 多 Agent 失败分类（`arXiv:2612.05702v1` 综述引用，150 条专家深读轨迹 + MAST-Data 1,642 条标注轨迹）**：将多 Agent 失败归为 **3 大类 14 种模式**：① **规格与系统设计缺陷（Specification / System Design，占 41.77%）**；② **Agent 间对齐失调（Inter-Agent Misalignment）**；③ **任务验证不足（Task Verification，含漏检错误与过早终止）**。实测主流多 Agent 框架失败率达 **41%–86.7%**，且论文明确指出「单靠换更强基座模型无法解决系统设计与验证层缺陷」。
- **TRAIL 轨迹归因定位（Deshpande 等，`arXiv:2505.08638`）**：在推理/规划/执行三维分类下对 148 条单/多 Agent 轨迹标注 841 处错误，实测长上下文模型直接读整条日志定位根因 span 的准确率仅约 **11%**——这直接反驳了「把整份原始 JSONL 贴回 LLM 就能自动排障」的直觉，证明必须用确定性 Span 规则先缩小可疑边界。
- **静默失败起源定位（`arXiv:2609.10548` & `arXiv:2610.06163v1`，2026-09/10）**：在 6 个开源 Agent 框架 × 6 个基座模型生成的 **3,684 条通过测试的有效修复轨迹**中，检出 **95 例已确认的静默失败（Passing Tests Hides Vulnerabilities）**，并验证对首个偏离 Span 定位（SAGE 定位率 97.89%，93/95）比仅看终态输出更有效。
- **核实说明（诚实标注未检出项）**：关于「Zylos 2026-04-30 统计 591 起事故中 88% 源于基础设施/护栏/可观测缺失、多 Agent 调试耗时 3–5×」的二级转述，本次开放网页检索**未能定位到可公开核验的一手原帖**，本知识库不将其作为已核实统计数字引用（标为 **「未核实原帖」**），所有工程决策均以已核验的 `arXiv:2606.04990`、MAST、TRAIL、`arXiv:2610.06163v1` 与 OpenTelemetry 规范为据。

### 1.2 OpenTelemetry GenAI 语义约定（2026）与 `traceAI` 采集边界
- **统一 Span 树与命名空间（`gen_ai.*`，当前为 Development 稳定性，务必锁定采集 SDK 版本）**：
  - 根 Span：`gen_ai.operation.name = "invoke_agent"`（配合 `gen_ai.agent.id` / `gen_ai.agent.name` / `gen_ai.conversation.id`）；可选规划子 Span `plan`；
  - 模型调用 Span：`gen_ai.operation.name = "chat"`（`CLIENT`，属性 `gen_ai.provider.name` 已取代旧 `gen_ai.system`，关键诊断字段 `gen_ai.response.finish_reasons` 为**字符串数组**如 `["stop"]` / `["tool_use"]` / `["length"]`，`error.type` 对应 GenAI 侧 5xx/限流/拒答）；
  - 工具执行 Span：`gen_ai.operation.name = "execute_tool"`，必须携带 `gen_ai.tool.name`、`gen_ai.tool.call.id`（用于把调用与返回严格配对）及按需开启脱敏的参数/输出属性。
- **默认隐私与零侵入采集（GitHub Copilot Enterprise OTel 参考、Future AGI `traceAI` Apache-2.0 仓库）**：
  - OTel GenAI 规范默认不采集完整 Prompt/Response 正文（opt-in）；`future-agi/traceAI`（支持 80 类框架集成与 Node.js `@traceai/auto` 零代码预加载）亦提供 `FI_HIDE_INPUTS=true`、`FI_HIDE_OUTPUTS=true`、`FI_HIDE_ERROR_DETAILS=true` 开关，防止线上追踪管道泄露凭据或隐私代码。
  - **关键提醒（Lyzr 2026-10-04）**：可观测性本身不是控制面——Trace 负责定位与留证，阻断与防复发必须靠「导出最小确定性回归夹具 + CI 门禁」完成闭环。

## 2. 「HTTP 200 静默失败 → OTel Span 根因定位 → 最小回归夹具」闭环

1. **采集最小必要 Span 骨架**：保证每个 `invoke_agent` 根 Span 下都能沿 `parent_span_id` 串起 `chat` 与 `execute_tool`（含 `gen_ai.tool.name`、`gen_ai.tool.call.id`、`gen_ai.response.finish_reasons`、`error.type`、工具 `exit_code` 与文件读写版本哈希）。
2. **确定性离线筛查四类高频静默失败**（不先交长上下文 LLM 盲猜）：
   - **`TOOL_LOOP`（工具死循环）**：相同 `(tool, args)` 连续重复达到阈值（默认 >=3 次）或出现 `A -> B -> A -> B` 无进展震荡；
   - **`STALE_CONTEXT_OVERWRITE`（陈旧上下文覆写）**：写工具携带的 `base_hash` / `expected_version` 与工作区最新观测版本不匹配，或先前的读取已被中途写操作作废却仍按旧状态覆写；
   - **`PARAMETER_HALLUCINATION`（参数幻觉）**：工具参数违反声明 Schema（缺失必填键、出现未知键、类型不符）、含占位符（`TODO`/`<insert_...>`）或引用未在清单中的虚构路径；
   - **`SWALLOWED_ERROR_FAKE_GREEN`（吞错假绿）**：根 Span 报 `OK` / HTTP `200` / `verdict=PASS`，但子 Span 存在未重试恢复的 `error.type` / 非零 `exit_code`、`finish_reasons` 含 `"length"` 截断未续写，或测试工具 `passed == 0` / `skipped > 0` 却宣称通过。
3. **自动切片导出最小确定性回归夹具**：把数百条 Span 的冗长轨迹裁剪为「根 Span + 直接因果前驱 + 首个故障 Span + 期望断言 JSON」，纳入仓库回归测试，确保修复后重跑离线分析器确定性变绿。

## 3. 未验证边界（明确声明）

- **真实生产 OTLP Collector / `traceAI` / GitHub Copilot Enterprise 遥测接入**：本仓库仅提供纯标准库离线 OTel GenAI JSON / JSONL 分析器与自测夹具，**未在真实云端 OTLP 后端或 `traceAI` 运行时实测导出延迟、采样丢包与脱敏覆盖率**，标为 **「未验证」**；
- **Zylos 2026-04-30（591 起事故 / 88%）统计原帖**：本次开放检索未定位到一手原文，标为 **「未核实原帖」**；
- **在线 LLM 自动根因归因准确率**：本工具仅验证确定性规则对 4 类结构化静默失败的检出与切片复现，不声称可替代复杂业务逻辑语义缺陷的人工/单测诊断，在线 LLM 归因对比标为 **「未验证」**。

## 4. 一手来源索引

- Yiqi Wang 等（2026-06-03 / v6 2026-10-15）：[From Agent Traces to Trust: A Survey of Evidence Tracing and Execution Provenance in LLM Agents (arXiv:2606.04990)](https://arxiv.org/abs/2606.04990)
- LLM Agent Trajectory Analysis Survey（2026-12-04，含 MAST 14 类分类与 TRAIL 引用）：[arXiv:2612.05702v1](https://arxiv.org/html/2612.05702v1) · [awesome-auditable-ai 论文汇总](https://github.com/yzhao062/awesome-auditable-ai)
- TRAIL（Deshpande 等，2025）：`arXiv:2505.08638`（*Trace Reasoning and Agentic Issue Localization*）
- 静默失败起源定位（2026-10-05）：[Where Did the Repair First Go Wrong? Localizing the Origins of Silent Failures in Agentic Vulnerability Repair (arXiv:2610.06163v1)](https://arxiv.org/html/2610.06163v1)
- OpenTelemetry GenAI 语义约定与实践（2026-08..12）：[GitHub Copilot OpenTelemetry Reference](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference) · [OpenObserve OTel GenAI Semantics](https://openobserve.ai/blog/opentelemetry-genai-semantic-conventions/) · [Lyzr OTel GenAI Explained](https://www.lyzr.ai/blog/opentelemetry-genai-semantic-conventions/) · [Dynatrace OTel GenAI Semantics](https://www.dynatrace.com/news/blog/opentelemetry-genai-semantic-conventions/)
- Future AGI `traceAI` 开源仓库：[github.com/future-agi/traceai](https://github.com/future-agi/traceai)
