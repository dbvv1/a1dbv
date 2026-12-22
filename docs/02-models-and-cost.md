# 02 · 模型与成本

> **默认保留已验证配置，新任务按质量缺口分档投入；价格、接口与身份契约按各节核实日期。**

## 30 秒结论

[离线模型与 effort 查看器](../experiments/model-effort-comparison-20261027/README.md)：筛选 8 款模型、42 种配置，对照 AA 成绩与 API 估算费用（2026-10-27 静态快照）。

**已有配置达标就保留。新任务缺可靠配置且账号可用时，Codex 先试 GPT-6.2 Sol、沿用客户端实际选定的 effort、用 Standard 速度；Claude Code 起点仍是 Sonnet 5.5 + `medium`。** 依据与回退条件见第 1 节。

**按角色选推理档：实现和协调沿用上述起点，跨文件找遗漏的代码质量审查 🧪 直接试同模型 `high`。** 同一长任务中途只换推理投入时，走[保缓存的换档入口](#同模型换推理档保留缓存前缀)，不要把它与换模型混为一谈。近期独立生产比较支持这一区分：审查升档带来更多后续采用，而协调器升档未带来有意义的发现增量。保留能改善目标覆盖的那一档，核查与等待抵消收益就撤回。下文给出同题依据与边界。

要比较新配置，直接用[模型选路页的单次启动命令和版本检查](decisions/model-roles.md#第一步只改这一次任务)，确认实际型号、effort 和速度，不改持久模型配置。

**何时撤回：先辨缺口，再看整项投入。**

- **漏约束、推理或验证不足**：先分清缺输入、缺有效检查还是推理不足，再为相应角色提高 effort 或换模型。有依据的质量目标、困难的跨模块任务，可以直接选更强配置，不必先失败。
- **已有有效修改但任务未完**：先[按剩余需求续做](#任务没做完先续做还是另开候选)，不把每次停止都当成模型能力不足。
- **等待或预算成为瓶颈**：再试降档。
- **是否保留**：看目标质量、整项任务的耗时与费用，包括人工检查和返工；收益消失就退回仍可用的已验证配置。旧模型已退役或名称改路由时，不能仅填回旧名当作回退；同名 effort 不可跨代等同。

**⛔ 不推荐仅凭最低单价选主模型，也不默认全程 Ultra、最高 effort 或 Fast／Ultrafast。** 前者只在可检查的工作上证明质量与总投入合算后采用；后者只在明确的推理、并行或等待瓶颈、且能改善整项任务时才保留。速度档、effort 与模型能力是不同选择，付费提速不能补推理缺口。若负担来自重复上下文或无益委派，先减冗余、核缓存，再决定是否降能力；若确是推理不足，直接比较更强配置。同题比较见下节，计费口径见第 3 节。

**Agent 做实现、调查与检查，人核对目标和检查覆盖。** 它可能漏读约束、漏测边界或自报完成；更强模型与更高 effort 也不替代实际验收。风险与把关详见 [09](09-review-and-quality.md)。

**依据**： 默认与角色分档（2026-10-21）； 审查与协调分档比较（2026-10-22）； 撤回条件与风险把关；原核实 2026-10-22。

## 当前最高水平：为质量缺口分配投入，而不是统一加档

**先按角色比较实际覆盖、后续采用和总投入，再决定是否加档。** 近期团队在同一类任务上同时核对质量与总投入：

| 同题选择 | 当前领先参照与独立佐证 | 本仓决定 |
|---|---|---|
| 日常实现与质量审查是否统一用同一 effort | Anthropic／Thariq Shihipar 的 9-25 同题比较区分草稿和自主验证；独立使用团队 Cloudflare／Ryan Skidmore 的 10-19 生产复盘按角色比较投入后分别保留、提高 effort | **修正**中档只作范围清楚的日常起点；跨文件质量审查可直接比较 high，不要求先失败，也不把协调器一同加档 |
| 更高综合分或主测试通过，是否足以接受升级 | Cognition／Eric Lu 等 6-08 FrontierCode 的维护者接收标准是领先参照；独立 Stet 10-12 同题维护公开产物暴露硬失败与软评分不一致，Tor 固定构造题展示同过主检查但回归保护不同 | **保留并收紧**先核真实需求和判定器，再比较新增保护；不让参考实现形状替代语义，也不由构造题推出通用 high |
| 账单高是否直接降模型 | Cursor 9-23 生产比较先减上下文与工具负担；Cloudflare 的采用反馈补充独立核对：不同角色的降本与有效覆盖并不同步 | **保留**先定位冗余、缓存、重复工作与能力缺口，改变可控的一项；成本下降而重要覆盖变差就撤回，不能用总账单证明各角色无损 |

**厂商按任务分档是当前主流参照，保留已验证配置是可行基线。** 本仓采纳上述质量优先的投入选择机制，不照搬某团队的节省比例；长会话切换还须核缓存重建，详见下节及[研究记录](research/2026-10-10-audit.md#p65模型换代与effort的实际质量差异)。

**依据**： 前沿比较与采用判断（2026-10-22）； [9-25 同题比较](https://claude.dev/blog/spending-your-effort/)、[Cloudflare 10-19 生产复盘](https://blog.cloudflare.com/obsessive-inference-optimization/)、[Cognition 6-08 FrontierCode](https://cognition.com/blog/frontier-code)、[Cursor 9-23 生产比较](https://cursor.com/blog/improved-token-efficiency)； Stet 10-12 同题维护样本；核实 2026-10-22。

<a id="1-原则按任务分档而不是追榜单"></a>

## 1. 从默认起步，按缺口调整

**按任务条件与目标质量选档：范围清楚的日常编码先用默认档，有明确质量目标或覆盖缺口时直接为该角色加档。**

| 任务条件 | 当前选择 | 起点与撤回条件（非本仓库效果排名） |
|---|---|---|
| 范围清楚的日常功能开发、写测试，尚无稳定配置 | 试用日常起点 | Codex：GPT-6.2 Sol（可用时，先沿用客户端 effort）；Claude Code：Sonnet 5.5 + `medium`。已有配置稳定达标则不必换 |
| 跨文件代码质量审查、明确的回归保护目标，或已出现有效覆盖不足 | 🧪 为该角色比较更高 effort | 可直接从同模型 `high` 起步；与已验证配置比有效发现与保护，不把实现／协调角色自动一起升档；没有增益就撤回 |
| 困难的跨模块重构、架构或疑难 bug；已有推理缺口或明确更高质量目标 | 🧪 直接选更强能力 | 按[模型分工的困难任务行](decisions/model-roles.md#按任务分配而不是全员一起升档)选择当前可用的强模型和 effort。开放式难题再评 [Fable 5.2](#fable-52-choice)；不能达到目标或新增投入不值得就撤回 |
| 目标明确、结果容易检查的检索型子 Agent、批量小改、格式化 | 🧪 尝试轻量模型 | Claude Haiku 5.5、GPT-6 Luna；复杂调查不因交给子 Agent 就自动降档，返工抵消节省就撤回 |
| 反复出现的有限选项语义判断 | 🧪 有具体缺口才试决策接口 | 规则或当前模型在质量、等待、成本上不足时再比较；分数、回退与授权见第 2.1 节 |
| 离线 / 保密 | 🧪 评估本地或自托管开源权重 | 本地端侧 Qwen 3.8 27B、Qwen3.6-35B-A3B；自托管集群可评估 Qwen4 Max、GLM 5.4、Kimi K3.1、DeepSeek V4.1（见第 5 节） |

**🧪 有现成反馈的整合任务，也可比较“轻量模型＋既有反馈”。** 已有可运行接口契约、故障样例和行为检查时，轻量模型不必只做检索与格式化：让 Agent 使用这些反馈，人保持同一业务接收标准，比较漏项、返工、等待和维护投入，节省被抵消就撤回；不为降模型先重建整套 harness。组合选择与反馈范围详见[模型与反馈组合](research/2026-10-22-frontier-trials.md#模型与反馈组合现成契约能帮到哪一层)。

**日常起点的依据**：Codex 2026-11-19 补核；2026-12-13 双仓实测。官方以 6.2 Sol 为日常起点并沿用客户端默认 effort——CLI `>= 0.166.0`；Work Light／Medium 非默认；Claude Sonnet 5.5 从 `medium` 起，无同题证据不换已验配置。双仓实测：`Python-Markdown@748c156` 跨文件 I/O 审计中 `high` 补齐 `StringIO` 与 `FalseyStream` 回归（盲评 **2:0** 胜），而 `bottle@4bf4816` `parse_auth` 单点修复上 `high` 仅增耗同质（见[模型分工](decisions/model-roles.md#按任务分配而不是全员一起升档)）。[Codex 指南](https://learn.chatgpt.com/docs/models#choosing-a-model) · [客户端资格](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)

**effort 不跨接口照搬**：Claude Code 的 Sonnet 5.5 默认 `medium`，Claude API 默认仍是 `high`；Codex 按[具体型号和客户端](decisions/model-roles.md#按任务分配而不是全员一起升档)核档位。同名 effort 不代表跨型号、跨代等强度。

**保留的是有效配置，不只是旧名称。** 先核客户端与运行后端、实际模型、effort、工具和历史回传契约，再判断质量缺口。DeepSeek 旧 `deepseek-v4-flash`／`deepseek-v4-flash-vision-exp` 已退役但请求仍接受，转由 V4.1-Flash-1017 服务；Gemini 10-08 将旧 3.7／3.5 Flash 请求路由至 3.8／3.6。已知路由变化后重新核代表任务，不能凭配置文件没改或模型自报身份认定未迁移；可得时记录响应模型版本。缺上下文先补输入，检查不足再升 effort，充分尝试仍失败再换更强模型。模型身份与采用资格详见 [S1f](research/2026-10-10-audit.md#s1f--2026-10-20-模型身份与采用资格)。

**Gemini 4 系列换代：Argon 已标记弃用，新接入直接选 Hydrogen／Neon／Carbon：**
- **下架与路由切换**：[Gemini 官方定价与弃用说明](https://ai.google.dev/gemini-api/docs/pricing)已将 `gemini-4-argon` 标记弃用，自 **2026-12-15** 起从 AI Studio 下架并将 API 请求自动路由至 `gemini-4-carbon`，按 `$4 / $20` 计费，且 Contributor Tier 资格不随重定向自动继承。
- **三档分工与迁移注意**：日常高性价比 Agent 选 **`gemini-4-hydrogen`**（`$1.50 / $7.50`，含免费档），速度与前沿质量均衡选 **`gemini-4-neon`**（`$3 / $15`），深度排障与多步推理选 **`gemini-4-carbon`**（`$4 / $20`）；三者均提供 1M 上下文与 95% 隐式缓存折扣，迁移须移除显式 `cachedContents` 调用并计入 thinking 输出 token。

**依据**： 轻量模型与反馈组合（2026-10-22）； 同题契约工具试用； [Codex 官方模型指南](https://learn.chatgpt.com/docs/models#choosing-a-model)、[Claude Code 模型配置](https://code.claude.com/docs/en/model-config#choose-an-effort-level)（2026-10-20）、[Claude API effort 说明](https://platform.claude.com/docs/en/build-with-claude/effort#recommended-effort-levels-for-claude-sonnet-5-5)（2026-10-15 核实）； 模型身份与采用资格（2026-10-20，见 [S1f](research/2026-10-10-audit.md#s1f--2026-10-20-模型身份与采用资格)）； [Gemini 发布记录](https://ai.google.dev/gemini-api/docs/changelog)、[迁移指南](https://ai.google.dev/gemini-api/docs/latest-model)（2026-10-15）；核实 2026-10-22。

<a id="fable-52-choice"></a>

### Fable 5.2：只给困难角色加投入，不替换全部默认

**👀 已有可用入口、确有困难开放式推理或长任务需求时，再按角色比较 Fable 5.2。** 日常已验证配置照用。官方仍建议多数编码先用 Opus 5.5；开源团队 darkroomengineering 的实际配置也保留 Opus 主模型，默认把 Fable 5.2 配给 advisor 和只读 planner。这支持按角色选用，不证明混搭更省：已有用户试完大任务仍用 Opus 实现、Fable 分析，公开配置与体感都缺完整同题质量和账单对照。

**先核版本、数据与计费，再试一个真实任务。** Claude Code 要 v2.1.321+，供应商／账号须实际提供该型号。API 与直连 Claude Code 的 ID 是 `claude-fable-5-2`；第三方平台核自己的映射。普通 `fable` 别名已指向 5.2，但 Claude apps gateway 仍可能指向 Fable 5；`best` 在 v2.1.321 改指 Opus，不是“当前最强 Fable”。不要用别名猜本次型号。

| 先确认什么 | 会改变选择的条件 |
|---|---|
| 数据能否发送 | Fable 5.2 属于 Covered Models，默认提示与输出至少保留 30 天；已有 ZDR 不自动覆盖。限时内部业务 ZDR 过渡安排须获供应商明确资格，EFS 的自管云监控也不等于零保留。条件不符就留在当前合规模型 |
| 是否会另外计费 | 部分计划／席位走 usage credits；`-p`／无提示 SDK 可直接扣费，不能拿它做免费连通性探测。API 单价见下表，不能换算订阅内次数 |
| 推理还是等待有缺口 | Code 默认 effort 为 `medium`，API 为 `high`，均支持 low／medium／high／xhigh／max；比较时记录实际档位与完整投入。Fast 是另收费的速度模式，不能补推理不足 |

已满足这些条件、要在**新交互会话**比较时，可用下面的一次启动形状；它不是本仓已运行的模型命令：

```bash
claude --model claude-fable-5-2 --effort medium
```

若环境中已有 `CLAUDE_CODE_EFFORT_LEVEL`，它优先于 `--effort`。启动后核实际型号、effort、速度档与 advisor，命令未写不等于没有继承设置。交互 `/model <id>` 会保存默认，本次比较不要顺手改持久设置、打开 Fast 或 advisor。模型菜单缺项也不一定无权限：#108726 的用户报告同账号 exact ID 可用而菜单仍旧；这是待修问题，不把开启遥测作为升级步骤。

**按原任务标准比较有效修改、重要遗漏、接管与完整投入，再决定保留。** 1M 上下文、128K 输出和厂商的长任务定位不是持续交付保证。中途从 5.2 降回 Opus 5.5 时，文本／工具历史仍可用，旧模型却不能读 5.2 thinking，下一步可能增加耗时与成本；不要预设换回轻模型一定更省。自建 Messages 历史还须遵守新版 thinking 前缀校验，改过历史再回传旧 thinking 的 400 不能靠原样重试解决。

**依据**（2026-11-12 核）：Anthropic [发布与定位](https://www.anthropic.com/claude-fable-and-mythos-5-2) · [effort 与计费](https://code.claude.com/docs/en/model-config#work-with-fable) · [API 规格](https://platform.claude.com/docs/en/models/fable-5-2/overview) · [迁移兼容](https://platform.claude.com/docs/en/models/fable-5-2/migration-guide) · [ZDR 例外](https://support.claude.com/en/articles/15425695-covered-models)；参考配置 [cc-settings](https://github.com/darkroomengineering/cc-settings/blob/955bda5a1c8ccf33dd28f7daf675d6be98aaf6fc/config/10-core.json) 与用户反馈 [#108726](https://github.com/anthropics/claude-code/issues/108726)。

### Kimi K3.1 Pro：先作监督修复候选，不替换默认

**🧪 已有合规 Kimi/API 入口、愿意接收并人工复核补丁时，可把 K3.1 Pro 加入下一次真实修复的候选。** 10-23 官方发布与独立 AA 模型页已有编码信号：AA 列 Terminal-Bench4.0 约 67.2%、FrontierCode 约 47.1%。不单凭跨榜分数替换日常默认。

**自托管是另一条路线。** Moonshot 已公开权重，官方文件页显示仓库约 1.56 TB；先核实际推理环境和 [Kimi K3.1-Pro License](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/main/LICENSE)，不能用 API 上的表现或费用代替自托管实测。

**采用时把“补丁有效”和“完成交接”分开。**

- **结果**：Kingy 的 10-23 原始小试在四个历史 Python 问题各跑两次，4/8 保存补丁通过指定测试，0/8 正常提交结束。
- **设置**：mini-SWE-agent2.4.6、OpenRouter 的 Moonshot mxfp4 路由、high，以及 12 次响应／20 分钟和保守输入预留等限制；四个有效补丁均被输入预留检查提前截停。
- **解读**：0/8 不能归因为模型自然不交接，更不代表原生 Kimi Code 或一般任务的成功率。公开审计包仅含设置／汇总／评估摘要，明确不含候选补丁与原始轨迹；本仓没有复现修复。

**真正接入先按当前 API 契约，不照抄体验帖参数。**

- **API**：官方 quickstart 给 `kimi-k3.1-pro` 的 effort 为 `low/high/max`、默认 max，多轮工具调用须保留完整 assistant 消息；API 要求至少成功充值 1 美元，不等于订阅内免费调用。
- **试用边界**：Simon 原帖的 SVG 试用可供观察输出，但不能替代仓库编码接收；其中 `medium` 也不作为本页参数依据。
- **本仓动作**：未付费或调用。有现成入口者先在一个真实任务检查有效补丁、完成交接、人工接管与全任务费用；缺入口者不为跟新模型立即购买。

**依据**： [Kimi 10-23 官方发布](https://www.kimi.ai/blog/kimi-k3-1-pro)、[官方 quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart)； [AA 模型页](https://artificialanalysis.ai/models/kimi-k3-1-pro)； [Kingy 10-23 原始小试](https://kingy.ai/blog/kimi-k3-1-pro-five-model-coding-research-test/)、[公开审计包](https://kingy.ai/wp-content/uploads/2026/10/kingy-kimi-k31-five-model-audit-20261023.zip)、[Simon 原帖](https://simonwillison.net/2026/Oct/23/kimi-k31-pro/)； 候选条件；核实 2026-10-24。 [Moonshot 官方文件页](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/tree/main)及同仓许可证，2026-11-23 核读；未下载权重或部署。

### 其他接口迁移与资格

**兼容接口不等于行为兼容。** 切换前让 Agent 核契约，人复核工具可用性、失败输出与完整任务成本，不只换 model ID。

- GPT-6 Luna：同时需要推理和工具调用时用 Responses API；Chat Completions function calling 仅支持 `reasoning_effort=none`。
- MiniMax M3.1-Flash：始终思考、默认 effort 为 max，不能照搬旧 M3 的默认关闭思考；工具轮须保留完整 assistant blocks，其 Anthropic 兼容接口会忽略 `context_management` 等字段。

**Haiku 5.5 的 computer-use API 迁移须按提供方选择，不能只换模型 ID。** 从 Haiku 4.5 旧工具迁移时：

- Claude API／Google Cloud：用 `computer_toolset_20260801`，并同步改调用分派与结果回传；
- Amazon Bedrock：用 `computer_20251124` 及对应 beta header。

现有宿主未适配时，先保留可用路径，不因基准分数直接替换。这是自建 API 集成条件，不代表 Claude Code 或桌面 App 的功能变化。

**在 Claude Code 里落地**：主会话用适合任务的模型；需要子 Agent 时，可在 frontmatter 写 `model: haiku` / `sonnet`，或用 `CLAUDE_CODE_SUBAGENT_MODEL` 统一指定。尽量减少没有任务理由的模型和 effort 切换；缓存影响按第 2 节[缓存与总成本](#缓存与总成本)判断，不为保缓存而拒绝必要的模型调整。

**👀 Muse Wonder：先过资格门，再比较长任务。** 普通 Wonder 可走 API／Muse Code，Full 当前只在 Muse Code 指定订阅；API 单价和订阅额度不能混算。官方限制地域含中国大陆、香港、澳门；Code 订阅默认 Contributor，机密代码不得输入，需先确认可用地域与 Standard 数据设置，后改设置不追溯旧输入。资格成立且现有模型有明确缺口时才比较，不能凭不同 harness 的榜单换掉当前默认，也不能当作开放权重。入口、价格与条款依据见 [S1f](research/2026-10-10-audit.md#s1f--2026-10-20-模型身份与采用资格)。

**依据**： [GPT-6 Luna 模型契约](https://developers.openai.com/api/docs/models/gpt-6-luna)（2026-10-15）、[Haiku 5.5 迁移指南](https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide#move-computer-use-to-the-toolset)、[兼容性契约](https://platform.claude.com/docs/en/agents-and-tools/tool-use/computer-use-tool#compatibility)（2026-10-16）、官方 Muse 产品及条款； 接口迁移选择、Muse 候选边界（2026-10-20）；核实 2026-10-20。

### 换模型与升 effort：先过行为门，再比较新增质量

1. **先过真实行为。** 用现有回归或原失败样例检查必需行为。没过就不接收，综合分再高也不算；扣分先对照公开需求，不把参考实现的测试命名当成行为契约。
2. **升档要看多抓住什么。** 让 Agent 说明新增测试能抓哪类原来会漏掉的缺陷，再比较覆盖、改动范围和整单投入。收益不够就撤回，不另造通用评分器。[Stet 真实维护和 MVCC 构造对照](research/2026-10-10-audit.md#p65模型换代与effort的实际质量差异)分开看，不从构造题推断日常都该升档。
3. **按角色单独分档。** Cloudflare 的生产比较把同一 Sonnet 5.5 审查角色从 `medium` 升到 `high`，Opus 5.5 协调仍用 `medium`。后续改了被标行是采用信号，不代表诊断或修复正确；先核实新增发现再决定。[试验分流、指标与限制](research/2026-10-10-audit.md#独立生产比较给不同角色不同投入)。

### 同题维护审计：低成本起点不等于相同覆盖

**✅ 只需先找少量可核验维护候选，保留 Sol + medium 起点；明确要求广覆盖时，可直接比较更强配置，不必先失败。** 近期同提示厂商案例中，Sol Ultra 比 Medium 报告更多发现，Astra Ultra 还发现部分 Sol 漏掉的间接依赖；这支持按覆盖目标分档。Agent 追依赖与保留用途，人核有效发现和遗漏类别；额外投入未改善目标覆盖，或核查／等待抵消收益，就撤回。数据见[同题维护审计配置比较](research/2026-10-12-baml-and-review.md#p38同题维护审计的配置比较)；注意厂商报告中的“92% 发现数”并非全量召回率，且未测 `Sol high` 等中间档。

### 任务没做完：先续做还是另开候选

**✅ 已有有效修改、剩余需求明确，先保留代码并让原生 Agent 续做；同一诊断反复失败时，🧪 再试独立候选。** 前者接着完成未做部分；后者探索不同解法，把诊断、有效线索和失败证据供下一次尝试参考，而不是自动合并各份补丁。Agent 负责提出与验证修复，人核对旧行为及剩余目标；仅延长执行却没有新增有效进展，或新增投入不值得，就撤回额外重试，重新定位缺口。

**比较过的领先候选是保工作区续做，以及多轨迹摘要选择后重新生成。** LoopsBench 与 Meta 等的同题研究分别支持这两种投入方向；后者不是在旧补丁上继续改，前者也不保证每轮已验收。日常默认仍是原生窄修，整套多候选选择仅 👀 评估。**依据**： LoopsBench、Meta 同题研究与[续做 vs 多候选比较](research/2026-10-12-baml-and-review.md#p38补充未完成与诊断失败选择不同的再投入)、[维护审计配置数据](research/2026-10-12-baml-and-review.md#p38同题维护审计的配置比较)；核实 2026-10-22。

## 2. 价格快照（API 美元/百万 token）

**先看口径：下表是 API 单价，不能换算订阅内任务数或额度百分比。** OpenAI 条目为 Standard、单请求输入不超过 272K token 的基础档；Claude Haiku 5.5 按总输入是否超过 100K 分档。缓存写入、长上下文与速度附加费见「表中未展开的计费维度」；其他历史条目回各自来源确认。

| 模型 | 输入 | 缓存读取 | 输出 | 核实日期 |
|---|---|---|---|---|
| **Claude Haiku 5.5**（Standard） | $0.10（总输入 >100K：$0.50） | $0.01（>100K：$0.05） | $0.50（>100K：$2.50） | 2026-10-11（UTC+8） |
| GPT-6 Luna（Standard ≤272K） | $0.10 | $0.01 | $0.50 | 2026-10-15 |
| [GPT-6.1 Terra](#terra-effort-evidence)（`gpt-6.1-terra`，Standard ≤272K） | $1 | $0.05 | $5 | 2026-10-27 |
| Mistral Large 4（预览，限时价） | $0.68（原价 $1.36） | $0.07 | $2.09（原价 $4.18） | 2026-10-15 |
| GPT-6 Sol（`gpt-6-sol`，Standard ≤272K） | $2 | $0.20 | $10 | 2026-10-11（UTC+8） |
| [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)（`gpt-6.2-sol`，Standard ≤272K） | $2 | $0.10 | $10 | 2026-11-19 |
| GPT-6.1 Sol（`gpt-6.1-sol`，Standard ≤272K） | $2 | $0.10 | $10 | 2026-10-11（UTC+8） |
| Grok 4.7（基础档 ≤200K） | $2 | $0.50 | $6 | 2026-10-15 |
| **Claude Sonnet 5.5** | $2 | $0.10（2026-10 减半） | $10 | 2026-10-15 |
| [Gemini 4 Hydrogen](https://ai.google.dev/gemini-api/docs/pricing#gemini-4-hydrogen)（`gemini-4-hydrogen`，1M） | $1.50 | $0.075（隐式） | $7.50（含 thinking） | 2026-12-05 |
| [Gemini 4 Neon](https://ai.google.dev/gemini-api/docs/pricing#gemini-4-neon)（`gemini-4-neon`，1M） | $3 | $0.15（隐式） | $15（含 thinking） | 2026-12-05 |
| **Claude Opus 5.5** | $4 | $0.20 | $20 | 2026-12-05 |
| [Gemini 4 Carbon](https://ai.google.dev/gemini-api/docs/pricing#gemini-4-carbon)（`gemini-4-carbon`；Argon 12-15 起并入） | $4 | $0.20（隐式） | $20（含 thinking） | 2026-12-05 |
| **Claude Fable 5.2**（`claude-fable-5-2`，Standard） | $8 | $0.20 | $40 | 2026-12-05 |
| [**GPT-6.2 Astra**](https://developers.openai.com/api/docs/pricing#latest-models)（`gpt-6.2-astra`，Standard ≤272K） | $8 | $0.40 | $40 | 2026-12-05 |
| GPT-6 Astra（`gpt-6-astra`，Standard ≤272K） | $10 | $1 | $50 | 2026-12-05 |

### 表中未展开的计费维度

- **自建 GPT-6.2 API**：`gpt-6.2-sol`／`astra` 升级多轮循环勿只换 ID；按[迁移指南](https://developers.openai.com/api/docs/guides/latest-model)保工具与 reasoning 顺序并[核推理项未丢](decisions/context-management.md#responses-reasoning-continuity)。[Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol#pricing)／[Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra#pricing) 单次输入 >272K 时**整次请求**输入／缓存 ×2、输出 ×1.5——Sol Standard 300K 未缓存＋10K 输出计 $1.35 而非 $0.70；Fast ×2，Ultrafast 至 2027-02-28（PT）×3、后 ×6（2026-11-22 价表，不套订阅）。欧盟驻留核[速度与地区](18-team-adoption.md#3-准入与数据政策)，勿套 6.1 Sol Ultrafast。
- **Fable 5.2**：标准 5 分钟／1 小时缓存写入分别为 $10／$16，读取 $0.20／百万 token；Fast 输入／输出为 $16／$80，不等于提高 effort。Anthropic 路线的交互 Code 要在 5.2 上明确启用 `/fast`，旧 `fastMode: true` 不能当作已启用凭据；Google Agent Platform 的 Fast 需 v2.1.322+，按其独立入口配置。按实际供应商价表核账，不把“最多 2.5 倍输出速度”当整项任务提速。依据：[官方模型价表](https://platform.claude.com/docs/en/models/fable-5-2/overview)、[Fast 入口与价格](https://code.claude.com/docs/en/fast-mode)；核实 2026-11-12。
- **Terra**：Standard 的 30m／12h 缓存写入分别为 $1.25／$2.50；总输入 >272K 时，整次请求的输入／缓存费率乘 2，输出乘 1.5。Fast 为 Standard 的 2 倍，Batch／Flex 为一半；不能把 Sol 的 Ultrafast 可用性套给 Terra。
- **长上下文与速度**：`gpt-6-sol` / `gpt-6.1-sol` 的 Standard 基础档 **30m** 缓存写入均为 $2.50/百万 token。总输入 >272K 时，整次请求的输入/缓存费率为基础档 2 倍，输出为 1.5 倍。API Fast 为适用 Standard 费率的 2 倍；`gpt-6.1-sol` Ultrafast 为 6 倍；Batch/Flex 为一半。不要把 6.1 的缓存价或 Ultrafast 可用性套给 6 Sol。精确模型页见本节末。
- **Luna／Astra 与 Grok**：Luna／Astra 的基础 **30m** 缓存写入分别为 $0.125／$12.50；总输入 >272K 时同样对整次请求收取输入／缓存 2 倍、输出 1.5 倍。Grok 4.7 在 >200K 时另计，长上下文预算须查对应地区的价表，不能沿用基础行。
- **OpenAI 缓存 TTL**：先保留默认 `30m`；稳定前缀需隔数小时复用时，才试 `12h`；复用不足以抵消写入成本就退回 30m。GPT-5.6 及以后模型在 Responses API 用 `prompt_cache_options.ttl` 选择；写入分别按普通输入价的 **1.25／2.5 倍**计，替代而非叠加普通输入价，读取单价不变。Standard ≤272K 的 12h 写入：6.1 Sol $5、Luna $0.25、Astra $25／百万 token。最低寿命保障的是缓存读计价资格，**不是每次复用 KV 或更低延迟的保证**；也不外推订阅内 Codex／Work。核对见 [补核](research/2026-10-10-audit.md#s1h--2026-10-21-api-缓存寿命与写入预算)。
- **Haiku 5.5 门槛**：100K 门槛包含缓存读取与写入，逐请求判断，不是整段会话累计值；缓存写入还区分 TTL。完整规则见本节依据。
- **Gemini 4（Carbon／Neon／Hydrogen／Argon）**：全系仅支持隐式缓存，命中按输入价的 **5%** 计费（优惠 95%），不支持显式 `cachedContents`／`caches.create`；`gemini-4-argon` 促销期已于 11-30 结束，12-01 起按 `$4 / $20` 计费并于 12-15 自动路由至 `gemini-4-carbon`。Batch 半价，Google Search Grounding 超出每月共享免费额度（5,000 次）后按 `$14 / 1,000` 次另计。

### 价格变化怎么读

- **Haiku 5.5 降价不等于任务总成本下降**：对比 Haiku 4.5 的 Standard 输入／输出 $1／$5，上表 ≤100K 档下降 **90%**，>100K 档下降 **50%**，不是统一 75%。官方模型页确认 1M 上下文；系统卡 §8.9.3 的 OSWorld 72.4% 是检查点部分得分，严格成功率为 37.1%，均非本项目实测；自建 computer-use 先核第 1 节的接口迁移条件。
- **Mistral Large 4 仍按预览候选比较**：上表限时价不能当长期预算，参数规模、厂商领先主张和社区好评不能证明本任务更划算；模型与发布条件回官方页核对（见本节依据）。
- **降价必须指定比较对象和计费项**：Opus 5 的 Standard 输入/输出 $5/$25 → Opus 5.5 $4/$20，下降 **20%**。“同档模型整体下降 40–50%”缺少固定样本与统一口径，不作为市场统计；“达到 Fable 5.1 水平”保留为厂商能力主张，不能据此认定所有任务质量等价。

### 缓存与总成本

- **缓存收益看实际复用**：长且稳定的前缀在有效期内反复命中时，可降低重复输入成本；折扣按模型价表，不统一按十分之一。Claude 缓存指南的 5 分钟／1 小时写入分别按普通输入价的 1.25／2 倍收费；未复用的写入、缓存重建以及输出、工具与返工仍计入整项任务成本。先查实际命中与总费用，不为保缓存拒绝必要的模型调整。
- **失效排查按厂商与配置**：Claude 缓存指南说明，更改顶层 `output_config.effort` 会使消息缓存失效，对工具/系统缓存的影响依模型而异；显式写出原默认值不算变化，支持逐消息 effort 的模型也有保留前缀的路径。模型切换、前缀改动和 TTL 是排查因素，不能一概断言每次修改都会清空全部缓存。当前 Claude Code 成本文档将缓存统计放在 `/usage` 的 Session 区；它覆盖主会话，不能当作全部子 Agent 的合计。
- **先分开记子任务、摘要调用和订阅扣额。** 某后台密集型团队统计一周内 `agent_summary` 占 API 估算成本 16.4%、请求数 19.7%（[原始统计](https://news.ycombinator.com/item?id=50284256)）；[Anthropic 工程师回应](https://news.ycombinator.com/item?id=50284699)指出约 30 秒一次仅针对忙碌后台 Agent，其遥测样本按 API 价估算总体约 2%、终端约 6%（均非订阅实扣）。
- **确因等待导致缓存反复重建，再单独试 TTL。** 某社区帖报告改用长 TTL 后缓存重写占比从约 8% 降至低于 2%（[原帖与讨论](https://www.reddit.com/r/ClaudeCode/comments/1xuqnnc/i_tested_anthropics_one_agent_with_skills_beats_a/)）；[官方环境变量](https://code.claude.com/docs/en/env-vars)自 2.1.242 起支持 `5m` 或 `1h`，但 `1h` 写入单价更高，对照时须比总耗时与实际扣费。
- **Harness 开销看完整任务**：[Systima 历史实验](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)与[本仓旧实验](19-experiments.md#3-e1固定开销)记录的是含缓存的原始输入量，不能当普通输入账单、订阅消耗或当前客户端成本排名。先定位实际负担，再比较质量、返工与含缓存总成本，配置范围和当前诊断见 [S1c](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)。

#### 长会话缓存保前缀与成本排障决策表

| 场景／症状 | 核心判断与量化门槛 | 首选动作 | 离线核验／边界 |
| :--- | :--- | :--- | :--- |
| **每轮前缀都记入写入、读取始终为 0** | 系统提示混入动态时间戳、中途增删/重排工具或改写 `description`/schema，含 Gemini `tools[*].functionDeclarations`、MCP `properties` 键序抖动、GPT-6.2 Responses 顶层 `instructions` 未迁至 `input[0]` `developer`、或前缀低于最小门槛：Claude 5.5 `512` / OpenAI `1,024` / Gemini 4 `4,096` tokens | 剥离静态前缀时间戳；锁定工具顺序、描述与 MCP schema 键序；核对真实 `usage` 缓存读字段 | 运行 [`audit_prompt_cache.py --audit-trace`](../experiments/prompt-cache-cost-audit/README.md) 扫描 API 请求流、Claude `stream-json`/会话日志、Codex `exec --json`、OTel `{spans:[...]}` 或 [22 · A/B 导出臂](22-agent-evaluation.md)（见[五仓与真实轨迹实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)） |
| **短对话／单次调用要不要开显式缓存** | Anthropic 5m（`1.25×` 写 / `0.05×` 读）第 **2** 轮回本；1h（`2.0×` 写）100% 命中需第 **3** 轮回本，命中率降至 `45.21%` 时需第 **4** 轮；单轮必亏 `+25%` / `+100%` | 单轮与 ≤2 轮短请求不加显式写断点；>5 分钟停顿高频复现且会话 ≥4 轮再切 1h TTL | 若前缀每轮失效，50 轮 Sonnet 5.5（20K 前缀+1K/轮）反由 \$2.10 涨至 **\$2.60**（正常命中可降至 **\$0.248**） |
| **多厂商隐式命中率与子 Agent 冷前缀落差** | Requesty 2026-11 遥测：Anthropic `80.41%`、OpenAI `76.06%`、Vertex Gemini `45.21%`；本仓真实 Claude Code 轨迹中单会话缓存读占比约 `88%–94%`，派生冷子 Agent 首轮回落至 `~60%`；改 `thinkingConfig` / `reasoning_effort` / `output_config.effort` 会令缓存失效 | 按实测命中率做预算，40M token Hydrogen @45.21% 为 \$34.23 而非 \$3.00；会话内固定推理档，避免短任务滥开冷子 Agent | 详算与 32 项自测见 [缓存核查](research/2026-12-12-prompt-caching-prefix-stability-and-cost-math.md) 与 [真实轨迹实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)；**云端实扣、跨机驱逐与订阅折算标「未验证」** |

**依据**｜2026-12-05 复核官方价表；2026-12-12 增补 Prompt Caching 实证核查：
- **Anthropic**：[Claude 价格](https://platform.claude.com/docs/en/about-claude/pricing) · [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview) · [系统卡 §8.9.3](https://www-cdn.anthropic.com/e1080d6bf5ae2018ea3c2f414064be03232f5be5/Claude%20Haiku%205.5%20System%20Card.pdf#page=128) · [Claude 缓存指南](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · [Claude Code 成本](https://code.claude.com/docs/en/costs)
- **OpenAI 与其他**：[Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) / [Sol](https://developers.openai.com/api/docs/models/gpt-6-sol) / [6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol) / [Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) / [Astra](https://developers.openai.com/api/docs/models/gpt-6-astra) · [OpenAI 缓存指南](https://developers.openai.com/api/docs/guides/prompt-caching) / [价表](https://developers.openai.com/api/docs/pricing) · [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4) · [Grok 4.7](https://docs.x.ai/developers/models/grok-4.7) · [Gemini](https://ai.google.dev/gemini-api/docs/pricing)
- **2026-11/12 缓存算术与命中率实证**：[Straitly 2026-12-01](https://straitly.ai/prompt-caching-savings) · [Requesty 2026-12-04](https://www.requesty.ai/blog/gemini-context-caching) · [TrueFoundry 2026-11-30](https://www.truefoundry.com/blog/claude-prompt-caching-cost-math) · [本仓离线审计与核查](research/2026-12-12-prompt-caching-prefix-stability-and-cost-math.md)（核实 2026-12-12）

<a id="gpt-62-responses-cache-compare"></a>

### GPT-6.2 自建 Responses：缓存异常先比较请求形状

**固定指令反复被记为未缓存时，先检查它在 Responses 请求里的位置：**
- **`instructions` 不进缓存前缀**：[OpenAI 缓存指南](https://developers.openai.com/api/docs/guides/prompt-caching#how-prefix-matching-works)明确自 GPT-6.2 起，顶层 `instructions` 排在可缓存前缀之后，重复发送仍按普通输入计费。
- **对照与修复路径**：在相同模型与工具配置下，将固定系统指令改放到 `input` 首条 `developer` 消息（切勿两处同时发送），从次轮 `usage.input_tokens_details.cached_tokens` 核验命中并连同首轮写入费比较总账单；OpenCode 用户直接升级至 `v2.3.2+`（当前最新 `v2.4.5`）即可自动获益，原生 Codex／Work 无需手动调整 API 字段。

OpenCode 维护者用约 9.2k token 的固定指令与五个工具做对照：API key 路径上，6.2 Sol 的第二步，旧形状读取 0 个缓存 token，新形状读取 9,632 个（总输入分别为 9,670／9,663）。6.1 Sol 在同组两种形状都能命中。**如果指令需要逐轮替换，别整块搬到历史里。** `previous_response_id` 不继承顶层 `instructions`，而头部消息属于历史；迁移后核下一轮与压缩后是否仍只用当前指令、不重复注入。没有确认行为与用量改善就保留旧配置。

依据：[OpenCode 请求与实测对照](https://github.com/anomalyco/opencode/pull/64542)、[续接与压缩变更](https://github.com/anomalyco/opencode/pull/64544)、[v2.3.2](https://github.com/anomalyco/opencode/releases/tag/v2.3.2)、[Responses 参数契约](https://developers.openai.com/api/reference/resources/responses/methods/create)、[原使用者反馈](https://github.com/openai/codex/issues/62312)。2026-11-20 核（仅针对 Responses API，不外推订阅扣额）。

<a id="同模型换推理档保留缓存前缀"></a>

### 同模型换档：保留缓存前缀

**✅ 同一长任务只换推理投入，先保留已有上下文，不为保缓存全程锁档。** 自建 GPT-6 Responses、standard 单 Agent 集成可保持请求级 `reasoning.effort` 原值，在两次响应之间、下一条用户消息前追加 `configuration_update`，只改目标 effort；使用 `previous_response_id` 保留更新，手动回传历史则保留其原位置。这保持原前缀的缓存复用条件，不保证命中、提速或更低总费用。现成 Codex／Work 用户使用产品档位入口，不把这些 API 字段当作客户端操作说明。

**先分清压缩入口。** 换过 effort 或输出格式的历史可用服务端自动压缩；`truncation: "auto"` 不是该入口，仍不接受含更新的历史。

| 压缩方式 | 下一轮怎样接回配置 |
|---|---|
| `/responses` 的 `context_management` 自动压缩 | API 在 `compaction` 后附一条新 `configuration_update`，分别保留最新明确的 effort 与输出格式。手动回放时按原顺序保留这两项；用 `previous_response_id` 时历史部分只传新输入，不自行裁剪。 |
| `/responses` 显式 `compaction_trigger` | 把 trigger 放在本轮输入末尾，旧更新保留；返回的摘要不会附新更新。在摘要之后、下一条用户消息之前，自行追加一条含所有已改字段的更新；用响应 ID 续接时历史部分只发新更新和用户消息。显式摘要不恢复旧 `additional_tools`，重给下轮需要的工具。 |
| 独立 `/responses/compact` | 仍拒绝含更新的历史，包括通过 `previous_response_id` 继承的。要用此入口，从完整历史保存最新显式字段，仅滤掉配置更新项再压缩；保留返回的整个窗口，再补一条合并更新及新用户消息。后续请求保持原请求级基线，并重给所需工具。 |

**核实际送入和保留的更新项，不只看响应的 `reasoning.effort`。** 该字段仍报告请求基线。官方显式压缩示例允许 effort 与格式各占一条相邻更新；恢复时合成一条，不据此推断重复更新同一字段的行为。原生 Codex 的[基线与档位记录](research/2026-10-10-codex-continuity.md#4-2026-10-11-追查有相关修复不等于整个问题已解决)不是这套 API 行为的验证。

**依据**：[官方换档与限制](https://developers.openai.com/api/docs/guides/reasoning#change-reasoning-mid-conversation)、[自动压缩](https://developers.openai.com/api/docs/guides/compaction#server-side-compaction)、[显式与独立压缩](https://developers.openai.com/api/docs/guides/compaction)、[缓存指南](https://developers.openai.com/api/docs/guides/prompt-caching)；2026-11-21 核。

<a id="21-新类别决策模型2026-09-起"></a>

### 2.1 决策模型：有限选项不等于可以放心执行 🧪

**何时值得加**：已有反复出现的分类、候选路由或检查项预筛，选项含义清楚、需要理解自然语言，而规则或当前模型有具体质量、等待或成本缺口时，再比较决策接口；现有方案够用就保留。不把开放式规划整体改成一次选项打分。是否保留，看本任务误判、复核量及包含失败与升级的总成本；节省被漏报或复核抵消就撤回。评分与执行边界详见 [S1d](research/2026-10-10-audit.md#s1d--2026-10-16-决策接口的评分与执行边界)。

**先辨分数，再定阈值**：Clef 模型卡说明选项 logits 经 softmax 得到概率；Jev 的 Choice confidence 则是从分布计算的集中程度，不能直接读成正确率，也不把其公式套给其他接口或 Score 题型。用本项目有可靠标签的样本检查误报、漏报及阈值下的覆盖率，按错误代价定路由／复核条件；训练时做过校准、输出合法或与强模型一致，都不证明目标任务正确。OpenAI 指南也要求按应用标签与误报／漏报代价设阈值。

**回退和授权由程序守住**：类别不全时留 `other`／“以上皆非”；缺证据、低于已验证阈值或接口拒绝时，补信息、升级或交人复核，不把这些状态算执行成功。OpenAI API 可逐题返回 `refusal`，同请求其他题仍可能正常作答，应逐项处理。动作还须通过当前状态、参数和权限检查；高分不会新增授权，也不能跳过原本必需的确认。

**依据**： [Clef 模型卡](https://huggingface.co/Cloudflare/clef#model)、[Jev Choice confidence](https://docs.typesafe.ai/confidence)、[OpenAI 决策指南](https://developers.openai.com/api/docs/guides/decisions#interpret-the-answers)、[OpenAI 决策 API](https://developers.openai.com/api/reference/resources/decisions/methods/create)； 采用边界与执行条件（见 [S1d](research/2026-10-10-audit.md#s1d--2026-10-16-决策接口的评分与执行边界)）；核实 2026-10-16（UTC+8）。

<a id="22-多模型分级路由与级联门槛"></a>

### 2.2 编码 Agent 多模型分级路由 vs 级联：缓存、静默错改与实测门槛 🧪

**单会话长上下文优先保留热缓存主力模型；多模型降本靠“按角色隔离前缀”而非中途切模型；廉价→前沿级联须同时具备强本地测试预言机与足够实付单题价差。** 推导与配对实测见[配对级联实测](research/2026-12-12-model-cascade-real-paired-replay.md)、[路由 vs 级联核查](research/2026-12-12-model-routing-vs-cascading-audit.md)及[多客户端轨迹与 Monorepo 实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md)，可用[路由/级联仿真与配对回放器](../experiments/model-routing-cascade-sim/README.md)直接回放 Claude Code `stream-json`、Codex `exec --json` 或成对轨迹目录。

| 策略 | 适用门槛 | 反直觉陷阱与硬撤回条件 |
|---|---|---|
| **统一热缓存前沿／主力模型** | 长会话共享前缀大（≥60K–100K token）、轮间间隔在缓存 TTL 内（常见 5 分钟）、缺少自动化本地测试预言机、或前沿/廉价实付单任务价差 `< 3×` | Claude Code 官方文档将 `/model` 切模型与 `opusplan` 模式切换列为 Prompt Cache 失效动作；中途切便宜模型导致冷写＋切回二次冷写，总账单反超热前沿 |
| **按角色分级路由（隔离前缀）** | 规划/架构留前沿、边界清晰的实现用中档、纯只读文件导航/日志检索拆给**独立短前缀轻量子 Agent**；Augment Code / Splunk 实践报告相对全前沿省 30%–60%，属厂商案例 | ⛔ **禁止把 `plan` 降级到弱模型**：规划单轮只省几美分，一旦方向错位引发下游返工，放大成本远超差价；不把“相对全前沿省 50%”外推为相对固定中档也有同等降幅 |
| **廉价 → 前沿级联（Cascading）** | 必须具备**强本地确定性验收（单测/复现脚本/类型检查）**，且**按前沿费用加权的升级占比 $w_{\text{esc}}$** 明显低于均值盈亏点 $p^*_{\text{avg}} = 1 - \sum C_{\text{cheap}} / \sum C_{\text{frontier}}$ | ⛔ **两类实测失灵**：① **无预言机静默错改**——仅靠 `exit_status != Submitted` 升级触发率为 `0%`，廉价模型静默提交错补丁率达 `30%–45%`；② **难易度选择偏差**——廉价答错的难题在前沿上单题贵 `1.75×–2.75×`，即便 $p_{\text{real}} < p^*_{\text{avg}}$，只要 $w_{\text{esc}} > p^*_{\text{avg}}$ 仍会反亏 |

**40 题 MIT 公开 SWE-bench Verified 真实跨模型配对回放**：`tarsur385/swebench-verified-trajectories`，均匀步长 40 题、4 模型 160 条轨迹。

| 模型对（实付单题价差） | Always-Frontier | 有预言机级联（Oracle） | 无预言机级联（仅退出码） | 关键纠偏结论 |
|---|---|---|---|---|
| `haiku-4.5-high` → `opus-4.6`，**1.77×**、Haiku 均 67.8 步 vs Opus 29.9 步 | 32/40（80.0%） / `$25.01` | 34/40（85.0%） / **`$27.66`（-10.6% 反贵）** | 28/40（70.0%） / `$14.12`（升级 0/40，静默错改 30.0%） | $p_{\text{real}}=30.0\% < p^*_{\text{avg}}=43.5\%$ 仍反亏，因升级题在 Opus 上贵 `2.75×` 推高 $w_{\text{esc}}=54.1\%$（`+24.1pp` 偏差税） |
| `gpt-5-mini` → `gpt-5.2-codex`，**11.72×**、Mini 均 19.6 步 vs Codex 35.5 步 | 29/40（72.5%） / `$21.58` | 31/40（77.5%） / **`$14.55`（+32.5% 真省）** | 22/40（55.0%） / `$1.84`（升级 0/40，静默错改 45.0%） | 虽有 `+13.9pp` 偏差税，$p_{\text{real}}=45.0\% \to w_{\text{esc}}=58.9\%$，但 11.72× 价差守住 $p^*_{\text{avg}}=91.5\%$，省钱且通过率 `+5.0pp` |

**未验证边界**：本仓配对回放复用上游公开轨迹或 [22 · A/B 评测](22-agent-evaluation.md) `--export-jsonl-dir` 两臂实测结果；`simulate` 亦直接兼容 SWE-bench / `.traj.json` / OTel 轨迹，见[十模块跨三仓实测](research/2026-12-17-budget-breaker-cache-and-routing-oss-trial.md)；**在线实时路由延迟、串行级联墙钟等待、跨供应商实时缓存命中率及自建分类器训练均标「未验证」**（独立盲评**「未评」**）。

**依据**：[tarsur385/swebench-verified-trajectories](https://huggingface.co/datasets/tarsur385/swebench-verified-trajectories)（MIT）、[Claude Code Prompt Caching 文档](https://code.claude.com/docs/en/prompt-caching)、[LiteLLM #50482](https://github.com/BerriAI/litellm/issues/50482)（2026-11-06）、[AI Engineer Model Routing](https://ai.engineer/topics/model-routing-and-llm-gateways)、[Augment Code Routing Guide](https://www.augmentcode.com/guides/ai-model-routing-guide)（2026-04-12 / 06-18）、[Khimananda Oli](https://khimananda.com/blog/llm-model-routing-and-cascading-cut-cost-without-cutting-quality)（2026-10-30）、[OpenChamber](https://openchamber.dev/blog/model-routing-coding-agents/)（2026-11-11）及本仓离线回归自测（22/22 通过）；核实 2026-12-12。

## 3. 订阅、额度与成本控制

**先按使用方式选计费：个人交互开发可用订阅，CI、批处理、团队计费与自建工具用 API 按量。**

| | 订阅：Claude Pro/Max/Ultra、ChatGPT Plus/Pro… | API 按量 |
|---|---|---|
| 成本 | 固定订阅费覆盖一定用量；额外 credits 另计，是否划算取决于实际任务 | 按适用 token 类别、速度及工具等用量计费 |
| 限制 | 按产品和计划区分；当前 Codex/Work Pro 无 5 小时限制，Plus 等有时间窗口额度，周限制也可能适用 | 速率限制及适用的账户/项目开销控制 |
| 适合 | 个人交互开发 | CI、批处理、团队计费、自建工具 |

**Codex / Work：速度看生成，消耗看计费入口。** 下表只写额度／credits，不是生成提速表。

| 速度（相对同一模型 Standard） | 订阅内额度消耗 | 另购 credits / Enterprise 按量 credits |
|---|---|---|
| GPT-6.2 Astra / Sol Fast | 2 倍 | 2 倍 |
| GPT-6.1 Sol / Terra、GPT-6 Astra / Sol / Luna Fast | 2.5 倍 | 2 倍 |
| GPT-6 Astra / GPT-6.1 Sol Ultrafast | 8 倍 | 6 倍 |
| GPT-6.2 Astra / Sol Ultrafast（以资格为准） | 6 倍 | 3 倍至 2027-02-28（PT），此后 6 倍 |

**6.2 的 Ultrafast 最多是 4.5 倍生成速度，不是任务快 4.5 倍。** 官方对 Astra Fast 给约 1.5 倍生成速度，未在同页给 Sol Fast 独立倍率。先用 Standard 观察生成与工具各占多久：例如 20 分钟里只有 5 分钟在生成，即使生成达到 4.5 倍、其他阶段不变，整单仍需约 16 分钟。若等待主要在构建、测试或返工，先改这些环节。

Pro $200 包含 **Codex 的 GPT-6.2 Sol Ultrafast**，不含 6.2 Astra Ultrafast。表内倍率均直接相对同模型 Standard，Fast 与 Ultrafast 不相乘；6.2 的 3 倍优惠只适用于表列合资格的额外用量，不把订阅内的 6 倍变成 3 倍。

依据：[生成速度](https://learn.chatgpt.com/docs/agent-configuration/speed)、[消耗倍率](https://learn.chatgpt.com/docs/pricing#speed-multipliers)、[套餐资格](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)，2026-11-22 核读；时间是算例，未做提速实测。

API-key 计费另按 API 价表；不要由美元或 credit 单价估算订阅内可做任务数。Codex credits 无独立缓存写入收费，API 的缓存写入规则不能移植到 credits。Work 与 Codex 共享用量，任务上下文、推理、工具和缓存都会影响消耗；这里没有读取任何用户账户额度。

**关闭自动充值，不会保护已有 credits。** 个人套餐的 Work／Codex 先用套餐额度，耗尽后继续运行可自动扣已有 credits；自动充值只控制是否自动买新的，“先问我”的保存指令不提供计费确认。长任务开跑前先在「设置 → 用量」核对套餐剩余、credits 余额和自动充值状态；并行任务可能先用尽余额，已启动的任务收尾时仍可能让余额变负。[官方用量与自动充值说明](https://help.openai.com/en/articles/12642688-using-credits-for-flexible-usage-in-chatgpt-personal-plans)。

**ChatGPT 订阅内用量与赠送的 API credits 走两条独立账本：**
- **API 赠额抵扣边界**：符合资格的 Pro／Business 在关联 API 组织激活权益后，赠额可抵扣该组织的 Responses、Decisions 等 API 调用，但**不抵扣 API-key 登录的 Codex**，也不增加登录态 Codex 额度；赠额耗尽后自动扣减已购 API credits。
- **SIWC 订阅直连边界**：Sign in with ChatGPT（SIWC）消耗的是用户自身订阅额度，当前推理入口仅限 Responses API，不可将 Decisions API 混入 SIWC 路径。依据：[官方 API 赠额覆盖范围](https://developers.openai.com/api/docs/guides/chatgpt-api-credits#what-the-credits-cover) · [SIWC 推理入口](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference#2-call-the-responses-api)，2026-11-19 核实。

**Claude：先分清 5 小时与周额度，再判断是否要升级。** 旧 Max 20x 已自动改名 Ultra，月费不变；不能把旧名称里的“20x”和当前“每周 10x”直接相除，得出额度减半。

| 网页订阅（月付、税前） | 5 小时窗口 | 每周额度（相对 Pro） |
|---|---|---|
| Pro：$20 | 有 | 基准 |
| Max：$100 | Pro 的 5 倍 | 5 倍 |
| Ultra：$200 | **已验证账户无此限制**；未验证仍有临时限制 | 10 倍 |

Ultra 是否已验证，看 **Settings → Usage**：没有 `Current session` 条即已验证；结账时的手机号验证不等于此项验证，后者由平台自动完成。无 5 小时限制仍有周额度。按任务查看实际剩余额度，不换算成固定工作天数。

**Fable：Pro／Team 标准席按用量付费，不再按发布优惠估算。** 5.2／5.1／5 共用 Fable 周限；Max／Ultra 与 Team 高级席可在常规周额度内用到 50%，不是额外额度。Pro／Team 标准席的限时纳入已于 2026-11-16 23:59 PT 结束，当前按已开启的 usage credits 计费。依据：[套餐规则](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan)、[已结束的优惠](https://support.claude.com/en/articles/17506494-claude-fable-5-2-launch-offers)；核实 2026-11-22，未读取账户。

**API 赠额是另一笔额度**：当前 Max 每月 $100、Ultra $200、Team 共享最多 $500；不能充值交互 Code 的订阅额度。价格卡的“比 Max 多 $100”是在比较当前档位，不能据此推出同一套餐的赠额翻倍；领取、运行入口和超额计费见 [18 成本治理](18-team-adoption.md#5-成本治理)。

**依据**： [订阅价表](https://claude.com/pricing)、[Ultra 更名、额度与验证说明](https://support.claude.com/en/articles/17728952-what-is-the-ultra-plan)、[API 赠额](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)； [读者把更名视为减半的讨论](https://news.ycombinator.com/item?id=50314228)； 对齐计量窗口后选择；核实 2026-10-31（UTC）。

**`Usage limit reached · wrapping up` 是有限收尾，不是整项完成保证。** 达到 5 小时限额时，已在进行的响应才可能获得小额、有上限的收尾用量；限额后新发的消息不适用，收尾仍计入周额度。已开启 usage credits 时，先用收尾额度，再依原费率、用量设置与开销上限继续付费；此功能不会自动开通 credits。

资格要求 Claude 账户登录、Code v2.1.277+，并受账户／组织存续时间和分批开放限制；API key、第三方云和 Claude 普通聊天不适用。Pro 每周最多一次；Max、仍有临时 5 小时限制的 Ultra、Team Premium 可在周额度内触发。它不是保证权益，不能作为无人值守任务必能收尾的前提。

**依据**： [Wrap-Up Allowance 的条件与计费顺序](https://support.claude.com/en/articles/17040437-claude-code-wrap-up-allowance)、[订阅使用说明](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan)； [收尾提示不再出现的原帖](https://www.reddit.com/r/ClaudeCode/comments/1xa1dxc/was_graceful_ending_of_the_session_silently_killed/)。核实 2026-11-01（UTC）。

**2026 下半年的变化**：

- **Pro 200：购买时查当前套餐与用量，不再沿用 10-17 的过渡说明。** 原核读时官方定价页列出 $100／$200／$500 月费档及 Pro 无 5 小时限制；6.2 的 Ultrafast 资格见上表。这些不是无限用量承诺。旧“10-29 后转较低额度”的条件只保留在[历史核查](research/2026-10-10-audit.md#pro-200-新旧订户条件2026-10-17-补核)，不作为现行购买建议。社区讨论见 [11 社区体感](11-community-pulse.md#7-中文社区额度与交付自述)，实际限额以官方实时定价页为准。依据：[官方 Pricing](https://learn.chatgpt.com/docs/pricing)，核实 2026-10-31（UTC）。
- **GPT-5.5 已从 ChatGPT 登录的 Codex 退役**：2026-10-14 19:00 UTC 起生效；OpenAI API 和 API-key 登录的 Codex 不受影响。受影响配置按当前可用模型与任务需要替换，不统一指定继任型号，见 [Codex 选择](01-agents/codex.md#2-模型按任务与实际用量选择)。
- **Claude 订阅耗尽速度只有历史个案**：版本、任务与套餐不同，不能据此推定当前普遍可用天数；范围见 [Claude](01-agents/claude-code.md#6-已知问题与社区反馈)。

**控制成本的做法** ✅：
1. 先查原生状态和服务商账单；需要历史定位时，按[下节边界](#31-查异常消耗ccusage-只补历史诊断)试用 ccusage，不把估算当结算；
2. 无关任务之间 `/clear`；同任务续接比较恢复费用与新开遗漏／返工，Claude 的休眠恢复额度警告不是必须清空历史。腾空间再选 `/compact`，它本身也要读上下文；具体选择见 [Claude](01-agents/claude-code.md#33-并行与自动化5-种并行方式)与 [03](03-context-engineering.md)；
3. **按任务选择子 Agent**：只拆可独立验收或需隔离冗长输出的支线；共享背景多、频繁往返的小任务留主会话；怀疑开销来自委派时，分别核缓存写入、等待和摘要调用（边界见[缓存与总成本](#缓存与总成本)与 [08](08-multi-agent.md)）。历史小任务的输入量倍率不能当当前费用或额度倍率；
4. 让嘈杂的命令安静输出（加 quiet 参数），或者放到子 Agent 里跑；
5. **👀 分流先比较固定分工，再评动态路由**：大量读取／模式化生成有明确负担、结果可检查时，可试轻量 worker；Spotify 约 90% 仅指主模型侧读取上下文节省。重复仓库 issue 可比较“固定便宜模型＋核对过的定位证据”：Scrouting 中该组合与路由版同分且略便宜，但不证明一般等效。路由须相对固定分配有新增收益；把探查、验收与返工计入，无净收益就撤回。见 [原方法、消融与反例](research/2026-10-10-audit.md#s1e--2026-10-16-轻量模型分流与主模型侧节省)。
6. **给按量计费设预算与停用边界**：有开通权限的 Agent 可能产生额外费用；AWS 新体验项目和 GCP 合资格服务已有 spend limit / spend cap，但适用范围和超额计费不同，不能视为所有云服务通用的硬性封顶（见 [18 第 5 节](18-team-adoption.md#5-成本治理)）。

**路由对照要包含本来会用的固定模型，即使它不在路由候选池。** 让 Agent 比较同题质量及含分类、切换缓存、失败重试的总投入；人按实际替代方案决定是否保留。9-26 公布的试验中，比最贵模型便宜的路由仍输给固定中价模型；这是单轮文本反例，仓库修改还要另验。见[原生路由、开源正反例与计费范围](research/2026-10-12-community-source-records.md#p82动态路由先选对固定基线)。

**依据**： [Codex Pricing](https://learn.chatgpt.com/docs/pricing)（2026-10-10 UTC）、[Pro 历史核查](research/2026-10-10-audit.md#pro-200-新旧订户条件2026-10-17-补核)（2026-10-17，非现行购买依据）、当前模型文档（2026-10-15）、[Claude 价格](https://platform.claude.com/docs/en/about-claude/pricing)（2026-10-11／2026-10-15）； [Claude 订阅耗尽报告](https://github.com/anthropics/claude-code/issues/26271)（2026-10-15）； Spotify／Scrouting 分流实验； 购买边界、成本控制与路由采用（2026-10-22）；核实 2026-10-22。

### 3.1 查异常消耗：ccusage 只补历史诊断

**🧪 原生状态无法解释历史异常时，再试 ccusage。** 当前会话先查 Codex `/status`、`/statusline`，实际结算看服务商；ccusage 补日/月/会话报告，已知 UUID 可用 `ccusage codex session --id <完整UUID> --json` 定位。只读获准的脱敏日志，能解释差异才保留；本地读取不授权上传。实验性适配无法补回缺失日志，token、估算成本、实扣与剩余额度不能互换；[计量复核](research/2026-10-13-session-usage-metrics.md)记录缓存分项与修复链，速度另见 [17](17-troubleshooting.md#会话用量与速度不能混算)。

### 3.2 多账号与网关：先区分显式切换和请求调度

**Magpie：👀 评估自动多账号调度。** 基线是官方登录与明确的账号/项目边界；多个已授权个人账号确有配额分担需求，才评估按配额调度、会话黏性与指定账号。会话黏性不是硬隔离、额度阈值也不保证绝不超额；须核对真实请求账号与凭据流向，公司任务不自动 fallback 到个人订阅。

**CC Switch：👀 评估显式账号与供应商切换。** 官方登录及独立配置已够用就不加；需要统一管理时，比较独立账号卡与切换后重启。4.0 已有 Routing 与 Aggregation，不能仅按直连切换器比较；官方 ChatGPT 卡排除自动 failover。切换卡片不会让已运行旧进程自动换身份，登录包写入与 OAuth 代理的账户/条款风险须单独审查，不让两个管理器同时改配置。

**依据**：[Magpie 账户选择](https://github.com/yetone/magpie/blob/main/docs/reference.md#how-magpie-picks-an-account)、[#1295](https://github.com/yetone/magpie/issues/1295)；[CC Switch 3.20.0](https://github.com/farion1231/cc-switch/blob/main/docs/release-notes/v3.20.0-en.md)／[4.0.0](https://github.com/farion1231/cc-switch/blob/main/docs/release-notes/v4.0.0-en.md)／[供应商风险](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/2-providers/2.1-add.md)、[Codex 命令](https://learn.chatgpt.com/docs/developer-commands?surface=cli)、[ccusage 指南](https://github.com/ccusage/ccusage/blob/main/docs/guide/codex/index.md)；核实 2026-10-12。

## 4. 国内 Coding Plan

**🧪 先确认使用资格和用途，再比较月费。** 兼容 Anthropic／OpenAI 协议不等于通用 API 额度：先核套餐允许的工具、用途和专用 endpoint。下面只把已核条件用于选型，不以社区能力评价决定迁移。

| 厂商 | 说明 |
|---|---|
| 智谱 GLM | 官方政策限订阅者本人及官方支持工具；FAQ 列 GLM-5.3／5.3-Flash 与专用 endpoint，不能把协议兼容视为任意客户端均获许可 |
| Kimi | 中国区新套餐 Code 从 Plus ¥99/月起；Go ¥49/月不含 Code。存量 Andante 等保留原资格，不能按新套餐名称推断老用户权限；官方套餐表见本节依据 |

Kimi 新套餐无周限制，仍受滚动 5 小时限制与月度共享 credits 约束；使用规则限个人交互使用，脚本批处理等非交互自动化应改用适用的平台 API。价格、资格与用途须分别核对，CLI 提供非交互参数不代表订阅允许该用途。

MiMo、DeepSeek、MiniMax、百炼仍是可另行比较的候选；其当前套餐未核，不保留“第一”“很便宜”等缺少同口径比较的购买依据。

**注意**：
- 换成第三方模型后，Claude Code 的部分功能（如 auto mode 分类器）可能不可用或效果不同。
- 除模型 endpoint，还要核客户端、快照和遥测的外发路径；旧客户端事件不能外推为当前所有版本的行为，历史案例及修复范围见 [13](13-frontier-radar.md)。
- 多个服务商之间切换：先判断是显式切换还是请求调度，见[账号与网关边界](#32-多账号与网关先区分显式切换和请求调度)。比较网站：[codingplan.org](https://codingplan.org/en)。

**依据**： [智谱使用政策](https://docs.z.ai/devpack/usage-policy)、[智谱 FAQ](https://docs.z.ai/devpack/faq)、[Kimi 套餐表](https://www.kimi.com/en/help/membership/membership-overview)、[Kimi 使用规则](https://www.kimi.com/en/help/kimi-code/community-guidelines)（2026-10-15）； 选择与数据边界（2026-10-15）； [codingplan.org](https://codingplan.org/en)；核实 2026-10-15。

## 5. 本地 / 开源权重模型

**🧪 已有硬件且确需离线时，先评估本地；仅为省钱，不按模型参数或 token/s 买显卡。** 先固定量化格式、目标上下文、并发和 CPU／GPU 卸载方式，再比较完成同一任务的时间与总成本。硬件摊销、电费、维护和失败重试都算预算；若不能满足目标延迟或质量，撤回该配置，允许外发的任务再比较托管服务。

| 场景 | 条件候选与边界 |
|---|---|
| 已有 16GB 显存／统一内存 | `GPT-OSS 20B`：21B 总 / 3.6B 激活，Apache 2.0，官方称 MXFP4 可在 16GB 内运行；或 `Gemma 4 12B`（11.95B 多模态）；高并发或长上下文仍会超限 |
| 已有 24GB 独显或 32GB+ 统一内存 | 优先试 `Qwen3.8-27B`（27B 稠密 + 视觉，Apache 2.0）或 `Muse Glimmer-30B`：29.6B 稠密，Apache 2.0，独立于 Llama 4 欧盟限制；**`Qwen4-35B-A3B` 仅 3B 激活但总存储权重 56.8B——BF16 113.6 GB，NVFP4+FP8 混合量化仍需 46.9 GB——24GB 单卡无法全 GPU 驻留** |
| 为满上下文或多卡集群购置硬件 | 👀 先用[离线容量与许可校验器](../experiments/local-llm-vram-audit/README.md)算清权重＋KV-Cache＋并发＋系统预留：`Qwen3.6/3.8-27B` 标称 262K 原生上下文但官方满上下文示例用 **8 卡张量并行**；`DeepSeek V4.1 Flash`（763B，MIT）、`GLM-5.3`（753B）、`Hy4`（770B）、`Kimi K3.1 Pro`（2.8T）均属多卡集群级 |

**2026-12 两大高频陷阱（核查前勿直接采购或上线）**：
1. **激活参数 ≠ 总存储权重，裸权重 ≠ 运行内存**：4-bit 粗算的 `13.5 GB`（27B）漏算了非量化层、视觉编码器、运行时缓冲、KV-Cache（随上下文与并发线性放大）及 Apple Silicon 统一内存系统预留；`ollama ps` 可核实是否发生 CPU offload，切勿把 offload 吞吐当全 GPU 性能。
2. **Checkpoint 级许可断崖与跨分词器最高 43.3% 膨胀税**：`Hy4` 仅 Preview 为 Apache 2.0，正式版改用 **Tencent Hy License 1.0**：MaaS 年营收 > \$50M 或产品 MAU > 1 亿须另签书面许可，纯内部豁免；`GLM-5.3` 用定制许可（不再是 MIT）；`Llama 4` 含欧盟开发者多模态限制（不波及 `Muse Glimmer-30B`）。Wavect 2026-12-05 离线实测 7 个官方分词器显示：英／中／Python／JSON 差异极小，但同一德文文本在 Kimi K3.1 Pro 上需 `235` tokens、Muse 仅 `164` tokens（**+43.3%**），直接放大 API 费用与自托管 KV-Cache 占用。

**未验证边界**：[`audit_local_llm_vram.py`](../experiments/local-llm-vram-audit/README.md) 离线核算显存／KV-Cache／许可／分词容量，支持 HuggingFace `config.json`、JSONC/TOML 配置及仓库／Monorepo `--scope` 扫描（自动剥离锁文件与 `CHANGELOG`，按模型卡手算时免跑），**本机量化吞吐（tok/s）与真实编码质量标「未验证」**；实验明细见[本地模型核查](research/2026-12-12-local-open-weight-coding-models-vram-license-audit.md)、[三仓实测](research/2026-12-17-eval-calibrator-judge-bias-and-local-vram-oss-trial.md)与[Monorepo 四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)。

**不要把文件大小当运行内存**：Qwen3.8 官方原始仓库显示约 55.6GB 文件，“17GB”必须指明具体量化产物。Ollama 另说明并发与上下文会增加内存需求；其 `ollama ps` 可区分 CPU／GPU 加载。上述模型卡标注 Apache-2.0，选定量化或衍生包时仍核其来源与许可证。

**effort 看整项任务**：Qwen3.8 官方默认 `xhigh`；短任务可试 `medium`／`low`，多轮编码不能预设越低越省。官方模型卡提示较低 effort 可能增加失败与重试，抵消单轮提速。

**保密取决于完整路径**：本地权重之外，还要核模型 endpoint、harness、搜索／MCP 与遥测的外发路径。Ollama 支持云模型和搜索，需按官方 local-only 设置关闭云功能；这不替其他工具保证离线。

**选型用[本项目任务集](09-review-and-quality.md#3-给自己的-ai-配置做评估)。** “家用模型相当于 Haiku／Sonnet”“质量落后前沿若干月”和 HN“共识”都没有同任务、同 harness、同预算证据，不作普适推荐；厂商自报分数也不当质量等价。

**依据**：
- 模型卡与本地离线设置：[Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)、[原始仓库](https://huggingface.co/Qwen/Qwen3.8-27B/tree/main)、[API usage](https://huggingface.co/Qwen/Qwen3.8-27B#api-usage)、[Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)、[Gemma4-26B-A4B-it](https://huggingface.co/google/gemma-4-26B-A4B-it)、[Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)、[local-only 设置](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)；
- 2026-12 增补：[Wavect 2026-12-05](https://wavect.io/blog/open-weight-llm-comparison-2026/) · [BenchLM 2026-12-11](https://benchlm.ai/best/local-llm) · [Qwen4-35B-A3B NVFP4 实测](https://huggingface.co/Jackrong/Qwen4-35B-A3B-NVFP4) · [本仓核查与离线校验器](research/2026-12-12-local-open-weight-coding-models-vram-license-audit.md)（核实 2026-12-12）。

### 工具调用只打印成正文时

**🟡 先定位调用断在哪一层，再修适配或换模型。** 针对原任务需要工具却未执行的失败，固定请求、模型／量化、服务端／模板及客户端版本；先核请求确有 `tools` 且未禁用调用，流式响应要收齐各块，不能只看聊天窗口或最后一块。

| 观察到什么 | 先查哪里 |
|---|---|
| **文本 → 结构化调用**：正文有调用样式，响应却无 `tool_calls` | 核模型格式与服务端 parser／chat template 是否匹配、该形状是否有已发行修复；不能仅凭现象判模型能力不足 |
| **结构化调用 → 客户端**：服务端已返回调用，客户端没收到完整调用 | 核流式累积、接口转换与客户端兼容，不先换模型 |
| **客户端 → 工具结果**：客户端已有合法调用，仍未执行或未回传结果 | 核工具注册、分发、权限、运行错误和结果回填，不再改 parser |

**不要把正常正文兜底执行。** 代码、引用或无需工具的回答仍是正文；不能因为含 XML／JSON 就当调用。llama.cpp 曾因过宽触发器误伤 `#include <functional>`，修复把裸 `<function=…>` 入口收窄为已声明工具的完整标记；已核 `b10380` 含此实现，不表示它是首个修复版。Ollama `0.34.2` 搭配 `qwen3-coder:30b` 的 OpenCode 用户报告缺开头标记后调用变正文，关联补丁仍未合入，不能承诺升级即解决。

**只接收原失败的端到端恢复**：每次改一个已定位因素，确认正确调用、工具返回及后续轮次消费结果，普通代码／引用仍保持正文。只让 XML 消失不够；修复版本不明就不按“已修复”接收，仍不稳定或误判正常正文时撤回这次适配改动，再比较受支持的组合。本建议未做真实模型任务或本机读者实测。

**依据**：[Ollama 调用与流式累积](https://docs.ollama.com/capabilities/tool-calling)、[llama.cpp 固定修复 `ba360ef`](https://github.com/ggml-org/llama.cpp/commit/ba360efe1f574ebae727aad64112d18ecedca85a)、[b10380 源码](https://github.com/ggml-org/llama.cpp/blob/b10380/common/chat.cpp)；[社区单例] [误触发 #26787](https://github.com/ggml-org/llama.cpp/issues/26787)、[Ollama #18530](https://github.com/ollama/ollama/issues/18530)及未合入补丁 [#18538](https://github.com/ollama/ollama/pull/18538)、[#18532](https://github.com/ollama/ollama/pull/18532)；三层分流与撤回条件。核读 2026-10-29。

## 6. 基准测试：怎么看才不被误导

**先核榜单更新时间、题集版本、执行框架（harness）和预算；历史分数不代表当前排名。**

1. **先对齐分母和限制。** 分开看厂商自报与榜单结果；核每题尝试次数、通过定义、工具权限、轮数与费用上限。口径不同不直接排名。
2. **不拿公开集与私有集的最高分相减。** 任务、模型和预算可能都不同；私有也不自动更贴近你的项目。
3. **选型用自己的代表任务。** 先校准判定是否覆盖真实要求、是否把参考实现细节误当必需条件，再用同题比较质量、整项耗时与费用。见 [09：给自己的 AI 配置做评估](09-review-and-quality.md#3-给自己的-ai-配置做评估)。

榜单入口：[SWE-bench](https://www.swebench.com)、[Scale SWE-bench Pro](https://scale.com/leaderboard/swe_bench_pro_public)、[Terminal-Bench](https://www.tbench.ai)。

<a id="terra-effort-evidence"></a>

### 6.1 Terra 与 effort：同题通过率和 API 费用一起看

**👀 GPT-6.1 Terra 已有公开分档数据，可作为视觉与交互类任务的同题比较候选。** 官方于 2026-10-26 发布，定位侧重视觉推理、computer use 与写作；API 支持 `none/low/medium/high/xhigh/max`，默认 `medium`，工具调用要求 Responses API。编码相关的独立证据见下表。

**先分清三个量**：API token 单价见第 2 节；同一模型只改 effort 不改该单价，但会改变推理、输出及工具轮次，未展示的推理 token 也按输出收费。AA Intelligence Index v4.3.2 是跨任务综合指数，**不是百分比，也不是纯 coding 分数**；AA 首页的加权 `Cost per Intelligence Index task` 又不同于下面的 **Terminal-Bench 4.0（TB4）成本/题**。

**比较口径**：AA 用 mini-swe-agent 跑 TB4 全部 66 题，每题 3 次、取平均 pass@1，最多 500 steps，沿用上游时间／资源限制、保留完整轨迹而不压缩；这统一了题集与 harness，**没有统一 token 或美元预算**。费用是 AA 按评测 token、公开价率与近期典型缓存命中估算的模型 API 成本，不是当次实扣账单，也不含宿主与人工复核。下面是 2026-10-27 读取的公开快照，精确运行日期、API 快照 ID 及逐题差异在这些页面未提供，细小分差不判胜负。

| GPT-6.1 Terra effort | AA Index v4.3.2 | TB4 pass@1 | AA 估算 TB4 API 成本/题 |
|---|---|---|---|
| none（AA 标 Non-reasoning） | 33.49 | 26.77% | $0.379 |
| low | 36.21 | 15.15% | $0.107 |
| medium | 41.32 | 32.32% | $0.276 |
| high | 43.87 | 41.92% | $0.438 |
| xhigh | 45.36 | 46.46% | $0.657 |
| max | 48.11 | 55.56% | $1.485 |

其他模型只摘录能说明升档取舍的档位；每行分数与费用按 effort 顺序一一对应，完整档位见节末 AA 分档页。

| 模型／配置 | effort 对照 | TB4 pass@1 | AA 估算 TB4 API 成本/题 |
|---|---|---|---|
| GPT-6.1 Sol | medium → xhigh → max | 47.98% → 54.04% → 56.06% | $0.614 → $1.026 → $1.823 |
| GPT-6 Astra | xhigh → max | 59.60% → 59.09% | $5.855 → $8.498 |
| Claude Fable 5.1 † | xhigh → max | 55.05% → 52.02% | $15.783 → $19.218 |
| Claude Opus 5.5 † | xhigh → max | 59.60% → 59.60% | $8.778 → $13.109 |
| Claude Sonnet 5.5 † | medium → high → max | 29.80% → 43.94% → 63.64% | $1.578 → $2.186 → $12.646 |
| Claude Haiku 5.5 | medium → max | 15.15% → 32.83% | $0.194 → $0.652 |
| GPT-6 Luna | medium → max | 2.53% → 12.63% | $0.072 → $0.236 |

† Fable／Opus／Sonnet 的 AA 条目均标 **Default Fallback**：安全分类器拒答时可转到厂商推荐模型；逐题实际触发与路由未公开。因此比较的是这些产品配置，不能宣称全程都是同一基础模型、完全相同设置。

**这组数据怎么用于选候选和定预算**：

- **Terra 半价 token 不等于同等质量下任务费减半。** max 的 TB4 为 55.56%／$1.485，Sol max 为 56.06%／$1.823；而 Sol medium 的 47.98%／$0.614 与 Terra xhigh 的 46.46%／$0.657 接近。下一次比较应包含原来的 Sol 档位，不能只拿同名 effort 或最高档算节省。
- **升到 max 未必有额外 TB4 收益。** Astra、Opus、Fable 在上述 xhigh → max 快照中没有更高通过率，费用却上升；Sonnet 的 medium → high → max 则有明显分数与费用变化。它们支持逐模型、逐任务看收益，不支持“max 总是最好”或“永远不用 max”。
- **低价小模型也要单独验质量。** Luna 与 Haiku 的短上下文 token 基础单价相同，但表中的 TB4 通过率与每题费用差异很大；不能由单价或这一项终端基准推断日常实现、审查或视觉任务等效。

**依据**（2026-10-27 核）：[Terra 发布](https://developers.openai.com/api/docs/changelog) · [OpenAI 推理计费](https://developers.openai.com/api/docs/guides/reasoning#how-reasoning-works) · Claude [effort](https://platform.claude.com/docs/en/build-with-claude/effort) / [thinking](https://platform.claude.com/docs/en/build-with-claude/thinking) / [fallback](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback)；
AA 分档（[口径](https://artificialanalysis.ai/methodology)）：[Terra](https://artificialanalysis.ai/models/releases/gpt-6-1-terra) / [Sol](https://artificialanalysis.ai/models/releases/gpt-6-1-sol) / [Astra](https://artificialanalysis.ai/models/releases/gpt-6-astra) / [Fable](https://artificialanalysis.ai/models/releases/claude-fable-5-1) / [Opus](https://artificialanalysis.ai/models/releases/claude-opus-5-5) / [Sonnet](https://artificialanalysis.ai/models/releases/claude-sonnet-5-5) / [Haiku](https://artificialanalysis.ai/models/releases/claude-haiku-5-5) / [Luna](https://artificialanalysis.ai/models/releases/gpt-6-luna)。

### 6.2 诊断缓存前缀击穿点与核算「单次通过真实总成本」脚本

**自建网关、兼容代理或多轮工具循环账单飙升时，80% 的根因不是模型涨价，而是相邻两轮请求的 `system` 动态时间戳、`tools` 数组排序漂移或降级插入提醒击穿了 Prompt Cache 前缀。** 用下图分流选档，并用下述零依赖脚本对相邻两次 API 请求载荷做逐层前缀对齐诊断：

```mermaid
flowchart TD
    A["日常编码 / 局部重构"] --> B["默认主力档 (Sonnet 5.5 / Sol medium / Neon)"]
    B --> C{"同版本确定性门禁通过?"}
    C -- "一次通过" --> D["按实际缓存命中核算单题净成本"]
    C -- "复杂跨模块契约 / 连续两轮未定位根因" --> E["保留原稳定前缀, 仅对重推理节点升档 (Opus / Fable / Sol high)"]
    C -- "仅批量固定格式转换 / 低风险只读扫描" --> F["经同题行为门验证后分流轻量档 (Haiku 5.5 / Luna)"]
```

```python
#!/usr/bin/env python3
"""对比相邻两轮 LLM 请求 JSON 载荷，精确定位导致 Prompt Cache 前缀失效的首个突变节点。"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

PREFIX_META_KEYS = (
    "model", "prompt_cache_key", "thinking", "reasoning",
    "reasoning_effort", "output_config", "generationConfig", "anthropic_beta",
)


def canonical_chunks(payload: dict) -> list[tuple[str, str]]:
    chunks: list[tuple[str, str]] = []
    # 0. 模型与推理档位层（切换 model / thinking / reasoning / effort / generationConfig 会整体失效前缀缓存）
    for meta_key in PREFIX_META_KEYS:
        if meta_key in payload:
            chunks.append((meta_key, json.dumps(payload[meta_key], ensure_ascii=False, sort_keys=False)))
    # 1. System / instructions / Gemini systemInstruction 层（必须在会话全周期保持逐字节静态）
    for sys_key in ("instructions", "system", "systemInstruction"):
        if sys_key in payload:
            chunks.append((sys_key, json.dumps(payload[sys_key], ensure_ascii=False, sort_keys=False)))
    # 2. Tools 声明层（含 OpenAI/Anthropic tool_choice 与 Gemini toolConfig）
    for tool_key in ("tools", "tool_choice", "toolConfig"):
        if tool_key in payload:
            chunks.append((tool_key, json.dumps(payload[tool_key], ensure_ascii=False, sort_keys=False)))
    # 3. 历史消息序列层（兼容 OpenAI Responses input、Gemini contents 与标准 messages）
    if "input" in payload and isinstance(payload["input"], (str, list)):
        raw_in = payload["input"]
        msgs = [raw_in] if isinstance(raw_in, str) else raw_in
        prefix = "input"
    elif "contents" in payload and isinstance(payload["contents"], list):
        msgs = payload["contents"]
        prefix = "contents"
    else:
        raw_m = payload.get("messages")
        msgs = raw_m if isinstance(raw_m, list) else []
        prefix = "msg"
    for idx, item in enumerate(msgs):
        chunks.append((f"{prefix}[{idx}]", json.dumps(item, ensure_ascii=False, sort_keys=False)))
    return chunks


def _first_diff_context(a: str, b: str, radius: int = 32) -> dict[str, object]:
    limit = min(len(a), len(b))
    pos = next((i for i in range(limit) if a[i] != b[i]), limit)
    lo = max(0, pos - radius)
    return {
        "first_diff_char": pos,
        "before_snippet": a[lo : pos + radius],
        "after_snippet": b[lo : pos + radius],
    }


def diff_cache_prefix(req_a: dict, req_b: dict) -> dict[str, object]:
    ca, cb = canonical_chunks(req_a), canonical_chunks(req_b)
    shared_bytes = 0
    first_break: dict[str, object] | None = None
    for idx in range(min(len(ca), len(cb))):
        label_a, raw_a = ca[idx]
        label_b, raw_b = cb[idx]
        if label_a == label_b and raw_a == raw_b:
            shared_bytes += len(raw_a.encode("utf-8"))
        else:
            first_break = {
                "chunk_index": idx,
                "stage": f"{label_a} vs {label_b}",
                "sha_before": hashlib.sha256(raw_a.encode("utf-8")).hexdigest()[:12],
                "sha_after": hashlib.sha256(raw_b.encode("utf-8")).hexdigest()[:12],
                **_first_diff_context(raw_a, raw_b),
            }
            break
    total_b = sum(len(x[1].encode("utf-8")) for x in cb)
    return {
        "turn_a_chunks": len(ca),
        "turn_b_chunks": len(cb),
        "shared_prefix_bytes": shared_bytes,
        "turn_b_total_bytes": total_b,
        "theoretical_prefix_reuse": round(shared_bytes / total_b, 4) if total_b else None,
        "history_truncated": len(cb) < len(ca),
        "first_cache_break": first_break,
    }


def _is_link_or_junction(p: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _check_nonsymlink(path_str: str) -> Path:
    abs_p = Path(os.path.abspath(path_str))
    for cand in (abs_p, abs_p.resolve(strict=False)):
        for anc in (cand, *cand.parents):
            if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
                continue
            if _is_link_or_junction(anc):
                raise ValueError(f"path cannot traverse symlink or NTFS junction: {path_str}")
    return abs_p


def _strict_json_loads(raw: str):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token: str):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)


def _load_json_object(path_str: str) -> dict:
    p = _check_nonsymlink(path_str)
    if not p.is_file():
        raise ValueError(f"file not found: {path_str}")
    try:
        data = _strict_json_loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"invalid JSON in {path_str}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"root JSON in {path_str} must be an object")
    return data


def _load_jsonl_objects(path_str: str) -> list[dict]:
    p = _check_nonsymlink(path_str)
    if not p.is_file():
        raise ValueError(f"file not found: {path_str}")
    items: list[dict] = []
    for lineno, raw in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = _strict_json_loads(line)
        except ValueError as exc:
            raise ValueError(f"invalid JSON at {path_str}:{lineno}: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"line {lineno} in {path_str} must be a JSON object")
        items.append(obj)
    if not items:
        raise ValueError(f"{path_str} contains 0 JSON objects")
    return items


def _is_valid_api_request_payload(r: dict) -> bool:
    return (
        isinstance(r.get("messages"), list)
        or isinstance(r.get("contents"), list)
        or isinstance(r.get("input"), (str, list))
        or r.get("system") is not None
        or r.get("instructions") is not None
        or r.get("systemInstruction") is not None
        or isinstance(r.get("tools"), list)
    )


def _normalize_jsonl_trace(path_str: str, records: list[dict]) -> tuple[str, list[dict], list[dict]]:
    """Normalize CLI transcripts (Claude stream-json / session, Codex exec --json, flat step traces) vs raw API payloads."""
    if any(r.get("type") in ("thread.started", "turn.completed", "turn.failed") for r in records):
        cur_model = "gpt-6.2-sol"
        cur_thread = "codex_thread_0"
        hist_items: list[Any] = []
        snaps: list[dict] = []
        cost_rows: list[dict] = []
        saw_failure = False
        for r in records:
            rtype = r.get("type")
            if rtype == "thread.started":
                if r.get("thread_id"):
                    cur_thread = str(r["thread_id"])
                if r.get("model"):
                    new_m = str(r["model"])
                    if new_m != cur_model and hist_items:
                        snaps.append({"model": new_m, "messages": list(hist_items)})
                    cur_model = new_m
            elif rtype == "item.completed":
                hist_items.append(r.get("item"))
                snaps.append({"model": cur_model, "messages": list(hist_items)})
            elif rtype == "turn.completed":
                if r.get("model"):
                    cur_model = str(r["model"])
                row_copy = dict(r)
                row_copy.setdefault("session_id", cur_thread)
                if "resolved" not in row_copy:
                    row_copy["resolved"] = not saw_failure
                cost_rows.append(row_copy)
            elif rtype in ("turn.failed", "error"):
                saw_failure = True
                row_copy = dict(r)
                row_copy.setdefault("session_id", cur_thread)
                row_copy.setdefault("resolved", False)
                cost_rows.append(row_copy)
                for prev in cost_rows:
                    if prev.get("session_id") == cur_thread and "resolved" not in r:
                        prev["resolved"] = False
        return "codex_exec_json", snaps, (cost_rows or records)

    has_cc_init = any(
        r.get("type") == "init" and ("claude_code_version" in r or "permissionMode" in r or isinstance(r.get("tools"), list))
        for r in records
    )
    has_cc_result = any(r.get("type") == "result" and ("num_turns" in r or "modelUsage" in r) for r in records)
    if has_cc_init or has_cc_result:
        cur_model = "claude-sonnet-5-5"
        cur_tools: list[Any] = []
        hist: list[dict] = []
        snaps = []
        cost_rows = []
        for r in records:
            if r.get("type") == "init":
                cur_model = str(r.get("model") or cur_model)
                cur_tools = list(r.get("tools") or [])
                if hist:
                    snaps.append({"model": cur_model, "tools": cur_tools, "messages": list(hist)})
            elif r.get("role") in ("assistant", "user"):
                if r.get("role") == "assistant" and hist:
                    snaps.append({"model": cur_model, "tools": cur_tools, "messages": list(hist)})
                hist.append({"role": r.get("role"), "content": r.get("content")})
                if isinstance(r.get("usage"), dict):
                    cost_rows.append(r)
            elif r.get("type") == "result":
                cost_rows.append(r)
        if hist:
            snaps.append({"model": cur_model, "tools": cur_tools, "messages": list(hist)})
        res_only = [r for r in cost_rows if r.get("type") == "result"]
        return "claude_stream_json", snaps, (res_only or cost_rows or records)

    has_gem_stream = any(
        r.get("role") == "model"
        or isinstance(r.get("stats"), dict)
        or (r.get("type") == "result" and ("status" in r or "stats" in r))
        or (r.get("type") == "init" and "session_id" in r and "claude_code_version" not in r)
        for r in records
    )
    if has_gem_stream and not all(_is_valid_api_request_payload(r) for r in records):
        cur_model = "gemini-4-neon"
        cur_sess = "gemini_session_0"
        hist = []
        snaps = []
        cost_rows = []
        saw_err = False
        for r in records:
            rt = r.get("type")
            if rt == "init":
                if r.get("model"):
                    cur_model = str(r["model"])
                if r.get("session_id"):
                    cur_sess = str(r["session_id"])
            elif rt == "error" or r.get("error") is not None:
                saw_err = True
            elif r.get("role") in ("user", "model", "assistant"):
                if r.get("role") in ("model", "assistant") and hist:
                    snaps.append({"model": cur_model, "messages": list(hist)})
                hist.append({"role": r.get("role"), "content": r.get("content")})
            elif rt == "result":
                is_err = saw_err or (r.get("is_error") is True) or (r.get("status") in ("error", "failed"))
                rcopy = dict(r)
                rcopy.setdefault("session_id", cur_sess)
                rcopy.setdefault("resolved", not is_err)
                cost_rows.append(rcopy)
        if hist:
            snaps.append({"model": cur_model, "messages": list(hist)})
        if not cost_rows and saw_err:
            cost_rows.append({"session_id": cur_sess, "resolved": False})
        return "gemini_stream_json", snaps, (cost_rows or records)

    if any(r.get("type") == "assistant" and isinstance(r.get("message"), dict) for r in records):
        cur_model = "claude-sonnet-5-5"
        hist = []
        snaps = []
        cost_rows = []
        for r in records:
            msg = r.get("message") if isinstance(r.get("message"), dict) else {}
            role = str(msg.get("role") or r.get("type") or "")
            if msg.get("model"):
                cur_model = str(msg["model"])
            if role == "assistant" and hist:
                snaps.append({"model": cur_model, "messages": list(hist)})
            if role in ("user", "assistant"):
                hist.append({"role": role, "content": msg.get("content")})
            if r.get("type") == "assistant":
                cost_rows.append(r)
        if hist:
            snaps.append({"model": cur_model, "messages": list(hist)})
        return "claude_project_session", snaps, (cost_rows or records)

    if all(
        ("step" in r or "tool_name" in r or "action_hash" in r)
        and "messages" not in r and "input" not in r and "contents" not in r
        and "system" not in r and "systemInstruction" not in r
        for r in records
    ):
        return "flat_step_telemetry", [], records

    if not all(_is_valid_api_request_payload(r) for r in records):
        raise ValueError(f"{path_str} is not a recognized LLM request or CLI session trace")
    if len(records) < 2:
        raise ValueError(f"{path_str} must contain at least 2 turn objects, got {len(records)}")
    return "api_request_trace", records, records


def _flatten_gemini_stats(st: object) -> dict[str, int]:
    if not isinstance(st, dict):
        return {}
    models_map = st.get("models")
    if isinstance(models_map, dict) and models_map:
        p_sum = c_sum = o_sum = 0
        for m_info in models_map.values():
            toks = m_info.get("tokens") if isinstance(m_info, dict) and isinstance(m_info.get("tokens"), dict) else {}
            p_sum += int(toks.get("prompt", toks.get("input", 0)) or 0)
            c_sum += int(toks.get("cached", 0) or 0)
            o_sum += int(toks.get("candidates", toks.get("output", 0)) or 0)
        return {"promptTokenCount": p_sum, "cachedContentTokenCount": c_sum, "candidatesTokenCount": o_sum}
    out: dict[str, int] = {}
    if any(k in st for k in ("prompt_tokens", "input_tokens", "prompt", "input", "promptTokenCount")):
        out["promptTokenCount"] = int(
            st.get("promptTokenCount", st.get("prompt_tokens", st.get("input_tokens", st.get("prompt", st.get("input", 0))))) or 0
        )
    if any(k in st for k in ("cached", "cached_input_tokens", "cachedContentTokenCount")):
        out["cachedContentTokenCount"] = int(
            st.get("cachedContentTokenCount", st.get("cached_input_tokens", st.get("cached", 0))) or 0
        )
    if any(k in st for k in ("output_tokens", "candidates", "candidatesTokenCount", "output")):
        out["candidatesTokenCount"] = int(
            st.get("candidatesTokenCount", st.get("output_tokens", st.get("candidates", st.get("output", 0)))) or 0
        )
    return out


def summarize_trace_cost(
    turns: list[dict],
    in_rate: float = 3.0,
    cw_rate: float = 3.75,
    cr_rate: float = 0.30,
    out_rate: float = 15.0,
) -> dict[str, object]:
    total_usd = 0.0
    reported_usd = 0.0
    has_reported = False
    in_sum = cw_sum = cr_sum = out_sum = 0
    task_status: dict[str, bool] = {}
    for idx, t in enumerate(turns):
        msg = t.get("message") if isinstance(t.get("message"), dict) else {}
        if isinstance(t.get("usage"), dict):
            u = t["usage"]
        elif isinstance(msg.get("usage"), dict):
            u = msg["usage"]
        elif isinstance(t.get("usageMetadata"), dict):
            u = t["usageMetadata"]
        elif isinstance(t.get("stats"), dict):
            u = _flatten_gemini_stats(t["stats"])
        else:
            u = {}
        raw_in = int(
            u.get("input_tokens", u.get("prompt_tokens", u.get("promptTokenCount", t.get("input_tokens", 0)))) or 0
        )
        cw = int(
            u.get(
                "cache_write_tokens",
                u.get(
                    "cache_creation_input_tokens",
                    u.get("cache_write_input_tokens", t.get("cache_write_tokens", t.get("cache_creation_input_tokens", 0))),
                ),
            )
            or 0
        )
        pt_det = u.get("prompt_tokens_details") if isinstance(u.get("prompt_tokens_details"), dict) else {}
        in_det = u.get("input_tokens_details") if isinstance(u.get("input_tokens_details"), dict) else {}
        nested_cr = pt_det.get("cached_tokens", in_det.get("cached_tokens", 0))
        top_cr = t.get("cache_read_tokens", t.get("cache_read_input_tokens", t.get("cached_input_tokens", nested_cr)))
        cr = int(
            u.get(
                "cache_read_tokens",
                u.get(
                    "cache_read_input_tokens",
                    u.get(
                        "cached_input_tokens",
                        u.get("cached_tokens", u.get("cachedContentTokenCount", top_cr)),
                    ),
                ),
            )
            or 0
        )
        is_inclusive = any(
            k in u or k in t
            for k in (
                "cached_input_tokens", "cachedContentTokenCount",
                "prompt_tokens", "promptTokenCount",
                "prompt_tokens_details", "input_tokens_details",
            )
        )
        it = max(0, raw_in - cr) if is_inclusive else raw_in
        ot = int(
            u.get(
                "output_tokens",
                u.get("candidatesTokenCount", u.get("completion_tokens", t.get("output_tokens", t.get("completion_tokens", 0)))),
            )
            or 0
        )
        in_sum += it
        cw_sum += cw
        cr_sum += cr
        out_sum += ot
        total_usd += (it * in_rate + cw * cw_rate + cr * cr_rate + ot * out_rate) / 1_000_000.0
        if isinstance(t.get("total_cost_usd"), (int, float)) and not isinstance(t.get("total_cost_usd"), bool):
            reported_usd += float(t["total_cost_usd"])
            has_reported = True
        tid = str(t.get("task_id") or t.get("session_id") or f"session_task_{idx}")
        if "resolved" in t:
            task_status[tid] = bool(t["resolved"])
        elif t.get("type") == "result" and "is_error" in t:
            task_status[tid] = not bool(t["is_error"])
    resolved_n = sum(1 for v in task_status.values() if v)
    failed_n = sum(1 for v in task_status.values() if not v)
    total_prompt = in_sum + cw_sum + cr_sum
    return {
        "input_tokens": in_sum,
        "total_prompt_tokens": total_prompt,
        "cache_write_tokens": cw_sum,
        "cache_read_tokens": cr_sum,
        "cache_hit_ratio": round(cr_sum / total_prompt, 4) if total_prompt > 0 else 0.0,
        "output_tokens": out_sum,
        "total_cost_usd": round(total_usd, 6),
        "reported_cost_usd": round(reported_usd, 6) if has_reported else None,
        "resolved_tasks": resolved_n,
        "failed_tasks": failed_n,
        "true_cost_per_resolved_usd": round(total_usd / resolved_n, 6) if resolved_n > 0 else None,
    }


RECEIPT_DEFAULT_EXCLUDES = (
    "**/.claude_review_state.json", "**/*pending_approvals.jsonl",
    "**/__pycache__/**", "**/*.pyc", "**/*.pyo", "**/node_modules/**",
    "**/.venv/**", "**/.turbo/**", "**/.cache/**", "**/.next/**", "**/.svelte-kit/**",
)
RECEIPT_PRUNE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
RECEIPT_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
RECEIPT_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
RECEIPT_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
RECEIPT_SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}


def _verify_receipt_against_worktree(rec: dict, worktree_str: str) -> None:
    wt_dir = _check_nonsymlink(worktree_str)
    if not wt_dir.is_dir():
        raise ValueError(f"--worktree directory not found: {worktree_str}")
    try:
        top_raw = subprocess.check_output(
            ["git", "-C", str(wt_dir), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
            text=True, encoding="utf-8", errors="replace", stderr=subprocess.PIPE, timeout=60,
        ).strip()
        repo_root = _check_nonsymlink(top_raw)
        gdir_raw = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "--git-dir"], text=True, encoding="utf-8", timeout=60).strip()
        cdir_raw = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "--git-common-dir"], text=True, encoding="utf-8", timeout=60).strip()
        head_sha = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD^{commit}"], text=True, encoding="utf-8", timeout=60).strip()
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"invalid Git worktree {worktree_str}: {exc}") from exc
    git_dir = Path(gdir_raw).resolve() if Path(gdir_raw).is_absolute() else (repo_root / gdir_raw).resolve()
    common_dir = Path(cdir_raw).resolve() if Path(cdir_raw).is_absolute() else (repo_root / cdir_raw).resolve()
    with tempfile.TemporaryDirectory(prefix="doc02_idx_") as td:
        env = {**{k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}, "GIT_INDEX_FILE": str(Path(td) / "index")}
        subprocess.run(["git", "-C", str(repo_root), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
        subprocess.run(["git", "-C", str(repo_root), "add", "-A", "--", ".", *(f":(glob,exclude){p}" for p in RECEIPT_DEFAULT_EXCLUDES)], env=env, check=True, capture_output=True, timeout=60)
        tree_sha = subprocess.check_output(["git", "-C", str(repo_root), "write-tree"], env=env, text=True, encoding="utf-8", timeout=60).strip()
    h = hashlib.sha256()
    meta_roots = [("common", common_dir)]
    if git_dir != common_dir:
        meta_roots.append(("git", git_dir))
    for tag, mroot in meta_roots:
        info_dir = mroot / "info"
        info_link = _is_link_or_junction(info_dir)
        if info_link:
            h.update(f"{tag}:info\0<link>\0".encode("utf-8"))
        for rel in ("config", "info/exclude", "info/attributes"):
            if rel.startswith("info/") and info_link:
                continue
            fp = mroot / rel
            if _is_link_or_junction(fp):
                h.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
            elif fp.is_file():
                h.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
        hooks_dir = mroot / "hooks"
        if _is_link_or_junction(hooks_dir):
            h.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
        elif hooks_dir.is_dir():
            for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
                if hp.is_file() or _is_link_or_junction(hp):
                    body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
                    h.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
    sens: list[str] = []
    for dp, dirs, files in os.walk(repo_root):
        rel_dir = Path(dp).relative_to(repo_root)
        prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
        for d in sorted(dirs):
            if d in RECEIPT_PRUNE_DIRS:
                continue
            if _is_link_or_junction(Path(dp) / d):
                rel_d = f"{prefix}{d}"
                parts_d = [s.lower() for s in rel_d.split("/") if s]
                ld = parts_d[-1]
                if (any(s in RECEIPT_CP_DIRS for s in parts_d)
                    or any((parts_d[i], parts_d[i + 1]) in RECEIPT_CP_PAIRS for i in range(len(parts_d) - 1))
                    or ld in RECEIPT_CP_LEAVES or ld in {".github", ".vscode"}
                    or (ld not in RECEIPT_SAFE_ENV and (ld == ".env" or ld.startswith(".env.")))):
                    sens.append(rel_d)
        dirs[:] = sorted(d for d in dirs if d not in RECEIPT_PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
        for fn in sorted(files):
            if fn == ".git":
                continue
            rel = f"{prefix}{fn}"
            parts = [s.lower() for s in rel.split("/") if s]
            lf = parts[-1]
            if (any(s in RECEIPT_CP_DIRS for s in parts)
                or any((parts[i], parts[i + 1]) in RECEIPT_CP_PAIRS for i in range(len(parts) - 1))
                or lf in RECEIPT_CP_LEAVES
                or (lf not in RECEIPT_SAFE_ENV and (lf == ".env" or lf.startswith(".env.")))):
                sens.append(rel)
    for rel in sorted(sens):
        fp = repo_root / rel
        body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
        h.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
    live_cp = h.hexdigest()
    tracked = {p for p in subprocess.check_output(["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z"], text=True, encoding="utf-8", timeout=60).split("\0") if p}
    unignored = {p for p in subprocess.check_output(["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"], text=True, encoding="utf-8", timeout=60).split("\0") if p}
    ignored_sens = [rel for rel in sorted(sens) if rel not in tracked and (rel not in unignored or _is_link_or_junction(repo_root / rel))]
    if rec.get("head_sha") != head_sha:
        raise ValueError(f"receipt head_sha ({rec.get('head_sha')}) != live worktree HEAD ({head_sha})")
    if rec.get("tree_sha") != tree_sha:
        raise ValueError(f"receipt tree_sha ({rec.get('tree_sha')}) != live worktree tree_sha ({tree_sha})")
    if "control_plane_digest" in rec and rec.get("control_plane_digest") != live_cp:
        raise ValueError("receipt control_plane_digest mismatch against live worktree")
    if ignored_sens and ("control_plane_digest" not in rec or rec.get("control_plane_digest") != live_cp):
        raise ValueError(f"unbound gitignored control-plane/secret path(s) in live worktree: {ignored_sens}")


def _extract_receipt_outcome(receipt_path: str, worktree_str: str = "") -> tuple[str, bool, int, int]:
    rec = _load_json_object(receipt_path)
    if worktree_str:
        _verify_receipt_against_worktree(rec, worktree_str)
    tid = str(rec.get("task_id") or "").strip()
    checks = rec.get("checks") if isinstance(rec.get("checks"), list) else []
    takeover = rec.get("human_takeover") is not False
    t_ran = sum(c["tests_ran"] for c in checks if isinstance(c, dict) and type(c.get("tests_ran")) is int and c["tests_ran"] > 0)
    t_skip = sum(c["tests_skipped"] for c in checks if isinstance(c, dict) and type(c.get("tests_skipped")) is int and c["tests_skipped"] > 0)
    ver_pass = (
        (not takeover)
        and bool(checks)
        and all(
            isinstance(c, dict)
            and c.get("status") == "passed"
            and type(c.get("exit_code")) is int
            and c["exit_code"] == 0
            and type(c.get("tests_ran")) is int
            and c["tests_ran"] > 0
            and type(c.get("tests_skipped")) is int
            and c["tests_skipped"] == 0
            for c in checks
        )
    )
    return tid, ver_pass, t_ran, t_skip


def _run_selftest() -> int:
    cx_cost = summarize_trace_cost([
        {"type": "turn.completed", "resolved": True, "task_id": "t1", "usage": {"input_tokens": 220000, "cached_input_tokens": 200000, "output_tokens": 2000}}
    ])
    if cx_cost["input_tokens"] != 20000 or cx_cost["cache_read_tokens"] != 200000 or cx_cost["total_cost_usd"] != 0.15:
        return 1
    flat_cost = summarize_trace_cost([{"step": 1, "tool_name": "bash", "input_tokens": 1000, "output_tokens": 200}])
    if flat_cost["output_tokens"] != 200:
        return 1
    cx_raw = [
        {"type": "thread.started", "thread_id": "th_1", "model": "gpt-6.2-sol"},
        {"type": "item.completed", "item": {"id": "1"}},
        {"type": "turn.completed", "usage": {"input_tokens": 10000, "cached_input_tokens": 9000, "output_tokens": 100}},
    ]
    fmt_cx, _, crows_cx = _normalize_jsonl_trace("<cx>", cx_raw)
    if fmt_cx != "codex_exec_json" or summarize_trace_cost(crows_cx)["resolved_tasks"] != 1:
        return 1
    cc_clean = [
        {"type": "init", "claude_code_version": "2.1.294", "model": "claude-haiku-5-5", "tools": ["Bash", "Read"]},
        {"role": "assistant", "content": [{"tool_use": "Read"}]},
        {"role": "user", "content": [{"tool_result": "x" * 200}]},
        {"role": "assistant", "content": [{"text": "done"}]},
        {"type": "result", "is_error": False, "num_turns": 2, "usage": {"input_tokens": 10, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": 9000, "output_tokens": 50}},
    ]
    fmt, snaps, crows = _normalize_jsonl_trace("<mem>", cc_clean)
    if fmt != "claude_stream_json" or len(snaps) < 2:
        return 1
    if diff_cache_prefix(snaps[0], snaps[1])["first_cache_break"] is not None:
        return 1
    if summarize_trace_cost(crows)["resolved_tasks"] != 1:
        return 1
    gm_ev = [
        {"type": "init", "session_id": "g1", "model": "gemini-4-neon"},
        {"type": "message", "role": "user", "content": "hi"},
        {"type": "message", "role": "model", "content": "ok"},
        {"type": "result", "status": "success", "stats": {"input_tokens": 10000, "cached": 8000, "output_tokens": 200}},
    ]
    fmt_g, _, crows_g = _normalize_jsonl_trace("<gm>", gm_ev)
    cs_g = summarize_trace_cost(crows_g)
    if fmt_g != "gemini_stream_json" or cs_g["input_tokens"] != 2000 or cs_g["cache_read_tokens"] != 8000 or cs_g["resolved_tasks"] != 1:
        return 1
    print(json.dumps({"selftest": "passed", "cases": 7}))
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Locate the first prompt-cache prefix break between LLM request payloads or across a JSONL trace.")
    ap.add_argument("turn1", nargs="?", help="Path to turn 1 JSON payload")
    ap.add_argument("turn2", nargs="?", help="Path to turn 2 JSON payload")
    ap.add_argument("--jsonl", default="", help="Path to multi-turn JSONL session trace (raw requests, Claude stream-json/session, Codex exec --json, or step trace)")
    ap.add_argument("--min-reuse", type=float, default=None, help="Fail with exit 1 if prefix/cache reuse < threshold (0..1)")
    ap.add_argument("--cost-summary", action="store_true", help="Compute total & true cost-per-resolved USD from usage blocks in --jsonl")
    ap.add_argument("--task-id", default="", help="Optional task_id when exporting a docs/19 paired experiment JSONL row")
    ap.add_argument("--receipt", default="", help="Optional TreeBoundVerificationReceipt JSON to populate verified_pass/tests_ran/tests_skipped")
    ap.add_argument("--worktree", default="", help="Optional Git worktree directory to verify --receipt live head_sha, tree_sha, and control_plane_digest")
    ap.add_argument("--verified-pass", action="store_true", help="Mark exported experiment JSONL row as verified_pass=true")
    ap.add_argument("--known-bad-rejected", action="store_true", help="Mark exported experiment JSONL row as known_bad_rejected=true")
    ap.add_argument("--tests-ran", type=int, default=None, help="Optional tests_ran override for exported experiment JSONL row")
    ap.add_argument("--tests-skipped", type=int, default=None, help="Optional tests_skipped override for exported experiment JSONL row")
    ap.add_argument("--append-experiment-jsonl", default="", help="Optional output JSONL path to append a docs/19 audit_runs-compatible row")
    ap.add_argument("--selftest", action="store_true", help="Run built-in deterministic prefix & inclusive-cache self-tests")
    ap.add_argument("--input-usd-per-mtok", type=float, default=3.0)
    ap.add_argument("--cache-write-usd-per-mtok", type=float, default=3.75)
    ap.add_argument("--cache-read-usd-per-mtok", type=float, default=0.30)
    ap.add_argument("--output-usd-per-mtok", type=float, default=15.0)
    args = ap.parse_args(argv)
    if args.selftest:
        return _run_selftest()
    if args.min_reuse is not None and not (0.0 <= args.min_reuse <= 1.0):
        print("Error: --min-reuse must be between 0.0 and 1.0", file=sys.stderr)
        return 2
    if args.jsonl:
        try:
            raw_records = _load_jsonl_objects(args.jsonl)
            trace_format, turns, cost_rows = _normalize_jsonl_trace(args.jsonl, raw_records)
            rec_info = _extract_receipt_outcome(args.receipt, args.worktree) if args.receipt else ("", False, 0, 0)
            exp_target = _check_nonsymlink(args.append_experiment_jsonl) if args.append_experiment_jsonl else None
            if exp_target is not None and not (args.task_id.strip() or rec_info[0]):
                raise ValueError("--append-experiment-jsonl requires --task-id or --receipt with task_id")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        cost_obj = summarize_trace_cost(
            cost_rows,
            in_rate=args.input_usd_per_mtok,
            cw_rate=args.cache_write_usd_per_mtok,
            cr_rate=args.cache_read_usd_per_mtok,
            out_rate=args.output_usd_per_mtok,
        )
        raw_prefix_logged = trace_format not in ("codex_exec_json", "flat_step_telemetry")
        details, broken = [], 0
        reuses: list[float] = []
        for idx in range(max(0, len(turns) - 1)):
            d = diff_cache_prefix(turns[idx], turns[idx + 1])
            reuse = d["theoretical_prefix_reuse"]
            if isinstance(reuse, float):
                reuses.append(reuse)
            is_broken = (
                bool(d["first_cache_break"])
                or bool(d["history_truncated"])
                or d["turn_b_total_bytes"] == 0
                or (raw_prefix_logged and args.min_reuse is not None and (reuse is None or reuse < args.min_reuse))
            )
            if is_broken:
                broken += 1
            details.append({
                "transition": f"{idx + 1}->{idx + 2}",
                "reuse": reuse,
                "history_truncated": d["history_truncated"],
                "first_cache_break": d["first_cache_break"],
            })
        if not raw_prefix_logged and args.min_reuse is not None:
            emp_ratio = float(cost_obj["cache_hit_ratio"]) if int(cost_obj["total_prompt_tokens"]) > 0 else None
            if emp_ratio is None or emp_ratio < args.min_reuse:
                broken += 1
        out: dict[str, object] = {
            "trace_format": trace_format,
            "turns": len(turns) if turns else len(raw_records),
            "transitions": max(0, len(turns) - 1),
            "broken_transitions": broken,
            "min_prefix_reuse": min(reuses) if (reuses and raw_prefix_logged) else None,
            "empirical_cache_hit_ratio": cost_obj["cache_hit_ratio"],
            "details": details,
        }
        if args.cost_summary:
            out["cost_summary"] = cost_obj
        if exp_target is not None:
            eff_tid = args.task_id.strip() or rec_info[0]
            if args.verified_pass:
                ver_ok = True
            elif args.receipt:
                ver_ok = rec_info[1]
            else:
                ver_ok = int(cost_obj["resolved_tasks"]) > 0 and int(cost_obj["failed_tasks"]) == 0
            t_ran = args.tests_ran if args.tests_ran is not None else (rec_info[2] if args.receipt else None)
            t_skip = args.tests_skipped if args.tests_skipped is not None else (rec_info[3] if args.receipt else 0)
            usd_val = cost_obj["reported_cost_usd"] if cost_obj["reported_cost_usd"] is not None else cost_obj["total_cost_usd"]
            exp_row: dict[str, object] = {
                "task_id": eff_tid,
                "verified_pass": ver_ok,
                "known_bad_rejected": bool(args.known_bad_rejected),
                "cost_usd": round(float(usd_val), 6),
                "input_tokens": int(cost_obj["input_tokens"]),
                "cache_write_tokens": int(cost_obj["cache_write_tokens"]),
                "cache_read_tokens": int(cost_obj["cache_read_tokens"]),
                "output_tokens": int(cost_obj["output_tokens"]),
            }
            if t_ran is not None or ver_ok:
                exp_row["tests_ran"] = int(t_ran) if t_ran is not None else 0
                exp_row["tests_skipped"] = int(t_skip or 0)
            exp_target.parent.mkdir(parents=True, exist_ok=True)
            with exp_target.open("a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(exp_row, ensure_ascii=False) + "\n")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1 if broken > 0 else 0
    if not args.turn1 or not args.turn2:
        print("Error: provide both turn1 and turn2, or use --jsonl <trace.jsonl>", file=sys.stderr)
        return 2
    try:
        req_a = _load_json_object(args.turn1)
        req_b = _load_json_object(args.turn2)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    res = diff_cache_prefix(req_a, req_b)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    reuse = res["theoretical_prefix_reuse"]
    if res["turn_b_total_bytes"] == 0 or (args.min_reuse is not None and (reuse is None or reuse < args.min_reuse)):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

> 适用边界：该脚本对比离线请求体或 CLI 轨迹前缀，兼容原始 API 请求、Claude `stream-json`／项目会话、Codex `exec --json`、Gemini CLI `stream-json`／`usageMetadata` 与平铺步骤轨迹。`--cost-summary` 区分包含／排他式缓存核算单次解决总成本，`--append-experiment-jsonl` 配合 `--receipt` 可导出 [19 · 配对实验审计](19-experiments.md) 行；不替代云端实扣账单。实测见[前缀诊断](research/2026-12-12-prompt-cache-prefix-diag-trial.md)、[多端越界与轨迹对账](research/2026-12-18-multiclient-hook-containment-trace-cost-and-ab-eval-oss-trial.md)与[跨端轨迹与收据实测](research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)。

### 编码 Agent 失控循环（Tokenmaxxing）与三层机械预算熔断

无人值守任务下，**账单告警与单会话事后上限无法替代三层机械熔断**。邮件告警在跨夜空转时无人介入，如 Zylos 264 小时失控案例；`--max-turns` 与 `--max-budget-usd` 既不识别同错死循环，也在单次调用返回后才检查，[`claude-code#100111`](https://github.com/anthropics/claude-code/issues/100111) 与 `mini-swe-agent` `cost_limit=$3.00` 轨迹均实测存在 `cap + 单次最贵调用` 超支。部分模型跨过 **272K input tokens** 后还会触发整单阶梯加价。

落地的**三层机械熔断防线**兼容 Claude Code `stream-json`／会话日志、Codex `exec --json`、OTel 与 `.traj.json`；详见 [R39 审计](research/2026-12-12-agent-budget-circuit-breaker-audit.md)、[公开轨迹校准](research/2026-12-12-budget-breaker-real-trace-replay.md)、[多客户端轨迹实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md) 与门禁 [`check_agent_budget_circuit_breaker.py`](../experiments/agent-budget-circuit-breaker/README.md)：

| 防线层级 | 机械判据（经真实轨迹校准的默认基线） | 拦截目标与适用边界 |
|---|---|---|
| **Layer 1 · 单会话硬顶 + 余量预警** | 单会话按预期成本的 2–5× 设上限（如 `$10` / `1.5M tokens`），并在 **85% 余量**处触发发射前预警（`L1_PREFLIGHT_HEADROOM_WARN`） | 兜底单次会话上下文膨胀、吸收单次大调用超支，并弥补卡死检测漏网场景（如 OpenHands `#6104` 压缩循环） |
| **Layer 2 · 单 Agent 日配额** | 按 `(agent_id, day)` 聚合跨会话累计费用（如 `$25/日`） | 拦截外层守护脚本反复重启、持续重置 Layer 1 的失控 Agent |
| **Layer 3 · 探索感知与提醒后断路** | 相同 `(tool, action_hash, obs_hash)` 连续 `>= 4` 次（`L3_ACTION_OBS_LOOP`）；连续同错第 3 次先提醒、第 **4** 次才断路（`L3_REPEAT_ERROR_LOOP`）；高消耗零进展窗口仅统计**非新颖只读步骤**（合法只读排查豁免） | 真实 16 条 SWE-bench Verified 轨迹重放中，校准后 Resolved 误报率由原版 11.1%（无缓存敏感度 33.3%）降至 **0/9（0.0%）**，仍以 **2/2（100%）** 拦截真实 `LimitsExceeded` 死循环、估算止损 **93.3%**（`$4.858/$5.205`） |

**适用边界与防误杀红线**：真实 Resolved 轨迹普遍含 **14–31 步连续只读排查**，禁按 `files_changed == 0` 强杀；断路时禁 `kill -9` 丢弃工作区，须落盘保留 `preserved_last_good_step` 与 `in_flight_revocation_required`。离线门禁直接消费 OTel `{spans:[...]}`、`.traj.json` 与 [22 · A/B 导出臂](22-agent-evaluation.md)，并对空轨迹及 `cost_usd: null` 闭锁拒绝假绿；人工盯盘短交互无需叠此层。**未验证**：API 网关实时拦截延迟、多子 Agent 并发共享预算与生产账单对账；独立盲评为**「未评」**。

## 来源

- 失控循环与预算熔断：[审计记录](research/2026-12-12-agent-budget-circuit-breaker-audit.md)、[16 条公开轨迹校准](research/2026-12-12-budget-breaker-real-trace-replay.md)、[Zylos（05-02）](https://zylos.ai/research/2026-05-02-ai-agent-cost-engineering-token-economics/)、[Guild AI（05-01）](https://www.guild.ai/blog/product/what-is-an-ai-agent-control-plane)、[Claude Code `#100111`](https://github.com/anthropics/claude-code/issues/100111)、[OpenHands `stuck_detector.py`](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/stuck_detector.py)、[OCP 白皮书（2026-10）](https://www.opencompute.org/wp-content/uploads/2026/10/AI-Fabric-for-Agentic-AI-Whitepaper-2026-v1.0-Final.pdf)
- 价格与选型核查记录：[历史日期](research/2026-10-10-audit.md#页面日期与历史覆盖)、[发布与迁移](research/2026-10-10-audit.md#s1b--2026-10-15-主干时效补核)、[套餐与本地模型](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)

- [Claude Code CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)、[Claude Opus 5.5](https://www.anthropic.com/claude-opus-5-5)、[Maximizing the value of your Claude Code sessions](https://claude.com/blog/maximizing-the-value-of-your-claude-code-sessions)、[Getting the most out of Opus 5.5](https://claude.dev/blog/getting-the-most-out-of-opus-5-5/)
- OpenAI：[Models / GPT-5.5 退役](https://learn.chatgpt.com/docs/models)、[What's new](https://learn.chatgpt.com/docs/whats-new)
- Simon Willison：[价格战](https://simonwillison.net/2026/Sep/22/opus-and-sol-and-luna/)、[2026 in LLMs](https://simonwillison.net/2026/Sep/27/2026-in-llms-so-far/)、[默认硬性预算上限](https://simonwillison.net/2026/Oct/3/default-hard-budget-caps/)
- [Systima token 开销实测](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)、[Spotify Portal](https://engineering.atspotify.com/2026/9/portal-by-spotify-cut-my-claude-code-token-usage-by-90)
- HN：[GPT 6.1 Sol](https://news.ycombinator.com/item?id=49896586)、[GLM-5.3](https://news.ycombinator.com/item?id=49294997)、[Ask HN：本地模型](https://news.ycombinator.com/item?id=48542100)
- [Latent Space：Gemini 4 Argon](https://www.latent.space/p/ainews-gemini-4-argon-gdms-answer)、[MiMo-V2.6-Pro](https://www.latent.space/p/ainews-xiaomi-mimo-v26-pro-1t-a42b)
- 官方榜单：[swebench.com](https://www.swebench.com)、[Scale SWE-bench Pro](https://scale.com/leaderboard/swe_bench_pro_public)、[tbench.ai](https://www.tbench.ai)
