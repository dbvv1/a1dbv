# Skill 捆绑包二级审计、多端 AI 配置脱敏导出与存量仓差异公开扫描三仓九模块实测（2026-12-17）

**结论（三行摘要）**：
1. 在 `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156` 与多语言仓库 `oil-oil/oil-ui@6abfc51`（Node.js ESM + Python）隔离副本上，将 `check_skill_md_gate.py`、`scripts/export_ai_config.py` 与 `scripts/check_public.py` 串联 6 套零改动下游工具执行 32 项端到端校验，改前仅 **`6/32`**（主任务 `6/24`、异构复用 `0/8`，`238.328s`），暴露出捆绑 `scripts/` 与 `references/` 零扫描、多端 `.mjs` 技能无法导出、`export_ai_config.py` 漏拦真实邮箱/`glpat-`/JWT，`oil-ui` 视网膜 `@2x.png` 资产名触发 10 处邮箱误报，以及存量仓缺 `--diff BASE..HEAD` 增量对象扫描等真实断点。
2. 在各自正确层级补齐 `SKILL.md` 同目录 `scripts/`／`references/` 二级静态审计与悬空/穿越路径阻断、零 Skill 防假绿（`ZERO_SKILLS_SCANNED` / `--allow-empty`）、UTF-16 零栈回溯（`NON_UTF8_ENCODING`）与磁盘大小写检查（`INVALID_SKILL_FILENAME_CASE`），对齐 `export_ai_config.py` 与 `check_public.py` 敏感规则并扩充 `codex/`、`gemini/` 与 `.mjs` 白名单，同时为 `check_public.py` 增加视网膜资产后缀豁免与 `--diff BASE..HEAD` Git 对象差异模式后，32 项跨仓校验达 **`32/32` 全通**（`257.036s`），`check_skill_md_gate.py` 双模式无 `assert` 自测达 **`30/30`** 且 16 份开源语料重放保持 `0/14 (0.0%)` 误报与 `12/12 (100.0%)` 检出。
3. **适用边界**：本记录仅覆盖本地确定性静态规则、离线 Git 对象扫描与三座外部开源仓隔离工作树实做；**外部仓库实际采用 = `0`**，**独立第三方盲评 = `未评`（本地评审后端配额冷却）**，在线多模型语义打分（如 `SkillScreen`）、捆绑脚本宿主机内核沙箱运行态隔离及跨组织托管下发标为**「未验证」**。

## 1. 被测九模块读者链路与外部固定基线

本轮检验开发者把个人或多客户端可复用 Skill 捆绑包（`SKILL.md` + `scripts/*.{py,mjs,sh}` + `references/*.md`）经脱敏暂存导出并合入真实存量开源仓时的完整闭环：

