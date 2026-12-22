# Agentic Search (`grep`) vs Vector RAG vs LSP：2026 代码检索架构与工具形态实证核查

> **核实日期**：2026-12-12  
> **核查范围**：Coding Agent 代码检索底层架构演进（向量索引 vs 精确搜索 vs LSP 语义导航）、空结果退出码契约，以及工具返回形态（裸坐标 vs 内联代码行）对任务成功率与 token 消耗的影响  
> **配套离线基准**：[`experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py`](../../experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py)（纯 Python 3 标准库，干净仓 vs 高同名噪声仓对照 + 12 项确定性自测）

---

## 结论速览

1. **主流 Coding Agent 普遍从向量 RAG 转向精确 Agentic Search，核心原因是“可行动的空结果”与写入实时性**：Claude Code 首个内部版本采用向量库预取片段，随后改用 `ripgrep` / `grep`；Cursor 在 2025-11 虽测得嵌入检索在自建基准上平均提升 12.5% 准确率（≥1,000 文件大仓留存 +2.6%），但两周后上线本地 n-gram 精确正则索引 **Instant Grep**，如今文档明确声明**不再为搜索存储代码库嵌入**，Agent SDK 排障页直截了当写着 *“Semantic search has been removed. Use Grep.”*。根本区别在于：精确搜索能给出可信的“未命中”（并严格区分 `exit 1` 无匹配与 `exit 2` 报错），而未设校准阈值的向量检索只会返回 top-$k$ 相似片段，永远不会“拒绝回答”。
2. **是否需要 LSP 不取决于“是否静态类型语言”，而取决于“代码库的词法同名噪声”**：AgentConnect（Pengcheng Xu，2026-08-12）在 3 款 Claude 模型上对比 `grep` 与 LSP 导航发现：简单定位任务中模型仅 **0%–6%** 主动选 LSP，**强制先用 LSP 反而令成功率从 100% 跌至 89%**；同为 TypeScript 仓，干净仓 `remeda` 上 `grep` 精确率已达 **1.00**，换 LSP 带来 **+0.000 F1 / +16% token** 纯开销；而在同名标识符泛滥的 `hono` 上，`grep` 精确率跌至 **0.51**，LSP 才带来 **+0.246 F1 / −12% token** 净收益。
3. **工具返回形态（Output Shape）与底层引擎同等重要**：同一 `pyright` LSP 后端上，仅将返回格式从裸 `file:line:col` 改为**附带前后 ±2 行内联源码**，多文件重命名 `pass@1` 从 **0.67 跃升至 0.83**，单任务后续 `read_file` 次数从 **15.2 骤降至 3.2**（低于 `grep` 的 4.3），token 从 **4,131 降至 3,336**。
4. **结构性盲区无法靠调参消除：`semantic references ⊂ textual occurrences`**：LSP 的 `find_references` 按设计跳过注释、docstring、配置文件与字符串字面量，而跨文件重命名往往必须同步更新它们——因此任何语义导航都必须保留词法 `grep` 作为互补回退，而不是替代品。

---

## 一、为何主流 Coding Agent 弃用向量索引改用精确搜索（Max Nardit，2026-11-22）

**来源**：Max Nardit, *Agentic RAG vs agentic search: why coding agents dropped the vector index, and where retrieval still wins*（2026-11-22），原文：`https://max.nardit.com/articles/agentic-rag-vs-agentic-search-coding-agents`。

