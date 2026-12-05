主线：M6／主线 1、2。
改变的建议：探索先确定决策对象，再分别验证机制、适用性和证据，最终交付生成约束而非资源排名。
新证据：旧纸面案例和候选校准保留；2026-10-21冻结真实需求并查漏，后补V2的公开资产、隔离条件与实际执行资格之别。

# AI 探索：纸面案例与真实需求发现

核实时间：2026-10-15；发现校准补核：2026-10-16；P41真实需求查漏：2026-10-21。方法与复用契约见 [25 AI 探索](../25-ai-exploration.md)。

范围：前三例是纸面探索设计与条件判断；未安装、运行迁移器、生成网页、运行游戏／模型实验，未提取或分发他人代码与资产。前三份需求卡是演示假设；末尾P41另记真实需求的任务来源选择与查漏，不把后者状态回填旧案例。

## 共同读法

“采用”在这里指进入后续实现的候选决定，不表示已部署或验证效果。每例均保留定义、检索、甄别、收敛、转化、评估六步；证据不足时可以停在有条件采用，不能为凑出赢家补造体验或认可。技术功能、审美品味、真实可用性与独立采用分开记录。下面的验收均为预注册建议，尚未执行。

## A · 开发工具选型：重复接口迁移是否值得使用专用迁移器

### 1. 定义

**演示需求卡**：假定一个 React／TypeScript 项目将 TanStack Query v4 升到 v5，存在重复旧重载调用，也有自定义 hook、跨模块 query key 和已迁移调用；需要保留业务行为，禁止把“文件改了”当作成功。预算为公开资料纸面核查，不安装、不上传源码。找到能处理常见形状的现成方案、明确例外及退出条件后停止扩大工具搜索。此例只解决移除重载这一子任务，不声称完成整个 v5 升级。

### 2. 检索

先按目标库、源／目标版本和变更名定位官方 codemod；再查同一变更的使用者原帖与后续修订；最后才比较通用改写器。示例查询为 `TanStack Query v5 remove-overloads codemod`、`site:github.com/TanStack/query useMutation codemod`。本轮回读 #6204、其 follow-up #6548 与 jscodeshift、ast-grep 官方说明，并核官方迁移指南；固定源码及修复版本沿用仓库既有只读记录，并显式区分本次原帖重读与历史源码核查。

### 3. 甄别：候选与证据

| 候选 | 支持它的证据 | 不能从证据推出什么 | 本例处置 |
|---|---|---|---|
| Query 专用 remove-overloads codemod | 使用者 #6204 报告常见调用处理成功，同时给出遗漏的可复现输入；#6548 延续具体遗漏问题。已有固定修订链可追溯 | 旧版本故障不等于当前仍坏；作者约30分钟升级自述不是节省时间的对照实验；成功退出不等于覆盖全部调用 | 🧪 优先采用现成规则，先核选定版本和本项目调用形状 |
| 通用 AST 改写器，如 ast-grep／jscodeshift | 官方分别支持结构匹配改写和多文件 codemod；jscodeshift 有 dry-run、解析器和错误汇总入口 | 能解析 TS 不等于理解所有业务或跨文件类型；工具有能力不等于我们已写出可靠规则 | 👀 只有现成规则确有重复缺口时才改造规则，不另造完整迁移平台 |
| Agent 逐项补丁 | 可以作为处理少量异质例外的拟选办法 | 本轮没有同任务模型对照，不能宣称更快、更准 | 🧪 保留为局部补充；若大部分需业务判断，停止扩写统一规则 |

**利益与独立性**：官网／维护仓库是作者能力说明；#6204 是使用者对工作代码库迁移的原始报告，支持“确实用过且既有收益又有遗漏”，不是厂商宣传截图。但本轮没有核验该用户与维护方的经济关系，不能标为“无利益关系认证”。两条帖子及后续贡献不能按链接数量累计为独立成功样本。

### 4. 收敛

有条件采用专用迁移器；改造只限已确认的重复缺口；少量例外逐项实现；放弃为了本次升级自建通用改写框架。若试点发现原规则覆盖极低，转为局部补丁而不是继续用更多工具维护工具。这里淘汰的是不合任务成本的路线，不是判定通用 AST 工具质量差。

### 5. 转化：交给生成任务的约束与验收

生成约束：先列调用形状、目标契约和不该修改的对象；只改已确认来自目标库的调用；无法确认来源／query key／业务语义时列出原因；保留既有测试，不为迁移成功改写预期。不得将删除重载之外的全部 v5 变化暗中并入任务。

验收预注册：覆盖应改旧调用、已改调用、同名无关函数、自定义 hook、跨文件 key；逐项核对修改／未修改／跳过，而非只看退出码；运行项目已有类型和行为测试；同一变换重跑检查额外 diff。若工具规定一次性，则从固定可恢复起点重做，不盲重跑。只有这些条件满足才扩大覆盖。

### 6. 评估与失效点

纸面已得到“现成规则优先、例外分流”的可执行决定；尚未得到本项目覆盖率、净耗时或正确率。探索评价看是否发现旧调用遗漏这一反证、是否区分历史版本与当前、生成约束是否保留异常分支。失效点是：只读 README 或关闭状态、把 AST 当类型系统、把同一维护链当独立认可、拿升级总耗时作收益。若库版本或调用集合改变，重开覆盖判断，不能沿用旧胜者。

