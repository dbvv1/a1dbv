# 长任务、并行与持续工作闭环

**目标是让一件真实工作到接收，而不是让 Agent 永远活跃。** 长时间执行、并行、恢复和事件自动化分别解决不同缺口。以下为一手外部材料推导的待试采用条件，核于 2026-12-25。

## 1. 接口未定先收敛，稳定后扩大并行

Quixote 前五周基本沿一条 Codex 主线程建立内存预算、生命周期和验证契约，后期才使用多工作树并行波次。Claire 的 12 小时任务用了七十个子代理，输出仍需拆九个 PR、独立模型挑战和人工复审。Sierra 角色体系涉及八十项权限，团队先规划再并行实施，用浏览器矩阵汇总验证。

大型任务不应由简单文件数量决定并行度。**同一关键接口、产品标准、共享分支尚未确定时，先由一个拥有上下文的执行者收敛；已有稳定行为与写入边界时，才拆独立交付。** 对代码改动重叠，设唯一写者；对研究审查可分别收集不共享答案的证据。最后检查合并后的实际消费者、版本与完整行为，而非聚合各组测试数。

Sierra 的两天百余 PR 对比的是团队估计的三个月，非同题对照；它说明可探索的做法，不表示每个小项目都要在执行前设计百个任务。

**一手依据：** [Quixote](https://kenn.io/blog/building-quixote/)、[Claire](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)、[Sierra 客户自报](https://openai.com/business/customer-stories/sierra-internal-ai-codex/)（本批 A+）。相关：[多 Agent 条件](../../08-multi-agent.md)、[长任务](../../decisions/long-tasks.md)。

## 2. 工作身份和环境，比对话身份更重要

Slack 的 Speck 从单会话/单开发环境侧车遇到真实限制：跨仓任务和 PR 栈放不进去，启动环境导致首消息等待。后来分开 Agent 循环与实际环境，使模型能选择多个相关仓库；每项工作有统一频道，包含讨论、环境、diff、PR，方便协作者及时纠正。Sierra 直接复用 Codex app-server 的会话、工具、MCP 等能力；Boris 在日常改用 Projects 也因终端切换让人分神。

**选择方式：** 现有 issue/PR 已能表示唯一工作和真实产物，就继续用它，不为统一 Agent 另建任务系统。确因跨仓环境选择受限、人工传递 review 和重复登录返工，再评估原生 Projects、云执行或 Agent runtime；真正依赖本机设备、浏览器或专属数据时，保留本地执行边界。切换会话时接手同一 checkout 的文件、待验项和明确决定，不假定完整聊天历史等同于正确状态。

**一手依据：** [Slack Speck](https://slack.engineering/speck-we-moved-the-agent-not-the-work/)（A+，其架构描述不要求读者自行搭建企业系统）、[Sierra](https://openai.com/business/customer-stories/sierra-internal-ai-codex/)（A+）、[Boris 原帖](https://x.com/bcherny/status/2135821781680509089)（[转录](https://www.nitter.cf/bcherny/status/2135821781680509089)）。相关：[上下文与接手](../../decisions/context-management.md)；[历史批次 Slack 证据](https://github.com/dbvv1/a1dbv/blob/d34e69e03ac211d721e8d7ed44e3b5fbf7c691ec/docs/research/2026-12-25-frontier-practice.md#slack)。

## 3. 按真实事件运行，让修复后观察成为接收条件

OpenAI 性能团队由人工调查到 Codex 协作，再提炼可用调查 Skill，利用历史故障评估，最终把告警变成任务。修复提出、工程师审查和部署后，接续同一个调查确认线上信号恢复。报告 1,700+ 调查，600+ 定位根因，两者均不等于已修复数。

**可迁移的最小闭环（不需要新编排器）：**

```text
出现真实告警或 issue → 建立唯一工作和复现/观测链接
→ 调查并交可审核修复 → 按原发布授权和检查流程接收
→ 确认新版本运行且实际业务指标恢复 → 关闭该工作
```

中途等待 CI/review 时休眠至事件，接到结果时继续核实际状态；缺失权限不通过另一个宿主重试绕行。没有事件时并不因为周期到达就新建修复。小团队可用已有 GitHub/CI 通知和 issue；高频稳定工作才值得复用 Skill 或自动订阅。

**一手依据：** [OpenAI Performance Factory](https://openai.com/index/how-openai-performance-factory-keeps-chatgpt-fast/)；[完整精读](readings/openai-performance-factory.md)。相关：[长任务验收与恢复](../../decisions/long-tasks.md)。

## 4. 稳定、多次重复的状态机和开放式工程任务用不同 runtime

Careem 的 ASDLC 不只把 Agent 放入原有聊天工具：团队将固定交接的长期状态流程与开放研究/开发分开使用 LangGraph 和 Claude SDK。当任务需要跨角色输出时，其团队报告最常见接口问题是缺字段、自由文本和未约定假设，因此给每个职责写必需输入、固定输出与明确失败状态。交互和事件触发运行的批准边界相同。

**不用复制企业流水线：** 对重复入队/审批/发出结果/待事件的工作，用既有可靠工作流承载状态；开放式代码问题保留原生模型的自主循环，由产物和真实验收结束。只有在两个角色之间的交接确有失败时，为该边界约定最小输入输出；对缺输入或不明状态返回明确失败，不能推测下游已接收。其大规模采用和每工程师部署增加是团队自报的前后比较，非独立对照。

**一手依据：** [Careem 2026-12-08 工程复盘](https://engineering.careem.com/tech/posts/agentic-sdlc-at-careem-running-the-software-life-cycle-with-ai-agents)（A+，2026-12-25 核）；相关：[多 Agent 取舍](../../08-multi-agent.md)。
