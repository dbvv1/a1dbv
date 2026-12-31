# 02 · 模型与成本

> **默认保留已验证配置，新任务按质量缺口分档投入；价格、接口与身份契约按各节核实日期。**

## 30 秒结论

**已有配置达标就保留；新任务缺可靠配置时，日常先试 Codex GPT-6.2 Sol＋客户端实际 effort＋Standard，或 Claude Code 当前 Sonnet＋medium。** 跨文件审查可直接试同模型 high；困难的架构、跨模块任务可直接比较更强配置。缺业务事实补输入、缺检查补真实验收，不用升模型来代替。操作见[模型选路页](decisions/model-roles.md)。这仍是本仓原有选择，未做 6.3／5.6 同题采纳试验。

- **质量不足、还有有效修改**：按剩余需求续做；诊断反复失败才另开候选。不按模型名、最高 effort 或榜单总分决定。
- **质量达标但等待或成本高**：先分清真实生成、工具等待、缓存重写、重复委派与人工返工；只改实际瓶颈。付费提速不增加推理投入。
- **先确认计费入口**：[模型 API 单价](#2-价格快照api-美元百万-token)、[ChatGPT／Claude 订阅与额外额度](#3-订阅额度与成本控制)是不同账本。不能从 token 单价倒算订阅能跑几天。
- **只保留提高真实任务质量或减少整单投入的配置**：同一任务、环境和验收比较主／子 Agent、重试与修理，重要行为漏测先补证据。见[前沿模型与评测知识](research/frontier/models-and-evals.md)。

<a id="当前最高水平为质量缺口分配投入而不是统一加档"></a>

## 按任务分档的公开依据：为质量缺口分配投入，而不是统一加档

Cloudflare 10-19 生产复盘给审查提档、协调器保原档；后续采用不是准确率。Anthropic 的 9-25 同题比较也区别草稿与自主验证。Cognition FrontierCode、Stet 和 Tor 构造题说明综合分或主检查通过不能代替真实需求及新增回归保护。Cursor 9-23 先减上下文和工具负担，而非直接降能力。原始证据、条件和不同任务的反例见[研究记录](research/2026-10-10-audit.md#p65模型换代与effort的实际质量差异)；近月已补入[模型与评测](research/frontier/models-and-evals.md)。已验证的原配置是比较基线，不照抄团队的成本比例。

一手／社区原核 2026-10-22：[Claude effort 实测](https://claude.dev/blog/spending-your-effort/) · [Cloudflare](https://blog.cloudflare.com/obsessive-inference-optimization/) · [Cognition](https://cognition.com/blog/frontier-code) · [Cursor](https://cursor.com/blog/improved-token-efficiency)；[历史模型/档位离线查看器](../experiments/model-effort-comparison-20261027/README.md)只代表 2026-10-27 AA 快照。

<a id="1-原则按任务分档而不是追榜单"></a>

## 1. 从默认起步，按缺口调整

**按任务条件与目标质量选档：范围清楚的日常编码先用默认档，有明确质量目标或覆盖缺口时直接为该角色加档。**

| 任务条件 | 当前选择 | 起点与撤回条件（非本仓库效果排名） |
|---|---|---|
| 范围清楚的日常功能开发、写测试，尚无稳定配置 | 试用日常起点 | Codex：GPT-6.2 Sol（可用时，先沿用客户端 effort）；Claude Code：当前可用的 Sonnet + `medium`。已有配置稳定达标则不必换 |
| 跨文件代码质量审查、明确的回归保护目标，或已出现有效覆盖不足 | 🧪 为该角色比较更高 effort | 可直接从同模型 `high` 起步；与已验证配置比有效发现与保护，不把实现／协调角色自动一起升档；没有增益就撤回 |
| 困难的跨模块重构、架构或疑难 bug；已有推理缺口或明确更高质量目标 | 🧪 直接选更强能力 | 按[模型分工的困难任务行](decisions/model-roles.md#按任务分配而不是全员一起升档)选择当前可用的强模型和 effort。开放式难题再评 [Fable 5.2](#fable-52-choice)；不能达到目标或新增投入不值得就撤回 |
| 目标明确、结果容易检查的检索型子 Agent、批量小改、格式化 | 🧪 尝试轻量模型 | Claude Haiku 5.5、GPT-6 Luna；复杂调查不因交给子 Agent 就自动降档，返工抵消节省就撤回 |
| 反复出现的有限选项语义判断 | 🧪 有具体缺口才试决策接口 | 规则或当前模型在质量、等待、成本上不足时再比较；分数、回退与授权见第 2.1 节 |
| 离线 / 保密 | 🧪 评估本地或自托管开源权重 | 本地端侧 Qwen 3.8 27B、Qwen3.6-35B-A3B；自托管集群可评估 Qwen4 Max、GLM 5.4、Kimi K3.1、DeepSeek V4.1（见第 5 节） |

**🧪 有现成反馈的整合任务，也可比较“轻量模型＋既有反馈”。** 已有可运行接口契约、故障样例和行为检查时，轻量模型不必只做检索与格式化：让 Agent 使用这些反馈，人保持同一业务接收标准，比较漏项、返工、等待和维护投入，节省被抵消就撤回；不为降模型先重建整套 harness。组合选择与反馈范围详见[模型与反馈组合](research/2026-10-22-frontier-trials.md#模型与反馈组合现成契约能帮到哪一层)。

**一手 · 12-30**：[Codex 型号指南](https://learn.chatgpt.com/docs/models)保留 6.2 Sol 日常入口，6.3 Astra 已是当前旗舰候选，实际账户／宿主仍须提供。Claude Code 2.1.354 起多数入口用 5.6；官方账户默认多为 Opus 5.6（Enterprise 默认仍为 5.5，按管理权限；Fast 也可能回落）。这与本仓试 Sonnet 的日常轻投入建议不同，不自动换已有配置。未做本仓完整同题采纳。

**effort 不跨接口照搬**：当前 Claude Code 的 Sonnet 5.6、Opus 5.6、Haiku 5.5、Fable 5.2 无覆盖时均为 medium；Claude API 的 Sonnet 5.6、Opus 5.6／5.5、Haiku 5.5 默认也为 medium，Fable 5.2、Sonnet 5.5 仍为 high。[Code](https://code.claude.com/docs/en/model-config#choose-an-effort-level) · [API](https://platform.claude.com/docs/en/build-with-claude/effort)。GPT-6.3 Astra API 的固定 effort 为 low 到 max 五档；[Persistent reasoning](https://developers.openai.com/api/docs/models/gpt-6.3-astra)另有契约，使用时不传固定 effort。Ultra 是并行模式，Fast 是速度，均非 API 固定 effort。

**保留的是有效配置，不只是旧名称。** 先核客户端与运行后端、实际模型、effort、工具和历史回传契约，再判断质量缺口。DeepSeek 旧 `deepseek-v4-flash`／`deepseek-v4-flash-vision-exp` 已退役但请求仍接受，转由 V4.1-Flash-1017 服务；Gemini 10-08 将旧 3.7／3.5 Flash 请求路由至 3.8／3.6。已知路由变化后重新核代表任务，不能凭配置文件没改或模型自报身份认定未迁移；可得时记录响应模型版本。缺上下文先补输入，检查不足再升 effort，充分尝试仍失败再换更强模型。模型身份与采用资格详见 [S1f](research/2026-10-10-audit.md#s1f--2026-10-20-模型身份与采用资格)。

**Gemini 新接入按 API 与实际 CLI 分开选。** 旧 Argon 12-15 已下架，按原 12-05 官方核查的迁移契约路由 Carbon，Contributor Tier 资格不自动继承；当前日常候选 Hydrogen、Neon、Carbon 仍看实际使用入口与成本，对照见下表。旧 Gemini CLI 订阅路线转 Antigravity CLI 的条件见[客户端迁移](01-agents/gemini-cli.md)。Gemini API 的 95% 缓存读取折扣不意味着写入长期免费，已公布 2027-01-12 写费变化（见[缓存](#缓存与总成本)）。

**依据**： 轻量模型与反馈组合（2026-10-22）； 同题契约工具试用； [Codex 官方模型指南](https://learn.chatgpt.com/docs/models#choosing-a-model)、[Claude Code 模型配置](https://code.claude.com/docs/en/model-config#choose-an-effort-level)（2026-10-20）、[Claude API effort 说明](https://platform.claude.com/docs/en/build-with-claude/effort#recommended-effort-levels-for-claude-sonnet-5-5)（2026-10-15 核实）； 模型身份与采用资格（2026-10-20，见 [S1f](research/2026-10-10-audit.md#s1f--2026-10-20-模型身份与采用资格)）； [Gemini 发布记录](https://ai.google.dev/gemini-api/docs/changelog)、[迁移指南](https://ai.google.dev/gemini-api/docs/latest-model)（2026-10-15）；核实 2026-10-22。

<a id="fable-52-choice"></a>

### Fable 5.2：只给困难角色加投入，不替换全部默认

**👀 已有可用入口、确有困难开放式推理或长任务需求时，再按角色比较 Fable 5.2。** 日常已验证配置照用。官方当前建议多数复杂编码先用可用的 Opus（5.6／5.5）；开源团队 darkroomengineering 的实际配置也保留 Opus 主模型，默认把 Fable 5.2 配给 advisor 和只读 planner。这支持按角色选用，不证明混搭更省：已有用户试完大任务仍用 Opus 实现、Fable 分析，公开配置与体感都缺完整同题质量和账单对照。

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

**依据**（2026-11-12 核；Opus 当前定位按 12-30 [模型配置](https://code.claude.com/docs/en/model-config)确认）：Anthropic [发布与定位](https://www.anthropic.com/claude-fable-and-mythos-5-2) · [effort 与计费](https://code.claude.com/docs/en/model-config#work-with-fable) · [API 规格](https://platform.claude.com/docs/en/models/fable-5-2/overview) · [迁移兼容](https://platform.claude.com/docs/en/models/fable-5-2/migration-guide) · [ZDR 例外](https://support.claude.com/en/articles/15425695-covered-models)；参考配置 [cc-settings](https://github.com/darkroomengineering/cc-settings/blob/955bda5a1c8ccf33dd28f7daf675d6be98aaf6fc/config/10-core.json) 与用户反馈 [#108726](https://github.com/anthropics/claude-code/issues/108726)。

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

**✅ 只需先找少量可核验维护候选，沿用已达标的配置；明确要求广覆盖时，可直接比较更强配置，不必先失败。** OpenAI 10-14 同提示维护审计中，旧 GPT-6.1 Sol Medium/Ultra 报告 86/131 项，GPT-6 Astra Ultra 142 项，作者指出后者覆盖了部分间接依赖。131/142 只是发现数量比，不是召回率；原始真值集、交集、误报与重复分布未公布，且这些历史标签不等于当前 6.2／6.3 的 effort 档。Agent 追依赖与保留用途，人核实际新增发现和遗漏类别；核查／等待抵消收益就撤回。数据及实际费用见[历史同题维护审计配置比较](research/2026-10-12-baml-and-review.md#p38同题维护审计的配置比较)，不能用其旧金额承诺当前任务成本。

### 任务没做完：先续做还是另开候选

**✅ 已有有效修改、剩余需求明确，先保留代码并让原生 Agent 续做；同一诊断反复失败时，🧪 再试独立候选。** 前者接着完成未做部分；后者探索不同解法，把诊断、有效线索和失败证据供下一次尝试参考，而不是自动合并各份补丁。Agent 负责提出与验证修复，人核对旧行为及剩余目标；仅延长执行却没有新增有效进展，或新增投入不值得，就撤回额外重试，重新定位缺口。

**比较过的领先候选是保工作区续做，以及多轨迹摘要选择后重新生成。** LoopsBench 与 Meta 等的同题研究分别支持这两种投入方向；后者不是在旧补丁上继续改，前者也不保证每轮已验收。日常默认仍是原生窄修，整套多候选选择仅 👀 评估。**依据**： LoopsBench、Meta 同题研究与[续做 vs 多候选比较](research/2026-10-12-baml-and-review.md#p38补充未完成与诊断失败选择不同的再投入)、[维护审计配置数据](research/2026-10-12-baml-and-review.md#p38同题维护审计的配置比较)；核实 2026-10-22。

## 2. 价格快照（API 美元/百万 token）

**当前常见编码候选的直接 API 价，2026-12-30 官方公开价表核读。** Standard 文本百万 token（美元）；GPT 单请求总输入 ≤272K；Haiku 5.5 以 100K 为界。不同提供方、地区、工具费用与订阅价另核。旧代及 10月 Mistral／Grok 等历史快照保留在[固定旧页](https://github.com/dbvv1/a1dbv/blob/870b89e5f4fdf59654afa8b7666714a6fcde2353/docs/02-models-and-cost.md#2-价格快照api-美元百万-token)，不是当前报价。

| 模型 | 普通输入 | 缓存读取 | 输出 | 写入价（若适用） |
|---|---:|---:|---:|---|
| GPT-6 Luna | 0.10 | 0.01 | 0.50 | 30m 0.125／12h 0.25 |
| GPT-6.1 Terra | 1 | 0.05 | 5 | 30m 1.25／12h 2.50 |
| [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol) | 2 | 0.10 | 10 | 30m 2.50／12h 5 |
| [GPT-6.2](https://developers.openai.com/api/docs/models/gpt-6.2-astra)／[6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) | 8 | 0.40 | 40 | 30m 10／12h 20 |
| Claude Haiku 5.5 ≤100K | 0.10 | 0.01 | 0.50 | 5m 0.125／1h 0.20 |
| Claude Haiku 5.5 >100K | 0.50 | 0.05 | 2.50 | 5m 0.625／1h 1 |
| Claude Sonnet 5.6／5.5 | 2 | 0.10 | 10 | 5m 2.50／1h 4 |
| Claude Opus 5.6／5.5 | 4 | 0.20 | 20 | 5m 5／1h 8 |
| Claude Fable 5.2 | 8 | 0.20 | 40 | 5m 10／1h 16 |
| Gemini 4 Hydrogen | 1.50 | 0.075 | 7.50 | 见下节 |
| Gemini 4 Neon | 3 | 0.15 | 15 | 见下节 |
| Gemini 4 Carbon | 4 | 0.20 | 20 | 见下节 |

### 表中未展开的计费维度

- **GPT 长输入和速度**：上表 GPT 的总输入 >272K（包括缓存）时，整次请求全部输入／缓存各项 ×2、输出 ×1.5。6.2 Sol 的300K未缓存输入＋10K输出为 $1.35，而非短档 $0.70。Fast 对相同上下文 Standard ×2；6.3 Astra 不支持 Ultrafast，6.2 Astra／Sol 支持且 API 优惠到 2027-02-28 PT（×3，此后 ×6）。6.2 Astra／Sol、6.3 Astra 的半价 Batch 仅 Batch API，**不支持 Flex**。非交互长响应可另核[后台窗口](16-building-agents.md#45-安全与成本)，不是整任务折扣。地区支持见 [18](18-team-adoption.md#3-准入与数据政策)。
- **Claude 长输入和速度**：Haiku 5.5 按单请求总输入（含缓存读写）全量分档；其余 Claude 4.6 及后续主力长上下文仍按标准费率。Fable 5.2 Fast 的输入/输出为16/80，Opus 5.6 的8/40仅按价表所列支持提供方；Opus 5.6 直连 Anthropic Code Fast 可能实际走5.5，提供方可用性与定价不同，不把 Code 的 Fast 设置、订阅内额度或 API 价混算。
- **Gemini 4**：全系隐式缓存，不支持显式缓存 API。输出计 thinking；搜索工具按实际查询次数另计，共享免费额度与上限查官方表。2027-01-12 计划改变写入费用，见下节。
- **现有 API 客户端迁移**：6.2/6.3 不是仅换 model ID；检查多轮工具调用、结果及 reasoning items 的原顺序，回放原任务，见[迁移指南](https://developers.openai.com/api/docs/guides/latest-model)和[推理项接续](decisions/context-management.md#responses-reasoning-continuity)。

### 价格变化怎么读

单价下降不证明每个任务更省。历史定价比较 Opus 5→5.5 标准输入/输出降 20%，Haiku 4.5→5.5 低于输入门槛降90%、超过门槛降50%，不能合成为市场均值。不同 effort 的任务用量差距和返工可能抵消单价变化，参见[历史同题分档](#terra-effort-evidence)。

### 缓存与总成本

**先按实际响应把输入分为普通、缓存读取、缓存写入，再按该请求的价率相加。** 写入替代普通输入费，不重复收费；模型、长输入阈值、TTL、服务档及工具费用影响每次计价，不能把整单混合 token 乘单一价率。

- **OpenAI**：GPT-5.6 及以后 Responses API 用 `prompt_cache_options.ttl` 选 30m／12h；写入分别普通输入价 1.25／2.5 倍，读取不变。默认 30m，只有稳定前缀确实跨小时复用才比较 12h 总成本。缓存折扣资格的最低寿命不是 KV 真复用或延迟保证。只有共同文本、有缓存断点与服务端实际命中是三件事：若相同固定前缀后接不同独立输入却不命中，可按[官方断点机制](https://developers.openai.com/api/docs/guides/prompt-caching#gotchas)试稳定内容末尾的显式断点与 explicit 模式，避免给改变的后缀付写入费；从 implicit 切模式也可能读不到旧断点。未试额外方案，取真实读写量比较。
- **Gemini 4 即将换写价（官方 12-30 核）**：现在写入没有附加费；2027-01-12 起合资格自动写入按当前服务档输入价 1.25 倍，并保证至少 5 分钟读折扣资格（读取0.05倍）；Batch 暂不变。重复长前缀的编码循环先留默认比较实际收益；唯一长输入或一次性任务可比较 Interactions API 的 `cache_control={"mode":"off"}`，仅禁本轮新写入、仍可读旧缓存，且不会由 `previous_interaction_id` 继承，下一轮须明确传入。未在线试。已公布的变化与当前计费区分，见[官方说明](https://aistudio.google.com/docs/caching#gemini-4-caching-pricing-changes)。

- **缓存收益看实际复用**：长且稳定的前缀在有效期内反复命中时，可降低重复输入成本；折扣按模型价表，不统一按十分之一。Claude 缓存指南的 5 分钟／1 小时写入分别按普通输入价的 1.25／2 倍收费；未复用的写入、缓存重建以及输出、工具与返工仍计入整项任务成本。先查实际命中与总费用，不为保缓存拒绝必要的模型调整。
- **失效排查按厂商与配置**：Claude 缓存指南说明，更改顶层 `output_config.effort` 会使消息缓存失效，对工具/系统缓存的影响依模型而异；显式写出原默认值不算变化，支持逐消息 effort 的模型也有保留前缀的路径。模型切换、前缀改动和 TTL 是排查因素，不能一概断言每次修改都会清空全部缓存。当前 Claude Code 成本文档将缓存统计放在 `/usage` 的 Session 区；它覆盖主会话，不能当作全部子 Agent 的合计。
- **先分开记子任务、摘要调用和订阅扣额。** 某后台密集型团队统计一周内 `agent_summary` 占 API 估算成本 16.4%、请求数 19.7%（[原始统计](https://news.ycombinator.com/item?id=50284256)）；[Anthropic 工程师回应](https://news.ycombinator.com/item?id=50284699)指出约 30 秒一次仅针对忙碌后台 Agent，其遥测样本按 API 价估算总体约 2%、终端约 6%（均非订阅实扣）。
- **确因等待导致缓存反复重建，再单独试 TTL。** 某社区帖报告改用长 TTL 后缓存重写占比从约 8% 降至低于 2%（[原帖与讨论](https://www.reddit.com/r/ClaudeCode/comments/1xuqnnc/i_tested_anthropics_one_agent_with_skills_beats_a/)）；[官方环境变量](https://code.claude.com/docs/en/env-vars)自 2.1.242 起支持 `5m` 或 `1h`，但 `1h` 写入单价更高，对照时须比总耗时与实际扣费。
- **Harness 开销看完整任务**：[Systima 历史实验](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)与[本仓旧实验](19-experiments.md#3-e1固定开销)记录的是含缓存的原始输入量，不能当普通输入账单、订阅消耗或当前客户端成本排名。先定位实际负担，再比较质量、返工与含缓存总成本，配置范围和当前诊断见 [S1c](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)。

**依据**（上述当前价格、Gemini 新写价 2026-12-30 核；下列社区历史证据原日期不变）：
- **Anthropic**：[Claude 价格](https://platform.claude.com/docs/en/about-claude/pricing) · [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview) · [系统卡 §8.9.3](https://www-cdn.anthropic.com/e1080d6bf5ae2018ea3c2f414064be03232f5be5/Claude%20Haiku%205.5%20System%20Card.pdf#page=128) · [Claude 缓存指南](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · [Claude Code 成本](https://code.claude.com/docs/en/costs)
- **OpenAI 与其他**：[Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) / [Sol](https://developers.openai.com/api/docs/models/gpt-6-sol) / [6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol) / [Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) / [Astra](https://developers.openai.com/api/docs/models/gpt-6-astra) · [OpenAI 缓存指南](https://developers.openai.com/api/docs/guides/prompt-caching) / [价表](https://developers.openai.com/api/docs/pricing) / [6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) / [6.2 Astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra) · [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4) · [Grok 4.7](https://docs.x.ai/developers/models/grok-4.7) · [Gemini](https://ai.google.dev/gemini-api/docs/pricing)

<a id="gpt-62-responses-cache-compare"></a>

### GPT-6.2 自建 Responses：缓存异常先比较请求形状

**固定指令反复被记为未缓存时，先检查它在 Responses 请求里的位置：**
- **`instructions` 不进缓存前缀**：[OpenAI 缓存指南](https://developers.openai.com/api/docs/guides/prompt-caching#how-prefix-matching-works)明确自 GPT-6.2 起，顶层 `instructions` 排在可缓存前缀之后，重复发送仍按普通输入计费。
- **对照与修复路径**：在相同模型与工具配置下，将固定系统指令改放到 `input` 首条 `developer` 消息（切勿两处同时发送），从次轮 `usage.input_tokens_details.cached_tokens` 核验命中并连同首轮写入费比较总账单；OpenCode v2.3.2 合入对应形状；先核正在使用的版本与请求路径是否实际采用，并用返回用量确认收益。原生 Codex／Work 不把这些 API 字段当作配置开关。

OpenCode 维护者用约 9.2k token 的固定指令与五个工具做对照：API key 路径上，6.2 Sol 的第二步，旧形状读取 0 个缓存 token，新形状读取 9,632 个（总输入分别为 9,670／9,663）。6.1 Sol 在同组两种形状都能命中。**如果指令需要逐轮替换，别整块搬到历史里。** `previous_response_id` 不继承顶层 `instructions`，而头部消息属于历史；迁移后核下一轮与压缩后是否仍只用当前指令、不重复注入。没有确认行为与用量改善就保留旧配置。

依据：[OpenCode 请求与实测对照](https://github.com/anomalyco/opencode/pull/64542)、[续接与压缩变更](https://github.com/anomalyco/opencode/pull/64544)、[v2.3.2](https://github.com/anomalyco/opencode/releases/tag/v2.3.2)、[Responses 参数契约](https://developers.openai.com/api/reference/resources/responses/methods/create)、[原使用者反馈](https://github.com/openai/codex/issues/62312)。2026-11-20 核（仅针对 Responses API，不外推订阅扣额）。

<a id="同模型换推理档保留缓存前缀"></a>

### 同模型换档：保留缓存前缀

**✅ 同一长任务只换推理投入，先保留已有上下文，不为保缓存全程锁档。** 下述 2026-11-21 官方固定证据针对自建 GPT-6 Responses、standard 单 Agent 集成可保持请求级 `reasoning.effort` 原值，在两次响应之间、下一条用户消息前追加 `configuration_update`，只改目标 effort；使用 `previous_response_id` 保留更新，手动回传历史则保留其原位置。这保持原前缀的缓存复用条件，不保证命中、提速或更低总费用。现成 Codex／Work 用户使用产品档位入口，不把这些 API 字段当作客户端操作说明。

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

## 3. 订阅、额度与成本控制

**先按使用方式选计费：个人交互开发可用订阅，CI、批处理、团队计费与自建工具用 API 按量。**

| | 订阅（Claude Pro/Max/Ultra、ChatGPT Plus/Pro…） | API 按量 |
|---|---|---|
| 成本 | 固定订阅费覆盖一定用量；额外 credits 另计，是否划算取决于实际任务 | 按适用 token 类别、速度及工具等用量计费 |
| 限制 | 按产品和计划区分；当前 Codex/Work Pro 无 5 小时限制，Plus 等有时间窗口额度，周限制也可能适用 | 速率限制及适用的账户/项目开销控制 |
| 适合 | 个人交互开发 | CI、批处理、团队计费、自建工具 |

**Codex / Work：速度看生成，消耗看计费入口。** 下表只写额度／credits，不是生成提速表。

| 速度（相对同一模型 Standard） | 订阅内额度消耗 | 另购 credits / Enterprise 按量 credits |
|---|---|---|
| GPT-6.3 Astra／GPT-6.2 Astra / Sol Fast | 2 倍 | 2 倍 |
| GPT-6.1 Sol / Terra、GPT-6 Astra / Sol / Luna Fast | 2.5 倍 | 2 倍 |
| GPT-6 Astra / GPT-6.1 Sol Ultrafast | 8 倍 | 6 倍 |
| GPT-6.2 Astra / Sol Ultrafast（以资格为准） | 6 倍 | 3 倍至 2027-02-28（PT），此后 6 倍 |

**6.2 的 Ultrafast 最多是 4.5 倍生成速度，不是任务快 4.5 倍。** 官方对 Astra Fast 给约 1.5 倍生成速度，未在同页给 Sol Fast 独立倍率。先用 Standard 观察生成与工具各占多久：例如 20 分钟里只有 5 分钟在生成，即使生成达到 4.5 倍、其他阶段不变，整单仍需约 16 分钟。若等待主要在构建、测试或返工，先改这些环节。

**6.3 Astra 以 Standard 为基准，合资格可选 Fast；官方 Ultrafast 清单未列 6.3。** Business 的 Fast 截至 2026-12-31 按 Standard 计；须区分当前优惠与之后实际账单。Pro $200 包含 **Codex 的 GPT-6.2 Sol Ultrafast**，不含 6.2 Astra Ultrafast。表内倍率均直接相对同模型 Standard，Fast 与 Ultrafast 不相乘；6.2 的 3 倍优惠只适用于表列合资格的额外用量，不把订阅内的 6 倍变成 3 倍。

依据：[生成速度](https://learn.chatgpt.com/docs/agent-configuration/speed)、[消耗倍率](https://learn.chatgpt.com/docs/pricing#speed-multipliers)、[套餐资格](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)，2026-12-30 核读；时间是算例，未做提速实测。

API-key 计费另按 API 价表；不要由美元或 credit 单价估算订阅内可做任务数。Codex credits 无独立缓存写入收费，API 的缓存写入规则不能移植到 credits。当前合资格共享 allowance 的 Plus／Pro／Business 中，ChatGPT Instant 文本回复不计该共享额度；Instant 升为更高推理或生成图像则计用量，Codex 本地与云任务也共享。实际迁移和剩余量以账户面板为准。

**关闭自动充值，不会保护已有 credits。** 个人套餐的 Work／Codex 先用套餐额度，耗尽后继续运行可自动扣已有 credits；自动充值只控制是否自动买新的，“先问我”的保存指令不提供计费确认。长任务开跑前先在「设置 → 用量」核对套餐剩余、credits 余额和自动充值状态；并行任务可能先用尽余额，已启动的任务收尾时仍可能让余额变负。[官方用量与自动充值说明](https://help.openai.com/en/articles/12642688-using-credits-for-flexible-usage-in-chatgpt-personal-plans)。

**ChatGPT 订阅内用量与赠送的 API credits 走两条独立账本：**
- **API 赠额抵扣边界**：符合资格的 Pro／Business 在关联 API 组织激活权益后，赠额可抵扣该组织的 Responses、Decisions 等 API 调用，但**不抵扣 API-key 登录的 Codex**，也不增加登录态 Codex 额度；赠额耗尽后先用组织内已购 API credits，无余额请求可返回 429 / `credit_balance_exhausted`；不要把已领取当作无上限。
- **SIWC 订阅直连边界**：Sign in with ChatGPT（SIWC）消耗的是用户自身订阅额度，当前推理入口仅限 Responses API，不可将 Decisions API 混入 SIWC 路径（依据：[官方 API 赠额覆盖范围](https://developers.openai.com/api/docs/guides/chatgpt-api-credits#what-the-credits-cover) · [SIWC 推理入口](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference#2-call-the-responses-api)，2026-12-30 核实）。

**Claude：先分清 5 小时与周额度，再判断是否要升级。** 旧 Max 20x 已自动改名 Ultra，月费不变；不能把旧名称里的“20x”和当前“每周 10x”直接相除，得出额度减半。

| 网页订阅（月付、税前） | 5 小时窗口 | 每周额度（相对 Pro） |
|---|---|---|
| Pro：$20 | 有 | 基准 |
| Max：$100 | Pro 的 5 倍 | 5 倍 |
| Ultra：$200 | **已验证账户无此限制**；未验证仍有临时限制 | 10 倍 |

Ultra 是否已验证，看 **Settings → Usage**：没有 `Current session` 条即已验证；结账时的手机号验证不等于此项验证，后者由平台自动完成。无 5 小时限制仍有周额度。按任务查看实际剩余额度，不换算成固定工作天数。

**Fable：Pro／Team 标准席按用量付费，不再按发布优惠估算。** 5.2／5.1／5 共用 Fable 周限；Max／Ultra 与 Team 高级席可在常规周额度内用到 50%，不是额外额度。Pro／Team 标准席的限时纳入已于 2026-11-16 23:59 PT 结束，当前按已开启的 usage credits 计费。依据：[套餐规则](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan)、[已结束的优惠](https://support.claude.com/en/articles/17506494-claude-fable-5-2-launch-offers)；核实 2026-11-22，未读取账户。

**API 赠额是另一笔额度**：当前 Max 每月 $100、Ultra $200；Team 标准／高级席每月 $20／$100 汇入共享余额，上限 $500；合资格订阅满七天后领取。不能充值交互 Code 订阅额度，API key 运行也要核覆盖与超额计费，见 [18 成本治理](18-team-adoption.md#5-成本治理)。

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

**🧪 原生状态无法解释历史异常时，再试 ccusage。** 当前会话先查 Codex `/status`、`/statusline`，实际结算看服务商。个人订阅的桌面 Codex 已提供 Settings → Usage & billing → Analytics（[官方说明](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)，2026-12-30 核）：按产品核 credits 历史、按模型核套餐与 credits 用量；若有 Top chats，可定位本设备近期高消耗聊天，但每条总量是完整聊天生命周期（含子 Agent），不随图表日期截断。原生数据够用就不必安装额外工具。ccusage 补本地日志日/月/会话报告，已知 UUID 可用 `ccusage codex session --id <完整UUID> --json` 定位。只读获准的脱敏日志，能解释差异才保留；本地读取不授权上传。实验性适配无法补回缺失日志，token、估算成本、实扣与剩余额度不能互换；[计量复核](research/2026-10-13-session-usage-metrics.md)记录缓存分项与修复链，速度另见 [17](17-troubleshooting.md#会话用量与速度不能混算)。

**Messages 统计不是用量，也不是主 Agent 的路由回执。** 长任务突然多出 Luna 消息时，先查 Analytics 的 [Usage history → By model 与 Credits history](https://help.openai.com/en/articles/20001516-managing-usage-with-gpt-6-astra-in-chatgpt-and-codex#how-can-i-review-my-usage)。[Tibo 12-30 回复](https://x.com/thsottiaux/status/2138418160546218012)解释该报告中增加的是长任务进度标签，标题等辅助工作也可由 Luna 承担；不据此认定所有 Luna 消息都属辅助调用。[官方 Standard credits 表](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business#standard-credit-rates)中 Astra 6.2／6.3 相对 Luna 6 的非缓存输入／输出费率为 80 倍、缓存输入为 40 倍，不是每条消息的消费倍率。已接收 app-server 事件的客户端可用同一 threadId／turnId 的 `model/rerouted`（含 fromModel、toModel、reason）确认一次实际通知；断连或未记录事件不能排除重路由。[协议](https://learn.chatgpt.com/docs/app-server#turn-lifecycle)，2027-01-01 核；Tibo 回复经[公开镜像](https://xitter.cf/thsottiaux/status/2138418160546218012)核对，不代表任何个别账号诊断。

**本地成本估算也会漏掉已记录的加速档。** ccusage 20.1.7 只给 GPT-6.1 Sol、GPT-6 Astra 配内置 Ultrafast 6 倍估价，其他模型的 Ultrafast 按 Standard 算；Fast 是另一套倍率。用该版 Linux 发布程序离线读取 9 份隔离合成日志（每份 10 万 input 含 2 万缓存、5 万 output，分别记录 Standard / Ultrafast / priority）：6.2 Sol 的估价为 $0.662 / $0.662 / $1.324，6.2 Astra 为 $2.648 / $2.648 / $5.296；6.1 Sol 正对照为 $0.662 / $3.972 / $1.324。`--mode display` 仍报告总计 135 万 tokens、$0，因为 Codex 日志没存 USD 成本。此为本地合成单次，未读私人日志或调用模型。若要查 6.2 Ultrafast 的实际额度，核有效账号的原生 Usage / Analytics 与上面的[官方倍率](https://learn.chatgpt.com/docs/pricing)，不要据 ccusage 的相同美元数判断加速免费；不同获准日志根也应按实际账号分别核对，不把本地合计当账户账本。[固定工具说明](https://github.com/ccusage/ccusage/blob/45acc96f79efe9cdd873405f1e9956cb88dc483a/docs/guide/codex/index.md#L109-L119)，核实并运行 2026-12-31（UTC+8）。

### 3.2 多账号与网关：先区分显式切换和请求调度

**Magpie：👀 评估自动多账号调度。** 基线是官方登录与明确的账号/项目边界；多个已授权个人账号确有配额分担需求，才评估按配额调度、会话黏性与指定账号。会话黏性不是硬隔离、额度阈值也不保证绝不超额；须核对真实请求账号与凭据流向，公司任务不自动 fallback 到个人订阅。

**CC Switch：👀 评估显式账号与供应商切换。** 官方登录及独立配置已够用就不加；需要统一管理时，比较独立账号卡与切换后重启。4.0 已有 Routing 与 Aggregation，不能仅按直连切换器比较；官方 ChatGPT 卡排除自动 failover。切换卡片不会让已运行旧进程自动换身份，登录包写入与 OAuth 代理的账户/条款风险须单独审查，不让两个管理器同时改配置。

**依据**： [Magpie 账户选择](https://github.com/yetone/magpie/blob/main/docs/reference.md#how-magpie-picks-an-account)、 [Magpie #1295](https://github.com/yetone/magpie/issues/1295)（2026-10-12）； [CC Switch 3.20.0 说明](https://github.com/farion1231/cc-switch/blob/main/docs/release-notes/v3.20.0-en.md)、[CC Switch 4.0.0 说明](https://github.com/farion1231/cc-switch/blob/main/docs/release-notes/v4.0.0-en.md)、[供应商配置风险](https://github.com/farion1231/cc-switch/blob/main/docs/user-manual/en/2-providers/2.1-add.md)（2026-10-12）、[Codex 命令文档](https://learn.chatgpt.com/docs/developer-commands?surface=cli)、[ccusage Codex 指南](https://github.com/ccusage/ccusage/blob/main/docs/guide/codex/index.md)（2026-10-13）； 采用判断、消耗诊断判断（2026-10-13）；核实 2026-10-12。

## 4. 国内 Coding Plan

**🧪 先确认使用资格和用途，再比较月费。** 兼容 Anthropic／OpenAI 协议不等于通用 API 额度：先核套餐允许的工具、用途和专用 endpoint。下面只把已核条件用于选型，不以社区能力评价决定迁移。

| 厂商 | 说明 |
|---|---|
| 智谱 GLM | 官方政策限订阅者本人及官方支持工具；FAQ 当前列 GLM-5.4／5.3／5.3-Flash 和专用 endpoint，五小时及周额度同时适用，不能把协议兼容视为任意客户端均获许可 |
| Kimi | 中国区 10-19 官方价格快照 Code 从 Plus ¥99/月起；Go ¥49/月不含 Code。当前价回套餐页确认。存量 Andante 等保留原资格，不能按新套餐名称推断老用户权限；官方套餐表见本节依据 |

Kimi 新套餐无周限制，仍受滚动 5 小时限制与月度共享 credits 约束；使用规则限个人交互使用，脚本批处理等非交互自动化应改用适用的平台 API。价格、资格与用途须分别核对，CLI 提供非交互参数不代表订阅允许该用途。

MiMo、DeepSeek、MiniMax、百炼仍是可另行比较的候选；其当前套餐未核，不保留“第一”“很便宜”等缺少同口径比较的购买依据。

**注意**：
- 换成第三方模型后，Claude Code 的部分功能（如 auto mode 分类器）可能不可用或效果不同。
- 除模型 endpoint，还要核客户端、快照和遥测的外发路径；旧客户端事件不能外推为当前所有版本的行为，历史案例及修复范围见 [13](13-frontier-radar.md)。
- 多个服务商之间切换：先判断是显式切换还是请求调度，见[账号与网关边界](#32-多账号与网关先区分显式切换和请求调度)。比较网站：[codingplan.org](https://codingplan.org/en)。

**依据**： [智谱使用政策](https://docs.z.ai/devpack/usage-policy)、[智谱 FAQ](https://docs.z.ai/devpack/faq)、[Kimi 套餐表](https://www.kimi.com/en/help/membership/membership-overview)、[Kimi 使用规则](https://www.kimi.com/en/help/kimi-code/community-guidelines)（原核 2026-10-15，2026-12-30 复核 FAQ 型号、限额及 Kimi 当前套餐说明，未读取账户）； [codingplan.org](https://codingplan.org/en)。

## 5. 本地 / 开源权重模型

**🧪 已有硬件且确需离线时，先评估本地；仅为省钱，不按模型参数或 token/s 买显卡。** 先固定量化格式、目标上下文、并发和 CPU／GPU 卸载方式，再比较完成同一任务的时间与总成本。硬件摊销、电费、维护和失败重试都算预算；若不能满足目标延迟或质量，撤回该配置，允许外发的任务再比较托管服务。

| 场景 | 条件候选与边界 |
|---|---|
| 已有 32GB 以上内存笔记本 | 评估 Qwen3.8-27B、Qwen3.6-35B-A3B 或 Gemma4-26B-A4B-it 的兼容量化产物；内存容量不是可用上下文或速度保证 |
| 已有单张 RTX 3090／4090 | 评估量化权重与实际 VRAM 余量；不能把“可加载”或 CPU 卸载后的运行当成全 GPU 性能。Qwen3.6 的 A3B 是激活参数，总量仍为 35B |
| 为更大模型购置工作站 | 👀 暂只做容量、功耗与任务预算；没有绑定量化、上下文和并发的吞吐数字，不足以证明投资回报 |

**不要把文件大小当运行内存**：Qwen3.8 官方原始仓库显示约 55.6GB 文件，“17GB”必须指明具体量化产物。Ollama 另说明并发与上下文会增加内存需求；其 `ollama ps` 可区分 CPU／GPU 加载。上述模型卡标注 Apache-2.0，选定量化或衍生包时仍核其来源与许可证。

**effort 看整项任务**：Qwen3.8 官方默认 `xhigh`；短任务可试 `medium`／`low`，多轮编码不能预设越低越省。官方模型卡提示较低 effort 可能增加失败与重试，抵消单轮提速。

**保密取决于完整路径**：本地权重之外，还要核模型 endpoint、harness、搜索／MCP 与遥测的外发路径。Ollama 支持云模型和搜索，需按官方 local-only 设置关闭云功能；这不替其他工具保证离线。

**选型用[本项目任务集](09-review-and-quality.md#3-给自己的-ai-配置做评估)。** “家用模型相当于 Haiku／Sonnet”“质量落后前沿若干月”和 HN“共识”都没有同任务、同 harness、同预算证据，不作普适推荐；厂商自报分数也不当质量等价。

**依据**： [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)、[原始仓库](https://huggingface.co/Qwen/Qwen3.8-27B/tree/main)、[API usage](https://huggingface.co/Qwen/Qwen3.8-27B#api-usage)、[Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)、[Gemma4-26B-A4B-it](https://huggingface.co/google/gemma-4-26B-A4B-it)、[Ollama FAQ](https://docs.ollama.com/faq#how-does-ollama-handle-concurrent-requests)、[local-only 设置](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)； 候选与条件（2026-10-15）；核实 2026-10-15。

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

历史 AA 2026-10-27 固定 TB4 66 题、每题三次、mini-swe-agent：Terra max 55.56%／$1.485 每题，Sol 6.1 max 56.06%／$1.823；Sol medium 47.98%／$0.614 与 Terra xhigh 46.46%／$0.657 接近。同一旧快照下 Astra、Opus、Fable 从 xhigh→max 没提高通过率但更贵，Sonnet 三档则变化明显。这些是模型 API token 估算并非实扣，不统一美元／token 预算，Claude 某些条目包含默认 fallback，不代表实际使用全程只有标称模型。小分差不判胜负；视觉能力、当前一代编码表现和任务可靠性也不能由该表导出。

完整 42 配置见[固定比较](../experiments/model-effort-comparison-20261027/README.md)与[原历史页及方法来源](https://github.com/dbvv1/a1dbv/blob/870b89e5f4fdf59654afa8b7666714a6fcde2353/docs/02-models-and-cost.md#terra-effort-evidence)。新比较应包含原来实际用的模型和档位，优先自己的任务真实验收；不同研究的任务、时间、投入与判据见[前沿模型与评测](research/frontier/models-and-evals.md)。

### 6.2 花费异常：先查使用回执，不猜缓存命中率

在同一任务上拆开看：主任务与子任务的使用回执、工具和构建等待、失败重试，以及到最终验收的耗时。读提供方实际返回的缓存读写量；失败回合没有计量就记未知。两个请求序列的文本前缀不同，不等于能算出实际缓存损失。

若能确认相同工作量下缓存读取减少，再核是否改了模型或工具清单、动态内容是否插在稳定前缀内。API 等价估算与订阅实际扣量分列，不能用一种替另一种。见[缓存与总成本](#缓存与总成本)及[OpenAI 缓存机制](https://developers.openai.com/api/docs/guides/prompt-caching)。

## 来源

- 价格与选型核查记录：[历史日期](research/2026-10-10-audit.md#页面日期与历史覆盖)、[发布与迁移](research/2026-10-10-audit.md#s1b--2026-10-15-主干时效补核)、[套餐与本地模型](research/2026-10-10-audit.md#s1c--2026-10-15-套餐与本地模型选型边界)

- [Claude Code CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)、[Claude Opus 5.5](https://www.anthropic.com/claude-opus-5-5)、[Maximizing the value of your Claude Code sessions](https://claude.com/blog/maximizing-the-value-of-your-claude-code-sessions)、[Getting the most out of Opus 5.5](https://claude.dev/blog/getting-the-most-out-of-opus-5-5/)
- OpenAI：[Models / GPT-5.5 退役](https://learn.chatgpt.com/docs/models)、[What's new](https://learn.chatgpt.com/docs/whats-new)
- Simon Willison：[价格战](https://simonwillison.net/2026/Sep/22/opus-and-sol-and-luna/)、[2026 in LLMs](https://simonwillison.net/2026/Sep/27/2026-in-llms-so-far/)、[默认硬性预算上限](https://simonwillison.net/2026/Oct/3/default-hard-budget-caps/)
- [Systima token 开销实测](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)、[Spotify Portal](https://engineering.atspotify.com/2026/9/portal-by-spotify-cut-my-claude-code-token-usage-by-90)
- HN：[GPT 6.1 Sol](https://news.ycombinator.com/item?id=49896586)、[GLM-5.3](https://news.ycombinator.com/item?id=49294997)、[Ask HN：本地模型](https://news.ycombinator.com/item?id=48542100)
- [Latent Space：Gemini 4 Argon](https://www.latent.space/p/ainews-gemini-4-argon-gdms-answer)、[MiMo-V2.6-Pro](https://www.latent.space/p/ainews-xiaomi-mimo-v26-pro-1t-a42b)
- 官方榜单：[swebench.com](https://www.swebench.com)、[Scale SWE-bench Pro](https://scale.com/leaderboard/swe_bench_pro_public)、[tbench.ai](https://www.tbench.ai)
