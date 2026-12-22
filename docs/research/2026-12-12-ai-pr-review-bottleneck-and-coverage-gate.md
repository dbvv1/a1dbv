# AI PR 评审瓶颈与漏审防线：2026-12 一手基准核查记录

**3 行结论：**

1. **瓶颈在接收与等待，不在生成速度**：LinearB 2026-11 更新（8.1M+ PR 客户遥测，相关性数据）显示，Agentic AI PR 在 P75 的等待认领时间达到 **17.6 小时**（无辅助 PR 为 **3.4 小时**，**5.3 倍**），30 天合并率仅 **32.7%**（人类 PR **84.4%**），且 PR 体积为无辅助 PR 的 **2.6 倍**；把人类 owner 提前到任务分配阶段、按风险分层评审是比堆评论更直接的减阻手段。
2. **区分独立开源行为基准与厂商自报榜单**：Martian `code-review-benchmark`（MIT 开源、非评审工具厂商）把 50 个 PR / 173 条人工标注的离线集与 200K+ 真实合并 PR 的在线修复率交叉验证；MacroscopeBench（评审厂商自建，12,000+ 真实 bug / 195-commit 子集）可观察同 prompt/harness 下模型召回-精度-成本权衡，但属厂商私有数据集且由 LLM 裁判自动打分，**不能直接外推为跨工具默认胜负**。
3. **本仓落地可重跑门禁脚本**：针对本仓前几轮暴露的「未跟踪测试文件漏入 diff、>32 KiB 静默截断、空洞 LGTM 缺实跑证据与调用方核验」三类痛点，已在 [`experiments/pr-review-coverage-gate/check_pr_review_gate.py`](../../experiments/pr-review-coverage-gate/check_pr_review_gate.py) 落地纯标准库离线对账与回执门禁，12/12 回归自测通过并完成本仓只读实测。

---

## 1. 2026-11/12 一手来源核查总表

