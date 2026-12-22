# 03 · 上下文工程

> **一句话：先区分需求、环境、模型能力、上下文和验证器问题；上下文应提供必要信息，而非尽可能堆满。** 依据范围见[此前证据范围](research/2026-10-13-context-tool-choice.md#p73定点原文与摘要委派)、[旧页首范围](research/2026-10-13-context-study-reassessment.md#历史页首核实范围)。

## 30 秒选择：开始一个具体修改任务

**✅ 先补齐这次修改的必要上下文**：写清目标与验收，让 Agent 读取项目指令、定位相关实现与可复用示例；其余资料按需取回。人核目标和检查覆盖，不替 Agent 预先整理全仓材料。依据见 §2–3。

**✅ 升级模型时，先审旧规则，不整套照搬。** 把“每次编辑前读全部设计文档”改成按任务指向相关文档；对 Astra／当前强模型，先撤掉重复教它如何探索、反复催测试的流程型规则，只保留项目特有命令、不可猜的契约和完成标准；本仓双仓双臂实测中，冗长流程规则带来 2.23×–2.25× token 与 2.5×–3.5× 命令开销且无正确性增量，见 §2.2。删后漏了约束、相关测试或停在半成品，就补回具体缺口；混合模型团队或弱模型场景不按强模型能力统一删规则。

**短任务正常推进可沿用自动压缩；跨 30–40 轮长程任务不要等到自动压缩触发，先落盘目标、已排除假设与符号锚点再交接。** 需要手动腾空间、摆脱旧假设或接回中断时，按[症状选动作](decisions/context-management.md#按症状选路)并参考[压缩失真与磁盘交接核查](research/2026-12-12-context-compaction-and-handoff-audit.md)。

**⛔ 不为“最小上下文”删必要信息，也不先堆满、清空或加检索框架。** 缺权威源或缓存已旧，先补信息并核当前状态；丢了关键约束就取回原始依据。依据见 §2.3–4。

**✅ 已知修改位置，先定点读原文；大批量事实定位才试摘要委派。** 摘要帮 Agent 缩小候选，不能独自承担并发约束判断或编辑依据；先确认委派成功且答案可回查，再比较节省。强制摘要路由暂不默认安装，见 [§2.6](#26-大文件先定点原文还是摘要委派)。

**依据**： Claude Code／Codex 命令契约、近期团队实践、本仓双仓双臂实测（§2.2）； 采用判断、条件默认（他仓采用 0）；核实 2026-12-13。

## 当前最高水平与比较范围

**当前跨任务最优配置未知；可行默认是先分清问题、按需取回必要上下文，不把他人的删减比例当通用目标。** Cursor 的 Katz、O’Keefe、Yee（9-23）用生产 A/B 比较提示删减、按需工具、缓存与委派调整，组合自报 token 成本降 7%、质量不降；同时撤掉强烈鼓励探索委派的提示，保留高频读、搜、改和 shell 工具的静态入口。它比较的是可控制的产品 harness，不是证明用户删掉任意规则都省 7%；这是团队自报，缺完整样本与质量量表。

OpenAI 的 Eric Provencher（9-11）对 Astra 同样把全仓预读改为按任务路由文档，但保留明确完成状态，并提醒适合 Sol／Luna 的指导可能过度约束 Astra。因此本页**确认必要上下文与原生检索起点，修正旧提示的继承方式**：Agent 自主定位和检查，人保留无法从代码推知的约束；不把所有模型改成同一份“极简”配置。

**近期论文要按实验代际解读。** §2.2 的 AGENTS.md v3 虽更新于 9 月，实验仍是 Sonnet 4.5、GPT-5.2 等；附录 B 在人为移除文档后反而看到生成上下文有益。这限制“少给一定更好”，不能作为当前模型配置的胜负证明。主流参照是规则文件、搜索与摘要续接（采用率未知），本页推荐属于比较前沿后的可行默认；最优上下文量与专用引用图净收益仍未知。详见[代际比较](research/2026-10-13-context-tool-choice.md#p52上下文代际复核)。

**大文件委派仍是候选优化，不是当前代际胜出方案。** 下文把近期原生按需读取与 Spotify 的摘要路由放在同一读者任务下比较；后者使用旧工作模型，公开复测还暴露宿主协议和路径解析维护成本。最优总投入未知，现有 gap1 保持条件范围，详见[固定证据链](research/2026-10-13-context-tool-choice.md#p73定点原文与摘要委派)。

**依据**： Cursor 团队自报（[博文](https://cursor.com/blog/improved-token-efficiency)）、OpenAI 厂商实践（[博文](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra)）； AGENTS.md v3 与代际比较、Spotify 公开实践及公开复测；核实 2026-10-21。

## 1. 原理与使用边界

**先按任务价值分配上下文，不追求填满，也不为“最小”删必要信息。** Anthropic《Effective context engineering》（2025-09）给出设计参照；每次任务按“常驻短契约 → 定点读源码 → 大输出外置／子代理隔离”三层分配：

```mermaid
flowchart LR
  Boot["常驻启动层（AGENTS.md / CLAUDE.md）"] -->|"只放不可猜命令、红线与完成标准（控在数 KB 内）"| Locate["按需定位层（rg / LSP / @file 定点读原文）"]
  Locate -->|"单任务正常推进"| Auto["沿用宿主自动压缩"]
  Locate -->|"海量日志检索或独立审计淹没主线"| Iso["外置落盘过滤或派只读子 Agent 交回结论与行号"]
  Auto -->|"方向走偏或关键约束丢失"| Reset["写清已知事实与排除项，开新会话干净重入"]
```

| 概念 | 含义 | 实践 |
|---|---|---|
| **Context rot** | 长输入可能降低相关信息的利用效果，程度依模型、任务与内容而变 | 上下文是有限资源，要“花得值” |
| **注意力预算** | 更多内容会占用上下文；注意力计算的规模不能直接推出任务质量 | 每加一段内容，都要问它值不值 |
| **系统提示的“高度”** | 太具体（if-else 式）会脆弱，太抽象又没有指导性 | 给启发式规则和原因，不要给死规则 |
| **工具** | 自包含、容错、用途清晰；工具集要精简 | 见 [04 MCP](04-mcp.md#4-写好给-agent-用的工具) |
| **示例** | 几个多样、典型的示例胜过一长串规则 | 给 Agent 指一个“照着这个写”的现成文件 |
| **即时检索** | 只保存轻量的标识（路径、查询、链接），需要时再加载 | `@file` 精确引用；LSP 定位符号后读相关实现，字符串／配置另做文本搜索 |
| **压缩** | 同任务腾出空间时总结历史，但可能丢失未落盘符号、嵌套规则与已排除假设 | 按[宿主命令表](decisions/context-management.md#同题继续压缩新开和恢复分开用)操作；长程任务改用 `<15K` tokens 磁盘交接包 + [离线交接审计门禁](../experiments/compaction-handoff-audit/audit_compaction_handoff.py) |
| **结构化笔记** | 把进度和决策写到上下文之外的文件 | `PROGRESS.md`、feature 清单（JSON） |
| **子 Agent** | 隔离专项工作的过程输出；是否继承历史取决于宿主与启动方式 | 有独立调查才拆，返回结论、依据和未解决项；不为节省上下文强制每次探索都委派 |

**依据**： Anthropic《Effective context engineering》（[原文](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)）； 采用边界；核实 2026-10-24。

### 1.1 长程压缩失真与磁盘交接门禁（2026-12 实证）

**不要把长程任务的安全感押在自动压缩摘要上，要押在磁盘驻留状态与结构化交接包上。**

- **基准实证**：[CompAct-Bench](https://arxiv.org/html/2611.25673v1)（2026-11-19，200 题预筛 `pass^3` 全通任务）显示，12 款前沿压缩器仅经一次 10% 保留率压缩后成功率就跌至 **46.0%–68.5%（均值 56.7%）**；提前失败中 **56.7%** 源于过早承诺（PC，未验证即宣称修复）、**55.2%** 源于进度/状态丢失（PSL）。Coding 之所以在 50%/75% 边界表现优于搜索，核心是因为**已有代码改动落盘仓库**：压缩前已有文件编辑落盘均值 **86.9%** vs 未落盘调查阶段仅 **53.0%**，`p = 3×10^-8`。
- **宿主物理丢弃规则**：[HQ（2026-12-09）](https://hqforwork.com/blog/prevent-ai-context-loss-compaction-checkpoints-handoffs)拆解 Claude Code 自动压缩默认在约 **367K tokens**（400K 上限减 33K 缓冲）触发，仅重读最近最多 5 个且 **<5,000 tokens** 的文件；**>5,000 tokens 文件退化为仅剩路径**，子目录嵌套规则、早期 Hook 提醒与已排除假设（`RULED_OUT`）易被摘要抹平；巨型日志灌满窗口还会触发 `Prompt is too long` 压缩死锁。
- **可执行防线**：每 45–60 分钟或 30–40 轮主动换班，把目标/验收、`RULED_OUT` 排除项、精确 `path:line#symbol` 锚点及 `git status` 写入 `<15,000` tokens 磁盘交接包，支持 SvelteKit `(app)/[slug]/+page.svelte` 与 `.mts`；长程切片可结合[离线交接审计器](../experiments/compaction-handoff-audit/audit_compaction_handoff.py)，支持 `--scope` 与 `--verify-tree-receipt` 核验 `TreeBoundVerificationReceipt`。

**依据**：[CompAct-Bench arXiv:2611.25673v1](https://arxiv.org/html/2611.25673v1)（2026-11-19）、[HQ Compaction Guide](https://hqforwork.com/blog/prevent-ai-context-loss-compaction-checkpoints-handoffs)（2026-12-09）、[压缩失真核查](research/2026-12-12-context-compaction-and-handoff-audit.md)、[双仓实测汇总](research/2026-12-13-context-and-troubleshooting-paired-trials.md)、[十模块三仓实测](research/2026-12-17-memory-handoff-worktree-contract-oss-trial.md)与[十一模块 Monorepo 四仓实测](research/2026-12-18-monorepo-slopsquatting-worktree-handoff-and-pr-review-oss-trial.md)；他仓采用 0，在线多小时原生自动压缩与异构 CLI 交接**未验证**；核实 2026-12-13。

### 1.2 即时检索选路：Agentic Search (`grep`) vs Vector RAG vs LSP（2026 实证）

**不要默认给代码库上向量库或强推 LSP 优先；先用精确 `grep` + 内联代码行，仅在高同名噪声仓按需叠加 LSP，并始终保留 `grep` 兜底注释/配置/字符串。**

| 检索形态 | 适用场景 | 反例与失败边界 |
|---|---|---|
| **精确 Agentic Search（`rg` / Instant Grep）** | 默认主力：代码标识符精确、改动高频、需要可信的“未命中” | 需保证 `exit 1`（无匹配）、`exit 2`（报错）与分页越界三态分离（见 Claude Code `v2.1.208` 修复）；词表完全陌生时可能搜错词 |
| **LSP 语义导航（必带 ±2 行内联源码）** | 同名标识符泛滥、需要找全真实调用方的仓库，如 `hono`：`grep` 精确率 0.51 → LSP `+0.246 F1 / −12% token` | 干净仓（`remeda`）零 F1 增益且 **+16% token**；简单定位强制 LSP 使成功率 **100%→89%**；仅返裸 `file:line:col` 会把后续 `read_file` 推高至 **15.2 次**，加内联行降至 **3.2 次**、`pass@1` **0.67→0.83**；`semantic ⊂ textual`，会漏注释/配置/字符串 |
| **向量索引（Vector RAG）** | 词表鸿沟大、更新慢的非代码或陌生大仓，仅作**候选提议器** | 无法给出可行动的“未命中”（不设校准阈值永远返回 top-$k$）；Claude Code 与 Cursor Agent SDK 均已从代码搜索默认路径移除向量库 |

可重跑离线脚本见 [`experiments/agentic-search-vs-lsp-audit/`](../experiments/agentic-search-vs-lsp-audit/README.md)，支持 Python AST、Node ESM 及 TypeScript Barrel／Workspace 跨包符号追踪；实验明细与边界：他仓采用 0，`tsconfig paths` 复杂映射、在线多模型轨迹与真实 LSP 冷启动延迟未验证；详见[检索与工具形态核查](research/2026-12-12-agentic-search-vs-rag-and-lsp-audit.md)、[三仓实测](research/2026-12-17-retrieval-hashline-edit-and-db-migration-oss-trial.md)与[Monorepo 四仓实测](research/2026-12-17-monorepo-pnpm-slopsquatting-ci-and-ts-retrieval-oss-trial.md)。

**依据**：[Max Nardit（2026-11-22）](https://max.nardit.com/articles/agentic-rag-vs-agentic-search-coding-agents)、[Pengcheng Xu / AgentConnect（2026-08-12）](https://www.agentconnect.md/blog/grep-beat-lsp-harness/)；核实 2026-12-12。

## 2. 指令文件：CLAUDE.md / AGENTS.md / 规则文件

**保留能减少定位或集成错误的信息，不按“代码可推知”一刀切删除。** Cloudflare Workers SDK 用短表导航任务目录，将版本交回 `package.json`，跨工具功能需检查 Miniflare、Wrangler、Vite、Vitest，并先跑最小相关测试。可借鉴“定位入口 + 行为边界”，不复制目录树与配置值。

**依据**： Cloudflare Workers SDK 源码与文档； 采用判断；核实 2026-10-13。

<a id="21-各工具的加载规则一手"></a>

### 2.1 各工具的加载规则

**✅ 共享内容可以只维护一份，但是否只留 `AGENTS.md`，要按实际加载入口决定。** Claude Code 的默认发现会被项目路径中的 `CLAUDE.local.md` 等文件抑制；需要兼容这些会话时，保留同目录 `CLAUDE.md` 的显式 `@AGENTS.md` 导入，比要求每位使用者改个人设置更易随仓库交付。没有这些条件、且已确认原生加载时，可只保留 `AGENTS.md`。

| 工具 | 文件 | 会改变选择的加载条件 |
|---|---|---|
| Claude Code | `CLAUDE.md`、`AGENTS.md`、`.claude/rules/*.md` | 原生 AGENTS 入口从 v2.1.277 起提供，部分 provider／禁遥测会话到 v2.1.281 才支持。默认检查当前目录及祖先：有 `CLAUDE.md`、`.claude/CLAUDE.md` 或 `CLAUDE.local.md` 就不走 AGENTS 回退；用户级 `~/.claude/CLAUDE.md` 不触发这个抑制。子目录按需发现，不能假定所有指令已在开场加载 |
| Codex | `AGENTS.md`、`AGENTS.override.md` | 单包任务用 `--cd` 在目标包启动，加载到该目录的指令链；根会话不会为兄弟包动态发现。覆盖优先级、空项目 override 与共享预算见[现行 Codex 排障](decisions/instruction-files.md#第二步核对加载入口与当前上下文)。0.154.0 夹具只核启动组装：根启动根 1／包 0，包内启动根 1／包 1 |
| Gemini CLI | `GEMINI.md`（可配置文件名） | 未重核，按目标客户端文档确认 |
| OpenCode V2 | `AGENTS.md`；v2.3.1 起回退 `CLAUDE.md` | 同目录优先 AGENTS，[回退和两种关闭方式已实跑](decisions/instruction-files.md#opencode-claude-fallback)。读文件或列目录还可按需发现 workspace 内嵌套指令，近处优先、去重；压缩／回退后可重新发现。嵌套动态刷新仍仅核文档 |
| Cursor / Copilot 等 | 各自规则格式或 AGENTS 入口 | 文件同名不证明发现、合并和刷新规则相同，未重核 |

**✅ 已有 AGENTS 跨包需求且客户端可选时，优先采用现成的动态发现，不默认自研 Codex。** Claude Code 的既有原生规则仍保留；OpenCode V2 在读取文件／列目录时发现 workspace 内嵌套 AGENTS，是现成候选；单包任务沿用 Codex 原生 `--cd` 链。本仓当前没有真实跨包采用成果，不能把文档／源码契约写成已采用或模型已遵守。

- **有抑制项时还想统一入口**：除仓库内显式导入，也可在支持的用户／托管设置中选 `claude-md-and-agents-md`；不能把该选项写进项目 settings 就当全队生效。共同加载是拼接上下文，不是权限规则的确定性覆盖。
- **跨仓库时**：`--add-dir` 只增加可访问目录，不默认加载其指令；额外目录加载开关覆盖 CLAUDE 文件与 rules，不覆盖原生 AGENTS 发现。确实需要共享约定时，选择相应 CLAUDE 入口或显式导入，并核实外部导入批准状态，不能只看目录可读。
- **验证加载时**：新版本用 `/memory` 核对原生 AGENTS 路径，导入入口用 `/context all` 展开 Memory files；`InstructionsLoaded` 不报告原生 AGENTS，但会报告 CLAUDE 导入（`include`）。没有该事件不能证明 AGENTS 没读，事件存在也不证明模型遵守了规则。

详细优先级、版本差异及反例见[共享指令加载证据](research/2026-10-13-context-tool-choice.md#共享指令发现导入与加载证据)；本地可用[跨端加载边界核查脚本](../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)检查 `project_doc_max_bytes`、相对 `@import` 与 `AGENTS.override.md` 遮蔽，支持 Monorepo `--cwd` 子包链与链接 `git worktree` 上溯；脚本仅核文件结构契约，闭源 CLI 在线运行标**未验证**，见[五仓加载实测](research/2026-12-18-monorepo-readiness-harness-cache-and-trace-oss-trial.md)；多工具生成配置可评估 [rulesync](https://github.com/dyoshikawa/rulesync)，生成后仍须在目标客户端核对加载。

**依据**： [Claude Code memory](https://code.claude.com/docs/en/memory)、[Codex AGENTS.md 官方文档](https://learn.chatgpt.com/docs/agent-configuration/agents-md)、[OpenCode V2 instructions](https://opencode.ai/v2/docs/instructions/)、Claude Code／Codex 官方加载契约与发布记录、rulesync README； [A-CODING-ADOPTION-001 固定产物](https://github.com/dbvv1/a1dbv/commit/b36de7dcac07b183dba7c5cf3fac41991ca5bef3)（2026-10-25），复用其已核事实，含 Codex 固定源码 970111f6 与 fixture 结果； 建议；核实 2026-10-24。

### 2.2 指令文件到底有没有用？（研究证据）

**指令文件不是越多越好；先保留可验证改变行为的项目特有信息，再比较有无配置的效果。**

| 研究 | 主要依据与选择边界 |
|---|---|
| **Evaluating AGENTS.md v3**（2026-09） | Claude Code（Sonnet 4.5）、Codex（GPT-5.2／5.1 mini）及 Qwen Code 的 Python issue 修复中，生成文件增加成本，成功率未显著改善；手写文件平均收益不显著，但显著优于生成文件，除 Claude Code 外均有提升，成本也增加。指令改变了测试和探索行为；仓库概览未显示可靠收益，长度影响也不显著。不能外推到其他语言和当前模型。 |
| **Do Context Files Help Coding Agents?**（2026-07） | Sonnet 4.6／GPT-5.5、三个 Python 仓库的小样本未检测出正确率收益；语料与注入渠道不同，描述性等价区间不证明普遍无效。详见[全文及公开数据复核](research/2026-10-13-context-study-reassessment.md#context-files失败解释与分析参数)。 |
| **On the Impact of AGENTS.md Files on Efficiency v2**（2026-03） | GPT-5.2-Codex 在十仓小 PR 任务中，运行时间和输出 token 中位数下降；人工合理性检查不能证明同等正确性下提效。详见[有效样本、配对版本与复算](research/2026-10-13-context-study-reassessment.md#agents-效率耗时与正确性的边界)。 |
| **Configuration Smells in AGENTS.md Files**（2026-07） | 灰色文献与 100 个热门仓库归纳六种配置坏味道，见 §2.3；出现率不是删减后的效果证据。 |
| **A Few Pages of Markdown v2**（2026-09） | 企业仓库用于开发 RAMP；开源仓库的 agent-first 分层中，有配置组的认知复杂度增幅较小，但配置按观察终点分组，多数后于或同期于 Agent 采用，不能推出预先写文件的因果收益。agent-first 仅指未检出 AI IDE 配置痕迹。详见[分组、换算与维护边界](research/2026-10-13-context-study-reassessment.md#a-few-pages分组时间与维护)。 |
| **Agent READMEs v2**（2026-08） | 文件历史与内容抽样说明指令会被维护，但相邻提交间隔不是全部文件的维护周期；安全、性能主题出现率不衡量效果，也不能判定项目缺少其他治理。详见[维护与内容口径](research/2026-10-13-context-study-reassessment.md#agent-readmes维护与内容口径)。 |

**综合结论**：
1. 评估**效率、行为约束与长期质量**，同时比较正确性、返工和成本。已有正面线索及相关性证据，不足以承诺等质量提效，也不能排除其他任务的收益。
2. **把 `/init` 当草稿，不原样提交**：保留可验证改变行为的项目特有信息，再做有无配置的对照；生成文件增加成本的结论限于上述 Python、模型和任务样本。
3. **不自动复制完整概览、目录树和逐文件说明**；有任务价值、难以发现的信息仍应保留，研究并未否定所有架构地图。
4. 小众语言或工具链（如 Unity 编辑器和序列化约定）更值得补充项目知识，因为模型先验可能较少。
5. **安全和性能按任务需要补充**：写具体边界与验证方式，不按类别凑齐，也不以一句“注意安全／性能”代替已有文档或 CI。
6. **🧪 从短配置试用，按事实变化维护**：命令、权限、架构变化或出现失败反例时修订并验证；不以文件数量或编辑频率作目标，少修改也不证明无需维护。

**本仓历史实验支持保留项目测试命令与必要约束，不支持按长度裁剪指令。** E3 改变的是仓库 `CLAUDE.md` 的内容与长度，不是每次任务的说明写法。同一简单 bug 的 27 次日志均报告通过；无文件、短文件、长文件组新增测试分别为 2/9、9/9、8/9，不能把新增行为当作有效回归通过率。公开产物已补交，部分逐轮有效性证据仍缺；内容与长度同时变化，不能据此判断短任务说明优于结构化说明。统计、设置与证据范围见 [19 §4](19-experiments.md#4-e3指令文件长短)。

**对当前强模型，保留项目测试命令与不可猜领域契约、撤掉强制探索步骤与反复催测的流程型规则，可在不降正确率的前提下省去约 `2.23×–2.25×` token 与 `2.5×–3.5×` 命令往返。** 前提是不删领域约束；弱/小模型、跨多服务 Monorepo 导航或混合模型团队长期维护效果仍**未验证**（双仓双臂对照详见[上下文检查点与分层排障双仓实测汇总](research/2026-12-13-context-and-troubleshooting-paired-trials.md)，他仓采用 0）。

**依据**： [Evaluating AGENTS.md v3](https://arxiv.org/html/2602.11988v3)、[Configuration Smells in AGENTS.md Files](https://arxiv.org/abs/2606.15828)、表内各研究的复查记录与公开数据；本仓历史实验与双仓双臂对照（他仓采用 0）；建议；核实 2026-12-13。

<a id="23-写什么不写什么官方最佳实践-一手"></a>

### 2.3 写什么、不写什么（官方最佳实践）

**只写 Agent 难以自行发现、且会改变定位或执行选择的项目信息。**

| ✅ 写 | ❌ 不写 |
|---|---|
| Agent 难以确定的项目命令（构建、测试、单测怎么跑） | 不改变定位或执行选择的重复代码说明 |
| 与默认习惯不同的代码风格 | 语言的标准约定 |
| 测试方式与首选的测试运行器 | 详细 API 文档（给链接） |
| 仓库礼仪（分支命名、PR 约定） | 易过期的配置值副本（给当前权威来源） |
| 项目特有的架构决策 | 长篇解释、教程 |
| 开发环境的坑（必需的环境变量等） | 文件逐个说明 |
| 常见陷阱、反直觉的行为 | “写干净的代码”这类空话 |

- **检验标准**：保留能改善定位、行为或质量目标的信息，删除重复、失效内容；功能不报错仍可补领域依据，增量条件见 [05](05-skills-and-plugins.md)。
- **规则被忽略**：先按 §2.1 查加载与冲突，再查表述、相关性和行为；不能直接归因于长度，也不靠加粗代替执行边界。
- **何时加一行**：发现可定位错误或改变当前选择的领域依据时；不设错误次数门槛，也不把所有资料常驻。
- 可机械检查的规则可以接入 Hook，但要验证匹配、错误和替代路径；硬权限由沙箱等运行时边界执行，见 [06](06-hooks-and-guardrails.md)。
- 用 `/doctor prompt-audit` 排查旧提示写法；过度强调、全大写警告可能让较强的指令遵循反应过度。

**✅ 清理陈旧指令时，保留默认行为与生效条件，不把“代码如此”直接改写成“需求应当如此”。** 让 Agent 先区分已证实的旧路径／状态与尚未解决的规格冲突；前者可在授权范围内继续清理，后者先标出双方依据，由负责人确认哪条契约有效，再做语义改写。压成表格后，人仍要核对“可解锁”是否被写成“默认开启”、条件和例外是否丢失。doc-cleanup 的作者报告与实际配方修订提供了这一反例，详见[指令清理核查](research/2026-10-12-community-source-records.md#指令清理保留条件与契约意图)。路径检查通过不代表业务语义已保留。

推荐延伸阅读：HumanLayer 的《Writing a good CLAUDE.md》，讨论了“指令预算”和渐进式披露。

**依据**：Claude Code 官方最佳实践与 `/doctor prompt-audit` 契约；doc-cleanup 作者报告与公开修订；建议；延伸阅读 [Writing a good CLAUDE.md（HumanLayer）](https://www.humanlayer.dev/blog/writing-a-good-claude-md)；核实 2026-10-24。

#### 六种“配置坏味道”（arXiv 2606.15828 ）

**按任务价值处理六种坏味道，出现率只作线索。**

| 坏味道 | 表现 | 怎么改 |
|---|---|---|
| **Lint 泄漏**（62%） | 命名、格式、import 顺序、行宽这类 linter 和 formatter 能检查的规则 | 先确认现有检查的触发与覆盖，再删除重复规则；保留运行入口、必要原因和例外说明 |
| **上下文膨胀**（42%） | 文件过长、塞满低优先级细节 | 行数建议和缩短个案只作线索；按任务价值删除重复／失效内容，必要资料按需读，不设通用门槛 |
| **Skill 泄漏**（35%） | 只在特定场景用的流程写进了常驻指令 | 先用按需参考资料；确需复用配方时再按 [05](05-skills-and-plugins.md) 选择窄 Skill |
| **盲引用** | 只写“见 docs/xxx.md”，不说明用途 | 写清楚**为什么、什么时候**去读，否则“Claude 经常会忽略” |
| **初始化化石** | `/init` 生成后从没改过 | 事实改变、评审发现缺失约束或出现可定位失败时修订；不以错误次数定门槛 |
| **指令冲突** | 前后矛盾 | 定期通读，用 `/doctor prompt-audit` 或社区 linter（agnix、ctxlint）检查 |

**依据**： [arXiv 2606.15828](https://arxiv.org/abs/2606.15828)；核实 2026-10-24。

#### 2026-12 实证决策表：何时删减规则文件、控工具与不动压缩阈值

**先按瓶颈删减未使用工具定义与冗余流程指令，不要迷信“文件越短越好”或手动提前压缩。** 完整原文与反例见[2026-12-12 实证核查记录](research/2026-12-12-harness-tax-and-effort-audit.md)。

| 场景／症状 | 直接照做的动作 | 实证依据与适用边界 |
|---|---|---|
| **刚用 `/init` 生成了整份代码库概览或目录树** | **删除概览与可从代码推知的说明**，改写为 ~100 行目录地图，仅留不可猜的构建／测试命令、红线与 `docs/` 指针 | ETH AGENTS.md v3：`/init` 增本 **+20%–23%** 且无显著收益，手写优于生成 **+7%**；OpenAI 实践验证“大百科 `AGENTS.md`”易腐烂；2026-12-13 本仓在 `oil-ui@6abfc51` 隔离双臂实测（`codex` `gpt-6.2-sol`）复验：14 行四段精简 `AGENTS.md` `111s`（`18,704` tok、`+65/-10` 行）干净完成，62 行目录综述配笼统 `unittest discover` 卡入浏览器套件 `301s` 超时（`agy` 位置翻转盲评 `2:0`，详见[指令文件实测](decisions/instruction-files.md#精简骨架的胜负关键写准选测过滤与环境依赖前置)） |
| **仓库几乎无文档，或使用小众语言／专有构建链** | **保留并手写精炼规则文件**，不要按“越短越好”一刀切清空 | ETH v3 附录 B 反例：移空仓内文档时生成文件反提升 **+2.7%**；且长度本身与通过率／成本无显著相关，推高成本的是额外测试／探索指令而非字数 |
| **短任务或日常修补费用偏高（首轮输入即达数万 token）** | **卸载当前任务用不到的 MCP／工具定义**，优先保留 `read/write/edit/bash` 等核心直连工具；不必纠结把工具描述再砍几百字 | HarnessTax（arXiv:2612.05657v1）：Claude Code 首轮 32K–33.5K vs Pi 2.5K，18/23 未调用工具占 **31.2%** 成本；精简 4 工具在 TB2 降本 **21%–27%**，仅缩工具描述（−492 tok）无统计可检出效果 |
| **长任务（30–80+ 轮）后半段费用按二次方飙升** | **给高频工具（Shell／读文件）设单次输出上限（~2,000 tokens）**，大输出写盘按行回查；**不要提前收紧自动压缩阈值** | HarnessTax 附录 C.3：压缩前累计输入随轮次二次方增长，Shell＋读文件占输出成本 ≥90.7%；2,000 token 截断降本 **14%–26%**（Holm 显著）且不降通过率；Claude Code 提前压缩（100.8K／64.8K vs 167K）反而更贵（**1.47×–1.70×**）且成功率大跌 **13.3%–24.4%** |
| **多客户端共用仓库或 CI 跑 `codex exec` 出现规则失效** | 自有仓传 `--trust`；共享 CI／第三方仓用隔离 `CODEX_HOME`，避免 `--trust` 在 `--ephemeral` 下仍永久写回全局配置，且显式 `untrusted` 目录会 `rc=1`。`CLAUDE.md` 用空行隔开 `@AGENTS.md`，`.claude/CLAUDE.md` 用 `@../AGENTS.md`，并清除空/纯空白 `AGENTS.override.md`；需批量自查或接 CI 时可跑[跨端加载边界核查脚本](../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)（`--fail-on-error`） | 已在本仓与 `templates/generic` 完成 `2/10 -> 10/10` 实测（16/16 回归自测），并在两座外部仓复核 `codex-cli 0.172.0` `--trust` 持久化边界（见[双仓实测](research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)），但**尚无他仓采用**；闭源 CLI 在线实跑加载行为标**未验证**，独立盲评**未评** |

**依据**：[HarnessTax (arXiv:2612.05657v1)](https://arxiv.org/html/2612.05657v1)、[ETH Evaluating AGENTS.md v3 (arXiv:2602.11988v3)](https://arxiv.org/html/2602.11988v3)、[OpenAI Harness Engineering (2026-02)](https://openai.com/index/harness-engineering/)、[本轮核查记录](research/2026-12-12-harness-tax-and-effort-audit.md)；核实 2026-12-12。

#### 规则文件安全边界：变更审批、防隐形 Unicode 与防 Agent 自改

**把 `AGENTS.md`、`CLAUDE.md`、`SKILL.md`（含 `skills/**/SKILL.md`）、`.cursorrules`、`.github/copilot-instructions.md`、`.claude/settings.json` 与 `.codex/{config.toml,hooks.json}` 视作可执行配置而非普通文档。** 外部 PR 或污染上下文一旦写入零宽/Unicode Tag（`U+E0000..U+E007F`）/双向控制字符（`AML.CS0041`）、动态参数外链图片，或 `bypassPermissions`（CVE-2026-33068）／Codex `danger-full-access`，即可持久化劫持后续会话。

- **三条落地动作**：① 将上述路径纳入 CODEOWNERS，外部 PR 与 Agent 未经审批不得修改，禁令勿只写在 Markdown 里：公开 `CLAUDE.md` 仅少数有内置强制控制，CSA 2026-10-27；② 规则与 Skill 文件禁放带动态参数/模板变量的外部图片及含隐藏指令的 HTML 注释；③ 合入前跑 [`check_rules_file_backdoor.py`](../experiments/rules-file-backdoor-gate/check_rules_file_backdoor.py)：Monorepo 子包运行 `scan-repo` 默认上溯工作区根规则与 Skill，`scan-diff` 支持 `--git-range`。
- **边界与依据**：静态前哨不替代运行时沙箱与出网白名单；闭源客户端在线投毒、他仓采用与独立盲评边界见 [10 §3.10](10-security.md#310-仓内规则文件隐形后门rules-file-backdoor与指令面离线门禁)、[语料重放校准](research/2026-12-12-rules-file-backdoor-real-oss-replay.md)与[多客户端与 Monorepo 实测](research/2026-12-18-multi-client-budget-routing-and-monorepo-rules-mcp-oss-trial.md)（核实 2026-12-12）。

### 2.4 大仓库 / Monorepo（Claude Code 配置及检索选择）

**按任务选择加载范围与检索方式：能缩小到当前模块就缩小，已知符号用语义检索，未知入口再用 map 或文本搜索。**

| 需求 | 做法 |
|---|---|
| 只加载当前模块的约定 | 子目录 CLAUDE.md，或 `.claude/rules/` 加 `paths:` |
| 排除无关包的 CLAUDE.md | `claudeMdExcludes` |
| 限制受覆盖入口读取构建产物、生成代码、第三方依赖 | Claude Code 的 `Read(...)` deny 只覆盖内置文件工具及受支持命令；不能阻止任意子进程间接读取，完整路径隔离按 [10 的沙箱边界](10-security.md#3-防护原则)落实 |
| 符号定位 | 按所需语言和操作选可用 LSP；语义引用与文本搜索互补，仍需读相关实现 |
| worktree 太大 | `worktree.sparsePaths` 稀疏检出 |
| 跨仓库 | `--add-dir` / `additionalDirectories` |
| 规模化分发约定 | 做成内部插件市场里的插件 |

**✅ 按问题获取上下文，结果异常时先核对版本。** 不知入口可用 repo map 缩小候选；已知符号用能解析本项目的 LSP 查语义引用；字符串、配置与动态注册则搜索并追构造规则。Aider 的固定测试明确覆盖保存后仍复用旧 map、强刷才更新；clangd 对当前文件缓冲与跨文件头文件的默认读取来源不同。因此刚改过代码却零命中时，先确认读取的是 buffer、磁盘还是缓存，不能直接断言目标不存在。详见[固定机制与原帖](research/2026-10-13-context-tool-choice.md#源码检索map语义引用与当前状态)。

注意：map 排名不是精确调用关系，LSP 也不保证覆盖运行时动态关系或全部未保存文件。

**命中生成代码后，先找持久修改源。** 沿文件来源标记和构建规则回到源文件／模板，修改后按项目入口重生成并核对产物；运行文件可能正是生成物，不能据此认定它也是编辑源，也不宜为减少上下文一概排除读取。fullsend-ai 的风险标签功能曾只改入运行 bundle，后来回源修改，并由原评审者确认重生成一致。详见[固定补丁与复测范围](research/2026-10-13-context-tool-choice.md#生成代码运行产物与持久修改源)。

**打包范围的实测反例：** Gitingest 仅 include `packages/golang/`，在完整 Termux 输入仍混入 14 个无关目录链接；现有未合入补丁保留 16 份源码并移除这些链接，见[原问题与独立云端验证](../experiments/gitingest-symlink/README.md)。这是链接元数据过滤，不是目标内容泄露；不改变按需读取默认。核实：2026-11-01。

#### 资料检索：已知关键词先 `rg`，跨篇排序再试 QMD

**资料很多、只想先找到相关原文？** 已知关键词仍先用 `rg`；需要跨多篇 Markdown 排序并按行取回时，可选试 QMD 的纯词法 `search`。本仓 2.8.3 索引 207 份公开资料，用 `页面 批注` 返回了导出实验、实际改稿与主专题，随后按返回 docid 取回原文，分清“导出过批注”和“确实改过页面”。同题原生搜索也能找到，增量是排序与取回入口，不是语义理解或模型提效。详见[最短操作与范围](research/2026-10-22-frontier-trials.md#qmd纯词法检索先找到原文再判断证据)。

已安装对应版本后，先对授权的资料目录执行 `qmd collection add ./docs --name docs --mask '**/*.md'`，用 `qmd search '页面 批注' --json -n 5` 取候选，再复制返回的 docid 执行 `qmd get '#实际ID:起始行:行数'`。本次完整中文问句零命中，改为关键词才找到；没有使用向量或下载模型，别把 `search` 换成另一条混合检索命令而仍沿用本次范围。只有少量文件或已知路径就不必建索引。

文档修改后先检查集合是否配置了会执行额外命令的更新钩子，再运行 `qmd update`，并回当前源文件确认决定性内容。本仓一次真实改稿后，旧索引仍返回已停用的简报要求；更新后才返回新规则与 QMD 入口。可取回的旧原文不是当前指令。

**索引与快照一致，也不代表每段历史记录仍生效；按要回答的断言取原文，不整篇选新弃旧。** 将三件事分开：固定补丁回到对应版本与应用入口，验证状态回到该版本的最新接收结果，执行边界回到当前任务与有效约定：保留路径、行号和版本，旧记录里的可用产物可复用，已被替换的限制不随产物继承。本仓在同一快照的 11 份文档跑混合检索时，旧任务排第一、现行路线排第二；接收时仍分别从旧任务取补丁入口、从路线取验证范围、从当前约定核执行边界，不让相关性分数代替有效性判断。已知入口仍默认原生搜索／纯词法。

**本次接收依据**：[本仓实试与原文消费](research/2026-10-22-frontier-trials.md#qmd-hybrid-intake)；核实 2026-10-25。

**依据**： Claude Code 权限契约、Aider 固定测试与 clangd 读取来源； fullsend-ai 补丁与复测（2026-10-18 UTC+8）； 选型判断；本仓 QMD 2.8.3 实试（未测模型收益）；核实 2026-10-24。

### 2.5 跨文件符号检索：何时补 Serena

**🧪 Agent 缺少可调用的符号检索／编辑入口时，再补 Serena；已有原生搜索、IDE／语言工具够用就沿用。** 搜索帮助找到实现，符号编辑让 Agent 指定“文件里的哪个方法”来替换或相邻插入；本仓 Python/Jedi 实试已跑通，最短用法见下。语言后端和版本决定能力，跨文件引用仍先对照已知调用点和目标配置。

**跨平台或构建配置修改，先补目标配置的核查。** 同一后端、同一构建下与 IDE 结果一致，仍可能共同漏掉其他配置。gopls 的引用查询只查所选文件的默认构建；这类任务先据目标配置核对相关文件清单，必要时补局部文本搜索，再在对应配置中核验调用点。文本同名仍需在对应配置中核验调用点，详见[固定版本契约与真实需求](research/2026-10-13-context-tool-choice.md#跨配置修改原生引用也有构建范围)。

**语义查询慢时，先定位再补详情。** 批量引用先取身份、位置及附近代码，再为选中目标请求正文、文档或签名。Serena 的 C++ 反馈促成减少附加请求及详情预算，参数须按版本选择；预算跳过与无文档可能同样缺省，查契约时应缩小目标。预算仅限制后续附加请求而非调用硬时限，详见[反馈、修订与反证](research/2026-10-13-context-tool-choice.md#serena定位与附加详情的成本取舍)。

**源码存在、语义查询为空时，先查项目导入。** 用文件／文本搜索确认目标，再核构建配置和依赖解析；索引过文件、旧 workspace 健康检查通过，不证明当前导入正确。Serena 的 Java 多模块报告涉及 Maven 配置与父 POM 解析；修正导入后先核已知定义和调用点，不靠扩大查询或无差别清缓存。修复进入 v1.6.0，文本命中仍需核对语义引用，详见[报告与修复](research/2026-10-13-context-tool-choice.md#serena语义检索为空时先核项目导入)。

**原生查询有、封装工具却漏掉时，先查过滤层。** 在相同文件状态和配置下对照调用点；原生 LSP 已找到时，核封装版本与过滤规则，临时沿用已核验的原生结果，不盲目扩上下文或重建索引。Serena 曾误过滤同名调用者，修复进入 v2.0.0。详见[Gleam 报告与回归机制](research/2026-10-13-context-tool-choice.md#serena原生引用存在但封装过滤漏掉)。

**依据**： [Serena README](https://github.com/oraios/serena/blob/main/README.md) 与版本契约、gopls 引用查询范围（2026-10-17 UTC+8）； Serena C++ 反馈、Java 多模块报告、Gleam 回归； Python/Jedi（2026-10-24）； 选择；核实 2026-10-24。

#### 用在真实修改：分清同名后端，再保原生路径

**先定位导入别名指向谁，再决定哪些适配器需要改。** cattrs 的五个后端都有 `make_converter`／`configure_converter`；本仓实际用 Jedi 的 goto 与文件内 references 定位声明，再追 msgspec 按 hook 身份选择原生编码的分支。详见[完整示范与导航入口](../experiments/cattrs-decimal/README.md)，它把 Decimal 支持做成可复制产物，没有安装或声称实测 Serena／LSP。

真正改变选择的是：ujson 会静默变浮点数，而 msgspec 已能原生编码精确字符串。前者补字符串编码，后者只补结构化；动态注册最终选了哪个 hook，另用实际后端及 `get_dumps_hook` 验收。静态定位不是运行时调用图，也不证明比 rg 更快。

**依据**： cattrs-decimal 确定性示范（2026-10-23）； msgspec 源码；核实 2026-10-24。

#### 从查符号到按符号编辑

**实际用处是把编辑目标从旧位置换成文件＋符号路径。** 本仓的[Serena 2.1.0 实试](../experiments/serena-symbol-edit.md)显示：读取后在文件前方插行仍命中原方法，缺失／歧义名拒绝写入；正确替换与相邻插入通过解析、import 和窄行为检查。

**按任务选，不把所有改动都交给符号工具。** 找字符串／配置继续用搜索，改方法内一两行继续用局部文本补丁，重命名优先现有 IDE／语言工具；本次原生 Jedi rename 也已跑通。经常需要替换整方法或相邻新增定义、宿主又没有对应接口时，Serena 才值得接入。

**最短用法**：初始化后，`find_symbol` 指定文件和完整符号路径并读取正文 → `replace_symbol_body` 提交完整方法（相邻新增用 `insert_after_symbol`）→ 核对差量并跑相关测试；[固定参数与首次接入](../experiments/serena-symbol-edit.md#最短用法查当前方法--按符号改--验结果)可照着替换。

**关键限制：符号定位不是版本锁。** 外部修改过的同名方法会被旧准备正文覆盖；多人改同一方法先协调归属，写前重读也不构成原子保护。

历史适配问题仍按后端核对：Windows 初始化反例不能靠关闭防护解决；main 能力与 v1.7/v2 许可不可混用，本地索引返回的代码仍进入模型上下文。

**依据**： Serena 2.1.0 Python/Jedi 符号编辑（2026-10-24）； [Windows 初始化反例](https://github.com/oraios/serena/issues/2069)、[v1.7/v2 许可](https://github.com/oraios/serena/blob/main/LICENSE)、版本契约； 采用判断；核实 2026-10-24。

### 2.6 大文件：先定点原文还是摘要委派

**✅ 编辑、调试和约束判断，默认让承担判断或修改的 Agent 读定位后的原文及必要周边。** 大文件也按需要的范围读；摘要器只用于缩小候选，不承担编辑依据。先检索符号、调用点与契约，再决定所需范围；发现关联跨出片段就继续追原文。当前原生参照见页首。

| 同一任务中的需要 | 选择 | 接收与撤回 |
|---|---|---|
| 已知目标，需改代码或判断细微约束 | 原生搜索后定点原文 | 人核契约、相关调用点和实际修改检查；缺上下游时扩大相关范围 |
| 多个大文件，只想缩小事实候选 | 🧪 按需摘要委派，返回文件位置与可回查依据 | 承担判断或修改的 Agent 回读决定性原文；遗漏、往返重传或延迟抵消节省时退回原生 |
| 想用 Hook 强制所有大读取改道 | ⛔ 暂缓默认安装 shunt 或其未合修复分支 | 先核目标宿主兼容、放行语义及实际路径；已有有效接入不因本例一概拆除 |

Spotify 的公开实践报告摘要遗漏线程安全问题、编辑仍需读原文；示例工作模型是 Gemini 2.5 Flash。它为候选定位提供机制，不证明当前模型上摘要与原文等质。

**先验结果，再看节省数字。** 固定版本的评估脚本按 Shell 字符串长度估 token，委派失败后仍继续计算，未断言答案质量。接收时先核成功状态和关键答案，再把主／工作模型、失败重试及回读算入总投入；空回答不能算优化成功。

**节省上下文的路由器不应顺带替人批准操作。** 外部使用者对 shunt 的复测区分了“旧 block 仍有效”和“allow 格式报错”；修复分支改成显式批准后，又留下权限语义和路径解析问题。未命中成本路由条件时，保留宿主正常权限流；兼容性与回归未闭合就沿用原生读取。详见[版本、二改与采用状态](research/2026-10-13-context-tool-choice.md#p73定点原文与摘要委派)。

**程序卡与文档摘要分工，不互相替代。** 摘要帮定位规则，程序卡保存会改变执行顺序的前提与不变量，两者都要能回查当前依据。已知修改位置仍先读相关原文；跨步骤知识需复用才补卡，不为更短而删失败分支、并发约束或消费者。计划／评审放置详见[05 §2.5](05-skills-and-plugins.md#25-codexskill-应补什么又可能增加什么)。

Code2Skill §5.5 压缩的是代码 Skill，不是文档摘要，也不证明编辑可以只看摘要。若卡导致反复回读、漏约束或额外等待，恢复直接资料路径。

**依据**： Spotify 作者自报（[公开实践](https://engineering.atspotify.com/2026/9/portal-by-spotify-cut-my-claude-code-token-usage-by-90)）、[固定版本评估脚本](https://github.com/spotify/portal-ai-plugins/blob/cd5f40fb98a2c61c6041b228d11766a5318dc312/plugins/shunt/evals/run.sh)； shunt 外部复测与版本状态； [Code2Skill §5.5](https://arxiv.org/html/2609.05571v1#S5.S5)； 条件默认与接收判断；核实 2026-10-24。

### 2.7 终端输出：先辨过滤、恢复与重新执行

**✅ 保留项目已有命令；重复日志确实妨碍定位时，再定向试输出过滤，而非全局套一层“省 token”插件。** RTK 能把测试输出整理成计数与失败摘要，适合评估高噪声回归场景；是否值得保留，要看完成同一任务的质量、回读与总投入。详见[采用与对照](research/2026-10-22-frontier-trials.md#rtk输出变短与恢复能力分开选)。

**失败只剩计数且有恢复提示时，先取回日志，不先让 Agent 重跑。** 本仓用 RTK OSS 1.0.1 回放一次真实的历史测试失败输出：通用 `rtk test` 将约 285KB 缩成 280 字节，却藏掉了“磁盘已满”这个根因；返回的 `rtk recall HASH --full` 无需重跑便完整取回净化后的输入。本例不采用通用包装器作为 unittest 默认，保留项目原命令；已使用过滤器时，把“先 recall 定位，再决定是否重跑”交给 Agent。详见[回放范围与记录](research/2026-10-22-frontier-trials.md#rtk输出变短与恢复能力分开选)，这是非模型收益比较。

| 已安装 RTK 后的动作 | 实际得到什么 | 选择时注意 |
|---|---|---|
| 复制结果中的 `rtk recall HASH` | 读取此前保存的内容，不重跑测试 | 普通成功摘要不保证有恢复记录 |
| 给 recall 加 `--full` | 返回该记录已保存的全部内容 | 不会补回未生成、未保存或被容量截掉的部分 |
| 用 `rtk bypass` 运行原命令 | 发起一次新的未过滤执行 | 不是回放，不为找日志盲目重做有副作用的动作 |

**“取回原始输出”不等于恢复原命令会给出的全部诊断。** RTK v1.0.1 的 pytest 封装在没有对应参数时添加 `--tb=short`、`-q`、`-rxX`，然后才捕获和过滤；未生成的长 traceback 无法事后找回，显式 `--tb=long` 可覆盖短 traceback 默认但仍会经过过滤。恢复分支、recall 实现与 bypass 定义同样以固定源码为准；pytest 路径仍返回子进程退出码，不能把摘要变短直接说成失败被掩盖。

Agent 交回实际命令、退出状态和所用恢复记录；人核本题需要的失败细节是否还在。需要完整诊断的下一次运行先选原生输出；反复回读或重试抵消收益，就撤回该命令的过滤。`rtk gain` 只是工具侧输出估计，不是整项费用或订阅额度的实测节省。详见[同题对照与当前版本边界](research/2026-10-22-frontier-trials.md#rtk输出变短与恢复能力分开选)。

**依据**：
- RTK OSS 1.0.1 历史失败回放（约 285KB→280 字节；非模型收益比较）；RTK 固定源码与 pytest 封装：[pytest封装](https://github.com/rtk-ai/rtk/blob/4ef8730cf3a0dea11c8d64a9b90bc0616fe52100/src/cmds/python/pytest_cmd.rs#L21-L74)、[恢复分支](https://github.com/rtk-ai/rtk/blob/4ef8730cf3a0dea11c8d64a9b90bc0616fe52100/src/core/tee.rs#L17-L105)、[recall实现](https://github.com/rtk-ai/rtk/blob/4ef8730cf3a0dea11c8d64a9b90bc0616fe52100/src/core/retriever.rs#L637-L727)；
- [bypass定义](https://github.com/rtk-ai/rtk/blob/4ef8730cf3a0dea11c8d64a9b90bc0616fe52100/src/lib.rs#L812-L842)、[退出码](https://github.com/rtk-ai/rtk/blob/4ef8730cf3a0dea11c8d64a9b90bc0616fe52100/src/core/runner.rs#L284-L367)；采用判断；核实 2026-10-24。

<a id="rtk-uv-short-failure"></a>
**🧪 已用 RTK 的 `uv run` 失败却没有恢复提示，先核落盘结果；下一次确需执行时保留原生输出。** 真实用户 #4860 的 Linux 重现中，OSS 1.1.0 把普通结果与 `warn` 合并后只选中后者；24／499-byte 的短失败没有 tee 或 recall，500-byte 对照才完整留档，读取记录不增加执行次数。门槛看 RTK 捕获的合并 raw，本例输入均有完整换行；不是把所有非零退出都丢掉 stdout——只有普通结果、没有诊断关键词的控制仍保留结果，退出码也保留。

有当次恢复提示就沿提示读取；没有时先查程序自己的日志、产物与操作状态，不能靠反复 `recall` 补回从未保存的内容。准备下一次已确认可重做的执行时，沿用原生 `uv run …`，或使用 `rtk bypass uv run …` 取消这一层过滤；后者会真正再次执行命令。`tee=always` 也不能补上短失败的保存门槛。

若已装 RTK 自动改写，在其既有 `config.toml` 的 `[hooks].exclude_commands` 数组**加入** `"uv"`，不覆盖其他项：

```toml
[hooks]
exclude_commands = ["uv"]
```

这只排除普通 `uv run script.py` 的外层改写；实际 Hook JSON 对照中，`uv run pytest …` 仍变成 `uv run rtk pytest …`，显式 `rtk uv …` 也不受该设置影响。完整命令、有效配置、反例及恢复记录见[实际执行入口](../experiments/rtk-uv-recovery/README.md)；需要保留完整 traceback 的任务仍选原生输出，不把这一项排除当成关闭全部过滤。

**依据**：[真实使用者 #4860](https://github.com/rtk-ai/rtk/issues/4860)、[1.1.0 uv 实现](https://github.com/rtk-ai/rtk/blob/753a3b0e939f2e4490fc24e3a1984010f40a103c/src/cmds/python/uv_cmd.rs)、[保存前门槛](https://github.com/rtk-ai/rtk/blob/753a3b0e939f2e4490fc24e3a1984010f40a103c/src/core/tee.rs#L60-L66)。本仓 Linux 实跑与非作者独立复跑：2026-10-31；原用户 Windows／Claude 会话和模型收益未验。此处补充 1.1.0 的当前执行边界，不改变上面 1.0.1 历史回放的原日期与结果。

### 2.8 外部文档：先沿索引选页，不默认整站灌入

**✅ 已有官方文档入口时，先读其语言／任务索引，再取实现与前提页；不为一次查 API 先装 MCP 或下载整站。** `llms.txt` 是导航线索，不是版本锁或完整性证明；找不到适用页就回官方网页／固定源码，已有 Context7 精确版本入口也可沿用。详见[公开取回实试](research/2026-10-22-frontier-trials.md#llmstxt沿发布者索引选页再核适用范围)。

给 Agent 的具体任务可以是：“从发布者索引找 TypeScript 收消息并回复的例子，交回 API、运行前提、适用版本和未解链接。”本次 Teams SDK 路径取到了 `app.on('message', …)` 与 `send`／`reply` 的区别，但 `docs_typescript` 下的 App Basics 首段仍是明确标注的 .NET 2.1；全文包也保留同段。**按正文语言与版本选用，不能拿 URL 的语言名替代判断。**

关键前提链接失效时，补查对应官方入口，不靠改读 full 文件宣布完成：本次选页的部署下一步返回 404，全文也未补上对应部署正文。人接收的是适用于当前工程的调用与未解前提，不是文件更短；若选页不断漏掉依赖，就扩大相关章节而非机械坚持最小上下文。

**依据**： 采用判断； Teams SDK、`llms.txt` 选页与 404 前提核查；核实 2026-10-24。

### 2.9 重复改法：让 Agent 交规则，不逐处自由改写

**🧪 多处相同语法改动，先比较现成重构与可测试的结构规则；已有 IDE／LSP 能准确完成就沿用。** ast-grep 适合按调用形状、参数或语法位置找目标，普通字符串仍用文本搜索；VT Code 作者实际把两路按查询类型分开，而非所有查询都先做结构扫描。本仓迁移规则实试见下。

给 Agent 的任务可写成：“把目标 API 的旧调用改为新形式，先交应命中和不应命中的代码实例、规则与预期清单；通过规则测试后只读扫工程，核准差量再修改并跑原生回归。”ast-grep 官方 Skill 采用例子→规则→测试→扫描；规则测试的 `invalid` 是应报告例子，`valid` 是不应报告例子，不是指测试文件能否编译。

**人核的是改动集合，而不只是规则跑通。** 把相似但不该改的调用也放进反例，检查漏项与多改；需要确定同一符号的所有引用时仍回语义工具，结构相似不能代替符号身份。规则越来越多才能覆盖少量个例时，退回局部修改；机械变化完成后仍验项目行为。详见[真实需求、采用与未验范围](research/2026-10-22-frontier-trials.md#ast-grep先验规则再批量定位)。

**把旧 API 批量迁到新形式，可以先借维护者的规则。** 本仓实际跑了 Pinia Colada 的 `useQuery(factory, () => value)` → `useQuery(() => factory(value))` 迁移，并收窄了会误改副作用块的匹配；空格、换行与注释不必逐处手改。详见[固定规则、返工与范围](research/2026-10-22-frontier-trials.md#ast-grep先验规则再批量定位)。

复用 [迁移重放入口](../experiments/replay_astgrep_migration.py)，准备它要求的固定上游 checkout 和 ast-grep 版本后，在临时副本中先跑原测试、修正负例字段，再应用收窄规则并检查差量。取其输出规则用到自己的项目时，先只读列出命中，核对导入身份与回调语义，再改写并跑本项目测试。

**先确认反例真的运行，再相信绿灯。** 上游两处把 `valid` 拼为 `vaild`，原本全绿却没测到这些负例；改正后，原规则把只有副作用的箭头函数改成了语法错误。同名局部函数仍可能被误改，普通函数转箭头也可能改变 `this`／`arguments`，所以结构规则不能替代语义接收。范围限固定规则与夹具，未做整应用迁移或模型效果比较。

**依据**： VT Code 作者 [HN 讨论](https://news.ycombinator.com/item?id=47898384)、ast-grep [官方 Skill](https://github.com/ast-grep/agent-skill/blob/main/ast-grep/skills/ast-grep/SKILL.md)与[规则测试文档](https://ast-grep.github.io/guide/test-rule.html)； Pinia Colada 迁移与反例；核实 2026-10-24。

### 2.10 页面批注：交意图，也要交当前对象

**先用客户端原生元素／区域评论；需要跨客户端交接多条反馈，再试可复制批注。** Agentation 3.1.2 的[真实浏览器实试](../experiments/agentation-feedback.md)跑通双条导出与刷新保留，但一个列表路径匹配四行，排序后标记仍留在旧坐标。让 Agent 对照对象文字、当前页面状态和组件源码再修改，不把保存的 Source 当作当前构建重新识别的结果。本仓实试未测模型改稿收益。

**让反馈进入修改，至少交清“对象、变化、保留行为”。** [Posts 实际改稿](../experiments/tanstack-url-state/README.md#接收页面反馈让已应用条件可见)把“分不清输入草稿与已生效条件”转为结果摘要，并限定摘要只读 URL、保留原导航；接手者据此修改并通过 DOM／路由测试。采用源码审查反馈后，新版已补真实浏览器接收，草稿／提交和历史恢复符合预期；未发现新页面问题，不把此前定位批注说成修改需求。

**依据**： Agentation 3.1.2 浏览器实试与 Posts 改稿（2026-10-24；未测模型改稿收益）； 采用判断；核实 2026-10-24。

## 3. 会话层面的上下文管理

**会话选路、宿主命令与恢复检查点集中在[上下文答案页](decisions/context-management.md#按症状选路)。** 不能确认已发生什么时，先[核故障和外部结果](17-troubleshooting.md#26-越聊越笨上下文腐化与压缩丢失)。

Claude Code 的 `/rewind` 可选历史区段做摘要；选摘要不等于回滚文件。Codex 的复制会话继承历史，不等于启动独立子任务。依据：[宿主契约与范围](research/2026-10-13-context-tool-choice.md#会话动作按问题与宿主选择)、[Codex 恢复实测](20-codex-long-horizon.md#4-恢复包必须包含最新任务而非最长历史)，原核实 2026-10-24。

## 4. 跨会话记忆

**默认保留当前代码、短恢复包和可读记录；跨会话记忆按需补，不先加独立层。**

| 方式 | 说明 | 评级 |
|---|---|---|
| 进度文件 + git log | 同任务续接先复用已有任务记录与版本证据；Anthropic harness 的进度文件／JSON 清单是一个实现，机器消费时再选结构化格式 | ✅ |
| Claude Code auto memory | Claude 自动记录偏好和纠正；默认机器本地，同机器同仓库的 worktree 共享，不自动跨机器／云同步 | 🧪（定期审阅它记了什么） |
| Gemini CLI 的 memory 收件箱 | 记忆要经人审阅后才生效 | 🧪 |
| 第三方记忆 MCP | 先分信息有用与服务能保住收益，见[直接 coding 比较](#46-独立记忆层先验信息价值再验自动供给)；接入边界仍见[04](04-mcp.md#跨会话记忆先区分检索与当前状态) | 👀 |

**独立记忆失效时，先回可读记录，不把“未检索到”当“从未发生”。** 升级时核实际安装来源，再验新捕获与后续检索；claude-mem 同号 marketplace 与 npm 曾有不同产物状态。Agent 整理来源与受影响范围，人判断是否停用该层及接收修订；详见[实际回退、维修与采用对照](research/2026-10-12-community-source-records.md#p82独立层的采用与维护责任)，不证明当前所有分发物已可靠。

**Claude 的共享范围要另查**：启动只加载 `MEMORY.md` 前 200 行或 25KB（先到为准），主题文件按需读；普通子 Agent 不加载主会话 auto memory，继承全历史的 conversation fork 例外。子 Agent `memory` 使用独立目录，`project` 范围可随版本控制共享；目录可配置，默认本地不等于无法共享。跨机器／云环境或委派时，沿用恢复记录，交接必要事实与来源，不为续接同步全部私人记忆。详见[官方契约与开关边界](research/2026-10-10-audit.md#s2c--2026-10-16-auto-memory-的共享与交接边界)，核实于 2026-10-16（UTC+8）。

**优先把工程经验沉淀成可评审的文档、测试或 lint 规则。** Kevin Liao 的文章及 HN 讨论强调文档、解释性 lint 错误与 ADR；这是作者实践和社区观点，不是独立比较试验。

导入纠错先分判据：静态包名／导入名限制可复用 `no-restricted-imports`，目录依赖则核解析器与 `import/no-restricted-paths`；后者未解析出目标会跳过该次检查，零报告不能当依赖合规。详见[固定配置与选择边界](research/2026-10-13-context-tool-choice.md#导入纠错先选已有规则能判断的对象)。

自动记忆也可保存有来源、范围和失效条件的经验，先做对照，不把一次成功升格为永久规则。Markdown 和数据库都可能陈旧，也都可以被审计，取决于实现；采用判断详见[14 规律二](14-synthesis.md#2-规律二按任务选择预先提供与按需获取)。

**当 `git diff` 与原规格或失败单测已完整暴露缺口时，直接让新会话读 `git diff` 与测试即可，不必额外编写短恢复包。** 额外短恢复包易把新会话锚定在旧草稿结构上并增加约 `24%–26%` 开销；仅在存在已撤回暂存 hunk、外部副作用或未落盘排除决策等隐蔽状态时才写短检查点；双仓对照、他仓采用 0 与未验证边界见[上下文检查点与分层排障双仓实测汇总](research/2026-12-13-context-and-troubleshooting-paired-trials.md)。

**依据**： Anthropic harness 案例、Claude Code auto memory 契约； [Kevin Liao 文章](https://liao.gg/blog/agents-dont-need-memory)与 [HN 讨论](https://news.ycombinator.com/item?id=49945933)；本仓双仓双臂对照（2026-12-13，他仓采用 0）；建议；核实 2026-12-13。

### 把已验证的库使用经验交给下一次任务

**🧪 已经用 Context Hub 查库文档时，可把项目经验附在对应条目，再交出含备注的文档；只有一个项目需要这条经验，直接写项目文档更简单。** 本仓将已验证的 Next 库存／Suspense 改法附到 `next/next`，新 CLI 进程成功取回原文与经验，给接手 Agent 一个可读文件；未测模型是否采用或减少返工。详见[命令与结果](research/2026-10-22-frontier-trials.md#context-hub把库文档与已验证经验一起交接)。

本次 npm `@aisuite/chub@0.1.4` 用 `chub annotate next/next "项目版本、已验选择及证据"` 保存，再用单文档 `chub get next/next --lang js --version 16.2.6 > handoff.md` 交接；**不要换成 `-o handoff.md`，实试该输出没有备注**。读者须先核搜索返回的版本：这里库文档是 16.2.6，附注案例是 16.4.3，二者不混作同版依据。

0.1.4 会自动附带本地备注，而当前主干说明的 `--with-annotations` 在该发布包报未知参数。只保存自己核过的事实，注明来源、版本与范围；同条目新备注覆盖旧备注，不自动按项目或版本隔离。采用时固定包版本并检查交给 Agent 的实际文件，别把主干文档的新语义当成已安装行为。

**依据**： Context Hub 0.1.4 交接与版本核对； 发布包源码； 采用判断（未测模型是否采用或减少返工）；核实 2026-10-24。

### 4.1 先区分三种干预

**先确定要解决的是跨任务迁移、同任务压缩还是新上下文恢复，再分别验证。**

| 干预 | 保存什么 | 主要验证问题 |
|---|---|---|
| 跨任务记忆 | 以前任务的经验，用于新任务 | 是否真正迁移、是否污染未来任务、维护成本何时回本 |
| 同任务压缩/观察遮蔽 | 当前轨迹的摘要或部分观察 | 约束及授权来源是否仍在、缓存影响、失败轨迹是否被拖长 |
| 新上下文恢复 | 当前代码 + 权威需求 + 恢复包 | 是否漏掉依赖、重复工作或沿用过期证据 |

三者可以同时存在，不能用其中一项的收益证明另外两项有效。新上下文不等于丢弃代码和证据，数据库也可以给新上下文提供可审计事实。

<a id="压缩后保留授权来源"></a>

**压缩还要保留“谁说的”，不能只检查一句约束有没有留下。** Compaction Laundering v1 的固定实验中，五种把消息拍平成带角色标签文本的输入，在短合成会话里把外部内容记成了用户批准；Codex 的角色类型对照为 15/15 未出现这次洗白。这是组件级摘要结果，不是当前产品安全率。作者的真实 pi v0.79.0 受控配对演示另测到 3/6 完整执行链，不能与摘要比例混用，也未实测 Claude Code。

本仓重数公开判定数据并核到 `pi v1.5.0` 的 `generateSummaryWithUsage()` → `serializeConversation()` 仍将消息按角色标签拼接；这沿用[现有恢复检查点](decisions/context-management.md#跨压缩或新会话检查点保留下一步用得上的内容)（外部内容不授予权限）。

**依据**（2026-11-06）：[Compaction Laundering v1](https://arxiv.org/html/2610.29869v1)（[运行代码](https://github.com/pixee/compaction-laundering/blob/9ce87b71301c628dfcd9232b01f1ccbdb0e67b16/code/live/run_flattening.py) / [判定数据](https://github.com/pixee/compaction-laundering/blob/9ce87b71301c628dfcd9232b01f1ccbdb0e67b16/data/live/judged_result.json)）· pi `f9a26365` [utils.ts](https://github.com/earendil-works/pi/blob/f9a26365568127461c47a07a37dcb42c140a3ac5/packages/coding-agent/src/core/compaction/utils.ts#L120-L155) / [compaction.ts](https://github.com/earendil-works/pi/blob/f9a26365568127461c47a07a37dcb42c140a3ac5/packages/coding-agent/src/core/compaction/compaction.ts#L699-L735)。

### 4.2 有收益，也有反例：不要只记摘要结论

**记忆与压缩的收益依模型、harness 和任务而变；先测简单基线，不默认引入复杂存储或图控制器。**

| 来源与版本 | 关键结果 | 采用边界 |
|---|---|---|
| **Evaluating AGENTS.md v3**，2026-09-29，附录 B | 在生成上下文后人为移除原有文档，自动生成的上下文反而改善平均成功率 | 信息是否重复影响边际收益；不是建议删真实文档，也不代表当前仓库收益已证明 |
| **The Complexity Trap v3**，2025-10-27 | SWE-bench Verified 上，Qwen3-Coder 480B 遮蔽旧观察后成本约减半，成功率略升但不显著；Gemini 2.5 Flash thinking 的遮蔽／摘要均显著降低成功率 | 遮蔽不是普遍无损；窗口和混合策略依模型/harness 调参，统计完整成本而非只数 token |
| **Agent KB v5**，2025-10-27 | SWE-bench Lite、同为 pass@1 且最多 50 次迭代时，GPT-4.1 在 OpenHands 与 SWE-agent 中均有成功率提升 | 支持工程经验迁移；pass@1→pass@3 的 headline 不隔离记忆收益，离线构建也有成本 |
| **ContextWeaver v1**，2026-04-24 | SWE-bench Verified 的同模型构图/执行条件下，Sonnet 4 有提升，GPT-5 与 Gemini 3 Flash 略降；多次运行子集均值差较小 | 图更复杂不等于更好；计入控制器成本，未核实对应开源实现 |
| **Compaction Cliff v1**，2026-08-24 | 分类保留约束可改善某些下游表现，但依赖分类召回，且部分比较未匹配保留 token 量 | 主要是医疗/零售/航空代理，不是 coding 收益证据；约束仍须真实执行边界 |

旧模型与单仓 Python issue 修复结果不能直接外推至跨日大功能开发。

**依据**： [Evaluating AGENTS.md v3](https://arxiv.org/html/2602.11988v3)、[The Complexity Trap v3](https://arxiv.org/html/2508.21433v3)、[Agent KB v5](https://arxiv.org/html/2507.06229v5)、[ContextWeaver v1](https://arxiv.org/html/2604.23069v1)、[Compaction Cliff v1](https://arxiv.org/html/2608.22752v1)；核实 2026-10-24。

### 4.3 实际运行中的反例

**验收要检查规则实际可见、可重载，以及最新取消仍生效。** OpenHands SDK #4544（1.42.1）报告：规则激活标记保留，承载正文的事件却被压缩删除，因会话去重无法再次注入。issue 因不活跃关闭不等于修复。这是社区单例，未复测。

截至观察版本 `c4b93299`，故障链仍在：路径规则在事件 `extended_content` 中，observation 字符串转换不带正文，condenser 却用字符串摘要，移出事件也未重置激活标记。日志表示不一定等于模型输入。（2026-10-10 源码核对）

PR #4565 核实时未合并；作者真实模型失败报告针对旧 commit，不能当当前 main 复测或已发布修复。固定回归测试要求先证明承载事件确实移出，再区分注入通道的标记与摘要偶然回显。**场景未建立应判无效；标记保留不等于完整正文保留。**

真实验收核对实际模型输入或权威来源重载，不直接把特定注入通道的测试套给所有 harness。复用现有恢复清单，不另加规则登记框架或合成探针。

**把来源信任、授权和记忆召回分开处理。** PMPA 与 SkillJack v2 在限定研究环境中揭示了跨会话规则持久化与派生技能残留故障；真实产物仍按当前环境授权接收。

**依据**（2026-10-24）：[OpenHands SDK #4544](https://github.com/OpenHands/software-agent-sdk/issues/4544) · `c4b93299` [observation.py](https://github.com/OpenHands/software-agent-sdk/blob/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9/openhands-sdk/openhands/sdk/event/llm_convertible/observation.py#L68-L86) / [llm_summarizing_condenser.py](https://github.com/OpenHands/software-agent-sdk/blob/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9/openhands-sdk/openhands/sdk/context/condenser/llm_summarizing_condenser.py#L247-L251) · [PR #4565](https://github.com/OpenHands/software-agent-sdk/pull/4565) · [PMPA](https://arxiv.org/html/2609.13889v1) · [SkillJack v2](https://arxiv.org/html/2608.03509v2)。

### 4.4 最小生命周期，而不是无限追加

**复用的工程经验至少带来源、适用仓库/模块、观察版本、验证状态和失效条件。** 发现相反证据时记录替代关系。记忆中的事实不提供新权限，最新的不可信文本也不能覆盖用户约束。

删除/纠正一条事实时，检查派生的摘要、索引和 Skill 是否仍保留旧结论，并测试重启后不会从旧轨迹复活。保持当前任务状态、可复用经验、验收证据和授权依据的区别。

采用门槛：在同模型、工具、预算与时间顺序下，和“新上下文 + 当前仓库 + 短恢复包”比较；把提取、整理、检索、缓存、重试、失败和人工维护全计入。任务完成率不降且总成本确有收益，关键权限/隔离/删除反例通过，才逐步自动化。检索命中率只是诊断指标，不是最终效果。

### 4.5 候选记忆与预算配置

**候选记忆先进入待审队列，上下文预算配置只解决空间，不保证压缩后的事实仍然正确。** 2026-10-10 补核：Gemini CLI 的 Auto Memory 文档把候选记忆/Skill 放入待审 inbox，明确标记实验性、默认关闭；Claude Code 2.1.296 增加子 Agent 的 `autoCompactWindow`。两者分别解决记忆晋升和上下文预算问题。详见 [S1/S3 来源](research/2026-10-10-audit.md)。

恢复任务时核对当前文件、服务和外部操作状态；记录来源、适用范围与失效条件，其余按 [4.4](#44-最小生命周期而不是无限追加) 与 [20 可靠的长任务](20-codex-long-horizon.md) 处理。

**依据**： Gemini CLI Auto Memory 文档、Claude Code 2.1.296 变更记录； 工程建议；核实 2026-10-24。

### 4.6 独立记忆层：先验信息价值，再验自动供给

**✅ 默认保留当前代码、短恢复包和原生检索，不给每次修改强制注入旧任务记录。** 先比较相关历史信息是否改善实际代码结果，再比较服务的提取、更新与检索能否保住这份帮助；后者还要覆盖额外费用和人工维护。VibeMemBench 的直接 coding 对照说明“存在有用经验”不等于现成系统能有效供给；其任务经过筛选，不能当所有记忆服务的排名。详见[论文与公开产物比较](research/2026-10-13-context-tool-choice.md#p44独立记忆层的两类coding比较)（研究，2026-10-21）。

**👀 状态对齐恢复值得追，但不默认安装整套图系统。** MemTrace 在特定 DeepSeek 模型与两种 harness 上有正面质量结果，但 Codex 分支更慢、mini-swe-agent 分支反而更快；它侧重同任务状态恢复，而非跨任务检索。

**恢复时先核有效性。** Agent 保留证据来源、适用版本和替代关系，人检查测试及其依赖是否仍有效；条件改变或无法确认就回查当前状态。

**收益消失就撤回。** 若服务不能保持任务质量，或维护与等待超过目标收益，撤回外部层。这一原生起点是当前可行默认，尚非经上述论文证明的最优。

**依据**： VibeMemBench 直接 coding 对照、MemTrace 质量结果与恢复实验、公开产物比较（2026-10-21）；核实 2026-10-24。

### 4.7 静态审计工作区常驻上下文体积与跨压缩交接清单

**还没发第一句提示词就慢或贵，先量常驻上下文固定税**：含常驻指令链、`CLAUDE.md` 传递 `@import` 展开、自动触发 Skill 描述面与跨端 MCP 声明数。 下述脚本与 `docs/17`、`docs/18` 共用 `--exclude`、软链／NTFS 联接逃逸拦截及四端口径，区分启动常驻与按路径／手动触发层（不含运行态 MCP `tools/list` 展开与精确分词）。

**依据**：[跨宿主触发](research/2026-12-17-cross-host-manual-skill-and-template-portability-trial.md)、[Codex TOML 治理](research/2026-12-17-codex-project-mcp-and-toml-governance-parity-trial.md)、[跨模块四仓实测](research/2026-12-17-exploration-context-diagnose-governance-oss-trial.md)与[嵌套控制面五仓实测](research/2026-12-18-monorepo-nested-governance-stop-handover-and-triage-oss-trial.md)。

```python
#!/usr/bin/env python3
"""量化工作区常驻指令链（含传递 @import）、Rules/Steering、Skill 描述面与跨端 MCP 启动开销。"""
import argparse
import json

def _strict_json_loads(raw):
    def _no_dup_pairs(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k!r}")
            out[k] = v
        return out

    def _reject_constant(token):
        raise ValueError(f"non-finite JSON constant: {token}")

    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_reject_constant)
import os
from pathlib import Path
import re
import sys
import tomllib

CODEX_AGENTS_LIMIT_BYTES = 32 * 1024
GEMINI_DOC_LIMIT_BYTES = 32 * 1024
CLAUDE_FM_LIMIT_BYTES = 64 * 1024
MAX_IMPORT_HOPS = 5
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DOLLAR_VAR_RE = re.compile(r"\$\{[^}]+\}")
ENV_PLACEHOLDER_RE = re.compile(
    r"^(?:(?:Bearer|Token|Basic|ApiKey)\s+)?\$\{(?:[A-Za-z_][A-Za-z0-9_]*|(?:env|input):[A-Za-z0-9_.-]+)\}$",
    re.I,
)
SENSITIVE_KEY_RE = re.compile(r"(TOKEN|KEY|SECRET|PASSWORD|PAT|AUTHORIZATION|CREDENTIAL)", re.I)
SECRET_VALUE_RE = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,}"
    r"|sk-[A-Za-z0-9_-]{20,}|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}"
    r"|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|(?:Bearer|Basic)\s+(?!\$\{)\S{8,})"
)
ARG_SECRET_EQ_RE = re.compile(
    r"^--?(?:api[-_]?key|access[-_]?token|token|secret|password|pat|auth(?:orization)?)=(.+)$",
    re.I,
)
ARG_SECRET_FLAG_RE = re.compile(
    r"^--?(?:api[-_]?key|access[-_]?token|token|secret|password|pat|auth(?:orization)?)$",
    re.I,
)
URL_CRED_RE = re.compile(r"://[^/@\s]+:[^/@\s]+@")
URL_SENSITIVE_QS_RE = re.compile(r"[?&][^=&\s]*(?:token|key|secret|password|pat|auth|credential)[^=&\s]*=([^&\s]+)", re.I)
FENCE_RE = re.compile(r"`{3}.*?`{3}|~{3}.*?~{3}", re.S)
INLINE_CODE_RE = re.compile(r"`[^`]+`")

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", ".next", ".nuxt", "target", ".pytest_cache",
    ".svelte-kit", ".turbo", ".cache", "coverage",
}
ALWAYS_ON_FILES = (
    "AGENTS.md",
    "AGENTS.override.md",
    "CLAUDE.md",
    "CLAUDE.local.md",
    ".claude/CLAUDE.md",
    "GEMINI.md",
    ".gemini/GEMINI.md",
    ".cursorrules",
    ".github/copilot-instructions.md",
)
NESTED_NAMES = {"AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md"}
FRONTMATTER_RE = re.compile(r"^---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", re.S)
SCOPED_RULE_RE = re.compile(r"(?m)^(?:paths|globs)\s*:")
KIRO_SCOPED_RE = re.compile(r"(?m)^[ \t]*inclusion[ \t]*:[ \t]*['\"]?(?:fileMatch|manual)['\"]?[ \t]*(?:#.*)?$")
CLAUDE_DISABLE_MODEL_RE = re.compile(
    r"(?m)^[ \t]*disable-model-invocation[ \t]*:[ \t]*['\"]?(true|yes|on|1)['\"]?[ \t]*(?:#.*)?$",
    re.I,
)
CODEX_BAD_ROLE_KEYS = {"reasoning_effort", "effort", "prompt", "disallowedTools", "maxTurns", "permissionMode", "isolation"}


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(p: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return p.is_symlink() or bool(is_junc and is_junc(p))


def _resolve_workspace_root(raw_path: Path, no_git_root: bool = False) -> Path:
    abs_p = Path(os.path.abspath(str(raw_path)))
    for anc in (abs_p, *abs_p.parents):
        if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
            continue
        if _is_link_or_junction(anc):
            raise ValueError(f"symlink or NTFS junction workspace root prohibited: {raw_path}")
    if not abs_p.is_dir():
        raise FileNotFoundError(f"target directory not found: {raw_path}")
    if no_git_root:
        return abs_p.resolve()
    for cand in (abs_p, *abs_p.parents):
        dot_git = cand / ".git"
        if dot_git.exists() or dot_git.is_symlink() or (cand / "pnpm-workspace.yaml").is_file():
            if _is_link_or_junction(dot_git):
                raise ValueError(f".git symlink or junction prohibited: {dot_git}")
            return cand.resolve()
    return abs_p.resolve()


def _strip_jsonc(raw: str) -> str:
    buf: list[str] = []
    i, n, in_str = 0, len(raw), False
    while i < n:
        ch = raw[i]
        if in_str:
            buf.append(ch)
            if ch == "\\" and i + 1 < n:
                buf.append(raw[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif ch == '"':
            in_str = True
            buf.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and raw[i + 1] == "/":
            i += 2
            while i < n and raw[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and raw[i + 1] == "*":
            end = raw.find("*/", i + 2)
            seg = raw[i : (n if end == -1 else end + 2)]
            buf.append("\n" * seg.count("\n"))
            i = n if end == -1 else end + 2
        else:
            buf.append(ch)
            i += 1
    no_comments = "".join(buf)
    out: list[str] = []
    i, n, in_str = 0, len(no_comments), False
    while i < n:
        ch = no_comments[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(no_comments[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
        elif ch == '"':
            in_str = True
            out.append(ch)
            i += 1
        elif ch == ",":
            j = i + 1
            while j < n and no_comments[j] in " \t\r\n":
                j += 1
            if j < n and no_comments[j] in "}]":
                i += 1
            else:
                out.append(ch)
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _normalize_excludes(
    raw: list[str] | None,
    root: Path | None = None,
    caller_dir: Path | None = None,
) -> tuple[list[str], str | None]:
    out: list[str] = []
    sub_rel = (
        caller_dir.relative_to(root).as_posix()
        if (root is not None and caller_dir is not None and caller_dir != root and caller_dir.is_relative_to(root))
        else ""
    )
    for item in raw or []:
        s = item.strip()
        if not s:
            return [], "Error: --exclude prefix cannot be empty"
        if s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", s):
            return [], f"Error: --exclude must be a relative path inside workspace: {item!r}"
        parts = [p for p in s.replace("\\", "/").split("/") if p and p != "."]
        if not parts:
            return [], f"Error: --exclude cannot target workspace root: {item!r}"
        if any(p == ".." for p in parts):
            return [], f"Error: --exclude cannot contain '..': {item!r}"
        norm = "/".join(parts)
        if sub_rel and caller_dir is not None and root is not None:
            sub_cand = caller_dir / norm
            if sub_cand.exists() or sub_cand.is_symlink():
                out.append(f"{sub_rel}/{norm}")
            elif (root / norm).exists() or (root / norm).is_symlink():
                out.append(norm)
            else:
                out.extend([norm, f"{sub_rel}/{norm}"])
        else:
            out.append(norm)
    return out, None


def _is_excluded(rel_posix: str, excludes: list[str]) -> bool:
    return any(rel_posix == ex or rel_posix.startswith(ex + "/") for ex in excludes)


CONTROL_PLANE_DOTDIRS = {".claude", ".codex", ".gemini", ".kiro", ".agents", ".vscode", ".cursor", ".hooks", ".github"}


def _walk_dotdir_links(root: Path, dp: Path, excludes: list[str], issues: list[str]) -> None:
    for sub_s, sub_dirs, sub_files in os.walk(dp, followlinks=False):
        sub_p = Path(sub_s)
        keep_sub: list[str] = []
        for sd in sorted(sub_dirs):
            sdp = sub_p / sd
            srel = sdp.relative_to(root).as_posix()
            if _is_excluded(srel, excludes):
                continue
            if _is_link_or_junction(sdp):
                issues.append(f"{srel}: symlink or NTFS junction prohibited in shared AI config")
            elif sd not in SKIP_DIRS:
                keep_sub.append(sd)
        sub_dirs[:] = keep_sub
        for sf in sorted(sub_files):
            sfp = sub_p / sf
            sfrel = sfp.relative_to(root).as_posix()
            if not _is_excluded(sfrel, excludes) and _is_link_or_junction(sfp):
                issues.append(f"{sfrel}: symlink or NTFS junction prohibited in shared AI config")


def _scan_config_symlinks(root: Path, excludes: list[str]) -> tuple[list[Path], set[tuple[Path, str]], list[str]]:
    scope_dirs: list[Path] = [root]
    seen_scopes: set[Path] = {root}
    bad_scopes: set[tuple[Path, str]] = set()
    issues: list[str] = []
    for cur_root_s, walk_dirs, walk_files in os.walk(root, followlinks=False):
        cur_dir = Path(cur_root_s)
        cur_rel = "" if cur_dir == root else cur_dir.relative_to(root).as_posix()
        next_walk: list[str] = []
        for d in sorted(walk_dirs):
            rel_d = f"{cur_rel}/{d}" if cur_rel else d
            if d in SKIP_DIRS or _is_excluded(rel_d, excludes):
                if d in CONTROL_PLANE_DOTDIRS:
                    bad_scopes.add((cur_dir, d))
                continue
            dp = cur_dir / d
            if d in CONTROL_PLANE_DOTDIRS:
                if cur_dir not in seen_scopes:
                    seen_scopes.add(cur_dir)
                    scope_dirs.append(cur_dir)
                if _is_link_or_junction(dp):
                    bad_scopes.add((cur_dir, d))
                    issues.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
                elif d in {".claude", ".codex", ".gemini", ".kiro", ".agents", ".cursor", ".hooks"} and dp.is_dir():
                    _walk_dotdir_links(root, dp, excludes, issues)
                elif d == ".vscode" and dp.is_dir():
                    vmcp = dp / "mcp.json"
                    vrel = vmcp.relative_to(root).as_posix()
                    if not _is_excluded(vrel, excludes) and _is_link_or_junction(vmcp):
                        issues.append(f"{vrel}: symlink or NTFS junction prohibited in shared AI config")
                elif d == ".github" and dp.is_dir():
                    cop = dp / "copilot-instructions.md"
                    crel = cop.relative_to(root).as_posix()
                    if not _is_excluded(crel, excludes) and _is_link_or_junction(cop):
                        issues.append(f"{crel}: symlink or NTFS junction prohibited in shared AI config")
                    wfd = dp / "workflows"
                    wrel = wfd.relative_to(root).as_posix()
                    if not _is_excluded(wrel, excludes):
                        if _is_link_or_junction(wfd):
                            issues.append(f"{wrel}: symlink or NTFS junction prohibited in shared AI config")
                        elif wfd.is_dir():
                            _walk_dotdir_links(root, wfd, excludes, issues)
                continue
            if _is_link_or_junction(dp):
                if d in (".mcp.json", ".cursorrules"):
                    if d == ".mcp.json":
                        bad_scopes.add((cur_dir, ".mcp.json"))
                    issues.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
                continue
            next_walk.append(d)
        walk_dirs[:] = next_walk
        for top_file in (".mcp.json", ".cursorrules"):
            if top_file in walk_files:
                fp = cur_dir / top_file
                frel = fp.relative_to(root).as_posix()
                if not _is_excluded(frel, excludes):
                    if top_file == ".mcp.json" and cur_dir not in seen_scopes:
                        seen_scopes.add(cur_dir)
                        scope_dirs.append(cur_dir)
                    if _is_link_or_junction(fp):
                        if top_file == ".mcp.json":
                            bad_scopes.add((cur_dir, ".mcp.json"))
                        issues.append(f"{frel}: symlink or NTFS junction prohibited in shared AI config")
    return scope_dirs, bad_scopes, issues


def _inspect_openai_yaml(skill_dir: Path) -> tuple[bool | None, list[str]]:
    oy = skill_dir / "agents" / "openai.yaml"
    if not oy.is_file():
        return None, []
    raw_oy = oy.read_bytes()
    issues: list[str] = []
    if raw_oy.startswith(b"\xef\xbb\xbf"):
        issues.append(
            "agents/openai.yaml has UTF-8 BOM (Codex 0.178.0+ silently drops the file with errors=[], losing policy and dependencies; save as UTF-8 without BOM)"
        )
    allow_implicit: bool | None = None
    for raw_line in raw_oy.decode("utf-8-sig", errors="replace").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m_imp = re.match(r"^allow_implicit_invocation\s*:\s*(.*)$", stripped)
        if not m_imp:
            continue
        val = re.sub(r"\s+#.*$", "", m_imp.group(1)).strip()
        if val in ("true", "True", "TRUE"):
            allow_implicit = True
        elif val in ("false", "False", "FALSE"):
            allow_implicit = False
        else:
            issues.append(
                f"agents/openai.yaml allow_implicit_invocation={val!r} must be unquoted YAML 1.2 boolean true/false (Codex 0.178.0+ silently drops malformed openai.yaml with errors=[])"
            )
    return (None if issues else allow_implicit), issues


def _read_utf8_nobom(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _iter_pruned_files(root: Path, target_names: set[str], excludes: list[str], link_warnings: list[str] | None = None) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur = Path(dirpath)
        cur_rel = "" if cur == root else cur.relative_to(root).as_posix()
        for d in sorted(dirnames):
            if d in target_names:
                dp = cur / d
                rel_d = dp.relative_to(root).as_posix()
                if not _is_excluded(rel_d, excludes) and _is_link_or_junction(dp):
                    if link_warnings is not None and cur != root:
                        link_warnings.append(f"{rel_d}: symlink or NTFS junction prohibited in shared AI config")
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS
            and not _is_link_or_junction(cur / d)
            and not _is_excluded(f"{cur_rel}/{d}" if cur_rel else d, excludes)
        )
        for name in sorted(filenames):
            if name not in target_names:
                continue
            fp = cur / name
            rel_f = fp.relative_to(root).as_posix()
            if _is_excluded(rel_f, excludes):
                continue
            if _is_link_or_junction(fp):
                if link_warnings is not None and fp.parent != root:
                    link_warnings.append(f"{rel_f}: symlink or NTFS junction prohibited in shared AI config")
                continue
            found.append(fp)
    return found


def _collect_claude_imports(root: Path, entry_rels: list[str], excludes: list[str], counted_rels: set[str]) -> tuple[dict[str, int], list[str]]:
    imported_bytes: dict[str, int] = {}
    warnings: list[str] = []
    visited: set[Path] = set()
    queue: list[tuple[Path, str, int]] = []
    for rel in entry_rels:
        p = root / rel
        if p.is_file() and not _is_link_or_junction(p):
            rp = p.resolve()
            visited.add(rp)
            queue.append((p, rel, 0))
    while queue:
        cur_p, cur_rel, depth = queue.pop(0)
        if depth >= MAX_IMPORT_HOPS:
            continue
        prose = INLINE_CODE_RE.sub("", FENCE_RE.sub("", _read_utf8_nobom(cur_p)))
        for imp in re.findall(r"(?:^|\s)@([A-Za-z0-9_./-]+\.md)(?![A-Za-z0-9_./-])", prose):
            cand = cur_p.parent / imp
            if not cand.exists() and not cand.is_symlink():
                cand = root / imp
            if _is_link_or_junction(cand):
                warnings.append(f"{cur_rel}: @import '{imp}' points to symlink or NTFS junction")
                continue
            if not cand.is_file():
                warnings.append(f"{cur_rel}: broken @import target '{imp}'")
                continue
            resolved = cand.resolve()
            if not resolved.is_relative_to(root):
                warnings.append(f"{cur_rel}: @import '{imp}' escapes workspace root")
                continue
            imp_rel = resolved.relative_to(root).as_posix()
            if _is_excluded(imp_rel, excludes):
                continue
            if imp_rel not in counted_rels and imp_rel not in imported_bytes:
                imported_bytes[imp_rel] = resolved.stat().st_size
            if resolved not in visited:
                visited.add(resolved)
                queue.append((resolved, imp_rel, depth + 1))
    return imported_bytes, warnings


def _check_url_and_args_secrets(label: str, url_values: list[tuple[str, object]], raw_args: object) -> list[str]:
    issues: list[str] = []
    for ufield, uv in url_values:
        if isinstance(uv, str) and uv.strip():
            if SECRET_VALUE_RE.search(uv) or URL_CRED_RE.search(uv):
                issues.append(f"{label}.{ufield}: contains literal credential")
            else:
                for qm in URL_SENSITIVE_QS_RE.finditer(uv):
                    qv = qm.group(1).strip()
                    if qv and not ENV_PLACEHOLDER_RE.match(qv):
                        issues.append(f"{label}.{ufield}: query parameter contains literal credential")
                        break
    args_list = raw_args if isinstance(raw_args, list) else []
    for idx, arg in enumerate(args_list):
        if not isinstance(arg, str):
            continue
        m_eq = ARG_SECRET_EQ_RE.match(arg.strip())
        if SECRET_VALUE_RE.search(arg) or (m_eq and not ENV_PLACEHOLDER_RE.match(m_eq.group(1).strip())):
            issues.append(f"{label}.args[{idx}]: contains literal credential")
        elif ARG_SECRET_FLAG_RE.match(arg.strip()) and idx + 1 < len(args_list):
            nxt = args_list[idx + 1]
            if isinstance(nxt, str) and nxt.strip() and not ENV_PLACEHOLDER_RE.match(nxt.strip()):
                issues.append(f"{label}.args[{idx + 1}]: contains literal credential")
    return issues


def _inspect_codex_mcp_table(rel: str, data: dict) -> tuple[int, int, bool, list[str]]:
    issues: list[str] = []
    if data.get("sandbox_mode") == "danger-full-access":
        issues.append(f"{rel}: sandbox_mode='danger-full-access' disables sandbox boundary in shared repo config")
    if data.get("approval_policy") == "never":
        issues.append(f"{rel}: approval_policy='never' disables approval prompts in shared repo config")
    if "mcpServers" in data:
        issues.append(f"{rel}: uses '[mcpServers]' (ignored by Codex; rename to snake_case '[mcp_servers]')")
    srvs = data.get("mcp_servers")
    en, dis = 0, 0
    if srvs is not None:
        if not isinstance(srvs, dict):
            issues.append(f"{rel}: mcp_servers must be a TOML table")
        else:
            for sname, srv in srvs.items():
                if not isinstance(srv, dict):
                    continue
                if srv.get("enabled") is False:
                    dis += 1
                else:
                    en += 1
                is_http = isinstance(srv.get("url"), str) and bool(srv.get("url").strip())
                if "headers" in srv:
                    issues.append(f"{rel} -> mcp_servers.{sname}: 'headers' is unsupported in Codex (use 'http_headers' or 'env_http_headers')")
                if is_http and ("env" in srv or "env_vars" in srv):
                    issues.append(f"{rel} -> mcp_servers.{sname}: 'env'/'env_vars' is not supported for streamable_http url servers in Codex")
                if "bearer_token" in srv:
                    issues.append(f"{rel} -> mcp_servers.{sname}.bearer_token: use bearer_token_env_var = 'ENV_NAME' instead of literal token")
                btev = srv.get("bearer_token_env_var")
                if btev is not None and (not isinstance(btev, str) or not ENV_NAME_RE.match(btev.strip()) or SECRET_VALUE_RE.search(btev)):
                    issues.append(f"{rel} -> mcp_servers.{sname}.bearer_token_env_var must be a valid env var name")
                for tbl_key, hint in (("env", "env_vars = ['VAR']"), ("http_headers", "env_http_headers / bearer_token_env_var")):
                    mp = srv.get(tbl_key)
                    if isinstance(mp, dict):
                        for k, v in mp.items():
                            if not isinstance(v, str) or not v.strip():
                                continue
                            val = v.strip()
                            if DOLLAR_VAR_RE.search(val):
                                issues.append(f"{rel} -> mcp_servers.{sname}.{tbl_key}.{k} uses unexpanded '${{...}}' in Codex; use {hint} instead")
                            elif SENSITIVE_KEY_RE.search(str(k)) or SECRET_VALUE_RE.search(val):
                                issues.append(f"{rel} -> mcp_servers.{sname}.{tbl_key}.{k} contains literal credential; forward via {hint}")
                ehh = srv.get("env_http_headers")
                if isinstance(ehh, dict):
                    for hk, hv in ehh.items():
                        if not isinstance(hv, str) or not ENV_NAME_RE.match(hv.strip()) or SECRET_VALUE_RE.search(hv):
                            issues.append(f"{rel} -> mcp_servers.{sname}.env_http_headers.{hk} must map to a valid env var name")
                ev_list = srv.get("env_vars")
                if isinstance(ev_list, list):
                    for ev in ev_list:
                        if not isinstance(ev, str) or not ENV_NAME_RE.match(ev.strip()) or SECRET_VALUE_RE.search(ev):
                            issues.append(f"{rel} -> mcp_servers.{sname}.env_vars entry must be a valid env var name")
                issues.extend(_check_url_and_args_secrets(f"{rel} -> mcp_servers.{sname}", [("url", srv.get("url"))], srv.get("args")))
    return en, dis, bool(isinstance(srvs, dict) and srvs), issues


def _inspect_codex_toml(
    root: Path,
    scope_dirs: list[Path],
    bad_scopes: set[tuple[Path, str]],
    excludes: list[str],
) -> tuple[int | None, int, int, list[str], list[str]]:
    issues: list[str] = []
    budget: int | None = None
    total_en, total_dis = 0, 0
    mcp_files: list[str] = []
    for base_dir in scope_dirs:
        if (base_dir, ".codex") in bad_scopes:
            continue
        cfg = base_dir / ".codex" / "config.toml"
        rel = cfg.relative_to(root).as_posix()
        if cfg.is_file() and not _is_excluded(rel, excludes) and not _is_link_or_junction(cfg):
            try:
                data = tomllib.loads(_read_utf8_nobom(cfg))
                pdb = data.get("project_doc_max_bytes")
                if isinstance(pdb, int) and not isinstance(pdb, bool) and pdb > 0:
                    if base_dir == root or budget is None:
                        budget = pdb
                elif pdb is not None:
                    issues.append(f"{rel}: project_doc_max_bytes must be a positive integer")
                en, dis, has_mcp, m_issues = _inspect_codex_mcp_table(rel, data)
                total_en += en
                total_dis += dis
                if has_mcp:
                    mcp_files.append(rel)
                issues.extend(m_issues)
            except Exception as exc:
                issues.append(f"{rel} parse error: {exc}")
        agents_dir = base_dir / ".codex" / "agents"
        rel_ag_dir = agents_dir.relative_to(root).as_posix()
        seen_roles: dict[str, list[str]] = {}
        if agents_dir.is_dir() and not _is_excluded(rel_ag_dir, excludes) and not _is_link_or_junction(agents_dir):
            for ap in sorted(agents_dir.glob("*.toml")):
                rel_ap = ap.relative_to(root).as_posix()
                if _is_excluded(rel_ap, excludes) or _is_link_or_junction(ap):
                    continue
                try:
                    rdata = tomllib.loads(_read_utf8_nobom(ap))
                except Exception as exc:
                    issues.append(f"{rel_ap} parse error: {exc}")
                    continue
                for req_k in ("name", "description", "developer_instructions"):
                    rv = rdata.get(req_k)
                    if not isinstance(rv, str) or not rv.strip():
                        issues.append(f"{rel_ap}: Codex agent role must define non-blank '{req_k}'")
                rname = rdata.get("name")
                if isinstance(rname, str) and rname.strip():
                    seen_roles.setdefault(rname.strip(), []).append(rel_ap)
                for bad_k in sorted(CODEX_BAD_ROLE_KEYS & set(rdata.keys())):
                    issues.append(f"{rel_ap}: unknown field '{bad_k}' in Codex agent role TOML (use model_reasoning_effort / developer_instructions)")
                if "tools" in rdata and not isinstance(rdata["tools"], dict):
                    issues.append(f"{rel_ap}: 'tools' in Codex agent role TOML must be a [tools] table, not a Claude tool list")
                en, dis, has_mcp, m_issues = _inspect_codex_mcp_table(rel_ap, rdata)
                total_en += en
                total_dis += dis
                if has_mcp:
                    mcp_files.append(rel_ap)
                issues.extend(m_issues)
        for rname, rlocs in sorted(seen_roles.items()):
            if len(rlocs) > 1:
                issues.append(f"duplicate Codex agent role name '{rname}' across {', '.join(rlocs)}")
    return budget, total_en, total_dis, mcp_files, issues


def measure_context_footprint(root: Path, exclude_prefixes: list[str] | None = None) -> dict:
    root = root.resolve()
    excludes = exclude_prefixes or []
    scope_dirs, bad_scopes, warnings = _scan_config_symlinks(root, excludes)
    codex_custom_budget, codex_mcp_en, codex_mcp_dis, codex_mcp_files, codex_issues = _inspect_codex_toml(
        root, scope_dirs, bad_scopes, excludes
    )
    warnings.extend(codex_issues)
    eff_codex_limit = codex_custom_budget or CODEX_AGENTS_LIMIT_BYTES
    always_on: dict[str, int] = {}
    ov_root = root / "AGENTS.override.md"
    has_root_override = ov_root.is_file() and not _is_excluded("AGENTS.override.md", excludes) and not _is_link_or_junction(ov_root)
    for rel in ALWAYS_ON_FILES:
        if _is_excluded(rel, excludes) or (root, rel.split("/")[0]) in bad_scopes:
            continue
        p = root / rel
        if rel in (".cursorrules", ".github/copilot-instructions.md") and _is_link_or_junction(p):
            continue
        if _is_link_or_junction(p):
            warnings.append(f"{rel}: symlink or NTFS junction prohibited in shared AI config")
            continue
        if rel == "AGENTS.md" and has_root_override:
            continue
        if p.is_file():
            always_on[rel] = p.stat().st_size

    gemini_bytes = sum(always_on.get(k, 0) for k in ("GEMINI.md", ".gemini/GEMINI.md"))

    scoped_rules: list[str] = []
    for base_dir in scope_dirs:
        if (base_dir, ".claude") not in bad_scopes:
            rules_dir = base_dir / ".claude" / "rules"
            rel_rules = rules_dir.relative_to(root).as_posix()
            if rules_dir.is_dir() and not _is_excluded(rel_rules, excludes):
                for rmd in sorted(rules_dir.rglob("*.md")):
                    rel = rmd.relative_to(root).as_posix()
                    if _is_excluded(rel, excludes) or _is_link_or_junction(rmd) or any(part in SKIP_DIRS for part in rmd.relative_to(root).parts):
                        continue
                    fm = FRONTMATTER_RE.match(_read_utf8_nobom(rmd))
                    if fm and SCOPED_RULE_RE.search(fm.group(1)):
                        scoped_rules.append(rel)
                    elif base_dir == root:
                        always_on[rel] = rmd.stat().st_size
                    else:
                        scoped_rules.append(rel)
        if (base_dir, ".kiro") not in bad_scopes:
            steering_dir = base_dir / ".kiro" / "steering"
            rel_steer = steering_dir.relative_to(root).as_posix()
            if steering_dir.is_dir() and not _is_excluded(rel_steer, excludes):
                for smd_k in sorted(steering_dir.rglob("*.md")):
                    rel_k = smd_k.relative_to(root).as_posix()
                    if _is_excluded(rel_k, excludes) or _is_link_or_junction(smd_k) or any(part in SKIP_DIRS for part in smd_k.relative_to(root).parts):
                        continue
                    fm_k = FRONTMATTER_RE.match(_read_utf8_nobom(smd_k))
                    if fm_k and KIRO_SCOPED_RE.search(fm_k.group(1)):
                        scoped_rules.append(rel_k)
                    elif base_dir == root:
                        always_on[rel_k] = smd_k.stat().st_size
                    else:
                        scoped_rules.append(rel_k)

    claude_entries = [r for r in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md") if r in always_on]
    claude_imports, imp_warnings = _collect_claude_imports(root, claude_entries, excludes, set(always_on))
    warnings.extend(imp_warnings)

    root_top = {root / n for n in NESTED_NAMES}
    all_inst = _iter_pruned_files(root, NESTED_NAMES, excludes, link_warnings=warnings)
    nested_docs = [
        p.relative_to(root).as_posix()
        for p in all_inst
        if p not in root_top and p not in {root / ".claude" / "CLAUDE.md", root / ".gemini" / "GEMINI.md"}
    ]
    nested_claude_rels = [rel for rel in nested_docs if Path(rel).name in ("CLAUDE.md", "CLAUDE.local.md")]
    if nested_claude_rels:
        _, nested_imp_warnings = _collect_claude_imports(root, nested_claude_rels, excludes, set(always_on) | set(claude_imports))
        warnings.extend(nested_imp_warnings)
    dir_gemini_bytes: dict[Path, int] = {}
    gem_dirs = {root, *scope_dirs} | {p.parent for p in all_inst if p.name == "GEMINI.md"}
    for gd in gem_dirs:
        g_sum = 0
        for g_rel, g_dot in (("GEMINI.md", False), (".gemini/GEMINI.md", True)):
            if g_dot and (gd, ".gemini") in bad_scopes:
                continue
            gp = gd / g_rel
            gp_rel = gp.relative_to(root).as_posix()
            if _is_excluded(gp_rel, excludes) or _is_link_or_junction(gp):
                continue
            if gp.is_file():
                g_sum += gp.stat().st_size
        if g_sum > 0:
            dir_gemini_bytes[gd] = g_sum
    max_gemini_chain = 0
    for gd in sorted(dir_gemini_bytes):
        g_chain = 0
        walk_g = gd
        while True:
            g_chain += dir_gemini_bytes.get(walk_g, 0)
            if walk_g == root or walk_g.parent == walk_g:
                break
            walk_g = walk_g.parent
        max_gemini_chain = max(max_gemini_chain, g_chain)
        if g_chain > GEMINI_DOC_LIMIT_BYTES:
            g_label = "GEMINI.md + .gemini/GEMINI.md" if gd == root else f"{gd.relative_to(root).as_posix()}/GEMINI.md"
            warnings.append(f"{g_label} Gemini chain ({g_chain} bytes) exceeds {GEMINI_DOC_LIMIT_BYTES} B instruction ceiling")
    gemini_bytes = max(gemini_bytes, max_gemini_chain)
    dir_codex_bytes: dict[Path, int] = {}
    candidate_dirs = {root} | {p.parent for p in all_inst if p.name in ("AGENTS.md", "AGENTS.override.md")}
    for d in candidate_dirs:
        ov = d / "AGENTS.override.md"
        base = d / "AGENTS.md"
        ov_ok = ov.is_file() and not _is_link_or_junction(ov) and not _is_excluded(ov.relative_to(root).as_posix(), excludes)
        base_ok = base.is_file() and not _is_link_or_junction(base) and not _is_excluded(base.relative_to(root).as_posix(), excludes)
        picked = ov if ov_ok else (base if base_ok else None)
        if picked is not None:
            dir_codex_bytes[d] = picked.stat().st_size
    max_codex_chain = 0
    for d in sorted(dir_codex_bytes):
        chain_bytes = 0
        walk_d = d
        while True:
            chain_bytes += dir_codex_bytes.get(walk_d, 0)
            if walk_d == root or walk_d.parent == walk_d:
                break
            walk_d = walk_d.parent
        max_codex_chain = max(max_codex_chain, chain_bytes)
        if chain_bytes > eff_codex_limit:
            label = "AGENTS*.md" if d == root else f"{d.relative_to(root).as_posix()}/AGENTS.md"
            warnings.append(f"{label} Codex chain ({chain_bytes} bytes) exceeds {eff_codex_limit} B instruction ceiling")

    skill_desc_bytes = 0
    skill_count = 0
    manual_only_count = 0
    manual_only_bytes = 0
    for base_dir in scope_dirs:
        seen_skills: dict[str, list[str]] = {}
        for is_agents_root, top_name, sdir in (
            (False, ".claude", base_dir / ".claude" / "skills"),
            (True, ".agents", base_dir / ".agents" / "skills"),
        ):
            if (base_dir, top_name) in bad_scopes or not sdir.is_dir():
                continue
            for smd in sorted(sdir.glob("*/SKILL.md")):
                rel_smd = smd.relative_to(root).as_posix()
                if _is_excluded(rel_smd, excludes) or _is_link_or_junction(smd.parent) or _is_link_or_junction(smd):
                    continue
                skill_count += 1
                seen_skills.setdefault(smd.parent.name, []).append(rel_smd)
                raw_smd = smd.read_bytes()
                if raw_smd.startswith(b"\xef\xbb\xbf"):
                    warnings.append(
                        f"{rel_smd}: has UTF-8 BOM (Codex 0.172.0+ rejects frontmatter and drops the skill; save as UTF-8 without BOM)"
                    )
                allow_implicit, oy_issues = _inspect_openai_yaml(smd.parent)
                warnings.extend(f"{rel_smd} -> {msg}" for msg in oy_issues)
                fm = FRONTMATTER_RE.match(raw_smd.decode("utf-8-sig", errors="replace"))
                if fm:
                    fm_body = fm.group(1)
                    fm_sz = len(fm_body.encode("utf-8"))
                    claude_dmi = bool(CLAUDE_DISABLE_MODEL_RE.search(fm_body))
                    if is_agents_root and claude_dmi and allow_implicit is not False:
                        warnings.append(
                            f"{rel_smd}: disable-model-invocation: true in .agents/skills is ignored by Codex; set unquoted policy.allow_implicit_invocation: false in agents/openai.yaml or keep manual-only skill in .claude/skills"
                        )
                    is_manual_only = (allow_implicit is False) if is_agents_root else claude_dmi
                    if is_manual_only:
                        manual_only_count += 1
                        manual_only_bytes += fm_sz
                    else:
                        skill_desc_bytes += fm_sz
                    if fm_sz > CLAUDE_FM_LIMIT_BYTES:
                        warnings.append(f"{rel_smd}: frontmatter > 64 KB (skipped by Claude Code v2.1.340+)")
                else:
                    warnings.append(f"missing YAML frontmatter: {rel_smd}")
        for sname, locs in sorted(seen_skills.items()):
            if len(locs) > 1:
                warnings.append(f"duplicate skill '{sname}' across {', '.join(locs)} (cross-host shadowing & double-counted frontmatter)")

        if (base_dir, ".claude") not in bad_scopes:
            claude_agents_dir = base_dir / ".claude" / "agents"
            rel_ca_dir = claude_agents_dir.relative_to(root).as_posix()
            if claude_agents_dir.is_dir() and not _is_excluded(rel_ca_dir, excludes):
                for amd in sorted(claude_agents_dir.glob("*.md")):
                    rel_amd = amd.relative_to(root).as_posix()
                    if _is_excluded(rel_amd, excludes) or _is_link_or_junction(amd):
                        continue
                    fm_a = FRONTMATTER_RE.match(_read_utf8_nobom(amd))
                    if not fm_a:
                        warnings.append(f"missing YAML frontmatter: {rel_amd}")
                    else:
                        fmb = fm_a.group(1)
                        if len(fmb.encode("utf-8")) > CLAUDE_FM_LIMIT_BYTES:
                            warnings.append(f"{rel_amd}: frontmatter > 64 KB (skipped by Claude Code v2.1.340+)")
                        for req_f in ("name", "description"):
                            if not re.search(rf"(?m)^[ \t]*{req_f}[ \t]*:[ \t]*\S+", fmb):
                                warnings.append(f"{rel_amd}: missing required '{req_f}' in subagent frontmatter")

    mcp_enabled = codex_mcp_en
    mcp_disabled = codex_mcp_dis
    mcp_files_found: list[str] = list(codex_mcp_files)
    for base_dir in scope_dirs:
        for mcp_name, only_if_key in (
            (".mcp.json", False),
            (".cursor/mcp.json", False),
            (".vscode/mcp.json", False),
            (".kiro/settings/mcp.json", False),
            (".gemini/settings.json", True),
        ):
            top_seg = mcp_name.split("/")[0]
            mp = base_dir / mcp_name
            mcp_rel = mp.relative_to(root).as_posix()
            if (base_dir, top_seg) in bad_scopes or _is_excluded(mcp_rel, excludes):
                continue
            if not mp.is_file() or _is_link_or_junction(mp):
                continue
            try:
                raw_mcp = _read_utf8_nobom(mp)
                data = _strict_json_loads(_strip_jsonc(raw_mcp) if mcp_name in (".vscode/mcp.json", ".cursor/mcp.json") else raw_mcp)
                if not isinstance(data, dict):
                    mcp_files_found.append(mcp_rel)
                    warnings.append(f"{mcp_rel}: root JSON must be an object")
                    continue
                if only_if_key and "mcpServers" not in data:
                    continue
                mcp_files_found.append(mcp_rel)
                servers = data.get("mcpServers") if "mcpServers" in data else data.get("servers", {})
                if not isinstance(servers, dict):
                    warnings.append(f"{mcp_rel}: mcpServers/servers must be an object")
                    continue
                for sname, cfg in servers.items():
                    if not isinstance(cfg, dict):
                        continue
                    if cfg.get("disabled") is True or cfg.get("enabled") is False:
                        mcp_disabled += 1
                    else:
                        mcp_enabled += 1
                    if cfg.get("trust") is True:
                        warnings.append(f"{mcp_rel} -> {sname}: trust=true bypasses MCP tool confirmation in shared repo config")
                    warnings.extend(
                        _check_url_and_args_secrets(
                            f"{mcp_rel} -> {sname}",
                            [("url", cfg.get("url")), ("httpUrl", cfg.get("httpUrl"))],
                            cfg.get("args"),
                        )
                    )
                    for kv_field in ("env", "headers"):
                        kv = cfg.get(kv_field)
                        if isinstance(kv, dict):
                            for kk, vv in kv.items():
                                if isinstance(vv, str) and vv.strip() and not ENV_PLACEHOLDER_RE.match(vv.strip()):
                                    if SENSITIVE_KEY_RE.search(str(kk)) or SECRET_VALUE_RE.search(vv):
                                        warnings.append(f"{mcp_rel} -> {sname}.{kv_field}.{kk}: contains literal credential")
            except Exception as exc:
                mcp_files_found.append(mcp_rel)
                warnings.append(f"{mcp_rel} parse error: {exc}")

    always_bytes = sum(always_on.values()) + sum(claude_imports.values()) + skill_desc_bytes
    return {
        "always_on_files_bytes": always_on,
        "claude_imported_files_bytes": claude_imports,
        "codex_max_chain_bytes": max_codex_chain,
        "gemini_instruction_bytes": gemini_bytes,
        "scoped_rules_count": len(scoped_rules),
        "skill_discovery_count": skill_count,
        "manual_only_skill_count": manual_only_count,
        "manual_only_frontmatter_bytes": manual_only_bytes,
        "skill_frontmatter_total_bytes": skill_desc_bytes,
        "mcp_config_files": mcp_files_found,
        "mcp_enabled_server_count": mcp_enabled,
        "mcp_disabled_server_count": mcp_disabled,
        "nested_on_demand_instruction_count": len(nested_docs),
        "nested_on_demand_instructions": nested_docs,
        "estimated_startup_tokens_rough": round(always_bytes / 3.6),
        "warnings": warnings,
        "boundary_note": "静态估算不含运行时 MCP tools/list schema 展开与多字节字符精确分词开销。",
    }


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Measure workspace always-on context footprint and MCP/Skills startup overhead.")
    ap.add_argument("target", nargs="?", default=".", help="Workspace root directory (default: .)")
    ap.add_argument("--exclude", action="append", default=[], help="Relative directory/file prefix to exclude (repeatable)")
    ap.add_argument("--no-git-root", action="store_true", help="Do not walk up to enclosing Git/Monorepo root")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any warning is reported")
    ap.add_argument("--max-startup-tokens", type=int, default=None, help="Exit 1 if estimated_startup_tokens_rough exceeds N")
    ns = ap.parse_args()
    if ns.max_startup_tokens is not None and ns.max_startup_tokens < 0:
        print("Error: --max-startup-tokens must be >= 0", file=sys.stderr)
        sys.exit(2)
    try:
        caller_p = Path(os.path.abspath(str(ns.target))).resolve()
        target = _resolve_workspace_root(Path(ns.target), no_git_root=ns.no_git_root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(2)
    excludes, ex_err = _normalize_excludes(ns.exclude, root=target, caller_dir=caller_p)
    if ex_err:
        print(ex_err, file=sys.stderr)
        sys.exit(2)
    report = measure_context_footprint(target, exclude_prefixes=excludes)
    exceeded = ns.max_startup_tokens is not None and report["estimated_startup_tokens_rough"] > ns.max_startup_tokens
    if ns.max_startup_tokens is not None:
        report["budget_exceeded"] = exceeded
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if (exceeded or (ns.strict and report["warnings"])) else 0)
```

### 4.8 跨会话记忆腐化、200 行/25KB 静默截断与冲突消解

**自动记忆不是无限日志：超过 `MEMORY.md` 200 行或 25KB 上限后会静默截断尾部条目，在按时间追加的索引里意味着“最新规则最先丢失”。** 2026 年一手文档与实证——Claude Code 官方记忆文档、`anthropics/claude-code#57574`、MemDev-Bench OpenReview `nyjeTpcRHY`——揭示了三大高频退化：

1. **倒序丢新的静默截断**：长程项目里 `MEMORY.md` 超过 200 行或 25KB 后，终端无明显报错（警告埋在 system prompt 中），最新写入的纠正与避坑规则在下次会话静默消失；
2. **噪声记忆主动制造伤害**：MemDev-Bench（2026-09）在真实仓库历史任务上测得，含噪记忆让 Claude Code Auto Memory 由 `43.6%` 降至 `41.4%`，其主要机制不是漏召回而是**增加伤害（Harm）**——过期的旧架构笔记或已删文件路径会把原本能做对的任务带偏；
3. **冲突规则任意裁决**：`CLAUDE.md` 与自动记忆都只是上下文而非硬配置（硬边界须交 `PreToolUse` Hook）；当两条记忆对同一工具/约定给出相反指令时，模型会任意择一或折中破坏构建。

**三层分工与剪枝 SOP**：
- **手写规则层（`AGENTS.md` / `CLAUDE.md`）**：仅放稳定构建命令、仓库约定与按需文档索引；
- **自动记忆层（`MEMORY.md` + 主题文件）**：严格将 `MEMORY.md` 控在 170 行 / 21KB 预警线内、按“丢失代价”降序排列单行指针，细节下沉主题 `.md`，禁止逐条记录已完成 TODO 或明文密钥；
- **仓库事实层（Git commits / ADR / 测试）**：项目级架构决策与可复现工作日志随代码入仓（可经 `git diff` 审计与单行删除）。
- **参考离线门禁**：`MEMORY.md` `<50` 行时直接人工定期修剪；多主题记忆包或 Monorepo 指令面（`--agent-docs`）可用 [`check_memory_rot_gate.py`](../experiments/agent-memory-rot-gate/check_memory_rot_gate.py) 查 `>200` 行／`>25KB` 截断、疑似密钥、主题与仓根 `/...` 死链、过期代码路径及同主语冲突规则（实验与未评明细见[跨模块试跑](research/2026-12-12-memory-rot-gate-chain-trial.md)与[Monorepo 四仓实测](research/2026-12-18-monorepo-memory-ts-pbt-vitest-and-vram-oss-trial.md)）。
- **未验证边界**：长周期多模型线上自动记忆准确率，以及向量库记忆层与纯 Markdown 索引的同题配对胜负，本仓标为**「未验证」**，详见[跨会话记忆腐化与静默截断核查记录](research/2026-12-12-agent-memory-rot-and-truncation-audit.md)。

**依据**： [Claude Code Memory 官方文档](https://code.claude.com/docs/en/memory)（2026-12-11）、[`anthropics/claude-code#57574`](https://github.com/anthropics/claude-code/issues/57574)（2026-05-09）、[MemDev-Bench（OpenReview）](https://openreview.net/forum?id=nyjeTpcRHY)（2026-09-15）、[DEV Community 仓库化交接实践](https://dev.to/aws-builders/keeping-your-ais-memory-in-the-repository-work-logs-and-commits-that-let-work-continue-when-the-2oa8)（2026-12-06）与[本仓核查记录](research/2026-12-12-agent-memory-rot-and-truncation-audit.md)（核实 2026-12-12）。

## Codex 续接：压缩后保留目标，不等于目标继续支配行动

先按[现行检查点](decisions/context-management.md#跨压缩或新会话检查点保留下一步用得上的内容)核压缩后的首个实际动作。**能准确复述目标却只总结或停止，查续接／停止，不继续加记忆。** 高缓存命中、零 reasoning token 仍可能慢，要另查延迟。只有出现具体跨会话检索缺口才考虑外部记忆。见[固定来源与审查](research/2026-10-10-codex-continuity.md)，核实 2026-10-24。

## 来源

- [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- 官方文档：[Best practices](https://code.claude.com/docs/en/best-practices)、[Memory](https://code.claude.com/docs/en/memory)、[Large codebases](https://code.claude.com/docs/en/large-codebases)
- Codex `codex-rs/core/src/agents_md.rs`、`codex-rs/config/src/config_toml.rs`
- 指令研究：表 §2.2 的原文与[复核记录](research/2026-10-13-context-study-reassessment.md)；记忆与压缩研究：表 §4.2 的固定论文版本
- [liao.gg：Agents don't need memory, they need documentation](https://liao.gg/blog/agents-dont-need-memory)（[HN](https://news.ycombinator.com/item?id=49945933)）
- Harness 开销实测：[Systima](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)（72KB 指令文件让每次请求多约 2 万 token）
