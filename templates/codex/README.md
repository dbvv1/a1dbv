# Codex 原生可选模板

> 评级：🧪 **按需试用**（2026-12-13 已在原生 Windows `codex-cli 0.172.0` 隔离 `CODEX_HOME` 下实测 `--strict-config` 配置解析与 `app-server` 的 `config/read`／`skills/list` 发现；在线模型执行、角色实际委派与 macOS／Linux 运行时仍未实测，接入目标项目后仍需按任务实测权限）。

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
- **非交互信任门禁与 Hook 边界**：CI 或新工作树跑 `codex exec`／`codex review` 须显式加 `--trust`，否则默认跳过未信任目录的 `.codex/config.toml`、hooks 与 exec policies。注意三点：① 未信任目录仍加载 `.agents/skills/*/SKILL.md`，不能把 `skills/list` 可见当 `config.toml` 已生效；② 目录信任只解锁 `.codex/hooks.json` 发现，本机 `/hooks` 审批写入 `$CODEX_HOME` `[hooks.state]` 哈希前不会自动执行，且关联 `git worktree` 会静默回退读主检出的 `.codex/hooks.json`（`openai/codex#27133`）；③ `.codex/hooks.json` 严禁带 UTF-8 BOM 或混入 Claude `"type": "http"`（见[五模块双仓实测](../../docs/research/2026-12-17-codex-hooks-trust-worktree-and-control-plane-parity-trial.md)）。
- **项目级 MCP 环境变量转发**：Codex 不读 `.mcp.json`，`codex mcp add` 只写全局 `CODEX_HOME/config.toml`；共享项目 MCP 须在 `<repo>/.codex/config.toml` 写 `[mcp_servers.<name>]`，stdio 转发用 `env_vars = ["VAR"]`，HTTP 鉴权用 `bearer_token_env_var = "VAR"` 或 `env_http_headers = { "X-Api-Key" = "VAR" }`（勿写 `${VAR}` 字面量，HTTP `url` 服务禁用 `env`／`headers`；见[双客户端 MCP 实测](../../docs/research/2026-12-13-dual-client-mcp-onboarding-trial.md)与[`.codex` 治理实测](../../docs/research/2026-12-17-codex-project-mcp-and-toml-governance-parity-trial.md)）。
- **Windows 信任路径、编码与角色 TOML 校验**：① `CODEX_HOME/config.toml` 的 `[projects."..."]` 在 Windows 须用双反斜线路径（如 `D:\\work\\repo`），正斜线会匹配失败；② `SKILL.md` 与 `<skill>/agents/openai.yaml` 须存为无 BOM UTF-8 且 `allow_implicit_invocation` 用无引号 `true`/`false`（见[手动触发投影实测](../../docs/research/2026-12-17-cross-host-manual-skill-and-template-portability-trial.md)）；③ 离线校验主配置用 `codex --strict-config app-server --print-startup-config`，校验 `.codex/agents/*.toml` 角色三必填键（`name`、`description`、`developer_instructions`）用 `app-server` `config/read` 或运行 [17 · 离线排障](../../docs/17-troubleshooting.md)／[18 · PR CI 门禁](../../docs/18-team-adoption.md)（见[子代理角色实测](../../docs/research/2026-12-17-cross-host-subagent-role-schema-and-smuggling-parity-trial.md)）。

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

**依据**：本仓可移植性回归套件（`tests/test_template_portability.py`）与 [Codex 模板及决策页真实 CLI 运行时实测](../../docs/research/2026-12-13-codex-templates-and-decisions-runtime-trial.md)（2026-12-13，原生 Windows `codex-cli 0.172.0` 隔离 `CODEX_HOME`，Before `3/7` → After `7/7`；在线模型调用与他仓采用仍为未验证）。
