# 跨指引实测：离线故障排查与团队 PR CI 配置治理门禁一致性校准（docs/17 + docs/18）

> **结论**：按真实读者链路串联 `docs/17-troubleshooting.md`（`diagnose.py`）与 `docs/18-team-adoption.md`（`check_team_ai_governance.py`）执行两个跨模块任务，修改前通过 **5/10**（用时 `2.984s`，暴露 5 处跨指引口径冲突与漏检），把 7 处原子修复写回两篇读者入口后通过 **10/10**（常规 `2.840s`、`python -O` `2.948s`，0 次返工）。
> **证据分层**：本记录属于**本地跨指引实测**（含对 `a1dbv-core` 仓库根目录的自举实跑与真实 `git worktree` 验证）；**未验证**真实 Claude Code / Codex / GitHub Actions 线上宿主实时拦截，**他仓采用数为 0**，**独立盲评状态：未评（`UNREVIEWED`）**。
> **不替代原则**：未新增合成检查器，所有改法直接写回两篇读者入口文档的嵌入式脚本并原样抽取复测。

---

## 1. 测试任务与读者入口

- **入口 A**：`docs/17-troubleshooting.md` §0 的离线配置排障脚本（`diagnose.py`），供开发者在遇到规则静默截断、Skill 丢失、权限异常或 `git worktree` 缺失本地配置时自检。
- **入口 B**：`docs/18-team-adoption.md` §4 的团队 PR CI 配置治理门禁（`check_team_ai_governance.py`），供团队在 PR 阶段拦截规则超预算、明文凭据与高危权限。

### 任务 1（主跨模块任务：排障与 CI 门禁口径对齐）

模拟团队先用 `docs/17` 定位故障，再接入 `docs/18` 防止同类配置缺陷回流：

1. **T1.1（`AGENTS.override.md` 覆盖语义一致性）**：根目录同时存在 20 KiB `AGENTS.md` 与 20 KiB `AGENTS.override.md`（Codex 同目录仅加载 `AGENTS.override.md`，实际为 `20,480 B <= 32 KiB`），验证两脚本不误报截断且字节数一致。
2. **T1.2（Claude Code `64 KB` YAML Frontmatter 门禁一致性）**：`.claude/skills/deploy/SKILL.md` 含 `68 KB` YAML frontmatter（`docs/18` 正文明确承诺拦截 Claude `64 KB` 头部拒载），验证两脚本均返回 `rc=1`。
3. **T1.3（高危 Shell 权限规则对齐）**：`.claude/settings.json` 同时含 `"Bash(git * main)"`（通配符前置绕过）、`"Bash(sudo *)"` 与裸 `"Bash"`，验证两脚本均检出全部 3 条并返回 `rc=1`。
4. **T1.4（损坏 `.mcp.json` 语法检查对齐）**：`.mcp.json` 含非法尾随逗号，验证 `docs/17` 与 `docs/18` 均检出 `invalid JSON` 并返回 `rc=1`。
5. **T1.5（嵌套 `AGENTS.md` 超 32 KiB 链 + `.vscode/mcp.json` 明文凭据）**：`packages/api/AGENTS.md` 与根目录 `AGENTS.md` 累计 `36,864 B`，同时 `.vscode/mcp.json` 含明文 `ghp_...` Token，验证预算超限与明文凭据联动拦截。
6. **T1.6（本仓真实目录自举对账）**：直接对 `a1dbv-core` 仓库根目录运行两脚本，验证两者对嵌套指令链字节数计算完全一致且无运行时崩溃。

### 任务 2（第二个真实任务：干净项目、CLI 帮助、坏输入与真实 `git worktree` 边界）

