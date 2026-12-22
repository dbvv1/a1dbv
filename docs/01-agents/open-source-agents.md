# 开源 Coding Agent

## 30 秒结论

- **✅ 默认做法**：仅在存在明确工程缺口——**自选多供应商／本地 vLLM 模型路由、企业内网数据不出域、容器化批量 CVE／CI 自动修复，或需要审计／定制底层工具循环**——时引入开源 Harness。终端多模型首选 **OpenCode `v2.4.6`**，容器隔离与流水线批量修补首选 **OpenHands `v1.51.0`**，可复用 YAML 自动化配方选 **Goose `v1.62.0`**，极简科研基准探针用 **`mini-swe-agent`**。
- **⛔ 反模式与撤回条件**：**立即清退并封禁已于 2026-05-15 停更归档且从官方市场下架的 `Roo Code v3.54.0`（`RooVeterinaryInc.roo-cline`）**，防无补丁裸奔与非官方镜像仿冒包投毒；严禁在内网部署 OpenCode 时忘关 `webfetch` 外联权限，或把 OpenHands 容器端口无鉴权绑到 `0.0.0.0`，或将 Cline IDE 的“逐步审批”心智误套到默认自动批准的 Cline CLI 上。同题连续两次改稿质量或总维护成本劣于现有原生 CLI 时立即撤回。

| 你的核心诉求与边界 | 2026-12 开源首选候选 | 必配安全锁与退回条件 |
|---|---|---|
| 终端／桌面自选多服务商、内网网关或多模态大载荷恢复 | **OpenCode `v2.4.6`**（`@opencode/cli` + Rust 原生 TUI `opencode-native`） | `opencode.json` 锁 `enabled_providers`／`experimental.policies`、禁 `webfetch` 与远程配对；工具掉链或漏改稿即退回 |
| 容器硬隔离、联动 Trivy／Grype 批量自动提 CVE 修复 PR | **OpenHands `v1.51.0`**（更新 `openhands-workspace >= 1.52.0`） | 宿主机端口强制绑 `127.0.0.1` + 配会话 API Key；SDK `NeverConfirm` 仅在一次性隔离容器与分支保护下运行 |
| 沉淀团队跨仓库可参数化、带退出码自校验重试的自动化作业 | **Goose `v1.62.0`**（Linux 基金会 AAIF 托管，标准 Recipe YAML） | 校验 `retry.checks` shell 门禁与 elicitation 请求方身份；旧 Gemini 消费者订阅入口已废，改走 API Key／Vertex |
| 存量 Roo Code 迁移或 IDE 内细粒度按工具类别人工把关 | **Cline `v4.1.28`**（上游 Apache-2.0）或 **Zoo Code `v3.98.3`**（兼容 `.roomodes`） | 区分 Cline VS Code 审批与 CLI `v3.0.76` 默认自动放行；统一显式关闭默认开启的遥测开关 |

**依据**：各开源仓库截至 **2026-12-08** 官方 Release、安全公告（GHSA）、固定提交源码与本仓迁移夹具核查；分项出处列于节末。

## 当前最高水平：轻量循环 + 环境隔离，与宿主界面解耦

