# Codex 模板与决策页真实 CLI 运行时跨模块实测（`codex-cli 0.172.0`）

> **结论**：
> 1. 此前标记“运行时未实测”的 [`templates/codex/`](../../templates/codex/README.md) 及配套决策页（[`docs/decisions/skills-and-plugins.md`](../decisions/skills-and-plugins.md)、[`docs/decisions/permissions-and-hooks.md`](../decisions/permissions-and-hooks.md)）在原生 Windows `codex-cli 0.172.0`（隔离 `CODEX_HOME`，未触碰全局配置）下按原样指引执行仅通过 **3/7**（12.72s），暴露 **4 类真实运行时失败与误导边界**。
> 2. 将 4 条有效改法写回实际读者入口并按改后指引复跑后，主任务（跨模块配置 + 权限 + Skill 发现）与第二边界任务（Monorepo 兄弟包 `.agents/skills/` 隔离 + `agents/openai.yaml` 依赖解析）全部通过（**7/7**，11.13s）。
> 3. **证据层级与未验证边界**：本轮由未参与文档编写的真实 `codex-cli 0.172.0` 二进制作为独立验收入口完成离线配置解析与 JSON-RPC 发现验证；**在线 LLM API 模型调用、子 Agent 实际委派执行、macOS／Linux `0.172.0` 运行时、Claude Code 实机客户端及他仓采用（0）均仍为未验证，独立盲评状态为未评（`UNREVIEWED`）**。

## 1. 实测入口与环境

- **日期与环境**：2026-12-13，Windows 11 Enterprise x64，`codex-cli 0.172.0`，每次运行均在全新隔离 `CODEX_HOME` 与独立临时 Git 仓库内执行，零全局配置改动、零新增合成检查器。
- **读者入口链（跨 4 个模块）**：
  1. [`templates/codex/README.md`](../../templates/codex/README.md) 与 `.codex/config.toml.example`、`.agents/skills/{checkpoint-resume,verify-completion}/SKILL.md`
  2. [`templates/README.md`](../../templates/README.md)（总入口模板表）
  3. [`docs/decisions/skills-and-plugins.md`](../decisions/skills-and-plugins.md)（Codex Skill 与 `agents/openai.yaml` 核验）
  4. [`docs/decisions/permissions-and-hooks.md`](../decisions/permissions-and-hooks.md)（Codex 沙箱、审批与自动审查配置）
- **独立验收入口**：直接调用本机 `codex --strict-config app-server`（JSON-RPC `initialize` → `config/read(includeLayers=true)` + `skills/list(cwds=[...], forceReload=true)`）及 `codex --strict-config features list`。

## 2. 修改前后实测对照（Task 1 主任务 + Task 2 边界任务）

| 用例 | 任务模块 | 改前（原样指引） | 改后（回写读者入口后） | 实测耗时（前 / 后） | 暴露根因与返工点 |
|---|---|---|---|---|---|
| T1-1 未信任目录配置与 Skill 联检 | `templates/codex` + `skills-and-plugins` | **FAIL**（`config.agents=None`，但 `skills/list` 仍返回 2 个 repo Skill） | **PASS**（信任后双检 `disabledReason=None` 且 `agents.max_concurrent_threads_per_session=3`） | 3030.0ms / 1134.5ms | `0.172.0` 在未信任目录禁用 `.codex/config.toml`/hooks/exec policies，但**仍加载 `.agents/skills/`**；原指引未警示该不对称行为 |
| T1-2 Windows 信任路径分隔符 | `templates/codex` + `permissions-and-hooks` | **FAIL**（`[projects."D:/.../repo"]` 正斜线静默不匹配，`config.agents=None`） | **PASS**（使用双反斜线转义路径后项目层生效） | 184.8ms / 0.0ms（并入双检） | TOML 读者常改用正斜线避转义，但 Windows `0.172.0` 仅匹配反斜线规范路径，失败无报错仅静默禁用项目配置 |
| T1-3 离线严格字段校验入口 | `permissions-and-hooks` + `templates/codex` | **FAIL**（`codex --strict-config features list` 退出码 1） | **PASS**（改用 `codex --strict-config app-server` `config/read`，含取消注释 4 行 `gpt-6.2-sol`/`high` 配置均 `rc=0`；另以未知键负例确认会 `rc=1` 拒收） | 65.8ms / 98.3ms | `features` 子命令不支持 `--strict-config`；原指引未给出离线严格校验可用子命令 |
| T1-4 Windows UTF-8 BOM 编辑 `SKILL.md` | `templates/codex` + `skills-and-plugins` | **FAIL**（`checkpoint-resume` 消失，报 `missing YAML frontmatter delimited by ---`） | **PASS**（按改后边界保存为无 BOM UTF-8，2 个 Skill 零错误发现） | 1940.6ms / 1024.1ms | `.codex/config.toml` 容忍 UTF-8 BOM，但 `SKILL.md` 解析器遇到 BOM 会判缺 `---` frontmatter，形成隐蔽不对称陷阱 |
| T1-5 权限片段与模板合并校验 | `permissions-and-hooks` + `templates/codex` | **PASS**（`approval_policy=on-request`、`sandbox_mode=workspace-write`、`approvals_reviewer=auto_review`、`agents.max_concurrent_threads_per_session=3`） | **PASS**（保持零退步） | 122.6ms / 97.0ms | 原文 TOML 片段与模板字段均通过 `--strict-config` 严格校验 |
| T2-6 Monorepo 根会话 vs 子包 Skill 隔离（第二任务） | `skills-and-plugins` + `instruction-files` | **PASS**（根 `cwds` 返回 `[]`，`packages/pkg-a` 仅见 `pkg-a-skill`，不串读 `pkg-b-skill` 或 `.claude/skills/`） | **PASS**（保持一致） | 2400.7ms / 1983.9ms | 确认根会话不会自动发现子包 `.agents/skills/`，且 Codex 不发现 `.claude/skills/` |
| T2-7 子包 `agents/openai.yaml` 依赖解析（第二任务） | `skills-and-plugins` | **PASS**（`openai.yaml` 解析出 `mcp: context7`；另对比 `SKILL.md` frontmatter 写法仍返回 `None`） | **PASS**（保持一致） | 935.7ms / 920.7ms | 跨模块复验 `0.172.0` 仍保持 frontmatter 静默忽略、`agents/openai.yaml` 生效的边界 |
| **合计** | **跨 4 模块（2 任务 7 项）** | **3/7（12.720s）** | **7/7（11.133s）** | **12.720s / 11.133s** | **0 新增合成检查器；4 条真实防坑边界已回写读者入口** |

## 3. 适用边界与未验证声明

- **谁应采用上述改法**：在原生 Windows 上使用 `codex-cli 0.172.0+`、按需引入项目级 `.codex/config.toml` 或 `.agents/skills/` 的开发者与团队。
- **何时不适用**：
  - 仅使用全局配置、不放项目级 `.codex/` 或 `.agents/skills/` 的项目，无需配置项目信任键。
  - 需要验证模型是否真正遵守 `a1dbv_reviewer.toml` 只读指令或 Skill 正文时，本轮离线解析**不能替代**带真实模型推理与沙箱权限拦截的在线演练。
- **明确未验证项**：在线 LLM API 执行与子 Agent 实际派发、macOS／Linux 平台 `codex-cli 0.172.0` 行为、Claude Code 实机客户端加载、外部他仓实际采用（当前 `0`）、独立盲评（当前 `未评 / UNREVIEWED`）。
