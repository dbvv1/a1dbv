# 11 · 社区脉搏

> **查本页对应情形，再按节内入口进入决策页；热度、关闭的 issue 与个人体感都不单独构成采用依据。** 核实范围见[来源记录](research/2026-10-12-community-source-records.md#11-社区脉搏的核实范围)，近期事件与新做法见 [13 前沿雷达](13-frontier-radar.md)。

## 当前最高水平：从采用热度追到团队接收

**近期一手实践和独立研究优先读[五个前沿知识模块](research/frontier/README.md)。** 社区文章有价值的是它解释真实任务如何完成、实际失败与何时需要人工，而不是能否用一句趋势概括整个行业。

## 2026 下半年高信号工程共识与真实翻车反例

| 需要决定什么 | 可借机制与反例 | 深入入口 |
|---|---|---|
| 是否加架构检查或更多指令？ | OpenAI Harness Engineering 2026-02 的新建产品经验展示仓库契约和真实反馈；Anthropic 报告早期模型的强制压缩补丁后变冗余；Spotify 旧 Scio 迁移因巨量 schema 维护放弃，并非所有旧仓都可原样套。 | [任务/上下文](research/frontier/task-and-context.md) · [自建选型](16-building-agents.md) |
| 批量维护、审查如何真正接收？ | Shopify River 遇主干移动、人工接管与只处理第一项的反例。真实写入/测试的版本和所有目标需要核准；已有工具覆盖则不造整套状态机。 | [维护](research/frontier/maintenance.md) · [协调](research/frontier/coordination.md) |
| 自动化增多，组织如何接收？ | Shopify Quick、Monzo Agent Chip、Imprint small-change 对应内部应用、工程师接收和窄范围快速审批。Spotify 9-16 质量复盘说明高流速仍需真实错误修复。它们不是各行业放权上限，也不凭线程数或 PR 数估计净收益。 | [团队推广](18-team-adoption.md#2-推广路线) |
| UI、测试、生产交付怎样避免假绿？ | Simon 的同 SHA Pages 成功但 Test 失败，说明可访问性不是整个接收标准。工具可见、真实目标入口和实际决定性操作须核。 | [运行验收](research/frontier/runtime-verification.md) · [23](23-browser-verification.md) |

已有团队案例的一手来源（原核 2026-12-08）：[OpenAI](https://openai.com/index/harness-engineering/) · [Anthropic](https://www.anthropic.com/research/managed-agents) · [Spotify Scio](https://engineering.atspotify.com/2026/4/background-coding-agents-dataset-migrations-honk-part-4) · [River](https://shopify.engineering/river-vulnerability-remediation) · [Quick](https://shopify.engineering/quick) · [Monzo](https://monzo.com/blog/building-agent-chip) · [Imprint](https://lethain.com/small-changes/) · [Spotify 质量](https://engineering.atspotify.com/2026/9/ai-changed-how-spotify-builds-what-we-learned-and-fixed-about-quality-at-higher-velocity) · [Simon 实际失败测试](https://github.com/simonw/tools/actions/runs/35680726542)。

### 从 2026 下半年复盘提炼的三条反直觉工程推论

模型和工具迭代后测试原有补丁是否仍必要；跨系统知识先验证实际维护和权限，数据新鲜度不由存储方案保证；速度收益看交付与维护结果，不看消息数、生成代码数。

### 四类典型代码库的采用深度与撤回阈值

原表的绿地/遗留库自动化上限与1.5倍审查耗时、14天文件返工等阈值没有足够现实任务对照支持，不作为默认。新项目也可能验收薄弱，遗留系统的许多局部修改可由已有验收安全接收；取决于实际契约、失败恢复和人能否接手。见[决策地图](../README.md#按目标开始阅读)。

### 早期工作流与失败案例基线（2026-10-10）

早期多角色、提示和工具框架案例保留[历史固定页](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/11-community-pulse.md#2026-下半年高信号工程共识与真实翻车反例)及[社区实践专章](24-community-workflows.md)，不按当时模型版本推断本月现状。

## 1. 已关闭的需求，是否已适合采用

**先核发布实现和实际入口，再判断关闭的 issue 能否采用；关闭只说明维护者如何处理请求。** 原来的 2026-10-03 点赞排行没有任务、用户或版本分母，不再据此判断“共同头号痛点”或“两家功能基本趋同”；成本、质量与平台选择回到各自专题。

以 Codex 的敏感文件排除请求 #2847 为例，三件事会改变采用判断：

- **实现确实存在。** Windows deny-read 的固定补丁已包含于已发布的 CLI 0.138.0；维护者 6 月因 Beta 权限 profile 已提供该能力而关闭请求，同时说明 App 接入当时仍在完善。
- **关闭后仍有不同入口的反例。** 7 月使用者报告，同机同配置下 CLI 0.145.0 拒绝读取，而 Windows App 26.721.31836 仍读取；这是历史自报，不能当成当前 App 故障已复现。
- **实际采用仍取决于入口。** 当时官方列出原生 Windows 等平台支持，旧沙箱配置可能覆盖权限 profile；当前具体契约和何时暂缓，见 [10：Codex 文件排除的采用条件](10-security.md#codex-文件排除的采用条件)。

限制：没有当前 App 构建的实际拒绝结果，不把 CLI 发布、旧用户反馈或测试定义外推为所有入口已经修复；完整证据与反证见[来源记录](research/2026-10-12-community-source-records.md#codex-文件排除从关闭请求到采用条件)。

**依据**： 2026-10-03 点赞排行不再作为采用依据； [Codex issue #2847](https://github.com/openai/codex/issues/2847)、[固定补丁 `46f30d0`](https://github.com/openai/codex/commit/46f30d02828bd4c52827e5f0482a6f2a982cce5b)； 7 月使用者报告（见来源记录）； Codex 文件排除的采用条件（见正文）；核实 2026-10-12。

## 1.5 开源维护者与团队对 AI 代码的接收新规

**先读目标仓当前贡献规范，再决定是否采用 AI 辅助。** 有些接受、有些要求披露或禁止；不能由某几个项目推出社区总体收敛。Ghostty [#8289](https://github.com/ghostty-org/ghostty/issues/8289) 要提交者理解和承担改动，Immich 的[真实补丁接管](research/2026-10-13-immich-handover.md)经历两轮人工重构。把每次实际改动、测试结果及未测平台写清；不把上游维护者当免费的验证系统。对目标仓的提交准入与评论处置见[上游贡献](decisions/upstream-contributions.md)（旧案例核 2026-12-08）。

## 2. Claude Code 与 Codex：何时需要第二工具

**已有工作流能交付，就不因口碑增加第二套工具；先记录一次具体能力缺口（漏检、返工或工具障碍），再按次试用第二工具。** 本页撤回“常见做法是两个都用”作为默认采用理由，也不再把速度、UI 或性价比写成两家的固定强项。

4 月原帖与 7 月原帖能保留的是使用条件，而不是胜负：

- **任务不同，偏好也不同。** d-lo 说 Codex 更合自己的 CLI 任务管理方式；beecasthurlbow 的速度感受限定于小型非遗留项目；aykutulis 则认为复杂系统中 Claude 少返工。这些都是历史作者自述。
- **确有交叉使用，尚不证明值得默认双持。** wek 与 bicepjai 描述交叉检查，但相关评论没有漏检修复的独立复测或单工具对照。[官方 Codex 插件](https://github.com/openai/codex-plugin-cc)证明工具可以连用；[另一插件的移植复盘](https://dev.to/iliaa/porting-claude-codes-you-should-know-to-codex-and-the-hooks-that-never-ran-2m35)记录的是该作者的清单和 Hook 问题，不是官方插件失效。是否值得加评审，见[采用条件](09-review-and-quality.md#30-秒结论)。

两串自选回复不能估计采用率或隔离模型与任务差异；作者、日期与反证见[来源记录](research/2026-10-12-community-source-records.md#历史口碑不能直接推出双工具采用)。

**依据**： 第二工具采用判断； [d-lo 回复](https://news.ycombinator.com/item?id=47751351)、[beecasthurlbow 回复](https://news.ycombinator.com/item?id=48990675)、[aykutulis 回复](https://news.ycombinator.com/item?id=48995909)、[wek 回复](https://news.ycombinator.com/item?id=48996640)、[bicepjai 回复](https://news.ycombinator.com/item?id=48999094)； [4 月原帖](https://news.ycombinator.com/item?id=47750069)、[7 月原帖](https://news.ycombinator.com/item?id=48989357)；核实 2026-12-08。

## 3. Cursor：按实际接入路径判断是否迁移

Grok Build（原 Cursor）的实际模型接入、BYOK 与 Codex 独立扩展分别按计费和数据契约判断；不凭换名或断供消息迁移。2026-12-02 [OpenAI 供模协议更新](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)及历史[来源记录](research/2026-10-12-community-source-records.md#cursor-供模计划与实际入口2026-10-15-补核)只用于追事件；当前客户端和迁移入口统一见[IDE 选型](01-agents/ide-and-others.md)。

<a id="4-生产力证据来源范围见各行"></a>

## 4. 生产力证据与采用边界

**准备改变工作流时，先找与你的任务、样本和收益口径相近的一行，再比较完成质量、返工和总投入；新增环节未补上缺口或成本超过收益，就收窄／撤回。**

| 研究 | 结论 |
|---|---|
| METR 2025 随机对照试验（2025 年 2–6 月数据） | 资深开源开发者使用 AI 后，完成任务的时间**多了 19%**（置信区间 +2% 到 +39%），但他们**事后认为快了约 20%** |
| METR 2026-02 更新（2025-08 开始的新实验） | 原有参与者的耗时变化为 **−18%**（置信区间 −38% 到 +9%，即可能变快）；新招募的开发者为 **−4%**（−15% 到 +9%），**都不显著**。METR 认为数据不可靠：很多开发者不愿意“不用 AI 工作”，30–50% 的人刻意不提交不想手工做的任务；时薪从 150 美元降到 50 美元；同时开多个 Agent 时耗时测不准。METR 判断 2026 年初的提速大概率比 2025 年大，但这组数据只是“非常弱的证据”，正在重新设计实验 |
| METR 2026-05 问卷（349 名技术人员，2026 年 2–4 月） | 自报的**价值提升中位数为 1.4–2 倍**，速度提升中位数为 3 倍；回溯 2025-03 约 1.3 倍，预测 2027-03 为 2.5 倍。METR 提醒：问卷通常高估，2025 年的实验里人们平均高估了约 40 个百分点 |
| 企业上下文层（Company Brain） | Zep 作为供应商转述149个 AI 积极团队调查，自建者中55%放弃，主要因维护；本页未取得原始分母/数据或独立调查，不作为行业失败率和产品选型因果 |
| GitClear 2026（厂商公开摘要与图示） | 重复指标上升、移动占比下降可提示抽检；单位与定义冲突不支持直接计算维护成本或 AI 因果，见 [09](09-review-and-quality.md)。另条 2026-01 效率报告未复核，不据此预测当前团队提速 |
| 不同实践者的自述 | [《2x, not 10x》](https://obryant.dev/p/2x-not-10x/)作者描述初稿后仍需大量结构迭代；另一评论者自报评审耗时为手写的 2–3 倍；研究任务使用者描述过去不会尝试的任务，也抱怨代码冗长。三者不是同一人的完整成本记录 |

**采用判断**：外部研究与个案的任务复杂度和统计口径差异极大，团队评估必须实测本地交付周期与返工率——METR 2025 随机试验中开发者主观自评提速 20%、实测反而慢 19%，证明体感不能替代计时与缺陷率度量；对自建上下文图谱或原本不做的新增边角任务，也须先核算持续维护负担与产物实际采用率，而非单数 PR 数量（详见[来源记录](research/2026-10-12-community-source-records.md#实践者倍率分清作者与收益口径)、[09](09-review-and-quality.md) 与 [18](18-team-adoption.md)）。

### 用本地 Git 历史替代主观体感的 14 天返工率自测

**Git 历史可定位需抽检的重复改动，不能直接测返工率。** 原页 Python 脚本统计文件在14天内重复触碰，既不辨正常后续功能、缺陷修复与改动者，也不匹配已解决任务。2026-12-30 本仓临时 Git fixture：两次明确的独立功能按计划编辑同一文件，旧脚本报 rework_ratio=1.0，实际没有返工。原脚本退为[固定历史](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/11-community-pulse.md#用本地-git-历史替代主观体感的-14-天返工率自测)。

衡量自己的流程：从真实任务/PR 取样，分开记原目标与后来需求，核实际缺陷/修补原因、从开始到验收、人工接收及重复修复；统一观察窗口（未满观察期单列），没有可归因记录就只报重复触碰或未知。需同题方法比较按[评估](22-agent-evaluation.md)。不因可计算而新增错误指标。

**依据**： METR [2025 RCT](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/) · [2026-02 实验更新](https://metr.org/blog/2026-02-24-uplift-update/) · [2026-05 问卷](https://metr.org/blog/2026-05-11-ai-usage-survey/) · [Zep 11-12](https://www.getzep.com/blog/what-is-a-company-brain/) · [《2x, not 10x》](https://obryant.dev/p/2x-not-10x/) · [HN #49118572](https://news.ycombinator.com/item?id=49118572) · [HN #49116268](https://news.ycombinator.com/item?id=49116268)，原核2026-12-08；离线反例与Zep来源重核2026-12-30。

## 5. 正在被讨论的话题

不在这里重复主专题：流程包与原生对照、真实工具采用、规则效果、长程协调与独立验收都已归入[前沿探索](research/frontier/README.md)，先按你的问题读对应模块。旧八项话题及讨论原文见[固定历史](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/11-community-pulse.md#5-正在被讨论的话题)。

## 6. 社区体验能改变哪些选择

**先按你的具体选择查一行，再核证据是否覆盖你的任务；不因热帖分数统一降模型档位，不因乐趣争论要求关键模块必须手写，也不因文件格式开放就认定常驻工具容易迁移。** 下面原帖只支持按具体任务检查，不能代表社区共识。

| 选择 | 原帖中可保留的证据与反证 | 本页判断 |
|---|---|---|
| 是否用更便宜的模型 | 同串讨论里，例行调试使用者报告低档模型够用；SRE 使用者则区分例行健康检查与动态调查，报告后者有工具使用障碍 | 边界清楚、有强确定性验证器兜底的任务优先试高性价比主力档（如 GPT-6.2 Sol）；动态排障先分工具兼容、输入与模型能力，不自动升档。正式预算规则见 [02](02-models-and-cost.md#3-订阅额度与成本控制)／[18](18-team-adoption.md) |
| 是否必须亲手写关键模块 | 一位作者担心技能生疏；另一位作者描述自己定目标、反馈设计而委托实现；Thorsten Ball 建议只严审约 5 个核心高爆炸半径文件与迁移脚本 | 乐趣与担忧不是长期维护实验，撤回“必须全手写”的推论；按爆炸半径分配人工深审预算，交付是否可接手按 [09](09-review-and-quality.md) 判断 |
| 是否因开放格式采用常驻工具 | 导出 Markdown 的提议没有迁移结果；另一回复也把可导出作为前提，并指出 API 连接的重要性；历史 Codex `0.169+` 未信任目录加载差异及 `plugin.json` 遮蔽问题说明跨端并非零摩擦 | 暂不凭 `AGENTS.md`、Skills 或 MCP 就承诺零迁移成本；跨工具复用前必须实跑各宿主的加载诊断与权限校验，见 [10](10-security.md) 与 [13](13-frontier-radar.md) |

公司成本新闻、社会事件、产品热度与点数表不提供这里所需的任务结果、预算执行或迁移证据，不作为选择依据；原帖范围与反证见[来源记录](research/2026-10-12-community-source-records.md#社区体验额度与迁移不能代替采用证据)。

**依据**： [例行调试使用者](https://news.ycombinator.com/item?id=49999802)、[SRE 使用者](https://news.ycombinator.com/item?id=49998245)、[技能生疏作者](https://news.ycombinator.com/item?id=49980570)、[委托实现作者](https://news.ycombinator.com/item?id=49984233)、[导出 Markdown 提议](https://news.ycombinator.com/item?id=49903477)、[另一回复](https://news.ycombinator.com/item?id=49901636)；核实 2026-12-08。

## 7. 中文社区：额度与交付自述

**不要根据“额度打六折”或“搭配最划算”升级订阅、换模型；先看原帖有没有可复算的任务、前后基线和计量过程。**

额度原帖的第 7 条回复确实自报跨档位、同一模型试用后得到六折判断，但没有公开可复算的任务、前后基线或计量过程；第 8–9 条回复感受相反，第 5 条还报告显示与限额不同步。档位、任务、推理设置和五小时／周窗口不能混为一项额度，百分比变化不能直接换算统一降额或性价比排名。限时免费模型或口碑不代表当前计费与数据条款，实际入口另查。具体预算判断见 [02 的当前套餐与计量口径](02-models-and-cost.md#3-订阅额度与成本控制)；10-17 核查的 Pro 200 过渡条件已归为历史，不再作为当前购买依据。

**团队交付原帖只支持检查产物能否被解释、修改和接手。** 它描述成员不理解组件输入输出；回复既有强调理解责任的，也有支持继续依靠 AI 定位的。这不能证明 AI 普遍造成技能退化或必须改回手写。

**账户事件只作线索，调查不在本页范围。** 封号原因猜测、会话保留天数、国产组合采用率与未核工具指控不构成迁移、备份配置或安全选择的依据；对应契约见 [10](10-security.md) 与 [18](18-team-adoption.md)。

**中文产品作者把产品取舍、Agent 验证和真实用户版本分开处理，可借的是可检查的完成条件。** 宝玉／Tw93 的原文与 BaoCut 独立用户反例见[24 的产品验收](24-community-workflows.md#中文产品实践先定观察面再让-agent-验收)；不据个人偏好推荐固定双持或普遍免审。

### 读社区热帖做技术决策前的四问自检

每当在 HN、Reddit、X、V2EX 或技术群看到“某新模型／新工作流让效率翻五倍”或“某工具已废”时，按以下四问快速过筛，无法回答的部分标未知；不影响其作为其他确有证据的反例或线索，但不升级未经验证的默认配置：

1. **分母与任务形状是什么？** 是全新单人小应用（Greenfield），还是带历史迁移与跨团队接口的百万行存量库？有没有包含失败重试与返工时间？
2. **控制变量了吗？** 换模型时有没有同时换 CLI 版本、温度／effort 档位、提示词或评测时间戳（如 Bug Hunt Bench 曾因文件 `mtime` 泄漏让模型缩小搜索范围）？
3. **验证器经过坏版校准了吗？** 宣称“全部测试绿灯通过”时，必需用例是否真的跑到、哪些跳过和原因、部署与测试是否对应实际候选？
4. **是否观察到实际接收或连续维护？** 是一次性演示截图，还是合并进主干并经受后续需求修改（见 [22 连续需求评估](22-agent-evaluation.md#连续需求先分清旧债新回归与测量问题)）？

**依据**： [V2EX 额度讨论](https://www.v2ex.com/t/1246316)、[V2EX 团队交付讨论](https://www.v2ex.com/t/1246486)； 宝玉／Tw93 产品实践与 BaoCut 独立用户反例（见正文 24 页）；本节核实 2026-10-17，2026-12-08 补核。

## 来源

以下为正文未直接链接的检索入口与背景帖。

- 官方与一线工程复盘：[OpenAI Harness Engineering](https://openai.com/index/harness-engineering/)、[Anthropic Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)、[Anthropic Managed Agents](https://www.anthropic.com/research/managed-agents)、[Shopify River Vulnerability Remediation](https://shopify.engineering/river-vulnerability-remediation)、[Mitchell Hashimoto Blog](https://mitchellh.com/writing/my-ai-adoption-journey)、[Simon Willison Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/)
- [claude-code issues（按点赞排序）](https://github.com/anthropics/claude-code/issues?q=is%3Aissue%20sort%3Areactions-%2B1-desc)、[codex issues（按点赞排序）](https://github.com/openai/codex/issues?q=is%3Aissue%20sort%3Areactions-%2B1-desc)
- HN：[Claude Code now reads AGENTS.md](https://news.ycombinator.com/item?id=49760187)
- [Cursor 论坛：Pricing megathread](https://forum.cursor.com/t/pricing-megathread-and-q-a/116395)
- HN（10 月）：[Meta 和微软压缩 Claude 用量](https://news.ycombinator.com/item?id=49997161)、[Vibecoding isn't as fun](https://news.ycombinator.com/item?id=49979306)、[How to keep enjoying programming](https://news.ycombinator.com/item?id=49854875)、[Dots](https://news.ycombinator.com/item?id=49896604)
