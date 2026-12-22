# 2026 编码 Agent 跨会话记忆腐化、200 行/25KB 静默截断与冲突消解核查记录

> 核查日期：2026-12-12  
> 关联文档：[03 · 上下文工程](../03-context-engineering.md)、[17 · 故障排查](../17-troubleshooting.md)  
> 关联离线门禁：[`experiments/agent-memory-rot-gate/`](../../experiments/agent-memory-rot-gate/README.md)

## 1. 核心问题：为什么自动记忆会“越记越差”？

随着 Claude Code Auto Memory、Codex Memories 等内置跨会话记忆普及，2026 年真实长程项目暴露出四类高频失效模式：

1. **倒序丢新的静默截断（200 行 / 25KB 上限）**：`MEMORY.md` 索引通常按时间顺序追加；一旦超过启动加载上限，尾部**最新**学到的规则与修复经验会被最先静默截断，且终端无明显报错。
2. **记忆投毒与死链腐化（Memory Poisoning / Rot）**：历史纠正不会随代码重构自动失效（例如引用已删除文件路径或被推翻的架构约定），旧笔记持续污染新会话决策。
3. **规则冲突的任意裁决**：当手写规则（`CLAUDE.md` / `AGENTS.md`）与自动记忆或不同主题文件给出相反指令时，模型并非按时间先后覆盖，而是可能随机采信旧规则或做折中改坏构建。
4. **敏感凭据误入持久记忆**：调试过程中粘贴的 Token/API Key 若被自动写入本地记忆文件，会形成脱离密钥管理器的持久化明文副本。

## 2. 一手资料核查摘要

### 2.1 Claude Code 官方记忆契约（2026-12-11）

