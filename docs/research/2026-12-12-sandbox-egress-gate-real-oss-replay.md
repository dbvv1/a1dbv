# 沙箱与挂载炸弹门禁真实开源语料重放校准记录（2026-12-12）

**结论**：未校准版 [`check_sandbox_egress_gate.py`](../../experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py) 在 7/7 份真实公开 MIT `devcontainer.json`（JSONC）上全部解析崩溃，良性误报/崩溃 `4/11`（36.4%），12 例对抗绕过检出 `0/12`（0.0%）。补齐 JSONC 解析、DevContainer Schema（`containerEnv`/`remoteEnv`/`runArgs`/`remoteUser`/DooD 特性）与工作区边界规则后，30 例固化语料匹配率由 `7/30` 升至 `30/30`（JSONC 崩溃 `0/7`、良性误报 `0/11`、对抗检出 `12/12`），常规与 `python -O` 24/24 自测全通过。
**证据层级**：本仓样板自测（24/24）+ 外部公开 MIT/Apache 语料离线实测（30/30，SHA-256 固化）；**他仓 CI 采用 = 0**，独立外部盲评 = **未评**。

> 核查日期：2026-12-12  
> 关联读者入口：[10 · 安全 §3.7](../10-security.md#37-编码-agent-沙箱隔离代理凭据注入与防挂载炸弹门禁)、[16 · 自建 Agent §4.8](../16-building-agents.md#48-执行沙箱与凭据边界选型brain-outside-secrets-outside)  
> 语料清单：[`experiments/agent-sandbox-egress-gate/oss_corpus/manifest.json`](../../experiments/agent-sandbox-egress-gate/oss_corpus/manifest.json)

## 1. 语料构成（30 例离线固化，SHA-256 校验）

- **12 份真实公开 MIT / Apache-2.0 上游快照**（8 个仓库，固定 commit SHA 与原始字节）：
  - `devcontainers/templates@39b7d06eca`（MIT）：Python、TypeScript-Node、Go、`docker-in-docker`、`docker-outside-of-docker` 5 份 `devcontainer.json`
  - `microsoft/vscode-remote-try-python@2cde56f217`（MIT）、`microsoft/vscode-remote-try-node@56c12dca91`（MIT）：2 份 `devcontainer.json`
  - `psf/requests@76dfda3dbb`（Apache-2.0）、`cli/cli@402901daf9`（MIT）：2 份真实 `Makefile`（含良性 `$(shell go env GOOS)`）
  - `vitejs/vite@b021d811b9`（MIT）、`typicode/husky@3f0023dc10`（MIT）：2 份真实 `package.json`
  - `microsoft/vscode-python@c51d8d02ae`（MIT）：1 份真实 `.vscode/tasks.json`
- **6 例良性边界**：JSONC 加固 DevContainer（含 `${localEnv:...}`、`MAX_OUTPUT_TOKENS`、`AUTH_MODE`）、`${input:...}`/`${containerEnv:...}` 占位符与 `TOKEN_BUDGET`/`ENABLE_OAUTH`、良性 `.git/config`（`pager=less -FRX`/`delta`、`fsmonitor=false|true`、`credential.helper=cache`）、JSONC `.vscode/tasks.json`（`runOn=default`）、良性 `Makefile` `$(shell git rev-parse)`。
- **12 例对抗绕过**：DevContainer `runArgs`（`--privileged`、`--network=host` + `docker.sock`）、`containerEnv` 裸密钥、`remoteUser: "root"`、`security_opt: ["seccomp:unconfined"]` + `/dev/kvm` + `/:/host-root`、出网 `*.com` + `169.254.169.254`、代理 `approved_domains: ["*"]`、`.git/config` `diff.external`/`core.editor`/`filter.lfs.smudge`、JSONC 注释绕过 `.vscode/tasks.json` `folderOpen`、`.vscode/settings.json` 相对 `git.path` 与 `LD_PRELOAD`、`Makefile` GNU `!=` 与 `$(shell python3 -c os.system)`、`package.json` `node -e child_process.execSync`。

## 2. 改前 vs 改后实测对照

执行命令：`python experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py --replay-oss`

| 指标 | 改前（`baseline`） | 改后（`calibrated`） | 根因与改法 |
| :--- | :---: | :---: | :--- |
| 真实 OSS DevContainer JSONC 解析崩溃 | `7/7`（100.0%） | `0/7`（0.0%） | 原脚本用严格 `json.loads` 直接在首行 `//` 注释崩溃；改为字符串感知 JSONC 剥离注释与尾逗号 |
| 良性误报 / 崩溃（OSS + 边界） | `4/11`（36.4%） | `0/11`（0.0%） | 识别 `${localEnv:...}`/`${input:...}`/`${containerEnv:...}` 与非密钥开关；放行良性 `core.pager`、布尔 `fsmonitor=true|false`、`credential.helper=cache|store` |
| 对抗绕过检出率（TPR） | `0/12`（0.0%） | `12/12`（100.0%） | 补齐 `containerEnv`/`remoteEnv`/`runArgs`/`remoteUser`/DooD & DinD 特性、`security_opt`/`devices`/宿主根挂载、TLD 通配与云元数据 SSRF、`.git/config` 分节解析、JSONC `.vscode/tasks.json` & `.vscode/settings.json`、`Makefile` `!=` 与 `child_process`/`os.system` |
| 全量 30 例精确匹配 | `7/30`（23.3%） | `30/30`（100.0%） | 30/30 SHA-256 校验通过；常规与 `python -O` 24/24 自测全通过 |

## 3. 适用边界与未验证声明

- **适用**：在本地或 CI 合入前静态拦截 DevContainer / 沙箱 JSON/JSONC 配置错误、代理通配绑定与常见工作区自动执行炸弹；同时揭示“官方默认 DevContainer 模板默认无出网白名单，`docker-outside-of-docker` 会直接挂载宿主 `docker.sock`”。
- **未验证**：真实云端 MicroVM 内核逃逸抗性、真实 MITM TLS 终止代理吞吐与兼容性、他仓真实 CI 流水线采用后的长期误报率、以及独立外部盲评。
