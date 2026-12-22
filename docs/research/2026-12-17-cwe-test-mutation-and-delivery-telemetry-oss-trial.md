# Diff 级 CWE 安全门禁、测试坏味与变异门禁及 Git 交付遥测跨三仓八模块实测（2026-12-17）

**结论（3 行速览）**：在三座真实开源仓库（`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51`）的隔离工作树上，把 Diff 级 CWE 安全门禁、测试坏味与 AST 变异门禁、Git 交付遥测分析器与 5 套零改动下游验收工具串联做同题前后重放，端到端断言由 **`5/32`（主干 `3/24`、第二独立复用 `2/8`）提升至 `32/32`**。
**核心修复**：封堵了 UTF-8 BOM Python 文件因 `ast.parse` 语法错误被静默吞掉直接放行 `CWE-78`/`CWE-89` 的漏检漏洞，消除位置参数 `yaml.load(stream, SafeLoader)`、常量 `compile()`、`vendor/*.min.js` 与媒体去重 MD5、JS 静态反引号代码片段、类内辅助方法断言委托、浅克隆快照提交及名为 `Claude`/`Devin` 的人类贡献者误报，并补齐 PR 增量 `audit-diff`、实文件 `mutate-files`、Node `node:test` 坏味审计与 `--rev-range` / `--require-clean` 交付遥测入口。
**证据边界**：以下结果区分**他仓隔离工作树实做**（3 座外部开源仓）与**本仓样板自测**（三套门禁 `python -B` / `python -B -O --selftest` 共 `83/83` 通过）；**他仓采用 = 0**；跨函数/跨文件污点追踪、商业 SAST/CI 全量变异耗时、组织级因果归因与独立盲评当前均为**未验证 / 未评**。

## 1. 测试对象与跨八模块真实读者链路

开发者按 `09 · 评审与质量`、`10 · 安全` 与 `18 · 团队推广` 在提交与合并前核验 AI 生成改动时，需依次执行「隔离工作树切片单测 → Diff 新增行 CWE 漏洞拦截 → PR 增量测试坏味与核心模块变异检验 → 工作树回执对账 → 分支交付遥测与范围核验」。本次实测串联 3 个目标门禁与 5 个**零改动**下游模块：

1. **Diff 级 CWE 安全门禁**：[`experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py`](../../experiments/ai-code-cwe-security-gate/check_ai_cwe_diff_gate.py)（对应 [`09-review-and-quality.md`](../09-review-and-quality.md) 与 [`10-security.md`](../10-security.md) §3.9）
2. **AI 测试坏味与 AST 变异门禁**：[`experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py`](../../experiments/ai-test-mutation-and-tautology-gate/check_ai_test_mutation_gate.py)（对应 [`09-review-and-quality.md`](../09-review-and-quality.md) 覆盖率幻觉小节）
3. **只读 Git 交付返工与作者归属遥测**：[`experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py`](../../experiments/ai-delivery-churn-audit/audit_git_delivery_telemetry.py)（对应 [`18-team-adoption.md`](../18-team-adoption.md) §6 与 [`00-state-of-ai-coding.md`](../00-state-of-ai-coding.md) §6）
4. **零改动下游模块（5 套）**：
   - [`07-workflows.md`](../07-workflows.md) 内嵌 `run_isolated_slice.sh`（隔离 `git worktree` 产出 `TreeBoundVerificationReceipt`）
   - [`21-agent-patterns.md`](../21-agent-patterns.md) 内嵌 `validate_receipt.py` 与 `precheck_sliding_replay.py`
   - [`09-review-and-quality.md`](../09-review-and-quality.md) 内嵌 `score_diff_review_risk.py`
   - [`scripts/validate_task.py`](../../scripts/validate_task.py)（`--tree-receipt` 绑定校验）
   - [`scripts/prepare_git_delivery.py`](../../scripts/prepare_git_delivery.py)（`--repo --base --head` 交付范围核对）

| 上游开源仓库 | 固定 Commit | 生态与关键真实特征 | 检验角色 |
|---|---|---|---|
| `bottlepy/bottle` | `4bf4816ab20852a333c72a535b8b8579b4043522` | Python Web 框架：`test_route.py` 含字面量 `eval(compile(...))`、`test_environ.py` 75 项测试含 6 处 `self._test_chunked` 断言委托、浅克隆工作副本 | 主干实测（G1–G3） |
| `Python-Markdown/markdown` | `748c156fb811dea9da50731323959c139931e62a` | Python Markdown 实现：位置参数 `yaml.load(stream, Loader)`（绑定 `CSafeLoader`/`SafeLoader`）、隔离 worktree 切片与纯函数布尔解析契约 | 主干实测（G1–G3） |
| `oil-oil/oil-ui` | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js ESM + Python 多语言仓：`assets/vendor/alpine.min.js`、`curate-media.mjs` 媒体去重 MD5、JS 模板字面量代码片段与 `node:test` + `unittest` 双语言套件 | 主干 + 第二独立全链路复用（G4） |

