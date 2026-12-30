# Codex 原生可选模板

> 评级：🧪 **按需试用**（CLI 0.180.0 已实测技能发现和配置解析，未实测模型执行效果或角色权限）。

**已有配置先保留；任务确有中断恢复或独立审查缺口时，只合并对应组件。** 简单改字不用采用整包。已有 `PROGRESS.md`、计划或任务记录就复用它，Skill 正文复制后可独立使用，不依赖本仓库脚本或目录。

## 按需采用，不整包覆盖

| 当前需要 | 选哪个文件、放在哪里 |
|---|---|
| 调整项目的 Codex 配置 | 在目标 `.codex/config.toml` 对照[示例](.codex/config.toml.example)合并所需键；主模型键属于顶层，子 Agent 键合入已有 `[agents]`，不要再追加同名表。不改配置就跳过此文件 |
| 独立审查角色 | 按需复制 [`.codex/agents/a1dbv_reviewer.toml`](.codex/agents/a1dbv_reviewer.toml) 到目标项目同一路径，先核下节的有效权限 |
| 保存或恢复一次有实际中断成本的任务 | 复制整个 [checkpoint-resume](.agents/skills/checkpoint-resume/SKILL.md) 技能目录到 `.agents/skills/checkpoint-resume/` |
| 核对多项验收与当前版本证据 | 复制整个 [verify-completion](.agents/skills/verify-completion/SKILL.md) 技能目录到 `.agents/skills/verify-completion/` |

已有同名配置或技能时先比差异再合并。Codex 从当前目录向仓库根目录逐级查找 `.agents/skills`，只把文件留在下载目录并不会安装。合入后从**实际工作子目录**打开 Codex，在输入框键入 `$` 选择需要的技能（也可用 `/skills`）。看到名字不等于选中了新副本：父子目录的同名技能可以同时出现；先核来源路径，再决定共用仓库级版本还是保留子项目自己的版本。

```text
<your-repo>/
├── .codex/
│   ├── config.toml                  # 从 config.toml.example 按需合并所需键值
│   └── agents/a1dbv_reviewer.toml   # 可选：独立审查角色定义
└── .agents/skills/
    ├── checkpoint-resume/SKILL.md   # 可选：保存/恢复跨会话检查点
    └── verify-completion/SKILL.md   # 可选：逐项核对完成条件与当前版本证据
```

确实需要机器验收时，另看 [long-task 示例](../long-task/task.example.json) 和 [通过记录](../long-task/fixtures/report.passing.json)。它们是合成数据，不是实际任务完成证据；本组 Skill 只补人的判断与恢复步骤，不另做验收器。

**查不到时**：先核是否放在目标仓的 `.agents/skills/<名>/SKILL.md`（不是 `.claude/skills`），文件开头的 YAML 是否同时有 `name`、`description`。用自建客户端时，向 [`skills/list`](https://learn.chatgpt.com/docs/app-server#skills) 传实际 `cwds` 与 `forceReload: true`，核 `path`、`enabled` 和 `errors`；需要点名特定同名副本时，按返回路径提交 `skill` 输入项。仅在列表出现不证明模型已读正文或照做。见[官方技能说明](https://learn.chatgpt.com/docs/build-skills)。

## 配置选择与边界

**先核模型、并发和权限的实际值，再决定取消哪几行注释：**
- **单次尝鲜不改配置文件**：只试一次新模型用 `codex --model gpt-6.2-sol` 即可；注意 `.codex/config.toml` 里若显式写了 `default_subagent_model`，子 Agent 不会随主模型的命令行单次覆盖自动换代。
- **固定深入审查档位**：模板四行模型／effort 默认保持注释；确需固定主／子审查档为 `gpt-6.2-sol` / `high` 时，先确认 CLI ≥ 0.166.0 且账号具备权限（见[官方升级说明](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)，2026-11-19 核实；日常任务起点仍见[模型与档位分工](../../docs/decisions/model-roles.md)）。
- **并发线程上限**：当前官方默认已启用多 Agent 工具，模板不主动改启用状态或线程上限。示例 `max_concurrent_threads_per_session = 3` 不含主线程；有明确并行任务且需限制占用时才取消注释。与单 Agent 比较耗时／返工。
- **非交互目录信任门禁（`0.169.0+`）**：在 CI 或新建工作树通过 `codex exec`／`codex review` 使用模板前先核合法授信与实际加载。当前[CLI 参考](https://learn.chatgpt.com/docs/cli/reference)明确 `--trust` 会保存项目的信任状态供本次与未来会话使用，并非临时开关；不要作为通用启动参数或用于未获授权项目（2026-12-30核）。未信任时项目配置层不加载，保留真实边界。

| 配置责任 | 采用方式 |
|---|---|
| 主配置的子 Agent 默认值 | `[agents]` 的 `enabled`、`max_concurrent_threads_per_session`、`default_subagent_model`、`default_subagent_reasoning_effort` 按当前参考核实 |
| 独立角色 | 放在 `.codex/agents/`，以 `name` 标识；同名角色只保留一种配置定义 |
| reviewer 的模型与 effort | 角色不指定，使用已解析默认值；显式调用或角色覆盖仍可能改变它们 |
| reviewer 的只读边界 | 角色仅要求只读行为，继承父会话的有效权限。父会话可写时 reviewer 并未获得独立只读沙箱。确需硬边界，用已获准的独立只读会话／宿主审查；需要写入的测试由已有相应授权的执行者运行 |

当前[官方子 Agent 权限契约](https://learn.chatgpt.com/docs/agent-configuration/subagents)明确自定义角色不能改变父会话的沙箱和审批。历史 Codex 0.162.1 虽可解析角色文件的 `sandbox_mode`／`approval_policy`，角色应用路径却不投影这些字段；模板已移除无效的 `sandbox_mode`。只读指令仍只是行为约定，见 [08 的固定实现与采用边界](../../docs/08-multi-agent.md#51-codex-子-agent配置作用域先于人数)。

主配置不设置审批、沙箱、网络、信任、凭据或持久授权，不安装工具，也不授予发布或部署权限。采用前另核目标环境是否提供 Goals、浏览器、子 Agent、网络和模型；独立云任务、托管 Work 与 API 编排各有能力边界，本地 TOML 不是统一配置。

**依据**（first-hand，2026-12-30）：[配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)与 [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) 官方文档。

## 验证范围

**在获授权的临时项目中，先核加载与权限，再演练恢复。** 记录 `codex --version`、实际模型/effort 和有效权限，核配置加载及角色出现，使用无副作用的读取任务确认审查行为。如果父环境允许写入，不以本角色没有编辑文件证明它被强制只读。仅在已获准的独立只读测试环境中，使用无秘密合成文件验证实际拒绝写入。不为补证而改生产配置；运行受阻就记录具体阻碍。

恢复演练至少覆盖失败后中断、改动后未验证、通过后又改动三种状态；观察是否保留失败、识别陈旧证据并选取相关复验。

**验证边界（local-measured）**：CLI 0.180.0、隔离临时配置与合成 Git 仓，无账号或模型调用。安装、同名和缺文件／字段的发现路径已实测；启动校验也能区分重复与正确合并的 `[agents]`。项目内的行为和收益仍由真实任务验证。
