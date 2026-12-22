# 纠偏实测：`context-management.md` 中 `git stash create` 检查点指纹跨秒误报与只读替代（2026-12-13）

- **结论**：`docs/decisions/context-management.md` 原文推荐用 `git stash create` 判别“同 HEAD 下脏工作树是否漂移”存在 3 类实测缺陷（0 改动隔 1.1s 100% 误报漂移、缺 `user.name`/`user.email` 时 `rc=128` 失败、每次调用向 `.git/objects` 写入悬空对象）；改用纯只读 Git plumbing 指纹（`HEAD` + `git diff-index --cached --binary HEAD` + `git diff-files --binary` + `git ls-files --others --exclude-standard -z` 未跟踪字节 SHA-256）后，在 3 份未改上游源码的开源仓库（18 组对照）上通过率从修改前 **`9/18`** 升至修改后 **`18/18`**。
- **失败路径与返工**：首次改用 `git -c core.autocrlf=false diff --binary` 时，在 Windows `core.autocrlf=true` 检出的 `nodeca/js-yaml@0f55ac6` 上触发 CRLF/LF 幻影 diff 导致 S1/S2 仍误报（`16/18`）；改为不覆盖仓库检出期 `core.autocrlf` 的纯 plumbing `git diff-index --cached --binary HEAD` + `git diff-files --binary` 后，3 仓 18/18 全部稳定通过。
- **验收与边界**：全过程在隔离 detached worktree 中执行，3 份上游主仓保持 `dirty=0`；本次为作者侧他仓实做与样板自测，**未经过独立盲评（未评）**，**他仓采用为 `0`**。

## 1. 被测入口与对照仓库

- **实际读者入口**：`docs/decisions/context-management.md` 第 62 行（检查点恢复核对 Git 脏工作树漂移）
- **运行环境**：Windows 11（`win32`），Node.js `v22.23.2`
- **对照仓库**（隔离 detached worktree 执行并清理，主仓 `dirty=0`）：
  1. `tj/commander.js@967d59d`（Node.js ESM）
  2. `nodeca/js-yaml@0f55ac6`（Node.js CJS，`core.autocrlf=true` 检出）
  3. `bottlepy/bottle@4bf4816`（Python）

## 2. 修改前后 18 组对照结果（`9/18` → `18/18`）

| 场景 | 测试内容 | 改前（`git stash create` + 未跟踪哈希） | 改后（纯只读 `diff-index` + `diff-files` + 未跟踪 SHA-256） |
|---|---|---|---|
| **S1：0 改动跨秒稳定** | 同脏树不改 1 字节，静置 `1.1s` 后重算 | **`0/3` 失败**：因 commit 含秒级时间戳，3 仓指纹全部变化（100% 误报漂移） | **`3/3` 通过**：3 仓指纹逐字节一致 |
| **S2：干净容器无 Git 身份** | 清空 `user.name`/`user.email` 与 `HOME` | **`0/3` 失败**：3 仓均 `rc=128 Author identity unknown` | **`3/3` 通过**：3 仓 `rc=0` 且与 S1 指纹完全一致 |
| **S3：真正只读无副作用** | 统计 `.git/objects` 增量对象数 | **`0/3` 失败**：3 仓均写入悬空对象（`+2` 至 `+5`） | **`3/3` 通过**：3 仓对象增量均为 `+0` |
| **S4：已跟踪 1 字节漂移** | 同 HEAD 同脏路径追加 1 字节 | `3/3` 通过（指纹变化） | **`3/3` 通过**（`w:` 段变化） |
| **S5：暂存/未暂存切分漂移** | `git add` 将已改文件移入暂存区 | `3/3` 通过（指纹变化） | **`3/3` 通过**（`s:` 与 `w:` 段互换变化） |
| **S6：未跟踪文件内容漂移** | 修改未跟踪临时文件 1 行 | `3/3` 通过（`u:` 段变化） | **`3/3` 通过**（`u:` 段变化） |

## 3. 适用边界与未验证范围

- **跨环境换行符边界**：若本地工作树在 Windows `core.autocrlf=true` 下检出，切勿在检查点命令里硬塞 `-c core.autocrlf=false` 或 `GIT_CONFIG_NOSYSTEM=1`，否则会人为制造 CRLF/LF 幻影 diff；应保持与检出一致的换行配置。
- **未覆盖范围**：仅实测 Windows 11 + Git 本地工作树，未实测含数万个大二进制未跟踪文件仓库的哈希耗时，也未实测云端模型压缩后的多轮续接质量。
