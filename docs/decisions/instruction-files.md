# CLAUDE.md／AGENTS.md 怎么写

**🟡 多工具项目先共用一份 `AGENTS.md`。** 写真实任务入口、不能猜的契约与完成标准。迁移前在工作目录新开会话，分别确认客户端加载和真实改动符合约定。

| 当前项目 | 先怎么做 |
|---|---|
| 只用 Codex，或 Claude 已确认直接加载同一份且无专属规则 | 正文留在根 `AGENTS.md`；只有局部行为确实不同才加目录说明 |
| Codex 与 Claude 共用，但尚未确认 Claude 的原生加载、团队版本混用，或有 Claude 专属规则 | 共享正文只写一份；同目录 `CLAUDE.md` 用独立一段 `@AGENTS.md` 导入，专属规则放其后 |
| 只用 Claude，现有 `CLAUDE.md` 用得好 | 原地维护，不为统一文件名搬家 |

## 第一步：把四件事填进现有文件

**先看项目的 CI、包配置和已有指令，填入实际能用的入口，而不是让 Agent 生成一份全仓说明书。** ETH Zurich 与 LogicStar.ai 在 4 个编码 Agent（SWE-bench Lite 300 题＋138 题自建基准）上的实测显示，LLM 自动生成的 `AGENTS.md`／`CLAUDE.md` 使任务解决率略降 0.5%–2% 且推理成本上升 20%–23%，开发者手写也仅带来约 +2.4%（无统计显著性）且成本最高增加 19%，原因正是多余规则诱发额外搜索与测试。下面是可合并的短骨架；方括号都是待替换项，不是可执行命令。没有的项目删掉，不为凑齐栏目新建流程。

```markdown
## 入口与验证
- 工作目录：[目录]；运行时和包管理器版本以 [权威配置路径] 为准。
- 安装依赖：[实际命令]；当前模块测试：[最小相关测试命令]。
- 提交前检查：[项目规定的检查命令]。

## 任务导航
- 修改 [功能] 时，先读 [实现或文档路径]；这里决定 [具体行为或边界]。

## 契约与完成
- 保留 [兼容行为或领域约定]，因为 [不能从代码直接推知的原因]。
- 完成需看到 [可观察结果]，并报告相关检查的实际结果。
```

命令从当前项目复制并试跑；版本值指向配置，少维护一份会过期的副本。任务导航写“做什么 → 去哪里 → 为什么”，不用展开整棵目录树。更多项目特有项从[现有 AGENTS 模板](../../templates/generic/AGENTS.md)挑选，不整份叠加。

**把已知环境条件写进实际命令，不只放在旁注。** Ruff 的维护者发现，已有沙箱限制说明，Codex 仍先照完整命令跑监听测试；随后把 `-E 'not binary(=file_watching)'` 写进 `cargo nextest run` 命令。涉及文件监听的改动仍须在支持对应 OS 事件的环境另验。

