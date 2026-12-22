# 2026-12-12 Prompt Caching 跨模块审计链实测（`02` + `19` → `audit_prompt_cache.py`）

**结论**：按 [02 · 模型选择、成本与缓存](../02-models-and-cost.md#缓存与总成本) 与 [19 · 实验与方法验证](../19-experiments.md#12-prompt-caching-前缀稳定性与跨厂商成本离线审计2026-12) 入口直接运行 [`audit_prompt_cache.py`](../../experiments/prompt-cache-cost-audit/audit_prompt_cache.py) 时，修改前在 10 组真实多厂商请求形态与开源 MCP 工具定义用例上仅通过 **`0/10`**（OpenAI 嵌套 `function` 工具与 `messages[0]` 系统前缀全盲、Gemini `systemInstruction` 全盲、工具 `description`/schema 中途改写漏报、Anthropic 内容块字典键序误报、GPT-6.2 Responses 顶层 `instructions` 与 `output_config.effort` 漏报、常规文本 `"Right now: ..."` / 10 位工单号误报时间戳、MCP 语义键序每轮刷屏且跨轮抖动未升级 `HIGH`）。修复后同一 10 组用例 **`10/10`** 通过，离线自测由 `12/12` 扩至 **`18/18`**（常规与 `python -O` 均通过，零 `assert`）。
**证据分层与未验证边界**：本轮属**样板自测 + 真实多厂商请求形态 / 30 个上游开源 MCP 工具定义离线边界实测**；**他仓采用 = 0**；**独立第三方盲评未评（`UNREVIEWED`）**；云端真实 API 账单实扣、路由驱逐与订阅折算仍标为**未验证**（遵循 `AGENTS.md` L15/L16/L30/L55）。

## 1. 实际读者入口与两条实测任务

- **读者入口**：`docs/02-models-and-cost.md`（“长会话缓存保前缀与成本排障决策表”及“GPT-6.2 自建 Responses”节）与 `docs/19-experiments.md`（第 12 节）→ `experiments/prompt-cache-cost-audit/audit_prompt_cache.py`。
- **任务 1（多厂商真实请求形态对照，C01–C08）**：直接以真实 OpenAI Chat Completions（`messages[0]` + 嵌套 `{"type":"function","function":{...}}`）、OpenAI GPT-6.2 Responses（顶层 `instructions` + `input`）、Anthropic Messages（内容块数组 `system` + `output_config.effort`）、Gemini（`systemInstruction.parts`）与 30 个上游开源 MCP 工具定义（`experiments/mcp-tool-pinning-and-oauth-gate/oss_corpus/oss_01..oss_06`）构造多轮 JSONL 轨迹，对照修改前后的漏报与误报。
- **任务 2（边界验证，C09–C10）**：针对语义排序的 MCP `inputSchema.properties`（3 个工具 × 5 轮稳定会话 vs 第 2 轮键序发生跨轮抖动），检验是否消除每轮重复告警并将真实跨轮键序抖动升级为 `HIGH` 阻断。

## 2. 修改前后对照（Before `0/10` → After `10/10`）

| 用例 | 真实场景 | 修改前（Before） | 修改后（After） | 根因与改法 |
| :--- | :--- | :--- | :--- | :--- |
| `C01` | OpenAI Chat 嵌套 `function.name` 工具重排（5 个开源 MCP 工具） | `PASS`（0 告警，**漏报**） | `FAIL`（`TOOL_ORDER_JITTER`） | `_extract_tool_names` 未解包 `tool["function"]`，所有工具退化为 `tool_0..tool_4` |
| `C02` | OpenAI Chat `messages[0]` 系统前缀改写 + 时间戳 | `PASS`（0 告警，**漏报**） | `FAIL`（`SYSTEM_PROMPT_MUTATED` + `DYNAMIC_TIMESTAMP_IN_PREFIX`） | `_extract_system_text` 新增读取 `messages`/`input` 头部 `system`/`developer` |
| `C03` | Gemini `systemInstruction.parts` 改写 + 时间戳 | `PASS`（0 告警，**漏报**） | `FAIL`（`SYSTEM_PROMPT_MUTATED` + `DYNAMIC_TIMESTAMP_IN_PREFIX`） | `_extract_system_text` 新增解析 `systemInstruction`/`system_instruction` |
| `C04` | 30 个开源 MCP 工具中单工具 `description` 中途改写（同名同序） | `PASS`（0 告警，**漏报**） | `FAIL`（`TOOL_DEFINITION_MUTATED`） | 新增 `_extract_tool_fingerprints` 对解包后的完整工具定义做规范 SHA-256 比对 |
| `C05` | Anthropic `system` 内容块同文本不同字典键序 | `FAIL`（`SYSTEM_PROMPT_MUTATED`，**误报**） | `PASS`（0 告警） | 扁平化提取内容块 `text`，不再对原始 dict `str()` 做字符串对比 |
| `C06` | Anthropic `output_config.effort` 中途改档 | `PASS`（0 告警，**漏报**） | `WARN`（`THINKING_LEVEL_CHANGED`） | `_extract_thinking_level` 新增读取 `output_config.effort` 与 `reasoning.effort` |
| `C07` | OpenAI GPT-6.2 Responses 顶层 `instructions` | `PASS`（0 告警，**漏报**） | `WARN`（`RESPONSES_INSTRUCTIONS_UNCACHED`） | 对齐 `docs/02-models-and-cost.md` 提醒将静态指令迁至 `input[0]` `developer` |
| `C08` | 常规文本 `"Right now: run pytest. Ticket ref 1800555123."` | `FAIL`（2 条 `DYNAMIC_TIMESTAMP_IN_PREFIX`，**误报**） | `PASS`（0 告警） | 收紧 `now:` 须接日期/时钟/时间戳，10 位数字须带时间标签（13 位毫秒戳保留） |
| `C09` | 3 工具语义键序 MCP schema 稳定跑 5 轮 | `WARN`（**15 条**重复告警） | `WARN`（**3 条**，每工具仅首次提示） | 记录 `warned_unsorted_tools` 去重，避免长会话告警刷屏 |
| `C10` | MCP schema `properties` 第 2 轮跨轮键序抖动 | `WARN`（仅 `MEDIUM`，退出码 `0`） | `FAIL`（`HIGH` `MCP_SCHEMA_KEY_JITTER`，退出码 `1`） | 先判跨轮键序变化并升格 `HIGH`，再判静态未排序 |

## 3. 适用边界与已知局限

- **何时适用**：多轮 Agent 上线前或发现 `cache_read_input_tokens` / `cached_tokens` 异常归零时，对导出的多厂商请求 JSONL 做离线快速排障（支持 Anthropic Messages、OpenAI Chat/Responses、Gemini `systemInstruction` 与 MCP 工具定义）。
- **何时不适用 / 未验证**：本脚本只审静态请求结构与闭式牌价算术，**不能**替代云端真实 `usage` 与账单对账，**不能**观测服务端 TTL 驱逐、跨机路由抖动或订阅制额度折算；若工具定义在运行时经由客户端 SDK 二次序列化（而非直出 JSONL），仍须以实际发包字节为准。
