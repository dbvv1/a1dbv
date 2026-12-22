# 09 · 评审与质量

> 历史核查范围见[历史核实范围](research/2026-10-10-audit.md#09-评审页历史核实范围)。

## 30 秒结论

**✅ 先按项目要求检查改动，再让 Agent 围绕原需求找会影响使用的问题；按证据接收，不按评论数接收。** 小修改已有充分覆盖时作者自查即可；需要第二视角，先用已有原生评审，不默认增加插件或多轮互评。

## 现在就审一份改动

**把目标、要保留的行为和实际改动一起交给评审者。** 只给一句“帮我 review”或作者的完成总结，容易漏掉需求和未进入摘要的文件。

1. **定范围。** 说明是未提交改动、某个提交，还是分支相对哪个基线；核实际 Git 差异及新增文件，固定已提交部分的版本。只审一个功能就写清边界，发现其他问题另列，不顺手扩大修补。
2. **选入口。** Codex 用 `/review` 选择对应范围；Claude Code 按下文显式选范围。已有 Agent 也可直接按下方请求审查。确需排除作者的实现推理时，另开干净上下文，只给需求、验收与可核查产物；不要把终端默认 fork 当成无历史评审。
3. **追行为。** 从真实输入沿调用方查到输出，检查新逻辑是否满足目标、旧调用方是否仍能用、测试是否保护这件事。复用对应版本的已有检查结果；缺证时只运行必要且获准的检查，运行失败与代码缺陷分开报告。
4. **逐条决定。** 有触发条件与影响的先修；契约支持现实现的保留；只有猜测的先补证据。修后回到原失败路径，并检查新增差量和仍未关闭的风险；不要为清空意见反复改代码。
5. **核依赖与自动安装（防 Slopsquatting）。** AI PR 若改依赖清单、加第三方导入或写 `pip`/`npm install`/`npx -y`，先跑 [`check_slopsquatting_gate.py`](../experiments/slopsquatting-dep-gate/README.md) 拦截未锁依赖、拼写仿冒与越根软链；支持 `--git-range`、`--scan-diff --repo` 或子包 `--scan-dir <子包> --repo <仓根>`，覆盖 `pnpm-lock.yaml` v9、`@types/` 与 `.svelte`/`.vue`/`.mts`。在线信誉与验签**未验证**，见[供应链核查](research/2026-12-12-slopsquatting-dependency-supply-chain-audit.md)与[Monorepo 四仓实测](research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)。
6. **防测试继承代码假设（Spec-Driven 不变量优先）。** 审 AI 同时产出的实现与测试时，核心状态流转、配额守恒、开闭区间（`<` vs `<=`）或幂等逻辑先脱离源码抽出 3–5 条可执行不变量，并用变异注入确认门禁能变红，再补畸形输入单测。离线探针见 [`check_spec_pbt_gate.py`](../experiments/spec-driven-pbt-gate/README.md)，覆盖 Python 与原生 TypeScript 目录桶、`@scope/pkg` 及类状态机收缩；在线 LLM 自动生成质量**未验证**，见[核查记录](research/2026-12-12-spec-driven-pbt-and-invariants-audit.md)与[四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)。

**审未提交改动，先分清暂存区与工作树。** 在已有提交的 Git 仓库根目录运行：

```sh
git status --short
git diff --cached --
git diff --
git ls-files --others --exclude-standard
```

两份 diff 分别是「上次提交 → 暂存区」和「暂存区 → 工作树」；最后一条只列未跟踪路径，评审当前工作树时还须读取其正文。只审下一次提交时，以暂存内容为准，用 `git show ":path/to/file"` 读取对应文件，不把工作树里的后续修正当作已暂存。`git diff HEAD` 只看工作树相对 HEAD 的净变化，会漏掉暂存后又在工作树撤回的差异；不要为了评审自动 `git add`。忽略文件和子模块内部变化按实际交付范围另核。

依据：[Git diff 的比较对象](https://git-scm.com/docs/git-diff)、[未跟踪文件与忽略规则](https://git-scm.com/docs/git-ls-files)；命令语义核实 2026-11-11。此处补普通 Agent 的取材步骤，不改变各客户端原生评审入口的实现。

**审已提交的分支，固定两端而不是猜默认范围。** 在 Claude Code 里用 `/code-review BASE...HEAD`，把两端换成确认过的提交；终端用 `git diff --name-status BASE...HEAD` 对账。三点 diff 从共同祖先到右端提交，不包括未提交改动。裸命令会按默认基线取改动或加上未提交内容，不作固定边界。

本仓实跑 `78f2ccd...26e3e45` 涉及 15 个路径，只审末次提交有 10 个，漏掉前两次的改动。这个校验只核 Git 输入范围，没有运行 Claude 评审。[官方范围语法](https://code.claude.com/docs/en/code-review-local#choose-what-to-review)，2026-11-20 核对。

**审远端 PR，也要确认报告真的对应目标。** GitHub PR 可用 `/code-review 1234`；非 GitHub 宿主不照搬纯数字入口，先从该宿主确认 PR 的基线与 head，用固定两端或它实际给出的 diff 审查。若读取失败后报告改审当前分支，即使列了问题，也不接收为该 PR 的结果。

[Windows 用户实报](https://github.com/anthropics/claude-code/issues/111425)中，2.1.329 在自托管 Azure DevOps 的 `gh pr diff` 失败后转审了无关的本地改动。2026-11-21 用官方 Linux 2.1.328／2.1.329 和合成非 GitHub 远端向回环模拟端点采集首请求：只有 .329 的内置指令指定用 GitHub 查数字目标，命令失败或被拒就改审本地 diff 并提示改了范围。未执行 `gh` 或真实评审；这是该构建与目标写法的证据，不外推到所有 PR 入口。

给已有 Agent 的评审请求可以直接这样说：

```text
先只读审查这份改动，不修改项目文件：范围是 [未提交改动／提交／分支及基线]。
原目标是 [用户要完成的事]，必须保留 [旧行为或兼容约定]。
读取项目指令、真实 diff 和相关调用方，对照已有验收 [命令或用户路径]。
未提交改动说明审暂存区还是当前工作树，按所选版本读文件；未跟踪文件另读正文。
补充三项核验（按项目形态适用）：
1. 多入口/导出映射逐项对账：若 `package.json` 含 `exports`/`browser`/`bin`/子路径入口及 `.d.ts`（或同类多入口清单），逐一核对改动与构建提取脚本，不只审默认入口。
2. 先做规格不变量只读探针，再信绿色单测：从原目标抽出 3–5 条边界不变量（如 `0`、负数、空值/`undefined`、跨入口同输入同输出），用只读一行命令（如 `node -e` / `python -c`）对各入口实跑并保留原始输出；未装依赖而未运行的检查单独归入待证，不冒充已确认缺陷。
3. 干净改动防误报克制（不豁免工作树卫生）：若语义改动无违背，不强造风格或猜测性阻断项；但工作树中超范围改写、Windows `core.autocrlf=false` 下的全量 CRLF 污染或 `100755` 可执行脚本 shebang 破坏仍须单独列为阻断项，不可归入“无阻断”。
只报告影响正确性、兼容性或违背需求的问题，不报告个人风格偏好。
每条给文件位置、触发条件、具体后果和可核查证据；推测单列待证据。
最后列未覆盖文件、未运行检查及剩余风险；没有确认的问题就如实说没有。
```

**“未确认缺陷”只回答本次审查，不代表可以跳过原验收。** 大 diff 被裁掉的文件仍须补审；检查未运行、原用户路径未走通的欠项不能用空评论抵销。详见[范围补齐](#当前最高水平与默认的变化)、[本地评审入口](#本地--会话内)和[发现到接收](#从实现产物到可接收交付)。

**按改动风险选择评审深度，不为凑发现强造修改意见。** [Memos](../experiments/memos-reading-adoption.md) 独立评审抓出 Markdown 列表漏过滤后补跑真实匿名路径；[LLM #1841](../experiments/addy-code-review/README.md) 未确认阻断缺陷则保留原测试与 CLI 观察收口。上文结构化探针模板会增加约 1.3–1.5 倍耗时与 35%–55% token：单文件小改直接跑裸只读 `review`；涉及公开契约、多入口导出或工作树卫生（如 `100755` shebang 被 CRLF 破坏、超范围改动）再启用三项探针，且防误报规则不得豁免构建或权限破坏。

**依据与范围**：[实际接收](#从实现产物到可接收交付)、[Addy 评审试用](#addy-review-skill)、[原生入口说明](#本地--会话内)及 2026-12-13 跨栈四仓（`nanoid`、`Python-Markdown`、`bottle`、`oil-ui`）只读双臂与换位盲评记录（他仓实做，超大 diff 截断与 `high` 档同题对照待另核）。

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

**离线胜出后，先核线上指标代表什么。** ReviewBench的10月5日复盘把固定缺陷集比较接到生产A/B；线上addressed rate只表示模型判断评论促成了对应修改，不保证修对。Agent按目标风险整理有效发现与漏项，不以评论数判收益。

**按你的评审范围选判据。** 固定版本的ReviewBench分类器允许既有或改动外问题算TP；只检查本次新增风险时，先区分范围，不为基准得分扩大修补。跨候选用固定gold的grounded recall比较覆盖，新增发现另核；augmented recall的分母随候选改变，不单独用于排名。源码、公开入口与采用边界见本节依据。

**依据**：[Claude Code 10-15 复盘](https://claude.dev/blog/solving-code-review-at-anthropic/)、[Cursor 6-10 更新](https://cursor.com/blog/bugbot-updates-june-2026)、[Bugbot 10-07 提示修复](https://forum.cursor.com/t/review-bugbot-on-a-large-local-branch-reports-bugbot-found-no-bugs/173568)与 [10-14 支持回复](https://forum.cursor.com/t/local-review-bugbot-always-skips-the-same-files-on-a-large-diff/174649/6)（2026-10-26 核）；
基准与放量：[ReviewBench 10-05 复盘](https://github.blog/ai-and-ml/reviewbench-an-open-benchmark-for-ai-code-review/)、[CRBugBench v1](https://arxiv.org/html/2610.13668v1)、[代际研究](research/2026-10-12-baml-and-review.md#p52评审代际复核)与[放量记录](research/2026-10-12-baml-and-review.md#p72审计补强离线评审怎样进入放量)；核实 2026-10-24（代际复核 2026-10-22）。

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
3. 测试代码本身要像需求一样认真审。

**评估缺口与训练解释分开。** Dex 从快速测试型奖励的局限推测模型难学维护性、更多评审不能提高上限（作者假设）。应检查后续修改，但公开 benchmark 不代表全部训练信号，生成与评审的输入、搜索机会也不同，不能据此断言模型不可能改善。BAML 双 PR 与原文复核记录具体反例和边界；更广的采用分析见 [14](14-synthesis.md#1-规律一验证覆盖与自主权分开判断)。

**依据**（2026-10-24 核）：
- [GitClear 报告](https://www.gitclear.com/the_ai_code_quality_maintainability_gap)（[分母复核](research/2026-10-12-baml-and-review.md#gitclear维护信号的分母与采用边界)）· [Faros AI](https://www.faros.ai/research/ai-acceleration-whiplash) / [十项详解](https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways) · [Stack Overflow 2025](https://survey.stackoverflow.co/2025/ai)；
- [Anthropic 长时复盘](research/2026-10-12-long-task-evidence.md#3-历史-harness-自己已经撤去哪些环节) · *A Few Pages of Markdown*（arXiv `2608.25241v2`，[方法边界](research/2026-10-13-context-study-reassessment.md#a-few-pages分组时间与维护)）· [BAML 双 PR](research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)。

## 2. 评审手段

**先按评审位置选入口，再按风险加层；默认不逐层叠加。**

<a id="按风险选择评审层不默认逐层叠加"></a>

### 按风险选择评审层

**从确定性检查和作者自查开始，按实际漏项逐层增加。**

| 层 | 什么时候 | 用什么 | 拦什么 |
|---|---|---|---|
| 0. 确定性检查 | 按项目规定的时机与改动范围 | 已有格式化、lint、类型检查、单元测试入口 | 机器能判定的问题；增量运行另核[相关测试是否被选中](15-task-playbooks.md#6-补测试)。**不要让 AI 评审去报这些** |
| 1. 作者自查 | 推送前 | 先对照需求、diff 和现有测试；仍有具体风险时调用原生评审 | 实现遗漏与尚未覆盖的行为 |
| 2. 额外 Agent 评审 | 已有检查仍漏掉某类问题，且新增发现值得人的核查投入时 | 先比较单 Agent 的提示调整／原生能力，再试独立或多模型评审 | 目标风险上的新增有效发现；不重复 CI 已报问题 |
| 3. 人工评审 | 按项目准入与变更风险，合并前 | 按 [第 1 节](#1-质量数据ai-代码的真实代价)看设计、重复、错误处理及测试；先自行确认关键路径，再核对 AI 意见 | 需求取舍、设计与未被建议覆盖的风险，不只批准 AI 列出的项目 |
| 4. 抽样复盘 | 每周或每月 | 抽查已合并的 AI PR、AI 评审漏掉的线上问题 | 校准前三层：把漏网的问题写进实际入口读取的规则文件或测试 |

**存量安全漏项先写清支持模式、信任边界和不算漏洞的情形，再让 Agent 交可复核候选。** 🧪 Pion 维护者反馈，泛化报告中的 panic 不自动计为 CVE；其已合入的 DetachedConn 修补把普通应用数据留到握手完成后交付，却保留明确接受的 0-RTT。照此检查：修补是否既阻止错误路径，又保住项目承诺的正常模式，而不是删功能求通过。已有检查和人审保留，接收与发行沿项目原流程；只有重复告警、无法复核或核查负担过高就收窄，不据模型的 confirmed 自动接收。

**依据**： [Pion 原帖与评论](https://news.ycombinator.com/item?id=50124600)； [PR #1236](https://github.com/pion/dtls/pull/1236)、[固定认证修补](https://github.com/pion/dtls/commit/ab311fd375f87f2245e0960803e29a420fd39914)。核实 2026-10-27。

### AI PR 评审分层与证据接收表（2026-12 基准核查）

**先用独立行为基准校准预期，再用本地覆盖与证据门禁兜底，不靠厂商榜单或空洞 LGTM 放行。** LinearB（8.1M+ PR）显示 Agentic PR 的 P75 认领等待达 **17.6 小时**（无辅助 3.4 小时，**5.3×**）、30 天合并率仅 **32.7%**（人类 84.4%）、体积大 **2.6×**；开源基准 Martian 区分离线标注评分与合并 PR 真实采纳率，而厂商私有 MacroscopeBench 由 LLM 裁判且无人工终裁，不能外推为默认工具胜负。

| 变更层级 | 适用范围 | 必须附带的机检/回执证据 | 评审与放行动作 | 禁止放行的漏审情形 |
|---|---|---|---|---|
| **L0 · 覆盖与证据门禁** | 所有含 AI 改动的本地工作树、分支 diff 或离线 `.patch` | [`check_pr_review_gate.py`](../experiments/pr-review-coverage-gate/check_pr_review_gate.py) 单趟 `git diff -M` 对账全量改动（可传 `--tree-receipt` 核实时 `tree_sha`）；`>32 KiB` 附分片计划，超限单文件显式 `hunk_split_reviewed: true`；附 `exit_code == 0` 且零 skip、非零测试数的实跑回执 | 门禁通过后才进入人工或模型评审 | 未跟踪文件漏审；空/`FAIL` `verdict`、`tests_ran == 0` 或含 skip 假绿；`tree_sha` 漂移；大 diff 静默截断；bot 或作者自充 `human_owner` |
| **L1 · 低风险常规切片** | 文档、单模块小改动、已有完整自动化测试覆盖 | 全覆盖清单 + 实跑通过记录 + **明确非 bot 人类 owner**（Agent 发起 PR 必填且异于 `author`） | 原生单模型评审 + 1 位人类 owner 确认行为与测试 | 仅由 bot 署名无人认领；只看作者总结不核 diff |
| **L2 · 跨调用方/接口改动** | 修改公共函数、配置契约、核心业务逻辑 | 除 L0/L1 外，显式记录 `caller_impact_checked: true` 与受影响调用方验证 | 人类 owner 必审设计、调用方兼容性与边界测试；按需补独立干净上下文复核 | 修改代码未查调用方；为清空 AI 评论盲目扩大重构 |
| **L3 · 安全/权限/高后果变更** | 认证、沙箱/Hook、持久化迁移、生产基础设施 | 完整回滚/恢复路径 + 独立验证命令 + 失败/缺输入用例证据 | 人类 owner + 双人评审（参考 Warp 分层实践），不自动免审 | 以模型 `confirmed` 或单次离线基准高分替代人工双审 |

**未验证边界**：闭源评审 SaaS 在真实业务仓的线上误报/漏报率及跨模型等预算配对胜负均**未验证**。本地门禁仅核覆盖率、工作树绑定与回执完备性，不替代人工语义审查；外部采用为 0，独立盲评未评。

**依据**：[LinearB 2026-11 更新](https://linearb.io/resources/ai-code-review-bottleneck)、[MacroscopeBench 方法论](https://macroscope.com/blog/macroscopebench)、[Martian 开源基准](https://github.com/withmartian/code-review-benchmark)、[2026-12-12 核查记录](research/2026-12-12-ai-pr-review-bottleneck-and-coverage-gate.md)、[三仓评审门禁实测](research/2026-12-17-slopsquatting-ci-workflow-pr-review-oss-trial.md)、[十一模块 Monorepo 四仓实测](research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)与[本地覆盖门禁实验](../experiments/pr-review-coverage-gate/README.md)；核实 2026-12-12。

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

**评审子 Agent 的提示要点**：给 diff 和能追到原需求或已确认验收的判据，不灌入实现过程中的推理；明确要求“**只报告影响正确性或违背需求的问题，不报告风格偏好**”。遇权限、解析或接口变化，沿具体风险查未改的消费者，必要时用能区分假设的输入核验；计划合规与用户目标成立分别判断。复用已有判据，不要求所有任务另写 spec 或增加 reviewer。固定源码与反证见依据行。

<a id="addy-review-skill"></a>

**🧪 Addy 的 `code-review-and-quality` 已在一个真实待审 PR 上试用，增量是把“测试能否检出错误”变成一次实跑反证。** [LLM #1841 的双路线接收](../experiments/addy-code-review/README.md)中，完整 Skill 与本仓既有方法都没有确认阻断缺陷；候选路线额外反转新增条件，得到 5 失败／4 通过，恢复后相关 89 例通过。负责人另用原生 CLI 完成 base/head 26 项观察。一个被检出的突变不证明更会找 bug 或更快，现有评审推荐不变。

单 Skill 安装不自动携带仓库根 `references/`（见[官方 README](https://github.com/addyosmani/agent-skills/blob/301b02b12bff98e4688e6984af6556802322bbde/README.md#quick-start)），需手动补齐安全／性能等引用文件。[维护者 #736](https://github.com/addyosmani/agent-skills/pull/736)要求先核调用者与基线、接受零发现，也明确反对无关流程扩张；完整方法、计数口径与未验项见实验。核实与实际使用：2026-11-02。

**合并前按最终差异核测试。** 撤掉用例或再次整合主干后，分开记录作者称跑过的测试、最终树保留的覆盖及运行回执对应的树；按风险补回归，不机械恢复所有删例。Immich 的故障测试撤回与 LangGraph 的复测树／最终整合树支持这一区分；源码中的测试定义不等于运行回执。

**依赖升级后，先追消费者要的值与时点，再改红测试。** 上游不再原地改历史时，记录器应读本轮副本，保留两次不同渲染产生两个公开提示词事件的要求；仅错误钩子提前时才改时点断言，仍验收尾持久结果。不要为保绿统一改预期或恢复已去掉的副作用；同一下游的两种修订见依据行。

**模型与 effort 不按客户引言直接选。** Opus 5.5 发布页的低 effort 优势来自 Deloitte 客户转述，未公开其缺陷集、样本量与误报判定。可作为候选线索，不能据此默认低 effort 足够或替代本仓配对评估。原始归属与边界见依据行。

**依据**（2026-10-24）：[Claude 本地评审](https://code.claude.com/docs/en/code-review-local#choose-what-to-review) · [Ultrareview](https://code.claude.com/docs/en/ultrareview#how-ultrareview-compares-to-code-review) · [Codex CLI](https://learn.chatgpt.com/docs/codex/cli) · [OpenCodeReview](https://github.com/alibaba/open-code-review/blob/375f64cd6f67a48a135da83cfcf59c52669a09cb/pages/src/content/docs/en/integrations/delegate.md)（[preview 对账](research/2026-10-22-frontier-trials.md#ocr-delegation-trial)）；
另见 BAML（[安全插件](research/2026-10-12-baml-and-review.md#安全插件从提醒到自动模型评审) / [窗口与历史](research/2026-10-12-baml-and-review.md#评审窗口与输入历史的区别) / [客户转述](research/2026-10-12-baml-and-review.md#调查模型转述与第三方服务的采用边界)）· [Immich 核对](research/2026-10-13-immich-handover.md#补充证据新对象通过不等于原失败对象已恢复) · [LangGraph 复测树](research/2026-10-12-long-task-evidence.md#完成状态正确已完成动作仍可能被重新执行)。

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

保持简短，避免稀释关键规则；起点见 [REVIEW.md 模板](../templates/generic/REVIEW.md)。

**跳过机械噪音，不按文件类型排除交付行为。** 本仓模板保留锁文件解析／格式、运行行为和实际分发接口的变化；生成或 vendor 差异只有在源头审查与相关消费者检查已覆盖时才略过。例如 [uv 锁文件](../experiments/uv-lock-revision/README.md)的包身份未变，格式降级却让无 manifest 安装失败；[sqlite-chronicle 的生成 SQL](research/2026-10-12-development-feedback.md#s634)修好 BLOB 后，仍漏记含 NUL 文本的真实变化。审查这些变化时，应核实际安装或读取结果，而不只检查生成器源码。

依据：uv 为 2026-11-05 Linux 实测并于 2026-12-12 在原生 Windows（`uv 0.12.10`/`0.13.7`、Spec Kit 固定提交）在线与 `--offline` 全 13 步复跑一致；生成 SQL 于 2026-11-11 用 `python3 experiments/sqlite-chronicle-replace-check.py` 离线复跑，32 个场景匹配预期，包括版本游标漏报反例。只验四份固定 SQL，不代表整个包通过或已测得模型漏审率下降。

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

**API 修改先补缺失的确定性反馈，不默认再加评审模型。** ✅ 已有覆盖所需版本与真实请求／响应的集成测试就先复用。维护公开 OpenAPI 时，对比已发布与新生成契约以拦破坏性变更；schema 差异只核声明，仍须验实现一致。🧪 仅在消费方与提供方独立演进且双方愿共维状态时评估 Pact（以真实消费方生成契约并由 provider 验证，纯 mock 不够）；公共 API、对方不参与或状态不可控时不强接，数据库副作用与多版本兼容仍靠集成／端到端检查（见依据行）。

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

### 把PR反馈交给修订Agent：先收齐三个入口

**✅ 先读review正文、行内意见和普通评论，再按发现合并去重。** 只遍历未解决线程会漏掉无法挂在代码行上的发现；已解决也只是线程状态，不是全部反馈已处理。已有入口能收齐就复用；已有完整采集与处置记录时，只补新增及未决，不重复灌入全历史。

dClimate的全球TESSERA管线交付中，自动reviewer已发现并发失败可能误删另一写入者的成果，但发现写在review正文，数轮只读行内线程的处理仍漏掉它。补读后，固定修订e9074c5补上冲突时不删除、普通失败仍清理的互补测试。

已有获准GitHub CLI入口时，可在自己的结果目录采集三类输入；以下示例优先用 `jq`，缺 `jq`（如原生 Windows Git Bash）时自动回退 Python 3 流式拼接分页 JSON 数组，不创建评论、批准或合并：

```sh
(
  set -euo pipefail
  REPO=dClimate/tessera-embeddings
  PR=82
  merge_json_pages() {
    if command -v jq >/dev/null 2>&1; then
      jq -s 'add // []'
      return
    fi
    PY_BIN=""
    for cand in python3 python; do
      if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
        PY_BIN="$cand"
        break
      fi
    done
    [ -n "$PY_BIN" ] || { echo "Error: jq or python3 is required" >&2; exit 127; }
    "$PY_BIN" -c '
import json, sys
raw = sys.stdin.read()
dec, idx, n, out = json.JSONDecoder(), 0, len(raw), []
while idx < n:
    while idx < n and raw[idx].isspace():
        idx += 1
    if idx >= n:
        break
    try:
        val, idx = dec.raw_decode(raw, idx)
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"Invalid paginated JSON stream: {exc}\n")
        sys.exit(65)
    if not isinstance(val, list):
        sys.stderr.write("Expected JSON array page from gh api --paginate\n")
        sys.exit(65)
    out.extend(val)
sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
'
  }
  gh api --paginate "repos/$REPO/pulls/$PR/reviews?per_page=100" | merge_json_pages > reviews.json
  gh api --paginate "repos/$REPO/pulls/$PR/comments?per_page=100" | merge_json_pages > inline-comments.json
  gh api --paginate "repos/$REPO/issues/$PR/comments?per_page=100" | merge_json_pages > conversation-comments.json
)
```

这三份分别包含review正文、行内评论与回复、PR对话评论；`--paginate`不能省略。任一步失败就不把已有部分文件当完整输入；本仓实际用已有只读连接器逐页取得三类集合，CLI 命令按官方分页契约整理。

交给修订Agent：“按当前head核对三类反馈，合并重复发现，保留每项链接、涉及版本与已有处置；先交应修／不修／待证据及依据，再修改获准范围。相似告警先追实际调用路径，不机械套同一种补丁。”本例同轮拒绝了已有自动凭据刷新的staging告警，却修了走另一条读取路径的ROI遗漏；采纳与拒绝均有公开理由。

复核者核的是遗漏是否补齐、修补是否正确；不默认再跑一轮生成同类评论。材料仍是待核证据，不授予新操作权限。噪声过多时再沿 Crossplane 的实际收窄去掉重复状态信息，而不是漏掉整个反馈入口。

本例已合入，公开补丁带Claude协作署名，但没有公开完整生成会话；这里验证了意见所在入口与处置链，不证明Agent独立完成项目或当前模型净收益。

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

**先锁任务和判据，再控制变量、独立验证并完整计账。** 以下七步结合上述研究与官方评估指南，作为方法建议：

1. **先锁任务和判据**：从真实失败取样，也放入普通任务、反例、无需修改与仅部分修复的任务，分别检查不必要的修改和仍有缺陷却提前停止；不要只以补丁更少判断改进。双向失败的选样依据见依据行。5–10 个用于先导检查；小差异不能靠这个规模定论。扩展到 20–50 个独立任务后，仍按方差与目标差异决定样本量。
2. **一次只改一项**：同一任务配对，固定模型/版本、effort、工具、权限、环境和总预算；随机交错 A/B，使用干净快照与新会话。对比不同 harness 不能归因给其中某个 Skill。
3. **独立验证**：隐藏验收测试不进入 agent 工作区；参考补丁证明可解；新增回归测试须在旧代码上失败。模型自评和“读过 Skill”都不能代替验收。多 Agent 要测合并后的行为。
4. **完整计账**：保留所有尝试，区分基础设施错误、agent 超时和语义失败；预先规定重试和同一单元的取舍。记录首试与重试后结果，包含协调、记忆生成、人工修复/评审时间。
5. **避免假独立**：按任务汇总配对差异和不确定区间；29 个检查点不是 29 个任务，重复三次也不保证有统计把握。全过/全失败只能说明量表饱和，不能临时挑有利任务。
6. **明确指标**：严格通过、部分得分、流程合规、人工可合并性分开；pass@k 是多次中至少一次，实际交付还需要可执行的选择器；pass^k 是多次都过。不显著不等于等效。
7. **保留可复核记录**：固定输入、补丁/配置 hash、任务×条件×重复编号、模型版本、测试日志、失败类别、重试关系和分析脚本。公开前去除凭据、私人信息与内部路径。

[19 的 E5](19-experiments.md#8-e5公开结果表的离线复核)给出真实 CSV 的取舍敏感性核对；[工作流消融夹具](../experiments/workflow-ablation/)只验证评估器机制，不提供模型效果数据。E1–E3 已补交精简轨迹与汇总（支持算术复核，模型运行未独立重现，边界见 [19](19-experiments.md)）。

**按评估对象选工具**：测 Claude Code 插件／Skill 行为可评估 `claude plugin eval` 的有／无插件对照；它不加载项目 `CLAUDE.md` 等配置，不能直接替代整个工作流的配对评估。运行及模型裁判均耗额度／API 费用，先核预算与报告发布选项；语法、调用次数和评分不等于可交付。范围核对见依据行。

**依据**：七步评估设计；[双向失败的选样依据](research/2026-10-12-baml-and-review.md#无需修改与部分修复要一起评估)；[官方评估指南](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)、[`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals)、[范围核对](research/2026-10-12-baml-and-review.md#配置诊断插件评估与第三方集成的范围)；E5 与工作流消融夹具（见正文）；核实 2026-10-24。

### 将配置评估变成可复查的记录

**把配置评估做成可复查记录：区分任务成功率与断言通过率，保留失败和重试成本，使用留出集并校准模型裁判。** 进一步落地见 [22 评估 Agent](22-agent-evaluation.md)。

### 可执行案例：独立验证要独立到什么程度

**验证独立到什么程度，要按预期、解析实现、计算方式与执行环境分别说明。** Catalog Compare 复核的例子：原项目使用另一个 CSV 解析器核对导出，但这并未独立核对全部业务数值；补充原 CSV → Python Decimal → 实际输出的比较后，41 个匹配行通过，同时发现旧浏览器记录未覆盖当前 HTML hash（离线执行）。

✅ 采用多种验证视角时，说明独立的是预期、解析实现、计算方式还是执行环境。多开一个 reviewer 不自动获得这些独立性；反过来，一份可重跑的确定性检查可能比另一段赞同意见更有用。不要把检查数当作质量分数。

**依据**： [Catalog Compare 复核](research/2026-10-10-catalog-compare.md)； 独立性分类；核实 2026-10-24。

### 3.3 改动风险自动分级与「改测试凑绿灯／抑制告警」静态抓手

**人工评审注意力是最稀缺的瓶颈：把机械可查的「同时改了实现与旧断言」「偷偷塞入 `# type: ignore` / `eslint-disable` / 空 `except`」「触碰迁移／鉴权高危目录」用亚秒级脚本先筛出来，把人眼留给业务语义与跨模块副作用。**

```mermaid
flowchart TD
    A["收到 Agent 提交或 PR Diff"] --> B["运行 score_diff_review_risk.py 静态风险分流"]
    B --> C{"触碰旧测试断言 / 抑制注释 / 鉴权迁移?"}
    C -- "是: 高风险信号" --> D["强制先审测试 Diff 与边界契约, 再跑独立验证"]
    C -- "否: 纯局部实现且既有测试覆盖" --> E["核同 SHA 门禁回执 + 抽查关键路径即可合入"]
```

```python
#!/usr/bin/env python3
"""扫描 git diff 自动标记高风险评审信号：改/删/重命名旧测试、单/多行静默吞异常、告警抑制注释、敏感边界改动与收据树哈希校验。"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HEX40 = re.compile(r"^[0-9a-f]{40}$")
DEFAULT_EXCLUDES = (
    "**/.claude_review_state.json",
    "**/*pending_approvals.jsonl",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "**/node_modules/**",
    "**/.venv/**",
    "**/.turbo/**",
    "**/.cache/**",
    "**/.next/**",
    "**/.svelte-kit/**",
)
EPHEMERAL_DIR_PARTS = {"__pycache__", "node_modules", ".venv", ".turbo", ".cache", ".next", ".svelte-kit"}

TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|specs?)/|(?:^|/)(?:test_[^/]+|[^/]+_test\.[^/]+|[^/]+\.(?:test|spec)\.[^/]+|conftest\.py)$",
    re.I,
)
CONTROL_PLANE_PATH_RE = re.compile(
    r"(?:^|/)(?i:\.github/(?:workflows/|copilot-instructions\.md$)|\.hooks/|\.kiro/|\.cursor/|\.cursorrules$|\.gemini/|\.claude/(?:claude\.md$|hooks/|agents/|rules/|skills/|protected-paths\.txt$|settings[^/]*\.json$)|\.agents/skills/|\.codex/(?:hooks\.json$|config\.toml$|agents/)|\.vscode/mcp\.json$|\.mcp\.json$|(?:agents(?:\.override)?|claude(?:\.local)?|gemini)\.md$)"
)
HIGH_RISK_PATH_RE = re.compile(
    r"(?:^|/)(?:(?i:auth|security|migrations|billing|permissions|schema))(?:/|_|\.|-|[A-Z]|$)"
    r"|" + CONTROL_PLANE_PATH_RE.pattern
)
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")


CONTROL_PLANE_DIR_LEAVES = {".claude", ".github", ".hooks", ".kiro", ".cursor", ".gemini", ".agents", ".codex", ".vscode"}


def _is_control_plane_or_secret_path(rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/").rstrip("/")
    if CONTROL_PLANE_PATH_RE.search(norm):
        return True
    leaf = norm.rsplit("/", 1)[-1].lower()
    if leaf in CONTROL_PLANE_DIR_LEAVES:
        return True
    return leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_SUFFIXES))


def _is_high_risk_path(rel_path: str) -> bool:
    norm = rel_path.strip().replace("\\", "/")
    return bool(HIGH_RISK_PATH_RE.search(norm)) or _is_control_plane_or_secret_path(norm)
DOC_EXT_RE = re.compile(r"\.(?:md|rst|txt|adoc)$", re.I)
INLINE_SUPPRESS_RE = re.compile(
    r"#\s*type:\s*ignore\b|#\s*noqa\b|eslint-disable|biome-ignore\b|svelte-ignore\b|@ts-ignore\b|@ts-expect-error\b|@ts-nocheck\b"
    r"|@(?:pytest\.mark\.(?:skip(?:if)?|xfail)|unittest\.skip(?:If|Unless)?)\b"
    r"|\b(?:pytest\.skip|self\.skipTest)\s*\("
    r"|\b(?:test|it|describe|t|context)\.(?:skip|fixme|todo)\s*\(|\{\s*skip\s*:\s*true\s*\}"
    r"|\bcontextlib\.suppress\s*\(|\bwith\s+suppress\s*\("
    r"|\bexcept(?:\s+[^:]+)?:\s*(?:pass|\.\.\.)\b"
    r"|\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}"
)
PY_EXCEPT_HEAD_RE = re.compile(r"^\s*except(?:\s+[^:#]+)?:\s*(?:#.*)?$")
PY_EMPTY_BODY_RE = re.compile(r"^\s*(?:pass|\.\.\.)\s*(?:#.*)?$")
JS_CATCH_HEAD_RE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*(?://.*)?$")
JS_CLOSE_BRACE_RE = re.compile(r"^\s*\}\s*(?://.*)?$")


def _run_git(args: list[str], repo: str | None = None) -> str:
    cmd = ["git"]
    if repo:
        cmd.extend(["-C", repo])
    cmd.extend(["-c", "core.quotepath=false", *args])
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed (rc={proc.returncode})")
    return proc.stdout


def _scan_patch_suppressions(patch: str) -> list[str]:
    hits: list[str] = []
    cur_file = pending_kind = pending_line = ""
    for raw in patch.splitlines():
        if raw.startswith("+++ b/"):
            cur_file, pending_kind = raw[6:], ""
            continue
        if raw.startswith(("+++ ", "--- ", "@@ ", "diff --git ")):
            pending_kind = ""
            continue
        if not raw.startswith("+") or DOC_EXT_RE.search(cur_file):
            pending_kind = ""
            continue
        code = raw[1:]
        stripped = code.strip()
        if pending_kind == "py_except":
            if not stripped or stripped.startswith("#"):
                continue
            if PY_EMPTY_BODY_RE.match(code):
                hits.append(f"{cur_file}: {pending_line.strip()} {stripped}")
                pending_kind = ""
                continue
            pending_kind = ""
        elif pending_kind == "js_catch":
            if not stripped or stripped.startswith("//") or (stripped.startswith("/*") and stripped.endswith("*/")):
                continue
            if JS_CLOSE_BRACE_RE.match(code):
                hits.append(f"{cur_file}: {pending_line.strip()} {stripped}")
                pending_kind = ""
                continue
            pending_kind = ""
        if INLINE_SUPPRESS_RE.search(code):
            hits.append(f"{cur_file}: {code.strip()}")
        elif PY_EXCEPT_HEAD_RE.match(code):
            pending_kind, pending_line = "py_except", code
        elif JS_CATCH_HEAD_RE.search(code):
            pending_kind, pending_line = "js_catch", code
    return hits


HEX64 = re.compile(r"^[0-9a-f]{64}$")
POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}
CANONICAL_PRUNE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
CANONICAL_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
CANONICAL_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CANONICAL_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
CANONICAL_SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}


def _is_link_or_junction(p: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


def _check_nonsymlink(raw: str | Path, label: str) -> Path:
    abs_p = Path(os.path.abspath(str(raw)))
    for anc in (abs_p, *abs_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise RuntimeError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
    resolved = abs_p.resolve()
    for anc in (resolved, *resolved.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise RuntimeError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
    return resolved


def worktree_control_plane_state(repo_root: Path) -> tuple[str, list[str]]:
    import hashlib
    raw_g = _run_git(["rev-parse", "--git-dir"], repo=str(repo_root)).strip()
    raw_c = _run_git(["rev-parse", "--git-common-dir"], repo=str(repo_root)).strip()
    git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo_root / raw_g).resolve()
    common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo_root / raw_c).resolve()
    digest = hashlib.sha256()
    meta_roots = [("common", common_dir)]
    if git_dir != common_dir:
        meta_roots.append(("git", git_dir))
    for tag, mroot in meta_roots:
        info_dir = mroot / "info"
        info_is_link = _is_link_or_junction(info_dir)
        if info_is_link:
            digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
        for rel in ("config", "info/exclude", "info/attributes"):
            if rel.startswith("info/") and info_is_link:
                continue
            fp = mroot / rel
            if _is_link_or_junction(fp):
                digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
            elif fp.is_file():
                digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
        hooks_dir = mroot / "hooks"
        if _is_link_or_junction(hooks_dir):
            digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
        elif hooks_dir.is_dir():
            for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
                if hp.is_file() or _is_link_or_junction(hp):
                    body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
                    digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
    sens: list[str] = []
    for dp, dirs, files in os.walk(repo_root):
        rel_dir = Path(dp).relative_to(repo_root)
        prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
        for d in sorted(dirs):
            if d in CANONICAL_PRUNE_DIRS:
                continue
            if _is_link_or_junction(Path(dp) / d):
                rel_d = f"{prefix}{d}"
                parts_d = [seg.lower() for seg in rel_d.split("/") if seg]
                leaf_d = parts_d[-1]
                if (any(seg in CANONICAL_CP_DIRS for seg in parts_d)
                    or any((parts_d[i], parts_d[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts_d) - 1))
                    or leaf_d in CANONICAL_CP_LEAVES
                    or leaf_d in {".github", ".vscode"}
                    or (leaf_d not in CANONICAL_SAFE_ENV and (leaf_d == ".env" or leaf_d.startswith(".env.")))):
                    sens.append(rel_d)
        dirs[:] = sorted(d for d in dirs if d not in CANONICAL_PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
        for fn in sorted(files):
            if fn == ".git":
                continue
            rel = f"{prefix}{fn}"
            parts = [seg.lower() for seg in rel.split("/") if seg]
            leaf = parts[-1]
            if (any(seg in CANONICAL_CP_DIRS for seg in parts)
                or any((parts[i], parts[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts) - 1))
                or leaf in CANONICAL_CP_LEAVES
                or (leaf not in CANONICAL_SAFE_ENV and (leaf == ".env" or leaf.startswith(".env.")))):
                sens.append(rel)
    for rel in sorted(sens):
        fp = repo_root / rel
        body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
        digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
    tracked = {p for p in _run_git(["ls-files", "-z"], repo=str(repo_root)).split("\0") if p}
    unignored = {p for p in _run_git(["ls-files", "-z", "--others", "--exclude-standard"], repo=str(repo_root)).split("\0") if p}
    ignored_sens = [rel for rel in sorted(sens) if rel not in tracked and (rel not in unignored or _is_link_or_junction(repo_root / rel))]
    return digest.hexdigest(), ignored_sens


def _validate_scopes(root_dir: Path, scopes: tuple[str, ...], sub_prefix: str = "") -> tuple[str, ...]:
    norm_scopes: list[str] = []
    sub_segs = [x for x in sub_prefix.split("/") if x] if sub_prefix else []
    for raw in scopes:
        s = raw.strip().replace("\\", "/").strip("/")
        parts = [p for p in s.split("/") if p and p != "."]
        if not s or raw.strip().startswith(("/", "\\")) or ":" in s.split("/")[0] or not parts or any(p == ".." for p in parts):
            raise RuntimeError(f"invalid --scope path: {raw!r}")
        chosen_parts: list[str] | None = None
        candidates = [parts]
        if sub_segs and parts[: len(sub_segs)] != sub_segs:
            candidates.append([*sub_segs, *parts])
        for cand_parts in candidates:
            cur = root_dir
            for seg in cand_parts:
                cur = cur / seg
                if _is_link_or_junction(cur):
                    raise RuntimeError(f"--scope traverses symlink or NTFS junction: {raw!r}")
            if cur.exists() and cur.resolve().is_relative_to(root_dir):
                chosen_parts = cand_parts
                break
        if chosen_parts is None:
            raise RuntimeError(f"--scope does not exist inside repository: {raw!r}")
        norm_scopes.append("/".join(chosen_parts))
    return tuple(norm_scopes)


def _in_scopes(rel_path: str, scopes: tuple[str, ...]) -> bool:
    if not scopes:
        return True
    p = "/".join(seg for seg in rel_path.replace("\\", "/").split("/") if seg and seg != ".")
    return any(p == sc or p.startswith(sc + "/") for sc in scopes)


def current_worktree_sha(repo_root: Path, exclude_patterns: tuple[str, ...] = DEFAULT_EXCLUDES) -> str:
    with tempfile.TemporaryDirectory(prefix="review_idx_") as tmpdir:
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["GIT_INDEX_FILE"] = str(Path(tmpdir) / "index")
        subprocess.run(["git", "-C", str(repo_root), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
        add_cmd = ["git", "-C", str(repo_root), "add", "-A", "--", "."]
        if exclude_patterns:
            add_cmd.extend(f":(glob,exclude){pat}" for pat in exclude_patterns)
        subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
        return subprocess.run(
            ["git", "-C", str(repo_root), "write-tree"], env=env, text=True, check=True, capture_output=True, timeout=60,
        ).stdout.strip()


def _verify_receipt(
    receipt_path: str,
    expected_tree_sha: str,
    required_gates: tuple[str, ...] = (),
    expected_head_sha: str | None = None,
    expected_cp_digest: str | None = None,
    ignored_sensitive: list[str] | None = None,
    expected_task_id: str | None = None,
    expected_spec_revision: str | None = None,
    max_steps: int | None = None,
) -> tuple[str, list[str]]:
    issues: list[str] = []
    p = _check_nonsymlink(receipt_path, "--receipt")
    if not p.is_file():
        return ("stale_or_invalid", [f"missing_receipt:{receipt_path}"])
    try:
        def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            out: dict[str, Any] = {}
            for k, v in pairs:
                if k in out:
                    raise ValueError(f"duplicate JSON key: {k!r}")
                out[k] = v
            return out

        def _reject_constant(token: str) -> Any:
            raise ValueError(f"non-finite JSON constant: {token}")

        rec = json.loads(
            p.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_no_dup_pairs,
            parse_constant=_reject_constant,
        )
    except (OSError, ValueError) as exc:
        return ("stale_or_invalid", [f"invalid_receipt_json:{exc}"])
    if not isinstance(rec, dict):
        return ("stale_or_invalid", ["invalid_receipt_type"])
    tid = rec.get("task_id")
    if not isinstance(tid, str) or not tid.strip():
        issues.append("invalid_task_id")
    elif expected_task_id is not None and tid != expected_task_id:
        issues.append(f"task_id_mismatch:receipt={tid!r}!=expected={expected_task_id!r}")
    takeover = rec.get("human_takeover")
    if type(takeover) is not bool:
        issues.append("invalid_human_takeover")
    elif takeover:
        issues.append("human_takeover_active")
    head_sha = rec.get("head_sha")
    if not isinstance(head_sha, str) or not HEX40.fullmatch(head_sha):
        issues.append("invalid_head_sha")
    elif expected_head_sha and head_sha != expected_head_sha:
        issues.append(f"stale_head_sha:receipt={head_sha}!=current={expected_head_sha}")
    tree_sha = rec.get("tree_sha")
    if not isinstance(tree_sha, str) or not HEX40.fullmatch(tree_sha):
        issues.append("invalid_tree_sha")
    elif tree_sha != expected_tree_sha:
        issues.append(f"stale_tree_sha:receipt={tree_sha}!=current={expected_tree_sha}")
    if "control_plane_digest" in rec:
        rec_cp = rec.get("control_plane_digest")
        if not isinstance(rec_cp, str) or not HEX64.fullmatch(rec_cp):
            issues.append("invalid_control_plane_digest")
        elif expected_cp_digest is not None and rec_cp != expected_cp_digest:
            issues.append("stale_control_plane_digest")
    if ignored_sensitive and ("control_plane_digest" not in rec or rec.get("control_plane_digest") != expected_cp_digest):
        issues.append(f"unbound_ignored_control_plane:{ignored_sensitive}")
    if "spec_revision" in rec:
        sr = rec.get("spec_revision")
        if not isinstance(sr, str) or not sr.strip():
            issues.append("invalid_spec_revision")
        elif expected_spec_revision is not None and sr != expected_spec_revision:
            issues.append(f"spec_revision_mismatch:receipt={sr!r}!=expected={expected_spec_revision!r}")
    elif expected_spec_revision is not None:
        issues.append("missing_spec_revision")
    if "steps_used" in rec:
        su = rec.get("steps_used")
        if type(su) is not int or su < 0:
            issues.append("invalid_steps_used")
        elif max_steps is not None and su > max_steps:
            issues.append(f"max_steps_exceeded:steps_used={su}>max_steps={max_steps}")
    elif max_steps is not None:
        issues.append("missing_steps_used")
    for grp in ("checkpoints", "workers"):
        if grp in rec:
            gitems = rec.get(grp)
            if not isinstance(gitems, list):
                issues.append(f"invalid_{grp}")
            else:
                seen_gids: set[str] = set()
                for it in gitems:
                    if not isinstance(it, dict) or not isinstance(it.get("id"), str) or not it["id"].strip():
                        issues.append(f"invalid_{grp}")
                        break
                    gid = it["id"].strip()
                    if gid in seen_gids:
                        issues.append(f"duplicate_{grp}_id:{gid}")
                        break
                    seen_gids.add(gid)
                    if it.get("status") != "complete":
                        issues.append(f"unfinished_{grp}")
                        break
    rec_fp = rec.get("env_fingerprint")
    if not isinstance(rec_fp, str) or len(rec_fp.strip()) < 8:
        issues.append("invalid_env_fingerprint")
    if "exit_code" in rec and (type(rec["exit_code"]) is not int or rec["exit_code"] != 0):
        issues.append(f"nonzero_exit_code:{rec['exit_code']!r}")
    checks = rec.get("checks")
    passed_ids: set[str] = set()
    seen_cids: set[str] = set()
    if not isinstance(checks, list) or not checks:
        issues.append("empty_or_missing_checks")
    else:
        for idx, chk in enumerate(checks):
            if not isinstance(chk, dict):
                issues.append(f"invalid_check:{idx}")
                continue
            cid = chk.get("id")
            if not isinstance(cid, str) or not cid.strip():
                issues.append(f"invalid_check_id:{idx}")
                continue
            cid_s = cid.strip()
            if cid_s in seen_cids:
                issues.append(f"duplicate_check_id:{cid_s}")
                continue
            seen_cids.add(cid_s)
            cmd_s = chk.get("cmd")
            if not isinstance(cmd_s, str) or not cmd_s.strip():
                issues.append(f"invalid_check_cmd:{cid_s}")
                continue
            rc, ran, skip = chk.get("exit_code"), chk.get("tests_ran"), chk.get("tests_skipped")
            if chk.get("status") != "passed" or isinstance(rc, bool) or rc != 0:
                issues.append(f"check_failed:{cid_s}")
            elif isinstance(ran, bool) or not isinstance(ran, int) or ran <= 0 or isinstance(skip, bool) or skip != 0:
                issues.append(f"check_zero_or_skipped:{cid_s}")
            else:
                passed_ids.add(cid_s)
    for req_gate in required_gates:
        if req_gate not in passed_ids:
            issues.append(f"missing_required_gate:{req_gate}")
    return ("verified" if not issues else "stale_or_invalid", issues)


def analyze_diff(
    diff_args: list[str] | None = None,
    *,
    repo: str | None = None,
    include_worktree: bool = False,
    receipt_path: str | None = None,
    queue_path: str | None = None,
    required_gates: tuple[str, ...] = (),
    scopes: tuple[str, ...] = (),
    expected_task_id: str | None = None,
    expected_spec_revision: str | None = None,
    max_steps: int | None = None,
) -> dict:
    if (expected_task_id is not None or expected_spec_revision is not None or max_steps is not None) and receipt_path is None:
        raise RuntimeError("--task-id/--spec-revision/--max-steps require --receipt")
    repo_dir: Path | None = None
    if repo is not None:
        repo_dir = _check_nonsymlink(repo, "--repo")
    root_dir: Path | None = None
    sub_prefix = ""
    norm_scopes: tuple[str, ...] = ()
    if repo or scopes or include_worktree or receipt_path or queue_path:
        root_dir = _check_nonsymlink(Path(_run_git(["rev-parse", "--show-toplevel"], repo=repo).strip()), "--repo top-level")
        if repo_dir is not None and repo_dir != root_dir and repo_dir.is_relative_to(root_dir):
            sub_prefix = repo_dir.relative_to(root_dir).as_posix()
        if scopes:
            norm_scopes = _validate_scopes(root_dir, scopes, sub_prefix=sub_prefix)
    git_target = str(root_dir) if root_dir is not None else repo
    args = list(diff_args) if diff_args else []
    if not args:
        if include_worktree or receipt_path or _run_git(["status", "--porcelain"], repo=git_target).strip():
            args = ["HEAD"]
            include_worktree = True
        else:
            args = ["HEAD~1..HEAD"]
    scope_tail = ["--", *norm_scopes] if norm_scopes else []
    changed = _run_git(["diff", "--name-status", "-M", *args, *scope_tail], repo=git_target).splitlines()
    modified_existing_tests, added_tests, high_risk_files = [], [], []
    for row in changed:
        parts = row.split("\t")
        if len(parts) < 2:
            continue
        st, old_path, new_path = parts[0], parts[1], parts[-1]
        if st.startswith(("R", "C")):
            if TEST_PATH_RE.search(old_path) or TEST_PATH_RE.search(new_path):
                modified_existing_tests.append(f"{old_path} -> {new_path}")
        elif TEST_PATH_RE.search(new_path):
            if st.startswith(("M", "D")):
                modified_existing_tests.append(new_path)
            elif st.startswith("A"):
                added_tests.append(new_path)
        for p in ({old_path, new_path} if st.startswith(("R", "C")) else {new_path}):
            if _is_high_risk_path(p) and p not in high_risk_files:
                high_risk_files.append(p)

    suppressions = _scan_patch_suppressions(_run_git(["diff", "-U0", *args, *scope_tail], repo=git_target))
    excludes = list(DEFAULT_EXCLUDES)
    custom_queue_rel: str | None = None
    if root_dir is not None and queue_path is not None:
        q_base = repo_dir if (repo_dir is not None and not Path(queue_path).is_absolute() and (repo_dir / queue_path).exists()) else root_dir
        qp = _check_nonsymlink(Path(queue_path) if Path(queue_path).is_absolute() else (q_base / queue_path), "--queue")
        try:
            rel_q = qp.relative_to(root_dir)
            if not any(part.lower() == ".git" for part in rel_q.parts):
                custom_queue_rel = rel_q.as_posix()
                excludes.append(custom_queue_rel)
        except ValueError:
            pass
    if include_worktree and root_dir is not None:
        tracked_set = {p for p in _run_git(["ls-files", "-z"], repo=git_target).split("\0") if p}
        untracked = [p for p in _run_git(["ls-files", "-z", "--others", "--exclude-standard"], repo=git_target).split("\0") if p]
        seen_untracked = set(untracked)
        for dp, dirs, files in os.walk(root_dir):
            rel_dir = Path(dp).relative_to(root_dir)
            prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
            for d in sorted(dirs):
                if d != ".git" and d not in EPHEMERAL_DIR_PARTS and _is_link_or_junction(Path(dp) / d):
                    rel_d = f"{prefix}{d}"
                    if rel_d not in tracked_set and rel_d not in seen_untracked and _is_control_plane_or_secret_path(rel_d):
                        untracked.append(rel_d)
                        seen_untracked.add(rel_d)
            dirs[:] = sorted(
                d for d in dirs
                if d != ".git" and d not in EPHEMERAL_DIR_PARTS and not _is_link_or_junction(Path(dp) / d)
            )
            for fn in sorted(files):
                rel = f"{prefix}{fn}"
                if rel not in tracked_set and rel not in seen_untracked and _is_control_plane_or_secret_path(rel):
                    untracked.append(rel)
                    seen_untracked.add(rel)
        for rel in untracked:
            rel_parts = set(rel.split("/"))
            if (
                bool(rel_parts & EPHEMERAL_DIR_PARTS)
                or rel.endswith((".pyc", ".pyo", "pending_approvals.jsonl", ".claude_review_state.json"))
                or (custom_queue_rel is not None and rel == custom_queue_rel)
                or not _in_scopes(rel, norm_scopes)
            ):
                continue
            if TEST_PATH_RE.search(rel) and rel not in added_tests:
                added_tests.append(rel)
            if _is_high_risk_path(rel) and rel not in high_risk_files:
                high_risk_files.append(rel)
            fp = root_dir / rel
            if fp.is_file() and not _is_link_or_junction(fp) and not DOC_EXT_RE.search(rel):
                raw_bytes = fp.read_bytes()
                if b"\x00" not in raw_bytes:
                    synth = f"+++ b/{rel}\n" + "\n".join(
                        f"+{line}" for line in raw_bytes.decode("utf-8", errors="replace").splitlines()
                    )
                    suppressions.extend(_scan_patch_suppressions(synth))

    receipt_status, receipt_issues, worktree_sha = "not_checked", [], None
    if receipt_path is not None and root_dir is not None:
        cur_head = _run_git(["rev-parse", "--verify", "HEAD^{commit}"], repo=str(root_dir)).strip()
        worktree_sha = current_worktree_sha(root_dir, tuple(excludes))
        live_cp, ignored_sens = worktree_control_plane_state(root_dir)
        receipt_status, receipt_issues = _verify_receipt(
            receipt_path, worktree_sha, required_gates=required_gates,
            expected_head_sha=cur_head, expected_cp_digest=live_cp, ignored_sensitive=ignored_sens,
            expected_task_id=expected_task_id, expected_spec_revision=expected_spec_revision, max_steps=max_steps,
        )

    tier = (
        "HIGH_HUMAN_SCRUTINY"
        if (modified_existing_tests or high_risk_files or suppressions or receipt_status == "stale_or_invalid")
        else "STANDARD_RECEIPT_REVIEW"
    )
    out = {
        "review_tier": tier,
        "receipt_status": receipt_status,
        "modified_or_deleted_existing_tests": modified_existing_tests,
        "newly_added_tests": added_tests,
        "high_risk_surface_files": high_risk_files,
        "injected_lint_or_error_suppressions": suppressions[:20],
    }
    if worktree_sha is not None:
        out["worktree_sha"] = worktree_sha
    if receipt_issues:
        out["receipt_issues"] = receipt_issues
    return out


def _parse_cli(
    argv: list[str],
) -> tuple[str | None, bool, str | None, str | None, tuple[str, ...], tuple[str, ...], bool, str | None, str | None, int | None, list[str]]:
    repo: str | None = None
    include_worktree = False
    receipt_path: str | None = None
    queue_path: str | None = None
    req_gates: list[str] = []
    scopes: list[str] = []
    enforce_receipt = False
    exp_task_id: str | None = None
    exp_spec_rev: str | None = None
    max_steps: int | None = None
    diff_args: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok in ("-h", "--help"):
            print(
                "Usage: python triage_diff.py [--repo DIR] [--worktree] [--scope REL] "
                "[--receipt FILE] [--queue FILE] [--require-gate ID] [--task-id ID] "
                "[--spec-revision REV] [--max-steps N] [--enforce-receipt] [diff_args...]"
            )
            sys.exit(0)
        elif tok in ("--repo", "-C"):
            if i + 1 >= len(argv):
                raise RuntimeError(f"missing path after {tok}")
            repo = argv[i + 1]
            i += 2
        elif tok == "--receipt":
            if i + 1 >= len(argv):
                raise RuntimeError("missing path after --receipt")
            receipt_path = argv[i + 1]
            i += 2
        elif tok == "--queue":
            if i + 1 >= len(argv):
                raise RuntimeError("missing path after --queue")
            queue_path = argv[i + 1]
            i += 2
        elif tok == "--require-gate":
            if i + 1 >= len(argv):
                raise RuntimeError("missing gate id after --require-gate")
            req_gates.append(argv[i + 1])
            i += 2
        elif tok == "--scope":
            if i + 1 >= len(argv):
                raise RuntimeError("missing relative path after --scope")
            scopes.append(argv[i + 1])
            i += 2
        elif tok == "--task-id":
            if i + 1 >= len(argv) or not argv[i + 1].strip():
                raise RuntimeError("missing or empty id after --task-id")
            exp_task_id = argv[i + 1].strip()
            i += 2
        elif tok == "--spec-revision":
            if i + 1 >= len(argv) or not argv[i + 1].strip():
                raise RuntimeError("missing or empty value after --spec-revision")
            exp_spec_rev = argv[i + 1].strip()
            i += 2
        elif tok == "--max-steps":
            if i + 1 >= len(argv):
                raise RuntimeError("missing integer after --max-steps")
            try:
                max_steps = int(argv[i + 1])
            except ValueError as exc:
                raise RuntimeError(f"invalid --max-steps: {argv[i + 1]!r}") from exc
            if max_steps < 1:
                raise RuntimeError(f"--max-steps must be >= 1, got {max_steps}")
            i += 2
        elif tok == "--enforce-receipt":
            enforce_receipt = True
            i += 1
        elif tok == "--worktree":
            include_worktree = True
            i += 1
        else:
            diff_args.append(tok)
            i += 1
    return (
        repo, include_worktree, receipt_path, queue_path, tuple(req_gates), tuple(scopes),
        enforce_receipt, exp_task_id, exp_spec_rev, max_steps, diff_args,
    )


def _run_selftest() -> int:
    sup = _scan_patch_suppressions("+++ b/src/a.ts\n+it.todo('skip edge')\n+try { x() } catch (e) {\n+}\n")
    if len(sup) < 2:
        raise RuntimeError(f"selftest suppression scan missed hits: {sup}")
    with tempfile.TemporaryDirectory(prefix="triage_st_") as td:
        rp = Path(td) / "r.json"
        rp.write_text(json.dumps({
            "task_id": "t1", "head_sha": "a" * 40, "tree_sha": "b" * 40,
            "human_takeover": "true",
            "checks": [{"id": "g", "cmd": "pytest", "status": "passed", "exit_code": 0, "tests_ran": 1, "tests_skipped": 0}],
        }), encoding="utf-8")
        st_bad, iss_bad = _verify_receipt(str(rp), "b" * 40, ("g",), "a" * 40)
        if st_bad != "stale_or_invalid" or "invalid_human_takeover" not in iss_bad or "invalid_env_fingerprint" not in iss_bad:
            raise RuntimeError(f"selftest receipt schema missed issues: {iss_bad}")
    for hp in ("packages/svelte/CLAUDE.local.md", ".github/copilot-instructions.md", "packages/svelte/.cursor/mcp.json", "packages/svelte/.env.production"):
        if not _is_high_risk_path(hp):
            raise RuntimeError(f"selftest missed high-risk path: {hp}")
    if _is_high_risk_path("packages/svelte/.env.example"):
        raise RuntimeError("selftest false-flagged .env.example")
    with tempfile.TemporaryDirectory(prefix="triage_ig_") as td2:
        rp2 = Path(td2).resolve() / "repo"
        (rp2 / "sub").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=rp2, check=True, timeout=60)
        subprocess.run(["git", "config", "user.name", "T"], cwd=rp2, check=True, timeout=60)
        subprocess.run(["git", "config", "user.email", "42+t@users.noreply.github.com"], cwd=rp2, check=True, timeout=60)
        (rp2 / ".gitignore").write_text("CLAUDE.local.md\n", encoding="utf-8")
        subprocess.run(["git", "add", ".gitignore"], cwd=rp2, check=True, timeout=60)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=rp2, check=True, timeout=60)
        (rp2 / "sub/CLAUDE.local.md").write_text("local\n", encoding="utf-8")
        rep_ig = analyze_diff(repo=str(rp2 / "sub"), include_worktree=True)
        if rep_ig.get("review_tier") != "HIGH_HUMAN_SCRUTINY" or "sub/CLAUDE.local.md" not in rep_ig.get("high_risk_surface_files", []):
            raise RuntimeError(f"selftest missed gitignored CLAUDE.local.md: {rep_ig}")
    print(json.dumps({"selftest": "passed", "checks": 4}))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    if "--selftest" in sys.argv[1:]:
        sys.exit(_run_selftest())
    try:
        (
            repo_arg, wt_flag, rec_arg, q_arg, gates_arg, scopes_arg, enf_flag,
            tid_arg, srev_arg, ms_arg, rest,
        ) = _parse_cli(sys.argv[1:])
        report = analyze_diff(
            rest,
            repo=repo_arg,
            include_worktree=wt_flag,
            receipt_path=rec_arg,
            queue_path=q_arg,
            required_gates=gates_arg,
            scopes=scopes_arg,
            expected_task_id=tid_arg,
            expected_spec_revision=srev_arg,
            max_steps=ms_arg,
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if enf_flag and report.get("receipt_status") != "verified":
            sys.exit(1)
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(2)
```

- **使用要点与适用边界**：
  - **高风险信号与收据联动**：脚本把修改/删除/重命名旧测试、触碰鉴权/迁移/AI 控制面目录、新增告警抑制与静默吞异常统一升为 `HIGH_HUMAN_SCRUTINY`；抑制与吞异常涵盖 `# type: ignore`、`# noqa`、`@ts-nocheck`、`pytest.skip`/`self.skipTest`/`test.skip`、空 `except`/`catch` 及 `with contextlib.suppress(...)`。搭配 `--receipt <path>` 及可选 `--queue`/`--require-gate` 时，与 [06 §Stop Hook](06-hooks-and-guardrails.md) 和 [20 §7.3 波次运行器](20-codex-long-horizon.md#73-可直接运行的参考实现unattended_wave_runnerpy跨平台加固版) 共享工作树哈希排除口径，拒绝空 `checks` 或缺必需门禁的收据。
  - **适用边界**：适合尚无 Semgrep/CodeQL/Danger 门禁的 Python/JS/TS 仓库在本地 `--cached`、隔离 Worktree 或 CI 中做亚秒级评审分流；跨多行 `/* ... */` 块注释或 Go/Java/Rust 专属吞错语法需交对应语言 AST 工具检查。
- **依据**：
  - 早期单仓／双仓与控制面对齐：[评审风险分流实测](research/2026-12-12-review-diff-risk-scorer-trial.md)、[跨指引工作树交接实测](research/2026-12-12-cross-guide-worktree-handoff-trial.md)、[Stop 收据与评审串联实测](research/2026-12-12-stop-hook-receipt-review-handoff-trial.md)、[抑制绕过双仓实测](research/2026-12-13-review-triage-suppression-bypass-oss-trial.md)、[控制面对齐实测](research/2026-12-13-control-plane-guard-review-parity-oss-trial.md)、[五模块双仓实测](research/2026-12-17-codex-hooks-trust-worktree-and-control-plane-parity-trial.md)；
  - 三仓与早期五仓复验：[三仓实测](research/2026-12-17-stop-receipt-review-and-ab-eval-oss-trial.md)、[内联脚本五仓实测](research/2026-12-18-inline-guide-monorepo-control-plane-tree-receipt-and-sfc-oss-trial.md)、[Monorepo 收据与无 jq 分页五仓实测](research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)；
  - 子包与全链路契约复验：[子包分流五仓实测](research/2026-12-18-monorepo-nested-governance-stop-handover-and-triage-oss-trial.md)、[全链路控制面摘要五仓实测](research/2026-12-18-receipt-control-plane-parity-relay-snapshot-and-gemini-monorepo-oss-trial.md)及[治理软链与评审契约五仓实测](research/2026-12-19-governance-link-parity-tap-loops-regex-lexer-and-triage-contract-oss-trial.md)；核实 2026-12-17。

### 语法与单测通过不等于安全可合入：Diff 级 CWE 拦截门禁

**AI 生成代码即使语法与单测 100% 通过，仍约有近四成概率携带已知 CWE 漏洞，必须把 Diff 级安全门禁前置到人工评审之前。** Veracode Fall 2026（18 款模型 × 4 语言）显示平均安全通过率仅 **62%**（榜首模型 **73%**，Java 仅 **31.00%**），且**中档模型（60%）+ 自动扫描**优于最贵模型裸跑；公开 GitHub CodeQL 扫描（arXiv:2510.26103，7,703 份 AI 文件）中动态语言漏洞率依次为 **Python（16.18%–18.50%）> JS（8.66%–8.99%）> TS（2.50%–7.14%）**。

- **Diff 级前置拦截准则**：提交/PR 阶段对新增行运行 [`check_ai_cwe_diff_gate.py`](../experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py)（`scan-git origin/main..HEAD --repo-root .` 或 `scan-diff <patch>`），阻断 Python/JS/TS 与 `.svelte`/`.vue` SFC（动态 `{@html}` / `v-html` + 行号对齐 `<script lang="ts">`）的 `CWE-89`/`78`/`327`/`80`/`117`/`502` 六类漏洞，默认放行多参数结构化日志、`DOMPurify.sanitize`、位置 `SafeLoader` 与非安全媒体/ETag MD5。
- **何时升级全污点 SAST 与未验证边界**：已有 Semgrep/CodeQL PR 门禁直接复用；无门禁中小仓先用本脚本（`32/32` 双模式自测）或 **Semgrep CE/Opengrep**（~10s）拦单文件新增行，跨函数/跨文件数据流须在 CI 叠加 **CodeQL** 或 **Bandit**。他仓采用 = `0`；跨文件污点、商业 SAST/DAST 与盲评标**「未验证 / 未评」**。明细见[CWE 核查](research/2026-12-12-ai-code-cwe-density-and-diff-security-gate-audit.md)、[开源重放](research/2026-12-12-cwe-diff-gate-real-oss-replay.md)、[三仓实测](research/2026-12-17-cwe-test-mutation-and-delivery-telemetry-oss-trial.md)与[SFC 四仓实测](research/2026-12-18-playwright-matrix-svelte-cwe-and-ts-arch-oss-trial.md)。

**依据**：
- 外部基准与规则：[Veracode Fall 2026（2026-10-29）](https://www.veracode.com/blog/fall-2026-genai-code-security/)、[Java Problem（2026-11-12）](https://www.veracode.com/blog/ai-code-security-java-problem/)、[Security Token Furnace（2026-12-01）](https://www.veracode.com/blog/ai-coding-roi-security-token-furnace/)、[arXiv:2510.26103](https://arxiv.org/abs/2510.26103)、[Bandit B324](https://bandit.readthedocs.io/en/latest/plugins/b324_hashlib.html)、[Semgrep Taint](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview)、[AppSec Santa（2026-06-10）](https://appsecsanta.com/sast-tools/semgrep-vs-codeql)（核实 2026-12-12）；
- 本仓重放与他仓隔离实测：[20 份开源源码重放](research/2026-12-12-cwe-diff-gate-real-oss-replay.md)、[三仓八模块实测](research/2026-12-17-cwe-test-mutation-and-delivery-telemetry-oss-trial.md)、[SFC 与多参数日志四仓实测](research/2026-12-18-playwright-matrix-svelte-cwe-and-ts-arch-oss-trial.md)（核实 2026-12-18）。

### AI 生成测试的「覆盖率幻觉」：断言强度审计与增量变异测试门禁

**✅ 切勿把 AI 补齐的高行覆盖率等同于回归保护；先用 PR Diff 静态坏味审计清掉空心/过度 Mock 测试，再对核心业务逻辑增量运行变异测试。** [Tian Pan（2026-05-17）](https://tianpan.co/blog/2026/05/17/test-agent-wrote-that-tests-nothing) 指出 AI 单测易出现过度 Mock（Agent **36%** vs 人类 **26%**）、Happy-Path 偏置与「断言洗白」；[Meta ACH（arXiv:2501.12862）](https://arxiv.org/abs/2501.12862) 实证先造变异体再写测试可达 **73%** 采纳率；但依 [arXiv:2607.22880v1](https://arxiv.org/html/2607.22880v1)，**若当前被测代码本身含 Bug，基于该代码生成的测试只会高分锁死 Bug**，此时须靠独立规格暴露缺陷。

- **决策门槛**：简单胶水代码核行覆盖率即可；计费、权限、状态机与解析器的新增测试，先在 **PR Diff 增量范围**跑 [`check_ai_test_mutation_gate.py`](../experiments/ai-test-mutation-and-tautology-gate/README.md)。支持 `audit-git origin/main..HEAD` 或目录级 `audit-tests`，覆盖 Python 与 `node:test`/Vitest/Jest 嵌套断言；纯逻辑模块可用 `mutate-files` 验 Python 或 Node `v22.6+` TS 变异分。大型生产仓按改动范围启用 `mutmut` / `Stryker` / `PIT`（目标 `>= 80%`）。
- **未验证边界**：他仓真实 CI 采用为 `0`；全仓商业 CI 变异耗时、等价变异体排障成本与独立盲评均**未验证 / 未评**，明细见[覆盖率幻觉调研](research/2026-12-12-ai-test-mutation-and-tautology-gate-audit.md)、[Python 校准](research/2026-12-12-test-mutation-gate-real-oss-replay.md)与[JS/TS 四仓实测](research/2026-12-18-brownfield-ts-mutation-and-delivery-telemetry-oss-trial.md)。

**依据**： [Tian Pan（2026-05-17）](https://tianpan.co/blog/2026/05/17/test-agent-wrote-that-tests-nothing)、[Meta ACH（arXiv:2501.12862）](https://arxiv.org/abs/2501.12862)、[arXiv:2607.22880v1（2026-07-24）](https://arxiv.org/html/2607.22880v1)、[CircleCI（2026-06-25）](https://circleci.com/blog/what-is-mutation-testing/)、[Spec Kitty mutmut 实操（2026-09-30）](https://docs.spec-kitty.ai/development/testing/run-mutation-tests/)、[TestJack（arXiv:2610.10619）](https://arxiv.org/pdf/2610.10619)、[本仓真实开源重放实测](research/2026-12-12-test-mutation-gate-real-oss-replay.md)与[三仓八模块实测](research/2026-12-17-cwe-test-mutation-and-delivery-telemetry-oss-trial.md)（核实 2026-12-12）。

### LLM-as-a-Judge 迎合偏差与位置偏差：预埋缺陷校准、顺序互换与少数票否决

**✅ 切勿仅凭总准确率或多数投票就把 LLM-as-a-Judge 接入 PR 阻断门禁；先用预埋缺陷金标验出 `TNR` 塌缩，成对比较强制 A/B vs B/A 互换，缺陷拦截优先评估少数票否决（Minority-Veto）。** [Beyond Consensus（arXiv:2510.11822v2）](https://arxiv.org/abs/2510.11822) 评测 366 份 Python 反馈发现评审员对合格代码 `TPR > 96%`、对缺陷代码却 **`TNR < 25%`**，多数投票仍被共享迎合偏差拖垮，而少数票否决配少量真值校准可将最大绝对误差压至 **`1.2%`**；[Judging the Judges](https://aclanthology.org/2025.ijcnlp-long.18/) 与 [Bias in the Loop（arXiv:2604.16790）](https://arxiv.org/abs/2604.16790) 亦实证候选接近时位置翻转显著且易受提示线索干扰。

- **工程门槛**：低风险风格建议可单评审员非阻断运行；涉及合并准入或 A/B 选型时，先在预埋缺陷集校验 `TNR >= 60%`（缺票率 `<= 20%`）、在 A/B vs B/A 互换集校验 `position_consistency >= 85%`（平局率 `<= 50%`），并把“缺确定性证据回执即硬否决”挡在 LLM 裁决之前。参考脚本 [`calibrate_llm_judge.py`](../experiments/llm-judge-bias-calibrator/README.md) 支持 `.jsonl` 与 `universal_blind_eval` `.json` 回执。
- **证据层级与未验证边界**：对本仓 150 份真实历史盲评回执的回放证实，单点盲审中裸 LLM 对缺陷样本的 `TNR` 仅 `18.18%`（`27/33` 次误放行均靠确定性证据门禁拦截），97 对换序比较的一致性为 `91.75%`。明细见[十四模块实测](research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)与[偏差核查](research/2026-12-12-llm-judge-bias-and-minority-veto-audit.md)；**他仓采用 = `0`、独立盲评未评**，在线多模型 API 盲评成本与工业 PR 流人工工时标**「未验证」**。核实 2026-12-12。

### AI 编程架构腐蚀与克隆膨胀：层级白名单、Tarjan 环检测与归一化 AST 克隆门禁

**✅ 单次 diff 看似整洁不代表系统架构健康；多轮 AI 迭代必须接入确定性架构适应度门禁，拦截跨层非法导入、循环依赖、改名逻辑克隆与圈复杂度陡增。** [Debt Behind the AI Boom（arXiv:2603.28592v3）](https://arxiv.org/abs/2603.28592) 对 6,299 个 GitHub 仓库的 302.6k 次 AI 归属提交做提交前后静态对比，检出 484,366 例问题，其中 **89.3%** 为代码坏味、各助手 **7.5%–14.8%** 的提交引入至少一项问题，且 **22.7%** 在仓库最新版本依然存活。[arXiv:2610.30916v1（2026-10-22）](https://arxiv.org/html/2610.30916v1) 解释了根因：生成式模型局部推理，每次 diff 单独成立，却会在跨需求迭代中静默侵蚀既有架构边界。

- **工程门槛**：① 用 JSON 白名单锁死跨层导入方向（兼容 Python 模块与 Monorepo `package.json` `@scope/pkg` 子包，剥离 JSDoc 注释并忽略 `import type`），CI 用 Tarjan SCC 强制 **0 新增循环依赖**（`0` 源文件默认失败关闭）；② 对非平凡函数（节点 `>= 20` 且语句 `>= 5`）做参数/局部变量归一化哈希，拦截改名克隆；③ 新增函数默认 `CC <= 15`（React/Vue 包装 Hook 回调独立计 `CC`），遗留函数按 `scan-diff`（CRLF/LF 归一化）强制“只降不升”。已有 `import-linter`/`ruff`/Sonar 优先复用；Python + JS/TS 零依赖参考见 [`check_arch_drift_and_clones.py`](../experiments/ai-arch-drift-and-clone-gate/README.md)。
- **证据层级与未验证边界**：已完成本仓自测（`31/31` 双模式）、[跨模块试跑](research/2026-12-12-arch-drift-gate-chain-trial.md)、[Python 三仓实测](research/2026-12-17-spec-pbt-arch-drift-and-brownfield-oss-trial.md)及 [TS Monorepo 四仓实测](research/2026-12-18-playwright-matrix-svelte-cwe-and-ts-arch-oss-trial.md)（`xyflow` `369` 份与 `floating-ui` `143` 份 TS/TSX 跨层 `0` 误报）；**他仓采用 = `0`，独立盲评未评**，`tsconfig` 复杂路径别名、长期演进因果与 CI 摩擦标**「未验证」**，详见[核查记录](research/2026-12-12-ai-arch-drift-and-clone-gate-audit.md)（核实 2026-12-18）。

**依据**： [arXiv:2603.28592v3](https://arxiv.org/abs/2603.28592)、[New Relic 2026 State of AI Coding（N=200，厂商自报调研）](https://newrelic.com/sites/default/files/2026-06/New-Relic-2026-AI-Code-Report-06-09-2026.pdf)、[arXiv:2610.30916v1（2026-10-22）](https://arxiv.org/html/2610.30916v1) 与[本仓核查记录](research/2026-12-12-ai-arch-drift-and-clone-gate-audit.md)（核实 2026-12-12）。

## 4. 实践清单

- [ ] 按风险选择 AI 评审；保留独立测试和必要的人工评审，不把“每次都用”当成已证实收益
- [ ] 接收前按原验收和实际消费者判断完成；应修／保留／待证据分开，修后只复验受影响差量
- [ ] 评审重点：重复代码、被吞掉的错误、旧代码是否该改却没改、测试是否真的在测
- [ ] 关键路径可试交叉模型评审并抽查误报与人工成本；若接入 LLM-as-a-Judge 阻断或 A/B 选型，先用 [`calibrate_llm_judge.py`](../experiments/llm-judge-bias-calibrator/README.md) 核验预埋缺陷 `TNR`、换序一致性与确定性证据否决权衡（无他仓采用）
- [ ] 维护一个私有评估集，换模型或大改配置时重跑
- [ ] 对 AI 生成或大幅改写的 PR 新增行先做 CWE 安全扫描，优先复用已有 Semgrep/CodeQL，不以语法或功能单测通过替代安全门禁；[`check_ai_cwe_diff_gate.py`](../experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py) 经他仓公开源码离线重放校准，尚无他仓 CI 采用。
- [ ] 对 AI 批量补写的核心模块单测先清理空心/过度 Mock 断言，并对关键业务增量验证变异杀伤率（`>= 80%`），生产大仓优先 `mutmut`/`Stryker`/`PIT`；[`check_ai_test_mutation_gate.py`](../experiments/ai-test-mutation-and-tautology-gate/README.md) 经他仓公开测试集离线重放校准，尚无他仓 CI 采用。
- [ ] 对多轮 AI 迭代的核心业务仓守住跨层导入方向、0 新增循环依赖、逻辑克隆与圈复杂度棘轮，已有 `import-linter`/Sonar 优先复用；[`check_arch_drift_and_clones.py`](../experiments/ai-arch-drift-and-clone-gate/README.md) 经他仓隔离工作树重放校准，尚无他仓 CI 采用。
- [ ] 配置有冲突或上下文负担时，先检查实际加载内容；Claude Code 可用时用 `/doctor prompt-audit` 找过时／冲突指令，用 `/skill-doctor` 查看调用与上下文成本。它们不能证明效果，少用也不是删除依据；不为这项检查默认安装额外 linter。命令版本与连接限制见依据行

**依据**： `/doctor prompt-audit`、`/skill-doctor` 的命令版本与连接范围 [范围核对](research/2026-10-12-baml-and-review.md#配置诊断插件评估与第三方集成的范围)；核实 2026-10-24。

## 来源

以下为正文引用的原始来源与延伸阅读；各节依据行已给出对应核实日期与采用边界。

- [AI 生成代码 CWE 漏洞密度与 Diff 安全门禁核查记录](research/2026-12-12-ai-code-cwe-density-and-diff-security-gate-audit.md)
- [AI 生成测试「覆盖率幻觉 / 空心断言」与离线变异测试门禁调研](research/2026-12-12-ai-test-mutation-and-tautology-gate-audit.md)
- [R38 AI 单测坏味与变异门禁的真实开源测试集误报率实测与规则纠偏](research/2026-12-12-test-mutation-gate-real-oss-replay.md)
- [LLM-as-a-Judge 代码评审「迎合偏差与位置偏差」核查与离线校准](research/2026-12-12-llm-judge-bias-and-minority-veto-audit.md)
- [AI 编程架构腐蚀、克隆膨胀与离线 AST 边界门禁核查](research/2026-12-12-ai-arch-drift-and-clone-gate-audit.md)
- [Faros AI：The Acceleration Whiplash](https://www.faros.ai/research/ai-acceleration-whiplash)（厂商报告页）；[十项详解](https://www.faros.ai/blog/ai-acceleration-whiplash-takeaways)，口径与缺口见[核查附注](research/2026-10-12-baml-and-review.md#faros公开指标的口径补核)
- [HumanLayer：Why Software Factories Fail](https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md)
- [GitClear：The Maintainability Gap（2026）](https://www.gitclear.com/the_ai_code_quality_maintainability_gap)（一手：公开摘要与报告图页；完整 PDF 未取得）
- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [Agent Skills：Evaluating skills](https://github.com/agentskills/agentskills/blob/main/docs/skill-creation/evaluating-skills.mdx)
- [Code Review for Claude Code](https://claude.com/blog/code-review)（2026-03，内部数据）、[How Anthropic secures its AI-native SDLC](https://claude.com/blog/how-anthropic-secures-its-ai-native-software-development-lifecycle)（组织实践）；[Intercom 审批原文](https://www.intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe)
- [Claude Code：Code review](https://code.claude.com/docs/en/code-review)、[Ultrareview](https://code.claude.com/docs/en/ultrareview)、[Plugin evals](https://code.claude.com/docs/en/plugin-evals)
- [Cursor Bugbot 当前计费](https://cursor.com/docs/bugbot#pricing)、[Security Agents](https://cursor.com/docs/security-agents)、[Rollouts](https://cursor.com/docs/rollouts)
