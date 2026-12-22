# 十三模块 Monorepo 子包中转收据、执行快照桥接、配置脱敏导出、公开扫描与多阶段前端门禁五仓实测（2026-12-18）

**结论**：跨 `svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1`、`bottle@4bf4816` 与 `oil-ui@6abfc51` 五座真实开源仓库串联 13 个读者入口实测，修复前基线仅 **`0/32`** 通过（`primary=0/24`、`reuse=0/8`，耗时 `142.664s`），在根层统一整仓 Git 拓扑锚定与契约桥接后达 **`32/32`** 通过。
**关键增量**：消除 `validate_relay.py` 子包切片漏检兄弟包／根目录篡改与已跟踪文件误报、打通 `check_execution_snapshot.py` 对 `return.json` 中转收据／`--git-repo` 真实对象与 `tool_result` 观测文件的核验、对齐 `export_ai_config.py` 与 `check_public.py` 的占位路径放行与子包整仓扫描，并消除 `docs/00` 未跟踪冲突漏检及 `docs/23` 标准模板触发自身门禁误拦。
**适用边界**：本记录属**他仓做过（离线确定性读者任务重放）** + **本仓样板自测**（10 套单测 `288` 项运行：287 项通过、1 项 POSIX FIFO 在 Windows 按设计跳过）；**他仓采用 = 0**，独立盲审因本地 `agy`/`codex` 配额冷却标为**「未评」**，原生 Windows 缺 `jq` 分支与浅克隆 `test_absorption_batch` 标为**「未运行」**，真实浏览器 Chromium WebGL2 帧缓冲与在线多模型配对收益标为**「未验证」**。

## 1. 复现入口与修前失败基线（`0/32`）

按读者在 Monorepo 子包（`xyflow/packages/system`、`svelte/packages/svelte`、`floating-ui/packages/core`）及 Python／Skill 仓库（`bottle`、`oil-ui/skills/oil-motion-effect`）中串联执行「单入口自验 → 波次/中转任务包 → 执行快照对账 → 配置脱敏导出 → 公开安全与文档检查」的真实路径，修前暴露六类跨模块断裂：

| 缺陷类别 | 涉及模块 | 真实开源仓复现表现（Before `0/32`） | 根因定位与修复层级 |
|---|---|---|---|
| **1. Monorepo 子包中转收据分裂与兄弟包／根目录漏检** | `scripts/validate_relay.py`、`templates/long-task/README.md` | `xyflow/packages/system --scope src` 修改受控 `src/index.ts` 时，`git diff --name-only` 返回仓根路径 `packages/system/src/index.ts` 误报 `write_scope_mismatch`（`P01`）；篡改兄弟包 `packages/react/package.json` 或在仓根植入未跟踪脚本时，子包局部 `git add -A -- .` 与 `ls-files --others` 漏检 `receipt_tree_mismatch` 及根目录越界文件（`P02`、`P03`、`R01`、`R05`） | 新增 `git_repo_toplevel()` 统一上溯 `--show-toplevel` 计算整仓 11 项排除规范 `tree_sha`；从仓根枚举已跟踪差异与未跟踪文件，将子包内路径映射回局部 `write_scope`、子包外改动显式记入 `../<repo_rel>` 越界集合 |
| **2. 执行快照拒收中转回执与伪造 Git SHA 假绿** | `scripts/check_execution_snapshot.py` | 传入官方 `relay-return.example.json` 或实仓 `return.json` 时误报 `done_receipt_missing_or_unverified`（`P05`、`P20`–`P23`）；传入含不存在 Git 对象 SHA（`aaaa...`）的 `TreeBoundVerificationReceipt` 在 `--git-repo` 下静默返回 `0`（`P06`、`R06`）；`running` 态 `tool_result`/`process` 观测文件在 `--verify-sources` 下恒为 `unknown` 且漏报缺失文件（`P07`） | 在 `_verified_payload_pass()` 原生接纳 `schema_version=1` 的 `validate_relay` 回执并递归校验内嵌 `verification` 与 `output_manifest` 证据引用；`--git-repo` 下强校 `head_sha`/`tree_sha`/`revision` 本地对象存在性；`--verify-sources` 下核验非空普通观测文件 |
| **3. 子包公开扫描口径分裂** | `scripts/check_public.py` | 在 `xyflow/packages/system` 与 `floating-ui/packages/core` 运行工作树模式时，忽略仓根 `scripts/public-scan-allow.txt` 导致误报（`P09`、`R02`），同时漏扫兄弟包已跟踪文件的凭据泄漏（`P10`、`R02`），与 `--staged` 整仓口径矛盾 | 在 `scan_files()` 内按 `git rev-parse --show-toplevel`（保留 `GIT_CEILING_DIRECTORIES` 隔离边界）上溯仓根，统一白名单与全仓跟踪文件扫描范围 |
| **4. 配置导出误杀尖括号模板占位路径与联接点 `.git` 绕过** | `scripts/export_ai_config.py`、`ai-config/README.md` | 导出含 `/Users/<username>/...`、`/Users/<you>/...` 或 `C:\Users\<you>\...` 尖括号模板占位符的 `CLAUDE.md` 与 `oil-motion-effect/SKILL.md` 时报 `local-path` 失败，与 `check_public.py` 放行尖括号占位符的口径冲突（`P16`、`R08`）；祖先 `.git` 为 Windows NTFS Junction 时未阻断暂存（`P17`） | 在 `is_safe_match("local-path")` 放行 `<placeholder>` 尖括号主目录占位段（保持裸用户名、`C:\Users\example\...`、`/root`、`/workspace`、`/private` 严格拦截），并在 `destination(outside_git=True)` 拦截 NTFS Junction `.git` |
| **5. 祖先 NTFS Junction 越界与前端生成缓存误扫** | `scripts/{validate_relay,check_execution_snapshot,check_public,check_repo}.py` | 经由祖先 NTFS Junction 传入 `--root`／`--verify-sources`／JSON 记录时均静默穿透返回 `0`（`P04`、`P08`、`P11`、`P12`、`R03`）；`check_repo.py` 扫描前端生成的 `.svelte-kit`／`.turbo`／`.next` 缓存报错（`P12`、`R03`） | 四个入口统一补齐 `has_link_ancestor()`（兼容 POSIX 系统 `/var`/`/tmp`/`/etc` 别名，全链阻断工作区符号链接与 Windows NTFS Junction 并返回 `rc=2`）；`check_repo.py` 跳过 `.svelte-kit`/`.turbo`/`.next` 生成缓存 |
| **6. 单入口门禁漏检未跟踪冲突与多阶段 E2E 模板自相矛盾** | `docs/00-state-of-ai-coding.md`、`docs/23-browser-verification.md` | `docs/00` §1.2 仅跑 `git diff --check` 漏放新增未跟踪文件中的 `<<<<<<<` 冲突标记，且未阻断 `skipped` 用例（`P18`、`P19`、`R07`）；`docs/23` §4 推荐的 TypeScript 模板含空 `catch` 注释块，被同页 §6 `check_browser_verify_gate.py --audit-spec` 与 `--git-range` 判 `SPEC_SWALLOWED_EXCEPTION` 阻断（`P13`–`P15`、`R04`） | `docs/00` 改用临时目录 `GIT_INDEX_FILE` 零污染检出整树冲突/空白并拦截 `0` 用例与 `skipped`；`docs/23` 改用 Web 标准特性检测 `PerformanceObserver.supportedEntryTypes?.includes('longtask')` 与 `URL.canParse()`，消除防御性空 `catch` |

