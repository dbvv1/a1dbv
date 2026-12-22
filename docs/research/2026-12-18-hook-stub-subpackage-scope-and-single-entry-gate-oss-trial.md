# Windows Store `python3` 占位桩回退、Monorepo 子包写域归一化、绝对 `git-dir` 收据交接与单入口门禁五仓实测（2026-12-18）

- **结论**：按读者实际路径跨五座外部公开仓库（`sveltejs/svelte@10fdca7`、`xyflow/xyflow@a50bf03`、`bottlepy/bottle@4bf4816`、`oil-oil/oil-ui@6abfc51` 及独立第二复用仓 `floating-ui/floating-ui@c3042f1`）串联 `protect-paths.sh`、Unity／Unreal 模板覆盖配方、`export-ai-config.sh`、`docs/06` `guard_paths.py`、`docs/08` 四步交接命令、`docs/00` 单入口门禁与 `docs/24` 就绪度体检，并对接未修改的下游核验器（`stop_verify.py`、`docs/21` `verify_receipt.py`、`docs/09` `triage_diff.py`、`scripts/check_public.py`），**修改前 32 项端到端检查仅过 `0/32`（主验证 `0/24`、独立复用仓 `0/8`）；根层修复后达 `32/32` 全通（主验证 `24/24`、独立复用仓 `8/8`），本仓 15 套离线 Python 单测与 3 套离线实验套件亦全部通过**。
- **实测环境**：Windows 11 + Git Bash（`git 2.56.0.windows.1`）+ CPython `3.13.5` + Node.js `v22`；五座目标仓均在临时隔离 `git worktree` 或独立本地克隆副本运行，零修改上游仓库源码。
- **证据分层与未验证边界**：**本仓样板自测 15 套（全绿）+ 3 套离线实验夹具（`57/57`）、他仓做过 5 仓（`32/32` 端到端重放）、他仓采用 = 0、独立盲评 = 未评（`UNREVIEWED`，评审后端处于 429 冷却）**；本机未装 `jq`（`jq` 解析分支标 `未运行`）、浅克隆冻结对象套件 `test_absorption_batch` 与游戏引擎 POSIX 模拟套件 `test_engine_test_runners` 标 `未运行`；在线多客户端实时对话与 macOS APFS 大小写行为标 `未验证`。

## 1. 修改前跨模块读者失败基线（`0/32`）

1. **D1 — `protect-paths.sh`／`export-ai-config.sh` 遇 Windows Store `python3` 占位桩失效、POSIX 路径误开 `nocasematch` 及领域模板丢基线（`P01`–`P08`、`R01`–`R04`）**：
   - Windows 默认 `PATH` 常见 `WindowsApps/python3` 空壳应用执行别名（无参数提示商店安装并以 `exit 49` 或 `exit 9009` 退出），排在真实 `python.exe` 之前：`protect-paths.sh` 仅用 `command -v python3` 即锁定 `parser=python3`，导致退出 `1` 且无 JSON 输出（在客户端默认 `onFailure: continue` 下放行 `.env` 与 `.claude/hooks/*`）；`scripts/export-ai-config.sh` 直接以退出码 `49` 崩溃，违反缺失依赖返回 `2` 的契约。
   - `protect-paths.sh` 在 `OSTYPE=msys*|cygwin*` 下无条件执行 `shopt -s nocasematch`，导致容器／POSIX 挂载路径（如 `CLAUDE_PROJECT_DIR=/project`）错误折叠 `/Project/dist/a.js` 与 `/project/Dist/a.js`（`test_protect_drive_case.py` 失败 6 项）。
   - `domains/game-dev/{unity,unreal}/templates/.claude/protected-paths.txt` 缺少通用模板新增的 34 条控制面与 Monorepo 子包保护规则，执行 `README.md` 空项目配方后覆盖 `.claude/protected-paths.txt`，导致 `.claude/hooks/*`、`.mcp.json`、`packages/*/.env` 静默放行（`test_template_overlay.py` 失败 8 项）。
