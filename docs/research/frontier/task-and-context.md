# 任务、提示与上下文

**本模块回答：怎样提高强模型的独立推进能力，同时不让它把示例、自造假设或废旧流程误当需求。** 以下为外部一手实践凝结，采用候选未作本仓对照；证据统一核于 2026-12-25。

## 1. 简短不等于省掉目标和不变量

开发者可以只交付三类信息：要做成的产品结果、会改变实现的少量事实（真实入口/兼容/重要边界）、可验的交付物。无需预先替强模型选择框架并枚举执行步骤。但工作本身存在需求歧义时，先确认目标而不是强行延长回合。Claire Vo 让模型从用户访谈中挑产品，研究阶段很有用，执行时却把使用示例做成了整项产品；她明确提出在此类情况加一次产品目的确认。Berkeley 也观察到模型假设未经披露，后继会话误以为用户已同意。

**可直接给模型的简报（未试）**：

```text
目标：[目标使用者能完成的事情]。
事实：[已有正确入口；必须保留的行为；参考示例仅用于说明，不是额外需求]。
交付：[可运行结果和完成标准]。在授权内自己选择实现。
若发现会改变产品承诺而现有资料无法决定的假设，单独列出该决定；
其余继续做。提交真实运行证据及仍未验项。
```

对已有明确的小修改不要求四处确认；对于产品标准不确定的目标，先用可撤回样品供人选择。**独立审查要检查需求来源，而不只检查实现是否符合模型转述。** 比较文件中的实际要求、冲突假设与用户原要求；未经确认的假设仍保持假设身份。

