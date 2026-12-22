# Prompt Caching 前缀稳定性与跨厂商成本算术离线审计器

纯 Python 3 标准库脚本，无需联网或第三方依赖，用于把 2026-11/12 公开 Prompt Caching 实证（Straitly 2026-12-01、Requesty 2026-12-04、TrueFoundry 2026-11-30）转化为可本地重跑的静态轨迹体检与跨厂商算账门禁。

## 快速运行

```bash
# 运行 32 项自测（兼容 python -B -O）+ 生成跨厂商 2/10/50 轮成本与命中率敏感度矩阵
python experiments/prompt-cache-cost-audit/audit_prompt_cache.py \
  --selftest --run-matrix \
  --json-out experiments/prompt-cache-cost-audit/results.json

# 静态+遥测扫描 API 请求流、Claude Code stream-json / 项目会话 JSONL、Codex exec --json、OTel {spans:[...]} 或 docs/22 A-B 导出臂
python experiments/prompt-cache-cost-audit/audit_prompt_cache.py \
  --audit-trace path/to/session_requests.jsonl --json
```

## 检测能力

1. **多轮轨迹静态审计（`--audit-trace`）**（支持 Anthropic `system` 内容块、`output_config.effort`、OpenAI Chat `messages[0]` / 嵌套 `function` 工具、OpenAI GPT-6.2 Responses 顶层 `instructions`、Gemini `systemInstruction` 与 MCP 工具定义）：
   - `DYNAMIC_TIMESTAMP_IN_PREFIX`（HIGH）：系统提示或静态前缀中混入 ISO/时钟/带标签 Unix 时间戳（排除常规文本 `"Right now: ..."` 与普通 10 位编号）；
   - `TOOL_ORDER_JITTER`（HIGH）：会话中途增删或重排工具定义列表（含 OpenAI 嵌套 `function.name`，击穿 `tools → system → messages`）；
   - `TOOL_DEFINITION_MUTATED`（HIGH）：工具名与顺序不变但 `description` 或参数 schema 内容中途被改写；
   - `SYSTEM_PROMPT_MUTATED`（HIGH）：会话中途改写系统前缀；
   - `MCP_SCHEMA_KEY_JITTER`（HIGH）：MCP/工具 `properties` 键序在轮次间发生抖动；
   - `UNSORTED_MCP_SCHEMA_KEYS`（MEDIUM）：工具 `properties` 未规范排序（每工具仅首次提示，不跨轮刷屏）；
   - `PREFIX_BELOW_MIN_THRESHOLD`（MEDIUM）：前缀 token 低于厂商最小阈值（Anthropic 512 / OpenAI 1,024 / Gemini 4,096）；
   - `THINKING_LEVEL_CHANGED`（MEDIUM）：会话中途更改 `thinking_level`、顶层 `effort`、`output_config.effort`、`reasoning.effort`、`reasoning_effort` 或 Gemini `generationConfig.thinkingConfig.{thinkingLevel,thinkingBudget}`；
   - `RESPONSES_INSTRUCTIONS_UNCACHED`（MEDIUM）：OpenAI GPT-6.2 Responses 使用顶层 `instructions`（排在可缓存前缀之后，静态指令应迁至 `input[0]` `developer`）；
   - `OBSERVED_ZERO_CACHE_READ`（HIGH）：当日志含 `usage` 或 `docs/22` 缓存 token 字段且输入已达厂商最小阈值时，预热后轮次仍发生显式重写 `0` 读取或连续隐式 `0` 读取（自动展开 Gemini `tools[*].functionDeclarations` 逐工具核验顺序与 MCP schema 键序）。
2. **跨厂商闭式成本算术与敏感度矩阵（`--run-matrix`）**：
   - 复算 8 个代表配置在 `2 / 10 / 50` 轮与 `45.21% / 76.06% / 80.41% / 100%` 命中率下的累积前缀倍数、节省率与盈亏平衡轮次；
   - 复算 Straitly 50 轮 Coding Agent 算例（\$2.10 → \$0.248 vs 前缀击穿反升至 \$2.60）与 Requesty 40M token Gemini 4 Hydrogen 算例（\$60.00 → \$34.23 @ 45.21% 命中）及 2,050 token 末尾重算窗口（40K 请求理论上限 94.875%）。

## 边界说明

本工具仅覆盖离线前缀结构检查、`usage` 零读取遥测核验与公开牌价闭式算术；各家云端真实账单实扣、跨机路由驱逐与订阅套餐折算均标为**未验证**，请以真实返回 `usage` 字段为准。完整核查与实测记录见 [2026-12-12 研究记录](../../docs/research/2026-12-12-prompt-caching-prefix-stability-and-cost-math.md)、[2026-12-12 审计链实测](../../docs/research/2026-12-12-prompt-cache-audit-chain-trial.md) 与 [2026-12-17 十模块跨三仓实测](../../docs/research/2026-12-17-budget-breaker-cache-and-routing-oss-trial.md)。