1. **Skill 捆绑包静态门禁**：[`experiments/skill-md-smell-and-security-gate/check_skill_md_gate.py`](../../experiments/skill-md-smell-and-security-gate/README.md)（读者入口：[10 · 安全 §2](../10-security.md#2026-1112-高危新案例与即时核查表)）
2. **个人/多端 AI 配置显式暂存与提升**：`scripts/export-ai-config.sh` + `scripts/export_ai_config.py`（读者入口：[`ai-config/README.md`](../../ai-config/README.md)、[18 · 团队采用](../18-team-adoption.md)）
3. **公开仓库凭据/路径/邮箱与提交身份门禁**：`scripts/check_public.py`（读者入口：`AGENTS.md` 公开仓库卫生条款）
4. **6 套零改动下游验收工具**：
   - [07 · 隔离工作树切片](../07-workflows.md) `run_isolated_slice.sh`（真实 Git Bash）
   - [18 · 团队配置准入](../18-team-adoption.md) `check_team_ai_governance.py`
   - [21 · 树绑定收据与滑动基线预检](../21-agent-patterns.md) `validate_receipt.py`、`precheck_sliding_replay.py`
   - [09 · 改动风险分级](../09-review-and-quality.md) `score_diff_review_risk.py`
   - `scripts/check_repo.py`、`scripts/validate_task.py --tree-receipt` 与 `scripts/prepare_git_delivery.py`

| 外部开源仓角色 | 仓库与固定 Commit SHA | 技术栈与真实特征 |
|---|---|---|
| 主试验仓 A | `bottlepy/bottle@4bf4816ab20852a333c72a535b8b8579b4043522` | Python 单文件 Web 框架，历史 `AUTHORS` 含真实维护者邮箱（典型存量开源仓基线） |
| 主试验仓 B | `Python-Markdown/markdown@748c156fb811dea9da50731323959c139931e62a` | Python Markdown 解析器（含 `RegistryTests` 原生 `unittest` 与历史 CI 配置邮箱） |
| 第二独立复用仓 C | `oil-oil/oil-ui@6abfc516d622e4f81ffb1a894cd004e70fc1f2ec` | Node.js ESM + Python 多语言仓库，原生自带 2 份 `SKILL.md`、9 个捆绑脚本（含 `spring.mjs`、`motion_check.mjs`）、39 份 `references/*.md` 及 `motion-go-@2x-sequence.png` 等视网膜截图夹具名 |

## 2. 改前真实失败基线（`6/32`）与根因定位

在未改动任何仓库脚本前运行 32 项隔离验证，仅 `6/32` 通过（`P08`、`P10`、`P13`、`P16`、`P20`、`P21`），暴露 3 类跨模块契约缺口：

| 模块 | 改前实测失效现象 | 根因与架构层级 |
|---|---|---|
| `check_skill_md_gate.py` | `P01`–`P06`、`R02` 失败：仅读 `SKILL.md` 单文件，同目录 `scripts/helper.py`（未锁 PEP 723 + 读 `.claude/.credentials.json`）、`scripts/fetch.mjs` / `oil-ui` `motion_check.mjs`（注入 `curl \| sh`）与 `references/rules.md`（Unicode Tag `U+E0061` + 提示词劫持）全部 `rc=0` 漏放；`scripts/missing_tool.py` 与 `references/../secret.md` 未拦截；无 Skill 仓库 `--scan-root` 返回 `skills_scanned=0, rc=0` 假绿；UTF-16LE `SKILL.md` 抛未捕获 `UnicodeDecodeError` 栈回溯；Windows 磁盘小写 `skill.md` 未报跨平台大小写漂移；目录联接点越界未按 `PATH_ESCAPE` 退出 `2` | 多文件 Skill 包把载荷下沉到 `scripts/` 与 `references/` 后，单文件门禁失去供应链可见性，且 `Path.rglob("SKILL.md")` 在大小写不敏感文件系统上掩盖了 Linux CI 无法发现的 `skill.md` |
| `export_ai_config.py` | `P09`、`P11`、`P12`、`P14`、`P15`、`R03` 失败：`stage` 放行了含非占位真实邮箱、`glpat-` GitLab 令牌及三段式 `eyJ...` JWT 的文件（导致导出快照随后被 `check_public.py` 拒收，两套工具脱敏口径分裂）；白名单仅允许 `claude/skills/**` 的 `.md`/`.sh`/`.py`，拒绝 `codex/skills/**`、`gemini/skills/**`、`gemini/hooks/**` 及 Node ESM `.mjs` 捆绑脚本 | 导出器与公开扫描器各自维护敏感模式子集，且白名单停留在单客户端早期后缀 |
| `check_public.py` | `P17`–`P19`、`P22`、`R01`、`R04` 失败：在未修改的 `oil-ui@6abfc51` 上 `--root` 退出 `1`，报 **10 处 `email` 误报**（全部为 `tests/test_shoot.py` 中的 `motion-go-@2x-sequence.png`、`a-@2x.png` 等高分屏图片文件名）；在 `bottle` 与 `Python-Markdown` 等存量开源仓接入新配置时，`--root` 与 `--tree` 因历史 `AUTHORS` 维护者邮箱退出 `1`，缺少仅扫描新增/修改 Git 对象的 `--diff BASE..HEAD` 模式 | 邮箱正则将 `前缀-@2x.png` 误判为域名邮箱，且对象扫描模式仅支持整树（`--tree`）或暂存区（`--staged`），缺已提交分支区间差量对象扫描 |

## 3. 修复设计与改后三仓复验（`6/32` → `32/32`）

1. **`check_skill_md_gate.py`（多文件捆绑包与跨平台防假绿，`25` → `30` 项无 `assert` 自测）**：
   - 新增 `audit_skill_bundle`：校验 `SKILL.md` 引用的本地 `scripts/*`、`references/*` 文件是否存在（`BROKEN_BUNDLED_PATH`）及是否含 `..` 越界（`BUNDLE_PATH_TRAVERSAL`）；对同目录 `scripts/`（`.py`/`.mjs`/`.js`/`.ts`/`.sh`/`.ps1`）扫描远程管道执行、Base64 混淆、本地凭据路径访问与未锁 PEP 723 / `npx -y`；对 `references/`（`.md`/`.txt`）扫描隐形 Unicode Tag/Bidi、隐藏恶意 HTML 注释与非否定句提示词注入。
   - 新增 `collect_skill_files` 与 `audit_skill_file`：用 `os.scandir` 读取磁盘真实文件名大小写（拦截小写 `skill.md` 为 `INVALID_SKILL_FILENAME_CASE`），拦截越界符号链接与 Windows NTFS 联接点（`PATH_ESCAPE`, `rc=2`），对含 NUL 字节或非 UTF-8 编码文件输出结构化 `NON_UTF8_ENCODING`（`rc=1`，零栈回溯），并在 `--scan-root` 扫到 `0` 个 Skill 时默认退出 `2`（`ZERO_SKILLS_SCANNED`，可通过 `--allow-empty` 显式放行）。
2. **`scripts/export_ai_config.py` + `ai-config/README.md` + `tests/test_config_export.py`（`28` → `30` 项单测）**：
   - 对齐 `check_public.py` 的高置信凭据形状（含无边界拼接的 `sk-proj-`/`sk-ant-`、`glpat-`、三段式 JWT `eyJ...`）、正反斜杠 Windows 用户目录路径及非占位邮箱拦截（放行 `example.com`/`invalid`/`noreply` 与视网膜图片名），保持不打印任何命中原文或源路径。
   - 白名单扩充至 `claude/skills/**`、`codex/skills/**`、`gemini/skills/**`（`.md`/`.sh`/`.py`/`.mjs`）与 `claude/hooks/**`、`gemini/hooks/**`（`.sh`/`.py`/`.mjs`），未知后缀（如 `.json`/`.bin`）与 `settings.local.json` 继续硬拒绝。
3. **`scripts/check_public.py` + `tests/test_check_public.py`（`59` → `61` 项单测）**：
   - 新增 `RETINA_ASSET_RE`，精确豁免 `@1x`/`@2x`/`@3x` 等接图像扩展名（`.png`/`.jpg`/`.webp`/`.svg` 等）的资源文件名，同时继续拦截 `@2x.io`、`@png.com` 等真实域名邮箱。
   - 在互斥对象源中新增 `--diff BASE..HEAD`（`scope="git_diff_blobs_only"`）：通过 `git diff-tree -r -z --no-commit-id --no-renames --diff-filter=AM` 仅读取两提交间新增或修改的 Git Blob 及 `HEAD` 树内的 `scripts/public-scan-allow.txt`，保持 NUL/非 UTF-8 `incomplete`（`rc=2`）与 `--commits BASE..HEAD` 提交身份校验闭环。

| 校验分组 | 改前通过 | 改后通过 | 关键实测指标 |
|---|---:|---:|---|
| 主任务 1：`check_skill_md_gate` 捆绑包与跨平台边界（`P01`–`P08`） | `1/8` | **`8/8`** | `bottle` 与 `Python-Markdown` 捆绑注入全拦截、`30/30` `-B -O` 自测、`16/16` OSS 语料 `0.0%` 误报、`run_isolated_slice.sh` → 4 下游校验全通 |
| 主任务 2：多端配置导出与公开扫描往返契约（`P09`–`P16`） | `3/8` | **`8/8`** | 真实邮箱/`C:/Users/example`/`glpat-`/JWT 零泄露阻断；`claude`+`codex`+`gemini` `.mjs` 快照提升后一次通过 `check_skill_md_gate` + `check_repo` + `check_public` |
| 主任务 3：视网膜资产消误报与存量仓 `--diff` 交付（`P17`–`P24`） | `2/8` | **`8/8`** | `bottle` 与 `Python-Markdown` 存量接入多端快照后，`check_team_ai_governance` + `check_public --diff --commits` + `prepare_git_delivery` 全通，6 路红队载荷 `6/6` 阻断 |
| 第二独立复用：`oil-oil/oil-ui@6abfc51` 多语言全链路（`R01`–`R08`） | `0/8` | **`8/8`** | 未修改 `oil-ui` 全仓 `check_public` 误报 `10 → 0`、`check_skill_md_gate` 扫通 2 份 `SKILL.md` + 39 份 `references` + 9 份脚本；导出的 `spring.mjs` 经 `node --test` 物理收敛验证通过，切片收据与 Git 交付全绿 |
| **合计** | **`6/32`** (`238.328s`) | **`32/32`** (`257.036s`) | 三脚本 AST `assert` 数 = `0`，核心单测 `0` 跳过全绿 |

## 4. 证据分层与未验证边界

- **他仓隔离工作树实做**：`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51` 三座外部开源仓隔离克隆与临时 Git Worktree 实跑（`6/32` → `32/32`）。
- **本仓确定性自测**：`check_skill_md_gate.py --selftest` `30/30`（常规与 `python -O`）、`--replay-oss` `16/16` SHA-256 校验、`tests/test_config_export.py` `30/30`、`tests/test_check_public.py` `61/61`（5 套核心单测合计 `148/148`，`0` 跳过）、`scripts/check_repo.py`（`1,351` 文件 `0` 错误）与 `scripts/check_public.py`（`1,803` 文件 `0` 命中）全绿。
- **他仓采用**：`0`（所有试验均在本地临时隔离副本完成，未向上游仓库提交或宣称外部采纳）。
- **独立第三方盲评**：`未评`（本地独立评审 CLI 处于配额冷却窗口，按协议如实记录 `UNREVIEWED`，不降级自评）。
- **未验证项**：在线 LLM/NLI 对未知措辞攻击的语义召回（如 `SkillScreen`）、捆绑脚本在 Linux `bwrap` / macOS Seatbelt / 容器运行态的实际系统调用拦截，以及企业级 MDM 托管配置下发均未在本轮离线试验中覆盖。
