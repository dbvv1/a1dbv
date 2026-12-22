# 2026-12-12 核查记录：Prompt Caching 前缀稳定性与跨厂商成本算术

> 核查日期：2026-12-12｜范围：通用 AI Coding 长会话 Prompt Caching 前缀失效机制、跨厂商官方缓存计费规则、第三方网关实测命中率与离线可复算成本模型。  
> **未验证边界**：本仓未调用各家云端真实 API 账单或订阅额度实扣接口；文内美元费率与命中率均来自 2026-11/12 公开一手来源与离线算术复算，**各家云端真实账单实扣与企业私有流量命中率标为「未验证」**，且不对未同题配对的模型/平台做胜负结论。

## 1. 一手来源与口径核对

| 来源 | 发布／更新日期 | 口径与样本 | 潜在偏差边界 | 链接 |
| :--- | :--- | :--- | :--- | :--- |
| Straitly《Best Prompt Caching for Coding Agents (2026)》 | 2026-12-01（规则 11-27 实测核对，价表 11-16 快照） | 汇总 Anthropic / OpenAI / Google / DeepSeek 官方缓存写入倍数、读取折扣、最小前缀阈值、TTL 与 10/50 轮算例，并引用 arXiv:2601.06007 与 arXiv:2610.34817 | 网关厂商文章，文内同时推广其 40% 共享缓存池折扣；本核查**仅采用其核对过的官方牌价与规则**，不采纳厂商网关促销折扣 | [straitly.ai](https://straitly.ai/prompt-caching-savings) |
| Requesty《Gemini prompt caching: implicit vs explicit, pricing and hit rates》 | 2026-12-04（遥测窗口 2026-11） | 15 家主流供应商网关实测命中率（`cached_input / total_input`）、Gemini 4 隐式缓存规则、末尾 2,050 token 重算窗口与 40M token 算例 | 路由网关跨客户观测数据，不同厂商承载的任务分布与前缀长度并不配对，**不能视为等任务受控对比** | [requesty.ai](https://www.requesty.ai/blog/gemini-context-caching) |
| TrueFoundry《Claude Prompt Caching: The Real Cost Math》 | 2026-11-30 | Claude `tools → system → messages` 前缀层级失效规则、5m vs 1h TTL 盈亏平衡轮次、`usage` 三项核账口径 | 网关厂商技术文，侧重 Anthropic 显式断点模型，未覆盖订阅扣额 | [truefoundry.com](https://www.truefoundry.com/blog/claude-prompt-caching-cost-math) |

## 2. 跨厂商官方缓存规则对照（2026-11/12 核对）

| 厂商／系列 | 缓存模式 | 写入倍数 | 命中读取倍数 | 最小前缀阈值 | 关键失效与窗口边界 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Anthropic**（Claude 5.5 / Fable 5.2） | 显式断点（最多 4 处，20-block 回溯） | `1.25×`（5m TTL，每次命中免费续期）／`2.0×`（1h TTL） | `0.05×`（Opus 5.5 / Sonnet 5.5）；`0.025×`（Fable 5.2）；基础档 `0.1×` | `512` tokens（旧代 1,024–4,096） | 严格按 `tools → system → messages` 级联失效；改顶层 `output_config.effort` 会令消息缓存失效；命中不计入速率限制 |
| **OpenAI**（GPT-5.6+ / 6.1 Sol & Terra） | 自动前缀缓存 | `1.25×`（30m 默认）／`2.5×`（Responses API 12h） | `0.1×` 基础；`0.05×`（GPT-6.1 Sol / Terra） | `1,024` tokens | 单前缀超过约 15 req/min 可能溢出至无缓存机器；GPT-6.2 Responses 顶层 `instructions` 排在可缓存前缀之后（见 `docs/02-models-and-cost.md`） |
| **Google**（Gemini 4 Carbon / Neon / Hydrogen） | 仅自动隐式缓存（不支持显式 `caches.create`） | `1.0×`（无写入加价；2027-01-12 起 Cloud Agent Platform 新增可配 TTL，1.25× 写入） | `0.05×`（95% 折扣：Hydrogen \$0.075/M、Neon \$0.15/M、Carbon \$0.20/M） | `4,096` tokens | Agent 循环中须新增 `≥2,050` tokens 才会缓存上一轮前缀（Interactions API 末尾 2,050 token 重算窗口，40K 请求理论上限约 94.9%）；修改 `thinking_level` 或增删/重排工具会使整条缓存失效 |
| **DeepSeek**（V4.1 Flash 1017） | 自动磁盘缓存（尽力而为，数小时至数天） | `1.0×`（无写入加价） | `0.02×`（非高峰 \$0.003 vs \$0.15） | 以官方当前文档为准 | 磁盘缓存非强保证，跨机调度或高峰期命中率波动须按实测 `usage` 核对 |

> 学术旁证（转引自 Straitly 2026-12-01）：Lumer 等人（*Don't Break the Cache*, arXiv:2601.06007，500+ Agent 会话）报告保留前缀可降低 **41–80%** API 输入成本并缩短 **13–31%** TTFT；Zhang 等人（*Silent and Costly*, arXiv:2610.34817，2026-10）在 **571** 个 Agent 项目中检出 **32** 例静默缓存误接（含 18 项上游修复）。

## 3. 第三方网关实测命中率与离线成本算术复算

Requesty 2026-11 网关遥测（`cached_input / total_input`，非配对任务）显示不同供应商的实际命中率差距极大：

- **Vertex (Claude)**：`87.60%` · **Bedrock**：`87.15%` · **Anthropic**：`80.41%` · **OpenAI**：`76.06%` · **Vertex (Gemini)**：`45.21%`（15 家供应商最低；仅统计 Vertex Gemini，不含 Developer API；同文模型级窗口 9/28–11/30 显示 Gemini 4 Neon 84.6%、129 题编码基准 Hydrogen 95.3%，说明工作负载前缀稳定性是核心变量）。

使用纯标准库离线脚本 [`experiments/prompt-cache-cost-audit/audit_prompt_cache.py`](../../experiments/prompt-cache-cost-audit/audit_prompt_cache.py) 按闭式公式复算：

$$\text{effective\_input} = P \cdot w + (k - 1) \cdot P \cdot \big(h \cdot r + (1 - h) \cdot 1.0\big) + k \cdot U$$

核心复算结果（全部经 `--selftest --run-matrix` 精确核对，详见 `experiments/prompt-cache-cost-audit/results.json`）：

1. **10 轮纯前缀成本倍数（100% 命中，对比未缓存 `10.0×`）与盈亏平衡轮次**：
   - DeepSeek V4.1 Flash 非高峰（`w=1.0, r=0.02`）：**`1.18×`**（省 `88.2%`），第 **2** 轮回本；
   - Gemini 4 隐式（`w=1.0, r=0.05`）：**`1.45×`**（省 `85.5%`），第 **2** 轮回本；
   - Anthropic Fable 5.2 5m（`w=1.25, r=0.025`）：**`1.475×`**（省 `85.25%`），第 **2** 轮回本；
   - Anthropic Sonnet/Opus 5.5 5m（`w=1.25, r=0.05`）：**`1.70×`**（省 `83.0%`），第 **2** 轮回本；
   - Anthropic Sonnet 5.5 1h（`w=2.0, r=0.05`）：**`2.45×`**（省 `75.5%`），第 **3** 轮回本；
   - OpenAI GPT-6.1 Sol 12h（`w=2.5, r=0.05`）：**`2.95×`**（省 `70.5%`），第 **3** 轮回本。
2. **命中率敏感度（45.21% vs 80.41% vs 100%）**：
   - 以 **Anthropic Sonnet 5.5 5m**（10 轮）为例：100% 命中为 `1.70×`（省 `83.0%`），降至 **80.41%** 命中时升至 **`3.375×`**（省 `66.25%`），降至 **45.21%** 命中时飙升至 **`6.385×`**（仅省 `36.15%`）；
   - 以 **Anthropic 1h TTL**（`w=2.0, r=0.05`）为例：100% 命中需 **3** 轮回本，命中率掉到 **45.21%** 时需 **4** 轮才回本；单轮请求无论 5m/1h 必亏写入溢价（`+25%` / `+100%`）；
   - **40M token Gemini 4 Hydrogen 算例**（1,000 × 40K，\$1.50/M，`r=0.05`）：0% 命中 **\$60.00**；45.21% 命中 **\$34.23**（省 \$25.77）；80.41% 命中 **\$14.17**（省 \$45.83）。
3. **50 轮 Coding Agent 算例**（20,000 前缀 + 1,000 新增/轮，Sonnet 5.5 \$2/M，5m TTL，100% 命中）：未缓存 `1,050,000` tok = **\$2.10**；缓存后等效 `124,000` tok = **\$0.248**（降低 **88.19%**）。若前缀因动态时间戳每轮失效，则变为 50 次写入，成本反升至 **\$2.60**（比不开启缓存贵 **23.8%**）。

## 4. 六类常见静默前缀失效反模式（离线静态扫描覆盖）

离线审计器 `audit_prompt_cache.py --audit-trace <trace.jsonl>` 静态检测以下 6 类高频问题：

1. `DYNAMIC_TIMESTAMP_IN_PREFIX`（HIGH）：在 system prompt 或静态前缀中注入每轮变化的 ISO/Unix/时钟时间戳；
2. `TOOL_ORDER_JITTER`（HIGH）：会话中途增删或重排工具列表，按 `tools → system → messages` 级联击穿全链路缓存；
3. `SYSTEM_PROMPT_MUTATED`（HIGH）：会话中途改写系统指令或仓库静态规则块；
4. `UNSORTED_MCP_SCHEMA_KEYS`（MEDIUM）：MCP 工具 `inputSchema.properties` 键序未规范排序或跨轮抖动，导致字节级前缀失配；
5. `PREFIX_BELOW_MIN_THRESHOLD`（MEDIUM）：前缀 token 低于厂商最小阈值（512 / 1,024 / 4,096），各家 API 均静默不缓存且不报错；
6. `THINKING_LEVEL_CHANGED`（MEDIUM）：会话中途修改 `thinking_level`（Gemini 4 整条缓存失效）或顶层 `output_config.effort`（Claude 消息缓存失效）。

## 5. 可复验命令与局限

- 离线复现：`python experiments/prompt-cache-cost-audit/audit_prompt_cache.py --selftest --run-matrix --json-out experiments/prompt-cache-cost-audit/results.json`
- 局限说明：本脚本验证的是**前缀结构稳定性**与**公开牌价闭式算术**；真实线上命中率还受厂商跨机路由、峰值驱逐（如 OpenAI >15 req/min 单前缀溢出）与账号订阅折算影响，均须以实际返回的 `usage` 字段（Anthropic `cache_read_input_tokens` / `cache_creation_input_tokens`、OpenAI `usage.input_tokens_details.cached_tokens`、Gemini `usage_metadata.cached_content_token_count`）为准。
