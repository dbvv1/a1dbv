# 实测：PR 无损预检漏检未提交改动与 `git stash create` + `merge-tree` 补齐（2026-12-13）

**结论**：在未改上游源码的 `eemeli/yaml`（`2a50329` / `528ef30`）、`pillarjs/path-to-regexp`（`32292b9` / `fa86f57`）与浅克隆 `xyflow/xyflow@a50bf03`（`depth=1`）6 组对照中，旧版 `docs/decisions/upstream-contributions.md`（L57、L61）仅跑 `git diff --check <base>...HEAD` 与 `git merge-tree ... HEAD` 时，对工作树与暂存区尚未提交的尾随空格、`<<<<<<<` 残留冲突标记及与上游重叠的未提交改动全部静默返回 `0`（修改前 `2/6`）。改用三层 `git diff --check`（未暂存 + `--cached` + `<base>...HEAD`）与 `git stash create` 无损快照（不改工作树、索引与 `git stash list`）配合 `git merge-tree` 后，`6/6` 全部准确命中且主仓保持零污染（他仓采用：0；独立盲评：未评）。

## 证据分类（严格区分）

- **他仓实做（未改上游源码，使用临时 detached worktree 并在结束时清理）**：
  - `eemeli/yaml`（`2a50329` vs `528ef30`，真实跨模块提交 `#726`）
  - `pillarjs/path-to-regexp`（`32292b9` 9.0.0 vs `fa86f57` 9.0.1）
  - `xyflow/xyflow@a50bf03`（浅克隆 `depth=1`，核验 `is-shallow-repository=true` 与缺共同祖先退出码 `128`）
- **样板自测**：无新增合成检查器；全量使用原生 `git` 命令，运行后确认 `yaml` 与 `path-to-regexp` 主仓 `git status --porcelain` 均为空。
- **他仓采用**：`0`（本轮未向外部仓库提交改动或 PR）。
- **独立盲评**：`未评`（当前会话无独立外部评审通道）。

## 修改前后对照结果（Before `2/6` → After `6/6`）

环境：Windows 原生环境、Git `2.56.0.windows.1`。实际读者入口：`docs/decisions/upstream-contributions.md`（“实现到投稿”无损预检段）。

| 用例 | 实测仓库 / 场景 | 预期 | 修改前（仅查 `<base>...HEAD` 与 `HEAD`） | 修改后（三层 `diff --check` + `git stash create` 快照） | 用时（前 → 后） |
| --- | --- | --- | --- | --- | --- |
| `C1` | `eemeli/yaml@528ef30` 未暂存＋已暂存尾随空格与 `<<<<<<< HEAD` | 两态均退 `2` 拦截 | 未暂存退 **`0`**、已暂存退 **`0`**（FAIL：漏检） | 未暂存退 **`2`**、已暂存退 **`2`**（PASS：逐行报出） | `0.34s` → `0.38s` |
| `C2` | `eemeli/yaml@2a50329` 未提交编辑 `src/doc/applyReviver.ts` 对比 `528ef30` | 退 `1` 列出冲突文件且不写入 `stash list` | 退 **`0`**（FAIL：漏检未提交冲突） | 退 **`1`** 列出 `src/doc/applyReviver.ts`（PASS，`stash list` 为空） | `0.12s` → `0.36s` |
| `C3` | `pillarjs/path-to-regexp@32292b9` 未提交编辑 `src/index.ts` 对比 `fa86f57` | 退 `1` 列出冲突文件且不写入 `stash list` | 退 **`0`**（FAIL：漏检未提交冲突） | 退 **`1`** 列出 `src/index.ts`（PASS，`stash list` 为空） | `0.11s` → `0.31s` |
| `C4` | `pillarjs/path-to-regexp@fa86f57` 未提交尾随空格 | 退 `2` 拦截 | 退 **`0`**（FAIL：漏检） | 退 **`2`** 报 `src/index.ts:707: trailing whitespace.`（PASS） | `0.11s` → `0.11s` |
| `C5` | `eemeli/yaml@528ef30` 干净树对比 `2a50329`（正例对照） | 全部退 `0` | 退 **`0`**（PASS） | `git stash create` 为空自动回退 `HEAD`，四项均退 **`0`**（PASS） | `0.20s` → `0.53s` |
| `C6` | `xyflow/xyflow@a50bf03`（浅克隆 `depth=1`） | 识别浅克隆并区分退出码 `128` 与冲突 `1` | 缺共同祖先退 `128` | `is-shallow-repository=true` 且 `merge-base` 退 **`128`**（PASS） | `0.11s` → `0.20s` |

## 适用边界与未覆盖范围

- **适用**：提交 PR 前、或尚未 `git commit` 时需要提前预检工作树／暂存区空白错误、残留冲突标记及与上游最新分支的文本冲突（Git `2.38+` 支持 `git merge-tree --write-tree`）。
- **不适用／未验证边界**：
  - `git stash create` 仅打包已追踪文件的未暂存与已暂存改动，**不包含未追踪新文件**；若新文件与上游同名文件冲突，需先 `git add -N <file>`（intent-to-add）或正式暂存后再测。
  - 若目标分支位于浅克隆（`depth=1`）且缺共同祖先，`git merge-tree` / `git merge-base` 会退出 `128`；需先加深历史（`git fetch --deepen` / `--unshallow`）后再试合并。
  - 本轮未获得外部独立盲评，结论仅以本地实测回执为准。
