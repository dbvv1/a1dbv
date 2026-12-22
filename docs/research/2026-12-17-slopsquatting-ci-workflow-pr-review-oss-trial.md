# 供应链依赖幻觉、CI 编码 Agent 工作流与 PR 评审覆盖门禁跨三仓八模块实测（2026-12-17）

**结论（3 行速览）**：在三座真实开源仓库（`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51`）的隔离工作树上，将离线依赖幻觉门禁、CI 编码 Agent 工作流门禁与 PR 评审覆盖门禁串联 5 套零改动下游验收工具做修改前后同题重放，端到端断言由 **`11/32`（主干 `9/24`、第二独立复用 `2/8`）提升至 `32/32`（`38.317s`）**。
**核心修复**：消除零运行时依赖 PEP 621 惰性可选导入、维护者 CI `pip install`、JS 模板字面量代码生成字符串与非 Agent `push` 分支同步工作流的整仓误报（`53 -> 0` 条依赖误报、`1 -> 0` 条工作流误报），同时补齐 `issue_comment` + 自定义 PAT 无限自触发循环、工作流 `--scan-diff`、目录软链/NTFS Junction 越界、`--tree-receipt` 实时工作树绑定、`tests_ran == 0`/含 `skip` 假绿及 bot 充当 `human_owner` 的阻断能力。
**证据边界**：以下数据区分**他仓隔离工作树实做**（3 座外部开源仓）与**本仓样板自测**（三套门禁 `python -B` / `python -B -O --selftest` 共 `80/80` 通过）；**他仓采用 = 0**；在线 PyPI/npm 注册表实时信誉查询、GitHub 云端 Agent Workflow Firewall 在线拦截、闭源 PR 评审 SaaS 线上 ROI 与独立盲评当前均为**未验证 / 未评**。

## 1. 测试对象与跨八模块真实读者链路

真实读者按 `09 · 评审与质量`、`10 · 安全` 与 `18 · 团队推广` 落地 AI PR 合并前准入时，需把「隔离切片执行 → 依赖供应链扫描 → CI 工作流权限与预算审计 → PR 差异覆盖与实跑回执核验 → 交付前范围对账」串成一条无断点流水线。本次实测固定以下 3 个目标门禁与 5 个**零改动**下游消费端：

1. **供应链依赖幻觉门禁**：[`experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py`](../../experiments/slopsquatting-dep-gate/check_slopsquatting_gate.py)（对应 [`09-review-and-quality.md`](../09-review-and-quality.md) 与 [`10-security.md`](../10-security.md)）
2. **CI 无头编码 Agent 工作流门禁**：[`experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py`](../../experiments/ci-agent-workflow-gate/check_ci_agent_workflow.py)（对应 [`10-security.md`](../10-security.md) §3.3 与 [`18-team-adoption.md`](../18-team-adoption.md) §5）
3. **PR 评审覆盖率与回执完备性门禁**：[`experiments/pr-review-coverage-gate/check_pr_review_gate.py`](../../experiments/pr-review-coverage-gate/check_pr_review_gate.py)（对应 [`09-review-and-quality.md`](../09-review-and-quality.md) L0–L3 分层表与 [`18-team-adoption.md`](../18-team-adoption.md) §2）
4. **零改动下游模块（5 套）**：
   - [`07-workflows.md`](../07-workflows.md) 内嵌 `run_isolated_slice.sh`（隔离 `git worktree` 切片执行并产出 `TreeBoundVerificationReceipt`）
   - [`21-agent-patterns.md`](../21-agent-patterns.md) 内嵌 `validate_receipt.py` 与 `precheck_sliding_replay.py`
   - [`09-review-and-quality.md`](../09-review-and-quality.md) 内嵌 `score_diff_review_risk.py`
   - [`scripts/validate_task.py`](../../scripts/validate_task.py)（`--tree-receipt` 绑定校验）
   - [`scripts/prepare_git_delivery.py`](../../scripts/prepare_git_delivery.py)（`--repo --base --head` 交付对账）

