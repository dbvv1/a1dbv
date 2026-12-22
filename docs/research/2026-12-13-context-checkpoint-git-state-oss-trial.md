# 跨 3 个上游开源仓检验 `context-management.md` 检查点 Git 状态恢复（2026-12-13）

**结论：在 2 个 Python 上游仓（`bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`）与 1 个 TypeScript 上游仓（`oil-oil/oil-ui@6abfc51`）的隔离 detached worktree 上执行 4 类恢复场景（共 12 项对照），常规朴素检查（`git branch --show-current` / `git diff --stat` / `git status --short` / `HEAD+dirty` 标签）通过率为 `0/12`；改用 `git rev-parse --short HEAD` + `git status --short --branch -uall` + `git diff --cached --stat` + 无损 `git stash create` 摘要与未跟踪文件哈希后，通过率升至 `12/12`，且 3 个主上游仓保持 100% 干净。**

本记录验证读者入口 [上下文怎么管，会话越聊越笨怎么办](../decisions/context-management.md) 第 55 行与第 62 行的检查点恢复核对指引，并将有效改法直接写回该入口。

## 1. 验证分层与状态声明

| 证据类别 | 本次状态 | 说明 |
|---|---|---|
| **他仓实做** | 已执行（3 个未修改上游开源仓：2 Python + 1 TypeScript） | `bottlepy/bottle@4bf4816`、`Python-Markdown/markdown@748c156`、`oil-oil/oil-ui@6abfc51`，全过程在临时 detached worktree 中执行并于结束后清理，主仓库 `git status --porcelain` 全部为空 |
| **样板自测** | 仅用于本仓门禁 | 本仓文档结构、公开扫描与模板移植性检查，不计为他仓效果 |
| **他仓采用** | `0` | 当前尚未观察到外部仓库采用本指引的记录 |
| **独立盲评** | `未评` | 本轮无独立审校模型复核结论，不填分数 |

## 2. 四类真实失败路径与前后对照（`0/12 -> 12/12`）

旧版 `context-management.md` 要求恢复时“核 Git 状态、diff、产物和在途结果”，但未写明具体命令边界。在真实跨会话 / worktree 恢复中，以下 4 类常见做法会在 3 个仓库上全部失真：

| 场景 | 改前（朴素做法） | 改前实测结果（3 仓） | 改后（写回入口的做法） | 改后实测结果（3 仓） |
|---|---|---|---|---|
| **C1：detached HEAD / worktree 身份** | `git branch --show-current` | `0/3`：3 仓均返回空字符串 `""`（耗时 `93–200ms`） | `git rev-parse --short HEAD` + `git status --short --branch` + `git worktree list --porcelain` | `3/3`：全部还原短 SHA（`4bf4816`/`748c156`/`6abfc51`）、`## HEAD (no branch)` 与 worktree 路径（耗时 `325–679ms`） |
| **C2：已暂存改动 + 未跟踪新文件** | `git diff --stat` | `0/3`：3 仓均输出 `0` 行，同时漏检已暂存 `README` 改动与新目录内 2 个未跟踪文件（耗时 `106–187ms`） | `git status --porcelain=v1 -uall` + `git diff --cached --stat` + `git diff --stat` | `3/3`：同时列出已暂存改动与全部未跟踪文件（耗时 `314–482ms`） |
| **C3：新子目录内多未跟踪文件** | `git status --short` | `0/3`：3 仓均将新子目录折叠为单行 `?? tmp_r232_handoff/`，漏掉具体文件名与数量（耗时 `105–162ms`） | `git status --porcelain=v1 -uall` | `3/3`：逐一展开 `?? tmp_r232_handoff/part_a.txt` 与 `part_b.txt`（耗时 `314–482ms`） |
| **C4：同 `HEAD` 下脏工作树内容漂移** | 仅记 `HEAD` + `dirty` + `git status --short` 路径列表 | `0/3`：修改已暂存文件与未跟踪文件各 1 行后，3 仓改前信号完全不变，漏检静默篡改（耗时 `205–425ms`） | `HEAD` + 无损 `git stash create` 摘要 + `-uall` 未跟踪文件 SHA-256 | `3/3`：摘要全部变化且 `git stash list` 保持为空（耗时 `746–1402ms`） |

### 各仓 C4 脏树内容漂移实测指纹（同 `HEAD`、同脏路径）

- `bottlepy/bottle@4bf4816`：`4bf4816|stash:d2ded8186951|untracked:5dd9fd64ab59` → `4bf4816|stash:51607e3f2274|untracked:b32c05ae497b`（`stash list` 未改动）
- `Python-Markdown/markdown@748c156`：`748c156|stash:7d1ec6034123|untracked:5dd9fd64ab59` → `748c156|stash:9c1e04175f37|untracked:b32c05ae497b`（`stash list` 未改动）
- `oil-oil/oil-ui@6abfc51`：`6abfc51|stash:ce208cfb051c|untracked:5dd9fd64ab59` → `6abfc51|stash:55ab7f4780d2|untracked:b32c05ae497b`（`stash list` 未改动）

## 3. 适用边界与未覆盖项

- **仅适用于 Git 仓库**：非 Git 目录需使用文件快照或校验和清单，不能套用上述命令。
- **超大未跟踪产物目录需先忽略或限定目录**：在包含数万未跟踪构建产物且未写入 `.gitignore` 的仓库里，`git status --porcelain=v1 -uall` 与未跟踪文件哈希会变慢；应先按项目 `.gitignore` 过滤或在检查点指定关注路径。
- **未覆盖实测范围**：本轮仅验证 Git 工作树与检查点状态一致性，未实测云端 Agent 自动压缩后的真实多轮模型续接质量，也未观察到外部仓库实际采用记录。
