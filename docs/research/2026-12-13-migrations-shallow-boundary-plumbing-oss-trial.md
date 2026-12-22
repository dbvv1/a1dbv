# 迁移 PR 浅边界核对：`%D | grep grafted` 缺陷与 `--git-path shallow` 精确交集跨仓实测（2026-12-13）

**结论：原 `docs/decisions/migrations.md` 推荐的 `git log --format="%H %D" base...candidate | grep grafted` 在 3 座未改动上游开源仓的 12 组 Bash / PowerShell 5.1 对照中仅通过 `3/12`（在干净区间下因 `grep` 退出 `1` 直接中断 `set -euo pipefail` 脚本，且会把含 `grafted` 字样的分支/标签名误报为浅边界）；改用 `git rev-parse --git-path shallow` 与 `git rev-list base...candidate` 的精确 40 位 SHA 交集后提升至 `12/12`，同时原生兼容关联 `git worktree`。**
**证据分层**：他仓实做 `3/12 → 12/12`（3 仓均为 `dirty=0` 的外部开源仓隔离副本，总耗时 `26.85s`）；样板自测 4/4 通过；他仓采用 `0`；独立盲评 `未评`。

## 1. 复现对象与基线缺陷

原读者入口 `docs/decisions/migrations.md` 在“接收旧迁移 PR：从当前主干接差量”中要求读者执行：

```bash
git log --format="%H %D" base...candidate | grep grafted
```

在原生 Windows（Git `2.56.0.windows.1`、Git Bash、PowerShell 5.1、Node `v22.23.2`）实测暴露出两类稳定缺陷：

1. **干净区间下 `set -euo pipefail` 误中断**：当 `base...candidate` 不含任何浅边界时，`grep grafted` 无匹配并返回退出码 `1`，在开启 `set -euo pipefail` 的 CI 或 Agent 脚本中会直接当作失败中止。
2. **`%D` 混排引用名导致误报**：`%D` 同时输出 `grafted` 标记与分支/标签名。只要区间内任意提交挂有名称含 `grafted` 的引用（如 `feat/grafted-sync` 或 `feat/grafted-other`），Bash `grep grafted` 与 PowerShell `Select-String -SimpleMatch 'grafted'` 都会在完整仓库或关联 `git worktree` 中误报浅边界。

## 2. 跨仓 Before → After 对照结果

在 3 座未改动上游开源仓（源仓均核验 `dirty=0`：`bottlepy/bottle@4bf4816` 浅仓、`Python-Markdown/markdown@748c156` 浅仓、`oil-oil/oil-ui@6abfc51` 完整仓 136 提交）的独立临时副本上构造分叉与合并链（`base` vs `candidate`，其中 `candidate` `--no-ff` 合并 `side`），保留原有浅边界并执行 4 场景 × 3 仓 = 12 组对照：

| 场景 | 预期行为 | Before（`%D \| grep grafted`） | After（`--git-path shallow` 交集） |
|---|---|:---:|:---:|
| `S1` 干净区间 + Bash `set -euo pipefail` | 退出 `0` 且输出为空 | `0/3`（`rc=1` 误中断） | `3/3`（Bash/PS 均 `rc=0`） |
| `S2` 干净区间 + 分支名含 `grafted` | 退出 `0` 且 0 误报 | `0/3`（输出 `feat/grafted-sync` 误报） | `3/3`（Bash/PS 均 `rc=0`） |
| `S3` 合并第二父链真实浅边界 | 检出准确边界 SHA 并退 `1` | `3/3`（检出，但未校验退出契约） | `3/3`（Bash/PS 均 `rc=1` + 精确 SHA） |
| `S4` 关联 `git worktree`（`.git` 为指针文件）+ 真实浅边界 + `base` 挂 `feat/grafted-other` | 仅输出真实浅边界 SHA，不混入 `base` | `0/3`（混入 `base` 的误报 SHA） | `3/3`（Bash/PS 均 `rc=1` + 仅精确 SHA） |
| **合计** | — | **`3/12`** | **`12/12`** |

## 3. 适用边界与未验证范围

- **适用条件**：Git ≥ 2.13（支持 `git rev-parse --git-path shallow`），覆盖标准克隆、浅克隆与关联 `git worktree`；先单独捕获 `git rev-list base...candidate` 退出码，避免 `|| true` 吞掉非法引用错误（`rc=128`）。
- **未验证范围**：未测试已废弃的 `.git/info/grafts` 与 `git replace` 替换父链，未执行联网 `git fetch --deepen`，且尚未经过外部独立盲评或外部仓库实际采用。
