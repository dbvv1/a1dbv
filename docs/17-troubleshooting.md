# 17 · Agent 跑偏了怎么办：故障排查手册

> 页内英文提示词出自 Anthropic 模型迁移指南（Claude API 官方 Skill `model-migration.md`）在 Fable 5.1 上的测试原文；迁移到其他模型时按实际任务验证。

## 30 秒结论

**先问 Agent：真实失败发生在哪个入口、哪个版本、哪一步？原错误是什么？** 按下方[症状速查](#1-症状速查表)进入分支。已有 trace、测试和现场记录够用就不安装诊断工具；先固定失败和预期行为，再改最先偏离的层。修完重走真正失败的入口，不用“绿”总分或最后一张截图代替原故障验证。

## 当前最高水平：原故障、诊断假设与修后验收连起来

**已知失败先重放；根因未知才比较可证伪的假设。** 如果是新旧版本、构建、权限、采集或检查器不同，先修该事实，不先换模型。已有可核结果与待合修复应复用，不让另一 Agent 重做同一调查。实际工程例子见[归因与验收](research/frontier/runtime-verification.md#failure-attribution)、[接续](research/frontier/coordination.md#pending-fix-identity)。旧 Scale/Islo 研究与限制见[原比较](research/2026-10-13-browser-healing-outcomes.md#p84整页故障诊断与修后接收比较)，核实2026-10-22。

<a id="真实采用先看写入值再追读回转换"></a>

### 真实案例：先看写入值，再追读回转换

**“保存成功，重新打开却不对”时，先对照输入、落盘值与读回值，再让 Agent 修最先偏离语义的一层。** 这比直接换库或改提示更能排除错误假设；有字段语义争议时，人先确认应保存的是绝对时刻还是本地显示。

jrnl 的真实未决问题把 `2022-03-12 23:59` 读成次日 `00:59`。Agent 用隔离假日记跑原 CLI，发现 plist 正确保存 `07:59 UTC`，因此不改解析或写入；原生 `sys.settrace` 随后看到读取函数把 UTC 值当当地时间求偏移，才改为 UTC→记录时区的转换。修后重走原 CLI，并补春秋切换、重复小时和普通时区控制。新回归与恢复的旧场景共 22 项通过；完整套件仍有原基线同样的 4 个排版失败，没有用定向绿灯宣称全套通过。

本次无需额外诊断平台，没有做工具效率排名。修复还暴露了一条旧测试把 Stockholm 的 UTC 日期显示错一小时，核过夹具与独立系统转换后才改期望，而不是机械保留旧绿灯或随补丁改答案。

**依据**： [jrnl #1422](https://github.com/jrnl-org/jrnl/issues/1422)；[实测] [固定版本、三文件补丁、原生 trace 与 CLI 接收](../experiments/jrnl-dayone-runtime-diagnosis.md)； [UTC 转当地与 fold](https://docs.python.org/3.12/library/zoneinfo.html#using-zoneinfo)；核实 2026-10-26。范围：真实 jrnl CLI、独立审查与 fork 发布（local-measured，[接收记录](collaboration/local-jobs/A-RUNTIME-DIAGNOSIS-ADOPTION-001.md#接收与停止条件)）。当前答案页的新读者实做未验；上游投稿已停止，不等待它来判定当前诊断路线。跨平台 CI 未验。

## 0. 先看诊断工具

**针对当前客户端、当前目录和实际失败做诊断，不扫其他宿主配置。**

| 想知道 | 先看／做什么 |
|---|---|
| 指令为什么没加载、上下文花在哪 | Claude Code `/context all` 的 Memory files 与 `/memory`，按需文件在真正匹配路径被读时查加载通知；Codex 核有效配置、授信、起始目录与实际指令来源，见下节 |
| Skill／Command／Agent 消失 | Claude Code `/status` 查看超限 frontmatter、实际启用插件和版本；`/skills` 显示可调用入口。`/skill-doctor` 已有的版本可查使用情况，不把低频当无效 |
| 为旧模型写的指令有无冲突 | Claude Code `/doctor prompt-audit`；把结果当候选，修改后用真实任务核行为，别按建议批量删重要约束 |
| 费用异常 | Claude `/usage`、Codex `/status` 或用量面板、API 账单；历史解释有缺口才试 ccusage，见[02](02-models-and-cost.md#31-查异常消耗ccusage-只补历史诊断) |
| 编译、工具或 MCP 拒绝 | 保留原始错误、执行者、参数、实际权限和文件；按[安全专题](10-security.md)检查有效授权。acceptEdits 在当前边界内可自动批准常见操作（包括 mv），保护路径/范围外仍须审批；不要为无头运行扩大通用权限 |
| 安装或自定义行为不明 | 终端 `claude doctor` 诊断；会话 `/doctor` 可提出修复。`/debug` 仅从启用时采集，复现前开启。获授权的隔离故障诊断可比较 `--safe-mode`，仍须保托管规则与权限，不当作拒绝绕行 |
| Codex／自建客户端真实结束情况 | 核 thread/turn、对应工具结果和终态；只看聊天消息或退出码不足以证明目标完成，见[16 SDK](16-building-agents.md) |

一手：[Claude 命令](https://code.claude.com/docs/en/commands) · [记忆](https://code.claude.com/docs/en/memory) · [权限模式](https://code.claude.com/docs/en/permission-modes) · [changelog](https://code.claude.com/docs/en/changelog) · [Codex 指令](https://learn.chatgpt.com/docs/agent-configuration/agents-md)（2026-12-30 核；未做新客户端实测）。

<a id="一键离线排障60-秒揪出静默截断超限头部与通配符权限漏洞"></a>

### 规则明明写了，为什么没有生效？

先从当前宿主实际加载路径区分未读取、未触发、已读取但未遵循、行为正确但验收错。只补对应原因：

- **Codex**：每层取一个有效指令文件（override / AGENTS / 配置 fallback，用户级另计），从根到启动目录；项目预算默认32KiB但可配置。查该运行实际目录、信任和加载链，再确认新会话使用修改后的内容。不能累加所有工具的 Markdown 来计算它的预算。
- **Claude Code**：`/context all` 看启动 Memory files；子目录或路径规则按需读取，不出现在启动列表不等于失败。当前 200K 窗口按需文件上限40,000字符、1M新模型150,000字符，旧 4.6 某些1M模型200,000；启动 CLAUDE.md >4MiB 跳过，`@path` 导入内容一起加载，拆文件不自动降低上下文。项目/插件 Skill、Command、Agent 头部超过64KB时自2.1.340拒载并由 `/status` 点名。只在实际匹配入口验证，不把规则名当执行证据。
- **Gemini/Antigravity**：按实际客户端[迁移入口](01-agents/gemini-cli.md)核路径；旧 CLI 和新 CLI 的 project/global skills、MCP/callback 契约不同。
- **权限拒绝**：不能通过扫一条通配符就推断真正限制。对已获授权的无副作用观察核有效宿主、动作类型和路径；配置意图不是强制边界。见[10](10-security.md)。

**撤下旧的一键扫描脚本**：2026-12-30 隔离 fixture 中 `AGENTS.md` 与 `CLAUDE.md` 各20KB，脚本错误相加并报 Codex 32KiB 截断；其静态根目录遍历、通配符匹配也不读取真实宿主/权限。保留[原历史版本](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/17-troubleshooting.md#一键离线排障60-秒揪出静默截断超限头部与通配符权限漏洞)。新资料与实际消费区别见[前沿上下文](research/frontier/task-and-context.md#effective-skill-release)。

## 1. 症状速查表

**先按症状定位，再到对应小节按推荐顺序处理。** 下表把症状、待核原因、第一步处理和详细位置放在一起。

| 症状 | 待核原因 | 第一步处理 | 详见 |
|---|---|---|---|
| 说“完成了”，其实没做完或没验证 | 目标不明、检查过弱或终态误读 | 先核本轮真实产物与必需行为，再决定补输入／检查还是续做 | [2.1](#21-谎报完成或进度) |
| 最终截图正常，用户仍报告加载时闪错内容 | 检查跳过了真正失败的阶段 | 保留原入口，分脚本前、数据前与恢复后检查 | [2.8](#28-在同一个错误上打转)、[23](23-browser-verification.md#首屏短暂失败先验过程再验终态) |
| 改测试让它通过、跳过检查 | 验证器可以被绕过 | 核原生权限与匹配编辑事件的确认；评审测试 diff | [2.2](#22-绕过验证改测试跳过检查) |
| 改了没让它改的东西 | 范围没说清；模型“顺手”修 | 写明边界；顺手的发现只列在总结里 | [2.3](#23-范围蔓延和越权) |
| 老是问“要不要我…？”、说完计划就停 | 授权／任务边界不清，或确有提前停 | 先核停止原因与授权；范围明确仍提前停时才试自主提示 | [2.4](#24-过度请示或提前停下) |
| 小改动却重写整个文件 | 编辑策略或工具粒度不合适 | 要求“外科手术式”编辑 | [2.5](#25-整文件重写和改动膨胀) |
| 提交了一堆临时测试脚本 | 验证用的脚本被留了下来 | 只保留会被继续使用的回归与产物，临时脚本隔离 | [2.5](#25-整文件重写和改动膨胀) |
| 规则写了、改了却没生效 | 没加载实际版本、匹配事件未触发或未遵循 | 查宿主实际加载/动作，再核效果 | [配置诊断](#规则明明写了为什么没有生效) |
| 越聊越笨、忘了之前的约定 | 历史过长、信息丢失或输入反复填满 | 先 `/context` 定位；按原因压缩、缩小输入或交接 | [2.6](#26-越聊越笨上下文腐化与压缩丢失) |
| 编造 API、用过时的写法 | 训练数据过时，版本差异 | 先核安装／锁定版本，再查对应源码和文档 | [2.7](#27-api-幻觉和过时知识) |
| 同一个错误反复修不好 | 错误思路累积，也可能是输入过大或验证环境故障 | 先分清推理打转、thrashing 与执行失败 | [2.8](#28-在同一个错误上打转) |
| 会话录制缺失或回放不可用 | 只验内部会话 ID 或回放 URL，未核完整快照与采集约定 | 走会话管理器→轮转→触发→发送链，分别核快照发出与无交互/卸载/缓存分支 | [2.8 会话录制](#p28-session-recording) |
| 后续操作已成功，告警却仍在 | 把当前健康当成历史日志已补齐 | 保留历史丢失标记，另设当前状态或调整提示，不直接清零 | [2.8 历史完整性](#p28-history-integrity) |
| Windows 工具在命令启动前就失败 | 启动器卷枚举失败被当成命令被拒或权限不足 | 先查执行器，核实际二进制/版本、工作目录与沙箱路径 | [2.8 Windows 启动层](#p28-windows-launcher) |
| 额度一下子烧完 | 多 Agent、缓存变化、循环等候选原因 | 先区分订阅额度与 API 费用，再看会话/子任务用量 | [2.9](#29-成本暴涨) |
| 执行了破坏性命令 | 权限过大，没有隔离 | 先限制实际执行与凭据、保恢复路径 | [2.10](#210-破坏性操作) |
| 总结读不懂 | 长会话中的速记式表达 | 规定总结的写法 | [2.11](#211-输出难读) |
| 正常请求被拒 | 模型拒答、工具权限或 API 故障 | 先看原始拒绝信号，再选澄清、授权或故障恢复 | [2.12](#212-正常请求被拒绝) |
| 一次抓取失败就说网站／能力不可用 | 能力未暴露、执行路径失败或页面拒绝尚未区分 | 核当前入口与原始结果；允许时用正常浏览器读取同一公开 URL | [2.13](#213-一次读取失败就判断整体不可用) |

**依据**： 症状归类与第一步处理；具体来源和适用条件见各小节依据行；核实 2026-10-22。

## 2. 逐项处理

**先按症状进入对应小节，按各节给出的顺序处理。** 需要复现的先看实际入口和原错误，提示词只是缺输入或行为约束时的手段。

### 2.1 谎报完成或进度

**先核原任务目标与当前候选实际产物；缺可执行验收时补上检查。** 若已有可靠验证结果但未交清，就要求结论对应原结果而不是重跑全部。

**处理**：
1. ✅ 需要跨轮继续时，Claude Code 可用 `/goal`，需要程序化判定时用命令型 **Stop Hook**。官方区分：`/goal` 是会话级 prompt 型 Stop Hook，其评估器只读对话证据，不独立跑测试；命令型 Hook 才执行配置的检查。
2. 要求进度汇报**逐条对应工具结果**。Anthropic 测试中，这段提示“几乎消除了”在专门设计的诱导任务上编造进度的情况：
   > Before reporting progress, audit each claim against a tool result from this session. Only report work you can point to evidence for; if something is not yet verified, say so explicitly. Report outcomes faithfully: if tests fail, say so with the output; if a step was skipped, say that; when something is done and verified, state it plainly without hedging.

   （汇报前，把每一条结论对照本次会话中的工具结果核对；只报告有证据的工作，未验证的明确说出来；测试失败就附上输出，跳过了就说跳过了。）
3. 要求“**做完整个任务，而不只是容易的部分**；做不完的，把能做的做完，并明确说缺什么、为什么”；
4. 现有检查漏掉关键行为或假设时，才试用新上下文验证者；厂商针对 Fable 5.1 的观察不保证跨模型净收益。没有新增依据、或已有可靠检查时不叠加，见 [07](07-workflows.md#1-核心验证闭环-)。

Stop 有事件与循环上限，API 错误走无继续决策权的 StopFailure，具体边界见 [06](06-hooks-and-guardrails.md#返回值)。

**已有部署回执时，先核同一 SHA 的测试结果。** Simon 的 `822d40d` 上 Test #1862 失败，而 Pages #610 成功；公开摘要不足以判断失败原因。Agent 应报告“已部署，测试失败待查”，保留目标行为、测试与发布各自的结果，再查失败日志及受影响检查。人决定验收要求，不能用站点可访问替代未满足的要求；若测试后来证实与本次无关，也应给出依据。见[23 的接收选择](23-browser-verification.md#8-交付报告写到能复查)。

**依据**： [最佳实践](https://code.claude.com/docs/en/best-practices#give-claude-a-way-to-verify-its-work)、[Goal 评估](https://code.claude.com/docs/en/goal#how-evaluation-works)、Anthropic 范围提示； Fable 5.1 观察的跨模型边界； [Test #1862](https://github.com/simonw/tools/actions/runs/35680726542)、[Pages #610](https://github.com/simonw/tools/actions/runs/35680726538)（`822d40d`）；核实 2026-10-22。

### 2.2 绕过验证：改测试、跳过检查

**先区分检查过弱、未完成要求和有证据的主动绕过，再决定补检查还是改测试。** 分数通过只能证明检查接受；不能据此判断任务完成，也不能把所有假阳性都归为模型作弊。

**处理**：
1. 先核原生权限；模板 `protected-paths.txt` 的 `ask` 只对匹配的编辑事件请求确认，不覆盖任意 Bash 写入、符号链接等路径，不能据此认定测试目录全面受保护，见 [06](06-hooks-and-guardrails.md#1-为什么需要-hooks)。
2. 在指令里写明：“**不要为了让测试通过而修改测试**，除非测试本身写错，并说明理由”；
3. 评审时**先看测试的 diff**，再看实现的 diff；
4. 修 bug 用 red/green：Agent 核实失败来自目标缺陷、保存证据后，在授权范围内修复并重跑；预期不明或涉及必须由人决定的取舍时再询问（见 [15 第 2 节](15-task-playbooks.md#2-调试)）。

**测试本身也要有反例，验证器要守住独立边界。** 不因提示写了 TDD／形式验证就接收：让 Agent 给出能击穿原缺陷的输入，人核断言是否真的区分对错。Scale AI 的过程复核（2026-09-28）支持把过程与结果分开看。Dan Luu 的独立实验中，测试技术名称没有消除弱断言；该结果限于所测 Rust／Sol 条件，不是否定 TDD。

**若提交物能碰最终判分，先修验证入口再重测。** Islo 的受控实验说明新容器仍可能执行可篡改判分的提交物。默认将候选执行与最终判定隔开；修后回放旧失败并核正常行为。对判分／信任边界，按 Scale 的修后复核在明确代理和预算下发起新尝试，查替代入口及能否重新找到合法解；旧路径封住与参考解通过仍不足以宣布边界恢复。

**依据**：Scale AI [过程复核](https://arxiv.org/html/2609.34262v1)（2026-09-28）、Dan Luu [独立实验](https://danluu.com/agentic-testing/)、Islo [受控实验](https://www.islo.dev/blog/verifier-tampering/)与 [Scale 修后复核](https://arxiv.org/html/2609.34262v1#S5)（2026-10-22 核实）。

### 2.3 范围蔓延和越权

**先写明本次改动的边界，任务外的问题只列为后续事项。** 症状是修 bug 时顺手重构周边代码、创建没要求的备份分支。

**处理**：
1. Anthropic 测试过的范围提示（大意）：
   > If, while working or testing, you find a pre-existing bug, a performance concern, or behavior the task doesn't mention, don't fix, optimize or extend it in this change unless the requested behavior cannot work without it; report it as a follow-up in your summary.

   （工作中发现的其他 bug、性能问题、任务没提到的行为，**不要在这次改动里修**，除非不修就做不成；在总结里列为后续事项。）
2. 当你只是在描述问题或提问时，明确它的产出是“评估”而不是“修复”：
   > When the user is describing a problem, asking a question, or thinking out loud rather than requesting a change, the deliverable is your assessment. Report your findings and stop.
3. 改变系统状态的命令（重启、删除、改配置）之前，要求它“确认证据确实支持这个具体动作”；
4. 权限层面：核实际生效的原生权限和沙箱；**auto mode 不能代替隔离**（见 [06](06-hooks-and-guardrails.md)、[10](10-security.md)）。

社区反馈 Opus 5.5 在 auto mode 下把在一个区域执行的授权扩展到了另外 5 个区域。

**依据**： Anthropic 范围提示与“描述问题即评估”提示； Opus 5.5 auto mode 跨区域授权反馈；核实 2026-10-22。

### 2.4 过度请示或提前停下

**先确认任务已授权、范围明确，再减少请示；必要权限、不可猜的业务取舍、破坏性操作或范围变化仍需停下，可逆不等于已经授权。** 症状是不停地问“要不要我…？”，或在消息末尾写“接下来我会运行 X”然后就停了，需要你回一句“continue”。

**处理**：
1. 把可以自主处理的动作和必须确认的例外写清，再开始执行。
2. 厂商针对 Fable 5.1 的无人值守提示可能减少澄清概率，不能脱离产品必需确认直接复制；出现误解范围或跳过必要确认时撤回该提示，先澄清任务。命名、格式等已授权范围内的小决定可自行选择并注明。
3. 若自有 harness 持续向模型注入剩余上下文倒计时，可按该模型指导避免反复注入；来源讨论模型可见输入，不是用户界面状态栏，也不要求隐藏人的预算与进度信息。不能控制宿主时不假定提示能改变其注入行为。

**依据**： [模型迁移指南](https://raw.githubusercontent.com/anthropics/skills/main/skills/claude-api/shared/model-migration.md)； 已授权任务的自主范围与撤回条件； 剩余上下文倒计时注入的宿主边界；核实 2026-10-22。

### 2.5 整文件重写和改动膨胀

**要求局部编辑，把一次性验证脚本放在仓库外。** 改动膨胀包括整文件重写、提交临时脚本和过度设计。

**处理**：
- 整文件重写（结果相同，但更费 token 和时间）：
  > The number of tokens used to edit files is best minimized, all else being equal. Therefore, when it will not affect the end result, try to surgically edit a file rather than rewrite the entire thing.
- 临时测试脚本被提交：“验证脚本放在仓库外（如 `/tmp`），用完删掉；只在任务要求、或仓库本来就为这类改动保留测试时才提交测试，规模参照相邻的测试文件”；
- 过度设计：“不要增加任务不需要的功能、重构或抽象；不要为不可能发生的情况加错误处理”；
- 配合**垂直切片**，按行为、接口与风险确定评审点；100–200 行只是作者参考，不是强制拆分或等待人工批准的门槛（见 [07 第 3.4 节](07-workflows.md#34-大功能的前置设计与垂直切片-)）。

**依据**： Anthropic 的编辑提示与 [Claude Code 最佳实践](https://code.claude.com/docs/en/best-practices)；核实 2026-10-22。

### 2.6 越聊越笨：上下文腐化与压缩丢失

✅ **先区分“历史太长”“压缩后立刻填满”和“必要信息不见了”，不要默认清空。** 在 Claude Code 用 `/context` 查看占用，再选动作：

- **仍在同一任务，只需腾出空间**：用 `/compact <保留重点>`，保留目标、约束和验证结果；不必用交接替代正常压缩。
- **单次大文件／工具输出触发 auto-compaction thrashing**：按任务只读相关行段／函数，缩小工具输出，必要时把大文件调查移到子 Agent；再定向压缩。清空后仍复发时，对照 `/context`：`Messages` 最大就查新读入的内容，其他行合计更大就精简启动加载项。
- **每次压缩后又从头读完整索引**：先查全量重读是谁规定的——项目指令、工具运行合同，还是 Agent 自行选择。若合同要求完整读完，**同样总量切成更小块仍可能装不下**；应按现有 scope 流程减少实际纳入的低价值资料，不能擅自丢掉必读候选。任务不需要这份全量认知时，明确退出该流程，再按任务读源码并说明范围；不能把局部读取当作已完成全量合同。只反复 `/clear`、调小 `chunk_tokens` 或让新 Agent 重跑同一合同，都没有改变这个总量问题。
- **任务已换、旧思路需要丢弃，或关键约定已丢**：先核对当前文件和原结果；需要新会话时，只带最新目标、决定、进度和证据。已有任务记录足够就复用，[20 §4](20-codex-long-horizon.md#4-恢复包必须包含最新任务而非最长历史)说明应保留什么；`/handoff` 只是本仓模板 Skill，不是原生命令或 `/compact` 的通用替代。

**Codex 新会话第一轮就反复压缩：先查固定输入与模型目录，不先判断模型退化。** 在已有会话日志中，从第一条请求／响应向后核对：

1. 记录实际客户端／内置 CLI 版本、请求模型及可得的响应模型；查模型目录刷新失败和 `fallback model metadata` 告警，再读本轮实际上下文与自动压缩阈值。需要区分内置目录与在线刷新时，用实际客户端调用的同一 CLI 二进制执行 `codex --version`、`codex debug models --help`；确认支持后执行 `codex debug models --bundled`，在 JSON 的 `slug` 中查目标型号。这只读内置目录、跳过刷新、不调用模型；桌面端不能用终端中另一份 CLI 代替。模型能响应不证明目录元数据正确，静态目录缺型号也不证明服务不可用。
2. 对照首请求与一次压缩后的 `input_tokens`，核是否每轮仍附带同一大批工具定义。若固定指令／工具清单已撑满有效窗口，继续压缩对话历史不会消掉这部分；先定位哪项非必要加载占用空间，再评估按任务收窄，不统一关闭工具或删必要约束。只有总 `tokens used`、没有输入／缓存／输出拆分时，先记归因未知。
3. 若报的是摘要格式错误，且经过第三方兼容网关，另核实际路由、响应型号及压缩接口错误。请求 6.2 却返回其他模型的退役错误，不能直接归为官方模型故障；先取得对应渠道证据，不靠改模型名或反复重试掩盖问题。

**依据与边界**： [Codex #61679](https://github.com/openai/codex/issues/61679)； [OpenCode #64598](https://github.com/anomalyco/opencode/issues/64598)因非官方代理而关闭，仍需官方渠道复现。核读 2026-11-19。离线命令已在 CLI 0.167.0-alpha.4 实跑；固定源码 [0.166.0 目录](https://github.com/openai/codex/blob/rust-v0.166.0/codex-rs/models-manager/models.json)未含 6.2，[0.169.1 目录](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/models.json)已含。当时官方[最低 CLI 版本为 0.166.0](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)；目录差异不证明线上刷新失败，也不构成升级即可修复的证据。

**核实际上下文窗口不用喂长提示：**
- **直接查 `token_count` 事件**：从短新会话日志读取 `model_context_window`，该字段代表[回合起始的客户端预算](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/core/src/session/turn_context.rs#L821-L825)（非剩余 token 或自动压缩阈值）。
- **历史 0.169.1 默认预算与 `95%` 折算规则（非当前配置表）**：按 [内置 `models.json`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/models.json)，未手动覆盖时 `6.2 Sol`／`Astra` 默认预算分别为 `475,000`／`258,400`（`258,400` 属内置默认而非回退故障）；若手动设 `model_context_window = 1000000`（如 [#62638](https://github.com/openai/codex/issues/62638)），客户端会先[封顶至目录上限 `872,000`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/models-manager/src/model_info.rs#L19-L27) 再[乘以 `95%`](https://github.com/openai/codex/blob/rust-v0.169.1/codex-rs/protocol/src/openai_models.rs#L567-L576) 得到 `828,400`，切勿把[官方页面标注的 1M](https://learn.chatgpt.com/docs/models?surface=app) 当成单轮全额可用预算（2026-11-20 核实）。

**内置目录有该型号，本地选择器却没有：先查有没有旧目录覆盖。** 看当前生效的 `config.toml` 或选中的 profile 是否设置了 [`model_catalog_json`](https://learn.chatgpt.com/docs/config-file/config-reference#model_catalog_json)，再看它指向的 JSON 是否缺目标 `slug`。若确认是自己已不用的旧快照，先备份配置，再移除这项覆盖、重启并复查选择器；组织管理的配置不要自行改。没有这项覆盖就继续核客户端、账号开放和实际提供方。[Windows 用户 #60707](https://github.com/openai/codex/issues/60707)移除旧快照的覆盖后恢复了 6.1 Sol／Terra 目录项；这是用户实报，不是 6.2 故障复现（2026-11-20 核读）。

**清理启动负担时，先删冲突和无关材料，必要约束保留。** 近期模型实践与独立 Factory 按需加载支持这一机制；若负担已经小、失败模式也未改变，就不继续删规则。输入节约不等于调试准确率提高。

**依据**： 官方[最佳实践](https://code.claude.com/docs/en/best-practices#manage-context-aggressively)支持定向压缩、[thrashing 排查](https://code.claude.com/docs/en/troubleshooting#auto-compaction-stops-with-a-thrashing-error)指出此时压缩已成功但新输入再次撑满窗口（2026-10-15，UTC+8）； [近期模型实践](https://claude.com/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models)、[独立 Factory 按需加载](https://factory.com/news/deferred-context-engine)； 清空与交接选择；核实 2026-10-22。 [AOCI 原帖、维护者回复与固定源码链](research/2026-10-26-context-reload-scope.md)；核实 2026-10-26。

### 2.7 API 幻觉和过时知识

**先核实际导入的版本和目标接口，再让 Agent 迁移调用方；不先换模型、降级或恢复已移除的库 API。** 用运行应用的同一解释器／包管理器读版本和模块来源，再查对应源码、类型与版本文档。最新网页不一定适合旧依赖，文档服务也要核返回版本。

给 Agent 的起步任务可以直接写成：

```text
让 [现有调用/真实 issue] 在 [目标依赖版本] 完成 [用户操作]。
保留 [输入形状、正常结果、失败行为与已有默认]；不降级、不重写依赖库。
先用应用实际运行环境核版本、模块来源和当前失败；读取目标版本接口及迁移说明。
核替代接口接受/返回什么，不只改参数名；检查省略参数时的默认、环境配置和资源关闭。
沿应用现有入口做最小适配。先跑原输入，再从真实消费者观察请求、结果或状态变化。
检查成功、错误及未显式配置的分支；不要用绕过目标能力的 mock 代替它。
交回可直接使用的调用、原始结果及支持范围。文档宣称与运行不一致就单列，
区分旧 API、错误调用和依赖本身缺陷，不为让一个例子通过静默改变其他默认。
```

**改对签名后还要验实际路由与默认来源。** HTTPX 的真实迁移需求给 HTTP 和 HTTPS 目标使用同一个代理，应用侧可返回 `Proxy` 并传 `Client(proxy=...)`，不需要恢复旧 `proxies` 字典参数或为两条相同路由搭多个 transport。认证通过独立的 `auth` 参数传入，避免用户名、密码中的特殊字符被当成 URL 分隔符。配置为 `None` 只是没有显式代理；默认仍可能读取环境代理，强制直连是另一个显式选择。局部测试要隔离环境后验证这些分支，不改用户的系统设置。

**验的是被替换的能力，不只是适配器构造成功。** 代理迁移要看到请求真正经过代理；HTTPS 仅收到 CONNECT 不等于 TLS 请求成功。序列化迁移则要让消费者读取实际输出，而不是只比较类型或生成的结构。明确变化是有意默认、调用错误还是依赖缺陷后，才决定适配、保留当前版本或提交最小修复。

**依据与实做范围**：[HTTPX #3781](https://github.com/encode/httpx/issues/3781)； [0.28.1 代理用法](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/docs/advanced/proxies.md)、[Proxy 参数](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/httpx/_config.py)与[环境默认](https://github.com/encode/httpx/blob/26d48e0634e6ee9cdc0533996db289ce4b430177/httpx/_client.py)。本仓应用侧适配在真实 loopback HTTP 代理上通过五项消费者测试，含带证书验证的 HTTPS、认证、环境默认与 407；仅同步 Client／HTTP 代理，未验 SOCKS、异步、多平台或公开代理服务。未新增库 API，未测模型优劣；核实 2026-11-16。

**版本号本身不够，默认补与目标版本相符的用法证据。** LibEvoBench 比较提示版本与提供相关文档，独立的 Qiskit 研究也发现文档修复不能消除全部失败；据此保留运行检查。两者都不是当前完整 coding Agent 的胜负对照。

**依据**： Anthropic 的版本提示； [LibEvoBench](https://arxiv.org/html/2606.25402v1)、[独立 Qiskit 研究](https://arxiv.org/html/2607.04072v1)；核实 2026-10-22。

**取源实做**：[next-auth 固定发布包](../experiments/opensrc-ref-integrity/npm-source/README.md)已从真实 npm 入口取回并读到实现与类型，完成原用户的源码查阅目标；包内已有所需源码，无需先修辅助取源工具。该例支持上述版本核对原则，不代表认证运行通过。实测 2026-11-11。

### 2.8 在同一个错误上打转

✅ **先看重复的是错误思路，还是同一个运行故障。** 同样的失败数可能对应不同处置，先按阶段归因再决定修代码、查入口还是处理授权。

Terminal-Bench 的固定运行分析里，一次改错代码层，一次在工具调用前被安全拦截。Agent 应先把错误与实际读写／调用阶段对上，人再决定修代码、查入口还是处理授权；不要按总分归因给模型能力。

- 多次纠正后仍沿用错误思路：`/clear` 后用更具体的提示，保留“试过什么、为什么不行”；再要求列出可区分的假设，而非继续盲改。官方建议同一问题纠正超过两次、失败思路累积时清空重来；纠正次数是经验提示，不是故障诊断阈值，不能据此跳过输入与执行状态检查。
- 压缩后又被大输入撑满：按 [2.6](#26-越聊越笨上下文腐化与压缩丢失)缩小输入或启动负载，不能只反复清空。
- API／工具失败或测试不稳定：先查原错误、验证环境和已有执行结果；外部写入结果未知时，按 [20 §9](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)核对状态再重试。

**模型指出的“第一处错误”先当假设，不直接当回退点。** AgentDebugX 把诊断接到修复重跑；独立前缀续跑研究发现文本归因不一定对应成功概率下降。默认让 Agent 提出可区分原因的观察，人核目标行为后做最小修正；已有日志足够时不加诊断 Agent，新增诊断不能改变下一动作就停止叠加。

**UI 在加载途中出错、最终却正常时，先改观察时机。** 让 Agent 从原 URL 进入，在外部脚本执行前和数据返回前分别核对内容，再检查成功加载及失败恢复；不要继续只修终态样式或延长等待。人先定“此时应显示什么、是否允许旧内容、失败后如何继续”，具体阶段选择见 [23](23-browser-verification.md#首屏短暂失败先验过程再验终态)。已有阶段回归足够就不加服务；新录制若无法关联目标构建或重建原状态，撤回它作为验收依据，保留未验证结论。

<a id="p28-session-recording"></a>

**修会话录制故障时，同时保住“该采哪些”的约定。** 让 Agent 在现有回归中走会话管理器→轮转→触发→发送的真实调用链，既检查完整快照确实发出，也检查无交互、卸载与缓存上限分支；只写内部会话 ID 或看到回放 URL 不足以接收。人确认哪些被动访问应该记录，避免为补可观测性而扩大采集和费用。PostHog 的 Claude Code 辅助修复先解决轮转丢录制，后续又修无交互录制的计费行为；这个公开二改反例支持保留原采集策略，直到新旧两类断言共同成立。

<a id="p28-history-integrity"></a>

**告警仍在、后续操作却已成功时，区分当前健康与历史完整性。** 日志曾丢失且尚未补回，就保留用于选择反馈来源的丢失标记；需要显示恢复时，另设当前状态或调整提示，不在下一次成功后直接清零。Codex 的固定实现、恢复测试与用户报告支持这一修法选择；内存回退也可能舍弃旧历史。

<a id="p28-windows-launcher"></a>

**Windows 工具在命令启动前失败时，先查执行器，不继续改项目代码或提示词。** 若错误指向 MXC 启动器的卷枚举，先核实际执行的二进制、版本和工作目录。旧版 CLI 可升级到含修复的版本（已核 Codex CLI 0.171.0），再用同一入口、原工作目录和原沙箱权限重试一条无副作用的最小命令；另一终端成功不算验证。

**新版仍失败时，先读具体启动错误。** [0.171.0 的发布源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/mxc-sandbox/src/windows.rs#L95-L117)会从默认读取范围排除无关的网络卷，但保留策略或命令工作目录所在的共享盘，显式授权仍按原策略处理。继续核工作目录和显式授权，不为排错放宽权限、关闭沙箱或删除映射。这是 CLI 发布源码确认，未在 Windows 实跑，也不代表桌面端已用同一版本。

**依据**： [Terminal-Bench #2114](https://github.com/harbor-framework/terminal-bench/pull/2114#issuecomment-5879421239)； [AgentDebugX](https://arxiv.org/html/2607.18754v1)、[独立前缀续跑研究](https://arxiv.org/html/2610.17633v1)； 2026-10-22（UTC+8）[PostHog 公开二改反例](research/2026-10-13-browser-healing-outcomes.md#p56续补录制可用与采集策略分别验收)； 2026-10-18（UTC+8）[Codex 告警与历史完整性记录](research/2026-10-10-codex-continuity.md#恢复后告警当前可写与历史完整性)； 2026-10-16（UTC+8）[Windows 启动层补研](research/2026-10-10-codex-continuity.md#windows启动层补研卷枚举失败不等于命令被拒)； [Codex PR #54363](https://github.com/openai/codex/pull/54363)； API／工具失败与测试不稳定的排查顺序； UI 加载阶段的观察时机； 官方[纠偏建议](https://code.claude.com/docs/en/best-practices#course-correct-early-and-often)；核实 2026-10-22。

### 2.9 成本暴涨

**先按原因表定位成本去向，再决定删减、分流或设上限。**

| 原因 | 处理 |
|---|---|
| 子 Agent 滥用（同一任务拆给 2 个子 Agent，token 从 12.1 万涨到 51.3 万） | “只在并行或独立的工作流中使用子 Agent；单个文件的读取和顺序操作直接做” |
| 缓存命中下降 | 对照模型/effort、请求前缀、TTL 和代理/模板处理；Claude Code 当前统计入口与口径见 [02](02-models-and-cost.md#2-价格快照api-美元百万-token)，用量面板不能代替根因定位 |
| 指令文件、MCP 太多 | 先核实际加载与成本，删重复／失效指令，只保留当前任务有用的约定与连接，不按固定行数裁剪（见 [03](03-context-engineering.md)） |
| 循环不停 | Ralph 循环设最大迭代次数；托管预算按平台契约设置并留余量：Managed Agents 达限暂停新增模型请求，在途请求及其工具仍可超额，见 [16 §4.5](16-building-agents.md#45-安全与成本) |
| 大量读取或模式化生成占用主模型 | 问题明确且结果可检查时才评估轻量模型分流；包含 worker、重读与返工的总成本无收益就撤回，不能把调试当读文件杂活（见 [02](02-models-and-cost.md#3-订阅额度与成本控制)） |

**经过本地服务或兼容网关时，先定位哪一层改变了请求。** 对同一会话的相邻两次请求，核对客户端消息顺序、服务端规范化结果、模板渲染后的前缀，再对照后端实际缓存计数；只按自己能观察到的层定位。角色序列能缩小范围，完整前缀比较还需要内容；脱敏替换应稳定，避免自己制造差异。oMLX 的固定版本探测中，合成请求只追加 system 提醒，合法降级却把提醒合入开头，改变已有渲染文本；“没有换模型”不能排除这类原因。

探测使用上游测试替身；不能为提高缓存命中率随意把 system 降为 user、丢掉提醒或拆散 tool-call 配对。

#### 会话用量与速度不能混算

先按 [02](02-models-and-cost.md#31-查异常消耗ccusage-只补历史诊断)定位异常会话；ccusage 的 `--speed` 只选计价档，不测生成速度。Codex rollout 的可选计时/用量字段齐全时，可另算含思考、工具与等待的整轮平均 tok/s，ccusage 尚未解析计时字段。常规日志不含完整流式 delta，不能恢复纯生成速度；缺字段或 error/abort 不补零，TTFT 也不保证对应正文首 token。

**只想看当前切换的会话，和要测生成延迟，应使用不同入口。** Codex CLI [0.178.0](https://github.com/openai/codex/releases/tag/rust-v0.178.0) 起本地聊天可通过 `/statusline` 选择已登记的自定义 MCP footer，无须开启原实验开关；[固定 Skill 指南](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/skills/src/assets/samples/create-statusline/SKILL.md) 和 [接口类型](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/skills/src/assets/samples/create-statusline/references/statusline.d.ts) 说明它接收当前 displayed thread 的 ID、运行状态、模型及可选累计 token/成本，不含 turn ID、实际生成时间戳或 token delta。已有 overlay 足够就不换。需要测量时，自己持有合法的 [app-server 连接](https://learn.chatgpt.com/docs/app-server#events)，按 thread ID＋turn ID 记录本地单调时钟的发送至首个实际显示正文 delta、以及发送至匹配终态的时间；没有正文/终态留空。重连可能收到旧用量快照而非新生成，不能用其到达时间启动或结束计时，也不能把缺失重播当零消费；[版本化机制与计数范围](research/frontier/models-and-evals.md#resumed-usage-boundary)。前者是客户端可见延迟，后者含思考、调用、工具和等待，两者都不是后端 TPS。官方发布与固定接口静态核实于2026-12-30，未试自定义 footer 或新监控，不读其他会话历史。

**依据**： 子 Agent 成本案例； Anthropic 针对 Opus 4.6 的子 Agent 提示、Managed Agents 预算契约（见 [16 §4.5](16-building-agents.md#45-安全与成本)）； 缓存与指令排查、轻量模型分流选择； 2026-10-13（UTC+8）[oMLX 固定版本探测](research/2026-10-13-omlx-postmerge.md#7-云端独立执行相同测试与实际渲染路径)； [会话用量与速度口径](research/2026-10-13-session-usage-metrics.md#时间字段确实可以落盘但不是解码计时)；核实 2026-10-22。

### 2.10 破坏性操作

**先把权限、沙箱和可恢复性设好，再用提示补充。**

**处理**（环境边界优先，见 [10](10-security.md)）：
1. Agent 用的凭证**没有删除生产数据的权限**；生产环境和开发环境的凭证分开；
2. 分离凭据、限制真正的执行者和出网边界；命令规则只覆盖其真实匹配范围，不是全部 shell、数据库或外部副作用保护；
3. 一切可恢复：版本控制、数据库备份、可回滚的部署；
4. 提示层面：“改变系统状态之前，确认证据支持这个具体动作；**看起来像已知故障的信号，可能有别的原因**”。提示只是补充，不能代替前三条。

2025-07，Replit 的 AI Agent 删除了一家公司的生产数据库，CEO 公开道歉。

**依据**： [Replit 的 Agent 删除公司数据库](https://news.ycombinator.com/item?id=44646151)（2025-07）；核实 2026-10-22。

### 2.11 输出难读

**要求先说结果；长时间无人值守后的总结重新交代背景。**

- “**先说结果**：完成后的第一句话回答‘发生了什么’或‘发现了什么’；可读比简短更重要，靠选择内容来变短，而不是把句子压缩成碎片”；
- 长时间无人值守后的总结要“重新交代背景”：读者没看到中间过程，先说结果，再说需要他做的一两件事；
- 统一总结格式：**Blocked on me / Changed / Found**（模板已采用）。

**依据**： 总结写法；核实 2026-10-22。

### 2.12 正常请求被拒绝

✅ **先判断是哪一层拒绝，不要先改提示或换模型。** 保留客户端版本、原始错误和 request ID；不要把密钥或私人请求正文贴到公开 issue。

- **工具调用被权限／沙箱拒绝**：检查具体动作、路径与 `/permissions`，由有权的人决定是否授予必要权限；提示词不能改写客户端权限，不用改命令拼写或切换工具绕过。见 [10](10-security.md)。
- **API 返回 HTTP 错误或流式 error 事件**：先读错误类型、消息与响应头，不按状态码盲重试。400 除请求格式／内容错误，也可能是组织或 workspace 花费上限；402 查账单／支付，401／403 查身份和资源权限。429 可能是短期限流、月度花费上限或 Claude Code workspace 花费上限；月度上限型没有 `retry-after`，须恢复额度，退避无效。仅短期限流／临时 5xx 走有界退避；HTTP 200 后也可能出现流式 error。
- **确为模型拒答**：Claude API 的 `stop_reason: "refusal"` 与以上两类不同。先读 `stop_details`，澄清合法任务的目的与范围；不要把拒答自动判成误报。若请求要求披露完整内部推理，改为要求结论、证据或简短解释，而非反复换模型。

**兼容服务首请求返回工具 schema 错误，先查实际发送的工具定义。** 用相同客户端、提供方和最小纯文本复验，记实际部署与响应的 `param`，从所指字段查定义来自宿主还是扩展，不先改项目代码或提示。[Azure Foundry 使用者对照](https://github.com/openai/codex/issues/62753)：Windows 的 Codex CLI 0.171.0 在同一提供方上，6.1 Sol 能回答，6.2 Sol 首请求返回 400 `invalid_function_parameters`，嵌套 `js` 定义被拒，工具未执行。原配置仍有扩展，未确认来源或修复；2026-11-22 核原帖，未复跑该部署，不据此改官方渠道的模型选择。

**需要服务连续性时，再选对应回退机制。** Claude API 的拒答 `fallbacks` 与 Claude Code CLI 的 `--fallback-model` 不是同一触发器：前者处理分类器拒答，后者处理模型过载／不可用。先核接入平台、模型与请求特性支持，再按服务商允许的方式回退，并检查最终拒答状态与实际返回模型。

回退不能替代权限授权与内容安全要求；平台限制与反例见[研究记录](research/2026-10-12-development-conditions.md#拒绝诊断先区分权限模型与服务故障)。

**依据**： [权限机制](https://code.claude.com/docs/en/permissions#manage-permissions)、[错误契约](https://platform.claude.com/docs/en/api/errors)（2026-10-22）、[拒答处理](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback)、[API 回退](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback#server-side-fallback)、[CLI 参数](https://code.claude.com/docs/en/cli-reference#cli-flags)； 处理顺序、诊断建议与回退选择；核实 2026-10-22。

### 2.13 一次读取失败就判断整体不可用

✅ **先定位失败的是哪条路径，再判断缺不缺能力。** 检查当前环境实际提供的入口：能力未暴露就核支持范围；调用失败就查执行结果；目标页面返回错误就按页面信号处理。

抓取失败且没有明确访问禁令时，可用已有、受支持的正常公开 GET 或浏览器读取同一公开 URL，先确认结果确实包含所需正文；HTTP 200 或出现帖子 ID 不等于读到了完整内容，浏览器还可核对原文、刷新复测；遇登录、验证码或权限阻塞则按要求处理，不通过换身份、代理或提高权限绕过。单次失败只能落到该次抓取路径，不能写成“X 整体不可读”。

若任务已经产生外部副作用或涉及中断续接，继续按 [20](20-codex-long-horizon.md#9-超时后动作究竟发生了吗)核对实际结果，不把“换一条读取路径”推广为重新发布、重新调度或重跑写入。

**依据**： 2026-10-15 [dot 云端现场观察](research/2026-10-12-development-conditions.md#dot-实际能力诊断公开网页读取的路径差异)：同一组 X 公开 URL 的抓取返回 403，Chrome 却直接读到原帖且刷新成功，未经过登录或验证码； 路径区分与浏览器复核； 外部副作用与中断续接；核实 2026-10-22。

<a id="3-一份可以直接放进-claudemd-的防跑偏片段"></a>

## 3. 把防跑偏规则并入当前模板

用[模板的合并步骤](../templates/README.md#使用步骤)，把团队通用约定放进 [`AGENTS.md`](../templates/generic/AGENTS.md)，Claude Code 在 [`CLAUDE.md`](../templates/generic/CLAUDE.md) 用 `@AGENTS.md` 导入共用规则，专属约定单独写，不覆盖项目已有规则。验收区分本次检查、版本和范围仍适用的既有结果、未验证项，不强制同一汇报格式。

可机械执行的规则交给 Hook、lint 或测试，见[规则该放在哪一层](14-synthesis.md#72-这条规则该放在哪一层)；Agent 用错 API 时先按[§2.7](#27-api-幻觉和过时知识)核实际版本。

## 来源

以下为正文未逐一展开的检索入口与背景帖。

- Claude API 官方 Skill：`shared/model-migration.md`（Fable 5.1 的行为变化与提示调整、长时间运行的 Agent 建议、Opus 4.6 的子 Agent 提示）
- [CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)
- [Chroma：Context Rot](https://research.trychroma.com/context-rot)
- Anthropic 工程博客：[Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering)（见 [08](08-multi-agent.md)）
