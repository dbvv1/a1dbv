# 21 · 从成熟开源 Agent 借什么，不借什么

> 比较依据见[同题比较](research/2026-10-12-long-task-evidence.md#p57复用循环与跨次控制的同题比较)与[既有核查范围](research/2026-10-12-community-source-records.md#21-页历史页头)。

## 30 秒结论

**✅ 已有 CLI／SDK＋仓库测试能完成，就不增加流程包。** 需要多次交付、原生能力不足时，先找真实缺口：版本漂移、任务漏项、实际原生工具限制、接续丢事实、检查器假绿、运行时权限。只借能解决该问题的机制，先核当前入口与版本。同题如何比较见[16](16-building-agents.md#同一个维护请求三种实现怎么接收)，外部机制未做本仓同题时不晋升默认。

## 当前最高水平

近期跨团队实例已归入[协调](research/frontier/coordination.md)、[运行验收](research/frontier/runtime-verification.md)、[维护](research/frontier/maintenance.md)；尤其是真实任务目标是否还有效、合并/发布对象身份、错误归属和实际接收，而不是加一个复杂工作流来声明完成。本页保留可移植源码机制与独立失败，产品入口回[01](01-agents/README.md)。

## 1. 选择依据

| 已有实际缺口 | 源码参照（观察版本，不是当前最优名单） | 采用边界 |
|---|---|---|
| 需要自有最小循环来跑任务 | mini-swe-agent v2.4.6 的同步循环和 shell | 可读源码参照，不由旧 benchmark 推断当前提交质量，不能把裸 Bash 当安全执行层 |
| 需要自己的执行环境和会话控制 | OpenHands SDK c4b9329 的动作/确认/环境/事件分离 | 风险评分不能证明审批开启；旧 CLI 停止维护，SDK 与 Agent Canvas 分别核，[16](16-building-agents.md) |
| 需要只读探索或隔离上下文 | OpenCode V2 的独立子会话；当前 Explore 只读，General 有广泛工具，Plan 许可写计划文件且 shell 另受控 | 目标角色权限须实核，选择 agent 不自动换当前模型；不按名称推断只读。其他客户端原生能力够用不安装 |
| 需要拆已授权写入与既有脏树 | Aider 固定5dc9490 的 Git 检查点 | 用户未委托的更改不可自动提交/回滚；源代码回退不是外部业务回滚 |
| 规格、交接或复审失效 | 旧 Superpowers v7.0.1、Spec Kit 0443760、OpenSpec 9111a76、GSD 651bd2f 的局部设计 | 真实失败与实际维护逻辑见下节；不把模板绿灯当运行成果，不机械叠计划、状态或角色 |

源码参照原核 2026-12-08：[mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) · [OpenHands SDK](https://github.com/OpenHands/software-agent-sdk/tree/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9) · [Aider](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c) · [Superpowers](https://github.com/obra/superpowers/tree/bb92a77741419a4ab5f06e711a283343f1ada0c3) · [Spec Kit](https://github.com/github/spec-kit/tree/0443760542e7e5269724744a2ac55c4bd386d095) · [OpenSpec](https://github.com/Fission-AI/OpenSpec/tree/9111a7654d7800391459431fff4eaf66e33a3d2e) · [GSD Core](https://github.com/open-gsd/gsd-core/tree/651bd2f5ee100bb32118ab7e429bdfb1649b0f41)。OpenCode 当前[官方角色契约](https://opencode.ai/docs/agents)2026-12-30 核。

## 2. 有用的机制与反例

### 下一次提交：先核目标，再接收结果

**异步补丁完成后先查目标是否还有效、实际责任人及当前主干。** Shopify River 生产案例曾保住相邻 lockfile 升级、丢弃旧版本 CI 绿灯、避开人工接管，遇业务反证撤回；一条提示让它复查全部任务时只复查了最老的一项。目标清单和已知接收版本有缺口才补薄代码，不以这一自述证明所有自动化已实现。见[River 原文](https://shopify.engineering/river-vulnerability-remediation)（原核2026-12-08）和[协调知识](research/frontier/coordination.md)。

**需要冲突预检时，使用现有 Git `merge-tree --write-tree`（2.38+）或仓库 CI 的实际合并候选。** 先固定双方 commit，预检不改变当前 index/工作区，但会写 Git 对象。单次非 `--stdin` 模式退出0表示无冲突，1表示冲突，其他为执行错误；不把空冲突列表为绿，目录重命名等冲突未必有单文件冲突。机器需要解析路径时用 `-z --name-only` 和官方分段格式，不把人读的诊断消息当文件名。无冲突的合成树不是已经合并，更不是测试已通过；接收绑定实际构建、工具、依赖与检查。

2026-12-30 本仓隔离双分支 fixture 复核旧 [Python 预检](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/21-agent-patterns.md#下一次提交先核目标再接收结果)：一个真实冲突文件被返回为三项（夹入 Auto-merging 与 CONFLICT 消息），非0也未分执行错误。撤回该脚本作为现成可复制解析器。官方 [Git 手册](https://git-scm.com/docs/git-merge-tree#_exit_status)，未搭新 CI。

### 接收外部回执：保留未运行项

**按目标应有的检查核真实执行结果，不能由收据结构推导实际跑过。** Anthropic [安全参考实现](https://github.com/anthropics/defending-code-reference-harness/blob/d3bea6b5793b5f3d59a75ebe69a58efa88383145/harness/artifacts.py) 旧总代码允许不运行部分检查仍为 passed。原页自制 JSON／Python 收据示例也有缺口：本仓2026-12-30离线合成验证发现缺必要字段且同一检查 ID 结果相冲突仍被接收为 True。这既不是生产安全证明，也不是该第三方仓库漏洞；原示例保留[固定历史](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/21-agent-patterns.md#接收外部回执保留未运行项)，撤回“可直接落地”的承诺。

最低接收责任：真实任务及候选身份（当前工作树/构建/实际输入）、独立必需检查集合、无歧义的每项实际执行回执、不适用/未运行/失败分开。测试应核实际用例，非测试的构建或类型检查不必虚构 tests_ran。命令、环境、依赖和外部输入影响复用，见下方[回执复用](#验证回执能复用什么)；现成 CI 足够就不新增账本。

### 评审越多不一定越好

**先用可交付的最少独立工作者；只有任务可并行、探索会淹没主体或确有独立判断缺口时才加角色。** [Superpowers #2470](https://github.com/obra/superpowers/issues/2470) 暴露实现、测试与审查共享同一错误假设；[社区35次／两项目自报](https://www.reddit.com/r/ClaudeCode/comments/1xuqnnc/i_tested_anthropics_one_agent_with_skills_beats_a/)报告该多角色配置成本高62%、耗时约两倍，但样本与本仓[早期E2](19-experiments.md#5-e2子-agent-的成本)口径不同，不推通用倍率。Cursor [云 Agent 设计](https://cursor.com/blog/cloud-agent-lessons)撤掉旧硬编码步骤，却保留执行环境和实际反馈。

区别是独立验收或独立探索，而非 PM/QA 名称。OpenCode 当前 General 不是只读探索角色；只读 Explore 也须依实际工具权限核。多 Agent 的真实收益和反例（包含同题共享 workspace 的独立 worktree）见[协调模块](research/frontier/coordination.md)与[评测模块](research/frontier/models-and-evals.md)，不得由旧单循环 benchmark 断言并行一定多余，或反过来推全面编排。

原作者/社区证据2026-12-08核；OpenCode契约[官方](https://opencode.ai/docs/agents#built-ins)2026-12-30核。

### 改名不能让验证器悄悄漏项

**机制 ⑤（稳定规格 ID 与脏工作区原子检查点）：从 spec 取稳定 ID 和输出路径，而不是按默认文件名猜测；写文件前快照用户既有脏改动。** OpenSpec [`#2027`](https://github.com/Fission-AI/OpenSpec/issues/2027) 的用户报告涉及自定义 artifact 名称与硬编码验证假设冲突；对应测试已区分未验证状态。模板测试只证明生成的指令含要求，不证明模型一定执行。借用 Aider 的检查点思路时，开工前先记录 `git status --porcelain` 的既有脏路径集合，Agent 提交或回滚只触碰本轮新增/受委托文件，绝不把本地 `git checkout --` 当成外部数据库或第三方 API 的副作用回滚。

**依据**： [OpenSpec #2027](https://github.com/Fission-AI/OpenSpec/issues/2027)、[OpenSpec 修复测试](https://github.com/Fission-AI/OpenSpec/blob/9111a7654d7800391459431fff4eaf66e33a3d2e/test/core/templates/verify-change.test.ts)、[Aider Git 检查点实现](https://github.com/Aider-AI/aider/commit/5dc9490bb35f9729ef2c95d00a19ccd30c26339c)；核实 2026-10-21。

### 恢复机制也可能成为复杂度来源

**优先用实际可恢复的现有会话、工作树和任务记录，不为普通接续自建记忆系统。** GSD [#5291](https://github.com/open-gsd/gsd-core/issues/5291) 报旧验证状态阻塞无关阶段、[#4909](https://github.com/open-gsd/gsd-core/issues/4909) 讨论提示、CLI 与产物漂移。不能由此要求每次压缩都插自建四层账本；已有任务记录足够就保留最新版。

长任务失败或跨宿主续做时，保存目标／关键决定及否决原因、实际补丁/工作树、有效检查与失败入口、下一步和未明副作用。接收者按具体缺口读取，而非复制整个历史，关键未知结果不能靠摘要推定。见[最小接续知识](research/frontier/coordination.md#resume-consumer-contract)及[本仓合成恢复探针](../experiments/recovery-outcome/README.md)（原核2026-12-08；无真模型对照）。

### 有安全组件不等于默认安全

**配置声明、动作真实授权与隔离是不同证据。** [OpenHands 固定 SDK](https://github.com/OpenHands/software-agent-sdk/blob/c4b93299cf2b31c8b5d0b2c5a89965ccc5ff24f9/openhands-sdk/openhands/sdk/conversation/state.py#L123) 的旧默认含 NeverConfirm，风险评分不是已开启审批；[OpenCode 历史公告](https://github.com/advisories/GHSA-vxw4-wv6m-9hhh)显示本地服务也需真实访问控制。现行安全标准与版本边界见 [10](10-security.md)，本页不重复给笼统鉴权或权限配置。原核2026-12-08。

### 四条高频开源借用反模式速查

不要借同时复述同一错误假设的多角色、旧回执套新候选、失去事实来源的恢复，或把角色名/风险评分当真实权限。当前主流程能独立交付就不扩这些层。

### 验证回执能复用什么

**🧪 收窄采用：借内容绑定与失效检查，不直接引入整套回执系统。** 适合同一环境中成本较高、输入可界定的重复验证；短检查直接重跑更简单，依赖外部服务、时间或可变数据的检查不能只凭本地源码未变复用。潜在收益是避免内容不变的 commit / rebase 后重复跑长测试，同时拒绝沿用编辑前的绿灯；现有核查未测节省的时间、费用或真实 Agent 成功率。

**采用前先满足这三条最小复用条件：**

- 核对实际消耗的源码、测试、配置和新文件，以及精确命令／参数、工作目录、工具链与依赖版本；Git 忽略不等于测试不读取，不能整份豁免含依赖配置的文件
- 同时核对影响结果的非秘密环境配置和外部输入；缺少这些身份、日志不可核实、运行中存在并发修改或环境已变，就重跑或标未验证。不要为做指纹导出密钥或整个进程环境
- 必需检查清单独立于“已有回执”：没有记录不等于不用跑；退出 0 还要核实实际测试执行。上游允许无法识别的测试计数为 `unknown` 且不阻塞，不能借此放宽本仓库已有的零测试/skip 检查

**Windows 上从真实消费者入口验证指纹产生与后续检查，不能用手动成功替代。** 采用回执前按实际调用链跑一遍：确认指纹在消费者真正启动的环境里产生，后续检查也走同一入口，而不是只在 Git Bash 里手动执行脚本。

**指纹机制边界**：首尾文件指纹相同不能排除运行中临时改写后还原，也不覆盖进程环境、已装依赖或外部服务状态，且源码对多行命令与变量展开仍有解析限制。

**依据（条件与边界）：** 复用边界； 收窄采用； 最小复用条件；核实 2026-10-21。

**机制与观察版本：** gstack v1.91.83.0，提交 `5cb5e1c`。gstack 指纹脚本用临时 Git index 收入已跟踪与未忽略的新文件；gstack 回执脚本比较运行前后指纹，保存命令摘要、退出码和日志位置，复用时须显式指定必需 lane，并用 `--expect-cmd` 检查预期命令。gstack 的对应测试覆盖 dirty → commit 的相同内容复用、源码或新文件变化、运行前后内容不同、命令变化。

**依据（机制）：** [gstack v1.91.83.0](https://github.com/garrytan/gstack/tree/5cb5e1cfc115e82388df07896664640a1224fe5d)、[指纹脚本](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/bin/gstack-wtree)、[回执脚本](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/bin/gstack-evidence)、[对应测试](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/test/evidence.test.ts#L148-L235)；核实 2026-10-21。

**反例与修复测试：** gstack #2624 的用户报告指出，Bun 包装器自动加载 dotenv，导致同一测试通过包装器失败、直接执行通过。该 issue 已关闭，当前脚本已有 `childEnv` 清理及回归；不能继续描述成“当前完全没修”。更值得借鉴的是 gstack 修复测试的正向对照：必须清除 `NODE_ENV=test` 并确认清理诊断实际出现，否则 `.env.local` 根本没被加载，测试也会假绿。

**依据（#2624）：** [gstack #2624](https://github.com/garrytan/gstack/issues/2624)、gstack #2624 的当前脚本与源码、[修复测试的正向对照](https://github.com/garrytan/gstack/blob/5cb5e1cfc115e82388df07896664640a1224fe5d/test/evidence.test.ts#L316-L375)；核实 2026-10-21。

**离线夹具：** 本仓库另用 Python 标准库临时夹具演示：同一源码字节、同一 argv、同一工作目录，仅把合成非秘密变量 `REUSE_PROBE_MODE` 从 `expected` 改成 `changed`，实际退出码由 0 变 1；两次运行前后源码均未变。这只说明内容与命令相同不足以证明结果可复用，不是上游漏洞复现、客户端测试或收益实验。无需为该反例新增永久实验框架。

**依据（离线夹具）：** 临时夹具演示；核实 2026-10-21。

**Windows 修复历史：** gstack #3101 的 linked worktree 盘符路径重复拼接已由 1.91.89.0 标号提交修复，不再作为未修缺陷；但 gstack #3197 又报告 Windows 11／Bun 1.4.2 下同一脚本从 Git Bash 手动运行成功、由 Bun 直接启动失败。维护链与测试范围的明细详见[维护链与测试范围](research/2026-10-12-community-source-records.md#gstackwindows指纹修复与实际调用入口)。

**依据（Windows 入口）：** [gstack #3101](https://github.com/garrytan/gstack/issues/3101)、[1.91.89.0 标号提交](https://github.com/garrytan/gstack/commit/e6edff026519da3e06dce1e91d83932c43527a8d)、[gstack #3197](https://github.com/garrytan/gstack/issues/3197)；核实 2026-10-21。

## 3. 转化为本仓库的最小改动

现成模板按实际需要选择：[长任务记录](../templates/long-task/README.md)、[Codex](../templates/codex/README.md)、[交接](../templates/generic/.claude/skills/handoff/SKILL.md)、[规格](../templates/generic/.claude/skills/spec-interview/SKILL.md)。这些是已存局部模板，不自动启用；无需安装整套外部框架。

## 4. 哪些新实验最值得花额度

先在真实任务识别具体问题，再跑已知输入、独立验收与旧失败的对照。只有明确增益值得才比较不同流程；原五类实验设想保留[固定历史](https://github.com/dbvv1/a1dbv/blob/06b1117ed9f921cab40158d8b226f9ed141d6fcb/docs/21-agent-patterns.md#4-哪些新实验最值得花额度)，不当执行队列。已有[恢复探针](../experiments/recovery-outcome/README.md)的14个合成测试仅验证确定性故障模型，未跑真实 Agent。

## 5. 来源与复制边界

**按此边界使用：只提炼思想、另写本仓库示例，不整段复制第三方 prompts 或代码。** 已读取的 mini-swe-agent、OpenCode、Superpowers、Spec Kit、OpenSpec、GSD Core、OpenHands SDK 仓库为 MIT，Aider 为 Apache-2.0；这不代表其全部插件、数据、资产和链接内容同许可。若以后复制实质代码，保留对应版本的许可与声明，记录源路径、commit 和本地改动；不要自动从 main/latest 更新权限逻辑。

进一步看：[自建 Agent](16-building-agents.md)、[Codex 长程执行闭环](20-codex-long-horizon.md)、[Skills](05-skills-and-plugins.md)、[工作流](07-workflows.md)、[多 Agent](08-multi-agent.md)、[实测与局限](19-experiments.md)。

**依据**： 各仓库固定版本的许可声明；核实 2026-12-08。
