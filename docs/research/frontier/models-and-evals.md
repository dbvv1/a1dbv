# 模型、投入与真实评测

**用本项目的任务类型和接收质量决定型号、effort、扩展与流程，不把排行榜、token 数或跑了很久作为收益依据。** 以下是外部证据支持的待试方法，非本仓模型实测；核实 2026-12-25。

## 1. 真题重建与多个正确实现

Uber 从 1,075 个真实合入 PR（3 套仓库）形成评测。原基线的目标行为失败，修复版通过；也评价 build、lint、回归、范围与代码质量，并允许与合入 diff 不同的正确实现。原答案留在组织者侧，不作为 prompt 或可读帮助材料。

**如何对照自己的做法（未试）：** 取一个代表性的公开 issue 和对应父提交，将需求改成用户实际可观察行为，不给 PR diff；在固定项目、依赖和客户端下对比。为组织者另保存目标测试、旧红新绿及实际用户验收。两组用同一工具权限与预算上限，记录环境失败、放弃、超时，不能把未运行当通过。为了比较方法，固定模型/effort；为了比较模型，只换模型；同理单独比较 effort，不同时重写 AGENTS。

**一手依据：** [Uber SWE Benchmark](https://www.uber.com/us/en/blog/uber-swe-benchmark/)；[完整精读](../2026-12-25-frontier-practice.md#uber)。相关：[评测设计](../../22-agent-evaluation.md)、[已有主线对照提案](../../../experiments/long-horizon-feedback-pair/README.md)。

## 2. 小分差与真实额外发现是两回事

| 外部结果 | 影响什么决定 |
|---|---|
| Uber Go：GPT-6.3 Astramax/high 得分 0.764/0.751，max 费用约 2.1 倍，区间 ±0.035 | 这点差距不能证明升级值得；同成本和质量等级下看真正额外成功的任务 |
| OpenAI 旧模型的过期实验审查：6 Astra Ultra 142 项/$109.06，6.1 Sol Ultra 131 项/$15.12，Sol Medium 86 项/$5.27 | 高档额外发现部分实际依赖关系；若漏了这一类关键缺陷，更贵路线可能仍合理 |
| Anthropic 44 题客服对照：强制逐调用 Reviewer 使成本升约 89%，准确率未提高 | 复审应解决真实漏项，不能把其客服百分比当 AI coding 的预算测算 |

三个对照的任务不同，不能相减、平均或据此宣布某模型更强。Uber 的 Java/Python 部分 6.3 数字是推算，不是实跑。

**可采用的选择方法：** 用同题结果列「只有强配置发现的错误」「便宜配置已能完成的工作」两栏，验证前者是否真的有业务后果。如果两边都通过既定验收，优先考虑成本和时间；如果强模型解决了阻断、低档失败或隐藏回归，先解决质量目标再谈预算。场景异质时按实际任务类型分类，而不是建立一张全任务全局排名。

**一手依据：** [Uber 原表](https://www.uber.com/us/en/blog/uber-swe-benchmark/)，[OpenAI 维护对照](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)，[Anthropic 去冗余对照](https://claude.dev/blog/unhobbling-agent-harnesses/)。相关：[模型与 effort 分工](../../decisions/model-roles.md)。

## 3. 把会话账单、验证计算与人力放在不同栏

Quixote 九周公布 210.5 亿 token、API 等价约 9,647 美元；作者记录本地 token 中约 97.5% 为 cache read、审查折算约 11.3% 成本。Afterlight 场景长时间烘焙则主要是 CPU/GPU 工作。两者提醒读者：消耗时间，不一定是模型在推理；API 等价成本不是订阅扣款；增加复核的费用只有验收结果才可解释其值不值。

至少分开记录：到可交付的墙钟时间、模型用量及收费口径、真正运行测试与渲染的时间、人工中断及返工。缺 token 或失败回合最终账单就标未知，不补零。不用把每个短任务变成账本；仅在比较路线时固定记录口径。

**一手依据：** [Quixote](https://kenn.io/blog/building-quixote/)、[Afterlight](https://developers.openai.com/blog/building-afterlight-with-astra)。相关：[成本与模型](../../02-models-and-cost.md)、[复盘全文](../2026-12-25-frontier-practice.md#quixote)。
