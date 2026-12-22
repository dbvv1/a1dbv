# 跨指引实测：上下文启动足迹审计 + 提示词缓存前缀退化排查（docs/03 + docs/02）

> **结论**：按读者实际入口串联 `docs/03-context-engineering.md`（`measure_context_footprint.py`）与 `docs/02-models-and-cost.md`（`diff_cache_prefix.py`）执行两个真实跨模块任务，修改前通过 **2/10**（用时 `1.114s`），把 6 处真实缺口写回原指引后通过 **10/10**（常规 `1.109s`、`python -O` `1.073s`，0 次返工）。
> **证据分层**：本记录属于**本地跨指引实测**（含对 `a1dbv-core` 仓库根目录的自举实跑）；**未验证**真实在线 LLM API 计费/服务端缓存命中率，**他仓采用数为 0**，**独立盲评状态：未评（`UNREVIEWED`）**。
> **不替代原则**：未新增合成检查器，所有修改直接写回两篇读者入口文档的嵌入式脚本并原样抽取复测。

---

## 1. 测试任务与读者入口

- **入口 A**：`docs/03-context-engineering.md` 中的 `measure_context_footprint.py`（盘点仓库常驻指令文件与 MCP 配置启动上下文体积）。
- **入口 B**：`docs/02-models-and-cost.md` 中的 `diff_cache_prefix.py`（比对相邻对话轮次请求体，定位首个破坏 Prompt Cache 前缀的字段或消息变化）。

### 任务 1（主跨模块任务：VS Code MCP + Codex 32 KiB 门禁 + 缓存键/多轮 Trace 串联）

模拟开发者在混合使用 VS Code Copilot / Codex / Claude Code 的仓库中排查“启动上下文超预算 + 提示词缓存频繁失效”：

1. **T1.1（VS Code MCP 识别）**：仓库仅配置 `.vscode/mcp.json`（顶层键为 `"servers"`，含 2 个启用与 1 个禁用 server），检查能否被识别并准确统计。
2. **T1.2（Codex 32 KiB 上限告警）**：`AGENTS.md` 为 `36,021` 字节（超过 Codex `32 KiB = 32,768` 字节默认上限），在 `--strict` 下是否触发告警并返回非零退出码。
3. **T1.3（启动 Token 预算门禁）**：传入 `--max-startup-tokens 500`，检查超预算时是否标记 `budget_exceeded: true` 并返回 `rc=1`。
4. **T1.4（`prompt_cache_key` 变化检测）**：两轮请求的 `system`/`tools`/`messages` 完全一致，仅 `prompt_cache_key` 从 `"repo-session-01"` 变为 `"per-request-uuid-999"`，检查是否报缓存破坏而非误报 `reuse=1.0`。
5. **T1.5（多轮 JSONL Trace 串联审计）**：对 4 轮 `--jsonl` 会话 trace 执行一次全链路排查，定位全部破坏轮次与最低前缀复用率。
6. **T1.6（本仓真实目录自举）**：直接对 `a1dbv-core` 仓库根目录执行 `measure_context_footprint.py`，验证在真实多文档仓库中无误报崩溃。

### 任务 2（第二个真实任务：边界条件、坏输入与向后兼容验证）

验证改法在干净项目、损坏配置、非法参数与旧版双文件 CLI 下的边界行为（对齐 `AGENTS.md` 脚本回归要求）：

1. **T2.1（干净仓库预算内放行）**：在预算内的干净仓库运行 `--strict --max-startup-tokens 5000`，应返回 `rc=0`、`warnings=[]`、`budget_exceeded=false`。
2. **T2.2（坏 JSON 与负预算失败路径）**：损坏的 `.mcp.json` 在 `--strict` 下应返回 `rc=1`；非法 `--max-startup-tokens -1` 应返回 `rc=2`。
3. **T2.3（干净多轮 JSONL 放行）**：3 轮前缀单调递增且 `prompt_cache_key` 稳定的 JSONL trace 应返回 `rc=0`、`broken_transitions=0`。
4. **T2.4（坏 JSONL 报错 + 旧 CLI 兼容）**：畸形 JSONL 或不足 2 轮返回 `rc=2`；原有 `<turn1.json> <turn2.json>` 双位置参数用法保持 `rc=0` 兼容。

---

## 2. 修改前后实测对比