2. **D2 — `docs/06` `guard_paths.py` Monorepo 子包写域错位与 `docs/08` 相对 `--git-dir` 收据错仓（`P09`–`P16`、`R05`–`R06`）**：
   - 当读者在子包目录（如 `svelte/packages/svelte`、`xyflow/packages/system`、`oil-ui/skills/oil-motion-effect`、`floating-ui/packages/core`）设置 `GUARD_ALLOWED_WRITE_PREFIXES="src/,tests/"` 时，`guard_paths.py` 将候选文件解析为仓根相对路径 `packages/svelte/src/utils.js`，却拿未归一化的 `src` 比对，误拦合法写入（`rc=2`）；在 `oil-ui/skills/oil-motion-effect` 与仓根同时存在 `scripts/` 时，旧逻辑既误拦子包自身 `scripts/helper.mjs`（`rc=2`），又反过来放行越界修改仓根 `../../scripts/root_only.mjs`（`rc=0`）。
   - `docs/08-multi-agent.md` L337 使用 `git -C "$WT_DIR" rev-parse --git-dir`：当 `$WT_DIR` 是独立克隆（`.git` 为目录）或子包目录时返回相对路径 `.git`，使 `stop_verify.py` 将收据写入目标仓 `.git/handoff_receipt.json`，而协调器目录下的 `docs/21` `verify_receipt.py --receipt "$RECEIPT"` 去协调器自身 `.git/` 读取，触发缺失或 `stale_head_sha`/`stale_tree_sha` 报错。
3. **D3 — `docs/00` 单入口门禁子包缓存／零测漏检／硬依赖 `diff-cover` 与 `docs/24` Setext `=======` 假冲突（`P17`–`P24`、`R07`–`R08`）**：
   - `docs/00-state-of-ai-coding.md` L76–86 未锚定 `--show-toplevel`，未排除 `.svelte-kit`/` .turbo`/`.next`/`.cache`，漏检 Vitest `No test files found`、`| 1 todo` 及 `node --test` `# tests 0`/`# todo 1`，且无条件调用 `diff-cover coverage.xml --compare-branch=origin/main` 在无 `coverage.xml` 或未装 `diff-cover` 的 JS/TS 与标准库工程直接报 `exit 127`。
   - `docs/24-community-workflows.md` L485 正则 `^(<<<<<<< |=======$|>>>>>>> )`（以及 `docs/00` 对 `.md`/`.rst` 的 `git diff --cached --check`）把未跟踪 `NOTES.md`/`CHANGELOG.md`/`ADR.md`/`DESIGN.md` 中合法的 CommonMark Setext 一级标题下划线 `=======` 误判为合并冲突标记（`rc=1`/`rc=2`）。

## 2. 根层修复要点

- **零额外健康子进程开销的 Windows Store `python3` 退避与 POSIX／NTFS 大小写分界**：
  - `templates/generic/.claude/hooks/protect-paths.sh`（同步至 Unity／Unreal 模板副本）：先用零子进程检查跳过 0 字节 `WindowsApps/python3*` 占位文件；若非标准路径的 `python3` 桩在 `json_paths` 首次调用返回 `49`/`9009` 且无输出，则在主 Shell 切换 `parser=python` 重试一次（健康 `python3` 仍严格保持未命中 1 次、命中 2 次调用，不破坏 `test_input_parser_called_once`）；仅当 `OSTYPE` 为 `msys*|cygwin*` **且**规范化项目根为盘符 `[A-Z]:/*` 或 UNC `//*/*` 时开启 `shopt -s nocasematch`，保证 POSIX `/project` 路径始终大小写敏感。
  - `domains/game-dev/{unity,unreal}/templates/.claude/protected-paths.txt`：完整同步 `templates/generic` 的 44 条控制面与多包基线规则前缀，保留领域增量在后。
  - `scripts/export-ai-config.sh`：按序探测真正可运行 Python 3 的 `python3` / `python`，全缺失时稳定返回退出码 `2`。
