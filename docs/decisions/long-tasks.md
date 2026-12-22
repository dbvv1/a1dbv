# 子代理怎么组织，长任务怎样无人值守

**🟡 一位主 Agent 持有完整目标，独立工作按需委派；结果回来就核产物、整合并继续剩余工作。** 先用已有会话、Git 和项目检查。无人值守要有实际可用的接回入口，写下“下一步”不会自动唤醒 Agent。

<a id="从当前任务开始不重新搭工作流"></a>

## 1. 用当前需求起步

**先准备目标、项目入口和最终验收，再交给主 Agent。** 没有原生委派工具时，按同样验收串行做。要关闭本机，开跑前选可用的远端；本机任务需要电脑与客户端保持运行。

```text
目标：完成 <需求或 issue>，让 <用户> 能 <可观察结果>。
已知：保留 <必要行为与边界>；项目写域 <实现／测试／文档入口与已有结果>；验收 <真实命令或用户路径>。
首步核验：先跑 `git rev-parse HEAD`、`git status --short`、`git diff --stat` 与实际导入溯源（Python 核 `<pkg>.__file__` 及 `importlib.metadata.entry_points`，确认测的是当前工作树源码；若新克隆缺 `.dist-info`/`.egg-info` 致短名入口点失败，显式区分环境元数据缺口与代码缺陷，用隔离临时 `PYTHONPATH` 或显式模块路径验通，不在工作树内留下 `.venv`/`.egg-info`）。
交回：逐写域复核在途半成品，只做剩余工作；你负责最终验收，交结构化回执（① `HEAD` SHA 与实际改动清单；② 实际导入路径、环境元数据状态与完整测试退出码及新增用例名；③ 未覆盖／环境限制项；④ 卡住时的可接回产物与下一步）。
```

**方案依赖某个工具或特定客户端模型才成立，就用 Agent 将要使用的入口做一次最小真实操作。** 例如导出临时资产并读回，或派发 CLI 前跑 1 轮最小探针（如 `codex exec --ephemeral --skip-git-repo-check --model <目标模型> "Reply OK"`）；只看 `--version` 或“已授权”不算跑通。例如 2026-12-13 实测 `codex-cli 0.172.0` 的 `--model gpt-6.3-astra` 在 ChatGPT 账号下退 `1` 拒载，换 `gpt-6.2-sol` 退 `0`。失败时先修入口或显式回退并注明未覆盖项，勿悄悄换旧法再记入新路线；已覆盖入口直接复用。

**插件式 Python 包（依赖 `importlib.metadata` 解析 `[project.entry-points]`）在新克隆或新 Worktree 下常因缺少 `.dist-info` 导致短名加载报错，单文件直导包则无此限制。** 交接首步显式区分“缺少分发元数据”与“代码缺陷”，用仓外临时元数据目录配 `PYTHONPATH` 或显式模块路径验通，不在工作树内遗留 `.venv/` 或 `.egg-info/`。**依据**：2026-12-13 `Python-Markdown` 与 `bottle` 跨模块半成品交接双臂核查（文档构建与静态类型检查未纳入该轮）。

