# 18 · 团队落地与治理

> 面向在团队或公司推广 AI coding 的负责人，按接收承诺组织推进路线、准入、成本、效果与人员成长。

## 当前最高水平：按接收承诺扩展

**先按要承担的承诺选择试点或放量，不按使用人数或生成量放行。** 2026 年团队参照如下：

| 主要选择 | 领先替代与证据 | 决定 |
|---|---|---|
| 原型尽快被使用 | Shopify Quick／Beauchamp、Pilon，6月10日：内部受限共享平台 | 采用低后果真实试用；额外保密、外部用户或常驻服务另核接收承诺 |
| 扩大贡献者范围 | Monzo Agent Chip／Deshayes、Haley，8月13日：问题附近的人起草，工程师接收 | 保留用途与维护接收者，不因平台统一就取消产品责任 |
| 缩短常规改动等待 | Imprint small-change／Will Larson，10月17日：限定资格快速审批，结果尚早 | 窄试可验证任务，保留敏感路径与强制审批；普遍免审收益未覆盖 |
| 扩大生产变更频率 | Spotify／Tyson Singer，9月16日：自动升级过检查仍生产失败，调整恢复与响应安排 | 生成与生产放量分开；按响应和恢复容量窄放量，不据产出扩大生产承诺 |

以上为不同团队的公开自报，团队采用资料包见[生成与生产放量记录](research/2026-10-12-community-source-records.md#p58续接生成与生产放量分开)。

**依据**： [Shopify Quick／Beauchamp、Pilon（6月10日）](https://shopify.engineering/quick)、[Monzo Agent Chip／Deshayes、Haley（8月13日）](https://monzo.com/blog/building-agent-chip)、[Imprint small-change／Will Larson（10月17日）](https://lethain.com/small-changes/)、[Spotify／Tyson Singer（9月16日）](https://engineering.atspotify.com/2026/9/ai-changed-how-spotify-builds-what-we-learned-and-fixed-about-quality-at-higher-velocity)； 不同团队公开自报的比较与接收边界（见正文）；核实 2026-10-22。

## 1. 先看结论

**先按接收能力逐项决定开放试用、长期接收、减少人审与生产放量，再把规则、成本和度量落到可核查的做法。**

1. **按接收能力扩大承诺**：开放试用、长期接收、减少人审与生产放量分别决定。Agent可持续生成候选，团队不必同步提高生产变更频率；先核评审、响应与恢复能力（§2）。
2. **规则写在仓库里、像代码一样评审**：AGENTS.md、`.claude/settings.json`、Skill、Hook 进版本控制；组织策略托管下发，核组织、入口与执行边界（见 §4）。
3. **成本可归属，停用规则按实际风险决定**：按全任务投入／收益设预算、提醒与必要停用条件，核覆盖和停用影响，不凭其他公司新闻统一降档／设硬上限，见§5。
4. **衡量结果而不是产出**：主观感受不能代替任务测量。METR 2025 年 2–6 月的资深开源开发者实验中，实测耗时增加 19%，参与者事后却自评提速约 20%；这是历史样本，不能预测当前团队收益，见 [11 的证据范围](11-community-pulse.md#4-生产力证据来源范围见各行)。
5. **交付须有真实的人或团队接收**：发起人对委托给 Agent 的工作负责，接收方确认产品取舍及维护范围；bot 署名不能承担责任。Godot 的政策公告仍要求贡献者承担解释与修复责任，不由一次移交免除。

**依据**： METR 2025 年 2–6 月实验（详见正文 11 的证据范围）、本页采用判断； [Godot 贡献政策](https://godotengine.org/article/contribution-policy-2026/)；核实 2026-10-22。

## 2. 推广路线

**🟡 从一项已获准的真实任务试起，再按下列四项独立决定扩展；单 Agent 已满足交付就可保持。** 不按“2–5人试点→全员→自动化”升级，复用现有平台、测试与评审。

**先在现有任务条目或 PR 中写清目标、允许的工具与数据、接收者和验证方式。** Agent 交当前产物、实际检查结果与未完成项；接收者在原工作环境使用结果，下一次自然修改继续维护，再按返工与响应负担决定扩大或撤回。没有真实接收者，就保持试用，不为验收新造组织、账号或治理台账。

本页的团队推广路线仍待真实团队按现有工作验证；公开案例与厂商契约是选择依据，不等于本仓已验证组织托管、数据政策、成本停用或生产放量。

| 决定 | 当前默认 | 扩展／撤回条件 |
|---|---|---|
| **开放试用** | 在获准工具、数据和受限环境中做真实任务；临时原型不必先变成生产服务 | 用途确有价值再扩；需要保密隔离、外部用户或常驻任务时，重核环境与接收承诺 |
| **团队接收** | 使用者验结果；明确哪位人或哪个团队承接部署、故障、恢复与下一修改，平台可分担运维 | 接收者能使用并完成后续修改再扩大承诺；无人接管、证据不对应当前产物或返工积压就先收窄 |
| **减人审／持续自动化** | 🧪 只在已可验证的任务类窄试，保留强制审批与敏感路径例外 | 合看等待、返工／事故、恢复与运维投入；恶化就缩小范围或恢复人审，不按产量放宽 |
| **生产放量** | 无人值守生成与生产放行分开；先保持已有上线节奏，在响应和恢复能力可用的范围窄放量 | 当班能力、在途变更或恢复负担饱和时减批／延后生产放行；获准的隔离生成可继续。可靠轮值可按覆盖时段安排，不机械限定工作日白天 |

Quick 的“无站点 owner”不等于平台无人维护，员工可覆盖站点也不是通用安全默认。Monzo 的平台与产品工作流分离提示：可以共用能力，接收和维护仍须落到具体用途。small-change 的内部阈值不照抄为普遍放行线。

**Agent 做实现、运行检查、交出当前产物与未决问题；人确认用途、必要审查和维护取舍。** Agent 可能把检查通过或任务结束当成交付，接收方要核实际使用结果。新原型允许试错；承诺持续可用才按相应范围接管，不要求每个实验独立配服务 owner。

**原型转公网服务时，另核实际开放范围与数据边界。** 已有登录配置或仓库测试不是部署接收证据；按[07的接收表](07-workflows.md#公网服务交付验实际开放范围不只验登录配置)区分受保护、获准公开、越界与未判定，责任方决定公开范围，不因自动化放量略过。

**接收一项产物，不等于接得住持续增加的变更。** 放量前让Agent交影响范围、验证、未覆盖风险及恢复路径；人按现有发布安排确认谁响应、并发失败能否处理，以及哪些持久数据不能靠回退恢复。这里不把合入仓库等同生产部署。

**单次发布健康，仍要核跨次用户退化。** Spotify报告小回归会累积、只影响特定设备或落在既有指标之外。接收时复用用户质量趋势和必要反馈；恶化就先缩小生产放量，再定位验证缺口，不为维持吞吐修改质量阈值。

**依据**： Shopify Quick、Monzo Agent Chip、Imprint small-change、Spotify 公开实践； 推广路线、公网服务接收与跨次质量边界（详见正文 07 的接收表）； 接收分工；核实 2026-10-22。

## 3. 准入与数据政策

**先维护准入清单和数据处理边界，再按实际用途分别放行；组织要求 ZDR 时，先核准入再传内部数据。**

| 问题 | 建议 |
|---|---|
| **允许用哪些 Agent 和插件** | 维护允许清单；闭源行为可能需逆向核实（隐写标记事件），开源也查遥测／自更新（DeepSeek Harness 桌面版默认遥测） |
| **哪些数据可以发给云端模型** | 区分公开／内部代码、客户数据与密钥；密钥留在获准认证边界。Read deny 不覆盖任意子进程间接读取，凭证代理不保证绝对保密，按 [10](10-security.md#3-防护原则) 核实际入口与隔离。 |
| **数据保留** | 按实际登录组织、服务入口、模型和功能放行；商业条款下默认不训练不等于零保留，购买 Enterprise 也不自动启用 ZDR。见下方已核边界 |
| **数据驻留** | 分别核存储、推理、端点／第三方地区；Anthropic `inference_geo`（`us`／`global`）与 workspace geo 分开。OpenAI 逐项核组织、API 项目、地区域名、端点、模型和速度档；GPT-6.2 选档见下方 |
| **隐私预期** | 2026-10，Anthropic 向警方报告了用户对话中的威胁内容，HN 上的提醒是“你不是在和秘密好友聊天”。敏感内容不要放进云端对话 |
| **本地模型** | 强合规先核模型、harness、搜索／MCP、遥测外发；再按量化、上下文与任务比本地／自托管质量和总成本，不预设能力差距（见 [02 第 5 节](02-models-and-cost.md#5-本地--开源权重模型)）。 |

**有欧盟驻留要求时，GPT-6.2 不要沿用旧版 Ultrafast 配置。** OpenAI 当前表在 `/v1/responses` 与 `/v1/chat/completions` 列 GPT-6.2 Astra／Sol 的 Standard／Fast 支持美国和欧盟驻留；Ultrafast 仅美国。升级既有欧盟流程时，先以合资格项目和相应的地区域名核 Standard／Fast，再查依赖工具；欧盟项目身份或请求成功都不能让美国专用档满足欧盟要求。按请求选处理地区也需项目启用该功能，不能只换域名。系统数据与第三方 MCP 不继承这项保证，不外推到整个 Agent 或聊天产品。

Anthropic 按其地区文档核 workspace 和实际推理设置；原 2026-10-15 核对记录为 workspace geo 仅 US、US-only 推理费率 1.1 倍，`inference_geo` 不能设置 EU。

**GPT-6.2 依据**：[OpenAI API 项目与地区支持表](https://developers.openai.com/api/docs/guides/data-residency#api-endpoint-tool-and-model-support) · [Ultrafast 地区限制](https://developers.openai.com/api/docs/guides/ultrafast-mode#availability)，2026-11-21 核读；未创建项目或执行计费请求。

**依据**： [Anthropic 官方地区边界](https://platform.claude.com/docs/en/manage-claude/data-residency)、[OpenAI 官方数据指南](https://developers.openai.com/api/docs/guides/your-data)、[10 的防护原则](10-security.md#3-防护原则)； 插件行为、遥测与 HN 隐私提醒； 准入、数据保留与驻留边界； 入口隔离与准入取舍；核实 2026-10-22。

### 需要零保留时，先选可覆盖的工作方式

**若组织要求 ZDR，先核准入再传内部数据，不为使用新模型直接放宽保留。** 2026-10-15（UTC+8）核对的 Anthropic 官方边界如下：

- **本地 Claude Code**：商业 API key 的 API ZDR 与 Enterprise Code ZDR 分属两种安排，均须实际组织已启用，个人／另一组织不能继承。后者可托管登录组织，但不覆盖 claude.ai Chat、Cowork、第三方 MCP，禁用云端会话／Remote Control。
- **API 自动化**：按端点／功能核资格；Files、Batch、服务端 code execution 等不在 ZDR 内却未必自动拒绝请求。零保留任务须避开，成功不代表合规。
- **Covered Models**：Fable 5／5.1 等默认至少保留30天，第三方云不自动豁免；合资格内部业务有临时 ZDR 过渡，须自身组织明确授权，非长期通用权限。无授权又不能接受保留就选现有 ZDR 下可用模型。

ZDR 仍有本地记录、管理数据、第三方处理及法律／安全例外；换组织、模型或功能时须按合同重核。

**依据**： [Code ZDR](https://code.claude.com/docs/en/zero-data-retention)、[Privacy Center](https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to)、[API 数据保留](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)、[2026-09-01 Covered Models 政策](https://support.claude.com/en/articles/15425695-covered-models)； [来源、反证与复核触发](research/2026-10-13-cloud-spend-boundaries.md#补充团队准入的数据保留边界)保留完整范围、本节采用边界；核实 2026-10-15（UTC+8）。

### 模型与输出许可

**引入模型或生成内容时，按实际用途分开核对代码、权重与输出许可。** 准入记录写明版本／计划、输入及依赖授权、地域、营收／主体、署名与终止条件；云服务按适用合同核查。代码可商用不自动放行权重，输出可商用不能反推模型可用于商业生产。游戏授权核查与阶段 F 图像复核有具体反例；2026-10-14 核实的 FLUX.2-klein-9B 许可 §2 仍分别约束模型用途与输出。输出独占性、侵权风险与接收平台政策须另按发行要求核查。

**依据**： [FLUX.2-klein-9B 许可 §2](https://huggingface.co/black-forest-labs/FLUX.2-klein-9B/blob/main/LICENSE.md)、[游戏授权核查](research/2026-10-14-game-wp1-licensing.md)、[阶段 F 图像复核](research/2026-10-14-game-wp2-2d-assets.md#9-阶段-f-b图像动态事实表)； 分层准入判断；核实 2026-10-14。

## 4. 配置治理

**先按组织、仓库、个人三层放配置：能共享的进版本控制并像代码评审，个人偏好留在本地；托管下发另核实际执行边界。**

| 层级 | 放什么 | 机制 |
|---|---|---|
| **组织级**（策略） | 禁止的命令、网络限制、允许的插件来源、沙箱设置 | Claude Code 的托管设置（managed settings / policy，Team 和 Enterprise 由组织下发）；Codex 的托管配置和 **Agent Security**（统一管控本地和云端执行时的工具、文件和网络访问） |
| **仓库级**（共享） | AGENTS.md、`.claude/settings.json`、Skill、Hook、插件启用列表 | 进版本控制，**像代码一样评审**；插件可以锁定到某个提交 |
| **个人级** | 个人偏好、快捷键、输出风格 | `~/.claude`、`settings.local.json`（不提交） |

**组织托管策略与仓库准入配置示例（把高消耗档位锁在组织层，把确定性门禁锁在 CI）：**

```json
{
  "lockedEffortLevel": "medium",
  "allowManagedHooksOnly": false,
  "permissions": {
    "deny": ["Read(./.env*)", "Bash(git push --force *)", "Bash(rm -rf /)"]
  }
}
```

- **托管字段进展（Claude Code `v2.1.340`）**：管理员可通过托管设置下发 `lockedEffortLevel` 锁定全组织推理档位，并在企业网关开启 `managed.require_loaded_settings` 拒绝未成功加载组织策略的客户端请求。
- **跨客户端共享前先核配置能力**：例如 [Copilot CLI 的仓库设置不接收 allow／ask／deny 权限数组](decisions/permissions-and-hooks.md#copilot-cli共享配置不能代替成员的批准)——共享命令说明交成员审阅，强制边界走管理员托管策略（如微软 MXC 强制本地沙箱与 CIDR 白名单），不靠复制个人批准记录凑数。

**已有生成器分发共享规则时，连着验首次写入、下一次更新和恢复。** 在独立副本保留各目录原文，按原配置生成一次、修改共享源再生成，然后用工具自己的恢复入口读回。根设置、子目录设置和显式命令覆盖分别核；按工具契约检查备份及其来源，文件存在不等于能恢复。没有相应恢复副本时，不把恢复命令退出成功当作原文已还原；已有 Git 等恢复方式另验。

**依据**：[Ruler 公开自动排查工单 #775](https://github.com/intellectronica/ruler/issues/775)、[现成补丁 #808](https://github.com/intellectronica/ruler/pull/808)及[共享指令更新与恢复实做](../experiments/ruler-nested-backups/README.md)；核实 2026-11-11。这里验证配置维护的局部机制，不新增生成器默认推荐，也不替代真实团队接收与后续维护。

**生成成功后，再核宿主实际读到了哪些规则。** 给共享规则末段留一个可辨标记，在合成副本从真实工作目录检查加载结果，不只看生成文件或成功退出码。Codex 的项目指导受 `project_doc_max_bytes` 合并预算约束（官方默认 32 KiB），不是每份文件各有一份额度；把同一长文拆进同一加载链的多个文件不能扩容。先精简常驻规则、把长参考留作按需读取，再按当前客户端和实际作用域核预算。支持 `codex debug prompt-input` 的版本可用离线入口检查标记；先看 `--help`，隔离测试配置，原始输入可能含私人指导，不直接公开。入口失败不能算读取成功。

Ruler `b905f192`／0.3.46 的读者回执在 Windows Codex 0.166.0 中报告：生成 51241 字节，加载 32768 字节，末两段未进入输入；候选警告不改变生成件，也不修复读取上限。接收端独立复跑生成端及 7 项定向测试通过，并核输入与摘要一致性。依据：[原始产物与接收边界](collaboration/local-jobs/artifacts/A-TEAM-RULER-BUDGET-READER-20261114/result.md)、[官方合并预算说明](https://learn.chatgpt.com/docs/agent-configuration/agents-md)（2026-11-18 核）。

**🧪 让下一次真实任务从惯用入口用上共享规则。** 如果同类纠正反复出现，先核当前代码与适用范围，再把常驻约定放进实际加载的 AGENTS.md／CLAUDE.md，步骤放 Skill，可机械判定的错误交检查；长参考文档迁出后，入口保留何时读取它的指针。下一项相关任务从团队原有入口开始，核是否读到并改变行为、结果是否真的更新；仍反复出错时，查缺的是正确指导、检查还是工具能力。

TeamRetro 五人团队自报的反例很具体：仓库基线 lint 未清干净时，全仓 `lint:fix` 淹没了任务差异；`gh pr edit` 返回 0 却未更新 PR，让按失败退出码触发的备用路径失效。Meta Forum 的页面定位反复出错，则改为让 Agent 行动前查询实时 UI 层级。前者提醒核实际结果，后者说明缺少状态查询能力时，补规则不如补工具。

**上述候选依据**：[TeamRetro（2026-09-23）](https://www.teamretro.com/blog/claude-md-for-teams/)、[Meta Forum（2026-10-15）](https://engineering.fb.com/2026/10/15/ml-applications/how-meta-built-forum-ai-native-engineering/)；核实 2026-10-27。

**托管下发不等于安全边界（2026-10-15，UTC+8 核对）**：Claude 的 server-managed settings 按实际认证的 Team／Enterprise 组织分发，Console API key CI 不继承 claude.ai 策略；强制约束须核入口并落实到受管端点、沙箱和网络（见 [10](10-security.md)）。服务端分发仍属客户端控制，未受管设备可绕过；第三方入口须另核策略交付方式。

**策略配好了却没生效，先分交付、来源与执行三层。** 先核客户端版本、实际入口和认证所属组织，尤其 CI 的 Console key 不继承 claude.ai 组织策略；只确认凭据类型，不展示值。不要先改个人配置或换认证来绕过限制。

1. **查交付结果。** Claude Code v2.1.248+ 用 `claude doctor` 看 `Managed settings (remote)`：已加载就查来源；组织未配置不代表端点也无策略；抓取失败看原因及缓存是否仍适用；跳过抓取按所报入口原因交管理员处理。仍在抓取就暂不下结论。缓存生效不证明最新策略已送达，首次离线能否启动也不能反推交付成功；组织要求与 fail-closed 配置可能阻止启动。
2. **查实际来源。** 会话中用 `/status` 的 `Setting sources` 看选中来源，`Skipped sources`（v2.1.242+）分清没收到和收到但未选中。没有托管来源时核部署路径与是否含策略键，不以文件存在作证。管理员文件存在但不可读，且没有任何管理员来源提供策略时：OS 拒读会记录失败并无该来源策略启动；其他读取失败（如 I/O 错误）则每次启动退出。不要据此自行改文件权限，交管理员修复。
3. **查 Hook 是否注册并执行。** 脚本自测通过后仍用 `/hooks` 核事件和来源，再核 matcher 与组织限制；`allowManagedHooksOnly` 会阻止个人／项目等 Hook，托管强制启用的插件 Hook 有例外。管理员修正后，在获准的合成测试中触发目标事件并核实际效果，不用破坏性动作探测。

只分享必要的脱敏诊断，原始日志留本地。此路线用于定位交付问题，不证明客户端策略能替代受管设备、沙箱或网络边界。

**依据**：[交付诊断](https://code.claude.com/docs/en/server-managed-settings#verify-settings-delivery)、[缓存与启动条件](https://code.claude.com/docs/en/server-managed-settings#fetch-and-caching-behavior)、[实际来源](https://code.claude.com/docs/en/managed-settings#read-the-source-in-status)与[读取失败](https://code.claude.com/docs/en/managed-settings#find-entries-claude-code-dropped)、[Hook 菜单](https://code.claude.com/docs/en/hooks#the-hooks-menu)与[组织限制](https://code.claude.com/docs/en/hooks#hook-locations)（2026-11-04 复核）。

**配置迁移保住作用范围。** 先用现成分层、优先级与选择性同步：共享格式／检查契约，允许个人编辑体验不同；跨设备偏好与本机衍生值分开，不广播个人覆盖或机器默认。Ruff、Firefox 与 Prettier 的取舍支持按语义选择；局部历史反馈不证明所有配置都应同步或隔离。

**维护节奏**：模型或宿主升级后，只试撤无必要的可选步骤，比较行为、质量与总投入并保留恢复路径；保留稳定契约与必要回归。官方提示审计和 Claude Code `/skill-doctor` 只提供候选／调用／成本线索，少用不等于无效。方法与命令范围见 [09 §3–4](09-review-and-quality.md#3-给自己的-ai-配置做评估)及 [05](05-skills-and-plugins.md)。

**依据**： [server-managed settings](https://code.claude.com/docs/en/server-managed-settings)、Claude Code／Codex 托管配置契约； [Ruff、Firefox 与 Prettier 的取舍](research/2026-10-12-development-conditions.md#配置迁移保留作用阶段与设备边界)的实践反馈； 配置迁移与维护边界、托管下发边界； 三层治理与配置迁移判断；核实 2026-10-15（UTC+8，托管边界）。

### 仓库级 AI 配置准入 CI 门禁（防规则超预算截断与明文凭据入库）

**团队把 `.claude/`、`.codex/`、`AGENTS.md` 与 `.mcp.json` 纳入版本控制后，应在 PR CI 中加一道亚秒级静态准入检查，防止成员在合并共享规则时悄悄冲破 Codex `32 KiB` 指令预算、触发 Claude `64 KB` 头部拒载，或把硬编码 Token 提交进 `.mcp.json`。**

```mermaid
flowchart LR
    A["组织托管层 (Managed Policy)"] -->|"锁定上限: lockedEffortLevel / 禁危命令 / 沙箱"| B["仓库共享层 (Git 版本控制)"]
    B -->|"PR CI 静态门禁: 字节预算 + 零明文凭据 + Hook 可执行"| C["开发者个人层 (local.json)"]
    C -->|"仅改显示偏好/快捷键, 不可突破上层 deny"| D["受控运行与同 SHA 验收回执"]
```

可直接放入团队 CI 的配置治理门禁脚本（`scripts/check_team_ai_governance.py`）：

```python
#!/usr/bin/env python3
"""团队 PR CI 门禁：校验共享 AI 配置文件的字节预算、JSON 语法与明文凭据泄漏。"""
import json
from pathlib import Path
import re
import sys

MAX_AGENTS_CHAIN_BYTES = 32 * 1024
ENV_PLACEHOLDER_RE = re.compile(r"^\$\{[A-Z0-9_]+\}$")
SENSITIVE_ENV_KEY_RE = re.compile(r"(TOKEN|KEY|SECRET|PASSWORD|PAT)", re.I)


def check_mcp_env_safety(mcp_file: Path) -> list[str]:
    errs = []
    data = json.loads(mcp_file.read_text(encoding="utf-8"))
    for srv_name, srv in (data.get("mcpServers") or {}).items():
        for k, v in (srv.get("env") or {}).items():
            if SENSITIVE_ENV_KEY_RE.search(k) and isinstance(v, str) and v and not ENV_PLACEHOLDER_RE.match(v):
                errs.append(f"{mcp_file.name} -> {srv_name}.env.{k} must use ${{ENV_VAR}} placeholder, not literal value")
    return errs


def main() -> int:
    root = Path(".").resolve()
    errors = []
    agents_chain = sum((root / f).stat().st_size for f in ("AGENTS.md", "CLAUDE.md") if (root / f).is_file())
    if agents_chain > MAX_AGENTS_CHAIN_BYTES:
        errors.append(f"AGENTS.md + CLAUDE.md = {agents_chain} B exceeds 32 KiB cross-tool safe budget")

    for mcp_name in (".mcp.json", ".claude/settings.json"):
        p = root / mcp_name
        if p.is_file():
            errors.extend(check_mcp_env_safety(p))

    if errors:
        print(json.dumps({"governance_errors": errors}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    print(json.dumps({"status": "ok", "agents_chain_bytes": agents_chain}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## 5. 成本治理

**先选对计费方式并按项目和人归属，再设预算与停用边界；按完成一个任务的总投入比较，不按单次请求价格或产出量判断。**

| 做法 | 说明 |
|---|---|
| **选对计费方式** | 交互开发比较订阅额度与实际投入；CI 和自动化优先比较可归属的 API 计费。订阅赠额按下方运行入口与超额规则核算 |
| **按项目和人归属** | 项目分 API Key／工作区；Code 用 OpenTelemetry，Anthropic Admin API 管成员／工作区／Key／限速，用量成本报告须直接调 HTTP |
| **预算与停用边界** | 云服务配置适用的 spend limit / spend cap，并确认超限后的停用行为；托管 Agent 按会话设美元上限；Ralph 循环设最大迭代次数 |
| **按任务算成本** | 衡量“完成一个任务花多少”，而不是单次请求的价格 |
| **先定位负担** | 查缓存、无用指令／工具；明确且可验任务再比轻量模型分流，worker 计入全任务质量、等待与总成本（见 [02](02-models-and-cost.md#3-订阅额度与成本控制)、[17 第 2.9 节](17-troubleshooting.md#29-成本暴涨)） |

**订阅赠额按运行入口核算**：Max／Ultra 每月 100／200 美元；Team 标准／高级席位各 20／100 美元，团队共享最多 500 美元。须合资格订阅满七天、领取并关联单个 Console 组织；该组织 API key 自行运行的 `claude -p`／Agent SDK 可覆盖，订阅登录仍消耗套餐额度。交互 Code、GitHub Action、IDE／桌面 Code 及第三方云不覆盖。**赠额不结转，也不是账单上限；耗尽后仍可能消耗已购余额、自动充值或按发票计费。** 套餐更名与交互额度见 [02](02-models-and-cost.md#3-订阅额度与成本控制)。

**云预算要区分产品与范围**（2026-10-13 核对）：AWS 新体验 Paid Plan 项目的 spend limit 提供月度税前费用上限；GCP 原生 spend cap 在单个项目的合资格服务上阻止新增用量。采用前确认覆盖范围、停用后果和恢复安排，详见官方来源核对。

注意：GCP 的计费延迟超额、执行中请求和持续固定费用仍可能产生账单，不能视作全账户硬封顶。

**依据**： [官方资格说明](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)、AWS 与 Google Cloud 预算契约； [记录](research/2026-10-13-cloud-spend-boundaries.md#补充地区策略交付与订阅赠额)、[官方来源核对](research/2026-10-13-cloud-spend-boundaries.md)、计费与停用边界；核实 2026-10-31（UTC，订阅赠额）。

## 6. 怎么衡量效果

**先看交付周期、失败率、评审与返工，不把代码行数、token 用量或自评提速当效果。**

| 衡量结果 | 不要只看 | 原因 |
|---|---|---|
| 交付周期（从开始到上线） | 代码行数、PR 数 | AI 让产出变便宜，数量指标会虚高 |
| 变更失败率、事故率、缺陷逃逸率 | token 用量 | Faros 的观察性结果提示同时看可靠性与评审负担；定义和倍数见 09，不作本团队预测。 |
| 评审时间、返工率、PR 体积 | 开发者自评的提速 | METR：主观感受和实测方向都可能相反 |
| 重复代码、重构比例 | 测试覆盖率 | GitClear 公开材料只作抽检线索；移动占比不等于全部重构量，不设固定配额，见 09 |

**做法**：
- 在固定的任务集上做小规模对比（同一批任务，用和不用，或新旧配置）；
- 看趋势，不看单点；把指标和团队一起解读，不用来考核个人。
- 放量时同时看评审等待、恢复负担和跨次用户质量；分别调查AI代码直接导致的问题与变更量超过接收容量，不能用产出增长代替后半程接收。

🧪 **交接试点让下一位维护者完成真实小变更，分记熟悉环境、理解、修改与返工投入。** 按行为验证与耗时决定是否补解释或缩小范围。耗时比较注明有效计时人数、来源与排除规则，不用成功提交者耗时代表完成率，见固定数据复算。Echoes of AI 未检出明确时间差异；小任务的不确定估计不证明长期维护等价或试点有效。

**依据**： METR 2025 年 2–6 月实验（详见 [09](09-review-and-quality.md#1-质量数据ai-代码的真实代价)）； Faros； GitClear 公开材料（详见 [09](09-review-and-quality.md#1-质量数据ai-代码的真实代价)）； [Echoes of AI](research/2026-10-13-immich-handover.md#补充证据接管后实际修改的受控实验)、[固定数据复算](research/2026-10-13-immich-handover.md#公开数据复算计时分母与来源)； 试用建议；核实 2026-10-22。

## 7. 评审与协作规范

**按接收者当前任务查用，不要求逐项完成。** 下面按交接环节分组：首次启动、权威版本、必要取舍、下一修改、桌面与前端更新、失败恢复；PR 准入与协作约定在最后。

**接管 Agent 生成的服务**：除正常功能外，让下一位维护者能区分目标故障并找到原始证据；已有遥测优先，不以用户提示代根因。采用／撤回与最小交付统一见 [15 §2](15-task-playbooks.md#接管生成服务先交能区分原因的证据)。

**依据**： 资料建议，非运行验收（见正文 15 §2）；核实 2026-10-22。

### 首次启动：从实际宿主和目标环境验收

**安装、启动或构建通过后，按接收方实际用法验收：**

| 交接问题 | 采用／验收动作 | 主要依据与关键局限 |
|---|---|---|
| **终端成功，桌面集成也通过了吗？** | 从实际宿主入口验收，注明包装和权限上下文；分清 OS 拒绝与应用安全检查，不一律重置权限 | CBM 宿主对照：终端与 MSIX 宿主结果不同；跨版本恢复自报不能归因于单补丁或证明安全性／全部业务。 |
| **构建通过，接收环境能加载吗？** | 含原生依赖时写清系统／架构／运行库，复用发布检查，在目标环境验最终产物加载和关键功能；读嵌套原因区分缺包与无法加载，再修解析或构建配置，不默认删锁文件重装 | Rollup 维护链：仅特定 Linux 原生包案例，静态符号检查不替代目标环境运行。 |

**依据**： [CBM 宿主对照](research/2026-10-13-immich-handover.md#接收入口增量同机终端成功仍未验收桌面宿主)； [Rollup 维护链](research/2026-10-13-immich-handover.md#补充证据构建成功与接收环境的原生依赖)； 宿主与原生依赖接收边界；核实 2026-10-22。

### 识别权威版本：以实际采用的补丁和交付产物为准

**以实际采用的补丁和交付产物为准，在已有 PR 中写清最终方案、理由及未验证场景。** 更新被后续补丁推翻的解释。Immich 两轮修改能核对意见与代码，但未量化接收成本收益。

| 交接问题 | 采用／验收动作 | 主要依据与关键局限 |
|---|---|---|
| **上游停止发行，接管构建就够了吗？** | 分清缺二进制发行还是源码维护；前者评估窄构建接管，后者先明确修复来源，再决定保留、换源或缩小支持。镜像日期、标签和构建成功不代替修复来源与宿主验收 | MinIO接管链：只核停发／停维护声明、固定实现及宿主差异自报，不推荐该镜像或证明持续维护。 |
| **上游已修，下游能直接交付吗？** | 按接收方包装、工具链配置和下游补丁组合重建；旧补丁失配先核上下文及剩余职责。报告真实命令与固定版本，分开构建、启动和核心业务验收 | Handy Nix/Darwin 接收链：仅局部运行自报，普通构建不能记成指定验收工具已运行。 |

**依据**： [Immich 两轮修改](research/2026-10-13-immich-handover.md)、[MinIO接管链](research/2026-10-13-immich-handover.md#补充证据接管构建不等于接管源码维护)的固定实现、[Handy Nix/Darwin 接收链](research/2026-10-13-handy-retest-adoption.md#接收方重建上游修复还要穿过下游包装)的固定补丁； 宿主差异与局部运行回执； 补丁、版本与接收成本边界；核实 2026-10-22。

### 理解必要取舍：能解释最终行为，也核对修复依据

**作者对代码负责**：应能解释行为变化、设计取舍、风险与验证依据；权限、持久数据、接口及后续维护边界须定向走读，关键依据不清时不合并，不统一要求逐行讲解，见 [14](14-synthesis.md#74-人的注意力花在哪里)。

**接管持久化临时绕过的补丁前，核原故障阶段、实际参数与补丁范围。** 参数未启用或补丁仅影响故障后的阶段，测试通过也不能证明原问题已修；独立需求另验。Anaconda 的接收与撤回仅一次维护链，AI 归属仍为维护者怀疑，不证明安全事故或长期维护收益。

**依据**： 作者负责与定向走读判断（见正文 14）； [Anaconda 的接收与撤回](research/2026-10-13-immich-handover.md#补充证据解释完整仍须核对原故障阶段)的固定源码与补丁； 维护链回执； 故障阶段与解释边界；核实 2026-10-22。

### 完成下一修改：决定保留、替换或删除哪些实现

**先核职责与用户收益，再决定保留、替换或删除旧实现。**

| 交接问题 | 采用／验收动作 | 主要依据与关键局限 |
|---|---|---|
| **职责已交给依赖，旧实现能删吗？** | 核最低支持版本、保存后恢复及删掉的公开接口；本地退出条件误判时，先修判定、保留受影响环境的补偿；删除旧层仍保留异常诊断和预算决策 | Pydantic AI 下游接管：仅历史确定性框架测试；真实重启、外部旧导入迁移未验，跨仓说明未全同步。 |
| **已有用户收益，可以替换旧功能吗？** | 🧪 按使用场景限定试用；旧平台与设置迁移未覆盖时，先做局部补充，不用新交互替换全部旧路径。新增权限与原生依赖也计入采用条件 | Handy 暂停／降音量比较：暂停已有非作者使用；两份降音量 PR 均未合并，固定实现不等于运行验收或授予权限的建议。 |

交接是否足以支持真实小变更，可按[§6 的接管试点](#6-怎么衡量效果)观察熟悉环境、理解、修改与返工投入。

**依据**： [本地退出条件误判](research/2026-10-12-development-conditions.md#上游接管后的退出条件aiohttp-误判修复版本)、[Pydantic AI 下游接管](research/2026-10-12-development-conditions.md#接收者接下来做了什么删除补偿层而非恢复旧测试期待)、[Handy 暂停／降音量比较](research/2026-10-13-handy-retest-adoption.md#体验升级局部补充还是替换旧功能)； 反馈； 删除补偿层与替换边界；核实 2026-10-22。

### Agent 交付桌面更新：先保住旧工作

**旧入口或恢复未证时，默认同安装身份（当前用户、原目录）的人工安装包，自动更新延到下一跳验证通过后再议。** 给 Agent 旧安装、锁文件和未完成工作，先修保存／停机结果，再考虑受支持的稳定更新器。

- **编辑器**：Agent逐文档核保存结果与revision；取消、写失败或再编辑即撤销全窗退出。人定不可丢全文与草稿承诺。
- **托盘后台**：Agent冻结队列入口、保运行／暂停／取消意图，等待保存和进程退出；恢复未知就延期。人定可中断粒度与权限。

**⛔ Promise完成、会话存在、安装器启动都不是交付完成。** 恢复不符或下一跳不可达即撤回自动更新；部分安装失败须保数据、核实际版本并走可信修复，不保证旧版可继续。

见两份任务包。旧样本仅作兼容研究，非2026推荐；原生更新与AI净收益未测。

**依据**： [两份任务包](research/2026-10-13-immich-handover.md#agent桌面原型的连续交付项目提议2026-10-20)的固定实现； 兼容样本与未测边界；核实 2026-10-22。

### Agent 更新前端：先给旧用户的验收输入

**首次交付没有旧用户时，本项沿用新用户路径。已有用户的更新，给 Agent 发布前已开始的任务及实际部署入口，要求验旧页继续操作，而不只打开新版页面。**

- **状态允许丢弃**：可沿用框架恢复／安全刷新；仅缺旧静态资源时优先保留不可变资源，不默认自建 Service Worker。
- **草稿或进行中任务不可丢**：让 Agent 盘点请求与状态、核原生锁版覆盖，准备保存／恢复与安全换版回归；人定不可丢内容和安全更新优先级。保护期限或请求覆盖不足时缩小承诺。

两条维护链解释新页检查的缺口，非 Agent 失败率证据。按[23](23-browser-verification.md#5-浏览器状态也是测试输入)分核原始版本、实际路由和用户写入；检测后刷新不等于保住旧工作。

**依据**： [两条维护链](research/2026-10-12-development-feedback.md#agent更新前端旧会话是验收输入)的固定实现与旧会话入口； 维护链反馈； 前端状态接收边界（详见正文 23）；核实 2026-10-22。

### 失败恢复：按入口、实例权限和数据产物查用

**迁移／恢复先定目标，再验数据和运行状态：**

| 交接问题 | 采用／验收动作 | 主要依据与关键局限 |
|---|---|---|
| **绕过问题后成功，算修好了吗？** | 回到原接收者的原触发条件复测；错误说明写清被拒对象和规则，安全边界改变由维护者决定 | CBM 原用户复测：仅单一 WSL2 用户恢复原条件后的自报，不代表全部客户端或安全性已验证。 |
| **恢复入口失败，要重做全量吗？** | 分清入口／参数与归档／版本问题；受支持窄通道覆盖所需组件就先补操作、验结果。长期图形用户须修入口，不覆盖必要能力才缩承诺／换方案 | Home Assistant 两条恢复路径：回执仅无业务数据的 AirCast 插件，不证明完整实例恢复。 |
| **接替旧实例，还是保留旧实例试用？** | 分别决定凭据、身份与业务／进度数据保留；接替按产品机制退旧实例，并存的新身份不代表数据隔离。身份／凭据／配对按授权，不一律重建 | 两种恢复目标的回执：历史自报与固定实现不证明跨实例互斥或 AI 净收益。 |
| **恢复到新实例后，能直接交给 Agent 吗？** | 先复用原生恢复，再核并隔离对源库和恢复归档的写权限，才开放任意执行能力；隔离做不到时保持受限操作路径 | Railway 恢复凭据修订：新实例、恢复程序只读均不等于凭据只读；仅官方契约与固定修订，未做真实恢复实测。 |
| **空库能重建，已有库也能升级吗？** | 分验两条路径；压缩迁移保留必要初始数据、实例配置及防重复初始化的执行身份，写清不迁移数据与失败恢复状态。复用测试验业务读写／登录，不只看退出码 | PocketBase 接收者升级：该版本结构快照不含业务记录、排除特定实例配置，生成的回退函数可能为空操作。历史固定源码和单一回执不能推广为统一数据库恢复步骤。 |
| **恢复后能登录，旧数据就回来了吗？** | 验已知旧记录及文件，不只验新建／登录；空数据先核目标、备份和原状态再决定重导／清空。分清容器名、逻辑库名与卷，按备份版本选命令 | Immich 恢复重试：仅单一回执；原库是否曾删除仍未知，不能断言恢复本可省略。 |
| **重建命令跑过，旧对象为什么仍不能修改？** | 按数据库清单重建须在清单／目标配置恢复后执行；优先原生维护入口，再验旧对象写入，不默认新写批修或重导全库 | Gitea 恢复顺序与原生入口：两次历史自报，非同一完整验收；未测总投入或 AI 收益。 |
| **新对象成功，原失败对象也恢复了吗？** | 保原失败对象，在接收环境重试并开／下载文件；已同步、duplicate 或成功不证明实体可用，确认副本前不据标记删原件 | Immich旧失败照片回执：后续错误补偿不清理历史残留；仅同一操作者报告，非跨人接管或 AI 收益证据。 |

**修复版仍失败，先确认有没有进入新逻辑。** 若持久失败状态挡住重试，交付应补上保住原数据、按产品支持路径重新进入恢复流程的办法，而非默认清标记或全量重置。Nextcloud AIO 原用户重试回执未报告完整旧数据验收。

**交付双向同步脚本，先选保留历史的恢复，还是重建双方文件基线。** 已有可信同步历史时，优先用受支持的恢复路径；首次初始化或历史不可用时，另定重建保留规则并预览差异。rclone 维护链显示，自动重建可能复活已删除文件、覆盖另一侧更新版本。正常运行后持续冲突则先核状态记录缺陷，别用固定偏向某侧掩盖错误。同步历史不是备份；这些具体机制不外推其他工具，后续完整可靠性仍未验证。

**导出器修复不等于旧备份已修复。** 确认导出覆盖关联文件后，保留现有备份，从完好来源生成独立新产物并核记录与文件对应；升级接收端或重压旧目录不能补回覆盖内容。允许重建派生件时可保留原件重建，但不等于恢复原字节。Paperless 维护链的修复于2026-10-17核实已进入 v3.3.2，可用该稳定版重新导出；仍无原用户修订后恢复回执。

**依据**（2026-10-22，Paperless 2026-10-17；具体恢复边界见 [Immich 交接证据](research/2026-10-13-immich-handover.md)）：CBM / Home Assistant / Railway / PocketBase / Gitea / Nextcloud AIO / rclone / [Paperless v3.3.2](https://github.com/paperless-ngx/paperless-ngx/releases/tag/v3.3.2)。

### PR 准入与协作约定

**🧪 功能检查已过、却反复遗漏贡献要求时，先补信息缺口，不默认加审稿Agent。** 让现有Agent读取目标版本的贡献文档和模板，提取本次会触发的少量条件与来源；人确认哪些真是义务，仍复用已有lint／formatter和功能检查。SWE-CC比较本地集中政策与原文入口后，合规指标改善，但没有稳定的解决率收益；短条件是收窄投入的建议，不是该实验直接测过的赢家。

原生已能稳定获取并满足要求，就撤去额外提示层；要求过时或与目标分支冲突先纠正。近似checker分数不能代替维护者接受，也不能让Agent代人声明已审阅。撤回补充层不等于删掉项目强制要求。

1. **PR 应可独立理解与验证**：按行为和依赖切片；100–200 行是实践者参考，不能让机械行数迫使关联改动拆散或新增审批（见 [07 第 3.4 节](07-workflows.md#34-大功能的前置设计与垂直切片-)）；
2. **PR 要附证据**：跑过的命令和结果、截图、手工测试记录。别把没审过的 AI 代码丢给同事；
3. **先确认贡献准入，再说明 AI 参与程度**：团队内部约定披露；对外按接收渠道核对。Godot 禁止实质 AI 代码、代理代投和 AI 生成人际沟通，有限补全附条件允许；披露不代替准入，见政策与关闭案例；
4. **按验收与整合能力安排并行**：独立只读调查可交回来源核对，可执行任务提供相应检查；涉及人工决定的部分仍需留出真实审阅能力，不用一个人数上限覆盖所有任务（见 [14 规律三](14-synthesis.md#3-规律三按实际接收能力安排产出)）。

**依据**： [质量改进与准入记录](research/2026-10-12-baml-and-review.md#p45功能能跑以后先改善哪种质量)的本地集中政策与原文入口比较、采用边界； Willison 的 PR 证据要求； Godot 贡献政策（详见 [政策与关闭案例](research/2026-10-13-godot-contribution-policy.md)）； 短条件与撤回判断；核实 2026-10-22。

## 8. 人的成长

**先保住人解释、定位和修改的能力，再按目标安排学习与 AI 参与程度。**

| 风险 | 表现 | 应对 |
|---|---|---|
| **技能退化** | 有人发现“连一个很小的项目都突然想不清架构”；团队里出现“离开 AI 就定位不了问题，说不清组件的输入输出” | 关键模块须能解释设计、定位问题并完成后续修改；学习练习按目标选择，不从乐趣或担忧推导必须手写，见[11的既有取舍](11-community-pulse.md#6-社区体验能改变哪些选择) |
| **新人成长 / 陌生模块学习** | 完成当前任务后，还需确认能否运用新概念 | 🧪 以学习为目标时，可在按需提问、解释后，选一个相关小变更由学习者自己修改并测试，先不让 AI 直接给出完整补丁；卡住再求助，观察正确性、所需提示和投入。不把此练习设为日常交付必经步骤。 |
| **职业倦怠** | “Agent 不在干活就觉得浪费时间”的焦虑 | 不以 token 或并行数衡量人；按自己的交付、返工和主动投入比较，不设未经测量的提速倍数目标 |
| **乐趣和认同** | 社区两极分化：有人觉得讨厌的部分消失了，有人觉得编程不再好玩 | 允许个人选择 AI 的参与程度；把 AI 当结对伙伴而不是代写 |

**依据**： HN、V2EX 的技能退化与倦怠讨论、正文 11 的既有取舍； 学习试用建议； [现有学习实验](research/2026-10-13-immich-handover.md#补充证据陌生模块学习与下一次修改)未证明练习提升后续维护能力；核实 2026-10-22。

## 9. 检查清单

**选你现在要作的决定，只核对应的门槛。** “环境就绪”不等于团队接收或生产放量；做法与撤回信号见[推广路线](#2-推广路线)。

| 下一步 | 先拿什么作证 |
|---|---|
| 开放试用 | 工具、数据和环境已获准；从一项真实任务开始。 |
| 团队接收 | 有明确维护者；有人用过产物，并能完成下一次真实修改。没人接手就保留试用。 |
| 减少人审 | 只对可验证的任务缩小人工检查，保留强制审批与敏感路径；能观察等待、返工和事故，也能恢复人审。 |
| 生产放量 | 有当班响应和恢复能力，明确哪些持久数据无法靠代码回退恢复；容量不足就减批或延后，不暂停获准的隔离试用。 |

**共用就绪条件只核一次。** 让新接手者从[仓库规则](decisions/instruction-files.md)找到并实际运行构建、测试和 lint；按[权限与 Hooks](decisions/permissions-and-hooks.md)核生成目录、密钥与迁移等敏感路径，按[评审](09-review-and-quality.md#现在就审一份改动)和[按目标验证](decisions/verification.md)核结果。推广时按需用[垂直切片](15-task-playbooks.md#3-新功能)，对[不该委托的决定](14-synthesis.md#71-这个任务该给-agent-多大自主权)继续由人负责。组织托管、预算与结果基线分别沿 §4–6。

## 来源

以下为正文未直接链接的检索入口与背景帖。

- Claude Code [CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)（托管设置、OpenTelemetry）；Claude API 官方 Skill（`shared/admin-api.md`、数据保留与 `inference_geo`）；[Claude Haiku 5.5 公告](https://www.anthropic.com/claude-haiku-5-5)（订阅附带 API 额度）
- OpenAI：[DevDay 2026](https://learn.chatgpt.com/docs/whats-new/devday-2026)（Agent Security、托管配置、Team Tasks）
- [Will Larson：Trying the Software Factory pattern](https://lethain.com/software-factory-experiment/)
- METR、Faros、GitClear 报告（见 [09](09-review-and-quality.md)、[11](11-community-pulse.md)）
- HN：[Meta 和微软压缩 Claude 用量](https://news.ycombinator.com/item?id=49997161)、[Anthropic 报告用户日记](https://news.ycombinator.com/item?id=49961057)、[How to keep enjoying programming](https://news.ycombinator.com/item?id=49854875)、[Fata：对抗 AI 编程导致的技能退化](https://news.ycombinator.com/item?id=48489163)