1. **T2.1（干净仓库双放行）**：合法 `AGENTS.md`、`CLAUDE.md`、`${GITHUB_TOKEN}` 占位符 `.mcp.json`、`Bash(pytest *)` 权限与合规 Skill，两脚本均返回 `rc=0`。
2. **T2.2（`--help` 与缺目录退出码）**：`--help` 在两脚本均返回 `rc=0`；不存在目录均返回 `rc=2`。
3. **T2.3（非法预算与损坏 `settings.json`）**：`docs/18` 传 `--max-codex-bytes 0` 返回 `rc=2`；损坏 `.claude/settings.json` 在两脚本均返回 `rc=1`。
4. **T2.4（真实 `git worktree` 本地配置遗漏边界）**：在临时真实 Git 仓库执行 `git worktree add`，仅主工作树存在 `.claude/settings.local.json`，验证 `docs/17` 提示 worktree 缺失本地配置（`rc=1`），而面向共享仓库的 `docs/18` 保持放行（`rc=0`）。

---

## 2. 修改前后实测对比

| 用例 | 修改前（Before） | 修改后（After 常规 / `python -O`） | 关键实测证据 |
| :--- | :--- | :--- | :--- |
| **T1.1** `AGENTS.override.md` 覆盖语义 | **FAIL**（`docs/17` 双算为 `40960 B`, `rc=1` 误报；`docs/18` 为 `20480 B`, `rc=0`） | **PASS** | 两者均计 `20480 B`，`rc=0` |
| **T1.2** `68 KB` Skill Frontmatter | **FAIL**（`docs/18` 漏检，`rc=0, errors=[]`） | **PASS** | 两者均拦截 `> 64 KB`，`rc=1` |
| **T1.3** 3 类高危 `Bash` allow 规则 | **FAIL**（`docs/17` 漏裸 `'Bash'`；`docs/18` 漏 `Bash(git * main)` 与 `Bash(sudo *)`） | **PASS** | 两者均检出全部 3 条，`rc=1` |
| **T1.4** 损坏 `.mcp.json` 语法 | **FAIL**（`docs/17` 静默忽略，`rc=0`） | **PASS** | 两者均报 `invalid JSON`，`rc=1` |
| **T1.5** 嵌套 `36 KiB` + `.vscode/mcp.json` 明文 | **PASS** | **PASS** | 两者均计 `36864 B` 且 `docs/18` 拦截 `GITHUB_TOKEN` |
| **T1.6** `a1dbv-core` 仓库自举对账 | **PASS** | **PASS** | 两者一致计 `61708 B`，无异常 |
| **T2.1** 干净仓库双放行 | **PASS** | **PASS** | 两者均返回 `rc=0` |
| **T2.2** `--help` 与缺目录退出码 | **FAIL**（`docs/17` 将 `--help` 当路径报 `rc=2`） | **PASS** | `--help` 均 `rc=0`，缺目录均 `rc=2` |
| **T2.3** 非法预算 + 坏 `settings.json` | **PASS** | **PASS** | 非法预算 `rc=2`，坏配置均 `rc=1` |
| **T2.4** 真实 `git worktree` 本地配置边界 | **PASS** | **PASS** | `docs/17` 报 `settings.local.json` 缺失（`rc=1`），`docs/18` 放行（`rc=0`） |
| **合计 / 耗时 / 返工** | **5/10** · `2.984s` | **10/10** · `2.840s`（`-O`: `2.948s`）· **0 次返工** | 两篇读者入口原样抽取复测全过 |

---

## 3. 写回读者入口的有效改法

1. **`docs/17-troubleshooting.md`（`diagnose.py`）**：
   - 修正同目录 `AGENTS.override.md` 优先覆盖 `AGENTS.md` 的计算逻辑，消除双算误报。
   - 扩展 `RISKY_UNBOUNDED_RE` 覆盖裸 `"Bash"` 规则；新增 `.mcp.json` 与 `.vscode/mcp.json` 的 JSON 语法与根对象校验。
   - 接入 `argparse` 与 UTF-8 `reconfigure`，修复 `--help` 误当目录路径报错与非 ASCII 终端编码隐患。
2. **`docs/18-team-adoption.md`（`check_team_ai_governance.py`）**：
   - 新增 `check_claude_frontmatter(root)`，实际落实正文承诺的 `.claude/`、`.agents/` 下 `64 KB` YAML frontmatter 门禁。
   - 将 `RISKY_BEFORE_ARG_RE`（`Bash(git * main)`）与 `Bash(sudo ...)` / `Bash(rm -rf ...)` 纳入 `check_claude_settings`，与 `docs/17` 权限规则完全对齐。

