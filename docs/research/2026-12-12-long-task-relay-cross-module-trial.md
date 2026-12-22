# 长任务与薄中转校验跨模块实测：templates/long-task/README.md → validate_task.py & validate_relay.py（2026-12-12）

**结论：按 `templates/long-task/README.md` 在原生 Windows 走完长任务验收（`validate_task.py`）与薄中转包校验（`validate_relay.py`）两项跨模块读者任务（8 项场景），改前暴露 5 处真实失败（UTF-8 BOM JSON 令两脚本均报 `invalid_input`、Windows NTFS 目录联接点 `mklink /J` 绕过 `is_symlink()` 令 `--input-root` 与树内联接点均以退出码 `0` 放行），修复并补齐两套既有单测后改后 8/8 通过。**
本实测为本仓独立临时目录与合成夹具实跑，**未调用外部模型或真实远端派发，他仓采用 = 0，独立盲评状态：未评**。

## 1. 实测入口与任务设计

- **文档入口**：`docs/decisions/long-tasks.md` → `templates/long-task/README.md` → `scripts/validate_task.py` + `scripts/validate_relay.py` + `templates/long-task/fixtures/`。
- **执行环境**：原生 Windows（Python 3.13 + Git Bash，离线临时隔离目录）。
- **任务 A（主任务，4 项）**：照 `templates/long-task/README.md` 跑通 `validate_task.py` 与 `validate_relay.py` 原文快速试跑命令，并检验 Windows PowerShell/Notepad 常见的 UTF-8 BOM + CRLF `spec`/`report` 是否正常区分 `complete`（退出 0）与 `incomplete`（退出 1）。
- **任务 B（第二边界任务，4 项）**：检验 `validate_relay.py` 处理 UTF-8 BOM 任务包/回执时是否保留 `--task-sha256` 原始字节锚点、是否拒绝无需管理员权限即可创建的 Windows NTFS 目录联接点（作为 `--input-root` 根或树内子目录），以及 8.3 短路径与长路径嵌套根拒绝。

## 2. 改前 vs 改后实测对照

| 编号 | 场景 | 改前结果 | 改后结果 | 根因与改法 |
|---|---|---|---|---|
| A1 | `validate_task.py` 原文正反例（`passing` / `false-complete`） | PASS (`rc=0/1`) | PASS (`rc=0/1`) | 基线可用 |
| A2 | `validate_relay.py` 原文 Git Bash `dispatch-check` + `return-check --arm baseline` | PASS (`rc=0`) | PASS (`rc=0`) | 基线可用 |
| A3 | `validate_task.py` 读取 Windows UTF-8 BOM + CRLF 正例 | FAIL (`rc=2`，`invalid_input`) | PASS (`rc=0`，`complete`) | `read_json()` 改用 `encoding="utf-8-sig"` |
| A4 | `validate_task.py` 读取 UTF-8 BOM 反例（`false-complete`） | FAIL (`rc=2`，误判格式无效) | PASS (`rc=1`，准确报 `incomplete`) | 同 A3，恢复区分格式错误与验收未过 |
| B1 | `validate_relay.py` 读取 UTF-8 BOM 任务包与回执（保留原始字节 SHA-256 锚点） | FAIL (`rc=2`) | PASS (`rc=0`) | `decode_record()` 改用 `utf-8-sig`，`digest(data)` 仍校验原始字节 |
| B2 | `validate_relay.py` Windows NTFS 目录联接点（`mklink /J`）作为 `--input-root` | FAIL (`rc=0`，安全绕过) | PASS (`rc=2`，拒绝) | `root_at()` 新增 `os.path.isjunction` 校验 |
| B3 | `validate_relay.py` 树内 NTFS 目录联接点指向同树子目录 | FAIL (`rc=0`，安全绕过) | PASS (`rc=2`，拒绝) | `snapshot()` 新增 `is_link_or_junction()` 拦截 |
| B4 | `validate_relay.py` Windows 8.3 短路径与长路径嵌套 `--input-root` / `--output-root` | PASS (`rc=2`) | PASS (`rc=2`) | `root_at()` 既有 `.resolve(strict=True)` 生效 |

## 3. 返工、用时与门禁回归

- **改前实测**：3/8 通过，耗时 2.637s；**改后实测**：8/8 通过。
- **回写落点**：`scripts/validate_task.py`、`scripts/validate_relay.py`、`tests/test_validate_task.py`（+1 项回归）、`tests/test_validate_relay.py`（+2 项回归）、`templates/long-task/README.md`。
- **仓库离线门禁**：`tests/test_validate_task.py`（普通与 `-O`）、`tests/test_validate_relay.py`（普通与 `-O`，Windows 显式跳过 `os.mkfifo` 1 项）、`scripts/check_repo.py`、`scripts/check_public.py`、`tests/test_check_repo.py`（普通与 `-O`）全通过。

## 4. 适用边界与未覆盖项

- **已覆盖**：原生 Windows 下 `validate_task.py` 与 `validate_relay.py` 的 UTF-8 BOM 兼容、原始字节 `--task-sha256` 锚定、NTFS 目录联接点根/树内拦截及既有离线回归。
- **未覆盖**：POSIX `os.mkfifo` 特殊文件分支（Windows 显式跳过）、真实跨会话模型派发与真实远端消费验收、他仓实际采用（当前为 0）与独立盲评（未评）。
