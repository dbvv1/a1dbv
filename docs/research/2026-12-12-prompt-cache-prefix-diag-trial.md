# Prompt Cache 前缀击穿诊断脚本实测记录（`docs/02-models-and-cost.md`）

**结论**：在 Anthropic Messages API 与 OpenAI Responses API 两类真实请求载荷的 6 项诊断场景中，旧版 `diagnose_prompt_cache_prefix.py` 存在 5 类真实失效（切换 `model`/`thinking` 误报 `reuse=1.0` 无击穿、OpenAI Responses 字符串 `input` 被逐字符切分并漏报突变、击穿仅输出 12 位哈希无差异片段且缺 CI 阈值门禁、Windows UTF-8 BOM JSON 直接崩溃、缺文件/畸形 JSON 抛未捕获 Traceback），修改前后从 **1/6 提升至 6/6**。有效改法已直接写回读者入口 [docs/02-models-and-cost.md](../02-models-and-cost.md#62-诊断缓存前缀击穿点与核算单次通过真实总成本脚本)。

- **证据口径分层**：双协议载荷实测 = Anthropic Messages API + OpenAI Responses API 6 场景（Windows + Python 3.13）；样板自测 = 文档代码块直接提取回归（0 新增合成检查器）；他仓采用 = **0**；独立盲评 = **未评（`UNREVIEWED`）**（外部评审后端配额冷却，未补伪分）。

---

## 1. 修改前后 6 场景实测对比

| 场景 | 请求载荷特征 | 修改前（旧版入口） | 修改后（新版入口） | 用时（旧 → 新） |
|---|---|---|---|---|
| **S1 `system` 内动态时间戳 + CI 门禁** | `system` 含 `10:00:01Z` → `10:00:02Z` | 失败：仅输出两段 12 位哈希，无差异偏移/前后片段，且无 `--min-reuse` 门禁固定退 `0` | 通过：精确给出 `first_diff_char` 及 `before_snippet`/`after_snippet`（`10:00:01Z` vs `10:00:02Z`），`--min-reuse 0.5` 返回 `rc=1` | `0.087s → 0.086s` |
| **S2 切换 `model`（Sonnet → Opus）** | `system`/`tools`/`messages` 相同，仅 `model` 变化 | 失败：完全漏检，误报 `theoretical_prefix_reuse=1.0` 与 `first_cache_break=null` | 通过：在 chunk 0 命中 `stage="model vs model"`，`theoretical_prefix_reuse=0.0` | `0.080s → 0.083s` |
| **S3 OpenAI Responses 字符串 `input`** | `input: "Fix parser bug"` → `"Fix parser bug now"` | 失败：对字符串逐字符迭代，误报 `first_cache_break=null`、`reuse=0.8182` | 通过：按单个 `input[0]` 块比对，精确命中 `input[0] vs input[0]`（`turn_b_chunks=3`） | `0.090s → 0.083s` |
| **S4 正常仅追加多轮对话** | `model`/`system`/`tools`/`msg[0]` 逐字节一致，新增 `msg[1]` | 通过：`reuse=0.9413`，`first_cache_break=null`，`rc=0` | 通过：`reuse=0.9429`，`first_cache_break=null`，`--min-reuse 0.8` 返回 `rc=0` | `0.077s → 0.082s` |
| **S5 UTF-8 BOM JSON 与畸形 JSON** | 带 BOM 的合法 JSON + `{bad json` | 失败：BOM 合法文件即报 `JSONDecodeError`（`rc=1`），畸形文件抛裸 Traceback（`rc=1`） | 通过：`utf-8-sig` 正常解析 BOM（`rc=0`），畸形文件无 Traceback 返回 `rc=2` | `0.172s → 0.170s` |
| **S6 缺失输入文件** | `turn2.json` 不存在 | 失败：抛未捕获 `FileNotFoundError` Traceback（`rc=1`） | 通过：stderr 输出 `Error: file not found` 并返回 `rc=2` | `0.099s → 0.111s` |

---

## 2. 写回读者入口的 5 项有效改法

1. **纳入缓存失效元数据层**：在 `system`/`tools` 之前优先比对 `model`、`thinking`、`reasoning`、`anthropic_beta`，杜绝换模型/换推理档误报 `1.0` 复用率。
2. **正确处理 OpenAI Responses `str` 型 `input`**：不再对字符串逐字符切分，并区分 `input[i]` 与 `msg[i]`，同时输出 `history_truncated` 标记。
3. **输出精确差异位置与前后 32 字符片段**：`first_cache_break` 新增 `first_diff_char`、`before_snippet`、`after_snippet`，无需人工肉眼翻找 15 KB 系统提示词。
4. **提供 CI 门禁阈值与清晰退出码**：新增 `--min-reuse`（`0` 通过 / `1` 低于复用阈值 / `2` 文件缺失、畸形 JSON 或非法参数）。
5. **兼容 UTF-8 BOM 与 Windows 终端编码**：使用 `utf-8-sig` 读盘并对 `stdout`/`stderr` 调用 `reconfigure(encoding="utf-8", errors="replace")`。

---

## 3. 适用边界与未验证项

- **离线理论值 vs 真实服务端计费**：本脚本衡量的是两轮请求体字节前缀的一致性上限，无法反映真实 API 端的 5 分钟缓存 TTL 过期、最小缓存 token 门槛（如 1024/2048 tokens）或服务端路由分片导致的实际未命中；真实账单核对仍须读取响应 `usage.cache_read_input_tokens` / `cached_tokens`。
- **采用与评审状态**：他仓采用 = **0**；独立盲评因外部评审后端配额冷却标记为 **未评（`UNREVIEWED`）**。
