# Codex 原生可选模板

> 评级：🧪 **按需试用**（依据 Codex 官方配置与 Skills 文档静态核对，接入目标项目后请用 `codex --version` 与只读任务实测权限）。

**已有配置先保留；任务确有中断恢复或独立审查缺口时，只合并对应组件。** 简单改字不用采用整包。已有 `PROGRESS.md`、计划或任务记录就复用它，Skill 正文复制后可独立使用，不依赖本仓库脚本或目录。

## 按需采用，不整包覆盖

| 当前需要 | 选哪个文件、放在哪里 |
|---|---|
| 调整项目的 Codex 配置 | 审查 [`.codex/config.toml.example`](.codex/config.toml.example)，只合并所需项到目标项目 `.codex/config.toml`；去掉 `.example` 后才作为配置使用 |
| 独立审查角色 | 按需复制 [`.codex/agents/a1dbv_reviewer.toml`](.codex/agents/a1dbv_reviewer.toml) 到目标项目同一路径，先核下节的有效权限 |
| 保存或恢复一次有实际中断成本的任务 | 复制整个 [checkpoint-resume](.agents/skills/checkpoint-resume/SKILL.md) 技能目录到 `.agents/skills/checkpoint-resume/` |
| 核对多项验收与当前版本证据 | 复制整个 [verify-completion](.agents/skills/verify-completion/SKILL.md) 技能目录到 `.agents/skills/verify-completion/` |

已有同名配置或技能时先比差异再合并。Codex 从当前目录向仓库根目录逐级查找 `.agents/skills`，每个技能需包含 `name` 与 `description`；仅有 `.claude/skills` 不会被 Codex 自动发现。合入目标项目后的目录结构如下，既可自动匹配也可通过 `$checkpoint-resume` 或 `$verify-completion` 显式调用：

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

**依据**：[Build skills](https://learn.chatgpt.com/docs/build-skills) 官方文档。

## 配置选择与边界

**先核模型、并发和权限的实际值，再决定取消哪几行注释：**
- **单次尝鲜不改配置文件**：只试一次新模型用 `codex --model gpt-6.2-sol` 即可；注意 `.codex/config.toml` 里若显式写了 `default_subagent_model`，子 Agent 不会随主模型的命令行单次覆盖自动换代。
- **固定深入审查档位**：模板四行模型／effort 默认保持注释；确需固定主／子审查档为 `gpt-6.2-sol` / `high` 时，先确认 CLI ≥ 0.166.0 且账号具备权限（见[官方升级说明](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)，2026-11-19 核实；日常任务起点仍见[模型与档位分工](../../docs/decisions/model-roles.md)）。
- **并发线程上限**：示例 `max_concurrent_threads_per_session = 3` 不含主线程，是否值得开启并行应与单 Agent 耗时／返工对照。
- **非交互目录信任门禁（`0.169.0+`）**：在 CI 或新建工作树通过 `codex exec`／`codex review` 使用模板前先核合法授信与实际加载。当前[CLI 参考](https://learn.chatgpt.com/docs/cli/reference)明确 `--trust` 会保存项目的信任状态供本次与未来会话使用，并非临时开关；不要作为通用启动参数或用于未获授权项目（2026-12-30核）。未信任时项目配置层不加载，保留真实边界。

| 配置责任 | 采用方式 |
|---|---|
| 主配置的子 Agent 默认值 | `[agents]` 的 `enabled`、`max_concurrent_threads_per_session`、`default_subagent_model`、`default_subagent_reasoning_effort` 按当前参考核实 |
| 独立角色 | 放在 `.codex/agents/`，以 `name` 标识；同名角色只保留一种配置定义 |
| reviewer 的模型与 effort | 角色不指定，使用已解析默认值；显式调用或角色覆盖仍可能改变它们 |
| reviewer 的只读边界 | 由父会话／宿主的有效权限保证硬性只读。角色仅请求只读，发现测试需要写入时交回已有相应授权的执行者；也不能承诺执行会写缓存或临时文件的测试 |

Codex 0.162.1 虽可解析角色文件的 `sandbox_mode`／`approval_policy`，角色应用路径却不投影这些字段；模板已移除无效的 `sandbox_mode`。只读指令仍只是行为约定，见 [08 的固定实现与采用边界](../../docs/08-multi-agent.md#51-codex-子-agent配置作用域先于人数)。

主配置不设置审批、沙箱、网络、信任、凭据或持久授权，不安装工具，也不授予发布或部署权限。采用前另核目标环境是否提供 Goals、浏览器、子 Agent、网络和模型；独立云任务、托管 Work 与 API 编排各有能力边界，本地 TOML 不是统一配置。

**依据**：[配置参考](https://learn.chatgpt.com/docs/config-file/config-reference)与 [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) 官方文档。

## 验证范围

**在获授权的临时项目中，先核加载与权限，再演练恢复。** 记录 `codex --version`、实际模型/effort 和有效权限，验证配置加载、角色出现、允许读取与拒绝写入。运行受阻就记录具体阻碍，保留权限边界。

恢复演练至少覆盖失败后中断、改动后未验证、通过后又改动三种状态；观察是否保留失败、识别陈旧证据并选取相关复验。

**依据**：本仓可移植性回归套件（`tests/test_template_portability.py`）。
