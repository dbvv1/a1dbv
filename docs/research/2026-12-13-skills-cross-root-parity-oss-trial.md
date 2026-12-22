# 四模块 Skills 跨根一致性双仓实测（docs/05 + docs/03 + docs/17 + docs/18）

**结论**：① 2026-12-13 初测在 `ai/nanoid@ca08cb0` 与 `bottlepy/bottle@4bf4816` 隔离副本上按读者路径抽取运行 `docs/05`、`docs/03`、`docs/17`、`docs/18` 四个离线脚本，跨根同名遮蔽、原生 Windows 非 GBK 输出与 `--repo` 缺失目录校验从修改前 **`0/12`**（`6.144s`）升至修改后 **`12/12`**（`7.667s`）；② 2026-12-17 跨模块回扫发现在 `jridgewell/sourcemap-codec@363fb9b` 与 `bottlepy/bottle@4bf4816` 隔离 `git worktree` 上，`docs/03`、`docs/17`、`docs/18` 对带 UTF-8 BOM 的 `SKILL.md`、YAML 1.2 `---` 行尾水平空白（含 `> 64 KB` 超限头与短合法头）及缺失 frontmatter 的 `SKILL.md` 仍与 `docs/05` 失步（四模块联测修改前仅通过 **`14/32`**，其中 `03`/`17`/`18` 仅 **`6/24`**，耗时 `5.738s`）；统一回写三页实际读者脚本后，四模块主任务 **`32/32`** 与第二边界复用集 **`20/20`**（合计 **`52/52`**，耗时 `4.939s`）全过，非 Skill 配置文件（`AGENTS.md`、`.claude/rules/*.md`、`.mcp.json`、`.claude/settings.json`）的 UTF-8 BOM 容错与 `--exclude` 豁免保持 `0` 误报。

## 1. 证据口径与范围边界

- **他仓实做**：在 `ai/nanoid@ca08cb0`（Node.js 22）与 `bottlepy/bottle@4bf4816`（Python 3.13）的临时隔离副本中分别运行修改前后四个文档正文内的逐字 Python 脚本，不修改两座源仓，不新增合成检查器。
- **样板自测**：同步通过本仓 `tests/test_check_repo.py`、`scripts/check_repo.py`、`scripts/check_public.py` 与 `git diff --check`。
- **他仓采用**：`0`（两座外部公开仓未合并或采纳本指引）。
- **独立盲评**：**未评**（本轮无未参与编写的第三方审查员）。
- **未验证边界**：离线脚本按 `.claude/skills/<name>/SKILL.md` 与 `.agents/skills/<name>/SKILL.md` 目录名校验跨根重名遮蔽，不模拟各宿主客户端在运行时对同名 Skill 的实际优先级裁决，也不校验跨文件系统符号链接循环或完整 YAML 嵌套对象语法。

## 2. 实际读者入口与失败路径（修改前 vs 修改后）

| 场景 | 实际读者入口 | 修改前失败路径（双仓复现） | 修改后行为（双仓 `python -O` 实测） |
|---|---|---|---|
| C1 原生 Windows 非 GBK 输出 | `docs/05-skills-and-plugins.md` | Skill 目录名或断链含 emoji（如 `release-🚀`）且未设 `PYTHONUTF8` 时，CP936 控制台抛 `UnicodeEncodeError`，stdout 为空 | 启动时重配 `sys.stdout`/`sys.stderr` 为 UTF-8（`errors="replace"`），稳定输出合法 JSON 并返回 `rc=1` |
| C2 `--repo` 缺失目录 | `docs/05-skills-and-plugins.md` | `--repo <不存在目录>` 静默输出 `[]` 并返回 `rc=0`，与 `docs/03`/`17`/`18` 的 `rc=2` 矛盾 | 校验 `base.is_dir()`，缺失时写 stderr 并返回 `rc=2` |
| C3 `--strict` 与路径定位 | `docs/05-skills-and-plugins.md` | 手写参数循环将 `--strict` 当成位置路径报错，未知参数未返回 `rc=2`，双根同名报告缺 `"path"` 字段无法区分冲突目录 | 改用 `argparse`，支持 `--strict`（有 `portability_notes` 即 `rc=1`）、未知参数返回 `rc=2`，每条报告附 `"path"` 并在重名说明中列出冲突路径 |
| C4 上下文足迹重名告警 | `docs/03-context-engineering.md` | `.claude/skills/deploy-check` 与 `.agents/skills/deploy-check` 并存时静默双算 `skill_discovery_count=2`，`--strict` 仍返回 `rc=0` | `warnings` 明确报告 `duplicate skill 'deploy-check'`，`--strict` 返回 `rc=1` |
| C5 离线排障重名告警 | `docs/17-troubleshooting.md` | 仅查 64 KB frontmatter，漏报跨根同名 Skill 遮蔽（`warnings=[]`, `rc=0`） | 检出跨根同名 Skill 返回 `rc=1`，传入 `--exclude .agents` 时可按预期豁免并返回 `rc=0` |
| C6 团队 CI 门禁重名拦截 | `docs/18-team-adoption.md` | 团队 PR CI 放行双根同名 Skill（`status="ok"`, `rc=0`） | `governance_errors` 拦截跨根同名 Skill 返回 `rc=1`，传入 `--exclude .agents` 时可按预期豁免并返回 `rc=0` |
| C0 干净对照组 | 四文档联测 | 单根 `.agents/skills/clean-audit/SKILL.md` + 合法相对引用均返回 `rc=0` | 四文档（含 `docs/05 --strict` 与 `docs/03 --strict`）均保持 `rc=0` |

