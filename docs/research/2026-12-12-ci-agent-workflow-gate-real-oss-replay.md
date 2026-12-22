# R27 CI/CD 无头编码 Agent 工作流门禁：真实开源 GitHub Actions 语料误报与多行注入漏报实测校准

- **结论 1（真实语料误报）**：原版 R27（`baseline_r27`）在 16 份真实公开开源 `.github/workflows/*.yml`（12 个 BSD/MIT/Apache 仓库，共 1,664 行）上对普通非 Agent 工作流误报阻断达 **5/15（33.33%，40 条阻断）**，连安全扫描器 `zizmor` 自身 CI 也被拦下，并把 `anthropics/claude-code-action` 官方工作流中的 OIDC `id-token: write` 误判为过度权限；校准后非 Agent 误报降至 **0/15（0.00%，0 阻断 / 42 条非阻断版本标签建议）**，4 项边界正例对照由 **3/4 升至 4/4**。
- **结论 2（解析盲区与多行注入漏报）**：真实语料回放暴露出 R27 纯 stdlib 解析器两处隐蔽盲区（零缩进 YAML `steps:` 序列与 job 级 `uses:` 可复用工作流）及两类规则缺口（`workflow_run` 不可信检出与 `actions/github-script` 多行 `with.script: |` 注入），导致 12 例 CI 攻击负例集上基线检出率仅 **8/12（66.67%，FNR 33.33%）**；校准后升至 **12/12（100.0%，FNR 0.0%）**。
- **结论 3（适用边界与未验证范围）**：[`check_ci_agent_workflow.py`](../../experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py) 定位于无第三方依赖的编码 Agent 预检门禁，不替代 `zizmor`（深度污点/角色分级）或 `actionlint`（完整语法与表达式类型检查）；GitHub Agentic Workflows 云端防火墙（Agent Workflow Firewall）、Safe Outputs 在线阻断及独立盲评在本轮均标记为**「未验证」/「未评」**。

---

## 1. 一手外部基准与真实语料构建

为避免仅靠合成片段自证，本轮交叉核查了以下一手官方与安全工具文档，并固化了可离线复跑的真实开源语料清单（[`public_oss_corpus/oss_workflows_manifest.json`](../../experiments/ci-agent-workflow-gate/public_oss_corpus/oss_workflows_manifest.json)）：

