# OpenAI Performance Factory：把可重复故障调查变成有结果闭环的工作

> S · 2026-12-25 核原文；外部报告，非本仓采用实测。用法为未试候选。[返回前沿探索](../README.md)

[2026-11-19，How OpenAI’s Performance Factory keeps ChatGPT fast](https://openai.com/index/how-openai-performance-factory-keeps-chatgpt-fast/) · 一手生产工程报告。

性能团队先靠人查日志、指标、trace、线上 profiler，再由 Codex 协助搜索跨服务关联；只有高频步骤稳定后才抽出共享 Skill，并用历史真实故障评估可重复调查的质量。最终生产告警创建任务，执行者判断根因、提出修复，人复核并部署；部署事件回来后另有 Agent 接续原任务，核线上指标是否恢复。三个月稍多累计追踪超过 1,700 次调查、定位超过 600 个根因；后两个数字不能混为全部已修复。

**用法：** 对反复发生的 CI 或性能问题，最先明确从哪里看实际信号、谁能执行哪种修复、怎样确认业务恢复。让 Agent 无事件时休眠，在 alert、CI 或审核结果到来时恢复到同一工作状态；没有问题时不人为造工作量。规模较小的项目沿用 issue、CI 与现有告警即可。不要在自己的生产环境未经许可复制厂商自动部署权限。
