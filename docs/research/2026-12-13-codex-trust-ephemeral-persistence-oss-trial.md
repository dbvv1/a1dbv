# Codex CLI `--trust` 在 `--ephemeral` 与显式 `untrusted` 目录下的真实持久化边界实测（2026-12-13）

**结论**：`docs/decisions/instruction-files.md` 原文建议在未信任目录（CI／新 Runner）运行 `codex exec`／`review` 时直接传 `--trust`，未提示其全局持久化副作用。2026-12-13 在原生 Windows `codex-cli 0.172.0` 上用隔离 `CODEX_HOME` 对两座未修改外部公开仓（`Python-Markdown/markdown@748c156`、`bottlepy/bottle@4bf4816`）离线实测确认：① 即使同时传 `--ephemeral` 且离线调用失败，`codex exec --ephemeral --trust` 仍会立即把 `[projects."..."] trust_level = "trusted"` 永久写入 `$CODEX_HOME/config.toml`（后续共享同一 `CODEX_HOME` 的会话将默认信任该项目及其沙箱外 MCP）；② 对已被显式标记 `trust_level = "untrusted"` 的目录，传 `--trust` 不会覆盖，而是直接退出 `1`（`54–65ms`）报错 `is marked as untrusted. Update its trust setting first.`；③ 改用一次性隔离 `CODEX_HOME` 并在其中写入项目信任键后，项目 `.codex/config.toml` 正常生效（`configWarning` 消失）且宿主全局 `config.toml` 零改动。

**证据分层**：本记录属于 **他仓实做**（在两座未修改上游工作树的公开 Python 仓库隔离副本上调用真实 `codex-cli 0.172.0` 离线验证，零模型 API 调用、零触碰真实用户 `~/.codex`）；**他仓采用 = 0**；**独立盲评 = 未评**（本地无可用外部评审后端，不造分数）。

## 1. 读入口与误导点

- `docs/decisions/instruction-files.md`（“查未信任目录（CI／新 Runner）”）
- `docs/decisions/permissions-and-hooks.md`（Codex 离线校验与 Windows 信任路径边界）

`codex exec --help`（`codex-cli 0.172.0`）对 `--trust` 的真实定义是：
> `Save trust for this project and future chats, including MCP commands outside the sandbox. Persists even with --ephemeral. Does not override an explicitly untrusted project`

若读者在共享 CI Runner 或一次性审查陌生仓库时照旧指引运行 `codex exec --ephemeral --trust`，会误以为 `--ephemeral` 保证了无副作用，实际却将永久信任写入了共享 `$CODEX_HOME/config.toml`。

## 2. 双仓 Before vs After 实测结果

在两座公开仓（各附无害项目级 `.codex/config.toml`：`project_doc_max_bytes = 65536`）的隔离副本上分别运行四组对照：

| 仓库 | 对照场景 | 实测结果 | 关键现象 |
| --- | --- | --- | --- |
| **`Python-Markdown/markdown@748c156`** | 基线未信任目录（`codex app-server` `config/read`） | 触发 `configWarning` | 明确禁用 `Project-local config, hooks, and exec policies` |
| `Python-Markdown/markdown@748c156` | **Before**：`codex exec --ephemeral --trust`（离线失败） | **`persistedTrustDespiteEphemeral: true`** | 即使 `--ephemeral` 且调用未成功，仍将 `trust_level = "trusted"` 写入 `$CODEX_HOME/config.toml` |
| `Python-Markdown/markdown@748c156` | **Before**：已显式 `untrusted` + `codex exec --ephemeral --trust` | **`rc=1`**（`65ms`），`remainedUntrusted: true` | 报错 `is marked as untrusted. Update its trust setting first.`，未覆盖 |
| `Python-Markdown/markdown@748c156` | **After**：独立临时 `CODEX_HOME` 写入 `trust_level = "trusted"` | `configWarning` 消失，`globalConfigUntouched: true` | 项目配置生效且不污染宿主全局配置 |
| **`bottlepy/bottle@4bf4816`**（第二仓边界） | 基线未信任目录 | 触发 `configWarning` | 禁用项目本地配置、hooks 与 exec policies |
| `bottlepy/bottle@4bf4816` | **Before**：`codex exec --ephemeral --trust` | **`persistedTrustDespiteEphemeral: true`** | 复现同一永久写入副作用 |
| `bottlepy/bottle@4bf4816` | **Before**：已显式 `untrusted` + `--trust` | **`rc=1`**（`54ms`），`remainedUntrusted: true` | 复现同一拒绝覆盖报错 |
| `bottlepy/bottle@4bf4816` | **After**：独立临时 `CODEX_HOME` 写入 `trust_level = "trusted"` | `configWarning` 消失，`globalConfigUntouched: true` | 项目配置生效且宿主全局配置零改动 |

## 3. 适用边界与未验证范围

- **适用 `--trust`**：本机个人环境中明确要长期信任的自有仓库（且未在 `config.toml` 中显式标为 `untrusted`）。
- **禁止直接对共享 `~/.codex` 用 `--trust`**：共享 CI Runner、一次性审查第三方仓库、或误以为 `--ephemeral` 不落盘的临时脚本；应为当次执行指定独立的临时 `CODEX_HOME`（Windows 路径键需双反斜线转义）。
- **未验证边界**：在线模型回合中 `AGENTS.md` 被跳过与加载的端到端行为差异（本轮严格离线未发外部 API 请求）；以及 macOS／Linux 下符号链接目录对信任路径键规范化的影响。
