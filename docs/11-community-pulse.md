# 11 · 社区脉搏

> **查本页对应情形，再按节内入口进入决策页；热度、关闭的 issue 与个人体感都不单独构成采用依据。** 核实范围见[来源记录](research/2026-10-12-community-source-records.md#11-社区脉搏的核实范围)，近期事件与新做法见 [13 前沿雷达](13-frontier-radar.md)。

## 当前最高水平：从采用热度追到团队接收

**2026 年底的一线团队参照已从“谁用上了 Agent”全面转向“仓库与组织用什么确定性机制接收产物”：**
- **新建项目上限参照（Greenfield Harness Engineering）**：OpenAI Ryan Lopopolo 团队在 [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)（2026-02-11）披露历时 5 个月交付约 100 万行内部与外部测试版代码、零行手写，靠的不是更长的自然语言说教，而是分层架构单测、仓库本地可读规范、浏览器端验证与运行时遥测闭环；
- **跨月滑移主干上的持续漏洞修复**：Shopify Erin Son、Kaiyi Li 的 [River 漏洞修复复盘](https://shopify.engineering/river-vulnerability-remediation)（2026-09-02；至 9 月内部 Slack 月交互量已从 3 月的 35,418 跃升至 [121,804 条线程](https://dealroom.co/news/163841-river-threads-jump-to-121-804-as-shopify-s-ai-agent-floods-its-slack/)）聚焦主干变化后的相邻 lockfile 保护、真实应用入口顺序 Verifier 与人工接管自动退让；
- **多形态组织接收边界**：Shopify 的 [Quick](https://shopify.engineering/quick)（6-10，受限内部应用共享）、Monzo 的 [Agent Chip](https://monzo.com/blog/building-agent-chip)（8-13，非工程师起草后由工程师接收）、Imprint 的 [small-change](https://lethain.com/small-changes/)（Will Larson，10-17，窄任务快速审批）。各组代表不同爆炸半径下的接收契约，不能排成一条单向成熟度阶梯。

**本仓默认：先让有用产物被确定性门禁与维护者可靠接收，再扩大自动承诺。** 生成、接收、减人审和生产放量分开决定；代码可高速生成，生产放行仍受评审带宽与故障恢复容量约束，不拿线程数或 PR 数代替净收益。近期 [Spotify 质量复盘（9-16）](https://engineering.atspotify.com/2026/9/ai-changed-how-spotify-builds-what-we-learned-and-fixed-about-quality-at-higher-velocity)补充了高流速下的规模化生产反例；四路采用与撤回见 [18 §2](18-team-adoption.md#2-推广路线)。

**依据**： [OpenAI Harness Engineering（02-11）](https://openai.com/index/harness-engineering/)、[Shopify River 漏洞修复（09-02）](https://shopify.engineering/river-vulnerability-remediation)、[Shopify Quick（06-10）](https://shopify.engineering/quick)、[Monzo Agent Chip（08-13）](https://monzo.com/blog/building-agent-chip)、[Imprint small-change（10-17）](https://lethain.com/small-changes/)、[Spotify 复盘（09-16）](https://engineering.atspotify.com/2026/9/ai-changed-how-spotify-builds-what-we-learned-and-fixed-about-quality-at-higher-velocity)；核实 2026-12-08。

## 2026 下半年高信号工程共识与真实翻车反例

**官方架构宣言必须配着一线翻车反例一起读，才能看清哪些做法在存量生产仓库真正站得住。** 2026 下半年社区从“Prompt Engineering → Context Engineering → Harness Engineering”完成术语收敛的同时，也在遗留仓库、多 Agent 协作与开源维护中撞出了清晰的工程边界：

| 一手工程实践 / 代表作者 | 核心高信号共识（值得借什么） | 公开可核查的翻车反例与适用边界（防什么坑） | 落地专题 |
|---|---|---|---|
| **[OpenAI Harness Engineering](https://openai.com/index/harness-engineering/)**（Ryan Lopopolo，02-11） | **上下文不可见即不存在**：当 Agent 犯错两次，不写更长说教提示词，而是改成架构结构单测、linter 报错消息和仓库本地可读契约 | 百万行实验是**全新内部产品（Greenfield）**；在缺单测的遗留系统中（如 [Spotify Scio 数据迁移放弃分支](https://engineering.atspotify.com/2026/4/background-coding-agents-dataset-migrations-honk-part-4)），全量塞 schema 提示维护崩溃，仍须人工兜底 | [03](03-context-engineering.md) / [24 改造清单](24-community-workflows.md#仓库级-agent-就绪度改造清单repo-readiness-for-agents) |
| **[Anthropic Effective Agents](https://www.anthropic.com/engineering/building-effective-agents) & [Managed Agents](https://www.anthropic.com/research/managed-agents)**（04-08） | 先用最简确定性流，确需开放探索再上 Agent；将 `session`、`harness`、`sandbox` 拆成稳定虚拟化接口以扛住底层演进 | **Harness 补丁随模型升级腐烂**：为 Sonnet 4.5“上下文焦虑早停”加的强制上下文重置，在 Opus 4.5+ 上变成无益死重；官方安全参考仓也允许缺测时总 `passed=true` | [16](16-building-agents.md) / [21](21-agent-patterns.md) |
| **[Shopify River 持续修复](https://shopify.engineering/river-vulnerability-remediation)**（Erin Son、Kaiyi Li，09-02） | 作废旧 SHA 绿灯、保护相邻 lockfile 升级、遇人工接管或业务反证主动撤回补丁；因共享端口／DB 而顺序跑真实应用 Verifier | 单次自然语言提示要求“遍历全部漏洞任务”，模型实际**只复查最老一项即停**——证明批量目标枚举、去重与完备性必须由确定性代码守住 | [21 §2](21-agent-patterns.md#下一次提交先核目标再接收结果) |
| **[Mitchell Hashimoto：Engineer the Harness](https://mitchellh.com/writing/my-ai-adoption-journey)**（02-05）与 **[OSC 7501](https://mitchellh.com/writing/program-status-osc7501)**（10-06） | 每次 Agent 犯错都在环境里补永久护栏；用终端转义协议 `OSC 7501` 显式上报运行／阻塞状态，取代靠猜屏幕文字拼凑多 Agent 收件箱 | 他主维护的 Ghostty 在 [`#8289`](https://github.com/ghostty-org/ghostty/issues/8289) 遭遇外部贡献者倾倒未审 AI 代码，被迫立规：**提交者必须亲自读懂并能解释每一行 AI 改动，不得转嫁审查负担** | [09](09-review-and-quality.md) / [24 §7](24-community-workflows.md#7-真实人类仍在承担的工作) |
| **[Thorsten Ball：How I work with Agents](https://www.swarm-ai.org/research/how-i-work-with-agents-lessons/)**（10-25） | **让整个 SDLC 对 Agent 可读**（日志、部署、特性开关；看不见它就会瞎编）；索要不可辩驳的运行证据；用 5 路盲测对照检验 `AGENTS.md`；人重点严审约 5 个高爆炸半径核心文件与迁移 | 单人单线程高信任打法直接搬进多 Agent 共享仓库时，[SWARM 实测对照](https://www.swarm-ai.org/research/how-i-work-with-agents-lessons/)暴露出“幽灵门禁（phantom gates）”与假绿测试——门禁本身未经坏版校准时，“运行证据”照样骗人 | [22 §5](22-agent-evaluation.md#离线同题-ab-评测与已知坏版known-bad-mutation校准参考脚本) / [24](24-community-workflows.md) |
| **[Simon Willison：Agentic Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/)** 与 **[NICAR 实作](https://simonwillison.net/2026/Mar/16/coding-agents-for-data-analysis/)**（03-16） | 用硬预算上限 API Key（3 小时工作坊全班仅烧 `\$23` Codex 额度）驱动 Python／SQLite 实证探索；对前端缺陷拆水合前、慢网与 503 恢复多阶段 Playwright 测试 | 其公开提交 `822d40d` 上 Pages 部署 `#610` 绿灯，同 SHA 的 [`Test #1862`](https://github.com/simonw/tools/actions/runs/35680726542) 却退出 `1`——再次印证“页面已上线／截图正常”绝不能覆盖同版本测试失败 | [23 §4](23-browser-verification.md#首屏短暂失败先验过程再验终态) / [23 §8](23-browser-verification.md#8-交付报告写到能复查) |

```mermaid
flowchart LR
  Mistake["Agent 在仓库内出现重复失误或假完成"] --> BadFix["⛔ 低杠杆反应：把 AGENTS.md 写成万字说教长文"]
  Mistake --> GoodFix["✅ 2026 高信号共识：改造 Harness 与仓库就绪度"]
  GoodFix --> L1["1. 暴露只读观测面 (日志 / Schema / 构建精确报错)"]
  GoodFix --> L2["2. 编码不变量门禁 (架构单测 / Tree SHA 收据 / 坏版校准)"]
  GoodFix --> L3["3. 收紧爆炸半径 (保护核心迁移路径 + 人工接管退让)"]
```

### 从 2026 下半年复盘提炼的三条反直觉工程推论

1. **Harness 要像脚手架一样“可拆卸”，而不是越攒越厚。** Anthropic Managed Agents 团队与本仓 [24 §7](24-community-workflows.md#本仓库判断强-agent-的默认基线应更轻) 的流程减法实证共同指向一点：你写进外围框架的很多“防呆重试／强制分步计划／上下文定期清空”，本质上是在替某一代模型的特定缺陷打补丁。每当主力模型换代时，应当对既有 Skill 与外层拦截做一次**删除测试（Ablation）**——删掉后同题 `Pass^3` 与成本不退步的层，立即清理。
2. **“建一个全公司统一的 Agent 大脑”失败率超过一半，仓库本地活契约反而最稳。** 2026 年 11 月针对 149 个激进 AI 工程团队的[企业上下文层调研](https://www.getzep.com/blog/what-is-a-company-brain/)显示，**55% 自建跨系统知识层（Company Brain）的团队中途放弃**，死因几乎都是跨系统文档过期与权限同步维护压垮收益；相反，随代码同仓提交、受 CI 门禁实时校验的结构化测试、Schema 导出脚本与精简 `AGENTS.md`，能天然跟上每次 PR 演进。
3. **代码生成边际成本趋零后，开源与团队瓶颈彻底转移到“验证信噪比”与“评审带宽”。** 无论是 Shopify River 月均 12 万条 Slack 线程背后的顺序 Verifier 队列，还是 Ghostty `#8289` 维护者对低质 AI PR 的公开拒收，都证明：**没有绑定当前 Git Tree SHA 的确定性门禁与提交者本人可解释的责任背书，堆高 Agent 并发只会制造审查堰塞湖。**

### 四类典型代码库的采用深度与撤回阈值

不同历史包袱的代码库，绝不能照抄同一套“全自动软件工厂”预期。按下表对号入座设定放权上限：

| 代码库类型 | 2026-12 可达的可靠放权上限 | 必须前置的最小 Harness 条件 | 立即收窄／撤回的触发信号 |
|---|---|---|---|
| **全新独立工具 / 内部原型（Greenfield）** | 高自主端到端实现（单主循环连跑构建、单测与 Playwright 多阶段验收） | 架构分层测试、严格类型检查、已知坏版校准过的测试门禁 | 连续两轮修改开始复制粘贴绕过类型约束，或测试跳过数 `> 0` |
| **高覆盖率现代生产单仓** | 局部功能切片、CVE／依赖升级与跨模块重构起草，核心文件保留人工精审 | `git merge-tree` 冲突预检、动态端口 worktree 隔离夹具、高爆炸半径路径 Hook | PR 评审耗时超过手写 1.5 倍，或合并后 14 天内返工率上升 |
| **缺单测的遗留存量系统（Brownfield）** | **只读代码考古、影响面定位与表征测试（Characterization Test）补齐**，禁止无人值守直接改业务 | 先在独立只读会话提取现有输入输出快照，人工确认业务语义后再小步改 | Agent 为凑绿灯自行猜测未文档化的历史边界，或塞满全量 schema 导致提示失控 |
| **外部开源上游（OSS Upstream）** | 本地辅助定位与回归生成，**每一行对外 PR 由人类提交者逐行消化并亲自作答** | 遵守上游 AI 披露规范、本机跑通目标多版本矩阵（如 Python 3.12–3.14） | 提交者无法脱离 AI 解释某段内存所有权或并发锁为何这样写 |

### 早期工作流与失败案例基线（2026-10-10）

**先读作者原帖，不把单篇工作流包装成全社区统计。** GitHub 原帖的读取结果汇总在 [24 社区工作流](24-community-workflows.md)：Superpowers 的计划与测试共享盲点、接口修改后的计划漂移；Pi 用户的 Issue 驱动开发、单次硬预算和提示裁剪；BAML 的公开交付与 Ghostty 的维护者责任讨论。

**依据**： 上表六组一手工程博客、源码提交、[Zep 149 团队调研（11-12）](https://www.getzep.com/blog/what-is-a-company-brain/)与 GitHub 工作流原帖汇总（2026-12-08 核实）。

## 1. 已关闭的需求，是否已适合采用

**先核发布实现和实际入口，再判断关闭的 issue 能否采用；关闭只说明维护者如何处理请求。** 原来的 2026-10-03 点赞排行没有任务、用户或版本分母，不再据此判断“共同头号痛点”或“两家功能基本趋同”；成本、质量与平台选择回到各自专题。

以 Codex 的敏感文件排除请求 #2847 为例，三件事会改变采用判断：

- **实现确实存在。** Windows deny-read 的固定补丁已包含于已发布的 CLI 0.138.0；维护者 6 月因 Beta 权限 profile 已提供该能力而关闭请求，同时说明 App 接入当时仍在完善。
- **关闭后仍有不同入口的反例。** 7 月使用者报告，同机同配置下 CLI 0.145.0 拒绝读取，而 Windows App 26.721.31836 仍读取；这是历史自报，不能当成当前 App 故障已复现。
- **当前采用条件已变化。** 官方现在列出原生 Windows 等平台支持，但权限 profile 仍为 Beta，且旧沙箱配置可能覆盖它的选择。具体如何选、何时暂缓，见 [10：Codex 文件排除的采用条件](10-security.md#codex-文件排除的采用条件)。

限制：没有当前 App 构建的实际拒绝结果，不把 CLI 发布、旧用户反馈或测试定义外推为所有入口已经修复；完整证据与反证见[来源记录](research/2026-10-12-community-source-records.md#codex-文件排除从关闭请求到采用条件)。

**依据**： 2026-10-03 点赞排行不再作为采用依据； [Codex issue #2847](https://github.com/openai/codex/issues/2847)、[固定补丁 `46f30d0`](https://github.com/openai/codex/commit/46f30d02828bd4c52827e5f0482a6f2a982cce5b)； 7 月使用者报告（见来源记录）； Codex 文件排除的采用条件（见正文）；核实 2026-10-12。

## 1.5 开源维护者与团队对 AI 代码的接收新规

**2026 下半年开源社区对 AI 辅助贡献的态度已从“争论允不允许用”收敛为“谁对审查成本和隐藏缺陷负责”。** 无论是 Ghostty [`#8289`](https://github.com/ghostty-org/ghostty/issues/8289) 的明确立规，还是 Immich `#26070` 披露 Codex 辅助 SQL 核对后经历两轮人工重构合入（见 [24 §7](24-community-workflows.md#接收方如何接管immich-的删除同步补丁)），对外或跨团队提交 AI 辅助代码时均须守住三条底线：

```mermaid
flowchart TD
  Draft["Agent 生成候选补丁与新测试"] --> SelfRead{"提交者本人能否逐行解释边界与内存/并发语义？"}
  SelfRead -->|"不能解释或未实跑"| Drop["⛔ 禁止外发 PR：先在本地补最小复现或转只读问题报告"]
  SelfRead -->|"已消化并删净无关改动"| RedGreen{"在未修基线上新测试是否因目标缺陷必红、修复后必绿？"}
  RedGreen -->|"否 (假绿或大量 skip)"| FixTest["修正断言与夹具，严禁带 skip 闯关"]
  RedGreen -->|"是"| Disclose["✅ 按目标仓规范披露辅助范围与实跑环境矩阵 (区分已测 / 未测平台)"]
```

- **禁止把上游 CI 和维护者当免费验证器**：本地没跑通的跨平台分支（如 macOS／Windows 或特定 Python／Node 版本）必须在 PR 正文如实标为“未在实机验证”，绝不复制 Agent 生成的“已在所有平台充分测试”套话。
- **收缩 Diff 到最小充要集**：Agent 常顺手格式化相邻未触碰函数或补一堆无关防御分支；提交前用 `git add -p` 剥离所有与目标缺陷无关的噪声行，直接决定维护者愿不愿意点开审阅。

**依据**： [Ghostty #8289](https://github.com/ghostty-org/ghostty/issues/8289)、[Immich #26070 接管记录](research/2026-10-13-immich-handover.md)、[上游贡献决策页](decisions/upstream-contributions.md)；核实 2026-12-08。

## 2. Claude Code 与 Codex：何时需要第二工具

**已有工作流能交付，就不因口碑增加第二套工具；先记录一次具体能力缺口（漏检、返工或工具障碍），再按次试用第二工具。** 本页撤回“常见做法是两个都用”作为默认采用理由，也不再把速度、UI 或性价比写成两家的固定强项。

4 月原帖与 7 月原帖能保留的是使用条件，而不是胜负：

- **任务不同，偏好也不同。** d-lo 说 Codex 更合自己的 CLI 任务管理方式；beecasthurlbow 的速度感受限定于小型非遗留项目；aykutulis 则认为复杂系统中 Claude 少返工。这些都是历史作者自述。
- **确有交叉使用，尚不证明值得默认双持。** wek 与 bicepjai 描述交叉检查，但相关评论未附可追查的漏检、修复与复测产物，也没有单工具对照。即使在 2026 年 11 月官方 [`codex-plugin-cc`](https://github.com/openai/codex-plugin-cc) 支持从 Claude Code 内部混派 `/codex:review` 后，社区也曝出冷启动审阅循环因未设上限在单次任务吃掉 `79.4M` 输入 token、且插件根目录混放 `plugin.json` 导致 Codex 静默跳过 Hook 的反例（见 [13 Top 5](13-frontier-radar.md#本周-top-5)）。评审是否值得加一层，见 [09 的采用条件](09-review-and-quality.md#30-秒结论)；没有补上实际缺口，就撤回额外层。

两串自选回复不能估计采用率或隔离模型与任务差异；作者、日期与反证见[来源记录](research/2026-10-12-community-source-records.md#历史口碑不能直接推出双工具采用)。

**依据**： 第二工具采用判断； [d-lo 回复](https://news.ycombinator.com/item?id=47751351)、[beecasthurlbow 回复](https://news.ycombinator.com/item?id=48990675)、[aykutulis 回复](https://news.ycombinator.com/item?id=48995909)、[wek 回复](https://news.ycombinator.com/item?id=48996640)、[bicepjai 回复](https://news.ycombinator.com/item?id=48999094)； [4 月原帖](https://news.ycombinator.com/item?id=47750069)、[7 月原帖](https://news.ycombinator.com/item?id=48989357)；核实 2026-12-08。

## 3. Cursor：按实际接入路径判断是否迁移

**OpenAI 与 SpaceX 已于 2026-12-02 达成新供模协议，无需因“断供传言”恐慌性迁移。** SpaceX 收购 Cursor（现更名为 **Grok Build**）后，OpenAI 虽曾在 8 月拟定 11-12 停供并于当日临时顺延，但双方已于 **2026-12-02** 签署[正式新协议](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)，保留 Grok Build 内的 OpenAI 模型供给并进一步开放 **`gpt-6.2-astra`** 接入。

评估去留只需看实际工程路径：Grok Build 原生托管模型、编辑器内独立 Codex 扩展、自带 API Key（BYOK）的计费口径与数据留存条款各不相同，不可混用。仅在必需工具链、企业合规域或真实任务性价比不达标时再迁移；早期过渡期脉络见[来源记录](research/2026-10-12-community-source-records.md#cursor-供模计划与实际入口2026-10-15-补核)，套餐核算见 [02](02-models-and-cost.md#3-订阅额度与成本控制)。

**依据**：[OpenAI 对 Cursor/SpaceX 供模决定与 12-02 更新公告](https://openai.com/index/our-decision-on-cursor-following-its-acquisition-by-spacex/)（2026-12-05 核实）。

<a id="4-生产力证据来源范围见各行"></a>

## 4. 生产力证据与采用边界

**准备改变工作流时，先找与你的任务、样本和收益口径相近的一行，再比较完成质量、返工和总投入；新增环节未补上缺口或成本超过收益，就收窄／撤回。**

| 研究 | 结论 |
|---|---|
| METR 2025 随机对照试验（2025 年 2–6 月数据） | 资深开源开发者使用 AI 后，完成任务的时间**多了 19%**（置信区间 +2% 到 +39%），但他们**事后认为快了约 20%** |
| METR 2026-02 更新（2025-08 开始的新实验） | 原有参与者的耗时变化为 **−18%**（置信区间 −38% 到 +9%，即可能变快）；新招募的开发者为 **−4%**（−15% 到 +9%），**都不显著**。METR 认为数据不可靠：很多开发者不愿意“不用 AI 工作”，30–50% 的人刻意不提交不想手工做的任务；时薪从 150 美元降到 50 美元；同时开多个 Agent 时耗时测不准。METR 判断 2026 年初的提速大概率比 2025 年大，但这组数据只是“非常弱的证据”，正在重新设计实验 |
| METR 2026-05 问卷（349 名技术人员，2026 年 2–4 月） | 自报的**价值提升中位数为 1.4–2 倍**，速度提升中位数为 3 倍；回溯 2025-03 约 1.3 倍，预测 2027-03 为 2.5 倍。METR 提醒：问卷通常高估，2025 年的实验里人们平均高估了约 40 个百分点 |
| 企业上下文层（Company Brain）149 团队调研（2026-11 汇总） | 为 Agent 自建跨系统企业知识层的团队中，**55% 中途放弃**，主因几乎全是知识保鲜与权限同步的持续维护负担压垮收益 |
| GitClear 2026（厂商公开摘要与图示） | 重复指标上升、移动占比下降可提示抽检；单位与定义冲突不支持直接计算维护成本或 AI 因果，见 [09](09-review-and-quality.md)。另条 2026-01 效率报告未复核，不据此预测当前团队提速 |
| 不同实践者的自述 | [《2x, not 10x》](https://obryant.dev/p/2x-not-10x/)作者描述初稿后仍需大量结构迭代；另一评论者自报评审耗时为手写的 2–3 倍；研究任务使用者描述过去不会尝试的任务，也抱怨代码冗长。三者不是同一人的完整成本记录 |

**采用判断**：外部研究与个案的任务复杂度和统计口径差异极大，团队评估必须实测本地交付周期与返工率——METR 2025 随机试验中开发者主观自评提速 20%、实测反而慢 19%，证明体感不能替代计时与缺陷率度量；对自建上下文图谱或原本不做的新增边角任务，也须先核算持续维护负担与产物实际采用率，而非单数 PR 数量（详见[来源记录](research/2026-10-12-community-source-records.md#实践者倍率分清作者与收益口径)、[09](09-review-and-quality.md) 与 [18](18-team-adoption.md)）。

### 用本地 Git 历史替代主观体感的 14 天返工率自测

与其在团队例会上争论“大家觉得提速了多少”，不如在主干直接跑一段零依赖 Git 统计脚本，把**窗口内多次修改（`multi_touch_ratio`）**与**后续提交带修复/回滚信号（`fix_revert_rework_ratio`）**分开输出，观察接入新工作流前后 14 天内是否出现真实返工恶化：

```python
#!/usr/bin/env python3
"""Measure post-commit multi-touch & fix/revert rework ratios from local Git log (Monorepo & shallow-aware)."""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path

FIX_RE = re.compile(r"(?i)(?:^|[\s:(\[/])(?:fix(?:up|es|ed)?|revert|hotfix|bugfix|patch)(?:\b|[:(\[])|修复|回滚")
NON_FIX_CONV_PREFIX_RE = re.compile(r"(?i)^(?:feat|docs|test|tests|chore|build|ci|style|perf|refactor)(?:\([^)]*\))?!?:")
EXPLICIT_REVERT_OR_CN_FIX_RE = re.compile(r"(?i)\brevert\b|修复|回滚")
CHANGELOG_RE = re.compile(r"(?i)^changelog(?:\.[a-z0-9]+)?$")
GENERATED_LOCKFILES = {
  "pnpm-lock.yaml", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock",
  "bun.lock", "bun.lockb", "uv.lock", "poetry.lock", "cargo.lock",
  "gemfile.lock", "composer.lock", "go.sum",
}


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(path: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return path.is_symlink() or bool(is_junc and is_junc(path))


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for cand in (abs_p, abs_p.resolve()):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return abs_p.resolve()


def _is_generated_noise(rel_posix: str) -> bool:
  leaf = rel_posix.rsplit("/", 1)[-1].lower()
  if leaf in GENERATED_LOCKFILES or leaf.endswith((".min.js", ".min.css")):
    return True
  return bool(CHANGELOG_RE.match(leaf))


def _is_fix_rework_subject(subject: str) -> bool:
  s = subject.strip()
  if NON_FIX_CONV_PREFIX_RE.match(s):
    return bool(EXPLICIT_REVERT_OR_CN_FIX_RE.search(s))
  return bool(FIX_RE.search(s))


def _resolve_scopes(repo_checked: Path, top: Path, raw_scopes: list[str] | None) -> list[str]:
  if raw_scopes:
    out: list[str] = []
    for raw in raw_scopes:
      s = raw.strip().replace("\\", "/")
      if not s or s.startswith("-") or Path(s).is_absolute():
        raise ValueError(f"invalid --scope path: {raw!r}")
      cand = _check_nonsymlink(repo_checked / s, "--scope")
      if not cand.is_relative_to(repo_checked):
        raise ValueError(f"--scope escapes target directory: {raw!r}")
      rel = cand.relative_to(top).as_posix()
      if rel and rel != "." and rel not in out:
        out.append(rel)
    return out
  if repo_checked != top:
    return [repo_checked.relative_to(top).as_posix()]
  return []


def measure_14d_rework(
  repo: Path,
  since_days: int = 60,
  window_days: int = 14,
  top: int = 5,
  anchor_head: bool = False,
  ref: str = "HEAD",
  *,
  scopes: list[str] | None = None,
  include_generated: bool = False,
) -> dict[str, object]:
  if since_days <= 0 or window_days <= 0 or top < 0:
    raise ValueError("since_days and window_days must be positive integers, and top >= 0")
  if not ref.strip() or ref.strip().startswith("-"):
    raise ValueError(f"invalid Git ref: {ref!r}")
  repo_checked = _check_nonsymlink(repo, "repo")
  if not repo_checked.is_dir():
    raise ValueError(f"repository directory not found: {repo}")
  top_proc = subprocess.run(["git", "-C", str(repo_checked), "rev-parse", "--show-toplevel"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  if top_proc.returncode != 0 or not top_proc.stdout.strip():
    raise RuntimeError((top_proc.stderr or "not a Git working tree").strip())
  git_top = _check_nonsymlink(Path(top_proc.stdout.strip()), "git toplevel")
  eff_scopes = _resolve_scopes(repo_checked, git_top, scopes)
  sh_proc = subprocess.run(["git", "-C", str(git_top), "rev-parse", "--is-shallow-repository"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  is_shallow = sh_proc.returncode == 0 and sh_proc.stdout.strip().lower() == "true"

  since_arg = f"--since={since_days}.days"
  if anchor_head:
    ts_proc = subprocess.run(
      ["git", "-C", str(git_top), "log", "-1", "--format=%ct", "--end-of-options", ref],
      text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60,
    )
    if ts_proc.returncode != 0 or not ts_proc.stdout.strip().isdigit():
      raise RuntimeError((ts_proc.stderr or ts_proc.stdout or f"cannot resolve {ref} timestamp").strip())
    head_ts = int(ts_proc.stdout.strip())
    since_arg = f"--since=@{max(0, head_ts - since_days * 86400)}"
  cmd = [
    "git", "-c", "core.quotepath=false", "-C", str(git_top), "log", "--reverse", since_arg,
    "--no-merges", "--format=COMMIT\t%H\t%ct\t%s", "--name-only", ref, "--",
  ]
  if eff_scopes:
    cmd.extend(f":(top){sc}" for sc in eff_scopes)
  proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  if proc.returncode != 0:
    raise RuntimeError((proc.stderr or proc.stdout or f"git log failed (exit {proc.returncode})").strip())
  touches: dict[str, list[tuple[int, int, str, str]]] = defaultdict(list)
  excluded_gen: set[str] = set()
  commits_scanned, cur_sha, cur_ts, cur_subj = 0, "", 0, ""
  for line in (proc.stdout or "").splitlines():
    if line.startswith("COMMIT\t"):
      _, cur_sha, ts_str, cur_subj = line.split("\t", 3)
      cur_ts = int(ts_str)
      commits_scanned += 1
    elif line.strip() and cur_sha:
      rel_p = line.strip()
      if eff_scopes and not any(rel_p == sc or rel_p.startswith(sc + "/") for sc in eff_scopes):
        continue
      if not include_generated and _is_generated_noise(rel_p):
        excluded_gen.add(rel_p)
        continue
      touches[rel_p].append((cur_ts, commits_scanned, cur_sha, cur_subj))
  window_s = window_days * 86400
  multi_touch, fix_reworked = 0, 0
  for events in touches.values():
    events.sort(key=lambda ev: (ev[0], ev[1]))
    has_multi, has_fix = False, False
    for i in range(len(events) - 1):
      if events[i + 1][0] - events[i][0] <= window_s:
        has_multi = True
        if _is_fix_rework_subject(events[i + 1][3]):
          has_fix = True
    multi_touch += int(has_multi)
    fix_reworked += int(has_fix)
  total = len(touches)
  warnings: list[str] = []
  if is_shallow:
    warnings.append("SHALLOW_CLONE_INCOMPLETE_WINDOW: shallow repository history may truncate the rework window; run git fetch --unshallow")
  if commits_scanned == 0:
    warnings.append(f"no non-merge commits found in last {since_days} days; widen --since-days, pass --anchor-head, or unshallow clone")
  top_churn = [{"path": p, "touches": len(ev)} for p, ev in sorted(touches.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:top]]
  return {
    "since_days": since_days, "window_days": window_days, "anchor_head": anchor_head,
    "shallow_clone": is_shallow, "scopes": eff_scopes,
    "commits_scanned": commits_scanned, "touched_files": total,
    "excluded_generated_files": len(excluded_gen),
    "multi_touch_within_window": multi_touch,
    "multi_touch_ratio": round(multi_touch / total, 4) if total else None,
    "fix_or_revert_reworked_within_window": fix_reworked,
    "fix_revert_rework_ratio": round(fix_reworked / total, 4) if total else None,
    "top_churn_files": top_churn, "warnings": warnings,
  }


def _run_selftest() -> int:
  with tempfile.TemporaryDirectory(prefix="rework_14d_st_") as td:
    root = Path(td).resolve()
    repo = root / "mono"
    (repo / "packages" / "a").mkdir(parents=True)
    (repo / "packages" / "b").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "config", "user.email", "42+t@users.noreply.github.com"], cwd=repo, check=True, timeout=60)
    (repo / "packages" / "a" / "x.ts").write_text("1\n", encoding="utf-8")
    (repo / "packages" / "b" / "y.ts").write_text("1\n", encoding="utf-8")
    (repo / "pnpm-lock.yaml").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "commit", "-q", "-m", "feat: init"], cwd=repo, check=True, timeout=60)
    (repo / "packages" / "b" / "y.ts").write_text("2\n", encoding="utf-8")
    (repo / "pnpm-lock.yaml").write_text("v2\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "commit", "-q", "-m", "fix: patch b and lock"], cwd=repo, check=True, timeout=60)
    sub_a = measure_14d_rework(repo / "packages" / "a", anchor_head=True)
    full = measure_14d_rework(repo, anchor_head=True)
    if sub_a["touched_files"] != 1 or sub_a["multi_touch_ratio"] != 0.0:
      raise RuntimeError(f"subpackage scope leak: {sub_a}")
    if full["excluded_generated_files"] != 1 or full["fix_or_revert_reworked_within_window"] != 1:
      raise RuntimeError(f"lockfile exclusion or fix count failed: {full}")
  print(json.dumps({"selftest": "passed"}))
  return 0


def main(argv: list[str] | None = None) -> int:
  if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
  ap = argparse.ArgumentParser(description="Measure post-commit rework ratio from local Git log.")
  ap.add_argument("repo", nargs="?", default=".", help="Path to a local Git repository or subpackage (default: .)")
  ap.add_argument("--since-days", type=int, default=60, help="Lookback window in days (default: 60)")
  ap.add_argument("--window-days", type=int, default=14, help="Rework interval in days (default: 14)")
  ap.add_argument("--top", type=int, default=5, help="Number of highest-churn files to list (default: 5)")
  ap.add_argument("--anchor-head", action="store_true", help="Anchor --since-days window to --ref commit timestamp instead of wall-clock now")
  ap.add_argument("--ref", default="HEAD", help="Target Git ref to scan (default: HEAD)")
  ap.add_argument("--scope", action="append", default=None, help="Repeatable relative subdirectory scope inside repo")
  ap.add_argument("--include-generated", action="store_true", help="Include lockfiles, minified bundles, and CHANGELOG in ratios")
  ap.add_argument("--fail-on-shallow", action="store_true", help="Exit 1 when repository is a shallow clone with truncated history")
  ap.add_argument("--selftest", action="store_true", help="Run deterministic offline self-tests")
  args = ap.parse_args(argv)
  if args.selftest:
    return _run_selftest()
  try:
    res = measure_14d_rework(
      Path(args.repo), args.since_days, args.window_days, args.top,
      anchor_head=args.anchor_head, ref=args.ref,
      scopes=args.scope, include_generated=args.include_generated,
    )
  except (ValueError, RuntimeError) as exc:
    print(f"Error: {exc}", file=sys.stderr)
    return 2
  print(json.dumps(res, ensure_ascii=False, indent=2))
  return 1 if (args.fail_on_shallow and res.get("shallow_clone")) else 0


if __name__ == "__main__":
  raise SystemExit(main())
```

> 适用边界：脚本对传入的 Monorepo 子包目录自动按 `:(top)<subpath>` 限定路径（支持 `--scope`）、默认剥离锁文件与 `CHANGELOG` 噪音并对浅克隆显式发出 `SHALLOW_CLONE_INCOMPLETE_WINDOW` 告警（`--fail-on-shallow` 可阻断门禁），不替代线上缺陷率或跨 PR 语义归因（实测见[14 天返工率实测](research/2026-12-12-git-rework-ratio-trial.md)与[跨仓切片预检实测](research/2026-12-18-minimal-bash-loop-slice-worktree-pr-preflight-and-rework-ab-oss-trial.md)）。

**依据**： METR [2025 RCT](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)、[2026-02 实验设计更新](https://metr.org/blog/2026-02-24-uplift-update/)、[2026-05 问卷](https://metr.org/blog/2026-05-11-ai-usage-survey/)、[Zep 企业上下文层维护调查（11-12）](https://www.getzep.com/blog/what-is-a-company-brain/)、GitClear 2026、[《2x, not 10x》](https://obryant.dev/p/2x-not-10x/)、[HN #49118572](https://news.ycombinator.com/item?id=49118572)、[HN #49116268](https://news.ycombinator.com/item?id=49116268)；核实 2026-12-08。

## 5. 正在被讨论的话题

**按你正在做的任务查下表，不要按话题热度逐条采纳；八项讨论各自对应本仓的采用条件和决策页。**

| 话题 | 主要观点 | 本仓库对应文档 |
|---|---|---|
| Harness Engineering 是否取代提示工程 | 模型权重你只能租，围绕模型的工具、测试、目录信任与门禁才是你拥有的工程资产；但旧模型补丁逻辑须随模型换代定期清理 | [16](16-building-agents.md) / [24 改造清单](24-community-workflows.md#仓库级-agent-就绪度改造清单repo-readiness-for-agents) |
| MCP 的价值与 `2026-07-28` 无状态化 | 已有 CLI 足够就不新增；缺少受限窄接口或多轮补参（MRTR）时再试 MCP。凭证权限与进程隔离须单独核对，协议本身不是沙箱 | [04](04-mcp.md#2-mcp-vs-cli按任务与调用路径选择) |
| SDD 是否是“瀑布回归” | 只为容易猜错或丢失的约束保留规格；已有任务与测试足够就直接做，实现发现冲突时更新规格，不为服从旧计划继续做错 | [07](07-workflows.md#5-spec-驱动开发sdd) |
| 多 Agent 并行与角色扮演是否值得 | 淘汰 PM／QA 传话筒；只拆只读探索或可独立验收的 worktree 写入，把整合与评审计入成本，评审积压就减并发 | [08](08-multi-agent.md) / [21 §2](21-agent-patterns.md#评审越多不一定越好) |
| 指令文件有没有用 | 写猜不到的命令与禁改红线有效（本仓 E3 回归补测率 2/9→9/9），写空泛工程教科书只烧缓存预算；用盲测对照组检验增删 | [03](03-context-engineering.md#22-指令文件到底有没有用研究证据) / [19 §4](19-experiments.md#4-e3指令文件长短) |
| 软件工厂能不能不读代码 | OpenAI 零手写内测与 HumanLayer 重写都是特定高覆盖测试条件下的团队自报；测试通过不自动免除高爆炸半径文件的人工审查 | [14](14-synthesis.md#1-规律一验证覆盖与自主权分开判断)；[历史争论](13-frontier-radar.md#28-harness-engineering之争工程能不能替代读代码) |
| 记忆服务还是仓库活文档 | 最新任务记录与代码内契约够用就不加外部记忆库（55% 自建企业知识层死于维护过期）；持续召回旧决定就撤回 | [03](03-context-engineering.md#4-跨会话记忆) |
| 人工审批是否可靠 | 模拟审批游戏与连点疲劳均提示漏判风险，不能据此取消高危拦截；把低风险只读放行、把精力留给核心文件与外部副作用审批 | [10](10-security.md#2-2026-年的真实事件与研究) |

**依据**： 上表对应主专题与页首六组 2026 下半年一手来源；核实 2026-12-08。

## 6. 社区体验能改变哪些选择

**先按你的具体选择查一行，再核证据是否覆盖你的任务；不因热帖分数统一降模型档位，不因乐趣争论要求关键模块必须手写，也不因文件格式开放就认定常驻工具容易迁移。** 下面原帖只支持按具体任务检查，不能代表社区共识。

| 选择 | 原帖中可保留的证据与反证 | 本页判断 |
|---|---|---|
| 是否用更便宜的模型 | 同串讨论里，例行调试使用者报告低档模型够用；SRE 使用者则区分例行健康检查与动态调查，报告后者有工具使用障碍；Terminal-Bench 4.1 中 GPT-6.2 Sol 以 `\$349` 追平千元级旗舰也印证分档潜力 | 边界清楚、有强确定性验证器兜底的任务优先试高性价比主力档（如 GPT-6.2 Sol）；动态排障遇工具障碍即升档。正式预算规则见 [02](02-models-and-cost.md#3-订阅额度与成本控制)／[18](18-team-adoption.md) |
| 是否必须亲手写关键模块 | 一位作者担心技能生疏；另一位作者描述自己定目标、反馈设计而委托实现；Thorsten Ball 建议只严审约 5 个核心高爆炸半径文件与迁移脚本 | 乐趣与担忧不是长期维护实验，撤回“必须全手写”的推论；按爆炸半径分配人工深审预算，交付是否可接手按 [09](09-review-and-quality.md) 判断 |
| 是否因开放格式采用常驻工具 | 导出 Markdown 的提议没有迁移结果；另一回复也把可导出作为前提，并指出 API 连接的重要性；Codex `0.169+` 未信任目录跳过 `AGENTS.md` 与 `plugin.json` 遮蔽问题证明跨端并非零摩擦 | 暂不凭 `AGENTS.md`、Skills 或 MCP 就承诺零迁移成本；跨工具复用前必须实跑各宿主的加载诊断与权限校验，见 [10](10-security.md) 与 [13](13-frontier-radar.md) |

公司成本新闻、社会事件、产品热度与点数表不提供这里所需的任务结果、预算执行或迁移证据，不作为选择依据；原帖范围与反证见[来源记录](research/2026-10-12-community-source-records.md#社区体验额度与迁移不能代替采用证据)。

**依据**： [例行调试使用者](https://news.ycombinator.com/item?id=49999802)、[SRE 使用者](https://news.ycombinator.com/item?id=49998245)、[技能生疏作者](https://news.ycombinator.com/item?id=49980570)、[委托实现作者](https://news.ycombinator.com/item?id=49984233)、[导出 Markdown 提议](https://news.ycombinator.com/item?id=49903477)、[另一回复](https://news.ycombinator.com/item?id=49901636)；核实 2026-12-08。

## 7. 中文社区：额度与交付自述

**不要根据“额度打六折”或“搭配最划算”升级订阅、换模型；先看原帖有没有可复算的任务、前后基线和计量过程。**

额度原帖第 7 条回复虽自报同模型跨档试用得“六折”判断，但无公开任务、基线或计量；第 8–9 条感受相反，第 5 条还报显示与限额不同步。档位、推理设置与五小时／周窗口不可混算成性价比排名；开源客户端（如 [`@opencode/cli`](https://github.com/anomalyco/opencode) `v2`）的限时免费模型各有独立数据保留条款，勿喂入未脱敏业务代码。预算核算见 [02 §3](02-models-and-cost.md#3-订阅额度与成本控制)；10-17 核查的 Pro 200 过渡条件已归为历史。

**团队交付原帖只支持检查产物能否被解释、修改和接手。** 它描述成员不理解组件输入输出；回复既有强调理解责任的，也有支持继续依靠 AI 定位的。这不能证明 AI 普遍造成技能退化或必须改回手写。

**账户事件只作线索，调查不在本页范围。** 封号原因猜测、会话保留天数、国产组合采用率与未核工具指控不构成迁移、备份配置或安全选择的依据；对应契约见 [10](10-security.md) 与 [18](18-team-adoption.md)。

**中文产品作者把产品取舍、Agent 验证和真实用户版本分开处理，可借的是可检查的完成条件。** 宝玉／Tw93 的原文与 BaoCut 独立用户反例见[24 的产品验收](24-community-workflows.md#中文产品实践先定观察面再让-agent-验收)；不据个人偏好推荐固定双持或普遍免审。

### 读社区热帖做技术决策前的四问自检

每当在 HN、Reddit、X、V2EX 或技术群看到“某新模型／新工作流让效率翻五倍”或“某工具已废”时，按以下四问快速过筛，任何一条答不上来就仅归入待观察线索，不改生产默认配置：

1. **分母与任务形状是什么？** 是全新单人小应用（Greenfield），还是带历史迁移与跨团队接口的百万行存量库？有没有包含失败重试与返工时间？
2. **控制变量了吗？** 换模型时有没有同时换 CLI 版本、温度／effort 档位、提示词或评测时间戳（如 Bug Hunt Bench 曾因文件 `mtime` 泄漏让模型缩小搜索范围）？
3. **验证器经过坏版校准了吗？** 宣称“全部测试绿灯通过”时，实际跑了多少用例、有没有 `skipped`、部署成功背后同 SHA 的 Test 工作流是否真为 `0`？
4. **30 天后代码还在被维护吗？** 是一次性演示截图，还是合并进主干并经受了第二次、第三次连续需求修改（见 [22 连续需求评估](22-agent-evaluation.md#连续需求先分清旧债新回归与测量问题)）？

**依据**： [V2EX 额度讨论](https://www.v2ex.com/t/1246316)、[V2EX 团队交付讨论](https://www.v2ex.com/t/1246486)； 宝玉／Tw93 产品实践与 BaoCut 独立用户反例（见正文 24 页）；本节核实 2026-10-17，2026-12-08 补核。

## 来源

以下为正文未直接链接的检索入口与背景帖。

- 官方与一线工程复盘：[OpenAI Harness Engineering](https://openai.com/index/harness-engineering/)、[Anthropic Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents)、[Anthropic Managed Agents](https://www.anthropic.com/research/managed-agents)、[Shopify River Vulnerability Remediation](https://shopify.engineering/river-vulnerability-remediation)、[Mitchell Hashimoto Blog](https://mitchellh.com/writing/my-ai-adoption-journey)、[Simon Willison Agentic Engineering Patterns](https://simonwillison.net/guides/agentic-engineering-patterns/)
- [claude-code issues（按点赞排序）](https://github.com/anthropics/claude-code/issues?q=is%3Aissue%20sort%3Areactions-%2B1-desc)、[codex issues（按点赞排序）](https://github.com/openai/codex/issues?q=is%3Aissue%20sort%3Areactions-%2B1-desc)
- HN：[Claude Code now reads AGENTS.md](https://news.ycombinator.com/item?id=49760187)
- [Cursor 论坛：Pricing megathread](https://forum.cursor.com/t/pricing-megathread-and-q-a/116395)
- HN（10 月）：[Meta 和微软压缩 Claude 用量](https://news.ycombinator.com/item?id=49997161)、[Vibecoding isn't as fun](https://news.ycombinator.com/item?id=49979306)、[How to keep enjoying programming](https://news.ycombinator.com/item?id=49854875)、[Dots](https://news.ycombinator.com/item?id=49896604)
