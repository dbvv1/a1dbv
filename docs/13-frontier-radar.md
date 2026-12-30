# 13 · 前沿雷达：下一次真实编码任务值得改什么

<a id="本周-top-5"></a>
<a id="30-秒选择这些变化值得你改什么"></a>
<a id="本轮精选哪些变化会影响实际工作2026-10-15-补核"></a>

**这是近期值得核对的变化入口；完整知识主交付是[五模块＋精读](research/frontier/README.md)，而非本页更新数量。** 按当前任务决定查哪里，已有效的默认不随型号发布变更。

| 现在要决定什么 | 看哪一个证据；可以做什么 |
|---|---|
| 复杂任务要不要换模型，或让它连续跑更久？ | **一手 · 12-11**：[OpenAI 发布](https://openai.com/index/introducing-gpt-6-3-astra/)与[模型指南](https://learn.chatgpt.com/docs/models)。6.3 Astra、Persistent Mode、Fast 是不同选择；6.3 当前不支持 Ultrafast，见[实际速度/计费](02-models-and-cost.md#3-订阅额度与成本控制)。先在实际客户端查模型与模式；难点是跨步骤推理时才比较型号，难点是运行中断则先核保存的产物与可恢复步骤。发布不证明工具已在你的账号出现，也不证明旧任务值得迁移。[单次启动与型号选择](decisions/model-roles.md) |
| Claude Code 更新后，复跑为何结果不同？ | **一手 · 12-21**：[2.1.354 变更说明](https://code.claude.com/docs/en/changelog)。部分原先保存的 5.5 选择迁移到对应 5.6，新选择的 effort 可能回到 medium；显式固定的模型 ID 与企业配置要单独核。复跑时记实际型号和 effort，不把变化归因于提示词。[Claude Code 入口](01-agents/claude-code.md) |
| Agent 能修真实 bug，但要不要为它安装整套流程？ | 见[同题流程对照](research/frontier/models-and-evals.md#process-package-comparison)。先定位实际漏项：是没重放旧缺陷，还是没有人检查产物？两者用不同检查。[扩展取舍](decisions/skills-and-plugins.md) |
| 界面项目所有测试都绿，能交付吗？ | 用独立场景在本轮实际交付物上走完关键用户操作，核读回状态。[自测与真实交付的反例](research/frontier/runtime-verification.md#actual-output-rechecks) · [验收模板](../templates/codex/.agents/skills/verify-completion/SKILL.md) |
| 工具已经写入，随后轮询断线，该不该重发？ | **一手 · 12-23**：[Codex 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0)、[重试实现与测试](https://github.com/openai/codex/pull/68372)。在双方支持任务协议且已有任务 ID 时，继续查该任务；未取得 ID 或副作用不明时，到目标系统读回状态。轮询恢复不是回滚，也不是重新执行写操作的许可。 |

**只想找新方法：** [任务与上下文](research/frontier/task-and-context.md) · [实际验收](research/frontier/runtime-verification.md) · [模型与评测](research/frontier/models-and-evals.md) · [持续协调](research/frontier/coordination.md) · [真实维护](research/frontier/maintenance.md)。[近期精读](research/frontier/README.md#额外精读特别值得全文深入读的文章)包含原文与固定证据；[16 篇首批历史索引](research/2026-12-25-frontier-practice.md)留查。

## 流程包还是原生

在[模型与评测模块](research/frontier/models-and-evals.md#process-package-comparison)查 RELAI、MergeReady-Bench 正反对照与完整数据；原生和流程包按真实任务的遗漏、返工和成本选择，不重复维护两份结论。

<a id="值得一试近4周的新项目与做法"></a>
<a id="新冒头新项目与有新意的用法"></a>
<a id="代表机制按任务采用不按热度装齐"></a>

<a id="1-时间线2026-年发生了什么"></a>

<a id="4-争议与反思"></a>

<a id="28-harness-engineering之争工程能不能替代读代码"></a>

<a id="22-价格战同档模型价格一个季度内降了-4050"></a>

<a id="23-harness-的隐性成本被量化了"></a>

## 以前的证据去哪里

- <a id="agent-reach-public-trial"></a>**本仓实测 · 搜索工具**：[Agent-Reach 隔离试用](research/2026-10-29-agent-reach-trial.md)得到 5 条公开 GitHub 搜索结果，没有增加能改变选择的原文；12-31 固定新版 1.6.3 的 102 项模拟回归通过，确认目标 404 等错误状态边界；真实中文平台仍未测，不改检索默认。
- <a id="test-protection-contract-change"></a>**社区 · 测试保护反例**：[作者固定任务](https://github.com/second-time-is-a-bug-book/book-companion/blob/b0a04d5b584b7d1c6afc8b9c365c19073929b570/experiment/tasks/BATCH-2.md)中 T4 要改旧契约；有规则的 30 跑中，23 次仍留旧单测失败。不能据此取消所有测试保护；规格确需改变时明确哪条断言应由谁接收。
- **本仓实测（限定任务）**：[既有工具试用与反例](research/2026-10-22-frontier-trials.md)。要查某个插件在什么输入下有用、在哪一步失效，从试用记录找，不把清单当安装建议。
- **本仓流程对照**：[早期短任务](../experiments/strong-short-task-20261117/README.md)与[长回合设计](../experiments/long-horizon-feedback-pair/README.md)。有部分运行记录不等于两个完整任务都已验收；方案也不是结果。
- [旧雷达：逐条来源、试用与机制（固定版）](https://github.com/dbvv1/a1dbv/blob/82f89d80045c9a8e4d368499dd870e8d499641ad/docs/13-frontier-radar.md#L18-L194) · [历史时间线、争议与原始引文（固定版）](https://github.com/dbvv1/a1dbv/blob/82f89d80045c9a8e4d368499dd870e8d499641ad/docs/13-frontier-radar.md#L195-L395)。旧结论按当时型号和版本读，不当当前工作队列或“本周 Top 5”。
