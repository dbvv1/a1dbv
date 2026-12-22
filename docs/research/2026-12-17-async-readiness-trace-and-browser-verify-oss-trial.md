# 异步准入交接、OTel 轨迹排障与浏览器测试门禁八模块三仓实测（2026-12-17）

> **结论 1（跨模块失败基线）**：在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与 `oil-oil/oil-ui@6abfc51` 隔离工作树上原样串联异步就绪与交接门禁（`check_async_readiness_and_handoff.py`）、OTel/JSONL 静默失败分析器（`analyze_agent_trace.py`）、浏览器配置与测试假绿门禁（`check_browser_verify_gate.py`）及 5 套下游验收脚本（`docs/07`、`docs/22`、`docs/21`、`docs/09`、`scripts/validate_task.py`），修复前仅 **`5/32`**（主试验 `4/24`、第二独立复用 `1/8`）通过。
> **结论 2（根因收敛与复验）**：统一三类跨模块契约（零运行时依赖 PEP 621 标准库包免锁文件误报、`docs/07` 与 `docs/21` `TreeBoundVerificationReceipt` 的 `cmd`/`tests_ran` 及实时工作树 `tree_sha`/隐蔽越界交叉核验；MCP `filePath`/`items`/`edits` 路径规范化、导出最小夹具自带 Schema/清单独立复现、`--forbid-skipped` 与 `docs/22` `export_arm_jsonl` 直读；Node `node:test` + `node:assert` 断言/重言式/`:only` 聚焦陷阱、跨行 `/* ... */` 注释包裹未改动上下文断言拦截及 `.codex/config.toml` / UTF-8 BOM JSONC 解析）后，同一 32 项断言 **`32/32`** 全通，三脚本自测分别扩至 **`24/24`、`25/25`、`25/25`**（常规与 `python -O` 一致）。
> **结论 3（证据分层与未验证边界）**：本记录严格区分**本仓样板自测**（三脚本共 `74/74`）与**他仓隔离工作树实做**（三座外部仓库 `5/32 → 32/32`，下游 5 套脚本零改动直通）；**他仓采用 = 0**，各云端异步 VM 在线合并率、生产 OTLP 采集开销及云端 LLM 浏览器配对账单仍属**未验证**，独立盲评因本地评审后端配额冷却记为**未评**。

## 1. 读者真实路径与受测八模块链路

1. **异步仓库体检与交接审计**：[`docs/00-state-of-ai-coding.md`](../00-state-of-ai-coding.md) 与 [`docs/18-team-adoption.md`](../18-team-adoption.md) 推荐的 [`experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py`](../../experiments/async-agent-readiness-gate/check_async_readiness_and_handoff.py)。
2. **浏览器 MCP 配置膨胀与 Healer/Node 测试假绿审计**：[`docs/23-browser-verification.md`](../23-browser-verification.md) 推荐的 [`experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py`](../../experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py)。
3. **隔离切片执行与树绑定收据签发（零改动消费者）**：[`docs/07-workflows.md`](../07-workflows.md) §3.2 的 `run_isolated_slice.sh`（真实 Git Bash 执行并发出 `TreeBoundVerificationReceipt`）。
4. **OTel GenAI 追踪与离线 A/B 评估 JSONL 审计**：[`docs/17-troubleshooting.md`](../17-troubleshooting.md) 与 [`docs/22-agent-evaluation.md`](../22-agent-evaluation.md) 推荐的 [`experiments/agent-trace-debugger-gate/analyze_agent_trace.py`](../../experiments/agent-trace-debugger-gate/analyze_agent_trace.py)，对接**零改动** `docs/22` 离线 A/B 评估器（`run_ab_eval.py --export-jsonl-dir`）。
5. **树绑定收据、重放预检与风险分层（3 套零改动消费者）**：[`docs/21-agent-patterns.md`](../21-agent-patterns.md)（`validate_receipt.py` 与 `precheck_sliding_replay.py --receipt`）、[`docs/09-review-and-quality.md`](../09-review-and-quality.md)（`score_diff_review_risk.py --receipt`）与 [`scripts/validate_task.py`](../../scripts/validate_task.py)（`--tree-receipt`）。

## 2. 外部开源仓基线与前后对照结果