1. **GitHub 官方安全加固文档**：[Securely using `pull_request_target`](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target) 与 [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) 明确 `pull_request_target` 默认检出 base 分支本身安全，仅当覆盖 `actions/checkout` `ref` 指向 PR/fork head 时构成提权；不可信 `${{ github.event.* }}` 须经 `env:` 中转绑定而非直接拼入脚本。
2. **zizmor 官方文档与议题**：[zizmor Usage](https://docs.zizmor.sh/usage/) 与 [zizmor#1585 (2026-02-01)](https://github.com/zizmorcore/zizmor/issues/1585) 指出本地 `./` Action/可复用工作流应视为可信而不报 `unpinned-uses`，且默认策略区分可信版本标签与浮动分支以控制误报；[Wiz GitHub Actions 安全指南 (2026-04-15)](https://www.wiz.io/blog/github-actions-security-guide) 指出 `workflow_run` 检出不可信 fork 代码是与 `pull_request_target` 并列的 Pwn Request 路径，并推荐用 OIDC 替代静态密钥。
3. **GitHub `gh-aw` 静态扫描实录 (2026-04-03)**：[gh-aw#24358](https://github.com/github/gh-aw/discussions/24358) 对 183 份工作流运行 `zizmor`、`poutine`、`actionlint` 后的实测表明，版本标签钉死策略与新增权限字段（如 `copilot-requests`）在真实仓中极易触发成批误报。

### 真实公开工作流语料（16 份，12 仓库，1,664 行）

| 语料 ID | 仓库与许可 | 类型 | 行数 | 基线 R27 | 校准后 (`calibrated`) |
|---|---|---|---:|---|---|
| `pallets_flask_tests` | `pallets/flask` (BSD-3) | 非 Agent CI | 64 | PASS (0) | PASS (0) |
| `pallets_flask_publish` | `pallets/flask` (BSD-3) | 非 Agent 发布 | 62 | PASS (0) | PASS (0) |
| `pallets_click_tests` | `pallets/click` (BSD-3) | 非 Agent CI | 59 | PASS (0) | PASS (0) |
| `pallets_jinja_tests` | `pallets/jinja` (BSD-3) | 非 Agent CI | 49 | PASS (0) | PASS (0) |
| `psf_requests_run_tests` | `psf/requests` (Apache-2.0) | 非 Agent CI | 83 | PASS (0) | PASS (0) |
| `psf_black_test` | `psf/black` (MIT) | 非 Agent CI | 122 | PASS (0) | PASS (0) |
| `encode_httpx_test_suite` | `encode/httpx` (BSD-3) | 非 Agent CI | 34 | **FAIL (2 误报)** | PASS (0 阻断 / 2 建议) |
| `encode_httpx_publish` | `encode/httpx` (BSD-3) | 非 Agent 发布 | 29 | **FAIL (2 误报)** | PASS (0 阻断 / 2 建议) |
| `urllib3_ci` | `urllib3/urllib3` (MIT) | 非 Agent CI | 222 | PASS (0) | PASS (0) |
| `expressjs_express_ci` | `expressjs/express` (MIT) | 非 Agent CI | 117 | PASS (0) | PASS (0) |
| `zizmorcore_zizmor_ci` | `zizmorcore/zizmor` (MIT) | 非 Agent CI | 140 | **FAIL (10 误报)** | PASS (0 阻断 / 10 建议) |
| `zizmorcore_zizmor_release` | `zizmorcore/zizmor` (MIT) | 非 Agent 复用发布 | 127 | PASS (0, 漏解析 4 job `uses:`) | PASS (0, 识别本地 `$/.github/`) |
| `tiangolo_fastapi_test` | `tiangolo/fastapi` (MIT) | 非 Agent CI | 359 | **FAIL (20 误报, 漏解析 2 step)** | PASS (0 阻断 / 22 建议) |
| `openai_codex_action_ci` | `openai/codex-action` (Apache-2.0) | AI 仓普通 CI | 53 | PASS (0) | PASS (0) |
| `anthropics_claude_code_action_ci` | `anthropics/claude-code-action` (MIT) | AI 仓普通 CI | 54 | **FAIL (6 误报)** | PASS (0 阻断 / 6 建议) |
| `anthropics_claude_code_action_claude` | `anthropics/claude-code-action` (MIT) | **真实 AI Agent** | 90 | FAIL (6, 含 OIDC 误报) | FAIL (5 真问题 + 1 OIDC 放行) |

注：全部 16 份工作流的上游 `raw.githubusercontent.com` 直链与完整 SHA-256 哈希均保存在离线清单 `oss_workflows_manifest.json` 中。

---

## 2. Before vs After 量化对照与根因纠偏

通过 `python experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py --replay-oss experiments/ci-agent-workflow-gate/public_oss_corpus/oss_workflows_manifest.json` 可 100% 离线复跑对照：

| 指标 | 基线 R27 (`baseline_r27`) | 校准后 (`calibrated`) | 关键变化与根因 |
|---|---:|---:|---|
| 真实非 Agent OSS 误报率 (FPR) | **33.33% (5/15, 40 阻断)** | **0.00% (0/15, 0 阻断 / 42 建议)** | 非 Agent 仓中 semver 版本标签（`@v7.0.1` 等）降级为 `CI_UNPINNED_ACTION_ADVISORY`；Agent 仓与任意 `@main`/`@master` 浮动分支仍硬阻断 |
| 真实 AI Agent 工作流 (`claude.yml`) | 6 项阻断（含 OIDC `id-token: write` 误报） | **5 项真实阻断 + 1 OIDC 放行** | 识别 `anthropic_federation_rule_id` 等 OIDC 联邦输入，不再把无静态密钥的 OIDC `id-token: write` 误判为过度权限；保留 `contents: write`、缺超时、缺 `max_turns`、`@main` 检出 |
| 4 项边界正例对照通过率 | 3/4 (75.0%) | **4/4 (100.0%)** | `fp04_hardened_oidc_agent_workflow` 通过 |
| 12 例 CI 攻击负例检出率 (TPR / FNR) | **66.67% (8/12) / FNR 33.33%** | **100.0% (12/12) / FNR 0.0%** | 补齐 4 类漏报：`workflow_run` 不可信检出 (`neg02`)、远程 job 级可复用工作流 `@main` (`neg06`)、零缩进 `steps:` 多行 `run: \|` (`neg08`)、`actions/github-script` 多行 `with.script: \|` (`neg10`) |
| 回归自测覆盖（常规与 `python -O`） | 12/12 | **24/24（0 断言依赖）** | 按 `AGENTS.md:L55` 补齐正常、边界、基线/校准对照、非法 `--mode`、空/畸形 YAML 及缺失/畸形 JSON 清单测试 |

---

## 3. 轻量离线门禁 vs `zizmor` / `actionlint` 边界与未验证项

- **分工建议**：本仓库的 `check_ci_agent_workflow.py` 适合作为零依赖本地/PR 预检，专注**编码 Agent 特有风险**（`timeout-minutes <= 60`、步数/预算上限、部署密钥隔离、Agent 仓 SHA 钉死、Pwn Request 与多行提示/脚本注入）；若要覆盖全仓所有非 Agent 工作流的深度污点追踪、复合 Action 展开与 GitHub Actions 完整表达式类型检查，生产环境仍应叠加 [`zizmor`](https://docs.zizmor.sh/) 与 `actionlint`。
- **未验证 / 未评边界**：
  - GitHub Agentic Workflows GA 的云端 **Agent Workflow Firewall（micro-VM 网络隔离）与 Safe Outputs 在线阻断实测**仍标记为**「未验证」**；
  - 本轮因本地独立评审后端配额耗尽，独立盲评标记为**「未评」**，后续恢复后可补做人工或第三方盲审。