来源：
- [官方 v5 codemod 指南](https://tanstack.com/query/latest/docs/framework/react/guides/migrating-to-v5#codemod)：best-effort，不覆盖全部情况；保留日志中的手工处理项，TSX 需要合适 parser。当前指南链接不是已执行证明
- [Query #6204：真实迁移及遗漏输入](https://github.com/TanStack/query/issues/6204)，2023年历史报告，本轮重读正文
- [Query #6548：useMutation 后续遗漏](https://github.com/TanStack/query/issues/6548)，历史报告，本轮读取
- [jscodeshift 官方仓库](https://github.com/facebook/jscodeshift)，本轮读取 README 能力与运行选项；MIT 标识可见，未执行
- [ast-grep 官方介绍](https://ast-grep.github.io/guide/introduction.html)，本轮读取结构搜索／改写能力，不引用其性能宣传作对照结果
- 既有核查：[重复代码迁移：语法规则、类型分析与第二次执行](2026-10-12-development-conditions.md#重复代码迁移语法规则类型分析与第二次执行)；不把历史固定源码检查写成新运行

## B · 前端视觉参照：一个主题包如何获得有理由的视觉方向

### 1. 定义

**演示需求卡**：假定要为桌面优先、也能窄屏操作的批量导入后台设计主题；核心任务是看进度、找到错误、恢复未完成步骤；品牌尚未指定；尚不确定是多个可恢复的用户操作，还是单个后台自动作业。质量要求为层级清楚、状态不混淆、可辨识的视觉风格与键盘操作兼容。预算只含免费公开资料，不买模板，不复制图片／代码。停止条件是得到一个可解释的候选方向及其反例，待真实内容与品牌明确后再决定审美胜者。

### 2. 检索

分两路：视觉参考库按页面类型与风格检索；实际任务模式按“长事务／进度／错误恢复”检索。再追设计规则、示例和研究记录，而不是搜索“最好的 AI 前端主题”。本轮读取 Landbook 投稿／广告规则、Radix Colors 色阶用途、苏格兰政府 Task list 的状态研究。上述导入后台候选没有实际逐屏视觉评审，不宣称已找到最美页面；下方另补问题列表原图核查，不作为这份导入需求的验收。

### 3. 甄别：候选与证据

| 候选方向 | 设计品味／实际可用性／工程证据分别是什么 | 限制与处置 |
|---|---|---|
| 以 Radix 的语义色阶为规则参考，形成中性色背景与有限强调色的任务型方向 | 色阶文档区分背景、交互状态、边框与文字用途，可转成一致的视觉约束；这是规则依据，不是用户偏好实验 | 🧪 候选视觉方向；尚无真实内容、品牌与截图对照，不作审美排名，不要求安装整套组件 |
| 借苏格兰 Task list 的状态表达和返回路径 | 页面公开实际服务使用与2021年状态选项、颜色、文字测试摘要，并保留辅助技术研究缺口 | 🧪 仅在确有多个可恢复用户任务时借列表机制；若只是简单线性操作或后台自动作业，停用该布局候选，只借明确状态文字 |
| Landbook 的展示型页面／模板 | 能发现审美候选和作者；投稿规则区分免费网站精选与审核后付费展示模板，另有广告位 | 👀 只作视觉方向线索；若候选不能承载密集错误、连续操作和长文案，就淘汰为任务布局方案，而非认定其设计差 |

**利益与独立性**：Radix 页标注 Made by WorkOS，属于商业维护方一手规则；政府模式页的研究是发布方报告，不是本轮独立用户测试。Landbook 普通收录免费不意味着整个页面无广告；付费展示也不自动意味着设计低劣。没有独立使用证据的“精美主题”，可以保留为视觉参照，不能升级成工程可靠或用户认可的推荐。

### 4. 收敛

采用可解释的视觉语义作为候选约束；任务列表仍取决于任务结构，不能为了套模式补造多个步骤。官方明确简单线性流程不适用；全部任务完成后应展示确认结果，不再以未完任务列表为主要视图。不自建颜色理论／完整组件库，不为展示效果购买或搬用模板；放弃把营销首页结构直接当后台。真正的视觉选择仍须比较至少两个符合品牌的呈现，若用户偏好与假设冲突就撤回该方向。不存在“这个主题已经获用户验收”的结论。

### 5. 转化：交给生成任务的约束与验收

生成约束：以真实导入任务内容建立标题、汇总、任务行、错误细节和主操作的层级；颜色分别承担表面、边界、操作和状态，不用一个强调色包办所有含义；状态用明确文字而非颜色独自表达；未完成、处理中、需处理、完成由业务契约定义，不机械抄四个标签；保留已完成内容和回到待处理项的路径。可展示两种差异明确的视觉方案，但不得假称某一种经过研究证明更美。

验收预注册：在约定宽／窄视口放入长文件名、大错误数量、空结果、失败、重试及完成状态；检查视觉层级、溢出、对比、焦点与键盘路径；由目标使用者找到失败原因并恢复任务，再记录审美偏好及理由。文本色实际配对须另验，不能把某个色阶局部保证外推为整个页面符合全部无障碍要求。没有截图／实际操作时只完成约束设计，不完成主题验收。

### 6. 评估与失效点

纸面成果是分离“漂亮参考”“任务机制”“可复用实现”，并从抽象审美词提炼可检查约束。探索质量看广告关系是否标明、每条设计主张是否对应真实任务、是否保留纯视觉候选且不夸大证明范围。失效点是：过度偏重可靠性而消灭设计探索；反过来只看首屏截图，把获奖／精选等同于真实任务体验；把政府任务研究当所有品牌的审美标准。真实目标若是品牌展览或艺术作品集，本例收敛应重做。

来源：
- [Radix Colors：Understanding the scale](https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale)，本轮读取状态和颜色用途及适用限定
- [苏格兰 Task list](https://designsystem.gov.scot/patterns/task-list)，本轮读取 Evidence／Research and testing／When not to use；页面更新2024-09-25，测试2021年，不能当2026年新实验
- [Landbook 投稿规则](https://land-book.com/submission-guidelines)与[广告规则](https://land-book.com/advertise)，本轮读取

### 视觉补核：问题列表的注意力与内容关系

2026-10-15 补核另一项**演示任务**：开发者筛选、识别并连续处理问题列表；它不是上面的批量导入后台，也不是用户真实主题项目。借用已有设计者“同内容迭代、用真实工作检查”的做法，只补视觉参照怎样转成约束，不另建设计框架。

- **Linear，2026年设计说明**：[原文](https://linear.app/now/behind-the-latest-design-refresh)解释让导航退后、工作内容突出；已实际查看[侧栏对比图](https://webassets.linear.app/images/ornj730p/production/b6d6be14c96978b10553cfb9205be1065087e793-3904x2720.png)与[边界对比图](https://webassets.linear.app/images/ornj730p/production/67561baa677fbc429d94edd080e95aecabb6bae2-3904x2720.png)。暗色界面中选中项与非当前导航有不同权重，不能推成“全部文字变淡”；宣传图有组合排版，不能直接测实际界面对比。支持作者意图与可见差异，没有独立用户提效证据。
- **GitHub，2014年历史设计**：[Mark Otto 复盘](https://markdotto.com/blog/shipping-the-new-github-issues/)解释单行压缩遇到长内容问题、色点标签恢复文字，并以自己能否连续处理 Issues 检验改版；作者明确未做专门用户研究。已看[最终上线图](https://markdotto.com/uploads/2014/08/github-issues-shipped.png)、[早期迭代](https://markdotto.com/uploads/2014/08/github-issues-v2.png)与[后期迭代](https://markdotto.com/uploads/2014/08/github-issues-v12.png)：浅色列表用标题、文字标签和次要元数据分层。它提供另一种内容组织依据，不代表当前 GitHub 外观或普遍最佳密度。
- **GitHub，2024年使用反馈**：[ndren 的字重反馈及附图](https://github.com/orgs/community/discussions/139935#discussioncomment-10813768)报告标题变细后难读，维护者同线程10月21日表示已修；[markerikson 的搜索框反馈及附图](https://github.com/orgs/community/discussions/139935#discussioncomment-10874764)指出搜索框需要更鲜明的背景。已看用户截图，非控制实验；这些是关键对象弱化的历史反例，不是当前缺陷判断。

**转化选择**：本假设下借文字标签与列表分层；需要更克制时只弱化非当前导航，保留搜索、标题及必要状态的可发现性。长标题／多标签先定换行、折叠和展开关系，再选品牌样式，不直接搬配色、字号和图标。后续以同一批内容检查能否找到条目、理解标签并连续筛选；关键入口难找或必要内容需频繁悬停才懂就撤回。审美偏好与品牌一致性另记，不能当作任务速度证据；熟悉用户主要用键盘、内容更短时，紧凑方案仍可能更合适。

**证据与权利边界**：两篇设计说明均来自参与设计者，存在展示自身成果的利益；原始使用反馈提供不同视角，但经济关系未核实。实际看图不等于当前交互、响应式、键盘或用户实测；不据此判两产品高下。只链接来源、提炼关系，未向仓库复制图片、标识、字体、源码或资产；公开可看不等于许可复用。

### 真实迁移补核：GOV.UK 状态标签为什么不照搬参照

2026-10-15 核读。此处是**他人的真实设计任务与历史交付**，不是上述假设后台的实测，也不把2017年原型研究与2023年改版拼成同一批用户的前后对照。

**原任务与参照来源**：[2017年设计者复盘](https://designnotes.blog.gov.uk/2017/04/04/weve-published-the-task-list-pattern/)说明，要让申请者理解全部任务、顺序与完成状态；团队比较了包括 Digital Marketplace 在内的既有服务，并向原设计团队询问需求，而非只收集好看的截图。34名使用者、5轮原型研究中，勾号含义不清，状态文字和分组随反馈调整。这个来源支持同任务参照的筛选方法，不证明任何标签样式普适。

**2023年的具体失败与竞争选择**：[参与者复盘](https://designnotes.blog.gov.uk/2023/12/15/working-as-a-community-to-iterate-the-task-list-pattern/)汇总多个服务团队观察到的现象：使用者把状态标签当按钮点击。[PR #3502](https://github.com/alphagov/govuk-frontend/pull/3502)因而以可读、区别于按钮为目标。4月21日讨论明确提出[NHS边框标签、ONS色点加文字等参照](https://github.com/alphagov/govuk-frontend/pull/3502#issuecomment-1517615078)，不是只有一个预定方案。它们是候选来源，讨论没有证明其原系统设计有缺陷。

**参照怎样受目标任务约束**：扩大留白虽让标签显得更完整，[放回任务列表与phase banner后](https://github.com/alphagov/govuk-frontend/pull/3502#issuecomment-1517516904)，作者认为横幅中过于突出、列表中又更像按钮；提议者[缩小了第二版的留白](https://github.com/alphagov/govuk-frontend/pull/3502#issuecomment-1517781775)。5月3日维护者[选定第二版](https://github.com/alphagov/govuk-frontend/pull/3502#issuecomment-1533214816)，作者[确认应用](https://github.com/alphagov/govuk-frontend/pull/3502#issuecomment-1533345077)，PR于5月23日合入。这是明确的维护者取舍与改稿回执，不是第二版的用户效果实验。

**产物与尚未证明的结果**：[2023-12-08的v5.0.0发布记录](https://github.com/alphagov/govuk-frontend/releases/tag/v5.0.0)包含标签更新和整行可点的任务列表。固定版本[标签样式](https://github.com/alphagov/govuk-frontend/blob/87d7633848e14183a655bb06006cbc3f99b466d2/packages/govuk-frontend/src/govuk/components/tag/_index.scss)可核浅背景／深文字、留白与抵消容器增高的负margin；[列表样式](https://github.com/alphagov/govuk-frontend/blob/87d7633848e14183a655bb06006cbc3f99b466d2/packages/govuk-frontend/src/govuk/components/task-list/_index.scss)把链接覆盖到状态和提示所在区域。2023复盘另说明已完成项用无底色文字，让待办更突出。这些证明修订交付，不证明误点率下降；数值只描述历史产物，不作为新项目默认。

**对探索交接的净增量**：选到可信设计系统后，仍须说明参照元素在原处与目标处分别代表什么，以及会和哪些现有元素混淆。交给Agent的约束应是“状态与操作可辨；待处理项比已完成项突出；放入所有已知复用位置后不抢主任务注意力”，而非“采用某系统的标签”。同一候选至少放回本任务已知的关键使用位置，用真实文案检查；若为了增强组件存在感而重新造成按钮误认、横幅抢焦点，就调整或放弃该外观。拟议验收是请使用者指出下一步并操作，分别核其解释和实际点击目标；尚未执行。

**来源质量与局限**：政府设计团队公开研究问题、竞争方案、评审及版本产物，适合作为非广告的可追溯机制参照；同一项目的博客、PR与源码不是三份独立用户验证。本文未复刻界面、复制图片或运行组件，也未取得改版后同群体效果对照；无AI参与或净收益证据。此例只加强任务型界面的参照转化，不覆盖品牌展示的审美选择。

## C · 游戏机制借鉴：动作游戏“不听输入”该补什么

### 1. 定义

**演示需求卡**：假定已有2D单人动作原型，核心挑战是战斗而非精确跳跃，已有碰撞与移动平台路径可用；玩家自述偶尔按跳却没反应，但尚无输入记录。目标先区分输入时序、碰撞和视觉反馈，不能因喜欢某款游戏就重写引擎。预算只读开发者原文，不运行引擎、不提取代码资产。停止条件是得到可区分原因的机制候选与测试计划。

### 2. 检索

按症状与设计意图查开发者复盘，而非“最好玩的平台游戏”榜单；以已知良好作品作种子，再追不同作者的机制解释。已读 Dead Cells 2019 GDC 原始幻灯片与 Maddy 的 Celeste／TowerFall 物理文章。两篇讨论的是不同层的机制，不能硬凑成“谁的控制更好”。

### 3. 甄别：候选与证据

| 候选 | 可借机制与证明范围 | 本例处置 |
|---|---|---|
| Dead Cells 的控制辅助方向 | 原始演讲把非核心挑战的操作摩擦与核心难度分开，列出边缘跳跃、落点辅助等机制 | 🧪 若记录支持边缘时序失败，采用有界容错的方向；不照搬未公开参数，不默认开全部辅助 |
| Celeste／TowerFall 的明确碰撞与移动平台规则 | 作者说明 AABB／整数位置等前提，以及推动、承载、挤压之间的明确关系 | 🧪 条件借其明确行为契约的方法；本例现有碰撞若无缺陷，放弃移植整套物理或自建引擎 |
| 只让动画、粒子或镜头“更爽” | 可以是表现候选，但上述两份机制来源没有证明装饰能修正丢失的跳跃意图 | 👀 仅表现参照；在逻辑失败未排除前淘汰为根因解决办法 |

**利益与独立性**：两位作者都是作品开发者，提供一手机制，也存在展示自家作品的利益；Celeste 和 TowerFall 同作者、同一文章不能算两份独立验证。Dead Cells 演讲提到评论重视控制，属于作者对评论的概括，本轮未独立抽样评论，不计作独立玩家认可。已发行作品的机制存在，不证明将机制移到本原型能提高体验。

### 4. 收敛

先采用诊断约束，不在没有输入证据时假装选定修复：若按键发生在合法跳跃窗口附近，改造现有输入缓冲／离地容错；若平台推挤导致异常，借明确碰撞契约定位；若行为正确但反馈迟缓，再比较表现方案。自建仅限现有控制器缺失的窄状态／规则；放弃照搬完整引擎、角色、关卡与美术。精确跳跃本身若是挑战，辅助强度与可关闭性必须重新选择。

### 5. 转化：交给生成任务的约束与验收

生成约束：分别记录输入时刻、合法动作状态与实际触发；时间窗口显式配置，不擅自填“行业最佳毫秒数”；每次输入只消费一次；暂停／死亡／切场景如何清空待执行输入必须明确；移动平台的推动、承载、挤压有确定优先级，禁止靠镜头掩盖逻辑错误。不复制原作数值、源码或资产，只提炼上述机制。

验收预注册：固定输入序列覆盖落地前、离地后、重复按键、持续按住、暂停恢复、平台推挤、不同渲染帧率；核对允许／拒绝条件和是否意外多跳；在相同关卡比较辅助开／关的误触发、漏响应和玩家对失败原因的解释。客观行为通过之后再问手感；本轮没有引擎、玩家或模型实测，不给改善百分比。

### 6. 评估与失效点

纸面成果是把参考转成分支诊断和状态约束，避免从优秀作品直接跳到照搬实现。探索质量看能否找到不同作者的机制与适用前提、是否查明独立认可缺口、有没有区分输入与碰撞。失效点是成功作品偏差、不同挑战目标混用、只凭视频猜输入时刻，以及拿同作者两款游戏冒充独立证据。本例不支持Unity／Unreal具体实现建议；若需要引擎API或联网预测，必须另查目标版本与机制。

来源：
- [Dead Cells: what the f*n?! 原始GDC幻灯片](https://media.gdcvault.com/gdc2019/presentations/Benard-Sebastian-DeepCells.pdf)，2019年，读取 PDF 第11、14、19、22页（零基页索引10、13、18、21）的目标与控制机制文字；未观看演讲视频或测量游戏
- [Celeste & TowerFall Physics](https://www.maddymakesgames.com/articles/celeste_and_towerfall_physics/index.html)，本轮读取机制与边界；没有复制实现代码

## 跨例结论：这次纸面走查真正检验了什么

六步能共用，但证据不能共用一把尺：工具需要覆盖与维护链，视觉需要风格适配与真实内容，游戏需要动作意图与状态规则。发现渠道可以有商业利益，关键是标明它能证明什么并找独立反证；不能承诺所有结果“非广告”。三例均完成从需求假设到条件决定和验收设计，未验证探索方法比普通搜索更有效，也未完成任何实现质量验收。三例围绕已知来源构造需求，不能排除“先知候选再写需求”的偏差。固定候选证据集只能比较甄别与转化；要比较检索，应固定需求、预算、权限和时间窗口，让各方法自行寻找候选，由未参与检索者另建好答案锚点与补充集，再判断引用支撑、漏检、错误采用与可执行转化。既有同任务样本可复用，不要求每次再做三类案例；链接数或报告长度不作质量替代。

## 发现校准：候选有用不等于方法有效

2026-10-16，围绕“单人 Unity 项目寻找可试用的技能／逻辑 Effect 实现或设计参照”做公开资料发现，未安装或运行候选，也未运行模型对照实验。入口从 gameplay ability system 扩到 buff／debuff／modifier，再沿包名、命名空间和使用者问题反查；下面只保留会改变证据判断的两处，不是工具推荐表，也不将该题限定为探索的长期方向。

- **外仓命中仍可能只有部分接入**：命名空间 `Physalia.Flexi` 的代码检索带到 MonsterArmy。固定 `872797b4` 的 [AbilityManager](https://github.com/CharlieDreemur/MonsterArmy/blob/872797b4cb00111453ade9f556da236fb8ce1792/Assets/Scripts/Entity/Manager/AbilityManager.cs) 确有初始化，但建立技能池的示例块被注释；[ApplyStatusNode](https://github.com/CharlieDreemur/MonsterArmy/blob/872797b4cb00111453ade9f556da236fb8ce1792/Assets/Scripts/Entity/Ability/Nodes/ApplyStatusNode.cs) 的实际状态应用调用也被注释。这两条路径不足以证明完整接入或已交付使用，更不能由“不同仓库”推出团队独立；也不能反推该项目所有路径都未使用 Flexi。处置是保留候选线索，撤回以此证明成熟独立采用的依据。
- **真实回执支持特定修复，不支持整个候选成熟**：沿 ModiBuff 的 Unity 使用问题读到 [#55 作者定位旧版本](https://github.com/Chillu1/ModiBuff/issues/55#issuecomment-2495453124)及[提问者复测回执](https://github.com/Chillu1/ModiBuff/issues/55#issuecomment-2495481927)：用户确认导入了旧版本，复制修复后该问题解决。[修复提交](https://github.com/Chillu1/ModiBuff/commit/2d634423b9f2f426b23d873ae802a3b13fb097a8)涉及移除尾部元素与更新被换位元素的索引；[本次固定源码](https://github.com/Chillu1/ModiBuff/blob/a3a72f2e5f9ab896fece22832170ba1139514332/ModiBuff/ModiBuff/Core/Modifier/ModifierController.cs)仍有对应处理。它支持避开旧版本、把该失败输入列入后续试用，不证明当前包可直接接入、游戏已交付或获得普遍认可。社区复测与本轮静态核查分开，不能写成本轮复现成功。

这次得到新线索并纠正了采用依据，但未冻结普通检索基线，未完整记录两种方法的同预算产出，也未确认哪些候选对目标使用者陌生。因此只能校准“命中、可用、独立采用、用户复测”的判定，不能计算未知优质候选发现率、全网召回或提效。未来比较按 [25 的评价建议](../25-ai-exploration.md#第六步评价探索是否帮人做了决定)，保留失败和淘汰，分别核新候选价值、判断纠正与核查负担；已看过的这道题不得充当未知发现的留出任务。

## P41：真实配置比较先选任务源，再验证判据

**先用 Datasette 固定历史任务做无模型资格验证。** 两路查漏改变了后备验收规则与质量指标，未推翻首选；安装失败，运行资格尚未通过。

P38 需要修错、跨层修改、可测质量改善三个任务，并能继续修改或用留出回归检查旧行为。输入须公开有许可、可固定版本，不依赖真实账号、邮件、付费服务、大模型下载或游戏引擎。准备目标为半天，实际准备／检查耗时须测量。

**证据边界**：本节是约束下的任务源选择，不是模型或搜索方法收益验证。三个同源任务只支持局部判断；使用者陌生程度、愿用、训练污染、实际成本及穷尽召回未知。25 页不升级 L4。

沿用探索方法基准：领先候选是独立搜索、原文核实、按决定和产物评估，比较基线为搜索—汇总—引用；主流参照为检索、核源码／许可、列候选与排除条件。当前最强研究产品／方法仍未知。

任务设计方面，[Gabriel Orlanski等的SlopCodeBench论文v2（2026-05-07）](https://arxiv.org/html/2603.24755v2)提供继承自身产物、隐藏后续规格和测试的前沿参照；参考臂另找到 [SWE-Journey v1（2026-10-08）](https://arxiv.org/abs/2610.11559v1) 的持续容器和演化需求，但其公开任务包、许可和半天准备尚未核实。暂不据此换框架。

**Datasette 覆盖三类任务**：特殊表名修复、权限解释的逻辑—HTTP—模板修改、SQL 权限性能改善，基于公开 Python／SQLite 应用。参考补丁分别为 [591b909a](https://github.com/simonw/datasette/commit/591b909a4d216ed76d3c775484df52b54e89dc74)、[7f0a8b38](https://github.com/simonw/datasette/commit/7f0a8b38aee771828fe7b3c7e54850249016d753)、[8b7c942d](https://github.com/simonw/datasette/commit/8b7c942d5e5ada887aa89c4d58567af39d5a3e07)。许可与历史依赖定义已核；应用验收与行为链待完成。

### 解盲后，哪些遗漏改变了行动？

1. **增加 Pro V2 条件后备。** 搜索臂未深入 [SWE-bench Pro V2](https://github.com/scaleapi/SWE-bench_Pro-os/blob/66f92766bba642462d4bbe5479e83f91f9211862/v2/README.md)。其任务／参考／隐藏 verifier 包装更完整，但 V2 无账号本地路径未核实，不能借 V1 说明填空；后续[资格补核](#v2后备资格公开资产不等于本地同协议可跑2026-10-21)将它收窄为隔离能力与本地验证缺口。

2. **FeatureBench 比较须纳入失败预测。** [FeatureBench 固定版本](https://github.com/LiberCoders/FeatureBench/blob/8d4e347ec57546685c5a87e8676bf575db022ea6/README.md) 的 V1.1 fast split 是有条件的跨层 feature 来源；其 [harness 参数](https://github.com/LiberCoders/FeatureBench/blob/8d4e347ec57546685c5a87e8676bf575db022ea6/docs/harness_cli_arg.md) 显示默认可能跳过 success=false，须明确 include-failed；gold 仅 lv1 可用。若 Datasette 跨层例不合格，再选具体实例并核下载／服务依赖；GPU-free 和上游平均耗时均不是本地轻量保证。

3. **先验证指标能区分目标改善。** 参考臂提供 Django [assertNumQueries](https://docs.djangoproject.com/en/5.2/topics/testing/tools/#django.test.TransactionTestCase.assertNumQueries)：重复查询／N+1 可用更稳定的查询数并保行为回归；Datasette 优化同一 SQL 的内部处理，查询数可能不变。若时延噪声不可控，改选确有查询数改善的任务，而非事后换指标。

4. **共同反例只计一份证据。** 两臂都找到 [Chen 等性能基准审计 v2](https://arxiv.org/abs/2607.01211v2)。它要求本机重放参考优化、检查语义和计时分布。两臂均保留 [SWE-fficiency 固定来源](https://github.com/swefficiency/swefficiency/tree/12d32a2d6800824a7d84bdb6797b5708e7b7957f) 作性能后备。参考臂补出实例线索；当时数据 revision／镜像 digest／本地资格未齐，补核见下文。

5. **搜索臂补出 Datasette 应用候选。** 固定参考链及新增验收可复用；历史依赖未锁、性能脚本 gist 许可未核，中间提交已核清，连续继承收窄为下节 A→C。SCBench 拆仓核查另提示：任务许可不能由 runner 许可推定。

查漏按选择、排除理由、接受标准或下一动作是否改变来评估，不计算候选名“召回率”；独立参考并非穷尽集合。

### 源码复核收窄跨层验收

**权限解释题必须验实际交互，不能只验JSON返回。** [原需求2841](https://github.com/simonw/datasette/issues/2841)要求文档与交互demo，固定7f0a8b38的`debug_check.html`通过JavaScript请求`check.json`后填充决定和规则。完整资格须核文档、浏览器交互与JSON规则一致；仅API测试和模板存在只能报子集。

### 连续修改选相邻任务，不用补丁可应用代替继承

**三类任务独立验资格，连续修改先选 A→C。** A＝特殊表名修复，B＝权限解释跨层修改，C＝SQL 权限性能改善，字母不表示历史顺序。此前 C 补丁可应用于 B 参考，仅证明文本兼容。

固定父链为 B `7f0a8b38` → [目录原子刷新 `9cfc2523`](https://github.com/simonw/datasette/commit/9cfc252394eb21d05f45818dac9c374e2d141a35) → [A `591b909a`](https://github.com/simonw/datasette/commit/591b909a4d216ed76d3c775484df52b54e89dc74) → [C `8b7c942d`](https://github.com/simonw/datasette/commit/8b7c942d5e5ada887aa89c4d58567af39d5a3e07)。目录刷新把元数据与 schema 行替换收进同一个 `execute_write_fn`，先删除依赖行，再替换表行，并向 `populate_schema_tables` 传入 schema_version；属于行为修改。

**Agent 从 A 的父版本修表名，再将实际产物和数据交给 C。** 目录刷新已在共同基线内；人核两轮输入指纹、表名回归、权限语义和性能判据。A 无法承接 C 就保留失败，不在轮间补 gold 或将 B 参考重置为 C 的父版本；路线仍须过运行资格门。

B 继续作为独立跨层任务，从其自身父版本 `10088dfa1dd7ab0075f97e380121dff4f6a5222c` 验证。需要以后把 B 纳入长链时，再显式决定目录刷新由谁完成、如何验收；本次不为补齐历史增加第四个计分任务。

### 实际采用动作与撤回门

**Datasette 已进入无模型资格准备，尚未最终采用。**

资格门包括固定依赖和源码；修错／跨层任务的 base→reference 判别；性能参考的本机稳定改善与语义回归；答案、留出测试、未来提交及缓存隔离；连续修改保留实际上一轮产物和数据，不能重置成历史 gold。若账号／大下载／环境要求不符、半天准备不可控或判据不成立，撤回相应任务并启用条件后备。模型／provider 和预算未冻结前，不启动配置因果比较。

### 冻结顺序与运行断点

需求于2026-10-21 03:42（UTC+8）固定，基线main a1302ef；两臂03:43分别开始，搜索臂03:46:25截止，两份报告冻结后03:53才解盲。需求SHA256为`c00ca2089c161d45f83160c53988ed97d9c359cd8d079fb292b66abd6b2c4527`，搜索输出`d9a9dc84e134688e833a292331a1bfe6e1f377a139a0439ee2d3c914e4a5bf7c`，参考输出`7d6e974ab73945386fd2504d6add27c0fd44eb2bea305a227206b2cdd188c5b7`。这些 hash 识别产物；搜索者已有项目先验。

资格准备已固定五个源码版本，A／B新增测试应用到原base，C对B参考的补丁文本兼容检查通过。断连恢复后核实：依赖安装在PyPI包索引遭代理403而失败，专用环境仍只有pip，无应用测试通过记录。停止安装，未换源绕过。

Agent 检索、锁版本、运行判据，人核任务含义、保持条件和成本；重点防止把参考答案或包装当验收。上游`test_sql_does_filtering_not_python`自己说明仅验API契约，不实际检查SQL；C仍需独立测量性能与正确性。

### P38后备资格：冻结具体性能题，不把包装当就绪（2026-10-21）

**✅ 保留 SWE-fficiency pandas-38248 为条件后备。** 数据／参考与镜像身份已补齐，下一步核执行条件；最高水平参照沿 C17／C15 的实际选择、代表任务与独立结果要求。

**选择的目标是同一行为变快，不是修一个功能错误。** [pandas PR38248](https://github.com/pandas-dev/pandas/pull/38248)已合并，base为`4c8d66ecfe2b13607afd254443979b1ff842b6c1`；数据行内参考补丁修改`datetimelike.py`比较路径，转为双方的整数视图比较。这是上游采用记录。

#### 可接手的固定输入

- Harness固定[`12d32a2d`](https://github.com/swefficiency/swefficiency/tree/12d32a2d6800824a7d84bdb6797b5708e7b7957f)，软件Apache-2.0、README对其他项目材料声明CC-BY-4.0；pandas固定base为BSD-3-Clause。各组件分别保留notice，harness许可不扩展到整个容器。
- [数据revision](https://huggingface.co/datasets/swefficiency/swefficiency/tree/7fbfe6c2f1f409afb17acc4c3f737991ec6e1c27)：`7fbfe6c2f1f409afb17acc4c3f737991ec6e1c27`；[官方单行API](https://datasets-server.huggingface.co/rows?dataset=swefficiency%2Fswefficiency&config=default&split=test&offset=0&length=1)完整返回`pandas-dev__pandas-38248`，无截断，响应x-revision相同。API非永久快照，接手须重核revision与hash。
- 行JSON按UTF-8、键排序、无分隔空格、非ASCII不转义序列化，SHA256为`6082f7fc6f506869aa221c13945c035ab460f2c2894f4808cadc0ef4eb375803`；patch为`8346948b7136136593eee43cdda09ce6326a5fd760c91665073cf80ebd7492b5`，workload为`41af1658e4c9ef17731ae855d75d6bfd832f3f0dcc11421acc3a9d0e36e37449`。仅核单行，未下载全集或发布完整输入。
- 公开镜像`ghcr.io/swefficiency/swefficiency-images:pandas-dev__pandas-38248`的manifest digest为`sha256:ccae828b8446bd55f2e2323017c2746c36345f508a1ba1601db3f1496f026a59`；匿名manifest读取成功，16层压缩合计2,947,021,784字节（约2.74GiB），未拉取层。展开空间、架构和实际依赖版本待核。

#### 不缩减原验收来制造成功

原workload比较两组各一千万元素的日期数组，使用25次重复、每次10次目标比较；setup不计入目标计时。输出均值与标准差；全样本留存须显式加日志，规模与重复数保持不变。

原数据列81个guarding文件与43,051个PASS_TO_PASS标识，FAIL_TO_PASS为空；前两者不是可相加的两组通过数。[固定test_spec](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/swefficiency/harness/test_spec.py)依实例构造正确性入口，工作负载不能替代它。云端命令查找未见docker／podman，未安装运行；资源与半天准备可行性待核。

#### 先追实际入口，再解释收益字段

**按默认 CLI 路径比较同量纲的工作负载均值。** 固定[`cli.py`](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/swefficiency/cli.py#L95-L123)实际调用`run_validation_main`，其[收益计算](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/swefficiency/harness/run_validation.py#L711-L725)是before/after工作负载均值；[report入口](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/swefficiency/report.py#L80-L98)也从保存的均值重算倍数。该比值是速度倍数。

另一个[`run_evaluation.py`](https://github.com/swefficiency/swefficiency/blob/12d32a2d6800824a7d84bdb6797b5708e7b7957f/swefficiency/harness/run_evaluation.py#L270-L303)把before工作负载均值与after整次命令墙钟混算后写进report.json。有限搜索未发现默认报告消费此错误字段，故不能据此判定默认 CLI 或论文数字错误；该分支未运行。

#### 为什么不改选新发现的 PERFOPT T6

[PERFOPT-Bench论文](https://arxiv.org/html/2607.07744v1)提供性能比较线索，本轮未找到足以改变02默认的等投入证据。网页抽取为空后，云端浏览器读到[论文所链产物](https://anonymous.4open.science/r/Dataset-D3CC)，页面自称HardOpt-Bench。

**T6 不是当前云端的直接 Linux 替代。** [T6说明](https://anonymous.4open.science/r/Dataset-D3CC/Task6/issue.md)当前明确Windows x64／MSVC v143，旧Linux gcc契约被替换；test.sh仍要求build.sh，而公开Code根树只见build.ps1。不为此迁移到用户电脑。

已读[test.ps1](https://anonymous.4open.science/r/Dataset-D3CC/Task6/test.ps1)比较小规模verify hash，再取内部TOTAL_MS的5次中位数判断10倍门槛；未见论文所述隐藏验收调用，故全规模语义与完整评价器交付仍未核实。源码raw读取被策略拒绝后停止、未换路；不据局部源码推断作弊或漏洞。

版本／许可链未齐：入口只有源日期、研究用途声明，没有固定SHA或源码字节hash。仅保留线索，未复制完整任务、安装或运行。

**执行断点**：容器隔离探针NETLINK_ROUTE访问被平台拒绝，未拉镜像，未放宽隔离或换路重试。执行条件获准且成本符合原约束后，才重核单行输入、重放完整base/reference守护范围与同量纲时延；此前只做资料查漏。

### V2后备资格：公开资产不等于本地同协议可跑（2026-10-21）

**V2 保留为条件后备，当前不下载／接入。** 本次接续解盲未决项，先核隔离条件再准备镜像；未重开留出搜索或替换 Datasette。

**最高水平卡**：ScaleAI V2 的固定任务、gold／nop双门与干净环境复评是领先包装参照；它能否降低P38准备与误判代价、主流采用情况均未知。比较基线沿C17。

[V2固定README](https://github.com/scaleapi/SWE-bench_Pro-os/blob/66f92766bba642462d4bbe5479e83f91f9211862/v2/README.md)明确镜像可匿名取得、架构为linux/amd64；运行示例则使用Modal。[2026-09-22发布门](https://github.com/scaleapi/SWE-bench_Pro-os/blob/66f92766bba642462d4bbe5479e83f91f9211862/v2/GATE.md)报告Harbor 0.22＋Modal下gold通过642题、nop无题通过。这是上游判别门，不证明无账号本地执行，也不证明必须用Modal。

**只替换运行后端不足以保持原协议。** V2要求Agent阶段断网、模型端点例外，准备和verifier阶段保留网络。[Harbor v0.22.0](https://github.com/harbor-framework/harbor/releases/tag/v0.22.0)对应`4407eb5227a2ff4f0d3f16b2eb48849382fdf276`；已读该发布版本[Docker实现](https://github.com/harbor-framework/harbor/blob/v0.22.0/src/harbor/environments/docker/docker.py)的`_requires_egress_control`／`capabilities`，断网、allowlist和动态切换能力依赖egress-control；其[sidecar配置](https://github.com/harbor-framework/harbor/blob/v0.22.0/src/harbor/environments/docker/docker-compose-egress-control.yaml)要求NET_ADMIN／NET_RAW。[基础环境](https://github.com/harbor-framework/harbor/blob/v0.22.0/src/harbor/environments/base.py)校验策略支持，缺少动态能力时拒绝切换。这些探针未运行；其他容器路线的拒绝不算V2失败。

Agent 分开记录资产可取得、后端支持策略、环境允许和实际判别通过，人核约束与成本。重开需有合规且保持协议的环境，再补具体实例、许可链及本地gold／nop验证；本轮仅核资料与源码，未安装或运行应用、模型、容器。
