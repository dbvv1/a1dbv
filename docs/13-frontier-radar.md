# 13 · 前沿雷达：下一次真实编码任务值得改什么

<a id="本周-top-5"></a>
<a id="30-秒选择这些变化值得你改什么"></a>
<a id="本轮精选哪些变化会影响实际工作2026-10-15-补核"></a>

**2026-12-25｜按眼前的决定读，不按发布日期装工具。** 下表区分一手产品事实、外部研究者同题比较和本仓实测。新做法均为待验证候选（untested）；没有本仓同任务、同模型对照，不替换已有效的默认配置。

| 现在要决定什么 | 看哪一个证据；可以做什么 |
|---|---|
| 复杂任务要不要换模型，或让它连续跑更久？ | **一手 · 12-11**：[OpenAI 发布](https://openai.com/index/introducing-gpt-6-3-astra/)与[模型指南](https://learn.chatgpt.com/docs/models)。6.3 Astra 和 Persistent Mode 是不同的选择。先在实际客户端查模型与模式；难点是跨步骤推理时才比较型号，难点是运行中断则先核保存的产物与可恢复步骤。发布不证明工具已在你的账号出现，也不证明旧任务值得迁移。[单次启动与型号选择](decisions/model-roles.md) |
| Claude Code 更新后，复跑为何结果不同？ | **一手 · 12-21**：[2.1.354 变更说明](https://code.claude.com/docs/en/changelog)。部分原先保存的 5.5 选择迁移到对应 5.6，新选择的 effort 可能回到 medium；显式固定的模型 ID 与企业配置要单独核。复跑时记实际型号和 effort，不把变化归因于提示词。[Claude Code 入口](01-agents/claude-code.md) |
| Agent 能修真实 bug，但要不要为它安装整套流程？ | 看下节的两组同题反例。先定位实际漏项：是没重放旧缺陷，还是没有人检查产物？两者用不同检查。[扩展取舍](decisions/skills-and-plugins.md) |
| 界面项目所有测试都绿，能交付吗？ | **一手研究 · 12-21**：[ProgramBench Pro 附录 C](https://arxiv.org/html/2612.33947v1#A3.SS2)。777 次运行中，60 次显式报告自测数量；这组的自测平均通过率为 97.2%，独立场景得分 46.0，**不同指标、非全样本**。Joplin 例：在指定笔记本新建笔记，重命名后再检查正文而非只看列表标题。拿一条关键用户操作，在交付物上走完并查状态。[验收模板](../templates/codex/.agents/skills/verify-completion/SKILL.md) |
| 工具已经写入，随后轮询断线，该不该重发？ | **一手 · 12-23**：[Codex 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0)、[重试实现与测试](https://github.com/openai/codex/pull/68372)。在双方支持任务协议且已有任务 ID 时，继续查该任务；未取得 ID 或副作用不明时，到目标系统读回状态。轮询恢复不是回滚，也不是重新执行写操作的许可。 |

**深入阅读（不是安装清单）：** [2026 年末 16 篇一手工程复盘](research/2026-12-25-frontier-practice.md)把 Claire Vo、Quixote、Afterlight、Shopify、Uber、Claude Code 团队等实践按真实反馈、迁移、评测和长期工作组织，保留失败、结果与适用边界。

## 流程包还是原生

**一手研究 · 12-17：[RELAI 原表](https://relai.ai/blog/1-2m-github-stars-6-skills-most-made-claude-code-codex-and-antigravity-worse)。** 15 个来自真实合入 PR 的修复题，每题每配置三跑。Codex / GPT-6.3 Astra medium 不装包有 20/45 次被判可合入，加 Superpowers 后为 18/45；Claude Code / Opus 5.5 对应 20/45、22/45。这里是评审判定，不是上游合入；同一流程在两个配置上方向相反，不能顺推到 OpenSpec、界面设计或下一代模型。

**相反结果也要留：**[MergeReady-Bench 的 Vue 试验 §6](https://arxiv.org/html/2612.02506v1#S6)在七道题的指定配置上，将自查换为只读子代理复审，判定可交付从 22/70 到 31/70，平均每跑从 $0.44 到 $0.81。复审与部分判分使用同一模型，未留出新任务。需要的是额外发现并修正真实问题，不是多一份审查报告。

**怎么用：** 若声称回归测试能抓旧 bug，把**同一条新检查**分别给未修基线和候选版：先因为目标缺陷失败，再因修复通过；缺依赖或构建失败不算红灯。若本来就能做到，不为此安装流程包。比较流程时固定任务、模型、工具权限和验收，对照记录通过项、到接收的耗时与总费用；未测费用写未知。

<a id="值得一试近4周的新项目与做法"></a>
<a id="新冒头新项目与有新意的用法"></a>
<a id="代表机制按任务采用不按热度装齐"></a>

<a id="1-时间线2026-年发生了什么"></a>

<a id="4-争议与反思"></a>

<a id="28-harness-engineering之争工程能不能替代读代码"></a>

<a id="22-价格战同档模型价格一个季度内降了-4050"></a>

<a id="23-harness-的隐性成本被量化了"></a>

## 以前的证据去哪里

- <a id="agent-reach-public-trial"></a>**本仓实测 · 搜索工具**：[Agent-Reach 隔离试用](research/2026-10-29-agent-reach-trial.md)得到 5 条公开 GitHub 搜索结果，没有增加能改变选择的原文；被拒的读取没有绕过，中文平台未测。
- <a id="test-protection-contract-change"></a>**社区 · 测试保护反例**：[作者固定任务](https://github.com/second-time-is-a-bug-book/book-companion/blob/b0a04d5b584b7d1c6afc8b9c365c19073929b570/experiment/tasks/BATCH-2.md)中 T4 要改旧契约；有规则的 30 跑中，23 次仍留旧单测失败。不能据此取消所有测试保护；规格确需改变时明确哪条断言应由谁接收。
- **本仓实测（限定任务）**：[既有工具试用与反例](research/2026-10-22-frontier-trials.md)。要查某个插件在什么输入下有用、在哪一步失效，从试用记录找，不把清单当安装建议。
- **本仓流程对照**：[早期短任务](../experiments/strong-short-task-20261117/README.md)与[长回合设计](../experiments/long-horizon-feedback-pair/README.md)。有部分运行记录不等于两个完整任务都已验收；方案也不是结果。
- [旧雷达：逐条来源、试用与机制（固定版）](https://github.com/dbvv1/a1dbv/blob/82f89d80045c9a8e4d368499dd870e8d499641ad/docs/13-frontier-radar.md#L18-L194) · [历史时间线、争议与原始引文（固定版）](https://github.com/dbvv1/a1dbv/blob/82f89d80045c9a8e4d368499dd870e8d499641ad/docs/13-frontier-radar.md#L195-L395)。旧结论按当时的型号和工具版本读，不再显示为“本周 Top 5”。