### 1.1 Claude Code 与 Cursor 的演进路径
- **Claude Code**：团队成员 Thariq Shihipar 披露，早期内部版使用向量库做预索引 RAG，由 harness 在每轮前把相似片段塞给模型；随后改为交给 Claude 自主用 `Grep`（基于 `ripgrep`，目前在 macOS/Linux/WSL 下甚至从默认工具集省略专用 Glob/Grep，直接经 Bash 调 `find`/`grep`，LSP 插件默认关闭）。核心原因有二：其一，向量索引在多环境下部署脆弱且易陈旧；其二，**“模型是被塞进上下文，而不是自己按需找到上下文”**。
- **Cursor**：2025-11 公布嵌入检索在自建基准平均提升 **12.5%**（按模型 6.5%–23.5%）、A/B 留存率总体 **+0.3%**（≥1,000 文件大仓 **+2.6%**）；但 15 天后发布 **Instant Grep**（本地 n-gram 精确正则索引，解决 `rg` 在超大 monorepo 耗时 >15 秒的问题）。Cursor 工程师 Vicent Marti（2026-03）指出：语义索引可以容忍滞后，因为旧嵌入仍能把 Agent 指到大致方向；但**精确正则索引必须极度实时，尤其是模型刚写完文件立刻自检时**，一旦漏命中就会把 Agent 引入徒劳的“野鹅追逐（wild goose chase）”。最终 Cursor 保留了精确索引，并在 Agent SDK 中移除了语义搜索。

### 1.2 空结果的可行动契约（`exit 1` vs `exit 2` 与 Claude Code `v2.1.208` 修复）
- **精确搜索的窄承诺**：`rg parseInvoice` 返回空，并不证明“仓库里没有发票解析器”（可能叫 `parse_invoice` 或在忽略目录中），但**明确证明被搜文本中不存在该字面串**，且每个未命中都能直接推导下一次查询。
- **必须由 Harness 在工程上守住三种状态的区分**：
  1. **合法无匹配**（GNU `grep` `exit 1`）；
  2. **输入/执行报错**（GNU `grep` `exit 2`，如非法正则或路径不存在）；
  3. **分页越界**（`offset` 超过最后一条命中）。
- **一手反例**：在 **`v2.1.208`** 之前，Claude Code 的专用 Grep 工具曾把被拒绝的非法输入报成 `No files found` 而非错误，导致即使目标代码真实存在，Agent 也误判为“不存在”。修复后将三类输出严格拆分，分页越界也返回独立提示让模型重置 `offset`。
- **向量索引仍具优势的边界**：当**词表鸿沟（vocabulary gap）大且语料变更频率低**时（如数百人编写的客服归档、问“能否提前解约”而合同写 *“termination for convenience”*、跨语言知识库，或完全陌生的超大型仓库中 Agent 无法猜出标识符命名），向量检索可作为**候选提议器（candidate proposer）**，再由精确读文件与 `grep` 核实，而非充当“排除不存在”的依据。

---

## 二、`grep` vs LSP 实证与工具返回形态效应（AgentConnect / Pengcheng Xu，2026-08-12）

**来源**：Pengcheng Xu (AgentConnect), *Grep beats LSP? Why coding agents ignore your fancier tools*（2026-08-12），原文：`https://www.agentconnect.md/blog/grep-beat-lsp-harness/`。  
**实验范围声明**：作者明确标注为预备小样本试点（Opus 4.8、Sonnet 4.6、Haiku 4.5；每格 2–3 次 rollout；仅测 LSP 的 `references`、`definitions`、`document_symbols`，未测 `textDocument/rename`、diagnostics 或 code actions）。

### 2.1 按任务路由：模型几乎不在简单定位选 LSP

| 任务类型 | Opus 4.8 选用 LSP 比例 | Sonnet 4.6 | Haiku 4.5 | 关键现象 |
|---|---|---|---|---|
| 简单代码定位（Localization） | **0%** | **4%** | **6%** | **强制先走 LSP 导致任务成功率从 100% 跌至 89%** |
| 引用完整性（Reference-completeness） | **45%** | **50%** | **57%** | LSP 精确率 **1.00** vs `grep` **0.76**，但两臂召回均停在约 **0.66**（更干净的结果未能阻止模型提前停止） |
| 多文件重命名（Multi-file rename） | **3%** | — | — | `grep` 同时覆盖注释/配置/字符串，模型天然偏好 `grep` |