[《雪线回波》的本机记录](../collaboration/demo-trial-20261117.md#第六批11-24换生产手段用-blender-重做枪手和雪山)里，任务说明写了 Blender 可用，但执行环境实际没有它，旧阶段只能沿用代码生成。后来装好 Blender，从封存版另开一轮：方向会话在同机位确认雪山更细，这一轮共约 39 分钟，改后整关帧时 P95 却从 16.8 ms 到 33.3 ms。这个单例说明要核**工具真的运行**，产物再同时验质量与性能（2026-11-24 核公开实测记录）。

**只有确实要委派时，再核任务与当前写者。** 主 Agent 保有共享决定和最终验收；实施者按交接的写域工作。从项目已有记录、原调用和实际工作区核对；本仓用 [TASKS](../collaboration/TASKS.md) 与 [local-jobs](../collaboration/local-jobs/README.md)，其他项目用自己的入口。表上没登记不能证明没有写者；归属不清先交回负责人确认。短任务保留交接消息即可，跨会话沿用[现有交接模板](../../templates/generic/.claude/skills/handoff/SKILL.md)，无需另造台账。

<a id="按依赖决定怎么拆"></a>

## 2. 拆工作，不拆掉主线责任

| 当前需要 | 先选 | 交回后谁继续 |
|---|---|---|
| 小改动、步骤共享大量状态 | 一位 Agent 连续实现 | 原主线完成检查与交付 |
| 独立查代码、日志或风险 | 一处小定位由主线直接查；独立调查可委派，只收结论和证据入口。必须禁止写入时，用实际只读的执行入口 | 主线核事实，再作共享决定 |
| 几项可独立写入的实现 | 每个写入面一个写者，需要隔离时用 worktree | 主线按依赖整合并验最终版本 |
| 持续互相协调、自主认领共享任务 | 原生能力不够时再试 Teams 等编排 | 仍指定完整目标的负责人 |
| 跨进程保存在途工具调用 | 确有缺口才评估耐久宿主 | 先核调用是否完成，再决定续跑 |

**“只读调查”不是权限设置。** 原生 Codex 子 Agent 沿用父回合沙箱；父回合要写而调查者必须不能写时，用另一个受限入口，先核其能读、不能写。不靠角色名或提示词做隔离。见[原生子 Agent 的权限边界](../08-multi-agent.md#51-codex-子-agent配置作用域先于人数)。

**先对齐接口、数据含义和失败行为，再并行写。** 交接只给目标、必要输入、写域、验收、结果位置与停点；指定基线时交已核 SHA 并在首次写入前核对：
- **路径与写域隔离**：文件不同不代表决定独立；并行快照与子包中转须按路径段拦截父子目录前缀重叠（如 `packages/svelte/src` 与其子文件），Monorepo 子包冻结可用 `validate_relay.py --git-worktree --scope <子包>` 配合整树越界差量扫描（见[四仓实测](../research/2026-12-17-monorepo-jsonc-rootlink-and-scoped-relay-oss-trial.md)）；Windows 上仅靠 `path.resolve()` + `.toLowerCase()` 的队列仍会被 8.3 短路径绕过（见 [Cline 并发编辑实测](../../experiments/cline-parallel-edits/README.md)）。
- **worktree 共享状态隔离**：worktree 不隔离端口、数据库、依赖或共享 `.git/config`。直接 `git config` 会污染主树，并在 Windows 下改 `core.autocrlf` 时致关联树变脏、阻断 `worktree remove`；按树隔离须先开 `git config extensions.worktreeConfig true` 再用 `--worktree`。Git for Windows 屏蔽全局配置须用 `GIT_CONFIG_GLOBAL=/dev/null`，用 `NUL` 会退 `128`，见 [gh-stack 实测](../../experiments/gh-stack-submodule/README.md)。
- **环境与 Python 导入核验**：未跟踪资料各自准备；Python editable 开发须用测试解释器核实际模块路径，防在新树误测主检出（见[命令、wheel 与 namespace 边界](../08-multi-agent.md#11-python-worktree确认测试实际导入哪份代码)）。

**后续任务真被依赖卡住时，先交能开工的最小产物，不等整个子任务完成。** 例如先交固定接口、样例数据和一个已过的最小测试，带上版本、已有检查和仍会变的部分；消费方核完就开工，替换时通知对方，主线仍按同一最终验收规则收口。只在已有职责和写域内试，按首个可用产物、消费方开工、最终通过三个时点看等待是否减少，费用记整个任务。

依据：[DeLM v3 作者对照](https://arxiv.org/html/2606.10662v3#S3.SS5)在 10 项选定长任务固定两代理实现，撤掉提前交付后，相对单代理的提速从 Astra 的 1.54 倍和 Opus 的 2.02 倍降为 0.98 倍和 0.93 倍；[Astra 整题费用](https://arxiv.org/html/2606.10662v3#S3.SS1)则从单代理 $9.01 升至两代理 $13.65。论文按模型运行时间统计且每个代理各交完整解；仅借先交可用依赖的做法，不能预计项目的实际验收时间或成本，2026-11-22 核原文，未在本仓采用。

**启用 worktree 后，先核它从哪一个提交开始。**
- **核起点与祖先链**：首次回执用 `git rev-parse HEAD` 核固定基线；只需包含某上游提交时跑 `git merge-base --is-ancestor <必需SHA> HEAD`。返回非零（`1` 父链不连通、`128` 对象未取到本地）时，先查 `git rev-parse --is-shallow-repository`——浅克隆父链不全只能记未证实，先在完整历史检出核同一对 SHA。
- **基线不符处置**：保留现有改动、停写当前树，用 `git worktree add --detach <目录> <SHA>` 或 `-b <新分支> <SHA>` 另建隔离树（对主树已检出的同分支直接 `worktree add` 会退出 `128`），勿一律切最新 `main` 或因错误树缺文件改实现。

依据：[Hermes 旧锚点](https://github.com/NousResearch/hermes-agent/issues/146056)与[源码](https://github.com/NousResearch/hermes-agent/blob/aeb5a071069dbd85d85f2c8d44337f16df29d475/hermes_cli/kanban_db_workspace.py#L689-L704)（2026-11-21 实调确认落后两提交、漏[回归提交](https://github.com/NousResearch/hermes-agent/commit/26264afd174206eb3b2c5be3f4ea976a554c7a18)，按基线 SHA 另建即恢复；未验守护接续）；[Git 浅历史](https://git-scm.com/docs/shallow)实跑（只取两端退 `1`，补中间历史退 `0`）及 2026-12-12 Windows Git `2.56.0.windows.1` 复跑（见[实测](../research/2026-12-12-p1-cross-module-verification-guidance-trial.md#314-跨决策页实测long-tasksmd-git-worktree-与浅克隆基线核对原生-windows-git-2560)）。

已有 Git 和准备脚本够用就沿用。具体缺口才试 [Worktrunk 的依赖准备](../../experiments/worktrunk-ready.md)、[Portless 的端口与状态隔离](../../experiments/portless-state-isolation/README.md)或 [gh-stack 的依赖分支](../../experiments/gh-stack-submodule/README.md)。Teams 仍属实验功能，`/resume`／`/rewind` 不恢复 in-process 队员；普通具名子代理也可能互发消息，不能仅凭这一点选 Teams。

**依据**：[官方能力] [子代理与主循环](https://code.claude.com/docs/en/sub-agents#choose-between-subagents-and-main-conversation)、[Teams 比较与限制](https://code.claude.com/docs/en/agent-teams#compare-with-subagents)、[Pi Durable](https://earendil.com/posts/pi-durable/)，复核 2026-11-01；[使用反馈] [worktree 资料缺失](https://v2ex.com/t/1243449)，原核实 2026-10-26。工具试用范围与日期保留在对应入口，未比较整套编排的同任务收益。

## 3. 离开前，先看一次真实结果能否接回

**拿当前任务的第一个独立单元检查交接，不为测试制造中断或新建调度。** 用宿主已有且获准的运行入口，核以下三件事：

1. **工作确实执行。** 有本次工具返回、实际进程或新产物；只有 ready／running 标签不算。
2. **主线确实接收。** 结果回来后，主线实际读取产物和检查结果，作接收或返工决定；不是只看到通知、输入已送达或一句完成摘要。
3. **下一步确实开始。** 原目标还有剩余时，主线实际启动下一项实施或验收。保留原任务入口、版本和这一动作的证据，别把写下计划当已经续接。

只有前两项时，可把它当“一次后台任务已接回”；第三项尚无证据，就保留“持续自动续接未验”。本机需跨回合运行时，另核现有接收器／调度器是否保持工作、结果由谁接收；没有配置可用的触发入口就先按有人接回使用。不要靠不断发“继续”、重复派任务或增加权限补出一次伪无人值守测试。

恢复时按原入口查结果：

| 看到什么 | 先核什么 |
|---|---|
| 主会话退了，完成通知没回来 | 先查约定位置的固定产物和原写者，不凭成功恢复就重派 |
| 子代理列表只显示计时 | 打开原子代理详情，区分仍在运行、等待重试和已经失败 |
| 命令转入后台 | 留原 shell ID，等同一个进程的终态和退出码，不看外层 CLI 的退出码 |
| CLI 输出重定向到文件 | 留 stderr，核这是本轮新文件且内容完整；退出 0 不替代读回 |

[各工具的版本和复现场景](#接回故障的工具证据)按需查。Codex 侧聊不当作默认接回入口，关键结论和产物回原任务记录。

从另一台设备继续指导时，先区分[留在原主机与转移执行主机](../01-agents/codex.md#codex-remote-keep-or-transfer-host)。已有获准的 Codex app-server 和空闲原任务时，可用[原 UUID 非交互续接](../20-codex-long-horizon.md#codex-remote-resume-idle-thread)核一个剩余验收；不把这个入口当成关机恢复或自动唤醒。

<a id="旧写者状态未知时接收固定成果与接管旧树分开"></a>

需要换执行者时确认旧写者停止，再交同一写域。已正式交回的固定成果若允许独立接收，可以在新树审查整合；这不等于旧进程已退出，也不能跳过原任务明确规定的退出条件。跨宿主恢复用 [checkpoint-resume](../../templates/codex/.agents/skills/checkpoint-resume/SKILL.md)，恢复仍须实际读取当前记录和工作区。

**依据**：[宿主能力与边界](../08-multi-agent.md#21-启动与撤回后台不等于无人值守)，原核实 2026-10-15；[本仓状态实试](../../experiments/deepseek-superagent-receipt/README.md)，核实 2026-11-02：输入 delivered／read、assignment 与原任务完成分别处理（单轮接续案例见 §5）。

<a id="交出去什么收到后核什么"></a>

## 4. 接回产物，跑到真正的消费者

**先确认接的是当前任务和正确版本，再决定哪些检查要重跑。**

1. 对原目标、保留行为和撤回项，核实际 diff、基线、结果提交及其他在途写域。检查要求改动写域外的副本时，实施者交回失败输出和所需差量，由负责人确认归属，再同步或调整写域后返工，不删检查。
2. 看实际命令、退出码、原始输出、受检版本和环境；失败、跳过、零测试和未运行分开记。再按[产品承诺选最终入口与证据](verification.md#按产品承诺选证据)。要判断旧检查能否复用，或验交互下一轮、重启后读回，跟[实际消费者与差量检查](../20-codex-long-horizon.md#13-接收真实产物复用检查与消费者边界)，不只比检查器有没有改。
3. 当前宿主不能执行必需检查时，保留已验结果和未跑部分，把同一固定产物交给已有权限的合适环境补验；没有可用执行者就不算通过。只有实际观察到资源争用才错峰，不默认减并行或放宽超时。

<a id="parallel-worktree-semantic-integration"></a>

**两个并行 worktree 写域零重叠、各自测试全绿、且 `git merge-tree` 退出 `0`，仍可能在整合后立刻报运行时或导入崩溃。** 当写者 A 重命名／调整共享模块导出的符号或契约，而写者 B 在不重叠的新文件中继续引用基线旧契约时，三条前置信号都会给出假绿。把并行分支合入主分支前，按四步在隔离整合树验收：

1. **先用 `git merge-tree --write-tree` 做文本冲突预筛**，但不把它当通过信号。
2. **在独立游离 worktree 试合入（不污染主工作树）**：`git worktree add --detach <int-dir> <branch-A>`，进入 `<int-dir>` 执行 `git merge --no-commit --no-ff <branch-B>`。
3. **先按仓库实际布局与模块制式断定导入归属 `<int-dir>`，再跑整合后全量原生测试**：
   - **Node CJS**：断言 `require.resolve('./<entry>')` 落在 `<int-dir>` 内。
   - **Node ESM（`"type": "module"`）与 TypeScript（`src/` → `dist/`）**：禁在 ESM 中用 `require.resolve`（报 `ReferenceError` 且新 worktree 缺 `dist/`）或靠 `NODE_PATH` 指主仓（ESM 按规范忽略 `NODE_PATH`）。单包 TS 仓先在 `<int-dir>` 挂接主仓 `node_modules` 目录联接，在 `<int-dir>` 内跑 `tsc --noEmit` 与构建，再用 `node --input-type=module` 断言 `fileURLToPath(import.meta.resolve('./<entry>'))` 落在 `<int-dir>` 内后跑原生测试；零构建纯 ESM 仓（如 `ai/nanoid`）直接 `import.meta.resolve`＋`node --test`。
   - **pnpm Workspace Monorepo（`workspace:*` 跨子包）**：仅联接根 `node_modules` 会因 pnpm 不提升子包依赖报 `ERR_MODULE_NOT_FOUND`；但**严禁把含 `workspace:*` 的 `packages/<pkg>/node_modules` 整目录联接到主仓**（Windows 下 pnpm 的 NTFS Junction 写死绝对路径，会令 `@scope/utils` 解析静默逃逸回主仓旧代码）。正确做法：在 `<int-dir>` 跑 `pnpm install --offline --frozen-lockfile`，或新建子包 `node_modules` 并将各 `workspace:*` 联接到 `<int-dir>/packages/<dep>`，再用 `fs.realpathSync(fileURLToPath(import.meta.resolve('<workspace-pkg>/package.json')))` 断言落在 `<int-dir>` 内；仅当核实子包不含任何 `workspace:*` 链接（如 `@xyflow/system`）才可整目录联接。
   - **Python**：自动区分 `src/` 与扁平根布局（`root = (cwd / 'src') if (cwd / 'src').is_dir() else cwd`，不可把 `<int-dir>/src` 写死给 `markdown/`、`bottle.py` 这类扁平仓，否则来源校验会报 `AssertionError` 误杀），将 `PYTHONPATH` 显式指向 `root`（并设 `PYTHONNOUSERSITE=1`）断言 `Path(pkg.__file__).resolve().is_relative_to(root.resolve())`，防止沿用写者 B 的 `PYTHONPATH` 把坏整合测成假绿；若该仓全量套件在运行时通过 `importlib.metadata` 解析 `[project.entry-points]`，则在 `<int-dir>` 内建隔离虚拟环境做离线 editable 安装并补核 `distribution()._path`（见 [Python entry-points 实测](verification.md#已有补丁同一条回归要真正跑到旧新两份实现)）。
4. **整合树跑通全部原有＋新增测试后，再合入目标分支，并按状态清理临时整合 worktree**：若第 3 步挂接了 `<int-dir>/node_modules` 目录联接，**务必先解除联接（`unlink`）再删 worktree**，防止误伤主仓 `node_modules`。由于第 2 步 `git merge --no-commit --no-ff` 会留下 `MERGE_HEAD` 与暂存改动，直接执行 `git worktree remove <int-dir>` 会报 `rc=128` 失败。未做额外局部修改时先 `git -C <int-dir> merge --abort` 再 `git worktree remove <int-dir>`；若已在 `<int-dir>` 内试修或建了局部 `.venv_wt`，则用 `git worktree remove --force <int-dir>` 清理，不把未验整合或残留 worktree 留给主线。

**适用边界**：上述隔离整合四步覆盖单包 Node CJS／ESM／TypeScript、`pnpm` Workspace 跨子包及 Python `src/`／扁平布局；3+ 分支多路合并、`package.json`/lockfile 并发改动、数据库 schema 迁移与原生扩展编译仍须人工串行把关。**依据**：[跨模块语义整合实测](../research/2026-12-13-parallel-worktree-semantic-integration-oss-trial.md)、[Python 扁平布局与清理实测](../research/2026-12-13-parallel-worktree-flat-layout-and-teardown-oss-trial.md)、[Node ESM / TS 实测](../research/2026-12-13-parallel-worktree-node-ts-esm-oss-trial.md)与 [pnpm Monorepo 实测](../research/2026-12-13-parallel-worktree-pnpm-monorepo-oss-trial.md)；核实 2026-12-13。

<a id="接回之后走到当前目标的终点"></a>

## 5. 按原验收收口，不按回合收口

- **已回但未验收：** 当轮接收；有缺陷就向同任务给具体返工要求，不另派一份。
- **一个动作阻塞：** 留目标、原因和恢复条件，继续不依赖它的工作。
- **外部操作结果未知：** 按原请求查实际文件、提交或服务回执；已生效就只收结果，未知不重放；明确拒绝只停该动作，不换入口。
- **还有已授权的实施或验收：** 继续原目标；子任务结束不等于任务完成。
- **已满足全部验收：** 按授权交付。发布另回读实际目标与内容，CI 按该提交的真实运行报告；未查到运行记未确认，不用发布成功替代消费者验收。

**以下为按旧版步骤完成的真实接回与连续交付回执：**

| 旧版与实做 | 接回后验证了什么 |
|---|---|
| `b05cb560`：[Windows Bash 读者与云端接回](../../reader-tests/A-LONG-ROUTE-BASH-READER-20261113-u1.md)、[本机最终补验](../../reader-tests/A-LONG-ROUTE-BASH-READER-20261113-windows-final.md) | 原 108 个启动错误、8 项跳过；接回后修正相对 Bash 路径，最终同机四文件哈希与 `4564ed0c` 一致、Python 42 项和跨目录启动通过，缺 jq 的 1 项仍跳过。云端 POSIX 另验，不算 Windows 结果。[前置盘符任务](../../reader-tests/A-LONG-ROUTE-DRIVE-READER-20261112-u1.md#云端接回与实际采用2026-11-12-utc)范围不变。 |
| `fff2ea93`：[BMAD 组合补丁与消费者](../../experiments/bmad-migration-receipt/README.md#当前组合候选迁移后还要接着工作)，2026-11-11 | 按旧说明执行的两次 `memlog.py append` 都退出 0，却写回共享目录。主线补了从 `find.story_file` 定位各故事目录的指引，独立核读回；所测是合成迁移输入。 |
| `8b76f7db`：[离线门禁读者与接收](../../reader-tests/A-LONG-ROUTE-OFFLINE-READER-20261106-u1.md)，2026-11-06 | [03:33:12 UTC 回传](https://github.com/dbvv1/a1dbv/commit/f7ba71fca8d8461f889bca6cf685f8e2e17a38b5)，负责人 03:43 经既有定时检查启动接收，约十分钟（运行观察，非 Git 推断）。真实 npm 包的 Shell 阶段 10→8，自写脚本仍在；本机未跑完整 POSIX，云端定向 21/21、完整 20 阶段 551 例。[已采用](https://github.com/dbvv1/a1dbv/commit/39032d410abda40deeb8b162e9b01e28af54b9d0)，[当时托管运行查询](https://api.github.com/repos/dbvv1/a1dbv/actions/runs?head_sha=39032d410abda40deeb8b162e9b01e28af54b9d0&per_page=100)为 0。 |

其他只保留各自验收范围：[Memos](../../experiments/memos-reading-adoption.md)补了 raw Markdown 消费者，匿名路径部分验收（2026-10-25／31）；[Sphinx](../collaboration/local-jobs/A-PERFORMANCE-ROUTE-001.md)负结果后纠正前提继续 CLI 对比；[Foremerge 原任务](../collaboration/local-jobs/A-LONG-ROUTE-FOREMERGE-READER-20261101.md)的[读者](../../reader-tests/A-LONG-ROUTE-FOREMERGE-READER-20261101-u1.md)只验返回接收（2026-11-01，[已发布](https://github.com/dbvv1/a1dbv/commit/c735c8ed27334f2d4cc9218fece214fa8f83c41b)，托管 CI 未确认）。恢复机制见 [20 §3–4](../20-codex-long-horizon.md#3-完成条件来自验收原文不能由总结重新定义)。

<a id="什么情况不值得继续拆"></a>

**不值得继续拆时就合回主线。** 共享状态多、交接反复或主线已接不完时，用一位 Agent 连续完成。看遗漏、返工和最终结果，不用代理数、调用数或运行时长算收益。

### 子代理分派决策树与落盘回执完整性校验

```mermaid
flowchart TD
    A["长程复杂任务启动"] --> B{"支线是否只读探索或写入完全无重叠文件集?"}
    B -- "否: 强共享状态 / 频繁交叉依赖" --> C["保持单主线 Agent 分波次顺序推进 + 每波次 Git 提交"]
    B -- "是: 可解耦并行" --> D["并行派发子代理: 强制将完整产物落盘到固定路径"]
    D --> E["主线读取落盘文件 + 核对当前 Git Tree SHA"]
    E --> F["在真实消费者与全量门禁上实跑通过后才算接回成功"]
```

主线接收子代理或后台批次产物前，用一条短脚本核对「产物非空且位于本仓允许写域内（拦截 `.git`、AI 控制面、`.env*` 与符号链接/联接点）+ 绑定派发基线 `base_tree` 一致（未提交工作树或已提交分支 `--allow-committed` 均可逐项对账实际增删改）+ 工作区/分支无声明外改动 + 可选绑定 `--plan` 派发写集与 `--tree-receipt` 树验证收据」，杜绝空跑交旧文件、自报越权 `deliverables` 或跳测假绿被误收：

```python
#!/usr/bin/env python3
"""校验长任务子代理落盘回执契约：支持跨 linked worktree、已提交子分支 (--allow-committed)、派发计划写域 (--plan) 与树验证收据 (--tree-receipt) 联动。"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import unicodedata

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _strict_json_loads(raw: str, *, parse_float=None) -> object:
    def _no_dups(pairs: list[tuple[str, object]]) -> dict[str, object]:
        d: dict[str, object] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"duplicate key '{k}'")
            d[k] = v
        return d

    def _no_const(tok: str) -> None:
        raise ValueError(f"non-finite constant '{tok}'")

    kwargs: dict[str, object] = {"parse_constant": _no_const, "object_pairs_hook": _no_dups}
    if parse_float is not None:
        kwargs["parse_float"] = parse_float
    return json.loads(raw, **kwargs)
REQUIRED_KEYS = {"task_id", "base_tree", "deliverables", "checks_passed", "unverified_items"}
RECEIPT_EXCLUDES = (
    "**/.claude_review_state.json",
    "**/*pending_approvals.jsonl",
    "**/__pycache__/**",
    "**/*.pyc",
    "**/*.pyo",
    "**/node_modules/**",
    "**/.venv/**",
    "**/.turbo/**",
    "**/.cache/**",
    "**/.next/**",
    "**/.svelte-kit/**",
)
EPHEMERAL_DIR_NAMES = {"__pycache__", "node_modules", ".venv", ".turbo", ".cache", ".next", ".svelte-kit"}
SAFE_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template", ".env.dist"}
PRUNE_WALK_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
PROTECTED_DIRS = {".git", ".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
PROTECTED_CONTROL_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
PROTECTED_CONTROL_PAIRS = {
    (".github", "workflows"),
    (".vscode", "mcp.json"),
    (".github", "copilot-instructions.md"),
}


def _fold_posix(raw: str) -> str:
    segs = [
        unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg).casefold())
        for seg in raw.strip().replace("\\", "/").split("/")
        if seg and seg != "."
    ]
    return "/".join(segs)


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(path: Path) -> bool:
    is_junc = getattr(os.path, "isjunction", None)
    return path.is_symlink() or (is_junc is not None and bool(is_junc(path)))


def _has_symlink_ancestor(raw_path: Path) -> bool:
    abs_p = Path(os.path.abspath(str(raw_path)))
    for cand in (abs_p, abs_p.resolve()):
        for anc in (cand, *cand.parents):
            if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
                continue
            if _is_link_or_junction(anc):
                return True
    return False


def _is_ephemeral_queue(rel_posix: str) -> bool:
    p = PurePosixPath(rel_posix)
    low_name = p.name.lower()
    return (
        low_name.endswith("pending_approvals.jsonl")
        or low_name == ".claude_review_state.json"
        or low_name.endswith((".pyc", ".pyo"))
        or any(part in EPHEMERAL_DIR_NAMES for part in p.parts)
    )


def _is_protected_deliverable(rel_posix: str, allow_control_plane: bool = False) -> bool:
    folded = _fold_posix(rel_posix)
    parts = PurePosixPath(folded).parts
    if ".git" in parts:
        return True
    if allow_control_plane:
        return False
    if any(p in PROTECTED_DIRS for p in parts):
        return True
    for idx in range(len(parts) - 1):
        if (parts[idx], parts[idx + 1]) in PROTECTED_CONTROL_PAIRS:
            return True
    name = PurePosixPath(folded).name
    if name in PROTECTED_CONTROL_LEAVES:
        return True
    if name not in SAFE_ENV_TEMPLATES and (name == ".env" or name.startswith(".env.")):
        return True
    return False


def _matches_scope(rel_posix: str, prefixes: list[str]) -> bool:
    target = _fold_posix(rel_posix)
    for raw in prefixes:
        p = _fold_posix(raw)
        if p and (target == p or target.startswith(p + "/")):
            return True
    return False


def _parse_porcelain_z(raw: bytes) -> tuple[set[str], set[str]]:
    changed: set[str] = set()
    deleted: set[str] = set()
    tokens = raw.split(b"\0")
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if not entry:
            continue
        text = entry.decode("utf-8", errors="surrogateescape")
        if len(text) < 4:
            continue
        xy, path_str = text[:2], text[3:]
        if not _is_ephemeral_queue(path_str):
            changed.add(path_str)
            if "D" in xy:
                deleted.add(path_str)
        if "R" in xy or "C" in xy:
            if i < len(tokens):
                old_path = tokens[i].decode("utf-8", errors="surrogateescape")
                if old_path and not _is_ephemeral_queue(old_path):
                    changed.add(old_path)
                    if "R" in xy:
                        deleted.add(old_path)
                i += 1
    return changed, deleted


def _diff_against_base_tree(repo_root: Path, base_tree: str) -> tuple[set[str], set[str]]:
    subprocess.check_output(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "--end-of-options", f"{base_tree}^{{tree}}"],
        text=True, encoding="utf-8", stderr=subprocess.PIPE, timeout=60,
    )
    diff_raw = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "diff", "--name-status", "--no-renames", "-z", base_tree],
        timeout=60,
    )
    changed: set[str] = set()
    deleted: set[str] = set()
    toks = [t.decode("utf-8", errors="surrogateescape") for t in diff_raw.split(b"\0") if t]
    idx = 0
    while idx + 1 < len(toks):
        st_code, p_str = toks[idx], toks[idx + 1]
        idx += 2
        if _is_ephemeral_queue(p_str):
            continue
        changed.add(p_str)
        if st_code.startswith("D"):
            deleted.add(p_str)
    untracked_raw = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"],
        timeout=60,
    )
    for ut in untracked_raw.split(b"\0"):
        if ut:
            p_ut = ut.decode("utf-8", errors="surrogateescape")
            if not _is_ephemeral_queue(p_ut):
                changed.add(p_ut)
    return changed, deleted


def _worktree_cp_digest_and_ignored_sensitive(repo_root: Path) -> tuple[str, list[str]]:
    raw_g = subprocess.check_output(
        ["git", "-C", str(repo_root), "rev-parse", "--git-dir"], text=True, encoding="utf-8", errors="replace", timeout=60
    ).strip()
    raw_c = subprocess.check_output(
        ["git", "-C", str(repo_root), "rev-parse", "--git-common-dir"], text=True, encoding="utf-8", errors="replace", timeout=60
    ).strip()
    git_dir = Path(raw_g).resolve() if Path(raw_g).is_absolute() else (repo_root / raw_g).resolve()
    common_dir = Path(raw_c).resolve() if Path(raw_c).is_absolute() else (repo_root / raw_c).resolve()
    digest = hashlib.sha256()
    meta_roots = [("common", common_dir)]
    if git_dir != common_dir:
        meta_roots.append(("git", git_dir))
    for tag, mroot in meta_roots:
        info_dir = mroot / "info"
        info_is_link = _is_link_or_junction(info_dir)
        if info_is_link:
            digest.update(f"{tag}:info\0<link>\0".encode("utf-8"))
        for rel in ("config", "info/exclude", "info/attributes"):
            if rel.startswith("info/") and info_is_link:
                continue
            fp = mroot / rel
            if _is_link_or_junction(fp):
                digest.update(f"{tag}:{rel}\0<link>\0".encode("utf-8"))
            elif fp.is_file():
                digest.update(f"{tag}:{rel}\0".encode("utf-8") + fp.read_bytes() + b"\0")
        hooks_dir = mroot / "hooks"
        if _is_link_or_junction(hooks_dir):
            digest.update(f"{tag}:hooks\0<link>\0".encode("utf-8"))
        elif hooks_dir.is_dir():
            for hp in sorted(hooks_dir.iterdir(), key=lambda p: p.name):
                if hp.is_file() or _is_link_or_junction(hp):
                    body = hp.read_bytes() if (hp.is_file() and not _is_link_or_junction(hp)) else b"<link>"
                    digest.update(f"{tag}:hooks/{hp.name}\0".encode("utf-8") + body + b"\0")
    sensitive_on_disk: list[str] = []
    for dp, dirs, files in os.walk(repo_root):
        rel_dir = Path(dp).relative_to(repo_root)
        prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
        for d in sorted(dirs):
            if d in PRUNE_WALK_DIRS:
                continue
            if _is_link_or_junction(Path(dp) / d):
                rel_d = f"{prefix}{d}"
                if _is_protected_deliverable(rel_d, allow_control_plane=False) or d.lower() in {".github", ".vscode"}:
                    sensitive_on_disk.append(rel_d)
        dirs[:] = sorted(d for d in dirs if d not in PRUNE_WALK_DIRS and not _is_link_or_junction(Path(dp) / d))
        for fn in sorted(files):
            if fn == ".git":
                continue
            rel = f"{prefix}{fn}"
            if _is_protected_deliverable(rel, allow_control_plane=False):
                sensitive_on_disk.append(rel)
    for rel in sorted(sensitive_on_disk):
        fp = repo_root / rel
        body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
        digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
    tr_raw = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z"],
        timeout=60,
    )
    ot_raw = subprocess.check_output(
        ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "ls-files", "-z", "--others", "--exclude-standard"],
        timeout=60,
    )
    tracked = {t.decode("utf-8", errors="surrogateescape") for t in tr_raw.split(b"\0") if t}
    unignored_other = {t.decode("utf-8", errors="surrogateescape") for t in ot_raw.split(b"\0") if t}
    ignored_sensitive = [
        rel for rel in sorted(sensitive_on_disk)
        if rel not in tracked and (rel not in unignored_other or _is_link_or_junction(repo_root / rel))
    ]
    return digest.hexdigest(), ignored_sensitive


def _current_worktree_tree_sha(repo_root: Path) -> str:
    with tempfile.TemporaryDirectory(prefix="handover_idx_") as tmpdir:
        env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
        env["GIT_INDEX_FILE"] = str(Path(tmpdir) / "index")
        subprocess.run(["git", "-C", str(repo_root), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
        add_cmd = ["git", "-C", str(repo_root), "add", "-A", "--", ".", *(f":(glob,exclude){pat}" for pat in RECEIPT_EXCLUDES)]
        subprocess.run(add_cmd, env=env, check=True, capture_output=True, timeout=60)
        return subprocess.check_output(
            ["git", "-C", str(repo_root), "write-tree"], env=env, text=True, encoding="utf-8", errors="replace", timeout=60,
        ).strip()


def _verify_linked_tree_receipt(
    tree_receipt_path: Path,
    repo_root: Path,
    required_gates: tuple[str, ...],
    expected_task_id: str | None = None,
    plan_contract: dict[str, object] | None = None,
) -> str | None:
    try:
        trec = _strict_json_loads(tree_receipt_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        return f"unreadable tree receipt: {exc}"
    if not isinstance(trec, dict):
        return "tree receipt must be a JSON object"
    tid = trec.get("task_id")
    if not isinstance(tid, str) or not tid.strip():
        return "tree receipt missing non-empty task_id"
    if expected_task_id is not None and tid.strip() != expected_task_id:
        return f"tree receipt task_id mismatch (receipt={tid.strip()!r} vs expected={expected_task_id!r})"
    if "spec_revision" in trec:
        srev = trec.get("spec_revision")
        if not isinstance(srev, str) or not srev.strip():
            return "tree receipt spec_revision must be a non-empty string"
    takeover = trec.get("human_takeover")
    if type(takeover) is not bool:
        return "tree receipt human_takeover must be a boolean"
    if takeover:
        return "human_takeover active"
    for sha_key in ("head_sha", "tree_sha"):
        sv = trec.get(sha_key)
        if not isinstance(sv, str) or HEX40.fullmatch(sv) is None:
            return f"tree receipt invalid {sha_key}"
    fp = trec.get("env_fingerprint")
    if not isinstance(fp, str) or len(fp.strip()) < 8:
        return "tree receipt env_fingerprint < 8 chars"
    if "steps_used" in trec:
        su = trec.get("steps_used")
        if type(su) is not int or su < 0:
            return "tree receipt steps_used must be a non-negative integer"
    p_contract = plan_contract or {}
    exp_spec_rev = p_contract.get("spec_revision")
    if isinstance(exp_spec_rev, str) and exp_spec_rev and trec.get("spec_revision") != exp_spec_rev:
        return f"tree receipt spec_revision={trec.get('spec_revision')!r} != plan spec_revision={exp_spec_rev!r}"
    p_max_steps = p_contract.get("max_steps")
    if type(p_max_steps) is int:
        if "steps_used" not in trec:
            return f"tree receipt missing steps_used required by plan max_steps={p_max_steps}"
        if trec["steps_used"] > p_max_steps:
            return f"tree receipt steps_used={trec['steps_used']} exceeds plan max_steps={p_max_steps}"
    for grp in ("checkpoints", "workers"):
        req_grp = p_contract.get(grp)
        seen_grp: set[str] = set()
        if grp in trec:
            gitems = trec.get(grp)
            if not isinstance(gitems, list):
                return f"tree receipt {grp} must be a list"
            for gitm in gitems:
                if not isinstance(gitm, dict) or not isinstance(gitm.get("id"), str) or not gitm["id"].strip():
                    return f"tree receipt {grp} entry missing non-empty id"
                gid = gitm["id"].strip()
                if gid in seen_grp:
                    return f"tree receipt duplicate {grp} id '{gid}'"
                if gitm.get("status") != "complete":
                    return f"tree receipt {grp} '{gid}' not complete (status={gitm.get('status')!r})"
                seen_grp.add(gid)
        if isinstance(req_grp, list):
            for req_id in req_grp:
                if req_id not in seen_grp:
                    return f"tree receipt missing completed {grp} '{req_id}' required by plan"
    cur_head = subprocess.check_output(
        ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD^{commit}"],
        text=True, encoding="utf-8", timeout=60,
    ).strip()
    if trec.get("head_sha") != cur_head:
        return f"stale head_sha (receipt={str(trec.get('head_sha'))[:12]} vs HEAD={cur_head[:12]})"
    cur_sha = _current_worktree_tree_sha(repo_root)
    if trec.get("tree_sha") != cur_sha:
        return f"stale tree_sha (receipt={str(trec.get('tree_sha'))[:12]} vs worktree={cur_sha[:12]})"
    live_cp, ignored_sens = _worktree_cp_digest_and_ignored_sensitive(repo_root)
    if "control_plane_digest" in trec:
        rcp = trec.get("control_plane_digest")
        if not isinstance(rcp, str) or HEX64.fullmatch(rcp) is None:
            return "tree receipt invalid control_plane_digest"
        if rcp != live_cp:
            return "stale control_plane_digest in tree receipt"
    if ignored_sens and ("control_plane_digest" not in trec or trec.get("control_plane_digest") != live_cp):
        return f"unbound gitignored control-plane/secret files in worktree: {ignored_sens}"
    checks = trec.get("checks")
    if not isinstance(checks, list) or not checks:
        return "tree receipt has empty checks"
    passed_gates: set[str] = set()
    seen_cids: set[str] = set()
    for chk in checks:
        if not isinstance(chk, dict):
            return "malformed check item in tree receipt"
        cid_raw, cmd_raw = chk.get("id"), chk.get("cmd")
        if not isinstance(cid_raw, str) or not cid_raw.strip():
            return "tree receipt check missing non-empty id"
        cid = cid_raw.strip()
        if cid in seen_cids:
            return f"duplicate check id '{cid}' in tree receipt"
        seen_cids.add(cid)
        if not isinstance(cmd_raw, str) or not cmd_raw.strip():
            return f"gate '{cid}' missing non-empty cmd"
        rc, ran, skip = chk.get("exit_code"), chk.get("tests_ran"), chk.get("tests_skipped")
        if chk.get("status") != "passed" or type(rc) is not int or rc != 0:
            return f"gate '{cid}' did not pass"
        if type(ran) is not int or ran <= 0 or type(skip) is not int or skip != 0:
            return f"gate '{cid}' has zero or skipped tests (ran={ran}, skipped={skip})"
        passed_gates.add(cid)
    for g in required_gates:
        if g not in passed_gates:
            return f"missing required gate '{g}' in tree receipt"
    return None


def _norm_plan_segs(raw: object, label: str) -> tuple[str, ...] | None:
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        return None
    s = raw.replace("\\", "/")
    if s.startswith("/") or re.match(r"^[A-Za-z]:", s):
        return None
    segs: list[str] = []
    for part in s.split("/"):
        if part in ("", "."):
            continue
        if part == ".." or any(ch in part for ch in ("*", "?", "[", "]")) or ":" in part or part.endswith((".", " ")):
            return None
        segs.append(part)
    return tuple(segs) if segs else None


def _segs_overlap(a: tuple[str, ...], b: tuple[str, ...], case_sensitive: bool = False) -> bool:
    n = min(len(a), len(b))
    if case_sensitive:
        return a[:n] == b[:n]
    return tuple(_fold_posix(x) for x in a[:n]) == tuple(_fold_posix(x) for x in b[:n])


def _load_plan_write_scope(
    plan_path: Path, task_id: str, *, allow_control_plane: bool = False
) -> tuple[list[str] | None, dict[str, object] | None, str | None]:
    from collections import deque
    from decimal import Decimal

    try:
        plan = _strict_json_loads(
            plan_path.read_text(encoding="utf-8-sig"),
            parse_float=Decimal,
        )
    except (OSError, ValueError) as exc:
        return None, None, f"Unreadable or malformed dispatch plan JSON: {exc}"
    if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list) or not plan["tasks"]:
        return None, None, "Dispatch plan must contain a non-empty tasks list"

    case_sens = plan.get("case_sensitive_paths", False)
    if not isinstance(case_sens, bool):
        return None, None, "case_sensitive_paths must be boolean"
    plan_allow_cp = plan.get("allow_control_plane_writes", False)
    if not isinstance(plan_allow_cp, bool):
        return None, None, "allow_control_plane_writes must be boolean"
    eff_allow_cp = allow_control_plane or plan_allow_cp

    max_conc = plan.get("max_concurrent_agents", len(plan["tasks"]))
    if type(max_conc) is not int or max_conc < 1:
        return None, None, "max_concurrent_agents must be a positive integer"
    max_depth = plan.get("max_spawn_depth", 10)
    if type(max_depth) is not int or max_depth < 1:
        return None, None, "max_spawn_depth must be a positive integer"
    max_budget: Decimal | None = None
    if "max_total_budget_usd" in plan:
        mb = plan["max_total_budget_usd"]
        if type(mb) is bool or not isinstance(mb, (int, Decimal)) or Decimal(mb) < 0:
            return None, None, "max_total_budget_usd must be a non-negative number"
        max_budget = Decimal(mb)

    prot_list: list[tuple[str, ...]] = []
    if "protected_paths" in plan:
        if not isinstance(plan["protected_paths"], list):
            return None, None, "protected_paths must be a list"
        for p_raw in plan["protected_paths"]:
            ps = _norm_plan_segs(p_raw, "protected_paths")
            if ps is None:
                return None, None, f"Invalid protected_paths entry: {p_raw!r}"
            prot_list.append(ps)

    tasks_by_id: dict[str, dict[str, object]] = {}
    total_budget = Decimal(0)
    for item in plan["tasks"]:
        if not isinstance(item, dict):
            return None, None, "Each task in dispatch plan must be an object"
        tid_raw = item.get("id")
        if not isinstance(tid_raw, str) or not tid_raw.strip():
            return None, None, "Task missing non-empty id"
        tid = tid_raw.strip()
        if tid in tasks_by_id:
            return None, None, f"Duplicate task id '{tid}' in dispatch plan"
        depth = item.get("spawn_depth", 1)
        if type(depth) is not int or depth < 1 or depth > max_depth:
            return None, None, f"Task '{tid}' invalid or excessive spawn_depth={depth!r}"
        bud = item.get("budget_usd", 0)
        if type(bud) is bool or not isinstance(bud, (int, Decimal)) or Decimal(bud) < 0:
            return None, None, f"Task '{tid}' invalid budget_usd={bud!r}"
        total_budget += Decimal(bud)
        deps_raw = item.get("depends_on", [])
        if not isinstance(deps_raw, list) or any(not isinstance(d, str) or not d.strip() for d in deps_raw):
            return None, None, f"Task '{tid}' invalid depends_on"
        r_raw = item.get("read_paths", [])
        w_raw = item.get("write_paths", [])
        if not isinstance(r_raw, list) or not isinstance(w_raw, list):
            return None, None, f"Task '{tid}' read_paths/write_paths must be lists"
        r_segs: list[tuple[str, ...]] = []
        for rp in r_raw:
            rs = _norm_plan_segs(rp, "read_paths")
            if rs is None:
                return None, None, f"Invalid read_paths entry {rp!r} for task '{tid}'"
            r_segs.append(rs)
        w_segs: list[tuple[str, ...]] = []
        for wp in w_raw:
            ws = _norm_plan_segs(wp, "write_paths")
            if ws is None:
                return None, None, f"Invalid write_paths entry {wp!r} for task '{tid}'"
            rel_w = "/".join(ws)
            if not eff_allow_cp and _is_protected_deliverable(rel_w, allow_control_plane=False):
                return None, None, f"Plan task '{tid}' write_paths targets protected path '{rel_w}'"
            if any(_segs_overlap(ws, pr, case_sens) for pr in prot_list):
                return None, None, f"Plan task '{tid}' write_paths overlaps protected_paths '{rel_w}'"
            w_segs.append(ws)
        contract: dict[str, object] = {}
        if "max_steps" in item:
            ms = item.get("max_steps")
            if type(ms) is not int or ms < 1:
                return None, None, f"Invalid max_steps for task '{tid}' (must be integer >= 1)"
            contract["max_steps"] = ms
        if "spec_revision" in item:
            sr = item.get("spec_revision")
            if not isinstance(sr, str) or not sr.strip():
                return None, None, f"Invalid spec_revision for task '{tid}'"
            contract["spec_revision"] = sr.strip()
        for grp in ("checkpoints", "workers"):
            if grp in item:
                gl = item.get(grp)
                if not isinstance(gl, list) or not all(isinstance(x, str) and x.strip() for x in gl):
                    return None, None, f"Invalid {grp} list for task '{tid}'"
                cleaned_g = [x.strip() for x in gl]
                if len(set(cleaned_g)) != len(cleaned_g):
                    return None, None, f"Duplicate {grp} id in task '{tid}'"
                contract[grp] = cleaned_g
        tasks_by_id[tid] = {
            "deps": list(dict.fromkeys(d.strip() for d in deps_raw)),
            "r_segs": r_segs,
            "w_segs": w_segs,
            "w_raw": ["/".join(ws) for ws in w_segs],
            "contract": contract,
        }

    if max_budget is not None and total_budget > max_budget:
        return None, None, f"Dispatch plan total budget {total_budget} exceeds max_total_budget_usd {max_budget}"

    children: dict[str, list[str]] = {t: [] for t in tasks_by_id}
    in_deg: dict[str, int] = {t: 0 for t in tasks_by_id}
    for tid, tinfo in tasks_by_id.items():
        for dep in tinfo["deps"]:
            if dep not in tasks_by_id or dep == tid:
                return None, None, f"Dispatch plan invalid or self dependency '{dep}' on task '{tid}'"
            children[dep].append(tid)
            in_deg[tid] += 1
    q = deque(sorted(t for t, deg in in_deg.items() if deg == 0))
    topo: list[str] = []
    ancestors: dict[str, set[str]] = {t: set() for t in tasks_by_id}
    wave_level: dict[str, int] = {t: 0 for t in q}
    while q:
        u = q.popleft()
        topo.append(u)
        for v in sorted(children[u]):
            ancestors[v].add(u)
            ancestors[v].update(ancestors[u])
            wave_level[v] = max(wave_level.get(v, 0), wave_level[u] + 1)
            in_deg[v] -= 1
            if in_deg[v] == 0:
                q.append(v)
    if len(topo) != len(tasks_by_id):
        return None, None, "Dispatch plan contains a dependency cycle"
    waves: dict[int, int] = {}
    for wl in wave_level.values():
        waves[wl] = waves.get(wl, 0) + 1
    if any(cnt > max_conc for cnt in waves.values()):
        return None, None, "Dispatch plan wave width exceeds max_concurrent_agents"
    tids = sorted(tasks_by_id)
    for i, u in enumerate(tids):
        for v in tids[i + 1 :]:
            if u in ancestors[v] or v in ancestors[u]:
                continue
            wu, ru = tasks_by_id[u]["w_segs"], tasks_by_id[u]["r_segs"]
            wv, rv = tasks_by_id[v]["w_segs"], tasks_by_id[v]["r_segs"]
            if any(_segs_overlap(a, b, case_sens) for a in wu for b in wv):
                return None, None, f"Dispatch plan concurrent WRITE_WRITE_CONFLICT between '{u}' and '{v}'"
            if any(_segs_overlap(a, b, case_sens) for a in wu for b in rv) or any(_segs_overlap(a, b, case_sens) for a in wv for b in ru):
                return None, None, f"Dispatch plan concurrent READ_WRITE_HAZARD between '{u}' and '{v}'"

    if task_id not in tasks_by_id:
        return None, None, f"Task '{task_id}' not found in dispatch plan"
    chosen = tasks_by_id[task_id]
    return list(chosen["w_raw"]), dict(chosen["contract"]), None


def verify_handover_receipt(
    receipt_path: Path,
    repo_dir: Path | None = None,
    *,
    allow_unchanged: bool = False,
    allow_extra_dirty: bool = False,
    allow_committed: bool = False,
    allow_control_plane: bool = False,
    plan_path: Path | None = None,
    task_id_override: str | None = None,
    write_scopes: tuple[str, ...] = (),
    tree_receipt_path: Path | None = None,
    required_gates: tuple[str, ...] = (),
) -> int:
    for chk_p, lbl in (
        (receipt_path, "receipt"),
        (repo_dir, "--repo"),
        (plan_path, "--plan"),
        (tree_receipt_path, "--tree-receipt"),
    ):
        if chk_p is not None and _has_symlink_ancestor(chk_p):
            print(f"[REJECT] {lbl} cannot traverse symlink or NTFS junction: {chk_p}", file=sys.stderr)
            return 2
    try:
        data = _strict_json_loads(receipt_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"[REJECT] Unreadable receipt JSON: {exc}", file=sys.stderr)
        return 1
    if not isinstance(data, dict):
        print("[REJECT] Receipt root must be a JSON object", file=sys.stderr)
        return 1
    missing = sorted(REQUIRED_KEYS - set(data))
    if missing:
        print(f"[REJECT] Receipt missing required keys: {missing}", file=sys.stderr)
        return 1
    if not isinstance(data["task_id"], str) or not data["task_id"].strip():
        print("[REJECT] task_id must be a non-empty string", file=sys.stderr)
        return 1
    if not isinstance(data["base_tree"], str) or HEX40.fullmatch(data["base_tree"]) is None:
        print("[REJECT] base_tree must be a 40-char lowercase hex tree SHA", file=sys.stderr)
        return 1
    if not isinstance(data["unverified_items"], list):
        print("[REJECT] unverified_items must be a list", file=sys.stderr)
        return 1
    checks = data["checks_passed"]
    valid_checks = checks is True or (
        isinstance(checks, list)
        and len(checks) > 0
        and all(isinstance(c, str) and c.strip() for c in checks)
    )
    if not valid_checks:
        print("[REJECT] checks_passed must be true or a non-empty list of non-empty strings", file=sys.stderr)
        return 4
    deliverables = data["deliverables"]
    if not isinstance(deliverables, list) or not all(isinstance(x, str) and x.strip() for x in deliverables):
        print("[REJECT] deliverables must be a list of non-empty file paths", file=sys.stderr)
        return 2
    removed_paths = data.get("removed_paths", [])
    if not isinstance(removed_paths, list) or not all(isinstance(x, str) and x.strip() for x in removed_paths):
        print("[REJECT] removed_paths must be a list of non-empty file paths", file=sys.stderr)
        return 2
    if not deliverables and not removed_paths:
        print("[REJECT] deliverables and removed_paths cannot both be empty", file=sys.stderr)
        return 2

    eff_tid = (task_id_override or data["task_id"]).strip()
    raw_cli_scopes: list[str] | None = list(write_scopes) if write_scopes else None
    plan_scopes: list[str] | None = None
    plan_contract: dict[str, object] | None = None
    if plan_path is not None:
        p_scopes, p_contract, p_err = _load_plan_write_scope(plan_path, eff_tid, allow_control_plane=allow_control_plane)
        if p_err is not None or p_scopes is None:
            print(f"[REJECT] {p_err}", file=sys.stderr)
            return 1
        plan_scopes = p_scopes
        plan_contract = p_contract

    receipt_resolved = receipt_path.resolve()
    git_cwd = (repo_dir if repo_dir is not None else receipt_resolved.parent).resolve()
    try:
        repo_root = Path(
            subprocess.check_output(
                ["git", "-C", str(git_cwd), "-c", "core.quotepath=false", "rev-parse", "--show-toplevel"],
                text=True,
                encoding="utf-8",
                timeout=60,
            ).strip()
        ).resolve()
        head_tree = subprocess.check_output(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD^{tree}"],
            text=True,
            encoding="utf-8",
            timeout=60,
        ).strip()
        porcelain_raw = subprocess.check_output(
            ["git", "-C", str(repo_root), "-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
            timeout=60,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        print(f"[REJECT] Failed to read git repo state: {exc}", file=sys.stderr)
        return 1
    if _has_symlink_ancestor(repo_root):
        print(f"[REJECT] repo top-level cannot traverse symlink or NTFS junction: {repo_root}", file=sys.stderr)
        return 5
    _, ignored_sensitive_paths = _worktree_cp_digest_and_ignored_sensitive(repo_root)
    if ignored_sensitive_paths and not allow_control_plane:
        print(f"[REJECT] Undeclared gitignored protected control-plane or secret path(s): {ignored_sensitive_paths}", file=sys.stderr)
        return 5

    sub_prefix = ""
    if git_cwd != repo_root and git_cwd.is_relative_to(repo_root):
        sub_prefix = git_cwd.relative_to(repo_root).as_posix()

    def _rebase_subpkg_rel(raw_rel: str) -> str:
        cleaned = "/".join(s for s in raw_rel.strip().replace("\\", "/").split("/") if s and s != ".")
        if not sub_prefix or not cleaned:
            return cleaned
        f_clean, f_sub = _fold_posix(cleaned), _fold_posix(sub_prefix)
        if f_clean == f_sub or f_clean.startswith(f_sub + "/") or (repo_root / cleaned).exists():
            return cleaned
        return f"{sub_prefix}/{cleaned}"

    cli_scopes: list[str] | None = [_rebase_subpkg_rel(s) for s in raw_cli_scopes] if raw_cli_scopes is not None else None

    if data["base_tree"] != head_tree:
        if not allow_committed:
            print(f"[REJECT] Receipt base_tree={data['base_tree'][:8]} differs from HEAD tree={head_tree[:8]}", file=sys.stderr)
            return 3
        try:
            changed_paths, deleted_paths = _diff_against_base_tree(repo_root, data["base_tree"])
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"[REJECT] Invalid committed base_tree={data['base_tree'][:8]}: {exc}", file=sys.stderr)
            return 3
    else:
        changed_paths, deleted_paths = _parse_porcelain_z(porcelain_raw)
    changed_paths.update(ignored_sensitive_paths)

    if tree_receipt_path is not None:
        tr_err = _verify_linked_tree_receipt(
            tree_receipt_path, repo_root, required_gates, expected_task_id=eff_tid, plan_contract=plan_contract,
        )
        if tr_err is not None:
            print(f"[REJECT] Tree verification receipt failed: {tr_err}", file=sys.stderr)
            return 4

    receipt_rel: str | None = None
    if receipt_resolved.is_relative_to(repo_root):
        receipt_rel = receipt_resolved.relative_to(repo_root).as_posix()

    def _validate_rel_entry(rel: str, label: str) -> tuple[Path | None, str | None, int]:
        norm = rel.strip().replace("\\", "/")
        if not norm or norm.startswith("/") or ":" in norm.split("/")[0]:
            print(f"[REJECT] {label} path must be repo-relative: {rel}", file=sys.stderr)
            return None, None, 5
        segs = [s for s in norm.split("/") if s and s != "."]
        if not segs or any(s == ".." for s in segs):
            print(f"[REJECT] {label} escapes repo root: {rel}", file=sys.stderr)
            return None, None, 5
        cand_rel = "/".join(segs)
        if sub_prefix and not (
            _fold_posix(cand_rel) == _fold_posix(sub_prefix)
            or _fold_posix(cand_rel).startswith(_fold_posix(sub_prefix) + "/")
            or (repo_root / cand_rel).exists()
            or cand_rel in changed_paths
            or cand_rel in deleted_paths
        ):
            segs = [*sub_prefix.split("/"), *segs]
        cur = repo_root
        for seg in segs:
            cur = cur / seg
            if (cur.exists() or cur.is_symlink()) and _is_link_or_junction(cur):
                print(f"[REJECT] {label} cannot traverse symlink or junction: {rel}", file=sys.stderr)
                return None, None, 5
        p = cur.resolve()
        if not p.is_relative_to(repo_root):
            print(f"[REJECT] {label} escapes repo root: {rel}", file=sys.stderr)
            return None, None, 5
        posix_rel = p.relative_to(repo_root).as_posix()
        if _is_protected_deliverable(posix_rel, allow_control_plane=allow_control_plane):
            print(f"[REJECT] {label} targets protected control-plane or secret path: {posix_rel}", file=sys.stderr)
            return None, None, 5
        if plan_scopes is not None and not _matches_scope(posix_rel, plan_scopes):
            print(f"[REJECT] {label} outside --plan assigned write_paths: {posix_rel}", file=sys.stderr)
            return None, None, 5
        if cli_scopes is not None and not _matches_scope(posix_rel, cli_scopes):
            print(f"[REJECT] {label} outside --write-scope: {posix_rel}", file=sys.stderr)
            return None, None, 5
        return p, posix_rel, 0

    declared_set: set[str] = set()
    for rel in deliverables:
        p, posix_rel, err_rc = _validate_rel_entry(rel, "Deliverable")
        if err_rc or p is None or posix_rel is None:
            return err_rc or 5
        if posix_rel in declared_set:
            print(f"[REJECT] Duplicate deliverable path declared: {posix_rel}", file=sys.stderr)
            return 2
        if not p.is_file() or p.stat().st_size == 0:
            print(f"[REJECT] Deliverable missing or empty: {rel}", file=sys.stderr)
            return 2
        declared_set.add(posix_rel)
        if not allow_unchanged and posix_rel not in changed_paths:
            print(f"[REJECT] Deliverable has no change against base_tree: {posix_rel}", file=sys.stderr)
            return 6
    removed_set: set[str] = set()
    for rel in removed_paths:
        p, posix_rel, err_rc = _validate_rel_entry(rel, "Removed")
        if err_rc or p is None or posix_rel is None:
            return err_rc or 5
        if posix_rel in removed_set or posix_rel in declared_set:
            print(f"[REJECT] Duplicate or conflicting deliverable/removed path declared: {posix_rel}", file=sys.stderr)
            return 2
        if p.exists() or p.is_symlink():
            print(f"[REJECT] Removed path still exists on disk: {rel}", file=sys.stderr)
            return 6
        if not allow_unchanged and posix_rel not in deleted_paths:
            print(f"[REJECT] Removed path is not deleted against base_tree: {posix_rel}", file=sys.stderr)
            return 6
        removed_set.add(posix_rel)
    if not allow_extra_dirty:
        allowed = set(declared_set) | set(removed_set)
        if receipt_rel is not None:
            allowed.add(receipt_rel)
        extra_dirty = sorted(changed_paths - allowed)
        if extra_dirty:
            print(f"[REJECT] Undeclared workspace changes outside deliverables: {extra_dirty}", file=sys.stderr)
            return 7
    print(json.dumps({"accepted": True, "deliverable_count": len(declared_set), "removed_count": len(removed_set), "unverified": data["unverified_items"]}))
    return 0


def _run_selftest() -> int:
    if (not _is_protected_deliverable("AGENTS.md")
        or not _is_protected_deliverable("packages/sub/AGENTS.override.md")
        or not _is_protected_deliverable("packages/sub/CLAUDE.local.md")):
        raise RuntimeError("selftest failed: AGENTS.md / CLAUDE.local.md protection")
    if not _is_protected_deliverable("packages/sub/.vscode/mcp.json") or _is_protected_deliverable("packages/sub/.env.example"):
        raise RuntimeError("selftest failed: .vscode/mcp.json or .env.example boundary")
    if HEX40.fullmatch("HEAD") is not None or HEX64.fullmatch("a" * 64) is None or _matches_scope("packages/system/src/a.ts", []):
        raise RuntimeError("selftest failed: HEX40/HEX64 or empty plan write_paths lock")
    print(json.dumps({"selftest": "passed", "checks": 7}))
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(_run_selftest())
    parser = argparse.ArgumentParser(description="Verify subagent handover receipt against target git worktree.")
    parser.add_argument("receipt", type=Path, help="Path to handover receipt JSON")
    parser.add_argument("--selftest", action="store_true", help="Run offline deterministic self-tests")
    parser.add_argument("--repo", type=Path, default=None, help="Target git worktree/repo directory (defaults to receipt parent)")
    parser.add_argument("--allow-unchanged", action="store_true", help="Allow deliverables without diff against base_tree")
    parser.add_argument("--allow-extra-dirty", action="store_true", help="Allow changes outside declared deliverables")
    parser.add_argument("--allow-committed", action="store_true", help="Compare committed worktree branch + working tree against frozen dispatch base_tree")
    parser.add_argument("--allow-control-plane", action="store_true", help="Allow explicit human-reviewed control-plane deliverables")
    parser.add_argument("--plan", type=Path, default=None, help="Optional docs/08 dispatch plan JSON to enforce assigned write_paths")
    parser.add_argument("--task-id", default=None, help="Task ID in --plan (defaults to receipt task_id)")
    parser.add_argument("--write-scope", action="append", default=[], help="Repeatable allowed write prefix")
    parser.add_argument("--tree-receipt", type=Path, default=None, help="Optional TreeBoundVerificationReceipt JSON to verify fresh non-skipped tests")
    parser.add_argument("--require-gate", action="append", default=[], help="Repeatable required gate ID inside --tree-receipt")
    args = parser.parse_args()
    sys.exit(
        verify_handover_receipt(
            args.receipt,
            args.repo,
            allow_unchanged=args.allow_unchanged,
            allow_extra_dirty=args.allow_extra_dirty,
            allow_committed=args.allow_committed,
            allow_control_plane=args.allow_control_plane,
            plan_path=args.plan,
            task_id_override=args.task_id,
            write_scopes=tuple(args.write_scope),
            tree_receipt_path=args.tree_receipt,
            required_gates=tuple(args.require_gate),
        )
    )
```

**退出码与边界**：`0` 通过、`1` JSON/仓库/计划不可读、`2` 产物缺失或为空、`3` `base_tree` 漂移、`4` `checks_passed` 或 `--tree-receipt` 未过（含 `tree_sha` 过期与跳测假绿）、`5` 触碰 `.git`/AI 控制面/`.env*`、符号链接/NTFS 联接点越界或超 `--plan` 写域、`6` 相对 `base_tree` 无改动或声明删除仍存在、`7` 存在声明外改动（忽略 `pending_approvals.jsonl`）。

**依据**：[跨 Worktree 实测](../research/2026-12-13-long-tasks-worktree-handover-oss-trial.md)、[重命名／删除实测](../research/2026-12-13-long-tasks-handover-rename-delete-oss-trial.md)、[三仓派发守卫实测](../research/2026-12-17-multi-agent-dispatch-guard-and-handover-oss-trial.md)、[Monorepo 五仓交接实测](../research/2026-12-18-monorepo-wave-handover-sliding-precheck-and-review-oss-trial.md)、[符号基线／交集写域五仓实测](../research/2026-12-18-monorepo-nested-governance-stop-handover-and-triage-oss-trial.md)与[忽略控制面防篡改五仓实测](../research/2026-12-18-receipt-tamper-arch-ast-trace-ab-and-exploration-oss-trial.md)；核实 2026-12-17。

**无人值守或带外层重试的长任务，熔断规则必须把“新只读探索”与“原地死循环”分开，并在触发时保留最后健康步骤。** 单会话上限挡不住外层重启，把连续只读或 3 次报错一刀切判死循环则会误杀可恢复任务：16 条公开 SWE-bench 轨迹重放中，改为“新只读算推进＋同错第 3 次提醒第 4 次熔断＋跨重启日上限”后，已解决轨迹误杀降至 0/9、失控拦截保持 2/2（见[熔断实验](../../experiments/agent-budget-circuit-breaker/README.md)，2026-12-12 复跑；在线网关延迟与多租户撤销**未验证**）。短任务无需此层。

## 接回故障的工具证据

- **Claude Code 后台通知未写入历史前退出会丢失**：不可丢的子任务结果必须直接落盘到约定路径，通知只传路径与版本。Linux 下复跑 Claude Code 2.1.329 [公开四组对照](https://github.com/anthropics/claude-code/issues/111391)：主进程在后台 `SendMessage` 或完成通知仅入队时被强杀，恢复会话后两条入队消息均未重放，仅终止前已写入历史的记录得以保留（2026-11-21 复跑）。
- **Claude Code 父列表只显示计时不代表子代理卡死**：重派前先点进子代理详情核状态。[使用者对照](https://github.com/anthropics/claude-code/issues/96231#issuecomment-7054371849)显示 2.1.330 子代理遇 429 等待重试时，详情页有倒计时而父列表仅显示计时（2.1.301 详情也只转圈）。
- **`claude -p > file` 重定向必须核新文件完整性，不能只看退出码 0**：保留 `stderr` 并校验输出非空且对应本轮请求。Linux 复跑将 `stdout` 指向 `/dev/full`（模拟 `ENOSPC`）时，2.1.329 静默退出 `0`，2.1.330 才报错退出 `1`（见 [2.1.330 发布说明](https://github.com/anthropics/claude-code/releases/tag/v2.1.330#whats-changed)，满 NFS 除外）。
- **OpenCode 前台等待超时转后台后，按原 shell ID 收子进程退出码**：OpenCode 2.3.1 前台超时后外层工具状态可标为 `completed`、外层 CLI 也可退出 `0`，而原 PID 仍在运行或最终退出 `7`；必须跟踪原 shell ID 的终态（见 [2.3.1 发布](https://opencode.ai/changelog/v2.3.1)与[上游用例](https://github.com/anomalyco/opencode/blob/v2.3.1/packages/core/test/tool-shell.test.ts#L1442-L1545)，2026-11-21 实跑）。
- **Codex CLI `/side` 仅作临时支线，不充当恢复入口**：回主线前把结论与产物路径写回主任务记录。0.167.0 侧聊为临时态；0.171.0 虽默认开启 TUI workspace，但不满足本机全屏与已存历史条件时仍退回临时侧聊（见[旧版回放案例](https://github.com/openai/codex/issues/62649)、[0.171.0 发布](https://github.com/openai/codex/releases/tag/rust-v0.171.0)与[存储选择源码](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/tui/src/app_server_session.rs#L1372-L1394)）。
