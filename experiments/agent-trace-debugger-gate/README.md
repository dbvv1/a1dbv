# OpenTelemetry GenAI 追踪驱动调试与最小回归夹具分析器（`agent-trace-debugger-gate`）

零第三方依赖（纯 Python 3 标准库），解析 OpenTelemetry GenAI（`gen_ai.*` OTLP/扁平 JSON）或 JSONL 轨迹，自动定位 **HTTP 200 / 根 Span `OK` 掩盖下的 4 类静默失败**，并将冗长轨迹裁剪导出为可纳入 CI 复跑的最小确定性回归夹具。

对应一手核查记录：[`docs/research/2026-12-12-otel-genai-trace-debugging-and-silent-failure-audit.md`](../../docs/research/2026-12-12-otel-genai-trace-debugging-and-silent-failure-audit.md)。

## 快速运行

```bash
# 1. 运行内置 32 项无 assert 确定性自测（兼容 python -B -O）
python3 experiments/agent-trace-debugger-gate/analyze_agent_trace.py --selftest --json
python3 -O experiments/agent-trace-debugger-gate/analyze_agent_trace.py --selftest --json

# 2. 结合真实仓库或 Monorepo 子包（--workspace + --cwd）分析 OTel GenAI / Claude stream-json / Codex exec --json / 步骤轨迹
python3 experiments/agent-trace-debugger-gate/analyze_agent_trace.py \
  --trace path/to/agent-trace.jsonl \
  --workspace /path/to/monorepo \
  --cwd packages/core \
  --export-fixture path/to/minimal-regression-fixture.json \
  --json

# 3. 对导出的最小回归夹具做确定性复跑验证
python3 experiments/agent-trace-debugger-gate/analyze_agent_trace.py \
  --trace path/to/minimal-regression-fixture.json
```

## 检出规则与 MAST/TRAIL 映射

| 失败类型 | MAST / TRAIL / Provenance 归属 | 典型触发条件 |
|---|---|---|
| `TOOL_LOOP` | Task Verification / Execution Loop | 相同 `(gen_ai.tool.name, arguments)` 连续重复 >= 3 次，或出现 `A -> B -> A -> B` 无进展震荡 |
| `STALE_CONTEXT_OVERWRITE` | Inter-Agent Misalignment / Stale Provenance | 写工具携带的 `base_hash` 与此前最新观测/外部变更后的 `file.content_hash` 不一致 |
| `PARAMETER_HALLUCINATION` | Specification / Argument Provenance | 工具参数缺失必填键、含未知键、类型错误、含 `<insert_...>` / `TODO_` / `/path/to/` 占位符，或读工具指向清单外路径 |
| `SWALLOWED_ERROR_FAKE_GREEN` | Task Verification / Silent Failure | 根 `invoke_agent` 报 `OK` / HTTP `200`，但存在未重试恢复的子 `error.type` / 非零 `exit_code`、末次 `chat` 被 `finish_reasons: ["length"]` 截断，或测试工具 `passed_count == 0` |

## 未验证边界

- 本工具为离线静态/结构化轨迹分析器；**未接入真实生产 OTLP Collector、`future-agi/traceAI` 或 GitHub Copilot Enterprise 遥测流**，真实导出开销与在线 LLM 归因准确率均标为 **「未验证」**。
