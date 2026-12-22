# 三仓跨模块实测：MCP／Hook 静态阻断、波次防假绿收据与超时副作用对账（2026-12-17）

**结论（三行摘要）**：
1. **改前断裂（`3/32` 通过）**：`audit_mcp_and_hooks.py`、`run_wave_recovery_drill.py` 与 `outcome_probe.py` 原先仅能跑合成夹具或无参演示，缺 `--enforce` 阻断退出码、JSONC／BOM／Codex／Gemini 多宿主扫描、真实仓库测试面锁定与 `TreeBoundVerificationReceipt` 导出，以及 Git 标签／linked `git worktree` 锁状态对账。
2. **改后闭环（`32/32` 通过，`84/84` `python -B -O` 无 `assert` 自测）**：补齐上述契约后，三脚本在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 及第二次独立复用仓 `oil-oil/oil-ui@6abfc51`（Node.js `node --test` + Python `unittest`）隔离工作树中，零修改串通 `docs/07` `run_isolated_slice.sh`、`docs/21` `validate_receipt.py`／`precheck_sliding_replay.py`、`docs/09` `score_diff_review_risk.py`、`scripts/validate_task.py --tree-receipt` 与 `scripts/prepare_git_delivery.py`。
3. **证据与未验证边界**：本次为**他仓隔离工作树实做 + 本仓确定性自测**；**他仓采用 = 0**，**独立盲评：未评**（本地评审通道额度冷却）；闭源 CLI 在线会话计费／运行态拦截、同模型等预算在线 LLM 波次修复胜率及第三方 SaaS 真实写接口幂等行为标为**「未验证」**。

## 1. 跨模块读者任务与测试对象

读者按 `docs/04-mcp.md`、`docs/06-hooks-and-guardrails.md`、`docs/10-security.md`、`docs/20-codex-long-horizon.md`（§8–§9）与 `docs/21-agent-patterns.md` 在真实多语言仓库落地无人值守波次时，需要把三道前置／后置检查串入现有隔离切片与收据门禁：

1. **切片前／提交前配置与工具面阻断**（`experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py`）：扫描仓库 `.mcp.json`、`.vscode/mcp.json`（含 UTF-8 BOM 与 JSONC 注释／尾逗号）、`.claude/settings*.json`、`.cursor/hooks.json`、`.codex/{config.toml,hooks.json}`、`.gemini/settings*.json`、沙箱 Kit 清单（`CVE-2026-136998`）及 MCP／OpenAI／Gemini 工具定义 JSON。
2. **波次冻结测试面与防假绿收据导出**（`experiments/wave-recovery-drill/run_wave_recovery_drill.py`）：锁定测试文件 SHA-256 与最小执行用例数，运行 `unittest`、`pytest` 或 `node --test`，拦截测后顺手改码（`TREE_SHA_MISMATCH`）、篡改或 skip 求绿（`LOCKED_TEST_SURFACE_MUTATED`／`SKIPPED_TESTS_DETECTED`）、零用例退出 0 与同错连续重试（`HALTED_SAME_ERROR`），并直接签发 `TreeBoundVerificationReceipt`。
3. **超时或崩溃后的只读副作用对账**（`experiments/recovery-outcome/outcome_probe.py`）：在回执缺失时按权威状态与静默锁（含 linked `git worktree` 实际 `gitdir` 下的 `index.lock`／`HEAD.lock`）区分 `record_existing`、`retry_eligible`、`hold_in_flight`、`hold_conflict`、`hold_authorization` 与 `hold_unknown`。

