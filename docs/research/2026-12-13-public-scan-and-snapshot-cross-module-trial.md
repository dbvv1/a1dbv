# 公开扫描与执行快照入口跨模块实测（2026-12-13）

**结论**：在原生 Windows（Python 3.13 + Git for Windows）沿 `AGENTS.md` L61–65、`docs/collaboration/operations.md` L11 与 `docs/decisions/verification.md` 实测 `scripts/check_public.py` 与 `scripts/check_execution_snapshot.py` 时，修改前仅 **2/10** 通过（4.992s），暴露 4 类真实失效：Windows 正斜线盘符家目录与 WSL UNC 路径漏扫、PowerShell UTF-16LE/UTF-8 BOM 文件在工作树模式下与 `--staged` 行为分裂、无特权 NTFS 目录联接点（`mklink /J`）绕过 `symlink_parent` 及外部白名单伪造，以及快照检查器遇到 UTF-8 BOM 报 `exit 2`。
**改法与结果**：在 `scripts/check_public.py` 补全正斜线/WSL UNC 路径正则、统一工作树与 `--staged` 的 `decode_object_text` / `utf-8-sig` 解码并加入 `os.path.isjunction()` 守卫，在 `scripts/check_execution_snapshot.py` 改用 `utf-8-sig`，同时补充回归测试并回写 [`docs/decisions/verification.md`](../decisions/verification.md) 后，同套 10 项跨模块实测提升至 **10/10**（4.559s），且全仓 1,803 个已跟踪文件扫描保持 **0 误报**。
**诚实边界**：本轮仅覆盖本地隔离临时仓库与本仓回归套件，**未验证**外部团队 CI/生产仓库长期采用（外部采纳数 = 0）或非 UTF-8 传统编码（如 GBK/Shift-JIS）文件的秘密扫描，独立第三方盲审状态为**未评（UNREVIEWED）**。

## 1. 跨模块实测入口

- **主任务（公开仓库发布前扫描）**：`AGENTS.md` L61–65 → `docs/collaboration/operations.md` L11 → `scripts/check_public.py`（默认工作树模式与 `--staged` 固定索引模式对照），在隔离临时 Git 仓库覆盖 8 项场景（正斜线 Windows 家目录、WSL `wsl.localhost`/`wsl$` 及 JSON 转义 UNC 路径、安全占位符防误报、PowerShell UTF-16LE BOM、UTF-8 BOM 白名单、NTFS 目录联接点遍历与 `scripts/` 白名单伪造）。
- **第二边界任务（执行快照检查）**：`scripts/check_execution_snapshot.py` 覆盖 2 项场景（Windows PowerShell/Notepad 落盘的 UTF-8 BOM 合法快照与畸形 BOM JSON 失败退出 `2`）。

## 2. 修改前 vs 修改后实测对照

| 用例 | 任务 | 修改前（4.992s） | 修改后（4.559s） | 根因与修复 |
|---|---|---|---|---|
| Windows 正斜线家目录（无尾斜线） | Task 1 | **FAIL**（工作树/`--staged` 均 `rc=0` 漏扫） | **PASS**（均 `rc=1`） | 补齐 `[A-Za-z]:(?:/|\\{1,2})Users(?:/|\\{1,2})...` |
| WSL `wsl.localhost` UNC 路径 | Task 1 | **FAIL**（均 `rc=0` 漏扫） | **PASS**（均 `rc=1`） | 新增 `wsl(?:\.localhost|\$)` 反斜线与 JSON 转义匹配 |
| WSL `wsl$` 与 JSON 转义 UNC | Task 1 | **FAIL**（0 命中） | **PASS**（2 命中） | 同上，复核 `SAFE_HOME_NAMES` 末段豁免 |
| 安全占位符与 REST `/users/profile` | Task 1 | PASS（0 误报） | **PASS**（0 误报） | 保持既有白名单与零误报不变量 |
| PowerShell UTF-16LE BOM 含凭据 | Task 1 | **FAIL**（工作树 `checked_files=0` 静默放行，`--staged` 拦截） | **PASS**（双模式一致 `rc=1`） | 工作树模式复用 `decode_object_text(path.read_bytes())` |
| UTF-8 BOM 白名单与跟踪文件 | Task 1 | **FAIL**（工作树因 `\ufeff` 失配误报，`--staged` 通过） | **PASS**（双模式一致 `rc=0`） | `load_allow()` 改用 `utf-8-sig` 与 `--staged` 对齐 |
| NTFS 目录联接点遍历仓外目录 | Task 1 | **FAIL**（越界读取仓外凭据，未报 `symlink-parent`） | **PASS**（报 `symlink-parent`，不读仓外） | `symlink_parent()` 增加 `os.path.isjunction()` |
| NTFS 联接点伪造 `scripts/` 白名单 | Task 1 | **FAIL**（信任仓外白名单，`rc=0` 绕过） | **PASS**（拒绝联接点白名单，`rc=1`） | `load_allow()` 同步检查 `is_link_or_junction()` |
| UTF-8 BOM 合法执行快照 | Task 2 | **FAIL**（`rc=2` `Unexpected UTF-8 BOM`） | **PASS**（`rc=0`） | `check_execution_snapshot.py` 改用 `utf-8-sig` |
| UTF-8 BOM 畸形 JSON 快照 | Task 2 | PASS（`rc=2`） | **PASS**（`rc=2`） | 保留严格失败退出码 `2` |

## 3. 证据分层与未验证边界

- **本仓离线/隔离实测（已验证）**：修改前后 10 项对照（`2/10` → `10/10`）、`tests/test_check_public.py`（普通与 `python -O`）、`tests/test_execution_snapshot.py`（普通与 `python -O`）、`scripts/check_repo.py`、`scripts/check_public.py` 全仓 1,803 文件 0 发现、`tests/test_check_repo.py`（普通与 `python -O`）及 `git diff --check`。
- **真实外部采用（0）**：尚未在独立外部仓库或托管 CI 中实装采纳。
- **未验证**：无 BOM 的非 UTF-8 传统编码（GBK/Shift-JIS 等）凭据扫描、真实 GitHub Actions/hosted CI 运行、以及独立第三方模型盲评（**未评**）。
