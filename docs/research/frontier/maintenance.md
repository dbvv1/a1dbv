# 维护、迁移、性能与兼容性

**当强模型能够大范围改代码时，关键区别是能否在相同真实行为下审查和测量每个改变。** 以下为外部一手实践凝结，采用候选未做本仓对照；核实日期 2026-12-25。

## 1. 旧系统是裁判，不是待移植的代码模板

Shopify Storefront Renderer 从 Ruby 到 Rust 的迁移把旧实现转为可执行的跨语言 JSON 规格；离线反馈由约 40 分钟部署缩短到不到一秒。新增生产差异再转回本地 case。发布前报告超过 3.4 万通过规格、十亿级新旧线上比较，另有五千万以上只读镜像请求暴露负载和恢复方面的问题；回滚需要真实演练。

**怎样借：** 重构前冻住现有可调用版本，从实际入口选代表性输入/边界条件（而非只看内部函数的当前写法）；两实现用同一输入对照可观察结果。只有事务副作用可安全隔离、只读数据获准时才用影子流量；一般项目用本地重放即可。需求确实有变化时单列变化的契约，不以不同旧行为一概判失败。连续发现新差异则补能重放的例子，而不是增加人工口头说明。

**一手依据：** [Shopify 原文](https://shopify.engineering/rust) · [完整精读](readings/shopify-renderer.md)。相关：[迁移和重构](../../decisions/migrations.md)、[规划与测试](../../decisions/planning-and-tests.md)。

<a id="deploy-state-dependency"></a>

### 代码能并行开发，发布却要按真实状态切换

Dave Barnwell 的风速数据迁移拆成扩展、切换、收缩三个 PR。Codex 发现收缩版本删掉了回填脚本，而发布步骤还要求调用它核查迁移完成；此前评审也发现未知值误作零、混用两种单位比较的问题。

**可试的验收：** 分别核对各阶段需要的真实数据状态、运行版本与之后仍要使用的操作入口。兼容契约一旦稳定，后续代码可以提前开发；真实数据未迁完或旧消费者未退出，则不得提前切换发布。取未知、零和普通非零三个输入经过转换与用户可见汇总，核意义和单位，最后检查发布说明在对应版本上仍可执行。仅代码依赖满足，不代表实际迁移完成。

**社区一手依据：** [Barnwell 维护复盘，12-17 修订](https://www.d4b.dev/blog/2026-08-28-i-trusted-ai-agents-after-i-stopped-trusting-their-first-draft/)（2026-12-26 核；[精读](readings/d4b-migration-review.md)）。作者报告具体 PR，但未提供可直接核验的公开 PR 链接，非本仓对照。

## 2. 删除代码先验证“确实不再需要”

OpenAI 的旧代码清理除静态引用还核发布开关、生产指标及历史原因，保留紧急备用方案。该团队报告 GPT-6 维护提议发起后合入超过 1,400 PR；大型删除量本身不能替代实际功能与风险检查。Claire 的结果也不是从净删行数验收，而是合并重复评分规则、保持相关测试和真实功能。

**一条可执行清理任务：** 选一项疑似失去用途的旧实现；找当前消费者、开关依赖、回退路径与启用条件，提出保留/删除依据。在获准范围内删除一批，运行其真实消费者和必要行为；报告未能验证的生产依赖，不以静态零引用证明没有。只有清楚用途已消失、替代行为可核，才扩大到其他目录。真实用户数据或生产权限不因为清理而开放给模型。

**一手依据：** [OpenAI 软件维护复盘](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)，[Claire](https://www.chatprd.ai/how-i-ai/gpt-6-3-astra-won-me-back-but-i-m-still-reviewing-the-diff)。相关：[产品改进](../../decisions/product-improvement.md)、[验证](../../decisions/verification.md)。

<a id="inherited-behavior"></a>

### 连续开发：新功能通过时，旧承诺也应继续通过

SWE-Maintain 用 50 个真实 Python 仓库的 100 组连续三事件，固定同一后续任务、模型及环境，比从原开发者代码开始与从 Agent 自己的前次产物开始（新会话、只继承仓库）。1,996 配对中，后一组仅当期测试成功率低 5.6pp；同时要求先前测试通过，差距变为 −14.0pp。此前测试失败的起点很少在后续自行恢复；已通过早先测试且当前题未被提前解决的子组差异 +2.7pp（95% 区间 −0.5 至 +6.1）。子组经先前结果筛选，不能解释为修测试会因果提升这么多。

**怎样借（未试）：** 以实际上一版交付继续下一任务，不从干净原版重置；留当前目标通过与之前仍有效行为通过两栏，开工先查继承失败，别让已经失败的旧契约冒充新回归。若需求有意替换旧行为，另外记录新的验收。重复被测路径并非完整架构质量证明。

**一手研究：** [SWE-Maintain §2.5、§4.1–4.2、§6](https://arxiv.org/html/2610.14768v1)（10-10，2026-12-26 核；GPT-5.6 Luna、DeepSeek V4 Flash，非当前强模型）。此前[历史筛选](../../collaboration/archive/completed-through-2026-10-16.txt)未能获得可定位完整运行轨迹；本段只提炼研究设计与条件证据，不把它写成已复现或修复干预结论。

<a id="spec-scenario-drift"></a>

### 代码和测试一起改变时，另核长期有效的规格

OpenSpec 257公开仓库研究只筛后来有断言编辑的配对；Python/TS 标出228/2258测试矛盾，抽样60/98确认；截止仍可跑原测试的981场景中标76、抽样25/45确认。逐提交标记47中45同时改代码与测试却未改场景；能追踪的212配对中148到截止未变。真实 [Grid 代码/测试](https://github.com/epam/ai-dial-admin-frontend/commit/fb9b7457cea67562c811dd66bea079663fa09402) 移除 ID 列，后续 [固定规格](https://github.com/epam/ai-dial-admin-frontend/blob/2cdc51962f7a908f165dc418d0d9096d7c0ac0cc/openspec/specs/deployment-export/spec.md?plain=1) 仍要求该列。不能只以全绿或文件改过判规格与现状一致。研究既非全仓矛盾率，也不判原规格正确。

**待试：** 给真正会长期复用的场景留下现有可执行验收指针；当测试断言变更时查人决定的现行行为是否改变。已有 OpenSpec 沿用当前/差量/归档，已有效的 issue/测试无需另起系统；有意改变才同步修改场景，不自动让规格跟着新测试走。下一次实际接手是否正确重用，才检验文档价值。来源：[Spec Decay 12-24](https://arxiv.org/html/2612.40537v1)（作者一手研究、实际示例静态核读，2026-12-26 核；[组合精读](readings/sdd-cost-and-spec-decay.md)）。

## 3. 性能：先证明计算正确，再测真实工作负载

Quixote 在同一 64 核 EPYC、预热页缓存、TPC-H SF100 数据的 22 条标准 SQL 上，自报 13.01s、DuckDB 30.15s。没有将手写计算计划和原 SQL 当同一工作。其 JIT 实验遇到编译代价、缓冲区复用虽然减少分配却使真实吞吐退步；实际性能不总与局部代理指标同向。

本仓使用时先确定产品真正的负载。例如数据库固定 SQL、数据分布、缓存冷热和工作机，界面固定同机、同视口和真实动作。两版本先对外部参照获得同样正确结果，再记录墙钟时间、峰值资源和必要的分布。不能为了优化让原竞态消失的失败路径或工作量消失；更改任务语义应另作比较。CI 提速也要核保留的测试集合，OpenAI 曾将一个 63 项测试套件由 592.6 秒减至 29.8 秒而保留所有 63 项，这种可检查的等价性比绿灯时间缩短更有意义。

**一手依据：** [Quixote 和测试数据](https://kenn.io/blog/building-quixote/) · [公开代码](https://github.com/kenn-io/quixote) · [OpenAI CI 维护](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)。相关：[真实评测](models-and-evals.md)、[成本与工时](../../02-models-and-cost.md)。

## 4. 快门禁和慢验收解耦，错误就近给出可操作的事实

开源跨平台框架 Expo Exact 的 README 公开了两种与 Agent 迭代相关的工程机制：编译器拒绝错误语法时提示正确惯用方式，CLI 可从当前 view 定位源码并观察操作；常驻仓库 gate 选择阻断性单元，目标 30 秒内，较长的跨平台及设备套件进 hourly。其他项目可借设计：已有快测试/构建失败时给出准确定位、预期契约和重跑入口；低成本真实回归先执行，耗时设备或全矩阵在对应最终接收前实际跑。慢门禁没有执行不能写成通过。

**试用候选边界：** [Exact 当前 README](https://github.com/expo/exact) 和 [官方起步文档](https://exact.expo.dev/docs)（一手源码/文档，A，2026-12-25 核）描述 Agent-native 能力，尚无本仓多平台运行或迁移收益结果，不因其定位换应用框架。已读到的 [长采访网页](https://newsletter.pragmaticengineer.com/p/exact-deepdive) 是付费文章，不能据部分内容作全文精读。Exact feedback 是可能外发的单独动作，未获准不要提交诊断或日记。

Grab Scarlet 的一次迁移 MR 通过 CI 却运行失败，原因是模型猜测了 job 配置。团队随后将可预测结构交回平台生成器并做契约检查，只把实际需要判断的列映射、转换与排障留给模型。已有可靠 scaffold 时先复用；生成物仍需真实运行，缺失的业务配置不能猜。与上面的快检查原则结合，这能让反馈直接指向配置来源而非泛化成更多提示规则。

**一手依据：** [Grab 11-23](https://engineering.grab.com/how-grab-built-scarlet-blog)（2026-12-26 核，[精读](readings/grab-scarlet-data-validation.md)；未报告该单项改动的对照收益）。

Qiita 作者的 309 扩展组件环境中，曾要求核旧安装包兼容性，Agent 却用最新版验证后报告通过；少数扩展的简化性能测试亦不能代表实际重度组合。兼容性验证的身份应是所承诺的安装包/输入与消费者组合，而非单纯最新代码；构建、完整组合运行与目标环境性能各有不同证据。来源：[Qiita 12-23](readings/qiita-harness-reality.md)（个人一手，2026-12-26 核）。

## 5. 稳定承诺需要按表面检查，源码构建不是发布包检查

Dora 1.0 将稳定/实验/内部 API 分开，其中稳定表面由 semver 检查、C header、Python 公共名称、CLI 命令及 flag、配置 schema、消息定义对比来核变更。源码多语言、多平台、11 次 nightly 连绿仍未捕获 1.0 发布包读取相邻目录文件的问题；crates.io 只随包分发自己的内容，发布后 cargo install 失败，次日修复 1.0.1 并开启包检查。

**可执行候选：** 明确真实用户购买的是什么契约（SDK、命令、配置或可加载包）。对稳定扩展冻结上一发布版的公共行为并用已有效的检查；实验特性与内部路径不自动纳入契约。发布项目用实际归档/wheel/包生成方式，放到干净目录测试真实安装与消费，保留版本及结果；源码构建全绿不能覆盖安装失败。若库同时有多语言绑定，抽真实共用核心与消费者，新增接口仍要验证各宿主暴露的行为。

**一手依据：** [Dora 1.0 复盘与真实发布反例](https://github.com/dora-rs/dora/blob/main/docs/blog/2026-11-11-maintaining-dora-with-agentic-engineering.md)（2026-12-25 核，[S+ 精读](readings/dora-agentic-engineering.md)）。
