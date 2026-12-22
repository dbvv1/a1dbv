# Agent Sandbox, Proxy Secret Injection & Live-Mount Bomb Gate

纯 Python 标准库（零第三方依赖）离线审计门禁，用于落盘前静态拦截编码 Agent 沙箱配置与挂载工作区中的高危隔离漏洞：

1. **`RAW_SECRET_ENV_EXPOSURE`（HIGH）**：检测 `env`/`environment`/`containerEnv`/`remoteEnv` 中直接注入沙箱的明文凭据环境变量与密钥前缀（`sk-ant-`、`ghp_`、`AKIA`/`ASIA`、`glpat-`、`npm_`、`pypi-` 等）；合法占位符（`proxy-managed`、`PLACEHOLDER_*`、`${localEnv:...}`、`${containerEnv:...}`、`${input:...}`）与非密钥数值/模式开关（`MAX_OUTPUT_TOKENS`、`TOKEN_BUDGET`、`AUTH_MODE`、`ENABLE_OAUTH`）自动放行。
2. **`PRIVILEGED_OR_HOST_ESCAPE_FLAG`（CRITICAL / HIGH）**：拦截 `privileged: true`、`network_mode`/`pid`/`ipc: host`、挂载宿主 `docker.sock`/`podman.sock`/`containerd.sock` 或宿主敏感目录（`/`、`/etc`、`~/.ssh`）、`security_opt` unconfined、高危 `devices`（`/dev/kvm`、`/dev/mem`）、`user`/`remoteUser`/`containerUser` 为 `root`/`0:0`、`CAP_SYS_ADMIN`/`ALL`、DevContainer `runArgs` 提权参数、`docker-outside-of-docker`/`docker-in-docker` 特性，以及 `allowUnsandboxedCommands: true`、`enableWeakerNestedSandbox: true`。
3. **`MISSING_OR_WILDCARD_EGRESS_ALLOWLIST`（HIGH）**：拦截缺失出网域名白名单、通配放行（`*` / `0.0.0.0/0` / `*.com` 级宽泛 TLD 通配）、云元数据 SSRF 地址（`169.254.169.254` / `metadata.google.internal`）或未锁定 `strictAllowlist`。
4. **`PROXY_BINDING_UNPINNED`（HIGH / CRITICAL，防 CVE-2026-136998 回归）**：当启用凭据注入代理时，校验 `approved_domains` 无通配符/云元数据、`inject` 域名受精确 `approved_domains` 交集约束、绑定 `sha256:` 内容摘要（`kit_digest` / `config_digest`）以及开启 `audit_log`。
5. **`LIVE_WORKSPACE_RW_MOUNT_RISK`（MEDIUM / HIGH）**：对自治/不可信任务直接采用 `live_rw` 宿主实时挂载而非 `copy_diff_apply` / 隔离 worktree 回放给出告警（当任务声明 `untrusted_repo: true` 时升格为阻断级 HIGH）。
6. **`WORKSPACE_GIT_HOOK_BOMB`（CRITICAL）**：扫描工作区 `.git/hooks/*` 中非 `.sample` 的活动钩子，以及 `.git/config` 中的 `hooksPath` / 命令式 `fsmonitor` / `sshCommand` / `diff.external` / `core.askpass` / `filter.*.smudge|clean` / `merge.*.driver` / `!` shell 别名，同时放行良性 `pager=less|delta`、布尔 `fsmonitor=true|false` 与内置 `credential.helper=cache|store`。
7. **`WORKSPACE_IDE_TASK_BOMB`（HIGH）**：以 JSONC 解析器扫描 `.vscode/tasks.json` 中的 `"runOn": "folderOpen"` 自动执行任务、`.vscode/settings.json` 中的工作区相对路径可执行体覆盖（`git.path` 等）与 `LD_PRELOAD`/`NODE_OPTIONS` 注入，以及 `.envrc` 中的可疑命令。
8. **`WORKSPACE_BUILD_OR_PKG_BOMB`（HIGH）**：扫描 `Makefile` 中的 `$(shell ...)` 与 GNU `!=` 解析期外联/提权载荷，以及 `package.json` 的 `preinstall`/`install`/`postinstall`/`prepare`/`prepack` 生命周期脚本外泄/子进程执行模式。

