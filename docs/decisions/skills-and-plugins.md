# 该装哪些 Skill 与插件

**🟡 先用已有能力；缺精确事实就给资料，缺执行能力才补工具，重复且有价值的流程才做 Skill。** 如果问题是已装的扩展没有生效，先修实际加载或执行，不靠再装一套解决。以下候选均按任务试用，不是统一必装清单。

## 现在选什么

| 当前任务 | 先用的最小入口 | 何时值得增加能力 |
|---|---|---|
| Agent 总写旧 API 或忽略依赖补丁 | [实际消费版本的包内源码、类型、说明](#先定位实际依赖再选文档或源码)；版本用法读官方原文 | 🧪 反复查精确版仍费力才试 [Context7](#版本-api用官方-context7-插件明确选版本)；缺目标版本或须外发专有代码则不用 |
| 不清楚如何组合库 API 或缺产品质量依据 | [作者的具体入口／包内窄配方](#领域配方先读安装包不为一项知识装整套流程)，例如 TanStack Router `search-params` | 🧪 仅在原生查资料仍漏重要做法时试领域 Skill，不为一次阅读装插件 |
| 反复定位定义、查调用者或需要编辑完整方法 | 原生搜索、IDE／LSP；跨文件修改核实际调用者 | 🧪 缺所需符号编辑才试 [Serena](#符号编辑与完整流程只为实际增量留下它们)；只要短文本修改不必替换整方法 |
| 需求或架构确实未定 | [只读调查、澄清会改变行为的决定](planning-and-tests.md)，已有决定就直接做 | 🧪 需要复用组织化澄清时才在 Claude Code local scope 试 Superpowers；⛔ 不为明确小 bug 默认装整套或强制全局流程 |
| 团队反复做检查、发布准备或迁移 | 项目已有命令、生成器、Skill 和触发条件 | 反复缺同类知识/执行顺序才试窄 Skill；机械规则交现有检查；确需共同分发多个组件才打包插件 |
| 共享 Skill 误触发或描述占空间，暂不想删除 | Claude Code 用 [本地可见性覆盖](../05-skills-and-plugins.md#skill-visibility-override)：手动保留用 user-only，仅保留名称用 name-only，暂停用 off | 不改团队共享正文；新会话核实际可见状态，市场插件走插件管理 |
| 已安装却读不到、运行失败或结果不对 | [按实际断点找原因](#installed-skill-diagnosis)，先查宿主、来源/版本、实际正文和调用结果；共用 Skill 查[实际安装路径](#skills-linked-parent) | 不盲重装/再加流程；已生效但无收益时才比较保留、缩窄或撤回 |

**给 Agent 的起手提示（按实际问题替换方括号）：**

```text
为 [具体任务] 保留 [真实完成条件]；当前缺口是 [错误、反复耗时或明确质量目标]。
先查实际依赖版本与已有资料、原生工具、项目 Skill／MCP。
够用就直接完成；否则只建议能补这个缺口的一项能力，说明来源、作用域及所需 MCP／Hook，先不安装。
若已有工具未生效，定位第一处失效；用现有相关测试或真实操作验结果。
```

**需要判断扩展值不值，先有真实验收，再谈比较。** 两组[同题研究及其相反结果](../13-frontier-radar.md#流程包还是原生)分别测试真实缺陷修复和定向复审，不是 OpenSpec 或整个项目周期的结论。若只是一次明确任务，直接给现有事实/工具即可；反复有实际失败或希望优化明确的成本、质量目标，才按[下面的增删对照](#adoption-by-observed-gap)评估。

**装扩展前核分发来源，不能只看同名插件或版本号。** 保存取得包的市场／官方入口、版本与可核验标识，更新时也检查来源；遇到安全公告再比对其准确范围。已命中事故的机器不以“升级／卸载成功”结案，先按[分发事故核查](../10-security.md#extension-distribution-incident)处理。这个门槛不要求没有缺口的项目另装扫描器，也不把扫描无报警当安装许可。

团队流程借用 OpenAI Agents SDK 的按改动触发和 Sentry JavaScript 的入 Git 共享，不复制整包。跨客户端分发确有维护负担，再看 [dotagents 候选](../collaboration/archive/inbox-through-2026-11-25.md#2026-10-27dotagents-的项目级-skill-分发)。

**依据**：[OpenAI Agents SDK `AGENTS.md`](https://github.com/openai/openai-agents-python/blob/cd26bbbc52847845fde73b9952b51e62e2bcbdc0/AGENTS.md)、[Sentry JavaScript `agents.toml`](https://github.com/getsentry/sentry-javascript/blob/c125a5da2e6b7d916a5880f65876cddfee96c56d/agents.toml)（2026-10-28 核实）。

<a id="skills-linked-parent"></a>
## 共用 Skill：安装成功，还要读到客户端那份

**已知父目录软链接导致断链，先试包含修复的 `skills` 1.9.0，再考虑复制。** 先看 `skills --version`，用 `skills use <实际 Claude 安装路径>` 读正文；仅 `list` 有名字不算成功。对单个已审阅的 Skill 重装后再读，健康链接不必改。

同一隔离 Linux HOME，1.7.4 双客户端安装退出 0，实际 `use` 退出 1；用 1.9.0 原地重装，保留父子链接，`use` 退出 0，正文逐字节一致。暂不能升级且确认是旧版断链，再对单项用 `--copy`；独立副本要显式更新。见 [v1.9.0 修复](https://github.com/vercel-labs/skills/releases/tag/v1.9.0)与[完整旧版对照及新版复验](../../experiments/skills-linked-parent/README.md)。未跑模型采用。

<a id="manual-skill-port"></a>
**Claude 手动 Skill 交给 Codex：只偶尔读，直接给 `SKILL.md` 路径；要在两端菜单点名调用，才分发完整目录。** 保留 Claude 正文头部的 `disable-model-invocation: true`；在 Codex 发现目录 `.agents/skills/<技能名>/` 中，把 [两行手动配置](../../templates/generic/.claude/skills/task-decisions/agents/openai.yaml) 放到与 `SKILL.md` 同级的 `agents/openai.yaml`（已有文件只合并 `policy` 下这一项）。给 Claude 的项目副本放 `.claude/skills/`；别以为移走正文或全局关闭 Skills 就能兼顾两端。

用 `task-decisions` 验收：在 Claude 消息开头输入 `/task-decisions`，在 Codex CLI 输入 `$` 并从列表选 `task-decisions`，请它为一项真实改动选验收方式；另开干净会话只改一个明确的错字，不应加载这份 Skill。只需资料时保留直接读文件的退路；该配置控制自动选用，不是工具权限。

**一手依据（2026-12-25 核）**：[Codex 的显式调用配置](https://learn.chatgpt.com/docs/build-skills#optional-metadata)、[Claude 触发控制](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill)。[社区实例](https://github.com/mattpocock/skills/issues/163)：使用者报告普通实现任务误选手动流程，维护者在 [#551](https://github.com/mattpocock/skills/pull/551) 同时保留两端配置。官方契约和上游修复不等于本仓模板已经在两端跑通；本次未验双端模型调用。

**Codex 已启用 Skill，不等于识别了它声明的 MCP 依赖：**
- **元数据位置**：保留 `SKILL.md` 共享正文，将 Codex 专用的 `dependencies.tools` 写入同目录 `agents/openai.yaml`（写在 `SKILL.md` frontmatter 中会被静默忽略且不报错）。
- **核验方法**：通过 app-server 对真实项目目录调用 `skills/list`（传 `cwds` 与 `forceReload: true`），确认返回体包含 `dependencies.tools` 而非只看 `enabled: true`（依据：[官方元数据格式](https://learn.chatgpt.com/docs/build-skills#optional-metadata) · [Issue #62717](https://github.com/openai/codex/issues/62717)，2026-11-21 在 `0.171.0` 实测确认）。

<a id="pnpm-project-skill-distribution"></a>

**已有 pnpm 项目确需把一份 Skill 随依赖交给多个客户端，才试 12.11 起的项目级分发。** 一次性读配方直接从消费包读；全局安装、`dlx`、`deploy` 不生成项目 Skill 链接。先核锁定来源、正文与目标客户端目录，再批准；纯 Skill 包才按[固定版本的试用命令](../../experiments/pnpm-skill-distribution/README.md)操作。同一包同时请求执行构建脚本时，不用包名一次全批。安装命令上的禁用脚本／pnpmfile 选项不会延续到后续 `approve`。

**按批准记录 → 实际链接正文 → 客户端真实任务逐层验收。** 安装退出 0 可能仍待批；批准退出非零也可能已写权限。失败先回读配置和链接，别覆盖手工内容或按链接名前缀猜来源。调整 `skills.dirs` 会改变整个项目的投影范围；按来源撤回也可能同时撤掉构建许可。依据：[pnpm 分发](https://pnpm.io/agent-skills)、[审批](https://pnpm.io/cli/permissions)，2026-11-24 核读；[12.11.0 Linux 固定试验](../../experiments/pnpm-skill-distribution/README.md)实跑 13 条命令，含两类失败及恢复，未验客户端实际加载或模型收益。

<a id="cursor-synced-skill-owner"></a>
## Cursor 云端 Skill：同步会搬位置，Automation 是另一入口

**👀 同一份 Skill 还要供 Claude 使用时，先保现有本地来源；需要项目云任务的部分可放项目 `.cursor/skills/<名称>/SKILL.md`，不要把个人同步当作原目录的镜像。** 入库前检查权限与内容，项目成员会读到它，且作用域只在该项目。

个人同步开启后，Cursor 将内容迁入 synced storage，使用的是那里的一份；完成后从 `Customize → Skills` 打开并编辑。继续编辑原同名目录可能不生效，原目录被迁走也会让指向它的 Claude 链接失效。**已卡住且改过文件时，先保全现存副本并比较，不通过反复开关恢复。** 关闭会把存储中的版本搬回，不只是停止上传。原报告中 macOS Trash 留有被替换版本，用户据此补齐恢复；这不是产品已修复或通用云备份保证。

**Automation 不加载个人 synced Skills，即使选 `Run as Me`。** 为 Automation 提供 Skill，应把它放在该任务选定仓库的 `.cursor/skills/`，再在实际运行中验证。手输名称或等 `/` 菜单显示不能补上运行时缺失；官方帖先前“只是自动补全”的回答已撤回。

**依据**：[官方同步与 Automation 契约](https://cursor.com/docs/skills)、[十月共享 Skill／覆盖旧副本报告及员工澄清](https://forum.cursor.com/t/sync-skills-for-cloud-agents-overwrote-local-cursor-skills-with-an-old-snapshot-then-hung-at-50-of-50/174945)、[Automation 原反馈与纠正](https://forum.cursor.com/t/cursor-automations-dont-see-custom-user-skills/174578)。2026-10-31 核原文；覆盖报告环境为 Cursor 3.24.18／macOS 15.7.9。

<a id="openspec-pi-discovery"></a>
<a id="pi-与-codex-共用-openspec保留生成文件只限定-pi-的加载"></a>
## Pi 与 Codex 共用 OpenSpec：升级后先撤旧排除

**OpenSpec 2.x 不沿用 Pi 的旧排除。** 2.0 起的项目安装统一用 `.agents/skills/`，不再生成 `/opsx:*`。从 1.x 升级先保全改过的内建 Skill 和附加文件，跑 `openspec update --dry-run` 看将改什么；需要两个客户端从项目读取就用 project scope。用实际客户端核 `openspec-propose`：Pi 用 `/skill:openspec-propose`，Codex 用 `$openspec-propose`。

**2.5.0 实际安装：先决定项目还是全局范围。** 本仓用官方 npm 发布包在两个隔离 HOME 初始化 Codex＋Claude：未指定范围的初始化生成 7 个全局共享 Skills；在隔离配置显式设 `openspec config set skillsScope project` 后，新项目生成 7 个 `.agents/skills/` Skill 与 Claude 链接，没有旧命令文件。该命令会改 OpenSpec 的全局范围偏好；已有项目先核 `openspec/config.yaml` 的 `skillsScope`，`openspec update --dry-run --json` 的全局和项目计划都要读（项目范围的预览仍列出可能的 `globalSkills` 写入）。更新 CLI 不会自动更新已安装的 Skill；保全本地修改，再决定是否实际更新。

**精简时保留决定性边界。** 2.5 的 Apply 将罕见路径改为按需参考（官方约 1900 → 850 词）；Explore 同时恢复此前被精简掉的同名 change 创建失败即停和按真实 artifact 路径取文件。实际 2.5 新建同名 change 第二次退出 1；生成的 Explore 参考明确要求失败即停，并从 `resolvedOutputPath` 取路径；Apply 合成任务文件返回 1/2 完成及 `trackingFiles`。这是工具契约和生成内容实测，不是模型遵从、提速或更优流程的对照。见[2.0](https://github.com/Fission-AI/OpenSpec/releases/tag/v2.0.0)、[2.5](https://github.com/Fission-AI/OpenSpec/releases/tag/v2.5.0)及[CLI 文档](https://github.com/Fission-AI/OpenSpec/blob/v2.5.0/docs/cli.md)（2026-12-31 核并运行，未启动 Codex/Claude 模型）。

OpenSpec 1.16.0 → 2.1.1 的真实临时迁移保留 6 个共享 Skill，移除 6 个旧 Pi 命令与 6 个旧 Pi 技能副本。Pi 1.4.0 的 SDK 实际读取：留着旧排除是 0 个，撤掉后 6 个，冲突 0。仅仍用 1.15／1.16 且确认是同名双份的项目，保留[旧版窄排除](../../experiments/openspec-pi-discovery/README.md#哪种选择保留原入口)。见[升级边界](https://openspec.dev/docs/upgrade-to-2)、[2.1.1](https://github.com/Fission-AI/OpenSpec/releases/tag/v2.1.1)及[迁移实测](../../experiments/openspec-pi-discovery/README.md#openspec-2-upgrade-recheck)。未执行模型工作流或 Codex 客户端。

<a id="intent-pnpm-global"></a>
## pnpm 全局装过 CLI，Intent 却找不到 Skill

**Intent 0.3.6／0.5.6 在 pnpm 11 全局列表为空时，先查 `pnpm ls -g` 指到的实际包根。** 每次 `list`／`load` 都用同一个 `INTENT_GLOBAL_NODE_MODULES`；两个根分别查，不拼接，也不改来源限制。[复制命令与实测](../../experiments/intent-global-discovery/README.md#reader-single-root-intent)在实验页，项目依赖不走这个兜底。

## 先定位实际依赖，再选文档或源码

**✅ 查实际行为，从调用方追到已解析包、项目补丁和具体模块；查版本用法，再看官方文档或 Context7。** Zed 的 `reqwest` 实际是重命名 fork，Vite 也有依赖 alias／patch，同名版本不能替代实现定位。

手上已有可构建项目时，沿消费者的实际依赖边核包名、版本、来源和补丁；要判断行为，再读实现并跑当前 target／feature 的消费者检查。[Cargo／jq 离线定位命令与 opensrc 实例](../../experiments/opensrc-ref-integrity/README.md#cargo-resolved-dependency)区分了同名的 blocking／异步 `timeout`。其他生态用项目自己的解析入口。依据：[Zed fork](https://github.com/zed-industries/zed/blob/57c7b10ece671185a8863515667ee5248c6f0d53/Cargo.toml#L864-L872)、[Vite alias／patch](https://github.com/vitejs/vite/blob/e954a9cda0b5254be495a937333a0be1b8503d8f/pnpm-workspace.yaml#L13-L22)。

## 版本 API：用官方 Context7 插件，明确选版本

**查版本文档仍费力时，先在 Claude Code 的插件市场确认来源与组件；若只给自己在当前仓库试用，到该仓库的 shell 显式指定 local scope。** 已有同名 MCP 就沿用；其他客户端看 [Context7 官方入口](https://github.com/upstash/context7)。

```sh
claude plugin install context7@claude-plugins-official --scope local
```

local 安装不等于云会话已安装；在实际工作的客户端检查连接。该市场条目的固定配置是远程 HTTP MCP，无需本地 Node.js；只传通用问题、库名和版本。沿 `resolve-library-id` → 返回列表中的完整版本 ID → `query-docs` → 核对 Source 原文 → 编译／测试；缺目标版就回官方原文或已安装源码。

**依据**：[官方安装与作用域](https://code.claude.com/docs/en/plugins/install#choose-an-install-scope)（first-hand，2026-12-30 重核；未安装）、[市场固定配置](https://raw.githubusercontent.com/anthropics/claude-plugins-official/ab024cdcfa7ca80be204acd4907656ba5a968589/external_plugins/context7/.mcp.json)，2026-10-28 重核。本仓 [10-23 精确版本查询](../research/2026-10-22-frontier-trials.md#context7精确版本查询实试)通过；10-27 用已完成的 [testmon 任务](../../experiments/testmon-outer-coverage/README.md)复核时，所需 coverage 6.5.0／7.8.2／7.17.0 未收录，沿用对应版源码。

## 领域配方：先读安装包，不为一项知识装整套流程

**已有 TanStack Router，要让筛选在详情、返回和分享链接后保留，先读包内 `search-params`。** 以下 Bash／Zsh 命令都在你自己的应用目录执行：该目录的 `package.json` 声明了 `@tanstack/react-router` 且已安装依赖，不是本仓的 `experiments/tanstack-url-state`。Node 解析从消费包出发，不要求传递依赖提升到根目录。

先在应用目录确认实际安装版本，只读、不安装。`pnpm list` 默认只列直接依赖，看不到传递依赖 `router-core`，pnpm 项目要加 `--depth Infinity`（或改用 `pnpm why @tanstack/router-core`）：

```sh
# npm 项目
npm ls @tanstack/react-router @tanstack/router-core
# pnpm 项目
pnpm list --depth Infinity @tanstack/react-router @tanstack/router-core
```

再从消费包解析传递依赖并只读配方。Node 从 `@tanstack/react-router` 自身的安装位置解析 `@tanstack/router-core`，不假设顶层 hoist：

```sh
node --input-type=commonjs <<'NODE'
const { createRequire } = require('node:module')
const { dirname, join } = require('node:path')
const { existsSync, readFileSync } = require('node:fs')

let routerPkg
try {
  routerPkg = require.resolve('@tanstack/react-router/package.json')
} catch {
  console.error('缺依赖：当前目录解析不到 @tanstack/react-router；按项目原方式安装后再读取，本入口不下载。')
  process.exit(2)
}

const routerVersion = JSON.parse(readFileSync(routerPkg, 'utf8')).version
const router = createRequire(routerPkg)
let corePkg
try {
  corePkg = router.resolve('@tanstack/router-core/package.json')
} catch {
  console.error(`已安装 @tanstack/react-router@${routerVersion}，但解析不到它声明的 @tanstack/router-core。`)
  process.exit(3)
}

const coreVersion = JSON.parse(readFileSync(corePkg, 'utf8')).version
const skill = join(dirname(corePkg), 'skills/router-core/search-params/SKILL.md')
console.log(`@tanstack/react-router ${routerVersion}`)
console.log(`@tanstack/router-core ${coreVersion}: ${corePkg}`)
if (!existsSync(skill)) {
  console.error('已安装该版本，但包内未附 search-params Skill；按对应版本的官方指南或源码核对。')
  process.exit(4)
}
process.stdout.write(readFileSync(skill, 'utf8'))
NODE
```

按退出码区分：`2` 是应用目录缺 Router，先按项目原方式安装，读取入口不下载；`3` 是 Router 已安装但解析不到它声明的 router-core，核对版本与依赖声明；`4` 是该版本包内未附此 Skill，改读对应版本的官方指南或源码；`0` 且输出正文才是读到。读取成功只说明正文进了终端，不等于 agent 自动加载或模型遵守，也不会触发下载或执行配方。

配方组合 `retainSearchParams` 与 `stripSearchParams`：已应用条件从 URL 读，未提交输入另存草稿，清空时显式给默认值。沿应用原有的测试／构建命令验收详情／返回／清空／历史前进后退／分享恢复；本仓同题的[可复制任务与实现](../../experiments/tanstack-url-state/README.md#窄-skill-的复制入口)无需新增 schema 库或全局 hooks。

**依据**：[TanStack 作者 Skill](https://github.com/TanStack/router/blob/6b9fe6d29552270836c511bc9b343d73541f4424/packages/router-core/skills/router-core/search-params/SKILL.md)，2026-10-28 重核固定源码。本仓 10-23～24 手动加载 core 1.171.39 的配方，在上述示例通过测试、构建与真实 Chrome 操作；Skill 元数据仍标 1.171.15，兼容性按当前源码和测试接收。本次入口独立复核覆盖合成提升、嵌套、符号链接布局和缺失分支；真实 pnpm 安装未独立复验。自动触发与收益对照未测。

**官方示例仍让 Agent 漏掉必做项，再单独对照厂商提供的领域能力。** [Stripe 自评](https://stripe.dev/blog/stripe-integration-evals-methodology#detailed-results)用 69 个集成场景、每组重复两次；同题固定首条消息、模型和客户端，两组都可搜网页。Codex GPT-6.1 Sol 加上 Stripe 的 Skill＋MCP 后，所有必做项均通过的比例从 39.0% 升至 50.7%，但每次评估从 6.1 增至 6.5 分钟、$0.51 增至 $0.61，即使网页搜索几乎消失。它只评对话和生成文件，未运行生成的集成，超时不计入评分，也不能分辨 Skill 和 MCP 各自的作用。自己采纳前，先列必须通过的业务行为，用同题两组跑项目的真实流程，把超时、耗时和总成本都记下来；别用少搜网页代替验收。

## 符号编辑与完整流程：只为实际增量留下它们

**Serena 只在宿主缺所需符号操作时试。** 按[实试入口](../../experiments/serena-symbol-edit.md#研究记录固定环境与执行细节)配置项目与语言，先读 `initial_instructions`；2.1.1.dev0 新配置默认 REPL，独立符号工具需 `--agent-interface tools`。读当前正文再替换、审 diff、跑测试；同方法并发先协调，旧正文可能覆盖新修改。原核实 2026-10-24～27。

**Serena 首次跨文件 rename 只改定义时，先核已知调用者与真实 diff，再跑现有相关类型检查。** 不完整就改用能证明结果的已有原生工具或包含修复的版本。固定 TS 复现中，先查引用由1/13到13/13，单等15秒无效；截至12-28最新稳定v2.1.0尚未包含40911d1。[实际复现、修复与三类语义编辑失效](../research/frontier/maintenance.md#semantic-edit-consumer)（社区一手，2026-12-28 核；本仓未试该修复）。

**Vue 接口查询报 LSP `-32601` 时，先核 Serena 版本。** 上游 [#2242](https://github.com/oraios/serena/pull/2242) 已修，包含该提交的版本不再叠加本仓旧补丁；截至 11-20，最新稳定版 v2.1.0 还不含修复。能用已有 IDE／TS 查询就先沿用，按[Vue 实试](../../experiments/serena-vue-implementation/README.md)核一条真实接口查询；11-20 合并提交定向复跑 55/55，未验模型或 IDE 客户端。

**首次在 Claude Code 试 Superpowers：** 在目标仓库启动 `claude`，用官方入口 `/plugin install superpowers@claude-plugins-official` 打开详情，核新增组件后选 **Install for you, in this repo only（local scope）**。project scope 写入供协作者共享的仓库配置，不是个人试用。按安装摘要完成加载，再在普通终端运行 `claude plugin list` 核版本、作用域与启用状态。其他宿主按[官方安装入口](https://github.com/obra/superpowers/blob/v7.0.1/README.md#installation)，勿套用 [Claude 的作用域](https://code.claude.com/docs/en/discover-plugins#choose-an-install-scope)。

**已装 Superpowers，先经 `using-superpowers` 选择适用 Skill：** 清楚的小 bug 不必进入完整设计流程，但仍按适用的调试、测试 Skill 修复并回归；需求未决用 `brainstorming` 设计并取得批准；已有计划且不需逐任务独审，用 `executing-plans` 在当前会话实施，保留整分支审查与测试。需要逐任务接收才选子代理流程；不需访谈时明确退出问答。

<a id="ecc-search-first"></a>
<a id="ecc-search-first复用提醒不是整包安装理由"></a>

**已有项目方法能先查复用，就不为 search-first 装整套 ECC。** [Inspector 同题事后对照](../../experiments/ecc-search-first/README.md)两路都找到现成解析器，也都因空值契约不兼容而不采用；没有新增可用候选，未测前瞻效率或模型收益。

Luca 9 月 iOS 实践保留 Superpowers、Context7、Serena，也清理闲置扩展；V2EX 使用者既报告小改动被流程拖慢，也认可详细计划便于交给另一模型实施。

**依据**：[Superpowers 7.0.1 适用 Skill 入口](https://github.com/obra/superpowers/blob/v7.0.1/skills/using-superpowers/SKILL.md)、[设计入口](https://github.com/obra/superpowers/blob/v7.0.1/skills/brainstorming/SKILL.md)、[inline 执行](https://github.com/obra/superpowers/blob/v7.0.1/skills/executing-plans/SKILL.md)、[Luca 配置](https://www.lucavallin.com/blog/how-i-actually-use-claude-code)、[V2EX 正反反馈](https://v2ex.com/t/1227194)；2026-10-28 重核安装／作用域、适用 Skill／设计入口与反馈；inline 原核实 2026-10-26。详细分流见 [24](../24-community-workflows.md#2-superpowers重点看-skill-之间怎样衔接)。

<a id="installed-skill-diagnosis"></a>

## 已安装却没用起来：先分客户端，再核正文

| 客户端 | 显式入口与先查项 |
|---|---|
| Claude Code | `/` 菜单选完整名称并放消息开头，如 `/插件名:技能名 @path/to/file`；核项目作用域、启用状态、是否允许手动调用；[远端 MCP Skill](../05-skills-and-plugins.md#remote-skill-trust) 要另查服务来源与会话支持 |
| Codex CLI／IDE 本地 Skill | `/skills` 或 `$` 选择；核当前目录到仓库根的 `.agents/skills`、元数据和启用状态 |
| ChatGPT 桌面 | `@` 选择独立或插件 Skill，核对应来源是否可用 |
| ChatGPT 网页／手机 | `@` 选择启用插件内的 Skill，排除 `Desktop only`；只有本机独立文件则用桌面端，或打包为支持该客户端的插件 |

Claude Code 在项目或插件里完全找不到某个 Skill，而文件又在：先看 `/status` 是否点名这个文件。[v2.1.340 发布说明](https://github.com/anthropics/claude-code/blob/v2.1.340/CHANGELOG.md#21340)记录了超过 64 KB 的 YAML 头会让宿主跳过整个文件；确认命中才缩短头部，把长资料移到引用文件。这个字节上限不是正文的任务预算。

Codex 官方扩展从 CLI `/plugins` 或桌面 Plugins → OpenAI 查详情，安装后开新会话；IDE 当前支持本地 Skill、尚不支持插件。Claude Code IDE 审文件时显式给文件与选区；2.1.311 修复过面板漏带输入，旧版尤其要核实际传入内容。

**按[第一处缺证的环节](../research/frontier/task-and-context.md#effective-skill-release)修，不先重装。** 名称只证明发现；正确版本的必要正文/有效工具返回才证明本轮拿到对应知识或能力；宿主记录证明加载，真实任务与项目检查证明行为。证据不可见就记未确认，不把复述当启动加载。失败保留客户端／版本、技能名、来源／作用域与原始错误：缺 `description` 修元数据；Claude 的 `Shell command failed for pattern "..."` 表示该次正文未进入上下文，先查注入命令实际输出；调用失败先查宿主权限与真实进程结果。写入失败先核副作用，权限拒绝先停该动作。

**Claude Code 的 linked worktree 更新报最新，分开核安装和使用。** 先核目标路径与 scope 对应的[登记和缓存中的变更文件](../../experiments/claude-plugin-worktree-update/README.md#核对自己的目标目录只读)，再在目标会话验原任务。不要靠 `plugin update` 或 `plugin details` 单独判定：2.1.330 只更新主 checkout，连未更新的独立仓库也能列出新版组件，登记和缓存仍旧。[实跑对照](../../experiments/claude-plugin-worktree-update/README.md#21330复验)核实 2026-11-22，未跑模型。

**依据**：[Claude 调用与生命周期](https://code.claude.com/docs/en/skills#where-you-write-the-skills-name)、[动态命令失败](https://code.claude.com/docs/en/skills#when-an-injected-command-fails)、[OpenAI 客户端与发现](https://learn.chatgpt.com/docs/build-skills)、[插件范围](https://learn.chatgpt.com/docs/plugins)、[Codex 发现接口](https://learn.chatgpt.com/docs/app-server#skills)；2026-10-28 核实。Codex CLI 0.164.0 隔离探针仅验发现、元数据／文件缺失和刷新恢复；各 GUI／CLI 完整任务调用待验。Claude IDE [修复](https://github.com/anthropics/claude-code/blob/08c6a4f5121ae140d3c1b5c96e3e5ae53587b54b/CHANGELOG.md#L83)与[用户对照](https://github.com/anthropics/claude-code/issues/102799)（2026-10-27 核）。

<a id="adoption-by-observed-gap"></a>

## 已经能做完，还要留这个扩展吗

**🧪 删旧流程先做一次单因素复跑。** 找最近一条冗余 AGENTS 指令或 Skill 步骤（新增工具则找它应解决的真实缺口），固定原任务、模型、客户端、权限及验收，一路原生／现行配置，一路只增删这一项。比较质量、必要行为、到接收的成本/返工/等待；旧能力或真实验收退化则恢复或缩窄，不能为了节省 token 删除必要检查。

- 已有能力本来就能做成：先看总成本与人工投入，不能用工具使用次数、少搜索几次证明收益。
- 新能力应该补漏：需要真实验收抓到原失败，也要确保已能做的邻近任务不变差。若候选没实际生效，保留该次结果并查有效输入，不把原生替代成功冒充采用。
- 想测的是流程而非额外定位信息：两组给同样已经知道的事实，别让带 Skill 的组独享答案线索。

[OpenAI 维护建议](../research/frontier/readings/openai-maintenance.md)和 [Anthropic 客服对照反例](../research/frontier/readings/anthropic-unhobbling-harnesses.md)支持先拆单项重复操作（2026-12-25 核，一手；客服数字不能套用于代码）。完整对照与正反证据：[实际输入](../research/frontier/models-and-evals.md#effective-eval-input)、[保留旧能力](../research/frontier/models-and-evals.md#cross-task-harness-retention)、[流程包/增审](../research/frontier/models-and-evals.md#process-package-comparison)。本段为待试选择，不改既有采用状态。

Skill 提供做法，MCP 提供能力，插件打包分发。更多宿主差异看 [05](../05-skills-and-plugins.md)，浏览器、数据和运行能力看 [04](../04-mcp.md)。