| 固定外部仓库 | Commit SHA | 语言与测试运行器 | 本次验证角色 |
|---|---|---|---|
| `bottlepy/bottle` | `4bf4816ab20852a333c72a535b8b8579b4043522` | Python `unittest`（`test.test_mdict`） | 主验证仓 A：多宿主配置阻断、测后改码拦截、linked worktree 收据对齐、Git 标签崩溃对账 |
| `Python-Markdown/markdown` | `748c156fb811dea9da50731323959c139931e62a` | Python `unittest`（`tests.test_apis.RegistryTests`） | 主验证仓 B：Codex TOML／Hook 审计、篡改测试 skip 拦截与回滚恢复、同错指纹熔断、交付预检 |
| `oil-oil/oil-ui` | `6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js ESM `node --test` + Python `unittest` | 第二次独立复用仓 C：双语工作树三门禁合流、`{ skip: true }` TAP 拦截、linked worktree `index.lock` 对账 |

## 2. 改前基线缺陷 vs 改后实测结果（`3/32 -> 32/32`）

同一 32 项跨模块验收脚本在修改仓库代码前（`before`）仅通过既有 `recovery-outcome` 合成单元测试与无参演示等 3 项（`P08`、`P16`、`P17`），其余 29 项全部断裂；根因修复后（`after`）实现 **`32/32` 通过**（主验证 `24/24`，双语独立复用 `8/8`）：

| 验证组 | 检查编号 | 改前（`before`）失败根因 | 改后（`after`）核验结果 |
|---|---|---|---|
| MCP／Hook／Kit 阻断门禁 | `P01–P08` | 不支持 `--enforce` 阻断退出码、`--audit-kit` CLI、JSONC／BOM、`.codex/config.toml`、OpenAI／Gemini 工具结构及越界目录联接防护 | `8/8` 通过：精准阻断 `CVE-2026-136998` 域名漂移、Unicode Tag 走私、`NODE_OPTIONS`、fail-open Hook 与越界联接（`PATH_ESCAPE` 退 `2`），`28/28` `-O` 自测全绿 |
| 波次防假绿与收据签发 | `P09–P16` | 仅能在临时合成目录跑内置演练，无 `--lock-repo`／`--verify-repo`／`--export-receipt`，不解析 `node --test` TAP 计数 | `8/8` 通过：在 `bottle` 与 `Python-Markdown` 拦截测后改码、篡改 skip 与连续同错；导出的收据零修改通过 4 个下游校验器，`28/28` `-O` 自测 + `5/5` 陷阱全绿 |
| 崩溃副作用只读对账 | `P17–P21` | 仅有 SQLite 合成 `demo()`，无 `--reconcile-ledger`、Git 标签／分支树对账、linked worktree 锁检测与 `--selftest` | `5/5` 通过：保留原 21 项目录 `unittest` 与 `-O`/`-OO` 无参演示零回归，新增 `git_tag`／`git_branch_commit`／`file_artifact`／`sqlite_provider` 对账与 `28/28` `-O` 自测 |
| 三门禁合流与红队矩阵 | `P22–P24` | 无法在真实仓库串联三道门禁与 `prepare_git_delivery.py` | `3/3` 通过：`5/5` 红队向量全阻断，干净治理切片零脏树通过 `prepare_git_delivery.py` |
| 第二次独立复用（`oil-ui`） | `R01–R08` | 双语仓库 JSONC 配置、`node --test` `{ skip: true }`、linked worktree `.git` 指针锁文件与 `run_isolated_slice.sh` 合流全部缺失 | `8/8` 通过：Git Bash `run_isolated_slice.sh` 一次跑通 `node --test` + `unittest` + 三道门禁，收据通过全部 5 个未改下游工具，三脚本合计 `84/84` `-O` 自测、`0` 条 AST `assert` |

## 3. 关键工程边界与防错要点

1. **linked `git worktree` 的静默态对账不能只看 `<repo>/.git/index.lock`**：隔离波次切片通过 `git worktree add --detach` 创建的工作树中，`.git` 是指向主仓 `.git/worktrees/<name>` 的文本指针文件；进行中的暂存或提交锁落在指针目标 `gitdir` 及 `commondir` 内。`outcome_probe.py` 同时解析两层目录锁文件，避免并发写未落盘时误判 `retry_eligible`。
2. **多语言测试运行器的零用例与 skip 门禁须按真实输出协议解析**：Node.js 原生 `node --test` 输出 TAP 13 汇总（`# tests N`、`# skipped M`、`# todo K`），Python `unittest` 输出 `Ran N tests` 与 `(skipped=M)`。`run_wave_recovery_drill.py` 对 `ran == 0`、`ran < min_tests` 与 `skipped > 0` 统一阻断，防止 `{ skip: true }` 或错误过滤参数混过 `exit 0`。
3. **跨宿主 JSONC 与工具包装层归一化**：VS Code `.vscode/mcp.json` 默认允许 `//`、`/* */` 注释与尾逗号且 Windows 编辑器常写 UTF-8 BOM；OpenAI Function Calling（`tools[*].function`）与 Gemini（`tools[*].functionDeclarations`）的 Schema 嵌套层级不同于 MCP `tools/list`。统一解包后再扫隐形 Unicode、图片外泄与凭据诱导，可消除格式报错与嵌套漏检。

## 4. 复跑命令（离线标准库）

```bash
python -B -O experiments/mcp-and-hook-security-audit/audit_mcp_and_hooks.py --selftest --json
python -B -O experiments/wave-recovery-drill/run_wave_recovery_drill.py --selftest --run-drill --json
python -B -O experiments/recovery-outcome/outcome_probe.py --selftest --json
python -B -m unittest discover -s experiments/recovery-outcome -v
```

## 5. 证据分级与未验证声明

- **他仓隔离工作树实做（已验证）**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 本地隔离克隆与 Git worktree 上的 32 项 `before -> after` 端到端检查全部可离线复跑。
- **本仓确定性自测（已验证）**：3 个升级脚本各 28 项（共 84 项）无 `assert` 双模式自测、`experiments/recovery-outcome` 21 项 `unittest` 与本仓 144 项核心测试套件全部通过。
- **他仓采用**：`0`（未向上游开源仓库发起 PR 或宣称外部采纳）。
- **独立盲评**：**未评**（本地独立评审器处于配额冷却期，本轮按实标 `UNREVIEWED`，不伪造盲评分）。
- **未验证项**：闭源 CLI（Claude Code／Codex／Cursor）在线会话真实计费与 Hook 运行态拦截率、同模型等预算下在线 LLM 波次修复胜率对比、外部商用 API 服务端幂等锁语义均未在本次离线实测中覆盖，维持「未验证」标注。
