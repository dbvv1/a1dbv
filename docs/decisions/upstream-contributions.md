# AI 辅助补丁怎样交给开源项目

**🟡 让 Agent 做复现、实现和检查，由贡献者理解改动、按目标项目规则投稿并回应评审。** 先确认项目接受什么，再围绕一个真实问题交付可复现、可审查的小补丁；不要先生成一批代码，再找维护者接收。适合使用 Codex、Claude Code 等工具、准备向开源项目贡献的开发者。

## 起手：先确定这次贡献的下一步

把下面这段交给 Agent，填入目标仓库和真实问题：

```text
为 [仓库] 的 [issue／真实问题] 判断并准备下一步；已有材料为 [分支／补丁／测试结果]。
先读当前 CONTRIBUTING、AGENTS、AI 政策和 issue／PR 模板；文件不存在就沿 README 找等价入口。
确认项目是否接这类贡献、AI 使用与披露要求、谁须本人写或提交、是否需要先讨论／批准。
查 issue 最新讨论、关联 PR 与当前目标分支，按行为而非文件名判断问题是否已解决。
返回一个具体下一步及原文依据：实现、补验证、协调重叠、本人处理准入，或收起重复补丁。
若可以实现，列出最小复现、改动范围、项目现有检查命令；不要创建 issue／PR 或签协议。
规则沉默或访问失败就保留未知，不把它补成允许。
```

这段提示只授权调查与准备，不授权外发。符合项目 AI 使用政策、平台允许且没有“必须本人写／提交”的要求时，可由已获授权的 Agent 执行普通沟通；签署协议和项目明确保留给本人的步骤仍交本人。不要把暂未授权外发误读成项目禁止 AI。

## 按项目的门槛选路