| 上游开源仓库 | 固定 Commit | 生态与真实工程特征 | 检验角色 |
|---|---|---|---|
| `bottlepy/bottle` | `4bf4816ab20852a333c72a535b8b8579b4043522` | Python 单文件 Web 框架：PEP 621 零运行时依赖 + `[project.optional-dependencies]`、30 处函数/类内惰性适配器导入、`sys.version_info` Python 2 分支、`sync_branch.yml` | 主干实测（G1–G3） |
| `Python-Markdown/markdown` | `748c156fb811dea9da50731323959c139931e62a` | Python 标准 Markdown 实现：带 `uv.lock`，5 份 `.github/workflows/*.yml` 含维护者 runner `python -m pip install` | 主干实测（G1–G3） |
| `oil-oil/oil-ui` | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js ESM + Python 多语言组件/动效技能仓：`spring.mjs` 含反引号模板字面量 GSAP/Flutter 代码生成字符串 | 主干 + 第二独立全链路复用（G4） |

## 2. 修改前实测暴露的跨模块断点与假绿漏洞（`before = 11/32`）

在同一外部夹具上先对未修改脚本运行 `--phase before`（耗时 `38.846s`），21 项断言失败集中暴露三类真实失效：

| 门禁模块 | 修改前真实失效表现（`before`） | 根因定位 | 修复方式（`after`） |
|---|---|---|---|
| `check_slopsquatting_gate.py` | `P01` `bottle` 整仓误报 `42` 条、`P02` `markdown` 误报 `9` 条、`P03` `oil-ui` 误报 `2` 条；`P06` JS 模板字面量代码片段误报；`P07` NTFS Junction 越界漏放行 | 未识别零运行时依赖 PEP 621 包的函数内惰性可选导入与 `sys.version_info` 旧版守卫；整仓 `--scan-dir` 把既有 CI/文档 `requirements.txt` 当成未锁定新增；JS 词法未区分反引号静态文本与 `${...}` 插值表达式；`os.walk` 未校验软链/Junction 解析目标 | 区分整仓存量维护文件与 `--scan-diff` PR 新增行（PR 仍严拦 `.github/workflows/*.yml` 未固定自动安装及已知幻觉包）；加入 JS 模板字面量状态机（保留 `${require(...)}` 拦截）与 `SYMLINK_OR_JUNCTION_ESCAPE` |
| `check_ci_agent_workflow.py` | `P09` `bottle` `sync_branch.yml` 误报 `rc=1`；`P11` `issue_comment` + PAT 无 bot 过滤静默放行 `rc=0`；`P12` 缺 `--scan-diff`（`rc=2`）；`P13` Junction 越界放行 `rc=0`；`P14` 首行 UTF-8 BOM `\ufeffpermissions:` 误判缺顶层权限 | `calibrated` 模式对非 Agent 的受信任 `push` 分支同步工作流同样按顶层 `contents: write` 报错；缺触发器+自定义 PAT 自触发环路规则；缺统一 diff 工作流重建与 `utf-8-sig`/首行 BOM 剥离 | 非 Agent 且非 `pull_request_target`/`workflow_run` 工作流降级为 `advisory`；新增 `CI_BOT_INFINITE_LOOP_RISK`、`CI_WORKFLOW_SYMLINK_ESCAPE`、`--scan-diff [--repo]` 与首行 BOM 兼容 |
| `check_pr_review_gate.py` | `P17`/`P19`/`P23` 与 `docs/07`+`docs/21` `TreeBoundVerificationReceipt` 断链（不识别 `--tree-receipt`、`checks[].cmd`、BOM 回执，且未忽略 `__pycache__/*.pyc`）；`P18` `tests_ran: 0` 与 `tests_skipped: 3` 均返回 `rc=0` 假绿；`P20` `human_owner: "github-actions[bot]"` 或 `author == human_owner` 返回 `rc=0` 假绿 | 两套回执字段（`command` vs `cmd`）未对齐且缺实时 `tree_sha` 对账；只验 `exit_code == 0` 未验零测试/跳过计数（违反零测试/skip 禁令）；仅验 `human_owner` 非空字符串 | 原生支持 `--tree-receipt`（核 `head_sha`、`tree_sha` 与 `STALE_TREE_RECEIPT`）、兼容 `cmd` 与 `utf-8-sig`、阻断 `ZERO_TESTS_RAN` / `SKIPPED_TESTS_PRESENT` 及 bot/自审 `INVALID_HUMAN_OWNER` |

## 3. 修改前后 32 项端到端对照结果（`11/32 -> 32/32`）