10. **`WORKSPACE_SYMLINK_ESCAPE`（HIGH）与跨客户端／关联 Worktree 联动**：自动兼容 UTF-8 BOM JSONC／`package.json`（消除 BOM 静默绕过）、解析 `git worktree add` 关联工作树 `.git` 指针与 `commondir` 钩子／`config.worktree`、支持 Python `tomllib` 审计 Codex `.codex/config.toml`（`sandbox_mode = "danger-full-access"`、`[sandbox_workspace_write] network_access = true` 与明文密钥）、支持 `--discover-configs` 一键串联工作区内嵌 `.devcontainer/devcontainer.json` 与 `.codex/config.toml`，并阻断越出工作区根目录的软链与 Windows NTFS 目录联接点。

## 快速运行

```bash
# 运行 32 项内置自测（普通模式与 -O 模式均验证，支持 --json / --json-out）
python experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py --selftest --json
python -O experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py --selftest --json

# 重放 30 例固化公开 MIT/Apache 语料 + 边界 + 对抗绕过（输出 baseline vs calibrated 对照）
python experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py --replay-oss --json

# 审计仓库或 Monorepo 子包（自动上溯祖先 Git/工作区根与 linked worktree commondir，支持 --no-git-root / --repo）
python experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py \
  --workspace path/to/repo_or_subpackage \
  --discover-configs \
  --json
```

## 外部公开语料离线实测（2026-12-12）

语料清单见 [`oss_corpus/manifest.json`](oss_corpus/manifest.json)（8 个 MIT/Apache 仓的 12 份固化快照 + 6 例良性边界 + 12 例对抗绕过，30/30 SHA-256 校验）：

| 指标 | 改前（`baseline`） | 改后（`calibrated`） |
| :--- | :---: | :---: |
| 真实 OSS `devcontainer.json`（JSONC）解析崩溃 | `7/7` (`100.0%`) | `0/7` (`0.0%`) |
| 良性误报 / 崩溃（OSS + 边界，共 11 例） | `4/11` (`36.4%`) | `0/11` (`0.0%`) |
| 对抗绕过检出率（12 例） | `0/12` (`0.0%`) | `12/12` (`100.0%`) |
| 全量精确匹配（30 例） | `7/30` (`23.3%`) | `30/30` (`100.0%`) |

详见[真实开源沙箱与工作区语料重放校准记录](../../docs/research/2026-12-12-sandbox-egress-gate-real-oss-replay.md)。

## 退出码约定

- `0`：通过（0 条 CRITICAL / HIGH 阻断项）
- `1`：阻断（存在至少 1 条 CRITICAL / HIGH 风险项）
- `2`：参数缺失、路径不存在或配置文件解析失败

## 适用边界与「未验证」声明

- **证据层级**：已完成本仓 `32/32` 双模式内置自测 + 30 例外部公开 MIT/Apache 语料离线重放校准 + 6 座外部开源仓（`svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1`、`bottle@4bf4816`、`Python-Markdown@748c156`、`oil-ui@6abfc51`）Monorepo 子包与隔离工作树实测（见 [`docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md`](../../docs/research/2026-12-18-monorepo-sandbox-hooks-pg-migration-edit-and-judge-oss-trial.md)）；**他仓 CI 采用 = 0**，本轮改动独立盲评为**未评**。
- 本工具为**离线静态审计门禁**，不启动真实 MicroVM/Docker 守护进程，不验证云端沙箱内核逃逸或真实 MITM TLS 终止性能（均标为**「未验证」**）。
- 工作区炸弹扫描覆盖常见高危入口，但不能替代副本工作区（`copy` / `worktree` + 人工审阅 `diff` 后 `apply`）和宿主最小权限原则。
