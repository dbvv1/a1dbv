# `verification.md` 旧败新过脚本与跨版本 `ls-tree`/`grep` 原生 Windows 跨仓实测

> **结论**：原样提取 [verification.md](../decisions/verification.md) 两段读者命令在原生 Windows（Git `2.56.0.windows.1`、Git Bash、PowerShell 5.1）跨 `pallets/click` 与 `ai/nanoid` 实测，暴露三类真实静默失真：① `git ls-tree -r --name-only "$tree" -- <scope>` 在子目录执行时静默返回 **0 个文件且退出 `0`**（同时对中文文件名做八进制转义），而同段 `git grep` 因 `:(top,glob)` 仍命中并输出相对路径；② 旧败新过脚本的 `(...) || [ "$rev" = "$old" ]` 在旧版**意外通过（`rc=0`）**时静默退出 `0` 形成假证明，并把解释器缺失（`rc=127`）吞成“旧版失败”；③ Bash 语法在 PowerShell 5.1 直接退出 `1`。
> **修复**：已将 `--full-tree`、`--full-name`、`-c core.quotepath=false`、PowerShell 5.1 对等入口，以及 `git cat-file -e` + `trap` 清理 + `old_rc` 硬拒绝（拒 `0/126/127/49`）写回 `docs/decisions/verification.md`，并在两座跨生态公开仓复验全过。
> **验证口径**：本记录属于**外部公开仓隔离副本实测**（零新增合成检查器）；**他仓采用 = 0**；**独立盲评 = 未评（`UNREVIEWED`）**。

## 1. 环境与受测对象

- **日期与环境**：2026-12-12，原生 Windows，Git `2.56.0.windows.1`，Git Bash，Windows PowerShell 5.1，Python `3.13.5`，Node.js `v22.23.2`。
- **实际读者入口**：[docs/decisions/verification.md](../decisions/verification.md)（L62–79 旧败新过单回归脚本；L87–91 跨版本 `git ls-tree` + `git grep` 清单核查）。
- **两座跨生态外部公开仓**（独立浅克隆至系统临时目录，零污染本仓）：
  1. **主仓（Python）**：`pallets/click`（基线 `656c391b60`，测试根目录与子目录 `src/click/`，含临时本地提交的非 ASCII 探针 `src/click/中文_probe.py` 与旧/新单回归对照提交）。
  2. **边界仓（JavaScript / Node）**：`ai/nanoid`（基线 `ca08cb09b1`，测试根目录与子目录 `test/`，含临时本地提交的非 ASCII 探针 `test/中文_probe.js` 与 `node --test` 旧/新单回归对照提交）。

## 2. 实测一：跨版本 `git ls-tree` + `git grep`（修改前 vs 修改后）

| 仓库与执行位置 | 修改前（原文档 L88–90） | 修改后（`--full-tree` + `--full-name` + `-c core.quotepath=false`） | 关键差异与用时 |
|---|---|---|---|
| `pallets/click` Bash 仓根 | `rc=0`，`LS_COUNT=19`，路径被八进制转义为 `"src/click/\344\270\255\346\226\207_probe.py"`（`0.76s`） | `rc=0`，`LS_COUNT=19`，原样 UTF-8 `src/click/中文_probe.py`（`0.74s`） | 消除非 ASCII 文件名八进制转义 |
| `pallets/click` Bash 子目录 `src/click/` | `rc=0`，**`LS_COUNT=0`（空表！）**；`grep` 命中但输出相对路径 `"\344\270\255..."`（`0.80s`） | `rc=0`，**`LS_COUNT=19`**，`ls-tree` 与 `grep` 均输出仓根相对原样 UTF-8（`0.82s`） | 根治子目录 `ls-tree` 静默空表 |
| `pallets/click` PS5.1 子目录 `src/click/` | `rc=1`（`tree=$(...)` 语法解析失败，`0.45s`） | `rc=0`，`LS_COUNT=19`，`HAS_UTF8=1`，`GREP_RC=0`（`0.58s`） | 补齐原生 PS5.1 可执行入口 |
| `ai/nanoid` Bash 仓根 | `rc=0`，`LS_COUNT=11`，路径被八进制转义为 `"test/\344\270\255\346\226\207_probe.js"`（`0.77s`） | `rc=0`，`LS_COUNT=11`，原样 UTF-8 `test/中文_probe.js`（`0.77s`） | 跨生态复验一致 |
| `ai/nanoid` Bash 子目录 `test/` | `rc=0`，**`LS_COUNT=0`（空表！）**；`grep` 命中但输出相对路径 `"\344\270\255..."`（`0.75s`） | `rc=0`，**`LS_COUNT=11`**，`ls-tree` 与 `grep` 均输出仓根相对原样 UTF-8（`0.79s`） | 跨生态复验子目录空表修复 |
| `ai/nanoid` PS5.1 子目录 `test/` | `rc=1`（`tree=$(...)` 语法解析失败，`0.47s`） | `rc=0`，`LS_COUNT=11`，`HAS_UTF8=1`，`GREP_RC=0`（`0.56s`） | 跨生态复验 PS5.1 入口 |