## 3. 回写位置与返工记录

- `docs/05-skills-and-plugins.md`：离线预检脚本补齐 UTF-8 控制台重配置、`argparse`（`--repo` 存在性校验 + `--strict` + 未知参数 `rc=2`）与 `"path"` 字段，并更新实测边界说明。
- `docs/03-context-engineering.md`：在 `measure_context_footprint` 中补充 `.claude/skills` 与 `.agents/skills` 同名 Skill 遮蔽与双算告警。
- `docs/17-troubleshooting.md`：在 `diagnose` 第 2 项检查中补充跨根同名 Skill 遮蔽告警（遵守 `--exclude`）。
- `docs/18-team-adoption.md`：在 `check_claude_frontmatter` 中补充跨根同名 Skill 遮蔽拦截（遵守 `--exclude`）。
- **返工**：首次探针调用 `docs/03`/`17`/`18` 时误传了不存在的 `--json` 参数（三者默认即输出 JSON），修正调用参数后单次通过全部 12 项跨仓对照与 2 项干净对照。

## 4. 2026-12-17 跨模块回扫：SKILL.md UTF-8 BOM、`---` 行尾空白与必选 Frontmatter 对齐

- **触发原因**：`docs/05-skills-and-plugins.md` 已拦截 `SKILL.md` UTF-8 BOM（`0xEF 0xBB 0xBF`，`codex-cli 0.172.0+` 实测拒载并丢弃该 Skill）并支持 YAML 1.2 分隔行尾水平空白（`---[ \t]*`），但宣称与其对齐的 `docs/03-context-engineering.md`、`docs/17-troubleshooting.md`、`docs/18-team-adoption.md` 仍用 `utf-8-sig` 静默吞掉 `SKILL.md` 的 BOM，且 `FRONTMATTER_RE` 未容忍 `---` 行尾空格／制表符，`docs/17` 与 `docs/18` 也未校验 `skills/*/SKILL.md` 必选的 YAML frontmatter。
- **双仓隔离 `git worktree` 对照（`jridgewell/sourcemap-codec@363fb9b` + `bottlepy/bottle@4bf4816`，`python -O`、无 `PYTHONUTF8`）**：

| 场景 | 覆盖模块 × 仓数 | 修改前结果（`5.738s`） | 修改后结果（四模块统一口径，`4.939s`） |
|---|---|---|---|
| `S1` 带 UTF-8 BOM 的 `.agents/skills/*/SKILL.md` | 4 模块 × 2 仓 = `8` | **`2/8`**（仅 `docs/05` 拦截；`03`/`17`/`18` 共 `6/6` 因 `utf-8-sig` 静默吞 BOM 返回 `rc=0` 假绿） | **`8/8`**（四模块均明确报告 `has UTF-8 BOM` 并返回 `rc=1`） |
| `S2` `---   ` 行尾空白 + `> 64 KB` 超限 frontmatter | 4 模块 × 2 仓 = `8` | **`2/8`**（`docs/03` 误判为缺失 frontmatter 且描述字节计为 `0`；`17`/`18` 共 `4/4` 静默漏检返回 `rc=0`） | **`8/8`**（四模块均精准命中 `64 KB` 上限并返回 `rc=1`） |
| `S3` `---  \r\n` 行尾空白 + 短合法 frontmatter | 4 模块 × 2 仓 = `8` | **`6/8`**（`docs/03 --strict` 在两仓均误报 `missing YAML frontmatter` 返回 `rc=1`） | **`8/8`**（四模块含 `--strict` 均 `0` 误报返回 `rc=0`） |
| `S4` 缺失 `---` YAML frontmatter 的 `SKILL.md` | 4 模块 × 2 仓 = `8` | **`4/8`**（`docs/05` 与 `docs/03` 检出；`docs/17` 排障与 `docs/18` CI 门禁共 `4/4` 返回 `rc=0` 假绿） | **`8/8`**（四模块均检出 `missing YAML frontmatter` 并返回 `rc=1`） |
| `B1` 第二边界复用：干净 `SKILL.md` + 无头 `references/*.md`／`.claude/rules/*.md` + 带 BOM 的 `AGENTS.md`／`.mcp.json`／`.claude/settings.json` | 4 模块 × 2 仓 = `8` | **`8/8`** | **`8/8`**（BOM 拦截与必选 frontmatter 严格收敛于 `skills/*/SKILL.md`，不误伤合法无头参考页、常驻规则与带 BOM 的 JSON／指令配置） |
| `B2` 跨根同名 `.claude/skills` + `.agents/skills` 遮蔽回归 | 4 模块 × 2 仓 = `8` | **`8/8`** | **`8/8`**（全部检出 `duplicate skill` 并返回 `rc=1`） |
| `B3` `--exclude .agents` 豁免归档夹具（含带 BOM 与无头 `SKILL.md`） | `docs/17`、`18` × 2 仓 = `4` | **`4/4`** | **`4/4`**（均遵守 `--exclude` 返回 `rc=0`） |

- **证据分栏（2026-12-17）**：**样板自测**通过本仓 `scripts/check_repo.py`、`scripts/check_public.py` 与 `git diff --check`（零新增仓内检查器脚本）；**他仓实做**完成两座外部开源仓隔离 `git worktree` 修改前后 `52` 项对照（主任务 `14/32 → 32/32`，第二边界复用 `20/20 → 20/20`）；**他仓采用** = `0`；**独立盲评** = **未评**（本机双评审 CLI 处于周配额 `429` 冷却窗口，按约定标未评、不重刷）。