- **子包优先且兼容协调器派发的 `GUARD_ALLOWED_WRITE_PREFIXES` 归一化与绝对 `--git-dir`**：
  - `docs/06-hooks-and-guardrails.md`（`guard_paths.py`）：新增 `_normalize_allowed_prefixes`，阻断含 `..` 的越界前缀（`rc=2`）；在 `cwd` 位于子包时优先绑定 `./` 及子包内已存在目录（消除同名仓根目录串域漏洞）与子包新建目录，同时保留协调器传入的显式仓根前缀（如 `packages/react/src/`）。
  - `docs/08-multi-agent.md` L337：改为 `git -C "$WT_DIR" rev-parse --path-format=absolute --git-dir`，在 linked worktree、独立克隆与子包路径下均生成唯一绝对收据路径。
- **跨生态单入口门禁与 Setext 标题冲突消歧**：
  - `docs/00-state-of-ai-coding.md` L74–96：锚定 `--show-toplevel` 并排除构建缓存目录；扩展零测／跳测正则覆盖 Vitest `No test files found`/`todo` 与 `node --test` `# tests 0`/`# skipped`/`# todo`；对 `.md`/`.rst` 仅在真含 `^(<{7}|\|{7}|>{7})` 时判冲突标记（保留尾随空白拦截）；仅当存在 `coverage.xml` 或显式设置 `REQUIRE_DIFF_COVER=1` 时强制执行 `diff-cover`（缺 `origin/main` 自动回退 `HEAD`）。
  - `docs/24-community-workflows.md` L485：以 `grep -Iq .` 跳过二进制文件，仅匹配真实冲突定界符 `^(<{7}( |$)|\|{7}( |$)|>{7}( |$))`，不再误杀独立 Setext `=======` 标题下划线。

## 3. 五座公开仓 32 项端到端对照汇总（`0/32` → `32/32`）

| 缺陷簇 | 编号范围 | 目标仓与测试链路 | 修改前 | 修改后 |
|---|---|---|---:|---:|
| **D1. Hook／导出脚本占位桩退避、大小写分界与领域模板基线** | `P01`–`P08` | `bottle@4bf4816`、`xyflow@a50bf03`、Unity／Unreal 空目录配方 → `protect-paths.sh`、`export-ai-config.sh` → `check_public.py` | `0/8` | `8/8` |
| **D2. Monorepo 子包 `guard_paths` 写域与 `08→06→21→09` 独立克隆交接** | `P09`–`P16` | `svelte@10fdca7`（`packages/svelte`）、`xyflow@a50bf03`（`packages/system`）、`oil-ui@6abfc51`（`skills/oil-motion-effect` + 独立克隆）、`bottle@4bf4816`（独立克隆 + 篡改负例） | `0/8` | `8/8` |
| **D3. `00` 单入口门禁防伪绿／缓存隔离与 `24` Setext 消歧及六步全链** | `P17`–`P24` | `svelte@10fdca7`、`oil-ui@6abfc51`、`bottle@4bf4816`、`xyflow@a50bf03`（`24 → 00 → 06 → 21` 与六步读者全链） | `0/8` | `8/8` |
| **独立第二复用仓（零针对性特判）** | `R01`–`R08` | `floating-ui@c3042f1`（`packages/core`、`packages/dom` 及独立克隆复跑 D1–D3 全套） | `0/8` | `8/8` |
| **合计** | **`32` 项** | **5 座开源仓 + 2 套领域模板空项目配方** | **`0/32`** | **`32/32`** |

## 4. 适用边界与二次复用说明

- **适用谁**：在 Windows（含 Microsoft Store 应用执行别名环境）、Linux 或混合容器路径下使用本仓路径 Hook、配置脱敏导出、多 Agent 子包 Worktree 交接及单入口门禁的 Python／Node／Monorepo 项目。
- **何时不适用**：`protect-paths.sh` 与 `guard_paths.py` 仅校验编辑工具载荷，不替代 OS 沙箱对任意 Shell 子进程的隔离；若团队要求每次提交强制跑差分覆盖率，应在 CI 显式设置 `REQUIRE_DIFF_COVER=1` 并产出 `coverage.xml`，避免因未生成覆盖率文件而静默跳过覆盖率阈值。