**一手依据：** [Claire 的产品偏航与续做](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff) · [Berkeley 的假设传播](https://www.anthropic.com/research/will-claude-discover-dark-matter) · [Afterlight 的目标式开发](https://developers.openai.com/blog/building-afterlight-with-astra)。采用入口：[长任务](../../decisions/long-tasks.md)；完整复盘：[Claire](readings/claire-vo-persistent.md)、[Berkeley](readings/berkeley-independent-verification.md)。

<a id="useful-guidance"></a>

### 短简报省掉替模型决策，不省掉能定位问题的真线索

Senior SWE-bench 在 30 道本来不指定实现的真实改动题、五款模型中追加诊断/设计指导，正确性平均增加 24.6 个百分点（95% 区间 13.4–36.2）。与本仓原来的简短任务候选不矛盾：不必替强模型预写流程，但已核实的症状、兼容要求、实际运行入口与重要决定仍值得交给它。模型在错误子系统徘徊时，先增加这类信息再考虑加 effort；设计被错误钉死时反过来移除非必要约束。该研究未测当前 GPT-6.3 Astra/Opus 5.6，不把数字当当前模型效果。

**一手依据：** [Senior SWE-bench §5 与附录 E.1](https://arxiv.org/html/2612.35119v1)（2026-12-25 核；[原文精读](readings/senior-swe-bench.md)）。本段是待试任务选择，不改变默认简报。

## 2. 三类上下文分工：原则、配方、机器约束

项目根指令最值得保存的是代码里找不出的事实：为何不能改存档键、哪些兼容行为必须保留、产品接受标准。**不用给 Agent 重述代码已能推导的普通架构和所有工具的使用方法。** 缺领域知识时使用窄 Skill；规则能依赖输入/输出机械判断时放到已有 lint、测试、Hook、权限或运行环境。检测器绿灯不能代替授权边界；反过来，auto mode 也不能代替沙箱。Boris 的个人工作方式将产品、设计、安全原则和真实工具交给模型，Lydia 则把原来提示里的强制要求移到运行环境和项目检查。

一个好测试是：给普通明确小改，Agent 是否为此加载了大段产品选型流程？再给确实需要产品判断的场景，能否定位原原则和使用它。如果首个问题失败，优先缩窄触发；如果第二个问题失败，补缺失的事实或资料入口。两个都过，才有理由保留复杂 Skill。

**一手依据：** [OpenAI Skills 迁移指南](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)（本批 A+，只借具体机制），[Lydia 的新版实践](https://claude.dev/blog/rethinking-claude-code-best-practices/)，[Boris 十二项经验](https://x.com/bcherny/status/2135821781680509089)（[可读转录](https://www.nitter.cf/bcherny/status/2135821781680509089)）。采用入口：[Skill/插件取舍](../../decisions/skills-and-plugins.md)、[指令文件](../../decisions/instruction-files.md)。

## 3. 去掉无收益的约束，不去掉真实反馈

Anthropic 在 44 个客服任务中对照了重复查询、每工具调用 Reviewer、强制委派的附加代价，观察到约 23%、89%、55% 的成本增加，并非软件修复实验。OpenAI 提议对 AGENTS 一条误导规则单独做复跑。两者的合并启示不是全面禁用审查，而是区分两类检查：

- 已有机制刚查完的信息，被提示要求原样再查一遍；候选删除。
- 能暴露新错误的运行、独立输入或真实用户检查；保留。需要独审的高风险变更还须独立检查裁判与需求。

**试验问题：** 从历史工作中选一个确实多跑了重复命令或进入过度流程的原任务。两路用同模型、同仓库、同权限、同实际验收，仅改这条指令；比较到接收的总时间/费用和遗漏，而非比较提示长度。如果删规则后丢了必要行为，恢复规则或替换为更精确的触发，不能用便宜证明正确。

**一手依据：** [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)，[OpenAI 维护文章的单规则对照建议](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)。对照建议并无实跑分数；本仓现行[流程包与原生对照证据](../../13-frontier-radar.md#流程包还是原生)保留正反结果。

<a id="process-witness"></a>

### 想知道一句规则有没有用，先分清保产物还是保执行顺序

如果目的是留下能抓住旧错误的测试，旧版因目标缺陷失败、新版通过，就可验证产物；如果要判断“先复现再改”是否减少返工，才需要知道失败发生在首次改动之前。最终 diff 不能回答第二问。对“出现 X 时做 Y”，分开记**已触发且执行、已触发但遗漏、未触发、证据不足**。最后两项不算成功。遇到删了规则仍执行的情况，先看运行环境是否已强制该行为，再决定提示里是否要保留。

**一手研究（2026-12-25 核）：** [AdhereBench，§5 与附录 G/H](https://arxiv.org/html/2612.12229v1#S5)（[为何两张表不能直接相减](readings/adherebench-process-evidence.md)）。研究未发现补丁通过组有显著更高的规则遵循率；其宿主、四款执行模型和评分口径都有限定。上面的四类记录是本仓待试方法，不将论文数字推作 Codex/Claude Code 的通用成功率。

## 4. 保存决定的来源，不把历史塞进常驻文件

Jamin Kim 同时做多项目，项目 AGENTS 内保留当前入口、命令与批准边界；其中一份一度积累 57 KB 变更历史，后来收回 4 KB，历史回 Git。其决策日志分开记录项目、Agent 对决定的解释和用户原话；后续只按相关决定检索。其一个月 250 条决定等数量不是效率证据，重要的是能区分转述与授权。

**实际用法：** 如果现有 issue/规格已保留人决定的原文链接，只在当前指令中保留有效契约，复用已有来源即可；多个会话长期协作而反复争论旧决定时，可以给已有决策记录加「决定／出处」两项。权限、隐私与更改范围不随文档传播，敏感原话只保留在获准私有来源，公开缓存只留脱敏依据。没有信息丢失就不建 JSONL 系统。

**一手依据：** [Jamin 实践及 57 KB → 4 KB 反例](https://jaminlabs.com/blog/30-days-870-commits-46-repos/)（A+，2026-12-25 核）。相关：[上下文恢复与干净接手](../../decisions/context-management.md)。

## 5. 原型先解决哪项产品决定，而不是立即扩大实现范围

JAPAN AI 的真实经验有三层：Figma MCP 改善设计上下文读取，但实际组件映射仍需工程师明确；独立可点击 HTML 可以早期比较不同范围；产品已存在且持续变化时，过时的另制原型反而失真，需要基于当前 UI 比较改动。其 Marketplace 在同一原型切换卡片/行、角色和状态，评审决定首期保留发现和安装、暂缓卸载；后续实现仍出现卡片行为与文案差异。入口页的引导式和双栏方案则未确定最终方向或效果。

**可采用的区别（未试）：** 新功能需求不清，先生成能切换关键产品选择的轻量原型，不把尚未决定的变体联动实现进生产；记录选定方向、暂缓项和行为验收。已有功能只改体验，基于获准的当前测试页面和真实组件对比，不重搭过期 UI。原型、批准的需求和生产实现三者分开，实施后重放原型选定的真实动作。浏览器连接带有实际访问权限，页面级视觉编辑不是安全隔离，优先用测试账号和环境。

CodeRabbit 的设计师也以 Codex 建实时预览并迭代，最终 GIF 要适配 GitHub Markdown 的真实展示限制；动画方向反转时部分 ASCII 字符不能简单镜像。若任务目标是交互或视觉产品，最终宿主约束和用户眼中的结果应进入简报，而非只给一张美图。

**一手依据（2026-12-25 核）：** [JAPAN AI 12/05 工程复盘](https://engineering.japan-ai.co.jp/en/blog/advent-20261205-ai-coding-design-bottleneck)（S，[完整精读](readings/japan-ai-prototype-decisions.md)）；[CodeRabbit 12/14 客户案例](https://openai.com/business/customer-stories/coderabbit-design-production-codex/)（A+，厂商刊载自报）。相关：[规划与产品决定](../../decisions/planning-and-tests.md)、[实际 UI 验证](runtime-verification.md)。