- **来源**：[Claude Code Docs — How Claude remembers your project](https://code.claude.com/docs/en/memory)（核实 2026-12-12）
- **核心事实**：
  - **两类入口分工**：`CLAUDE.md`（或仓库既有的 `AGENTS.md`）由开发者手工维护、每次会话全量加载，用于编码规范、工作流与架构边界；**Auto Memory** 由 Claude 自动维护、按仓库隔离并在同仓 worktree 间共享，用于个人偏好、纠正记录与代码无法直接推导的项目上下文。
  - **硬加载上限**：每次会话启动仅加载 `MEMORY.md` 的**前 200 行或前 25KB**（先到为准），其余主题文件（如 `debugging.md`、`patterns.md`）按需读取。
  - **非强制执行边界**：官方文档明确指出，`CLAUDE.md` 与 Auto Memory 都只是“上下文（context）”，不是强制配置（enforced configuration）；必须阻断的高危动作必须落到 `PreToolUse` Hook。

### 2.2 真实生产失效：`anthropics/claude-code#57574` 与长程项目“丢新保旧”（2026-05 / 07）

- **来源**：
  - [GitHub Issue `anthropics/claude-code#57574`](https://github.com/anthropics/claude-code/issues/57574)（2026-05-09）
  - [Reddit `r/ClaudeAI` 生产复盘](https://www.reddit.com/r/ClaudeAI/comments/1v8dnkl/claude_codes_memory_index_has_an_undocumented/)（2026-07-27）
  - [Medium Data Science Collective — The Two Silent Rots](https://medium.com/data-science-collective/i-helped-50-000-people-set-up-claude-code-heres-what-i-didn-t-tell-them-1e9a9e936b74)（2026-07-19）
- **核心事实**：
  - 在约 60 个会话的长程企业仓实录中，`MEMORY.md` 膨胀至 `34.3KB` 后触发截断（系统提示中埋藏 `WARNING: MEMORY.md is 34.3KB (limit: 24.4KB)`），但用户终端无任何报错；模型开始悄悄忽略尾部近期规则。
  - **最反直觉的机制**：由于 `MEMORY.md` 默认按时间追加，截断**保留最老的条目、丢弃最新的条目**——即上周刚踩坑写下的关键规则最先消失。
  - 社区实操对策：① 将 `MEMORY.md` 严格当成按“丢失代价”降序排列的精简索引（而非流水账日志）；② 限制允许自动写入的内容类别，禁止把已完成的 TODO 逐条写入索引；③ 对冲突与过期条目做定期剪枝。

### 2.3 学术基准实证：MemDev-Bench（2026-09-15）

- **来源**：[MemDev-Bench: Does Memory Help Code Agents? Benchmarking Memory Systems over Real Repository Histories](https://openreview.net/forum?id=nyjeTpcRHY)（OpenReview，2026-09-15）
- **核心数据**：
  - 在真实仓库历史的改进任务（Improvement Tasks）上，Claude Code Auto Memory 在相关历史下达到 **43.6%**，在含噪历史下回落至 **41.4%**；
  - Codex Memories 在相关历史下将解决率从 **37.6%** 提升至 **46.6%**；
  - **关键机制发现**：噪声记忆抵消收益的主要路径是**增加伤害（Harm）**而非仅仅降低召回（Rescue 几乎不变：Claude Code `12.3% → 11.8%`）。这意味着“不清理的过期记忆”会主动把原本能做对的任务带偏。

### 2.4 仓库版本化交接 vs 自动记忆边界（2026-12-06）

- **来源**：[DEV Community — Keeping your AI's memory in the repository](https://dev.to/aws-builders/keeping-your-ais-memory-in-the-repository-work-logs-and-commits-that-let-work-continue-when-the-2oa8)（2026-12-06）
- **核心建议**：项目级变更历史、架构决策与可复现工作日志应随代码进入 Git 仓库（经 `git diff` 审计、可单行删除回退），自动记忆仅保留个人交互偏好与临时纠正；避免把跨会话关键状态交给不可审计的黑盒摘要或静默截断索引。

> **文献检索诚实说明**：提案中提及的两篇二级博客（The Tool Nerd 2026-10-22、Ali Süleyman Topuz 2026-10-04）在本次联网检索中**未检出原帖**，故本文所有数据与机制结论均严格锚定上述已直接核验的一手官方文档、GitHub Issue 与 OpenReview 论文。

## 3. 三层记忆分工与剪枝 SOP

| 层级 | 存放位置与维护者 | 适合存放 | 禁止存放 | 审计方式 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 手写规则层** | 仓库根 `AGENTS.md` / `CLAUDE.md`（人写、Git 管理） | 稳定的构建/测试命令、不可违背的仓库约定、指向按需文档的短索引 | 临时排错流水账、安全硬边界（应交给 `PreToolUse` Hook） | PR 评审 + 常驻上下文体积审计 |
| **2. 自动记忆层** | `MEMORY.md`（<=200 行且 <=25KB）+ 按需主题 `.md`（Agent 写、人定期审） | 个人协作偏好、近期纠偏指针（按丢失代价排序，细节下沉主题文件） | 明文密钥/Token、逐条 TODO 日志、已推翻的旧架构结论 | 每周或大重构后跑 `check_memory_rot_gate.py` |
| **3. 仓库事实层** | Git commits、ADR、`docs/`、测试与 Lint 规则 | 代码结构、接口契约、已验证的故障回归夹具 | 脱离代码版本验证的口头约定 | 自动化测试 + CI 门禁 |

## 4. 适用边界与「未验证」声明

- **已在本仓验证**：离线静态审计门禁 [`check_memory_rot_gate.py`](../../experiments/agent-memory-rot-gate/check_memory_rot_gate.py)（纯标准库，常规与 `python -O` 双模式 14 项内置自测全绿，覆盖 200 行/25KB 截断、明文密钥、死链主题文件、过期工作区路径与同主题中英文规则冲突）。
- **明确标为「未验证」**：
  - 长周期多模型（Claude / Codex / Gemini）线上真实会话中自动记忆的端到端准确率与回归成本，本仓**未验证**；
  - 第三方向量数据库记忆层（如 Mem0、图记忆 MCP）与纯 Markdown 索引在同题同预算下的真实配对胜负，本仓**未验证**；
  - 静态冲突检测基于明确极性词（如 `always/must/prefer` vs `never/avoid/do not`、`始终/必须` vs `禁止/禁用`）与共同主体词匹配，无法覆盖隐式语义矛盾，仍需结合人工审阅。
