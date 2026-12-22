# 15 · 按任务类型的打法

> 任务起点见下。需要给 Codex 加知识、工具或流程，先看[五情境入口](01-agents/codex.md#五种情境先做最小改变)。

## 先动手：改善 Agent 的一项能力

先选当前编码协作中的缺口，再用真实任务判断做法是否有用。

| 你希望 Agent 做得更好 | 从哪里开始 |
|---|---|
| CI 失败很多，或后继变绿却不知是否修到原问题 | [先读原 job 再定复验范围](#ci-报红先找实际失败再决定让-agent-重跑什么)：核 checkout、选测与真实结果，沿共因查依赖 |
| 只在取消、清理或回调交错时卡住 | [把先后顺序变成检查](#异步交错才卡住先固定事件顺序)：看任务为何退出，不靠加长等待求绿 |
| 取得运行态证据，定位实际走过的分支 | [原生调试路线](#先让-agent-停在真实执行处再猜分支)：读回错误先核落盘值，分支未知用 pdb／窄 trace；需要具名跨客户端调试再接 MCP |
| 准确接收页面修改意图 | [页面批注](03-context-engineering.md#210-页面批注交意图也要交当前对象)：交接对象与意图，核当前页面身份后修改 |
| 按领域约束选择改法，而不是关检查求绿 | [框架原生反馈](05-skills-and-plugins.md#框架反馈已经可执行时先让知识进入改法)：用真实Next构建失败区分stream／cache／block，保留实时库存 |
| 在 API 改稿前获得可定位的兼容性反馈 | [发布契约实试](../experiments/oasdiff-contract-review.md)：实际JSON诊断指出受影响请求；合理的输入收紧仍需版本与兼容决定 |
| 父任务改动后继续子任务，不覆盖其他工作 | [依赖分支接续](08-multi-agent.md#有依赖的分支更新父层再接续消费者)：定位冲突所属工作树，再恢复并验消费者与父链 |
| 获取项目依赖的窄知识 | [TanStack Intent](05-skills-and-plugins.md)：从已装版本加载任务配方，观察哪条知识改变实现选择 |
| 分清同名声明与真正消费者 | [语义定位实例](03-context-engineering.md)：Jedi 导航改变 cattrs 补丁范围，避免给所有后端做同一种修改 |
| 正确继续已有工作 | [Codex 接续与恢复](01-agents/codex.md)：按当前版本区分恢复配置、历史记录与外部执行状态 |

已有 [Oil UI](#11-完整示范修复公开项目的-css-资源打包)、[SQLite](#13-关联表升级整批回滚也要保住子记录)、[xarray](#实例已合入修复仍漏掉多层索引)等补丁和可运行脚本保留在下文，供对应任务复用；具体试用范围见各实例。

## 0. 总表

| 任务 | 最大的风险 | 关键动作 | 验证手段 | 自主度（见 [14 第 7.1 节](14-synthesis.md#71-这个任务该给-agent-多大自主权)） |
|---|---|---|---|---|
| [理解陌生代码](#1-理解陌生或遗留代码) | 自信地讲错 | 只读探索 + 要求引用文件和行号 | 抽查引用 | 高（只读） |
| [调试](#2-调试) | 修症状不修根因、改测试让它通过 | 收证据、尽量复现，定位且获授权则修 | 回归＋实际路径，列未验项 | 按风险与授权 |
| [新功能](#3-新功能) | 把切片当完成、漏生产接手 | 目标明确做至可接收，不确定处用切片取反馈 | 用户路径＋实际交付入口 | 授权内推进，人定关键取舍 |
| [重构](#4-重构) | 行为悄悄改变 | 先核既有行为保护，缺时补特征测试 | 重构前后测试一致 | 中高 |
| [整项维护审计](#41-整项维护覆盖范围与补丁大小分开) | 短名单冒充查全、误删运行保护 | 按约定范围核覆盖，再分片修改 | 已查／未查及保留理由、实际消费者 | 审计与修改授权分开 |
| [大规模迁移](#5-大规模迁移与升级) | 漏例外、损依赖／状态 | 选迁移器／Agent 补丁，按机制扩量 | 消费者、重跑与恢复 | 按风险、覆盖与授权 |
| [补测试](#6-补测试) | 写出永远不会失败的测试 | 先选保护既有行为或查当前差异 | 已知 bug 验 red/green；未知核行为／意图 | 高 |
| [性能优化](#7-性能优化) | 凭感觉改、没有数据 | 测量瓶颈并确定不能改变的行为 | 基准数据 + 语义对照 | 按影响与授权 |
| [代码评审](#8-代码评审) | 挑刺、过度设计 | 先原生定向评审；需排除实现推理时用独立上下文 | 每条都要说明如何证明 | — |
| [文档与杂活](#9-文档提交信息发布说明) | 事实、权限或兼容说明写错 | 按推理需求和错误代价选模型 | 核对来源、命令和相关行为 | 按风险 |
| [原型和一次性脚本](#10-原型和一次性脚本) | 无人改用、原型直上生产 | 比现成、窄补充、全替代，按使用补差距 | 试验目标；真人／数据另验安全恢复 | 高（授权内） |
| [已有产品改进](#102-已有产品按问题选择改进) | 难用、改法伤原任务／维护 | 按交互／实现问题选改法 | 按机制验路径与撤回条件 | 按影响与授权 |

## 1. 理解陌生或遗留代码

**✅ 从要改的一个行为反向定位，先用项目已有搜索／LSP走通调用路径，再补缺的那一种检索。** 接手结果应是“改哪里、会影响谁、怎样确认”，不是整仓概览或四个工具都调用一遍。

| 卡在哪一步 | 先补什么 | 返回修改前要核什么 |
|---|---|---|
| 不知道相关模块在哪 | 公共仓库可用 DeepWiki 目录找入口 | 回当前固定源码核路径，wiki不裁决旧版本API |
| 知道名字，不知道实际调用谁 | 先用原生搜索／LSP，已有 Graphicle 可辅助导航 | 核别名、局部同名与真实调用方，不按影响图删测试 |
| 不知道项目这版依赖怎么调用 | 先读对应版本官方文档，需要时补 Context7 精确ID | 以项目实际依赖版本为准，再核返回原文tag |
| 契约已知，但缺现成使用例 | 用 Grep 查公开调用点 | 看完整上下文、资源释放和许可，不复制首条命中 |

这些分流来自[已有工具实试](research/2026-10-22-frontier-trials.md#deepwiki先找模块再回固定源码)，不是安装清单；原生入口够用就直接推进。

给现有 Agent 的接手任务可直接这样写：

```text
目标：在当前项目中定位“[要改变的行为]”，先只读，不改文件。
核当前提交、工作树差异及相关依赖版本，只读项目指令和相关实现。
沿一条真实输入到输出的路径给文件:行号，区分源码确认、运行观察与推断。
交回最小修改落点、必须保留的调用方／行为、现有相关检查及未解决条件。
已有搜索够用就不加工具；只有会改变实现且现有资料无法回答的问题才问我。
```

**例：同名的 `retry` 不一定是同一个函数。** Graphicle 0.1.4 在本仓两文件反例中，把 `shadow()` 内部局部 `retry` 连到外层导入函数；默认和 precise 都有这条错边。替换模块绑定 `app.retry` 后，`direct()` 报错而 `shadow()` 正常返回，说明应核作用域后再定影响范围。读者应交回这条区分依据，而非一张“看起来连通”的图。[已保存的反例与真实输出](research/2026-10-22-frontier-trials.md#graphicle导航有用影响图需要核对)，未复测。

**按改动跨度选接手粒度：摸清跨模块共享契约、多调用方或未知版本基线时用上方 5 行模板；单文件局部查点或单一参数定位直接用 1 句“只读、不改文件、给 `文件:行号`”短提示。** 跨模块场景用 5 行模板能避免漏掉次级调用模块与环境版本差；单文件简单查点强套完整模板会带来 2–3 倍无效耗时与 token 开销。详见[任务剧本与计划/测试选路双仓实测汇总](research/2026-12-13-playbooks-and-planning-paired-trials.md)，他仓采用 0。

定位完成后，已有授权再接[调试](#2-调试)或[新功能](#3-新功能)；仅要求解释时止于走读，词表按需整理（见 [03 §2.2](03-context-engineering.md#22-指令文件到底有没有用研究证据)）。

**依据**：[2026-10-23 工具局部实试](research/2026-10-22-frontier-trials.md#graphicle导航有用影响图需要核对)（DeepWiki / Context7 / Graphicle；工具组合端到端模型对照仍未验证）；2026-12-13 上述 5 行只读接手模板双仓双臂实测，使用 `codex-cli 0.172.0`、`gpt-6.2-sol` `low` 档与独立 `agy` 换位盲评。

### 1.1 完整示范：修复公开项目的 CSS 资源打包

**🧪 从调用者走到真实补丁：Oil UI 的合法 CSS 字符串续行原本无法打包，修复后同一输入生成离线比较页。**

1. **固定项目并复现。** 对 Oil UI `7002e1a3` 的真实 `build_explorer.py` 输入带续行的本地 `@import`／quoted URL，先确认 CLI 报资源不存在且保留旧产物，不另造替代打包器。
2. **检索后核调用语义。** `rg` 定位共享解码器，已有 Graphicle 列出 `embed_css`／`check_css` 等调用者；回源码和 CSS 规范区分字符串与裸值，只让 quoted string 开启续行处理。
3. **用反例收窄补丁。** 先加失败行为回归，再补实现；“先删续行、再解码”会误处理成对反斜杠，最终用单遍解码，并验证非法裸 URL 续行仍被拒绝。
4. **运行真实入口接收。** `python3 experiments/replay_oil_ui_css.py /path/to/oil-ui-checkout` 新建隔离副本，完成红→绿、58 个非浏览器测试与实际 CLI 产物检查，保留单 HTML、输入和结果；Graphicle 不是重放依赖。

[补丁、命令与返工记录](research/2026-10-23-real-coding-demo.md)可直接复用；原 53 项加新增 5 项共 58 项通过，3 项浏览器、1 项 Windows 及 `data:` scheme 未覆盖。

### 1.2 接收已有补丁：修文件保存，不重写同题方案

**🧪 先找上游已有的修复，再用旧代码反例、真实入口与失败注入接收。** python-dotenv #713 提出文件替换前缺同步，Imkkey 的未合并 #717 已有实现；本例复验现成补丁，不重复提交一份。

1. **核意图与固定差量。** 旧实现先替换文件，补丁在替换前加入 `flush`／文件 `fsync`；不要把“原子替换”直接理解为掉电后仍在。
2. **让新测试先遇见旧代码。** 移入上游七项回归，旧实现六项失败；接收固定补丁后，项目295项测试及七项独立验收通过、无跳过。
3. **实际操作结果文件。** 真正子进程完成 set／get／list／unset，UTF-8内容正确、旧权限保留、缺键返回失败；另在进程内注入同步、替换和清理错误，核旧文件及原异常。
4. **把未解决的边界留清楚。** 清理失败会留下临时文件并警告，不能承诺无残留；补丁没有目录同步，测试不证明断电耐久，也不代表上游已经接受。

准备 POSIX、Python 3.12+、Git 与 pytest 后运行 `python3 experiments/replay_dotenv_acceptance.py --python .venv/bin/python`；[完整说明](research/2026-10-23-existing-patch-acceptance.md)可复用（仅源码 CLI，无包安装或上游提交；python-dotenv #713/#717，2026-10-23）。

### 1.3 关联表升级：整批回滚，也要保住子记录

**🧪 用现成 sqlite-utils 升级两张关联表为 STRICT，并交回可重新打开查询的数据库。** 先分清原生 ALTER 能否完成：只改列名不必重建；本例的严格类型转换才走表重建。可运行入口与两轮真实演进见[本节记录](research/2026-10-23-sqlite-migration.md)。

1. **别只验“约束有效”。** 旧实现重建父表会级联删光三条子记录，外键检查仍为空；接收后的库会拒绝这一危险事务内操作，保留原数据和结构。
2. **按提交目标选路径。** 父表单次升级可让 `transform()` 自己管理事务与外键；必须整批升级时，先在外层事务开始前关外键，在提交前显式校验，再在退出后恢复原设置。
3. **让失败真的撤回变化。** 本例分别验证内层撤回、外层结构／数据一起撤回，以及人为写入孤儿记录后整批回滚；内层 savepoint 释放不等于外层已经提交。
4. **接收实际产物。** 关闭后用真实 CLI 重开 JOIN，核两位作者、三本书和列类型／NOT NULL／主键／外键／STRICT，再在副本核后续级联。

准备 Git、Python 3.10+、SQLite 3.37+与[已测依赖](../experiments/sqlite-migration-requirements.txt)，执行 `python3 experiments/replay_sqlite_migration.py --python .venv/bin/python --tests --output ./sqlite-migration-output`，会保留 before／after 数据库、查询 JSON 和检查日志。仅使用新建合成数据；未验证生产并发、崩溃耐久或任意复杂 schema，也不证明模型提效。

**依据**：[本仓实试／范围，2026-10-23] sqlite-utils 升级两张关联表与两轮真实演进；仅合成数据，未验生产并发、崩溃耐久与复杂 schema；核实 2026-10-23。

## 2. 调试

**✅ 把实际失败、预期结果和必须保留的行为一起交给 Agent，让它沿触发路径修到验收。** 已有失败测试、日志或补丁就接着用；缺什么证据再补什么。

把方括号换成当前问题，直接发给正在编码的 Agent：

```text
修复 [实际问题]。在 [版本／启动入口]，执行 [输入与操作顺序] 后，
预期 [可观察结果]，实际 [结果／关键错误]；保留 [现有行为与禁改范围]。
已有入口：[失败测试、日志位置或相关文件]；已有补丁：[分支／diff，没有则删去]。
先读项目指令，核当前改动与已返回结果，再从原入口复现；
沿实际调用找出造成这次差异的位置，用证据解释根因，再改相关实现。
复用相关测试；缺少覆盖时，在原套件补能因这次问题失败的回归，再改实现。
修后重跑同一触发路径、相关测试和项目必跑检查，核保留行为仍成立。
交回根因与改动、修前／修后实际结果，以及未完成的验证和具体原因。
```

**测试全绿但用户仍失败，就补测用户失败的那一步。** 先核同一输入、状态和实际运行版本，再看现有测试是否真的走过它。日志先取错误附近与对应请求；根因仍有两种解释时，做一个能区分它们的检查。已有定位就直接修，跨提交才出现的回归再用下节的二分定位。

**先让 Agent 拿到能判错的真实反馈，不把所有验证工具都写成必跑步骤。** 只有缺陷由视觉排版或动画决定才要求看图；状态/顺序类 bug 直接读真实事件日志更快（见 [Sortable 同题对照](../experiments/strong-short-task-20261117/README.md#sortable-单题接收11-24)）。涉及跨函数隐含兼容契约或需补多层回归时用上方 8 行模板；已明确文件行号与目标单测的单点 bug 直接给 2–3 句短提示并**显式限定测试文件**，避免笼统写“跑项目必跑检查”拉起无关慢速或浏览器套件导致超时（双仓对照详见[任务剧本与计划/测试选路双仓实测汇总](research/2026-12-13-playbooks-and-planning-paired-trials.md)）。

**不能复现时交回已排除项与缺口；兼容修复按输入机制选范围。** 例见 OCRmyPDF [两种故障分流](research/2026-10-12-development-conditions.md#ocrmypdf兼容修复按输入机制分流)；真实 CLI/API/浏览器验收按[验证页](decisions/verification.md)。

**依据**（2026-10-25；双仓实测补验 2026-12-13）：[BAML 双 PR](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划) · OCRmyPDF · [Sortable 接收](../experiments/strong-short-task-20261117/README.md#sortable-单题接收11-24) · [任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)。

### CI 报红：先找实际失败，再决定让 Agent 重跑什么

**🧪 先把失败 job 的真实输入交给 Agent，再选择复验；不要从红叉数量出发逐条改测试。** 适合已有 CI 日志、选择清单或测试报告的项目。先只读取证，修代码、触发 CI 或提交仍按任务授权；日志不可见或过期时交回缺口，不把新跑的一轮当旧现场。

把原 CI 链接放进下面这段，直接交给当前编码 Agent：

```text
诊断 [PR／失败 run 链接]，先不改代码或重跑 CI。
固定 run、attempt、失败 job 和日志实际 checkout SHA；另记 PR head 与 base。
读完整 job 列表和失败阶段，区分静态检查、安装、收集、执行、收尾失败。
从原命令／配置、选测清单、分片日志、测试结果分别取证：
哪些文件被选中、哪些交给这个分片、哪些 nodeid 真正运行或收集失败？
沿首个决定性异常找生产调用与实际依赖版本，判断是否共同原因。
若已有修复与后继绿，比较代码、依赖和选测条件，再判原失败是否覆盖。
交回最窄可执行复验、必须保留的检查、未取得的结果及原始链接。
```

**先核完整列表，再读少量决定性日志。** GitHub Actions 可从 run 页进入具体 attempt；用 REST 时，取 `GET /repos/{owner}/{repo}/actions/runs/{run_id}/attempts/{attempt_number}/jobs?per_page=100&page=1`，按分页读完，再取目标 `GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs`。`head_sha` 不是 checkout 证明，PR workflow 可能运行临时 merge；以日志实际检出值回固定源码。失败摘要能定位 nodeid，但选择器的预计数量、分片清单和 pytest 实际结果分别保留，不能相加。全量模式没有选测 artifact 可能是预期；分片清单未上传时核原 wrapper 与现有日志，只报告取得的范围，不猜完整名单。

| 查到的情况 | 接下来让 Agent 做什么 |
|---|---|
| 安装／服务准备失败，测试没有开始 | 处理对应环境条件，先不改测试断言 |
| 静态检查与运行错误指向测试调用／缺失导入 | 核生产接口契约和测试是否跟上；修后既验原断言也验静态检查，不降低生产要求求绿 |
| 多个失败沿同一 import／依赖 API 报错 | 核实际安装版本与锁文件，先用原生产调用检验共同原因；保留原失败测试待复验 |
| 后继 job 绿，但分片数量或选测输入改变 | 比较真实覆盖；要宣称原用例逐项通过，须取得对应 nodeid 结果，不能只比同编号分片 |

**实际选择：Sentry 一个分片的67个失败不需要67份补丁。** PR #130857 的选择器列17个文件、估计917 items；详查的分片实际74 items，67失败、7通过、另有4个收集错误。它们指向 endpoint 导入时访问 `CheckSeerCreditsResponse.DENIAL_REASON_NOT_ENOUGH_CREDITS`，实际安装的 `sentry-protos 0.117.0` 没有该 API。作者只把声明／锁定依赖补为0.118.0；失败 checkout 是 `1628f89f`，不是 API head `c63023df`。

本仓以与原锁哈希一致的两个正式 wheel、相同其余依赖，重放原生产字典表达式：0.117.0 在同一字段报 `AttributeError`、退出1；0.118.0 退出0，两个枚举值为1／2。使用 Python 3.13.5，原 CI 是3.13.18；这是依赖 API 的同因核验，不是完整 endpoint 或原74项测试的本地复跑。

后继 30 个全量分片通过而原先仅 10 个选择分片，因依赖锁文件改动改变选测范围；核实际版本与共同入口后再复验原失败 nodeid。

**依据**（2026-11-12 核原日志与 wheel 重放）：[PR merge checkout](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request) · [Sentry AGENTS 选测约定](https://github.com/getsentry/sentry/blob/eb0125b95bc8569b340b5025a9aaade909e4a52f/AGENTS.md#L53-L59) · [选择/失败/后继日志](https://github.com/getsentry/sentry/actions/runs/43123471057/job/130869981928) · [生产表达式 `1628f89f`](https://github.com/getsentry/sentry/blob/1628f89f5ed9ef1d4a6b3add2098d694473e9c8f/src/sentry/seer/endpoints/organization_seer_credit_check.py#L1-L24)（`sentry-protos` `0.117.0` vs `0.118.0`）。

### 跨多次提交的回归：先验判定，再交 Agent 二分定位

**👀 已有稳定复现和已知正常／异常提交时，可让 Agent 在独立 worktree 跑原生 `git bisect run`，不必安装额外 Skill。** 先在两端运行同一复现脚本：0 表示目标症状不存在，1 表示已观察到目标症状，125 表示该版本无法完成测试。缺命令、缺依赖或无关构建失败不能直接当目标回归；Git 会把126／127也判为 bad。若正在查的就是构建失败，对应失败则不能跳过。两端不能可靠区分时，先修复复现或核环境，不开始二分。

把复现脚本放在切换的工作树外，保存逐步输出和 `git bisect log`。找到候选后重验它与相邻可测版本，再解释原因、提出修复；边界附近被跳过时，可能只能给出多个嫌疑版本。只想找“哪次合入使主线坏掉”可用 `--first-parent`，结果可能是 merge，并非分支内具体补丁。独立 worktree 保住原 checkout，但不会隔离外部服务和共享缓存；已有明确 diff 可直接验收时不加此流程。

**依据与范围**：[Git 的退出码、skip 与 first-parent 契约](https://git-scm.com/docs/git-bisect)、[worktree 独立的 HEAD／bisect 状态](https://git-scm.com/docs/git-worktree)；[Sirius 实际 Skill](https://github.com/sirius-db/sirius/blob/2477888eb3059b8993f7ced9d1b0784101cce9ff/.claude/skills/bisect/SKILL.md)要求把无法构建与结果不符分开，但示意脚本仍需补具体分类；[Chromium 实际 Skill](https://github.com/chromium/chromium/blob/c0ae222cd8985cff52f6a010879c82b041709f7f/agents/skills/bisect/SKILL.md)在同步依赖和构建后让用户判设备结果，不能只凭构建成功判 good。方法整理，核实2026-11-04；本仓未在真实回归上试用，不宣称节时收益，也不照搬项目专用构建命令。

### 命令疑似挂起：用运行证据选择修复，不先重写

**✅ 先让 Agent 跑真实命令、核输出与落库结果，再对卡住的阶段取栈；有上游修复就用同一消费者验证，不另造补丁。** 并发任务可对照原有串行入口：如果单条命令正常、并发收尾异常，优先查线程池和回调，而不是替换业务算法。

beets 的缺文件报告中，Agent 用公开音频副本、独占 SQLite 和真实 FFmpeg 命令，定位到异常观察线程忙等、主线程等待线程池收尾。当前主机最终会退出；同一 120 条场景原并发版耗时 110.6 秒，上游 #7112 为 6.6 秒，处理计数相同。因此采用已有修复，不重复实现；原报告平台的无限挂起尚未复测，缺文件提示尚未实现。

起点：[固定版本、完整复现脚本与应用／回滚命令](collaboration/local-jobs/A-RUNTIME-DIAGNOSIS-001.md)。复用现有日志与 stdlib `faulthandler` 即可获得这次证据，不必先加 debugger 服务。

**依据**：[本仓实跑／一手] 固定 beets master `d7397566` 与 PR #7112 `bbeb7ebc`，真实 CLI、线程栈及数据库／标签核对；[社区：单例] #6963／#5449。Windows／Python 3.13 单主机七次不同场景运行，非性能收益重复试验；原 macOS／Python 3.14 未复测，PR 尚未合入。核实 2026-10-25。

### 异步交错才卡住：先固定事件顺序

**先让 Agent 复现“谁先发生、谁在等谁”，再修调度或清理；不要先加长超时、吞取消异常或把并发改串行。** 现有原生事件、检查点和任务状态通常够用，不必先装调试插件。超时用于让失败有界退出，不是正确完成的判据。

把下面任务附在已有 issue／失败入口后，保留原复现：

```text
复现 [取消／清理／回调交错导致的真实故障]，保留原输入和并发语义。
先跑原程序；记录关键事件的实际顺序、等待对象、取消与退出原因。
用项目原生 Event、屏障或调度检查点固定必要先后关系，不靠猜一个更长的 sleep。
检查点只表示让出或任务暂时阻塞，不等于业务已经完成；完成需读回对应事件或结果。
在旧实现上确认目标失败，再对现成修复或最小改动重跑同一消费者。
核正常完成、取消／错误与资源清理；已有多后端项目保留后端对照。
交回事件序列、是否靠超时才退出、实际修复及保留行为。只复现某一交错就明确范围，
不要把重复若干次通过称为所有调度安全；无法控制的外部时序另列待验。
```

**实做：打印“退出了”会误判取消已修好。** AnyIO #1486 的原程序在已取消的任务组中，先做屏蔽取消的清理，再启动 helper 并等待它。旧实现的 asyncio 路径是“清理超时 → helper 才清理”；Trio 则先完成 helper。原有 PR #1487 恢复取消投递后，两个后端都变成“helper 清理 → 等待者收到完成 → 清理正常结束”，而不是靠截止脱困。保留 shielding 和新任务运行至首个检查点的契约，不能简单取消所有新任务来求绿。

**方法对照与范围**：Claude 官方建议给 Agent 可运行检查；Trio 提供显式任务顺序与等待阻塞的原生工具，比任意墙钟等待更能表达这类检查。这里采用原生机制，不要求所有任务换框架；压力重复可补覆盖，不能替代已知失败顺序。本次在 AnyIO 当前主干固定版本应用现成补丁，未向上游重复投稿，也不把本地候选说成正式发布。原程序及事件读回通过，相关 taskgroups 全文件 592 passed、6 skipped、4 xfailed；仅 Linux／Python 3.12，未证明跨平台或所有时序安全。

**依据**：[官方 Agent 实践](https://code.claude.com/docs/en/best-practices#give-claude-a-check-to-run)；[Trio 任务顺序工具](https://trio.readthedocs.io/en/stable/reference-testing.html#inter-task-ordering)；[真实用户复现 #1486](https://github.com/agronholm/anyio/issues/1486)、[既有修复 #1487](https://github.com/agronholm/anyio/pull/1487)，目标主干 `9df02f0b`、候选 `7c0651e2`；[取消与屏蔽契约](https://anyio.readthedocs.io/en/stable/cancellation.html)。本仓实做核实 2026-11-17；无具名模型或流程效率对照。

### 先让 Agent 停在真实执行处，再猜分支

**Python 的断点／变量观察先用原生 `python -m pdb`；数据读回不对时，先对照输入、落盘值与读回值，再选观察位置。** [同输入实试与具体命令](../experiments/python-debugger-entry.md)中，pdb 与 DebugMCP standalone 0.1.2 都在未改程序里停住、取日期值、单步确认分支并正常结束，结果一致。

jrnl 的实际问题把 `23:59` 读成次日 `00:59`，但落盘 UTC 正确。Agent 因而保留解析和写入，用原生 `sys.settrace` 定位读回转换，只修这一层，再用原 CLI 与 DST 回归接收。可借用的是“先用数据排除假设，再取最窄运行值”的顺序；[固定补丁与接收](17-troubleshooting.md#真实采用先看写入值再追读回转换)已有 22 项相关检查通过，完整套件仍保留基线同样的 4 个排版失败。

需要跨 MCP 客户端调用具名调试工具时再考虑 standalone，它无需 VS Code，但仍需显式 DAP adapter；复杂对象先列名再精确求值。DebugMCP 同输入试验的程序输出只进入 host stderr，客户端是否把它交给 Agent 未验；`continue` 返回也不能代替结束状态。不要把扩展 Skill 的测试发现提示照搬给 CLI。

**依据**：[源码／本仓实试，2026-10-24] pdb 与 DebugMCP standalone 0.1.2 同输入对照，未测模型修复收益；[实际采用，2026-10-26] [jrnl CLI、落盘检查与原生 trace](../experiments/jrnl-dayone-runtime-diagnosis.md)，不是工具效率排名，未验真实 Day One 客户端或跨平台 CI。

### 接管生成服务：先交能区分原因的证据

**✅ 让生成 Agent 先复用已有 trace／日志，按目标故障交判别表与取证入口（本例为正常、主动报错、依赖不可达）。** 沿源头异常→服务包装→API→用户提示追一遍，标清最早能区分原因的信号；只有现有证据不能区分目标故障，才补低敏结构化原因／来源。已有字段和入口够用就不再加埋点，也不默认另购诊断 Agent。

**🧪 已实跑的例子：`Invalid token`来自故障开关，不是认证系统。** 固定OpenTelemetry Astronomy Shop的Payment＋flagd原生链中，同一合成请求正常时返回transactionId；仅切换开关后，实际评估`paymentFailure=1`，同trace的charge异常与handler日志指向主动抛错行，客户端收到gRPC UNKNOWN。Agent应先查最早可区分原因的信号，而不是看到token就换凭据。可复制入口与结果见[本节记录](../experiments/p49_payment_rpc.md)。

**同一个数字也可能不是同一种状态。** 本例客户端gRPC `code=2`是UNKNOWN，服务端span的OTel `status.code=2`是ERROR；后者没有`rpc.grpc.status_code`字段，不能代客户端回执。把实际flag评估、源头位置与同请求结果交给接手Agent，才有足够依据作这次诊断。

完整应用API按字符串将该错误呈现为payment decline、错误目标也可被包成Internal，这两段仍是源码证据，未扩跑Checkout／frontend。缺少Payment span也不能单独证明服务宕机；维护人核当前依赖目标、关联与导出链，再决定操作。

**当前最高水平参照（本项，2026-10-21核实）**：Tao 等7月可观测代码研究把可运行与故障信号分验；Cursor 团队9月 Rollouts 从 diff 制定发布观察计划、消费已有遥测。前者关注生成的诊断语义，后者关注发布后的判断；本仓先选低投入可行层，因为缺信号时观察 Agent 也无从判别，同题最优方案仍未知。[来源、三路固定证据与交付要求](research/2026-10-12-development-maintenance.md#p49生成服务的故障证据)保留比较和边界。

**撤回条件**：取不到原始证据、相关性未核或只有顶层码，就交“付款路径失败，原因未定”，撤回自动根因结论；人核业务分类、数据最小化及重试／回滚权限。源码判别表不是运行验收，实际发布仍需接收者能取到同一请求证据。

**依据**：[研究：可行层默认] 本仓故障诊断路线；[本仓实试，2026-10-24] OpenTelemetry Astronomy Shop Payment＋flagd 链；[一手：源码；经验] 应用包装与错误呈现；[研究；一手：厂商自述，核实 2026-10-21] Tao 等 7 月可观测代码研究与 Cursor 9 月 Rollouts；[经验] 撤回条件；核实 2026-10-24。

### 实例：翻页保留旧行，同时显示等待

**保留原有 `await`，把等待提示与分页按钮的禁用依据改成同一边界的 `$effect.pending() > 0`。** 固定SvelteKit公开复现里，类型检查原本全绿，翻页时却是pending已有、旧行保留、按钮仍可用；两处修改后，编译组件试验能在等待期间显示提示并禁用Previous／Next，收到新页后恢复。

Agent先手动读取官方窄Skill的async资料，区分首次boundary占位与后续异步工作，再修改真实Data组件；官方autofixer实际运行无报告，但不能代替行为验收。没有改成社区建议的 `.current` 路线来牺牲原有await语义，也未验证自动加载Skill或模型收益。

[两行补丁、失败到通过的重放与输入校验](../experiments/svelte-refetch/README.md)可复制。人核边界是否含其他异步工作、哪些控件该禁用；本例Limit输入仍可改。实际Query类与组件在jsdom通过，服务端schema／handler和独立SSR另验；生产构建及[真实浏览器正常翻页、URL同步与刷新](../experiments/svelte-refetch/README.md#真实浏览器等待保旧行完成后交新页)已补验；错误恢复、缓存／重复请求与专门hydration诊断仍未验。

**依据**：[本仓实试／范围，2026-10-23] 两行补丁、失败到通过重放与输入校验；[一手／本仓实试] 官方窄 Skill 与 autofixer；未验证自动加载 Skill 或模型收益；核实 2026-10-23。

### 实例：升级后远程CSV失败，先拆传输与解析

**普通GET能拿到小CSV，库升级后却读空，先核实际HTTP方法，不先加重试或改查询计划。** 受QuantEcon已修复事故启发，本仓自写协议夹具观察到Polars 1.44.2普通GET成功，而2.0.0先查HEAD；假零长度元数据会让新版报空文件，正确HEAD／range对照则两版都通过。

采用路径是显式GET→检查状态→bytes解析→核预期列和类型。它在两版保留相同Date／Float64数据，并拒绝404、超时、坏数值、空内容、HTTP200的HTML及缺URL；[安装与可复制重放](../experiments/polars-http/README.md)保留正常对照与失败验收。整个响应进入内存，只适用于大小可承受的小CSV，不替代大文件的流式或范围读取。

Agent查安装版本和传输日志，人核数据契约及响应大小。所读官方Skill主体的版本核对原则有用，但没有这条HTTP故障配方；不为用Skill硬改成lazy。**这是合成机制复现，不是FRED线上复测、上游补丁接收或模型收益证明**；维护者已有修复归属与未取得的补丁范围见入口。

**依据**：[本仓实试／采用边界，2026-10-23] Polars 1.44.2 与 2.0.0 的 HTTP 传输对照；[一手／本仓实试] 官方 Skill 与合成机制复现；非 FRED 线上复测或上游补丁接收，不证明模型收益；核实 2026-10-23。

### 实例：已合入修复仍漏掉多层索引

**接收旧修复后，沿API支持域找遗漏，而不是只换几个普通输入。** xarray已修单索引的临时名称碰撞，但固定当前源码仍只查 `index.name`；合法MultiIndex层名为 `__temporary_name` 时，同名坐标会被数据静默覆盖。对照接口支持域与原始Series后，本仓补丁改用现有 `get_temp_dimname(index.names, ...)` 避开全部层名，保留原Series名称。

Agent复用现有命名helper，生成器直接覆盖连续候选碰撞，并用固定反例保证每次可见；人核原始值、每层坐标与输出名称，不把合法失败输入过滤掉。[补丁、属性／定向回归与可复制重放](../experiments/xarray-multiindex/README.md)保存修改前失败、修改后通过的路径。

独立复核与最终固定源码重放通过；消费者精确往返主张限完整笛卡尔积，其他不完整组合仍按接口允许的补NaN语义判断。补丁尚未提交或获上游接收，也不是全库CI、支持版本矩阵或Skill／模型收益结论。

**依据**：[本仓实试／操作选择，2026-10-23] xarray MultiIndex 补丁、属性／定向回归与可复制重放；[验证范围] 补丁未提交或获上游接收，非全库 CI、支持版本矩阵或模型收益结论；核实 2026-10-23。

## 3. 新功能

**✅ 目标明确就做到可接收；有关键未知时，用可运行切片尽早取反馈。** 切片不是默认停止条件：让 Agent 按约定目标核对界面、数据、调用者与实际交付入口，报告缺项；人决定业务取舍和发布权限。

**已有采用结果按任务缺口选用：**

| 当前要交付什么 | 推荐组合与已验证的改变 |
|---|---|
| 规格需要被真实组件消费 | [MDX：原生 Agent＋OpenSpec delta＋官方 AST＋独立 React 消费者](07-workflows.md#从规格到实际消费者原生-agent-完成一次扩展及二改)，用二改核旧约定和组件仍保留；纯文字需求沿用 Markdown |
| 给既有产品加阅读偏好 | [Memos：复用渲染链＋稳定 block id＋红绿回归](07-workflows.md#2-标准节奏探索--计划--实现--提交-)，两条渲染入口与焦点恢复改变了实现；匿名阅读路径已实跑，owner 写入／写后焦点未验 |
| 复杂组件继续改需求 | [Maka：当前组件契约＋直接测试＋目标 Storybook play](23-browser-verification.md#先让真实组件接住续改再验完整应用)，实际修正选择器恢复和发送等待；没有 Storybook 的项目先用原生反馈 |
| 测试通过后仍需确认新行为 | [Datasette：变更行反馈＋产品请求＋独立重放](#测试全绿后让-agent-看见改动行再核消费者)，用整数绑定与重复字段／元数据回归验结果；覆盖率不替代消费者 |
| 依赖升级时官方规则没有命中 | [Memoh：核真实调用＋保留兼容定义＋按消费者接收](#5-大规模迁移与升级)，四文件工程起点已接收；持久缓存兼容仍未验 |

**✅ 任务包含上线或用户恢复时，收到“修过了但还不行”，先分尚未交付还是需要重新定位。** Agent核目标渠道、版本／构建和开关范围：修订尚未到就追交付；相关版本仍失败就重查当次路径，不用另一人的成功回执覆盖。只要求代码／PR的任务可以按该范围完成，不能因此声称目标用户已恢复。

[VS Code GHE登录修复](research/2026-10-12-baml-and-review.md#修复合入后等待交付还是重新定位)合入后，一名原复现参与者确认Insiders恢复，随后仍有Stable等待及1.140失败报告。1.140固定源码含原修补，不能把所有后续反馈归为发布时差；也不能凭同症状就认定同根因、重复补丁或回滚原修复。

**已有错误指标未升高，却有用户可见回归，也应重新判断接收。** Amp 的 10-13 公开转录 10:59 描述所观察的 inference errors 指标未升高但出现用户回归，作者要求撤回。Agent整理实际结果，人按影响与既有权限决定暂停扩量、关闭开关、撤回或另修，不由本建议授予部署权。

默认复用现成发布信息和实际路径，不为小修强加观测平台。Willison 的 10-09 博客功能在预览可用后仍调整生产导入，说明交付入口也须符合目标；用户只要原型时仍按原型交。

**✅ 从个人功能扩成协作，先保旧数据，分开共同属性、个人覆盖与原资源授权。** Agent追数据→服务→双端消费者；人定传播与退出语义。少量共享先用现成局部入口，不reset重做；Only me可能只管本次写，离组也不等于撤权，须在第一次产物上继续改并读回。见[两轮人物标注设计](research/2026-10-12-development-conditions.md#p26单人标注扩成多人协作)，仅源码与设计、未运行应用。

| 尚未确定什么 | 做法 |
|---|---|
| 目标、接口和验收已有依据 | 在授权内直接做并验证，不因规模大补齐流程 |
| 业务规则或兼容契约未明确 | 先澄清会改变实现的取舍，再更新已有计划 |
| 跨层依赖或可运行反馈路径未清楚 | 梳理必要接口／调用关系，选能尽早试用的垂直切片 |

按真实接口／依赖实施，不统一规定前端与数据库顺序；100–200 行只是拆分参考。写清任务、验收和需询问的取舍，跨会话保留最新目标、约束、结果与下一步。切片建议见 [07](07-workflows.md#34-大功能的前置设计与垂直切片-)。

**✅ 用户要求扩功能时，先还原任务并试用可能满足需求的已有入口。** 若只难发现，先改善入口／说明再决定扩混合视图，不凭源码已有就关闭需求。[Clink 用户实际改用历史弹窗](research/2026-10-13-product-feedback-contract.md#clink先试已有入口再决定扩功能)；入口改动后仍有人未发现过滤方式。

**✅ 新增视图先复用语义相同的业务组件，等具体需求出现再补窄扩展点。** 说明修改层与须检查的旧调用者。见 Discourse 的[前后源码](research/2026-10-12-development-conditions.md#discourse共享组件承接后续需求)；落地不等于上线或维护收益。

**已有设计系统改主题／密度，先让Agent保原primitive、token作用域和本地修复。** 主题局部应用不等于密度改版；下一轮组合Dialog时仍继承原表单、Portal与取消语义。优先窄差异或现成组件，只有新能力确需才迁底层库；人同时验视觉和实际目标数据，typecheck不能证明用户没被换方案。见[同一Users界面的两轮包](collaboration/reviews/2026-10-20-p24-ui-continuity.md)及[失败／固定实现](research/2026-10-13-domain-skill-contract.md#已有设计系统ui连续改版项目提议2026-10-20)。

**当前最高水平（本项）仍未知，目标不能止于编译通过。** 2026年的MT-Web2Code把目标改对与未改区域保留分验，Vision2Web另验视觉与交互；它们尚未给出本题既有React设计系统的最优路线。本仓窄差异属于可行推荐，两轮均构建通过，B2六项纯状态检查通过；10-24实际浏览器补验了筛选后批改、取消／重开、状态单改与焦点返回，Dark／Compact保留，全视觉矩阵仍未验；出处、日期和差距见[最高水平卡](research/2026-10-13-domain-skill-contract.md#当前最高水平卡已有设计系统的两轮修改)。

**✅ 给已有业务加分组，先让Agent保旧身份、已填值和原流程，只局部更新未锁尾部。** Documenso真实S1→S2及恢复反序已跑到审批、签署和本地邮件捕获。改组后读回预期新顺序，并比对完整相关状态；仅改order不会产生原研究预期的更新审计，不能把没新增审计当保存失败。通知验角色与实际行动链接，不把token出现在正文当已正确邀请。

人决定哪些阶段等齐，核旧ID/字段与最终产物；不能用全量重建或重seed冒充继承。必须移动已填/已完成步骤时撤回“小改分组”；要求并发去重、自动补偿时仍需另外验证，单人CAS或换队列不是答案。见[P25运行范围与原判据纠正](research/2026-10-12-development-feedback.md#真实主轨改变的选择2026-10-21)。

**当前最高水平未知；前沿比较仅候选，差距1。** 按审计[C13](collaboration/reviews/2026-10-21-quality-audit-sota-cards.md#c13--任务打法)的真实路径回归与选择比较，当前只补固定应用可行证据；尚未比较领先路线，也未按[C15](collaboration/reviews/2026-10-21-quality-audit-sota-cards.md#c15--agent-评估)做多trial模型效果评估。

**✅ 给在途业务加改稿／恢复时，先保原任务、逐人结果和内容版本。** 未开始先用原生编辑；暂停不等队列清空，检查点不等已成功名单。Agent须防克隆全量重发、丢旧附件或把unknown洗成未发；人决定旧稿补发与重复代价。

只有原生不能满足逐人审计／重试窗口时，才比较限时供应商幂等与持久账本，并计入版本、保留和对账成本。见[listmonk两轮继承与反例](research/2026-10-12-development-maintenance.md#p27发送中改稿与在途恢复)；当前仅源码与拟判据，未验证实际恢复效果。

**局限**：旧计划不能锁住新反馈，恢复时须核对当前代码与授权，见 [20](20-codex-long-horizon.md#4-恢复包必须包含最新任务而非最长历史)。

**依据**：[经验：2026-10] 新功能接收默认；[研究／经验] VS Code GHE 登录；[一手源码／回执] VS Code 1.140；[团队自报] Amp [10-13转录](https://ampcode.com/time-capsules/6)；[社区] Willison [10-09博客](https://simonwillison.net/2026/Oct/9/built-using-my-voice/)；[一手／研究] 人物标注；[Opus 5.5 指南／HumanLayer] 垂直切片；[社区／一手] Clink；[源码／PR] Discourse；[本仓运行：补丁与 2026-10-24 浏览器交互] 两轮 Users 界面；[研究] MT-Web2Code／Vision2Web 与 SOTA 卡；[本仓运行] Documenso S1→S2；[研究] P25；[经验] 在途改稿；[一手／研究] listmonk；核实 2026-10-25。

### 实例：给现有CLI加能力，别改坏共享消费者

**🧪 保留fd的检索／忽略语义，直接输出类型、字节数和路径；若GNU find的选择规则已够用，先用现成 `find -printf`。** 针对真实使用者的清单管道需求，本仓在固定官方源码实现输出专用 `{%y}`／`{%s}`，沿用 `{}` 路径；语法参考尚未合入的 PR，没有照搬其时间、表头和转义扩展。

Agent先追CLI→formatter→输出，再查同一formatter的exec消费者：只有输出解析新占位符，`--exec`／`--exec-batch`继续把它们当字面参数。复用已有DirEntry元数据，跟随链接时取目标、不跟随时取链接；读者需核大小是文件系统元数据，不是目录递归总量。

消费者用NUL分记录，再只拆前两个tab，保留含tab／换行的UTF-8路径；普通逐行TSV会拆坏文件名。独审还发现元数据失败应发生在超链接前缀写出之前，补丁已调整并补回归。[补丁与可复制入口](../experiments/fd-metadata/README.md)保留真实CLI／管道消费者和旧exec对照。

这是本仓局部功能补丁，不是fd已发布能力；完整测试仍有一项在原版也复现的Git祖先环境失败，未声称全套通过、Windows支持或速度提升。

**依据**：[一手／本仓实试，2026-10-23] fd [issue #2131](https://github.com/sharkdp/fd/issues/2131)、[PR #2138](https://github.com/sharkdp/fd/pull/2138)；[源码／本仓实试]；[验证范围] 完整测试有一项在原版也复现的 Git 祖先环境失败，未声称全套通过、Windows 支持或速度提升；核实 2026-10-23。

### 实例：把列表筛选变成可分享的URL

**🧪 已用TanStack Router时，把已应用的筛选与排序放在父路由，让列表、详情和返回共用同一状态。** 本仓给固定官方basic示例增加标题筛选、升降序与清空；[完整源码、依赖锁与运行入口](../experiments/tanstack-url-state/README.md)可复制，不是上游缺陷修复或客户项目交付。

Agent从实际安装的router-core包加载search-params窄Skill，再读当前middleware源码：`retainSearchParams`保详情条件，`stripSearchParams`省略默认参数；**清空要显式写默认值，不能用空对象期待覆盖retain**。本例只筛已取回的十条数据，不把展示参数机械塞进`loaderDeps`，也不为两个字段新增Zod。

读者先运行`npm ci`、`npm test`、`npm run build`，再按入口启动页面；迁入自己的项目时核哪些字段真的影响服务器取数。7项真实Router／React DOM流程覆盖详情、清空、历史与URL重建；生产构建、类型检查及[真实Chrome／HTTP补验](../experiments/tanstack-url-state/README.md#初版真实浏览器补验)通过，未扩成跨设备或部署结论。首次`toSorted`与原ES2022目标不符，改为排序过滤后的新数组，而不是为这一步升级编译目标。

**依据**：[本仓实试／范围，2026-10-23] TanStack Router basic 示例的筛选与 URL 状态；[源码／本仓实试] router-core 窄 Skill 与 middleware 源码；7 项 Router／React DOM 流程、生产构建与真实 Chrome／HTTP 补验通过，未扩成跨设备或部署结论；核实 2026-10-23。

### 实例：补齐Decimal支持，保住已有原生能力

**✅ 只解决自己的应用，先注册局部hooks；需要库默认支持时，再采用五后端补丁。** 针对 cattrs 维护者的未决要求，本仓补齐json、PyYAML、ujson、orjson及msgspec的精确字符串往返；msgspec保已有原生编码，只补解码。可直接运行的应用入口与库补丁见[本节记录](../experiments/cattrs-decimal/README.md)。

Agent沿同名适配器的真实声明追到hook身份分流，读者需核实际序列化输出和`Decimal.as_tuple()`，而非只比数值相等：尾零、负零和指数也要保住。另验所测标量及attrs/list/dict中自定义hook覆盖预配置。已经过float解析丢失的精度无法恢复，本例保证的是固定后端上的字符串往返，不是任意数字输入无损。

**依据**：[本仓实试／边界，2026-10-23] cattrs 维护者未决要求（[PR #764](https://github.com/python-attrs/cattrs/pull/764#issuecomment-4826035821)）与五后端补丁；保证固定后端上的字符串往返，不是任意数字输入无损；核实 2026-10-23。

## 4. 重构

**✅ 先锁行为再小步等价改写。** 特征测试保必要行为，每步跑检查；机械改名用 IDE，重复规则用 codemod，异质判断交 Agent。两方案都能用按[下一项确定修改](22-agent-evaluation.md#两种实现都能用用下一项确定修改决定保留谁)选。

**清 lint 先核异步契约。** 无 `await` 仍可能需异步上下文／Promise 拒绝处理：需要则留并窄豁免，否则改同步并验证（见[契约边界](research/2026-10-12-development-conditions.md#清-lint保留异步调用契约还是删除-async)）。

**实测反例**：Biome 2.6.4 safe-fix 在 cubing.js vendor 隔离配置下虽正常退出，却导致原生导入与 4×4 公共 API 报构造错；保留原单行 suppression 后恢复，其余改写未获安全证明（见 [2026-10-31 六场对照](../experiments/biome-safe-fix/README.md)）。

**局限**：GitClear 重复信号仅作抽查提示，不作配额；正确性看本项目行为对照（见 [09](09-review-and-quality.md)）。

**依据**（2026-10-25）：本节重构默认 · 清 lint 与异步契约边界 · GitClear 重复信号。

### 4.1 整项维护：覆盖范围与补丁大小分开

**✅ 用户要清完整类遗留问题时，让 Agent 交覆盖账和可审查改动，而不只交“最值得改的几项”。** 先固定范围与完成条件，复用既有调用图和运行证据；审计结果区分可改、须保留、待判与未覆盖，再按依赖拆补丁。只授权审计时先交证据，不动实现或配置。

这改变的是**是否查全**，而非一次删更多代码。OpenAI 的完整实验清理对照支持按任务定覆盖；永久开关反例说明“无当前流量”不足以批准删除。Agent 易漏动态引用、间接消费者与故障保护，须人核业务用途；无证据即留待判，范围有未覆盖项须报部分完成，不把删光候选当作成功。

**依据**（2026-10-25）：OpenAI [完整实验清理与窄修复对照](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family) · 整项维护覆盖规则。

### 4.2 遗留代码库（Brownfield）AI 改写：爆炸半径分级与表征测试前置门禁

**✅ 遗留模块绝不凭“编译绿 + happy-path 绿”整块改写；先按爆炸半径分级——`REVIEW`/`HUMAN_GATE` 须先锁 Golden-Master 表征测试（含历史怪癖）并分步改写，`AUTO` 级薄函数直接小步重构跑既有单测即可。**

[arXiv:2608.28972v1](https://arxiv.org/abs/2608.28972)（2026-08-29）在 20 年 VB6→C# .NET 10 ERP 迁移中测得平均等价率仅 **70%**：低复杂度 **92%**、1.47M tok / \$1.66，高复杂度骤降至 **47%**、9.09M tok / \$10.28。[Tian Pan](https://tianpan.co/blog/2026/04/19/ai-coding-agents-brownfield-legacy-code) 与 [Addy Osmani](https://addyo.substack.com/p/brownfield-agentic-engineering) 指出，缺文档的隐式契约易诱发全绿单测下的静默语义漂移。

| 爆炸半径分级 | 离线门禁默认阈值（Python / JS / TS 模块） | 准入与前置动作 |
|---|---|---|
| **AUTO** | 扇入 `<= 1` 且最高圈复杂度 `< 8` 且副作用 `== 0` | 直接小步改写并跑既有单测/静态检查，跳过表征仪式 |
| **REVIEW** | 扇入 `2–4` 或圈复杂度 `8–14` 或 `1–2` 类副作用 | 先补含历史怪癖的 Golden-Master 表征测试，再小步改写评审 |
| **HUMAN_GATE** | 扇入 `>= 5` 或圈复杂度 `>= 15` 或副作用 `>= 3` 类或含 `eval`/`exec`/`subprocess` 或（扇入 `>= 3` 且副作用 `>= 2` 类） | **禁止**单次重写；人工签收边界后走“等价迁移→再重构”两步法 |

- **可复跑离线门禁与启用门槛**：[Brownfield 爆炸半径与表征测试门禁](../experiments/brownfield-characterization-gate/README.md)提供 `blast-radius` 与 `characterize`，支持 Python 与 JS/TS/ESM——含 `@scope/pkg` 工作区、多跳 `index.*` 桶及 Node `v22.6+` 原生 TS 表征比对，拦截返回值、异常与入参变异。仅 `REVIEW`/`HUMAN_GATE` 模块补表征回归，`AUTO` 短函数直接改写；`tsconfig` 自定义别名**「未验证」**（见[调研](research/2026-12-12-brownfield-modernization-and-characterization-gate-audit.md)与[TS 四仓实测](research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md)）。

**依据**（2026-12-12 / 2026-12-13 实测）：[arXiv:2608.28972v1](https://arxiv.org/abs/2608.28972) · Tian Pan · Addy Osmani · [Cyber Management Alliance](https://www.cm-alliance.com/cybersecurity-blog/how-ai-is-changing-legacy-code-modernization-in-2026) · [DesignVerse](https://designverse.ai/blog/brownfield-legacy-software-modernization) · `experiments/brownfield-characterization-gate/` · 2026-12-13 双仓双臂实测。

<a id="5-迁移重构升级与退役"></a>
## 5. 大规模迁移与升级

**先核目标版本能否保住必须支持的平台、入口和行为，再选工具。** 从[迁移决策页](decisions/migrations.md)起步；本节保留可复跑案例与执行入口，机制见[维护链与源码](research/2026-10-12-development-conditions.md#重复代码迁移语法规则类型分析与第二次执行)。

- **规则零命中，先确认调用是否需要改写，再选迁移方法。** ✅ 机械变换交给官方规则，语义例外交 Agent；用项目声明的包管理器更新版本与锁文件，避免跨大版本改变 overrides 语义；保留仍兼容的生成定义。Memoh 的 Colada 0.21.2→1.4.8 升级中，官方规则零命中，149 个生成定义无需重写，四文件依赖／锁文件补丁通过类型检查、web 构建与独审；可从[固定补丁与应用命令](collaboration/local-jobs/A-MIGRATION-ADOPTION-001.md#应用方式与回滚)接手，而不是为工具命中率重写代码。

  **按这次升级的目标选消费者。** 只交迁移补丁时，交清已验证的调用、已有失败和运行未知，不把它扩成完整产品 QA。目标包含持久缓存兼容时，才用同一 profile／origin／会话跨版本、延迟真实响应，核缓存恢复、重新请求、切换与刷新。该例后端迁移、API 读写与独立 SQL 持久化已有证据，但请求未经过 Colada；页面和旧缓存恢复仍未知，全量测试的既有失败保留，生产依赖未变。因而当前可采用的是工程迁移起点，不是已验证的缓存升级方案。

- **JS→TS 保留原生严格检查，用真实值校准类型。** 有 LSP 重命名预览就核实际编辑清单，开发／发布别名仍显式检查；空编辑不要求另造改动。Actual 配置迁移中，准确的到期值联合让消费者改为单次读取后再窄化；运行断言又证实被当作元数据的 `doc` 实际包含在返回值中，因而保留字符串字段，不改运行行为迎合类型。

  **用相关回归和真实构建入口接收，不止于编译绿。** 该补丁的 36 项配置／到期检查、原生 typecheck／lint、构建后启动与健康检查通过；可借用的是“核编辑与别名→按真实值定类型→修消费者→运行构建产物”的顺序。

- **依赖升级失败，先收窄坏组合，再决定是否扩大迁移**：ABI 不兼容可临时限传递依赖；直接依赖新版已补约束，优先排除坏旧版，按支持解释器分段设下限、保必要上限。缺兼容组件仍须限版或修构建。见 [Airflow 的分段修订](research/2026-10-12-development-conditions.md#依赖解析修复排除坏组合同时保留支持面)。

- **🧪 升级迁移器，先保 schema 不变，检查第一次生成的 SQL。** 让 Agent 把工具／快照升级与业务改动分开；`up` 成功、第二次生成稳定，都不能替代第一次产物审查。Drizzle 使用者用 Claude 整理的公开复现，在正式 rc.4 与 rc.5 中均由不变 schema 生成 4 条额外 DDL，第二次才无变化。照[固定旧快照对照入口](../experiments/drizzle-no-change-upgrade/README.md)保留首次 SQL、输入与历史内容，再核候选修复；遇非预期 DDL 停在审稿，不直接应用或删成空迁移。2026-10-31 实跑官方 CLI，无数据库连接，未测实际重写／锁影响。

- **原生能力替换依赖**：核自有消费者的选项与错误契约，取消须验请求停止、业务识别和收尾／下一步。窄适配足够就无需仿造旧库整套错误；必要行为承接不了则保留成熟依赖。[GP2040-CE 的取消修复](research/2026-10-12-development-conditions.md#原生替换请求取消之后消费者能否继续)无最终版独立端到端复验，不证明少依赖更好。

**👀 跨语言、跨模块迁移，可按用户可见功能划验收单元，而不是按文件逐个翻译。** 给 Agent 一个具体起点：`先选一个需保留的用户功能，列出它跨越的模块、输入输出及现有验收入口；完成这一功能的新实现并通过该入口后，再迁下一项。` 同一规则会反复应用时，先从代表性修复整理规则与例外，审过规则再扩量，并按相似改动分组审查；机械改名仍用现成迁移器。Microsoft 的 Windows／Azure 团队报告采用这种组织方式；本仓尚未试用，未公开的内部工具不作为安装推荐。

**依据**：[一手：团队实践] Microsoft FoSSE／EngThrive [10-26 迁移实践](https://commandline.microsoft.com/agentic-software-engineering-large-scale-code-migration-language-modernization-spec-driven-development/)；核实2026-10-27。

**依赖与数据边界明确后，再选执行方式。** 脚本可用 `claude -p`；并行／`/batch` 只拆可独立验收的单元，共享接口、分析范围或持久状态相关步骤按依赖处理。worktree 不保证语义独立，检查不授权高影响操作。见[官方契约](research/2026-10-12-development-conditions.md#批量入口先选改法再选执行方式)与 [08](08-multi-agent.md)。

扩量按[迁移验收门槛](decisions/migrations.md#怎样验收什么时候停止扩量)核真实消费者、漏改和整合结果。要重放一次性迁移，先恢复到固定起点，保留首次产物再比较；第二次零 diff 不证明原行为没变。

**从交互转脚本，保住所需项目知识与后台能力。** 普通 `claude -p` 加载项目上下文；`--bare` 跳过 `CLAUDE.md`、Skill 等自动发现，自 2.1.286 起不启动后台任务且超时命令会停止。可信已审项目需约束时保留普通模式或显式提供上下文／工具；后台构建须用支持该路径的方式。外来仓库先按 [10](10-security.md#3-防护原则)限制启动配置。见[契约与版本](research/2026-10-12-development-conditions.md#交互试点转脚本bare-不是等价加速)。

- **跨语言**：核“谁分配→返回后谁用→何时释放”及 allocator 绑定对象，补内容与清理回归。[VibeTunnel](research/2026-10-12-vibetunnel-maintenance.md)。

- **混版本／降级**：可收窄默认写入、保留显式新格式；用旧版本读取新版本实际写过的状态，核恢复后后台任务是否再生成不兼容产物。[Git MIDX 默认格式回退](research/2026-10-12-vibetunnel-maintenance.md#持久状态回退git-midx-的旧读取者边界)缺原用户最终复测。

- **退役实现**：分开实现选择器与入口禁用，保留必要禁用开关／窄适配；受支持扩展仍依赖旧行为或前置修订未到就延后删除。弃用通知／保留符号不保证兼容。见 [Jetpack 仪表盘开关](research/2026-10-12-development-conditions.md#退役实现选择器保留独立禁用能力)。

- **配置回退**：关新格式写入后，用开启前、开启期间和关闭后写入的混合数据，分别验正常服务与导出／恢复命令；同版本关开关不证明旧版可读。见 n8n 的[读写拆分与命令初始化修订](research/2026-10-12-development-conditions.md#n8n配置回退与独立导出入口)。

- **有数据应用**：✅ 保既有受支持迁移器；小表能核实全部停写且落在批准窗口内，先短停写，否则桥接。Agent先只读源码／产物审稿，diff／迁移CLI不等于无副作用；人另定映射语义与运行权限。⛔ seed／reset不替迁移。旧写者或回填未排空并封住重启，不开新状态；不可逆时保状态前进修复。见[两轮继承包与撤回门](research/2026-10-12-development-maintenance.md#p22有数据应用的两轮迁移)。

- **Next应用换托管**：✅ 只改博客刷新／长文先保原Next及部署，明确迁出并选Node才自托管；Workers硬约束先评估OpenNext。Agent先核真实刷新入口，再继承内容／SEO；人定删文窗口。**交付须验生产消费者及完整构建**：固定shop的focused production两轮已过，全站构建仍失败；换webpack并补CSS适配也在依赖模块编译处失败，不作为默认恢复捷径。⛔ 不以dev或局部生产成功代替上线门；关键语义不保就退原实现并保新内容。见[固定shop继承包](research/2026-10-12-development-migrations.md#p23next应用迁出后仍值得保留吗)。
  - **只见外层失败，先查原进程。** 一次完整build的原生类型检查实际收到SIGKILL、没有类型诊断；Agent先保存退出／信号，人再判断需查资源还是代码，不能据此直接改类型或关闭检查。[补观察结果与未知原因](research/2026-10-12-development-migrations.md#完整build补观察原生检查进程收到sigkill2026-10-21)。

- **数据库默认值**：旧 schema 缓存与 ORM 省略 INSERT 字段并存时，先使相关写入者显式赋值／写列生效，否则延后或获准停写。验旧缓存落盘值，兼容窗口结束再清理；写列不决定默认值，也不保护遗漏的旧写入者。见 [GitLab 固定实现与测试](research/2026-10-12-development-conditions.md#数据库默认值写出字段不等于写对值)，未运行测试。

- **恢复旧快照／删除新系统数据**：先明确恢复点与将丢的新增／修改，隔离验证后由负责人选保留、转换或接受损失；仅明确接受损失且恢复已验才可强制回退。[Grafana 历史记录](research/2026-10-12-development-conditions.md#grafana回退的恢复时间点与保护性拒绝)有清表启动但丢失警报的反例。

- **职责迁移**：职责改变后向当前负责服务查询，避免仍在旧层扫描或重建状态。见 [Scion 复盘与反例](research/2026-10-12-development-conditions.md#迁移后的事实归属与旧调用方式)。

- **🧪 AI 编码 Agent 数据库分支与零停机迁移**：分配分支前先核隔离模型——Neon/Lakebase/Aurora 的 CoW 克隆与 Turso/Supabase 均不支持分支数据合回生产，仅 Dolt/Doltgres 支持三路合并，PlanetScale Postgres 新建为空分支且无 Deploy Requests。线上 Postgres 走 **Expand-Contract**：配 `lock_timeout`/`statement_timeout`、`CREATE INDEX CONCURRENTLY` 及 `ADD CONSTRAINT ... NOT VALID` → `VALIDATE CONSTRAINT`。放行前可跑 [`db-migration-agent-gate`](../experiments/db-migration-agent-gate/README.md)，支持 `DO $$` 展开与 `sqlite3` 演练；云计费与大表锁争用**未验证**，详见[实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)。

**依据**（原核实 2026-10-25 / 数据库分支与 Expand-Contract 核实 2026-12-12）：重复代码迁移、Airflow 依赖、GP2040-CE 取消修复、退役实现与 Grafana 恢复、`--bare` 契约（未跑客户端）、VibeTunnel 跨语言、Git MIDX 与 n8n 回退、有数据应用两轮迁移（未实测）、Next `SIGKILL` 观察、数据库默认值（未跑测试）、Scion 职责迁移、Memoh `@21b44d1` 升级、`pnpm.overrides`、[Actual 类型迁移](../experiments/actual-config-type-migration.md)（2026-10-26 本仓采用），以及[数据库分支核查](research/2026-12-12-db-branching-and-migration-gate-audit.md)。

## 6. 补测试

**✅ 先选保护已认可行为，还是查当前差异。**

- **保护行为**：用契约或独立依据定预期，测试可直接通过；已知 bug 验旧版失败、修后通过；关键断言用反例／变异检查
- **🧪 查未知回归**：对高风险差异，按改动意图与保留行为生成前后对照测试；旧版通过、新版失败后，先核行为变化是否预期，再修代码或弃候选；已覆盖就不扩生成
- 通过公共接口观察结果，测试名写行为，避免断言 mock 返回值或照抄算法；确认有长期保护价值才并入回归套件

**✅ 先核本次选中了相关消费者测试，再考虑新增选测。** 依赖、预打包配置或非模块夹具改变时，显式跑消费者测试或用已有映射；`changed`／`related` 成功退出不足为证，原生选测可靠就保留。

缓存以“代码未变”跳过原生环境检查就撤掉短路；配置、锁文件或共享设施使映射失效时，核已有扩大运行／重建路径及过滤范围后再恢复增量。见 [Vitest 与 Polylogue](research/2026-10-12-development-conditions.md#增量验证已有回归测试是否真的被选中)；选中通过不证明未表达的兼容要求。

**验收要求全图新执行时，中断后的普通绿灯不够。** 以 Lage 2.14.19 的一次性 `lage buildci` 为例：`--no-cache` 旁路本轮任务缓存读写，不删除历史条目；失败后改回普通运行，先前没跑到的任务仍可能命中历史缓存。`--reset-cache` 则跳过读取、执行后写回，也不是清空全部旧条目。没有新执行要求的普通迭代，继续用可信增量，不额外清缓存。

- **优先重跑完整的 `lage buildci --no-cache` 到结束。** 先核目标图覆盖验收范围，再核全部成功、0 skipped，且没有失败、未运行或中断项。该版本的一次性 CLI 在调度前已过滤 `shouldRun=false` 等不适用目标，不能用“不适用任务也算 skipped”放宽这条门槛；watch／未优化图另核其状态语义。任务被调用仍不等于内部全量重算，`tsc -b` 等自有增量须按真正的验收要求另验。
- **只有缓存独占、可丢弃且确认无远端回填时，才考虑清本地后普通重跑。** `lage cache --clear` 仅清 Lage 本地层；远端 provider 存在时，本地 miss 仍可能远端命中并回填，因此 `Cache Cleared` 不证明本轮新执行。不要删共享缓存或替他人关远端；无法确认来源就保留缓存，采用完整旁路。清理后同一输入下失败再重跑，可复用清理后已成功的任务；这属于整个恢复过程的覆盖，不是一轮全部新执行。

**依据**（2026-11-04 核源码与记录）：Lage [`runAction`](https://github.com/microsoft/lage/blob/dbbbe63b20790302c1c7022de3011fae7eb4257e/packages/cli/src/commands/run/runAction.ts#L107-L112) · [`optimizeTargetGraph`](https://github.com/microsoft/lage/blob/dbbbe63b20790302c1c7022de3011fae7eb4257e/packages/cli/src/optimizeTargetGraph.ts#L9-L24) · [`targetWorker`](https://github.com/microsoft/lage/blob/dbbbe63b20790302c1c7022de3011fae7eb4257e/packages/scheduler/src/workers/targetWorker.ts#L61-L112)；
缓存与计划：[`BackfillCache`](https://github.com/microsoft/lage/blob/dbbbe63b20790302c1c7022de3011fae7eb4257e/packages/cache/src/providers/BackfillCacheProvider.ts#L94-L128) · [`RemoteFallback`](https://github.com/microsoft/lage/blob/dbbbe63b20790302c1c7022de3011fae7eb4257e/packages/cache/src/providers/RemoteFallbackCacheProvider.ts#L27-L48) · [FURN](https://github.com/microsoft/fluentui-react-native/blob/41768dacc889222444c538ce6031fe668f06043f/agent-improvements-plan.md#L111-L125)。

<a id="vitest-reused-worker-env"></a>
**🧪 Vitest 升级后单文件过、整套连片失败，先核复用 worker 的入口状态，再让 Agent 改业务。** 已关 `isolate` 的 `forks` 项目，先恢复默认隔离作对照；必须复用时，在每文件 `setupFiles` 顶层恢复项目确认过的环境键。仅开 `unstubEnvs` 仍会漏掉直接写入的 `process.env`，复现与平台明细见 [7 组 CLI 脚本与社区 #11423](../experiments/vitest-worker-env/README.md)；2026-10-31 首测，2026-12-12 原生 Windows Node `v22.23.2` 补齐 `SYSTEMROOT` 后 7/7 一致。

**🧪 测试仍是瓶颈时**，先比修慢夹具和已有安全并行。Python 项目可在隔离副本试 `pytest --testmon`；目标文件明确时直接跑该文件，明细见[历史重放](../experiments/testmon-feedback.md)。外部协议与写入路径须依生产者校准，见[WP10 发育条件](research/2026-10-12-development-conditions.md#新增选测能力先比较改动类型与完整运行成本)。

**🧪 输入组合多、契约可表达且执行便宜时，补小范围属性测试；关键状态机/账本/权限/解析模块先隔绝源码凭规格提 3–5 条可执行不变量（Spec-Driven PBT）并用变异注入确认变红，低分支薄封装直接补常规单测。** 离线门禁见 [`spec-driven-pbt-gate`](../experiments/spec-driven-pbt-gate/README.md)（`--probe-spec --require-mutant-kill`），实测数据见[任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)与[三仓八模块实测](research/2026-12-17-spec-pbt-arch-drift-and-brownfield-oss-trial.md)。

**依据**（2026-10-25 / 2026-12-12 / 2026-12-13 实测）：[公共边界测试](research/2026-10-12-community-source-records.md#3-matt-pocock控制权与领域语言) · [JiTTest 比较](research/2026-10-12-development-conditions.md#生成测试先选保护未来还是查当前差异) · [development-conditions](research/2026-10-12-development-conditions.md) · [Spec-Driven PBT 核查](research/2026-12-12-spec-driven-pbt-and-invariants-audit.md) · [任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)。

### 测试全绿后，让 Agent 看见改动行，再核消费者

**🧪 项目已有覆盖率时，用 [diff-cover](https://github.com/Bachmann1234/diff_cover) 补一张本次未执行行清单；真正的验收仍用产品请求和可核对的结果。** 先从当前源码重建 XML，按固定基线 SHA 比较，把 JSON 中的缺失行交给 Agent 补测；要阻断须显式设 `--fail-under`，无测量行不算通过。目标测试本来明确、反馈足够时，不必再加这一层。

[Datasette 显式整数参数原型](collaboration/local-jobs/A-DATASETTE-TYPED-PARAMS-001.md#可直接运行的入口)给出可复制补丁与请求：Agent 实现 opt-in 绑定，人用 `typeof(:age)`、400／无写入和返回 SQL/params 的独立重放核结果。最终 90 条改动行全部执行，但重复 JSON 字段与元数据重放问题靠消费者／独审才修好；因此不要把覆盖率换成“功能已验收”。SQL 编辑后保留类型与当前值已由六项真实浏览器回归验证；完整门禁仍有欠项，生产默认保留原行为。

**依据**：[一手／本仓实试，2026-10-25] [选择与三方对照](collaboration/local-jobs/A-FRONTIER-SELECTION-001.md)、[固定补丁与 POSIX 接收](collaboration/local-jobs/A-DATASETTE-TYPED-PARAMS-001.md#dot-a-接收与-posix-补验2026-10-25-1551-utc)；真实开发接入已验，净提效未测。

### 6.0 破除 AI 单测覆盖率幻觉：何时行覆盖率足够，何时必须上断言审计与变异测试

- **何时行覆盖率足够**：无分支胶水代码、配置映射或薄封装层，行覆盖率 + 静态类型/lint 即可，不必上全仓变异测试。
- **何时必须断言审计 + 增量变异测试**：计费、折扣、权限、边界解析或状态机易落入「高行覆盖 + 低变异分」空心断言陷阱。先对 PR 新增/改写单测跑离线门禁 [`ai-test-mutation-and-tautology-gate`](../experiments/ai-test-mutation-and-tautology-gate/README.md)，再仅对改动文件增量跑 `mutmut` / `Stryker` / `PIT`（目标 `>= 80%`）。
- **不适用与边界**：① 勿对旧人类测试仓全量套 `NO_ASSERTIONS`，以免误伤合法烟雾测试；② 实现含未知 Bug 时高变异分只会保护错误实现，应先用规格不变量暴露缺陷，见 [arXiv:2607.22880v1](https://arxiv.org/html/2607.22880v1)；③ 并行 Worktree 衔接验收须过滤 `__pycache__`/`.pyc`。全仓 CI 变异耗时与开源重放明细见 [R38 调研](research/2026-12-12-ai-test-mutation-and-tautology-gate-audit.md) 与 [开源重放](research/2026-12-12-test-mutation-gate-real-oss-replay.md)。

### 6.1 兼容实现：先借现成验收题，再补功能

**已有库能满足需求就复用；确定要维护自己的解析器、协议兼容层或运行时时，先让Agent接上外部行为标准，而不是只继续生成自己的测试。** 先选一个真实消费者和目标版本，再取同版上游套件或成熟参考实现；没有可信参照时，回到本节的契约与定向回归。

```mermaid
flowchart TD
  A[真实消费者要完成什么] --> B{现成实现已够用？}
  B -->|是| C[复用现成实现]
  B -->|否，确需自有兼容层| D{有可信外部参照？}
  D -->|有| E[接同版语料或参考实现]
  D -->|没有| H[契约与定向回归]
  E --> F[分列已过、未实现、跳过]
  F --> G[补消费者缺口并重验]
  H --> G
```

**可以直接交给Agent的任务**：“让现有消费者完成这条具体任务；先接入目标版本的外部测试，报告已过、已知未实现和跳过项，再补阻碍消费者的能力；最后交回消费者结果和仍欠缺的支持范围。” 这是有外部标准时的任务起点，不是每个业务小改都要搭一套一致性平台。

- **验收题从外部来，接入方式仍要核。** Willison十月用现有MicroPython／JavaScript实验作为[pwasm续做目标](https://simonwillison.net/2026/Oct/1/pwasm/)；[PR12](https://github.com/simonw/pwasm/pull/12)接入官方WebAssembly语料和wasmtime对照，而不是只加自写断言。本仓核过[语料来源](https://github.com/simonw/pwasm/blob/3398e812b0fffe4db8dbf1eb2df2d7b60ec7dad7/tests/spec/README.md)及与固定上游的文件一致性；后续消费者与聚焦测试实跑见下，未完成全套验收。
- **把未实现当待办，不当通过。** [初始清单](https://github.com/simonw/pwasm/blob/69e3ba45a63333d3b3229827a12ed6ddea33fa78/tests/test_spec.py)用strict xfail，意外通过会要求清理旧标记；[发布树](https://github.com/simonw/pwasm/blob/3398e812b0fffe4db8dbf1eb2df2d7b60ec7dad7/tests/test_spec.py)清空清单，并用[四种执行模式](https://github.com/simonw/pwasm/blob/3398e812b0fffe4db8dbf1eb2df2d7b60ec7dad7/tests/conftest.py)检查同一语料。人核已过行为是否保持，不接受为变绿而扩大豁免。
- **接收看消费者和支持范围，不只看清单清零。** 该[runner仍跳过无效／畸形模块](https://github.com/simonw/pwasm/blob/3398e812b0fffe4db8dbf1eb2df2d7b60ec7dad7/tests/spec_runner.py#L408-L484)，所以绿灯不等于完整标准或安全沙箱；作者也明确不信任这个alpha项目。要求Agent把跳过范围带回结果，若消费者必需行为未覆盖，就保留成熟实现或缩小承诺。

**🧪 已把原例送进公开消费者入口，而非只读清单。** 固定 pwasm 0.2a0 重放两份示例各自首个多行 guest 程序：QuickJS 的 host 调用与 JSON／数组结果同 wasmtime 一致；MicroPython 完成聚合、异常和排序，但字典显示顺序与 CPython 不同（此处仅比映射内容，若调用方依赖顺序则不可放宽），且同一现代 JS 在 MQuickJS 报语法错误。详见[实际输出与可运行入口](research/2026-10-22-frontier-trials.md#pwasm把已合入的兼容工作交给真实消费者)：guest 测试 36 过、聚焦 spec 四模式 44 过，全套仍中止且跳过项保留，不推荐作安全沙箱或生产替代。

这里借用的是“外部语料→显式缺口→真实消费者”的续做方式，非推荐pwasm替换生产运行时；维护投入还包括runner与版本更新。探索覆盖作者／GitHub、官方规范／pytest及V2EX／linux.do检索，未取得同题中文独立复现；模型名称仅据作者标注，未测本仓模型收益，不改变页级差距。

**依据**：[经验：条件采用] 本节兼容实现路线；[一手／源码核对] Willison pwasm 续做、PR12 与语料来源；[一手；经验] strict xfail、发布树与四种执行模式；[一手／经验] runner 跳过范围；[本仓实试／独立复验，2026-10-23] pwasm 0.2a0 消费者重放；[研究：2026-10-23] 作者／GitHub、官方规范／pytest 与 V2EX／linux.do 检索，未取得同题中文独立复现；核实 2026-10-23。

## 7. 性能优化

**✅ 先固定原命令与必须保留的结果，再改热点；按任务复杂度选简短提示或完整模板，不一律套全套模板。** 默认用项目原生 profiler／基准和局部补丁，不先引入优化框架；已有候选就评测它，不重复实现。当前版本复现不了旧热点时先重新定位。

**有清晰单测的局部算法或冗余清理直接用 3–4 行简短提示**，给固定命令、必保行为与现有单测。仅在大型 CLI/构建链、需输出归一化或需强制补永久回归测试时，再用下方 11 行完整模板，并把临时采样写到仓外目录。完整模板在简单任务上会多花 2–3 倍成本并在工作区遗留采样文件，对照数据见[任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)：

```text
把 [仓库与固定版本] 的 [完整慢操作命令、输入及规模] 加速。
必须保持 [退出码、输出/产物、顺序、重复输入和错误行为]；
不要用少做工作、关闭输出或替换成 mock 来达标。
先在原版复现，并用项目 profiler 定位；读相近实现后一次改一项。
保留原版和候选，使用相同依赖、工作目录、插件与输入。
交回：补丁、能在原版失败的行为/机制回归、相关测试结果；
原命令不挂 profiler，交替跑两版至少三对，报告每次耗时及中位数；
另交 profiler 的热点/调用次数，解释改动机制，不把采样耗时当用户收益。
临时 stdout/stderr/退出码与采样文件写到仓外临时目录对比后清理，不留在仓库工作区。
必须归一化的时间/路径等字段先列出，只改指定字段，保留完整原件。
没有达标、语义变化或环境未覆盖的部分单列，由接收者决定是否采用。
```

**接收时先核“结果相同”的比法，再看提速。** 全局删时间、重排、去重或只比行数会抹掉真实变化；只归一化约定位置的非语义字段，并核退出码与 stderr。验收输入须覆盖重复键、顺序、缺失项与重入，不用墙钟阈值当正确性回归。profiler 仅用于归因，无 profiler 交替原命令用于收益；波动大时不宣称达标。已接入 CodSpeed 的团队可沿其工作流并辅 walltime 验证，不为单次优化新接服务（本仓未运行 CodSpeed）。

**依据**：[一手] [Python 3.12 profiler](https://docs.python.org/3.12/library/profile.html)、[CodSpeed Skill](https://github.com/CodSpeedHQ/codspeed/blob/229413f0ff5e8c4dfbac6b397ed89971d064dc9f/skills/codspeed-optimize/SKILL.md)；[一手／本仓实做] [pytest #15406](https://github.com/pytest-dev/pytest/issues/15406)（`50234b4e`）与独立读者验 [pytest #15187 候选](https://github.com/pytest-dev/pytest/pull/15230)；[任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)；核实 2026-12-14。

**已有 `.heapsnapshot` 先交持有链再修。** 比初始/操作后/撤销后三阶段，查增长对象的 `nodeId` 与 retaining path 并连回源码生命周期；清局部变量不等于释放模块缓存。可试 [Chrome DevTools MCP 离线查询](../experiments/browserless-heap.md)（仅合成机制实试，未验生产修复）。

**🧪 功能已满足时先找实际运行负担。** 从已有测量定位等待、体积或冗余路径，复用现成 profiler/测试做小改，人核维护代价；只减代码/测时却未保行为就留旧方案（[P45](research/2026-10-12-baml-and-review.md#p45功能能跑以后先改善哪种质量)）。

**未达标按新热点与预算续改；探索多实现先比轻量搜索。** 保留各轮补丁与验收，达标或到限即停（[PerfAgent 反例](research/2026-10-13-domain-skill-contract.md#性能续改观测层与候选选择)运行身份未完全对齐）；多候选先廉价筛选再独立重测并计入重试成本（[竞争实现](research/2026-10-13-domain-skill-contract.md#竞争实现先比较轻量搜索并为复评留预算)，仅数学/AIME 数据）。

**✅ 优化实现、适用入口与恢复义务分开决定。** 窄范围收益保快路径，其他沿旧实现（[Roaring](research/2026-10-13-domain-skill-contract.md#性能候选接管可保方向换内核)）；共享分派退化按实际负载撤回（[libc++](research/2026-10-13-domain-skill-contract.md#搜索赢家接管后保内核还是扩大分派)）。共享状态不能凭旧记录判完成：pnpm v11 保热装快路径但撤回旧锁文件担保，由人定恢复义务（[P66](research/2026-10-13-domain-skill-contract.md#p66共享状态优化保快路径还是撤完成证明)）。

**按 profiler 热点选优化并守语义。** 转换/复制明显先消冗余，再考虑缓存，缓存反复修生命周期时比退役与局部实现（[CPython](research/2026-10-13-domain-skill-contract.md#跨调用缓存反复修补时比较退役与局部实现)）；删复制须保 [pandas](research/2026-10-13-domain-skill-contract.md#性能质量先消除表示转换与重复复制) 掩码/别名与 [SGLang](research/2026-10-13-domain-skill-contract.md#消除复制前核对下游布局契约) 布局契约。批处理先定 NULL/默认值是否随批大小变化（[alchemy-utils](research/2026-10-12-alchemy-utils-evolution.md)、[实验说明](../experiments/alchemy-batch-semantics/README.md)，非本侧复测）。

**🧪 React 重复渲染局部比自动 memoization，不批删手工 memo**，分测开发等待与生产收益（[Sanity/Onyx](research/2026-10-13-domain-skill-contract.md#前端自动优化按交互和构建阶段采用)）。画布缩放卡顿先分未算完还是等屏外预绘，后者先呈现可见区再补周边（[Penpot](research/2026-10-13-domain-skill-contract.md#交互画布先呈现可见区域再补屏外预绘)，无独立延迟实测）。

本仓曾让 `deepseek-flash` 在 [Sphinx #10966 GCC 文档负载](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)采用此路线：重测发现旧热点已消退，改为对候选扫描建有序索引并保原匹配与原序遍历。单机五对构建均值 31.2s→28.9s（约 7%），texinfo 逐字节与 warning 集合一致，相关测试通过；仅在临时区验证，未提交上游，非正式方法 A/B。

**依据**：[本仓实试] Chrome DevTools MCP；[一手／经验] OpenAI 维护、P45、性能纪律、pnpm v11、Sphinx #10966 试验（[本任务](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)）；[一手／研究] PerfAgent、竞争搜索、Roaring、libc++、CPython、pandas、SGLang、Sanity/Onyx、Penpot、alchemy-utils；核实 2026-10-25。

### 把运行证据交给 Agent，接收时区分优化与行为改动

**✅ 交给 Agent 目标操作、源码与采样范围；收补丁时区分等价快路径与行为改动。** web-edit 实测先读已有 profile：热点在 AnyIO worker（只看主线程会漏保存），定位到换行保留而非改前端或盲加缓存。

委派可写：「针对保存操作，核 profile 是否覆盖对应线程与负载；沿热点保行为再优化。交回字节等价路径、输出/冲突语义变化、测试及交付版本；行为改动单列。」

**判断变化**：单种换行免 diff；混合换行改锚点匹配会改变重复行行尾归属。130 项旧测在新旧实现均绿，不足以裁决逐字节一致；写入哈希改绑本次写入内容也改变了冲突判断。补丁已入 0.1a1，若需保旧行尾须改稿只取快路径。详见[接收记录](research/2026-10-12-development-maintenance.md#运行证据进入性能改稿web-edit)（本仓仅复算公开记录与核源码，未重跑应用或新增模型实验）。

**依据**：[一手／本仓复算] web-edit profile、130 项测试与写入哈希；[经验] 委派写法；[研究：2026-10-24] 接收记录；核实 2026-10-24。

## 8. 代码评审

**✅ 先守项目评审规范，再按 [09](09-review-and-quality.md) 选原生定向评审；需排除实现推理时用独立上下文审 diff。** 只报阻断问题，不灌实现推理，每条含文件、行号、失败条件与证明方式；**无阻断时仍须用 1–2 句写明核对范围（改动/调用点）及是否跑测**，避免只回「无阻断问题」而不可审计。可选 `/code-review`（`--max-findings`）、`/ultrareview`、Codex Security Cloud 或 CodeRabbit。

**按 diff 风险选评审深度**：涉及文件写入、事务、外部 I/O 或异常回滚路径的改动，要求评审者用内存替身分阶段核对失败后的残留状态与输入边界；干净局部小改用通用只读评审即可，但必须写明已核对的调用点与是否跑测。[BAML 两条 PR 均获自动肯定](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划--4-自动评审和测试记录能证明多少)提醒回到具体行为核结论；追改挑刺易过度设计，评审通过不替代实测（对照数据见[任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)）。

**依据**：[一手] `/code-review`、`--max-findings`、`/ultrareview`、Codex Security Cloud、CodeRabbit；[任务剧本双仓对照](research/2026-12-13-playbooks-and-planning-paired-trials.md)；[研究] BAML 自动评审；核实 2026-12-14。

### 实例：评审改变失败后的接手指令

**不要只问「错误有没有捕获」，让独立评审核对「报错时，动作做到哪一步」。** [Postbag 1.4.0 作者自述](https://www.reddit.com/r/MCPservers/comments/1wvvooq/i_built_an_mcp_server_that_lets_claude_code_and/)称 Codex 注入 `fsync` 失败后，发现程序仍报「未记录」，但记录已可读。定向提示可写：「审发送及错误处理：分查提交前、写记录前、写入后同步失败；用隔离替身核实际副作用与返回状态，给出下一步检查点，不把报错默认判为可重试。」

**[已合入 Postbag #20](https://github.com/parasxos/postbag/pull/20)** 保留已提交事实、将提交后记录失败改报「记录无法确认」，重发前先查账本与接收会话。在 [Postbag `b21325f6`](https://github.com/parasxos/postbag/commit/b21325f6ec2517238aefc03d7ef5abcc76de92de) 根目录可复跑（POSIX / Python 3.10+ / pytest）：

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q \
  test_postbag.py::test_letter_recorded_only_after_delivery \
  test_review_core.py::test_a_send_that_fails_before_the_record_is_written_leaves_no_record \
  test_review_core.py::test_fsync_failure_after_the_record_landed_says_to_inspect_the_bag
```

Linux / Python 3.12.14 / pytest 8.4.2 实跑 3/3 通过（改回「未记录」时 `fsync` 用例断言失败，恢复后通过）；替身不发真实消息，不验证真实送达或磁盘持久性。

**依据**：[社区：本人实践] Postbag 1.4.0 作者自述；[一手／复验] [固定实现](https://github.com/parasxos/postbag/blob/b21325f6ec2517238aefc03d7ef5abcc76de92de/postbag.py#L560-L569)与[公开回归](https://github.com/parasxos/postbag/blob/b21325f6ec2517238aefc03d7ef5abcc76de92de/test_review_core.py#L187-L227)（2026-11-20；Agent 归因来自作者，不证明双模型优于单次定向评审）。

## 9. 文档、提交信息、发布说明

**✅ 按错误代价选能力，按内容核对证据。** 已核实信息的机械整理可先用低成本模型/非交互模式；涉及权限、架构、兼容或迁移时保留足够推理，核对来源、代码、命令与行为约定；依据见 [03](03-context-engineering.md) 与 [19](19-experiments.md)。

**局限**：Markdown 格式本身不说明风险低，生成的仓库概览也不应自动进入常驻指令。

**依据**：[经验] 按错误代价选能力；核实 2026-10-25。

### 已验补丁怎样交给上游

把原需求、固定的补丁 head SHA 和已验证范围交给 Agent，从[贡献决策页的项目门槛](decisions/upstream-contributions.md#按项目的门槛选路)选讨论、提案或实现，再按该页准备材料。获准发出后核远端 head、检查和维护者回复。纯本地改动沿原验收。

两个项目特例，不套给其他上游：OpenSpec 的贡献从 issue 开始，外部贡献者等维护者邀请。获邀后，bug／文档用一份 PR，功能先合 proposal 再交实现。Maka 要人类贡献者实际审阅负责，按要求披露实质 AI 使用并保留 `Generated-by`；AI 独审不能写成人审，适用的 ICLA 由本人办理。

**依据**：[OpenSpec 贡献规范](https://github.com/Fission-AI/OpenSpec/blob/main/CONTRIBUTING.md)（2026-11-21 重核）、[Maka 贡献规范](https://github.com/apache/maka/blob/main/CONTRIBUTING.md)（2026-11-21 重核）与 [ASF 协议](https://www.apache.org/licenses/contributor-agreements.html)（原核实 2026-10-25）。

## 10. 原型和一次性脚本

**按任务选读**：原型的价值与替代范围尚待判断，读[10.1](#101-原型判断任务价值与替代范围)；已有明确改进目标，直接读[10.2](#102-已有产品按问题选择改进)。下列交付与证据边界适用于两类任务。

**交付已有用户的桌面原型**：把旧安装、未保存文档／后台队列一起给 Agent，先查保存、停机和下一次升级；旧入口或恢复未证时保同身份人工包与明确延期。人核不可丢工作与权限，详见[18的桌面更新选择](18-team-adoption.md#agent-交付桌面更新先保住旧工作)。

接入真人或持久化前补身份权限、数据隔离、迁移兼容、备份恢复、错误处理和回归；交付核许可、持续成本与接手者。交付失控先核部署版本，用虚构数据走跨角色路径；试用遵守隐私和授权，越界先问。见 [KPI 反例](research/2026-10-12-codex-delivery-cases.md)及 [23 前端验证](23-browser-verification.md)。

**证据边界**：局部回执不证明全路径、留存、四步整体或维护降本；不同用户／案例不拼长期对照或补缺口。

**依据**：[研究：资料设计，原生未测] 桌面原型交付；[社区；经验] KPI 反例与前端验证；[研究] 证据边界；核实 2026-10-25。

### 10.1 原型：判断任务价值与替代范围

**✅ 先验证一条值得完成的任务，再决定补哪里、保留多少。** 以下四步按当前问题选用，不必加齐所有检查。

1. **定核心任务、推翻条件和替代范围。** 按须保留系统／输入输出比复用、窄补充与完整替代，先做独立有用的一步；接入丢必要语义、角色错配或须全流程才有用就重划范围。[Segment 与 Tract](research/2026-10-13-product-feedback-contract.md#替换哪一段工作流segment与tract的范围选择)支持比较，非“越小越好”。

   一次性任务一次可能够，重复任务再看下次；未迁移／付费或一次负反馈不能否定价值。原型可发现新需求，仍比较结果、可用性、数据边界与运行责任，不默认少代码／早停更好。见[创业试验及反例](research/2026-10-13-product-feedback-contract.md#需求成立与否试用也可以导向停止)、[Jules 替换](research/2026-10-13-product-feedback-contract.md#jules从自建常驻服务到现成运行能力)。

   **同仓新增命令，先比较复用完整命令还是底层操作。** 锁、错误、输出与参数难组合时，复用底层操作并保独立入口、必要分步及结果验证；契约合适仍用成熟 CLI，外部不调用私有 API。见 [Restic](research/2026-10-13-product-feedback-contract.md#restic复用命令还是底层操作)。

2. **用真人任务区分反馈。** 让试用者解释结果并完成任务：“尚无机会”延后，“没理解”核含义，“运行失败”复现，“没价值”查减负与必要选择。[Motif](research/2026-10-13-product-feedback-contract.md#原型复访尚无机会不等于不值得使用)仅短期自报；Agent 可提反例和试用顺序，但[模拟反馈](research/2026-10-13-product-feedback-contract.md#模拟用户可以帮助选测试不能单独否决需求)不能独自否决需求。

3. **试用已指出改进目标时，选改法并复验。** 具体取舍见[已有产品改进](#102-已有产品按问题选择改进)，结果用于下一步范围判断。

4. **由负责人决定保留、缩小、复用或停止。** 需求仍在但维护不成立可暂停；现成能力变化后重比外部处理、窄集成与重建，核平台、格式、任务量、时效与失败可见性。[Mealie](research/2026-10-13-product-feedback-contract.md#mealie撤掉实现不等于撤掉需求)的单样本不证明整批替代。

**依据**：[经验] 原型四步；[一手／社区；经验] Segment 与 Tract 范围选择、Restic 复用命令；[研究；一手／社区] 原型复访与 Jules 替换；[研究；经验] Motif 与模拟反馈；[一手／社区；经验] Mealie 撤实现不等于撤需求；核实 2026-10-25。

### 10.2 已有产品：按问题选择改进

**围绕明确收益选改法。** 功能正确仍可改善层级、引导与响应；明确受益操作，复用已有状态和版面。步骤关系可见，并列能力不作装饰编号；品牌独特性另判。

**按机制复验**：用真实规模／依赖验看懂与完成，连续交互按正常速度验全路径。见 [CodeAid](research/2026-10-13-product-feedback-contract.md#修改版再使用可见性改善仍须通过真实任务)、[CodexBar](research/2026-10-13-product-feedback-contract.md#codexbar发布后的理解反馈)、[领域质量反例](research/2026-10-13-domain-skill-contract.md#质量提升领域依据目标与过程分开判断)。具体取舍如下。

**依据**：[研究／一手／社区；经验] CodeAid、CodexBar 与领域质量反例；核实 2026-10-25。

#### 交互与状态

- **输入可见却误发／丢字**：优先查组合输入保护和提交读取的状态，再选局部修复或兼容版本。Agent 写竞争回归，人用目标输入法验确认、取消、提交及约定草稿；真实候选路径不能只用字符串注入验收。见[浏览器验证入口](23-browser-verification.md#4-一次完整验证的顺序)与[两条修复链](research/2026-10-12-development-feedback.md#输入控件修改后先分开组合输入与业务提交2026-10-20)。

- **采集噪声**：先比准入／去重，再选搜索／整理；按实际来源验短输入误丢，分定过滤范围与默认值，重复可保旧对象并前移。[Buffer](research/2026-10-13-product-feedback-contract.md#buffer自动采集的噪声先改入库还是继续加功能)仅有适配版改善回执，不是隐私防护。
- **结果／确认对象错误**：选项可见仍错就核[实际参数与默认值](research/2026-10-13-product-feedback-contract.md#openwhispr选项出现后仍须核对实际参数)。搜索分准入、排序与输入次序，选场景排序、保序或放宽查询；全词命中不必关容错。过滤与整库检索分定延迟，正常速度验“输入→确认”，选缩时、提示或提交保护，不照搬延迟或放慢测试。见[搜索取舍](research/2026-10-13-product-feedback-contract.md#搜索改进结果准入排序与输入次序)、[连续操作](research/2026-10-13-product-feedback-contract.md#keepassxc连续筛选后确认的是哪个对象)。
- **看得见却不好用**：按辨认对象、核对输出或编辑数据，选摘要、预览或原编辑入口。

  短查找与持续结果集可分入口，须交接查询、结果及未完成搜索；可编辑预览另定保存／退出／撤销，关闭不等于放弃（[Zed](research/2026-10-13-product-feedback-contract.md#zed查找与编辑共用结果不等于共用退出语义)，fork 仅自用）。

  持续对照保条件／结果可见；阶段依赖可分步，说明预览范围、更新状态与返回路径。局部预览不替代全核，查数据未必先用图表；让熟悉后的原用户重做，保字段不等于保路径。见 [Zotero](research/2026-10-13-product-feedback-contract.md#zotero结果预览与原编辑入口如何取舍)、[Metabase](research/2026-10-13-product-feedback-contract.md#metabase同屏条件与分步预览的竞争取舍)、[Home Assistant](research/2026-10-13-product-feedback-contract.md#home-assistant字段保留与原操作路径是两回事)。
- **直观编辑 Markdown**：比原文＋预览、源上渲染和富文本。保特定语法先试可关闭的源上渲染、核保存差异；须直接改格式结构且目标格式能承接再试富文本。键盘／读屏不满足则保原入口。见 [Joplin 的表示与保存取舍](research/2026-10-13-product-feedback-contract.md#joplin直观编辑先选表示与保存契约)。
- **连续输出跟不上**：追最新可合并过时进度；按序消费比队列、分批与取消，验积压、取消后新输出、短结果紧接提示符及大量输出。漏结果／难中断就撤统一策略、按任务／宿主重选，回看／跳过不替代自动阅读及必要结果。[NVDA 反馈与回滚](research/2026-10-13-product-feedback-contract.md#nvda追最新状态还是按序消费输出)的队列仍是候选。
- **连续缩放与定位**：常停固定倍率时，比软停靠、临时越界与自由缩放；实际设备验“放大定位→调整→越界后继续→返回”。按任务选默认，设置计入发现／维护负担。见 [darktable 的修订与复测](research/2026-10-13-product-feedback-contract.md#darktable连续缩放的停靠与自由越界)。
- **往返找位置**：比保位置、显式跳转与改布局；在目标浏览器／读屏组合验滚动、聚焦、快捷键和首次／重访／返回落点，追加／刷新不抢焦点。其他环境成功不替代。见 [Joplin 与 Discourse](research/2026-10-13-product-feedback-contract.md#joplin与discourse导航可达之后保留任务位置)。
- **省步后仍重复／难恢复**：自动结束验成功后下一次／失败恢复，丢重试就按结果收窄。反复补同一步则分一次性操作、持久偏好与全局默认，改入口／保存范围，验新对象、连续操作与重开，不必全回滚。见 [LocalSend](research/2026-10-13-product-feedback-contract.md#localsend省掉完成点击后为何收窄自动结束)、[GIMP](research/2026-10-13-product-feedback-contract.md#gimp一次性合并与记住工作流选择)（只验已有选项）。
- **重复提交／编辑后想反悔**：重存／重试／入队分核状态与排序，不凭调用来源猜意图。防丢失、检查点与可放弃试改分开选；核画布、草稿和发布边界，验“修改→试运行→放弃或保留”，命名版本／保存确认不替代此决定。见[Karakeep](research/2026-10-13-product-feedback-contract.md#karakeep重复对象不等于重复意图)、[n8n](research/2026-10-13-product-feedback-contract.md#n8n自动保存稳定检查点与可放弃的试改)；后者仍未恢复未保存试运行，不宜一律加设置或关自动保存。
- **协作中只撤回自己的操作**：复用本地历史、保无关远端贡献，另定同对象同属性冲突，验“本地改→远端改→撤销→重做”。同属性／组合对象仍可能覆远端值；单人整体回退可用快照，不默认加框架。见 [Excalidraw](research/2026-10-13-product-feedback-contract.md#excalidraw撤销自己的操作与恢复整份旧文档)。

**依据**：[一手／研究；原生未测] 输入可见却误发／丢字；[一手／社区；经验] 采集噪声、结果对象、预览与编辑入口、连续输出、缩放定位、往返位置、省步恢复、重复提交与协作撤回；[一手；研究] 直观编辑 Markdown；核实 2026-10-25。

#### 实现与维护取舍

- **退休旧实现**：默认采用与删旧路径分开，验交互及后台／批量；缺能力则比窄适配、兜底或缩支持。兼容开关不保证回旧实现，局部成功不足以退休，也不默认永久双实现。恢复旧绕路前核工作是否又不可达，比修复加取回入口、窄适配或缩支持并说明负担；关反馈不算成功。见 [GitHub Desktop](research/2026-10-13-product-feedback-contract.md#github-desktop保住工作与保留旧绕路)、[VS Code](research/2026-10-13-product-feedback-contract.md#vs-code默认采用与退休旧实现分开)。
- **减少组件**：核可选能力是否变硬依赖；仍支持不开功能的用户就验安装／启动／升级，再选合并、隔离或缩支持。开关未必隔离迁移。[Immich 历史变化](research/2026-10-13-product-feedback-contract.md#immich减少同步层也改变基础运行的依赖)非当前部署指南。
- **保留窄适配**：目录缺项先比配置更新／动态发现，参数／返回值／流式变化仍须改代码验证。必要任务反复手改且无人维护，就重比受维护连接、集中适配与缩支持；少容器不等于少负担。见 [Open WebUI](research/2026-10-13-product-feedback-contract.md#open-webui少一个服务之后谁维护协议适配)。

**依据**：[一手／社区；经验] 退休旧实现、减少组件与保留窄适配；核实 2026-10-25。

## 11. 一个通用的提示骨架

[交代目标、会改变实现的事实和可验收的交付](07-workflows.md#35-给完整任务让反馈决定下一步)，不用另填通用表单。缺必要权限或关键决定时，只暂停依赖它的动作。

## 当前最高水平与比较范围

> 本节比较基于 2026-10 的公开实践（GPT-6 Astra／6.1 Sol、Opus 5.5 与当时的原生 Agent）；局部采用见各节。未有覆盖整页的模型对照。

**维护覆盖与功能接收已比较，跨任务最优仍未知；差距1维持，不表示连续维护打法已获模型实测。** 近期领先参照是 OpenAI Core Experimentation 的 10-14 维护实践、Cursor 的 7-30 环境复盘与 Willison 的 10-09 生产功能。主流参照为按阶段交小补丁，采用率未知；本仓采用其中可迁移的覆盖核对和实际交付验证，不复制内部基础设施。

| 同一读者选择 | 比较与反例 | 本仓决定 |
|---|---|---|
| 整仓维护是否只交最安全的一小项？ | OpenAI把过期实验扩为完整清单核对，但简单flaky测试任务明确限范围；运行保护仍需人判 | **修正**：覆盖按请求，补丁可小；见4.1 |
| 新功能跑通一条路径就交付？ | Willison仍修生产导入；Amp按用户回归改判，VS Code不同渠道回执限制恢复范围 | **修正**：按任务范围接收；上线／恢复目标还须核目标渠道与实际结果，见3及[比较](research/2026-10-12-baml-and-review.md#修复合入后等待交付还是重新定位) |
| 自动测试通过是否足够？ | Cursor端到端执行与Willison[实际路径测试](https://simonwillison.net/guides/agentic-engineering-patterns/agentic-manual-testing/)都补运行证据 | **确认**调试／补测试的实际路径默认，不强制新增测试框架 |

这是公开实践的同题比较，不是随机流程实验。详细条件、读取回执见[任务打法代际研究](research/2026-10-12-baml-and-review.md#p52任务打法的覆盖范围与交付终点)；[C13卡](collaboration/reviews/2026-10-21-quality-audit-sota-cards.md#c13--任务打法)为输入参照。P23／P25已有真实应用状态继承和判据纠错，仍未比较Agent按两种打法连续修改同一产物；不拿局部应用运行给整页背书。

**依据**：[一手／社区；研究] OpenAI Core Experimentation [10-14维护实践](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)、Cursor [7-30环境复盘](https://cursor.com/blog/cloud-agent-environment)、Willison [10-09生产功能](https://simonwillison.net/2026/Oct/9/built-using-my-voice/)；[研究] 公开实践同题比较，非随机流程实验；核实 2026-10-25。