### 2.2 决定 LSP 净收益的是“同名噪声”，不是“静态类型”

| 仓库 | 语言 | `grep` 精确率 | `ΔF1 (LSP − grep)` | Token 成本变化 | 结论 |
|---|---|---|---|---|---|
| `remeda` | TypeScript（干净） | **1.00** | **+0.000** | **+16%** | `grep` 已无误报，LSP 纯增开销 |
| `hono` | TypeScript（高噪声） | **0.51** | **+0.246** | **−12%** | 同名标识符泛滥，LSP 降噪省 token |
| `requests` | Python（中等噪声） | **0.76** | **+0.072** | **+19%** | 精度小升，但 token 仍上升 |

### 2.3 工具返回形态（Output Shape）：裸坐标 vs 内联代码行

在多文件重命名任务（Opus 4.8 + 预热 `pyright`）中，**后端与命中集合完全不变**，仅在 LSP 返回中为每条引用附带前后各 2 行源码：

| 实验臂 | `pass@1` | 位置召回率 | Token 消耗 | 后续 `read_file` 次数 |
|---|---|---|---|---|
| `grep`（天然含匹配行） | **1.00** | **1.000** | **2,451** | **4.3** |
| `LSP`（仅返回 `file:line:col`） | **0.67** | 0.930 | 4,131 | **15.2** |
| **`LSP + inline context`（±2 行源码）** | **0.83**（+0.16） | 0.958 | **3,336**（−19.2%） | **3.2**（−78.9%，低于 `grep`） |

核心教训：**`agent capability = model × harness`**。仅返回裸坐标会迫使模型额外规划并执行十几轮 `read_file`；把 `path:line:content` 与少量上下文直接带回，能省掉绝大部分往返并显著拉升一次通过率。

### 2.4 接入新检索/导航工具前的六项核对
1. **等准确率下比成本**（成功率下跌换来的低 token 不是胜利）；
2. **实测模型是否真的会调用它**；
3. **一次返回足以支撑下一步决策的上下文**（`path:line:content` 优于裸位置对象）；
4. **保留原生词法回退**（`semantic references ⊂ textual occurrences`，文本级改名仍需 `grep`）；
5. **按任务与仓库噪声路由**，而非一刀切强制；
6. **区分结构优势与训练分布熟悉度**，必要时用示例强化调用轨迹。

---

## 三、本仓可重跑离线对照基准与未验证边界

- **离线脚本**：[`experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py`](../../experiments/agentic-search-vs-lsp-audit/audit_retrieval_and_shape.py) 在合成的干净仓（`clean-repo`）与高同名噪声仓（`noisy-repo`）上，用纯 Python 3 标准库对比 `grep_inline`、`ast_bare_loc` 与 `ast_inline` 三种形态在“代码调用方定位”与“全仓文本重命名（含注释/docstring/JSON 配置/字符串）”两类任务上的 Precision / Recall / F1 / 估算 token 与后续读文件次数，并验证 `exit 0 / 1 / 2` 与 `PAST_END` 契约（12/12 自测通过）。
- **明确未验证边界**：
  - 本仓未在真实云端模型（Opus / Sonnet / GPT / Gemini）上重跑多轮在线检索轨迹与真实 LSP 守护进程（`pyright` / `tsserver`）冷启动延迟，因此 **在线多模型真实检索轨迹与生产级超大仓实时 LSP 延迟** 显式标为 **「未验证」**。

**依据**：[Max Nardit: Agentic RAG vs agentic search](https://max.nardit.com/articles/agentic-rag-vs-agentic-search-coding-agents)（2026-11-22）、[Pengcheng Xu / AgentConnect: Grep beats LSP?](https://www.agentconnect.md/blog/grep-beat-lsp-harness/)（2026-08-12）；核实 2026-12-12。
