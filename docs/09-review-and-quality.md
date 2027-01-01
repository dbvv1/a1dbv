# 09 · 评审与质量

> 历史核查范围见[历史核实范围](research/2026-10-10-audit.md#09-评审页历史核实范围)。

## 30 秒结论

**✅ 先按项目要求检查改动，再让 Agent 围绕原需求找会影响使用的问题；按证据接收，不按评论数接收。** 小修改已有充分覆盖时作者自查即可；需要第二视角，先用已有原生评审，不默认增加插件或多轮互评。重要新功能若还需人作架构/产品选择，另看[设计判断](#review-purpose)，不要用缺陷列表替代。

## 现在就审一份改动

**把目标、要保留的行为和实际改动一起交给评审者。** 只给一句“帮我 review”或作者的完成总结，容易漏掉需求和未进入摘要的文件。

1. **定范围。** 说明是未提交改动、某个提交，还是分支相对哪个基线；核实际 Git 差异及新增文件，固定已提交部分的版本。只审一个功能就写清边界，发现其他问题另列，不顺手扩大修补。
2. **选入口。** Codex 用 `/review` 选择对应范围；Claude Code 按下文显式选范围。已有 Agent 也可直接按下方请求审查。确需排除作者的实现推理时，另开干净上下文，只给需求、验收与可核查产物；不要把终端默认 fork 当成无历史评审。
3. **追行为。** 从真实输入沿调用方查到输出，检查新逻辑是否满足目标、旧调用方是否仍能用、测试是否保护这件事。复用对应版本的已有检查结果；缺证时只运行必要且获准的检查，运行失败与代码缺陷分开报告。声称复现 bug 的测试须因目标行为失败；保护旧行为的测试应前后均过，不能因它修前通过就报错。[怎样判定有效红灯](decisions/planning-and-tests.md#先测试正确行为已知才把它锁成断言)。
4. **逐条决定。** 有触发条件与影响的先修；契约支持现实现的保留；只有猜测的先补证据。修后回到原失败路径，并检查新增差量和仍未关闭的风险；不要为清空意见反复改代码。

**审未提交改动，先分清暂存区与工作树。** 在已有提交的 Git 仓库根目录运行：

```sh
git status --short
git diff --cached --
git diff --
git ls-files --others --exclude-standard
```

两份 diff 分别是「上次提交 → 暂存区」和「暂存区 → 工作树」；最后一条只列未跟踪路径，评审当前工作树时还须读取其正文。只审下一次提交时，以暂存内容为准，用 `git show ":path/to/file"` 读取对应文件，不把工作树里的后续修正当作已暂存。`git diff HEAD` 只看工作树相对 HEAD 的净变化，会漏掉暂存后又在工作树撤回的差异；不要为了评审自动 `git add`。忽略文件和子模块内部变化按实际交付范围另核。

依据：[Git diff 的比较对象](https://git-scm.com/docs/git-diff)、[未跟踪文件与忽略规则](https://git-scm.com/docs/git-ls-files)；命令语义核实 2026-11-11。此处补普通 Agent 的取材步骤，不改变各客户端原生评审入口的实现。

**只审下一次提交，测试也要跑在暂存的那一版。** 读对 diff，并不会改变测试从哪里加载代码。如果现有证据没有覆盖暂存版本，且项目可以从普通文件目录运行，在仓库根目录用下列方式导出受审树（Git 2.41+），再从导出目录执行项目原有检查。无需暂存别人的修改、切分支或 stash。

```sh
# scratch 使用仓库外、新建的本机私有临时目录；命令须逐步成功。
tree=$(git write-tree) &&
scratch=$(mktemp -d) &&
GIT_INDEX_FILE="$scratch/index" git read-tree "$tree" &&
GIT_INDEX_FILE="$scratch/index" git --attr-source="$tree" checkout-index --all --ignore-skip-worktree-bits --prefix="$scratch/files/" &&
printf '受审树 %s；在 %s 内运行原有检查。\n' "$tree" "$scratch/files"
```

记录树 ID 和实际运行结果；显式从受审树读取版本内的 `.gitattributes`，避免工作树未暂存的换行、编码或过滤规则改变导出结果。导出仍受本地 Git 配置、仓库外部属性、过滤器和宿主环境影响，不是安全隔离。目录没有项目的 `.git`、子模块内容或未跟踪依赖。旧 Git 不支持该参数、需要完整检出或目标环境时，按项目现有流程取得对应版本的实际运行树，或标未验；别借用写者工作树的文件来换绿灯。

本仓实测（local-measured，2027-01-01，Git 2.56.1）：用本仓[薄中转公开示例](../templates/long-task/README.md#relay-validation)模拟一次遗漏。在临时项目仅暂存入口和规格，把它导入的 `validate_task.py` 留作未跟踪文件。同一 `dispatch-check` 在工作树返回 `complete`，导出的暂存树因缺该模块退出 1；将依赖实际纳入后再导出才返回 `complete`。同日另在合成 Git 仓库交换暂存/工作树的 `*.sh text eol=lf/crlf`：旧导出按工作树属性产生 CRLF 导致本应成功的脚本直接执行退出 127；反向交换则让本应失败的 CRLF 脚本退出 0。固定 `--attr-source` 后分别恢复为 0、127，原索引树未改变。这是**交付身份与真实消费**的验证，不是模型效果对照。依据：[Git write-tree](https://git-scm.com/docs/git-write-tree)、[Git 导出 index](https://git-scm.com/docs/git-checkout-index#_examples)、[Git 2.41 新增属性来源](https://github.com/git/git/blob/v2.41.0/Documentation/RelNotes/2.41.0.txt)、[属性及换行转换](https://git-scm.com/docs/gitattributes)。

**审已提交的改动，先固定两端和交付方式。** 三点 diff 从共同祖先到右端提交，不包括未提交改动；两树 diff 则比较基线与候选的完整快照。两种证据不能互换。

| 本轮接收什么 | 取材及验收 |
|---|---|
| PR 新增了什么 | `git diff --name-status BASE...CANDIDATE`；Claude Code 可用 `/code-review BASE...CANDIDATE` |
| 候选整版替换既有交付 | `git diff BASE CANDIDATE`；在候选实际验须保留的旧行为 |
| 合并以后是否可交付 | 用实际集成提交，与目标基线比较并在集成树跑消费者；候选分支头代不了合并结果 |

把占位符换成固定 SHA。裸评审命令按默认范围选择，不能作固定边界。本仓合成 Git 分叉实测（2026-12-31）：基线独有 `--json`、候选独有 `--version`；三点只列候选改动的 cli.py，两树还列目标基线独有改动的 modes.py。真实 Python CLI 从基线、候选与合并树分别检查，两项能否使用依次为（能／不能）、（不能／能）、（能／能）。因此不从分叉候选的失败推断实际合并会退化，也不遗漏整版替换会丢掉的能力。模板见[固定交付评审](../templates/generic/fixed-delivery-review.md)。

**并行分支的集成检查，要在会自动修复输入的命令之前执行。** Dora 的 [#3512](https://github.com/dora-rs/dora/issues/3512) 发生在另一个 PR 已升工作区版本之后：新增 fixture 的旧版本 lock 条目无文本冲突，合并后才失效，普通 Cargo 检查又会自动修正它。Rust 项目接收含 manifest／锁文件的改动时，在实际集成树上先跑 `cargo metadata --locked --format-version 1`，再跑原构建与测试。失败就先处理锁文件漂移，不能把构建自动改过的文件当成已提交的版本。

本仓实测（local-measured，2027-01-01，Cargo 1.101.0）：合成无外部依赖的 Git workspace，一臂升 1.0.0→1.0.1，另一臂添加继承工作区版本的 crate。两端运行 Dora 的[实际检查脚本](https://github.com/dora-rs/dora/blob/fc66bce552e35ee7d1a4b004400d1d742fcfff4a/scripts/qa/lockfile.sh)均通过；无冲突合并后脚本退出 1、正确指出新 crate 版本漂移，锁文件 hash 不变；若先跑普通 `cargo check --workspace`，退出 0 并悄悄改写 lock，后跑脚本变成绿灯。未复跑 Dora 全仓或托管队列。其脚本的诊断会暂时写锁再恢复，宜在独立副本运行。

**队列也要核触发与接收的状态。** Dora 的 Trunk 队列在 `push: trunk-merge/**` 上用 `Check` 状态运行此检查，独立维护队列所等的状态名；GitHub 原生 merge queue 则需要 Actions 的 `merge_group` 事件。已有队列时，先核必要检查针对集成 SHA 真的产生、且在会改写受验文件的步骤前完成，不把 PR 的绿灯或未触发检查当作集成通过。依据（first-hand）：[Dora 事故与修复说明](https://github.com/dora-rs/dora/blob/fc66bce552e35ee7d1a4b004400d1d742fcfff4a/docs/qa-runbook.md#38-lockfile-failed)、[CI 顺序](https://github.com/dora-rs/dora/blob/fc66bce552e35ee7d1a4b004400d1d742fcfff4a/.github/workflows/ci.yml#L218-L228)、[队列配置](https://github.com/dora-rs/dora/blob/fc66bce552e35ee7d1a4b004400d1d742fcfff4a/.trunk/trunk.yaml)、[GitHub 官方](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue#configuring-continuous-integration-ci-workflows-for-merge-queues)，2027-01-01 核。现有项目无组合风险时不因此引入队列。

本仓实跑 `78f2ccd...26e3e45` 涉及 15 个路径，只审末次提交有 10 个，漏掉前两次的改动。这个校验只核 Git 输入范围，没有运行 Claude 评审。[官方范围语法](https://code.claude.com/docs/en/code-review-local#choose-what-to-review)，2026-11-20 核对。

**审远端 PR，也要确认报告真的对应目标。** GitHub PR 可用 `/code-review 1234`；非 GitHub 宿主不照搬纯数字入口，先从该宿主确认 PR 的基线与 head，用固定两端或它实际给出的 diff 审查。若读取失败后报告改审当前分支，即使列了问题，也不接收为该 PR 的结果。

[Windows 用户实报](https://github.com/anthropics/claude-code/issues/111425)中，2.1.329 在自托管 Azure DevOps 的 `gh pr diff` 失败后转审了无关的本地改动。2026-11-21 用官方 Linux 2.1.328／2.1.329 和合成非 GitHub 远端向回环模拟端点采集首请求：只有 .329 的内置指令指定用 GitHub 查数字目标，命令失败或被拒就改审本地 diff 并提示改了范围。未执行 `gh` 或真实评审；这是该构建与目标写法的证据，不外推到所有 PR 入口。

<a id="review-purpose"></a>

**先分本次是在找真实缺陷，还是在决定产品与架构取舍。** 对明确小修仍沿以下缺陷审查。对重要新功能、共享结构或难撤回设计，若确需理解整体方案再决定，另让 Agent 从现有 Issue/ADR/提案和真实改动说明：（1）需求意图与当前实现怎样对应，（2）新/旧边界、影响的实际消费者与以后维护代价，（3）哪些选择仍需人定，并给可核查的代码/运行证据。人可据此继续钻取关键实现、决定是否值得修改以及接收，而不是让空的 bug 列表替代设计判断。不必为此增加评审模型或每个 PR 的审批步骤（[一手实践与限制，待试](research/frontier/models-and-evals.md#review-learning-disposition)）。

给已有 Agent 的**缺陷审查**请求可以直接这样说：

```text
先只读审查这份改动，不修改项目文件：范围是 [未提交改动／提交／分支及基线]。
原目标是 [用户要完成的事]，必须保留 [旧行为或兼容约定]。
读取项目指令、真实 diff 和相关调用方，对照已有验收 [命令或用户路径]。
未提交改动说明审暂存区还是当前工作树，按所选版本读文件；未跟踪文件另读正文。
只报告影响正确性、兼容性或违背需求的问题，不报告个人风格偏好。
每条给文件位置、触发条件、具体后果和可核查证据；推测单列待证据。
最后列未覆盖文件、未运行检查及剩余风险；没有确认的问题就如实说没有。
```

**“未确认缺陷”只回答本次审查，不代表可以跳过原验收。** 大 diff 被裁掉的文件仍须补审；检查未运行、原用户路径未走通的欠项不能用空评论抵销。详见[范围补齐](#当前最高水平与默认的变化)、[本地评审入口](#本地--会话内)和[发现到接收](#从实现产物到可接收交付)。

**已验证的采用范围（local-measured）：** [Memos](../experiments/memos-reading-adoption.md) 的独审找出普通 Markdown 列表漏过滤，修后再验组件与真实匿名阅读路径；[LLM #1841](../experiments/addy-code-review/README.md) 的两条评审路线都没有确认阻断缺陷，仍保留了测试及真实 CLI 观察，不为“必须抓到 bug”制造改动。LLM 的现行路线由独立新上下文使用固定 `840b177e` 的 09 和 code-reviewer 审尚未接收的实际 PR，负责人另复核真实 CLI 26 项。本次 ✅ 对应仍有效的目标、调用方、证据及逐条接收步骤，不包括后来增加的测试判错条件或托管 `REVIEW.md` 的实际加载／执行。两例也不证明某个模型或 Skill 更强。

**依据与范围**：[实际接收](#从实现产物到可接收交付)、[Addy 评审试用](#addy-review-skill)和[原生入口说明](#本地--会话内)，日期与实测范围见各节。

## 当前最高水平与默认的变化

**需要自动评审时在 PR 阶段开展，同一 diff 跨入口去重；此前确已审过且未受新改动影响的部分，才可复用原结论。** 该做法结合 Claude Code 团队的校准机制（依赖可信作者、可回滚发布和事故跟踪）与 Cursor Bugbot 的增量复审（先查新差异以避免重复意见）。

**先补未覆盖范围，再做增量复审。** 对照本次 Git 变更全清单、实际送审文件与截断／省略提示；原评审范围内，未变但从未审过的文件仍是欠项。Cursor 本地 Bugbot 已会列出大 diff 的遗漏文件，但同一差异、同一 Diff 设置重跑仍组装同一文件包，Custom Instructions 不能补入裁掉的文件。未提交部分可改审 `uncommitted changes`；已提交的遗漏文件，交普通 Agent 显式对基线补审。别把反复跑同包当补齐覆盖，也不必为此重复已充分审过的全部范围。

| 同题选择 | 当前参照 | 本页决定 |
|---|---|---|
| 自动评审的起点与扩量 | 原生评审起步，按事故集和干净 PR 校准 | 采用校准与收敛机制；缺少回滚和风险准入时保留人审 |
| 多 Agent／交叉模型是否默认 | 厂商托管评审与同题研究 | 不默认；明确漏审缺口后先窄试 |
| 离线比较胜出后是否全量替换 | ReviewBench 接生产 A/B | 先窄试，人抽核实际修补；只多评论或改动、没有合格交付增量就保留现行入口 |

**先在一个仓库比较现行原生评审与候选层。** 把真实事故及已修补案例转为漏审检查，也放入确认无须修改的PR，观察评论是否会引出错误修补；人核发现与处理结果，Agent不得为清空意见自行扩大修改。模型、提示或工具升级后重评；事故或误改上升就恢复更严检查。详细证据与反方见本节依据。

**旧效果不冒充当前代。** CRBugBench v1 的单评审／五候选比较用GPT-5.6 Sol、Opus 5及copilot-cli 1.0.74，不是GPT-6.1或Claude 5.5的原生评审测评；支持先试更轻配置，不证明当前多Agent必然不值。§1的2025调查和跨年观察数据只选抽检方向，不估当前代缺陷率。

**线上怎样算一条有效发现？** ReviewBench 的线上 addressed rate 只表示模型判断评论促成了修改，不保证修对。比较评审层时，把已证实的缺陷、会影响放行的补证请求和整轮没审完分开：开发者贴了查询计划，不等于修了慢查询。[真实队列：换一个分母，成本结论也会变](research/frontier/coordination.md#review-evidence-owner)。

**按你的评审范围选判据。** 固定版本的ReviewBench分类器允许既有或改动外问题算TP；只检查本次新增风险时，先区分范围，不为基准得分扩大修补。跨候选用固定gold的grounded recall比较覆盖，新增发现另核；augmented recall的分母随候选改变，不单独用于排名。源码、公开入口与采用边界见本节依据。

**依据**： [Claude Code团队10-15复盘](https://claude.dev/blog/solving-code-review-at-anthropic/)、[Cursor 6-10更新](https://cursor.com/blog/bugbot-updates-june-2026)、[本地 Bugbot 10-07 省略提示修复](https://forum.cursor.com/t/review-bugbot-on-a-large-local-branch-reports-bugbot-found-no-bugs/173568)、[10-14 支持回复：同 Diff 重跑仍同范围](https://forum.cursor.com/t/local-review-bugbot-always-skips-the-same-files-on-a-large-diff/174649/6)（2026-10-26 核）、[ReviewBench的10月5日复盘](https://github.blog/ai-and-ml/reviewbench-an-open-benchmark-for-ai-code-review/)； [CRBugBench v1](https://arxiv.org/html/2610.13668v1)、[代际研究](research/2026-10-12-baml-and-review.md#p52评审代际复核)、[研究记录](research/2026-10-12-baml-and-review.md#p72审计补强离线评审怎样进入放量)； 本页默认、扩量条件与旧效果边界；核实 2026-10-24（代际复核 2026-10-22）。

## 1. 质量数据：AI 代码的真实代价

**先用这些质量信号选择抽检重点，不把相关性或厂商数据当作 AI 致因的证明。**

| 来源 | 发现 |
|---|---|
| GitClear × GitKraken《The Maintainability Gap》（2026-06；2023–2026 年中累计数据） | 报告的重复指标相对增加 **81%**，但落地页正文与报告图页的单位冲突，不能据此设重复率阈值；代码移动占变更行由 2023 年 **12.7%** 降至 2026 YTD 的 **3.8%**，只是重构代理指标的占比，非重构工作量下降。旧代码更新也按占比统计，不能推断维护绝对量减少。可提示抽检重复、复用与错误处理；公开材料不足以把变化归因于默认 AI 工作流，方法及口径边界见依据行 |
| Faros AI《The Acceleration Whiplash》（2026 Q2，2.2 万名开发者、4,000 个团队、两年遥测） | 同一组织最低与最高 AI 采用时期相比，事故数／已合并 PR 数之比约 **3.4 倍**，PR 在评审中停留时间中位数约 **5.4 倍**；代码 churn（季度内已合并代码删行／加行比）约 **9.6 倍**，不能全部译成返工，也可能含有益重构。事故比率不是单个 PR 致事故概率，评审停留不等于主动阅读工时；厂商公开详解未提供完整方法，不能外推本团队恶化幅度 |
| Stack Overflow 2025 调查，该多选题 31,476 人作答 | 66% 选择遇到“几乎正确但仍有问题”的 AI 方案，45% 选择调试 AI 代码更费时；这是受访者遇到的挫折，不是输出缺陷率、合并率或实测返工成本 |
| Anthropic 长时应用开发复盘（2026-03） | 自评偏宽松在主观设计上尤其明显；作者也发现新模型已能独立完成的任务中，额外 evaluator 会成为负担。只支持对具体缺口增加外部验证，不支持固定多轮互评；原文与撤去环节见依据行 |
| *A Few Pages of Markdown*（arXiv 2608.25241v2） | 441 个仓库用于开发分类器，另在 509 个开源处理仓库中的 agent-first 分层比较：观察期未检出 AI IDE 配置痕迹的仓库，无／有提交配置组的 +52.7%／+26.7% 是作者对认知复杂度 `log(Y+1)` 系数作 `expm1` 的换算，非原量均值直接涨幅。终点配置多在采用 Agent 同期或之后出现，不能把增幅差归因于配置；分组与方法边界见依据行 |

**实践推论**：这些相关性和厂商数据值得用来选择抽检重点，但不能单独证明 AI 导致了上述变化。评审可特别检查重复是否造成同步修改负担、异常处理是否真正吞掉必要信号、改动是否绕开已有抽象；不要为提高指标而机械增加旧代码改动、函数调用或重构配额。

**对评审的启示**：

1. 把评审重心前移到**设计**（类型、接口、调用关系），而不是等 2000 行 diff 出来再看；
2. 让 Agent 按可运行、可评审的**垂直切片**提交；按行为、接口和风险设置检查点，不以固定行数作为审批门槛；
3. 测试代码本身要像需求一样认真审。涉及尚未决定的结构取舍则走[设计判断](#review-purpose)，不把偏好或可能的改进当成已证缺陷。

**评估缺口与训练解释分开。** Dex 从快速测试型奖励的局限推测模型难学维护性、更多评审不能提高上限（作者假设）。应检查后续修改，但公开 benchmark 不代表全部训练信号，生成与评审的输入、搜索机会也不同，不能据此断言模型不可能改善。BAML 双 PR 与原文复核记录具体反例和边界；更广的采用分析见 [14](14-synthesis.md#1-规律一验证覆盖与自主权分开判断)。

**依据**（2026-10-24 核）：[GitClear 报告](https://www.gitclear.com/the_ai_code_quality_maintainability_gap)（[分母复核](research/2026-10-12-baml-and-review.md#gitclear维护信号的分母与采用边界)）· [Faros AI](https://www.faros.ai/research/ai-acceleration-whiplash) / [十项详解](https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways) · [Stack Overflow 2025](https://survey.stackoverflow.co/2025/ai) · [Anthropic 长时复盘](research/2026-10-12-long-task-evidence.md#3-历史-harness-自己已经撤去哪些环节) · *A Few Pages of Markdown*（arXiv `2608.25241v2`，[方法边界](research/2026-10-13-context-study-reassessment.md#a-few-pages分组时间与维护)）· [BAML 双 PR](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)。

## 2. 评审手段

**先按评审位置选入口，再按风险加层；默认不逐层叠加。**

<a id="按风险选择评审层不默认逐层叠加"></a>

### 按风险选择评审层

**从确定性检查和作者自查开始，按实际漏项增加独立观察；不是必须逐层走完。** 要不要多一道评审，先问它能发现前一道没发现的什么，且修正后有实际质量增益。

- Fora Soft 两道关卡分别检出同样的 9/9 植入缺陷，第二道净新增为 0；独立写测试还误拒 1/8 合法参考解。DAT 三类小题，两臂各 9/9 通过，额外 Verifier 总 token 为约 2.21 倍（含缓存，不是账单）。
- 明确相反的例子：MergeReady 的七题指定配置将自查换为只读复审，判定可交付 22/70→31/70，平均每跑 $0.44→$0.81，裁判与复审部分共享模型。

因此评审分支应按**实际缺陷身份算交集和净新增，并记录误报、修正后仍有效的产物与人力／资源**。不是评价每个关卡能不能单独抓全。上述均一手外部小样本、非本仓运行；各自边界见[原数据与流程贡献](research/frontier/models-and-evals.md#6-控制流程是否带来真正额外发现)（2026-12-28~30 核）。

| 层 | 什么时候 | 用什么 | 拦什么 |
|---|---|---|---|
| 0. 确定性检查 | 按项目规定的时机与改动范围 | 已有格式化、lint、类型检查、单元测试入口 | 机器能判定的问题；增量运行另核[相关测试是否被选中](15-task-playbooks.md#6-补测试)。已有机器结果不必重复抄报；核是否覆盖实际缺陷 |
| 1. 作者自查 | 推送前 | 先对照需求、diff 和现有测试；仍有具体风险时调用原生评审 | 实现遗漏与尚未覆盖的行为 |
| 2. 额外 Agent 评审 | 已有检查仍漏掉某类问题，且新增发现值得人的核查投入时 | 先比较单 Agent 的提示调整／原生能力，再试独立或多模型评审 | 目标风险上的新增有效发现；不重复 CI 已报问题 |
| 3. 人工评审 | 按项目准入与变更风险，合并前 | 按 [第 1 节](#1-质量数据ai-代码的真实代价)看设计、重复、错误处理及测试；先自行确认关键路径，再核对 AI 意见 | 需求取舍、设计与未被建议覆盖的风险，不只批准 AI 列出的项目 |
| 4. 抽样复盘 | 有疑似漏审、误报或改评审策略时 | 抽查已合并的 AI PR、AI 评审漏掉的线上问题 | 校准前三层：把漏网的问题写进实际入口读取的规则文件或测试 |

**存量安全漏项先写清支持模式、信任边界和不算漏洞的情形，再让 Agent 交可复核候选。** 🧪 Pion 维护者反馈，泛化报告中的 panic 不自动计为 CVE；其已合入的 DetachedConn 修补把普通应用数据留到握手完成后交付，却保留明确接受的 0-RTT。照此检查：修补是否既阻止错误路径，又保住项目承诺的正常模式，而不是删功能求通过。已有检查和人审保留，接收与发行沿项目原流程；只有重复告警、无法复核或核查负担过高就收窄，不据模型的 confirmed 自动接收。

**依据**： [Pion 原帖与评论](https://news.ycombinator.com/item?id=50124600)； [PR #1236](https://github.com/pion/dtls/pull/1236)、[固定认证修补](https://github.com/pion/dtls/commit/ab311fd375f87f2245e0960803e29a420fd39914)。核实 2026-10-27。

### 本地 / 会话内

**先手选与当前缺口匹配的本地入口，再按风险决定是否加独立评审。**

| 手段 | 说明 | 评级 |
|---|---|---|
| `/code-review`（Claude Code 内置） | 本地评审，按正常用量计费；读 `CLAUDE.md`，不读 `REVIEW.md`。默认后台运行；终端 fork 继承历史，覆盖随模型、effort 变化 | ✅ 定向使用 |
| Codex `/review` | 本地选择未提交改动、某次提交或相对基线；报告发现，不改工作树；认证可选 ChatGPT 或其他支持方式，不能统称为仅订阅入口 | ✅ 定向使用 |
| `/code-review ultra` / `claude ultrareview` | 云端多 Agent，需 claude.ai 认证，正常本地用量之外计费；先确认实际启动云端及评审基线，CI 完成条件见下文 | 🧪 高风险变更 |
| `/security-review` | 按需安全审查；与自动运行的安全插件分开选择 | 🧪 定向使用 |
| `security-guidance` 插件 | 官方市场 2.0.13 含编辑提醒、Stop diff 与 commit／push 评审；依赖、外发和费用见下文 | 🧪 有持续安全评审缺口时 |
| `/simplify` | 只看复用、简化、效率，不找 bug | 🧪 |
| 自定义评审子 Agent | 已有明确的漏审类型或复杂变更需要独立检查时使用（模板：[code-reviewer](../templates/generic/.claude/agents/code-reviewer.md)） | 🧪 按风险试用 |
| **另一家的模型交叉评审** | 比较新增有效发现、误报和审查成本；换品牌不自动获得独立证据 | 🧪 不默认每次互审 |

**🧪 规则多、语言混合时，可把规则准备与模型评审拆开。** OpenCodeReview delegation 用 CLI 整理文件与分组规则，再交现有 Agent 判断缺陷、人决定接收，不必另配 OCR 模型。本仓两个 Go 文件确实共用一份规则正文；只验证了准备步骤，未测评审质量、token 或费用收益。小改动仍先用原生本地评审。

**采用这条路线，先用 Git 全清单对账 preview，而非只看它的总数。** 固定 v1.13.3 实测中，目录否定规则使一个已跟踪 Go 文件连“排除”列表都没进入；Markdown 则是明确不支持，两者不同。范围缺项或重要文件被排除时，把原始 Git 差异显式交回既有评审，不为工具改项目 gitignore。实际正反例与可运行对账见依据行。

**安全插件先选运行层。** `security-guidance` 2.0.13 的模型评审把 diff／相关代码送往配置的 Anthropic、网关或第三方 provider，默认跟随最新 Opus。只需模式提醒可关模型层，但独立的 SessionStart SDK 引导安装仍在；不能接受自动依赖准备就先不装。保留模型评审前核数据路径、预算与完成情况：编辑提醒不证明模型层运行，空结果不证明安全。固定实现与真实失败反例见依据行。

**独立审阅先核输入。** 终端 `/code-review` 默认 fork 继承历史，适合就地复查；确需排除实现推理时，另起干净会话或非 fork 子 Agent，只传需求、验收与可核查产物，不默认叠加 reviewer。前台例外和版本范围见依据行。

**缺陷评审子 Agent 的提示要点**：给 diff 和能追到原需求或已确认验收的判据，不灌入实现过程中的推理；明确要求“**只报告影响正确性或违背需求的问题，不报告风格偏好**”。遇权限、解析或接口变化，沿具体风险查未改的消费者，必要时用能区分假设的输入核验；计划合规与用户目标成立分别判断。复用已有判据，不要求所有任务另写 spec 或增加 reviewer。固定源码与反证见依据行。

<a id="addy-review-skill"></a>

**🧪 Addy 的 `code-review-and-quality` 已在一个真实待审 PR 上试用，增量是把“测试能否检出错误”变成一次实跑反证。** [LLM #1841 的双路线接收](../experiments/addy-code-review/README.md)中，完整 Skill 与本仓既有方法都没有确认阻断缺陷；候选路线额外反转新增条件，得到 5 失败／4 通过，恢复后相关 89 例通过。负责人另用原生 CLI 完成 base/head 26 项观察。一个被检出的突变不证明更会找 bug 或更快，现有评审推荐不变。

单 Skill 安装不自动携带仓库根 `references/`（见[官方 README](https://github.com/addyosmani/agent-skills/blob/301b02b12bff98e4688e6984af6556802322bbde/README.md#quick-start)），需手动补齐安全／性能等引用文件。[维护者 #736](https://github.com/addyosmani/agent-skills/pull/736)要求先核调用者与基线、接受零发现，也明确反对无关流程扩张；完整方法、计数口径与未验项见实验。核实与实际使用：2026-11-02。

**合并前按最终差异核测试。** 撤掉用例或再次整合主干后，分开记录作者称跑过的测试、最终树保留的覆盖及运行回执对应的树；按风险补回归，不机械恢复所有删例。Immich 的故障测试撤回与 LangGraph 的复测树／最终整合树支持这一区分；源码中的测试定义不等于运行回执。

**依赖升级后，先追消费者要的值与时点，再改红测试。** 上游不再原地改历史时，记录器应读本轮副本，保留两次不同渲染产生两个公开提示词事件的要求；仅错误钩子提前时才改时点断言，仍验收尾持久结果。不要为保绿统一改预期或恢复已去掉的副作用；同一下游的两种修订见依据行。

**模型与 effort 不按客户引言直接选。** Opus 5.5 发布页的低 effort 优势来自 Deloitte 客户转述，未公开其缺陷集、样本量与误报判定。可作为候选线索，不能据此默认低 effort 足够或替代本仓配对评估。原始归属与边界见依据行。

**依据**（2026-10-24）：[Claude 评审文档](https://code.claude.com/docs/en/code-review-local#choose-what-to-review) · [Ultrareview 比较](https://code.claude.com/docs/en/ultrareview#how-ultrareview-compares-to-code-review) · [Codex CLI](https://learn.chatgpt.com/docs/codex/cli) · [OpenCodeReview](https://github.com/alibaba/open-code-review/blob/375f64cd6f67a48a135da83cfcf59c52669a09cb/pages/src/content/docs/en/integrations/delegate.md)（[preview 对账](research/2026-10-22-frontier-trials.md#ocr-delegation-trial)）· BAML 记录（[安全插件](research/2026-10-12-baml-and-review.md#安全插件从提醒到自动模型评审) / [窗口与历史](research/2026-10-12-baml-and-review.md#评审窗口与输入历史的区别) / [客户转述](research/2026-10-12-baml-and-review.md#调查模型转述与第三方服务的采用边界)）· [Immich 测试核对](research/2026-10-13-immich-handover.md#补充证据新对象通过不等于原失败对象已恢复) · [LangGraph 复测树](research/2026-10-12-long-task-evidence.md#完成状态正确已完成动作仍可能被重新执行)。

### PR / CI

**先区分自管 CI、托管评审和第三方集成，再按仓库资格与风险选择。**

| 工具 | 说明 | 评级 |
|---|---|---|
| Claude Code GitHub Action | 自有 workflow 内运行 Claude；触发、权限、提示由工作流决定，可用 API key 或订阅 OAuth。不是托管 Code Review 的等价入口 | 🧪 需自管 CI |
| Claude Code Code Review（托管） | Team／Enterprise，10-15 已正式可用，需组织启用；单独计费，按仓库选择 Quick／Standard／Deep，不能由本地订阅推断资格 | 🧪 关键 PR，先校准再扩量 |
| Cursor Bugbot / Security Agents | Bugbot 按用量计费，旧 seat 方案仍有过渡；先核账户实际方案与预算，不用 5 月平均单次成本作当前报价。Security Reviewer 查 PR，Vulnerability Scanner 查存量代码；部署监控 Rollouts 不能替代评审 | 👀 已用 Cursor 且有对应缺口时 |
| Codex `@codex review` / `@codex security review` | 先连接仓库并配置评审；规则写入根／适用子目录的 `AGENTS.md`。安全评审是额外的定向评审，不能把普通评审无发现当安全验收 | 🧪 |
| **Codex Security Cloud**（研究预览，2026-09 DevDay） | 扫描已连接的 GitHub 仓库或监控新提交，给出发现、**验证证据**和补丁，再生成草稿 PR | 👀 |
| CodeRabbit、Greptile、Qodo | Claude Code 官方市场收录的**第三方集成**，不等于 Anthropic 自研或已证明更有效；先核服务资格、数据外发与是否自动增加评审轮次。固定来源与差异见依据行 | 👀 有具体缺口再接 |

**依据**：[Claude Code GitHub Action](https://code.claude.com/docs/en/github-actions)、[Code Review 正式可用](https://claude.com/resources/articles/code-review-is-now-generally-available)（10-15，10-21 核实）、[Codex `@codex review`](https://learn.chatgpt.com/docs/third-party/github)、[Cursor Bugbot 计费](https://cursor.com/docs/bugbot#pricing)、[Security Agents](https://cursor.com/docs/security-agents)、[Rollouts](https://cursor.com/docs/rollouts)；[一手：2026-10-14 UTC 文档；研究：选择边界] Cursor 方案与选择；Codex Security Cloud 研究预览（2026-09 DevDay）；[第三方集成范围](research/2026-10-12-baml-and-review.md#配置诊断插件评估与第三方集成的范围)；核实 2026-10-24。

### 重复的窄评审：何时接 Codex Action

**👀 每个 PR 重复相同窄评审时，再评估 Codex Action。** 基线是手动 Codex 评审、确定性 CI 与人工判断；隔离 runner、最小权限和预算具备后，才试统一触发与报告，不默认批准／合并。固定 Action SHA 及 CLI 依赖；该版本 Windows 仅接受 unsafe，应改用合适的隔离 runner。空报告或失败报告不算通过；须按安全文档隔离不可信 PR 与凭据，误报或费用失控时退回手动触发。

**依据**： [Codex Action](https://github.com/openai/codex-action)、[固定 Action SHA](https://github.com/openai/codex-action/blob/bdf19a4a223ec2549a3e2274a0cf61556bc07675/action.yml)、[安全文档](https://github.com/openai/codex-action/blob/main/docs/security.md)； 成本与范围选择； 触发与预算条件；核实 2026-10-24。

### 云端入口和 CI：先辨认完成了什么

**`/code-review ultra` 不可用时可能退回本地评审；需要云端能力时，核对实际运行位置。** 脚本用 `claude ultrareview` 等待结果，不能用会提前退出的 `claude -p '/code-review ultra'` 代替。前者退出码 `0` 只表示完成，**有发现也返回 0**；`--json` 返回原始 `bugs.json`，不是托管 check 的严重度统计。

**先确认云端会审哪份代码。** 审 GitHub.com 上已发布的 PR，选 PR 模式并核对远端 head；Anthropic 云端克隆 PR，不上传本机工作树。要审本机已跟踪文件里的未提交改动，才在获准上传的前提下用分支模式，从目标仓库启动并核对 base 与待审改动。未跟踪文件不在包里；必须审这些文件、或材料不能上传时，走本地评审。确认框中的 diff 范围不等于上传范围，完整包可能含其他分支历史；不要靠 `.gitignore` 隐藏已经跟踪的内容。

🧪 Pro／Max／Ultra 每账号一次性 3 次免费；云会话一启动即计一次，中止或失败不返还。之后通常每次 5–25 美元 usage credits，另计而非订阅内用量。CI 超时先查原云任务，重试会新开并再次计费；子命令由用户直接执行时视为接受计费／条款。缺 merge base 可能扩大到整仓，接 CI 前明确范围和预算。

**依据**：[分支与 PR 模式](https://code.claude.com/docs/en/ultrareview#review-a-pull-request)、[工作树上传规则](https://code.claude.com/docs/en/claude-code-on-the-web#send-local-repositories-without-github)、[计费](https://code.claude.com/docs/en/ultrareview#pricing-and-free-runs)，2026-11-22 核。[非交互接口](https://code.claude.com/docs/en/ultrareview#run-ultrareview-non-interactively)与[本地／云端比较](https://code.claude.com/docs/en/ultrareview#how-ultrareview-compares-to-code-review)，原核实 2026-10-24。

### 托管多 Agent 评审的实际数据：Claude Code Review

**先按预览期内部数据判断托管评审能补什么，不把数字当当前报价或你的仓库效果。** 以下是 Anthropic 2026-03 推出 Code Review 时公布的内部数据，10-15 公告已报告速度变化；这是预览期口径，不是 10 月 GA 版本的性能或报价，当前计费回官方文档。

| 指标 | 数值 |
|---|---|
| 收到实质性评审意见的 PR 比例 | 从 **16%** 提高到 **54%** |
| 被工程师标为“错误”的发现 | **不到 1%** |
| 超过 1000 行的 PR | 84% 有发现，平均 7.5 个问题 |
| 少于 50 行的 PR | 31% 有发现，平均 0.5 个问题 |
| 耗时和成本 | 平均约 20 分钟；每次 15–25 美元，按 token 计费 |

**两个真实例子**：

- Anthropic 内部一个看似常规的单行改动，被标为严重问题：它会让某个生产服务的认证失效；
- TrueNAS 在重构 ZFS 加密时，评审发现**相邻代码里一个早已存在的**类型不匹配，它会在每次同步时悄悄清空加密密钥缓存。

**机制**（官方文档）：

- 多个 Agent 各查一类问题，再由一个**验证步骤**对照实际代码行为过滤误报，然后去重、按严重度排序；
- 严重度分三级：🔴 合并前应修的 bug、🟡 小问题、🟣 这次 PR 之前就存在的 bug；
- check run 为 neutral，失败／超时也如此；不能靠它的结论直接阻止合并。官方提供末尾 `bughunter-severity` JSON，`normal` 是 Important 数量。

**确需门槛时**：核报告来自预期应用、对应当前 PR head SHA、评审成功完成，再验字段类型并按团队严重度阈值处理。待完成、失败、额度跳过、缺失／解析失败／过期均转人工或不通过，不能填零。门槛须另设 required check；`normal > 0` 是待处理发现，非独立证实的 bug。不能辨认成功报告就保留提示型评审。官方输出与失败语义见本节依据行。

**独立的组织案例，不能当作本产品效果**：Intercom 原文报告其自建审批系统在两个主代码库中自动批准超过 19% 的 PR；停机时间下降 35% 是整体研发转型期间的组织结果。系统限制大而复杂的变更，发布者仍须监控并能回滚；不能据此默认开自动批准或把下降归因于托管 Claude Code Review。

**怎么看这些数字**：

- 它们是“验证后再报告”的内部使用信号；“被标为错误不到 1%”缺少完整独立判定的分母，不能直接当成整体误报率、精确率或召回率；
- 但都是厂商自己的数据。“实质性意见比例”衡量的是覆盖面，不等于逃逸缺陷减少了多少；
- 15–25 美元是平均范围而非报价上限；逐 push 会累加。先用本地正常用量评审，符合托管资格且启用服务时，才对关键 PR 手动 `@claude review`。当前裸命令只触发一次，`always` 才订阅后续推送；fork PR 不会因 `always` 自动跟随后续推送。

**依据**： Anthropic 2026-03 Code Review 内部数据； [10-15 GA 公告](https://claude.com/resources/articles/code-review-is-now-generally-available)、[官方计费文档](https://code.claude.com/docs/en/code-review)、[check run 输出与失败语义](https://code.claude.com/docs/en/code-review#check-run-output)； 合并门槛； [Intercom 原文](https://www.intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe)； `@claude review` 与 `always`；核实 2026-10-24。

### 用 REVIEW.md 调教评审

**托管 Code Review 会读两类文件；不要把此契约推广到本地、Action 或 ultrareview。**

- `CLAUDE.md`：新引入的违规按 🟡 报告。如果改动让 CLAUDE.md 的某条描述过时了，也会提示更新文档；
- 根目录 `REVIEW.md`：给查找、验证及报告阶段使用。官方称这比长 `CLAUDE.md` 更可靠；这是厂商对输入机制的说明，**不是已测的遵循率或强制执行保证**。

以下是官方给出的写法示例，按仓库取舍，不是统一政策：

- **严重度与证据**：例如约定行为破坏、泄露或阻碍回滚才算 Important；行为断言引用 `file:line`，不从命名推断
- **检查范围**：按需约定跳过哪些生成代码、lockfile、vendor 或 CI 已管的问题；补仓库特有的 API 测试、日志隐私、租户隔离要求
- **报告与收敛**：限制 Nit 数量，先报事实／风格统计；复审只报 Important，无阻塞直接说明

**没有可接受的评审材料时，直接报告评审未完成。** 例如 Memos 的精确 head 托管 CI 是 `action_required`，不可凭 CI 配置当作本轮检查结果。已确认的机械问题不必重复审；若所需 diff 或消费者证据未获得，列缺项，不能用零 Important 或全是 Nit 宣称无阻塞。已有可信本地结果可复用，不强制等整套 CI。 缩短 PR 等待时仍应保证所需行为检查存在且已执行；若草稿跳过 check，GitHub 可将其算作成功，ready 后核同版本实际结果而非只看旧绿灯。[真实 CI 改造与漏验反例](research/frontier/maintenance.md#fast-gate-slow-regression)。

保持简短，避免稀释关键规则；起点见 [REVIEW.md 模板](../templates/generic/REVIEW.md)。

**跳过机械噪音，不按文件类型排除交付行为。** 本仓模板保留锁文件解析／格式、运行行为和实际分发接口的变化；生成或 vendor 差异只有在源头审查与相关消费者检查已覆盖时才略过。例如 [uv 锁文件](../experiments/uv-lock-revision/README.md)的包身份未变，格式降级却让无 manifest 安装失败；[sqlite-chronicle 的生成 SQL](research/2026-10-12-development-feedback.md#s634)修好 BLOB 后，仍漏记含 NUL 文本的真实变化。审查这些变化时，应核实际安装或读取结果，而不只检查生成器源码。

依据：uv 为 2026-11-05 历史实测；生成 SQL 于 2026-11-11 用 `python3 experiments/sqlite-chronicle-replace-check.py` 离线复跑，32 个场景匹配预期，包括版本游标漏报反例。只验四份固定 SQL，不代表整个包通过或已测得模型漏审率下降。

> 注意：后台 `--fix` 修改不在会话 checkpoint 内，须用 git 回退；前台运行的修改可随 `/rewind` 撤销。是否读规则与是否执行规则须分开核验。

**依据**： 托管 Code Review 的规则读取契约；核实 2026-10-24。

### 从实现产物到可接收交付

**先用原验收、项目检查和实际消费者接收；跨契约或漏审风险明确时，加一次原生独立评审。** 小修改已有充分覆盖时作者自查即可；专门工具或多视角只用于补具体缺口，重复评论和误修增加时退回原组合。

1. **核对目标。** 固定产物版本、必须保留的行为和实际入口，按原任务验收，不以 Agent 总结重定义完成。
2. **按发现行动。** 应修：有违反需求的输入与影响；保留：契约或测试支持当前实现；待证据：先补缺失信息，不急着改代码。
3. **修后接回消费者。** 重验受影响差量及同一使用路径，复用未变结果。原验收成立且重要问题已解决才交付；属于验收的未验项继续保留为欠项。

**编辑回执的增删数也要和实际差异对账。** [Crush 三工具真实消费](../experiments/crush-diff-receipt/README.md)中，基线删除 SQL `--` 注释、YAML `---` 都报 0 删行，添加 `++i` 漏报 1 增行；既有候选修正了计数。两版实际 Node／SQL／YAML 消费、错误后续改和正常关闭后的 SQLite 历史都成功，修复的是摘要，不是写入或恢复。因而不能按“0 删行”略过原差异，也不把每次工具计数相加当会话净 diff。限定 Linux 原工具链，未验 TUI、原生回退或模型路径；托管功能工作流仍为 `action_required`，现有默认不变。依据与固定版本见上述实验；核实 2026-11-02。

**已回复或已合并的发现，也要按原触发条件闭环。** 对仍有实际影响的发现，核对应补丁与同条件结果；保留则写明契约依据，不因 PR 合并而自动消项。Sno Station #92 已合并，但两条并发日志意见对应的当前原函数仍会丢掉已成功追加的行：本仓用独立进程实跑，最终检查前／操作后追加均保留，检查后到截断／替换之间的两例失败。它说明应回到剩余窗口补验证，而不是继续统计“评审抓到多少问题”。见[原发现、固定源码与可复跑组件证据](../experiments/sno-review-closure/README.md)（2026-10-31 UTC；未跑整插件、未实现修复）。

可直接借用的两种判断：

- **Memos**：独审发现普通 Markdown 列表漏过过滤，修实现；二改用真实组件回归定位焦点丢失，按稳定 block 标识恢复。随后实际匿名列表／详情接收了两条渲染路径、父项上下文、开关键盘操作与刷新／前进后退偏好；分享 PNG 保留完整原文，网络与 SQLite 核对未见 memo 内容写入。代码独审修正实现，实际页面确认匿名阅读路径；owner 登录／编辑、任务勾选写入及写后焦点仍未验。
- **Sphinx**：当前 profile 推翻旧热点，保留已有效的缓存，改候选索引；用实际 CLI 输出与 warnings 不变接收性能差量。单机历史负载约快 7%，不是模型评审收益。实现与运行记录见依据行。

- **静态测试关联**：[code-review-graph 两文件实测](../experiments/crg-test-association/README.md)中，`tests_for` 为空，但图中存在 `Test → helper → Widget` 调用路径；测试源码的文本断言也没有显式保护本次标题级别改动。这是 2026-10-31 的静态关联证据，未运行 React 测试，不是运行覆盖率或新增默认工具。

交给接收者的请求：

```text
按原任务验收，核固定版本、必须保留的行为和实际消费者。
把发现分为应修／保留／待证据，并给输入、影响或契约依据。
只修获准范围，复验受影响差量与消费者路径，复用未变结果。
交付实际结果和未完成项；重复意见合并，不为清空评论制造修改。
```

<a id="patch-causality-replay"></a>
**🧪 修补反复失效、仍不清楚是否修到真实路径时，再加一次同输入回放。** 小修已有原回归充分覆盖就不加整套；需要补因果证据时，可把下面这段交给独立执行者：

```text
固定基线和最终补丁，在各自隔离工作树用同一真实入口、输入和外部检查重放，勿改复现迎合结果。
缺陷断言应在基线失败、最终补丁通过；正常控制两边都通过。
只在本次新建的隔离工作树完整撤回补丁，核全树等于基线，缺陷应再次出现。
核实际加载代码／构建产物的路径与哈希，保留命令、结果和未验范围；环境失败不能算缺陷复现。
```

这借用 ToB 的窄机制，不要求安装其整套流程。[本仓 CI 投影实际回放](../experiments/ci-result-projection/README.md#本仓实际使用)得到缺陷断言 **1→0→1**、控制全过；它证明一个真实输入的修补，不证明全部回归安全或多 Agent 的净收益。

**依据**： [ToB prove-patch](https://github.com/trailofbits/skills/blob/196a9073ab10d35bacf111f945e02c00b2c6883a/plugins/patching-bugs/skills/prove-patch/SKILL.md)、[replay-regression](https://github.com/trailofbits/skills/blob/196a9073ab10d35bacf111f945e02c00b2c6883a/plugins/regression-hunt/skills/replay-regression/SKILL.md)； [GPAC #3953](https://github.com/gpac/gpac/pull/3953) 合入流程时明确独立工作树与匹配库； 上述单输入回放，未执行整套插件。核实 2026-10-27。

实现见 [07](07-workflows.md#2-标准节奏探索--计划--实现--提交-)，并行整合见 [08](08-multi-agent.md#6-操作手册从一个大任务到并行执行)，跨轮接续见 [20](20-codex-long-horizon.md#3-完成条件来自验收原文不能由总结重新定义)。下列告警保护、反馈收齐与循环收敛展开具体入口。

**依据**： [Memos 组件实施与独审](../experiments/memos-reading-adoption.md)（jsdom）及[后续真实匿名页面接收](collaboration/local-jobs/A-MEMOS-BUILT-SMOKE-001.md#已完成范围)（浏览器、实际 PNG、网络与 SQLite；运行 2026-10-25 UTC，非作者范围复核未重演），[Sphinx](collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)（真实 CLI，非完整下游链）； 原生评审、反馈收齐与保留判断的既有来源； 本路线组合，非评审净收益对照。原核对 2026-10-25；Memos 后续证据回流 2026-10-26。

### 文档有出处，还要核结论的强度

**🧪 已有引用仍出现事实越界时，本次建议在现有一轮审查中，只核会改变采用决定且尚未核清的主张。** 先从固定原文独立写出它能支持的结论，再与草稿对照谓词强度（如“允许”还是“推荐为默认”）、时间、对象和条件。交回“原主张 → 原文位置／短句 → 支持或不支持及理由”；支持不够就收窄、删除或列为待证据。决定性主张未过，不能由其余正确内容的平均分补足。已有检查已核清、原文与主张均未变时直接复用，不逐句展开全篇，也不另开模型裁判轮次。可把对应一句放进现有 [REVIEW.md](../templates/generic/REVIEW.md) 的 Evidence bar。

借用的是**逐条支持判定和理由**，不是另装评估器：Ragas 的固定实现先拆断言，再判断能否由上下文推出；内部有理由，最终却只返回总分，用户也报告过取不到理由。这里直接核草稿原句，保留其时间与条件，避免拆句时先弱化了待核主张。

本仓一份 AI 文档已有固定引用且通过独审，仍把“旧规则允许开源项目作为任务来源”判成“第三方应用曾为主线”，接收抽查才收窄；出处和独审状态都不能替代这一步支持关系核对。这个旧失败用于校准检查对象，不证明新提示已经降低漏检。

**依据**（2026-10-26）：[逐主张支持原句](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations) · Ragas（[util.py](https://github.com/vibrantlabsai/ragas/blob/298b68274234c060deacab3cf5fb52aa3a20e885/src/ragas/metrics/collections/faithfulness/util.py#L27-L86) / [metric.py](https://github.com/vibrantlabsai/ragas/blob/298b68274234c060deacab3cf5fb52aa3a20e885/src/ragas/metrics/collections/faithfulness/metric.py#L116-L159) / [#2566](https://github.com/vibrantlabsai/ragas/issues/2566)）· [原报告](https://github.com/dbvv1/a1dbv/blob/09aa64c1d107e1cabd73ce87061ac20fa41afeaa/experiments/public-guidance-reader.md)与[收窄提交](https://github.com/dbvv1/a1dbv/commit/c4c2decce6913b239dbe501463abfba5b36c816e)。

### 限定语挡住做法时，先写读者动作

**🧪 需要补限定时，先指出哪个读者场景会取错数或做错事，再写“在这个场景下做什么”。** 保留改变动作的版本与条件，合并重复解释；首段给选择，迁移动作紧贴对应步骤。把这一条放进现有 [REVIEW.md](../templates/generic/REVIEW.md)，修订时沿用原行为、事实和来源。

本仓已把这套写法用在一份真实在制的 SDK 取数稿：合并重复的 CLI 检查说明，把恢复后的取数动作提前。小节正文的非空白 Markdown 字符 **1042→937（约少 10.1%）**，叙述段 **4→3**，表格仍为 1 张、4 行；13 项事实与条件保留。独立读者只读新首段，就能答出独立调用加总、正常保存恢复后取最新累计及先核实际 CLI 版本；[旧／新样本与口径](../experiments/writing-action-first/README.md)可直接对照。

**何时不适用：** 已清楚的段落保持原样；删字会丢失生效条件时保留原条件。

**依据**： [比较样本](../experiments/writing-action-first/README.md)； Codex 的具体影响场景与可行动修正、OpenClaw 的用户结果与迁移动作先行，固定版本及实际使用入口见[写法来源](../experiments/writing-action-first/README.md#写法来源)。核读与试用 2026-10-26。

### 把“不修这条告警”变成可执行的保护

**✅ 确认告警误把项目契约当缺陷后，必要时补一条保护原行为的回归，而不只是关闭意见。** 适用于后续 Agent 容易重复提出同一“修补”的兼容行为；旧版本也这样做只是参照，不能单独证明它正确或安全。

rsync 的已接收提交 a55ab05c 明确保留名称过滤语义，而非把过滤规则改成物理路径隔离。其 Codex-reported 用例要求经模块内目录别名写入的文件存在；机械阻止该写入反而使测试失败。配套契约用例另核名称与子树规则。测试头仍沿用告警式描述，输入也叫 `SHOULD-NOT-LAND`，所以接收者必须读可执行断言与提交意图，不能只让 Agent 摘要标题。

交给修订 Agent 的最短任务：

```text
核这条发现是否违反当前需求、文档契约和信任边界，再决定修补或保留。
若决定保留，指出依据；重复误修风险值得保护时，补最小兼容性测试。
测试应在“合理保留”时通过、在本次不应采用的修改下失败；不要仅复制告警预期。
交回处置理由、实际断言及运行结果；无法确认的取舍留待决定。
```

本例仅将维护者已确认的保留语义沉淀为回归保护，不扩写为忽略同类安全告警。

**API 修改先补缺失的确定性反馈，不默认再加评审模型。** ✅ 已有成本可接受、覆盖所需版本与真实请求／响应的集成测试，就先复用。维护公开 OpenAPI 时，比较已发布契约与本次生成契约，检查会破坏旧客户端的变化；schema差异工具只比较声明，仍须验实现与声明相符。🧪 可识别的消费者与提供方独立演进、双方愿维护验证和测试状态时，再评估 Pact：用真实消费者代码生成交互契约，由 provider 验证；只有消费者 mock 通过不够。陌生公共 API、对方不参与或状态不可控时，不为“有契约测试”强接 Pact。契约匹配不覆盖数据库副作用与全部已部署版本，仍须保留相应集成／端到端检查。 官方范围、成熟项目两种采用与反例见依据行。

**把真实兼容性诊断交给Agent，不让它自动删校验求绿。** [oasdiff可复制实试](../experiments/oasdiff-contract-review.md)比较InvenTree已发布契约558→559，直接定位到`POST /api/stock/add/`的`notes`新设512长度限制。维护者是在补齐早已有的数据库约束并提升API版本：声明兼容性告警成立，不等于修复错误。让Agent交回受影响请求、变更意图和兼容处理选项，再决定恢复旧约定或保留获准的输入收紧；不是靠改基线、降级全部规则或删除合理验证保绿。

**新增评审须补已有缺口，评论数不算收益。** CRBugBench 同模型比较中，调整单评审提示可用更低代价取得接近五候选集成的历史缺陷检出率，收益随模型变化。人工受控实验中，AI 意见集中人的注意力，未检出审查时间收益；故高风险人审保留自己的范围。采纳评论或改了代码不等于修对 bug；比较与人的负担见依据行。

**循环迟迟不收敛时，区分当前改动的新增风险、既存缺陷和重复发现。** Claude Code 团队 2026-10-15 复盘记录过评审循环失控，随后限制轮次、在前几轮之后只重审改动并抑制重复发现；支持本页的收窄默认，不把其具体轮数或 0／1／2 人审批表移作通用标准。人审要求仍由本项目风险与授权决定；撤回率或事故上升时恢复检查，不能只以少等审批证明收益。

**依据**（2026-10-24）：[rsync 提交 a55ab05c](https://github.com/RsyncProject/rsync/commit/a55ab05c1922f5cba915f203ec51e0ae15a57d3a)（[用例](https://github.com/RsyncProject/rsync/blob/a55ab05c1922f5cba915f203ec51e0ae15a57d3a/testsuite/symlink-exclude-leaf_test.py#L43-L49)）· [API 兼容性证据](research/2026-10-12-development-conditions.md#api修改声明差异消费者契约与真实集成) · [oasdiff 实试](../experiments/oasdiff-contract-review.md) · [CRBugBench 负担对照](research/2026-10-12-baml-and-review.md#额外评审的增量与人的负担) · [Claude Code 团队复盘](https://claude.dev/blog/solving-code-review-at-anthropic/)。

<a id="knip-live-test-entry"></a>
### 清理 unused 前，先保住真实测试入口

**🧪 已用 Knip 时，让 Agent 先核可达图和框架入口，再交删除候选。** 真实用户的 Vitest 根配置运行子工作区 `check.ts`，它导入 `value.ts`；Knip 6.43.0／6.44.0 却把两份活文件都报为 unused。给所属 workspace 精确补 `entry: ["src/check.ts"]` 后，误报消失、原测试仍 1／1 通过，另加的真正未引用文件也仍被检出；具体配置和复跑见[可用入口](../experiments/knip-workspace-entry/README.md)。

不要按“测试文件”判安全删除，也不要用 `ignore` 或全源码入口压绿。本仓暂时移走两份被误报文件中的任一份，消费者均失败，原件已恢复；这是合成误删对照，不是已发生的 Agent 事故。只看静态报告或测试退出成功不够，还要核原测试仍实际运行。已有识别准确时保留原配置，不为本例新增全仓清理门禁。

**依据**：[使用者 #2247](https://github.com/webpro-nl/knip/issues/2247)、[本仓两正式版／非作者复跑](../experiments/knip-workspace-entry/README.md#实际对照不仅看报告是否归零)、[官方 workspace 入口](https://knip.dev/features/monorepos-and-workspaces)。已有 PR 尚被要求修正其他否定模式回归，本次不重复补丁；核实 2026-10-31。

<a id="griffe-api-feedback"></a>
### 🧪 Python 库改公开接口：先取 Griffe 兼容差量

**维护已发布 Python 库时，可用 Griffe 给 Agent 补接口差量，先作为非阻断评审输入。** 起点是 `uvx --from griffe==2.4.0 griffe check path/to/package --against KNOWN_BASE --no-inspection`，替换包路径和已知 Git 基线，让 Agent 按报告核受影响调用，再决定恢复兼容或说明有意破坏；本次只核了这条通用 CLI 的帮助。Microsoft Agent Framework 的实际流程从可信 base 读取检查器与生命周期标记，静态比较合入后的源码，避免同一 PR 新加“实验性”标记隐藏旧稳定 API 的破坏。它把 `breaking change` 标签当意图声明，不当批准；synthetic merge ref 缺失或过期会跳过，检查绿灯不等于做过比较，应读摘要。

本次按其 Griffe 2.4.0 固定依赖复跑官方检查器测试，7 项通过，包括旧基线过滤与 class／instance 属性区分；未在 a1 真实开发中采用。检查器曾因基线别名解析报错，不能把工具故障当成补丁破坏。内部脚本、只改运行行为或已有检查已覆盖所需兼容性时，不加这层；保留原行为测试。

**依据**： [Griffe 检查入口](https://mkdocstrings.github.io/griffe/guide/users/checking/)； [Microsoft #8271](https://github.com/microsoft/agent-framework/pull/8271)、[#8419](https://github.com/microsoft/agent-framework/pull/8419)、[#9614](https://github.com/microsoft/agent-framework/pull/9614)；[本次组件实跑] 固定 `3b725b3b` 的[7 项测试](https://github.com/microsoft/agent-framework/blob/3b725b3b0ffe09ff00d57b31cc179d20d12a1e49/.github/tests/test_python_api_compatibility.py)，未测模型收益；核实 2026-10-27。

<a id="pr-feedback-disposition"></a>

### 把PR反馈交给修订Agent：先收齐三个入口

**✅ 先读 review 正文、行内意见和普通评论，再按发现合并去重，以当前代码决定下一步。** 只遍历未解决线程会漏掉写在 review 正文的发现；只读普通评论又会漏正式 review。已有入口收齐就复用；已有完整采集与处置记录时，只补新增、未决及受改动影响的旧意见，不重复灌入全历史。

dClimate的全球TESSERA管线交付中，自动reviewer已发现并发失败可能误删另一写入者的成果，但发现写在review正文，数轮只读行内线程的处理仍漏掉它。补读后，固定修订e9074c5补上冲突时不删除、普通失败仍清理的互补测试。

已有获准GitHub CLI入口时，可在自己的结果目录采集三类输入；以下为Bash与jq示例，不创建评论、批准或合并：

```sh
(
  set -euo pipefail
  REPO=dClimate/tessera-embeddings
  PR=82
  gh api --paginate "repos/$REPO/pulls/$PR/reviews?per_page=100" | jq -s 'add // []' > reviews.json
  gh api --paginate "repos/$REPO/pulls/$PR/comments?per_page=100" | jq -s 'add // []' > inline-comments.json
  gh api --paginate "repos/$REPO/issues/$PR/comments?per_page=100" | jq -s 'add // []' > conversation-comments.json
)
```

这三份分别包含review正文、行内评论与回复、PR对话评论；`--paginate`不能省略。任一步失败就不把已有部分文件当完整输入；本仓实际用已有只读连接器逐页取得三类集合，CLI 命令按官方分页契约整理。

交给修订 Agent：“按当前 head 核对三类反馈，合并重复发现，保留原链接、评审涉及的版本与已有处置。对未核或情况已变的发现，判断应修／不修／待证据；已回复但未验的，直接核当前实现和相关行为，不再重复修改；准入或维护承诺问题按项目规则处理。先说明依据，再修改获准范围；相似告警也要追实际调用路径。”本例同轮拒绝了已有自动凭据刷新的 staging 告警，却修了走另一条读取路径的 ROI 遗漏；采纳与拒绝均有公开理由。

复核者核的是遗漏是否补齐、当前产物是否真的解决问题；不默认再跑一轮生成同类评论。区分未查到、已读但未决定、已回复、补丁与实际验收、维护者接收；获取失败不能当作零意见。线程的 resolved/outdated 只是对话和 diff 定位状态，既不能用已解决代替行为证据，也不能按仍未解决就重改。噪声过多时沿 Crossplane 的实际收窄去掉重复状态，而非漏掉整个入口；材料不授予新操作权限。

**Goose #11322 有一个可以核到最终版本的例子。** Codex 的正式 [review](https://github.com/aaif-goose/goose/pull/11322#pullrequestreview-4961630138) 标明评审 `408915a9be`；[行内意见](https://github.com/aaif-goose/goose/pull/11322#discussion_r3804555002) 才指出窗口实际绑定的后端与新全局目录设置可能不一致。作者[回复并给出修订](https://github.com/aaif-goose/goose/pull/11322#discussion_r3804638837)，[实际提交 `3f3ce8c45`](https://github.com/aaif-goose/goose/commit/3f3ce8c4523121490cdbcddf7eef5bfe0c777ca1) 修改窗口绑定与目录选择并新增测试；最终合入版 `70bd9d79` [实现](https://github.com/aaif-goose/goose/blob/70bd9d79bc09236c8525df82096262d60ecc1796/ui/desktop/src/utils/workingDir.ts) 仍按实际绑定选择目录，[测试](https://github.com/aaif-goose/goose/blob/70bd9d79bc09236c8525df82096262d60ecc1796/ui/desktop/src/utils/__tests__/workingDir.test.ts) 仍覆盖本地窗口和不匹配后端。用只读 API 实查，最终 head `57c5803a` 的该线程仍未 resolved 且未 outdated，PR 已合并；不能由 flags 推断应再修，也不把源码中的测试当实际跑通。另有维护者[普通评论](https://github.com/aaif-goose/goose/pull/11322#issuecomment-5346816362) 在早期因缺 Ready issue 关闭 PR，属准入而非这项代码失败（[上游选路](decisions/upstream-contributions.md)）。一手公开评审、固定 diff、测试源码与线程状态核于2026-12-29；未运行 Goose、未操作 PR。

dClimate 补丁已合入，公开补丁带Claude协作署名，但没有公开完整生成会话；这里验证了意见所在入口与处置链，不证明Agent独立完成项目或当前模型净收益。

**跨仓修复后，按实际依赖版本复核，不只看本 PR 的 head。** 上游修复而目录 PR 未变时，增量评审可能跳过；全量完成也不证明实际分发版本已核实。分开记录机器人发现、作者确认、固定补丁与行为复测；缺产物或验证时保留人审，不以重复调用代核验。ComfyUI 目录 PR 的实际链条有确认与补丁，未随补丁新增所要求的回归测试，目录 PR 仍未合并；不提高评级。

Anthropic 内部实践也强调：评审 Agent 职责要窄，**必须证明自己的发现成立**，对自动批准的结果按风险抽样给人复核（见 [10 第 3.4 节](10-security.md#34-参考架构anthropic-如何保护80-代码由-claude-写的开发流程)）。

**依据**： 三类反馈采集与处置，2026-10-24； [dClimate 全球 TESSERA 管线交付](https://github.com/dClimate/tessera-embeddings/pull/82#issuecomment-5274494072)、[固定修订 e9074c5](https://github.com/dClimate/tessera-embeddings/commit/e9074c5f62d61edcd568dbf6541afcc04a8abd55)、 [Crossplane 的实际收窄](research/2026-10-12-baml-and-review.md#crossplane有用意见与收窄评审可以同时成立)； [GitHub API 分页契约](https://cli.github.com/manual/gh_api) 与只读连接器；[证据范围] 本例公开范围； [ComfyUI 目录 PR 的实际链条](research/2026-10-12-baml-and-review.md#跨仓修复本-pr-未变不等于评审对象未变)；核实 2026-10-24。

## 3. 给自己的 AI 配置做评估

改 CLAUDE.md、Skills、规划或模型后，先回答“**在哪些任务上，以什么代价，哪项结果改善了**”。✅ 建议做配对评估；不把一张排行榜当成因果证据。

### 3.1 独立结果与方法边界

**先分清每项证据能支持什么、不能支持什么，再决定是否采用。** 以下读过正文及原始工件，核对日期为 2026-10-10 UTC；没有重跑其模型实验。

| 证据 | 能支持什么 | 不能支持什么 |
|---|---|---|
| AGENTS.md 研究 v3，300 个 Lite + 138 个 CTXbench 任务，4 个模型配置 | 未检出相对无文件的显著成功率改善；生成文件增加约 20–23% 推理费用；应核查具体指令的作用 | 不能从旧版标题推成“所有文件必然降低正确率”；单次/条件、Python 仓库不代表所有项目 |
| SkillsBench v4，87 个任务、18 个模型—harness 配置 | 人工整理包的平均验证器得分 33.9→50.5；Codex GPT-5.5 配置 +19.7 个百分点 | 主分数含部分得分；严格 solved 另报 31.3→47.7%。优先选健康替补运行，不等于首次尝试可靠性；模块数量分组不是长度随机实验 |
| 规划研究 v3，21,120 条 SWE-agent 轨迹，4 个模型、8 种计划 | 短的定位→复现→修复→验证流程有受控支持；额外阶段也可能伤害结果；原始轨迹见依据行 | 不等于原生 Codex 的规划模式或所有任务都该写长计划；遵循计划与成功相关不单独证明因果 |
| 多 Agent 扩展研究 v3，260 配置/6 基准 | 协作收益随任务变化；先比较单体与候选，不只凭 45% 或 87% 决定新任务的单体／多体架构；完整候选组评估与静态复算于 10-15 补核，见依据行 | 新协议与论文 87% 的评价单位不同；编码每基准 20 任务，阈值依赖收益端点，迭代数也不等于 token／金额预算 |
| 重复运行研究，584 次单一 ML 任务运行 | 少量运行的排名不稳；违规高分需先过滤；原始结果、程序和分析见依据行 | 多次重复同一任务不能代替多样任务，也不能证明某 harness 一般更强 |

🧪 **工件可用性也算证据**：SWE-Skills-Bench 的论文仅用 Haiku 4.5，报告小幅收益；其声明仓库在核对日经网页与 GitHub API 均返回 404，且正文的注入位置描述不一致。不能标为本仓库已复现。持续记忆的选样、检索和工件边界见 [03](03-context-engineering.md)。

**测试通过不等于能合并。** METR 请 4 名维护者审 296 个 AI 补丁，并以 47 个人工历史补丁校准；归一化后的维护者接受率平均比自动评分低约 24 个百分点。人工旧补丁也只有 68% 被接受，不能省略这个基线。OpenAI 的失败子集审计还发现测试缺陷与污染；其中 59.4% 指被审计的困难子集，不是整个 Verified。

**依据**（2026-10-24 复核）：[AGENTS.md 研究 v3](https://arxiv.org/html/2602.11988v3) · [SkillsBench v4](https://arxiv.org/html/2602.12670v4) · [多 Agent 扩展 v3](https://arxiv.org/html/2512.08296v3)（[静态复算](research/2026-10-12-experiment-records.md#架构阈值与完整候选组不能按45或87硬路由)）· [规划研究 v3](https://arxiv.org/html/2604.12147v3) · [重复实验研究](https://arxiv.org/html/2609.33812v1) · [SWE-Skills-Bench](https://arxiv.org/html/2603.15401v1) · [METR 维护者评审](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/) · [OpenAI 失败审计](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)。

### 3.2 最小可靠设计

**复用统一的[评估设计](22-agent-evaluation.md#1-要回答的是一个决策)。** 对评审的真实目标，任务集中同时放无需修改与仅部分修复的题：前者检验不必要的修改，后者检验提前停止。不只以少发评论或更小补丁判改进。初期小样本只能发现机制，不能靠固定样本数宣称等效。29 个检查点不是 29 个独立任务；按任务配对比较，不把一题的多个断言当作多份证据。独立验证还应区分判据、读取和执行环境，见下节。

[19 的 E5](19-experiments.md#8-e5公开结果表的离线复核)给出真实 CSV 的取舍敏感性核对；[工作流消融夹具](../experiments/workflow-ablation/)只验证评估器机制，不提供模型效果数据。E1–E3 已补交精简轨迹与汇总（支持算术复核，模型运行未独立重现，边界见 [19](19-experiments.md)）。

**按评估对象选工具**：测 Claude Code 插件／Skill 行为可评估 `claude plugin eval` 的有／无插件对照；它不加载项目 `CLAUDE.md` 等配置，不能直接替代整个工作流的配对评估。运行及模型裁判均耗额度／API 费用，先核预算与报告发布选项；语法、调用次数和评分不等于可交付。范围核对见依据行。

**依据**：评审选样及独立验证；[双向失败的选样依据](research/2026-10-12-baml-and-review.md#无需修改与部分修复要一起评估)；[官方评估指南](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)、[`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals)、[范围核对](research/2026-10-12-baml-and-review.md#配置诊断插件评估与第三方集成的范围)；E5 与工作流消融夹具（见正文）；核实 2026-10-24。

### 将配置评估变成可复查的记录

**把配置评估做成可复查记录：区分任务成功率与断言通过率，保留失败和重试成本，使用留出集并校准模型裁判。** 进一步落地见 [22 评估 Agent](22-agent-evaluation.md)。

### 可执行案例：独立验证要独立到什么程度

**验证独立到什么程度，要按预期、解析实现、计算方式与执行环境分别说明。** Catalog Compare 复核的例子：原项目使用另一个 CSV 解析器核对导出，但这并未独立核对全部业务数值；补充原 CSV → Python Decimal → 实际输出的比较后，41 个匹配行通过，同时发现旧浏览器记录未覆盖当前 HTML hash（离线执行）。

✅ 采用多种验证视角时，说明独立的是预期、解析实现、计算方式还是执行环境。多开一个 reviewer 不自动获得这些独立性；反过来，一份可重跑的确定性检查可能比另一段赞同意见更有用。不要把检查数当作质量分数。

**依据**： [Catalog Compare 复核](research/2026-10-10-catalog-compare.md)； 独立性分类；核实 2026-10-24。

### 3.3 改动风险自动分级与「改测试凑绿灯／抑制告警」静态抓手

**按这些信号选择审查重点，不把“未命中模式”变成合并许可。** 在 diff 里出现测试删改、断言范围缩小、异常被吞、告警抑制、公共接口变动时，核是否仍满足真实业务和兼容契约。允许合法测试迁移、合理抑制和多个正确实现。实际覆盖授权、持久数据或业务关键路径的变化，即使文件名没有这些词，也须按相应后果判断。

**本仓实测（2026-12-30，合成反例）：** 取[旧版风险分流脚本](https://github.com/dbvv1/a1dbv/blob/da399abce825ac134df7bc5375d43b5ba39f9f85/docs/09-review-and-quality.md#L457-L516)，在临时仓重命名一份已存在测试、给另一个普通文件加常见的多行 `except Exception:`／`pass`。Git 的 rename 状态为 R100；旧脚本却返回 `STANDARD_RECEIPT_REVIEW`，四个风险列表为空。正则不识别真实控制流，文件名模式也不能确定风险。撤下它作为通用评审准入脚本。项目确有稳定误报/漏报时，从真实例子提炼窄检查，按[已知缺陷、合法实现、留出对照](22-agent-evaluation.md#离线同题-ab-评测与已知坏版known-bad-mutation校准参考脚本)验证净贡献，不为“亚秒级扫描”本身增加一道关卡。

## 4. 实践清单

- [ ] 按风险选择 AI 评审；保留独立测试和必要的人工评审，不把“每次都用”当成已证实收益
- [ ] 接收前按原验收和实际消费者判断完成；应修／保留／待证据分开，修后只复验受影响差量
- [ ] 评审重点：重复代码、被吞掉的错误、旧代码是否该改却没改、测试是否真的在测
- [ ] 关键路径可试交叉模型评审，并抽查误报、漏报与人工处理成本
- [ ] 维护一个私有评估集，换模型或大改配置时重跑
- [ ] 配置有冲突或上下文负担时，先检查实际加载内容；Claude Code 可用时用 `/doctor prompt-audit` 找过时／冲突指令，用 `/skill-doctor` 查看调用与上下文成本。它们不能证明效果，少用也不是删除依据；不为这项检查默认安装额外 linter。命令版本与连接限制见依据行

**依据**： `/doctor prompt-audit`、`/skill-doctor` 的命令版本与连接范围 [范围核对](research/2026-10-12-baml-and-review.md#配置诊断插件评估与第三方集成的范围)；核实 2026-10-24。

## 来源

以下为正文引用的原始来源与延伸阅读；各节依据行已给出对应核实日期与采用边界。

- [Faros AI：The Acceleration Whiplash](https://www.faros.ai/research/ai-acceleration-whiplash)（厂商报告页）；[十项详解](https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways)，口径与缺口见[核查附注](research/2026-10-12-baml-and-review.md#faros公开指标的口径补核)
- [HumanLayer：Why Software Factories Fail](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)
- [GitClear：The Maintainability Gap（2026）](https://www.gitclear.com/the_ai_code_quality_maintainability_gap)（一手：公开摘要与报告图页；完整 PDF 未取得）
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [Agent Skills：Evaluating skills](https://github.com/agentskills/agentskills/blob/main/docs/skill-creation/evaluating-skills.mdx)
- [Code Review for Claude Code](https://claude.com/blog/code-review)（2026-03，内部数据）、[How Anthropic secures its AI-native SDLC](https://claude.com/blog/how-anthropic-secures-its-ai-native-software-development-lifecycle)（组织实践）；[Intercom 审批原文](https://www.intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe)
- [Claude Code：Code review](https://code.claude.com/docs/en/code-review)、[Ultrareview](https://code.claude.com/docs/en/ultrareview)、[Plugin evals](https://code.claude.com/docs/en/plugin-evals)
- [Cursor Bugbot 当前计费](https://cursor.com/docs/bugbot#pricing)、[Security Agents](https://cursor.com/docs/security-agents)、[Rollouts](https://cursor.com/docs/rollouts)
