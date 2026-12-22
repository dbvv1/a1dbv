# 纠偏实测：`upstream-contributions.md` PR 预检用临时 `GIT_INDEX_FILE` 取代 `git stash create`（2026-12-13）

- **结论**：`docs/decisions/upstream-contributions.md` 原文第 64–68 行用 `ref=$(git stash create); git merge-tree ... "${ref:-HEAD}"` 探测未提交改动冲突时，在未设 `user.name`/`user.email` 的干净容器内会因 `git stash create` 退 `128` 输出空串而**静默回退到 `HEAD`**（假绿放过真实冲突），且天然漏检未跟踪新文件的 `add/add` 冲突；改用临时 `GIT_INDEX_FILE` + `git add -A` + `git write-tree` + `git -c core.quotepath=false merge-tree --merge-base` 后，在 3 份未改上游源码的开源仓库（12 组对照）上通过率从修改前 **`0/12`** 升至修改后 **`12/12`**。
- **验收与边界**：全部实验在隔离本地克隆中执行并清理，3 份源上游仓全程 `dirty=0`，测试中真实 `.git/index` 与 `git stash list` 均零污染；本次为作者侧他仓实做与样板自测，**未经过独立盲评（未评）**，**他仓采用为 `0`**。

## 1. 被测入口与对照仓库

- **实际读者入口**：`docs/decisions/upstream-contributions.md` 第 62–70 行（提交 PR 前无损冲突预检）
- **运行环境**：Windows 11（`win32`），Git CLI + Node.js `v22.23.2`
- **对照仓库**（隔离克隆执行并清理，源仓 `dirty=0`）：
  1. `tj/commander.js@967d59d`（Node.js ESM）
  2. `nodeca/js-yaml@0f55ac6`（Node.js CJS）
  3. `bottlepy/bottle@4bf4816`（Python）

## 2. 修改前后 12 组对照结果（`0/12` → `12/12`）

| 场景 | 测试内容 | 改前（`git stash create` + `${ref:-HEAD}`） | 改后（临时 `GIT_INDEX_FILE` + `write-tree` + `--merge-base`） |
|---|---|---|---|
| **C1：无 Git 身份下的未提交跟踪冲突** | 清空 `user.name`/`user.email`，在工作树制造与上游重叠的未提交改动 | **`0/3` 失败**：`stash create` 退 `128` → 静默回退 `HEAD` → `merge-tree` 假绿退 `0` | **`3/3` 通过**：退 `1` 并列出精确冲突路径 |
| **C2：未跟踪非 ASCII 新文件 `add/add` 冲突** | 上游与本地均新增 `r239_new_conflict_文档.txt`（本地未 `git add`） | **`0/3` 失败**：`stash create` 忽略未跟踪文件 → 假绿退 `0` | **`3/3` 通过**：退 `1` 且 `-c core.quotepath=false` 输出原样 UTF-8 路径 |
| **C3：无 Git 身份下的无冲突未提交改动** | 清空 `user.name`/`user.email`，修改非重叠文件，核索引与 `stash list` | **`0/3` 失败**：`stash create` 退 `128` 回退 `HEAD`（实际未检脏树） | **`3/3` 通过**：退 `0`，且真实索引与 `stash list` 零变化 |
| **C4：无 Git 身份下的已暂存冲突** | 清空 `user.name`/`user.email`，将冲突改动 `git add` 进暂存区 | **`0/3` 失败**：`stash create` 退 `128` 回退 `HEAD` → 假绿退 `0` | **`3/3` 通过**：退 `1` 并列出精确冲突路径 |

## 3. 适用边界与未验证范围

- **未跟踪临时文件边界**：`GIT_INDEX_FILE="$tmp_idx" git add -A` 会把工作树中所有未被 `.gitignore` 忽略的新文件纳入试合并树；若本地留有无关临时产物，应先清理或写入 `.git/info/exclude`。
- **浅克隆边界**：若因浅克隆导致 `git merge-base upstream/main HEAD` 失败，命令显式返回 `128` 中止，不再静默回退 `HEAD`。
- **未覆盖范围**：仅在 Windows 11 本地隔离克隆实跑；POSIX Bash 与 Linux/macOS 下的实际 shell 执行与超大仓库 `git write-tree` 耗时未在本轮实测。
