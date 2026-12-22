# 2026-12-12 · Harness Tax、推理档位与规则文件实证核查记录

> **三行结论**：
> 1. **主结论**：2026-11/12 一手大规模实证显示，同一模型外挂重型套壳或默认多子 Agent 带来的是显著成本膨胀（HarnessTax 中位 1.33×、最高 5.1×；Codex 子 Agent 3×–24×；Surge Compound Engineering 8×）而非稳定成功率提升；面对复杂欠定义任务，先提高推理档位（Surge `xhigh` +11.3 分 / 3.5× 成本）比堆叠 17 个子 Agent 更划算。
> 2. **适用边界**：规则文件不是越短越好——ETH v3 附录 B 表明仓库文档缺失时生成文件反提升 +2.7%，且文件长度与通过率／成本无显著相关，真正推高成本的是额外测试／探索指令与常驻未调用的工具定义；模型跨代升级后须撤销不再承重的套壳层（Anthropic 2026-03）。
> 3. **未验证边界**：本轮受限环境未对闭源 CLI（Claude Code、Codex CLI、Cursor CLI）运行在线模型配对实验，所有闭源 CLI 的在线运行与等预算配对得分均标为**「未验证」**；本地可重跑脚本仅验证跨端文件加载契约、字节预算、导入语法与二次方上下文成本敏感度。

## 1. 一手原文核查清单（通读全文，非摘要转述）

### 1.1 HarnessTax（arXiv:2612.05657v1，2026-12-03）

