# 工作上下文压缩失真（CompAct-Bench）与磁盘交接包核查记录

> **结论先行：长程 Coding 任务不能指望“自动压缩一次到位”。** CompAct-Bench（2026-11-19）实测 12 款前沿模型在原本 **100%（3/3）可解**的长程任务上，仅经一次 10% 保留率压缩后成功率就跌至 **46.0%–68.5%（均值 56.7%）**；而 Coding 之所以在 50%/75% 边界表现显著好于搜索与办公，核心原因是**代码改动已落盘到仓库环境**，而非压缩摘要本身更准。结合 HQ（2026-12-09）对 Claude Code 约 367K 自动压缩丢弃规则的拆解，长程任务必须把“已排除假设、目标与验收、符号锚点、Git 磁盘状态”外置落盘，并在交接前通过离线门禁校验。

## 1. 一手来源与核实范围

| 来源 | 发布日期 | 核心范围 | 核实方式 |
|---|---|---|---|
| **CompAct-Bench**（*CompAct-Bench: A Benchmark for Working-Context Compaction in Long-Horizon Agent Tasks*，arXiv:2611.25673v1，复旦大学 / 腾讯混元团队 / 清华 SIGS） | 2026-11-19 | 200 道预筛 `pass^3` 全通任务（79 Search / 96 SWE-bench Coding / 25 CompanyBench Workspace），12 款前沿压缩器在 25%/50%/75% 边界做 10% 保留率压缩并固定执行器续跑 | [全文通读](https://arxiv.org/html/2611.25673v1)（含正文与附录 A–H） |
| **HQ**（*How to stop AI coding sessions from losing context during compaction*） | 2026-12-09 | Claude Code 自动压缩触发窗口、选择性保留/丢弃规则、Compaction Deadlock 故障机制及 5 原语磁盘交接架构 | [全文通读](https://hqforwork.com/blog/prevent-ai-context-loss-compaction-checkpoints-handoffs) |

> **未验证边界**：本轮仅核实公开论文与官方文档/工程拆解，并落地本地 Git 磁盘交接包离线审计器与 12 项确定性自测；**在线多小时真实 LLM 自动压缩连续实跑（含实时 API 压缩质量对比）标注为「未验证」**。

---

## 2. CompAct-Bench 核心实证：为什么“原本全会做”的任务压缩后丢近一半

### 2.1 基准设计与 12 款前沿压缩器总览

CompAct-Bench 只保留**未压缩时 3 次全通（`pass^3`）且轨迹 ≥8 轮**的任务（共 200 题：BrowseComp Search 79 题均长 30.4 轮/35.3K tokens；SWE-bench Coding 96 题均长 19.4 轮/8.8K tokens；CompanyBench Workspace 25 题均长 58.5 轮/122.8K tokens）。在 25%、50%、75% 执行边界强制按 **10% 字符保留率**（IRC 校准后中位实现 0.0986，86.7% 落在 `[0.097, 0.103]`）生成工作记忆，再交给固定执行器（Search/Coding 用 Claude Opus 4.8，Workspace 用 GPT-5.5 Codex）在同等剩余预算 `T - b` 内续跑，评估指标为 `Avg@3`：

| 压缩器（Top 6 与底线） | Overall | Search (79) | Coding (96) | Workspace (25) |
|---|---:|---:|---:|---:|
| Claude Opus 5 (Max) | **68.5%** | 62.0% | **81.2%** | 40.0% |
| Gemini 3.8 Flash (High) | **65.5%** | 57.0% | 75.0% | **56.0%** |
| Kimi K3 (Max) | 62.0% | 50.6% | 79.2% | 32.0% |
| GPT-5.6-Sol (Max) | 59.5% | 51.9% | 76.0% | 20.0% |
| DeepSeek V4 Pro (Max) | 57.8% | 44.3% | 72.4% | 44.0% |
| HY3 (High) | 57.5% | 44.3% | 72.9% | 40.0% |
| 其余 6 款（GLM 5.3 Flash / Qwen 3.8 Flash / GLM 5.2 / Gemini 3.1 Pro Preview / Qwen 3.7 Plus / Doubao Seed 2.1 Pro） | 46.0%–57.0% | 34.2%–39.2% | 70%+–77.1% | 12%–40.0% |

- **整体落差**：12 款模型全集均值仅 **56.7%**（区间 **46.0%–68.5%**），即使最强 4 款模型也在 15.2% Search、7.3% Coding、32.0% Workspace 上集体失败。
- **长度不是决定因素**：域内前缀长度与续跑成功率几乎无关（`|ρ| <= 0.03`），真正决定成败的是**高承重事实密度与认知状态（已排除/待验证/已落盘）是否保留**。

### 2.2 关键反直觉发现：Coding 的稳健来自“磁盘状态驻留”，而非摘要可靠

跨 25% → 50% → 75% 压缩边界，不同任务呈现完全相反的斜率：
- **Search 持续退化**：`52.9% → 42.6% → 34.6%`（11/12 模型单调下降）。
- **Coding 反而上升**：`64.0% → 72.7% → 86.1%`（12/12 模型均在 75% 边界最高）。

论文 §3.4 与附录 F.3 的消融实验揭穿了原因：
1. **无历史、无摘要，仅凭边界时刻的仓库磁盘状态续跑**：成功率就达到 **66.7% / 58.1% / 71.9%**，大幅领先初始空仓状态（48.5% / 35.5% / 15.6%，分别高出 **+18.2 / +22.6 / +56.3 pp**）。
2. **是否已有文件改动落盘决定生死**：压缩前至少有 1 处文件编辑落盘的任务，严格 `Avg@3` 均值为 **86.9%**；尚未落盘编辑的纯调查任务仅 **53.0%**（`p = 3×10^-8`, `ρ = 0.62`）。一旦已有编辑落盘，是否跑过测试差异极小（86.5% vs 87.2%）。
3. **反例 Case G（`sympy__sympy-19040`）**：当 Agent 在压缩前已经定位到关键辅助函数 `dmp_diff_in`（`densetools.py:239`），但尚未改写文件时，4 款漏掉该符号名的压缩器在续跑中全部失败——执行器把仅剩 8 步中的 4 步浪费在重新翻找同一个函数上。

### 2.3 六大压缩错误模式与行为链路（§3.5，Tables 15–17）

92.5% 的提前失败（early failure）与 85.8% 的预算耗尽（budget exhaustion）至少包含以下 1 类压缩错误：

| 错误模式 | 提前失败占比 | 预算耗尽占比 | 主要下游失效行为 |
|---|---:|---:|---|
| **Premature Commitment (PC，过早承诺)** | **56.7%** | 46.0% | +5.2 pp 未经验证直接提交/宣称解决 |
| **Progress/State Loss (PSL，进度/状态丢失)** | **55.2%** | 44.6% | +13.8 pp 重复劳动、+8.3 pp 偏离约束 |
| **Critical Omission (CO，关键遗漏)** | 47.8% | 48.8% | +18.2 pp 重复劳动 |
| **Factual Distortion (FD，事实扭曲)** | 40.3% | 35.2% | +7.3 pp 未验证提交、+7.4 pp 重复劳动 |
| **Constraint/Goal Distortion (CGD，目标/约束失真)** | 25.4% | 24.3% | +10.5 pp 未验证提交 |
| **Lost Resolution (LR，排除状态丢失)** | 0.0% | 3.6% | +14.2 pp 重复劳动、+12.7 pp 冗余工具调用 |

- **反例 Case F（Lost Resolution）**：摘要保留了候选事实本身，却丢掉了“该候选已被排除”的结论状态，导致 8 次带开放态续跑中有 5 次耗尽全部 39 步去重复验证已经证伪的方向。

---

## 3. Claude Code 自动压缩物理机制与 5 原语磁盘交接（HQ 2026-12-09）

结合 Chroma Context Rot（2025-07，18 款模型 194,480 次调用）与 NoLiMa（`arXiv:2502.05167`，11/13 标称 128K–1M+ 模型在 32K 即跌破 `<1K` 基线的 50%），等待自动压缩本身就已在衰退区运行。HQ 核实截至 2026-12-09 的 Claude Code 自动压缩规则如下：

1. **触发阈值**：原生 1M 窗口模型默认把自动压缩上限封顶在 **400K**，扣除约 33K 摘要缓冲后在 **~367K tokens** 触发（覆盖优先级：`CLAUDE_CODE_AUTO_COMPACT_WINDOW` > `--autocompact` > `/autocompact` > `autoCompactWindow`）。
2. **选择性保留与静默丢弃**：
   - **保留**：根 `CLAUDE.md`、`MEMORY.md`（前 200 行 / 25KB）、Plan Mode 文件、当前 `git status` 快照、以及**最近最多 5 个且单文件 <5,000 tokens 的文件**。
   - **丢弃或降级**：**>5,000 tokens 的文件退化为仅剩路径**；已调用 Skill 按单 Skill 5K / 总计 25K 截断；**子目录嵌套 `CLAUDE.md` / `paths:` 规则、早期 Hook 提醒、堆栈跟踪、对话中途纠偏、以及已排除假设会被摘要抹平**。
3. **Compaction Deadlock（压缩死锁）**：巨型日志或测试输出瞬间填满窗口时，连摘要生成自身都超出预算，触发 `Prompt is too long` / `Error during compaction` 死循环；内置 `/rewind` 仅覆盖单会话最近 100 次编辑（约 30 天），不能恢复跨会话结构状态。
4. **5 原语磁盘交接架构与量化红线**：
   - **主动换班**：每 **45–60 分钟或 30–40 轮**主动交接，不拖到 95% 满窗；
   - **Goal Pin**：把最终目标与可机检 `--done` 标准钉死在磁盘文件；
   - **Cadence Journal**：每 10 次编辑写一次 `<=5KB` 日志，显式记录 `RULED_OUT` 死胡同，并将 `>1KB` 工具输出落盘外置；
   - **Event Checkpoints + Hook**：用 `PreCompact`（可返回退出码 2 或 `{"decision":"block"}` 拦截）与 `SessionStart (matcher: "compact")` 自动重注入目标、日志尾部与 `git status -sb`；
   - **低 Token 交接包（`<15,000` 前景 tokens）**：防止交接包本身触发二次压缩死循环；崩溃恢复必须用流式脚本从 JSONL 抽出 `<5KB` 摘要，禁止把数 MB 原始 transcript 贴回对话。

---

## 4. 离线交接包审计门禁落地

基于上述实证，本仓在 [`experiments/compaction-handoff-audit/audit_compaction_handoff.py`](../../experiments/compaction-handoff-audit/audit_compaction_handoff.py) 落地了纯 Python 3 标准库离线审计器（含 12 项基于真实隔离临时 Git 仓的正反/边界自测），在压缩前或跨会话换班前强制拦截 7 类高危失真：

1. `MISSING_GOAL_OR_DONE_CRITERIA`（防 CGD）
2. `DROPPED_RULED_OUT_HYPOTHESIS`（防 Case F / Lost Resolution）
3. `PREMATURE_COMMITMENT_UNVERIFIED`（防 PC 56.7% 提前失败）
4. `MISSING_SYMBOL_OR_FILE_ANCHOR`（防 Case G 未落盘符号遗忘）
5. `HANDOFF_TOKEN_BLOAT`（超 15,000 tokens 交接膨胀）
6. `OVERSIZED_REFERENCED_FILE`（引用 >5,000 tokens 大文件却无行号/符号摘要）
7. `GIT_STATE_DRIFT`（交接包宣称的分支、HEAD、脏文件/未跟踪文件与磁盘 `git status` 漂移）

**依据**：[CompAct-Bench arXiv:2611.25673v1](https://arxiv.org/html/2611.25673v1)（2026-11-19）、[HQ Compaction Guide](https://hqforwork.com/blog/prevent-ai-context-loss-compaction-checkpoints-handoffs)（2026-12-09）、本地离线审计器实跑结果 `experiments/compaction-handoff-audit/results.json`；在线多小时 LLM 自动压缩实跑标**未验证**；核实 2026-12-12。