另在本仓无 `origin/main` 的 `local-only` 副本中，`git rev-parse 'origin/main^{commit}'` 退出 `128`（`unknown revision`）；文档已补充说明无远端时应替换为目标分支或 `HEAD`，并统一使用 `--verify`。

## 3. 实测二：旧败新过单回归脚本（修改前 vs 修改后）

| 仓库与场景 | 修改前（`\|\| [ "$rev" = "$old" ]`） | 修改后（`git cat-file -e` + `trap` + `old_rc` 硬拒绝） | 结论 |
|---|---|---|---|
| `pallets/click` 正常旧败新过（`unittest`） | `rc=0`（`1.12s`） | `rc=0`（`1.40s`） | 正常路径保持通过 |
| `pallets/click` 空洞测试（旧版亦通过） | **`rc=0`（假通过，`1.17s`）** | **`rc=1`**（`REJECT: old (...) unexpectedly passed (rc=0)`，`1.31s`） | 拦下未复现原缺陷的假证明 |
| `pallets/click` 解释器缺失（`rc=127`） | 旧版吞掉 `127` 继续跑新版才失败（`0.94s`） | 旧版即刻 **`rc=1`**（`REJECT: old (...) failed to launch runner (rc=127)`，`1.23s`） | 区分启动失败与行为断言失败 |
| `ai/nanoid` 正常旧败新过（`node --test`） | `rc=0`（`1.39s`） | `rc=0`（`1.65s`） | 跨生态正常路径一致 |
| `ai/nanoid` 空洞测试（旧版亦通过） | **`rc=0`（假通过，`1.38s`）** | **`rc=1`**（`REJECT: old (...) unexpectedly passed (rc=0)`，`1.43s`） | 跨生态拦下假证明 |
| `ai/nanoid` 解释器缺失（`rc=127`） | 旧版吞掉 `127` 继续跑新版才失败（`0.98s`） | 旧版即刻 **`rc=1`**（`REJECT: old (...) failed to launch runner (rc=127)`，`1.30s`） | 跨生态即刻拦截启动失败 |

- **浅克隆缺提交实测**：在本仓浅克隆工作副本（不含 `06c5a774` / `5f8b0b10`）直跑旧版 L62–79，退出 `128`（`fatal: path 'scripts/check_public.py' exists on disk, but not in '06c5a774...'`）且泄漏 `$tmp` 临时目录（`0.61s`）；补 `git cat-file -e "$rev^{commit}"` 与 `trap 'rm -rf "$tmp"' EXIT` 后可在提取前快速失败且零目录泄漏。

## 4. 适用边界与未验证项

- **适用范围**：`--full-tree` / `--full-name` / `-c core.quotepath=false` 与 `old_rc` 硬拒绝适用于 Git 2.20+ 的 Bash/Git Bash 与 Windows PowerShell 5.1。
- **仍需人工核对**：`old_rc` 仅区分 `0`（意外通过）与 `126/127/49`（启动失败）；若旧版因 `SyntaxError`、`ImportError` 或测试夹具异常返回 `1`/`2`，仍须按正文要求人工核对“旧版确因目标缺陷断言失败”。
- **未验证项**：未在 `pwsh` 7 或 macOS/Linux 上复跑本轮新增的 PowerShell 5.1 片段；独立盲评后端处于额度冷却期（**未评**）；**他仓采用 = 0**。