## 2. 修改前实测暴露的真实漏洞、误报与入口缺口（`before = 5/32`）

在同一外部夹具上先对未修改脚本运行 `--phase before`（耗时 `69.238s`），5 套零改动下游脚本均按契约返回 `0`，27 项失败全部来自三套目标门禁的真实缺陷：

| 门禁模块 | 修改前真实失效（`before`） | 根因定位 | 修复方式（`after`） |
|---|---|---|---|
| `check_ai_cwe_diff_gate.py` | `P01` 带 UTF-8 BOM 的高危 Python 文件与 diff（含 `CWE-78` `shell=True` 与 `CWE-89` SQL 拼接）静默返回 `rc=0` 放行；`P02` 位置参数 `yaml.load(stream, SafeLoader)` 与常量 `compile()` 误报 `HIGH CWE-502`；`P03`/`R01` `vendor/alpine.min.js` 与 `curate-media.mjs` 媒体 MD5 误报；`P04`/`R03` JS 静态反引号字符串误报 `CWE-80`；`P06` 目录 Junction 越界放行；`P07` 缺文件抛 Traceback 或静默返回 `0` | `read_text(encoding="utf-8")` 保留 `\ufeff` 导致 `ast.parse` 抛 `SyntaxError` 被 `except SyntaxError: return []` 静默吞掉；`_kw_has_safe_yaml_loader` 仅查命名关键字未查第 2 位置参数与局部变量绑定；`SECURITY_HASH_CONTEXT_RE` 无词边界把 `signal`/`assign` 误当 `sign`；JS 未中和无 `${` 的纯静态模板字面量 | 统一 `utf-8-sig`/首字符 BOM 剥离（行号零偏移）；识别位置/绑定 `SafeLoader`/`CSafeLoader` 与纯常量 `compile()`；默认跳过 `vendor/` 与 `*.min.js` 并收敛 `\bsign(?:ature\|ing\|ed)?\b`；中和无插值静态反引号模板；补 `SYMLINK_OR_JUNCTION_ESCAPE` 与缺输入 `rc=2` |
| `check_ai_test_mutation_gate.py` | `P09` `bottle/test/test_environ.py` 误报 `6` 条 `NO_ASSERTIONS`；`P10`/`P11` 正文要求 PR Diff 增量坏味与模块变异却缺 `audit-diff` 和 `mutate-files` CLI（`rc=2`）；`P12` 遇 `node:test` `.test.mjs` 抛 Python `SyntaxError`；`P13` UTF-8 BOM 测试文件崩溃且源码残留裸 `assert` | 未索引同类/同文件内含断言的辅助方法（如 `self._test_chunked`）；CLI 仅暴露单文件 Python 静态审计与硬编码合成演示，缺 diff 行作用域与真实文件对 `sys.modules` 隔离变异入口 | 索引同类/同模块含断言辅助函数（空辅助函数仍报 `NO_ASSERTIONS`）；移除裸 `assert` 并支持 `utf-8-sig`；新增 `audit_jsts_test_source`（`node:test`/Vitest/Jest）、`audit-diff`（仅审触碰测试函数，不误伤存量旧烟雾测试）与 `mutate-files --source --test` |
| `audit_git_delivery_telemetry.py` | `P17` 浅克隆仓（`bottle`、`markdown`）误触 `OVERSIZED_CHANGE_CONCENTRATION`（`rc=1`）；`P18`/`P19`/`P22` 缺 `--rev-range BASE..HEAD` 无法与 `prepare_git_delivery.py` 对齐；`P20` 人类开发者 `Claude Paroz` / `Devin Smith` 被误判为 AI/bot（`50%` 触发 `AUTHORSHIP_COLLAPSE_RISK`）；`P21`/`P23` 缺 `--ai-collapse-warn-pct` 与 `--require-clean` | 未识别 `.git/shallow` 嫁接快照边界提交；`BOT_AUTHOR_RE` 用无边界子串 `claude\|devin` 匹配人类姓名；CLI 漏挂 `ai_collapse_warn_pct` 与分支范围/脏工作树前置检查 | 通过 `--is-shallow-repository` 与 `<git-common-dir>/shallow` 自动排除浅克隆基底快照虚增行数；收紧 `BOT_AUTHOR_NAME_RE`/`BOT_AUTHOR_EMAIL_RE` 至显式 bot/机器身份；补齐 `--rev-range`（防 `-` 参数注入）、`--require-clean`（`DIRTY_WORKING_TREE`）与 `--ai-collapse-warn-pct` |