| 来源与发布/更新时间 | 立场与方法性质 | 核心一手数据（原文核对） | 方法边界与偏差（不可外推项） |
|---|---|---|---|
| **LinearB** — [The AI Code Review Bottleneck](https://linearb.io/resources/ai-code-review-bottleneck)（2026-11 更新；底层为 *2026 Software Engineering Benchmarks Report*） | 工程度量与 `gitStream` 自动化厂商发布的客户遥测（8.1M+ PR、4,800 团队、163,820 贡献者、42 国），**相关性观察** | Agentic AI PR P75 认领等待 **17.6h** vs 无辅助 **3.4h**（**5.3×**）；AI PR 30 天合并率 **32.7%** vs 人类 **84.4%**；AI 辅助 PR 体积 **2.6×**；归纳三大根因：无明确人类 owner、投向低优积压单、大/复杂 AI PR 引发评审犹豫。引用 Stack Overflow 2025（66% 痛点为「几乎对但仍有错」，45% 调试更耗时）与 Warp 实践（常规单人审、敏感代码 owner + 双审） | 厂商销售度量与自动化路由工具；属客户群体相关性，非随机对照因果实验；「认领后更快」不等于缺陷率更低 |
| **Macroscope** — [MacroscopeBench](https://macroscope.com/blog/macroscopebench)（2026-09-22 发布，2026-12 Fireworks Specialized Intelligence Index 持续采用） | 评审工具厂商自建**私有**基准（12,000+ 真实 bug、1,500+ 公开仓、14 语言；Fireworks 索引子集 195 commits = 144 含 bug + 51 对照） | 盲测单 commit diff，不告知是否有 bug，每模型独立跑 **3 次**取算术均值（单次方差可达数个百分点），单次得分 = 召回与总体精度的调和均值，双工具增强 LLM 裁判（只认客观正确性，风格/文档/优化建议扣为无效）。已公布最高推理档快照（同 prompt/harness）：Claude Opus 5.5 (`max`) 83.9（R 83.8% / P 84.0% / \$11.58 / 10m8s）、GPT-6.2 Astra (`high`) 83.2（R 77.4% / P 90.0% / \$2.17 / 2m58s）、GPT-6.1 Terra (`high`) 82.3（R 75.0% / P 91.2% / \$0.57 / 2m35s） | 厂商自认 5 项局限：(1) 数据集私有且用于日常调优自家产品；(2) 单一固定 prompt/harness 不代表各模型最优 harness；(3) 召回/精度/严重度全由 **LLM 裁判无人工终裁**；(4) 严重度刻意均衡，非真实生产分布；(5) 惩罚非 bug 类改进建议 |
| **Martian** — [withmartian/code-review-benchmark](https://github.com/withmartian/code-review-benchmark)（MIT 开源，2026-02 发布并持续在线更新） | **独立非评审厂商研究团队**；公开 PR、golden 评论、裁判 prompt、去重与评测代码 | **离线集**：50 PR（Sentry/Python、Grafana/Go、Cal.com/TS、Discourse/Ruby、Keycloak/Java）+ **173 条人工标注**（4 级严重度、10 类标签），3 裁判模型（Opus 4.5 / Sonnet 4.5 / GPT-5.2）交叉验证（前 5 工具一致，多数排名变动 ≤2 位），含 `step2_5_dedup_candidates` 防止行内与摘要重复计分。<br>**在线集**：持续采样新鲜已合并 GitHub PR（200K+ PR 规模），以**开发者真实后续修复**作真值（Precision = 触发真实修复的建议占比；Recall = 真实修复中被 bot 命中的占比），公开榜单要求 ≥600–1,000 个公开 PR | 离线集为静态历史 PR，存在模型训练数据泄漏风险；在线集真值是「开发者是否动手改了代码」，能测行为采纳但不能证明未改处无 bug 或改后完全正确 |

---

## 2. 从基准与本仓痛点收敛出的工程规律

1. **「离线高分」不自动等于「团队省时间」**：MacroscopeBench 说明最高推理档可将单次审查耗时拉到 10 分钟、成本差达 20 倍（\$11.58 vs \$0.57），而 LinearB 数据表明现实瓶颈往往是 **PR 过大 + 无人认领**。先把 PR 拆小、绑定人类 owner、用确定性门禁拦截机械项，收益远高于盲目上最贵模型档位。
2. **补齐盲区比多跑一次同配置评审更有效**：本仓前几轮（及 Cursor 本地 Bugbot 实测）反复暴露三类漏审：
   - 只跑 `git diff HEAD` 导致**未跟踪的新增测试/脚本文件完全未进入 diff**；
   - 大工作树 / 大 PR 超过客户端预算（如 `32 KiB`）发生**静默截断**，尾部文件从未被模型看到；
   - 评审输出空洞 `"LGTM"` / `"PASS"`，没有逐文件覆盖清单、没有调用方影响核查、也没有退出码为 0 的实跑命令证据。
3. **以机器可验证的「覆盖 + 证据门禁」守住底线**：在模型评审或人工签收之前，先用确定性脚本对账 `staged + unstaged + untracked` 全量变更、检测 `>32 KiB` 截断并自动输出分片计划、拒绝无实跑命令或漏文件的空洞回执。

---

## 3. 本仓可重跑门禁实验摘要

- 脚本与说明：[`experiments/pr-review-coverage-gate/check_pr_review_gate.py`](../../experiments/pr-review-coverage-gate/check_pr_review_gate.py) 与 [`README.md`](../../experiments/pr-review-coverage-gate/README.md)
- 实测结果文件：[`experiments/pr-review-coverage-gate/results.json`](../../experiments/pr-review-coverage-gate/results.json)
- 覆盖规则：
  1. `UNTRACKED_FILES_OMITTED` / `UNCOVERED_CHANGED_FILES`（HIGH）：强制对账 `git status --porcelain=v1 -z`（或 `BASE...HEAD`）与回执 `reviewed_files` / `explicitly_excluded`；
  2. `TRUNCATION_UNACKNOWLEDGED`（HIGH）：总 diff + 未跟踪正文字节超过阈值（默认 `32,768 B`）时，未声明 `sharded_review: true` 直接阻断，并列出静默截断尾部文件与确定性分片方案；
  3. `HOLLOW_LGTM_NO_EVIDENCE` / `FAILED_VERIFICATION_IGNORED`（HIGH）：通过结论必须附至少一条 `exit_code == 0` 的实跑命令，且不得存在忽略的非零退出码；
  4. `CALLER_IMPACT_UNCHECKED`（MEDIUM）：修改代码文件时必须显式确认调用方影响；
  5. `MISSING_HUMAN_OWNER`（MEDIUM）：Agent 发起或 AI 辅助 PR 必须指定非空 `human_owner`。
- 本仓只读实测：直接运行 `--selftest --audit-repo .`，12/12 正反与缺输入回归用例全部通过，同时实测出本仓当前未提交工作树总评审包显著超过 `32 KiB` 单包阈值，必须分片审查（具体文件数与字节数见 `results.json`）。

---

## 4. 明确标为「未验证」的边界

| 项目 | 当前状态 | 说明 |
|---|---|---|
| 闭源评审 SaaS（Macroscope / Greptile / Bugbot Cloud / CodeRabbit 等）线上真实缺陷拦截率与误报率 | **未验证** | 本轮仅通读公开方法论与遥测报告，未在真实商业仓库接入闭源评审服务做配对 A/B |
| 跨模型等预算（相同 token / 美元上限）在本仓真实 PR 上的评审胜负 | **未验证** | MacroscopeBench 与 Martian 公开数据不等于本仓任务分布；本轮不宣称任何模型或评审产品默认胜出 |
| 团队推行「分配时绑定人类 owner + 分层审批」后 30 天合并率与事故率变化 | **未验证** | 来自 LinearB / Warp / Imprint 公开实践与遥测相关性，需各团队用自身 PR 指标窄试校准 |

**依据**：[LinearB 2026-11 更新](https://linearb.io/resources/ai-code-review-bottleneck)、[MacroscopeBench 方法论](https://macroscope.com/blog/macroscopebench)、[Martian Code Review Bench](https://github.com/withmartian/code-review-benchmark)、[`experiments/pr-review-coverage-gate/results.json`](../../experiments/pr-review-coverage-gate/results.json)；核实 2026-12-12。