## 2. 修后复验与第二次独立仓库复用结果（`32/32`）

同一套 32 项跨模块脚本在修复后完整重跑，并与未修改的 `docs/07`（`run_isolated_slice.sh`）、`docs/21`（`verify_receipt.py`）、`scripts/validate_task.py`、`scripts/prepare_git_delivery.py` 及 `experiments/browser-verify-token-and-healer-gate/check_browser_verify_gate.py` 端到端串联通过：

- **主验证集（`P01`–`P24`，`xyflow@a50bf03` + `svelte@10fdca7` + `bottle@4bf4816` + 正文可读性门禁）**：`0/24 -> 24/24` 通过。含 `svelte` 真实 Vitest 回归（`5 passed`）、`docs/23` TypeScript 模板在 Node v22 `--experimental-strip-types` 下的四阶段状态机与 WebGL2 像素方差核验、`bottle` 75 项 `test_environ` 全链路 7 模块交付清单，以及主干活跃章节正文行长 `<= 780 B` 与零超长统计括号检查。
- **独立复用集（`R01`–`R08`，`floating-ui@c3042f1` `packages/core` + `oil-ui@6abfc51` `skills/oil-motion-effect`）**：`0/8 -> 8/8` 通过。在不添加任何仓库特判的前提下，第二次独立跑通子包中转收据与兄弟包篡改阻断、快照 `process` 观测对账、仓根白名单对齐、未跟踪冲突标记零污染拦截及真实开源 `SKILL.md` 两步脱敏导出。
- **本仓回归与公开扫描**：`tests/test_{validate_relay,execution_snapshot,config_export,check_public,check_repo}.py` 各新增覆盖正常、失败与越界输入的回归用例，10 套可运行单测共 **`288` 项**（`287` 项通过，仅 `test_validate_relay` 1 项 POSIX FIFO 在 Windows 按设计跳过）；`check_repo.py`、`check_public.py` 与 `git diff --check` 均零错误。

## 3. 证据分层与未验证边界

- **本仓样板自测**：10 套 Python `unittest` 套件（`288` 项运行，`287` 项通过）及全仓文档链接/JSON/TOML/公开内容扫描。
- **他仓做过（离线跨模块重放）**：`svelte@10fdca7`、`xyflow@a50bf03`、`floating-ui@c3042f1`、`bottle@4bf4816`、`oil-ui@6abfc51` 五座外部开源仓隔离 `git worktree` 上的 `0/32 -> 32/32` 前后对照。
- **他仓采用**：`0`（外部上游仓库尚未合入本仓脚本或模板）。
- **未运行 / 未评 / 未验证**：本机缺 `jq` 二进制（相关脚本的 `jq` 分支未运行，Python 3 分支已实测）；依赖特定浅克隆对象的 `test_absorption_batch` 与完整 POSIX `check_offline.py` 在原生 Windows 未运行；本地 `agy` 与 `codex` 处于 429 配额冷却期，本轮保留完整待评材料包标为**「未评」**（不重刷冷却请求）；真实 Chromium 硬件 WebGL2 帧缓冲与跨模型在线配对净收益标为**「未验证」**。
