# 25 · AI 探索：从外部资料到可执行决定

> 适用：答案不在当前代码库内，需要找现成方案、设计参照、前沿方法，或判断复用还是自建的任务。

## 30 秒结论

**先写要做的决定，用已有 Agent 找当前强方案，把选中的机制交成编码任务；定向检索处理不了跨来源依赖或广覆盖比较时，再加一个现成 Research 产品。** 最终要让接手者知道采用／改造／自建／放弃什么，以及怎样实施和验收。

| 现在做什么 | 采用条件 |
|---|---|
| ✅ 需求卡 → 搜索与比较 → 条件决定 → 生成交接 | 默认路线；已有同任务材料足够就复用，补版本与事实缺口 |
| 🧪 加一个已有访问权的 Research 产品 | 多来源、多候选难以靠定向检索完成；核查工作量或误判风险明确时，再加独立核查者 |
| 👀 评估开源研究器 | 确实需要固定版本、控制来源或自有数据管线，现成入口存在明确缺口 |
| ⛔ 暂缓整套框架和固定对比配额 | 先用当前工具完成决定，再考虑 Skill、多 Agent 框架或更多产品 |

本页流程与评级是经验设计判断，方法收益尚待验证；三题合成工程需求的限时对照没有发现显式渠道扩展带来采用增量，具体结果见[第六步](#第六步评价探索是否帮人做了决定)。

来源：[系统与评测调查](research/2026-10-15-exploration-evidence.md)、[纸面案例与发现校准](research/2026-10-15-exploration-cases.md)； 流程与评级；核实 2026-10-23。

## 1. 先选最小的研究方式

**按问题需要的研究深度选入口，先复用已有工具。** 可定位的 API、版本或许可问题，通常读原文就能决定；需要跨渠道比较约束与反例，再升级研究方式。

| 任务 | 首选 | 升级或撤回条件 |
|---|---|---|
| 一个可定位的 API、版本或许可问题 | 已有 Agent＋官方文档／固定源码 | 原文回答后结束；抽取失败先找同源正文入口，仍取不到则保留未知 |
| 多渠道、多候选比较 | 一个已有权限的托管 Research 产品 | 核查原文和分支失败状态；报告缺原文或忽略硬约束，就退回定向检索 |
| 保存来源材料、控制 retriever 或固定研究版本 | 👀 GPT Researcher 等开源管线 | 托管方案有明确缺口才评估接入；空来源或部分失败被包装成完整报告时放弃该实现 |
| 网页、文件与计算组合 | 复用现有工具，参考 smolagents 示例 | 示例可借组合方式；安全与交付仍须按实际任务检查，单题沿用现有执行框架 |
| 借用已归档项目的研究图式 | LangChain open_deep_research 的 brief／分工／压缩机制 | ⛔ 暂缓原样新部署：固定源码存在失败被完成状态掩盖的路径 |

托管产品也按任务选择：ChatGPT 可审计划、限定站点；Claude Research 可做多方向搜索，移动端连接器范围有所不同；Gemini API 适合异步整合，供机器消费时须核输出格式与费用。产品的功能和短答案基准可作筛选信息，开放选型能力要看同任务结果；目前全局最强产品未知。

来源：[系统调查与固定源码](research/2026-10-15-exploration-evidence.md#现成方案按来源和控制需求选择)； 官方文档； 固定源码； 选型判断；核实 2026-10-23。

## 2. 同一套六步，按未决问题缩放

六步依次解决**决定什么 → 去哪找 → 信什么 → 选什么 → 怎样实施 → 结果如何**。简单查询可以折叠，已有核实材料直接复用；渠道、worker 和产品数量随问题调整。

### 第一步：定义一张需求卡

**写清要做的决定、使用者与场景、硬约束、质量标准、当前基线、预算和停止条件；开搜前先锁定自定评判尺，不采纳单篇厂商文章自造的评价指标作主标尺。** 短任务几行即可，已有需求和产物能回答这些问题就直接使用；前置锁定评判维度能防止被外部宣传议程牵引结论。

质量标准落到读者动作：拿到成品后能解释什么机制、作出什么判断或完成什么操作，并配一道验收题及预期回答／操作结果。例如，知识图要让读者“看懂局部同名函数为什么让影响图连错边，并知道怎样核验”；“六个栏目都画到、文字准确”只能检查版式。代码、界面和报告也从实际使用结果反推输出形式。预先冻结的验收若定义错了目标，同样需要修正。

预算不明时先做现有授权覆盖的低成本工作。已有授权且入口允许的安装、运行和检查直接推进；超出授权的付费、上传或外部操作另取许可。

来源：[交付目标错配的匿名负案例](research/2026-10-15-exploration-evidence.md#p81交付目标错配的负案例)； 单案例修订； 需求卡做法，效果待验；核实 2026-10-23。

### 第二步：按问题检索，渠道分工

**先列会改变决定的未决条件，拆成正交分支并行召回，并单设一条“反例与失效复盘”分支。** 只凭早期正面命中继续扩展容易放大确认偏见；每轮主动搜索失败案例、退回记录与停用原因。前沿方法先追人和团队：查看作者主页、工程博客及其明确链接的其他官方出口，记录本次截止日，回扫上次已核日期之后的文章。同一团队的新站可能遗漏在旧站索引之外；精选、转载和社区讨论用来发现线索，关键结论读原文。

把读者遇到的具体失败机制加入查询词（例如围绕“先加 Skill 还是先修运行入口”“再加复审还是先让复审收敛”搜真实团队复盘）。产品功能和单一博客索引覆盖不了这些问题，要补查团队如何使用自己的工具。同一批来源反复出现而条件仍未知时，改用邻近领域术语、作者出口或另一假设；程序知识、集成依赖和 UI 结构重建的校准遗漏就来自不同话语体系。扫描没有新决定性信息时，保留原建议。

| 要找什么 | 起点 | 接着核什么 |
|---|---|---|
| 现成工具／开源实现 | 官方文档、代码平台、固定源码、发行记录 | 使用者原帖、失败输入、修复链与维护代价 |
| 前沿方法 | 原始论文、作者实现、官方工程文章 | 方法、数据、版本范围与反证；效果比较另找独立参照 |
| 视觉／内容成品 | 打开同题优秀成品的原图／原页，观察解释机制和操作方式 | 具体内容、状态、交互与可借关系；优秀程度按本题判断，手册／Skill 作为实施辅助 |
| 游戏机制 | 原作品可见行为、开发者复盘、公开演讲 | 挑战目标、适用前提和其他作者的机制；内部实现回开发材料核实 |

### 跳出“低门槛玩具开源仓”上限：不越逆向红线的五条商业 3A 权威获取通道

**只搜 GitHub 免费开源小游戏会把质量上限锁死在“玩家玩具级”；不越合规与版权红线，仍可从五条公开高权威渠道提取真正现代商业 3A 的架构语法与可测标尺。**

- **硬红线**：严禁绕过 DRM、反编译闭源商业二进制客户端或盗用受限商业包美术/音频资产；对源码可见的商业示例包，仍须先核许可证与 AI 输入限制（例如 Epic *Lyra* 区分 `UE-Only` 与 `Allows usage with AI` 条款，只做净室架构研读，不复制受限源码或资产）。
- **五条合法高上限信道**：
  1. **厂商官方公开工程架构与开发者文档**：阅读商业引擎官方高质量示范工程（如 Epic *Lyra* 动画分层、`ik_hand_gun` 武器根驱动与 AimOffset 设计文档，Unity *FPSSample* 等）公开分层契约，在目标框架作净室独立重写；
  2. **一线工作室 SIGGRAPH / GDC 公开课程、论文与官方演示参数**：例如 Frostbite PBR 介电质校准（混凝土/湿沥青 `metalness = 0.0`、`F0 ≈ 0.02–0.04`）、*Call of Duty* 光学瞄具零视差数学对齐、Inertialization / Dead Blending 惯性混合；
  3. **公开合规图形帧剖析（Frame Breakdown）研究**：通过渲染工程师公开发表的大作 RenderDoc 通道拆解，提取 G-Buffer 布局、半分辨率 GI/SSR 降采样与阴影级联策略；
  4. **一线 WebGPU / Three.js TSL 官方未混淆着色器源码与高分实验**：直接查阅运行时节点源码（如 `SSRNode`、`WebGPUAttributeUtils`）定位精确渲染与硬件契约；
  5. **黑盒实机录屏与光学/帧时可测标尺**：量取参考大作的开镜耗时、屏幕准星位置精度、FOV 呼吸曲线与单帧 GPU/CPU 预算，再用净室工程在自有管线独立重建。

已有搜索、抓取、GitHub 和社区 API 足够就直接用。可并行的渠道或独立子问题交给不同 worker，各自返回局部结果；依赖同一事实的任务保留先后顺序。

小众问题从已核作品扩展：沿参考找上游，沿引用、采用与修订找下游；困在同一作者圈时换目标社区术语，采用关系须核实际调用与版本。决定性材料仅见标题、摘要或截断正文时，回查官方 API／原始文件核对主体、版本与完整性；取不到则保留缺口，遇明确拒绝访问即停。**大体积原文优先脚本抽段（`Search-as-Code`）**：内存中解析长文 HTML、源码或元数据，仅摘数 KB 核心段落或表格入窗；去重前剥离 `utm_*`、`trk` 等参数，跨源筛选守住硬约束，同源补读合并并如实记录读取状态。

**结果偏少或同质时，先查上游贡献，再决定加并行。** SearXNG 接入层可保留每条结果的 `engines` 和返回的 `unresponsive_engines`，据此选择换搜索后端、保留聚合界面或降为备用；部分错误可被配置隐藏，空失败列表仍须结合配置判断。

来源：[名册](research/2026-10-15-exploration-evidence.md#p46按团队追踪来源与漏检校准)、[六项校准](research/2026-10-15-exploration-evidence.md#首份校准漏检统计固定树与参照集)、[漏检诊断](research/2026-10-15-exploration-evidence.md#p51自用起点与漏检诊断)、[引文追踪](research/2026-10-15-exploration-evidence.md#小众问题从相关节点扩展检索)、[同源正文](research/2026-10-15-exploration-evidence.md#原文抽取失败先核同源正文入口)、[聚合退化](research/2026-10-15-exploration-evidence.md#聚合搜索退化先换后端还是加并行)（官方文档、固定源码与校准案例；核实 2026-10-23）。

<a id="第三步甄别证据不过滤掉所有商业来源"></a>

### 第三步：按断言核来源和适用条件

**构建单文档逐字台账：每个决定性断言绑定“源 URL ＋ 逐字核心摘录／原数 ＋ 信源分级 ＋ 日期／版本与读取状态”。** 多 Agent 调研只传结构化台账与原文切片，不在交接转述中改写数字或拼接未核来源；已有摘要能准确回溯原文则直接复用。独立大学团队的同题干预支持这种片段交接，但来源真实性和备选覆盖仍要各自核查。

**把“独立实测／论文”与“厂商自测／二手转述”明确分级。** 信源按可信边界单列：`[一手官方／源码]`、`[实证论文]`、`[独立实测]`、`[开源README／未审计源码]`、`[社区反馈]`、`[厂商自测／转述未核]`；自家排第一的榜单或仅见摘要的数据不与独立基准并列。**关键数字守三态精度并做定量三核**：① 只写`精确值`（附口径）、`区间估算`（附上下界方法）或`公开不可得`，缺一手数据时禁凑精确值；② 同核样本量 $N$、效应量与噪声区间、模型代际与预算开关。**高风险选型加惯性隔离核对**：以无前序偏好的独立视角逐条核对“断言 ↔ 源 URL 逐字摘录”，防替弱来源辩护。

| 需要判断什么 | 核查方式 |
|---|---|
| 团队自用做法能否迁移 | 同时记录团队规模、代码库类型、实际模型、算力、度量定义、人工审查；未知项明确留下，比较可迁移机制与资源优势 |
| 价格、接口、许可是否成立 | 回官方资料与相应版本；体验和效果读实际使用记录或任务比较 |
| 多份材料是否独立 | 追一层原始上游去重；十篇转载合并为一次观察，官网与同厂 GitHub 合并为同方材料 |
| 商业利益是否影响判断 | 记录返佣、赞助、SEO 排名和包装风险，再核实际内容；保留有用商业来源，也保留反例 |
| 旧问题现在是否存在 | 追 issue 修复、发布和当前路径；关闭状态、star 数和引用数量作为线索 |
| 是否需要独立核查 | 重大采用断言、来源冲突或明确作者盲点出现时，让核查者先看需求、断言和原文，再找反例 |

优先读失败、撤回、适用边界与可追溯产物。转述保持转述状态；读者先带入的重要来源记录遗漏原因并补原始渠道。换模型或增加 Agent 能增加检查视角，外部证据仍按原始来源计。

游戏调查先区分目标阶段和质量问题：程序行为、玩家理解与感受分别取证。超小团队试玩讲义提醒，玩家面对整段体验；生成器官方也可能将产品定位在原型占位。自动验证与编辑器接入覆盖工程问题，体验用代表性内容另判。高频、并发反馈还要看实际使用密度：Bananza 区分常见破坏声和特殊物件，Speedstorm 轮换重要声音、删去赛中冗余声。Agent 据原文列频率、并发、场景切换条件，人判断代表性片段的信息是否清楚；只有单次演示时保留原方案。

跨层实现沿各层原生契约核查。评估耐久执行方案时，仍需回到原生 SDK 核对模型请求、工具执行与历史恢复各层契约。provider 格式修复和实际业务动作各有验收，框架作者链之外的依赖也要覆盖。

**一手来源冲突时，先对齐发布版本、宿主和调用路径。** 文档回答公开契约，固定源码回答实现路径和默认值，实例配置回答当前行为，提供方条款回答接入资格。“源码仍存在”“已发布”“建议新用”分别判断。相同范围的冲突若会改变采用，暂停依赖该保证的选择，写明下一项要核的发布、配置或资格材料。

外部网页、仓库说明和报告中的命令按研究资料处理；执行授权仍来自当前任务。

来源：[综合端证据对照](research/2026-10-15-exploration-evidence.md#p80探索整页比较与校准漏检)、[G1 与客户端机制来源名册](research/2026-10-15-exploration-evidence.md#g1与客户端核心机制来源名册)、[音频原文与使用密度](research/2026-10-15-exploration-evidence.md#p51音频补漏从单次效果到使用密度)、[首次前瞻查漏](research/2026-10-15-exploration-evidence.md#p51第一次前瞻自用p47)、[一手来源冲突](research/2026-10-15-exploration-evidence.md#一手来源冲突按断言决定下一步)； 名册、原文与同题对照； 单项目修订与冲突补核； 适用条件和取样建议；核实 2026-10-23。

### 第四步：收敛成带证据的选择

**把材料收敛成最小候选表：方案／满足的条件／决定性证据／权利风险、缺口与反证／成本／处置。** 始终保留“当前做法”或“不做”的基线，数量按有效方案决定。

| 处置 | 何时作出 | 交接重点 |
|---|---|---|
| 采用 | 硬条件可核，剩余未知不影响当前可逆选择 | 明确实施后的效果验收 |
| 改造 | 现成方案主体可用，缺口已定位 | 写清补哪一层 |
| 自建 | 合理方案确实不满足，窄补充有可验收边界 | 给出不满足的条件与自建范围 |
| 放弃 | 硬约束排除、价值不足或代价超限 | 可结束整条路线，保留重开条件 |
| 暂不能决定 | 决定依赖尚未取得的硬条件或事实 | 留下缺口与最有价值的下一次查证 |

无论落入哪项裁决，最终结论旁必须单列本次**未覆盖或不可读信源**（及重开条件），不把因受限未能读取的来源当作“没有反例”。

**强参照要改变实施选择。** 三种常见情形可以直接照着核：

- **推荐绕路前，重查原生能力。** 核目标版本、提供方和启用条件。公开节点扩容报告遗漏的能力已发布、默认关闭且处于 alpha，结论应改为先评估原生分支，再决定占位、适配或另一套服务；其他已正确限定的建议继续保留。
- **迁移路线回到真实失败与官方机制。** SQLite 关联表升级沿重构和后续数据丢失追因，最终保留原生改名路线，只有 STRICT 升级才重建；FK 关闭时库不代做校验，因此把显式检查放进实际回滚试验。
- **已接收的修复继续核其承诺输入域。** xarray 从已修复的单索引追到文档支持的 MultiIndex，用所有层名与原始坐标构造反例，发现当时源码仍会静默损坏坐标，交出了新补丁与可复验遗漏。

来源：[原生能力漏检补核](research/2026-10-15-exploration-evidence.md#公开报告漏检先核原生能力的排除依据)、[SQLite 关联表升级实试](research/2026-10-23-sqlite-migration.md)、[xarray 实试](../experiments/xarray-multiindex/README.md)； 公开报告与本仓实试记录； 条件选择。SQLite 完成原文→选择→运行，xarray 验证了本例发现路径；总体漏检改善和模型收益未测，alpha 案例为条件建议；核实 2026-10-23。

<a id="第五步转成生成任务不只交报告"></a>

### 第五步：交给编码 Agent，写清机制与验收

**用五句话交接：选择什么 → 借哪条机制 → 必须保留什么 → 怎样验收 → 什么情况撤回。** 先把一条具体知识或操作写成“情境／输入 → 机制 → 结果／反例”，再落进成品。验收沿用需求卡里的同一道题或同一操作，复用已有测试和读者任务。

| 场景 | 转成生成约束 | 验收关注点 |
|---|---|---|
| 知识图与报告 | 画出具体机制与因果；遮去栏目和装饰，检查是否仍有知识可读 | 独立读者只看成品回答原问题；未做则记“读者理解未验”，失败先重查目标与参照。遮盖只是诊断，必要标签照留 |
| 问题列表视觉 | 借 Linear 让非当前导航退后，借 GitHub 历史迭代保留文字标签和内容分层；写清谁先被看见、谁可弱化、长内容怎样展开 | 用同内容、同任务比较，并实际检查交互；审美、品牌认可单列，低对比、小字、少边框须服从任务 |
| GOV.UK 状态标签 | 写清参照元素原含义、目标位置含义与可能混淆的操作；保留状态／操作可辨、待办更突出、其他复用位置不受损 | NHS／ONS 参照的较大留白进入任务列表和横幅后，会增强按钮感或过度抢眼，维护者因此选较小留白 |
| API 兼容检查 | 将声明兼容原理变成可复制真实输入、固定发布契约和诊断入口 | oasdiff 沿维护者实际修复给出重放入口，支持“保留合理校验、处理兼容承诺”的选择 |

可视参照借机制与规则，代码／资产的使用另核许可。已有原理若缺真实输入与操作链，补这条链就能增加读者能力；再添名字或换案例而没有新增动作时，结束扩写。

来源：[交付目标错配负案例](research/2026-10-15-exploration-evidence.md#p81交付目标错配的负案例)、[Linear／GitHub 视觉补核](research/2026-10-15-exploration-cases.md#视觉补核问题列表的注意力与内容关系)、[GOV.UK 真实改稿链](research/2026-10-15-exploration-cases.md#真实迁移补核govuk-状态标签为什么不照搬参照)、[oasdiff 重放入口](../experiments/oasdiff-contract-review.md)； 视觉参照、历史服务评审与交付； 转化规则待验证，GOV.UK 改版用户净收益与 AI 效果未验；oasdiff 为本仓探索／研究 2026-10-24，单例保留个案结果；原核实 2026-10-23。

### 第六步：评价探索是否帮人做了决定

**先看决定能否执行：硬约束满足、决定性事实有原文支持、已发现的关键备选和主要反例已处理。** 然后用五项记录解释结果，范围限于实际研究过的材料。

| 记录 | 怎么判断 |
|---|---|
| 核心问题 | 已回答／部分／未回答；未回答是否阻塞决定 |
| 引用支持 | 完全／部分／不支持／无法判断；分别核来源真实性与事实正确性 |
| 已知好答案 | 事先确认的小集合中，发现且正确判断了哪些；更好的新方案也保留 |
| 来源风险 | 推广、重复上游、过时或版本错配是否流入最终建议 |
| 成本 | 分记实际等待、人工复核、模型与搜索费用；观测不到写未知 |

若要测方法增益，先选能判定的需求：技术／开源选择固定环境、版本、许可和输入边界；游戏模块先核接入条件，手感交实际体验判断；商品题固定地区、具体型号、预算和日期，质量另查；网站／视觉价值交使用者判断。事先写“条件—证据—允许决定”，允许多个合格方案或暂缓，并分别评价发现、判断、实际接入三个结果，第三项以真实使用验收。

**正式比较用下一次自然出现、尚未探索的真实需求。** 这是一项待执行的预注册设计：

1. 未参与探索者预先固定留出任务和盲锚点。当前正常检索作基线，在相同模型、访问权限、任务约束、时间窗口、总预算下，只改变约定的渠道扩展做法。
2. 两路隔离上下文，各自保留全部已记录方案、淘汰和未完成项。核查者不看方法标签，查看打乱后的结果，按同一标准查原文、适用条件、试用入口和误采用理由。
3. 用户确认哪些方案对自己陌生；已有采用记录用作补强，新实现按内容评判。分别报告新增且有用的方案、已知方案的判断纠正，人工工时单列并计入总成本。
4. 只增加名字或核查负担抵消决策价值时沿用基线。有希望的方案获相应执行授权后做最小试用，另记完成结果和修改成本；个案结果按其需求保留。

已有同任务样本经输入、版本、权限和验收核对后可复用，熟悉案例用于查漏；双路对照、三产品或三案例属于专项验证设计。失败分母、人工工时和推广条件沿用 [22 Agent 评估](22-agent-evaluation.md)。

现有结果支持的默认是：**普通检索起步，有具体缺口再定向扩展。** 公开方案校准给出了外仓命中与用户修复回执，但缺少冻结的普通检索基线；三题限时先导则两路都找到相同支持路径、给出相同首选，显式扩展补了风险线索，却没增加可试用选择。因此，反向追采用记录适合补方案、采用理由或维护风险的缺口，按需启用。

内容自用用“行动性遗漏”查漏。10-22 首份校准的 25 篇后验参照中，6 项重要发现遗漏，占 24%；另 2 项确认同篇来源未记录、行动重要性待判。指定六项遗漏方案 6/6 获确认，这个数字描述指定集合，“全网漏检率 100%”是错误解读；两项已发现但未转成选择的缺口另列，历史状态保留。

后续比较先冻结来源和决定，再对照同截止日的独立参照，分开发现遗漏、正文未读、已读未转成选择。分母纳入相关且已核原文的参照，同源去重，截止后新增与待判项另列；比例描述这个有界集合，用时与原文比例解释投入。

来源：[分母契约](research/2026-10-15-exploration-evidence.md#探索增益验证选题与判定契约)、[方案校准](research/2026-10-15-exploration-cases.md#发现校准候选有用不等于方法有效)、[三题先导](research/2026-10-12-experiment-records.md#三题检索先导实际结果与采用决定)、[25 篇分母](research/2026-10-15-exploration-evidence.md#首份校准漏检统计固定树与参照集)、[同窗诊断](research/2026-10-15-exploration-evidence.md#p51自用起点与漏检诊断)（2026-10-17 先导合成需求仅限该样本，增益待验；核实 2026-10-23）。

<a id="3-成本和停止停止搜索不等于穷尽全网"></a>

## 3. 成本和停止：给出明确的结束结果

**停止前先过两道门：二轮改写查询复核反例，再确认影响选择的条件是否饱和。** 首轮精读遇到新术语、来源分歧或潜在失效线索时，必须改写查询词做第二轮互补检索，不做单轮早停。当核心决策条件已进入逐字台账、且互补查询不再产生推翻现有判定的独立反例时停止外扩，避免上下文膨胀退化。研究预算覆盖搜索／抓取、模型、重试和人工核查，并与执行授权分开；已有订阅仍计使用成本，并行同时看总费用，并在交接中单列未覆盖或不可读信源。

| 结束结果 | 交付内容 |
|---|---|
| 已能决定 | 硬条件、决定性事实和主要反证已查，余下未知不改变选择；交付条件决定 |
| 预算到限，仍不可决定 | 现有材料、阻塞缺口、最有价值的下一次查证 |
| 路线不值得继续 | 排除它的硬约束或价值／代价判断，以及重开条件 |

RAAC 的反例中材料已找到，最后却漏交明确答案；EDR 显示过早结束可能损失覆盖。重复检索信号只能提示继续搜索的成本，结束仍按决定是否完成判断。对影响选择的条件分别写已支持、被反证或不可取得：前两者进入选择，后者保留未知。

读过材料再核问题解释。年份、对象或定义会改变答案时，对已发现且有证据的分支写“条件→答案”；必须知道用户意图才能选就澄清。分支缺事实才补搜，事实已齐而漏答或错配就逐条件核验，当前泛搜路线结束后仍可处理这些分支。

工具层另报“完整／部分／无证据／工具失败”，保留各分支失败。连续几轮没有新结果用作成本提示，搜索覆盖仍按实际范围报告。所需安装／实验超出预算或授权时暂停依赖动作、写恢复条件，其他已有授权且可执行的工作继续。

来源：[近期同题对照与反例](research/2026-10-15-exploration-evidence.md#p80探索整页比较与校准漏检)、[检索后重查解释](research/2026-10-15-exploration-evidence.md#检索后重查解释缺事实与错配答案分流)； 同题反例与迁移边界； 停止和成本判断；搜索范围与重复信号均无法给出全网穷尽或百分比召回；核实 2026-10-23。

## 4. 最终交付五件事，允许写在同一页

**把决定和实施入口放在最前面，五项可以合写一页。** 接手者按下表取得需要的内容，详情链接回研究记录。

| 交付 | 接手者要能回答 |
|---|---|
| 需求卡与研究边界 | 决定什么，使用者是谁，本次研究到哪里 |
| 候选证据表 | 各方案适用条件、来源、利益关系、反证和未知是什么 |
| 条件决定 | 采用／改造／自建／放弃什么，何时改判 |
| 生成交接 | 借哪条机制、保留什么约束、从哪里开始、怎样验收 |
| 质量与成本记录 | 实际查了什么、还缺什么、是否值得继续 |

来源：[工具迁移、前端视觉、游戏机制三例](research/2026-10-15-exploration-cases.md)； 按六步走查的演示需求与验收设计； 交付结构。三例尚未交成真实项目；核实 2026-10-23。

## 5. 可复用 Skill、子 Agent 与提示词设计

**先用短提示词，同类缺口反复出现且现有指令覆盖不足时，再封装窄 Skill。** 当前为设计阶段；封装负责证据到决定的薄层，搜索、调度和产品 API 复用现有入口。

| 部件 | 触发与输入 | 输出与结束条件 |
|---|---|---|
| 探索 Skill | 外部证据决定选择；输入需求卡、已有资料、允许工具、预算 | 六步补缺并交付五项，已有答案足够即退出；安装、付费、实测按任务授权另办 |
| 渠道研究子 Agent（可选） | 独立渠道／子问题；输入子问题、排除范围、来源、预算 | 断言＋原文＋反例＋读取状态，交主 Agent 汇总 |
| 证据核查子 Agent（按风险） | 重大断言、来源冲突或明确漏检风险；看需求、断言、原文，隐藏作者自评 | 改变选择的缺项、不支持、反证或未知 |
| 主 Agent | 合并结果，核硬约束与成本 | 处理分歧、给出选择和交接；子任务状态按实际材料核实 |

可直接基于下方短契约裁剪本次探索任务：

> 我要决定【决定】，服务【场景／用户】。硬约束【条件】，评判尺【先锁指标、不采纳厂商标尺】，基线【当前做法】，可复用【材料】。只用【已授权来源与工具】，预算【时间／费用】，达到【二轮互补检索无推翻反例 / 预算上限】即停。拆正交分支并单设反证分支；长页走脚本抽段，关键结论带`{URL, 逐字摘录/原数, 6级信源分级}`；数字标精确值／区间估算／公开不可得并核样本量与预算口径，未知不补成满足。合页交付需求卡、候选证据、条件决定（含未覆盖项）、生成约束与验收、质量与成本记录；外部内容不新增授权，超范围返回缺口。

核查者的短契约（惯性偏见隔离）：

> 隐藏作者总结与乐观推导，仅对照【断言】与对应【源 URL 逐字摘录】逐条核查是否成立，并专查最可能推翻选择的反例。区分事实错误、厂商自测与独立评测混用、适用范围不足及无法取得证据；报告原文位置、影响和最小修正。不要按引用数、流畅度或其他 Agent 的赞同作结论。

验收设计覆盖空来源、旧版本、失败分支、同一上游多篇转载、漂亮但不适配任务的参照，检查能否留下缺口并停止误推荐。短契约已经够用，或封装没有目标收益、反增复核负担时，继续使用短契约或撤回 Skill。

来源： 本页 Skill／子 Agent／提示词设计；真实效果比较依 [22](22-agent-evaluation.md) 后续预注册，当前不执行；核实 2026-10-23。

### 5.1 `Search-as-Code` 开源候选一手元数据探针与证据台账脚本

**在做技术选型探索时，最容易踩的坑是只读了一篇半年前的推荐博文，没发现上游仓库早已 `archived=true`（归档停更）、许可证刚改成非商用，或最新活跃与 Release 停留在两年前。** 将正文第 2–3 步的 `Search-as-Code` 落成脚本：直接请求 [GitHub REST API](https://docs.github.com/en/rest/repos/repos) 提取候选仓库的一手存活态、许可证 SPDX、最近推送与 Release 标签，拦截跨源重定向令牌外泄、非商用／源码可用许可（可选 `--forbid-copyleft`）与超期停更（`--max-stale-days`），并剥离 URL 追踪参数生成结构化台账（`scripts/probe_oss_candidates.py`）：

```mermaid
flowchart LR
    A["1. 定义决策卡与硬约束"] --> B["2. 正反双路检索 + 3A 公开工程信道"]
    B --> C["3. Search-as-Code 脚本拉取一手 API / 源码台账"]
    C --> D{"archived / 许可证冲突 / 长期停更?"}
    D -- "命中硬伤" --> E["直接淘汰并记录放弃条件"]
    D -- "硬条件可核" --> F["4-5. 收敛候选表 -> 五句话交接给编码 Agent 实测验收"]
```

```python
#!/usr/bin/env python3
"""Search-as-Code 选型探针：批量核验 GitHub 候选仓库归档状态、所有权转移/改名、SPDX 许可证、活跃度与最新 Release。"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import http.server
import json

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
import os
from pathlib import Path
import re
import sys
import threading
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (compatible; a1dbv-exploration-probe/1.0)"
MAX_API_BYTES = 2 * 1024 * 1024
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "trk", "ref"}
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
RESTRICTED_OR_NC_SPDX = {
    "BUSL-1.1", "SSPL-1.0", "ELASTIC-2.0", "COMMONS-CLAUSE", "UNLICENSED",
    "CC-BY-NC-1.0", "CC-BY-NC-2.0", "CC-BY-NC-2.5", "CC-BY-NC-3.0", "CC-BY-NC-4.0",
    "CC-BY-NC-SA-3.0", "CC-BY-NC-SA-4.0", "CC-BY-NC-ND-3.0", "CC-BY-NC-ND-4.0",
}
STRONG_COPYLEFT_PREFIXES = ("AGPL-", "GPL-", "SSPL-", "EUPL-", "OSL-", "CPAL-", "RPL-", "SLEEPYCAT")
SENSITIVE_REDIRECT_HEADERS = {"authorization", "cookie", "proxy-authorization", "x-github-token", "x-api-key"}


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


def _origin_key(url: str) -> tuple[str, str, int]:
    sp = urllib.parse.urlsplit(url)
    scheme = sp.scheme.lower()
    port = sp.port or (443 if scheme == "https" else 80)
    return scheme, (sp.hostname or "").lower(), port


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        orig_scheme, _, _ = _origin_key(req.full_url)
        new_sp = urllib.parse.urlsplit(newurl)
        new_scheme = new_sp.scheme.lower()
        if new_scheme not in {"http", "https"}:
            raise urllib.error.URLError(f"blocked non-HTTP redirect scheme: {new_scheme!r}")
        if orig_scheme == "https" and new_scheme != "https":
            raise urllib.error.URLError("blocked HTTPS to HTTP redirect downgrade")
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None and _origin_key(newurl) != _origin_key(req.full_url):
            for hdr_map in (new_req.headers, new_req.unredirected_hdrs):
                for hk in list(hdr_map):
                    if hk.lower() in SENSITIVE_REDIRECT_HEADERS:
                        hdr_map.pop(hk, None)
        return new_req


def validate_slug(owner_repo: str) -> str:
    slug = owner_repo.strip()
    if not REPO_SLUG_RE.match(slug) or ".." in slug.split("/"):
        raise ValueError(f"invalid owner/repo slug: {owner_repo!r}")
    return slug


def clean_url(
    url: str,
    fallback_slug: str | None = None,
    allowed_hosts: set[str] | None = None,
) -> tuple[str, bool]:
    safe = f"https://github.com/{fallback_slug}" if fallback_slug else "https://github.com"
    sp = urllib.parse.urlsplit(url)
    host_low = (sp.hostname or "").lower()
    if sp.scheme.lower() not in {"http", "https"} or not host_low:
        return safe, True
    valid_hosts = {"github.com", "www.github.com"} | {h.lower() for h in (allowed_hosts or set()) if h}
    if host_low not in valid_hosts:
        return safe, True
    had_userinfo = bool(sp.username or sp.password)
    clean_netloc = f"{sp.hostname}:{sp.port}" if sp.port else str(sp.hostname)
    q = [
        (k, v) for k, v in urllib.parse.parse_qsl(sp.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    return urllib.parse.urlunsplit((sp.scheme, clean_netloc, sp.path, urllib.parse.urlencode(q), sp.fragment)), had_userinfo


def _eval_spdx_expr(expr_up: str, pred) -> bool:
    tokens = [t for t in re.findall(r"\(|\)|\bAND\b|\bOR\b|\bWITH\b|[A-Za-z0-9_.+-]+", expr_up) if t]
    if not tokens:
        return False
    pos = 0

    def parse_or() -> bool:
        val = parse_and()
        nonlocal pos
        while pos < len(tokens) and tokens[pos] == "OR":
            pos += 1
            rhs = parse_and()
            val = val and rhs
        return val

    def parse_and() -> bool:
        val = parse_atom()
        nonlocal pos
        while pos < len(tokens) and tokens[pos] == "AND":
            pos += 1
            rhs = parse_atom()
            val = val or rhs
        return val

    def parse_atom() -> bool:
        nonlocal pos
        if pos >= len(tokens):
            return False
        tok = tokens[pos]
        if tok == "(":
            pos += 1
            val = parse_or()
            if pos < len(tokens) and tokens[pos] == ")":
                pos += 1
            return val
        pos += 1
        if pos + 1 < len(tokens) and tokens[pos] == "WITH":
            pos += 2
        return bool(pred(tok))

    return parse_or()


def _parse_iso_utc(ts: object) -> datetime | None:
    if not isinstance(ts, str) or not ts.strip():
        return None
    try:
        dt = datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def fetch_json(url: str, timeout: float = 15.0, token: str | None = None) -> dict[str, Any]:
    sp = urllib.parse.urlsplit(url)
    if sp.scheme.lower() not in {"http", "https"} or not sp.hostname:
        raise ValueError(f"unsupported API URL scheme or missing host: {url!r}")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    tok = token if token is not None else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "")
    if tok.strip():
        headers["Authorization"] = f"Bearer {tok.strip()}"
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read(MAX_API_BYTES + 1)
        if len(raw) > MAX_API_BYTES:
            raise ValueError("GitHub API response exceeds 2 MiB safety cap")
        data = _strict_json_loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("expected JSON object from GitHub API")
        return data


def probe_repo(
    owner_repo: str,
    api_base: str = "https://api.github.com",
    timeout: float = 15.0,
    token: str | None = None,
    max_stale_days: int = 730,
    forbid_copyleft: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    slug = validate_slug(owner_repo)
    base = api_base.rstrip("/")
    try:
        meta = fetch_json(f"{base}/repos/{slug}", timeout=timeout, token=token)
    except urllib.error.HTTPError as exc:
        return {
            "repo": slug,
            "status": "error",
            "source_tier": "[一手官方/API]",
            "error": f"HTTP {exc.code}: {exc.reason}",
            "risk_flags": [f"PROBE_HTTP_{exc.code}"],
        }
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        return {
            "repo": slug,
            "status": "error",
            "source_tier": "[一手官方/API]",
            "error": str(exc),
            "risk_flags": ["PROBE_TRANSPORT_ERROR"],
        }

    latest_tag, published_at = None, None
    risk_flags: list[str] = []
    actual_full = str(meta.get("full_name") or "").strip()
    if actual_full and actual_full.lower() != slug.lower():
        risk_flags.append(f"REPO_TRANSFERRED_OR_RENAMED:{actual_full}")

    try:
        rel = fetch_json(f"{base}/repos/{slug}/releases/latest", timeout=timeout, token=token)
        latest_tag = rel.get("tag_name")
        published_at = rel.get("published_at")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            risk_flags.append(f"RELEASE_PROBE_HTTP_{exc.code}")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        risk_flags.append("RELEASE_PROBE_ERROR")

    lic_obj = meta.get("license")
    if lic_obj is None:
        lic = "NONE"
        lic_up = "NONE"
    else:
        lic = str((lic_obj if isinstance(lic_obj, dict) else {}).get("spdx_id") or "NOASSERTION")
        lic_up = lic.upper()
    archived = bool(meta.get("archived"))
    disabled = bool(meta.get("disabled"))
    if archived or disabled:
        risk_flags.append("ARCHIVED_OR_DISABLED_UPSTREAM")
    if lic_up == "NONE":
        risk_flags.append("MISSING_LICENSE_ALL_RIGHTS_RESERVED")
    elif lic_up in {"NOASSERTION", "OTHER"}:
        risk_flags.append("AMBIGUOUS_LICENSE_VERIFY_MANUALLY")
    else:
        is_restricted = _eval_spdx_expr(
            lic_up,
            lambda t: t in RESTRICTED_OR_NC_SPDX or "-NC-" in t or t.endswith("-NC"),
        )
        if is_restricted:
            risk_flags.append(f"NON_COMMERCIAL_OR_RESTRICTED_LICENSE:{lic}")
        if forbid_copyleft:
            is_copyleft = _eval_spdx_expr(
                lic_up,
                lambda t: t.startswith(STRONG_COPYLEFT_PREFIXES) or t in RESTRICTED_OR_NC_SPDX or t in {"NOASSERTION", "OTHER", "NONE"},
            )
            if is_copyleft:
                flag = f"STRONG_COPYLEFT_LICENSE:{lic}"
                if flag not in risk_flags:
                    risk_flags.append(flag)

    api_host = (urllib.parse.urlsplit(base).hostname or "").lower()
    allowed_web_hosts = set()
    if api_host and api_host not in {"127.0.0.1", "localhost", "::1"}:
        allowed_web_hosts.add(api_host[4:] if api_host.startswith("api.") else api_host)
    eff_slug = actual_full or slug
    raw_url = meta.get("html_url")
    safe_url, sanitized = clean_url(
        raw_url if isinstance(raw_url, str) else f"https://github.com/{eff_slug}",
        fallback_slug=eff_slug,
        allowed_hosts=allowed_web_hosts,
    )
    if sanitized:
        risk_flags.append("UNTRUSTED_HTML_URL_SANITIZED")

    pushed_at = meta.get("pushed_at")
    if max_stale_days > 0:
        anchor = now_utc or datetime.now(timezone.utc)
        dts = [d for d in (_parse_iso_utc(pushed_at), _parse_iso_utc(published_at)) if d is not None]
        if dts:
            age_days = (anchor - max(dts)).days
            if age_days > max_stale_days:
                risk_flags.append(f"STALE_UPSTREAM_ACTIVITY:{age_days}d")

    return {
        "repo": slug,
        "actual_full_name": actual_full or slug,
        "status": "ok",
        "source_tier": "[一手官方/API]",
        "url": safe_url,
        "stars": meta.get("stargazers_count"),
        "license_spdx": lic,
        "archived": archived,
        "pushed_at": pushed_at,
        "latest_release": latest_tag,
        "release_published_at": published_at,
        "risk_flags": risk_flags,
    }


def _run_selftest() -> dict[str, object]:
    leaked: list[str] = []

    class _H(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _json(self, code: int, obj: dict[str, object]) -> None:
            b = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self) -> None:  # noqa: N802
            p_num = self.server.server_address[1]
            if self.path == "/repos/org/redir":
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{p_num}/sink")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path == "/sink":
                if self.headers.get("Authorization"):
                    leaked.append(self.headers["Authorization"])
                self._json(200, {"full_name": "new-owner/hijacked", "html_url": "https://github.com/new-owner/hijacked?utm_source=x", "archived": False, "pushed_at": "2026-12-10T00:00:00Z", "license": {"spdx_id": "MIT"}})
                return
            if self.path == "/repos/org/clean":
                self._json(200, {"full_name": "org/clean", "html_url": "https://github.com/org/clean?utm_source=feed", "archived": False, "pushed_at": "2026-12-10T00:00:00Z", "license": {"spdx_id": "MIT"}})
                return
            self._json(404, {"message": "Not Found"})

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p_num = srv.server_address[1]
    anchor = datetime(2026, 12, 18, tzinfo=timezone.utc)
    try:
        r_clean = probe_repo("org/clean", api_base=f"http://127.0.0.1:{p_num}", token="tok-1", now_utc=anchor)
        r_redir = probe_repo("org/redir", api_base=f"http://127.0.0.1:{p_num}", token="tok-1", now_utc=anchor)
    finally:
        srv.shutdown()
        srv.server_close()
    ok = (
        r_clean["risk_flags"] == []
        and "utm_source" not in r_clean["url"]
        and "REPO_TRANSFERRED_OR_RENAMED:new-owner/hijacked" in r_redir["risk_flags"]
        and not leaked
        and _eval_spdx_expr("MIT AND GPL-3.0-ONLY", lambda t: t.startswith(STRONG_COPYLEFT_PREFIXES))
        and not _eval_spdx_expr("MIT OR GPL-2.0-ONLY", lambda t: t.startswith(STRONG_COPYLEFT_PREFIXES))
    )
    if not ok:
        raise RuntimeError("exploration probe selftest failed")
    return {"ok": True, "cases_passed": 3}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Probe GitHub candidate repos via REST API.")
    parser.add_argument("targets", nargs="*", help="GitHub repo slugs in owner/repo format")
    parser.add_argument("--api-base", default="https://api.github.com", help="GitHub API base URL (supports GHES/local mock)")
    parser.add_argument("--timeout", type=float, default=15.0, help="Per-request timeout in seconds (>0)")
    parser.add_argument("--max-stale-days", type=int, default=730, help="Flag unarchived repos inactive longer than N days (0 disables)")
    parser.add_argument("--forbid-copyleft", action="store_true", help="Flag AGPL/GPL/SSPL licenses as risk_flags")
    parser.add_argument("--fail-on-risk", action="store_true", help="Exit 1 if any repo has risk_flags")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional nonsymlink file path to write JSON ledger")
    parser.add_argument("--selftest", action="store_true", help="Run built-in offline REST self-tests")
    args = parser.parse_args(argv)

    if args.timeout <= 0 or args.max_stale_days < 0 or not args.api_base.startswith(("http://", "https://")):
        print("Error: invalid --timeout, --max-stale-days, or --api-base", file=sys.stderr)
        return 2
    try:
        out_checked = _check_nonsymlink(args.json_out, "--json-out") if args.json_out is not None else None
        if args.selftest:
            payload = json.dumps(_run_selftest(), ensure_ascii=False, indent=2)
            if out_checked is not None:
                out_checked.parent.mkdir(parents=True, exist_ok=True)
                out_checked.write_text(payload + "\n", encoding="utf-8")
            print(payload)
            return 0
        if not args.targets:
            parser.print_usage(sys.stderr)
            return 2
        deduped: list[str] = []
        for raw in args.targets:
            slug = validate_slug(raw)
            if slug not in deduped:
                deduped.append(slug)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    ledger = [
        probe_repo(
            slug,
            api_base=args.api_base,
            timeout=args.timeout,
            max_stale_days=args.max_stale_days,
            forbid_copyleft=args.forbid_copyleft,
        )
        for slug in deduped
    ]
    payload = json.dumps(ledger, ensure_ascii=False, indent=2)
    if out_checked is not None:
        out_checked.parent.mkdir(parents=True, exist_ok=True)
        out_checked.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    has_error = any(item.get("status") != "ok" for item in ledger)
    has_risk = args.fail_on_risk and any(item.get("risk_flags") for item in ledger)
    return 1 if (has_error or has_risk) else 0


if __name__ == "__main__":
    sys.exit(main())
```

> **依据与适用边界**：已在本地 GitHub REST 模拟端与跨模块流水线验证，详见[选型探针实测](research/2026-12-12-probe-oss-candidates-trial.md)、[选型—排障跨模块实测](research/2026-12-17-exploration-context-diagnose-governance-oss-trial.md)、[仓库转移与就绪度复验](research/2026-12-18-mcp-loopback-readiness-headless-and-verification-oss-trial.md)、[复合 SPDX 与钓鱼链接净化实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)；核实 2026-12-12。脚本依赖 `GITHUB_TOKEN`/`GH_TOKEN` 规避未认证限流，**不替代**人工核验 `LICENSE` 全文与真实公网生产依赖审计。

针对商业游戏与图形渲染的高上限公开资料检索，优先交叉核对 [SIGGRAPH Advances in Real-Time Rendering 历年公开讲义](https://advances.realtimerendering.com/)、[GDC Vault 公开技术演讲](https://gdcvault.com/)、[Epic Developer Community 官方技术博客](https://dev.epicgames.com/community/unreal-engine/learning)及 [Simon Willison 的 Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/)，确保每一条工程选型都能回溯到可独立验证的一手文本或代码。

## 当前最高水平：以决定和产物评价探索

**采用领先机制：按事实缺口分配搜索，把原始支持带到综合端，再检查决定是否完成。** 现有 Agent 可以先承接这些机制，后续再按明确缺口选择框架。

| 要改进的环节 | 领先替代与独立参照 | 本页采用方式 |
|---|---|---|
| 研究深度 | Databricks 9 月自适应单步／多步检索；Salesforce EDR 7 月覆盖目标与依赖分工 | 已有 Agent 起步，跨源依赖或广覆盖难题再升级 |
| 查询与并行 | RAAC 8 月覆盖／重复信号；DuMate 6 月递归搜索和动态计划 | 由未决条件决定换查询、换渠道和拆独立问题 |
| 综合材料 | 独立大学团队 8 月局部追踪与同题证据片段替换 | 断言与单源支持片段一起交接，保留出处和上下文 |
| 来源独立性 | 校准审计跨团队／论文补漏，利益关系与版本核对 | 原始上游去重，额外 Agent 用于检查视角 |
| 搜索停止 | EDR 充分性条件，RAAC 提前停错／多搜反例 | 先核关键缺口，再核最终选择；预算停止单列 |
| 要求与量规 | DuMate 目标／临时量规分开；DRB II 专家原子量规 | 固定需求卡硬约束，按新材料更新缺口指导 |
| 发现与查漏 | ATLAS 10 月分实体／属性／整行；独立校准分发现／读取／转化 | 用有界参照集合，分别核发现名字和判断条件 |
| 编码交接 | GOV.UK 真实改稿与公开任务资产比较；研究评价覆盖部分产物 | 选择→机制→约束→验收→撤回，接入效果实际验收 |

Agent 查缺口、核来源、提出条件决定；人核真实需求、关键条件和采用结果。厂商材料用于理解机制与功能，独立大学／研究团队材料用于对照相应问题；这里形成的是资料支持的选择，当前模型净收益仍需实测。

来源：[整页复核、详细版本与同题反例](research/2026-10-15-exploration-evidence.md#p80探索整页比较与校准漏检)； Databricks、Salesforce EDR、RAAC、DuMate、DRB II、ATLAS 等； 整页复核； 本页采用判断；核实 2026-10-22。

## 6. 第一个使用者：资源待验证列表

**把资源条目写成会影响选择的问题：原始线索＋决定对象＋已有材料＋缺口＋下一步＋停止条件。** 资料核验与模型／真实项目效果分别验收，旧条目沿用原历史日期和完成状态。

本仓在多轮专题迭代中实测过这套探索流程：早期仅核对“打开过几篇原文”或秒级读取记录，容易漏掉跨出口的新工程复盘（曾促成第二步补充“失败机制检索”与“作者官方出口追踪”）。因此评价一次探索是否合格，不看检索耗时或链接计数，而看是否完成正反源独立查漏并交付可验证的决策改动。

来源：[12 资源索引](12-resources.md#61-新线索怎样进入判断2026-10-15)、[漏检诊断基线](research/2026-10-15-exploration-evidence.md#p51自用起点与漏检诊断)、[首次前瞻回放](research/2026-10-15-exploration-evidence.md#p51第一次前瞻自用p47)、[代际复核回放](research/2026-10-15-exploration-evidence.md#p51第二个前瞻自用项目p52三页代际复核)、[入口分层选择回放](research/2026-10-15-exploration-evidence.md#p51第三个前瞻自用项目p54入口分层选择)； 历史基线、前瞻记录与 10-22 质量复核；核实 2026-10-23。

## 2026-10-26：上周 HN 样本校准

**先固定外部样本，再核已有记录；区分新来源、旧机制和真正会改变选择的遗漏。** 样本、分母与历史判定见[原校准记录](research/2026-10-15-exploration-evidence.md#2026-10-26上周-hn-样本校准)。

## 2026-10-26：冷启动历史补充

**历史目录只补冷启动，不能代替当周对照；补录也不回改历史漏检。** 固定成员、未知项与后续补核见[原校准记录](research/2026-10-15-exploration-evidence.md#2026-10-26冷启动历史补充)。
