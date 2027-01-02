# OpenAI Codex（CLI / App / Cloud）

> **一句话：用能访问工程的原生入口给完整目标，先跑出一个有验收的交付，再按缺口加模型 effort、上下文与评审。**
> 评级：✅ **采用**（日常开发或交叉评审）；内容成熟度 L3

**已有可靠配置就保留。没有稳定配置的新任务，默认以 `codex --model gpt-6.2-sol` 配合 Standard 速度档完成首个有验收交付，再按缺口调整：**
- **版本与速度**：先用 `codex --version` 查安装版本，再在当前会话用 `/model` 核可选型号。只换型号不重置已保存速度，参见[核对步骤](../decisions/model-roles.md#确认速度后再开始任务)。[稳定版 0.180.0 的更新](https://github.com/openai/codex/releases/tag/rust-v0.180.0)是工具能力变化，不证明账号获得新型号。
- **非交互运行**：先核仓库来源与已授信目录，再检查项目规则是否实际加载；不要把信任未知仓库作为 CI 的通用启动参数。见[指令加载](../decisions/instruction-files.md)。

**何时换档**：缺上下文或工具先补输入；需要更深入检查时提高 effort。跨步骤难题或有依据的质量目标可直接把 6.3 Astra 列作候选，不必先等 Sol 失败；按[首轮检查](../decisions/model-roles.md#第一步只改这一次任务)确认实际使用的入口能运行，若额外用量、等待与返工超过收益，就退回。任务依赖本机资源时，先修执行入口，不用换模型掩盖资源不可达。

**⛔ 不默认选 Ultra、加整套流程包，或为了并行先升最高档。** 只有任务能够独立拆分、有整合者，或原生能力不足以达到明确质量目标时，再加对应的最小能力；新增等待和核查负担没有换来有效结果就撤回。配置能力与例外见下文。

**依据**： 当前模型定位及采用判断（2026-10-20）； 验收与撤回条件、采用边界；核实 2026-10-20。

| 现在要决定什么 | 直接看 |
|---|---|
| 在哪里运行、能访问什么 | [入口](#1-形态与入口) → [权限](#审批沙箱与-auto-review) |
| 用哪个模型、一直规划不实施怎么办 | [模型](#2-模型按任务与实际用量选择) → [模式与慢任务](#慢保守和反复停下来先辨认是哪一种问题) |
| 给哪些上下文、何时加能力 | [任务输入](#6-使用建议从实际问题选择方法) → [项目规则](#项目规则先保证会加载再考虑写得多全面) |
| 继续旧任务、试另一方案或长期运行 | [会话与长任务](#长时运行与-dots按能力缺口增加任务) |

## 当前最高水平：先给完整目标，再按缺口加能力

**近期领先做法是按缺口配置能力，不是照搬某团队的一整套流程。** OpenAI 10-14 维护复盘比较当前模型／effort，并把调查、反馈和扩大范围接成完整目标；独立团队 Cursor 9-23 工程复盘则撤去强推探索委派的提示，保留按需工具与子 Agent。两者支持按缺口配置，不支持把某团队成本结果照搬到 Codex。

| 整页主要选择 | 领先替代／比较对象 | 本仓决定与撤回条件 |
|---|---|---|
| 执行入口与运行环境 | 本地 CLI／App；可复用云环境；持续派发 | ✅ 先选能访问依赖并验证产物的原生入口。缺本机资源就回本地；需要离线持续工作再配云环境，不靠换模型解决不可达。见 §1、§3.5 |
| 模型、effort 与并行投入 | Sol medium／Ultra 与 Astra Ultra 的维护任务比较 | ✅ 保留可靠配置；没有稳定配置的新任务按顶部的 6.2 Sol 入口起步。广域审计若漏跨层依赖，先补该类验收，再试更高投入；成本升而合格发现不增就退回。见 §2、[02](../02-models-and-cost.md) |
| 自主执行与权限 | 原生沙箱＋审批；外部派发器的高信任执行 | ✅ 完整目标不等于全盘授权。保留受控工作区与动作审批；只有放开秘密或全部权限才能继续时，换隔离环境。见审批节、[10](../10-security.md#当前最高水平把能力授权与事后核查分开) |
| 上下文、Skills 与子 Agent | Astra 按需读文档；Cursor 动态工具／撤去固定探索委派；整套流程包 | ✅ 项目独有约束保留，扩展对准知识或能力缺口；不规定每次探索都派子 Agent。缺关键知识就补回，重复工作或整合成本超过贡献就收窄。见 §3、§6 |
| 导入、Hook、LSP 与记忆 | 原生按项迁移／续接；持续同步、插件或外置记忆 | ✅ 先核实际加载及反馈路径；重复任务才固化。导入不当双向同步，记忆不当当前决定，插件不能实际反馈就回原检查。见导入、LSP、记忆各节 |
| 本地评审、跨模型与安全扫描 | 原生定向评审；云端多 Agent／交叉模型；专门安全服务 | ✅ 按风险保留人审和确定性检查，先用原生；有明确漏审风险、质量目标或已知漏项时按需扩层。误报、误修或处理成本增加就撤回新增层，安全服务另核资格和费用。见 §5、[09](../09-review-and-quality.md#当前最高水平与默认的变化) |
| 继续、分支、纠偏与恢复 | resume／fork／compact；中断、daemon 重启、外层重试 | ✅ 同目标先续接；替代方案才分支；恢复先对账外部结果。等待输入不重试，文件和活进程不随聊天回退。见长任务与慢任务节 |
| 单一完整目标与跨任务持续派发 | 原生目标内闭环；Symphony 票据／依赖／认领层；dots 持续责任 | ✅ 一件工作先原生做完；多工作项切换成为瓶颈才试派发。无人能解释待答问题、归属与接收状态就退回可见会话。见下文 |

各客户端同任务净收益与长期无人值守可靠性尚缺同题对照；来源角色、可迁移性与未覆盖项见 [整页选择证据表](../research/2026-10-10-codex-continuity.md#p67整页选择与前沿登记)。

**依据**： [OpenAI 10-14 维护复盘](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)、[Cursor 9-23 工程复盘](https://cursor.com/blog/improved-token-efficiency)； 按缺口配置、来源可迁移性与未覆盖范围；核实 2026-10-22。

## 1. 形态与入口

✅ **先按任务选入口，再核套餐和开通状态。** 本机文件、浏览器登录和 VPN 不会自动进入云环境，入口资格与安全评审边界详见[入口证据](../research/2026-10-10-codex-continuity.md#8-客户端入口资格与安全评审边界)。

| 任务 | 入口与关键条件 |
|---|---|
| 终端改仓库／脚本执行 | 开源 Rust **Codex CLI**：`npm i -g @openai/codex` 或 `brew install --cask codex` |
| 在编辑器协作 | IDE 扩展；不提供 App／web 的内置浏览器 |
| 用内置浏览器验页面 | web 或桌面 App；Work 也可从 web／mobile 继续符合条件的任务 |
| 操作本机 GUI | 核 macOS／Windows Computer Use 插件与系统权限；Linux App 仍是预览，不能推定同等 GUI 能力 |
| 不依赖本机在线的仓库任务 | **Codex Cloud**：实际默认环境可用就直接开始；重复复用仓库和依赖再发布可复用环境 |
| PR／MR 评审 | GitHub／GitLab（beta）的 `@codex review`；专门安全评审另核资格 |

**云工作区不是本机的迁移镜像。** 当前 [Cloud 官方入口](https://learn.chatgpt.com/docs/cloud)明确有默认环境时可在 Web/桌面选择 Cloud 并直接开始（可不预选仓库），每项任务有独立工作区。发布环境用于复用相同安装与配置，不是首次任务必经。实际资源和模型以当前授权入口为准。2026-12-30核。

**同一桌面 App 先按交付视图分流。** 需要 diff／review、Git／shell 细节或已启用的 PR 面板，选 Codex；主要接收报告、表格、演示文稿等成品，可选 ChatGPT Work。Work 也能运行代码和操作可访问的仓库，已有 Codex 工作流不必为知识工作迁移；两者共享用量限制，切换界面不增加额度。

**依赖旧上下文时，单独核记忆承接。** Work 使用账户／workspace 的 ChatGPT memory，不使用本地 Codex 记忆库或其控制。启用记忆后，新聊天仍可能引用既往工作；切换入口或新建聊天不构成无记忆对照。

<a id="codex-local-hook-orchestration"></a>

**必要质量门依赖本地 Hook 时，编排与执行都必须留在本机：**
- **云编排不跑本地 Hook**：Work Cloud／dot 虽把工具交给本机执行，但不会触发本地 command／prompt／agent Hook 或插件 Hook；开启远程 Hook 的托管工作区仅支持 Global MCP Hook，且不支持 `SessionEnd`。
- **故障默认放行风险**：云端 `PreToolUse` 可显式拒绝，但遇报错、超时或响应格式异常时工具仍可能继续执行；高危拦截须落到[原生沙箱与权限](../decisions/permissions-and-hooks.md#codex先用工作区写入按需申请越界)而非单靠 Hook（依据：[官方云编排 Hook 契约](https://learn.chatgpt.com/docs/hooks#hooks-with-cloud-orchestration) · [桌面 Work 与 Codex 契约对照](../research/2026-10-10-codex-continuity.md#p81桌面work与codex按视图和执行契约选择)，2026-11-23 核实）。

**套餐不只影响额度。** Pricing 为 Free／Go 列桌面 Luna Standard（受 rollout 限制），Plus 列 web／CLI／IDE／iOS 及云端集成；GitLab beta 另明确支持所有 ChatGPT plans，不能把价格表当集成排除清单。

**安全评审单独查资格。** GitHub Security Review 是 Pro／Business／Edu／Enterprise 的研究预览，不含 Plus；普通评审仍可发现部分安全问题。

**依据**： [官方桌面对照](https://learn.chatgpt.com/docs/use-chatgpt#compare-chatgpt-work-and-codex-on-desktop)（2026-10-22）、[Memories](https://learn.chatgpt.com/docs/customization/memories)、[企业 Work 概览](https://learn.chatgpt.com/docs/enterprise/chatgpt-work-overview#enable-and-govern-local-computer-access-with-work-cloud)、[Pricing](https://learn.chatgpt.com/docs/pricing)、[GitLab beta](https://learn.chatgpt.com/docs/third-party/gitlab)、[GitHub Security Review](https://learn.chatgpt.com/docs/security/security-review)（2026-10-15）； 入口选择（2026-10-15）； 交付视图分流、Hook 承接边界；核实 2026-10-22。

## 2. 模型：按任务与实际用量选择

**已有可靠配置保留；新任务按顶部的单次入口起步。** 先核型号、effort 与速度档实际生效。现有路线与额度口径见 [02](../02-models-and-cost.md)。

| 选择 | 何时考虑 |
|---|---|
| **GPT-6.2 Sol** | 日常编码起点；单次 CLI 参数不改持久配置。6.2 不可用时继续用已验证配置 |
| **GPT-6.1 Sol** | 适用于已经验证的现有配置和历史对照，不因新起手入口改变冻结条件 |
| **GPT-6 Luna** | 目标清楚、可重复的聚焦任务；比较实际结果后再用于高频工作 |
| **GPT-6.3 Astra 或已有验证的 Astra** | 最困难的跨步骤、跨工具工作；按目标质量判断额外用量是否值得 |
| **Max / Ultra** | Max 偏单任务深推理，Ultra 偏可有效拆分的复杂工作；Work web Ultra 启用最大推理与主动委派，其他 effort 也可显式要求子 Agent，App／CLI／IDE 可按请求或适用项目／Skill 指令并行 |
| **GPT-5.5 退役** | 2026-10-14 19:00 UTC 起，替换 ChatGPT 登录 Codex 的相应模型配置；此次不影响 API 或 API-key 登录 |

**广域审计要单独验漏项。** 10-14 的同题维护比较中，Sol medium 更便宜但合格发现更少，Sol Ultra 也漏掉了 Astra 找到的特性开关依赖。本仓据此保留小型维护任务先试较低投入、按漏项校准的条件默认；广域审计另将跨层依赖作为升档或补提示的验收项。

**预算看任务总消耗。** 旧 Astra／Sol 的 Standard credits 单价比例不外推 6.2；订阅与 API 口径另核，effort、速度档、上下文和子 Agent 都影响消耗。

**视觉验收看实际运行结果。** UI 任务给一张参考图或预期行为，要求 Codex 打开真实页面，在目标尺寸截图并实际操作，再按差异修改。只生成截图不表示 Agent 已看过，[把截图交给当前会话](#cli-visual-input)；没有浏览器或需要的渲染能力就如实标注未验收。详见[官方 6.2 提示指南](https://learn.chatgpt.com/guides/prompting-gpt-6-2-astra)。

**上下文核模型、客户端与有效配置。** 2026-07 的 372k → 272k 是 GPT-5.6 bundled 元数据变更，不是所有 Codex／API 的当前窗口或自动压缩阈值，见上述核对记录。

**依据**： [单次 CLI 覆盖](https://learn.chatgpt.com/docs/config-file/config-advanced#one-off-overrides-from-the-cli)、[OpenAI 10-14 维护复盘](https://developers.openai.com/blog/maintaining-software-with-the-gpt-6-family)、当前 Standard credits 单价与 GPT-5.6 bundled 元数据（沿用 2026-10-15 核对）； 模型选择与成本口径（2026-10-20 仅修默认建议）、广域审计升档条件；核实 2026-10-20。

## 3. 关键机制

### AGENTS.md（官方文档 + 源码 `codex-rs/core/src/agents_md.rs`）

✅ **先放真实命令、架构约束和完成条件，再核实际加载范围。** 全局按 `~/.codex/AGENTS.override.md`、`~/.codex/AGENTS.md` 取首个非空文件；项目从根到当前目录逐级取 override，否则取 AGENTS.md，较近规则后拼接。

- 项目文档默认预算 `project_doc_max_bytes = 32768`（32 KiB）；根文件先占预算，子目录规则可能被截断
- `project_doc_fallback_filenames` 可加入 `CLAUDE.md`，但同目录已有 AGENTS.md 时不会追加它
- 自定义评审规则也可放入 AGENTS.md；加载与截断详见 [03](../03-context-engineering.md)

### 审批、沙箱与 Auto-review

✅ **日常改代码先用受控工作区权限，遇到拒绝再查具体原因。** 沙箱限制可执行范围，审批决定某次动作能否获准；一般实现犹豫不需要全盘放权。

| 要核对的项 | 当前契约与选择 |
|---|---|
| 审批策略 | `on-request`、`never` 或细粒度策略；当前参考不支持显式 `untrusted`，`on-failure` 已弃用。项目 `trust_level` 是另一项设置 |
| 沙箱 | `read-only`、`workspace-write`、`danger-full-access`；Linux、macOS、Windows 实现分别核对 |
| 自动审查 | `approvals_reviewer = "auto_review"` 只选择 reviewer；CLI `--approve-for-me` 还设置 `on-request` 与 `workspace-write` |
| 自动化脚本 | 固定源码的 `codex exec` 也处理上述组合；文档的“交互式审批”指会产生审批请求，不只指交互界面 |
| 策略来源 | `[auto_review].policy` 与 `extra_policy` 分开；托管 `guardian_policy_config` 优先于本地策略 |

**获批提权可能超过原沙箱范围。** 选择 reviewer 不改长期目录、网络或受保护路径配置，但也不能据此说单次获批动作永远不越界；禁止规则、托管要求与执行器仍决定上限。

**Computer Use 的 App 级审批仍由用户处理。** 固定源码还存在模型要求、强制 reviewer 和 strict review 路由，不能将单一路径当作所有客户端承诺。**依据**： 固定审批源码与 Auto-review／配置／托管文档（见页尾来源与[审批证据](../research/2026-10-10-codex-continuity.md)，2026-10-11 核实）； 采用判断与客户端差异。

<a id="desktop-data-boundary"></a>

**如果项目要求代码不得离开指定环境，先核客户端、模型服务和获准处理这些数据的工作区。** 沙箱约束 Agent 的工具进程，不是整个桌面应用的网络开关。可选用量分析由 `analytics.enabled` 控制，另配的 OpenTelemetry 导出要单独核；个人 Codex 对话是否可用于训练，看 ChatGPT 网页的 Settings → Data controls → Improve the model for everyone。禁止训练并不等于禁止传输；组织项目以获准的客户端和数据政策为准。

反例是 2026-12-31 的桌面 Git 差异事件：[报告者](https://github.com/openai/codex/issues/71902)在 Linux 桌面版 26.1218.102019 的合成仓库中观察到，关闭 analytics 后，已有未提交修改与未跟踪文件的内容仍进入了独立的分析请求；模型完成任务所需的请求是另一条路径。[厂商说明](https://x.com/thsottiaux/status/2138705110570336332)称该功能已停用、服务端改为丢弃此类新事件，未使用已选择不参与模型训练的用户数据来训练模型；[后续说明](https://x.com/thsottiaux/status/2138708920264990785)称误收数据曾存储、未处理，正在删除。不能据此推断其他客户端或某个具体账号受影响。

依据（2027-01-01）：[分析与遥测配置](https://learn.chatgpt.com/docs/config-file/config-advanced#metrics)、[Codex 对话训练控制](https://help.openai.com/en/articles/7730893-data-controls-in-chatgpt)与厂商回应为 first-hand；合成仓库观察为 community。本仓未独立实测客户端或确认历史删除完成。

### 子 Agent、Hooks、Skills、插件、记忆

✅ **机械支线先考虑脚本，需要模型时同时选 model 与 effort。** 子 Agent 默认开启，有 `default` 等内置角色；本地 `[agents]` 默认或自定义角色文件可调整配置。

普通新子线程需固定轻量角色时，同时设 `model` 和受支持的 `model_reasoning_effort`；需保留临时改选时，用 `default_subagent_model`／`default_subagent_reasoning_effort` 作默认。角色显式值最后覆盖 spawn 参数，只换 model 可能保留过高或不兼容的 effort。此规则限读取本地配置的 App／CLI／IDE，不是 Work／dots 全局开关；详见[继承与 fork 边界](../research/2026-10-10-codex-continuity.md#子agent配置补研角色默认与显式覆盖)。

**撤去固定探索委派，不撤去按需并行。** Cursor 9-23 的撤回针对强制鼓励探索子 Agent 的提示，不是取消子 Agent；本页据此不推荐“一探索就委派”。Codex 中仍按任务独立性、上下文隔离与整合负担选择，机械工作优先脚本。尚无该改动在 Codex 的净收益对照。

**扩展按实际缺口选。** Hooks、Rules、Skills、Plugins、Memories、Goals 已有文档入口，模型变小不缩小权限。原生配置与插件支持不代表不同宿主采用同一契约。

**导入按客户端选来源。** Desktop Settings > Import 支持 Claude Code、Cowork、Cursor 及自动更新；CLI `/import` 支持 Claude Code、Cursor，仅限本地空闲会话，远程或本地 app-server daemon 连接不可用，近期聊天最多近 30 天 50 个。

**依据**： [官方子 Agent](https://learn.chatgpt.com/docs/agent-configuration/subagents#custom-agents)、扩展官方入口、[Import](https://learn.chatgpt.com/docs/import) 文档／0.162.1 源码（2026-10-15）、Cursor 9-23 工程复盘（见上节依据）； 继承与 fork 边界、迁移判断；核实 2026-10-15。

### 少量重复提示：先用原生预设

🧪 **只想复用几条短提示，先试 CLI 原生 `/presets`，不必为此做 Skill。** 适用于 Codex `0.164.0+` 交互式终端；例如保存“收齐当前 PR 新增和未决反馈，按当前 head 判断应修／不修／待证据，先不改文件”。需要项目共享的领域知识、脚本或参考资料时，仍选[窄 Skill](../05-skills-and-plugins.md#4-skillmcpsubagenthookclaudemd-怎么选)。

- **保存**：输入 `/presets` → 按 `n` → 填提示 → Enter → 选 0–9 中一个槽位；覆盖已有槽位还需确认。
- **复用**：打开 `/presets` 后按已有槽位的数字，提示会**直接提交**，不是先填入输入框供检查；已有草稿保留。
- **修改／删除**：菜单按 `e`／`d`，选择槽位后完成编辑／删除确认；`s` 是设置预设入口，不是保存提示。

**上述菜单创建的预设写入用户配置 `tui.presets`，不会自动成为项目共享资产。** 上述流程只复用提示；设置预设还能切模型或权限，不应与纯文本快捷入口混用。

**依据**： 0.164.0 发行源码与[预设核查](../research/2026-10-10-codex-continuity.md#终端提示预设01640)； 选择建议（2026-10-24）；核实 2026-10-24。

### 导入先选范围，再决定是否持续同步

✅ **少量迁移按项导入，完成后检查目标值。** 0.162.1 只补缺失设置键与缺失 MCP server 名称，重复导入不是覆盖同步；需要 Cowork 或自动更新时核桌面入口，导入范围详见[导入证据](../research/2026-10-10-codex-continuity.md#7-导入入口配置合并与自动更新)。

**需要隔离试用就先建工作副本。** “导入已有项目文件夹”继续使用原目录，不修改原 Agent 配置不等于以后不会修改原项目。

🧪 **只有需要追随源端才启用自动更新。** 关闭它不撤销已导入内容；Hook 与插件适配见 [06](../06-hooks-and-guardrails.md#同名事件不等于可直接迁移claude-code--codex)、[05](../05-skills-and-plugins.md)。桌面构建的同步、删除与恢复行为按实际客户端版本核对。

### 外来仓库转脚本

✅ **只读任务核有效权限，再查配置、AGENTS、Skills 和 Hook 来源。** 旧配置可用 `codex exec --sandbox read-only`；已有文件排除 profile 时不要叠加旧开关，按 [10 的生效条件](../10-security.md#codex-文件排除的采用条件)选。Git 仓库存在或项目配置未加载都不能替代检查。

**Hook 连同引用脚本一起审查。** 先区分[普通配置与插件 Hook 的信任范围](../decisions/permissions-and-hooks.md#codex-plugin-hook-trust)，再核实际事件是否有预期结果。

### 源码里能看到的模块

**采用时查公开入口与开通条件，不按源码目录名选功能。** 源码可见 memories、hooks、skills、plugin、worktree、cloud-tasks 等模块；模块存在只支持实现调查，不能证明当前账户或客户端可用。

**依据**：`agents_md.rs` 固定加载实现（见页尾来源）、0.162.1 导入源码与[导入证据](../research/2026-10-10-codex-continuity.md#7-导入入口配置合并与自动更新)（2026-10-15 核实）。

## 3.5 DevDay 2026（2026-09-29）的重要变化

**只按当前任务采用云环境、持续 Agent 或安全扫描。** DevDay 的发布背景见官方记录；本地 Codex CLI 的模型配置见 §2，持续任务见 §6。

- **云环境与终端入口**：优先使用当前 [Cloud 指南](https://learn.chatgpt.com/docs/cloud)核执行位置、输入与取回。此前版本已出现云端终端驱动能力，但具体 `--cloud` 等参数以已安装版本帮助与支持入口为准，不能把本地流退出当云任务完成（如 [#71581](https://github.com/openai/codex/issues/71581) 的流断开社区个例）。需要本机持续指导另看[远程与本机](#codex-remote-keep-or-transfer-host)。
- **Dots**：有云端电脑、浏览器，也可连接本地电脑；先核套餐、地区、年龄和工作区资格，符合资格仍可能等待 rollout
- **安全扫描**：先区分 PR Security Review 与 Security Cloud。后者另需扫描资格、GitHub 仓库及兼容云环境

**模型设置按入口区分。** 官方企业工作区契约说 Cloud 不支持更改工作区起始默认模型；不要由此推所有账号的任务选择，也不要把本机配置当云端资格；企业模型控件与默认设置不作用于主 dot，dot 委派的 Work／Codex 任务按各自产品的权限与控件核对。

**扫描前核费用。** PR Security Review 消耗所含 Codex 用量或 credits；新建 Security Cloud 仓库／连续扫描按 token 计费，不在套餐所含用量内，免费扫描另有条件；入口记录详见[入口记录](../research/2026-10-10-codex-continuity.md#8-客户端入口资格与安全评审边界)。

**依据**： [DevDay 官方记录](https://learn.chatgpt.com/docs/whats-new/devday-2026)、[Dots 资格](https://learn.chatgpt.com/docs/dots#access)、[Security Cloud 资格](https://learn.chatgpt.com/docs/security#codex-security-cloud-access-and-prerequisites)、[计费规则](https://learn.chatgpt.com/docs/security/faq#billing)（2026-10-15）； [Cloud 默认模型](https://learn.chatgpt.com/docs/enterprise/workspace-model-availability#set-a-clear-starting-experience-for-employees)、[主 dot 与委派任务](https://learn.chatgpt.com/docs/enterprise/dots-admin-guide#models-and-usage)（2026-11-03 复核）； 采用判断；原核实 2026-10-15。

## 3.6 从说明到可验证配置：最小 `config.toml` 与非交互执行模板

**一次试模型只覆盖本次参数；真正需要反复切换配置时才用 profile。** 当前[Advanced Configuration](https://learn.chatgpt.com/docs/config-file/config-advanced#profiles)明确自0.134起不再读取旧 `[profiles.<name>]` 与顶层 profile selector；旧项目 TOML 里的 profile 既不会提供预期读写保护，也不是可运行的角色约定。当前用用户配置目录中的独立 `profile-name.config.toml`，顶层键覆盖用户基础层，项目层及命令行仍可能覆盖部分设置。实际只读边界以宿主有效沙箱而非 profile 名称判断。

`--trust` 不是临时普通参数。[当前 CLI 参考](https://learn.chatgpt.com/docs/cli/reference)说明它会保存项目的信任状态供未来聊天使用，即使使用 ephemeral；review 同样涉及未来聊天和配置的 MCP。项目已合法授信时无需为复制模板额外添加该参数；状态未知或明确不受信任时保持原权限，查仓库来源、实际配置与[规则加载入口](../decisions/instruction-files.md)，不要在所有 CI 自动标记信任。

已有项目配置先保留。可选组件看 [Codex 原生模板](../../templates/codex/README.md)；云任务不使用本机 profile，当流断开时另查任务状态。以上2026-12-30核官方文档；旧命令与 profile 示例见[固定历史版](https://github.com/dbvv1/a1dbv/blob/9ecac6ecd7f001879e886213d2d3d841dfbb281f/docs/01-agents/codex.md#L180-L209)，不按当前可运行命令推荐。

<a id="exec-structured-result"></a>

**让脚本接住本轮结果：把事件流和交付物分开。** 只给人看时直接用普通 `exec`。如果下游程序要用固定字段，例如用本次改动生成发布摘要，用本地 `codex exec --output-schema` 指定最终回答的形状，`-o` 写答案；要保留过程事件时再加 `--json`。下面在目标 Git 仓库的 POSIX shell 中运行，需要 `jq`；它只生成草稿，不修改仓库或发布：

```sh
run_dir=$(mktemp -d) || exit 1
printf '%s\n' '{"type":"object","properties":{"summary":{"type":"string"}},"required":["summary"],"additionalProperties":false}' > "$run_dir/schema.json" &&
codex exec --output-schema "$run_dir/schema.json" -o "$run_dir/answer.json" --json \
  '读取 git show --first-parent HEAD 展示的这一次提交，写一句用户能理解的变更摘要，不修改文件。' > "$run_dir/events.jsonl" &&
jq -er '.summary | strings | select(length > 0)' "$run_dir/answer.json"
```

不要解析 `events.jsonl` 的尾行来取摘要：`turn.completed` 是回合状态；即便已收到包含完整文字的 `item.completed`，随后仍可能失败。只在本次命令成功后读本次输出，不消费上一轮留下的同名文件。结构合格不证明摘要与实际改动相符。

**本仓实测（local-measured，2027-01-02）：** 原版 0.180.0 CLI 接回环模拟 app-server，成功回合退出 0 并写入答案；下次先发合法 JSON 文字再报失败，退出 1、末事件为 `turn.failed`，复用的答案文件仍是上次内容。`exec --remote` 加 `--output-schema` 在连线前被拒；本地 schema 请求仅核[官方同版请求测试](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/tests/suite/output_schema.rs#L46-L97)，未跑模型。[官方非交互用法](https://learn.chatgpt.com/docs/non-interactive-mode#make-output-machine-readable) · [失败时保留旧文件的回归](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/src/event_processor_with_jsonl_output_tests.rs#L7-L69)。

<a id="cli-visual-input"></a>
**怎样让 Codex 看到截图，而不只是文件名？** 已经在能读图的会话里，就让它打开刚生成的截图；从桌面发起则直接附图。另从本地 CLI 起任务时，把图片作为输入，而不是只在文字里写路径：

```sh
codex exec -i before.png -i after.png '第一张是修改前，第二张是修改后。比较选中项与正文的关系，再从原入口操作一次。'
```

**一手（Codex CLI 0.180.0）：** [本地入口逐张构造图片输入](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/src/lib.rs#L1134-L1145)；[连接已有 app-server 的 `exec --remote` 不接受该图片参数](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/exec/src/remote.rs#L11-L34)。**本仓 2027-01-02 实测（仅远端请求，不调用模型）：** 同一远端入口只写两个文件名，服务端收到的是文字；改传两个 `-i` 则客户端在发送前拒绝。如果文件本就在远端会话获准访问的工作区，可请它在那里实际打开图片；否则选支持附件的入口。这个结果不代表 `--cloud`，也不证明模型看懂了图。

## 4. 优势与短板

**值得采用，前提是目标配置和真实任务能够接续。** 有沙箱与可审计的开源实现，支持本地工作、导入和交叉评审；是否值得迁移，要以目标配置和真实任务能否接续为准。速度与自主性随模型、effort 和任务变化，现有材料不支持“社区普遍认为更快”。

| 采用前要防什么 | 做法与证据边界 |
|---|---|
| 缺语义导航 | 日常修错沿用编译器／typecheck；引用身份仍难消歧时再评估 LSP，规模或同名数量不单独触发安装。参见 #8745 |
| 误把聊天回退当文件恢复 | 探索前留 Git 检查点；CLI 请求 #11626 于 2026-10-15 仍开放 |
| 慢、停工或用量高 | 核模型、速度档、并行和实际用量；#51670 是具体反馈，不能推出套餐普遍下调 |
| 子任务不易审计 | 检查本版本可见的委派内容与结果；#28058 是 2026-06 加密载荷报告，不是当前所有客户端结论 |

以上是原帖支持的风险提醒，不是失败率估计；具体应对见 §6。

**依据**： 官方实现与[实际用量](https://chatgpt.com/codex/settings/usage)； [#8745](https://github.com/openai/codex/issues/8745)、[#11626](https://github.com/openai/codex/issues/11626)、[#51670](https://github.com/openai/codex/issues/51670)、[#28058](https://github.com/openai/codex/issues/28058)； 采用判断，原帖风险提醒不是失败率估计； 应对建议；核实 2026-10-15。

## 5. 与 Claude Code 配合使用

- **交叉评审**：有具体漏审风险值得额外核查费用时，再试另一模型；不默认每次互审。先区分原生本地评审与 GitHub 评审的输入、费用和完成信号，按 [09 的评审层选择](../09-review-and-quality.md)检查新增有效发现与误报。
- **共享配置**：不要假定两边原生加载相同文件。将共同约定维护在一处，并在各自入口显式引用；检查实际加载路径。Codex 的 `CLAUDE.md` fallback 不会与同目录 `AGENTS.md` 自动叠加。导入能力也不等于持续同步语义已经验证。
- 在 Claude Code 中调用 Codex：社区有 skill-codex。

**依据**： 已有结论同步、评审层选择； S1 固定加载实现； [skill-codex](https://github.com/skills-directory/skill-codex)；核实 2026-10-17。

## 6. 使用建议：从实际问题选择方法

**先按开发任务的产物与反馈选择方法；官方契约、源码机制和公开案例只用于核对证据范围，见各节末。**

### 先给什么，遇到什么再增加能力

✅ **原生起步，有缺口或明确质量目标时再选最小有效补充。** 先复用项目资料和已有工具；具体流程见 [15](../15-task-playbooks.md#0-总表)，补充能力的选择见 [05](../05-skills-and-plugins.md#25-codexskill-应补什么又可能增加什么)。尚无受控模型对照证明统一最优流程。

| 任务 | 先给什么、先做什么 | 何时补能力 |
|---|---|---|
| 明确 bug | 失败命令／输入、预期与实际、版本；复现后定位修复 | 修复位置不清再追调用链和同类校验 |
| 存量功能或优化 | 实际使用路径、兼容要求；沿现有实现完成改动 | 分批、缓存或并行改变数据语义时补契约测试 |
| 跨语言或运行时迁移 | 必须保留的外部行为、部署条件；先走通完整调用路径 | 跨内存管理边界时补所有权／释放检查，缺工具链先补运行能力 |
| 探索原型 | 目标使用者、要试的行为、可放弃范围；先做可体验产物 | 根据试用反馈或领域依据补质量约束 |
| 跨会话持续任务 | 当前目标、Git 状态、证据、未决问题与决定理由；核实后续接 | 反复丢失状态才改善记录或检索 |

这些选择保留了[实现位置](../research/2026-10-12-baml-and-review.md#baml实现反馈纠正研究计划)、[批处理数据语义](../research/2026-10-12-alchemy-utils-evolution.md#本侧整合复核与运行证据缺口)和[跨运行时迁移](../research/2026-10-12-vibetunnel-maintenance.md)的反例；它们说明该查什么，不能推成每个任务都要加同一流程。

**依据**： 采用判断； 实现位置、批处理数据语义与跨运行时迁移反例（见本节链接），不推成每个任务都要加同一流程；核实 2026-10-15。

### 五种情境：先做最小改变

**按情境做最小改变；换路线的条件见下表。**

| 情境 | 最小改变 | 何时换路线 |
|---|---|---|
| 目标明确且已有失败测试 | 复现、修复、重跑 | 不能稳定复现再补日志；目标冲突才问取舍 |
| 只知道“慢” | 先分模型等待与命令执行 | 测试慢查进程／依赖；确是推理投入过高才改 effort |
| 原型变化或已有质量目标 | 更新目标，复用 brief／设计系统，验新旧行为 | 缺选择依据时补领域资料或真实反馈 |
| 换会话但状态充分 | 核现状后继续，具体入口见长任务节 | 反复找不到决定理由才加检索／记忆 |
| 不熟悉框架 API | 查锁定版本的文档、类型和最小例子 | 反复误用同一契约再考虑窄 Skill |

**Superpowers 等流程包按缺口试用。** 缺版本知识就补文档，反复猜修复才补调试约束；需要跨任务复用时再固化为窄 Skill。比较目标质量、费用、等待和人工返工后保留有效部分；没有 Astra 同任务对照能证明整包必然有益或必然负收益。详见[已读 Skill 对照](../research/2026-10-12-community-source-records.md#小型入口的知识与控制成本)。

**依据**： 文档情境走读，未测量各路线的收益； 流程包条件建议（见[已读 Skill 对照](../research/2026-10-12-community-source-records.md#小型入口的知识与控制成本)）；核实 2026-10-15。

### 官方建议怎么用：按协作目标选择示例

✅ **已授权连续任务，借鉴目标、证据和恢复记录，不默认每阶段停下。** 官方 ExecPlan 示例要求自主推进下一里程碑，另一阶段示例要求等人批准，应按任务契约选择。已读材料见本节依据。

官方迭代教程的 `target_iteration` 教学逻辑可在执行和 judge 通过后继续判失败；本仓离线模拟已核实。因此“三轮改善”不能当模型收益数据，仍要核示例代码与适用版本。

**依据**： 官方 ExecPlan／阶段示例与[Cookbook 记录](../research/2026-10-11-codex-cookbook.md)； 源码及离线逻辑检查；核实 2026-10-15。

### 项目规则先保证会加载，再考虑写得多全面

✅ **AGENTS.md 保留项目独有的信息。** 写真实测试命令、架构约束、完成条件和常见坑；领域细节放子目录，并核对根文件没有挤掉它。

强推理模型先保留原生工作流，新增约束对准遗漏验证、版本知识或明确质量目标；复杂需求仍需澄清。尚无 Astra 同任务对照证明叠加完整规划、委派、评审流程的净收益。

**依据**： S1 固定 `agents_md.rs`／测试（见 §3 AGENTS.md 与页尾 S1）；核实 2026-10-15。

### LSP：修复反馈与语义操作不能混为一谈

✅ **日常修错沿用编译器和类型检查；同名符号先看导入与调用关系，身份仍难确认时再试语义工具。** 字符串 mock 路径、配置键和跨语言边界仍须文本核查。插件启动报错时，先恢复可用的原有检查或停用该插件；有任务收益再维护替代集成。

PostHog 在同名重命名与引用查询的五题对照后，实际撤回了新增的 tsgo／ty 插件，只保留原插件故障处置。报告中两臂均完成所测任务，新增臂很少调用 LSP，Bash 改写也未触发自动诊断；这支持先核实际调用与反馈路径，再决定保留。该报告为 Claude 小样本且未测方法／属性引用；固定撤回与成本范围见[任务对照](../research/2026-10-13-context-tool-choice.md#同名重命名新增lsp还是沿用原生搜索)。

`#8745` 中贡献者报告其团队尝试 LSP 未获预期收益，使用者则需要引用查找、作用域重命名和符号移动。已读首帖及部分评论，双方都未提供完整收益对照，不能据此判 LSP 普遍有用或无用。

**依据**： PostHog 报告所附补丁； PostHog 报告与 [#8745](https://github.com/openai/codex/issues/8745) 首帖及部分评论（2026-10-10 读取）； LSP 成本与撤回范围（见正文任务对照记录）；核实 2026-10-15（LSP 部分 2026-10-17 补核）。

### 两种真实迭代方式：看 diff 与看产品

✅ **视觉／交互修改走用户路径，行为／数据修改核 diff 与验证结果。** 探索前保存 Git 检查点，有他人未提交修改时先分清归属；局部撤销不使用整仓 reset。

`#9203` 的可见评论同时描述了“看代码再提交”和“看应用再调整”，也提到旧 undo 的问题。自然语言撤销不能代替 Git 快照。

**依据**： [#9203](https://github.com/openai/codex/issues/9203) 可见评论； 采用判断；核实 2026-10-15。

### 近期失败经验比“又做了多少代码”更有价值

✅ **测试绿但产品坏，先指定运行版本和一个失败用户步骤，沿现有实现修通。** 特别检查部署、持久化与角色权限是否进入测试；加计划文档或换平台不能解决验收对象不清。

`#52835` 作者自述开发 KPI 系统数月、产物很多却没有可靠端到端应用，且不清楚权威仓库版本。原帖无开放代码，核查只读首帖与当时一条回复，不能归因为 Codex 模型不足。

**依据**： [#52835](https://github.com/openai/codex/discussions/52835) 首帖与当时一条回复； 采用判断；核实 2026-10-15。

### 长期记忆应保留理由，也允许用户改主意

✅ **先记录当前决定、理由、适用范围和替代关系；反复跨会话丢失时再试记忆服务。** 旧决定需要随新目标更新。#52372 演示提示触发的 MCP 存取，回复提醒旧偏好可能妨碍新需求；这不是自动回忆或生产率效果评估。

**原生记忆分别核读取、贡献与作用域。** 只关 `generate_memories` 不停止读取已有记忆，不能当作“无记忆”对照。Memories 页称 `/memories` 只改当前聊天，命令页却写影响未来会话；0.163.0 TUI 先写持久配置、再改线程贡献状态，可能部分成功。该差异不外推 App／Work；详见[记忆控制记录](../research/2026-10-10-codex-continuity.md#记忆控制补研读取贡献与持久设置分别核)。 依赖早期任务决定时还要核历史覆盖：本地 0.180.0 的[记忆抽取与模型历史消费路径不同](../research/frontier/task-and-context.md#result-state-identity)，抽取成功不保证覆盖被截分的早期有效历史。

**依据**： [#52372](https://github.com/openai/codex/discussions/52372)； [Memories 页](https://learn.chatgpt.com/docs/customization/memories#control-local-memories-per-chat)、[命令页](https://learn.chatgpt.com/docs/developer-commands#configure-memories-with-memories)、0.163.0 TUI 行为； 记忆控制分别核（见正文记忆控制记录）；核实 2026-10-15。

### 可复核的正向实践：把业务歧义变成验收输入

✅ **把业务含义写成独立预期，保存输入和可重跑命令。** [Catalog Compare](../research/2026-10-10-catalog-compare.md) 把空值／零、未匹配／删除分开；已有离线复核通过 95 项核心检查、11 项导出检查及 41 行的 102 个数字字段核对。浏览器记录与当前 HTML hash 不同，不能沿用为当前 UI 验证，也没有模型对照。

**交付格式与运行环境也要进入验收。** Simon Willison 的[另一公开案例](../24-community-workflows.md#codex-实际开发需求纠正与本机验证是不同的工作)通过明确 wheel、收紧 PR 范围和本机验证发现 Python 版本边界；它是 2025 年 Codex Cloud 过程，不能当当前 Astra 效果数据。

**依据**： 正文所链 Catalog Compare 记录与 Simon Willison 公开案例； 离线复核、采用判断；核实 2026-10-15。

### 长时运行与 Dots：按能力缺口增加任务

✅ **继续同一任务先续接，试替代方案再分支，上下文拥挤再压缩。** 先区分要找某个已知任务，还是只想继续最近的交互工作。

| 你要什么 | 选择 |
|---|---|
| 接回指定的已保存任务 | 在同一可访问历史的环境运行 `codex resume <SESSION_ID>`，不要再加 `--last`；resume 不支持 `--worktree` |
| 不知道 ID，寻找脚本启动的任务 | 在原工作目录用 `codex resume --include-non-interactive` 打开选择器，核对任务再继续；仅在确需跨目录找时加 `--all` |
| 保留旧聊天、试另一方案 | `codex fork <SESSION_ID>`；还需隔离代码时用 `codex fork <SESSION_ID> --worktree`，限本地且必须给明确 ID |
| 腾出当前上下文 | `/compact`；只想看聊天摘要则用 `/recap`，后者不是释放上下文的入口 |
| 独立任务或独立评审 | 开新聊天，给必要目标和证据；不继承无关讨论 |

<a id="resume-exec-selection"></a>

**找不到刚结束的脚本任务，不等于会话丢了。** 本地 CLI 的目录筛选和会话来源筛选互相独立：`--all` 放开目录，不会把 `codex exec` 加入默认候选；`--include-non-interactive` 把 exec 和 app-server 来源纳入，但不取消目录筛选。`--last` 按更新时间直接选中一项；其后唯一的位置参数是发给所选会话的提示，**不是**要找的 ID。需要稳定续接的脚本可在 `codex exec --json` 输出的 `thread.started` 事件中保留 `thread_id`；`--ephemeral` 不保存本地会话文件，不能靠查列表恢复。这是本地 CLI 路线，`--cloud` 不支持上述来源开关。

2026-12-31 用 0.180.0 原版 app-server 和两个临时目录的四个合成会话核对：A、B 各有一个交互任务和一个较新的 exec，B 的均比 A 新。在 A 按 CLI 的最近项查询参数查，默认返回 A 的交互任务；仅放开目录返回 B 的交互任务；仅放开来源才返回 A 的 exec；二者都放开则变成 B 的 exec。[固定版来源筛选](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/tui/src/lib.rs#L762-L770)、[最近项选择](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/tui/src/lib.rs#L1828-L1849)、[位置参数解析](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/cli/src/main.rs#L2736-L2750)。本仓实测的是列表返回的目标，不是模型续写或真实账号恢复。

**桌面多文件夹项目：主仓分了 worktree，不等于附加仓库也隔离。** 内置 worktree、PR 操作和 `AGENTS.md`／skills／配置的自动发现以主目录为准，附加目录仍挂载。两会话并行写入前，逐个目录用 `git -C <目录> rev-parse --show-toplevel` 和 `git -C <目录> rev-parse HEAD` 核实际根路径与基线；同一附加仓库要并写，就分开检出并显式读各自的仓库规则。能在侧栏看见目录不等于能写，权限按当前会话核。[官方本地项目规则](https://learn.chatgpt.com/docs/projects?surface=app#use-local-projects-for-folders-and-codebases)（2026-11-23 核）。

<a id="codex-remote-keep-or-transfer-host"></a>

**只想从另一台电脑指导原任务，选 Remote Control；要换执行主机才选 Hand off。** 已开放功能的桌面 App 在 Settings → Connections → Control other devices 加入原主机，再打开原线程；代码、工具和命令仍在原环境。聊天底部的 Hand off 则移交聊天与 Git 状态，目标须保存同仓库、同项目子目录，会创建或复用目标 worktree；正在生成会先被中断。不要用切换主机来查看一个仍在运行的任务。

**远程显示已连接却打不开旧线程，先在原主机核这一个线程的最新轮次和产物。** 一份 iOS 1.2026.314／Linux Codex 0.171.0 报告里，新线程可用、旧消息缓存可见，但旧线程连接超时；原主机 CLI 仍能读取旧历史。不要把能开新线程、看到旧消息当作原线程已恢复，也别只凭它们重跑旧工作。

依据：[从另一设备继续](https://learn.chatgpt.com/docs/remote-connections#pick-up-work-from-another-device)、[跨主机移交](https://learn.chatgpt.com/docs/remote-connections#hand-off-a-chat-between-hosts)、[iOS 用户报告](https://github.com/openai/codex/issues/62789)，2026-11-22 核。

**接续前核目标、文件与活进程，不只核聊天 ID。** fork 不是文件快照；新聊天也不保证新运行环境，共享 daemon 沿用启动时环境。先对账未知的部署／发布结果，再续接；不要用清上下文修后台配置，详见[有效配置证据](../research/2026-10-10-codex-continuity.md#有效配置与续接动作2026-10-20)。

**只改了默认 provider，要续原聊天就保留原 provider 的定义，不必把全局默认改回。** 正式 0.168.0 的 app-server 已按线程保存的 provider ID 恢复；0.167.1 仍按旧检查。两个 provider 同名或同 URL，也不等于同一个 ID。桌面 App 看实际内置或连接的 app-server，不能拿系统 CLI 版本代替。

| 恢复时的情况 | 怎么做 |
|---|---|
| `modelProviderNotConfigured` | 补回仍获准使用的原 ID 定义，再续原聊天；无需改新线程的默认 |
| `modelProviderMismatch`，或提示恢复时不能换 provider | 移除显式 provider 覆盖，保留线程原 ID；旧后端才需在该后端选回原 ID |
| `modelProviderPolicyConflict` | 先处理组织策略冲突，不重试输入或绕过策略 |
| 确实要换 provider | 新开聊天交接。CLI 可引用旧会话生成待发送草稿，不会自动迁移完整历史；先核可分享材料、当前工作区和未完成动作 |

**自建 app-server 客户端可先查，不必试恢复。** 在实际后端用 `thread/read` 传已知 `threadId` 与 `includeTurns:false`，读取 `thread.modelProvider`；再用 `config/read` 按线程的 `cwd` 核该 ID 的当前定义和目的地。老记录没存 ID 可能回退到默认，不能反推历史路由；不要复制含预览或配置的完整响应。

不知道 `threadId` 时，先用同一后端的 `thread/list` 按精确目录（`cwd`）或标题片段（`searchTerm`）查。普通列表省略 `modelProviders` 或传 `null` 只查当前默认 provider；知道原 provider ID 就传仅含该 ID 的数组，不知道就传 `[]` 查所有 provider。换筛选条件时从第一页重新查，翻页时带上 `nextCursor` 并保持筛选条件不变；仍找不到，先核来源、归档和账号范围，不要判定历史丢失。

**依据**（2026-11-21 核 0.168.0 Linux stdio 合成会话及源码）：[0.168.0](https://github.com/openai/codex/releases/tag/rust-v0.168.0)（[config_manager.rs](https://github.com/openai/codex/blob/rust-v0.168.0/codex-rs/app-server/src/config_manager.rs#L521-L589) / [thread_resume.rs](https://github.com/openai/codex/blob/rust-v0.168.0/codex-rs/app-server/tests/suite/v2/thread_resume.rs#L6971-L7016)）· [thread/read](https://learn.chatgpt.com/docs/app-server#read-a-stored-thread-without-resuming) / [thread/list](https://learn.chatgpt.com/docs/app-server#list-threads-with-pagination--filters) · [0.167.1](https://github.com/openai/codex/blob/rust-v0.167.1/codex-rs/app-server/README.md#model-provider-admission) · [#59323](https://github.com/openai/codex/issues/59323)。

**旧线程恢复后，别仅凭新全局默认判断档位。** 0.164.0 的 app-server 恢复路径补回保存的 tier、推理摘要与 personality，显式请求覆盖优先；保存的 tier 和当前模型实际支持的 tier 仍分开。范围只限这三项，[缺字段与快照归属的精确行为](../research/2026-10-10-codex-continuity.md#冷恢复的保存设置01640窄修订)不能外推为全部权限／配置恢复。

**先分清目标内执行与目标间派发。** Symphony 4-27 复盘为多会话切换负担增加票据派发，又撤去过窄的 implementation-only 状态约束；复杂判断仍回交互会话。一个修复的调查、实现、验证与吸收评审属于完整目标，不因耗时长就加调度器。派发层负责归属、等待和接收，用户输入未到时保留问题与产物，暂停依赖它的动作，不以重启代替回答。

**交给 dot 时，先说清目标、验收、操作授权和停止条件。** 先校准一个交付物，再扩大持续责任；普通任务后续继续在任务内处理，固定周期重复工作才另排程。依据见官方任务说明及[起步案例](../research/2026-10-12-development-conditions.md#dot-持续责任起步先校准产物再扩大范围)。

**持续改仓库时，发布与验收绑定同一版本。** 调查可并行，整合发布由一人串行完成；主干前进就重新整合、验证并回读远端，详见 [20 的受检树](../20-codex-long-horizon.md#6-工作树隔离不是权限隔离)及[发布恢复](../20-codex-long-horizon.md#git-发布只传差异失败从已核实的断点继续)。这是本仓单例经验，不证明 dot 可无限持续运行。

本机承担工具调用时，仍按[编排位置核本地 Hook](#codex-local-hook-orchestration)。

**查询先用已有能力，同一交付物先尝试受支持的原任务接续。** 连接器已返回充分原文就不再套 shell；需要测试、本地改动、专属应用或宿主要求时保留执行委派。读取失败先查路线，独立评审用新上下文。详见[效率选择与反例](../research/2026-10-12-development-conditions.md#dot-效率选择少一层包装不等于少一项验收)。

**依据**： [CLI reference](https://learn.chatgpt.com/docs/cli/reference)、[Developer commands](https://learn.chatgpt.com/docs/developer-commands)、[Symphony 4-27 复盘](https://openai.com/index/open-source-codex-orchestration-symphony/)、[Dots 任务说明](https://learn.chatgpt.com/docs/dots/tasks-and-memory)、固定 README、0.164.0 冷恢复源码（2026-10-24）； dot 起步案例； 2026-10-16 发布与 Hook 单例； （见[有效配置证据](../research/2026-10-10-codex-continuity.md#有效配置与续接动作2026-10-20)）、采用边界；核实 2026-10-24。

### 慢、保守和反复停下来：先辨认是哪一种问题

**先定位卡在哪，再改配置。** 需要改变当前目标时优先直接纠偏；需要立即停止动作时再中断。0.163.0 的中断会停止活动 Code Mode cell 与嵌套工具，固定 mock 测试还覆盖 store 保留；这不是重置运行时，更不回滚外部结果。后台配置需重新生效时才考虑重启，先确认其他聊天／排队工作可接受中断。

| 现象 | 先做什么 | 关键限制 |
|---|---|---|
| 一直规划、不实施 | 目标清楚时切执行模式 | 原生 Plan 禁止实施修改；普通 `update_plan` 清单不是 Plan 模式 |
| effort 改了，行为没变 | 查当前模式的生效设置 | CLI Plan 有单独覆盖，普通 effort 更新不改活动 Plan mask |
| 选择器没有 GPT‑6.2，或升级后列表没变 | 核实际运行的 app-server 版本和 provider，再把它的目录与界面比对 | CLI 已升级不等于 UI 的后台已切换；目录有型号也不等于账号能实际调用 |
| 长会话首输出慢，尚未跑工具 | 保存必要状态后比较新会话 | #52555 单对测量输入不同，reasoning token 为零仍有延迟差异；不能承诺压缩会提速 |
| 知道未完成却结束回合 | 继续已授权剩余工作，让反例改变下一动作 | #52345/#50771 是具体自述；运行时续接不等于业务验收 |
| 想重写底层提示来提速 | 先删重复项目流程，保留目标反馈 | schema 强烈不建议 `model_instructions_file`，不作为默认优化 |

**能读取同一 app-server 的目录时，按三种结果排查。** 用 `model/list` 比较 `includeHidden:false` 与 `true`；两次都用同一后端；知道 provider ID 就显式传 `modelProvider`，从第一页按 `nextCursor` 查完。默认列表有该 ID、选择器却没有，先查界面过滤或扩展版本。只在 `includeHidden:true` 时出现且 `hidden:true`，这是目录标记，不是 UI 漏显示。两次列表都没有，就先核该后端版本、provider、账号与工作区范围，不根据另一份 CLI 的列表或更新器“已最新”推断原因。

**需要重现性时，先决定是否需要共享后台。** 不需要时可按入口评估非 daemon 路径；需要时再用已部署版本支持的 pin／更新偏好。0.162.1 已支持关闭自动更新，`daemon update --from-cli` 可固定当前 CLI 包，但会重启并可能中断工作；关闭自动启动、关闭更新、固定包不是同一操作。先读固定官方说明（见本节依据），安排切换窗口后核运行端，不默认强杀／清 socket。两项公开撤回配置支持这条中间路线，尚无同一长任务恢复验收或净省证明。

**依据**： 0.163.0 发布与固定测试定义、[daemon README](https://github.com/openai/codex/blob/092d3acd6bec3e3a14bdc7e7a2810ab628ab759d/codex-rs/app-server-daemon/README.md)； 两项公开撤回配置； 见[证据与反例](../research/2026-10-10-codex-continuity.md#有效配置与续接动作2026-10-20)；核实 2026-10-20。目录分流据 [App Server 模型列表](https://learn.chatgpt.com/docs/app-server#list-models-modellist)、[VS Code 内置二进制的列表与界面不同](https://github.com/openai/codex/issues/62279)和[Windows 刷新后的缓存缺项](https://github.com/openai/codex/issues/62187)的用户报告；11-22 用 0.171.0 Linux stdio 和三份本地目录验证正常可见、隐藏与缺失，页大小为 1，未验证真实账号，没复现 IDE／桌面问题或请求推理。

## 来源

- **补核（2026-10-17，UTC+8）**：[CLI reference](https://learn.chatgpt.com/docs/cli/reference)、[Developer commands](https://learn.chatgpt.com/docs/developer-commands)。先检索再读原文，用于会话选择建议
- **各节完整证据、反例与日期**：[Codex 机制与续接记录](../research/2026-10-10-codex-continuity.md)、[开发条件记录](../research/2026-10-12-development-conditions.md)、[官方 Cookbook 核查](../research/2026-10-11-codex-cookbook.md)
- **官方审批与托管契约（2026-10-11）**：[Auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review)、[配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)、[托管配置](https://learn.chatgpt.com/docs/enterprise/managed-configuration)
- **固定审批源码实现**：[CLI 组合开关](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/utils/cli/src/shared_options.rs)、[headless exec](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/exec/src/lib.rs#L778-L810)、[默认策略](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/prompts/templates/guardian/policy.md)、[审批路由](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/ext/guardian-reviewer/src/routing.rs)、[执行编排](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/core/src/tools/orchestrator.rs)、[托管要求](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/core/src/guardian/decision.rs)
- **固定指令加载实现**：[agents_md.rs](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/core/src/agents_md.rs)、[agents_md_tests.rs](https://github.com/openai/codex/blob/c3d3b142d10f4316b46e35aad7e5317e7e506cb7/codex-rs/core/src/agents_md_tests.rs)
- **当前官方入口**：[Models](https://learn.chatgpt.com/docs/models)、[AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)、[Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)、[Import](https://learn.chatgpt.com/docs/import)、[更新记录](https://learn.chatgpt.com/docs/whats-new)