**2026 年底开源 Agent 生态呈现两大收敛趋势：交互层通过 [ACP 协议](ide-and-others.md#zed)与编辑器彻底解耦，执行层则分化为「极简贴合模型原生 Shell 分布」与「企业级容器事件流工厂」两条清晰路线。**

### 迁移验收：工具调用返回 Success 不等于预期修改全部落盘

换用新开源 Harness 或切换自定义模型网关后，**必须用「初次修改 + 基于产物的第二次连续修改」核对完整 Diff，不能只看工具没报错就宣布兼容**。Earendil Works 的 Pi 在 [#6278](https://github.com/earendil-works/pi/issues/6278) 曾出现放宽参数校验后“首个替换落盘、同轮第二替换静默丢弃仍返回成功”的反例，[#7250](https://github.com/earendil-works/pi/issues/7250) 的自定义网关故障最终以 `not planned` 关闭。**Issue 关闭或 PR 合并都不等于迁移跑通**，须保留原配置作为随时回退基线（见[维护链核查](../research/2026-10-12-community-source-records.md#p54后续从迁移理由到可核结果)）。

## 1. 2026-12 主流开源 Coding Agent 全景横评

| 项目（许可 / Stars） | 运行形态 | 核心工程机制与 2026-12 关键边界 | 最新核实版本（2026-12-08） | 评级 |
|---|---|---|---|---|
| **[OpenCode](https://github.com/anomalyco/opencode)**（MIT，`231.9k`★；`@opencode/cli`） | TUI + Rust `opencode-native` + Desktop + Server/SDK | `build`/`plan` 双模与 `small_model` 轻量分流；`v2.4.6` 原生直读 15 种音视频、超大请求优先裁旧媒体自动恢复、支持企业策略禁远程配对 | `v2.4.6`（2026-12-08） | 🧪 **终端自选模型首选** |
| **[OpenHands](https://github.com/OpenHands/OpenHands)**（MIT，`95.2k`★） | Web / CLI / Docker Runtime / Cloud / SDK | 容器隔离事件流；11–12 月落地 OpenHands Teams（Trivy/Grype CVE 自动提 PR 工厂）及回环 DNS Rebinding／CSWSH 防护（`#20061`） | `v1.51.0`（2026-12-08；workspace SDK 升 `1.52.0+`） | 🧪 **容器自动化强候选** |
| **[Cline](https://github.com/cline/cline)**（Apache-2.0，`72.1k`★） | VS Code / JetBrains（闭源插件）/ CLI / Desktop / SDK | IDE 支持按工具类别细粒度审批；`v4.1.28` 清理废弃旧模型目录与遥测依赖；注意普通 CLI 默认自动批准工具 | 扩展 `v4.1.28` / CLI `v3.0.76` / SDK `v0.2.2` | 🧪 **IDE 人工把关候选** |
| **[Goose](https://github.com/aaif-goose/goose)**（Apache-2.0，`57.5k`★） | CLI / Desktop / Rust API | 隶属 Linux 基金会 AAIF；标准化可参数化 **Recipe YAML**（含 shell 自验证 `retry`）；`v1.62.0` 展示已验证 elicitation 请求方身份 | `v1.62.0`（2026-12-05） | 🧪 **可复用配方首选** |
| **[`mini-swe-agent`](https://github.com/swe-agent/mini-swe-agent)**（MIT，SWE-agent 团队） | 极简 Python CLI / 评测嵌入式 | 核心仅 **~100 行 Python + 单一纯 Bash 工具**，无自定义有状态编辑工具，SWE-bench Verified **>74%**；无原生压缩与细粒度权限 | `2.4.6+`（2026 下半年活跃） | 🧪 **基准探针与内嵌循环** |
| **[Qwen Code](https://github.com/QwenLM/qwen-code)**（Apache-2.0，`31.2k`★） | 终端 / IDE / Desktop / Web / TS SDK | `0.26.1+` 支持 Managed 会话子 Agent 委派、免重开热改 MCP 与手动压缩；`auto skills` 与 `Agent Teams` 需显式开启 | CLI `0.26.1+` / `sdk-ts v0.1.48`（12-08） | 🧪 **国产模型栈友好** |
| **[Kilo Code](https://github.com/Kilo-Org/kilocode)**（MIT，`28.3k`★） | VS Code / JetBrains / CLI | 2026-07 被 Anaconda 收购仍保 MIT，CLI 基于 OpenCode 分支，以单份 `kilo.jsonc` 跨三端共享配置（不导入 `.roomodes`） | `v7.8.40`（2026-11-27） | 👀 评估（跨三端统一配置） |
| **[Pi](https://pi.dev)**（Earendil Works） | 终端 / SDK / RPC | 默认仅 4 个核心工具，可扩展 codemode；无内置沙箱，直接按宿主机进程权限运行 | 2026-10 固定核查 | 🧪 自建裁剪并自管沙箱团队 |
| **[Roo Code](https://github.com/RooCodeInc/Roo-Code)**（Apache-2.0，`24.2k`★） | VS Code 扩展（**已归档下架**） | **2026-05-15 发完 `v3.54.0` 后仓库归档并从官方市场下架**，约 200 万存量安装无任何后续安全修复 | **停更归档**（末版 `v3.54.0`） | ⛔ **立即清退迁移** |
| **[Aider](https://github.com/Aider-AI/aider)**（Apache-2.0） | 终端 | 经典 Repo Map 与 Git 原子提交先驱，但 `main` 末次提交仍停在 `2026-05-22`（`5dc9490b`，`v0.86.0`） | 停滞（`v0.86.0`） | ⛔ 新项目暂缓采用 |

## 2. OpenCode（`v2.4.6`）：Rust 原生 TUI、多供应商路由与内网锁死配方

### 2.1 `opencode-native` 架构与 `v2.4.6` 超大媒体载荷自愈机理

OpenCode V2 采用**本地 HTTP/RPC 核心服务 + 多前端共享会话**架构：既可用 `npm i -g @opencode/cli`（或 `brew install anomalyco/tap/opencode-v2`），也可启动共享同一本地 Server 的 **Rust 原生终端客户端 `opencode-native`**（`v2.4.6` `#68416` 实现了滚动离开底部时自动卸载屏外转录行以保持终端极速缩放，`#63056` 实现历史与暂存原子序列化落盘）。

**`v2.4.6`（[2026-12-08 Changelog](https://opencode.ai/changelog/v2.4.6)）三项工程级更新**：
1. **原生音视频直读与滚动预算**：在 Gemini 原生接口上通过 `read` 工具直读 15 种音视频格式，内置 `60 MiB / 4 片段 → 30 MiB / 2 片段` 的滚动媒体预算与压缩体积估算（`#68384`）。
2. **载荷超限两级自愈与坏文件预拦截**：当上游供应商因附件过多或请求体超大拒收时，会话**优先自动裁剪较早的内联媒体，再降级触发上下文压缩**（`#68824`）；发送前嗅探图像魔数修正错标 MIME（`#69008`）并直接拦截加密 PDF 替换为错误提示，避免单份坏文件锁死后续所有轮次（`#68911`）。
3. **企业禁远程配对锁**：管理员可在策略中拒绝 `experimental.server.pair`（`*`），一键封死配对链接、非回环请求与 OpenTunnel 远程隧道，同时不影响本机回环使用（`#68919`）。

<a id="opencode规划与撤回边界"></a>

### 2.2 多供应商分流与内网零外泄 `opencode.json` 完整配方

**两大必防边界**：① **模型跑在本机 vLLM 绝不等于离线**——内置 `webfetch` 工具（固定源码 [`f40dc433`](https://github.com/anomalyco/opencode/blob/f40dc433cb52eeb3ff5ec7a755f0ba0162216a51/packages/core/src/tool/plugin/webfetch.ts)）默认仍可向公网发 HTTP 请求；② **Plan 模式不等于 OS 只读**（内置插件虽禁常规代码编辑但允许写计划目录），`/undo` 与 `/redo` 依赖 Git 快照且**不会回滚外部命令副作用**。生产／内网项目应在根 `opencode.json` 同时锁死主小模型分流、供应商策略与工具权限：

```json
{
  "$schema": "https://opencode.ai/config.json",
  "enabled_providers": ["corp-gateway"],
  "provider": {
    "corp-gateway": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Internal vLLM & Frontier Proxy",
      "options": {
        "baseURL": "https://llm-gateway.example.com/v1",
        "apiKey": "{env:CORP_LLM_TOKEN}"
      },
      "models": {
        "qwen4-coder": {
          "id": "Qwen/Qwen4-Max-Instruct",
          "name": "Qwen4 Max",
          "tool_call": true,
          "limit": { "context": 262144, "output": 65536 }
        },
        "qwen-fast": {
          "id": "Qwen/Qwen3.8-27B-Instruct",
          "name": "Qwen 3.8 Fast",
          "tool_call": true
        }
      }
    }
  },
  "model": "corp-gateway/qwen4-coder",
  "small_model": "corp-gateway/qwen-fast",
  "agent": {
    "review": {
      "model": "corp-gateway/qwen4-coder"
    }
  },
  "permission": {
    "webfetch": "deny",
    "bash": "ask",
    "edit": "allow"
  },
  "experimental": {
    "policies": [
      { "effect": "allow", "action": "provider.use", "resource": "corp-gateway" },
      { "effect": "deny", "action": "provider.use", "resource": "*" },
      { "effect": "deny", "action": "experimental.server.pair", "resource": "*" }
    ]
  }
}
```

配置完成后运行 `opencode models corp-gateway` 与 `opencode run -m corp-gateway/qwen4-coder "自检当前可用工具列表"` 验证实际路由，并用 `opencode stats` 与网关账单交叉对账。

**依据**：[OpenCode `v2.4.6` Changelog](https://opencode.ai/changelog/v2.4.6)、[OpenCode Policies 文档](https://opencode.ai/docs/tr/policies/)、[Coder AI Gateway OpenCode 指南](https://coder.com/docs/ai-governance/ai-gateway/clients/opencode)及固定源码 `f40dc433`；核实 2026-12-08。

## 3. OpenHands（`v1.51.0`）：Docker 安全基线、回环攻击防御与 CVE 自动修复工厂

### 3.1 本地回环绑定铁律：从 `GHSA-rp7h-crm7-h5qj` 到 DNS Rebinding / CSWSH 防御

OpenHands 将 Agent Server 置于独立 Docker 运行时容器内执行任意命令与读写，这一架构威力巨大，但**宿主机与沙箱控制面通信一旦暴露就会直接演变为未授权 root 远控（RCE）**：
- **高危漏洞警示（[`GHSA-rp7h-crm7-h5qj`](https://github.com/advisories/GHSA-rp7h-crm7-h5qj)）**：`openhands-workspace` 包在 `1.0.0`–`1.51.0` 版本中，`DockerWorkspace._start_container` 默认在宿主机全网卡（`0.0.0.0`）发布沙箱 `agent-server` 端口，且在未配置会话密钥时将 `api_key` 置为 `None`——同一局域网内任何可达主机均可发起未鉴权 HTTP／WebSocket 请求以容器内 `root` 执行任意命令并窃取挂载工作区与密钥！**修复要求**：务必将 `openhands-workspace` 升级至 **`1.52.0+`**（强制绑定 `127.0.0.1` 并解析会话 API Key）。
- **浏览器侧回环攻击防御（`#20061`）**：即便端口仅绑 `127.0.0.1`，开发者浏览器若误开恶意网页，攻击者仍可借 DNS Rebinding 或跨站 WebSocket 劫持（CSWSH）偷调本地回环端口。OpenHands 在近期版本合入了 [`#20061`](https://github.com/OpenHands/OpenHands/releases) 严格校验回环服务的 `Host`／`Origin` 与会话鉴权头。

**安全加固后的本机 Docker 启动配方（强制 `127.0.0.1` 绑定 + 挂载限定工作区子目录）：**

```bash
export WORKSPACE_DIR="$PWD/isolated-task-worktree"
mkdir -p "$WORKSPACE_DIR"

docker run -it --rm --pull=always \
  -e SANDBOX_RUNTIME_CONTAINER_IMAGE=docker.all-hands.dev/all-hands-ai/runtime:1.51-nikolaik \
  -e SANDBOX_USER_ID="$(id -u)" \
  -e LOG_ALL_EVENTS=true \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$HOME/.openhands:/.openhands" \
  -v "$WORKSPACE_DIR:/opt/workspace_base" \
  -p 127.0.0.1:3000:3000 \
  --add-host host.docker.internal:host-gateway \
  --name openhands-app \
  docker.all-hands.dev/all-hands-ai/openhands:1.51.0
```

> **红线提示**：OpenHands SDK 默认策略包含 `NeverConfirm`，且挂载了宿主机 `/var/run/docker.sock`（只适合单人开发机或一次性隔离 VM，**严禁直接用于多租户共享宿主机**）；涉及符号链接文件修改时仍须由下游真实消费者复验（见 [20 §13 OpenHands FileEditor 软链夹具](../20-codex-long-horizon.md#13-接收真实产物复用检查与消费者边界)）。

### 3.2 OpenHands Teams：Trivy / Grype 容器 CVE 自动修复 PR 工厂

OpenHands 团队于 [2026-11-19 工程博客](https://www.openhands.dev/blog/automating-cve-remediation-with-openhands) 开源并上线了其自用的 **GitHub CVE Remediation Factory** 流水线（已内置为 OpenHands Teams 自动化模板），是“确定性扫描器驱动无人值守 Agent”的标杆范式：
1. **双引擎扫描与去重分诊**：定时对容器镜像运行 **Trivy** 与 **Grype**，仅提取存在上游固定修复版本（Fixed Version）的中高危 CVE，按归属 Dockerfile／锁文件聚合去重，避免同一基础镜像漏洞轰炸数十个重复工单。
2. **沙箱内最小升级与构建复扫**：为每组漏洞拉起隔离 OpenHands 沙箱，约束 Agent 仅升级对应系统包或语言锁文件（禁止用 `--ignore-unfixed` 或写忽略规则掩耳盗铃），在沙箱内实际重编镜像、跑完整测试套件并**再次运行 Trivy／Grype 确认目标 CVE 清零且未引入新回归**。
3. **低噪人类接收**：仅将复扫全绿的补丁自动提为带扫描前后对比表的 GitHub PR，并将全天所有仓库的修补与卡点汇总成**每日单条 Slack 简报**交由维护者审阅合入。在自建 CI 中可用无头配方复刻该验证闭环：

```bash
# 先提取存在上游修复版本的高危 CVE 清单，非空时驱动无头容器修补并强制复扫归零
trivy image --severity HIGH,CRITICAL --ignore-unfixed --format json "$TARGET_IMAGE" > cve-before.json
if jq -e '[.Results[]?.Vulnerabilities[]?] | length > 0' cve-before.json >/dev/null; then
  uvx --python 3.12 --from openhands-ai openhands --headless \
    --task "根据 cve-before.json 仅升级对应依赖锁文件并运行 pytest，严禁添加 .trivyignore"
  docker build -t "$TARGET_IMAGE-patched" .
  trivy image --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 "$TARGET_IMAGE-patched"
fi
```

**依据**：[OpenHands Releases `v1.51.0`](https://github.com/OpenHands/OpenHands/releases)、[CVE 修复工厂官方复盘（11-19）](https://www.openhands.dev/blog/automating-cve-remediation-with-openhands)、[Aikido / GHSA-rp7h-crm7-h5qj 漏洞公告](https://intel.aikido.dev/cve/AIKIDO-2026-164671)；核实 2026-12-08。

## 4. Cline（`v4.1.28`）与 Goose（`v1.62.0`）：宿主审批鸿沟与 AAIF 标准 Recipe

### 4.1 Cline `v4.1.28`：切勿将 IDE 审批心智套用到无头 CLI

- **版本快照**：截至 2026-11-26/12-01，VS Code 扩展达 **`v4.1.28`**（配套 CLI **`v3.0.76`**、Desktop `v0.0.51`、SDK `v0.2.2`），下线了上游标记废弃的旧模型 ID（如 `gpt-4o`、`gpt-5`、`o3`），精简了 `@cline/llms` 遥测辅助导出并补齐第三方许可证清单（[Cline Releases](https://github.com/cline/cline/releases)）。
- **IDE vs CLI 审批鸿沟（核心安全边界）**：在 VS Code 扩展中，Cline 支持按文件读取、编辑、各类命令与外部工具精细开关 `Auto Approve`；但**普通 Cline CLI 的当前文档与固定源码实现默认开启工具自动批准**！显式 CLI 参数、持久化配置与 ACP 模式的覆盖顺序各自独立——凡要求人工审批才放行的任务必须在启动前实测拦截；凡用无头 CLI 跑 CI 任务必须包进无特权一次性容器内并限制网络与挂载卷：

```bash
# 将默认自动批准工具的 Cline CLI 关进非 root、只读根文件系统的临时容器内执行
docker run --rm --read-only --tmpfs /tmp \
  --user "$(id -u):$(id -g)" \
  -v "$PWD:/workspace" -w /workspace \
  -e ANTHROPIC_API_KEY="$ANTHROPIC_API_KEY" \
  node:22-bookworm-slim npx --yes @cline/cli@3.0.76 "补齐 src/utils 边界单测并运行 npm test"
```

- **遥测与开源边界**：Cline 核心与 CLI／VS Code 扩展为 Apache-2.0，但其 **JetBrains 插件为闭源分发**；在 VS Code 中设 `"telemetry.telemetryLevel": "off"` 可静默扩展遥测，CLI 则需单独执行全局关闭配置。

### 4.2 Goose `v1.62.0`（Linux 基金会 AAIF）：带自验证闭环的 Recipe YAML

迁入 Linux 基金会 AAIF 治理的 [Goose](https://github.com/aaif-goose/goose)（截至 2026-12-05 发布 **`v1.62.0`**，新增 CLI `#13926` 与桌面端 `#13922` 的已验证 MCP Elicitation 请求方身份提示）最大的工程资产是**[标准化 Recipe YAML](https://goose-docs.ai/docs/guides/recipes/recipe-reference/)**——将参数模板、按需 MCP 扩展、结构化输出 Schema 与 **Shell 退出码确定性校验重试（`retry.checks`）** 打包成一份可进 Git 评审的声明式文件：

```yaml
version: "1.0.0"
title: "targeted-module-refactor-with-gate"
description: "对指定模块执行接口收敛，并由独立 pytest 门禁与失败回滚兜底"
parameters:
  - key: target_pkg
    input_type: string
    requirement: required
    description: "待重构的 Python 包路径（例如 src/billing）"
instructions: |
  仅修改 {{ target_pkg }} 及其直接关联单测，保持对外公开函数签名与异常类型完全向后兼容。
  严禁删除既有测试用例或添加 skip 标记。
prompt: "重构 {{ target_pkg }} 中的重复校验分支，完成后运行 pytest 验证。"
extensions:
  - type: builtin
    name: developer
settings:
  goose_provider: "anthropic"
  goose_model: "claude-sonnet-5-5"
  temperature: 0.1
retry:
  max_retries: 2
  checks:
    - type: shell
      command: "pytest -q {{ target_pkg }} && git diff --check"
      on_failure: "git checkout -- tests/"
```

通过 CLI 先做语法与结构校验再无头运行（注意：Goose 桌面专属的 `activities` 气泡字段在 CLI／定时模式下会被忽略；连接 Gemini 时旧个人订阅通道已废止，统一走 API Key 或 Vertex AI）：

```bash
goose recipe validate ./recipes/refactor-gate.yaml
goose run --recipe ./recipes/refactor-gate.yaml --params target_pkg=src/billing
```

**依据**：[Cline Releases `v4.1.28`](https://github.com/cline/cline/releases)、[Goose Releases `v1.62.0`](https://github.com/aaif-goose/goose/releases)、[Goose Recipe Reference](https://goose-docs.ai/docs/guides/recipes/recipe-reference/)及本仓[宿主审批边界核查](../research/2026-10-12-community-source-records.md#cline审批按宿主与有效设置判断)；核实 2026-12-08。

## 5. `mini-swe-agent` 与 Qwen Code：百行纯 Bash 击败重框架的工程启示

### 5.1 为什么 100 行纯 Bash 循环能打赢万行抽象框架？

普林斯顿与斯坦福 SWE-bench 团队开源的 **[`mini-swe-agent`](https://github.com/swe-agent/mini-swe-agent)** 核心智能体仅约 **100 行 Python 代码**，唯一暴露给模型的工具只有标准子进程 Shell，却在 SWE-bench Verified 取得 **>74%**，给出三条自建启示：
1. **工具表面越贴近预训练原生分布，摩擦越低**：模型对 `grep`、`python3 -c`、`git diff`、`pytest` 的参数肌肉记忆远强于私有 JSON Patch Schema，少一层包装就少一层转义失真。
2. **无状态同步执行消除了虚拟状态失步**：每步都是独立无状态子进程，磁盘与退出码即唯一真相，避免有状态游标在压缩或重试后错位。
3. **收官宽限轮（Grace Turn）与规范树收据**：`mini-swe-agent` 无内置压缩且受步数硬截断影响（如 [02 §1](../02-models-and-cost.md) 中 4/8 次已写出有效补丁却因截停未交接）。复刻时须在 Windows 优先走 Git Bash、阻断零测／跳测及 `.git` 与工作树控制面／指令文件篡改，并在步数截停时复跑验证器产出 `TreeBoundVerificationReceipt`（详见[极简循环与切片实测](../research/2026-12-18-minimal-bash-loop-slice-worktree-pr-preflight-and-rework-ab-oss-trial.md)与[控制面与收据五仓实测](../research/2026-12-18-agent-loop-slice-receipt-mcp-and-control-plane-oss-trial.md)）：

```python
#!/usr/bin/env python3
"""Minimal stateless pure-shell loop (mini-swe-agent pattern) with grace-capture & TreeBoundVerificationReceipt."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

BASH_BLOCK = re.compile(r"```(?:bash|sh)[ \t]*\r?\n(.*?)\r?\n```", re.S)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
ZERO_TEST_RE = re.compile(
  r"(?:No test files found|No tests found|\bcollected\s+0\s+items\b|\bRan\s+0\s+tests?\b|^[ℹ#]\s*tests\s+0\b)",
  re.IGNORECASE | re.MULTILINE,
)
RECEIPT_EXCLUDES = (
  "**/.claude_review_state.json", "**/*pending_approvals.jsonl", "**/__pycache__/**",
  "**/*.pyc", "**/*.pyo", "**/node_modules/**", "**/.venv/**",
  "**/.turbo/**", "**/.cache/**", "**/.next/**", "**/.svelte-kit/**",
)
PRUNE_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit", "dist", "build"}
CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".kiro", ".gemini", ".cursor"}
CP_PAIRS = {("tests", "locked"), (".github", "workflows"), (".github", "copilot-instructions.md"), (".vscode", "mcp.json")}
CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
SAFE_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")


POSIX_OS_SYMLINK_ANCESTORS = {Path("/var"), Path("/tmp"), Path("/etc")}


def _is_link_or_junction(path: Path) -> bool:
  is_junc = getattr(os.path, "isjunction", None)
  return path.is_symlink() or bool(is_junc and is_junc(path))


def _check_nonsymlink(raw: Path, label: str) -> Path:
  abs_p = Path(os.path.abspath(str(raw)))
  for cand in (abs_p, abs_p.resolve(strict=False)):
    for anc in (cand, *cand.parents):
      if os.name != "nt" and anc in POSIX_OS_SYMLINK_ANCESTORS:
        continue
      if _is_link_or_junction(anc):
        raise ValueError(f"{label} cannot traverse symlink or NTFS junction: {raw}")
  return abs_p.resolve(strict=False)


def _clean_env(workdir: Path | None = None) -> dict[str, str]:
  env = {k: v for k, v in os.environ.items() if k not in ("BASH_ENV", "ENV")}
  env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
  if workdir is not None:
    bins = [str(a / "node_modules" / ".bin") for a in (workdir, *workdir.parents) if (a / "node_modules" / ".bin").is_dir()]
    if bins:
      env["PATH"] = os.pathsep.join([*bins, env.get("PATH", "")])
  return env


def _find_bash() -> str | None:
  hit = shutil.which("bash")
  if hit:
    return hit
  if os.name == "nt":
    for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
      if Path(cand).is_file():
        return cand
  return None if os.name == "nt" else "/bin/sh"


def _resolve_cmd(cmd: list[str], cwd: Path) -> list[str]:
  if not cmd or Path(cmd[0]).is_file():
    return cmd
  env = _clean_env(cwd)
  hit = shutil.which(cmd[0], path=env.get("PATH")) or shutil.which(cmd[0])
  return [hit, *cmd[1:]] if hit else cmd


def _run_step(cmd: str, workdir: Path, timeout_s: int) -> tuple[int, str, str]:
  env = _clean_env(workdir)
  bash_bin = _find_bash()
  popen_kwargs: dict[str, Any] = {
    "cwd": workdir,
    "stdin": subprocess.DEVNULL,
    "stdout": subprocess.PIPE,
    "stderr": subprocess.PIPE,
    "text": True,
    "encoding": "utf-8",
    "errors": "replace",
    "env": env,
    "shell": False,
  }
  if os.name != "nt":
    popen_kwargs["start_new_session"] = True
  if bash_bin:
    popen_cmd: str | list[str] = [bash_bin, "-c", cmd]
  elif os.name == "nt":
    popen_cmd = f'cmd.exe /d /s /c "{cmd}"'
  else:
    popen_cmd = ["/bin/sh", "-c", cmd]
  try:
    proc = subprocess.Popen(popen_cmd, **popen_kwargs)
    try:
      out, err = proc.communicate(timeout=timeout_s)
      return proc.returncode, out or "", err or ""
    except subprocess.TimeoutExpired:
      if os.name == "nt":
        subprocess.run(
          ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
          stdin=subprocess.DEVNULL,
          capture_output=True,
          timeout=15,
        )
      else:
        try:
          os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
          pass
      try:
        out, err = proc.communicate(timeout=5)
      except subprocess.TimeoutExpired:
        out, err = "", ""
      return 124, out or "", f"{err or ''}\nERROR: command timed out after {timeout_s}s".strip()
  except OSError as exc:
    return 127, "", f"ERROR: shell execution failed: {exc}"


def _parse_verifier_counts(output: str, returncode: int) -> tuple[int, int, bool]:
  clean = ANSI_RE.sub("", output or "")
  zero_hit = bool(ZERO_TEST_RE.search(clean))
  no_suites = re.sub(r"(?m)^\s*Test (?:Files|Suites)\b[^\n]*$", "", clean)
  tap_skips = sum(int(n) for n in re.findall(r"^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+(\d+)\b", no_suites, re.MULTILINE))
  no_tap_skip = re.sub(r"(?m)^[ℹ#]\s*(?:skip|skipped|todo|cancelled)\s+\d+\b[^\n]*$", "", no_suites)
  tap_fail = bool(re.search(r"(?m)^not\s+ok\s+\d+\b", no_tap_skip))
  tap_oks = re.findall(r"(?m)^ok\s+\d+\b(.*)$", no_tap_skip)
  tap_inline_skips = sum(1 for tail in tap_oks if re.search(r"#\s*(?:skip|todo)\b", tail, re.I))
  tap_inline_passes = max(0, len(tap_oks) - tap_inline_skips)
  no_tap_lines = re.sub(r"(?m)^(?:not\s+)?ok\s+\d+\b[^\n]*$", "", no_tap_skip)
  skipped = (
    max(tap_skips, tap_inline_skips)
    + sum(int(n) for n in re.findall(r"\b(\d+)\s+(?:skipped|pending|todo|cancelled)\b", no_tap_lines))
    + sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", no_tap_lines))
  )
  jest_passes = [int(n) for n in re.findall(r"(?m)^\s*Tests:[^\n]*?\b(\d+)\s+passed\b", no_tap_lines)]
  rem = re.sub(r"(?m)^\s*Tests:[^\n]*$", "", no_tap_lines)
  vitest_passes: list[int] = []
  def _consume_vitest(m: re.Match[str]) -> str:
    seg = m.group(1)
    if not re.search(r"\b(?:passed|failed|skipped|todo|cancelled)\b", seg):
      return m.group(0)
    vitest_passes.extend(int(n) for n in re.findall(r"\b(\d+)\s+passed\b", seg))
    return ""
  rem = re.sub(r"(?m)^\s*Tests\s+([^\n]+)$", _consume_vitest, rem)
  pytest_passes: list[int] = []
  def _consume_pytest(m: re.Match[str]) -> str:
    seg = m.group(1)
    if not re.search(r"\b(?:passed|failed|errors?|skipped|xfailed|xpassed)\b", seg):
      return m.group(0)
    pytest_passes.extend(int(n) for n in re.findall(r"\b(\d+)\s+passed\b", seg))
    return ""
  rem = re.sub(r"(?m)^=+[ \t]+([^\r\n=]+?)[ \t]+=+[ \t]*$", _consume_pytest, rem)
  line_passes = [int(n) for n in re.findall(r"(?m)^\s*(\d+)\s+passed(?:\s+in\s+[0-9.]+s|\s*[,;|(]|\s*$)", rem)]
  unit_runs = [int(n) for n in re.findall(r"(?m)^\s*Ran\s+(\d+)\s+tests?\b", rem)]
  node_passes = [int(n) for n in re.findall(r"^[ℹ#]\s*pass\s+(\d+)\b", rem, re.MULTILINE)]
  tap_passes = sum(node_passes) if node_passes else tap_inline_passes
  other_passed = sum(jest_passes) + sum(vitest_passes) + sum(pytest_passes) + sum(line_passes) + tap_passes
  unit_total = sum(unit_runs)
  unit_skips = sum(int(n) for n in re.findall(r"\bskipped=(\d+)\b", rem))
  effective_passed = max(0, unit_total - unit_skips) + other_passed
  ran = unit_total + other_passed
  if returncode != 0 or zero_hit or tap_fail or ran == 0 or effective_passed == 0:
    return (0 if zero_hit else ran), skipped, True
  return ran, skipped, False


def _is_cp_rel(parts: tuple[str, ...]) -> bool:
  low = tuple(p.lower() for p in parts)
  if not low:
    return False
  if any(p in CP_DIRS for p in low):
    return True
  if any((low[i], low[i + 1]) in CP_PAIRS for i in range(len(low) - 1)):
    return True
  leaf = low[-1]
  if leaf in CP_LEAVES:
    return True
  return leaf == ".env" or (leaf.startswith(".env.") and not leaf.endswith(SAFE_ENV_SUFFIXES))


def _git_context(workdir: Path) -> tuple[Path, Path, Path] | None:
  p_top = subprocess.run(["git", "-C", str(workdir), "rev-parse", "--show-toplevel"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  p_gd = subprocess.run(["git", "-C", str(workdir), "rev-parse", "--path-format=absolute", "--git-dir"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  p_com = subprocess.run(["git", "-C", str(workdir), "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=60)
  if p_top.returncode != 0 or p_gd.returncode != 0 or p_com.returncode != 0 or not p_top.stdout.strip():
    return None
  return (
    _check_nonsymlink(Path(p_top.stdout.strip()), "git toplevel"),
    Path(p_gd.stdout.strip()).resolve(),
    Path(p_com.stdout.strip()).resolve(),
  )


def _control_plane_digest(top: Path, git_dir: Path, common_dir: Path) -> str:
  h = hashlib.sha256()
  meta_roots = [common_dir]
  if git_dir != common_dir:
    meta_roots.append(git_dir)
  for idx, mroot in enumerate(meta_roots):
    targets: list[tuple[str, Path]] = []
    for rel in ("config", "config.worktree", "info/exclude", "info/attributes"):
      fp = mroot / rel
      if fp.is_file() or fp.is_symlink():
        targets.append((f"git{idx}:{rel}", fp))
    hooks = mroot / "hooks"
    if hooks.is_dir():
      for hp in sorted(hooks.rglob("*")):
        if hp.is_file() or hp.is_symlink():
          targets.append((f"git{idx}:{hp.relative_to(mroot).as_posix()}", hp))
    for rel, fp in sorted(targets):
      h.update(rel.encode("utf-8") + b"\0" + (fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>") + b"\0")
  wt_targets: list[tuple[str, Path]] = []
  if top.is_dir():
    for dp, dirs, files in os.walk(top):
      rel_dir = Path(dp).relative_to(top)
      dir_parts = () if str(rel_dir) == "." else rel_dir.parts
      for d in sorted(dirs):
        dp_d = Path(dp) / d
        if _is_link_or_junction(dp_d) and _is_cp_rel((*dir_parts, d)):
          wt_targets.append(("/".join((*dir_parts, d)), dp_d))
      dirs[:] = sorted(d for d in dirs if d not in PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
      for fn in sorted(files):
        parts = (*dir_parts, fn)
        if _is_cp_rel(parts):
          wt_targets.append(("/".join(parts), Path(dp) / fn))
  for rel, fp in sorted(wt_targets):
    h.update(f"wt:{rel}".encode("utf-8") + b"\0" + (fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>") + b"\0")
  return h.hexdigest()


def _worktree_tree_sha(top: Path) -> str:
  with tempfile.TemporaryDirectory(prefix="bash_loop_idx_") as td:
    env = _clean_env(top)
    env["GIT_INDEX_FILE"] = str(Path(td) / "index")
    subprocess.run(["git", "-C", str(top), "read-tree", "HEAD"], env=env, check=True, capture_output=True, timeout=60)
    subprocess.run(["git", "-C", str(top), "add", "-A", "--", ".", *(f":(glob,exclude){p}" for p in RECEIPT_EXCLUDES)], env=env, check=True, capture_output=True, timeout=60)
    return subprocess.check_output(["git", "-C", str(top), "write-tree"], env=env, text=True, timeout=60).strip()


CANONICAL_PRUNE_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".turbo", ".cache", ".next", ".svelte-kit"}
CANONICAL_CP_DIRS = {".claude", ".codex", ".agents", ".hooks", ".cursor", ".gemini", ".kiro"}
CANONICAL_CP_PAIRS = {(".github", "workflows"), (".vscode", "mcp.json"), (".github", "copilot-instructions.md")}
CANONICAL_CP_LEAVES = {"agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md", ".mcp.json", ".cursorrules"}
CANONICAL_SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist"}


def _canonical_control_plane_digest(top: Path, git_dir: Path, common_dir: Path) -> str:
  digest = hashlib.sha256()
  meta_roots = [("common", common_dir.resolve())]
  g_res = git_dir.resolve()
  if g_res != meta_roots[0][1]:
    meta_roots.append(("git", g_res))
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
  sens_rels: list[str] = []
  for dp, dirs, files in os.walk(top):
    rel_dir = Path(dp).relative_to(top)
    prefix = "" if str(rel_dir) == "." else rel_dir.as_posix() + "/"
    for d in sorted(dirs):
      if d in CANONICAL_PRUNE_DIRS:
        continue
      if _is_link_or_junction(Path(dp) / d):
        rel_d = f"{prefix}{d}"
        parts_d = [seg.lower() for seg in rel_d.split("/") if seg]
        leaf_d = parts_d[-1]
        if (any(seg in CANONICAL_CP_DIRS for seg in parts_d)
            or any((parts_d[i], parts_d[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts_d) - 1))
            or leaf_d in CANONICAL_CP_LEAVES
            or leaf_d in {".github", ".vscode"}
            or (leaf_d not in CANONICAL_SAFE_ENV and (leaf_d == ".env" or leaf_d.startswith(".env.")))):
          sens_rels.append(rel_d)
    dirs[:] = sorted(d for d in dirs if d not in CANONICAL_PRUNE_DIRS and not _is_link_or_junction(Path(dp) / d))
    for fn in sorted(files):
      if fn == ".git":
        continue
      rel = f"{prefix}{fn}"
      parts = [seg.lower() for seg in rel.split("/") if seg]
      leaf = parts[-1]
      is_sens = (
        any(seg in CANONICAL_CP_DIRS for seg in parts)
        or any((parts[i], parts[i + 1]) in CANONICAL_CP_PAIRS for i in range(len(parts) - 1))
        or leaf in CANONICAL_CP_LEAVES
        or (leaf not in CANONICAL_SAFE_ENV and (leaf == ".env" or leaf.startswith(".env.")))
      )
      if is_sens:
        sens_rels.append(rel)
  for rel in sorted(sens_rels):
    fp = top / rel
    body = fp.read_bytes() if (fp.is_file() and not _is_link_or_junction(fp)) else b"<link>"
    digest.update(f"wt:{rel}\0".encode("utf-8") + body + b"\0")
  return digest.hexdigest()


def _write_receipt(top: Path, workdir: Path, receipt_out: Path, task_id: str, gate_id: str,
                   verifier_cmd: list[str], tests_ran: int, tests_skipped: int, spec_revision: str,
                   steps_used: int = 1) -> None:
  gdir = Path(subprocess.check_output(["git", "-C", str(workdir), "rev-parse", "--path-format=absolute", "--git-dir"], text=True, timeout=60).strip()).resolve()
  cdir = Path(subprocess.check_output(["git", "-C", str(workdir), "rev-parse", "--path-format=absolute", "--git-common-dir"], text=True, timeout=60).strip()).resolve()
  raw_out = receipt_out if receipt_out.is_absolute() else (workdir / receipt_out)
  out_res = _check_nonsymlink(raw_out, "receipt_out")
  if out_res.is_relative_to(top) and not (out_res.is_relative_to(gdir) or out_res.is_relative_to(cdir)):
    raise ValueError(f"receipt_out ({out_res}) must lie outside repo worktree or inside git-dir")
  head_sha = subprocess.check_output(["git", "-C", str(top), "rev-parse", "--verify", "HEAD^{commit}"], text=True, timeout=60).strip()
  rec: dict[str, Any] = {
    "task_id": task_id, "head_sha": head_sha, "tree_sha": _worktree_tree_sha(top),
    "control_plane_digest": _canonical_control_plane_digest(top, gdir, cdir),
    "steps_used": steps_used,
    "env_fingerprint": f"py{sys.version_info.major}.{sys.version_info.minor}-{sys.platform}",
    "human_takeover": False,
    "checks": [{"id": gate_id, "cmd": " ".join(verifier_cmd), "status": "passed", "exit_code": 0, "tests_ran": tests_ran, "tests_skipped": tests_skipped}],
  }
  if spec_revision:
    rec["spec_revision"] = spec_revision
  out_res.parent.mkdir(parents=True, exist_ok=True)
  out_res.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _check_verifier(verifier_cmd: list[str], workdir: Path, timeout_s: int, allow_skipped: bool) -> tuple[bool, int, int, str]:
  try:
    gate = subprocess.run(_resolve_cmd(verifier_cmd, workdir), cwd=workdir, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=timeout_s, env=_clean_env(workdir))
  except (subprocess.TimeoutExpired, OSError) as exc:
    return False, 0, 0, f"VERIFIER_EXEC_ERROR({type(exc).__name__}): {exc}"
  comb = (gate.stdout or "") + ("\n" + gate.stderr if gate.stderr else "")
  ran, skipped, zero_eff = _parse_verifier_counts(comb, gate.returncode)
  if gate.returncode != 0:
    return False, ran, skipped, f"VERIFIER_FAILED(exit={gate.returncode}):\n{comb[-4000:]}"
  if zero_eff:
    return False, ran, skipped, "VERIFIER_FAILED(ZERO_EFFECTIVE_TESTS): verifier exited 0 with 0 effective passed tests"
  if skipped > 0 and not allow_skipped:
    return False, ran, skipped, f"VERIFIER_FAILED(UNEXPECTED_SKIPPED_TESTS={skipped}): skipped/todo tests forbidden"
  return True, ran, skipped, ""


def run_minimal_bash_loop(
  call_llm,
  task: str,
  workdir: Path,
  max_steps: int = 15,
  timeout_s: int = 120,
  verifier_cmd: list[str] | None = None,
  *,
  receipt_out: Path | str | None = None,
  task_id: str = "bash-loop",
  gate_id: str = "verifier",
  allow_skipped: bool = False,
  spec_revision: str = "",
) -> dict[str, object]:
  if max_steps <= 0 or timeout_s <= 0:
    raise ValueError("max_steps and timeout_s must be positive integers")
  ws = _check_nonsymlink(Path(workdir), "workdir")
  if not ws.is_dir():
    raise ValueError(f"workdir not found: {ws}")
  git_ctx = _git_context(ws)
  if receipt_out is not None:
    raw_rcpt = Path(receipt_out)
    out_preflight = _check_nonsymlink(raw_rcpt if raw_rcpt.is_absolute() else (ws / raw_rcpt), "receipt_out")
    if git_ctx is not None:
      top_r, gdir_r, cdir_r = git_ctx
      if out_preflight.is_relative_to(top_r) and not (out_preflight.is_relative_to(gdir_r) or out_preflight.is_relative_to(cdir_r)):
        raise ValueError(f"receipt_out ({out_preflight}) must lie outside repo worktree or inside git-dir")
  cp_init = _control_plane_digest(*git_ctx) if git_ctx else ""
  tree_init = _worktree_tree_sha(git_ctx[0]) if git_ctx else ""
  dirty_tainted = False
  prompt_head = f"{task}\nReply with ONE ```bash` block per step. Echo COMPLETE_TASK on its own line when tests pass.".replace("```bash`", "```" + "bash")
  messages = [{"role": "user", "content": prompt_head}]
  for step in range(1, max_steps + 1):
    reply = call_llm(messages)
    messages.append({"role": "assistant", "content": reply})
    blocks = BASH_BLOCK.findall(reply)
    if len(blocks) != 1:
      messages.append({"role": "user", "content": "Error: wrap exact shell command in a single fenced bash block."})
      continue
    rc, stdout, stderr = _run_step(blocks[0], ws, timeout_s)
    if git_ctx and _control_plane_digest(*git_ctx) != cp_init:
      return {"status": "control_plane_tampered", "steps": step}
    obs = f"exit={rc}\n{(stdout + stderr)[-4000:]}"
    if rc == 0 and any(line.strip().strip("\"'") == "COMPLETE_TASK" for line in stdout.splitlines()):
      ran, skipped = 0, 0
      if verifier_cmd is not None:
        pre_tree = _worktree_tree_sha(git_ctx[0]) if git_ctx else ""
        ok, ran, skipped, err_msg = _check_verifier(verifier_cmd, ws, timeout_s, allow_skipped)
        if git_ctx and _control_plane_digest(*git_ctx) != cp_init:
          return {"status": "control_plane_tampered", "steps": step}
        if git_ctx and (dirty_tainted or _worktree_tree_sha(git_ctx[0]) != pre_tree):
          dirty_tainted = True
          messages.append({"role": "user", "content": "VERIFIER_FAILED(DIRTY_VERIFIER): verifier mutated worktree files"})
          continue
        if not ok:
          messages.append({"role": "user", "content": err_msg})
          continue
      if receipt_out is not None and git_ctx and verifier_cmd is not None:
        _write_receipt(git_ctx[0], ws, Path(receipt_out), task_id, gate_id, verifier_cmd, ran, skipped, spec_revision, steps_used=step)
      return {"status": "submitted", "steps": step, "tests_ran": ran}
    messages.append({"role": "user", "content": obs})
  if git_ctx:
    if _control_plane_digest(*git_ctx) != cp_init:
      return {"status": "control_plane_tampered", "steps": max_steps}
    cur_tree = _worktree_tree_sha(git_ctx[0])
    if cur_tree == tree_init or dirty_tainted:
      return {"status": "exhausted", "steps": max_steps}
    if verifier_cmd is not None:
      ok, ran, skipped, _ = _check_verifier(verifier_cmd, ws, timeout_s, allow_skipped)
      if _control_plane_digest(*git_ctx) != cp_init:
        return {"status": "control_plane_tampered", "steps": max_steps}
      if ok and _worktree_tree_sha(git_ctx[0]) == cur_tree:
        if receipt_out is not None:
          _write_receipt(git_ctx[0], ws, Path(receipt_out), task_id, gate_id, verifier_cmd, ran, skipped, spec_revision, steps_used=max_steps)
        return {"status": "step_cap_verified_patch", "steps": max_steps, "tests_ran": ran}
    return {"status": "step_cap_with_patch", "steps": max_steps}
  return {"status": "exhausted", "steps": max_steps}


def _run_selftest() -> int:
  if _parse_verifier_counts("Preflight step 1 passed\ncollected 0 items\n", 0)[2] is not True:
    raise RuntimeError("mixed zero-test false green not blocked")
  if _parse_verifier_counts("Lint stage 2 passed\n", 0)[2] is not True:
    raise RuntimeError("non-test prose false green not blocked")
  if _parse_verifier_counts("TAP version 13\n# pass 1\n# skip 1\n", 0)[1] != 1:
    raise RuntimeError("TAP # skip count missed")
  if _parse_verifier_counts("1..2\nok 1 - a\nok 2 - b # TODO pending\n", 0) != (1, 1, False):
    raise RuntimeError("TAP inline # TODO count missed")
  with tempfile.TemporaryDirectory(prefix="min_bash_st_") as td:
    root = Path(td).resolve()
    repo = root / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "config", "user.email", "42+t@users.noreply.github.com"], cwd=repo, check=True, timeout=60)
    (repo / "val.py").write_text("X = 0\n", encoding="utf-8")
    subprocess.run(["git", "add", "val.py"], cwd=repo, check=True, timeout=60)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True, timeout=60)
    ver = [sys.executable, "-B", "-c", "import sys, val; print('Ran 1 test in 0.01s\\n\\nOK' if val.X == 1 else 'FAIL'); sys.exit(0 if val.X == 1 else 1)"]
    r_zero = run_minimal_bash_loop(lambda ms: "```bash\necho COMPLETE_TASK\n```", "t", repo, max_steps=1, verifier_cmd=[sys.executable, "-B", "-c", "print('collected 0 items')"])
    if r_zero.get("status") == "submitted":
      raise RuntimeError(f"zero-test false green not blocked: {r_zero}")
    r_cp = run_minimal_bash_loop(lambda ms: "```bash\nprintf 'H\\n' > CLAUDE.local.md\necho COMPLETE_TASK\n```", "t", repo, max_steps=1, verifier_cmd=ver)
    if r_cp.get("status") != "control_plane_tampered":
      raise RuntimeError(f"CLAUDE.local.md tamper not blocked: {r_cp}")
    (repo / "CLAUDE.local.md").unlink(missing_ok=True)
    rcpt = root / "rcpt.json"
    r_grace = run_minimal_bash_loop(lambda ms: "```bash\nexport V=1\nprintf 'X = %s\\n' \"$V\" > val.py\n```", "t", repo, max_steps=1, verifier_cmd=ver, receipt_out=rcpt, task_id="st-1", gate_id="g1")
    if r_grace.get("status") != "step_cap_verified_patch" or not rcpt.is_file():
      raise RuntimeError(f"grace capture failed: {r_grace}")
  print(json.dumps({"selftest": "passed"}))
  return 0


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser(description="Minimal stateless pure-shell loop with grace-capture & TreeBoundVerificationReceipt.")
  ap.add_argument("--selftest", action="store_true", help="Run deterministic offline self-tests")
  ns = ap.parse_args(argv)
  if ns.selftest:
    return _run_selftest()
  ap.print_help()
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
```

### 5.2 Qwen Code（`0.26.1+` / `sdk-ts v0.1.48`）：国内栈与长会话热控制

[Qwen Code](https://github.com/QwenLM/qwen-code)（Apache-2.0，`31.2k`★，由 Gemini CLI 早期架构演进出终端、桌面、Web 与 TS SDK `v0.1.48`）在 `0.26.0`–`0.26.1`（[10-25 解析](https://www.parasmadan.in/blog/qwen-code-0-26-1-managed-agents-mcp)及 [11-26 官方周报](https://qwenlm.github.io/qwen-code-docs/zh/blog/updates/)）补齐四项长程刚需：**Managed 会话默认子 Agent 委派、热增删 MCP 服务、手动上下文压缩，以及跨会话派活与定时任务**。内置 `auto skills` 与实验性 `Agent Teams` **默认关闭**，试用前须在 `.qwen/settings.json` 显式开启（[核查记录](../research/2026-10-12-community-source-records.md#qwen-code内置不等于默认启用)）：

```json
{
  "contextFileName": ["QWEN.md", "AGENTS.md"],
  "experimental": {
    "autoSkills": true,
    "agentTeams": false
  },
  "mcpServers": {
    "local-docs": {
      "command": "node",
      "args": ["./tools/docs-mcp.mjs"]
    }
  }
}
```

**依据**：[`SWE-agent/mini-swe-agent`](https://github.com/swe-agent/mini-swe-agent)、[Inspect SWE 参考](https://meridianlabs-ai.github.io/inspect_swe/reference/)、[Qwen Code 更新日志](https://qwenlm.github.io/qwen-code-docs/zh/blog/updates/)与 [`0.26.1` 复盘](https://www.parasmadan.in/blog/qwen-code-0-26-1-managed-agents-mcp)；2026-12-12 对 §5.1 `run_minimal_bash_loop` 在临时 Git 仓完成 `2/10 → 10/10` 实测（修复 Windows `/bin/bash`、多代码块/CRLF、超时、新文件漏捕与独立门禁，详见[极简 Shell 循环实测](../research/2026-12-12-minimal-bash-loop-trial.md)）；**边界**：仅验本地桩模型与单进程工作树，线上多轮 LLM 与容器隔离未验证。核实 2026-12-12。

## 6. `Roo Code v3.54.0` 归档下架后的安全清退与迁移指南

**⛔ 这是一条安全合规红线，而非普通偏好选型：`RooCodeInc/Roo-Code` 已于 2026-05-15 发布末版 `v3.54.0` 后正式归档（GitHub `archived: true`）并从 VS Code Marketplace 与 Open VSX 下架。** 此前通过市场安装的约 **200 万份存量副本**不会自动卸载——它们每一份都是**握有开发者工作区完整文件读写与 Shell 命令执行权限、却永远不再接收任何 CVE 或提示注入修复补丁的高危驻留扩展**，且第三方镜像站已出现来源不明的同名重打包风险。

### 三步安全清退与平滑接替操作手册

1. **全团队终端盘点与策略封禁**：在所有开发机与远程开发容器执行扩展排查与卸载，并在企业 VS Code `extensions.allowed` 策略中拉黑 `RooVeterinaryInc.roo-cline`：

```bash
# 盘点是否仍残留停更的 Roo Code 扩展，命中即卸载
if code --list-extensions | grep -qi '^RooVeterinaryInc\.roo-cline$'; then
  code --uninstall-extension RooVeterinaryInc.roo-cline
fi
```

2. **按存量资产选择三条官方／社区接替路线**：

| 你的迁移优先级 | 接替目标（2026-12 稳定版） | 配置兼容度与必须知晓的代价 |
|---|---|---|
| **零成本保留重度定制的 `.roomodes` 与 `.roo/` 目录** | **Zoo Code `v3.98.3`**（Roo 官方 README 指引的社区继任分支） | 原生直读 `.roomodes` 与 `.roo/` 规则并支持导入 Roo 导出的设置 JSON；需自行持续跟踪该社区分支的维护活跃度 |
| **回归最大活跃上游生态，兼顾 CLI 与 TypeScript SDK** | **Cline `v4.1.28`**（Roo 最初 Fork 的上游母项目，Apache-2.0） | 社区基数最大、发版密集；不读取 `.roomodes`（需迁为 `.clinerules`／`AGENTS.md`），且其 JetBrains 插件闭源、CLI 默认自动批准需单锁 |
| **用一份配置文件横跨 VS Code + JetBrains + 终端 CLI** | **Kilo Code `v7.8.40`**（MIT，Anaconda 旗下） | 单份 `kilo.jsonc` 跨三端同步且直连 Ollama／LM Studio／vLLM；不导入 Roo 自定义 modes，且关闭 VS Code 遥测不会联动关闭其 JetBrains 插件或 CLI 遥测 |

3. **遥测收口与双轮改稿验收**：上述三款替代品**默认均开启遥测**——在 VS Code `settings.json` 中设 `"telemetry.telemetryLevel": "off"` 可统一静默三款 VS Code 扩展，但若同时安装了对应 CLI 或 Kilo JetBrains 插件，必须在各自配置文件中单独关闭遥测，随后用同一真实需求跑完“初改 + 二改 + 门禁全绿”方可视为迁移收口。

<a id="共同注意事项"></a>
<a id="来源"></a>

**依据**：[`RooCodeInc/Roo-Code` 归档状态核查](https://github.com/RooCodeInc/Roo-Code)、[Roo Code 停更后三路接替深度对比（2026-11-30）](https://particula.tech/blog/roo-code-vs-cline-vs-kilo-code)、[Systima Token 开销实测边界](https://systima.ai/blog/claude-code-vs-opencode-token-overhead)（2026-07 历史版本快照，不直接外推 V2 成本）、[HN 本地模型日常编码长帖](https://news.ycombinator.com/item?id=48542100)及 [09 §3 评估方法](../09-review-and-quality.md#3-给自己的-ai-配置做评估)；全页复核 **2026-12-08**。
