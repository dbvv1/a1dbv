# GitHub Actions 编码 Agent 工作流离线安全与预算门禁

零第三方依赖（纯 Python 3 标准库）的静态门禁脚本，用于在合入或启用 CI/CD 无头编码 Agent 工作流（`.github/workflows/*.yml`）前拦截提权、提示注入、供应链漂移与共享计费池失控风险。

对应核查记录：[`docs/research/2026-12-12-ci-cd-coding-agent-security-and-budget-audit.md`](../../docs/research/2026-12-12-ci-cd-coding-agent-security-and-budget-audit.md) 与真实开源语料实测校准记录 [`docs/research/2026-12-12-ci-agent-workflow-gate-real-oss-replay.md`](../../docs/research/2026-12-12-ci-agent-workflow-gate-real-oss-replay.md)。

## 拦截规则（6 项硬阻断，校准版 `calibrated`）

| 规则 ID | 拦截场景 | 合规替代做法 |
|---|---|---|
| `CI_PRT_UNTRUSTED_CHECKOUT` | `pull_request_target` 或 `workflow_run` 搭配 `actions/checkout` 检出不可信 PR/fork head（`head.sha` / `head.ref` / `workflow_run.head_sha` / `pull_request.number`） | 改用 `pull_request`，或将构建/测试拆至无 secrets 的低权限作业 |
| `CI_EXCESSIVE_PERMISSIONS` | `permissions: write-all`、Agent 作业授予 `contents: write` / `packages: write` / 无 OIDC 联邦依据的 `id-token: write` 等高危写权限，或 Agent 工作流完全缺失显式 `permissions` | 顶层显式声明 `permissions: { contents: read }`，仅按需授予单作业最小评论权限；使用 OIDC 联邦输入替代静态密钥时放行 `id-token: write` |
| `CI_UNPINNED_ACTION` | Agent 工作流中任意远程 Action/可复用工作流未锁定 40 位 SHA，或普通非 Agent 工作流使用 `@main`/`@master` 等浮动分支（本地 `./` 与 `$/.github/` 放行；非 Agent 工作流的版本标签降级为 `CI_UNPINNED_ACTION_ADVISORY` 非阻断建议） | Agent 工作流全部锁定 40 位 commit SHA，全仓加固叠加 `zizmor` 与 `gh actions-lock` |
| `CI_MISSING_TIMEOUT_OR_BUDGET_CAP` | 编码 Agent 作业缺失 `timeout-minutes`（或 >60 分钟），或 Agent 步骤缺失步数/预算上限（`max_turns` / `--max-turns` / `--max-budget-usd`） | 显式设置 `timeout-minutes <= 60` 与步骤级 `max_turns` / 预算封顶，防挤占 2026-11 共享计费池 |
| `CI_UNTRUSTED_METADATA_INJECTION` | `${{ github.event.issue/pull_request/comment.* }}` 或 `${{ github.head_ref }}` 直接拼入单行/多行 `run: \|`、`actions/github-script` `with.script: \|` 或 Agent `with.prompt` / `claude_args`（含零缩进 `steps:` 序列） | 先通过 step `env:` 绑定环境变量，再在脚本中以双引号引用 |
| `CI_DEPLOY_SECRET_EXPOSED_TO_AGENT` | 向编码 Agent 作业/步骤暴露 `AWS_SECRET_ACCESS_KEY`、`KUBECONFIG`、`NPM_TOKEN`、`PROD_*` 等部署/发布密钥 | 将部署凭证隔离到人工审批后的独立非 Agent 作业 |

## 真实开源语料实测（16 份 `.github/workflows/*.yml` + 12 例攻击负例）

- **真实非 Agent OSS 误报率 (FPR)**：`baseline_r27` **33.33% (5/15, 40 阻断)** → `calibrated` **0.00% (0/15, 0 阻断 / 42 非阻断建议)**；
- **4 项边界正例对照**：`baseline_r27` **3/4** → `calibrated` **4/4**；
- **12 例 CI 攻击负例检出率 (TPR / FNR)**：`baseline_r27` **66.67% (8/12) / FNR 33.33%** → `calibrated` **100.0% (12/12) / FNR 0.0%**。

## 运行命令

```bash
# 运行 24 项确定性正反/边界/故障输入自测（常规与 python -O 均可无 assert 运行）
python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --selftest --json-out experiments/ci-agent-workflow-gate/results.json

# 离线复跑 16 份真实 OSS 工作流 + 4 边界正例 + 12 攻击负例 Before/After 对照
python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --replay-oss experiments/ci-agent-workflow-gate/public_oss_corpus/oss_workflows_manifest.json --json-out experiments/ci-agent-workflow-gate/oss_replay_results.json

# 扫描真实仓库的 GitHub Actions 工作流目录或单个文件（可选 --mode baseline_r27 对照）
python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --scan .github/workflows
```

退出码约定：`0` = 通过，`1` = 检出阻断违规或自测失败，`2` = CLI 参数缺失、路径不存在或清单 JSON 畸形。

## 局限与未验证范围

- 仅做工作流 YAML 静态结构审计，不展开外部 reusable workflow 或复合 Action 内部脚本；全仓级深度静态分析请叠加 `zizmor` 与 `actionlint`；
- **GitHub Agentic Workflows 云端防火墙（Agent Workflow Firewall）与 Safe Outputs 在线阻断实测**标记为「未验证」，本轮独立盲评标记为「未评」，生产启用前须在受控测试仓库在线复核。
