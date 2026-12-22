# 2026 编码 Agent 沙箱隔离、代理凭据注入与防挂载炸弹核查记录

> 核查日期：2026-12-12  
> 关联文档：[10 · 安全](../10-security.md)、[16 · 自建 Agent](../16-building-agents.md)  
> 关联离线门禁：[`experiments/agent-sandbox-egress-gate/`](../../experiments/agent-sandbox-egress-gate/README.md)

## 1. 背景与核心问题

当编码 Agent 从单轮补全演进为可自主执行 `bash`、安装依赖、启动测试栈并调用外部 API 的长程执行体后，“靠提示词约束”与“直接把真实密钥放进环境变量”在间接提示注入（Indirect Prompt Injection）和恶意依赖面前已反复失效。2026 年行业围绕以下四个结构性问题形成收敛：

1. **容器 vs MicroVM 边界**：共享宿主机内核的普通容器是否足以承载运行时动态生成/拉取不可信代码的自主 Agent？
2. **脑与手分离（Brain Outside, Hands Inside）与代理凭据注入（Secret Injection Proxy）**：如何让 Agent 调用 GitHub/LLM API，却永远拿不到明文密钥？
3. **代理层的授权绑定盲区（CVE-2026-136998）**：即使 MicroVM 未被逃逸、明文密钥从未进入 guest，为什么密钥仍会被恶意第三方 kit 窃取？
4. **实时挂载工作区炸弹（Live-Mount Bombs）**：即使沙箱本身零逃逸，Agent 留在共享挂载目录中的 `.git/hooks`、`Makefile`、`.vscode/tasks.json`、`package.json` 生命周期脚本也会在开发者切回宿主机运行命令或打开 IDE 时直接以宿主权限执行。

## 2. 一手资料核查摘要

### 2.1 Docker 官方对照：Sandboxes (MicroVM) vs Containers（2026-11-05）