| 现在遇到的情况 | 下一步 | 怎样知道这一步完成 |
|---|---|---|
| 接受这类修复，允许直接提 PR | 复现问题，做单一目的补丁，补回归并运行项目要求的检查 | 能说明失败输入、修复行为和检查结果，diff 没有无关变化 |
| 要求先讨论／批准方案，或 issue 到 `Ready` 才可实现 | 沿现有 issue／discussion 取得所需决定 | 对应方案或任务状态满足规则；open、标签和 bot 回复不能代替批准 |
| 投稿资格随作者或邀请变化 | 从可信上游同一提交读规则和凭证名单，核实际投稿账号、邀请与名额 | 区分可以投稿与免分流；不采用候选分支里的规则或名单 |
| 不接外部代码贡献 | 按项目允许的入口贡献诊断、复现或设计反馈 | 材料补充了缺失证据，而不是另一份被禁止的代码投稿 |
| 要求本人写、签 CLA／DCO 或完成准入 | Agent 只整理允许的事实材料，本人完成专属步骤 | 规则要求的本人行动确已完成；不把 AI 草稿换署名当成本人写作 |
| 已有同题修复或提案 | 用原失败输入验上游实现；任务面向发布版时，装实际发行物再复验 | 通过就收起重复补丁；仍失败才协调剩余差量。区分提案、合入和发布 |
| 已投稿，收到新评审或旧线程还开着 | 先按[评审三个入口及实际处置](../09-review-and-quality.md#pr-feedback-disposition)核当前 head、已有补丁及待验项，只处理仍成立的问题 | 代码修正有当前行为依据；不改则有契约依据；维护准入另行判断，不以线程标志或已回复充当验收 |
| 工具发出失败或结果未知 | 先查远端是否已生效；明确拒绝只停该动作 | 分清“没发出”“已创建”“维护者拒收”，不重复投稿或绕权限 |

## 从主流 AI coding 项目借用什么

**先读贡献入口，再分配 Agent 工作，不为所有项目套同一个审批流程。** OpenAI Codex 接受问题复现、根因和设计讨论，但不接受外部代码贡献；Goose 的普通外部 PR 要对应看板 `Ready` issue，允许 AI 辅助代码，而 issue 须贡献者自己写。这两条会直接改变“让 Agent 去修”之前应做的事。

**项目允许小修直投，就把时间花在可审查的补丁上。** Serena 允许小修直接提 PR，要求认真审查或实际测试 AI 辅助贡献，并有覆盖整个仓库的 CLA。不要额外等一次通用预审批，也不要把“CLA 尚未签”误写成“GitHub 无法创建 PR”；协议是本人决定，技术准备可以独立完成。

**按目标项目规则披露，贡献者仍亲自审查并负责后续。** 要求披露时按指定格式写工具做了什么、自己怎样检查；[Goose 的现行规则](https://github.com/aaif-goose/goose/blob/main/CONTRIBUTING.md#quick-responsible-ai-tips)不要求说明用了 AI，但要求本人审查最终代码。项目保留给本人的写作、签署和声明仍本人完成。2026-11-22 重核 Goose 规则。

来源：项目维护者的固定贡献规则：[Codex](https://github.com/openai/codex/blob/67f0994b532b8740f14b5b738af7b7b2a915b1d6/docs/contributing.md)（核实 2026-10-31）；[Goose](https://github.com/aaif-goose/goose/blob/6ec4e9a2abc0fdb13f8af2676ceaf848a1df716f/CONTRIBUTING.md)及 [AGENTS 的探索例外](https://github.com/aaif-goose/goose/blob/6ec4e9a2abc0fdb13f8af2676ceaf848a1df716f/AGENTS.md#contribution-workflow)、[Serena](https://github.com/oraios/serena/blob/ede329aaf0c824bea75455a2926f01420d7aa620/CONTRIBUTING.md)（核实 2026-10-30）。这些来源支持操作选择，投稿前仍读目标项目最新规则。

**资格按投稿人核，不按项目名一概判断。** [T3 Code 的变更](https://github.com/pingdotgg/t3code/pull/38456)允许名单内的贡献者为未获邀的小功能直接开 PR，最多同时 3 个此类功能 PR，不能跳过评审；普通贡献者仍先走 Ideas，未开放的改动类型不变。按[当前固定贡献规则](https://github.com/pingdotgg/t3code/blob/ccabed086ad47294173769c77d2d44e55bb8bd0d/CONTRIBUTING.md#vouched-features)和[同版本分流规则](https://github.com/pingdotgg/t3code/blob/ccabed086ad47294173769c77d2d44e55bb8bd0d/.agents/skills/contribution-triage/SKILL.md#L41-L61)，`VOUCHED.td` 与 `TRIAGE_EXEMPTIONS.td` 分开核。别拿仓库权限、PR 标签或历史合入替代名单。2026-11-21 只读比对合入前后与现行规则，未投稿。

## 实现到投稿：让 Agent 产出可审材料

1. **先固定失败，再写最小修复。** 用真实输入复现，明确预期输出和兼容契约；让 Agent 解释根因、改动与回归测试的对应关系。沿项目现有测试布局、可选依赖和 Python／OS 矩阵，不把自己机器能跑的脚本直接当上游测试。
2. **核当前分支上的行为，不只看补丁能否合并。** 有旧候选时检查实际 merge-base、目标分支和关联 PR；PR 元数据的 base tip 不是旧分支起点。文本无冲突也要补受影响的跨功能回归。仅获快进授权时，合并上游后补交，不擅自 rebase 或强推已发布历史。
3. **按目标模板写可核的说明。** 一个 PR 说明问题、关键取舍、实际运行的命令／版本／结果及影响使用的风险；长日志按需链接。自己应能解释整个 diff，验证方法见[验证页](verification.md)。已有测试若版本与行为未变可复用；受变动影响的路径要补跑。项目要求完整检查时，定向通过和未选测试不能替代；环境无法执行就列出缺项，保持待验证，不把旧通过记录移作新版证据。
4. **获准后投稿，按仍成立的反馈续做。** 先查同题 PR，避免重复；按上表核三类反馈和当前代码。准入问题解决准入，真实缺陷按原触发条件修正并复验。等待 CI 或评审用已有通知，接到事件先回读当前状态；[原生事件入口的限制](../research/frontier/coordination.md#pr-event-wake)见知识模块。接收 PR、合并和后续维护是不同结果。

**提交 PR 或跟进久置分支前，先跑一遍无损预检（不污染当前工作树与索引）：**

```bash
# 1. 拉取上游最新目标分支并检查空白字符 / 改动文件范围
git fetch upstream main
git diff --check upstream/main...HEAD
git diff --stat upstream/main...HEAD

# 2. 不动当前工作树，直接用 git merge-tree 探测与最新上游是否存在文本冲突（退出码 0=无冲突，1=有冲突并列出文件）
git merge-tree --write-tree --name-only --no-messages upstream/main HEAD
```

注意：`git merge-tree` 退出 `0` 仅表示 Git 文本合并无冲突，不代表合并后编译或行为通过；退出 `1` 时首行输出合成树对象，其后列出冲突路径（需查看冲突细节时去掉 `--no-messages`）。

[Memos #6502](https://github.com/usememos/memos/pull/6502) 在旧基线 `0bfa31e8` 上试合并退出 0；换到[固定上游 `f4c95eff`](https://github.com/usememos/memos/commit/f4c95effd686395cb4f6f3230a816ad5a1b40475) 与[同一候选 `00d21706`](https://github.com/dbvv1/memos/commit/00d217067504e2b912bfd418199eef69d23a3c6a) 后，Git 2.56.1 的 `--quiet` 仍退出 0；非静默命令退出 1，列出的 48 个冲突路径与临时树实际合并完全一致。此案不用静默状态代替冲突清单。2026-11-22 云端实跑，参照 [Git 手册](https://git-scm.com/docs/git-merge-tree#_exit_status)；未更新该 PR，也未续跑产品 QA。

**批量试合并不要沿用单对退出码。** 一次只检查一对时用上方命令；需要 `--stdin` 才按每对读取 NUL 分隔的状态字段（`0` 冲突、`1` 干净），进程退出 0 只代表批处理完成。Git 2.56.1 本仓临时夹具一对冲突、一对干净，交换顺序后仍均退出 0，各对状态始终跟着对应输入；单对的简单内容冲突则两种命令都退出 1，不把 Memos 的 `--quiet` 表现外推到所有冲突。依据：[Git 批量输出与退出码](https://git-scm.com/docs/git-merge-tree#OUTPUT)，2026-11-24 Linux 实跑合成仓。

上述做法中的准入不是形式要求：Goose 的 [#11322](https://github.com/aaif-goose/goose/pull/11322) 曾因缺 `Ready` issue 关闭，作者补充后重开并合并（[实际反馈、补丁与准入的区别](../09-review-and-quality.md#pr-feedback-disposition)）；[Windows 安装器讨论](https://github.com/aaif-goose/goose/issues/11987#issuecomment-6029897376)还明确要求后续维护承诺。这些是维护者实际接收决定，不是“多跑一次测试就会放行”。来源核读 2026-10-30。

<a id="upstream-fixed-same-behavior"></a>

**上游换了实现，用原失败行为决定是否还需要自己的补丁。** [Codex #41078](https://github.com/openai/codex/issues/41078#issuecomment-5628426271) 的报告者只提交复现和参考分支；[维护者采用不同实现](https://github.com/openai/codex/pull/44400)后，报告者复验主干并收起参考，后来[用正式 Python SDK 0.169.0 验收并关闭](https://github.com/openai/codex/issues/41078#issuecomment-6924918922)。2026-11-22 用独立环境安装该 PyPI 发行包，运行[同版本订阅回归](https://github.com/openai/codex/blob/rust-v0.169.0/sdk/python/tests/test_turn_subscriptions.py)：22/22 通过，覆盖完成通知早于启动响应；只验 SDK 协议的模拟输入，未跑真实服务器或模型。

**任务含发包时，严格区分“PR 合入”“临时仓演练”与“正式包仓可拉取”：**
- **无生产凭据演练**：用临时签名与本地文件仓生成构件，让独立消费者仅从该临时仓解析目标坐标；正式发布必须另核公开包仓（如 Maven Central / npm / PyPI）的精确版本可下载，绝不拿关联 Issue 自动关闭充当已发包。
- **反例核查**：[ui-kotlin PR #282](https://github.com/link-foundation/ui/pull/282) 合入后虽关闭了 Issue 且[临时仓演练 CI](https://github.com/link-foundation/ui/actions/runs/44886109541/job/136791680020)（[workflow 源码](https://github.com/link-foundation/ui/blob/ea2482a3ee5675ce5f6d0a38fb78c7bf054309d4/.github/workflows/kotlin-quality.yml#L256-L284)）全绿，但核查 Maven Central 可见目标 [ui-kotlin 0.1.0 POM](https://repo.maven.apache.org/maven2/io/github/link-foundation/kotlin/ui-kotlin/0.1.0/ui-kotlin-0.1.0.pom) 仍返回 404（同命名空间对照 [links-notation 0.31.8](https://repo.maven.apache.org/maven2/io/github/link-foundation/kotlin/links-notation/0.31.8/links-notation-0.31.8.pom) 为 200），仅能接收打包演练而非正式上架（2026-11-22 核实）。

## 何时不走这条路线

**项目明确不接这类贡献、已有同等修复，或没人能理解和承担后续时，不再向评审队列增加生成代码。** 先交自己的可用产品结果，或按项目允许的方式补充问题证据。`403` 应结合响应判断工具权限，结果未知先回读；明确拒绝不换账号或通道绕过。项目允许投稿不等于工具已有写权限。

早期实验与读者回执见[历史候选记录](https://github.com/dbvv1/a1dbv/blob/f06519e9f980ef1053252e79120e15035a278e1c/docs/decisions/upstream-contributions.md)。
