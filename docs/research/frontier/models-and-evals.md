# 模型、投入与真实评测

**先固定真实交付质量，再谈模型、effort、框架是否值得。** 外部排行榜用于发现候选，只有匹配自身任务的可核结果能改变选择。

| 当前问题 | 怎么选择和验证 | 不够的证据 |
|---|---|---|
| 普通任务在哪个档完成最划算？ | 固定现有真实验收，低档已接收就比总时间/费用；确有额外阻断发现才加 effort 或换强模型。[额外发现](#2-小分差与真实额外发现是两回事) | 小分差、推算排名、单跑昂贵即好 |
| 要比较模型还是工具/流程？ | [同题对照](#1-真题重建与多个正确实现)只改目标因素；多轮另核[有效需求与过程回归](#evolving-requirement-checkpoints)，核实际版本与 fallback，保持权限一致；[未判结果、配对及观测成本分开](#paired-verdict-missing) | 同时换模型、工具和需求后一举归因；未判当成功/失败，条件均值当配对效果 |
| Skill / 增审 / SDD 值得吗？ | [真实漏项+同题](#process-package-comparison)，再核相似新任务和[仍会做的旧任务](#cross-task-harness-retention)；历史缺陷保护先算[净新增真检出](#historical-guardrail-increment)，自查或复审不破坏原目标 | 总 findings、附加文档、流程触发频次或样本内反复优化 |
| 长回合或并行更便宜吗？ | [从开工到接收计量](#cost-counterbalance)，先辨请求/turn/历史累计再归属[恢复前后缓存](#resumed-usage-boundary)和实际付费；失败/重跑/预热/等待计入对应栏，墙钟、累计资源及费用分列 | 单次输出、会话累计字段、删慢轮或订阅额度当美元 |
| 实际产品是否提高？ | [真实运行质量/开发成本分列](#production-score-and-dev-cost)，环境固定时测行为差；真实使用期检验采用、介入、返工；改合并流程时核[真实已验发布量与滞后](coordination.md#merge-vs-release-readiness) | 同期 commit/PR 数、前后任务构成不同、未显著差就宣称等效 |

**证据口径：** 这是外部证据支持的待试选路，不是本仓已验证的默认。来源核读日期见正文；[证据等级与现行答案](README.md#证据怎么读)。 文中本仓离线复算有原数据指针，不等于重新运行模型。

## 1. 真题重建与多个正确实现

Uber 从 1,075 个真实合入 PR（3 套仓库）形成评测。原基线的目标行为失败，修复版通过；也评价 build、lint、回归、范围与代码质量，并允许与合入 diff 不同的正确实现。原答案留在组织者侧，不作为 prompt 或可读帮助材料。

**如何对照自己的做法（未试）：** 取一个代表性的公开 issue 和对应父提交，将需求改成用户实际可观察行为，不给 PR diff；在固定项目、依赖和客户端下对比。为组织者另保存目标测试、旧红新绿及实际用户验收。两组用同一工具权限与预算上限，记录环境失败、放弃、超时，不能把未运行当通过。为了比较方法，固定模型/effort；为了比较模型，只换模型；同理单独比较 effort，不同时重写 AGENTS。

**一手依据：** [Uber SWE Benchmark](https://www.uber.com/us/en/blog/uber-swe-benchmark/)；[完整精读](readings/uber-swe-benchmark.md)。相关：[评测设计](../../22-agent-evaluation.md)、[已有主线对照提案](../../../experiments/long-horizon-feedback-pair/README.md)。

<a id="chain-version-and-scoring"></a>

**比较连续开发，要说清后续任务是“没修好”还是“根本没评分”。** ChainSWE 定稿的 Seq 在前一题失败后仍让后续题继续；现行[公开评分器](https://github.com/C-lister/SWE-Edit/blob/cdf49074401c801606e2203d5b1a96823643e1e9/evaluation/chainswe/evaluate.py#L588-L678)在顺序模式以前序实际补丁验每步，前一步未过时，后面的步骤标 `prior_step_failed`，不是各自都尝试后失败。报告整链是否交付时不能把阻塞算成功；分析模型解题能力时也别把这些未评分步骤当成观察到的解题失败。旧论文的分数不属于这个新判法。

选样也要核计数单位：本仓读取[固定版发布数据](https://huggingface.co/datasets/C-lister/ChainSWE/tree/dcaa484eca5b38caca71420712b1b194c1235d6e/data)，三个长度分组合计 376 条链、1,504 次题目出现；另一个 `unique` 分组是 213 条不同序列、956 次出现，按“仓库＋issue 实例 ID”去重仅 661 题。有的同一题位于三条不同的 Matplotlib 序列，不能把出现次数当独立样本，也不能把 `unique` 另加到三组。对照[定稿表 2](https://aclanthology.org/2026.emnlp-main.371.pdf)为 100 条链、304 次出现；[作者与复测者的讨论](https://huggingface.co/datasets/C-lister/ChainSWE/discussions/2)区分了声明测试、实际被收集的测试与命令退出码。2026-12-31 核原文、发布表与评分代码，未重跑 Docker 或模型。参见[继承代码与旧对话的分开比较](coordination.md#inherited-acceptance)。

**评分中的根因位置也要和被测代码版本绑定。** DistDebug-Bench 用120个真实分布式系统故障定位原因，评分主要核对应文件的行块是否靠近金标，不是执行修复；[固定评分实现](https://github.com/OrderLab/distdebug-bench/blob/c3e929b9ee0082345337358e352ae37fc472df4c/distdebug_bench/evaluate.py#L183-L205) 容许5行范围误差。11-07 修正13项标签/任务：有标签取修复分支行号而非实际题目版本，也有 checkout 已含修复、指定 commit 不属于目标仓。用公开已有轨迹重新评分，各配置覆盖率上升1.4–5.4个百分点，不是新模型变强。自己构造历史故障评测时先从实际 pin 版本读对应位置，并确认该版本确实有故障；只有原执行输入未变、仅标签/评分改动时才可重评旧轨迹；已改 pin 到修前版的任务必须在新输入重跑，不能用旧轨迹证明新任务表现。来源：[v1.1 更正 PR #4](https://github.com/OrderLab/distdebug-bench/pull/4)、[固定 README 版本记录](https://github.com/OrderLab/distdebug-bench/blob/c3e929b9ee0082345337358e352ae37fc472df4c/README.md#L510-L527)（一手，2026-12-30 核，未重评轨迹）。

<a id="historical-guardrail-increment"></a>

**让 Agent 从所有历史 bug 写 guardrail，先算相对现有 checks 的增量，再测未读过的历史。** Sulat 12-28 对 Actual Budget 固定10-31快照，同一短提示各单跑 GPT-6.3 Astra / Opus5.6。Agent 自报84/92与55/347不是同分母；作者公开三版同一60个可逆历史修复，原始差分报警32→36/34（本仓读取 JSONL 复算，旧32均保留），作者人工判定新增真命中4/0。另60个截止后修复，原始报警1/8；一个 Codex 已发现并写测试，Claude 两个是截止时已存在并被放进旧类型告警基线的真缺陷，其余六个旁支。按作者未观察到对先前未认识缺陷的有效新检测；不是未来所有缺陷均不可测。

**待试：** 小批选基线漏过的真实 bug，复原实际触发，要求同一检查在坏/好状态判对，再测良性对照与未读过的修复（由评估者留出）。区分已存在的功能缺陷被发现/已修、历史重放新增真检测、留出真检测、误报和运行欠项；不以报告90%为目标。每臂后60原日志前后至少一项未收集，浏览器/完整构建没有纳入比较，移植有冲突，非等价全 CI。要增加类型/规则门禁时另核[旧债豁免](maintenance.md#ratchet-existing-defects)。[原报告、公开包复算、评分器和真实修复精读](readings/past-bugs-guardrail-increment.md)（一手单次，2026-12-29 核；本仓只离线复算/静态核读，未重跑）。

<a id="paired-environment-shift"></a>

**要比较环境适应能力，而不是新旧业务需求时，固定同一任务与判据，只变化待测运行条件。** TwinEnv-Bench 的93个短 Linux 工程任务来自事故机制重建，31种机制各3题，环境对照有13项一般探查及一项任务探查；86/93起始工作区字节一致。用原实现两侧都失败、只做正常路径的实现基线通过/目标失败、参考解两侧通过的三态六格先核题可解且变化真的影响任务。默认提示九模型×93题×2环境×3次=5,022跑，基线99.0%、目标48.3%、三次全通过33.6%（至少一次63.3%）。自动化运行若需要稳定产物，不以三次中挑一份成功代表稳定可靠；按同题三重复直接统计全过，不能用跨题均值的三次方冒充观测。迁移现有代码时还可冻结业务语义与同一候选，在旧/新支持的环境运行同一验收；这与重新让 Agent 在两边各解题回答不同问题。[研究 §2–4、固定实验与精读](readings/twinenv-environment-adaptation.md)（一手，2026-12-28 核；非多文件产品/Windows/线上通过率）。

<a id="starting-state-robustness"></a>

**评估接手续做要有三种起点，而不是只测从零写代码。** 同一真实需求、目标行为和环境，分别从未实现、实际完全修复、仍藏缺陷的前手产物开始。分开统计完整修复后的正确不改、半成品上的错误停手、真正消除的剩余缺陷及额外破坏；不以少 diff 或干净库成功率替代。FixedBench 的 GPT-5.4 mini 旧系统对照中，明确允许不改使已修任务无实现编辑率 60.5%→88.5%，却使错误补丁上的停手率 77.3%→93.6%；SWE-Residual 的旧 GPT-6-Sol 同题同验收 DeepSWE 从干净库 65.6% 到前手残留 33.5%，隐藏测试原先通过的中位数已达 98.4%。两研究不同时期、状态构造也不同，并非模型横评；[联合精读](readings/inherited-patch-or-no-change.md)（一手原始研究，2026-12-30 核，未本仓重跑模型）。真实交接应向新 Agent 提供原需求及实际仍未验项，而非仅交旧总结；不要只因某条样例没复现就宣告完成。

<a id="evolving-requirement-checkpoints"></a>

**多轮产品迭代的对照：同时检查当前交付与曾经成功的、仍有效的承诺。** 不要用最终绿灯或纠正次数代替过程质量。小红书 Dots Studio 在 RealCodeBench（12-29）让40位贡献者基于工作经验设计、记录400段人机任务，筛成100个可执行场景（79个模拟用户响应、21个固定逐步请求；中位13个计划用户轮次、20项要求）。在每次 Agent 交回后、下一个消息或环境变动之前保存实际工作区、必要服务状态和已披露的需求，再独立查验；未披露的不评分，明确替换/撤回的规则从变动时起停止约束后续，历史结果保留。不同轮次改判必须区分标准被换与同一标准下真实回归。

九种模型均在 Claude Code 中执行，Sol 6.2 和 Gemini 4 Neon 为 high，其余七种 max，单场景各一跑。Sol 6.2 按各判据最后一次适用检查计分，加权 Final 88.81，但仅22/100全项取得最终满分、Lifecycle 83.87；全九种74次最终全过中72次有可复测的旧通过项，35次曾坏后恢复。其中42次成功响应式任务没有模拟用户纠正，21次仍曾回归。一个实时字幕任务在加入逐词时间戳后，双流字幕因数据库死锁丢失，自查三流日志时才修复旧行为。Lifecycle 对最终有分的需求按先前失败轮数折损（如过/失败/过：100→50）；这是返工代理量，不是实测人工时间，也不必照搬评分公式。同一 DeepSeek-V4.1 Flash 五档的单次对照（max 复用主评测），high 13/100全过、max 6/100，79个响应式场景平均输出252.5k→364.1k；max 的加权 Final 从83.52到84.18，不能据均分选长任务档位，亦不推其他模型 high 最优。

**待试：** 对真正跨轮的功能交付，在关键可交回节点跑仍有效的最小旧行为回归及本轮新目标；只有需求确实变更才换旧判据。将未达目标、旧承诺回归、实际返工与恢复后的最终验收分开记录，简单一次性任务无需逐轮做快照。若用模拟用户给评测补反馈，负责收尾的独立验收不能共用它的接受决定：50条抽审轨迹中8/47次结束被判过早接受，且模型复核仅有85.56%中间判定一致（最终93.33%，180条分层抽样，非人类金标）。[论文 §§3–6、附录 B/C/D](https://arxiv.org/pdf/2612.46964v1)（一手，2026-12-31 核全文；[公开代码仓](https://github.com/RealCodeBench/RealCodeBench) 当天 clone 为空，无原始轨迹可独立重评；未重跑模型，非 Codex 原生比较）。关联：[已批准与当前有效状态](task-and-context.md#result-state-identity)、[连续任务的未评分步](#chain-version-and-scoring)。

<a id="docs-delivered-abstention"></a>

**评文档维护，不要只给交上来的补丁打分。** 分开看应改题里实际可用的交付（漏改也算在内）和应停题里正确不动的比例，再看各错例为何发生。DoGBench 留出题中，GPT-5.6 Sol + Codex 对 82 道应改题有 78 道给了补丁，却只有 32 道没漏阻断要求；35 道应停题仅 17 道停手。部分负例只以 90 天未见更新作依据，不能把漏文档一并学成“不用写”。[研究、分母与评分器回归](readings/dogbench-docs-reader-path.md)（一手及本仓离线复核，2026-12-31；无同题重复运行）。

<a id="paired-verdict-missing"></a>

**配对成立，并不代表每个指标都有判定。** DAT 12-25 的 [#479 实际修改](https://github.com/s977043/dynamic-agent-topology/pull/479/files) 修掉一处偏差：未能判定的 run 即使旧必填布尔值是 true/false，也不该生成优劣翻转 ±1 或相同的 0。新 paired 比较中任一侧 verdict 为 inconclusive 时，成功差值为 null，原先成立的结构 PAIRED 仍成立、实际观测到的 token/时间也保留；已证实的 fail 仍为失败。条件均值按该指标实际观测分母计，左右可不同，不能将不含同一批 pair 的两均值相除冒充配对效果；两侧都有值的 pair 才计差值；资源的配对比使用共同观测 pair 的两侧均值之比，而非各 pair 的比值平均（保留实际的零，分母为零标不可计算）。另一冻结 summarizer 仍读取旧布尔值，可能产生不同结果。

**自己的对照怎么记（待试）：** 实际验收 pass/fail、未能判定原因、结构配对数、两侧各自判定数与共同可比较数分别记录；超时/放弃如果按预先约定的任务完成标准是失败，不能事后改成缺测；观测到的资源仍计入并标明范围。别让同一份必填字段决定所有指标的分母。[原修复 1977e77](https://github.com/s977043/dynamic-agent-topology/commit/1977e77) 与 [说明修订 2bd9f63](https://github.com/s977043/dynamic-agent-topology/commit/2bd9f63)（社区项目一手，2026-12-28 核，实际 diff/回归测试静态核读；非本仓模型试验）。其已发表 pilot 的18份固定评价全是 pass，不能据本次修复推翻原结果；[小任务增审代价](#process-package-comparison)见下。

<a id="paired-campaign-and-assisted-work"></a>

**同模型同题仍需区分配对批次、辅助后的局部完成与完整交付。** Octobench 的 GPT-6.3 Astra 四列实为两次独立五轮对照：Octomind/Freehand 各54/65、Pi/Codex 56/65与53/65道单题通过（13题各5跑）。运行窗口及镜像不同，不跨两组算相对成本或宣称谁领先。两组各列的长任务140/140通过也不是连续交付全过：DuckDB第6步、ESLint第7步因上游测试未覆盖目标行为而不评分、直接应用参考源码；两条15步链每轮其后9+8步计辅助，五轮正好85/140。真实长程验收若允许恢复，另报辅助后通过与原链完整交付。

**具体判例：** ESLint第5步旧任务描述的范围偏向 smart 模式，两项 default 模式自动修复断言反复失败。12-23 将需求范围改为整条规则而非单次检查，保留同一参考 SHA 与上游测试。12-27 重跑两客户端五轮，ESLint得分 Octomind 67/70→70/70，Freehand 70/70→70/70，旧报告保留；另有镜像和主机条件变化。这个修订说明何时应重跑受影响任务、不能把旧答案当作看过新要求，不证明单独改措辞的因果效果。短提示仍需表达正确的目标范围，不必把 default 模式的实现步骤写进提示。

**核费用口径：** 同一 Octomind/Freehand 批次全尝试费用÷通过项为$1.36/$1.44；两侧共同通过项总费用均值$40.49/$40.19、按单项相对值几何聚合的成本指数1.11/0.80。不同分母和权重给出不同答案，把两种口径分列；Octomind 总令牌63.90M/轮不含3.07M辅助模型令牌，费用却包含，不能直接把令牌排名当完整成本。代理时间未含准备、验证、裁判，研究也因路由及环境差异未发布配对速度比。依据：[固定 12-27 评分卡](https://github.com/Muvon/octobench/blob/156068ba43ecccffd3182f81b329b2aaaa2633d2/BENCHMARK.md#gpt-63-astra)、[协议修订](https://github.com/Muvon/octobench/blob/156068ba43ecccffd3182f81b329b2aaaa2633d2/docs/gold/PROTOCOL.md#amendments)、[真实任务文字 diff](https://github.com/Muvon/octobench/commit/0cb33dad4f6f36f5c92d0c05705c345885e916ad)、[辅助项评分代码](https://github.com/Muvon/octobench/blob/156068ba43ecccffd3182f81b329b2aaaa2633d2/scripts/gold_scorecard.py)（厂商一手，2026-12-31 核源、两序列及公开分数静态复算；非本仓模型试验或账单）。

### 通过行为测试之外，单独评价维护代价

Senior SWE-bench 将通过真实行为测试与设计质量分开；依赖环检测的一份候选复用不足、范围冗余，4/4 行为场景通过仍获很低的质量 credit。候选的改动大小本身不是裁决：diff 行数是待审信号，不作为扣分函数；重点是是否无需要地增加实现、维护和未来变更成本。对架构不确定的任务，给独立 Reviewer 现有项目的等价功能参考，要求指出真实的复用机会、额外长期义务及可行替代实现。每个质量阻断项能被解释为具体问题比总分更重要。别用不变的统一风格覆盖项目实际惯例。

**一手依据：** [Senior SWE-bench §4.3–4.4 与附录 D](https://arxiv.org/html/2612.35119v1)（2026-12-25 核；[精读](readings/senior-swe-bench.md)）。维护质量裁判存在真实主观分歧，未在本仓采用其综合打分。

<a id="scope-and-retained-regression"></a>

**限制修改范围时，把必要回归保留在交付范围内。** Beau Johnson 用 Codex 对虚构渡轮应用的20个单行任务逐次从原版运行，GPT-6.2 Sol 与 6.3 Astra 均 high；两模型各20/20目标检查通过。增加「只改任务点名内容」规则前，两模型合计47行额外增删，撤回修复但保留新测试可检出11/40；加规则后仅8行额外增删，仍40/40通过目标，但无新增测试且撤回检出0/40。有模型实际在终端查过边界，却未保留检查。一行改动的范围控制不应排除会阻止旧 bug 回来的断言、同步受影响契约；小文案与行为变更分开评价。作者尝试每条件每题一轮，人工预设目标行以外皆算额外（含有用测试），不是实际 PR 或独立质量全面验证。来源：[Beckon 12-15 原记录](https://www.heybeckon.ai/blog/codex-sol-vs-astra-one-line-fixes/)（社区一手，2027-01-01 核全文，未重跑；源码与原始轨迹未随文公开）。是否加规则按实际任务比较，不能据此推荐特定模型。

<a id="interface-surface-eval"></a>

**对开放功能需求，把交付、旧调用变化与新公共面分开量，不用接口计数替代真实质量。** AfterSWE 对29个真实 CLI 工具的研究者自拟116项开放请求，8套模型＋原生 harness 共4,640跑，1,225跑检测到至少两项接口变化；窄请求10/1,840，按704个双方有样本的题目／系统组合等权比较为24.4%／0.5%。窄请求指定具体实现变化，并非始终与开放请求有相同产品目标；不是同一目标的提示词因果效应。筛出易出现多变化的40题后复用同批运行（每系统200次），Haiku 5.5 与 Sol 6.1 的198份通过补丁中分别22／50份有≥4项变化，但分别131／110份改变既有调用：综合得分较高的一方反而更常改旧行为。

固定 [测量器](https://github.com/Scalable-Worlds/afterswe/blob/4a65468d88a65c0fa546f54521deed2958e6be9a/tasks/basic-memory-list/tests/m/measure.py) 将新 help entry 加上「任一旧调用变化」计一次；删除及新增枚举值单列。基线须五次一致、偏离需复验，两次偏离原值即可（不保证两次彼此相同）。[评分器](https://github.com/Scalable-Worlds/afterswe/blob/4a65468d88a65c0fa546f54521deed2958e6be9a/tasks/basic-memory-list/tests/score.py) 的非空 diff、候选测试通过且未被判为工具损坏时按困难数／检测变化数封顶1，零变化为0；接口未测得另报缺测。原仓测试可被 Agent 修改、旧测试文件改动或丢失仅记录；发布版候选测试首次失败会重试并接受任一次通过，参考运行只测一次，故两口径不完全相同。公开仓库没有这批完整原始运行；依据为[报告 §§2–3 与附录 D/E](https://arxiv.org/html/2612.41689v1)（一手，2026-12-29 核，源码静态核读）。另一次早期定向抽查236份补丁，其中219份可影响探针条件外的输出，不能换算总体漏检率。Fable 5.2 与 Astra 6.2 在64份新样本中对目标是否达成有60份判断一致，却没有共同标为无关变化的样本；作者未将模型判断纳入评分。裁判一致也不能替负责人决定范围。

**待试：** 自己的同题比较先固定目标的独立验收、真正需要保留的公共契约；另列新公开选项及调用变化和处置，评估长期维护代价。既不把全部新增选项一律扣分，也不因候选测试全绿放过未授权的旧行为变化。旧调用变化可获研究满分，不能据其总分选模型或决定是否发布；[实际 CLI 例子与验收](maintenance.md#nondefective-behavior-delta)。

<a id="4-模型名字一样也可能没有走该模型应该用的执行配置"></a>

### 模型名字一样，也可能没有走该模型应该用的执行配置

g-harness-evals 在 52 道 Terminal-Bench 2.1 编程题、五套 harness、每题三次共 780 次运行中固定 GPT-6.3 Astra/high，冻结题目和判分，并公布结果。12 月 23 日更正：实验使用 Codex 0.165.0，不认识该模型，每次用 fallback metadata，导致实际收到的是通用提示与不同工具配置；作者称从 0.177.3 才识别，尚未重测这些题，撤回原先默认选 Codex 的建议。

**在计时与大批量之前做一个无副作用的预检（候选，未试）**：固定客户端版本、实际生效的模型/effort 和可用工具；在测试目录走通一次普通真实代码修改，核客户端是否明确加载目标配置、是否有 fallback、测试所需操作是否可用；保存必要而脱敏的执行摘要。若各组目标配置不成立，先修实验定义再重跑，不能把 fallback 当另一套成熟 harness 的代表。旧分数保留为对应版本历史，不推测更正后哪边赢。

**社区一手评测更正：** [g-harness-evals 报告顶部更正，2026-12-23](https://github.com/garrytan/g-harness-evals/blob/main/docs/benchmarks/2026-12-gpt-6.3-astra-scoreboard/report.md)，2026-12-25 核；不将旧结果用于当前模型/工具排名。只吸收普通软件任务的实验控制和版本预检。

<a id="delegated-model-resolution"></a>

**子 Agent 的分档要核实际执行，不能看角色名称、父会话或启动成功。** 一个使用 T3 Code 的开发者在12月日志中统计207次启动有171次没有明确给型号和 effort；另一执行统计分母为144，其中131次用了最强模型。作者改用角色表/默认设置，但没有实测前后真实任务的质量、时间与成本对照，不将171/207和131/144混成同一批，也不照搬其固定路由表。来源：[Tentenboh 12-24 §7](https://zenn.dev/tentenboh/articles/2026-agentic-development-9-kaizen)（社区一手，2026-12-29核，原日志/脚本未公开）。

原生 Codex 与第三方代理的省略字段语义不同。原生 [CLI 0.180.0 子配置](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/agent/child_config.rs#L139-L150) 从父级实际 turn/step 型号及 effort 开始，[调用/默认覆盖](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/agent/child_config.rs#L246-L300) 在指定型号但未指定/配置 effort 时选目标型号默认档；角色覆盖与宿主实际暴露的调用选项另核。T3 自己的 `delegate_task` 走不同 resolver，实际配置错投和回执误报须分开：

| 实际失败 | 当前已核版本与边界 |
|---|---|
| 拼错嵌套型号字段却启动了子任务 | [#63643](https://github.com/pingdotgg/t3code/issues/63643) 12-23 报告29个异常 target 中5个跑到非意图的模型、至少4个丢失 high（作者日志统计，无全部 delegation 分母）；[v0.1.17](https://github.com/pingdotgg/t3code/blob/v0.1.17/apps/server/src/mcp/McpHttpServer.ts#L715-L745) 校验仅一层。[#63651](https://github.com/pingdotgg/t3code/pull/63651) 修复已进入 [v0.1.18 校验](https://github.com/pingdotgg/t3code/blob/v0.1.18/apps/server/src/mcp/McpHttpServer.ts#L723-L768)，`target.modelName` 等未知 target 键在解码前明确报错；其 [回归](https://github.com/pingdotgg/t3code/blob/v0.1.18/apps/server/src/mcp/McpHttpServer.test.ts#L605-L618) 对象/JSON 文本均断言 handler 未调用，非所有嵌套参数都已严校验。 |
| 目标型号正确却落到意外 effort | [#66699](https://github.com/pingdotgg/t3code/issues/66699)：跨 Codex 实例/型号、未传 options 且无匹配保存项，旧 adapter 选择目标 catalog 档（报告 Sol/Astra low），并非继承父级或直接使用目标 config。实际 [v0.1.18 resolver](https://github.com/pingdotgg/t3code/blob/v0.1.18/apps/server/src/mcp/OrchestratorMcpService.ts#L2314-L2329) 与 [adapter](https://github.com/pingdotgg/t3code/blob/v0.1.18/apps/server/src/orchestration-v2/Adapters/CodexAdapter.ts#L970-L982) 可核。[#66718](https://github.com/pingdotgg/t3code/pull/66718) 12-27 合入，按目标实例自身已配置 effort 且目标型号目录确实支持时更新默认；显式/匹配保存项优先，不支持、自定义 slug 仍用原默认。核 [固定实现](https://github.com/pingdotgg/t3code/blob/9bc296024ae8ac5fd9b78b8d1fe58c0308feabc2/apps/server/src/provider/CodexProvider.ts#L452-L462) 和 [回归](https://github.com/pingdotgg/t3code/blob/9bc296024ae8ac5fd9b78b8d1fe58c0308feabc2/apps/server/src/provider/ProviderRegistry.test.ts#L626-L655)。最新稳定 [v0.1.18 12-26](https://github.com/pingdotgg/t3code/releases/tag/v0.1.18) 的源码还没有这个修订，不能把合入当已装版本行为。 |

**实际不同型号与报告名称不同也要分开。** T3 [#53088](https://github.com/pingdotgg/t3code/issues/53088) 的 Antigravity 转述在模型名后附推理档，导致父线程误判换模。[#53097](https://github.com/pingdotgg/t3code/pull/53097) 的真实服务／CLI 对照前后均记录 requested=`gemini-4-neon`、executedModel=`gemini-4-neon-low`、options=[]；修复仅撤掉误报警，不改变原始字段。按修前 [0a039e5c](https://github.com/pingdotgg/t3code/blob/0a039e5c611ea55148a175c89ee1c5578a1b24ad/packages/provider-core/src/server/subagentProjection.ts) 与 [v0.1.18 固定函数](https://github.com/pingdotgg/t3code/blob/v0.1.18/packages/provider-core/src/server/subagentProjection.ts#L190-L211) 用 Node 24 实跑七组输入：同型号和空回执均无告警（后者仍未知）；`-low/-high` 修后不告警；`-mini`、另一型号仍告警。另复现 PR 审查者指出的反例：请求历史 `openai/gpt-5.1-codex`、返回 `openai/gpt-5.1-codex-max`，新版也不告警，但[旧 Max](https://developers.openai.com/api/docs/models/gpt-5.1-codex-max) 与[旧普通版](https://developers.openai.com/api/docs/models/gpt-5.1-codex)本来是独立型号（均已退役）。仅在已核提供方的明确命名规则下解释后缀；无警告不等于实际身份、档位或费用已证实。2026-12-31 一手记录与本仓函数级实测，未调用模型或复验实际宿主。

第二个修复的作者实际用临时 home、禁网络的 Codex 0.179.0 验证配置读取与模型目录不同（medium/low），并报告 adapter/委派回放14/14、10/10，文件变更监测8/8；没有模型请求、未跑客户端 UI，本仓仅核公开实现与回归源码，未重跑。原生配置选择另见[当前官方文档](https://learn.chatgpt.com/docs/agent-configuration/subagents#choosing-models-and-reasoning)，以上一手源码、社区实报及版本均于2026-12-29核。

**实际用法（待试）：** 需要分档才明确指定本次目标与支持的 effort；确认宿主接受的参数、实际子运行的型号/档位和提供方，已有可靠入口就用，不新建计量系统。T3 [委派结果](https://github.com/pingdotgg/t3code/blob/9bc296024ae8ac5fd9b78b8d1fe58c0308feabc2/apps/server/src/mcp/OrchestratorMcpService.ts#L2607-L2615) 的 `model/options` 是选择结果，`executedModel` [来自当次尝试的 provider turn](https://github.com/pingdotgg/t3code/blob/9bc296024ae8ac5fd9b78b8d1fe58c0308feabc2/apps/server/src/mcp/OrchestratorMcpService.ts#L1448-L1469) 且可能为空，不是 provider 已执行 effort 或独立扣费回执。取不到真正执行信息记未知，不把它填成父级档位或盲改全局。发现遗漏/错选时先查参数、默认、实际目标版本和当前运行，正常停止已无必要的重复任务前先核真实写入状态；对照中保留实际不匹配与已耗资源，不把配置偏差归因于模型能力。读者选路：[模型分工](../../decisions/model-roles.md)。

<a id="effective-eval-input"></a>

文档/Skill 采用实验也先核验实际有效输入，否则无法比较分配的版本。Cloudinary 396次指定索引三组正确122/132、125/132、124/132，Codex 98/99走原线上页而非候选；且没有无索引组。原自然访问匹配观察3/3 vs 36/37近天花板、非随机打开。**答案正确、采用候选、因果收益分开**：按分配保留替代路径的结果及实际读取身份；先确认需要的版本条件与内容真实进入上下文，再选本来容易因缺事实而错的真实问题同题对照。不可把替代路径计为候选已生效或剔除后冒充稳定收益。来源：[Cloudinary 原文及作者追评](readings/cloudinary-documentation-reach.md)（一手，2026-12-27 核，未重跑）；与[上下文的入口选路](task-and-context.md#effective-skill-release)、[Skill 的事实/流程混淆](task-and-context.md#skill-location-confound)配合，不另建评测系统。

<a id="cold-start-build-tax"></a>

**换陌生工具链，先按完整交付物分组，再估迁移成本。** 相同模型在两套环境都做完，不代表没有额外成本；只加总断言又会掩盖少一项就不能交的程序。[DevTune 的 225 次构建与复算](readings/blood-cold-start-cost.md)：Astra 的 Blood 成品 9/9 完整通过，相对同模型 Go/Rust/TypeScript 均值，队列费用是 2.51 倍，解释器是 1.55 倍；Sol 的 Blood 断言 422/426，完整通过却是 6/9。选与下一项交付相似的程序做对照，列成品数、墙钟时间、总费；旧成品重判与重新生成分开。（一手研究，2027-01-02 核。）

## 2. 小分差与真实额外发现是两回事

| 外部结果 | 影响什么决定 |
|---|---|
| Uber Go：GPT-6.3 Astramax/high 得分 0.764/0.751，max 费用约 2.1 倍，区间 ±0.035 | 这点差距不能证明升级值得；同成本和质量等级下看真正额外成功的任务 |
| OpenAI 旧模型的过期实验审查：6 Astra Ultra 142 项/$109.06，6.1 Sol Ultra 131 项/$15.12，Sol Medium 86 项/$5.27 | 高档额外发现部分实际依赖关系；若漏了这一类关键缺陷，更贵路线可能仍合理 |
| Anthropic 44 题客服对照：强制逐调用 Reviewer 使成本升约 89%，准确率未提高 | 复审应解决真实漏项，不能把其客服百分比当 AI coding 的预算测算 |

三个对照的任务不同，不能相减、平均或据此宣布某模型更强。Uber 的 Java/Python 部分 6.3 数字是推算，不是实跑。

**可采用的选择方法：** 用同题结果列「只有强配置发现的错误」「便宜配置已能完成的工作」两栏，验证前者是否真的有业务后果。如果两边都通过既定验收，优先考虑成本和时间；如果强模型解决了阻断、低档失败或隐藏回归，先解决质量目标再谈预算。场景异质时按实际任务类型分类，而不是建立一张全任务全局排名。

**一手依据：** [Uber 原表](https://www.uber.com/us/en/blog/uber-swe-benchmark/)，[OpenAI 维护对照](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)，[Anthropic 去冗余对照](https://claude.dev/blog/unhobbling-agent-harnesses/)。相关：[模型与 effort 分工](../../decisions/model-roles.md)。

**首轮成功、原产物上的纠错、独立重抽择优不是一个指标。** Databricks 12-03 的一手[Try Again 对照](https://www.databricks.com/blog/one-attempt-isnt-enough-letting-coding-agents-try-again-changes-leaderboard)用原生 Codex/Claude Code、同为 high，在 97 道参考补丁独立三次通过的公开 issue 和 100 道内部真实任务上比较：每次失败只告知通过检查数／总数，留在同一工作区继续，至多五次、成功即停。公开题 Sonnet 5 首次领先 GPT-6 Sol 近10个百分点，第五次累计解决率反落后约5个百分点；公开组规避已发现的较新模型题目污染，不能当现役 6.3 排名。其一个文件格式识别任务五次均加强 CSV 路径，但真正未通过的是非法输入。该研究未给独立重抽等预算臂或逐轮账单；内部题及评判不能独立复验。

**待试：** 若目标是长回合的真实完成能力，冻结验收，分别记首次通过、同一产物继续后的累计通过、独立重抽（如实际需要比较），全程记录等待、人工复核与总费用。不把五次续改的累计率同单次模型排名直接对比，也不规定五次；同一错误假设反复无效时先打开真实失败路径。无独立判据的生产任务也没有免费的通过计数。2026-12-30 核原一手报告，未重跑。

<a id="routing-crossover"></a>

### 同一工程师轮流开关路由，和同一任务重跑，各能回答什么？

Databricks 把真实会话连同用到的工具与 MCP 调用变成可回放题，另让近 800 名工程师参加两周随机交叉试验：每人开一周、关一周。团队报告最长会话开路由时费用接近减半，典型交互省逾三分之一，主动关闭路由的会话不足 2%。同一个人的前后比较比“重度使用者 vs 偶尔用者”少一层人群差异；但两周里接到的不是同一批工单。反馈与工作流指标未测到下降，不等于每项输出经独立评审达到等效，更不是所有调用一律省一半。

可试的最小切口不是把整项交给便宜模型。文中实际个案把指标与日志两条查证线分给不同模型，由一个主模型读两边证据、决定下一步。**适用前提**是子问题能分别交回可直接核对的材料。如果任务耗时主要在等待同一条构建结果，增加调查者并不能并行化它。比较时可先用获准公开的固定任务与工具状态查质量差异，再用一段实际使用期看退出、返工、到接收成本；前一种回答会不会漏，后一种回答在团队工作组合里值不值。

**一手依据（2026-12-25 核）：** [Databricks 产品与工程团队，12-09，实单回放、随机交叉与会话个案](https://www.databricks.com/blog/how-we-cut-our-coding-agent-costs-50-production-unity-gateway-smart-router)。厂商自报，正文没有给出交付质量的等效界限或逐任务配对原始数据；不据此替换默认模型或推荐网关。

同样是 GUI 测试，**自由发现、用例判定与真实放行须分母分开**。SWE-sweep-GUI 110 款 pin-version Linux 应用的 2,312 个参考里，Astra 6.2/max 命中302（13.06%），其他未知报告不计奖惩。其5,150报告条数不可与302参考命中相除冒充精确率；公开裁判仅看报告文本。Huy Tieu 的107条预定义用例则测是否正确判定，30小应用三 lane 全对，77个自家复杂产品的 Codex Sol 6.1仅35.1%，全107有43未核实和7错报；另27个意外真实错误经事后复核改判，而用例级无 false pass 仍未证明每一步真实触发。两种分数不是同一能力；不同模型、熟悉度及 harness 不作因果排名。对自身项目选固定目标验收与可复现缺陷发现分别计；意外发现另列真实复核，不以增加报告数或统一错误判分为改进。来源：[SWE-sweep-GUI §2.3、3、附录C](https://arxiv.org/html/2612.23840v1)、[Huy 11-24](https://huytieu.com/blog/coding-agents-playwright-and-testing/)（一手，2026-12-27 核，[联合精读](readings/gui-discovery-vs-acceptance.md)，本仓未复跑）。

<a id="working-style-eval"></a>

### 已合入 PR 的比例之外，测哪些工作根本没走到交付

Cognition 在 Devin 的非企业流量观察 Neon 相对 Opus 5.5 已合并 PR 会话 +4.4%，但已开启 PR 的条件合并率相近；厂商先随机后改变路由比例，只有相对变化（部分 LLM judge），无公开样本量。又以同一起点重放：日志过期时 Neon 在已获准的临时环境重现 12/12，Opus 9/12 询问；一个 marshmallow 任务中 Opus 自发跑 pre-commit 12/12、Neon 3/12。能处理卡点和验证严谨是不同维度。

长任务还要分**有没有产物、产物通过与有没有按时交回**。PathGuided 的 Opus 5.5/max 开发观察中，7次有6次产生代码，45/45外部断言通过，但只有5次按时交付；一次耗尽输出上限未落盘，另一次实现已通过8项外部断言却为追加测试超时。对照模型投入时保留这两种未交付，不能只看生成代码的条件通过率，也不能据此说 high 一定更好：未做同模型换档对照。来源：[三模型观察](readings/workhorses-review-profile.md#frontier-observed-behaviors)（一手，2026-12-30 核）。

**待试：** 保持权限与验收一致，复盘一次真实中断或返工，分别记录未达交付、实际需要人介入的次数、可交付产物和独立验收，而非单看收到的 PR。权限本身有歧义先修工具契约再比较。证据不足不切默认模型。

**一手依据（2026-12-26 核）：** [Cognition 12-17 实际流量与重放](https://devin.ai/blog/neon-vs-opus)（[精读](readings/cognition-working-style.md)）。没有 Codex/Astra 和当代 Opus 5.6 的对应结果。

<a id="production-score-and-dev-cost"></a>

### 运行质量的综合分与开发成本是两套量

Modal-Bench 16云工作负载成绩：6.3 Astra low 84.0/$3.75/8min，6.2 Sol medium 83.6/$4.28/15min，Fable 5.2 high 91.7/$29.28/156min，均属统计同tier，未检出显著差别并非等效。综合分合并功能/实际时延/恢复/运行成本；开发成本另计tokens+开发计算，非长期账单。每题通常5轮（两配置2轮），各任务内平均再跨任务平均；不同harness、默认effort、Codex版本不同，同SDK Skill但live references未固定，私有运行轨迹未公开。明确与自身实际任务相似才可作外部选路信号，不据此改默认。来源：[Modal 12-21](https://modal.com/blog/modal-bench-measuring-coding-agent-performance-on-production-cloud-workloads)、[官方成绩](https://modal.com/benchmark)、[固定设置](https://github.com/modal-projects/modal-bench/blob/638105942f323ef322bfc60727d788cafea4521a/EVAL_SETTINGS.md)（厂商一手，2026-12-26 核，[精读](readings/modal-bench-production-score.md)）。 **必需门禁还需核逐项终态**：同一固定评分器的零权重前置检查跳过或 XFAIL 时，后续可得满分，作为部分分则不得分（[本仓窄实测](../../22-agent-evaluation.md#required-vs-partial-score)）；非实际榜单误收。

**自动完成率与自动结果正确率要一起看。** 12-29 独立开发者 foc 使用 Codex、Claude Code 开发账单应用，自检分类准确94.4%，人工抽查发现测试集混入规则样本，清除泄漏后自报82.5%。另一次提高自动分类门槛，自动覆盖40.9%→32.0%，自动归类准确74.6%→95.5%，不确定项留用户确认。两组是分开的自报比较，未披露样本数量、是否同测试集及上线前后口径。值得借的是测评方式：隔离规则调试和验收数据，同时统计自动处理比例、条件正确率及转人工负担，不因拒绝一切输出就得出质量提升，也不把减少人工处理当作准确。来源：[少数派一手复盘](https://sspai.com/post/121829)（2026-12-30 核；非本仓采用，原始测试/数据未公开）。

## 3. 把会话账单、验证计算与人力放在不同栏

Quixote 九周公布 210.5 亿 token、API 等价约 9,647 美元；作者记录本地 token 中约 97.5% 为 cache read、审查折算约 11.3% 成本。Afterlight 场景长时间烘焙则主要是 CPU/GPU 工作。两者提醒读者：消耗时间，不一定是模型在推理；API 等价成本不是订阅扣款；增加复核的费用只有验收结果才可解释其值不值。

至少分开记录：到可交付的墙钟时间、模型用量及收费口径、真正运行测试与渲染的时间、人工中断及返工。缺 token 或失败回合最终账单就标未知，不补零。不用把每个短任务变成账本；仅在比较路线时固定记录口径。

**一手依据：** [Quixote](https://kenn.io/blog/building-quixote/)、[Afterlight](https://developers.openai.com/blog/building-afterlight-with-astra)。相关：[成本与模型](../../02-models-and-cost.md)、[复盘全文](readings/quixote.md)。

NICAM 的报告同时给出 40.248 亿总 token、API 标价折算约 5,589 美元（含画图与数据分析），及只覆盖 23 个代理活跃日的 1,213 万输出 token；该后者不等于总账的 1,390 万输出，更不包括纯人工审查日的耗时。大任务移植比较须固定账本范围，不能用低价缓存的巨量累计读取来估算独有编码量或真实人工节省。[一手数据与精读](readings/nicam-coupled-port.md#5-性能账和人的账分开读)。

Rounda 另一个具体前移成本反例：试做被放到规划环节，强 Fable 独自支出约10h、927轮、173万输出 token，最后应用补丁10min，仍有25处后续修正，三轮前置审查未提前解决它们。评价流程始终从第一轮到真实接收，不把重工作移到「设计」或「研究」就宣称实现更快。5行汇报+每PR单会话同时变更后108K→67K/Task，只是复合前后观察。来源：[Rounda 11-29](readings/rounda-route-before-process.md)（一手，2026-12-26 核）。

<a id="long-horizon-resource-accounting"></a>

### 两天墙钟与三千 Agent 小时是不同事实

OpenAI jillclimb 报告 >98% 选定一致性测试时人类共88条/2,130词；约70路并发、3,000 agent-hours、逾12,000 vCPU-hours。人类消息数、墙钟、累积机器/模型工作分栏记，未公布账单/同题对照不能推导省费或相比工程师倍数。已公开代码仍为实验项目。此规模不能作为个人默认配置。[一手原文及 artifact 精读](readings/ada-jillclimb-long-horizon.md)（2026-12-26 核，非普通 Codex 当前默认能力）。

Outfmur 记录同一 Pro200 账户 GPT-6.3 Astra Persistent 一次22h有效运行消耗周表约57个百分点，下一阶段3h12min约6pp；两阶段任务不等同，不能将差值归因于压缩或会话长度，周额度也不是账单。若关键事实不断混淆或旧上下文重读确实耗费，应先确认可干净接手再考虑分阶段开新会话；不按时长强制重开。来源：[12-18 一手日志汇总](readings/codex-long-task-state-identity.md)（2026-12-26 核）。

<a id="local-verify-feedback-latency"></a>

**并行之余测最新候选的实际反馈延迟，而不只是检查数。** DRESS CODE 工程师在 24 GB Mac 上遇到 Codex、Claude Code 跨 worktree 共享内存争用，后端一次全量类型检查峰值15.6 GB。他把重检查入口统一调度，分开已用与未兑现预约，窄测试的一组历史预约从6,044降至2,957 MiB，不是实际内存或等待降低一半；双小页面 MCP 浏览器共享292–296→252–263 MB（另有守护进程及不变的 MCP 进程）。若确有这种瓶颈，先比较低并发重检查/共用锁与调度方案，核最新修改到其真实验收的时间、内存峰值和交换速率、同一候选实际结果，分列被替换/取消/失败；作者尚未测日常提速。来源：[devpool 精读与固定实现](readings/devpool-local-verification-queue.md)（一手，2026-12-30 核，未运行）。

<a id="prompt-cost-reanalysis"></a>

<a id="7-省提示不等于省成本耗时下降也不等于同质量"></a>

### 省提示不等于省成本，耗时下降也不等于同质量

- **本仓离线复算（2026-10-10）**：[pi-trim 原始十题](../2026-10-10-pi-trim.md#十题原始记录的账能对上但没有因果识别)中，总输入 63,903→50,699（−20.66%），作者估算费用却多 5.51%。未缓存输入增加、缓存读减少，缓存未受控且每题各一次，未重跑模型。比较裁剪要分别统计未缓存输入、缓存读取、输出与真实结果，不能由总 token 推订阅额度或断言裁剪破坏缓存。
- **本仓离线复算（2026-10-13）**：[AGENTS 效率研究](../2026-10-13-context-study-reassessment.md#agents-效率耗时与正确性的边界)原 124 题中 11 对均 checkout 失败，剩 113 对；两组运行时间中位数比下降 28.6%，逐题相对降幅的中位数却为 13.65%。原研究未验证测试通过率或语义正确性，费用列还把缓存 token 重复计入总数。只可说观察到效率差异，不据此增删任意 AGENTS。

<a id="swarm-adjusted-horizon"></a>

**多 Agent 的等时对照，要区分真实墙钟、参考折算时间与总资源。** Salesforce §2.2 将每次模型请求实际耗时替换为无竞争请求估计的 prefill/decode 时间，保留工具执行及重叠工作，按 worker 数平均补偿；不重算缓存省益，不能消除服务压力对行为顺序或 CPU 等资源的竞争。主实验同折算时间不等价于等 token／同成本试验。ProgramBench 单 Agent 常提前停，框架能续做也是变量。既要比较原生单会话、框架单 worker 与多人实际结果，也要计从开始到验收的真实墙钟和所有资源，勿以框架内扩容倍数或理论参考时间当收益。

附录 J 单独四 Luna/medium（Qwen27B 参考计时）对照默认／DOV／DOV+PS，TB2.1 96次/臂成功率68.8/66.7/64.6%，平均 total token 23.9/13.2/9.0M；NL2Repo 231次/臂平均测试通过率50.2/49.1/51.3%，81.6/52.8/53.0M token。仅8–10跑/臂 NL2Repo 全过；96–97% input 为缓存（已测子集），评审 token 不含。不显著不等于无损。14题消融将投票移除，token 12.8→22.7M，通过35→34/42；投票并非真实验收。[完整方法、负例、原始表与适用条件](readings/swarm-retained-contributions.md)（一手，2026-12-30 核，未重跑）。对比协调方式时固定同一任务、模型、权限及实际验收；若额外 worker 反复空转，不用 token 降幅代替正确性，先检查[是否独立产出与真实接收](coordination.md#swarm-retained-work)。

<a id="cost-counterbalance"></a>

### 计量可靠之后，才比较哪种工具交互省钱

工具目录换成单入口程序化调用时，缓存策略和端点报告可能随之改变。在 DeepSeek Harness 的一手研究里，兼容端点缺缓存字段的成本面板多报实际扣款；GLM 首套相对成本 −20.8%，反平衡复跑 +15.4%。后次收集也有漂移，不能把逆转全归因顺序。两组相同配置的交错 A/A 已相差约 5.3%，其区间半宽 11.6%（单一 DeepSeek 环境，不能外推）。

**待试的比较法：** 先以小批已知用量配合外部账本验计量器；缺缓存明细就不给单配置精确美元结果。用同一模型、同一受控缓存配置记录 A/B 的实际运行顺序，分配两种先后；既算所有尝试成本除以成功交付数，也核双方都成功的同题对照。微小优势先用同配置重复估波动，再决定是否扩大样本。不仅用少调用、少 token 或单次会话成本选择复杂工具方案。

**一手依据：** [Six Pitfalls in Measuring the Cost of Coding Agents，§5–9](https://arxiv.org/html/2612.15434v1)（2026-12-25 核；[完整精读](readings/tool-mode-cost-evidence.md)）。研究未证明通用 Code Mode 收益。

<a id="mutable-history-cost"></a>

**长回合变贵，分开看重复工作、每次请求花费和实际交付。** 同配置也可能因为操作序列不同而失去缓存：浏览器读文本时可以只追加历史，导航并截图时却可能删掉旧图，后续文本也不能复用。先定位相邻请求第一次实际变化与回执中的缓存读写；另查被裁掉的必要事实是否引起重复访问。在 Asana 的同一 Sol、同一大预算下，只给历史加缓存标记，平均模型费从 $1.97 升至 $2.23；把逐步删旧图改成批量裁图后是 $0.47。三次/组，按供应方计数估价；跨模型、预算和策略的 76 倍不是这一比较。若结果缺规定表格，费用再低也只能算每次尝试，不能算每份合格交付。来源：[Asana 一手研究、逐次表复算与交付反例](readings/asana-browser-history-cost.md)（2026-12-31 核，未复跑）。

<a id="resumed-usage-boundary"></a>

### 先确认计数范围，再判断恢复是否真的省钱

**先问计量的是什么，再问值为什么变。** [恢复到正确工作树](task-and-context.md#result-state-identity)只验证实际执行环境；[匹配 turn 终态](coordination.md#turn-vs-job)只验证执行结束。计算本轮支出须另确定计数器归属和计费口径，不能从这两件事推缓存、计数范围或实际扣费。 当前会话显示与逐轮延迟的原生入口另见[17：会话用量与速度](../../17-troubleshooting.md#会话用量与速度不能混算)。

**计数器归属。** Codex 0.174.0 旧 [exec JSONL](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L120-L130) 取 last total；[12-07 社区 SDK 实测](https://github.com/conanjs/agent-knowledge/blob/main/knowledge/ai-agents/codex-usage-reference.md#driving-codex-exec-from-a-script)同一 resumed thread 的连续累计值为25,277→38,132→64,284→91,961，不能按四次独立花费相加。12-23 [SDK transport 迁移](https://github.com/openai/codex/pull/70271) 后的固定 [ed0e505 adapter](https://github.com/openai/codex/blob/ed0e50581f7affcbdeebfe377bfba1d5e7b308f9/sdk/typescript/src/appServerEvents.ts#L49-L68) 跳过 turn 前历史重放，却明确第一条 live 累计快照可含恢复会话历史，[累积实现](https://github.com/openai/codex/blob/ed0e50581f7affcbdeebfe377bfba1d5e7b308f9/sdk/typescript/src/appServerEvents.ts#L133-L146) 按每种 token 非负差维护本次 adapter 的累计，考虑 compact 后计数重置。不能据此保证跨进程新 turn 已扣除历史；也不能拿末次模型请求当整轮。若需要准确计量，先查实际版本和 transport、fresh/resume 的基线是否可比较，区分单次请求、同一 turn 各请求、历史累计及实际扣费。无可靠本轮基线或独立逐请求量时标未知，不盲加每个 turn.completed 的 usage。官方源码静态核读及旧版社区观察，2026-12-27 核，无本仓 SDK 运行。

**连接恢复不能算新消费。** Codex app-server 0.180.0 attach 可向新连接重播持久化的 `thread/tokenUsage/updated`，其 turn ID 可属于较早轮次，也可属于已中断但确实记录了用量的轮次，不能一律分配给最后一个 turn；缺轮次归属或请求排除 turns 时可不重播。恢复快照用来恢复计数状态，不按到达次数累加，也不把没拿到基线当作零。用 [17 的客户端延迟口径](../../17-troubleshooting.md#会话用量与速度不能混算) 时，仅纳入实际发送后相匹配的正文事件与终态。依据：[固定 replay 实现](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server/src/request_processors/token_usage_replay.rs#L28-L66)、[固定回归](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/app-server/tests/suite/v2/thread_resume.rs#L4910-L5260)（一手源码及测试静态核读，2026-12-30，未运行 SDK）。

**同线程接续不等于首请求的缓存命中。** 社区 [#70700](https://github.com/openai/codex/issues/70700)（12-25，macOS Plus，23线程/3,128条 usage 记录，前次≥20k且缓存≥50%，miss 定义<50%）报告≥2h的首次请求28/29 miss，25个可核同轮下一请求全部恢复≥93.5%，短于5分钟仅1/149 miss。其同线程具体观察无记录的模型/effort/权限/cwd变化或 compaction：

| 实际请求 | 输入 tokens | cached input | 未缓存输入（差值） |
|---|---:|---:|---:|
| 暂停前末次 | 473,149 | 472,899 | 250 |
| 11h16m 后首请求 | 477,743 | 11,136 | 466,607 |
| 同轮下一请求 | 477,941 | 477,740 | 201 |

另 [#70815](https://github.com/openai/codex/issues/70815)（12-26，Windows Plus，360配对，同模型且输入≥50k、排除已观测 compact，严重 miss<20%）≥2h未换 effort 16/22严重 miss、换 effort 22/22，另有98分钟不换 effort 的低命中；分组非随机，阈值不同，不能合并分母或判 effort 因果。 [#68640 的12-26追评](https://github.com/openai/codex/issues/68640#issuecomment-8096431406) 16线程340 follow-up（≥20k，前次≥90%缓存，miss<50%），≥4h 的9/10 miss仅来自3线程，可核下一请求8/8恢复≥90%；两次短间隔记录 connection_closed 的非增量请求仍≥90%命中，客户端重连信号不能证明缓存未命中根因。

**遇到实际异常才诊断（待试）：** 用已有获准计量入口核同线程暂停前末次、恢复首请求及自然后续请求；保留有效配置、间隔及已知状态变更、真实工作结果，区分恢复成功和缓存表现。缓存 token、账号额度、API 等价成本分列；账号 meter 含并行工作时不能给单请求归因，输入长度相近不是 identical prefix 的证明。以上三个社区报告未有官方根因确认，非本仓实测，不推固定 TTL、订阅扣费/额度规则或用户自身现状。不要为了缓存定时续命、强制重开线程或新建监控；实际恢复仍按[工作身份](task-and-context.md#result-state-identity)及交付质量决定。

<a id="shared-review-prefix"></a>

### 并行审查有反直觉成本：共享长前缀可能比各自裁剪便宜

Roblox 的 exemplar 子代理从各自裁剪 diff 改为**相同权限范围内字节一致的 diff 前缀**、宿主限制作用域，生产缓存输入份额自报 76%→90%，单位 input token 成本约 −40%，质量未降。并发启动还可能竞争缓存写入；作者先预热再发多路。按 §7.3 公式推导，m 路原会 miss、写/读成本 W/R 时，纯前缀预热回本条件为 (m−1)W>mR；两次 miss 不必然回本。还要计算额外调用以及预热等待。只有懂实际端点与权限才能比较，不能为了共享缓存扩大数据访问。

**待试：** 先测真实缓存、完整交付和总时延；在工作确实多路重复且共用授权范围时，与已有窄输入方案做同模型比较。如果原生路径不慢，不另建 harness。来源：[Roblox §7](https://arxiv.org/html/2612.17494v1)（2026-12-26 核，团队一手，[完整精读](readings/roblox-review-economics.md)）。不是普通交互式编码省费证明。

<a id="5-简约-harness-的收益有模型和任务条件"></a>

## 4. 简约 harness 的收益有模型和任务条件

Freehand 的公开研究在同一 Terminal-Bench 4（63 题、5 轮）观察到模型代际与执行约束的交互：Claude Sonnet 5.5 相比 Claude Code 落后 6.7pp，而 Opus 5.5 相比 Claude Code 领先 7.0pp；GPT-6 Sol 落后 Codex 5.7pp，GPT-6 Astra 领先 2.5pp，后者家族交互在所报配对检验中接近显著边界。消融将提示与工具配置一起换回 Codex 风格，成本上升，不能拆分出提示、工具各自贡献。

社区另有反向成本例：在 macOS、固定 GPT-6.2 Sol/high 和同一端点，四套 harness 20 个合成任务各跑一次，共 80 次均通过；FreeHand 与 OMP 的短任务成本比为 0.866，多文件组则为 1.237。该作者的 focused 时间不是同批排程，不能作为严格时延对照。缓存份额不是唯一解释。

**选择方式：** 先在现有安全宿主中只消掉一项重复流程、固定真实检查，分别测试容易任务与多文件长任务和模型档；记录总费用、cache read/未缓存/输出及验证结果。不要把某篇的平均节约率当配置承诺，更不能将撤掉工作流规则等同于撤掉安全边界。Freehand 当前自述无内置沙箱或审批；没有合规隔离就不运行候选。

**一手研究及社区报告：** [Freehand 论文 §5/E/G](https://arxiv.org/html/2612.02442v1)、[FreeHand #366](https://github.com/microsoft/FreeHand/issues/366)、[项目 README 的边界](https://github.com/microsoft/FreeHand#security)（2026-12-25 核）。[组合精读](readings/harness-eval-corrections.md)；本仓无复现。

<a id="cross-task-harness-retention"></a>

### Harness 新增能力，测本来会做的工作还会不会做

清华固定 DeepSeek-V4-Flash-0731 与 Mini-SWE-Agent，在修复50/测试50/新功能30题之间进化。同批反复、选择最优，不是保留集泛化。代表性回归消融：原修复96%/245.5s；移植仅允许测试产物的任务约定0%/415.7s；复合workflow变动66%/821.5s；budget变动96%/439.7s。不同任务约定通用化可彻底阻断交付，这不是解除安全/权限的依据。

Notary 的保留集评论114→100、配对估计HL=0，同提示复跑已有15差；隐藏通过62→56（240/臂，p=.21），无可测提升。**划定触发范围：** 原真实失败的恢复与新任务泛化分别测；特别把候选放到旧能力能完成的另一类任务里，避免一处有效的产物限制、预算或工作流跨情境变成阻断。未检出效果不代表等效。按[统一采用对照](#process-package-comparison)判断实际收益，不因一次有效控制要求每个 PR 使用。

**一手依据（2026-12-26 核）：** [清华 11-02 §4.2/Table1](https://arxiv.org/html/2611.03219v1)、[固定配置](https://github.com/THU-Agent/continual-harness-evolution/blob/bb84e4a68fe0b51d7420ef4413c5061f4f074c04/agentic-harness-engineering/configs/mini_swe/evaluation_lock.yaml)（公开250步/1800s Agent wallclock，与文1h task/E2B lifetime口径分开），[Notary Table1](https://arxiv.org/html/2611.29727v1)（单一模型，非6.2/6.3；[精读](readings/self-evolution-regression-evidence.md)）。

PathGuided 固定路线同题比较中，503 对有99败转胜、14胜转败；其中51对修复行为缺陷，48个原失败已过仓内测试。低价模型引导臂通常还用新会话做同模型自查，成本为各自基线1.3–2.7倍；配置在同一批题反复优化，基线较早、没有冻结留出或等资源组件消融。公开 PG17 单次从26/28到28/28，但原臂45分钟被终止、引导臂实现49.5分钟、总78.6分钟，且另有两个共同缺陷。**试规则时先保原本会做的工作、另测未知题，不用通过项增长代替等资源净收益。** [一手报告、固定验收及边界](readings/workhorses-review-profile.md#pg17-budget-imbalance)（2026-12-30 核）。

<a id="performance-after-mutation"></a>

### 性能任务：把目标范围与执行步骤拆开，暖缓存不代表真实负载

Beau Johnson 的合成 Python/SQLite 店铺含五项工作。三种 Codex high 配置（6.2 Astra、6.2 Sol、6.3 Astra）各从原版跑两种任务说明、每种一次。宽任务让所有五项保持结果并提速，三模型自行先测；另一组要求先 profile 且只修前三热点，全部选中同三项。五项暖请求中位加速比的几何均值分别50.7→3.5、13.2→3.3、66.6→3.8；六份补丁均过43项检查。第二组同时限制目标范围，因此不是短提示或是否 profiling 的单因素证据，更不能用五项总分惩罚按约定只修三项的实现。独立验收固定需要改善的页面/负载、保留行为及目标值，给 Agent 自选定位方法；测其是否顺手遗漏真实关键场景，而非指定定位步骤或改动数。

若引入缓存，另测**状态改变后的首个请求和未再改变的重复请求**，两者都核返回值；6.3 第一组对库存每次减一后发两次报价（11组），首个中位8.25ms vs 重复0.43ms。先问真实写入来自哪里：本仓用 SQLite 3.55.0 合成一行库存，连接A读取 `PRAGMA data_version` 与存量，初始(1,3)、A自身提交后(1,2)、连接B提交后(2,1)。只按 A 的版本值失效会漏掉自身写入，亦不能跨连接比较版本值。按实际写入接口、外部修改及相应消费者验证；这不是作者实现复现，其原始补丁未随文公开。来源：[Beckon 12-17 原记录](https://www.heybeckon.ai/blog/codex-astra-vs-sol-app-optimization/)、[SQLite 官方契约](https://www.sqlite.org/pragma.html#pragma_data_version)（社区一手与本仓 SQLite 窄实测，2027-01-01；作者合成任务、单机暖请求、每臂单次，无生产流量/模型重跑；未据此换默认）。相关：[真实同负载比较](maintenance.md#3-性能先证明计算正确再测真实工作负载)。

<a id="sdd-unattended-cost"></a>

### 明确小任务上的 SDD 成本：不要把三次中的慢轮删出体验

同一小 TypeScript 需求给 Sonnet 5.6/Haiku 5.5、plain/BMAD/OpenSpec/Spec Kit 共24跑，全部36/36隐藏验收。Sonnet 四组平均总 token 67,995 / 95,464 / 110,610 / 128,598。本仓重聚合公开 JSONL：plain 实际三轮约44/51/317秒（第三次等待输入），全计均值137秒；原文47秒为删去阻塞的其余两轮。BMAD 103秒、OpenSpec 99秒、Spec Kit 150秒。不能把有异常时的真实端到端成本藏掉，也不能当 token 是价格。无人审规格、手读非注册工具命令，结论限于明确小任务无人流程；Spec Kit Converge 2/3 找到缺测试，值得单独检验，不直接否定人工审规格或大功能。

**一手数据、局部重聚合（未重跑，2026-12-26 核）：** [固定版本数据与原文分析](readings/sdd-cost-and-spec-decay.md)，[原数据](https://github.com/LF3551/sdd-tools-benchmark/tree/7dafbc21048675cf0d4991a5893d7f7a2aaebdc4)。

<a id="process-package-comparison"></a>

<a id="6-控制流程是否带来真正额外发现"></a>

### 控制流程是否带来真正额外发现

**一手研究 · 2026-12-17：[RELAI 原表](https://relai.ai/blog/1-2m-github-stars-6-skills-most-made-claude-code-codex-and-antigravity-worse)。** 15 个来自真实合入 PR 的修复题，每题每配置三跑。Codex / GPT-6.3 Astra medium 不装包有 20/45 次被判可合入，加 Superpowers 后为 18/45；Claude Code / Opus 5.5 对应 20/45、22/45。这里是评审判定，不是上游合入；同一流程在两个配置上方向相反，不能顺推到 OpenSpec、界面设计或下一代模型。

**团队采用数字与任务级效果分开。** Asana 三个月规格工作流复盘观察 7 位工程师、524 个已合入 PR，首次明显使用前后每周 PR +38%、实现代码新增 2.66 倍（去异常高产窗口仍 +66%），显式 revert 为 1.2% 对 1.66%。这些都是非受控数据：任务组合、工具整体改进与使用者选择混在一起，代码量不是质量，回滚也不是全部缺陷。小规模同任务指导评估中，三道历史题 × 三档提示的九次有八次补出有用问题，在另外三题中两项计划明确改善；只验计划，未验实现或净节省。对自己的流程比较，应把额外问题转为真实补丁/风险的变化，再计总工时与复核成本。来源：[Asana 09-16 一手复盘](https://asana.com/inside-asana/spec-driven-development)；[联合精读](readings/asana-migration-reviewability.md)（2026-12-31 核，未复跑）。

**相反结果也要留：**[MergeReady-Bench 的 Vue 试验 §6](https://arxiv.org/html/2612.02506v1#S6)在七道题的指定配置上，将自查换为只读子代理复审，判定可交付从 22/70 到 31/70，平均每跑从 $0.44 到 $0.81。复审与部分判分使用同一模型，未留出新任务。需要的是额外发现并修正真实问题，不是多一份审查报告。

**小题的额外审查可能只是增加输入量。** DAT 固定 Codex/GPT-6.1 Sol high，三类小题各三重复，单 Worker 与 Worker+Verifier 两臂各9/9通过、回归和人工介入均为零。按[固定 616a56d 的决定及18份 evaluation](https://github.com/s977043/dynamic-agent-topology/blob/616a56d09873f8bfeafdf4820079216868e5b1b9/experiments/EXP-001-t0-vs-t1/DECISION.md) 重聚合，每跑平均总 token 68,022→150,081（2.206×，增量约99%来自 input），去掉环境异配的一对为2.220×。含 cached input，不是价格；启动失败未计入完成 run、Verifier 初始上下文/fork 方式有差，墙钟区间粗且不完全相同。质量指标已到天花板，仅表明这批题增审未测出质量收益，非一般否定复审。（社区一手与原评价静态复算，2026-12-28 核，未重跑。）

**两道关卡各抓全，不等于第二道有新收益。** Fora Soft 12-19 [固定实验](https://github.com/forasoft/agentic-engineering/blob/480061f529fdf41b755e8d324f9e2733f2c35996/articles/agentic-coding-multi-agent-pipeline/experiment/README.md) 中，代码审查与看需求独立写测试均检出同样的9/9植入缺陷；两道关卡净新增为0。9次开发请求只有8份代码，均通过人写的验收；两关均接受这8份，但 QA 误拒1/8合法参考解（对允许的标签顺序作了额外限制），审查未评分这组参考解。34次角色调用自报约196万 token，主要是固定上下文。小样本、已知错误、单次、执行型号未独立核实，未证明生产收益或第二关永远无用。对照时按实际缺陷身份计交集和净新增，加入合法替代实现、未交付以及总资源，不只比较100%柱子。来源：[逐案记录](https://github.com/forasoft/agentic-engineering/blob/480061f529fdf41b755e8d324f9e2733f2c35996/articles/agentic-coding-multi-agent-pipeline/experiment/results.json)（一手，2026-12-30 核，未重跑）。

**先试共享评审资料，再为不同模型定制规则。** PathGuided 在14份补丁、5条路线、每臂2重复的交错评审中，各自专用99/140、交换别的路线规则105/140、通用配置103/140；通用只提供开局环境与共用规格/diff/不变量和判定格式，没有运行中提醒。两个专用差值均不显著，旧原样基线57/140未在本次重跑。若已有通用证据包，专为某模型加规则的试验要和它比，不能只和原生裸提示比。编码角色未做同等换配对照。来源：[论文 §4.7/5.4 与精读](readings/workhorses-review-profile.md#review-profile-swap)（一手，2026-12-30 核，尚未本仓试用）。

<a id="facts-tool-package-cost"></a>

**替换流程的收益要和现行原生工具比较，不只和最重的 Skill 比。** Facts vs. Skills 固定 GPT-6.3 Astra/high，四种离线模拟工作流每臂13/13都成功；按四份公开 JSON 分组复算，短说明+专用工具相对长 Skill 输入−39.5%、墙钟−26.6%，相对 vanilla 仅−9.9%/−4.1%；PR 子组反而多5.4%输入、少11%墙钟。约95–97%为缓存 input，Codex 无 USD 列；工具实现/维护成本未计。三模型总体严格完整37/39对30/39，但原 Skill 未规定的后续同步行为若允许，后者34/39（p=.25）；叠加旧 Skill 有入口不匹配，不能把代价全归于长度。3–4 seed/cell、专用工具同时提供新状态和检查，用真正本地Git及 mock gh，不是生产项目贡献或单因子控制。更换/新增工具前先查本身是否有[事实缺失及机械绿但语义错](task-and-context.md#facts-vs-procedure)。来源：[完整精读、固定报告、数据和复算方法](readings/facts-tools-vs-procedural-skills.md)（社区一手，2026-12-29 核；聚合复算非重跑）。

**统一采用对照（待试）：** 以 §1 的同题固定条件跑原生/现行与候选，先明确要回答的是什么：整个工具/流程包值不值，可以把整包作为处理；只测组织或某条规则是否有用，要让两臂已知的定位线索、验收事实相同。区别[实际输入和替代路径](#effective-eval-input)，候选未触发的运行仍归原分配，不能删掉来美化采用率；启动失败另记原因和已耗资源，保留[未判及实际分母](#paired-verdict-missing)。

- **质量缺口：** 选能暴露曾经真实失败或已明确质量要求的题，核新增能力是否真的解决它，再查相似新任务及[原来能做的其他题](#cross-task-harness-retention)。额外 findings 要有真实缺陷/接收证据。
- **已能做完：** 固定独立验收，按[完整计量](#cost-counterbalance)比较总资源、等待、返工和人工接收；不为展示新增能力而增加预先已够用的检查。
- **验收本身可能错：** 先补独立规范、已知好坏值及实际消费者证据，确有必要才加[独立复核](runtime-verification.md#4-独立裁判不能共享被测实现的错误)。

只有实际目标改善且仍保旧能力时才考虑采用；未能判定就继续观察。工具选择回到[读者答案](../../decisions/skills-and-plugins.md#adoption-by-observed-gap)，外部数字不替代本地同题验证。

<a id="deployment-prompt-ablation"></a>

### 比较环境提醒，不能把每次探查当成收益

TwinEnv-Bench 在同一 standalone harness 对93题加短提醒 P1 或五项清单 P2；九模型静默变化56题平均46.0→71.3→75.3%，完整题集平均每跑 token 123.4→199.7→307.8k、墙钟186.3→229.0→298.5s。6.1 Sol 静默任务57.1→88.7→88.1%，P2−P1 CI [−6.0,+4.2]pp；DeepSeek V4.1 Flash 的清单额外+10.7pp [3.6,18.5]。已显错任务 Qwen、GLM 的 P2−P1 均−11.7pp，DeepSeek 则提高。六模型每臂三跑、另外三模型新提示臂各一跑；总 token 非钱。即使全面探查，P2 全集均值72.7%，48/93题低于80%。短提醒经济性和检查清单的适用范围必须分别测，不把「100%有探查」当目标。长度相当的 clean-code 安慰剂在两模型未测到显著收益；不含命令/路径的通用部署提醒仍有收益。

换 harness 不应外推上述增益：Codex CLI 0.172.0 / 6.1 Sol 默认提示只有76/93完整配对，目标56.6%、同子集 standalone 59.6%（差−3.1pp CI [−12.3,+5.7]）；未跑 native Codex 的 P1/P2。只在对应的潜在交付差异确实存在时尝试[短线索](task-and-context.md#deployment-context-guidance)，统一方法对照仍应看独立验收、原任务保留、总资源/实际费用。来源：[原文 §5.4–5.5/表10–11](https://arxiv.org/pdf/2612.28863v2)、[S+ 精读](readings/twinenv-environment-adaptation.md)（一手受控试验，2026-12-28 核；本仓未重跑，非当前模型排名）。

<a id="navigation-substitution-evals"></a>

### 代码导航的收益分成少探索与少漏改，不能只数搜索命令

SWElsp 的300题 SWE Multilingual / Mini-SWE-Agent 四臂，V4-Flash 原生→只加导航→加 grep 符号→再加失败函数体的成功率70.7→65.7→67.7→71.0%，每成功模型估价 $0.131→0.166→0.135→0.103；GPT-5.5 为71.7→67.0→68.3→72.7%，$0.733→0.710→0.677→0.650。工具输出能替代重复搜索才有节省；OpenHands 同题 GPT-5.5 原生74.7%、SWElsp73.3%、Serena74.3%、AiderMap73.3%，每成功估价$0.895/0.748/1.206/1.160，不能把费用优势宣传成每种模型质量等效。比较的是当时宿主的默认集成、非现行 Codex/Claude 成果。

Foundational 的41跨仓真题、636次有判定运行（309/327），同 Claude Code 2.1.139 / Opus 5 high 加整套图+简报+工作区准备，按题平均全部隐藏验收通过44.7→52.9%，26个 TS/JS32.3→45.4%、15个 Python66.1→65.9%；每次请求167.5→130.5、模型成本$6.24→6.17、墙钟26.8→27.0分钟。首批12个基线缺共同结束检查；超请求限额3次（2/1）计资源但无判定，泄漏和 evaluator/额度失败另排除，非全尝试分母。图服务、准备成本不在模型账单。不是图单因素效果，也不是当前模型排名。

**导航的特有计量项：** 在[统一采用对照](#process-package-comparison)中，合计普通搜索、符号工具、Hook 注入的实际输入/输出及索引冷启动、外部服务代价；独立核已知调用者和真实消费者完整性。少 Bash 或总请求不代表省钱，少漏改也不代表更快。[两项对照完整精读](readings/symbol-navigation-and-cross-repo-scope.md)（一手论文/厂商报告，2026-12-28 核，未重跑）。

<a id="architecture-rule-factorial"></a>

### 短指令已经有效时，仍要测可执行规则的额外收益

ArchUnitTS 12-06 预注册 2×2，三 TS 项目、四核心模型、96条连续任务链共384票，四臂各96票：无架构规则6/96新增可见规则违例、精确短 prose 0/96、可执行测试0/96、两者并用0/96。**测试相对无规则 H1 成立**（24个链配对，差6.3pp、95%CI 2.1–10.4、Holm p=.032）；已有 prose 再加测试 H2 不支持更多收益，prose 对无规则为事后分析。强模型/清晰架构的基线可能极少失败，不把无检出差异说成等效。T/A 几何链配对比总 token 1.02 [0.94,1.12]、标价美元1.00 [0.93,1.07]、墙钟0.99 [0.90,1.09]，无可测差异非零成本承诺；行为验收非劣界限 −5pp，差−0.02pp、单侧下界−0.12pp。主实验+额外两臂 sweep 共480票，不是480件独立真实 issue。

可迁移的是区分规则内容与执行方式：同题比较必须给 prose 和检查同一条边界，不能让检查臂额外知道架构；用外部冻结规则核新增违例、独立行为测试核任务结果，同时测未编码边界和旧任务。既有短 prose 已过不证明要追加门禁，也不证明门禁无价值；[实际架构盲区与判据变更](maintenance.md#architecture-rule-boundary)。来源：[预注册原文](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/prereg-v1/01-preregistration/PREREGISTRATION.md)、[固定结果](https://github.com/LukasNiessen/ArchUnitTS-Agent-Study/blob/4e5594ee6a77066763acf833608ebbe334da0b68/data/derived/results.json)、[S+ 详细精读](readings/archunit-prose-vs-executable.md)（工具维护者自研，一手公开数据/报告静态核读，2026-12-28；本仓未重跑）。不把研究当当前模型排名或新默认。

<a id="9-高质量复审分清独有检出重复流量和严重度误判"></a>

### 高质量复审分清独有检出、重复流量和严重度误判

Dora 维护者对约 960 个受评审 PR 的部分发现做人审抽样：约 4% 明显错，纳入严重度夸大后约 15%；42% 的 findings 来自对已被审过的同一 commit 复审，并不意味着 42% 都是新阻断缺陷。这个外部反例与前面重复工具核查无净收益的客服基准不冲突：有不同独立视角才可能多抓错，而重复的陈旧 findings 仍造成噪声。另一方面，Doximity 的真实 CSV 导入复审提示为何严重度需带决策依据：迁移告警已有部署约定和另一个 bot 处理；内存风险查获准历史规模约26万用户、CSV约3MB，作者据此暂不阻断（不是峰值内存实测）；空行问题保留、Windows 行尾场景按实际用户范围不优先，规格措辞则仅作可选建议。四种处置不能统一学成「此类告警都忽略」。

**真实改动也有互补，但不能按改动数给模型排名。** takezou 12-28 回看能将评论与修补对应的八次并行评审，共96项实际代码改动；Codex、Claude、Gemini 分别关联37、43、64项，独有16、12、28项。按公布的归属数复算，从已有 Codex 的37项出发，两两并集为加 Claude 的68项或加 Gemini 的84项；三者共96项。Gemini 独有28项中作者判7项严重、13项未确认普通操作可触发，两类是否重叠未知。实际改代码不等于证实缺陷。这是选定记录的事后归属，Gemini 设置有变、未公开逐条记录或人力，不能当作移除某模型的反事实结果。来源：[作者12-28一手复盘](https://zenn.dev/takezou/articles/554f29b9e40463)（2027-01-02 核全文及归属复算，未重跑）。

**复审指标（沿用同题方法）：** 在固定真实 diff 上只改评审方式，记录独有可复现缺陷、重复发现、错报/严重度误判及实际修复结果。对需要业务现实判断的问题只在获准范围查相应事实或脱敏数据，而不升级成普遍禁令。仍无充分证据就保留供人决定，不把多份 review 总数当效果。

<a id="review-learning-disposition"></a>

**人工判断的反馈要保留为什么，不只学拒绝（待试）。** 复杂设计评审先让 Agent 按现有 ticket/提案重建意图及真实实现、边界与影响，人判断与产品优先级是否一致、具体风险是否值得更复杂方案、哪些意见真的要修。Doximity 作者建议同时分析采纳的发现、未采纳的条件与人工另外发现的遗漏：只学被拒意见会把尚需关注的真问题压掉。其沟通措辞 Skill 已自动归纳重复反馈，代码评审 Skill 的同类自动更新仍是计划；个人周审查20–30份对先前6.8份，任务组合、主动工时及独立质量分母未固定，且标题的大 PR 并非团队常态。把会长期改变决定的理由留在现有 Issue/ADR，若需改规则走[准入与实效](task-and-context.md#rule-admission-vs-effect)，不用每条意见自动触发更新。读者可按[普通缺陷评审与设计判断分路](../../09-review-and-quality.md#review-purpose)。

**一手依据（2026-12-25 核）：** [Dora 11/11 维护复盘](https://github.com/dora-rs/dora/blob/main/docs/blog/2026-11-11-maintaining-dora-with-agentic-engineering.md)（[S+ 精读](readings/dora-agentic-engineering.md)）；[Doximity 12/03 个人工程实践](https://technology.doximity.com/articles/how-i-stopped-dreading-9000-line-prs-and-remain-the-engineer)（A+，人审吞吐个人自报非对照；2026-12-29 重核实际处置和反馈学习边界）。相关：[验证器自身评估](runtime-verification.md#5-验收机制也需要独立评估从真实漏报和误报升级)。

Qiita 作者曾让 Antigravity 与 Codex 对一篇技术文章来回审查 196 次，实现方逐渐把已定特色当缺点删掉。用于开发的启发（未试）：评审也应获得冻结的产品意图，区分可证缺陷与改变既定目标的提议；复核原始证据后才采取意见，不以另一模型的强势表述替代人作出的决定。这是[个人写作案例](readings/qiita-harness-reality.md)，并未测编码质量变化（2026-12-26 核）。


<a id="foresight-review-regressions"></a>

### 提前发现潜在缺陷也要保住原任务

Foresight-SWE 选212个真实PR及其后续修复（35仓库），11模型平均完成原任务60.7%，同时避免后来缺陷14.8%；样本本就选有后续修复的案例，非所有PR缺陷率。五模型直接给后来问题、从PR2基线执行时91.23%解决 vs 原场景FRR19.91%（起点及指标不同，不是只换prompt）。三模型的原生自审均增加FRR却降低原任务完成率，GPT-5.6 Sol −14.62pp；Opus 一例处理了隐患却因额外清理破坏原验收。对复审增加的变更，核可观察风险的额外改善与原任务真实验收，不能只因找到问题多就接受。

**一手依据：** [Foresight-SWE §4、A.1](https://arxiv.org/html/2611.01181v1)、[公开评测源码 5c0f148](https://github.com/shaswatpatel123/Foresight-SWE/tree/5c0f148228e132fb6fb2ee12e57956386ff027c1)（2026-12-26 核；未复跑/未下载HF数据。论文估错误配对7.3%［4.2,12.4］，不罚不必要防御；非6.2/6.3模型对照）。

<a id="8-同一长期真实项目的纵向数据不等于模型或工作流的因果对照"></a>

<a id="6-同一长期真实项目的纵向数据不等于模型或工作流的因果对照"></a>

## 5. 同一长期真实项目的纵向数据，不等于模型或工作流的因果对照

Comunica 从 2024 年中起跟踪每个 main commit 的性能，实际每个 PR 对前后性能做检查。作者在 2026 下半年使用 Claude Code/Opus 5.5 云会话期间明显加快积压优化推进，自报相较 2024 年中 WatDiv 41 倍、BSBM 27 倍加速；上下半年所开 PR 从 16 到 271，最终合入比例 69%→91%，首次 CI 通过 50%→86%。这些是作者让 Claude 统计的历史记录，不是同模型、同题或同任务构成的对照。该团队也分别给出不同查询/数据集差异，提醒性能不是全局同倍提升。

更有用的是 611 次 CI 有 71 失败，其中 13 为本应 pre-commit 检测的单元失败，表明**已有检查若由执行者自行决定是否运行，仍可能缺席**。外部 CI 保留必跑入口；真实性能用固定数据/硬件和实际最终合入版本判断。用真实历史判断研发是否交付成果，而非将本案例前后时间段归因模型。

**一手来源（2026-12-25 核）：** [Comunica 维护者全文](https://www.rubensworks.net/blog/2026/12/18/agentic-engineering-open-source/)（A+）、[项目性能页面](https://comunica.dev/performance/)（公开说明 CI 不同 runner 会波动）、[v5.5 发布技术细节](https://comunica.dev/blog/2026-11-24-release_5_5/)（真实优化包括排序索引、typed arrays、merge join 与代价差异）。

<a id="search-budget-vs-workload"></a>

**同模型、同搜索预算，只能先说明各环境在这次搜索里找到了什么。** 分别列出起始版本、计时基准、实际成对输入和候选筛选规则。CompCert4Lean 给各环境相同的 24 活跃小时，但 Astra 两臂部分负载输入不同，结果都除以同一原版而非各自起点；编译获胜程序和让该程序运行是两个成本。Kimi 改用相同输入、同一新测基准后，Lean 候选在小负载更快，在所选 SPEC 输入却略慢。不能仅据一次搜索替读者决定迁移工具。[团队表 7 及附录 F](https://arxiv.org/pdf/2611.21084v1)（一手，2027-01-02 核）；[完整计算口径](readings/compcert-port-proof-boundary.md)。

<a id="fixed-real-input-differential"></a>

### 外部指标波动时，先以真实固定输入分离代码行为变化

Qiita 作者的竞赛程序评分掉约 150 分，却在 2,508 个相同真实回放决策状态上仅有一个前后选择不同，现场对手分布也明显偏移。固定已实际出现的输入对比能把行为差从环境波动中部分分开，但很少的选择差异也可能造成大损失，不能用此比例证明无退化。再核发生改变的具体输出是否符合事前验收，以及实场最终效果；不能以自造均衡样本替代真实使用场景。

**一手依据（2026-12-26 核）：** [Qiita 12-23](readings/qiita-harness-reality.md)（个人原始开发观察，未独立重放）。