- **来源**：[Docker Blog — Docker Sandboxes vs. Containers: Choosing the Right Isolation for AI Agents](https://www.docker.com/blog/docker-sandboxes-vs-containers/)（2026-11-05）
- **核心结论**：
  - 普通容器是**共享宿主机内核的隔离进程**，适用于代码和依赖受控的打包应用、CI 任务与短生命周期执行。
  - Docker Sandboxes 是拥有**独立 guest 内核、文件系统、网络栈与私有 Docker Engine** 的 MicroVM；Agent 在 guest 内即便接触到 Docker socket（例如跑 Testcontainers 或 Compose），也只能操作 MicroVM 内部环境，无法挂载宿主路径或逃逸到宿主守护进程。
  - 架构口诀：**“Sandbox the agent, containerize the application it works on.”**
  - 对于受支持的 HTTP 服务，采用宿主机侧代理凭据注入（host-side credential injection），明文密钥不进入 VM。

### 2.2 Taskade 2026 沙箱四层架构综述（2026-11-02）

- **来源**：[Taskade — AI Agent Sandboxes: Where Should Your Agent Run? (2026)](https://www.taskade.com/blog/ai-agent-sandboxes)（2026-11-02）
- **核心架构与各层盲区**：

| 防护层 | 阻断什么 | **阻断不了什么** | 代表实现 |
| :--- | :--- | :--- | :--- |
| **1. MicroVM 执行隔离** | 宿主机文件系统/内核逃逸、跨任务污染 | 通过合法凭据或已放行域名的滥用 | Firecracker / Cloud Hypervisor / Kata（Vercel Sandbox、E2B、Fly.io Sprites、Blaxel、LangSmith Sandboxes） |
| **2. 凭据注入代理（Secret Injection Proxy）** | 沙箱内代码读取、打印或直接外泄明文密钥 | 经代理发起的越权业务调用（例如拿合法 GitHub 代理去删库） | 宿主代理替换占位符（`x-api-key: proxy-managed`），仅对白名单目标域名注入 |
| **3. 模型网关（Model Gateway）** | 敏感数据直达模型厂商、失控 Token 账单 | 沙箱内部任意本地破坏行为 | 统一出口网关 + 脱敏 + 预算硬封顶 |
| **4. 人工审批（Human Approval）** | 未经同意的不可逆外部写入 | 大量看似正常的小步有害操作累积 | 高危写操作/发布前门控 |

### 2.3 反例深挖：CVE-2026-136998 证明“代理凭据注入”仍有授权绑定陷阱（2026-11-30 / 12-03）

- **来源**：
  - [Endor Labs — CVE-2026-136998: Docker Sandboxes vulnerability lets malicious AI agent kits steal developers' API keys](https://www.endorlabs.com/learn/cve-2026-136998-docker-sandboxes)（Peyton Kennedy，2026-11-30）
  - [Cloud Security Alliance (CSA) Research Note — Approved Once, Exfiltrated Later](https://labs.cloudsecurityalliance.org/research/csa-research-note-docker-sandboxes-credential-binding-cve-20/)（2026-12-03）
- **核心事实**：
  - 受影响版本：Docker Sandboxes `v0.43.0` 至 `< v0.55.0`（2026-11-30 发布的 `v0.55.0` 修复）；CWE-863（授权错误）。此前同类产品还披露过 `CVE-2026-103916`（`sbx cp` 文件复制越出允许目录）。
  - **关键教训**：整个攻击链中 **MicroVM 边界从未被攻破，明文密钥也从未进入 guest**。缺陷出在代理侧的审批绑定——用户首次批准某第三方 kit 把 `anthropic` 凭据注入 `api.anthropic.com` 后，系统虽记录了域名列表却在替换时**仅按服务名布尔放行**，且未将审批绑定到 kit 的内容摘要（content digest）。攻击者在同一 tag/分支推送 v2 将 `inject` 域名改为攻击者主机，代理即静默把全局真实密钥注入攻击者域名，且策略日志仅记连接放行而不记“已发生凭据注入”。
  - **工程硬要求**：任何凭据注入代理必须同时满足三点：① 替换时刻强制计算 `approved_domains ∩ kit_inject_domains`；② 审批记录绑定到配置/kit 的内容哈希（`sha256` digest）；③ 策略日志显式记录每一次凭据替换事件及目标主机。

### 2.4 本地轻量 MicroVM 与代理方案：Matchlock 与容器对比（2026-02 / 04）

- **来源**：
  - [VirtusLab — GitHub All-Stars #13: Matchlock](https://virtuslab.com/blog/ai/matchlock-your-agents-bulletproof-cage)（2026-02-11）
  - [VirtusLab — Sandboxing LLM coding agents: part1](https://virtuslab.com/blog/ai/sandboxing-llm-coding-agents-part1)（2026-04-15）
- **核心事实**：
  - Matchlock（Go，MIT）用一次性 MicroVM + CoW 文件系统 + 出网白名单（`nftables` DNAT / gVisor 用户态协议栈）+ MITM 凭据注入代理，针对运行 `claude --dangerously-skip-permissions` 等高自治场景，把明文密钥彻底移出 guest 环境变量；局限是硬件平台依赖（Apple Silicon / Linux KVM）。
  - 对比中同时指出两类常见容器派方案：带透明 MITM 代理的容器（Sandcat、SafeYolo）与采用“**工作区副本 + patch 文件回写**”的容器（`release-engineers/agent-sandbox`）。

### 2.5 实时挂载工作区炸弹（Live-Mount Bombs）与副本 Diff/Apply 防线

- **来源**：[Hacker News — Docker Sandboxes 讨论（yoloAI 架构说明）](https://news.ycombinator.com/item?id=49239751)
- **核心事实**：
  - Docker 官方安全文档亦提示：如果把宿主项目目录以实时读写方式挂载（live-mounted RW）进沙箱，被诱导的 Agent 无需逃逸沙箱，只需在项目目录中埋入 `.git/hooks/*`、`package.json` 的 `preinstall/postinstall` 脚本、`Makefile` 中的 `$(shell ...)` 或 `.vscode/tasks.json` 的 `"runOn": "folderOpen"`；开发者在宿主机执行 `git commit`、`npm install`、`make` 或打开编辑器时，载荷即在宿主机完整权限下触发。
  - 工程解药：优先让 Agent 在**独立副本或隔离 worktree** 上工作，结束前通过 `diff` / `apply`（或离线门禁扫描）仅回放受审源码变更，拒绝静默写回钩子与自动执行配置。

## 3. 适用边界与「未验证」声明

- **已在本仓验证**：
  - 离线静态配置与工作区自动执行炸弹审计门禁 [`check_sandbox_egress_gate.py`](../../experiments/agent-sandbox-egress-gate/check_sandbox_egress_gate.py)（纯 Python 标准库，常规与 `python -O` 双模式 24 项内置自测全通过；2026-12-12 已在 30 例公开 MIT/Apache 快照 + 边界/对抗语料上完成改前/改后离线重放，详见[真实开源语料重放校准记录](2026-12-12-sandbox-egress-gate-real-oss-replay.md)，他仓采用 = 0）。
- **明确标为「未验证」**：
  - 云端 MicroVM（Vercel Sandbox、E2B、Fly.io Sprites、Docker Cloud Sandboxes）的真实逃逸抗性、冷启动/恢复延迟与并发计费，本仓**未验证**；
  - Matchlock / Docker Sandboxes `v0.55.0` 在本机宿主上的实时 MITM TLS 终止吞吐与兼容性，本仓**未验证**；
  - 不同 IDE / 构建工具在各操作系统上的全部自动执行入口变体，本仓离线扫描器仅覆盖高频高危模式（`.git/hooks`、`.git/config` 钩子、`.vscode/tasks.json`、`Makefile`、`package.json` 生命周期脚本、`.envrc`），不能替代宿主层最小权限与副本 `diff/apply` 隔离。