| 用例 | 修改前（Before） | 修改后（After 常规 / `python -O`） | 关键实测证据 |
| :--- | :--- | :--- | :--- |
| **T1.1** `.vscode/mcp.json` (`servers`) | **FAIL**（完全不可见，`mcp_files=[]`） | **PASS** | 识别 `.vscode/mcp.json`，统计 `enabled=2`, `disabled=1` |
| **T1.2** `AGENTS.md` > 32 KiB `--strict` | **FAIL**（`warnings=[]`, `rc=0`） | **PASS** | `rc=1`，告警 `AGENTS.md (36021 bytes) exceeds 32 KiB Codex instruction ceiling` |
| **T1.3** `--max-startup-tokens 500` | **FAIL**（参数静默忽略，`rc=0`） | **PASS** | `rc=1`，`budget_exceeded=true` |
| **T1.4** `prompt_cache_key` 变动 | **FAIL**（误报 `reuse=1.0`, `rc=0`） | **PASS** | `rc=1`，`reuse=0.1034`，`stage="prompt_cache_key vs prompt_cache_key"` |
| **T1.5** 4 轮 `--jsonl` Trace 排查 | **FAIL**（不支持 `--jsonl`，`rc=2`） | **PASS** | `rc=1`，`turns=4`, `broken_transitions=2`, `min_prefix_reuse=0.0711` |
| **T1.6** `a1dbv-core` 仓库根目录自举 | **PASS**（`0.136s`） | **PASS** | `rc=0`，`always_on_count=2`, `est_tokens=4121` |
| **T2.1** 干净仓库 `--strict` + 预算内 | **FAIL**（预算参数未生效） | **PASS** | `rc=0`，`warnings=[]`, `budget_exceeded=false` |
| **T2.2** 坏 `.mcp.json` + 负预算 `-1` | **FAIL**（均返回 `rc=0`） | **PASS** | 坏配置 `broken_rc=1`，负预算 `invalid_budget_rc=2` |
| **T2.3** 3 轮干净 `--jsonl` | **FAIL**（不支持 `--jsonl`） | **PASS** | `rc=0`，`broken_transitions=0` |
| **T2.4** 坏 JSONL + 旧版双文件 CLI | **PASS**（旧 CLI 可用） | **PASS** | 坏 JSONL `bad_jsonl_rc=2`，双文件 `two_file_rc=0` |
| **合计 / 耗时 / 返工** | **2/10** · `1.114s` | **10/10** · `1.109s`（`-O`: `1.073s`）· **0 次返工** | 两份文档原样抽取脚本复跑全过 |

---

## 3. 写回读者入口的有效改法

1. **`docs/03-context-engineering.md`（`measure_context_footprint.py`）**：
   - 补齐 `.vscode/mcp.json` 扫描与顶层 `"servers"` 键回退解析，覆盖 VS Code MCP 配置。
   - 新增 `CODEX_AGENTS_LIMIT_BYTES = 32 * 1024`，对超 32 KiB 的 `AGENTS.md` / `AGENTS.override.md` 产出结构化告警。
   - 升级 CLI 为 `argparse`，支持 `--strict`（存在告警返回 `rc=1`）与 `--max-startup-tokens`（负值返回 `rc=2`，超预算标记 `budget_exceeded=true` 并返回 `rc=1`）。
2. **`docs/02-models-and-cost.md`（`diff_cache_prefix.py`）**：
   - 将 `"prompt_cache_key"` 纳入 `PREFIX_META_KEYS`，防止请求级随机 cache key 导致缓存彻底失活却被误报为 `reuse=1.0`。
   - 新增 `_load_jsonl_objects` 与 `--jsonl <trace.jsonl>` 多轮会话审计，输出 `turns`、`transitions`、`broken_transitions`、`min_prefix_reuse` 与逐跳 `details`（破坏返回 `rc=1`，畸形或 `<2` 轮返回 `rc=2`），同时保留原有 `<turn1> <turn2>` 双文件 CLI 向后兼容。

---

## 4. 适用边界与未验证声明

- **静态估算 vs 真实分词器**：`measure_context_footprint.py` 的 `est_tokens` 基于字符/字节启发式估算，不能替代具体模型（如 `tiktoken` 或服务端 `usage.input_tokens`）的精确计费计数，适合作为 CI 预算红线与变更对比，不适合直接当作账单金额。
- **理论前缀复用 vs 服务端实际缓存命中**：`diff_cache_prefix.py` 审计的是请求体结构与前缀字节一致性，无法探测服务端缓存过期（TTL）、机房路由漂移、最小可缓存 token 门槛或供应商侧配额限流导致的实际 miss。
- **未验证范围**：未接入真实在线 LLM API 跑端到端计费对照；未在真实外部第三方开发者仓库中收集外部采用数据（他仓采用数：`0`）；独立盲评尚未执行（`UNREVIEWED`）。
