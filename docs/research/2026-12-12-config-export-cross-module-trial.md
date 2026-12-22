# 个人 AI 配置导出跨模块实测：ai-config/README.md → export-ai-config.sh（2026-12-12）

**结论：按 `CLAUDE.md` 与 `ai-config/README.md` 在原生 Windows Git Bash 走完两项跨模块导出任务（10 项场景），改前暴露 5 处真实失败（Windows 反斜杠/JSON 转义/WSL UNC 本机路径静默漏检、UTF-8 BOM `settings.json` 解析失败、8.3 短路径绕过源/输出目录重叠防护），修复 `scripts/export_ai_config.py` 并补齐 `tests/test_config_export.py` 后全部 10/10 通过且离线回归 28/28 通过。**
本实测为本仓独立临时目录与样板实跑，**未接触真实个人 `~/.claude` 目录，他仓采用 = 0，独立盲评状态：未评**。

## 1. 实测入口与任务设计

- **文档入口**：`CLAUDE.md`（安全边界要求导出必经 `scripts/export-ai-config.sh`）→ `ai-config/README.md`（两步导出契约与白名单）→ `scripts/export-ai-config.sh` + `scripts/export_ai_config.py` + `templates/generic/`。
- **执行环境**：原生 Windows Git Bash + Python 3（离线临时隔离目录，未修改全局配置或个人目录）。
- **任务 A（主任务，6 项）**：按 `ai-config/README.md` 的 `mktemp -d` + `pwd -P` + `--source` 命令走通暂存，并检验 Windows/WSL 常见本机路径形态是否被拦截且不回显路径值。
- **任务 B（第二边界任务，4 项）**：验证 Windows PowerShell/Notepad 常见的 UTF-8 BOM + CRLF `settings.json`、本仓 `templates/generic/` 清洁模板导出、多工具（`claude` + `codex` + `gemini`）`stage` → `promote` 闭环，以及 Windows 8.3 短路径与长路径重叠防护。

## 2. 改前 vs 改后实测对照

| 编号 | 场景 | 改前结果 | 改后结果 | 根因与改法 |
|---|---|---|---|---|
| A1 | `ai-config/README.md` 原文 Git Bash `mktemp -d` + `pwd -P` + MSYS 路径 | PASS (`rc=0`) | PASS (`rc=0`) | 基线可用 |
| A2 | Windows 反斜杠路径 `C:\Users\example\work\app` | FAIL (`rc=0`，静默写入暂存目录) | PASS (`rc=1`，拦截且无路径回显) | `PATTERNS["local-path"]` 补 `[A-Za-z]:\\{1,2}(?i:Users)\\{1,2}[^\s"'`]+` |
| A3 | Windows 正斜杠路径 `C:/Users/example/work/app` | PASS (`rc=1`) | PASS (`rc=1`) | 既有 `/Users/` 命中 |
| A4 | Git Bash 盘符路径 `/c/Users/example/work/app` | PASS (`rc=1`) | PASS (`rc=1`) | 既有 `/Users/` 命中 |
| A5 | WSL UNC 路径 `\\wsl.localhost\Ubuntu\home\example\repo` | FAIL (`rc=0`，静默漏出) | PASS (`rc=1`，拦截且无路径回显) | `PATTERNS["local-path"]` 补 `\\{2,4}(?i:wsl\.localhost\|wsl\$)\\{1,2}[^\s"'`]+` |
| A6 | JSON 双反斜杠转义 `C:\\Users\\example\\work` | FAIL (`rc=0`，静默漏出) | PASS (`rc=1`，拦截且无路径回显) | 同 A2 规则覆盖 `\\{1,2}` |
| B1 | Windows UTF-8 BOM + CRLF `claude/settings.json` | FAIL (`rc=1`，通用解析错误) | PASS (`rc=0`，输出无 BOM 规范 JSON) | `filter_settings()` 解析前剥离单个前导 `\ufeff`，`promote` 仍校验规范一致 |
| B2 | 导出本仓 `templates/generic/` 清洁文件（含 `protect-paths.sh`） | PASS (`rc=0`) | PASS (`rc=0`) | 确认新正则零误报 |
| B3 | 三工具（claude + codex + gemini）`stage` → `promote` 闭环 | PASS (`rc=0`) | PASS (`rc=0`) | 清单哈希与提升闭环正常 |
| B4 | Windows 8.3 短路径 `--source` 与长路径子目录 `--output` 重叠 | FAIL (`rc=0`，写入源目录内部) | PASS (`rc=1`，拒绝写入) | `path_checked()` 在逐级符号链接/联接点检查后 `.resolve()` 归一化 |

## 3. 返工、用时与门禁回归

- **改前实测**：5/10 通过，耗时 11.409s；**改后实测**：10/10 通过，0 漏出、0 误报（并确认 `/users/42` REST API 路径不误报）。
- **回写落点**：`scripts/export_ai_config.py`、`tests/test_config_export.py`（新增 3 项回归，共 28 项）、`ai-config/README.md`。
- **仓库离线门禁**：`tests/test_config_export.py`（普通与 `-O` 模式 28/28 通过）、`scripts/check_repo.py`、`scripts/check_public.py`、`tests/test_check_repo.py`（普通与 `-O` 模式）全通过。

## 4. 适用边界与未覆盖项

- **已覆盖**：原生 Windows Git Bash + Python 3 下的隔离目录导出、Windows/WSL 本机路径拦截、UTF-8 BOM `settings.json` 规范化、8.3 短路径重叠防护与离线单测回归。
- **未覆盖**：真实个人 `~/.claude` / `~/.codex` / `~/.gemini` 目录导出、macOS/Linux 宿主实跑、公司内网域名/非标准盘符目录识别（仍必须人工逐文件审阅）、他仓实际采用（当前为 0）与独立盲评（未评）。
