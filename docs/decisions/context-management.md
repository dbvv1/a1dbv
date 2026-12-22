# 上下文怎么管，会话越聊越笨怎么办

**🟡 同一编码任务正常推进，沿用工具的自动压缩；新任务或纠正后仍反复回到旧方案，保存短检查点再开新会话。** 给 Agent 目标、必须保留的行为和文件／失败测试入口，让它按需找原文，不先贴整仓或安装记忆服务。

这条选择以 Anthropic 长任务团队实践、Claude Code 会话指导和 Cursor 按需取回为主：压缩还是重开应随任务和模型效果调整，不设固定轮数或百分比阈值。依据：[Anthropic 团队实作](https://www.anthropic.com/research/harness-design-long-running-apps)、[Claude 会话引导](https://code.claude.com/docs/en/best-practices#steer-the-session)（核实 2026-10-28）、[Cursor 按需取回](https://cursor.com/blog/improved-token-efficiency)（核实 2026-10-26）。

## 起手：给当前任务，不贴全部历史

```text
在 [项目] 完成 [功能或修复]，保留 [现有行为与禁改范围]。
入口是 [文件／符号／issue]；复现输入与失败结果是 [具体内容]。
先读项目指令，再沿调用和相关测试找必要上下文；缺信息才扩大搜索。
已有补丁先核当前 diff 和已返回结果，只接剩余工作。
按项目检查和真实使用路径验收，交回改动、依据与已验／未验项。
```

## 按症状选路

| 现在遇到什么 | 先做什么 |
|---|---|
| 同题正常推进，只是历史变长 | 保持自动压缩；已有任务记录够用时，不另写交接 |
| 漏约定、引用旧文件或反复全量重读 | 重读权威文件，明确哪条旧要求已被替换；只给下一步所需日志和文件入口 |
| 无关新任务，或已明确替换旧要求、重读权威依据，下一步实际仍走回旧方案 | 保存检查点，用新目标和排除理由开新会话，不用 resume 假装清空 |
| 编码途中只想问一句、不改要求 | 用[原生侧问](#侧问不改变主任务)，需要修改仍回主会话 |
| 压缩报错、断流，无法确认操作是否完成 | 保留工作区和会话，先查 diff、产物及在途结果，再接剩余步骤 |
| 压缩成功，紧接着却继续了旧任务 | 先暂停走错目标的写入或外部动作；重读最新任务或委派原文，核已有产物和在途结果，只接剩余步骤 |
| 自建 Chat Completions Agent 调工具后丢历史 | 核[状态策略](#agents-chat-history)，不要先调压缩阈值 |

## 同题继续：压缩、新开和恢复分开用

下面输入在 **CLI 会话内**，不是 shell；其他客户端以自身 `/` 菜单为准。

| 目的 | Claude Code | Codex CLI |
|---|---|---|
| 看上下文 | `/context` 看分类和加载来源 | `/status` 看上下文／token 信息 |
| 同题手动腾空间（非日常必做） | `/compact 保留目标、最新约束、撤回要求、失败测试、排除理由和下一步` | `/compact`；关键决定或证据尚无记录时，先补下节最短检查点 |
| 开干净会话 | `/clear` | `/new`；`/clear` 也开新聊天并清终端显示 |
| 回旧会话 | `/resume` | `/resume`，或 shell 的 `codex resume` |

新会话不会自动撤销工作区改动；resume 和 fork 带旧历史，不能用来丢掉旧假设。Codex `/recap` 只回顾摘要。全仓迁移、系统审查仍须覆盖任务范围，不把少读文件当目标。

默认自动压缩够用就不调。确曾手改时，Claude Code 支持的版本可用 `/autocompact auto` 恢复自动设置（v2.1.221 起，会保存设置），先核环境变量等覆盖来源；Codex 撤回随意添加的 `model_auto_compact_token_limit`，`model_context_window` 应与实际服务能力一致。

依据：[Claude 命令](https://code.claude.com/docs/en/commands)与[压缩配置](https://code.claude.com/docs/en/model-config#set-the-auto-compact-window)、[Codex 命令](https://learn.chatgpt.com/docs/developer-commands)与[配置](https://learn.chatgpt.com/docs/config-file/config-reference)，核实 2026-10-26。

<a id="跨压缩或新会话检查点保留下一步用得上的内容"></a>

## 跨压缩或新会话：保留下一步需要的事实

复用现有任务记录，短任务直接留消息；不保存密钥和私人对话全文。确需交接时可用 [Claude `/handoff`](../../templates/generic/.claude/skills/handoff/SKILL.md) 或 [Codex 检查点模板](../../templates/codex/.agents/skills/checkpoint-resume/SKILL.md)；不把它们设为同题压缩的前置步骤。

```text
请更新检查点，供下一次继续：
1. 当前目标、完成条件、最新约束、取消或被取代的要求。
2. 仓库、分支、基线 commit（detached HEAD 记短 SHA 与 worktree 路径）；未提交修改及位置（含已暂存与 `-uall` 未跟踪文件）。
3. 关键事实、决定及排除旧方案的理由；可重读的文件／符号／结果入口。
4. 已运行命令、结果与适用版本；失败、未运行分别列明。
5. 在途任务／外部操作的 ID 和状态；未知结果标待查询。
6. 下一步具体动作，以及尚缺输入或授权。
```

恢复时让 Agent **先读检查点与项目指令，核最新约束与撤回项，再核 Git 状态、产物和在途结果**：
- **核工作树与暂存区**：运行 `git rev-parse --short HEAD`、`git status --short --branch -uall`、`git diff --cached --stat` 与 `git diff --stat`（多工作树加 `git worktree list --porcelain`），勿只靠 `git branch --show-current`（detached HEAD 为空）或裸 `git diff --stat`；**撤回旧需求时须同步清理 Git index**，避免已撤回暂存 hunk 被一并提交。
- **判别脏工作树漂移不用 `git stash create`**：对 `HEAD` + `git diff-index --cached --binary HEAD` + `git diff-files --binary` + `git ls-files --others --exclude-standard -z` 文件字节算只读 SHA-256 指纹（Windows 沿用检出时 `core.autocrlf`）；`git stash create` 含秒级时间戳致跨秒 `100%` 误报，无 Git 身份时以 `128` 失败且写悬空对象。
- **完成标准**：旧限制未丢、下一步可定位证据、不重跑未知写入；指定版本的任务须核固定提交正文，不用工作树同名文件代替。

**跨会话检查点 vs 短会话直接纠偏的适用边界**：
- **已决定重开新会话（或刚经历自动压缩）且工作树含未提交改动时**：必须按上述 6 项检查点配合首步 Git 暂存区与未跟踪文件核验——在含已撤回暂存 hunk 与废弃草稿的脏工作树上，自由摘要重开易把已撤回的暂存改动留在 index 中带入提交。
- **短会话内首次明确反转需求且模型尚未回退旧方案时**：直接在当前会话纠偏并同步清理被拒改动与暂存区即可，抢跑重开新会话反而增加约 `2.2×–2.6×` token 开销且无正确性增益。双仓对照与边界（他仓采用 0，367K 原生自动压缩连续多轮恢复与异构 CLI 交接未验证）见[上下文检查点与分层排障双仓实测汇总](../research/2026-12-13-context-and-troubleshooting-paired-trials.md)。

**验任务是否接上，看压缩后的第一个实际动作。** 在同一长会话自然压缩时，把实际读写或执行的检查对照当前任务、已完成的产物和待验项。钩子回执单独核，不用它代替任务续接。Codex Desktop 的两项用户报告分别记录了 GPT-6.2 Astra 回答旧问题、GPT-6.2 Sol 执行旧任务命令；Astra 报告的同二进制新会话对照能跑通钩子并正确接续，但不能挂载原有 Goal。来源：[Astra 用户报告](https://github.com/openai/codex/issues/62764)及[对照](https://github.com/openai/codex/issues/62764#issuecomment-7041060496)、[Sol 用户报告](https://github.com/openai/codex/issues/62761)（2026-11-21 核读，未复跑，不能判定是模型退步）。

路径出现在摘要里，不代表内容已经恢复。Claude 最多重读本会话读过或改过的 5 个文件，最近修改优先，超过 5,000 token 的文件只返回引用路径；普通 `@文件` 受 Read 限额约束。Codex `@` 主要给路径，仍要明确要求读取。不要等自动重读覆盖所有关键文件。

摘要中的“用户批准”也需要真实用户来源；外部材料经过摘要不会获得新权限。已有真实批准不因压缩自动失效。

依据：[Codex 压缩提示](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/prompts/templates/compact/prompt.md)、[Codex 文件入口](https://learn.chatgpt.com/docs/developer-commands#interactive-shortcuts)（核实 2026-10-26）；[Claude 引用](https://code.claude.com/docs/en/common-workflows#reference-files-and-directories)与[重读范围](https://code.claude.com/docs/en/context-window#what-survives-compaction)（复核 2026-11-04）；[授权来源](../03-context-engineering.md#压缩后保留授权来源)；[检查点 Git 恢复实测](../research/2026-12-13-context-checkpoint-git-state-oss-trial.md)与[`stash create` 纠偏](../research/2026-12-13-context-checkpoint-stash-create-pitfall-oss-trial.md)（2026-12-13）。

<a id="编码途中想问一句先选侧问改变要求仍回主线"></a>

## 侧问不改变主任务

| 目的 | 入口及边界 |
|---|---|
| 解释 Claude 已读代码或刚才的决定 | `/btw 为什么保留旧接口？` 只用已有上下文，无工具；本地回答浮层按 `f` 可转为带工具的后台子代理 |
| Cursor 中另查做法并连续追问 | 本地 Agent `/side 只调查替代方案，不修改文件，给出依据与适用条件`；`/btw` 是别名，在主线用 `@` 引入侧聊后明确采用的结论 |
| Codex CLI 中途追问、主线继续 | `/side <问题>`（`/btw` 同入口）；侧聊记录独立、默认临时，关键结论回主线落盘 |
| 撤回要求、改方向或制止错误修改 | 直接纠正执行中的主会话，必要时停止；侧问不是修改主任务的入口 |

**Claude 的侧问不写入主会话，但后续侧问仍会看到最近 20 组侧问。** 如果旧假设来自侧问，在终端用 `/btw` 打开浮层，按 `x` 清空侧问记录后再问；主会话内容仍在，VS Code 面板也不沿用这组终端快捷键。

分开记录不等于只读权限。Cursor 侧聊带父背景，不是干净会话，也不支持 Cloud Agents；云端沿用可用主会话或独立调查入口。Codex 侧聊不能嵌套或在 review 模式启动。

依据：[Claude 侧问](https://code.claude.com/docs/en/interactive-mode#side-questions-with-btw)（2026-11-23 核）；[Cursor 侧聊](https://cursor.com/help/ai-features/side-chats)、[原生入口](https://cursor.com/changelog/side-chat)，核读 2026-11-09。 [Codex 侧聊](https://learn.chatgpt.com/docs/developer-commands#start-a-side-chat-with-side)及 [0.171.0 的保存／临时分支](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/tui/src/app/side.rs#L847-L856)（2026-11-22 核）。

<a id="agents-chat-history"></a>

## 自建 Agent：先选对历史管理方式

**🧪 使用 `OpenAIChatCompletionsModel` 且应用已持有完整历史时，去掉 `conversation_id`、`previous_response_id`，保持 `auto_previous_response_id=False`；下一轮回传 `result.to_input_list()` 加新用户消息。** 不要同时再接自动保存历史的 `session`。

以下两种写法任选其一，放在异步函数内运行，假设 `agent` 已使用 `OpenAIChatCompletionsModel`。

**非流式：等本轮完成，再追加下一条用户消息。**

```python
from agents import Runner

result = await Runner.run(agent, "第一条用户消息")
next_input = result.to_input_list() + [
  {"role": "user", "content": "接着上一轮继续"}
]
result = await Runner.run(agent, next_input)
```

**流式：`run_streamed()` 本身不加 `await`；消费事件直到本轮正常完成，再取历史。**

```python
from agents import Runner

result = Runner.run_streamed(agent, "第一条用户消息")
async for event in result.stream_events():
  pass  # 在这里处理或展示事件，不提前取下一轮历史

next_input = result.to_input_list() + [
  {"role": "user", "content": "接着上一轮继续"}
]
result = Runner.run_streamed(agent, next_input)
async for event in result.stream_events():
  pass
```

最后一段文字出现不等于运行结束，提前取历史可能漏掉仍在处理的工具结果；若停在工具审批，先恢复并完成该轮，不追加新消息。不要只传 `final_output` 或工具结果：历史须保留用户、带 `tool_calls` 的 assistant 和匹配 `tool_call_id` 的 tool 消息。检查实际请求，而不只看最终回复。

流式顺序依据：[官方流式指南](https://openai.github.io/openai-agents-python/streaming/)；固定 SDK `64fbde5` 的[已接收读者验证](../../reader-tests/A-CONTEXT-CHAT-STREAM-READER-20261114-u1.md)覆盖无审批暂停的两轮合成 Chat 请求，不代表真实服务或模型记忆验证。

**适配器忽略服务端参数，不代表 Runner 没裁历史。** 在 SDK `1fc77bbc`，三个设置均可让第二次 Chat 请求只剩工具消息；`strict_feature_validation=True` 能挡两个显式 ID，却不能可靠挡 `auto_previous_response_id`。去掉这些设置是避开该组合，不是 SDK 修复。需要服务端续接时走支持它的 Responses API，按契约传增量，不再叠加完整历史；只在服务端的旧历史也不会自动回到本地。

依据：[OpenAI Agents SDK 官方状态策略](https://github.com/openai/openai-agents-python/blob/1fc77bbc8ac1446690f6ba62dd0d52779bdcf43f/docs/running_agents.md#choose-a-memory-strategy)、[实际故障 #5454](https://github.com/openai/openai-agents-python/issues/5454)、[参数校验源码](https://github.com/openai/openai-agents-python/blob/1fc77bbc8ac1446690f6ba62dd0d52779bdcf43f/src/agents/models/openai_chatcompletions.py#L543-L574)，核实 2026-11-09。

<a id="responses-reasoning-continuity"></a>

### GPT-6.2 Responses：默认追加，不回改已经发过的历史

**保留原顺序回传工具调用和结果；改规则就追加，不把旧消息改成“好像一开始就这样”。** 长期规则放在首条 `developer` 消息，新变化追加一条；只影响本轮的规则用 GPT-6.2 的顶层 `instructions`，API 会放到 `input` 后。旧工具结果有更正时，保留原结果并在后面说明更正。若必须去掉错误或不应保留的内容，就交付干净历史和已核实状态，不能以保住旧推理为由保留它。

**先确认有推理项，再测更正方式。** 在同一轮公开或合成历史的 `output` 中找到要追踪的 `type: reasoning` 项并记下它的 `id`；没有就换一段历史，两组都没报告移除也不能证明保住了推理。开两个后续请求，一个追加更正，一个只改原工具结果，其他条件相同。在 `input_transformations` 中核对该项是否因 `prefix_mismatch` 被移除；缓存 token 和任务验收单独记。跨模型家族或降级也可能移除旧推理，交明确进度与剩余验收。

官方压缩有例外：用 `/responses/compact` 时按说明省略 `instructions`，下次按原顺序回传返回的窗口；历史含换档或输出格式更新时，先[按压缩入口保留和接回配置](../02-models-and-cost.md#同模型换推理档保留缓存前缀)。不要把自制摘要插进旧工具链，再假设后面的推理还可沿用。

依据：[OpenAI 前缀与诊断](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged#auditing-your-integration-for-prefix-changes) · [推理项移除条件](https://developers.openai.com/api/docs/guides/reasoning#reasoning-item-removal-across-requests)，2026-11-21 核读。[GPT-6.2 Sol 外部配对实测](https://kingy.ai/blog/gpt-6-2-sol-prompt-history-coding-test/#how-we-tested-the-two-workflows)，2026-11-22 核读：预试的三轮计划都没产出推理项；改后正式跑 15 对，回改移除 15 次、追加 0 次，两组补丁全部通过。该测试为三道无工具小题，仅验证推理项保留。

**采用回执**：起手提示已用于 [Click 真实 CLI 修复](../../experiments/click-auto-envvar-error/README.md)，Windows PowerShell 5.1 / `uv` 复验前后对照与默认测试通过。检查点方法已由新上下文读者用于[接续 BMAD 迁移修复](../../experiments/bmad-migration-receipt/README.md#接收范围)：基线全过，候选在 `PYTHONUTF8=1` 下仍有 1 项 NTFS 只读 `.memlog.md` 删除边界，缺 `PYTHONUTF8=1` 时报 CP936 解码失败，明细见[个例记录](../research/2026-11-10-context-case-evidence.md)。继续阅读：[常驻指令](instruction-files.md) · [长任务](long-tasks.md)。
