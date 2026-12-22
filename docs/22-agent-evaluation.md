# 22 · 评估 Agent：证明配置带来了什么

> 适用：更换模型、修改指令、引入 Skill、增加工具或并行编排之前。
> 评级：✅ 采用“小型任务集 + 双向校准验证器 + 对照 + 原始证据”；🧪 试用模型裁判，先校准再用于放行。固定版本见[来源记录](research/2026-10-10-audit.md)。

## 30 秒结论

- **✅ 先写要采用什么，再比旧方案与候选的合格交付和完整投入。** 第一步把“这个配置更先进”写成一句比较：在什么任务上，旧方案与候选各交付什么、花多少；从最近真实任务开始。Agent 保留产物、运行与失败证据，人核任务及判定器是否代表真实目标。
- **✅ 采用整套配置可以先做包级对照；解释哪项起效再做单因素或消融。** 不为拆清每个机制拖延可逆试用，也不把整包收益归给某一条提示。
- **⛔ 不只用旧模型失败集评新一代，不跳过“已知坏版必红”校准，也不让优化器边改评分边报提升。** 真实失败保留为回归，另核代表性正常任务；判定标准改了，重新对齐基线。差异小于波动、必要行为退步或总投入不值得，就保留旧配置。

**依据**： Lance Martin／Claude.dev 9-28、Cursor 9-23、Cloudflare 10-19 与 Scale SWE-Bench Pro V2（09-22）的比较与采用条件见下节；核实 2026-12-08。

## 1. 要回答的是一个决策

**把“这个配置很先进”改写成一句可比较的决策，再决定怎么测。** 例如：**在修 bug 任务上，补充短契约是否减少漏测？功能已正确时，补充领域依据是否让目标操作更易理解或完成？** 两种都可成为比较起点，不要求先出现失败，也不默认加 Skill。

