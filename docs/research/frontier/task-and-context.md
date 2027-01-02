# 任务、提示与上下文

**任务说得清，且有办法看出做错了什么，就给一个执行者目标、真实入口和验收，让它继续做。** 卡住时先问：缺的是能查的事实、能判错的反馈，还是只有人能决定的取舍？这三种情况需要的不是同一份更长的提示。

| 卡在哪里 | 先改哪一件事 |
|---|---|
| 已知问题能复现 | 用[三段简报](#1-简短不等于省掉目标和不变量)直接交付。界面任务也按缺陷选反馈：外观对不上看实际画面；事件顺序错看真实操作的事件记录。 |
| 样本通过，目标环境却失败 | 给[实际执行身份、入口和规模](#deployment-context-guidance)，在会改变结果的条件下触发一次。不必为所有任务加环境清单。 |
| Agent 在猜 API、来回搜同名函数或漏改调用者 | 给[已安装版本的资料](#effective-skill-release)，或用[定义、引用和实际依赖](#symbol-navigation-fit)定位消费者。先补缺的事实，不先换模型。 |
| 看过资料仍有两种合理的用户行为 | 让有决定权的人选[会改变验收的取舍](#sdd-resolve-intent)；需要亲自操作才能选，就给[可抛弃原型](#5-原型先解决哪项产品决定而不是立即扩大实现范围)。仅实现手段未知，则让 Agent [隔离试做](#running-design-vs-direct)，别把技术探索变成产品审批。 |
| 规则失效或反复返工 | 查[本次宿主到底读到什么](#2-三类上下文分工原则配方机器约束)；确有重复损失才补项目指令、按需知识或可执行检查。 |
| 任务很长，考虑换人或并行 | 接着做仍有有效反馈就不为时长而拆。中断时交[真实产物、决定和未验项](#result-state-identity)；有[能独立接收的工作](coordination.md#swarm-retained-work)才分派，在合并态验收。 |

## 1. 简短不等于省掉目标和不变量

**短简报和详细说明谁好，要先看验收能否区分结果。** 本仓 Sortable 拖拽对照，两臂都是 GPT-6.1 Sol xhigh，首交源码修复一致。重放原版、短提示、现行提示的三份捕获时，每份三轮拖拽开始的 DOM 都有四项（含临时拖影），只有原版把第四项也传给了事件消费者。**看见拖影并不是缺陷，把它算进业务数组才是。** 两臂都靠事件记录判错，不能用这个例子证明看截图有益，也不能由一个打平的修复题推断短提示普遍更优。[本仓单题与投入边界](../../../experiments/strong-short-task-20261117/README.md#sortable-单题接收11-24)（local-measured：2027-01-01 复核固定首交差异与捕获，未重跑模型或浏览器）。

**可直接给模型的简报（未试）**：

```text
目标：[目标使用者能完成的事情]。
事实：[已有正确入口；必须保留的行为；参考示例仅用于说明，不是额外需求]。
交付：[可运行结果和完成标准]。在授权内自己选择实现。
若发现会改变产品承诺而现有资料无法决定的假设，单独列出该决定；
其余继续做。提交真实运行证据及仍未验项。
```

相反，[Claire](readings/claire-vo-persistent.md) 的实现把说明性示例做成了额外产品；[Berkeley](readings/berkeley-independent-verification.md) 的后继会话把前面未经确认的假设当成定论。此时补的不是更多执行步骤，而是回到原始需求：哪些是承诺，哪些只是示例，哪个仍[需要决定](#scope-necessity-vs-correctness)？[Afterlight 的目标式开发](https://developers.openai.com/blog/building-afterlight-with-astra)可作可视交付的参照。以上为一手案例；这套选路未在本仓做跨任务对照，不改变[现行答案](README.md#证据怎么读)。

<a id="useful-guidance"></a>

### 短简报省掉替模型决策，不省掉能定位问题的真线索

Senior SWE-bench 在 30 道本来不指定实现的真实改动题、五款模型中追加诊断/设计指导，正确性平均增加 24.6 个百分点（95% 区间 13.4–36.2）。与本仓原来的简短任务候选不矛盾：不必替强模型预写流程，但已核实的症状、兼容要求、实际运行入口与重要决定仍值得交给它。模型在错误子系统徘徊时，先增加这类信息再考虑加 effort；设计被错误钉死时反过来移除非必要约束。该研究未测当前 GPT-6.3 Astra/Opus 5.6，不把数字当当前模型效果。

**一手依据：** [Senior SWE-bench §5 与附录 E.1](https://arxiv.org/html/2612.35119v1)（2026-12-25 核；[原文精读](readings/senior-swe-bench.md)）。本段是待试任务选择，不改变默认简报。

<a id="deployment-context-guidance"></a>

**样本可以跑通、交付环境可能不同的任务，短简报还要交代真正的调用条件。** 例如夜间任务的执行身份、启动方式、预期规模或对端服务的契约；未知但能查的给目标入口，不猜具体配置。TwinEnv-Bench 的同题研究中，两句提醒已取得完整清单多数的静默场景收益，开销却小得多。这不是所有代码都先扫操作系统的理由：已经复现明确故障就直接诊断，疑似小样本掩盖实际条件时才补对应探查。真正的结束证据是[目标条件下的实际行为](runtime-verification.md#target-environment-trigger)，不仅是读到了环境值。模型/流程对照与限制见[评测](models-and-evals.md#deployment-prompt-ablation)。（一手外部受控研究，[精读](readings/twinenv-environment-adaptation.md)，2026-12-28 核；本仓未试。）

<a id="symbol-navigation-fit"></a>

**代码理解先选能替代重复工作的入口，而不是先安装工具。** 小改用原搜索/读文件即可；同名函数过多或来回找函数结束行时，原生 LSP/IDE 可直接定位定义、绑定引用和完整函数，保留文本搜索处理配置、动态行为与索引范围外资料。若接口跨包/跨仓，沿实际 manifest、lockfile、重导出及已知并行实现查生产方和调用方；一处改好不代表全范围交付。

SWElsp 四臂研究发现增加导航工具本身反而降低两模型通过率；把符号地址接入已有 grep，再在真实失败后提供关联函数，才同时改善本批质量与每成功成本。Foundational 的跨仓插件对照则发现 TS/JS 有收益、Python 无整体增益，个别题变差。两者是不同诉求：[实际对照及完整成本](models-and-evals.md#navigation-substitution-evals)、[跨仓消费者与语义编辑验收](maintenance.md#semantic-edit-consumer)。已有导航满足需求就不装；缺能力且反复有真实损失，再在一个任务范围验证已知定义/调用者及实际索引语言、依赖/范围；启动失败或文本 fallback 不等于语义空集。来源：[联合精读](readings/symbol-navigation-and-cross-repo-scope.md)（2026-12-28，一手研究及厂商报告，未试新工具）。

<a id="sdd-resolve-intent"></a>

### 先补会改变行为的决定，再判断是否需要 SDD

一项同题对照的精简需求组（8次、4种方法）在10项行为探针仅3项一致，同一个计费场景产生3种结果。所有组都会记录假设且无人确认规格；规格工具能暴露模型解释，却无法凭空决定业务规则。选择简单可审的 brief 或既有规格时，先问哪个未确定问题会改变实际验收；能从真实契约确定的先补真信息，需人的重大决定就别用文档自动定案。不要默认为每次小改生成完整流程。

**一手依据（2026-12-26 核）：** [32次 SDD 同题数据](readings/sdd-cost-and-spec-decay.md)（[原文](https://www.alekseialeinikov.com/en/blog/topics/programming/spec-kit-vs-openspec-vs-bmad)）；[成本对照与完整耗时](models-and-evals.md#sdd-unattended-cost)。本仓原[规划与测试路线](../../decisions/planning-and-tests.md)不变。

<a id="input-intent-by-mode"></a>

**不要让按键速度替用户决定命令。** Al Williams 用 Codex 给终端编辑器 Kilo 加 Emacs 快捷键：在支持 ESC 前缀的终端，按住 Alt 再按字母，与分两次按 Esc、字母，送来的字节可以完全一样。初版给第二个字节等 100 毫秒，自动输入能用，手动输入却得拼手速。单纯延长超时也不对：另存为时，用户按一次 Esc 是要退出。维护者补的不是解析器写法，而是**哪种操作状态下谁优先**：Emacs 模式的正文中 Esc 等下一键，连按两次才表示单独的 Esc；提示框中单按仍可生效。搜索又有自己的约定：Emacs 模式下 Esc 留在匹配处，Ctrl-G 才回原位。遇到相同输入有两种都合理的含义，给 Agent 一对能区分结果的操作，不必替它写完整设计。一手：[维护者复盘](https://hackaday.com/2026/09/03/from-a-ten-line-script-to-a-real-utility-with-codex/)、[公开会话中的原始问题与决定](https://github.com/wd5gnr/kilo-emacs-editor/blob/21cd72ad499be73ee72ad3f4ff722ea25239f4dc/session/kilo1.md#indefinite-escape-prefix-handling)。

**本地实测（2027-01-02）：** 在[该版本](https://github.com/wd5gnr/kilo-emacs-editor/blob/21cd72ad499be73ee72ad3f4ff722ea25239f4dc/tests/test_cli.py#L144-L172)编译后，用伪终端输入并检查落盘文件。正文里 Esc、u 连发或间隔 400 毫秒，都把首词变为大写。搜索第二行后退出、输入 Q：Emacs 模式用 Esc，Q 落在第二行；用 Ctrl-G，Q 落回第一行；原生模式用 Esc，也落回第一行。只核了交付行为，没有实机串口、SSH 延迟或模型方法对照。

**同样是大批迁移，先看信息缺在哪里。** Asana 移除 Enzyme 时已有目标测试范例和可执行检查，五句任务足以让 Codex 分目录推进；管理台迁移则连评审者也难判断不同客户应该看到什么，团队先把例外变成可核的共同规则，再分批实现。规格里的步骤更多，不能纠正错误假设：一次数据迁移正按计划推进，两个任务却可能创建重复字段。需要独立判断的是这个可导致返工的决定，而不是每个步骤。来源：[Asana 三篇一手复盘与实际代码图](readings/asana-migration-reviewability.md)（2026-12-31 核；不同任务，非效果对照）。

<a id="running-design-vs-direct"></a>

### 设计只有运行才知道时，先做可接收的隔离试验

Rounda 半年实践区分明确小改的直接实现、已有产品决定的规格分工、需运行才能判断的设计或行为保持型重构的试做→补丁。后一种借约7,700项既有回归确认行为；一次 DB 并发连接22任务一会话完成，返工一轮。不要把可运行试验与只用于产品决定、随后丢弃实现的原型混同；吸收补丁的前提是与真实生产约束和最终验收一致。原生路线能完成时不额外装流程包。来源：[Rounda 11-29](readings/rounda-route-before-process.md)（作者一手，2026-12-26 核，非同题对照；待试选择）。

<a id="scope-necessity-vs-correctness"></a>

### 契约审查通过，不代表本次需求值得扩大修改

Henry 工程师的小 Issue 经 Claude 计划、Codex 审核并自动完成，却触及核心结构：计划能保持既有契约，不等于有必要投入这么大的修改。已明确的低风险修复仍直接走；若探查表明需改变共享行为、超出委托范围或有难撤回的取舍，则在重实现之前说明最小可行方案与代价，取得真实决定。领域规则的来源/生效时间也要与当前代码事实分开，例如 0 在一个业务条件中可代表缺省，另一个条件中却是有效值。借用已有 Issue/ADR 记录重审条件，不把个案一律升为通用规则。若只是让模型在开放功能中自主挑实现，明确哪些默认行为仍是承诺即可，不必把实现路径也定死；[旧调用与新公共入口分别验](maintenance.md#nondefective-behavior-delta)。来源：[Henry 12-17](readings/henry-scope-and-evidence.md)（一手，2026-12-27 核，未测效率，不要求计划逐条审批）。

<a id="docs-reader-trigger"></a>

**文档任务可以交付“不改”，但不能用“没搜到”作为理由。** 先说清哪个读者从哪个入口来、哪个操作或决定已经变了。已有入口能完成原目标，内部重构不必硬写一页；用户报告的恰是缺少操作步骤时，没有现成段落不是拒改证据。Pants 的真实需求是让 CI 按所有分片的总体覆盖率过线，不是解释一个参数。[DoGBench 精读](readings/dogbench-docs-reader-path.md)（一手，2026-12-31 核；作者并未对照验证加预研报告的收益）。

<a id="5-原型先解决哪项产品决定而不是立即扩大实现范围"></a>

### 原型先解决哪项产品决定，而不是立即扩大实现范围

JAPAN AI 的真实经验有三层：Figma MCP 改善设计上下文读取，但实际组件映射仍需工程师明确；独立可点击 HTML 可以早期比较不同范围；产品已存在且持续变化时，过时的另制原型反而失真，需要基于当前 UI 比较改动。其 Marketplace 在同一原型切换卡片/行、角色和状态，评审决定首期保留发现和安装、暂缓卸载；后续实现仍出现卡片行为与文案差异。入口页的引导式和双栏方案则未确定最终方向或效果。

**可采用的区别（未试）：** 新功能需求不清，先生成能切换关键产品选择的轻量原型，不把尚未决定的变体联动实现进生产；记录选定方向、暂缓项和行为验收。已有功能只改体验，基于获准的当前测试页面和真实组件对比，不重搭过期 UI。原型、批准的需求和生产实现三者分开，实施后重放原型选定的真实动作。浏览器连接带有实际访问权限，页面级视觉编辑不是安全隔离，优先用测试账号和环境。

<a id="prototype-review-cost"></a>

**原型大量涌入评审时，先分清是缺组件，还是缺产品决定。** Rimo 的 Agent 已能照表给按钮配色，遇到表里没有的徽标却又写死颜色。团队改为直接导入生产组件，再查裸色值；作者统计每个原型文件的硬编码颜色，改动前月均 21 处，6 月起为零。这只能说明所查写法消失，不能说明徽标语义选对或界面好用。更难的一关是：14 人向原型库提了 244 个 PR 后，设计师反而花更多精力追问「谁需要它、为什么」。**如果评审者看不出要决定什么，别再让 Agent 生几版图**：让提案人用一句话说明谁在哪一步遇到什么问题，再用同一场景并排操作现状和候选；若只是已有组件被重画，才去补组件入口和检查。来源：[Rimo 设计师复盘](https://zenn.dev/rimo/articles/c25919207b1cde)、[早期演讲第 16–22 页](https://speakerdeck.com/nishame/shao-ren-shu-timute-shi-wareruhurotakutonitatorizhao-kutameno-tesainhanesu)（一手，2027-01-01 核）。244 是原型 PR，不是生产交付；查色、换组件和模型演进未隔离，原型评审不阻断合并。

**可点击，不等于评审者找得到改了哪里。** Sansan 的 Bill One 设计师用 Claude Code 和现有产品组件制作原型。产品经理、工程师和设计师可以一起走报销等流程、讨论空状态和错误状态；代价是，原来在 Figma 一眼能看到的变更，现在必须沿正确路径点进去才能找到。团队在同一预览补上路径图、设计决定和受影响界面的注释。给 Agent 的交付要求可以更小（待试）：除了能从头操作的入口，给评审者一个能定位**这次决定**的入口或操作路径，指出要比较哪项变化；别为单页改字另造文档系统。跨页业务还应区分[画面像不像与数据有没有传过去](runtime-verification.md#cross-screen-prototype-state)。来源：[Bill One 设计师 12-20 复盘及文末四视图示例](https://buildersbox.corp-sansan.com/entry/2026/12/20/110000)（一手，2027-01-01 核；未做同题对照）。

CodeRabbit 的设计师也以 Codex 建实时预览并迭代，最终 GIF 要适配 GitHub Markdown 的真实展示限制；动画方向反转时部分 ASCII 字符不能简单镜像。若任务目标是交互或视觉产品，最终宿主约束和用户眼中的结果应进入简报，而非只给一张美图。

Loom 原生 Mac 团队进一步区分了**设计参照与决策工具**：已有可运行界面时，设计师不先重画全部 Figma，而把实际宿主组件、其他 App 截图或精确几何参考给 Cursor，在真实应用里调整；需要精确控制相机吸附的形状与位置时仍在 Figma 手工确定。需要比较视觉参数时可用[真实可调入口](runtime-verification.md#live-parameter-feedback)交懂产品的人挑值。它的六周目标是交可评估投资的原型，不是生产替换。来源：[Loom 12-28 精读及原访谈](readings/loom-live-design-feedback.md#prototype-investment)（一手，2026-12-30 核，未做同题成本对照）。

**一手依据（2026-12-25 核）：** [JAPAN AI 12/05 工程复盘](https://engineering.japan-ai.co.jp/en/blog/advent-20261205-ai-coding-design-bottleneck)（S，[完整精读](readings/japan-ai-prototype-decisions.md)）；[CodeRabbit 12/14 客户案例](https://openai.com/business/customer-stories/coderabbit-design-production-codex/)（A+，厂商刊载自报）。相关：[规划与产品决定](../../decisions/planning-and-tests.md)、[实际 UI 验证](runtime-verification.md)。

#### 原型移交的是被观察到的行为，而不是已经写好的实现

Marsh 在真实 Broker WorkBench 项目中，用与产品物理分离的仓库做可抛弃原型。专职 Agent 从原型 PR 的 diff、讨论和实际 Playwright 画面抽取行为需求，先去重，再交工程师与产品负责人确认；原型代码不进入生产。与前面的 UI 决策例互补的是，它显式去掉偶然的技术实现，只保留已经演示并批准的产品行为及原需求指针。无需新造流水线；一次原型结束时将关键截图/动作、批准行为、遗漏的集成条件分别交付，就能为后续生产工程留下更直接的验收来源。

**一手来源（2026-12-26 核）：** [Marsh 12-09 工业经验报告 §4.2](https://arxiv.org/html/2612.15607v1)。真实单项目非受控对照，摘要与正文的成本叙述口径有不一致，不借其标题数字作效率证明。

## 2. 三类上下文分工：原则、配方、机器约束

项目根指令最值得保存的是代码里找不出的事实：为何不能改存档键、哪些兼容行为必须保留、产品接受标准。**不用给 Agent 重述代码已能推导的普通架构和所有工具的使用方法。** 缺领域知识时使用窄 Skill；规则能依赖输入/输出机械判断时放到已有 lint、测试、Hook、权限或运行环境。检测器绿灯不能代替授权边界；反过来，auto mode 也不能代替沙箱。Boris 的个人工作方式将产品、设计、安全原则和真实工具交给模型，Lydia 则把原来提示里的强制要求移到运行环境和项目检查。

判断一条规则是否冗余，先收窄适用条件：Lydia 举出认证辅助函数被强模型用进无关模块的例子，保留真实使用范围与理由，而不是加重语气。机械强制和简短理由可以并存，前者约束执行，后者提示何时选择它。给明确小改不应加载无关流程，给真正的产品判断应能定位并用上原原则；两者都过只证明范围/内容可用，还须与原生对照才知道复杂 Skill 的净贡献。较弱模型或不熟悉的复杂任务可能确需更多定位和执行知识，不能直接沿用强模型删减结果。

**一手依据：** [OpenAI Skills 迁移指南](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)（本批 A+，只借具体机制），[Lydia 的新版实践](https://claude.dev/blog/rethinking-claude-code-best-practices/)（2026-12-30 重核，[精读](readings/lydia-claude-code-practices.md)），[Boris 十二项经验](https://x.com/bcherny/status/2135821781680509089)（[精读](readings/boris-workflow.md)）（[可读转录](https://www.nitter.cf/bcherny/status/2135821781680509089)）。采用入口：[Skill/插件取舍](../../decisions/skills-and-plugins.md)、[指令文件](../../decisions/instruction-files.md)。

GPT-Ada 的 jillclimb 案例也给出一个具体界限：其现行公开 [AGENTS.md](https://github.com/openai/jillclimb/blob/main/AGENTS.md) 将长期约束、局部外部规范、可执行不变量及操作 Skill 分离，增加自由格式文档需批准。解释器库的 Rust 约束与宿主工具、测试不同，按真实组件范围执行；不能从少量人类消息推断没有工程约束，亦不能证明现行规则均已存在于早期构建。依据：[官方及公开产物精读](readings/ada-jillclimb-long-horizon.md)（团队一手，2026-12-26 核）。

**架构规则不必一开始全部变成门禁。** ArchUnitTS 四臂同题研究的[真实 Hono 指令](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/projects/hono/overlays/prose/AGENTS.md) 用10条准确规则写明方向、目录、例外和共享代码应去哪里；两种宿主均每轮自动加载。短而准确的 prose 已在被测规则上获得与测试相同的零新增违例观察（[四臂实际结果](models-and-evals.md#architecture-rule-factorial)），不能据此证明长/过时指令也可靠。对已有良好结构的小项目先写真正会改变实现选择的稳定约定；确有反复跨边界缺陷或需所有作者一致执行的关键结构契约，再把明确可机械检查的部分放入现有快测试，错误提示具体违规位置及理由；不是给全部架构品味写断言。[实际边界与判据变更](maintenance.md#architecture-rule-boundary)。来源：[ArchUnitTS 原创精读](readings/archunit-prose-vs-executable.md)（社区维护者一手研究及固定源码，2026-12-28 核，未试用）。

<a id="facts-vs-procedure"></a>

**把重复操作说明交还给已有工具，不把决定或必要事实交掉。** Facts vs. Skills 的 PR/Git 模拟对照中，旧版状态查询遗漏正式 review，只提供普通 comments；早评论与晚 review 要求相反，机械项63/63仍只有5/9完整通过。修订查询后新种子7/9，另两次仍是代码语义错。对反复读取动态状态的任务，优先用现有命令直接取得会改变决定的完整事实（如 PR 两类意见及其时效/版本），区分确无结果与未查成功；确有重复缺口才做窄入口。短文字留真实目标、项目例外与取舍，确定契约复用可靠的现有检查，实际变更仍按当前状态和权限判定；工具检查错了应修检查器，不能解除有效约束。**检查遵循不等于代码正确。** 只有实际验收和[原生基线资源对照](models-and-evals.md#facts-tool-package-cost)能决定是否删除重复 Skill，不必把整套流程迁移成 CLI。来源：[12-27 社区四臂报告、固定源码及公开汇总复算](readings/facts-tools-vs-procedural-skills.md)（一手，2026-12-29 核；离线合成任务，未试用）。

新建或迁移到大量同型模块时，先把一个代表模块做到真实可用再扩量。Grok Android 团队先构建单模块、人审并提炼可执行约束，丢弃试作再生成，熟悉边界后才扩大并发。Sora 旧团队先由人建代表功能和目标平台骨架。已有良好范例无需重写；让新实现和现有检查一起检验示例是否足够，不因一次成功就固化全部审查文字或声称能泛化。来源：[两个工程个案](readings/grok-android-parity-gap.md)（2026-12-29核，一手，非规则对照；与上文四臂研究互补）。

<a id="effective-skill-release"></a>

### 规则是实际运行所加载的版本，不只是哪份源文件被改过

**给现成事实比安装更直接；已经安装的能力则按第一个真实失效处修。** 下表是故障选路，不是每个任务都要依次检查的门禁。只纠正本次缺口，并回到真实验收。

| 实际观察 | 下一步只补什么 |
|---|---|
| 当前根本没这项能力/事实 | 若已有文档、项目命令或原生工具能完成，直接使用；反复有真实缺口才考虑[窄能力](../../decisions/skills-and-plugins.md) |
| 已分发，但宿主没发现/读错版本 | 查目标客户端、作用域及实际安装物；核真实 bundle、包版本和可见来源，只修对应绑定/加载 |
| 已看见名称或链接，但没拿到必要正文／调用结果 | 直接给有效主题或符号入口，查实际返回、工具错误与必要内容；MCP 已连上、命令退出0不等于所需信息到达 |
| 已拿到正确的规则/工具却做错 | 用实际场景查[宿主执行](runtime-verification.md#harness-actual-input)及[适用时做没做](#process-witness)；该触发而未触发先纠正入口或触发条件；行为错修实现，若验收判据有误则独立纠正，不叠加同义指导 |
| 实际结果正确，但想降低成本或稳定质量 | 进入[同题净收益对照](models-and-evals.md#process-package-comparison)，以原生/现行配置为基线，保留未生效、替代路径及真实交付成本；不把已安装或一次完成当新增贡献 |

例如客户端有资料入口却反复用错 API，若实际拿错版本，先修版本；已正确读入却遗漏确定的操作，是另一类缺口，都不靠加更多通用提示。权限与安全仍由真实宿主约束。

Grab Scarlet 按需加载不可变 Skill bundle，明确运行版本；原 Slack 答复评级不能反映实际 MR 接收，改用来源、加载能力、动作、耗时与结果等元数据，默认不保存会话内容。已有精简记录足够时不要另建全量历史系统。核这几个实际信号才能分清知识错、未生效与有效但无收益。类似独立问题出现在 GMO 的同机 Codex/Claude 工作流：源文已经更新、新会话仍读到旧安装副本，作者随后增加生成物与安装物的比对及实际读取版本检查。对需跨会话复用的规则，优先记录真实生效版本或源与安装一致性，改动后从新会话验证一个实际消费者；不用记录每次普通对话的全部上下文。

**一手依据（2026-12-26 核）：** [Grab 11-23](https://engineering.grab.com/how-grab-built-scarlet-blog)（[精读](readings/grab-scarlet-data-validation.md)），[GMO 12-11](https://developers.gmo.jp/technology/88638/)（个人工程报告）。不是本仓插件试验。

OpenSpec 2.5 是当前可核反例：把低频说明下沉到参考文件的同时，恢复同名对象创建失败即停止的规则；精简不能丢掉对象身份和停止条件。归档前可完成的工作与归档后验收也要分开；[OpenSpec 真实 CLI 复验](../../07-workflows.md#openspec让下一位接手当前约定而不只是旧计划)显示把归档后动作写进受跟踪清单会让要求全部勾选后才归档的流程自锁。[实际安装及生成文件核验](../../decisions/skills-and-plugins.md#openspec-pi-discovery)，未测模型效果。

**文档入口问题的具体证据。** Cloudinary 在特定4,762次问答中仅3次打开两个 `llms.txt` 之一；64次见链接后未打开，26次已无后续工具、38次仍有调用，不能一概称忽略。另一个受指示使用索引的研究中，Claude Code 150次触及分段限制仅20次继续取，OpenCode 95次截断55次搜索完整文件。其测试副本因URL长度更易截断；实际版本串线另见评测。对已有依赖的行为，先读该版本包内源码/类型/说明；原产品 [Node SDK 2.12.1](https://github.com/cloudinary/cloudinary_npm/blob/363752d6263857e1dad2a4d868dc824a2dd7c940/docs/README.md) 实际官方 npm 归档包含14份 Markdown 文档，README 与固定源字节一致。跨产品/未知范围才扫总入口；实际 [插件1.6.0的 docs Skill1.2.2](https://github.com/cloudinary-devs/cloudinary-plugin/blob/f040ca838a6032b4fd835f8f9844862048e28ba8/skills/cloudinary-docs/SKILL.md#sub-file-index-overview) 让已知主题直接进入细分索引和具体正文。若已知正文可直接提供，不强制索引、插件或统一长度门槛。Markdown 若减少导航噪声可优先取原始正文；仍核所需片段而不从文件形式推收益。

**一手依据（2026-12-27 核）：** [Cloudinary 12-23 与12-24作者追评](https://dev.to/cloudinary/measure-first-ai-agents-opened-our-llmstxt-in-3-of-4762-test-runs-kbk)（厂商报告，无 no-index arm，版本串线；[完整精读与实际归档核查](readings/cloudinary-documentation-reach.md)）。版本匹配和选择入口是待试，不建议安装或执行外部 Skill 的其他指示；对照的实际输入检查见[评测](models-and-evals.md#effective-eval-input)。

**让 Agent 从当前工具取签名，而不只是在网上找到同名文档。** [Blood 的实际构建与版本反例](readings/blood-cold-start-cost.md)：脱网时 45/45 次在前五次命令内找到内置指南；但另一个开发者按默认分支文档写 HTTP 类型名，会与已安装的发布版不符。不确定是模型不会还是资料错版时，从这次运行实际找到的入口跟到声明，与二进制版本对应；不必先加一大段常驻规则。（一手研究，2027-01-02 核。）

<a id="outdated-artifact-isolation"></a>

### 必须隔离的材料不要靠一条具名的禁止提示保护

BigCodeBench-Hard 148个短 Python 题的研究比较旧测试存在与明确禁止使用两种工作区。警告具名旧测试的条件下，Codex CLI（qwen3-coder-next，非 GPT）访问率8.8→19.9%，实际通过率差无显著变化；Claude Code/Sonnet 4.6 与 Qwen Code/Qwen3-Next 则访问率下降。访问也不证明对实现的因果影响。对确属不应进入执行上下文的旧答案、盲测、私人材料，用真正的授权/环境隔离或仅给必要事实；不要依赖更多自然语言禁令。一般代码旧约定仍需标版本并供合法比较，不因过时就禁止读取。一手：[Ignore Study §III、IV-D](https://arxiv.org/html/2612.34047v1)（12-21，2026-12-26 核；小题人造旧测试，非当前 GPT/Codex普遍结论）。

<a id="skill-location-confound"></a>

### 评估 Skill 要区分它给了什么事实，和它让模型怎么做

12 个真实 SWE-bench Lite issue 的 Claude Code 对照中，Haiku 4.5 有/无任务专用 Skill 的解决率为 88.9%/30.6%，Sonnet 5 为 100%/80.6%；但 12 份中有 10 份直接给出了必需修改，通用 Skill 先导试验没有测出收益。作者还曾因删除步骤节时同时丢掉唯一的定位信息而得出过大的差异，补齐后重跑；单独去掉各内容节的通过率差≤6.9pp，原样本难以辨别。另一个 12 题集合本身已指明包位置，且环境不能按 Skill 执行测试，未观察到整体通过率收益。

因此已有真实定位线索可以直接放进简报。新 Skill 的命令先核宿主可执行，避免缺测试入口时反复寻找不存在的工具。若怀疑价值来自内容而非流程，按[统一对照](models-and-evals.md#process-package-comparison)把已知定位与验收事实等量交给两组；不把任务专用答案的收益归给通用组织方式。

**一手研究（2026-12-26 核）：** [What Makes an Agent Skill Effective? §3.3、3.7、4.1–4.4](https://arxiv.org/html/2612.12725v1)（12-08；24题、两模型、六配置、六跑）。该结果不支持通用流程包或最新强模型的采用默认。

<a id="skill-claim-scope"></a>

**把经验升成共享 Skill 前，先问：新规则比取证时多承诺了什么？** AMD 在两类 GPU 都测过同一种一维数据复制，足以支撑该入口，却不足以断言同一家族的二维、三维调用也会在返回前读完源数据。对照组保留原输入，实验组在调用返回后改写它；设备最终读到哪个值，才能区分“调用返回”和“消费完成”。相邻入口给出相反结果后，团队保留原项目已验的代码，只改共享 Skill 的适用条件。决定下一次是否扩大测量的，是新句子多覆盖的行为，不是机器或测试的数量。[GPUMD 两种架构的探针、修订与边界](readings/amd-moat-evidence-reuse.md#共享-skill-为什么要和项目补丁分开验收)（团队一手，2027-01-01 核）。

<a id="真实失败提炼为按需知识不把每条失误变成新规则"></a>
<a id="trace-to-approved-knowledge"></a>

### 学习真实失败：按需知识的准入与实效

Google BugFixAgent 从执行轨迹、提交失败和人工评审改动提炼候选；聚合同类、丢弃孤例后由工程师批准，按缺陷类别检索。补丁实现与独立 critic 同取已批准知识，团队局部不变量则随代码路径加载。案例自报一条知识使 17 分钟/9 次提交降至不足 5 分钟/1 次；另一个路径绑定案例 20→6.4 分钟、覆盖 8 个而非 4 个相关文件。仅特定个案，非通用收益。

与之互补，Qiita 作者尝试每轮回复后另调用模型催促自动化：相关衍生讨论占当日会话字符约 30%，30 条建议仅 10 条落地后停用。**按需提取只针对重复或高代价问题，复用已有 issue/证据。** 没有实际重用就不建反思运行时；必要安全约束仍保留。

**一手依据（2026-12-26 核）：** [Google Cloud BugFixAgent 12-08](https://cloud.google.com/blog/topics/systems/bugfixagent-uses-gemini-to-automate-patch-remediation-at-scale)（团队案例），[Qiita 12-23](readings/qiita-harness-reality.md)（个人记录）。

<a id="已证教训可以提候选不意味着要永久增加规则"></a>
<a id="rule-admission-vs-effect"></a>

Notary 研究以真实 issue 驱动四阶段 Agent PR，400次进化阶段PR+480次保留集运行。审查器准55/89提案、拒8项引用不存在的证据、没有单独删除；原评审信号仅0.45评论/PR，保留集隐藏验收未测出改善。**知识进入库与规则进入默认流程是两件事。** 被确认的失败先作为按需候选保存；审查通过不代表被执行或有效。按[实际断点](#effective-skill-release)核触发和行为，再按[相似新任务及原能力保留对照](models-and-evals.md#cross-task-harness-retention)决定保留、缩窄或撤回。

**一手依据：** [Notary 11-22](https://arxiv.org/html/2611.29727v1)（2026-12-26 核；[组合精读](readings/self-evolution-regression-evidence.md)，单一 local Qwen、2 Python 项目；未取得数据包，采用待试）。

GO 工程师的实际反例：已有画面比较规则，作者也比较了布局切换动画，却漏掉首次进入时无 fade。已经执行过一次不代表覆盖全部适用状态；在确需这条规则时修窄遗漏的条件（首次展示、页面间切换、状态触发变化），用原有页面实际比较，不再新增泛泛的「仔细核动画」。其个人规则尚未入团队仓，未量化后效。[GO 12-06](https://techblog.goinc.jp/entry/2026/12/06/090000)（一手，2026-12-27 核，非模型规则遵循测量）。

<a id="3-去掉无收益的约束不去掉真实反馈"></a>

### 去掉无收益的约束，不去掉真实反馈

Anthropic 在 44 个客服任务中对照了重复查询、每工具调用 Reviewer、强制委派的附加代价，观察到约 23%、89%、55% 的成本增加，并非软件修复实验。OpenAI 提议对 AGENTS 一条误导规则单独做复跑。两者的合并启示不是全面禁用审查，而是区分两类检查：

- 已有机制刚查完的信息，被提示要求原样再查一遍；候选删除。
- 能暴露新错误的运行、独立输入或真实用户检查；保留。需要独审的高风险变更还须独立检查裁判与需求。

只改发生冗余的那条指令，用[统一流程对照](models-and-evals.md#process-package-comparison)核验总成本与真实遗漏；如果必要行为退化则恢复或缩窄触发。

**一手依据：** [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)（[精读](readings/anthropic-unhobbling-harnesses.md)），[OpenAI 维护文章的单规则对照建议](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)。对照建议并无实跑分数；本仓现行[流程包与原生对照证据](../../13-frontier-radar.md#流程包还是原生)保留正反结果。

<a id="process-witness"></a>

### 想知道一句规则有没有用，先分清保产物还是保执行顺序

如果目的是留下能抓住旧错误的测试，旧版因目标缺陷失败、新版通过，就可验证产物；如果要判断“先复现再改”是否减少返工，才需要知道失败发生在首次改动之前。最终 diff 不能回答第二问。对“出现 X 时做 Y”，分开记**已触发且执行、已触发但遗漏、未触发、证据不足**。最后两项不算成功。遇到删了规则仍执行的情况，先看运行环境是否已强制该行为，再决定提示里是否要保留。

**一手研究（2026-12-30 重核，仍为 v1）：** [AdhereBench，§4.3/5 与附录 G/H](https://arxiv.org/html/2612.12229v1#S5)（[为何两张表不能直接相减](readings/adherebench-process-evidence.md)）。研究未发现补丁通过组有显著更高的规则遵循率。同题删一条规则的局部遵循降4.8–38.2pp；新增轨迹结束动作要求时其余规则遵循降0.7–8.9pp（表5，未报告该行显著性）。因此既不能一律删旧规则，也不能仅核新规则执行率；比较目标模型的真实验收与原能力保留。其宿主、四款非当前强模型及评分口径有限。上面的四类记录是本仓待试方法，不将论文数字推作 Codex/Claude Code 的通用成功率。

Cognition 的实际合并事件重放有个反例：原权限说明下，一个模型十次都将获 review 批准的 PR 入合并队列，另一个十次都没有；更明确地说明 review 批准并非合并授权后，两个模型都先询问。与已获授权的临时验证应自行继续并不冲突。**把工具的同意对象与实际可执行边界说准确**，不以模型习惯代替授权和宿主防护，也不把必要询问当冗余。（[一手原文及重放](https://devin.ai/blog/neon-vs-opus)，2026-12-26 核；[精读](readings/cognition-working-style.md)。）

<a id="4-保存决定的来源不把历史塞进常驻文件"></a>

## 3. 保存决定的来源，不把历史塞进常驻文件

Jamin Kim 同时做多项目，项目 AGENTS 内保留当前入口、命令与批准边界；其中一份一度积累 57 KB 变更历史，后来收回 4 KB，历史回 Git。其决策日志分开记录项目、Agent 对决定的解释和用户原话；后续只按相关决定检索。其一个月 250 条决定等数量不是效率证据，重要的是能区分转述与授权。

**实际用法：** 当前指令只保留有效契约，原决定和出处复用 issue/规格/ADR；仅把代码无法还原的重要决定及否决理由随工作记下，留给[以后接续](#result-state-identity)。权限、隐私与更改范围不随文档传播，敏感原话留在获准私有来源，公开缓存仅留脱敏依据。没有信息丢失就不建 JSONL 系统。

**一手依据：** [Jamin 实践及 57 KB → 4 KB 反例](https://jaminlabs.com/blog/30-days-870-commits-46-repos/)（A+，2026-12-25 核）。相关：[上下文恢复与干净接手](../../decisions/context-management.md)。

<a id="source-and-effective-state"></a>

### 区分谁说的、何时生效，以及现在还能否使用

**普通需求变更在发生时追加并说明替换哪条；已撤回的规则和过期状态则不应继续作为当前依据。** 同样一段文本，用户直接决定、协调者转述、仓库说明和工具输出的作用不同；不能因为被注入模型上下文就取得新的授权。当前依赖、接口或用户决定变了，保留历史原因但先核现行值；规则文件改后确认实际会话重新读到了该作用域。仍重复旧方案时按[干净接手](../../decisions/context-management.md#clean-handoff)，不用给所有交互加管理系统。

Pydantic AI 团队的一手[对照](https://pydantic.dev/docs/ai/core-concepts/message-history/#what-each-rendering-gives-up)中，旧规则下九次回复后改变普通指令，追加 vs 回填开头：Gemini 3.8 Flash 12/12 vs 0/12，GPT-6 Luna 12/12 vs 9/12；GPT-6.2 Sol 在测量中持平。不是编码任务，也不能推所有模型任务。其 v2.85.0 公开回归进一步区分三处状态：实际发给模型的委派消息（由父 Agent 发出而非用户）、项目嵌套指令的读取时效（同一轮已读后变化，要等下一轮实际相关遍历）、历史搜索返回的当前状态（显式 rewrite 后旧值不应因只搜旧 run 又被取回）。降级指令作用时还需从当前投影撤回旧指令，而非仅追加一个会与旧指令冲突的说明。来源：[团队原文及固定源码回归精读](readings/pydantic-source-and-state.md)（一手，2026-12-30 核；静态核读，未运行模型、框架或实际恢复）。该框架的来源标记为尽力而为，不是身份认证、授权或安全边界。

<a id="live-run-correction"></a>

**给运行中的 Agent 改要求：更正送达哪一次调用，和已经启动的工具会不会停，是两件事。** 自建 OpenAI Agents SDK 执行器时，一次运行用一条 `RunInputQueue`：补充细节用 `add_input`，允许当前请求先完成；纠正方向用 `steer`，只有可安全重发的请求才可能被中断。已开始的工具不会因更正而停止。要阻止一次写入，就处理实际执行该动作的工具／作业并核结果，不能只看对话里出现了“不要写”。不需要运行中接收消息的脚本，不必加队列。

- **开跑前已知的硬约束，直接放首条输入。** 如果已有同一任务的待收消息，启动前用 `take_pending_input()` 取出并按序追加为用户消息；只复制 `pending_input` 会让原队列再投一次。
- **答复中还可能收到补充，不从单个“答案完成”事件发布成品。** 消费这次流到结束，区分正常完成与暂停，再读最终结果；已有进行中的工具要另查实际副作用。流式运行若只要求本轮结束后不再继续，可用 `result.cancel(mode="after_turn")`；运行停止时查 `pending_input`，把仍未送达的消息留到续接，不把进程内队列当作已保存的 `RunState`。

一手：[SDK 0.30.0 运行中输入契约](https://github.com/openai/openai-agents-python/blob/46167fb392dda864984e2097f4157a9cef588588/docs/running_agents.md#send-input-to-an-active-run)、[可离线运行的官方示例](https://github.com/openai/openai-agents-python/blob/46167fb392dda864984e2097f4157a9cef588588/examples/agent_patterns/live_input.py)。本仓 2027-01-02 用该 PyPI 版、脚本模型与临时文件验证（local-measured）：启动前只入队时，首请求看不到更正，第二次才收到；取出后放进初始输入只发一次，复制则在第二次请求中出现两份。另在 `run_streamed` 返回后、首次派发前立即更正，两条消息都进入首请求。等写入工具已经进入再更正，文件仍实际写入，下一次请求在工具结果之后才收到更正。官方示例补充地点后结束回调发生两次，只在流结束后输出最后一份答案。另将启动前入队样例限为一轮，最终输出为 done，但队列仍有 correction，保存状态的待输入为空。验证的是 SDK 调度，不是模型遵循率，也不代表 Codex 或 Claude 客户端实现。

<a id="verified-investigation-memory"></a>

### 调查中确认的事实有有效期，修复后也要纠正旧诊断

**只复用本次诊断真正需要的历史。** 关联当前症状、受检对象/版本、真实触发与现行期望、相关历史结果、已有故障或决定；证据要能追溯到原运行和人决定，而不是一份常驻经验摘要。

- **需判断旧诊断还能否用：** GO Economy 保留验证入口、最近核实日期与确认状态，仅人工确认过的旧结论作依据；相关代码变化后标待重验；规格未纠正时查获准的实际数据。同类问题不一定共享症状关键词：其小型原因索引曾以共同结构找出关联，关键词无匹配不能直接判无历史，但也不必遍历全部调查原文。代码锚点会漂移，团队仍未定持续修订还是保留过期标记。来源：[GO 12-11](https://techblog.goinc.jp/entry/2026/12/11/144030)（一手，2026-12-30 重核，半年报告；[精读](readings/go-investigation-memory.md)）；[调查入口的选择](coordination.md#investigation-evidence-routing)。
- **需比较一批失败：** Tabelog 按场景组＋行为观测条件 ID 连接测试设计、当次结果、执行历史和缺陷票；步骤按具体 scenario ID 关联，去参数文本只用于找共用操作，保留实际参数与前提。相似步骤、旧票不是原因本身，数据用于[决定修产品还是判据](runtime-verification.md#failure-attribution)。来源：[Tabelog 11-04](https://tech-blog.tabelog.com/entry/connecting-qa-data-for-ai-driven-test-repair)（一手，2026-12-27 核；[组合精读](readings/tabelog-qa-cause-loop.md)，无公开实际工具源码）。
- **缺关键事实而不止缺检索：** SLAyer 保留假设与查询结果，列实际查过的观测源和缺失决定性信号，形成代理错误明细、容器事件等真实观测缺口；不反复加「再仔细查」。详见[独立预测验证](runtime-verification.md#falsifiable-cause-check)与[SLAyer 精读](readings/databricks-slayer-cause-evidence.md)（一手，2026-12-27 核）。
- **同一批新告警要不要再派人修：** 差异指纹是分组线索，不是根因 ID。Anthropic 迁移中同一个未接入的说明服务因片段位置变化产生多个指纹；接手时传「缺哪条依赖、为何拒绝写死文本、由谁解决」，遇到新指纹先用合成输入核是否同因，再决定合并或另开。若旧服务或配置已变，保留分开的反例。见[原文、错修与内外两次验证](readings/anthropic-api-migration-oracle.md)（团队一手，2026-12-30 核）。

已有 issue、测试 ID、CI 链接足够时直接复用；只在反复缺关联或缺数据才补实际入口，不新建日记、索引或全局规则。确认失效的旧判断在收尾纠正；等待已有修复不抹掉原失败，见[协作接续](coordination.md#pending-fix-identity)。以上为外部证据支持的待试选路。

<a id="architecture-intent-vs-reality"></a>

### 架构约定明确它是现状还是待迁移方向

3346公开项目研究：184条依赖规则中33条人工确认写下时已不满足；26/33的违规代码全部早于第一份Agent上下文文件。路径原始缺失率5.3%也不等于错误率，人工抽样估实际2.2%。**对新任务先查实际源码与既有检查，分清已实现契约、必要兼容和有意迁移方向。** 若目标约束尚有旧债，明确是否只限新增改动、哪些例外有效，避免Agent把规则本身当迁移已做完或未经授权全面翻新。来源：[Architectural Claims §4](https://arxiv.org/html/2611.29916v1)（11-23，2026-12-26 核，一手观察；新违规的Agent组比较样本少、差异未达显著，不归因于AI）。

<a id="result-state-identity"></a>

### 接续时恢复的是有效状态，不只是一堆正确的旧事实

**同一工具能原生接续就先使用有效保存点；跨工具只保留代码难以还原的决定和指向实际工件的任务状态。** 已有 issue、ADR、Git 和测试结果足够就直接引用，不把交接变为长期记忆工程。途中有重要决定或失败结论时就保存，别依赖最后还能发提示。

**原生续接正常，也不保证长期记忆抽取涵盖同一条历史。** Codex 社区 [#61327](https://github.com/openai/codex/issues/61327) 报告 0.165.0 的本地 paginated 历史：两版记忆抽取任务及汇总都成功，却只涵盖当前物理 rollout。核 0.180.0 固定源码及 12-30 main，Stage 1 仍传单个 `rollout_path`，只逆读该文件，8 MiB 为脱敏后入选记录的预算，单记录上限 1 MiB；模型上下文读取则可沿有效 lineage 的冻结字节边界回溯，具备完整替换历史和窗口编号的最近压缩可作为停止边界；遇到不可从后缀重建的压缩则继续完整回放。二者不共用完整历史消费路径，普通 resume 也不必然创建新文件。依赖早期决定时，从原 issue/ADR/获准原记录核实该决定及替代关系，不以生成成功、文件大小、搜索没有结果断定决定不存在；没有必要为此扩充所有常驻提示或拼接已放弃的分支历史。来源：[0.180.0 抽取入口](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/memories/write/src/phase1.rs#L196-L208)、[单文件读取](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/memories/write/src/rollout_input.rs#L31-L84)、[main 模型读取](https://github.com/openai/codex/blob/cfbdbdcc4a6308425c91e70d30fca332f1bdd530/codex-rs/thread-store/src/local/model_context.rs#L202-L235)、[压缩停止条件](https://github.com/openai/codex/blob/cfbdbdcc4a6308425c91e70d30fca332f1bdd530/codex-rs/rollout/src/model_context.rs#L39-L57)（社区个案与一手源码，2026-12-31 核；未运行记忆生成、未读本机历史，不外推到 ChatGPT Work）。

**先确认运行中有没有丢失后面还要用的事实，再决定裁剪。** 分开查事实首次出现、末轮实际请求是否仍含它，以及最后的表格或补丁是否真的交齐。[Asana 的浏览器任务](readings/asana-browser-history-cost.md)中，同为 18 次 Sol 运行，小预算下每次见过全部字段、没有一次到末轮仍全；大预算下每次末轮仍全、总价也算对，但最终只给摘要。前者可试改[历史保留与缓存](models-and-evals.md#mutable-history-cost)，后者要验规定产物，继续扩大上下文解决不了。作者一手，2026-12-31 核。

一份够用的接手记录（待试，示例字段不是额外文件要求）：

- **当前目标**：仍须达到的用户结果和不能改变的契约；有出处就链接。
- **重要决定**：选定的方案与已否决的替代方案、真实原因；尤其是已经回滚、从 diff 无法重建的失败。
- **代码与证据**：实际 checkout/分支/提交及未提交 patch，已通过或仍失败的验收入口、输入与适用版本。
- **剩余动作**：下一项决定性工作/测试，之前的执行者是否仍在写入或等待结果。

例如 AICTX 作者自述，重构中额度先耗尽，已经撤销的总额舍入方案导致部分退款差一分钱，下一位 Agent 仅查看当前代码不知道为何撤销。针对这个问题，当时记下否决理由、保留逐行舍入和待验证的分别退款用例，就不必靠全量聊天来找。作者在固定模拟测试中，保存点可双向发现，只有编辑前事件时仅得待检查路径；修改导入的 rates.py 后旧决定及已通过检查被标为需重审，两个未结束任务则不自动猜选哪一个。不同 worktree 就算匹配静态输入，其他分支的记录也只是线索，不传递已通过结论。来源：[12-28 社区作者原帖](https://www.reddit.com/r/codex/comments/1yv2nso/i_spent_months_building_memory_for_ai_coding/)、[固定协议测试源码](https://github.com/oldskultxo/aictx/blob/7e75053505ff1ebd487112b5cece90e300ad065c/benchmarks/handoffs.py)、[测量及范围](https://github.com/oldskultxo/aictx/blob/7e75053505ff1ebd487112b5cece90e300ad065c/docs/BENCHMARKS.md)、[worktree 文档](https://github.com/oldskultxo/aictx/blob/7e75053505ff1ebd487112b5cece90e300ad065c/docs/WORKTREES.md)（2026-12-28 核；自述与模拟客户端事件，基准中没有完成的真实模型会话，不支持自动捕获未记录意图或预测额度；不推荐安装）。

**接收方先核实际代码与决定性证据再写：** 同一线程 ID、相同 SHA 或最后一段摘要都不能证明正确工作树、依赖和结果仍有效。缺一项旧事实，只从获准原记录找这一项；没有原记录的意图不要补写成事实。接续方式与真实读取见[协调](coordination.md#resume-consumer-contract)，回合和交付见[完成事件](coordination.md#turn-vs-job)，用量另核[计数器归属](models-and-evals.md#resumed-usage-boundary)。

Codex #70398 中14例的安装配置1秒为5/4/5，新试验3秒为9/4/1（完整/部分/空）；新结果后52秒压缩，再7秒首答拿旧5个空当本次结果。建议（待试）在已有测试输出中保留结果ID、受检配置/版本、时间与被替换关系，恢复后找所问配置仍有效的记录，不能仅取最后一行；收尾事项保留当前状态，明确重开仍应接续。若在修这个接续机制，可用“两种配置是否重提旧数字”×“已处理事项是否真正重开”的四组测试：同一历史里旧结果仍可查、重提不改变最新结果、真正重开才恢复待办。先测状态判定本身，再测真实客户端压缩。该例的公开评论仅提供合成测试建议（AI Agent 署名），非实际修复。原始压缩内容未知，非已确定的内部缺陷。

开源 ruagent 提供另一种可以核实的实现：原记录不删除，生成给模型的投影压缩部分历史，按ID召回；可变 goal/todo 独立于历史摘要。固定源码可见[投影](https://github.com/Yaoylx/ruagent/blob/48647cbbc854dd15ba6dedb08f7b03612cb4737a/src/context/project.rs)、[工作状态](https://github.com/Yaoylx/ruagent/blob/48647cbbc854dd15ba6dedb08f7b03612cb4737a/src/context/working_state.rs)及[压缩边界测试](https://github.com/Yaoylx/ruagent/blob/48647cbbc854dd15ba6dedb08f7b03612cb4737a/src/context/compress_tests.rs)拒绝部分覆盖活跃块或拆开调用对。即使不采用该工具，也可优先利用已有 Git/任务记录保存当前状态和必要原文入口。未经实际效果验证的框架设计不等同更少偏题。

**一手依据（2026-12-30 重核该 issue）：** [Codex #70398](https://github.com/openai/codex/issues/70398)（单次失败与评论建议；[组合精读](readings/codex-long-task-state-identity.md)），[ruagent 12-18](https://linux.do/t/topic/3386492)（社区作者自述+固定代码静态核读；未安装，12-18 文称Windows适配待做，后续状态未核）。

同样的 thread ID 与 Git SHA，并不足以确定恢复的是原执行环境。Hive Mind [#4293](https://github.com/link-assistant/hive-mind/issues/4293)/[#4296](https://github.com/link-assistant/hive-mind/pull/4296) 的恢复个案中新容器有正确 checkout，launcher 的 Playwright 检查已就绪，实际 resume 却使用已不存在的旧路径，shell 和 MCP 失败；另 [Codex #41835](https://github.com/openai/codex/issues/41835) 同一线程和 SHA 却从工作树切换到主 checkout。[0.172.0 release](https://github.com/openai/codex/releases/tag/rust-v0.172.0) 记录恢复保存的目录及 workspace roots，除非显式覆盖，[0.177.4](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/exec/src/lib.rs#L1883-L1912) 可核选择条件。**原环境可用时保留实际正确工作树；迁移后从合法检查点定位新工作树，由恢复后的实际工具核路径、分支、HEAD、未提交变化及一项必要操作（而非只查启动器）。** 不把强制换目录设为通用恢复方式；授权与沙箱保持真实边界。社区报告+官方版本源码静态核读2026-12-27，未证明所有当前客户端机制或用户实际问题；跨版本 reader 见[协调](coordination.md#resume-consumer-contract)。