- **来源**：Melissa Z. Pan, Shuo Yang, Negar Arabzadeh, Wei-Lin Chiang, Ion Stoica, Matei Zaharia（UC Berkeley & Arena），[全文](https://arxiv.org/html/2612.05657v1)（通读正文及附录 A–D）。
- **实验规模**：8 个模型（Claude Fable 5、Opus 5.5、Opus 4.8、Sonnet 4.6、Haiku 4.5、GPT-5.6 Sol、GPT-5.6 Luna、Kimi K3）、3 个主 Harness（Claude Code、Codex CLI、仅 4 工具的 Pi：`read/write/edit/bash`）外加 5 模型子集的 Cursor CLI；4 个基准（SWE-bench Lite `30×3` high、Terminal-Bench 2.0 `30×3` high、Terminal-Bench 4.0 `63×1` max、TB-Science 0.1 `70×1` max）。主实验 7,092 次、含控制消融与 Cursor CLI 共 11,887 次运行，总记录成本 $76,010.38、86.54B tokens。
- **核心实证**：
  - **RQ1（成本税远大于成功率差）**：SWE-bench Lite、TB2、TB4 的 72 组同模型跨 Harness 比较中，51/72 组存在统计可检出的成本差（Holm 校正后 37 组），仅 2/72 组存在成功率差（Holm 后 0 组）。在 36 组成功率相近（±10% TOST）的配对中，**中位 Harness Tax 为 1.33×**（原生 API 子集 1.32×），最高达 **5.1×**（SWE-bench Lite 上 GPT-5.6 Luna：Claude Code 对比 Pi）。去除噪声后的跨 Harness 成功率标准差仅 1.8pp，约为跨模型标准差（15.9pp）的 1/9；成本标准差跨 Harness 为 1.5×、跨模型为 3.0×。**4 工具的 Pi 在全部 4 个基准上均落入成本—成功率 Pareto 前沿**。
  - **RQ2（厂商自家 Harness 无显著主场优势）**：21 组同模型比较中，厂商自家 Harness 从未以统计可检出的幅度领先最佳替代 Harness，且在 17/21 组中比 Pi 更贵。
  - **RQ3（成本驱动拆解）**：
    - 短任务由**固定前缀（系统提示 + 工具定义）**主导：Fable 5 在 Claude Code 首次调用输入达 32K–33.5K tokens（Pi 仅 2.5K）；SWE-bench Lite 上 **23 个声明工具中有 18 个从未被调用**，消耗了 **31.2%** 的总成本（各模型在 SWE-bench Lite 占 9%–31%、TB4 占 3%–12%，仅 `Workflow` 工具定义就占 10.2%）。
    - 长任务由**累积上下文与工具输出**主导：压缩前总输入按调用轮次 $n$ 近似二次方增长（附录 C.3：$n p + h \frac{n(n-1)}{2}$）；单条工具输出在 TB4 被重复发送 20–112 次（SWE-bench Lite／TB2 为 7–40 次），Shell 与读文件占工具输出成本的 ≥90.7%。
    - 子 Agent 重复读放大开销：GPT-5.6 Luna 在 SWE-bench Lite 上 5.1× 额外成本的 72% 来自 Claude Code 子 Agent；Sol 在 TB4 上 73% 的子 Agent 文件读取重复读取了其他 Agent 已读过的文件。
  - **RQ4（Harness 何时确实影响成功率）**：少数系统级工程细节会导致成功率差异，而非复杂提示或编排——(a) Pi 缺少严格图片缩放（TB-Science 细胞谱系题在 18 张图后触发 30 MB 请求上限，Claude Code 缩至 ~0.7 MB 读了 437 张）与默认 bash 超时；(b) Codex 对拒绝请求自动重试最多 5 次（挽回 16 次通过）；(c) Claude Code 与 Codex 退出时清理后台进程，导致 TB2 `pypi-server` 失败 17/48 次（Pi 24/24 全过）；(d) **子 Agent 漏传禁令导致越界**：Sol 在 TB-Science 上仅在 **24%** 的子 Agent 提示词中复述了“禁止联网查题”，未收到复述的子 Agent 有 26/680 抓取了基准材料，收到复述的为 0/187。
  - **RQ5（单因素控制消融，Codex 24 组比较中成功率 0/24 统计可检出，汇总 −1.9%）**：
    - **开子 Agent（Codex）**：High 档 TB2 成本 **3.0×**（$0.93→$2.84）、成功率 −3.3%（不显著）、墙钟耗时 **1.24×**（5.4m vs 4.4m）；Max 档成本暴涨 **10×–24×**（SWE-bench Lite 24.1×、TB2 10.0×、TB-Science 14.2×，均派 60.8 个子 Agent），无统计可检出增益（TB-Science 有 3 例通过来自抓取基准文件）。
    - **精简为 4 个直接工具（Pi4／Native4，不开 code mode）**：10/12 组降本（TB2 降 21%–27%），成功率无统计可检出变化。
    - **仅压缩工具描述文字**（减少 492 tokens，占首轮 5%–6%）：成本（+2%）与成功率均无统计可检出变化。
    - **工具单次输出上限 2,000 tokens**：TB2 上为 Luna 降本 **26%**、为 Sol 降本 **14%**（通过 Holm 校正），成功率无统计可检出下降。
    - **提前收紧压缩阈值（Claude Code，Opus 5.5，15 道 TB4，默认 167K）**：反而更贵、更慢、更差——**100.8K**：成本 1.70×、耗时 1.66×、成功率 −13.3%；**64.8K**：成本 1.47×、耗时 1.56×、成功率 **−24.4%**（Holm p=0.047，15/45 次因重复压缩保护提前终止）；反观 **1M 不压缩**：成本 0.94×、耗时 0.72×、成功率 −2.2%（不显著）。
- **边界与反例**：四套基准均以单仓 CLI 编程／科学终端题为主，未覆盖需要人工介入、长周期多 PR 协作或前端视觉验收的工程场景；不能推成“任何场景都不需要子 Agent 或压缩”。

### 1.2 Surge AI Harness Benchmark（2026-11）

- **来源**：Nick Heiner（Surge AI），[全文](https://surgehq.ai/blog/benchmarking-coding-agent-harnesses)。
- **实验规模**：100 道来自 Surge `sudo L7` 基准的真实软件工程题（真实授权代码库、欠定义需求、8 维度资深工程师评分标准），固定模型 **Claude Opus 5.5**（Claude Code）。
- **核心实证**：
  - **原生 Claude Code 提高到 `xhigh` 档位**：相对 `medium` 原生提升 **+11.3 分**，成本 **3.5×**（Verification & Thoroughness +14.9、Persistence +9.8、Thought Partnership +7.0）。典型案例（视频剪辑拼接崩溃）：`medium`（$0.12，14/100）修完表层崩溃即停；`xhigh`（$0.41，100/100）追查回退分支并捕获第二处崩溃。
  - **轻量技能包 Superpowers**：相对 `medium` 原生 **+2.4 分**，成本 **~1.1×**（+10%）。
  - **Claude Code 内置 `/goal` + `/code-review`**：**+3.3 分**，成本 **1.8×**。
  - **重型多 Agent 套件 Compound Engineering**（37 条技能，单题派 17 个子 Agent：5 规划、5 精简、7 代码评审）：成本 **8×**，无统计清晰增益（摘要段指出整体弱于原生）。典型反例（活动报名邮件加 Zoom 密码）：全部 17 个 Agent 均漏掉“未付款报名者提前收到密码即可参会”的业务安全缺陷。
- **边界与反例**：作者明确列出局限——仅测单一模型（Opus 5.5）与单一任务分布；未测 `xhigh` 叠加 `/goal`＋`/code-review`；未做等美元或等时长预算匹配，因此不能直接宣称某一组合在所有预算下必然胜出。

### 1.3 ETH Evaluating AGENTS.md v3（arXiv:2602.11988v3，2026-09-29 修订）

- **来源**：Thibaud Gloaguen 等（ETH Zurich & LogicStar.ai），[全文](https://arxiv.org/html/2602.11988v3)（通读正文及附录 A–E）。
- **实验规模**：SWE-bench Lite（300 题，11 个热门 Python 仓）+ CTXbench（138 题，12 个含开发者提交上下文文件的小众 Python 仓）；4 个配置：Claude Code（Sonnet 4.5）、Codex（GPT-5.2、GPT-5.1 mini）、Qwen Code（Qwen3-30B-coder）。
- **核心实证**：
  - **LLM 自动生成（`/init`）**：成功率 −0.5%（SWE-bench，p=0.87）与 −2%（CTXbench，p=0.37），8 组中有 5 组下降；步数 +2.45/+3.92，成本 **+20% / +23%**（p<0.001）。
  - **开发者手写**：平均 +2.4%（对比无文件 p=0.21 不显著），但**显著优于 LLM 生成文件 +7%**（p=0.038），除 Claude Code 外均提升；步数 +3.34，成本最高 **+19%**（p=0.0126）。
  - **轨迹机制**：Agent 确实遵守指令（提到 `uv` 调用 1.6× vs <0.01×，仓内工具 2.5× vs <0.05×），但代码库概览未加快定位补丁文件，且推理 token 增加 **+10%–22%**（GPT-5.2 +22% SWE / +14% CTX 生成、+20% 手写）。
- **关键反例（附录 B，防止一刀切删文件）**：
  1. **文档缺失时生成文件反有益**：人为移除仓库内所有 `.md`、`docs/` 与示例文档后，LLM 生成的上下文文件使通过率**提升 +2.7%** 并反超手写文件。
  2. **长度本身不是成本主因**：上下文文件长度与通过率、成本均无显著相关；成本上升主要来自遵循额外指令（消融测试指令后成本显著下降，CTX p=0.023、SWE p=0.0035）。
  3. **语言局限**：样本全为 Python，小众语言／专有构建链未测。

### 1.4 Anthropic 长程 Harness 演进（2026-03-24）与 OpenAI Harness Engineering（2026-02-11）

- **Anthropic 2026-03**（Prithvi Rajasekaran，[全文](https://www.anthropic.com/research/harness-design-long-running-apps)，承接 2025-11 [初版](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)）：
  - **跨代减法规律**：Sonnet 4.5 存在“上下文焦虑”须强制 context reset + 交接文件；Opus 4.5 消除上下文焦虑后撤掉 reset 改用连续会话 + SDK 自动压缩；Opus 4.6 进一步撤掉 sprint 分段，把独立 Playwright Evaluator 后移到收尾轮次。
  - **经济边界**：复古游戏制作器（Opus 4.5）单体 20 分钟／$9（游玩模式损坏）vs 完整 Planner+Generator+Evaluator 套壳 6 小时／$200（核心可玩）；DAW V2（Opus 4.6）3h50m／$124.70（3 轮构建／QA 抓出仅存桩代码的假交互）。核心原则：**套壳每一层都在编码“模型独自做不到什么”的假设；新模型落地后须重审并拆除不再承重的层；独立 Evaluator 只在任务超出当前模型单体稳定边界时才值回票价。**
- **OpenAI 2026-02**（Ryan Lopopolo，[全文](https://openai.com/index/harness-engineering/)）：
  - 空仓起步 5 个月、3→7 名工程师、约 100 万行代码、约 1,500 个 PR（人均 3.5 PR/天）、0 行手写代码。
  - **规则文件反例**：“一本大百科 `AGENTS.md`”失败（挤占上下文、迅速腐烂、无法机械检查）；改为 **~100 行短 `AGENTS.md` 作为目录地图**，指向结构化 `docs/`（唯一事实源）+ 机械 linter + 定期文档清理（doc-gardening）与黄金原则 GC Agent。
  - **边界**：明确提示端到端自治高度依赖配套工程基础设施（按 worktree 启动、CDP MCP、临时 LogQL/PromQL 可观测栈），无对应基础设施不可直接套用。

## 2. 跨端 `AGENTS.md`／`@AGENTS.md`／`--trust` 本地核查与成本敏感度

为避免停留在纸面摘要，本轮落地了纯标准库可重跑脚本 [`experiments/harness-tax-and-loading-audit/check_harness_and_loading.py`](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)（使用说明与结果见 [`README.md`](../../experiments/harness-tax-and-loading-audit/README.md)）：

- **A 部分（确定性跨端加载契约矩阵 + 本仓实查）**：覆盖 Codex 32 KiB 预算截断、项目级空 `AGENTS.override.md` 静默遮蔽、Codex `0.169.0+` 未信任 CI 目录缺 `--trust` 跳过、Claude Code 祖先目录 `CLAUDE.local.md` 抑制原生 `AGENTS.md` 回退、`@AGENTS.md` 紧贴标签缺空行（#110857）、嵌套 `@AGENTS.md` 不遮蔽未导入的祖先 `AGENTS.md` 以及缺文件边界，共 9 项回归自测全部通过，并对 `a1dbv-core` 根目录与嵌套子目录链做了实查。
- **B 部分（HarnessTax 附录 C.3 二次方上下文与前缀成本计算器）**：按 $T_{\text{input}}(n, p, h) = n p + h \frac{n(n-1)}{2}$ 复算短（10 轮）、中（30 轮）、长（80 轮）任务在不同前缀（2.5K vs 32K）、工具输出截断（−20%）与 3× 子 Agent 放大下的累计输入倍率，并核算本仓 `AGENTS.md` / `CLAUDE.md` 在 Codex 32 KiB 预算内的占比。

## 3. 未验证边界（诚实标注）

| 未验证项 | 当前状态 | 原因与补测条件 |
|---|---|---|
| 闭源 CLI（Claude Code、Codex CLI、Cursor CLI）实时在线运行加载核查 | **未验证** | 本地环境禁调 `claude`（网关 503）且子 Agent 池处于额度限制，本轮脚本验证的是已公开文档／源码契约与本地文件结构，非闭源二进制实跑 |
| 同题等美元／等时长配对：`xhigh` 单体 vs `medium`＋窄 Skill／子 Agent | **未验证** | Surge 2026-11 未做等预算匹配，本仓本地无在线闭源模型配对额度；后续须在同基线、同预算、交错排程下补测 |
| 非 Python 生态（Rust、C++、Unity 等小众工具链）的 `AGENTS.md` 消融 | **未验证** | ETH v3 与 HarnessTax 主体均以 Python／通用终端题为主，尚无跨语言同口径消融数据 |

**依据**：[HarnessTax (arXiv:2612.05657v1)](https://arxiv.org/html/2612.05657v1)、[Surge AI Harness Benchmark](https://surgehq.ai/blog/benchmarking-coding-agent-harnesses)、[ETH Evaluating AGENTS.md v3 (arXiv:2602.11988v3)](https://arxiv.org/html/2602.11988v3)、[Anthropic Harness Design (2026-03)](https://www.anthropic.com/research/harness-design-long-running-apps)、[OpenAI Harness Engineering (2026-02)](https://openai.com/index/harness-engineering/)、[本地可重跑核查脚本](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)；核实 2026-12-12。