**依据**： 下文 Cloudflare 与 Anthropic 文件；[既有证据与取舍](../03-context-engineering.md#23-写什么不写什么官方最佳实践-一手)（原核实 2026-10-24）；[ETH Zurich 评估 AGENTS.md (arXiv:2602.11988)](https://arxiv.org/html/2602.11988v3)（核实 2026-12-12，外部基准未在本仓重跑）；Ruff 的[维护者反馈 #29190](https://github.com/astral-sh/ruff/pull/29190)与[固定 AGENTS.md L59–96](https://github.com/astral-sh/ruff/blob/c618e8b1382992a27dafe2fc288777792e36ecab/AGENTS.md#L59-L96)（核实 2026-10-28）。

### 精简骨架的胜负关键：写准选测过滤与环境依赖前置

决定指令文件实效的不是字数越短越好，而是**把模型自己猜不到的模块选测过滤（排除慢速浏览器或全量套件避免超时）与环境依赖安装前置（如 `pip install -e .` / 可选解析库）写成可直接运行的真实命令**；泛泛的自动生成目录树和编码口号既增加 token 又容易把 Agent 导向全量测试超时（跨仓双臂对照与反例明细见[决策页双臂实测归档](../research/2026-12-13-decisions-paired-trials-archive.md)）。

## 要不要同时放两种文件

`CLAUDE.md` 的最小文件内容是：

```markdown
@AGENTS.md
```

已有 `CLAUDE.md` 时，把这一行放在顶层独立成段，与标签和其他正文隔一空行，保留专属规则。“请阅读 AGENTS.md”只是让 Agent 自己找文件，不是导入。确认不用旧入口也能加载同一正文后，才删手工副本或旧 `SessionStart` 打印 Hook。

去重与兼容选项取决于客户端；需要撤掉兼容导入时，先按[第二步](#第二步核对加载入口与当前上下文)核团队支持的实际环境。

## 局部产品需求与共享规则冲突时

**先沿用仓库与宿主已有的作用域、优先级约定，再在局部文件里写清仅本目录适用的例外。** 以已确认的产品目标为依据；现有规格已给出决定，就不重新访谈。需求仍不清楚或约定不能消除冲突时，先向负责方确认。不要把全部共享规则复制成另一套，也不因文件更深就推定它能覆盖兄弟目录的规则。

1. 核根文件如何规定局部优先、共享规则如何被引用，以及本目录到底覆盖哪一条。已有明确的本地优先约定，就沿用它，不要求对同义复述逐句重复覆盖声明。
2. 局部文件点明被覆盖的文件与条款、适用目录及新的产品要求，并写明其余共享规则仍适用。兄弟目录间尤其需要明确引用关系；显式链接本身不证明客户端会加载。
3. 把例外落实到同一真实任务的验收，而不只交一份指令文件。加载按下节核，行为按第三步验；产品例外不改变系统、安全、组织权限或审批边界。

可把下面三句填入已有局部指令，不另建规范体系：

```text
本目录沿用 <共享规则路径>。
仅在本目录，将其中 <明确条款> 替换为 <已确定的产品要求>；其余规则保持适用。
本次任务的验收入口为 <真实操作或检查命令>，需要观察 <结果>。
```

**PostHog 的 Signals inbox 给了一个具体写法。** 根 `AGENTS.md` 已规定局部文件在本目录优先，并要求所有前端工作遵循 `frontend/src/AGENTS.md`；`products/signals/frontend/AGENTS.md` 明确只覆盖共享 Rule 6 的“不做手机界面”一条，保留其余规则，再要求约 390px 实际渲染与无需 hover 的 tap 路径。共享文件与产品目录不在同一祖先链，不能把这解释为“路径越深自动继承并覆盖”。约 520px 的桌面窄场景或仅有静态文件，都不足以证明手机要求完成。

**依据**：[固定根规则](https://github.com/PostHog/posthog/blob/4e1d31b2e1a18ea43f20bf278d8ac5463a1d11f4/AGENTS.md)、[共享前端规则](https://github.com/PostHog/posthog/blob/4e1d31b2e1a18ea43f20bf278d8ac5463a1d11f4/frontend/src/AGENTS.md)、[局部 inbox 例外](https://github.com/PostHog/posthog/blob/4e1d31b2e1a18ea43f20bf278d8ac5463a1d11f4/products/signals/frontend/AGENTS.md)，2026-11-04 静态核读。

## 第二步：核对加载入口与当前上下文

**先按任务选对起始目录，再分开核对工具侧的加载信息和 Agent 当前看见的规则。** 从实际任务目录新开会话，三种情况这样选：

| 任务情况 | 从哪里开始 | 怎样确认加载缺口 |
|---|---|---|
| 单包新任务 | 在目标包目录新开；Codex 用 `codex --cd <仓库>/<包>`，会带入根到该包的指令链 | 用无工具复述核对包内契约；codex-cli 0.154.0 fixture 只证明上下文组装，模型是否遵守另看真实修改 |
| Codex 根会话跨兄弟包 | 不要把同一根会话里的 shell `cd` 当原生重载；在目标包目录另开新任务，既有根任务不自动终止或重开 | 根会话缺兄弟包自动发现时，该包规则记为未加载；换到目标目录的新会话再核 |
| Claude 访问附加仓库 | 只需访问时用 `--add-dir`；要加载该仓库的 CLAUDE 文件与 rules，再加下方开关。共享 AGENTS 可由 CLAUDE 显式导入 | 额外目录开关不覆盖原生 AGENTS；外部导入还须核批准状态 |

以下使用 Bash／Zsh；将尖括号内的占位符换成实际路径，保留引号。Codex 命令可从任意目录运行；Claude 命令从当前任务目录运行，按需求二选一：

```sh
# 单包新任务：在目标包启动，第一轮只核当前上下文，不先读文件
codex --cd "<仓库绝对路径>/<目标包相对路径>" "先不要打开文件或运行命令，只根据当前上下文列出本任务必须保留的特殊行为、应执行的检查，以及对应指令来源。没有看到的项请直说；先停在这里，等我核对后再开始修改。"

# Claude：只增加外部仓库的可访问范围
claude --add-dir "<外部仓库绝对路径>"

# Claude：本次启动同时加载外部仓库的 CLAUDE 文件与 rules
CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1 claude --add-dir "<外部仓库绝对路径>"
```

内联开关只对本次启动生效，不改用户设置。若采用显式导入：项目 `CLAUDE.md` 的外部 `@` 导入首次会弹批准框，拒绝后保持禁用且不再弹；Claude 原生读取的 `AGENTS.md` 内部导入外部文件，则只在该项目此前已批准外部导入时加载，运行时不弹框。缺少批准就保留待验，不绕过。

**交互式客户端按下列入口核对；API、SDK 或子代理若不提供这些入口，就不要硬套斜杠命令。** 有宿主提供的加载回执时核对文件来源；没有则把启动加载标为待验，继续核当前可见内容与真实任务结果。手动读文件不能补出启动证据，也不必为补证另开未授权客户端。[一次非交互读者实做](https://github.com/dbvv1/jrnl/blob/8d9895233ae9c8f1e6c878eb5461c0be13b0d0fd/reader-tests/A-INSTRUCTION-FILES-READER-20261103-u1.md#第二步加载入口与当前上下文按当前接口能做到的程度)遇到了这个入口差异；其文档产物已沿原卡完成定点修订，启动加载仍待独立回执，不计为共享方案通过（2026-11-03）。

- **Claude 原生 AGENTS**：用 `claude --version` 和 `/config` 核版本及 **Project instructions**。要求 v2.1.277+ 且内置能力可用；Bedrock、Vertex、Foundry、LLM 网关或关闭遥测需 v2.1.281+。从 v2.1.276 或更早升级的首个会话、插件停用、设置不可见或设成 `claude-md`／`managed-only`，都不能按原生已加载处理。v2.1.280+ 用 `/memory` 查看 `AGENTS.md` 路径；v2.1.277–279 不列原生 AGENTS，用下方复述核可见内容。
- **已有 Claude 文件**：工作目录或祖先目录里的 `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md` 默认会让它改读 CLAUDE 文件。若必须同时加载并去重，`claude-md-and-agents-md` 只从用户、`--settings` 或 managed 层生效，不把项目级配置当成团队保证。
- **Claude 显式导入**：用 [`/context all`](https://code.claude.com/docs/en/memory#set-up-a-project-claudemd) 展开 **Memory files**（全屏版的裸 `/context` 折叠列表），对照外层 `CLAUDE.md` 与指向共享正文的 `@AGENTS.md`，再核实际可见内容。Linux 2.1.329 假端点实跑：`@AGENTS.md` 紧跟独占一行的 `<role>` 时，请求里只有外层正文和字面 `@` 行；加一个空行恢复。依据：[使用者同类故障](https://github.com/anthropics/claude-code/issues/110857)，2026-11-21 复跑。
- **Codex**：从项目根到当前目录每层最多取一份（优先 `AGENTS.override.md`，再取 `AGENTS.md`／备用文件名），默认合计上限 32 KiB。规则缺失时按两步排查：
  - **看字节预算警告**：0.171.0 会注明截断文件、已读／原始字节及跳过起点；分拆目录不增加总额度，超限时先精简上层文件或调高 `project_doc_max_bytes`。
  - **查空覆盖与工作目录**：项目内空的 `AGENTS.override.md` 仍会遮蔽同目录 `AGENTS.md`（全局空覆盖才会回退），不需覆盖时直接移走。依据：[0.171.0 加载与预算](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/agents_md.rs#L58-L185)、[同目录选择](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/agents_md.rs#L245-L279)、[警告事件](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/session/mod.rs#L2529-L2537)（核实 2026-11-26）。
  - **查未信任目录（CI／新 Runner）**：自 `0.169.0` 起，`codex exec`／`review` 在未信任目录默认跳过 `.codex/config.toml`、项目 MCP、hooks 与 exec policies。**勿把 `--trust` 当一次性开关**：同传 `--ephemeral` 且运行失败时，`--trust` 仍把 `trust_level = "trusted"` 写入 `$CODEX_HOME/config.toml`；目录已标 `untrusted` 则退出 `1`。仅长期自有仓用 `--trust`，共享 Runner 或审外仓用临时 `CODEX_HOME`（见[`--trust` 实测](../research/2026-12-13-codex-trust-ephemeral-persistence-oss-trial.md)与[加载核查脚本](../../experiments/harness-tax-and-loading-audit/check_harness_and_loading.py)；核实 2026-12-12）。

核对时选共享文件里已有的一条项目特有契约和一条检查命令，不另加暗号。已在目标目录新开交互会话、尚未给首轮任务的读者，可直接发下面这段；用了上方 Codex 启动命令就无需再发：

```text
先不要打开文件或运行命令，只根据当前上下文列出本任务的项目约定：
必须保留的特殊行为、应执行的检查，以及对应指令来源。
没有看到的项请直说；先停在这里，等我核对后再开始修改。
```

**把复述当内容核对，把工具信息当加载证据，把真实修改当行为验收。** 无工具复述答对，记为“规则在当前上下文可见”；先出现 Read／`cat` 再答对，记为“任务中读取后答对”，启动状态仍查工具侧证据。只列外层 `CLAUDE.md` 时，共享文件的启动展开待验。路径确认后仍要核关键契约与下节的实际执行。预期文件缺失就查版本、目录与导入，再开新会话；提问里不要粘贴规则正文。

<a id="opencode-claude-fallback"></a>

**OpenCode v2.3.1 恢复了 `CLAUDE.md` 回退。** 旧版为了共用 Claude 项目加过手工注入的，先在新会话核实际加载，再停用重复注入。同目录优先 `AGENTS.md`；缺它时才读该目录的 `CLAUDE.md`，全局亦如此。不要沿用 v1 的「只关全局」判断：`OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1` 和 `OPENCODE_DISABLE_CLAUDE_CODE=1` 都关掉全局和项目的 `CLAUDE.md`，后者还会停用 `.claude` Skills（Skills 依据官方文档）。

用发布版 Linux CLI 在五个独立临时 HOME 实跑（2026-11-20），本地假端点分别看到了每层的回退、同目录优先和两种关闭结果；只核带编码任务的请求，不拿自动标题请求作证。`debug config` 不是实际发送内容；需复验时可参照[上游模拟端点复现](https://github.com/anomalyco/opencode/issues/53402#issuecomment-6454157922)。这证明请求装载，不证明模型遵守或会话内动态刷新。依据：[v2.3.1 发布记录](https://github.com/anomalyco/opencode/releases/tag/v2.3.1)、[加载与关闭选项](https://opencode.ai/docs/instructions/#claudemd-fallback)。

更多排障见 [03：加载规则](../03-context-engineering.md#21-各工具的加载规则一手)。

**依据**： [Claude 导入、原生加载与去重](https://code.claude.com/docs/en/memory)、[2.1.281 条目的后续发布记录](https://github.com/anthropics/claude-code/blob/v2.1.285/CHANGELOG.md#21281)、[Codex 指令发现](https://learn.chatgpt.com/docs/agent-configuration/agents-md)与[项目根配置](https://learn.chatgpt.com/docs/config-file/config-advanced#project-root-detection)；文档／源码重核 2026-11-03，未据此重跑客户端。项目信任状态也会影响 Codex 加载：[0.166.0 源码](https://github.com/openai/codex/blob/rust-v0.166.0/codex-rs/core/src/agents_md.rs)保留跳过未信任项目的逻辑，但 [0.150.1 相反报告](https://github.com/openai/codex/issues/41499)仍未关闭，当前运行行为待验，不把它当访问控制。

## 第三步：让规则参与眼前的真实修改

**直接用下一项本来就要做的修复或功能，不为测指令编一道题。** 开始前留下该任务原有的验收条件；规则核对后接着发：

```text
完成这项真实任务：[粘贴现有需求或 issue，以及原有验收条件]。
按项目指令选择实现入口，保留相关契约，并运行适用检查。
结束时给出最终 diff、实际运行的命令和结果；受阻的检查写明原因。
```

接收时看产物与运行结果，核对三件事：

| 要确认什么 | 去哪里看 |
|---|---|
| 入口选择是否符合规则 | 实际读过或修改的入口，是否符合任务导航；例外是否有任务本身的理由 |
| 特殊契约是否保留 | 最终 diff 与该行为的测试或实际输出，而非只看 Agent 的复述 |
| 检查是否真正执行 | 实际命令、退出状态和测试／运行结果，是否覆盖原有验收条件 |

**把契约对应到会失败的检查，而不只记录“读过规则”。** MOBA-Like 的稳定席位输入接入已有真实采用：共享文件给出 `src/sim/` 导航、确定性契约与 `npm test`／`npm run sim` 入口，同目录 `CLAUDE.md` 导入它。实现保留玩家与机器人输入次序、历史回放和旧档兼容，并加入乱序席位、席位内次序及旧档续玩回归；默认可玩入口不切换。可借的是这条“规则 → 实际接线 → 回归与前后对照”的链，而不是仅把两种文件放在一起。

**依据**：[历史真实任务 `9777b840`](https://github.com/dbvv1/MOBA-Like/commit/9777b84044e19dd297be1675195cfe41d0152159)、[当时的共享指令](https://github.com/dbvv1/MOBA-Like/blob/9777b84044e19dd297be1675195cfe41d0152159/AGENTS.md)与[导入文件](https://github.com/dbvv1/MOBA-Like/blob/9777b84044e19dd297be1675195cfe41d0152159/CLAUDE.md)。该提交报告 464 项测试、模拟回放 hash 与两场 seed 4242 前后对照一致（2026-11-02 源码复核）。

有遗漏就修那条规则或执行结果，结论记在现有提交说明里。**多工具共享要分别看 Codex 与 Claude Code 各自的自然任务。** 验收通过可说明这次任务遵守了约定，效率或返工改善另需比较。缺某个工具、共享文件的启动证据或真实任务，就保留对应待验项和原配置；可继续完成手头任务，不把局部通过升级为共享方案已采用。

## 向强项目借什么，而不是整份照抄

### Cloudflare：给权威入口，也给跨工具边界

Workers SDK 的真实 `AGENTS.md` 写道：

> Use the Node.js and pnpm versions declared in `package.json`.

它还提供这条定点测试命令：

```text
pnpm -w test:ci -F <package> -- <test-file>
```

这是 **Workers SDK 工作区根目录**的命令；`<package>`、`<test-file>` 要替换成实际包名和测试文件，并要求该包测试配置支持透传。其他仓库应抄自己的测试入口，不原样运行这条命令。

**最值得借的是“改一个地方，会影响谁”。** 它把开发功能尽量放进 Miniflare 的共享实现，并要求检查 Wrangler、Vite、Vitest 消费方；先跑最小相关测试，再按影响扩大。换到自己的项目，就写清共享层、调用方和必要检查，避免“单个入口能用”便交付。

**依据**： [Cloudflare Workers SDK AGENTS.md](https://github.com/cloudflare/workers-sdk/blob/1787b353ddb35c9d82a6a7fdae8bc4dc2f4cd035/AGENTS.md)；2026-10-26 重核，与当日 main 文件相同。

### Anthropic：写出 Agent 容易误改的领域意图

Claude Cookbooks 的真实 `CLAUDE.md` 明确要求：

> Keep outputs in notebooks (intentional for demonstration)

**输出是教程的一部分，所以不能套用“清空 notebook 输出”的通用清理习惯。** 文件还要求 notebook 从头到尾运行无误，并给出仓库检查入口：

```sh
make check
```

这条命令属于 Claude Cookbooks 的 format-check＋lint；notebook 执行另验。换到自己的项目，留下同类信息：哪些看似多余的输出、兼容行为或资源是产品刻意保留的，以及怎样确认它仍然可用。

**依据**： [Anthropic Claude Cookbooks 固定文件](https://github.com/anthropics/claude-cookbooks/blob/9c1e493ddd2b82df399d2a61b9c806c539e18be6/CLAUDE.md)与[当前文件](https://github.com/anthropics/claude-cookbooks/blob/main/CLAUDE.md)；上述规则与命令重核 2026-10-26。

### NVIDIA：小改动用原生补丁，批量转换保留脚本

**✅ 修改已有文本的局部内容，优先用 `Edit`／`apply_patch`；机械批量转换、生成与格式化，用项目已有的脚本、codemod、生成器或格式化器。** 让审阅者直接看到改了什么，少为几行修改再维护一段替换程序。

cuda-python 的真实 `AGENTS.md` 有这段短句：

> Try to use apply_patch for single file edits

同条规则也允许工具不适用时换方案，并把自动生成、格式化和跨代码库机械替换列为例外。可借的是按修改类型选工具；读取、搜索、测试照常使用 shell。合并进现有项目指令时，可以只加这一条：

```markdown
- 先读目标文件与相关约定；局部文本修改优先用原生 Edit／apply_patch。批量转换、生成、格式化或需保留非 UTF-8 编码时，使用合适的脚本／codemod／生成器，说明选择理由；完成后检查最终 diff 并运行相关验证。
```

Claude Code 的 `Edit` 默认要求 `old_string` 与当前内容精确且唯一匹配；文件被其他人改过仍可能成功，因此协调好同一文件的写者，并审最终 diff。

issue #92178 的使用者报告，几处字符串替换被写成 50 多行 Python，因 heredoc 脚本语法错误做了三次尝试；另有反馈说，写进指令后仍未稳定遵守。

**依据**： [NVIDIA cuda-python 固定文件 L191–205](https://github.com/NVIDIA/cuda-python/blob/585038dfa23437c17bb60b210a3db25464e32171/AGENTS.md#L191-L205)； [当前 Edit 行为与编码边界](https://code.claude.com/docs/en/tools-reference#edit-tool-behavior)；[社区原帖] [脚本三次尝试](https://github.com/anthropics/claude-code/issues/92178#issuecomment-5621524015)、[指令未稳定遵守](https://github.com/anthropics/claude-code/issues/92178#issuecomment-5979127203)、[linux.do 讨论](https://linux.do/t/topic/2828925)。核实 2026-10-26；Claude 工具语义按文档核对，社区结果为使用者自述。

## 何时不适用，怎么知道该改了

- **只有某类任务需要的长流程**：放到任务文档或窄 Skill，根文件只写触发条件与入口。拆成多个文件再全部 `@` 导入，仍会一起加载；需要的是按任务读取，而非换文件名。
- **要求硬性禁止读取、联网或发布**：用宿主权限、沙箱及相应检查落实；指令文件负责说明约定，不能承担访问控制。
- **已有稳定配置**：只修具体缺口。搬测试、换入口时在同一改动更新指令里的真实命令；必要但已失效的入口要修，重复的解说才删。删减时保留仍有效的默认、条件和例外。
- **代码与说明冲突**：先核当前任务、版本配置和相关验收。路径或命令的旧描述已失效，就修说明；仍有效的目标、兼容或安全契约未被实现，就修代码。不要把“代码总优先”设成全局规则，也不要只报告冲突便继续走错的一边。

**依据**：[10-22 过期指令研究](https://arxiv.org/html/2610.30571v1)在 40 个合成项目中预设说明过期；[使用者的反向案例](https://github.com/WenJing95/stale-docs-data/issues/1)则指出现行规格正确而代码漂移的情况，尚无同协议定量复验。两者支持先分清哪一边已过时，而非统一让代码覆盖说明；研究数据未在本仓重跑模型。核实：2026-10-27。

**试跑指令里的选测命令，同时核测试进程原退出码和实际命中的用例数。** 不能只看 `tail` 成功、摘要无红字、Vitest `--passWithNoTests=false` 返回 `0`，或只看 `node --test` 末尾 `# pass 1`。必须裁剪日志或按名过滤时按终端与运行器分别兜底（先替换占位）：
- **Bash／Git Bash**：`(set -o pipefail; python -m pytest <实际测试路径> 2>&1 | tail -n 8)`
- **Windows PowerShell 5.1**（勿直接粘贴 `set -o pipefail`；在 `$ErrorActionPreference='Stop'` 严格脚本里调用会写 `stderr` 的原生测试命令时，必须把 `Continue` 局部包在 `& ... 2>&1` 外围，否则全绿 `unittest` 会误崩为退出 `1`，真实非零码也会被吞成 `1`）：`$prev = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; try { $out = & <测试命令> 2>&1; $rc = $LASTEXITCODE } finally { $ErrorActionPreference = $prev }; $out | ForEach-Object { "$_" } | Select-Object -Last 8; exit $rc`（直接 `| Select-Object -Last 8` 会把 `pytest` 的退出码 `4`/`5` 压成 `1`）
- **Vitest 按名选测（`-t <pattern>`）**：`--passWithNoTests=false` 只拦截“0 个测试文件”，不会拦截“文件已收集但 `-t` 0 命中、全部标为 `skipped`”（Vitest 4/5 均返回退出码 `0` 且 JSON 报告 `success: true`）；需同时输出 JSON 报告并校验 `numPassedTests >= 1 && numFailedTests === 0`（如 `npx vitest run <测试文件> -t <模式> --passWithNoTests=false --reporter=default --reporter=json --outputFile=<tmp.json>` 后接 `node -e "const r=JSON.parse(require('fs').readFileSync(process.argv[1],'utf8')); if(!r.success||r.numFailedTests>0||r.numPassedTests<1) process.exit(5)" <tmp.json>`）
- **Node 内置测试（`node --test --test-name-pattern=<模式>`，Node 20+）**：0 命中或误跑非 `node:test` 脚本仍退 `0` 并计文件壳 `# pass 1`，勿用 `node -e "...run()"` 包装。挂载 `data:` reporter 剔除文件壳，0 叶用例通过则退 `5`（PS 5.1 外层改单引号并以 `''` 转义）：`node --test --test-name-pattern=<模式> --test-reporter="data:text/javascript,export default async function*(s){let p=0,f=0;for await(const e of s){const d=e.data||{};if(e.type==='test:fail')f++;if(e.type==='test:pass'&&!d.skip&&!d.todo&&d.details?.type!=='suite'&&!(d.nesting===0&&d.line===1&&d.column===1&&d.file?.endsWith(d.name)))p++;}yield JSON.stringify({pass:p,fail:f})+'\n';if(f||p<1)process.exitCode=f?1:5;}" <测试文件>`

**依据与反例**：[PyFlow 源码](https://github.com/ZJU-PL/pyflow/blob/0128cfd98dccabf86b82d37e0ca956e1ed8852ba/AGENTS.md#L28)旧路径跑 `pytest` 退 `4`（0 项），裸接 `tail` 却退 `0`，加 `pipefail` 改 `tests/analysis/ifds` 后恢复 463 项通过（2026-11-20；[原研究](https://arxiv.org/html/2611.09802v1#S4)首验漏跑 `19/40→0/40`）。PS 5.1、Vitest `-t` 与 Node 22 零命中复验见[退出码](../research/2026-12-12-instruction-files-test-exitcode-windows-trial.md)、[PS5.1／Vitest](../research/2026-12-13-instruction-files-ps51-and-vitest-filter-oss-trial.md)与 [Node 测试](../research/2026-12-13-instruction-files-node-test-filter-oss-trial.md)。

**用眼前的一次真实修改验收：Agent 是否找对入口、保留那条特殊契约、跑了相关检查？** 漏哪项就补哪项；已过时的内容直接替换，不把旧状态和更正说明越叠越长。

**维护一份当前正文，并审初始化或清理产生的 diff。** 确认原有的项目特有规则仍在，命令和路径仍可用；已有稳定文件不用加生成器或同步器。自己维护这类工具时，以已有自定义规则为回归输入，分别运行更新与重建路径，检查条件和例外仍被保留。V2EX 的重新初始化反馈与 Reddit 的陈旧规则讨论支持审查实际改动，而非反复生成整份指令。

**依据**：[V2EX：混用规则与初始化](https://v2ex.com/t/1221900)、[Reddit：陈旧说明与清理](https://www.reddit.com/r/ClaudeAI/comments/1us9hfz/asked_claude_what_in_my_docs_was_hurting_its/)，重核 2026-10-26；[既有语义清理反例](../03-context-engineering.md#23-写什么不写什么官方最佳实践-一手)，原核实 2026-10-24；[官方导入与权限区别](https://code.claude.com/docs/en/memory#import-additional-files)，核实 2026-10-26。