| 断言组 | 覆盖场景与正反例对账 | 修改前 (`before`) | 修改后 (`after`) |
|---|---|---:|---:|
| **G1 · 依赖供应链门禁（`P01..P08`）** | 三座未改上游开源仓整仓 `--scan-dir` 零误报（`42+9+2 -> 0`）；`bottle` 新增未锁定导入/拼写仿冒 `reqeusts`/函数内 `huggingface_cli` 阻断；UTF-8 BOM 工作流注入 `pip install` + `npx -y react-codeshift` 阻断；JS 反引号静态示例放行且 `${require('unused-imports')}` 阻断；NTFS Junction 越界阻断；10 仓 + 12 负例离线清单重放 | `3/8` | **`8/8`** |
| **G2 · CI Agent 工作流门禁（`P09..P16`）** | 三座上游开源仓 `.github/workflows` 全量扫描零误报；编码 Agent 顶层 `contents: write` 阻断；`issue_comment` + 自定义 PAT 无 `!endsWith(github.actor, '[bot]')` 循环阻断且加守卫放行；`--scan-diff` 拦截 PR 新增无超时/元数据直插工作流；工作流目录 Junction 越界阻断；首行 UTF-8 BOM 解析；内置语料重放与非法参数 `rc=2` | `3/8` | **`8/8`** |
| **G3 · PR 评审覆盖与回执链路（`P17..P24`）** | `Python-Markdown` 隔离工作树运行 `run_isolated_slice.sh` 真实单测 → `check_pr_review_gate.py --tree-receipt` 直通；阻断 `tests_ran: 0` 与 `tests_skipped > 0` 假绿；工作树漂移触发 `STALE_TREE_RECEIPT`；阻断 `[bot]` 与作者自填 `human_owner`；`>32 KiB` 分片对账；`validate_receipt.py` + `precheck_sliding_replay.py` + `score_diff_review_risk.py` + `validate_task.py` + `prepare_git_delivery.py` 串联 | `3/8` | **`8/8`** |
| **G4 · `oil-ui` 第二独立八模块复用（`R01..R08`）** | 多语言 ESM + Python 仓合入 SHA 固定且带 bot 守卫的 BOM 工作流与 `node:test` 用例 → `run_isolated_slice.sh` 双语言门禁 → 双门禁 `--scan-diff` 正例放行与反例（`unused-imports` + PAT 循环）双阻断 → `--tree-receipt` 放行与 `copilot-swe-agent[bot]` 阻断 → 5 套下游脚本全绿 → 三门禁 `python -B -O --selftest`（`27/27`、`29/29`、`24/24`） | `2/8` | **`8/8`** |
| **合计** | **3 座真实外部开源仓 × 8 个跨章节模块（耗时 `38.846s` vs `38.317s`）** | **`11/32`** | **`32/32`** |

## 4. 证据分层与未验证边界

- **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 三座外部开源仓库在临时隔离克隆与 `git worktree` 中完成完整 `before/after` 实跑（`11/32 -> 32/32`），未向任何上游仓库发起提交或 PR。
- **本仓样板自测**：`check_slopsquatting_gate.py --selftest`（`27/27`）、`check_ci_agent_workflow.py --selftest`（`29/29`）、`check_pr_review_gate.py --selftest`（`24/24`）在 `python -B` 与 `python -B -O` 双模式下均 `100%` 通过（共 `80/80`），覆盖正常输入、攻击/假绿失败输入与缺失文件/坏参数退出码 `2`。
- **他仓采用**：**`0`**（尚无外部开源项目在生产 CI 中默认接入上述三套实验脚本）。
- **未验证与待人工判断边界**：
  1. 离线依赖门禁不查询在线 PyPI / npm 注册表包龄、下载量或 Sigstore / Provenance 签名，联网注册表实时信誉核验仍为**未验证**；
  2. 离线工作流门禁仅做单文件/统一 diff 静态结构检查，不包含 `zizmor` / `actionlint` 跨工作流图分析，GitHub Agentic Workflows 云端防火墙与 `Safe Outputs` 在线拦截效果仍为**未验证**；
  3. PR 覆盖与回执门禁仅核验 diff 文件覆盖率、回执实跑非零测试与人类责任人字段格式，不替代人类 owner 对业务逻辑与架构语义的审查；本轮改动独立盲评处于**未评**状态。
