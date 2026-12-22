# CI/CD 无头编码 Agent（GitHub Actions）安全边界与共享计费风险核查

**结论先行**：2026 年下半年，无头编码 Agent 已从实验工具进入主力 CI 流水线（GitHub Octoverse 2026 报告截至 2026-09 已有 **40%+ 的 PR 由 Agent 起草**，较 2026-03 的 17% 翻倍以上）。但当「读取不可信文本（Issue / PR 描述 / 代码注释）」「调用工具执行动作」「持有 CI 凭证」三要素在同一作业交汇时，**靠更聪明的 Prompt 防护无效，唯一有效的防线是把爆炸半径锁进权限、触发器、锁文件、沙箱与预算门禁里**。同时，随着 2026-11 起 GitHub 将云端 Agent 沙箱纳入与 Actions 共享的 Flexible Compute Entitlement 计费池，缺乏超时与步数上限的失控 Agent 会直接挤占正常 CI 构建额度。

---

## 1. 一手来源核查摘要

| 来源 | 日期 | 核心实证与平台变化 | 适用边界 / 局限 |
|---|---|---|---|
| [Safeguard Security Team — *How to secure coding agents that run in CI*](https://safeguard.sh/resources/blog/secure-coding-agents-in-ci) | 2026-10-18 | 拆解 CI 编码 Agent 威胁模型（OWASP LLM01 间接提示注入 × LLM06:2025 过度代理 × 凭证）；给出 5 层工程防线：触发器鉴权（拒 `pull_request_target` 检出不可信 PR、拒 bot）、默认只读 `GITHUB_TOKEN` + 短寿命 OIDC + 严禁向 Agent 暴露部署密钥、临时 runner（避免非临时自托管 runner 持久化失陷）、细粒度工具白名单 + `timeout-minutes` / `max-turns` / 并发锁、禁止 Agent 自合并 + 出网监控（援引 2025-03 `tj-actions` 供应链事件）。 | 安全架构指南与行业实践综合，非定量基准测试。 |
| [Marcel Lupo — *GitHub Universe 2026: What DevOps Engineers Need to Know*](https://dev.to/pwd9000/github-universe-2026-what-devops-engineers-need-to-know-1ap9) | 2026-10-30 | 梳理 2026-10-28..29 GitHub Universe 2026 发布：① Octoverse 2026：Actions 达 **1.24 亿作业/天**（~1,440/秒，同比 >3×），**>40% PR 由 Agent 起草**；② **GitHub Agentic Workflows GA**：用 5 层硬隔离（完整性过滤 → 默认只读 `permissions` → **Agent Workflow Firewall** + Cloud Hypervisor micro-VM → **Safe Outputs** 代写 → 独立威胁检测作业）替代 Prompt 防御，配套 `gh aw forecast` 预估信用点；③ **Actions Workflow Lockfiles GA**（`gh actions-lock` 生成 `.github/workflows/actions.lock` 锁定传递依赖，但官方明确仅防意外变更、不保证代码本身安全）；④ **Flexible Actions Compute Entitlement GA**：2026-11 起 Copilot 云端沙箱与标准/大规格 Actions runner **共用同一美元配额池**；⑤ Shared Copilot Automations 与 `Copilot approvals`（默认关闭，高风险路径仍须人工审批）。 | 社区 DevOps 工程师对 GitHub Universe 2026 发布的整理；文中 Accenture “11,000/天 → <1,000 生产错误”属客户自述，非独立评测。 |

---

## 2. 关键风险机制与工程对照

### 2.1 触发器提权与不可信元数据注入
- **`pull_request_target` + 检出 PR 代码**：该事件在基础仓库上下文运行，持有基础仓库 secrets 与潜在写权限；一旦配合 `actions/checkout` 显式检出 `github.event.pull_request.head.sha` / `head.ref` 并执行脚本或启动 Agent，外部 fork 贡献者即可在审批前读取 secrets 或篡改仓库。
- **表达式直接拼入 `run:` 或 Prompt**：`${{ github.event.issue.title }}`、`${{ github.event.issue.body }}`、`${{ github.event.pull_request.body }}`、`${{ github.event.comment.body }}` 等攻击者可控字段若直接展开进 shell `run:` 或 Agent `prompt`，会同时制造命令注入与间接提示注入。标准工程缓解是**先经 step `env:` 传值，再在脚本中以双引号变量引用**，并由独立权限边界限制工具副作用。

### 2.2 权限过宽、Action 未锁 SHA 与部署密钥混用
- **默认只读原则**：工作流顶层应显式声明 `permissions: { contents: read }`（或 `read-all`），仅在确有需要的单一作业下按需授予最小写权限（如 `pull-requests: write` 仅用于评论）；禁止顶层 `write-all` 或在未隔离的 Agent 作业中授予 `contents: write` / `packages: write` / `id-token: write`。
- **供应链固定**：第三方 Action 须固定到 **40 位完整 commit SHA**（或配合 `gh actions-lock` 生成 `actions.lock`），禁止 `@v1` / `@main` 等可变 tag/分支引用。
- **凭据分仓**：Agent 作业只应接触完成该任务必需的模型 API Key 与最小范围 `GITHUB_TOKEN`；生产云密钥（`AWS_SECRET_ACCESS_KEY`、`GCP_SA_KEY`、`KUBECONFIG`）、发布令牌（`NPM_TOKEN`、`PYPI_TOKEN`）和部署 SSH 私钥必须留在人工审批后的独立部署作业中。

### 2.3 共享计费池下的失控循环与预算挤占
- **2026-11 共享额度变化**：GitHub 将标准 Actions runner、大规格 runner 与 Copilot 云端沙箱合并到统一的 Flexible Actions Compute Entitlement 美元池中。这意味着**无上限的重试循环、未设 `timeout-minutes` 或 `max-turns` 的无头 Agent 会话，会与主干 CI/CD 构建直接争夺同一份月度配额**。
- **自动化循环风险**：在共享自动化或 PR 评论触发器中允许 bot/Copilot 互相触发，容易引发级联循环。必须同时设置：① 作业级 `timeout-minutes`（建议编码 Agent 作业 `<= 60` 分钟）；② 步骤级步数/预算硬上限（`--max-turns` / `max_turns` / `--max-budget-usd`）；③ `concurrency` 并发取消与按日/周/月预算告警。

---

## 3. 离线静态门禁落地与复验

仓库在 [`experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py`](../../experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py) 提供零第三方依赖（纯 Python 3 标准库）的离线静态门禁，面向 `.github/workflows/*.yml` 执行 6 类硬阻断检查：

1. `CI_PRT_UNTRUSTED_CHECKOUT`：拦截 `pull_request_target` 搭配不可信 PR head 检出；
2. `CI_EXCESSIVE_PERMISSIONS`：拦截 `write-all`、Agent 作业上的高危写权限（`contents: write` / `packages: write` / `id-token: write` 等）及完全缺失显式只读 `permissions` 声明；
3. `CI_UNPINNED_ACTION`：拦截未使用 40 位十六进制 commit SHA 的远程 Action 引用；
4. `CI_MISSING_TIMEOUT_OR_BUDGET_CAP`：拦截编码 Agent 作业缺失 `timeout-minutes`（或超过 60 分钟）以及 Agent 步骤缺失步数/预算上限（`max_turns` / `--max-turns` / `--max-budget-usd` 等）；
5. `CI_UNTRUSTED_METADATA_INJECTION`：拦截 `${{ github.event.issue/pull_request/comment.* }}` 直接拼入 `run:` 脚本或 Agent `prompt`/`args`（同时放行经 `env:` 隔离再以环境变量引用的合规写法）；
6. `CI_DEPLOY_SECRET_EXPOSED_TO_AGENT`：拦截向 Agent 作业/步骤暴露云端部署或包发布密钥（同时放行 LLM API Key 与独立非 Agent 部署作业）。

复验命令（12 项确定性正反/边界自测，输出写入 `experiments/ci-agent-workflow-gate/results.json`）：

```bash
python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --selftest --json-out experiments/ci-agent-workflow-gate/results.json
python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --scan .github/workflows
```

---

## 4. 明确未验证项（Unverified Scope）

以下能力受离线纯本地环境限制，本轮核查**显式标记为「未验证」**，在真实团队生产落地前须于受控测试仓库在线复核：

- **GitHub Agentic Workflows 云端防火墙与 Safe Outputs 在线实测（未验证）**：本轮仅核对 2026-10-30 公开文档与架构说明，未在 GitHub 托管环境实测 Agent Workflow Firewall（Cloud Hypervisor micro-VM 隔离）、Safe Outputs 代写链路与威胁检测作业的真实误报/漏报率。
- **`gh aw forecast` 与 2026-11 共享计费池实际账单扣费行为（未验证）**：未在真实组织计费账户中压测 Copilot 云端沙箱与 Actions runner 争抢配额时的限流/超额告警延迟。
- **静态解析边界**：离线门禁基于缩进解析 `.github/workflows/*.yml`，不展开复用工作流（reusable workflow）或复合 Action 内部隐藏的 shell 脚本；仍需配合 GitHub 组织级策略（`Require lockfile`、分支保护与 runner 出网监控）形成纵深防御。

**依据**：[Safeguard.sh（2026-10-18）](https://safeguard.sh/resources/blog/secure-coding-agents-in-ci)、[GitHub Universe 2026 DevOps 汇总（2026-10-30）](https://dev.to/pwd9000/github-universe-2026-what-devops-engineers-need-to-know-1ap9) 及本地离线自测脚本 [`check_ci_agent_workflow.py`](../../experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py)；核实 2026-12-12。