---

## 4. 适用边界与未验证声明

- **静态配置检查 vs 运行时宿主策略**：两套脚本均只做离线静态文件与 JSON/Frontmatter 检查，无法验证组织级 Managed Settings 下发、运行时环境变量注入后的真实展开结果，或第三方密钥扫描器（如 `gitleaks`）覆盖的任意代码文件泄露。
- **未验证范围**：未接入真实 Claude Code / Codex / GitHub Actions 线上运行环境做端到端拦截；外部第三方仓库实际采用数为 `0`；独立盲评尚未执行（`UNREVIEWED`）。

---

## 5. 追加实测：真实多模块仓库 `--exclude` 过滤与读者入口回链（2026-12-12）

在 `a1dbv-core` 仓库根目录直接自测上述两套脚本时，因归档夹具目录 `docs/collaboration/local-jobs/artifacts/` 下存在历史生成 `AGENTS.md`，两套脚本均触发 `rc=1`、`codex_bytes = 61708 B` 误报，而仓库真实活跃指令链最大仅 `19703 B`（`< 32768 B`）。本轮为两套脚本同步补齐可重复传入的 `--exclude <相对目录前缀>` 参数（含 Windows 反斜杠归一、目录段边界隔离与非法路径 `rc=2` 拒绝），并将 R166–R168 跨指引实测记录回链到 7 处实际读者入口（`docs/02`、`03`、`04`、`05`、`10`、`17`、`18`）。

| 检查项 | 修改前 | 修改后（正常 / `-O`） | 说明 |
|---|---:|---:|---|
| 真实仓自测 `--exclude docs/collaboration/local-jobs/artifacts` | FAIL (`rc=2`) | PASS (`rc=0`, `19703 B`) | 两套脚本字节数与退出码完全一致 |
| 真实仓无 `--exclude` 向后兼容 | PASS (`rc=1`, `61708 B`) | PASS (`rc=1`, `61708 B`) | 不传 `--exclude` 时保留原检出行为 |
| 排除夹具但保留真实子模块超限 | FAIL (`rc=2`) | PASS (`rc=1`, `35008 B`) | 排除 `fixtures` 不遮蔽 `packages/api/AGENTS.md` |
| Windows 反斜杠与尾斜杠归一 (`templates\sub\\`) | FAIL (`rc=2`) | PASS (`rc=0`, `200 B`) | 两套脚本一致 |
| 多 `--exclude` + `.claude/skills` frontmatter 过滤 | FAIL (`rc=2`) | PASS (`rc=0`) | 同时排除 `AGENTS.md` 与 `> 64 KB` frontmatter 夹具 |
| 7 处读者入口回链完整性 | FAIL (缺 7/7) | PASS (7/7) | `docs/02, 03, 04, 05, 10, 17, 18` 全部可直达实测记录 |
| 非法 `--exclude`（`../escape`、`/etc`、`C:\Windows`、`""`、`.`） | `rc=2`* | PASS (`rc=2`) | *修改前仅因参数未识别报错；修改后由 `_normalize_excludes` 显式校验 |
| 目录段边界防子串误伤（`templates` vs `templates_real`） | FAIL (`rc=2`) | PASS (`rc=1`, `36008 B`) | 排除 `templates` 不会误跳过 `templates_real/` |

- **实测汇总**：修改前 `4/10`（`1.684s`，其中 3 项非法参数用例仅因 `unrecognized arguments: --exclude` 退出 `2`）→ 修改后 `10/10`（正常 `2.098s` / `python -O` `2.118s`，返工 `0` 次）。
- **边界口径**：`--exclude` 仅支持仓库内相对目录前缀（不支持 glob 通配符或符号链接跨仓解析）；仍属本地离线实测，线上宿主运行未验证，他仓采用 `0`，独立盲评未评（`UNREVIEWED`）。
