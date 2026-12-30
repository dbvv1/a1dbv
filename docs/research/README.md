# 研究依据：四条主线与具体建议

**持续前沿探索：** [按开发问题查模块知识](frontier/README.md)，所有高价值知识均汇入模块；顶级整篇文章额外保留精读。 [年底 16 篇历史批次索引](2026-12-25-frontier-practice.md)保留全部旧入口与固定历史来源。

> 方向以 [AGENTS 方向锚点](../../AGENTS.md#方向锚点由用户维护agent-只能提出修改建议不得自行改写本节) 为准；本目录归档主干专题与游戏分支背后的固定来源、反证与验证范围。

四条主线：一，发现值得做的软件；二，额外能力何时值得加；三，第二次、第五次修改仍然可靠；四，交付给使用者和下一位维护者。具体待解问题见 [BACKLOG](BACKLOG.md#四条长期任务以真实开发结果组织研究)；当前状态见 [TASKS](../collaboration/TASKS.md)，历史执行归属见 Git 历史和 [协作归档](../collaboration/archive/README.md)。

## 选题与证据

研究以会改变具体开发决策的问题为单位，不能用工具、文章或记录数代替结果。配置与源码证明机制，实际使用及后续修改才能支持净收益；同一来源的文章、视频和仓库不算独立样本。主干正文保留可采取的建议、主要依据与一句关键限制，本目录保存固定来源、反证与验证范围。

## 开放式探索

采用方法见 [25 AI 探索任务](../25-ai-exploration.md)；[产品与评测依据](2026-10-15-exploration-evidence.md)记录固定实现、反例与适用边界，[三类纸面案例](2026-10-15-exploration-cases.md)检验方法能否导出条件约束。

## 游戏动态事实表

统一入口在此，事实行留在各 WP 的既有记录中，避免把同一价格和条款复制成两份真相。每行记录具体事实、来源、核实日期、采用影响与下一次复核日期／触发；2026-11-14 是建议文档复核点，实际选型、付费、换模型或发行更早发生时提前复核，不表示已建立自动监控。固定 SHA 的历史机制与当前服务事实分开。

| 范围 | 事实表与来源记录 | 覆盖范围与边界 |
|---|---|---|
| 2D 型号、透明输出、价格与模型许可 | [WP2](2026-10-14-game-wp2-2d-assets.md) | 已归档：35 行，含像素工具及条款生效窗口，失访项保留限制 |
| 3D 服务、权重及程序处理 | [WP3](2026-10-14-game-wp3-3d-assets.md) | 已归档：22 行，价格／合同冲突及权重失访不默认放行 |
| 动画／绑定 | [WP4](2026-10-14-game-wp4-animation.md) | 已归档：22 行，含融资门槛与自动化限制 |
| 材质／特效 | [WP5](2026-10-14-game-wp5-material-effects.md) | 已归档：15 行，保留地区价格与训练条款冲突 |
| 音频 | [WP6](2026-10-14-game-wp6-audio.md) | 已归档：20 行，通知期不作供应 SLA |
| 视频及遗漏商业候选 | [WP7](2026-10-14-game-wp7-video.md) | 已归档：16 行，原厂条款／地区失访维持条件排除 |
| Unity 原生生成器 | [WP9](2026-10-14-game-wp9-engine-handoff.md#84-动态事实表) | 已归档：具体账户点击条款仍未读取，商业生产不默认放行 |
| Steam 披露、Playtest 与发行流程 | [WP12](2026-10-14-game-wp12-indie-roadmap.md#六阶段-f-动态事实补核2026-10-14) | 三篇官方公开正文已补核；非实际后台审核 |
| 风格训练与模块商业条件 | [WP8](2026-10-14-game-wp8-style-consistency.md)、[WP10](2026-10-14-game-wp10-client-modules.md)、[WP11](2026-10-14-game-wp11-gameplay-architecture.md) | Scenario 训练资格、UE issue 状态与 Opsive 采购冲突补核；固定历史源码不重算 |
| 跨领域授权及发布渠道 | [WP1](2026-10-14-game-wp1-licensing.md) | 已补 Meshy／Eleven Music／Suno及新增候选、四类平台门槛；具体订单／失访合同不代签约清权 |

条目处于补核中、来源失访或订单条件待定时，不把“已有表格”写成全部核实；不能清权的候选保留隔离条件或撤出默认推荐。

## 游戏工作包研究

从[七阶段路线图](../../domains/game-dev/06-indie-roadmap.md)进入采用建议；WP0–13各一份研究记录，共14份，当前进展见 [TASKS](../collaboration/TASKS.md)。

- [WP12 独立游戏路线图](2026-10-14-game-wp12-indie-roadmap.md)：真人反馈与跨系统二改先于扩量，渠道准备前移；七阶段分工和收窄／停止条件

- [WP13 游戏Agent配置](2026-10-14-game-wp13-agent-config.md)：将导入身份、取消所有者、定义/实例与旧档边界写入现有模板，不新增Hook或框架

- [WP7 视频与过场](2026-10-14-game-wp7-video.md)：先比删除/静态/引擎镜头，Omni与Veo模式边界、Aleph范围计价、LTX固定源码与跳过恢复反例

- [WP5 材质与特效](2026-10-14-game-wp5-material-effects.md)：共同参数源与运行时时间，固定CLI/XR源码、CC0旧包/AI输入许可边界及真实采用反证

- [WP4 动画与绑定](2026-10-14-game-wp4-animation.md)：骨架与动作契约、商业改版/许可、固定重定向脚本反证及2D路线

- [WP8 跨资源一致性](2026-10-14-game-wp8-style-consistency.md)：同源复用、内容与风格分验，固定seed/缓存失效/QA放行反例与训练摊销

- [WP6 音频](2026-10-14-game-wp6-audio.md)：事件/段落/台词ID与最新型号，参数化噪声、局部编辑和声音下架的反证

- [WP3 3D资产](2026-10-14-game-wp3-3d-assets.md)：原生低模商业入口、固定处理库、作者产物与依赖许可反证；静态/场景/角色分开

- [WP11 Gameplay架构](2026-10-14-game-wp11-gameplay-architecture.md)：固定实例/退出契约，比较HFSM、BT、GAS和局部ECS；保留真实修改与许可反证

- [WP10 客户端核心模块](2026-10-14-game-wp10-client-modules.md)：11模块选择及取消/池复用、存档迁移、输入重入反证

- [WP0 盘点与缺口](2026-10-14-game-wp0-inventory.md)：38个既有文件逐项映射，后续按[任务书](../collaboration/game-taskbook.md)推进

- [WP1 授权与商用门槛](2026-10-14-game-wp1-licensing.md)：代码、权重、输出及渠道分别核对

- [WP2 2D资产](2026-10-14-game-wp2-2d-assets.md)：近期参考编辑/透明能力与许可反证、原生对象和动画/瓦片QA边界

- [WP9 引擎资产接入](2026-10-14-game-wp9-engine-handoff.md)：成熟导入机制、身份/语义/字段所有权、官方入口迁移与源码反例

## 2026-10-12/13 记录归属

以下 27 行保留原记录名称供追溯；“已合并”指链接已转到存活记录的对应部分。“新证据”是原研究取得的增量，不是本次整理再次取得。主线列以主要开发决策为准，兼属不代表重复计算。

| 记录（均在 docs/research） | 主线 | 改变／确认哪篇专题的哪条建议 | 新证据与证据限度 |
|---|---|---|---|
| [2026-10-12-alchemy-utils-evolution.md](2026-10-12-alchemy-utils-evolution.md) | 三 | 15 性能优化／24 第二次修改：性能参数变化也须保留选定的数据语义；先决定缺失字段契约 | 固定前后代码、公开需求、CI；原研究 SQLite 2版本×5情境×3批大小读取真实落库结果，后补完整程序/输出；未测其他数据库、性能或模型 |
| [2026-10-12-baml-and-review.md](2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划) | 二，兼三 | 07/09/14/15/24：只有未知事实会改变实现位置或验收时才定向研究；允许实现反馈纠正计划，不承诺完整 RPI 净收益 | 同父双 PR、原/回填计划、最终补丁与测试入口；定位选择和测试设计确有差别；无随机对照、发布后维护或人工成本 |
| [2026-10-12-codex-delivery-cases.md](2026-10-12-codex-delivery-cases.md) | 四，兼一 | 15/18/24：按产品承诺选运行状态，先走最小业务闭环，再决定继续自建与维护安排 | Ra & Apep 固定补丁与历史六浏览器场景；KPI 运营经理未交付自述。前者是功能验证，后者未形成实际恢复／替代结果 |
| [2026-10-12-community-source-records.md](2026-10-12-community-source-records.md) | 二为主，兼四 | 24：原生能力足够时保持轻量，拆开领域知识与控制步骤；h3o 交付需核对目标环境与范围 | 10-10/11 来源资料在 10-12 迁移：Skill 配置、社区首帖、h3o 固定产物；不是 10-12 新效果研究。工具逐项概述和重复问题可删减，独有来源保留 |
| [2026-10-12-development-conditions.md](2026-10-12-development-conditions.md) | 二，兼三 | 05/15/23及游戏页：先判断缺事实、操作能力、运行反馈还是决策；项目知识不能被通用规划替代；15 以真实后续需求检验共享组件边界，并按契约/成本选属性搜索、用生产者校准兼容预期 | 官方浏览器 Skill/迁移教程机制；后补 Discourse 前后源码与 PR 合并检查、React 生产日志作者说明与固定修复、NumPy/dateutil维护判定、RTK错误旧断言修正与本仓标准库模型；无本仓客户端复跑；保存/冲刺为分析设计 |
| [2026-10-12-experiment-records.md](2026-10-12-experiment-records.md) | 二为主，兼三 | 19，关联03/08/22：区分任务收益、过程行为与 API 等价估算；简短项目约束和子任务拆分均须按任务判断 | 历史 E1–E3、补交轨迹算术复核；E4/E6 确定性回归；E5 CSV 复算。迁移不是新模型运行，27次单任务修复不能外推普遍效率 |
| [2026-10-12-long-task-evidence.md](2026-10-12-long-task-evidence.md) | 三 | 20：恢复最新目标、行为约束、运行事实与资源；旧绿灯和存在的文件不足以证明续接正确 | 官方设计、故障单例及既有机制资料迁移；此页无新的模型恢复实验，待运行矩阵仍为设计 |
| [2026-10-12-research-strategy.md](README.md#选题与证据)（已合并） | 无独立主线（横跨四线的研究管理） | 无独立专题建议增量；主要是选题与协作方向，其重复开发建议已有 development-conditions／BAML 等承接 | 明确自述没有新增外部调查或模型实验；后附 alchemy 只是转述已有证据。有用原则已并入本页，不再作为独立实证记录 |
| [2026-10-12-vibetunnel-maintenance.md](2026-10-12-vibetunnel-maintenance.md) | 三，兼四 | 15迁移／24：移植后的所有权义务需单独验证；保留外部契约的局部修复不等于全盘重写 | 历史移植、原始修复、arena binding再修订、固定源码与 CI skip；运行次数属贡献者报告，无本次引擎/上游执行或人力计时 |
| [2026-10-13-agents-efficiency.md](2026-10-13-context-study-reassessment.md#agents-效率耗时与正确性的边界)（已合并） | 二 | 03/19/22：保留可能效率改善，但不承诺同等正确性下收益；上下文内容未消融 | 论文全文、公开附录113对有效运行标准库复算，发现准备失败、CLI不配对、Total额外加cached；未做语义正确性检验或模型复跑 |
| [2026-10-13-browser-healing-outcomes.md](2026-10-13-browser-healing-outcomes.md) | 二，兼三 | 23 §6：修复通过与缺陷隔离分开；改断言要回原业务契约，不能由退出0推完成 | 官方 healer定义、fixture调试修复链、相反社区产物、已有runner 1.57的failed→fixme/skipped实测；非模型自修复效果 |
| [2026-10-13-cloud-spend-boundaries.md](2026-10-13-cloud-spend-boundaries.md) | 四 | 02/10/13/18：预算告警、自动动作、原生上限分开；上线需知道停用及恢复后果 | AWS/GCP官方现行文档，包含适用产品/账户、超额、暂停及删除边界；无真实账户验证 |
| [2026-10-13-codex-island-feedback.md](2026-10-13-product-feedback-contract.md#codexisland方案补丁与回滚)（已合并） | 一 | 15/24：反馈先明确要减少的负担；复用既有能力；图表可读性提升须说明牺牲的比较含义 | 独立原需求、作者方案取舍、固定补丁和回滚、AI审阅对应修正；视觉QA反馈属作者报告，缺发布后独立复测和初始生成归属 |
| [2026-10-13-context-study-reassessment.md](2026-10-13-context-study-reassessment.md#context-files失败解释与分析参数) | 二 | 03/19：无收益结论受内容/注入渠道限制；失败需分症状、根因猜测与验收，不统一归因为缺知识 | 论文全文、固定DB/脚本只读复算288条及功效截断；#907三条件补丁揭示失败路径不同；未运行gold或模型 |
| [2026-10-13-context-tool-choice.md](2026-10-13-context-tool-choice.md#源码检索map语义引用与当前状态) | 二 | 03/04：repo map、语义引用、文本检索按问题组合，撤回无条件替代；先查读取的状态/版本 | Aider缓存/名称图固定源码与官方测试、clangd动态索引及buffer/磁盘机制、原始失败报告；测试只读未运行 |
| [2026-10-13-context7-version-boundary.md](2026-10-13-context-tool-choice.md#文档检索版本选择与生成内容刷新)（已合并） | 二 | 03/04（迁移现工具页建议）：缺目标版本时不用closest match作兼容承诺；刷新不证明所有内容层重建 | 固定查询链/测试，#3309生成内容刷新层、#2772版本元数据误读及维护者纠正；无真实查询或后端验证 |
| [2026-10-13-domain-skill-contract.md](2026-10-13-domain-skill-contract.md) | 二，兼三 | 05 §2.5：平台迁移核对真实契约；导出先确定原生对象要求，复用生成器/模板，再补窄参考 | Cloudflare Skill→官方契约→历史迁移修复链；10项JS表达式及原生pivot结构探测；不是真实休眠、Excel操作或Skill增益对照 |
| [2026-10-13-game-asset-editing-boundary.md](2026-10-13-game-asset-editing-boundary.md) | 二、三；G1 | 游戏README/01：撤回“必须官方Agent接口”，按源码、文本和二进制资产选路径，默认用Editor API；游戏03分开规格设置与有损网格处理 | Unity同版本官方冲突文档、.meta机制、Unreal API/二进制说明及Rider历史失引用原帖；trellis2mlx固定源码/回归与产物报告，未测引擎 |
| [2026-10-13-godot-contribution-policy.md](2026-10-13-godot-contribution-policy.md) | 四 | 18/14及游戏页：按接收渠道决定工作方式；披露、人审与小改动不自动获准 | 一手公告/已合并政策/两个小PR关闭及制定讨论，Asset Store例外；证实渠道准入，不证明代码质量 |
| [2026-10-13-handy-retest-adoption.md](2026-10-13-handy-retest-adoption.md) | 一，兼四 | 18：实际局部受益与主线采用分开；限定暂停/直播等场景再决定支持责任 | 两位非作者运行PR版，其中一位固定SHA/设备/播放器/repeated cycles，后续Windows多源失败及未完补丁；无标准计时/跨平台可靠性或合并决定 |
| [2026-10-13-immich-handover.md](2026-10-13-immich-handover.md) | 三、四 | 18/24：交接说明与最终接口对齐；18 观察下一位维护者的实际修改，学习陌生模块时可选相关小变更检验 | Immich 审查/补丁链、Echoes 接管实验、Trio 测验与儿童手动修改实验；不证明学习练习的因果收益、职业长期维护等价或本例 Android 复测/支持工时 |
| [2026-10-13-omlx-postmerge.md](2026-10-13-omlx-postmerge.md) | 四，兼三 | 22及交接建议：扩大输入时同步能力探针/缓存键；合法降级不等于恢复用户性能目标 | AI归属一行补丁→维护者合并后真实tool探针与回归；两版相同22方法、8渲染与2前缀比较；严格模板恢复无用户闭环 |
| [2026-10-13-product-feedback-contract.md](2026-10-13-product-feedback-contract.md#codexbar发布后的理解反馈) | 一 | 15 §10：修改版仍让用户解释核心值和行动；同名控件不能代替同义需求；本轮补试用允许停止 | 已包含颜色逻辑的发布版→理解反馈→可选符号；本轮新读2024/2025创业RCT作为去留决策的有限迁移证据，未证明AI开发收益 |
| [2026-10-13-prototype-feedback.md](2026-10-13-product-feedback-contract.md#reset-alerts反馈与作者修改报告)（已合并） | 一 | 15 §10：优先解决试用者理解核心结果的障碍，附带功能不自动成为清单 | Reset Alerts跨时区访客反馈与作者称改本地时间；仅帖子，无补丁/生效验证/送达/二次使用；并入更强证据链 |
| [2026-10-13-review-inputs.md](2026-10-12-baml-and-review.md#后续任务相同-brief-与过期接口)（已合并） | 三，兼二 | 08/09：用原请求/验收作独立判据；接口变化更新剩余计划，不默认加reviewer/spec | 固定执行/brief路径、#2450/#2470无闭环、#2086小补丁与实验夹具；文件存在和权威答复混杂，无原rollout和成本净效应 |
| [2026-10-13-session-usage-metrics.md](2026-10-13-session-usage-metrics.md) | 二，兼四 | 02/17（迁移现工具页建议）：区分费用归因、记账增长、整轮吞吐和解码速度；额度用原生状态 | ccusage与Codex固定字段/emit/持久化及回归阅读，去重/cache-write两修复链；未运行上游或读取私人日志 |
| [2026-10-13-slopcodebench.md](2026-10-13-slopcodebench.md) | 三 | 20/22/24：Regression来源分类≠新增退化；区分会话/规格/反馈条件并先核判定器 | 固定runner/题库/第三方审计核查；原断言24排列和原复制函数实测；无原campaign绑定/模型成绩重算 |

## 分册与后续新增研究索引（2026-10—11）

以下是早期基线审计、分册及专项实证的历史索引，不是当前探索队列。

<a id="工程主干早期基线分册与专项实证19-篇"></a>

### 工程主干：早期基线、分册与专项实证

| 记录 | 对应主题与核心证据 |
|---|---|
| [2026-10-10-audit.md](2026-10-10-audit.md) | 早期主干审查：模型／Effort 定价、Output Styles、Memory 与 Agent SDK 契约核对 |
| [2026-10-10-catalog-compare.md](2026-10-10-catalog-compare.md) | 目录对比页面验收：95 项核心、11 项导出检查与 102 个数值字段 Decimal 对账；旧浏览器回执不对应当前 HTML 哈希 |
| [2026-10-10-codex-continuity.md](2026-10-10-codex-continuity.md) | Codex 连续性：状态恢复、配置导入合并、入口权限与模型选择边界 |
| [2026-10-10-pi-trim.md](2026-10-10-pi-trim.md) | 提示词裁剪反例：离线复算十对历史记录，总输入减少 20.66%，估算成本反升 5.51%；缓存未受控，不能归因于裁剪 |
| [2026-10-11-codex-cookbook.md](2026-10-11-codex-cookbook.md) | 官方 Cookbook 与评测门槛：修复循环触发条件与 grader 数值／次序盲区 |
| [2026-10-12-development-feedback.md](2026-10-12-development-feedback.md) | 开发反馈分册：前端视觉自修、连续主轨验收与测试选择执行边界 |
| [2026-10-12-development-maintenance.md](2026-10-12-development-maintenance.md) | 持续维护分册：跨版本消费者兼容、故障传播证据与异步上下文豁免 |
| [2026-10-12-development-migrations.md](2026-10-12-development-migrations.md) | 迁移分册：数据写入权威保护、窄契约回归与框架迁移顺序 |
| [2026-10-12-development-stateful-diagnostics.md](2026-10-12-development-stateful-diagnostics.md) | 有状态应用诊断分册：逐人状态保持与生成服务故障归因证据 |
| [2026-10-12-development-workflow-validation.md](2026-10-12-development-workflow-validation.md) | 工作流验证分册：既有流程改组的身份保持与跨环节分项验收 |
| [2026-10-22-frontier-trials.md](2026-10-22-frontier-trials.md) | 前沿工具上手核查：代码图导航、评审负担、浏览器与终端新工具实试边界 |
| [2026-10-23-existing-patch-acceptance.md](2026-10-23-existing-patch-acceptance.md) | 现成补丁接收实证：`python-dotenv` 原子替换与 `fsync` 耐久落盘边界 |
| [2026-10-23-real-coding-demo.md](2026-10-23-real-coding-demo.md) | 真实公开项目修复重放：Oil UI CSS 字符串续行解码故障定位与 CLI 回归 |
| [2026-10-23-sqlite-migration.md](2026-10-23-sqlite-migration.md) | SQLite 多步升级实证：`sqlite-utils` 重建表外键检查与失败回滚保护 |
| [2026-10-26-context-reload-scope.md](2026-10-26-context-reload-scope.md) | 上下文重读边界：分块读取与全量重读循环对累计输入 token 的真实影响 |
| [2026-10-26-mcp-dispatch-boundary.md](2026-10-26-mcp-dispatch-boundary.md) | 本地只读 MCP 安全边界：覆盖实际 dispatcher 与兼容入口而非仅查 `tools/list` |
| [2026-10-29-agent-reach-trial.md](2026-10-29-agent-reach-trial.md) | Agent-Reach 平台读取试验：公开渠道抓取缺口与动作级验收 |
| [2026-11-01-pytest-receptor-counts.md](2026-11-01-pytest-receptor-counts.md) | 测试报告器计数保真：`pytest-receptor` 收集阶段错误的统计口径核对 |
| [2026-11-10-context-case-evidence.md](2026-11-10-context-case-evidence.md) | 上下文管理下沉个例：压缩与新会话切换的局部案例及适用边界 |
| [2026-11-10-migration-case-evidence.md](2026-11-10-migration-case-evidence.md) | 迁移路线下沉个例：历史迁移路径、局部回归结果与未覆盖范围 |
| [gpt-62-switch-evidence.md](gpt-62-switch-evidence.md) | 外部五工单对照与公开单题轨迹复算：整单重试、工具区间及推理档位影响；未重跑模型 |

### 游戏开发：WP10/WP11 分册、Unity 专题与 3A 架构实证（12 篇）

| 记录 | 对应主题与核心证据 |
|---|---|
| [wp10-content.md](wp10-content.md) | WP10 内容与客户端分册：输入模式、UI Toolkit、本地化、存档迁移与合作续局 |
| [wp10-motion.md](wp10-motion.md) | WP10 运动与反馈分册：3D 角色起停／转向契约、打击反馈、街机车辆与遮挡音频 |
| [wp11-aiming.md](wp11-aiming.md) | WP11 瞄准与命中分册：输入意图、射程定位、接触判定与手柄陀螺／辅助边界 |
| [wp11-camera.md](wp11-camera.md) | WP11 镜头与关卡进度分册：构图可读性、遮挡裁剪、整套关卡二改与重试成本 |
| [wp11-combat.md](wp11-combat.md) | WP11 战斗与 AI 搜索分册：选敌、意图预告、卡牌构筑闭环与敌人失视搜索循环 |
| [2026-10-23-game-worth-trying.md](2026-10-23-game-worth-trying.md) | 游戏方向新工具与作品核查：Battle Drones、Riposte、Formula Minus One 与 `pxl` |
| [2026-10-26-animation-runtime.md](2026-10-26-animation-runtime.md) | Unity 角色动画运行时依据：Animator、Animancer 与 Motion Matching 选型源码核对 |
| [2026-10-26-content-authoring-tools.md](2026-10-26-content-authoring-tools.md) | Unity 内容作者工具依据：UI Toolkit 自定义 Inspector、Tri／Alchemy／Odin 对照 |
| [2026-10-26-level-design-and-encounters.md](2026-10-26-level-design-and-encounters.md) | 关卡与遭遇设计依据：灰盒体块节奏、LDtk 语义源与遭遇导演边界 |
| [2026-10-26-physics-interaction.md](2026-10-26-physics-interaction.md) | 物理道具与机关依据：`ConfigurableJoint` 抓取驱动、质量比与高速穿透防护 |
| [2026-10-26-scene-rendering-and-lighting.md](2026-10-26-scene-rendering-and-lighting.md) | Unity 场景渲染与光照依据：URP 主光／阴影、APV Lighting Scenarios 与两档画质预算 |
| [2026-11-27-aaa-fps-architecture-and-judge-teardown.md](2026-11-27-aaa-fps-architecture-and-judge-teardown.md) | 商业 3A FPS 与前沿 Web 3D 架构拆解：1P/3P 分离、WebGPU 管线与防自欺双裁判规范 |

## 为什么这样合并

- 产品反馈共用“核心结果是否被理解”的决策：保留 Reset Alerts 的较弱报告、CodexIsland 的方案/回滚、CodexBar 的发布后反馈，不能把三者拼成任何一个产品的完整效果闭环
- 上下文工具共用“信息身份、版本与状态是否正确”的选择；map、LSP 与文档检索的具体机制分别保留
- BAML 与后续计划评审共用“判据与反馈能否推翻计划”的机制；研究位置选择、原意遗漏、接缝遗漏和过期接口分别说明
- 上下文研究共用“怎样解释额外指令的收益”；两项研究的样本、模型、过滤和统计口径仍完全分开
- Handy 的实际受益与采用取舍、Immich 的接收修订、oMLX 的合入后能力探针，以及 alchemy/VibeTunnel 的数据语义/所有权分别保留，不因同属主线就强行拼成案例大全
- 原研究战略没有独立新证据，其有用原则并入本页；方向不再反复写成新的研究产物

<a id="当前最薄的证据"></a>

## 历史研究留下的证据缺口

原研究阶段，主线一已有局部产品反馈，Handy 也有非作者使用修改版的受益报告；仍缺“现实问题→比较自建/现成方案/删减→实际选择→后续行为结果”的完整决策链。几个呈现修改案例不能代替是否值得继续开发的证据。这些是原研究阶段的缺口，不自动恢复调查或本机任务；新进展以[前沿模块和真实采用](frontier/README.md)为准。

该阶段主线二仍缺当时强 Agent 的同任务净收益；主线三不能由局部回归推算长期维护能力；主线四已有接收与第二次修改，却仍缺接管者主动投入及真实用户恢复确认。