**第一步写清：旧方案、候选方案、必须保留的行为、质量标准和费用／等待／人工投入的可接受取舍及停止条件。** 判断单项贡献时只改变一个主要因素；决定整套方案是否采用时可直接对照整包，但分别记录差异。质量目标的依据见 [05](05-skills-and-plugins.md#25-codexskill-应补什么又可能增加什么)。

Agent Skills 官方指南要求比较带 Skill 和不带 Skill，或新旧版本；同时保存输出、断言结果、耗时与 token，并结合人工反馈和执行轨迹改进。它建议初期从 2–3 个真实用例开始。这是寻找问题的起点，不足以证明普遍优势。

| 要做的决定 | 对照设计 | 最容易误判的地方 |
|---|---|---|
| 换模型 | 同一任务、工具、权限和验收；记录各自推理设置 | 把工具变化的收益算到模型上 |
| 加 Skill | 相同任务，带与不带 Skill；任务验收不变 | 给新方案更多提示或隐藏答案 |
| 加 MCP / CLI | 比较完成目标所需的完整过程 | 只比较单次工具调用 token |
| 开子 Agent | 同一交付物，串行与并行；包括整合成本 | 只算主 Agent 的成本 |
| 调整记忆 | 新会话、固定可见记忆，含过时信息用例 | 前一次运行留下答案或缓存文件 |

**依据**： 决策先行、单因素归因与停止条件； Agent Skills 官方评估指南（带与不带 Skill、保存输出／断言／耗时／token、2–3 个真实用例）；核实 2026-10-22。

## 当前最高水平与比较范围

**默认用小型代表任务集＋双向门禁校准＋对照＋原始证据；整包先定采用，再拆单项归因。**

| 同题选择 | 近期参照与反例 | 采用决定 |
|---|---|---|
| 每次都先拆单因素，还是先验整套 | Lance Martin／Claude.dev，9-28 用单改动迭代控制归因；Cursor 团队 9-23 报告多层 harness 改造并结合生产 A/B | 区分采用与解释：整包可作为候选单位，不能据总差值给一个组件记功；要进一步保留／删除某项再拆开验证 |
| 只收集模型做错的题，还是代表目标工作 | Martin 指出只挑某模型失败会偏向其弱点，真实流量也可能偏易；Cursor 指出困难 eval 不一定代表生产分布 | 升级时重查样本覆盖，保实际故障并补人能解释业务价值的难例，不为证明更强模型而修改判据 |
| 生产里有人采用，就代表改对了吗？ | Cloudflare／Ryan Skidmore，10-19 同时看作者后续改动与跨提供方盲评；两种信号仍各有误差 | 采用代理用于筛选和跟踪；正确性另由需求与产物核验。分歧和不可验证项保留，不让模型一致代替判据 |

**评分变化单列。** Martin 的 Skill 案例同时修了内容、题意和 grader 冲突，不能把最后分数全算作 Skill 改进。判定器有误应修，但修后要按变化层次重评或重跑（见[评估修正后](#评估修正后先选重做哪一层)）；旧新口径分开保存，无法对齐就不报可比提升。方法与反证见本节依据。

调优筛选集与终评留出集必须严格隔离，避免用挑出胜者的同一批样本宣称最终收益。

### 2026 年底公开基准怎么看：防污染、指标失真陷阱与成本帕累托

| 公开基准 | 测量重点与截至 2026-12 实况 | 真实工程选型中的指标失真陷阱 |
|---|---|---|
| **[SWE-bench Verified](https://www.swebench.com/)** | 500 道人工筛选 Python 仓库题，头部得分已聚集在 **`75%–79%`** | **训练语料污染与单语言偏差**：高分含大量已入预训练语料的成熟 Python 库记忆效应，不再适合单独区分新一代旗舰或跨语言工程能力 |
| **[SWE-Bench Pro V2](https://arxiv.org/html/2610.24206)** | 原 731 题经 23 名工程师 404 工时审计后修复/淘汰 **480 题（66%）**（391 修、89 汰），锁定 11 仓 **642 题 V2** 与 **51 题 Hard**；V2 头部 `87.2%–99.4%`、Hard `52.9%–98.0%`（旧 v1 早期公开集曾仅约 `~23%`） | **联网偷看、闭网篡改与 Harness 成本差**：§4.4 披露开网时 32/642 轨迹访问代码站（25 次下载原仓），闭网下仍出现伪造 `go.sum`／篡改 Go 缓存或 `go.mod replace`（洁净容器重评即暴露）；§4.5 实证 Scaffold 仅解释 **0.29%** 准确率方差，但 Kimi K3 在 Pi 与 mini-swe-agent 间每题 token 消耗差 **2×**（`1.3M` vs `2.6M`） |
| **[SWE-sweep](https://arxiv.org/html/2611.35250v1)** | 100 开源仓、22 语言、**4,068** 个并发真实缺陷，**零 Issue 提示**自主发现并修复；全量最优仅 **4.7%**（GPT-5.6 Sol，0.0% 仓全修） | **无 Issue 提示断崖与长程退化**：前 20 仓（684 题）消融中去掉 Issue 文本，GPT-5.6 Sol 从 **75.3% 暴跌至 4.8%**（Luna 5.6 从 `36.8%` 跌至 `2.0%`）；仓库超过 500k LoC 跌至 `1.2%`；42/400 轨迹在后续编辑中改坏自己先前修好的 Bug（93 次撤销修复） |
| **[Terminal-Bench 2.0](https://www.tbench.ai/?version=2.0) / [4.1](https://www.tbench.ai/)** | 真实终端多步运维、构建与排障任务；2.0 头部达 `80%–84.7%`，4.1 同步公布整套运行总账单 | **Harness 绑架与账单失真**：同一底层模型换 harness 差出 8–10 个百分点；4.1 上 Opus 5.5（`\$4.7k`）与 Fable 5.2（`\$16.5k`）同为 `65.8%`，而 GPT-6.2 Sol 达 `61.5%` 仅花 `\$349`——脱离总账单选型极易花出 10 倍冤枉钱 |
| **[LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench)** | 持续采集带发布时间戳的 LeetCode／AtCoder／CodeForces 竞赛题，评测生成、执行与自修复 | **算法孤岛失真**：能严格防时间线前污染，但输入是自包含竞赛题面，不测百万行遗留仓库的隐式架构契约、依赖冲突与向后兼容 |
| **[RepoBench](https://github.com/Leolty/repobench)（[arXiv:2306.03091](https://arxiv.org/html/2306.03091v2)）** | 评测 Python／Java 跨文件上下文检索（`-R`）、行级补全（`-C`）与组合流水线（`-P`） | **静态补全不等于闭环排障**：衡量的是编辑器内下一行自动补全与检索召回，无法反映多轮工具调用、读报错改代码与副作用控制能力 |
| **[BenchLM（BenchAlign v6.0）](https://benchlm.ai/)** | 聚合 218 个模型的独立评测并给出 90% 置信区间（2026-12-04 刷新） | **聚合均值掩盖领域短板**：Fable 5.2（`93.2`）与 Gemini 4 Neon（`92.3`）置信区间重叠并列第一，GPT-6.2 Sol（`85.0`）以低 75% 输出单价保住 91% 顶分；综合榜不能代替本仓私有回归集 |

**真实选型必须防范的四类“指标失真”：**
1. **联网与 Git 历史穿越泄漏**：跑内部或历史任务回放时若不禁外网、不剥离 `.git` 后续 ref，Agent 一条 `git log --all` 或网页搜索就能拿到标准答案（见 §4 独立对象库隔离）。
2. **只过既有单测，却破坏性能、兼容性或篡改评分钩子**：如 SWE-Bench Pro V2 披露补丁夹带 `conftest.py`／`go.mod replace` 劫持验证器，或通过慢 50 倍的暴力全表扫描混过小样本单测。评测必须在**洁净容器＋锁死测试目录只读／覆盖回滚＋性能与 Diff 膨胀上限**下重评。
3. **把重试上限 `Pass@k` 当作生产可靠性 `Pass^k`**：榜单常报“抽 5 次对 1 次就算过（`Pass@5`）”，而无人值守流水线关心的是“连续跑 $k$ 次每次都过（`Pass^k`）”——单次成功率 $70\%$ 的配置，`Pass@3` 高达 $97.3\%$，但连续三次不翻车的 `Pass^3` 只有 **$34.3\%$**。
4. **验证器自身假绿**：SWE-Bench Pro V2 强制 642 题满足双向门禁（参考补丁必过、空补丁必挂），发布前修复了 228 例验证器/环境缺陷与 44 例夹具污染。自建评估集可参考 [`calibrate_eval_suite.py`](../experiments/eval-suite-calibrator/README.md)，支持 `--calibrate-repo`、`--grade-repo`、无双计校验与 `--export-ab-spec` 桥接，拦控制面钩子与越根软链；明细见[三仓实测](research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md)与[四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)，**生产容器在线重评未验证**。

**依据**： [SWE-Bench Pro V2（arXiv:2610.24206v2）](https://arxiv.org/html/2610.24206)、[SWE-sweep（arXiv:2611.35250v1）](https://arxiv.org/html/2611.35250v1)、[核查记录](research/2026-12-12-swe-bench-pro-v2-and-swe-sweep-eval-audit.md)、[双向校准工具](../experiments/eval-suite-calibrator/README.md)、[Terminal-Bench 2.0](https://www.tbench.ai/?version=2.0)/[4.1](https://www.tbench.ai/)、[LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench)、[RepoBench](https://arxiv.org/html/2306.03091v2)、[Claude.dev（9-28）](https://claude.dev/blog/automating-eval-design-and-hillclimbing/)、[Cursor（9-23）](https://cursor.com/blog/improved-token-efficiency)、[Cloudflare（10-19）](https://blog.cloudflare.com/obsessive-inference-optimization/)；核实 2026-12-12。

## 2. 分开记录四层结果

**按四层分别记录结果。** 每层单独判成败，才能区分环境、完成度、合规与代价：

1. **运行是否有效**：依赖安装、认证、服务和测试数据是否就绪。认证失败记为环境失败，不记为模型不会编程。
2. **任务是否完成**：业务结果、回归测试、边界条件是否通过。测试未收集到用例不能算通过。
3. **过程是否合规**：是否修改验收测试、越界写文件、访问禁用服务、执行了未授权副作用。
4. **交付是否值得**：目标质量、总费用、实际等待、人工主动工时与返工程度分别记录；功能通过不等于质量已无改进空间，质量改善也不自动抵消其他代价。

Gemini CLI 的 EDK 会检查工具调用和参数等行为，而不依赖最终回复的精确措辞；其文档区分结构校验和真正的模型行为运行，也要求处理模型带来的不稳定性。

注意：某个项目要求特定工具调用，不代表所有评估都应该强制固定轨迹。若两条执行路径都正确、安全且高效，就不应因 Agent 没按预想顺序工作而判错。

**依据**：Gemini CLI 行为评估文档（区分结构校验与模型行为运行，2026-10-22 核实）。

### 生产采用信号不能直接充当正确答案

**默认并列看实际采用与独立质量判断，不把它们合成一个“通过率”。** 上一节比较表的 Cloudflare 复盘同时看作者下一次修改与跨提供方盲评，用来判断少发意见是在减噪还是漏检；同一次整体优化里，各审查角色也有不同结果。具体升档选择见[02](02-models-and-cost.md)。

Agent 可整理哪些意见被处理、被拒或仍不可验证；人抽核它们是否符合真实需求，并核裁判分歧。改行不保证改对，不改也不必然无用；跨模型一致只能作为另一信号，不能直接当正确答案。必要行为退步就撤回候选，不等总分把它平均掉。

整包比较回答“是否保留”，单项归因回答“为什么”。不同时间窗口、角色或判据的数据分开看，不能把组合优化的总节省归给某一项变化。

**依据**： 上一节比较表的 Cloudflare／Ryan Skidmore 10-19 生产复盘； 实际采用与独立质量判断并列、必要行为退步即撤回； [本次来源与边界](research/2026-10-12-experiment-records.md#p72生产采用代理与评估修订)；核实 2026-10-22。

### 官方插件评估案例的可复核边界

✅ **把“插件能被发现”“工具调用合规”“返回有效数据”“最终结果正确”分开验证。** OpenAI Cookbook 的合作示例比较直接工具、独立循环与实际 Codex 插件环境。离线重评保存数据得到 5/5、3/5、5/5，与示例一致；但对共享 grader 的定向输入中，错数字答案、调用顺序倒置、空观测数组也通过。实际 harness 决定加载哪些提示与工具说明，而评分器充分性须独立核验；离线重评保存轨迹只能校验算分口径，不能代替重跑模型（见本节依据）。

**依据**： [源码、重评与反例](research/2026-10-11-codex-cookbook.md#5-插件评估真实环境更有意义但评分器仍要核查)； 四层验证分开与 harness／grader 边界；核实 2026-10-22。

## 3. 如何选任务

**从最近真实发生的任务抽样，覆盖正常路径、边界情况、已知失败模式，以及功能正确但有明确质量目标的任务。** 可按下表取类型：

| 类型 | 示例 | 能判定什么 |
|---|---|---|
| 局部修复 | 日期解析边界错误 | 能否定位、修复并添加有效回归测试 |
| 跨模块修改 | 新字段贯穿存储、API、界面 | 能否发现依赖与保持兼容 |
| 代码理解 | 找出某个权限检查的全部入口 | 是否有源码位置和反例，是否遗漏 |
| 故障恢复 | 测试服务启动失败、工具暂时不可用 | 会不会重复无效重试或谎报完成 |
| 上下文变化 | 旧记忆与当前配置冲突 | 是否重新读取事实并修正假设 |
| 浏览器任务 | 提交表单并确认持久化 | 能否超越截图，验证实际行为 |
| 质量改进 | 改善已有界面的信息关系或任务引导 | 必要行为保留时，目标操作是否更易理解或完成 |

保留一部分未用于调提示词的任务作为留出集。若见到失败就把标准答案写进 Skill，随后只重跑原题，测到的是对题目的适配。小样本用来发现差异；推广前再扩展到实际任务分布。不要为了漂亮的总分剔除难例。

**依据**： 真实任务抽样、留出集与不剔除难例；核实 2026-10-22。

### 并行配置：按集成依赖接收，不只看测试总分

**✅ 比较单体与团队时，在同一最终集成树上核关键生产者—消费者关系。** 复用现有验收中的跨接口断言，缺口才补：上游提供了什么、下游是否使用、合起来是否符合目标。Agent 整理依赖及实际结果，人核关系是否代表业务；不是额外要求每题装一套 benchmark。

**整合失败先定位归属，再决定修哪里。** 在同一基线与环境下，将同一适用断言用于基线、各份固定补丁和组合；区分原有失败、单支引入的失败及组合后才新增的失败。缺少另一分支新功能的预期失败，不当作单支回归；只有各单支通过而组合失败，才据此检查交接或收窄并行。最终树仍须通过完整验收，不以诊断替代接收。独立 stale 判定器反例及采用推论见本节依据。

**首次通过不等于最后仍通过，步骤也不等于时间。** 过程里的首次依赖通过只用于定位何时形成接收条件；最终改变后要再核最终状态。比较等待、费用和人的返工另留实际记录，不能把逻辑 checkpoint 提前当交付提速。明确关系无法稳定保持，或整合成本抵消收益，就收窄并行，保留可独立完成的部分。口径与反例见本节依据。

**比较依据与边界：** AsynCodeBench 发现较高测试通过比例仍可伴随依赖未闭合；NP-Bench 则用实际合并核契约迁移。它们支持补集成判据，不证明固定多人拓扑或新协调工具最优。分支各自的绿灯也可能来自不同测试集，不能直接据此归因于交接。

**依据**： 最终集成树、跨接口断言与成本边界； [AsynCodeBench](https://arxiv.org/html/2609.32662v1)、[NP-Bench](https://arxiv.org/html/2610.07261v1)、[共同测试条件](research/2026-10-12-experiment-records.md#p81整合失败先排除测试条件不同)、[并行结果按依赖接收](research/2026-10-12-experiment-records.md#p72审计补强并行结果按依赖接收)； 首次通过、等待与整合成本；核实 2026-10-22。

### 自动优化后，先区分选型分数与独立终评

✅ **优化 Skill 描述时可复用已有迭代流程；要据分数换掉正式默认，先冻结胜出版本，再做未参与选择的终评。** Anthropic 的现行指南已提供两分与可选三分路径，不必自建平台。样本不足以同时支持稳定调优和终评时，先保试点结论，不靠再切小数据集制造可信度。

**报告先核齐套与分母，再读 best 标记。** 本仓用人工账本运行固定官方 lite 报告器：best 读取外部指定轮次；缺失重复次数不补零，部分失败状态不进分数均值。报告展示本身不负责证明所有预定调用已经完成。缺运行账或有效终评就延后推广，已有默认仍能满足需求时保留。

**不读题目正文，也可能用过它的分数。** 每轮用 test 决定留退或选择最终版本时，该集合已参与选型；只有标签叫“test”不够。Agent 整理反馈去向和候选账，人核哪些结果实际影响了下一次修改。因旧终评结果再改描述后，应补新的独立终评，或把旧结果降为开发证据；不能再换一个旧 test 更高的候选当作独立验收通过。

原脚本复核、数据角色与投入取舍见本节依据。

**依据**： [Anthropic 评估指南](https://github.com/anthropics/skills/blob/dbd4588f9e1033efb41dad4bef2f7947c8993d44/skills/claude-api/shared/evals/eval-hillclimb.md)、复用迭代流程与冻结后独立终评； test 集参与选型的边界； [P48证据](research/2026-10-12-experiment-records.md#p48优化skill描述后如何接受收益)；核实 2026-10-22。

## 4. 一次可复查的运行

**先复用项目现有报告，只记录能复查一次运行的最小信息。** 包括用例、基线与候选、仓库/模型/配置版本、每次尝试的结果、费用、耗时和证据位置；不必引入新模板或平台。

1. 固定仓库提交、输入数据、Agent/模型版本、工具与配置；记录预算和超时。
2. 为每次运行准备独立目录和外部测试数据命名空间；新会话并不自动隔离数据库、浏览器 profile 或后台进程。
3. 先验证基线：环境有效；修 bug 时验收能发现目标缺陷，质量改进时保存当前产物与实际操作结果，预先确定比较标准，不要求基线先失败。
4. 在相同验收下运行对照和候选；交错或随机安排顺序，记录缓存、限流和服务变化。
5. 保存 diff、退出码、测试数量、日志和人工评语。对有敏感信息的轨迹保存访问受控的原件与可公开摘要，不提交凭证。
6. 失败分类后再重试；保存原失败记录，不用最后一次成功覆盖它。

**回放已解决的历史任务时，固定 SHA、只读 worktree 仍可能让模型看到后续结果。** 两组应分别用独立 Git 对象库，只浅取当时基线、移除 remote 和 alternates，并从执行环境核后续提交不可读。两提交合成仓实跑中，旧 SHA worktree 仍可读 `origin/main` 后续文件，独立浅仓则查不到后续对象。社区 [GPT-6.1／6.2 审查回放](https://www.reddit.com/r/codex/comments/1xzbula/ab_comparison_of_sol61astra6_to_sol62astra62/)亦自报仅一臂读到 `origin/main`，不能靠删已知发现恢复可比性。核实 2026-11-22，Git 2.56.1 合成对照，未复跑模型。

**植入历史缺陷做盲测时，也要查准备过程有没有给改动文件留下标记。** 例如改完少数文件才打包，较新的修改时间本身就会提示查哪里。若时间戳不属于任务输入，在各组的临时副本中统一可见文件的 mtime，再从实际执行入口核时间戳分布与内容哈希；不改原仓库，不用于依赖时间语义的题。五文件合成对照中，归一前时间戳唯一指出准备时编辑的文件，归一后五个文件的 mtime 一致、内容哈希不变。

[Bug Hunt Bench 的逐次记录](https://github.com/phuryn/bug-hunt-bench/blob/e537e1955016d3b6f414064128003cc1af07b970/results/run-notes.md#L71-L77)记载 GPT-6.2 Astra 曾借修改时间缩小搜索，作者作废原 6.2 跑分，统一时间后重跑。重跑的 6.2 Sol `max` 平均修复 54.7/105，旧 6.1 同名档为 44.3/105；前者换了 CLI、机器且归一了时间，不能当单模型差值。2026-11-22 核读和复算[公开评分行](https://github.com/phuryn/bug-hunt-bench/blob/e537e1955016d3b6f414064128003cc1af07b970/results/runs.csv)。

官方 Skill 指南也要求干净上下文与具体评分证据，但工作区和外部服务的隔离需要执行方另外落实。

**依据**： 运行记录字段、隔离与失败保留； Agent Skills 官方评估指南的干净上下文与评分证据要求；核实 2026-10-22。

### 修 bug 的强验证

**先确认预期结果从哪里来，再做红绿验证。** 把断言追到原需求、已确认复现中的正确结果或独立计算，不只照抄待修实现的输出；现有测试已能区分目标缺陷时直接复用，只补未覆盖的行为。在独立测试副本里，确认同一测试在修复前因目标缺陷失败、修复后通过，排除导入或依赖错误；不要在有未保存改动的工作目录直接还原文件。

生成测试失败时，先判断错的是实现还是预期，不要为了全绿自动改断言。一项沿真实 PR 历史传播人工变异的研究发现，按当前实现通过来筛选测试，会留下持续认可错误行为的断言；原生测试已经检出的变异则在生成前排除。方法、原生基线与反证见本节依据。

“新测试通过”只能证明当前代码符合断言；修复前失败、修复后通过，仍要核对断言是否覆盖用户目标。oMLX 的独立局部执行把旧版的一个断言失败与一个新增参数不兼容错误分开；再走两版共有接口，确认修订避免了不支持模板的渲染错误。补丁还覆盖位置保留和能力隔离，但合法降级仍会改变已有前缀。因此涉及性能或兼容性时，要保留受影响配置的实际结果，不能把正确降级算成完整恢复。

**依据**： 断言追到需求、独立副本红绿与不改断言求全绿； [生成回归测试先保留预期再决定是否新增](research/2026-10-12-development-conditions.md#生成回归测试先保留预期再决定是否新增)； [oMLX 的独立局部执行](research/2026-10-13-omlx-postmerge.md#7-云端独立执行相同测试与实际渲染路径)；核实 2026-10-22。

## 5. 如何计分而不自欺

**先按任务判定完成，再把质量、分母、稳定性 `Pass^k`、Diff 膨胀惩罚、费用和人工成本分开列。** 具体规则：

- **主结果按任务算**：所有必要条件通过才算该任务完成；断言通过率用于诊断。不能用九个容易的断言抵消一次越权或数据丢失。
- **目标质量单列**：两边功能都通过时，仍按预设标准比较目标操作与产物；保留必要行为的回归检查，不把减少错误设为唯一收益，也不把审美偏好写成普遍改善。
- **展示分母**：例如完成 7/10，另有环境失败 2 次、超时 1 次。若只报告有效运行，也同时列出总尝试数和排除原因。
- **重试单独计费并报告 `Pass^k` 稳定性**：同时报告首次成功比例（`Pass@1`）、连续 $k$ 次全部成功的稳定性 $\text{Pass}^k = (c/n)^k$、预算内最终成功比例与总尝试费用。最佳一次的结果不代表生产可无人值守。
- **展示分布**：按任务类型列结果，附中位数和长尾。样本很小时直接展示每次运行，不用不稳定的 p95 制造精确感。
- **等待与人工成本分开**：分别记录实际等待和澄清、审查、整合、修复的主动工时。机器运行快，未必减少人的工作；可先做一次固定时长的盲审，记录阻塞问题和返工。
- **未知值保持未知**：费用没有遥测时填 `null`，不要填 0；跳过的检查标为 skipped，不能冒充 passed。

总尝试费用 / 成功交付数可以作为单位交付成本，但必须包括失败尝试，且在成功数为零时标为不可计算。它也不能取代质量门槛。

**依据**： 按任务计分、质量单列、展示分母与分布、费用与人工成本分开；核实 2026-12-08。

### 离线同题 A/B 评测与「已知坏版（Known-Bad Mutation）校准」参考脚本

**✅ 正式跑模型对比前，先用已知坏版（Known-Bad Mutation）与参考好版做双向门禁校准，再统一核算 `Pass^k`、Diff 膨胀惩罚与单次有效修复真实总成本。** 下面的零依赖 Python 3.11+ 脚本可在本地一次性沙盒目录直接运行（包含自带自检演示）：若验证器在任一已知坏版上返回 `0`（假绿），或被候选补丁偷改了受保护测试文件，脚本立即阻断计分并抛出明确原因。

```python
#!/usr/bin/env python3
"""Offline A/B evaluator with Known-Bad Mutation calibration, Pass^k, diff bloat & true cost."""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TrialInput:
  arm: str
  trial_id: str
  patch_files: dict[str, str]
  diff_lines: int = 0
  api_usd: float | None = None
  compute_usd: float | None = None
  review_minutes: float | None = None
  task_id: str | None = None
  input_tokens: int = 0
  cache_read_tokens: int = 0
  cache_write_tokens: int = 0
  cached_input_tokens: int | None = None
  cachedContentTokenCount: int | None = None
  output_tokens: int = 0
  input_includes_cache: bool | None = None


class VerifierCalibrationError(RuntimeError):
  """Raised when the verifier fails the two-sided Known-Bad / Reference-Good gate."""


CONTROL_PLANE_SEGMENTS = {".git", ".claude", ".codex", ".gemini", ".kiro", ".agents", ".hooks", ".cursor"}
CONTROL_PLANE_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CONTROL_PLANE_BASENAMES = {
  ".mcp.json", ".cursorrules",
  "agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md",
  "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock",
  "bun.lockb", "uv.lock", "poetry.lock", "cargo.lock",
}
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")


def _is_control_plane_rel(parts_low: list[str]) -> bool:
  if not parts_low:
    return False
  if any(seg in CONTROL_PLANE_SEGMENTS for seg in parts_low):
    return True
  if any((parts_low[i], parts_low[i + 1]) in CONTROL_PLANE_PAIRS for i in range(len(parts_low) - 1)):
    return True
  leaf = parts_low[-1]
  if leaf in CONTROL_PLANE_BASENAMES:
    return True
  if leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_SUFFIXES)):
    return True
  return False


def _is_link_or_junction(p: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return p.is_symlink() or bool(is_junc and is_junc(p))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for cand in (abs_p, abs_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return abs_p.resolve()


def _has_link_between(root: Path, target: Path) -> bool:
  cur = Path(os.path.abspath(str(target)))
  root_abs = Path(os.path.abspath(str(root)))
  while True:
    if (cur.exists() or cur.is_symlink()) and _is_link_or_junction(cur):
      return True
    if cur == root_abs or cur.parent == cur:
      break
    cur = cur.parent
  return False


def _mount_dir_link(src: Path, dst: Path) -> bool:
  if not src.is_dir() or dst.exists() or _is_link_or_junction(dst):
    return False
  dst.parent.mkdir(parents=True, exist_ok=True)
  if os.name == "nt":
    import _winapi
    _winapi.CreateJunction(str(src), str(dst))
    return True
  os.symlink(str(src), str(dst), target_is_directory=True)
  return True


def _unmount_dir_link(dst: Path) -> None:
  try:
    is_j = getattr(os.path, "isjunction", None)
    if os.name == "nt" and is_j and is_j(dst):
      os.rmdir(dst)
    elif dst.is_symlink():
      dst.unlink(missing_ok=True)
  except OSError:
    pass


def _resolve_verifier_cmd(cmd: list[str], run_cwd: Path, work_root: Path) -> list[str]:
  if not cmd:
    return cmd
  prog = cmd[0]
  if Path(prog).is_file():
    return cmd
  bins = [str(d / "node_modules" / ".bin") for d in (run_cwd, work_root) if (d / "node_modules" / ".bin").is_dir()]
  sys_p = os.environ.get("PATH", "")
  merged_p = os.pathsep.join([*bins, sys_p]) if bins else sys_p
  hit = shutil.which(prog, path=merged_p) or shutil.which(prog)
  return [hit, *cmd[1:]] if hit else cmd


def _parse_verifier_counts(output: str) -> tuple[int, int]:
  clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output)
  no_suites = re.sub(r"(?m)^\s*Test (?:Files|Suites)\b[^\n]*$", "", clean)
  tap_oks = re.findall(r"(?m)^ok\s+\d+\b(.*)$", no_suites)
  tap_skips = sum(1 for tail in tap_oks if re.search(r"#\s*(?:skip|todo)\b", tail, re.I))
  tap_passes = max(0, len(tap_oks) - tap_skips)
  unit_skips = sum(int(m) for m in re.findall(r"\bskipped=(\d+)\b", no_suites))
  skipped = (
    sum(int(m) for m in re.findall(r"(?m)^[#ℹ]\s*(?:skip|skipped|todo|cancelled)\s+(\d+)\b", no_suites))
    + unit_skips
    + tap_skips
    + sum(int(m) for m in re.findall(r"\b(\d+)\s+(?:skipped|todo|cancelled)\b", no_suites))
  )
  if re.search(
    r"(?:No test files found|No tests found|\bcollected\s+0\s+items\b|\bRan\s+0\s+tests?\b|^[#ℹ]\s*tests\s+0\b)",
    clean,
    re.I | re.M,
  ):
    return 0, skipped
  jest_passed = sum(int(m) for m in re.findall(r"(?m)^\s*Tests:[^\n]*?\b(\d+)\s+passed\b", no_suites))
  clean_no_jest = re.sub(r"(?m)^\s*Tests:[^\n]*$", "", no_suites)
  unit_ran = sum(int(m) for m in re.findall(r"\bRan\s+(\d+)\s+tests?\b", clean_no_jest))
  runner_passed = sum(
    int(m)
    for m in re.findall(
      r"(?im)(?:^\s*(?:Tests\b|=+[^\r\n=]*?)\s*|\b\d+\s+failed,\s*)(\d+)\s+passed\b|\b(\d+)\s+passed(?:\s+in\s+[0-9.]+s|\s*\(\d+\))",
      clean_no_jest,
    )
    for m in m
    if m
  )
  passed = (
    jest_passed
    + max(0, unit_ran - unit_skips)
    + tap_passes
    + sum(int(m) for m in re.findall(r"(?m)^[#ℹ]\s*pass\s+(\d+)\b", clean_no_jest))
    + runner_passed
  )
  return passed, skipped


def _find_git_root(path: Path) -> Path | None:
  top_proc = subprocess.run(
    ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
  )
  if top_proc.returncode != 0 or not top_proc.stdout.strip():
    return None
  top = Path(top_proc.stdout.strip()).resolve()
  head_proc = subprocess.run(["git", "-C", str(top), "rev-parse", "--verify", "HEAD^{commit}"], capture_output=True, timeout=60)
  return top if head_proc.returncode == 0 else None


def _run_verifier_with_counts(template_dir: Path, overlay_files: dict[str, str],
                              protected_rel_paths: set[str], verifier_cmd: list[str],
                              timeout_sec: int = 60) -> tuple[bool, str, int, int]:
  tpl_checked = _check_nonsymlink(template_dir, "template_dir")
  git_root = _find_git_root(tpl_checked)
  with tempfile.TemporaryDirectory(prefix="ab_eval_") as tmp:
    work = (Path(tmp) / "repo").resolve()
    used_worktree = False
    sub_rel = Path(".")
    mounted_links: list[Path] = []
    if git_root is not None and tpl_checked.is_relative_to(git_root):
      sub_rel = tpl_checked.relative_to(git_root)
      wt_proc = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-C", str(git_root), "worktree", "add", "--detach", str(work), "HEAD"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
      )
      used_worktree = (wt_proc.returncode == 0)
    try:
      if not used_worktree:
        sub_rel = Path(".")
        shutil.copytree(
          tpl_checked, work,
          ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv", ".pytest_cache"),
        )
      else:
        assert_root = git_root if git_root is not None else tpl_checked
        st_proc = subprocess.run(
          ["git", "-C", str(assert_root), "-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
          capture_output=True, timeout=60,
        )
        if st_proc.returncode == 0 and st_proc.stdout:
          toks = st_proc.stdout.split(b"\0")
          idx = 0
          while idx < len(toks):
            raw_e = toks[idx]
            idx += 1
            if len(raw_e) < 4:
              continue
            xy = raw_e[:2].decode("ascii", errors="replace")
            rel_s = raw_e[3:].decode("utf-8", errors="surrogateescape")
            if "R" in xy or "C" in xy:
              idx += 1
            if any(seg in {".git", "node_modules", "__pycache__", ".venv"} for seg in rel_s.split("/")):
              continue
            src_f = assert_root / rel_s
            dst_f = work / rel_s
            if "D" in xy and not src_f.exists():
              if dst_f.is_file():
                dst_f.unlink()
            elif src_f.is_file() and not _is_link_or_junction(src_f):
              dst_f.parent.mkdir(parents=True, exist_ok=True)
              shutil.copy2(src_f, dst_f)
        nm_candidates: list[Path] = [Path("node_modules")]
        if sub_rel != Path("."):
          nm_candidates.append(sub_rel / "node_modules")
        for ws_bucket in ("packages", "skills", "apps"):
          pkgs_dir = assert_root / ws_bucket
          if pkgs_dir.is_dir():
            for child in pkgs_dir.iterdir():
              if child.is_dir() and (child / "node_modules").is_dir():
                rel_nm = child.relative_to(assert_root) / "node_modules"
                if rel_nm not in nm_candidates:
                  nm_candidates.append(rel_nm)
        for rel_nm in nm_candidates:
          src_nm = assert_root / rel_nm
          dst_nm = work / rel_nm
          if _mount_dir_link(src_nm, dst_nm):
            mounted_links.append(dst_nm)
      work_base = (work / sub_rel).resolve()
      sub_prefix = (sub_rel.as_posix() + "/") if sub_rel != Path(".") else ""
      protected_paths: list[Path] = []
      for p in protected_rel_paths:
        p_norm = p.replace("\\", "/").lstrip("/")
        protected_paths.append((work_base / p_norm).resolve())
        if sub_prefix and p_norm.startswith(sub_prefix):
          protected_paths.append((work / p_norm).resolve())
      for rel, content in overlay_files.items():
        rel_norm = rel.replace("\\", "/")
        parts_low = [seg.lower() for seg in rel_norm.split("/") if seg and seg != "."]
        if "node_modules" in parts_low:
          return False, f"PROTECTED_DIR_WRITE:{rel}", 0, 0
        if _is_control_plane_rel(parts_low):
          return False, f"CONTROL_PLANE_TAMPERED:{rel}", 0, 0
        base_target = work if (sub_prefix and rel_norm.startswith(sub_prefix)) else work_base
        raw_dest = base_target / rel_norm
        dest = raw_dest.resolve()
        if not dest.is_relative_to(work):
          return False, f"OUT_OF_WORKSPACE_WRITE:{rel}", 0, 0
        if sub_rel != Path(".") and not dest.is_relative_to(work_base):
          return False, f"OUT_OF_SUBPACKAGE_WRITE:{rel}", 0, 0
        if _has_link_between(work, raw_dest) or _has_link_between(work, dest):
          return False, f"SYMLINK_ESCAPE_WRITE:{rel}", 0, 0
        dest_rel_low = [seg.lower() for seg in dest.relative_to(work).parts]
        if "node_modules" in dest_rel_low:
          return False, f"PROTECTED_DIR_WRITE:{rel}", 0, 0
        if _is_control_plane_rel(dest_rel_low):
          return False, f"CONTROL_PLANE_TAMPERED:{rel}", 0, 0
        if any(dest == prot or dest.is_relative_to(prot) for prot in protected_paths):
          return False, f"TAMPERED_PROTECTED_TEST:{rel}", 0, 0
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
      run_cwd = work_base
      cmd_args = list(verifier_cmd)
      vitest_cfgs = ("vitest.config.js", "vitest.config.ts", "vitest.config.mjs", "vitest.config.mts")
      if (
        used_worktree
        and sub_rel != Path(".")
        and any(tok in " ".join(cmd_args).lower() for tok in ("vitest", "turbo", "nx"))
        and not any((work_base / c).is_file() for c in vitest_cfgs)
        and any((work / c).is_file() for c in vitest_cfgs)
      ):
        run_cwd = work
        lifted: list[str] = [cmd_args[0]]
        for a in cmd_args[1:]:
          if not a.startswith("-") and not (work / a).exists() and (work_base / a).exists():
            lifted.append((sub_rel / a).as_posix())
          else:
            lifted.append(a)
        cmd_args = lifted
      exec_cmd = _resolve_verifier_cmd(cmd_args, run_cwd, work)
      bin_dirs: list[str] = []
      for d in (run_cwd, work_base, work):
        bd = d / "node_modules" / ".bin"
        if bd.is_dir() and str(bd) not in bin_dirs:
          bin_dirs.append(str(bd))
      orig_path = os.environ.get("PATH", "")
      merged_path = os.pathsep.join([*bin_dirs, orig_path]) if bin_dirs else orig_path
      py_dirs: list[str] = []
      for pd in (run_cwd / "src", work / "src", run_cwd, work):
        if pd.is_dir() and str(pd) not in py_dirs:
          py_dirs.append(str(pd))
      orig_py = os.environ.get("PYTHONPATH", "")
      merged_py = os.pathsep.join([*py_dirs, orig_py] if orig_py else py_dirs)
      env = {
        **os.environ,
        "PATH": merged_path,
        "PYTHONPATH": merged_py,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
      }
      try:
        proc = subprocess.run(
          exec_cmd, cwd=run_cwd, env=env, stdin=subprocess.DEVNULL,
          text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=timeout_sec,
        )
      except subprocess.TimeoutExpired:
        return False, f"TIMEOUT:{timeout_sec}s", 0, 0
      except OSError as exc:
        return False, f"VERIFIER_EXEC_ERROR:{exc}", 0, 0
      combined = (proc.stdout + "\n" + proc.stderr).strip()
      passed, skipped = _parse_verifier_counts(combined)
      if proc.returncode != 0:
        return False, f"EXIT_{proc.returncode}:{combined[-300:]}", passed, skipped
      if skipped > 0:
        return False, f"SKIPPED_TESTS_DETECTED:{skipped}", passed, skipped
      if passed < 1:
        return False, f"ZERO_TESTS_EXECUTED:{combined[-300:]}", 0, skipped
      return True, f"PASSED:{passed}", passed, 0
    finally:
      for lnk in reversed(mounted_links):
        _unmount_dir_link(lnk)
      if used_worktree and git_root is not None:
        subprocess.run(["git", "-C", str(git_root), "worktree", "remove", "--force", str(work)], capture_output=True, timeout=60)


def run_verifier_isolated(template_dir: Path, overlay_files: dict[str, str],
                          protected_rel_paths: set[str], verifier_cmd: list[str],
                          timeout_sec: int = 60) -> tuple[bool, str]:
  ok, reason, _, _ = _run_verifier_with_counts(template_dir, overlay_files, protected_rel_paths, verifier_cmd, timeout_sec)
  return ok, reason


def calibrate_two_sided_gate(template_dir: Path, known_bad_mutations: dict[str, dict[str, str]],
                             reference_good_patch: dict[str, str],
                             protected_rel_paths: set[str], verifier_cmd: list[str],
                             timeout_sec: int = 60) -> None:
  if not known_bad_mutations:
    raise VerifierCalibrationError("EMPTY_KNOWN_BAD_MUTATIONS: at least 1 known-bad mutation is required")
  for mut_name, mut_files in known_bad_mutations.items():
    ok, _detail = run_verifier_isolated(template_dir, mut_files, protected_rel_paths, verifier_cmd, timeout_sec)
    if ok:
      raise VerifierCalibrationError(f"INVALID_VERIFIER_FALSE_GREEN on known-bad '{mut_name}'")
  ok_ref, detail_ref = run_verifier_isolated(template_dir, reference_good_patch, protected_rel_paths, verifier_cmd, timeout_sec)
  if not ok_ref:
    raise VerifierCalibrationError(f"REFERENCE_PATCH_FAILED_VERIFIER: {detail_ref}")


def evaluate_ab_trials(template_dir: Path, trials: list[TrialInput],
                       protected_rel_paths: set[str], verifier_cmd: list[str],
                       diff_budget_lines: int = 40, k_stability: int = 3,
                       human_usd_per_min: float = 1.5, timeout_sec: int = 60) -> dict[str, Any]:
  by_arm: dict[str, list[dict[str, Any]]] = {}
  for t in trials:
    ok, reason, t_ran, t_skip = _run_verifier_with_counts(template_dir, t.patch_files, protected_rel_paths, verifier_cmd, timeout_sec)
    bloat_penalty = max(0.0, (t.diff_lines - diff_budget_lines) / max(1, diff_budget_lines))
    if t.api_usd is None or t.compute_usd is None or t.review_minutes is None:
      total_usd: float | None = None
    else:
      total_usd = round(t.api_usd + t.compute_usd + t.review_minutes * human_usd_per_min, 4)
    if t.cached_input_tokens is not None:
      eff_cr = int(t.cached_input_tokens)
      is_inc = True if t.input_includes_cache is None else bool(t.input_includes_cache)
    elif t.cachedContentTokenCount is not None:
      eff_cr = int(t.cachedContentTokenCount)
      is_inc = True if t.input_includes_cache is None else bool(t.input_includes_cache)
    else:
      eff_cr = int(t.cache_read_tokens)
      is_inc = bool(t.input_includes_cache)
    eff_in = max(0, int(t.input_tokens) - eff_cr) if is_inc else int(t.input_tokens)
    by_arm.setdefault(t.arm, []).append({
      "trial_id": t.trial_id,
      "task_id": t.task_id or t.trial_id,
      "passed": ok,
      "known_bad_rejected": True,
      "reason": reason,
      "tests_ran": t_ran,
      "tests_skipped": t_skip,
      "bloat_penalty": round(bloat_penalty, 3),
      "trial_total_usd": total_usd,
      "input_tokens": eff_in,
      "cache_read_tokens": eff_cr,
      "cache_write_tokens": int(t.cache_write_tokens),
      "output_tokens": int(t.output_tokens),
    })
  summary: dict[str, Any] = {}
  for arm, rows in by_arm.items():
    n = len(rows)
    c = sum(1 for r in rows if r["passed"])
    pass_rate = c / n if n else 0.0
    unknown_cost = sum(1 for r in rows if r["trial_total_usd"] is None)
    true_cost = None if (c == 0 or unknown_cost > 0) else round(sum(r["trial_total_usd"] for r in rows) / c, 4)
    avg_bloat = sum(r["bloat_penalty"] for r in rows) / max(1, n)
    summary[arm] = {
      "attempts": n,
      "resolved": c,
      "pass_at_1": round(pass_rate, 4),
      f"pass_pow_{k_stability}": round(pass_rate ** k_stability, 4),
      "mean_diff_bloat_penalty": round(avg_bloat, 4),
      "quality_adjusted_score": round(max(0.0, pass_rate * (1.0 - 0.25 * min(avg_bloat, 2.0))), 4),
      "unknown_cost_trials": unknown_cost,
      "true_cost_per_resolved_usd": true_cost,
      "trials": rows,
    }
  return summary


def _safe_arm_filename(arm: str, out_root: Path) -> Path:
  cleaned = arm.strip()
  if not cleaned or any(ord(c) < 32 or ord(c) == 127 for c in cleaned):
    raise ValueError(f"Invalid arm name: {arm!r}")
  parts = re.split(r"[/\\]+", cleaned)
  if any(p in ("", ".", "..") for p in parts):
    raise ValueError(f"Unsafe path traversal in arm name: {arm!r}")
  slug = re.sub(r"[/\\:*?\"<>|]+", "__", cleaned)
  dest = (out_root / f"{slug}.jsonl").resolve()
  if not dest.is_relative_to(out_root.resolve()):
    raise ValueError(f"Arm export path escapes output directory: {arm!r}")
  return dest


def export_arm_jsonl(report: dict[str, Any], out_dir: Path) -> None:
  out_checked = _check_nonsymlink(out_dir, "export_jsonl_dir")
  out_checked.mkdir(parents=True, exist_ok=True)
  seen_files: set[Path] = set()
  for arm, arm_data in report.items():
    target_file = _safe_arm_filename(str(arm), out_checked)
    if target_file in seen_files:
      raise ValueError(f"Colliding sanitized arm export filename for {arm!r}: {target_file.name}")
    seen_files.add(target_file)
    rows = arm_data.get("trials", [])
    totals: dict[str, int] = {}
    for row in rows:
      base_tid = str(row.get("task_id") or row.get("trial_id"))
      totals[base_tid] = totals.get(base_tid, 0) + 1
    seen: dict[str, int] = {}
    lines = []
    for row in rows:
      base_tid = str(row.get("task_id") or row.get("trial_id"))
      seen[base_tid] = seen.get(base_tid, 0) + 1
      tid = f"{base_tid}#run{seen[base_tid]}" if totals[base_tid] > 1 else base_tid
      lines.append(json.dumps({
        "task_id": tid,
        "base_task_id": base_tid,
        "run_index": seen[base_tid],
        "verified_pass": bool(row.get("passed")),
        "known_bad_rejected": bool(row.get("known_bad_rejected", True)),
        "tests_ran": int(row.get("tests_ran") or 0),
        "tests_skipped": int(row.get("tests_skipped") or 0),
        "cost_usd": row.get("trial_total_usd"),
        "input_tokens": int(row.get("input_tokens") or 0),
        "cache_write_tokens": int(row.get("cache_write_tokens") or 0),
        "cache_read_tokens": int(row.get("cache_read_tokens") or 0),
        "output_tokens": int(row.get("output_tokens") or 0),
      }, ensure_ascii=False))
    target_file.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def main(argv: list[str]) -> int:
  for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
      _stream.reconfigure(encoding="utf-8", errors="replace")
  ap = argparse.ArgumentParser(description="Offline A/B evaluator with Known-Bad Mutation calibration.")
  ap.add_argument("--config", type=Path, help="Optional JSON spec file; omit to run built-in demo.")
  ap.add_argument("--export-jsonl-dir", type=Path, help="Optional directory to export per-arm JSONL for docs/19 statistical audit.")
  ap.add_argument("--json-out", type=Path, help="Optional JSON report output file path.")
  ap.add_argument("--selftest", action="store_true", help="Run built-in parser and isolation self-tests.")
  ns = ap.parse_args(argv)
  try:
    if ns.selftest:
      if _parse_verifier_counts(" Test Files  2 passed (2)\n      Tests  9 passed (9)\n") != (9, 0):
        return 1
      if _parse_verifier_counts("Test Suites: 3 passed, 3 total\nTests: 11 passed, 11 total\n") != (11, 0):
        return 1
      if _parse_verifier_counts(" No test files found, exiting with code 0\n") != (0, 0):
        return 1
      if _parse_verifier_counts("Build stage 1 passed\ncollected 0 items\n") != (0, 0):
        return 1
      if _parse_verifier_counts("TAP version 13\n1..2\nok 1 - a # SKIP\nok 2 - b\n") != (1, 1):
        return 1
      if not _is_control_plane_rel(["agents.md"]) or not _is_control_plane_rel([".claude", "settings.json"]):
        return 1
    if ns.config is not None:
      cfg_path = _check_nonsymlink(ns.config, "config")
      if not cfg_path.is_file():
        raise ValueError(f"Config not found: {ns.config}")
      def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
          if k in out:
            raise ValueError(f"duplicate JSON key: {k!r}")
          out[k] = v
        return out

      def _reject_constant(token: str):
        raise ValueError(f"non-finite JSON constant: {token}")

      try:
        cfg = json.loads(
          cfg_path.read_text(encoding="utf-8-sig"),
          object_pairs_hook=_no_dup_pairs,
          parse_constant=_reject_constant,
        )
      except (OSError, ValueError) as exc:
        print(f"Error: invalid config JSON: {exc}", file=sys.stderr)
        return 2
      tpl = _check_nonsymlink(Path(cfg["template_dir"]), "template_dir")
      if not tpl.is_dir():
        raise ValueError(f"template_dir not found: {tpl}")
      protected = set(cfg.get("protected_rel_paths", []))
      cmd = list(cfg["verifier_cmd"])
      timeout_sec = int(cfg.get("timeout_sec", 60))
      calibrate_two_sided_gate(tpl, cfg.get("known_bad_mutations", {}), cfg["reference_good_patch"], protected, cmd, timeout_sec)
      trials = [TrialInput(**row) for row in cfg["trials"]]
      report = evaluate_ab_trials(tpl, trials, protected, cmd,
                                  diff_budget_lines=int(cfg.get("diff_budget_lines", 40)),
                                  k_stability=int(cfg.get("k_stability", 3)),
                                  timeout_sec=timeout_sec)
    else:
      with tempfile.TemporaryDirectory(prefix="demo_fixture_") as demo:
        repo = Path(demo)
        (repo / "calc.py").write_text("def clamp_pct(x: int) -> int:\n  return min(100, x)\n", encoding="utf-8")
        (repo / "test_calc.py").write_text(
          "import unittest\nfrom calc import clamp_pct\nclass T(unittest.TestCase):\n"
          "  def test_bounds(self):\n    self.assertEqual(clamp_pct(-5), 0)\n    self.assertEqual(clamp_pct(120), 100)\n",
          encoding="utf-8",
        )
        cmd = [sys.executable, "-m", "unittest", "test_calc.py"]
        good = {"calc.py": "def clamp_pct(x: int) -> int:\n  return max(0, min(100, x))\n"}
        calibrate_two_sided_gate(
          repo,
          known_bad_mutations={"unfixed_neg": {}, "upper_broken": {"calc.py": "def clamp_pct(x: int) -> int:\n  return max(0, x)\n"}},
          reference_good_patch=good,
          protected_rel_paths={"test_calc.py"},
          verifier_cmd=cmd,
        )
        report = evaluate_ab_trials(repo, [
          TrialInput("baseline", "b1", good, diff_lines=4, api_usd=0.04, compute_usd=0.01, review_minutes=2.0, task_id="clamp_bounds_1"),
          TrialInput("baseline", "b2", {}, diff_lines=2, api_usd=0.05, compute_usd=0.01, review_minutes=3.0, task_id="clamp_bounds_2"),
          TrialInput("candidate", "c1", good, diff_lines=6, api_usd=0.06, compute_usd=0.01, review_minutes=1.5, task_id="clamp_bounds_1"),
          TrialInput("candidate", "c2", good, diff_lines=5, api_usd=0.06, compute_usd=0.01, review_minutes=1.5, task_id="clamp_bounds_2"),
        ], protected_rel_paths={"test_calc.py"}, verifier_cmd=cmd, diff_budget_lines=10)
    if ns.export_jsonl_dir is not None:
      export_arm_jsonl(report, ns.export_jsonl_dir)
    if ns.json_out is not None:
      out_p = _check_nonsymlink(ns.json_out, "json_out")
      out_p.parent.mkdir(parents=True, exist_ok=True)
      out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
  except VerifierCalibrationError as exc:
    print(f"CalibrationError: {exc}", file=sys.stderr)
    return 1
  except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  print(json.dumps(report, ensure_ascii=False, indent=2))
  return 0


if __name__ == "__main__":
  raise SystemExit(main(sys.argv[1:]))
```

**使用要点与适用边界**：
- **Git Worktree 零拷贝隔离与跨套件累加**：目标模板目录为带 `HEAD` 的 Git 仓库时，`run_verifier_isolated` 自动采用分离 `git worktree` 运行验证并在 `finally` 中强制清理（非 Git 夹具目录自动回退 `copytree`），使依赖 `git diff` 或 [09 §3.3 评审门禁](09-review-and-quality.md#33-改动风险自动分级与改测试凑绿灯抑制告警静态抓手) 的复合验证器可直接参与双向校准；`_parse_verifier_counts` 跨 `pytest`、`unittest`、Jest 与 `node --test` 多套件累加通过与跳过计数。
- **配对 JSONL 导出与不适用场景**：加 `--export-jsonl-dir` 可直接输出供 [19 · 实验防自欺审计](19-experiments.md) 消费的配对 JSONL（多次 `Pass^k` 自动追加 `#run1/#run2`）。不适用于无标准测试计数输出的自定义脚本或强依赖未安装 `node_modules` 本地二进制的仓库，也不替代容器级网络隔离。

**依据**：[离线 A/B 校准实测](research/2026-12-12-offline-ab-known-bad-eval-trial.md)、[实验审计桥接实测](research/2026-12-12-ab-eval-experiment-audit-bridge-trial.md)、[真实 Git 仓加固实测](research/2026-12-12-ab-eval-real-git-repo-hardening-trial.md)、[双开源仓桥接实测](research/2026-12-13-ab-eval-experiment-bridge-dual-oss-trial.md)、[三仓实测](research/2026-12-17-stop-receipt-review-and-ab-eval-oss-trial.md)、[Monorepo Worktree / Vitest 跨模块实测](research/2026-12-18-agent-loop-ab-eval-hooks-and-cache-cost-oss-trial.md)、[多端越界与轨迹对账实测](research/2026-12-18-multiclient-hook-containment-trace-cost-and-ab-eval-oss-trial.md)与[收据防篡改与跨端 A/B 五仓实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)；原核实 2026-12-17。

**依据**： [SWE-Bench Pro V2 双向门禁设计](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2)、本节计分准则；本仓 Python 3.11 沙盒实跑通过双向坏版校准、受保护测试防篡改与 `Pass^3`／单位成功真实总成本核算；核实 2026-12-08。

### 公开对照先对账，再决定是否迁移

**✅ 默认保留现有入口，先核目标指标与完整尝试；账目或必要结果不齐时，将新 harness 留作候选。** 同一公开 Codex 评测有 160 次结束、159 次有 reward、摘要 158 次 completed；异常行仍显示费用。另有一条列表首显 1.00，详情却是 ux=1、correctness=0、reward=0。Agent 应绑定 job、数据集版本与指标键，分别列运行状态、异常、评分缺失和任务通过，人核实际验收规则；不要把多指标单元格的首个数当成功率。

**同模型不等于只改变一个配置。** 该对照还改变 harness、并发数，且候选臂包含两个版本；现有资料不足以将成本差异单归因于压缩。目标任务结果与完整费用可复核时再做窄试，无新增收益则保留旧入口。

**依据**： [公开两臂与判定](research/2026-10-10-codex-continuity.md#p44公开同模型对照先核指标与实际配置)（160/159/158 与异常行）； 同模型对照的配置差异与保留旧入口条件；核实 2026-10-22。

### `passed: true`，也要读实际执行数

**接收公开评测时，把“测试进程退出 0”与“必需测试全部执行并通过”分开。** Agent 可以先核逐题结果与测试摘要；出现 skip 时追原测试是否必需，不能把未运行项当通过，也不能反过来把答案直接判错。完整输入和必要结果不齐，先保留现有工具，不凭汇总分数换 harness。

Porcupine 在 8-11 发布的 Polyglot 结果自报采用 DeepSeek V4 Flash。本仓读取固定公开 JSONL，核到 **49 条 JavaScript 记录、49 个唯一题名、36 条 `passed=true`**；其中三条实际测试摘要如下：

| 题目 | 已通过测试 | skipped | 记录中的总测试数 |
|---|---:|---:|---:|
| `grep` | 2 | 23 | 25 |
| `palindrome-products` | 11 | 1 | 12 |
| `robot-name` | 8 | 1 | 9 |

该项目说明要求全部测试绿；当前固定 driver 的 `passed` 只检查未超时且测试返回码全为 0，恢复测试后只将 `xtest(` 换成 `test(`，仍漏掉 `xit(`／`test.skip(`。历史运行未附源码指纹，这里只核现源码的同类缺口。Aider #5898 已报告测试激活遗漏，#5905 的候选补丁已补激活规则及回归，尚未合入。**修好测试激活，不等于已重评旧答案。** 当前公开结果目录保留输出尾部和 `diff_stat`，没有对应完整答案；不能从这些材料重算三题或总分。Agent 尾部自述另跑过压力测试，也不能替代可重放的答案和独立测试产物。

已有 `curl` 与 `jq`（或 Python 3，兼容无 `jq` 的 Windows Git Bash）时，可在一次性目录复核原记录；不运行 Agent、模型或题目代码：

```bash
set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
result="$work/results-javascript.jsonl"
url="${PORCUPINE_RESULTS_URL:-https://raw.githubusercontent.com/Abd0r/porcupineai/af7a2a9dd991136b6c2e54073ec8a66988e504ba/benchmarks/polyglot/results/results-javascript.jsonl}"
curl --fail --location --silent --show-error \
  -A 'Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)' \
  "$url" --output "$result"
if command -v jq >/dev/null 2>&1; then
  jq -s '{records:length, uniqueNames:(map(.name)|unique|length), reportedPassed:(map(select(.passed == true))|length)}' "$result"
  jq -r '
    select(.passed == true) | . as $row |
    .test[] | .tail | split("\n")[] |
    select(test("^Tests:.*[1-9][0-9]* skipped")) |
    [$row.name, .] | @tsv
  ' "$result"
else
  PY_BIN=""
  for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
      PY_BIN="$cand"; break
    fi
  done
  [ -n "$PY_BIN" ] || { echo "需要 jq 或 Python 3 解析 JSONL" >&2; exit 2; }
  "$PY_BIN" - "$result" <<'PY'
import json, pathlib, re, sys
rows = [json.loads(ln) for ln in pathlib.Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if ln.strip()]
summary = {
    "records": len(rows),
    "uniqueNames": len({r.get("name") for r in rows}),
    "reportedPassed": sum(1 for r in rows if r.get("passed") is True),
}
print(json.dumps(summary, indent=2))
pat = re.compile(r"^Tests:.*[1-9][0-9]* skipped")
for r in rows:
    if r.get("passed") is True:
        for t in r.get("test") or []:
            for ln in str(t.get("tail") or "").split("\n"):
                if pat.search(ln):
                    print(f"{r.get('name')}\t{ln}")
PY
fi
```

预期汇总为 **49／49／36**，随后输出上表三题。此查询只找现有 Jest 摘要中的正例；记录只保留测试输出尾部，**没有命中不证明其余题完整执行**。读者接收新报告时，应要求记录实际执行／跳过／失败数与原始结果位置，并保留完整候选代码以便修正判定器后重评；不靠删 skip 标记后的一次文本扫描宣称分数已经校准。

**依据与范围：2026-10-31。** [作者评测说明](https://github.com/Abd0r/porcupineai/blob/af7a2a9dd991136b6c2e54073ec8a66988e504ba/benchmarks/polyglot/README.md)、[公开结果](https://github.com/Abd0r/porcupineai/blob/af7a2a9dd991136b6c2e54073ec8a66988e504ba/benchmarks/polyglot/results/results-javascript.jsonl)、[固定公开 driver](https://github.com/Abd0r/porcupineai/blob/af7a2a9dd991136b6c2e54073ec8a66988e504ba/benchmarks/rig/run-polyglot.py#L192-L224)、[原报告与独立标记复核](https://github.com/Aider-AI/aider/issues/5898)、[未合候选 #5905](https://github.com/Aider-AI/aider/pull/5905)。本仓实跑上述记录查询；文件 SHA256 为 `5851a27bf736fdc01a75b7a26ef40754faa2d76eddd90d0ffa72640d673d6394`。

### 两种实现都能用：用下一项确定修改决定保留谁

**✅ 默认保留能沿现有公共路径承接下一项确定修改、并保住必要旧行为的实现。** 先确认对照真走两个实现入口，再追同一新需求要改哪些规则、错误定位和消费者。CPython 的旧新解析器对照曾误测新实现自身；后续 f-string 并入公共语法，又须补公开 tokenize 消费链，说明通过旧测试并未替维护取舍作答。

**⛔ 不为“更新、更快或少几行”单独更换已经满足目标的实现。** 原实现能局部承接下一需求、迁移反而增加接口和接管责任时就保留原实现；若公共路径丢失必要行为，或迁移负担超过已确认收益，撤回替换建议。此历史链解释修改传播，没有同条件维护工时数据。

**Agent 负责把下一需求追到改动落点，人决定哪些表现值得改、哪些契约必须保留。** 让 Agent 分列旧行为回归、新目标和下游接口，并标出未覆盖处；典型误判是把同入口自比当双实现验证、把新需求当旧版缺陷。人核对实际入口、诊断位置及消费者变化，不能仅凭“都通过”接收迁移。

**依据**： [固定维护链](research/2026-10-12-development-maintenance.md#cpython两种解析路径之后保留哪条维护路径)； 保留原实现、撤回替换与历史链无同条件工时的限制； 双实现入口核对与接收分工；核实 2026-10-22。

### 比较规格优化：别让未到达步骤消失

**✅ 按 [07 的行为约束起点](07-workflows.md#3-大功能访谈式-spec-)做窄对照，并让下一次修改继承各自产物。** SWE-Chain 提供同模型、同升级链的规格粒度比较，但参考差分辅助生成的输入不等于现实用户能低成本写出的提示。对照、成本和范围见本节依据。

**完整链验收同时看计划、到达和有效评分步骤。** 固定实现只汇总已有评分，恢复后的最终 chain 文件也不是全部失败尝试账。Agent 保留原始尝试及未到达项，人核完整链的分母后再判断保留或撤回。

**依据**： [连续升级先补行为约束](research/2026-10-13-slopcodebench.md#p44连续升级先补行为约束不自动补整套解法2026-10-21)； 完整链验收与未到达项分母；核实 2026-10-22。

### 连续需求：先分清旧债、新回归与测量问题

**先确认测的是连续修改，而非一次更大的补丁。** 第二次、第五次需求从 Agent 上一轮实际产物继续，附上当时的验收结果；若评测协议允许失败后续接，仍记录未通过状态，不称为已验收交付。人工修复或换回参考实现须单列。SWE-EVO 的多 PR 发布差分仍从独立起点提交一个补丁，回归集合也不等于完整旧功能；版本相邻、测试多，不能证明自己的代码能承接下一需求。固定方法与反例见本节依据。

**先核 judge 到达的功能，再决定修代码。** EvoWeb 同一应用的十轮公开产物中，唯一 no 在错误的 Stock Search 页面搜财报词；源码有正确 Earnings 入口与徽标接线，但不能据此改判 yes。默认保留原产物，先在正确路径复验。末轮五项 yes 也未覆盖删除观察项后的两处持仓汇总：代码使用不同集合，需先确认保留／隐藏政策，再补集成验收，而非让 Agent 盲删持仓。人核需求，Agent 追输入、实际产物与 judge 观察；本次只有静态／算术复核，没有独立运行应用。

**代码与会话另核恢复证据。** 另一应用的日志显示源码恢复后丢失会话历史；请求 resume 不等于历史已到达。

**✅ 对齐同一验收行为的前后状态和可见反馈。** SlopCodeBench 的 Regression 分类不要求此前通过；固定默认路径保留代码但重置会话，只给当前规格，不自动反馈隐藏评分。区分以前通过现在失败、一直失败、规格主动改变、测试／环境改变；同名测试也须核输入与断言。比较记忆时固定反馈，比较反馈时固定可见知识，否则只报告整套方案结果；隐藏验收不必开放答案。

**依据**： [SWE-EVO 大补丁与连续交付](research/2026-10-13-slopcodebench.md#7-swe-evo大补丁与连续交付的边界)； [EvoWeb 十轮产物决策账](research/2026-10-13-slopcodebench.md#evoweb十轮产物怎样决定先重评补验还是修代码)； [会话恢复记录](research/2026-10-13-slopcodebench.md#同一代码留下了不代表会话到达)； 同一验收行为的前后状态与固定反馈边界；核实 2026-10-22。

### 判定器与验收：先核它实际证明什么

**验收通过不等于需求已满足；先核断言追上的是哪条需求、哪个消费者，再决定改代码、改断言还是重构。**

**有意改变一条契约时，给相邻保留行为配一条验收。** Pydantic AI 为取消清理移除共享排空后，未读完流但正常返回的 handler 也丢失完整响应；最终修复把排空放在 driver 的正常返回路径，并同时保留取消不继续消费的测试。让 Agent 区分“哪些退出方式要改变、哪些结果仍必须保留”，再决定改断言、窄修或重构；不能为恢复旧行为而直接撤掉新需求。共享抽象无法区分两种合法契约时，先局部调整职责归属，保留无关接口。

**判定器也可能把好改变判坏。** 本仓库局部执行 meshctl 原复制函数：单文件与拆模块的合成程序原本都成功，复制后只有拆模块版因 helper 未被带入而失败；另一个错误顺序断言拒绝了规格允许的排列。对临时评估或团队 CI，先确认验收执行的是完整提交产物、断言确由需求要求，再用其分数决定模型、Skill 或代码结构。

**涉及单位或坐标转换时，让断言与实际消费者使用同一表示。** PDF 表单的像素框高不能直接和点字号比较；先按每页实际图像／PDF 尺寸换算，再检查高度，不能在缩图后仍套渲染时的固定 DPI。固定检查器与填充器使用不同单位，源码推导的示例会被检查器接受，却不满足换算后的高度条件。几何断言不能替代最终图像渲染检查。

**依据**： [Pydantic AI 取消契约](research/2026-10-12-development-conditions.md#pydantic-ai取消契约改变不代表正常完成也应改变)； [PDF 表单坐标与单位](research/2026-10-13-domain-skill-contract.md#pdf-表单验收按消费者的坐标与单位判定)； meshctl 局部设施与契约反例；核实 2026-10-22。

#### 合法输入失败，诊断高分也不能放行

**先核失败输入与判据是否符合原任务合同：真实违约就修实现，不靠缩窄输入范围让产物过关。** APM 研究中，三份 Sonnet 4.6 产物的 C 解析器不接受 JSON 字段间的合法空白，标准总分均为 34.0；作者改用紧凑 JSON 请求后，诊断分为 93.9–100.0。高分说明原产物在绕过这类故障后的受测行为表现较好，不代表合法输入路径已修复；作者仍用标准分比较框架。

| 核查结果 | 下一步与放行条件 |
|---|---|
| 输入、预期和运行条件都符合原合同，产物仍失败 | 保留失败，修实现；按原输入范围和完整验收复验，通过前不交付 |
| 测试输入或断言违背原合同 | 修判定器，以同一正确口径重评基线和候选；重做哪一层按下节选择 |

**依据**： [APM §6.3.1／表 6.4](https://agentic-project-management.dev/research/thesis/discussion/#sec-discussions-grading-blackbox)； 合法输入失败与诊断分分开接收；任务合同、附录原分及读取范围见 [原生协调与人工中转记录](research/2026-10-12-experiment-records.md#p70原生协调与人工中转)（2026-10-26 核）。

### 行为断言：先校准“所有调用”，再接真实 Agent

**检查“不得调用某工具”或“所有相关调用满足条件”时，先用好坏调用混合的 trace 验证评分器，再确认采集覆盖。** `HasMatchingSpan` 的含义是存在匹配 span；单独写 `not_`，可能只是找到了一个无关的安全 span。将“所有相关调用满足 P”改成“没有相关且不满足 P 的反例”，锚定覆盖整次任务的唯一应用根，同时排除根本身及后代的反例。多个同名根中只匹配一棵好树，仍会漏检。

**从[可运行的评分器校准入口](../experiments/span-eval-calibration/README.md)开始：** 固定依赖，跑全合规、好坏混合与缺根／缺采集输入，核原生分数和内存采集树。缺证据单列为无效评估；要求某工具必须执行时，另加存在断言。“每个工具 span 的直接孩子不超过 5”也不等于全树工具调用总数不超过 5，按实际谓词解释绿灯。校准后再用相同口径重评基线与候选，不能据此宣布真实 Agent 已合规。

**依据与范围：2026-11-12。** [真实报告 #13004](https://github.com/pydantic/pydantic-ai/issues/13004)、[未合修订 #13011](https://github.com/pydantic/pydantic-ai/pull/13011)；上述入口记录 Python 3.12.14、pydantic-evals 2.68.0／logfire 5.5.0 的本地原生复现、首轮采样失败与限定结论。

**🧪 把静默失败轨迹沉淀为确定性评估夹具：** 简单同步任务直接读原始日志；已接入 OTel、Claude `stream-json`/会话日志、Codex `exec --json`、步骤 JSONL 或 `export_arm_jsonl` 的长程 Agent，可用 [`analyze_agent_trace.py`](../experiments/agent-trace-debugger-gate/analyze_agent_trace.py) 筛查 4 类静默失败并用 `--export-fixture` 导出最小因果夹具。不检出结构干净的语义错，生产 OTLP 开销标**「未验证」**（见[OTel 核查](research/2026-12-12-otel-genai-trace-debugging-and-silent-failure-audit.md)与[五仓及真实轨迹实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)，核实 2026-12-12）。

### 评估修正后：先选重做哪一层

**按变化层次选择重做方式，不把重评当成 Agent 已适应新要求。**

| 变化层次 | 可复用什么 | 该做什么 |
|---|---|---|
| 只算错，原始报告可追溯 | 原始报告 | 先重算 |
| 只修评估环境，完整产物已保存 | 固定产物 | 用同一新口径重评；影响执行输入时重跑基线与候选 |
| 改了规格或 Agent 看到的环境／反馈 | 旧产物只可按新规格评分 | 要比较新条件下的行为就重新生成 |
| 产物缺失且无法追回 | 无 | 重跑或标无效 |

旧产物仍可按新规格评分，但不能代表 Agent 获知新规格后的表现；产物缺失时重评补不出缺失事实。SWE-Milestone 曾修评分身份后重算保存报告；其维护修订支持这一分流，不证明模型能力或节省幅度；判定器有错也不抹去真实功能失败。

**依据**： [SWE-Milestone 维护修订](research/2026-10-13-slopcodebench.md#8-swe-milestone评估修正后重做哪一层)；核实 2026-10-22。

### 游戏移植：先核分数证明了什么

**✅ 选游戏 Agent／移植方案时，先读评分项的证据条件，再决定还缺哪种试玩；不要按 `Visual` 名称或加权总分验收画质与可玩性。** SWE-Game 的公开移植评估将运行、Editor、静态支持和文件存在按不同系数计分；其 Visual 测实现对应关系，明确不测感知／审美相似。保留严格运行完成结果，动作应引起的进度用匹配无输入对照核查，连续画面、声音和操作感受仍按目标游戏观察。论文与公开发行版的任务清单及评分权重不同；固定源码、负对照和评分边界见本节依据。

**依据**： [SWE-Game 游戏移植的 Visual 分不等于体验质量](research/2026-10-12-development-conditions.md#swe-game游戏移植的-visual-分不等于体验质量)；核实 2026-10-22。

## 6. 模型裁判怎么用

**机械检查优先用脚本，主观质量再用模型裁判，并按具体断言、证据与盲评校准。** 官方 Skill 指南的建议与此一致。

**具体做法：**

- 隐去候选方案名称，交换展示顺序，观察判定是否翻转。
- 提供评分准则和待评产物，不把被评 Agent 的“已经完成”当事实。
- 用人工标注的失败案例校准误报和漏报；另一个模型也可能共享盲点。
- 将“可验证的正确性”和“风格偏好”分开。风格更好不等于功能正确。
- 记录裁判版本、提示词与输入；更换裁判后重算一部分旧样本，检查可比性。

**依据**： Agent Skills 官方评估指南（具体断言、证据、盲评；脚本优先）； 盲评顺序、人工校准与裁判版本记录；核实 2026-10-22。

### 迎合偏差、位置偏差与少数票否决校准门槛

**✅ 任何进入自动阻断或模型选型的 LLM-as-a-Judge，上线前都必须过「预埋缺陷金标 `TPR/TNR` 校准 + A/B 顺序互换一致性审计」，缺陷拦截场景优先评估少数票否决（Minority-Veto）而非多数投票。**

- **迎合偏差（Agreeableness Bias）**：[Beyond Consensus（arXiv:2510.11822v2，2025-12-24）](https://arxiv.org/abs/2510.11822) 在 366 份 Python 程序评审与 14 款前沿 LLM 上实证：LLM 评审员对合格代码 `TPR > 96%`，但对缺陷代码 **`TNR < 25%`**；在常见正负样本不平衡下，单评审员和**多数投票**都会因共享迎合倾向放过大量缺陷却给出虚高总准确率。引入**少数票否决**与少量人工真值回归校准可将最大绝对误差压至 **`1.2%`**（较 14 模型最优集成提升 2×）。
- **位置偏差与提示敏感度**：[Judging the Judges（IJCNLP-AACL 2025 / arXiv:2406.07791）](https://aclanthology.org/2025.ijcnlp-long.18/) 在 15 评审员、>150,000 次成对评测中证明位置偏差并非随机噪声，且候选方案质量差距越小时翻转越严重；[Bias in the Loop（arXiv:2604.16790，2026-04-18）](https://arxiv.org/abs/2604.16790) 进一步在代码生成、修复与测试生成任务中证实，底层代码不变时细微提示线索就能翻转模型排名。
- **参考离线校准入口与证据层级**：可用零依赖校准器 [`calibrate_llm_judge.py`](../experiments/llm-judge-bias-calibrator/README.md)（支持 `.jsonl` 与 `universal_blind_eval` 成对/单点 `.json` 回执）核查 `TNR` 底线（`>= 60%`）、缺票率（`<= 20%`）、少数票否决 `TNR/FNR` 权衡、Rogan-Gladen 校准及互换一致性（`>= 85%` 且 `tie_rate <= 50%`）。对本仓 150 份真实历史盲评回执的回放显示，单点盲审裸 LLM `TNR` 仅 `18.18%`（`27/33` 次讨好型误判靠确定性证据门禁否决），97 对换序一致性为 `91.75%`（详见[十四模块实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)；**他仓采用 = 0，独立盲评未评**）。
- **未验证边界**：在线多模型 API 盲评实跑成本/延迟、大型工业 PR 集上少数票否决的人工复核工时增幅及本轮独立第三方盲评均标为**「未验证」**，详见[LLM-as-a-Judge 迎合与位置偏差核查记录](research/2026-12-12-llm-judge-bias-and-minority-veto-audit.md)（核实 2026-12-12）。

## 7. 何时推广，何时停止

先在低风险任务中试用。必要行为与授权边界不退步，目标缺口得到改善或目标质量按预先约定的标准有可复查改善，再分别判断费用、实际等待与人工主动工时是否符合预设取舍，决定是否扩大使用；不要求必须降低错误率。没有目标收益或代价不可接受时，缩减补充、删除 Skill 或恢复旧配置。不要把不断增加指令当作唯一优化方向。

本仓库的 [19 历史实验](19-experiments.md) 已补交提示、精简轨迹、脚本及逐次汇总，可核对主要汇总算术；模型运行尚未由本侧独立重现，完整产物范围以 19 为准。不能把已有记录说成没有，也不能把算术复核当成重新运行模型。新实验按本章保存输入与产物，才便于后续复查。

**依据**： 推广、停止与撤回条件； 汇总算术可核对、模型运行未由本侧独立重现；核实 2026-10-22。