## 3. 修改前后 32 项端到端对照结果（`5/32 -> 32/32`）

| 断言组 | 覆盖场景与正反例对账 | 修改前 (`before`) | 修改后 (`after`) |
|---|---|---:|---:|
| **G1 · Diff 级 CWE 安全门禁（`P01..P08`）** | UTF-8 BOM 高危 Python 文件与 diff 双拦截（`CWE-78`+`CWE-89`）；`bottle` 常量 `compile()` 与位置参数 `SafeLoader` 放行且无 `SafeLoader`/动态 `eval` 阻断；`oil-ui` `vendor/*.min.js` 与媒体去重 MD5 放行且密码 MD5 阻断；JS 静态反引号示例放行且动态 `innerHTML`/`${execSync(...)}` 阻断；`./` 与 `\` 路径两行 SQL 污点解析；目录 Junction 越界阻断；缺文件 `rc=2`；20 文件 + 12 多行语料重放 | `2/8` | **`8/8`** |
| **G2 · 测试坏味、变异门禁与切片链路（`P09..P16`）** | `bottle/test/test_environ.py` 75 项测试 `self._test_chunked` 委托零误报且空辅助函数阻断；`audit-diff` 忽略存量旧烟雾测试并拦截新增空心 AI 测试；`mutate-files` 在真实 `unittest.TestCase` 上拦截空心套件（`BLOCK_COVERAGE_ILLUSION`）并放行行为套件（`>=85%`）；`node:test` `.test.mjs` 审计；UTF-8 BOM 与缺输入 `rc=2`；15 文件重放；`Python-Markdown` `run_isolated_slice.sh` 全链路直通与双反例阻断 | `1/8` | **`8/8`** |
| **G3 · Git 交付遥测与交付对账（`P17..P24`）** | `bottle` 与 `Python-Markdown` 浅克隆基底零误报；`--rev-range BASE..HEAD` 与 `prepare_git_delivery.py` 对齐放行健康双人切片并阻断 14 天快速返工 + 450 行 AI 倾倒分支；`Claude Paroz` / `Devin Smith` 人类作者零误判且 `dependabot[bot]` / `Claude Code` 精准识别；`--ai-collapse-warn-pct` 与坏范围 `rc=2`；关联 `git worktree` 遥测；`--require-clean` 脏工作树拦截；跨门禁互补拦截 | `0/8` | **`8/8`** |
| **G4 · `oil-ui` 第二独立八模块复用（`R01..R08`）** | `oil-ui` 存量 `vendor/`、媒体脚本与 64 项单测双门禁零误报 → `run_isolated_slice.sh` 执行 `node --test` + Python `unittest` 双语言切片 → 聚合 diff 通过 CWE `scan-diff`、测试 `audit-diff` 与 `spring_budget.py` `mutate-files` 且多语言反例三路全拦 → 4 套下游收据/风险/任务工具全绿 → `Claude Maintainer` + `Alex Reviewer` 双提交通过 `--rev-range --require-clean` 与 `prepare_git_delivery.py` 且高返工反例被拦 → 三门禁 `python -B -O --selftest`（`28/28`、`28/28`、`27/27`） | `2/8` | **`8/8`** |
| **合计** | **3 座真实外部开源仓 × 8 个跨章节模块** | **`5/32`** | **`32/32`** |

## 4. 证据分层与未验证边界

- **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 三座外部开源仓库在临时隔离克隆与 `git worktree` 中完成完整 `before/after` 实跑（`5/32 -> 32/32`），未向任何上游仓库提交或推送。
- **本仓样板自测**：`check_ai_cwe_diff_gate.py --selftest`（`28/28`）、`check_ai_test_mutation_gate.py --selftest`（`28/28`）、`audit_git_delivery_telemetry.py --selftest`（`27/27`）在 `python -B` 与 `python -B -O` 双模式下均 `100%` 通过（共 `83/83` × 2 = `166/166`）。
- **他仓采用**：**`0`**（尚无外部开源仓库在生产 CI 中默认启用上述三套参考脚本）。
- **未验证与待人工判断边界**：
  1. `check_ai_cwe_diff_gate.py` 仅覆盖单文件/同函数两行局部变量中转，不做跨函数/跨文件污点分析，生产大仓仍须在 CI 叠加 Semgrep / CodeQL；
  2. `check_ai_test_mutation_gate.py` 迷你 AST 变异引擎面向纯 Python 模块增量校验，不自动剔除等价变异体，也不覆盖 JS/TS 运行时变异（大型项目用 `mutmut` / `Stryker`）；
  3. `audit_git_delivery_telemetry.py` 仅提供只读 Git 历史趋势信号，不证明组织级因果关系、线上 PR 等待耗时或工程师真实代码理解度；本轮独立盲评处于**未评**状态。