- **主试验仓库 A**：[`bottlepy/bottle`](https://github.com/bottlepy/bottle)（固定提交 `4bf4816ab20852a333c72a535b8b8579b4043522`，零运行时依赖 PEP 621 标准库 Web 框架，`test.test_stpl` `48` 项单测）。
- **主试验仓库 B**：[`Python-Markdown/markdown`](https://github.com/Python-Markdown/markdown)（固定提交 `748c156fb811dea9da50731323959c139931e62a`，`183` 项标准库单测与离线 Known-Bad A/B 评估）。
- **第二独立复用仓库 C**：[`oil-oil/oil-ui`](https://github.com/oil-oil/oil-ui)（固定提交 `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec`，Node.js `v22.23.2` `node:test` ESM `spring.mjs` 物理曲线测试 + Python `unittest` 双语言工作区）。

| 分组 | 断言范围 | 修复前 | 修复后 | 暴露并收敛的真实断层 |
|---|---|---:|---:|---|
| **G1 异步准入与收据交接** | `P01`–`P08`（`Bottle`） | `3/8` | **`8/8`** | `Bottle` 上游 PEP 621 `[project]` 无第三方运行时依赖却被误报缺锁文件；漏检 `.codex/config.toml`、UTF-8 BOM `.claude/settings.local.json`、JSONC `.vscode/mcp.json` 中的 `glpat-`/`npm_`/`pypi-` 凭据及目录 Junction 越界；交接审计原先拒绝 `docs/07` 与 `docs/21` 收据的 `cmd`/`tests_ran` 键且缺乏 `--repo --receipt` 实时工作树 `tree_sha` 与隐蔽受保护路径篡改核验 |
| **G2 轨迹排障与 A/B 夹具** | `P09`–`P16`（`Python-Markdown`） | `0/8` | **`8/8`** | 漏读 MCP `filePath`、`items[].filePath`、`edits[].filePath` 且未对 `./` 与 Windows `\` 规范化或校验写工具越界路径；`--export-fixture` 导出的回归夹具在独立回放时丢失内嵌 `tool_schemas` 与 `known_paths` 导致假绿（`rc=0`）；补齐终端 `Ran 0 tests`、`--forbid-skipped`、UTF-8 BOM JSONL 及 `docs/22` `export_arm_jsonl` 失败试验识别 |
| **G3 浏览器与 Node 测试门禁** | `P17`–`P24`（`oil-ui` + 多端配置） | `1/8` | **`8/8`** | `--audit-spec` 与 `--audit-diff` 仅统计 Playwright `expect(`，把合法 `node:test` + `node:assert/strict` `.test.mjs` 全部误拦为 `0` 断言，同时漏放 `assert.ok(true)`/`assert.strictEqual(1, 1)` 重言式、`{ skip: true }`、`.only` 聚焦陷阱及跨行 `+ /* ... + */` 包裹未改动上下文断言；`--audit-mcp-config` 补齐 Codex `.codex/config.toml`（`[mcp_servers.playwright]`）与 UTF-8 BOM JSONC 解析 |
| **G4 多语言第二独立复用** | `R01`–`R08`（`oil-ui` 全链 8 模块） | `1/8` | **`8/8`** | 多端配置体检 → `node:test` + Python 双语言隔离切片签发收据 → OTel 轨迹与夹具独立回放 → `docs/22` Node `spring.mjs` Known-Bad A/B 评估 JSONL 审计 → 异步交接工作树交叉核验 → `docs/21`、`docs/09` 与 `validate_task.py` 全链零改动跑通 |
| **合计** | **32 项跨模块端到端断言** | **`5/32`** | **`32/32`** | 5 套下游验收脚本零修改直通（`33.974s → 38.786s`） |

## 3. 适用边界

- **何时用这套组合**：把任务委派给后台异步编码 Agent、接入多端 Playwright MCP 配置或需要将静默失败轨迹与离线 A/B 评估产物沉淀为回归夹具时使用。
- **何时不必全套启用**：本地交互式会话的单一后端小改动，已有分支保护和单测命令足够直观时，直接跑目标测试与 `git diff` 审阅即可，无需额外构造异步交接 JSON 或 OTel 追踪日志。
