# 仓库检查器与 Git 对象交付入口跨模块实测（2026-12-13）

**结论**：在原生 Windows（Python 3.13 + Git for Windows）沿 `docs/collaboration/LONG-TERM-PLAN.md` L56、`docs/decisions/verification.md` L28 与 `templates/generic/git-object-delivery.md` 实测 `scripts/check_repo.py` 与 `scripts/prepare_git_delivery.py` 时，修改前 **5/8** 通过（2.327s），暴露 `scripts/check_repo.py` 3 处真实失效：`urlsplit()` 将 Windows 盘符链接（`C:/...`、`D:\...`）误当外部 URL scheme 静默跳过、UTF-8 BOM `.json`/`.toml` 配置被误判语法错误，以及无特权 NTFS 目录联接点（`mklink /J`）被 `rglob("*")` 越界遍历；第二边界任务 `scripts/prepare_git_delivery.py` 2/2 通过。
**改法与结果**：在 `scripts/check_repo.py` 前置拦截 Windows 盘符绝对链接、改用 `utf-8-sig` 解码并加入 `os.path.isjunction()` 联接点守卫，同时在 `tests/test_check_repo.py` 新增 3 项回归（17 → 20 项）并回写 [`docs/decisions/verification.md`](../decisions/verification.md) 后，8 项跨模块实测升至 **8/8**，全仓 1,278 文件 `check_repo.py` **0 错误**、`check_public.py` 1,803 文件 **0 发现**。
**诚实边界**：本轮仅覆盖本地隔离临时目录、本仓回归与离线 Git 对象清单实测，**未验证**远端 GitHub Trees API 真实上传、外部团队仓库采纳（外部采纳数 = 0）及独立第三方盲审（**未评 / UNREVIEWED**）。

## 1. 跨模块实测入口与对照结果

- **主任务（仓库链接与配置检查）**：`docs/collaboration/LONG-TERM-PLAN.md` L56 → `docs/decisions/verification.md` L28 → `scripts/check_repo.py`。
- **第二边界任务（固定 Git 对象交付备料）**：`templates/generic/git-object-delivery.md` → `scripts/prepare_git_delivery.py`（含 `git cat-file blob` + `git hash-object --no-filters` 原始字节回算与非法 ref `exit 2` 零半份 JSON 契约）。

| 用例 | 任务 | 修改前（2.327s） | 修改后 | 根因与修复 |
|---|---|---|---|---|
| 含 Windows 非法字符链接（`foo\|bar.md`、`a*b.md`） | Task 1 | PASS | **PASS** | Python 3.13 已返回 missing，额外收窄 `(ValueError, OSError)` 兜底 |
| Windows 盘符链接（`C:/...`、`D:\...`） | Task 1 | **FAIL**（0 报错，被 `urlsplit` 当 scheme 跳过） | **PASS**（2 处 `link escapes repository`） | 前置 `^[A-Za-z]:[/\\]` 拦截，不误伤 `https:`/`mailto:` |
| UTF-8 BOM 合法 `.json`/`.toml`/`.md` | Task 1 | **FAIL**（BOM 触发 JSON/TOML 语法报错） | **PASS**（3 文件 0 错） | `path.read_text(encoding="utf-8-sig")` |
| NTFS 目录联接点（`mklink /J`）指向仓外 | Task 1 | **FAIL**（越界扫描仓外坏文件） | **PASS**（仅检仓内 1 文件，0 错） | 新增 `is_link_or_junction` + `has_link_parent` 拦截 |
| UTF-8 BOM 畸形 JSON/TOML | Task 1 | PASS | **PASS**（2 错 `exit 1`） | 保留严格语法报错 |
| 固定提交清单 + `cat-file`/`hash-object` 回算 | Task 2 | PASS | **PASS** | 原生 Windows 含中文路径与二进制回算通过 |
| 非法 ref 备料失败契约 | Task 2 | PASS | **PASS** | `exit 2` 且 stdout 为空，无半份 JSON |
| 合法外部 scheme 与页内锚点 | Task 1 | PASS | **PASS** | `https`/`mailto`/`#heading` 零误报 |

## 2. 证据分层与未验证边界

- **本仓离线/隔离实测（已验证）**：修改前后 8 项对照（`5/8` → `8/8`）、`tests/test_check_repo.py`（普通与 `python -O` 20/20）、`tests/test_prepare_git_delivery.py`（普通与 `python -O`）、`tests/test_template_portability.py`（5/5 ×2）、`scripts/check_repo.py`（1,278/0）、`scripts/check_public.py`（1,803/0）与 `git diff --check`。
- **外部仓库采用（0）**：尚未有独立外部仓库采用本轮改动。
- **未验证**：真实远端 GitHub Trees API 写入、托管 POSIX CI 与独立第三方模型盲评（**未评**）。
