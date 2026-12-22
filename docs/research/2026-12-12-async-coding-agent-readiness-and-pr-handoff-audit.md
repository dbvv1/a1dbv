# 后台异步编码 Agent 仓库就绪度与证据先导 PR 交接核查（2026-11/12）

**结论先行**：2026 年底，后台异步编码 Agent（云端 VM 自动拉代码、跑测试、提 PR）已全面进入主流工程流，GitHub Octoverse 2026 显示截至 2026-09 已有 **>40% 的 PR 由 Agent 起草**，其中 **90%** 在两周内合并。但 Faros AI 覆盖 10,000+ 开发者 / 1,255 个团队的遥测同时揭示了另一面：**高采用率团队的 PR 体积暴涨 +154%、PR 评审耗时上升 +91%**，且与公司级交付效率无显著正相关——**瓶颈已经从“写代码”转移到“评审与验证”**。横向核查 9 款主流后台 Agent 平台后，决定异步 PR 能否干净合入的核心不是换更贵的模型，而是**仓库就绪度（确定性环境快照、短 `AGENTS.md`、隔离凭据与快速非交互测试）**以及**证据先导、控体量、堵死 bot 自批漏洞的 PR 交接门禁**。

---

## 1. 一手来源核查摘要

| 来源 | 日期 | 核心实证与平台现状 | 适用边界 / 局限 |
|---|---|---|---|
| [GitHub Octoverse 2026 官方报告](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/) | 2026-10-28 | 2025-10 至 2026-09 全平台遥测：① 2026-09 **>40% PR 由 Agent 起草**（单月 1.1 亿个，较 2026-03 的 17% 增长约 6 倍）；② **87%** 的 Agent PR 修改多文件（非 Agent PR 为 79%）；③ 两周内合并率由 2 月 83% 升至 9 月 **90%**（对照组约 86%）；④ Copilot cloud agent 同比增 **230%**（远高于 agent chat 的 85%）；⑤ Stacked PRs 预览上线两个月即有 >26.4 万开发者使用，AI 辅助评审同比增 >90%。 | 合并率只衡量“是否合入”，不等于“代码正确或无返工”；可检测 Agent 信号仅为下界。 |
| [Faros AI — *The AI Productivity Paradox Research Report*](https://www.faros.ai/blog/ai-software-engineering)（及 [Nirmata 2026-10](https://nirmata.com/wp-content/uploads/2026/10/ai-roi-for-engineering.pdf) / [IteratorsHQ 2026-12-09](https://www.iteratorshq.com/blog/scaling-engineering-teams/) 复引） | 2025-07 / 2026 复引 | 10,000+ 开发者 / 1,255 团队遥测：高 AI 采用率团队完成任务 +21%、合并 PR +98%，但 **PR 平均体积暴涨 +154%**、**PR 评审耗时增 +91%**、缺陷率升 +9%，且 AI 采用率与公司级交付指标无显著正相关。 | 观察性遥测数据，受团队基线流程与代码库成熟度影响，不可直接当作单一团队的固定倍数预测。 |
| [AgentsCamp — *Best Background & Async Coding Agents in 2026*](https://agentscamp.com/guides/comparisons/best-background-async-coding-agents-2026) | 2026-12-04 | 横向核查 9 款云端异步编码 Agent（Devin、Claude Code in the Cloud、Codex Cloud、Cursor/Grok Build、GitHub Copilot in the cloud、Factory、OpenHands、Amp Orbs，以及已于 2026-11-11 只读、**2026-12-31 彻底关停的 Google Jules**），归结出决定异步 PR 合入率的三项仓库与治理硬指标：确定性环境快照、短 `AGENTS.md`、网络/凭据隔离与防 bot 自批规则。 | 基于各厂商 2026-12 官方文档与定价页的工程核查，**未在真实仓库跑跨平台同题合并率基准**。 |

---

## 2. 9 款后台异步 Agent 的共性工程瓶颈与治理陷阱

1. **仓库就绪度胜过模型 IQ（Repo Readiness > Model IQ）**：
   - **确定性环境快照**：所有活跃平台都转向预构建缓存快照（Devin YAML Blueprints、Claude Code 5 分钟缓存安装脚本、Codex Published Environments、Cursor `.cursor/environment.json` Builds、Copilot `copilot-setup-steps.yml`、Factory Ready Environments、OpenHands `.openhands/setup.sh`、Amp `.agents/setup` + `.agents/resume`）。让 Agent 每次冷启动现摸索依赖安装与数据库初始化，是异步失败的首要根因。
   - **跨工具 `AGENTS.md` 静默截断红线**：所有 9 款工具都读 `AGENTS.md`，但自动注入上限不同——**Devin 在 16 KiB 处截断，Codex 默认在 32 KiB 处截断**。根目录指令必须严控在 **16 KiB 以内**（仅保留构建/测试/lint 命令与核心架构不变量），靠确定性单测、类型检查与 Stop Hook 兜底，而非堆长篇散文。
2. **默认网络姿态与凭据隔离差异巨大**：
   - Claude Code Cloud 与 Codex Cloud 通过出口代理在 VM 外部注入 HTTP Network Secrets，VM 环境变量与磁盘里不存在明文密钥；
   - Cursor (Grok Build) Cloud Agents 默认开启公网出网，须由组织管理员显式锁定域名白名单；Amp Orbs 则把密钥放在容器内 `~/.env`（0600），缺少内置每沙箱域名防火墙；
   - 2026 年底 **出站单向自托管 Worker**（Outbound-only，无需开入站防火墙端口）成为企业标准：Devin Outposts、Cursor Self-Hosted Machines、Amp Self-Hosted Orbs、OpenHands Agent Canvas、GitHub Actions ARC、Claude Code Self-Hosted Environments（2026-12 公测）与 Factory OpenCompute（2026-12 内测）均采用该模式（仅 Codex Cloud 无自托管云 Worker，改用 Tailscale VPN + OIDC）。
3. **Bot 署名导致的“单人自批”漏洞（Bot-Authorship Self-Approval Loophole）**：
   - Factory 文档与 AgentsCamp 明确警示：当异步 Agent 以 GitHub App bot 身份（如 `factory-droid[bot]`）提交 PR 时，GitHub 将 bot 而非发起任务的工程师记为 PR Author。若分支保护只要求 1 个 Approval，**发起任务的工程师可直接自批自己委派生成的变更**。必须启用**双人审批**或独立非发起人审核门禁。
4. **Google Jules 停服提醒**：
   - Google Jules 已于 2026-11-11 进入只读模式，并将于 **2026-12-31 彻底关停**（能力并入 Google Antigravity），不可再作为新工作流选型。

---

## 3. 离线仓库就绪度与证据先导 PR 交接门禁

仓库在 [`experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py) 落地零第三方依赖（纯 Python 3 标准库）双阶段离线门禁：

- **阶段 A · 仓库就绪度体检（`--check-repo <dir>`，4 项规则）**：
  1. `REPO_MISSING_DETERMINISTIC_LOCKFILE`：存在依赖清单但缺失锁文件或确定性环境快照配置；
  2. `REPO_MISSING_NONINTERACTIVE_TEST_ENTRY`：缺失非交互构建/测试入口，或测试脚本含 `--watch` / 交互式提示陷阱；
  3. `REPO_AGENTS_MD_BLOAT`：`AGENTS.md` / `CLAUDE.md` 超过 **16 KiB**（跨 Devin 16 KiB / Codex 32 KiB 安全水位）；
  4. `REPO_CREDENTIAL_EXPOSURE`：仓库内存在含明文密钥的 `.env` 或 `.mcp.json` / `.cursor/environment.json` 硬编码凭据。
- **阶段 B · 证据先导 PR 交接包审计（`--check-handoff <json>`，5 项规则）**：
  1. `HANDOFF_MISSING_PRE_FIX_REPRO`：缺失改前复现命令或改前退出码为 `0`（无法证明问题真实存在）；
  2. `HANDOFF_INVALID_TEST_EVIDENCE`：改后验证缺失命令、退出码非 `0` 或 `tests_run <= 0`（拦截 0 用例假绿）；
  3. `HANDOFF_PR_SIZE_BLOAT`：改动超红线（默认 `>400` 行或 `>15` 文件且未声明 Stacked PR 拆分计划），直接对抗 Faros AI 实测的 +154% PR 膨胀；
  4. `HANDOFF_MISSING_UNTOUCHED_BOUNDARY`：缺失显式非触碰边界声明，或改动越界触及受保护路径；
  5. `HANDOFF_SELF_APPROVAL_OR_BOT_LOOPHOLE`：缺失人类审阅声明、`requester == approver`，或 bot 署名 PR 在 `required_approvals < 2` 下由发起人自批。

复验命令（12 项确定性正反/边界自测，结果写入 `experiments/async-agent-readiness-gate/results.json`）：

```bash
python experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --selftest --json-out experiments/async-agent-readiness-gate/results.json
python experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py --check-repo .
```

---

## 4. 明确未验证项（Unverified Scope）

- **各家云端 VM 在线实跑合并率与冷启动耗时（未验证）**：本轮仅核查 2026-10..12 一手官方文档、平台遥测与横向架构资料，未在 Devin / Claude Code Cloud / Codex Cloud / Cursor / Copilot / Factory / OpenHands / Amp Orbs 真实云端 VM 上执行同题配对实跑，因此**不做跨平台胜负排名**。
- **真实团队长期评审耗时净降幅（未验证）**：离线交接包门禁可确定性拦截体量膨胀、缺证据与 bot 自批，但其对特定团队长期 PR 评审中位耗时的净改善幅度需在真实仓库按周追踪验证。

**依据**：[GitHub Octoverse 2026（2026-10-28）](https://blog.github.com/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/)、[Faros AI 生产力悖论报告](https://www.faros.ai/blog/ai-software-engineering)、[AgentsCamp 后台异步编码 Agent 2026 横向核查（2026-12-04）](https://agentscamp.com/guides/comparisons/best-background-async-coding-agents-2026)及本地离线门禁 [`check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py)；核实 2026-12-12。
