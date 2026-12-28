# S+ 联合精读：代码导航究竟在省什么，又为什么漏改实际消费者

**先区分两类问题：Agent 为同一块代码反复搜读，是探索成本；找到了一个正确实现却遗漏另一实际消费者，是交付范围。** 前者可用符号定位替代重复搜索，后者要追真实依赖和并行实现。两项研究分别提供有价值的受控证据：只加导航工具反而可能降低成功率；跨仓能力的收益不均匀，已给任务线索也可能没覆盖真正需要的第二个实现。不要把它们泛化为必须装 LSP、建全仓图或更长的提示。

原文：[SWElsp，清华/华东师大，12-17](https://arxiv.org/html/2612.29124v1) · [Foundational 跨仓图对照，12-09](https://www.foundational.io/blog/code-data-graph-multi-repository-benchmark)。2026-12-28 核，论文/厂商一手研究与固定公开代码、任务和测试静态核读；没有复跑模型或安装工具。SWElsp 论文与现行项目实现分别核；Foundational 原文有公开 run evidence 链接，但本次未能读取该链接的实际轨迹压缩资料，下面的运行数字仍为作者报告。[核心知识](../task-and-context.md#symbol-navigation-fit) · [对照与代价](../models-and-evals.md#navigation-substitution-evals) · [真实编辑验收](../maintenance.md#semantic-edit-consumer)。

## 1. SWElsp 的真正机制：把搜索命中的行变成可直接读取的对象

原生 rg/grep 能找到名字，却可能返回定义、测试、注释和 unrelated 同名结果。Agent 要知道完整行为，往往再猜一个读取窗口，发现没读到函数尾，再扩大窗口，接着按函数内新名字搜索。每轮不仅付当前读取的代价，还会把前几轮的内容送入后续模型调用。

SWElsp 沿用语言服务器的定义、引用、符号树，暴露文件内符号路径作为下一次调用的地址：

| 知识需求 | 工具或机制 |
|---|---|
| 只想知道有哪些实体及边界 | get_code_overview：文件/符号树，不先取所有函数体 |
| 已知目标函数、方法或类 | read_def：给定符号及可选文件，取匹配的真实源范围 |
| 已知实体，要核谁在使用它 | find_refs：语言服务器解析的使用位置，按所在文件/符号归组 |
| 原生搜索已命中某行 | 把所属符号地址附在输出，让下一次直接读它，不强制换搜索入口 |
| 真正执行出现失败 | 研究中的 trace hook 将相关函数体附入实际失败反馈 |

这是“读取完整定义”而非“替换完整定义”。论文附录 D 的初步观察：把一处条件改动变成整函数替换，未必符合 Agent 的文本编辑习惯；没有受控的符号编辑对照，因此不主张为定位收益改变编辑方式。

### Caddy 一个明确的读代码过程

论文附录 B 的 #6288 要找 MatchExpression 解析器以及构造其输入的函数。作者选了三个信息目标匹配的轨迹片段：

| 目标 | 原生做法 | 符号帮助 | 片段工具输出 token（原生→辅助） |
|---|---|---|---:|
| 找到解析器完整范围 | 名字搜索只得到起始行212 | 大纲直接定位 UnmarshalCaddyfile 的212–240行 | 2,905→799 |
| 读解析器，找输入构造者 | 猜180–260行窗口再搜变量 | 取29行定义，变量搜索自动提示 parseMatcherDefinitions | 3,922→1,239 |
| 读输入构造 | 296行文本窗口含不相关代码 | 按地址取完整80行函数 | 2,487→1,089 |
| 合计 | | | 9,314→3,127 |

同样找到了所需代码；这是三个**片段的输出**下降66.4%，不是整个 Caddy 任务花费，也未证明每次代码改动都省66%。Reflex 的代码问答例进一步表明：引用若带所在函数/调用者，一次就可能得到后续需要的上下文，不用只保留行号再读一堆窗口。

论文 §3 的成本推导有严格前提：起点已知，固定窗口非重叠，完整目标能在一次符号读取中返回，历史未压缩且每轮重新进入模型。实际任意范围读取、缓存、上下文压缩、正确匹配与输出上限都会改变数值。可迁移的机制是**减少无关文本与重复交互**，不是一条普适费用公式。

## 2. 真正的反例：只提供导航能力，质量反而下降

论文在300道 SWE-bench Multilingual 上用 Mini-SWE-Agent 做 issue fixing；§6 四臂保持模型和题集，比较原生、仅导航、导航＋grep符号注释、再加失败函数体。

| 模型/配置 | Pass@1 | 总 token/题 | 模型估价/解决题 |
|---|---:|---:|---:|
| V4-Flash 原生 | 70.7% | 10.610M | $0.131 |
| 仅导航 | 65.7% | 12.464M | $0.166 |
| + grep | 67.7% | 10.005M | $0.135 |
| + 失败函数体 | 71.0% | 8.329M | $0.103 |
| GPT-5.5 原生 | 71.7% | 0.417M | $0.733 |
| 仅导航 | 67.0% | 0.393M | $0.710 |
| + grep | 68.3% | 0.360M | $0.677 |
| + 失败函数体 | 72.7% | 0.393M | $0.650 |

只导航时 Flash 成功率下降5pp且总体 token 上升，GPT-5.5 成功率也下降4.7pp。grep 注释让本来就在做的搜索直接连接下一次取代码；加入真实失败线索后两模型才都恢复至略高于原生。GPT-5.5 从 Nav+Grep 到 full 反倒增加 token，但多成功的题使每成功估价继续下降。单独追求 token 最少会选错这一格。

论文表1三模型 full 对原生的每次估价分别降21.3%、18.7%、10.1%；V4-Pro 成功73.3→75.0%，每解决题$0.207→0.164。表2的 SWE-QA 是三个 Python 仓144道问答，LLM judge 评分不是代码验收；OpenHands Flash8.93→9.17、Pro8.76→9.37、GPT-5.5 9.04→9.23，题均估价降19.8–29.6%。这些结果对应当时模型与研究适配器，而非最新6.x或Claude旗舰。

### 为什么不是所有语义工具都省钱

论文 Figure 5 在同 OpenHands 和300题比较几个默认工具集成：

| GPT-5.5 配置 | Pass@1 | 每解决题估价 |
|---|---:|---:|
| 原生 | 74.7% | $0.895 |
| SWElsp | 73.3% | $0.748 |
| Serena | 74.3% | $1.206 |
| AiderMap | 73.3% | $1.160 |

SWElsp 最省，但本组成功率略低，不能称证明等效。Flash 的 Serena/AiderMap 都48.7%、SWElsp46.7%、原生45.3%，前两额外成功也可能值成本。附录的分语言结果也不是每一种都得益。这比较的是默认集成而非最佳调优，AiderMap只是其地图组件，不是完整 Aider。作者的分解表明新工具输出如果叠加在旧阅读上会增加成本；full 的合计搜索/读取输出才减少17–40%（修复题），不是只将 Bash 调用数减少当作成果。

成本是固定模型价格下的估算，区分 cache-miss 等实际计量，SWE-Pruner 的辅助模型成本未包含；不是订阅扣减或最终购置/维护成本。两个正式研究 harness 的结果也不能当作另一宿主的同配置实证。

## 3. 看实际项目，而不是把论文方法当成 Codex 已落地的完整版本

[固定 7248816 research guide](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/docs/RESEARCH-README.md) 指明研究 core33f7352、Serena fork daa98c4、实际 Python 导入路径；当前发布没有 SWE-Pruner baseline 子模块。实际 [Mini-SWE-Agent adapter](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/src/swelsp_core/adapters/miniswe/hooks.py) 的 GrepEnrichEnv 和 TraceAutoEnrichEnv 包住原 execute，取得返回后按策略改 output，失败保留原输出；两个是独立机制，可以做上述消融。公开代码、论文表、部分案例都可核，未找到完整逐跑轨迹文件，不能声称独立复算全部数据。

现行 [Codex 指南](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/docs/CODEX.md) 与 [实际 hook](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/src/swelsp_core/codex_hook.py) 则不同：

- 通过项目 MCP 暴露工具，允许宿主延迟 schema 发现；MCP 在线不等于语义索引可用。
- SessionStart 给简短引导，PreToolUse 在首次需要时提醒，直到尝试调用对应 MCP 工具（即使调用随后失败）；不反复催促。
- PostToolUse 对 Bash 中的带行号搜索按 [symbols.py](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/src/swelsp_core/hooks/symbols.py) 本地解析所属定义，去重并最多列30个；不是每次都启动语言服务器或自动注入真实 traceback 函数体。仅附加上下文，不阻断工具、不改变权限；项目与 Hook 的信任分别按实际宿主约定。

项目 README 列 Python/Go/JS/TS 的 Codex Linux 项目试用，不同语言仍需对应运行工具链。不能拿研究 full 的 traceback 收益预测上述 Codex hook。

[README 的小批 Claude 真实代码问答](https://github.com/THU-WingTecher/swelsp/blob/7248816ac053cc0fb774b542f06b0954fd16cae0/README.md#-real-world-results)更接近日常：Requests 各8跑，shell搜读21→9、全部工具25→23、汇总报告成本$0.4561→0.3734；gin 各3跑的已知五调用者由4/5、4/5、5/5到三次5/5；Prometheus各3跑两边都15/15，shell19→9却平均报告成本+1.9%。Express 是不同的延迟 schema 加载条件。作者明确这些是精选场景，Go 用本地修复版非安装 pin，不能证明上手提速或总模型效率。

冷启动值得计：附录C 44个仓库中中位启动4.9秒、整索引15.6秒，最慢整索引584.6秒；30题 grep 中位.116→.122秒，慢端尾部也增加。规模不同，查询减少不代表更快。自己的验证先用已有原生工具，确有重复定位困难才试新路，核真实定义和已知调用者、依赖/语言范围、是否返回 text fallback；动态符号、未配置项目和真实外部消费者仍需文字或执行。

## 4. Foundational：另一个缺口，比找到一个函数更难的是找全需要修改的地方

一个实现正确，自己的测试全绿，另一仓仍错。跨仓图尝试处理两种可查关系：

- 消费项目从实际依赖解析到生产方源码（manifest、lockfile、workspace、别名与 re-export），避免追到安装包就停止。
- 不存在 import 边的并行实现，如兼容层复制逻辑。不自动改所有相似代码，仍按任务决定真实范围。

厂商描述其专有图还连接数据实体，但 WideSWE 这批代码任务没有评估数据血缘。图插件还带初始任务简报、工作区准备和查询提示，不是图查询单独消融。这里关键是**是否覆盖所有实际业务承诺**，不是宣传整个代码图有全知能力。

### 真正的 MUI autofocus 题：原生 4,865 项绿灯仍未交付

厂商报告 §5.6 给一个选中的会话对。两者都是同样目标。baseline 修 base-ui 的 Field.Control，4,865测试过后结束，没开 material-ui，隐藏目标1/4；图组从 TextField/InputBase 及 FieldControl 入手，两仓修好，目标4/4（请求105→88）。整题成功次数2/10→12/12。

[WideSWE 固定题目](https://github.com/ZJU-ACES-ISE/WideSWE/tree/1ed82442bfde7d7ca25d3fab69e074d318c2b783/cases/mui/mui_base_ui_material_ui_87e16da977ce)提供一个重要校正：prompt.md **已经明确 TextField 和 Field.Control**、hydration 前是否已有浏览器焦点，以及没有 autoFocus 就不能误同步。不能说基线必然无法用文本查到第二仓，更不能说换强模型永远解决不了。这个案例是已有线索未真正落实到完整修改/验收范围。

公开 repos.yaml 固定两仓基线和上游 [base-ui #3871](https://github.com/mui/base-ui/pull/3871)、[material-ui #48290](https://github.com/mui/material-ui/pull/48290)。实际隐藏测试可静态核对：

- [base-ui patch](https://github.com/ZJU-ACES-ISE/WideSWE/blob/1ed82442bfde7d7ca25d3fab69e074d318c2b783/cases/mui/mui_base_ui_material_ui_87e16da977ce/hidden/patches/base-ui-hidden-tests.patch)：SSR 后由浏览器先取得真实焦点，再 hydrate，验 root/control/label 的 data-focused。
- [material-ui patch](https://github.com/ZJU-ACES-ISE/WideSWE/blob/1ed82442bfde7d7ca25d3fab69e074d318c2b783/cases/mui/mui_base_ui_material_ui_87e16da977ce/hidden/patches/material-ui-hidden-tests.patch)：不同 FormControl/独立输入和未先取得焦点的情况，以及没有 autoFocus 时不应错误同步的负例。两仓新增用例均跳过 JSDOM。

原公开 patch 是1+4个用例，厂商的1/4、4/4为其报告的目标测试分母；公开 harness.yaml 的候选 profile 命令需补齐，未运行或读到厂商 evaluator/轨迹，不自行解释哪个被归为F2P/P2P。这仍能证明关键实际行为被独立覆盖，并非只核存在两个 diff。

## 5. 636 次有判定运行：新增覆盖从何而来，有何代价

厂商选 WideSWE 120题中的41题（20个生态、61仓；39题涉及两仓，2题三仓）。固定 Claude Code 2.1.139 / Opus 5 high、题目、容器及请求预算；多数两组都有结束前一次跨仓 diff 检查（早期12个基线例外）。图组额外引入整个插件。

| 按题等权平均 | baseline | graph |
|---|---:|---:|
| 所有相关仓库隐藏测试均过 | 44.7% | 52.9% |
| TS/JS 26题 | 32.3% | 45.4% |
| Python 15题 | 66.1% | 65.9% |
| F2P测试通过率 | 78.0% | 81.3% |
| P2P测试通过率 | 98.6% | 98.4% |
| 每次尝试模型请求 | 167.5 | 130.5 |
| 每次尝试模型成本 | $6.24 | $6.17 |
| 每次尝试墙钟 | 26.8min | 27.0min |

13题改善、25题持平、3题下降；四个大提升贡献约6.1pp的总8.2pp，9题双方次次通过、14题双方从未通过。不能推成“所有多仓任务都能提高18%”或“Python不适合语义工具”。平均请求少22%，成本仅少1.1%、时长无明显改善，图答案本身也要送入模型。实际图价与准备成本另计。

636为两臂309/327个已判运行，3个达到请求预算的尝试（2/1）纳入效率并不纳入通过率。评价失败、额度中断尝试在报告中排除；3题的外部依赖包可能泄漏参考答案，排除接触该副本的尝试且移除部分包后重跑。排除整个三题的38题敏感性增益仍8.0pp，不能断言所有泄漏均消失。不同批次插件构建与首批对照细节变化，厂商开发被测工具，只测一模型一宿主；每题每臂3–13次、平均7.8次，按题等权不是636次统一计数。原文比较完整WideSWE榜单7.5pp差距与本次8.2pp的量级，题集与配置不同，不能据此判图比换当前模型更有价值。

## 6. 两个问题，按最轻的真实闭环选择（待试）

- 已明确需要的少量文件，原生搜索足够 → 直接做，不加索引和插件。重复搜读同名符号、边界不明 → 尝试现有语言服务器按符号读定义及引用，保留文本搜索，观察新增结果是否减少重复调用。
- 任务涉及共享 API/协议、消费者或逻辑跨仓 → 先核所涉实体与实际依赖版本，追到生产方、真实调用方和明确的并行实现；先用现有工具/简短事实避免漏改，再依据真实反复失效评估跨仓索引。不要因为相似代码就改超出委托的整个生态。
- 语义工具看似成功 → 直接核实际相关 diff、当前树类型检查和受影响消费者。诊断或符号索引异常不当空结果；动态调用另验实际行为。详细边界见[三个真实反例](../maintenance.md#semantic-edit-consumer)。
- 评估新能力 → 同模型同任务两臂固定验收，计全部调用与输入/输出、索引启动、外部费用、实际墙钟和成功交付，分开未判结果。若只是减少搜索但质量或总成本退步，就不用；不是为了工具丰富度或对模型施加固定步骤。

两份研究共同支持的只是选择方式：让必要的结构信息进入 Agent 本来就在用的任务路径，直接看它有没有减少无效探索或补足真实交付。已有原生方式能达到同样结果，就没有必要叠一个新系统。
